# Cập nhật nội dung với textContent và kiểm soát sử dụng innerHTML

> **Trọng tâm:** Chọn quyền tạo chữ hay tạo cấu trúc trước khi cập nhật, rồi thu hẹp vùng ghi để giữ những node còn sở hữu hành vi. Nguyên tắc cốt lõi là kiểm tra riêng nguồn dữ liệu, cách diễn giải và vòng đời; nội dung hiện đúng không tự chứng minh nút cũ hay trạng thái đang sửa đã được giữ.

## Mục tiêu học tập

- Phân biệt đọc, ghi văn bản với phân tích hoặc tuần tự hóa markup theo một fixture cụ thể.
- Chọn vùng chữ nhỏ hoặc Text node để sửa nhãn mà giữ đúng phần tử tương tác.
- Kiểm chứng riêng chuỗi đầu ra, số phần tử con, node identity và listener sau cập nhật.
- Xác thực toàn bộ dữ liệu trước render và giữ bản hợp lệ cũ khi gặp lỗi.
- Thiết kế đường dựng node thay thế khi điểm phân tích HTML không phù hợp với chính sách triển khai.


Một hộp kết quả cần hiện đúng tên bài người học vừa nhập. Một phần hướng dẫn cần có đoạn nhấn mạnh và danh sách. Cả hai đều xuất hiện trong DOM, nhưng chúng không có cùng hợp đồng đầu vào: tên bài là **văn bản**, còn cấu trúc hướng dẫn là **markup do ứng dụng sở hữu**.

Bài học thuộc chương **Cập nhật DOM** của JavaScript Browser Platform. Ta chọn API theo ý nghĩa của dữ liệu, kiểm tra phạm vi thay thế và giữ hành vi của thành phần khi cập nhật. Ví dụ không lấy HTML từ mạng, không xử lý rich text do người dùng gửi, không dùng dữ liệu tài khoản và không lưu nội dung ngoài phiên trang.

## 1. Chốt đầu ra là chữ hay cấu trúc trước khi chọn API

Hãy mô tả yêu cầu bằng điều người dùng cần thấy:

- “Hiện tên khóa học, giữ nguyên dấu câu” là cập nhật chuỗi.
- “Đổi số bài đã chọn, giữ nút và biểu tượng” là cập nhật một vùng chữ nhỏ trong cây có sẵn.
- “Tạo ba hàng, mỗi hàng có tiêu đề và nút” là dựng cấu trúc DOM.
- “Hiển thị một bài rich text từ hệ thống xuất bản” là một luồng nội dung có định dạng, cần hợp đồng và kiểm soát riêng.

Đừng chuyển yêu cầu đầu tiên thành yêu cầu thứ tư chỉ vì một phép gán `innerHTML` viết ngắn hơn. Trong mã giao diện, **chọn cách diễn giải dữ liệu** quan trọng hơn số ký tự của câu lệnh.

| Nhu cầu | Lựa chọn thường phù hợp | Điều còn phải kiểm tra |
| --- | --- | --- |
| Hiện chuỗi trong phần tử dành riêng cho chữ | `element.textContent = value` | Chuỗi hợp lệ; không xóa nhầm các con cần giữ |
| Sửa đúng Text node đã sở hữu | `textNode.data = value` | Tham chiếu còn thuộc vùng hiện tại |
| Tạo các phần tử có cấu trúc | `createElement`, `createTextNode`, `append` | Loại node, thứ tự, thuộc tính và vòng đời |
| Chèn mẫu HTML tĩnh được rà soát | Markup trong HTML ban đầu, `template` hoặc điểm `innerHTML` được kiểm soát | Không nối dữ liệu tùy ý vào mẫu; chính sách triển khai |
| Rich text được phép | Pipeline đã có chính sách làm sạch và kiểm thử riêng | Nguồn dữ liệu, tập thẻ/thuộc tính, URL và điểm chèn |

### Sơ đồ quyết định đường cập nhật

```mermaid
flowchart TD
    Input["Xác định nguồn và hợp đồng đầu vào"] --> Meaning{"Đầu ra cần chữ hay cấu trúc?"}
    Meaning -->|Chữ| Target["Chọn vùng chữ nhỏ do thành phần sở hữu"]
    Target --> Validate["Xác thực dữ liệu cả lượt"]
    Validate --> Valid{"Dữ liệu hợp lệ?"}
    Valid -->|Không| Keep["Giữ preview cũ và báo lỗi"]
    Valid -->|Có| Text["Ghi textContent hoặc Text.data"]
    Meaning -->|Cấu trúc| Owned{"Mẫu và quy trình đã được duyệt?"}
    Owned -->|Không| Design["Thiết kế luồng nội dung riêng; chưa chèn"]
    Owned -->|Có| Policy["Tuân thủ chính sách hoặc dựng node tĩnh"]
    Text --> Check["Kiểm tra chữ, node identity và hành vi"]
    Policy --> Check
```

`textContent` là lựa chọn thuận tiện cho vị trí chứa chữ trong phần tử HTML thông thường. Nó không phải lời bảo đảm rằng mọi thao tác dùng “text” đều an toàn trong mọi ngữ cảnh. Chẳng hạn, ghi vào một phần tử thực thi hoặc xử lý tài nguyên có hợp đồng khác với ghi vào `span` hiển thị tên bài. Trong bài này, đích cập nhật là các phần tử giao diện đã định danh rõ.

## 2. textContent đọc và ghi trên cây, không đọc ý định bố cục

### Đọc một phần tử

Với HTML minh họa trên một dòng:

```html
<p id="description">Học <strong>DOM</strong> hôm nay.</p>
```

Phép đọc:

```js
const description = document.getElementById("description");
console.log(description.textContent);
// "Học DOM hôm nay."
```

Giá trị là chuỗi ghép từ các Text node hậu duệ theo thứ tự cây. Các dấu đánh dấu `strong` không nằm trong chuỗi đó. Comment trong phần tử cũng không góp chữ như Text. Phép đọc không thêm dấu xuống dòng chỉ vì CSS trình bày hai phần con thành hai khối.

Whitespace trong nguồn có thể tạo Text node. Nếu thay fixture một dòng bằng HTML xuống dòng và thụt đầu dòng, kết quả có thể chứa các ký tự đó. Vì vậy, kiểm thử chuỗi phải xác định nguồn đầu vào và quy tắc chuẩn hóa, không tự áp `trim()` rồi nói rằng DOM đã mất khoảng trắng.

`textContent` cũng không lọc theo CSS như một phép đo “chữ đang nhìn thấy”. Nếu yêu cầu là nội dung mô hình hoặc nhãn ứng dụng đang giữ, nên đọc model đúng chỗ thay vì dùng ảnh chụp giao diện làm cơ sở dữ liệu.

### Ghi một phần tử là thay các con

Tiếp tục fixture trên:

```js
const oldStrong = description.querySelector("strong");

description.textContent = "Ôn DOM trong 25 phút.";

console.log(description.children.length); // 0
console.log(oldStrong.parentNode);         // null
console.log(description.textContent);      // "Ôn DOM trong 25 phút."
```

Phần tử `p` vẫn là chính nó, nhưng cây con ban đầu đã bị thay bằng nội dung chữ. Điều này đúng cả khi câu mới chỉ đổi một từ. API không tự tìm Text node phù hợp để sửa và giữ mọi phần tử còn lại.

Tham chiếu `oldStrong` vẫn là một đối tượng JavaScript có thể đọc được. Nó không còn tự đại diện cho đoạn chữ trong `description`. “Biến còn tồn tại” khác với “node vẫn ở đúng chỗ”.

Với chuỗi rỗng:

```js
description.textContent = "";
console.log(description.childNodes.length); // 0
```

Đó là cách làm trống phần nội dung của một vùng đã sở hữu. Nó không xóa chính phần tử. Không nên dùng trên cả `article` chỉ vì muốn làm trống tên bài bên trong.

Với `Text`, thao tác tác động vào dữ liệu ký tự của node; với `Document`, getter và setter không có cùng ý nghĩa như trên Element. Vì thế, mã cần kiểm tra đúng loại node thay vì giả định `textContent` có một cách dùng giống hệt trên mọi đối tượng.

### Không tạo markup từ chữ

Dữ kiện thử vô hại:

```js
const sample = document.createElement("p");
sample.textContent = "Ôn <strong>DOM</strong> & CSS";

console.log(sample.children.length); // 0
console.log(sample.textContent);     // "Ôn <strong>DOM</strong> & CSS"
```

Các ký tự giống thẻ vẫn là chữ. Người học không cần tự thay dấu nhỏ hơn thành entity trước khi gán `textContent`. Nếu đưa một chuỗi đã HTML-encode vào đường cập nhật chữ, giao diện có thể hiện chính tên entity thay vì ký tự mà người dùng mong đợi.

Cần phân biệt hai việc: API biểu diễn dữ liệu thành Text node; còn HTML serializer có thể dùng entity khi chuyển node đó trở lại chuỗi HTML. Đừng lấy hình thức của chuỗi serialized làm bằng chứng rằng dữ liệu trong Text node đã thay đổi.

## 3. innerHTML phân tích chuỗi và thay cây con

`innerHTML` có hai chiều:

- Getter tuần tự hóa nội dung con thành một chuỗi markup.
- Setter phân tích đầu vào trong ngữ cảnh phần tử rồi thay cây con.

Với một mẫu tĩnh do nhà phát triển kiểm soát:

```js
const box = document.createElement("div");

box.innerHTML = "<p>Học <strong>DOM</strong> theo từng bước.</p>";

console.log(box.querySelectorAll("p").length);      // 1
console.log(box.querySelectorAll("strong").length); // 1
console.log(box.textContent); // "Học DOM theo từng bước."
```

Đầu vào lần này có chủ đích tạo `p` và `strong`. Không có nội suy từ ô nhập, JSON, query string hay dữ liệu bên ngoài vào chuỗi mẫu.

Thí nghiệm chỉ có ý nghĩa trong môi trường cho phép gán chuỗi tại điểm này. Nếu ứng dụng triển khai chính sách Trusted Types bắt buộc, phép gán có thể bị từ chối. Đó là điều kiện cần tuân thủ, không phải lý do nới chính sách hay tạo một policy trả lại mọi chuỗi.

### Parse theo ngữ cảnh, không chép nguyên văn nguồn

Markup được xử lý bởi parser. Cây kết quả phụ thuộc ngữ cảnh HTML hoặc XML và phần tử nhận nội dung. Bản serialize lại không phải cơ chế lưu chính xác byte của đầu vào; parser có thể tạo hoặc chuẩn hóa cấu trúc.

Khi cần kiểm chứng, hãy kiểm tra cây và thuộc tính quan trọng:

```js
const host = document.createElement("div");
host.innerHTML = "<p class='tip'>Đọc đúng lớp dữ liệu.</p>";

const tip = host.firstElementChild;
console.log(tip.localName);               // "p"
console.log(tip.getAttribute("class"));    // "tip"
console.log(tip.textContent);             // "Đọc đúng lớp dữ liệu."
```

Không cần khẳng định rằng dấu nháy hoặc cách viết của `host.innerHTML` phải giống chuỗi gốc từng byte. Nếu yêu cầu là lưu bản nguồn biên tập, giữ bản nguồn theo hợp đồng dữ liệu riêng, không dùng serializer DOM thay thế nó.

### Không xem innerHTML là bộ làm sạch

Setter không tự xác định dữ liệu nào đáng tin theo nghiệp vụ ứng dụng. Chuỗi đến từ cơ sở dữ liệu, API nội bộ hoặc một tài khoản đã đăng nhập vẫn có thể chứa nội dung do người khác tạo. Kiểm tra độ dài và kiểu chuỗi không biến nội dung đó thành HTML đã được rà soát.

Bài này không minh họa cách đưa mã thực thi vào markup. Quy tắc thực hành là không đưa chuỗi tùy ý vào điểm phân tích HTML. Nếu yêu cầu chỉ là hiển thị chữ, dùng đường Text. Nếu thật sự cho phép rich text, sử dụng pipeline được dự án duyệt, kiểm thử theo tập nội dung được phép và theo chính sách triển khai.

Không dùng các thử nghiệm “không thấy chuyện gì xảy ra” để suy ra an toàn. Không thay hệ thống làm sạch bằng một vài phép thay chuỗi hoặc biểu thức chính quy. Cũng không suy rằng một loại nội dung không tự chạy trong một lượt thử nghĩa là toàn bộ điểm chèn đã được kiểm soát.

## 4. Phạm vi ghi quyết định trạng thái nào bị giữ hoặc mất

Giả sử một thẻ bài có tiêu đề, trạng thái và nút:

```html
<article id="lesson-card">
  <h2><span id="lesson-name">Cây DOM</span> <small>Bản nháp</small></h2>
  <button id="mark" type="button">Đánh dấu</button>
</article>
```

Muốn đổi tên, hãy nhắm vào `lesson-name`. Nếu gán `textContent` cho cả `lesson-card`, nút và các phần tử con bị tháo khỏi thẻ. Nếu gán lại toàn bộ `innerHTML`, các phần tử được parse là node mới, dù chúng mang lại cùng id và cùng chữ.

Một listener gắn trực tiếp vào node cũ không tự chuyển sang node mới có id giống nhau. Input trong cây bị thay có thể mất bản đang sửa, focus hoặc trạng thái riêng. Không phải vì “innerHTML xóa JavaScript”, mà vì cấu trúc đã thay và phần tử mới chưa nhận hợp đồng của phần tử cũ.

`innerHTML += ...` cũng cần được đọc đúng: getter lấy chuỗi hiện tại, phép cộng tạo chuỗi mới, setter phân tích và gán lại nội dung. Nó không hứa giữ các node cũ như thao tác `append` trên đối tượng đã có.

Trong một bản thử nghiệm độc lập, có thể kiểm chứng bằng mẫu tĩnh:

```js
const zone = document.createElement("div");
zone.innerHTML = "<button type='button'>Ghi nhận</button>";
const savedButton = zone.firstElementChild;

zone.innerHTML = "<button type='button'>Ghi nhận</button>";

console.log(savedButton === zone.firstElementChild); // false
console.log(savedButton.parentNode);                  // null
```

Cách chọn thường hợp lý:

1. Chỉ đổi nhãn: cập nhật một vùng chữ dành riêng.
2. Thêm một hàng: dựng node rồi append đúng gốc.
3. Thay toàn bộ kết quả không có trạng thái cần giữ: dựng cây mới rồi thay có chủ đích.
4. Thành phần có vòng đời: người sở hữu phải quyết định cleanup, mount và điểm ghi trạng thái.

Không có quy tắc “textContent luôn giữ giao diện” hay “innerHTML luôn sai”. Cần kiểm chứng cả **cách diễn giải dữ liệu** lẫn **phạm vi thay cây**.

## 5. Sản phẩm mẫu: biên tập thẻ bài học bằng đường văn bản

### Hợp đồng và đầu ra

Tạo hai file sau trong một thư mục thử nghiệm riêng và mở qua máy chủ HTTP tĩnh của môi trường phát triển. Trang không yêu cầu thư viện, mạng ngoài hay quyền thiết bị.

- Tên bài sau khi trim phải có 1–80 đơn vị UTF-16.
- Ghi chú được giữ xuống dòng, dài tối đa 300 đơn vị UTF-16.
- Chỉ cập nhật preview khi cả hai trường hợp lệ.
- Nút ghim phải giữ đúng đối tượng DOM và hoạt động qua nhiều lần áp dụng.
- Phần hướng dẫn chỉ dùng markup tĩnh trong mã nguồn; nó không nhận dữ liệu từ form.
- Nút khôi phục lấy dữ liệu ban đầu của lần mount, không gọi đó là tải lại từ nơi lưu trữ.

Dữ liệu ban đầu: tên “Cây DOM”, ghi chú hai dòng “Đọc từng node.” và “Giữ cấu trúc cần thiết.”. Trang ban đầu hiển thị bản nháp chưa ghim.

### File index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Biên tập thẻ bài học</title>
  <style>
    body { max-width: 48rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.5 system-ui, sans-serif; }
    label { display: block; margin-top: 1rem; }
    input, textarea { box-sizing: border-box; width: 100%; font: inherit; }
    button { margin: .75rem .5rem 0 0; font: inherit; }
    article, aside { border: 1px solid #777; padding: 1rem; margin-top: 1rem; }
    .note { white-space: pre-wrap; overflow-wrap: anywhere; }
    .pinned { border-width: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eee;
      color: #111; padding: 1rem; }
    small { font-weight: normal; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <h1>Biên tập thẻ bài học</h1>
  <form id="editor" novalidate>
    <label for="title-input">Tên bài</label>
    <input id="title-input" name="lessonTitle" maxlength="80"
      value="Cây DOM" required>
    <label for="note-input">Ghi chú</label>
    <textarea id="note-input" name="lessonNote" maxlength="300"
      rows="4">Đọc từng node.
Giữ cấu trúc cần thiết.</textarea>
    <button type="submit">Áp dụng bản xem trước</button>
    <button id="restore" type="button">Khôi phục bản đầu</button>
  </form>
  <p id="status" role="status"></p>

  <article id="preview" aria-labelledby="preview-title">
    <h2><span id="preview-title"></span> <small id="badge">Bản nháp</small></h2>
    <p id="preview-note" class="note"></p>
    <button id="pin" type="button" aria-pressed="false">Ghim bài</button>
  </article>

  <aside id="help" aria-label="Hướng dẫn thao tác"></aside>
  <h2>Ảnh chụp dữ liệu</h2>
  <pre id="snapshot"></pre>
</body>
</html>
```

`novalidate` giúp mọi lần submit đi qua cùng kiểm tra JavaScript trong thí nghiệm. Các thuộc tính `required` và `maxlength` vẫn mô tả ý định của trường nhập, nhưng không thay bước xác thực trước khi ghi. Giới hạn độ dài là quy tắc của bài thử, không phải giới hạn API hay khuyến nghị cho mọi tên bài.

### File app.js

```js
"use strict";

(() => {
  const IDS = [
    "editor", "title-input", "note-input", "restore",
    "status", "preview", "preview-title", "preview-note",
    "badge", "pin", "help", "snapshot"
  ];
  const refs = Object.fromEntries(
    IDS.map((id) => [id, document.getElementById(id)])
  );
  const missing = IDS.filter((id) => !refs[id]);

  if (missing.length) {
    console.error("Thiếu phần tử:", missing.join(", "));
    return;
  }

  const form = refs.editor;
  const titleInput = refs["title-input"];
  const noteInput = refs["note-input"];
  const titleOutput = refs["preview-title"];
  const noteOutput = refs["preview-note"];
  const pinButton = refs.pin;
  const originalPin = pinButton;

  const initial = {
    title: titleInput.value.trim(),
    note: noteInput.value
  };

  function validate(title, note) {
    if (title.length < 1 || title.length > 80) {
      return "Tên bài cần từ 1 đến 80 đơn vị UTF-16 sau khi bỏ khoảng trắng đầu/cuối.";
    }
    if (note.length > 300) {
      return "Ghi chú vượt quá 300 đơn vị UTF-16.";
    }
    return "";
  }

  if (validate(initial.title, initial.note)) {
    console.error("Dữ liệu ban đầu không đúng hợp đồng.");
    return;
  }

  let applied = { ...initial };
  let pinned = false;
  let updateCount = 0;
  let disposed = false;

  // Chỉ mẫu cố định của nhà phát triển, không ghép dữ liệu form.
  const HELP_HTML =
    "<h3>Cách dùng bản thử nghiệm</h3>" +
    "<p>Tên và ghi chú luôn được hiển thị như <strong>văn bản</strong>.</p>" +
    "<ul><li>Áp dụng không gửi dữ liệu.</li>" +
    "<li>Khôi phục lấy bản đầu của phiên trang.</li></ul>";

  let helpMode = "static-markup";

  try {
    refs.help.innerHTML = HELP_HTML;
  } catch (error) {
    // Nếu môi trường chặn sink, tránh sink; không nới chính sách.
    helpMode = "dom-nodes";
    const heading = document.createElement("h3");
    heading.textContent = "Cách dùng bản thử nghiệm";
    const paragraph = document.createElement("p");
    paragraph.textContent =
      "Tên và ghi chú được hiển thị như văn bản; thao tác không gửi dữ liệu.";
    refs.help.replaceChildren(heading, paragraph);
    console.info("Dùng cây DOM tĩnh cho hướng dẫn:", error.name);
  }

  function report() {
    refs.snapshot.textContent = JSON.stringify({
      appliedTitle: applied.title,
      appliedNote: applied.note,
      titleText: titleOutput.textContent,
      noteText: noteOutput.textContent,
      titleElementChildren: titleOutput.children.length,
      noteElementChildren: noteOutput.children.length,
      pinIsOriginal: document.getElementById("pin") === originalPin,
      badgeStillOwned: refs.badge.parentElement === titleOutput.parentElement,
      pinned,
      updateCount,
      helpMode
    }, null, 2);
  }

  function render() {
    titleOutput.textContent = applied.title;
    noteOutput.textContent = applied.note;
    refs.badge.textContent = pinned ? "Đã ghim" : "Bản nháp";
    refs.preview.classList.toggle("pinned", pinned);
    pinButton.setAttribute("aria-pressed", String(pinned));
    pinButton.textContent = pinned ? "Bỏ ghim bài" : "Ghim bài";
    report();
  }

  function onSubmit(event) {
    event.preventDefault();
    if (disposed) return;

    const next = {
      title: titleInput.value.trim(),
      note: noteInput.value
    };
    const error = validate(next.title, next.note);

    if (error) {
      refs.status.textContent = error + " Bản xem trước cũ được giữ nguyên.";
      return;
    }

    applied = next;
    updateCount += 1;
    render();
    refs.status.textContent =
      "Đã áp dụng bản xem trước lần " + updateCount + ". Chưa lưu ra ngoài trang.";
  }

  function onPin() {
    if (disposed) return;
    pinned = !pinned;
    render();
    refs.status.textContent = pinned ? "Đã ghim bản xem trước." : "Đã bỏ ghim.";
  }

  function onRestore() {
    if (disposed) return;
    titleInput.value = initial.title;
    noteInput.value = initial.note;
    applied = { ...initial };
    pinned = false;
    updateCount = 0;
    render();
    refs.status.textContent = "Đã khôi phục dữ liệu đầu của phiên trang.";
  }

  form.addEventListener("submit", onSubmit);
  pinButton.addEventListener("click", onPin);
  refs.restore.addEventListener("click", onRestore);

  render();
  refs.status.textContent = "Sẵn sàng. Đây là bản xem trước trong bộ nhớ.";

  // Thành phần mount một lần trong trang độc lập này.
  // Nơi sở hữu vòng đời gọi dispose trước khi tháo hoặc mount lại.
  function dispose() {
    if (disposed) return;
    disposed = true;
    form.removeEventListener("submit", onSubmit);
    pinButton.removeEventListener("click", onPin);
    refs.restore.removeEventListener("click", onRestore);
  }

  return { dispose };
})();
```

Đối tượng trả về là điểm cleanup của hàm mount minh họa; trang độc lập bỏ qua nó vì không tự tháo thành phần. Nếu chuyển thành module/component dùng lại, nơi quản lý giữ kết quả của hàm mount và gọi `dispose()` trước khi tháo giao diện. Không thêm một tên toàn cục chỉ để “chứng minh đã có cleanup”.

### Lần theo một lượt dùng

1. Mở trang. Snapshot có `updateCount: 0`, `pinned: false` và hai trường `ElementChildren` bằng `0`.
2. Nhập tên “Ôn DOM & CSS”, ghi chú hai dòng, bấm áp dụng. Tên được trim, ghi chú giữ chuỗi gốc, bộ đếm tăng thành `1`.
3. Bấm ghim. `pinIsOriginal` vẫn `true`, nhãn nút và `aria-pressed` cùng đổi.
4. Áp dụng một tên mới. Nút vẫn được giữ và trạng thái ghim không mất, vì `render()` không thay cả `article`.
5. Nhập tên chỉ có dấu cách rồi áp dụng. Snapshot và preview giữ bản hợp lệ trước; thông báo lỗi giải thích không có cập nhật mới.
6. Bấm khôi phục. Dữ liệu trở lại bản đầu, ghim bị bỏ và bộ đếm về `0`.

Tên hoặc ghi chú có một chuỗi minh họa vô hại như “Dùng <strong> cho nhãn?” vẫn hiện đúng như văn bản; `preview-note.children.length` không tăng. Không cần tự chèn entity hay viết một bộ lọc HTML cho những ô nhập chỉ có quyền tạo chữ.

Nếu thêm dấu xuống dòng vào ghi chú, CSS `white-space: pre-wrap` quyết định cách nó hiện trên màn hình. Ta không thay mọi ký tự xuống dòng bằng thẻ `br` rồi phân tích lại thành HTML. Dữ liệu vẫn là một chuỗi, cách trình bày là trách nhiệm của CSS.

### Những quyết định bảo vệ hợp đồng

- **Vùng chữ có chủ sở hữu rõ.** Tên chỉ đi vào `span#preview-title`. Badge và nút không là hậu duệ của vùng bị ghi đè.
- **Chỉ một đường ghi dữ liệu ứng dụng.** Mọi preview lấy từ `applied` qua `render()`. Giá trị trong form chưa hợp lệ không âm thầm lọt vào cây preview.
- **Mẫu định dạng tĩnh tách khỏi dữ liệu.** Chỉ `HELP_HTML` đi qua `innerHTML`, đúng một lần khi mount. Thay tên bài không chạm tới vùng đó.
- **Chính sách bị chặn thì tránh sink.** Nhánh fallback dựng node tĩnh bằng DOM, không tạo policy nới quyền hay thử lại cùng chuỗi theo cách khác.
- **Ảnh chụp là giá trị, không là DOM đang sống.** JSON ghi những chuỗi và boolean đã đọc ở thời điểm render, giúp đối chiếu hai lượt dùng.

Tên `HELP_HTML` không tự tạo bảo đảm. Đường đi dữ liệu mới là điều cần review: nếu sau này ai đó nối ghi chú vào hằng này, giả định mẫu tĩnh không còn đúng. Muốn loại hoàn toàn điểm phân tích HTML, đặt hướng dẫn sẵn trong HTML ban đầu hoặc dùng duy nhất nhánh dựng node.

### Nhánh biên cần thử trong bản sao

Đổi `id="preview-note"` thành một tên khác nhưng không sửa mã. Khi tải lại, Console phải liệt kê phần tử thiếu và trang không đăng ký một nửa các handler. Đừng đổi sang ghi vào cả `preview` để che selector sai.

Trong một lượt khác, gán bằng Console một chuỗi dài `301` đơn vị vào ô ghi chú rồi submit. Bước kiểm tra JavaScript vẫn phải từ chối dù trường có `maxlength`. Khôi phục dữ liệu hợp lệ rồi bấm áp dụng để xác nhận thành phần tiếp tục hoạt động.

Giới hạn theo `String.length` là đơn vị UTF-16; một ký tự người dùng cảm nhận có thể chiếm nhiều đơn vị. Đây là hợp đồng cố định của thí nghiệm, không phải một thuật toán đếm ký tự hiển thị.

## 6. Kiểm soát rich text là một luồng riêng, không là cờ bật innerHTML

Khi sản phẩm có nội dung biên tập phong phú, hãy chốt ít nhất bốn câu hỏi:

1. Ai được phép tạo nội dung và ai có thể sửa dữ liệu ở các bước trung gian?
2. Cho phép những phần tử, thuộc tính và loại URL nào?
3. Bước làm sạch được dự án duyệt nằm ở đâu, được kiểm thử và cập nhật như thế nào?
4. Điểm chèn cuối có yêu cầu Trusted Types hoặc cơ chế khác của ứng dụng không?

Luồng chỉ hiển thị chữ không cần tự phát minh một pipeline rich text. Ngược lại, khi cho phép một phần markup, việc “đã qua JSON”, “đã kiểm tra chiều dài” hoặc “đã lấy từ API của mình” không đủ trả lời các câu hỏi trên.

Trusted Types giúp tập trung và cưỡng chế việc tạo giá trị tại các điểm nhận nội dung nhạy cảm trong môi trường hỗ trợ. Nó không thay việc thiết kế policy và quy tắc làm sạch. Không tạo một policy chấp nhận vô điều kiện chỉ để bỏ exception. Hãy kiểm tra yêu cầu của dự án và trình duyệt mục tiêu trước khi dựa vào cơ chế này.

Phần ví dụ chỉ cung cấp đường xử lý văn bản và một mẫu tĩnh. Nó không tuyên bố giải quyết rich text, URL liên kết tùy ý hoặc HTML của bên thứ ba. Đó là cách giữ một bài học về cập nhật DOM không biến thành một bộ xử lý nội dung chưa được thiết kế.

## 7. Chẩn đoán theo giá trị, cây và vòng đời

Khi báo lỗi “nội dung không đúng”, thu thập dữ kiện theo thứ tự sau:

| Dữ kiện cần ghi | Cách quan sát | Kết luận không nên nhảy tới |
| --- | --- | --- |
| Chuỗi ứng dụng định ghi | Snapshot kiểu chuỗi trước render | “Server chắc đã encode sai” khi chưa đối chiếu dữ liệu |
| Phần tử được chọn | ID, `localName`, quan hệ cha | “Selector đúng vì trả về một node” |
| Cấu trúc trước/sau | `children.length`, node identity, Elements | “Cùng chữ là cùng đối tượng” |
| Trạng thái hiện hành | Model, `value`, `aria-pressed` | “Attribute HTML mô tả mọi bản đang sửa” |
| Chính sách hoặc exception | Console và cấu hình triển khai | “Cần tắt chính sách để tính năng chạy” |
| Biểu diễn cuối | CSS, xuống dòng, bàn phím | “textContent không giữ dữ liệu vì nhìn không xuống dòng” |

Một số dấu hiệu thường gặp:

- Hiện literal tên entity: kiểm tra có encode trước đường Text không.
- Nút biến mất: xem phần tử nhận phép gán có bao luôn nút không.
- Nút mới hiện đúng nhưng không nhận hành vi: kiểm tra đã thay node rồi vẫn giữ listener trên node cũ.
- Mã báo thiếu phần tử: đối chiếu hợp đồng HTML và script trước khi thêm timer.
- Có lỗi Trusted Types: phân loại đúng điểm phân tích HTML và dùng đường node hoặc quy trình được duyệt.
- Hiện đúng chữ nhưng sai bố cục: kiểm tra CSS và phạm vi style, không đổi sang parse HTML chỉ để tạo xuống dòng.

Trong tất cả các ca, đổi một yếu tố ở bản sao sạch rồi ghi bằng chứng mới. Không lấy một chuỗi `innerHTML` hoặc một screenshot làm bằng chứng duy nhất cho cả cấu trúc, trạng thái và hành vi.

## Lỗi thường gặp và cách sửa

Mỗi ca dưới đây cần một fixture riêng hoặc một lần tải lại sạch. Đối chiếu cả chuỗi và quan hệ cây trước khi thay đổi API.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Tên bài có dấu ngoặc nhọn được đưa vào đường phân tích HTML dù yêu cầu chỉ là hiện chữ. | Lựa chọn API cấp quyền tạo cấu trúc không có trong hợp đồng; số phần tử con có thể thay đổi. | Ghi tên vào vùng chữ riêng bằng textContent; thử chuỗi vô hại chứa tên thẻ và xác nhận không tạo Element con. |
| Đổi tên bằng textContent trên cả article rồi nút và badge biến mất. | Setter thay toàn bộ cây con của đích, không tự đoán vùng tên. | Ghi đúng span tên; so sánh tham chiếu nút trước/sau năm lần áp dụng và bấm một lần để kiểm tra handler. |
| Gán lại innerHTML với cùng mẫu rồi tiếp tục dùng biến button cũ. | Cùng id không chuyển định danh hoặc listener; biến giữ node đã tách khỏi vùng hiện tại. | Giữ cấu trúc ổn định khi chỉ đổi chữ; nếu thật sự dựng lại, nơi sở hữu phải lấy node mới và quản lý mount/cleanup một lần. |
| Encode HTML trước khi gán textContent rồi thấy chữ như `&amp;` trên màn hình. | Đường Text không giải mã entity từ chuỗi ứng dụng; dữ liệu đã bị biến đổi thừa. | Giữ chuỗi nguyên cho đường văn bản; đối chiếu textContent bằng chuỗi mong đợi, không suy từ chuỗi serialize innerHTML. |
| Chỉ dựa vào maxlength của ô nhập rồi render ghi chú dài do mã gán. | Ràng buộc giao diện không thay kiểm tra dữ liệu tại điểm ghi; model và preview có thể nhận giá trị ngoài hợp đồng. | Kiểm tra tên và ghi chú trước khi đổi applied; thử 300 và 301 đơn vị UTF-16, nhánh lỗi phải giữ snapshot cũ. |
| Thay xuống dòng của ghi chú bằng markup rồi phân tích lại chỉ để giữ cách trình bày. | Trộn dữ liệu và định dạng, mở rộng không cần thiết quyền tạo cấu trúc của ghi chú. | Giữ newline trong chuỗi, dùng white-space: pre-wrap và kiểm tra riêng textContent cùng cách trình bày thực tế. |
| Khi điểm innerHTML bị chính sách từ chối thì nới chính sách để mẫu chạy. | Bỏ ràng buộc triển khai thay vì giải quyết hợp đồng; hằng tên có chữ HTML không chứng minh nguồn đã phù hợp. | Dùng markup có sẵn hoặc dựng node tĩnh như fallback; kiểm tra helpMode và đảm bảo không có policy chấp nhận mọi chuỗi. |

## Bài thực hành

Làm từng bài trên một cây thử nghiệm riêng; các chuỗi giống thẻ chỉ là dữ kiện hiển thị vô hại. Không thay dữ liệu trang sản phẩm và không cộng dồn cây đã sửa từ bài trước.

1. **Đối chiếu chữ với mẫu tĩnh.** Có hai div rỗng A và B. A phải hiện nguyên chuỗi `Học <em>DOM</em> & CSS`; B là hướng dẫn cố định của mã và cần nhấn mạnh riêng từ DOM. Chọn cách dựng cho từng vùng. Nộp textContent và số Element em của A, B; B không bắt buộc dùng innerHTML.
2. **Giữ vùng tương tác qua nhiều lần đổi nhãn.** Tạo thẻ chứa span tên bài, small badge và button có listener đếm số lần bấm. Gắn listener đúng một lần rồi đổi tên qua DOM, CSS, Sự kiện, Fetch, Biểu mẫu. Nộp tên cuối, identity của button cũ so với button hiện tại và số lượt handler sau đúng một lần bấm. Không dựng lại toàn thẻ để đổi tên.
3. **Làm trống đúng đích.** Fixture độc lập có article chứa h2 với tên “Cây DOM”, p ghi chú “Ôn từng node.” và button “Ghim”. Giữ tham chiếu cả ba, làm trống riêng ghi chú. Nộp số childNodes của p, việc p có còn trong article và kết quả so sánh tham chiếu h2/button trước sau; giải thích vì sao không xóa file HTML hay chính p.
4. **Kiểm tra biên trước khi áp dụng.** Trong một bản sao sản phẩm mẫu, lấy snapshot đầu. Lần lượt thử tên 80 chữ A với ghi chú 300 chữ B; rồi tên 81 chữ A; rồi tên hợp lệ “Ôn DOM” nhưng ghi chú 301 chữ B. Gán giá trị bằng mã để kiểm tra không phụ thuộc maxlength. Nộp số lần áp dụng thành công, updateCount cuối và bản preview cuối. Sau đó thử một lượt hợp lệ để kiểm tra phục hồi.
5. **Thiết kế thay thế cho hướng dẫn tĩnh.** Một thành phần chỉ cần h3 “Cách dùng” và p “Dữ liệu ở trong trang.”, không cần HTML từ nguồn khác. Viết cách dựng hai node mà không dùng điểm phân tích HTML; thay đúng vùng help, giữ vùng preview và button có id `keep` ngoài nó; lấy savedButton trước khi đổi help. Nộp thứ tự hai con của help, textContent của từng con và một phép kiểm tra button vẫn là node đã giữ. Nêu chỗ gọi cleanup nếu thành phần bị tháo/mount lại.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. A dùng `a.textContent = "Học <em>DOM</em> & CSS"`: chuỗi đọc lại đúng nguyên đầu vào và số em bằng 0. B có thể dựng Text “Học ”, Element em chứa “DOM”, Text “ & CSS”; textContent là “Học DOM & CSS” và có 1 em. Hai vùng có cùng ý nghĩa gần nhau nhưng quyền tạo cấu trúc khác nhau; không lấy dữ liệu của A nối vào mẫu của B.
2. Ghi từng tên bằng textContent của span, không ghi vào h2 nếu badge nằm trong h2. Tên cuối là “Biểu mẫu”, button cũ bằng button hiện tại và handler chạy đúng 1 lần. Listener được đăng ký ngoài render nên năm lần đổi nhãn không tạo năm lần xử lý. Identity và số lượt handler phải kiểm tra riêng.
3. Gán `note.textContent = ""` cho p ghi chú đã sở hữu. p có 0 childNodes, vẫn có parent là article; h2 và button giữ nguyên identity. Setter thay nội dung con, không xóa phần tử nhận lệnh. Ghi vào article sẽ thay sai phạm vi và không đạt yêu cầu giữ nút.
4. Chỉ lượt đầu hợp lệ; updateCount bằng 1, tên preview là 80 chữ A và ghi chú là 300 chữ B. Hai lượt sau không đổi applied, preview hoặc snapshot dù thông báo lỗi thay đổi. Một lượt hợp lệ tiếp theo “Ôn DOM” với ghi chú ngắn đưa updateCount lên 2 và thay preview. Kiểm tra tính bằng độ dài chuỗi JavaScript, không phải số ký tự người dùng cảm nhận.
5. Một cách dựng đủ đầu ra:

```js
const heading = document.createElement("h3");
heading.textContent = "Cách dùng";
const paragraph = document.createElement("p");
paragraph.textContent = "Dữ liệu ở trong trang.";
help.replaceChildren(heading, paragraph);
console.log(help.children[0] === heading);   // true
console.log(help.children[1] === paragraph); // true
console.log(document.getElementById("keep") === savedButton); // true
```

Hai con có thứ tự h3 rồi p, đọc lại đúng hai chuỗi đã cho. Biến help và savedButton phải do phần mount của fixture cung cấp trước khi cập nhật. Nơi quản lý giữ kết quả mount và gọi dispose trước khi tháo hoặc mount lại; thay help không cần gắn lại listener của button ngoài vùng đó.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo cách diễn giải và phạm vi ghi, không chỉ nêu tên API.

1. Vì sao textContent đọc từ một phần tử không phải phép đo mọi chữ người dùng đang nhìn thấy, dù kết quả là chuỗi?
2. Nếu textContent và innerHTML đều được gán lên cả thẻ chứa nút, vì sao đổi sang textContent chưa đủ bảo đảm nút được giữ?
3. Gán lại cùng một mẫu tĩnh có cùng id bằng innerHTML có chuyển listener đã gắn trên node cũ sang node mới không? Cần kiểm tra gì ngoài chuỗi HTML?
4. Vì sao tên hằng HELP_HTML hoặc nguồn API nội bộ chưa đủ xác nhận một chuỗi được phép đi vào điểm phân tích HTML?
5. Ghi chú có newline và được gán bằng textContent nhưng không thấy xuống dòng trên màn hình. Lớp nào cần kiểm tra trước? Có nên đổi sang phân tích HTML chỉ từ dấu hiệu ấy không?
6. Sau một lần nhập sai, thông báo lỗi mới xuất hiện nhưng snapshot và preview giữ giá trị cũ. Đây có phải lỗi render không? Điều kiện nào của sản phẩm mẫu giải thích kết quả?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Nó đọc dữ liệu Text trong cây theo hợp đồng node, không lọc mọi Text theo CSS hay tự thêm xuống dòng từ bố cục. Whitespace nguồn và nội dung ẩn có thể ảnh hưởng chuỗi; yêu cầu về rendering cần bằng chứng riêng.
2. Setter trên Element thay toàn bộ con của đích. Khác biệt về parse không thay yêu cầu chọn vùng ghi: phải nhắm vào span tên hoặc p ghi chú để giữ button và badge ngoài vùng đó.
3. Không. Node mới có cùng id vẫn khác đối tượng. So sánh identity, quan hệ cha hiện tại và số lượt handler sau một tương tác; HTML serialized giống nhau không kiểm chứng được các điểm này.
4. Cần lần theo nguồn và mọi bước ghép dữ liệu, hợp đồng markup cùng chính sách tại sink. Tên biến không cưỡng chế tính bất biến của đường dữ liệu; API nội bộ có thể mang dữ liệu do người khác nhập. Nếu chỉ cần chữ, chọn đường Text thay vì tự nhận quyền tạo HTML.
5. Kiểm tra chuỗi còn newline rồi kiểm tra CSS white-space và vùng hiển thị. Dùng pre-wrap khi đó là yêu cầu trình bày; không mở rộng quyền tạo markup chỉ để xử lý một vấn đề CSS.
6. Không nếu đó là nhánh bị từ chối theo hợp đồng. Sản phẩm chỉ đổi applied và gọi render sau khi cả tên lẫn ghi chú hợp lệ; trạng thái lỗi giải thích rằng không có bản xem trước mới. Cần thử lượt hợp lệ tiếp theo để xác nhận đường phục hồi.

</details>

## Checklist nghiệm thu

- [ ] Mỗi vùng đầu ra được phân loại rõ là chữ, cây node có chủ đích hay nội dung định dạng có pipeline riêng.
- [ ] Tên và ghi chú của form chỉ đi qua đường Text, không nối vào HELP_HTML hoặc điểm phân tích HTML khác.
- [ ] Vùng ghi tên không bao badge, button hoặc control cần giữ.
- [ ] Chuỗi giống thẻ vô hại được đọc lại nguyên vẹn và không tạo Element con ngoài ý muốn.
- [ ] Sau nhiều lượt áp dụng, button giữ identity và một lần bấm chỉ gọi một listener đã đăng ký.
- [ ] Tên trống, tên 81 đơn vị và ghi chú 301 đơn vị bị từ chối trước khi đổi applied.
- [ ] Nhánh lỗi giữ preview/snapshot hợp lệ cũ và lượt hợp lệ tiếp theo vẫn cập nhật được.
- [ ] Newline được kiểm tra trong dữ liệu và CSS riêng, không giải quyết bằng cách ghép markup từ ghi chú.
- [ ] Thiếu một phần tử bắt buộc làm khởi tạo dừng trước khi gắn handler; chính sách sink không bị nới để chạy mẫu.
- [ ] Nơi sở hữu vòng đời giữ cleanup khi dùng lại thành phần và gọi trước khi tháo/mount lại.

## Ghi nhớ

Chọn đường Text khi dữ liệu có ý nghĩa là chữ. Chọn thao tác dựng node khi cần cấu trúc có chủ đích. Với một điểm phân tích HTML, phải mô tả được nguồn dữ liệu và ràng buộc mà nó tuân thủ. Sau đó kiểm chứng phạm vi thay thế và hành vi của node còn lại, vì đúng nội dung chưa đồng nghĩa đúng vòng đời.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Node.textContent](https://dom.spec.whatwg.org/#dom-node-textcontent) — tra cách đọc text, thay toàn bộ con và hành vi khác nhau theo loại node.
- [WHATWG HTML Standard: The innerHTML property](https://html.spec.whatwg.org/multipage/dynamic-markup-insertion.html#the-innerhtml-property) — tra phân tích fragment, serialize và ràng buộc của điểm nhận markup.
- [WHATWG HTML Standard: innerText và outerText](https://html.spec.whatwg.org/multipage/dom.html#the-innertext-idl-attribute) — đối chiếu văn bản gắn với rendering, không dùng nó thay mọi hợp đồng dữ liệu.
- [W3C Trusted Types](https://www.w3.org/TR/trusted-types/) — tìm hiểu giá trị kiểu tin cậy, policy và cơ chế cưỡng chế tại các sink; kiểm tra tình trạng bản đặc tả và hỗ trợ trước khi triển khai.
