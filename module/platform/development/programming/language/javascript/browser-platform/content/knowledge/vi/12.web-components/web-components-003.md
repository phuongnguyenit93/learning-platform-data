# Quy tắc constructor và thời điểm nâng cấp phần tử

> **Trọng tâm bài học:** Tách rõ lúc một node tồn tại, lúc tên được đăng ký, lúc instance được nâng cấp và lúc cấu hình ứng dụng đã sẵn sàng. **Nguyên tắc cốt lõi:** constructor chỉ dựng nền móng ổn định; cấu hình, kết nối và hoàn tất tác vụ phải có hợp đồng riêng, không đoán từ một cờ ready.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết constructor gọn, hợp lệ cho một autonomous custom element.
- Phân biệt một node chưa được nâng cấp với một instance đã chạy constructor.
- Dự đoán các nhánh tạo trước hoặc sau `customElements.define()`.
- Dùng `whenDefined()` và `upgrade()` cho đúng loại chờ đợi.
- Giữ được cấu hình property mà mã bên ngoài gán trước khi định nghĩa xuất hiện.
- Thiết kế khởi tạo một lần mà không làm hỏng việc tháo rồi gắn lại phần tử.

## 1. Bối cảnh và phạm vi

Một thẻ có tên hợp lệ như `<upgrade-timing-card>` có thể đã nằm trong DOM trước khi JavaScript đăng ký lớp của nó. Vì vậy, khi viết Web Components, câu hỏi không chỉ là “constructor chạy lúc nào?” mà còn là “phần tử đã có gì, thuộc về ai và tác vụ nào đã được phép bắt đầu?”.

Bài học này thuộc phần Web Components của JavaScript Browser Platform. Ta dùng một phòng thí nghiệm ngoại tuyến để tách thời điểm tạo node, đăng ký định nghĩa, nâng cấp và kết nối vào tài liệu. Không có Fetch, máy chủ, thư viện hay dữ liệu thật; mục tiêu là hiểu vòng đời trước khi ghép component vào ứng dụng lớn hơn.

Bạn cần biết lớp kế thừa, getter/setter, property riêng của object, thuộc tính HTML, DOM và Promise. Bài chỉ dùng registry mặc định `window.customElements`, trong cùng một tài liệu, với lớp kế thừa `HTMLElement`. Không suy rộng ví dụ sang scoped registry, customized built-in element, iframe khác realm hay cơ chế hydrate của framework.

## 2. Bốn mốc không được gộp làm một

Hãy đặt tên riêng cho các mốc trong ứng dụng:

| Mốc | Câu hỏi cần trả lời | Điều chưa được hứa |
| --- | --- | --- |
| Node tồn tại | Đã lấy được tham chiếu từ DOM hoặc `createElement` chưa? | Chưa chắc có API của lớp component |
| Tên đã được định nghĩa | Registry đã có lớp tương ứng chưa? | Không có nghĩa mọi cây rời đều đã nâng cấp |
| Instance đã được nâng cấp | Node đó đã đi qua quá trình xây dựng của lớp chưa? | Chưa chắc đang nối với tài liệu |
| Tác vụ ứng dụng sẵn sàng | Dữ liệu, trình bày và tài nguyên riêng đã sẵn sàng theo hợp đồng chưa? | Không được suy ra chỉ từ tên đã đăng ký |

Nâng cấp không phải “xóa thẻ cũ rồi tạo thẻ mới”. Tham chiếu mà trang giữ tới node ban đầu vẫn là điểm kết nối với component. Các property riêng gán quá sớm cũng không tự biến thành lời gọi setter mới. Chính chi tiết thứ hai sẽ xuất hiện trong lab.

Một cách đọc nhật ký tốt là viết câu đầy đủ: “registry có định nghĩa, nhưng thẻ rời vẫn chưa đi qua constructor” hoặc “constructor đã chạy, nhưng chính sách tiếp nhận property của lab chưa chạy vì thẻ chưa được kết nối”. Cách diễn đạt này tốt hơn một cờ chung tên `ready`.

Xem mô tả API tại [MDN: upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade).


### Sơ đồ chọn đúng mốc cần chờ

Sơ đồ là mô hình quyết định cho registry mặc định và các node chưa nâng cấp của lab, không phải một cam kết thứ tự callback toàn cục.

```mermaid
flowchart TD
  A["Node đã tồn tại trong cùng tài liệu"] --> B{"Registry đã có định nghĩa?"}
  B -->|"Chưa"| C["Giữ node và cấu hình chờ; chờ đăng ký"]
  C --> D{"Khi define, node đang kết nối?"}
  D -->|"Có"| E["Thử nâng cấp theo đường vừa chọn"]
  D -->|"Không"| F["Chọn upgrade rõ ràng hoặc kết nối sau"]
  B -->|"Có, node còn chưa nâng cấp"| F
  F --> E
  E --> G["Constructor dựng state và shadow riêng"]
  G --> H["Tiếp nhận attribute quan sát đã có"]
  H --> I{"Node đã kết nối?"}
  I -->|"Chưa"| J["Instance có nền móng, chưa chạy chính sách kết nối"]
  I -->|"Rồi"| K["Tiếp nhận property chờ một lần theo hợp đồng lab"]
  J -->|"Caller kết nối sau"| K
  K --> L["Kiểm tra đầu ra và điều kiện sẵn sàng của ứng dụng"]
  M["createElement sau khi define"] --> G
```

Với instance đã nâng cấp thành công, không chạy lại nhánh constructor để đặt lại state. Nếu cần thao tác reset hoặc chuẩn bị cây rời, đó là API của ứng dụng, không phải một lần đăng ký lại.

## 3. Constructor: tạo nền móng, không đoán hoàn cảnh

### 3.1. Hợp đồng tối thiểu

Theo yêu cầu dành cho tác giả custom element, constructor bắt đầu bằng `super()` không đối số. Không đọc thuộc tính hoặc con của host để quyết định khởi tạo; không thêm thuộc tính hoặc con vào host; không dùng `document.write()`/`document.open()` hoặc trả về object khác. State mặc định, listener và shadow root là các công việc thích hợp. [WHATWG: yêu cầu constructor](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance).

Trong bài, **host** là thẻ `<upgrade-timing-card>`; các node bên trong shadow root do nó tạo không phải light-DOM children của host. Ví dụ nền móng sau chỉ dựng state và vùng hiển thị riêng:

```js
class LessonShell extends HTMLElement {
  constructor() {
    super();
    this._connectionCount = 0;

    const root = this.attachShadow({ mode: "open" });
    this._message = this.ownerDocument.createElement("p");
    this._message.textContent = "Chưa nhận cấu hình.";
    root.append(this._message);
  }

  connectedCallback() {
    this._connectionCount += 1;
    this._message.textContent =
      "Số lượt kết nối: " + this._connectionCount;
  }
}

customElements.define("lesson-shell-for-timing", LessonShell);
```

Đoạn này dùng một tên riêng. Chạy lại lệnh đăng ký cùng tên trong cùng trang sẽ không phải thao tác “reset”; hãy tải lại trang thử nghiệm hoặc dùng một tài liệu mới.

### 3.2. Vì sao có lúc đọc attribute trong constructor “vẫn đúng”?

Khi nâng cấp một node có sẵn từ HTML, bạn có thể quan sát thấy thuộc tính và con đã tồn tại. Nhưng `document.createElement("ten-the")` sau khi định nghĩa lại có đường xây dựng khác: mã gọi còn chưa có cơ hội gán cấu hình sau lệnh tạo.

Một lớp chỉ chạy được vì dựa vào dữ kiện sẵn có của nhánh nâng cấp là lớp có hợp đồng phụ thuộc cách tạo. Ta tránh sự phụ thuộc đó thay vì thử đoán “lần này có phải upgrade không”.

| Việc muốn làm | Cách tổ chức trong bài |
| --- | --- |
| Tạo state nội bộ | Constructor |
| Dựng shadow root và node riêng | Constructor |
| Nhận thay đổi thuộc tính quan sát | `attributeChangedCallback` |
| Tiếp nhận cấu hình property trước định nghĩa | Chính sách một lần ở lượt kết nối đầu |
| Đồng bộ phần hiển thị hiện tại | Hàm `_render()` dùng node riêng đã dựng |
| Tác vụ phụ thuộc việc đang kết nối | Callback kết nối, có kiểm tra tình trạng hiện tại |
| Thao tác do người dùng chọn | Handler của nút bên ngoài |

Đây là thiết kế của lab, không phải danh sách bắt buộc cho mọi component. Chẳng hạn một thư viện có thể tiếp nhận property sớm hơn, nhưng phải bảo đảm setter tương ứng không vi phạm quy tắc constructor và không dùng state chưa khởi tạo.

### 3.3. Constructor không phải hàm tải dữ liệu bất đồng bộ

Không biến constructor thành hợp đồng “đợi tải xong dữ liệu”. Với một thẻ tra cứu thật, hãy chia thành:

1. Nền móng đồng bộ đủ để instance tồn tại.
2. API cấu hình rõ ràng.
3. Tác vụ tải có trạng thái bắt đầu, thành công, lỗi và hủy riêng.
4. Tín hiệu hoàn tất của **chính tác vụ đó**, không mượn `whenDefined()`.

Lab không cần bước tải nên tránh được cả việc kết quả cũ quay về sau khi component đã bị tháo. Khi mở rộng về sau, token phiên hoặc cơ chế hủy thuộc về tác vụ, không thuộc về registry.

## 4. Ba đường tạo cần dự đoán được

### 4.1. Có node đang kết nối trước khi define

Tài liệu đã chứa thẻ, sau đó mã mới gọi `define`. Với nhánh thành công, lab quan sát constructor, các callback cho thuộc tính được theo dõi và callback kết nối của node sẵn có.

### 4.2. Có node rời trước khi define

Một node đã được tạo nhưng chỉ nằm trong biến hoặc cây chưa nối với tài liệu không được coi như mọi node đang hiện diện trong trang. Sau khi đăng ký, có thể chủ động gọi `customElements.upgrade(node)` trước lúc gắn cây.

`upgrade(root)` làm việc với root và cây con phù hợp, có tính cả shadow tree; nó không tự gắn root vào tài liệu và không trả về Promise chờ dữ liệu. Khi chưa có định nghĩa thích hợp, gọi nó không thay cho việc đăng ký. [MDN: upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade).

### 4.3. Tạo node sau khi define

Khi gọi `document.createElement` với tên đã đăng ký trong bối cảnh lab, constructor chạy ở đường tạo phần tử. Những lệnh `setAttribute`, gán property và `append` phía sau vẫn là những bước phía sau. Đừng thiết kế constructor cần dữ liệu mà người gọi chưa kịp đưa vào.

Bảng sau là kế hoạch đối chiếu, không phải biên bản đã chạy trên trình duyệt:

| Tình huống | Trước thao tác | Dự kiến trong lab |
| --- | --- | --- |
| Đăng ký khi thẻ HTML đã kết nối | Node có attribute và nội dung fallback | Nâng cấp node tại chỗ; nhận cấu hình; có callback kết nối |
| Đăng ký khi thẻ rời đã tồn tại | Node rời có property riêng | Tên được đăng ký nhưng node rời chưa tự đổi thành instance trong nhánh này |
| Nâng cấp rõ ràng thẻ rời | Đã có định nghĩa | Constructor và callback thuộc tính; chưa có lượt kết nối |
| Gắn thẻ rời chưa nâng cấp | Đã có định nghĩa | Có thể tự nâng cấp khi được kết nối |
| Tạo thẻ mới sau đăng ký | Chưa có node | Constructor trước các lệnh cấu hình tiếp theo |
| Tháo/gắn lại instance thành công | Cùng object | Callback kết nối lại; không xây shadow root lần hai |

Chi tiết thứ tự và phản ứng nằm tại [WHATWG: custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions). Không dùng bảng này để suy ra thứ tự toàn cục của một ứng dụng có nhiều cây, parser đang chạy và các component lồng nhau.

Trong lần nâng cấp thành công của lab, attribute đã có và nằm trong `observedAttributes` được thông báo với giá trị cũ `null`; đừng bỏ callback đầu đó chỉ vì người dùng chưa sửa attribute sau đăng ký.

## 5. Ví dụ hoàn chỉnh: phòng thí nghiệm thời điểm nâng cấp

### 5.1. Đầu vào, đầu ra và giới hạn

Bạn có một thẻ kế hoạch học:

- `topic` là thuộc tính chuỗi quan sát được.
- `caption` là property chuỗi, không phản chiếu trở lại attribute.
- Nội dung con sẵn có là fallback, được giữ qua `slot`.
- Property `caption` gán trước định nghĩa phải được tiếp nhận ở lượt kết nối đầu.
- Chỉ các phép gán chuỗi bình thường được hỗ trợ cho property chờ; không hỗ trợ accessor riêng hoặc property không configurable.

Trang có hai node ban đầu: một thẻ trong HTML đã kết nối và một thẻ rời được tạo bằng DOM API. Người học chọn lúc đăng ký, nâng cấp, kết nối và tạo mới. Nhật ký không tự đọc liên tục bằng live region; thông báo trạng thái riêng chỉ tóm tắt thao tác. Không tự chuyển focus.

Lưu **toàn bộ** khối sau thành một tệp HTML rồi mở bằng trình duyệt hỗ trợ Custom Elements và Shadow DOM. Mỗi lần muốn làm lại từ đầu, tải lại tài liệu. Không cần chạy máy chủ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử thời điểm nâng cấp</title>
  <style>
    body {
      max-width: 62rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #172033;
      background: #fff;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    button {
      margin: .25rem;
      padding: .6rem .9rem;
      font: inherit;
    }
    :focus-visible { outline: 3px solid #1356c4; outline-offset: 3px; }
    upgrade-timing-card { display: block; margin-block: .75rem; }
    pre, #events {
      overflow-wrap: anywhere;
      white-space: pre-wrap;
      background: #f2f5f9;
      padding: 1rem;
    }
    #events { max-height: 24rem; overflow: auto; }
    fieldset { margin-block: 1rem; }
  </style>
</head>
<body>
  <h1>Quan sát constructor và upgrade</h1>
  <p>
    Làm theo thứ tự 1, 2, 3, 4; sau đó thử tháo/gắn.
    Tải lại trang để bắt đầu một registry mới.
  </p>

  <fieldset id="controls">
    <legend>Thao tác của phòng thử</legend>
    <button type="button" id="define">1. Đăng ký định nghĩa</button>
    <button type="button" id="upgrade" disabled>2. Nâng cấp thẻ rời</button>
    <button type="button" id="connect" disabled>3. Gắn thẻ rời vào trang</button>
    <button type="button" id="create" disabled>4. Tạo thẻ mới sau đăng ký</button>
    <button type="button" id="reconnect" disabled>Tháo/gắn lại thẻ HTML</button>
    <button type="button" id="inspect">Chụp trạng thái</button>
  </fieldset>

  <p id="summary" role="status">Chưa đăng ký định nghĩa.</p>

  <h2>Các thẻ trong tài liệu</h2>
  <section id="cards" aria-label="Thẻ kế hoạch học">
    <upgrade-timing-card id="html-card" topic="DOM cơ bản">
      <span>Nội dung fallback đã có trong HTML.</span>
    </upgrade-timing-card>
  </section>

  <h2>Ảnh chụp trạng thái</h2>
  <pre id="snapshot"></pre>

  <h2>Nhật ký chẩn đoán</h2>
  <p>Nhật ký chỉ ghi tối đa 120 dòng gần nhất, không phải thông báo live.</p>
  <ol id="events"></ol>

  <noscript>Phòng thử cần JavaScript; nội dung fallback vẫn ở trong HTML.</noscript>

  <script>
    (() => {
      "use strict";

      const TAG = "upgrade-timing-card";
      const byId = id => document.getElementById(id);
      const cards = byId("cards");
      const summary = byId("summary");
      const events = byId("events");
      const snapshotBox = byId("snapshot");
      const defineButton = byId("define");
      const upgradeButton = byId("upgrade");
      const connectButton = byId("connect");
      const createButton = byId("create");
      const reconnectButton = byId("reconnect");
      const inspectButton = byId("inspect");
      let line = 0;
      let serial = 0;
      let created = 0;

      function record(message) {
        const item = document.createElement("li");
        item.textContent = String(++line) + ". " + message;
        events.append(item);
        if (events.children.length > 120) events.firstElementChild.remove();
      }

      if (!("customElements" in window) ||
          !("attachShadow" in HTMLElement.prototype)) {
        summary.textContent = "Môi trường này thiếu API cần cho phòng thử.";
        for (const button of byId("controls").querySelectorAll("button")) {
          button.disabled = true;
        }
        return;
      }

      const htmlCard = byId("html-card");
      const originalReference = htmlCard;
      const detachedCard = document.createElement(TAG);
      detachedCard.setAttribute("topic", "Sự kiện DOM");
      detachedCard.caption = "Nhãn gán khi thẻ còn rời và chưa định nghĩa";
      htmlCard.caption = "Nhãn gán trước define cho thẻ HTML";

      function normalizeText(value, fallback) {
        return typeof value === "string" && value.trim() !== ""
          ? value.trim().slice(0, 120)
          : fallback;
      }

      class UpgradeTimingCard extends HTMLElement {
        static get observedAttributes() { return ["topic"]; }

        constructor() {
          super();
          this._serial = ++serial;
          this._connections = 0;
          this._replayed = false;
          this._topic = "Chưa có chủ đề";
          this._caption = "Chưa có nhãn lập trình";

          const doc = this.ownerDocument;
          const root = this.attachShadow({ mode: "open" });
          const style = doc.createElement("style");
          style.textContent =
            ":host{display:block;border:1px solid #68788f;" +
            "padding:1rem;border-radius:.5rem}" +
            "p{margin:.3rem 0}";
          this._topicNode = doc.createElement("p");
          this._captionNode = doc.createElement("p");
          const slot = doc.createElement("slot");
          root.append(style, this._topicNode, this._captionNode, slot);
          this._render();

          // Chẩn đoán lab: không đọc id, attribute hoặc children của host.
          record("constructor #" + this._serial + ": dựng state và shadow.");
        }

        get caption() { return this._caption; }

        set caption(value) {
          this._caption = normalizeText(value, "Chưa có nhãn lập trình");
          this._render();
        }

        attributeChangedCallback(name, oldValue, newValue) {
          if (oldValue === newValue) return;
          this._topic = normalizeText(newValue, "Chưa có chủ đề");
          this._render();
          record("attribute #" + this._serial + ": " +
            name + " " + JSON.stringify(oldValue) +
            " → " + JSON.stringify(newValue));
        }

        connectedCallback() {
          if (!this.isConnected) return;
          this._connections += 1;
          if (!this._replayed) {
            this._replayed = true;
            const accepted = this._replayOwnProperty("caption");
            if (!accepted) {
              record("Property caption #" + this._serial +
                " ngoài hợp đồng; không tự xóa hoặc ghi đè.");
            }
          }
          this._render();
          record("connected #" + this._serial +
            ": lượt " + this._connections);
        }

        disconnectedCallback() {
          record("disconnected #" + this._serial);
        }

        _replayOwnProperty(name) {
          const descriptor = Object.getOwnPropertyDescriptor(this, name);
          if (!descriptor) return true;
          if (!descriptor.configurable || !("value" in descriptor)) {
            return false;
          }
          const value = descriptor.value;
          delete this[name];
          this[name] = value;
          return true;
        }

        _render() {
          this._topicNode.textContent = "Chủ đề: " + this._topic;
          this._captionNode.textContent = "Nhãn: " + this._caption;
        }

        inspectState() {
          return {
            serial: this._serial,
            connections: this._connections,
            replayAttempted: this._replayed,
            internalTopic: this._topic,
            internalCaption: this._caption
          };
        }
      }

      function describe(card) {
        const C = customElements.get(TAG);
        const upgraded = Boolean(C && card instanceof C);
        return {
          connected: card.isConnected,
          nameDefined: Boolean(C),
          matchesDefined: card.matches(":defined"),
          instanceOfRegisteredClass: upgraded,
          hasOwnCaption: Object.prototype.hasOwnProperty.call(card, "caption"),
          state: upgraded && typeof card.inspectState === "function"
            ? card.inspectState()
            : null
        };
      }

      function inspect(label) {
        snapshotBox.textContent = JSON.stringify({
          htmlReferenceUnchanged: originalReference === byId("html-card"),
          htmlCard: describe(htmlCard),
          detachedCard: describe(detachedCard)
        }, null, 2);
        if (label) record(label);
      }

      customElements.whenDefined(TAG).then(C => {
        record("whenDefined.then: registry đã có " + C.name +
          "; không phải tín hiệu mọi tác vụ ứng dụng đã xong.");
        inspect();
      });

      defineButton.addEventListener("click", () => {
        if (customElements.get(TAG)) {
          summary.textContent = "Tên đã có định nghĩa; hãy tải lại để làm lại.";
          return;
        }
        try {
          record("Trước define.");
          customElements.define(TAG, UpgradeTimingCard);
          record("Sau define trả về.");
          defineButton.disabled = true;
          upgradeButton.disabled = false;
          connectButton.disabled = false;
          createButton.disabled = false;
          reconnectButton.disabled = false;
          summary.textContent = "Đã đăng ký. Xem hai thẻ rồi thử nâng cấp thẻ rời.";
          inspect();
        } catch (error) {
          summary.textContent = "Không đăng ký được. Xem Console và tải lại lab.";
          record("Lỗi define: " + error.name);
        }
      });

      upgradeButton.addEventListener("click", () => {
        customElements.upgrade(detachedCard);
        summary.textContent =
          "Đã yêu cầu nâng cấp thẻ rời, chưa tự gắn nó vào trang.";
        inspect("Sau upgrade(thẻ rời).");
      });

      connectButton.addEventListener("click", () => {
        if (!detachedCard.isConnected) cards.append(detachedCard);
        summary.textContent = "Thẻ rời hiện đã được gắn vào trang.";
        connectButton.disabled = true;
        inspect("Sau khi gắn thẻ rời.");
      });

      createButton.addEventListener("click", () => {
        if (created >= 3) return;
        const fresh = document.createElement(TAG);
        fresh.setAttribute("topic", "Thẻ tạo sau define");
        fresh.caption = "Cấu hình sau createElement, trước append";
        cards.append(fresh);
        created += 1;
        if (created === 3) createButton.disabled = true;
        summary.textContent = "Đã tạo thêm một thẻ mới; tối đa ba thẻ trong lab.";
        inspect("Đã cấu hình và gắn thẻ mới thứ " + created + ".");
      });

      reconnectButton.addEventListener("click", () => {
        htmlCard.remove();
        cards.prepend(htmlCard);
        summary.textContent = "Đã tháo và gắn lại cùng thẻ HTML.";
        inspect("Sau remove rồi prepend cùng object.");
      });

      inspectButton.addEventListener("click", () => {
        inspect("Chụp trạng thái theo yêu cầu.");
        summary.textContent = "Đã chụp trạng thái hiện tại.";
      });

      inspect("Ban đầu: hai node đã tồn tại, chưa đăng ký.");
    })();
  </script>
</body>
</html>
```

### 5.2. Đọc lần chạy cơ bản

Thực hiện theo các nút đánh số, không đổi mã:

1. **Trước đăng ký:** cả hai thẻ chưa có lớp đăng ký; chỉ thẻ HTML đang kết nối. `hasOwnCaption` là `true` cho cả hai.
2. **Sau đăng ký:** thẻ HTML giữ nguyên tham chiếu và đã qua phần khởi tạo của lớp. Cấu hình `topic` được tiếp nhận; property `caption` được phát lại qua setter ở lượt kết nối đầu. Thẻ rời vẫn tách biệt.
3. **Sau nâng cấp rõ ràng:** thẻ rời có shadow root/state nhưng `connections` vẫn bằng 0. Theo chính sách lab, `caption` riêng chưa được phát lại; `internalCaption` vẫn là mặc định. Đây không phải mất dữ liệu.
4. **Sau gắn vào trang:** thẻ rời có lượt kết nối đầu; property chờ được tiếp nhận và không còn che setter.
5. **Sau tạo thẻ mới:** nhật ký constructor của instance mới xuất hiện trước callback do lệnh `setAttribute` tiếp theo và trước callback kết nối.
6. **Sau tháo/gắn:** thẻ HTML vẫn có cùng số serial; số lượt kết nối tăng, không có constructor mới cho object đó.

Không so sánh số serial với một hằng số khi bạn đã đổi thứ tự thao tác. Hãy kiểm tra quan hệ trước/sau và việc một object có bị xây lại hay không.

### 5.3. Một nhánh đối chiếu quan trọng

Tải lại trang, bấm **Đăng ký**, rồi bấm thẳng **Gắn thẻ rời** mà bỏ qua **Nâng cấp thẻ rời**.

Nhánh này giúp phân biệt “không được nâng cấp chỉ vì định nghĩa vừa xuất hiện trong lúc nó đang rời” với “không bao giờ có thể tự nâng cấp”. Khi kết nối vào tài liệu có định nghĩa phù hợp, node có thể đi qua đường nâng cấp tự động. Không cần một vòng gọi `upgrade()` thủ công cho mọi lần `append`.

Tiếp theo, thử bấm **Nâng cấp thẻ rời** nhiều lần sau khi nó đã thành công. Không dùng thao tác này như nút chạy lại constructor. Muốn reset **dữ liệu ứng dụng**, hãy thiết kế một API reset; muốn làm lại thí nghiệm **đăng ký**, tải lại tài liệu.

### 5.4. Những quyết định thiết kế có chủ đích

**State và cấu hình là hai lớp khác nhau.** Constructor dựng tất cả node mà setter và callback cần trước. Vì vậy những callback tiếp theo không phải đoán xem `_topicNode` đã có hay chưa.

**Không phản chiếu property caption thành attribute.** Bài cần một hợp đồng property độc lập để quan sát vấn đề bị che setter mà không thêm vòng phản chiếu thuộc tính. Component khác có thể chọn hợp đồng phản chiếu, nhưng khi đó phải định nghĩa chuyển kiểu, tránh vòng lặp và chọn thời điểm gọi phù hợp.

**Nhận property chờ ở lượt kết nối đầu.** Chính sách này dễ quan sát: sau `upgrade` nhưng trước `append`, instance đã tồn tại mà phần tiếp nhận của ứng dụng chưa chạy. Nếu consumer cần gọi API trên cây rời với cấu hình hoàn chỉnh, hãy đổi hợp đồng rõ ràng thay vì giả vờ lượt kết nối đã xảy ra.

**Giữ light DOM.** Slot trình bày nội dung fallback mà không xóa con của người dùng. Dữ liệu chuỗi được đưa vào `textContent`; không dùng nội dung do người gọi đưa vào như mã HTML.

**Giới hạn quy mô nhật ký.** Log có ích để học, nhưng constructor production không nên phụ thuộc một vùng log toàn cục. Lab chỉ ghi các mốc ngắn; nó không dùng log làm nguồn state và không cho log điều khiển vòng đời.

## 6. Property gán trước define: giữ dữ liệu chưa đủ

### 6.1. Vấn đề che setter

Trước đăng ký, một phép gán bình thường như:

```js
const card = document.createElement("upgrade-timing-card");
card.caption = "Ôn tập DOM";
```

có thể tạo data property riêng trên object. Sau nâng cấp, getter/setter trên prototype của lớp không tự nhận lại giá trị đó. Đọc `card.caption` có thể vẫn trả về chuỗi đã gán, trong khi state nội bộ và giao diện vẫn giữ mặc định.

Đừng kết luận “property hoạt động” chỉ vì `console.log(card.caption)` in đúng chuỗi. Kiểm tra cả descriptor và tác dụng theo hợp đồng. [MDN: Object.getOwnPropertyDescriptor()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/getOwnPropertyDescriptor).

### 6.2. Phát lại có giới hạn, không xóa property tùy tiện

Helper trong lab:

1. Chỉ xem descriptor riêng của tên được API công bố.
2. Không có property riêng thì không làm gì.
3. Chỉ nhận data property configurable.
4. Lưu giá trị, xóa property riêng, gán lại để đi qua setter.
5. Báo trường hợp ngoài hợp đồng thay vì cố xóa accessor hay property bị khóa.

Đây không phải công cụ di chuyển mọi property của một object. Không duyệt toàn bộ `Object.keys(this)` rồi xóa/gán lại; trong đó có thể có state nội bộ hoặc dữ kiện thuộc quyền của bên khác.

Cờ `_replayed` của bài có nghĩa **đã thử tiếp nhận một lần**, không phải mọi input đều được chấp nhận. Vì vậy state chụp dùng tên `replayAttempted`. Một thiết kế production có thể trả diagnostic riêng, từ chối rõ ràng hoặc cung cấp API cấu hình tường minh. Đừng để tên cờ nói mạnh hơn điều code đã kiểm tra.

### 6.3. Tránh class field trùng tên API

Nếu API có setter `caption`, không thêm public class field `caption = "..."` chỉ để có mặc định. Field riêng đó có thể che accessor mà bạn định dùng. Lab giữ mặc định trong `_caption`, còn tên `caption` là giao diện public. Xem cơ chế tạo field riêng tại [MDN: Public class fields](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/Public_class_fields).

Các nhãn có dấu gạch dưới chỉ là quy ước của bài, không phải cơ chế bảo mật. Tương tự, shadow root không thay thế việc kiểm tra quyền hay xác thực ở nơi có dữ liệu thật.

## 7. whenDefined không phải “component hoàn tất”

`customElements.whenDefined(name)` trả Promise hoàn tất với constructor khi tên có định nghĩa; nếu tên đã được đăng ký, Promise đã ở trạng thái fulfilled, nhưng callback `.then` vẫn theo cơ chế Promise. API này không định nghĩa một điều kiện “đã vẽ xong, tải xong và mọi instance rời đã sẵn sàng”. [MDN: whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined).

Trong lab, `.then` chỉ ghi **registry đã có lớp**. Nó không tự gắn `detachedCard` và không giả lập một lần kết nối.

Hãy đặt tên tín hiệu theo điều bạn thật sự chờ:

| Nhu cầu | Công cụ hoặc hợp đồng cần xem |
| --- | --- |
| Chờ tên được định nghĩa trong registry đang dùng | `whenDefined(name)` |
| Chuẩn bị cây chưa kết nối với định nghĩa đã có | `upgrade(root)`, rồi kiểm tra hợp đồng instance |
| Chờ mã gọi đã gắn node | Quyền điều phối DOM của mã tích hợp |
| Chờ tài nguyên riêng của một lượt tải | Promise/event riêng của lượt tải, có lỗi và hủy |
| Chờ nội dung con từ bên ngoài thay đổi | Hợp đồng nhận nội dung, chẳng hạn slot/event hoặc quan sát phù hợp |
| Chờ tài liệu HTML ban đầu parse xong | `DOMContentLoaded` hoặc tổ chức script phù hợp |

Tên hợp lệ chưa được đăng ký không làm `whenDefined` tự tạo component hay tự hết thời gian chờ. Nếu mã tích hợp chờ một tên không bao giờ được đăng ký, thiết kế giao diện phải có đường thông báo/tiếp tục riêng. Tên không hợp lệ làm Promise bị reject; đừng bỏ qua nhánh lỗi khi tên đến từ cấu hình.

## 8. Parser, kết nối lại và thất bại

### 8.1. Connected không phải “mọi light-DOM child đã sẵn sàng”

Khi định nghĩa đã có và parser đang đọc HTML, callback kết nối có thể xảy ra trước khi parser đi qua toàn bộ nội dung con của thẻ. Trong lab, script đặt sau markup và thao tác đăng ký do người dùng kích hoạt sau đó, nên bài không cần giải bài toán stream nội dung.

Trong ứng dụng thật, hãy nói rõ ai sở hữu nội dung:

- Với markup tĩnh, đặt mã tích hợp ở thời điểm parse thích hợp.
- Với nội dung do caller thêm muộn, cho caller gọi API hoàn tất cấu hình hoặc dùng tín hiệu thay đổi tương ứng.
- Với slot, cân nhắc `slotchange` theo loại thay đổi cần quan sát; nó không phải tín hiệu cho mọi biến đổi sâu trong cây.
- Không thêm một `setTimeout(..., 0)` rồi coi đó là chứng minh “mọi con đã đủ”.

`DOMContentLoaded` mô tả mốc parse và script của tài liệu ban đầu, không phải mốc kết thúc mọi thay đổi DOM trong tương lai. [MDN: DOMContentLoaded](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event).

### 8.2. Kết nối lại không đồng nghĩa xây lại instance

Lab gọi rõ `remove()` rồi `prepend()` với cùng object. Một lần dựng shadow root đi cùng nhiều lượt kết nối; cờ tiếp nhận property giữ nguyên.

Nếu sau này component đăng ký listener trên `window`, timer hoặc subscription bên ngoài, hãy thiết kế cặp bắt đầu/dọn dẹp theo lượt kết nối. Không lấy cờ “khởi tạo một lần” để bỏ qua mọi việc cần làm khi kết nối lại. Đồng thời không gắn listener mới mỗi lượt mà quên dọn cũ.

MDN mô tả các callback và trường hợp di chuyển giữ trạng thái ở [Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements). Bài không dùng API di chuyển giữ trạng thái; không suy ra mọi kiểu di chuyển DOM có cùng chuỗi callback với `remove` rồi `prepend`.

### 8.3. Constructor ném lỗi không phải một lần tải lại bình thường

Lỗi xây dựng/nâng cấp không phải lỗi dữ liệu có thể sửa bằng cách gọi `upgrade` lặp vô hạn. Theo thuật toán nâng cấp, một lần thất bại có trạng thái thất bại; đừng coi object là sẵn sàng chỉ vì kiểm tra prototype cho ra một kết quả mong muốn.

Khi chẩn đoán, xem Console, `:defined`, trạng thái mà instance công bố và đường tạo thực tế. `try/catch` quanh `define` trong lab chủ yếu xử lý lỗi lời gọi đăng ký; không hứa bắt mọi ngoại lệ được báo qua các reaction của từng instance. [WHATWG: upgrades](https://html.spec.whatwg.org/multipage/custom-elements.html#upgrades).

Lab không cố ý tạo phần tử lỗi. Nếu bạn sửa mã để tự thử, hãy làm trong một bản sao ngoại tuyến và tải lại trang sau khi sửa định nghĩa. Không dùng thử nghiệm lỗi như lý do đăng ký trùng tên hoặc ghi đè định nghĩa của trang khác.

## 9. Kiểm thử bằng đúng loại bằng chứng

Một file parse được không chứng minh callback chạy đúng. Một mock gọi `connectedCallback` bằng tay cũng không chứng minh parser hoặc registry thật đã xếp phản ứng đúng.

Bảng này là kế hoạch để người học tự chạy. Bài không công bố kết quả thử browser, bàn phím hoặc công nghệ hỗ trợ thực tế.

| Ca | Thao tác | Quan sát cần ghi |
| --- | --- | --- |
| A | Mở tài liệu, chưa đăng ký | Hai node tồn tại; chỉ một node kết nối; property riêng còn nguyên |
| B | Bấm Đăng ký | Tham chiếu thẻ HTML không đổi; thẻ rời chưa tự trở thành instance |
| C | Bấm Nâng cấp | State của thẻ rời có serial; connections bằng 0 |
| D | Bấm Gắn thẻ rời | Property chờ được tiếp nhận; shadow hiển thị nhãn tương ứng |
| E | Tải lại, đăng ký rồi gắn thẳng | Quan sát đường nâng cấp khi kết nối, không đòi bước upgrade riêng |
| F | Tạo mới sau đăng ký | Constructor trước bước cấu hình ngoài; nhãn sau cấu hình đúng |
| G | Tháo/gắn cùng thẻ | Serial không đổi; connections tăng; nhãn không bị reset |
| H | Chụp nhiều lần | Chỉ đọc trạng thái; không tạo thêm instance hay thay cấu hình |
| I | Dùng Tab, Shift+Tab, Enter/Space ở nút | Điều khiển gốc hoạt động; focus không tự nhảy sang log |
| J | Kiểm tra với trình đọc màn hình phù hợp | Có tên nút, trạng thái tóm tắt và thứ tự đọc hợp lý; ghi môi trường thật |

Tách báo cáo thành ba lớp:

- **Tĩnh/cú pháp:** fence, HTML, tên thuộc tính, JS có parse được.
- **Logic điều khiển trong mock:** helper tiếp nhận property hoặc chuẩn hóa input cho kết quả mong đợi.
- **Nền tảng thật:** constructor/reaction, DOM, shadow tree, bàn phím và công nghệ hỗ trợ trong trình duyệt cụ thể.

Chỉ lớp cuối cùng mới trả lời được câu hỏi hành vi nền tảng đã quan sát ra sao. Kể cả lớp đó cũng không tự biến một lab thành chứng nhận toàn bộ ứng dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Hướng sửa |
| --- | --- | --- |
| Chạy được từ HTML nhưng hỏng khi createElement | Constructor cần cấu hình có sẵn | Dựng nền móng độc lập; tiếp nhận input qua API/callback |
| createElement báo lỗi sau khi “thêm chút style” | Constructor sửa thuộc tính style của host hoặc thêm light child | Dùng CSS/shadow phù hợp; chuyển thao tác theo hợp đồng |
| caption đọc đúng nhưng giao diện mặc định | Property riêng che setter | Kiểm tra descriptor, tiếp nhận property chờ có giới hạn |
| Chờ whenDefined xong mà thẻ rời chưa có API | Nhầm định nghĩa của tên với nâng cấp instance | Xem nhánh cây rời, upgrade hoặc kết nối đúng lúc |
| Nâng cấp thẻ rời xong nhưng connections vẫn 0 | Chưa hề kết nối | Đây là trạng thái hợp lệ; không gọi callback thủ công để giả lập |
| Tháo/gắn làm mất nhãn | Khởi tạo mặc định trong mọi lượt connected | Tách dữ liệu một lần khỏi công việc theo lượt kết nối |
| Lần gắn thứ hai báo shadow root đã tồn tại | attachShadow đặt trong callback lặp | Dựng shadow một lần hoặc có thiết kế tái sử dụng rõ ràng |
| Mã đọc children không ổn định khi đổi vị trí script | Phụ thuộc thời điểm parser | Định nghĩa hợp đồng nội dung thay vì trì hoãn mù |
| Bấm định nghĩa lần nữa để “sửa component” | Nhầm registry với vùng state có thể ghi đè | Tải lại tài liệu thử hoặc dùng cơ chế phát triển phù hợp |
| Log có vẻ đúng nhưng component chưa dùng được | Lấy log/prototype thay cho điều kiện sẵn sàng | Kiểm tra đầu ra ứng dụng, nhánh lỗi và tín hiệu cụ thể |

## Bài thực hành

Mỗi bài dùng một bản sao độc lập của lab và dữ liệu hư cấu. Những bảng trạng thái dự kiến bên dưới là tiêu chí đối chiếu, không phải kết quả đã thử trên browser của bạn.

### Bài 1: Tách nâng cấp khỏi tiếp nhận cấu hình

Tải lại lab, bấm **Đăng ký** rồi **Nâng cấp thẻ rời**, chưa bấm **Gắn**. Xuất một bảng cho thẻ rời gồm nameDefined, matchesDefined, instanceOfRegisteredClass, hasOwnCaption, state.connections và state.internalCaption. Ghi thêm một câu xác định mốc làm caption chờ đi qua setter.

### Bài 2: Thêm property không phản chiếu

Thêm property note với mặc định “Chưa có ghi chú”, chỉ nhận chuỗi không rỗng sau trim và lấy tối đa 80 Unicode code point. Input không phải chuỗi hoặc chỉ có khoảng trắng dùng mặc định. Gán “  Ôn lại sự kiện  ” cho cả hai node trước define; tạo node thứ ba sau define với cùng input. Đầu ra cần có note trong shadow, không thêm attribute note, không dùng public class field trùng setter; cả ba node hiển thị cùng ghi chú sau khi tiếp nhận. Tháo/gắn không reset note.

### Bài 3: Đặt giới hạn chính sách descriptor

Trước lệnh define, tạo thêm một node thử cùng tên và tạo own data property caption có value “Nhãn bị khóa”, writable: true, configurable: false. Sau đăng ký, gắn node vào vùng cards. Giữ nguyên helper từ chối của lab. Báo descriptor trước/sau, state nội bộ và diagnostic; không xóa hoặc ghi đè property ngoài hợp đồng.

### Bài 4: API hoàn tất cấu hình rõ ràng

Consumer cần chuẩn bị caption của cây rời ngay sau upgrade. Thiết kế method prepareConfiguration trả boolean chấp nhận cấu hình; method và connectedCallback dùng chung một đường tiếp nhận có tính một lần. Thử ba ca: caption chờ bình thường, không có own caption, descriptor ngoài hợp đồng. Gọi method hai lần rồi kết nối; đầu ra không được phát lại giá trị cũ hoặc giả lập callback kết nối.

### Bài 5: Viết báo cáo thay vì đoán

Chạy ma trận A–H ở một hoặc hai trình duyệt bạn thực sự có. Báo tên/phiên bản, cách mở file, thứ tự thao tác, bằng chứng quan sát, kết quả thực tế so với dự kiến và mục chưa thử. Nếu chưa có môi trường chạy, vẫn nộp được mẫu báo cáo với trạng thái CHƯA_CHẠY cùng lý do; không tự điền PASS hay phiên bản.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Trường của thẻ rời | Dự kiến ở đúng mốc đã cho |
| --- | --- |
| nameDefined | true |
| matchesDefined | true khi nâng cấp thành công |
| instanceOfRegisteredClass | true |
| hasOwnCaption | true |
| state.connections | 0 |
| state.internalCaption | “Chưa có nhãn lập trình” |

Constructor đã dựng state nhưng helper chỉ được gọi ở connectedCallback đầu tiên. Giá trị chờ vẫn nằm ở own property; sau khi bấm Gắn, helper xóa data property configurable rồi gán lại qua setter. Vì vậy “đã nâng cấp” và “đã tiếp nhận cấu hình theo chính sách lab” là hai điều kiện khác nhau. Ghi quan sát thật riêng nếu browser cho kết quả khác dự kiến.

### Đáp án bài 2

Trong constructor, chèn phần sau ngay sau root.append có sẵn và trước lời gọi _render đầu tiên. Không gán this.note trong constructor vì node nâng cấp có thể đang mang own property cùng tên.

```js
this._note = "Chưa có ghi chú";
this._noteNode = doc.createElement("p");
root.append(this._noteNode);
```

Thêm hai accessor sau vào class; đây là phần bổ sung trong thân class, không phải một script đứng độc lập:

```js
get note() { return this._note; }

set note(value) {
  const clean = typeof value === "string" ? value.trim() : "";
  this._note = clean === ""
    ? "Chưa có ghi chú"
    : Array.from(clean).slice(0, 80).join("");
  this._render();
}
```

Thay _render bằng bản giữ nguyên hai đầu ra cũ và thêm ghi chú:

```js
_render() {
  this._topicNode.textContent = "Chủ đề: " + this._topic;
  this._captionNode.textContent = "Nhãn: " + this._caption;
  this._noteNode.textContent = "Ghi chú: " + this._note;
}
```

Trong guard !this._replayed của connectedCallback, sau xử lý caption, thêm phần sau. Không đặt nó ra ngoài guard để tránh phát lại cấu hình cũ sau mỗi lần kết nối:

```js
const acceptedNote = this._replayOwnProperty("note");
if (!acceptedNote) {
  record("Property note ngoài hợp đồng; giữ nguyên descriptor.");
}
```

Gán htmlCard.note và detachedCard.note trước khi người dùng bấm Đăng ký. Trong handler tạo mới, gán fresh.note sau createElement và trước append. Cả ba dùng chuỗi “  Ôn lại sự kiện  ”. Với input đã cho, cả ba hiển thị “Ghi chú: Ôn lại sự kiện”; input 81 chữ A còn 80, số 17 và chuỗi trắng dùng mặc định. Code point không đồng nghĩa grapheme nhìn thấy, nên không gọi giới hạn này là 80 ký tự hiển thị. Mặc định chỉ được đặt trong constructor, vì vậy reconnect không xóa dữ liệu. Không có setAttribute nên property vẫn không phản chiếu.

### Đáp án bài 3

Tạo probe bằng document.createElement(TAG), rồi gọi Object.defineProperty(probe, "caption", { value: "Nhãn bị khóa", writable: true, configurable: false }) trước define. Sau define, gọi cards.append(probe); không thay define của toàn lab. So sánh Object.getOwnPropertyDescriptor(probe, "caption") trước và sau.

Helper trả false trước nhánh delete, nên own descriptor giữ nguyên và đọc probe.caption vẫn ra “Nhãn bị khóa”. State nội bộ giữ nhãn mặc định; replayAttempted là true do đã thử tiếp nhận. Diagnostic ngoài hợp đồng được ghi và không có lỗi delete do helper này. Đây là sự từ chối theo hợp đồng, không phải một lần tiếp nhận thành công chỉ vì getter của object cho ra một chuỗi. Mock có thể chứng minh helper không xóa descriptor; thứ tự callback thực phải được quan sát riêng trong browser.

### Đáp án bài 4

Thêm this._configurationAccepted = null trong constructor, không tạo thêm cờ kết nối giả. Thay phần tiếp nhận ở connectedCallback bằng một method dùng chung như sau trong thân class:

```js
prepareConfiguration() {
  if (!this._replayed) {
    this._replayed = true;
    this._configurationAccepted = this._replayOwnProperty("caption");
    if (!this._configurationAccepted) {
      record("Caption ngoài hợp đồng; không tự xóa hoặc ghi đè.");
    }
  }
  this._render();
  return this._configurationAccepted;
}

connectedCallback() {
  if (!this.isConnected) return;
  this._connections += 1;
  this.prepareConfiguration();
  record("connected #" + this._serial + ": lượt " + this._connections);
}
```

Caller chờ có định nghĩa, gọi customElements.upgrade(detachedCard), kiểm tra đúng instance rồi gọi detachedCard.prepareConfiguration() trước append. Đây là cấu hình ứng dụng, không phải mô phỏng kết nối: connections vẫn 0. Own data property hợp lệ được tiếp nhận và trả true; không có own property cũng trả true vì không có cấu hình chờ cần di chuyển; descriptor ngoài hợp đồng trả false và giữ nguyên. Gọi lần hai trả lại cùng kết quả mà không phát lại; kết nối thật chỉ tăng connections rồi dùng lại method. Từ chối descriptor là kết quả cuối của lần thử này; nếu cần cơ chế sửa cấu hình sau lỗi thì phải công bố API riêng, không xóa cờ để thử tùy tiện.

### Đáp án bài 5

Một mẫu nộp hợp lệ có các trường sau: môi trường thực tế hoặc CHƯA_CÓ; phiên bản xác minh được hoặc CHƯA_XÁC_MINH; cách mở file; thứ tự nút; từng mã A–H; dự kiến; quan sát; bằng chứng; kết luận; giới hạn. Mỗi ca bắt đầu CHƯA_CHẠY và chỉ đổi khi đã quan sát. Không dùng số serial cố định làm oracle; kiểm tra tham chiếu giữ nguyên, serial không đổi của cùng object và quan hệ connections trước/sau.

Nếu đã chạy một browser, chỉ báo một browser. Nếu chỉ parse JS hoặc thử helper bằng mock, ghi ở phần bằng chứng tĩnh/logic, không đánh dấu A–H đã quan sát thật. Sự khác biệt cần lưu thao tác tối thiểu để tái hiện và Console liên quan, không “sửa” nhật ký cho khớp dự đoán. Đó là đầu ra đầy đủ ngay cả khi phát hiện ca chưa đạt hoặc thiếu môi trường.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không được dựa vào attribute có sẵn trong constructor dù nhánh nâng cấp từ HTML có vẻ chạy đúng?
2. matches(":defined") cho true có chứng minh phần tử đang kết nối và dữ liệu ứng dụng đã sẵn sàng không?
3. Attribute topic đã tồn tại trước đăng ký có thể nhận callback với oldValue bằng null không, dù người dùng chưa sửa nó?
4. Nếu whenDefined đã fulfilled, callback then có chạy ngay giữa hai lệnh đồng bộ của caller không? Nó đang báo điều kiện nào?
5. Gọi upgrade lần nữa trên instance thành công có phải cách reset state hoặc chạy lại constructor không?
6. Vì sao connectedCallback không phải bằng chứng parser đã tạo xong toàn bộ light-DOM children?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đường tạo mới sau define chưa nhận các lệnh cấu hình của caller. Dựa vào input chỉ có sẵn khi nâng cấp làm cùng lớp có hành vi phụ thuộc cách tạo; constructor nên dựng nền móng độc lập, rồi nhận input qua hợp đồng phù hợp.
2. Không. Đó là kiểm tra trạng thái định nghĩa/nâng cấp của phần tử, không phải isConnected hay tín hiệu hoàn tất tác vụ. Thẻ rời đã upgrade là phản ví dụ ngay trong lab.
3. Có. Ở nhánh nâng cấp thành công, các attribute được quan sát đã có được tiếp nhận ban đầu với oldValue null. Callback đầu đó khác với việc người dùng vừa đổi giá trị qua giao diện.
4. Không. Callback của Promise vẫn chạy sau phần đồng bộ hiện tại theo cơ chế Promise; điều kiện được báo là tên có định nghĩa trong registry, không phải mọi instance hay tài nguyên riêng đã xong.
5. Không. Nâng cấp không phải một vòng đời reset; instance thành công giữ object và state. Reset dữ liệu cần API ứng dụng riêng, còn làm lại thử nghiệm đăng ký nên dùng tài liệu mới.
6. Parser có thể kết nối phần tử trước khi đọc hết các node con xuất hiện sau thẻ mở. Nội dung tĩnh, nội dung thêm muộn và slot cần hợp đồng nhận nội dung rõ ràng; một timer 0 ms không chứng minh tất cả đều đã đủ.

</details>

## Checklist trước khi xuất bản

- [ ] Constructor bắt đầu bằng super không đối số và không trả object khác.
- [ ] Constructor không đọc attribute/children của host hoặc thêm attribute/light child vào host.
- [ ] State và shadow node cần cho setter/callback đã được dựng trước khi các đường đó sử dụng.
- [ ] Đã phân biệt node tồn tại, tên định nghĩa, instance nâng cấp và tác vụ ứng dụng sẵn sàng trong mô tả.
- [ ] Cả ba đường connected-before-define, detached upgrade và create-after-define có ca đối chiếu.
- [ ] Tiếp nhận own property chỉ áp dụng cho tên API công bố, kiểm tra descriptor và giữ nguyên ca bị từ chối.
- [ ] Không tạo public class field che getter/setter của API.
- [ ] Property được tiếp nhận đúng một lần; reconnect không reset dữ liệu hoặc dựng shadow lần hai.
- [ ] whenDefined chỉ được dùng cho điều kiện registry, không thay Promise hoàn tất tác vụ.
- [ ] Lab không xóa light DOM, không biến chuỗi input thành HTML và không tự chuyển focus sang log.
- [ ] Có phương án tài liệu mới để thử đăng ký; không hứa bắt mọi lỗi reaction bằng catch quanh define.
- [ ] Báo cáo tách cú pháp/mock, browser, bàn phím và AT; môi trường chưa thử không được ghi PASS.

## 10. Điểm cần giữ lại

Một constructor tốt không cần biết mình được gọi do parser, API tạo mới hay nâng cấp node có sẵn. Nó dựng nền móng nhất quán; callback và API sau đó tiếp nhận cấu hình theo hợp đồng.

Khi một component “chưa sẵn sàng”, hãy hỏi theo thứ tự: node nào, registry nào, đã có định nghĩa chưa, instance đó đã nâng cấp chưa, đang kết nối không, và tác vụ ứng dụng cụ thể nào chưa xong. Chỉ khi tách các câu hỏi đó, bạn mới chọn đúng giữa sửa constructor, gọi upgrade, chờ định nghĩa hoặc thiết kế lại API cấu hình.

## Tài liệu tham khảo

- [WHATWG HTML: Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance). Quy tắc nền để kiểm tra constructor.
- [WHATWG HTML: Upgrades](https://html.spec.whatwg.org/multipage/custom-elements.html#upgrades). Thuật toán nâng cấp, phản ứng ban đầu và xử lý thất bại.
- [MDN: CustomElementRegistry.upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade). Chuẩn bị cây chưa kết nối.
- [MDN: CustomElementRegistry.whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined). Loại Promise mà registry cung cấp.
- [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements). Callback vòng đời và những bối cảnh cần phân biệt.
- [MDN: Object.getOwnPropertyDescriptor()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/getOwnPropertyDescriptor). Kiểm tra property riêng trước khi di chuyển cấu hình.
- [MDN: DOMContentLoaded](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event). Mốc parse tài liệu, không phải tín hiệu hoàn tất mọi component.
