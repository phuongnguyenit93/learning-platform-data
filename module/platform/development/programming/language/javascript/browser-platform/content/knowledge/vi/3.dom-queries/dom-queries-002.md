# Truy vấn CSS với querySelector và querySelectorAll

> **Trọng tâm:** Chọn gốc cây, điều kiện khớp và hình dạng kết quả trước khi cập nhật giao diện. Nguyên tắc cốt lõi là kiểm tra riêng cú pháp selector, thành viên tại mốc truy vấn và trạng thái hiện tại của node; một danh sách tĩnh không phải bản sao bất biến của giao diện.

## Mục tiêu học tập

- Chọn `querySelector()` hoặc `querySelectorAll()` theo yêu cầu một phần tử, một nhóm hoặc kiểm tra tính duy nhất.
- Phân tích selector ghép, quan hệ hậu duệ, con trực tiếp và danh sách selector bằng một fixture cụ thể.
- Giới hạn phạm vi trả kết quả bằng root rõ ràng và diễn đạt quan hệ trực tiếp bằng `:scope`.
- Phân biệt selector sai cú pháp, kết quả không khớp và phần tử bị bộ lọc ứng dụng ẩn.
- Dự đoán thành viên của NodeList tĩnh sau thay đổi DOM, rồi chọn giữa truy vấn lại và chụp giá trị.

Một trang danh sách bài học có thể chứa tiêu đề, nút, thẻ bài và nhiều vùng độc lập dùng chung class. Muốn cập nhật đúng giao diện, chương trình phải diễn đạt rõ **tìm cái gì, trong cây nào, tại lúc nào và cần một hay nhiều kết quả**. Chọn được chuỗi selector đúng mới chỉ giải quyết một phần của hợp đồng đó.

Bài này tập trung vào hai API nhận bộ chọn CSS trong JavaScript của trình duyệt. Các ví dụ dùng dữ liệu học tập giả định, không gọi dịch vụ ngoài, không đọc thông tin tài khoản và không cần thư viện. Chạy ví dụ trong một thư mục thử nghiệm qua máy chủ HTTP của môi trường học tập; không sửa mã sản phẩm để tạo lỗi.

## 1. Chọn hình dạng kết quả trước khi viết selector

Cùng chuỗi `.lesson`, hai lời gọi sau phục vụ hai nhu cầu khác nhau:

```js
const firstLesson = document.querySelector(".lesson");
const allLessons = document.querySelectorAll(".lesson");
```

Theo [DOM Standard: ParentNode](https://dom.spec.whatwg.org/#interface-parentnode), `querySelector()` cho phần tử khớp đầu tiên, hoặc `null`; `querySelectorAll()` cho một `NodeList` tĩnh chứa các phần tử khớp. Chúng không trả Text node, giá trị attribute hay bản sao HTML.

| Nhu cầu của ứng dụng | Cách diễn đạt | Trường hợp không có kết quả |
| --- | --- | --- |
| Một vùng thông báo đã được thiết kế là duy nhất | `root.querySelector('[data-role="message"]')` | Kiểm tra `null`; nếu bắt buộc thì dừng khởi tạo |
| Mọi thẻ bài trong vùng quản lý | `list.querySelectorAll(":scope > .lesson")` | `length === 0` là một kết quả hợp lệ |
| Thẻ đầu tiên đang được phép hiển thị | `list.querySelector(":scope > .lesson:not([hidden])")` | Có thể chưa có bài nào thỏa bộ lọc |
| Tên của một thẻ vừa tìm được | Truy vấn phần tử rồi đọc `textContent` | Không gọi `textContent` trực tiếp trên `null` |

Không dùng phép kiểm tra truthy để kiểm tra danh sách có thành viên:

```js
const cards = document.querySelectorAll(".lesson");

if (cards.length === 0) {
  console.info("Chưa có thẻ bài phù hợp.");
}

for (const card of cards) {
  console.log(card.id);
}
```

Một `NodeList` rỗng vẫn là đối tượng. `if (cards)` không chứng minh có thẻ bài. Ngược lại, `firstLesson` có thể thật sự là `null`; phải xử lý trước khi gọi phương thức của phần tử.

`querySelector()` cũng không kiểm tra quy tắc “chỉ được có một”. Nếu HTML vô tình có hai vùng thông báo cùng selector, API vẫn trả phần tử đầu tiên. Với hợp đồng duy nhất quan trọng, có thể kiểm tra số lượng một lần lúc mount:

```js
function requireOne(root, selector) {
  const matches = root.querySelectorAll(selector);
  if (matches.length !== 1) {
    throw new Error(`Cần đúng một phần tử cho ${selector}; thấy ${matches.length}`);
  }
  return matches[0];
}
```

Đây là kiểm tra hợp đồng của ví dụ, không phải đề xuất bọc mọi truy vấn trong một exception. Một danh sách tìm kiếm không có kết quả thường là trạng thái nghiệp vụ bình thường.

Sơ đồ sau là quy trình chẩn đoán, không khẳng định một truy vấn DOM tự quản lý vòng đời hoặc trạng thái của component:

```mermaid
flowchart TD
    Need["Ghi nhu cầu và phần tử kết quả mong đợi"] --> Root["Chọn đúng Document hoặc root Element"]
    Root --> Selector["Diễn đạt quan hệ và escape phần dữ liệu"]
    Selector --> Parse{"Selector hợp lệ?"}
    Parse -->|Không| Syntax["Sửa cú pháp; không đổi thành kết quả rỗng"]
    Parse -->|Có| Shape{"Cần một hay nhiều phần tử?"}
    Shape -->|Một| First["querySelector: phần tử đầu hoặc null"]
    Shape -->|Nhiều| Group["querySelectorAll: nhóm tham chiếu tĩnh"]
    First --> Check["Kiểm tra hợp đồng và trạng thái hiện tại"]
    Group --> Time["Chọn nhóm cũ hoặc truy vấn lại theo mốc"]
    Time --> Check
    Check --> Render["Cập nhật đúng node rồi đối chiếu đầu ra"]
```

## 2. Đọc selector thành điều kiện trên cây

Chuỗi đưa vào API là cú pháp CSS, không phải một tên class trần hay một biểu thức JavaScript. Bảng sau dùng giả định thẻ bài có class `lesson`, một số thẻ có thêm `is-current`, và metadata `data-track`:

| Selector | Ý nghĩa cần kiểm chứng |
| --- | --- |
| `.lesson` | Một phần tử mang token class `lesson` |
| `.lesson.is-current` | Cùng một phần tử mang cả hai token class |
| `.lesson .title` | Phần tử `.title` ở bên trong một `.lesson`, có thể qua nhiều cấp |
| `.lesson > .title` | `.title` có cha trực tiếp là `.lesson` |
| `.lesson[data-track="dom"]` | Cùng phần tử vừa có class vừa có attribute bằng chuỗi `dom` |
| `.lesson:not([hidden])` | Thẻ không có attribute `hidden` |
| `.lesson, .notice` | Hợp các phần tử khớp ít nhất một nhánh |

Thử phân tích hai selector dễ bị viết nhầm:

```js
const oneElement = document.querySelector(".lesson.is-current");
const nestedElement = document.querySelector(".lesson .is-current");
```

Dấu cách thứ hai thay đổi quan hệ. Nếu class `is-current` nằm trên chính thẻ bài, truy vấn thứ hai không diễn đạt việc ấy. Khi điều tra, hãy ghi cụ thể phần tử kết quả phải là `article`, `h3` hay một nút; đừng chỉ nói “lấy dòng đang chọn”.

Bộ chọn chọn theo cấu trúc và trạng thái được mô tả, không tự biết quy tắc nghiệp vụ. `.lesson:not([hidden])` trong thí nghiệm này có nghĩa “không có cờ hidden do ứng dụng quản lý”. Nó không phải phép kiểm tra tổng quát rằng người dùng nhìn thấy được phần tử: tổ tiên có thể bị ẩn, CSS có thể thay bố cục, hoặc phần tử nằm ngoài viewport. Không đặt tên hàm `isVisibleOnScreen()` cho một phép thử chỉ xét `[hidden]`.

Có thể đọc các dạng bộ chọn và tổ hợp trong [Selectors Level 4](https://drafts.csswg.org/selectors/). Với một tính năng selector mới trong sản phẩm thật, hãy kiểm tra hỗ trợ trên môi trường mục tiêu; việc một từ khóa xuất hiện trong bản dự thảo không đủ chứng minh mọi trình duyệt đã thực thi giống nhau.

### Thứ tự trong danh sách selector không phải thứ tự ưu tiên

Giả sử DOM có một `p.notice` trước một `article.lesson`. Câu sau có thể trả `p.notice`, mặc dù `.lesson` được viết trước dấu phẩy:

```js
const first = document.querySelector(".lesson, .notice");
```

Nó chọn phần tử đầu tiên khớp một nhánh theo thứ tự cây, không thử “tìm lesson, nếu không có mới tìm notice”. Nếu ứng dụng muốn quy tắc dự phòng đó, viết thành hai thao tác:

```js
const preferred = document.querySelector(".lesson")
  ?? document.querySelector(".notice");
```

Tương tự, `querySelectorAll(".lesson, .notice")` không nhóm toàn bộ lesson trước rồi mới nối notice. Một phần tử khớp cả hai nhánh không xuất hiện hai lần trong danh sách. [MDN: querySelectorAll](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelectorAll) mô tả kết quả theo thứ tự tài liệu.

Đừng thêm độ đặc hiệu CSS để “ưu tiên” kết quả truy vấn. Độ đặc hiệu tham gia việc lựa chọn khai báo CSS; nó không làm một phần tử cuối danh sách DOM được trả trước phần tử đầu chỉ vì selector của nó đặc hiệu hơn.

## 3. Gốc truy vấn quyết định phạm vi trả về

Nhiều component có thể cùng dùng `.lesson`. Viết `document.querySelector(".lesson")` trong một component không chứng minh thẻ được chọn thuộc component ấy. Hãy lấy gốc rõ ràng rồi truy vấn từ gốc:

```js
const board = document.querySelector("#course-board");
if (!board) {
  throw new Error("Không tìm thấy bảng khóa học.");
}

const title = board.querySelector('[data-role="heading"]');
```

`Element.querySelector()` trả một hậu duệ phù hợp của phần tử gọi. Gốc không tự trở thành kết quả vì nó có class giống chuỗi selector. Nếu mục tiêu là kiểm tra chính đối tượng gốc, dùng hợp đồng kiểm tra phần tử riêng, không suy ra từ việc một truy vấn hậu duệ thất bại.

Có một khác biệt cần biết: **giới hạn nơi trả kết quả không đồng nghĩa mọi phần của selector chỉ xét các tổ tiên bên trong gốc**. Đối chiếu fixture này trong một trang thử nghiệm:

```html
<div class="shell">
  <section id="panel">
    <p class="note">Ghi chú trong panel</p>
  </section>
</div>
```

```js
const panel = document.querySelector("#panel");
console.log(panel.querySelector(".shell .note")?.textContent);
```

Kết quả có thể là ghi chú trong panel: chính `.note` nằm trong phạm vi trả về, còn `.shell` là tổ tiên bên ngoài panel. Đó không phải bằng chứng rằng API trả một phần tử bên ngoài gốc. Quan hệ tổ tiên vẫn thuộc điều kiện selector. [MDN: Element.querySelector](https://developer.mozilla.org/en-US/docs/Web/API/Element/querySelector) có mô tả riêng về phạm vi này.

Khi muốn diễn đạt quan hệ ngay từ gốc Element, dùng `:scope`, chẳng hạn lấy các thẻ là con trực tiếp của danh sách:

```js
const directCards = list.querySelectorAll(":scope > .lesson");
```

Nếu viết `list.querySelectorAll(".lesson")`, một thẻ `.lesson` lồng sâu trong thẻ khác cũng có thể được tính. Trong bài thực hành dưới đây, hợp đồng là mỗi bài chỉ là một `article` trực tiếp của danh sách. Vì vậy gốc và dấu `>` là một phần của yêu cầu, không chỉ làm selector ngắn hơn. Việc thiết kế phạm vi phức tạp được đào sâu ở bài riêng; ở đây chỉ cần giữ đúng gốc cho từng truy vấn.

Truy vấn DOM thông thường cũng không tự xuyên qua các shadow root để lấy nội dung của mọi Web Component. Nếu một vùng nhìn thấy trên màn hình thuộc cây khác, trước hết phải xác định đúng cây và API công khai của component, thay vì thêm selector dài hơn vào `document`.

## 4. Tách selector sai cú pháp khỏi không có phần tử

Hai tình huống này cần hai cách xử lý:

```js
const absent = document.querySelector(".course-not-present");
console.log(absent === null); // true nếu trang không có class này

try {
  document.querySelector(".lesson[");
} catch (error) {
  console.log(error.name); // SyntaxError
}
```

Selector hợp lệ nhưng không khớp không ném lỗi. Selector không phân tích được gây `SyntaxError`; điều đó không được giải thích là “chưa có dữ liệu”. Không bọc mọi lỗi rồi trả một danh sách rỗng, vì làm vậy có thể che một lỗi trong mã đã triển khai.

Ví dụ, chuỗi `.lesson, [` là một danh sách selector sai. Không giả định API sẽ bỏ qua nhánh sai sau dấu phẩy và vẫn trả kết quả cho nhánh trước. Mỗi cú pháp tổ hợp có quy tắc riêng; hãy bắt đầu bằng selector đơn giản đã biết đúng, rồi kiểm tra từng phần.

HTML có thể có một ID hợp lệ cho ứng dụng nhưng chứa ký tự mang nghĩa trong selector. ID `lesson:dom` không thể được ghép nguyên vào `#lesson:dom` rồi coi như đó là tìm chuỗi ID chính xác. Ký tự `:` có thể bị hiểu là mở đầu pseudo-class. Chuẩn [CSSOM định nghĩa CSS.escape()](https://drafts.csswg.org/cssom/#the-css.escape()-method) để tuần tự hóa giá trị dùng trong selector:

```js
const id = "lesson:dom";
const escapedId = CSS.escape(id);
const card = document.querySelector(`#${escapedId}`);
```

Chỉ escape **phần dữ liệu**, không escape cả selector như `"#" + id + " > h3"`. Trong bài này, kiểu ghép cho phép đúng một ID đã escape với phần cấu trúc cố định; không cho người dùng nhập một selector tùy ý để ứng dụng thực thi. Nếu chỉ tìm ID trong Document thì `getElementById(id)` cũng là lựa chọn trực tiếp không cần cú pháp CSS. Dù chọn cách nào, ID vẫn phải tuân theo quy tắc duy nhất của trang.

Không dùng `CSS.escape()` như phép kiểm tra dữ liệu nghiệp vụ hoặc phép biến đổi HTML an toàn. Sau khi tìm được node, mã vẫn cần kiểm tra node thuộc nhóm mà ứng dụng quản lý. Khi đưa nhãn lên giao diện, ví dụ dùng `textContent`, không biến một giá trị nhập thành markup.

## 5. Danh sách tĩnh không có nghĩa mọi dữ liệu đã đóng băng

Lấy NodeList tại một mốc rồi thay DOM trong bản thử nghiệm:

```js
const firstBatch = list.querySelectorAll(":scope > .lesson");
const before = firstBatch.length;

const extra = document.createElement("article");
extra.className = "lesson";
extra.textContent = "Bài thử mới";
list.append(extra);

console.log(firstBatch.length === before); // nhóm thành viên cũ
console.log(list.querySelectorAll(":scope > .lesson").length === before + 1);
```

Để hỏi nhóm hiện tại, phải truy vấn lại. `const` chỉ giữ biến không bị gán lại; nó không phải nguyên nhân khiến danh sách tĩnh. Ngược lại, tính tĩnh của nhóm không làm các node thành bản sao. Nếu sửa `firstBatch[0].textContent`, phần tử vẫn đang giữ có thể đổi nội dung. Nếu tháo nó khỏi DOM, NodeList cũ vẫn có thể giữ tham chiếu tới node đã tháo.

Có thể tách ba loại ảnh chụp phục vụ ba mục đích:

```js
const nodeList = list.querySelectorAll(":scope > .lesson");
const memberArray = Array.from(nodeList);
const valueRows = Array.from(nodeList, (node) => ({
  id: node.id,
  title: node.querySelector("h3")?.textContent ?? ""
}));
```

`memberArray` vẫn là nhóm tham chiếu. `valueRows` lưu các chuỗi đã đọc tại lúc ánh xạ. Cả hai không tự trở thành truy vấn sống. Lựa chọn phù hợp phụ thuộc bạn muốn thao tác lên nhóm đã chọn hay tạo báo cáo về giá trị tại một mốc.

Pseudo-class cũng được xét khi truy vấn. Một NodeList lấy bằng `input:checked` không tự thêm checkbox vừa được chọn sau đó; hỏi lại trạng thái hiện tại bằng một truy vấn mới. Các phần tử giữ trong list cũ có thể đã đổi `checked`, giống như chúng có thể đã đổi chữ. Không dùng độ dài list cũ để xác nhận trạng thái form hiện hành.

## 6. Sản phẩm mẫu: bảng lọc bài học và quan sát nhóm tham chiếu

### Dữ kiện và đầu ra

Tạo hai tệp sau trong cùng một thư mục thử nghiệm, rồi mở `index.html` bằng HTTP. Thí nghiệm chỉ quản lý danh sách trong trang, không gửi dữ liệu. Có ba bài ban đầu: Cây DOM, Sự kiện, Biểu mẫu. Một thẻ ở ngoài bảng cố ý dùng cùng class để người học phát hiện truy vấn quá rộng.

Bảng cho phép lọc nhóm, tìm bài bằng ID, thêm bài DOM và tháo bài đầu đang hiển thị theo cờ `hidden`. Báo cáo cho biết nhóm hiện tại, nhóm tham chiếu ban đầu và các ID hiện có. Nhóm ban đầu phải luôn có 3 thành viên dù danh sách thay đổi; nó vẫn có thể giữ node không còn nối với tài liệu.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử querySelector và querySelectorAll</title>
  <script src="./app.js" defer></script>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 54rem; margin: 2rem auto; padding: 0 1rem; }
    .lesson { border: 1px solid #888; padding: .75rem; margin-block: .5rem; }
    .is-current { outline: 3px solid #175a99; }
    [hidden] { display: none !important; }
    label, button { margin-block: .4rem; }
    pre { white-space: pre-wrap; background: #f2f2f2; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Quan sát truy vấn bài học</h1>
  <aside class="lesson" id="outside-card">Thẻ ngoài bảng, không được đếm.</aside>

  <section id="course-board" aria-labelledby="board-title">
    <h2 id="board-title">Danh sách trong bảng</h2>
    <label>
      Nhóm bài
      <select data-role="track">
        <option value="all">Tất cả</option>
        <option value="dom">DOM</option>
        <option value="events">Sự kiện</option>
        <option value="forms">Biểu mẫu</option>
      </select>
    </label>
    <p>
      <label>ID cần tìm <input data-role="id-input" value="lesson:dom"></label>
      <button type="button" data-action="find">Tìm ID</button>
    </p>
    <p>
      <button type="button" data-action="add">Thêm bài DOM</button>
      <button type="button" data-action="remove">Tháo bài đầu đang hiển thị</button>
    </p>

    <div data-role="list">
      <article class="lesson" id="lesson:dom" data-track="dom">
        <h3>Cây DOM</h3><p>Nhóm DOM</p>
      </article>
      <article class="lesson" id="lesson:events" data-track="events">
        <h3>Sự kiện</h3><p>Nhóm Sự kiện</p>
      </article>
      <article class="lesson" id="lesson:forms" data-track="forms">
        <h3>Biểu mẫu</h3><p>Nhóm Biểu mẫu</p>
      </article>
    </div>
    <p data-role="message" role="status"></p>
    <pre data-role="report" aria-label="Báo cáo nhóm phần tử"></pre>
  </section>
</body>
</html>
```

### `app.js`

```js
(() => {
  "use strict";

  const root = document.querySelector("#course-board");
  if (!root) {
    console.error("Thiếu #course-board; chưa khởi tạo bảng.");
    return;
  }

  const selectors = {
    list: '[data-role="list"]',
    track: '[data-role="track"]',
    idInput: '[data-role="id-input"]',
    findButton: '[data-action="find"]',
    addButton: '[data-action="add"]',
    removeButton: '[data-action="remove"]',
    message: '[data-role="message"]',
    report: '[data-role="report"]'
  };
  const parts = {};

  for (const [name, selector] of Object.entries(selectors)) {
    const found = root.querySelectorAll(selector);
    if (found.length !== 1) {
      console.error(`Hợp đồng DOM: cần một ${name}, thấy ${found.length}.`);
      return;
    }
    parts[name] = found[0];
  }

  const { list, track, idInput, findButton, addButton,
    removeButton, message, report } = parts;
  const initialCards = list.querySelectorAll(":scope > .lesson");
  let nextNumber = 4;

  function currentCards() {
    return Array.from(list.querySelectorAll(":scope > .lesson"));
  }

  function updateReport() {
    const cards = currentCards();
    report.textContent = JSON.stringify({
      currentCount: cards.length,
      allowedByFilter: cards.filter((card) => !card.hidden).length,
      initialMemberCount: initialCards.length,
      initialMembers: Array.from(initialCards, (card) => ({
        id: card.id,
        connectedNow: card.isConnected
      })),
      currentIds: cards.map((card) => card.id)
    }, null, 2);
  }

  function applyFilter() {
    const selectedTrack = track.value;
    for (const card of currentCards()) {
      card.hidden = selectedTrack !== "all"
        && card.dataset.track !== selectedTrack;
      if (card.hidden) card.classList.remove("is-current");
    }
    updateReport();
  }

  function findById() {
    const id = idInput.value.trim();
    if (!id || id.length > 80) {
      message.textContent = "Nhập ID từ 1 đến 80 đơn vị UTF-16.";
      return;
    }
    if (typeof globalThis.CSS?.escape !== "function") {
      message.textContent = "Môi trường thử thiếu CSS.escape; chưa tìm ID.";
      return;
    }

    const selector = `:scope > #${CSS.escape(id)}.lesson`;
    const target = list.querySelector(selector);
    for (const card of currentCards()) card.classList.remove("is-current");

    if (!target) {
      message.textContent = "Không có thẻ trực tiếp mang ID này trong bảng.";
    } else if (target.hidden) {
      message.textContent = "Bài tồn tại nhưng đang bị bộ lọc loại ra.";
    } else {
      target.classList.add("is-current");
      const title = target.querySelector("h3")?.textContent ?? target.id;
      message.textContent = `Đã chọn: ${title}`;
    }
    updateReport();
  }

  function addCard() {
    if (currentCards().length >= 6) {
      message.textContent = "Bản thử nghiệm giới hạn 6 thẻ hiện có.";
      return;
    }
    const number = nextNumber++;
    const card = document.createElement("article");
    card.id = `lesson:extra-${number}`;
    card.className = "lesson";
    card.dataset.track = "dom";
    const heading = document.createElement("h3");
    heading.textContent = `Bài DOM bổ sung ${number}`;
    const note = document.createElement("p");
    note.textContent = "Nhóm DOM";
    card.append(heading, note);
    list.append(card);
    applyFilter();
    message.textContent = `Đã thêm ${card.id}; nhóm ban đầu không nhận thành viên mới.`;
  }

  function removeFirstAllowed() {
    const card = list.querySelector(":scope > .lesson:not([hidden])");
    if (!card) {
      message.textContent = "Không có bài đang được bộ lọc cho phép để tháo.";
      return;
    }
    const removedId = card.id;
    card.remove();
    updateReport();
    message.textContent = `Đã tháo ${removedId}; hãy xem connectedNow của nhóm ban đầu.`;
  }

  track.addEventListener("change", () => {
    applyFilter();
    message.textContent = "Đã áp dụng bộ lọc cho danh sách hiện tại.";
  });
  findButton.addEventListener("click", findById);
  addButton.addEventListener("click", addCard);
  removeButton.addEventListener("click", removeFirstAllowed);

  applyFilter();
  message.textContent = "Sẵn sàng; bảng có 3 bài ban đầu.";
})();
```

### Thứ tự thử và kết quả dự kiến

1. Tải trang mới. Báo cáo có `currentCount: 3`, `initialMemberCount: 3`, ba `connectedNow` là `true`. Thẻ ngoài bảng không góp vào số 3. Trong Console, đối chiếu `document.querySelectorAll(".lesson").length`: với đúng fixture, giá trị là 4.
2. Giữ nhóm “Tất cả”, bấm tìm ID mặc định `lesson:dom`. Chỉ thẻ Cây DOM có viền đánh dấu. ID có dấu `:` vẫn tìm đúng nhờ escape phần dữ liệu.
3. Chọn nhóm “Sự kiện”, rồi tìm `lesson:dom` lần nữa. Chương trình nói bài tồn tại nhưng bị bộ lọc loại, không kết luận selector không khớp. Số `allowedByFilter` là 1.
4. Giữ nhóm Sự kiện và bấm thêm bài DOM. `currentCount` thành 4 nhưng `allowedByFilter` vẫn là 1. Thẻ vừa thêm được lọc theo cùng quy tắc, không tự hiện chỉ vì nó mới.
5. Trở lại Tất cả, bấm tháo bài đầu. `lesson:dom` biến khỏi `currentIds`; `initialMemberCount` vẫn bằng 3, còn mục tham chiếu ban đầu của nó có `connectedNow: false`. Mã không nói rằng danh sách tĩnh đã làm sống lại một node trên màn hình.
6. Nhập `outside-card` rồi tìm. Không chọn thẻ ngoài bảng dù ID đó thật sự tồn tại trong Document. Cấu trúc cố định của truy vấn chỉ nhận một thẻ trực tiếp trong danh sách.

**Bốn lựa chọn thiết kế cần giải thích được:**

- Gốc của mỗi truy vấn là bảng hoặc danh sách, không phải toàn bộ trang. Điều này tách hai nhóm cùng class ở trong và ngoài component.
- Hàm `currentCards()` truy vấn lại khi tác vụ cần thành viên hiện tại; biến `initialCards` được giữ cố ý để đối chiếu một nhóm tại mốc cũ.
- Selector tìm ID chỉ chứa dữ liệu đã escape cùng cấu trúc cố định. Sau đó mã vẫn kiểm tra cờ lọc trước khi thông báo đã chọn.
- Kết quả và nhãn được ghi bằng `textContent`; báo cáo nằm ngoài danh sách được đếm nên việc ghi báo cáo không tự thêm thẻ vào tập kết quả.

**Nhánh biên có thể tự kiểm chứng:** lọc về Sự kiện, tháo bài Sự kiện duy nhất, rồi bấm tháo thêm lần nữa. Chương trình phải báo không có bài phù hợp, không gọi `.remove()` trên `null`. Khi quay về Tất cả, các bài DOM và Biểu mẫu còn lại vẫn hiện. Thử nhập ID trống: thông báo yêu cầu dữ liệu xuất hiện, không chạy một selector vô nghĩa. Giới hạn 6 thẻ và 80 đơn vị UTF-16 là quy tắc của thí nghiệm, không phải giới hạn của API DOM.

Trong một bản sao khác, đổi `data-role="report"` thành giá trị khác. Khởi tạo phải báo rõ thiếu report rồi dừng trước khi đăng ký listener. Không chữa lỗi hợp đồng HTML bằng timer. Khôi phục markup rồi tải lại để trở về một mốc thử sạch.

## 7. Đọc bằng chứng của truy vấn trước khi sửa mã

Khi kết quả không như dự đoán, thu nhỏ câu hỏi theo trình tự sau:

| Bằng chứng | Cách lấy trong bản thử | Kết luận được phép |
| --- | --- | --- |
| Đúng tài liệu và gốc | Kiểm tra URL tab, biến root và node trong Elements | Biết cây đang được đọc, chưa biết selector đúng |
| Selector thực tế | Log chuỗi bằng `console.log({ selector })` | Thấy dấu cách, dấu phẩy và dữ liệu sau ghép |
| Hình dạng thất bại | `null`, list rỗng hay exception có tên | Tách không khớp khỏi lỗi cú pháp |
| Thành viên tại lúc truy vấn | Đọc `length`, ánh xạ thành `id` primitive | Có ảnh chụp dễ so sánh, không chỉ một object mở muộn trong Console |
| Vòng đời node giữ lại | Đọc `parentElement`, `isConnected` của tham chiếu | Tách còn giữ đối tượng khỏi còn có mặt ở vị trí cũ |
| Điều kiện lọc của ứng dụng | Đọc `hidden`, `data-track`, giá trị select | Không quy mọi vấn đề hiển thị thành lỗi chọn node |

Không chọn một selector dài theo toàn bộ cây chỉ vì DevTools có thể tạo nó. Ví dụ `body > main:nth-child(2) > section > div:nth-child(3)` có thể gắn logic vào vị trí ngẫu nhiên của layout. Trong thí nghiệm, `data-role` dành cho cấu trúc component và class `.lesson` dành cho nhóm thẻ. Nếu giao diện thật thay đổi hợp đồng đó, cập nhật cùng phép kiểm thử của component.

Truy vấn tìm thấy node không tự gắn listener vào mọi node được thêm sau đó. Ngược lại, giữ NodeList cũ rồi lặp lại việc gắn listener có thể đăng ký trùng trên những node còn giữ. Bài này không triển khai cơ chế điều phối listener động; hãy tách câu hỏi “chọn nhóm nào” khỏi câu hỏi “ai sở hữu việc đăng ký hành vi”.

Không kết luận API này “luôn nhanh hơn” API khác từ một lần đo hay từ độ dài selector. Trước hết xác định đúng nhóm cần đọc, tránh truy vấn lặp vô ích trong cùng một lượt xử lý, và đo trên trường hợp thực tế khi có vấn đề hiệu năng. Lưu một tham chiếu ổn định có thể hợp lý; lưu nhóm thành viên rồi coi nó là số đếm hiện tại là một lỗi về nghĩa, không phải tối ưu hóa.

## Lỗi thường gặp và cách sửa

Thử từng ca trên fixture sạch và ghi selector thực tế trước khi thay đổi. Bảng tách lỗi cú pháp, quan hệ cây, mốc đọc và chính sách hiển thị để không sửa nhầm tầng.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `if (root.querySelectorAll(".lesson"))` để báo có bài. | NodeList rỗng vẫn là đối tượng truthy; thông báo có bài sai dù `length` bằng 0. | Đọc `length` hoặc lặp thành viên; thử cả fixture rỗng và fixture có một bài. |
| Viết `.lesson, .notice` rồi chờ mọi lesson được ưu tiên trước notice. | Danh sách selector không diễn đạt ưu tiên; kết quả vẫn theo thứ tự cây. | Nếu thật sự ưu tiên lesson, dùng hai lời gọi nối bằng `??`; kiểm chứng với notice nằm trước lesson. |
| Thay `.lesson.is-current` bằng `.lesson .is-current`. | Dấu cách đổi điều kiện thành quan hệ hậu duệ; node dự kiến có cả hai class không còn khớp. | Chỉ rõ node cần trả là thẻ hay con của thẻ, rồi dùng selector tương ứng trên fixture có cả hai trường hợp. |
| Ghép nguyên ID `lesson:dom` vào `#lesson:dom`. | Dữ liệu ID bị đọc theo ngữ pháp CSS, có thể gây exception hoặc điều kiện khác với tìm ID. | Dùng `getElementById()` khi chỉ cần ID trong Document, hoặc escape riêng ID bằng `CSS.escape()` trong cấu trúc selector cố định. |
| Bắt mọi exception của selector rồi trả `[]` như thể chưa có dữ liệu. | Lỗi cú pháp của mã bị che thành trạng thái nghiệp vụ; giao diện có thể âm thầm bỏ qua thành phần bắt buộc. | Phân biệt `SyntaxError` với list rỗng; sửa selector tĩnh ở nguồn, dùng thông báo lỗi cấu hình thay vì thông báo không có kết quả. |
| Giữ NodeList cũ rồi dùng `length` để báo tổng sau thêm hoặc tháo thẻ. | Thành viên được chốt tại mốc truy vấn; tổng cũ không mô tả nhóm hiện tại. | Truy vấn lại cho báo cáo hiện tại; nếu xử lý nhóm cũ có chủ đích, ghi ID và connectivity thay vì coi nó là số đếm hiện hành. |
| Gọi `.lesson:not([hidden])` là phép đo thấy được trên màn hình. | Selector chỉ xét cờ hidden trên chính phần tử; không xét toàn bộ tổ tiên, CSS hay vị trí viewport. | Đặt tên theo nghĩa bộ lọc của ứng dụng, rồi kiểm tra yêu cầu hiển thị bằng bằng chứng phù hợp; thử một tổ tiên bị ẩn để thấy hai câu hỏi khác nhau. |

## Bài thực hành

Mỗi bài dùng một lần tải mới hoặc fixture riêng. Ghi dự đoán, kết quả và lý do trước khi mở đáp án; không cộng dồn kết quả của những lượt sửa DOM khác nhau.

1. **Thứ tự cây và ưu tiên nghiệp vụ.** Một `div` chỉ chứa lần lượt `<p class="notice" id="n">N</p>`, `<article class="lesson notice" id="a">A</article>` và `<article class="lesson" id="b">B</article>`. Nộp ID từ `root.querySelector(".lesson, .notice")`, mảng ID từ `root.querySelectorAll(".lesson, .notice")` và kết quả khi đảo hai nhánh. Sau đó viết biểu thức ưu tiên lesson trước notice mà không sửa DOM.
2. **Phân biệt dữ liệu với ngữ pháp.** Một tài liệu thử nghiệm có đúng một `<p id="unit:one">Bài một</p>`. Viết hai cách tìm cùng node: API tìm ID trực tiếp và selector CSS có escape dữ liệu. Nộp phép so sánh định danh giữa hai kết quả. Chẩn đoán riêng `document.querySelector("p[")` bằng `try/catch`: ghi tên lỗi và giải thích vì sao không được biến nó thành thông báo không có bài. Không thêm ID trùng để sửa phép tìm.
3. **Hai tổng bằng nhau nhưng khác nhóm.** Tạo một root nối với tài liệu hiện hành, có hai `article.lesson`, ID `a` và `b`, chữ lần lượt `A` và `B`. Giữ NodeList `before`, mảng chuỗi ID `beforeIds` và mảng chuỗi chữ `beforeText` tại mốc đầu. Tháo `a`, thêm `c` có chữ `C`, rồi đổi chữ của `b` thành `B mới`. Nộp ID của `before`, ID của truy vấn mới, connectivity của các thành viên `before` và hai mảng chữ: đọc lại từ node cũ so với `beforeText`.
4. **Chọn đúng phạm vi khi có thẻ lồng.** Fixture có `#list` chứa `article.lesson#a`; bên trong `a` có `article.lesson#nested`; sau `a` là `article.lesson#b` có attribute `hidden`. Ngoài `#list` có `article.lesson#outside`. Viết truy vấn lấy mọi thẻ hậu duệ, truy vấn chỉ lấy thẻ trực tiếp và truy vấn lấy thẻ trực tiếp đầu tiên không có hidden. Nộp mảng ID cho từng nhóm và một hàm `pickDirectLesson(list, id)` trả đúng thẻ trực tiếp theo ID hoặc `null`. Hàm phải xử lý ID có dấu `:` mà không cho ID thay cấu trúc selector.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Kết quả đơn là `n`; cả hai thứ tự nhánh đều cho mảng `["n", "a", "b"]`. `a` không xuất hiện hai lần vì đó là một phần tử khớp hợp selector. Quy tắc ưu tiên cần viết riêng: `root.querySelector(".lesson") ?? root.querySelector(".notice")` trả `a`, vì lúc này hai thao tác JavaScript diễn đạt điều kiện dự phòng. Độ đặc hiệu CSS không thay thứ tự cây của nhóm kết quả.
2. Dùng `document.getElementById("unit:one")` và `document.querySelector("#" + CSS.escape("unit:one"))`; với đúng fixture, `direct === selected` là `true`. Escape chỉ giá trị ID, không escape toàn bộ selector. `p[` không phân tích được và gây `SyntaxError`; selector hợp lệ nhưng không khớp mới cho `null`. Vì vậy ghi lỗi cấu hình/cú pháp để sửa tại nguồn, không biến lỗi ấy thành dữ liệu rỗng. Hai phép tìm vẫn cần dựa trên quy tắc ID duy nhất của HTML.
3. Nhóm cũ giữ ID `["a", "b"]`; nhóm mới có `["b", "c"]`, dù cả hai dài 2. Connectivity của hai node cũ là `[false, true]` nếu root vẫn nối với Document; node `a` không còn trên giao diện nhưng tham chiếu vẫn tồn tại. Đọc lại chữ qua node cũ cho `["A", "B mới"]`, còn `beforeText` vẫn là `["A", "B"]`. `beforeIds` vẫn là `["a", "b"]` vì đã chụp chuỗi; tính tĩnh nói về thành viên chứ không đóng băng các đối tượng node.
4. `.lesson` trên list cho `["a", "nested", "b"]`; `:scope > .lesson` cho `["a", "b"]`; `querySelector(":scope > .lesson:not([hidden])")` trả `a`. `outside` không thuộc phạm vi, còn hidden không ngăn `b` khớp hai nhóm đầu. Hàm dưới đây dùng cấu trúc cố định và chỉ escape dữ liệu; với `id="nested"` hoặc `id="outside"` thì trả `null`. Khi đổi ID trực tiếp của `a` thành `lesson:one`, tìm giá trị ấy vẫn trả `a`. Hàm không tự chứng minh thẻ có thể nhìn thấy trên màn hình.

```js
function pickDirectLesson(list, id) {
  return list.querySelector(`:scope > #${CSS.escape(id)}.lesson`);
}
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `querySelector()` trả một phần tử không đủ xác nhận hợp đồng “phải có đúng một vùng thông báo”? Nên kiểm tra gì ở thời điểm mount?
2. Một truy vấn đã trả `null`. Có được kết luận selector sai cú pháp không? Nếu có exception tên `SyntaxError` thì cách chẩn đoán khác ở đâu?
3. Truy vấn bắt đầu từ một Element có tự bao gồm chính root trong kết quả không? Làm thế nào tách việc kiểm tra chính root khỏi truy vấn hậu duệ?
4. Vì sao selector `.shell .note` có thể khớp note bên trong panel khi `.shell` là tổ tiên nằm ngoài panel, mà kết quả vẫn không vi phạm phạm vi trả về?
5. NodeList lấy từ `input:checked` có tự phản ánh một checkbox vừa được người dùng chọn không? Những thuộc tính của node cũ có thể thay đổi như thế nào?
6. Vì sao `CSS.escape()` không thể thay cho kiểm tra dữ liệu nghiệp vụ, quyền sở hữu node hoặc cách đưa nhãn vào HTML?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. API đơn trả phần tử đầu tiên, nên trường hợp một và hai phần tử đều có thể cho một node. Với phần tử bắt buộc duy nhất, dùng `querySelectorAll()` khi mount và yêu cầu `length === 1` trước khi gắn hành vi; một nhóm kết quả tìm kiếm bình thường thì có thể rỗng.
2. Không. `null` là không khớp sau một truy vấn hợp lệ. `SyntaxError` cho biết chuỗi không phân tích được; phải xem chuỗi selector thực tế và sửa cấu trúc hoặc escape dữ liệu, thay vì chờ tải thêm bài.
3. Không, kết quả của truy vấn Element là hậu duệ. Nếu cần kiểm tra chính root theo selector, dùng `root.matches(selector)` rồi xử lý kết quả đó riêng; việc root khớp không làm một truy vấn hậu duệ phải trả root.
4. Giới hạn phạm vi ràng buộc phần tử cuối được trả, không biến mọi quan hệ tổ tiên của selector thành quan hệ chỉ nằm trong panel. Note vẫn là hậu duệ panel; khi cần neo quan hệ vào panel, phải diễn đạt bằng `:scope` và tổ hợp phù hợp.
5. Không tự nhận thành viên mới. Truy vấn lại khi cần tập checkbox đang chọn ở thời điểm hiện tại. Một node đã có trong nhóm cũ vẫn có thể đổi `checked`, chữ, cha hoặc connectivity, nên nhóm cũ không phải bản chụp toàn bộ trạng thái form.
6. Nó tuần tự hóa dữ liệu dùng trong selector, không kiểm tra mã bài có được phép, không bảo đảm ID duy nhất và không làm một node thuộc component. Dùng kiểm tra hợp đồng riêng và ghi nhãn bằng `textContent` khi đó là văn bản, không coi escape CSS là escape HTML.

</details>

## Checklist nghiệm thu

- [ ] Mỗi truy vấn ghi rõ Document hoặc Element gốc và thời điểm lấy kết quả.
- [ ] Selector trả đúng loại phần tử mà thao tác cần, không nhầm thẻ với phần tử con.
- [ ] Quan hệ class trên cùng node được tách khỏi quan hệ hậu duệ hoặc con trực tiếp.
- [ ] Kết quả đơn có nhánh `null`; nhóm nhiều phần tử có nhánh `length === 0` thích hợp.
- [ ] Thành phần bắt buộc duy nhất được kiểm tra số lượng trước khi gắn listener.
- [ ] Selector dữ liệu động escape riêng giá trị ID, không cho dữ liệu thay cấu trúc truy vấn.
- [ ] Ca selector sai cú pháp được phân biệt với ca không khớp, không bị nuốt thành dữ liệu rỗng.
- [ ] Báo cáo hiện tại truy vấn lại; nhóm cũ được giữ chỉ khi đã nêu rõ mốc và mục đích.
- [ ] Ca thêm, tháo và đổi chữ được kiểm tra bằng ID cùng connectivity, không chỉ bằng tổng số.
- [ ] Tên thông báo phản ánh đúng bộ lọc hidden, không khẳng định tổng quát về hiển thị trên màn hình.

## Ghi nhớ

Một truy vấn đáng tin cậy gắn bốn dữ kiện với nhau: gốc, selector, mốc đọc và hình dạng kết quả. `querySelector()` trả một phần tử đầu tiên hoặc `null`; `querySelectorAll()` trả nhóm tham chiếu tĩnh. Cú pháp sai, không khớp, node bị tháo và phần tử bị bộ lọc ẩn là những tình huống khác nhau. Đặt tên và thông báo đúng tình huống giúp người học sửa nguyên nhân thay vì đổi selector ngẫu nhiên.

## Tài liệu tham khảo

- [WHATWG DOM Standard: ParentNode](https://dom.spec.whatwg.org/#interface-parentnode) — nguồn chuẩn cho hai phương thức truy vấn và cơ chế scope-match.
- [Selectors Level 4](https://drafts.csswg.org/selectors/) — tra cú pháp selector, tổ hợp, danh sách, phạm vi và pseudo-class; đây là bản dự thảo biên tập nên phải đối chiếu hỗ trợ thực tế khi dùng tính năng mới.
- [CSSOM: CSS.escape()](https://drafts.csswg.org/cssom/#the-css.escape()-method) — tra cách tuần tự hóa giá trị dùng trong một selector.
- [MDN: Document.querySelector()](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelector) — ví dụ phần tử đầu tiên, `null`, exception và escape giá trị ID.
- [MDN: Document.querySelectorAll()](https://developer.mozilla.org/en-US/docs/Web/API/Document/querySelectorAll) — tra NodeList tĩnh, thứ tự tài liệu và cách lặp.
- [MDN: Element.querySelector()](https://developer.mozilla.org/en-US/docs/Web/API/Element/querySelector) — đối chiếu phạm vi hậu duệ và quan hệ tổ tiên ngoài gốc.
