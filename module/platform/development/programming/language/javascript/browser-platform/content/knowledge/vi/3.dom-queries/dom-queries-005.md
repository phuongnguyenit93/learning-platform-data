# Duyệt parentElement, children và các phần tử anh em

> **Trọng tâm:** Chọn đường đi theo cha, con trực tiếp và phần tử cùng cha trước khi sửa thứ tự một danh sách. Nguyên tắc cốt lõi là giữ đúng đối tượng đang chọn, kiểm tra ranh giới sở hữu và đọc lại quan hệ sau mỗi lần cây thay đổi.

## Mục tiêu học tập

- Phân biệt cha Element với cha Node và giải thích kết quả `null` ở ranh giới Document hoặc DocumentFragment.
- Chọn đúng giữa con trực tiếp, hậu duệ và các phần tử cùng cha khi đọc một fixture có Text hoặc Comment.
- Di chuyển một hàng bằng quan hệ anh em mà vẫn giữ định danh đối tượng đang chọn.
- Duyệt nhóm cần tháo theo snapshot hoặc con trỏ có điều kiện, không bỏ sót do collection sống co lại.
- Kiểm chứng đầu dãy, cuối dãy, danh sách rỗng và tham chiếu đã rời cây bằng đầu ra cụ thể.


Một nút “Xuống” trong danh sách bài học không cần tìm lại toàn bộ các `li` trên trang. Nó cần biết bài đang chọn thuộc danh sách nào, phần tử cùng cha ở phía sau là gì và thao tác đổi thứ tự sẽ tác động tới những tham chiếu đã giữ ra sao. Đây là nhóm câu hỏi mà các thuộc tính duyệt quan hệ DOM giải quyết tốt hơn việc đoán một chỉ số hoặc nối thêm selector toàn cục.

Bài học thuộc phần Truy vấn DOM của nền tảng JavaScript trong trình duyệt. Các ví dụ chỉ thay đổi cây thử nghiệm trong trang, không gửi dữ liệu, không lưu cơ sở dữ liệu và không điều khiển cây của tài liệu khác. Trọng tâm là **đường đi trong cây hiện tại**, bao gồm cả việc kiểm tra giới hạn trước khi đi tiếp.

## 1. Chọn chiều đi và loại node trước khi viết vòng lặp

Ba chiều thông dụng có hợp đồng khác nhau:

| Nhu cầu | Giao diện phù hợp | Kết quả cần kiểm tra |
| --- | --- | --- |
| Đi lên đúng một cấp nếu cha là phần tử | `node.parentElement` | Một Element hoặc `null` |
| Lấy các phần tử con trực tiếp theo thứ tự cây | `parent.children` | HTMLCollection sống, có thể rỗng |
| Bắt đầu ở đầu hoặc cuối nhóm phần tử con | `firstElementChild`, `lastElementChild` | Một Element hoặc `null` |
| Đi sang phần tử cùng cha phía trước hoặc sau | `previousElementSibling`, `nextElementSibling` | Một Element hoặc `null` |
| Cần cả Text, Comment và các Node khác | `parentNode`, `childNodes`, `previousSibling`, `nextSibling` | Không được giả định mọi kết quả là Element |

Ví dụ thử nghiệm:

```html
<ul id="outline">
  <li id="row-a"><span>DOM</span></li>
  <!-- Ghi chú giữa hai bài -->
  <li id="row-b"><span>Sự kiện</span><small>Ôn tập</small></li>
  <li id="row-c"><span>Biểu mẫu</span></li>
</ul>
```

Trong Console của đúng tài liệu, chạy:

```js
const outline = document.getElementById("outline");
const rowB = document.getElementById("row-b");

console.log(rowB.parentElement === outline); // true
console.log(outline.children.length); // 3
console.log(rowB.children.length); // 2: span và small trực tiếp
console.log(rowB.previousElementSibling.id); // row-a
console.log(rowB.nextElementSibling.id); // row-c
```

`outline.children` không chứa `span` hay `small` bên trong từng bài: đó là hậu duệ, không phải con trực tiếp của `outline`. Nhóm API có chữ `Element` bỏ qua Text và Comment khi chọn thành viên. Việc xuống dòng hoặc thêm comment không làm xuất hiện một “bài học” mới trong `children`. Nếu cần phân tích nội dung văn bản cùng các node chú thích, phải chủ động chuyển sang giao diện Node, không thêm `.nodeType` vào mọi chỗ để sửa một lựa chọn API chưa đúng.

Đối chiếu hợp đồng [`children` của MDN](https://developer.mozilla.org/en-US/docs/Web/API/Element/children) khi cần xác định loại collection và phạm vi trực tiếp. Đừng suy từ giao diện nhìn thấy: một phần tử `hidden` vẫn có thể là thành viên của cây.

### Sơ đồ quyết định một lượt đổi vị trí

```mermaid
flowchart TD
    Action["Người học chọn hướng di chuyển"] --> Owned{"Hàng còn là con trực tiếp của danh sách?"}
    Owned -->|Không| Rechoose["Báo mất lựa chọn; yêu cầu chọn lại"]
    Owned -->|Có| Read["Đọc phần tử anh em theo hướng"]
    Read --> Valid{"Có hàng hợp lệ cùng cha?"}
    Valid -->|Không| Boundary["Giữ thứ tự tại biên"]
    Valid -->|Có| Move["Di chuyển node đã có; giữ định danh"]
    Move --> Relations["Đọc lại cha, phía trước và phía sau"]
    Relations --> Render["Cập nhật trạng thái nút và snapshot"]
```

Sơ đồ mô tả hợp đồng của danh sách mẫu, không phải bộ duyệt mọi phần tử đang nhìn thấy trên màn hình. Hai nhánh không đổi thứ tự cũng phải có đầu ra rõ ràng để người kiểm thử phân biệt một ca biên hợp lệ với thao tác bị bỏ quên.

## 2. Đi lên bằng parentElement với điểm dừng rõ ràng

`parentElement` trả về **cha trực tiếp nếu cha là Element**. Nó không tìm tổ tiên phù hợp selector. Một span có cha là nút bấm sẽ cho nút bấm, không tự nhảy tới thẻ bài học bên ngoài. Nếu việc cần làm phụ thuộc vào nhiều tầng, phải lặp hoặc dùng một phương thức tìm tổ tiên có hợp đồng phù hợp.

Sự khác biệt với `parentNode` quan trọng ở ranh giới cây:

```js
const htmlRoot = document.documentElement;
console.log(htmlRoot.parentNode === document); // true trong tài liệu HTML này
console.log(htmlRoot.parentElement); // null: Document không phải Element

const detached = document.createElement("section");
console.log(detached.parentElement); // null: chưa có cha

const fragment = document.createDocumentFragment();
const paragraph = document.createElement("p");
fragment.append(paragraph);
console.log(paragraph.parentNode === fragment); // true
console.log(paragraph.parentElement); // null: cha là DocumentFragment
```

Một kết quả `null` do đó **không chứng minh node không có cha**, càng không chứng minh node chưa từng có trong tài liệu. Cần hỏi đúng câu: tìm cha phần tử, tìm cha Node hay kiểm tra còn nối với tài liệu. MDN minh họa riêng điều kiện này trong [`Node.parentElement`](https://developer.mozilla.org/en-US/docs/Web/API/Node/parentElement).

Giả sử mỗi bài là `li.lesson` trực tiếp dưới một danh sách xác định. Ta có thể tìm bài sở hữu điểm bấm bằng vòng lặp giới hạn:

```js
function ownedRowFrom(start, list) {
  for (let current = start; current && current !== list;
       current = current.parentElement) {
    if (current.parentElement === list && current.matches("li.lesson")) {
      return current;
    }
  }
  return null;
}
```

Có ba ý định được thể hiện trong hàm:

- Bắt đầu ở phần tử được bấm, nên bấm một phần nội dung nằm sâu trong bài vẫn tìm được hàng bên ngoài.
- Chỉ trả về hàng có cha **đúng đối tượng** `list`; một `li.lesson` của danh sách lồng bên trong chưa được coi là một hàng chính.
- Dừng khi chạm gốc sở hữu. Không tiếp tục lên `body` và nhận nhầm thành phần bao ngoài có class tương tự.

Khi đã có selector chuẩn và không cần mô tả mỗi bước, `closest()` có thể ngắn hơn. Nhưng nó xét cả chính phần tử bắt đầu và không nhận tham số “dừng ở gốc này”. Cách `start.closest("li.lesson")` vẫn cần kiểm tra cha hoặc phạm vi của kết quả; nó không tự đáp ứng hợp đồng “hàng trực tiếp của danh sách đang quản lý”. Xem [`Element.closest()`](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest) để phân biệt tìm tổ tiên với đọc một quan hệ trực tiếp.

## 3. Đi ngang không có nghĩa đi qua mọi bài trên màn hình

`previousElementSibling` và `nextElementSibling` chỉ xét **các phần tử cùng cha**, không xét bài tiếp theo sau khi làm phẳng mọi danh sách lồng nhau. Nếu hàng đang xét là phần tử cuối của cha, `nextElementSibling` là `null` dù một danh sách khác đang hiển thị ngay bên dưới.

Hai đoạn sau diễn đạt hai tập kết quả khác nhau:

```js
function followingElementNames(start) {
  const names = [];
  for (let item = start.nextElementSibling; item;
       item = item.nextElementSibling) {
    names.push(item.localName);
  }
  return names;
}

function siblingElementNames(start) {
  const names = [];
  for (let item = start.parentElement?.firstElementChild ?? null;
       item; item = item.nextElementSibling) {
    if (item !== start) names.push(item.localName);
  }
  return names;
}
```

Hàm đầu chỉ lấy các phần tử **phía sau** điểm bắt đầu. Hàm sau đi lại từ đầu nhóm và loại chính điểm bắt đầu. Với hàng giữa của danh sách ba bài, chúng không có cùng số phần tử. Nếu cha không phải Element, hàm sau chọn trả danh sách rỗng theo hợp đồng riêng; muốn hỗ trợ cha DocumentFragment thì phải thiết kế hàm nhận một gốc ParentNode tường minh, không âm thầm suy rằng `parentElement` tìm ra mọi loại cha.

Các thuộc tính anh em được đọc lại ở mỗi bước. Khi một hàng bị di chuyển, quan hệ ở lần đọc tiếp theo phản ánh vị trí hiện tại. Giữ `const next = row.nextElementSibling` chỉ giữ một tham chiếu tới phần tử từng đứng sau, không giữ một “quan hệ kế tiếp luôn cập nhật”. Ngược lại, giữ `const items = list.children` có nghĩa giữ một collection sống theo gốc; `items.length` và `items[0]` có thể đổi khi cây đổi.

Hãy kiểm tra `null` trước khi đọc `.id` hoặc gọi phương thức ở hai đầu dãy. Tài liệu [`nextElementSibling`](https://developer.mozilla.org/en-US/docs/Web/API/Element/nextElementSibling) và [`previousElementSibling`](https://developer.mozilla.org/en-US/docs/Web/API/Element/previousElementSibling) nêu kết quả khi đã tới biên. Đây là một kết quả hợp lệ của thuật toán, không phải lỗi mạng hay lý do cần đợi timer.

## 4. Chốt nhóm thành viên khi vừa duyệt vừa sửa cây

Nếu cần xóa một nhóm con được xác định tại lúc bắt đầu, snapshot tham chiếu làm ý định rõ ràng:

```js
function removeCompletedDirectRows(list) {
  const startingRows = Array.from(list.children);
  for (const row of startingRows) {
    if (row.parentElement === list && row.matches("li.is-complete")) {
      row.remove();
    }
  }
}
```

Không dùng vòng `for (let i = 0; i < list.children.length; i++)` rồi xóa `list.children[i]` trong thân mà chưa xét collection co lại. Sau lần xóa đầu, phần tử kế tiếp có thể đã chuyển vào đúng chỉ số vừa xử lý; tăng `i` làm bỏ qua nó. Đổi `const` sang `let` không sửa cơ chế này.

Một cách khác thích hợp khi muốn tháo **toàn bộ phần tử con** là luôn lấy đầu dãy hiện tại:

```js
function removeAllElementChildren(parent) {
  while (parent.firstElementChild) {
    parent.firstElementChild.remove();
  }
}
```

Hàm này không có nghĩa xóa toàn bộ Node con: Text và Comment có thể còn. Đặt tên và điều kiện kiểm thử theo đúng phạm vi. Để xóa mọi nội dung một phần tử, `replaceChildren()` không đối số diễn đạt ý định khác; không nên thay thế hai cách cho nhau khi chú thích hoặc Text node có vai trò.

Nếu dùng con trỏ anh em, cần xác định “phần tử tiếp theo” trước khi tháo phần tử hiện hành:

```js
function removeMarkedDirectRows(list) {
  let current = list.firstElementChild;
  while (current) {
    const next = current.nextElementSibling;
    if (current.matches("li.is-complete")) current.remove();
    current = next;
  }
}
```

Mẫu này phù hợp với thân vòng chỉ tháo phần tử hiện tại như đoạn mã trên. Nó không hứa duyệt chính xác một tập bất biến nếu thân vòng còn di chuyển các phần tử khác, gọi callback tùy ý hoặc chèn hàng mới. Với công việc có các tác dụng phụ ấy, hãy chọn snapshot và hợp đồng xử lý rõ ràng hơn.

## 5. Sản phẩm mẫu: sắp thứ tự một kế hoạch học trong trang

### Đầu vào và kết quả

Tạo hai file dưới đây trong một thư mục học tập riêng, phục vụ qua máy chủ HTTP tĩnh của môi trường phát triển. Mở `index.html`, không chép các thí nghiệm vào trang sản phẩm. Ví dụ không cần thư viện, Fetch hoặc lưu trữ.

Danh sách ban đầu có ba bài với khóa lần lượt là `dom`, `events`, `forms`. Chọn bài bằng cách bấm tên hoặc bằng các nút điều hướng. “Lên một vị trí” và “Xuống một vị trí” thay đổi **thứ tự DOM của cùng đối tượng hàng**, không tạo bản sao. “Tháo bài đang chọn” chỉ áp dụng cho dữ liệu thử nghiệm trong trang; “Khôi phục dữ liệu mẫu” tạo lại ba hàng từ hằng số ban đầu.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thứ tự kế hoạch học</title>
  <script src="./app.js" defer></script>
  <style>
    body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem; font-family: sans-serif; }
    button { margin: .2rem; padding: .5rem; }
    #plan { padding-left: 2rem; }
    .lesson { padding: .6rem; border: 1px solid #777; margin: .5rem 0; }
    .lesson[aria-current="true"] { outline: 3px solid #275dad; }
    .lesson small { display: block; }
    pre { padding: 1rem; background: #f1f3f5; white-space: pre-wrap; }
  </style>
</head>
<body>
  <main>
    <h1>Sắp thứ tự kế hoạch học</h1>
    <p>Bấm vào nội dung một bài để chọn; các nút bên dưới cũng dùng được bằng bàn phím.</p>
    <ol id="plan" aria-label="Các bài trong kế hoạch"></ol>
    <div aria-label="Chọn và sắp thứ tự">
      <button id="choose-first" type="button">Chọn bài đầu</button>
      <button id="choose-previous" type="button">Chọn bài trước</button>
      <button id="choose-next" type="button">Chọn bài sau</button>
      <button id="move-up" type="button">Lên một vị trí</button>
      <button id="move-down" type="button">Xuống một vị trí</button>
      <button id="remove-selected" type="button">Tháo bài đang chọn</button>
      <button id="reset-plan" type="button">Khôi phục dữ liệu mẫu</button>
    </div>
    <p id="status" role="status"></p>
    <pre id="snapshot" aria-label="Ảnh chụp quan hệ DOM"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
(() => {
  "use strict";

  function mountPlan(doc) {
    const ids = [
      "plan", "choose-first", "choose-previous", "choose-next",
      "move-up", "move-down", "remove-selected", "reset-plan",
      "status", "snapshot"
    ];
    const ui = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
    const missing = ids.filter(id => !ui[id]);
    if (missing.length) throw new Error(`Thiếu phần tử: ${missing.join(", ")}`);

    const list = ui.plan;
    const seed = [
      { key: "dom", title: "Cây DOM", note: "Đọc quan hệ cha và con" },
      { key: "events", title: "Sự kiện", note: "Quan sát hành vi khi bấm" },
      { key: "forms", title: "Biểu mẫu", note: "Đọc trạng thái điều khiển" }
    ];
    const subscriptions = [];
    let selected = null;

    function isOwnedRow(row) {
      return Boolean(row && row.parentElement === list && row.matches("li.lesson"));
    }

    function titleOf(row) {
      return row?.firstElementChild?.textContent ?? "";
    }

    function render(message) {
      if (!isOwnedRow(selected)) selected = null;
      const rows = Array.from(list.children);
      for (const row of rows) {
        if (row === selected) row.setAttribute("aria-current", "true");
        else row.removeAttribute("aria-current");
      }
      const previous = selected?.previousElementSibling ?? null;
      const next = selected?.nextElementSibling ?? null;
      ui["choose-first"].disabled = rows.length === 0;
      ui["choose-previous"].disabled = !isOwnedRow(previous);
      ui["choose-next"].disabled = !isOwnedRow(next);
      ui["move-up"].disabled = !isOwnedRow(previous);
      ui["move-down"].disabled = !isOwnedRow(next);
      ui["remove-selected"].disabled = !selected;
      ui.status.textContent = message;
      ui.snapshot.textContent = JSON.stringify({
        order: rows.map(row => row.dataset.key ?? null),
        selected: selected?.dataset.key ?? null,
        previous: previous?.dataset.key ?? null,
        next: next?.dataset.key ?? null,
        first: list.firstElementChild?.dataset.key ?? null,
        last: list.lastElementChild?.dataset.key ?? null,
        directElements: list.children.length
      }, null, 2);
    }

    function reset() {
      const fragment = doc.createDocumentFragment();
      for (const item of seed) {
        const row = doc.createElement("li");
        row.className = "lesson";
        row.dataset.key = item.key;
        const title = doc.createElement("span");
        title.textContent = item.title;
        const note = doc.createElement("small");
        note.textContent = item.note;
        row.append(title, note);
        fragment.append(row);
      }
      list.replaceChildren(fragment);
      selected = list.firstElementChild;
      render("Đã khôi phục 3 bài; đang chọn bài đầu.");
    }

    function select(row) {
      if (!isOwnedRow(row)) {
        render("Không có bài phù hợp ở hướng đã chọn.");
        return;
      }
      selected = row;
      render(`Đang chọn: ${titleOf(row)}.`);
    }

    function selectRelative(direction) {
      if (!isOwnedRow(selected)) {
        render("Chưa có bài đang chọn trong kế hoạch.");
        return;
      }
      select(direction === "previous"
        ? selected.previousElementSibling
        : selected.nextElementSibling);
    }

    function move(direction) {
      if (!isOwnedRow(selected)) {
        render("Bài đã rời kế hoạch; hãy chọn lại.");
        return;
      }
      const neighbour = direction === "up"
        ? selected.previousElementSibling
        : selected.nextElementSibling;
      if (!isOwnedRow(neighbour)) {
        render("Bài đã ở biên; không đổi thứ tự.");
        return;
      }
      if (direction === "up") list.insertBefore(selected, neighbour);
      else list.insertBefore(neighbour, selected);
      render(`Đã đổi vị trí: ${titleOf(selected)}.`);
    }

    function removeSelected() {
      if (!isOwnedRow(selected)) {
        render("Không có bài đang chọn để tháo.");
        return;
      }
      const removedTitle = titleOf(selected);
      const replacement = selected.nextElementSibling ?? selected.previousElementSibling;
      selected.remove();
      selected = isOwnedRow(replacement) ? replacement : null;
      render(`Đã tháo: ${removedTitle}. Còn ${list.children.length} bài.`);
    }

    function onListClick(event) {
      let current = event.target?.nodeType === 1
        ? event.target
        : event.target?.parentElement;
      while (current && current !== list) {
        if (isOwnedRow(current)) {
          select(current);
          return;
        }
        current = current.parentElement;
      }
    }

    function bind(target, type, listener) {
      target.addEventListener(type, listener);
      subscriptions.push(() => target.removeEventListener(type, listener));
    }

    bind(list, "click", onListClick);
    bind(ui["choose-first"], "click", () => select(list.firstElementChild));
    bind(ui["choose-previous"], "click", () => selectRelative("previous"));
    bind(ui["choose-next"], "click", () => selectRelative("next"));
    bind(ui["move-up"], "click", () => move("up"));
    bind(ui["move-down"], "click", () => move("down"));
    bind(ui["remove-selected"], "click", removeSelected);
    bind(ui["reset-plan"], "click", reset);
    reset();

    return {
      dispose() {
        for (const unsubscribe of subscriptions) unsubscribe();
        subscriptions.length = 0;
      }
    };
  }

  try {
    mountPlan(document);
  } catch (error) {
    console.error("Không khởi tạo được kế hoạch học:", error);
  }
})();
```

### Đối chiếu từng thao tác

Khi tải xong, snapshot phải cho `order` là `dom`, `events`, `forms`; `selected` là `dom`; `previous` là `null`; `next` là `events`. Thông báo chọn nằm trong vùng trạng thái, còn khung JSON chỉ là bản đọc tại lần render gần nhất. Nó không tự quan sát mọi sửa đổi từ DevTools.

Bấm “Chọn bài sau”: selection chuyển sang `events`, chưa đổi thứ tự. Bấm “Lên một vị trí”: thứ tự thành `events`, `dom`, `forms`; selection vẫn là **chính row events**. Hàm không lấy lại `children[1]` để cố duy trì selection, vì sau khi di chuyển vị trí đó đã có ý nghĩa khác.

Bấm “Xuống một vị trí” hai lần: lần đầu trở về `dom`, `events`, `forms`; lần hai thành `dom`, `forms`, `events`. Nút xuống sau đó bị khóa vì không còn phần tử anh em phía sau. Các giới hạn trong hàm vẫn được giữ dù nút đã có `.disabled`; trạng thái nút hỗ trợ trải nghiệm, không thay điều kiện dữ liệu.

Bấm “Tháo bài đang chọn” ở cuối dãy: chọn bài trước làm thay thế. Tiếp tục tháo tới khi hết: `selected`, `first`, `last` đều `null`, số phần tử là 0 và các lệnh phụ thuộc selection bị khóa. “Khôi phục dữ liệu mẫu” hoạt động cả khi danh sách rỗng.

### Vì sao sắp xếp như vậy?

1. **Cha là đối tượng ranh giới.** `isOwnedRow()` yêu cầu `parentElement === list`, không chỉ hỏi một ID hoặc class. Hàng của bảng khác không được đưa vào thao tác.
2. **Duyệt ngang để đổi đúng một vị trí.** Đi lên đặt selected trước phần tử trước; đi xuống đặt phần tử sau trước selected. Cách thứ hai tránh phải tính mốc sau hàng kế tiếp. `insertBefore()` di chuyển node đã tồn tại; không cần `remove()` trước. Đối chiếu [`Node.insertBefore()`](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore).
3. **Giữ định danh, tính lại quan hệ.** `selected` giữ một đối tượng, còn previous/next được đọc từ cây tại lúc xử lý. Không cất chỉ số rồi dùng nó như khóa.
4. **Lấy nhóm con cho một lượt render.** `Array.from(list.children)` tạo danh sách tham chiếu cho lượt cập nhật. Nó không sao chép node và không cố làm lịch sử dữ liệu; snapshot JSON mới là dữ liệu giá trị được chụp để đọc.
5. **Nội dung không được diễn giải thành HTML.** Tiêu đề và thông báo đi qua `textContent`; việc reset tạo từng phần tử. Ví dụ không cần `innerHTML` để duy trì thứ tự hay sự kiện.

Một nhánh biên có thể thử trong bản sao: giữ `const saved = document.querySelector("#plan > li")`, bấm khôi phục rồi đọc `saved.parentElement`. Nó là `null` vì reset tạo các hàng mới, dù trên màn hình lại có cùng tiêu đề và khóa. So sánh `saved === document.querySelector("#plan > li")` cho `false`. Cùng dữ liệu không có nghĩa cùng đối tượng DOM.

Một nhánh khác: đổi `id="snapshot"` trong HTML rồi tải lại. Mã phải báo thiếu phần tử và dừng trước khi đăng ký các handler. Không chữa lỗi này bằng cách đợi `load` hoặc đặt thêm thời gian chờ: `defer` không tạo một ID bị viết sai.

Hàm mount được gọi một lần trong trang thử nghiệm. Nếu dùng lại như thành phần trong ứng dụng một trang, nơi quản lý vòng đời phải giữ đối tượng trả về và gọi `dispose()` trước khi bỏ thành phần hoặc mount lại. Khi tháo node khỏi cây, listener và tham chiếu JavaScript không vì vậy tự biến thành “chưa từng có”.

## 6. Đừng nhầm thứ tự cây với thứ tự trình bày hoặc cây khác

Đường đi `parentElement → children → sibling` phản ánh quan hệ DOM ở cây đang xét. Nó không phải bộ duyệt “thứ tự người dùng nhìn thấy”. Nếu đổi layout thành flex rồi áp `order`, phần tử đặt trên cùng bằng CSS có thể không phải `firstElementChild`. Vì vậy nút “bài tiếp theo” của một sản phẩm thật phải chốt thứ tự nghiệp vụ; không trộn chỉ số DOM với một thứ tự trình bày khác mà không giải thích.

Tương tự, `display: none` và `hidden` không tự tháo một hàng khỏi cha. Nếu hợp đồng cần “bài tiếp theo đang hiển thị”, phải thêm quy tắc lọc được thiết kế cho giao diện đó. Không coi mọi phần tử có kích thước 0 là không hợp lệ, và không đặt tên một hàm là `nextVisibleRow` nếu nó chỉ trả `nextElementSibling`.

Với Web Components, gán một phần tử vào slot không tự đổi `parentElement` của phần tử ấy thành `<slot>`. Shadow root cũng không phải cha Element của phần tử con trực tiếp trong shadow tree. Không nối thêm `.parentElement` với mong muốn tự vượt qua ranh giới này; khi yêu cầu liên quan cây được gán slot hoặc đường đi sự kiện, cần chọn API tương ứng và mô tả riêng. Các quan hệ node và shadow tree được định nghĩa trong [DOM Standard](https://dom.spec.whatwg.org/).

Iframe là một trường hợp khác: phần tử `iframe` có thể nằm trong cây trang cha, nhưng `document` bên trong không trở thành con DOM của chính phần tử đó theo cách `children` duyệt được. Bài học này không xây một bộ duyệt nhiều tài liệu. Giữ mô hình nhỏ giúp chẩn đoán đúng khi một vòng lặp kết thúc ở `null` thay vì cố sửa bằng một truy vấn toàn cục.

## 7. Chẩn đoán bằng giá trị nguyên thủy và một lượt tái hiện

Khi “đi sang bài sau” sai, trước hết ghi lại năm dữ kiện: phần tử bắt đầu, cha hiện tại, tên API đọc quan hệ, thời điểm đọc và lần sửa cây gần nhất. Một báo cáo nhỏ như sau dễ đối chiếu hơn việc mở một đối tượng trong Console sau nhiều lượt bấm:

```js
function readRelations(row) {
  return {
    id: row.id || null,
    key: row.dataset.key ?? null,
    parent: row.parentElement?.id ?? null,
    previous: row.previousElementSibling?.dataset.key ?? null,
    next: row.nextElementSibling?.dataset.key ?? null,
    connected: row.isConnected
  };
}
```

Báo cáo này có phạm vi rõ: nó đọc row đang được truyền vào. Nó không tự chọn lại row mới sau khi reset. Nếu giữ một row cũ, kết quả `connected: false` không mâu thuẫn với việc một row có cùng khóa vẫn xuất hiện trong giao diện.

Với sản phẩm mẫu, lần lượt kiểm tra:

- Nếu click vào `small` không chọn được hàng, xem điểm bắt đầu và các cấp `parentElement`; không cần đổi toàn bộ thành `document.querySelectorAll("li")`.
- Nếu thứ tự snapshot đúng nhưng bố cục nhìn khác, kiểm tra CSS; đừng viết lại thuật toán sắp xếp chỉ vì `order` của flex bị thay.
- Nếu xóa hàng làm bỏ sót một số hàng, ghi chỉ số trước và sau từng lượt; xác định có đang duyệt collection sống bằng chỉ số tăng dần hay không.
- Nếu thao tác dùng một hàng ngoài danh sách, so sánh trực tiếp đối tượng cha; tìm theo tiêu đề hoặc ID không thay cho quyền sở hữu.
- Nếu cần chọn lại sau tháo, phải lấy ứng viên trước khi `remove()` làm mất quan hệ của hàng cũ. Không đợi sau khi tháo mới hỏi `oldRow.nextElementSibling` rồi cho rằng trình duyệt đánh mất dữ liệu.

## Lỗi thường gặp và cách sửa

Mỗi hàng dưới đây gắn một biểu hiện với điều kiện cần kiểm tra. Dùng bản sao sạch của fixture để không lấy quan hệ còn lại từ lượt thử trước làm nguyên nhân cho lượt sau.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng `children.length` để đếm cả `span` lồng trong hàng. | Collection chỉ có Element con trực tiếp; tổng bị hiểu thành số hậu duệ. | Vẽ cạnh cha–con trước, ghi rõ gốc được đếm; đối chiếu `box.children` và `row.children` riêng. |
| Đọc `row.nextElementSibling.id` không kiểm tra ở cuối dãy. | Không còn phần tử anh em phía sau nên giá trị là `null`; đọc tiếp gây ngoại lệ. | Lưu ứng viên, kiểm tra có tồn tại rồi mới dùng; thử hàng cuối và yêu cầu thứ tự giữ nguyên. |
| Xóa `children[i]` rồi tăng `i` trong cùng vòng. | Collection sống co lại; hàng kế chuyển vào chỉ số vừa xử lý và có thể bị bỏ qua. | Duyệt `Array.from(list.children)`, hoặc lưu next trước khi tháo theo đúng hợp đồng; xác nhận không còn hàng mục tiêu. |
| Gọi `remove()` trước, sau đó mới tìm hàng thay thế từ node cũ. | Quan hệ cùng cha đã mất nên không tìm lại được hàng từng đứng cạnh. | Chọn ứng viên trước khi tháo, sau đó kiểm tra nó vẫn thuộc đúng danh sách. |
| Cất chỉ số đang chọn rồi dùng lại sau khi sắp thứ tự. | Chỉ số mô tả vị trí, không phải danh tính; một hàng khác có thể chiếm vị trí ấy. | Giữ tham chiếu hàng hoặc khóa dữ liệu có hợp đồng, rồi đọc lại quan hệ ở lúc xử lý; so sánh trực tiếp đối tượng trước/sau move. |
| Thấy `parentElement === null` và kết luận node hoàn toàn không có cha. | Cha có thể là Document hoặc DocumentFragment; hai lớp quan hệ bị trộn. | Ghi thêm `parentNode` và loại node của cha, không tự tạo một Element bọc để che kết quả hợp lệ. |
| Nhìn thứ tự CSS hoặc tiêu đề giống nhau rồi kết luận cây và tham chiếu không đổi. | CSS có thể đổi bố trí; reset có thể tạo node mới với cùng dữ liệu. | Kiểm tra thứ tự `children`, phép so sánh `===` và cha hiện tại; không sửa thuật toán DOM chỉ từ vị trí nhìn thấy. |

## Bài thực hành

Mỗi bài dùng một fixture hoặc bản sao độc lập. Với HTML viết trên một dòng, giữ nguyên chuỗi trước khi dự đoán; không cần tài khoản, API hay dữ liệu thật.

1. **Đọc quan hệ trực tiếp.** Cho `<div id="box"><p id="a">A</p><!--x--><p id="b"><em>B</em></p><p id="c">C</p></div>`. Lập bảng ID của `b.parentElement`, `b.previousElementSibling`, `b.nextElementSibling`, cùng `box.children.length` và `b.children.length`. Giải thích vì sao `em` không tăng tổng con trực tiếp của box.
2. **Kiểm chứng định danh qua hai loại thay đổi.** Trong sản phẩm mẫu vừa khôi phục, chọn `events` và giữ `const saved = document.querySelector('#plan > li[data-key="events"]')`. Di chuyển lên một vị trí, rồi ghi thứ tự, key phía trước/phía sau và phép so sánh với saved. Sau đó bấm khôi phục; nộp `saved.parentElement` và phép so sánh saved với hàng events mới. Không dùng chỉ số làm khóa.
3. **Tháo nhóm mà không bỏ sót.** Cho `<ul id="tasks"><li class="is-complete">A</li><li>B</li><li class="is-complete">C</li><li class="is-complete">D</li></ul>`. Viết hàm chỉ tháo các `li.is-complete` là con trực tiếp tại lúc bắt đầu. Thân lượt xử lý không được chèn hay chuyển hàng khác. Đầu ra cần giữ đúng một hàng B; giải thích điều gì xảy ra nếu tăng chỉ số trên collection sống trong lúc tháo C.
4. **Ghép hai ranh giới vào cùng một thiết kế nhỏ.** Tạo một `p` trong DocumentFragment và một `section` đã nối vào tài liệu. Lập bảng `parentNode`, `parentElement` và `isConnected` của p trước/sau khi nối fragment vào section. Sau đó viết `nextDirectRow(row, list)` chỉ trả phần tử anh em kế tiếp nếu cả row và ứng viên là `li.lesson` trực tiếp dưới đúng list; nếu không, trả `null`. Nộp kết quả cho hàng giữa, hàng cuối và hàng thuộc danh sách khác trong fixture ba hàng của sản phẩm mẫu.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Các ID lần lượt là `box`, `a`, `c`; hai tổng là `3` và `1`. Comment không được chọn vào children; em là con của b chứ không phải của box. Số con trực tiếp được quyết định bằng cạnh nối đến gốc đang xét, không bằng tổng thẻ trong toàn đoạn.
2. Sau khi đi lên, thứ tự là `events, dom, forms`; saved vẫn là hàng được chọn, phía trước là `null`, phía sau có key `dom`. Phép so sánh saved với truy vấn lại events là `true`: insertBefore di chuyển đối tượng. Sau reset, `saved.parentElement` là `null` và phép so sánh với hàng events mới là `false`, vì reset dựng lại các hàng, không nối lại đối tượng saved.
3. Một cách viết là:

   ```js
   function removeStartingCompleted(list) {
     const start = Array.from(list.children);
     for (const row of start) {
       if (row.parentElement === list && row.matches("li.is-complete")) {
         row.remove();
       }
     }
   }
   ```

   Snapshot cố định nhóm tham chiếu cần xét; điều kiện cha tránh xử lý một hàng đã chuyển ra ngoài trước lượt của nó. Kết quả là B. Trong một vòng chỉ số tăng, xóa C làm D chuyển vào chỉ số vừa xét; tăng tiếp có thể để D lại. Đổi kiểu khai báo biến không làm collection hết sống.
4. Trước khi chèn, p có parentNode là fragment, parentElement là `null`, isConnected là `false`. Sau khi chèn, cha Node và cha Element cùng là section; isConnected là `true` theo giả định section đã nối vào tài liệu. Fragment không trở thành phần tử bọc. Hàm có thể viết:

   ```js
   function nextDirectRow(row, list) {
     const owns = candidate => Boolean(candidate &&
       candidate.parentElement === list && candidate.matches("li.lesson"));
     if (!owns(row)) return null;
     const candidate = row.nextElementSibling;
     return owns(candidate) ? candidate : null;
   }
   ```

   Với thứ tự dom, events, forms, đầu vào events trả forms; đầu vào forms trả null; row từ list khác cũng trả null. Kiểm tra row trước và candidate sau ngăn biến một quan hệ cùng cha thành quyền thao tác lên danh sách bất kỳ.

</details>

## Câu hỏi tự kiểm tra

Trả lời bằng mô hình cây và thời điểm đọc, không chỉ bằng tên phương thức.

1. Vì sao một comment giữa hai hàng không trở thành kết quả của nextElementSibling, nhưng vẫn có thể ảnh hưởng kết quả của nextSibling?
2. Giữ `const rows = list.children` rồi thêm một hàng trực tiếp. Vì sao rows có thể có length mới dù biến là const? Giữ `const next = row.nextElementSibling` có cùng kiểu cập nhật đó không?
3. Sau khi tháo một row khỏi list, cùng đối tượng vẫn được một biến tham chiếu tới. Có nên kết luận parentElement sẽ tiếp tục cho list cũ không? Vì sao?
4. Vì sao một row đang hidden vẫn có thể là firstElementChild, và khi nào sản phẩm cần một quy tắc khác cho lệnh “bài tiếp theo”?
5. Một kết quả closest khớp class mong muốn. Còn thiếu điều kiện nào để dùng nó như hàng trực tiếp của list đang quản lý?
6. Một span là con trực tiếp của shadow root. Nếu parentElement là null, có nên tự nối thêm phép đọc parentElement để đi đến host không? Mô hình nào cần được xác định trước?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Nhóm Element sibling chỉ chọn phần tử; nhóm sibling của Node không có bộ lọc ấy. Comment và khoảng trắng trong Text vẫn là node thật, nên cần chọn giao diện theo loại dữ liệu cần duyệt.
2. Const giữ liên kết biến tới cùng collection, không đóng băng tập thành viên. Collection sống đọc lại quan hệ theo gốc; biến next chỉ giữ đối tượng từng ở phía sau tại lúc gán và không tự trỏ sang phần tử mới khi quan hệ đổi.
3. Không. Sau tháo, parentElement của row là null cho đến khi node được nối vào một cha Element khác. Tham chiếu JavaScript giữ được đối tượng, không giữ một cạnh cha–con cũ trong cây.
4. Hidden không tự tháo node. Nếu nghiệp vụ cần bỏ qua bài không được hiển thị hoặc không được chọn, phải định nghĩa điều kiện lọc và điểm dừng riêng; nextElementSibling một mình không khẳng định tính nhìn thấy.
5. Cần xác nhận cha trực tiếp của kết quả là đúng đối tượng list và kiểm tra loại hàng phù hợp. Closest xét cả điểm bắt đầu và tìm tổ tiên, không tự áp hợp đồng quyền sở hữu của widget.
6. Không. Cha là shadow root nhưng không phải Element; phép đọc tiếp trên null không có đường đến host. Cần chọn rõ đang duyệt node tree, shadow-including tree hay quan hệ slot và dùng API phù hợp, không trộn các cây dưới cùng một tên “cha”.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phép duyệt có điểm bắt đầu, chiều đi, loại node và điểm dừng rõ ràng.
- [ ] Nhãn “con trực tiếp” không bị dùng thay cho tổng hậu duệ.
- [ ] Fixture có Text hoặc Comment vẫn chọn đúng hàng Element ở hai phía.
- [ ] Đầu dãy, cuối dãy và danh sách rỗng đều trả kết quả hợp lệ, không đọc tiếp trên null.
- [ ] Điều kiện sở hữu so sánh đúng đối tượng cha, không chỉ class hay nội dung trùng nhau.
- [ ] Mỗi lần move giữ cùng đối tượng hàng và đọc lại previous/next sau thay đổi.
- [ ] Mỗi lần reset làm rõ node cũ bị tháo và không giả định cùng dữ liệu là cùng đối tượng.
- [ ] Vòng tháo nhóm dùng snapshot hoặc con trỏ đúng giả định, có ca nhiều hàng mục tiêu liền nhau.
- [ ] Thử missing DOM dừng trước khi gắn handler; không dùng timer để che id sai.
- [ ] Kiểm tra thứ tự DOM riêng với CSS và không tự vượt ranh giới shadow tree hoặc iframe.

## Ghi nhớ

Duyệt cây là đọc quan hệ hiện tại của đối tượng đang có, không phải dò danh sách theo vị trí nhìn thấy. Hãy giữ định danh khi di chuyển, tính lại cạnh nối khi cần và mô tả riêng việc thay node khi khôi phục dữ liệu.

## Tài liệu tham khảo

- [DOM Standard: Node trees và các mixin ParentNode, NonDocumentTypeChildNode](https://dom.spec.whatwg.org/) — nguồn chuẩn để đối chiếu quan hệ trực tiếp, loại node và ranh giới cây.
- [MDN: Node.parentElement](https://developer.mozilla.org/en-US/docs/Web/API/Node/parentElement) — phân biệt cha Element với cha Node và các trường hợp trả `null`.
- [MDN: Element.children](https://developer.mozilla.org/en-US/docs/Web/API/Element/children) — phạm vi phần tử con trực tiếp và HTMLCollection sống.
- [MDN: Element.firstElementChild](https://developer.mozilla.org/en-US/docs/Web/API/Element/firstElementChild) — lấy điểm bắt đầu mà không nhầm Text hoặc Comment với phần tử.
- [MDN: Element.previousElementSibling](https://developer.mozilla.org/en-US/docs/Web/API/Element/previousElementSibling) và [Element.nextElementSibling](https://developer.mozilla.org/en-US/docs/Web/API/Element/nextElementSibling) — đọc quan hệ cùng cha và xử lý biên hai đầu dãy.
- [MDN: Node.insertBefore()](https://developer.mozilla.org/en-US/docs/Web/API/Node/insertBefore) — chèn hoặc di chuyển node so với một mốc con hợp lệ.
- [MDN: Element.closest()](https://developer.mozilla.org/en-US/docs/Web/API/Element/closest) — đối chiếu tìm tổ tiên theo selector với việc đi lên từng cấp có giới hạn.
