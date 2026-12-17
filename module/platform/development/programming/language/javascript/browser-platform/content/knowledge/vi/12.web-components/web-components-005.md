# Theo dõi thuộc tính với observedAttributes và attributeChangedCallback

> **Trọng tâm bài học:** Theo dõi đúng tập thuộc tính công khai và biến thay đổi văn bản thành cấu hình, giao diện cùng hành vi nhất quán. **Nguyên tắc cốt lõi:** Giữ một chiều ghi từ property tới attribute và một chiều đọc từ attribute tới render; không để render ghi vòng hoặc biến cập nhật cấu hình thành hành động người dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Khai báo đúng các tên thuộc tính được quan sát và giải thích vai trò của callback.
- Phân biệt thuộc tính vắng mặt, chuỗi rỗng, chuỗi số và cờ hiện diện.
- Xử lý cấu hình ban đầu, cập nhật khi đã kết nối và cập nhật lúc phần tử đang tách khỏi trang.
- Thiết kế property phản chiếu mà không tạo vòng ghi qua lại giữa setter và callback.
- Kiểm tra tính nhất quán bằng dữ kiện đầu vào, kết quả công khai và bằng chứng trình duyệt riêng biệt.

## 1. Bối cảnh và phạm vi của bài

Một custom element có thể xuất hiện trong HTML với cấu hình ban đầu, rồi tiếp tục nhận cấu hình mới từ JavaScript. Nếu giao diện chỉ đọc thuộc tính một lần khi kết nối, phần HTML có thể nói “45 phút” trong khi phần hiển thị vẫn giữ “20 phút”. Ngược lại, nếu mọi thay đổi đều ghi ngược vào thuộc tính một cách thiếu kiểm soát, một lần cấu hình có thể tạo chuỗi callback lặp lại.

Bài này xây dựng một đường đi rõ ràng: **thuộc tính là đầu vào dạng văn bản; hàm đọc tạo cấu hình có kiểu; render chỉ cập nhật phần hiển thị; property công khai muốn phản chiếu thì đi qua thuộc tính**. Đây là lựa chọn kiến trúc của ví dụ, không phải quy tắc bắt buộc cho mọi Web Component.

Kiến thức cần có: class JavaScript, kế thừa `HTMLElement`, `customElements.define()`, `getAttribute()`, `setAttribute()` và sự kiện DOM. Shadow DOM trong ví dụ chỉ giữ các nút hiển thị nội bộ ổn định; trọng tâm không phải kỹ thuật đóng gói CSS. Không dùng thư viện, máy chủ, Fetch, lưu trữ hoặc dữ liệu cá nhân.

## 2. Cơ chế nền tảng cần nắm chính xác

`observedAttributes` nằm trên **class**; callback nằm trên **prototype của instance**. Danh sách được registry đọc khi định nghĩa, không phải bộ lọc được đọc lại sau mỗi lần thay đổi. Callback nhận tên cục bộ, giá trị cũ, giá trị mới và namespace; giá trị thiếu là `null`. Khi nâng cấp, thuộc tính đang tồn tại cũng có thể tạo callback khởi tạo. Callback không đòi phần tử đang kết nối. Constructor phải tạo xong các tham chiếu nội bộ trước khi chúng được sử dụng; không dựa vào việc đọc thuộc tính host tại constructor. [WHATWG HTML: định nghĩa, nâng cấp và reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-elements-core-concepts).

Cú pháp tối thiểu để nhận diện hai vai trò:

```js
class ReadingBadge extends HTMLElement {
  static observedAttributes = ["lesson"];

  attributeChangedCallback(name, oldValue, newValue, namespace) {
    if (namespace !== null || oldValue === newValue) return;
    console.log(name, oldValue, newValue);
  }
}

customElements.define("reading-badge", ReadingBadge);
```

Đây chỉ là mảnh minh họa cơ chế, không phải component hiển thị hoàn chỉnh. Trong bài thực hành phía dưới, callback sẽ gọi một hàm render thay cho `console.log()`.

Ba quyết định nên có trước khi thêm từng tên vào danh sách:

1. Thuộc tính này có phải một phần của giao diện cấu hình công khai không?
2. Thay đổi của nó ảnh hưởng đầu ra nào?
3. Khi thiếu hoặc sai giá trị thì component làm gì?

Không quan sát `class`, `style` hoặc mọi `data-*` chỉ để “cho chắc”. Mỗi đầu vào được nhận thêm là một cam kết cần tài liệu hóa và kiểm thử. Quan sát thuộc tính của chính host cũng không có nghĩa quan sát thuộc tính trên các phần tử con; nếu yêu cầu thật sự là theo dõi cây DOM do bên khác quản lý, cần đánh giá công cụ khác. [MDN: MutationObserver](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver).

## 3. Đọc giá trị theo hợp đồng, không theo cảm giác

### 3.1. Vắng mặt khác với chuỗi rỗng

`getAttribute()` trả về chuỗi khi có thuộc tính và `null` khi không có. Vì vậy, cách viết `Number(element.getAttribute("minutes"))` gộp nhiều trường hợp vốn có thể cần chính sách khác nhau. [MDN: getAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getAttribute).

Trong component của bài, bảng quyết định là:

| Đầu vào `minutes` | Ý nghĩa do bài quy định | Giá trị hiệu lực | Có cho phép yêu cầu minh họa? |
|---|---|---:|---|
| Không có thuộc tính | Người dùng chấp nhận mặc định | 20 | Có, nếu không tạm dừng |
| `"25"` | Số nguyên trong miền 1–120 | 25 | Có, nếu không tạm dừng |
| `"025"` | Chấp nhận chữ số đầu bằng 0 | 25 | Có, nếu không tạm dừng |
| `" 25 "` | Cho phép khoảng trắng ngoài | 25 | Có, nếu không tạm dừng |
| `""` hoặc chỉ khoảng trắng | Đã cung cấp nhưng không có số | 20 để trình bày dự phòng | Không; hiện cảnh báo |
| `"12.5"`, `"1e2"`, `"0x20"`, `"abc"` | Không phải cú pháp chữ số mà hợp đồng nhận | 20 để trình bày dự phòng | Không; hiện cảnh báo |
| `"0"`, `"121"` hoặc số quá lớn | Ngoài miền được nhận | 20 để trình bày dự phòng | Không; hiện cảnh báo |

Miền 1–120 phút là quy tắc hư cấu cho phòng thực hành. Nó không phải giới hạn của Custom Elements. Phân biệt **giá trị dự phòng để hiển thị** với **cấu hình hợp lệ để hành động** giúp tránh tự động thực hiện một lựa chọn mà người dùng chưa xác nhận.

Hàm phân tích không sửa DOM, không đọc biến giao diện và không âm thầm chuẩn hóa thuộc tính gốc. Nhờ đó có thể thử riêng các đầu vào như `null`, `""`, `"025"` và `"12.5"` mà không cần dựng toàn bộ trang.

### 3.2. Cờ hiện diện không phải chuỗi “true/false”

Bài quy định `paused` là **thuộc tính công khai mang ngữ nghĩa cờ hiện diện**: có là tạm dừng, không có là hoạt động. Vì đây là custom element, chính tác giả phải thực hiện hành vi đó. Việc đặt tên `paused` không khiến nền tảng tự vô hiệu hóa nút bên trong.

Theo hợp đồng này, `paused="false"` vẫn là tạm dừng. Để bỏ tạm dừng, gọi `removeAttribute("paused")` hoặc property `paused = false` mà bài cung cấp. Cách mã hóa này đi theo mô hình hiện diện/vắng mặt của boolean attribute HTML; đừng áp dụng máy móc cho thuộc tính có tập từ khóa, chẳng hạn ARIA dùng giá trị văn bản riêng. [WHATWG: boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes).

### 3.3. Tên phải nhất quán

Ví dụ dùng tên ASCII chữ thường `lesson`, `minutes`, `paused` và chỉ nhận các thuộc tính không có namespace. Chữ trong `observedAttributes` khớp với những tên ấy. Chữ hiển thị cho người học có thể là tiếng Việt đầy đủ; tên API không cần trộn hoa/thường hoặc dấu gạch khác nhau giữa các nơi.

Tham số `namespace` giúp ví dụ bỏ qua thông báo từ thuộc tính namespaced cùng local name. Hàm đọc và property setter cũng dùng namespace `null` tường minh để cùng chọn đúng đầu vào; chỉ lọc callback mà vẫn đọc theo một tên nhập nhằng là chưa đủ. Đây không phải cơ chế kiểm soát quyền. [MDN: getAttributeNS()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getAttributeNS), [hasAttributeNS()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasAttributeNS).

## 4. Đừng nhầm callback thay đổi với một giao dịch hoàn chỉnh

Xét ba lệnh do ứng dụng thực hiện liên tiếp:

```js
const goal = document.querySelector("study-goal");
goal.setAttribute("lesson", "Sự kiện DOM");
goal.setAttribute("minutes", "30");
goal.removeAttribute("paused");
```

Thiết kế của bài chấp nhận các trạng thái trung gian hợp lệ: tên mới có thể được render trước khi số phút mới được ghi. Không gọi bộ ba lệnh đó là một giao dịch nguyên tử. Nếu một hệ thống cần nhiều trường phải đổi cùng nhau, hãy bổ sung API cấu hình có hợp đồng riêng; đừng suy ra tính nguyên tử chỉ vì các lệnh đứng cạnh nhau.

DOM có thể xử lý một lần đặt thuộc tính với giá trị bằng giá trị hiện có, nên không dựa vào nền tảng để loại mọi lần xử lý thừa. Guard `oldValue === newValue` trong callback làm cho đường render của bài bỏ qua trường hợp ấy. Khi xóa thuộc tính, callback nhận `newValue === null`; không cần đoán bằng một chuỗi như `"null"`. [WHATWG DOM: attribute changes](https://dom.spec.whatwg.org/#concept-element-attributes-change).

Cũng không nên giả định callback luôn đợi đến một microtask tương lai như một bộ ghi nhận thay đổi theo lô. Các API được đánh dấu `[CEReactions]` có cơ chế xử lý reactions quanh lời gọi. Vì vậy thiết kế an toàn là giữ callback ngắn, lặp lại được và không ghi ngược thiếu kiểm soát. [WHATWG HTML: custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions).

Trong ví dụ này, callback không gửi yêu cầu, không lưu dữ liệu, không phát sự kiện nghiệp vụ và không thay tiêu điểm. Nó chỉ đọc cấu hình hiện tại rồi cập nhật vài nút đã tồn tại. Một lần thay tên bài không được trở thành một lần “bắt đầu học”.

## 5. Chọn một chiều phản chiếu

Sơ đồ trách nhiệm của component:

- HTML hoặc `setAttribute()` đưa văn bản vào host.
- Property setter có kiểm tra kiểu, rồi ghi thuộc tính khi thực sự cần.
- Callback nhận thông báo và gọi `_render()`.
- `_readConfig()` diễn giải toàn bộ đầu vào thành một snapshot cấu hình.
- `_render()` ghi văn bản/trạng thái lên các nút nội bộ, không sửa thuộc tính host.
- Hành động người dùng đi qua handler riêng, đọc lại cùng cấu hình trước khi phát yêu cầu.

Điểm quan trọng không nằm ở dấu gạch dưới của tên hàm. Nó nằm ở việc **không có đường từ render quay lại setter hoặc ghi lại đầu vào vừa quan sát**.

Nếu property `minutes` nhận số `30`, setter chuyển thành chuỗi `"30"` rồi ghi một lần. Nếu thuộc tính đã đúng chuỗi ấy, setter không ghi nữa. Nếu bên ngoài dùng `setAttribute("minutes", "030")`, giao diện hiểu là 30 nhưng thuộc tính vẫn giữ `"030"`. Hai lựa chọn đều đã được công bố: property tạo biểu diễn chuẩn; attribute trực tiếp giữ đầu vào thô.

Đổi thành chính sách khác vẫn được, nhưng phải thử lại vòng phản chiếu. Chẳng hạn, nếu callback chuẩn hóa `"030"` về `"30"`, chính callback đang tạo một thay đổi nữa. Muốn làm vậy phải có điều kiện dừng và trách nhiệm chuẩn hóa rõ ràng; bài này chủ động không cần nhánh đó.

Không hứa rằng gán property trước khi phần tử được định nghĩa sẽ tự chạy setter tương lai. Phòng thực hành đặt định nghĩa trước các lệnh gán property của ứng dụng. Xử lý property có sẵn trước nâng cấp là một phần hợp đồng khác, không được ngầm coi là đã hỗ trợ.


### Luồng đọc, ghi và hành động

Sơ đồ phân biệt một thay đổi cấu hình với một yêu cầu từ người dùng. Hai guard đầu đường callback không phải điều kiện cho mọi custom element; chúng thực hiện chính sách tên/namespace và chuỗi bằng nhau của lab.

```mermaid
flowchart TD
  A["Markup hoặc API attribute"] --> B["Thuộc tính trên host"]
  C["Property setter"] --> D{"Kiểu và miền hợp lệ?"}
  D -->|"Không"| E["Ném lỗi trước khi ghi"]
  D -->|"Có và chuỗi cần đổi"| B
  B --> F{"Tên trong tập quan sát?"}
  F -->|"Không"| G["Không có callback cho đầu vào này"]
  F -->|"Có"| H{"Namespace null và chuỗi đã đổi?"}
  H -->|"Không"| I["Callback của bài dừng sớm"]
  H -->|"Có"| J["Đọc và phân tích cấu hình hiện tại"]
  J --> K["Render văn bản và disabled, không ghi host"]
  L["Kích hoạt nút nội bộ"] --> M["Đọc lại cùng cấu hình"]
  M --> N{"Không paused và không issue?"}
  N -->|"Có"| O["Phát một study-request"]
  N -->|"Không"| P["Không phát yêu cầu"]
```

Không dùng đường từ K quay lại C hoặc B. Khi ghi lại cùng chuỗi, nền tảng vẫn có thể thông báo thay đổi nhưng nhánh I ngăn lượt render thừa; khi ba thuộc tính đổi liên tiếp, J và K vẫn có thể đi qua trạng thái trung gian.

## 6. Ví dụ hoàn chỉnh: hai thẻ mục tiêu học ngoại tuyến

### 6.1. Dữ kiện và kết quả mong đợi

Trang có hai thẻ:

- Thẻ A: bài “DOM”, 25 phút, không tạm dừng.
- Thẻ B: bài “Sự kiện”, 45 phút, đang tạm dừng.

Bảng chỉnh sửa chỉ cấu hình thẻ A. Thẻ B dùng để phát hiện lỗi chia sẻ nhầm trạng thái. Nút trong mỗi thẻ chỉ phát một yêu cầu minh họa và cập nhật câu trạng thái ở trang. Nó **không** chạy đồng hồ, không ghi nhận tiến độ thật, không gửi dữ liệu và không mở tài nguyên bên ngoài.

Hợp đồng công khai của `study-goal`:

| Thành phần | Đầu vào/đầu ra | Quy tắc |
|---|---|---|
| Attribute `lesson` | Chuỗi hoặc vắng mặt | Cắt khoảng trắng ngoài để hiển thị; rỗng/vắng dùng tên dự phòng |
| Attribute `minutes` | Chuỗi hoặc vắng mặt | Chính sách theo bảng ở mục 3 |
| Attribute `paused` | Hiện diện/vắng mặt | Hiện diện là tạm dừng |
| Property `lesson` | Setter nhận string | Không nhận `null` hay object |
| Property `minutes` | Setter nhận number nguyên 1–120 | Từ chối kiểu/miền sai bằng exception trước khi ghi |
| Property `paused` | Setter nhận boolean | Thêm hoặc bỏ cờ ở namespace null |
| Getter `snapshot` | Object mới | Cấu hình hiệu lực và số lượt render chẩn đoán |
| Sự kiện `study-request` | `detail.lesson`, `detail.minutes` | Chỉ từ hành động hợp lệ trên nút trong thẻ |

Với cờ HTML thông thường, `toggleAttribute(name, force)` là cách thêm/bỏ theo boolean rõ ràng. Mẫu dưới dùng các phương thức namespace tường minh cho property setter để khớp bộ lọc callback; cả hai cách đều cần hợp đồng đầu vào cụ thể. [MDN: toggleAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/toggleAttribute).

### 6.2. Toàn bộ tệp HTML

Lưu nguyên khối sau thành `observed-goal.html` và mở trong trình duyệt có hỗ trợ Custom Elements cùng Shadow DOM. Không cần cài package. Mỗi lần muốn chạy lại phần định nghĩa, tải lại trang thay vì dán lại `define()` vào cùng registry. Các hàng kiểm thử sau ví dụ là **kế hoạch cần chạy**, không phải tuyên bố bài đã được kiểm tra bằng trình duyệt hoặc trình đọc màn hình cụ thể.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành observedAttributes</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 58rem;
      margin: 2rem auto; padding: 0 1rem; }
    .cards { display: grid; gap: 1rem; }
    fieldset { margin-block: 1.5rem; padding: 1rem; }
    label { display: block; margin-block: .6rem; }
    input:not([type="checkbox"]) { display: block; max-width: 100%; }
    button, input { font: inherit; }
    button { margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #1b59b8; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f2f4f7; padding: 1rem; }
  </style>
</head>
<body>
  <h1>Theo dõi cấu hình của thẻ mục tiêu học</h1>
  <p>Mọi dữ liệu là minh họa và chỉ tồn tại trong trang này.</p>
  <h2>Hai thẻ độc lập</h2>
  <div class="cards" id="cards">
    <study-goal id="goal-a" lesson="DOM" minutes="25">
      <p>DOM: mục tiêu 25 phút. Cần JavaScript để đổi cấu hình.</p>
    </study-goal>
    <study-goal id="goal-b" lesson="Sự kiện" minutes="45" paused>
      <p>Sự kiện: mục tiêu 45 phút, đang tạm dừng.</p>
    </study-goal>
  </div>

  <form id="config-form" novalidate>
    <fieldset>
      <legend>Cấu hình thẻ A</legend>
      <label for="lesson-input">Tên bài
        <input id="lesson-input" name="lessonText" value="DOM">
      </label>
      <label for="minutes-input">Phút: số nguyên từ 1 đến 120
        <input id="minutes-input" name="minutesText" inputmode="numeric"
          value="25" aria-describedby="minutes-help">
      </label>
      <p id="minutes-help">Ô này cố ý nhận văn bản để thử cả dữ liệu sai.</p>
      <label><input type="checkbox" name="pausedFlag"> Tạm dừng thẻ A</label>
      <button type="submit">Áp dụng ba thuộc tính</button>
    </fieldset>
  </form>

  <div>
    <button type="button" id="invalid-value">Thử minutes = 12.5</button>
    <button type="button" id="remove-minutes">Bỏ thuộc tính minutes</button>
    <button type="button" id="same-value">Ghi lại đúng chuỗi minutes</button>
    <button type="button" id="read-state">Đọc trạng thái hiện tại</button>
    <button type="button" id="restore">Khôi phục thẻ A ban đầu</button>
  </div>
  <p id="action-status" role="status">Chưa có hành động minh họa.</p>
  <h2>Snapshot chẩn đoán, không tự cập nhật từ console</h2>
  <pre id="snapshot"></pre>
  <noscript><p>JavaScript đang tắt. Chỉ có cấu hình văn bản ban đầu.</p></noscript>

  <script>
    function readMinutes(raw) {
      if (raw === null) return { value: 20, issue: "" };
      const text = raw.trim();
      if (!/^\d+$/.test(text)) {
        return { value: 20, issue: "minutes phải là chuỗi chữ số nguyên từ 1 đến 120." };
      }
      const value = Number(text);
      if (!Number.isInteger(value) || value < 1 || value > 120) {
        return { value: 20, issue: "minutes nằm ngoài miền từ 1 đến 120." };
      }
      return { value, issue: "" };
    }

    const goalTemplate = document.createElement("template");
    goalTemplate.innerHTML = `
      <style>
        :host { display: block; border: 1px solid #677080;
          border-radius: .5rem; padding: 1rem; }
        h3 { margin-block-start: 0; }
        button { font: inherit; padding: .4rem .7rem; }
        button:focus-visible { outline: 3px solid #1b59b8; outline-offset: 3px; }
        .warning { border-inline-start: .3rem solid #855100; padding-inline-start: .7rem; }
        [hidden] { display: none !important; }
      </style>
      <h3></h3>
      <p class="duration"></p>
      <p class="state"></p>
      <p class="warning" hidden></p>
      <button type="button">Yêu cầu minh họa</button>
    `;

    class StudyGoal extends HTMLElement {
      static observedAttributes = ["lesson", "minutes", "paused"];

      constructor() {
        super();
        this._renders = 0;
        const root = this.attachShadow({ mode: "open" });
        root.append(goalTemplate.content.cloneNode(true));
        this._heading = root.querySelector("h3");
        this._duration = root.querySelector(".duration");
        this._state = root.querySelector(".state");
        this._warning = root.querySelector(".warning");
        this._button = root.querySelector("button");
        this._button.addEventListener("click", () => {
          const config = this._readConfig();
          if (config.paused || config.issue !== "") return;
          this.dispatchEvent(new CustomEvent("study-request", {
            bubbles: true,
            composed: true,
            detail: { lesson: config.lesson, minutes: config.minutes }
          }));
        });
      }

      connectedCallback() {
        this._render();
      }

      attributeChangedCallback(name, oldValue, newValue, namespace) {
        if (namespace !== null || oldValue === newValue) return;
        this._render();
      }

      _readConfig() {
        const parsed = readMinutes(this.getAttributeNS(null, "minutes"));
        return {
          lesson: this.getAttributeNS(null, "lesson")?.trim() || "Chưa đặt tên bài",
          minutes: parsed.value,
          paused: this.hasAttributeNS(null, "paused"),
          issue: parsed.issue
        };
      }

      _render() {
        const config = this._readConfig();
        this._renders += 1;
        this._heading.textContent = config.lesson;
        this._duration.textContent = `Mục tiêu hiệu lực: ${config.minutes} phút.`;
        this._warning.hidden = config.issue === "";
        this._warning.textContent = config.issue === "" ? "" :
          `${config.issue} Đang hiển thị dự phòng 20 phút; chưa nhận yêu cầu.`;
        this._state.textContent = config.paused ? "Trạng thái: tạm dừng." :
          config.issue !== "" ? "Trạng thái: cần sửa cấu hình." :
          "Trạng thái: sẵn sàng nhận yêu cầu minh họa.";
        this._button.disabled = config.paused || config.issue !== "";
      }

      _setStringAttribute(name, value) {
        if (this.getAttributeNS(null, name) !== value) {
          this.setAttributeNS(null, name, value);
        }
      }

      get lesson() { return this._readConfig().lesson; }
      set lesson(value) {
        if (typeof value !== "string") throw new TypeError("lesson cần một string.");
        this._setStringAttribute("lesson", value);
      }

      get minutes() { return this._readConfig().minutes; }
      set minutes(value) {
        if (typeof value !== "number" || !Number.isInteger(value)) {
          throw new TypeError("minutes cần một number nguyên.");
        }
        if (value < 1 || value > 120) throw new RangeError("minutes phải từ 1 đến 120.");
        this._setStringAttribute("minutes", String(value));
      }

      get paused() { return this.hasAttributeNS(null, "paused"); }
      set paused(value) {
        if (typeof value !== "boolean") throw new TypeError("paused cần một boolean.");
        if (value) this._setStringAttribute("paused", "");
        else this.removeAttributeNS(null, "paused");
      }

      get snapshot() {
        return { ...this._readConfig(), renders: this._renders };
      }
    }

    customElements.define("study-goal", StudyGoal);

    const primaryGoal = document.getElementById("goal-a");
    const secondaryGoal = document.getElementById("goal-b");
    const configForm = document.getElementById("config-form");
    const actionStatus = document.getElementById("action-status");
    const snapshotOutput = document.getElementById("snapshot");

    function showSnapshot() {
      const inspect = (goal) => ({
        raw: {
          lesson: goal.getAttributeNS(null, "lesson"),
          minutes: goal.getAttributeNS(null, "minutes"),
          paused: goal.getAttributeNS(null, "paused")
        },
        effective: goal.snapshot
      });
      snapshotOutput.textContent = JSON.stringify({
        A: inspect(primaryGoal), B: inspect(secondaryGoal)
      }, null, 2);
    }

    configForm.addEventListener("submit", (event) => {
      event.preventDefault();
      primaryGoal.setAttribute("lesson", configForm.elements.lessonText.value);
      primaryGoal.setAttribute("minutes", configForm.elements.minutesText.value);
      primaryGoal.paused = configForm.elements.pausedFlag.checked;
      showSnapshot();
      actionStatus.textContent = primaryGoal.snapshot.issue === "" ?
        "Đã áp dụng cấu hình thẻ A. Thẻ B không đổi." :
        "Thẻ A có cấu hình chưa hợp lệ. Đọc cảnh báo trong thẻ và sửa số phút.";
    });

    document.getElementById("invalid-value").addEventListener("click", () => {
      primaryGoal.setAttribute("minutes", "12.5");
      showSnapshot();
      actionStatus.textContent = "Đã thử dữ liệu sai trên thẻ A; yêu cầu trong thẻ bị khóa.";
    });

    document.getElementById("remove-minutes").addEventListener("click", () => {
      primaryGoal.removeAttribute("minutes");
      showSnapshot();
      actionStatus.textContent = "Thẻ A dùng mặc định 20 phút vì minutes vắng mặt.";
    });

    document.getElementById("same-value").addEventListener("click", () => {
      const raw = primaryGoal.getAttribute("minutes");
      if (raw === null) {
        actionStatus.textContent = "minutes đang vắng mặt; hãy áp dụng một giá trị trước.";
        return;
      }
      const before = primaryGoal.snapshot.renders;
      primaryGoal.setAttribute("minutes", raw);
      const after = primaryGoal.snapshot.renders;
      showSnapshot();
      actionStatus.textContent = `Lượt render thẻ A trước: ${before}; sau: ${after}.`;
    });

    document.getElementById("read-state").addEventListener("click", () => {
      showSnapshot();
      actionStatus.textContent = "Đã đọc snapshot mới từ hai thẻ.";
    });

    document.getElementById("restore").addEventListener("click", () => {
      configForm.reset();
      primaryGoal.lesson = "DOM";
      primaryGoal.minutes = 25;
      primaryGoal.paused = false;
      showSnapshot();
      actionStatus.textContent = "Đã khôi phục cấu hình ban đầu của thẻ A.";
    });

    document.getElementById("cards").addEventListener("study-request", (event) => {
      if (event.target !== primaryGoal && event.target !== secondaryGoal) return;
      const { lesson, minutes } = event.detail;
      actionStatus.textContent = `Yêu cầu minh họa: ${lesson}, ${minutes} phút. Không có dữ liệu được lưu.`;
    });

    showSnapshot();
  </script>
</body>
</html>
```

### 6.3. Ba phân tích thiết kế quan trọng

**Một nguồn cấu hình, không phải hai bộ trạng thái cạnh tranh.** `_readConfig()` luôn đọc cùng ba thuộc tính. Property getter, render và handler hành động đều dùng nó. Object `snapshot` được tạo mới nên sửa `goal.snapshot.minutes` không đổi cấu hình thật. Bộ đếm `renders` chỉ phục vụ quan sát trong lab, không phải số lần callback của nền tảng hay số thao tác người dùng.

**Cấu trúc ổn định, dữ liệu thay đổi.** Constructor tạo shadow tree và lấy tham chiếu nút một lần. Render không thay cả `innerHTML`, không thêm nút mới, không gắn lại listener và không tự focus. Phần template là chuỗi cố định do tác giả viết; mọi tên bài và nội dung biến đổi đi qua `textContent`, không được phân tích như markup. [MDN: textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent).

**Hành vi khóa đi cùng thông tin nhìn thấy.** Tạm dừng hoặc cấu hình sai làm nút HTML thật nhận `disabled`; thẻ đồng thời nêu trạng thái bằng chữ. Chỉ đổi màu hoặc tự thêm một thuộc tính host tên `paused` không đủ tạo ra hành vi khóa. [MDN: HTMLButtonElement.disabled](https://developer.mozilla.org/en-US/docs/Web/API/HTMLButtonElement/disabled).

### 6.4. Các nhánh ngoại lệ có chủ đích

- Khi `minutes` sai, vẫn hiển thị dự phòng 20 để bố cục có ý nghĩa, nhưng hiện cảnh báo và từ chối hành động. Sửa giá trị hoặc bỏ thuộc tính sẽ phục hồi theo đúng chính sách.
- Khi cả tạm dừng và cấu hình sai cùng tồn tại, câu trạng thái nói tạm dừng, cảnh báo dữ liệu vẫn hiện; nút chỉ được mở khi cả hai nguyên nhân đã hết.
- Khi tên bài vắng/rỗng, dùng “Chưa đặt tên bài”, không bỏ trống hoàn toàn tên tác vụ.
- Khi một thuộc tính không quan sát thay đổi, render của component không bị yêu cầu. Ứng dụng cũng không được dựa vào đầu vào đó để cấu hình thẻ.
- Khi phần tử đang tách khỏi tài liệu, tham chiếu nội bộ vẫn tồn tại; callback của bài có thể cập nhật chúng. Khi nối lại, `connectedCallback()` dựng lại đầu ra từ cấu hình hiện tại, không dựng lại instance.
- Mẫu không hỗ trợ di chuyển giữa các document, form-associated custom element, dữ liệu JSON phức tạp hoặc lưu cấu hình lâu dài. Đừng suy ra các khả năng ấy từ việc lab hoạt động trong một trang.

## 7. Đọc luồng chạy bằng các quan sát có ý nghĩa

### 7.1. Khởi tạo có thuộc tính

Hai thẻ đã có trong markup trước đoạn định nghĩa. Sau khi được nâng cấp, giao diện phải phù hợp cấu hình của mỗi thẻ. Không nên chốt một con số render khởi tạo duy nhất làm tiêu chí thành công: số lần render ở đây là chi tiết cài đặt, và callback cùng connected path đều có thể yêu cầu cập nhật.

Điều cần đối chiếu là A có 25 phút và nút hoạt động, B có 45 phút và nút bị khóa. Những câu kỳ vọng này là hợp đồng của lab; phải chạy thật trên trình duyệt mục tiêu để ghi kết quả quan sát.

### 7.2. Sửa đúng một thuộc tính

Khi A đổi từ `minutes="25"` sang `minutes="30"`, UI A phải thể hiện 30 phút. Không cần bấm “bắt đầu” để kích hoạt render. Cấu hình của B không được đổi vì template có thể dùng chung, nhưng tham chiếu node và dữ liệu của mỗi instance là riêng.

Nếu UI chỉ đổi sau khi tháo rồi gắn lại thẻ, rất có thể logic đang đặt ở `connectedCallback()` nhưng thiếu đường từ callback thuộc tính. Nếu A làm B đổi theo, hãy tìm query selector phạm vi toàn document hoặc biến trạng thái dùng chung ở ngoài class.

### 7.3. Bỏ thuộc tính khác với gán chuỗi rỗng

Bấm “Bỏ thuộc tính minutes”: A chuyển sang mặc định 20, không cảnh báo về phút. Sau đó nhập rỗng trong form và áp dụng: A vẫn có thuộc tính, xuất hiện cảnh báo và khóa yêu cầu. Hai kết quả phân biệt được chứng minh bằng cả `raw.minutes` và `effective.issue`, không chỉ nhìn con số 20.

### 7.4. Thao tác qua property

Sau khi trang đã tải, có thể thử trong console:

```js
const demoGoal = document.getElementById("goal-a");
demoGoal.minutes = 35;
demoGoal.paused = true;
console.log(demoGoal.getAttribute("minutes")); // "35"
console.log(demoGoal.hasAttribute("paused"));  // true

demoGoal.paused = false;
console.log(demoGoal.hasAttribute("paused"));  // false

try {
  demoGoal.minutes = "35";
} catch (error) {
  console.log(error.name); // TypeError theo hợp đồng setter
}
```

Đây là đoạn dùng trên bản demo, không phải hàm kiểm thử độc lập với DOM. Bấm “Đọc trạng thái hiện tại” sau lệnh console để làm mới phần snapshot ở trang. Các ô form là bản nháp chỉnh sửa, không phải bản sao tự đồng bộ hai chiều của mọi thay đổi bên ngoài.

Đặc biệt, `demoGoal.minutes = "35"` và `demoGoal.setAttribute("minutes", "35")` đi qua hai hợp đồng đầu vào khác nhau. Setter nhận number; attribute nhận văn bản. Sự khác nhau có chủ đích này phải được tài liệu hóa, không được gọi là lỗi ngẫu nhiên của trình duyệt.

## 8. Xử lý khi tách khỏi trang và nối lại

Không đặt `if (!this.isConnected) return` vào đầu mọi callback chỉ vì “render chỉ có ích khi nhìn thấy”. Với component này, nội dung nội bộ nhỏ và đồng bộ; cho phép cập nhật lúc detached làm cho trạng thái sẵn sàng trước khi gắn lại.

Đoạn thí nghiệm sau chỉ chạy sau khi demo đã định nghĩa thành công:

```js
const detachedGoal = document.createElement("study-goal");
detachedGoal.setAttribute("lesson", "Bài tạo bằng JavaScript");
detachedGoal.setAttribute("minutes", "40");
console.log(detachedGoal.isConnected); // false
console.log(detachedGoal.snapshot.minutes); // 40

document.getElementById("cards").append(detachedGoal);
// Kỳ vọng: thẻ mới trình bày 40 phút, không cần thay minutes thêm lần nữa.
detachedGoal.remove();
```

Getter đúng chưa đủ chứng minh render đúng: trong bài, getter tính lại từ thuộc tính nên có thể trả 40 ngay cả khi ai đó làm hỏng đường render. Cần quan sát nội dung hiển thị sau khi gắn, hoặc dùng kiểm thử tích hợp có truy cập shadow tree để đối chiếu. Đây là ví dụ cho nguyên tắc: **đầu ra dùng kiểm thử phải phù hợp điều đang muốn chứng minh**.

Các component có đo kích thước, canvas, observer hoặc tài nguyên gắn document có thể cần trì hoãn một phần công việc tới lúc connected. Khi đó hãy tách “đọc/chuẩn hóa cấu hình” khỏi “áp dụng công việc cần kết nối”, đồng thời có đường render khi nối lại. Không sao chép chính sách detached của lab thành công thức cho mọi tài nguyên.

Listener trong lab chỉ gắn lên nút nằm trong shadow tree của chính instance, một lần tại constructor. Không có listener trên `window`/`document`, timer hay observer bên ngoài cần bật/tắt theo phiên kết nối. Nếu thêm các tài nguyên đó, phải bổ sung quyền sở hữu và cleanup, không dựa vào việc callback thuộc tính tự quản lý chúng.

## 9. Phản chiếu, hiệu năng và tác dụng phụ

### 9.1. Guard chỉ giải quyết đúng vấn đề của nó

`oldValue === newValue` tránh render cho hai chuỗi bằng nhau. Nó không gộp `"025"` với `"25"`, không biến ba lần ghi thành một giao dịch và không phát hiện toàn bộ thay đổi ngữ nghĩa của mọi trường.

Có thể thêm so sánh cấu hình hiệu lực để tránh viết DOM khi `"025"` đổi thành `"25"`. Nhưng lúc đó cần quyết định cảnh báo, giá trị thô và thông tin chẩn đoán có phụ thuộc cách viết không. Chỉ tối ưu sau khi có tiêu chí đúng, thay vì thêm một cache dễ lệch mà chưa đo được chi phí thật.

### 9.2. Render không phải nơi phát mọi thông báo

Nếu callback phát một sự kiện nghiệp vụ mỗi lần cấu hình đổi, khởi tạo từ HTML hoặc cập nhật của ứng dụng có thể bị hiểu nhầm thành yêu cầu người dùng. Ví dụ tách `study-request` khỏi render để tránh nhập nhằng đó.

Tương tự, việc một câu trong thẻ đổi không có nghĩa phải đọc lại toàn bộ thẻ qua live region. Trang chỉ có vùng status cho kết quả hành động của người dùng, không đặt toàn bộ shadow tree thành thông báo tự động. Thiết kế thông báo cần cân nhắc ngữ cảnh và mức gián đoạn; có role trong DOM chưa chứng minh tổ hợp trình duyệt/trình đọc màn hình đã thông báo như mong muốn. [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

### 9.3. Lỗi callback không phải kiểm tra đầu vào của caller

Nếu API công khai muốn từ chối số phút sai bằng exception, setter là nơi kiểm tra trước khi ghi. Không thiết kế theo kỳ vọng rằng exception bên trong lifecycle callback chắc chắn sẽ được caller của `setAttribute()` bắt bằng `try/catch` như exception từ setter thông thường. Callback reactions có cách báo lỗi riêng của nền tảng. [WHATWG HTML: reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions).

Bởi vậy, bài chọn hai đường rõ ràng: setter sai thì không đổi thuộc tính và ném lỗi; attribute sai vẫn là dữ liệu quan sát được, UI hiện cảnh báo và không nhận hành động. Dữ liệu đến từ markup không bị “chữa” bằng một exception muộn rồi để giao diện nửa cập nhật.

## 10. Kế hoạch kiểm thử theo từng lớp bằng chứng

### 10.1. Lớp hàm và logic ứng dụng

Thử riêng `readMinutes()` với ít nhất: `null`, `""`, `" "`, `"1"`, `"120"`, `"0"`, `"121"`, `"025"`, `" 30 "`, `"12.5"`, `"1e2"`, `"-2"`, `"abc"` và chuỗi số rất dài. Đối chiếu cả value lẫn issue. Giá trị 20 có thể là mặc định hợp lệ hoặc dự phòng không hợp lệ; chỉ so sánh value sẽ bỏ sót lỗi hợp đồng.

Mock có kiểm soát có thể thử setter có ghi quá nhiều không, render có ghi ngược vào host không và handler có từ chối cấu hình sai không. Nhưng nếu mock tự gọi `attributeChangedCallback()`, nó không chứng minh trình duyệt thật sẽ gọi đúng lúc. Kết quả phải ghi là kiểm thử logic bằng mock, không gọi là đã xác minh lifecycle native.

### 10.2. Lớp tích hợp trình duyệt

| Ca | Thao tác trên bản demo mới | Điều cần quan sát |
|---|---|---|
| Khởi tạo | Tải trang, chưa bấm gì | A: 25, hoạt động; B: 45, tạm dừng |
| Cập nhật thường | Đặt A 30 bằng form | Văn bản, getter và thuộc tính của A nhất quán; B không đổi |
| Bỏ cấu hình | Bỏ `minutes` | Raw là null, hiệu lực 20, không cảnh báo phút |
| Rỗng | Áp dụng ô phút rỗng | Raw là chuỗi rỗng, có cảnh báo, nút A khóa |
| Sai cú pháp | Bấm dữ liệu 12.5 | Không nhận sự kiện yêu cầu từ A |
| Phục hồi | Khôi phục hoặc áp dụng 30 | Cảnh báo biến mất và nút hoạt động nếu không paused |
| Cờ hiện diện | Đặt `paused="false"` bằng console | Theo hợp đồng bài, vẫn tạm dừng |
| Bỏ cờ | Gán property paused false | Không còn thuộc tính, trạng thái hoạt động nếu phút hợp lệ |
| Bằng nhau | Ghi lại đúng chuỗi phút đang có | Số render không tăng vì guard của bài |
| Không quan sát | Đặt `data-note` trên A | Không tăng render vì đầu vào ấy không được quan sát |
| Detached | Tạo/cấu hình trước append | Khi gắn, thẻ thể hiện cấu hình mới |
| Kết nối lại | Tháo/gắn cùng instance nhiều lần | Một lần kích hoạt tạo một yêu cầu, không nhân listener |

Ghi tên/phiên bản trình duyệt, hệ điều hành, cách mở tệp và trạng thái ban đầu. Không dùng riêng bộ đếm render để kết luận callback native không chạy. Nó chỉ đếm những lần `_render()` của phiên bản bài hiện tại được gọi.

### 10.3. Bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab đi qua form và các nút. Kiểm tra viền focus còn thấy, nút tạm dừng không hành động, sau sửa dữ liệu không tự nhảy focus tới thẻ và mọi cảnh báo đều có chữ. Thử Enter/Space với nút được bật bằng thao tác bàn phím thật, không thay bằng `element.click()` rồi coi là tương đương.

Với trình đọc màn hình mục tiêu, kiểm tra tên và trạng thái nút, thứ tự đọc hai thẻ và câu kết quả trong status sau hành động. Ghi riêng tổ hợp đã thử và điều đã nghe/thao tác được. Việc kiểm tra cấu trúc DOM, syntax JavaScript hoặc gọi handler bằng mock không phải bằng chứng cho thông báo AT hay kết luận tuân thủ WCAG toàn trang.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể gặp | Hướng sửa trong phạm vi bài |
|---|---|---|
| Callback không chạy | Đặt `observedAttributes` lên instance hoặc sai tên | Khai báo static trước define và đối chiếu tên chữ thường |
| Thêm tên vào mảng sau define không có tác dụng mong đợi | Nhầm danh sách định nghĩa với cấu hình động | Thiết kế danh sách ổn định; thay implementation theo quy trình định nghĩa phù hợp |
| Gán property không làm UI đổi | Chưa có setter phản chiếu hoặc own property đã che setter | Công bố thời điểm API sẵn sàng; dùng setter đúng và xử lý pre-upgrade riêng nếu cần |
| Tắt tạm dừng bằng chuỗi false nhưng nút vẫn khóa | Hợp đồng là cờ hiện diện | Bỏ thuộc tính hoặc gán boolean false qua property |
| Thuộc tính vắng bị hiểu thành 0 | Ép `null` bằng Number quá sớm | Phân biệt null trước khi phân tích |
| Callback xóa thuộc tính làm code đọc `.trim()` lỗi | Không xét newValue null | Phân tích qua hàm nhận chuỗi/null và chính sách thiếu |
| Một thay đổi gây chuỗi callback lặp | Callback gọi setter, setter lại ghi thuộc tính | Chọn một chiều phản chiếu; render không viết đầu vào |
| UI chỉ cập nhật sau tháo/gắn | Chỉ render trong connected | Nối callback thuộc tính với đường render phù hợp |
| Các thẻ đổi cùng nhau | Query hoặc trạng thái nội bộ dùng chung | Giữ tham chiếu trong shadow root riêng mỗi instance |
| Kiểm thử getter qua nhưng UI sai | Getter tính lại, đường render hỏng | Thêm kiểm thử đầu ra hiển thị và trạng thái nút |
| Cấu hình sai nhưng vẫn có yêu cầu | Handler không kiểm tra điều kiện hiệu lực | Chặn trong handler và đồng bộ native disabled |
| Báo “đã thử bàn phím/AT” sau một mock | Nhầm tầng bằng chứng | Ghi đúng lớp đã chạy và giữ phần native/AT chưa thử riêng |

Đừng chỉ đếm số dòng trong callback rồi kết luận nó đơn giản. Một callback ba dòng vẫn có thể gọi setter tạo vòng. Hãy vẽ cả đường đọc/ghi và tìm điểm nào được phép thay đổi đầu vào.

## Bài thực hành

Các bài dùng dữ liệu hư cấu và làm độc lập trên bản sao mới của tệp demo. Ghi đầu vào, kết quả kỳ vọng và lớp kiểm thử trước khi sửa mã; các kết quả dự kiến dưới đây chưa phải quan sát native.

### Bài 1. Bảng phân tích số phút

Lập bảng kết quả cho `null`, `""`, `"0"`, `"060"`, `" 60 "`, `"60.0"`, `"120"` và `"121"`. Mỗi hàng phải có giá trị hiệu lực, có/không cảnh báo và khả năng nhận yêu cầu khi `paused` vắng mặt. Giải thích vì sao hai hàng cùng giá trị 20 vẫn có thể có khả năng hành động khác nhau.

### Bài 2. Thêm mức ưu tiên có tập từ khóa

Thêm thuộc tính `priority` chỉ nhận `normal` và `high`. Thiếu hoặc rỗng dùng normal; giá trị khác phải hiện một cảnh báo riêng. Priority chỉ đổi câu mô tả, không thay số phút và không tự gửi yêu cầu. Bổ sung vào danh sách quan sát ngay trong định nghĩa class.

Đầu ra cần có: hợp đồng rõ ràng cho khoảng trắng/chữ hoa, phần hiển thị bằng chữ và ít nhất năm ca thử, trong đó có xóa thuộc tính và một giá trị sai. Chọn, công bố và thực hiện nhất quán chính sách ưu tiên sai có khóa yêu cầu hay chỉ cảnh báo. Không dùng logic cờ hiện diện của paused cho tập từ khóa này.

### Bài 3. Chứng minh không chia sẻ nhầm instance

Đổi A thành bài “Web Components”, 35 phút; giữ B 45 phút tạm dừng. Tháo/gắn A ba lần rồi kích hoạt nút A một lần. Ghi ít nhất bốn bằng chứng: raw của A, raw của B, trạng thái nút B và số sự kiện nhận từ một lần kích hoạt A. Phân biệt phép gọi `click()` với thao tác bàn phím thật trong báo cáo.

### Bài 4. Giữ nguyên đầu vào khi setter từ chối

Bắt đầu với A 25 phút. Thử gán property `minutes` lần lượt bằng string `"30"`, số 0, số 30.5 và số 30. Với từng bước, ghi loại lỗi nếu có, raw attribute và giá trị hiệu lực sau thao tác. Sau đó sửa `minutes` trên object lấy từ getter `snapshot` và kiểm tra cấu hình thật có đổi không.

### Bài 5. Thiết kế kiểm thử không nói quá bằng chứng

Một đồng đội báo “mock gọi callback thành công nên mọi trình duyệt đều hỗ trợ tốt và AT đã đọc đúng”. Viết lại báo cáo thành ba phần: logic đã thử bằng mock; kế hoạch tích hợp còn phải chạy; kế hoạch bàn phím/AT còn phải chạy.

Mỗi phần phải nêu một điều có thể kết luận và một điều chưa thể kết luận. Thêm ca minutes bị xóa, paused hiện diện với chuỗi false và phần tử cấu hình lúc detached. Các lượt chưa chạy phải có trạng thái riêng, không ghi PASS dựa trên dự đoán.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Đầu vào minutes | Giá trị hiệu lực | Cảnh báo phút | Nhận yêu cầu khi không paused |
|---|---:|---|---|
| null | 20 | Không | Có |
| Chuỗi rỗng | 20 | Có | Không |
| "0" | 20 | Có | Không |
| "060" | 60 | Không | Có |
| " 60 " | 60 | Không | Có |
| "60.0" | 20 | Có | Không |
| "120" | 120 | Không | Có |
| "121" | 20 | Có | Không |

Chỉ null biểu thị chấp nhận mặc định. Chuỗi rỗng là dữ liệu đã cung cấp nhưng không đúng cú pháp; `Number()` chuyển được một chuỗi không có nghĩa bộ phân tích của hợp đồng nhận nó. Vì vậy phải đối chiếu cả value và issue; chỉ kiểm tra số 20 sẽ bỏ sót việc handler đang phải từ chối hành động.

### Đáp án bài 2

Một chính sách đáp ứng đề: cắt khoảng trắng ngoài, phân biệt hoa/thường; thiếu/rỗng dùng normal; từ khóa sai dùng normal và cảnh báo **không khóa** yêu cầu. Như vậy cấu hình phút sai hoặc paused vẫn khóa như cũ, còn ưu tiên chỉ là thông tin mô tả.

Thêm `"priority"` vào `static observedAttributes` trước lần define mới của trang. Đặt hàm sau cạnh `readMinutes()`:

```js
function readPriority(raw) {
  const text = raw === null ? "" : raw.trim();
  if (text === "" || text === "normal") return { value: "normal", issue: "" };
  if (text === "high") return { value: "high", issue: "" };
  return { value: "normal", issue: "priority chỉ nhận normal hoặc high." };
}
```

Thay toàn bộ hai phương thức dưới trong class. Không thay handler: nó vẫn chỉ khóa vì phút sai hoặc paused, đúng chính sách vừa công bố. Không thêm đường ghi attribute từ render.

```js
_readConfig() {
  const parsed = readMinutes(this.getAttributeNS(null, "minutes"));
  const priority = readPriority(this.getAttributeNS(null, "priority"));
  return {
    lesson: this.getAttributeNS(null, "lesson")?.trim() || "Chưa đặt tên bài",
    minutes: parsed.value,
    paused: this.hasAttributeNS(null, "paused"),
    issue: parsed.issue,
    priority: priority.value,
    priorityIssue: priority.issue
  };
}

_render() {
  const config = this._readConfig();
  this._renders += 1;
  this._heading.textContent = config.lesson;
  this._duration.textContent = `Mục tiêu hiệu lực: ${config.minutes} phút.`;
  const warnings = [];
  if (config.issue !== "") {
    warnings.push(`${config.issue} Đang hiển thị dự phòng 20 phút; chưa nhận yêu cầu.`);
  }
  if (config.priorityIssue !== "") warnings.push(config.priorityIssue);
  this._warning.hidden = warnings.length === 0;
  this._warning.textContent = warnings.join(" ");
  const state = config.paused ? "Trạng thái: tạm dừng." :
    config.issue !== "" ? "Trạng thái: cần sửa cấu hình." :
    "Trạng thái: sẵn sàng nhận yêu cầu minh họa.";
  const priorityText = config.priority === "high" ? "cao" : "bình thường";
  this._state.textContent = `${state} Ưu tiên: ${priorityText}.`;
  this._button.disabled = config.paused || config.issue !== "";
}
```

Đây là các **phương thức thay vào class**, không phải script độc lập. Getter snapshot vốn trải toàn bộ `_readConfig()` nên tự có priority và priorityIssue; không cần giữ thêm nguồn trạng thái. Trong bản bài tập này chưa thêm property priority hoặc ô chỉnh priority vào form; thử attribute bằng console sau khi trang đã định nghĩa.

| Raw priority | Hiệu lực | Cảnh báo ưu tiên | Với 25 phút, không paused |
|---|---|---|---|
| Không có / vừa xóa | normal | Không | Nút hoạt động |
| Chuỗi rỗng | normal | Không | Nút hoạt động |
| "normal" | normal | Không | Nút hoạt động |
| "high" | high | Không | Nút hoạt động |
| " high " | high | Không | Nút hoạt động |
| "HIGH" | normal | Có | Nút vẫn hoạt động |
| "urgent" | normal | Có | Nút vẫn hoạt động |

Thử thêm minutes sai cùng priority sai: cảnh báo phải chứa hai nguyên nhân và nút bị khóa do phút sai. Sửa riêng priority không được vô tình mở nút. Thử đặt/xóa priority không được tạo study-request; chỉ kích hoạt nút hợp lệ mới phát yêu cầu. Nếu chọn chính sách ưu tiên sai cũng khóa, phải đổi cả disabled và guard handler, không chỉ một trong hai.

### Đáp án bài 3

Trên bản mới, gán A `lesson = "Web Components"` và `minutes = 35` sau define. Giữ `paused = false` cho A; không ghi B. Tháo/gắn **cùng đối tượng A**, không tạo lại element ba lần. Sau đó đối chiếu:

1. Raw A: lesson là “Web Components”, minutes là "35", paused ở namespace null vắng mặt.
2. Raw B: lesson vẫn “Sự kiện”, minutes vẫn "45", paused vẫn hiện diện.
3. Nút trong shadow root A mở, nút B vẫn disabled; đầu ra văn bản của A là 35, B là 45.
4. Gắn một listener đếm study-request tại cards trước **một** lần kích hoạt A: kỳ vọng tăng đúng 1, detail gồm tên mới và số 35. Tháo listener chẩn đoán sau thử để tránh lần chạy sau tự nhân số đếm.

Listener nội bộ gắn một lần trong constructor nên reconnect không tự nhân nó. Nếu kết quả tăng theo số lần nối, tìm việc đăng ký lặp chứ không chữa bằng chia số đếm. Một phép `click()` trên nút có thể kiểm tra đường hành động tổng hợp, nhưng báo cáo bàn phím vẫn là NOT_RUN cho đến khi đã thử Tab/Enter/Space thật. Kiểm tra nút và văn bản riêng vì snapshot getter đúng chưa chứng minh render đúng.

### Đáp án bài 4

| Lần gán tiếp nối | Kết quả | Raw minutes sau đó | Hiệu lực |
|---|---|---|---:|
| string "30" | TypeError | "25" | 25 |
| number 0 | RangeError | "25" | 25 |
| number 30.5 | TypeError | "25" | 25 |
| number 30 | Không lỗi | "30" | 30 |

Setter kiểm tra trước `_setStringAttribute()`, nên ba lần từ chối không làm host thoáng nhận giá trị sai. Phân loại 30.5 là TypeError do hợp đồng của chính setter yêu cầu number nguyên ngay nhánh đầu, không phải quy tắc exception chung cho mọi API.

Lấy `const copy = primaryGoal.snapshot` rồi gán `copy.minutes = 99`. Snapshot mới và raw của A vẫn là 30 và "30"; getter tạo object mới từ đầu vào hiện tại. Sửa object kết quả không phải một API ghi cấu hình.

### Đáp án bài 5

Một báo cáo trung thực có thể viết:

- **Logic mock đã chạy:** xác nhận các ca cụ thể của bộ phân tích, setter hoặc handler bằng dữ liệu/khẳng định đã ghi; ví dụ null cho mặc định, phút sai bị từ chối, paused hiện diện khóa đường hành động. Kết luận chỉ áp dụng logic trong mô hình đã dựng; không chứng minh engine tự gọi callback theo thứ tự đúng. Nếu chưa thực sự chạy cả ca nào thì ghi NOT_RUN, không sao chép PASS từ mẫu báo cáo này.
- **Tích hợp native còn phải chạy — NOT_RUN:** ghi trình duyệt/phiên bản và thử bỏ minutes, minutes rỗng, paused="false", cấu hình detached rồi append, ghi cùng chuỗi và nối lại. Quan sát attribute, văn bản, disabled và sự kiện; không dùng riêng getter để xác nhận UI hoặc số render để suy ra số reactions.
- **Bàn phím/AT còn phải chạy — NOT_RUN:** thử Tab/Shift+Tab và Enter/Space, tên/trạng thái các nút, vị trí focus sau đổi cấu hình, thông báo status bằng tổ hợp trình duyệt/trình đọc màn hình đã chọn. Mock không xác nhận việc người thật hoàn thành tác vụ hay một công cụ hỗ trợ đã đọc câu mong đợi; kết luận tuân thủ WCAG toàn trang cần phạm vi đánh giá riêng.

Báo cáo nên kèm điều kiện ban đầu và dữ liệu từng ca để người khác tái hiện, thay vì gộp mọi lớp thành một chữ “hỗ trợ tốt”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao sửa mảng observedAttributes sau define không phải cách bật thêm một đầu vào động cho định nghĩa đang dùng?
2. Tên thuộc tính có trong danh sách quan sát đã đủ để lab chấp nhận thay đổi từ mọi namespace chưa?
3. Một lần ghi cùng chuỗi có thể cho render không tăng; có được kết luận callback native không xảy ra không?
4. Vì sao không đặt việc phát study-request vào _render(), dù render biết được số phút hợp lệ?
5. Xóa minutes và gán minutes rỗng đều có thể hiển thị 20; cần quan sát thêm gì để biết trạng thái đúng?
6. Constructor và các hàm đọc đã đúng có đủ để mặc định bỏ qua mọi cập nhật khi detached không? Khi nào cần chính sách khác?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Danh sách đã được lấy vào định nghĩa lúc đăng ký. Muốn thay giao diện cấu hình phải thiết kế và kiểm tra phiên bản định nghĩa phù hợp; sửa mảng JS không biến nó thành bộ lọc sống. Đó là lý do cần chốt danh sách trước define.
2. Chưa. Lab chỉ dùng namespace null; callback bỏ qua namespace khác, hàm đọc/setter cũng chọn null tường minh. Nhất quán cả đầu đọc và ghi mới giữ được hợp đồng; có tên giống nhau không đủ xác định cùng một thuộc tính.
3. Không. Guard oldValue bằng newValue có thể dừng ở đầu callback. Render là chi tiết của ứng dụng; cần phép quan sát đúng lớp trước khi nói về engine.
4. Render còn chạy vì khởi tạo hoặc cấu hình từ ứng dụng, không riêng thao tác người dùng. Phát tại đó có thể tạo yêu cầu ngoài ý định; handler riêng đọc lại cấu hình và kiểm tra điều kiện trước khi phát.
5. Cần phân biệt raw null với chuỗi rỗng, issue có rỗng không và trạng thái/hành vi nút. Số 20 ở trường hợp sai chỉ là dự phòng hiển thị, không phải sự cho phép hành động.
6. Không. Lab cập nhật được các node nội bộ ổn định khi detached và render lại khi connected. Component cần kích thước, observer hoặc tài nguyên document phải tách phần chuẩn hóa cấu hình khỏi việc cần kết nối và có cleanup/quyền sở hữu; không dùng một guard chung làm mất cập nhật.

</details>

## Checklist trước khi xuất bản

- [ ] Danh sách static được chốt trước define và chỉ chứa tên đầu vào công khai cần thiết.
- [ ] Callback dùng đúng tên/giá trị cũ/mới/namespace và có chính sách null rõ ràng.
- [ ] Các đường đọc, ghi và lọc namespace cùng chọn tập thuộc tính mà hợp đồng công bố.
- [ ] Phân biệt thiếu, rỗng, sai cú pháp và ngoài miền, thử cả biên 1/120 cùng 0/121.
- [ ] Cờ paused được xử lý theo hiện diện; không dùng chuỗi false để tắt cờ.
- [ ] Setter từ chối kiểu/miền sai trước khi ghi; thử cả trạng thái sau lần từ chối.
- [ ] Render không ghi lại host, không gắn lại listener và không tự phát hành động.
- [ ] Văn bản, cảnh báo, disabled và guard handler thống nhất với cấu hình hiệu lực.
- [ ] Hai instance không làm đổi trạng thái của nhau; snapshot không trở thành API ghi ngầm.
- [ ] Ca thiếu/rỗng/sai, cùng chuỗi, detached và nối lại có kết quả kỳ vọng riêng.
- [ ] Tên bài động đi qua textContent, không phân tích dữ liệu biến đổi thành markup.
- [ ] Báo cáo tách logic/mock, tích hợp native, bàn phím và AT; phần chưa chạy không ghi PASS.

## 11. Điểm cần mang theo

`observedAttributes` quyết định tập đầu vào mà custom element nhận theo cơ chế callback. Chất lượng của component còn phụ thuộc hợp đồng dữ liệu, chiều phản chiếu và cách kiểm tra đầu ra.

Với mẫu của bài, có thể lần theo một đường duy nhất từ cấu hình văn bản đến hành vi: đọc thuộc tính, phân tích thành cấu hình, cập nhật nút nội bộ và kiểm tra cùng cấu hình trước hành động. Thuộc tính sai không bị giấu, property sai không được ghi trước khi từ chối, render không phát yêu cầu và không ghi vòng về host.

Khi áp dụng vào ứng dụng lớn hơn, hãy giữ những ranh giới đó trước khi thêm batching, persistence hoặc công việc bất đồng bộ. Tối ưu một đường dữ liệu rõ ràng dễ kiểm chứng hơn vá một vòng đồng bộ đã có nhiều nguồn sự thật.

## Tài liệu tham khảo

- [WHATWG HTML — Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html): nguồn chuẩn cho registry, danh sách quan sát, nâng cấp và callback reactions; đối chiếu phần Requirements khi viết constructor.
- [WHATWG DOM — Attribute changes](https://dom.spec.whatwg.org/#concept-element-attributes-change): đối chiếu các tham số và xử lý thay đổi thuộc tính, kể cả trường hợp giá trị bằng nhau.
- [WHATWG HTML — Boolean attributes](https://html.spec.whatwg.org/multipage/common-microsyntaxes.html#boolean-attributes): mô hình hiện diện/vắng mặt làm nền cho hợp đồng paused của ví dụ.
- [MDN — getAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getAttribute) và [toggleAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/toggleAttribute): tra hành vi chuỗi/null và thao tác cờ hiện diện.
- [MDN — Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements): tổng quan cách khai báo và dùng các lifecycle callback.
- [WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): cân nhắc thông báo kết quả hành động mà không thay focus; không thay cho kiểm thử AT thực tế.
