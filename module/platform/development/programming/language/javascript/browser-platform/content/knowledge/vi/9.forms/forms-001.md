# Đối tượng HTMLFormElement và tập hợp form.elements

> **Trọng tâm bài học:** Đọc đúng thành viên của một HTMLFormElement rồi giải mã trạng thái control theo tên, kiểu và chủ sở hữu cụ thể. **Nguyên tắc cốt lõi:** Collection sống mô tả quan hệ hiện tại, không phải snapshot dữ liệu hay danh sách chắc chắn sẽ được gửi.

## Mục tiêu học tập

- Xác định form owner của control trong và ngoài cây con của form.
- Dự đoán membership và thứ tự của collection sau khi thêm, bỏ hoặc đổi liên kết.
- Phân biệt collection sống, mảng tham chiếu và snapshot giá trị thuần.
- Giải mã đúng kết quả null, một Element hoặc RadioNodeList theo schema đã định.
- Đọc radio và checkbox theo checked mà không đồng nhất membership với dữ liệu gửi.
- Thiết kế đường cập nhật và cleanup cho cả control ngoài form thuộc cùng instance.

Một màn hình chọn bài học có thể đặt bộ lọc ở thanh công cụ, nhóm lựa chọn trong một khung và nút điều khiển ở chân trang. Nhìn bằng mắt, mọi thứ có vẻ thuộc cùng một biểu mẫu. Trong DOM, vị trí hiển thị, quan hệ cha–con và **form owner** lại là ba dữ kiện khác nhau.

Bài này xây dựng cách đọc biểu mẫu từ đúng đối tượng `HTMLFormElement`, tìm điều khiển qua `form.elements`, rồi chuyển trạng thái hiện tại thành dữ liệu riêng của ứng dụng. Phòng thử chỉ dùng lựa chọn bài học giả định, chạy cục bộ, không lưu hay gửi dữ liệu. Bạn cần biết cách chọn phần tử, đọc thuộc tính DOM và đăng ký sự kiện.

## 1. Form là một đối tượng DOM có hợp đồng riêng

Phần tử `<form>` được biểu diễn bằng `HTMLFormElement`, kế thừa khả năng của `HTMLElement`. Nó không phải một object dữ liệu mà mỗi tên trường tương ứng với một chuỗi. Nó giữ quan hệ với các điều khiển và cung cấp API cho vòng đời biểu mẫu. [MDN: HTMLFormElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement)

Lấy form bằng một định danh rõ ràng và kiểm tra kết quả trước khi truy cập:

```js
// Giả định trang có đúng một form mang id lesson-form, trong cùng document.
const form = document.getElementById("lesson-form");

if (!(form instanceof HTMLFormElement)) {
  throw new TypeError("Không tìm thấy biểu mẫu bài học đúng kiểu.");
}

const controls = form.elements;
console.log(controls.length);
```

Kiểm tra kiểu trong bài áp dụng cho phần tử của cùng một cửa sổ. Nếu nhận node từ iframe, constructor của cửa sổ hiện tại không phải một tiêu chí dùng nguyên xi cho mọi realm. Giữ phạm vi cùng document giúp bài thử tập trung vào hợp đồng biểu mẫu.

Những nhóm API cần phân biệt:

| Nhóm | Ví dụ | Câu hỏi được giải quyết |
| --- | --- | --- |
| Nhận diện đối tượng | `getElementById()`, `document.forms` | Đang thao tác form nào? |
| Thành viên | `elements`, `length` | Những điều khiển được liên kết hiện tại là gì? |
| Cấu hình HTML | `method`, `action`, `autocomplete` | Biểu mẫu được cấu hình ra sao? |
| Kiểm tra và vòng đời | `checkValidity()`, `reportValidity()`, `reset()` | Trạng thái hợp lệ hoặc mặc định được xử lý thế nào? |
| Luồng gửi | sự kiện `submit`, `requestSubmit()` | Khi nào ứng dụng thực sự muốn gửi? |

Hai hàng cuối chỉ để nhận diện phạm vi, không cần gọi trong phòng thử. Đọc `form.elements` không tự kiểm tra nghiệp vụ, không tự lưu và không gửi biểu mẫu.

Có thể tìm form qua `document.forms.namedItem("lesson-form")`, nhưng không nên lấy `document.forms[0]` chỉ vì bản đầu của trang có một form. Một form tìm kiếm được thêm phía trước sẽ thay đổi ý nghĩa chỉ số đó. Với một view có nhiệm vụ cụ thể, tra bằng id ổn định làm lỗi thiếu markup dễ nhận ra hơn.

## 2. Thành viên được quyết định bởi form owner, không chỉ bởi tổ tiên

`form.elements` là tập hợp các **listed controls** có form owner là form đang xét, ngoại trừ `input` ở trạng thái `type="image"` theo quy tắc tương thích. Hãy xem nó như một góc nhìn về quan hệ liên kết, không phải bản viết tắt của một bộ chọn hậu duệ. [HTML Standard: elements](https://html.spec.whatwg.org/multipage/forms.html#dom-form-elements)

Một số trường hợp thường gặp:

- Điều khiển nằm trong form thường nhận form tổ tiên phù hợp làm chủ sở hữu.
- Điều khiển ở ngoài form vẫn có thể thuộc form qua thuộc tính `form="id-cua-form"`.
- Điều khiển ở trong một form nhưng chỉ rõ `form` khác không tự động thuộc form bao ngoài.
- Một điều khiển không tìm được form owner phù hợp có thể có `.form === null`.

Ví dụ sau minh họa quan hệ, chưa phải một ứng dụng cần chạy độc lập:

```html
<label for="outside-level">Mức thực hành</label>
<select id="outside-level" name="levelChoice" form="lesson-form">
  <option value="basic">Cơ bản</option>
  <option value="extended">Mở rộng</option>
</select>

<form id="lesson-form">
  <label for="inside-topic">Chủ đề</label>
  <select id="inside-topic" name="topicChoice">
    <option value="dom">DOM</option>
    <option value="events">Sự kiện</option>
  </select>
</form>
```

Cả hai select đều có trong `lessonForm.elements`; `lessonForm.querySelectorAll("select")` chỉ tìm select ở trong cây con của form. Tên biến `lessonForm` ở đây chỉ đối tượng lấy bằng id, không dựa vào biến toàn cục tự sinh từ id HTML.

Thuộc tính `form` nhận **id của phần tử form trong cùng document**, không nhận selector như `"#lesson-form"`, không nhận `name` của form và không chỉ tới form trong iframe khác. Giữ id duy nhất để quan hệ không mơ hồ. Không lồng các phần tử `<form>` để diễn tả form con; HTML đó không hợp lệ và kết quả parser có thể khác cây bạn đang tưởng tượng. [MDN: thuộc tính form](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/form)

### Một fieldset ở ngoài không chuyển quyền sở hữu cho mọi con

`form` không phải thuộc tính được kế thừa từ `fieldset` xuống các điều khiển bên trong. Nếu đặt một fieldset ngoài form và muốn cả nhóm thuộc form, phải gán liên kết phù hợp cho từng điều khiển, hoặc tổ chức chúng trong chính form. Đừng thấy fieldset xuất hiện trong `elements` rồi kết luận các input con cũng đã liên kết. Kiểm tra `.form` trên đúng input đang cần đọc.

### Liên kết form không tạo thêm đường bubble

Một select ngoài form có `form="lesson-form"` được liệt kê trong `form.elements`, nhưng sự kiện `change` của nó vẫn đi theo cây DOM. Nó không bubble qua phần tử form chỉ vì hai đối tượng có quan hệ owner.

Vì vậy, mã chỉ nghe `change` trên form có thể bỏ lỡ thay đổi của select ngoài. Phòng thử sẽ đăng ký thêm listener trực tiếp trên select đó. Nếu ứng dụng có nhiều điều khiển ngoài, hãy thiết kế vùng nghe và quyền sở hữu có chủ đích; không tự mở rộng thành một listener toàn document đọc mọi biểu mẫu.

## 3. Collection sống, thứ tự cây và điều kiện đếm

Giá trị trả về là `HTMLFormControlsCollection`. Nó có `length`, `item(index)` và `namedItem(name)`, không phải Array. Collection cập nhật khi quan hệ thành viên thay đổi; thứ tự là thứ tự cây DOM, không phải thứ tự tab hay thứ tự trình bày bằng CSS. [MDN: HTMLFormElement.elements](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/elements)

Bảng sau dùng để đọc đúng số lượng:

| Trường hợp | Có thể ở trong elements? | Không nên suy ra |
| --- | --- | --- |
| `input`, trừ `type="image"` | Có, khi thuộc form | Mỗi input đều đang có giá trị cần dùng |
| `select`, `textarea`, `button` | Có, khi thuộc form | Chỉ có điều khiển nhập văn bản mới được đếm |
| `fieldset`, `output`, `object` | Có theo loại và owner | Mỗi phần tử tương ứng một cặp dữ liệu gửi |
| Form-associated custom element | Có theo cơ chế liên kết của nó | Mọi custom element đều tự trở thành control |
| Control không có name | Vẫn có thể có | Không có name nghĩa là không tồn tại trong collection |
| Control đang disabled | Vẫn có thể có | Disabled làm phần tử biến mất khỏi form |
| `label`, `legend`, `div`, `option` | Không là các thành viên riêng theo cách này | Đếm mọi hậu duệ HTML là đếm controls |

`fieldset` và input con đều được tính nếu cả hai cùng thuộc form. Đó không phải lỗi đếm trùng: chúng là hai đối tượng khác nhau trong collection. `option` được quản lý qua select và tập options của select, không thành một mục riêng trong `form.elements`.

`form.length` phản ánh số phần tử mà collection đại diện. Đây là số control, không phải số câu hỏi, số mục được chọn hay số trường hợp lệ. Đừng dùng nó làm thước đo người học đã hoàn thành bao nhiêu nội dung.

### Giữ collection không đóng băng thành viên

```js
// Dùng trong trang đã có form hợp lệ và không có tên control xung đột API.
const liveControls = form.elements;
const membersAtStart = Array.from(liveControls);

// Một đoạn mã khác thêm hoặc chuyển owner của control ở đây.
console.log(liveControls.length);   // Đọc thành viên hiện tại.
console.log(membersAtStart.length); // Độ dài mảng lúc Array.from chạy.
```

`membersAtStart` là ảnh chụp **danh sách tham chiếu**, không phải ảnh chụp mọi giá trị. Input trong mảng vẫn là node cũ; nếu `.checked` của node đổi, đọc lại qua tham chiếu vẫn thấy trạng thái mới. Muốn giữ lịch sử dữ liệu, hãy sao chép các giá trị cần thiết thành chuỗi, boolean hoặc object dữ liệu riêng.

Khi vừa lặp vừa xóa phần tử, tránh dùng chỉ số tăng dần trên collection sống. Sau một lần xóa, phần tử kế tiếp có thể chuyển vào chỉ số vừa đi qua. Chụp `Array.from(form.elements)` trước, rồi chỉ xử lý đúng các thành viên được giao. Mảng chụp cũng không cho phép xóa tùy ý mọi control; phạm vi thao tác vẫn là quyết định của ứng dụng.

## 4. Tìm theo tên phải kiểm tra cả số lượng lẫn kiểu

`namedItem()` xét `name` **hoặc** `id`. Kết quả có thể là một Element, một `RadioNodeList` khi nhiều phần tử khớp, hoặc `null`. Nhiều phần tử khớp không nhất thiết là radio. [MDN: HTMLFormControlsCollection.namedItem](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormControlsCollection/namedItem)

Một hợp đồng markup tốt nêu rõ:

- Tên nào phải khớp đúng một select.
- Tên nào cố ý dùng chung cho nhóm radio.
- Tên nào cố ý dùng chung cho checkbox nhiều lựa chọn.
- Tên nào có thể vắng mặt vì một vùng động chưa được tạo.

Đừng viết `form.elements.namedItem("topicChoice").value` rồi để một lỗi null hoặc một tên trùng bất ngờ quyết định giao diện. Kiểm tra sớm để lỗi nói về cấu trúc đang sai:

```js
function requireSelect(controls, name, owner) {
  const found = controls.namedItem(name);

  if (!(found instanceof HTMLSelectElement) ||
      found.form !== owner || found.name !== name) {
    throw new TypeError(`Cần đúng một select tên ${name} của form.`);
  }

  return found;
}
```

Ví dụ giả định các node cùng realm. Điều kiện `.name === name` không thừa: một id vô tình trùng chuỗi tìm kiếm không nên được chấp nhận như trường nghiệp vụ đúng hợp đồng. Kết quả nhiều node cũng bị từ chối vì nó không phải `HTMLSelectElement`.

### RadioNodeList.value không phải phép gom mọi value

Với một nhóm radio đúng cấu trúc, `.value` trên `RadioNodeList` đọc giá trị của radio đang checked; khi không có radio checked thì trả chuỗi rỗng. Với một danh sách chỉ chứa checkbox, `.value` đó không phải mảng những checkbox được chọn. Muốn đọc checkbox, phải xét `.checked` của từng input rồi lấy `.value`. [MDN: RadioNodeList.value](https://developer.mozilla.org/en-US/docs/Web/API/RadioNodeList/value)

Tên lặp cho radio hoặc checkbox là chủ đích hợp lệ. **Id vẫn phải duy nhất.** Một radio đứng một mình có thể làm `namedItem()` trả chính input đó thay vì `RadioNodeList`; nếu thư viện cho phép số lượng động, cần chuẩn hóa hai hình dạng trước khi xử lý.

```js
function findMembers(controls, name) {
  const found = controls.namedItem(name);
  if (found === null) return [];
  return found instanceof RadioNodeList ? Array.from(found) : [found];
}
```

Sau chuẩn hóa, vẫn cần kiểm tra thành viên có đúng `HTMLInputElement`, đúng `type`, `name` và owner mong đợi. Không nên âm thầm lọc bỏ phần tử sai cấu trúc rồi hiển thị một kết quả trông như hợp lệ.

### Từ quan hệ liên kết tới lần đọc có trách nhiệm

Sơ đồ mô tả inspector trong bài, không phải thuật toán gửi form. Một lần đọc thành công chụp các giá trị cần dùng; sai schema được báo riêng thay vì biến thành chuỗi rỗng.

```mermaid
flowchart TD
    A["Chọn đúng HTMLFormElement của instance"] --> B["Giữ collection sống và mảng tham chiếu lúc mount"]
    B --> C["Control đổi trạng thái hoặc mã đổi owner / membership"]
    C --> D["Handler có phạm vi yêu cầu render"]
    D --> E{"Instance còn sống?"}
    E -->|Không| X["Không đọc hoặc render từ phiên đã gỡ"]
    E -->|Có| F["Chụp thành viên hiện tại để kiểm kê"]
    F --> G["Tra tên và kiểm tra hình dạng, kiểu, name, owner"]
    G --> H{"Schema đúng?"}
    H -->|Không| I["Báo lỗi cấu trúc, không công bố model mới"]
    H -->|Có| J["Đọc value / checked thành model thuần"]
    J --> K["Thay bảng và snapshot bằng văn bản"]
    L["Chủ sở hữu dispose"] --> M["Đặt disposed, abort listener và khóa control được giao"]
    M --> X
```

## 5. Ví dụ hoàn chỉnh: kiểm kê biểu mẫu chọn bài học

Tạo một file `form-elements-lab.html` với toàn bộ mã dưới đây. Mở bằng trình duyệt hiện đại. Mẫu không tải thư viện, không dùng Fetch, storage hoặc Clipboard và không gọi API gửi biểu mẫu. Chỉ dùng các lựa chọn giả đã có sẵn.

### Dữ kiện của phòng thử

- Một select mức thực hành nằm **trước và ngoài** form, liên kết bằng thuộc tính `form`.
- Bên trong có một select chủ đề, hai fieldset, hai radio, hai checkbox, một input danh mục chỉ đọc và một output.
- Tất cả nút lệnh nằm ngoài form, không có thuộc tính `form`, và đều là `type="button"`.
- Ban đầu có **10 control** trong collection. Input danh mục disabled vẫn được tính; hai fieldset và output cũng được tính.
- Có thể thêm đúng một checkbox động, đổi owner của select ngoài hoặc bật/tắt disabled của input danh mục.
- Mảng chụp danh sách lúc mount luôn có 10 tham chiếu, còn collection hiện tại thay đổi theo owner và phần tử động.

### Hợp đồng đầu vào và đầu ra

Đầu vào là chính cây HTML và các mã cố định của mẫu; không có nguồn dữ liệu bên ngoài. Đầu ra gồm bảng thành viên theo thứ tự cây, snapshot JSON hiện tại, số đếm collection so với mảng lúc mount và thông báo trạng thái. Ở lần đầu, các trường chính phải là topic=dom, level=basic, mode=read, aids chứa notes, catalog có value=v1 và disabled=true, extraTag=null. Không được diễn giải bảng này thành payload gửi máy chủ.

Hai nhánh biên có thể thử riêng: khi select ngoài tách owner, level phải trở thành null nhưng phần tử vẫn tồn tại; khi thêm checkbox rồi tách select ngoài, số đếm lại bằng 10 nhưng membership khác ban đầu. Nhánh lỗi cấu trúc ở bài thực hành dùng fixture riêng: render báo lỗi rõ ràng và không xuất bản một model giả trông như hợp lệ; bảng/snapshot cũ nếu còn phải được hiểu là lần đọc thành công trước đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử form.elements</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 64rem; margin: 2rem auto; padding: 0 1rem; }
    fieldset, .outside, .commands { margin-block: 1rem; padding: 1rem; border: 1px solid #777; }
    label { display: block; margin-block: .6rem; }
    button, select, input { font: inherit; }
    button { margin: .25rem; padding: .45rem .65rem; }
    :focus-visible { outline: 3px solid #125bc0; outline-offset: 3px; }
    table { border-collapse: collapse; width: 100%; }
    th, td { border: 1px solid #777; padding: .4rem; text-align: left; }
    .table-wrap { overflow-x: auto; }
    pre { padding: 1rem; background: #f1f3f6; white-space: pre-wrap; overflow-wrap: anywhere; }
    output { font-weight: 700; }
  </style>
</head>
<body>
  <h1>Kiểm kê biểu mẫu chọn bài học</h1>
  <p>Chỉ có dữ liệu mẫu. Không nhập thông tin cá nhân. Không có thao tác gửi.</p>

  <div class="outside">
    <label for="outside-level">Mức thực hành, nằm ngoài form</label>
    <select id="outside-level" name="levelChoice" form="lesson-form">
      <option value="basic">Cơ bản</option>
      <option value="extended">Mở rộng</option>
    </select>
  </div>

  <form id="lesson-form" aria-describedby="form-help">
    <p id="form-help">Thay lựa chọn hoặc dùng các nút phòng thử bên dưới.</p>
    <label for="topic-choice">Chủ đề</label>
    <select id="topic-choice" name="topicChoice">
      <option value="dom">DOM</option>
      <option value="events">Sự kiện</option>
    </select>

    <fieldset id="mode-group">
      <legend>Cách học</legend>
      <label><input id="mode-read" type="radio" name="studyMode" value="read" checked> Đọc</label>
      <label><input id="mode-build" type="radio" name="studyMode" value="build"> Thực hành</label>
    </fieldset>

    <fieldset id="aids-group">
      <legend>Hỗ trợ học</legend>
      <label><input id="aid-notes" type="checkbox" name="studyAid" value="notes" checked> Ghi chú mẫu</label>
      <label><input id="aid-quiz" type="checkbox" name="studyAid" value="quiz"> Câu hỏi mẫu</label>
    </fieldset>

    <label for="catalog-version">Phiên bản danh mục, chỉ đọc</label>
    <input id="catalog-version" name="catalogVersion" value="v1" readonly disabled>
    <div id="dynamic-slot"></div>
    <p>Số control hiện tại: <output id="control-count" name="controlCount">10</output></p>
  </form>

  <div class="commands" aria-label="Lệnh phòng thử">
    <button id="inspect" type="button">Đọc lại snapshot</button>
    <button id="add-extra" type="button">Thêm checkbox động</button>
    <button id="remove-extra" type="button" disabled>Bỏ checkbox động</button>
    <button id="toggle-owner" type="button">Tách select ngoài khỏi form</button>
    <button id="toggle-disabled" type="button">Đổi disabled của danh mục</button>
    <button id="dispose" type="button">Gỡ inspector</button>
  </div>

  <p id="status" role="status"></p>
  <p id="membership"></p>
  <h2>Thành viên hiện tại, theo thứ tự cây</h2>
  <div class="table-wrap">
    <table>
      <caption>Kiểm kê control, không phải dữ liệu gửi</caption>
      <thead>
        <tr><th scope="col">Vị trí</th><th scope="col">Tag</th><th scope="col">Id</th><th scope="col">Name</th><th scope="col">Đang disabled</th></tr>
      </thead>
      <tbody id="inventory"></tbody>
    </table>
  </div>
  <h2>Dữ liệu đọc ngay trong lượt</h2>
  <pre id="snapshot"></pre>

  <script>
    (() => {
      "use strict";
      const form = document.getElementById("lesson-form");
      if (!(form instanceof HTMLFormElement)) {
        throw new TypeError("Thiếu lesson-form đúng kiểu.");
      }

      const controls = form.elements;
      const membersAtMount = Array.from(controls);
      const external = document.getElementById("outside-level");
      const catalog = document.getElementById("catalog-version");
      const slot = document.getElementById("dynamic-slot");
      const count = document.getElementById("control-count");
      const inventory = document.getElementById("inventory");
      const snapshot = document.getElementById("snapshot");
      const membership = document.getElementById("membership");
      const status = document.getElementById("status");
      const inspect = document.getElementById("inspect");
      const add = document.getElementById("add-extra");
      const remove = document.getElementById("remove-extra");
      const owner = document.getElementById("toggle-owner");
      const disabled = document.getElementById("toggle-disabled");
      const dispose = document.getElementById("dispose");
      const controller = new AbortController();
      let disposed = false;
      let extraRow = null;

      function listen(target, type, callback) {
        target.addEventListener(type, callback, { signal: controller.signal });
      }

      function members(name) {
        const found = controls.namedItem(name);
        if (found === null) return [];
        return found instanceof RadioNodeList ? Array.from(found) : [found];
      }

      function inputGroup(name, type) {
        const found = members(name);
        if (found.length === 0 || found.some(node =>
          !(node instanceof HTMLInputElement) ||
          node.type !== type || node.name !== name || node.form !== form
        )) {
          throw new TypeError(`Nhóm ${name} không đúng cấu trúc ${type}.`);
        }
        return found;
      }

      function selectValue(name, optional = false) {
        const found = controls.namedItem(name);
        if (found === null && optional) return null;
        if (!(found instanceof HTMLSelectElement) ||
            found.name !== name || found.form !== form) {
          throw new TypeError(`Cần đúng một select ${name} của form.`);
        }
        return found.value;
      }

      function readModel() {
        const selectedMode = inputGroup("studyMode", "radio").find(node => node.checked);
        const selectedAids = inputGroup("studyAid", "checkbox")
          .filter(node => node.checked).map(node => node.value);
        const version = controls.namedItem("catalogVersion");
        if (!(version instanceof HTMLInputElement) ||
            version.name !== "catalogVersion" || version.form !== form) {
          throw new TypeError("Trường phiên bản không đúng cấu trúc.");
        }
        const extra = members("practiceTag");
        if (extra.length > 1 || extra.some(node =>
          !(node instanceof HTMLInputElement) || node.type !== "checkbox" ||
          node.name !== "practiceTag" || node.form !== form
        )) {
          throw new TypeError("Checkbox động không đúng cấu trúc.");
        }
        return {
          topic: selectValue("topicChoice"),
          level: selectValue("levelChoice", true),
          mode: selectedMode ? selectedMode.value : null,
          aids: selectedAids,
          catalog: { value: version.value, disabled: version.disabled },
          extraTag: extra.length === 1 && extra[0].checked ? extra[0].value : null
        };
      }

      function render(message) {
        if (disposed) return;
        try {
          const currentMembers = Array.from(controls);
          const model = readModel();
          count.value = String(currentMembers.length);
          const fragment = document.createDocumentFragment();
          currentMembers.forEach((node, index) => {
            const row = document.createElement("tr");
            const cells = [
              String(index), node.localName, node.id || "—",
              node.getAttribute("name") || "—",
              node.matches(":disabled") ? "có" : "không"
            ];
            cells.forEach(text => {
              const cell = document.createElement("td");
              cell.textContent = text;
              row.append(cell);
            });
            fragment.append(row);
          });
          inventory.replaceChildren(fragment);
          snapshot.textContent = JSON.stringify(model, null, 2);
          membership.textContent =
            `Collection hiện tại: ${controls.length}; ` +
            `mảng tham chiếu lúc mount: ${membersAtMount.length}; ` +
            `owner select ngoài: ${external.form === form ? "lesson-form" : "null"}.`;
          owner.textContent = external.form === form
            ? "Tách select ngoài khỏi form" : "Gắn select ngoài vào form";
          add.disabled = extraRow !== null;
          remove.disabled = extraRow === null;
          status.textContent = message;
        } catch (error) {
          status.textContent = error instanceof Error ? error.message : "Không đọc được biểu mẫu.";
        }
      }

      listen(form, "submit", event => {
        event.preventDefault();
        status.textContent = "Phòng thử không gửi biểu mẫu.";
      });
      listen(form, "change", () => render("Đã đọc trạng thái hiện tại trong form."));
      // Quan hệ form owner không làm change của select ngoài bubble qua form.
      listen(external, "change", () => render("Đã đọc thay đổi của select ngoài."));
      listen(inspect, "click", () => render("Đã đọc lại, không lưu hay gửi dữ liệu."));

      listen(add, "click", () => {
        if (disposed || extraRow !== null) return;
        const label = document.createElement("label");
        const input = document.createElement("input");
        input.id = "practice-tag";
        input.type = "checkbox";
        input.name = "practiceTag";
        input.value = "lab";
        input.checked = true;
        label.append(input, document.createTextNode(" Nhãn thực hành động"));
        slot.append(label);
        extraRow = label;
        render("Đã thêm một control; collection sống cập nhật ngay.");
      });

      listen(remove, "click", () => {
        if (disposed || extraRow === null) return;
        extraRow.remove();
        extraRow = null;
        render("Đã bỏ control động, không thay danh sách lúc mount.");
      });

      listen(owner, "click", () => {
        if (disposed) return;
        external.setAttribute("form", external.form === form ? "missing-form" : "lesson-form");
        render("Đã đổi liên kết, không di chuyển select trong DOM.");
      });

      listen(disabled, "click", () => {
        if (disposed) return;
        catalog.disabled = !catalog.disabled;
        render("Đã đổi disabled; số control không đổi.");
      });

      listen(dispose, "click", () => {
        if (disposed) return;
        disposed = true;
        controller.abort();
        // Khóa control mẫu; không còn đường nhập/gửi từ phòng thử đã gỡ.
        for (const node of Array.from(controls)) {
          if (node instanceof HTMLInputElement ||
              node instanceof HTMLSelectElement ||
              node instanceof HTMLTextAreaElement ||
              node instanceof HTMLButtonElement ||
              node instanceof HTMLFieldSetElement) {
            node.disabled = true;
          }
        }
        external.disabled = true; // Cả khi nó đã tách khỏi form.
        [inspect, add, remove, owner, disabled, dispose].forEach(button => {
          button.disabled = true;
        });
        status.textContent = "Inspector đã gỡ, control mẫu đã khóa. Bảng và snapshot là lần đọc trước khi gỡ.";
      });

      render("Sẵn sàng: có 10 control liên kết với form.");
    })();
  </script>
</body>
</html>
```

### Cách kiểm tra đầu ra, từng ca độc lập

Tải lại trang trước mỗi hàng nếu hàng không nói rõ bước tiếp theo. Không cộng dồn checkbox động hoặc trạng thái tách owner giữa các ca.

| Ca thử | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Ban đầu | Chưa thao tác | Collection 10, mảng lúc mount 10; hàng đầu là select ngoài; `topic: "dom"`, `level: "basic"`, `mode: "read"`, `aids: ["notes"]` |
| Đọc nhóm | Chọn Thực hành, chọn thêm Câu hỏi mẫu | Mode thành `build`; aids có `notes`, `quiz`; collection vẫn 10 |
| Live membership | Thêm checkbox động rồi bỏ | Số hiện tại 10 → 11 → 10; mảng lúc mount vẫn 10; extraTag lần lượt null → lab → null |
| Disabled | Đổi disabled của danh mục | Boolean trong snapshot đổi; phiên bản vẫn `v1`, collection vẫn 10 |
| Owner độc lập vị trí | Tách select ngoài | Collection còn 9, level null; select vẫn hiện ngoài form, `.form` không còn là form mẫu |
| Control ngoài đổi | Khi còn gắn, chọn Mở rộng | Level thành `extended` nhờ listener trực tiếp trên select ngoài |
| Gắn lại | Tách, chọn Mở rộng rồi gắn lại | Collection trở lại 10 và level là `extended`; không có thao tác phát lại lịch sử |
| Hai biến cùng thay | Thêm checkbox động rồi tách select ngoài | Collection là 10, nhưng danh sách id khác ban đầu; chỉ so số lượng không đủ chứng minh đúng thành viên |
| Gỡ | Tách select ngoài, thêm checkbox động rồi Gỡ inspector | Cả select ngoài lẫn các control hiện tại đều bị khóa; nút lệnh bị khóa; bảng/snapshot giữ lần đọc cuối, trạng thái báo đã gỡ |

Ca hai biến cùng thay là điểm quan trọng: một phần tử vào và một phần tử ra có thể triệt tiêu về số đếm. Muốn chứng minh membership, kiểm tra danh sách id và `.form`, không chỉ `length`.

### Các quyết định trong thiết kế

**Đếm control khác với đọc model.** Bảng inventory duyệt tất cả thành viên, kể cả fieldset và output. `readModel()` chỉ đọc các trường nghiệp vụ đã định nghĩa. Không có vòng lặp chung lấy `.value` của mọi phần tử rồi coi đó là dữ liệu ứng dụng.

**Tên là hợp đồng, không phải phỏng đoán.** Select bắt buộc phải có đúng một đối tượng phù hợp. Hai nhóm input được kiểm tra kiểu, tên và owner. Trường ngoài là tùy chọn có chủ đích vì chính phòng thử cho phép tách owner; các trường cốt lõi không bị biến thành tùy chọn chỉ để che lỗi.

**Mỗi thay đổi do script có một lần render rõ ràng.** Gán `.disabled`, tạo checkbox hay đổi thuộc tính `form` không được coi như chắc chắn sẽ phát một sự kiện người dùng cho ứng dụng nghe. Handler sở hữu thay đổi tự yêu cầu render ngay sau thao tác.

**Dùng textContent cho thông tin dạng chữ.** Bảng được tạo từ các cell và snapshot là chuỗi JSON. Không cần ghép HTML từ dữ liệu control, kể cả dữ liệu hiện tại chỉ là mẫu.

**Cleanup gồm cả phần tử đã tách khỏi collection.** Nếu chỉ duyệt collection lúc gỡ, select ngoài đang có `.form === null` sẽ bị bỏ sót. Biến `external` là tham chiếu thuộc quyền sở hữu của phòng thử, nên vẫn phải được khóa riêng. Trong một sản phẩm khác, bạn có thể chỉ gỡ listener mà không khóa input; ở đây khóa giúp báo rõ phòng thử đã kết thúc và không còn thao tác nhập/gửi.

**Không duy trì lịch sử dài.** Mỗi render thay nội dung bảng và snapshot. Không xếp timer, không giữ Event và không thêm một bản sao DOM cho mỗi lần đổi lựa chọn. Collection sống không đồng nghĩa ứng dụng tự tích lũy lịch sử.

## 6. Từ collection sang dữ liệu: chọn đúng câu hỏi

Một form có ít nhất ba lớp cần tách:

1. **Cấu trúc liên kết:** control nào thuộc form hiện tại?
2. **Trạng thái điều khiển:** checked, selected, disabled hoặc value hiện tại là gì?
3. **Quy tắc nghiệp vụ hoặc dữ liệu vận chuyển:** ứng dụng chấp nhận và dùng phần nào?

`elements` chủ yếu giải quyết lớp đầu. Nó cho phép đi tới lớp thứ hai, nhưng không quyết định lớp thứ ba. Input disabled trong demo vẫn được đọc để chứng minh API, không mang ý nghĩa “trường disabled sẽ được gửi”. Fieldset và output có trong bảng cũng không biến thành cặp dữ liệu gửi thông thường.

Nếu cần tạo dữ liệu biểu mẫu để vận chuyển, `FormData` có hợp đồng riêng về các entry. Không thay hợp đồng ấy bằng `Array.from(form.elements).map(node => [node.name, node.value])`: phép map đó không xử lý đúng nhóm chọn, phần tử không mang dữ liệu gửi, điều khiển disabled, tên lặp hoặc submitter. Bài này không cần xây payload hay gọi mạng. [HTML Standard: constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list)

Tương tự, `.value` thường là chuỗi không có nghĩa đã được ứng dụng kiểm tra. Với một select tự chứa, có thể kiểm tra giá trị nằm trong tập mã cho phép trước khi ra quyết định. Nếu dữ liệu sau này đi tới máy chủ, phía nhận vẫn phải kiểm tra theo quyền và quy tắc của nó; không xem DOM của trình duyệt là một nguồn xác nhận tin cậy.

### Đọc snapshot ngay trước quyết định cần nó

Một tham chiếu đúng lúc mount không bảo đảm còn đúng owner ở thời điểm sau. Nếu control được chuyển form hoặc thay bằng node mới, cần xác định ứng dụng đang muốn:

- Xử lý đúng node của phiên cũ, rồi từ chối khi phiên kết thúc; hay
- Đọc các control hiện tại của form theo một hợp đồng markup đã biết.

Phòng thử dùng cách thứ hai khi người dùng bấm Đọc lại. Nó không gọi lại một selector toàn trang để lấy nhầm trường từ form khác. Nếu mở rộng thành thao tác bất đồng bộ, hãy đọc các giá trị thuần cần dùng trước khi chờ và chỉ công bố kết quả khi phiên sở hữu vẫn còn hiệu lực. Không giữ collection sống như một “bản yêu cầu” rồi đọc nó ở thời điểm bất kỳ sau `await` mà không chấp nhận rằng thành viên hoặc giá trị có thể đã đổi.

## 7. Giữ API và tên nghiệp vụ không va chạm

Truy cập tắt như `form.topicChoice` khó phân biệt trường nghiệp vụ với API của form. Một control có name trùng thuộc tính chuẩn có thể che thuộc tính đó trên instance; ngay cả `elements` cũng có thể bị che bởi một control đặt tên tương ứng. Đây là lý do kiểm soát schema tên trường, không phải lý do suy rằng gọi `namedItem()` luôn tự chữa được mọi markup sai. [MDN: issues with naming elements](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement#issues_with_naming_elements)

Trong dự án:

- Đặt tên mô tả nghiệp vụ như `topicChoice`, `studyMode`, `catalogVersion`.
- Không dùng tên API của form cho control; kiểm tra cả id khi thiết kế quy ước.
- Không chọn tên số như `"0"` để rồi phải đoán đang tra chỉ số hay tên.
- Tìm qua `form.elements.namedItem()` và xác minh hình dạng trả về.
- Xem việc đổi name, id, owner hoặc số lượng trường cùng tên là thay đổi hợp đồng.

`name` và `id` có thể giống nhau ở một input đơn nhưng không làm hai thuộc tính có cùng trách nhiệm. Id dùng liên kết label và định danh trong document; name biểu diễn tên trường và có thể dùng chung có chủ đích. Hai checkbox cùng name không cần hai input cùng id.

Khi ghép nhiều instance của cùng một thành phần, sinh id khác nhau cho từng form và label. Các trường có thể cùng name giữa những form khác nhau vì việc tìm kiếm đã bắt đầu từ form cụ thể; không tra một nhóm bằng `document.querySelectorAll('[name="studyMode"]')` rồi vô tình gộp cả trang.

## 8. Chẩn đoán bằng quan hệ và đầu ra quan sát được

Khi kết quả không như dự đoán, đi theo thứ tự sau thay vì sửa selector cho tới khi thấy chuỗi mong muốn:

1. Form đã lấy có đúng id và đúng kiểu không?
2. Trên chính control, `.form` đang trỏ đâu?
3. Control có thuộc loại được collection liệt kê không?
4. `namedItem()` trả null, một node hay một danh sách?
5. Name có bị trùng với id khác hoặc tên API không?
6. Bạn đang cần thành viên, trạng thái chọn hay dữ liệu gửi?
7. Thành viên có đổi trong lúc lặp, sau khi chụp mảng hoặc sau khi chờ không?
8. Nếu control ngoài form đổi, listener thực tế đang nghe ở vị trí DOM nào?

Ví dụ lỗi “số trường không tăng” có nhiều nguyên nhân: phần tử mới có thể là `div`, input mới có thể liên kết sang form khác, hoặc một control khác vừa bị tách. Một lần `console.log(form.elements.length)` không phân biệt được các nguyên nhân đó. Bảng kiểm kê id/owner ở đúng thời điểm đáng giá hơn một kết luận từ bố cục nhìn thấy.

Với các phép thử DOM thực, có thể đặt assertion trong bản sao của trang học tập. Đọc collection thật để xác nhận form association và thứ tự, thay vì một mock chỉ trả mảng do chính bạn dựng. Mock hợp lý để kiểm tra helper giải mã một node hoặc danh sách, nhưng không chứng minh trình duyệt đã thực hiện đúng liên kết `form`, implicit submission hoặc hành vi trợ năng. Phân biệt rõ hai loại bằng chứng khi ghi kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng querySelectorAll trên form rồi cho rằng đã đủ control | Bộ chọn hậu duệ bỏ select ngoài có cùng owner; dữ liệu thiếu dù bố cục nhìn đúng | Đọc form.elements, đối chiếu .form và id của từng thành viên |
| Chỉ nghe change trên form nhưng select ngoài không cập nhật | Form association không đổi đường bubble của DOM | Gắn listener trực tiếp lên control ngoài hoặc vùng sở hữu hẹp có chủ đích, cùng đường cleanup |
| Thấy disabled mà giảm số control | Nhầm điều kiện tạo dữ liệu gửi với membership; inventory bị tính sai | Giữ control trong kiểm kê, đọc disabled riêng và dùng hợp đồng entry list khi cần gửi |
| Luôn đọc namedItem(name).value như một chuỗi hợp lệ | null, Element và RadioNodeList là ba hình dạng khác nhau; sai schema dễ bị che | Kiểm tra kiểu, name và owner; từ chối nhiều select nếu hợp đồng chỉ cho một |
| Lấy RadioNodeList.value làm danh sách checkbox | Thuộc tính đó tìm radio checked, không gom checkbox | Chuẩn hóa thành mảng, kiểm tra loại input rồi filter checked và map value |
| Xóa control trong vòng lặp tăng chỉ số trên collection sống | Thành viên dồn vị trí khiến phần tử kế tiếp bị bỏ qua | Chụp Array.from trước thao tác, chỉ xóa node thuộc quyền của instance |
| Coi Array.from(elements) là lịch sử giá trị | Mảng giữ node, không sao chép checked/value; lần đọc sau thấy trạng thái mới | Chụp riêng chuỗi, boolean hoặc object dữ liệu khi cần snapshot |
| Dùng tên control trùng API hoặc truy cập tắt không có quy ước | Thuộc tính có tên có thể che API, khiến đường đọc không còn đúng đối tượng mong đợi | Kiểm tra name/id khi thiết kế markup, dùng tên nghiệp vụ rõ và kiểm chứng schema trước khi chạy |

## Bài thực hành

Mỗi bài dùng một bản mới của demo hoặc một fixture riêng. Chỉ dùng dữ liệu mẫu trong mã; không thử trên biểu mẫu tài khoản, thanh toán hay nội dung riêng tư của trang khác.

### Bài 1. Dự đoán membership, không chỉ đếm

Ban đầu collection có 10 thành viên như bảng đã nêu. Thêm checkbox động, tách select ngoài rồi bật input danh mục đang disabled. Hãy ghi ba số đếm theo thứ tự, liệt kê phần tử mới và phần tử mất đi so với lúc mount. Giải thích vì sao mảng `membersAtMount` vẫn có 10 phần tử và vì sao điều đó không nói mọi value đã đóng băng.

Đầu ra cần có là bảng ba bước với danh sách thay đổi, không chỉ một ảnh chụp số 10 cuối cùng. Kiểm tra bằng inventory trong demo rồi đối chiếu owner của select ngoài.

### Bài 2. Cùng name không đồng nghĩa cùng cách đọc

Dùng hai radio `studyMode` và hai checkbox `studyAid` ban đầu. Chọn Thực hành, chọn cả hai hỗ trợ, rồi viết hai hàm trả về lần lượt một mã mode và một mảng mã aids. Hàm phải xử lý rõ khi không có radio được chọn và không dùng `RadioNodeList.value` làm mảng checkbox.

Trong một fixture khác, chỉ để một radio trong nhóm. Chuẩn hóa kết quả tra tên để cùng hợp đồng đọc vẫn hoạt động; không giả định kết quả luôn có `.forEach()`.

### Bài 3. Sửa bố cục mà không đổi quyền sở hữu ngoài ý muốn

Đưa fieldset hỗ trợ ra ngoài form trong một bản sao. Chỉ thêm `form="lesson-form"` vào fieldset trước, ghi điều gì xảy ra với hai checkbox con. Sau đó sửa liên kết đúng cho từng checkbox và cập nhật nơi đăng ký `change` có phạm vi.

Đầu ra phải chứng minh cả `.form` và snapshot aids đúng sau khi người dùng đổi checkbox. Chỉ khôi phục số đếm mà không khôi phục phản hồi thay đổi chưa đạt yêu cầu. Không dùng listener toàn document để né quyết định quyền sở hữu.

### Bài 4. Thiết kế helper từ chối markup sai

Tạo một fixture với hai select cùng name `topicChoice`, một fixture thiếu select và một fixture chỉ có input text mang id `topicChoice` nhưng name khác. Viết helper đọc đúng một select theo name/owner và từ chối cả ba fixture sai bằng thông báo có nghĩa.

Với fixture hợp lệ, helper trả về giá trị select. Không sửa lỗi bằng lấy phần tử đầu tiên mọi lúc hoặc trả chuỗi rỗng cho mọi lỗi, vì hai cách đó làm sai cấu trúc trông như một lựa chọn chưa nhập.

### Bài 5. Gỡ một instance có control ngoài đã tách

Tách select ngoài, thêm checkbox động rồi gỡ inspector. Chứng minh listener đã được thu hồi bằng cách đối chiếu nhóm đăng ký trong mã, kiểm tra nút/control được khóa và không còn render sau khi gỡ. Nếu viết lại bản có thể mở lại, mỗi lần mở phải có controller và trạng thái phiên mới; không dùng lại signal đã abort.

Không lấy một lần click không tác dụng làm bằng chứng duy nhất rằng listener đã biến mất: control disabled hoặc cờ disposed cũng có thể che một lỗi gỡ listener. Nêu chính đường thu hồi đăng ký và những tham chiếu ngoài collection mà instance vẫn sở hữu.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1. Dự đoán membership, không chỉ đếm

| Bước trong chuỗi đã cho | Collection hiện tại | So với danh sách lúc mount |
| --- | --- | --- |
| Thêm checkbox động | 11 | Thêm input practice-tag |
| Tách select ngoài | 10 | Có practice-tag, mất outside-level |
| Bật lại input danh mục | 10 | Membership như bước trước, chỉ disabled đổi |

Mảng membersAtMount vẫn có 10 tham chiếu vì nó là Array đã tạo, không phải một view sống. Nó vẫn chứa select ngoài cũ dù select đã rời collection; đọc checked hoặc value qua node trong mảng vẫn là đọc hiện trạng của node đó. Muốn giữ lịch sử, lưu giá trị thuần ở đúng thời điểm, không chỉ lưu mảng node.

### Bài 2. Cùng name không đồng nghĩa cùng cách đọc

Với các lựa chọn đã cho, kết quả là mode=build và aids=[notes, quiz] theo thứ tự cây. Một cách đọc cùng-realm có kiểm tra schema:

```js
function readInputGroup(controls, name, type, owner) {
  const found = controls.namedItem(name);
  const group = found === null ? [] :
    found instanceof RadioNodeList ? Array.from(found) : [found];
  if (group.length === 0 || group.some(node =>
    !(node instanceof HTMLInputElement) || node.name !== name ||
    node.type !== type || node.form !== owner
  )) {
    throw new TypeError('Nhóm ' + name + ' không đúng cấu trúc.');
  }
  return group;
}

function readMode(controls, owner) {
  const chosen = readInputGroup(controls, 'studyMode', 'radio', owner)
    .find(node => node.checked);
  return chosen ? chosen.value : null;
}

function readAids(controls, owner) {
  return readInputGroup(controls, 'studyAid', 'checkbox', owner)
    .filter(node => node.checked).map(node => node.value);
}
```

Không có radio checked thì readMode trả null; khác với nhóm bị thiếu, vốn là lỗi cấu trúc trong hợp đồng này. Một radio đơn được bọc thành mảng một phần tử nên vẫn đọc được. Nếu radio đơn đó checked và value=read thì đầu ra là read; nếu không checked thì null. Hai checkbox không chọn cho mảng rỗng, không phải lỗi thiếu nhóm.

### Bài 3. Sửa bố cục mà không đổi quyền sở hữu ngoài ý muốn

Khi đưa aids-group ra ngoài mà chỉ gắn form cho fieldset, fieldset vẫn là thành viên nhưng hai checkbox con không tự nhận owner đó. Trong bản mẫu mới, collection từ 10 xuống 8; inputGroup sẽ báo nhóm studyAid thiếu, thay vì snapshot giả là không chọn hỗ trợ. Sau khi đặt form=lesson-form cho từng checkbox, collection trở lại 10 và mỗi checkbox có .form bằng form mẫu.

Gắn một listener change vào chính fieldset ngoài, dùng controller của instance. Khi checked thay đổi, listener đọc lại model qua cùng render; nó không cần chuyển DOM hay phát sự kiện lại trên form. Nếu giữ handler change ở form cho các control trong form, sự kiện của fieldset ngoài không đi qua form nên không nhân đôi đường đó. Khi gỡ, abort cùng controller thu hồi cả listener ngoài; khóa fieldset và các control ngoài mà instance sở hữu nếu giữ chính sách khóa của demo. Đối chiếu cả owner, inventory và snapshot aids sau một lần đổi checkbox, không chỉ số lượng.

### Bài 4. Thiết kế helper từ chối markup sai

Đọc value chỉ sau khi xác minh đúng một select của đúng owner và đúng name. Không dùng việc id khớp làm bằng chứng đủ về name nghiệp vụ:

```js
function readRequiredSelect(controls, name, owner) {
  const found = controls.namedItem(name);
  if (!(found instanceof HTMLSelectElement) ||
      found.name !== name || found.form !== owner) {
    throw new TypeError('Cần đúng một select tên ' + name + ' của form.');
  }
  return found.value;
}
```

Hai select khớp cho RadioNodeList nên bị từ chối; thiếu cho null nên bị từ chối; input chỉ khớp id cho sai kiểu và sai name nên cũng bị từ chối. Fixture hợp lệ có một select name=topicChoice của đúng form và value=events trả events. Mục tiêu là phân biệt lỗi cấu trúc với lựa chọn rỗng, không âm thầm sửa markup bằng cách chọn node đầu tiên.

### Bài 5. Gỡ một instance có control ngoài đã tách

Ngay trước gỡ: collection có 10 thành viên, gồm checkbox động nhưng không có select ngoài. Hàm gỡ đặt disposed trước, abort controller dùng cho cả chín đăng ký listener, rồi khóa các control hiện thuộc form và khóa external riêng. Sáu nút lệnh cũng bị khóa. Render trả về ngay khi disposed; không có timer hoặc callback chờ được tạo bởi demo này. Bảng và snapshot là lần đọc trước gỡ, không phải bảng mới nói rằng mọi thuộc tính disabled trước đó đều đã true.

Kiểm tra mã phải thấy một đường listen chung nhận signal và một controller.abort ở điểm kết thúc. Đối chiếu đúng chín đăng ký: submit/change trên form, change ở select ngoài, sáu click ở các nút lệnh. Nếu mô phỏng phát sự kiện sau gỡ, chỉ kết luận hành vi ứng dụng không chạy; phép thử tự tạo không xác nhận native submission/focus. Bản có thể mở lại phải tạo controller mới, biến disposed/extraRow mới và xác định rõ phần markup được giữ hay dựng lại. Gọi lại mount khi bản cũ chưa gỡ có thể tạo hai chủ sở hữu, dù mỗi bản riêng lẻ có signal đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thứ tự control trên màn hình hoặc thứ tự Tab không đủ để dự đoán elements[0]?
2. HTMLFormControlsCollection có phải Array không, và giữ nó khác giữ một lần Array.from ở điểm nào?
3. Vì sao phần tử không có name, output hoặc fieldset vẫn có thể làm length tăng mà không tạo thêm một giá trị nghiệp vụ cần gửi?
4. namedItem xét id lẫn name thì kiểm tra name sau khi tra cứu giải quyết rủi ro nhầm hợp đồng nào?
5. Kiểm tra instanceof bằng constructor của cửa sổ hiện tại có luôn phù hợp node nhận từ iframe không? Phạm vi bài đang giả định điều gì?
6. Vì sao chỉ đổi thuộc tính form hoặc disabled bằng script không đủ làm ứng dụng tự render lại model?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Collection theo thứ tự cây của các listed controls cùng owner, không theo CSS hay tabindex; một control ngoài đặt trước form có thể là thành viên đầu. Hãy xem cây và owner ở thời điểm đọc.
2. Nó là collection chuyên biệt có view sống, không có đầy đủ API Array. Array.from chụp danh sách tham chiếu tại lúc gọi; collection phản ánh membership mới, còn mảng không tự thêm hoặc bớt phần tử.
3. Length đếm đối tượng thuộc bộ lọc, không đếm entry gửi hay câu hỏi đã trả lời. Tên, loại control, trạng thái và hợp đồng dữ liệu phải được xét riêng; không map mọi node thành cặp name/value.
4. Một id tình cờ khớp có thể trả về node không mang name nghiệp vụ mong đợi. Kiểm tra kiểu, name và owner sau tra cứu làm sai cấu trúc được báo ngay, thay vì bị diễn giải như dữ liệu hợp lệ.
5. Không; mỗi realm có constructor riêng. Bài chỉ thao tác node cùng document/cửa sổ; tích hợp xuyên realm phải thiết kế lại cách nhận diện theo hợp đồng, không sao chép điều kiện một cách máy móc.
6. Mutation do mã sở hữu không tự bảo đảm một change/input người dùng sẽ phát. Handler thực hiện thay đổi phải yêu cầu render hoặc cập nhật state qua cùng đường điều phối; collection sống chỉ cập nhật view thành viên, không gọi render ứng dụng.

</details>

## Checklist trước khi xuất bản

- [ ] Form được lấy bằng định danh của instance và kiểm tra đúng HTMLFormElement trong phạm vi realm đã nêu.
- [ ] Bảng đầu có 10 thành viên, select ngoài đứng đầu theo thứ tự cây và owner đúng.
- [ ] Thêm rồi bỏ checkbox cho 10–11–10; mảng tham chiếu lúc mount vẫn dài 10.
- [ ] Tách owner cho level=null và số đếm 9; gắn lại đọc trạng thái hiện tại của select.
- [ ] Thêm checkbox rồi tách select cho số đếm 10 nhưng inventory chỉ rõ hai thành viên khác nhau.
- [ ] Bật/tắt disabled của catalog không làm membership đổi, và không được coi là quy tắc dữ liệu gửi.
- [ ] Radio không chọn trả null; checkbox nhiều chọn trả đủ mảng mã theo đúng schema.
- [ ] Thiếu trường bắt buộc, nhiều select cùng tên hoặc chỉ khớp id bị báo lỗi cấu trúc rõ ràng.
- [ ] Control ngoài được nghe và gỡ trong phạm vi sở hữu, không dựa vào association để suy bubble.
- [ ] Name/id không trùng API form, id giữa các instance duy nhất và không lồng form.
- [ ] Gỡ thu hồi đúng chín đăng ký, khóa cả control ngoài đã tách, và không còn render của bản đã gỡ.
- [ ] Mẫu chỉ dùng dữ liệu giả, không lưu/gửi; kết quả mock không được mô tả thành kiểm thử trình duyệt thật.

## Kết luận

Bắt đầu từ đúng `HTMLFormElement`, đọc `form.elements` như một collection sống của các điều khiển có cùng owner, rồi giải mã có chủ đích theo tên và kiểu. Thứ tự cây không phải thứ tự nghiệp vụ; số control không phải số trường hoàn thành; nhiều node khớp tên không phải một value đơn. Khi giao diện động, owner, tên và vòng đời phải được kiểm chứng ở thời điểm ứng dụng ra quyết định.

## Tài liệu tham khảo

- [HTML Standard: HTMLFormElement và elements](https://html.spec.whatwg.org/multipage/forms.html#the-form-element): định nghĩa form, bộ lọc thành viên, length và truy cập có tên.
- [HTML Standard: association of controls and forms](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#association-of-controls-and-forms): nguồn chuẩn về form owner và thay đổi liên kết.
- [HTML Standard: HTMLFormControlsCollection và RadioNodeList](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#htmlformcontrolscollection): thuật toán item, namedItem và danh sách khớp nhiều node.
- [MDN: HTMLFormElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement): tổng quan API và các xung đột khi đặt tên control.
- [MDN: HTMLFormElement.elements](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/elements): tập hợp sống, thứ tự cây và các loại phần tử được liệt kê.
- [MDN: thuộc tính form](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/form): control ngoài form và việc fieldset không truyền thuộc tính form cho con.
- [MDN: HTMLFormControlsCollection.namedItem](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormControlsCollection/namedItem): ba hình dạng trả về và giới hạn cần kiểm tra.
- [MDN: RadioNodeList.value](https://developer.mozilla.org/en-US/docs/Web/API/RadioNodeList/value): đọc radio đang checked, không dùng thay phép gom checkbox.
