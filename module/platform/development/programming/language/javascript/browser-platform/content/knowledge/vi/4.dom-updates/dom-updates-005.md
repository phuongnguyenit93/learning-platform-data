# Đọc, đặt và xóa thuộc tính với các phương thức attribute

> **Trọng tâm:** Chọn rõ đang đọc chuỗi, kiểm tra sự hiện diện hay cập nhật một cụm trạng thái mà tính năng sở hữu. Nguyên tắc cốt lõi là giữ riêng vắng, rỗng và giá trị đã xác thực, rồi đối chiếu cả dữ liệu DOM lẫn đầu ra thay vì xem một lần gọi setter là bằng chứng hoàn tất.

## Mục tiêu học tập

- Phân biệt attribute vắng, hiện diện rỗng và hiện diện có chuỗi bằng kết quả đọc cụ thể.
- Chọn đúng giữa đặt giá trị, xóa và force sự hiện diện theo ý định cập nhật.
- Đọc bản nhập hiện hành qua property rồi xác thực trước khi phản chiếu lên attribute của card.
- Đồng bộ trạng thái trình bày và ARIA mà không làm mất bản nháp hoặc dựng lại node đang dùng.
- Thiết kế phép thử lỗi, khôi phục và snapshot để xác nhận một lượt cập nhật thực sự thành công.

Khi một thẻ bài học cần giữ cấp độ, một ghi chú tùy chọn và trạng thái mở phần mô tả, vấn đề không chỉ là gọi đúng tên phương thức. Ta cần quyết định dữ liệu nào được phép vắng mặt, dữ liệu nào được phép rỗng, và những dấu hiệu nào phải thay đổi cùng nhau. Một attribute đã xuất hiện trong Elements chưa chứng minh giao diện đang biểu đạt đúng trạng thái.

Bài này thuộc phần Cập nhật DOM của JavaScript Browser Platform. Phạm vi là thao tác với thuộc tính trên Element đang có: đọc chuỗi, kiểm tra sự hiện diện, ghi, xóa, bật/tắt và chụp dữ liệu để chẩn đoán. Ví dụ chỉ xử lý một trang thử nghiệm trong bộ nhớ; không gọi API, không lưu dữ liệu và không chỉnh thuộc tính của trang sản phẩm.

## 1. Gọi tên đúng thứ đang được đọc hoặc thay đổi

Một phần tử có danh sách attribute trong DOM, đồng thời là một đối tượng JavaScript có các property. Đừng dùng từ “thuộc tính” mà không chỉ rõ đang nói đến lớp nào.

```html
<article id="lesson" data-level="basic" data-note=""></article>
```

Với thẻ trên, `data-level` có chuỗi `basic`; `data-note` hiện diện nhưng rỗng. `data-owner` chưa có. Ta có thể đặt ba câu hỏi khác nhau:

```js
const card = document.getElementById("lesson");

if (!card) {
  throw new Error("Thiếu article#lesson");
}

console.log(card.getAttribute("data-level")); // "basic"
console.log(card.getAttribute("data-note"));  // ""
console.log(card.getAttribute("data-owner")); // null
console.log(card.hasAttribute("data-note")); // true
```

Hợp đồng API cơ bản được định nghĩa trong [DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element):

| Phương thức | Dùng khi cần | Kết quả cần xử lý |
| --- | --- | --- |
| `getAttribute(name)` | Đọc giá trị của một tên cụ thể | Chuỗi, hoặc `null` nếu vắng |
| `hasAttribute(name)` | Kiểm tra sự hiện diện | Boolean |
| `setAttribute(name, value)` | Thêm hoặc thay giá trị | Không trả lại Element để nối chuỗi lệnh |
| `removeAttribute(name)` | Bỏ một attribute | Không cần attribute phải có từ trước |
| `toggleAttribute(name, force)` | Quyết định có/vắng | Boolean cho biết sự hiện diện sau lệnh |
| `getAttributeNames()` | Chụp các tên đang có | Mảng tên tại lần gọi |

Các lời gọi này làm việc trên đúng Element nhận lệnh. Chúng không đi tìm thuộc tính ở cha, không áp dụng cho mọi phần tử cùng class và không tự kiểm tra hợp đồng nghiệp vụ của ứng dụng.

Nếu `data-level="expert"` vẫn được DOM ghi lại, điều đó không biến `expert` thành một cấp độ được sản phẩm chấp nhận. Trong bài thử phía dưới, chỉ `basic`, `practice` và `review` hợp lệ. Đây là quy tắc ứng dụng mà mã phải kiểm tra, không phải quy tắc do `setAttribute()` cung cấp.

## 2. Phân biệt thiếu, rỗng và chuỗi cần được diễn giải

### Không dùng truthiness để thay cho sự hiện diện

Một ghi chú có thể ở ba trạng thái: chưa khai báo, đã khai báo nhưng chưa có chữ, hoặc đã có chữ. Nếu cả ba trạng thái có ý nghĩa khác nhau thì phép kiểm tra phải giữ được sự khác biệt ấy.

```js
const card = document.createElement("article");

function describeNote(element) {
  const raw = element.getAttribute("data-note");
  if (raw === null) return "Không khai báo ghi chú";
  if (raw === "") return "Có khai báo, nội dung rỗng";
  return `Có nội dung: ${raw}`;
}

console.log(describeNote(card));
card.setAttribute("data-note", "");
console.log(describeNote(card));
card.setAttribute("data-note", "Ôn trước khi thực hành");
console.log(describeNote(card));
```

`if (card.getAttribute("data-note"))` chỉ phù hợp khi ứng dụng chủ đích coi vắng và rỗng giống nhau. Nó không thể trả lời câu hỏi “attribute có tồn tại không?”. Tương tự, `raw || "mặc định"` làm mất chuỗi rỗng, trong khi `raw ?? "mặc định"` giữ chuỗi rỗng và chỉ thay giá trị nullish.

Nên đặt quy tắc trước: một nhãn trống là lỗi, một ghi chú trống là hợp lệ, còn một trường không được gửi nghĩa là xóa. Ba hợp đồng này có thể cùng tồn tại trong một form, nên không thể áp một phép `trim()` rồi một phép truthiness cho mọi trường.

### Attribute mang chuỗi, không mang model đã có kiểu

Đầu vào JavaScript có thể bị chuyển sang chuỗi khi đi qua một API nhận DOMString. Xem [Web IDL: DOMString conversion](https://webidl.spec.whatwg.org/#es-DOMString) nếu cần đối chiếu cách chuyển kiểu. Với một attribute dữ liệu thông thường:

```js
const card = document.createElement("article");
card.setAttribute("data-count", 3);
card.setAttribute("data-ready", false);
card.setAttribute("data-note", null);

console.log(card.getAttribute("data-count")); // "3"
console.log(card.getAttribute("data-ready")); // "false"
console.log(card.getAttribute("data-note"));  // "null"

card.removeAttribute("data-note");
console.log(card.getAttribute("data-note"));  // null
```

Đây là lý do không dùng `setAttribute(name, null)` để biểu đạt “xóa”. Số hoặc cờ cần được parse theo hợp đồng đã biết khi đọc lại. Không phải mọi chuỗi khác rỗng đều là `true`, và không phải mọi chuỗi được `Number()` chấp nhận đều là số hợp lệ của sản phẩm.

Ví dụ, nếu ứng dụng chỉ chấp nhận thời lượng nguyên dương dạng chữ số, hãy kiểm tra chuỗi trước khi đổi kiểu:

```js
function readMinutes(element) {
  const raw = element.getAttribute("data-minutes");
  if (raw === null || !/^[1-9][0-9]*$/.test(raw)) {
    throw new Error("data-minutes phải là chuỗi số nguyên dương");
  }
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 240) {
    throw new Error("Thời lượng thử nghiệm phải trong khoảng 1–240");
  }
  return value;
}
```

Quy tắc 1–240 là dữ kiện của ví dụ, không phải giới hạn attribute. Lợi ích là một lỗi đầu vào được nhận diện tại nơi đọc, trước khi số sai đi vào tổng thời lượng hay phép tính tiến độ.

## 3. Chọn ghi chuỗi, xóa hay điều khiển sự hiện diện

### Ghi mới và ghi lại không có nghĩa là nối thêm

Với một tên do mã sở hữu, `setAttribute()` đặt một giá trị thay thế. Nếu cần nối token của class thì dùng hợp đồng token như `classList`, không nối mọi attribute như một chuỗi chung. Nếu cần thay chữ đang hiển thị thì cập nhật Text hoặc `textContent`, không tạo một attribute tùy ý rồi mong trình duyệt tự vẽ nó.

```js
const card = document.createElement("article");
card.setAttribute("data-level", "basic");
card.setAttribute("data-level", "review");
console.log(card.getAttribute("data-level")); // "review"

card.removeAttribute("data-level");
card.removeAttribute("data-level"); // Đích đã vắng vẫn là trạng thái hợp lệ.
console.log(card.hasAttribute("data-level")); // false
```

Việc xóa `data-level` trong thử nghiệm này không xóa thẻ article, các con, listener hoặc biến đang giữ article. Xóa attribute và xóa node là hai thao tác khác nhau. Ngược lại, bỏ `id` có thể làm các phép tìm theo ID hay liên kết tham chiếu không còn đúng, nên không xóa hàng loạt thuộc tính chỉ để “dọn sạch” một widget.

### Boolean HTML khác với chuỗi có chữ true hoặc false

Theo [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes), `disabled` trên một điều khiển HTML được bật bằng sự hiện diện và tắt bằng sự vắng mặt. Không dùng giá trị chuỗi để đảo nghĩa này:

```js
const button = document.createElement("button");
button.setAttribute("disabled", "false");
console.log(button.hasAttribute("disabled")); // true
console.log(button.disabled);                // true

button.removeAttribute("disabled");
console.log(button.disabled);                // false
```

Phép kiểm tra `.disabled` ở đây chỉ nói về cờ của chính nút trong fixture tách rời. Với giao diện thật, cần xét cả ngữ cảnh như fieldset bị vô hiệu hóa, trạng thái nối và hành vi tương tác. Đừng dùng một attribute làm bằng chứng thay mọi điều kiện.

Trong khi đó, `aria-expanded` dùng các giá trị trạng thái quy định như `"true"` và `"false"`. Việc xóa attribute không đồng nghĩa thông báo trạng thái thu gọn. [WAI-ARIA: aria-expanded](https://www.w3.org/TR/wai-aria-1.2/#aria-expanded) mô tả ý nghĩa ngữ nghĩa của trạng thái này. Nó không tự mở hoặc đóng vùng điều khiển. Mã ứng dụng phải đồng bộ ngữ nghĩa, cách trình bày và hành vi của chính tính năng.

### Toggle có force phù hợp cho kết xuất từ trạng thái

Khi đã biết kết quả mong muốn, dùng một boolean thực cho `force`:

```js
const input = document.createElement("input");

function setEditable(enabled) {
  input.toggleAttribute("disabled", !enabled);
}

setEditable(false);
setEditable(false);
console.log(input.hasAttribute("disabled")); // true
setEditable(true);
console.log(input.hasAttribute("disabled")); // false
```

Gọi hai lần với cùng ý định vẫn cho cùng sự hiện diện. Ngược lại, `toggleAttribute("disabled")` không có force sẽ đảo mỗi lần; nó phù hợp khi hành động thực sự là đảo, không phù hợp khi render lại một trạng thái đã được xác định.

Đừng truyền chuỗi `"false"` cho force rồi chờ nó thành false. Hãy parse chuỗi ở biên của model và truyền boolean rõ ràng. Khi attribute vốn có giá trị có ý nghĩa, toggle cũng không phải setter cho giá trị ấy: giữ sự hiện diện không xác nhận nội dung hiện có đã đúng.

`hidden` cần thêm một phân biệt. Nó có các trạng thái được [HTML Standard: hidden](https://html.spec.whatwg.org/dev/interaction.html#the-hidden-attribute) quy định, trong đó có `until-found`; không nên mô tả nó đơn giản như mọi Boolean HTML. Sản phẩm mẫu trong bài chỉ cho phép hai biểu diễn: vắng hoặc chuỗi rỗng. Bởi vậy việc dùng `toggleAttribute("hidden", ...)` ở đó là một lựa chọn có giới hạn rõ, không phải công thức chung cho mọi nội dung đang dùng `hidden`.

### Chọn thao tác theo hợp đồng cập nhật

Sơ đồ này diễn đạt quyết định của mã ứng dụng, không mô tả một transaction do DOM tự cung cấp. Cần phân biệt lỗi cấu trúc hoặc dữ liệu với nhánh hợp lệ mang ý định xóa.

```mermaid
flowchart TD
    Need["Xác định Element và dữ liệu cần đổi"] --> Read["Đọc chuỗi cùng sự hiện diện"]
    Read --> Validate["Kiểm tra hợp đồng cả lượt"]
    Validate --> Valid{"Dữ liệu và vùng đích hợp lệ?"}
    Valid -->|Không| Stop["Báo lỗi; giữ kết quả hợp lệ cũ"]
    Valid -->|Có| Intent{"Ý định ghi là gì?"}
    Intent -->|Đặt chuỗi| Set["setAttribute với tên cố định"]
    Intent -->|Bỏ khai báo| Remove["removeAttribute"]
    Intent -->|Có hoặc vắng| Toggle["toggleAttribute với force boolean"]
    Set --> Pair["Đồng bộ dấu hiệu liên quan nếu có"]
    Remove --> Pair
    Toggle --> Pair
    Pair --> Check["Đọc lại model và kết xuất snapshot"]
```

## 4. Chọn đúng lớp dữ liệu, tên và phạm vi trước khi ghi

### Getter attribute không thay cho giá trị hiện hành của form

[HTML Standard: Reflection](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes) mô tả quan hệ giữa một số property và content attribute. Quan hệ ấy tùy member, không phải quy tắc mọi property đều giống `getAttribute()`.

Ví dụ với input text, giá trị đang được người học sửa nên đọc qua `.value`; dấu checked của checkbox hiện hành nên đọc qua `.checked`. Attribute cấu hình có thể mô tả mặc định, chứ không phải bản nhập đang thấy. Cơ chế của input được quy định riêng trong [HTML Standard: input](https://html.spec.whatwg.org/multipage/input.html#dom-input-value).

Trong form mẫu, người học nhập ghi chú vào `noteInput.value`. Sau khi xác thực, ứng dụng mới chủ động đưa chuỗi ấy vào `card.setAttribute("data-note", ...)`. Hai thao tác có liên hệ do code của ta, không phải do hai nơi cùng có chữ “note”.

### Tên attribute là hợp đồng của mã

Trong phần tử HTML thuộc tài liệu HTML, việc xử lý tên có các quy tắc chữ thường. Không mở rộng kết luận đó sang mọi SVG hoặc XML. Nếu một attribute có namespace thật, dùng họ API `*AttributeNS` với namespace và local name tương ứng; dấu hai chấm trong một chuỗi không thay cho việc chọn namespace đúng. Bài này giữ các tên HTML không namespace để tập trung vào đọc và cập nhật dữ liệu.

Tên như `data-note`, `data-level`, `aria-expanded` trong ví dụ đều được mã quyết định. Người học chỉ nhập **giá trị**. Không tạo một bảng điều khiển cho phép tên và giá trị tùy ý rồi áp dụng mọi cặp lên trang thật. Một số attribute có thể khởi chạy tải tài nguyên, điều hướng hoặc mang ngữ nghĩa khác với văn bản. API attribute không phải một bộ kiểm tra an toàn chung cho mọi đích.

Tên sai cú pháp có thể gây `InvalidCharacterError` khi ghi. Tên hợp lệ vẫn có thể không phù hợp phần tử hoặc quy tắc sản phẩm. Cần phân biệt lỗi lập trình ở tên cố định với lỗi dữ liệu đầu vào; đừng gom cả hai thành “không tìm thấy thuộc tính”.

### Chụp giá trị để chẩn đoán, không chỉ giữ đối tượng sống

`getAttributeNames()` tiện cho báo cáo của một Element do mình sở hữu. Một snapshot dùng chuỗi hoặc null sẽ dễ đối chiếu hơn việc mở một object DOM trong Console sau khi giao diện đã tiếp tục thay đổi.

```js
function snapshotAttributes(element) {
  return element.getAttributeNames().sort().map(name => ({
    name,
    value: element.getAttribute(name)
  }));
}
```

Đây là ảnh chụp của lần gọi trong một tác vụ đồng bộ, không phải nhật ký của mọi lần thay đổi. Không dựa vào thứ tự attribute như thứ tự ưu tiên nghiệp vụ. Với trường hợp namespaced phức tạp, cần báo cả namespace/local name, không coi tên có tiền tố là một khóa toàn cục duy nhất. Với dữ liệu nhạy cảm, chỉ chụp các trường cần thiết thay vì xuất toàn bộ attribute ra nơi chia sẻ.

## 5. Sản phẩm mẫu: thẻ bài học có ghi chú tùy chọn

### Dữ kiện và đầu ra

Tạo hai file thử nghiệm trong cùng thư mục, mở bằng máy chủ HTTP tĩnh của môi trường phát triển. Trang không cần thư viện ngoài và không gửi dữ liệu. Hợp đồng:

- Cấp độ là một trong ba chuỗi `basic`, `practice`, `review`.
- Ghi chú có thể không khai báo, khai báo rỗng hoặc có nội dung tối đa 80 đơn vị UTF-16.
- Nút mở mô tả phải đổi đồng thời `hidden` của vùng và `aria-expanded` của nút.
- Form là bản nháp; chỉ bấm “Áp dụng” mới ghi cấp độ và ghi chú lên card.
- Khôi phục chỉ đưa về trạng thái lúc mount, không tải lại dữ liệu từ nơi lưu trữ.

Ban đầu card có `data-level="basic"`, `data-note=""`; mô tả bị ẩn và `aria-expanded="false"`. Báo cáo phải phân biệt ghi chú rỗng với ghi chú vắng.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bàn quan sát attribute</title>
  <script src="app.js" defer></script>
</head>
<body>
  <main>
    <h1>Bàn quan sát attribute</h1>
    <form id="attribute-form">
      <p>
        <label for="level-input">Cấp độ</label>
        <select id="level-input">
          <option value="basic">Cơ bản</option>
          <option value="practice">Thực hành</option>
          <option value="review">Ôn tập</option>
        </select>
      </p>
      <p>
        <label>
          <input id="note-enabled" type="checkbox" checked>
          Khai báo ghi chú (được phép rỗng)
        </label>
      </p>
      <p>
        <label for="note-input">Nội dung ghi chú</label>
        <input id="note-input" type="text" maxlength="80" value="">
      </p>
      <button type="submit">Áp dụng</button>
      <button id="read-button" type="button">Đọc lại DOM</button>
      <button id="restore-button" type="button">Khôi phục lúc bắt đầu</button>
    </form>

    <article id="lesson-card" data-level="basic" data-note="">
      <h2>Thực hành thuộc tính DOM</h2>
      <p id="level-view"></p>
      <p id="note-view"></p>
      <button id="expand-button" type="button"
              aria-controls="lesson-details" aria-expanded="false">
        Mở mô tả
      </button>
      <section id="lesson-details" hidden>
        <h3>Mô tả</h3>
        <p>Đọc trạng thái, xác thực bản nháp, rồi ghi đúng thuộc tính.</p>
      </section>
    </article>
    <p id="status" role="status"></p>
    <h2>Ảnh chụp lần đọc thành công gần nhất</h2>
    <pre id="snapshot"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
function mountAttributeLab(doc) {
  const tags = {
    "attribute-form": "form",
    "level-input": "select",
    "note-enabled": "input",
    "note-input": "input",
    "read-button": "button",
    "restore-button": "button",
    "lesson-card": "article",
    "level-view": "p",
    "note-view": "p",
    "expand-button": "button",
    "lesson-details": "section",
    "status": "p",
    "snapshot": "pre"
  };
  const nodes = {};
  for (const [id, tag] of Object.entries(tags)) {
    const matches = doc.querySelectorAll(`#${id}`);
    if (matches.length !== 1 || matches[0].localName !== tag) {
      throw new Error(`Cần đúng một ${tag}#${id}`);
    }
    nodes[id] = matches[0];
  }
  const e = {
    form: nodes["attribute-form"],
    level: nodes["level-input"],
    keepNote: nodes["note-enabled"],
    note: nodes["note-input"],
    read: nodes["read-button"],
    restore: nodes["restore-button"],
    card: nodes["lesson-card"],
    levelView: nodes["level-view"],
    noteView: nodes["note-view"],
    expand: nodes["expand-button"],
    details: nodes["lesson-details"],
    status: nodes["status"],
    snapshot: nodes["snapshot"]
  };
  if (e.keepNote.type !== "checkbox" || e.note.type !== "text" ||
      e.expand.getAttribute("aria-controls") !== e.details.id) {
    throw new Error("Sai loại input hoặc liên kết aria-controls");
  }

  const levels = {
    basic: "Cơ bản",
    practice: "Thực hành",
    review: "Ôn tập"
  };
  function validate(model) {
    if (!Object.hasOwn(levels, model.level) ||
        typeof model.hasNote !== "boolean" ||
        typeof model.note !== "string" || model.note.length > 80 ||
        typeof model.expanded !== "boolean") {
      throw new Error("Sai cấp độ, kiểu dữ liệu hoặc độ dài ghi chú");
    }
    if (!model.hasNote && model.note !== "") {
      throw new Error("Ghi chú vắng phải có model note rỗng");
    }
    return model;
  }
  function readModel() {
    const hidden = e.details.getAttribute("hidden");
    const aria = e.expand.getAttribute("aria-expanded");
    if (hidden !== null && hidden !== "") {
      throw new Error("Bản thử chỉ cho phép hidden vắng hoặc rỗng");
    }
    const expanded = hidden === null;
    if (aria !== String(expanded)) {
      throw new Error("hidden và aria-expanded đang mâu thuẫn");
    }
    const rawNote = e.card.getAttribute("data-note");
    return validate({
      level: e.card.getAttribute("data-level"),
      hasNote: e.card.hasAttribute("data-note"),
      note: rawNote === null ? "" : rawNote,
      expanded
    });
  }
  function updateNoteEditor() {
    e.note.toggleAttribute("disabled", !e.keepNote.checked);
  }
  function render(model, syncForm) {
    e.levelView.textContent = `Cấp độ: ${levels[model.level]}`;
    e.noteView.textContent = !model.hasNote
      ? "Không khai báo ghi chú"
      : model.note === "" ? "Có ghi chú, nội dung rỗng"
      : `Ghi chú: ${model.note}`;
    e.expand.textContent = model.expanded ? "Đóng mô tả" : "Mở mô tả";
    e.snapshot.textContent = JSON.stringify({
      cardAttributes: e.card.getAttributeNames().sort().map(name => ({
        name,
        value: e.card.getAttribute(name)
      })),
      notePresent: e.card.hasAttribute("data-note"),
      noteRaw: e.card.getAttribute("data-note"),
      detailsHiddenRaw: e.details.getAttribute("hidden"),
      expandedRaw: e.expand.getAttribute("aria-expanded")
    }, null, 2);
    if (syncForm) {
      e.level.value = model.level;
      e.keepNote.checked = model.hasNote;
      e.note.value = model.note;
      updateNoteEditor();
    }
  }
  function commit(model, message) {
    validate(model);
    e.card.setAttribute("data-level", model.level);
    if (model.hasNote) {
      e.card.setAttribute("data-note", model.note);
    } else {
      e.card.removeAttribute("data-note");
    }
    // Commit chuẩn hóa giá trị, không chỉ giữ sự hiện diện.
    if (model.expanded) {
      e.details.removeAttribute("hidden");
    } else {
      e.details.setAttribute("hidden", "");
    }
    e.expand.setAttribute("aria-expanded", String(model.expanded));
    render(readModel(), true);
    e.status.textContent = message;
  }

  // Đọc và kiểm tra trước khi gắn bất kỳ listener nào.
  const initial = Object.freeze({ ...readModel() });
  render(initial, true);
  e.status.textContent = "Đã đọc trạng thái ban đầu; chưa lưu ra ngoài trang.";

  let disposed = false;
  const bindings = [];
  function run(action) {
    if (disposed) return;
    try {
      action();
    } catch (error) {
      e.status.textContent = `Không có kết quả mới: ${error.message}`;
      console.error("Attribute lab:", error);
    }
  }
  function bind(node, type, listener) {
    node.addEventListener(type, listener);
    bindings.push([node, type, listener]);
  }
  bind(e.form, "submit", event => {
    event.preventDefault();
    run(() => {
      const before = readModel();
      const hasNote = e.keepNote.checked;
      const next = {
        level: e.level.value,
        hasNote,
        note: hasNote ? e.note.value : "",
        expanded: before.expanded
      };
      commit(next, "Đã áp dụng bản nhập vào card trong trang.");
    });
  });
  bind(e.keepNote, "change", () => run(() => {
    updateNoteEditor();
    e.status.textContent = "Bản nhập đã đổi; bấm Áp dụng để ghi lên card.";
  }));
  bind(e.read, "click", () => run(() => {
    render(readModel(), false);
    e.status.textContent = "Đã đọc lại DOM; bản nhập chưa bị thay thế.";
  }));
  bind(e.expand, "click", () => run(() => {
    const before = readModel();
    // Không xóa bản nháp trong form khi chỉ mở hoặc đóng mô tả.
    const next = validate({ ...before, expanded: !before.expanded });
    e.details.toggleAttribute("hidden", !next.expanded);
    e.expand.setAttribute("aria-expanded", String(next.expanded));
    render(readModel(), false);
    e.status.textContent = next.expanded ? "Mô tả đã mở." : "Mô tả đã đóng.";
  }));
  bind(e.restore, "click", () => run(() => {
    commit({ ...initial }, "Đã khôi phục trạng thái lúc mount.");
  }));

  return {
    dispose() {
      if (disposed) return;
      disposed = true;
      for (const [node, type, listener] of bindings) {
        node.removeEventListener(type, listener);
      }
    }
  };
}

try {
  mountAttributeLab(document);
} catch (error) {
  console.error("Không khởi tạo Attribute lab:", error);
}
```

### Quan sát một chuỗi thao tác có mốc rõ ràng

1. Tải trang. Báo cáo có `notePresent: true`, `noteRaw: ""`, `detailsHiddenRaw: ""` và `expandedRaw: "false"`.
2. Bỏ chọn khai báo ghi chú, nhưng chưa áp dụng. Ô nhập bị disabled; card vẫn có `data-note=""`. Form và card cố ý chưa đồng bộ vì đây là bản nháp.
3. Bấm áp dụng. `notePresent` thành false, `noteRaw` thành null; card không còn attribute `data-note`. Nó vẫn là cùng một article.
4. Chọn lại ghi chú, nhập `Ôn trước buổi thực hành`, chọn `review`, rồi áp dụng. Card có hai giá trị mới; phần chữ hiển thị được cập nhật bởi render.
5. Gõ một bản nháp khác nhưng không áp dụng. Bấm mở mô tả: phần mô tả hiện và `aria-expanded` thành `"true"`, trong khi bản nháp vẫn được giữ.
6. Bấm khôi phục: card về trạng thái ban đầu, ghi chú trở lại **có nhưng rỗng**, form được đồng bộ theo mốc ban đầu và mô tả thu gọn.

Năm quyết định giữ thí nghiệm dễ giải thích:

- **Tên cố định, giá trị được kiểm tra:** Không có input cho tên attribute tùy ý. Cấp độ có allowlist và ghi chú có kiểm tra kiểu, độ dài trước mọi lần commit.
- **Sự vắng mặt được biểu đạt riêng:** Model chứa `hasNote`, không dùng chuỗi rỗng thay cho cả hai trường hợp vắng/rỗng. `removeAttribute()` chỉ chạy khi chính ý định là bỏ khai báo.
- **Mỗi hành động có phạm vi:** Áp dụng ghi bản nhập; đọc lại không ghi bản nhập lên card; mở mô tả không xóa bản nhập. Có thể kiểm chứng từng hành động độc lập.
- **Một hợp đồng cho phần mở rộng:** Hai dấu hiệu `hidden` và `aria-expanded` được kiểm tra cạnh nhau. Nếu bên ngoài sửa một dấu hiệu mà không sửa dấu hiệu còn lại, đọc lại báo mâu thuẫn thay vì thông báo thành công.
- **Ảnh chụp không thay cây đang đo:** Báo cáo ghi vào một `pre` riêng bằng `textContent`. Nó không dựng lại card hoặc thay thế các input, nên các tham chiếu và listener của bài thử còn nguyên.

Trong `commit()`, nhánh thu gọn đặt hẳn `hidden` về chuỗi rỗng thay vì chỉ force sự hiện diện. Nhờ vậy khôi phục có thể chuẩn hóa cả một giá trị ngoài hợp đồng đã bị sửa bằng công cụ kiểm thử. Nút mở/đóng dùng toggle sau khi `readModel()` đã xác nhận trạng thái hợp lệ; force true tự nó không sửa giá trị của một attribute đang hiện diện.

Giới hạn 80 dùng độ dài chuỗi JavaScript, tức đơn vị UTF-16, không phải số ký tự người đọc cảm nhận. Một số emoji chiếm nhiều đơn vị. Đây là quy tắc thử nghiệm cụ thể, không phải khuyến nghị cho mọi trường ghi chú.

### Nhánh biên cần có kết quả quan sát được

Trong bản sao thử nghiệm, gán ô ghi chú bằng mã với chuỗi 81 đơn vị rồi submit. `maxlength` không thay kiểm tra tại commit: card phải giữ giá trị cũ, ảnh chụp vẫn là lần đọc thành công trước đó và status báo không có kết quả mới. Đổi về chuỗi hợp lệ để thử lại.

Thử dùng Elements đổi riêng `aria-expanded` thành `"true"` trong khi vùng vẫn có `hidden`. Bấm đọc lại: lỗi mâu thuẫn phải được báo. Nút khôi phục vẫn có thể ghi cả hai dấu hiệu về mốc đã ghi nhận, vì nó không cần lấy trạng thái đang lỗi làm đầu vào.

Ở một bản sao khác, đổi `id="snapshot"` thành tên không khớp rồi tải lại. Khởi tạo phải báo thiếu `pre#snapshot` và không gắn các listener của bài thử. Đừng chữa lỗi cấu trúc bằng timer hay bằng cách tự tạo một vùng báo cáo ở chỗ khác.

Mẫu giả định chỉ mount một lần trên cây HTML đang sở hữu. Trong ứng dụng một trang, nơi quản lý vòng đời cần giữ đối tượng trả về và gọi `dispose()` trước khi tháo widget hoặc mount lại. `removeAttribute()` không tự cleanup listener, và việc node còn được giữ trong một biến không chứng minh nó còn là widget hiện hành.

## 6. Chẩn đoán từ bằng chứng của chính lần cập nhật

Khi một attribute “đã đổi nhưng trang không đúng”, hãy thu hẹp câu hỏi theo các bước sau:

| Bằng chứng cần ghi | Câu hỏi để quyết định bước tiếp theo |
| --- | --- |
| Tài liệu và Element đang giữ | Mã có đang tác động đúng card hay một node cũ đã bị thay? |
| Tên nguyên vẹn truyền vào API | Đó là tên HTML, tên có namespace hay tên đã bị ghép nhầm? |
| Chuỗi hoặc null trước và sau | Có đang nhầm vắng, rỗng, `"null"` và `"false"`? |
| Model đã xác thực | Giá trị có nằm trong hợp đồng ứng dụng không? |
| Dấu hiệu trình bày và ngữ nghĩa | Hidden, nhãn, trạng thái ARIA có đồng bộ không? |
| Hành động nào sở hữu cập nhật | Có mã khác ghi đè sau lần commit hay không? |

Không bắt đầu bằng việc thêm thật nhiều `setAttribute()` cho đến khi giao diện tình cờ đổi. Nếu mục tiêu là sửa nội dung chữ, cần tìm nơi render chữ. Nếu mục tiêu là đổi trạng thái input hiện hành, cần kiểm tra property phù hợp. Nếu kết quả chỉ là một metadata attribute, phải có code hoặc CSS chủ đích sử dụng metadata đó.

Ví dụ, một rule `[data-level="review"]` có thể ảnh hưởng style, nhưng tự đặt `data-level` không chạy một hàm lưu hay phát `change` của select. Form trong ví dụ đọc `.value` khi submit và tự gọi commit. Các công việc đó được nối bằng event handler của ứng dụng, không phải bằng một “đồng bộ mọi thuộc tính” ngầm định.

Một hàm cập nhật nhiều thuộc tính cũng không tự trở thành transaction tổng quát. Bản mẫu xác thực trước, chỉ ghi các tên an toàn cố định và không có custom element callback. Khi tích hợp vào thành phần có phản ứng riêng, phải thiết kế quyền sở hữu và xử lý thất bại cho cả cụm; không hứa mọi setter luôn thành công chỉ vì dữ liệu đã qua allowlist.

## Lỗi thường gặp và cách sửa

Mỗi hàng cần được thử trên fixture sạch. Ghi lại Element, giá trị thô, model và đầu ra của chính lượt thử; không lấy snapshot thành công cũ làm chứng cứ cho trạng thái mới đang lỗi.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng kết quả getAttribute trong điều kiện truthy để kiểm tra đã khai báo ghi chú. | Vắng và hiện diện rỗng đều đi qua nhánh falsy, làm mất ý nghĩa của hợp đồng. | Dùng hasAttribute hoặc so raw với null; thử riêng node chưa có attribute và node có chuỗi rỗng. |
| Gọi setAttribute với null để xóa ghi chú. | DOMString chuyển nó thành chuỗi "null"; card vẫn có attribute và có thể hiển thị sai nội dung. | Dùng removeAttribute cho ý định vắng; đọc lại cả hasAttribute và getAttribute để xác nhận false/null. |
| Ghi disabled="false" hoặc xóa aria-expanded để biểu đạt thu gọn. | Boolean HTML và trạng thái ARIA dùng hai hợp đồng khác nhau; nút có thể vẫn bị khóa hoặc thiếu thông tin mở/đóng. | Với cờ disabled của fixture, force sự hiện diện bằng boolean; với nút disclosure, ghi "true"/"false" và đổi vùng điều khiển trong cùng hành động. |
| Dùng getAttribute("value") để commit bản ghi chú người học vừa gõ. | Attribute của control không thay cho giá trị nhập hiện hành; dữ liệu được ghi có thể là mặc định cũ. | Đọc noteInput.value tại submit, xác thực rồi ghi data-note. Thử đổi input nhưng không đổi attribute để chứng minh đúng nguồn. |
| Force hidden thành true rồi coi nội dung hiện có đã được chuẩn hóa. | Khi attribute đang có, force chỉ giữ sự hiện diện; một giá trị ngoài hợp đồng như until-found không tự biến thành chuỗi rỗng. | Nếu hợp đồng của ví dụ cần hidden rỗng, setter chuẩn hóa phải đặt chính xác chuỗi rỗng; chỉ toggle sau khi đã đọc và kiểm tra trạng thái hợp lệ. |
| Mở mô tả bằng một hàm render luôn đồng bộ lại form từ card. | Form là bản nháp chưa commit; đồng bộ không đúng hành động có thể xóa chữ người học đang sửa. | Tách render đọc DOM với render chấp nhận bản nhập. Gõ ghi chú chưa áp dụng, mở mô tả rồi đối chiếu input còn nguyên. |
| Set lần lượt nhiều trường, bỏ qua lỗi giữa chừng và báo đã lưu. | Một nhóm setter không tự hoàn tác; giá trị trước đó có thể đã đổi, còn snapshot hoặc ARIA chưa đổi. | Xác thực toàn bộ trước khi ghi các tên cố định; chỉ báo thành công sau readback. Nếu môi trường có callback hoặc điểm ghi có thể lỗi, thiết kế rõ cách phục hồi thay vì hứa tính nguyên tử chung. |

## Bài thực hành

Mỗi bài dùng fixture riêng hoặc tải lại trang gốc trước khi bắt đầu. Các chuỗi và giới hạn sau là dữ kiện học tập; không thay thuộc tính trên trang sản phẩm. Hãy ghi dự đoán trước khi chạy và nộp đầu ra được yêu cầu.

1. **Lập bảng ba dạng dữ liệu.** Tạo article tách rời. Đọc hasAttribute("data-note") và getAttribute("data-note") ở bốn mốc: chưa đặt, đặt chuỗi rỗng, đặt chuỗi "null", xóa. Nộp bảng bốn hàng với boolean, giá trị đọc và kết luận các mốc nào có cùng trạng thái.
2. **Force hay đảo.** Tạo input mới chưa có disabled. Gọi toggleAttribute("disabled", true) hai lần, sau đó gọi toggleAttribute("disabled") hai lần. Nộp bốn cặp gồm giá trị trả về và sự hiện diện sau lệnh; thêm một câu giải thích nên dùng hình thức nào khi render từ model.
3. **Giữ bản nháp đúng phạm vi.** Từ sản phẩm mẫu sạch, nhập ghi chú "Chưa áp dụng", không submit; bấm mở mô tả và đọc lại DOM. Nộp input.value, noteRaw, expandedRaw và nhãn ghi chú trên card. Sau submit, ghi những trường đổi và trường được giữ.
4. **Từ chối rồi khôi phục.** Từ mốc ban đầu, lưu chuỗi snapshot; dùng Elements đổi data-level thành "unknown", bấm đọc lại. Nộp status, việc snapshot có được công bố lại không và các giá trị sau bấm khôi phục. Trong lượt độc lập, thử ghi chú dài 81 đơn vị UTF-16 rồi submit và chỉ ra dữ liệu nào phải giữ nguyên.
5. **Viết một setter có hợp đồng nhỏ.** Viết setOptionalNote(element, present, text), chỉ quản lý data-note trên article được truyền vào. present phải là boolean; text là chuỗi dài tối đa 80 đơn vị UTF-16; khi present=false thì text phải rỗng. Hợp lệ thì đặt/xóa đúng một attribute; không hợp lệ thì không đổi Element. Kiểm thử ba đầu vào true/chuỗi rỗng, false/chuỗi rỗng và true/chuỗi 81 đơn vị; chứng minh id của article và tham chiếu node không đổi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Bảng lần lượt là false/null, true/chuỗi rỗng, true/chuỗi "null", false/null. Mốc đầu và cuối có cùng trạng thái attribute; mốc chuỗi rỗng vẫn là hiện diện. Không có bước nào xóa chính article. So sánh chính xác giữ được thông tin mà truthiness làm mất.
2. Bốn cặp là true/true, true/true, false/false và true/true. Force boolean diễn đạt trạng thái đích nên render lại cùng model không đảo thêm lần nữa. Hình thức không force chỉ phù hợp với ý định đảo một lần theo hành động.
3. Trước submit, input.value vẫn là "Chưa áp dụng", noteRaw vẫn là chuỗi rỗng, expandedRaw là "true", card còn nhãn "Có ghi chú, nội dung rỗng". Mở mô tả và đọc lại đều render với syncForm=false nên không commit hay xóa bản nhập. Sau submit, noteRaw và nhãn card nhận ghi chú mới; input vẫn mang chuỗi ấy và trạng thái mô tả đang mở được giữ.
4. Lượt đọc từ chối unknown vì model chỉ nhận basic, practice, review; status nói không có kết quả mới. Snapshot vẫn là ảnh chụp thành công trước đó, không phải ảnh chụp cho DOM đang lỗi. Khôi phục đặt basic, ghi chú hiện diện rỗng, hidden rỗng và aria-expanded="false", rồi công bố snapshot mới. Ở lượt dài 81 đơn vị, validate từ chối trước khi ghi, nên data-level, data-note, hidden, aria-expanded và snapshot hợp lệ trước đó không đổi; chỉ status báo lỗi. Khôi phục không cần lấy DOM đang lỗi làm model đầu vào nên có đường sửa được cụm trạng thái.
5. Một cách triển khai là kiểm tra toàn bộ đầu vào trước điểm ghi; tên attribute cố định không đến từ dữ liệu. Hàm không quản lý form hay dấu hiệu mở/đóng.

```js
function setOptionalNote(element, present, text) {
  if (!element || element.nodeType !== 1 || element.localName !== "article" ||
      typeof present !== "boolean" || typeof text !== "string" ||
      text.length > 80 || (!present && text !== "")) {
    throw new Error("Sai hợp đồng ghi chú");
  }
  if (present) {
    element.setAttribute("data-note", text);
  } else {
    element.removeAttribute("data-note");
  }
  return {
    present: element.hasAttribute("data-note"),
    raw: element.getAttribute("data-note")
  };
}
```

Với article mới có id="exercise-card", giữ sameNode = article trước mỗi lượt. Lượt true/rỗng cho true/rỗng; false/rỗng cho false/null. Sau khi đặt một giá trị hợp lệ, lượt true/81 đơn vị ném lỗi và giữ nguyên giá trị ấy. article === sameNode vẫn true và id vẫn exercise-card vì hàm không đụng đến hai hợp đồng này. Như sản phẩm mẫu, bảo đảm "không đổi khi input sai" nói về các kiểm tra đầu vào trước setter, không hứa mọi cơ chế ghi tùy biến đều là transaction.

</details>

## Câu hỏi tự kiểm tra

Trả lời theo hợp đồng và bằng chứng đọc được, không chỉ ghi tên phương thức.

1. Vì sao không thể dùng giá trị trả về của setAttribute như chính Element để nối thêm một lệnh cập nhật?
2. Nếu chỉ cần biết một ghi chú đã được khai báo hay chưa, trường hợp nào làm getAttribute trong điều kiện truthy cho kết luận sai?
3. Một button có property disabled=false. Có thể từ đó kết luận mọi ngữ cảnh đều cho phép tương tác không? Cần đối chiếu thêm lớp nào?
4. Vì sao hidden="until-found" không nên được xem như một cờ dữ liệu chỉ có true/false, và sản phẩm mẫu xử lý giá trị ấy thế nào?
5. getAttributeNames rồi đọc các giá trị có đủ để làm nhật ký của mọi lần thay đổi không? Khi gửi một snapshot cho người khác, cần kiểm tra gì ngoài độ đúng của code?
6. Nếu data-level đã được ghi nhưng một bước phản ứng của thành phần làm bước tiếp theo thất bại, có được nói các setter trước đó tự động bị hoàn tác không? Cần thiết kế gì để báo kết quả trung thực?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phương thức không trả lại Element; kết quả là undefined. Nếu muốn nhiều lệnh, giữ tham chiếu Element và gọi các lệnh riêng, hoặc viết hàm wrapper có hợp đồng trả về rõ ràng. Việc một method có chữ set không tạo giao diện fluent ngầm định.
2. Khi attribute hiện diện nhưng có chuỗi rỗng, kết quả đọc là falsy giống null của trường vắng. Dùng hasAttribute hoặc so sánh chính xác với null để giữ ý nghĩa hiện diện; chỉ dùng truthiness nếu sản phẩm chủ đích gộp hai trạng thái.
3. Không. Cờ riêng của button chưa mô tả fieldset bao ngoài, vùng inert hoặc điều kiện vòng đời, khả năng nhìn thấy và tương tác thực tế. Đối chiếu ngữ cảnh của điều khiển và kiểm thử hành vi bằng bàn phím trong trình duyệt mục tiêu thay vì suy từ một property.
4. hidden là attribute có các trạng thái được HTML quy định; until-found có hành vi liên quan tìm trong trang và điều hướng fragment, khác nhánh ẩn thông thường. Bản mẫu chỉ chấp nhận vắng hoặc rỗng, vì vậy readModel từ chối giá trị khác. Khôi phục chuẩn hóa về giá trị của mốc ban đầu; không mở rộng toggle thành công thức cho mọi dạng hidden.
5. Không. Đó là dữ liệu tại lần đọc trong một tác vụ, không ghi lại các trạng thái trung gian hoặc lịch sử. Trước chia sẻ, chọn đúng Element, mốc và các trường cần thiết; tránh xuất thông tin riêng tư nằm trong các attribute khác. Một snapshot chính xác vẫn có thể không phù hợp với người nhận.
6. Không có bảo đảm transaction tổng quát như vậy. Cần xác định nơi sở hữu cập nhật, lỗi nào có thể xảy ra, cách readback và chính sách phục hồi hoặc trạng thái lỗi. Chỉ công bố thành công sau gate của tính năng; đừng mô tả một cụm đã ghi một phần như chưa từng thay đổi.

</details>

## Checklist nghiệm thu

- [ ] Kết quả thử phân biệt rõ false/null, true/rỗng và true/chuỗi có nội dung.
- [ ] Mọi tên attribute có thể ghi được cố định trong mã hoặc qua hợp đồng đã được duyệt, không nhập tùy ý từ form.
- [ ] Ý định xóa dùng removeAttribute, không đặt null hay chuỗi rỗng thay cho sự vắng mặt.
- [ ] Force của toggle là boolean đã được xác thực; render lặp cùng ý định không đảo trạng thái ngoài dự kiến.
- [ ] Property hiện hành của input được đọc tại submit, không bị thay bằng content attribute mặc định.
- [ ] Mở/đóng cập nhật cả vùng kiểm soát và aria-expanded, đồng thời giữ bản nháp chưa áp dụng.
- [ ] Ghi chú 80 đơn vị được chấp nhận; 81 đơn vị bị từ chối trước khi card hoặc snapshot đổi.
- [ ] Dữ liệu hoặc cụm trạng thái ngoài hợp đồng được báo lỗi và có lượt khôi phục kiểm chứng được.
- [ ] Snapshot ghi đúng Element và được gọi là lần đọc thành công gần nhất, không làm lộ attribute không cần thiết.
- [ ] Đã kiểm tra thiếu node, gọi dispose và hành vi button/fieldset bằng môi trường thử phù hợp; không dùng timer che lỗi cấu trúc.

## Ghi nhớ

Trước khi ghi attribute, nêu rõ đang thay chuỗi, thay sự hiện diện hay thay trạng thái hiện hành của control. Giữ riêng vắng và rỗng nếu hợp đồng cần; xác thực dữ liệu trước khi ghi; cập nhật các dấu hiệu của một tính năng bằng cùng một nơi sở hữu. Sau cùng, đọc lại đúng Element và đối chiếu đầu ra thực sự, không chỉ tin tên phương thức đã gọi.

## Tài liệu tham khảo

- [WHATWG DOM Standard: Element](https://dom.spec.whatwg.org/#interface-element) — nguồn chuẩn cho nhóm phương thức attribute, danh sách thuộc tính và tên có namespace.
- [WHATWG Web IDL: DOMString conversion](https://webidl.spec.whatwg.org/#es-DOMString) — tra cách giá trị JavaScript được chuyển sang chuỗi tại biên API.
- [HTML Standard: Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes) — đối chiếu hiện diện/vắng của Boolean HTML và phân biệt với thuộc tính dạng keyword.
- [HTML Standard: Reflection và input](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes) — tra quan hệ content attribute/IDL property; xem thêm [giá trị của input](https://html.spec.whatwg.org/multipage/input.html#dom-input-value) khi xử lý bản nhập hiện hành.
- [HTML Standard, Edition for Web Developers: hidden](https://html.spec.whatwg.org/dev/interaction.html#the-hidden-attribute) — tra trạng thái ẩn và giới hạn của mô hình có/vắng đơn giản trong ví dụ.
- [WAI-ARIA 1.2: aria-expanded](https://www.w3.org/TR/wai-aria-1.2/#aria-expanded) — tra ngữ nghĩa mở/đóng và quan hệ với phần nội dung do điều khiển quản lý.
