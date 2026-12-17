# Giới hạn đóng gói và sử dụng Declarative Shadow DOM

> **Trọng tâm bài học:** Nhận lại cây Declarative Shadow DOM đã được phân tích và chỉ bật hành vi sau khi kiểm tra hợp đồng cấu trúc cùng dữ liệu ban đầu. **Nguyên tắc cốt lõi:** Giữ danh tính node và một chủ sở hữu trạng thái, không dùng `attachShadow` như getter hay coi đóng gói là phân quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cấu trúc DSD, bộ điều khiển hành vi và ranh giới phân quyền.
- Giải thích điều kiện parser tạo declarative root từ HTML tác giả viết sẵn.
- Nhận root hiện có mà không kích hoạt nhánh xóa nội dung cùng mode.
- Thiết kế việc kiểm tra phiên bản và số liệu trước khi bật điều khiển.
- Kiểm chứng tính liên tục của host, root, listener và state qua tháo/gắn có quản lý.
- Báo cáo riêng kết quả logic ứng dụng, native DSD, bàn phím và công nghệ hỗ trợ.

## 1. Bối cảnh và kiến thức chuẩn bị

Shadow DOM giúp một component có cây nội bộ và hợp đồng tích hợp riêng. Declarative Shadow DOM, viết tắt là DSD, cho phép khai báo cây đó ngay trong HTML thay vì đợi mã ứng dụng tạo toàn bộ cấu trúc. Hai ý này liên quan nhưng không đồng nghĩa với bảo mật dữ liệu hay tự động khôi phục hành vi JavaScript.

Bài học dùng một trang luyện tập ngoại tuyến có hai thẻ tiến độ. HTML đã chứa hình thức và số liệu ban đầu; JavaScript chỉ nhận quyền quản lý hành vi sau khi kiểm tra cấu trúc. Không có máy chủ, tài khoản, lưu trữ, gọi mạng hay thao tác gửi biểu mẫu. Các con số đều là dữ liệu minh họa.

Bạn nên biết `attachShadow`, `shadowRoot`, slot, `textContent`, sự kiện của nút HTML và ý nghĩa của việc giữ cùng một đối tượng DOM. Không cần framework. Bài tập không yêu cầu triển khai một bộ hydration tổng quát.

## 2. Đóng gói giúp được gì, và không hứa điều gì?

Hãy coi shadow tree là phần triển khai của một giao diện, giống một mô-đun có API công khai. Nó giúp giảm việc bên dùng phụ thuộc vào tên class, selector và cấu trúc phụ. Nó không tạo một tài khoản hay một miền thực thi riêng.

| Nhu cầu | Quyết định phù hợp trong bài | Điều không được suy ra |
| --- | --- | --- |
| Trang không phụ thuộc các node con nội bộ | Công bố lệnh và snapshot có kiểu | Mọi thứ trong component trở thành bí mật |
| Hai thẻ có giao diện riêng | Đặt CSS của khung trong từng root | Màu, font và mọi ảnh hưởng từ ngoài bị chặn hết |
| Trang đã có HTML trước mã hành vi | DSD chứa cấu trúc tĩnh, mã nhận lại root | Listener, closure và state trong bộ nhớ đã được tạo sẵn |
| Cần tích hợp thuận tiện với mã do cùng đội quản lý | Chọn root `open` và quy ước không sửa nội bộ | `open` buộc mọi bên phải sửa nội bộ |
| Không muốn công bố đường lấy root qua getter thông thường | Cân nhắc `closed` cùng thiết kế API riêng | `closed` là cơ chế phân quyền |
| Dữ liệu chỉ được xử lý khi người dùng có quyền | Kiểm tra ở hệ thống chịu trách nhiệm xác thực và phân quyền | Ẩn dữ liệu trong shadow tree là đủ |
| Tài liệu vẫn cần đọc khi mã chưa sẵn sàng | Nội dung tĩnh và điều khiển chưa kích hoạt có ý nghĩa | Mọi tác vụ tương tác sẽ tự chạy khi không có JavaScript |

Trong lab, cả hai root đều `open` để bộ điều khiển do chính trang sở hữu nhận lại chúng. Quyền sử dụng được diễn đạt bằng hợp đồng của ứng dụng, không bằng việc trông chờ selector khó tìm. Không đặt thông tin nhạy cảm vào ví dụ; bài không minh họa kỹ thuật vượt qua đóng gói.

Getter `host.shadowRoot` trả root `open`, hoặc `null` khi không có root có thể lấy qua getter đó. Riêng giá trị `null` không phân biệt được “không có root” với root `closed`. Đây là giới hạn cần đưa vào điều kiện đầu vào, không phải một kết quả chẩn đoán bảo mật. [MDN: shadowRoot](https://developer.mozilla.org/en-US/docs/Web/API/Element/shadowRoot)

CSS cũng có nhiều tầng: selector của trang không đơn giản xuyên vào node nội bộ, nhưng host, kế thừa và các điểm tùy biến được công bố vẫn có vai trò. Khi bạn chọn đưa token màu ra ngoài, đó là một API có chủ ý. [CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/)

## 3. DSD là công việc của parser, không phải tên gọi khác cho clone

Cấu trúc nhỏ nhất để đọc ý tưởng là:

```html
<div class="lesson-shell">
  <template shadowrootmode="open">
    <style>
      :host { display: block; border: 1px solid #64748b; padding: 1rem; }
    </style>
    <p>Khung đã có trong tài liệu.</p>
    <slot name="description"></slot>
  </template>
  <p slot="description">Nội dung do trang cung cấp.</p>
</div>
```

Với đường phân tích HTML hỗ trợ DSD và host hợp lệ, parser tạo root trên phần tử cha, rồi đặt nội dung khai báo vào root đó. Đây không phải một `template` thông thường đang chờ bạn `cloneNode`. Nếu khai báo DSD được xử lý thành công, không lập trình theo giả định vẫn còn node `template` gốc để truy vấn và lấy `.content`.

Các giá trị `open` và `closed` quyết định mode của root. Thiếu hoặc dùng giá trị không hợp lệ không tạo cùng kết quả với một khai báo hợp lệ. Không đặt hai khai báo root cho một host để kỳ vọng có hai lớp root độc lập. [WHATWG HTML: template](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element), [MDN: Declarative Shadow DOM](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template#declarative_shadow_dom)

Tách bốn mốc trong đầu bạn:

1. **HTML đến và được phân tích:** cấu trúc của root có thể được hình thành mà không cần mã ứng dụng dựng lại nó.
2. **Nội dung đủ để đọc:** tiêu đề, hướng dẫn và trạng thái ban đầu có thể đã tồn tại.
3. **Bộ điều khiển chấp nhận cấu trúc:** mã kiểm tra root, phiên bản giao diện và dữ liệu đầu vào.
4. **Tương tác được kích hoạt:** listener và mô hình trạng thái thuộc về một chủ sở hữu xác định.

Mốc 1 không chứng minh mốc 4. DSD không tự gắn listener từ một phiên chạy trước và không tự phục hồi closure. Trong bài, nút bên trong ban đầu `disabled` chính vì chưa có mã chịu trách nhiệm cho hành động của nó.

Việc tạo một `template` bằng DOM rồi gán thuộc tính không phải lời yêu cầu parser phân tích lại tài liệu. Tương tự, không coi mọi đường nhận chuỗi HTML là tương đương với parser của tài liệu đầy đủ. Các đường phân tích fragment có cấu hình riêng. Lab tránh hẳn vấn đề này bằng một tệp HTML tác giả viết sẵn, mở trực tiếp như tài liệu. [WHATWG HTML: trạng thái của parser](https://html.spec.whatwg.org/multipage/parsing.html#other-parsing-state-flags)

## 4. Nhận lại root trước khi nghĩ tới dựng lại giao diện

Một lỗi tích hợp dễ gây mất trạng thái là coi `attachShadow` như một getter. Nó không phải phép “lấy hoặc giữ nguyên root”.

Trên một declarative root có mode khớp, lời gọi `attachShadow` được phép dùng lại root **nhưng xóa các node con hiện có**. Với một số trường hợp root đã có khác, lời gọi sẽ ném lỗi. Vì thế, mã muốn giữ HTML ban đầu phải lấy tham chiếu thích hợp trước, không gọi lại theo thói quen rồi mới truy vấn nội dung. [WHATWG DOM: attachShadow](https://dom.spec.whatwg.org/#dom-element-attachshadow), [MDN: root đã tồn tại](https://developer.mozilla.org/en-US/docs/Web/API/Element/attachShadow#calling_this_method_on_an_element_that_is_already_a_shadow_host)

Bài này đặt điều kiện hẹp: host do trang sở hữu, root `open`, giao diện phiên bản `1`, nội dung đã phân tích xong trước script cuối trang. Nếu không thỏa, bộ điều khiển từ chối; nó không dựng thêm một cây thay thế.

Đó là lựa chọn thiết kế, không phải thiếu sót cần “sửa” bằng cách bắt mọi lỗi rồi tạo lại. Một ứng dụng sản phẩm có thể có bộ dựng imperative riêng cho trường hợp không có DSD. Bộ dựng đó phải có hợp đồng, dữ liệu và kiểm thử riêng. Không nên âm thầm dùng nó khi root có sẵn nhưng sai cấu trúc, vì bạn sẽ che một lỗi triển khai bằng việc mất nội dung.

Với root `closed`, mã không được suy từ getter `null` rằng host trống. Thành phần sở hữu root phải có đường khởi tạo và quản lý phù hợp với chính nó. Lab không đổi mode để xử lý thiếu root, cũng không minh họa đường truy cập vào root không thuộc quyền quản lý.

### Luồng nhận quyền quản lý có điều kiện

```mermaid
flowchart TD
  A["Mở tài liệu HTML tác giả viết sẵn"] --> B["Parser xử lý khai báo DSD khi hợp lệ"]
  B --> C["Script cuối trang xét từng host"]
  C --> D{"Đã có controller cho host?"}
  D -->|"Có"| E["Nhận lại cùng handle"]
  D -->|"Chưa"| F{"Nhận được root open?"}
  F -->|"Không"| G["Giữ bản đọc tĩnh và ghi lý do"]
  F -->|"Có"| H{"Schema và số liệu hợp lệ?"}
  H -->|"Không"| G
  H -->|"Có"| I["Tạo state từ dữ liệu ban đầu"]
  I --> J["Giữ root và lưu một controller"]
  E --> K["Kích hoạt có kiểm tra kết nối"]
  J --> K
  K --> L["Gắn một listener"]
  L --> Q["Render theo trạng thái active hiện tại"]
  Q --> M{"Hành động có quản lý"}
  M -->|"Ghi nhận"| N["Kiểm tra giới hạn rồi cập nhật state"]
  N --> Q
  M -->|"Tháo"| O["Gỡ listener trước khi tháo cùng host"]
  O -->|"Gắn lại trong cùng tài liệu"| K
  M -->|"Đặt lại"| P["Khôi phục số ban đầu kể cả đang tháo"]
  P --> Q
```

Đây là sơ đồ chính sách của ứng dụng, không phải bản sao thuật toán parser. Nhánh từ chối không gọi `attachShadow`, không tạo controller thay thế và không đổi mode để che lỗi đầu vào. Render trong nhánh đặt lại vẫn giữ nút native bị vô hiệu hóa nếu controller chưa active.

## 5. Hợp đồng nâng cấp của phòng thực hành

Hai thẻ có số liệu khởi đầu sau:

| Thẻ | Nhãn | Ban đầu | Giới hạn | Sau một lần ghi nhận |
| --- | --- | --- | --- | --- |
| `card-a` | DOM | 2 | 5 | 3/5 |
| `card-b` | Sự kiện | 1 | 4 | 2/4 |

Đầu vào là HTML cố định của bài, không phải dữ liệu tải từ một dịch vụ. Mã chỉ nhận số nguyên không âm viết bằng chữ số thập phân; giới hạn phải từ 1 đến 20 và số ban đầu không vượt giới hạn. Nhãn chỉ dùng để tạo phản hồi bằng chữ.

Các quy tắc hoạt động:

- Khi chưa chạy JavaScript, giao diện DSD vẫn mô tả tiến độ nhưng nút ghi nhận chưa dùng được.
- Khi không nhận được root `open` hợp lệ, giữ nội dung tĩnh; báo lý do thay vì tạo root khác.
- Chỉ có một controller cho mỗi host trong lượt chạy của trang, lưu bằng `WeakMap`.
- Đếm là dữ liệu mô hình; không đọc lại số từ câu tiếng Việt để quyết định lần tăng tiếp theo.
- Chạm giới hạn không tăng thêm. `aria-disabled` thông báo trạng thái đạt giới hạn; handler vẫn phải chặn hành động.
- Trang có một vùng thông báo chung. Các đoạn tiến độ nội bộ là văn bản thường để tránh cố tình tạo nhiều vùng live cho cùng một thay đổi.
- Tháo/gắn thẻ A là thao tác có quản lý: bỏ listener trước khi tháo, gắn lại rồi kích hoạt cùng controller và cùng root.
- “Đặt lại” khôi phục số ban đầu của bài; không xóa nội dung tĩnh hay tạo host mới.

Đây là controller của phần tử HTML thông thường, **không phải** custom element có callback lifecycle tự động. Vì thế, nơi tháo/gắn chịu trách nhiệm gọi `deactivate` và `activate`. Nếu ứng dụng khác tự tháo host ngoài đường quản lý này, phải mở rộng hợp đồng thay vì giả định một callback đã tự chạy.

## 6. Ví dụ hoàn chỉnh: tăng cường hai thẻ DSD mà không thay root

Lưu toàn bộ đoạn sau thành một tệp `.html` và mở bằng trình duyệt cần hỗ trợ. Ví dụ không cần cài gói, không gửi dữ liệu ra ngoài. Những kết quả trong phần sau là **kỳ vọng cần kiểm thử**, không phải lời xác nhận đã chạy native trên mọi trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhận lại Declarative Shadow DOM</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 56rem;
      margin: 2rem auto; padding: 0 1rem; color: #172033; }
    article { display: block; margin: 1rem 0; }
    .controls { display: flex; gap: .75rem; flex-wrap: wrap; }
    button { font: inherit; padding: .5rem .75rem; }
    button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      padding: 1rem; border: 1px solid #64748b; }
    #notice { min-height: 3em; }
  </style>
</head>
<body>
  <h1>Nhận lại cây đã có, chỉ bổ sung hành vi</h1>
  <p>Mọi con số là dữ liệu giả. Không lưu lại sau khi tải lại trang.</p>
  <h2>Tiến độ luyện tập</h2>

  <div id="mount-a">
    <article id="card-a" data-label="DOM" data-limit="5">
      <template shadowrootmode="open">
        <style>
          :host { display: block; }
          .box { border: 2px solid #475569; border-radius: .5rem;
            padding: 1rem; background: #f8fafc; color: #172033; }
          button { font: inherit; padding: .5rem .75rem; }
          button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
          button[aria-disabled="true"] { border-style: dashed; }
        </style>
        <div class="box" data-view-version="1">
          <slot name="title"></slot>
          <slot name="description"></slot>
          <p data-role="count" data-initial="2">Đã ghi nhận 2/5 mục.</p>
          <p data-role="phase">Bản đọc tĩnh; chưa kích hoạt hành vi.</p>
          <button type="button" data-action="record" disabled>Ghi nhận: DOM</button>
        </div>
      </template>
      <h3 slot="title">DOM</h3>
      <p slot="description">Đã ghi nhận ban đầu 2 trong 5 mục minh họa.</p>
      <p>Bản đọc tĩnh. Nếu không có giao diện tăng cường, nội dung trên vẫn dùng để đọc.</p>
    </article>
  </div>

  <article id="card-b" data-label="Sự kiện" data-limit="4">
    <template shadowrootmode="open">
      <style>
        :host { display: block; }
        .box { border: 2px solid #475569; border-radius: .5rem;
          padding: 1rem; background: #f8fafc; color: #172033; }
        button { font: inherit; padding: .5rem .75rem; }
        button:focus-visible { outline: 3px solid #7c3aed; outline-offset: 3px; }
        button[aria-disabled="true"] { border-style: dashed; }
      </style>
      <div class="box" data-view-version="1">
        <slot name="title"></slot>
        <slot name="description"></slot>
        <p data-role="count" data-initial="1">Đã ghi nhận 1/4 mục.</p>
        <p data-role="phase">Bản đọc tĩnh; chưa kích hoạt hành vi.</p>
        <button type="button" data-action="record" disabled>Ghi nhận: Sự kiện</button>
      </div>
    </template>
    <h3 slot="title">Sự kiện</h3>
    <p slot="description">Đã ghi nhận ban đầu 1 trong 4 mục minh họa.</p>
    <p>Bản đọc tĩnh. Nếu không có giao diện tăng cường, nội dung trên vẫn dùng để đọc.</p>
  </article>

  <h2>Điều khiển của trang</h2>
  <div class="controls">
    <button id="toggle-a" type="button" disabled>Tháo thẻ DOM</button>
    <button id="reset" type="button" disabled>Đặt lại số minh họa</button>
  </div>
  <p id="notice" role="status" aria-atomic="true">Trang chưa chạy mã tăng cường.</p>
  <h2>Snapshot công khai</h2>
  <pre id="snapshots">Chưa có bộ điều khiển.</pre>
  <noscript><p>Bạn đang xem bản đọc tĩnh. Bài không giả vờ cung cấp thao tác ghi nhận khi mã bị tắt.</p></noscript>

  <script>
  (() => {
    "use strict";
    const controllers = new WeakMap();
    const notice = document.querySelector("#notice");
    const snapshots = document.querySelector("#snapshots");
    const toggleButton = document.querySelector("#toggle-a");
    const resetButton = document.querySelector("#reset");
    const mountA = document.querySelector("#mount-a");
    const firstHost = document.querySelector("#card-a");
    const handles = [];
    let firstHandle = null;

    function readInteger(raw, label) {
      if (typeof raw !== "string" || !/^(0|[1-9]\d*)$/.test(raw)) {
        throw new TypeError(label + " phải là số nguyên không âm dạng thập phân.");
      }
      const value = Number(raw);
      if (!Number.isSafeInteger(value)) {
        throw new RangeError(label + " nằm ngoài miền số nguyên an toàn.");
      }
      return value;
    }

    function requireOne(root, selector) {
      const nodes = root.querySelectorAll(selector);
      if (nodes.length !== 1) {
        throw new Error("Giao diện cần đúng một node: " + selector);
      }
      return nodes[0];
    }

    function refresh() {
      snapshots.textContent = JSON.stringify(handles.map(h => h.snapshot()), null, 2);
    }

    function notify(message) {
      notice.textContent = message;
      refresh();
    }

    function createController(host) {
      if (controllers.has(host)) return controllers.get(host);
      const root = host.shadowRoot;
      if (!root || root.mode !== "open") {
        throw new Error("Không nhận được root open theo hợp đồng; giữ bản đọc tĩnh.");
      }
      const box = requireOne(root, "[data-view-version]");
      if (box.dataset.viewVersion !== "1") {
        throw new Error("Phiên bản giao diện chưa được bộ điều khiển này hỗ trợ.");
      }
      const countNode = requireOne(root, '[data-role="count"]');
      const phaseNode = requireOne(root, '[data-role="phase"]');
      const button = requireOne(root, '[data-action="record"]');
      if (button.tagName !== "BUTTON" || button.type !== "button") {
        throw new Error("Điều khiển ghi nhận phải là button type=button.");
      }
      const limit = readInteger(host.dataset.limit, "Giới hạn");
      const initial = readInteger(countNode.dataset.initial, "Số ban đầu");
      if (limit < 1 || limit > 20 || initial > limit) {
        throw new RangeError("Cần 1 <= giới hạn <= 20 và số ban đầu <= giới hạn.");
      }
      const label = host.dataset.label || "Thẻ";
      const originalDocument = host.ownerDocument;
      let count = initial;
      let active = false;

      function render() {
        countNode.textContent = "Đã ghi nhận " + count + "/" + limit + " mục.";
        phaseNode.textContent = active
          ? "Hành vi đã sẵn sàng; số liệu chỉ tồn tại trong lượt mở trang này."
          : "Hành vi đã tạm dừng; cùng cây nội bộ được giữ lại.";
        button.disabled = !active;
        button.setAttribute("aria-disabled", String(count >= limit));
      }

      function onRecord() {
        if (!active || !host.isConnected) return;
        if (count >= limit) {
          notify(label + ": đã đạt " + limit + " mục, không tăng thêm.");
          return;
        }
        count += 1;
        render();
        notify(label + ": đã ghi nhận " + count + "/" + limit + " mục.");
      }

      const handle = Object.freeze({
        activate() {
          if (active) return false;
          if (!host.isConnected || host.ownerDocument !== originalDocument) {
            throw new Error("Chỉ kích hoạt host đang nối trong tài liệu ban đầu.");
          }
          if (host.shadowRoot !== root) {
            throw new Error("Root không còn đúng tham chiếu đã nhận.");
          }
          button.addEventListener("click", onRecord);
          active = true;
          render();
          return true;
        },
        deactivate() {
          if (!active) return false;
          button.removeEventListener("click", onRecord);
          active = false;
          render();
          return true;
        },
        reset() {
          count = initial;
          render();
        },
        snapshot() {
          return Object.freeze({
            label, count, initial, limit, active,
            connected: host.isConnected,
            sameRoot: host.shadowRoot === root
          });
        }
      });
      controllers.set(host, handle);
      return handle;
    }

    const failures = [];
    for (const host of document.querySelectorAll("article[data-limit]")) {
      try {
        const handle = createController(host);
        handle.activate();
        handles.push(handle);
        if (host === firstHost) firstHandle = handle;
      } catch (error) {
        failures.push((host.dataset.label || "Thẻ") + ": " + error.message);
      }
    }

    toggleButton.disabled = firstHandle === null;
    resetButton.disabled = handles.length === 0;
    toggleButton.addEventListener("click", () => {
      if (!firstHandle) return;
      if (firstHost.isConnected) {
        firstHandle.deactivate();
        firstHost.remove();
        toggleButton.textContent = "Gắn lại thẻ DOM";
        notify("Đã tháo thẻ DOM có quản lý; dữ liệu trong bộ nhớ được giữ.");
      } else {
        mountA.append(firstHost);
        firstHandle.activate();
        toggleButton.textContent = "Tháo thẻ DOM";
        notify("Đã gắn lại cùng thẻ DOM; không dựng root mới.");
      }
    });

    resetButton.addEventListener("click", () => {
      for (const handle of handles) handle.reset();
      notify("Đã đặt lại số ban đầu cho các thẻ tăng cường, kể cả thẻ đang tháo.");
    });

    notify(failures.length
      ? "Một số thẻ giữ bản đọc tĩnh. " + failures.join(" ")
      : "Hai thẻ đã sẵn sàng. Hãy dùng nút ghi nhận hoặc thử tháo/gắn thẻ DOM.");
  })();
  </script>
</body>
</html>
```

### 6.1. Vì sao không gọi attachShadow ở đây?

Parser là bên tạo root; controller là bên thêm hành vi. Khi không gọi `attachShadow`, ví dụ không vô tình đi vào nhánh xóa nội dung declarative cùng mode. Tham chiếu `root` ban đầu được giữ để kiểm tra tính liên tục. Việc tháo rồi gắn lại cùng host không phải một lượt phân tích HTML mới.

Controller không thay toàn bộ HTML. Nó giữ nguyên nút, slot và các node có sẵn, chỉ đổi `textContent`, trạng thái điều khiển và listener. Một tham chiếu đến nút trước khi kích hoạt vẫn trỏ đến chính nút ấy sau khi kích hoạt. Đây là bất biến đáng kiểm tra hơn câu “màn hình nhìn giống trước”.

### 6.2. Vì sao dữ liệu ban đầu nằm trong thuộc tính riêng?

Câu “Đã ghi nhận 2/5 mục” dành cho người đọc, không phải định dạng lưu trữ. `data-initial="2"` là dữ liệu máy đọc theo hợp đồng của lab. Việc dịch câu hoặc sửa dấu câu không làm thay đổi phép đếm. Nếu hai phần mâu thuẫn, đó là lỗi của đầu ra HTML cần phát hiện trong kiểm thử, không phải lý do viết một bộ đoán số từ văn bản.

Quyền sở hữu đổi theo thời điểm: trước khi tăng cường, HTML cung cấp ảnh chụp; sau khi kiểm tra xong, `count` là nguồn dữ liệu cho phần tiến độ động. Đoạn mô tả có chữ “ban đầu” cố ý không thay sau mỗi lần tăng, vì nó giải thích dữ kiện của bài, không phải chỉ báo hiện tại thứ hai.

### 6.3. Vì sao không vô hiệu hóa native nút khi vừa đạt giới hạn?

Ví dụ giữ nút trong đường thao tác đã kích hoạt và dùng `aria-disabled` để thông báo đạt giới hạn, kèm điều kiện chặn trong handler. Nó không cho rằng ARIA tự chặn hành động. Cách này giúp tránh chủ ý biến nút vừa kích hoạt thành một điểm focus bị vô hiệu hóa giữa chừng.

Đây là lựa chọn cho lab có giới hạn số, không phải quy tắc mọi nút phải dùng ARIA thay `disabled`. Khi hành vi chưa khởi động hoặc tạm dừng, `disabled` native lại đúng ý định của bài. Dù chọn cách nào, phải kiểm tra đường đi bàn phím thực tế, không chỉ thuộc tính DOM. [WAI: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)

### 6.4. Vì sao chỉ có một thông báo live do trang quản lý?

Trang biết tên thẻ vừa thay đổi nên phát câu có ngữ cảnh. Phần tiến độ trong root chỉ là văn bản. Dùng đồng thời nhiều vùng thông báo cho cùng một lần tăng có thể gây lặp; vì thế lab chỉ chọn một chủ sở hữu phản hồi. `role="status"` không bảo đảm mọi tổ hợp trình duyệt và trình đọc màn hình đọc đúng cùng một câu vào cùng thời điểm. Cần kiểm chứng riêng. [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

### 6.5. Biên giới cố ý của controller

Controller hỗ trợ tháo/gắn **cùng tài liệu** qua nút của trang. Nó không hỗ trợ chuyển host sang tài liệu khác, thay node nội bộ từ một thư viện khác, root `closed`, tự động tìm host mới hay nâng từ phiên bản cấu trúc bất kỳ. Các nhánh đó cần thiết kế riêng.

`WeakMap` tránh việc tự biến bộ tra cứu thành danh sách giữ mạnh mọi host. Tuy nhiên, trang vẫn cố ý giữ `firstHost`, `firstHandle` và mảng `handles` để gắn lại và chẩn đoán. Không thể dùng ví dụ này để tuyên bố đã giải phóng mọi bộ nhớ của thẻ khi tháo nó.

## 7. Ba chế độ hiển thị cần thử độc lập

### 7.1. Có DSD và có JavaScript

Kỳ vọng: hai khung hiện nội dung đã khai báo; controller nhận đúng root, bật nút, đọc số ban đầu và in snapshot. Ghi nhận trên A không sửa B. Đặt lại không tạo DOM mới. Tháo/gắn giữ số của A và không nhân listener.

Mở Console không thấy lỗi chưa đủ. Bạn vẫn phải kiểm tra văn bản, thứ tự Tab, nút, thông báo và dữ liệu trả về từ snapshot.

### 7.2. Có DSD, nhưng JavaScript không chạy

Kỳ vọng: tiêu đề và mô tả qua slot vẫn đọc được; tiến độ khai báo vẫn hiện; nút native còn `disabled`; vùng ngoài ghi trang chưa chạy mã. Người đọc không bị mời bấm một nút trông hoạt động nhưng không có handler.

Nội dung DSD không đồng nghĩa “mọi chức năng hoạt động không JS”. Trong bài, chỉ cam kết bản đọc tĩnh. Nếu một sản phẩm cần hoàn thành tác vụ khi không JS, hãy cung cấp một đường thao tác HTML hoặc máy chủ tương ứng, thay vì gọi trạng thái này là đầy đủ chức năng.

### 7.3. Không nhận được root như hợp đồng

Kỳ vọng: mã không gọi thêm `attachShadow`. Nếu parser không tạo DSD, light DOM cung cấp tiêu đề, mô tả và lời giải thích bản đọc tĩnh. Nếu root đã có nhưng sai phiên bản cấu trúc, controller cũng từ chối, nhưng giao diện khai báo có thể vẫn hiển thị; đây không phải cùng một lỗi hỗ trợ. Nút điều khiển không có controller tương ứng vẫn bị vô hiệu hóa. Thông báo nêu lý do từ chối, không khẳng định chắc chắn trình duyệt không hỗ trợ chỉ từ một getter `null`.

Không cần cấu hình trình duyệt cũ để thử logic từ chối: có thể dùng fixture root vắng trong một kiểm thử controller. Nhưng fixture đó chỉ chứng minh nhánh ứng dụng, không chứng minh trình duyệt cũ thực sự phân tích, định kiểu và trình bày tài liệu thế nào.

## 8. Khi ghép DSD vào hệ thống render lớn hơn

Một pipeline thực tế có thể có bộ tạo HTML, cache, tài nguyên CSS và bộ nạp JavaScript. DSD chỉ giải quyết một phần của hợp đồng giữa chúng. Trước khi tích hợp, viết rõ năm câu trả lời:

1. **Ai tạo cấu trúc?** Trong lab là HTML tác giả viết; trong sản phẩm có thể là bộ render phía máy chủ.
2. **Ai công bố dữ liệu ban đầu?** Tên thuộc tính, kiểu, miền, giá trị thiếu và phiên bản phải thống nhất.
3. **Ai sở hữu hành vi sau khi nhận?** Không cho hai bộ điều khiển đồng thời gắn hai luồng xử lý lên cùng nút.
4. **Ai quyết định hạ cấp?** Thiếu khả năng hỗ trợ khác với cấu trúc sai phiên bản hoặc dữ liệu sai.
5. **Ai chịu trách nhiệm khi thay cả cây?** Framework hoặc router không được vô tình xóa root mà một controller khác vẫn giữ tham chiếu.

Trong ví dụ, `data-view-version="1"` là giao thức nội bộ do tác giả tự chọn. Nó không phải một chuẩn DSD. Giá trị này chỉ có ích khi bộ tạo HTML và controller cùng tuân thủ. Khi thay vị trí node, tên action hoặc định dạng state, bạn cần quyết định giữ tương thích hay tăng phiên bản.

Nếu chuyển sang custom element, không sao chép nguyên giả định về thời điểm của lab. Khi định nghĩa đã tồn tại trước lúc parser đọc host, callback kết nối có thể chạy khi nội dung sau đó chưa hoàn tất. Constructor nên làm nền nhỏ; cần một điểm sẵn sàng phù hợp với cách nạp thực tế. Bài cố ý đặt script sau toàn bộ host để giới hạn phạm vi thời điểm. [WHATWG HTML: yêu cầu constructor và reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

Cũng đừng đồng nhất “đã nhận root” với “đã render xong mọi thứ”: font, ảnh, dữ liệu, layout và công nghệ hỗ trợ là các lớp riêng. Nếu lệnh của bạn cần đo kích thước hoặc chuyển focus, phải có điều kiện phù hợp cho lệnh đó. Controller của bài không đo layout và không chủ động chuyển focus.

Các tùy chọn clone hoặc serialize root là nhu cầu khác với nhận lại node hiện có. Mặc định, đừng dùng bản sao HTML làm bản sao của controller hoặc của trạng thái trong closure. Nếu sản phẩm cần lưu hay tạo bản sao component, hãy công bố định dạng dữ liệu và quy trình khởi tạo mới; đừng suy từ giao diện giống nhau rằng listener và danh tính node cũng đã được sao chép.

Về đầu vào, bài chỉ dùng markup cố định do tác giả quản lý. DSD không phải bộ làm sạch nội dung. Khi có dữ liệu thay đổi, ví dụ cập nhật bằng `textContent` và thuộc tính đã định nghĩa, không chuyển chuỗi thành HTML. Bảo vệ dữ liệu và quyết định tin cậy vẫn thuộc hệ thống tương ứng, không thuộc mode của shadow root.

## 9. Kiểm thử theo lớp bằng chứng

### 9.1. Kiểm tra logic có kiểm soát

Có thể kiểm tra các hàm đọc số, chọn nhánh khi root vắng, từ chối phiên bản, giới hạn, reset và quản lý listener bằng đối tượng giả. Kiểm thử này cần ghi rõ đâu là dữ kiện được cấp sẵn. Một mock có `shadowRoot` không chứng minh parser đã tạo root. Một lời gọi trực tiếp handler không chứng minh Space/Enter thực sự kích hoạt nút native.

Bất biến đáng dùng cho test:

- Kích hoạt hai lần không thêm hai listener.
- Ghi nhận một lần tăng đúng một đơn vị và không vượt giới hạn.
- Mọi lỗi đầu vào trước kích hoạt không tạo controller đã sẵn sàng.
- Sau tháo có quản lý, `active` là false và handler không được phép tăng.
- Đặt lại khi tháo vẫn đổi mô hình; gắn lại phản ánh đúng số ban đầu.
- Snapshot là một đối tượng giá trị mới, không trả node hay closure nội bộ.
- Không có nhánh nào cần gọi `attachShadow` hoặc thay toàn bộ root để nhận HTML.

### 9.2. Ma trận cần chạy trong trình duyệt thật

Bảng sau là kế hoạch, không phải biên bản đã PASS. Ghi hệ điều hành, tên/phiên bản trình duyệt, trạng thái JavaScript, thiết bị nhập và công nghệ hỗ trợ nếu dùng.

| Ca | Cách thao tác | Kỳ vọng cần quan sát |
| --- | --- | --- |
| Phân tích ban đầu | Mở tệp như tài liệu HTML mới | Root của hai host tồn tại; không còn dựa vào template gốc để lấy nội dung |
| Nhận state | Đọc snapshot sau khởi động | A là 2/5, B là 1/4, cùng active và connected |
| Độc lập instance | Ghi nhận A một lần | A thành 3/5; B vẫn 1/4 |
| Giới hạn | Tiếp tục ghi nhận A | Dừng ở 5/5; câu phản hồi đạt giới hạn có nghĩa |
| Tháo/gắn | Tháo rồi gắn A sau khi đã tăng | Cùng host/root/nút được giữ; số không về ban đầu |
| Nhiều vòng | Lặp tháo/gắn 5 lần rồi bấm một lần | Chỉ một lần tăng, không có handler nhân đôi |
| Reset khi tháo | Tháo A, đặt lại rồi gắn A | A về 2/5 và hoạt động bình thường |
| Bàn phím | Tab, Shift+Tab, Enter và Space ở các nút | Đường đi có nghĩa, viền thấy được, thao tác không bị mắc kẹt |
| Focus ở nút ngoài | Bấm tháo/gắn bằng bàn phím | Nút ngoài vẫn là điểm tiếp tục; không tự focus thẻ vừa gắn |
| Không JS | Tắt JavaScript rồi tải lại thật sự | Bản đọc tĩnh có nội dung, không hứa nút ghi nhận hoạt động |
| Cấu trúc sai | Trên bản sao tệp, đổi phiên bản A thành 2 | A không được nhận; B có thể vẫn hoạt động; lỗi không bị che bằng cây mới |
| Công nghệ hỗ trợ | Chạy các hành trình trên với tổ hợp AT mục tiêu | Kiểm tra heading, tên nút, trạng thái và phản hồi; ghi câu quan sát thực |

Để kiểm tra danh tính, chụp tham chiếu host/root/nút ở đúng thời điểm trước thao tác rồi so sánh sau thao tác trong cùng lượt trang. Không so sánh bằng chuỗi HTML. Việc root đầu tiên đã tồn tại là kết quả cần quan sát trên trình duyệt, không phải điều được test logic tự chứng minh.

### 9.3. Điều kết quả chưa cho phép kết luận

Không có phép kiểm tra thuần chuỗi nào ở đây xác nhận việc vẽ CSS, thứ tự Tab thật, đọc slot bằng trình đọc màn hình, native DSD parsing hay mọi tổ hợp hỗ trợ. Không suy từ một lượt chạy thành WCAG conformance cho toàn trang. Tương tự, không gọi việc giữ một số ít handle trong lab là chứng minh không rò rỉ bộ nhớ trong ứng dụng lớn.

Nếu ghi biên bản, dùng trạng thái cụ thể: `PASS` cho ca đã chạy và đúng; `FAIL` kèm tái hiện; `NOT_RUN` cho ca chưa chạy; `BLOCKED` cho ca thiếu môi trường. Giữ tên trình duyệt và cách mở tài liệu cùng biên bản để người khác lặp lại được.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần xem | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Mất HTML ban đầu khi mã chạy | Gọi attachShadow như getter | Nhận root đã có; không kích hoạt nhánh thay cây |
| Getter trả null nên mã tạo root mới | Không phân biệt thiếu root với mode khác | Đặt hợp đồng open rõ ràng và từ chối nếu không nhận được |
| Truy vấn template ra null | Parser đã xử lý khai báo DSD | Truy vấn root theo hợp đồng, không đợi clone template gốc |
| Gán thuộc tính vào template không tạo root | Đã nhầm thay DOM với một lượt phân tích tài liệu | Dùng đường tài liệu tĩnh đúng phạm vi lab |
| Giao diện có nhưng nút chưa làm gì | Hành vi chưa được khởi tạo | Giữ điều khiển chưa sẵn sàng ở trạng thái phù hợp |
| Tháo/gắn xong một lần bấm tăng nhiều lần | Có nhiều listener do khởi tạo lặp | Một controller/host, cùng tham chiếu handler, kích hoạt idempotent |
| Đổi câu tiếng Việt làm hỏng số đếm | Phân tích dữ liệu từ văn bản trình bày | Tách dữ liệu số theo hợp đồng khỏi câu hiển thị |
| Hai bên cùng sửa root | Quyền sở hữu không rõ sau tăng cường | Công bố API và điểm chuyển quyền; không sửa node nội bộ tùy tiện |
| ARIA báo vô hiệu hóa nhưng vẫn tăng | Coi aria-disabled là cơ chế chặn | Chặn trong handler và giữ state/render đồng bộ |
| Tắt JS làm mất cả thông tin cần đọc | Toàn bộ nội dung phụ thuộc mã hành vi | Thiết kế bản đọc tĩnh có chủ ý và kiểm thử bằng tải lại |
| Test mock PASS nên báo native DSD PASS | Mock đã cấp root/assignment làm dữ kiện | Ghi đúng lớp bằng chứng và chạy riêng ma trận trình duyệt |
| Cho rằng closed bảo vệ dữ liệu | Nhầm giới hạn getter với phân quyền | Không dùng shadow mode làm ranh giới tin cậy |

## Bài thực hành

Mỗi bài dùng một bản sao độc lập của tệp lab và dữ liệu hư cấu. Ghi kỳ vọng trước khi thao tác; không đổi trạng thái `NOT_RUN` thành `PASS` nếu chỉ mới đọc mã.

### Bài 1: Từ chối cấu trúc sai mà không xóa giao diện

Đổi `data-view-version` của A thành `2`, giữ B là `1`. Đầu ra cần có: A không được thêm handler ghi nhận, B vẫn hoạt động, nút tháo A còn disabled và thông báo nêu lỗi phiên bản thay vì quy chắc chắn cho hỗ trợ trình duyệt. Nêu cách xác nhận node trong root không bị thay mới.

### Bài 2: Giữ dữ liệu qua vòng tháo/gắn

Bắt đầu A ở 2/5. Ghi nhận một lần, tháo/gắn ba vòng, ghi nhận thêm một lần. Lập bảng gồm count, active, connected sau bốn loại mốc: ban đầu, lần tăng đầu, lúc tháo, sau lần tăng cuối. Đầu ra cuối phải là 4/5; B vẫn 1/4 và một lần kích hoạt chỉ tăng một đơn vị.

### Bài 3: Dữ liệu sai không được sửa lén

Trên ba bản sao độc lập, thay riêng dữ liệu A: giới hạn `0`; số ban đầu `6` với giới hạn `5`; số ban đầu `2.5`. Dự đoán lớp lỗi, việc bật nút và snapshot. Yêu cầu cả ba ca từ chối trước khi gắn listener, không ép về số gần nhất; B hợp lệ không bị dừng theo A.

### Bài 4: Bổ sung một lệnh công khai có giới hạn

Thêm `setCount(value)` vào handle. Hợp đồng: chỉ nhận giá trị JavaScript có kiểu number và là số nguyên an toàn từ 0 đến limit; lỗi phải xảy ra trước mọi thay đổi. Chọn hỗ trợ cả khi thẻ đang tháo; không tự activate, không phát thông báo và trả snapshot giá trị mới. Kiểm tra 0, limit, số cũ, số âm, quá limit, số lẻ, chuỗi số và `NaN`; snapshot cũ không đổi. Nêu bên chịu trách nhiệm cập nhật phản hồi của trang.

### Bài 5: Viết biên bản không phóng đại bằng chứng

Chọn hai ca logic (giới hạn và từ chối phiên bản) cùng hai ca native (phân tích DSD và thao tác bàn phím sau tháo/gắn). Với mỗi ca, ghi môi trường, đầu vào, bước, kỳ vọng, quan sát, trạng thái và giới hạn kết luận. Nếu có AT, thêm một hành trình thông báo trạng thái; nếu chưa có, ghi rõ `NOT_RUN`. Đầu ra không được suy ra hỗ trợ mọi browser hay WCAG conformance.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

A ném lỗi tại kiểm tra `box.dataset.viewVersion !== "1"` trước khi tạo handle, ghi vào WeakMap hay gọi `activate`. Vòng `try/catch` độc lập tiếp tục nhận B; mảng handle chỉ có B. Vì `firstHandle` vẫn null, nút tháo A không được bật; reset có thể dùng cho B.

A giữ nguyên nút disabled và nội dung khai báo, không có phép ghi xóa cây. Trên lượt native có thể dừng script bằng debugger trước vòng khởi tạo, lưu tham chiếu root cùng nút của A, rồi so sánh bằng `===` sau khi tiếp tục. Phép so sánh phải diễn ra trong cùng lượt tài liệu và phạm vi được phép; không dùng ảnh chụp hoặc chuỗi HTML thay danh tính. Nếu dùng fixture cấp root để test nhánh từ chối, chỉ báo kết quả controller, không báo native parser PASS.

### Đáp án bài 2

| Mốc của A | count | active | connected |
| --- | --- | --- | --- |
| Khởi tạo hợp lệ | 2 | true | true |
| Sau lần ghi nhận đầu | 3 | true | true |
| Mỗi lần đã tháo có quản lý | 3 | false | false |
| Mỗi lần gắn lại | 3 | true | true |
| Sau lần ghi nhận cuối | 4 | true | true |

`deactivate` gỡ cùng tham chiếu `onRecord`; `activate` có guard và không đặt `count` về initial. Cùng đối tượng host được append nên controller và root không phải tạo lại. B không nằm trong đường tăng của A, vì mỗi lời gọi `createController` có closure đếm riêng. Nếu test mock chỉ gọi trực tiếp click callback một lần, ghi đúng phạm vi đó; kiểm tra Enter/Space native là một ca riêng.

### Đáp án bài 3

| Đầu vào sai của A | Lỗi dự kiến | Trạng thái sau từ chối |
| --- | --- | --- |
| limit là chuỗi `0` | RangeError ở miền giới hạn | Không có handle A đã nhận, nút A vẫn disabled |
| initial là `6`, limit là `5` | RangeError ở quan hệ initial và limit | Không gắn listener cho A |
| initial là `2.5` | TypeError ở biểu thức định dạng số | Không chuyển thành 2 hay 3 |

Trong cả ba ca, kiểm tra xảy ra trước `controllers.set` và trước activation. Snapshot của trang không chứa A vì A không được thêm vào `handles`; không nên dựng một snapshot giả “A = 0”. B tiếp tục được thử trong vòng riêng. Dữ liệu cần sửa ở đầu ra HTML rồi tải lại bản sao, không bỏ guard để làm giao diện trông hoạt động.

### Đáp án bài 4

Thêm phương thức sau **bên trong object handle**, ngay trước `reset()`. Nó dùng state và hàm render đã có, không xuất node nội bộ:

```javascript
setCount(value) {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new TypeError("Số đếm cần là number nguyên an toàn.");
  }
  if (value < 0 || value > limit) {
    throw new RangeError("Số đếm phải từ 0 đến giới hạn của thẻ.");
  }
  count = value;
  render();
  return handle.snapshot();
},
```

Kiểm tra hợp lệ đứng trước phép gán nên lỗi không làm thay đổi mô hình hoặc DOM. Gọi bằng giá trị hiện tại vẫn render đồng nhất; không tăng count và không thêm listener. Khi inactive, render giữ `button.disabled = true`, còn snapshot phản ánh số mới. Khi active ở limit, `aria-disabled` thành true và guard trong `onRecord` vẫn chặn.

Đoạn kiểm tra tạm sau đặt **sau vòng khởi tạo**, trước phần cấu hình nút của trang. Chỉ chạy trên bản lab bình thường có A hợp lệ; đây là kiểm tra API ứng dụng, không chứng minh native DSD hay AT:

```javascript
if (firstHandle) {
  const old = firstHandle.snapshot();
  const zero = firstHandle.setCount(0);
  console.assert(zero.count === 0 && old.count === old.initial);
  const capped = firstHandle.setCount(old.limit);
  console.assert(capped.count === old.limit);
  const unchanged = firstHandle.setCount(old.limit);
  console.assert(unchanged.count === old.limit && unchanged !== capped);

  for (const invalid of [-1, old.limit + 1, 1.5, "2", NaN]) {
    const before = JSON.stringify(firstHandle.snapshot());
    let rejected = false;
    try {
      firstHandle.setCount(invalid);
    } catch (error) {
      rejected = error instanceof TypeError || error instanceof RangeError;
    }
    console.assert(rejected);
    console.assert(JSON.stringify(firstHandle.snapshot()) === before);
  }

  firstHandle.deactivate();
  firstHost.remove();
  const detached = firstHandle.setCount(1);
  console.assert(detached.count === 1 && !detached.active && !detached.connected);
  mountA.append(firstHost);
  firstHandle.activate();
  firstHandle.reset();
  refresh();
}
```

Lệnh không tự gọi notify vì tầng trang quyết định câu phản hồi theo tác vụ, ngôn ngữ và người nhận. Tích hợp thật cần gọi `refresh()` hoặc `notify(...)` từ controller của trang sau lệnh phù hợp; không công bố hai vùng live cho cùng thao tác. Đoạn thử kết thúc bằng reset để không làm thay đổi đầu vào của những thí nghiệm tiếp theo.

### Đáp án bài 5

Biên bản có thể dùng các cột sau; điền quan sát thật và không biến “kỳ vọng” thành dữ liệu đã đo:

| Ca | Dữ kiện và bước | Kỳ vọng | Ghi kết quả đúng phạm vi |
| --- | --- | --- | --- |
| Logic giới hạn | Fixture có root/schema hợp lệ, count sát limit; gọi handler có kiểm soát hai lần | Không vượt limit | Nếu chạy đúng, chỉ ghi PASS controller-mock; root do fixture cung cấp |
| Logic phiên bản | Fixture A phiên bản 2, B phiên bản 1; khởi tạo | A bị từ chối, B được nhận | Ghi số listener và handle thực quan sát trong harness |
| Native parser | Ghi browser/OS/phiên bản; mở tệp HTML mới | Root được tạo từ khai báo | NOT_RUN nếu chưa mở được browser; không dùng fixture thay kết quả |
| Bàn phím | Sau ba vòng tháo/gắn, dùng Tab/Shift+Tab/Enter/Space | Không mắc kẹt; một lần ghi nhận tăng một | Ghi đường đi và điểm focus thực, FAIL kèm bước nếu khác |
| AT nếu có | Ghi tổ hợp browser/AT, ghi nhận A | Có thông tin có ngữ cảnh | Ghi câu quan sát thực; NOT_RUN nếu chưa thử |

Bổ sung hash hoặc phiên bản tệp lab và trạng thái JS để người khác lặp lại. Một lượt chỉ xác nhận phạm vi đã chạy; nó không thay thế đánh giá các tiêu chí tiếp cận liên quan của sản phẩm. Cũng không suy ra đã giải phóng bộ nhớ chỉ vì listener được gỡ hoặc WeakMap được dùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có thể đọc được giao diện DSD khi JavaScript tắt mà nút ghi nhận vẫn không dùng được?
2. `host.shadowRoot === null` cho biết chắc chắn điều gì và không phân biệt được hai trường hợp nào?
3. Điều gì có thể xảy ra khi dùng `attachShadow` như getter trên declarative root cùng mode?
4. Vì sao script cuối trang của lab không có cùng giả định thời điểm với constructor hoặc connectedCallback của custom element?
5. Khi A bị tháo có quản lý, vì sao vẫn đặt lại count được nhưng không được coi mọi thao tác native đang sẵn sàng?
6. Một kiểm thử cấp sẵn root, gọi handler và nhận count đúng chứng minh được điều gì về DSD, bàn phím và AT?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Parser có thể tạo cấu trúc từ HTML mà không cần JavaScript ứng dụng. Listener và closure chưa tự xuất hiện, nên nút được khai báo disabled cho tới khi có controller nhận trách nhiệm; đây là bản đọc tĩnh, không phải tác vụ đầy đủ không JS.
2. Getter không cung cấp một root open cho bên gọi. Cả host không có root lẫn host có root closed đều có thể trả null; vì thế không dùng kết quả đó để suy ra host trống, phân quyền hay hỗ trợ DSD nói chung.
3. Thuật toán cho phép dùng lại declarative root có mode khớp nhưng xóa các node con rồi bỏ cờ declarative. Nhận root để giữ nội dung khác với tạo/nhận lại bằng attachShadow; lab không gọi phương thức đó trong đường enhancement.
4. Script nằm sau toàn bộ host và nội dung khai báo nên lab chọn một mốc sau khi các phần đó được phân tích. Custom element được định nghĩa sớm có thể có callback khi parser chưa đọc xong nội dung phía sau; cần một hợp đồng readiness khác, không sao chép giả định.
5. Count nằm trong closure của controller còn được trang giữ, và reset chỉ sửa mô hình rồi render trạng thái inactive. Không có kết nối tài liệu, listener đã gỡ và button vẫn disabled; khả năng đổi dữ liệu qua API không đồng nghĩa người dùng thao tác được trên giao diện đã tháo.
6. Nó chứng minh nhánh logic trong những dữ kiện harness cung cấp, ví dụ guard giới hạn và không nhân listener trong mô hình đó. Nó không chứng minh parser tạo root, slot/CSS được vẽ, Enter/Space kích hoạt đúng, hay AT đã thông báo; các lớp ấy cần ca native riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Tệp HTML cố định có host hợp lệ, một khai báo root cho mỗi host và mode theo hợp đồng.
- [ ] Ghi rõ parser của tài liệu tạo cấu trúc; không hứa mọi đường tạo template/fragment có cùng kết quả.
- [ ] Đường enhancement nhận root hiện có, không gọi attachShadow như getter hoặc dựng lại khi schema sai.
- [ ] Kiểm tra phiên bản, số lượng node và kiểu/miền dữ liệu trước khi bật hành vi.
- [ ] Nêu được đầu ra A 2/5, B 1/4 ban đầu và tính độc lập khi chỉ tăng A.
- [ ] Count có một nguồn state; văn bản hiển thị không được phân tích ngược làm dữ liệu đầu vào.
- [ ] Một controller quản lý một host; activation lặp không nhân listener.
- [ ] Tháo/gắn có quản lý giữ cùng host/root/node, gỡ listener trước tháo và kiểm tra cùng tài liệu khi kích hoạt.
- [ ] Guard giới hạn, reset khi tháo và đầu vào bị từ chối đều được đối chiếu mà không sửa dữ liệu lén.
- [ ] Bản không JS có nội dung có nghĩa và điều khiển chưa sẵn sàng không trông như tác vụ hoạt động.
- [ ] Kiểm tra riêng bàn phím/AT và thông báo có ngữ cảnh; không suy từ thuộc tính DOM hay mock.
- [ ] Biên bản ghi đúng phạm vi đã chạy; không dùng closed, DSD hay WeakMap để hứa bảo mật, WCAG hoặc không rò bộ nhớ.

## 10. Điều cần mang theo

DSD cho phép giao diện có cấu trúc ngay trong HTML. Phần tăng cường tốt không mặc định xóa nó để bắt đầu lại, mà nhận quyền quản lý trên một hợp đồng đã kiểm tra. Danh tính node, dữ liệu ban đầu, listener, thời điểm sẵn sàng và đường hạ cấp là những quyết định riêng cần được ghi rõ.

Đóng gói chỉ hữu ích khi bên dùng biết mình được dựa vào điều gì. Đừng biến `open` thành lời mời sửa mọi node và đừng biến `closed` thành một lời hứa bảo mật. Khi báo kết quả, tách điều kiểm thử ứng dụng đã chứng minh khỏi điều vẫn cần trình duyệt và công nghệ hỗ trợ xác nhận.

## Tài liệu tham khảo

- [WHATWG HTML: The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element): cú pháp và trạng thái của khai báo template/DSD.
- [WHATWG DOM: attachShadow](https://dom.spec.whatwg.org/#dom-element-attachshadow): điều kiện root đã tồn tại, mode và nhánh xóa nội dung declarative.
- [WHATWG HTML: Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html#parsing): phân biệt xử lý tài liệu với đường phân tích fragment.
- [WHATWG HTML: Custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): đối chiếu khi chuyển controller sang custom element.
- [MDN: template](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template): ví dụ DSD và tra cứu tương thích trước khi chọn tập browser mục tiêu.
- [CSS Shadow Module Level 1](https://drafts.csswg.org/css-shadow-1/): phạm vi CSS, host và các quan hệ ghép nội dung; đây là bản dự thảo kỹ thuật, không phải biên bản test browser.
- [WAI: Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) và [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): định hướng hành trình bàn phím và phản hồi trạng thái cần kiểm chứng.
