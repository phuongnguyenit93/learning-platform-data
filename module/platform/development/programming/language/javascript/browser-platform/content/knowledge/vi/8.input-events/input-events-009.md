# Hỗ trợ bộ gõ tiếng Việt và tránh xử lý sai khi đang composition

> **Trọng tâm bài học:** Giữ nguyên văn bản tiếng Việt đang được bộ gõ biên tập, rồi cập nhật đầu ra dẫn xuất ở ranh giới thích hợp. **Nguyên tắc cốt lõi:** Giá trị của control, trạng thái composition và quyền của công việc đang chờ là ba hợp đồng riêng; kết thúc phiên soạn không phải xác nhận gửi hay lưu.

## Mục tiêu học tập

- Phân biệt giá trị toàn ô nhập với dữ liệu của một phiên composition và metadata của từng sự kiện.
- Thiết kế đường cập nhật preview nhận được cả gõ tiếng Việt, dán và phép gán do ứng dụng sở hữu.
- Kiểm chứng timer cũ không thay preview trong phiên soạn hoặc sau khi view kết thúc.
- Giải thích vì sao Enter chốt bộ gõ không tự xác nhận một lệnh nghiệp vụ.
- So sánh chuỗi chuẩn tắc bằng NFC mà không ghi đè giá trị thô hoặc đánh đồng UTF-16 với grapheme.
- Lập bảng thử bộ gõ thật và dán cùng câu, ghi rõ môi trường cùng giới hạn của bằng chứng.

## 1. Nội dung người dùng viết không phải chuỗi phím người dùng nhấn

Một ô nhập tên bài học cần giữ được “Tiếng Việt” dù người học gõ bằng bộ gõ tiếng Việt, chọn một đề xuất của bàn phím trên điện thoại, dán câu có sẵn hay sửa dấu ở giữa từ. Đó là yêu cầu về **kết quả biên tập văn bản**, không phải yêu cầu đếm phím.

Bộ gõ có thể đang xây dựng một đoạn văn bản tạm: thay chữ cơ sở, thêm hoặc đổi dấu, thay ứng viên, rồi mới kết thúc lượt soạn. Trình duyệt cung cấp nhóm sự kiện composition cho những phiên mà nền tảng biểu lộ qua DOM. Trong lúc ấy, giá trị mà trang nhìn thấy có thể đang được sửa tiếp. Nếu mã của ứng dụng tự thay toàn bộ `value` sau mỗi lần nhận phím, hai bên cùng giành quyền sửa ô nhập.

Trong bài này, “composition” chỉ phiên soạn văn bản do hệ thống nhập liệu phối hợp với trình duyệt. Nó không phải một tính năng chỉ dành cho một ngôn ngữ. Người học tiếng Việt cần nó vì thao tác thêm dấu dễ làm lộ lỗi của mã xử lý đầu vào quá sớm.

Ba mục đích phải tách ra ngay từ đầu:

| Mục đích | Nguồn thông tin phù hợp | Điều không nên suy ra |
| --- | --- | --- |
| Biết ô nhập hiện chứa gì | Đọc `value` của đúng control khi xử lý thay đổi | Một phím tương ứng một ký tự |
| Biết có phiên soạn đang diễn ra | Sự kiện composition và cờ của sự kiện liên quan | Mọi bộ gõ đều phát cùng số sự kiện |
| Chạy một lệnh của ứng dụng | Hành động có hợp đồng rõ, như nút xem trước | Enter luôn là ý định gửi hoặc xác nhận nghiệp vụ |

Ví dụ xuyên suốt là một phòng thử **cục bộ**: một `textarea` nhập văn bản mẫu, một bản xem trước, vài thông tin về trạng thái và nhật ký metadata có thể bật riêng. Không gửi nội dung đi đâu, không lưu vào bộ nhớ trình duyệt và không nghe phím trên toàn trang. Đây là cách quan sát lỗi nhập liệu mà không biến việc gỡ lỗi thành thu thập văn bản người dùng.

## 2. Hiểu vòng đời composition mà không đóng đinh một trace

### Ba sự kiện mô tả phiên soạn

- `compositionstart`: nền tảng thông báo bắt đầu một phiên.
- `compositionupdate`: dữ liệu của phiên thay đổi; không đồng nghĩa người dùng đã hoàn tất từ hoặc câu.
- `compositionend`: phiên được hoàn tất **hoặc bị hủy**. Không thể coi mọi lần kết thúc là một lệnh gửi thành công.

[`CompositionEvent.data`](https://developer.mozilla.org/en-US/docs/Web/API/CompositionEvent/data) nói về dữ liệu của phiên đó, không phải một bản sao đầy đủ của cả ô nhập. Khi sửa một từ nằm giữa câu, nối `event.data` vào cuối model sẽ làm sai câu. Đọc lại `textarea.value` phù hợp hơn nếu model cần toàn bộ nội dung hiện tại.

[W3C UI Events: Composition Events](https://www.w3.org/TR/uievents/#events-compositionevents) mô tả mô hình phiên; [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event) làm rõ cả hai đường hoàn tất và hủy.

### Input trong phiên không phải lỗi

Một `input` có thể xuất hiện khi composition còn hoạt động. `InputEvent.isComposing` cho biết quan hệ của **sự kiện đó** với phiên. Một biến `composing` do ứng dụng giữ theo start/end lại là trạng thái mà chính phiên bản control đang sở hữu. Dùng cả hai để quyết định có nên chạy công việc phụ tại lượt hiện tại hay không.

Điều này không có nghĩa phải giấu mọi thay đổi. Có thể hiển thị trạng thái “đang soạn”, giữ bản sao tạm trong bộ nhớ nếu thật sự cần, hoặc để DOM tiếp tục được trình duyệt cập nhật. Việc cần trì hoãn trong bài mẫu là **tạo bản xem trước dẫn xuất**, không phải ngăn người dùng gõ.

Không coi `isComposing === false` là lời xác nhận văn bản sẽ không đổi nữa. Nó chỉ là dữ kiện cho một lượt sự kiện. Người dùng có thể sửa tiếp ngay sau đó. “Bản đã hiển thị” trong demo cũng chỉ là snapshot mà ứng dụng đã đọc, không phải bản được máy chủ lưu hay bản được người dùng duyệt.

### Số lần và cách xen kẽ cần được quan sát thực tế

Không viết điều kiện kiểu “sau đúng ba input thì lấy kết quả”, “phím dấu luôn sinh một compositionupdate” hoặc “không thấy composition nghĩa là tiếng Việt không được hỗ trợ”. Bộ gõ, phương thức nhập, hệ điều hành và trình duyệt có thể biểu lộ khác nhau; một số hệ thống nhập không công khai đầy đủ thông tin composition cho DOM.

Đặc tả cho phép hiểu ý nghĩa sự kiện, nhưng một bảng trace lấy từ một máy không đại diện mọi máy. Phép thử đúng hỏi: **câu cuối có đúng không, dấu có giữ được không, con trỏ có nhảy không và lệnh có chạy nhầm không?** Số dòng log là bằng chứng phụ.

## 3. Chọn ranh giới xử lý: quan sát, dẫn xuất và thay nội dung

### Đừng dùng beforeinput như cổng chặn tuyệt đối

`beforeinput` hữu ích để quan sát ý định sửa hoặc xây dựng trình biên tập chuyên dụng. Tuy nhiên, không phải mọi thay đổi đều có sự kiện này, và sự kiện có thể không hủy được. Trường hợp nhập liệu qua IME nằm trong vùng cần kiểm tra đặc biệt; chi tiết phụ thuộc môi trường.

Bài mẫu chỉ ghi metadata của `beforeinput` khi người học bật nhật ký. Nó **không gọi `preventDefault()`** tại đây và không cần `beforeinput` xuất hiện để bản xem trước hoạt động. Cấu trúc đó vẫn xử lý đường dán hoặc nhập mà không có bản ghi trước sửa. Tham khảo [MDN: beforeinput](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event) và bảng `inputType` của [Input Events Level 2](https://www.w3.org/TR/input-events-2/). Tài liệu Level 2 là đặc tả đang phát triển, không phải bằng chứng mọi hệ thống đã có cùng hành vi.

### Không ghi ngược trong lúc người dùng đang sửa

Các thao tác sau thường làm hỏng trải nghiệm dù thuật toán xử lý chuỗi trông đơn giản:

- Viết hoa, bỏ dấu hoặc cắt chuỗi rồi gán lại `value` sau mọi `input`.
- Xóa nội dung khi `keydown.key` không khớp một biểu thức ASCII.
- Dựng lại toàn bộ node chứa ô nhập theo mỗi ký tự, làm mất node đang giữ focus.
- Đặt lại selection bằng chỉ số lấy từ chuỗi đã thay đổi độ dài.
- Ép `blur()` để “chốt bộ gõ”, rồi focus lại nhằm tiếp tục xử lý.

Với một form thông thường, cách ít xâm lấn là giữ nguyên giá trị thô trong control, kiểm tra ở ranh giới thích hợp và hiển thị phản hồi ngoài control. Nếu thật sự cần một nút chuyển đổi, đó phải là hành động riêng có thể hiểu được, chỉ áp dụng khi không còn phiên soạn đang được biết tới, và phải có chính sách selection/undo rõ ràng.

HTML định nghĩa API selection của text control theo vị trí trong chuỗi, không theo “chữ tiếng Việt nhìn bằng mắt”. Chuyển đổi Unicode hoặc xóa khoảng trắng có thể đổi các vị trí ấy. [HTML Standard: APIs for text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection) là nguồn cần đọc khi phải bảo toàn vùng chọn, thay vì cộng trừ chỉ số theo số phím.

## 4. Một bộ điều phối nhỏ cho công việc dẫn xuất

Ta cần giải quyết hai vấn đề khác nhau:

1. Khi đang có composition được biết tới, không dùng chuỗi tạm để thay bản xem trước.
2. Khi đã có yêu cầu mới hoặc view đã kết thúc, callback hẹn từ lượt cũ không còn quyền ghi giao diện.

Một debounce chỉ giải quyết gom công việc theo thời gian; nó không tự chứng minh phiên soạn đã xong. Một cờ composition chỉ giải quyết pha nhập liệu; nó không tự hủy timer đã được đặt trước đó.

Mô hình của ví dụ:

| Tín hiệu | Thay đổi điều phối | Kết quả mong muốn |
| --- | --- | --- |
| Bắt đầu composition | Đặt cờ, thu hồi timer đang chờ | Bộ gõ tiếp tục sửa; preview giữ bản cũ |
| Input đang composition | Thu hồi timer, không chạy dẫn xuất | Không xuất bản chuỗi tạm |
| Kết thúc composition | Bỏ cờ, xếp một lần đọc hiện tại | Có đường đối chiếu dù không trông chờ thêm input cuối |
| Input ngoài composition | Debounce một lần đọc hiện tại | Dán, xóa, sửa đều đi qua cùng đường |
| Nạp câu mẫu bằng nút | Gán có chủ đích rồi tự gọi bộ điều phối | Không giả định gán value sẽ tự phát input |
| Gỡ demo | Đặt disposed, thu hồi timer, gỡ listener | Callback cũ không đổi preview |

Lần đọc sau `compositionend` dùng timer để tách công việc dẫn xuất khỏi handler, **không phải dùng 0 ms như một phép đo IME đã ổn định vĩnh viễn**. Callback đọc giá trị lúc nó chạy; nếu có input hợp lệ đến sau, input đó lại lên lịch đọc mới. So sánh snapshot thô ngăn một cặp tín hiệu cho cùng giá trị tạo hai lần thay preview.

Ta cố ý không tự gửi yêu cầu nghiệp vụ tại `compositionend`. Việc một phiên soạn kết thúc không nói rằng người dùng muốn gửi form, tìm kiếm hay lưu dữ liệu ngay.


Sơ đồ dưới là **chính sách của demo**, không phải thứ tự sự kiện bắt buộc cho mọi bộ gõ. Các đường cùng đi qua việc thu hồi quyền cũ, còn việc đọc thực hiện ở thời điểm callback chạy.

```mermaid
flowchart TD
    A["compositionstart trên ô mẫu"] --> B["Đặt composing và thu hồi lịch cũ"]
    B --> C["Control tiếp tục được biên tập; giữ preview"]
    D["input trên ô mẫu"] --> E{"Đang biết phiên hoặc event đang composing?"}
    E -->|Có| F["Thu hồi lịch cũ; không thay preview"]
    E -->|Không| G["Lên lịch đọc sau khoảng ngừng nhập"]
    H["compositionend"] --> I["Bỏ composing và lên lịch đọc hiện tại"]
    G --> J["Thu hồi timer cũ, giữ generation của lịch mới"]
    I --> J
    J --> K["Đến callback: đọc quyền cập nhật"]
    K --> L{"Còn sống, không soạn và đúng generation?"}
    L -->|Không| X["Bỏ công việc; không ghi preview"]
    L -->|Có| M{"Giá trị thô khác snapshot đang hiển thị?"}
    M -->|Không| N["Không tăng số lần thay preview"]
    M -->|Có| O["Đọc value, cập nhật textContent và snapshot"]
    P["Chủ sở hữu gỡ demo"] --> Q["Đặt disposed, thu hồi lịch và abort listener"]
    Q --> X
```

## 5. Ví dụ hoàn chỉnh: phòng thử câu mẫu tiếng Việt

### Phạm vi, dữ kiện và cách chạy

Tạo file `vietnamese-input-lab.html`, chép toàn bộ mã dưới đây và mở bằng trình duyệt hiện đại có JavaScript và `AbortController`. Không cần thư viện hoặc dịch vụ ngoài. Trang không cài bộ gõ; hãy dùng bộ gõ vốn có trên hệ thống. Chỉ dùng câu học tập, không nhập mật khẩu hay dữ liệu riêng tư vào phòng thử.

Các điều khiển có chủ đích:

- `textarea` là nơi duy nhất nhận sự kiện biên tập.
- Tự xem trước sau một khoảng ngừng nhập là công việc dẫn xuất cục bộ, không phải lệnh lưu.
- Nút cập nhật cho phép đọc lại ngay khi không có phiên soạn đang được biết tới.
- Nút nạp mẫu thay `value` đúng một lần theo yêu cầu riêng, không được bấm để thay thế nội dung giữa phiên đang được biết tới.
- Nhật ký mặc định tắt; bật lên chỉ ghi tên tín hiệu, cờ và loại sửa thuộc danh sách cố định. Không ghi `data`, chuỗi `value` hoặc lịch sử phím.
- Enter trong textarea vẫn là một phần của biên tập nhiều dòng. Không có handler gửi tự động khi nhấn Enter.


### Hợp đồng đầu vào và đầu ra để nghiệm thu

Mỗi hàng là ca độc lập trên bản demo mới, trừ khi nói rõ chuỗi bước trong cùng ca. Các độ trễ 180 ms và 0 ms là tham số lập lịch của mẫu, không bảo đảm thời gian thực của hệ thống nhập liệu.

| Đầu vào / thao tác | Đầu ra cần thấy |
| --- | --- |
| Vừa mở trang, ô mẫu rỗng | Preview rỗng; lần đọc khởi tạo được tính là 1; độ dài là 0 đơn vị UTF-16 |
| Bấm Nạp câu mẫu ngoài phiên | Control chứa “Tiếng Việt”; sau lần đọc hợp lệ, preview cùng câu và so sánh NFC báo có |
| Từ rỗng, nhập xong hoặc dán “Tiếng Việt” | Preview bằng value hiện tại và NFC khớp câu mẫu; chuỗi mẫu dựng sẵn dài 10 đơn vị UTF-16, còn đầu vào tương đương dạng phân rã có thể dài khác |
| Preview đã là “A”, có lịch chờ cho “AB”, rồi bắt đầu composition | Lịch trước bị thu hồi; preview giữ “A” trong lúc phiên được biết tới còn hoạt động |
| Phiên kết thúc ở “ABê”, rồi input ngoài phiên cũng đọc “ABê” | Sau các callback hợp lệ, preview là “ABê”; cùng snapshot liên tiếp không tăng đếm hai lần |
| Gỡ demo trước khi lịch đang chờ được phép ghi | Preview không đổi bởi lịch cũ; ô readonly, trace rỗng và nút demo vô hiệu hóa |

Nội dung preview không phải lịch sử phiên bản, “số lần thay” không phải số lượt gõ, và nhãn NFC không xác nhận đã lưu. Khi kiểm thử caret, undo hoặc hủy bộ gõ, phải quan sát control thật; fixture chỉ kiểm chứng bộ điều phối.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử nhập tiếng Việt</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #172033;
    }
    label { display: block; margin-top: 1rem; }
    textarea {
      display: block;
      width: 100%;
      box-sizing: border-box;
      min-height: 8rem;
      font: inherit;
      padding: .6rem;
    }
    button { font: inherit; margin: .35rem .35rem .35rem 0; }
    :focus-visible { outline: 3px solid #2457b2; outline-offset: 3px; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #8792a6;
      padding: .75rem;
      min-height: 3rem;
    }
    #preview { background: #f2f6fc; }
    .muted { color: #44516b; }
  </style>
</head>
<body>
  <main>
    <h1>Nhập câu mẫu tiếng Việt</h1>
    <p id="instructions">
      Chỉ dùng văn bản thử, chẳng hạn “Tiếng Việt”. Bản mẫu không gửi
      hoặc lưu nội dung. Thử gõ bằng bộ gõ, rồi dán cùng một câu để so sánh.
    </p>
    <section id="lab" aria-labelledby="lab-title">
      <h2 id="lab-title">Ô biên tập cục bộ</h2>
      <label for="editor">Văn bản thử nghiệm</label>
      <textarea id="editor" lang="vi" rows="4"
        aria-describedby="instructions editor-help"></textarea>
      <p id="editor-help" class="muted">
        Enter xuống dòng như bình thường. Dùng nút để cập nhật thủ công.
        Không dùng số sự kiện làm số ký tự.
      </p>
      <p>Trạng thái quan sát: <span id="phase">Chưa có phiên soạn</span>.</p>
      <button id="refresh" type="button">Cập nhật bản xem trước</button>
      <button id="sample" type="button">Nạp câu mẫu</button>
      <button id="dispose" type="button">Gỡ hành vi demo</button>
      <p id="action-status" role="status">Đang hoạt động trong trang này.</p>
      <h2>Bản xem trước gần nhất</h2>
      <pre id="preview" aria-label="Nội dung xem trước"></pre>
      <p id="summary"></p>
      <label>
        <input id="trace-enabled" type="checkbox">
        Bật nhật ký metadata của ô mẫu, không ghi nội dung
      </label>
      <pre id="trace" aria-label="Nhật ký sự kiện có giới hạn"></pre>
    </section>
  </main>
  <script>
  (() => {
    "use strict";

    const root = document.querySelector("#lab");
    const editor = root.querySelector("#editor");
    const phase = root.querySelector("#phase");
    const refreshButton = root.querySelector("#refresh");
    const sampleButton = root.querySelector("#sample");
    const disposeButton = root.querySelector("#dispose");
    const actionStatus = root.querySelector("#action-status");
    const preview = root.querySelector("#preview");
    const summary = root.querySelector("#summary");
    const traceEnabled = root.querySelector("#trace-enabled");
    const trace = root.querySelector("#trace");
    const controller = new AbortController();
    const signal = controller.signal;
    const sampleText = "Tiếng Việt";
    const inputTypes = new Set([
      "insertText", "insertCompositionText", "insertFromPaste",
      "insertReplacementText", "insertLineBreak",
      "deleteContentBackward", "deleteContentForward",
      "historyUndo", "historyRedo"
    ]);

    let disposed = false;
    let composing = false;
    let timer = null;
    let generation = 0;
    let lastRaw = null;
    let renderCount = 0;
    const lines = [];

    function listen(target, type, handler) {
      target.addEventListener(type, handler, { signal });
    }

    function record(event) {
      if (disposed || !traceEnabled.checked) return;
      const type = typeof event.inputType === "string"
        ? (inputTypes.has(event.inputType) ? event.inputType : "khác")
        : "—";
      const eventComposing = typeof event.isComposing === "boolean"
        ? String(event.isComposing)
        : "—";
      lines.push(
        `${event.type}; cờ phiên=${composing}; ` +
        `isComposing=${eventComposing}; inputType=${type}; ` +
        `cancelable=${event.cancelable}`
      );
      if (lines.length > 16) lines.shift();
      trace.textContent = lines.join("\n");
    }

    function cancelPending() {
      generation += 1;
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
    }

    function renderCurrent() {
      if (disposed || composing) return false;
      phase.textContent = "Không có phiên soạn đang được biết tới";
      const raw = editor.value;
      if (raw === lastRaw) return false;
      lastRaw = raw;
      renderCount += 1;
      preview.textContent = raw;
      const matchesSample = raw.normalize("NFC") === sampleText;
      summary.textContent =
        `Số lần thay bản xem trước: ${renderCount}. ` +
        `Độ dài thô: ${raw.length} đơn vị UTF-16. ` +
        `Bằng câu mẫu sau NFC: ${matchesSample ? "có" : "không"}.`;
      return true;
    }

    function schedule(delay) {
      cancelPending();
      const mine = generation;
      timer = setTimeout(() => {
        timer = null;
        if (disposed || composing || mine !== generation) return;
        renderCurrent();
      }, delay);
    }

    function onCompositionStart(event) {
      if (disposed) return;
      composing = true;
      cancelPending();
      phase.textContent = "Đang soạn, giữ bản xem trước trước đó";
      record(event);
    }

    function onCompositionUpdate(event) {
      record(event);
    }

    function onCompositionEnd(event) {
      if (disposed) return;
      composing = false;
      phase.textContent = "Phiên đã kết thúc, đang đối chiếu giá trị";
      record(event);
      schedule(0);
    }

    function onInput(event) {
      if (disposed) return;
      record(event);
      if (composing || event.isComposing === true) {
        cancelPending();
        phase.textContent = "Đang soạn, chưa thay bản xem trước";
        return;
      }
      phase.textContent = "Nhận thay đổi ngoài phiên, chờ xem trước";
      schedule(180);
    }

    function onBeforeInput(event) {
      record(event);
    }

    function onRefresh() {
      if (disposed) return;
      cancelPending();
      if (composing) {
        actionStatus.textContent =
          "Phiên soạn chưa kết thúc. Hoàn tất hoặc hủy phiên rồi bấm lại.";
        return;
      }
      const changed = renderCurrent();
      actionStatus.textContent = changed
        ? "Đã cập nhật bản xem trước trong trang, chưa lưu ở nơi nào."
        : "Bản xem trước đã khớp giá trị hiện tại.";
    }

    function onSample() {
      if (disposed) return;
      if (composing) {
        actionStatus.textContent =
          "Không thay ô nhập trong phiên soạn. Kết thúc phiên rồi thử lại.";
        return;
      }
      editor.value = sampleText;
      // Gán value bằng script không tự phát input: tự gọi đường đối chiếu.
      schedule(0);
      phase.textContent = "Đã nạp mẫu theo yêu cầu riêng";
      actionStatus.textContent = "Chỉ nạp câu mẫu vào control này.";
      editor.focus();
    }

    function onTraceChange() {
      lines.length = 0;
      trace.textContent = "";
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      cancelPending();
      controller.abort();
      lines.length = 0;
      trace.textContent = "";
      editor.readOnly = true;
      refreshButton.disabled = true;
      sampleButton.disabled = true;
      disposeButton.disabled = true;
      traceEnabled.disabled = true;
      phase.textContent = "Demo đã gỡ, không còn theo dõi phiên";
      actionStatus.textContent =
        "Đã gỡ listener và lịch chờ. Nội dung hiện có vẫn để bạn đọc hoặc sao chép.";
    }

    listen(editor, "compositionstart", onCompositionStart);
    listen(editor, "compositionupdate", onCompositionUpdate);
    listen(editor, "compositionend", onCompositionEnd);
    listen(editor, "beforeinput", onBeforeInput);
    listen(editor, "input", onInput);
    listen(refreshButton, "click", onRefresh);
    listen(sampleButton, "click", onSample);
    listen(disposeButton, "click", dispose);
    listen(traceEnabled, "change", onTraceChange);
    renderCurrent();
  })();
  </script>
</body>
</html>
```

### Đọc thiết kế thay vì chỉ chép handler

**Control là nơi giữ giá trị đang được biên tập.** Trong các handler nhập liệu, không có lệnh gán lại `editor.value`, không thay node, không đặt selection. `renderCurrent()` chỉ đọc và ghi các vùng ngoài ô nhập. Nút nạp mẫu là ngoại lệ có chủ đích của người dùng; nó không chạy từ từng sự kiện nhập.

**Preview là đầu ra dẫn xuất, không phải quyền sở hữu văn bản gốc.** DOM có thể thể hiện chuỗi đang được bộ gõ sửa trong khi preview giữ snapshot trước đó. Đó không phải mất đồng bộ ngoài ý muốn; đó chính là chính sách của phòng thử. `lastRaw` so sánh chuỗi thô, nên quay về một giá trị từng có trước đây vẫn là một lần đổi nếu nó khác bản đang hiển thị.

**Công việc cũ bị thu hồi tại start, input đang soạn và dispose.** `cancelPending()` vừa xóa timer vừa đổi generation. Kiểm tra trong callback là hàng rào quyền ghi, không phải cách phát hiện IME. Khi tích hợp một tác vụ bất đồng bộ thật, cần kiểm tra quyền lần nữa sau `await`, chứ không chỉ trước khi gọi nó.

**Không đếm ký tự bằng số sự kiện.** `raw.length` được ghi đúng nhãn đơn vị UTF-16. So sánh NFC chỉ là thông tin dẫn xuất, không sửa chữ đang gõ. Preview và trace dùng `textContent` vì cả hai là văn bản.

**Không chiếm phím Enter.** Người dùng có thể chấp nhận phương án của bộ gõ hoặc xuống dòng mà không kích hoạt một nghiệp vụ do ứng dụng tự gán. Nút native cung cấp đường cập nhật rõ ràng bằng chuột, cảm ứng hoặc bàn phím. Bản xem trước không đặt `aria-live` để tránh đọc lại toàn câu mỗi lần debounce.

### Hai biên cần thử có chủ đích

Biên thứ nhất là timer đã được đặt từ lần nhập trước, sau đó một phiên composition bắt đầu trước khi timer chạy. Preview phải giữ nguyên; chỉ thêm debounce mà không hủy tại start sẽ bỏ sót ca này.

Biên thứ hai là kết thúc phiên và một input ngoài phiên cùng mô tả giá trị hiện tại. Chúng có thể dẫn tới nhiều lần đề nghị đọc, nhưng chỉ một lần đổi preview cho cùng snapshot liên tiếp. Không dùng bộ đếm số callback để xác nhận “đã lưu một lần”; phòng thử không thực hiện lưu.

Nếu một môi trường không cung cấp tín hiệu composition cho thao tác đang dùng, preview có thể cập nhật theo các input thông thường. Mã vẫn không ghi đè control, nên không phá cơ chế gõ. **Không có tín hiệu không đồng nghĩa ứng dụng có thể tự đoán phần nào của chuỗi là tạm.** Với tác vụ có hệ quả, giữ nút xác nhận riêng và kiểm tra trên môi trường thật.

## 6. Enter, phím tắt và ranh giới dễ gửi nhầm

Một ứng dụng tìm kiếm có thể muốn dùng Enter. Sai lầm là chỉ kiểm tra `event.key === "Enter"`, sau đó xóa ô nhập hoặc chuyển trang. Cùng một thao tác còn có thể phục vụ việc chấp nhận ứng viên của bộ gõ.

Nếu sản phẩm thật sự cần handler phím, hãy tách một hàm chọn lệnh và kiểm tra nó trước mọi hiệu ứng. Ví dụ dưới đây **chỉ là bộ chọn thuần**, không tự gắn listener, không đọc văn bản từ trang và không phát lệnh gửi:

```js
function chooseEnterAction(event, state) {
  if (state.disposed || !state.ownsFocus) return null;
  if (state.composing || event.isComposing === true) return null;
  // Nhánh tương thích IME được MDN mô tả; keyCode đã deprecated.
  if (event.keyCode === 229) return null;
  if (event.defaultPrevented || event.repeat) return null;
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) {
    return null;
  }
  return event.key === "Enter" ? "request-search" : null;
}
```

Giá trị trả về chỉ cho biết một lệnh **ứng viên** theo chính sách của fixture. Nó chưa chứng minh cần hủy mặc định, form hợp lệ hay bộ gõ của mọi máy được nhận diện đầy đủ. Với `textarea` của demo, chính sách vẫn là không gắn handler này: Enter giữ việc biên tập.

MDN nêu một số biên mà `compositionstart` tới sau keydown mở phiên, hoặc compositionend tới trước keydown đóng phiên; cờ `isComposing` có thể không đủ tại các biên ấy. Nhánh 229 là kiểm tra tương thích hẹp được giải thích trong [MDN: keydown với IME](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#keydown_events_with_ime), không phải lời mời dùng keyCode cho toàn bộ ánh xạ phím mới.

Không dùng một timeout cố định như 50 ms để chứng minh “Enter này không còn liên quan bộ gõ”. Khoảng thời gian không thay thế ý định. Giải pháp sản phẩm ít bất ngờ hơn thường là nút gửi rõ ràng, giữ nội dung khi chưa xác nhận và không tự xóa ô ngay khi nhận phím. Với form thực tế, phải xét thêm đường submit, không chỉ đường keydown; guard phím không tự chặn mọi cách form có thể được gửi.

## 7. Unicode: giữ dấu, so sánh đúng và nói rõ đơn vị

Composition xử lý quá trình nhập; Unicode normalization xử lý biểu diễn chuỗi sau đó. Hai vấn đề có liên quan nhưng không thay thế nhau.

Một chữ nhìn như `ê` có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ `e` cộng dấu kết hợp. So sánh raw có thể khác dù nhìn giống nhau. Theo [Unicode UAX #15](https://unicode.org/reports/tr15/), chuẩn hóa chuẩn tắc giải quyết biểu diễn tương đương. NFC là một lựa chọn để tạo khóa so sánh cho những trường mà hợp đồng cho phép; nó không phải thao tác “bỏ dấu”.

```js
const precomposed = "\u00EA";
const combining = "e\u0302";

console.log(precomposed === combining); // false
console.log(precomposed.normalize("NFC") === combining.normalize("NFC")); // true
console.log(precomposed.length, combining.length); // 1 2
```

Ví dụ này không yêu cầu gán chuỗi đã normalize trở lại control. Nếu mục đích là so sánh với câu mẫu, tạo bản dẫn xuất đủ dùng và giữ giá trị thô cho người đang sửa. Không tự chọn NFKC hoặc xóa mọi dấu kết hợp cho mọi field; các biến đổi đó có ý nghĩa khác và có thể làm mất phân biệt mà người dùng muốn giữ. Xem [MDN: String.normalize](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/normalize) và hợp đồng phương thức trong [ECMAScript](https://tc39.es/ecma262/multipage/text-processing.html#sec-string.prototype.normalize).

Nếu giao diện cần “số cụm ký tự nhìn thấy” cho mục đích biên tập, có thể cân nhắc `Intl.Segmenter` với granularity `grapheme`, kiểm tra hỗ trợ và nêu chính sách đếm. Nó khác `String.length` và cũng không phải một quy tắc chung cho cách giới hạn mọi hệ thống. Bài mẫu cố ý hiển thị đơn vị UTF-16 để không che giấu giả định. [MDN: Intl.Segmenter](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/Segmenter) mô tả API phân đoạn phù hợp hơn cho nhu cầu này.

Không cắt chuỗi tại mọi input chỉ để đạt một con số hiển thị. Hãy xác định giới hạn thuộc đơn vị nào, phản hồi ra sao, và khi nào được áp dụng. Lỗi “gõ dấu thì mất chữ cuối” thường cần xem lại chính sách cắt/ghi ngược trước khi quy cho bộ gõ.

## 8. Kiểm thử với bộ gõ thật, dán và các biên vòng đời

### Phép đối chiếu gõ và dán

Dùng một lần tải mới cho mỗi ca. Ghi phiên bản trình duyệt, hệ điều hành, tên/chế độ bộ gõ và cách kích hoạt. Không cần ghi lại văn bản thật của người dùng; câu mẫu dưới đây đã đủ.

| Ca độc lập | Thao tác | Đầu ra cần quan sát |
| --- | --- | --- |
| Gõ câu mẫu | Nhập “Tiếng Việt” bằng bộ gõ bạn dùng, hoàn tất phiên nếu có | Nội dung ô đúng dấu; sau đường đối chiếu, preview khớp |
| Dán cùng câu | Dán đúng câu mẫu bằng thao tác thông thường | Preview nhận đủ câu dù không có số phím tương ứng |
| Sửa ở giữa | Nhập “Tiếng Việt”, đặt caret giữa câu và sửa dấu/chữ | Vị trí sửa không bị ứng dụng đẩy về cuối; preview phản ánh cả câu |
| Thay vùng chọn | Chọn từ “Việt” rồi gõ từ khác bằng bộ gõ | Không nối dữ liệu phiên vào cuối; phần được chọn được thay theo biên tập native |
| Hủy phiên | Trên hệ thống có thao tác hủy, hủy một composition đang có | Không tự gửi lệnh, không tự xóa cả ô; đối chiếu giá trị thật còn lại |
| Xuống dòng | Trong textarea, hoàn tất thao tác của bộ gõ rồi nhập một dòng mới | Không phát lệnh gửi bởi mã; xuống dòng do control xử lý |
| Gỡ khi chờ | Nhập một thay đổi rồi gỡ trước khi debounce chạy | Preview không bị callback cũ thay sau gỡ |
| Nạp bằng script có chủ đích | Bấm Nạp câu mẫu khi không soạn | Giá trị và preview được đối chiếu mà không cần giả định input tự phát |

Nếu bộ gõ không biểu lộ composition theo cách mong đợi, ghi đó là **quan sát của môi trường**. Không tự phát một CompositionEvent rồi kết luận đã tái hiện bộ gõ. Constructor và dispatch chỉ gọi listener trong một tình huống do bạn dựng; chúng không tạo cửa sổ ứng viên, không cập nhật nền tảng nhập liệu và không bảo đảm cùng thứ tự native.

Trong ca hủy, không có một “chuỗi rỗng đúng cho mọi control”. Giá trị cuối còn phụ thuộc vùng được sửa và cách nền tảng hoàn tác; tiêu chí là ứng dụng không tự suy một lệnh nghiệp vụ từ việc kết thúc, và đọc lại giá trị của control.

### Đừng trộn các loại bằng chứng

| Tầng kiểm tra | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Kiểm tra hàm chọn lệnh bằng object fixture | Guard trả đúng lệnh/null với dữ kiện cho trước | Bộ gõ thật sẽ tạo đúng object đó |
| Timer giả, control giả | Debounce, equality guard và cleanup của mã điều phối | Focus/caret/undo native hoặc thời điểm callback hệ thống |
| Trình duyệt với gõ thật | Kết quả trên cấu hình đã thử | Mọi bộ gõ và mọi cấu hình đều giống nhau |
| Dán cùng câu | Đường nhận giá trị không phụ thuộc đếm key | Toàn bộ đường composition đã được thử |

Bài học cung cấp mã và tiêu chí để tự chạy; bảng không phải báo cáo rằng mọi thiết bị đã được thử. Với một sản phẩm đang có lỗi thật, giữ fixture nhỏ, thử một thay đổi mỗi lần và ghi rõ lỗi xảy ra trước hay sau khi mã ứng dụng can thiệp vào `value`.

## 9. Tích hợp với model, thư viện và công việc bất đồng bộ

### Model có giá trị tạm và model đã áp dụng không nhất thiết là một

Một thư viện giao diện có thể muốn đồng bộ draft trong bộ nhớ ở mỗi input, nhưng chỉ lọc danh sách sau composition. Đó là thiết kế hợp lệ nếu nó không liên tục ghi ngược một phiên bản cũ vào control. Hãy đặt tên rõ `draft`, `appliedQuery`, `previewSnapshot`; một biến `value` dùng cho mọi ý nghĩa dễ che mất lỗi.

Khi viết adapter cho thư viện, kiểm tra cơ chế sự kiện của chính thư viện và lifecycle node. Handler đúng trên DOM thường không tự bảo đảm thành phần không remount mỗi phím hoặc effect không dùng draft cũ. Mã mẫu này không giả định framework cụ thể và không tuyên bố thay thế tài liệu của thư viện.

### Kết quả đến muộn cần quyền sở hữu riêng

Giả sử thay preview đồng bộ bằng một phép tính bất đồng bộ cục bộ. Khi input mới tới, composition bắt đầu hoặc view kết thúc, kết quả cũ phải bị bỏ. Mẫu thiết kế không chỉ so sánh chuỗi truy vấn: một phiên cũ có thể có cùng chuỗi với phiên mới.

```js
async function computeForCurrentDraft(context) {
  const mine = context.version;
  const snapshot = context.readValue();
  const result = await context.computeLocally(snapshot);
  if (!context.isAlive()) return false;
  if (context.isComposing()) return false;
  if (mine !== context.version) return false;
  if (snapshot !== context.readValue()) return false;
  context.publish(result);
  return true;
}
```

Đây là hợp đồng bổ sung, không phải đoạn có thể dán nguyên vào HTML mà không cung cấp `context`. Chủ sở hữu phải tăng version khi đầu vào hoặc quyền hoạt động đổi, giữ `isAlive` đúng và xử lý nhánh reject từ `computeLocally`. `publish` trong ngữ cảnh bài chỉ ghi kết quả cục bộ. Snapshot trong closure chỉ tồn tại để hoàn tất phép tính, không phải lịch sử gõ để lưu lâu dài.

Nếu sau này ứng dụng có lưu hoặc gọi API, đó là trách nhiệm khác: cần giới hạn dữ liệu, trạng thái thành công/thất bại, cơ chế hủy phù hợp và quyền nhận kết quả. Không biến `compositionend` thành “đã lưu”, cũng không gửi chuỗi tạm ra ngoài chỉ vì một debounce hết hạn.

### Cleanup đúng phạm vi

Khi view bị tháo, cần thu hồi timer và gỡ listener của view, không chỉ xóa node. Nếu giữ instance để mở lại, tạo chủ sở hữu mới và đọc trạng thái ban đầu từ control hiện tại; không tái dùng một controller đã abort. Không cần nghe mọi keydown trên document để sửa một ô nhập đang gặp vấn đề.

Trong demo, gỡ là kết thúc luôn instance, nên ô trở thành readonly và trace bị xóa. Với bộ biên tập thật, việc tháo view khi IME còn hoạt động còn liên quan chính sách giữ bản nháp và điều hướng. Đừng sao chép thao tác readonly như một phương pháp “kết thúc composition” thông thường; nó chỉ là trạng thái kết thúc của phòng thử sau yêu cầu gỡ rõ ràng.


## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dấu vừa chọn biến mất sau một input | Gán lại value sau normalize, uppercase, trim hoặc cắt chuỗi ngay giữa biên tập; mã ứng dụng tranh quyền với bộ gõ | Giữ raw trong control, chuyển đổi trên bản dẫn xuất; nếu có lệnh chuyển đổi riêng thì chỉ chạy ở ranh giới đã định |
| Caret luôn nhảy về cuối | Tạo node mới hoặc ghi lại cả value bằng snapshot cũ; chỉ số selection không còn ứng với chuỗi | Giữ identity control, bỏ gán lặp; khi bắt buộc sửa, xét selection theo đơn vị và hợp đồng của text control, không focus lại mỗi input |
| Preview nhận chuỗi tạm dù đã debounce | Timer của input trước vẫn còn quyền ghi khi compositionstart tới | Thu hồi lịch ngay tại start và input đang soạn; kiểm tra composing và generation ở callback |
| End xảy ra nhưng preview không cập nhật | Chỉ trông đợi một input cuối với thứ tự lấy từ máy khác | Sau end, xếp đường đọc value hiện tại; input hợp lệ sau đó vẫn được xếp lại và snapshot trùng không đổi đầu ra |
| Dán hoặc Nạp câu mẫu không cập nhật | Model chỉ chạy từ keydown/keyup hoặc trông chờ gán value tự phát input | Nhận thay đổi người dùng qua input; sau gán do chính ứng dụng sở hữu, gọi bộ điều phối trực tiếp |
| Enter gửi sớm hoặc xóa nội dung | Handler phím hoặc submit coi chốt ứng viên là xác nhận nghiệp vụ | Giữ Enter native cho textarea của mẫu; dùng nút rõ ràng, xét riêng hợp đồng submit và guard IME nếu sản phẩm cần lệnh phím |
| Hai chuỗi trông giống bị coi khác hoặc đếm “ký tự” sai | Nhầm raw equality với tương đương chuẩn tắc; String.length đo UTF-16, không đo grapheme | Chọn NFC cho phép so sánh phù hợp, không sửa ngược raw; gắn nhãn đơn vị và chỉ dùng phân đoạn grapheme khi yêu cầu cần |
| Gỡ view nhưng kết quả cũ còn hiện | Chỉ abort listener; timer hoặc phép tính đã bắt đầu vẫn tiếp tục | Đặt disposed, thu hồi timer và quyền phiên; sau await xét lại alive/composing/version/snapshot, chủ sở hữu xử lý reject |

Không thêm “bỏ qua input tiếp theo” chỉ vì thấy hai sự kiện trong một lần thử. Input tiếp theo có thể là thao tác dán hoặc sửa thật mới của người dùng. Equality guard cho đầu ra idempotent và quyền phiên rõ ràng đáng tin hơn việc tiêu thụ mù một sự kiện tương lai.

## Bài thực hành

### Bài 1. Đối chiếu kết quả thay vì đếm phím

Dùng hai lần tải mới. Ca A gõ “Tiếng Việt” bằng bộ gõ đang có; ca B dán cùng câu đã chuẩn bị. Bật nhật ký metadata nếu muốn. Ghi lại giá trị cuối, so sánh NFC với câu mẫu, vị trí caret khi sửa ở giữa và điều kiện preview cập nhật. Không đặt yêu cầu hai trace phải có cùng chiều dài. Nếu không chạy bộ gõ thật, ghi rõ ca A chưa được kiểm thử, không thay bằng constructor rồi đánh dấu đạt.

Đầu ra cần nộp là một bảng quan sát ngắn kèm cấu hình môi trường, không phải bản ghi phím hay văn bản riêng tư.

### Bài 2. Chứng minh timer cũ không có quyền ghi

Trong một fixture mới, cho control ban đầu là `"A"` và preview là `"A"`. Đầu vào `"AB"` ngoài phiên đặt debounce nhưng chưa chạy. Sau đó phát tín hiệu start của phiên thử, đổi control giả thành `"ABê"` và đưa một input với isComposing true vào handler. Chạy các timer còn lại theo fixture.

Yêu cầu: preview vẫn là `"A"` trong giai đoạn soạn; sau end và một lần đọc hợp lệ, preview mới bằng giá trị control hiện tại. Giải thích vai trò khác nhau của clearTimeout, generation và composing. Phép thử này chỉ xác nhận mã điều phối với đầu vào giả định, không kiểm chứng IME hệ thống.

### Bài 3. Không xuất bản trùng cùng snapshot

Bắt đầu bằng instance mới. Cho `compositionend` xếp đọc `"Tiếng Việt"`, rồi cho một input ngoài phiên với đúng giá trị ấy. Thử cả trường hợp input tới trước timer đầu và trường hợp timer đầu đã chạy. Đầu ra mong muốn là một lần thay preview cho cùng snapshot liên tiếp; không được bỏ một lần sửa mới thành `"Tiếng Việt mới"` sau đó.

Chỉ ra vì sao một biến “bỏ input kế tiếp” không thể hiện đúng yêu cầu này. Không so số lần callback với số lần người dùng xác nhận.

### Bài 4. Chuỗi chuẩn tắc và phiên đã kết thúc

Dùng fixture mới cho hai chuỗi `"\u00EA"` và `"e\u0302"`. Viết phép so sánh raw, phép so sánh NFC và số đơn vị UTF-16 của từng chuỗi. Giữ nguyên raw trong control, không normalize ngược khi nhập.

Sau đó cho một phép tính cục bộ đang chờ từ version 1; đổi sang version 2 rồi hoàn tất kết quả version 1. Kết quả cũ không được publish, kể cả khi giá trị hiện tại tình cờ bằng lại chuỗi cũ. Nêu trạng thái nào phải được kiểm tra sau await và nhánh reject thuộc trách nhiệm ai.


<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án bài 1. Đối chiếu kết quả thay vì đếm phím

Bảng nộp cần phân biệt **tiêu chí cần đạt** với **kết quả đã quan sát**. Một mẫu ghi chép hợp lệ:

| Ca | Môi trường và phương thức | Điều cần kiểm chứng | Kết quả thực đo |
| --- | --- | --- | --- |
| A | Ghi phiên bản trình duyệt/OS và tên/chế độ bộ gõ thực dùng | Câu cuối “Tiếng Việt”, NFC khớp; sửa giữa câu không bị mã ứng dụng đẩy caret | Điền sau khi thử, hoặc ghi chưa kiểm thử |
| B | Cùng trình duyệt, lần tải mới, dán câu mẫu | Preview nhận đủ câu qua giá trị control mà không cần chuỗi key tương ứng | Điền sau khi thử, hoặc ghi chưa kiểm thử |

Nếu hai control đều chứa đúng cùng câu mẫu thì so sánh NFC cho kết quả bằng; độ dài mẫu dựng sẵn là 10 đơn vị UTF-16. Chuỗi tương đương dạng phân rã có thể dài khác mà vẫn so sánh NFC bằng. Không suy ra số input/compositionupdate, caret native hay thành công của ca A từ phép tính chuỗi. Bài không có một trace tiêu chuẩn để chép vào cột “thực đo”.

### Đáp án bài 2. Chứng minh timer cũ không có quyền ghi

| Bước fixture | Quyền và kết quả |
| --- | --- |
| Khởi tạo control/preview “A” | Snapshot đang hiển thị là “A” |
| Input “AB” ngoài phiên | Có lịch dẫn xuất, chưa thay preview |
| compositionstart trước lịch ấy | composing thành true; clearTimeout thu hồi timer, generation đổi |
| Control giả thành “ABê”, input có isComposing true | Thu hồi lịch tiếp; preview vẫn “A” |
| Gọi thử callback cũ đã giữ trong fixture | Guard composing hoặc generation chặn ghi; đây là kiểm tra phòng vệ |
| compositionend, rồi chạy lịch hợp lệ | composing false; đọc value hiện tại, preview thành “ABê” |

clearTimeout ngăn lịch chưa chạy; generation phân biệt quyền của lịch cũ với lịch mới; composing ngăn công việc dẫn xuất trong phiên được biết tới. Chúng không xác minh IME đã phát đúng chuỗi giả định. Nếu callback đã chạy xong trước start thì không thể “hủy quá khứ”; thứ tự đầu vào của bài đã nêu start tới trước.

### Đáp án bài 3. Không xuất bản trùng cùng snapshot

Đếm số lần **thay preview tăng thêm**, không đếm lần render khởi tạo của demo:

| Thứ tự trong ca độc lập | Số lần thay cho “Tiếng Việt” |
| --- | --- |
| End xếp timer; input cùng value tới trước timer | Input thu hồi timer end, lịch sau đọc một lần: tăng 1 |
| Timer end đọc trước; input cùng value tới sau | Lịch input có thể chạy nhưng raw bằng lastRaw: tổng vẫn tăng 1 |
| Sau một trong hai ca, input mới là “Tiếng Việt mới” | Snapshot khác nên được nhận: tăng thêm 1 |

Cờ “bỏ input kế tiếp” sẽ bỏ sai chính input mới nếu không có tín hiệu trùng, hoặc không xử lý được một lịch end đã chạy trước. So raw với **snapshot đang hiển thị** thể hiện đúng yêu cầu đầu ra, không xóa quyền của một thao tác tương lai. Quay từ một chuỗi khác về câu từng có trước đây vẫn phải được nhận.

### Đáp án bài 4. Chuỗi chuẩn tắc và phiên đã kết thúc

Với hai literal của đề: so sánh raw là false; so sánh sau normalize NFC là true; độ dài UTF-16 lần lượt 1 và 2. Giữ raw trong control vì phép so sánh không có quyền thay nội dung đang được sửa, selection hay undo.

Trong phần bất đồng bộ, mine chụp version 1. Nếu context chuyển sang version 2 trước khi Promise hoàn tất, phép so mine với version hiện tại làm hàm trả false, không publish, dù raw hiện tại bằng lại snapshot cũ. Sau await phải kiểm tra instance còn sống, không đang soạn, version vẫn thuộc lượt và raw vẫn khớp snapshot. Việc so chuỗi đơn độc không nhận ra một vòng sửa rồi quay về giá trị cũ.

Nếu computeLocally reject, async function cũng reject trước các guard. Bên gọi phải await trong try/catch hoặc gắn nhánh catch theo chính sách lỗi; chỉ báo lỗi ở view còn quyền nhận kết quả, không biến reject thành “đã cập nhật”. Chức năng này là phép tính cục bộ trong fixture, không được suy thành báo cáo đã gửi hay lưu dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao CompositionEvent.data không thể dùng thay cho toàn bộ textarea.value khi sửa một từ ở giữa câu?
2. compositionend xác nhận điều gì, và vì sao không được suy thành xác nhận gửi hoặc lưu thành công?
3. Có input ngoài phiên nhưng không có beforeinput thì mô hình nhận văn bản nên tiếp tục thế nào?
4. Vì sao một timeout ngắn không đủ để phân biệt Enter chốt ứng viên với một lệnh của ứng dụng?
5. NFC equality, raw equality và số đơn vị UTF-16 trả lời ba câu hỏi khác nhau nào?
6. Abort listener có hủy một Promise đang chạy không, và vì sao kết quả cùng raw vẫn có thể là kết quả cũ?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. data thuộc phiên/đoạn đang được biên tập, không bao gồm mọi tiền tố/hậu tố của field. Nối nó vào model dễ nhân đôi hoặc đặt chữ sai vị trí; đọc value của control phù hợp khi cần nội dung toàn ô.
2. Nó báo phiên soạn đã kết thúc, gồm cả đường hoàn tất hoặc hủy. Không có ý định nghiệp vụ hay xác nhận nơi lưu trong sự kiện đó; giá trị còn lại phải đọc lại từ control.
3. Dùng input làm đường nhận giá trị hiện tại và áp dụng chính sách dẫn xuất của lượt ấy. beforeinput có thể thiếu hoặc không hủy được; không lấy sự vắng mặt của nó làm lý do bỏ thay đổi hợp lệ.
4. Timer chỉ nói về lịch công việc của mã, không xác nhận ý định và không cố định biên IME trên mọi môi trường. Giữ Enter cho control khi phù hợp, cung cấp nút rõ ràng và kiểm thử chính sách phím/submit riêng.
5. Raw equality so biểu diễn chuỗi; NFC equality xét tương đương chuẩn tắc theo hợp đồng đã chọn; length đếm đơn vị UTF-16. Không phép nào tự báo số lượt gõ, số grapheme hoặc quyền sửa raw.
6. Abort signal chỉ tác động các đăng ký/công việc đã nhận hợp đồng hủy; nó không tự dừng mọi Promise hay phần thân đã chạy. Một lượt mới có thể có cùng raw nhưng version khác, vì vậy phải xét quyền phiên sau await.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ control mẫu nhận sự kiện biên tập; không có listener thu thập phím toàn trang.
- [ ] Handler input/composition không ghi lại value, thay node hoặc ép blur/focus để chốt phiên.
- [ ] compositionstart và input đang soạn thu hồi lịch từ lượt trước; callback cũ không thay preview.
- [ ] End có đường đọc hiện tại, còn input sau end vẫn được xử lý; không bỏ mù một sự kiện tương lai.
- [ ] Dán cùng câu đi qua value/input; gán bằng mã do ứng dụng sở hữu gọi điều phối rõ ràng.
- [ ] Snapshot trùng liên tiếp không tăng renderCount; snapshot mới hoặc quay về giá trị khác hiện tại được nhận.
- [ ] Enter giữ khả năng biên tập nhiều dòng của demo; không có lệnh gửi hoặc xóa tự động.
- [ ] Nhãn UTF-16 và so sánh NFC đúng ý nghĩa; raw trong control không bị chuẩn hóa ngược.
- [ ] Nhật ký mặc định tắt, chỉ chứa metadata cho phép, tối đa 16 dòng và xóa khi tắt/gỡ.
- [ ] Dispose thu hồi timer/listener và quyền ghi; kết quả async được kiểm tra lại sau await, reject có bên xử lý.
- [ ] Ca gõ bộ gõ thật, dán, sửa giữa câu và hủy được ghi rõ môi trường/kết quả hoặc chưa kiểm thử.
- [ ] Phân biệt kiểm tra fixture với browser/IME thật; không khẳng định một trace hoặc thời lượng đúng mọi máy.

## Kết luận

Hỗ trợ tiếng Việt không bắt đầu bằng một danh sách phím dấu. Nó bắt đầu bằng việc giao quyền biên tập cho control và hệ thống nhập liệu, đọc giá trị ở đúng tầng, rồi tách công việc dẫn xuất khỏi phiên đang soạn.

Giữ bốn điều khi tích hợp: không ghi đè chuỗi tạm, không suy lệnh gửi từ phím xác nhận bộ gõ, không đếm ký tự bằng số sự kiện, và không cho công việc cũ sống qua quyền sở hữu của view. Sau đó kiểm tra bằng cả bộ gõ thật lẫn dán cùng câu, với cấu hình và giới hạn bằng chứng được ghi rõ.

## Tài liệu tham khảo

- [W3C UI Events: Composition Events](https://www.w3.org/TR/uievents/#events-compositionevents): mô hình start/update/end, dữ liệu của phiên và quan hệ với nhập liệu; đây là tài liệu đang phát triển.
- [W3C Input Events Level 2](https://www.w3.org/TR/input-events-2/): các inputType, ý định sửa và khả năng hủy trong composition; đọc cùng kiểm tra tương thích thực tế.
- [MDN: compositionstart](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionstart_event): sự kiện mở một phiên soạn do nền tảng công khai.
- [MDN: compositionupdate](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionupdate_event) và [CompositionEvent.data](https://developer.mozilla.org/en-US/docs/Web/API/CompositionEvent/data): dữ liệu cập nhật thuộc phiên, không phải cả field.
- [MDN: compositionend](https://developer.mozilla.org/en-US/docs/Web/API/Element/compositionend_event): cả đường hoàn tất lẫn hủy phiên.
- [MDN: InputEvent.isComposing](https://developer.mozilla.org/en-US/docs/Web/API/InputEvent/isComposing): cờ quan hệ của một input event với phiên composition.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event): nhận sửa giá trị và những thay đổi không tự phát input, bao gồm gán bằng script.
- [MDN: beforeinput event](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event): giới hạn xuất hiện/hủy được của sự kiện và khác biệt môi trường.
- [MDN: keydown với IME](https://developer.mozilla.org/en-US/docs/Web/API/Element/keydown_event#keydown_events_with_ime): các biên isComposing và nhánh tương thích keyCode 229 đã deprecated.
- [HTML Standard: text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection): chỉ số selection và quy tắc của control nhập văn bản.
- [MDN: String.normalize](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/String/normalize): các dạng chuẩn hóa Unicode và so sánh chuỗi chuẩn tắc.
- [MDN: Intl.Segmenter](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/Segmenter): phân đoạn grapheme khi yêu cầu sản phẩm thực sự cần đơn vị đó.
- [Unicode UAX #15](https://unicode.org/reports/tr15/): phân biệt các dạng chuẩn hóa và tương đương chuẩn tắc/tương thích.
- [ECMAScript: String.prototype.normalize](https://tc39.es/ecma262/multipage/text-processing.html#sec-string.prototype.normalize): quy tắc phương thức chuẩn hóa trả về chuỗi trong JavaScript.
