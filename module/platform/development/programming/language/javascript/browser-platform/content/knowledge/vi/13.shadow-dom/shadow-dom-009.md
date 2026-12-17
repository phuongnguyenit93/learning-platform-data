# Quản lý tiêu điểm, delegatesFocus và khả năng tiếp cận

> **Trọng tâm bài học:** Chọn đúng đích tiêu điểm và đọc đúng phạm vi quan sát khi component dùng Shadow DOM. **Nguyên tắc cốt lõi:** Tách ủy quyền của nền tảng khỏi API theo tác vụ, rồi xác nhận riêng logic ứng dụng, hành trình bàn phím và trải nghiệm công nghệ hỗ trợ.

## Mục tiêu học tập

- Phân biệt document.activeElement với shadowRoot.activeElement và giới hạn snapshot.
- So sánh host.focus, click, Tab và API focusInput mà không gộp thành một cơ chế.
- Thiết kế API đến đúng điều khiển, có kết quả thành công/thất bại kiểm tra được.
- Xử lý khóa/ẩn nội dung mà không mất điểm tiếp tục hoặc giành focus vô cớ.
- Liên kết nhãn trong đúng root và giữ dấu chỉ trên điều khiển thật.
- Lập ca kiểm tra tách mã/mocks, native browser/bàn phím và AT; ghi rõ phần chưa chạy.

## 1. Bối cảnh và kiến thức chuẩn bị

Một component có thể giấu cấu trúc triển khai trong shadow tree nhưng không được làm người dùng mất dấu nơi đang nhập liệu. Nếu một thẻ chứa ô nhập và nút, câu hỏi quan trọng không phải chỉ là “host có focus chưa?”, mà là “phím tiếp theo sẽ tác động lên điều khiển nào, người dùng có nhìn thấy điều đó không, và có đi tiếp được không?”.

Bài học thuộc phạm vi JavaScript chạy trong trình duyệt. Bạn cần biết custom element, `attachShadow()`, DOM event và ý nghĩa cơ bản của `tabindex`. Ta chỉ dùng dữ liệu hư cấu, không gửi mạng, không lưu trình duyệt và không cài thư viện. Đích của bài là một hợp đồng tiêu điểm có thể kiểm tra được, không phải một hàm quét mọi phần tử trên Internet.

Sau bài này, bạn có thể giải thích hai lớp `activeElement`, lựa chọn khi nào dùng `delegatesFocus`, xây dựng API đưa focus vào đúng điều khiển, và viết kế hoạch kiểm tra bàn phím/công nghệ hỗ trợ mà không đánh đồng với kiểm thử logic. Bản chạy minh họa không phải chứng nhận tuân thủ WCAG.

## 2. Nhìn tiêu điểm từ đúng phạm vi

Khi ô nhập trong shadow tree đang nhận focus, `document.activeElement` có thể cho bạn host, còn `shadowRoot.activeElement` cho điều khiển bên trong. Đây là hai phép nhìn theo phạm vi, không phải hai người dùng cùng gõ ở hai nơi. Khi đọc log, luôn ghi cả phạm vi lẫn giá trị. [HTML Standard: focus management APIs](https://html.spec.whatwg.org/multipage/interaction.html#focus-management-apis)

Trong lab của bài, quy ước:

| Tên quan sát | Câu hỏi của lab | Không tự suy ra |
| --- | --- | --- |
| `documentActive` | Trang đang nhìn thấy phần tử nào ở ranh giới tài liệu? | Điều khiển sâu nhất trong mọi cây |
| `rootActive` | Root do thẻ sở hữu đang nhìn thấy phần tử nào? | Tên mà trình đọc màn hình chắc chắn sẽ đọc |
| `inputFocused` | Chính ô tên của instance này đang là active element của root? | Người dùng có thấy viền focus hay không |
| `delegatesFocus` | Root báo cấu hình ủy quyền nào? | Mọi phương thức đi vào thẻ có cùng một đích |

Giả sử snapshot cho kết quả `documentActive: "focus-card-auto#delegated"` và `rootActive: "input#name"`. Bạn có thể nói ô tên của thẻ ủy quyền đang nhận focus trong phép quan sát của lab. Không nên báo lỗi vì trang không trả trực tiếp `input#name`.

Ngược lại, `documentActive` là host nhưng `rootActive` bằng `null` có thể là một điểm dừng ngay trên host trong phép thử thẻ không ủy quyền. Đừng sửa ngay bằng cách gọi `input.focus()` trên mọi sự kiện `focusin`. Làm vậy biến một quan sát thành vòng phản ứng chiếm focus, khiến nút bên trong khó dùng.

Trong bài này hai root đều `open` để dễ học. Với component dùng root `closed`, bên sử dụng không nên phụ thuộc việc mò vào cấu trúc. Hợp đồng công khai như `focusInput()` và snapshot chẩn đoán giới hạn vẫn hữu ích. Không suy từ `host.shadowRoot === null` rằng thẻ không có điều khiển bên trong, và không coi `closed` là cơ chế phân quyền. Đó cũng không phải lý do để tìm đường đi vòng qua hợp đồng component.

## 3. delegatesFocus là cấu hình nền tảng, không phải bộ định tuyến tác vụ

Root được tạo bằng `attachShadow({ mode: "open", delegatesFocus: true })`; giá trị mặc định của tùy chọn là `false`, và getter trên root cho biết cấu hình. Chọn cấu hình khi tạo root, không thiết kế một checkbox giả vờ đổi getter chỉ đọc sau đó. [DOM Standard: ShadowRoot và attachShadow](https://dom.spec.whatwg.org/#interface-shadowroot)

Các cách đi vào component cần được thử riêng:

| Cách đi vào | Câu hỏi phải đặt trong lab |
| --- | --- |
| Gọi `host.focus()` | Root có ủy quyền không; đích thích hợp hiện còn hoạt động không? |
| Bấm chuột vào vùng không phải điều khiển của host | Trình duyệt/nền tảng xử lý đường click thế nào? |
| Bấm trực tiếp ô nhập hoặc nút bên trong | Điều khiển được chỉ rõ có nhận focus và hoạt động đúng không? |
| Tab hoặc Shift+Tab | Có đi qua các điều khiển theo hành trình có nghĩa và thoát ra được không? |
| Gọi `focusInput()` do ta tự viết | API có đưa đến đúng ô tên, hay trả thất bại mà không đánh lừa bên gọi? |

Không diễn giải ủy quyền thành “luôn gọi focus vào input đầu tiên”. Thuật toán chọn đích, điều kiện của đích và đường điều hướng tuần tự không đồng nhất. Một ô bị `disabled`, một đích đã nhận focus trong root, hoặc một phần tử chỉ nhận focus bằng script đều là lý do phải kiểm tra nhánh thực tế. [HTML Standard: focus processing model](https://html.spec.whatwg.org/multipage/interaction.html#focus-processing-model)

Trong thiết kế của lab, ta không dựa vào sự trùng hợp của thứ tự node để triển khai lệnh nghiệp vụ “đến ô tên”. Lệnh đó có API riêng gọi thẳng ô tên. Các nút mang nhãn “thử host.focus” chỉ là dụng cụ quan sát hành vi nền tảng.

Một khác biệt hữu ích cần tự kiểm tra: phần tử có `tabindex="-1"` có thể nhận focus bằng script, nhưng không phải điểm dừng Tab thông thường. Đặt một đích như vậy trước ô nhập có thể làm phép thử ủy quyền bằng script khác với hành trình Tab. Đừng đưa thay đổi này vào bản chạy chính nếu bạn không có nhu cầu thực sự; hãy làm trên bản sao cho bài tập. [MDN: delegatesFocus](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/delegatesFocus)

Không có bộ chọn CSS ngắn nào trong bài được quảng cáo là thuật toán tìm mọi phần tử focusable. Ta chỉ điều khiển những node do chính component tạo, với vai trò đã biết.

## 4. Thiết kế đường vào và đường ra trước khi viết handler

Lab có hai thẻ giống nhau về nội dung: thẻ thường và thẻ ủy quyền. Mỗi thẻ gồm nhãn, ô tên và nút Áp dụng. Host có `tabindex="0"` để chủ ý quan sát sự khác nhau; đây là lựa chọn của phòng thí nghiệm, không phải quy tắc “mọi custom element đều cần tabindex”. Khi đưa component thật vào sản phẩm, bỏ điểm dừng thừa nếu nó không phục vụ tác vụ nào.

Hợp đồng của bản chạy:

| Hành động | Ý định focus | Ý định dữ liệu |
| --- | --- | --- |
| Trang vừa tải | Không tự chuyển focus | Chưa áp dụng tên nào |
| Thử `host.focus()` | Đi qua cơ chế nền tảng để quan sát | Không thay nội dung đã áp dụng |
| Đến ô tên qua API | Đích cụ thể là ô tên còn hoạt động | Không thay giá trị |
| Áp dụng | Giữ vị trí hiện tại, không chuyển về đầu thẻ | Hiển thị tên bằng văn bản |
| Khóa hai ô tên | Không để focus mắc trên ô vừa khóa nếu API được gọi khi ô còn nhận focus | Giữ nội dung ô, không tự xóa |
| Ẩn vùng thẻ từ nút bên ngoài | Focus tiếp tục ở nút điều khiển bên ngoài | Giữ instance và dữ liệu |
| Hiện lại vùng thẻ | Không tự giành focus | Khôi phục khả năng tương tác theo trạng thái cũ |

### Luồng quyết định của ứng dụng

Sơ đồ không thay thế thuật toán focus native. Bộ điều khiển trang kiểm tra vùng hiện; component kiểm tra kết nối, trạng thái ô và kết quả trong root của nó.

```mermaid
flowchart TD
  A["Hành động hoặc cập nhật"] --> B{"Có lệnh chuyển focus rõ ràng?"}
  B -->|"Không"| C["Giữ node và vị trí người dùng"]
  B -->|"Có"| D{"Thử host hay đến ô tên?"}
  D -->|"Thử host"| E["Đặt điểm xuất phát ngoài rồi gọi host.focus"]
  D -->|"Đến ô tên"| F{"Vùng hiện, instance nối và ô mở?"}
  F -->|"Không"| G["Không focus ô tên và báo thất bại"]
  F -->|"Có"| H["Gọi focus trên tham chiếu ô tên"]
  H --> I{"Root xác nhận đúng ô tên?"}
  I -->|"Có"| J["Báo thành công trong phạm vi API"]
  I -->|"Không"| K["Báo không đạt đích"]
  E --> L["Đọc hai lớp snapshot"]
  G --> L
  J --> L
  K --> L
  C --> M["Tiếp tục tác vụ, không chặn Tab"]
  L --> N["Kiểm tra riêng viền, đường đi và AT"]
  N --> O["Ghi quan sát hoặc ghi chưa chạy"]
```

Ta không chặn Tab, không viết focus trap, không dùng `tabindex` dương, không cho host đóng giả textbox. Các điều khiển HTML gốc chịu trách nhiệm thao tác nhập và nút. Thứ tự cần phục vụ nghĩa của tác vụ, không phải một dãy số được sửa bằng tay. [WAI: Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)

Đường ra quan trọng ngang đường vào. Người dùng phải đi tiếp sang nút cuối trang bằng Tab và quay lại bằng Shift+Tab. Lab là nội dung thường, không phải modal nên không có lý do giữ họ trong shadow root. [WAI: No Keyboard Trap](https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap.html)

## 5. Nhãn, mô tả và dấu chỉ focus phải cùng phục vụ người dùng

Ô tên có `label`, phần hướng dẫn và các ID tham chiếu trong cùng root. Ta không đặt một `label for="name"` bên ngoài rồi trông chờ nó tự tìm mọi ô cùng ID ở các shadow tree. Cùng chuỗi `name` trong hai root không phải một ID duy nhất cho cả tài liệu. Thiết kế này giữ quan hệ nhãn và điều khiển ở nơi component sở hữu được. [HTML Standard: label](https://html.spec.whatwg.org/multipage/forms.html#the-label-element)

Một nhãn nhìn thấy được giúp cả người không dùng trình đọc màn hình. Trong lab, mỗi nhóm có tiêu đề riêng, còn nhãn ô mô tả việc nhập. Không thay label bằng placeholder; không thêm `aria-label` vô cớ ghi đè chữ người dùng đang thấy. [WAI: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/)

Viền nhóm khi có focus bên trong và viền của chính điều khiển trả lời hai câu hỏi khác nhau. `:focus-within` giúp tìm nhóm, nhưng không thay dấu chỉ trên ô nhập hoặc nút. CSS mẫu giữ outline của đích, có quy tắc `:focus-visible` rõ ràng và không đặt `outline: none`. Màu/độ dày trong lab là điểm khởi đầu để kiểm tra trên nền thực tế, không phải phép đo tương phản đã hoàn tất. [WAI: Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html)

Bảng snapshot là chẩn đoán trực quan, không phải live region đọc mọi lần focus di chuyển. Nó không in nội dung tên người học. Chỉ thông báo kết quả hành động chủ động mới đi vào vùng `role="status"` của trang. Đây là cách phân chia trách nhiệm của ví dụ; cần nghe thử tổ hợp trình duyệt/trình đọc màn hình trước khi kết luận trải nghiệm đọc tốt.

## 6. Ví dụ hoàn chỉnh: hai thẻ và hai hợp đồng đưa focus

**Bối cảnh và đầu vào:** hai instance độc lập, một root thường và một root yêu cầu ủy quyền. Nhập tên giả “Lan”/“Minh”, thử lệnh host/API rồi thử khóa ô tên hoặc ẩn vùng từ bên ngoài. Không có gửi biểu mẫu, lưu trạng thái hoặc tự động chọn lại ô vừa dùng.

**Sản phẩm đầu ra:** một tệp HTML ngoại tuyến, kết quả Áp dụng riêng từng thẻ, bảng JSON theo phạm vi và status cho hành động chủ động. focusInput trả boolean chỉ cho đích ô tên; API khóa có thể từ chối khi không chuyển được focus khỏi ô sắp khóa. Người dùng vẫn cần đi tiếp tới nút cuối lab.

**Biên phải giữ:** ô khóa không được báo đã vào ô tên, vùng ẩn không tự mở vì lệnh focus, hiện lại/kết nối lại không giành focus. Nếu khóa một thẻ thất bại, checkbox tổng hợp phải phản ánh trạng thái hỗn hợp. Đây là hợp đồng cần kiểm tra, không phải biên bản trình duyệt đã PASS.

### 6.1. Cách chạy và giới hạn

Lưu toàn bộ khối dưới thành một tệp HTML UTF-8 rồi mở trong trình duyệt. Không cần server, tài khoản hoặc kết nối mạng. Dùng tên giả như “Lan” và “Minh”. Nếu JavaScript hoặc Custom Elements/Shadow DOM không sẵn sàng, trang chỉ hiển thị thông báo không chạy được lab; đây không phải bản fallback hoàn chỉnh cho một ứng dụng sản phẩm.

Hai tên custom element là riêng của lab. Không nạp khối script hai lần trên cùng trang. Lab dùng root `open`, không có root lồng nhau, iframe, slot, modal hay phục hồi focus qua route. Giữ phạm vi này khi đối chiếu snapshot.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành tiêu điểm trong Shadow DOM</title>
  <style>
    * { box-sizing: border-box; }
    body {
      max-width: 62rem;
      margin: auto;
      padding: 1.25rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172333;
      background: #fff;
    }
    button, input { font: inherit; }
    button { padding: .45rem .7rem; margin: .2rem; }
    button:focus-visible, input:focus-visible, a:focus-visible {
      outline: 3px solid #124cb3;
      outline-offset: 3px;
    }
    .actions { padding: .75rem; border: 1px solid #677382; }
    .cards {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr));
      gap: 1rem;
      margin-block: 1rem;
    }
    [hidden] { display: none !important; }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      padding: .75rem;
      border: 1px solid #677382;
      background: #f4f6f9;
    }
  </style>
</head>
<body>
  <h1>Quan sát focus, không tự viết lại phím Tab</h1>
  <p id="intro">
    Thử bằng bàn phím và chuột riêng. Bảng quan sát không phải kết quả AT.
    Tên nhập chỉ được dùng trong trang hiện tại.
  </p>
  <p id="unavailable" role="status">Đang chuẩn bị lab.</p>
  <main id="lab" hidden>
    <section class="actions" aria-labelledby="commands-title">
      <h2 id="commands-title">Lệnh có chủ đích</h2>
      <button id="plain-host" type="button">Thử host.focus của thẻ thường</button>
      <button id="auto-host" type="button">Thử host.focus của thẻ ủy quyền</button>
      <button id="plain-input" type="button">Đến ô tên thẻ thường qua API</button>
      <button id="auto-input" type="button">Đến ô tên thẻ ủy quyền qua API</button>
      <p>
        <label><input id="lock-inputs" type="checkbox">
          Khóa hai ô tên; nút Áp dụng vẫn là nút có thể đến bằng bàn phím
        </label>
      </p>
      <button id="visibility" type="button" aria-expanded="true"
              aria-controls="cards">Ẩn vùng thẻ</button>
    </section>
    <section id="cards" class="cards" aria-label="Hai trường hợp so sánh">
      <focus-card-plain id="plain" tabindex="0" caption="Thẻ thường">
      </focus-card-plain>
      <focus-card-auto id="delegated" tabindex="0" caption="Thẻ ủy quyền">
      </focus-card-auto>
    </section>
    <h2>Bảng quan sát theo phạm vi</h2>
    <p>Bảng tự cập nhật, không phải live region. Không ghi giá trị đã nhập.</p>
    <pre id="diagnostics"></pre>
    <p id="action-status" role="status" aria-atomic="true"></p>
    <button id="after" type="button">Điểm tiếp theo sau vùng thẻ</button>
  </main>
  <noscript>Bật JavaScript để chạy phòng thực hành ngoại tuyến này.</noscript>
  <script>
    (() => {
      "use strict";
      const unavailable = document.getElementById("unavailable");
      const supported = "customElements" in window &&
        "attachShadow" in Element.prototype;
      if (!supported) {
        unavailable.textContent = "Môi trường không có API cần cho lab.";
        return;
      }

      function describe(element) {
        if (!element) return null;
        return element.localName + (element.id ? "#" + element.id : "");
      }

      class FocusCardBase extends HTMLElement {
        #root;
        #input;
        #apply;
        #result;
        #requested;
        #started = false;

        constructor(requested) {
          super();
          this.#requested = requested;
          this.#root = this.attachShadow({
            mode: "open",
            delegatesFocus: requested
          });
          // Đây là mẫu hằng do tác giả kiểm soát, không chứa dữ liệu nhập.
          this.#root.innerHTML = `
            <style>
              :host {
                display: block;
                padding: 1rem;
                border: 2px solid #677382;
                border-radius: .4rem;
                color: #172333;
                background: #fff;
              }
              :host(:focus-within) { border-color: #124cb3; }
              :host(:focus-visible) {
                outline: 3px solid #124cb3;
                outline-offset: 4px;
              }
              input, button { font: inherit; }
              input { display: block; max-width: 100%; padding: .4rem; }
              button { margin-top: .75rem; padding: .4rem .7rem; }
              input:focus-visible, button:focus-visible {
                outline: 3px solid #124cb3;
                outline-offset: 3px;
              }
              input:disabled { background: #e8ecf1; }
              .surface { padding: .4rem; border: 1px dashed #677382; }
            </style>
            <section aria-labelledby="title">
              <h3 id="title"></h3>
              <p class="surface">Vùng chữ không phải nút: dùng để thử click riêng.</p>
              <label for="name">Tên người học giả định</label>
              <input id="name" type="text" maxlength="60"
                     autocomplete="off" aria-describedby="hint">
              <p id="hint">Chỉ hiển thị trong lab, không gửi hoặc lưu.</p>
              <button id="apply" type="button">Áp dụng tên</button>
              <p id="result">Chưa áp dụng tên.</p>
            </section>`;
          this.#input = this.#root.getElementById("name");
          this.#apply = this.#root.getElementById("apply");
          this.#result = this.#root.getElementById("result");
          this.#apply.addEventListener("click", () => {
            if (this.#input.disabled) {
              this.#result.textContent = "Ô tên đang tạm khóa; chưa áp dụng thay đổi.";
              return;
            }
            const value = this.#input.value.trim();
            this.#result.textContent = value
              ? "Tên trong bản xem thử: " + value
              : "Chưa có tên; hãy nhập tên giả trước khi áp dụng.";
          });
        }

        connectedCallback() {
          if (this.#started) return;
          this.#root.getElementById("title").textContent =
            this.getAttribute("caption") || "Thẻ thực hành";
          this.#started = true;
          // Không tự gọi focus khi kết nối hoặc render.
        }

        focusInput() {
          if (!this.isConnected || this.#input.disabled) return false;
          this.#input.focus();
          // true chỉ xác nhận đích trong root, không khẳng định AT đã đọc.
          return this.#root.activeElement === this.#input;
        }

        setInputDisabled(next) {
          if (typeof next !== "boolean") {
            throw new TypeError("Trạng thái khóa phải là boolean.");
          }
          if (next && this.#root.activeElement === this.#input) {
            this.#apply.focus();
            if (this.#root.activeElement !== this.#apply) return false;
          }
          this.#input.disabled = next;
          return true;
        }

        getFocusState() {
          const rootFlag = this.#root.delegatesFocus;
          return Object.freeze({
            requestedDelegate: this.#requested,
            reportedDelegate: typeof rootFlag === "boolean" ? rootFlag : null,
            documentActive: describe(this.ownerDocument.activeElement),
            rootActive: describe(this.#root.activeElement),
            inputFocused: this.#root.activeElement === this.#input,
            inputDisabled: this.#input.disabled
          });
        }
      }

      class PlainFocusCard extends FocusCardBase {
        constructor() { super(false); }
      }
      class DelegatedFocusCard extends FocusCardBase {
        constructor() { super(true); }
      }
      customElements.define("focus-card-plain", PlainFocusCard);
      customElements.define("focus-card-auto", DelegatedFocusCard);

      const plain = document.getElementById("plain");
      const delegated = document.getElementById("delegated");
      const cards = document.getElementById("cards");
      const status = document.getElementById("action-status");
      const diagnostics = document.getElementById("diagnostics");
      const lock = document.getElementById("lock-inputs");
      const visibility = document.getElementById("visibility");
      const instances = [plain, delegated];

      function draw() {
        diagnostics.textContent = JSON.stringify({
          documentActive: describe(document.activeElement),
          cardsHidden: cards.hidden,
          plain: plain.getFocusState(),
          delegated: delegated.getFocusState()
        }, null, 2);
      }

      function probeHost(origin, card) {
        if (cards.hidden) {
          status.textContent = "Hãy hiện vùng thẻ trước khi thử focus.";
          return;
        }
        // Tạo điểm xuất phát ngoài thẻ cho phép thử bằng script này.
        origin.focus();
        card.focus();
        status.textContent = "Đã gọi host.focus; xem hai lớp activeElement.";
        draw();
      }

      function enterInput(card) {
        const focused = !cards.hidden && card.focusInput();
        status.textContent = focused
          ? "API đã xác nhận ô tên là active element trong root."
          : "Không đưa được focus vào ô tên: kiểm tra vùng ẩn hoặc ô bị khóa.";
        draw();
      }

      document.getElementById("plain-host").addEventListener("click", event => {
        probeHost(event.currentTarget, plain);
      });
      document.getElementById("auto-host").addEventListener("click", event => {
        probeHost(event.currentTarget, delegated);
      });
      document.getElementById("plain-input").addEventListener("click", () => {
        enterInput(plain);
      });
      document.getElementById("auto-input").addEventListener("click", () => {
        enterInput(delegated);
      });
      lock.addEventListener("change", () => {
        const results = instances.map(card => card.setInputDisabled(lock.checked));
        const consistent = instances.every(card =>
          card.getFocusState().inputDisabled === lock.checked);
        if (!results.every(Boolean) || !consistent) {
          // Không tuyên bố hai thẻ đã cập nhật nếu thực tế có nhánh thất bại.
          const flags = instances.map(card => card.getFocusState().inputDisabled);
          lock.checked = flags.every(Boolean);
          lock.indeterminate = flags.some(Boolean) && !flags.every(Boolean);
          status.textContent = "Có thẻ chưa đổi trạng thái; xem snapshot từng thẻ.";
        } else {
          lock.indeterminate = false;
          status.textContent = lock.checked
            ? "Đã khóa hai ô tên; nội dung chưa bị xóa."
            : "Đã mở lại hai ô tên; không tự chuyển focus.";
        }
        draw();
      });
      visibility.addEventListener("click", () => {
        // Nút điều khiển nằm ngoài vùng sắp ẩn; xác lập đích rõ ràng trước.
        visibility.focus();
        if (document.activeElement !== visibility) {
          status.textContent = "Chưa xác lập được điểm tiếp tục; không ẩn vùng thẻ.";
          return;
        }
        cards.hidden = !cards.hidden;
        visibility.setAttribute("aria-expanded", String(!cards.hidden));
        visibility.textContent = cards.hidden ? "Hiện vùng thẻ" : "Ẩn vùng thẻ";
        status.textContent = cards.hidden
          ? "Vùng thẻ đã ẩn; nút điều khiển vẫn ở ngoài."
          : "Vùng thẻ đã hiện; focus không bị chuyển vào trong.";
        draw();
      });
      document.addEventListener("focusin", () => {
        // Chỉ cập nhật chẩn đoán; tuyệt đối không gọi focus từ bộ theo dõi.
        queueMicrotask(draw);
      });
      document.getElementById("lab").hidden = false;
      unavailable.hidden = true;
      draw();
    })();
  </script>
</body>
</html>
```

### 6.2. Các quan sát cần tự đối chiếu

Bảng sau là **kỳ vọng để kiểm tra trên trình duyệt**, không phải biên bản đã chạy. Bắt đầu từ một nút ngoài thẻ. Các trường hợp `host.focus()` dùng chính nút thử đã đặt điểm xuất phát bên ngoài; không thay chúng bằng click lên vùng chữ nếu muốn so sánh cùng cơ chế.

| Thí nghiệm | Điều cần quan sát trong phạm vi lab |
| --- | --- |
| Gọi host thẻ thường khi vùng đang hiện | Host là đích có chủ đích của phép thử; root không tự được xem là đã vào ô tên |
| Gọi host thẻ ủy quyền, ô tên đang mở | Kiểm tra `documentActive` tại host và `rootActive` tại đích bên trong; không chỉ nhìn một trường |
| Gọi API đến ô tên của từng thẻ | Cả hai API đều xác nhận riêng `inputFocused`; API không phụ thuộc cờ ủy quyền để chọn ô |
| Khóa ô tên rồi thử lại API | API trả thất bại, không báo đã vào ô tên |
| Khóa ô tên rồi thử host thẻ ủy quyền | So sánh đích thích hợp còn lại, không tiếp tục giả định ô bị khóa là đích |
| Click trực tiếp nút Áp dụng bên trong | Nút vẫn là điều khiển riêng, không bị handler đẩy ngược về input |
| Bấm Tab vào, qua và ra khỏi mỗi thẻ | Có thể đến các điều khiển đang hoạt động và đi tiếp đến cuối lab |
| Ẩn rồi hiện lại vùng thẻ | Nút điều khiển giữ điểm tiếp tục; hiện lại không giành focus |

Nếu một kết quả lệch kỳ vọng, ghi môi trường và đường thao tác, không thêm `setTimeout(() => focus(), 0)` để che lệch. Trước hết phân biệt lỗi của hợp đồng do ta viết với khác biệt hành vi native cần tra cứu/kiểm thử thêm.

### 6.3. Vì sao API không ghi đè HTMLElement.focus?

Bên gọi cần phân biệt hai nghĩa: “thử focus host theo nền tảng” và “đến ô tên do component cam kết”. Tên `focusInput()` nói rõ đích và có kết quả kiểm tra. Nếu ghi đè `focus()` chỉ để luôn gọi ô đầu tiên, ta đã đổi nghĩa của phép thử và dễ tạo kỳ vọng sai cho mã tích hợp.

API không hứa thành công khi ô đang ẩn do tổ tiên, root nằm trong vùng không tương tác, hoặc môi trường không cho phép chuyển focus lúc đó. Nó kiểm tra trực tiếp active element sau lời gọi, thay vì trả `true` chỉ vì không phát sinh exception. Giá trị `true` cũng không xác nhận focus ring đang trong viewport, hay nội dung AT đã đọc. Lời gọi native `focus()` không trả boolean thành công; boolean ở đây là hợp đồng do ta tự thêm. [MDN: HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)

### 6.4. Vì sao không render lại toàn bộ thẻ sau mỗi lần nhập?

Code thay `textContent` của vùng kết quả và giữ nguyên input/button. Nếu mỗi phím gõ làm thay cả shadow tree, đích đang focus bị hủy; con trỏ nhập, lựa chọn văn bản và điểm tiếp tục có thể mất. Lab chủ ý không cần chiến thuật phục hồi cho node bị tạo lại vì tránh xóa node là cách đơn giản hơn.

Cùng lý do, bảng diagnostics không cập nhật nội dung component. Nó chỉ đọc snapshot rồi thay một node `pre` riêng. Bộ theo dõi không trở thành chủ sở hữu focus.

### 6.5. Vì sao khóa input không khóa cả host?

Đó là hai yêu cầu khác nhau. Trong lab, khóa input là một trạng thái một phần: người dùng vẫn đến nút Áp dụng để biết tại sao chưa áp dụng được. Host không trở thành một điều khiển HTML có thuộc tính `disabled` chỉ nhờ gán một chuỗi cùng tên.

Khi API khóa ô được gọi trong lúc chính ô đang focus, nó thử chuyển đến nút cùng tác vụ trước. Nếu đích thay thế không nhận focus, API không âm thầm khóa ô và báo thành công. Luồng checkbox ngoài trang thường đã ở ngoài input, nhưng nhánh API vẫn được thiết kế để kiểm tra độc lập.

Nếu sản phẩm muốn khóa toàn bộ vùng, cần một hợp đồng khác: giới hạn tương tác nào, thông báo ở đâu, người dùng có nút hủy ở ngoài không, và phục hồi thế nào. Không suy từ ví dụ một ô sang mọi vùng bất đồng bộ.

## 7. Những ranh giới cần giữ khi tích hợp

### Không lấy sự kiện retarget làm bằng chứng input chưa có focus

Listener trên trang có thể nhìn thấy host trong `event.target`. Chẩn đoán nội bộ nên dùng root do component sở hữu hoặc API snapshot đã công bố, không so sánh mù `event.target === input` ở ngoài rồi kết luận thất bại. Nếu cần phát sự kiện nghiệp vụ như “đã chọn tên”, component nên phát một hợp đồng dữ liệu nhỏ, không buộc trang phụ thuộc ID của input.

### Không chuyển focus chỉ vì dữ liệu mới đến

Một bản cập nhật nội dung không mặc nhiên có quyền thay vị trí người dùng. Trong lab, kết nối, mở lại vùng và Áp dụng đều không gọi focus vào ô tên. Chỉ những lệnh được ghi rõ là đưa focus mới làm việc đó. Khi ứng dụng có tác vụ chờ, cần thêm quyền sở hữu lượt và kiểm tra ý định còn hiện hành trước bất kỳ chuyển focus nào; bài này không có tác vụ chờ nên không giả vờ đã giải quyết vấn đề ấy.

### Không sửa thứ tự bằng CSS rồi giữ nguyên hợp đồng cũ

Nếu sau này bạn dùng layout đổi vị trí hai nút, hãy chạy lại hành trình bàn phím cùng cách nhìn trực quan. Một snapshot đúng không giúp người dùng hiểu vì sao Tab nhảy đến chỗ khác. Không khắc phục bằng dãy `tabindex="1"`, `"2"`, `"3"` rải khắp nhiều root.

### Không vượt quá phạm vi của snapshot

API của lab không phải trình đọc focus sâu cho mọi cấu trúc. Nó không bước vào iframe hay shadow root lồng. `reportedDelegate: null` nghĩa getter không được môi trường báo dưới dạng boolean trong phép kiểm này; không đồng nghĩa tính năng đã hoạt động hay không hoạt động. Hãy ghi riêng “đã yêu cầu”, “API báo gì” và “thao tác thực tế làm gì”.

Nếu cần component hỗ trợ nhiều root lồng nhau, thiết kế mỗi lớp công bố API focus theo tác vụ. Hợp đồng điều phối hợp tác bền hơn một vòng query tự thu gom toàn bộ selector nội bộ.

## 8. Kiểm thử bằng ba loại bằng chứng khác nhau

### 8.1. Kiểm tra mã và logic do tác giả kiểm soát

Có thể kiểm tra cú pháp, ID trong từng root, nhãn tham chiếu, không có handler chặn Tab, và logic trả kết quả khi input bị khóa. Một mock có thể chủ động cho `focus()` thành công/thất bại để kiểm tra nhánh ứng dụng. Nó không hiện thực thuật toán focus của trình duyệt và không chứng minh `delegatesFocus` vận hành đúng.

Cần đặc biệt tránh mock tự viết `host.focus = () => input.focus()`, rồi dùng kết quả để xác nhận hành vi native. Thử như vậy chỉ xác nhận điều ta vừa gán. Tương tự, gán `root.activeElement` trong fixture không chứng minh người dùng thật đến được input bằng Tab.

### 8.2. Chạy trên trình duyệt với bàn phím và thiết bị trỏ

Lập phiếu mỗi lượt gồm: hệ điều hành, tên/phiên bản trình duyệt, cấu hình điều hướng bàn phím của nền tảng, bản HTML, zoom, cách bắt đầu và quan sát. Tách các lượt `host.focus`, API công khai, click vùng trống, click điều khiển, Tab và Shift+Tab. Không dùng kết quả một đường làm kết quả cho tất cả.

| Ca | Trạng thái đầu | Thao tác thực | Dấu hiệu để ghi |
| --- | --- | --- | --- |
| K1 | Trang vừa mở, chưa bấm gì | Quan sát, rồi Tab | Không tự gọi focus từ script; ghi điểm bắt đầu thực tế |
| K2 | Focus ở vùng lệnh | Kích hoạt từng nút thử host | Hai lớp snapshot, focus ring, vị trí cuộn |
| K3 | Cả hai input mở | Dùng hai nút API | Đúng ô tên, nhập được tên giả |
| K4 | Input mở, đang ở đầu lab | Tab qua thẻ, Shift+Tab trở lại | Thứ tự có nghĩa, không vòng lặp giữ người dùng |
| K5 | Có tên giả trong input | Áp dụng | Kết quả bằng chữ, không làm mất node nhập |
| K6 | Hai input bị khóa | Thử API rồi Tab | API không báo thành công sai; vẫn thoát khỏi vùng |
| K7 | Input bị khóa | Thử host ủy quyền | Ghi đích thực, không dự đoán từ snapshot của K2 |
| K8 | Đang nhập trong thẻ | Dùng bàn phím đến nút ẩn rồi kích hoạt | Điểm tiếp tục rõ ở ngoài; không mất dấu |
| K9 | Vùng đang ẩn | Dùng lệnh đưa focus | Thông báo không thực hiện, vùng không tự hiện |
| K10 | Vùng đã hiện lại | Tiếp tục Tab/Shift+Tab | Không tự nhảy về vị trí nhập cũ |
| K11 | Zoom cao, cửa sổ hẹp | Lặp K3 và K4 | Đích không bị cắt mất viền/che khuất, nội dung vẫn dùng được |
| K12 | Dùng chuột | Click vùng chữ rồi click input/nút | Ghi riêng focus và kích hoạt; không nhập chung với Tab |

Đây là **kế hoạch kiểm tra**, không phải các ca đã có kết quả PASS. Khi chưa có trình duyệt chạy được, ghi `NOT_RUN`; khi môi trường chặn, ghi `BLOCKED` cùng lý do. Không đổi hai nhãn đó thành PASS vì script parse thành công.

### 8.3. Chạy với công nghệ hỗ trợ

Chọn tổ hợp cần hỗ trợ thực tế rồi làm lại tác vụ: tìm từng nhóm, nhận biết tên ô, nhập, áp dụng, nhận biết khóa/mở và rời vùng. Ghi lời đọc quan sát được, vai trò, trạng thái, cách chuyển giữa đọc và tương tác. Con trỏ ảo của trình đọc màn hình và DOM focus không phải cùng một thước đo.

Câu hỏi cần trả lời:

- Người dùng có biết mình đang ở thẻ nào khi gặp hai nhãn ô giống nhau không?
- Tên và hướng dẫn của ô có được kết hợp theo cách hiểu được không?
- Dấu hiệu input bị khóa có được nhận biết mà không dựa riêng vào màu không?
- Kết quả Áp dụng có tìm lại được trong luồng đọc không? Có cần cơ chế thông báo khác cho sản phẩm thật không?
- Vùng status của trang có nói vừa đủ, hay nói lặp với phản hồi focus của AT?
- Có thể dùng mọi chức năng bằng bàn phím và rời component không?

Không chấm cả sản phẩm đạt WCAG từ các câu hỏi này. Chúng chỉ cung cấp bằng chứng trong phạm vi, trạng thái và tổ hợp đã chạy. APG cũng phân biệt điều hướng, focus và trạng thái lựa chọn khi xây dựng giao diện bàn phím. [WAI APG: Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tài liệu báo host nên kết luận chưa vào input | Chỉ đọc cây tài liệu làm mất góc quan sát bên trong | Ghi thêm rootActive hoặc snapshot công khai |
| API “đến ô tên” lại đến nút | Dùng host.focus rồi đoán đích từ thứ tự node | Gọi focusInput với tham chiếu ô tên và xác nhận kết quả |
| Host thường có điểm dừng khó hiểu | Giữ tabindex thử nghiệm dù host không có tác vụ | Bỏ điểm dừng host thừa trong sản phẩm, giữ điều khiển gốc |
| Tab bị vòng lại đầu thẻ | Handler keydown/focusin luôn đưa về input, chặn đường ra | Bỏ phản ứng chiếm focus trong lab không modal |
| Ô khóa nhưng API báo thành công | Chỉ kiểm tra không exception, không kiểm tra đích | Kiểm tra disabled và root active element; false khi không đạt ô |
| Label ngoài root không gắn đúng input | Coi mọi root là một phạm vi ID duy nhất | Đặt label, input và hint liên quan cùng root |
| Có viền nhóm nhưng không thấy đích nhận phím | Chỉ dùng focus-within trên host | Giữ focus-visible/outline của điều khiển thật, kiểm tra không bị che |
| Mất con trỏ sau cập nhật kết quả | Render lại toàn root hủy node nhập | Chỉ thay textContent vùng kết quả, giữ identity input/button |
| Kết nối lại giành focus | connectedCallback gọi focus mặc định | Chỉ chuyển từ lệnh có chủ đích; thử tháo/gắn không tự nhảy |
| Hiện vùng kéo người dùng về ô cũ | Phục hồi vô điều kiện đè vị trí họ vừa chọn | Giữ điểm hiện tại khi chỉ hiện vùng, trừ hợp đồng tác vụ khác |
| Mock PASS nhưng click thật khác | Fixture tự gán activeElement bị coi là thuật toán native | Dùng mock thử nhánh ứng dụng; chạy native riêng và ghi loại bằng chứng |
| Bật delegatesFocus rồi kết luận tiếp cận được | Cờ root không kiểm tra tên/role/trạng thái hoặc đường đi | Kiểm tra bàn phím và AT thực; không suy WCAG từ cờ/snapshot |

## Bài thực hành

Mỗi bài độc lập, bắt đầu từ bản sao lab nguyên gốc và dữ liệu giả. Khi chưa chạy trình duyệt/AT, nộp bảng kỳ vọng ghi NOT_RUN; không tạo PASS hoặc lời đọc tưởng tượng.

### Bài 1. Đọc snapshot không suy diễn quá mức

Dữ kiện: `documentActive` là host thẻ ủy quyền, `rootActive` là `button#apply`, `inputFocused` bằng `false`, `inputDisabled` bằng `true`.

Yêu cầu: viết ba điều kết luận được và ba điều chưa kết luận được. Không sửa dữ liệu cho giống trường hợp input đang mở.

### Bài 2. Kiểm tra kết quả false của API

Dữ kiện: bản sao lab đã mở. Khóa hai ô, thử cả hai nút đến ô tên, mở khóa rồi thử lại.

Yêu cầu: ghi trạng thái đầu, thao tác, giá trị `inputFocused`, thông báo trang và quan sát thực tế. Thêm một lượt ẩn vùng rồi thử API. Nếu chưa chạy trình duyệt, nộp bảng kỳ vọng ghi rõ `NOT_RUN`, không tự tạo lời đọc AT.

### Bài 3. Loại điểm dừng chỉ dành cho lab

Dữ kiện: một nhóm sản phẩm chọn `focusInput()` là đường vào công khai, không cần người dùng dừng trên host thường để quan sát.

Yêu cầu: trên bản sao, bỏ `tabindex="0"` ở host thẻ thường; không thêm tabindex vào section hoặc label. Giữ nút API. Ghi tác động đến phép thử host và hành trình qua input/button. Không dùng kết quả trước khi bỏ để báo cho bản mới.

### Bài 4. Thêm trường thứ hai nhưng giữ hợp đồng cũ

Dữ kiện: thêm một ô “Ghi chú giả định” sau ô tên, có label và ID riêng trong root. Yêu cầu sản phẩm vẫn là `focusInput()` đến ô tên, không phải “ô cuối cùng vừa thêm”.

Yêu cầu: nêu node mới, nhãn, thứ tự và bốn ca hồi quy. Chỉ cập nhật đúng node mới, không quét `input` rồi chọn theo chỉ số mơ hồ. Không chặn Tab để ép người dùng quay về tên.

### Bài 5. Thiết kế phiếu báo lỗi có thể tái hiện

Dữ kiện giả định: một người thử nói “bấm vào thẻ thì con trỏ chạy lung tung”. Chưa có trình duyệt, phiên bản, vị trí click hoặc trạng thái khóa.

Yêu cầu: viết phiếu thu thập tối thiểu tám mục, rồi điền một kịch bản cụ thể bằng dữ liệu giả nhưng đánh nhãn là kịch bản cần chạy. Không gọi nó là lỗi đã tái hiện.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Nút là active element mà root đang quan sát, input đang khóa, và snapshot không xác nhận focus vào input. Chưa có bằng chứng về thứ tự Tab, lời đọc AT hay độ dễ thấy của viền. Đừng ghi “delegatesFocus hỏng” chỉ vì đích không phải ô bị khóa.

### Đáp án bài 2

Đường input khóa/ẩn không được báo “đã vào ô tên”. Mở khóa không tự gọi focus; lệnh đưa focus tiếp theo mới yêu cầu điều đó. Kiểm tra code ngắn mạch ở `enterInput()` và điều kiện trong `focusInput()`.

Bảng kỳ vọng dưới đây không phải kết quả đã chạy:

| Ca độc lập | Kỳ vọng theo hợp đồng | Cần ghi khi chạy |
| --- | --- | --- |
| Vùng hiện, hai ô khóa; bấm API từng thẻ | focusInput trả false trước khi gọi focus ô tên | inputDisabled/inputFocused, status và vị trí thực |
| Mở khóa rồi bấm riêng API | Thử ô tên; chỉ true khi root xác nhận đúng input | Hai phạm vi, khả năng nhập tên giả, viền và cuộn |
| Vùng ẩn; bấm API | enterInput ngắn mạch, không gọi focusInput, không tự hiện vùng | Status không đạt đích; vị trí ngoài vùng |
| Vừa hiện lại, chưa bấm API | Không có lệnh focus vào ô và không có kết quả API mới | Vị trí nút điều khiển ngoài, thông báo hiện vùng |

True của setInputDisabled nói việc đổi trạng thái khóa, không phải thành công của focusInput. Ô mở mà native không đạt đích vẫn phải trả false, không điền sẵn PASS. Bộ điều khiển chỉ biết cards.hidden trong lab; không suy rằng nó phát hiện mọi tổ tiên ẩn trong ứng dụng khác.


### Đáp án bài 3

Public API chọn input độc lập với việc host có là điểm dừng hay không. Phép thử host là công cụ khác và có thể không đưa đến đích khi host không focusable, không ủy quyền. Hành trình bàn phím cần chạy lại, không sửa bằng tabindex dương.

Markup host thường sau thay đổi:

```html
<focus-card-plain id="plain" caption="Thẻ thường">
</focus-card-plain>
```

Giữ nút plain-input, input/button trong root và host ủy quyền nguyên trạng. Ba ca hồi quy là: API tên thường từ điểm ngoài; Tab thuận tới nút cuối; Shift+Tab trở lại khi ô tên thường khóa. Mỗi ca phải ghi thứ tự/đích thực của bản mới hoặc NOT_RUN. Lệnh host không ủy quyền và không có điểm focus riêng không phải đường vào được cam kết; không gọi khác biệt đó là lỗi API ô tên.


### Đáp án bài 4

Trường mới có danh tính riêng, còn tham chiếu `#input` cũ vẫn là ô tên. Ca hồi quy nên bao gồm API cũ, Tab thuận/ngược, khóa ô tên khi trường ghi chú còn mở và Áp dụng không làm mất con trỏ của trường khác. Tách điều đó khỏi kỳ vọng native của host ủy quyền.

Một cách thêm đúng: chèn sau p#hint, trước nút Áp dụng trong mẫu hằng của từng root:

```html
<label for="note">Ghi chú giả định</label>
<input id="note" type="text" maxlength="100" autocomplete="off">
```

Giữ id name và câu lấy getElementById("name"), tham chiếu #input, focusInput, bộ khóa tên và handler Áp dụng. Note có ID riêng trong mỗi root, không bị lôi vào kết quả tên khi chưa có yêu cầu. Không chọn input theo chỉ số.

| Trạng thái đầu | Thao tác | Kỳ vọng hồi quy |
| --- | --- | --- |
| Tên mở, note có chữ giả | API cũ từng thẻ | Đích vẫn là tên, note giữ nội dung |
| Hai trường mở | Tab thuận và Shift+Tab | Thứ tự có nghĩa theo DOM/tác vụ, có đường ra |
| Tên khóa, note mở | API tên rồi bàn phím vào note | API false, note vẫn là điều khiển riêng, không ép về tên |
| Tên “Lan”, note có chữ | Áp dụng và đối chiếu node note trước/sau | Chỉ kết quả tên đổi, identity/nội dung note giữ nguyên |

Ca cuối có hai tầng: harness kiểm tra handler giữ node/nội dung; con trỏ/selection thực cần trình duyệt và cách kích hoạt được ghi rõ. Click chuột lên nút có thể tự đổi focus sang nút theo nền tảng; không quy lỗi đó cho render. Click tổng hợp không thay bằng chứng click hoặc bàn phím thật.


### Đáp án bài 5

Cần môi trường, bản nội dung, thiết bị đầu vào, vị trí bắt đầu, host/điều khiển được tác động, trạng thái ẩn/khóa, thao tác, kỳ vọng, hai lớp snapshot và quan sát thật. Một lời đọc do người viết tưởng tượng không phải quan sát AT. Phiếu tốt giúp phân biệt click vùng chữ, gọi host và dùng API cụ thể.

Ví dụ phiếu đã điền dữ kiện giả, **chưa thực hiện**:

| Trường | Ca giả định cần chạy |
| --- | --- |
| Loại bằng chứng | NOT_RUN — kế hoạch tái hiện |
| Bản nội dung | HTML lab nguyên gốc; điền tên/mã bản thực khi chạy |
| Môi trường | Hệ điều hành, trình duyệt và phiên bản chưa chọn; phải điền trước lượt thực |
| Thiết bị | Chuột; cấu hình bàn phím ghi riêng nếu thử Tab |
| Điểm bắt đầu | Nút thử host thẻ thường bên ngoài vùng |
| Trạng thái | Vùng hiện, hai ô mở, tên giả “Lan”/“Minh” |
| Đích click | Vùng chữ nét đứt thẻ ủy quyền, không phải input/nút |
| Bước | Đặt trạng thái đầu, chụp snapshot, click một lần, đọc lại hai phạm vi |
| Kỳ vọng | Đối chiếu theo đường click và môi trường, không tự ép input bằng handler |
| Bằng chứng cần thu | documentActive/rootActive/inputFocused, vị trí viền/cuộn, log không có nội dung nhạy cảm |
| AT | Chưa chạy; bổ sung tổ hợp/phiên bản/chế độ và lời đọc quan sát riêng nếu có |
| Kết quả | Chưa có; không gọi đã tái hiện hoặc gán nguyên nhân |

Chưa chạy giữ NOT_RUN. Đã thử nhưng môi trường không cung cấp trình duyệt thì ghi BLOCKED kèm lý do; chỉ ghi kết quả thực cho phần đã chạy. Tách phiếu click vùng chữ, click điều khiển, host.focus và API giúp phân biệt báo lỗi thiếu dữ kiện, lỗi hợp đồng hoặc khác biệt native.


</details>

## Câu hỏi tự kiểm tra

1. Vì sao tài liệu báo host và root báo input không phải hai tiêu điểm cạnh tranh?
2. delegatesFocus là cấu hình đọc lại hay hàm chọn đích nghiệp vụ đổi tùy lúc?
3. Vì sao bật ủy quyền chưa đủ kết luận Tab, click và host.focus có cùng đích?
4. focusInput trả true chứng minh gì và không chứng minh gì về viền/AT?
5. Nhãn cùng root và cập nhật textContent giảm lỗi nào, vì sao chưa chứng minh tiếp cận hoàn chỉnh?
6. Nếu mock cho mọi focus thành công, vì sao vẫn cần thử thất bại và chạy bàn phím/AT thật?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai phép nhìn theo cây của cùng trạng thái focus: tài liệu báo ranh giới host, root báo đích bên trong. Ghi kèm phạm vi thay vì xem chúng như hai giá trị mâu thuẫn của biến toàn cục.
2. Tùy chọn được chọn khi tạo root; getter phản ánh cấu hình và chỉ đọc. Nó không tự mang nghĩa đến ô tên. API tác vụ riêng mới công bố đích, điều kiện và kết quả.
3. Nền tảng có xử lý theo trigger/điều hướng và trạng thái đích. Mỗi đường cần ca riêng; getter boolean hoặc một lần script không là kết quả cho mọi lần Tab/click.
4. Trong lab, true chỉ báo input của instance là active element root sau lệnh. Nó không xác nhận đường Tab, viền không bị che, viewport phù hợp hoặc AT đã đọc. Những điều ấy cần bằng chứng tương ứng.
5. IDREF cùng cây tránh nhãn trỏ sai root; thay vùng chữ giữ node nhập khỏi bị hủy. Tên/role/trạng thái, bố cục và cách trình duyệt/AT trình bày vẫn cần quan sát; ý định mã chưa là chứng nhận WCAG.
6. Harness luôn thành công che nhánh từ chối/fallback/thông báo sai. Ép không đạt đích để thử logic ứng dụng, rồi chạy native riêng vì fixture không hiện thực thuật toán focus, Tab, focus ring hoặc đầu ra AT.

</details>

## Checklist trước khi xuất bản

- [ ] Lệnh nêu rõ thử host hay đến điều khiển theo tác vụ, không dùng chung kết quả.
- [ ] Snapshot ghi tài liệu và root, không suy node sâu nhất chỉ từ host.
- [ ] Getter ủy quyền không bị coi là kết quả hoạt động hoặc chứng nhận tiếp cận.
- [ ] API tên kiểm tra kết nối/khóa và đúng node sau lệnh; có ca không đạt đích.
- [ ] Khóa ô đang hoạt động có đích tiếp tục; fallback thất bại không báo khóa thành công.
- [ ] Ẩn vùng chỉ sau xác nhận điểm tiếp tục ngoài; hiện lại không giành focus.
- [ ] Label, input và IDREF hướng dẫn cùng root; placeholder không thay nhãn.
- [ ] Kết quả giữ node nhập và đưa tên giả vào textContent, không ghép thành HTML.
- [ ] Không chặn Tab hoặc thêm tabindex dương để sửa đường đi lab không modal.
- [ ] Giữ viền điều khiển thật, có kế hoạch kiểm tra viewport/zoom, không chỉ viền nhóm.
- [ ] Ghi riêng host/API/click/Tab, có đường ra/quay lại cho trạng thái khóa/ẩn.
- [ ] Báo cáo tách mã/mocks, native browser/bàn phím và AT; phần chưa chạy giữ nhãn chưa chạy.

## 9. Điểm cần mang theo

Quản lý focus tốt bắt đầu bằng quyền chuyển focus và một đích có nghĩa. Shadow DOM thêm ranh giới quan sát nhưng không xóa nhu cầu tên, nhãn, đường đi bàn phím và dấu chỉ rõ ràng. `delegatesFocus` là một lựa chọn của root; một API theo tác vụ mới nói được “đưa người dùng đến đâu” theo hợp đồng của component.

Hãy giữ ba lớp tách nhau: trạng thái ứng dụng, hành vi native của trình duyệt và trải nghiệm công nghệ hỗ trợ. Chạy được cú pháp hoặc mock chỉ giúp kiểm tra lớp bạn thật sự đã chạy. Với lab này, chỉ sau khi có bằng chứng trên môi trường cần hỗ trợ mới ghi kết quả cho hành trình bàn phím và AT.

## Tài liệu tham khảo

- [WHATWG HTML — Focus](https://html.spec.whatwg.org/multipage/interaction.html#focus): mô hình focus, delegation, điều hướng tuần tự và API theo phạm vi.
- [WHATWG DOM — ShadowRoot](https://dom.spec.whatwg.org/#interface-shadowroot): tùy chọn tạo root và getter delegatesFocus.
- [WHATWG HTML — The label element](https://html.spec.whatwg.org/multipage/forms.html#the-label-element): liên kết nhãn và phạm vi tìm điều khiển.
- [WAI — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/): nhãn nhìn thấy được và cách xác định mục đích điều khiển.
- [WAI — Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html), [No Keyboard Trap](https://www.w3.org/WAI/WCAG22/Understanding/no-keyboard-trap.html) và [Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html): ba câu hỏi đánh giá riêng, không thay nhau.
- [WAI APG — Developing a Keyboard Interface](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/): tư duy hành trình bàn phím và quản lý tiêu điểm cho widget.

