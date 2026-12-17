# Tạo giao diện từ template và DocumentFragment

> **Trọng tâm:** Tách bản mẫu tái sử dụng, instance của từng bản ghi và fragment của một lượt công bố để dựng giao diện đúng dữ liệu. Nguyên tắc cốt lõi là xác thực cả lượt trước khi thay vùng đích, rồi kiểm chứng riêng danh tính node, nguồn mẫu còn nguyên và hành vi của instance hiện hành.

## Mục tiêu học tập

- Phân biệt phần tử template với fragment nội dung và chọn đúng gốc truy vấn.
- Tạo instance sâu trong tài liệu nhận mà không di chuyển các con của bản mẫu.
- Dự đoán cha, số con và danh tính node trước và sau khi chèn một fragment.
- Thiết kế lượt dựng kiểm tra toàn bộ model, chuẩn bị cây tách rời và công bố đúng host.
- Kiểm chứng hành vi sau toggle, dựng lại và cleanup mà không coi cùng khóa dữ liệu là cùng node.

Một danh sách bài học thường có nhiều hàng cùng cấu trúc: tiêu đề, thời lượng và một nút đổi trạng thái. Viết lại toàn bộ cấu trúc bằng chuỗi cho mỗi hàng làm phần dữ liệu và phần HTML dễ bị trộn lẫn. Ngược lại, tìm một hàng đang hiển thị rồi sửa nó cho bản ghi tiếp theo có thể vô tình di chuyển chính hàng cũ thay vì tạo hàng mới.

Bài này dùng **template làm bản mẫu cấu trúc**, **dữ liệu JavaScript làm trạng thái có kiểu**, và **DocumentFragment làm nơi chuẩn bị một nhóm node**. Ta theo dõi rõ đối tượng nào là nguồn tái sử dụng, đối tượng nào là một bản sao riêng và đối tượng nào chỉ là vùng chứa tạm. Phạm vi là template HTML thông thường, không có `shadowrootmode`; Declarative Shadow DOM và vòng đời Web Components là những cơ chế riêng.

## 1. Đọc đúng hai đối tượng: phần tử template và nội dung mẫu

Giả sử tài liệu có đoạn sau:

```html
<template id="small-template">
  <li class="lesson">
    <strong data-role="title"></strong>
  </li>
</template>
```

`document.getElementById("small-template")` trả về phần tử `HTMLTemplateElement`. Nội dung dùng làm mẫu được truy cập qua `.content`, một `DocumentFragment`. Không coi `template.children` là danh sách các phần tử trong bản mẫu.

```js
const template = document.getElementById("small-template");
const source = template.content;

console.log(source.nodeType === Node.DOCUMENT_FRAGMENT_NODE); // true
console.log(source.firstElementChild.localName); // "li"
console.log(source.querySelector('[data-role="title"]').localName); // "strong"
```

HTML bên trong template thông thường không được trình bày như một danh sách đang hoạt động. Nó đã có cấu trúc DOM để JavaScript đọc và sao chép, nhưng chưa phải hàng mà người học nhìn thấy và bấm được. Định nghĩa của [HTML Standard về template](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element) giải thích riêng phần tử template và fragment nội dung của nó.

Từ góc nhìn thiết kế, nên viết ra ba vai trò trước khi tạo giao diện:

| Đối tượng | Chủ sở hữu | Có dùng lại cho bản ghi sau không? |
| --- | --- | --- |
| `template.content` | Bản mẫu do mã giao diện quản lý | Có, nếu không lấy mất các con của nó |
| Bản sao cho bài A | Lượt dựng giao diện của bài A | Không dùng nó như bản mới cho bài B |
| Fragment gom nhiều hàng | Một lần dựng danh sách | Có thể nạp thêm con, nhưng nội dung đã chèn không tự xuất hiện lại |

Đọc bản mẫu bằng `template.content.querySelector(...)`. Sau khi công bố một bản sao, đọc hàng ấy bằng tham chiếu đã giữ hoặc qua danh sách đích. Truy vấn trên `document` không phải cách tìm các node còn nằm trong nội dung template.

Không đặt một `id` cố định như `id="lesson-title"` vào mẫu lặp nếu mọi bản sao cùng đi vào một tài liệu. Tên `data-role="title"` cho phép tìm đúng vị trí **bên trong từng hàng** mà không yêu cầu một ID toàn cục. Nếu sản phẩm cần liên kết `label[for]` hoặc tham chiếu ARIA bằng ID, tạo ID riêng cho từng instance và sửa đồng bộ tất cả tham chiếu liên quan.

## 2. Tạo một instance mà không tiêu thụ bản mẫu

Mỗi bản ghi cần một cây con độc lập. Ví dụ chọn `document.importNode(template.content, true)`:

```js
const instance = document.importNode(template.content, true);
const row = instance.firstElementChild;
const title = row.querySelector('[data-role="title"]');

title.textContent = "Cây DOM";
```

`true` yêu cầu lấy cả cây con. Nếu sao chép một fragment mà không lấy con, bạn nhận fragment rỗng, không phải hàng có sẵn các vị trí cần điền. Giá trị trả về của `importNode()` chưa tự được chèn vào giao diện. [Tài liệu importNode](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode) mô tả bản sao trong ngữ cảnh tài liệu nhận; cách viết này cũng diễn đạt rõ tài liệu mà giao diện mới thuộc về.

Có thể gặp `template.content.cloneNode(true)` trong mã chỉ dùng phần tử HTML thông thường. Nó cũng tạo một cây mới thay vì lấy đi các con của nguồn. Trong ví dụ bài học, thống nhất `doc.importNode()` để không giấu việc template contents có tài liệu sở hữu riêng. Khi có custom elements, phải xem thêm registry và lifecycle của loại phần tử đó; việc sao chép không có nghĩa mọi thao tác khởi tạo đã hoàn tất như ứng dụng mong muốn.

Một lỗi khác về mặt đối tượng là chèn trực tiếp nguồn:

```js
const source = template.content;
const host = document.createElement("ul");

host.append(source);
console.log(source.childElementCount); // 0: nguồn đã bị lấy hết các con
```

Đây là phép thử riêng trên một bản mẫu dùng một lần, không phải cách dựng danh sách nhiều bản ghi. Nếu mã tiếp tục sao chép `source`, những bản sau sẽ không còn hàng để điền. Nguyên nhân không phải “template chỉ chạy được một lần”; chương trình đã di chuyển các con của nguồn ra ngoài.

Cũng không giữ một `li` duy nhất rồi append nó nhiều lần:

```js
const row = document.createElement("li");
const host = document.createElement("ul");
row.textContent = "Bản duy nhất";
host.append(row);
host.append(row);
console.log(host.children.length); // 1
```

Hai lần đặt cùng đối tượng không tạo hai đối tượng. Để có hai hàng, hãy gọi hàm tạo instance hai lần rồi so sánh hai tham chiếu: chúng phải khác nhau. Đây là hợp đồng về danh tính, không chỉ về nội dung chữ đang hiện.

## 3. Gom nhóm trước khi công bố, hiểu rõ fragment sau khi chèn

Một lần dựng danh sách có thể chuẩn bị từng hàng trong một fragment mới:

```js
const batch = document.createDocumentFragment();

for (const name of ["DOM", "Sự kiện", "Biểu mẫu"]) {
  const instance = document.importNode(template.content, true);
  instance.querySelector('[data-role="title"]').textContent = name;
  batch.append(instance);
}

const host = document.createElement("ul");
host.append(batch);
console.log(host.children.length); // 3
console.log(batch.childNodes.length); // 0
```

Khi một fragment được chèn, các node con được chuyển vào đích; fragment không trở thành một thẻ bao quanh chúng. [DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) mô tả hành vi này. Tham chiếu tới một hàng đã chuyển vẫn là tham chiếu tới chính hàng ấy. Điều thay đổi là quan hệ cha của nó, không phải JavaScript tạo một bản sao khác lúc append.

Hệ quả thực tế:

- Sau khi chèn `batch`, `batch.querySelector("li")` không còn tìm hàng trong đích.
- Có thể giữ `row` trước khi chèn và đọc `row.parentNode` sau đó.
- Chèn lại cùng fragment rỗng không “phát lại” các hàng đã chuyển.
- Để dựng lại, tạo batch mới từ dữ liệu hoặc nạp thêm node mới vào fragment cũ. Bài này chọn batch mới cho mỗi lượt để tránh nhầm quyền sở hữu.

Dùng fragment vì ranh giới công việc rõ ràng: xác thực dữ liệu, tạo đủ cây con, rồi công bố. Không hứa rằng fragment luôn nhanh hơn mọi vòng append hay luôn làm trình duyệt chỉ layout đúng một lần. Chi phí còn phụ thuộc việc đo layout, lifecycle, số node và môi trường. Đo hiệu năng theo một kịch bản thực nếu đó là mục tiêu; sự rõ ràng về dữ liệu vẫn có ích khi danh sách chỉ có vài hàng.

`replaceChildren(batch)` thích hợp khi ý định là thay toàn bộ vùng mà thành phần sở hữu. [Hợp đồng replaceChildren](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceChildren) không hứa giữ node cũ. Nếu người học đang chỉnh một input trong hàng, thay cả danh sách có thể mất con trỏ, lựa chọn hoặc focus. Ví dụ sau chỉ thay danh sách khi người học chủ động áp dụng bộ dữ liệu; thao tác đổi trạng thái một hàng cập nhật ngay trên hàng hiện có.

### Sơ đồ một lượt dựng có điểm công bố

```mermaid
flowchart TD
    Input["Đọc JSON của lượt áp dụng"] --> Validate["Xác thực toàn bộ mảng và khóa"]
    Validate --> Valid{"Model hợp lệ?"}
    Valid -->|Không| Keep["Báo lỗi; giữ danh mục đã công bố"]
    Valid -->|Có| Copy["Nhập bản sao sâu riêng từ template"]
    Copy --> Parts["Kiểm tra cấu trúc của từng instance"]
    Parts --> Ready{"Đủ vị trí bắt buộc?"}
    Ready -->|Không| Keep
    Ready -->|Có| Fill["Điền text và trạng thái từ record"]
    Fill --> Batch["Chuyển instance vào batch mới"]
    Batch --> Publish["Thay các con của host sở hữu"]
    Publish --> Model["Nhận model và tham chiếu mới"]
    Model --> Check["Đối chiếu host, nguồn mẫu và hành vi"]
```

Các cạnh tới nhánh giữ danh mục cũ ở đây chỉ nói về lỗi dự kiến trước điểm công bố. Sau khi host đã nhận node mới, không suy rằng mọi lỗi tùy ý đều được tự động hoàn tác.

## 4. Template cung cấp cấu trúc, không cung cấp toàn bộ hành vi

Sao chép node không phải sao chép nguyên instance của ứng dụng. Listener đã gắn bằng `addEventListener()` lên node nguồn không tự trở thành listener của bản sao; property tùy ý bạn gắn vào đối tượng cũng không là model được serialize bởi clone. [Tài liệu cloneNode](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode) phân biệt nội dung/attribute được sao chép với những phần trạng thái nội bộ không đi theo nó.

Có hai lựa chọn thường dùng:

| Cách gắn hành vi | Khi nào hợp lý | Điều cần kiểm tra |
| --- | --- | --- |
| Gắn listener lên control của từng instance mới | Mỗi hàng có lifecycle độc lập, số control nhỏ | Cleanup khi bỏ instance; không gắn lại vào hàng cũ mỗi lần cập nhật |
| Gắn một listener lên danh sách ổn định | Nhiều hàng cùng một hợp đồng hành động | Xác minh control, hàng, cha sở hữu và record trước khi đổi model |

Đừng gắn listener lên fragment rồi chờ nó nhận sự kiện từ hàng sau khi chèn. Fragment không còn là tổ tiên của hàng ấy. Nếu dùng delegation, gắn lên danh sách đích còn tồn tại sau thao tác thay con. Nếu dùng listener từng hàng, gắn vào đúng button của instance, không vào node trong `template.content` rồi kỳ vọng clone mang theo callback.

Template cũng không tự chuyển chuỗi JSON thành dữ liệu hợp lệ, không tạo ID duy nhất và không xác định trạng thái nào cần giữ khi dựng lại. Các trách nhiệm ấy thuộc mã ứng dụng. Ở ví dụ này, tên bài được đưa vào `textContent`, không đi qua bước diễn giải HTML. Mẫu do người viết giao diện sở hữu và chỉ chứa cấu trúc cố định; đây không phải một bộ lọc để nhận markup tùy ý từ bên ngoài.

## 5. Sản phẩm mẫu: dựng danh mục bài học từ một mẫu cố định

### Dữ kiện và đầu ra

Tạo **hai tệp** dưới đây trong một thư mục thử nghiệm riêng, phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Không cần Fetch, thư viện hay tài khoản. Bộ dữ liệu mặc định có ba bài, tổng 75 phút; một bài đã hoàn thành. Thông báo đầu tiên phải là **“3 bài, 75 phút, 1 hoàn thành.”**

Người học có thể sửa JSON rồi bấm “Áp dụng dữ liệu”. Một lượt áp dụng hợp lệ thay toàn bộ danh sách. Nhấn nút “Hoàn thành” trên một hàng chỉ cập nhật record và đúng hàng ấy. JSON trong ô nhập là đầu vào của lần áp dụng kế tiếp, không tự đồng bộ sau từng lần toggle. “Khôi phục dữ liệu mẫu” thay ô nhập cùng danh sách bằng dữ kiện ban đầu.

Quy tắc của bản thử nghiệm:

- Tối đa 12 bài, chấp nhận mảng rỗng.
- Mỗi bản ghi có đúng `id`, `title`, `minutes`, `done`.
- `id` có dạng `lesson-1` tới `lesson-9999`, không trùng trong một mảng.
- Tên sau trim có 1–80 đơn vị UTF-16; thời lượng là số nguyên 1–180; `done` là boolean.
- Lỗi JSON, dữ liệu hoặc cấu trúc mẫu không được công bố một danh sách mới viết dở.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh mục từ template</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 48rem; margin: 2rem auto; padding: 0 1rem; }
    textarea { box-sizing: border-box; width: 100%; font-family: monospace; }
    button { padding: .5rem .75rem; }
    .lesson { margin-block: 1rem; padding: 1rem; border: 1px solid #999; }
    .lesson.is-done { border-inline-start: .4rem solid #176b3a; }
    .lesson h2 { margin-top: 0; font-size: 1.15rem; }
    [hidden] { display: none !important; }
  </style>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="lesson-app">
    <h1>Danh mục bài học</h1>
    <label for="source-data">Dữ liệu của lần áp dụng kế tiếp</label>
    <textarea id="source-data" rows="10" spellcheck="false"></textarea>
    <p>
      <button id="apply-data" type="button">Áp dụng dữ liệu</button>
      <button id="reset-data" type="button">Khôi phục dữ liệu mẫu</button>
    </p>
    <p id="status" role="status"></p>
    <output id="summary" aria-label="Tổng quan danh mục"></output>
    <p id="empty" hidden>Danh mục hiện tại chưa có bài.</p>
    <ul id="lesson-list"></ul>
    <h2>Dấu vết của lần dựng gần nhất</h2>
    <pre id="snapshot"></pre>
    <template id="lesson-template">
      <li class="lesson">
        <h2 data-role="title"></h2>
        <p data-role="duration"></p>
        <button data-action="toggle" type="button" aria-pressed="false"></button>
      </li>
    </template>
  </main>
</body>
</html>
```

Template không có ID trong phần lặp. Các ID của ô nhập, vùng báo cáo và bản mẫu là điểm vào tĩnh, xuất hiện đúng một lần trong tài liệu thử nghiệm. Nếu cần nhiều danh mục, mỗi instance phải có điểm vào cùng tham chiếu label riêng; không nhân bản nguyên `main` với các ID cũ.

### Tệp `app.js`

```js
"use strict";

function mountLessonCatalog(root) {
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  if (!view || !(root instanceof view.HTMLElement)) {
    throw new Error("Cần root HTML trong một tài liệu có cửa sổ.");
  }

  function one(parent, selector, Type, label) {
    const found = parent.querySelectorAll(selector);
    if (found.length !== 1 || !(found[0] instanceof Type)) {
      throw new Error(`Cần đúng một ${label}.`);
    }
    return found[0];
  }

  const refs = {
    source: one(root, "#source-data", view.HTMLTextAreaElement, "textarea dữ liệu"),
    apply: one(root, "#apply-data", view.HTMLButtonElement, "nút áp dụng"),
    reset: one(root, "#reset-data", view.HTMLButtonElement, "nút khôi phục"),
    status: one(root, "#status", view.HTMLParagraphElement, "vùng trạng thái"),
    summary: one(root, "#summary", view.HTMLOutputElement, "vùng tổng quan"),
    empty: one(root, "#empty", view.HTMLParagraphElement, "thông báo rỗng"),
    list: one(root, "#lesson-list", view.HTMLUListElement, "danh sách"),
    snapshot: one(root, "#snapshot", view.HTMLPreElement, "dấu vết"),
    template: one(root, "#lesson-template", view.HTMLTemplateElement, "template")
  };

  const seed = [
    { id: "lesson-1", title: "Cây DOM", minutes: 20, done: false },
    { id: "lesson-2", title: "Sự kiện", minutes: 25, done: true },
    { id: "lesson-3", title: "Biểu mẫu", minutes: 30, done: false }
  ];
  let records = new Map();
  let active = true;
  let buildNumber = 0;

  function copyParts() {
    const fragment = doc.importNode(refs.template.content, true);
    const row = fragment.firstElementChild;
    if (fragment.childElementCount !== 1 ||
        !(row instanceof view.HTMLLIElement) ||
        !row.matches(".lesson") || fragment.querySelector("[id]")) {
      throw new Error("Template cần một li.lesson, không có ID trong bản lặp.");
    }
    const title = one(row, ':scope > [data-role="title"]',
      view.HTMLHeadingElement, "heading của hàng");
    const duration = one(row, ':scope > [data-role="duration"]',
      view.HTMLParagraphElement, "thời lượng của hàng");
    const button = one(row, ':scope > [data-action="toggle"]',
      view.HTMLButtonElement, "nút đổi trạng thái của hàng");
    if (button.type !== "button") {
      throw new Error("Nút trong template phải có type button.");
    }
    return { fragment, row, title, duration, button };
  }

  function readItems(text) {
    if (typeof text !== "string" || text.length > 12000) {
      throw new Error("Dữ liệu đầu vào phải có tối đa 12000 đơn vị UTF-16.");
    }
    const raw = JSON.parse(text);
    if (!Array.isArray(raw) || raw.length > 12) {
      throw new Error("Cần mảng có tối đa 12 bài.");
    }
    const ids = new Set();
    return raw.map((value, index) => {
      const fail = (why) => { throw new Error(`Bài ${index + 1}: ${why}`); };
      if (!value || typeof value !== "object" || Array.isArray(value)) {
        fail("cần một object.");
      }
      if (Object.keys(value).sort().join(",") !== "done,id,minutes,title") {
        fail("cần đúng bốn trường id, title, minutes, done.");
      }
      if (typeof value.id !== "string" ||
          !/^lesson-[1-9]\d{0,3}$/.test(value.id) || ids.has(value.id)) {
        fail("ID sai dạng hoặc bị lặp.");
      }
      if (typeof value.title !== "string") fail("title phải là chuỗi.");
      const title = value.title.trim();
      if (title.length < 1 || title.length > 80) fail("tên phải dài 1–80.");
      if (!Number.isInteger(value.minutes) ||
          value.minutes < 1 || value.minutes > 180) {
        fail("minutes phải là số nguyên từ 1 tới 180.");
      }
      if (typeof value.done !== "boolean") fail("done phải là boolean.");
      ids.add(value.id);
      return { id: value.id, title, minutes: value.minutes, done: value.done };
    });
  }

  function paint(record) {
    const { item, parts } = record;
    parts.title.textContent = item.title;
    parts.duration.textContent = `${item.minutes} phút`;
    parts.button.textContent = item.done ? "Hoàn thành: có" : "Hoàn thành: chưa";
    parts.button.setAttribute("aria-pressed", String(item.done));
    parts.row.classList.toggle("is-done", item.done);
  }

  function summarize() {
    let minutes = 0;
    let complete = 0;
    for (const record of records.values()) {
      minutes += record.item.minutes;
      complete += Number(record.item.done);
    }
    refs.summary.textContent = `${records.size} bài, ${minutes} phút, ${complete} hoàn thành.`;
    refs.empty.hidden = records.size !== 0;
  }

  function rebuild(text) {
    const items = readItems(text);
    const batch = doc.createDocumentFragment();
    const next = new Map();
    for (const item of items) {
      const parts = copyParts();
      parts.row.dataset.lessonId = item.id;
      const record = { item, parts };
      paint(record);
      batch.append(parts.fragment);
      next.set(item.id, record);
    }
    const prepared = batch.childElementCount;
    refs.list.replaceChildren(batch);
    records = next;
    buildNumber += 1;
    summarize();
    refs.snapshot.textContent = JSON.stringify({
      buildNumber,
      preparedRows: prepared,
      fragmentChildrenAfterInsert: batch.childNodes.length,
      templateRowsStillAvailable: refs.template.content.childElementCount,
      visibleRows: refs.list.children.length,
      keys: Array.from(records.keys())
    }, null, 2);
    refs.status.textContent = "Đã áp dụng trọn bộ dữ liệu mới.";
  }

  function applyInput() {
    if (!active) return;
    try {
      rebuild(refs.source.value);
    } catch (error) {
      refs.status.textContent = `Chưa áp dụng: ${error.message}`;
      console.error("Áp dụng danh mục thất bại", error);
    }
  }

  function resetInput() {
    if (!active) return;
    refs.source.value = JSON.stringify(seed, null, 2);
    applyInput();
  }

  function toggleItem(event) {
    if (!active || !(event.target instanceof view.Element)) return;
    const button = event.target.closest('button[data-action="toggle"]');
    if (!(button instanceof view.HTMLButtonElement) || button.disabled) return;
    const row = button.closest("li.lesson");
    if (!(row instanceof view.HTMLLIElement) || row.parentElement !== refs.list) return;
    const record = records.get(row.dataset.lessonId);
    if (!record || record.parts.row !== row || record.parts.button !== button) return;
    record.item.done = !record.item.done;
    paint(record);
    summarize();
    refs.status.textContent = `Đã đổi trạng thái của ${record.item.title}.`;
  }

  copyParts(); // Kiểm tra cấu trúc mẫu trước khi đăng ký bất kỳ listener nào.
  rebuild(JSON.stringify(seed));
  refs.source.value = JSON.stringify(seed, null, 2);
  refs.apply.addEventListener("click", applyInput);
  refs.reset.addEventListener("click", resetInput);
  refs.list.addEventListener("click", toggleItem);

  return {
    dispose() {
      if (!active) return;
      active = false;
      refs.apply.removeEventListener("click", applyInput);
      refs.reset.removeEventListener("click", resetInput);
      refs.list.removeEventListener("click", toggleItem);
      records.clear();
    }
  };
}

const root = document.getElementById("lesson-app");
if (!(root instanceof HTMLElement)) {
  console.error("Không có root #lesson-app đúng loại.");
} else {
  try {
    mountLessonCatalog(root);
  } catch (error) {
    console.error("Không thể khởi tạo danh mục", error);
  }
}
```

### Quan sát một lượt dựng và một lượt tương tác

Sau khi tải trang, snapshot có `preparedRows: 3`, `fragmentChildrenAfterInsert: 0`, `templateRowsStillAvailable: 1` và `visibleRows: 3`. Các số là kết quả của chính bản thử nghiệm này, không phải một bảng benchmark. `buildNumber` bắt đầu ở 1 vì mount đã dựng dữ liệu mẫu một lần.

Bấm nút của Cây DOM. Tổng đổi thành 2 hoàn thành, nhưng `buildNumber` trong dấu vết vẫn là 1: đó là snapshot **lượt dựng**, không phải log mọi thao tác. Nút vừa bấm vẫn là đối tượng cũ; thay chữ của button không thay button. Cách này tránh dựng lại toàn bộ danh sách chỉ để đổi một cờ.

Sửa JSON về `[]` rồi áp dụng. Danh sách không còn hàng, tổng là 0 bài, 0 phút, 0 hoàn thành; thông báo rỗng xuất hiện. Fragment không có con là đầu vào hợp lệ cho ý định “thay vùng bằng danh sách rỗng”. Sau đó khôi phục dữ liệu mẫu: ba hàng được tạo lại từ template chưa bị tiêu thụ, không phải ba node cũ tự quay lại.

**Năm quyết định thiết kế đáng lưu ý:**

1. **Model có kiểu được tạo trước DOM.** `readItems()` xử lý cả mảng trước khi `rebuild()` tạo và công bố hàng. ID trùng ở bài thứ ba không để lại hai bài đầu của lượt mới trên màn hình.
2. **Một mẫu, nhiều instance riêng.** `copyParts()` nhập một bản sao mới mỗi lần. Tham chiếu title/button của một hàng được tìm trong hàng ấy, không trong document hay mẫu nguồn.
3. **Fragment cho một lần công bố.** `next` giữ record mới; batch giữ node đang chuẩn bị. Chỉ sau `replaceChildren()` mới thay `records`, không trộn bảng record cũ với các node mới.
4. **Listener ở danh sách ổn định.** Thay con không tháo listener của chính `ul`. Handler vẫn kiểm tra row là con trực tiếp, object row và button khớp record; một khóa data trùng ở node khác không đủ quyền sửa model.
5. **Trạng thái hiển thị có một nguồn ghi.** `paint()` lấy từ record; `summarize()` tính từ model. Màu class, chữ và `aria-pressed` cùng đi theo boolean, không đọc màu để suy xem bài đã hoàn thành.

### Nhánh biên và phạm vi bảo đảm

Trong bản sao thử nghiệm, lặp `id` của hai bản ghi JSON rồi áp dụng. Phải thấy “Chưa áp dụng” và giữ danh sách hợp lệ trước đó. Thử `minutes: "25"`: chuỗi không được tự đổi thành số. Thử tên toàn khoảng trắng, `done: "false"` và mảng 13 bài; mỗi ca phải bắt đầu từ dữ liệu sạch để không trộn nhiều lỗi.

Một nhánh lỗi cấu trúc: đổi `data-role="duration"` trong template thành tên khác rồi tải lại. Khởi tạo dừng với lỗi thời lượng của hàng, không đăng ký một phần các nút. Nếu bạn sửa template sau khi trang đã mount rồi áp dụng JSON hợp lệ, lượt dựng mới phải thất bại trước khi thay danh sách vì `copyParts()` kiểm tra từng bản sao. Mã ngoài không được sửa template hoặc node danh sách trong lúc `rebuild()` đang chạy.

Việc chuẩn bị trước giúp tránh **lỗi xác thực dự kiến** tạo giao diện nửa chừng; nó không phải một transaction tổng quát có rollback cho mọi lỗi DOM, custom element callback hay mã bên ngoài. Demo chỉ dùng phần tử HTML chuẩn cùng cấu trúc do nó sở hữu. Không mở rộng lời bảo đảm “giữ danh sách cũ” cho mọi exception sau điểm công bố nếu chưa có giao thức khôi phục riêng.

Giới hạn 80 và 12000 được tính bằng độ dài chuỗi JavaScript, tức đơn vị UTF-16, không phải số ký tự mà người đọc cảm nhận. Đây là quy tắc của bài thử. Ứng dụng không lưu dữ liệu: tải lại trang nhận bộ mẫu; nhấn reset cũng cố ý bỏ các trạng thái toggle trong phiên. Khi dùng như thành phần mount/unmount, nơi quản lý giữ kết quả `mountLessonCatalog()` và gọi `dispose()` trước khi mount lại cùng root hoặc tháo nó. Bản HTML độc lập chỉ mount một lần.

## 6. Chẩn đoán theo giai đoạn thay vì thay API ngẫu nhiên

Khi có “mẫu nhưng không thấy hàng”, chụp riêng dữ kiện của nguồn, instance, batch và host:

| Quan sát | Câu hỏi tiếp theo | Bằng chứng cần ghi |
| --- | --- | --- |
| Template có mặt nhưng truy vấn vị trí trả null | Có đang truy vấn `.content` hoặc đúng instance không? | Root truy vấn và selector thực tế |
| Bản sao không có con | Có dùng deep copy, nguồn đã bị lấy con hay chưa? | Số con nguồn trước và sau lượt tạo |
| Batch rỗng sau khi chèn | Host đã nhận các hàng chưa? | Số con host, tham chiếu row và parentNode |
| Hàng mới hiện nhưng bấm không phản hồi | Listener gắn ở fragment, mẫu nguồn hay danh sách? | Đối tượng đăng ký, target và record sở hữu |
| Lần thứ hai chỉ còn một hàng | Có dùng lại cùng row cho nhiều bản ghi? | Phép so sánh hai instance bằng `===` |
| Hai hàng cập nhật cùng một tiêu đề | Có giữ title của nguồn hoặc dùng query toàn document? | Tham chiếu title theo từng record |
| Hàng mới mất focus hoặc dữ liệu nhập | Có thay toàn bộ node thay vì cập nhật phần cần đổi? | Danh tính node trước/sau và activeElement |

Đừng lấy việc `batch` không còn con làm lỗi tự động. Trạng thái đó đúng **sau** khi chuyển hàng đi và đáng ngờ **trước** khi chuẩn bị xong. Log có mốc cho biết cùng một số 0 thuộc giai đoạn nào.

Một phép kiểm chứng danh tính độc lập:

```js
const template = document.createElement("template");
template.innerHTML = '<li><span data-role="label"></span></li>';
const a = document.importNode(template.content, true);
const b = document.importNode(template.content, true);
const first = a.firstElementChild;
const second = b.firstElementChild;
first.querySelector('[data-role="label"]').textContent = "A";
second.querySelector('[data-role="label"]').textContent = "B";
const host = document.createElement("ul");
host.append(a, b);

console.log(first === second); // false
console.log(first.parentNode === host); // true
console.log(a.childNodes.length, b.childNodes.length); // 0, 0
console.log(template.content.childElementCount); // 1
console.log(host.textContent); // "AB"
```

Chuỗi HTML ở đây là cấu trúc tĩnh do bài học viết, không có dữ liệu nhập được nội suy vào nó. Nó chỉ tạo fixture nhỏ để phân biệt nguồn và bản sao. Khi xây tính năng có dữ liệu ngoài, giữ luồng dữ liệu dạng text/property và kiểm tra riêng những thuộc tính như URL theo hợp đồng của chúng; template không tự làm việc đó.

## Lỗi thường gặp và cách sửa

Mỗi ca dùng bản sao riêng của bài thử. Ghi rõ đang đọc nguồn mẫu, instance, batch hay host trước khi đổi API.

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Tìm vị trí bằng template.querySelector() rồi gọi tiếp trên null. | Node cần điền nằm trong fragment nội dung, không phải cây con thông thường của phần tử template. | Truy vấn template.content để kiểm tra nguồn; truy vấn row của từng instance để điền dữ liệu. Đối chiếu gốc và số kết quả trước khi gọi tiếp. |
| Append template.content trực tiếp cho bản ghi đầu rồi thấy những bản sau rỗng. | Phép chèn đã chuyển con của nguồn sang đích; nguồn không tự tái sinh nội dung. | Nhập sâu bằng doc.importNode(template.content, true) cho mỗi record; xác nhận nguồn vẫn có một li sau nhiều lượt dựng. |
| Dùng một row cho tất cả record hoặc quên đối số lấy cây con. | Một node chỉ có một cha; bản sao nông của fragment không có các vị trí cần điền. | Tạo instance sâu bên trong vòng lặp và kiểm tra hai row khác nhau bằng phép so sánh đối tượng. Đếm hàng thật dưới host. |
| Sau khi chèn, tìm hàng trong batch rồi kết luận chương trình làm mất node. | Batch đã chuyển các con; nó không còn là cha hay gốc truy vấn của hàng. | Giữ tham chiếu row trước khi chèn hoặc truy vấn host hiện hành; kiểm tra row.parentNode, số hàng host và số con batch theo đúng mốc. |
| Clone một node có listener hoặc gắn delegation ở fragment, rồi nút mới không phản hồi. | Clone không sao chép callback addEventListener; fragment đã trống không còn trên đường truyền sự kiện. | Gắn listener lên control mới hoặc host ổn định. Trong handler, xác nhận button và row khớp record; thử lại sau hai lượt apply. |
| Để ID cố định trong mẫu lặp hoặc lấy title bằng query toàn document. | Các instance có thể trùng ID hoặc cùng trỏ vào title của một hàng, làm cập nhật nhầm. | Dùng data-role cục bộ khi không cần ID. Nếu cần tham chiếu bằng ID, cấp ID riêng cùng mọi cạnh tham chiếu; truy vấn vị trí trong chính row. |
| Công bố từng hàng trong lúc còn xác thực hoặc coi replaceChildren là cơ chế giữ trạng thái cũ. | Dữ liệu lỗi ở cuối có thể để giao diện nửa chừng; thay con tạo một vùng node mới và có thể mất focus hoặc bản sửa chưa lưu. | Xác thực cả model, dựng batch tách rời rồi công bố theo ý định. Chỉ dùng apply toàn vùng khi chấp nhận thay node; dùng cập nhật cục bộ khi cần giữ control hiện hành. |

## Bài thực hành

Mỗi bài bắt đầu từ fixture mới hoặc tải lại dữ liệu mẫu. Dữ kiện dưới đây chỉ thuộc bài thử, không cần tài khoản hoặc dữ liệu thật. Với phép đếm Element, dùng childElementCount để đếm **con trực tiếp**, không dùng tổng hậu duệ hoặc childNodes chứa whitespace thay thế.

1. **Lập bảng bốn mốc.** Dùng small-template của mục 1, có một li chứa một strong. Tạo host ul rỗng. Lập bảng số Element con trực tiếp của nguồn .content, instance và host tại: trước import; sau import sâu; sau host.append(instance); sau append lại chính instance ấy. Dùng dấu “chưa tạo” cho instance ở mốc đầu, đồng thời nêu cha của row sau mốc thứ ba.
2. **Phát hiện nguồn bị tiêu thụ.** Tạo hai template A và B độc lập, mỗi nguồn có một li chứa chữ M. Với A, append chính A.content vào hostA; với B, nhập sâu thành instanceB rồi append instanceB vào hostB. Tạo bản nhập sâu tiếp theo từ mỗi nguồn. Nộp bốn số: con trực tiếp của nguồn A, nguồn B, bản nhập tiếp theo A và bản nhập tiếp theo B; giải thích cách sửa nhánh A để dựng lại được nhiều lần.
3. **Thiết kế các ca model.** Mỗi ca bắt đầu từ danh mục mẫu ba bài 75 phút, một bài hoàn thành. Lần lượt thử ba bộ dữ liệu riêng: hai record trùng id nhưng các trường còn lại hợp lệ; mảng rỗng; một record lesson-7, tên “Ôn DOM”, minutes bằng 180, done bằng false. Ghi danh sách nào được công bố, thông báo tổng nếu thành công và buildNumber thay đổi hay không. Đối chiếu qua snapshot mà không nối kết quả của các ca.
4. **Kiểm chứng danh tính và sự kiện.** Từ trang mẫu sạch, giữ firstRow và firstButton của bài đầu. Bấm toggle, rồi áp dụng lại JSON trong ô nhập mà không sửa. Ghi kết quả so sánh hai tham chiếu với hàng/nút hiện hành sau mỗi hành động, tổng hoàn thành và số build tương ứng. Sau khi apply, bấm nút đầu mới để chứng minh listener trên ul vẫn làm việc.
5. **Chọn nơi gắn hành vi.** Tạo hai fixture riêng: mỗi template chứa một button type button, mỗi host là div. Ở A, gắn listener click tăng countA lên fragment của bản nhập; ở B, gắn listener tăng countB lên button của bản nhập. Chèn rồi bấm nút mỗi bên một lần. Nộp giá trị hai bộ đếm, nêu phần tử cha sau chèn và đề xuất một cách delegation hợp lệ khi muốn thay con của host nhiều lần.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Nguồn/instance/host lần lượt là 1/“chưa tạo”/0, 1/1/0, 1/0/1 và 1/0/1. Row là con của host sau chèn. Strong là hậu duệ trong li nên không tăng childElementCount của fragment hoặc host; append lại fragment rỗng không phát lại hàng.
2. Kết quả là 0, 1, 0, 1. A đã chuyển li ra khỏi nguồn; bản nhập sau chỉ sao chép nguồn rỗng. B chỉ chuyển con của bản sao, nên nguồn còn một li. Cách sửa là giữ template cấu trúc nguyên vẹn và nhập sâu một instance mới cho mỗi lần dùng, không dùng li hiện hành làm nguồn cho mọi record.
3. Ca trùng id báo “Chưa áp dụng”, giữ ba hàng và tổng 75 phút, không tăng buildNumber. Ca rỗng công bố danh mục 0 bài, 0 phút, 0 hoàn thành và tăng số build từ 1 lên 2. Ca lesson-7 công bố một hàng, tổng 1 bài, 180 phút, 0 hoàn thành và cũng tăng từ 1 lên 2 trong lượt thử riêng. Phân biệt dữ liệu hợp lệ rỗng với lỗi xác thực; không lấy số hàng bằng 0 làm bằng chứng lỗi.
4. Sau toggle, firstRow và firstButton vẫn bằng các node hiện hành, tổng hoàn thành tăng từ 1 lên 2, build vẫn là 1. Apply lại JSON gốc tạo row/button mới, cả hai phép so sánh với tham chiếu cũ đều false; tổng về 1 hoàn thành và build bằng 2. Bấm nút đầu mới đưa tổng thành 2 mà build vẫn 2. Ô nhập giữ dữ liệu của lần apply kế tiếp, không nhận tự động các lần toggle; ul không bị thay nên listener của nó còn dùng được.
5. CountA bằng 0 và countB bằng 1. Button đã là con của host; fragment không còn là tổ tiên nên không nhận bubbling từ button, trong khi listener của chính button vẫn gắn vào node được chuyển. Với delegation, đăng ký trên host ổn định và kiểm tra target, control cùng record sở hữu trước khi đổi model. Không gắn lên template nguồn để chờ callback được clone theo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một template có cấu trúc bên trong nhưng document.querySelector() không phải cách tìm một vị trí vẫn nằm trong .content?
2. Import sâu đã thành công có đủ chứng minh record đúng kiểu, ID duy nhất và tên an toàn để dùng ở mọi thuộc tính không?
3. Một biến batch còn là DocumentFragment hợp lệ nhưng childNodes.length bằng 0 sau công bố. Cần những bằng chứng nào để phân biệt chuyển thành công với batch chưa từng được điền?
4. Vì sao thay chữ button bằng textContent không có cùng tác động tới listener với thay cả button bằng một instance tương tự?
5. Trong demo, lỗi JSON giữ danh mục cũ. Có thể suy ra mọi exception của mã bên ngoài sau replaceChildren đều được rollback không?
6. Có thể kết luận fragment luôn chỉ gây một layout và nhanh hơn từng lần append không? Mục tiêu thiết kế nào vẫn kiểm chứng được khi không đo hiệu năng?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Nội dung mẫu thuộc fragment được truy cập qua .content, không phải cây con thông thường của phần tử template trong Document. Chọn .content khi kiểm tra nguồn, hoặc row của instance khi điền record; gốc truy vấn phải khớp vai trò đang xét.
2. Không. API sao chép cấu trúc node, không xác thực model hoặc tạo hợp đồng ID. Demo kiểm tra dữ liệu trước khi dựng, dùng data-role trong instance và ghi tên qua textContent; thuộc tính khác như URL cần hợp đồng xác thực riêng.
3. Ghi số hàng chuẩn bị trước công bố, số hàng host sau công bố, nguồn mẫu còn nguyên và parentNode của row đã giữ. Một số 0 không chứa thông tin thời điểm; batch rỗng sau khi chuyển có thể đúng, còn rỗng trước lượt dựng có thể là lỗi nguồn hoặc copy nông.
4. Ghi textContent lên button thay con chứa chữ nhưng giữ chính đối tượng button, nên listener của button còn gắn vào nó. Dựng button khác thay node cũ tạo đối tượng mới; callback addEventListener không tự đi từ node cũ sang node mới. Nếu có control lồng bên trong vùng được thay chữ thì những control con ấy vẫn có thể bị mất.
5. Không. Bảo đảm được thiết kế cho các lỗi xác thực và chuẩn bị trước điểm công bố. Việc công bố đã đổi cây, còn callback hoặc lỗi sau đó cần giao thức khôi phục riêng. Demo giới hạn ở phần tử HTML chuẩn và vùng do nó sở hữu, không quảng cáo một transaction tổng quát.
6. Không. API không cung cấp bảo đảm như vậy; trình duyệt, đọc layout, lifecycle và khối lượng công việc ảnh hưởng kết quả. Vẫn kiểm chứng được ranh giới chuẩn bị/công bố, toàn bộ model hợp lệ trước khi thay host và node identity sau từng hành động; tối ưu tốc độ cần phép đo có đối chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ template Element, nguồn .content, instance, batch và host ở từng biến.
- [ ] Bản mẫu còn đúng cấu trúc sau ít nhất hai lượt apply hợp lệ, không bị chuyển mất con.
- [ ] Mỗi record nhận row và các vị trí title/button riêng, không dùng query toàn document để điền hàng.
- [ ] Không có ID cố định bị lặp trong phần instance; mọi tham chiếu ID cần thiết được đổi đồng bộ nếu bổ sung.
- [ ] Số hàng host, cha của row và batch rỗng được đọc lại sau công bố thay vì đoán từ tên biến.
- [ ] Mảng rỗng thành kết quả hợp lệ; ID trùng, kiểu sai và vượt giới hạn không công bố danh sách viết dở.
- [ ] Toggle giữ row/button của lượt hiện hành, còn apply có chủ đích thay node; cảnh báo mất focus hoặc bản sửa đã được xét.
- [ ] Listener đặt trên control mới hoặc host ổn định, có kiểm tra control và record sở hữu.
- [ ] Dữ liệu tên bài đi qua textContent, không nội suy vào markup mẫu; thuộc tính khác có hợp đồng riêng.
- [ ] Mount chỉ một lần cho mỗi vòng đời; nơi quản lý gọi dispose trước khi tháo hoặc mount lại, và không nhận lỗi dự kiến làm thành công.

## Ghi nhớ ranh giới của cách dựng bằng mẫu

Template giúp giữ một cấu trúc lặp dễ xem và sửa. DocumentFragment giúp gom công việc dựng cây dưới một gốc tạm. Chúng giải quyết các phần khác nhau: không đối tượng nào thay cho model, kiểm tra dữ liệu, chính sách trạng thái hoặc cleanup.

Một quy trình dễ kiểm chứng là: đọc dữ liệu → xác thực cả lượt → tạo bản nhập riêng từng record → điền text và trạng thái → gom vào batch mới → công bố đúng host → lưu tham chiếu của instance hiện hành. Khi cần bảo toàn node, hãy thiết kế cập nhật có khóa hoặc cập nhật cục bộ; đừng gọi `replaceChildren()` toàn vùng rồi kỳ vọng mọi trạng thái DOM cũ tự sống tiếp.

## Tài liệu tham khảo

- [WHATWG HTML Standard: The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element) — nguồn chuẩn cho template contents và quan hệ với phần tử template.
- [WHATWG DOM Standard: DocumentFragment](https://dom.spec.whatwg.org/#interface-documentfragment) — tra cấu trúc fragment cùng các interface truy vấn/chèn node liên quan.
- [MDN: HTML template element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template) — xem mẫu thông thường, `.content` và lưu ý khi chọn nguồn sao chép.
- [MDN: Document.importNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode) — đối chiếu việc tạo bản sao trong ngữ cảnh tài liệu nhận.
- [MDN: Node.cloneNode()](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode) — đối chiếu deep copy, listener không được sao chép và rủi ro ID lặp.
- [MDN: DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) và [MDN: Element.replaceChildren()](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceChildren) — tra việc chuyển các con, thay vùng đích và giới hạn của lời khẳng định về hiệu năng.
