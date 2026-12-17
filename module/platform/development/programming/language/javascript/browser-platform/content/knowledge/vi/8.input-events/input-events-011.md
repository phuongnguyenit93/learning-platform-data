# Sao chép, cắt, dán và Clipboard API theo quyền truy cập

> **Trọng tâm bài học:** Chọn đúng giữa lệnh Sao chép/Cắt/Dán native, yêu cầu ghi bằng Clipboard API và giá trị hiện tại của ô nhập. **Nguyên tắc cốt lõi:** Chỉ ghi chuỗi đã công bố khi người dùng yêu cầu, chỉ báo kết quả theo bằng chứng thực tế và giữ đường thủ công khi lần gọi không được phép.

## Mục tiêu học tập

- Phân biệt tín hiệu copy/cut/paste, kết quả writeText và kết quả chỉnh sửa trong input.
- Kiểm tra secure context và sự có mặt của API mà không gọi đó là quyền đã được cấp.
- Thiết kế nút ghi mẫu cố định có trạng thái chờ, nhánh từ chối và đường sao chép thủ công.
- Tính thống kê từ value hiện tại khi dán thay vùng chọn, cắt, xóa hoặc gán bằng mã.
- Thu hồi listener và chặn cả try/catch/finally của kết quả đến muộn sau khi gỡ view.
- Kiểm chứng phạm vi dữ liệu của demo và phân biệt mock logic với thử clipboard thật.

Trong một trang học JavaScript, người học có thể muốn sao chép một câu mẫu, dán câu ấy vào vùng thử, chọn một đoạn rồi cắt. Ba thao tác trông quen thuộc nhưng đi qua những hợp đồng khác nhau: có thao tác do trình duyệt thực hiện trên vùng chọn, có thao tác do mã ứng dụng yêu cầu qua một API bất đồng bộ, và có thông báo DOM chỉ cho biết một hành động đã được khởi xướng.

Bài này xây dựng một phòng thử nhỏ, chỉ làm việc với văn bản học tập trên chính trang. Nút sao chép chỉ ghi một chuỗi mẫu cố định khi được kích hoạt; đường dán vẫn do người dùng chủ động dùng lệnh của trình duyệt. Mã không đọc clipboard theo chương trình, không theo dõi vùng nhập ngoài bài, không lưu bản sao nội dung và không gửi dữ liệu đi đâu.

Kiến thức nền cần có là `addEventListener()`, sự khác nhau giữa hành vi mặc định và callback, thuộc tính `value` của `textarea`, cùng `Promise` và `try`/`catch`. Điều cần nắm sau bài không phải một mẹo xin quyền, mà là cách chọn đúng đường thao tác và báo kết quả đúng với bằng chứng đang có.

## 1. Tách ba phạm vi trước khi chọn API

Clipboard hệ thống là tài nguyên dùng chung với các ứng dụng khác. Một lệnh ghi có thể thay nội dung người dùng vừa sao chép ở nơi khác. Vì vậy, ngay cả nút sao chép một chuỗi không nhạy cảm cũng cần ghi rõ nó sao chép gì và chỉ chạy khi người dùng yêu cầu.

Hãy phân biệt:

| Phạm vi | Ví dụ trong bài | Bên thực hiện chính | Bằng chứng có thể quan sát |
| --- | --- | --- | --- |
| Thao tác native trên vùng chọn | Chọn một đoạn trong vùng thử rồi dùng Sao chép hoặc Cắt | Trình duyệt và hệ điều hành | Sự kiện liên quan; thay đổi giá trị nếu có thao tác sửa |
| Yêu cầu ghi từ ứng dụng | Bấm “Sao chép câu mẫu” | Mã gọi `navigator.clipboard.writeText()` | Promise hoàn tất hoặc bị từ chối |
| Giá trị hiện tại của ô nhập | Người dùng dán, gõ, xóa hoặc hoàn tác trong vùng thử | Cơ chế chỉnh sửa của điều khiển | Đọc `textarea.value` khi xử lý `input` |

Ba phạm vi này liên quan nhưng không thay thế nhau. Nút ghi qua Async Clipboard không cần một vùng chọn đang hoạt động để xác định chuỗi ghi. Ngược lại, lệnh Sao chép native thường làm việc với vùng chọn mà người dùng đã tạo. Có một callback `copy` không đồng nghĩa ứng dụng đã chạy `writeText()`, và kết quả `writeText()` không phải kết quả của một callback `paste`.

Đặc tả phân biệt Clipboard Event API với Async Clipboard API. Phần đầu gắn với các hành động sao chép, cắt và dán; phần sau có các phương thức đọc, ghi trả về Promise. Bài thực hành chỉ dùng một phương thức ghi văn bản, không sử dụng các phương thức đọc. [W3C: Clipboard API and events](https://www.w3.org/TR/clipboard-apis/)

### Chọn mức can thiệp nhỏ nhất

Nếu yêu cầu là “người học tự dán vào một ô văn bản”, một `textarea` có nhãn thường đã cung cấp đường sử dụng cần thiết. Không cần thêm nút tự đọc clipboard để thay một thao tác mà trình duyệt đã làm tốt.

Nếu yêu cầu là “sao chép đúng câu mẫu này”, nút riêng gọi `writeText()` hợp lý hơn việc chặn mọi lệnh Sao chép trên trang. Nút riêng có đích rõ ràng, chuỗi được biết trước và đường báo lỗi riêng. Nó cũng không làm thay đổi ý nghĩa của việc người dùng chọn một đoạn khác rồi sao chép bằng menu.

Nếu yêu cầu là “tính số lượng văn bản đang có”, hãy quan sát kết quả sửa của ô nhập. Đừng suy độ dài mới từ số lần bấm phím, số sự kiện dán hoặc một chuỗi dự định được chèn.

## 2. Đọc đúng copy, cut và paste

### Copy là một hành động được khởi xướng, không phải biên lai giao dịch

Với thao tác native thông thường, người dùng tạo vùng chọn rồi dùng lệnh Sao chép của trình duyệt hoặc hệ điều hành. Callback `copy` có thể quan sát lượt hành động đó. Bản thân việc nhận event không bảo đảm một nơi nhận khác đã có dữ liệu mong muốn, cũng không chứng minh người dùng đã dán thành công ở ứng dụng khác.

Trong bài mẫu, listener chỉ ghi tên loại sự kiện và số liệu của vùng thử. Nó không hủy mặc định và không thay dữ liệu được sao chép. Điều này giữ lời hứa đơn giản: người dùng chọn gì thì cơ chế native xử lý vùng chọn ấy, không có một nội dung phụ do trang âm thầm chèn vào. [MDN: copy event](https://developer.mozilla.org/en-US/docs/Web/API/Element/copy_event)

### Cut còn có trách nhiệm sửa vùng nguồn

Với nội dung có thể chỉnh sửa và một vùng chọn thích hợp, mặc định của Cắt bao gồm chuyển phần được chọn sang clipboard và bỏ phần ấy khỏi vùng nguồn. Nếu tự hủy mặc định, ứng dụng không thể vừa bỏ qua thao tác chỉnh sửa vừa tuyên bố đã giữ đầy đủ hành vi native. Việc tự thay thế Cắt đòi hỏi một hợp đồng chỉnh sửa riêng, gồm vùng chọn và trạng thái nội dung.

Đó là lý do phòng thử không tự cài lại Cắt. Người học quan sát event trước, rồi quan sát giá trị sau qua `input` khi thao tác thật sự sửa ô. Với ô chỉ đọc hoặc một hành động không làm thay đổi giá trị, không đặt tiêu chí bắt buộc phải có một lần xóa. [MDN: cut event](https://developer.mozilla.org/en-US/docs/Web/API/Element/cut_event)

### Paste và giá trị sau thao tác là hai thời điểm

Khi người dùng chọn Dán trong một ngữ cảnh có thể chỉnh sửa, mặc định có thể đưa nội dung phù hợp vào vị trí hiện tại hoặc thay vùng chọn. Trong callback `paste`, giá trị của ô vẫn có thể là trạng thái trước khi hành vi mặc định sửa nó. Vì vậy, một dòng log ở thời điểm ấy phải được gọi là quan sát tại event, không phải kết quả dán cuối cùng.

Bài mẫu để mặc định tiếp tục. Handler `input` đọc lại toàn bộ `value` để cập nhật thống kê đang hiển thị. Nó không cộng độ dài clipboard vào độ dài cũ, vì việc dán có thể thay thế một vùng chọn chứ không chỉ nối ở cuối. [MDN: paste event](https://developer.mozilla.org/en-US/docs/Web/API/Element/paste_event)

Ví dụ dữ kiện độc lập: vùng thử đang có `ABCD`, người dùng chọn `BC` rồi dán `xy`. Kết quả mong đợi là `AxyD`, không phải `ABCDxy`. Bất kỳ công thức thống kê nào chỉ biết “đã có một paste” đều thiếu vùng chọn và kết quả thực tế.

### ClipboardEvent.clipboardData không phải kho dữ liệu được phép giữ mãi

`clipboardData` là một `DataTransfer` gắn với sự kiện, có thể là `null` ở event được tạo bằng constructor. Quyền sử dụng dữ liệu cũng phụ thuộc loại hành động. Không coi event này như một đường đọc clipboard tùy ý sau đó hoặc như một object để giữ lâu dài trong lịch sử.

Ở phòng thử không cần xử lý kiểu dữ liệu phong phú, nên mã không truy cập `clipboardData` và không gọi `getData()`. Đây là lựa chọn có chủ đích, không phải giả định rằng mọi clipboard chỉ chứa văn bản. [MDN: ClipboardEvent.clipboardData](https://developer.mozilla.org/en-US/docs/Web/API/ClipboardEvent/clipboardData)

## 3. Quyền truy cập: đủ điều kiện để thử không có nghĩa được bảo đảm thành công

### Kiểm tra ngữ cảnh và khả năng có mặt

`writeText()` thuộc nhóm API chỉ dùng trong secure context. Trong môi trường triển khai thực tế, hãy phục vụ trang bằng HTTPS thích hợp; khi phát triển, dùng môi trường cục bộ được trình duyệt xem là đáng tin cậy. Đọc `window.isSecureContext` để chẩn đoán ngữ cảnh hiện tại, không phán đoán chỉ từ tên file hoặc giao diện thanh địa chỉ. [MDN: isSecureContext](https://developer.mozilla.org/en-US/docs/Web/API/Window/isSecureContext)

Tiếp theo, kiểm tra phương thức có thực sự là hàm trước khi gọi:

```js
const canAttemptWrite =
  window.isSecureContext &&
  typeof navigator.clipboard?.writeText === "function";
```

Tên biến là `canAttemptWrite`, không phải `permissionGranted`. Nó chỉ trả lời “môi trường có điều kiện cơ bản để gọi theo đường này không?”. Giá trị `true` không cam kết người dùng, chính sách của ngữ cảnh nhúng hay trình duyệt sẽ chấp thuận lần ghi.

### Gọi từ ý định trực tiếp, không dựng một chuỗi chờ không cần thiết

Trong ứng dụng nhỏ này, chuỗi mẫu đã có sẵn trước lúc bấm. Hàm gọi `writeText()` ngay trên đường xử lý click, trước điểm chờ bất đồng bộ đầu tiên. Không tải mạng, mở hộp xác nhận tự chế hoặc chờ timer rồi mới thực hiện yêu cầu.

Cách tổ chức ấy phù hợp với những trình duyệt đòi hỏi transient user activation, tức trạng thái kích hoạt tạm thời do tương tác thực của người dùng. Tuy nhiên, nó không biến mỗi click thành một giấy phép chung cho mọi API. Callback vẫn phải xử lý nhánh từ chối. Không thử giữ hay tái tạo trạng thái này bằng event tổng hợp.

Các trình duyệt có khác biệt về mô hình quyền ghi và yêu cầu kích hoạt; khả năng hỏi quyền qua Permissions API cũng không giống nhau. Vì vậy, bài không dùng một phép `permissions.query()` duy nhất làm cổng bắt buộc cho tất cả trình duyệt. Nó thử đúng thao tác được người dùng yêu cầu, rồi xử lý kết quả và cho sẵn đường thủ công. [MDN: Clipboard API, security considerations](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard_API#security_considerations)

### Giới hạn đọc và giới hạn ghi là hai quyết định khác nhau

Đọc clipboard có thể làm lộ nội dung từ một ứng dụng khác, không chỉ nội dung trang đang có. Có quyền ghi hoặc ghi thành công không tự cấp quyền đọc. Không dùng yêu cầu đọc để “xác minh” sau một lần ghi; người dùng có thể kiểm tra câu mẫu bằng cách tự dán nó vào vùng thử.

Nếu một sản phẩm thật sự cần nhập từ clipboard theo chương trình, đó là một tính năng riêng cần mục đích rõ, thông báo rõ và tuân thủ cơ chế cho phép của trình duyệt. Không thay thế sự từ chối bằng vòng lặp hỏi lại. Trong phạm vi bài, các phương thức đọc không xuất hiện trong mã chạy.

### Tài liệu bị nhúng có thể chịu chính sách của chủ trang

Một trang mở trực tiếp và một trang nằm trong khung nhúng không nhất thiết có cùng điều kiện ghi. Trên những trình duyệt hỗ trợ cơ chế liên quan, Permissions Policy có thể giới hạn `clipboard-write`; một chính sách chặn có thể dẫn đến `NotAllowedError`. Chỉ thị này có giới hạn hỗ trợ và không phải một cấu hình có tác dụng giống nhau trên mọi trình duyệt.

Khi tích hợp widget, chủ hệ thống cần xác nhận chính sách cho đúng nguồn và đúng nhu cầu. Bài mẫu không chỉ cách nới chính sách hay tự thay cấu hình khung nhúng. Nếu bị chặn, giữ đường sao chép thủ công. [MDN: clipboard-write policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/clipboard-write)

### Sơ đồ: ba đường thao tác, hai loại kết quả

Sơ đồ mô tả phòng thử chứ không hứa trình duyệt sẽ cấp quyền. Nhánh native vẫn tồn tại khi yêu cầu API thất bại; gỡ view chỉ thu hồi mã của view, không hoàn tác một thao tác đã được nền tảng nhận.

```mermaid
flowchart TD
    A["Người dùng kích hoạt nút mẫu cố định"] --> B{"Instance còn sống và không busy?"}
    B -->|Không| X["Không tạo yêu cầu mới"]
    B -->|Có| C{"Secure context và có writeText?"}
    C -->|Không| D["Hướng dẫn chọn mẫu và sao chép native"]
    C -->|Có| E["Giữ ticket, đặt busy và gọi writeText với SAMPLE"]
    E --> F["Promise hoàn tất hoặc bị từ chối"]
    F --> G{"Ticket còn hiện hành?"}
    G -->|Không| X
    G -->|Có| H["Báo đúng kết quả rồi nhả busy trong finally"]
    I["Người dùng tự chọn lệnh copy, cut hoặc paste"] --> J["Chỉ ghi metadata tại callback; giữ mặc định"]
    J --> K{"Ô thử được sửa qua đường native?"}
    K -->|Có input| L["Đọc độ dài value hiện tại và cập nhật thống kê"]
    K -->|Không| M["Không suy có thay đổi từ tên sự kiện"]
    N["Chủ sở hữu gọi dispose"] --> O["Tăng generation, abort listener và khóa nút"]
    O --> X
```

## 4. Thiết kế lời hứa của nút sao chép

`navigator.clipboard.writeText(text)` trả về một Promise hoàn tất khi thao tác cập nhật clipboard đã hoàn tất. Có thể gặp `NotAllowedError` khi không được phép ghi. Chỉ hiển thị thông báo thành công sau nhánh hoàn tất; hiển thị phản hồi có thể hành động khi thất bại. [MDN: Clipboard.writeText()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/writeText)

Trong bài, lời hứa của nút là:

1. Chỉ thử ghi đúng câu mẫu đã được hiển thị.
2. Không lấy nội dung clipboard cũ để lưu, hoàn tác hay gửi đi.
3. Không có hai yêu cầu ghi từ nút này chạy cùng lúc.
4. Nếu mã đã được gỡ, kết quả đến muộn không thay thông báo của instance cũ.
5. Khi không dùng được API, người dùng vẫn chọn và sao chép văn bản bằng đường native.

Lời hứa không bao gồm “clipboard sẽ luôn chứa mẫu cho tới lúc bạn dán”. Ứng dụng khác hoặc thao tác Sao chép tiếp theo có thể thay nó sau khi Promise hoàn tất. Câu thông báo chính xác là “Đã hoàn tất yêu cầu ghi câu mẫu”, kèm bước tự dán để đối chiếu, không phải “mọi nơi nhận chắc chắn đã có mẫu”.

Hành động ghi cũng không phải giao dịch có rollback tự động. Gỡ listener hoặc hủy quyền cập nhật UI của một component không có nghĩa có thể hủy một lần `writeText()` đã bắt đầu. Đừng hứa khôi phục clipboard cũ khi chưa từng có dữ liệu, quyền và ý định người dùng cho việc ấy.

## 5. Ví dụ hoàn chỉnh: câu mẫu cố định, đường thủ công và vùng thử native

Tạo file `clipboard-lab.html` bằng toàn bộ nội dung bên dưới, rồi mở qua môi trường phát triển web thích hợp. Ví dụ không cần thư viện, máy chủ dữ liệu hoặc tài khoản. Nếu môi trường không cho phép ghi bằng API, vẫn thử được phần chọn mẫu và lệnh Sao chép/Dán native theo khả năng trình duyệt.

Chỉ dùng văn bản học tập trong vùng thử. Clipboard hiện tại của máy có thể chứa dữ liệu riêng tư; hãy chủ động sao chép câu mẫu hiển thị trước khi thử Dán. Trang không tự lấy dữ liệu clipboard, nhưng văn bản mà bạn chọn dán sẽ xuất hiện trong chính ô nhập như ở mọi điều khiển chỉnh sửa.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử clipboard có phạm vi</title>
  <style>
    :root { color-scheme: light dark; font-family: system-ui, sans-serif; }
    body { margin: 0; line-height: 1.6; }
    main { max-width: 48rem; margin: 2rem auto; padding: 1rem; }
    section { border: 1px solid GrayText; padding: 1rem; margin-block: 1rem; }
    label { display: block; font-weight: 650; margin-block: .6rem .3rem; }
    textarea { box-sizing: border-box; width: 100%; min-height: 6rem; font: inherit; }
    button { font: inherit; padding: .55rem .8rem; margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid Highlight; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 17rem; overflow: auto; }
    .hint { font-size: .95rem; }
  </style>
</head>
<body>
<main id="clip-lab">
  <h1>Sao chép câu mẫu, rồi tự dán</h1>
  <p>Chỉ dùng câu mẫu và văn bản học tập. Không dán mật khẩu hoặc dữ liệu riêng tư.</p>
  <p id="environment"></p>

  <section aria-labelledby="source-title">
    <h2 id="source-title">1. Câu được nút API sao chép</h2>
    <label for="source">Câu mẫu cố định</label>
    <textarea id="source" readonly spellcheck="false"></textarea>
    <button id="copy-fixed" type="button">Sao chép câu mẫu bằng API</button>
    <button id="select-source" type="button">Chọn mẫu để sao chép thủ công</button>
    <p class="hint" id="manual-help">Đường thủ công: chọn văn bản trong ô mẫu rồi dùng
      lệnh Sao chép của trình duyệt, menu hệ thống hoặc phím tắt phù hợp thiết bị.</p>
    <p id="copy-status" role="status">Chưa yêu cầu ghi bằng API.</p>
  </section>

  <section aria-labelledby="editor-title">
    <h2 id="editor-title">2. Vùng thử có thể chỉnh sửa</h2>
    <label for="editor">Dán câu mẫu tại đây bằng lệnh Dán của thiết bị</label>
    <textarea id="editor" maxlength="2000" spellcheck="false"
      autocomplete="off" aria-describedby="editor-help editor-stats"></textarea>
    <p id="editor-help" class="hint">Giới hạn nhập của bài là 2000 đơn vị UTF-16.
      Có thể chọn một đoạn, dùng Sao chép hoặc Cắt, rồi dán lại.
      Trang không thay các lệnh ấy.</p>
    <p id="editor-stats"></p>
    <button id="clear-editor" type="button">Xóa vùng thử</button>
  </section>

  <section aria-labelledby="trace-title">
    <h2 id="trace-title">3. Quan sát loại thao tác, không lưu nội dung</h2>
    <p class="hint">Tối đa 10 dòng. Số liệu ở copy/cut/paste là tại callback,
      không phải cam kết về kết quả clipboard. Dòng input đọc giá trị hiện tại.</p>
    <pre id="trace"></pre>
    <button id="dispose" type="button">Gỡ hành vi JavaScript của phòng thử</button>
    <p>Sau khi gỡ, hai ô văn bản vẫn giữ đường sử dụng native của trình duyệt.
      Tải lại trang nếu muốn bắt đầu phòng thử mới.</p>
  </section>
</main>

<script type="module">
  const SAMPLE = "Mẫu học tập: Tiếng Việt, DOM và sự kiện.";
  const root = document.querySelector("#clip-lab");
  const source = root.querySelector("#source");
  const editor = root.querySelector("#editor");
  const copyButton = root.querySelector("#copy-fixed");
  const selectButton = root.querySelector("#select-source");
  const clearButton = root.querySelector("#clear-editor");
  const disposeButton = root.querySelector("#dispose");
  const environment = root.querySelector("#environment");
  const copyStatus = root.querySelector("#copy-status");
  const editorStats = root.querySelector("#editor-stats");
  const trace = root.querySelector("#trace");
  const events = new AbortController();
  const rows = [];
  let disposed = false;
  let busy = false;
  let generation = 0;

  source.value = SAMPLE;
  const hasWriteMethod = typeof navigator.clipboard?.writeText === "function";
  environment.textContent =
    `Secure context: ${window.isSecureContext}; có writeText: ${hasWriteMethod}. ` +
    "Đây là kiểm tra môi trường, không phải kết luận đã được cấp quyền.";

  function listen(target, type, handler) {
    target.addEventListener(type, handler, { signal: events.signal });
  }

  function record(message) {
    if (disposed) return;
    rows.push(message);
    if (rows.length > 10) rows.shift();
    trace.textContent = rows.join("\n");
  }

  function renderEditor() {
    if (disposed) return;
    // Chỉ tính độ dài hiện tại, không giữ bản sao văn bản trong lịch sử.
    editorStats.textContent =
      `Hiện có ${editor.value.length} đơn vị UTF-16 trong vùng thử.`;
  }

  function setBusy(value) {
    busy = value;
    copyButton.disabled = value;
    selectButton.disabled = value;
    copyButton.setAttribute("aria-busy", String(value));
  }

  function isCurrent(ticket) {
    return !disposed && ticket === generation;
  }

  async function copyFixedSample() {
    if (disposed || busy) return;
    if (!window.isSecureContext ||
        typeof navigator.clipboard?.writeText !== "function") {
      copyStatus.textContent =
        "Không dùng được đường API ở môi trường này. Hãy chọn mẫu và sao chép thủ công.";
      return;
    }

    const ticket = ++generation;
    setBusy(true);
    copyStatus.textContent = "Đang yêu cầu ghi đúng câu mẫu hiển thị.";
    try {
      // Không có await hay timer trước yêu cầu do click này khởi xướng.
      await navigator.clipboard.writeText(SAMPLE);
      if (!isCurrent(ticket)) return;
      copyStatus.textContent =
        "Đã hoàn tất yêu cầu ghi câu mẫu. Bạn có thể tự dán vào vùng thử để đối chiếu.";
      record("API: yêu cầu ghi câu mẫu đã hoàn tất.");
    } catch (error) {
      if (!isCurrent(ticket)) return;
      const denied = error && error.name === "NotAllowedError";
      copyStatus.textContent = denied
        ? "Lần ghi không được phép. Hãy chọn mẫu và dùng lệnh Sao chép thủ công."
        : "Không hoàn tất được lần ghi. Hãy chọn mẫu và sao chép thủ công.";
      record("API: không hoàn tất; không tự thử lại.");
    } finally {
      if (isCurrent(ticket)) setBusy(false);
    }
  }

  function selectSample() {
    if (disposed || busy) return;
    source.focus();
    source.select();
    copyStatus.textContent =
      "Đã chọn câu mẫu, chưa ghi clipboard. Dùng lệnh Sao chép của thiết bị để tiếp tục.";
  }

  function observeClipboardAction(event) {
    if (disposed) return;
    // Không đọc clipboardData, không hủy mặc định, không lưu object Event.
    record(`${event.type}: tín hiệu tại ô thử; ` +
      `giá trị lúc callback dài ${editor.value.length} đơn vị UTF-16.`);
  }

  function onInput() {
    if (disposed) return;
    renderEditor();
    record(`input: giá trị hiện tại dài ${editor.value.length} đơn vị UTF-16.`);
  }

  function clearEditor() {
    if (disposed) return;
    editor.value = "";
    renderEditor();
    record("Ứng dụng: đã xóa vùng thử và tự cập nhật thống kê.");
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    generation += 1;
    events.abort();
    rows.length = 0;
    trace.textContent = "Đã gỡ listener và xóa nhật ký metadata của instance này.";
    copyStatus.textContent =
      "Đã gỡ mã. Một yêu cầu ghi đã bắt đầu trước đó có thể vẫn hoàn tất ở nền tảng; " +
      "kết quả ấy không còn được sửa thông báo tại đây.";
    for (const button of [copyButton, selectButton, clearButton, disposeButton]) {
      button.disabled = true;
    }
    copyButton.setAttribute("aria-busy", "false");
  }

  listen(copyButton, "click", copyFixedSample);
  listen(selectButton, "click", selectSample);
  listen(clearButton, "click", clearEditor);
  listen(disposeButton, "click", dispose);
  for (const type of ["copy", "cut", "paste"]) {
    listen(editor, type, observeClipboardAction);
  }
  listen(editor, "input", onInput);
  renderEditor();
</script>
</body>
</html>
```

### Dữ kiện đầu vào và đầu ra chính

Trạng thái đầu: ô mẫu chứa đúng hằng `SAMPLE`; ô thử trống; thông báo chưa yêu cầu ghi. Có tối đa một yêu cầu API của nút đang chờ. Dòng kiểm tra môi trường là dữ kiện chẩn đoán, không phải một lần hỏi quyền.

Ca thành công cơ bản:

1. Bấm nút sao chép API khi nền tảng cho phép.
2. Chỉ sau khi Promise hoàn tất, trạng thái báo yêu cầu đã hoàn tất.
3. Chủ động đặt focus ở ô thử, rồi dùng Dán.
4. Khi ô được sửa, thống kê đọc độ dài `value` hiện tại; câu hiển thị trong ô là dữ kiện người học tự đối chiếu.

Nếu API bị từ chối, ca hợp lệ khác là bấm chọn mẫu, dùng lệnh Sao chép native rồi tự dán. Không được đánh trượt toàn bộ phòng thử chỉ vì không có quyền Async Clipboard. Đường dùng mẫu vẫn phải có ích khi quyền đó không có.

### Hợp đồng nghiệm thu của sản phẩm mẫu

Dùng đúng chuỗi SAMPLE trong HTML và một lần tải trang mới cho từng ca. Khi thử tự động, thay riêng dịch vụ ghi trong harness bằng Promise được điều khiển; không ghi nhiều lần lên clipboard hệ thống để tạo các ca lỗi.

| Đầu vào hoặc bước riêng | Đầu ra đạt yêu cầu |
| --- | --- |
| Khởi tạo | Ô nguồn bằng SAMPLE, ô thử trống, thống kê 0; chưa có lệnh ghi |
| Bấm API rồi giữ Promise chờ | Gọi dịch vụ đúng một lần với SAMPLE; copy/select bị khóa, chưa báo thành công |
| Sửa ô thử rồi bấm API ở lần mới | Tham số vẫn là SAMPLE, không phải văn bản vừa nhập |
| Lần ghi reject khi view còn sống | Giữ nguyên ô thử; báo lỗi có đường thủ công; hai nút được mở lại |
| Bấm nút chọn mẫu | Focus và vùng chọn thuộc ô nguồn; chỉ báo đã chọn, chưa nói đã ghi |
| Paste tới editor nhưng chưa sửa value | Log chỉ là quan sát tại event; thống kê chưa được suy thành kết quả mới |
| Gán editor.value rồi gọi đường render của ứng dụng | Thống kê theo giá trị mới mà không cần tạo input giả |
| Dispose trước khi Promise kết thúc | Phản hồi gỡ giữ nguyên, nút không được bật lại; không hứa thu hồi lệnh ghi |

Ba quyết định chi phối bảng: **nguồn ghi bất biến** giữ tên nút đúng với việc nó làm; **hai kênh phản hồi riêng** không đánh đồng ghi clipboard với sửa editor; **ticket ở cả ba nhánh Promise** bảo vệ instance đã kết thúc. Đây là các điều kiện của mã mẫu, không phải bảo đảm quyền ghi của nền tảng. Phần phân tích dưới đây giải thích thêm lựa chọn giữ hành vi native và không tự đổi focus sau lỗi.

### Vì sao nguồn API là hằng số, không phải ô thử?

Nút được đặt tên theo câu mẫu cố định; vì vậy tham số truyền vào `writeText()` là `SAMPLE`. Mã không lấy `editor.value`, vùng chọn bất kỳ trên trang hoặc clipboard cũ để thay cho câu ấy. Ngay cả khi người học sửa nội dung vùng thử, nút API vẫn có cùng ý nghĩa.

Ô nguồn là `readonly`, không phải `disabled`, để người dùng vẫn có thể chọn và sao chép bằng cơ chế native. Nút chọn mẫu gọi `focus()` rồi `select()` một cách trực tiếp theo ý định người bấm. Sau một lần ghi thất bại, mã chỉ đưa hướng dẫn, không tự kéo focus về ô mẫu khi người dùng đã chuyển sang nơi khác. [HTML Standard: text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection), [MDN: textarea.select()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/select)

### Vì sao có hai loại thông báo riêng?

Thông báo `copy-status` nói về yêu cầu sao chép API và đường thủ công. Thống kê `editor-stats` nói về giá trị ô thử. Việc xóa ô thử không thể hoàn tác một lần ghi clipboard; việc ghi mẫu không thể coi là đã dán vào ô. Tách hai vùng làm giao diện phản ánh đúng hai trách nhiệm ấy.

Chỉ vùng phản hồi thao tác sao chép có `role="status"`. Nhật ký và thống kê không được cấu hình đọc to mỗi lần nhập, tránh tạo một luồng thông báo dày đặc khi người học thử chỉnh sửa. Các điều khiển native vẫn giữ đường kích hoạt bằng bàn phím của chúng; mã không cài listener phím tắt toàn tài liệu.

## 6. Quản lý một lần ghi và một vòng đời giao diện

### Busy ngăn yêu cầu trùng của chính nút, không khóa clipboard hệ thống

Trong một lần ghi, nút API và nút chọn mẫu bị khóa tạm. Nếu callback bị gọi lại trong bộ kiểm thử, điều kiện `busy` vẫn trả về trước khi tạo một yêu cầu mới. Đây là bảo vệ ở logic ứng dụng, không chỉ là một thay đổi kiểu dáng của nút.

Nó không ngăn người dùng chuyển ứng dụng rồi Sao chép nơi khác. Không có cờ nội bộ nào của trang này được phép diễn giải thành quyền sở hữu độc quyền đối với clipboard dùng chung.

### Ticket bảo vệ quyền cập nhật sau await

`generation` tăng khi bắt đầu một lần ghi và tăng khi gỡ. Kết quả chỉ được xử lý nếu ticket còn khớp và instance chưa bị gỡ. Kiểm tra nằm ở cả nhánh thành công, thất bại và `finally`.

Giả sử một Promise còn chờ, người học bấm Gỡ rồi Promise mới hoàn tất. Nếu chỉ kiểm tra trước `await`, đoạn sau vẫn có thể ghi một dòng “thành công” vào UI đã kết thúc. Nếu chỉ chặn hai nhánh `try`/`catch` nhưng để `finally` luôn mở nút, một instance đã bị gỡ có thể có nút được bật lại. Trong mẫu, cả ba đường đều tôn trọng cùng hợp đồng sở hữu.

### Abort listener không phải abort writeText

`AbortController` trong mẫu chỉ gom tám đăng ký listener. Khi abort, các đăng ký dùng signal ấy được thu hồi; Promise từ API ghi không nhận signal đó. Cờ `disposed` và ticket xử lý phần kết quả đến muộn.

Do đó, nút Gỡ chỉ cam kết kết thúc hành vi JavaScript của phòng thử và ngăn cập nhật mới từ nó. Các ô native còn trên trang, vẫn có thể chọn và chỉnh sửa. Thống kê và log đóng băng sau khi gỡ, vì không còn listener cập nhật. Đây là kết quả mong đợi, không phải lỗi đọc `input`.

Khi đưa vào một ứng dụng có router, đặt phần khởi tạo trong hàm mount cho một root được giao và gọi `dispose()` khi view kết thúc. Không mount hai controller trên cùng một root rồi mong một cờ `busy` ở từng closure tự phối hợp giữa chúng.

## 7. Quan sát nhập liệu mà không biến lệnh dán thành bộ thu dữ liệu

Handler `input` đọc trạng thái thực của ô sau chỉnh sửa. Nó được dùng chung cho gõ, dán, xóa, cắt hoặc hoàn tác nếu đường chỉnh sửa ấy phát `input`. Khi mã chủ động gán `editor.value = ""`, thay đổi đó không tự phát `input`; hàm xóa gọi `renderEditor()` trực tiếp. [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event)

Bài không cần đọc `InputEvent.data` để tái tạo nội dung. Một thao tác xóa hoặc thay vùng chọn có thể không mang một chuỗi chèn mà công thức nối văn bản mong đợi. Chính `value` hiện tại mới là đầu vào của phép tính độ dài trong mẫu.

Với bộ gõ tiếng Việt, giá trị có thể đi qua các trạng thái đang composition. Thống kê của phòng thử được gọi rõ là độ dài **hiện tại**, không phải một bản đã gửi hay đã xác nhận. Nó không thay `value`, vị trí con trỏ hoặc vùng chọn trong callback, nên không tự can thiệp vào phiên bộ gõ. Nếu một sản phẩm có bước xác nhận nghiệp vụ, cần thiết kế bước đó tách khỏi số liệu đang chỉnh sửa.

`beforeinput` có thể giúp quan sát hoặc kiểm soát một số ý định sửa, nhưng không phải mọi đường chỉnh sửa đều cho một event có thể hủy. Chi tiết khác nhau theo trình duyệt và hệ điều hành. Mẫu không phụ thuộc vào việc chặn `beforeinput` để cho phép hoặc từ chối dán. [MDN: beforeinput event](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event)

### Số đơn vị UTF-16 không phải số ký tự người đọc nhìn thấy

JavaScript `value.length` đo độ dài chuỗi theo đơn vị mã UTF-16. Một biểu tượng hoặc một chữ kèm dấu tổ hợp có thể làm số này khác số ký tự mà người đọc cảm nhận. Nhãn thống kê nói đúng đơn vị, không gọi đó là bộ đếm ký tự hoàn chỉnh.

Nếu dùng giới hạn nghiệp vụ theo ký tự hiển thị, cần một thiết kế phân đoạn văn bản thích hợp và một bài thử Unicode riêng. Đừng tự cắt chuỗi theo số phím đã nhấn hoặc theo số dòng paste rồi nói đã giữ nguyên văn bản tiếng Việt.

### Giới hạn dữ liệu và hiển thị

Nhật ký giữ tối đa mười chuỗi metadata. Không đẩy `event`, `clipboardData`, vùng chọn hay toàn bộ văn bản đã nhập vào mảng lịch sử. Mã cũng không ghi console các nội dung ấy. Khi gỡ, mảng log bị làm rỗng và phần hiển thị log được thay bằng thông báo cố định.

Dữ liệu người dùng chọn dán vẫn nằm trong ô chỉnh sửa native cho đến khi họ xóa hoặc rời trang theo hành vi trình duyệt. Không tuyên bố rằng chỉ vì không có mạng thì trang không xử lý dữ liệu: đọc độ dài của `value` vẫn là xử lý trong phạm vi ô. Lời hứa chính xác là không lưu thêm bản sao, không bền hóa và không chuyển ra ngoài bằng mã của ví dụ.

## 8. Kiểm thử bằng ca độc lập và đúng loại bằng chứng

Mỗi ca dưới dùng một lần tải trang mới hoặc trạng thái đầu nêu rõ. Chỉ dán mẫu học tập. Không lấy nội dung clipboard riêng tư hiện có làm dữ kiện thử.

| Ca | Thao tác và điều kiện | Đầu ra cần kiểm tra |
| --- | --- | --- |
| Ghi được phép | Bấm API trong môi trường hỗ trợ và được phép | Có trạng thái chờ; chỉ báo hoàn tất sau Promise thành công |
| API không dùng được | Mở trong môi trường không đáp ứng hoặc dùng fixture thiếu phương thức | Không có lệnh ghi; có hướng dẫn chọn và sao chép thủ công |
| Ghi bị từ chối | Fixture trả Promise reject có tên `NotAllowedError` | Không báo thành công; nút mở lại nếu instance còn sống; không tự thử lại |
| Đường thủ công | Bấm Chọn mẫu, dùng Sao chép của thiết bị rồi tự dán | Bước chọn chưa báo đã ghi; bước dán do trình duyệt thực hiện |
| Thay vùng chọn | Ô thử là ABCD, chọn BC rồi dán xy | Giá trị là AxyD; thống kê bằng độ dài hiện tại |
| Copy không sửa ô | Chọn một phần văn bản thử rồi dùng Sao chép | Có thể quan sát copy; giá trị không bị mã mẫu đổi |
| Cut có chỉnh sửa | Trong ô sửa được, chọn BC của ABCD rồi dùng Cắt | Giá trị còn AD nếu hành vi native hoàn tất; thống kê theo input |
| Xóa từ nút ứng dụng | Ô thử có văn bản, bấm Xóa | Giá trị và thống kê về 0 mà không cần phát input giả |
| Kết quả đến muộn | Fixture giữ Promise chờ, bấm Gỡ rồi resolve/reject | Thông báo Gỡ giữ nguyên, các nút không được bật lại |
| Sau khi gỡ | Tiếp tục chỉnh ô thử bằng đường native | Ô vẫn sửa được; thống kê/log không còn được cập nhật |

### Tách phép thử nền tảng khỏi phép thử logic

Một bộ mock có thể kiểm tra số lần gọi `writeText`, tham số cố định, cách xử lý resolve/reject và quyền cập nhật UI. Nó không chứng minh trình duyệt đã cho quyền, clipboard hệ thống đã đổi hoặc lệnh dán native hoạt động với thiết bị thật.

Tương tự, tự dispatch một `ClipboardEvent` chỉ gọi các listener thích hợp theo mô hình DOM. Nó không thực hiện một lệnh Sao chép, Cắt hoặc Dán native để kiểm thử clipboard hệ thống. Với bài này, có thể dùng event tổng hợp để kiểm tra log không hủy mặc định, nhưng không lấy đó làm bằng chứng văn bản đã được dán.

Khi kiểm thử thật, ghi lại trình duyệt và ngữ cảnh trang, đường kích hoạt bằng chuột hay bàn phím, trạng thái API và kết quả quan sát. Không đưa token, thông tin tài khoản hay đoạn clipboard của người khác vào ảnh chụp lỗi. Nếu thiếu thiết bị hoặc quyền cho một ca, ghi “chưa kiểm thử”, không đổi thành “đã đạt” vì mock đã qua.

### Hai nhánh biên quan trọng

**Bị từ chối không phải nội dung bị mất.** Mẫu nguồn vẫn hiển thị và chọn được; người học còn đường native. Không xóa vùng thử khi một yêu cầu ghi thất bại, vì việc ghi clipboard không sở hữu dữ liệu trong vùng thử.

**Gỡ không phải hoàn tác clipboard.** Khi yêu cầu đã được gửi, UI kết thúc có thể ngăn thông báo cũ xuất hiện nhưng không được hứa ngăn nền tảng hoàn tất yêu cầu ấy. Thử nhánh này bằng Promise được điều khiển trong harness, không bằng vòng lặp tạo thật nhiều lần ghi lên clipboard của máy.

## 9. Chẩn đoán theo trách nhiệm bị nhầm

Khi nút không báo thành công, trước hết đọc thông báo và xem phương thức có tồn tại, trang có secure context hay không. Sau đó đối chiếu quy tắc của trình duyệt và ngữ cảnh nhúng được phép kiểm tra. Không suy riêng từ `NotAllowedError` rằng người dùng chắc chắn đã bấm Từ chối: cùng loại lỗi có thể liên quan một giới hạn khác của lần gọi.

Khi log paste xuất hiện nhưng độ dài chưa đổi tại dòng ấy, kiểm tra thời điểm đọc. Listener quan sát lượt paste không phải nơi biết chắc kết quả sau hành vi mặc định. Xem dòng input và giá trị thực sau thao tác; đồng thời kiểm tra ô có sửa được, có vùng chọn và có giới hạn nhập áp dụng hay không.

Khi ô thay đổi mà thống kê không đổi, hỏi ai đã sửa `value`. Nếu là code gán trực tiếp, đường ứng dụng phải gọi hàm render của mình. Nếu đã bấm Gỡ, việc thống kê ngừng chạy là chủ đích. Đừng thêm một listener toàn tài liệu chỉ để che hai trường hợp đó.

Khi bản sao được dán khác câu đang mong đợi, kiểm tra thứ tự thao tác của chính phép thử. Có thể sau lần API thành công đã có một thao tác Sao chép khác, hoặc người dùng đã chọn một phần câu nguồn trong đường thủ công. Trạng thái thành công của một lần ghi không theo dõi vĩnh viễn trạng thái clipboard.

Khi người dùng bấm Tab mà không tới được vùng thử, rà lại HTML và trạng thái điều khiển trước khi thay phím tắt. Không biến việc copy/paste thành một thao tác chỉ dùng được bằng chuột, không chặn menu ngữ cảnh và không tự định nghĩa lại Ctrl/Cmd+C, X, V cho toàn trang.

Khi cần hỗ trợ nội dung phong phú, đừng đưa chuỗi HTML được dán vào `innerHTML` chỉ để “giữ định dạng”. Đó là phạm vi nhập nội dung khác, cần chính sách dữ liệu, hiển thị và kiểm chứng riêng. Phòng thử văn bản không cần và không mở rộng sang đường ấy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Thấy isSecureContext=true rồi báo đã được cấp quyền | Đây chỉ là điều kiện ngữ cảnh; lần gọi vẫn có thể bị chính sách hoặc trình duyệt từ chối | Đặt tên canAttemptWrite; chỉ báo thành công khi Promise ghi fulfilled, lỗi thì hướng dẫn thủ công |
| Bấm Chọn mẫu rồi hiển thị “Đã sao chép” | select() chỉ chọn văn bản; người dùng chưa thực hiện lệnh Sao chép | Báo “Đã chọn, chưa ghi”; giữ hướng dẫn menu/phím tắt native |
| Dùng tên paste để cộng ngay vào độ dài cũ | Callback chưa chứng minh kết quả chỉnh sửa; paste có thể thay vùng chọn | Đọc editor.value trong input; ca ABCD chọn BC dán xy phải cho AxyD dài 4 |
| Tự gán value rỗng rồi đợi input cập nhật | Gán bằng JavaScript không tự phát input; thống kê có thể bị cũ | Gọi renderEditor từ chính clearEditor sau khi thay value |
| Đọc clipboard để xác minh lần ghi, hoặc hỏi lại liên tục khi bị từ chối | Quyền đọc không đi theo quyền ghi; có nguy cơ đọc nội dung ngoài trang và làm phiền người dùng | Không đọc lại; cho người dùng tự dán mẫu và chủ động thử lại khi họ muốn |
| Chỉ khóa nút, không có chốt busy trong callback | Lời gọi từ harness hoặc đường ứng dụng khác vẫn có thể chồng yêu cầu | Kiểm tra disposed/busy trước lệnh ghi; một instance chỉ có một ticket chờ |
| Abort listener nhưng finally vẫn bật nút của view đã gỡ | Abort không hủy Promise writeText; callback tiếp tục sau await | Tăng generation khi gỡ và kiểm tra isCurrent trong try, catch và finally |
| Bắt copy/cut/paste ở toàn tài liệu và lưu Event hoặc clipboardData | Mở rộng phạm vi quan sát ngoài bài; giữ tham chiếu hoặc nội dung không cần thiết | Chỉ nghe editor của instance, ghi chuỗi metadata tối đa 10 dòng, abort đúng nhóm và không giữ payload |

## Bài thực hành

### Bài 1. Phân biệt ba lời khẳng định

Dùng một bản mới của phòng thử. Viết ba câu phản hồi cho ba thời điểm: vừa chọn toàn bộ mẫu bằng nút thủ công; Promise của nút API vừa fulfilled; vừa nhận paste nhưng chưa đọc kết quả input. Mỗi câu phải đúng với bằng chứng hiện có và không khẳng định thêm kết quả ở ứng dụng khác.

Đầu ra là ba câu và giải thích câu nào được phép dùng từ “đã ghi”, câu nào chỉ được nói “đã chọn” hoặc “đã nhận tín hiệu”. Không cần thay đổi clipboard thật để giải phần suy luận này.

### Bài 2. Thống kê sau thay vùng chọn

Dùng fixture với `editor.value` ban đầu là `ABCD`. Ca A là Sao chép vùng `BC` mà không thay nội dung; ca B độc lập là Cắt vùng `BC`; ca C độc lập là dán `xy` lên vùng `BC`.

Đầu ra cần nêu giá trị sau mỗi ca native hoàn tất và số đơn vị UTF-16 tương ứng. Chỉ rõ vì sao một phép “độ dài cũ cộng độ dài text được dán” không phải lời giải tổng quát. Không cộng dồn ba ca.

### Bài 3. Kiểm chứng quyền cập nhật muộn

Trong harness của riêng ví dụ, thay dịch vụ ghi bằng một hàm ghi nhận tham số và trả Promise do bài thử giữ resolver/rejector. Không gọi clipboard thật. Khởi động một lần ghi, thử gọi lại khi busy, rồi dispose trước khi giải quyết Promise.

Đầu ra cần chứng minh: dịch vụ chỉ được gọi một lần với đúng hằng mẫu; sau resolve hoặc reject độc lập, thông báo kết thúc không đổi và các nút vẫn bị khóa. Kiểm tra cả `finally`, không chỉ nhánh thành công.

### Bài 4. Hai phòng thử không chia sẻ trạng thái nội bộ

Thiết kế hàm `mountClipboardLab(root)` dựa trên mẫu, với hai root khác nhau và hai instance độc lập. Mỗi root có câu mẫu, trạng thái busy, log và đường dispose riêng. Dùng dịch vụ ghi giả để kiểm thử thay vì tạo nhiều lần ghi thật.

Đầu ra là hợp đồng hàm và các ca chứng minh gỡ instance A không gỡ listener hoặc đóng băng thống kê của B. Đồng thời giải thích giới hạn: hai instance không có nghĩa có hai clipboard hệ thống riêng. Nếu sản phẩm muốn điều phối yêu cầu ghi giữa nhiều view, phải bổ sung một chủ sở hữu chung cho chính chính sách ấy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài 1. Khẳng định đúng với bằng chứng

1. Sau nút thủ công: “Đã chọn câu mẫu; hãy dùng lệnh Sao chép của thiết bị.” Focus và vùng chọn là kết quả duy nhất nút ấy tạo; nó chưa yêu cầu ghi.
2. Sau Promise fulfilled: “Đã hoàn tất yêu cầu ghi câu mẫu; bạn có thể tự dán để đối chiếu.” Đây là thời điểm được nói đã ghi theo hợp đồng lần gọi, không phải bằng chứng clipboard sẽ giữ nguyên mãi hoặc ứng dụng khác đã nhận.
3. Trong paste: “Đã nhận tín hiệu Dán tại vùng thử; thống kê sẽ đọc từ giá trị sau chỉnh sửa.” Không báo “đã chèn toàn bộ câu mẫu”, vì còn phải xét kết quả native, vùng chọn và giới hạn nhập.

Một thông báo chung “Thành công” cho cả ba thời điểm là không đủ: nó giấu sự khác nhau giữa chọn, ghi và sửa ô.

### Đáp án bài 2. Ba ca không cộng dồn

| Ca độc lập, cùng khởi đầu ABCD | Giá trị sau native hoàn tất | Số đơn vị UTF-16 |
| --- | --- | --- |
| A: Copy BC, không chỉnh sửa | ABCD | 4 |
| B: Cut BC thành công | AD | 2 |
| C: Dán xy thay BC | AxyD | 4 |

Các ký tự của fixture đều là ASCII nên mỗi ký tự chiếm một đơn vị UTF-16. Ca C không dài 6: vùng chọn dài 2 bị thay bởi đoạn dài 2. Copy không sửa value nên không đòi input như điều kiện thành công của ca A. Với B/C, chỉ kết luận sau hành vi chỉnh sửa thực tế; một event tổng hợp không tạo ra các kết quả native này.

### Đáp án bài 3. Kiểm tra cả finally

Thực hiện hai lần chạy harness mới: một lần resolve, một lần reject. Dịch vụ giả ghi tham số vào mảng calls và trả một Promise còn chờ; không nối nó tới clipboard thật. Sau lời gọi đầu tiên, calls phải chứa đúng một chuỗi bằng SAMPLE, busy=true và copy/select bị khóa. Gọi lại callback khi chưa giải quyết Promise: calls vẫn dài 1, không tạo ticket mới.

Tiếp theo gọi dispose, chụp nội dung copy-status và trạng thái bốn nút. Resolve hoặc reject Promise đang chờ rồi chờ cho continuation và finally chạy. Nội dung đã chụp phải không đổi; bốn nút vẫn disabled, aria-busy vẫn false như dispose đã đặt, trace vẫn là thông báo gỡ. Lý do là disposed đã true và generation đã tăng, làm isCurrent(ticket) sai ở cả nhánh kết quả lẫn finally.

Thêm một ca đối chứng chưa dispose: resolve cho phép báo hoàn tất rồi mở copy/select; reject báo không hoàn tất rồi cũng mở lại, không tự retry và không xóa editor. Ca đối chứng chứng minh việc nút khóa vĩnh viễn không phải một lỗi khiến cả bộ thử vô tình “đạt”. Harness này chỉ xác nhận logic chủ sở hữu và số lệnh, không xác nhận trình duyệt đã cấp quyền.

### Đáp án bài 4. Hợp đồng mount và bằng chứng độc lập

Một hợp đồng phù hợp là mountClipboardLab(root) trả về hàm dispose gọi lặp an toàn. Các selector là tương đối với root; mỗi lần mount tạo AbortController, rows, busy, generation và disposed riêng. Bản nhiều instance phải dùng data-role hoặc ID duy nhất cho từng root, không nhân đôi các ID của HTML gốc trên cùng document. Trong harness, cung cấp dịch vụ ghi giả qua một adapter cấu hình của lần mount; không thay hành vi clipboard của cả trang đang dùng thật.

Các ca đầu ra tối thiểu:

1. Mount A và B trên hai vùng khác nhau. A đang chờ ghi không ngăn nút B theo chính sách busy riêng; lời gọi của từng adapter nhận đúng mẫu đã công bố của vùng đó.
2. Dispose A rồi phát input thử tại editor B sau khi đặt giá trị học tập: thống kê B vẫn đổi; thống kê A giữ nguyên. Đăng ký của B không dùng signal A nên không bị abort cùng A.
3. Giải quyết Promise cũ của A sau dispose: UI A không đổi; Promise của B vẫn được xử lý theo ticket B. Chụp trạng thái rồi gọi dispose A lần hai: không thêm lệnh ghi hay thay nút B.
4. Metadata của A/B có giới hạn riêng; gỡ A chỉ xóa lịch sử A. Không lưu Event hoặc văn bản nhập vào một mảng dùng chung.

Giới hạn hệ thống vẫn còn: hai adapter hoặc hai instance không tạo hai clipboard thật. Nếu sản phẩm cần một hàng đợi ghi dùng chung, đó là chính sách của một chủ sở hữu cấp cao hơn; không suy nó từ việc một closure riêng không bận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao writeText thành công không chứng minh người dùng đã dán, và vì sao bước chọn mẫu chưa được báo “đã ghi”?
2. Secure context và phương thức tồn tại còn thiếu điều gì để kết luận một yêu cầu ghi sẽ hoàn tất?
3. Vì sao cùng một paste có thể cho số liệu khác nhau tại callback paste và tại callback input?
4. Tại sao đọc clipboard để xác minh ghi không phải bước kiểm tra mặc định phù hợp ở phòng thử này?
5. AbortController đã thu hồi listener thì vì sao vẫn cần ticket ở catch và finally?
6. Dispatch một ClipboardEvent trong harness chứng minh được gì, và không chứng minh được gì về nền tảng?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Ghi và dán là hai thao tác khác nhau. Fulfilled xác nhận lần ghi theo hợp đồng API, còn select chỉ tạo vùng chọn; cả hai không xác nhận một ứng dụng nhận đã chèn văn bản.
2. Cần lần gọi được trình duyệt và chính sách hiện tại cho phép rồi thực sự hoàn tất. Kiểm tra ngữ cảnh/khả năng chỉ cho phép thử; phải xử lý reject và giữ đường thủ công thay vì coi feature detection là cấp quyền.
3. Paste là tín hiệu trước kết quả chỉnh sửa native mà handler đang quan sát; input đọc trạng thái sau một lần sửa. Vùng chọn, giới hạn nhập và khả năng chỉnh sửa quyết định kết quả, không chỉ tên event.
4. Nó mở một nhu cầu đọc tài nguyên dùng chung, không đi kèm tự động với quyền ghi và có thể chạm nội dung ngoài bài. Phòng thử không cần nội dung clipboard cũ; người dùng có thể chủ động tự dán câu mẫu khi muốn đối chiếu.
5. Thu hồi đăng ký không thu hồi continuation của Promise đã bắt đầu. catch có thể báo lỗi cũ và finally có thể bật nút sau dispose; cùng chốt isCurrent chặn cả hai, không chỉ chặn thông báo thành công.
6. Nó kiểm tra listener, phạm vi log và việc mã quan sát không hủy mặc định. Nó không chạy lệnh clipboard native, không chứng minh quyền/activation, nội dung clipboard hệ thống hay chỉnh sửa thật đã xảy ra. Các kết luận ấy cần thử nền tảng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Nút API ghi đúng hằng mẫu đã công bố, không ghi editor, vùng chọn khác hoặc nội dung clipboard cũ.
- [ ] Không có phương thức đọc clipboard, vòng hỏi quyền lặp, network hoặc lưu trữ dữ liệu trong mã mẫu.
- [ ] Kiểm tra secure context/phương thức chỉ được mô tả là điều kiện thử, không phải quyền đã cấp.
- [ ] Chỉ báo hoàn tất sau Promise fulfilled; NotAllowedError và lỗi khác đều có hướng dẫn thủ công.
- [ ] Bấm Chọn mẫu chỉ đổi focus/vùng chọn theo yêu cầu và không báo đã ghi.
- [ ] Copy/cut/paste được nghe tại editor của instance, không chặn mặc định hoặc phím tắt toàn trang.
- [ ] Ca ABCD chọn BC có kết quả độc lập đúng: copy giữ 4, cut còn 2, dán xy vẫn dài 4.
- [ ] Nút xóa tự cập nhật thống kê sau gán value; không phụ thuộc input tổng hợp.
- [ ] Gọi lại khi busy không tạo lệnh ghi thứ hai; kết quả late resolve và late reject sau dispose đều không sửa UI.
- [ ] Dispose thu hồi đúng tám đăng ký, khóa bốn nút và không hứa hủy/hoàn tác yêu cầu ghi đã gửi.
- [ ] Log chỉ có tối đa 10 chuỗi metadata; không giữ Event, clipboardData hay bản sao văn bản.
- [ ] Phân biệt rõ ca mock đã kiểm tra với ca trình duyệt/clipboard thật chưa kiểm thử; native selection/editing còn dùng được sau gỡ.

## Kết luận

Chọn đường native cho vùng chọn và nhập liệu khi không có yêu cầu thay thế thật sự. Dùng một nút riêng cho yêu cầu ghi rõ ràng, xử lý Promise đúng và giữ đường thủ công khi API không dùng được. Đọc kết quả sửa từ giá trị hiện tại của ô, không suy từ số event hay phím nhấn.

Cuối cùng, quyền đọc, quyền ghi, kết quả chỉnh sửa và vòng đời giao diện là những hợp đồng riêng. Một mẫu nhỏ vẫn cần gọi tên đúng từng hợp đồng để người dùng không mất kiểm soát clipboard và người viết không báo thành công sớm hơn bằng chứng.

## Tài liệu tham khảo

- [W3C: Clipboard API and events](https://www.w3.org/TR/clipboard-apis/): đặc tả đang phát triển cho các hành động clipboard và API bất đồng bộ; phân biệt mô hình chuẩn với mức triển khai thực tế.
- [MDN: Clipboard API](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard_API): tổng quan, ràng buộc bảo mật và khác biệt triển khai cần đối chiếu khi hỗ trợ nhiều trình duyệt.
- [MDN: Clipboard.writeText()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/writeText): hợp đồng Promise, tham số văn bản, secure context và lỗi ghi không được phép.
- [MDN: copy event](https://developer.mozilla.org/en-US/docs/Web/API/Element/copy_event), [cut event](https://developer.mozilla.org/en-US/docs/Web/API/Element/cut_event) và [paste event](https://developer.mozilla.org/en-US/docs/Web/API/Element/paste_event): ý nghĩa hành động, mặc định và giới hạn của event tổng hợp.
- [MDN: ClipboardEvent.clipboardData](https://developer.mozilla.org/en-US/docs/Web/API/ClipboardEvent/clipboardData): phạm vi dữ liệu của một clipboard event, không phải cơ chế đọc tùy ý.
- [MDN: input event](https://developer.mozilla.org/en-US/docs/Web/API/Element/input_event) và [beforeinput event](https://developer.mozilla.org/en-US/docs/Web/API/Element/beforeinput_event): quan sát kết quả sửa và giới hạn của việc can thiệp trước sửa.
- [MDN: Window.isSecureContext](https://developer.mozilla.org/en-US/docs/Web/API/Window/isSecureContext): đọc trạng thái ngữ cảnh đáng tin cậy của trang đang chạy.
- [MDN: clipboard-write Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/clipboard-write): một nguồn chẩn đoán giới hạn trong ngữ cảnh nhúng, có lưu ý về hỗ trợ và tính chuẩn hóa.
- [HTML Standard: text control selections](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#textFieldSelection) và [MDN: textarea.select()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLTextAreaElement/select): chọn văn bản để người dùng tự thực hiện đường Sao chép native.
