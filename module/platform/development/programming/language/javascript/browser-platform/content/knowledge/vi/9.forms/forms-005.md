# Gửi biểu mẫu với submitter, requestSubmit và submit

> **Trọng tâm bài học:** Đưa nút submit và requestSubmit vào một điểm tiếp nhận chung, đọc đúng submitter rồi chụp dữ liệu của lượt. **Nguyên tắc cốt lõi:** Yêu cầu gửi, chấp nhận công việc và hoàn tất nghiệp vụ là ba mốc khác nhau; chỉ lượt còn quyền sở hữu mới được công bố kết quả đến muộn.

## Mục tiêu học tập

- Phân biệt kích hoạt nút native, requestSubmit có hoặc không có nút và hợp đồng riêng của submit.
- Xác định submitter từ dữ kiện của lượt, kể cả nút ngoài cây con và trường hợp null.
- Kiểm chứng đường validation dừng trước submit, thay vì suy kết quả từ giá trị trả về API.
- Chụp entry của nút gửi trước khi đặt disabled và giải mã chúng thành model độc lập với DOM.
- Thiết kế single-flight, hủy khi chỉnh sửa và cleanup không cho kết quả cũ mở khóa lượt mới.
- Chọn kiểm thử hàm, mock hoặc trình duyệt thật phù hợp với kết luận cần chứng minh.

Một biểu mẫu có thể đi tới cùng một nghiệp vụ từ nhiều đường: người học bấm nút chính, kích hoạt nút bằng bàn phím, dùng cơ chế gửi ngầm của trình duyệt, hoặc bấm một nút công cụ để mã yêu cầu gửi. Nếu mỗi nút tự đọc dữ liệu và tự thực hiện công việc trong `click`, các đường ấy rất dễ cho kết quả khác nhau. Có đường không chạy validation, có đường không biết người dùng chọn mục đích nào, có đường chạy công việc hai lần.

Bài này xây dựng một mô hình khác: HTML mô tả điều khiển và ràng buộc; `submit` trên form là điểm tiếp nhận chung; `SubmitEvent.submitter` cho biết nút gửi của lượt; `requestSubmit()` đưa yêu cầu bằng mã vào đúng quy trình; còn công việc chậm có vòng đời riêng. Kết quả học tập được quan sát bằng một phòng thử hoàn toàn cục bộ, không gửi dữ liệu ra máy chủ.

Bạn cần biết cách chọn phần tử DOM, đăng ký listener, dùng `preventDefault()`, đọc `value` và xử lý Promise. Ví dụ dùng tên bài học giả, không cần tài khoản, email hay dữ liệu riêng tư. Mọi số lượt trong bài là số liệu của mô hình thử, không phải số đo hiệu năng hay cam kết về thời gian trình duyệt.

## 1. Tách yêu cầu gửi, sự kiện submit và kết quả nghiệp vụ

Từ “gửi” thường được dùng cho ba điều không giống nhau:

- **Yêu cầu bắt đầu quy trình:** chẳng hạn kích hoạt một nút submit hoặc gọi `requestSubmit()`.
- **Sự kiện được giao:** form đã tới bước phát `submit`; mã ứng dụng có thể hủy hành vi mặc định.
- **Kết quả cuối:** ứng dụng đã nhận được xác nhận của nơi xử lý, hoặc đã hoàn tất việc cục bộ mà nó hứa.

Không có phép suy luận “hàm đã trả về nên máy chủ đã lưu”. Một lời gọi API nền tảng và một biên nhận nghiệp vụ phải được biểu diễn bằng hai dữ kiện riêng.

### Ba đường thường gặp

| Đường khởi đầu | Vai trò | Điều cần giữ đúng |
| --- | --- | --- |
| Nút HTML `type="submit"` | Đường gửi native từ điều khiển | Đặt đúng form owner và mục đích của nút |
| `form.requestSubmit(nút)` | Yêu cầu bằng mã sử dụng một nút gửi cụ thể | Nút phải là submit button thuộc form đó |
| `form.requestSubmit()` | Yêu cầu bằng mã không chọn một nút gửi | Ứng dụng phải có chính sách cho trường hợp không có submitter button |

Trong đường gửi thông thường, trình duyệt xét interactive constraint validation trước khi giao `submit`. Nếu dữ liệu không thỏa ràng buộc được áp dụng, việc gửi dừng ở validation; không nên chờ listener `submit` để biết mọi lần người dùng thử. Khi sự kiện được giao, nó nằm ở form, không phải ở nút. [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event)

`requestSubmit()` không phát một `click` để chạy toàn bộ mã trong listener click của nút mà bạn chọn. Hãy hiểu sự tương tự với nút submit ở mức quy trình gửi: chọn submitter, xét validation và giao submit nếu đi tới bước ấy. Nếu nghiệp vụ chỉ nằm trong `click` của nút, việc đổi sang requestSubmit sẽ bộc lộ thiết kế thiếu điểm vào chung.

Khung xử lý sau chỉ minh họa trách nhiệm đồng bộ. Nó giả định `form` là HTMLFormElement đã được lấy đúng và phần hiển thị nằm trong cùng một view:

```js
function installSubmissionPreview(form, showPreview) {
  function onSubmit(event) {
    event.preventDefault();

    if (event.target !== form || !event.defaultPrevented) {
      return;
    }

    const submitter = event.submitter ?? null;
    showPreview({
      submitterId: submitter === null ? null : submitter.id,
      acceptedForPreview: true
    });
  }

  form.addEventListener("submit", onSubmit);
  return () => form.removeEventListener("submit", onSubmit);
}
```

Khung này chưa đọc schema dữ liệu, chưa có kiểm soát gửi trùng và chưa quản lý việc chậm; nó không phải mẫu gửi lên server. Giá trị `acceptedForPreview` cũng chỉ do hàm mẫu đặt, không phải ý nghĩa sẵn có của SubmitEvent.

Nếu view dùng nhiều form, cài một bộ điều khiển cho từng form hoặc định tuyến theo form rõ ràng. Không gắn một handler tài liệu rồi coi mọi sự kiện có tên submit là cùng một nghiệp vụ.

### Sơ đồ ranh giới từ yêu cầu tới kết quả

Sơ đồ tách đường nền tảng khỏi phần tiếp nhận của phòng thử. Nhánh validation ở đây dùng chính sách chung của các nút mẫu; không mô tả mọi cấu hình gửi của mọi form.

```mermaid
flowchart TD
    A["Kích hoạt nút submit hoặc gọi requestSubmit"] --> B["Nền tảng xét validation áp dụng"]
    B --> C{"Đạt ràng buộc HTML?"}
    C -->|Không| D["Báo invalid theo control; chưa giao submit"]
    C -->|Có| E["Giao submit với submitter button hoặc null"]
    E --> F["Handler hủy mặc định đồng bộ"]
    F --> G{"Instance còn sống, không bận và route hợp lệ?"}
    G -->|Không| X["Không nhận job mới"]
    G -->|Có| H["Đọc validity hiện tại, chụp FormData và giải mã"]
    H --> I{"Dữ liệu đúng schema?"}
    I -->|Không| X
    I -->|Có| J["Giữ job và revision rồi mới khóa nút gửi"]
    J --> K["Chờ nơi nhận giả lập của đúng snapshot"]
    K --> L{"Job còn sở hữu quyền cập nhật?"}
    L -->|Không| M["Bỏ kết quả; finally cũ không mở khóa job mới"]
    L -->|Có| N["Công bố thành công hoặc lỗi của lượt rồi nhả busy"]
    O["Chỉnh sửa, hủy, pagehide hoặc dispose"] --> P["Bỏ active trước và abort công việc cũ"]
    P --> M
```

API trả về không phải một nhánh thành công của nghiệp vụ trong sơ đồ. Việc nhận hay từ chối một job chỉ được tính ở handler; kết quả chỉ được tính sau khi Promise hoàn tất và điều kiện sở hữu còn đúng.

## 2. Submitter là nút của lượt gửi, không phải phần tử đang giữ focus

`event.target` của một submit event native là form. `event.currentTarget` là nơi listener đang được gọi. `event.submitter` mới trả lời câu hỏi “nút gửi nào đã tạo lượt này?”. Giá trị submitter có thể là `null` khi lượt gửi không được khởi đầu bởi một nút. [MDN: SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)

Đừng thay submitter bằng:

- `document.activeElement`: focus có thể ở ô nhập, ở nút công cụ, hoặc đã đổi vì validation.
- “Nút được bấm gần nhất”: một lượt gửi sau đó có thể tới từ bàn phím hay từ mã.
- Nút đầu tiên tìm thấy trong DOM: đó là lựa chọn của mã truy vấn, không phải dữ kiện của sự kiện hiện tại.
- Chuỗi nhãn hiển thị: nhãn có thể đổi khi dịch giao diện; dùng giá trị nghiệp vụ có schema riêng.

### Mục đích của nút nên là dữ liệu có giới hạn

Giả sử form có hai mục đích cục bộ là “Luyện tập” và “Ôn lại”. Hai nút có thể cùng tên `intent` nhưng khác `value`. Ở bộ điều khiển của phòng thử, một Map còn liên kết **đúng object nút** với mục đích đã được cho phép. Cách này làm quy tắc định tuyến dễ đọc: không phải bất kỳ phần tử nào mang giá trị `review` cũng được nhận làm nút của instance.

Không nên diễn giải Map ấy thành cơ chế cấp quyền. Client vẫn là nơi cần xử lý trạng thái giao diện, không phải nơi xác nhận người dùng có quyền thay dữ liệu của hệ thống. Bài chỉ sử dụng các bản ghi cục bộ giả.

### Nút ở ngoài cây con vẫn có thể thuộc form

Một submit button đặt ngoài form có thể khai báo thuộc tính `form` trỏ tới ID của form. Khi kiểm tra một nút cho `requestSubmit`, quan hệ quan trọng là `button.form === form`, không chỉ `form.contains(button)`. Trong một trang có nhiều instance, ID phải duy nhất; một thuộc tính form trỏ nhầm sẽ tạo quan hệ sở hữu khác với bố cục nhìn thấy. [MDN: button](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)

Ví dụ đầy đủ có một nút như vậy để người học quan sát cùng một điểm tiếp nhận submit mà không cần chuyển nút vào trong form.

### Không chọn nút là một quyết định riêng

`requestSubmit()` không tham số không có nghĩa “hãy tự bấm nút đầu tiên”. Theo thuật toán nền tảng, form được dùng làm submitter nội bộ; ở SubmitEvent, submitter button của trường hợp này là `null`. Ngược lại, khi môi trường hỗ trợ gửi ngầm từ một ô nhập và có nút mặc định, quy trình gửi ngầm có thể kích hoạt nút mặc định đó. Hai đường không nên bị gộp vào một bảng dự đoán. [HTML Standard: requestSubmit](https://html.spec.whatwg.org/multipage/forms.html#dom-form-requestsubmit) [HTML Standard: implicit submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#implicit-submission)

Phòng thử chọn chính sách rõ: không có submitter button thì mục đích ứng dụng là `practice`, đồng thời nguồn vẫn được ghi là `null`. Nó không tạo một nút giả và không chèn thêm `intent` vào entry list để làm lịch sử trông giống một lần bấm nút.

## 3. Chọn API theo hợp đồng, không theo tên gần giống

### RequestSubmit cho đường gửi bằng mã

Khi một nút công cụ cần yêu cầu quy trình gửi với mục đích “Ôn lại”, hãy giữ tham chiếu tới nút gửi chính thức rồi yêu cầu bằng nút đó. Hàm dưới giả định form và nút đã được truy vấn, kiểm tra và gắn vào cùng một instance:

```js
function requestReview(form, reviewButton) {
  if (typeof form.requestSubmit !== "function") {
    return { requested: false, reason: "Dùng nút gửi native của biểu mẫu." };
  }

  if (
    !(reviewButton instanceof HTMLButtonElement) ||
    reviewButton.type !== "submit" ||
    reviewButton.form !== form ||
    reviewButton.disabled
  ) {
    return { requested: false, reason: "Nút Ôn lại không dùng được cho form này." };
  }

  form.requestSubmit(reviewButton);
  return { requested: true, reason: "Đã yêu cầu, chưa xác nhận kết quả nghiệp vụ." };
}
```

Đây là helper cho nút button trong cùng realm của trang mẫu, không phải bộ nhận mọi loại submit control. Nếu thiết kế còn dùng input submit hay input image, hợp đồng phải xét riêng loại control và dữ liệu tương ứng.

`requestSubmit` trả về `undefined`, không trả Promise và không trả cờ “đã qua validation”. Không dùng `await form.requestSubmit(...)` như cách chờ server. Khi ràng buộc không đạt, bạn vẫn có thể nhận undefined mà không có submit event. [MDN: requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)

API có thể ném lỗi nếu đối số không phải submit button hoặc không thuộc form gọi nó. Đây là dấu hiệu tham chiếu hoặc cấu trúc bị sai. Kiểm tra điều kiện của instance để báo lỗi có ý nghĩa; đừng bắt mọi lỗi rồi tự chuyển sang một đường gửi có hành vi khác.

### Vì sao submit() không phải fallback tương đương?

`HTMLFormElement.submit()` là API khác: nó đi thẳng vào đường gửi không phát submit event và không chạy interactive constraint validation như requestSubmit. Do vậy thay requestSubmit bằng submit sẽ làm mất những điểm kiểm soát mà ứng dụng vừa thiết kế. [MDN: submit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit)

Bài không đưa một nút thực thi submit() để thử bỏ các bước ấy. Mục tiêu là nhận biết sự khác biệt để bảo vệ hợp đồng ứng dụng, không xây đường tránh validation. Nếu môi trường thiếu requestSubmit, phòng thử chỉ tắt các nút API và giữ nút gửi HTML native.

Một lỗi bảo trì khác là đặt name hoặc id của control trùng với thành viên API của form. Hãy dùng tên nghiệp vụ như `lessonTitle`, `rounds`, `intent` thay vì các tên API. Khi phát hiện thành viên không phải hàm, sửa schema đặt tên và kiểm tra tham chiếu; không che vấn đề bằng một đường gọi khó nhìn thấy trong mã.

### Đừng phát Event để thay quy trình gửi

Tự tạo một Event hoặc SubmitEvent rồi dispatch chỉ gọi cơ chế phân phối sự kiện. Nó không thay thế toàn bộ quy trình native mà bài đang học. Phép thử tích hợp đúng cần thao tác với form hoặc API của form; phép thử handler bằng mock chỉ chứng minh logic ứng dụng trong các điều kiện mock cung cấp.

## 4. Chụp dữ liệu trước khi đổi trạng thái giao diện

Khi ứng dụng hủy hành vi mặc định để xử lý riêng, dữ liệu của lượt nên được chụp trong phần đồng bộ của handler. Tại thời điểm đó, submitter và các control chưa bị vô hiệu hóa cho trạng thái bận.

`new FormData(form, submitter)` tạo dữ liệu từ form và có thể đưa entry của nút gửi được chỉ định vào. Chỉ truyền submitter thuộc form; nếu không có nút thì dùng `new FormData(form)`. Đây là thao tác dựng dữ liệu, không phải thao tác gửi mạng. [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData)

Cần phân biệt ba hình dạng:

1. **Entry list thô:** các cặp name/value thu được từ control ở thời điểm chụp.
2. **Model ứng dụng:** dữ liệu đã được kiểm tra và chuyển kiểu theo quy tắc của bài.
3. **Kết quả xử lý:** biên nhận gắn với đúng model đó, không tự đọc lại form về sau.

Trong phòng thử, entry thô vẫn giữ `lessonTitle` đúng như control, còn model cục bộ có thể dùng bản đã trim để không nhận tên toàn khoảng trắng. Mã không gán ngược bản trim vào input đang được biên tập. Thao tác trình bày kết quả cũng không lấy việc sửa văn bản làm nhiệm vụ phụ.

Dữ liệu có thể có nhiều entry cùng tên. Bài chỉ cho phép đúng một entry cho từng trường mẫu; bộ giải mã dùng `getAll` để kiểm chứng số lượng, thay vì lặng lẽ chọn một giá trị khi cấu trúc bị thay. Quy tắc nhỏ này giúp tách “form hiện có giá trị” khỏi “form còn đúng schema mà bộ điều khiển nhận”.

Việc khóa nút gửi diễn ra **sau** khi tạo FormData và model. Không khóa cả fieldset trước rồi mới dựng dữ liệu: control ở trạng thái disabled có thể không có trong dữ liệu thu được. Ở mẫu, input vẫn cho phép sửa trong lúc nơi nhận giả lập đang chờ, nhưng sửa dữ liệu sẽ hủy quyền hoàn tất của lượt cũ.

## 5. Ví dụ hoàn chỉnh: một form, nhiều đường yêu cầu, một nơi nhận cục bộ

### Phạm vi thử nghiệm

Tạo file `submission-lab.html` bằng toàn bộ mã sau và mở trong trình duyệt hiện đại hỗ trợ dialog, SubmitEvent, requestSubmit và FormData có submitter. Phòng thử không gọi Fetch, không lưu storage và không đọc dữ liệu ngoài các control của nó. Chỉ nhập tên bài mẫu.

Có một lớp an toàn độc lập với listener: form dùng `method="dialog"` bên trong một dialog không modal. Đường native này đóng dialog thay vì gửi dữ liệu qua mạng; handler của phòng thử hủy nó để giữ bảng thử hiển thị. Đây là lựa chọn riêng cho bài thực hành không có server, không phải cấu hình form gửi dữ liệu của ứng dụng thật. [MDN: dialog và method dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)

Fieldset và nút công cụ ban đầu disabled. Chỉ sau khi handler được gắn xong, mã mới cho phép thao tác. Nếu không chạy được JavaScript, phòng thử giữ nguyên thông báo chưa khởi tạo.

Đầu vào ban đầu:

- Tên bài: `DOM cơ bản`.
- Chủ đề: `dom`.
- Số vòng: `2`.
- Không có lượt nhận đang chờ, mọi bộ đếm bằng 0.
- Mỗi lượt nhận giả lập đợi khoảng 900 ms; timer không bảo đảm thực thi chính xác tại mốc đó.
- Ô “Giả lập một lỗi” không được chọn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử gửi biểu mẫu cục bộ</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif;
      color: #182536;
      background: #f5f7fb;
    }
    dialog[open] {
      position: static;
      box-sizing: border-box;
      width: 100%;
      margin: 1rem 0;
      padding: 1rem;
      border: 2px solid #506786;
      border-radius: .6rem;
      background: white;
      color: inherit;
    }
    fieldset { margin: 1rem 0; }
    label { display: block; margin: .7rem 0; }
    input, select, button { font: inherit; }
    input:not([type="checkbox"]), select {
      display: block;
      box-sizing: border-box;
      max-width: 100%;
      width: 24rem;
      padding: .4rem;
    }
    button { margin: .3rem .3rem .3rem 0; padding: .45rem .7rem; }
    :focus-visible { outline: 3px solid #8b4200; outline-offset: 3px; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: .8rem;
      background: #eef2f8;
    }
    .hint { color: #42556d; }
  </style>
</head>
<body>
  <main id="submissionLab">
    <h1>Nhiều đường yêu cầu, một lần nhận</h1>
    <p>Chỉ dùng dữ liệu bài học mẫu. Không có dữ liệu nào được gửi ra ngoài.</p>
    <p id="status" role="status">Chưa khởi tạo; các điều khiển đang khóa.</p>

    <dialog id="panel" open aria-labelledby="panelTitle">
      <h2 id="panelTitle">Biểu mẫu bài học</h2>
      <p class="hint" id="formHelp">
        Chọn mục đích bằng nút gửi. Có thể dùng bàn phím theo cơ chế native.
      </p>

      <form id="lessonForm" method="dialog" aria-describedby="formHelp">
        <fieldset id="fields" disabled>
          <legend>Dữ liệu cục bộ</legend>

          <label for="lessonTitle">Tên bài mẫu</label>
          <input id="lessonTitle" name="lessonTitle"
                 required maxlength="60" value="DOM cơ bản">

          <label for="topic">Chủ đề</label>
          <select id="topic" name="topic" required>
            <option value="dom">DOM</option>
            <option value="events">Sự kiện</option>
            <option value="forms">Biểu mẫu</option>
          </select>

          <label for="rounds">Số vòng, số nguyên từ 1 đến 5</label>
          <input id="rounds" name="rounds" type="number"
                 min="1" max="5" step="1" required value="2">

          <p>
            <button id="practiceSubmit" type="submit"
                    name="intent" value="practice">Luyện tập</button>
            <button id="reviewSubmit" type="submit"
                    name="intent" value="review">Ôn lại</button>
          </p>
        </fieldset>
      </form>

      <p>
        <button id="outsideSubmit" type="submit" form="lessonForm"
                name="intent" value="review" disabled>
          Ôn lại từ nút ngoài form
        </button>
      </p>

      <fieldset>
        <legend>Công cụ của phòng thử</legend>
        <button id="requestReview" type="button" disabled>
          requestSubmit với nút Ôn lại
        </button>
        <button id="requestBare" type="button" disabled>
          requestSubmit không chọn nút
        </button>
        <button id="cancelPending" type="button" disabled>Hủy lượt đang chờ</button>
        <label>
          <input id="failOne" type="checkbox" disabled>
          Giả lập một lỗi ở lượt nhận được chấp nhận kế tiếp
        </label>
      </fieldset>

      <h3>Bộ đếm</h3>
      <p id="counts"></p>
      <h3>Kết quả cục bộ thành công gần nhất</h3>
      <pre id="result">Chưa có kết quả.</pre>
      <h3>Nhật ký tối đa 12 dòng, không ghi nội dung ô nhập</h3>
      <pre id="trace">Chưa có sự kiện.</pre>
    </dialog>

    <button id="stopLab" type="button" disabled>Dừng và đóng phòng thử</button>
    <p class="hint">Tải lại trang để có một instance mới và bộ đếm mới.</p>
  </main>

  <script>
    function simulateReceiver(model, { signal, fail }) {
      return new Promise((resolve, reject) => {
        let settled = false;
        let timer = null;

        function finish(ok, value) {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          signal.removeEventListener("abort", onAbort);
          if (ok) resolve(value);
          else reject(value);
        }

        function onAbort() {
          finish(false, signal.reason ??
            new DOMException("Lượt cục bộ bị hủy.", "AbortError"));
        }

        if (signal.aborted) {
          onAbort();
          return;
        }

        signal.addEventListener("abort", onAbort, { once: true });
        timer = setTimeout(() => {
          if (fail) {
            finish(false, new Error("Lỗi nhận giả lập."));
          } else {
            finish(true, Object.freeze({
              receivedLocally: true,
              lessonTitle: model.lessonTitle,
              topic: model.topic,
              rounds: model.rounds,
              intent: model.intent
            }));
          }
        }, 900);
      });
    }

    function mountSubmitLab(root) {
      const get = (id) => root.querySelector("#" + id);
      const panel = get("panel");
      const form = get("lessonForm");
      const fields = get("fields");
      const titleInput = get("lessonTitle");
      const topicInput = get("topic");
      const roundsInput = get("rounds");
      const practiceSubmit = get("practiceSubmit");
      const reviewSubmit = get("reviewSubmit");
      const outsideSubmit = get("outsideSubmit");
      const requestReview = get("requestReview");
      const requestBare = get("requestBare");
      const cancelPending = get("cancelPending");
      const failOne = get("failOne");
      const stopLab = get("stopLab");
      const status = get("status");
      const counts = get("counts");
      const result = get("result");
      const trace = get("trace");
      const host = new AbortController();
      const topics = new Set(["dom", "events", "forms"]);
      const inputs = new Set([titleInput, topicInput, roundsInput]);
      const submitters = new Map([
        [practiceSubmit, { intent: "practice", label: "practiceSubmit" }],
        [reviewSubmit, { intent: "review", label: "reviewSubmit" }],
        [outsideSubmit, { intent: "review", label: "outsideSubmit" }]
      ]);
      const apiSupported = typeof form.requestSubmit === "function";
      let disposed = false;
      let active = null;
      let revision = 0;
      let sequence = 0;
      let apiRequests = 0;
      let submitEvents = 0;
      let invalidEvents = 0;
      let accepted = 0;
      let completed = 0;
      const lines = [];

      function listen(target, type, listener, options = {}) {
        target.addEventListener(type, listener, {
          ...options,
          signal: host.signal
        });
      }

      function log(message) {
        lines.push(message);
        if (lines.length > 12) lines.shift();
        trace.textContent = lines.join("\n");
      }

      function renderCounts() {
        counts.textContent =
          "Yêu cầu API: " + apiRequests +
          "; submit đã nhận: " + submitEvents +
          "; invalid theo control: " + invalidEvents +
          "; lượt được chấp nhận: " + accepted +
          "; hoàn tất cục bộ: " + completed + ".";
      }

      function renderBusy() {
        const busy = active !== null;
        form.setAttribute("aria-busy", String(busy));
        for (const button of submitters.keys()) {
          button.disabled = disposed || busy;
        }
        requestReview.disabled = disposed || busy || !apiSupported;
        requestBare.disabled = disposed || busy || !apiSupported;
        cancelPending.disabled = disposed || !busy;
      }

      function oneString(data, name) {
        const values = data.getAll(name);
        if (values.length !== 1 || typeof values[0] !== "string") {
          throw new Error("Sai schema tại trường " + name + ".");
        }
        return values[0];
      }

      function readModel(data, intent) {
        const rawTitle = oneString(data, "lessonTitle");
        const lessonTitle = rawTitle.trim();
        const topic = oneString(data, "topic");
        const rawRounds = oneString(data, "rounds");
        const rounds = Number(rawRounds);

        if (lessonTitle.length === 0 || lessonTitle.length > 60) {
          throw new Error("Tên bài phải có nội dung, tối đa 60 đơn vị UTF-16.");
        }
        if (!topics.has(topic)) {
          throw new Error("Chủ đề không thuộc danh sách mẫu.");
        }
        if (
          rawRounds.trim() === "" ||
          !Number.isInteger(rounds) ||
          rounds < 1 || rounds > 5
        ) {
          throw new Error("Số vòng phải là số nguyên từ 1 đến 5.");
        }

        return Object.freeze({ lessonTitle, topic, rounds, intent });
      }

      function owns(job) {
        return !disposed &&
          active === job &&
          job.revision === revision &&
          !job.controller.signal.aborted;
      }

      function cancelActive(message) {
        const job = active;
        if (job === null) return false;

        active = null;
        job.controller.abort(new DOMException(message, "AbortError"));
        if (!disposed) {
          status.textContent = message;
          log("Đã thu hồi lượt #" + job.id + ".");
          renderBusy();
        }
        return true;
      }

      async function run(job, fail) {
        try {
          const receipt = await simulateReceiver(job.model, {
            signal: job.controller.signal,
            fail
          });

          if (!owns(job)) return;
          completed += 1;
          result.textContent = JSON.stringify({
            attemptId: job.id,
            submitterId: job.submitterId,
            entriesAtAccept: job.entries,
            receipt
          }, null, 2);
          status.textContent =
            "Lượt #" + job.id + " đã hoàn tất cục bộ; không có yêu cầu mạng.";
          log("Hoàn tất cục bộ lượt #" + job.id + ".");
        } catch (error) {
          if (!owns(job)) return;
          status.textContent =
            "Lượt #" + job.id +
            " gặp lỗi giả lập; giữ kết quả thành công cũ, có thể thử lại.";
          log("Lượt #" + job.id + " không hoàn tất: " + error.name + ".");
        } finally {
          if (active === job) {
            active = null;
            if (!disposed) {
              renderBusy();
              renderCounts();
            }
          }
        }
      }

      function onSubmit(event) {
        const canceledBeforeUs = event.defaultPrevented;
        event.preventDefault();

        if (disposed || event.target !== form) return;
        submitEvents += 1;
        renderCounts();

        if (canceledBeforeUs || !event.defaultPrevented) {
          status.textContent = "Không nhận lượt đã hủy trước hoặc không hủy được.";
          return;
        }
        if (active !== null) {
          log("Bỏ submit khi một lượt vẫn đang chờ.");
          return;
        }

        const submitter = event.submitter ?? null;
        const route = submitter === null
          ? { intent: "practice", label: null }
          : submitters.get(submitter);

        if (
          route === undefined ||
          (submitter !== null && (
            submitter.form !== form ||
            submitter.type !== "submit" ||
            submitter.disabled
          ))
        ) {
          status.textContent = "Nút gửi không thuộc hợp đồng của phòng thử.";
          return;
        }
        if (!form.checkValidity()) {
          status.textContent = "Dữ liệu hiện tại chưa thỏa ràng buộc HTML.";
          return;
        }

        let data;
        let model;
        try {
          data = submitter === null
            ? new FormData(form)
            : new FormData(form, submitter);
          model = readModel(data, route.intent);
          const expectedIntentCount = submitter === null ? 0 : 1;
          const intentEntries = data.getAll("intent");
          if (
            intentEntries.length !== expectedIntentCount ||
            (submitter !== null && intentEntries[0] !== route.intent)
          ) {
            throw new Error("Entry intent không khớp nút gửi.");
          }
        } catch (error) {
          status.textContent = "Chưa nhận lượt: " + error.message;
          return;
        }

        const job = {
          id: ++sequence,
          revision,
          controller: new AbortController(),
          submitterId: route.label,
          model,
          entries: Array.from(data.entries(), ([name, value]) => [name, value])
        };
        const fail = failOne.checked;
        failOne.checked = false;
        active = job;
        accepted += 1;
        status.textContent =
          "Đang nhận cục bộ lượt #" + job.id + " với intent=" + route.intent + ".";
        log("Nhận submit; nguồn=" +
          (route.label === null ? "null" : route.label) +
          "; tạo lượt #" + job.id + ".");
        renderBusy();
        renderCounts();
        void run(job, fail);
      }

      function onEdit(event) {
        if (disposed || !inputs.has(event.target) || event.target.form !== form) {
          return;
        }
        revision += 1;
        cancelActive("Dữ liệu đã đổi; lượt cũ bị hủy. Hãy gửi lại khi sẵn sàng.");
      }

      function onInvalid(event) {
        if (disposed || !inputs.has(event.target) || event.target.form !== form) {
          return;
        }
        invalidEvents += 1;
        log("invalid tại control #" + event.target.id + ".");
        status.textContent = "Hãy sửa trường được trình duyệt báo chưa hợp lệ.";
        renderCounts();
      }

      function requestFrom(button) {
        if (disposed || active !== null || !apiSupported) return;
        if (button !== undefined && (
          !submitters.has(button) ||
          button.form !== form ||
          button.disabled ||
          button.type !== "submit"
        )) {
          status.textContent = "Tham chiếu nút gửi không còn dùng được.";
          return;
        }

        apiRequests += 1;
        renderCounts();
        try {
          if (button === undefined) form.requestSubmit();
          else form.requestSubmit(button);
          log("requestSubmit đã trả về; xem bộ đếm và trạng thái riêng.");
        } catch (error) {
          status.textContent = "Không yêu cầu được: " + error.name + ".";
          log("Lỗi gọi requestSubmit: " + error.name + ".");
        }
      }

      function dispose(message = "Đã dừng và đóng phòng thử.") {
        if (disposed) return;
        disposed = true;
        const job = active;
        active = null;
        if (job !== null) {
          job.controller.abort(new DOMException("View kết thúc.", "AbortError"));
        }
        host.abort();
        fields.disabled = true;
        failOne.disabled = true;
        stopLab.disabled = true;
        renderBusy();
        status.textContent = message;
        if (panel.open) panel.close();
      }

      listen(form, "submit", onSubmit);
      listen(form, "invalid", onInvalid, { capture: true });
      listen(form, "input", onEdit);
      listen(form, "change", onEdit);
      listen(requestReview, "click", () => requestFrom(reviewSubmit));
      listen(requestBare, "click", () => requestFrom());
      listen(cancelPending, "click", () => {
        cancelActive("Đã hủy lượt đang chờ; chưa tạo lượt mới.");
      });
      listen(stopLab, "click", () => dispose());
      listen(panel, "close", () => dispose("Phòng thử đã đóng."));
      listen(window, "pagehide", () => {
        cancelActive("Đã rời trang; lượt đang chờ bị hủy.");
      });

      fields.disabled = false;
      failOne.disabled = false;
      stopLab.disabled = false;
      renderBusy();
      renderCounts();
      status.textContent = apiSupported
        ? "Sẵn sàng. Mọi kết quả chỉ tồn tại trong phòng thử này."
        : "Dùng nút gửi native; môi trường này chưa có requestSubmit.";
      return dispose;
    }

    const disposeSubmissionLab =
      mountSubmitLab(document.getElementById("submissionLab"));
  </script>
</body>
</html>
```

### Đầu ra để đối chiếu

Dùng một lần tải trang mới cho từng hàng dưới. “Sau khi hoàn tất” nghĩa là callback giả lập đã được xử lý, không nhất thiết đúng 900 ms trên đồng hồ.

| Thao tác độc lập | Dữ kiện phải thấy |
| --- | --- |
| Bấm Luyện tập với dữ liệu ban đầu | submit=1, chấp nhận=1, sau khi hoàn tất cục bộ=1; submitterId là practiceSubmit; entries có intent/practice |
| Bấm Ôn lại từ nút ngoài form | submitterId là outsideSubmit; model intent là review; entry intent vẫn chỉ có một |
| Bấm nút API với Ôn lại | yêu cầu API=1, submit=1; submitterId là reviewSubmit; không cần listener click riêng trên reviewSubmit |
| Bấm API không chọn nút | submitterId là null; entries không có intent; receipt.intent là practice theo chính sách ứng dụng |
| Xóa tên rồi yêu cầu bằng API | API tăng nhưng submit và chấp nhận vẫn 0 ở đường native; có invalid tại control tên |
| Chỉ nhập khoảng trắng vào tên | HTML required có thể cho qua; submit tăng nhưng bộ giải mã không chấp nhận model |
| Chọn giả lập lỗi rồi Luyện tập | chấp nhận=1, hoàn tất=0 sau khi lỗi; ô lỗi tự bỏ chọn; lần thử lại có thể thành công |
| Nhận một lượt rồi sửa tên khi còn chờ | lượt cũ bị hủy, không có kết quả thành công muộn từ nó; không tự tạo lượt mới |
| Nhận một lượt rồi bấm Hủy lượt đang chờ | controls gửi được mở lại; kết quả thành công cũ nếu có vẫn giữ nguyên |
| Nhận một lượt rồi Dừng và đóng | dialog đóng; không còn listener của instance và không có công bố kết quả muộn |

Số invalid trong bảng là **số event trên control**, không phải số lần thử gửi. Nếu nhiều control sai, một lần validation có thể tạo nhiều thông báo. Khi thêm một lời gọi kiểm tra validity riêng, bạn cũng phải xét ảnh hưởng của nó tới bộ đếm; không dùng invalid count làm số người dùng thất bại.

### Những quyết định thiết kế cần nghiệm thu

1. **Một nơi nhận ý định:** nút native và nút API cùng đi tới onSubmit; requestFrom không chạy lại nghiệp vụ sau khi API trả về. Nhờ vậy đường bàn phím không cần bản sao của logic click.
2. **Snapshot đi trước busy:** FormData, route và model được chụp khi submitter còn khả dụng. Các nút bị khóa sau đó không làm biến mất intent của lịch sử đã nhận.
3. **Hủy quyền khác với kết thúc Promise:** active được bỏ trước abort; run kiểm tra job và revision, còn finally chỉ nhả khóa nếu job vẫn là active. Cách này bảo vệ cả status lẫn controls của lượt mới.

Hai biên phải thử độc lập: tên toàn khoảng trắng có thể tới submit nhưng bị bộ giải mã từ chối, nên accepted vẫn 0; một job bị sửa dữ liệu khi đang chờ không được công bố muộn, dù fixture cố cho Promise ấy hoàn tất. Đây là hai điểm dừng khác nhau, không phải cùng một kiểu “gửi lỗi”.

## 6. Đọc đường đi của ví dụ theo thứ tự có thể kiểm chứng

### Lượt từ một submit button

Nút Luyện tập là nút gửi HTML, không có click handler nghiệp vụ. Trình duyệt xử lý kích hoạt nút và các ràng buộc. Nếu tới submit, handler hủy hành vi đóng dialog trước mọi công việc khác, đọc submitter, kiểm tra dữ liệu, chụp FormData rồi mới đặt trạng thái bận.

Mục đích nghiệp vụ có đúng một chủ sở hữu là `onSubmit`. Vì vậy bấm bằng chuột và kích hoạt nút bằng bàn phím không cần hai bản logic. Mã không gắn thêm keydown Enter/Space để tự phát lệnh giống nút.

### Lượt từ requestSubmit

Nút công cụ là `type="button"`. Click của nó chỉ chạy `requestFrom`. Hàm này giữ đúng tham chiếu `reviewSubmit` rồi gọi `form.requestSubmit(reviewSubmit)`. Nếu submit được giao, toàn bộ phần tiếp nhận vẫn đi qua onSubmit như đường trước.

Sau khi requestSubmit trả về, dòng log chỉ nói API đã trả về. Nó không đổi status thành thành công, không tăng completed, không đọc lại form và không bắt đầu việc lần thứ hai. Nhiều lỗi “gửi hai lần” xuất hiện khi mã vừa xử lý submit vừa tiếp tục thực hiện nghiệp vụ ngay phía sau requestSubmit.

Khi validation chặn ở trước submit, dòng “đã trả về” vẫn có thể xuất hiện. So sánh ba cột API, submit và chấp nhận để phân biệt nơi dừng.

### Lượt không có nút

Không tham số dẫn tới nguồn null, không phải reviewSubmit đang được focus ở một thời điểm trước. Phòng thử giải quyết null bằng một route mặc định của ứng dụng; dữ liệu thô vẫn không có entry nút.

Nếu sản phẩm không có mục đích mặc định hợp lý, lựa chọn khác là không nhận route null và yêu cầu người dùng chọn nút. Đó là quyết định của ứng dụng phải ghi rõ trong UI và ca thử, không phải một thuộc tính nền tảng bạn có thể suy từ tên form.

### Các biên xử lý riêng

Một bên đã hủy sự kiện trước handler được tôn trọng bằng `canceledBeforeUs`. Bộ điều khiển không “hủy rồi tiếp tục” khi một chủ sở hữu khác đã từ chối. Trong mẫu chỉ có một chủ sở hữu submit; điều kiện này giúp hợp đồng rõ nếu sau này tích hợp thêm lớp điều phối.

Một submit đến lúc busy không tạo job mới. Các nút gửi và nút API cũng đang disabled, nhưng kiểm tra ở handler vẫn là phần của chính sách single-flight. Trạng thái disabled phục vụ UI; biến `active` xác định quyền thực thi của instance.

Khi FormData không tạo được hoặc schema sai, handler không tăng accepted, không xóa kết quả thành công cũ, không giữ trạng thái busy nửa chừng. Lỗi được hiển thị bằng textContent nên thông điệp vẫn chỉ là văn bản.

## 7. Công việc bất đồng bộ cần snapshot và quyền cập nhật

Mặc định native là quyết định đồng bộ của lượt submit. Nếu ứng dụng chọn thay thế nó, gọi preventDefault trước điểm chờ đầu tiên. Listener async không làm trình duyệt tự chờ Promise của bạn. [MDN: preventDefault](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault)

Mẫu không đặt mọi bước vào một handler async duy nhất. onSubmit hoàn thành quyết định tiếp nhận ngay trong lượt hiện tại; `run` tiếp tục phần công việc chậm bằng model đã chụp. Cách tách này cho phép trả lời rõ “đã nhận lượt nào?” ngay cả khi kết quả tới sau.

Mỗi job giữ bốn thứ khác nhau:

- ID của lượt để đối chiếu phản hồi.
- Revision của dữ liệu tại thời điểm nhận.
- Model thuần và entry snapshot của lượt.
- AbortController riêng cho công việc giả lập.

`owns(job)` không chỉ hỏi Promise đã xong chưa. Nó kiểm tra instance còn sống, active còn đúng object, revision chưa đổi và signal chưa hủy. Chỉ kết quả còn quyền mới được thay bảng.

### Vì sao bỏ active trước khi abort?

Hủy một lượt được thiết kế theo thứ tự:

1. Lấy tham chiếu job cũ.
2. Bỏ `active` để thu hồi quyền ngay.
3. Abort công việc của job.
4. Cập nhật UI của lệnh hủy đồng bộ.

Promise bị reject sẽ tiếp tục catch/finally ở microtask sau đó. Khi phần ấy chạy, job cũ không còn là active nên không tự mở khóa controls của một job mới, cũng không ghi đè câu “đã hủy” thành một lỗi đến muộn.

### Hủy không phải hoàn tác một tác động bên ngoài

simulateReceiver biết nhận signal và thực sự dọn timer trước khi hoàn tất Promise. Bài có thể kiểm soát cả công việc lẫn UI vì “nơi nhận” chỉ là timer cục bộ. Khi thay bằng dịch vụ thật, abort phía client không chứng minh server chưa nhận hoặc chưa xử lý. Một hệ thống cần thiết kế chống lặp, định danh yêu cầu và xác nhận ở nơi có dữ liệu; chỉ khóa nút trong tab là chưa đủ.

Helper Promise gỡ abort listener khi settle cả thành công lẫn lỗi. Chỉ dùng once không tự dọn listener ở đường thành công không có abort. [MDN: triển khai API nhận AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal#implementing_an_abortable_api)

### Sửa dữ liệu trong khi chờ

Mẫu chọn chính sách “sửa là hủy lượt cũ, không tự gửi lại”. Nó không khóa input lâu trong lúc một timer đang chờ. Bản đã hoàn tất trước đó là lịch sử cục bộ và vẫn được giữ, nhưng không có phản hồi mới cho dữ liệu cũ được phép tự nhận là kết quả của nội dung đang sửa.

Một sản phẩm khác có thể cho công việc snapshot cũ hoàn tất rồi hiển thị như lịch sử riêng. Khi ấy UI phải ghi rõ bản nào đã được xử lý, không lấy field hiện tại để mô tả một request đã chụp từ trước. Không có một chính sách chung đúng cho mọi form; điều bắt buộc là ứng dụng không trộn hai thời điểm.

## 8. Những khác biệt cần giữ khi tích hợp vào ứng dụng thật

### Validation của giao diện và xác nhận của nơi nhận

Ràng buộc HTML giúp người dùng sửa đầu vào. Bộ giải mã kiểm tra dữ liệu cho model của instance. Cả hai không thay cho xác thực và phân quyền ở nơi nhận dữ liệu của hệ thống.

Mẫu gọi checkValidity một lần nữa ở handler trước khi tạo model để đọc trạng thái hiện tại; nó không xem việc có một SubmitEvent là bằng chứng đủ cho mọi ràng buộc. Với native valid path, lần kiểm tra này không làm phát sinh invalid. Không nên vô tình gọi reportValidity/checkValidity ở nhiều lớp rồi ngạc nhiên vì nhật ký invalid có nhiều dòng.

### Các thuộc tính riêng của nút

Một submitter có thể mang cấu hình gửi riêng, chẳng hạn đích, phương thức, encoding hoặc target. Khi viết ứng dụng gửi thật, đừng đọc mỗi action ở form rồi cho rằng đã biết toàn bộ cấu hình hiệu lực. Phòng thử không dùng các override này vì nó không có yêu cầu mạng.

Nếu một thiết kế dùng thuộc tính thay đổi chính sách validation của nút, phải xem đó là một quyết định sản phẩm được kiểm thử rõ ràng. Không tự thêm nó để làm các ca lỗi “qua được”. Trong bài này, tất cả nút gửi đều giữ cùng chính sách kiểm tra.

### Đừng vô hiệu hóa submitter trước khi chụp

Nếu handler thay disabled của control trước khi dựng dữ liệu, entry quan trọng có thể biến mất khỏi snapshot. Trong mẫu, entry của intent được kiểm tra trước khi renderBusy vô hiệu hóa các nút. Bài cũng giữ model riêng nên sau đó không cần dựa vào button.value đang sống để giải thích lịch sử.

Tương tự, không giữ Event hoặc một FormData có thể bị nơi khác sửa như một “biên nhận đã được xác nhận”. Kết quả trong mẫu chỉ chứa các string/number của model và mảng cặp string đã chụp, không giữ node DOM.

### Tương thích và fallback

Kiểm tra `typeof form.requestSubmit === "function"` cho biết có thể dùng đường API ở chỗ đó, không xác nhận mọi API liên quan đều hoạt động đúng trong một browser mục tiêu. FormData với submitter cũng là một yêu cầu tương thích của demo. Nếu môi trường không hỗ trợ dựng dữ liệu như mẫu, giữ thông báo lỗi rõ và dùng môi trường được hỗ trợ để học phần này; không âm thầm công bố intent thiếu.

Không lấy form.submit làm fallback, không dùng một chuỗi sự kiện tự tạo để “trông giống” quy trình, và không biến lỗi tương thích thành thành công cục bộ giả.

### Vòng đời của view

`pagehide` chỉ hủy công việc đang chờ, không xóa mọi listener. Tài liệu có thể được giữ lại để quay về; các nút và form vẫn cần hoạt động sau đó. Khi chủ sở hữu thật sự kết thúc instance, `dispose` mới abort nhóm listener, hủy job và đóng dialog.

Nếu chuyển mẫu vào router, giữ hàm cleanup trả về và gọi ở điểm tháo view. Không mount hai bộ điều khiển trên cùng form. Single-flight của một closure không tự ngăn hai closure độc lập cùng nhận một submit.

## 9. Kiểm thử theo câu hỏi, không chỉ theo ảnh chụp kết quả

Chia kiểm thử thành ba tầng:

| Tầng | Câu hỏi trả lời được | Điều không tự chứng minh |
| --- | --- | --- |
| Hàm giải mã và fixture dữ liệu | Schema, chuyển kiểu, route null, giới hạn vòng | Native validation hay implicit submission |
| Handler với timer/DOM mock có kiểm soát | Snapshot trước busy, hủy, nhận muộn, single-flight, cleanup | Thứ tự thật của browser, focus, UI validation |
| Trình duyệt mục tiêu với thao tác thật | Kích hoạt native, nút ngoài form, validity UI, submitter từ đường Enter cụ thể | Server đã xử lý đúng nếu không có nơi nhận thật |

Trong trình duyệt, trước mỗi ca hãy tải lại để bộ đếm bắt đầu bằng 0. Đừng lấy một ca thất bại sau ca thành công rồi kết luận bảng kết quả phải trống: mẫu cố ý giữ kết quả thành công cũ.

### Một ca bàn phím cần mô tả đủ đầu vào

Ghi trình duyệt, hệ điều hành, focus đang ở control nào, control nào có thể gửi ngầm, nút mặc định và trạng thái disabled. Nếu môi trường không kích hoạt gửi từ gesture bạn thử, dùng nút native để đối chiếu; không thêm listener Enter toàn cục cho “qua ca thử”.

Khi nhập bằng bộ gõ, hoàn tất nội dung theo cơ chế của control và dùng nút gửi để thử quy trình. Phòng thử không chặn Enter ở ô nhập để làm shortcut riêng và không suy văn bản từ phím.

### Ca sửa trong khi chờ phải kiểm tra đầu ra muộn

Bắt đầu một lượt, rồi sửa tên trước khi timer chạy. Ghi status ngay sau sửa, chờ lâu hơn khoảng giả lập rồi đối chiếu lại. completed không tăng do lượt đã hủy; bảng kết quả không bị thay muộn. Chỉ nhìn trạng thái ngay sau bấm Hủy chưa chứng minh finally cũ không mở khóa một lượt mới.

Có thể tạo một fixture khiến callback của công việc cũ cố trả kết quả sau khi đã hủy để kiểm tra điều kiện owns riêng. Ghi rõ đó là kiểm thử logic nhận muộn, không phải chứng minh timer native luôn hành xử như mock.

### Ca lỗi cần một đường thử lại trên cùng instance

Chọn giả lập lỗi rồi gửi, đợi lỗi hiện ra, giữ nguyên form và bấm gửi lần nữa. Ô lỗi đã được tiêu thụ ở lần chấp nhận trước nên lượt thứ hai có thể thành công. Nếu phải tải lại trang mới thoát busy, cleanup ở đường lỗi đang thiếu.

Đồng thời kiểm tra rằng một yêu cầu bị validation chặn chưa tiêu thụ ô lỗi. Checkbox ấy nói “lượt được chấp nhận kế tiếp”, không phải “click kế tiếp”. Đặt tiêu chí theo nghĩa UI sẽ giúp tìm lỗi sai thời điểm chụp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Nút API không chạy việc vốn đặt trong click của nút submit | requestSubmit đi vào quy trình gửi, không gọi listener click của nút thay cho ứng dụng | Đưa điểm nhận vào submit của đúng form; click của nút công cụ chỉ yêu cầu bằng requestSubmit |
| API đã trả về nên hiện “đã lưu” hoặc tăng completed | Giá trị undefined không chứng minh validation đã đạt hay nơi nhận đã hoàn tất | Giữ API, submit, accepted và completed thành các mốc riêng; chỉ công bố sau Promise còn quyền |
| Intent lấy theo activeElement hoặc nút được bấm gần nhất | Focus và lịch sử click không xác định submitter của lượt hiện tại | Chụp event.submitter ngay trong handler; ghi nguồn null và chính sách mặc định riêng |
| Nút ngoài form bị loại dù đúng mục đích | contains chỉ hỏi cây con, không hỏi form owner | Giữ tham chiếu nút được phép và kiểm tra button.form cùng type; ID của form phải duy nhất |
| Bật busy xong mới chụp, entry intent biến mất | Disabled thay đổi điều kiện tham gia entry list | Tạo FormData và model trước renderBusy; đối chiếu đúng số entry intent của lượt |
| Chờ submit để đếm mọi lần dữ liệu chưa hợp lệ | Validation native có thể dừng trước submit; nhiều control sai cũng tạo nhiều invalid | Quan sát invalid tại form bằng capture cho chẩn đoán control; không gọi số đó là số lần thử |
| Lỗi hoặc phản hồi cũ ghi đè lượt mới | Callback chỉ biết Promise đã xong, không kiểm tra quyền và snapshot | Giữ job/revision/model; kiểm tra owns trước ghi và active === job trong finally |
| Cleanup được coi là hoàn tác nơi nhận hoặc xóa cả listener khi chỉ rời trang | Tuổi thọ UI, công việc cục bộ và tác động ngoài hệ thống là ba hợp đồng khác nhau | Pagehide chỉ hủy job theo chính sách; dispose gỡ instance; mô tả abort là thu hồi công việc/quyền, không là biên nhận hoàn tác server |

## Bài thực hành

Mỗi bài dùng một bản mới của demo hoặc một fixture mới. Chỉ dùng tên bài giả. Hãy ghi dự đoán trước, sau đó dùng bảng đếm, model kết quả và nhật ký để tự giải thích; không cần dịch vụ ngoài.

### Bài 1. Phân biệt hai ý nghĩa của “không bấm nút”

Ca A: dùng nút công cụ requestSubmit không chọn nút với dữ liệu ban đầu. Ca B: trên một lần tải mới, thử gesture gửi ngầm của môi trường trong ô tên khi dữ liệu hợp lệ.

Ghi source submitter và entry intent của mỗi ca. Giải thích vì sao không được coi “không có cú bấm chuột vào nút submit” là bằng chứng submitter phải null. Nếu môi trường không gửi ngầm bằng gesture đã thử, báo đúng quan sát và so sánh bằng nút native, không sửa code nhận phím để ép kết quả.

### Bài 2. Snapshot trước trạng thái bận

Trong fixture độc lập, dữ liệu hợp lệ có topic=events, rounds=3 và route reviewSubmit. Chạy handler một lần.

Đầu ra cần đối chiếu là: intent xuất hiện đúng một lần trong entriesAtAccept, receipt có rounds là number 3, nguồn là reviewSubmit. Chỉ ra vị trí tạo dữ liệu và vị trí khóa nút trong code. Giải thích điều gì sẽ không còn được bảo đảm nếu đổi thứ tự hai thao tác đó.

### Bài 3. Bảo toàn lỗi và thử lại

Có hai phần không dùng chung lượt:

- Ca validation: để tên trống, chọn giả lập lỗi, yêu cầu bằng API. Xác định bộ đếm nào tăng, bộ đếm nào không và vì sao checkbox lỗi phải còn được chọn.
- Ca nơi nhận: giữ đầu vào hợp lệ, chọn giả lập lỗi rồi gửi. Sau lỗi, thử lại không tải trang. Xác định completed cuối cùng, trạng thái busy và dữ liệu nào được giữ.

Phân biệt “chưa nhận một job” với “job đã được nhận nhưng không hoàn tất”. Đừng gộp chúng thành một cờ failed không có giai đoạn.

### Bài 4. Hai thời điểm và một lệnh hủy

Bắt đầu lượt #1 với tên “Bài A”. Khi còn chờ, sửa thành “Bài B”, sau đó gửi lại để có lượt #2. Trong fixture, cho kết quả giả của lượt #1 đến sau khi lượt #2 đã bắt đầu.

Chỉ ra ba điều kiện làm lượt #1 không được ghi vào UI. Đầu ra cuối phải gắn với model của lượt #2, không được ghép submitterId của lượt #1 với tên đang sống của form. Kiểm tra cả finally của lượt #1 để nó không mở khóa nút gửi của lượt #2.

### Bài 5. Kết thúc instance mà không để công việc sống tiếp

Dùng fixture hoặc bản demo mới: bắt đầu một lượt rồi gọi cleanup trả về từ mount hai lần. Sau đó cho Promise cũ settle và thử phát một tín hiệu trên các object điều khiển cũ trong fixture.

Đầu ra cần có: cleanup lặp không lỗi; không tạo job mới, không tăng completed, không thay status đã dừng; nhóm listener của instance được gỡ, timer nhận biết abort kết thúc; không phát sinh unhandled rejection. Nếu kiểm tra bằng mock, tách kết luận đó khỏi hành vi đóng dialog/focus của browser thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Ca A có submitterId null, entry intent bằng mảng rỗng và receipt.intent là practice. Chính sách practice do ứng dụng đặt, không phải một entry nút được nền tảng thêm. Với ca B, nếu gesture của môi trường kích hoạt gửi ngầm qua nút mặc định của đúng HTML mẫu, nút đầu tiên thuộc form là practiceSubmit: source là practiceSubmit và có một intent/practice. Nếu gesture không tạo submit, ghi không có lượt để phân tích; không dự đoán một source cho sự kiện chưa xảy ra. Hai ca cho thấy “không click chuột lên nút” không đồng nghĩa “không có submitter button”.

### Bài 2

Sau khi nơi nhận giả lập hoàn tất, source là reviewSubmit, entriesAtAccept có đúng một cặp intent/review, receipt.topic là events và receipt.rounds là number 3. onSubmit dựng data, gọi readModel và kiểm tra intentEntries trước khi gán active rồi gọi renderBusy. Đổi thứ tự khóa nút lên trước có thể làm entry của submitter bị loại khỏi dữ liệu; không được chữa bằng cách coi entry thiếu là review. Snapshot chứa string thô của control, còn model chuyển rounds thành số theo schema và không đọc lại field sau await.

### Bài 3

Ca validation ở một instance mới: apiRequests tăng thành 1, submitEvents/accepted/completed giữ 0 ở đường native; invalid của ô tên tăng và failOne vẫn checked. Chưa có job được nhận nên chưa được tiêu thụ lỗi giả lập. Ca nơi nhận cũng bắt đầu mới: lần gửi hợp lệ đầu cho submit=1, accepted=1, completed=0 sau lỗi; active trở về null, controls gửi mở lại và failOne đã bỏ chọn. Gửi lại cùng dữ liệu rồi cho Promise thành công: submit=2, accepted=2, completed=1. Không có kết quả thành công cũ thì vẫn hiện “Chưa có kết quả” đến lần thành công; nếu đã có thì lỗi không xóa nó. Busy phải được nhả ở cả lỗi và thành công của đúng job.

### Bài 4

Ở lúc lượt #1 trở về, instance phải còn sống, active phải đúng object job, revision phải khớp và signal phải chưa aborted thì owns mới đúng. Trong ca đã sửa và gửi #2, job #1 thất bại ít nhất ở active, revision và trạng thái signal. Nó không được thay result/status; finally #1 thấy active không phải nó nên không mở khóa controls của #2. Khi #2 hoàn tất hợp lệ, biên nhận dùng model tên “Bài B”, source và entries của chính lượt #2, không dùng field sống để ghép vào job #1. Nếu cùng nút gửi và chỉ sửa tên, accepted là 2 nhưng completed cuối chỉ 1. Fixture cho kết quả sau abort đang kiểm tra bảo vệ nhận muộn, không mô phỏng một server đã hoàn tác.

### Bài 5

Lần dispose đầu đặt disposed, bỏ active, abort job và host, khóa controls rồi đóng panel nếu còn mở. Lần hai trả về ngay, không cần một bộ hủy mới. Khi Promise cũ reject hoặc resolve sau đó, owns không còn đúng; finally cũng không giữ active của nó nên status dừng và completed không đổi. Host signal phải gỡ đủ mười đăng ký của mẫu, kể cả pagehide trên window. Helper simulateReceiver dọn timer và gỡ abort listener khi settle, còn run đã có catch nên đường hủy không trở thành unhandled rejection. Thử tín hiệu trên control cũ trong fixture phải không tạo job; việc đóng dialog và phục hồi focus vẫn cần kiểm tra riêng trên trình duyệt thật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lời gọi requestSubmit trả về undefined không cho biết form đã đạt validation hay chưa?
2. Khi nút gửi nằm ngoài form, quan hệ DOM nào quyết định nó thuộc form và vì sao contains không đủ?
3. Với requestSubmit không tham số, vì sao model có thể có intent practice nhưng entry list không có intent?
4. Vì sao một handler async vẫn phải hủy mặc định trước điểm await đầu tiên nếu chọn xử lý riêng?
5. Những lớp kiểm tra nào trong bài phục vụ tính đúng của giao diện, và vì sao chúng không thay xác nhận tại nơi nhận thật?
6. Pagehide và dispose khác nhau thế nào về tài nguyên, và tại sao finally cũng cần kiểm tra chủ sở hữu?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Giá trị trả về thuộc hợp đồng API đồng bộ và không mã hóa kết quả validation. Quy trình có thể dừng trước submit; việc chậm chỉ bắt đầu nếu handler nhận một model hợp lệ, nên phải đọc các mốc và kết quả riêng.
2. Form owner của nút, quan sát bằng button.form, là quan hệ liên quan. Thuộc tính form có thể liên kết nút bên ngoài cây con với form; contains chỉ kiểm tra tổ tiên nên sẽ loại nhầm nút hợp lệ trong mẫu.
3. Nền tảng không chọn một submitter button ở đường ấy; source là null nên new FormData(form) không có entry của nút. Route practice là chính sách của bộ điều khiển, được giữ trong model riêng chứ không sửa lịch sử đầu vào.
4. Dispatch không chờ Promise của listener để quyết định mặc định. Hủy đồng bộ nhận trách nhiệm thay thế ngay trong lượt; công việc sau await phải có thông báo và cleanup riêng, không dùng nó như một cái phanh tới muộn.
5. Constraint validation hỗ trợ nhập liệu; readModel và Map route bảo vệ schema/trạng thái của instance. Cả hai chạy ở client, không chứng minh tính hợp lệ, quyền hay kết quả lưu của hệ thống bên ngoài; nơi nhận thật cần hợp đồng xác nhận riêng.
6. Pagehide trong mẫu chỉ thu hồi job; listener tài liệu còn để dùng khi trang quay lại. Dispose kết thúc hẳn instance. Finally của job cũ có thể chạy sau lệnh hủy hoặc sau job mới, nên chỉ active === job mới được nhả khóa của nó.

</details>

## Checklist trước khi xuất bản

- [ ] Submit của đúng form là điểm nhận chung; click của nút API không thực hiện nghiệp vụ lần hai.
- [ ] Phân biệt các mốc API request, submit event, accepted và completed trong ca thành công/lỗi.
- [ ] Đầu vào native không hợp lệ dừng trước submit; không suy số lần thử từ số invalid của control.
- [ ] Đọc submitter ngay trong callback, không lấy focus hoặc lịch sử click làm nguồn.
- [ ] Nút ngoài form kiểm tra bằng form owner; route null có chính sách và nguồn riêng.
- [ ] Dựng FormData và kiểm chứng intent trước khi đặt disabled cho nút gửi.
- [ ] Giải mã số lượng entry, loại và giá trị theo schema; tên trắng bị từ chối mà không sửa ngược input.
- [ ] Job giữ model, entries và revision riêng, không đọc field sống để mô tả phản hồi cũ.
- [ ] Hủy hoặc sửa trong khi chờ không tăng completed từ lượt cũ và không mở khóa job mới.
- [ ] Lỗi giả lập được tiêu thụ ở lúc accepted; có thể thử lại trên cùng instance sau lỗi.
- [ ] Dispose gọi lặp an toàn, gỡ đủ listener và xử lý Promise muộn; pagehide không làm chết bộ điều khiển quay lại.
- [ ] Demo chỉ dùng dữ liệu giả, giữ method dialog và không gọi mạng; ghi rõ những hành vi native chưa được thử thật.

## 10. Mô hình cần giữ lại

Một form tốt không bắt người học chọn giữa “giữ native” và “dùng JavaScript”. Điều cần làm là đặt đúng ranh giới:

- Nút submit và requestSubmit đưa ý định vào một đường tiếp nhận có kiểm tra.
- Submitter là dữ kiện của lượt, không phải suy đoán từ focus.
- Hủy mặc định là trách nhiệm đồng bộ; công việc chậm có Promise và vòng đời riêng.
- Dữ liệu được chụp trước khi đổi controls, rồi giải mã thành model thuần.
- Kết quả chỉ được công bố khi lượt còn quyền; hủy UI không được gọi nhầm là hoàn tác server.
- Submit là tên sự kiện và cũng xuất hiện trong tên API, nhưng form.submit() không giữ cùng hợp đồng với requestSubmit().

Khi gặp lỗi, hỏi “lượt đang dừng ở validation, handler, giải mã, nơi nhận hay cleanup?” trước khi thêm một lời gọi gửi nữa. Đó là cách giữ biểu mẫu dễ dự đoán khi nó lớn từ một nút đơn giản thành nhiều mục đích và nhiều đường tương tác.

## Tài liệu tham khảo

- [HTML Standard: HTMLFormElement và requestSubmit](https://html.spec.whatwg.org/multipage/forms.html#dom-form-requestsubmit): thuật toán chọn submitter và kiểm tra quan hệ form owner của đối số.
- [HTML Standard: Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): đối chiếu ranh giới validation, submit event, entry list và phương thức dialog.
- [MDN: HTMLFormElement.requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): chữ ký API, giá trị trả về và lỗi đối số.
- [MDN: SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): đọc nguồn nút của lượt, gồm trường hợp null.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event): nơi nhận sự kiện, validation trước submit và khác biệt gửi ngầm.
- [MDN: HTMLFormElement.submit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit): hiểu khác biệt hợp đồng để không chọn nhầm fallback.
- [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): dữ liệu control và submitter khi tạo snapshot.
- [MDN: button](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): type, quan hệ form và cấu hình theo nút.
- [MDN: dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): phạm vi không gửi dữ liệu của method dialog trong phòng thử.
- [MDN: preventDefault()](https://developer.mozilla.org/en-US/docs/Web/API/Event/preventDefault): điều kiện hủy mặc định và sự khác biệt với lan truyền.
- [MDN: AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal#implementing_an_abortable_api): hợp đồng Promise nhận hủy và việc dọn listener ở cả đường hoàn tất.
