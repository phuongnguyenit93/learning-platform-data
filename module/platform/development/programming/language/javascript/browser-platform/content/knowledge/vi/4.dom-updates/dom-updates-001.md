# Tạo node với createElement và createTextNode

> **Trọng tâm:** Tạo cấu trúc bằng Element và đưa tên bài vào Text, rồi công bố cây con sau khi dữ liệu đã hợp lệ. Nguyên tắc cốt lõi là giữ rõ loại node, định danh đối tượng và vùng mà tính năng sở hữu; tạo được node chưa chứng minh nó đã nối vào giao diện.

## Mục tiêu học tập

- Phân biệt tên phần tử của `createElement()` với dữ liệu chữ của `createTextNode()`.
- Dự đoán riêng `ownerDocument`, `parentNode` và `isConnected` khi dựng một cây con tách rời.
- Chọn giữa sửa `Text.data` và gán `Element.textContent` theo cấu trúc cần giữ.
- Xây một mục danh sách từ dữ liệu đã xác thực mà không tạo lại các mục cũ.
- Kiểm chứng đầu ra, nhánh từ chối và thu hồi listener bằng dữ kiện của một lượt thử.

Một giao diện danh sách cần tạo phần tử để giữ cấu trúc và tạo chữ để trình bày dữ liệu. Hai việc này liên quan nhưng không thể thay thế tùy ý cho nhau: một chuỗi tên bài học không phải tên thẻ, còn một Element chưa có cha chưa xuất hiện trong cây tài liệu đang hiển thị.

Bài học thuộc chương **Cập nhật DOM** của nền tảng JavaScript trong trình duyệt. Ta tập trung vào cách chọn loại node, tạo một cây con có chủ đích, đưa dữ liệu vào đúng vị trí rồi nối cây ấy vào vùng mà tính năng sở hữu. Không cần framework, máy chủ API hay dữ liệu thật để quan sát các hợp đồng này.

## 1. Phân biệt yêu cầu về cấu trúc với yêu cầu về chữ

Hãy bắt đầu bằng đầu ra cụ thể: một bài học có tiêu đề, thời lượng và nút xóa. Tiêu đề cần một phần tử mang ngữ nghĩa heading; nội dung của tiêu đề là chữ. Nút cần một phần tử tương tác; nhãn của nút cũng là chữ. Không nên bắt tên bài học quyết định loại phần tử cần tạo.

| Nhu cầu của giao diện | Lựa chọn trong ví dụ | Điều cần kiểm chứng |
| --- | --- | --- |
| Một mục trong danh sách có thứ tự | `document.createElement("li")` | Node có loại Element và được nối dưới `ol` dự kiến |
| Một tiêu đề bài học | `document.createElement("h3")` | Heading phù hợp với cấu trúc trang |
| Tên do người học nhập | `document.createTextNode(title)` | Chuỗi được giữ như dữ liệu chữ, không được phân tích thành các thẻ |
| Một nút thao tác | `document.createElement("button")` | Có nhãn và `type` đúng với hành vi |
| Một nhãn trạng thái chỉ có chữ | Gán `status.textContent` | Vùng trạng thái không chứa các node con cần giữ lại |

`createElement()` nhận **tên phần tử**, không nhận một đoạn HTML:

```js
const paragraph = document.createElement("p");
const label = document.createTextNode("Ôn cây DOM trong 25 phút");
paragraph.appendChild(label);

console.log(paragraph.localName); // "p" trong tài liệu HTML
console.log(label.nodeType); // 3: Text
console.log(paragraph.childNodes.length); // 1
console.log(paragraph.children.length); // 0: chưa có Element con
```

`label` là con của `paragraph`, nhưng `paragraph` vẫn chưa được nối vào trang. Việc tạo quan hệ trong cây con khác với việc đưa cây con đó vào tài liệu đang kết nối.

Không viết `document.createElement("<p>Ôn DOM</p>")`. Đối số đó không phải một tên phần tử hợp lệ và có thể gây `InvalidCharacterError`. Muốn tạo cấu trúc `p` chứa chữ, hãy thể hiện hai bước bằng hai API đúng loại. Cũng không đổi thành `createElement(title)` chỉ vì tên người học nhập tình cờ là một chuỗi hợp lệ: chương trình cần giữ quyền quyết định bộ khung giao diện.

## 2. Tạo một node chưa đồng nghĩa gắn node vào trang

Mỗi lần gọi API tạo node là một lần tạo đối tượng mới. Cùng tên thẻ và cùng dữ liệu không có nghĩa cùng định danh đối tượng:

```js
const first = document.createElement("span");
const second = document.createElement("span");
const text = document.createTextNode("DOM");

first.appendChild(text);

console.log(first === second); // false
console.log(first.ownerDocument === document); // true
console.log(first.parentNode); // null
console.log(first.isConnected); // false
console.log(text.parentNode === first); // true
console.log(text.isConnected); // false
```

Phép đọc `ownerDocument` trả lời node thuộc tài liệu nào; `parentNode` trả lời cha trực tiếp; `isConnected` mô tả việc node đang nối tới một Document. Ba câu hỏi không trùng nhau. Một Text có cha Element nhưng cả hai vẫn có thể nằm trong một cây con tách rời.

Đây là cách chuẩn bị một thẻ bài học trước khi thay đổi vùng danh sách:

1. Kiểm tra dữ liệu đầu vào, không tạo một nửa giao diện để rồi dùng nó như bằng chứng dữ liệu hợp lệ.
2. Tạo các Element với tên cố định do chương trình chọn.
3. Tạo các Text từ những chuỗi đã có ý nghĩa trong hợp đồng ứng dụng.
4. Nối các node con vào đúng cha trong cây con đang tách rời.
5. Gắn hành vi và kiểm tra những tham chiếu cần dùng.
6. Nối node gốc của cây con vào đúng danh sách đang hiển thị.

```mermaid
flowchart TD
    Input["Đọc tên và phút tại submit"] --> Validate["Kiểm tra dạng chuẩn và miền giá trị"]
    Validate --> Valid{"Hợp lệ và còn chỗ?"}
    Valid -->|Không| Reject["Báo lý do; giữ cây hợp lệ cũ"]
    Valid -->|Có| Elements["Tạo Element với tên cố định"]
    Elements --> Text["Tạo Text từ dữ liệu đã chấp nhận"]
    Text --> Detached["Ghép cây con tách rời"]
    Detached --> Events["Gắn hành vi của đúng hàng mới"]
    Events --> Publish["Nối hàng vào danh sách sở hữu"]
    Publish --> State["Ghi record số và định danh"]
    State --> Report["Tính tổng và cập nhật thông báo"]
```

Chuẩn bị tách rời giúp người viết dễ lý giải thời điểm công bố kết quả và giữ vùng hiện tại nguyên vẹn khi dữ liệu bị từ chối. Nó không tự biến mọi thao tác thành giao dịch có thể hoàn nguyên, không hứa rằng trình duyệt chỉ vẽ đúng một lần, và không thay thế việc đo hiệu năng bằng một kịch bản thật.

Trong tài liệu HTML thông thường, `createElement("H3")` được chuẩn hóa tên về chữ thường. Hãy dùng tên chữ thường, cố định trong mã cho dễ đọc. Nếu đang tạo SVG hoặc trộn các bộ từ vựng khác nhau, phải chọn API và namespace phù hợp, chẳng hạn `createElementNS()`; chỉ đổi vị trí nối node không tự biến một node HTML thành SVG. Custom Elements và tùy chọn mở rộng của `createElement()` có vòng đời riêng, nằm ngoài ví dụ dùng những phần tử HTML chuẩn trong bài này.

## 3. Text node giữ dữ liệu, không diễn giải một ngôn ngữ đánh dấu

So sánh một chuỗi mô tả định dạng với một cấu trúc được chương trình chủ động tạo:

```js
const literal = document.createElement("p");
literal.appendChild(document.createTextNode("Học <em>DOM</em> & sự kiện"));

const structured = document.createElement("p");
const emphasis = document.createElement("em");
emphasis.appendChild(document.createTextNode("DOM"));
structured.appendChild(document.createTextNode("Học "));
structured.appendChild(emphasis);
structured.appendChild(document.createTextNode(" & sự kiện"));

console.log(literal.children.length); // 0
console.log(literal.textContent); // "Học <em>DOM</em> & sự kiện"
console.log(structured.children.length); // 1
console.log(structured.textContent); // "Học DOM & sự kiện"
```

Bản thứ nhất hiển thị các dấu và tên thẻ như chữ trong một phần tử nội dung bình thường. Bản thứ hai có một `em` thực sự vì chính mã đã tạo Element đó. Cả hai đều có thể đúng, tùy yêu cầu: một tài liệu dạy HTML cần hiện nguyên ví dụ dạng chữ; một đoạn văn được thiết kế có nhấn mạnh cần một cây có `em`.

Không cần thay `<` bằng chuỗi `&lt;` trước khi đưa dữ liệu vào `createTextNode()`. Với Text node trong đoạn văn, chuỗi `"&lt;"` là bốn ký tự cần hiển thị, không phải một lệnh yêu cầu DOM đổi thành dấu `<`. Cơ chế phân tích character reference của HTML không chạy lại khi tạo Text bằng API này. Nếu Elements hiển thị dạng đã escape khi tuần tự hóa, đó cũng không chứng minh dữ liệu gốc đã bị đổi.

Đây là một ranh giới dữ liệu hữu ích, nhưng không nên gọi nó là biện pháp làm sạch cho mọi loại nội dung. Bài học chỉ đưa chuỗi vào Text nằm trong heading, đoạn văn hoặc nút thông thường. URL, CSS, tên thuộc tính và những phần tử có cách xử lý đặc thù cần hợp đồng riêng. Không lấy tính chất của Text trong `p` làm lý do cho phép dữ liệu quyết định mọi nơi đặt node hay mọi giá trị thuộc tính.

Nếu miền dữ liệu yêu cầu chuỗi, hãy xác thực ngay ở lớp ứng dụng. Đừng coi việc API có thể chuyển một giá trị thành chuỗi là kiểm tra nghiệp vụ. Ví dụ, dữ liệu thiếu tên bài học phải được báo lỗi, không biến thành chữ `"undefined"` hoặc `"null"` mà vẫn ghi nhận “đã thêm thành công”.

## 4. Chọn cách cập nhật chữ theo cấu trúc cần giữ

Với một phần tử chỉ dùng để chứa thông báo, gán `textContent` thường ngắn gọn hơn tạo và nối một Text mới. Với một cây có nhiều thành phần, cần biết phép gán sẽ thay nội dung nào.

```js
const paragraph = document.createElement("p");
const prefix = document.createTextNode("Trạng thái: ");
const value = document.createTextNode("Chưa bắt đầu");
const badge = document.createElement("strong");

badge.appendChild(value);
paragraph.appendChild(prefix);
paragraph.appendChild(badge);

value.data = "Đang học";
console.log(paragraph.children.length); // 1: strong vẫn còn
console.log(paragraph.textContent); // "Trạng thái: Đang học"

paragraph.textContent = "Đã kết thúc";
console.log(paragraph.children.length); // 0
console.log(value.parentNode === badge); // true: cây con cũ vẫn giữ quan hệ
console.log(badge.parentNode); // null: strong cũ đã bị tháo khỏi paragraph
```

Đổi `value.data` giữ nguyên Text node và các node xung quanh. Gán `paragraph.textContent` thay toàn bộ con của đoạn văn bằng nội dung chữ mới. Biến `value` không tự chuyển thành node vừa được tạo bởi phép gán. Node cũ còn có thể được tham chiếu trong JavaScript dù không còn phục vụ giao diện ở vị trí ban đầu.

Cũng không nên suy rằng tạo nhiều Text liền nhau làm chúng tự gộp thành một node duy nhất:

```js
const target = document.createElement("p");
const a = document.createTextNode("DOM");
const b = document.createTextNode(" + sự kiện");
target.appendChild(a);
target.appendChild(b);

console.log(target.childNodes.length); // 2
console.log(target.textContent); // "DOM + sự kiện"
```

Người đọc có thể thấy một dòng chữ liên tục nhưng cây có hai Text. Nếu chỉ cần một nhãn, một Text là đủ. Nếu muốn cập nhật riêng tiền tố và giá trị, giữ tham chiếu rõ ràng có thể là thiết kế có ích. Đừng ép mọi giao diện dùng cùng một cách chỉ vì chúng có cùng kết quả nhìn thấy trong một lần thử.

## 5. Sản phẩm mẫu: thêm bài học bằng cây DOM do chương trình tạo

### Dữ kiện và đầu ra

Ta tạo một bảng kế hoạch học tập chỉ sống trong tab hiện tại. Người học nhập tên bài và thời lượng, bấm thêm để nhận một mục có heading, thời lượng và nút xóa riêng. Không Fetch, không Local Storage và không gửi form ra mạng.

Quy tắc của bản thử nghiệm:

- Tên được cắt khoảng trắng hai đầu, dài từ 1 đến 60 đơn vị UTF-16.
- Thời lượng là chuỗi chữ số nguyên dạng chuẩn từ `1` đến `180`, không nhận `01`, phần thập phân hoặc chữ kèm đơn vị.
- Danh sách có tối đa 12 mục; tên bài có thể lặp vì mỗi lượt thêm là một mục riêng.
- Chỉ mã của bảng sở hữu vùng danh sách; nếu công cụ khác thêm hoặc bớt con trực tiếp, hoặc tháo một hàng mà model còn giữ, ứng dụng báo lệch cấu trúc thay vì tự xóa nội dung không biết nguồn gốc.

Đầu vào mẫu thứ nhất là `Cây DOM`, `25`; đầu vào thứ hai là `Sự kiện`, `30`. Sau hai lượt, cần có hai `li`, mỗi `li` có đúng một `h3`, một `p`, một `button`; phần tổng báo **“2 bài, tổng 55 phút.”**

Tạo hai tệp trong cùng một thư mục thử nghiệm và phục vụ bằng máy chủ HTTP tĩnh đang dùng của môi trường học tập. Không chép thử nghiệm vào dữ liệu sản phẩm.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tạo bài học bằng DOM</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 48rem; margin: 2rem auto; padding: 0 1rem; }
    form { display: grid; gap: .7rem; }
    input, button { font: inherit; padding: .5rem; }
    li { padding: .8rem; border: 1px solid #aaa; margin-block: .7rem; }
    h3 { margin-block: 0 .4rem; }
    [role="status"] { min-height: 1.5em; }
  </style>
  <script type="module" src="./app.js"></script>
</head>
<body>
  <main>
    <h1>Kế hoạch trong phiên học</h1>
    <section data-plan aria-labelledby="plan-title">
      <h2 id="plan-title">Danh sách bài học</h2>
      <form data-role="form" novalidate>
        <label for="lesson-title">Tên bài, tối đa 60 đơn vị UTF-16</label>
        <input id="lesson-title" data-role="title" type="text" maxlength="60" autocomplete="off">
        <label for="lesson-minutes">Thời lượng, số nguyên 1–180 phút</label>
        <input id="lesson-minutes" data-role="minutes" type="text" inputmode="numeric" value="25">
        <button type="submit">Thêm bài</button>
      </form>
      <p data-role="summary">0 bài, tổng 0 phút.</p>
      <p data-role="feedback" role="status"></p>
      <button data-role="clear" type="button" disabled>Xóa danh sách của phiên</button>
      <ol data-role="list"></ol>
    </section>
  </main>
</body>
</html>
```

`novalidate` giúp bản thử nghiệm đưa mọi lần submit vào cùng một bộ kiểm tra JavaScript. Người học quan sát được rõ nhánh từ chối của ứng dụng. Nó không thay thế xác thực phía máy chủ trong một sản phẩm có lưu dữ liệu; ở đây không có máy chủ nhận bài học.

### Tệp `app.js`

```js
function mountPlan(root) {
  if (!root || root.localName !== "section") {
    throw new Error("Thiếu section gốc của kế hoạch.");
  }

  const doc = root.ownerDocument;
  function requireOne(role, localName) {
    const found = root.querySelectorAll(`[data-role="${role}"]`);
    if (found.length !== 1 || found[0].localName !== localName) {
      throw new Error(`Cần đúng một ${localName} cho ${role}.`);
    }
    return found[0];
  }

  const form = requireOne("form", "form");
  const titleInput = requireOne("title", "input");
  const minutesInput = requireOne("minutes", "input");
  const summary = requireOne("summary", "p");
  const feedback = requireOne("feedback", "p");
  const clearButton = requireOne("clear", "button");
  const list = requireOne("list", "ol");
  if (list.childNodes.length !== 0) {
    throw new Error("Danh sách thử nghiệm phải bắt đầu không có mục.");
  }

  const records = new Map();
  let nextKey = 1;
  let disposed = false;

  function viewMatchesModel() {
    return list.childNodes.length === records.size &&
      Array.from(records.values()).every(({ row }) => row.parentElement === list);
  }

  function render(message) {
    let total = 0;
    for (const record of records.values()) total += record.minutes;
    summary.textContent = `${records.size} bài, tổng ${total} phút.`;
    feedback.textContent = message;
    clearButton.disabled = records.size === 0;
  }

  function buildRow(key, title, minutes) {
    const row = doc.createElement("li");
    row.dataset.lessonKey = key;

    const heading = doc.createElement("h3");
    const titleText = doc.createTextNode(title);
    heading.appendChild(titleText);

    const detail = doc.createElement("p");
    const amount = doc.createElement("strong");
    amount.appendChild(doc.createTextNode(String(minutes)));
    detail.appendChild(doc.createTextNode("Thời lượng: "));
    detail.appendChild(amount);
    detail.appendChild(doc.createTextNode(" phút."));

    const removeButton = doc.createElement("button");
    removeButton.type = "button";
    removeButton.setAttribute("aria-label", `Xóa bài ${title}`);
    removeButton.appendChild(doc.createTextNode("Xóa bài này"));

    row.appendChild(heading);
    row.appendChild(detail);
    row.appendChild(removeButton);
    return { row, removeButton, minutes };
  }

  function onSubmit(event) {
    event.preventDefault();
    if (disposed) return;
    if (!viewMatchesModel()) {
      render("Cấu trúc danh sách đã đổi ngoài ứng dụng; tải lại bản thử nghiệm.");
      return;
    }

    const title = titleInput.value.trim();
    const rawMinutes = minutesInput.value.trim();
    if (title.length < 1 || title.length > 60) {
      render("Tên bài phải có 1–60 đơn vị UTF-16 sau khi bỏ khoảng trắng hai đầu.");
      titleInput.focus();
      return;
    }
    if (!/^[1-9]\d{0,2}$/.test(rawMinutes) || Number(rawMinutes) > 180) {
      render("Nhập số nguyên dạng chuẩn từ 1 đến 180 phút.");
      minutesInput.focus();
      return;
    }
    if (records.size >= 12) {
      render("Đã đủ 12 bài; hãy xóa một bài trước khi thêm.");
      return;
    }

    const minutes = Number(rawMinutes);
    const key = String(nextKey);
    const record = buildRow(key, title, minutes);
    record.onRemove = () => {
      if (disposed) return;
      if (!viewMatchesModel() || records.get(key) !== record) {
        render("Dòng không còn đúng với kế hoạch; tải lại bản thử nghiệm.");
        return;
      }
      record.removeButton.removeEventListener("click", record.onRemove);
      record.row.remove();
      records.delete(key);
      render(`Đã xóa ${title}.`);
      titleInput.focus();
    };

    record.removeButton.addEventListener("click", record.onRemove);
    list.appendChild(record.row);
    records.set(key, record);
    nextKey += 1;
    titleInput.value = "";
    render(`Đã thêm ${title}.`);
    titleInput.focus();
  }

  function onClear() {
    if (disposed) return;
    if (!viewMatchesModel()) {
      render("Cấu trúc danh sách đã đổi; không tự xóa nội dung ngoài hợp đồng.");
      return;
    }
    for (const record of records.values()) {
      record.removeButton.removeEventListener("click", record.onRemove);
    }
    list.replaceChildren();
    records.clear();
    render("Đã xóa danh sách của phiên; có thể thêm lại.");
    titleInput.focus();
  }

  form.addEventListener("submit", onSubmit);
  clearButton.addEventListener("click", onClear);
  render("Sẵn sàng thêm bài.");

  return {
    dispose() {
      if (disposed) return;
      disposed = true;
      form.removeEventListener("submit", onSubmit);
      clearButton.removeEventListener("click", onClear);
      for (const record of records.values()) {
        record.removeButton.removeEventListener("click", record.onRemove);
      }
      records.clear();
    }
  };
}

const planRoot = document.querySelector("[data-plan]");
const planApp = mountPlan(planRoot);
```

`viewMatchesModel()` chỉ đối chiếu số Node con trực tiếp và cha của các row trong model; nó không xác nhận mọi nội dung bên trong row hay phát hiện việc đổi thứ tự các hàng. Đây là kiểm tra nhất quán có phạm vi, không phải cơ chế quan sát mọi thay đổi DOM. Trong ví dụ, chỉ controller được phép sửa vùng này; nếu sản phẩm cho nhiều nơi cùng sửa cây, cần một hợp đồng sở hữu khác rõ ràng.

Mã dùng module entry không có `async` để khởi tạo sau khi HTML ban đầu đã được phân tích. `planApp` là biến của module, không phải thuộc tính công khai của `window`. Trong trang thử nghiệm, chỉ gọi mount một lần. Nếu dùng lại như một thành phần có vòng đời trong ứng dụng, nơi quản lý cần giữ controller và gọi `dispose()` trước khi tháo vùng đó; việc dispose bỏ hành vi của phiên, không xóa các hàng đang hiển thị.

### Quan sát cây, kết quả và nhánh từ chối

1. Mở trang, xác nhận tổng là 0 và nút xóa danh sách đang bị khóa. Chưa có `li` không có nghĩa script chưa chạy; thông báo sẵn sàng là bằng chứng của việc khởi tạo.
2. Nhập `Cây DOM`, `25`, rồi bấm thêm. Trong Elements, mở `ol`: phải có một `li` chứa `h3`, `p`, `button`. `strong` trong `p` chứa chữ `25`; hai Text còn lại giữ tiền tố và hậu tố.
3. Thêm `Sự kiện`, `30`. Tổng là 55, có hai nút xóa. Bấm nút của bài đầu: chỉ mục đó bị tháo; mục Sự kiện vẫn giữ node và trạng thái của nó, tổng còn 30.
4. Nhập tên `Học <em>DOM</em>` với `15`. Heading mới phải hiện nguyên chuỗi, không có `em` con. Đây là yêu cầu hiển thị chữ, không phải một công cụ biên tập định dạng.
5. Gõ tên toàn khoảng trắng hoặc phút `01`, `25.5`, `181`. Không có mục mới; tổng và các hàng hợp lệ cũ giữ nguyên. Khi đưa phút về `25`, thao tác lại hoạt động.
6. Bấm xóa danh sách. Tổng về 0 và có thể thêm một bài mới. Khóa trong dataset không bắt buộc quay về 1 vì khóa là định danh của lượt tạo, không phải số thứ tự đang hiển thị.

Có năm quyết định đáng chú ý trong thiết kế:

- **Cấu trúc thuộc chương trình, tên bài thuộc dữ liệu.** Các tên `li`, `h3`, `p`, `strong`, `button` cố định; tên người học nhập chỉ đi vào Text và nhãn thuộc tính chữ đã chọn sẵn.
- **Đọc dữ liệu tại lúc submit.** Không giữ một bản sao tên từ khi mount rồi thêm nhầm dữ liệu cũ khi người học đã sửa input.
- **Công bố một cây con đã chuẩn bị.** `buildRow()` tạo đầy đủ các node con trước lần `appendChild()` cuối vào danh sách. Người viết có một điểm rõ ràng để kiểm tra cây chuẩn bị và một điểm để giải thích vì sao giao diện đổi.
- **Model số không nằm trong câu thông báo.** Tổng lấy từ `record.minutes`, không tách số ngược từ `strong.textContent`. Chữ là kết quả hiển thị; Map là trạng thái mà ứng dụng đang sở hữu trong phiên.
- **Không tạo lại cả danh sách sau một lượt thêm.** Hàng cũ không bị thay bằng những đối tượng tương tự. Listener của nút xóa mới chỉ gắn vào nút mới; nút cũ không bị gắn thêm mỗi lần render.

Nhánh biên quan trọng là dữ liệu bị từ chối trước khi công bố node. Trong một bản sao, gán tên quá 60 đơn vị bằng Console rồi submit; `maxlength` không phải lớp xác thực duy nhất vì gán bằng mã có thể đưa giá trị vượt quy tắc nhập. Phải thấy số mục không tăng. Khôi phục dữ liệu hợp lệ để kiểm tra phiên tiếp tục được.

Một nhánh cấu trúc khác: đổi `data-role="summary"` trong bản sao HTML rồi tải lại. Mã phải báo lỗi yêu cầu đúng một `p` cho summary, dừng trước khi gắn listener. Đừng chữa bằng timer: chờ thêm không làm một thuộc tính viết sai tự xuất hiện.

## 6. Node mới, node cũ và trách nhiệm về tham chiếu

Giữ biến sau khi tạo node là giữ một tham chiếu đến đối tượng cụ thể. Nếu cần hai phần tử độc lập, phải tạo hai đối tượng. Một node không đồng thời là con của hai cha:

```js
const left = document.createElement("div");
const right = document.createElement("div");
const label = document.createTextNode("Một đối tượng Text");
left.appendChild(label);
right.appendChild(label);

console.log(left.childNodes.length); // 0
console.log(right.firstChild === label); // true
console.log(label.parentNode === right); // true
```

`appendChild()` ở đây chuyển chính node đã có, không tạo bản sao. Nếu mỗi thẻ bài cần một nhãn riêng, hãy gọi `createTextNode()` cho từng thẻ thay vì giữ một Text dùng lại cho mọi hàng. Tương tự, gọi `createElement("button")` một lần bên ngoài vòng lặp rồi nối nhiều nơi sẽ không cho nhiều nút độc lập.

Trong sản phẩm mẫu, `buildRow()` được gọi cho mỗi lượt thêm. Mỗi record sở hữu bộ node riêng. Bỏ một hàng cần bỏ cả record và listener mà controller đã gắn, không chỉ giảm một số đếm viết tay. Sau khi bỏ, tham chiếu cũ được công cụ chẩn đoán giữ có thể vẫn đọc được dữ liệu, nhưng không nên dùng nó như bằng chứng hàng vẫn đang hiển thị.

Nếu tạo node cho một vùng thuộc iframe cùng nguồn, hãy bắt đầu từ `root.ownerDocument` của đúng vùng và kiểm chứng quyền truy cập. Lấy `document` toàn cục bất kỳ làm ngữ cảnh mặc định có thể khiến mã khó hiểu khi chuyển qua tài liệu khác. Bài này không hướng dẫn vượt ranh giới origin; nếu tài liệu không được quyền truy cập, phải chọn một hợp đồng tích hợp phù hợp thay vì cố đọc DOM.

## 7. Chẩn đoán việc tạo node bằng các điểm kiểm chứng cụ thể

Khi “đã tạo mà không thấy”, chia việc kiểm tra thành những câu hỏi có thể trả lời được:

| Điểm kiểm tra | Dữ kiện nên ghi | Kết luận không nên suy vội |
| --- | --- | --- |
| Dữ liệu | Tên sau trim, phút đã parse, kết quả kiểm tra | Chuỗi không rỗng luôn là dữ liệu hợp lệ |
| Loại node | `nodeType`, `localName` nếu có | Mọi node đều có `classList` hoặc `style` |
| Tài liệu | `ownerDocument`, URL của execution context | Node thuộc document nào thì tự hiện trong document đó |
| Quan hệ | `parentNode`, `isConnected`, gốc vùng danh sách | Có cha nghĩa là đã nối vào trang |
| Nội dung | `textContent`, `childNodes.length`, `children.length` | Nhìn thấy chữ liên tục nghĩa là chỉ có một Text node |
| Công bố | Đã tới `list.appendChild()` chưa, node đích là gì | Một response script thành công chứng minh handler đã chạy |
| Trình bày | Style thực tế, vùng cuộn và trạng thái ẩn | Có trong DOM nghĩa là chắc chắn nhìn thấy |

Ví dụ đọc an toàn trước khi kết luận lỗi nằm ở API tạo:

```js
const row = document.createElement("li");
const title = document.createElement("h3");
const text = document.createTextNode("Thử quan hệ");
title.appendChild(text);
row.appendChild(title);

console.log({
  rowType: row.nodeType,
  rowName: row.localName,
  titleCount: row.children.length,
  label: text.data,
  hasParent: row.parentNode !== null,
  connected: row.isConnected
});
```

Kết quả `connected: false` của đoạn này là đúng vì ta chưa công bố cây con. Không cần tải lại trang nhiều lần hoặc đổi tên tag ngẫu nhiên. Nếu đã nối vào một vùng cũng tách rời, node vẫn có thể chưa connected. Nếu node connected nhưng không nhìn thấy, tiếp tục sang việc kiểm tra cấu trúc và CSS đúng tầng.

Một lỗi khác là dùng `container.textContent = "Đang học"` trong `render()` của vùng chứa cả nút. Các nút bị tháo khỏi container, nhưng code vẫn giữ biến đến chúng và không báo `null`. Khi người học nói “nút biến mất sau lần cập nhật đầu”, hãy kiểm tra phép thay toàn bộ nội dung trước khi thêm listener lần thứ hai.

## Lỗi thường gặp và cách sửa

Thử mỗi ca trên fixture sạch. Ghi loại node, cha, dữ liệu và thời điểm đọc trước khi đổi mã; việc nhìn thấy chữ không chứng minh mọi quan hệ đã đúng.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Truyền markup vào `createElement()` hoặc dùng tên bài làm tên tag. | API nhận tên phần tử, không phân tích HTML; tên sai gây ngoại lệ, tên hợp lệ vẫn có thể tạo cấu trúc sai yêu cầu. | Giữ tên `li`, `h3`, `button` cố định, đưa tên bài vào Text; kiểm tra `localName` và chữ đầu ra. |
| Tạo heading rồi không thấy trong trang nên tạo lại nhiều lần. | Node hoặc tổ tiên còn tách rời; `ownerDocument` đúng không tự làm nó connected. | Nối đúng node vào vùng đích một lần; chụp `parentNode` và `isConnected` trước và sau công bố. |
| Đổi dấu `<` thành `&lt;` trước khi tạo Text trong đoạn văn. | Text không chạy HTML parser; entity tự thêm sẽ hiện như chữ thay vì giữ đầu vào ban đầu. | Truyền nguyên chuỗi đã kiểm tra vào `createTextNode()`; so sánh `text.data` với dữ liệu, không chỉ HTML tuần tự hóa. |
| Gán `textContent` cho cả hàng để cập nhật nhãn. | Mọi con của hàng bị thay, gồm nút cần giữ; biến cũ có thể vẫn trỏ tới cây đã tháo. | Sửa đúng Text hoặc vùng chỉ chứa thông báo; kiểm tra nút và heading giữ cùng tham chiếu sau cập nhật. |
| Dùng một Text hoặc button chung cho nhiều mục. | Nối node đã có chuyển chính đối tượng sang cha mới, khiến mục trước mất con. | Tạo bộ node riêng trong mỗi lần `buildRow()`; thêm hai mục và kiểm tra cả hai đủ con, tham chiếu khác nhau. |
| Tách số từ chữ hiển thị để tính tổng hoặc tạo row trước khi kiểm tra phút. | Chữ không phải model số; dữ liệu sai có thể làm lệch tổng hoặc để lại giao diện dở. | Kiểm tra toàn bộ đầu vào trước `buildRow()`, giữ `minutes` dạng số; thử `01`, `0`, `181` và xác nhận tổng cũ không đổi. |
| Tháo hàng hoặc mount lại rồi cho rằng hành vi cũ tự biến mất. | Tham chiếu và listener có thể còn được giữ; đăng ký thêm gây hai lượt xử lý cho một thao tác. | Chủ sở hữu bỏ đúng listener và kết thúc record; sau dispose, kích hoạt control cũ không được thêm mục. |

## Bài thực hành

Dùng fixture mới hoặc tải lại bản gốc trước mỗi lượt. Các tên, số và giới hạn là dữ kiện học tập, không đại diện cho dữ liệu người dùng thật.

1. **Tạo hai cấu trúc cùng chữ.** Tạo một `p` chứa một Text `"Ôn DOM hôm nay"`, và một `p` khác chứa Text `"Ôn "`, `strong` chứa Text `"DOM"`, Text `" hôm nay"`. Ghi `textContent`, `childNodes.length` và `children.length` của hai đoạn. Giải thích vì sao cùng chữ không có nghĩa cùng cây.
2. **Giữ hay thay Text.** Trong fixture mới, tạo một `strong` chứa đúng một Text `"Chưa học"` lưu vào biến `saved`. Gán `saved.data = "Đang học"`, chụp kết quả so sánh, rồi gán `strong.textContent = "Đã học"` và chụp tiếp. Nộp thêm `saved.data`, cha của nó và chữ của strong ở mốc cuối. So sánh tham chiếu cũ với `strong.firstChild` sau mỗi thao tác. Không dùng một ảnh mở rộng muộn trong Console thay cho việc chụp boolean tại lúc kiểm tra.
3. **Từ chối dữ liệu trước công bố.** Dùng bảng kế hoạch, thêm hai bài hợp lệ 25 và 30 phút. Thử thêm tên rỗng, phút `0`, `01` và `181`. Nộp bảng số mục và tổng sau từng thử. Kết quả hợp lệ cũ phải được giữ; chỉ thông báo thay đổi.
4. **Định danh của lượt tạo.** Trên bảng kế hoạch sạch, thêm hai bài `DOM / 25`. Chúng phải có hai `li` khác nhau và hai khóa khác nhau. Xóa một bài rồi so sánh tham chiếu của bài còn lại trước và sau: không cần tạo lại node còn lại để có một tổng mới.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Cả hai có cùng `textContent`. Đoạn một có một con là Text, không có Element con. Đoạn hai có ba Node con trực tiếp và một Element con là `strong`.
2. Sau gán `.data`, boolean là `true`; sau gán `strong.textContent`, boolean là `false`, Text cũ giữ `Đang học` với cha `null`, còn strong có chữ `Đã học`. Gán `.data` giữ chính Text. Gán `textContent` cho Element thay con, nên biến Text cũ không tự trỏ tới con mới. Nếu chuỗi gán là rỗng, Element không cần có Text con rỗng để biểu đạt nội dung rỗng.
3. Sau hai bài đầu là 2 mục, 55 phút. Bốn thử sai không thêm node và không đổi tổng vì dữ liệu bị chặn trước `buildRow()` và trước công bố.
4. Hai khóa ban đầu là `1`, `2`, hai mục khác nhau, tổng 50 phút; xóa một mục còn 1 mục, 25 phút. Mỗi lượt gọi tạo bộ node mới. Xóa một record không thay định danh record còn lại; các khóa biểu đạt các lượt tạo, không phải tên hay thứ tự hiện tại.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo loại node, quan hệ và điểm công bố của chương trình, không chỉ nhớ tên API.

1. Một Text có `parentNode` khác `null` nhưng `isConnected === false`. Có mâu thuẫn không, và cần biết gì về tổ tiên để giải thích?
2. Tạo Text từ `"&lt;DOM&gt;"` trong một `p` bình thường có tự đổi thành `<DOM>` không? Tầng xử lý nào không chạy lại?
3. Vì sao hai mục cùng tên và phút vẫn cần hai bộ node riêng, và vì sao tên bài không phù hợp làm khóa duy nhất trong ví dụ?
4. Chuẩn bị đầy đủ row tách rời có biến công bố thành giao dịch có rollback hoặc bảo đảm trình duyệt chỉ vẽ một lần không? Lợi ích thực tế cần tách khỏi những bảo đảm nào?
5. Controller gọi `dispose()` nhưng hàng vẫn ở trong DOM. Có thể kết luận listener còn hoạt động hoặc dữ liệu đã lưu lâu dài không?
6. Có 40 emoji, mỗi emoji trong dữ kiện này chiếm đúng 2 đơn vị UTF-16. Vì sao mã từ chối tên dù nhìn thấy 40 biểu tượng? Quy tắc 60 đo cái gì?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn. Text có thể là con của Element tách rời; cần lần quan hệ tổ tiên để biết cây có nối tới Document không. Cha trực tiếp và connectivity trả lời hai câu hỏi riêng.
2. Không. Dữ liệu giữ nguyên chuỗi entity vì `createTextNode()` không yêu cầu HTML parser đọc lại character reference. Tuần tự hóa node không chứng minh dữ liệu đã được giải mã.
3. Một node có một cha tại một thời điểm; nối lại cùng node sẽ chuyển nó thay vì tạo bản sao. Tên được phép lặp, còn khóa phải phân biệt mỗi lượt tạo để xóa đúng record.
4. Không. Chuẩn bị tách rời giúp kiểm tra cây và hoãn thay đổi vùng hiển thị tới điểm rõ ràng; nó không tự cấp giao dịch hoặc xác định số lần render. Những yêu cầu ấy cần thiết kế và đo theo kịch bản riêng.
5. Không suy được cả hai. Hợp đồng dispose bỏ listener và record nhưng không xóa hàng; có node không chứng minh còn hành vi. Không có thao tác lưu bền, nên còn DOM không chứng minh dữ liệu đã lưu ngoài phiên.
6. Tổng là 80 đơn vị UTF-16 nên vượt 60. `.length` không đếm grapheme hoặc biểu tượng mà người đọc cảm nhận; giữ đúng quy tắc đã công bố thay vì đổi giới hạn âm thầm để phép thử qua.

</details>

## Checklist nghiệm thu

- [ ] Tên Element do mã chọn cố định, dữ liệu tên bài không quyết định tag.
- [ ] Đối chiếu đúng tài liệu sở hữu, loại node và trạng thái nối trước/sau công bố.
- [ ] Hai mục trùng tên vẫn có bộ node và định danh khác nhau.
- [ ] Chữ giống ký hiệu HTML không tạo phần tử con ngoài thiết kế.
- [ ] Tên thiếu, quá 60 đơn vị và phút sai dạng không công bố node dở hoặc tổng mới.
- [ ] Mỗi hàng có đúng heading, đoạn thời lượng và button theo hợp đồng.
- [ ] Cập nhật thông báo không thay container đang giữ nút hoặc listener.
- [ ] Xóa một mục giữ định danh và hành vi của các mục còn lại.
- [ ] Xóa danh sách thu hồi listener cấp hàng; dispose thu hồi cả hành vi cấp controller.
- [ ] Thử danh sách rỗng, giới hạn 12 mục và lỗi thiếu vùng bắt buộc trên bản sao sạch.

## Ghi nhớ

Một lần tạo node trả về đối tượng có loại và quan hệ cụ thể. Chọn cấu trúc bằng Element, giữ chữ bằng Text, xác thực dữ liệu trước khi công bố, rồi cập nhật đúng phần cây mà tính năng sở hữu. Khi kiểm tra lỗi, tách dữ liệu, loại node, tài liệu, quan hệ và trình bày; đừng lấy một lớp làm kết luận cho tất cả các lớp còn lại.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Document](https://dom.spec.whatwg.org/#interface-document) — tra hợp đồng tạo Element, Text và tài liệu sở hữu; đặc biệt `createElement()` và `createTextNode()`.
- [WHATWG DOM Standard: Node](https://dom.spec.whatwg.org/#interface-node) — tra quan hệ cây, `appendChild()`, `isConnected` và ảnh hưởng của `textContent` lên các con.
- [MDN: Document.createElement()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createElement) — tra cách gọi API, tên phần tử và đối tượng được trả về.
- [MDN: Document.createTextNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createTextNode) — tra cách tạo Text từ dữ liệu chữ mà không phân tích HTML.
- [HTML Standard: Grouping content](https://html.spec.whatwg.org/multipage/grouping-content.html) — đối chiếu cách dùng danh sách `ol` và các mục `li` trong cấu trúc ví dụ.
- [HTML Standard: The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element) — đối chiếu ý nghĩa của nút submit, nút `type="button"` và hành vi trong form.
