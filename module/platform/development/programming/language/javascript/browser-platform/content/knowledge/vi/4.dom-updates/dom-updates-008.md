# Sao chép node với cloneNode và xử lý định danh trùng lặp

> **Trọng tâm:** Tạo một cây mới có cùng cấu trúc nhưng cấp lại danh tính và các cạnh tham chiếu trước khi chèn vào tài liệu. Nguyên tắc cốt lõi là kiểm chứng riêng node, dữ liệu và hành vi; deep clone không thay cho quyết định về trạng thái khởi đầu hay vòng đời của instance.

## Mục tiêu học tập

- Dự đoán khác biệt giữa shallow clone, deep clone và di chuyển cùng một node.
- Kiểm chứng riêng định danh đối tượng, tài liệu sở hữu, quan hệ cha và connectivity của bản sao.
- Thiết kế ánh xạ ID nội bộ, rồi cập nhật label và các tham chiếu ARIA theo đúng schema.
- Khởi tạo current/default, khóa dữ liệu và nhóm control theo ý nghĩa nghiệp vụ của bản mới.
- Chọn một nơi sở hữu hành vi và kiểm thử lỗi trước điểm công bố cùng việc cleanup sau khi tháo.

Một thẻ bài học đã có đủ heading, label, input và vùng hướng dẫn. Muốn tạo thêm thẻ có cùng hình dạng, ta có thể sao chép cây ấy. Tuy nhiên, một bản sao nhìn giống nguồn chưa chắc là một instance độc lập: nó có thể giữ nguyên ID, label vẫn trỏ nhầm control, còn hành vi được đăng ký bằng JavaScript lại không đi theo.

Trong chương **Cập nhật DOM** của JavaScript Browser Platform, bài này tập trung vào ba việc: chọn phần cấu trúc cần sao chép, cấp lại định danh cùng các quan hệ tham chiếu, và khởi tạo dữ liệu/hành vi theo hợp đồng của bản mới. Ví dụ chỉ làm việc trong một tài liệu HTML thông thường, không dùng framework, Shadow DOM, custom element hay dữ liệu gửi lên máy chủ.

## 1. Sao chép là tạo đối tượng mới, không phải di chuyển

```js
const source = document.createElement("article");
source.id = "lesson-source";
source.append(document.createTextNode("Ôn DOM"));

const shallow = source.cloneNode();
const deep = source.cloneNode(true);

console.log(shallow !== source);                  // true
console.log(shallow.id);                          // "lesson-source"
console.log(shallow.childNodes.length);           // 0
console.log(deep.textContent);                    // "Ôn DOM"
console.log(deep.firstChild !== source.firstChild); // true
console.log(deep.parentNode);                     // null
console.log(deep.ownerDocument === source.ownerDocument); // true
```

`cloneNode()` mặc định không sao chép các node con. Với một Element, bản thân phần tử cùng các attribute vẫn được sao chép; việc có giữ subtree hay không là một lựa chọn riêng. `cloneNode(true)` đưa cả cây con vào bản sao, bao gồm các Text và Comment thuộc cây ấy. Vì chữ trong một phần tử thường nằm ở Text con, shallow clone của một `p` có thể giữ class và ID nhưng không còn chữ.

Tách bốn phép kiểm tra:

| Câu hỏi | Bằng chứng phù hợp |
| --- | --- |
| Có phải cùng đối tượng không? | So sánh `copy === source` hoặc `isSameNode()` khi cần API tương đương. |
| Dữ liệu DOM có tương đương không? | Kiểm tra cấu trúc, attribute và dữ liệu; `isEqualNode()` không kiểm tra mọi trạng thái ứng dụng. |
| Bản sao có cha chưa? | Đọc `parentNode`. |
| Bản sao đã nối với tài liệu đang hoạt động chưa? | Đọc `isConnected`, không suy từ `ownerDocument`. |

Ví dụ tự tạo bên trên chưa nối nguồn vào tài liệu, nên nguồn lẫn bản sao đều có thể `isConnected === false`. Khi sao chép một phần tử đang hiển thị, nguồn vẫn ở chỗ cũ; bản mới bắt đầu tách rời. Chỉ đến khi mã gọi `append()`, `before()` hoặc một thao tác chèn tương ứng, bản mới mới có vị trí trong cây.

Ngược lại, `host.append(source)` với một node đã tồn tại là di chuyển chính node ấy, không tạo instance thứ hai. Một danh sách muốn có ba hàng cần ba cây node khác nhau, không phải append ba lần cùng một tham chiếu.

[DOM Standard định nghĩa thao tác clone và các bước riêng theo loại node](https://dom.spec.whatwg.org/#dom-node-clonenode). Tham số `true` nói về việc đi theo cây con, không phải một lệnh “sao chép mọi thứ liên quan đến giao diện”.

## 2. Phân biệt cấu trúc sao chép được với trạng thái phải khởi tạo

### Attribute và dữ liệu cây khác listener hoặc model

Trong một tài liệu thử nghiệm riêng, chạy:

```js
const source = document.createElement("button");
source.type = "button";
source.className = "lesson-action";
source.textContent = "Ghi nhận";
source.dataset.lessonId = "lesson-01";
source.lessonRecord = { completed: false };

let sourceCalls = 0;
source.addEventListener("click", () => {
  sourceCalls += 1;
});

const copy = source.cloneNode(true);
copy.click();

console.log(copy.className);        // "lesson-action"
console.log(copy.dataset.lessonId); // "lesson-01"
console.log(copy.lessonRecord);     // undefined
console.log(sourceCalls);          // 0
```

Class và `data-*` là các attribute của phần tử. Một property tự thêm như `lessonRecord` không trở thành model của bản mới. Callback đăng ký bằng `addEventListener()` cũng không được chuyển sang bản clone. Hàm gán bằng property, chẳng hạn `source.onclick = handler`, không phải cách tự động khôi phục hành vi của bản mới.

Có thể chọn một trong hai cách tổ chức hành vi:

- Một hàm mount nhận node mới, đăng ký listener riêng và trả cleanup cho instance đó.
- Một listener delegation trên container ổn định, nhận hành động của các bản mới sau khi chúng được chèn.

Không cần làm cả hai cho cùng một nút. Nếu clone xong vừa mount listener trực tiếp vừa để delegation xử lý cùng hành động, một lượt bấm có thể đổi trạng thái hai lần.

Đừng dùng attribute sự kiện inline để “làm cho hành vi đi theo clone”. Bài này không dựng markup từ chuỗi bên ngoài; clone là công cụ nhân cấu trúc do ứng dụng sở hữu, không phải bước làm sạch nội dung không tin cậy.

### Form control có các quy tắc riêng

Không nên rút gọn thành “clone chỉ có attribute nên luôn mất giá trị đang nhập”. HTML quy định các bước clone riêng cho một số phần tử. Chẳng hạn input có việc truyền giá trị và trạng thái checked liên quan. Điều đó cũng không cho phép suy rằng một form phức tạp đã được sao lưu hoàn chỉnh.

```js
const input = document.createElement("input");
input.type = "text";
input.defaultValue = "Tên trong cấu hình";
input.value = "Tên đang chỉnh";

const copy = input.cloneNode(true);
console.log(copy.getAttribute("value")); // "Tên trong cấu hình"
console.log(copy.value);                // "Tên đang chỉnh"
```

[HTML Standard có cloning steps cho input](https://html.spec.whatwg.org/multipage/input.html#the-input-element). Với sản phẩm, hãy quyết định ý nghĩa của bản mới trước:

| Ý định nghiệp vụ | Việc ứng dụng cần làm rõ |
| --- | --- |
| Tạo bản mới từ nội dung nguồn đang sửa | Đọc và kiểm tra current value tại lúc sao chép. |
| Tạo biểu mẫu trống có cùng bố cục | Gán lại current/default của từng control cần reset. |
| Tạo phiên bản độc lập của một bản ghi | Cấp khóa dữ liệu mới và dựng model mới, không dùng lại ID nghiệp vụ của nguồn. |
| Khôi phục bản đang sửa | Xác định dữ liệu cần lưu và cơ chế phục hồi, không coi DOM clone là định dạng backup. |

Trong ví dụ lớn, title được lấy từ giá trị hiện hành của nguồn nhưng checkbox của bản mới luôn bắt đầu chưa hoàn thành. Mã gán cả default và current theo quy tắc này, thay vì để hành vi ứng dụng phụ thuộc vào việc một loại control tình cờ giữ lại trạng thái gì.

Canvas có hình đã vẽ, focus, vùng chọn văn bản, timer, kết nối mạng và các object được giữ trong closure không phải một “gói trạng thái” đi theo một deep clone. Canvas cần kế hoạch vẽ lại riêng nếu hình ảnh là phần cần giữ; [HTML Standard tách quy tắc của canvas khỏi hình dạng phần tử](https://html.spec.whatwg.org/multipage/canvas.html#the-canvas-element).

## 3. Đổi ID phải đi cùng đổi các cạnh tham chiếu

Giả sử nguồn có cấu trúc:

```html
<article id="seed-card" aria-labelledby="seed-heading">
  <h2 id="seed-heading">Bản nguồn</h2>
  <label for="seed-title">Tên bài</label>
  <input id="seed-title" aria-describedby="seed-hint">
  <p id="seed-hint">Tên có nội dung, không quá 60 đơn vị UTF-16.</p>
</article>
```

Nếu clone rồi chèn ngay, nhiều vùng giao diện cùng mang các chuỗi ID của nguồn. Giao diện vẫn có vẻ bình thường vì trình duyệt không cần ném exception chỉ để hiển thị hai phần tử trùng ID. Nhưng label, fragment và tra cứu theo ID không còn diễn đạt đúng instance.

[HTML yêu cầu ID duy nhất trong cây tương ứng](https://html.spec.whatwg.org/multipage/dom.html#the-id-attribute). Trong light DOM của tài liệu dùng ở bài này, ta kiểm tra toàn tài liệu trước khi cấp thêm ID. Không chỉ kiểm tra nguồn với chính nó, vì một widget khác có thể đã dùng tên dự định cấp.

Đổi riêng `copy.id` chưa đủ. Cần ánh xạ từng ID cũ sang ID mới và xét những attribute đang tham chiếu:

| Vị trí | Điều cần xác minh sau clone |
| --- | --- |
| `id` của root và hậu duệ | Không lặp trong bản mới và không đụng các node đã nối trong tài liệu. |
| `label[for]` | Trỏ tới đúng control của chính bản sao; có thể đọc `label.control`. |
| `aria-labelledby`, `aria-describedby` | Mỗi token ID được xử lý theo hợp đồng tham chiếu, giữ thứ tự có ý nghĩa. |
| `href` dạng fragment | Nếu muốn điều hướng vào bản sao, cần xử lý theo hợp đồng URL riêng. |
| `list`, `form`, `headers` và các IDREF khác | Kiểm tra ngữ nghĩa của từng attribute, không áp một thuật toán thay chuỗi cho tất cả. |
| `name` của control | Quyết định lại cách nhóm/gửi dữ liệu; nó không phải ID và không có cùng quy tắc duy nhất. |

[Label có cơ chế liên kết với control theo ID](https://html.spec.whatwg.org/multipage/forms.html#the-label-element), còn [ARIA định nghĩa các thuộc tính tham chiếu bằng ID](https://www.w3.org/TR/wai-aria-1.2/#aria-labelledby). Một bản clone độc lập cần giữ đúng cả node lẫn quan hệ, không chỉ giữ hình ảnh.

Không dùng thay chuỗi trên `outerHTML` để đổi mọi chỗ chứa `seed`. Cùng một đoạn chữ có thể xuất hiện trong tên bài, class hoặc URL không cần đổi. Cũng không xóa hết ID nếu label hoặc các quan hệ accessibility vẫn cần chúng.

Một helper tổng quát cho mọi cây DOM rất khó: có tham chiếu bên trong cần remap, tham chiếu ra vùng dùng chung cần giữ, SVG có các dạng URL tham chiếu riêng, và một số cây có shadow root. Helper bên dưới **cố ý chỉ hỗ trợ schema của thẻ demo**: label `for`, `aria-labelledby`, `aria-describedby`, mọi tham chiếu đều nội bộ. Khi schema mở rộng, hợp đồng phải được mở rộng cùng kiểm thử.

`name` cũng cần quyết định riêng. Hai radio cùng name và cùng nhóm form có thể tham gia cùng một nhóm lựa chọn; đổi ID không tách chúng. Ngược lại, nhiều control có cùng name đôi khi là cách gửi một tập giá trị hợp lệ. Demo chỉ có text và checkbox, cấp name theo serial mới để ý định độc lập rõ ràng; nó không minh họa quy trình gửi form.

## 4. Dựng bản mới khi còn tách rời rồi mới công bố

Một luồng sao chép có thể đọc như sau:

```mermaid
flowchart TD
    Read["Đọc dữ liệu nguồn hiện hành"] --> Check["Kiểm tra dữ liệu và giới hạn"]
    Check --> Valid{"Hợp lệ và còn chỗ?"}
    Valid -->|Không| Refuse["Báo lý do; giữ nguồn và danh sách cũ"]
    Valid -->|Có| Clone["Deep clone trong bộ nhớ"]
    Clone --> IDs["Cấp ID mới và sửa cạnh tham chiếu"]
    IDs --> Schema{"Schema và quan hệ hợp lệ?"}
    Schema -->|Không| Refuse
    Schema -->|Có| Init["Khởi tạo current, default và khóa mới"]
    Init --> Publish["Chèn vào container sở hữu"]
    Publish --> Record["Ghi nhận đúng node trong Map"]
    Record --> Report["Đọc lại liên kết và báo cáo"]
```

Điểm công bố là thao tác chèn. Nếu một label tham chiếu tới ID không nằm trong schema, bản thử nghiệm nên dừng trước điểm này, không chèn một nửa thẻ rồi nói đã hoàn thành. Nguồn không bị sửa để phục vụ cho bản mới.

Cần phân biệt:

- `cloneNode(true)` dùng cùng tài liệu sở hữu theo mặc định.
- Khi cần tạo bản sao cho tài liệu khác, xem `targetDocument.importNode(source, true)` và chính sách tích hợp của tài liệu đích.
- `adoptNode()` là nhận chính node hiện có vào tài liệu khác, không phải cách tạo bản sao độc lập.
- `<template>` là cách giữ cấu trúc mẫu hữu ích; với template phải thao tác đúng `template.content`, không coi nội dung đó như các con Element thông thường của chính thẻ template.

Bài này clone một article thông thường để quan sát rõ nguồn và bản mới. Không dùng helper demo với custom element hoặc Shadow DOM. Shadow root có quy tắc clonable riêng trong tiêu chuẩn hiện hành; tránh tuyên bố mọi shadow tree luôn được sao chép hoặc không bao giờ được sao chép. Phải kiểm tra đúng API và môi trường mục tiêu trước khi thiết kế thành phần.

## 5. Sản phẩm mẫu: tạo thẻ độc lập từ một bản nguồn

### Dữ kiện và hành vi

Tạo hai tệp dưới đây trong một thư mục thử nghiệm riêng, phục vụ bằng máy chủ HTTP tĩnh của môi trường phát triển. Trang chỉ dùng bộ nhớ của tab, không cần API, package hay tài khoản.

- Bản nguồn có tên ban đầu **DOM cơ bản**, checkbox được chọn.
- Mỗi lượt bấm tạo một thẻ từ giá trị tên nguồn tại lúc ấy; bản mới luôn chưa hoàn thành.
- Tối đa bốn bản sao cùng tồn tại. Xóa một thẻ cho phép tạo thêm nhưng không dùng lại serial đã cấp.
- Mỗi label, heading và hướng dẫn của bản mới có ID riêng.
- Có thể chỉnh input/checkbox của từng bản; báo cáo đọc giá trị hiện tại từ đúng thẻ.
- Một vùng delegation ổn định xử lý xóa và thay đổi, không clone listener của nguồn.

### `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thẻ bài học độc lập</title>
  <script src="./app.js" defer></script>
</head>
<body>
  <main id="clone-lab">
    <h1>Thử sao chép một thẻ bài học</h1>
    <p>Sửa tên ở bản nguồn rồi tạo tối đa bốn bản sao.</p>
    <button id="add-copy" type="button">Tạo bản sao</button>

    <article id="seed-card" class="lesson-card"
      data-role="source" aria-labelledby="seed-heading">
      <h2 id="seed-heading" data-part="heading">Bản nguồn</h2>
      <p>
        <label for="seed-title">Tên bài</label>
        <input id="seed-title" data-part="title" type="text"
          name="source-title" value="DOM cơ bản" maxlength="60"
          aria-describedby="seed-hint">
      </p>
      <p id="seed-hint">Tên cần có nội dung và không quá 60 đơn vị UTF-16.</p>
      <p>
        <input id="seed-done" data-part="done" type="checkbox"
          name="source-done" checked>
        <label for="seed-done">Đã hoàn thành</label>
      </p>
      <button type="button" data-action="remove" hidden disabled>
        Xóa bản này
      </button>
    </article>

    <p id="clone-status" role="status">Chưa có bản sao.</p>
    <section id="copies" aria-label="Các bản sao"></section>
    <pre id="clone-report"></pre>
  </main>
</body>
</html>
```

### `app.js`

```js
"use strict";

function assertUniqueIds(doc) {
  const seen = new Set();
  for (const element of doc.querySelectorAll("[id]")) {
    const id = element.id;
    if (!id || /[\t\n\f\r ]/.test(id) || seen.has(id)) {
      throw new Error("Tài liệu có ID rỗng, có khoảng trắng hoặc bị lặp.");
    }
    seen.add(id);
  }
}

function one(root, selector, tag, type) {
  const nodes = root.querySelectorAll(selector);
  if (nodes.length !== 1 || nodes[0].localName !== tag ||
      (type && nodes[0].type !== type)) {
    throw new Error(`Cần đúng một ${tag} cho ${selector}.`);
  }
  return nodes[0];
}

function cardParts(card) {
  return {
    heading: one(card, '[data-part="heading"]', "h2"),
    title: one(card, '[data-part="title"]', "input", "text"),
    done: one(card, '[data-part="done"]', "input", "checkbox"),
    remove: one(card, '[data-action="remove"]', "button", "button")
  };
}

function readTitle(input) {
  const title = input.value.trim();
  if (!title || title.length > 60) {
    throw new Error("Tên cần có nội dung và không quá 60 đơn vị UTF-16.");
  }
  return title;
}

function remapInternalIds(copy, prefix, doc) {
  const nodes = [copy, ...copy.querySelectorAll("*")];
  const map = new Map();
  for (const node of nodes) {
    if (!node.hasAttribute("id")) continue;
    const old = node.id;
    if (!old || /[\t\n\f\r ]/.test(old) || map.has(old)) {
      throw new Error("ID trong bản nguồn không hợp lệ.");
    }
    const fresh = `${prefix}-${map.size + 1}`;
    if (doc.getElementById(fresh)) {
      throw new Error("Dải ID dự định cấp đã được dùng.");
    }
    map.set(old, fresh);
  }
  if (map.size !== 5) {
    throw new Error("Schema demo yêu cầu đúng năm ID trong thẻ.");
  }

  for (const node of nodes) {
    if (node.hasAttribute("for")) {
      const old = node.getAttribute("for");
      if (node.localName !== "label" || !map.has(old)) {
        throw new Error("Label phải tham chiếu control nội bộ.");
      }
      node.setAttribute("for", map.get(old));
    }
    for (const name of ["aria-labelledby", "aria-describedby"]) {
      if (!node.hasAttribute(name)) continue;
      const ids = node.getAttribute(name).trim().split(/[\t\n\f\r ]+/);
      if (ids.some(id => !map.has(id))) {
        throw new Error(`Tham chiếu ${name} nằm ngoài thẻ demo.`);
      }
      node.setAttribute(name, ids.map(id => map.get(id)).join(" "));
    }
  }
  for (const node of nodes) {
    if (node.hasAttribute("id")) node.id = map.get(node.id);
  }
  return map;
}

function mountCloneLab(root) {
  const doc = root.ownerDocument;
  const view = doc.defaultView;
  const add = one(root, "#add-copy", "button", "button");
  const source = one(root, 'article[data-role="source"]', "article");
  const list = one(root, "#copies", "section");
  const status = one(root, "#clone-status", "p");
  const report = one(root, "#clone-report", "pre");
  const seed = cardParts(source);
  const records = new Map();
  let nextSerial = 1;
  let active = true;

  assertUniqueIds(doc);
  if (source.parentElement !== root || list.parentElement !== root) {
    throw new Error("Nguồn và danh sách phải thuộc trực tiếp clone-lab.");
  }

  function render(message) {
    const rows = [];
    for (const [key, card] of records) {
      const parts = cardParts(card);
      const label = one(card, 'p:first-of-type > label', "label");
      rows.push({
        key,
        rootId: card.id,
        title: parts.title.value,
        done: parts.done.checked,
        inputId: parts.title.id,
        labelMatchesTitle: label.control === parts.title
      });
    }
    status.textContent = message;
    report.textContent = JSON.stringify({ count: rows.length, rows }, null, 2);
    add.disabled = records.size >= 4;
  }

  function addCopy() {
    if (!active) return;
    try {
      if (records.size >= 4) throw new Error("Đã có bốn bản sao.");
      assertUniqueIds(doc);
      const title = readTitle(seed.title);
      const copy = source.cloneNode(true);
      const parts = cardParts(copy);

      let serial = nextSerial;
      while (serial <= 10000 &&
        Array.from({ length: 5 }, (_, i) => `copy-${serial}-${i + 1}`)
          .some(id => doc.getElementById(id))) {
        serial += 1;
      }
      if (serial > 10000) throw new Error("Không còn dải ID trong demo.");
      remapInternalIds(copy, `copy-${serial}`, doc);

      const key = `copy-${serial}`;
      copy.dataset.role = "copy";
      copy.dataset.key = key;
      parts.heading.textContent = `Bản sao ${serial}`;
      parts.title.name = `copies[${serial}][title]`;
      parts.title.defaultValue = title;
      parts.title.value = title;
      parts.done.name = `copies[${serial}][done]`;
      parts.done.defaultChecked = false;
      parts.done.checked = false;
      parts.done.indeterminate = false;
      parts.remove.hidden = false;
      parts.remove.disabled = false;

      list.append(copy);
      records.set(key, copy);
      nextSerial = serial + 1;
      render(`Đã tạo ${key}; bản mới bắt đầu chưa hoàn thành.`);
    } catch (error) {
      render(error.message);
    }
  }

  function ownedCard(target) {
    if (!(target instanceof view.Element)) return null;
    const card = target.closest("article.lesson-card");
    if (!card || card.parentElement !== list) return null;
    return records.get(card.dataset.key) === card ? card : null;
  }

  function onClick(event) {
    if (!active) return;
    const card = ownedCard(event.target);
    if (!card) return;
    const button = event.target.closest('button[data-action="remove"]');
    const parts = cardParts(card);
    if (button !== parts.remove || button.disabled) return;
    records.delete(card.dataset.key);
    card.remove();
    render("Đã xóa đúng bản được chọn; nguồn giữ nguyên.");
  }

  function onEdit(event) {
    if (!active || !ownedCard(event.target)) return;
    render("Đã đọc lại giá trị hiện hành của các bản sao.");
  }

  add.addEventListener("click", addCopy);
  list.addEventListener("click", onClick);
  list.addEventListener("input", onEdit);
  list.addEventListener("change", onEdit);
  render("Chưa có bản sao.");

  return {
    dispose() {
      if (!active) return;
      active = false;
      add.removeEventListener("click", addCopy);
      list.removeEventListener("click", onClick);
      list.removeEventListener("input", onEdit);
      list.removeEventListener("change", onEdit);
    }
  };
}

try {
  const roots = document.querySelectorAll("#clone-lab");
  if (roots.length !== 1) throw new Error("Cần đúng một clone-lab.");
  mountCloneLab(roots[0]);
} catch (error) {
  console.error("Không khởi tạo bàn sao chép:", error.message);
}
```

### Các bước quan sát và vì sao thiết kế như vậy

1. Giữ checkbox nguồn được chọn, bấm tạo hai lần. Báo cáo phải có hai record khác key và root ID, title đều là “DOM cơ bản”, `done` đều `false`.
2. Bấm label “Tên bài” của bản thứ hai. Focus phải vào input của chính thẻ ấy, không nhảy lên nguồn hoặc bản đầu. Kiểm tra thêm `labelMatchesTitle` trong báo cáo và `aria-describedby` trong Elements.
3. Sửa tên bản thứ nhất thành “Ôn DOM”, chọn checkbox của nó. Bản nguồn và bản thứ hai không đổi; báo cáo chỉ ghi giá trị mới cho đúng record.
4. Xóa bản đầu rồi tạo tiếp. Serial không được quay về `1`; ID vừa mất không bị tái sử dụng cho một danh tính logic khác trong cùng lượt mount.
5. Tạo đủ bốn bản. Nút tạo bị khóa; xóa một bản thì nút mở lại. Điều kiện trong handler vẫn tồn tại để giới hạn không chỉ dựa vào trạng thái disabled.

Những lựa chọn thiết kế có chủ đích:

- **Sửa quan hệ khi node còn tách rời.** Nếu phát hiện schema sai, chỉ cây clone trong bộ nhớ bị bỏ, nguồn không đổi và không có thẻ lỗi được thêm.
- **Giữ ánh xạ ID, không thay chuỗi hàng loạt.** Mỗi cạnh `for`/ARIA được đổi từ ID đã biết; một tham chiếu ra ngoài hợp đồng bị từ chối thay vì bị đoán.
- **Khởi tạo dữ liệu có chủ ý.** Tên lấy tại lúc tạo, cờ hoàn thành về false. Các bản sao không mang cùng model object hoặc khóa của nguồn.
- **Map giữ quan hệ giữa key và đúng node.** Handler không tin riêng một `data-key` bị sửa. Một article khác có cùng chuỗi key chưa trở thành bản do instance quản lý.
- **Delegation nằm ngoài cây được clone.** Xóa hoạt động vì sự kiện của thẻ mới đi đến container đã đăng ký, không phải vì callback của nguồn được sao chép.
- **Chữ đi qua API văn bản.** Tên bài là dữ liệu input, không là nguồn HTML. Không cần serialize rồi parse lại toàn bộ card để nhân cấu trúc.

Giới hạn bốn bản, serial tối đa 10000 và tên tối đa 60 đơn vị UTF-16 là quy tắc của bản thử nghiệm, không phải hạn mức DOM. Các control không ở trong form gửi dữ liệu; `name` chỉ minh họa danh tính của trường nếu sau này thiết kế một luồng thu thập dữ liệu.

## 6. Thử nhánh lỗi mà không mất dấu nguyên nhân

Mỗi ca dùng một bản sao HTML mới hoặc tải lại trước khi thử tiếp. Không chỉnh trang sản phẩm.

**Dữ liệu không hợp lệ:** gán tên nguồn toàn khoảng trắng rồi bấm tạo. Phải thấy thông báo từ chối và count giữ nguyên. Gán chuỗi 61 đơn vị UTF-16 bằng Console để vượt đường nhập bị giới hạn bởi HTML: handler vẫn phải từ chối. Đưa về “Sự kiện” để xác nhận tạo được trở lại.

**ID đụng widget khác:** thêm một phần tử tĩnh `id="copy-1-1"` bên ngoài clone-lab trước khi chạy. Dữ kiện vẫn có ID duy nhất toàn tài liệu, nhưng dải serial 1 đã bị dùng, nên bản đầu tiên của demo chọn serial 2. Ngược lại, thêm hai phần tử cùng ID bất kỳ phải làm preflight từ chối khởi tạo. Hai ca này khác nhau: tránh xung đột có thể có với dải chưa cấp không phải là bỏ qua tài liệu đang có ID lặp.

**Tham chiếu vượt schema:** ở bản sao HTML, đổi `aria-describedby` của input nguồn sang một ID ở ngoài thẻ. Bấm tạo phải báo tham chiếu nằm ngoài thẻ demo, count không tăng. Trong sản phẩm thật, tham chiếu dùng chung có thể là hợp lệ; khi ấy cần bổ sung chính sách rõ ràng giữ cạnh ngoài, không chỉ bỏ phép kiểm tra này.

**Hợp đồng cấu trúc sai:** đổi `data-part="done"` rồi tải lại. Preflight phải nêu thiếu input checkbox, chưa gắn handler một phần. Nếu đổi cấu trúc khi app đã mount, clone tiếp cũng phải qua `cardParts()` chứ không âm thầm tạo một thẻ mất control.

**ID từ markup và trạng thái từ JavaScript:** đổi tên nguồn, tạo một bản, rồi so sánh `getAttribute("value")`, `defaultValue`, `value` ở input nguồn và bản mới. Default của bản mới đã được đặt theo dữ kiện lúc tạo, không bắt buộc bằng attribute ban đầu của nguồn. Kết quả này đến từ bước khởi tạo có chủ ý của chương trình.

**Node bị tháo không phải cleanup mọi thứ:** delegation chỉ đặt trên list, nên xóa một card không cần tháo listener trực tiếp khỏi từng input. Tuy vậy, Map vẫn phải bỏ record của card. Nếu mở rộng card bằng timer, observer hoặc request riêng, instance phải có hợp đồng hủy các công việc ấy; chỉ `card.remove()` không diễn đạt đầy đủ trách nhiệm.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần được đối chiếu trong một lượt thử sạch. Tách biểu hiện khỏi nguyên nhân và chỉ công bố thành công sau khi kiểm tra đầu ra của đúng instance.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Bản mới có viền/class nhưng không có chữ hoặc control. | Shallow clone giữ attribute nhưng bỏ cây con; hình thức bên ngoài không xác nhận schema đầy đủ. | Chọn `cloneNode(true)` cho card có subtree, kiểm tra `cardParts()` trước khi chèn; không thêm text ngẫu nhiên để che thiếu cấu trúc. |
| Bấm label ở bản mới lại focus nguồn. | Control và `for` vẫn dùng ID nguồn hoặc chỉ root được đổi; quan hệ trong tài liệu trở nên mơ hồ. | Cấp ID cho toàn subtree và đổi từng cạnh tương ứng; xác nhận `label.control === input` trên chính bản mới. |
| Hai thẻ cùng đổi một trạng thái nghiệp vụ. | Model/closure giữ chung object hay key; các node khác nhau vẫn có thể dùng chung trạng thái của ứng dụng. | Tạo record độc lập theo quy tắc dữ liệu; đổi tên một bản và đối chiếu nguồn cùng bản thứ hai vẫn giữ giá trị riêng. |
| Nút trên bản mới không hoạt động. | Listener đăng ký trực tiếp hoặc qua property không được clone như attribute; chèn node chưa tạo ra hành vi. | Mount đúng một lần cho node mới hoặc dùng container delegation ổn định; kiểm tra một lần bấm thực hiện đúng một hành động. |
| Nút chạy hai lần. | Cùng hành động bị cả listener trực tiếp và delegation xử lý, hoặc instance được mount lặp mà chưa cleanup. | Chọn một nơi sở hữu hành vi, gọi cleanup trước khi mount lại; đếm số record trước và sau một lượt bấm. |
| Xóa một bản rồi tạo mới lại dùng nhầm tham chiếu cũ. | Key/serial bị dùng lại hoặc handler tin riêng chuỗi `data-key`; đối tượng cũ và node hiện hành không còn cùng danh tính. | Không dùng lại key trong phiên; kiểm tra cả Map và đúng node là con trực tiếp của list trước khi sửa. |
| Tên hoặc cờ hoàn thành của bản mới không theo yêu cầu. | Mã dựa vào cloning steps thay cho quy tắc khởi tạo, nhầm current với default/attribute. | Quy định dữ liệu đọc và dữ liệu reset; gán current/default có chủ đích rồi đối chiếu cả ba lớp của đúng control. |

Dùng Console để chụp các primitive tại cùng mốc: `card.id`, `input.id`, `label.htmlFor`, `label.control === input`, `input.value`, `input.defaultValue`, `card.isConnected`. Một object DOM mở rộng sau nhiều lượt tương tác không thay thế snapshot lúc lỗi xuất hiện.

Không đo tốc độ clone từ một lần bấm rồi tuyên bố nó luôn nhanh hơn dựng cây bằng `createElement()`. Quy mô dữ liệu, chi phí khởi tạo, cập nhật layout và thiết kế thành phần là những yếu tố khác nhau. Trong bài này, lợi ích cần kiểm chứng là cấu trúc lặp nhất quán với danh tính và hành vi đúng.

## Bài thực hành

Mỗi bài dùng fixture riêng trong tài liệu HTML thử nghiệm, không sửa source ứng dụng thật. Các ID và tên là dữ kiện học tập; ghi dự đoán cùng kết quả trước khi mở đáp án.

1. **Dự đoán cây sao chép.** Dựng `p#seed` có đúng hai con: Text `"A"` và `strong` chứa Text `"B"`. Nguồn chưa được chèn. Tạo shallow và deep clone, không chèn chúng. Nộp bảng gồm ID, `textContent`, số con trực tiếp, phép so sánh đối tượng với nguồn và `parentNode`; thêm phép so sánh Text đầu của deep clone với Text đầu của nguồn.
2. **Đổi cả node và cạnh.** Nguồn là `article#seed-card` có `aria-labelledby="seed-heading"`, `h2#seed-heading`, `label[for="seed-title"]`, `input#seed-title[aria-describedby="seed-hint"]` và `p#seed-hint`. Tạo bảng ánh xạ bốn ID cho hai bản với tiền tố `copy-a` và `copy-b`. Nộp các giá trị ID/IDREF cuối cùng, rồi chèn và khẳng định label của mỗi bản liên kết đúng input; nguồn không thay đổi.
3. **Khôi phục hành vi ở đúng nơi.** Một button nguồn nằm trong `div#source`, có listener click tăng `sourceCalls`. Clone nó vào `div#copies` đã có một listener delegation tăng `copyCalls` khi target là button trực tiếp. Khởi tạo cả hai bộ đếm bằng 0. Dự đoán sau hai lượt bấm bản sao và một lượt bấm nguồn; nêu điều sẽ sai nếu đồng thời gắn thêm listener trực tiếp tăng `copyCalls` trên bản mới.
4. **Tách hai nhóm radio.** Trong cùng một form, nguồn có hai radio `id="seed-low"`/`"seed-high"`, cùng `name="seed-level"`, value `low`/`high`. Cần tạo hai nhóm độc lập A và B. Nộp ID, `for`, `name` cho bốn control/label của hai bản; dự đoán lựa chọn sau khi lần lượt chọn A-low và B-high. Giải thích vì sao đổi riêng ID không đạt yêu cầu.
5. **Kiểm thử hợp đồng khởi tạo và lỗi.** Từ bản sạch của sản phẩm mẫu, đổi current title nguồn thành `"Sự kiện"` và giữ checkbox nguồn được chọn. Tạo bản thứ nhất, xóa nó rồi tạo bản tiếp theo; nộp key, title current/default và checked current/default của mỗi bản. Trong hai bản sao thử nghiệm khác nhau, cho title toàn khoảng trắng hoặc đổi `aria-describedby` nguồn sang một ID ngoài thẻ; ghi count và tính nguyên vẹn của nguồn sau một lần bấm tạo.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Shallow giữ ID `seed`, chữ rỗng, 0 con và khác nguồn; deep cũng giữ ID `seed`, chữ `AB`, có 2 con và khác nguồn. Cả hai `parentNode` đều `null`; Text đầu của deep clone khác Text đầu của nguồn. Sự tương đương dữ liệu không biến hai node thành cùng một đối tượng. Chưa chèn nên ID lặp chưa tạo ra hai phần tử cùng ID trong tài liệu, nhưng phải remap trước khi chèn cả hai.
2. Một cách đặt là `seed-card → copy-a-card`, `seed-heading → copy-a-heading`, `seed-title → copy-a-title`, `seed-hint → copy-a-hint`; bản B đổi tương tự sang tiền tố `copy-b`. Với bản A, root có `aria-labelledby="copy-a-heading"`, label có `for="copy-a-title"`, input có `aria-describedby="copy-a-hint"`; bản B dùng các ID B. Kiểm tra `label.control === input` trong từng bản và ID nguồn vẫn là `seed-*`. Ba cạnh phải cùng chuyển vì chỉ đổi ID không chuyển nơi tham chiếu tới.
3. `sourceCalls === 1`, `copyCalls === 2`. Callback nguồn không được clone; hai click bản mới được container `copies` xử lý nhờ bubbling. Nếu thêm handler trực tiếp cũng tăng `copyCalls`, mỗi click bản mới bị tính hai lần và tổng thành 4. Chọn một nơi sở hữu hành vi thay vì coi đây là lỗi clone hoặc bubbling.
4. Chẳng hạn nhóm A có ID `a-low`, `a-high`, hai label trỏ đúng hai ID ấy, cả hai control có `name="a-level"`; nhóm B dùng ID `b-low`, `b-high`, name `b-level`. Sau hai lượt chọn, A-low và B-high đều checked; A-high và B-low không checked. Trong cùng form/cây, để cả bốn cùng name sẽ ghép chúng vào một nhóm radio; ID mới phục vụ tham chiếu nhưng không tách nhóm lựa chọn.
5. Bản đầu là `copy-1`, bản sau khi xóa rồi tạo là `copy-2`; mỗi input có current và default là `Sự kiện`, mỗi checkbox có checked và defaultChecked là `false`. Mã đặt lại rõ ràng nên nguồn vẫn checked. Ở mỗi fixture lỗi bắt đầu không có bản sao, count giữ 0; source không bị sửa. Title trắng bị chặn trước clone, còn IDREF ngoài schema bị chặn trên cây clone tách rời trước append. Chúng là hai cổng khác nhau nhưng đều không công bố thẻ lỗi.

</details>

Một cách đọc lời giải là hỏi ba câu: bản nào sở hữu node, cái gì là dữ liệu, và cạnh nào đang nối hai định danh. Khi mọi câu chỉ được trả lời bằng “nó giống nhau trên màn hình”, vẫn còn thiếu bằng chứng về instance độc lập.

## Câu hỏi tự kiểm tra

1. Vì sao `deep.isEqualNode(source)` có thể đúng trong khi `deep === source` là false? Điều đó có kiểm chứng được model object hay listener của ứng dụng không?
2. Một clone có `ownerDocument === document` nhưng `isConnected === false`. Có mâu thuẫn không, và phép kiểm tra nào xác nhận nó có cha trực tiếp?
3. Vì sao một lời gọi `cloneNode(true)` không đủ để cam kết “biểu mẫu mới hoàn toàn trống” hoặc “backup đầy đủ bản đang sửa”?
4. Trong helper demo, vì sao cạnh `aria-describedby` ra ngoài thẻ bị từ chối thay vì giữ nguyên hoặc tự đổi sang một ID mới?
5. Hai article có cùng `data-key`. Vì sao `records.get(key) === card` cùng kiểm tra `parentElement` mạnh hơn việc chỉ đọc chuỗi key?
6. Sau khi xóa một thẻ, vì sao delegation có thể không cần gỡ listener trên từng input, nhưng công việc nền riêng của thẻ vẫn cần hợp đồng cleanup?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Phép kiểm tra equality của DOM đối chiếu dữ liệu/cấu trúc theo hợp đồng node, còn `===` kiểm tra danh tính đối tượng. Nó không chứng minh mọi dữ liệu JavaScript hay hành vi đã được nhân bản, nên phải kiểm thử riêng model và nơi đăng ký listener.
2. Không mâu thuẫn: tài liệu sở hữu không đồng nghĩa node đang nằm trong cây nối tới tài liệu. Đọc `parentNode` để biết cha trực tiếp; ngay cả có cha thì cả cây con vẫn có thể tách rời.
3. Có cloning steps riêng của loại phần tử và trạng thái ứng dụng ngoài cây DOM. Ý nghĩa trống hay backup là một hợp đồng dữ liệu: cần quy định trường nào đọc current, trường nào reset, và phần nào như timer hoặc canvas cần cơ chế riêng.
4. Schema chỉ cho phép tham chiếu nội bộ. Tự giữ hay remap cạnh ngoài đều là đoán ý nghĩa; muốn có hướng dẫn dùng chung phải thêm quy tắc rõ ràng cùng kiểm thử trước khi mở rộng helper.
5. Chuỗi key chỉ là dữ liệu trên node và có thể trùng hoặc bị đổi. Map đối chiếu đúng đối tượng do instance quản lý, còn cha trực tiếp xác nhận vị trí hiện hành mà hành động được phép sửa; cả hai điều kiện đều cần ở ví dụ.
6. Listener thuộc container ổn định, không thuộc từng input được clone. Tuy vậy, Map, timer, observer hoặc request có chủ sở hữu khác; tháo node không tự diễn đạt việc bỏ record hay hủy các công việc ấy.

</details>

## Checklist nghiệm thu

- [ ] Đã chọn shallow/deep theo subtree cần giữ và xác nhận các bản là các đối tượng khác nhau.
- [ ] Phạm vi demo là article trong tài liệu HTML; không áp helper này cho schema hoặc loại cây chưa được hỗ trợ.
- [ ] Kiểm tra ID toàn tài liệu sạch trước khi cấp dải mới; bản tách rời cũng không có ID nội bộ lặp.
- [ ] Mọi ID của bản mới được cấp lại trước append; không sửa ID trên nguồn để phục vụ bản sao.
- [ ] Label trỏ đúng control trong từng bản và các token ARIA nội bộ khớp ánh xạ đã kiểm chứng.
- [ ] Name, khóa dữ liệu và current/default được khởi tạo theo hợp đồng, không dựa vào hình thức giống nhau.
- [ ] Chỉ một nơi sở hữu hành vi; một click tạo hoặc xóa đúng một record.
- [ ] Ca title trắng, vượt 60 đơn vị và IDREF ngoài schema không chèn thẻ một phần hay đổi nguồn.
- [ ] Xóa rồi tạo không tái dùng serial trong cùng lượt mount; Map được bỏ record khi xóa.
- [ ] Đã thử label, bàn phím và quan hệ accessibility trong trình duyệt mục tiêu; công việc nền bổ sung có cleanup riêng.

## Ghi nhớ

Sao chép tạo cây mới; cấp định danh, khởi tạo dữ liệu và gắn hành vi mới tạo nên instance có thể dùng. Chốt schema và điểm công bố trước, rồi đối chiếu riêng đối tượng, cạnh tham chiếu và đầu ra của từng bản.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Node.cloneNode](https://dom.spec.whatwg.org/#dom-node-clonenode) — tra thuật toán clone, subtree, tài liệu sở hữu và các bước mở rộng cho loại node.
- [WHATWG DOM Standard: Document.importNode](https://dom.spec.whatwg.org/#dom-document-importnode) — phân biệt tạo bản sao cho tài liệu đích với di chuyển/adopt một node có sẵn.
- [WHATWG HTML Standard: Global attributes](https://html.spec.whatwg.org/multipage/dom.html#global-attributes) — tra ràng buộc ID và vai trò của thuộc tính dữ liệu.
- [WHATWG HTML Standard: The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element) — kiểm chứng label, `for` và control được liên kết.
- [WHATWG HTML Standard: The input element](https://html.spec.whatwg.org/multipage/input.html#the-input-element) — đối chiếu cloning steps và trạng thái riêng của input.
- [WAI-ARIA 1.2: aria-labelledby](https://www.w3.org/TR/wai-aria-1.2/#aria-labelledby) — tra ý nghĩa của tham chiếu bằng ID và đọc cùng mục `aria-describedby` khi tạo mô tả cho control.
- [WHATWG HTML Standard: The canvas element](https://html.spec.whatwg.org/multipage/canvas.html#the-canvas-element) và [The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element) — đối chiếu các trường hợp không nên suy bằng quy tắc của một article thông thường.
