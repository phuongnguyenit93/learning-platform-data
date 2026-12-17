# Thiết kế thuộc tính đối tượng, thuộc tính HTML và phản chiếu giá trị

> **Trọng tâm bài học:** Thiết kế hợp đồng rõ ràng giữa property có kiểu, attribute văn bản và giá trị hiệu lực dùng để hiển thị. **Nguyên tắc cốt lõi:** mỗi loại dữ liệu có một nguồn chuẩn và một đường ghi được công bố; phản chiếu không có nghĩa là tự đồng bộ mọi trạng thái theo mọi hướng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt một thuộc tính trên đối tượng JavaScript với một thuộc tính văn bản trên phần tử HTML.
- Chọn nơi lưu cấu hình đơn giản, dữ liệu có cấu trúc và trạng thái dẫn xuất.
- Viết getter/setter phản chiếu mà không tạo vòng lặp giữa property và attribute.
- Quy định rõ kiểu dữ liệu, mặc định, dữ liệu sai, giá trị vắng mặt và chuỗi rỗng.
- Chứng minh tính độc lập của dữ liệu component bằng các ca thử có đầu vào và kết quả cụ thể.
- Ghi rõ điều kiểm thử logic đã xác nhận và điều còn phải quan sát trên trình duyệt thật.

Một Web Component dễ dùng không chỉ có giao diện đẹp. Người tích hợp cần biết nên viết cấu hình trong HTML, nên gán dữ liệu bằng JavaScript, điều gì xảy ra khi đổi cả hai, và giá trị nào được xem là hợp lệ. Nếu các câu trả lời thay đổi theo cách tạo phần tử, cùng một component có thể hiển thị ba trạng thái khác nhau: một trạng thái trong HTML, một trạng thái trong JavaScript và một trạng thái trên màn hình.

Bài này xây dựng hợp đồng cho một thẻ tiến độ học tập ngoại tuyến. Cấu hình đơn giản có thể khai báo trong HTML; danh sách bài học là dữ liệu JavaScript; giao diện được suy ra từ các đầu vào ấy. Không dùng framework, máy chủ hay dữ liệu thật của người học.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết class, getter/setter, mảng, sao chép đối tượng và các thao tác DOM cơ bản. Với Custom Elements, cần nhận ra constructor, `observedAttributes` và `attributeChangedCallback`, nhưng không cần thuộc toàn bộ thuật toán nâng cấp phần tử.

Trong phần giải thích dưới đây, “property” là thuộc tính đối tượng JavaScript; “attribute” là thuộc tính HTML. Giữ hai từ này giúp tránh sự mơ hồ của từ “thuộc tính”.

## 2. Hai bề mặt API, không phải hai cách viết luôn tương đương

Với phần tử `card`:

```javascript
card.goal = 8;                    // Đi qua setter JavaScript nếu class có setter.
card.setAttribute("goal", "8");    // Ghi attribute văn bản.
const raw = card.getAttribute("goal");
const effective = card.goal;
```

Property có thể là số, boolean, mảng, đối tượng hoặc hàm. Attribute là một cặp tên và giá trị văn bản; `getAttribute()` trả về chuỗi hoặc `null` khi không có attribute. Dùng chung tên không tự tạo kết nối. Nếu không có setter hay hành vi nền tảng tương ứng, `card.goal = 8` có thể chỉ thêm một property bình thường lên đối tượng.

Phản chiếu, hay reflection, là một hợp đồng liên kết hai bề mặt. Với phần tử HTML gốc, chuẩn định nghĩa cách liên kết cho từng property. Với property mới do tác giả custom element cung cấp, tác giả phải hiện thực và công bố quy tắc của mình. Không có chế độ “mọi property tự phản chiếu”. [WHATWG: reflection](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes)

Có thể hình dung các luồng trong thiết kế của bài:

| Đầu vào | Cách xử lý | Nơi được xem là nguồn dữ liệu |
| --- | --- | --- |
| `card.goal = 8` | Kiểm tra số, ghi chuỗi `"8"` vào attribute | Attribute `goal` |
| HTML `goal="8"` | Getter phân tích chuỗi khi cần dùng | Attribute `goal` |
| `card.entries = records` | Kiểm tra, tạo bản sao riêng rồi render | Bộ dữ liệu nội bộ |
| Số bài hoàn tất | Tính lại từ các bản ghi | Không lưu thêm một bản đếm công khai |

Ở đây không có một biến `_goal` cần đồng bộ với attribute `goal`. Getter đọc giá trị hiệu lực trực tiếp từ attribute. Ngược lại, danh sách `entries` không được chuyển thành attribute.

### Đừng suy rộng từ tên của một API gốc

Ví dụ `input.value` không phải một bản sao luôn đồng bộ của attribute `value`. Với input văn bản, `value` là giá trị hiện tại; `defaultValue` liên quan đến giá trị mặc định phản chiếu attribute. Sau khi giá trị hiện tại đã bị thay đổi, chúng có thể khác nhau. [WHATWG: input value](https://html.spec.whatwg.org/multipage/input.html#dom-input-value)

```javascript
const field = document.createElement("input");
field.setAttribute("value", "Ban đầu");
field.value = "Đang chỉnh sửa";

console.log(field.getAttribute("value")); // Dự kiến: "Ban đầu"
console.log(field.defaultValue);          // Dự kiến: "Ban đầu"
console.log(field.value);                 // Dự kiến: "Đang chỉnh sửa"
```

Đây là ca minh họa quy tắc để chạy trên trình duyệt, không phải kết quả đo ở môi trường của bài. Khi thiết kế component riêng, hãy chọn ý nghĩa cho từng tên thay vì giả định nó giống một input.

## 3. Viết bảng hợp đồng trước khi viết setter

Component trong bài có tên `study-progress`. Nó hiển thị tên kế hoạch, tiến độ so với mục tiêu và danh sách bài học hư cấu.

| Property công khai | Attribute | Kiểu và quy tắc của property | Giá trị khi thiếu attribute |
| --- | --- | --- | --- |
| `lessonTitle` | `lesson-title` | Chuỗi; giữ nguyên nội dung, không nhận `null` hay số | `"Tiến độ học"` |
| `goal` | `goal` | Số nguyên an toàn từ 1 đến 100 | `5` |
| `compact` | `compact` | Dùng `Boolean(value)`; true thêm attribute, false bỏ attribute | `false` |
| `entries` | Không có | Mảng tối đa 20 bản ghi `{ name, done }`; tên không rỗng, tối đa 80 đơn vị UTF-16; `done` là boolean | Mảng rỗng |
| Số đã hoàn tất | Không có | Giá trị dẫn xuất từ `entries`, không có setter | `0` |

Các giới hạn 20 bản ghi, mục tiêu 1–100 và tên 80 đơn vị UTF-16 là lựa chọn phục vụ phòng thực hành này, không phải giới hạn của Web Components. Đo `name.length` là đo đơn vị mã UTF-16, không phải số ký tự người đọc cảm nhận; một sản phẩm cần giới hạn theo cụm ký tự phải chọn bộ đếm khác.

### Ba quyết định thiết kế cần bảo vệ được

**Cấu hình có thể xem bằng HTML:** tên, mục tiêu và cách hiển thị là các giá trị nhỏ. Phản chiếu giúp người tích hợp xem cấu hình tại phần tử mà không phải truy tìm một kho trạng thái khác.

**Dữ liệu có cấu trúc ở lại JavaScript:** bài học có tên và cờ hoàn tất. Nhét mảng vào attribute sẽ tạo thêm một lớp JSON, thông báo lỗi phân tích và quy tắc đồng bộ không cần thiết. Bài dùng property `entries` và một hợp đồng bản sao rõ ràng.

**Số lượng và thanh tiến độ là kết quả tính toán:** component không cho gán độc lập `completed`. Nếu cho đồng thời gán `entries` và `completed`, người gọi có thể tạo mâu thuẫn mà component phải giải quyết. Ở đây, thay dữ liệu gốc là đủ.

Đừng phản chiếu mọi thứ chỉ vì có thể. Dữ liệu cá nhân không nên xuất hiện trong HTML để tiện quan sát; callback không phù hợp với attribute; trạng thái bận trong thời gian ngắn không nhất thiết cần là cấu hình tuần tự hóa. Trong ví dụ này tất cả bản ghi đều là dữ liệu giả và không được gửi đi đâu.

## 4. Giá trị hiệu lực có thể khác chuỗi thô

Phân biệt hai câu hỏi:

1. Người tích hợp đã viết gì trong markup?
2. Component sẽ sử dụng giá trị nào?

Bài chọn quy tắc phân tích `goal` như sau:

| Attribute thô | `card.goal` | Giải thích |
| --- | --- | --- |
| Không có | `5` | Mặc định |
| `"8"` | `8` | Hợp lệ |
| `"008"` | `8` | Chấp nhận chữ số; getter trả số |
| `""` | `5` | Không phải mục tiêu hợp lệ |
| `"0"` hoặc `"101"` | `5` | Ngoài miền |
| `"4buoi"` hoặc `" 4 "` | `5` | Không đúng cú pháp của hợp đồng này |
| `"3.5"` | `5` | Không nhận số thập phân |

Getter không sửa lại markup. Nếu attribute là `"4buoi"`, DevTools vẫn thấy chuỗi ấy, còn ứng dụng dùng mục tiêu hiệu lực `5`. Như vậy người tích hợp còn nhìn thấy lỗi đầu vào.

Setter JavaScript chặt hơn:

- `card.goal = 8` ghi dạng chuẩn `"8"`.
- `card.goal = "8"` ném `TypeError` vì nhận sai kiểu.
- `card.goal = 0` hoặc `Infinity` ném `RangeError`.
- Khi setter từ chối, không có giá trị nào được thay đổi.

Đây là **chính sách riêng của component**, không phải bản hiện thực tổng quát của thuật toán chuyển đổi Web IDL hay mọi quy tắc số trong HTML. Cách xử lý markup sai bằng mặc định nhưng xử lý lời gọi JavaScript sai bằng exception là một lựa chọn có chủ ý: HTML cần có kết quả hiển thị ổn định; lập trình viên gọi API cần phát hiện lỗi tại điểm gọi.

## 5. Boolean là sự có mặt, không phải nội dung chữ “false”

Với boolean attribute chuẩn của HTML, sự có mặt biểu diễn true và sự vắng mặt biểu diễn false. Viết chuỗi `"false"` không phải cách biểu diễn false theo quy tắc ấy. [WHATWG: boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes)

Trong custom element này, tác giả **chọn áp dụng một quy ước cùng kiểu** cho attribute riêng `compact`:

```javascript
card.setAttribute("compact", "false");
console.log(card.compact); // Dự kiến true: attribute vẫn có mặt.

card.compact = false;
console.log(card.hasAttribute("compact")); // Dự kiến false.

card.compact = "false";
console.log(card.compact); // Dự kiến true: Boolean("false") là true.
```

Không phải trình duyệt tự biết `compact` là boolean. Getter và setter trong class hiện thực quy tắc đó. Chỉ truyền boolean thực cho property này trong mã tích hợp nếu bạn không muốn chuyển đổi truthy/falsy.

Cũng không áp dụng quy tắc này tùy tiện cho ARIA. `aria-expanded="false"` là một giá trị ARIA có nghĩa, không phải một boolean attribute HTML phải xóa khi false. Mỗi bề mặt có hợp đồng riêng.

Tên property có thể dùng camelCase, tên attribute dùng dấu gạch nối: `lessonTitle` ↔ `lesson-title`. Tránh ghi đè vô ý property kế thừa như `title`, `id` hoặc `hidden` để làm cấu hình có ý nghĩa khác.

## 6. Phản chiếu một hướng ghi, một hướng đọc

Một luồng dễ kiểm soát cho các giá trị đơn giản là:

- Setter kiểm tra rồi ghi attribute.
- Getter đọc attribute và trả giá trị hiệu lực.
- `attributeChangedCallback` chỉ yêu cầu cập nhật giao diện.
- Render chỉ cập nhật phần DOM do component sở hữu; không ghi ngược cấu hình host.

Luồng này không cần cờ `_reflecting` vì không có vòng lặp. Nếu callback lại gán `this.goal = ...`, rồi setter lại `setAttribute()`, bạn đã tạo thêm một đường ghi cần bảo vệ. Trong bài, callback không “sửa đẹp” attribute và không phát sự kiện cho mỗi lần render.

Khai báo tên cần theo dõi bằng `observedAttributes`. Callback cũng có thể được gọi cho các attribute đã tồn tại khi phần tử được nâng cấp, không chỉ khi người dùng vừa thao tác. Thiết kế render phải dùng được trước lần kết nối đầu tiên và khi phần tử đang rời khỏi tài liệu. [WHATWG: custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions)

Các đầu vào `oldValue` và `newValue` hữu ích để bỏ qua lần gán cùng giá trị. Không giả định một callback luôn tương ứng với một thao tác người dùng, một lần vẽ màn hình hay một sự kiện nghiệp vụ.

Trong ví dụ đầy đủ, constructor chỉ tạo phần bên trong shadow root và trạng thái riêng. Nó không đọc attribute của host để quyết định cấu hình; các callback và getter làm phần đó sau. Đọc quy tắc constructor khi bạn mở rộng mẫu này, thay vì chuyển toàn bộ cấu hình vào constructor. [WHATWG: requirements for custom element constructors](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

```mermaid
flowchart TD
  A["Lời gọi hoặc markup đầu vào"] --> B{"Đầu vào là gì?"}
  B -->|"Property cấu hình"| C["Kiểm tra kiểu và miền theo setter"]
  C --> D{"Giá trị được chấp nhận?"}
  D -->|"Không"| E["Ném lỗi trước khi thay trạng thái"]
  D -->|"Có"| F["Ghi hoặc xóa attribute cấu hình"]
  B -->|"Attribute trực tiếp"| F
  F --> G["Callback yêu cầu render, bỏ qua cùng giá trị"]
  G --> H["Getter đọc chuỗi thô và tính giá trị hiệu lực"]
  H --> I["Dùng mặc định nếu markup không hợp lệ"]
  I --> J["Render DOM nội bộ, không ghi ngược cấu hình"]
  B -->|"Property entries"| K["Kiểm tra và sao chép toàn bộ danh sách"]
  K --> L{"Toàn bộ bản ghi hợp lệ?"}
  L -->|"Không"| E
  L -->|"Có"| M["Nhận bản sao mới vào mô hình nội bộ"]
  M --> J
  J --> N["Quan sát raw, getter và UI theo đúng hợp đồng"]
```

Sơ đồ mô tả **luồng do tác giả thiết kế**, không phải sơ đồ lịch chạy mọi reaction của trình duyệt. Nhánh getter vẫn dùng đúng giá trị khi hợp lệ; “dùng mặc định” chỉ áp dụng cho markup sai theo hợp đồng của bài. Lần kết nối cũng gọi render, còn setter entries gọi render sau khi nhận bản sao.

## 7. Ví dụ hoàn chỉnh: thẻ tiến độ với hai loại đầu vào

### 7.1. Dữ kiện và cách quan sát

Lưu toàn bộ khối sau thành một tệp HTML, rồi mở bằng trình duyệt có Custom Elements và Shadow DOM. Không cần cài gói hay kết nối mạng.

Dữ liệu khởi đầu có ba bài, trong đó một bài hoàn tất. Mục tiêu là bốn bài. Hãy đối chiếu:

- Nội dung nhìn thấy.
- Attribute thô của `study-progress`.
- Getter hiệu lực.
- Mảng trả về từ `entries`.
- Thông báo và bản chụp cấu hình ngoài component.

Phần “Bản chụp” là dữ liệu của demo để học về hợp đồng, không phải giao diện mà mọi component cần cung cấp.

**Đầu ra đầu-cuối:** người dùng sửa cấu hình hoặc ghi nhận một bài; component cập nhật thanh tiến độ, tóm tắt và danh sách; trang ngoài hiển thị bản chụp raw/getter cùng thông báo tương ứng. Không có bước gửi form lên máy chủ.

Ba lựa chọn trong bản hiện thực cần được đọc cùng mã:

1. **Getter đọc lại attribute thay vì giữ thêm _goal.** Nút thử markup sai làm thay đổi chuỗi thô nhưng không tạo một bản cấu hình nội bộ bị lệch; giá trị hiệu lực vẫn được tính nhất quán.
2. **Setter entries dựng next trước khi nhận.** Bản ghi sai ở cuối mảng không làm mất dữ liệu cũ; bản sao đầu vào và bản sao getter không cho thay đổi ngoài ý muốn đi vòng qua setter.
3. **Render chỉ ghi vào shadow tree đã sở hữu.** Các attribute cấu hình của host không bị chuẩn hóa trong render, nên đường callback không ghi ngược chính nguồn đã kích hoạt nó; bản nháp form ngoài vẫn thuộc trang tích hợp.

### 7.2. Mã hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Property, attribute và reflection</title>
  <style>
    body {
      max-width: 54rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #172033;
    }
    form { padding: 1rem; border: 1px solid #667085; }
    label { display: block; margin-top: .7rem; }
    input[type="text"] { width: min(100%, 30rem); }
    button { margin: .5rem .4rem .5rem 0; padding: .5rem; }
    :focus-visible { outline: 3px solid #075bda; outline-offset: 3px; }
    pre { overflow: auto; background: #eef2f6; padding: 1rem; }
    study-progress { display: block; margin-block: 1rem; }
  </style>
</head>
<body>
  <h1>Hợp đồng của thẻ tiến độ</h1>
  <p>Dữ liệu học tập dưới đây hoàn toàn hư cấu và chỉ nằm trong trang.</p>

  <form id="config">
    <h2>Cấu hình đơn giản</h2>
    <label for="plan-title">Tên kế hoạch</label>
    <input id="plan-title" type="text" value="Ôn Browser Platform">
    <label for="plan-goal">Mục tiêu từ 1 đến 100</label>
    <input id="plan-goal" type="number" min="1" max="100" step="1"
           required value="4">
    <label>
      <input id="plan-compact" type="checkbox">
      Thu gọn danh sách, vẫn giữ phần tóm tắt
    </label>
    <button type="submit">Áp dụng cấu hình</button>
  </form>

  <study-progress id="plan" lesson-title="Ôn Browser Platform" goal="4">
  </study-progress>

  <h2>Thay đổi dữ liệu và thử đầu vào biên</h2>
  <button id="complete" type="button">Ghi nhận bài kế tiếp</button>
  <button id="restore" type="button">Khôi phục danh sách ban đầu</button>
  <button id="bad-goal" type="button">Thử goal là 4buoi</button>
  <button id="false-compact" type="button">Thử compact là chữ false</button>
  <p id="feedback" role="status"></p>

  <h2>Bản chụp hợp đồng</h2>
  <pre id="snapshot"></pre>

  <script>
    "use strict";

    const DEFAULT_GOAL = 5;

    function readGoalAttribute(raw) {
      if (raw === null || !/^[0-9]+$/.test(raw)) return DEFAULT_GOAL;
      const number = Number(raw);
      return Number.isSafeInteger(number) && number >= 1 && number <= 100
        ? number
        : DEFAULT_GOAL;
    }

    function requireGoalNumber(value) {
      if (typeof value !== "number") {
        throw new TypeError("goal phải là một số.");
      }
      if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
        throw new RangeError("goal phải là số nguyên từ 1 đến 100.");
      }
      return value;
    }

    function copyEntries(value) {
      if (!Array.isArray(value)) {
        throw new TypeError("entries phải là một mảng.");
      }
      if (value.length > 20) {
        throw new RangeError("Demo nhận tối đa 20 bài.");
      }
      // Duyệt cả vị trí trống của sparse array để từ chối dữ liệu thiếu.
      return Array.from(value, (item) => {
        if (item === null || typeof item !== "object" || Array.isArray(item)) {
          throw new TypeError("Mỗi bài phải là một bản ghi.");
        }
        const name = item.name;
        const done = item.done;
        if (typeof name !== "string" || name.trim() === "" ||
            name.length > 80 || typeof done !== "boolean") {
          throw new TypeError("Mỗi bài cần name không rỗng và done boolean.");
        }
        return { name, done };
      });
    }

    class StudyProgress extends HTMLElement {
      static get observedAttributes() {
        return ["lesson-title", "goal", "compact"];
      }

      constructor() {
        super();
        this._entries = Object.freeze([]);
        const root = this.attachShadow({ mode: "open" });
        // Chuỗi đánh dấu cố định; dữ liệu người gọi không đi vào innerHTML.
        root.innerHTML = `
          <style>
            :host { display: block; border: 2px solid #345; padding: 1rem; }
            h3 { margin-top: 0; }
            progress { width: min(100%, 28rem); }
            [hidden] { display: none; }
          </style>
          <h3 id="heading"></h3>
          <progress aria-labelledby="heading" aria-describedby="summary"></progress>
          <p id="summary"></p>
          <ul></ul>
        `;
        this._heading = root.querySelector("h3");
        this._bar = root.querySelector("progress");
        this._summary = root.querySelector("p");
        this._list = root.querySelector("ul");
      }

      connectedCallback() {
        this._render();
      }

      attributeChangedCallback(name, oldValue, newValue) {
        if (oldValue === newValue) return;
        this._render();
      }

      get lessonTitle() {
        return this.getAttribute("lesson-title") ?? "Tiến độ học";
      }

      set lessonTitle(value) {
        if (typeof value !== "string") {
          throw new TypeError("lessonTitle phải là chuỗi.");
        }
        this.setAttribute("lesson-title", value);
      }

      get goal() {
        return readGoalAttribute(this.getAttribute("goal"));
      }

      set goal(value) {
        const number = requireGoalNumber(value);
        this.setAttribute("goal", String(number));
      }

      get compact() {
        return this.hasAttribute("compact");
      }

      set compact(value) {
        this.toggleAttribute("compact", Boolean(value));
      }

      get entries() {
        return this._entries.map((item) => ({ ...item }));
      }

      set entries(value) {
        // Kiểm tra toàn mảng trước; lỗi không làm thay đổi dữ liệu đã nhận.
        const next = copyEntries(value);
        this._entries = Object.freeze(
          next.map((item) => Object.freeze(item))
        );
        this._render();
      }

      _render() {
        const done = this._entries.filter((item) => item.done).length;
        const goal = this.goal;
        this._heading.textContent =
          this.lessonTitle || "(Kế hoạch chưa đặt tên)";
        this._bar.max = goal;
        this._bar.value = Math.min(done, goal);
        this._summary.textContent =
          "Đã hoàn tất " + done + " / " + this._entries.length +
          " bài trong danh sách; mục tiêu " + goal + " bài.";
        this._list.hidden = this.compact;

        const fragment = this.ownerDocument.createDocumentFragment();
        for (const item of this._entries) {
          const li = this.ownerDocument.createElement("li");
          li.textContent = (item.done ? "Hoàn tất: " : "Chưa hoàn tất: ") +
            item.name;
          fragment.append(li);
        }
        this._list.replaceChildren(fragment);
      }
    }

    // Tệp lab được nạp một lần; không che giấu xung đột tên đăng ký.
    customElements.define("study-progress", StudyProgress);

    const plan = document.getElementById("plan");
    const form = document.getElementById("config");
    const titleInput = document.getElementById("plan-title");
    const goalInput = document.getElementById("plan-goal");
    const compactInput = document.getElementById("plan-compact");
    const feedback = document.getElementById("feedback");
    const snapshot = document.getElementById("snapshot");
    const initialEntries = [
      { name: "DOM cơ bản", done: true },
      { name: "Sự kiện", done: false },
      { name: "Biểu mẫu", done: false }
    ];

    // Các property mới được gán sau define trong lab này.
    plan.entries = initialEntries;

    function report(message) {
      snapshot.textContent = JSON.stringify({
        rawGoal: plan.getAttribute("goal"),
        effectiveGoal: plan.goal,
        rawCompact: plan.getAttribute("compact"),
        effectiveCompact: plan.compact,
        lessonTitle: plan.lessonTitle,
        entries: plan.entries
      }, null, 2);
      feedback.textContent = message;
    }

    form.addEventListener("submit", (event) => {
      event.preventDefault();
      try {
        // Xác minh đầu vào có thể bị từ chối trước lần ghi cấu hình đầu tiên.
        const goal = requireGoalNumber(Number(goalInput.value));
        const title = titleInput.value;
        const compact = compactInput.checked;
        plan.lessonTitle = title;
        plan.goal = goal;
        plan.compact = compact;
        report("Đã áp dụng cấu hình của biểu mẫu.");
      } catch (error) {
        report("Chưa áp dụng: " + error.message);
      }
    });

    document.getElementById("complete").addEventListener("click", () => {
      const next = plan.entries;
      const index = next.findIndex((item) => !item.done);
      if (index === -1) {
        report("Danh sách không còn bài chưa hoàn tất.");
        return;
      }
      next[index].done = true;
      plan.entries = next;
      report("Đã ghi nhận: " + next[index].name + ".");
    });

    document.getElementById("restore").addEventListener("click", () => {
      plan.entries = initialEntries;
      report("Đã khôi phục danh sách, không thay cấu hình.");
    });

    document.getElementById("bad-goal").addEventListener("click", () => {
      plan.setAttribute("goal", "4buoi");
      report("goal thô không hợp lệ; getter đang dùng mặc định 5.");
    });

    document.getElementById("false-compact").addEventListener("click", () => {
      plan.setAttribute("compact", "false");
      report("compact vẫn có mặt, nên danh sách được thu gọn.");
    });

    report("Đã nạp ba bài hư cấu; một bài đã hoàn tất.");
  </script>
</body>
</html>
```

### 7.3. Các kết quả cần đối chiếu

Bảng dưới là **kỳ vọng của hợp đồng**, không phải biên bản chạy trình duyệt:

| Thao tác từ trạng thái khởi đầu | Kết quả cần có |
| --- | --- |
| Mở trang | Một bài hoàn tất, mục tiêu 4; ba mục trong danh sách |
| Đổi mục tiêu thành 2 rồi áp dụng | Attribute `goal="2"`; property `goal` là số 2 |
| Bấm thử `4buoi` | Chuỗi thô giữ nguyên `"4buoi"`; mục tiêu hiệu lực 5 |
| Bấm thử `compact="false"` | Getter `compact` true; danh sách ẩn, tóm tắt vẫn còn |
| Bỏ chọn thu gọn rồi áp dụng | Không còn attribute `compact`; danh sách hiện lại |
| Ghi nhận đủ các bài | Số hoàn tất là 3; bấm thêm không tạo bản ghi mới |
| Khôi phục danh sách | Trở về 1/3 bài; tên, mục tiêu và thu gọn không đổi |
| Mục tiêu là 1, danh sách có 3 bài hoàn tất | Thanh tiến độ đầy; câu chữ vẫn báo thực tế 3 bài |
| Tên kế hoạch là chuỗi rỗng | Property vẫn `""`; tiêu đề hiển thị nhãn dự phòng |
| Đổi dữ liệu từ Console khi chưa kết nối | Setter vẫn cập nhật mô hình/DOM nội bộ; kết nối lại render cùng dữ liệu |

Bốn lưu ý về phạm vi:

- Biểu mẫu cấu hình là **bản nháp của người tích hợp**, không tự đồng bộ khi các nút thử thay attribute. Bấm “Áp dụng” nghĩa là ghi lại ba giá trị đang thấy trong biểu mẫu. Đây là quyết định của trang demo, không phải component bị trễ đồng bộ.
- Component không phải form-associated control. Thêm `name` lên host không khiến mảng `entries` tự tham gia gửi form.
- Render thay danh sách vì danh sách chỉ có văn bản. Nếu thêm nút hay input vào từng dòng, phải thiết kế cập nhật bảo toàn focus và trạng thái nhập, không sao chép máy móc `replaceChildren()`.
- Không có timer, fetch hay listener toàn cục trong class. Mẫu hiện tại không cần cleanup tài nguyên kết nối; điều đó không đúng với một phiên bản có đăng ký bên ngoài.

## 8. Dữ liệu đối tượng: ai sở hữu và ai được thay đổi?

Xét một cách dùng hợp lệ sau khi component đã được định nghĩa và instance đã nâng cấp:

```javascript
const records = [
  { name: "DOM", done: false }
];

plan.entries = records;
records[0].done = true;
console.log(plan.entries[0].done); // Dự kiến false.

const view = plan.entries;
view[0].done = true;
console.log(plan.entries[0].done); // Vẫn dự kiến false.

plan.entries = view;
console.log(plan.entries[0].done); // Bây giờ dự kiến true.
```

Setter tạo một mảng mới và từng bản ghi mới. Getter cũng trả một mảng mới và từng bản ghi mới. Đổi bản sao bên ngoài không âm thầm thay component; muốn áp dụng phải gán lại.

Đây không phải một cơ chế theo dõi sâu. Không có Proxy hay tự động quan sát `view[0].done`. Cũng không có chi phí sao chép sâu tùy ý: hợp đồng chỉ nhận hai field có giá trị nguyên thủy. Những field khác được bỏ qua.

Nếu dữ liệu có đối tượng lồng nhau, chỉ dùng `{ ...item }` là chưa đủ để tạo ranh giới sở hữu sâu. Bạn phải chọn một cấu trúc dữ liệu rõ, chụp riêng từng phần cần giữ, hoặc quy định mô hình bất biến tương ứng. Không nói “đã clone” khi thực tế chỉ sao chép một lớp.

`Object.freeze()` ở phía trong giúp phát hiện việc code nội bộ vô tình sửa bản ghi đã nhận. Nó không làm toàn bộ ứng dụng bất biến, không mã hóa dữ liệu và không là ranh giới phân quyền. Code trong trang vẫn có thể tương tác với component theo khả năng của JavaScript.

Hàm `copyEntries()` giả định người gọi cung cấp dữ liệu ứng dụng bình thường. Nó đọc `item.name` và `item.done`; không phải bộ xử lý đối tượng tùy ý có getter gây tác dụng phụ. Dữ liệu lấy từ dịch vụ ngoài cần được kiểm tra ở ranh giới nhận dữ liệu riêng trước khi dùng ở đây.

### Từ chối nguyên khối, không cập nhật được một nửa

Setter tính `next` xong mới thay `_entries`. Nếu bản ghi thứ ba sai, component vẫn giữ nguyên dữ liệu cũ và không render một danh sách nửa mới nửa cũ.

Đổi nhiều property cấu hình lại là một chuyện khác: bài không cung cấp giao dịch nhiều field. Ba setter thành công liên tiếp có thể khiến render chạy ba lần. Với kích thước nhỏ, cách này dễ đọc. Khi cần cập nhật nguyên tử hoặc hiệu năng ở quy mô lớn, thiết kế một API nhận cả cấu hình và xác minh toàn bộ trước khi áp dụng; đừng hứa sự nguyên tử từ ba setter riêng.

## 9. Đừng để thời điểm nâng cấp làm mất setter

Trong tệp demo, `define()` chạy trước khi gán `entries`. Mẫu không tự nhận lại các own property được gán từ trước định nghĩa.

Giả sử một script sớm viết `element.goal = 8` khi phần tử chưa nâng cấp. Nó có thể tạo own property `goal` che setter trên prototype xuất hiện về sau. Khi đó attribute và property sẽ không còn theo hợp đồng dự kiến.

Có hai hướng tích hợp cần lựa chọn rõ:

- **Kiểm soát thứ tự:** chỉ gán property mới sau khi định nghĩa đã sẵn sàng và chính instance đã được nâng cấp.
- **Hỗ trợ gán sớm:** component có bước tiếp nhận các own property hợp lệ, xóa property đang che rồi gọi setter, với chính sách lỗi rõ ràng.

Bài dùng hướng đầu tiên để tập trung vào reflection. Nếu instance nằm trong cây rời, chỉ chờ `whenDefined()` chưa chứng minh instance đó đã nâng cấp; cần xử lý instance cụ thể, chẳng hạn dùng `customElements.upgrade(element)` trong luồng tích hợp phù hợp. `whenDefined()` không phải lời hứa rằng mọi dữ liệu bất đồng bộ của component đều sẵn sàng. [WHATWG: CustomElementRegistry](https://html.spec.whatwg.org/multipage/custom-elements.html#the-customelementregistry-interface)

Đây là giới hạn được công bố, không phải điều nên bỏ qua khi làm thư viện dùng chung. Không tự thêm một field class công khai `goal = 5` trong component: field đó cũng có thể tạo own property và che accessor mà bạn vừa viết.

## 10. Kiểm thử theo hợp đồng, không chỉ theo ảnh chụp

### Lớp 1: các hàm quy tắc

Có thể kiểm tra `readGoalAttribute()`, `requireGoalNumber()` và `copyEntries()` mà không có trình duyệt:

- `null`, chuỗi rỗng, chuỗi sai và số ngoài miền.
- Hai biên 1 và 100.
- Dữ liệu gần giống số nhưng không hợp lệ theo hợp đồng.
- `NaN`, `Infinity`, số thập phân và số không an toàn.
- Mảng thưa, bản ghi thiếu field, `done: "false"` và danh sách quá dài.
- Dữ liệu được sao chép không dùng chung bản ghi với đầu vào.

Một mock attribute map có thể giúp kiểm tra getter/setter và luồng gọi render. Nó chỉ là mô hình do người kiểm thử viết, không chứng minh cách trình duyệt chạy custom-element reactions.

### Lớp 2: trình duyệt thật

Dùng tệp HTML để quan sát thêm:

1. Markup có sẵn trước định nghĩa được nâng cấp đúng.
2. Thay attribute cập nhật getter và nội dung mà không reload.
3. Thay property phản chiếu sang attribute đúng quy tắc.
4. Viết cùng giá trị không gây lặp vô hạn.
5. Gỡ phần tử, thay cấu hình rồi nối lại vẫn hiển thị đúng.
6. Thứ tự tab của các nút và biểu mẫu bình thường; không bị component chặn.
7. Hai instance dùng dữ liệu độc lập nếu bạn thêm bản sao thứ hai.
8. Console không có exception ngoài các ca cố ý bị từ chối.

Khi thử qua Console, đối chiếu cả getter và `getAttribute()`. Chỉ nhìn HTML thô có thể khiến bạn tưởng giá trị hiệu lực bị sai; chỉ nhìn getter có thể khiến bạn không thấy markup nhập sai.

### Lớp 3: nội dung được công nghệ hỗ trợ tiếp nhận

Kiểm tra tên của thanh tiến độ, phần tóm tắt, trạng thái ẩn danh sách và thông báo sau hành động bằng tổ hợp trình duyệt/trình đọc màn hình thực tế cần hỗ trợ. Dữ liệu DOM có `aria-labelledby` đúng đích chưa đủ chứng minh lời đọc hay trải nghiệm thao tác.

Ghi môi trường, bước, đầu vào, kỳ vọng, quan sát và phần chưa chạy. Các bảng trong bài là hướng dẫn kiểm thử và kết quả dự kiến; chúng không phải xác nhận đã chạy trình duyệt, bàn phím hay công nghệ hỗ trợ.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân khả dĩ trong thiết kế | Cách sửa |
| --- | --- | --- |
| Property đổi nhưng UI không đổi | Chỉ thêm field JavaScript, chưa có đường render | Định nghĩa setter hoặc API cập nhật và kiểm thử nó |
| HTML và getter bất đồng | Có hai nguồn `goal` nhưng không rõ ưu tiên | Chọn một nguồn chuẩn; công bố getter hiệu lực |
| `compact="false"` vẫn thu gọn | Hiểu boolean theo nội dung chuỗi | Xóa attribute để false; dùng boolean thực khi gán property |
| `goal="4buoi"` thành 4 ngoài ý muốn | Dùng phép parse chấp nhận tiền tố | Kiểm tra toàn chuỗi theo cú pháp đã chọn |
| Chuỗi rỗng bị coi là thiếu | Dùng phép OR logic trong getter thay vì phân biệt `null` | Quy định rõ empty và missing; dùng kiểm tra thích hợp |
| Callback chạy mãi | Callback ghi lại property đang phản chiếu chính nó | Bỏ đường ghi ngược hoặc thiết kế guard có chứng minh |
| Đổi mảng bên ngoài làm UI đổi khó đoán | Component giữ chung tham chiếu và đọc muộn | Chọn hợp đồng bản sao hay bất biến; đừng ngầm đổi giữa hai kiểu |
| Đổi mảng bên ngoài không làm UI đổi | Người dùng API tưởng có quan sát sâu | Công bố “gán lại để áp dụng”; cung cấp ví dụ |
| Attribute chứa `[object Object]` | Truyền đối tượng vào bề mặt văn bản | Dùng property cho dữ liệu có cấu trúc |
| Một phần dữ liệu mới xuất hiện dù setter lỗi | Thay nội bộ trong lúc đang kiểm tra từng bản ghi | Kiểm tra và dựng bản sao xong rồi mới commit |
| Chỉ lỗi khi script tải muộn | Own property có trước nâng cấp che accessor | Kiểm soát thứ tự hoặc hỗ trợ replay đúng cách |
| Tên biến `title` làm mất tooltip gốc | Ghi đè property kế thừa khác nghĩa | Đặt tên API riêng, thí dụ `lessonTitle` |
| Thêm `name` nhưng submit không có dữ liệu | Nhầm autonomous element với form control gốc | Dùng tích hợp form rõ ràng; bài này chưa thực hiện |
| Một lần đổi cấu hình gây mất focus dòng con | Render xây lại cả DOM chứa điều khiển tương tác | Cập nhật theo identity và bảo vệ tác vụ đang dở |

Không sửa các lỗi này bằng cách đồng bộ mọi hướng trong mọi callback. Càng nhiều đường ghi, càng khó xác định ai có quyền thay đổi giá trị cuối cùng.

## Bài thực hành

Mỗi bài là một nhiệm vụ độc lập dùng dữ liệu hư cấu. Với bài sửa mã, bắt đầu từ một bản sao mới của lab; không dùng kết quả bài trước làm đầu vào ngầm.

### Bài 1: dự đoán chuỗi thô và giá trị hiệu lực

Mỗi ca bắt đầu từ một instance đã nâng cấp có `goal="4"`. Thực hiện riêng từng ca: xóa attribute goal; ghi chuỗi `"008"`; ghi chuỗi rỗng; gán property số 8; gán property chuỗi `"8"`. Lập bảng gồm thao tác, attribute sau thao tác, getter, loại exception nếu có và mục tiêu UI phải sử dụng. Không coi việc ghi bảng là bằng chứng đã chạy trình duyệt.

### Bài 2: chứng minh không giữ chung bản ghi

Gán hai bản ghi `{ name: "DOM", done: false }` và `{ name: "Sự kiện", done: false }` vào entries. Sửa done của bản ghi đầu trong mảng gốc thành true; lấy bản sao từ getter rồi sửa done của bản ghi thứ hai thành true; cuối cùng gán lại bản sao getter đó. Ghi dữ liệu component tại cả ba mốc. Thử thêm mảng có length 2 nhưng chỉ có bản ghi ở vị trí 0; nêu loại lỗi và dữ liệu phải giữ sau lời gọi thất bại.

### Bài 3: thiết kế chế độ hiển thị có tập từ khóa

Thiết kế property displayMode và attribute display-mode nhận hai chế độ `"summary"`, `"list"`. Nộp bảng hợp đồng cho missing, empty, từ không hợp lệ, hoa/thường, sai kiểu property và lỗi setter. Nộp quy tắc render và cách xử lý khi display-mode cùng compact xuất hiện; quyết định phải cho một kết quả duy nhất với `compact="false" display-mode="list"`. Có thể giữ compact để tương thích, nhưng phải công bố ưu tiên.

### Bài 4: thiết kế cập nhật nhiều field

Thiết kế API configure nhận đầy đủ tên chuỗi, mục tiêu số, cờ thu gọn boolean và danh sách entries. Từ cấu hình cũ tên `"Cũ"`, goal 4, compact false và một bài DOM chưa xong, thử đầu vào mới tên `"Mới"`, goal 8, compact true nhưng bản ghi cuối có done là chuỗi. Đề xuất thứ tự xác minh, điểm nhận mô hình, cách trả lỗi và số lần render đã cam kết. Chỉ rõ lời hứa nguyên tử áp dụng cho mô hình nào, không gộp nó với giao dịch DOM hay custom-element reactions.

### Bài 5: viết biên bản kiểm thử tích hợp

Lập biên bản độc lập cho bốn ca: markup có trước define; gán goal số 8 sau khi instance đã nâng cấp; gán goal chuỗi `"8"`; gỡ instance rồi gán entries hợp lệ và nối lại. Mỗi ca cần môi trường, đầu vào, tầng kiểm thử, kỳ vọng, quan sát và trạng thái. Thêm một ca bàn phím và một ca trình đọc màn hình. Nếu chưa chạy, dùng NOT_RUN và nêu điều còn phải quan sát; không điền PASS từ kết quả parse hay mock.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Ca độc lập | Attribute sau thao tác | Getter goal | Exception | Mục tiêu UI dự kiến |
| --- | --- | --- | --- | --- |
| removeAttribute goal | null | 5 | Không | 5 |
| setAttribute thành `"008"` | `"008"` | 8 | Không | 8 |
| setAttribute thành chuỗi rỗng | `""` | 5 | Không | 5 |
| Gán property số 8 | `"8"` | 8 | Không | 8 |
| Gán property chuỗi `"8"` | `"4"` | 4 | TypeError | 4 |

Getter nhận missing và empty bằng hai đầu vào khác nhau nhưng chọn cùng mặc định. Markup `"008"` giữ nguyên vì getter không chuẩn hóa host; setter số viết dạng chuẩn. Setter sai kiểu ném lỗi trước setAttribute nên ca cuối giữ cấu hình ban đầu, không thành 8.

### Đáp án bài 2

1. Sau khi sửa mảng gốc, component vẫn có DOM false và Sự kiện false: setter đã tạo bản ghi riêng.
2. Sau khi sửa bản sao getter, component vẫn có hai giá trị false: getter không trao ra bản ghi nội bộ. Bản sao đang giữ DOM false và Sự kiện true.
3. Sau khi gán lại bản sao, component có DOM false và Sự kiện true. Lần gán này mới đi qua kiểm tra, nhận dữ liệu và render; thay đổi DOM trong mảng gốc trước đó không được nhập lại một cách ngầm định.
4. Mảng có lỗ ở vị trí 1 làm copyEntries nhận undefined tại vị trí ấy và ném TypeError. Dữ liệu vẫn là kết quả mốc 3 vì toàn bộ next phải được dựng thành công trước khi thay _entries. Chỉ kiểm tra length mà dùng một vòng lặp bỏ qua lỗ có thể bỏ sót lỗi này.

### Đáp án bài 3

Một phương án tương thích rõ ràng là giữ compact nhưng cho display-mode **ưu tiên khi attribute này có mặt**:

| Trường hợp | Quy tắc đã chọn |
| --- | --- |
| display-mode vắng mặt | compact có mặt thì summary, nếu không thì list |
| display-mode là summary hoặc list | Dùng đúng từ khóa đó |
| display-mode rỗng hoặc từ lạ | Getter dùng list, giữ chuỗi thô để chẩn đoán |
| Giá trị hoa/thường | Phân biệt hoa/thường; `"LIST"` là không hợp lệ theo hợp đồng này |
| Setter nhận chuỗi hợp lệ | Ghi nguyên từ khóa vào display-mode |
| Setter nhận chuỗi khác | Ném RangeError trước khi ghi |
| Setter nhận không phải chuỗi | Ném TypeError trước khi ghi |

Thêm display-mode vào observedAttributes. Getter kiểm tra getAttribute trước: null mới dùng compact; chuỗi khác null được phân loại theo bảng. Setter không sửa compact. Render dùng kết quả getter để quyết định hidden, không đọc compact lần nữa; do đó `compact="false" display-mode="list"` vẫn hiện danh sách. Xóa display-mode trả về quy tắc compact cũ. Đây là hợp đồng mới do tác giả chọn, không phải quy tắc enumerated attribute tự sinh cho custom element; phải thử cả missing, empty, invalid và tổ hợp ưu tiên.

### Đáp án bài 4

Một thiết kế đầy đủ có thể hứa **từ chối đầu vào sai trước khi thay mô hình**, cùng một lần render nội bộ sau lần configure hợp lệ:

1. Chỉ nhận đối tượng cấu hình ứng dụng bình thường có đủ bốn field. Kiểm tra lessonTitle là chuỗi và compact là boolean, gọi requireGoalNumber cho goal, gọi copyEntries cho entries rồi đóng băng các bản sao như setter hiện có. Lưu tất cả trong biến next cục bộ; chưa gọi bất kỳ setter hay setAttribute nào.
2. Nếu bất kỳ bước xác minh nào lỗi, ném TypeError hoặc RangeError tương ứng ra cho người gọi. Với dữ liệu đề bài, done sai kiểu làm phát sinh TypeError: tên vẫn Cũ, goal vẫn 4, compact vẫn false, dữ liệu DOM chưa hoàn tất vẫn nguyên; không render và không thay attribute.
3. Chỉ sau xác minh, mở một chế độ áp dụng nội bộ. Bản nâng cấp của class cần cho callback attribute đánh dấu cần render nhưng không render ngay trong giai đoạn này; thay _entries bằng bản sao, phản chiếu ba giá trị cấu hình hợp lệ, kết thúc chế độ áp dụng rồi render đúng một lần. Dùng finally để thoát chế độ áp dụng ngay cả khi phát sinh lỗi ngoài giả định. Các setter riêng vẫn có ý nghĩa riêng khi gọi ngoài configure.
4. Cam kết này không biến setAttribute thành giao dịch: trong lúc phản chiếu, getter hay mã tích hợp quan sát đồng bộ có thể thấy các attribute trung gian; reaction của nền tảng không bị hủy chỉ vì ứng dụng tạm gom render. Nếu yêu cầu mọi người đọc đều thấy một cấu hình nguyên tử, cần đổi sang một mô hình cấu hình canonical được nhận bằng một lần gán và công bố snapshot làm API đọc, rồi thiết kế lại getter/reflection tương ứng, thay vì quảng cáo ba setter hiện tại là giao dịch.

Giới hạn vận hành phải ghi rõ: không có mã ngoài chen vào thay các API/attribute trong lượt áp dụng; lỗi môi trường sau điểm nhận không tự được rollback chỉ nhờ finally. Đề bài yêu cầu xử lý dữ liệu sai, không yêu cầu hứa rollback cho mọi can thiệp bên ngoài. Đây là phương án **nâng cấp kiến trúc**, không phải khả năng đã tồn tại trong lab gốc.

### Đáp án bài 5

| Ca | Kỳ vọng theo hợp đồng | Tầng bằng chứng cần có |
| --- | --- | --- |
| Markup goal 4 có trước define | Instance được nâng cấp, getter 4 và UI phù hợp | Trình duyệt thật để xác nhận upgrade/reactions |
| Gán goal số 8 sau nâng cấp | Attribute `"8"`, getter 8, UI dùng 8 | Mock kiểm tra đường getter/setter; trình duyệt xác nhận tích hợp |
| Gán goal chuỗi `"8"` từ goal 4 | TypeError; raw/getter/UI vẫn dùng 4 | Hàm quy tắc và mock; thêm lượt trình duyệt để đối chiếu |
| Gỡ rồi gán entries và nối lại | Mô hình nhận bản sao; render khi nối lại không mất dữ liệu | Mock kiểm tra logic, trình duyệt xác nhận vòng đời |
| Tab qua form và các nút rồi kích hoạt | Thứ tự tác vụ hợp lý, viền focus còn nhìn thấy; component không chặn phím | Bàn phím thật trong trình duyệt, ghi cả thao tác kích hoạt |
| Đọc tiến độ rồi bấm ghi nhận | Quan sát tên/giá trị thanh tiến độ, tóm tắt, thông báo sau hành động | Tổ hợp trình duyệt/AT cụ thể, ghi nguyên quan sát và môi trường |

Biên bản còn phải có phiên bản nội dung, hệ điều hành, trình duyệt, AT nếu dùng, dữ liệu trước thao tác và kết quả thực tế. Nếu chỉ lập kế hoạch, mỗi dòng có quan sát “chưa chạy” và trạng thái NOT_RUN. Một mock có thể xác nhận nhánh gọi render, không thể chứng minh native upgrade, đường Tab hay câu AT thực sự đọc; kết quả một lượt AT cũng không tự chứng nhận toàn bộ WCAG.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đặt cùng tên goal cho property và attribute chưa tự tạo reflection?
2. Tại sao chuỗi thô goal không hợp lệ có thể vẫn tồn tại trong HTML trong khi UI dùng số 5?
3. Vì sao compact là chuỗi false vẫn có thể tương ứng true, nhưng không được suy quy tắc này cho mọi ARIA attribute?
4. Dữ liệu entries được sao chép cả lúc nhận và lúc trả ra giải quyết vấn đề gì? Nó có tự quan sát thay đổi lồng sâu không?
5. Vì sao ba setter thành công liên tiếp chưa phải một giao dịch cấu hình nguyên tử?
6. Chỉ chờ whenDefined có đủ để gán property mới cho một instance trong cây rời không? Tại sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Property thuộc đối tượng JavaScript, còn attribute thuộc mô hình DOM văn bản; tên giống nhau không cài accessor hay callback. Với API mới của custom element, tác giả phải viết đường đọc, chuyển kiểu, ghi và render theo hợp đồng rõ ràng.
2. Getter trong lab tính giá trị hiệu lực mà không sửa markup. Giữ raw giúp chẩn đoán đầu vào sai; mặc định 5 giúp nội dung vẫn xác định được. Điều này khác setter JavaScript, vốn từ chối sai kiểu/miền trước khi ghi.
3. compact dùng quy ước có mặt/vắng mặt do class hiện thực, và Boolean của chuỗi không rỗng cũng là true. ARIA có tập giá trị riêng, chẳng hạn false là giá trị mang nghĩa của aria-expanded; phải tra hợp đồng của đúng attribute chứ không xóa mọi giá trị false.
4. Hai lần sao chép ngăn người gọi thay bản ghi nội bộ qua tham chiếu vào hoặc ra. Không có quan sát sâu: người gọi sửa bản sao phải gán lại; nếu thêm đối tượng lồng nhau, cần mở rộng chính sách sao chép thay vì nói map/spread đã giải quyết mọi độ sâu.
5. Mỗi setter có thể thay một attribute và kích hoạt render trước setter kế tiếp; lỗi ở bước sau không tự khôi phục bước trước. Cần xác minh toàn bộ trước điểm nhận và thiết kế rõ ranh giới mô hình/DOM nếu muốn lời hứa nguyên tử cụ thể.
6. Không. whenDefined báo tên đã có định nghĩa trong registry, không tự chứng minh mọi instance rời đã nâng cấp hay dữ liệu riêng của component đã sẵn sàng. Luồng tích hợp của lab phải bảo đảm instance đã nâng cấp, thí dụ explicit upgrade phù hợp, trước khi gán property mà chưa hỗ trợ replay.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi property có kiểu, miền, missing/empty/invalid và cơ chế báo lỗi được công bố.
- [ ] Mỗi cấu hình chỉ có một nguồn chuẩn; không giữ thêm _goal lệch với attribute goal.
- [ ] Thử raw null, chuỗi rỗng, chữ số có số 0 đầu và chuỗi sai; getter/UI khớp hợp đồng.
- [ ] Thử setter goal nhận số đúng, sai kiểu và ngoài miền; lời gọi bị từ chối không thay trạng thái.
- [ ] Boolean được thử bằng có/vắng attribute và chuỗi false; không lẫn với hợp đồng ARIA.
- [ ] Callback và render không phản chiếu ngược vô hạn; gán cùng giá trị không gây đường lặp.
- [ ] entries từ chối mảng thưa, bản ghi cuối sai và quá 20 bản ghi trước khi thay dữ liệu cũ.
- [ ] Sửa mảng đầu vào và bản sao getter không đổi component cho tới lần gán lại hợp lệ.
- [ ] Đã công bố giới hạn gán property sau nâng cấp; không nhận hỗ trợ replay chỉ từ whenDefined.
- [ ] Constructor không dựa vào attribute/children host; dữ liệu động chỉ dùng API DOM văn bản phù hợp.
- [ ] Kiểm tra nội dung tóm tắt, progress và hidden với dữ liệu biên; có kế hoạch riêng cho bàn phím/AT.
- [ ] Biên bản phân biệt parse/mock, trình duyệt, bàn phím và AT; các lượt chưa chạy ghi NOT_RUN.

## 11. Điểm cần mang theo

Một API component tốt trả lời được “ghi ở đâu, đọc ra gì và lỗi tác động đến trạng thái nào”. Reflection chỉ là một phần của câu trả lời.

Trong thiết kế này, attribute giữ cấu hình nhỏ có thể khai báo; property giữ kiểu dữ liệu thuận tiện cho JavaScript; danh sách được nhận bằng bản sao; render suy ra nội dung từ những nguồn đã công bố. Chuỗi thô không nhất thiết là giá trị hiệu lực, và một property có tên giống attribute không tự đồng bộ nếu bạn chưa hiện thực hợp đồng.

Trước khi phát hành component, hãy thử ít nhất một đầu vào thiếu, một đầu vào rỗng, một đầu vào sai kiểu, một dữ liệu sai ở cuối danh sách và một lần thay đổi qua từng bề mặt API. Nếu các kết quả chỉ có thể giải thích bằng “tùy cách gọi”, hợp đồng vẫn chưa rõ.

## Tài liệu tham khảo

- [WHATWG HTML — Reflecting content attributes in IDL attributes](https://html.spec.whatwg.org/multipage/common-dom-interfaces.html#reflecting-content-attributes-in-idl-attributes): phân biệt reflection do nền tảng quy định với hợp đồng property mới của tác giả.
- [WHATWG HTML — Boolean attributes và các microsyntax](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes): tra ý nghĩa có mặt/vắng mặt; không suy quy tắc này cho mọi attribute.
- [WHATWG HTML — Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html): tra constructor, reaction, định nghĩa và nâng cấp; hữu ích khi kết quả phụ thuộc thời điểm tích hợp.
- [WHATWG HTML — The input element](https://html.spec.whatwg.org/multipage/input.html#dom-input-value): đối chiếu giá trị hiện tại và mặc định; tránh coi mọi property gốc là phản chiếu đơn giản.
- [WHATWG DOM — Element attributes](https://dom.spec.whatwg.org/#interface-element): tra thao tác đọc, ghi, xóa và bật/tắt attribute.
- [MDN — Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements): ví dụ sử dụng API và lời giải thích bổ trợ; khi cần quy tắc chuẩn, đối chiếu WHATWG.
