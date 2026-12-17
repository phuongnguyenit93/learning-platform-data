# Thiết kế API công khai, trạng thái và sự kiện của component

> **Trọng tâm bài học:** Thiết kế một hợp đồng công khai cho cấu hình, trạng thái, lệnh và sự kiện để trang tích hợp không phụ thuộc cây DOM nội bộ. **Nguyên tắc cốt lõi:** chỉ commit một đề xuất còn hiệu lực sau lượt thông báo đồng bộ, và luôn phân biệt snapshot của lần commit với trạng thái hiện tại khi listener có thể cập nhật tiếp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại một nhu cầu tích hợp thành attribute, property, method, event hoặc chi tiết không nên công khai.
- Viết hợp đồng kiểu dữ liệu, giá trị biên và chính sách phản chiếu cho cấu hình cùng giá trị hiện tại.
- Tạo snapshot độc lập và giải thích giới hạn của đóng băng nông khi dữ liệu có cấu trúc lồng nhau.
- Thiết kế event đề xuất có veto đồng bộ và event thông báo sau commit với payload tối thiểu, có ý nghĩa.
- Xử lý lệnh gọi lồng nhau, cập nhật từ listener và đề xuất hết hiệu lực bằng guard cùng revision.
- Kiểm thử hợp đồng qua API công khai, đồng thời tách bằng chứng logic khỏi đường truyền sự kiện, bàn phím và công nghệ hỗ trợ thực tế.

Một component tốt không chỉ là một nhóm phần tử có giao diện riêng. Nó còn là một lời hứa với trang đang sử dụng nó: có thể cấu hình bằng gì, đọc được điều gì, hành động nào làm thay đổi trạng thái và lúc nào trang được thông báo. Nếu lời hứa ấy chưa rõ, việc sửa một nút bên trong có thể buộc nhiều màn hình sửa theo.

Bài này dùng một custom element đếm số lượt luyện tập để thiết kế lời hứa đó từ đầu. Component chạy hoàn toàn trong trình duyệt, không gửi yêu cầu, không ghi dữ liệu và không cần thư viện. Mục tiêu không phải tạo một bộ đếm dùng cho mọi sản phẩm, mà là nhìn thấy các quyết định API qua một ví dụ có đủ trường hợp bị từ chối, thay đổi bằng mã và gọi lại trong lúc phát sự kiện.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn nên biết cách đăng ký custom element, gắn shadow root và xử lý sự kiện DOM. Khi chưa quen một chi tiết, vẫn có thể chạy toàn bộ ví dụ trước rồi quay lại đọc bảng hợp đồng.

Sau bài học, bạn cần phân biệt được:

- **Cấu hình:** những lựa chọn do trang cung cấp, chẳng hạn giới hạn và nhãn.
- **Trạng thái hiện tại:** dữ liệu mà component đang chịu trách nhiệm duy trì.
- **Lệnh:** yêu cầu thực hiện một hành động với kết quả được quy định.
- **Thông báo:** một điều đã xảy ra, không phải lời đề nghị trang tự đoán phải làm gì.
- **Chi tiết triển khai:** node, class CSS và hàm nội bộ mà trang không nên phụ thuộc.

API trong bài là API do tác giả component thiết kế. Trình duyệt cung cấp Custom Elements, property JavaScript và DOM events, nhưng không tự chọn giúp bạn quy tắc “gán property có phát sự kiện hay không”. Cần ghi rõ và thực hiện nhất quán quy tắc ấy.

## 2. Bắt đầu bằng bên sử dụng, không bằng cây DOM nội bộ

Giả sử một trang kế hoạch học có hai ô: số lượt luyện DOM và số lượt luyện sự kiện. Trang cần:

1. Đặt nhãn và giới hạn khác nhau cho từng ô.
2. Nạp số lượt đã chọn từ dữ liệu trong bộ nhớ.
3. Cho người học tăng, giảm trong giới hạn.
4. Có một chế độ minh họa được quyền từ chối đề xuất vượt hai lượt.
5. Ghi một dòng lịch sử khi một yêu cầu thật sự được chấp nhận.
6. Đổi cách trình bày trong component mà không sửa mã tích hợp của trang.

Trang không cần biết bộ đếm dùng `div` hay `fieldset`, bao nhiêu nút nằm trong shadow tree hoặc tên class dùng để tô màu. Vì vậy, cách tích hợp mong muốn là đọc `counter.state`, gán `counter.value` và nghe `study-change`, không phải tìm nút nội bộ rồi gọi `click()`.

| Nhu cầu của trang | Bề mặt phù hợp trong bài | Điều không nên trở thành hợp đồng |
| --- | --- | --- |
| Viết nhãn, giới hạn ngay trong HTML | Attribute `caption`, `max` | Thứ tự node trong shadow root |
| Nạp số lượt hiện tại | Property `value` | Nội dung chuỗi của đoạn văn đếm |
| Khóa thao tác tăng/giảm | Property/attribute `disabled` | Tự thêm CSS chặn con trỏ |
| Đọc ảnh chụp nhất quán | Getter `state` | Đọc một mảng hay object nội bộ đang sống |
| Đưa một đề xuất tăng/giảm qua cùng luồng với người dùng | Method `requestStep(delta)` | Gọi nút bên trong component |
| Chặn một đề xuất đồng bộ | Event `study-before-change` | Trả về `false` từ một listener DOM |
| Biết một đề xuất đã được commit | Event `study-change` | Suy luận từ mọi lần render |

**Nguyên tắc thiết kế của ví dụ:** một bề mặt công khai chỉ xuất hiện khi bên sử dụng có lý do ổn định để dùng nó. Không xuất bản thêm getter cho từng biến chỉ vì biến ấy đang có trong class.

## 3. Viết hợp đồng dữ liệu và quyền sở hữu

### 3.1. Property có kiểu không đồng nghĩa với attribute có kiểu

Attribute HTML là đầu vào dạng chuỗi hoặc sự có mặt. Property là một lời gọi JavaScript, vì vậy tác giả có thể quy định kiểu nghiêm ngặt hơn. Ví dụ chọn hai cách phản hồi khác nhau:

- Khi markup ghi `max="khong-hop-le"`, component dùng giới hạn hiệu lực là `5`; chuỗi thô vẫn được giữ nguyên để người viết trang nhận ra cấu hình sai.
- Khi mã gọi `counter.max = "5"`, setter ném `TypeError`: API này đòi một số nguyên, không nhận chuỗi số.
- Khi mã gọi `counter.max = 0`, setter ném `RangeError`.

Đó là **quy ước của component trong bài**, không phải quy tắc chuyển đổi của mọi property HTML gốc. Nếu muốn giống một phần tử HTML có sẵn, phải tra chính hợp đồng của phần tử đó thay vì mặc định ép kiểu theo ví dụ.

| Thành viên | Đầu vào và đầu ra | Quy tắc thay đổi |
| --- | --- | --- |
| `caption` | Chuỗi sau khi trim, dài 1–80 đơn vị mã UTF-16 khi gán bằng property | Phản chiếu vào attribute cùng tên; markup trống/quá dài dùng nhãn mặc định |
| `max` | Property nhận số nguyên 1–20; getter trả giới hạn hiệu lực | Phản chiếu vào attribute; hạ giới hạn sẽ kẹp `value` xuống nếu cần |
| `disabled` | Property chỉ nhận boolean; getter xét sự có mặt của attribute | Không xóa dữ liệu; chỉ chặn luồng đề xuất |
| `value` | Số nguyên từ 0 đến `max` hiện tại | Gán trực tiếp, không phản chiếu ra attribute và không phát hai event nghiệp vụ |
| `state` | Object mới, đã đóng băng, gồm `value`, `max`, `disabled`, `revision` | Chỉ đọc; các field đều là primitive |
| `requestStep(delta)` | `delta` phải là `1` hoặc `-1`; trả object kết quả đóng băng | Đi qua kiểm tra biên, event đề xuất và event đã commit |

Giới hạn 80 ở đây dùng `.length` của JavaScript, không phải số ký tự người dùng nhìn thấy. Với sản phẩm cần giới hạn theo cụm ký tự hiển thị, phải đổi cả thuật toán và mô tả API. Nhãn demo không cần xử lý bài toán đó.

### 3.2. Chỉ có một nơi sở hữu giá trị hiện tại

`#value` là nguồn của số lượt hiện tại. Đoạn văn đếm và trạng thái `disabled` của hai nút được suy ra từ nó. Không đọc ngược chuỗi hiển thị để tìm số, không giữ thêm một bản `currentValue` tại trang rồi âm thầm cập nhật cả hai.

Trang có thể có mô hình dữ liệu riêng. Tuy nhiên, cần phân biệt hai hành động:

- **Nạp mô hình vào component:** gán `value`, không cần component báo lại chính việc trang vừa làm.
- **Nhận thay đổi có ngữ nghĩa từ một lệnh:** nghe `study-change`, rồi cập nhật mô hình trang nếu cần.

Nhờ gán `value` không phát event nghiệp vụ, một listener có thể chuẩn hóa mô hình rồi nạp lại mà không tự tạo vòng lặp “nhận event → gán property → nhận event”. Đây là một lựa chọn chống vòng lặp của API, không phải bảo đảm rằng mọi mã tích hợp đều không thể lặp.

### 3.3. Snapshot không phải cánh cửa tới object nội bộ

`state` tạo một object mới ở mỗi lần đọc. Đối tượng đã đọc không tự đổi khi component thay đổi sau đó. `Object.freeze()` chặn việc sửa các field của chính object này; nó không phải cơ chế sao chép sâu cho mọi cấu trúc. Ví dụ cố ý chỉ đưa các primitive vào snapshot, nên không có mảng lồng nhau cần tiếp tục bảo vệ. Xem [ECMAScript: Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze).

Nếu API tương lai trả một danh sách, phải quyết định rõ trả bản sao, bản đóng băng hay dữ liệu sống. Đừng cho rằng thêm `freeze` ở lớp ngoài sẽ tự bảo vệ các bản ghi bên trong.

## 4. Thiết kế sự kiện bằng ý nghĩa và thời điểm

### 4.1. Tách đề xuất khỏi thông báo sau commit

Ví dụ có hai event:

| Event | Phát lúc nào? | Có hủy được không? | `detail` |
| --- | --- | --- | --- |
| `study-before-change` | Sau khi có đề xuất hợp lệ nhưng trước khi ghi `#value` | Có, bằng `preventDefault()` trong listener đồng bộ, không passive | `previousValue`, `value` đề xuất, `revision` trước commit, `source` |
| `study-change` | Sau khi ghi giá trị, tăng revision và render | Không | `previousValue`, `value` đã commit, `revision` của commit, `source` |

Các field `detail` trong bài đều là primitive và object bao ngoài được đóng băng. Không đưa tham chiếu nút nội bộ, toàn bộ bản ghi người dùng hay dữ liệu không cần cho việc tích hợp vào event. `source` chỉ ghi đường đi trong mã (`user` từ handler nút, `api` từ method), không xác thực danh tính hay chứng minh một người thật đã thao tác; mã khác vẫn có thể kích hoạt nút hoặc phát event.

DOM có cơ chế `cancelable`, cờ đã hủy và giá trị boolean từ `dispatchEvent()`. Component phải tự dựa vào kết quả đó để quyết định có thực hiện hành động tiếp theo không; DOM không biết “tăng một lượt” của ứng dụng nghĩa là gì. Đối chiếu [DOM Standard: EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget) và [CustomEvent](https://dom.spec.whatwg.org/#interface-customevent).

### 4.2. Việc hủy ở đây là đồng bộ

Listener cần gọi `preventDefault()` ngay trong lượt phát event. Một hàm `async` không làm `dispatchEvent()` tự chờ Promise mà nó trả về. Nếu đi hỏi một dịch vụ rồi mới quyết định, phải thiết kế một API bất đồng bộ riêng có trạng thái đang chờ, quyền hủy, lỗi và chống kết quả cũ. Không nhét quy trình ấy vào event đồng bộ rồi gọi nó là “đã đợi xác nhận”. [MDN mô tả rõ tính đồng bộ của dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

Mã trong bài không gửi dữ liệu ra ngoài. Checkbox “Từ chối vượt 2 lượt” chỉ là một chính sách giao diện đồng bộ để quan sát luồng hủy, không phải kiểm tra quyền hạn hay ràng buộc của hệ thống lưu trữ.

### 4.3. `bubbles` và `composed` trả lời hai câu hỏi khác nhau

Hai event công khai được phát **tại host** bằng `this.dispatchEvent(...)`:

- `bubbles: true` cho phép container bên ngoài nghe thông báo bằng cách ủy quyền sự kiện.
- `composed: true` chọn cho event được phép đi qua ranh giới shadow phù hợp trên đường truyền, nếu host này lại được đặt trong một component khác.

Vì event được phát tại host, không nên giải thích `composed: true` là điều kiện để nó “thoát khỏi shadow root của chính bộ đếm”. Nó không bắt đầu ở nút nội bộ. Còn `click` bên trong là sự kiện tương tác riêng; trang không nên đếm mọi `click` rồi coi đó là một thay đổi số lượt. Xem [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed).

### 4.4. Sự kiện không phải một giao dịch phân tán

Listener chạy trong lúc lệnh đang thực hiện. Nó có thể nạp một `value` mới, khóa component hoặc tháo host khỏi trang. Ví dụ quy định:

1. Đề xuất lồng nhau qua `requestStep()` trả `busy`, không phát tiếp event.
2. Setter cấu hình và setter `value` vẫn được phép dùng.
3. Mỗi thay đổi có nghĩa trong mô hình hoặc vòng đời làm tăng `revision`.
4. Sau event đề xuất, nếu revision không còn đúng, đề xuất cũ không được commit.
5. Nếu listener sửa dữ liệu rồi hủy đề xuất, dữ liệu listener đã sửa **không bị rollback**.

Quy tắc cuối rất quan trọng. `canceled` chỉ nói đề xuất tăng/giảm của lượt đó không được áp dụng, không nói toàn bộ thế giới đã trở về trước khi listener chạy. Ví dụ không hứa có transaction, undo hoặc rollback cho mã của bên sử dụng.


### 4.5. Sơ đồ một lượt đề xuất

Sơ đồ mô tả chính sách của component, không phải toàn bộ thuật toán truyền sự kiện của DOM. Nhánh hủy chỉ hủy đề xuất của lượt đang xét; các thay đổi riêng của listener vẫn tồn tại.

```mermaid
flowchart TD
  A["Gọi requestStep hoặc handler nút"] --> B{"delta là 1 hoặc -1?"}
  B -->|"Không"| C["Ném lỗi tham số"]
  B -->|"Có"| D{"Đang phát sự kiện của lệnh khác?"}
  D -->|"Có"| E["Trả busy"]
  D -->|"Không"| F{"Còn kết nối và không khóa?"}
  F -->|"Không"| G["Trả disconnected hoặc disabled"]
  F -->|"Có"| H{"Giá trị đề xuất khác hiện tại?"}
  H -->|"Không"| I["Trả unchanged"]
  H -->|"Có"| J["Chụp revision và phát event đề xuất"]
  J --> K{"Event bị hủy?"}
  K -->|"Có"| L["Trả canceled, không rollback listener"]
  K -->|"Không"| M{"Kết nối, khóa và revision còn phù hợp?"}
  M -->|"Không"| N["Trả trạng thái từ chối theo thứ tự guard"]
  M -->|"Có"| O["Ghi giá trị, tăng revision và render"]
  O --> P["Phát event commit rồi chụp kết quả mới nhất"]
  L --> Q["Dọn cờ bận trong finally"]
  N --> Q
  P --> Q
```

Chú ý rằng guard `busy` chỉ chặn lệnh lồng, không cấm setter. Chính vì setter được phép hoạt động trong listener, kiểm tra revision sau event đề xuất là một bước độc lập không thể bỏ.

## 5. Ví dụ hoàn chỉnh: hai bộ đếm với một hợp đồng công khai

### 5.1. Dữ kiện và cách chạy

Lưu toàn bộ khối dưới vào một tệp HTML rồi mở trong trình duyệt có Custom Elements và Shadow DOM. Không cần máy chủ, tải thư viện hoặc dữ liệu thật. Hai bộ đếm bắt đầu với `DOM = 1/5`, `Sự kiện = 2/4`. Nút nạp trực tiếp đưa DOM về 2; nút yêu cầu đi qua cùng luồng với nút bên trong.

Bản demo dùng label, button và fieldset HTML gốc cho phần điều khiển. Trang chủ sở hữu một vùng thông báo `role="status"`; component không tạo thêm live region trùng lặp cho cùng một commit. Việc vùng status có được công nghệ hỗ trợ thông báo phù hợp hay không vẫn phải kiểm tra bằng tổ hợp trình duyệt và công nghệ hỗ trợ thực tế.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hợp đồng công khai của bộ đếm lượt học</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto; padding: 0 1rem; max-width: 64rem; }
    button, input { font: inherit; }
    button { padding: .45rem .75rem; }
    :focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
    .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: 1rem; }
    .tools { display: flex; flex-wrap: wrap; gap: .75rem; align-items: center; margin: 1rem 0; }
    .hint { color: #374151; }
    #decision { min-height: 3em; border-inline-start: .3rem solid #2563eb; padding-inline-start: .7rem; }
  </style>
</head>
<body>
  <main id="workspace">
    <h1>Chọn số lượt luyện tập</h1>
    <p class="hint">Dữ liệu giả chỉ tồn tại trong bộ nhớ của trang. Tải lại để bắt đầu lại.</p>
    <div class="cards">
      <study-amount id="dom-counter" caption="Luyện DOM" max="5"></study-amount>
      <study-amount id="events-counter" caption="Luyện sự kiện" max="4"></study-amount>
    </div>
    <div class="tools">
      <label><input id="limit-two" type="checkbox"> Từ chối đề xuất vượt 2 lượt</label>
      <label><input id="lock-dom" type="checkbox"> Khóa thao tác của bộ đếm DOM</label>
    </div>
    <div class="tools">
      <button id="load-two" type="button">Nạp trực tiếp DOM = 2</button>
      <button id="request-one" type="button">Yêu cầu DOM tăng 1</button>
      <button id="read-state" type="button">Đọc snapshot DOM</button>
    </div>
    <p id="decision" role="status">Đang chuẩn bị component.</p>
    <h2>Lịch sử sự kiện gần nhất</h2>
    <ol id="history"></ol>
    <noscript>Ví dụ cần JavaScript; không có tác vụ gửi biểu mẫu nào được thực hiện.</noscript>
  </main>
  <script>
    "use strict";

    const DEFAULT_MAX = 5;
    const DEFAULT_CAPTION = "Số lượt luyện tập";

    function readLimit(raw) {
      if (raw === null || !/^[0-9]+$/.test(raw)) return DEFAULT_MAX;
      const number = Number(raw);
      return Number.isInteger(number) && number >= 1 && number <= 20
        ? number : DEFAULT_MAX;
    }

    function readCaption(raw) {
      const value = raw === null ? "" : raw.trim();
      return value.length >= 1 && value.length <= 80 ? value : DEFAULT_CAPTION;
    }

    class StudyAmount extends HTMLElement {
      static observedAttributes = ["caption", "max", "disabled"];
      #value = 0;
      #revision = 0;
      #dispatching = false;
      #fieldset;
      #legend;
      #count;
      #minus;
      #plus;

      constructor() {
        super();
        const doc = this.ownerDocument;
        const root = this.attachShadow({ mode: "open" });
        const style = doc.createElement("style");
        style.textContent = `
          :host { display: block; }
          fieldset { border: 1px solid #6b7280; border-radius: .6rem; padding: 1rem; }
          legend { font-weight: 700; }
          .actions { display: flex; flex-wrap: wrap; gap: .6rem; }
          button { font: inherit; padding: .4rem .7rem; }
          button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
          p { margin-block: .5rem .8rem; }
        `;
        this.#fieldset = doc.createElement("fieldset");
        this.#legend = doc.createElement("legend");
        this.#count = doc.createElement("p");
        const actions = doc.createElement("div");
        actions.className = "actions";
        this.#minus = doc.createElement("button");
        this.#minus.type = "button";
        this.#minus.textContent = "Giảm một lượt";
        this.#plus = doc.createElement("button");
        this.#plus.type = "button";
        this.#plus.textContent = "Tăng một lượt";
        this.#minus.addEventListener("click", () => this.#step(-1, "user"));
        this.#plus.addEventListener("click", () => this.#step(1, "user"));
        actions.append(this.#minus, this.#plus);
        this.#fieldset.append(this.#legend, this.#count, actions);
        root.append(style, this.#fieldset);
      }

      connectedCallback() {
        this.#revision += 1;
        this.#render();
      }

      disconnectedCallback() {
        this.#revision += 1;
      }

      attributeChangedCallback(name, oldValue, newValue, namespace) {
        if (namespace !== null || oldValue === newValue) return;
        this.#value = Math.min(this.#value, this.max);
        this.#revision += 1;
        this.#render();
      }

      get caption() {
        return readCaption(this.getAttributeNS(null, "caption"));
      }
      set caption(value) {
        if (typeof value !== "string") throw new TypeError("caption phải là chuỗi.");
        const next = value.trim();
        if (next.length < 1 || next.length > 80) {
          throw new RangeError("caption sau trim phải dài từ 1 đến 80 đơn vị mã.");
        }
        this.setAttributeNS(null, "caption", next);
      }

      get max() {
        return readLimit(this.getAttributeNS(null, "max"));
      }
      set max(value) {
        if (typeof value !== "number") throw new TypeError("max phải là number.");
        if (!Number.isInteger(value) || value < 1 || value > 20) {
          throw new RangeError("max phải là số nguyên từ 1 đến 20.");
        }
        this.setAttributeNS(null, "max", String(value));
      }

      get disabled() {
        return this.hasAttributeNS(null, "disabled");
      }
      set disabled(value) {
        if (typeof value !== "boolean") throw new TypeError("disabled phải là boolean.");
        if (value) this.setAttributeNS(null, "disabled", "");
        else this.removeAttributeNS(null, "disabled");
      }

      get value() {
        return this.#value;
      }
      set value(value) {
        if (typeof value !== "number") throw new TypeError("value phải là number.");
        if (!Number.isInteger(value) || value < 0 || value > this.max) {
          throw new RangeError("value phải là số nguyên trong khoảng 0 đến max.");
        }
        if (value === this.#value) return;
        this.#value = value;
        this.#revision += 1;
        this.#render();
      }

      get state() {
        return Object.freeze({
          value: this.#value,
          max: this.max,
          disabled: this.disabled,
          revision: this.#revision
        });
      }

      requestStep(delta) {
        return this.#step(delta, "api");
      }

      #result(status) {
        return Object.freeze({ status, ...this.state });
      }

      #step(delta, source) {
        if (delta !== 1 && delta !== -1) {
          throw new RangeError("delta chỉ nhận 1 hoặc -1.");
        }
        if (this.#dispatching) return this.#result("busy");
        if (!this.isConnected) return this.#result("disconnected");
        if (this.disabled) return this.#result("disabled");
        const previousValue = this.#value;
        const nextValue = Math.max(0, Math.min(this.max, previousValue + delta));
        if (nextValue === previousValue) return this.#result("unchanged");
        const revision = this.#revision;
        const detail = Object.freeze({ previousValue, value: nextValue, revision, source });
        this.#dispatching = true;
        try {
          const allowed = this.dispatchEvent(new CustomEvent("study-before-change", {
            detail, bubbles: true, composed: true, cancelable: true
          }));
          if (!allowed) return this.#result("canceled");
          if (!this.isConnected) return this.#result("disconnected");
          if (this.disabled) return this.#result("disabled");
          if (this.#revision !== revision) return this.#result("superseded");
          this.#value = nextValue;
          this.#revision += 1;
          this.#render();
          this.dispatchEvent(new CustomEvent("study-change", {
            detail: Object.freeze({
              previousValue, value: nextValue, revision: this.#revision, source
            }),
            bubbles: true, composed: true, cancelable: false
          }));
          return this.#result("changed");
        } finally {
          this.#dispatching = false;
        }
      }

      #render() {
        this.#legend.textContent = this.caption;
        this.#count.textContent = `${this.#value} lượt đã chọn, tối đa ${this.max} lượt.`;
        this.#fieldset.disabled = this.disabled;
        this.#minus.disabled = this.disabled || this.#value === 0;
        this.#plus.disabled = this.disabled || this.#value === this.max;
      }
    }

    customElements.define("study-amount", StudyAmount);
    const workspace = document.querySelector("#workspace");
    const domCounter = document.querySelector("#dom-counter");
    const eventsCounter = document.querySelector("#events-counter");
    const decision = document.querySelector("#decision");
    const history = document.querySelector("#history");
    const limitTwo = document.querySelector("#limit-two");

    function addHistory(text) {
      const row = document.createElement("li");
      row.textContent = text;
      history.append(row);
      while (history.children.length > 8) history.firstElementChild.remove();
    }

    workspace.addEventListener("study-before-change", event => {
      if (!(event.target instanceof StudyAmount)) return;
      const { previousValue, value, source } = event.detail;
      addHistory(`${event.target.caption}: đề xuất ${previousValue} → ${value} (${source}).`);
      if (limitTwo.checked && value > 2) {
        event.preventDefault();
        decision.textContent = "Đã từ chối đề xuất vượt hai lượt; giá trị cũ được giữ nếu không có mã khác sửa.";
      }
    });

    workspace.addEventListener("study-change", event => {
      if (!(event.target instanceof StudyAmount)) return;
      const { previousValue, value, revision, source } = event.detail;
      addHistory(`${event.target.caption}: đã commit ${previousValue} → ${value}, revision ${revision} (${source}).`);
      decision.textContent = `${event.target.caption}: đã chọn ${value} lượt.`;
    });

    document.querySelector("#load-two").addEventListener("click", () => {
      domCounter.value = 2;
      decision.textContent = "Trang vừa nạp DOM = 2 bằng property; không có event nghiệp vụ mới.";
    });
    document.querySelector("#request-one").addEventListener("click", () => {
      const result = domCounter.requestStep(1);
      if (result.status !== "changed" && result.status !== "canceled") {
        decision.textContent = `Kết quả lệnh: ${result.status}; DOM hiện có ${result.value} lượt.`;
      }
    });
    document.querySelector("#read-state").addEventListener("click", () => {
      decision.textContent = `Snapshot DOM: ${JSON.stringify(domCounter.state)}`;
    });
    document.querySelector("#lock-dom").addEventListener("change", event => {
      domCounter.disabled = event.currentTarget.checked;
      decision.textContent = domCounter.disabled ? "Đã khóa thao tác DOM." : "Đã mở lại thao tác DOM.";
    });

    domCounter.value = 1;
    eventsCounter.value = 2;
    decision.textContent = "Đã nạp dữ liệu ban đầu, chưa có event nghiệp vụ.";
  </script>
</body>
</html>
```


**Sản phẩm đầu ra cần đối chiếu:** một tệp HTML có hai instance độc lập và mã trang chỉ sử dụng property, method, event công khai. Với trang vừa mở và không có listener thử nghiệm bổ sung, các đầu ra sau phải dự đoán được:

| Đầu vào tác vụ | Đầu ra dữ liệu | Đầu ra tích hợp |
| --- | --- | --- |
| DOM đang 1, gọi `requestStep(1)` | DOM thành 2; bộ đếm Sự kiện vẫn 2 | Một đề xuất và một commit của DOM; kết quả `changed` |
| Gán `domCounter.value = 2` | DOM thành 2 nếu chưa là 2 | Không phát hai event nghiệp vụ; trang tự thông báo thao tác nạp |
| DOM đang 2, bật từ chối vượt 2 rồi yêu cầu tăng | DOM giữ 2 nếu không có listener khác sửa | Có đề xuất, không có commit; kết quả `canceled` |
| Đọc `state` rồi thực hiện một thay đổi hợp lệ | Snapshot cũ không đổi | Object lần đọc mới khác identity và phản ánh dữ liệu mới |

Không lấy số dòng lịch sử làm số commit: demo còn ghi cả đề xuất. Phải phân biệt loại event trong từng dòng và chỉ dùng bảng này trong điều kiện đầu vào đã nêu.

### 5.2. Đọc luồng qua các bất biến

**Bất biến dữ liệu:** sau mỗi đường cập nhật được hỗ trợ, `value` là số nguyên và `0 <= value <= max`. Setter kiểm tra trước khi ghi. Khi một attribute làm thay đổi giới hạn hiệu lực, callback kẹp giá trị vào giới hạn mới. Đầu vào sai không được biến thành một phần trạng thái hợp lệ chỉ vì nó hiển thị được.

**Bất biến quyền sở hữu:** trang không giữ tham chiếu tới `#count`, `#plus` hoặc `#minus`. Việc gán label và count đều qua `textContent`. Shadow root mở giúp quan sát khi học, không biến cấu trúc con thành API được hỗ trợ. Nó cũng không tạo ranh giới quyền hạn giữa các script trên cùng trang.

**Bất biến sự kiện:** một đề xuất được commit tạo một `study-before-change` rồi một `study-change`. Biên không đổi, đang khóa, chưa kết nối và lời gọi lồng nhau kết thúc sớm. `value = 2` không đi qua cặp event đó, kể cả khi nó thật sự đổi dữ liệu.

**Bất biến thời điểm:** ngay khi listener `study-change` chạy, commit tương ứng đã được ghi và render đã được gọi. Điều này không có nghĩa trình duyệt đã vẽ xong một frame hay công nghệ hỗ trợ đã thông báo. Nó chỉ mô tả thứ tự mã trong component.

**Bất biến phiên bản:** `revision` là dấu hiệu nội bộ được công khai để đối chiếu ảnh chụp, không phải số lần người dùng tăng giá trị. Nhãn, giới hạn, disabled, giá trị và vòng đời đều có thể làm nó tăng. Không lưu nó như ID nghiệp vụ bền vững và không dựa vào một số revision khởi tạo cụ thể.

### 5.3. Ba quyết định có thể chọn khác trong một sản phẩm

1. **Nạp trực tiếp im lặng, lệnh có event:** phù hợp trang cần đưa dữ liệu vào mà không nhận echo. Nếu chọn mọi thay đổi đều có event, phải thêm thông tin nguyên nhân và thiết kế chống vòng lặp ngay từ đầu.
2. **Giới hạn mới kẹp giá trị cũ:** giúp bất biến miền giá trị luôn đúng. Một API khác có thể từ chối việc hạ giới hạn hoặc đánh dấu cấu hình lỗi; khi đổi chính sách phải xem đó là thay đổi hành vi công khai.
3. **Chỉ nhận bước ±1:** giữ method nhỏ và dễ kiểm thử. Nhận một số bất kỳ có thể tiện hơn nhưng kéo theo quy tắc bước phân số, quá lớn và giới hạn; không nên mở rộng chỉ vì việc viết thêm một tham số có vẻ rẻ.

### 5.4. Những nhánh biên dễ bỏ sót

| Tình huống | Kết quả theo hợp đồng của demo | Điều cần đối chiếu |
| --- | --- | --- |
| Tăng khi đã ở `max` | `unchanged`, không có cặp event | Nút bị vô hiệu và method cũng tự kiểm tra |
| Đang `disabled` nhưng trang gán `value` | Setter vẫn nhận giá trị hợp lệ, không event nghiệp vụ | Khóa thao tác không đồng nghĩa khóa nạp dữ liệu |
| Đề xuất 2 → 3 bị `preventDefault()` | `canceled`, không có `study-change` cho đề xuất | Listener khác có thể đã làm thay đổi riêng của nó |
| Listener đề xuất gán `value = 0` | Lệnh cũ trả `superseded`; không ghi lại số đề xuất cũ | Dữ liệu mới có revision khác |
| Listener đề xuất khóa component | Lệnh cũ trả `disabled` theo thứ tự ưu tiên trong mã | Không dùng revision để vượt qua khóa mới |
| Listener tháo host rồi gắn lại trong cùng lượt | Revision vòng đời thay đổi, đề xuất cũ bị bỏ | Không chỉ nhìn `isConnected` tại thời điểm cuối |
| Listener gọi lại `requestStep(1)` | Lời gọi bên trong trả `busy` | Cờ được gỡ trong `finally` |
| Listener sau commit gán một `value` khác | Event vẫn mô tả commit đã xảy ra; kết quả trả về chụp trạng thái mới nhất | Không đồng nhất payload lịch sử với trạng thái hiện tại |

Cột cuối là những điều cần kiểm thử bằng mã và trình duyệt, không phải báo cáo rằng mọi tổ hợp trình duyệt đã được chạy.

## 6. Dùng kết quả lệnh mà không suy diễn quá mức

Các trạng thái trả về của `requestStep()` có ý nghĩa hẹp:

- `changed`: đề xuất của lượt này đã commit. Listener sau commit vẫn có quyền nạp trạng thái mới trước khi method trả về.
- `unchanged`: đã chạm biên nên không có đề xuất cần phát.
- `disabled`: component bị khóa trước hoặc sau event đề xuất.
- `disconnected`: lệnh không được áp dụng khi host không còn kết nối ở điểm kiểm tra.
- `canceled`: event đề xuất bị hủy; không có rollback cho tác dụng phụ của listener.
- `superseded`: một cập nhật hoặc lần đổi vòng đời đã làm đề xuất cũ hết hiệu lực.
- `busy`: đang nằm trong luồng phát đề xuất/thông báo của một lệnh khác.

Thứ tự kiểm tra trong code cũng là hợp đồng. Chẳng hạn một listener vừa hủy vừa khóa host sẽ làm kết quả là `canceled`, vì mã kiểm tra cờ hủy trước. Nếu bên sử dụng cần nhiều nguyên nhân đồng thời, một chuỗi trạng thái đơn không đủ; cần một thiết kế kết quả khác.

Tham số sai ném lỗi ngay cả khi component đang khóa, vì validation đứng trước guard trạng thái. API phân biệt lỗi lập trình như `requestStep(0)` với một lệnh hợp lệ nhưng không được áp dụng như `requestStep(1)` lúc disabled. Đừng bắt tất cả rồi biến thành một chữ “thất bại” không còn thông tin.

Ví dụ đọc snapshot độc lập trong Console sau khi trang đã chạy:

```js
const counter = document.querySelector("#dom-counter");
const before = counter.state;
counter.value = before.value === 0 ? 1 : 0;
console.log(before.value, counter.state.value);
console.log(Object.isFrozen(before));
```

`before.value` giữ giá trị đã chụp. Đoạn trên không tìm phần tử con bên trong shadow root, không cần biết component render bằng node nào và không cần giả lập một cú bấm.

## 7. Kiểm soát gọi lại, thay đổi đồng bộ và lỗi listener

### 7.1. Vì sao chỉ có `#dispatching` vẫn chưa đủ?

Cờ ngăn lệnh lồng nhau không ngăn setter. Nếu chỉ đọc `nextValue`, phát event rồi ghi ngay số đó, một listener có thể đã nạp dữ liệu mới hợp lệ nhưng bị code cũ ghi đè. Revision giúp nhận ra mình không còn quyền áp dụng đề xuất ban đầu.

Đây là một kỹ thuật điều phối đồng bộ trong phạm vi component, không phải khóa dữ liệu toàn hệ thống. Nó không bảo vệ file, dịch vụ hay dữ liệu của tab khác. Khi công việc trở thành bất đồng bộ, cần mang dấu hiệu sở hữu qua từng lần chờ và xác định lại lúc nào một kết quả còn quyền cập nhật.

### 7.2. Setter không phải một thông báo lỗi tới người dùng

Setter ném `TypeError` hoặc `RangeError` vì bên gọi vi phạm hợp đồng. Mã tích hợp nên validate dữ liệu ở ranh giới của nó và có cách trình bày lỗi phù hợp. Không kỳ vọng trình đọc màn hình tự đọc một exception trên Console.

Trong demo, các nút trang chỉ nạp giá trị hằng hợp lệ. Với dữ liệu đến từ bên ngoài, cần kiểm tra schema và miền giá trị trước khi gán. Không đưa một object nguyên bản chưa kiểm tra vào component rồi coi shadow root là nơi làm dữ liệu trở nên đáng tin.

### 7.3. Exception từ listener không phải cơ chế veto

`preventDefault()` là đường hủy được API này hỗ trợ. Ném lỗi trong listener không thay thế cho nó. Lỗi listener DOM có cách báo riêng và không nên được hiểu là một giá trị trả về của `dispatchEvent()`. Khi muốn từ chối, hãy hủy rõ ràng và trình bày lý do ở lớp tích hợp. Xem phần ngoại lệ của [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

`try/finally` trong component bảo đảm cờ bận được dọn khi chính đường thực thi rời khỏi khối. Nó không phải hộp gom mọi lỗi từ các listener bên ngoài thành một transaction thất bại.

## 8. Khi ghép component vào ứng dụng lớn hơn

### 8.1. Thời điểm nạp và property gán sớm

Demo đăng ký tên trước rồi mới lấy instance và gán property. Nó không triển khai replay own-property được gán trước lúc nâng cấp. Nếu trang dùng tải định nghĩa muộn, phải giải quyết bài toán đó trong thiết kế tích hợp hoặc bổ sung chính sách replay đã được kiểm thử. Không gọi `whenDefined()` là bảo đảm mọi instance đã render, có dữ liệu và đạt độ sẵn sàng riêng của ứng dụng.

Constructor chỉ tạo trạng thái instance và shadow tree; không đọc attribute của host ở đó. Markup được đọc qua getter trong callback và render. Đây là cách giữ demo phù hợp với các yêu cầu constructor của [HTML Standard](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance).

### 8.2. Wrapper framework không nên tạo một hợp đồng thứ hai trái ngược

Một wrapper có thể ánh xạ input của framework sang property và event sang callback. Tuy nhiên, cần giữ nguyên các điểm quan trọng:

- `disabled="false"` trong HTML vẫn là attribute có mặt, không phải boolean false của property.
- Thay `value` bằng mã không tự trở thành một hành động người dùng.
- Listener callback phải biết payload là ảnh chụp của lần commit nào.
- Không gọi `requestStep()` trong phản ứng của chính `study-change` mà không có chủ đích; cờ `busy` sẽ chặn lệnh lồng trong ví dụ.
- Khi wrapper bị tháo, nó phải dọn listener mà nó gắn vào nơi sống lâu hơn wrapper.

Hai nút nội bộ được tạo một lần và listener gắn trên chính các node do instance sở hữu. Component không đăng ký listener toàn cục hoặc timer nên không cần một vòng tháo/gắn tài nguyên ngoài theo mỗi lần kết nối. Điều này không áp dụng tự động cho một phiên bản có thêm `window` listener, observer hoặc tác vụ nền.

### 8.3. Tương thích là cả tên lẫn hành vi

Đổi tên event chắc chắn ảnh hưởng bên dùng, nhưng giữ tên mà đổi thời điểm phát cũng có thể phá tích hợp. Những thay đổi sau cần xem xét như thay đổi hợp đồng:

- Trước đây gán `value` im lặng, nay tự phát `study-change`.
- Trước đây event sau commit, nay phát trước khi cập nhật state.
- Trước đây `detail.value` là number, nay trở thành string.
- Trước đây event không hủy được, nay bên dùng bắt đầu dựa vào quyền veto.
- Trước đây getter trả snapshot, nay trả object đang sống.
- Trước đây hạ `max` kẹp giá trị, nay ném lỗi.

Thêm một field tùy chọn thường dễ tích hợp hơn đổi ý nghĩa field hiện có, nhưng không nên gọi mọi thay đổi thêm field là luôn tương thích: một bên dùng đang so sánh chính xác schema cũng có thể bị ảnh hưởng. Tài liệu và kiểm thử hợp đồng mới là nơi phân xử.

## 9. Kiểm thử bằng đúng lớp bằng chứng

Các ca dưới đây là **kế hoạch để chạy**, không phải kết quả browser hoặc công nghệ hỗ trợ đã được thực hiện. Kiểm tra logic bằng mock giúp tìm lỗi thuật toán; nó không chứng minh native upgrade, đường truyền qua shadow tree, focus, bàn phím hoặc thông báo thực tế.

### 9.1. Bảng ca chức năng

Mỗi ca nên bắt đầu bằng một bản trang mới, trừ khi bước đầu ghi khác. Không dùng số revision khởi tạo tuyệt đối làm tiêu chí; chỉ so sánh tăng hay giữ và tính nhất quán của payload.

| Ca | Thao tác | Kỳ vọng cần ghi nhận |
| --- | --- | --- |
| Khởi tạo | Mở trang | DOM = 1/5, sự kiện = 2/4, lịch sử rỗng |
| Cách ly instance | Tăng bộ đếm sự kiện | DOM không đổi; payload/nhãn đúng instance |
| Nạp trực tiếp | Bấm “Nạp trực tiếp DOM = 2” | Giá trị đúng, không thêm cặp event nghiệp vụ |
| Lệnh API | Từ DOM = 1 gọi tăng 1 | Một đề xuất và một commit, `source = api` |
| Đường người dùng | Bấm nút tăng trong DOM | Cùng quy tắc dữ liệu, `source = user` |
| Veto | DOM = 2, bật checkbox từ chối, tăng | Giá trị giữ 2, không có event commit cho đề xuất đó |
| Chạm biên | Gán DOM = 5 rồi yêu cầu tăng | `unchanged`, không phát đề xuất |
| Đang khóa | Khóa DOM, yêu cầu tăng | `disabled`; hai nút nội bộ không dùng được |
| Khóa nhưng nạp | Trong trạng thái khóa, gán DOM = 2 | Giá trị cập nhật; không có event nghiệp vụ |
| Giới hạn mới | Gán DOM = 5 rồi đặt `max = 3` | Giá trị kẹp về 3, không tạo cặp event nghiệp vụ |
| Đầu vào sai | Thử `value = -1`, `max = "5"` | Lỗi đúng loại, trạng thái cũ giữ nguyên |
| Snapshot | Đọc snapshot rồi đổi giá trị | Object cũ không đổi, object lần đọc sau độc lập |

### 9.2. Ca có listener chủ động can thiệp

Có thể dùng Console để quan sát một lần `superseded`. Lấy một trang mới, tắt checkbox từ chối, rồi chạy:

```js
const targetCounter = document.querySelector("#dom-counter");
targetCounter.value = 1;
targetCounter.addEventListener("study-before-change", () => {
  targetCounter.value = 0;
}, { once: true });
const result = targetCounter.requestStep(1);
console.log(result.status, targetCounter.value);
```

Kỳ vọng theo thuật toán là `superseded` và `0`. Một đề xuất đã tính từ 1 lên 2 không được ghi đè dữ liệu 0 mà listener vừa nạp. Listener trên container của trang có thể vẫn ghi dòng “đề xuất”; dòng đó không phải bằng chứng đã commit.

Thử riêng lời gọi lồng nhau bằng một listener `{ once: true }` gọi `requestStep(1)`, lưu kết quả lồng vào một biến và không đổi setter. Kết quả bên trong cần là `busy`; lệnh ngoài vẫn có thể commit. Thử tiếp tháo/gắn lại host trong listener, nhưng phải đưa host trở lại đúng chỗ và giữ tham chiếu khi chạy. Revision vòng đời cần làm đề xuất cũ hết hiệu lực.

Không để nhiều listener thử nghiệm của các ca khác nhau tích lũy rồi kết luận một ca độc lập thất bại. Dùng trang mới hoặc gỡ đúng listener của mình.

### 9.3. Kiểm tra thao tác và hỗ trợ tiếp cận

Một lượt kiểm thử thủ công nên ghi hệ điều hành, trình duyệt/phiên bản, thiết lập bàn phím và công nghệ hỗ trợ nếu có. Đi hết tác vụ tăng, giảm, khóa, mở khóa, veto và đọc giá trị; không chỉ chụp giao diện ban đầu.

- Dùng Tab/Shift+Tab tới các nút; viền focus phải thấy được.
- Kích hoạt nút theo thao tác bàn phím gốc; không coi `dispatchEvent(new KeyboardEvent(...))` là tương đương.
- Xác nhận nút ở biên và trạng thái khóa không còn hoạt động, nhưng trang vẫn đọc được nhãn và số lượt.
- Theo dõi focus khi nút đang tập trung trở thành disabled tại biên; nếu luồng thực tế bị đứt, cần điều chỉnh thiết kế và kiểm tra lại, không tự tuyên bố cách xử lý của mọi trình duyệt.
- Với công nghệ hỗ trợ, kiểm tra ngữ cảnh fieldset/legend, tên nút, thông báo được chấp nhận và bị từ chối; ghi điều thật sự quan sát được thay vì dự đoán câu đọc.
- Đối chiếu việc chỉ trang sở hữu vùng status có tránh thông báo lặp trong tổ hợp đang chạy hay không.

Hướng dẫn [WAI về nhóm điều khiển](https://www.w3.org/WAI/tutorials/forms/grouping/) giúp xem lại ngữ cảnh của fieldset/legend. Một ví dụ dùng HTML gốc vẫn cần được kiểm tra trong sản phẩm; nó không tự mang một chứng nhận tuân thủ WCAG.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần xem | Hướng sửa |
| --- | --- | --- |
| Trang phải tìm `.plus` bên trong shadow root | Mã tích hợp phụ thuộc chi tiết triển khai | Cung cấp method có ngữ nghĩa và tài liệu kết quả |
| Gán giá trị từ mô hình lại làm phát một chuỗi event | Không phân biệt nạp dữ liệu và lệnh | Chọn chính sách thông báo rõ ràng, thêm kiểm thử chống echo |
| Payload chứa node nội bộ | Event đang xuất bản cấu trúc DOM ngoài ý muốn | Gửi ID nghiệp vụ hoặc dữ liệu nhỏ có kiểu rõ ràng |
| Listener sửa `detail` và các listener khác thấy dữ liệu lạ | Đang dùng chung object có thể thay đổi | Tạo snapshot phù hợp; bảo vệ cấu trúc lồng nhau theo hợp đồng |
| `disabled="false"` vẫn khóa | Hiểu sai attribute boolean | Xóa attribute hoặc dùng `counter.disabled = false` |
| UI báo đã đổi dù event bị hủy | Commit/render trước khi kiểm tra veto | Phân biệt đề xuất và commit; chỉ áp dụng sau khi được phép |
| `return false` không hủy đề xuất | Nhầm callback DOM với một quy ước thư viện khác | Gọi `preventDefault()` khi event cho phép hủy |
| Sau `await` mới hủy nhưng giá trị đã đổi | Dùng event đồng bộ như một Promise xác nhận | Thiết kế luồng bất đồng bộ riêng, không hứa `dispatchEvent` chờ |
| Dữ liệu mới của listener bị ghi đè | Đề xuất cũ không kiểm tra lại quyền sở hữu | So sánh revision và trạng thái sau khi phát đề xuất |
| Tràn chuỗi sự kiện lồng nhau | Listener gọi lại lệnh phát event | Định nghĩa chính sách reentrancy và kiểm thử `busy` |
| Hạ giới hạn làm giá trị vượt miền | Config và state không có chính sách phối hợp | Kẹp, từ chối hoặc đánh dấu lỗi theo hợp đồng đã chọn |
| Thay layout nội bộ làm hỏng nhiều màn hình | CSS selector/node nội bộ bị dùng như API | Đưa kiểm thử tích hợp về property, method, event và tác vụ người dùng |

## Bài thực hành

Các bài độc lập, dùng dữ liệu hư cấu và một bản sao mới của demo. Tắt hai checkbox trước khi bắt đầu bài 2–4; mỗi đoạn Console trong đáp án được bọc khối để có thể chạy lại mà không trùng khai báo. Các kỳ vọng dưới đây dùng để tự đối chiếu, không phải báo cáo đã thử trình duyệt.

### Bài 1: Phân loại yêu cầu trước khi thêm API

Một trang cần nạp số lượt, đọc tối đa, ẩn một nút bên trong, đưa ra đề xuất giảm và lưu lịch sử commit. Với từng yêu cầu, chọn property, method, event hoặc từ chối xuất bản chi tiết. Đầu ra là bảng năm hàng có bề mặt API, hướng dữ liệu và lý do; riêng yêu cầu “ẩn nút” phải nêu một cách làm không phụ thuộc selector nội bộ.

### Bài 2: Chứng minh snapshot độc lập

Lấy snapshot khi DOM = 1, sau đó gán DOM = 2. Ghi dữ kiện cần quan sát để chứng minh object cũ không phải state sống. Thử sửa snapshot trong strict mode, nhưng không sửa code component. Đầu ra gồm hai giá trị, kết quả so sánh identity, kết quả đóng băng và loại lỗi khi thử gán; không suy diễn thành sao chép sâu.

### Bài 3: Một đề xuất bị hủy nhưng state vẫn thay đổi

Thêm listener một lần: nó gán value = 0 rồi gọi preventDefault() cho đề xuất tăng từ 1 lên 2. Dự đoán trước khi chạy: status, giá trị cuối và số commit event của đề xuất. Đầu ra cần có phép đếm study-change riêng, không dùng tổng số dòng lịch sử; dọn listener đếm của mình khi xong.

### Bài 4: Đề xuất và thông báo sau commit có đọc cùng state không?

Gắn hai listener quan sát, không can thiệp. Từ DOM = 1, gọi requestStep(1). Ghi event.detail, counter.state tại mỗi event và kết quả method. Đầu ra là hai bản ghi theo đúng thứ tự trước/sau; giải thích quan hệ revision bằng so sánh tương đối, không bằng một số khởi tạo cố định. Cho biết dữ kiện nào chưa chứng minh frame đã được vẽ.

### Bài 5: Viết thay đổi tương thích một cách có trách nhiệm

Xét riêng hai đề xuất: thêm field reason vào payload; đổi detail.value từ number sang string để thuận tiện cho biểu mẫu. Giữ nguyên các phần khác của hợp đồng khi đánh giá từng đề xuất. Đầu ra gồm quyết định cho từng thay đổi, các bên dùng cần kiểm tra, và ít nhất ba ca hồi quy có dữ liệu vào, kỳ vọng cùng tiêu chí phát hiện lỗi. Không viết chung một lời hứa “chỉ thêm tính năng”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Yêu cầu | Bề mặt và hướng dữ liệu | Lý do |
| --- | --- | --- |
| Nạp số lượt | Ghi property value từ trang vào component | Là nạp trạng thái, không giả làm thao tác người dùng; setter kiểm tra kiểu và miền |
| Đọc tối đa | Đọc property max từ component | Getter trả giới hạn hiệu lực; không phải tự parse lại chuỗi attribute thô |
| Ẩn nút nội bộ | Không xuất bản selector của nút | Nếu mục đích là khóa thì dùng disabled; một chế độ hiển thị khác cần API có ý nghĩa và được kiểm thử riêng |
| Đề xuất giảm | Gọi requestStep(-1) | Đi qua guard, veto và commit chung với đường thao tác nút |
| Lưu lịch sử commit | Nghe study-change ở host/container phù hợp | Event đã commit có payload lịch sử; study-before-change chưa chứng minh thay đổi được chấp nhận |

“Ẩn nút bên trong” cần hỏi lại mục đích tác vụ: nếu là khóa thao tác đã có disabled; nếu là chế độ hiển thị mới thì cần một hợp đồng riêng, không giao selector nội bộ cho trang tự sửa. Việc root mở chỉ cho phép quan sát kỹ thuật, không bắt trang phụ thuộc tên class hoặc thứ tự node.

### Đáp án bài 2

Chạy trên trang mới đã khởi tạo:

```js
(() => {
  "use strict";
  const counter = document.querySelector("#dom-counter");
  counter.value = 1;
  const before = counter.state;
  counter.value = 2;
  const after = counter.state;
  let writeError = "không có";
  try {
    before.value = 99;
  } catch (error) {
    writeError = error.name;
  }
  console.log({
    beforeValue: before.value,
    afterValue: after.value,
    distinctObjects: before !== after,
    frozen: Object.isFrozen(before),
    writeError
  });
})();
```

Kết quả dự kiến là 1, 2, true, true và TypeError. Snapshot cũ có value = 1, snapshot mới có value = 2, hai lần đọc không cùng identity và object cũ đã đóng băng. Trong strict mode, gán một field không ghi được ném lỗi; điều cần chứng minh không phải “mọi object lồng nhau đều được sao chép sâu”. API hiện tại chỉ trả primitive nên không có tham chiếu con sống cần bảo vệ thêm.

### Đáp án bài 3

```js
{
  const counter = document.querySelector("#dom-counter");
  counter.disabled = false;
  counter.value = 1;
  let commitCount = 0;
  const countCommit = () => { commitCount += 1; };
  const changeThenCancel = event => {
    counter.value = 0;
    event.preventDefault();
  };
  counter.addEventListener("study-change", countCommit);
  counter.addEventListener("study-before-change", changeThenCancel, { once: true });
  try {
    const result = counter.requestStep(1);
    console.log(result.status, counter.value, commitCount);
  } finally {
    counter.removeEventListener("study-change", countCommit);
    counter.removeEventListener("study-before-change", changeThenCancel);
  }
}
```

Kỳ vọng canceled, 0 và 0. Status là canceled vì code xét veto trước revision; giá trị cuối là 0, không có study-change cho đề xuất 1 → 2. Tác dụng phụ setter là một cập nhật riêng được hợp đồng cho phép; veto không rollback nó. Nếu yêu cầu sản phẩm là cấm sửa trong lúc đề xuất, cần thay cả hợp đồng lẫn thực thi, không chỉ đổi một câu mô tả. Listener trang vẫn có thể ghi đề xuất vào lịch sử, nên đếm dòng sẽ cho kết luận sai.

### Đáp án bài 4

```js
{
  const counter = document.querySelector("#dom-counter");
  counter.disabled = false;
  counter.value = 1;
  const initialRevision = counter.state.revision;
  const records = [];
  const observe = event => {
    records.push({
      type: event.type,
      detail: event.detail,
      state: counter.state
    });
  };
  counter.addEventListener("study-before-change", observe);
  counter.addEventListener("study-change", observe);
  let result;
  try {
    result = counter.requestStep(1);
  } finally {
    counter.removeEventListener("study-before-change", observe);
    counter.removeEventListener("study-change", observe);
  }
  console.log({ initialRevision, records, result });
}
```

Gọi revision ban đầu là r, khi không có listener khác thay đổi trạng thái:

| Mốc quan sát | detail | state tại mốc đó |
| --- | --- | --- |
| study-before-change | previousValue = 1, value = 2, revision = r, source = api | value = 1, revision = r |
| study-change | previousValue = 1, value = 2, revision = r + 1, source = api | value = 2, revision = r + 1 |
| Method trả về | Không phải event mới | status = changed, value = 2, revision = r + 1 |

Ở event trước commit, state vẫn là giá trị cũ; event sau commit chứa giá trị mới và revision mới. Kết quả method phản ánh trạng thái lúc trả về. Điều này không nói frame đã được vẽ hoặc thông báo đã được AT phát. Vì dispatch đồng bộ và commit/render nằm giữa hai lệnh phát, không cần requestAnimationFrame để đối chiếu thứ tự JavaScript này. Nếu listener commit tiếp tục nạp value khác, payload cũ vẫn mô tả commit cũ còn state/kết quả method có thể khác.

### Đáp án bài 5

Thêm dữ liệu có thể tương thích với nhiều listener nhưng vẫn cần kiểm tra schema chính xác; đổi kiểu field hiện có phá hợp đồng number. Bên tính tổng, bên ghi lịch sử, wrapper framework và bên đối chiếu schema đều cần được xem xét. Không gộp hai thay đổi thành một lời hứa “chỉ thêm tính năng”.

- **reason:** chỉ chấp thuận sau khi định nghĩa tập giá trị, thời điểm có mặt và chính sách field lạ. Có thể thêm trong phiên bản payload cho phép field mở rộng, nhưng bộ kiểm tra schema nghiêm ngặt phải được cập nhật và chạy hồi quy trước khi phát hành.
- **detail.value thành string:** không đổi âm thầm trong cùng hợp đồng. Giữ number cho nghiệp vụ; bên cần biểu mẫu chuyển String(detail.value) ở ranh giới của nó. Nếu có lý do đổi thật, cần phiên bản/hợp đồng mới và lộ trình chuyển đổi.

| Ca hồi quy | Dữ kiện đầu vào | Kỳ vọng để phát hiện lỗi |
| --- | --- | --- |
| Bên tính tổng | Commit value = 2 và value = 3 ở hai instance | Tổng số là 5 kiểu number, không phải chuỗi ghép 23 |
| Bên ghi lịch sử | DOM 1 → 2 hợp lệ | Một bản commit có previousValue = 1, value = 2; không ghi đề xuất bị veto như commit |
| Bộ kiểm tra schema | Payload cũ và payload có reason theo chính sách mới | Payload được chấp nhận/từ chối đúng phiên bản; không chỉ kiểm giao diện còn hiển thị |
| Wrapper và echo | Gán value = 2 rồi thực hiện lệnh hợp lệ | Gán trực tiếp không tự phát study-change; callback wrapper chỉ chạy theo commit được hỗ trợ |

Tài liệu thay đổi phải ghi kiểu và chính sách field lạ, không chỉ thêm một ví dụ payload. Các ca là đặc tả cần chạy với các bên dùng thật; bảng không chứng minh tính tương thích của mọi ứng dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai instance có thể cùng hiển thị số 2 mà không nên chia sẻ một object state đang sống?
2. bubbles và composed khác nhau thế nào khi event công khai được phát tại host, nhưng host có thể nằm trong shadow root của component cha?
3. Một listener async trả Promise có làm requestStep chờ quyết định veto không? Phần nào của listener còn kịp hủy?
4. Vì sao busy và revision giải quyết hai rủi ro khác nhau, và một lần đổi rồi khôi phục giá trị có thể vẫn làm đề xuất hết hiệu lực?
5. Sau khi nhận status changed, bên gọi có được khẳng định result.value luôn bằng detail.value của event commit vừa phát không?
6. Nếu listener ném exception thay vì gọi preventDefault, vì sao không nên coi đó là canceled hoặc một rollback hoàn chỉnh?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cùng giá trị không có nghĩa cùng quyền sở hữu hay cùng vòng đời. Mỗi instance phải có trạng thái riêng; snapshot độc lập giúp bên đọc không vô tình sửa mô hình của instance hoặc giữ một “ảnh chụp” tự đổi sau này. Khi có dữ liệu lồng nhau cần hợp đồng sao chép/bảo vệ riêng, không chỉ freeze lớp ngoài.
2. bubbles cho phép truyền lên các tổ tiên ở pha nổi bọt; composed quyết định khả năng vượt ranh giới shadow tương ứng trên đường truyền. Event bắt đầu tại host nên không cần “thoát” root của chính nó; composed vẫn có ý nghĩa khi host nằm trong root của component khác. Phải kiểm tra native propagation ở cấu trúc lồng thực tế, không suy ra từ mock callback.
3. Không. Đoạn đồng bộ trước lần await đầu tiên có thể gọi preventDefault kịp trong lượt dispatch. Một quyết định có sau await không được luồng requestStep chờ và không hoàn tác commit đã xảy ra; nhu cầu xác nhận bất đồng bộ phải có một API khác với quyền sở hữu, hủy và lỗi được quy định rõ.
4. busy chặn một requestStep lồng trong luồng phát event; revision nhận ra setter hoặc vòng đời đã can thiệp dù không gọi lệnh lồng. Ví dụ listener đổi value 1 → 0 → 1 vẫn đã thay revision, nên đề xuất tính từ phiên cũ bị superseded; chỉ so sánh giá trị cuối sẽ bỏ sót việc can thiệp.
5. Không. changed xác nhận đề xuất đã commit, còn result được chụp sau khi listener commit chạy xong. Listener đó có thể nạp một giá trị khác; detail là lịch sử của commit và result là trạng thái mới nhất theo thứ tự mã. Không sửa ý nghĩa payload để làm hai số trông giống nhau.
6. DOM báo lỗi từ listener theo cơ chế của nó; exception không tự đặt cờ hủy của event và không phải giá trị false từ dispatchEvent. API chỉ hỗ trợ veto rõ ràng bằng preventDefault trong điều kiện hợp lệ. Các setter listener đã gọi không được rollback; try/finally của component chỉ dọn cờ bận của chính luồng lệnh.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê chính xác attribute, property, method và event công khai; mã tích hợp không tìm selector nội bộ.
- [ ] Ghi kiểu, miền, giá trị thiếu/sai và chính sách raw/effective cho caption, max, disabled và value.
- [ ] Kiểm chứng setter sai đầu vào không đổi dữ liệu; tách lỗi lập trình khỏi kết quả lệnh không được áp dụng.
- [ ] Kiểm tra value = 0, value = max và hạ max; không để giá trị hiệu lực vượt miền.
- [ ] Chốt chính sách nạp property im lặng; đo số event để phát hiện echo trong wrapper.
- [ ] Đối chiếu state và detail là snapshot primitive độc lập, không xuất bản node hay object nội bộ sống.
- [ ] Thử veto đồng bộ và xác nhận không phát commit của đề xuất bị hủy; không hứa rollback tác dụng phụ listener.
- [ ] Thử requestStep lồng, setter can thiệp và tháo/gắn lại host; kết quả busy/superseded theo hợp đồng.
- [ ] Kiểm tra sự khác biệt giữa payload commit và state mới nhất khi listener sau commit tiếp tục sửa.
- [ ] Chạy riêng native propagation ở host lồng shadow root; không dùng mock làm bằng chứng bubbles/composed thực tế.
- [ ] Đi hết hành trình bàn phím, focus tại biên disabled và vùng status với tổ hợp công nghệ hỗ trợ cần hỗ trợ.
- [ ] Ghi phần đã chạy/chưa chạy, kiểm tra tương thích các bên dùng và dọn listener của từng ca thử độc lập.

## 10. Điểm cần mang theo

Một API công khai đáng tin cậy không được xác định bằng số lượng getter mà bằng việc bên dùng có thể dự đoán hành vi. Viết kiểu dữ liệu, quyền sở hữu, nguyên nhân thay đổi và thời điểm event trước, rồi dùng cùng các quy tắc ấy để kiểm thử.

Trong ví dụ, property dùng cho nạp cấu hình hoặc giá trị; method biểu diễn một đề xuất có kết quả; event đề xuất có quyền veto đồng bộ; event sau commit mô tả một việc đã xảy ra. State có một chủ sở hữu, snapshot không lộ object nội bộ và revision ngăn đề xuất cũ ghi đè cập nhật mới. Cây DOM bên trong có thể thay đổi mà các điểm tích hợp có ngữ nghĩa vẫn được giữ.

## Tài liệu tham khảo

- [WHATWG HTML — Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html): nền tảng định nghĩa phần tử và API do tác giả cung cấp.
- [WHATWG HTML — Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): đối chiếu phạm vi constructor và callback.
- [WHATWG DOM — CustomEvent](https://dom.spec.whatwg.org/#interface-customevent) và [EventTarget](https://dom.spec.whatwg.org/#interface-eventtarget): tra `detail`, các cờ sự kiện và dispatch.
- [MDN — EventTarget.dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): tra tính đồng bộ, giá trị trả về và lưu ý lỗi listener.
- [MDN — Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed): đối chiếu đường truyền sự kiện với shadow tree.
- [ECMAScript — Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze): tra chính xác thao tác đóng băng object.
- [W3C WAI — Grouping Controls](https://www.w3.org/WAI/tutorials/forms/grouping/): tham khảo ngữ cảnh nhãn cho nhóm điều khiển HTML.
