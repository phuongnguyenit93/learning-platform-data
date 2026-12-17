# Giới hạn phạm vi truy vấn và sử dụng bộ chọn `:scope`

> **Trọng tâm:** Chọn đúng gốc và viết rõ quan hệ từ gốc tới thành viên mà tính năng sở hữu. Nguyên tắc cốt lõi là kiểm tra riêng cấu trúc, dữ liệu và thời điểm đọc, không coi một selector hợp lệ là bằng chứng đã chọn đúng công việc.

## Mục tiêu học tập

- Phân biệt vị trí của phần tử được trả về với tổ tiên tham gia khớp một selector phức hợp.
- Viết selector neo vào root Element để chọn con trực tiếp hoặc hậu duệ đúng theo hợp đồng.
- Rà từng nhánh của danh sách selector và phát hiện nhánh chưa giới hạn quan hệ.
- Xây dựng phép kiểm tra thiếu hoặc thừa vị trí bắt buộc trước khi gắn hành vi cho thành phần.
- Kiểm chứng hai instance độc lập, dữ liệu lồng không thuộc sở hữu và danh sách thay đổi theo thời gian.

Một trang khóa học có thể chứa hai danh sách bài, một hộp ghi chú và một thành phần xem trước lồng bên trong danh sách. Cả ba nơi đều dùng class như `lesson`, `title` hoặc `status`. Một phép truy vấn trả về phần tử có class đúng chưa chứng minh đó là phần tử mà tính năng được quyền cập nhật.

Bài học này đi từ một câu hỏi thiết kế: **đâu là gốc quan sát và quan hệ nào phải nối gốc ấy với kết quả?** Ta dùng `:scope` để biểu đạt quan hệ trong selector, đồng thời giữ ranh giới rõ giữa phạm vi truy vấn, quyền sở hữu thành phần và thời điểm lấy danh sách. Các ví dụ chỉ thao tác trên dữ liệu học tập trong trang thử nghiệm, không gửi dữ liệu ra dịch vụ bên ngoài.

## 1. Ba phần của một hợp đồng truy vấn

Trước khi viết selector, ghi đủ ba phần:

| Phần cần xác định | Câu hỏi thực tế | Ví dụ trong bảng khóa học |
| --- | --- | --- |
| Gốc | Đối tượng nào nhận lời gọi `querySelector`? | Phần tử `section` của đúng bảng đang được mount |
| Quan hệ | Cần con trực tiếp hay hậu duệ ở bất kỳ độ sâu nào? | Danh sách trực tiếp của bảng, rồi các hàng trực tiếp của danh sách |
| Thời điểm | Danh sách phục vụ lần đọc hiện tại hay được lưu qua nhiều lần cập nhật? | Chụp lại các hàng mỗi lần người học bấm “Thống kê” |

Đối chiếu hai cách viết sau:

```js
const pageStatus = document.querySelector(".status");
const boardStatus = board.querySelector(":scope > .status");
```

Câu đầu tiên không thể hiện bảng nào là chủ sở hữu. Nó chọn kết quả đầu tiên phù hợp trong tài liệu. Nếu trang đổi thứ tự hai bảng, mã có thể cập nhật một vùng khác dù selector vẫn hợp lệ.

Câu thứ hai diễn đạt một hợp đồng hẹp: `board` phải có vùng trạng thái mang class `status` là con trực tiếp. Tuy nhiên, dùng `querySelector()` cũng chỉ lấy kết quả đầu tiên. Nếu cấu trúc vô tình có hai vùng trạng thái trực tiếp, mã chưa tự phát hiện lỗi. Với một vị trí bắt buộc và duy nhất, hãy đếm rồi kiểm tra, như sản phẩm mẫu phía dưới.

Một hợp đồng hẹp có thể cố ý thất bại sau khi HTML đổi cấu trúc. Điều đó tốt hơn việc âm thầm chọn một hậu duệ có tên giống nhau nhưng thuộc thành phần khác. Nếu thêm một wrapper là thay đổi có chủ đích, cập nhật hợp đồng và kiểm thử, không chỉ bỏ dấu `>` để làm lỗi biến mất.

Sơ đồ sau mô tả một lượt đọc của thành phần. Nhánh lỗi cấu trúc dừng việc mount; nhánh lỗi dữ liệu dừng kết quả mới của lượt đọc. Hai nhánh không nên cùng bị chữa bằng cách mở rộng selector.

```mermaid
flowchart TD
    Root["Xác định root của đúng instance"] --> Relation["Viết quan hệ và rà từng nhánh selector"]
    Relation --> Query["Truy vấn ở thời điểm cần dùng"]
    Query --> Count{"Đủ đúng các vị trí bắt buộc?"}
    Count -->|Không| Structure["Báo lỗi cấu trúc; không mount một phần"]
    Count -->|Có| Members["Chọn thành viên thuộc hợp đồng"]
    Members --> Read["Đọc và xác thực dữ liệu cả lượt"]
    Read --> Valid{"Dữ liệu hợp lệ?"}
    Valid -->|Không| DataError["Báo lỗi; không công bố kết quả mới"]
    Valid -->|Có| Update["Cập nhật đúng node và vùng trạng thái"]
    Update --> Check["Đối chiếu instance khác và phần lồng"]
```

## 2. Gốc truy vấn và tổ tiên dùng để khớp selector

Trong lời gọi trên một Element, kết quả của `querySelector()` và `querySelectorAll()` là các phần tử hậu duệ phù hợp. Điều này không có nghĩa mọi phần của một selector phức hợp chỉ được nhìn vào phần cây bên dưới Element đó.

Xét fixture độc lập:

```html
<main class="course-page">
  <section id="panel">
    <button class="start" type="button">Bắt đầu</button>
  </section>
</main>
```

Với đúng cấu trúc này:

```js
const panel = document.getElementById("panel");

console.log(panel.querySelector(".course-page .start")?.textContent);
// Bắt đầu

console.log(panel.querySelector(":scope .course-page .start"));
// null
```

Kết quả thứ nhất vẫn là nút nằm trong `panel`. Nhưng điều kiện tổ tiên `.course-page` được thỏa bởi `main` bên ngoài `panel`. Không có phần tử bên ngoài nào được trả về; phần nằm ngoài chỉ tham gia việc khớp quan hệ của selector.

Ở câu thứ hai, selector yêu cầu một `.course-page` ở dưới gốc `panel`, rồi mới đến nút. Fixture không có cây con như vậy, nên không có kết quả. Bài thử này cho thấy sự khác nhau giữa **vị trí của kết quả** và **điều kiện quan hệ dùng để chọn kết quả**. Hợp đồng API được định nghĩa trong [DOM Standard: scope-match](https://dom.spec.whatwg.org/#scope-match-a-selectors-string).

Không cần thêm `:scope` vào mọi truy vấn đơn giản. Nếu ý định chỉ là “mọi hậu duệ có class `start`”, `panel.querySelectorAll(".start")` đã diễn đạt ý đó. `:scope` hữu ích khi cần neo một quan hệ vào đúng đối tượng nhận lời gọi, hoặc khi muốn bỏ sự phụ thuộc ngầm vào tổ tiên bên ngoài.

## 3. Dùng `:scope` để viết quan hệ, không chỉ để thêm tiền tố

Trong truy vấn Element của bài này, `:scope` làm mốc cho chính Element đang nhận lời gọi. Sau đó, dấu kết hợp quyết định ta đi theo quan hệ nào. Phân biệt bốn câu sau trên một danh sách có các hàng và một danh sách phụ lồng bên trong một hàng:

| Selector gọi trên `list` | Ý định được biểu đạt |
| --- | --- |
| `.lesson` | Mọi phần tử class `lesson` ở dưới `list`, kể cả trong phần lồng |
| `:scope .lesson` | Quan hệ hậu duệ từ gốc `list`; vẫn không giới hạn độ sâu |
| `:scope > .lesson` | Chỉ phần tử `lesson` có cha trực tiếp là `list` |
| `:scope > .lesson > .title` | Tiêu đề trực tiếp của từng hàng trực tiếp |

` :scope` không tự có nghĩa là “con trực tiếp”. Chính `>` thể hiện quan hệ đó. Nếu cấu trúc đã có danh sách phụ, thay `.lesson` bằng `:scope .lesson` không loại danh sách phụ ra khỏi kết quả.

### Root không tự trở thành một kết quả hậu duệ

Nếu cần kiểm tra chính phần tử gốc, dùng `matches()`, không dựa vào việc nó xuất hiện trong kết quả truy vấn hậu duệ:

```js
const root = document.createElement("section");
root.className = "lesson-board";

console.log(root.matches(".lesson-board")); // true
console.log(root.querySelector(":scope"));  // null
```

Hai phép hỏi khác nhau: một bên hỏi gốc có hợp điều kiện hay không; bên còn lại yêu cầu tìm một kết quả hậu duệ. Tương tự, đừng dùng truy vấn của `root` để mong lấy phần tử anh em bên ngoài. Khi công việc thực sự thuộc cha hoặc tài liệu, chọn gốc phù hợp và ghi ý định ấy rõ trong mã.

Ví dụ trong bài dùng Element làm root. Document, DocumentFragment và ShadowRoot là những bối cảnh khác; không nên sao chép một phép kiểm tra dựa trên `root.matches()` sang chúng mà không xem lại loại đối tượng. Nếu muốn xử lý con trực tiếp của một fragment, có thể lấy `Array.from(fragment.children)` rồi lọc bằng `matches()` trên từng phần tử, thay vì giả định mọi quy tắc của root Element đều giữ nguyên.

### Danh sách selector có nhiều nhánh

Dấu phẩy chia selector thành các nhánh độc lập. Mốc của nhánh đầu không tự áp vào nhánh thứ hai:

```js
const broad = board.querySelectorAll(":scope > .status, .hint");
const direct = board.querySelectorAll(":scope > .status, :scope > .hint");
```

`broad` có thể chứa `.hint` ở sâu bên trong bảng. `direct` chỉ yêu cầu con trực tiếp ở cả hai nhánh. Khi đọc một danh sách selector, kiểm tra từng nhánh như một hợp đồng riêng, không đọc dấu phẩy như “và tiếp tục cùng mốc”.

Không chuyển chuỗi selector tùy ý sang dạng “đã giới hạn” bằng `selector.split(",")`. Dấu phẩy còn có thể nằm trong các cấu trúc lồng như `:is(...)` hoặc trong giá trị chuỗi. Với một thành phần nhỏ, các selector cố định do tác giả viết và kiểm thử dễ bảo trì hơn một bộ chuyển đổi chuỗi không có bộ phân tích cú pháp CSS.

## 4. Từ ranh giới cây đến quyền sở hữu thành phần

Phạm vi DOM chỉ giải thích nơi phần tử nằm trong cây. Nó không biết hàng nào thuộc dữ liệu của bảng chính và hàng nào thuộc một widget nhúng.

Giả sử một bảng có cấu trúc:

```text
section.lesson-board
├── h2
├── div.controls
├── ul.items
│   ├── li.lesson (bài DOM)
│   ├── li.lesson (bài Sự kiện)
│   └── li.lesson (bài Biểu mẫu)
│       └── section.embedded
│           └── p.lesson (ví dụ của thành phần lồng)
└── p.status
```

Từ bảng chính, `.lesson` hợp lệ về mặt cú pháp nhưng quá rộng về mặt nghiệp vụ. Phần tử `p.lesson` của widget không phải một hàng cần cộng thời lượng. Có hai cách thiết kế đáng cân nhắc:

- **Quan hệ cấu trúc cố định:** lấy `ul.items` trực tiếp của bảng, rồi lấy `:scope > li.lesson` từ danh sách đó. Đây là cách sản phẩm mẫu dùng.
- **Quan hệ sở hữu riêng:** nếu hàng có thể nằm trong nhiều lớp nhóm hợp lệ, quy định root của từng instance và lọc theo chủ sở hữu gần nhất. Khi dùng `closest()` cho cách này, vẫn phải kiểm tra kết quả có đúng root được giao hay không; một ancestor bên ngoài không tự trở thành chủ sở hữu hợp lệ.

Cách thứ nhất dễ quan sát hơn trong một bảng nhỏ vì số bước ít và HTML nói rõ hợp đồng. Cách thứ hai hợp khi cấu trúc nhóm biến đổi theo thiết kế. Không dùng kết hợp cả hai chỉ để “chắc hơn” nếu không có một quy tắc nghiệp vụ cụ thể.

Đây cũng không phải một cơ chế bảo mật hay cách cô lập mã của bên không tin cậy. `:scope` giúp chọn đúng phần tử; nó không hạn chế đoạn JavaScript khác truy cập document, không tự tạo Shadow DOM và không cấp thêm quyền xuyên iframe. Muốn tìm trong shadow tree hoặc tài liệu của iframe, trước hết phải có đúng root và quyền truy cập của bối cảnh ấy. Truy vấn ngoài shadow host không tự đi vào cây shadow chỉ nhờ thêm `:scope`.

## 5. Sản phẩm mẫu: thống kê hai bảng bài học độc lập

### Dữ kiện và điều kiện chạy

Tạo hai file sau trong một thư mục thử nghiệm riêng, phục vụ chúng qua máy chủ HTTP tĩnh của môi trường học tập. Không cần API, dữ liệu thật hay thư viện. Mã không yêu cầu người học nhập selector CSS.

Trang có hai bảng cùng dùng class `lesson-board`, `items`, `lesson` và `status`. Bảng A có ba hàng với thời lượng 20, 15, 25 phút. Bên trong hàng thứ ba có widget phụ mang class `lesson`, cố ý đặt `data-minutes="999"`. Bảng B có hai hàng 10 và 30 phút. Đầu ra cần đạt:

- Bảng A ban đầu báo 3 bài và tổng 60 phút, không phải 4 bài hay 1059 phút.
- Bảng B báo 2 bài và tổng 40 phút, độc lập với bảng A.
- Thêm một hàng 10 phút vào A rồi thống kê phải cho 4 bài, tổng 70 phút.
- Mã không trực tiếp thay đổi `hidden` của phần tử `lesson` thuộc widget nhúng; việc ẩn hàng cha vẫn có thể làm cả widget không được hiển thị.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử phạm vi truy vấn</title>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; margin: 1.5rem; }
    main { display: grid; gap: 1.5rem; max-width: 55rem; }
    .lesson-board { border: 1px solid #777; padding: 1rem; }
    .controls { display: flex; gap: .5rem; flex-wrap: wrap; }
    .items { padding-left: 1.5rem; }
    .items > li { margin-block: .75rem; }
    .embedded { border-left: .25rem solid #999; padding-left: .75rem; }
    .status { font-weight: 600; }
    [hidden] { display: none !important; }
  </style>
  <script src="app.js" defer></script>
</head>
<body>
  <h1>Thống kê theo đúng bảng</h1>
  <main id="boards">
    <section class="lesson-board" data-board="A">
      <h2>Bảng A</h2>
      <div class="controls">
        <label>
          Chủ đề
          <select class="topic">
            <option value="all">Tất cả</option>
            <option value="dom">DOM</option>
            <option value="events">Sự kiện</option>
          </select>
        </label>
        <button type="button" class="refresh">Thống kê</button>
        <button type="button" class="add">Thêm bài 10 phút</button>
      </div>
      <ul class="items">
        <li class="lesson" data-topic="dom" data-minutes="20">
          <span class="title">Đọc cây DOM</span>
        </li>
        <li class="lesson" data-topic="events" data-minutes="15">
          <span class="title">Nhận sự kiện</span>
        </li>
        <li class="lesson" data-topic="dom" data-minutes="25">
          <span class="title">Cập nhật DOM</span>
          <section class="embedded" aria-label="Ví dụ thành phần nhúng">
            <p class="lesson" data-topic="events" data-minutes="999">
              Nội dung minh họa, không phải hàng của bảng A
            </p>
          </section>
        </li>
      </ul>
      <p class="status" role="status"></p>
    </section>

    <section class="lesson-board" data-board="B">
      <h2>Bảng B</h2>
      <div class="controls">
        <label>
          Chủ đề
          <select class="topic">
            <option value="all">Tất cả</option>
            <option value="dom">DOM</option>
            <option value="events">Sự kiện</option>
          </select>
        </label>
        <button type="button" class="refresh">Thống kê</button>
        <button type="button" class="add">Thêm bài 10 phút</button>
      </div>
      <ul class="items">
        <li class="lesson" data-topic="dom" data-minutes="10">
          <span class="title">Chọn node</span>
        </li>
        <li class="lesson" data-topic="events" data-minutes="30">
          <span class="title">Gỡ listener</span>
        </li>
      </ul>
      <p class="status" role="status"></p>
    </section>
  </main>
</body>
</html>
```

File `app.js`:

```js
"use strict";

function requireOne(root, selector, label) {
  const found = root.querySelectorAll(selector);
  if (found.length !== 1) {
    throw new Error(`Cần đúng một ${label}; thấy ${found.length}.`);
  }
  return found[0];
}

function mountBoard(root) {
  if (!root || root.nodeType !== 1 || !root.matches(".lesson-board")) {
    throw new TypeError("Root phải là phần tử lesson-board.");
  }

  const list = requireOne(root, ":scope > ul.items", "danh sách trực tiếp");
  const controls = requireOne(root, ":scope > .controls", "vùng điều khiển");
  const status = requireOne(root, ":scope > .status", "vùng trạng thái");
  const topic = requireOne(controls, ":scope > label > select.topic", "bộ lọc");
  const refresh = requireOne(controls, ":scope > button.refresh", "nút thống kê");
  const add = requireOne(controls, ":scope > button.add", "nút thêm bài");
  const allowedTopics = new Set(["all", "dom", "events"]);
  let added = 0;
  let disposed = false;

  function rowsNow() {
    return Array.from(list.querySelectorAll(":scope > li.lesson"));
  }

  function readRows() {
    return rowsNow().map((element) => {
      const raw = element.getAttribute("data-minutes");
      const rowTopic = element.getAttribute("data-topic");
      if (raw === null || !/^[1-9][0-9]*$/.test(raw)) {
        throw new Error("Thời lượng phải là chuỗi số nguyên dương.");
      }
      const minutes = Number(raw);
      if (!Number.isSafeInteger(minutes) || minutes > 180) {
        throw new Error("Mỗi bài phải từ 1 đến 180 phút.");
      }
      if (rowTopic !== "dom" && rowTopic !== "events") {
        throw new Error("Một hàng có chủ đề ngoài hợp đồng.");
      }
      return { element, minutes, topic: rowTopic };
    });
  }

  function render() {
    if (disposed) return;
    try {
      const selectedTopic = topic.value;
      if (!allowedTopics.has(selectedTopic)) {
        throw new Error("Bộ lọc có giá trị không được hỗ trợ.");
      }
      const rows = readRows();
      const selected = rows.filter((row) =>
        selectedTopic === "all" || row.topic === selectedTopic
      );
      // Chỉ đổi DOM sau khi đã kiểm tra toàn bộ dữ liệu của lần đọc.
      for (const row of rows) {
        row.element.hidden =
          selectedTopic !== "all" && row.topic !== selectedTopic;
      }
      const total = selected.reduce((sum, row) => sum + row.minutes, 0);
      status.textContent = `${selected.length} bài, tổng ${total} phút.`;
    } catch (error) {
      status.textContent = `Không thống kê: ${error.message}`;
    }
  }

  function addLesson() {
    if (disposed) return;
    if (rowsNow().length >= 20) {
      status.textContent = "Giới hạn thử nghiệm là 20 hàng trực tiếp.";
      return;
    }
    added += 1;
    const doc = root.ownerDocument;
    const row = doc.createElement("li");
    row.className = "lesson";
    row.dataset.topic = "dom";
    row.dataset.minutes = "10";
    const title = doc.createElement("span");
    title.className = "title";
    title.textContent = `Bài bổ sung ${added}`;
    row.append(title);
    list.append(row);
    render();
  }

  topic.addEventListener("change", render);
  refresh.addEventListener("click", render);
  add.addEventListener("click", addLesson);
  render();

  return {
    refresh: render,
    dispose() {
      if (disposed) return;
      disposed = true;
      topic.removeEventListener("change", render);
      refresh.removeEventListener("click", render);
      add.removeEventListener("click", addLesson);
    }
  };
}

const host = document.getElementById("boards");
if (!host) {
  console.error("Không tìm thấy vùng boards.");
} else {
  for (const root of host.querySelectorAll(":scope > .lesson-board")) {
    try {
      mountBoard(root);
    } catch (error) {
      console.error("Không mount được một bảng:", error);
    }
  }
}
```

### Quan sát một lượt hợp lệ

Mở trang và kiểm tra hai vùng trạng thái ban đầu. Ở A, chọn DOM: chỉ hai hàng DOM trực tiếp được giữ hiển thị và kết quả là **2 bài, tổng 45 phút**. Hàng Sự kiện của A bị ẩn; bảng B vẫn báo 2 bài và 40 phút. Đổi lại “Tất cả”, bấm thêm một lần: A phải báo 4 bài và 70 phút.

Widget nhúng nằm bên trong hàng DOM thứ ba. Khi chọn Sự kiện, cả hàng cha của widget bị ẩn theo bộ lọc; đó là hệ quả hiển thị của việc ẩn cha, không phải mã đã trực tiếp sửa `hidden` của `p.lesson` trong widget. Để kiểm chứng đúng ranh giới, xem property `hidden` trên chính `p` ấy: mã thống kê không đổi nó. Đừng dùng nhận xét “khối nhúng luôn nhìn thấy” làm tiêu chí, vì visibility còn phụ thuộc tổ tiên.

Trong Console của đúng tài liệu, thử hai phép đếm:

```js
const boardA = document.querySelector('[data-board="A"]');
const listA = boardA.querySelector(":scope > ul.items");

console.log(listA.querySelectorAll(".lesson").length);
console.log(listA.querySelectorAll(":scope > li.lesson").length);
```

Ngay sau lần tải ban đầu, hai tổng lần lượt là 4 và 3. Sau một lần thêm, chúng là 5 và 4. Selector rộng vẫn trả về dữ kiện có thật; sai nằm ở việc dùng dữ kiện ấy như số hàng của bảng chính.

### Vì sao cấu trúc và mã được chọn như vậy?

1. **Truyền root khi mount:** cùng một hàm hoạt động cho cả A và B mà không gắn selector vào ID của từng instance. Biến `list`, `status` và `topic` nằm trong closure của đúng lần mount.
2. **Chốt quan hệ ở từng bước:** lấy danh sách trực tiếp của bảng, rồi hàng trực tiếp của danh sách. Một chuỗi class chung không vô tình tuyển thêm hàng trong widget lồng.
3. **Đếm vị trí bắt buộc:** thiếu hoặc thừa một vùng trực tiếp là lỗi cấu trúc. Mã dừng trước khi gắn listener, thay vì chọn vùng đầu tiên cho “chạy được”.
4. **Chụp lại hàng ở lúc cần dùng:** `querySelectorAll()` trả danh sách tĩnh. Hàm `rowsNow()` gọi lại ở mỗi lượt, nên hàng vừa thêm không cần một timer hay cập nhật thủ công một danh sách đã lưu.
5. **Dữ liệu và selector tách nhau:** chủ đề là một giá trị có tập cho phép. Mã so sánh giá trị sau khi chọn đúng hàng, không ghép đầu vào người dùng thành CSS. `textContent` được dùng để báo kết quả, không dựng HTML từ thông báo.

Giới hạn 20 hàng và 180 phút là quy tắc riêng để thí nghiệm dễ kiểm thử, không phải giới hạn của DOM. Khi một framework tháo bảng khỏi trang, phía sở hữu instance nên giữ object mà `mountBoard()` trả về rồi gọi `dispose()`. Ví dụ khởi động trang độc lập không cần tháo bảng ngay sau khi mount; không gọi `mountBoard()` lặp lại trên cùng root chỉ để cập nhật kết quả.

### Thử nhánh biên có đầu ra rõ ràng

Trong bản sao HTML, đổi `data-minutes="20"` của hàng trực tiếp đầu A thành `"0"`. Tải lại: A phải báo lỗi dữ liệu, không báo tổng 40 hay bỏ qua hàng lỗi. B vẫn khởi tạo bình thường. Sửa lại `20` trước lượt tiếp theo. Mã chỉ đổi `hidden` của các hàng sau khi đọc và xác thực đủ cả lượt; khi dữ liệu sai sau một lần thống kê hợp lệ, các hàng vẫn giữ trạng thái hiển thị của lượt hợp lệ trước, còn trạng thái báo lỗi nói rõ không có kết quả mới.

Ở một bản sao khác, đổi `data-minutes="999"` của phần tử nằm trong widget thành `"không phải số"`. Hai bảng vẫn có kết quả như ban đầu. Đây là phép thử chống đọc nhầm phạm vi, không phải gợi ý bỏ qua dữ liệu lỗi của hàng trực tiếp.

Cuối cùng, thêm một `p.status` làm con trực tiếp thứ hai của A. Console phải báo cần đúng một vùng trạng thái, còn B vẫn hoạt động. Không đổi sang `.status` bất kỳ để lờ đi lỗi. Khi xóa phần tử dư rồi tải lại, A phải hoạt động trở lại.

## 6. Những điều `:scope` không tự giải quyết

### Không cập nhật lại danh sách đã chụp

```js
const firstRead = listA.querySelectorAll(":scope > li.lesson");
const before = firstRead.length;
const next = document.createElement("li");
next.className = "lesson";
next.dataset.topic = "dom";
next.dataset.minutes = "10";
next.textContent = "Hàng thử riêng";
listA.append(next);

console.log(firstRead.length === before); // true
console.log(listA.querySelectorAll(":scope > li.lesson").length === before + 1);
// true
next.remove();
```

Dùng đoạn này trong một lượt thử độc lập rồi bấm thống kê lại. Danh sách tĩnh vẫn giữ những tham chiếu đã chọn, không trở thành một bản sao sâu của các node. Nếu node được sửa hoặc tháo sau đó, các tham chiếu vẫn là đối tượng ấy. Để kiểm tra kết quả tại một thời điểm, ghi mảng chuỗi hoặc số đã đọc, thay vì chỉ mở object trong Console sau nhiều lần đổi cây.

### Không biến chuỗi CSS sai thành “không tìm thấy”

Selector sai cú pháp có thể ném `SyntaxError`, còn selector hợp lệ nhưng không có kết quả cho `null` hoặc danh sách rỗng. Không gộp hai trường hợp thành một “lỗi scope”.

Với selector do tác giả kiểm soát, sửa đúng cú pháp. Khi ứng dụng thật phải tìm theo một ID động, dùng giao diện nhận ID trực tiếp nếu root phù hợp, hoặc thoát riêng giá trị định danh trước khi đưa vào selector:

```js
function findDescendantById(root, id) {
  if (typeof id !== "string" || id.length === 0) {
    return null;
  }
  return root.querySelector(`#${CSS.escape(id)}`);
}
```

Đây là tìm **hậu duệ** theo ID trong root, không phải kiểm tra root và cũng không phải bảo đảm ID duy nhất trong cả tài liệu. `CSS.escape()` chỉ tạo phần định danh phù hợp trong CSS; nó không kiểm tra quyền truy cập, không biến selector nguyên chuỗi thành một điều kiện nghiệp vụ an toàn và không sửa dữ liệu sai loại. Bản chính của sản phẩm mẫu không cần selector động này.

### Không giữ hợp đồng đúng sau mọi lần đổi cấu trúc

Nếu `list` vẫn là object cũ nhưng giao diện đã thay cả `ul.items` bằng một node mới, truy vấn trên biến cũ sẽ nhìn cây cũ. Hãy chốt vòng đời: hoặc thành phần tự quản lý việc cập nhật bên trong danh sách đang giữ, hoặc khi thay root con thì tháo instance cũ và mount lại theo hợp đồng mới. Một lần `querySelectorAll()` mới trên node đã tách khỏi trang không tự đổi sang node trông giống nó trên màn hình.

Không dùng `isConnected` như bằng chứng duy nhất về quyền sở hữu. Một node còn nối với document nhưng đã được chuyển sang bảng khác vẫn có thể không còn thuộc instance cũ. Kiểm tra quan hệ với root, hoặc quản lý thay đổi qua một nơi duy nhất, tùy thiết kế của thành phần.

## 7. Chẩn đoán theo gốc, quan hệ và thời điểm

Khi chọn sai phần tử, ghi một mẫu báo cáo nhỏ trước khi sửa mã:

| Bằng chứng | Cách đọc | Câu hỏi cần trả lời |
| --- | --- | --- |
| Root | Loại node, `tagName`, ID hoặc nhãn instance | Có đang ở đúng bảng và đúng document không? |
| Selector nguyên vẹn | Chuỗi trước khi gọi API | Có nhánh dấu phẩy nào chưa neo quan hệ không? |
| Kết quả từng phần tử | Tên, `parentElement`, nhãn dữ liệu | Kết quả là con trực tiếp hay phần nằm trong widget? |
| Danh sách trước và sau thay đổi | Mảng giá trị primitive của từng lượt | Đang đọc danh sách cũ hay đã truy vấn mới? |
| Lỗi | `error.name`, bước xảy ra | Sai cú pháp, sai root, thiếu cấu trúc hay dữ liệu không hợp lệ? |

Ví dụ đối chiếu kết quả mà không sửa cây:

```js
const rootA = document.querySelector('[data-board="A"]');
const inspectedList = rootA.querySelector(":scope > ul.items");
const inspected = Array.from(inspectedList.querySelectorAll(".lesson"), (node) => ({
  tag: node.tagName,
  topic: node.getAttribute("data-topic"),
  minutes: node.getAttribute("data-minutes"),
  direct: node.parentElement === inspectedList
}));
console.table(inspected);
```

Dòng của widget có `direct: false`. Trước khi mở rộng mã xử lý thời lượng, hãy sửa việc tuyển thành viên. Ngược lại, khi tất cả dòng đã có `direct: true` nhưng một giá trị phút không đúng hợp đồng, đó là lỗi dữ liệu cần xử lý riêng, không phải lý do đổi selector lần nữa.

Một truy vấn rộng hơn có thể che lỗi cấu trúc thay vì sửa nó. Khi `:scope > ul.items` trả rỗng sau khi ai đó thêm wrapper, trước hết quyết định wrapper ấy có phải thiết kế mới hay không. Nếu có, viết lại hợp đồng, ví dụ root → vùng nội dung trực tiếp → danh sách trực tiếp. Nếu không, khôi phục HTML đúng cấu trúc. Đừng chọn “bất kỳ `ul` nào tìm thấy đầu tiên” khi trang đã có widget nhúng.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần được thử trên fixture sạch. Ghi lại root, selector nguyên vẹn và quan hệ cha của kết quả, thay vì chỉ báo rằng “query bị sai”.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `document.querySelector(".status")` trong hàm mount của mọi bảng. | Truy vấn gắn với tài liệu và lấy kết quả đầu; A và B có thể cùng ghi lên một vùng. | Truyền root của instance, kiểm tra đúng một `:scope > .status`, rồi bấm riêng từng bảng và đối chiếu cả hai kết quả. |
| Đổi `.lesson` thành `:scope .lesson` để loại widget lồng. | Khoảng trắng vẫn là quan hệ hậu duệ; hàng và nội dung widget tiếp tục bị cộng chung. | Nếu hợp đồng là hàng trực tiếp, dùng `:scope > li.lesson` trên đúng danh sách; kiểm tra 3 hàng thay vì 4 phần tử ở A ban đầu. |
| Chỉ neo nhánh đầu của `:scope > .status, .hint`. | Nhánh `.hint` độc lập vẫn tuyển phần tử ở sâu trong thành phần lồng. | Viết quan hệ cho từng nhánh cần trực tiếp, rồi kiểm tra nhãn và cha của từng hint thay vì chỉ tổng số. |
| Dùng `querySelector()` cho vị trí bắt buộc duy nhất rồi bỏ qua trường hợp có hai kết quả. | Kết quả đầu tiên che lỗi cấu trúc; handler có thể ghi một trong hai vùng tùy thứ tự cây. | Đếm bằng `querySelectorAll()` và yêu cầu đúng một; ca thêm vùng trực tiếp thứ hai phải dừng mount trước khi gắn listener. |
| Giữ một NodeList từ lần mount rồi dùng lại để thống kê hàng vừa thêm. | `querySelectorAll()` trả thành viên tĩnh; selector đúng không tuyển ngược node mới vào danh sách cũ. | Gọi lại truy vấn ở lúc thống kê, hoặc chốt rõ công việc chỉ xử lý snapshot; so sánh mảng key của hai lần đọc. |
| Bắt mọi lỗi selector rồi trả `null` như thể không có thành viên. | Lỗi cú pháp bị che thành dữ liệu rỗng, làm khó phân biệt lỗi tác giả với kết quả hợp lệ. | Với selector cố định, sửa cú pháp; khi chẩn đoán, giữ `error.name` và chuỗi đầu vào. Selector hợp lệ không khớp mới cho kết quả rỗng. |
| Thay cả `ul.items` nhưng tiếp tục dùng closure của instance cũ. | Biến `list` vẫn chỉ cây cũ; việc query lại không tự tìm node mới đang hiển thị. | Chốt quyền thay cấu trúc: gọi `dispose()` cho instance cũ rồi mount lại khi thay vị trí bắt buộc; kiểm tra chỉ một bộ handler còn hiệu lực. |

## Bài thực hành

Mỗi lượt dưới đây dùng một bản sao hoặc tải lại trang gốc trước khi bắt đầu. Các kết quả là dữ kiện của ví dụ, không phải số đo hiệu năng trình duyệt.

1. **Đếm theo độ sâu.** Trên A lúc ban đầu, ghi dự đoán cho `.lesson`, `:scope .lesson` và `:scope > li.lesson` khi gọi trên `ul.items`. Sau đó chạy cả ba và giải thích dòng nào thuộc widget.
2. **Rà từng nhánh.** Thêm `p.hint` trực tiếp dưới A và thêm một `p.hint` trong widget. So sánh hai danh sách `:scope > .status, .hint` và `:scope > .status, :scope > .hint`. Nêu tập kết quả theo nhãn, không chỉ tổng số.
3. **Chứng minh không phụ thuộc bảng đứng trước.** Đưa B lên trước A trong `main`, không sửa JavaScript. Kiểm tra kết quả ban đầu và bấm thêm vào A. Ghi hai vùng trạng thái; B không được đổi thành tổng của A.
4. **Thay vị trí bắt buộc.** Bọc `ul.items` của A trong một `div` mới. Dự đoán bước khởi tạo nào lỗi. Viết một hợp đồng cấu trúc mới nếu wrapper là thiết kế được duyệt; không chỉ bỏ mọi `>`.
5. **Phân biệt snapshot và cây hiện tại.** Chụp một NodeList hàng trực tiếp, thêm hàng hợp lệ rồi đọc lại tổng từ danh sách cũ và từ lời gọi mới. Cuối lượt tháo hàng thử hoặc tải lại. Giải thích tại sao `:scope` đúng không làm NodeList cũ trở thành tập hợp sống.

<details>
<summary>Gợi ý đối chiếu kết quả của các lượt tự thử</summary>

1. Trên `ul.items` của A, hai selector hậu duệ đều cho 4 phần tử `lesson`; selector con trực tiếp cho 3 `li`. Widget là `p.lesson` ở sâu dưới hàng thứ ba, không phải một hàng trực tiếp.
2. Nhánh `.hint` trong selector đầu chọn cả hint trực tiếp và hint lồng. Selector thứ hai chỉ chọn vùng trạng thái trực tiếp và hint trực tiếp. Dấu phẩy không truyền mốc của một nhánh sang nhánh khác.
3. A vẫn 3 bài/60 phút rồi 4 bài/70 phút; B vẫn 2 bài/40 phút. Mỗi lần `mountBoard()` giữ riêng root và các vị trí của instance đó. Thứ tự cây của hai root không thay đổi dữ liệu mà mỗi root sở hữu.
4. `requireOne(root, ":scope > ul.items", ...)` thấy 0 nên dừng trước khi gắn listener. Nếu thiết kế mới yêu cầu `div.content` trực tiếp, có thể xác minh đúng một `:scope > .content` rồi đúng một `:scope > ul.items` từ vùng ấy. Cũng cần cập nhật HTML và phép thử thiếu/thừa wrapper.
5. NodeList đã chụp vẫn giữ số thành viên trước khi thêm; lời gọi mới có thêm một hàng. Thành viên mới xuất hiện trong cây không được tuyển ngược vào một danh sách tĩnh. Phải chọn thời điểm truy vấn theo nhu cầu của công việc.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo hợp đồng của truy vấn và vòng đời thành phần, không chỉ ghi tên API.

1. Một root Element có class `lesson-board`. Vì sao `root.matches(".lesson-board")` có thể là `true` trong khi `root.querySelector(":scope")` cho `null`?
2. Có thể coi selector `":scope > ["` và selector hợp lệ `":scope > .absent"` là cùng một kết quả “không tìm thấy” không? Cần giữ bằng chứng nào khi chẩn đoán?
3. Nút nằm trong `panel` nhưng selector `".course-page .start"` chỉ khớp nhờ tổ tiên bên ngoài. Kết quả đó có chứng minh API đã trả phần tử nằm ngoài `panel` không?
4. Một node vẫn có `isConnected === true` sau khi bị chuyển từ bảng A sang bảng B. Vì sao dữ kiện này chưa xác nhận node vẫn thuộc công việc của A?
5. Khi ẩn hàng cha của widget, widget không nhìn thấy dù `widget.hidden` vẫn là `false`. Có thể kết luận handler của bảng đã trực tiếp đổi `hidden` của widget không?
6. Thêm `:scope` có ngăn một script khác đọc document, tự đi xuyên shadow tree hoặc cấp quyền đọc DOM iframe khác origin không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. `matches()` kiểm tra chính Element nhận lời gọi. Truy vấn trên Element tìm kết quả hậu duệ; root làm mốc quan hệ chứ không tự trở thành hậu duệ của nó.
2. Không. Chuỗi đầu sai cú pháp và có thể ném `SyntaxError`; chuỗi sau hợp lệ nhưng không khớp. Ghi chuỗi nguyên vẹn, loại lỗi, root và bước xảy ra để không biến lỗi lập trình thành dữ liệu rỗng.
3. Không. Phần tử trả về vẫn ở trong `panel`; điều kiện tổ tiên đã xét quan hệ rộng hơn gốc truy vấn. Cần phân biệt ứng viên trả về với các node dùng để kiểm chứng selector.
4. `isConnected` chỉ nói về việc nối với một Document. Quyền sở hữu cần kiểm tra quan hệ với đúng root hoặc tuân theo nơi quản lý thay đổi; node có thể còn trong document nhưng đã rời instance cũ.
5. Không. Hiển thị chịu tác động của tổ tiên; property `hidden` của widget chỉ là trạng thái trên chính node ấy. Để kiểm chứng ranh giới ghi, đọc property của cả cha và widget thay vì dùng vẻ ngoài làm kết luận.
6. Không có quyền nào trong ba quyền đó. Đây là cú pháp chọn phần tử theo quan hệ; mã muốn truy vấn cây khác vẫn cần đúng root và quyền truy cập của bối cảnh đó. Không dùng nó như cơ chế cô lập mã.

</details>

## Checklist nghiệm thu

- [ ] Mỗi truy vấn ghi rõ loại root, document và instance mà nó phục vụ.
- [ ] Quan hệ con trực tiếp hoặc hậu duệ được diễn đạt đúng ở từng bước của đường truy vấn.
- [ ] Mỗi nhánh dấu phẩy được rà riêng; không ghép selector bằng cách tách chuỗi CSS tùy ý.
- [ ] Vị trí bắt buộc được kiểm tra thiếu và thừa trước khi gắn listener.
- [ ] Dữ liệu của widget lồng không đi vào tổng của bảng chính; cả ca dữ liệu lồng sai cũng được thử.
- [ ] Bấm trên A không ghi nhầm trạng thái B, kể cả khi đảo thứ tự hai root.
- [ ] Thêm hàng rồi thống kê dùng thành viên hiện tại; snapshot cũ chỉ phục vụ đúng mốc đã chọn.
- [ ] Lỗi cú pháp, không khớp, sai cấu trúc và dữ liệu sai được phân biệt bằng bằng chứng riêng.
- [ ] Khi thay root hoặc vị trí bắt buộc, vòng đời instance cũ được kết thúc và không gắn trùng handler.
- [ ] Kiểm tra riêng node bị ghi và ảnh hưởng hiển thị do tổ tiên; không gọi phạm vi selector là ranh giới bảo mật.

## Ghi nhớ

Mẫu suy luận cần giữ sau các phép thử là **chọn root → viết quan hệ → kiểm tra số vị trí → đọc dữ liệu của đúng thành viên → cập nhật**. Có được một kết quả không đủ; phải giải thích được tại sao phần tử ấy thuộc công việc hiện tại và vì sao phần tử giống tên ở nơi khác không thuộc công việc.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Scope-match a selectors string](https://dom.spec.whatwg.org/#scope-match-a-selectors-string) — tra bước phân tích selector, scoping root và lỗi cú pháp.
- [WHATWG DOM Standard: ParentNode](https://dom.spec.whatwg.org/#interface-parentnode) — đối chiếu `querySelector`, kết quả tĩnh của `querySelectorAll` và quan hệ hậu duệ.
- [CSS Selectors Level 4: The Reference Element Pseudo-class](https://drafts.csswg.org/selectors/#the-scope-pseudo) — tra ý nghĩa của `:scope`; đây là tài liệu dự thảo chuẩn đang tiếp tục được cập nhật.
- [WHATWG DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — tra `matches`, `closest` và các thao tác đọc attribute cần cho phép kiểm tra theo root.
- [CSSOM: CSS.escape()](https://drafts.csswg.org/cssom/#the-css.escape()-method) — tra cách thoát giá trị định danh khi tạo một phần selector, không nhầm với phân tích selector nguyên chuỗi.
