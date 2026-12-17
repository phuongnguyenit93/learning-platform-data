# Đặt thông báo lỗi tùy chỉnh với setCustomValidity

> **Trọng tâm bài học:** Dùng `setCustomValidity()` để đưa một quy tắc phụ thuộc nhiều ô vào trạng thái lỗi của control, đồng thời phân biệt lỗi riêng, lỗi HTML và thời điểm báo lỗi.
> **Nguyên tắc cốt lõi:** Mỗi custom message phải có một chủ sở hữu, được tính lại từ đủ dữ kiện hiện tại và được xóa đúng lúc; chuỗi rỗng chỉ gỡ lỗi riêng, không chứng nhận toàn bộ kế hoạch đã đạt.

## Mục tiêu học tập

- Phân biệt tác dụng của `setCustomValidity`, `validity`, `checkValidity` và `reportValidity` bằng trạng thái quan sát được.
- Thiết kế một điểm ghi custom message và liệt kê đủ hai dependency của quy tắc tổng thời gian.
- Tính quy tắc 240 phút chỉ sau khi đầu vào đạt ràng buộc HTML và được giải mã đúng miền số.
- Kiểm chứng các nhánh 240 phút, 300 phút, sai bước và thiếu dữ kiện mà không thay ràng buộc để hợp thức hóa đầu vào.
- Tách trạng thái hiện tại, phản hồi hiển thị và snapshot được nhận; chặn nhận kết quả khi composition còn chờ.
- Dọn listener và thông báo thuộc quyền sở hữu khi gỡ component, không tác động vào instance khác.

Một biểu mẫu lập kế hoạch có thể biết riêng rằng “số buổi là số nguyên từ 1 đến 8” và “mỗi buổi dài 15 đến 120 phút”. Nhưng hai ô cùng hợp lệ theo HTML vẫn có thể tạo một kế hoạch vượt quỹ 240 phút. Đây là loại quy tắc cần dữ kiện từ nhiều control.

`setCustomValidity()` giúp nối kết quả kiểm tra riêng vào cơ chế constraint validation của control. Nó không tính quy tắc thay ứng dụng, không xác nhận dữ liệu đã được lưu và cũng không tự hiện một thông báo ngay lúc gọi. Để dùng đúng, cần quản lý cả vòng đời của thông báo: ai đặt, khi nào tính lại, khi nào xóa, và điều gì xảy ra khi dữ kiện đã đổi.

Bài này thuộc chương Xác thực biểu mẫu của JavaScript trong trình duyệt. Phần thực hành chỉ có hai số liệu kế hoạch giả, xử lý ngay trên trang, không gửi mạng và không lưu trữ. Mục đích là xây dựng một lỗi nghiệp vụ có chủ sở hữu rõ ràng mà vẫn giữ nguyên các ràng buộc HTML.

## 1. Một thông báo khác rỗng cũng là một trạng thái lỗi

Cách gọi cơ bản:

```js
minutesInput.setCustomValidity("Tổng thời gian của kế hoạch không được quá 240 phút.");
```

Đối số là thông báo lỗi, không phải một giá trị Boolean để nói “hợp lệ hay chưa”. Phương thức trả về `undefined`. Sau lời gọi với chuỗi khác rỗng, `minutesInput.validity.customError` là `true`.

Khi quy tắc riêng đã đạt, cách xóa lỗi tùy chỉnh là truyền đúng chuỗi rỗng:

```js
minutesInput.setCustomValidity("");
```

Việc này chỉ xóa phần lỗi do thông báo tùy chỉnh tạo ra. Nếu ô còn thiếu giá trị bắt buộc, nằm ngoài khoảng hoặc sai bước nhảy, nó vẫn có thể không hợp lệ.

Ví dụ, ô có `required min="15" max="120" step="15"` và đang để trống:

| Thao tác | Điều có thể kết luận |
| --- | --- |
| Đặt một thông báo khác rỗng | Có lỗi tùy chỉnh; lỗi thiếu giá trị vẫn là một vấn đề riêng |
| Xóa bằng chuỗi rỗng | Không còn lỗi tùy chỉnh |
| Đọc `validity.valueMissing` | Cho biết trạng thái thiếu giá trị của chính control |
| Đọc `validity.valid` | Cho biết còn bất kỳ trạng thái lỗi nào hay không |
| Gọi `reportValidity()` | Yêu cầu quá trình kiểm tra và phản hồi native thích hợp |

Không truyền `" "`, `"false"` hay `"Không có lỗi"` để biểu thị thành công. Chúng đều là chuỗi khác rỗng. Thông báo như “Hợp lệ” đặt bằng API này sẽ mang nghĩa ngược với điều người viết muốn.

Nên viết rõ nhánh đạt và nhánh không đạt, thay vì chỉ gọi phương thức khi phát hiện lỗi. Nếu chỉ có nhánh đặt, thông báo cũ có thể sống lâu hơn dữ kiện đã gây ra nó.

Nguồn giao diện và hành vi: [MDN: setCustomValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity), [MDN: customError](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/customError).

## 2. Tách quy tắc, trạng thái và cách trình bày

Một luồng xác thực có ít nhất ba lớp:

1. **Tính quy tắc:** chẳng hạn `sessions * minutes <= 240`.
2. **Phản ánh kết quả vào control:** đặt hoặc xóa thông báo bằng `setCustomValidity`.
3. **Trình bày đúng thời điểm:** cập nhật lỗi cạnh ô, hoặc gọi `reportValidity` khi người dùng chủ động yêu cầu.

Đặt thông báo không đồng nghĩa vừa chạy lại toàn bộ quy tắc. Thay `input.value` cũng không tự chạy hàm xác thực do ứng dụng viết. Vì vậy, một ô đã có thông báo “Tổng là 300 phút” không biết tự đổi thành hợp lệ khi mã khác gán số buổi từ 5 xuống 3.

Tương tự, đọc `validity` không phải yêu cầu hiện giao diện báo lỗi. Có thể dùng các cờ để cập nhật bảng quan sát mà không làm tooltip bật lên theo từng lần nhập.

Một cách phân công:

| Nhu cầu | Thao tác phù hợp |
| --- | --- |
| Tính kết quả nghiệp vụ với dữ liệu thuần | Hàm kiểm tra riêng, trả chuỗi hoặc record |
| Gắn kết quả riêng vào một control | `setCustomValidity(message)` |
| Đọc cờ mà không chủ động phát yêu cầu kiểm tra | Các thuộc tính trên `validity` |
| Kiểm tra bằng API và nhận Boolean | `checkValidity()` |
| Chủ động yêu cầu phản hồi native | `reportValidity()` |
| Phản hồi bền vững cạnh ô | Phần tử văn bản liên kết bằng `aria-describedby` |

`checkValidity()` không nên được coi là một getter thuần: với control là ứng viên nhưng không hợp lệ, quá trình kiểm tra có thể phát `invalid`. `reportValidity()` thêm việc báo vấn đề cho người dùng khi sự kiện tương ứng không bị hủy. Không đặt một vòng kiểm tra khác vào handler `invalid` của chính nó.

Trong bài mẫu, đọc cờ khi nhập không gọi hai phương thức này. Chỉ các nút “Kiểm tra kế hoạch” và “Báo lỗi native” thực hiện lời gọi kiểm tra tương ứng. Không gọi `reportValidity()` liên tục trong `input`.

Xem [MDN: reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity) và [MDN: checkValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity) khi đối chiếu các tác động của lời gọi.

### validationMessage không phải một kho lỗi của ứng dụng

`validationMessage` là văn bản lỗi do nền tảng cung cấp cho trạng thái hiện tại. Nó có thể chứa thông báo riêng khi control đang có custom error và đủ điều kiện được kiểm tra; thông báo native có thể khác theo trình duyệt và ngôn ngữ.

Đừng dùng phép so sánh toàn bộ chuỗi tooltip để quyết định control đang mắc loại lỗi nào. Dùng `valueMissing`, `rangeOverflow`, `stepMismatch` hoặc `customError` cho logic. Dùng văn bản để giúp người dùng hiểu cách sửa.

Nếu control không phải ứng viên kiểm tra, hoặc không có lỗi theo hợp đồng của getter, `validationMessage` có thể là chuỗi rỗng. Chuỗi rỗng này không thay thế câu hỏi “ứng dụng có đủ dữ kiện để nhận kế hoạch không?”.

Trong ví dụ, model chỉ được công bố sau cả hai lớp: control đáp ứng yêu cầu nền tảng và các số được giải mã đúng miền nghiệp vụ. Xem [MDN: validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage).

## 3. Một control chỉ có một thông báo tùy chỉnh tại một thời điểm

Giả sử hai đoạn mã độc lập cùng quản lý ô `minutes`:

- Bộ kiểm tra quỹ giờ đặt lỗi “Tổng vượt 240 phút”.
- Bộ kiểm tra khác đặt lỗi “Chưa chọn lịch học”.
- Một handler chung thấy quỹ giờ đã đạt và gọi `setCustomValidity("")`.

Handler cuối vừa xóa thông báo của bộ kiểm tra lịch. API không có danh sách lỗi tùy chỉnh tách theo từng plugin để tự giải quyết xung đột này.

Vì vậy, chọn một trong hai mô hình:

**Một chủ sở hữu đơn giản.** Một thành phần chịu trách nhiệm cho toàn bộ custom message của control. Bài thực hành dùng mô hình này: chỉ thành phần này ghi custom message ở ô phút, qua hàm đồng bộ và cleanup của nó.

**Một bộ tổng hợp.** Các quy tắc trả kết quả vào model; một nơi duy nhất chọn thông báo có ưu tiên rồi ghi ra control. Không cho mỗi quy tắc tự xóa một chuỗi mà nó không biết nguồn gốc.

Ví dụ với bộ tổng hợp, các kết quả có thể là:

```js
const errors = {
  timeBudget: "",
  schedule: "",
};

function chooseMessage(record) {
  return record.schedule || record.timeBudget || "";
}
```

Đây chỉ là hình dạng dữ liệu, không phải lý do để gắn hai bộ ghi lên cùng một ô. Mỗi lần dữ kiện đổi, tính lại các quy tắc liên quan, chọn thứ tự rõ ràng và ghi đúng một lần ở điểm áp dụng.

Chủ sở hữu cần phân biệt lỗi **hiện tại** với lỗi **được kể lại**. Một snapshot của lần kiểm tra trước có thể giữ “300 phút” để người học đối chiếu; nó không được tiếp tục là custom message của control sau khi đầu vào hiện tại đã thành 180 phút.

### Vì sao không xóa custom message của mọi ô trong form?

Một vòng lặp gọi `setCustomValidity("")` lên toàn bộ `form.elements` có thể xóa kết quả của thành phần khác. Nó còn ngầm giả định mọi phần tử đều có giao diện và trách nhiệm như input đang xử lý.

Trong demo, chỉ ô phút thuộc quyền sở hữu thông báo tùy chỉnh này. Việc dọn lỗi và cleanup chỉ tác động vào đúng ô đó. Các ràng buộc HTML vẫn giữ nguyên.

## 4. Quy tắc nhiều ô phải theo dõi đủ đầu vào phụ thuộc

Quy tắc của bài:

- `sessions`: số nguyên từ 1 đến 8.
- `minutes`: số nguyên từ 15 đến 120, là bội số của 15.
- Tổng `sessions * minutes` không vượt 240.
- Lỗi tổng thời gian được gắn vào ô phút, vì đó là nơi bài mẫu hướng dẫn điều chỉnh độ dài mỗi buổi.

Bốn trường hợp độc lập:

| Số buổi | Phút/buổi | Kết quả riêng từng ô | Quy tắc tổng |
| --- | --- | --- | --- |
| 3 | 60 | Đạt | 180, đạt |
| 5 | 60 | Đạt | 300, không đạt |
| 2 | 17 | Phút sai bước | Chưa dùng làm kế hoạch hợp lệ |
| Trống | 60 | Số buổi thiếu | Chưa đủ dữ kiện |

Nếu người học sửa số buổi từ 5 xuống 3, lỗi đang nằm ở ô phút vẫn phải được tính lại. Không chỉ nghe `input` của control đang hiển thị lỗi; phải nghe mọi dữ kiện mà quy tắc sử dụng.

Trình tự cập nhật phù hợp với mô hình một chủ sở hữu:

1. Xóa custom message cũ mà chính thành phần sở hữu.
2. Kiểm tra điều kiện native và giải mã số.
3. Nếu chưa có đầu vào phù hợp, giữ thông báo riêng rỗng để lỗi native nói đúng việc cần sửa.
4. Nếu đủ số, tính quy tắc tổng rồi đặt thông báo mới khi cần.
5. Đọc lại trạng thái và trình bày theo chính sách tương tác.

Bước 1 không làm ô hợp lệ một cách cưỡng ép. Nó bỏ kết quả nghiệp vụ cũ để việc đọc ở bước 2 không bị chính kết quả cũ làm nhiễu.

Một lỗi thường thấy là đọc `minutes.validity.valid` trước, thấy false do `customError` cũ, rồi trả về mà không bao giờ xóa thông báo. Người dùng sửa đúng vẫn bị chặn. Cách sửa là quản lý vòng đời thông báo, không phải xóa thuộc tính `required` hay thay miền cho dữ kiện không đạt.

### Sơ đồ vòng đời của một lần đồng bộ

```mermaid
flowchart TD
  A["Đầu vào phụ thuộc đổi hoặc lệnh local yêu cầu đồng bộ"] --> B["Xóa custom message do chính component sở hữu"]
  B --> C{"Còn composition hoặc dấu hiệu pending?"}
  C -- "Có" --> D["Trạng thái pending; không nhận kế hoạch"]
  C -- "Không" --> E{"Đủ candidate, native hợp lệ và số đúng miền?"}
  E -- "Không" --> F["Trạng thái native; chưa có plan"]
  E -- "Có" --> G["Tính tổng số buổi nhân phút mỗi buổi"]
  G --> H{"Tổng không quá 240 phút?"}
  H -- "Có" --> I["Trạng thái ready; custom message rỗng"]
  H -- "Không" --> J["Trạng thái business; đặt thông báo có cách sửa"]
  D --> K["Cập nhật chẩn đoán và lỗi theo chính sách hiển thị"]
  F --> K
  I --> K
  J --> K
```

Sơ đồ mô tả `synchronize`, không phải một quy trình tự nhận dữ liệu sau mỗi lần gõ. Nhánh pending không tạo plan; ở nhánh ready, chỉ tác vụ Kiểm tra mới có thể tạo snapshot sau bước kiểm tra và đối chiếu revision. Tác vụ Báo lỗi native dùng cùng trạng thái hiện tại nhưng không nhận snapshot.

## 5. Ví dụ hoàn chỉnh: quỹ thời gian có một nơi sở hữu thông báo

Tạo file `custom-validity-lab.html` bằng toàn bộ mã dưới đây và mở trong trình duyệt hỗ trợ các API form thông thường. Mã không phụ thuộc thư viện. Không có yêu cầu mạng, lưu trữ hoặc nội dung nhận từ bên ngoài.

Dữ kiện ban đầu là 2 buổi, mỗi buổi 60 phút. Nút “Kiểm tra kế hoạch” chỉ ghi nhận một snapshot hợp lệ ngay trên trang, không gửi biểu mẫu. Nút “Báo lỗi native” chỉ yêu cầu trình duyệt báo lỗi; nó không tạo snapshot được nhận.

Tất cả nút tác vụ đều có `type="button"`. `method="dialog"` cùng handler chặn submit là lớp an toàn bổ sung cho một phòng thử không có đích gửi; ví dụ không mở dialog và không dùng đường submit để nhận dữ liệu.

Hợp đồng đầu-cuối để nghiệm thu sản phẩm mẫu:

| Bước trong cùng một lượt thử | Trạng thái cần thấy | Snapshot |
| --- | --- | --- |
| Mở trang ở 2 × 60, bấm Kiểm tra | `ready`, tổng 120 | Lần nhận 1, tổng 120 |
| Nạp 5 × 60 rồi bấm Kiểm tra | `business`, custom message nói tổng 300 | Vẫn giữ lần nhận 1, không nhận 300 |
| Chỉ sửa số buổi thành 3 | `ready`, tổng 180, lỗi 300 được dọn | Vẫn là lịch sử 120, chưa tự nhận 180 |
| Bấm Kiểm tra lần nữa rồi gỡ hành vi | Nhận 180 trước khi gỡ; sau gỡ không còn handler hoạt động | Lần nhận 2 được giữ lại để đọc |

Đường biên 4 × 60 phải đạt đúng 240; 2 × 17 phải dừng ở lỗi native, không chuyển 34 phút thành một kế hoạch được nhận. Bảy quyết định thiết kế ngay sau mã giải thích cách thực hiện hợp đồng này.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lỗi tùy chỉnh cho kế hoạch học</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.6;
      max-width: 54rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    fieldset {
      border: 1px solid #667;
      padding: 1rem;
    }

    .field {
      margin-block: 1rem;
    }

    label {
      display: block;
      font-weight: 650;
    }

    input {
      width: min(100%, 18rem);
      padding: .45rem;
      box-sizing: border-box;
    }

    input[aria-invalid="true"] {
      border: 2px solid #a21818;
    }

    :focus-visible {
      outline: 3px solid #2457bf;
      outline-offset: 3px;
    }

    .error {
      color: #901111;
      min-height: 1.6em;
      margin-block: .3rem;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: .6rem;
      margin-block: 1rem;
    }

    button {
      padding: .5rem .7rem;
    }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      background: #f2f4f7;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <main id="lab">
    <h1>Kiểm tra quỹ 240 phút</h1>
    <p>
      Dữ liệu chỉ tồn tại trong phòng thử này.
      Thay một ô phải làm quy tắc hai ô được tính lại.
    </p>

    <form id="plan-form" method="dialog">
      <fieldset id="controls">
        <legend>Kế hoạch giả định</legend>

        <div class="field">
          <label for="sessions">Số buổi</label>
          <p id="sessions-help">Số nguyên từ 1 đến 8.</p>
          <input id="sessions" name="sessions" type="number"
                 required min="1" max="8" step="1" value="2"
                 aria-describedby="sessions-help sessions-error">
          <p id="sessions-error" class="error"></p>
        </div>

        <div class="field">
          <label for="minutes">Phút mỗi buổi</label>
          <p id="minutes-help">
            Từ 15 đến 120, mỗi bước 15 phút.
            Tổng số buổi nhân phút mỗi buổi không quá 240.
          </p>
          <input id="minutes" name="minutes" type="number"
                 required min="15" max="120" step="15" value="60"
                 aria-describedby="minutes-help minutes-error">
          <p id="minutes-error" class="error"></p>
        </div>

        <div class="actions">
          <button id="check" type="button">Kiểm tra kế hoạch</button>
          <button id="report" type="button">Báo lỗi native</button>
          <button id="valid-preset" type="button">Nạp 3 × 60</button>
          <button id="invalid-preset" type="button">Nạp 5 × 60</button>
          <button id="initial" type="button">Về 2 × 60</button>
        </div>
      </fieldset>
    </form>

    <p id="status" role="status">Phòng thử đã sẵn sàng.</p>

    <h2>Trạng thái hiện tại</h2>
    <pre id="diagnostics"></pre>

    <h2>Snapshot hợp lệ gần nhất</h2>
    <pre id="accepted">Chưa có lần kiểm tra được nhận.</pre>

    <button id="dispose" type="button">Gỡ hành vi phòng thử</button>
  </main>

  <script>
    "use strict";

    function budgetMessage(sessions, minutes) {
      const validSessions =
        Number.isInteger(sessions) && sessions >= 1 && sessions <= 8;
      const validMinutes =
        Number.isInteger(minutes) &&
        minutes >= 15 && minutes <= 120 &&
        minutes % 15 === 0;

      if (!validSessions || !validMinutes) {
        throw new TypeError("budgetMessage cần hai số đã giải mã đúng miền.");
      }

      const total = sessions * minutes;
      return total <= 240
        ? ""
        : "Tổng hiện tại là " + total +
          " phút. Giảm số buổi hoặc phút mỗi buổi để không quá 240 phút.";
    }

    function mountCustomValidityLab(root) {
      const form = root.querySelector("#plan-form");
      const controls = root.querySelector("#controls");
      const sessions = root.querySelector("#sessions");
      const minutes = root.querySelector("#minutes");
      const check = root.querySelector("#check");
      const report = root.querySelector("#report");
      const validPreset = root.querySelector("#valid-preset");
      const invalidPreset = root.querySelector("#invalid-preset");
      const initial = root.querySelector("#initial");
      const disposeButton = root.querySelector("#dispose");
      const status = root.querySelector("#status");
      const diagnostics = root.querySelector("#diagnostics");
      const accepted = root.querySelector("#accepted");

      const fields = [sessions, minutes];
      const errorNodes = new Map([
        [sessions, root.querySelector("#sessions-error")],
        [minutes, root.querySelector("#minutes-error")],
      ]);

      if (minutes.validity.customError) {
        throw new Error("Ô phút đã có custom error không thuộc lần mount này.");
      }

      const controller = new AbortController();
      const composing = new Set();
      let disposed = false;
      let revealed = false;
      let revision = 0;
      let acceptedCount = 0;
      let lastState = null;

      function listen(target, type, handler) {
        target.addEventListener(type, handler, {
          signal: controller.signal,
        });
      }

      function ownsField(target) {
        return target === sessions || target === minutes;
      }

      function flagSnapshot(field) {
        const v = field.validity;
        return {
          willValidate: field.willValidate,
          valueMissing: v.valueMissing,
          badInput: v.badInput,
          rangeUnderflow: v.rangeUnderflow,
          rangeOverflow: v.rangeOverflow,
          stepMismatch: v.stepMismatch,
          customError: v.customError,
          valid: v.valid,
        };
      }

      function nativePlan() {
        if (!fields.every(function (field) {
          return field.willValidate && field.validity.valid;
        })) {
          return null;
        }

        const count = sessions.valueAsNumber;
        const length = minutes.valueAsNumber;
        if (
          !Number.isInteger(count) || count < 1 || count > 8 ||
          !Number.isInteger(length) || length < 15 || length > 120 ||
          length % 15 !== 0
        ) {
          return null;
        }

        return { sessions: count, minutes: length };
      }

      function renderErrors(pending) {
        for (const field of fields) {
          const show =
            revealed && !pending &&
            field.willValidate && !field.validity.valid;

          errorNodes.get(field).textContent =
            show ? field.validationMessage : "";

          if (show) {
            field.setAttribute("aria-invalid", "true");
          } else {
            field.removeAttribute("aria-invalid");
          }
        }
      }

      function synchronize(pendingFromEvent) {
        if (disposed) {
          return null;
        }

        // Chỉ xóa thông báo mà thành phần này sở hữu.
        minutes.setCustomValidity("");

        const pending =
          composing.size > 0 || Boolean(pendingFromEvent);
        let state;

        if (pending) {
          state = { kind: "pending", plan: null, customMessage: "" };
        } else {
          const plan = nativePlan();
          if (plan === null) {
            state = { kind: "native", plan: null, customMessage: "" };
          } else {
            const message = budgetMessage(plan.sessions, plan.minutes);
            minutes.setCustomValidity(message);
            state = {
              kind: message ? "business" : "ready",
              plan: plan,
              customMessage: message,
            };
          }
        }

        lastState = state;
        check.disabled = pending;
        report.disabled = pending;
        validPreset.disabled = pending;
        invalidPreset.disabled = pending;
        initial.disabled = pending;

        renderErrors(pending);

        diagnostics.textContent = JSON.stringify({
          revision: revision,
          phase: state.kind,
          sessions: flagSnapshot(sessions),
          minutes: flagSnapshot(minutes),
          totalMinutes:
            state.plan === null
              ? null
              : state.plan.sessions * state.plan.minutes,
          customMessage: state.customMessage,
        }, null, 2);

        return state;
      }

      function onEdit(event) {
        if (disposed || !ownsField(event.target)) {
          return;
        }
        revision += 1;
        synchronize(event.isComposing);
      }

      function onCompositionStart(event) {
        if (disposed || !ownsField(event.target)) {
          return;
        }
        composing.add(event.target);
        revision += 1;
        synchronize(true);
      }

      function onCompositionEnd(event) {
        if (disposed || !ownsField(event.target)) {
          return;
        }
        composing.delete(event.target);
        revision += 1;
        synchronize(false);
      }

      function onCheck() {
        if (
          disposed || composing.size > 0 ||
          (lastState && lastState.kind === "pending")
        ) {
          return;
        }

        revealed = true;
        const ticket = revision;
        const state = synchronize(false);
        const nativeOkay = form.checkValidity();

        if (disposed || ticket !== revision) {
          return;
        }

        if (!nativeOkay || state.kind !== "ready") {
          status.textContent =
            "Chưa nhận kế hoạch. Sửa thông báo ở ô tương ứng rồi kiểm tra lại.";
          return;
        }

        acceptedCount += 1;
        const snapshot = {
          acceptedCount: acceptedCount,
          revision: revision,
          sessions: state.plan.sessions,
          minutes: state.plan.minutes,
          totalMinutes: state.plan.sessions * state.plan.minutes,
        };

        accepted.textContent = JSON.stringify(snapshot, null, 2);
        status.textContent =
          "Đã kiểm tra một snapshot hợp lệ trên trang; chưa gửi hoặc lưu ở đâu.";
      }

      function onReport() {
        if (
          disposed || composing.size > 0 ||
          (lastState && lastState.kind === "pending")
        ) {
          return;
        }

        revealed = true;
        const ticket = revision;
        synchronize(false);
        const okay = form.reportValidity();

        if (disposed || ticket !== revision) {
          return;
        }

        status.textContent = okay
          ? "Native không tìm thấy lỗi hiện tại. Chưa tạo snapshot được nhận."
          : "Đã yêu cầu phản hồi native; lỗi cạnh ô vẫn còn để đối chiếu.";
      }

      function applyPreset(count, length) {
        if (
          disposed || composing.size > 0 ||
          (lastState && lastState.kind === "pending")
        ) {
          return;
        }

        sessions.value = String(count);
        minutes.value = String(length);
        revision += 1;
        synchronize(false);
        status.textContent =
          "Đã nạp " + count + " × " + length +
          " và đồng bộ quy tắc; snapshot trước không bị ghi đè.";
      }

      function dispose() {
        if (disposed) {
          return;
        }
        disposed = true;
        composing.clear();
        controller.abort();

        // Không để thông báo của lần mount cũ ở lại trên control.
        minutes.setCustomValidity("");
        for (const field of fields) {
          field.removeAttribute("aria-invalid");
          errorNodes.get(field).textContent = "";
        }
        controls.disabled = true;
        disposeButton.disabled = true;
        diagnostics.textContent =
          "Đã kết thúc instance. Không tiếp tục đọc cờ từ các handler cũ.";
        status.textContent =
          "Đã gỡ hành vi. Nội dung và snapshot cũ còn để đọc.";
      }

      for (const field of fields) {
        listen(field, "input", onEdit);
        listen(field, "change", onEdit);
        listen(field, "compositionstart", onCompositionStart);
        listen(field, "compositionend", onCompositionEnd);
      }

      listen(check, "click", onCheck);
      listen(report, "click", onReport);
      listen(validPreset, "click", function () {
        applyPreset(3, 60);
      });
      listen(invalidPreset, "click", function () {
        applyPreset(5, 60);
      });
      listen(initial, "click", function () {
        applyPreset(2, 60);
      });
      listen(disposeButton, "click", dispose);
      listen(form, "submit", function (event) {
        event.preventDefault();
        if (!disposed) {
          status.textContent =
            "Phòng thử không gửi form. Dùng nút Kiểm tra kế hoạch.";
        }
      });

      synchronize(false);
      return dispose;
    }

    mountCustomValidityLab(document.querySelector("#lab"));
  </script>
</body>
</html>
```

### Đọc các quyết định của ví dụ

**Chỉ một trường nhận lỗi tùy chỉnh.** Ô phút nhận kết quả của quy tắc tổng. Ô số buổi giữ lỗi native riêng. Cả hai ô đều được nghe vì cùng ảnh hưởng tổng.

**Xóa phần cũ trước khi hỏi native.** `synchronize` xóa custom message ở ô phút rồi mới đọc `validity.valid`. Trong phạm vi demo, sau bước xóa, không còn custom message khác trên ô phút cần giữ. Với hệ thống có nhiều quy tắc, phải dùng bộ tổng hợp thay vì bê giả định này sang mọi control.

**Chỉ tính tích khi cả hai số đã có nghĩa.** `nativePlan` kiểm tra các control còn là ứng viên, cờ hợp lệ và miền số của model. Nó không làm `Number("")`, không lấy một đoạn đầu của chuỗi bằng `parseInt`, và không tự làm tròn 17 thành 15. Khi đầu vào chưa đúng, lỗi native được giữ vai trò của nó.

**Không trộn kết quả hiện tại với snapshot cũ.** Nhập lại chỉ đổi bảng trạng thái hiện tại. Snapshot đã được nhận là record chứa các số nguyên thủy tại lần bấm trước. Nó không giữ `ValidityState` sống, Event hay tham chiếu input làm lịch sử.

**Ghi bằng mã cũng có đường đồng bộ.** Nút nạp mẫu gán property rồi gọi `synchronize` một lần sau khi cả hai giá trị đã được gán. Nó không cần phát một sự kiện `input` giả để nhờ listener cập nhật.

**Không đưa lỗi ra quá sớm.** Ban đầu bảng cờ có thể quan sát được nhưng lỗi cạnh ô chưa bị bật. Sau lần bấm kiểm tra hoặc báo native, `revealed` được giữ để lỗi bên cạnh cập nhật khi sửa. Các vùng lỗi không phải live region nói liên tục theo từng ký tự; status chỉ tóm tắt các tác vụ rõ ràng.

**Dọn đúng trách nhiệm.** Cleanup abort 15 đăng ký mà instance tạo, xóa custom message của chính nó, bỏ trạng thái ARIA mà chính nó áp dụng và khóa các control mẫu. Không đọc hoặc xóa form khác. Gọi cleanup lần hai là no-op.

Không dùng kết quả mock của các hàm làm bằng chứng rằng tooltip, focus hay giao tiếp với bộ gõ hoạt động như nhau trên mọi hệ điều hành. Những phần đó cần được thử trong trình duyệt thật.

## 6. Tự quan sát từng nhánh mà không đổi nhiều điều một lúc

Mỗi dòng dưới đây bắt đầu bằng một lần tải trang mới, trừ chuỗi bước được ghi rõ. Các ca không cộng dồn bộ đếm snapshot của nhau.

| Ca | Thao tác | Đầu ra cần có |
| --- | --- | --- |
| Khởi tạo | Giữ 2 và 60 | Phase ready, total 120, customError false |
| Chỉ tính lỗi riêng | Bấm Nạp 5 × 60 | Phase business, total 300, customError của phút true; chưa có snapshot |
| Báo lỗi | Từ ca 5 × 60, bấm Báo lỗi native | Yêu cầu phản hồi native, lỗi cạnh ô được mở; chưa nhận snapshot |
| Sửa trường phụ thuộc | Từ 5 × 60, sửa số buổi thành 3 | Lỗi tổng cũ biến mất; total 180; customError false |
| Không xóa lỗi native | Đặt phút thành 17 | Phase native, stepMismatch true, customError false, total null |
| Thiếu số | Xóa số buổi | valueMissing ở số buổi; quy tắc tổng không nhận đầu vào |
| Biên đạt | Đặt 4 × 60 rồi Kiểm tra | Snapshot 240 được nhận |
| Biên không đạt | Đặt 5 × 60 rồi Kiểm tra | Không tạo snapshot 300 |
| Lịch sử độc lập | Nhận 3 × 60, sau đó nạp 5 × 60 | Snapshot cũ còn 180; bảng hiện tại báo lỗi 300 |
| Dọn instance | Khi đang 5 × 60, bấm Gỡ | Custom message cũ bị xóa; control mẫu bị khóa; snapshot cũ không bị xóa |

Không dùng lời văn native chính xác như một phần của tiêu chí “PASS”. Chẳng hạn một trình duyệt có thể nói về bước gần nhất bằng ngôn ngữ khác. Tiêu chí ổn định của ca 17 phút là trạng thái native không đạt và lỗi tùy chỉnh không che nó.

Hai biên đặc biệt đáng thử:

- Đang có lỗi 300 phút, sửa số buổi xuống 3 mà không chạm ô phút. Nếu lỗi không mất, danh sách phụ thuộc đang thiếu.
- Đang 3 × 60, nhập số phút sai bước. Kết quả phải chuyển sang lỗi native, không giữ câu “tổng vượt 240” từ một ca trước.

Ở input số, khả năng gõ ký tự không tạo thành số và cờ `badInput` phụ thuộc hành vi biên tập của trình duyệt. Không yêu cầu fixture gán `value` bằng một chuỗi bất kỳ phải tạo đúng cùng trạng thái với thao tác gõ thật.

## 7. Những đường cập nhật khác cũng phải có chính sách

### Khi nạp dữ liệu vào form

Mã nạp bản nháp cần cập nhật cả các control phụ thuộc rồi tính lại quy tắc. Đừng dựa vào việc gán `value` sẽ tự gọi handler `input`.

Trong ví dụ, `applyPreset` là lệnh ứng dụng thực sự. Nó vừa ghi dữ kiện, tăng revision vừa đồng bộ. Không lấy một callback DOM làm hàm nghiệp vụ có thể gọi với một Event giả thiếu dữ kiện.

Nếu thêm API công khai cho việc nạp mẫu, cho API đó nhận một record có schema; kiểm tra toàn bộ record trước khi ghi vào từng ô. Nếu field đầu đã ghi mà field sau bị từ chối, giao diện có thể rơi vào một kế hoạch nửa cũ nửa mới.

### Khi reset về mặc định

Không mặc định rằng native reset sẽ xóa mọi thông báo tùy chỉnh của mã ứng dụng. Reset control và kết quả quy tắc riêng là hai trách nhiệm cần được nối lại.

Một handler `reset` chạy trước phần mặc định của quy trình reset. Nếu đọc và tính ngay ở đó, có thể vẫn đang dùng giá trị trước reset. Với native reset, cần sắp xếp một lần đọc sau khi lượt xử lý hoàn tất, kiểm tra instance còn sống và đọc control thực tế, kể cả reset bị một listener khác hủy.

Bài mẫu tránh thêm nhánh native reset để tập trung vào custom message: nút “Về 2 × 60” là một lệnh property rõ ràng và gọi đồng bộ trực tiếp. Nó không làm thay đổi `defaultValue` trong HTML và không được đặt tên như một phép reset tổng quát.

Khi tích hợp với thành phần khác, định nghĩa “khôi phục” là về mặc định HTML, về bản đã lưu hay về snapshot sau lỗi. Không dùng chung một nhãn cho ba ý nghĩa này.

### Khi tạm ẩn hoặc vô hiệu hóa một field

`willValidate` giúp phân biệt control có tham gia constraint validation trong trạng thái hiện tại hay không. Một control bị loại khỏi quá trình kiểm tra vẫn có thể còn cờ lỗi, bao gồm custom error. Không dùng `disabled` như một cách “sửa” dữ kiện sai.

Trong ứng dụng có phần tùy chọn, cần xác định liệu quy tắc nghiệp vụ có còn áp dụng khi phần đó không được dùng. Tính lại khi trạng thái bật/tắt thay đổi; khi bật trở lại phải có kết quả mới phù hợp với giá trị hiện tại.

Đối với form nhỏ trong bài, cả hai control phải sẵn sàng thì mới có một plan. Đây là quyết định của demo, không phải một quy tắc chung rằng mọi field disabled làm mọi form không hợp lệ. Không suy rộng điều kiện `nativePlan` sang danh sách control tùy chọn.

### Khi người dùng đang composition

Việc nhập liệu có thể gồm nhiều bước biên tập trước khi người dùng chốt. Không sửa `value`, ép format hay chuyển focus chỉ để làm thông báo biến mất.

Demo theo dõi phiên composition của đúng hai ô. Trong phiên đó, nó xóa kết quả tổng cũ, đánh dấu trạng thái pending, tạm khóa các lệnh kiểm tra/nạp và không nhận một plan. Khi có sự kiện kết thúc, nó đọc lại toàn bộ giá trị hiện tại. `input.isComposing` còn được xét như một tín hiệu của lượt nhập.

Việc tạm xóa thông báo riêng trong lúc pending không phải xác nhận đạt. Chính sách nhận kế hoạch kiểm tra cả trạng thái của bộ điều phối, không chỉ nhìn một cờ đã bị bỏ.

Trên nhiều môi trường, input số không dùng bộ gõ giống textarea. Vì thế cần ghi rõ loại control, trình duyệt và bộ gõ khi thử; không hứa rằng một trace composition cố định sẽ xuất hiện ở mọi môi trường. [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event) mô tả ý nghĩa sự kiện; phần kiểm chứng thao tác thật vẫn là việc riêng.

## 8. Quy tắc nhiều nguồn và kết quả bất đồng bộ

`setCustomValidity` không nhận Promise để tự chờ một kiểm tra từ xa. Một hàm async trả về sau không làm quá trình validation đang diễn ra tự chờ.

Nếu quy tắc thực tế phụ thuộc công việc chậm, thiết kế model riêng với các trạng thái như chưa kiểm tra, đang kiểm tra, đạt và không đạt. Kết quả cần gắn với snapshot hoặc revision của dữ kiện đã kiểm tra.

Ví dụ về hợp đồng, không phải một tác vụ mạng trong bài:

- Revision 7 yêu cầu kiểm tra lịch.
- Người dùng sửa sang revision 8 trong lúc chờ.
- Kết quả của revision 7 chỉ là kết quả cũ, không được gọi `setCustomValidity` lên control hiện tại rồi nói revision 8 đã được kiểm tra.
- Một lỗi liên lạc không chứng minh quy tắc nghiệp vụ đã đạt hoặc không đạt; giao diện phải phân biệt “chưa biết” với “không hợp lệ”.
- Cleanup phải thu hồi quyền ghi của tác vụ đến muộn, kể cả công việc nền không hợp tác hủy.

Không dùng chuỗi “Đang kiểm tra…” trong custom message rồi quên bỏ nó trên một trong các nhánh lỗi hoặc hủy. Nếu chọn dùng custom error để chặn một control khi kết quả còn thiếu, phải xác định rõ nơi dọn ở mọi đường kết thúc. Nhiều ứng dụng dễ hiểu hơn khi giữ trạng thái chờ trong model và điều kiện nhận lệnh riêng.

Với nhiều quy tắc, bộ tổng hợp nên nhận mã lỗi và dữ kiện cần trình bày, không phụ thuộc vào việc dịch ngược câu tiếng Việt để biết kết quả thuộc quy tắc nào. Chuỗi thông báo là đầu ra cho con người; danh tính quy tắc và revision là dữ liệu quản lý.

Một kiểm tra phía trình duyệt chỉ hỗ trợ tương tác. Bên nhận thực tế vẫn phải kiểm tra schema, giới hạn và quyền nghiệp vụ bằng dữ liệu đáng tin cậy của chính nó. Không coi một form hiện tại không có lỗi là bằng chứng cho các điều kiện ngoài trang. Bài này không thực hiện hoặc hướng dẫn vượt các lớp kiểm tra đó.

## 9. Viết thông báo mà người dùng có thể làm theo

Thông báo “Sai” không giúp quyết định sửa ô nào. Một thông báo của quy tắc tổng nên có:

- Điều kiện không đạt: tổng vượt quỹ.
- Dữ kiện có ích: tổng hiện tại là 300 phút.
- Đích điều chỉnh: số buổi hoặc phút/buổi.
- Giới hạn cần đạt: không quá 240.

Không nói “Bạn nhập sai số buổi” nếu cả hai ô đều có thể là lựa chọn hợp lý và vấn đề thực tế là quan hệ của chúng. Gắn lỗi vào một ô là quyết định điều hướng; không biến nó thành kết luận về lỗi của người dùng.

Giữ hướng dẫn ổn định gần trường và liên kết bằng `aria-describedby`. Sau khi đã mở phản hồi, cập nhật hoặc xóa lỗi liên quan khi dữ kiện đổi. `aria-invalid` mô tả trạng thái đang muốn thông báo; nó không thay đổi `validity` và cũng không tự tạo custom message.

Không chỉ tô đỏ. Cần nhãn, nội dung lỗi có thể đọc, chỉ dẫn sửa và focus nhìn thấy được. Trong mẫu, tooltip native là một đường phụ theo yêu cầu; lỗi cạnh ô vẫn còn để đọc sau khi tooltip biến mất.

Không đưa từng dòng JSON chẩn đoán vào một live region. Bảng đó dành cho người học quan sát mô hình, còn status ngắn chỉ nói kết quả của tác vụ chủ động. Khi đưa vào sản phẩm, có thể bỏ hẳn bảng chẩn đoán.

Hướng dẫn tham khảo cho việc thông báo lỗi và gắn thông báo với control: [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/).

## 10. Kiểm tra logic và kiểm tra nền tảng là hai loại bằng chứng

Hàm `budgetMessage` có thể thử mà không có DOM. Với dữ kiện hợp lệ theo schema:

```js
console.assert(budgetMessage(3, 60) === "");
console.assert(budgetMessage(4, 60) === "");
console.assert(budgetMessage(5, 60).includes("300"));
console.assert(budgetMessage(8, 15) === "");

let rejectedBadShape = false;
try {
  budgetMessage(2, 17);
} catch (error) {
  rejectedBadShape = error instanceof TypeError;
}
console.assert(rejectedBadShape);
```

Các phép thử này xác nhận phép tính và hợp đồng của helper. Chúng không xác nhận tooltip native, native validity của input số hoặc focus trên thiết bị thật.

Bộ kiểm thử bộ điều phối có thể dùng control giả để kiểm tra:

- Thứ tự xóa custom message cũ trước khi đọc base state.
- Nhập ở số buổi cũng tính lại lỗi ở phút.
- Giá trị không giải mã được không trở thành 0, không có model mới.
- Lệnh nạp mẫu cập nhật một lần sau khi ghi đủ hai field.
- Snapshot gần nhất không biến đổi theo control.
- Khi pending, không nhận snapshot và không gọi report.
- Cleanup xóa lỗi thuộc quyền sở hữu và abort đầy đủ listener.
- Callback cũ được gọi trực tiếp trong fixture cũng trả về khi disposed.

Nhưng control giả do người viết tự mô hình hóa không phải triển khai constraint validation của trình duyệt. Phải có kiểm thử thật để kết luận về `badInput`, xử lý IME, ngôn ngữ thông báo, focus và khả năng đọc bằng công nghệ hỗ trợ.

Khi tự ghi kết quả kiểm thử, nêu đúng tầng: “helper tính tổng đạt” khác với “luồng form trong trình duyệt đạt”. Nếu chưa thử native, ghi chưa thử, không dùng số lượng assertion để thay thế bằng chứng còn thiếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Sửa số buổi đúng nhưng ô phút còn báo tổng cũ | Chỉ nghe ô đang mang lỗi; dependency số buổi không kích hoạt tính lại | Gắn đường đồng bộ cho cả hai ô; thử đổi riêng 5 × 60 thành 3 × 60 và kiểm tra custom message đã rỗng |
| Không vào nhánh xóa dù dữ kiện đúng | Đọc `validity.valid` trước khi gỡ custom error cũ; chính lỗi cũ chặn vòng tính mới | Tại chủ sở hữu, xóa thông báo cũ trước khi đọc base state rồi tính và áp dụng kết quả mới |
| Chuỗi “Hợp lệ” làm `checkValidity()` trả false | Nhầm thông báo lỗi khác rỗng với nhãn thành công | Sai: `setCustomValidity("Hợp lệ")` → đúng: `setCustomValidity("")`; đặt thông báo thành công ở phần tử văn bản riêng |
| Ô trống chỉ báo tổng sai | Tính nghiệp vụ trước native hoặc biến chuỗi trống thành số 0; phản hồi che lỗi thiếu dữ kiện | Giữ `required`, đọc cờ native và `valueAsNumber`; khi thiếu dữ kiện, giữ custom message tổng rỗng và plan là null |
| Nạp mẫu không đổi thông báo | Gán `.value` không tự gọi hàm kiểm tra do ứng dụng viết | Ghi đủ hai giá trị trong một lệnh local, tăng revision rồi gọi `synchronize(false)` một lần |
| Tooltip bật liên tục khi gõ | Đặt `reportValidity()` trong mỗi handler input; người dùng bị ngắt khi đang sửa | Input chỉ đồng bộ cờ và lỗi cạnh ô theo chính sách; để nút Báo lỗi native chủ động gọi report |
| Một quy tắc sửa xong làm mất lỗi quy tắc khác | Nhiều thành phần cùng ghi/xóa một custom message; lần ghi sau che lần trước | Cho các quy tắc trả record độc lập, tính lại toàn bộ dependency và chọn ưu tiên tại một bộ ghi duy nhất |
| Đổi `aria-invalid` nhưng form vẫn không đạt | Nhầm trạng thái trợ năng với trạng thái constraint validation | Cập nhật custom message ở lớp quy tắc; dùng ARIA chỉ để mô tả kết quả đang hiển thị, không làm bộ kiểm tra |
| Gỡ view rồi mở lại còn thông báo cũ | Chỉ bỏ DOM/listener mà chưa thu hồi custom error của lần mount cũ | Cleanup idempotent: abort listener, chặn callback cũ và xóa đúng custom message thuộc sở hữu; không xóa toàn form |
| Form không có lỗi nhưng ứng dụng chưa có kết quả | Chưa hoàn tất model hoặc kiểm tra đang chờ; native không chứng nhận quy tắc ngoài trang | Yêu cầu trạng thái ready cùng revision hiện hành trước khi nhận; biểu diễn pending/chưa biết riêng, không suy từ tooltip rỗng |

## Bài thực hành

Mỗi bài dùng bản HTML gốc mới hoặc một fixture riêng. Không mang snapshot hay cờ revealed của ca trước sang ca sau.

### Bài 1. Theo dõi đúng vòng đời custom message

Bắt đầu bằng nút Nạp 5 × 60, bấm Kiểm tra để mở lỗi, sau đó chỉ sửa số buổi thành 3.

Ghi ba thời điểm: trước khi sửa, sau input của ô số buổi và sau lần Kiểm tra tiếp theo. Với mỗi thời điểm, ghi customError ở phút, tổng hiện tại và snapshot có được tạo hay không.

Yêu cầu đầu ra: thông báo 300 phút không còn sau khi hai số tạo 180 phút; snapshot chỉ được tạo ở tác vụ Kiểm tra, không phải do input tự xác nhận.

### Bài 2. Chứng minh xóa lỗi riêng không xóa lỗi HTML

Trong ca mới, nạp 5 × 60 rồi thay phút thành 17. Quan sát phase, customError và stepMismatch.

Tiếp theo xóa ô phút. Xác định lỗi native nào phù hợp. Không thay thuộc tính HTML để ép một đầu vào không đạt thành hợp lệ.

Yêu cầu đầu ra: cả hai nhánh phải không tạo plan mới; custom message tổng được dọn để không che điều cần sửa ở đầu vào.

### Bài 3. Thêm nhiều quy tắc nhưng vẫn một bộ ghi

Giữ quỹ 240 phút và thêm một chính sách của bài tập: nếu số buổi từ 6 trở lên, mỗi buổi tối đa 30 phút. Chính sách này chỉ được tính khi hai số đã qua miền native và model.

Thiết kế helper trả các mã lỗi hoặc record trước, sau đó một điểm chọn thông báo gắn vào phút. Chọn và ghi rõ ưu tiên khi 8 × 60 vi phạm cả hai quy tắc.

Yêu cầu đầu ra: 8 × 60 bị từ chối với thông báo theo ưu tiên đã công bố; 6 × 30 đạt; sửa quy tắc này không được xóa mù kết quả của quy tắc còn lại.

### Bài 4. Bổ sung lệnh nạp record an toàn

Thay ba helper nạp cố định bằng một hàm nhận `{ sessions, minutes }`. Giữ lệnh trong phạm vi local; không gọi mạng hoặc nhận dữ liệu thật.

Thử ba record độc lập: `{ sessions: 3, minutes: 60 }`, `{ sessions: 5, minutes: 60 }` và `{ sessions: 2, minutes: 17 }`. Xác định trường hợp cuối nên bị từ chối toàn bộ trước khi ghi hay được đưa vào UI như dữ kiện cần sửa; phải chọn một hợp đồng và mô tả rõ.

Yêu cầu đầu ra: không có trạng thái field đầu đã ghi nhưng field thứ hai còn của record trước. Mỗi lần nạp được nhận đều gọi quy tắc sau khi cập nhật đủ field; không phát sự kiện người dùng giả để che việc thiếu đường đồng bộ.

### Bài 5. Hai instance và cleanup độc lập

Tạo một bản sao component với định danh DOM riêng và quỹ thời gian riêng truyền qua cấu hình. Mỗi instance phải có controller, custom-error owner và snapshot riêng.

Đặt instance A ở nhánh không đạt, instance B ở nhánh đạt. Gỡ A rồi tương tác B. Khi tích hợp nhiều instance, thay selector ID cố định bằng selector theo phần tử con và cấu hình phù hợp thay vì tạo các ID trùng.

Yêu cầu đầu ra: gỡ A không abort B, không xóa custom message của B và không đổi snapshot B. Gọi cleanup A hai lần không lỗi. Không kết luận cleanup đúng chỉ vì một nút đã disabled; đối chiếu cả đăng ký bị thu hồi và thông báo mà instance sở hữu.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Bài 1. Vòng đời thông báo và thời điểm nhận snapshot</summary>

| Thời điểm trong ca mới | customError ở phút | Tổng hiện tại | Snapshot |
| --- | --- | --- | --- |
| Sau Nạp 5 × 60 và Kiểm tra | true | 300 | Chưa có lần được nhận |
| Sau input đổi riêng số buổi thành 3 | false | 180 | Vẫn chưa có |
| Sau Kiểm tra tiếp theo | false | 180 | Lần nhận 1, tổng 180 |

Handler của số buổi gọi cùng hàm đồng bộ nên lỗi đặt ở ô phút vẫn được tính lại. Input chỉ thay trạng thái hiện tại; không gọi nhánh tạo snapshot. Không dùng việc bảng chẩn đoán đã thành 180 để suy rằng kế hoạch đã được nhận.

</details>

<details>
<summary>Bài 2. Xóa custom error không xóa lỗi native</summary>

Sau khi đổi phút thành 17 và phát sinh input, `phase = "native"`, `minutes.validity.customError = false`, `stepMismatch = true` và `totalMinutes = null`. Số 17 không nằm trên bước 15 nên helper nghiệp vụ không được gọi để công bố plan.

Khi xóa ô phút, `valueMissing = true`, customError vẫn false và phase vẫn native; `valueAsNumber` là `NaN`. Đây là ca nhập trống, không phải kết luận về mọi kiểu `badInput` của trình duyệt. Cả hai lần bấm Kiểm tra đều không tạo snapshot. Không bỏ `step` hoặc `required` để làm phép thử “đạt”.

</details>

<details>
<summary>Bài 3. Record kết quả, ưu tiên rõ và một điểm ghi</summary>

Một phương án là ưu tiên giới hạn độ dài buổi trước quỹ tổng. Helper sau chỉ nhận các số đã qua miền của bài; `budgetMessage` hiện có vẫn kiểm tra lại hợp đồng ấy:

```js
function evaluateRules(sessions, minutes) {
  const timeBudget = budgetMessage(sessions, minutes);
  const sessionLength = sessions >= 6 && minutes > 30
    ? "Từ 6 buổi trở lên, mỗi buổi tối đa 30 phút."
    : "";

  return {
    timeBudget: timeBudget,
    sessionLength: sessionLength,
  };
}

function chooseRuleMessage(record) {
  return record.sessionLength || record.timeBudget || "";
}
```

Trong đúng nhánh đã có `plan` của `synchronize`, thay dòng tính `message` bằng `const message = chooseRuleMessage(evaluateRules(plan.sessions, plan.minutes));`. Giữ nguyên điểm `minutes.setCustomValidity(message)` và cách suy `kind` từ message; không thêm bộ ghi trong từng rule. Bước dọn thông báo cũ và bước native/model vẫn chạy trước nhánh này.

- 8 × 60: record có cả lỗi tổng 480 và lỗi độ dài; thông báo được chọn là giới hạn 30 phút.
- 6 × 30: hai chuỗi đều rỗng, tổng 180, trạng thái ready.
- 5 × 60: chính sách độ dài không áp dụng, nhưng lỗi tổng 300 vẫn được chọn.
- 8 × 30: tổng 240 và mỗi buổi 30, cả hai đạt.

Phép thử 5 × 60 là bằng chứng quan trọng: một rule hết lỗi không được xóa kết quả của rule khác. Các helper chỉ trả dữ liệu; một bộ ghi áp dụng kết quả tổng hợp.

</details>

<details>
<summary>Bài 4. Từ chối record sai miền trước mọi lần ghi</summary>

Chọn hợp đồng nghiêm: record không phải hai số đúng miền bị từ chối nguyên khối; record đúng miền nhưng vượt quỹ được nạp để UI giải thích lỗi nghiệp vụ. Đặt hàm sau bên trong `mountCustomValidityLab`, thay `applyPreset`:

```js
function applyRecord(record) {
  if (
    disposed || composing.size > 0 ||
    (lastState && lastState.kind === "pending")
  ) {
    return false;
  }

  if (record === null || typeof record !== "object") {
    return false;
  }

  const count = record.sessions;
  const length = record.minutes;
  if (
    !Number.isInteger(count) || count < 1 || count > 8 ||
    !Number.isInteger(length) || length < 15 || length > 120 ||
    length % 15 !== 0
  ) {
    return false;
  }

  sessions.value = String(count);
  minutes.value = String(length);
  revision += 1;
  synchronize(false);
  status.textContent =
    "Đã nạp record local; snapshot trước không bị ghi đè.";
  return true;
}
```

Đổi ba handler nút mẫu thành lời gọi `applyRecord({ sessions: 3, minutes: 60 })`, `applyRecord({ sessions: 5, minutes: 60 })` và `applyRecord({ sessions: 2, minutes: 60 })`. Đây là record thuần giả định trong bài, không phải bộ nạp đối tượng bên ngoài tùy ý.

Trong ba fixture độc lập khởi đầu 2 × 60: record 3 × 60 trả true, phase ready, tổng 180; record 5 × 60 trả true, phase business, tổng 300 và chưa được nhận; record 2 × 17 trả false, cả hai value, revision và snapshot giữ nguyên. Không có `await`, sự kiện giả hay lần đồng bộ chen giữa hai phép gán, nên observer của component chỉ được cập nhật sau khi đủ hai field. Hợp đồng nguyên khối này dành cho đường lệnh nạp; người dùng nhập trực tiếp 17 vẫn được giữ trong ô để sửa và nhận lỗi native như Bài 2.

</details>

<details>
<summary>Bài 5. Cấu hình thực sự và vòng đời tách biệt</summary>

Một lời giải đạt cần thay cả điểm tính quy tắc lẫn các tham chiếu giao diện, không chỉ nhân đôi HTML:

1. Đổi factory thành `mountCustomValidityLab(root, { maxMinutes })`; kiểm tra `maxMinutes` là số nguyên dương trước khi mount. Truyền quỹ này vào helper nghiệp vụ, dùng nó ở phép so sánh tổng và trong thông báo thay cho mọi hằng 240 thuộc quy tắc quỹ. Các giới hạn 1–8 và 15–120 của từng ô vẫn giữ nguyên.
2. Dùng selector theo root, ví dụ `[data-field="minutes"]` và `[data-action="check"]`. Các thuộc tính `id`, `for` và `aria-describedby` vẫn phải có giá trị riêng theo instance để nhãn và thông báo không liên kết nhầm. Ghi hướng dẫn quỹ của từng instance bằng `textContent`.
3. Đặt `AbortController`, tập composing, revision, acceptedCount, trạng thái revealed và map lỗi bên trong mỗi lần gọi factory như bản mẫu. Không chia sẻ một controller hoặc mảng field toàn cục.
4. Cleanup đóng trên đúng root và đúng ô phút của instance. Giữ cờ disposed và bước return sớm để lần gọi thứ hai không làm gì; callback cũ cũng phải kiểm tra cờ này.

Ca nghiệm thu độc lập: A dùng quỹ 240, B dùng quỹ 360; cùng nạp 5 × 60. A phải có customError và không nhận snapshot, B phải ready và nhận snapshot tổng 300 khi bấm Kiểm tra. Lưu snapshot B, gọi cleanup A hai lần rồi đổi B thành 4 × 60: B còn cập nhật tổng 240, snapshot cũ vẫn là 300 cho đến lần Kiểm tra tiếp theo. Sau đó B nhận lần thứ hai với 240.

Trong fixture có thể đếm các listener bị abort và gọi trực tiếp callback cũ của A để xác nhận không còn ghi. Việc nút A bị disabled chỉ là một dấu hiệu UI, không tự chứng minh quyền ghi và listener đã được thu hồi. Chỉ dọn custom message mà instance sở hữu, không quét cả document.

</details>

## Câu hỏi tự kiểm tra

1. `setCustomValidity(" ")` và `setCustomValidity("")` có cùng ý nghĩa không? Phương thức có trả về Boolean hợp lệ không?
2. Sau khi xóa custom message, vì sao `customError` có thể false nhưng `validity.valid` vẫn false?
3. Vì sao một quy tắc có lỗi gắn ở ô phút lại phải nghe cả ô số buổi? Khi có hai rule, ai nên gọi phương thức ghi?
4. Đọc `validity.valid`, gọi `checkValidity()` và gọi `reportValidity()` khác nhau ở tác dụng quan sát được nào?
5. Một snapshot 120 phút còn hiển thị trong khi dữ kiện hiện tại đã là 300 phút. Đây có nhất thiết là lỗi không, và revision giúp tránh nhận nhầm như thế nào?
6. Nếu `validationMessage` rỗng hoặc `aria-invalid` đã bị gỡ, có đủ bằng chứng để nhận một kế hoạch đang pending hay không?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Câu 1. Thông báo lỗi và giá trị trả về</summary>

Không giống nhau: dấu cách vẫn là chuỗi khác rỗng, vì vậy đặt custom error; chuỗi rỗng mới dọn phần lỗi này. Phương thức trả `undefined`, không phải kết quả kiểm tra Boolean. Muốn biết trạng thái phải đọc đúng cờ hoặc chủ động gọi API kiểm tra phù hợp.

</details>

<details>
<summary>Câu 2. Các lớp lỗi còn độc lập</summary>

`customError = false` chỉ nói không còn thông báo lỗi riêng. Ô bắt buộc đang trống, số ngoài khoảng hoặc sai step vẫn có thể mang lỗi native nên valid vẫn false. Chẳng hạn phút bằng 17 vẫn sai bước 15 sau khi xóa message tổng.

</details>

<details>
<summary>Câu 3. Dependency và chủ sở hữu</summary>

Tổng là tích của cả hai ô, nên đổi bất kỳ thừa số nào cũng có thể đổi kết quả dù vị trí hiển thị lỗi không đổi. Các rule trả kết quả riêng cho một bộ tổng hợp; một điểm có quyền sở hữu chọn ưu tiên và ghi message, tránh một rule dọn mất lỗi của rule khác.

</details>

<details>
<summary>Câu 4. Đọc trạng thái, kiểm tra và báo lỗi</summary>

Đọc cờ không yêu cầu chạy quá trình kiểm tra có sự kiện. `checkValidity()` trả Boolean và phát `invalid` ở control không đạt thuộc phạm vi kiểm tra; nó không phải yêu cầu tooltip như report. `reportValidity()` thực hiện kiểm tra và yêu cầu phản hồi native đối với lỗi không bị hủy; giao diện cụ thể phụ thuộc trình duyệt. Cả hai không tự tính lại rule JavaScript chưa được đồng bộ.

</details>

<details>
<summary>Câu 5. Lịch sử không phải trạng thái hiện tại</summary>

Không nhất thiết: snapshot hợp lệ gần nhất là bản chụp lịch sử, còn custom message phải phản ánh dữ kiện hiện tại. UI cần ghi rõ hai vai trò. Mỗi lần đầu vào đổi tăng revision; nếu callback trong quá trình kiểm tra làm revision đổi, vé của lần kiểm tra cũ không còn khớp và không được nhận snapshot. Tác vụ chậm cũng cần gắn kết quả với đúng revision, không chỉ nhìn các value khi kết quả về.

</details>

<details>
<summary>Câu 6. Phản hồi rỗng không chứng nhận đủ điều kiện</summary>

Không đủ. Message có thể rỗng vì control không là candidate, hoặc thành phần cố ý dọn lỗi cũ trong pending; ARIA chỉ phản ánh cách trình bày. Điều kiện nhận còn đòi hỏi native, model, quy tắc hiện tại và trạng thái ready cùng revision đúng. Trong demo, pending không có plan và lệnh nhận bị chặn riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Custom message chỉ chứa lỗi; nhánh đạt luôn đặt đúng chuỗi rỗng, không dùng “Hợp lệ” hoặc dấu cách.
- [ ] Chỉ một chủ sở hữu ghi thông báo ở ô phút; nhiều rule được tổng hợp và có thứ tự ưu tiên kiểm thử được.
- [ ] Mọi thay đổi ở số buổi lẫn phút đều đi qua đồng bộ, kể cả lệnh gán value local.
- [ ] Lỗi riêng cũ được gỡ trước khi đọc base state; ca 5 × 60 → 3 × 60 không giữ lỗi 300.
- [ ] Ca thiếu giá trị, ngoài khoảng và sai bước dừng ở native/model, không công bố plan hoặc thay ràng buộc để ép đạt.
- [ ] Biên 4 × 60 đạt 240; 5 × 60 bị chặn ở tổng 300 và thông báo nêu hành động sửa.
- [ ] Input và nạp mẫu không tự nhận snapshot; chỉ nút Kiểm tra tạo bản chụp hợp lệ ở revision hiện tại.
- [ ] Báo lỗi native không tạo snapshot, không được gọi dồn theo từng lần gõ và không bị gọi đệ quy từ invalid.
- [ ] Pending/composition chặn nhận và report; kết thúc hoặc hủy composition dẫn tới lần đánh giá theo dữ kiện hiện tại.
- [ ] Lỗi đọc được cạnh ô có liên kết ARIA, nhãn và focus nhìn thấy; không chỉ dựa vào màu hay tooltip.
- [ ] Cleanup abort listener, chặn callback cũ, xóa đúng message sở hữu và gọi hai lần an toàn; instance khác không bị tác động.
- [ ] Phòng thử chỉ dùng số liệu giả local, không gửi/lưu dữ liệu; kết quả test helper được tách khỏi kiểm thử native, IME và trợ năng thật.

## Kết luận

Một thông báo tùy chỉnh là trạng thái có tuổi thọ, không phải một câu chữ gắn một lần rồi quên. Hãy xác định chủ sở hữu duy nhất, cập nhật khi bất kỳ dependency nào thay đổi, bỏ phần lỗi cũ trước khi đánh giá lại đúng lớp và chỉ công bố một kết quả khi dữ kiện hiện tại đã được kiểm tra.

`setCustomValidity("")` trả lại trách nhiệm cho các ràng buộc còn lại; nó không làm các ràng buộc đó biến mất. Khi giữ được sự tách biệt này, thông báo riêng có thể giải thích quan hệ nghiệp vụ mà không làm mất semantics của form native.

## Tài liệu tham khảo

- [WHATWG HTML: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api): nguồn chuẩn để đối chiếu trạng thái custom error, candidate, kiểm tra và báo lỗi.
- [MDN: HTMLInputElement.setCustomValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity): cú pháp, giá trị trả về và việc xóa bằng chuỗi rỗng.
- [MDN: ValidityState.customError](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/customError): phân biệt cờ lỗi riêng với các loại lỗi khác.
- [MDN: HTMLInputElement.validationMessage](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/validationMessage): ý nghĩa của thông báo hiện tại và chuỗi rỗng.
- [MDN: HTMLInputElement.checkValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/checkValidity): kết quả Boolean và sự kiện invalid.
- [MDN: HTMLInputElement.reportValidity](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/reportValidity): kiểm tra kèm phản hồi native theo hợp đồng API.
- [MDN: Using HTML form validation and the Constraint Validation API](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): bối cảnh phối hợp ràng buộc HTML với quy tắc phức hợp; dùng để tra thêm, không thay kiểm tra nghiệp vụ phía nhận.
- [MDN: compositionend event](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): ý nghĩa điểm kết thúc phiên composition và giới hạn khi suy từ trace.
- [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/): hướng dẫn phản hồi lỗi bằng văn bản, liên kết với control và thông báo kết quả.

