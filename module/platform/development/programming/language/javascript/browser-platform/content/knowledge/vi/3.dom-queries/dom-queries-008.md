# Thoát giá trị động trong bộ chọn bằng CSS.escape

> **Trọng tâm:** Giữ mã gốc là dữ liệu, rồi serialize đúng phần identifier tại nơi ứng dụng tạo selector. Nguyên tắc cốt lõi là kiểm tra riêng hợp đồng đầu vào, vị trí ngữ pháp và phạm vi cây; escape đúng không tự chứng minh kết quả thuộc đúng danh sách hay còn hợp lệ để cập nhật.

## Mục tiêu học tập

- Phân biệt API nhận giá trị ID với API nhận một biểu thức selector.
- Dựng selector có cấu trúc cố định và escape từng identifier đúng một lần.
- Kiểm chứng khác biệt giữa chuỗi runtime, literal JavaScript và biểu diễn JSON.
- Xử lý riêng mã rỗng, kết quả không khớp, lỗi cú pháp và dữ liệu mất tính duy nhất.
- Thiết kế phép tìm trong đúng root và đối chiếu đường selector với phép so sánh ID trực tiếp.

Một bảng bài học nhận mã `lesson:dom` từ dữ liệu, gán mã ấy cho `id` rồi tìm lại bằng `querySelector()`. Phần tử có trong DOM, nhưng phép tìm không cho kết quả mong đợi. Vấn đề không nhất thiết nằm ở thời điểm tải hay cách viết ID: giá trị ID và chuỗi selector là hai đầu vào khác loại.

Bài này thuộc **Truy vấn DOM** của JavaScript Browser Platform. Ta dùng `CSS.escape()` khi phải đưa một giá trị vào vị trí identifier trong selector, giữ riêng cú pháp của ứng dụng và kiểm chứng kết quả trong đúng cây. Nếu đã có API tìm theo giá trị hoặc đã giữ tham chiếu, có thể không cần tạo selector động.

## 1. Tách giá trị dữ liệu khỏi ngôn ngữ selector

Xét một fixture thử nghiệm:

```html
<section id="course-board">
  <p id="lesson:dom">Bài về DOM</p>
  <p id="2026-intro">Bài mở đầu</p>
</section>
```

Hai ID trên có thể dùng trong HTML. Quy tắc của `id` không buộc mọi giá trị phải là một identifier CSS viết trực tiếp được. Khi làm việc với ID, vẫn cần bảo đảm không rỗng, không chứa khoảng trắng ASCII và không bị lặp trong cây. [HTML Standard: Global attributes](https://html.spec.whatwg.org/multipage/dom.html#global-attributes) là nơi đối chiếu hợp đồng đó.

So sánh hai phép đọc:

```js
const rawId = "lesson:dom";
const direct = document.getElementById(rawId);
const selector = `#${CSS.escape(rawId)}`;
const queried = document.querySelector(selector);

console.log(direct === queried);
```

`getElementById()` nhận **giá trị ID**; không thêm dấu `#` và không escape bằng CSS trước khi truyền. `querySelector()` nhận **một selector**; dấu `#` có ý nghĩa ngữ pháp, còn phần sau phải biểu đạt đúng một ID.

Trong ví dụ, chuỗi tạo từ phép ghép thẳng `"#" + rawId` không đơn thuần có nghĩa là “ID nguyên vẹn lesson:dom”. Dấu hai chấm tham gia ngữ pháp selector. Chọn đúng API hoặc serialize đúng giá trị giúp tránh nhầm vai trò của dấu câu.

Đây là một quyết định thiết kế hữu ích:

| Nhu cầu của ứng dụng | Cách diễn đạt thích hợp |
| --- | --- |
| Tìm ID trong Document đã biết | `doc.getElementById(rawId)` |
| Tìm một phần tử theo ID và quan hệ trong vùng cụ thể | Selector có cấu trúc cố định, escape phần ID |
| Tìm đúng một token class | API class hoặc selector class với một token đã xác thực |
| So sánh mã dữ liệu tùy ý | Truy vấn ứng viên bằng selector cố định rồi so sánh chuỗi |
| Cập nhật lại node đã được tạo và giữ tham chiếu | Dùng tham chiếu nếu vòng đời còn hợp lệ |

Không biến mọi yêu cầu tìm kiếm thành một ô nhập selector. Một ô “mã bài học” chỉ cần nhận mã bài học. Cho người dùng hoặc dữ liệu quyết định cả biểu thức CSS làm hợp đồng đầu vào rộng hơn công việc cần làm.

### Luồng kiểm chứng một phép tìm theo mã

```mermaid
flowchart TD
    Input["Nhận giá trị ID nguyên vẹn"] --> Validate{"Đúng hợp đồng dữ liệu?"}
    Validate -->|Không| Reject["Báo dữ liệu không hợp lệ; không query"]
    Validate -->|Có| Choice{"Công việc cần selector không?"}
    Choice -->|Không| Direct["Dùng API giá trị hoặc so sánh ID"]
    Choice -->|Có| Escape["CSS.escape đúng phần identifier"]
    Escape --> Build["Ghép vào template cố định của ứng dụng"]
    Build --> Query["Query trong root đã chọn"]
    Direct --> Result["Kiểm tra số kết quả và ID gốc"]
    Query --> Result
    Result --> Ownership["Đối chiếu quan hệ sở hữu và thời điểm"]
    Ownership --> Render["Cập nhật đúng node và hiển thị bằng văn bản"]
```

Luồng không có bước đổi dữ liệu gốc thành selector đã lưu. Khi cây bị thay đổi, quay lại kiểm tra root và quan hệ hiện tại; không lặp thêm một lần escape để chữa một lỗi vòng đời.

## 2. Escape một identifier, giữ nguyên cấu trúc do mã sở hữu

`CSS.escape(value)` trả về chuỗi được serialize như một identifier CSS. Nó không tự thêm dấu `#`, dấu `.` hay quan hệ giữa các phần tử. [CSSOM: CSS.escape](https://drafts.csswg.org/cssom/#the-css.escape()-method) định nghĩa thao tác này.

```js
const root = document.getElementById("course-board");
const rawId = "lesson:dom";
const selector = `:scope > p#${CSS.escape(rawId)}`;
const lesson = root.querySelector(selector);
```

Ở đây ứng dụng sở hữu `:scope > p#`; dữ liệu chỉ đi vào phần identifier cuối. Selector biểu đạt **phần tử p con trực tiếp của root, có ID được yêu cầu**. Nó không tự đi sang document khác, cũng không tìm xuyên Shadow Root.

Hai ý tưởng dưới đây khác nhau:

```js
const idSelector = `#${CSS.escape(rawId)}`;
const structure = `:scope > p${idSelector}`;

console.log({ idSelector, structure });
```

Ta escape `rawId`, không escape `structure`. Nếu serialize cả chuỗi `:scope > p#...` như một identifier thì các dấu của cấu trúc cũng bị diễn đạt thành dữ liệu. Đó không còn là phép tìm con trực tiếp mà ta dự định.

Cùng nguyên tắc ấy khi có hai điểm dữ liệu:

```js
const panelId = "course:main";
const lessonId = "2026-intro";
const selector = `#${CSS.escape(panelId)} > #${CSS.escape(lessonId)}`;

console.log(selector);
```

Mỗi giá trị được escape tại vị trí riêng. Dấu `>` vẫn do template cố định cung cấp. Tuy vậy, nếu đã giữ `panel` thì truy vấn từ `panel` thường làm phạm vi dễ kiểm chứng hơn việc liên tục ghép ID của toàn cây.

### Chuỗi rỗng và dữ liệu bị thay thế cần hợp đồng riêng

Không có identifier hữu ích nào chỉ nhờ thêm `#` trước một chuỗi escape rỗng. Kiểm tra “có mã để tìm hay không” phải xảy ra trước phép query. Mặt khác, thuật toán serialization có xử lý thay thế NULL; đừng dùng đầu ra escape làm mã lưu trữ, khóa Map hay bằng chứng rằng hai chuỗi gốc giống nhau.

Một vài quan sát để thử trong Console, không cần ghi nhớ mọi escape bằng tay:

```js
for (const value of ["lesson:dom", "2026-intro", "unit[extra]", "-", ""]) {
  console.log({ value, escaped: CSS.escape(value) });
}

console.log(CSS.escape("\u0000") === "\uFFFD");
```

Dòng cuối minh họa lý do cần giữ giá trị gốc. Với khóa nhị phân, dữ liệu sai encoding hoặc chuỗi cần bảo toàn tuyệt đối, chọn mô hình lưu trữ/so sánh phù hợp; đừng dùng CSS serialization để sửa dữ liệu.

## 3. Đọc đúng hai lớp escape của JavaScript và CSS

Một dấu gạch chéo ngược trong selector có thể cần được viết thành hai dấu trong JavaScript string literal. Đó là hai lớp parser nối tiếp, không phải hai lần gọi `CSS.escape()`.

```js
const fromLiteral = "#lesson\\:dom";
const fromData = `#${CSS.escape("lesson:dom")}`;

console.log(fromLiteral === fromData);
console.log(fromData);
console.log(JSON.stringify(fromData));
```

`console.log()` có thể trình bày chuỗi khác với hình thức của literal trong mã nguồn. `JSON.stringify()` cho một biểu diễn có dấu nháy và escape của JSON; biểu diễn ấy phục vụ quan sát, không nên đem cả chuỗi JSON truyền vào query.

Đặc biệt, escape số ở đầu identifier có thể có dấu cách kết thúc escape mã điểm. Đừng `trim()` đầu ra của `CSS.escape()` hoặc xóa dấu cách vì thấy “không đẹp”. Những ký tự trong đầu ra có thể đang làm nhiệm vụ phân cách cú pháp. Phần [CSS Syntax: Escaping](https://www.w3.org/TR/css-syntax-3/#escaping) giải thích cách CSS đọc escape; không cần tự tái tạo thuật toán đó trong mã ứng dụng.

Một lối xử lý dễ tạo lỗi là lưu sẵn mã đã escape trong cơ sở dữ liệu rồi escape thêm ở nơi dựng selector. Hãy lưu mã gốc, chỉ chuyển sang biểu diễn CSS tại ranh giới tạo selector:

```js
const record = { id: "unit[extra]", title: "Bài bổ sung" };
const cssIdentifier = CSS.escape(record.id);
const selector = `#${cssIdentifier}`;

console.log(record.id, selector);
```

`record.id` vẫn là dữ liệu nghiệp vụ. `cssIdentifier` chỉ là biểu diễn tạm để hoàn thành một phép truy vấn cụ thể.

## 4. ID, class và giá trị thuộc tính không có cùng hợp đồng

### Token class là một đơn vị, không phải danh sách tùy ý

Selector `.name` yêu cầu một class theo ngữ pháp CSS. Nếu dữ liệu là **một token class**, có thể escape token đó. Nếu đầu vào là hai token cách nhau bằng khoảng trắng, việc escape toàn bộ không biến nó thành yêu cầu “có cả hai class”.

```js
const token = "stage:ready";
const selector = `.${CSS.escape(token)}`;
console.log(selector);
```

Với nhu cầu chỉ kiểm tra một token trên phần tử đã có, `element.classList.contains(token)` thường diễn đạt ý định trực tiếp hơn; token vẫn cần hợp lệ theo hợp đồng của `classList`. Muốn đòi hai class đã biết, dùng cấu trúc cố định hoặc kiểm tra từng token, không tách/ghép tùy tiện theo các dấu của selector.

### Đừng sửa sai ngữ cảnh bằng một hàm tên “escape”

Cú pháp selector còn có chuỗi thuộc tính, tên thuộc tính, pseudo-class, quan hệ và danh sách dấu phẩy. `CSS.escape()` không phải parser nhận cả selector rồi xác nhận selector đó diễn đạt đúng công việc. Một biểu thức đúng cú pháp vẫn có thể tìm sai gốc hoặc sai nhóm.

Khi cần so sánh một mã `data-code` với giá trị hoàn toàn tùy ý, có một lựa chọn không cần dựng selector giá trị:

```js
function findByCode(root, code) {
  if (typeof code !== "string") {
    throw new TypeError("Mã cần là chuỗi.");
  }
  return Array.from(root.querySelectorAll("[data-code]"))
    .filter((node) => node.getAttribute("data-code") === code);
}
```

Ở đây `[data-code]` là selector cố định; phép so sánh JavaScript xét đúng chuỗi hiện tại. Giá trị rỗng, dấu nháy hoặc dấu câu không cần trở thành một mẩu ngữ pháp selector. Với tập lớn hay nhiều lượt tìm, giữ Map từ mã sang node có thể thích hợp hơn việc quét lại; khi đó phải quản lý cập nhật và vòng đời của Map.

Không diễn giải đoạn trên thành quy tắc “CSS.escape không bao giờ dùng được trong chuỗi thuộc tính”. CSSOM có ví dụ sử dụng nó trong ngữ cảnh ấy. Điểm cần giữ là **biết chính xác vị trí ngữ pháp và hợp đồng dữ liệu**; không ghép mọi loại giá trị vào mọi template rồi gọi một hàm escape để kết luận đã đúng.

### Escape CSS không thay thế các ranh giới khác

- Nó không mã hóa URL cho `href` hay `src`.
- Nó không phải cách dựng HTML từ chuỗi. Nhãn văn bản trong ví dụ dưới đây đi qua `textContent`.
- Nó không xác thực mã có tồn tại trong danh mục, có duy nhất hay thuộc widget này.
- Nó không cấp quyền truy cập tài liệu khác nguồn và không vượt ranh giới cây.
- Nó không thay bước xác thực nghiệp vụ, như giới hạn độ dài hoặc quy tắc mã rỗng.

Mỗi ranh giới có một mục đích khác. Ví dụ trong bài chỉ tìm bài học trong một danh sách thử nghiệm cục bộ, không nhận hay xử lý dữ liệu nhạy cảm.

## 5. Sản phẩm mẫu: tìm mã bài có dấu câu trong đúng danh sách

### Dữ kiện và đầu ra

Tạo hai tệp dưới đây trong một thư mục thử nghiệm riêng, mở qua máy chủ HTTP tĩnh của môi trường phát triển. Không cần thư viện, tài khoản, Fetch hay lưu trữ. Danh sách được tạo từ bốn bản ghi cố định:

| ID gốc | Tên bài |
| --- | --- |
| `lesson:dom` | Cây DOM |
| `2026-intro` | Mở đầu |
| `unit[extra]` | Bài bổ sung |
| `ghi-chú` | Ghi chú học tập |

Người học nhập **ID nguyên vẹn**, không phải selector. Khi tìm được, đúng một dòng được đánh dấu và báo cáo hiển thị ID gốc, selector đã dựng, tên bài. Mã `other:notes` nằm ngoài danh sách nên không được chọn dù nó có trong trang.

Quy tắc thử nghiệm: ID nhập là chuỗi không rỗng, tối đa 80 đơn vị UTF-16, không chứa ký tự ASCII từ U+0000 đến U+0020 hoặc U+007F. Đây là hợp đồng thu hẹp của demo, không phải toàn bộ tập tên hợp lệ trong mọi hệ thống. Không `trim()` để âm thầm biến một giá trị khác thành mã cần tìm.

Tệp `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm mã bài học</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; }
    label, input, button { font: inherit; }
    input { max-width: 100%; }
    li { padding: .4rem; }
    li.is-current { outline: 2px solid #3157a4; background: #eef3ff; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f4f4f4; padding: 1rem; }
  </style>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Tìm bài bằng ID</h1>
  <form id="lookup-form" novalidate>
    <label for="lookup-id">ID nguyên vẹn</label>
    <input id="lookup-id" value="lesson:dom" maxlength="80" autocomplete="off">
    <button type="submit">Tìm trong danh sách</button>
    <button id="clear-result" type="button">Xóa kết quả</button>
  </form>
  <p id="lookup-status" role="status"></p>
  <ul id="lesson-list" aria-label="Danh sách bài thử nghiệm"></ul>
  <h2>Báo cáo truy vấn</h2>
  <pre id="lookup-report">Chưa tìm.</pre>
  <aside>
    <p id="other:notes">Ghi chú nằm ngoài danh sách bài thử nghiệm.</p>
  </aside>
</body>
</html>
```

Tệp `app.js`:

```js
"use strict";

(() => {
  const records = [
    { id: "lesson:dom", title: "Cây DOM" },
    { id: "2026-intro", title: "Mở đầu" },
    { id: "unit[extra]", title: "Bài bổ sung" },
    { id: "ghi-chú", title: "Ghi chú học tập" }
  ];

  function isAllowedId(value) {
    return typeof value === "string" &&
      value.length > 0 && value.length <= 80 &&
      !/[\u0000-\u0020\u007f]/u.test(value);
  }

  function mount(doc) {
    const form = doc.getElementById("lookup-form");
    const input = doc.getElementById("lookup-id");
    const clearButton = doc.getElementById("clear-result");
    const root = doc.getElementById("lesson-list");
    const status = doc.getElementById("lookup-status");
    const report = doc.getElementById("lookup-report");
    const view = doc.defaultView;

    if (!view || !(form instanceof view.HTMLFormElement) ||
        !(input instanceof view.HTMLInputElement) ||
        !(clearButton instanceof view.HTMLButtonElement) ||
        !(root instanceof view.HTMLUListElement) ||
        !status || !report || root.childElementCount !== 0) {
      console.error("Không thể khởi tạo: DOM thiếu, sai loại hoặc danh sách không rỗng.");
      return;
    }

    const seen = new Set();
    for (const record of records) {
      if (!isAllowedId(record.id) || seen.has(record.id) ||
          doc.getElementById(record.id) !== null) {
        console.error("Không thể khởi tạo: ID bản ghi không hợp lệ hoặc bị lặp.");
        return;
      }
      seen.add(record.id);
    }

    const fragment = doc.createDocumentFragment();
    for (const record of records) {
      const item = doc.createElement("li");
      item.id = record.id;
      item.textContent = record.title;
      fragment.append(item);
    }
    root.append(fragment);

    const css = view.CSS;
    const canEscape = typeof css?.escape === "function";
    const strategy = canEscape ? "CSS.escape + querySelectorAll" : "So sánh ID trực tiếp";

    function directItems() {
      return Array.from(root.children).filter((node) => node.localName === "li");
    }

    function clearMarks() {
      for (const item of directItems()) {
        item.classList.remove("is-current");
      }
    }

    function find(rawId) {
      if (!isAllowedId(rawId)) {
        throw new TypeError("Nhập ID 1–80 đơn vị UTF-16, không chứa dấu cách hoặc ký tự điều khiển ASCII.");
      }

      let selector = null;
      let candidates;
      if (canEscape) {
        selector = `:scope > li#${css.escape(rawId)}`;
        candidates = Array.from(root.querySelectorAll(selector));
      } else {
        candidates = directItems();
      }

      const matches = candidates.filter((item) => item.id === rawId);
      if (matches.length > 1) {
        throw new Error("Cấu trúc có ID bị lặp trong danh sách; cần sửa dữ liệu DOM.");
      }
      return { selector, matches };
    }

    function onSubmit(event) {
      event.preventDefault();
      clearMarks();
      status.textContent = "";
      report.textContent = "Chưa có kết quả mới.";
      const rawId = input.value;

      try {
        const { selector, matches } = find(rawId);
        const item = matches[0] ?? null;
        if (item) {
          item.classList.add("is-current");
        }
        status.textContent = item ? `Đã tìm: ${item.textContent}` : "Không có bài khớp trong danh sách.";
        report.textContent = JSON.stringify({
          rawId,
          strategy,
          selector,
          matches: matches.length,
          title: item?.textContent ?? null
        }, null, 2);
      } catch (error) {
        status.textContent = error.name === "SyntaxError"
          ? "Template selector không được hỗ trợ hoặc không hợp lệ; kiểm tra mã ứng dụng."
          : error.message;
        report.textContent = JSON.stringify({ rawId, error: error.name }, null, 2);
      }
    }

    function onClear() {
      clearMarks();
      status.textContent = "Đã xóa kết quả; dữ liệu danh sách không đổi.";
      report.textContent = "Chưa tìm.";
    }

    form.addEventListener("submit", onSubmit);
    clearButton.addEventListener("click", onClear);
    status.textContent = `Sẵn sàng. Cách tìm: ${strategy}.`;
  }

  mount(document);
})();
```

### Chạy và kiểm chứng một lượt

1. Mở Network, xác nhận `app.js` được tải; Console không có lỗi khởi tạo.
2. Để nguyên `lesson:dom`, bấm tìm. Báo cáo có `matches: 1`, tên “Cây DOM”; chỉ dòng tương ứng được đánh dấu.
3. Thử lần lượt `2026-intro`, `unit[extra]`, `ghi-chú`. Cả ba là dữ liệu ID, không phải chỉ dẫn viết selector.
4. Thử `other:notes`. Kết quả phải là không tìm thấy; ghi chú bên ngoài không được đánh dấu.
5. Thử `khong-co-bai`. Đây là **không khớp**, không phải lỗi cú pháp. Mọi dấu chọn cũ được xóa.
6. Thử chuỗi rỗng hoặc ` lesson:dom`. Demo từ chối dữ liệu theo hợp đồng; nó không tìm một mã đã tự trim.
7. Nhấn “Xóa kết quả”. Bốn dòng vẫn tồn tại, chỉ kết quả quan sát và dấu chọn được xóa.

Trên nhánh có `CSS.escape`, trường `selector` là selector thực tế được dùng. Trong JSON, dấu gạch chéo ngược của chuỗi được biểu diễn bằng escape JSON; không sao chép cả dấu nháy và mọi ký tự JSON rồi coi đó là selector runtime.

### Vì sao chọn cấu trúc này?

- **Template do ứng dụng sở hữu.** Cả `:scope`, `>`, `li` và `#` đều cố định; đầu vào chỉ đóng vai trò ID. Không có chức năng nhận một biểu thức CSS tùy ý.
- **Gốc truy vấn hẹp.** Mã chỉ xét li con trực tiếp của danh sách. Ghi chú bên ngoài và cấu trúc khác không trở thành kết quả do chỉ có cùng dạng tên.
- **So sánh cuối bằng ID gốc.** Sau query, `item.id === rawId` bảo vệ hợp đồng kết quả. Một chuyển đổi biểu diễn không được phép âm thầm chọn ID khác. Kiểm tra này không biến dữ liệu lỗi thành dữ liệu hợp lệ hay cam kết tìm được mọi chuỗi bất thường.
- **Kiểm tra cấu trúc trước khi dựng.** Một ID trùng với phần tử đã có làm quá trình khởi tạo dừng trước khi thêm dòng. Dữ liệu cố định không trở thành lý do bỏ qua hợp đồng duy nhất.
- **Có đường không dùng selector động.** Khi môi trường không có `CSS.escape`, ứng dụng so sánh ID của cùng các con trực tiếp. Đầu ra nghiệp vụ không phụ thuộc một bản thay thế regex tự viết.
- **Không dùng chuỗi kết quả làm HTML.** Các giá trị được ghi bằng `textContent`, báo cáo chỉ hiển thị dữ liệu. Escape CSS không chịu trách nhiệm dựng markup.

Nhánh dự phòng ở đây phục vụ danh sách nhỏ. Nó không phải tuyên bố rằng một lần quét DOM luôn tối ưu cho mọi ứng dụng. Nếu lượng dữ liệu lớn và thay đổi thường xuyên, thiết kế chỉ mục có chủ sở hữu rõ ràng; đừng thay một phép tìm sai bằng một cache không được cập nhật.

### Nhánh biên có thể tái hiện

Trong một bản sao HTML, thêm một phần tử tĩnh có `id="lesson:dom"` ngoài danh sách trước khi chạy mã. Khởi tạo phải ghi lỗi ID trùng và không thêm bốn dòng. Sau khi bỏ phần tử trùng, tải lại trang để bắt đầu fixture sạch.

Trong bản sao khác, đổi `id="lookup-report"` sang tên khác nhưng giữ mã. Khởi tạo phải dừng, không có listener được gắn một phần. Lỗi này không liên quan cách escape dấu hai chấm và không nên chữa bằng timer.

Muốn kiểm thử nhánh thiếu `CSS.escape`, dùng test harness truyền một view giả không có `CSS.escape`, cùng cấu trúc dữ liệu giả tương ứng. Không cần ghi đè API toàn cục của trình duyệt hay thay cài đặt bảo vệ. Cả hai chiến lược phải cho cùng kết quả đối với bốn ID của demo và `other:notes`.

## 6. Chẩn đoán theo đầu vào, ngữ pháp, cây và thời điểm

Trước khi sửa, ghi đủ bốn dữ kiện: giá trị gốc, template selector, root đang query và kết quả/ngoại lệ của chính lần đó. [DOM Standard: Selectors](https://dom.spec.whatwg.org/#scope-match-a-selectors-string) phân biệt selector không phân tích được với kết quả truy vấn không có phần tử.

| Quan sát | Câu hỏi tiếp theo |
| --- | --- |
| `SyntaxError` | Chuỗi runtime có đúng template? Dữ liệu đã nằm đúng một vị trí identifier chưa? Môi trường có hỗ trợ phần cú pháp cố định không? |
| `null` hoặc danh sách rỗng | ID có thật trong root? Chỉ khác chữ hoa/thường, Unicode hay một dấu cách? Độ sâu có đúng `>` không? |
| Có node nhưng sai bài | ID có bị lặp? Ứng dụng dùng giá trị gốc hay mã đã biến đổi? Root có đúng instance? |
| Báo cáo có `\\` | Đó là biểu diễn JSON hay chuỗi thực tế? Có bị escape hai lần trước query không? |
| Sau cập nhật mới không tìm thấy | Node có bị tháo/đổi ID hoặc thay Document? Mã có giữ một root cũ không còn là vùng đang hiển thị? |
| Query đúng nhưng UI không đổi | Kết quả đã được xử lý và render chưa? Escape không tự gắn handler hoặc cập nhật giao diện. |

Không sửa bằng cách bỏ dấu câu khỏi ID tại một nơi duy nhất. Nếu sản phẩm quyết định thay chuẩn ID, đó là một thay đổi dữ liệu có thể ảnh hưởng label, fragment, tham chiếu ARIA và các bảng chỉ mục. Đối với bài thử này, ta giữ nguyên dữ liệu và chọn cách tìm đúng.

Một `catch` trả về `null` cho mọi lỗi cũng làm mất bằng chứng. Có thể cùng báo “không có kết quả”, nhưng mã lúc ấy không còn phân biệt được một mã không tồn tại với một template bị hỏng. Phân loại lỗi giúp người sửa xử lý đúng lớp, thay vì tăng thời gian chờ hoặc đổi CSS không liên quan.

## Lỗi thường gặp và cách sửa

Thử mỗi ca trong một fixture riêng. Ghi lại mã gốc, selector runtime, root và kết quả của chính lần query trước khi sửa; biểu diễn đang mở trong Console không thay cho các dữ kiện ấy.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Ghép thẳng ID có dấu câu sau `#` rồi coi lỗi là thiếu phần tử. | Dấu trong dữ liệu có thể được parser đọc như cú pháp; template không còn biểu đạt một ID nguyên vẹn. | Giữ template cố định, dùng `CSS.escape(rawId)` ở phần identifier; đối chiếu với `getElementById(rawId)` trên cùng tài liệu. |
| Truyền `#` hoặc ID đã escape vào `getElementById()`. | API nhận giá trị ID, không phân tích selector; nó tìm một chuỗi khác dữ liệu ban đầu. | Truyền đúng mã gốc và kiểm tra lại `.id` của kết quả. Chỉ dựng biểu diễn CSS ở nhánh dùng selector. |
| Escape cả `:scope > li#...` hoặc escape lại mã đã serialize. | Cú pháp quan hệ bị đổi thành dữ liệu hoặc dấu escape cũ bị biểu đạt lại; selector không còn hợp đồng ban đầu. | Lưu raw ID trong model, ghép các phần cố định sau một lần escape; ghi selector thực tế để đối chiếu, không sửa mã đã escape bằng tay. |
| Xóa slash hoặc dấu cách trong đầu ra để chuỗi “gọn hơn”. | Dấu kết thúc escape mã điểm có chức năng cú pháp; chỉnh biểu diễn có thể đổi identifier được đọc. | Giữ nguyên kết quả API. Với ID số đầu, kiểm tra phép tìm thật thay vì đánh giá theo độ đẹp của chuỗi. |
| Coi `JSON.stringify(selector)` là selector để truyền tiếp vào query. | JSON thêm dấu nháy và escape phục vụ biểu diễn; đó không phải chuỗi runtime ban đầu. | Query bằng biến `selector`; chỉ stringify khi ghi báo cáo. Nếu dữ liệu đi qua JSON thật, parse đúng một lần tại biên trao đổi. |
| Tìm đúng ID ở Document rồi cập nhật dù tính năng chỉ sở hữu một danh sách. | Escape không giới hạn gốc; có thể chọn phần tử bên ngoài hoặc một tham chiếu cũ. | Query từ root đã xác định hoặc lọc đúng con trực tiếp bằng so sánh ID. Sau thay cây, kiểm tra lại quan hệ trước khi ghi. |
| Gộp mã rỗng, không khớp và selector hỏng thành một kết quả `null`. | Mất bằng chứng để phân biệt lỗi dữ liệu, trạng thái danh mục và lỗi mã ứng dụng. | Từ chối đầu vào rỗng theo hợp đồng, báo không khớp cho query hợp lệ, và giữ nhánh riêng cho ngoại lệ cú pháp. Xác nhận UI không giữ dấu chọn cũ. |

## Bài thực hành

Các fixture là dữ liệu học tập riêng, không dùng trang sản phẩm. Làm theo thứ tự từ một phép tìm tới hợp đồng nhiều loại dữ liệu, nhưng khởi tạo mới cho mỗi bài; không cộng dồn các lần sửa DOM.

1. **ID có dấu câu và root khác nhau.** Trong một tài liệu HTML chuẩn, tạo section `box` chứa một p có ID `part:review`, chữ A; tạo section `other` rỗng, cùng nối vào body. Giữ hai root. Viết ba phép tìm: ID trực tiếp từ Document, selector ID đã escape từ box và selector tương tự từ other. Nộp danh tính/kết quả của ba phép tìm, không đổi ID thành chuỗi dễ viết CSS hơn.
2. **Quan sát hai lớp biểu diễn.** Tạo một p con trực tiếp của một root có ID `42-summary`. Lưu mã gốc, đầu ra escape, selector runtime và chuỗi JSON của selector ở bốn biến riêng. Nộp bốn giá trị và phép kiểm tra selector tìm được đúng node; giải thích vì sao không bỏ dấu cách kết thúc escape hoặc escape thêm chuỗi JSON.
3. **Phép tìm sau khi cây đổi.** Dùng một root đã nối vào document, chứa p có ID `part:review`; không có node khác cùng ID. Query và giữ node, tháo node khỏi root, query lại rồi nối lại chính node ấy. Nộp bảng trước/tháo/nối lại gồm kết quả query hiện tại, `parentElement`, `isConnected` và phép so sánh với tham chiếu đã giữ. Không tạo node thay thế cùng dữ liệu.
4. **Thiếu khác với rỗng.** Tạo ba div con của root: A không có `data-code`, B có `data-code=""`, C có `data-code="review:extra"`. Viết hàm nhận chuỗi mã, dùng selector ứng viên cố định và phép so sánh giá trị để trả mảng kết quả. Nộp ID của kết quả với hai mã `""` và `"review:extra"`, cùng ba giá trị `getAttribute()`. Không dựng selector từ toàn bộ mã.
5. **Một token class và hợp đồng tìm trong widget.** Tạo ba p con trực tiếp của root: A có class `stage:ready selected`, B có class `stage:ready`, C có class `selected`; ngoài root có D cùng class với A. Viết phép tìm chỉ trả các con trực tiếp có đồng thời hai token đã biết; escape riêng token `stage:ready`. Nộp kết quả, rồi đổi A sang chỉ còn class `stage:ready` và query lại. Đối chiếu với `classList.contains()`; không coi chuỗi `stage:ready selected` là một token.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Hai phép tìm đầu trả cùng p, phép tìm trong other trả `null`. Document xét ID nguyên vẹn; box giới hạn các phần tử kết quả vào cây con của nó. Có thể đối chiếu bằng:

```js
const rawId = "part:review";
const byValue = document.getElementById(rawId);
const inBox = box.querySelector(`#${CSS.escape(rawId)}`);
const inOther = other.querySelector(`#${CSS.escape(rawId)}`);
console.log(byValue === inBox, inOther); // true, null
```

Không gọi `box.getElementById()`: API ấy không được cung cấp trên Element. Cũng không thêm `#` vào đầu vào của phép tìm trực tiếp.

2. Mã gốc vẫn là `42-summary`; đầu ra escape bắt đầu bằng escape mã điểm của chữ số 4, rồi dấu phân cách trước phần `2-summary`. Selector runtime thêm `#` ở trước. `JSON.stringify()` biểu diễn dấu slash của selector bằng escape JSON và thêm dấu nháy; bốn biến không có cùng vai trò. Đối chiếu bằng mã, không sửa chuỗi serialize:

```js
const rawId = "42-summary";
const escaped = CSS.escape(rawId);
const selector = `#${escaped}`;
const jsonView = JSON.stringify(selector);
console.log({ rawId, escaped, selector, jsonView });
console.log(root.querySelector(selector) === root.firstElementChild);
console.log(JSON.parse(jsonView) === selector); // true
```

Phép tìm phải cho `true` với fixture đã nêu. Parse JSON trả về selector ban đầu; escape thêm JSON lại biểu đạt cả ký tự của một cách trình bày, không phải raw ID.

3. Trước khi tháo, query trả node đã giữ, cha là root và `isConnected` là `true`. Sau tháo, query mới trả `null`, cha của node đã giữ là `null`, `isConnected` là `false`; biến vẫn giữ chính đối tượng đó và đọc được ID của nó. Sau nối lại vào cùng root đang trong document, query lại trả đúng đối tượng đã giữ, cha là root và connectivity là `true`. Dùng một biến để so sánh danh tính ở cả ba mốc; escape không thay thế phép kiểm tra quan hệ hoặc tự cập nhật kết quả query cũ.

4. Các giá trị lần lượt là `null`, `""`, `"review:extra"`. Mã rỗng tìm B, mã còn lại tìm C; A không tham gia ứng viên vì không có attribute. Một cách viết đúng là:

```js
function findByCode(root, code) {
  if (typeof code !== "string") throw new TypeError("Mã cần là chuỗi.");
  return Array.from(root.querySelectorAll("[data-code]"))
    .filter((node) => node.getAttribute("data-code") === code);
}
```

Selector cố định chọn phạm vi ứng viên; so sánh `===` giữ được khác biệt giữa thiếu và rỗng. Hợp đồng bài này cho phép mã rỗng, khác quy tắc ID nhập của sản phẩm mẫu.

5. Ban đầu chỉ A đạt, sau đổi class thì không có kết quả; D nằm ngoài root và B/C chỉ đạt một điều kiện. Có thể dùng:

```js
const selector = `:scope > p.${CSS.escape("stage:ready")}.selected`;
const found = Array.from(root.querySelectorAll(selector));
const checked = Array.from(root.children).filter((node) =>
  node.localName === "p" &&
  node.classList.contains("stage:ready") &&
  node.classList.contains("selected")
);
console.log(found.length === checked.length &&
  found.every((node, index) => node === checked[index]));
```

Hai danh sách phải đồng nhất theo thứ tự cây. Sau đổi class, gọi lại cả hai phép đọc để kiểm chứng; giữ NodeList tĩnh trước đó không làm nó tuyển lại thành viên.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi sau kiểm tra mô hình, không yêu cầu lặp nguyên các bài thực hành. Hãy trả lời lý do trước khi mở phần đối chiếu.

1. Một phép serialize identifier đã chạy đúng có chứng minh node tồn tại hoặc thuộc widget đang xử lý không?
2. Nếu `CSS.escape("")` trả chuỗi rỗng, vì sao không nên ghép `#` rồi báo mọi lỗi là không có bài?
3. Việc serialization thay NULL bằng ký tự thay thế cho thấy điều gì về dùng chuỗi đã escape làm khóa dữ liệu lâu dài?
4. Một phần tử có hai token class `stage:ready` và `selected`. Vì sao escape toàn bộ chuỗi hai token không diễn đạt điều kiện đồng thời có cả hai?
5. Có thể lấy phần selector hiển thị trong JSON, escape thêm lần nữa rồi query cho “chắc chắn” không? Đâu mới là dữ liệu nên giữ?
6. Nhánh không có `CSS.escape` của sản phẩm mẫu nên quét các con trực tiếp và so sánh ID hay tự thay dấu câu bằng một regex ngắn? Vì sao vẫn cần kiểm tra số kết quả?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Không. Serialize giải quyết cách biểu đạt dữ liệu tại một vị trí ngữ pháp. Sự tồn tại, gốc, độ sâu và quan hệ sở hữu cần được kiểm chứng bằng query và điều kiện của tính năng ở đúng thời điểm.
2. Không có ID để tìm theo hợp đồng đầu vào của ví dụ. Template có `#` nhưng không có identifier là lỗi khác với selector hợp lệ trả danh sách rỗng; từ chối dữ liệu sớm giữ nguyên bằng chứng chẩn đoán.
3. Đây không phải phép biến đổi bảo toàn mọi chuỗi theo kiểu mã hóa/giải mã đối xứng. Giữ raw ID làm khóa và chỉ serialize ở biên query; dữ liệu bất thường cần quy tắc riêng, không sửa ngầm bằng kết quả escape.
4. Serializer nhận một giá trị và diễn đạt nó như một identifier. Hai token cần hai điều kiện class riêng hoặc hai phép `classList.contains()`; dấu cách trong danh sách không tự trở thành toán tử “và” nhờ escape.
5. Không. JSON là biểu diễn của chuỗi selector, còn CSS serialization là biểu diễn của raw identifier. Giữ raw ID trong model, dựng selector một lần; chỉ parse JSON khi thật sự nhận một tài liệu JSON ở biên trao đổi.
6. So sánh trực tiếp trong cùng nhóm con đã biết là đường dự phòng rõ hợp đồng cho danh sách nhỏ. Một regex ngắn tự chế không đại diện đủ thuật toán CSS. Dữ liệu DOM vẫn có thể bị sửa sau mount và sinh ID lặp; hơn một kết quả là lỗi cấu trúc, không phải lý do chọn tùy tiện dòng đầu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi đầu vào được gọi rõ là raw ID, token class, dữ liệu attribute hay selector do mã tạo.
- [ ] Các phần quan hệ, tên thẻ và dấu selector thuộc template cố định của ứng dụng.
- [ ] Mỗi identifier được serialize đúng một lần, không lưu kết quả ấy thay raw ID trong model.
- [ ] API tìm theo giá trị nhận raw ID, không nhận dấu `#` hoặc chuỗi đã escape.
- [ ] Mã rỗng, dữ liệu vượt hợp đồng, query không khớp và selector hỏng có kết quả riêng.
- [ ] ID có dấu câu và số đầu được đối chiếu bằng phép tìm thật, không sửa đầu ra API bằng tay.
- [ ] Báo cáo JSON được tách khỏi selector runtime và chỉ dùng để hiển thị hoặc truyền dữ liệu.
- [ ] Query bị giới hạn đúng root và đúng độ sâu; phần tử bên ngoài không bị chọn hay cập nhật.
- [ ] Nhánh thiếu CSS.escape cho cùng kết quả nghiệp vụ với nhánh selector trên fixture hợp lệ; không tự nới hợp đồng.
- [ ] Sau thay đổi cây hoặc dữ liệu, kiểm tra lại số kết quả, quan hệ sở hữu và dùng textContent để hiển thị nhãn.

## Ghi nhớ

Giữ dữ liệu gốc trong model. Khi cần selector, ứng dụng giữ cấu trúc cố định và gọi `CSS.escape()` cho phần identifier thích hợp đúng một lần. Khi không cần ngôn ngữ selector, dùng API hoặc phép so sánh giá trị trực tiếp. Luôn kiểm tra cấu trúc, kết quả và vòng đời riêng; escape chỉ giải quyết biểu diễn của một mẩu dữ liệu tại ranh giới CSS.

## Tài liệu tham khảo

- [CSSOM: CSS.escape và serialize an identifier](https://drafts.csswg.org/cssom/#the-css.escape()-method) — đối chiếu mục đích serialization và cách đưa identifier vào một selector do ứng dụng tạo.
- [CSS Syntax Module Level 3: Escaping](https://www.w3.org/TR/css-syntax-3/#escaping) — đọc quy tắc CSS tiêu thụ dấu escape và escape mã điểm; phân biệt với cú pháp literal JavaScript.
- [Selectors Level 4: ID selectors](https://www.w3.org/TR/selectors-4/#id-selectors) và [Class selectors](https://www.w3.org/TR/selectors-4/#class-html) — tra vai trò của identifier sau `#` hoặc `.` và điều kiện khớp theo loại selector.
- [WHATWG DOM Standard: Selectors](https://dom.spec.whatwg.org/#scope-match-a-selectors-string) — tra lỗi parse, scoping root và quá trình khớp trong cây.
- [WHATWG DOM Standard: NonElementParentNode](https://dom.spec.whatwg.org/#interface-nonelementparentnode) — tra hợp đồng `getElementById` để chọn API không cần tạo selector.
- [HTML Standard: Global attributes](https://html.spec.whatwg.org/multipage/dom.html#global-attributes) — tra ID, class và dữ liệu riêng của phần tử; đối chiếu hợp đồng dữ liệu trước khi dùng trong giao diện.
