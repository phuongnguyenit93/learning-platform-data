# Tạo shadow root và lựa chọn chế độ open hoặc closed

> **Trọng tâm bài học:** Chọn chế độ shadow root theo đường truy cập và hợp đồng tích hợp, thay vì theo cảm giác “kín” hay “mở”. **Nguyên tắc cốt lõi:** Factory sở hữu việc tạo root một lần, giữ tham chiếu cần dùng và cung cấp API hành vi; `closed` không thay thế bảo mật, phân quyền hoặc kiểm thử trải nghiệm người dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt host, shadow root và nội dung mà trang truyền cho host.
- Tạo một root đúng một lần, lưu tham chiếu và thêm nội dung vào đúng cây.
- Giải thích chính xác điều `host.shadowRoot` cho biết và điều nó không cho biết.
- Chọn `open` hoặc `closed` theo nhu cầu tích hợp, kiểm thử và bảo trì.
- Cung cấp API công khai không phụ thuộc selector nội bộ.
- Lập ca kiểm tra riêng cho logic ứng dụng, DOM thực, bàn phím và công nghệ hỗ trợ.

Một thẻ bài học có nút riêng, số mục đã hoàn thành và màu nhấn riêng. Trang chứa thẻ cần đổi tiêu đề, đọc tiến độ và tạm gỡ thẻ khỏi màn hình. Trang không nhất thiết phải biết trong thẻ có bao nhiêu thẻ `p`, nút nằm sau tiêu đề hay trước kết quả.

Shadow DOM giúp tách cấu trúc nội bộ đó khỏi cây mà trang thường truy vấn. Tuy nhiên, quyết định dùng Shadow DOM và quyết định dùng `open` hay `closed` là hai việc khác nhau. Bài này đi từ việc tạo root đến một phòng thực hành ngoại tuyến có cả hai chế độ, sau đó dùng chính hợp đồng của ví dụ để chọn chế độ có chủ đích.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết cách tạo phần tử, thêm node, dùng sự kiện, hàm đóng kín biến và các điều khiển HTML gốc. Không cần framework hoặc máy chủ.

Phạm vi bài là root được tạo bằng JavaScript trên host mới. Ví dụ không gửi dữ liệu, không lưu vào trình duyệt, không tải tài nguyên ngoài và không đọc dữ liệu của người khác.

## 2. Ba đối tượng cần gọi đúng tên

Hãy hình dung một thẻ có vỏ ngoài và phần giao diện do thẻ quản lý:

| Đối tượng | Trách nhiệm trong bài | Ví dụ |
| --- | --- | --- |
| Host | Node mà trang đặt vào bố cục, gỡ ra hoặc gắn lại | Một `div.panel-host` |
| Shadow root | Gốc của cây nội bộ, gắn với một host | Giá trị trả về từ `attachShadow()` |
| Node nội bộ | Cấu trúc, điều khiển và thông báo do component sở hữu | Tiêu đề, nút ghi nhận, câu tiến độ |

Host vẫn là một phần tử của trang. Shadow root không phải một thẻ HTML được đặt làm con thông thường của host. Đừng mô tả nó như một `div` đặc biệt có thể chuyển qua host khác bằng `append()`.

Đoạn sau là ví dụ tối thiểu, dùng host mới do chính đoạn mã tạo:

```js
const host = document.createElement("div");
const root = host.attachShadow({ mode: "open" });
const message = document.createElement("p");

message.textContent = "Một mục luyện tập đã sẵn sàng.";
root.append(message);
document.body.append(host);

console.log(root.host === host);        // true
console.log(host.shadowRoot === root);  // true
```

Dòng quan trọng là `root.append(message)`, không phải `host.append(message)`. Trong thiết kế này, câu thông báo thuộc cây nội bộ.

Nếu sau đó trang thêm node trực tiếp vào host, node đó thuộc light DOM. Đó không phải thao tác bổ sung vào shadow root. Cách trình bày nội dung truyền vào qua `slot` là một hợp đồng khác. Phòng thực hành dưới đây không nhận light DOM; trang dùng phương thức công khai để truyền tiêu đề.

Không cần định nghĩa custom element mới để gọi `attachShadow()` trên một host phù hợp. Ngược lại, một custom element cũng không bắt buộc phải có shadow root. Trong bài, một hàm tạo trả về handle sẽ giúp quan sát quyết định `mode` mà không trộn thêm vòng đời đăng ký tên thẻ.

## 3. open và closed thay đổi đường truy cập nào?

Tóm tắt cơ chế cần nhớ: `attachShadow()` trả root; getter `shadowRoot` trả root ở chế độ `open`, nhưng trả `null` khi root là `closed` hoặc chưa có root. `mode` của root là thuộc tính chỉ đọc. [DOM Standard](https://dom.spec.whatwg.org/#dom-element-attachshadow)

| Câu hỏi thiết kế | open | closed |
| --- | --- | --- |
| Trang đọc root qua `host.shadowRoot`? | Có, khi host đã có root open | Getter trả `null` |
| Mã tạo root vẫn dùng tham chiếu nó đã lưu? | Có | Có |
| Component có thể công bố phương thức và dữ liệu? | Có | Có |
| Người dùng được thao tác với giao diện nội bộ? | Không bị tắt chỉ vì mode | Không bị tắt chỉ vì mode |
| Có tự tạo một API tốt không? | Không | Không |
| Có thay thế phân quyền hoặc nơi lưu bí mật không? | Không | Không |

`closed` không có nghĩa là “mã bên trong không được chạy” hoặc “không được render”. Trong phòng thực hành, cả hai thẻ đều có nút gốc để người dùng sử dụng. Hàm tạo giữ root trong biến cục bộ rồi chỉ trả về API được chọn.

Một giá trị `null` không phải bằng chứng rằng host còn trống. Vì vậy, không viết một trình khởi tạo chung với giả định: “nếu `shadowRoot` là `null` thì cứ gọi `attachShadow()`”. Thay vào đó, hãy xác định ai sở hữu việc tạo host và root. Trong bài này, mỗi lần gọi hàm tạo đều dùng một host mới; việc tạo root vì thế có một nơi chịu trách nhiệm rõ ràng.

### 3.1. Không dùng mode để hứa hẹn bảo mật

Dữ liệu mẫu chỉ là tiêu đề và số mục luyện tập. Không đặt mật khẩu, token, bí mật nghiệp vụ hoặc quyết định cấp quyền trong root rồi coi lựa chọn `closed` là biện pháp bảo vệ chúng.

Một hợp đồng “trang không được phụ thuộc node nội bộ” là quy tắc kiến trúc. Nó không phải cơ chế cô lập mã như một môi trường thực thi riêng. Việc bảo vệ dữ liệu và kiểm tra quyền cần được giải quyết ở đúng tầng của ứng dụng, không bằng cách chọn mode.

Bài này chỉ quan sát getter công khai trên các host do chính ví dụ tạo; không tìm cách vượt hợp đồng của root closed hoặc đọc nội bộ của component khác.

### 3.2. Không nhầm open với cam kết hỗ trợ mọi selector

Giả sử trang có thể đọc `host.shadowRoot` rồi tìm một nút. Điều đó chưa có nghĩa tác giả component đã cam kết giữ nguyên selector của nút qua mọi phiên bản.

Nếu trang cần đặt lại tiến độ, một hàm `reset()` có ý nghĩa hơn yêu cầu “tìm phần tử thứ ba rồi bấm nó”. Trong phòng thực hành, hai thẻ dùng cùng một tập phương thức. Lựa chọn mode không làm thay đổi nhiệm vụ của trang.

## 4. Chọn mode bằng câu hỏi tích hợp

Đối với một thư viện nội bộ mới, tôi thường bắt đầu bằng `open`: dễ xem trạng thái trong lúc phát triển, dễ gắn công cụ kiểm thử đang có và ít tạo chi phí bất ngờ cho nhóm tích hợp. Đây là lựa chọn thiết kế, không phải yêu cầu của chuẩn.

Chỉ chọn `closed` khi nhóm đã biết rõ lý do không cung cấp đường getter thông thường và chấp nhận duy trì công cụ chẩn đoán, API hành vi, tài liệu hỗ trợ tương ứng. “Trông kín hơn” không phải lý do đủ cụ thể.

| Hoàn cảnh giả định | Lựa chọn nên cân nhắc | Câu hỏi còn phải trả lời |
| --- | --- | --- |
| Component dùng trong một ứng dụng, nhóm thường xem DOM để chẩn đoán | open | Node nào là chi tiết có thể đổi? |
| Nhóm cần tích hợp công cụ đang yêu cầu root open | open hoặc thay công cụ trước | Đã kiểm tra công cụ thực tế chưa? |
| Thư viện chỉ hỗ trợ API hành vi, có đội bảo trì và chẩn đoán riêng | Có thể closed | Khi người dùng báo lỗi, thu được bằng chứng nào? |
| Thành phần không cần cấu trúc nội bộ riêng | Có thể chưa cần Shadow DOM | Tách CSS theo quy ước đã đủ chưa? |
| Cần giấu dữ liệu nhạy cảm khỏi mã của trang | Không giải quyết bằng mode | Nên bỏ dữ liệu đó khỏi giao diện hay xử lý ở tầng nào? |
| Cần chuyển giao diện từ open sang closed theo một nút cài đặt | Thiết kế lại vòng đời | Có cần host mới, di chuyển dữ liệu và giữ hành trình focus không? |

Đừng đổi mode như đổi một màu theme. Nếu yêu cầu thực sự thay đổi cách xây dựng component, hãy thiết kế quy trình tạo instance mới và truyền lại trạng thái công khai. Tính cả focus, listener của nơi tích hợp, node đã được tham chiếu và dữ liệu chưa được ghi nhận.

## 5. Ai tạo root, và tạo vào lúc nào?

Đối với host mới trong hàm tạo của bài, quy tắc đơn giản là: kiểm tra cấu hình trước, tạo host, gọi `attachShadow()` một lần, giữ tham chiếu và chỉ cập nhật các node đã tạo.

Nếu chuyển thiết kế này thành custom element, constructor cần tuân thủ hợp đồng của HTML. Có thể khởi tạo shadow root trong constructor, nhưng không dựa vào attribute hoặc light-DOM children đã có sẵn; phần việc có thể lặp khi kết nối cần được thiết kế riêng. [HTML Standard: constructor và reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

Không đặt một lời gọi tạo root mới trong mỗi lần render. Trong ví dụ, `render()` chỉ đổi chữ và trạng thái `disabled`, không dựng lại toàn bộ cây. Nhờ đó, một lần reset không thay nút đang tồn tại bằng một nút khác.

### 5.1. Host phù hợp và lỗi khởi tạo

Không phải mọi loại phần tử đều nhận shadow root. Ví dụ chủ động dùng `div`, là một host phù hợp, thay vì thử thêm root vào một `button` gốc. Host ngoài HTML namespace hoặc loại phần tử không được hỗ trợ sẽ không đi theo nhánh tạo thành công. Lần gọi lặp trên root được tạo bằng script cũng không phải cách thay mode. [DOM Standard: valid shadow host](https://dom.spec.whatwg.org/#valid-shadow-host-name)

Đừng bắt lỗi rồi bỏ qua. Nếu một component không thể khởi tạo, trang phải cho biết tính năng nào chưa sẵn sàng. Nút ngoài trang không nên trông như đã dùng được trong khi chỉ có nửa phòng thực hành được tạo.

Ví dụ dùng một `fieldset` vô hiệu hóa sẵn. Script chỉ bật nhóm điều khiển sau khi đã tạo và gắn cả hai panel thành công. Nếu khởi tạo thất bại, script dọn các host đang có và hiển thị thông báo chung, còn nguyên lỗi chi tiết trong console để người phát triển kiểm tra.

### 5.2. Ngoại lệ cần biết: root khai báo sẵn

HTML còn có Declarative Shadow DOM qua `template shadowrootmode`. Đây không phải tình huống của lab. Khi root được tạo khai báo sẵn, `attachShadow()` có nhánh tái sử dụng đặc biệt: cùng mode có thể làm rỗng nội dung root hiện có; khác mode bị từ chối. Vì thế không dùng “gọi thử lại” làm chiến lược hydration. [DOM Standard](https://dom.spec.whatwg.org/#dom-element-attachshadow), [HTML Standard: shadowrootmode](https://html.spec.whatwg.org/multipage/scripting.html#attr-template-shadowrootmode)

Nếu dự án có HTML dựng từ máy chủ, hãy thiết kế việc nhận root, giữ nội dung và gắn hành vi như một công việc riêng. Không chép hàm tạo trên host mới của bài vào một host do hệ thống khác đã dựng mà không sửa hợp đồng.

### 5.3. Luồng sở hữu từ khởi tạo đến cập nhật

Sơ đồ sau mô tả hợp đồng của factory trong lab, không thay thế thuật toán của trình duyệt. Hai nhánh mode khác nhau ở getter nhưng hội tụ về cùng cách quản lý hành vi:

```mermaid
flowchart TD
  A["Trang yêu cầu một panel mới"] --> B{"Mode và tiêu đề hợp lệ?"}
  B -->|"Không"| C["Từ chối trước khi tạo host"]
  B -->|"Có"| D["Tạo host mới do factory sở hữu"]
  D --> E["Gọi attachShadow một lần và lưu root"]
  E --> F{"Mode đã chọn?"}
  F -->|"open"| G["Getter trả root đã tạo"]
  F -->|"closed"| H["Getter trả null"]
  G --> I["Factory tiếp tục dùng tham chiếu của mình"]
  H --> I
  I --> J["Tạo UI rồi trả handle công khai"]
  J --> K{"Trang yêu cầu tác vụ nào?"}
  K -->|"Đổi tiêu đề hoặc reset"| L["Cập nhật trạng thái và node cũ"]
  K -->|"Đọc trạng thái"| M["Trả snapshot chỉ chứa giá trị"]
  K -->|"Tạm gỡ hoặc gắn lại"| N["Dùng đúng host và handle cũ"]
  L --> K
  M --> K
  N --> K
```

Các nhánh cập nhật không quay về bước tạo root. Nếu thay hợp đồng để nhận host từ bên ngoài hoặc nhận HTML dựng sẵn, phải thiết kế thêm bước nhận quyền sở hữu và xử lý nội dung có sẵn; không áp sơ đồ host mới một cách máy móc.

## 6. Ví dụ hoàn chỉnh: hai thẻ, cùng một API

### 6.1. Dữ kiện và kết quả cần đạt

Bạn xây một trang minh họa tiến độ cho bài “DOM cơ bản”. Có hai panel độc lập:

- Panel A tạo root `open`.
- Panel B tạo root `closed`.
- Mỗi panel nhận tối đa ba lần ghi nhận.
- Đổi tiêu đề áp dụng cho cả hai nhưng không đổi số mục đã ghi nhận.
- Đặt lại đưa số mục của cả hai về không.
- Tạm gỡ panel B rồi gắn lại phải giữ trạng thái của đúng instance đó.
- Trang đọc trạng thái qua API, không nhờ selector nội bộ.
- Một bảng chẩn đoán riêng cho thấy đường getter khác nhau.

Thông tin mode được giữ trong cấu hình của handle. Snapshot không chứa node hoặc root; nó chỉ có bốn giá trị đơn giản: `mode`, `title`, `completed`, `limit`.

Không có nội dung truyền qua slot trong lab. Không hỗ trợ thay root, sửa nội bộ từ ngoài, tiếp nhận host đã có root, chuyển host sang tài liệu khác hoặc khôi phục sau khi tải lại trang.

### 6.2. Bản chạy đầy đủ

Lưu toàn bộ khối sau vào một tệp HTML UTF-8, rồi mở bằng trình duyệt. Không cần mạng. Các kết quả phía dưới là kỳ vọng để bạn kiểm tra, không phải tuyên bố đã chạy thử trên mọi trình duyệt hoặc trình đọc màn hình.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn chế độ shadow root</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.55 system-ui, sans-serif;
      color: #162536;
      background: #f7fafc;
    }
    fieldset {
      display: grid;
      gap: 0.75rem;
      border: 1px solid #64748b;
      padding: 1rem;
    }
    label { font-weight: 600; }
    input { font: inherit; padding: 0.4rem; }
    button {
      font: inherit;
      padding: 0.55rem 0.85rem;
      border: 1px solid #8a4b13;
      border-radius: 0.35rem;
      color: #35200a;
      background: #ffedd5;
    }
    button:focus-visible, input:focus-visible {
      outline: 3px solid #6d28d9;
      outline-offset: 3px;
    }
    button:disabled { opacity: 0.65; }
    .actions { display: flex; gap: 0.6rem; flex-wrap: wrap; }
    .panels {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr));
      gap: 1rem;
      margin: 1rem 0;
    }
    .panel-host { --panel-accent: #115e59; }
    .inner-action {
      background: #fecaca !important;
    }
    pre {
      overflow: auto;
      white-space: pre-wrap;
      border: 1px solid #94a3b8;
      padding: 0.8rem;
      background: white;
    }
    [role="status"] { min-height: 1.6em; }
  </style>
</head>
<body>
  <h1>Hai chế độ, một hợp đồng hành vi</h1>
  <p>
    Đây là dữ liệu luyện tập giả. Mỗi thẻ ghi nhận tối đa ba mục.
    Mọi thay đổi mất khi tải lại trang.
  </p>

  <fieldset id="controls" disabled>
    <legend>Điều khiển công khai của trang</legend>
    <label for="lesson-title">Tiêu đề chung, từ 1 đến 80 ký tự sau khi bỏ khoảng trắng ở hai đầu</label>
    <input id="lesson-title" value="DOM cơ bản" autocomplete="off">
    <div class="actions">
      <button type="button" id="apply-title">Áp dụng tiêu đề</button>
      <button type="button" id="reset-all">Đặt lại cả hai</button>
      <button type="button" id="toggle-closed">Tạm gỡ thẻ closed</button>
      <button type="button" id="read-api">Đọc trạng thái qua API</button>
      <button type="button" id="inspect-roots">Kiểm tra đường getter</button>
    </div>
  </fieldset>

  <p id="page-status" role="status">Đang chuẩn bị ví dụ.</p>
  <div id="panels" class="panels"></div>

  <h2>Snapshot công khai</h2>
  <pre id="snapshot">Chưa đọc.</pre>

  <h2>Quan sát đường truy cập</h2>
  <p>Đây là chẩn đoán cho các host do trang này tạo, không phải API nghiệp vụ.</p>
  <pre id="diagnostics">Chưa kiểm tra.</pre>

  <script>
    "use strict";

    function normalizeTitle(value) {
      if (typeof value !== "string") {
        throw new TypeError("Tiêu đề phải là chuỗi.");
      }
      const title = value.trim();
      const count = Array.from(title).length;
      if (count < 1 || count > 80) {
        throw new RangeError("Nhập từ 1 đến 80 ký tự sau khi bỏ khoảng trắng ở hai đầu.");
      }
      return title;
    }

    function createStudyPanel(mode, initialTitle) {
      if (mode !== "open" && mode !== "closed") {
        throw new TypeError("Mode phải là open hoặc closed.");
      }
      let title = normalizeTitle(initialTitle);
      let completed = 0;
      const limit = 3;
      const host = document.createElement("div");
      host.className = "panel-host";

      // Chỉ một nơi tạo root, trên một host mới thuộc sở hữu của hàm.
      const root = host.attachShadow({ mode: mode });

      const style = document.createElement("style");
      style.textContent = [
        ":host { display: block; }",
        "section { border: 2px solid var(--panel-accent, #1d4ed8);",
        "  border-radius: .6rem; background: white; padding: 1rem; }",
        "h3 { margin: .3rem 0 .6rem; font-size: 1.2rem; }",
        ".mode { margin: 0; font-size: .9rem; }",
        "button { font: inherit; border: 1px solid #123767;",
        "  border-radius: .35rem; padding: .55rem .85rem;",
        "  color: white; background: #174b83; }",
        "button:focus-visible { outline: 3px solid #6d28d9;",
        "  outline-offset: 3px; }",
        "button:disabled { opacity: .65; }",
        "[role='status'] { min-height: 1.6em; }"
      ].join("\n");

      const section = document.createElement("section");
      const modeText = document.createElement("p");
      modeText.className = "mode";
      modeText.textContent = "Cấu hình root: " + mode;

      const heading = document.createElement("h3");
      const action = document.createElement("button");
      action.type = "button";
      action.className = "inner-action";

      const progress = document.createElement("p");
      // Trang bên ngoài là chủ sở hữu thông báo live; đây là câu hiển thị.
      progress.className = "progress";

      section.append(modeText, heading, action, progress);
      root.append(style, section);

      function getSnapshot() {
        return Object.freeze({
          mode: mode,
          title: title,
          completed: completed,
          limit: limit
        });
      }

      function render() {
        heading.textContent = title;
        action.textContent = "Ghi nhận một mục: " + title;
        action.disabled = completed >= limit;
        progress.textContent = title + ": đã ghi nhận " +
          completed + " / " + limit + " mục.";
      }

      function setTitle(value) {
        const next = normalizeTitle(value);
        title = next;
        render();
      }

      function reset() {
        completed = 0;
        render();
      }

      function recordOne() {
        if (completed >= limit) return;
        completed += 1;
        render();
        // Phát từ host. Trang không cần biết nút nội bộ nằm ở đâu.
        host.dispatchEvent(new CustomEvent("lesson-progress", {
          bubbles: true,
          detail: getSnapshot()
        }));
      }

      action.addEventListener("click", recordOne);
      render();

      // Không trả root hoặc node nội bộ. host là điểm đặt vào bố cục.
      return Object.freeze({
        host: host,
        getSnapshot: getSnapshot,
        setTitle: setTitle,
        reset: reset
      });
    }

    const controls = document.getElementById("controls");
    const titleInput = document.getElementById("lesson-title");
    const workspace = document.getElementById("panels");
    const pageStatus = document.getElementById("page-status");
    const snapshotBox = document.getElementById("snapshot");
    const diagnosticsBox = document.getElementById("diagnostics");
    const toggleButton = document.getElementById("toggle-closed");

    function showSnapshots(panels) {
      snapshotBox.textContent = JSON.stringify(
        panels.map(function (panel) { return panel.getSnapshot(); }),
        null,
        2
      );
    }

    function showRootDiagnostics(openPanel, closedPanel) {
      const openRoot = openPanel.host.shadowRoot;
      const rows = [
        "open.host.shadowRoot khác null: " + (openRoot !== null),
        "open getter tìm được nút trong root: " +
          Boolean(openRoot && openRoot.querySelector(".inner-action")),
        "closed.host.shadowRoot === null: " +
          (closedPanel.host.shadowRoot === null),
        "document tìm được .inner-action: " +
          document.querySelectorAll(".inner-action").length,
        "Thẻ closed đang nối với document: " + closedPanel.host.isConnected
      ];
      diagnosticsBox.textContent = rows.join("\n");
    }

    function start() {
      if (typeof Element.prototype.attachShadow !== "function") {
        pageStatus.textContent = "Môi trường này chưa có API cần cho ví dụ.";
        return;
      }

      let panels = [];
      try {
        const initialTitle = normalizeTitle(titleInput.value);
        const openPanel = createStudyPanel("open", initialTitle);
        panels.push(openPanel);
        const closedPanel = createStudyPanel("closed", initialTitle);
        panels.push(closedPanel);
        workspace.append(openPanel.host, closedPanel.host);

        document.getElementById("apply-title").addEventListener("click", function () {
          let next;
          try {
            // Chốt đầu vào một lần trước khi cập nhật bất kỳ panel nào.
            next = normalizeTitle(titleInput.value);
          } catch (error) {
            pageStatus.textContent = error.message;
            return;
          }
          panels.forEach(function (panel) { panel.setTitle(next); });
          showSnapshots(panels);
          pageStatus.textContent = "Đã đổi tiêu đề; số mục của từng thẻ được giữ.";
        });

        document.getElementById("reset-all").addEventListener("click", function () {
          panels.forEach(function (panel) { panel.reset(); });
          showSnapshots(panels);
          pageStatus.textContent = "Đã đặt lại số mục của cả hai thẻ.";
        });

        document.getElementById("read-api").addEventListener("click", function () {
          showSnapshots(panels);
          pageStatus.textContent = "Đã đọc hai snapshot qua API công khai.";
        });

        document.getElementById("inspect-roots").addEventListener("click", function () {
          showRootDiagnostics(openPanel, closedPanel);
          pageStatus.textContent = "Đã cập nhật quan sát getter và truy vấn.";
        });

        toggleButton.addEventListener("click", function () {
          if (closedPanel.host.parentNode === workspace) {
            closedPanel.host.remove();
            toggleButton.textContent = "Gắn lại thẻ closed";
            pageStatus.textContent = "Đã tạm gỡ thẻ closed; handle vẫn giữ instance.";
          } else {
            workspace.append(closedPanel.host);
            toggleButton.textContent = "Tạm gỡ thẻ closed";
            pageStatus.textContent = "Đã gắn lại đúng thẻ closed, không tạo root mới.";
          }
          showSnapshots(panels);
          showRootDiagnostics(openPanel, closedPanel);
        });

        workspace.addEventListener("lesson-progress", function (event) {
          const owner = panels.find(function (panel) {
            return panel.host === event.target;
          });
          if (!owner) return;
          // Đọc trạng thái từ handle mà trang đang sở hữu.
          const state = owner.getSnapshot();
          showSnapshots(panels);
          pageStatus.textContent = "Thẻ " + state.mode +
            " vừa ghi nhận; hiện có " + state.completed + " / " +
            state.limit + " mục.";
        });

        showSnapshots(panels);
        showRootDiagnostics(openPanel, closedPanel);
        controls.disabled = false;
        pageStatus.textContent = "Đã sẵn sàng hai thẻ. Hãy thao tác với từng thẻ.";
      } catch (error) {
        panels.forEach(function (panel) { panel.host.remove(); });
        panels = [];
        controls.disabled = true;
        pageStatus.textContent = "Không khởi tạo được ví dụ; xem console để chẩn đoán.";
        console.error(error);
      }
    }

    start();
  </script>
</body>
</html>
```

### 6.3. Vì sao dùng handle thay vì trả root?

Handle là một đối tượng nhỏ chứa host và ba hành vi. Trang có thể đổi tiêu đề, đặt lại và đọc trạng thái mà không cần biết root là open hay closed.

Nhờ cùng hợp đồng, một bài kiểm thử nghiệp vụ có thể chạy cho cả hai panel: tiêu đề đúng, số mục độc lập, đạt giới hạn thì dừng. Ca kiểm tra đường getter được đặt riêng vì nó kiểm tra một quyết định nền tảng khác.

`Object.freeze()` ở đây ngăn sửa trực tiếp các thuộc tính trên handle và snapshot. Snapshot chỉ chứa giá trị nguyên thủy nên không có cấu trúc lồng cần sao chép sâu. Không dùng việc đóng băng đó để suy ra component là một ranh giới bảo mật.

### 6.4. Vì sao không đọc mode từ thuộc tính của host?

Lab chọn mode trước khi tạo root, bằng đối số hàm. Hợp đồng không hỗ trợ đổi mode qua attribute. Như vậy, một thao tác đổi tiêu đề không vô tình trở thành yêu cầu phá rồi dựng lại component.

Trong một custom element thật, có thể đặt mode cố định theo loại component hoặc xây dựng cơ chế cấu hình trước khởi tạo. Điều quan trọng là phải tài liệu hóa thời điểm cấu hình có hiệu lực. Không nhận một attribute động rồi hứa rằng thay chữ sẽ đổi mode của root đã có.

### 6.5. Vì sao giữ lại các node khi render?

Mỗi panel tạo heading, nút và câu tiến độ một lần. Các lần render chỉ cập nhật nội dung. Trạng thái nguồn nằm trong `title` và `completed`, không được đọc ngược từ câu “đã ghi nhận…”.

Cách này làm các ca reset, đổi tiêu đề và tạm gỡ dễ giải thích. Nó cũng tránh tạo lại listener cho mỗi lần ghi nhận. Nếu thay cả cây mỗi lần bấm, ta phải giải quyết thêm node đang focus, tham chiếu cũ và listener gắn lặp, những vấn đề không cần thiết cho mục tiêu của lab.

### 6.6. Vì sao sự kiện phát từ host?

Trang quan tâm một thẻ vừa ghi nhận, không quan tâm cú click đã đi qua cây nội bộ thế nào. Trong ví dụ phẳng này, `lesson-progress` phát từ host và nổi bọt đến workspace; việc lắng nghe không cần đi vào root.

Trang là nơi thông báo tiến độ cho cả hai thẻ qua một vùng status. Câu tiến độ bên trong thẻ chỉ là văn bản hiển thị; lab không đặt live region thứ hai để đọc lặp cùng kết quả.

Sự kiện này là thông báo về thay đổi đã xong, không phải yêu cầu xin phép thay đổi. `setTitle()` và `reset()` do trang gọi không phát thông báo tiến độ giả làm thao tác của người dùng. Nếu sau này cần một giao thức đề xuất/hủy, đó là phần API phải thiết kế rõ, không thêm ngầm trong mode closed.

Nếu lồng toàn bộ lab trong một shadow tree khác và muốn sự kiện vượt tiếp qua ranh giới ngoài, phải xem lại hợp đồng sự kiện. Không suy từ ví dụ phẳng rằng mọi sự kiện luôn ra đến `document`.

### 6.7. Tạm gỡ khác với hủy vòng đời

Nút tạm gỡ vẫn giữ handle trong mảng `panels`. Khi gắn lại, trang dùng đúng host cũ; vì vậy số mục, root và listener của nó không cần tạo lại.

Đây không phải ví dụ quản lý timer, observer hoặc listener trên `window`. Nếu thêm các tài nguyên đó, phải có cách giải phóng phù hợp. Việc có shadow root không tự giải quyết vòng đời của tài nguyên bên ngoài.

Khi panel đã bị tạm gỡ, `getSnapshot()`, `setTitle()` và `reset()` vẫn làm việc theo hợp đồng của lab. Các node của nó còn tồn tại dù chưa được đặt trên trang. Giao diện chỉ trở lại khi host được gắn lại.

## 7. CSS được tách phạm vi, không bị niêm phong hoàn toàn

Lab cố tình có quy tắc ngoài trang cho `.inner-action` với màu đỏ và `!important`. Nút nội bộ có cùng tên lớp nhưng quy tắc ngoài không trở thành lệnh chọn xuyên cây. Trong stylesheet của root, `:host` là điểm chọn vỏ ngoài; các giá trị kế thừa và CSS custom properties vẫn là đường phối hợp cần thiết kế. [CSS Shadow Module](https://drafts.csswg.org/css-shadow-1/)

Trong lab, body cấp font, còn host nhận `--panel-accent`. Cây nội bộ dùng biến đó cho màu viền và đặt màu nền nút riêng. Việc hai thẻ có cùng kiểu không liên quan chúng là open hay closed; cùng một hàm đã tạo cùng cấu trúc và stylesheet cho cả hai.

Để tự đối chiếu:

1. Quan sát màu nút ngoài trang và nút trong thẻ.
2. Đổi giá trị `--panel-accent` trong stylesheet của trang rồi tải lại.
3. Xác nhận màu viền đổi ở cả hai thẻ.
4. Không kết luận rằng mọi thuộc tính, mọi selector hoặc mọi mức cascade đều bị chặn giống nhau.

Một design system nên công bố rõ những đường theme được hỗ trợ. Đừng để trang sửa node nội bộ chỉ vì chưa có một biến màu hoặc API cấu hình cần thiết. Mặt khác, đừng công bố hàng chục biến chỉ để khiến việc đổi bố cục sau này trở nên khó khăn.

Các chủ đề `::part`, slot styling, cascade chi tiết và stylesheet dùng chung cần bài riêng. Ở đây, mục tiêu là nhận ra mode không thay thế hợp đồng CSS.

## 8. Các quan sát dự kiến của lab

Mở trang mới, chưa bấm ghi nhận:

| Thao tác | Kỳ vọng cần quan sát | Điều chưa được chứng minh chỉ bằng kết quả đó |
| --- | --- | --- |
| Đọc snapshot | Hai bản ghi có mode khác, cùng tiêu đề và `completed: 0` | Nút có thể thao tác bằng bàn phím |
| Kiểm tra đường getter | open khác null; closed bằng null | Host closed không có root |
| Truy vấn từ document | Số `.inner-action` là 0 | Không có nút đang hiển thị |
| Bấm nút ở thẻ open một lần | Chỉ snapshot open có số 1 | Logic của panel closed có lỗi hay không |
| Bấm thẻ closed ba lần | Số closed dừng ở 3 và nút bị vô hiệu hóa | Trình đọc màn hình đã thông báo câu tiến độ |
| Đổi tiêu đề hợp lệ | Cả hai đổi chữ, số mục giữ nguyên | Đã xử lý mọi loại chuỗi của sản phẩm thật |
| Nhập toàn khoảng trắng | Trang báo lỗi; cả hai giữ tiêu đề cũ | Cần hay không cần chuyển focus trong sản phẩm khác |
| Tạm gỡ closed | Host rời workspace, snapshot vẫn đọc được | Tài nguyên ngoài node sẽ tự được dọn |
| Đặt lại khi closed đang bị gỡ | Snapshot closed về 0 | Người dùng đã nhận biết thay đổi bằng AT |
| Gắn lại closed | Đúng instance cũ xuất hiện với trạng thái hiện tại | Mọi chiến lược dựng lại host đều giữ trạng thái |

Kết quả chẩn đoán là ảnh chụp tại lúc bấm nút hoặc lúc khởi tạo. Không coi nội dung trong `pre` là bộ quan sát tự động đối với mọi thay đổi có thể xảy ra ngoài hợp đồng.

Đặc biệt, đừng dùng một lần đọc `shadowRoot === null` làm điều kiện để chấm “closed pass” cho một host chưa bao giờ khởi tạo. Lab có bằng chứng tách biệt: cấu hình đầu vào, factory đã trả handle, nút hiển thị theo ca thực và API có trạng thái. Trong kiểm thử, cần kiểm tra cả đường tạo thành công lẫn hành vi chứ không chỉ một getter.

## 9. Bàn phím, nội dung có nghĩa và khả năng hỗ trợ

Shadow DOM không tự mang lại tên, vai trò và hành vi bàn phím đúng. Lab dùng `button` thật, tên nút có tiêu đề, heading có chữ và trạng thái có câu rõ ràng; không biến `div` host thành một nút thứ hai.

Không thêm `tabindex="0"` cho host chỉ để có thể “Tab đến component”. Nếu host không có tác vụ riêng, điểm dừng thừa đó có thể làm hành trình dài hơn. Trước khi bổ sung hành vi focus, hãy viết ra người dùng cần thực hiện tác vụ nào.

Một lượt kiểm tra thủ công nên có các bước:

- Chỉ dùng Tab và Shift+Tab để đi qua nhóm điều khiển và hai nút nội bộ.
- Dùng phím kích hoạt của nút gốc để ghi nhận; kiểm tra số mục thay đổi ở đúng thẻ.
- Quan sát viền focus khi nút được dùng và khi nút trở thành disabled.
- Dùng nút tạm gỡ ở ngoài thẻ, rồi gắn lại; không tự chuyển focus vào thẻ chỉ vì nó xuất hiện lại.
- Kiểm tra zoom, tương phản và chữ dài trên cả hai panel.
- Với tổ hợp trình duyệt và trình đọc màn hình cần hỗ trợ, đọc tên nút, heading và câu tiến độ theo tác vụ.

Các mục trên là kế hoạch kiểm tra. Một mock gọi hàm `recordOne()` hoặc kiểm tra thuộc tính `disabled` không chứng minh focus thật, thứ tự Tab hoặc câu thông báo thực sự được AT đọc. Tên và hành vi điều khiển gốc vẫn cần được đối chiếu trên môi trường mục tiêu. [HTML Standard: buttons](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)

## 10. Kiểm thử theo lớp bằng chứng

### 10.1. Lớp hàm và trạng thái do ứng dụng sở hữu

Có thể kiểm tra `normalizeTitle()` với chuỗi hợp lệ, khoảng trắng, giá trị không phải chuỗi và chuỗi vượt giới hạn. Có thể kiểm tra đường gọi API bằng bộ node giả có `textContent`, `disabled` và `append()`.

Những kiểm tra này giúp tìm lỗi: tăng sai panel, reset nhầm biến, đổi tiêu đề trước khi xác nhận hợp lệ hoặc phát sự kiện sai lúc. Ghi rõ đó là kiểm tra logic của mã do bài viết tạo.

### 10.2. Lớp DOM và trình duyệt thật

Cần trình duyệt để xác nhận các điều thuộc nền tảng:

- Getter có hành vi đúng cho cả hai root đã tạo.
- Selector của trang và root hoạt động trong đúng phạm vi.
- Stylesheet có hiệu lực như mô tả.
- Gắn lại cùng host không làm mất cây nội bộ.
- Một thử nghiệm riêng trên host mới xử lý lỗi gọi tạo root lặp như dự kiến.

Không dùng mock do chính bạn viết về `attachShadow()` để kết luận chuẩn trình duyệt đã được kiểm thử. Nếu không có trình duyệt thực thi, đánh dấu các ca này là chưa chạy.

### 10.3. Lớp trải nghiệm bàn phím và AT

Ghi môi trường, phiên bản trình duyệt, hệ điều hành, tổ hợp AT, đầu vào, bước thao tác và điều quan sát được. Một câu “nhìn ổn” không thay cho đường đi của người dùng.

Nếu nội dung hiển thị đúng nhưng AT chưa được thử, kết luận đúng là “đã kiểm tra phần hiển thị trong môi trường này; chưa xác nhận phần AT”. Không nâng một kết quả logic thành chứng nhận khả năng tiếp cận.

### 10.4. Hồi quy hợp đồng công khai

Khi đổi cấu trúc bên trong thẻ, chạy lại các ca đọc snapshot, setTitle, reset và tạm gỡ/gắn lại. Các ca nghiệp vụ này nên dùng cùng API cho open lẫn closed.

Một kiểm thử mở root để kiểm tra cấu trúc vẫn có thể hữu ích cho tác giả component open, nhưng phải phân loại nó là kiểm thử nội bộ. Đừng để mọi kiểm thử của trang tích hợp phụ thuộc cấu trúc đó rồi nghĩ rằng component vẫn có thể tự do thay bố cục.

## Lỗi thường gặp và cách sửa

| Triệu chứng hoặc cách làm | Vấn đề cần xem | Hướng điều chỉnh trong phạm vi bài |
| --- | --- | --- |
| Getter trả null nên gọi tạo root lần nữa | Null không phân biệt closed với chưa có root | Dùng hợp đồng sở hữu host mới; không đoán từ getter |
| Đổi tiêu đề bằng cách dựng lại root | Render bị trộn với khởi tạo | Giữ root và node; chỉ cập nhật chữ |
| Nút panel closed không làm gì | Hàm xử lý tìm lại root qua getter | Dùng tham chiếu mà chính factory đã giữ |
| Truy vấn document không thấy nút nên báo component hỏng | Đang hỏi nhầm cây | Kiểm tra API hành vi và phạm vi truy vấn riêng |
| Gắn lại thẻ thì số mục về không | Tạo instance mới thay vì gắn host cũ | Giữ handle khi chỉ muốn tạm gỡ |
| Trang phải biết nhiều selector để reset | Thiếu API có nghĩa | Công bố phương thức reset theo hợp đồng |
| Chọn closed để giữ token | Nhầm đóng gói với bảo mật | Bỏ dữ liệu không nên có trên giao diện, xử lý quyền ở đúng tầng |
| Đặt root lên một loại host không phù hợp | Tạo host không có hợp đồng rõ | Chọn host được hỗ trợ, bắt và báo lỗi khởi tạo |
| Màu chữ vẫn chịu ảnh hưởng của trang | Nhầm scoped selector với chặn kế thừa | Quy định font, màu và biến theme có chủ đích |
| Tin rằng có shadow tree là nút dùng được bằng bàn phím | Chưa kiểm tra semantics và focus | Dùng điều khiển gốc, chạy tác vụ bàn phím |
| Thay mode bằng một attribute động | Hứa khả năng không có trong thiết kế | Chốt mode trước tạo hoặc xây quy trình host mới |
| Chép factory vào host SSR rồi mất nội dung | Bỏ qua root khai báo sẵn | Thiết kế nhánh hydration riêng, không gọi attach mù |

Một cách chẩn đoán hữu ích là hỏi theo thứ tự: cấu hình có hợp lệ không, factory có trả handle không, host có được gắn không, trạng thái công khai có đúng không, rồi mới xem cấu trúc và kiểu nội bộ theo quyền sở hữu. Cách này ít dẫn đến sửa nhầm mode để che một lỗi dữ liệu.

## Bài thực hành

Dùng một bản sao độc lập của lab và dữ liệu giả. Không cần truy cập root closed từ ngoài. Làm từng bài trên trạng thái khởi đầu được ghi rõ, không cộng dồn kết quả của bài trước.

### Bài 1. Chọn hợp đồng thay vì chọn cảm giác

Một nhóm muốn dùng thẻ trên ba trang. Trang A cần đọc tiến độ, trang B cần reset, trang C cần đổi tiêu đề. Nhóm đề xuất chỉ hỗ trợ open để cả ba trang tự tìm node.

Hãy viết lại hợp đồng với các phương thức tối thiểu và nêu mode bạn chọn lúc đầu. Đầu ra gồm một bảng ba tác vụ → API tương ứng, cách trang đặt host vào bố cục, và ít nhất hai chi tiết nội bộ không phải API ổn định. Giải thích vì sao lựa chọn mode không thay thế bảng hợp đồng đó.

### Bài 2. Kiểm tra đầu vào nguyên tử

Bắt đầu với hai panel mang tiêu đề `DOM cơ bản`; ghi nhận một mục ở open và hai mục ở closed. Dùng lần lượt các ứng viên độc lập: `"DOM nâng cao"`, `"  Sự kiện  "`, `"   "`, số `42` và `"a".repeat(81)`. Với mỗi ứng viên, khôi phục đúng trạng thái đầu bài trước khi thử.

Lập bảng tiêu đề hiệu lực hoặc lỗi dự kiến, rồi thử qua cùng đường xác nhận đầu vào mà nút Áp dụng dùng. Yêu cầu: một giá trị bị từ chối không đổi tiêu đề ở bất kỳ panel nào; mọi ca đều giữ số mục `1` và `2`. Thử thêm ranh giới 80 code point và nêu điều bảng kiểm tra này chưa xác nhận về hiển thị hay AT.

### Bài 3. Đặt lại một thẻ bằng API

Thêm một nút ngoài trang chỉ reset thẻ open. Đặt nút trong nhóm `controls` có sẵn và đăng ký handler sau khi hai panel được tạo thành công. Không truy vấn root trong handler.

Đầu vào kiểm tra: open có một mục, closed có hai mục. Đầu ra cần có mã nút, handler dùng handle, hai snapshot sau thao tác và câu phản hồi của trang. Closed phải giữ hai mục; thao tác API không được phát giả sự kiện ghi nhận do người dùng.

### Bài 4. Gỡ, sửa và gắn lại

Bắt đầu từ tiêu đề `DOM cơ bản`, ghi nhận một mục ở closed. Tạm gỡ thẻ closed, đổi tiêu đề chung thành `Sự kiện`, đọc snapshot rồi gắn lại.

Viết bảng bốn mốc: trước khi gỡ, sau khi gỡ, sau đổi tiêu đề lúc đang gỡ, sau gắn lại. Mỗi mốc ghi tiêu đề, số mục và trạng thái nối với document. Nêu tham chiếu nào cần giữ và vì sao không tạo lại root.

### Bài 5. Thiết kế bằng chứng cho một báo lỗi

Một người thử báo: “Thẻ closed bị mất vì document query không tìm thấy nút”. Viết lại thành hai ca kiểm tra độc lập: phạm vi truy vấn và hành vi người dùng.

Mỗi ca phải có môi trường cần ghi, trạng thái ban đầu, bước thực hiện, kỳ vọng và kết luận được phép đưa ra. Ca hành vi phải có hành trình bàn phím cụ thể; phần AT chưa chạy phải được ghi riêng. Không đi vào root closed từ ngoài và không ghi PASS cho một ca chỉ mới được thiết kế.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Nhu cầu của trang | Hợp đồng tối thiểu | Điều không cần biết |
| --- | --- | --- |
| A đọc tiến độ | `getSnapshot()` trả mode, title, completed, limit dưới dạng giá trị | Selector của câu tiến độ |
| B đặt lại | `reset()` đưa completed về 0 rồi cập nhật UI | Nút nào hoặc biến cục bộ nào thực hiện reset |
| C đổi tiêu đề | `setTitle(value)` xác nhận chuỗi theo cùng quy tắc | Vị trí heading hoặc tên lớp của heading |

Trang dùng `handle.host` để gắn/gỡ trong bố cục. Host là điểm tích hợp, còn số lượng thẻ `p`, tên lớp `.inner-action` và thứ tự node bên trong không phải hợp đồng ổn định. Snapshot của lab chỉ chứa giá trị nguyên thủy và được đóng băng; nơi gọi không nhận node hoặc root qua API này.

Có thể bắt đầu với open để thuận tiện chẩn đoán, như lựa chọn được nêu trong bài. Tuy nhiên, không buộc trang dùng getter để hoàn thành ba tác vụ. Closed cũng thực hiện được cùng API vì factory giữ root của chính nó. Ba tác vụ đều đã có trên handle; mode không tự sinh hoặc thay thế những phương thức đó.

### Đáp án bài 2

| Ứng viên | Kết quả theo hợp đồng | Tiêu đề của cả hai sau thao tác |
| --- | --- | --- |
| `"DOM nâng cao"` | Chấp nhận | `DOM nâng cao` |
| `"  Sự kiện  "` | Chấp nhận sau trim | `Sự kiện` |
| `"   "` | RangeError vì rỗng sau trim | Giữ `DOM cơ bản` |
| `42` | TypeError vì không phải chuỗi | Giữ `DOM cơ bản` |
| `"a".repeat(81)` | RangeError vì quá 80 code point | Giữ `DOM cơ bản` |
| `"a".repeat(80)` | Chấp nhận tại ranh giới | Chuỗi 80 chữ a |

Đối với số `42`, thử trực tiếp `normalizeTitle(42)` hoặc qua helper nhận giá trị thô; giá trị đọc từ `input.value` luôn là chuỗi, nên nhập hai chữ số vào ô không kiểm tra được nhánh TypeError. Chốt `next = normalizeTitle(candidate)` trước vòng lặp gọi `setTitle(next)`; khi xác nhận thất bại, không panel nào được cập nhật. Với hợp đồng hiện tại, hai setter chỉ xác nhận cùng chuỗi và cập nhật đồng bộ, không có nhánh tùy biến khác giữa hai panel.

Sau mọi ca, đối chiếu `completed` lần lượt là 1 và 2: đổi tiêu đề không được đặt lại tiến độ. Tính nguyên tử nêu ở đây áp dụng cho lỗi xác nhận đầu vào của lab, không phải cơ chế rollback chung nếu sau này setter có thêm tác dụng phụ có thể lỗi.

Lab đếm code point bằng `Array.from(title).length`, không đếm cụm ký tự người dùng cảm nhận. Bảng này kiểm tra hợp đồng dữ liệu; nó chưa xác nhận chữ dài hiển thị tốt, thứ tự Tab hoặc thông báo thực tế của AT.

### Đáp án bài 3

Thêm nút sau vào `div.actions` bên trong fieldset `controls`:

```html
<button type="button" id="reset-open">Đặt lại thẻ open</button>
```

Trong `start()`, sau khi đã có `openPanel`, `closedPanel` và mảng `panels`, đăng ký:

```js
document.getElementById("reset-open").addEventListener("click", function () {
  openPanel.reset();
  showSnapshots(panels);
  pageStatus.textContent = "Đã đặt lại thẻ open; thẻ closed giữ nguyên.";
});
```

Sau thao tác: snapshot open có `completed: 0`, closed có `completed: 2`; tiêu đề và limit không đổi. Nút ở trong fieldset nên chưa dùng được khi lab chưa khởi tạo xong. Handler gọi đúng handle, không tìm nút nội bộ và không gắn lại cây.

`reset()` của lab không phát `lesson-progress`; câu phản hồi ở đây do trang chịu trách nhiệm. Do đó người dùng nhận một thông báo đúng ý nghĩa đặt lại, không phải sự kiện giả rằng vừa ghi nhận một mục.

### Đáp án bài 4

| Mốc trong cùng hành trình | title của closed | completed | isConnected |
| --- | --- | --- | --- |
| Đã ghi nhận một mục, trước khi gỡ | DOM cơ bản | 1 | true |
| Vừa tạm gỡ | DOM cơ bản | 1 | false |
| Đã đổi tiêu đề khi đang gỡ | Sự kiện | 1 | false |
| Đã gắn lại đúng host | Sự kiện | 1 | true |

Mảng `panels` và biến `closedPanel` vẫn giữ handle, handle giữ host, các hàm tiếp tục giữ trạng thái và tham chiếu nội bộ cần thiết. `setTitle()` làm việc cả lúc host chưa được nối; gắn lại chỉ đưa đúng host ấy vào workspace, không gọi factory lần hai.

Nếu gọi factory mới để “gắn lại”, đó là instance mới với tiến độ ban đầu, không còn là tác vụ tạm gỡ của đề. Snapshot đúng chưa chứng minh giao diện đã hiện lại hay bàn phím dùng được; cần quan sát riêng trên trình duyệt. Lab cũng chưa minh họa tài nguyên ngoài node như timer cần cleanup.

### Đáp án bài 5

**Ca A — Phạm vi truy vấn.** Ghi phiên bản trình duyệt, hệ điều hành và bản tệp. Mở lab mới, đợi thông báo sẵn sàng, bấm Kiểm tra đường getter. Kỳ vọng trong đúng trang lab: document tìm `.inner-action` được 0; getter open cho root và tìm được nút trong cây đó; getter closed là null. Kết luận cho phép: các đường truy vấn đang được đối chiếu đúng phạm vi trên host đã khởi tạo, không phải “component closed biến mất”. Ca chưa chạy phải mang nhãn NOT_RUN; mock chỉ kiểm tra logic định dạng bảng chẩn đoán.

**Ca B — Hoàn thành tác vụ.** Mở lại lab mới và ghi môi trường bàn phím. Dùng Tab từ các điều khiển ngoài trang tới nút ghi nhận của thẻ closed, quan sát focus rồi kích hoạt bằng bàn phím theo hành vi nút gốc. Ngay sau kích hoạt, quan sát câu phản hồi nêu đúng thẻ closed. Sau đó dùng nút ngoài trang để đọc snapshot: closed dự kiến có 1, open có 0; lưu ý nút đọc snapshot sẽ thay câu status bằng thông báo đã đọc API. Thử tiếp đến giới hạn rồi dùng nút reset ngoài trang để có đường đi tiếp, ghi lại mọi điểm focus mất hoặc khó nhận biết. Kết luận chỉ cho hành trình và môi trường thật đã chạy.

Nếu chưa có tổ hợp trình đọc màn hình cần hỗ trợ, ghi AT=NOT_RUN, không suy câu thông báo thực tế từ DOM hoặc snapshot. Nếu có AT, ghi phiên bản, chế độ và điều thực sự nghe/đọc được theo cùng tác vụ. Query bằng 0 và việc người dùng có hoàn thành tác vụ là hai loại bằng chứng, không thay thế nhau.

</details>

## Câu hỏi tự kiểm tra

1. `host.shadowRoot === null` có đủ để khẳng định host chưa từng có shadow root không? Cần thêm hợp đồng gì trước khi khởi tạo?
2. Vì sao `host.append(message)` không thay cho `root.append(message)` khi message thuộc UI nội bộ? Nếu không có slot thì có được kết luận node light DOM đã bị xóa không?
3. Một lần render có nên gọi lại `attachShadow()` để đổi mode của root do script tạo không? Reset tiến độ cần thay đổi điều gì?
4. Hai panel closed và open có thể dùng chung `getSnapshot()`, `setTitle()`, `reset()` không? Vì sao điều đó không tạo ra một cam kết bảo mật?
5. Vì sao selector `.inner-action` ở ngoài không trực tiếp chọn nút trong root, nhưng đổi font hoặc biến theme trên host vẫn có thể ảnh hưởng giao diện?
6. Với root khai báo sẵn, vì sao một lời gọi `attachShadow()` cùng mode không phải phép kiểm tra vô hại rằng “root đã sẵn sàng”?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. **Không.** Getter còn trả null khi root là closed. Cần biết bên nào tạo host/root và host có được cam kết là mới hay không; lab tạo host mới trong factory nên không suy quyền tạo root từ null.
2. **Hai lệnh ghi vào hai cây khác nhau.** Append vào host thêm light-DOM child, không thêm node vào shadow root. Không được suy node bị xóa chỉ vì nó chưa được ghép vào phần hiển thị; quyền sở hữu DOM và cách trình bày là hai câu hỏi riêng.
3. **Không.** Root do script tạo không được thay bằng cách gọi lặp, và mode không phải thuộc tính cấu hình động để đổi khi render. Reset chỉ đổi completed về 0 rồi render node cũ; root, nút và listener được giữ.
4. **Có.** Factory giữ tham chiếu tạo root và biến trạng thái trong closure; nơi gọi chỉ cần API hành vi. Đó là quy ước đóng gói và tích hợp, không cấp quyền hay bảo vệ dữ liệu nhạy cảm trên giao diện.
5. **Phạm vi selector không đồng nhất với chặn kế thừa.** Cây nội bộ không phải nhánh con thông thường mà selector của trang chọn xuyên vào; font và custom properties được phối hợp qua quy tắc kế thừa/theme. Open và closed không phải hai mức chống CSS; vẫn phải kiểm tra kiểu cụ thể trên trình duyệt.
6. **Vì nhánh khai báo sẵn có tác dụng lên nội dung.** Trong điều kiện cùng mode, thuật toán có thể nhận lại root nhưng bỏ các con có sẵn; khác mode bị từ chối. Hydration cần hợp đồng riêng để giữ nội dung và gắn hành vi, không dùng lời gọi thử để thăm dò. Ngoại lệ này không nằm trong lab host mới.

</details>

## Checklist trước khi xuất bản

- [ ] Mode chỉ nhận `open` hoặc `closed`, tiêu đề được xác nhận trước khi tạo hoặc cập nhật panel.
- [ ] Có đúng một bên sở hữu khởi tạo root; không dùng getter null làm bằng chứng host mới.
- [ ] Root được tạo một lần trên host phù hợp, tham chiếu cần dùng được giữ; render không gọi lại attachShadow.
- [ ] API của trang nêu rõ host để bố cục, phương thức hành vi và snapshot chỉ có giá trị; selector nội bộ không bị hứa ngầm.
- [ ] Hai panel có trạng thái riêng; ghi nhận đến limit rồi dừng và không làm đổi panel kia.
- [ ] Ca tiêu đề hợp lệ, trim, rỗng, sai kiểu và quá giới hạn đều có đầu ra dự kiến; lỗi xác nhận không sửa một nửa cặp.
- [ ] Reset và đổi tiêu đề giữ đúng hợp đồng sự kiện, không giả thao tác ghi nhận của người dùng.
- [ ] Tạm gỡ/gắn lại dùng đúng host cũ; tài nguyên ngoài node nếu bổ sung đã có chủ sở hữu và cách dọn riêng.
- [ ] Đường getter open/closed và query document được kiểm tra như chẩn đoán, tách khỏi kết quả tác vụ của người dùng.
- [ ] CSS theme, kế thừa và selector được đối chiếu theo thuộc tính cụ thể; mode không được mô tả như ranh giới bảo mật hoặc khóa CSS.
- [ ] Nút giữ HTML gốc, focus nhìn thấy và đường thao tác được thử trên môi trường mục tiêu; chỉ một nơi phát thông báo tiến độ.
- [ ] Báo cáo tách logic/mock, DOM/CSS thật, bàn phím và AT; ca chưa chạy không ghi PASS và không suy chứng nhận khả năng tiếp cận.

## 11. Điều cần giữ lại

Chọn `open` hoặc `closed` là quyết định về đường truy cập thông thường và chi phí tích hợp, không phải cách giấu dữ liệu hay cấp quyền. Giá trị nhất của lab không nằm ở dòng mode; nó nằm ở quyền sở hữu rõ ràng: factory tạo root một lần, component quản lý trạng thái và node của mình, trang làm việc qua một API nhỏ.

Khi người dùng vẫn hoàn thành cùng tác vụ ở cả hai panel, bạn có thể thảo luận mode mà không đánh đổi ngầm tính năng. Khi kết quả chưa được kiểm tra trên trình duyệt, bàn phím hoặc AT, hãy nói đúng phần còn thiếu.

## Tài liệu tham khảo

- [WHATWG DOM: attachShadow và getter shadowRoot](https://dom.spec.whatwg.org/#dom-element-attachshadow): đối chiếu hợp đồng tạo root, lỗi và ngoại lệ của root khai báo sẵn.
- [WHATWG DOM: ShadowRoot](https://dom.spec.whatwg.org/#interface-shadowroot): đối chiếu các thuộc tính như mode và host.
- [WHATWG HTML: constructor và reactions của custom element](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): dùng khi chuyển factory thành một phần tử tùy chỉnh.
- [WHATWG HTML: shadowrootmode](https://html.spec.whatwg.org/multipage/scripting.html#attr-template-shadowrootmode): tìm hiểu nhánh khai báo sẵn trước khi thiết kế hydration.
- [CSS Shadow Module Level 1 — Editor’s Draft](https://drafts.csswg.org/css-shadow-1/): tra phạm vi selector, host và phối hợp CSS; không suy hỗ trợ đồng đều cho mọi tính năng chỉ từ một bản đặc tả.
- [WHATWG HTML: button](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element): đối chiếu điều khiển gốc thay vì tự tạo hành vi nút cho host.
