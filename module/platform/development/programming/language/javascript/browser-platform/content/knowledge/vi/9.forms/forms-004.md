# Phân biệt input, change, submit và reset

> **Trọng tâm bài học:** Phân biệt thông báo chỉnh sửa của control với yêu cầu gửi và yêu cầu reset của form để cập nhật đúng lớp dữ liệu. **Nguyên tắc cốt lõi:** Đọc giá trị theo thời điểm có ý nghĩa; chỉ chủ sở hữu được nhận snapshot mới quyết định thay bản đã chốt, còn reset native không tự xóa trạng thái JavaScript.

## Mục tiêu học tập

- Phân biệt `input`, `change`, `submit` và `reset` bằng đích phát, thời điểm và khả năng hủy.
- Dự đoán preview, bộ đếm và snapshot sau chỉnh sửa, nạp mẫu, xem thử, chốt và reset.
- Chọn `submitter` từ lượt submit thay vì suy ý định từ focus hoặc click trước đó.
- Kiểm chứng đường native không hợp lệ tách biệt với quy tắc nhận snapshot của ứng dụng.
- Thiết kế phép đối chiếu sau reset vẫn đúng khi có listener hủy muộn hoặc lịch mới thay lịch cũ.
- Dọn đúng listener, capture và timer để view đã gỡ không còn quyền cập nhật.

Một biểu mẫu có thể đang hiển thị dữ liệu mới nhưng chưa có yêu cầu gửi nào. Nó cũng có thể vừa được reset mà bản ghi JavaScript bên cạnh vẫn giữ dữ liệu cũ. Đây không nhất thiết là lỗi của trình duyệt: các tín hiệu đang nói về những việc khác nhau.

Bài này xây dựng một phòng thử biểu mẫu hoàn toàn cục bộ. Người học nhìn đồng thời ba thứ: giá trị control hiện tại, các sự kiện đã nhận và một snapshot do ứng dụng chủ động chốt. Không có tài khoản, máy chủ, lưu trữ hay thao tác gửi dữ liệu ra ngoài.

Kiến thức cần có: lấy phần tử DOM, đọc thuộc tính, đăng ký listener và phân biệt target/currentTarget. Điểm cần luyện là chọn đúng thời điểm đọc và đúng bên chịu trách nhiệm cập nhật, không phải ghi nhớ bốn tên callback.

## 1. Bốn tín hiệu không phải bốn cách gọi cùng một hàm

Có thể đặt bốn câu hỏi trước một yêu cầu sản phẩm:

| Câu hỏi của giao diện | Tín hiệu để xem xét | Nơi phát trong phạm vi bài | Quyết định còn thuộc ứng dụng |
| --- | --- | --- | --- |
| Người dùng vừa sửa nội dung hoặc lựa chọn nào? | `input` | Control đang được chỉnh sửa | Cập nhật preview hay chỉ đánh dấu bản nháp? |
| Người dùng vừa chốt thay đổi ở control nào theo cách tương tác của nó? | `change` | Control có thay đổi được xác nhận | Có làm công việc riêng ở ranh giới này không? |
| Có một lượt yêu cầu gửi đi qua quy trình form? | `submit` | Chính form | Giữ mặc định hay nhận trách nhiệm xử lý thay thế? |
| Có một lượt yêu cầu đưa control về mặc định? | `reset` | Chính form | Cho phép, từ chối, rồi đồng bộ UI nào? |

Hai sự kiện đầu thường bubble nên có thể nghe ở form và lọc `event.target`. Với hai sự kiện sau, form chính là đích; submit không phải một dạng click phát từ nút.

Trong các control thông thường của bài, input/change là thông báo, không phải điểm để hủy thao tác vừa diễn ra. Submit/reset do quy trình form phát là các sự kiện có thể hủy. Vì vậy:

- Không thêm `preventDefault()` vào mọi callback theo thói quen.
- Không coi số lần input là số lần đã lưu.
- Không coi change là lời xác nhận của máy chủ.
- Không coi reset giao diện là xóa mọi trạng thái ứng dụng.

Việc phân biệt giúp tránh chạy cùng một nghiệp vụ ở cả input, change và click của nút. Một ý định không nên vô tình tạo ra ba lần xử lý chỉ vì ba callback đều nghe được nó.

## 2. input theo quá trình sửa; change theo ranh giới chốt

### Đọc trạng thái, không tái dựng văn bản từ phím

Đối với ô văn bản, dùng input để đọc `control.value` hiện tại. Cách này không đòi người dùng phải gõ từng ký tự: dán hoặc sửa vùng chọn cũng là chỉnh sửa nội dung. Không xây bản nháp bằng cách nối `KeyboardEvent.key` hay cộng `InputEvent.data`.

Với văn bản, object thường là InputEvent; ở các control khác có thể là Event. Bộ điều khiển chung không được giả định mọi object đều có data, inputType hoặc isComposing. Mẫu bên dưới đọc dữ liệu từ các control đã biết, nên không cần các trường đó để dựng bản nháp. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

Ví dụ sản phẩm: người học sửa tên một bộ thẻ. Preview cần đổi theo bản nháp, nhưng nút “Chốt cục bộ” mới tạo snapshot độc lập. Người học xóa rồi gõ lại không đồng nghĩa đã tạo nhiều bản đã chốt.

### Đừng định nghĩa change là “bất cứ khi nào mất focus”

Với ô văn bản, một trường hợp quen thuộc là sửa rồi chuyển focus ra ngoài. Chỉ chuyển focus qua một ô không đổi không tạo một thay đổi mới. Với checkbox, bật hoặc tắt là ranh giới rõ hơn; với radio, change thuộc lựa chọn được chọn, không phải một cặp thông báo đối xứng trên cả radio vừa mất chọn. Với select, cơ chế chọn/chốt phụ thuộc kiểu UI của control.

Đừng trì hoãn mọi control tới blur, cũng đừng kỳ vọng một change cho mỗi chữ. [MDN: change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event)

Một chiến lược dễ đọc cho form nhỏ:

1. Input đọc lại bản nháp để cập nhật preview.
2. Change ghi nhận ranh giới chốt của từng control.
3. Submit đọc lại toàn bộ các trường cần dùng trước khi nhận lệnh.
4. Không cộng một lần chốt nghiệp vụ chỉ vì cả input và change xuất hiện.

HTML quy định input đi trước change tương ứng khi chúng áp dụng. Điều đó không tạo tỷ lệ “mỗi input có đúng một change” cho toàn phiên biên tập. [HTML Standard: common event behaviors](https://html.spec.whatwg.org/multipage/input.html#common-event-behaviors)

### Ghi bằng mã cần một đường đồng bộ rõ ràng

Phép gán `title.value = "Sự kiện"` không tự đóng vai thao tác nhập của người dùng. Phòng thử có nút nạp mẫu: mã gán giá trị rồi gọi hàm render trực tiếp, không phát hàng loạt sự kiện giả để làm các phần khác thức dậy.

```js
function loadKnownSample() {
  title.value = "Sự kiện";
  note.value = "Đây là nội dung thử.";
  renderCurrent();
}
```

Đoạn này minh họa lệnh của một thành phần; title, note và renderCurrent phải thuộc cùng phạm vi. Nó không phải helper có quyền sửa mọi form trên trang.

Nút nạp mẫu có thể làm preview đổi trong khi bộ đếm input/change không tăng do chính các phép gán. Nếu trước đó người dùng đang sửa một ô rồi mới bấm nút, việc chuyển focus có thể phát change của thao tác trước; cần tách hai nguyên nhân khi đọc trace.

## 3. submit là ranh giới của biểu mẫu, không phải của con trỏ

### Nghe ở form để không bỏ đường gửi khác

Click vào nút submit chỉ là một đường khởi động. Gửi ngầm theo quy ước thiết bị hoặc `requestSubmit()` cũng có thể dẫn tới submit. Listener nghiệp vụ nằm ở form; không cần thêm handler Enter tự gọi lại cùng nghiệp vụ.

Với quy trình thông thường có kiểm tra ràng buộc, dữ liệu không hợp lệ có thể khiến trình duyệt dừng trước submit và phát invalid trên control. Không thấy submit trong ca ấy chưa đủ kết luận listener gắn sai. [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event)

Trong mẫu, title có required. Khi xóa hết title rồi yêu cầu chốt, mục tiêu là:

- Giữ đường báo lỗi native của trình duyệt.
- Quan sát invalid khi control được kiểm tra và không hợp lệ.
- Không tạo snapshot chốt mới.
- Không đòi tooltip của mọi trình duyệt có cùng câu chữ hay cách đặt focus.

Invalid không bubble như input/change. Mẫu quan sát có chọn lọc ở capture tại form, không thay giao diện báo lỗi native. [MDN: invalid event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event)

### Lấy ý định từ submitter, có chính sách cho null

Một form có thể có hai nút submit cho hai lệnh. Đừng giữ “nút vừa click” trong biến toàn cục rồi đoán lúc submit đến. Dùng `event.submitter` và kiểm tra object có thuộc hợp đồng của thành phần.

Có lượt không có nút kích hoạt; submitter khi ấy có thể là null. Mẫu định nghĩa rõ: null là xem thử, nút chốt đã biết là chốt, object lạ bị bỏ. [MDN: SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)

Muốn khởi động quy trình từ mã với nút cụ thể, `form.requestSubmit(button)` đi qua kiểm tra ràng buộc và quy trình form. Không coi nó là lời hứa sẽ có click tổng hợp, hoặc callback vẫn chạy dù form không hợp lệ. [MDN: requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)

Phương thức `submit()` có hợp đồng khác, không phải bí danh requestSubmit. Trong bài về listener, không dùng nó làm đường điều phối thay thế rồi ngạc nhiên vì handler không chạy.

### Nhận trách nhiệm đồng bộ trước khi chờ

Nếu thay thế mặc định, ứng dụng phải hủy trong lượt xử lý hiện tại. Không chờ Promise rồi mới thử ngăn hành vi đã được quyết định.

Mẫu không có mạng hay Promise lưu dữ liệu, nhưng vẫn preventDefault ngay đầu đường submit của chính form rồi mới đọc snapshot. Khi thêm async sau này phải giữ ranh giới ấy. “Đã chốt cục bộ” chỉ là object trong bộ nhớ trang, không phải “Đã lưu trên máy chủ”.

## 4. reset bắt đầu trước khi control trở về mặc định

### Callback reset đứng trước bước mặc định

Thuật toán reset phát sự kiện có thể hủy trước, rồi mới reset các phần tử liên quan nếu lượt đó được cho phép. Đọc value ngay trong listener có thể vẫn thấy bản đang sửa. Đây là dữ kiện cũ đúng ở thời điểm ấy. [HTML Standard: resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form)

Tách hai nhu cầu:

- Trước mặc định: quyết định có cho reset không; chụp dữ kiện lúc yêu cầu đến.
- Sau lượt hiện tại: đọc lại control để preview khớp trạng thái thực.

Mẫu quản lý một timeout cho việc thứ hai. Callback dùng tham chiếu control riêng, không giữ currentTarget rồi đọc muộn. Delay 0 không có nghĩa chạy tức thì hay trước lần vẽ kế tiếp. Đến lúc chạy, nó phải đọc hiện tại. [MDN: setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout)

Mẫu giữ tạm object reset trong một closure để đọc cờ defaultPrevented sau khi các listener có cơ hội xử lý. Nó không dùng object đó làm kho giá trị hay lịch sử vô hạn. Reset mới thay lịch đối chiếu cũ; dispose hủy lịch.

### Mặc định không đồng nghĩa rỗng

Input có `value="DOM"` có thể trở về DOM, không phải chuỗi rỗng. Checkbox mặc định checked trở về checked. Textarea và option cũng có mặc định riêng.

Reset khôi phục giá trị mặc định, không tự đặt mọi thuộc tính như disabled về điều ứng dụng tưởng tượng. Nếu ứng dụng thay chính mốc mặc định, lượt reset sau có thể đi về mốc mới. [MDN: reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset)

Reset native không biết object lastCommitted, bộ đếm hay thông báo tùy biến. Trong mẫu:

- Control về mặc định nếu reset không bị hủy.
- Snapshot chốt gần nhất được giữ để so sánh.
- Bộ đếm tiếp tục tích lũy.
- Ô chặn reset nằm ngoài form nên không reset theo.
- Không chờ input/change của từng trường để biết form vừa reset.

Nếu sản phẩm muốn “Bắt đầu phiên mới” xóa cả snapshot và bộ đếm, hãy triển khai một lệnh ứng dụng với nghĩa đó, thay vì gán nghĩa ấy cho mọi reset.

### Sơ đồ trách nhiệm của phòng thử

Sơ đồ theo dõi **control, preview và snapshot** riêng biệt. Các nhánh biểu thị đường xử lý, không hứa số lượng hay thứ tự mọi sự kiện do thiết bị phát.

```mermaid
flowchart TD
    A["Control được người dùng chỉnh sửa"] --> B["input hoặc change hợp lệ tới form"]
    B --> C["Đọc control hiện tại và render preview"]
    D["Nút nạp mẫu bằng mã"] --> E{"View còn sống và không composition?"}
    E -->|Có| F["Gán property rồi render, không phát input giả"]
    E -->|Không| X["Không nhận lệnh mới"]
    G["Yêu cầu gửi qua quy trình form"] --> H{"Native validation cho qua?"}
    H -->|Không| I["invalid được quan sát, không có submit của lượt ấy"]
    H -->|Có| J["submit: hủy mặc định và kiểm tra submitter"]
    J --> K{"Quy tắc mẫu hợp lệ và là lệnh chốt?"}
    K -->|Có| L["Chép snapshot nguyên thủy độc lập"]
    K -->|Không| M["Xem thử hoặc từ chối, giữ snapshot cũ"]
    N["Yêu cầu reset"] --> O["Listener đọc trước mặc định và có thể hủy"]
    O -->|Được phép| P["Native reset các control"]
    O -->|Bị hủy| Q["Timer hiện hành đọc control và cờ hủy sau lượt"]
    P --> Q
    Q --> C
    R["Chủ sở hữu dispose"] --> S["Thu hồi phiên, hủy timer và gỡ listener"]
    S --> X
```

`invalid` không phải một lệnh chốt; `change` không đi thẳng sang snapshot. Nhánh reset giữ snapshot cũ dù preview sau đối chiếu đổi về mặc định. Nhánh “không” tại kiểm tra lệnh chốt bao gồm xem thử hợp lệ và các lý do từ chối; thông báo của mã phân biệt chúng.

## 5. Ví dụ hoàn chỉnh: phòng thử bốn loại sự kiện

Tạo file `form-events-lab.html` với toàn bộ nội dung dưới đây rồi mở bằng trình duyệt hiện đại trong môi trường phát triển của bạn.

Chỉ dùng câu mẫu, không nhập dữ liệu riêng tư. Trang không dùng Fetch, storage hay thư viện. Preview/snapshot chỉ tồn tại trong trang; tải lại bắt đầu lại.

Để có lớp an toàn native, form nằm trong dialog mở sẵn và dùng method dialog. Mẫu hủy submit của mình nên thao tác bình thường không đóng dialog. Nếu JavaScript chưa hoạt động, cơ chế dialog không gửi form ra mạng. Đây là lựa chọn phòng thử, không yêu cầu mọi form sản phẩm dùng dialog. Thuộc tính open ở đây không tạo modal hay bẫy Tab. [HTML Standard: form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm)

### Hợp đồng đầu vào và đầu ra của case

**Đầu vào cố định:** title `DOM`, note `Đọc lại ví dụ DOM.`, track `dom`, extra đã chọn; chưa chốt lần nào. Chỉ hai mã nhánh `dom` và `events` được nhận. Ô chặn reset đứng ngoài form; nó là chính sách điều khiển, không thuộc bộ dữ kiện được chốt.

**Sản phẩm:** một file HTML tự chứa với preview bốn trường, năm bộ đếm sự kiện, số lần chốt, snapshot gần nhất và trace tối đa 18 dòng. Các đường sử dụng phải cho kết quả sau, không cần máy chủ:

| Ca độc lập từ lần tải mới | Kết quả để nghiệm thu |
| --- | --- |
| Bấm Xem phiếu thử với mặc định | submit 1, chốt 0, snapshot vẫn “Chưa có.” |
| Bấm requestSubmit nút chốt với mặc định | submit 1, chốt 1, snapshot chứa bộ dữ kiện cố định |
| Nạp mẫu rồi chốt | input/change vẫn 0 do riêng lệnh nạp; snapshot mang title “Sự kiện”, track events, extra false |
| Nạp mẫu, chốt rồi cho reset | Control trở về bộ mặc định sau lượt; snapshot vẫn chứa mẫu đã chốt |
| Nạp mẫu rồi chặn reset | Control vẫn chứa mẫu sau đối chiếu; chỉ số lần yêu cầu reset tăng |

Bộ đếm input/change phụ thuộc chỉnh sửa xảy ra trước đó; bảng chỉ nêu 0 ở ca bấm nút ngay sau tải, không dùng số ấy cho một phiên vừa gõ hoặc chuyển focus.

**Biên 1, hai loại từ chối:** title rỗng bị native validation chặn trước submit; title chỉ có khoảng trắng có thể tới submit nhưng quy tắc trim từ chối. Cả hai giữ snapshot, song không được dùng cùng một trace để giải thích chúng.

**Biên 2, phép đọc mất quyền:** reset rồi gỡ phòng thử trước khi timer chạy phải giữ thông báo đã gỡ, trace rỗng và control bị khóa. Việc xóa timer giúp tránh công việc thừa; cờ disposed và phiên bản còn bảo vệ callback cũ trong một phép thử chủ động cho nó tiếp tục.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử input, change, submit và reset</title>
  <style>
    :root { font-family: system-ui, sans-serif; color-scheme: light dark; }
    body { max-width: 64rem; margin: 1.5rem auto; padding: 0 1rem; }
    dialog[open] {
      position: static;
      box-sizing: border-box;
      width: 100%;
      margin: 1rem 0;
      padding: 1rem;
      border: 2px solid currentColor;
    }
    fieldset { display: grid; gap: .8rem; }
    label { display: grid; gap: .25rem; }
    label.check { display: flex; gap: .5rem; align-items: start; }
    input[type="text"], textarea, select {
      box-sizing: border-box;
      width: 100%;
      max-width: 40rem;
      font: inherit;
    }
    button { min-height: 2.7rem; padding: .45rem .8rem; font: inherit; }
    .actions { display: flex; flex-wrap: wrap; gap: .6rem; }
    .readouts {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
      gap: 1rem;
    }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: .8rem; border: 1px solid; }
    :focus-visible { outline: 3px solid #377bd1; outline-offset: 3px; }
  </style>
</head>
<body>
  <main id="lab">
    <h1>Bản nháp khác với bản đã chốt</h1>
    <p>Chỉ dùng câu mẫu. Mọi dữ liệu chỉ tồn tại trên trang này.</p>
    <label class="check">
      <input id="block-reset" type="checkbox">
      Chặn reset của phòng thử
    </label>

    <dialog open aria-labelledby="form-heading">
      <h2 id="form-heading">Phiếu học tập cục bộ</h2>
      <form id="lesson-form" method="dialog">
        <fieldset id="fields" disabled>
          <legend>Các trường và lệnh thử</legend>
          <label>
            Tên bộ thẻ, bắt buộc
            <input id="title" name="lessonTitle" type="text" value="DOM" required>
          </label>
          <label>
            Ghi chú mẫu
            <textarea id="note" name="lessonNote" rows="3">Đọc lại ví dụ DOM.</textarea>
          </label>
          <label>
            Nhánh học
            <select id="track" name="lessonTrack" required>
              <option value="dom" selected>DOM</option>
              <option value="events">Sự kiện</option>
            </select>
          </label>
          <label class="check">
            <input id="extra" name="withExercise" type="checkbox" checked>
            Có bài tập bổ sung
          </label>
          <div class="actions">
            <button id="review" type="submit">Xem phiếu thử</button>
            <button id="commit" type="submit">Chốt cục bộ</button>
            <button id="native-reset" type="reset">Reset native</button>
            <button id="load-sample" type="button">Nạp mẫu bằng mã</button>
            <button id="request-commit" type="button">requestSubmit nút chốt</button>
            <button id="call-reset" type="button">Gọi reset bằng mã</button>
          </div>
        </fieldset>
      </form>
    </dialog>

    <p id="status" role="status">Đang chuẩn bị phòng thử.</p>
    <h2>Số lần callback đã nhận</h2>
    <p id="counts"></p>
    <div class="readouts">
      <section aria-labelledby="draft-heading">
        <h2 id="draft-heading">Control hiện tại</h2>
        <pre id="current"></pre>
      </section>
      <section aria-labelledby="commit-heading">
        <h2 id="commit-heading">Snapshot đã chốt gần nhất</h2>
        <pre id="committed">Chưa có.</pre>
      </section>
    </div>
    <h2>Trace tối đa 18 dòng</h2>
    <p>Trace chỉ ghi tên control, độ dài tiêu đề và nhãn trạng thái, không chép ghi chú.</p>
    <pre id="trace"></pre>
    <div class="actions">
      <button id="clear-trace" type="button">Xóa trace, giữ bộ đếm</button>
      <button id="dispose" type="button">Gỡ phòng thử</button>
    </div>
  </main>

  <script>
  (() => {
    "use strict";

    const root = document.getElementById("lab");
    const form = root.querySelector("#lesson-form");
    const fields = root.querySelector("#fields");
    const title = root.querySelector("#title");
    const note = root.querySelector("#note");
    const track = root.querySelector("#track");
    const extra = root.querySelector("#extra");
    const blockReset = root.querySelector("#block-reset");
    const reviewButton = root.querySelector("#review");
    const commitButton = root.querySelector("#commit");
    const loadButton = root.querySelector("#load-sample");
    const requestButton = root.querySelector("#request-commit");
    const resetButton = root.querySelector("#call-reset");
    const clearButton = root.querySelector("#clear-trace");
    const disposeButton = root.querySelector("#dispose");
    const status = root.querySelector("#status");
    const countsView = root.querySelector("#counts");
    const currentView = root.querySelector("#current");
    const committedView = root.querySelector("#committed");
    const traceView = root.querySelector("#trace");

    const controls = [title, note, track, extra];
    const textControls = [title, note];
    const allowedTracks = new Set(["dom", "events"]);
    const registry = [];
    const composing = new Set();
    const counts = { input: 0, change: 0, submit: 0, reset: 0, invalid: 0 };
    let commits = 0;
    let lastCommitted = null;
    let lines = [];
    let disposed = false;
    let resetTimer = null;
    let resetVersion = 0;

    function listen(target, type, callback, capture = false) {
      target.addEventListener(type, callback, capture);
      registry.push({ target, type, callback, capture });
    }

    function readCurrent() {
      return {
        title: title.value,
        note: note.value,
        track: track.value,
        extra: extra.checked
      };
    }

    function renderCounts() {
      countsView.textContent =
        "input=" + counts.input +
        "; change=" + counts.change +
        "; submit=" + counts.submit +
        "; reset=" + counts.reset +
        "; invalid=" + counts.invalid +
        "; chốt=" + commits;
    }

    function renderCurrent() {
      currentView.textContent = JSON.stringify(readCurrent(), null, 2);
      renderCounts();
    }

    function record(label, control = null) {
      const name = control ? control.id : "form";
      lines.push(label + " | " + name +
        " | title.length=" + title.value.length +
        " | composing=" + composing.size);
      lines = lines.slice(-18);
      traceView.textContent = lines.join("\n");
    }

    function ownedControl(target) {
      return controls.includes(target) && target.form === form;
    }

    function onInput(event) {
      if (disposed || !ownedControl(event.target)) return;
      counts.input += 1;
      record("input", event.target);
      renderCurrent();
    }

    function onChange(event) {
      if (disposed || !ownedControl(event.target)) return;
      counts.change += 1;
      record("change", event.target);
      renderCurrent();
    }

    function onCompositionStart(event) {
      if (disposed || !textControls.includes(event.target)) return;
      composing.add(event.target);
      record("compositionstart", event.target);
    }

    function onCompositionEnd(event) {
      if (disposed || !textControls.includes(event.target)) return;
      composing.delete(event.target);
      record("compositionend", event.target);
      renderCurrent();
    }

    function onInvalid(event) {
      if (disposed || !ownedControl(event.target)) return;
      counts.invalid += 1;
      record("invalid", event.target);
      status.textContent = "Chưa có submit hợp lệ; xem báo lỗi native của control.";
      renderCurrent();
    }

    function onSubmit(event) {
      if (event.target !== form) return;
      event.preventDefault();
      if (disposed) return;

      counts.submit += 1;
      const submitter = event.submitter;
      let mode = null;
      if (submitter === commitButton) mode = "commit";
      if (submitter === reviewButton || submitter === null) mode = "review";
      record("submit:" + (mode || "không thuộc hợp đồng"));

      if (!event.cancelable || !event.defaultPrevented) {
        status.textContent = "Không nhận lệnh thay thế vì không hủy được mặc định.";
        renderCurrent();
        return;
      }
      if (mode === null || composing.size > 0) {
        status.textContent = "Không nhận lệnh lạ hoặc lệnh trong lúc đang composition.";
        renderCurrent();
        return;
      }

      const snapshot = readCurrent();
      const acceptable =
        title.validity.valid &&
        track.validity.valid &&
        snapshot.title.trim().length > 0 &&
        allowedTracks.has(snapshot.track);

      if (!acceptable) {
        status.textContent = "Phiếu chưa phù hợp quy tắc mẫu; giữ snapshot cũ.";
        renderCurrent();
        return;
      }

      if (mode === "commit") {
        lastCommitted = Object.freeze({ ...snapshot });
        commits += 1;
        committedView.textContent = JSON.stringify(lastCommitted, null, 2);
        status.textContent = "Đã chốt một snapshot cục bộ, không lưu ra ngoài.";
      } else {
        status.textContent = "Đã xem phiếu thử; chưa tạo snapshot đã chốt mới.";
      }
      renderCurrent();
    }

    function scheduleAfterReset(event) {
      resetVersion += 1;
      const version = resetVersion;
      if (resetTimer !== null) window.clearTimeout(resetTimer);

      resetTimer = window.setTimeout(() => {
        if (disposed || version !== resetVersion) return;
        resetTimer = null;
        const canceled = event.defaultPrevented;
        renderCurrent();
        record(canceled ? "reset:bị hủy, đối chiếu hiện tại" :
          "reset:qua mặc định, đối chiếu hiện tại");
        status.textContent = canceled ?
          "Reset đã bị hủy; đã đọc lại control hiện tại." :
          "Đã đọc lại sau lượt reset; snapshot đã chốt vẫn được giữ.";
      }, 0);
    }

    function onReset(event) {
      if (disposed || event.target !== form) return;
      counts.reset += 1;
      if (blockReset.checked || composing.size > 0) event.preventDefault();
      record("reset:trước mặc định");
      renderCurrent();
      scheduleAfterReset(event);
    }

    function onLoadSample() {
      if (disposed) return;
      if (composing.size > 0) {
        status.textContent = "Kết thúc composition trước khi thay câu mẫu.";
        return;
      }
      title.value = "Sự kiện";
      note.value = "Đây là nội dung thử.";
      track.value = "events";
      extra.checked = false;
      record("lệnh:nạp mẫu, không giả input/change");
      renderCurrent();
      status.textContent = "Đã nạp mẫu bằng mã; chưa chốt cục bộ.";
    }

    function onRequestCommit() {
      if (disposed) return;
      form.requestSubmit(commitButton);
    }

    function onCallReset() {
      if (disposed) return;
      form.reset();
    }

    function onClearTrace() {
      if (disposed) return;
      lines = [];
      traceView.textContent = "";
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      resetVersion += 1;
      if (resetTimer !== null) {
        window.clearTimeout(resetTimer);
        resetTimer = null;
      }
      composing.clear();
      for (const entry of registry) {
        entry.target.removeEventListener(
          entry.type, entry.callback, entry.capture
        );
      }
      registry.length = 0;
      fields.disabled = true;
      blockReset.disabled = true;
      clearButton.disabled = true;
      disposeButton.disabled = true;
      lines = [];
      traceView.textContent = "";
      status.textContent = "Đã gỡ hành vi; giữ các bản đọc để đối chiếu, không còn tác vụ chờ.";
    }

    listen(form, "input", onInput);
    listen(form, "change", onChange);
    listen(form, "compositionstart", onCompositionStart);
    listen(form, "compositionend", onCompositionEnd);
    listen(form, "invalid", onInvalid, true);
    listen(form, "submit", onSubmit);
    listen(form, "reset", onReset);
    listen(loadButton, "click", onLoadSample);
    listen(requestButton, "click", onRequestCommit);
    listen(resetButton, "click", onCallReset);
    listen(clearButton, "click", onClearTrace);
    listen(disposeButton, "click", dispose);

    fields.disabled = false;
    renderCurrent();
    status.textContent = "Phòng thử sẵn sàng. Thử từng ca từ một lần tải mới.";
  })();
  </script>
</body>
</html>
```

### 5.1. Các giá trị ban đầu để đối chiếu

Control hiện tại phải biểu diễn bộ dữ kiện:

```json
{
  "title": "DOM",
  "note": "Đọc lại ví dụ DOM.",
  "track": "dom",
  "extra": true
}
```

Bộ đếm đều 0, chưa có snapshot, chặn reset chưa bật. Bộ đếm là số callback bộ điều khiển nhận là đúng control, không phải số phím vật lý.

Ở lần tải mới, bấm Nạp mẫu: title thành “Sự kiện”, note thành “Đây là nội dung thử.”, track events và extra false; các phép gán không tăng input/change. Bấm Chốt cục bộ: submit tăng 1, chốt tăng 1, snapshot có bốn giá trị ấy.

Textarea ban đầu dùng text giữa hai thẻ, không dùng thuộc tính value trên markup. Nạp mẫu chỉ đổi giá trị hiện tại, không đổi mốc reset.

### 5.2. Năm quyết định thiết kế

**Control là bản nháp, snapshot là bản được nhận.** readCurrent trả object mới với chuỗi/boolean. Chốt sao chép chúng, không giữ Event/control làm dữ liệu chốt. Sửa control sau không làm snapshot cũ đổi.

**Preview/trace chỉ là văn bản.** textContent không diễn giải chuỗi thành HTML. Trace giới hạn 18 dòng, không chép ghi chú; preview hiển thị câu mẫu vì đó là chức năng được công bố.

**Mã không đóng giả thiết bị.** Nạp mẫu gọi render; requestSubmit gọi quy trình form; reset bằng mã gọi reset. Không có lệnh đổi state bằng cách phát input giả rồi phụ thuộc listener tình cờ nhận.

**Reset có hai lần đọc khác mục đích.** “Trước mặc định” chụp lúc sự kiện đến; timer đọc hiện tại sau lượt. Nếu mã khác sửa control trước timer, kết quả sau là hiện tại đã sửa thêm, không phải ảnh lịch sử ngay sau reset.

**Gỡ bao phủ listener và lịch.** Registry giữ object/callback/capture. Invalid phải được gỡ với capture true. Dispose đặt cờ, thu hồi phiên bản timer rồi gỡ/khóa điều khiển. Callback cũ không còn quyền đổi thông báo. [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)

### 5.3. Những điều cố ý không làm

Mẫu không dùng novalidate, không thay tooltip, không gọi lại checkValidity trong handler invalid. Như vậy ca “title rỗng không có submit” dễ giải thích. Đọc `validity.valid` để quyết định nhận snapshot không tự phát thêm invalid như một lời gọi kiểm tra chủ động.

Mẫu không chuẩn hóa title.value trong lúc biên tập. Trim chỉ quyết định nhận snapshot, không xóa khoảng trắng khỏi control. Composition giữ ranh giới không thay mẫu/reset/chốt khi biết đang ghép. Nó không thay kiểm thử bộ gõ thật trên môi trường mục tiêu. [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event)

Mẫu không đưa focus sang preview sau mỗi input. Thông báo ngắn dùng role status; dữ liệu dài không thành một vùng sống đọc lại sau mỗi chữ. Các control native vẫn nhận Tab, Shift+Tab, Space và Enter theo ngữ cảnh.

## 6. Ma trận thử: mỗi ca dùng dữ kiện riêng

Dùng bản trang mới cho mỗi ca. Nếu cần chuẩn bị, làm đúng phần chuẩn bị rồi ghi bộ đếm tại thời điểm bắt đầu đo. Không cộng dồn số lần giữa các ca.

| Ca | Chuẩn bị, thao tác | Đầu ra cần quan sát |
| --- | --- | --- |
| Sửa text | Sửa title từ DOM thành câu mẫu, rồi chuyển focus | Preview theo hiện tại; input có thể nhiều lần, change ở ranh giới; chưa có snapshot |
| Không sửa | Focus title rồi rời đi, không đổi nội dung | Không tự chốt, không có change chỉ vì blur |
| Checkbox | Bật/tắt extra native | Đọc checked, không dùng chuỗi value làm boolean |
| Select | Chọn events và hoàn tất lựa chọn theo UI thiết bị | Preview events; không ép mọi thiết bị có cùng số sự kiện trung gian |
| Nạp mẫu | Bấm ngay sau tải | Bốn giá trị đổi; input/change vẫn 0 vì không có chỉnh sửa trước |
| Xem thử | Bấm Xem phiếu thử với mặc định hợp lệ | submit 1, chốt 0, chưa có snapshot |
| Chốt từ mã | Bấm requestSubmit nút chốt với mặc định hợp lệ | submit 1, chốt 1; ý định từ commitButton, không phải nút helper |
| Native không hợp lệ | Xóa title rồi yêu cầu chốt | invalid tăng; lượt kiểm tra không hợp lệ không tạo submit; snapshot không đổi |
| HTML hợp lệ nhưng sai quy tắc mẫu | Title chỉ có khoảng trắng rồi chốt | Submit có thể chạy nhưng trim khiến không nhận snapshot; control không bị sửa ngầm |
| Reset cho phép | Nạp mẫu, chốt, chặn tắt, rồi reset | Trong handler còn dữ kiện cũ; sau lượt control về mặc định; snapshot giữ mẫu đã chốt |
| Reset bị hủy | Nạp mẫu, bật chặn bên ngoài form, reset | reset tăng; preview vẫn là mẫu đã nạp |
| Gỡ | Gỡ rồi thử control đã khóa | Không tăng bộ đếm/trace do bộ điều khiển; các bản đọc cũ vẫn hiển thị |

Đừng kết luận toàn bộ lần bấm reset không được có change. Nếu focus trước đó ở ô đã sửa, chuyển focus tới nút có thể chốt thay đổi **trước** yêu cầu reset. Điều phải chứng minh là không dùng reset như một chuỗi chỉnh sửa người dùng rồi chờ input/change của từng control.

Phát Event tên reset chỉ để xem callback có chạy không không chứng minh giá trị đã được reset. Dùng nút native hoặc form.reset khi kiểm tra hành vi đó. Tương tự, phát Event tên submit không chứng minh đã qua validation, chọn submitter và quy trình gửi.

Tách tầng bằng chứng:
- Fixture kiểm tra quy tắc snapshot, nhánh mode và quyền cập nhật sau dispose.
- Trình duyệt thật kiểm tra native validation, focus, select và bộ gõ.
- Không gọi kết quả mock là kết quả thiết bị cảm ứng hoặc bộ gõ tiếng Việt.

## 7. Khi thêm async, xác định cái gì đang được nhận

Giả sử sau submit cần kiểm tra mã bài qua một dịch vụ. Đây là mở rộng, không có trong phòng thử. Trước await, chọn chính sách:

| Câu hỏi | Một lựa chọn rõ ràng | Lỗi khi bỏ qua |
| --- | --- | --- |
| Đầu vào kiểm tra? | Snapshot lúc nhận lệnh | Kết quả cũ gắn với control mới |
| Sửa trong lúc chờ? | Cho phép, nhưng kết quả phải còn đúng phiên/revision | Callback muộn ghi đè preview |
| Reset có hủy công việc chờ? | Quy định riêng cho reset được cho phép | Reset bị từ chối nhưng công việc bị xóa |
| Một hay nhiều lượt? | Ticket riêng cho chủ sở hữu hiện hành | finally lượt cũ làm lượt mới hết busy |
| Tháo view? | Thu hồi quyền nhận rồi dọn việc có thể dọn | Form đóng nhưng thông báo cũ xuất hiện |

Không giải quyết bằng cách gắn cùng async handler vào input, change và submit. Nhịp và nghĩa khác nhau: preview có thể dùng input đồng bộ, còn kiểm tra snapshot chỉ qua submit đã hủy mặc định.

Reset có thể bị listener khác hủy. Bộ điều khiển lớn không nên xóa một công việc không thể phục hồi ngay khi vừa nghe reset rồi giả định reset thành công. Có thể gom quyết định vào một chủ sở hữu hoặc chờ kết quả cuối lượt trước khi áp dụng chính sách. Mẫu chỉ xếp phép đọc rẻ, vẫn hợp lệ khi reset bị hủy.

Nếu giá trị nạp từ model bằng mã, có lệnh loadFromModel cập nhật control lẫn phần dẫn xuất. Lệnh ấy không cần phát phím giả để trở thành thay đổi hợp lệ.

## 8. Chẩn đoán bằng trách nhiệm và thời điểm

Đi theo một lần tương tác cụ thể:
1. Xác định control/form là đích.
2. Listener đang nghe trạng thái hay yêu cầu mặc định?
3. Đọc dữ kiện ngay lúc callback chạy, đừng mở Event muộn rồi đoán quá khứ.
4. Ai còn có thể hủy sau listener hiện tại?
5. Đối chiếu control, preview, snapshot như ba lớp riêng.
6. Lệnh ghi bằng mã có đồng bộ phần ứng dụng không?
7. Công việc chờ còn thuộc view/phiên hiện tại không?

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Preview chỉ đổi khi rời ô, hoặc gọi change là “đã lưu” | Dùng ranh giới chốt của control thay cho nhịp chỉnh sửa và kết quả lưu; người đọc bị báo sai trạng thái | Dùng input đọc value cho preview; giữ change là quan sát control, snapshot chỉ đổi ở lệnh nhận hợp lệ |
| Enter tạo hai lần chốt | Handler keydown và submit cùng gọi nghiệp vụ | Đặt một nơi nhận tại submit của form; để nút native và requestSubmit khởi động đúng quy trình |
| Form rỗng không có submit log rồi bị kết luận hỏng | Native validation đã dừng trước submit; thêm đường điều phối khác sẽ che nguyên nhân | Quan sát invalid ở capture, giữ required và thử lại với dữ kiện hợp lệ |
| Đoán nút gửi từ activeElement hoặc biến “nút vừa click” | Gửi bằng mã hoặc theo quy ước thiết bị không khớp giả định ấy | Kiểm tra event.submitter theo object đã biết; định nghĩa riêng nhánh null và từ chối object lạ |
| Reset log vẫn chứa dữ kiện cũ, hoặc reset xong snapshot không bị xóa | Đọc trước mặc định bị nhầm với kết quả sau reset; native form cũng không sở hữu snapshot JavaScript | Giữ lần đọc trước để giải thích yêu cầu; đối chiếu control sau lượt; chỉ xóa snapshot bằng một lệnh ứng dụng nếu sản phẩm yêu cầu |
| Nạp mẫu làm control đổi nhưng preview lệch | Phép gán property không tự phát input/change | Cùng lệnh nạp phải gọi renderCurrent sau khi gán; không phát hàng loạt sự kiện giả làm tín hiệu phụ thuộc |
| Bộ đếm hoặc status lại đổi sau khi gỡ | Chỉ khóa nút mà chưa gỡ đăng ký, hoặc callback reset cũ vẫn có quyền ghi | Gỡ đúng target/type/callback/capture, đặc biệt invalid capture true; hủy timer và kiểm tra disposed/phiên bản |
| Đóng form hoặc xóa việc chờ ngay khi vừa nghe reset | Listener sau còn có thể hủy; một yêu cầu bị từ chối lại gây mất trạng thái không phục hồi | Gom quyết định vào chủ sở hữu hoặc đợi kết quả cuối lượt; demo chỉ xếp phép đọc hiện tại rẻ và an toàn cho cả hai kết quả |

## Bài thực hành

Mỗi bài dùng bản mới hoặc fixture chỉ có dữ kiện đã nêu. Dự đoán trước khi chạy; ghi kết quả theo trạng thái, không theo số phím.

### Bài 1. Tách xem thử với chốt

Đầu vào mặc định hợp lệ, chưa có snapshot. Bấm Xem phiếu thử, rồi Chốt cục bộ; sau đó sửa title thành “Bố cục” nhưng chưa submit nữa.

Ghi submit/chốt sau từng bước, title của preview và snapshot cuối. Giải thích vì sao một bên đổi, một bên giữ. Không thêm click listener vào hai nút submit.

### Bài 2. Reset có điều kiện

Nạp mẫu, chốt snapshot, bật ô chặn reset bên ngoài form. Thử reset, rồi tắt chặn và thử lần nữa trong một lượt riêng.

Mô tả control hiện tại, snapshot, ô chặn, bộ đếm reset sau từng yêu cầu. Chỉ rõ lần đọc nào đứng trước mặc định; đợi dòng đối chiếu mới kết luận dữ liệu sau lượt.

### Bài 3. Ghi bằng mã không phải một lần gõ

Dùng bản mới. Thêm một nút type button chỉ đặt title thành “Quan sát”, không đổi ba trường khác. Nút cập nhật preview ngay, không phát input/change giả, không chốt.

Kỳ vọng khi bấm ngay sau tải: chỉ title preview đổi; input/change/submit/chốt vẫn 0. Listener nút nằm trong registry để dispose gỡ được. Không đổi mốc mặc định: reset vẫn đưa title về DOM.

### Bài 4. Ranh giới validation

Ca A ở bản mới: xóa title thành chuỗi rỗng rồi chốt. Ca B ở bản khác: title gồm ba dấu cách rồi chốt.

So sánh vì sao cả hai không có snapshot mới nhưng đường sự kiện có thể khác. Phân biệt validation native với quy tắc trim. Không đổi HTML để tránh báo lỗi, không thêm đường gửi khác.

### Bài 5. Timer cũ sau khi gỡ

Trong fixture được kiểm soát, gọi reset rồi dispose trong cùng đoạn đồng bộ, trước khi timer được chạy. Sau đó cho timer tiếp tục.

Kỳ vọng: status cuối vẫn thông báo đã gỡ, trace rỗng, callback cũ không render hay bật control. Dispose lần hai không tạo hiệu ứng. Giải thích cả clearTimeout lẫn cờ disposed/phiên bản, không dùng riêng một yếu tố làm bằng chứng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Sau Xem phiếu thử: submit 1, chốt 0, snapshot chưa có. Sau Chốt cục bộ: submit 2, chốt 1, snapshot có title `DOM`, note mặc định, track `dom`, extra true. Sau sửa title thành “Bố cục”, preview đọc title mới qua input nhưng snapshot vẫn có title DOM; submit/chốt không tăng vì chưa có yêu cầu mới.

Không áp số input/change cố định cho bước sửa: cách nhập và thời điểm chuyển focus có thể tạo nhịp khác nhau. Điều phải chứng minh là snapshot chứa object chuỗi/boolean độc lập, không giữ một control sống để tự đổi theo. Không cần thêm click handler cho hai nút submit.

### Đáp án bài 2

Sau nạp và chốt, snapshot là bộ mẫu “Sự kiện” / “Đây là nội dung thử.” / events / false, chốt 1. Yêu cầu reset thứ nhất làm reset 1; ô chặn true khiến lượt bị hủy. Cả trong handler lẫn sau timer, control vẫn chứa bộ mẫu và snapshot không đổi.

Tắt chặn rồi yêu cầu lần hai làm reset 2. Ngay trong handler, control còn bộ mẫu; sau lượt, control trở về DOM / ghi chú mặc định / dom / true. Snapshot vẫn là bộ mẫu đã chốt, số chốt không tăng. Ô chặn false vẫn false vì đứng ngoài form; hành động bật/tắt nó không tăng input/change của bộ điều khiển do không thuộc danh sách control được nhận.

Timer không chụp lại quá khứ. Nếu có mã khác sửa control sau reset mà trước callback, báo cáo sau phải phản ánh control lúc callback thật sự chạy. Bài thử chuẩn không chen thêm phép ghi đó.

### Đáp án bài 3

Thêm `<button id="title-only" type="button">Đổi riêng title</button>` trong fieldset, rồi chèn đoạn dưới **bên trong IIFE của bản HTML**, sau khi các helper đã được khai báo và trước dòng mở khóa fieldset:

```js
const titleOnlyButton = root.querySelector("#title-only");
listen(titleOnlyButton, "click", () => {
  if (disposed || composing.size > 0) return;
  title.value = "Quan sát";
  renderCurrent();
  status.textContent = "Đổi riêng title của bản nháp, chưa chốt.";
});
```

Bấm ngay sau tải cho preview title “Quan sát”, ba giá trị khác giữ mặc định. Các bộ đếm input/change/submit/chốt vẫn 0; lệnh gán không tạo callback chỉnh sửa người dùng. Không gán defaultValue nên reset được phép vẫn đưa title về DOM. Khi gỡ, registry gỡ callback mới và fieldset khóa cả nút được thêm. Đây là chỉnh sửa một bản thử, không dán thêm callback ngoài IIFE rồi mong truy cập biến nội bộ.

### Đáp án bài 4

Ca A: required của input text không chấp nhận giá trị rỗng. Với đường native trong mẫu, validation phát invalid ở control và không đi tới submit của lượt đó; snapshot chưa có.

Ca B: ba dấu cách không phải chuỗi rỗng theo required của control này, nên lượt có thể tới submit. Handler hủy mặc định, tăng submit rồi thấy `snapshot.title.trim().length === 0` và từ chối chốt. Không tăng commits, không đổi giá trị thô của control, không có snapshot mới.

Cả hai đều từ chối nhưng ở hai lớp. Số callback input/change khi chuẩn bị dữ liệu không phải căn cứ phân biệt; đọc invalid/submit và snapshot. Không sửa required hay thêm đường gửi khác để làm ca A “giống” ca B.

### Đáp án bài 5

Reset được nhận đã xếp một timer, nhưng dispose trong cùng đoạn đồng bộ đặt disposed true, tăng resetVersion, clearTimeout, gỡ 12 listener và xóa trace. Status cuối là thông báo đã gỡ; fieldset và các nút điều khiển ngoài form đã khóa.

Trong lịch thông thường, timer bị hủy nên không chạy. Để kiểm tra lớp bảo vệ thứ hai trong fixture, giữ tham chiếu callback trước khi clearTimeout rồi chủ động cho callback cũ chạy: nó phải trả về vì disposed hoặc version không còn khớp, trước mọi render/status. Đây là mô phỏng quyền cập nhật, không phải khẳng định trình duyệt chạy timer đã hủy. Dispose lần hai trả sớm; không phát sinh đăng ký, timer hay lần ghi mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ô được focus rồi blur mà không sửa không nhất thiết có change, và vì sao số input không phải số ký tự cuối?
2. Tại sao title rỗng và title gồm ba dấu cách đều không được chốt nhưng có thể khác đường invalid/submit?
3. Trong lượt do nút helper gọi requestSubmit(commitButton), submitter và currentTarget của listener form biểu diễn hai đối tượng nào?
4. Vì sao listener reset đọc giá trị cũ, và vì sao defaultPrevented trong callback đối chiếu đáng chú ý hơn giá trị đọc ngay ở listener đầu tiên?
5. Khi nạp mẫu bằng property, điều gì cần cập nhật trực tiếp và điều gì không tự thay đổi: preview, input/change hay mốc reset?
6. Vì sao chỉ đặt fieldset.disabled khi gỡ chưa đủ, và tại sao registry phải giữ capture của invalid?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Change liên quan một thay đổi được chốt, không phải mọi blur. Input nói về chỉnh sửa như gõ, dán, thay vùng chọn hoặc xóa; chúng không có quan hệ một-một với số phím hay số ký tự còn lại. Đọc value hiện tại thay vì cộng sự kiện.
2. Chuỗi rỗng vi phạm required trước submit của quy trình native. Chuỗi dấu cách có thể qua required nhưng bị quy tắc trim của ứng dụng từ chối sau khi submit đã được nhận. Hai lớp kiểm tra có trách nhiệm khác nhau.
3. Submitter là commitButton được truyền cho requestSubmit, còn currentTarget là form đang có listener thực thi. Nút helper chỉ khởi động lệnh bằng mã, không trở thành submitter chỉ vì đang giữ focus hoặc nhận click.
4. Reset được phát trước thuật toán khôi phục control và có thể bị hủy. Listener phía sau còn có cơ hội gọi preventDefault; callback sau lượt đọc cờ cuối cùng cùng control hiện tại. Nó không chứng minh thời điểm control đổi bằng một snapshot lịch sử.
5. Lệnh nạp phải đồng bộ preview sau phép gán. Riêng phép gán không tự phát input/change; đổi value hiện tại không đồng nghĩa đổi defaultValue hoặc selected/defaultChecked trong markup. Mốc reset của demo được giữ nguyên.
6. Disabled ngăn một số đường thao tác native nhưng không thu hồi mọi listener hay timer do mã sở hữu. Registry cho phép remove đúng callback và capture; invalid được nghe capture true, nên gỡ sai capture sẽ không khớp đăng ký. Guard disposed/phiên bản chặn công việc cũ dù fixture cho nó tiếp tục.

</details>

## Checklist trước khi xuất bản

- [ ] Dùng đúng bốn control thuộc form; sự kiện từ control lạ không tăng bộ đếm của phòng thử.
- [ ] Preview đọc value/checked hiện tại; không dựng nội dung từ số phím, input.data hay object Event giữ lâu.
- [ ] Ca nạp mẫu ngay sau tải đổi bốn trường nhưng không tăng input/change do riêng phép gán.
- [ ] Xem thử tăng submit mà không chốt; chốt hợp lệ tạo object độc lập và chỉ tăng một lần.
- [ ] Nút helper truyền commitButton cho requestSubmit; handler không đoán ý định từ focus.
- [ ] Title rỗng giữ báo lỗi native và không có submit của lượt không hợp lệ; dấu cách bị quy tắc mẫu từ chối riêng.
- [ ] Khi biết đang composition, không nạp mẫu/reset/chốt làm gián đoạn bản đang biên tập; kiểm thử IME thật được ghi riêng.
- [ ] Đối chiếu reset trước/sau đúng thời điểm; reset không bị hủy đưa về mặc định chứ không ép mọi trường rỗng.
- [ ] Reset bị hủy giữ control và snapshot; chính sách ứng dụng không xóa công việc không phục hồi chỉ vì nghe yêu cầu.
- [ ] Reset liên tiếp chỉ giữ lịch đối chiếu mới nhất; callback đọc hiện tại, không hứa snapshot ngay sau mặc định.
- [ ] Dispose gỡ đủ 12 đăng ký với capture đúng, hủy timer và chặn callback cũ; bản thêm nút phải cập nhật số đăng ký tương ứng.
- [ ] Dùng câu mẫu cục bộ, trace tối đa 18 dòng và textContent; không gửi dữ liệu, lưu trữ, hay gọi kết quả mock là kiểm thử native.

## Kết luận

Chọn sự kiện theo câu hỏi: input theo chỉnh sửa, change theo ranh giới chốt của control, submit cho yêu cầu form, reset cho yêu cầu về mặc định. Sau đó chọn đúng lúc đọc và đúng lớp dữ liệu cần cập nhật.

Bộ điều khiển dễ tin cậy có đường rõ cho người dùng, lệnh ghi bằng mã, reset được cho phép/bị hủy và điểm kết thúc quyền cập nhật. Nó không phát mọi tên sự kiện để các phần khác tự đoán.

## Tài liệu tham khảo

- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): dữ liệu control, Event/InputEvent và thay đổi không tự phát input.
- [MDN: change event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/change_event): ranh giới chốt theo text, checkbox, radio và lựa chọn.
- [HTML Standard: common event behaviors](https://html.spec.whatwg.org/multipage/input.html#common-event-behaviors): mô hình chuẩn input/change.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event): đích form, validation và gửi ngầm.
- [MDN: submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): kiểm tra nguồn nút và nhánh null.
- [MDN: requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): yêu cầu quy trình gửi bằng mã.
- [MDN: reset event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset_event) và [reset()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reset): sự kiện, phương thức và mặc định control.
- [HTML Standard: resetting a form](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#resetting-a-form): thứ tự reset; cùng trang có thuật toán gửi và method dialog.
- [MDN: invalid](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/invalid_event): quan sát validation.
- [MDN: setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): callback trì hoãn không chạy tức thời.
- [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): kết thúc/hủy phiên ghép.
- [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): gỡ đúng callback và capture.
