# Lấy tệp từ input và thao tác kéo thả

> **Trọng tâm bài học:** Nhận tệp từ input hoặc thao tác thả qua cùng một hợp đồng kiểm tra, rồi chỉ đọc trước khi người dùng yêu cầu. **Nguyên tắc cốt lõi:** Quyền có tham chiếu File, quyền đọc nội dung và quyền công bố kết quả là ba quyết định riêng; metadata không thay thế kiểm tra giới hạn và kết quả cũ không được sửa lựa chọn mới.

## Mục tiêu học tập

- Chụp mảng File từ input.files hoặc DataTransfer.files ngay tại thời điểm handler còn được phép lấy dữ kiện.
- Phân biệt tham chiếu File, danh sách FileList, metadata byte và nội dung văn bản đã đọc.
- Áp dụng chung giới hạn 1–3 tệp, 4.096 byte mỗi tệp và 8.192 byte cả lô cho input, drop và mẫu tổng hợp.
- Thiết kế đường chọn không kéo bằng input có nhãn, không thay nó bằng một vùng thả giả nút.
- Kiểm chứng lựa chọn mới, lô sai, clear và dispose đều ngăn kết quả cũ công bố hoặc đọc tiếp tệp cũ.
- Báo cáo riêng kiểm thử File/controller/shim và những hành vi picker, drag-and-drop, bàn phím, công nghệ hỗ trợ chưa thử.

Một trang ghi chú cần cho người học chọn vài tệp văn bản nhỏ, xem tên và kích thước, rồi chủ động bấm đọc trước. Có hai đường vào thuận tiện: hộp chọn tệp của trình duyệt và vùng thả tệp. Hai đường này phải đi vào **cùng một hợp đồng kiểm tra**, thay vì để kéo thả trở thành một cách bỏ qua giới hạn của hộp chọn.

Bài này xây dựng một trang HTML chạy tại chỗ. Trang không gửi tệp đi đâu, không lưu bền vững, không duyệt thư mục, không thực thi nội dung và không tạo URL tải xuống. Chọn tệp chỉ lấy metadata; nút **Đọc trước** mới đọc nội dung của những tệp đã được chấp nhận. Nếu không muốn dùng tệp trên máy, bạn có thể thử toàn bộ logic chính bằng các đối tượng `File` nhỏ do chính trang tạo trong bộ nhớ.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết sự kiện DOM, mảng, Promise và async/await. Trang ghi chú chỉ xử lý lô nhỏ do người học chủ động đưa vào; không phải một trình quản lý tệp hay một công cụ duyệt ổ đĩa.

Kết quả mong muốn không phải là một trình quản lý tệp. Đó là một đường đi nhỏ, giải thích được: **người dùng đưa tệp vào → chụp danh sách → kiểm tra cả lô → hiện metadata → đọc theo yêu cầu → chỉ công bố kết quả còn thuộc lựa chọn hiện tại**.

## 2. File là một giá trị được trao cho trang, không phải đường dẫn để dò máy

### 2.1. Những giá trị cần đọc

`File` kế thừa `Blob`. Với bài này, các thuộc tính hữu ích là:

| Thuộc tính | Ý nghĩa sử dụng trong bài | Điều không được suy ra |
| --- | --- | --- |
| `name` | Tên hiển thị cho người chọn nhận ra tệp | Không phải một đường dẫn để đọc tệp khác |
| `size` | Số byte, dùng trước khi đọc | Không phải số ký tự tiếng Việt |
| `type` | Nhãn MIME, có thể rỗng | Không phải chứng nhận nội dung |
| `lastModified` | Metadata thời gian nếu cần trình bày | Không phải định danh duy nhất hay chữ ký nội dung |

Tên và nội dung vẫn là dữ liệu. Renderer dùng `textContent`, không ghép chúng vào `innerHTML`. Bài không cần hiển thị thời gian sửa cuối hay đường dẫn, nên không thu thập thêm những dữ kiện ấy trong mô hình công bố ra giao diện.

Theo File API, `name` của tệp lấy từ hệ thống không bao gồm thông tin đường dẫn; `size` thuộc giao diện Blob. Việc có một tham chiếu File cũng không bảo đảm mọi lần đọc sau đó đều thành công. Nguồn có thể không còn đọc được khi thao tác bắt đầu. [File API: File và Blob](https://w3c.github.io/FileAPI/#file-section)

### 2.2. Đừng dùng value để tìm nội dung tệp

Với input chọn tệp, đọc `files` để lấy đối tượng. `value` không phải API nội dung:

```javascript
const picker = document.querySelector("#picker");
const selected = Array.from(picker.files ?? []);

for (const file of selected) {
  console.log(file.name, file.size);
}
```

Đoạn này chỉ minh họa cách lấy metadata; demo hoàn chỉnh bên dưới không ghi tên tệp thật vào Console.

Chuỗi có dạng `C:\fakepath\...` là hành vi tương thích lịch sử, không phải một đường dẫn thật mà ứng dụng nên cắt ra rồi dùng. Gán một đường dẫn không rỗng vào `input.value` cũng không phải cách chọn tệp từ ổ đĩa. Gán chuỗi rỗng có thể xóa lựa chọn của control. [HTML: API value và files của input](https://html.spec.whatwg.org/multipage/input.html#dom-input-value-filename)

### 2.3. Snapshot mảng không phải sao chép toàn bộ byte

`FileList` không phải mảng để tùy ý `push` hay `splice`. Dùng `Array.from` tạo một mảng ứng dụng sở hữu:

```javascript
const snapshot = Array.from(picker.files ?? []);
picker.value = "";
// snapshot vẫn giữ các tham chiếu File đã lấy.
// Mảng mới không có nghĩa toàn bộ nội dung đã được đọc.
```

Trong chương trình thật, kiểm tra số phần tử trước khi sao chép nếu bạn đã đặt giới hạn lô. Lưu mảng riêng còn làm rõ điều nào thuộc lựa chọn đã chấp nhận, điều nào chỉ là trạng thái hiện tại của input.

Nếu lô có hai phần tử cùng tên, kích thước và thời gian, không tự suy chúng là cùng tệp. Demo giữ nguyên thứ tự và các phần tử người dùng đã đưa vào. Mã dòng của giao diện được tạo từ thế hệ lựa chọn và chỉ số, không dùng tên tệp làm khóa duy nhất.

## 3. Hai đường vào, một điểm kiểm tra

### 3.1. Input gốc là đường đi chính

```html
<label for="picker">Chọn tối đa ba tệp ghi chú .txt</label>
<input
  id="picker"
  type="file"
  accept=".txt,text/plain"
  multiple
  aria-describedby="rules privacy"
>
```

`multiple` cho phép nhiều tệp. `accept` là gợi ý cho bộ chọn, không thay bộ kiểm tra của ứng dụng. Bài vẫn kiểm tra lại tên, nhãn MIME, số lượng và byte cho mọi nguồn. Một tệp được đưa vào qua drop không tự chịu gợi ý `accept` của input.

Tách “không chấp nhận cho bài tập này” khỏi “tệp nguy hiểm”. Một tệp CSV bình thường vẫn bị bài từ chối vì hợp đồng của bài chỉ nhận ghi chú TXT. Đó là quyết định phạm vi, không phải một bộ phát hiện mã độc. [HTML: File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file))

### 3.2. Vùng thả chỉ nhận dữ kiện trong drop

Trong `dragenter` và `dragover`, trang chủ yếu quyết định có nhận kiểu thao tác đó không và cung cấp phản hồi. Không dựa vào việc đọc được nội dung tệp trong các sự kiện ấy. Kho dữ liệu kéo thả có các chế độ truy cập; `DataTransfer.files` có thể rỗng khi dữ liệu đang được bảo vệ.

Tại `drop`, chụp danh sách ngay trong handler đồng bộ. Đừng giữ đối tượng sự kiện rồi chờ một Promise trước khi mới lấy tệp:

```javascript
dropZone.addEventListener("drop", (event) => {
  const transfer = event.dataTransfer;
  if (!transfer || !Array.from(transfer.types).includes("Files")) return;

  event.preventDefault();
  const files = Array.from(transfer.files);
  // Từ đây làm việc bằng files, không giữ transfer để đọc về sau.
});
```

Ví dụ rút gọn này chưa có giới hạn số lượng và chưa hoàn chỉnh phần dragover. Toàn bộ xử lý nằm trong demo.

Hủy hành vi mặc định bằng `preventDefault()` ở sự kiện được nhận giúp tránh điều hướng mặc định khi thả tệp. `dropEffect = "copy"` chỉ là tín hiệu phản hồi thao tác, không tạo bản sao trên ổ đĩa và không xác nhận rằng nội dung sẽ được chấp nhận. [HTML: Drag data store và DataTransfer](https://html.spec.whatwg.org/multipage/dnd.html#the-drag-data-store)

### 3.3. Không cần biến drop zone thành nút giả

Người không kéo thả vẫn dùng input gốc. Vùng thả trong bài không bắt phím Enter, không giả lập nút và không tự mở hộp chọn khi bị focus. Nó chỉ là một vùng bổ sung có hướng dẫn.

Đây là một lựa chọn thiết kế giảm số hành vi phải tái tạo. Không nên nói “có kéo thả nên đã dễ tiếp cận”. Cần kiểm tra đường đi không kéo, nhãn, trạng thái, focus và công nghệ hỗ trợ trên trình duyệt mục tiêu. Hướng dẫn WAI về thao tác kéo nhấn mạnh việc có cách thao tác đơn giản thay thế; tài liệu giải thích không tự chứng minh một demo đạt WCAG. [WAI: Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)

## 4. Hợp đồng của phòng thử ghi chú

Các con số dưới đây là chính sách cố ý nhỏ của bài, không phải giới hạn nền tảng:

| Quy tắc | Giá trị |
| --- | --- |
| Số tệp trong một lô | Từ 1 đến 3 |
| Kích thước mỗi tệp | Tối đa 4.096 byte |
| Tổng kích thước lô | Tối đa 8.192 byte |
| Tên | Không rỗng, tối đa 120 đơn vị mã UTF-16, kết thúc bằng .txt không phân biệt hoa thường |
| Nhãn MIME | Chấp nhận rỗng hoặc chính xác text/plain |
| Tệp rỗng | Chấp nhận, hiển thị là tệp rỗng khi đọc |
| Đọc | Tuần tự trong từng lô; một lượt có quyền công bố cho lựa chọn hiện tại |
| Xem trước | Tối đa 160 Unicode code point mỗi tệp |
| Lựa chọn lô mới | Thay cả lô; không tự cộng dồn |
| Có một tệp không đạt | Từ chối toàn lô, không đọc tệp nào |
| Không có tệp/cancel | Giữ mô hình ứng dụng; chỉ nút Bỏ lựa chọn mới xóa rõ ràng |

Hai mức “120 đơn vị mã” và “160 code point” khác nhau. `String.length` đếm đơn vị mã UTF-16; `Array.from(text)` duyệt code point. Cách thứ hai tránh cắt đôi một cặp surrogate, nhưng chưa phải phân đoạn grapheme cho mọi tổ hợp dấu hay emoji. Bài không nhận là đã cắt đúng mọi ký tự người dùng cảm nhận.

Nhãn MIME rỗng không tự làm một TXT hợp lệ thành lỗi. Ngược lại, một đuôi TXT không khiến nhãn MIME mâu thuẫn được bỏ qua. Cả hai chỉ là bộ lọc phạm vi trước đọc, không phải xác minh định dạng đáng tin cho mọi mục đích.

Giới hạn byte được kiểm tra trước `text()`. Sau khi đã nhận tệp tối đa 4.096 byte, bài đọc toàn tệp nhỏ rồi cắt phần trình bày. `slice` trên chuỗi sau đọc không phải cơ chế giới hạn đọc cho tệp lớn.

Nếu sau này đổi sang xử lý tệp lớn, thiết kế lại đường đọc, ngân sách và hủy. Không chỉ thay con số rồi giữ nguyên mọi lời hứa của ví dụ này.

Ví dụ dùng `Blob.text()` để giải mã UTF-8; chỉ thử với ghi chú UTF-8 vô hại hoặc File tổng hợp. Một lần đọc fulfilled không chứng minh byte gốc là UTF-8 hợp lệ, vì giải mã có thể tạo ký tự thay thế. Bài không cung cấp bộ dò bảng mã hoặc validator encoding.

### Luồng quyết định từ lựa chọn tới công bố

Sơ đồ mô tả policy và controller của phòng thử, không thay mô hình quyền của trình duyệt. Lô rỗng/cancel giữ trạng thái hiện tại; lô không rỗng nhưng sai hợp đồng lại thu hồi lựa chọn cũ.

```mermaid
flowchart TD
  A["Input change hoặc file drop"] --> B["Chụp danh sách ngay trong handler"]
  B --> C{"Có tệp mới?"}
  C -->|Không| D["Giữ mô hình hiện tại; chỉ thông báo"]
  C -->|Có| E{"Đúng số lượng, tên, MIME và byte?"}
  E -->|Không| F["Tăng epoch; bỏ lô cũ; hiện invalid"]
  E -->|Có| G["Tăng epoch; giữ mảng File; hiện metadata"]
  G --> H["Người dùng bấm Đọc trước"]
  H --> I{"Controller sống và epoch còn khớp?"}
  I -->|Không| J["Dừng công bố và không đọc tệp kế"]
  I -->|Có| K["Đọc một tệp nhỏ qua reader"]
  K --> L{"Reader trả chuỗi hay lỗi?"}
  L -->|Chuỗi| M["Tạo preview code point có giới hạn"]
  L -->|Lỗi| N["Tạo kết quả failed riêng cho tệp"]
  M --> O{"Epoch vẫn thuộc lựa chọn này?"}
  N --> O
  O -->|Không| J
  O -->|Có| P["Công bố kết quả riêng của dòng"]
  P --> Q{"Còn tệp trong lô?"}
  Q -->|Có| I
  Q -->|Không| R["Done; không đồng nghĩa mọi tệp đều đọc được"]
```

## 5. Ví dụ hoàn chỉnh: chọn hoặc thả, kiểm tra rồi đọc trước

**Hành trình nghiệm thu đầu-cuối:** chọn mẫu Hai tệp hợp lệ rồi Dùng tệp mẫu: trạng thái ready, hai dòng theo thứ tự dom.txt/forms.txt, tổng 17 byte và chưa có preview. Bấm Đọc trước: trạng thái done, lần lượt có DOM xuống dòng Events và Forms; chọn mẫu MIME ngoài hợp đồng thì chuyển invalid, không đọc và không giữ preview cũ. Nhánh reader từ chối được kiểm tra riêng bằng hàm ở mục 8; nhánh chọn lô mới khi đang đọc được kiểm tra bằng Promise điều khiển ở mục 7.

Lưu toàn bộ đoạn sau thành một tệp HTML của riêng bạn rồi mở bằng trình duyệt có `File` và `Blob.text()`. Không cần máy chủ, thư viện, tài khoản hay kết nối mạng.

Trang có tám bộ tệp mẫu trong bộ nhớ. Nút Dùng tệp mẫu đưa đối tượng File trực tiếp vào controller; **nó không kiểm chứng hộp chọn hay DataTransfer gốc**. Với đường input/drop, chỉ dùng các tệp TXT nhỏ không chứa thông tin nhạy cảm mà chính bạn chủ động chọn hoặc thả.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; img-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'">
  <title>Bàn chọn ghi chú cục bộ</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 58rem;
      margin: 2rem auto; padding: 0 1rem; color: #182335; background: #fff; }
    input, select, button { font: inherit; max-width: 100%; }
    button, select { padding: .4rem .65rem; margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #164ed8; outline-offset: 3px; }
    #drop { border: 2px dashed #526277; padding: 1rem; margin: 1rem 0; }
    #drop[data-hover="true"] { border-style: solid; background: #edf3ff; }
    #status { font-weight: 650; }
    #notice { min-height: 1.6em; }
    #list { padding-left: 1.6rem; }
    #list li { padding: .6rem 0; border-bottom: 1px solid #bbb; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: .7rem; background: #f1f4f8; }
    .row-meta { color: #354357; }
    .help { font-size: .95rem; }
  </style>
</head>
<body>
  <h1>Bàn chọn ghi chú cục bộ</h1>
  <p id="privacy">Không gửi, không lưu bền vững. Chọn chỉ xem metadata.
    Bấm Đọc trước mới đọc nội dung của lô được chấp nhận.</p>
  <p id="rules">Nhận 1–3 tệp .txt, tối đa 4.096 byte mỗi tệp và
    8.192 byte cả lô. MIME rỗng hoặc text/plain. Lô mới thay lô cũ.</p>

  <label for="picker">Chọn tệp ghi chú</label>
  <input id="picker" type="file" accept=".txt,text/plain" multiple
         aria-describedby="rules privacy">

  <div id="drop" data-hover="false" aria-describedby="rules">
    <strong>Hoặc thả tệp vào vùng này</strong>
    <p class="help">Không kéo được? Dùng control Chọn tệp ghi chú ở trên.
      Chỉ nhận tệp thường, không duyệt thư mục hoặc đọc liên kết thả vào.</p>
  </div>

  <section aria-labelledby="demo-title">
    <h2 id="demo-title">Tệp mẫu trong bộ nhớ</h2>
    <label for="sample">Bộ dữ kiện</label>
    <select id="sample">
      <option value="one">Một tệp hợp lệ</option>
      <option value="two">Hai tệp hợp lệ</option>
      <option value="empty">Tệp TXT rỗng</option>
      <option value="extension">Đuôi ngoài hợp đồng</option>
      <option value="mime">Nhãn MIME ngoài hợp đồng</option>
      <option value="size">Một tệp quá lớn</option>
      <option value="total">Tổng lô quá lớn</option>
      <option value="count">Bốn tệp</option>
    </select>
    <button id="use-sample" type="button">Dùng tệp mẫu</button>
    <p class="help">Các mẫu là File tổng hợp, không lấy từ máy và
      không gán vào input.files.</p>
  </section>

  <div>
    <button id="read" type="button" disabled>Đọc trước</button>
    <button id="clear" type="button" disabled>Bỏ lựa chọn</button>
    <button id="test" type="button">Tự kiểm logic với File tổng hợp</button>
  </div>
  <p id="status" role="status" aria-live="polite">Chưa chọn lô nào.</p>
  <p id="notice"></p>
  <ol id="list" aria-busy="false"></ol>

<script>
"use strict";

const POLICY = Object.freeze({
  maxFiles: 3,
  maxFileBytes: 4096,
  maxTotalBytes: 8192,
  maxNameUnits: 120,
  previewPoints: 160
});

const MESSAGES = Object.freeze({
  COUNT: "Lô phải có từ 1 đến 3 tệp.",
  FILE: "Lô có phần tử không phải File.",
  NAME: "Tên tệp ngoài hợp đồng TXT của bài.",
  MIME: "Nhãn MIME ngoài hợp đồng văn bản của bài.",
  SIZE: "Có tệp vượt 4.096 byte.",
  TOTAL: "Tổng lô vượt 8.192 byte.",
  UNKNOWN: "Không nhận được lô tệp hợp lệ."
});

function snapshotFileList(list) {
  if (!list || list.length === 0) return [];
  if (!Number.isInteger(list.length) ||
      list.length < 0 || list.length > POLICY.maxFiles) {
    const error = new Error("COUNT");
    error.code = "COUNT";
    throw error;
  }
  return Array.from(list);
}

function checkFiles(files) {
  if (!Array.isArray(files) ||
      files.length < 1 || files.length > POLICY.maxFiles) {
    return { ok: false, code: "COUNT" };
  }

  let total = 0;
  for (const file of files) {
    if (!(file instanceof File)) return { ok: false, code: "FILE" };
    if (!file.name || file.name.length > POLICY.maxNameUnits ||
        !file.name.toLowerCase().endsWith(".txt")) {
      return { ok: false, code: "NAME" };
    }
    if (file.type !== "" && file.type !== "text/plain") {
      return { ok: false, code: "MIME" };
    }
    if (file.size > POLICY.maxFileBytes) {
      return { ok: false, code: "SIZE" };
    }
    total += file.size;
    if (total > POLICY.maxTotalBytes) {
      return { ok: false, code: "TOTAL" };
    }
  }
  return { ok: true, total };
}

function makePreview(text) {
  if (typeof text !== "string") throw new TypeError("READ_RESULT");
  const points = Array.from(text);
  return Object.freeze({
    text: points.slice(0, POLICY.previewPoints).join(""),
    truncated: points.length > POLICY.previewPoints,
    empty: points.length === 0
  });
}

function freezeState(state) {
  return Object.freeze({
    ...state,
    rows: Object.freeze(state.rows.map((row) => Object.freeze({ ...row })))
  });
}

function createController({
  readText = (file) => file.text(),
  onState = () => {}
} = {}) {
  let epoch = 0;
  let live = true;
  let files = [];
  let state = freezeState({
    kind: "empty", source: "", total: 0, code: "", rows: []
  });

  function publish(next) {
    state = freezeState(next);
    onState(state);
  }

  function current(mine) {
    return live && mine === epoch;
  }

  function rejectBatch(code) {
    if (!live) return false;
    epoch += 1;
    files = [];
    publish({
      kind: "invalid", source: "", total: 0,
      code: Object.hasOwn(MESSAGES, code) ? code : "UNKNOWN", rows: []
    });
    return false;
  }

  function select(candidates, source) {
    if (!live) return false;
    if (Array.isArray(candidates) && candidates.length === 0) return false;

    const checked = checkFiles(candidates);
    if (!checked.ok) return rejectBatch(checked.code);

    epoch += 1;
    files = candidates.slice();
    publish({
      kind: "ready",
      source,
      total: checked.total,
      code: "",
      rows: files.map((file, index) => ({
        id: String(epoch) + ":" + String(index),
        name: file.name,
        size: file.size,
        type: file.type,
        status: "waiting",
        text: "",
        truncated: false,
        empty: false
      }))
    });
    return true;
  }

  async function preview() {
    if (!live || files.length === 0 || state.kind === "reading") return false;
    const mine = epoch;
    const batch = files.slice();
    let rows = state.rows.map((row) => ({
      ...row, status: "waiting", text: "", truncated: false, empty: false
    }));
    publish({ ...state, kind: "reading", rows });

    for (let index = 0; index < batch.length; index += 1) {
      if (!current(mine)) return false;
      let outcome;
      try {
        outcome = { status: "read", ...makePreview(await readText(batch[index])) };
      } catch {
        outcome = {
          status: "failed", text: "", truncated: false, empty: false
        };
      }

      if (!current(mine)) return false;
      rows = rows.map((row, i) => i === index ? { ...row, ...outcome } : row);
      // Lỗi render không bị gộp vào catch của thao tác đọc.
      publish({ ...state, kind: "reading", rows });
    }

    if (!current(mine)) return false;
    publish({ ...state, kind: "done", rows });
    return true;
  }

  function clear() {
    if (!live) return;
    epoch += 1;
    files = [];
    publish({ kind: "empty", source: "", total: 0, code: "", rows: [] });
  }

  function dispose() {
    if (!live) return;
    clear();
    live = false;
  }

  return Object.freeze({
    select, rejectBatch, preview, clear, dispose,
    getState: () => state
  });
}

function makeSamples(key) {
  const file = (text, name, type = "text/plain") =>
    new File([text], name, { type, lastModified: 0 });
  const a = () => file("DOM\nEvents\n", "dom.txt");
  const b = () => file("Forms\n", "forms.txt");
  const samples = {
    one: () => [a()],
    two: () => [a(), b()],
    empty: () => [file("", "rong.txt", "")],
    extension: () => [file("DOM", "ghi-chu.csv")],
    mime: () => [file("DOM", "ghi-chu.txt", "image/png")],
    size: () => [file("x".repeat(4097), "qua-lon.txt")],
    total: () => [1, 2, 3].map((i) =>
      file("x".repeat(3072), "phan-" + i + ".txt")),
    count: () => [1, 2, 3, 4].map((i) =>
      file("x", "muc-" + i + ".txt"))
  };
  if (!Object.hasOwn(samples, key)) throw new Error("UNKNOWN_SAMPLE");
  return samples[key]();
}

function hasFiles(transfer) {
  return Boolean(transfer &&
    (Array.from(transfer.types ?? []).includes("Files") ||
     transfer.files?.length > 0));
}

const picker = document.querySelector("#picker");
const dropZone = document.querySelector("#drop");
const sample = document.querySelector("#sample");
const useSample = document.querySelector("#use-sample");
const readButton = document.querySelector("#read");
const clearButton = document.querySelector("#clear");
const testButton = document.querySelector("#test");
const status = document.querySelector("#status");
const notice = document.querySelector("#notice");
const list = document.querySelector("#list");

function notify(text) {
  notice.textContent = text;
}

function render(state) {
  const descriptions = {
    empty: "Chưa chọn lô nào.",
    ready: "Đã nhận metadata; chưa đọc nội dung.",
    reading: "Đang đọc trước lô hiện tại.",
    done: "Đã xử lý đọc trước; xem kết quả riêng của từng tệp.",
    invalid: MESSAGES[state.code] ?? MESSAGES.UNKNOWN
  };
  status.textContent = descriptions[state.kind];
  readButton.disabled = !["ready", "done"].includes(state.kind);
  clearButton.disabled = state.kind === "empty";
  list.setAttribute("aria-busy", String(state.kind === "reading"));
  list.replaceChildren();

  state.rows.forEach((row) => {
    const item = document.createElement("li");
    const name = document.createElement("strong");
    name.textContent = row.name;
    const meta = document.createElement("p");
    meta.className = "row-meta";
    meta.textContent = row.size + " byte; MIME: " +
      (row.type || "(không có nhãn)") + "; " + row.status;
    item.append(name, meta);

    if (row.status === "read") {
      const preview = document.createElement("pre");
      preview.textContent = row.empty ? "(Tệp rỗng)" : row.text;
      item.append(preview);
      if (row.truncated) {
        const suffix = document.createElement("p");
        suffix.textContent = "Chỉ hiện " + POLICY.previewPoints +
          " code point đầu; không phải toàn bộ nội dung.";
        item.append(suffix);
      }
    }
    if (row.status === "failed") {
      const failure = document.createElement("p");
      failure.textContent = "Không đọc được tệp ở lượt này.";
      item.append(failure);
    }
    list.append(item);
  });
}

const controller = createController({ onState: render });
render(controller.getState());

function receiveList(fileList, source) {
  let snapshot;
  try {
    snapshot = snapshotFileList(fileList);
  } catch (error) {
    controller.rejectBatch(error.code);
    notify("Không có nội dung nào được đọc từ lô bị từ chối.");
    return;
  }
  if (snapshot.length === 0) {
    notify("Không nhận được tệp mới; mô hình ứng dụng được giữ nguyên.");
    return;
  }
  notify("");
  controller.select(snapshot, source);
}

picker.addEventListener("change", () => {
  receiveList(picker.files, "input");
  // Mô hình ứng dụng giữ File riêng; control sẵn sàng cho lần chọn sau.
  picker.value = "";
});
picker.addEventListener("cancel", () => {
  notify("Hộp chọn kết thúc mà không có lô mới được nhận.");
});

dropZone.addEventListener("dragenter", (event) => {
  if (!hasFiles(event.dataTransfer)) return;
  event.preventDefault();
  dropZone.dataset.hover = "true";
});
dropZone.addEventListener("dragover", (event) => {
  if (!hasFiles(event.dataTransfer)) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = "copy";
  dropZone.dataset.hover = "true";
});
dropZone.addEventListener("dragleave", (event) => {
  if (!event.relatedTarget || !dropZone.contains(event.relatedTarget)) {
    dropZone.dataset.hover = "false";
  }
});
dropZone.addEventListener("drop", (event) => {
  dropZone.dataset.hover = "false";
  if (!hasFiles(event.dataTransfer)) return;
  event.preventDefault();
  receiveList(event.dataTransfer.files, "drop");
});

// Riêng trang thử này ngăn điều hướng khi thả tệp ra ngoài vùng nhận.
// Không chặn drag/drop văn bản hoặc liên kết thông thường.
document.addEventListener("dragover", (event) => {
  if (hasFiles(event.dataTransfer)) event.preventDefault();
});
document.addEventListener("drop", (event) => {
  if (!hasFiles(event.dataTransfer) || dropZone.contains(event.target)) return;
  event.preventDefault();
  notify("Tệp thả ngoài vùng nhận không được lấy vào mô hình.");
});

useSample.addEventListener("click", () => {
  notify("");
  controller.select(makeSamples(sample.value), "demo");
});
readButton.addEventListener("click", async () => {
  notify("");
  try {
    await controller.preview();
  } catch {
    notify("Có lỗi giao diện cục bộ; không kết luận đây là lỗi đọc tệp.");
  }
});
clearButton.addEventListener("click", () => {
  controller.clear();
  picker.value = "";
  dropZone.dataset.hover = "false";
  notify("Đã bỏ tham chiếu của lô trong ứng dụng; không xóa tệp trên máy.");
});

async function runChecks() {
  let passed = 0;
  const check = (condition) => {
    if (!condition) throw new Error("CHECK_" + String(passed + 1));
    passed += 1;
  };
  const make = (text, name = "mau.txt", type = "text/plain") =>
    new File([text], name, { type, lastModified: 0 });

  check(checkFiles(makeSamples("one")).ok);
  check(checkFiles(makeSamples("two")).total === 17);
  check(checkFiles(makeSamples("empty")).total === 0);
  check(checkFiles(makeSamples("extension")).code === "NAME");
  check(checkFiles(makeSamples("mime")).code === "MIME");
  check(checkFiles(makeSamples("size")).code === "SIZE");
  check(checkFiles(makeSamples("total")).code === "TOTAL");
  check(checkFiles(makeSamples("count")).code === "COUNT");
  check(checkFiles([]).code === "COUNT");
  check(checkFiles([{}]).code === "FILE");
  check(checkFiles([make("x", "A.TXT", "")]).ok);
  check(checkFiles([make("x".repeat(4096))]).ok);
  check(checkFiles([make("x".repeat(4096)), make("x".repeat(4096))]).ok);
  check(checkFiles([
    make("x".repeat(4096)), make("x".repeat(4096)), make("x")
  ]).code === "TOTAL");
  check(checkFiles([make("x", "x".repeat(117) + ".txt")]).code === "NAME");
  check(makePreview("a".repeat(161)).truncated);
  check(makePreview("").empty);
  check(Array.from(makePreview("🙂".repeat(161)).text).length === 160);

  const single = make("DOM");
  const duplicate = createController();
  check(duplicate.select([single, single], "demo"));
  check(duplicate.getState().rows.length === 2);
  check(duplicate.getState().rows[0].id !== duplicate.getState().rows[1].id);

  let reads = 0;
  const local = createController({ readText: async (f) => {
    reads += 1;
    return f.text();
  } });
  local.select([single], "demo");
  check(reads === 0 && local.getState().kind === "ready");
  await local.preview();
  check(reads === 1 && local.getState().rows[0].text === "DOM");
  check(!local.select([], "input") && local.getState().kind === "done");

  let release;
  const stale = createController({
    readText: () => new Promise((resolve) => { release = resolve; })
  });
  stale.select([single], "demo");
  const pending = stale.preview();
  check(stale.getState().kind === "reading");
  check(await stale.preview() === false);
  stale.clear();
  release("ket qua cu");
  check(await pending === false && stale.getState().kind === "empty");

  const failed = createController({ readText: async () => {
    throw new Error("simulated unreadable source");
  } });
  failed.select([single], "demo");
  await failed.preview();
  check(failed.getState().rows[0].status === "failed");
  check(failed.getState().kind === "done");
  failed.dispose();
  check(!failed.select([single], "demo"));

  return { passed };
}

testButton.addEventListener("click", async () => {
  testButton.disabled = true;
  try {
    const result = await runChecks();
    notify("PASS " + result.passed +
      " điều kiện logic/File tổng hợp; không phải kiểm thử trình duyệt gốc.");
  } catch {
    notify("Có điều kiện tự kiểm chưa đạt; không suy ra lỗi tệp của người dùng.");
  } finally {
    testButton.disabled = false;
  }
});
</script>
</body>
</html>
```

### 5.1. Những quyết định đáng chú ý trong mã

**Cùng một cổng kiểm tra.** Input và drop đều dùng `receiveList` rồi `controller.select`. Nút dữ kiện mẫu đi thẳng vào `select` bằng mảng File tổng hợp, nhưng vẫn qua `checkFiles`. Không nguồn nào được miễn kiểm tra lô.

**Metadata trước, byte sau.** `select` không gọi `text()`. Các mẫu hợp lệ chỉ hiện tên, byte, MIME và trạng thái waiting. Đọc trước là một thao tác rõ ràng; nó không tự diễn ra khi con trỏ đi ngang vùng thả.

**Lô mới thay lô cũ.** Khi lô mới hợp lệ, `epoch` tăng và controller giữ bản sao mảng mới. Khi lô không hợp lệ, `rejectBatch` cũng tăng epoch, bỏ lô cũ và hiện invalid. Vì thế lỗi lựa chọn mới không xuất hiện cạnh nội dung cũ như thể hai thứ thuộc cùng một lô.

**Không đọc trước rồi mới chọn vài tệp.** Nếu lô có bốn tệp, adapter dừng trước `Array.from`. Nếu tổng byte quá mức, controller từ chối trước đọc. Với lô không hợp lệ, không có “tệp tốt được đọc lén rồi bỏ đi”.

**Bỏ lựa chọn không phải hủy vật lý.** `Blob.text()` không nhận signal trong ví dụ này. Khi người dùng bỏ hoặc thay lô, epoch làm kết quả cũ mất quyền công bố và chặn đọc tiếp những tệp cũ còn lại. Một lần đọc đã bắt đầu có thể vẫn hoàn tất; bài không nói rằng nó đã bị hủy ở hệ thống tệp.

**Một lỗi đọc không đánh sập cả lô đã chấp nhận.** Kiểm tra metadata là nguyên tử theo lô; đọc trước lại có kết quả theo từng tệp. Hai chính sách khác nhau là có chủ đích: trước đọc chưa có lý do nhận một lô sai giới hạn; sau đọc cần biết tệp nào đọc được, tệp nào không, mà không gán lỗi cho các tệp bên cạnh.

**Tách dữ liệu khỏi markup.** Nội dung ghi chú chỉ được đặt vào `pre.textContent`. Chọn một tệp văn bản có các ký hiệu HTML không biến nó thành giao diện hay script. Demo không có iframe, URL ảnh hay luồng thực thi nội dung tệp.

**CSP không thay việc đọc mã.** Chính sách kết nối của trang thể hiện ý định không gửi mạng. Bản thân ví dụ cũng không có API gửi. Không được kết luận mọi hệ thống có một thẻ CSP tương tự đều không thể rò dữ liệu.

### 5.2. Vì sao không tự gán file thả vào input?

Ứng dụng đã có mảng File riêng. Không cần cố làm control gốc chứa đúng lô kéo thả, cũng không cần tạo DataTransfer để đồng bộ hai bộ trạng thái.

Sau change, input được xóa bằng chuỗi rỗng; danh sách trong trang vẫn phản ánh lô ứng dụng giữ. Vì vậy dòng native của input có thể báo chưa chọn tệp trong khi bảng của ứng dụng vẫn có lô. Đây là điều cần giải thích trên giao diện sản phẩm nếu giữ chiến lược này.

Mục đích xóa control là để các lần chọn lại không bị ứng dụng phụ thuộc vào việc trình duyệt có coi cùng lựa chọn là một change mới hay không. Đừng viết rằng mọi trình duyệt luôn phát cùng một chuỗi sự kiện cho hành động chọn lại hay hủy picker. Chuẩn cho user agent quyền diễn giải một số tương tác picker; mã cần xử lý danh sách rỗng và cancel mà không phá trạng thái. [HTML: Picker và cập nhật lựa chọn](https://html.spec.whatwg.org/multipage/input.html#show-the-picker,-if-applicable)

### 5.3. Không hứa nhận thư mục

Bài chỉ đọc FileList và không dùng API duyệt directory. Tùy hệ điều hành/trình duyệt, một thư mục được kéo tới có thể không tạo danh sách tệp mà ví dụ nhận được, hoặc tạo một dạng không phù hợp. Nhánh không có tệp chỉ báo chưa nhận tệp; nhánh kiểm tra metadata tiếp tục áp hợp đồng TXT.

Không coi “không hỗ trợ thư mục” là “đã phát hiện mọi thư mục”. Với yêu cầu thư mục thật, cần một thiết kế và kiểm thử khác, cùng thông báo quyền và phạm vi rõ ràng. Bài này không triển khai phần đó.

## 6. Chạy theo hành trình, không chỉ nhìn trạng thái cuối

Dùng bộ mẫu để có kết quả đối chiếu mà không chọn dữ liệu riêng tư:

| Hành trình độc lập | Quan sát cần đạt |
| --- | --- |
| Một tệp hợp lệ → Dùng tệp mẫu | Ready, 1 dòng, 11 byte, chưa có nội dung |
| Sau đó Đọc trước | Done; nội dung có hai dòng DOM và Events |
| Hai tệp hợp lệ | Tổng kiểm tra là 17 byte; thứ tự dom.txt trước forms.txt |
| Tệp rỗng → Đọc trước | Read thành công, hiện nhãn Tệp rỗng, không báo đọc thất bại |
| Đuôi ngoài hợp đồng | Invalid NAME, không có dòng đọc |
| MIME ngoài hợp đồng | Invalid MIME dù tên kết thúc TXT |
| Một tệp quá lớn | Invalid SIZE với 4.097 byte |
| Tổng lô quá lớn | Invalid TOTAL với ba tệp 3.072 byte |
| Bốn tệp | Invalid COUNT |
| Lô đã đọc → Bỏ lựa chọn | Empty, danh sách rỗng; tệp trên máy không bị xóa |

Đây là **kết quả mong đợi để người học đối chiếu**, không phải tuyên bố đã chạy các hành trình bằng chuột/bàn phím trên một browser thật.

Với đường input/drop, bổ sung các thao tác sau trên tệp thử nhỏ do bạn tự tạo:

1. Chọn một TXT, chưa bấm Đọc trước; bảng chỉ có metadata.
2. Bấm Đọc trước; đối chiếu vài dòng đã biết.
3. Chọn lại cùng tệp; kiểm tra lô mới ở ready và chưa hiện preview cũ.
4. Mở picker rồi hủy; ghi lại event thực sự nhận, không tự đoán.
5. Thả một TXT vào vùng nhận, rồi thả cùng tệp ngoài vùng nhận.
6. Thả một đoạn văn bản hoặc liên kết; ứng dụng không được lấy chúng làm tệp.
7. Dùng control input bằng bàn phím, không dựa vào kéo thả.
8. Kiểm tra khi chưa có File/Blob.text ở môi trường mục tiêu; bài không cung cấp polyfill.

Không dùng tệp thật nhạy cảm để “thử quyền riêng tư”. Các File tổng hợp đủ cho kiểm thử logic. Đường picker và hệ điều hành chỉ cần vài ghi chú vô hại do chính người thử chuẩn bị.

## 7. Vòng đời bất đồng bộ: kết quả phải còn thuộc lô hiện tại

Giả sử lần đọc A đang chờ. Người dùng bấm Bỏ lựa chọn rồi chọn lô B. Nếu chỉ kiểm tra biến `loading`, kết quả A có thể xuất hiện trong bảng B.

Bài dùng hai điều kiện công bố:

- Controller vẫn sống.
- Epoch tại lúc bắt đầu bằng epoch hiện tại.

Lựa chọn mới, lô bị từ chối và clear đều làm epoch đổi. Trong vòng lặp đọc, kiểm tra trước mỗi tệp và sau mỗi await. Nếu cũ, kết thúc mà không sửa danh sách mới.

Cơ chế này giải quyết **quyền công bố**, không chứng minh đã ngắt nguồn I/O. Mảng File nhỏ và tổng byte nhỏ giới hạn từng lô thực hành; bỏ kết quả không tự đồng nghĩa giải phóng mọi tài nguyên ngay tức thì.

Nếu chọn lô mới rồi bấm Đọc trước khi lần đọc cũ còn chờ, hai lần I/O thuộc hai thế hệ có thể chồng nhau. Mã chỉ tuần tự hóa các tệp trong từng lô và giữ một lượt công bố hiện tại, không phải mutex toàn cục cho mọi I/O cũ. Khi cần giới hạn toàn cục, phải thêm hàng đợi hoặc cơ chế hủy thực phù hợp; đừng suy giới hạn ấy từ nút disabled.

Bạn có thể kiểm chứng race mà không phụ thuộc tốc độ ổ đĩa:

```javascript
// Đặt trong cùng script/scope với createController.
async function checkClearDuringRead() {
  let release;
  let reads = 0;
  const c = createController({
    readText: () => {
      reads += 1;
      return new Promise((resolve) => { release = resolve; });
    }
  });
  const oldFile = new File(["A"], "a.txt", { type: "text/plain" });
  const newFile = new File(["B"], "b.txt", { type: "text/plain" });

  c.select([oldFile, oldFile], "demo");
  const pending = c.preview();
  c.clear();
  c.select([newFile], "demo");
  release("A completed late");

  if (await pending !== false) throw new Error("OLD_NOT_STOPPED");
  if (reads !== 1) throw new Error("OLD_SECOND_READ_STARTED");
  if (c.getState().kind !== "ready") throw new Error("NEW_STATE_CHANGED");
  if (c.getState().rows[0].name !== "b.txt") throw new Error("WRONG_BATCH");
  if (c.getState().rows[0].text !== "") throw new Error("OLD_TEXT_LEAKED");
  return "PASS";
}
```

Hàm trên dùng reader điều khiển được để chứng minh thứ tự hoàn tất, không giả vờ đã đo I/O gốc. Một lỗi đọc đến muộn cũng phải chịu cùng kiểm tra epoch như một kết quả thành công đến muộn.

## 8. Kiểm thử theo ranh giới và ghi rõ phần chưa thử

### 8.1. Ba nhóm kiểm tra khác nhau

| Nhóm | Dữ kiện có thể khẳng định | Không đủ để khẳng định |
| --- | --- | --- |
| Hàm kiểm tra thuần với File tổng hợp | Quy tắc đếm, byte, tên, MIME và lô nguyên tử theo mã | Picker của hệ điều hành lọc đúng hay mọi tệp đều đọc được |
| Controller với reader/Promise điều khiển | Thứ tự đọc, lỗi từng tệp, bỏ kết quả cũ, dispose | I/O thực sự bị hủy hoặc browser giải phóng bộ nhớ đúng lúc |
| Thao tác browser thật | Picker, drag/drop, default action, keyboard/focus trong cấu hình đã thử | Mọi engine/hệ điều hành/AT đều giống nhau |

Nút Tự kiểm gọi `runChecks` bằng File tạo từ chuỗi. Nó không mở picker, không tạo drag data store gốc và không chọn tệp của người dùng. Các kiểm tra 4.096/4.097, 8.192/8.193 và nhiều lựa chọn giúp tìm lỗi biên mà không tạo tệp lớn trên máy.

Để thử adapter DOM, có thể cấp đối tượng tương tự FileList và một sự kiện có phương thức preventDefault ghi nhận số lần gọi. Đó là **shim sự kiện**; kết quả chỉ chứng minh nhánh mã đã được gọi trong shim, không chứng minh giao thức kéo thả native.

### 8.2. Một ca lỗi đọc có kiểm soát

Đừng xóa tệp của người dùng để tạo lỗi đọc. Inject reader lỗi trong controller thử riêng:

```javascript
async function checkPerFileFailure() {
  const a = new File(["A"], "a.txt", { type: "text/plain" });
  const b = new File(["B"], "b.txt", { type: "text/plain" });
  const calls = [];
  const c = createController({
    readText: async (file) => {
      calls.push(file.name);
      if (file === a) throw new Error("controlled fixture failure");
      return file.text();
    }
  });

  c.select([a, b], "demo");
  await c.preview();
  const result = c.getState();
  if (result.kind !== "done") throw new Error("BATCH_NOT_FINISHED");
  if (result.rows[0].status !== "failed") throw new Error("FIRST_NOT_FAILED");
  if (result.rows[1].text !== "B") throw new Error("SECOND_NOT_READ");
  if (calls.join(",") !== "a.txt,b.txt") throw new Error("WRONG_READ_ORDER");
  return "PASS";
}
```

Tên lỗi mô phỏng chỉ ở harness. Renderer không in message ngoại lệ thô ra giao diện. Khi báo cáo, nói “ca reader từ chối đã chạy” thay vì “đã thử lỗi ổ đĩa”.

### 8.3. Giới hạn đã biết

- Không nhận ảnh, PDF, CSV, tệp nén hoặc cây thư mục.
- Không phân tích nội dung để chứng minh TXT, không dò mã độc hay xác minh xuất xứ.
- Không đọc theo luồng, không có progress byte thực, không đo hiệu năng.
- Không hỗ trợ upload, khôi phục phiên hay lưu tệp sau reload.
- Không tạo object URL nên cũng không có vòng đời URL để revoke trong bài này.
- Không tự suy ra quyền mở những tệp khác từ một File đã nhận.
- Không dùng tên, MIME, size và lastModified làm căn cước đáng tin.
- Không nhận việc có label và role=status là bằng chứng đã đạt trải nghiệm AT.

Giới hạn không làm ví dụ vô dụng. Chúng làm rõ phép chuyển tư duy nào hợp lệ: gom hai adapter vào cùng policy và controller là phần có thể tái dùng; bảo đảm nền tảng thực tế vẫn cần bằng chứng riêng.

## Lỗi thường gặp và cách sửa

### 1. Lấy value rồi nối đường dẫn

Biểu hiện: ứng dụng cố đọc một chuỗi fakepath hoặc cố tìm “thư mục cha”. Nguyên nhân là lẫn control hiển thị với đối tượng được cấp cho trang. Sửa bằng cách lấy File từ files và chỉ thao tác với đối tượng đó trong phạm vi người dùng vừa chọn.

### 2. Tin accept là validator

Biểu hiện: chọn bằng picker bị lọc nhưng drop lại nhận mọi thứ. Nguyên nhân là hai đường vào có hai chính sách. Sửa bằng một cổng kiểm tra thống nhất và thử lại cùng các lô biên ở cả hai adapter.

### 3. Đọc trong dragover

Biểu hiện: danh sách rỗng, dữ liệu không có hoặc mã giữ sự kiện để đọc sau một await. Nguyên nhân là bỏ qua vòng đời drag data store. Sửa bằng việc dùng types cho phản hồi và chụp files trong drop đồng bộ.

### 4. Dùng đuôi hoặc MIME làm lời hứa an toàn

Biểu hiện: một nhãn text/plain được coi như đã kiểm tra toàn bộ tệp. Nguyên nhân là nhầm metadata với nội dung và mục đích dùng. Sửa bằng cách gọi chúng là bộ lọc phạm vi, không thực thi preview và không mở rộng sang định dạng khác khi chưa có hợp đồng.

### 5. Đọc mọi thứ rồi mới giới hạn hiển thị

Biểu hiện: dùng text().slice(...) cho tệp không giới hạn. Nguyên nhân là đặt ngân sách ở sau bước cấp phát/đọc. Sửa bằng kiểm tra size trước đọc và giữ tổng lô hữu hạn; nếu phải xử lý lớn, thiết kế reader khác.

### 6. Tên tệp làm khóa dòng duy nhất

Biểu hiện: hai tệp cùng tên chồng preview hoặc một mục bị mất. Nguyên nhân là tự suy định danh từ metadata. Sửa bằng ID nội bộ cho từng phần tử của mỗi lựa chọn; nếu muốn chống trùng, trước tiên xác định yêu cầu nghiệp vụ và bằng chứng.

### 7. Clear giao diện nhưng kết quả cũ hiện trở lại

Biểu hiện: đã bỏ lựa chọn mà await cũ vẫn render. Nguyên nhân là chỉ xóa DOM, không thu hồi quyền công bố. Sửa bằng epoch/lifecycle guard trước và sau await; kiểm thử bằng deferred Promise thay vì chờ đọc đủ chậm.

### 8. Vùng thả là cách duy nhất để chọn

Biểu hiện: không dùng chuột kéo thì không đưa được tệp vào. Nguyên nhân là thay control gốc bằng trang trí. Sửa bằng input có nhãn luôn dùng được, hướng dẫn ngắn và thử đường bàn phím thực tế.

### 9. Bắt mọi drop trên toàn ứng dụng

Biểu hiện: thả text/URL trong editor khác cũng bị chặn. Nguyên nhân là handler global không phân biệt dữ kiện. Demo chỉ chặn file drag trong trang thử độc lập; khi ghép sản phẩm có nhiều vùng, định nghĩa rõ phạm vi và quyền sở hữu sự kiện thay vì chép nguyên handler.

### 10. Nói “đã hủy đọc” khi chỉ bỏ kết quả

Biểu hiện: báo cáo kiểm thử hứa I/O ngừng ngay sau clear. Nguyên nhân là gộp policy của controller với khả năng của reader. Sửa bằng cách nói chính xác “kết quả cũ không được công bố”; chỉ nhận hủy thật khi API và phép thử cung cấp bằng chứng ấy.

## Bài thực hành

Mỗi bài bắt đầu từ HTML gốc hoặc một controller thử mới. Không cộng dồn thay đổi, không dùng tệp nhạy cảm và không thêm API mạng.

### Bài 1. Dự đoán trước khi đọc

Cho ba lô:

1. Hai File lần lượt 4.096 và 4.096 byte, đều có tên TXT và MIME text/plain.
2. Cũng hai File ấy, thêm một TXT 1 byte.
3. Bốn TXT, mỗi tệp 1 byte.

Viết kết quả policy, số lần reader được gọi ngay sau select và điều sẽ xảy ra với preview của lô trước khi lô mới bị từ chối. Kiểm chứng bằng File tạo từ chuỗi ASCII trong script thử.

### Bài 2. Metadata không đồng nghĩa với nội dung

So sánh ba File cùng byte là DOM:

- a.TXT với MIME rỗng.
- a.txt với MIME image/png.
- a.csv với MIME text/plain.

Nêu mã kết quả, rồi giải thích vì sao chính sách của bài không thể được dùng làm một chứng nhận an toàn cho mọi tệp. Không tạo tệp thực, không sửa quyền hệ thống.

### Bài 3. Rút ngắn phần xem trước mà không đổi ngân sách đọc

Đổi duy nhất previewPoints thành 12. Giữ mọi giới hạn byte. Tạo File tổng hợp từ chuỗi `"🙂".repeat(13)` và đọc bằng controller riêng.

Cần đạt: status read, text có 12 code point, truncated true, File gốc vẫn giữ size ban đầu. Nêu những kiểm tra trong runChecks cần cập nhật vì chúng cố ý đang kỳ vọng 160.

### Bài 4. Kết quả thành công cũ không được sửa lô mới

Dùng checkClearDuringRead ở mục 7. Đổi trình tự để không clear: A đang đọc, trực tiếp select lô B, sau đó mới hoàn tất A.

Cần đạt: A trả false, không bắt đầu đọc tệp A thứ hai, B vẫn ready và chưa có preview. Mô tả vì sao thử bằng hai tệp “có vẻ lớn” không bảo đảm tái tạo thứ tự này.

### Bài 5. Lỗi từng tệp và lô metadata sai là hai chính sách

Dùng checkPerFileFailure ở mục 8. Thêm lô thứ hai chứa một TXT hợp lệ và một CSV. Gắn bộ đếm vào reader, select lô sai rồi gọi preview.

Cần đạt: lô a/b hợp lệ xử lý cả hai phần tử và giữ kết quả riêng; lô có CSV ở invalid, preview trả false, bộ đếm đọc của lô sai bằng 0. Không thay mọi catch bằng một thông báo mất mạng.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án gợi ý cho cả năm bài thực hành</summary>

### Bài 1

Lô đầu hợp lệ tại đúng cận tổng 8.192 byte. Lô thứ hai là TOTAL tại 8.193 byte; lô thứ ba là COUNT trước khi cần đọc. Cả ba trường hợp đều có số lần đọc bằng 0 ngay sau select.

Với một lô không rỗng nhưng sai hợp đồng, controller thu hồi epoch cũ, xóa mảng File và công bố invalid, không giữ preview cũ như kết quả của lần chọn mới. Không nhầm quy tắc này với một picker bị hủy không đưa lô mới vào.

### Bài 2

a.TXT/MIME rỗng được nhận; a.txt/image/png bị MIME; a.csv/text/plain bị NAME. Đây là tập quy tắc TXT của phòng thử, không kết luận về nguồn gốc hay toàn bộ nội dung.

Một chương trình dùng tệp vào mục đích khác cần kiểm tra theo mục đích đó. Trong bài, cách giới hạn hậu quả là không thực thi, không gửi, không lưu và chỉ đặt đoạn text vào một nút văn bản.

### Bài 3

Giá trị policy là điểm sửa duy nhất của phần đọc trước. Tự kiểm riêng có thể đặt trong cùng scope:

```javascript
async function checkShortPreview() {
  const file = new File(["🙂".repeat(13)], "emoji.txt", {
    type: "text/plain"
  });
  const originalSize = file.size;
  const c = createController();
  c.select([file], "demo");
  await c.preview();
  const row = c.getState().rows[0];
  if (row.status !== "read") throw new Error("NOT_READ");
  if (Array.from(row.text).length !== 12) throw new Error("POINT_COUNT");
  if (!row.truncated) throw new Error("NOT_TRUNCATED");
  if (file.size !== originalSize) throw new Error("FILE_CHANGED");
  return "PASS";
}
```

Hàm này dành cho biến thể policy 12, không phải kiểm tra phải pass trên bản gốc 160. Trong runChecks, kiểm tra 161 ký tự và 160 code point cần đổi dữ kiện/kỳ vọng theo policy hoặc thay bằng các giá trị dẫn xuất. Giới hạn đọc vẫn là byte 4.096, không tự thành 12 byte.

### Bài 4

Bỏ câu c.clear() trong checkClearDuringRead. c.select([newFile], "demo") tự tăng epoch và thay tham chiếu. Các điều kiện còn lại giữ nguyên.

Deferred Promise cho phép điều khiển chính xác “sau khi B đã được chọn”. Kích thước tệp, cache và lịch I/O không tạo ra một lịch hoàn tất đáng tin cho phép thử. Không cần tạo dữ liệu lớn để thử lỗi sở hữu kết quả.

### Bài 5

Hai File TXT đã qua metadata có thể gặp hai kết quả đọc khác nhau; lỗi A không ngăn B đọc. Lô có CSV không qua cổng metadata nên không có bước đọc nào.

Mã kiểm chứng bổ sung, chạy độc lập với phần đã đọc:

```javascript
async function checkRejectedBatchDoesNotRead() {
  let calls = 0;
  const c = createController({
    readText: async (file) => { calls += 1; return file.text(); }
  });
  const a = new File(["A"], "a.txt", { type: "text/plain" });
  const csv = new File(["B"], "b.csv", { type: "text/plain" });
  const accepted = c.select([a, csv], "demo");
  const started = await c.preview();
  if (accepted || started) throw new Error("INVALID_BATCH_STARTED");
  if (calls !== 0) throw new Error("READ_BEFORE_ACCEPT");
  if (c.getState().kind !== "invalid") throw new Error("WRONG_STATE");
  return "PASS";
}
```

</details>

## Câu hỏi tự kiểm tra

1. Một mảng mới từ Array.from(FileList) đã đọc hoặc sao chép toàn bộ byte của từng tệp chưa? Tại sao?
2. Vì sao dropEffect là copy và accept chứa TXT vẫn chưa chứng minh lô thả sẽ được chấp nhận?
3. Một tệp 0 byte được nhận nhưng một lô không có tệp mới giữ trạng thái cũ. Hai kết luận có mâu thuẫn không?
4. Khi một reader từ chối nhưng controller đã hoàn tất vòng lặp, kind done có đủ để báo mọi tệp thành công không?
5. Trong lúc A.text() đang chờ, người dùng chọn B rồi đọc B. Epoch có ngăn mọi I/O chồng nhau và giải phóng byte A ngay không?
6. Input có nhãn và role=status đã đủ bằng chứng rằng picker, focus và thông báo đọc màn hình đều đạt yêu cầu chưa?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Chưa. Mảng mới chỉ giữ các tham chiếu File ở thời điểm chụp; bước select của bài lấy metadata. Byte chỉ được yêu cầu khi reader chạy sau nút Đọc trước.
2. copy mô tả phản hồi thao tác, còn accept gợi ý loại cho picker. Drop vẫn phải đi qua cùng checkFiles; nhãn MIME và tên cũng chỉ là dữ kiện giới hạn phạm vi, không chứng nhận nội dung.
3. Không. Một File rỗng vẫn là một phần tử có tên/type/size hợp lệ, có thể đọc ra chuỗi rỗng. Danh sách không có phần tử mới không cung cấp lô để thay lựa chọn, nên adapter giữ mô hình theo policy đã công bố.
4. Không. done cho biết đã xử lý đọc trước của lô hiện tại; mỗi row còn có status read hoặc failed. Renderer phải hiển thị kết quả riêng thay vì dùng done làm cờ thành công toàn bộ.
5. Không. Epoch chỉ thu hồi quyền công bố và chặn việc bắt đầu tệp A kế tiếp. Lần text() cũ có thể còn chạy cùng lần đọc của B; muốn giới hạn I/O toàn cục phải thiết kế cơ chế riêng chứ không suy từ nút disabled.
6. Chưa. Những thuộc tính ấy thể hiện thiết kế dự kiến; cần thử trình duyệt/hệ điều hành, đường không kéo, bàn phím và công nghệ hỗ trợ thực. DOM shim chỉ chứng minh các nhánh mã và thuộc tính mà shim mô phỏng.

</details>

## Checklist trước khi xuất bản

- [ ] Giữ input type=file có nhãn và hướng dẫn giới hạn; chọn được bằng đường không kéo.
- [ ] Chụp files đồng bộ trong change/drop; không giữ DataTransfer để lấy tệp sau await.
- [ ] Chặn lô trên 3 phần tử trước Array.from và áp cùng checkFiles cho mọi đường vào.
- [ ] Kiểm chứng các cận 4.096/4.097 và 8.192/8.193 byte trước khi reader được gọi.
- [ ] Ghi rõ tên/TXT/MIME chỉ là bộ lọc phạm vi; không tuyên bố xác nhận xuất xứ hay nội dung.
- [ ] Sau select hợp lệ chỉ có metadata; không đọc tự động trong dragover hoặc khi dùng mẫu.
- [ ] Lô sai không đọc tệp nào và không giữ preview của lô trước bên cạnh lỗi lựa chọn mới.
- [ ] Cancel hoặc danh sách rỗng giữ lựa chọn; Bỏ lựa chọn mới xóa tham chiếu ứng dụng, không xóa tệp máy.
- [ ] Kết quả từng tệp phân biệt read, failed và read rỗng; done không bị hiểu là tất cả đều thành công.
- [ ] Kiểm thử deferred Promise sau chọn mới, clear và dispose; không công bố hoặc bắt đầu tệp cũ kế tiếp.
- [ ] Preview và tên dùng textContent, không upload, lưu bền vững, duyệt thư mục hoặc thực thi nội dung.
- [ ] Báo cáo riêng File/controller/DOM shim và native picker/drop/keyboard/AT; không nhận epoch là hủy I/O.

## 9. Kết luận


Nhận tệp không đồng nghĩa đọc tệp; đọc tệp không đồng nghĩa gửi tệp. Một thiết kế dễ kiểm tra đặt ba bước ấy ở những ranh giới riêng. Trong bài, chỉ hai bước đầu tồn tại, và bước đọc cần một thao tác rõ ràng sau kiểm tra metadata.

Phần nên mang sang dự án khác là: giữ control gốc, snapshot dữ kiện ở đúng thời điểm, dùng một policy cho input/drop, kiểm tra ngân sách trước đọc và thu hồi quyền công bố của công việc cũ. Những con số nhỏ và bộ fixture lại là quyết định riêng của phòng thử, không phải chuẩn chung của mọi ứng dụng tệp.

Bằng chứng cần giữ tách bạch khi nghiệm thu: logic File tổng hợp/controller đã kiểm tra bằng những ca nào; picker/drop/keyboard/AT thực tế đã chạy trong trình duyệt nào; phần nào còn NOT_TESTED. Không đổi nhãn kiểm thử mô hình thành kiểm thử nền tảng.

## Tài liệu tham khảo

- [HTML — File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)): lựa chọn tệp, accept/multiple, input/files/value và hành vi picker.
- [HTML — Drag and drop](https://html.spec.whatwg.org/multipage/dnd.html): vòng đời drag data store, DataTransfer và thời điểm truy cập files.
- [W3C File API](https://w3c.github.io/FileAPI/): File, Blob, FileList, đọc text và các ranh giới quyền riêng tư. Đây là tài liệu chuẩn đang phát triển; không phải báo cáo demo đã chạy ở mọi engine.
- [WAI — Understanding Dragging Movements](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html): lý do cần đường thao tác thay thế kéo và cách đánh giá yêu cầu tương tác.

