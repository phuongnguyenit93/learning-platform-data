# NodeList, HTMLCollection và tập hợp sống so với tập hợp tĩnh

> **Trọng tâm:** Chọn tập hợp theo gốc, bộ lọc và thời điểm lấy thành viên, rồi tách danh sách tham chiếu khỏi dữ liệu giá trị đã lưu. Nguyên tắc cốt lõi là đọc đúng hợp đồng của API tạo tập hợp; tên kiểu, khai báo `const` hay một log trong Console không tự chứng minh danh sách đã bất biến.

## Mục tiêu học tập

- Phân loại tập hợp theo loại thành viên, phạm vi trực tiếp hoặc hậu duệ và cơ chế sống hoặc tĩnh.
- Dự đoán riêng số thành viên, quan hệ cha và nội dung node sau thao tác thêm, tháo hoặc đổi lớp.
- Viết vòng xử lý đúng nhóm được chọn tại lúc bắt đầu mà không bỏ sót do chỉ số dịch chuyển.
- Tách snapshot tham chiếu khỏi object chứa chuỗi hoặc số dùng để đối chiếu về sau.
- Thiết kế báo cáo và ca kiểm thử cho tập hợp rỗng, node đã tháo và truy vấn khác độ sâu.

Khi một bảng bài học được thêm, xóa hoặc đổi lớp CSS, biến đã giữ kết quả truy vấn có còn mô tả đúng danh sách đang có trên giao diện không? Câu trả lời không thể suy chỉ từ việc biến được khai báo bằng `const`, cũng không thể suy chỉ từ tên `NodeList`.

Bài học này xem tập hợp DOM theo hai trục độc lập: **nó chứa loại node nào** và **thành viên của nó được cập nhật theo cách nào**. Mục đích là chọn đúng danh sách cho một công việc: đọc trạng thái hiện tại, xử lý một nhóm đã chọn, hay lưu dữ liệu để đối chiếu về sau.

## 1. Phân biệt kiểu tập hợp với hợp đồng cập nhật

Một tập hợp DOM là một đối tượng cung cấp cách đọc nhiều node theo chỉ số. Hai kiểu thường gặp là:

- `NodeList`: biểu diễn danh sách node. Tùy API tạo ra nó, danh sách có thể sống hoặc tĩnh.
- `HTMLCollection`: chứa các phần tử, không chứa Text hay Comment. Những API thông dụng trong bảng dưới trả tập hợp sống.

| Nguồn tạo tập hợp | Kiểu trả về | Phạm vi thành viên | Cách cập nhật thành viên |
| --- | --- | --- | --- |
| `parent.childNodes` | `NodeList` | Tất cả node con trực tiếp | Sống |
| `parent.children` | `HTMLCollection` | Chỉ Element con trực tiếp | Sống |
| `root.getElementsByClassName("lesson")` | `HTMLCollection` | Các phần tử hậu duệ khớp lớp | Sống |
| `root.getElementsByTagName("li")` | `HTMLCollection` | Các phần tử hậu duệ khớp tên thẻ | Sống |
| `root.querySelectorAll(".lesson")` | `NodeList` | Các phần tử hậu duệ khớp selector lúc gọi | Tĩnh |

Ở đây, “sống” nghĩa là các lần đọc tập hợp phản ánh dữ liệu DOM hiện tại theo gốc và điều kiện lọc của nó. “Tĩnh” nghĩa là danh sách thành viên của kết quả đã lấy không tự tuyển thêm hoặc loại bớt node sau đó. Các hợp đồng này được quy định trong [DOM Standard: Collections](https://dom.spec.whatwg.org/#old-style-collections); `querySelectorAll()` được quy định riêng là kết quả tĩnh trong [ParentNode](https://dom.spec.whatwg.org/#dom-parentnode-queryselectorall).

Không dùng phép suy luận “NodeList luôn tĩnh”. Hai biểu thức sau đều trả NodeList nhưng hành vi cập nhật khác nhau:

```js
const childrenNow = list.childNodes;                // Sống
const selectedOnce = list.querySelectorAll("li");  // Tĩnh
```

Cũng không dùng `const` để kết luận tập hợp đã bị đóng băng. `const` ngăn gán lại biến, không biến đối tượng được tham chiếu thành bất biến.

## 2. Tập hợp sống là một góc nhìn có gốc và bộ lọc

Giả sử trong một trang thử nghiệm có:

```html
<ul id="lessons"><li class="lesson">DOM</li><li class="lesson">Sự kiện</li></ul>
```

Chạy một lần trong Console của đúng tài liệu:

```js
const list = document.querySelector("#lessons");
const live = list.getElementsByClassName("lesson");
const once = list.querySelectorAll(".lesson");

console.log(live.length, once.length); // 2, 2

const added = document.createElement("li");
added.className = "lesson";
added.textContent = "Biểu mẫu";
list.append(added);

console.log(live.length, once.length); // 3, 2
```

Biến `live` không cần được gán lại. Cây con dưới `list` đã có thêm một phần tử phù hợp, nên lần đọc sau nhìn thấy ba phần tử. `once` giữ hai thành viên được chọn ở lần gọi cũ.

Bộ lọc quan trọng không kém thao tác thêm hoặc xóa:

```js
added.classList.remove("lesson");

console.log(list.children.length); // 3: phần tử vẫn là con của list
console.log(live.length);          // 2: added không còn khớp lớp
console.log(once.length);          // 2: tập thành viên cũ không thay
```

Một node có thể rời tập hợp sống dù vẫn ở nguyên vị trí trong DOM. Vì vậy, khi debug, hãy tách hai câu hỏi:

1. Node có còn trong cây dưới gốc đang xét không?
2. Node có còn thỏa bộ lọc của tập hợp không?

Hành vi này không phải một luồng sự kiện. Tập hợp sống không tự gọi hàm render, cập nhật thông báo đếm hay lưu lịch sử thay đổi cho ứng dụng. Mã ứng dụng vẫn phải quyết định lúc đọc và lúc cập nhật giao diện. Nếu cần nhận thông báo khi một vùng DOM bị mã khác thay đổi, đó là bài toán quan sát thay đổi, không phải chỉ giữ một HTMLCollection.

Đọc `length` ngay sau một thao tác DOM cũng không cần timer để “đợi tập hợp sống cập nhật”. Trong đoạn mã đồng bộ trên, DOM đã đổi trước khi câu lệnh tiếp theo đọc tập hợp. Điều đó không đồng nghĩa trình duyệt đã vẽ lại màn hình giữa hai câu lệnh.

### Một thay đổi, ba loại bằng chứng

Sơ đồ sau biểu diễn việc lấy bằng chứng từ cùng một gốc. Các nhánh không phải ba bản sao sâu của cây DOM; mỗi nhánh trả lời một câu hỏi khác nhau.

```mermaid
flowchart TD
    Root["DOM dưới gốc danh sách"] --> Live["Tập hợp sống theo gốc và bộ lọc"]
    Root --> Capture["Truy vấn tại mốc chụp"]
    Capture --> Static["NodeList tĩnh giữ nhóm tham chiếu"]
    Static --> Values["Ánh xạ chữ và key thành dữ liệu giá trị"]
    Change["Thêm, tháo hoặc đổi lớp node"] --> Root
    Root --> ReadLive["Lần đọc sống thấy thành viên hiện tại"]
    Static --> ReadNode["Đọc lại trạng thái của node đã giữ"]
    Values --> Compare["Đối chiếu chuỗi tại lúc chụp"]
```

## 3. Tập hợp tĩnh giữ thành viên, không giữ bản sao bất biến của node

Giữ kết quả `querySelectorAll()` không làm đóng băng nội dung phần tử:

```js
const list = document.querySelector("#lessons");
const once = list.querySelectorAll(".lesson");
const first = once.item(0);

if (first) {
  first.textContent = "DOM đã chỉnh sửa";
  console.log(once.item(0).textContent); // DOM đã chỉnh sửa
}
```

Hai lần truy cập vẫn dẫn đến cùng đối tượng node. Khi node bị tháo khỏi tài liệu, nó cũng không tự biến mất khỏi kết quả tĩnh đã lưu:

```js
if (first) {
  first.remove();

  console.log(once.item(0) === first); // true
  console.log(first.parentNode);      // null trong tình huống này
  console.log(first.isConnected);     // false
}
```

Nếu node được chuyển sang một cha khác đang nối với tài liệu, `isConnected` có thể vẫn là `true`. Để biết node còn thuộc một bảng cụ thể, hãy kiểm tra quan hệ với đúng bảng, không thay mọi phép kiểm tra bằng `isConnected`.

Thứ tự của kết quả tĩnh cũng là thứ tự thành viên đã lấy. Nếu sau đó ứng dụng di chuyển các node trong cây, đừng dùng chỉ số cũ như thể nó tự sắp lại theo vị trí mới. Truy vấn lại khi công việc cần thứ tự hiện tại.

Có ba loại “ảnh chụp” cần đặt tên rõ:

```js
const nodesAtCapture = list.querySelectorAll(".lesson");

// Mảng các tham chiếu node: thành viên mảng độc lập với tập hợp DOM.
const referencesAtCapture = Array.from(nodesAtCapture);

// Dữ liệu giá trị: lưu chữ và mã tại lúc chụp cho yêu cầu đối chiếu cụ thể.
const valuesAtCapture = Array.from(nodesAtCapture, (node) => ({
  key: node.dataset.key,
  title: node.textContent
}));
```

`referencesAtCapture[0]` vẫn là node thật. Đổi chữ qua node đó làm thay đổi DOM của node, kể cả khi nó đã bị tháo khỏi tài liệu. Ngược lại, chuỗi `valuesAtCapture[0].title` không tự đổi khi chữ trên node đổi. Mẫu này lưu dữ liệu nguyên thủy cần thiết, không tuyên bố tạo bản sao đầy đủ mọi trạng thái của giao diện.

`Array.from()` tạo một mảng mới từ dữ liệu có thể lặp hoặc dạng array-like; nó không sao chép sâu các node. Xem [ECMAScript: Array.from](https://tc39.es/ecma262/multipage/indexed-collections.html#sec-array.from).

## 4. Chọn đúng loại thành viên trước khi dùng chỉ số

Với HTML có xuống dòng hoặc chú thích, `childNodes[0]` có thể là Text thay vì phần tử mà người học đang nhìn thấy:

```html
<ul id="topics">
  <!-- Các bài của chương -->
  <li>DOM</li>
  <li>Sự kiện</li>
</ul>
```

```js
const topics = document.querySelector("#topics");

console.log(topics.childNodes.item(0).nodeType); // 3: Text xuống dòng
console.log(topics.children.item(0).tagName);   // LI

const descriptions = Array.from(topics.childNodes, (node) => ({
  type: node.nodeType,
  name: node.nodeName
}));
console.table(descriptions);
```

`childNodes` xét con trực tiếp, không tự gom mọi hậu duệ sâu bên trong. `children` cũng xét con trực tiếp nhưng chỉ chọn Element. Ngược lại, `getElementsByClassName()` có thể thấy phần tử ở nhiều tầng bên dưới gốc; nếu một `li` chứa một `span.lesson`, span đó cũng có thể là thành viên.

Khi công việc yêu cầu đúng các dòng con trực tiếp của bảng, hãy biểu đạt phạm vi đó rõ ràng:

```js
const directRows = topics.querySelectorAll(":scope > li");
```

Đây là kết quả tĩnh của selector, không phải tên gọi khác của `topics.children`. Nó chỉ chọn `li`, còn `children` chọn mọi Element con trực tiếp. Có thể hai tập hợp đang bằng nhau ở một thời điểm nhưng khác hợp đồng.

Đọc thành viên cũng cần xử lý trường hợp rỗng:

```js
const firstRow = directRows.item(0); // null nếu không có
const byIndex = directRows[0];      // undefined nếu chỉ số không tồn tại

if (firstRow) {
  console.log(firstRow.textContent);
}
```

Không kiểm tra một lần rồi mặc định chỉ số luôn có nghĩa ở mọi dòng mã sau đó, nhất là khi giữa hai lần đọc có thao tác thay đổi một tập hợp sống.

HTMLCollection còn có `namedItem()`. Đó là tra cứu tên được API hỗ trợ, không phải selector CSS. Ví dụ, với các con có id riêng biệt, `topics.children.namedItem("intro")` tìm phần tử theo tên hỗ trợ trong tập hợp và trả `null` nếu không có. Không dùng tên động dưới dạng `collection.someName` làm hợp đồng chính của ứng dụng, vì nó trộn cách truy cập dữ liệu với thuộc tính của đối tượng. Xem định nghĩa [HTMLCollection](https://dom.spec.whatwg.org/#interface-htmlcollection).

## 5. Duyệt và thay đổi: phải chốt quy tắc về thành viên

NodeList và HTMLCollection không phải Array. Đừng gọi `map()`, `filter()` hoặc `push()` trên chúng như thể chúng là mảng. Nếu công việc cần biến đổi dữ liệu, hãy chuyển rõ ràng:

```js
const titles = Array.from(
  document.querySelectorAll(".lesson"),
  (node) => node.textContent.trim()
);

const nonEmptyTitles = titles.filter((title) => title.length > 0);
```

NodeList có `forEach()`; không giả định HTMLCollection có cùng phương thức đó. `Array.from(collection)` cũng giúp mã biểu đạt rõ rằng vòng xử lý sẽ dùng nhóm tham chiếu được lấy ở bước chuyển đổi.

Một lỗi kinh điển xảy ra khi chỉ số tăng trong lúc tập hợp sống co lại:

```js
const rows = list.getElementsByClassName("lesson");

// Minh họa cách làm sai khi mục tiêu là xóa toàn bộ nhóm ban đầu.
for (let index = 0; index < rows.length; index += 1) {
  rows[index].remove();
}
```

Với ba dòng A, B, C:

| Bước | Thành viên hiện tại | Chỉ số đang xử lý | Kết quả |
| --- | --- | --- | --- |
| Đầu vòng | A, B, C | 0 | Xóa A |
| Sau khi tăng chỉ số | B, C | 1 | Xóa C |
| Kiểm tra tiếp | B | 2 | Dừng, B còn sót |

B không “miễn nhiễm” với `remove()`; nó đã dịch về chỉ số 0 trong khi vòng lặp tăng sang 1.

Nếu ý định là xử lý các node đang khớp **tại lúc bắt đầu**, lấy snapshot tham chiếu trước:

```js
const selectedAtStart = Array.from(
  list.getElementsByClassName("lesson")
);

for (const node of selectedAtStart) {
  node.remove();
}
```

Thay đổi lớp cũng cần cùng sự thận trọng:

```js
const selectedAtStart = Array.from(
  list.getElementsByClassName("lesson")
);

for (const node of selectedAtStart) {
  node.classList.remove("lesson");
}
```

Nếu công việc thực sự là tiêu thụ dần phần tử đầu tiên còn khớp, có thể dùng một vòng khác:

```js
const rows = list.getElementsByClassName("lesson");

while (rows.length > 0) {
  rows.item(0).remove();
}
```

Mẫu `while` này có điều kiện tiến triển cụ thể: mỗi vòng phải làm phần tử đang chọn rời tập hợp. Đổi thành chỉ tô màu hoặc chỉ sửa chữ thì `rows.length` không giảm và vòng lặp không kết thúc. Khi có mã khác can thiệp trong quá trình xử lý, hãy chọn một chiến lược có phạm vi và điều kiện dừng rõ ràng, không coi mọi biến thể của vòng lặp sống là tương đương.

Vòng lặp ngược có thể phù hợp khi chỉ xóa các phần tử theo chỉ số từ cuối về đầu. Nó không phải thuốc chữa chung cho mọi bộ lọc, thao tác di chuyển hay callback có tác dụng phụ. Mẫu snapshot thường dễ diễn đạt ý định “nhóm ban đầu” hơn.

## 6. Sản phẩm mẫu: bảng đối chiếu danh sách hiện tại và lần chụp

Ta xây một thí nghiệm hai file trong một thư mục học tập riêng. Mở bằng máy chủ HTTP tĩnh của môi trường phát triển. Không cần thư viện, API, tài khoản hay dữ liệu bên ngoài.

Đầu vào ban đầu là ba bài: DOM, Sự kiện, Biểu mẫu. Người học có thể thêm dòng, tháo dòng đầu, bỏ lớp lọc, xóa các dòng còn khớp, thay chữ qua snapshot cũ hoặc chụp lại. Đầu ra là bản JSON cho thấy:

- Số phần tử của tập hợp sống theo lớp.
- Số con Element và số con node.
- Thành viên của NodeList tĩnh, kể cả node không còn nối với bảng.
- Dữ liệu chữ đã lưu tại lúc chụp.

### File index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát tập hợp DOM</title>
  <script src="./app.js" defer></script>
  <style>
    body { max-width: 65rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif; }
    .controls { display: flex; flex-wrap: wrap; gap: .5rem; }
    button { padding: .5rem .7rem; }
    li { padding: .3rem; }
    li.lesson { border-left: .3rem solid #167d42; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f0f2f4; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Danh sách hiện tại và lần chụp</h1>
  <div class="controls">
    <button id="add" type="button">Thêm một bài</button>
    <button id="remove-first" type="button">Tháo dòng đầu</button>
    <button id="drop-class" type="button">Bỏ lớp lesson</button>
    <button id="remove-matches" type="button">Xóa dòng còn khớp</button>
    <button id="retitle" type="button">Đổi chữ node đầu snapshot</button>
    <button id="capture" type="button">Chụp lại</button>
    <button id="reset" type="button">Đặt lại</button>
  </div>
  <p id="notice" role="status"></p>
  <ul id="lessons" aria-label="Danh sách bài thử nghiệm"></ul>
  <h2>Kết quả quan sát</h2>
  <pre id="report"></pre>
</body>
</html>
```

### File app.js

```js
(() => {
  "use strict";

  const ids = [
    "lessons", "notice", "report", "add", "remove-first",
    "drop-class", "remove-matches", "retitle", "capture", "reset"
  ];
  const ui = Object.fromEntries(
    ids.map((id) => [id, document.getElementById(id)])
  );

  if (ids.some((id) => !ui[id])) {
    console.error("Thiếu phần tử bắt buộc của thí nghiệm.");
    return;
  }

  const board = ui.lessons;
  const live = board.getElementsByClassName("lesson");
  const childElements = board.children;
  const childNodes = board.childNodes;

  let snapshot = board.querySelectorAll(":scope > .lesson");
  let capturedValues = [];
  let nextKey = 1;
  let editCount = 0;

  function describe(node) {
    return {
      key: node.dataset.key,
      title: node.textContent,
      classMatches: node.classList.contains("lesson"),
      parentIsBoard: node.parentNode === board,
      connected: node.isConnected
    };
  }

  function render(message) {
    const result = {
      current: {
        liveClassCount: live.length,
        directElementCount: childElements.length,
        directNodeCount: childNodes.length,
        matchingRows: Array.from(live, describe)
      },
      snapshot: {
        count: snapshot.length,
        rows: Array.from(snapshot, describe)
      },
      capturedValues
    };
    ui.notice.textContent = message;
    ui.report.textContent = JSON.stringify(result, null, 2);
  }

  function appendLesson(title) {
    const node = document.createElement("li");
    node.className = "lesson";
    node.dataset.key = String(nextKey);
    nextKey += 1;
    node.textContent = title;
    board.append(node, document.createTextNode("\n"));
  }

  function capture(message) {
    snapshot = board.querySelectorAll(":scope > .lesson");
    capturedValues = Array.from(snapshot, (node) => ({
      key: node.dataset.key,
      title: node.textContent
    }));
    render(message);
  }

  function reset() {
    nextKey = 1;
    editCount = 0;
    board.replaceChildren(
      document.createTextNode("\n"),
      document.createComment("Mốc quan sát của thí nghiệm")
    );
    ["DOM", "Sự kiện", "Biểu mẫu"].forEach(appendLesson);
    capture("Đã đặt lại và chụp ba dòng ban đầu.");
  }

  ui.add.addEventListener("click", () => {
    if (childElements.length >= 20) {
      render("Thí nghiệm giới hạn 20 dòng. Hãy tháo dòng hoặc đặt lại.");
      return;
    }
    appendLesson("Bài bổ sung " + nextKey);
    render("Đã thêm dòng. Snapshot cũ chưa được chụp lại.");
  });

  ui["remove-first"].addEventListener("click", () => {
    const first = board.firstElementChild;
    if (!first) {
      render("Không còn dòng Element để tháo.");
      return;
    }
    first.remove();
    render("Đã tháo dòng đầu; tham chiếu trong snapshot vẫn có thể còn.");
  });

  ui["drop-class"].addEventListener("click", () => {
    const selectedAtStart = Array.from(live);
    for (const node of selectedAtStart) {
      node.classList.remove("lesson");
    }
    render("Đã bỏ lớp của " + selectedAtStart.length + " dòng; không xóa node.");
  });

  ui["remove-matches"].addEventListener("click", () => {
    const selectedAtStart = Array.from(live);
    for (const node of selectedAtStart) {
      node.remove();
    }
    render("Đã tháo " + selectedAtStart.length + " dòng thuộc nhóm vừa chọn.");
  });

  ui.retitle.addEventListener("click", () => {
    const first = snapshot.item(0);
    if (!first) {
      render("Snapshot rỗng. Đặt lại hoặc chụp một nhóm khác trước.");
      return;
    }
    editCount += 1;
    first.textContent = "Tiêu đề đã sửa " + editCount;
    render("Đã sửa node được snapshot giữ; dữ liệu giá trị không tự đổi.");
  });

  ui.capture.addEventListener("click", () => {
    capture("Đã lấy danh sách thành viên và dữ liệu giá trị mới.");
  });

  ui.reset.addEventListener("click", reset);
  reset();
})();
```

### Thử từng kịch bản từ một lần đặt lại riêng

Bảng sau chỉ nêu số phần tử khớp lớp và số thành viên snapshot. Đừng gộp các hàng thành một chuỗi thao tác; mỗi hàng bắt đầu lại từ ba dòng ban đầu.

| Thao tác sau Đặt lại | liveClassCount | snapshot.count | Bằng chứng cần nhìn thêm |
| --- | ---: | ---: | --- |
| Chưa làm gì | 3 | 3 | Các node snapshot có cha là board |
| Thêm một bài | 4 | 3 | Dòng mới chỉ có ở matchingRows hiện tại |
| Tháo dòng đầu | 2 | 3 | Node đầu snapshot có parentIsBoard=false và connected=false |
| Bỏ lớp lesson | 0 | 3 | Ba Element vẫn ở bảng, classMatches=false |
| Xóa dòng còn khớp | 0 | 3 | Không còn Element con, nhưng Text và Comment vẫn còn |

Sau thao tác “Tháo dòng đầu”, bấm “Đổi chữ node đầu snapshot”. Chữ trong `snapshot.rows[0]` thay đổi, nhưng node đó không tự được nối lại vào bảng. `capturedValues[0].title` vẫn là “DOM”. Đây là phép đối chiếu ba lớp: thành viên snapshot, trạng thái node và giá trị chữ đã lưu.

Sau thao tác “Bỏ lớp lesson”, bấm “Chụp lại”. Snapshot mới rỗng vì selector vẫn chọn theo lớp, dù ba dòng Element còn trên màn hình. Muốn tiếp tục với nhóm ban đầu, bấm “Đặt lại”, không đổi selector chỉ để che một kết quả đúng.

`directNodeCount` lớn hơn `directElementCount` vì thí nghiệm cố ý chèn Text xuống dòng và Comment. Sau khi xóa mọi dòng khớp, các node trang trí ấy vẫn có thể còn. Xóa “các dòng bài học” và xóa “mọi node con của bảng” là hai yêu cầu khác nhau.

Thiết kế giữ ba tập hợp sống một lần, còn thao tác “Chụp lại” thay biến snapshot bằng kết quả truy vấn mới. Nhờ vậy sự khác nhau không bị che bởi việc truy vấn lại tất cả sau mỗi thao tác. Hàm `render()` chỉ đọc tập hợp và ghi báo cáo; nó không đổi cây đang được đo. JSON được ghi bằng `textContent`, không phân tích dữ liệu hiển thị thành HTML.

### Năm quyết định giữ phép đối chiếu rõ ràng

1. **Giữ tập hợp sống một lần.** `live`, `childElements` và `childNodes` không được truy vấn lại trong mỗi nút bấm. Nhờ vậy số mới là bằng chứng của cùng một góc nhìn sống, không phải kết quả truy vấn mới bị gọi nhầm là tự cập nhật.
2. **Chỉ chụp ở ranh giới có tên.** Nút “Chụp lại” thay cả NodeList lẫn dữ liệu giá trị. Thêm hoặc tháo node không ngầm thay mốc so sánh của người học.
3. **Chốt nhóm trước thao tác làm đổi bộ lọc.** Hai lệnh bỏ lớp và tháo dòng dùng `Array.from(live)` trước vòng lặp. Mỗi node thuộc nhóm bắt đầu được xét một lần, dù lần xử lý trước làm tập hợp sống co lại.
4. **Báo cáo nằm ngoài cây đang đo.** Ghi JSON vào `report` không chèn thêm thành viên vào `board`. `textContent` hiển thị kết quả như văn bản, không làm báo cáo trở thành mã HTML.
5. **Phân biệt mất thành viên với mất đối tượng.** Nút đổi tiêu đề kiểm tra snapshot rỗng, nhưng không bắt buộc node còn nối với bảng: đổi chữ của node đã tháo chính là một phép thử có chủ đích. Báo cáo đọc quan hệ cha và connectivity để người học không nhầm việc sửa đối tượng với việc đưa nó trở lại giao diện.

Giới hạn 20 dòng là quy tắc của thí nghiệm để báo cáo không phình quá dài, không phải giới hạn của DOM. Khi chạm giới hạn, mã báo rõ và không thêm node. Trường hợp bảng hoặc snapshot rỗng cũng có thông báo riêng, không gọi phương thức trên `null`.

## 7. Debug bằng giá trị đã đọc, không chỉ bằng đối tượng mở trong Console

Một log chứa đối tượng tập hợp có thể được DevTools trình bày khác nhau giữa lúc ghi và lúc người dùng mở rộng. Không dùng hình thức hiển thị ấy làm phép chứng minh duy nhất rằng “lúc nãy có bao nhiêu node”.

Để ghi bằng chứng của một thời điểm, đọc những giá trị cần đối chiếu ngay trong câu lệnh:

```js
const evidence = {
  count: live.length,
  keys: Array.from(live, (node) => node.dataset.key),
  text: Array.from(live, (node) => node.textContent)
};

console.log(JSON.stringify(evidence));
```

Cách này lưu số và chuỗi đã đọc, không để tất cả bằng chứng phụ thuộc vào một đối tượng DOM tiếp tục thay đổi. Tuy nhiên, đọc nhiều trường không biến chúng thành một giao dịch tự động chống mọi callback hoặc tác dụng phụ do ứng dụng tạo ra. Trong thí nghiệm đồng bộ đơn giản, không có mã khác sửa bảng trong lúc đọc; với thành phần phức tạp, cần xác định rõ chủ sở hữu việc cập nhật.

Khi kết quả lạ, ghi đủ bốn thông tin:

1. API nào tạo tập hợp và tạo ở thời điểm nào.
2. Gốc truy vấn là phần tử nào, có phải đúng bảng hay đúng tài liệu không.
3. Loại thành viên và điều kiện lọc là gì.
4. Thao tác vừa làm đổi cây, đổi bộ lọc hay chỉ đổi dữ liệu trên node.

Ví dụ, `live.length` giảm mà `children.length` không giảm sau `classList.remove()` là kết quả đúng, không phải mất đồng bộ. `snapshot.length` không giảm sau khi tháo node cũng đúng. Lỗi nằm ở giả định của mã nếu mã dùng hai số đó thay nhau để hiển thị “số dòng hiện tại”.

## 8. Chọn chiến lược theo công việc của ứng dụng

| Công việc | Cách biểu đạt phù hợp | Điều cần giữ rõ |
| --- | --- | --- |
| Đọc số Element con trực tiếp hiện tại | `parent.children.length` | Không tính Text và Comment |
| Duyệt mọi node con để phân tích cấu trúc | `parent.childNodes` | Kiểm tra loại node trước API dành cho Element |
| Chọn một nhóm theo selector tại thời điểm thao tác | `querySelectorAll()` | Kết quả không tự thêm thành viên mới |
| Đổi lớp hoặc xóa đúng nhóm đang khớp | `Array.from(live)` rồi xử lý | Mảng chứa tham chiếu, không chứa bản clone |
| Tính lại danh sách theo DOM hiện tại sau nhiều thay đổi | Truy vấn lại ở ranh giới công việc | Không gọi kết quả cũ là dữ liệu hiện tại |
| Lưu chữ để so sánh trước và sau | Ánh xạ sang object chứa chuỗi/số | Chỉ lưu những trường mà yêu cầu cần |

Không quyết định hiệu năng bằng khẩu hiệu “live luôn nhanh” hoặc “static luôn tốt hơn”. Lựa chọn trước tiên phải đúng về phạm vi và thời điểm. Khi có vấn đề đo được, hãy đo trên kích thước và kiểu cập nhật thực tế, tránh vừa đọc tập hợp vừa sửa layout trong một vòng không cần thiết.

Một kết quả tĩnh hoặc mảng tham chiếu giữ node cũ còn có thể được mã truy cập. Đừng giữ chúng vô hạn chỉ để đếm số dòng hiện tại. Khi panel bị tháo hoặc phiên chọn kết thúc, bỏ tham chiếu không cần nữa theo vòng đời ứng dụng. Không hứa việc giải phóng bộ nhớ diễn ra ngay tại một câu lệnh; điều có thể kiểm soát là ứng dụng không giữ dữ liệu đã hết mục đích.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `querySelectorAll()` một lần rồi lấy `length` cũ để báo tổng dòng sau khi thêm. | Danh sách tĩnh không tuyển thêm thành viên; bộ đếm báo thiếu dù DOM đúng. | Truy vấn lại tại ranh giới đếm hiện tại hoặc chọn tập hợp sống có cùng phạm vi. Thêm một dòng rồi kiểm tra cả key lẫn số lượng. |
| Xem mọi NodeList là tĩnh, nên chờ `childNodes` giữ nguyên số cũ. | Kiểu NodeList không quy định một cách cập nhật duy nhất; mã có thể dùng sai chỉ số sau khi cây đổi. | Ghi tên API tạo tập hợp. Thử thêm Text và đối chiếu riêng `childNodes.length` với số Element. |
| Tăng chỉ số khi xóa thành viên của HTMLCollection sống. | Phần tử sau dịch vào chỉ số vừa xóa, vòng lặp nhảy qua nó và để sót dòng. | Lấy `Array.from(live)` trước khi xóa nhóm ban đầu; kiểm tra toàn bộ key đã xử lý, không chỉ tổng cuối. |
| Gọi `rows.map()` hoặc `htmlCollection.forEach()` vì chúng “giống mảng”. | Không có phương thức ấy trên giao diện đang dùng; thao tác dừng bằng TypeError. | Dùng `Array.from(rows, mapper)` hoặc chuyển sang mảng rồi gọi phương thức mảng. Kiểm tra với cả nhóm rỗng. |
| Xem `Array.from(nodes)` là bản sao bất biến của nội dung. | Mảng vẫn chứa tham chiếu đến node thật; chữ hoặc quan hệ của node thay đổi làm kết quả đọc sau khác trước. | Ánh xạ các trường cần lưu sang chuỗi hoặc số tại thời điểm chụp. Sửa chữ rồi đối chiếu mảng tham chiếu với dữ liệu giá trị. |
| Thay `children` bằng `getElementsByClassName()` trong phép đếm con trực tiếp. | Truy vấn theo lớp có thể chọn cả hậu duệ lồng sâu; số tăng khi thêm span bên trong một dòng. | Dùng `children` cho mọi Element trực tiếp hoặc `:scope > .lesson` cho lớp ở đúng một tầng. Thử fixture có một phần tử cùng lớp ở tầng cháu. |
| Dùng `while (rows.length)` nhưng thân vòng chỉ sửa chữ. | Không thành viên nào rời bộ lọc; điều kiện không tiến đến trạng thái dừng và giao diện bị kẹt. | Nếu ý định là sửa nhóm hiện tại, duyệt snapshot hữu hạn. Nếu tiêu thụ nhóm sống, mỗi vòng phải làm phần tử đã chọn rời nhóm bằng thao tác phù hợp. |

## Bài thực hành

Mỗi bài bắt đầu bằng một lần “Đặt lại” riêng của sản phẩm mẫu, trừ fixture riêng được nêu ở bài 4. Ba dòng ban đầu có key `1`, `2`, `3`, tiêu đề lần lượt là DOM, Sự kiện, Biểu mẫu; snapshot và dữ liệu giá trị được chụp cùng lúc. Ghi kết quả trước khi mở phần gợi ý. Không cộng dồn trạng thái giữa các bài.

1. **Đếm theo đúng thời điểm.** Thêm hai bài, rồi tháo dòng đầu. Nộp `liveClassCount`, `snapshot.count`, key của mọi dòng hiện tại và key trong snapshot vẫn có cha là board. Giải thích vì sao hai số đếm không thay thế được nhau.
2. **Tách bộ lọc khỏi vị trí.** Bỏ lớp `lesson` của nhóm ban đầu, rồi thêm một bài. Nộp số Element con, số phần tử khớp lớp và số thành viên snapshot. Dự đoán dòng nào có vạch màu, sau đó bấm “Chụp lại” và ghi key của snapshot mới.
3. **Theo dõi đối tượng đã tháo.** Giữ một tham chiếu riêng `kept` đến node đầu snapshot. Tháo dòng đầu, bấm đổi chữ node đầu snapshot, rồi chụp lại. Nộp bảng trước/sau chụp gồm key trong snapshot, `kept.textContent`, `kept.parentNode` và tiêu đề trong dữ liệu giá trị. Chỉ ra dữ kiện nào còn truy cập được dù không còn ở bảng.
4. **Thiết kế thao tác một tầng.** Dùng fixture một dòng `<ul id="board"><li class="lesson" data-key="A">A</li><li class="lesson" data-key="B">B<span class="lesson">chi tiết</span></li><li class="lesson" data-key="C">C</li></ul>`. So sánh số thành viên của truy vấn theo lớp và selector `:scope > .lesson`. Viết hàm `removeDirectLessons(board)` tháo đúng các dòng con trực tiếp đang khớp, trả về mảng key đã tháo và không tự đọc hoặc xóa phần khác của trang.
5. **Chứng minh không bỏ sót.** Với ba dòng ban đầu, ghi key ở vòng lặp tiến sai trong mục 5 trước mỗi lần `remove()`. Nộp danh sách đã xử lý và key còn lại. Đặt lại, thay bằng snapshot tham chiếu rồi làm lại. Đầu ra lần hai phải chứa đủ nhóm ban đầu và không còn Element dòng; Text và Comment trang trí không phải đối tượng cần xóa.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Tập hợp sống có 4 thành viên, key hiện tại là `2, 3, 4, 5`; snapshot vẫn có 3 thành viên `1, 2, 3`, trong đó chỉ `2, 3` còn có cha là board. Tập hợp sống trả lời về bộ lọc hiện tại; snapshot trả lời về nhóm đã chọn trước khi thêm và tháo.
2. Có 4 Element con, 1 phần tử khớp lớp và 3 thành viên snapshot cũ. Chỉ dòng mới có key `4` còn lớp `lesson`, nên chỉ nó có vạch màu. Sau chụp lại, snapshot chỉ có key `4`; chụp không phục hồi lớp của ba dòng cũ.
3. Trước chụp lại, snapshot còn `1, 2, 3`; node key `1` có chữ “Tiêu đề đã sửa 1”, cha là `null`, còn dữ liệu giá trị cũ vẫn giữ “DOM”. Sau chụp, snapshot chỉ có `2, 3`, dữ liệu giá trị mới chứa “Sự kiện” và “Biểu mẫu”. `kept` vẫn đọc được chữ đã sửa và cha `null` vì biến ấy giữ node đã tháo, không phụ thuộc snapshot vừa được thay.
4. Truy vấn theo lớp có 4 thành viên gồm span lồng trong B, còn selector trực tiếp có 3 dòng A, B, C. Hàm có thể là:

```js
function removeDirectLessons(board) {
  const selectedAtStart = Array.from(
    board.querySelectorAll(":scope > .lesson")
  );
  const keys = selectedAtStart.map((node) => node.dataset.key);
  for (const node of selectedAtStart) {
    node.remove();
  }
  return keys;
}
```

Kết quả là `["A", "B", "C"]`. Span rời tài liệu cùng cây con B chứ không được xử lý như một dòng độc lập. Selector giới hạn độ sâu; việc chốt nhóm trước vòng lặp giữ ý định “các dòng tại lúc bắt đầu”.
5. Vòng tiến sai xử lý key `1, 3` và để lại `2`. Sau khi tháo `1`, key `2` chuyển về chỉ số 0, còn chỉ số tăng tới 1 đang chỉ key `3`. Bản snapshot đúng xử lý `1, 2, 3` và tháo hết ba Element dòng. Không dùng `replaceChildren()` để thay lời giải này, vì lệnh ấy còn xóa cả các node trang trí ngoài nhóm được giao.

</details>

## Câu hỏi tự kiểm tra

1. Chỉ biết một biến có kiểu NodeList, có thể xác định nó sống hay tĩnh chưa? Cần ghi thêm dữ kiện nào để giải thích hành vi?
2. Vì sao một biến `const` giữ HTMLCollection vẫn có thể cho `length` khác ở câu lệnh sau? Có cần đặt timer chỉ để đợi phép đọc đồng bộ đó không?
3. Node cuối của một NodeList tĩnh được chuyển lên đầu cùng bảng. Chỉ số trong danh sách cũ và chữ đọc từ node đó có bắt buộc cùng giữ nguyên không?
4. Với kết quả NodeList rỗng, `item(0)` và `[0]` trả gì? Nên xử lý trường hợp này trước thao tác DOM như thế nào?
5. Vì sao đổi chữ của phần tử đầu không đủ làm `while (live.length > 0)` kết thúc khi live được lọc theo lớp không đổi?
6. Khi cần chứng minh tên và tổng dòng ở lúc bấm nút, vì sao log JSON chứa số, chuỗi đã đọc hữu ích hơn chỉ log đối tượng tập hợp để mở rộng sau?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. Cần biết API tạo danh sách cùng gốc và bộ lọc: `childNodes` và `querySelectorAll()` là hai hợp đồng khác nhau dù đều trả NodeList.
2. `const` không cho gán lại biến nhưng không đóng băng cây hoặc đối tượng. Sau thao tác DOM đồng bộ, lần đọc tập hợp sống xét dữ liệu đã đổi; không cần timer chỉ để đọc số mới. Việc trình duyệt vẽ lên màn hình là vấn đề khác.
3. Thứ tự thành viên của kết quả tĩnh không tự sắp lại theo cây mới. Nhưng đọc chữ vẫn truy cập node thật, nên chữ có thể thay đổi nếu ứng dụng sửa nó. Không nhầm cố định thành viên với bất biến mọi thuộc tính.
4. `item(0)` trả `null`, còn truy cập chỉ số không tồn tại cho `undefined`. Kiểm tra node trước khi gọi phương thức, và đưa ra hành vi cho nhóm rỗng thay vì mặc định luôn có dòng đầu.
5. Thân vòng không làm node rời cây hoặc không làm mất điều kiện khớp lớp. Tập hợp không co lại nên điều kiện vẫn đúng. Duyệt snapshot để sửa một nhóm hữu hạn, hoặc chứng minh thao tác tiêu thụ sẽ giảm nhóm ở từng vòng.
6. JSON chứa các giá trị đã được đọc trong lượt đó; mở rộng một đối tượng DOM về sau có thể cho cách trình bày không tương ứng với thời điểm định chứng minh. Đây là phép lưu bằng chứng được ứng dụng thiết kế, không phải một giao dịch tự động làm mọi kiểu cập nhật trở nên nguyên tử.

</details>

## Checklist nghiệm thu

- [ ] Ghi tên API tạo mỗi tập hợp, không suy sống hoặc tĩnh chỉ từ tên NodeList.
- [ ] Mọi phép đếm chỉ rõ gốc, bộ lọc, con trực tiếp hay hậu duệ và thời điểm đọc.
- [ ] Có ca thêm phần tử, tháo phần tử và chỉ đổi lớp để phân biệt cây với bộ lọc.
- [ ] Vòng xóa nhóm ban đầu chốt danh sách tham chiếu trước khi làm tập hợp co lại.
- [ ] Dữ liệu cần so sánh lịch sử được ánh xạ sang chuỗi hoặc số, không chỉ giữ mảng node.
- [ ] Ca node đã tháo kiểm tra riêng quan hệ với board và connectivity, không coi chúng là một khái niệm.
- [ ] Selector con trực tiếp được thử bằng fixture có phần tử cùng lớp ở tầng cháu.
- [ ] Nhánh nhóm rỗng không gọi phương thức trên kết quả `null` hoặc `undefined`.
- [ ] Báo cáo không sửa cây đang được đo và dùng `textContent` cho dữ liệu hiển thị.
- [ ] Sau tháo panel hoặc kết thúc lần chọn, ứng dụng không tiếp tục giữ snapshot đã hết mục đích.

## Ghi nhớ

Điểm cần rút ra không phải thuộc lòng một bảng API. Hãy nói được **nhóm nào**, **tại thời điểm nào**, **chứa tham chiếu hay giá trị gì**, rồi chọn cách đọc hoặc cập nhật phù hợp. Mỗi kịch bản thử nên bắt đầu từ một mốc xác định để kết quả không bị lẫn với thay đổi của lượt trước.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Old-style collections](https://dom.spec.whatwg.org/#old-style-collections) — tra hợp đồng tập hợp sống, gốc, bộ lọc và thứ tự cây.
- [WHATWG DOM Standard: NodeList và HTMLCollection](https://dom.spec.whatwg.org/#interface-nodelist) — tra giao diện theo chỉ số; xem tiếp HTMLCollection cho `namedItem()`.
- [MDN: NodeList](https://developer.mozilla.org/en-US/docs/Web/API/NodeList) — đối chiếu NodeList sống/tĩnh và các phương thức duyệt.
- [MDN: Node.childNodes](https://developer.mozilla.org/en-US/docs/Web/API/Node/childNodes) — tra phạm vi node con trực tiếp và ảnh hưởng của khoảng trắng.
- [MDN: Element.querySelectorAll](https://developer.mozilla.org/en-US/docs/Web/API/Element/querySelectorAll) — tra kết quả tĩnh, selector và phạm vi truy vấn.
- [ECMAScript: Array.from](https://tc39.es/ecma262/multipage/indexed-collections.html#sec-array.from) — tra bước tạo mảng từ dữ liệu iterable/array-like và hàm ánh xạ.

