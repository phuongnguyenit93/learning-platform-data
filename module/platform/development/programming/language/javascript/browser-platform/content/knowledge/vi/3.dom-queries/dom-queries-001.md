# Tìm phần tử bằng getElementById và các phương thức getElementsBy

> **Trọng tâm:** Chọn truy vấn bằng gốc cây, dữ kiện khớp và hình dạng kết quả trước khi viết thao tác cập nhật. Nguyên tắc cốt lõi là tách việc tìm được node khỏi thời điểm xử lý và trạng thái hiển thị; một collection sống không tự kết xuất giao diện và một ảnh chụp tham chiếu không đóng băng nội dung node.

## Mục tiêu học tập

- Chọn đúng giữa một phần tử theo ID và nhóm phần tử theo tag, class hoặc name.
- Dự đoán số kết quả khi thay gốc từ Document sang Element và phân biệt con trực tiếp với hậu duệ.
- Kiểm tra riêng kết quả `null`, collection rỗng và phần tử khớp nhưng đang ẩn.
- Xử lý toàn bộ nhóm ban đầu mà không bỏ sót khi đổi class hoặc tháo thành viên của collection sống.
- Tạo báo cáo phân biệt view sống, mảng tham chiếu và dữ liệu primitive tại mốc chụp.

## Bối cảnh và phạm vi

Một màn hình quản lý bài học có thể có nhiều danh sách, nhiều nút và nhiều biểu mẫu. Trước khi viết lệnh đổi giao diện, cần trả lời ba câu hỏi: tìm từ gốc nào, tìm theo dữ kiện gì và nhận lại một phần tử hay một tập kết quả? Tên phương thức gần giống nhau không có nghĩa hợp đồng sử dụng giống nhau.

Bài học thuộc chương **Truy vấn DOM** của JavaScript Browser Platform. Ta dùng ID làm điểm vào rõ ràng, tên thẻ hoặc class để tìm trong một vùng, và `name` khi cần đối chiếu nhóm phần tử HTML trong tài liệu. Phần trọng tâm là chọn đúng phạm vi và xử lý tập kết quả đang thay đổi, không phải học cú pháp bộ chọn CSS.

## 1. Chọn phương thức theo hợp đồng cần dùng

| Lời gọi thường dùng | Dữ kiện đầu vào | Kết quả | Khi không tìm thấy |
| --- | --- | --- | --- |
| `document.getElementById("course-list")` | Giá trị ID, không có dấu `#` | Một `Element` hoặc `null` | `null` |
| `root.getElementsByTagName("button")` | Tên thẻ; `root` là Document hoặc Element | `HTMLCollection` sống | Collection có `length` bằng 0 |
| `root.getElementsByClassName("lesson pending")` | Các token class, không có dấu `.` | `HTMLCollection` sống | Collection có `length` bằng 0 |
| `document.getElementsByName("lesson-view")` | Giá trị của attribute `name` | `NodeList` sống chứa các phần tử HTML khớp tên | NodeList có `length` bằng 0 |

“Sống” nghĩa là khi cây hoặc điều kiện khớp đổi, lần đọc collection phản ánh dữ liệu mới. Nó không có nghĩa chương trình tự chạy lại hàm kết xuất giao diện.

Đừng kiểm tra collection bằng `if (items)` để suy rằng đã có phần tử. Một collection rỗng vẫn là một đối tượng truthy. Dùng `items.length`, hoặc kiểm tra kết quả của `items.item(0)`.

```js
const panel = document.getElementById("course-list");

if (panel === null) {
  console.error("Thiếu vùng course-list; chưa thể truy vấn bên trong.");
} else {
  const buttons = panel.getElementsByTagName("button");
  console.log("Số nút hiện tại:", buttons.length);
  console.log("Nút đầu hoặc null:", buttons.item(0));
}
```

`getElementsByName()` được định nghĩa riêng cho Document trong HTML Standard; không gọi `panel.getElementsByName()`. Cũng không suy rằng mọi API trả `NodeList` đều là ảnh chụp tĩnh. Phải đọc hợp đồng của chính API tạo ra nó. [HTML Standard mô tả kết quả và phạm vi của getElementsByName](https://html.spec.whatwg.org/multipage/dom.html#dom-document-getelementsbyname).


### Từ yêu cầu giao diện đến nhóm được thao tác

```mermaid
flowchart TD
    Start["Ghi gốc cây và thời điểm truy vấn"] --> Need{"Cần một điểm vào hay một nhóm?"}
    Need -->|"Một ID"| ID["getElementById với giá trị ID nguyên"]
    ID --> Found{"Kết quả khác null?"}
    Found -->|"Không"| Contract["Kiểm tra tài liệu, ID và vòng đời"]
    Found -->|"Có"| Use["Giữ tham chiếu phần tử đúng"]
    Need -->|"Nhóm theo tag hoặc class"| Scope["Chọn Document hoặc Element sở hữu vùng"]
    Scope --> Live["Nhận collection sống theo bộ lọc"]
    Need -->|"Nhóm theo name"| Names["Truy vấn Document rồi lọc hợp đồng form"]
    Names --> Live
    Live --> Snapshot["Chụp thành viên trước khi sửa nhóm"]
    Snapshot --> Update["Đổi class hoặc tháo đúng node"]
    Update --> Render["Đọc lại số liệu và kết xuất riêng"]
```

Hai nhánh nhóm cùng kết thúc ở một quyết định thao tác: cố định thành viên của lượt xử lý khi chính thao tác sẽ đổi điều kiện khớp. Nếu chỉ cần báo số hiện hành, có thể đọc view sống; nếu cần báo lịch sử, phải chụp giá trị tại mốc cần ghi.

## 2. ID là dữ kiện định danh, không phải một bộ chọn

Với `<p id="lesson-status">`, chuỗi truyền vào là `"lesson-status"`, không phải `"#lesson-status"`. Việc so ID phân biệt chữ hoa và chữ thường. Đặt ID duy nhất trong phạm vi tài liệu giúp một điểm vào không bị phụ thuộc vào thứ tự những bản sao ngoài ý muốn.

```js
const status = document.getElementById("lesson-status");
const wrongToken = document.getElementById("#lesson-status");

console.log(status === null);      // Phụ thuộc tài liệu đang kiểm tra.
console.log(wrongToken === null);  // true nếu không có ID chứa dấu # đó.
```

Một ID có dấu `:` hay chữ số không cần biến thành CSS selector để dùng phương thức này. Truyền nguyên giá trị ID. Ngược lại, phương thức cũng không phân tích chuỗi `"panel button"` thành quan hệ giữa hai phần tử: đó chỉ là một chuỗi ID cần tìm.

Nếu tài liệu sai cấu trúc vì trùng ID, kết quả là phần tử khớp đầu tiên theo thứ tự cây; không phải một danh sách và không phải bằng chứng chỉ có một phần tử như vậy. Cách sửa là làm rõ hợp đồng HTML và ID, không dựa vào việc “trình duyệt đang trả đúng phần tử mình cần”. [MDN giải thích đầu vào, kết quả và trường hợp ID trùng](https://developer.mozilla.org/en-US/docs/Web/API/Document/getElementById).

### Tìm từ tài liệu khác với giữ một đối tượng đã tạo

```js
const draft = document.createElement("p");
draft.id = "local-draft-note";
draft.textContent = "Đây là nút chưa được nối vào trang.";

console.log(document.getElementById("local-draft-note")); // null
console.log(draft.textContent);                         // Vẫn đọc được.
```

Đối tượng `draft` tồn tại, nhưng chưa nằm dưới gốc Document đang được tìm. Không cần append một nút chỉ để lấy lại bằng ID khi chương trình đã giữ tham chiếu của chính nó.

`Element` thông thường không có `getElementById()`. `DocumentFragment` có phương thức này để tìm trong cây con của fragment; vì vậy cũng không nên nói phương thức chỉ có trên Document. Khi xử lý component thông thường, cách dễ đọc là lấy root bằng ID từ tài liệu rồi dùng phương thức phù hợp với root đó. [DOM Standard quy định getElementById trong NonElementParentNode](https://dom.spec.whatwg.org/#interface-nonelementparentnode).

## 3. Tên thẻ và class giúp giới hạn một nhóm trong cây con

### Gốc Element không được tính là kết quả của chính truy vấn hậu duệ

Với fixture thử nghiệm sau:

```html
<section id="demo-group" class="lesson">
  <article class="lesson pending"><strong>DOM</strong></article>
  <div><article class="lesson"><strong>Sự kiện</strong></article></div>
</section>
```

```js
const group = document.getElementById("demo-group");

if (group !== null) {
  console.log(group.getElementsByClassName("lesson").length); // 2
  console.log(group.getElementsByTagName("article").length); // 2
  console.log(group.getElementsByTagName("strong").length);  // 2
}
```

`section` cũng có class `lesson` nhưng không được cộng vào kết quả tìm hậu duệ từ chính nó. Bài “Sự kiện” vẫn được tìm thấy dù nằm qua một `div`: hậu duệ không chỉ gồm con trực tiếp. Nếu nghiệp vụ chỉ nhận các con trực tiếp, hãy chọn API hoặc lọc quan hệ tương ứng, đừng coi một tổng hậu duệ là tổng con trực tiếp.

Với HTML thông thường, truyền tên thẻ như `"button"` hoặc `"li"`; không truyền chuỗi `"<button>"`. Giá trị `"*"` tìm mọi phần tử hậu duệ, thường quá rộng cho một hợp đồng giao diện cụ thể. Khi làm việc với SVG/XML và tên có quy tắc hoa–thường khác, cân nhắc `getElementsByTagNameNS()` với namespace/local name thay vì áp quy tắc tên thẻ HTML cho mọi trường hợp. [MDN mô tả phạm vi và lưu ý tên thẻ trong HTML/SVG](https://developer.mozilla.org/en-US/docs/Web/API/Element/getElementsByTagName).

### Nhiều class trong một chuỗi là điều kiện đồng thời

```js
const pending = group.getElementsByClassName("lesson pending");
const sameCondition = group.getElementsByClassName("pending lesson");

console.log(pending.length);       // 1 trên fixture ở trên.
console.log(sameCondition.length); // 1, thứ tự token không đổi điều kiện.
```

Chuỗi trên yêu cầu phần tử có **cả** `lesson` và `pending`. Nó không có nghĩa “lấy phần tử pending bên trong phần tử lesson”. Không thêm dấu chấm, dấu phẩy hoặc toán tử CSS vào đối số. Ví dụ `".lesson"` tìm token class có dấu chấm trong tên, không phải class `lesson` của fixture. Dùng class viết nhất quán và khai báo doctype chuẩn để tránh phụ thuộc hành vi quirks của tài liệu cũ. [MDN có ví dụ về token class và collection cập nhật trực tiếp](https://developer.mozilla.org/en-US/docs/Web/API/Element/getElementsByClassName).

Một phần tử bị `hidden` vẫn có thể khớp class hoặc tên thẻ. Các phương thức này không hứa “chỉ lấy thứ người dùng nhìn thấy”. Tách điều kiện thuộc cây và điều kiện hiển thị khi đặt tên số liệu.

## 4. Phân biệt collection sống, tham chiếu phần tử và ảnh chụp thành viên

Giả sử `list` đang có ba phần tử mang class `pending`. Đoạn mã sau có thể bỏ sót phần tử:

```js
const pending = list.getElementsByClassName("pending");

for (let i = 0; i < pending.length; i += 1) {
  pending.item(i).classList.remove("pending");
}
```

Sau lần đầu bỏ class, phần tử vừa sửa rời kết quả; các phần tử còn lại đổi chỉ số. Tăng `i` lúc đó có thể vượt qua phần tử mới chuyển lên vị trí 0. Đây là lỗi của việc thay điều kiện thành viên trong lúc duyệt tiến một view sống, không phải class không đổi.

Khi ý định là xử lý đúng những thành viên ở đầu thao tác, chụp thành viên trước:

```js
const pending = list.getElementsByClassName("pending");
const batch = Array.from(pending);

for (const item of batch) {
  item.classList.remove("pending");
}

console.log(pending.length); // 0 nếu không có mã khác thêm phần tử khớp.
console.log(batch.length);   // Vẫn là số thành viên được chụp.
```

`batch` chứa tham chiếu đến cùng các Element, không phải bản sao DOM. Đổi text hoặc class qua một tham chiếu vẫn đổi chính phần tử đó. Nếu sau này tháo phần tử khỏi tài liệu, mảng vẫn có thể giữ tham chiếu; `isConnected` cho biết trạng thái nối lúc đọc, không tự xóa phần tử khỏi mảng.

Nếu cần lưu báo cáo không đổi theo DOM về sau, chụp các giá trị primitive ngay lúc lập báo cáo:

```js
const report = Array.from(list.getElementsByClassName("lesson"), (item) => ({
  id: item.id,
  title: item.getElementsByTagName("strong").item(0)?.textContent ?? "",
  pending: item.classList.contains("pending"),
}));
```

Collection không phải Array; không mặc định có `.map()` hay `.filter()` trên `HTMLCollection`. `Array.from()` là cách rõ ràng để dùng các thao tác mảng. Khi truy cập chỉ số vượt phạm vi, `.item(index)` trả `null`, còn truy cập chỉ số thông thường trả `undefined`; kiểm tra trước khi gọi phương thức của phần tử. [MDN trình bày giao diện HTMLCollection và lưu ý khi cây thay đổi](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCollection).

## 5. Sản phẩm mẫu: bảng bài học có phạm vi truy vấn rõ ràng

### Dữ kiện, hành vi và đầu ra

Tạo hai file dưới đây trong một thư mục thử nghiệm riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần API, thư viện hoặc dữ liệu thật. Trang quản lý tối đa 12 bài, mỗi tên có 1–60 đơn vị UTF-16 sau khi trim; đây là quy tắc của ví dụ, không phải giới hạn của DOM.

Đầu vào ban đầu gồm ba bài: “Cây DOM” và “Sự kiện” chưa xong, “Biểu mẫu” đã xong. Một bài ở vùng phụ bên ngoài có cùng class để kiểm tra phạm vi. Một input ngoài biểu mẫu dùng cùng `name` với nhóm radio, giúp thấy `name` không tự giới hạn theo form.

Trang cần:

- Đếm riêng tổng bài trong bảng, số chưa xong và số đang hiển thị.
- Thêm bài, đổi trạng thái từng bài, đánh dấu cả nhóm hoặc xóa bài đã xong.
- Dùng một collection sống cho tổng bài và một collection sống cho bài pending.
- Chụp danh sách tham chiếu để quan sát nó khác collection sống ra sao.
- Đổi bộ lọc chỉ đổi `hidden`; không nhầm số đang hiển thị với số khớp truy vấn.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát truy vấn DOM</title>
  <script src="./app.js" defer></script>
</head>
<body>
  <main>
    <h1>Bảng bài học</h1>
    <form id="lp-form">
      <p>
        <label for="lp-title">Tên bài mới</label>
        <input id="lp-title" name="title" maxlength="60" required>
        <button type="submit">Thêm bài</button>
      </p>
      <fieldset>
        <legend>Hiển thị</legend>
        <label>
          <input type="radio" name="lesson-view" value="all" checked>
          Tất cả
        </label>
        <label>
          <input type="radio" name="lesson-view" value="pending">
          Chưa xong
        </label>
      </fieldset>
    </form>
    <p id="lp-message" role="status"></p>
    <p><output id="lp-summary"></output></p>
    <ul id="lp-list" aria-label="Bài trong bảng"></ul>
    <p>
      <button id="lp-finish" type="button">Đánh dấu tất cả xong</button>
      <button id="lp-remove" type="button">Xóa bài đã xong</button>
      <button id="lp-capture" type="button">Chụp danh sách tham chiếu</button>
    </p>
    <pre id="lp-inspection" aria-label="Dữ liệu quan sát"></pre>
  </main>
  <aside>
    <h2>Vùng phụ, không thuộc bảng</h2>
    <ul><li class="lesson pending"><strong>Bài bên ngoài</strong></li></ul>
    <form id="other-form">
      <label>Giá trị trùng name ở form khác
        <input name="lesson-view" value="unrelated">
      </label>
    </form>
  </aside>
</body>
</html>
```

File `app.js`:

```js
(() => {
  "use strict";

  const doc = document;
  const contract = [
    ["form", "lp-form", "FORM"],
    ["title", "lp-title", "INPUT"],
    ["list", "lp-list", "UL"],
    ["message", "lp-message", "P"],
    ["summary", "lp-summary", "OUTPUT"],
    ["inspection", "lp-inspection", "PRE"],
    ["finish", "lp-finish", "BUTTON"],
    ["remove", "lp-remove", "BUTTON"],
    ["capture", "lp-capture", "BUTTON"],
  ];
  const ui = {};

  for (const [key, id, tag] of contract) {
    const element = doc.getElementById(id);
    if (element === null || element.tagName !== tag) {
      console.error(`Thiếu hoặc sai loại phần tử: ${id}`);
      return;
    }
    ui[key] = element;
  }

  const namedViews = doc.getElementsByName("lesson-view");
  const modeControls = Array.from(namedViews).filter((element) =>
    element.tagName === "INPUT" &&
    element.type === "radio" &&
    element.form === ui.form
  );
  if (modeControls.length !== 2 ||
      !modeControls.some((element) => element.value === "all") ||
      !modeControls.some((element) => element.value === "pending")) {
    console.error("Nhóm radio không đúng hợp đồng all/pending.");
    return;
  }

  const lessons = ui.list.getElementsByClassName("lesson");
  const pending = ui.list.getElementsByClassName("lesson pending");
  const done = ui.list.getElementsByClassName("lesson done");
  let captured = [];
  let nextId = 1;

  function setDone(row, completed) {
    row.classList.toggle("done", completed);
    row.classList.toggle("pending", !completed);
    const button = row.getElementsByTagName("button").item(0);
    button.textContent = completed ? "Đưa về chưa xong" : "Hoàn thành";
  }

  function addLesson(title, completed) {
    const row = doc.createElement("li");
    row.id = `lp-lesson-${nextId}`;
    nextId += 1;
    row.className = "lesson";
    const label = doc.createElement("strong");
    label.textContent = title;
    const button = doc.createElement("button");
    button.type = "button";
    row.append(label, " ", button);
    setDone(row, completed);
    button.addEventListener("click", () => {
      setDone(row, row.classList.contains("pending"));
      ui.message.textContent = "Đã đổi trạng thái một bài trong bảng.";
      render();
    });
    ui.list.append(row);
  }

  function render() {
    const mode = modeControls.find((element) => element.checked)?.value;
    const currentRows = Array.from(lessons);
    for (const row of currentRows) {
      row.hidden = mode === "pending" && !row.classList.contains("pending");
    }
    const visible = currentRows.filter((row) => !row.hidden).length;
    ui.summary.textContent =
      `Trong bảng: ${lessons.length}; chưa xong: ${pending.length}; ` +
      `đang hiển thị: ${visible}.`;
    ui.finish.disabled = pending.length === 0;
    ui.remove.disabled = done.length === 0;
    ui.inspection.textContent = JSON.stringify({
      scopedLessonCount: lessons.length,
      documentLessonCount: doc.getElementsByClassName("lesson").length,
      scopedButtonCount: ui.list.getElementsByTagName("button").length,
      documentNameCount: namedViews.length,
      radioCountInThisForm: modeControls.length,
      capturedMembershipCount: captured.length,
      capturedNodesNow: captured.map((row) => ({
        id: row.id,
        title: row.getElementsByTagName("strong").item(0).textContent,
        connected: row.isConnected,
        pending: row.classList.contains("pending"),
      })),
    }, null, 2);
  }

  ui.form.addEventListener("submit", (event) => {
    event.preventDefault();
    const title = ui.title.value.trim();
    if (title.length < 1 || title.length > 60) {
      ui.message.textContent = "Tên phải có 1–60 đơn vị UTF-16 sau khi trim.";
      return;
    }
    if (lessons.length >= 12) {
      ui.message.textContent = "Bảng thử nghiệm chỉ nhận tối đa 12 bài.";
      return;
    }
    addLesson(title, false);
    ui.title.value = "";
    ui.message.textContent = "Đã thêm một bài chưa xong.";
    render();
  });

  ui.finish.addEventListener("click", () => {
    const batch = Array.from(pending);
    for (const row of batch) {
      setDone(row, true);
    }
    ui.message.textContent = `Đã đánh dấu xong ${batch.length} bài.`;
    render();
  });

  ui.remove.addEventListener("click", () => {
    const batch = Array.from(done);
    for (const row of batch) {
      row.remove();
    }
    ui.message.textContent = `Đã xóa ${batch.length} bài đã xong khỏi bảng thử.`;
    render();
  });

  ui.capture.addEventListener("click", () => {
    captured = Array.from(lessons);
    ui.message.textContent = "Đã chụp thành viên; các mục vẫn là tham chiếu DOM.";
    render();
  });

  for (const control of modeControls) {
    control.addEventListener("change", render);
  }

  addLesson("Cây DOM", false);
  addLesson("Sự kiện", false);
  addLesson("Biểu mẫu", true);
  render();
})();
```

### Chạy một chuỗi đối chứng rõ ràng

1. Tải trang mới. Summary phải là 3 bài trong bảng, 2 chưa xong, 3 đang hiển thị. JSON có `documentLessonCount: 4`, vì truy vấn toàn tài liệu còn thấy bài ở vùng phụ. Số input cùng name là 3 nhưng radio thuộc form cần dùng chỉ có 2.
2. Bấm “Chụp danh sách tham chiếu”. Số thành viên chụp là 3. Thêm bài “Fetch”: số bài trong bảng thành 4, còn số thành viên chụp vẫn là 3.
3. Chọn “Chưa xong”. Bảng có 4 bài khớp class `lesson`, 3 bài đang hiển thị; bài “Biểu mẫu” vẫn tồn tại trong collection nhưng bị ẩn.
4. Bấm “Đánh dấu tất cả xong”. Số pending thành 0 và bộ lọc pending không hiển thị hàng nào. Ba đối tượng đã chụp vẫn hiện trong JSON, nhưng `pending` của chúng lúc này là `false`.
5. Bấm “Xóa bài đã xong”. Trong bảng không còn bài, nhưng vùng phụ vẫn còn “Bài bên ngoài”. Ba tham chiếu đã chụp chưa biến mất; các giá trị `connected` của chúng trở thành `false`.
6. Bấm chụp lại khi bảng rỗng: mảng chụp mới có 0 mục. Việc thay mảng cũng bỏ các tham chiếu mà bản chụp cũ giữ; ví dụ không lưu chúng trong một nhật ký tăng vô hạn.

Các số trên giả định không có mã khác sửa fixture trong lúc thử. Nếu người học tự thay HTML bằng DevTools, hãy tải lại để có cùng mốc xuất phát trước khi so sánh.

### Vì sao thiết kế như vậy?

- **Tách gốc trước, chọn nhóm sau.** ID chỉ tìm những phần tử nền tảng của widget. Các collection thao tác trên bài đều bắt đầu tại `ui.list`, không xóa bài ngoài vùng phụ.
- **Giữ view sống nhưng chụp từng lô sửa.** `pending` và `done` được giữ lại để đọc trạng thái mới; trước khi đổi class hoặc tháo node, `Array.from()` cố định thành viên của lượt thao tác.
- **Lọc kết quả `name` theo hợp đồng form.** Tên giống nhau trong tài liệu không đảm bảo đó là nhóm điều khiển của widget. Ví dụ xác nhận cả loại input, loại radio, form sở hữu và các giá trị mong đợi.
- **Chỉ dữ liệu đếm được mới gọi là đã cập nhật.** `render()` được gọi sau mỗi thao tác; live collection không tự đổi nội dung `<output>`. Số khớp và số hiển thị là hai cột khác nhau.
- **Dữ liệu người dùng đi vào text.** Tên bài được gán bằng `textContent`. Đây là nhãn cần hiển thị, không phải một đoạn markup cần diễn giải.

**Nhánh biên:** nhập toàn dấu cách. Submit bị handler từ chối, số bài không tăng và không tạo ID mới. Khi đạt 12 bài, thêm lần nữa cũng không tạo hàng thứ 13. Trong bản sao khác, đổi `id="lp-list"` thành một tên khác: chương trình phải ghi lỗi khởi tạo rồi dừng trước khi gắn hành vi. Không sửa bằng cách gọi phương thức trên `null`, hoặc biến phần tử bắt buộc thành “tùy chọn” để che lỗi HTML.

## 6. Phạm vi cây, thời điểm và vòng đời vẫn cần được xác định

Các phương thức tìm trong cây của đối tượng nhận lời gọi, không tự đi sang Document của iframe hay xuyên qua shadow tree. Nếu một widget chuyển vào iframe hoặc Web Component, hãy chọn đúng root và hợp đồng của API hỗ trợ root ấy; đừng chỉ thay một chuỗi ID rồi kỳ vọng tìm được ở mọi nơi.

`defer` trong ví dụ giúp mã đọc các phần tử HTML ban đầu sau khi parser đã tạo chúng. Nó không hứa các phần tử mà một lượt Fetch về sau mới tạo sẽ có sẵn. Với một phần tử động, tạo hoặc nhận nó ở đâu thì cân nhắc giữ tham chiếu và gọi bước nối hành vi tại đó. Dùng timer cố định để “đợi chắc” chỉ làm nguyên nhân khó quan sát hơn.

Một collection gắn với root cũ không tự chuyển sang root mới cùng ID. Nếu chương trình thay cả `ul` bằng một `ul` khác, các tham chiếu `ui.list` và các collection đang giữ vẫn thuộc đối tượng cũ. Component cần một vòng đời rõ: khởi tạo lại với root mới, hoặc bảo toàn root và chỉ thay các con đúng dự định.

Trong ví dụ, các hàng được tạo bởi ứng dụng luôn có đúng một `strong` và một `button`; vì vậy các helper bên trong có thể dựa vào hợp đồng đó. Khi dùng HTML từ nguồn khác, cần xác nhận hợp đồng trước khi truy cập `.item(0).textContent`. Không biến giả định cục bộ thành quy tắc rằng mọi `li` trên trang đều có cấu trúc này.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Truyền `"#lp-list"` cho `getElementById()`, hoặc bỏ kiểm tra `null` rồi gọi tiếp. | Đầu vào là giá trị ID, không phải CSS selector; khi không có ID chứa dấu #, kết quả là `null` và phép gọi sau bị lỗi. | Truyền `"lp-list"`, xác nhận đúng Document và đúng thời điểm rồi kiểm tra loại phần tử trước khi gắn handler. |
| Dùng `document.getElementsByClassName("lesson")` để xóa bài của riêng widget. | Gốc quá rộng nên nhóm chứa cả bài ở vùng phụ; thao tác đúng cú pháp vẫn có thể sửa nhầm vùng. | Lấy root widget rồi truy vấn dưới root ấy; chạy lại và khẳng định bài bên ngoài vẫn còn nguyên. |
| Xem kết quả tìm tag hoặc class là danh sách con trực tiếp, hoặc cộng luôn root. | Các phương thức trên Element xét hậu duệ, không tính chính root; node lồng sâu vẫn được tính. | Ghi `parentElement` của từng kết quả; nếu cần con trực tiếp, lọc theo `node.parentElement === root` trên nhóm đã chọn. |
| Duyệt tiến `pending` trong lúc bỏ chính class `pending`. | Nhóm sống co lại và đổi chỉ số; tăng chỉ số sau mỗi lượt có thể bỏ qua thành viên. | Chụp `Array.from(pending)` trước lượt sửa, ghi ID đã xử lý và khẳng định nhóm pending sau đó rỗng nếu không có mã khác thêm vào. |
| Dùng tổng collection để báo số đang nhìn thấy, hoặc tưởng live collection tự đổi `output`. | Điều kiện tag/class không xét `hidden`; collection cập nhật dữ liệu chứ không gọi hàm render của ứng dụng. | Đếm riêng theo chính sách hiển thị của widget và gọi render sau thao tác. Trong ví dụ, so sánh `lessons.length` với số hàng có `hidden === false`. |
| Đọc mảng `Array.from(collection)` như một bản lưu nội dung bất biến. | Thành viên của mảng cố định nhưng vẫn là cùng các đối tượng DOM; đổi chữ hoặc tháo node được phản ánh khi đọc lại từng tham chiếu. | Nếu cần lịch sử, ánh xạ ngay sang chuỗi, ID và Boolean. Đổi tên rồi tháo một hàng để so sánh view sống, mảng tham chiếu và bản chụp primitive. |
| Dùng toàn bộ `getElementsByName()` như nhóm radio của một form, hoặc gọi phương thức ấy trên Element. | Phương thức thuộc Document và không tự lọc form hay type; phần tử ngoài form cần dùng vẫn có thể cùng name. | Truy vấn Document rồi kiểm tra tag, type, `.form` và các value hợp lệ trước khi gắn hành vi; giữ input cùng name ở form phụ làm ca đối chứng. |

Khi gửi báo lỗi cho người khác, ghi cả biểu thức truy vấn, gốc và kết quả primitive như ID, length, `isConnected`. Một ảnh Console mở rộng muộn có thể khiến người đọc quan sát trạng thái hiện tại thay vì trạng thái tại thời điểm log; báo cáo primitive giúp mốc quan sát rõ hơn.

## Bài thực hành

Mỗi bài bắt đầu từ một fixture riêng trong tài liệu HTML chuẩn; không cộng dồn các lượt sửa. Những ID và nhãn dưới đây là dữ liệu thử nghiệm, không cần tài khoản hay API ngoài.

1. **Chọn gốc và điều kiện khớp.** Tạo `<section id="box" class="lesson"><article id="a" class="lesson pending"></article><div><article id="b" class="lesson"></article></div><span class="pending"></span></section>`. Với root là section, nộp ba số từ truy vấn class `"lesson"`, class `"lesson pending"` và tag `"article"`. Giải thích vì sao root không được tính, article lồng sâu vẫn được tính, và `getElementById("#box")` không lấy được section này.
2. **Sửa vòng duyệt nhóm sống.** Một `ul` có ba hàng theo thứ tự A, B, C; cả ba có class `pending`, không có mã khác sửa cây. Chạy vòng `for (let i = 0; i < pending.length; i += 1) pending.item(i).classList.remove("pending")`. Ghi ID theo thứ tự thực sự được xử lý và ID còn pending. Khôi phục fixture; nộp cách xử lý đúng cả ba thành viên ban đầu bằng ảnh chụp, kèm hai danh sách kết quả mới.
3. **Tách thành viên và giá trị.** Một list có ba hàng class `lesson`, ID `l1`, `l2`, `l3`, text lần lượt là `DOM`, `Sự kiện`, `Biểu mẫu`. Giữ view sống, chụp mảng tham chiếu và mảng primitive `{ id, title }` cùng lúc. Sau đó đổi chữ l1 thành `DOM mới` rồi tháo l1 khỏi list. Nộp length của cả ba nhóm, chữ đầu của hai bản chụp và `isConnected` của tham chiếu l1, với giả định list vẫn nằm trong tài liệu.
4. **Thiết kế phép lọc form.** Form `f1` có hai input radio cùng name `lesson-view`, value `all` và `pending`. Form `f2` có input text cùng name, value `external`. Không có phần tử cùng name khác. Nộp số phần tử từ truy vấn Document, hàm chọn đúng radio thuộc f1 và kết quả khi thiếu radio `pending`; trường hợp lỗi phải dừng trước khi gắn listener, không đổi form f2.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Ba số lần lượt là **2, 1, 2**. Root section không là hậu duệ của chính nó; a và b đều là hậu duệ, kể cả khi b đi qua một div. Chỉ a có đồng thời hai token lesson và pending; span không có lesson. Lời gọi ID phải nhận `"box"`, còn `"#box"` là một giá trị khác, không được phân tích thành selector.
2. Vòng duyệt tiến xử lý **A rồi C**, để lại **B**. Sau khi A bỏ class, B chuyển lên chỉ số 0 và C lên 1; tăng i tới 1 khiến lượt sau lấy C. Cách sửa là `const batch = Array.from(pending); for (const row of batch) row.classList.remove("pending");`. Với fixture mới, batch có ba tham chiếu A, B, C; cả ba được xử lý và nhóm pending còn 0 thành viên. Không dùng kết quả của lượt sai làm đầu vào của lượt kiểm tra đúng.
3. View sống có **2** thành viên, mảng tham chiếu có **3**, mảng primitive có **3**. Tham chiếu đầu trong mảng đọc text **DOM mới** vì nó là node đã sửa; bản primitive đầu vẫn có title **DOM** vì chuỗi được chụp trước đó. `isConnected` của node l1 là **false** sau khi tháo khỏi list. Việc giữ ba tham chiếu không kéo node trở lại giao diện.
4. Truy vấn Document có **3** phần tử. Một cách chọn theo đúng hợp đồng là:

   ```js
   function findViewRadios(doc, form) {
     const items = Array.from(doc.getElementsByName("lesson-view")).filter(
       (node) => node.tagName === "INPUT" &&
         node.type === "radio" &&
         node.form === form
     );
     if (items.length !== 2 ||
         !items.some((node) => node.value === "all") ||
         !items.some((node) => node.value === "pending")) {
       throw new Error("Thiếu hoặc sai nhóm radio all/pending.");
     }
     return items;
   }
   ```

   Với f1 đúng, hàm trả hai radio, không nhận input text của f2. Khi thiếu pending, hàm ném lỗi; caller phải dừng khởi tạo hoặc hiển thị lỗi cấu trúc trước khi đăng ký hành vi. Lọc name riêng lẻ không phát hiện đầy đủ hợp đồng này.

</details>

## Câu hỏi tự kiểm tra

Hãy giải thích theo gốc cây và hợp đồng API, không chỉ trả lời tên phương thức.

1. Một biến từ `getElementsByName()` có kiểu NodeList. Tên kiểu đó có chứng minh nhóm là tĩnh không, và khi thêm input cùng name thì length thay đổi thế nào?
2. Vì sao collection rỗng vẫn đi vào nhánh `if (items)`? Cần kiểm tra gì trước khi gọi phương thức trên mục đầu?
3. Một hàng có class lesson nhưng đang có `hidden = true`. Nó có rời `getElementsByClassName("lesson")` không? Vì sao số khớp không nên đặt tên là số hiển thị?
4. Đổi cả root list bằng một Element khác có cùng ID có làm collection đã giữ tự chuyển sang root mới không?
5. Khi tài liệu có hai phần tử trùng ID, `getElementById()` trả điều gì và vì sao kết quả đó không xác nhận HTML hợp lệ?
6. Vì sao `DocumentFragment.getElementById()` có thể tìm thấy một node mà `document.getElementById()` chưa tìm thấy, và vì sao Element thông thường không dùng cùng phương thức?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. **Không.** Hợp đồng getElementsByName quy định NodeList sống; thêm phần tử HTML cùng name vào chính tài liệu đó làm lần đọc length phản ánh thành viên mới. Phải nhìn API tạo tập hợp, không suy chỉ từ tên NodeList.
2. Collection là một đối tượng nên truthy kể cả length bằng 0. Đọc `items.length` hoặc kiểm tra `items.item(0) !== null`; không dereference mục đầu chỉ dựa vào sự tồn tại của collection.
3. **Không rời nhóm** chỉ vì hidden; phần tử vẫn có token lesson và vẫn là hậu duệ. Truy vấn này không đo mọi điều kiện trình bày. Cần định nghĩa và tính riêng số hiển thị theo chính sách widget.
4. **Không.** Collection giữ root là đối tượng cũ, không phải một quy tắc tra lại ID. Cần khởi tạo lại với root mới hoặc thiết kế giữ root và chỉ thay nội dung con.
5. Nó trả phần tử khớp đầu tiên theo thứ tự cây. Chỉ nhận một phần tử không có nghĩa tài liệu chỉ chứa một ID đó; sửa ID trùng ở hợp đồng HTML thay vì dựa vào thứ tự tình cờ.
6. Fragment sở hữu một cây con riêng, còn Document chỉ tìm trong hậu duệ của chính nó. Node trong fragment chưa được nối có thể được fragment tìm thấy nhưng không thuộc cây Document. Chuẩn cung cấp getElementById qua mixin cho Document và DocumentFragment, không cho Element thông thường; chọn phương thức theo đúng loại root.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng Document hoặc root Element của từng truy vấn trước khi thao tác.
- [ ] Truyền giá trị ID nguyên, token class hoặc tên tag đúng loại đối số, không trộn cú pháp selector.
- [ ] Kiểm tra null, loại phần tử và thời điểm có mặt của các node bắt buộc trước khi gắn listener.
- [ ] Khẳng định truy vấn hậu duệ không tính chính root và có xét phần tử lồng sâu.
- [ ] Có ca đối chứng cùng class ở ngoài widget để chứng minh thao tác không vượt phạm vi.
- [ ] Lọc name bằng form sở hữu, tag, type và value theo hợp đồng điều khiển.
- [ ] Cố định thành viên khi lượt sửa class hoặc tháo node làm đổi chính collection đang duyệt.
- [ ] Tách số khớp, số pending và số đang hiển thị; gọi render sau thay đổi.
- [ ] So sánh riêng view sống, mảng tham chiếu và dữ liệu primitive sau khi đổi chữ hoặc tháo hàng.
- [ ] Thử tên trống, giới hạn 12 bài và root bị thiếu; xác nhận giao diện không cập nhật một phần.

## Ghi nhớ

Một truy vấn chỉ trả lời theo dữ kiện, root và thời điểm của nó. Muốn thao tác đúng, tiếp tục chốt nhóm thành viên cần xử lý, kiểm tra hợp đồng của node và chủ động cập nhật báo cáo. Không thay mô hình ấy bằng timer, chỉ số collection cũ hoặc một ảnh Console mở rộng sau khi cây đã đổi.

## Tài liệu tham khảo

- [WHATWG DOM Standard: NonElementParentNode](https://dom.spec.whatwg.org/#interface-nonelementparentnode) — tra phạm vi của `getElementById`, kết quả đầu tiên theo thứ tự cây và quan hệ với Document/DocumentFragment.
- [WHATWG HTML Standard: getElementsByName](https://html.spec.whatwg.org/multipage/dom.html#dom-document-getelementsbyname) — tra tập phần tử HTML theo `name` và tính sống của NodeList trả về.
- [MDN: Document.getElementById](https://developer.mozilla.org/en-US/docs/Web/API/Document/getElementById) — đối chiếu giá trị đầu vào, `null`, phân biệt chữ hoa–thường và phần tử chưa nối vào tài liệu.
- [MDN: Element.getElementsByTagName](https://developer.mozilla.org/en-US/docs/Web/API/Element/getElementsByTagName) — tra hậu duệ trong phạm vi Element và lưu ý HTML/SVG.
- [MDN: Element.getElementsByClassName](https://developer.mozilla.org/en-US/docs/Web/API/Element/getElementsByClassName) — tra danh sách token class và hành vi khi class của thành viên đổi.
- [MDN: HTMLCollection](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCollection) — tra chỉ số, `item()`, và cách chuyển thành Array khi cần cố định thành viên để thao tác.
