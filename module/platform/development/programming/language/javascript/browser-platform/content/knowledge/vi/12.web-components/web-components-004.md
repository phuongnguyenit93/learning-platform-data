# connectedCallback, disconnectedCallback và adoptedCallback

> **Trọng tâm bài học:** Quản lý tài nguyên theo từng phiên kết nối, trong khi giữ riêng dữ liệu sống cùng instance. **Nguyên tắc cốt lõi:** Mỗi phiên chỉ mở một lần, được thu hồi bằng đúng document/window đã cấp phát và không cho callback cũ cập nhật phiên mới.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt việc tạo đối tượng, kết nối với tài liệu và thay đổi tài liệu sở hữu.
- Viết `connectedCallback()` có thể chạy nhiều lần mà không nhân tài nguyên.
- Viết `disconnectedCallback()` giải phóng đúng thứ component đã cấp phát.
- Dùng `adoptedCallback(oldDocument, newDocument)` để xử lý việc đổi tài liệu mà không coi đó là một lần tạo lại.
- Giữ trạng thái nghiệp vụ qua lần tháo/gắn, đồng thời chặn callback cũ cập nhật phiên mới.
- Thiết kế phép kiểm tra cho từng chuyển trạng thái thay vì chỉ nhìn ảnh giao diện cuối cùng.

Một custom element không chỉ có hai trạng thái “chưa tạo” và “đã tạo”. Cùng một đối tượng có thể được gắn vào trang, tháo ra, gắn lại, đổi vị trí hoặc chuyển sang một tài liệu khác. Nếu mỗi lần gắn lại đều mở thêm timer và đăng ký listener mới, lỗi thường xuất hiện sau vài lần điều hướng chứ không xuất hiện ở lần chạy đầu.

Bài này dùng một thẻ quan sát vòng đời chạy hoàn toàn ngoại tuyến. Thẻ giữ bộ đếm trên chính instance, nhưng chỉ sở hữu timer và listener của tài liệu trong từng phiên kết nối. Mục đích là làm rõ việc gì tồn tại cùng đối tượng, việc gì phải dừng khi rời tài liệu và việc gì cần lấy lại khi `ownerDocument` thay đổi.

## 1. Kiến thức đầu vào

Bạn cần biết class kế thừa `HTMLElement`, `customElements.define()`, thao tác `append()`/`remove()`, event listener và timer. Chưa cần framework, máy chủ hay thư viện quản lý trạng thái.

## 2. Đặt tên đúng cho ba loại vòng đời

### 2.1. Vòng đời của đối tượng khác vòng đời kết nối

`constructor()` chuẩn bị instance. `connectedCallback()` phản ứng với việc kết nối vào tài liệu. `disconnectedCallback()` phản ứng với việc mất kết nối. `adoptedCallback()` liên quan đến thay đổi tài liệu sở hữu. Không dùng số lần gọi constructor để suy ra số lần kết nối. [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements)

Trong mô hình của bài:

| Lớp trạng thái | Ví dụ | Chính sách của demo |
| --- | --- | --- |
| Thuộc instance | mã instance, tổng số nhịp đã xử lý, shadow tree | Giữ qua lần tháo/gắn cùng đối tượng |
| Thuộc phiên kết nối | timer, listener resize, listener visibilitychange | Kết thúc khi disconnect; tạo lại khi connect |
| Thuộc môi trường hiện tại | document, window, trạng thái hiển thị tài liệu | Đọc từ tài liệu đang sở hữu |
| Thuộc ứng dụng chứa | các nút điều khiển, nhật ký bài thực hành | Ứng dụng tự quản lý, không giả làm tài nguyên của thẻ |

Đây là **quyết định thiết kế của ví dụ**, không phải quy tắc bắt buộc mọi custom element phải có timer hoặc giữ mọi dữ liệu mãi mãi.

### 2.2. Những chuỗi cần dự đoán

Với một custom element đã được định nghĩa, trong luồng đơn giản không có callback khác chen vào để sửa cây:

| Hành động | Điều cần dự kiến |
| --- | --- |
| Tạo bằng `document.createElement()` nhưng chưa gắn | Có instance; chưa có phiên kết nối |
| Gắn vào vùng đã nằm trong tài liệu | `connectedCallback()` |
| Gọi `remove()` trên thẻ đang kết nối | `disconnectedCallback()` |
| Gắn lại chính đối tượng vừa tháo | `connectedCallback()` lần nữa, không tạo lại đối tượng |
| Chuyển giữa hai vùng bằng `append()` thông thường | Có thể có cặp disconnect/connect; đừng thiết kế theo giả định “chỉ connect một lần” |
| Nhận sang document khác bằng `adoptNode()` | Đổi tài liệu sở hữu; nếu đang gắn thì bị tháo trước |
| Chèn thẻ đã được nhận vào document mới | Có phiên kết nối mới với môi trường mới |

Bảng là hướng đọc hành vi trong các thao tác của bài. Nó không hứa một thứ tự tổng quát giữa mọi custom element trong trang hoặc giữa mọi tác vụ bất đồng bộ.

HTML Standard có cơ chế phản ứng custom element riêng. Một phản ứng connect đã được xếp hàng có thể chạy khi phần tử không còn kết nối. Vì vậy kiểm tra trạng thái hiện tại trước khi khởi động tài nguyên vẫn cần thiết. Với thao tác di chuyển bảo toàn trạng thái qua `moveBefore()`, `connectedMoveCallback()` là cơ chế riêng; bài này cố ý dùng `append()`, không dựa vào tối ưu đó. [WHATWG: Requirements and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

## 3. connectedCallback: mở một phiên, không khởi tạo lại cuộc đời

### 3.1. Tách cấu trúc tĩnh khỏi tài nguyên bên ngoài

Constructor có thể thiết lập field và shadow root. Đừng đưa toàn bộ công việc phụ thuộc trang vào constructor. Cũng đừng đọc light-DOM children hoặc giả định attributes từ HTML đã sẵn sàng tại đây. [WHATWG: Custom element constructors](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

Trong demo:

- Shadow tree được tạo một lần trong constructor.
- Tổng số nhịp là dữ liệu của instance, không bị đưa về 0 khi reconnect.
- Timer chỉ được tạo khi đã có document cùng window phù hợp.
- Các listener bên ngoài được đăng ký trong cùng một phiên với timer.

Nếu cần đọc các phần tử con do parser tạo, phải có hợp đồng khởi tạo phù hợp. Được connect không đồng nghĩa tất cả nội dung con mà ứng dụng sẽ cung cấp đã có mặt.

### 3.2. Kiểm tra điều kiện rồi mới cấp phát

Mẫu tư duy cho `connectedCallback()` là:

1. Phần tử hiện tại còn kết nối không?
2. `ownerDocument` hiện tại là tài liệu nào?
3. Tài liệu ấy có `defaultView` để cung cấp API cửa sổ không?
4. Đã có phiên đúng tài liệu đó chưa?
5. Nếu chưa, đóng phiên cũ còn sót và mở đúng một phiên mới.

`isConnected` cho biết liên hệ với document qua cây, không xác nhận phần tử đang nhìn thấy trên màn hình. Một thẻ nằm trong vùng bị ẩn vẫn có thể kết nối. [MDN: Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected)

Kiểm tra phiên hiện tại giúp hàm mở phiên có tính lặp an toàn: gọi lại trong cùng trạng thái không làm số timer tăng từ một thành hai. Nhưng tính lặp an toàn không phải là “gắn cờ đã chạy một lần rồi bỏ qua mọi lần sau”. Cờ vĩnh viễn sẽ làm lần reconnect không khởi động lại được.

### 3.3. Sơ đồ quyền sở hữu phiên

Sơ đồ mô tả **chính sách logic của demo**, không phải bảo đảm thứ tự callback toàn cục của trình duyệt. Đường connect luôn đọc lại trạng thái; đường disconnect/adopt chỉ kết thúc tài nguyên, không tự mở phiên mới.

```mermaid
flowchart TD
  A["connectedCallback"] --> B{"Hiện còn kết nối?"}
  B -->|"Không"| C["Không mở tài nguyên"]
  B -->|"Có"| D["Đọc ownerDocument và defaultView"]
  D --> E{"Đã có phiên đúng document và window?"}
  E -->|"Có"| F["Giữ nguyên một phiên"]
  E -->|"Chưa"| G["Thu hồi phiên cũ còn sót"]
  G --> H{"Có defaultView?"}
  H -->|"Không"| I["Hiển thị lý do, không mở timer"]
  H -->|"Có"| J["Mở một timer và hai listener"]
  J --> K["Callback timer giữ identity phiên"]
  K --> L{"Còn quyền, còn kết nối và đúng document?"}
  L -->|"Có"| M["Tăng bộ đếm và render"]
  L -->|"Không"| N["Bỏ cập nhật lỗi thời"]
  O["disconnectedCallback hoặc adoptedCallback"] --> P["Đặt phiên null rồi dọn bằng target cũ"]
  P --> Q["Giữ dữ liệu instance, chờ connect phù hợp"]
```

## 4. disconnectedCallback: giải phóng quyền sở hữu, không xóa mọi dữ liệu

Một lần tháo khỏi tài liệu không phải tín hiệu chắc chắn rằng đối tượng sắp bị thu gom bộ nhớ. Ứng dụng có thể vẫn giữ biến trỏ tới thẻ để gắn lại.

Với demo này, hàm kết thúc phiên làm ba việc:

- Đặt phiên hiện tại về `null` trước, thu hồi quyền cập nhật của callback cũ.
- Hủy timer bằng window đã tạo ra timer đó.
- Gỡ listener trên đúng target bằng đúng tham chiếu hàm đã đăng ký.

Listener không bị gỡ chỉ vì bạn tạo ra một arrow function mới có nội dung giống hàm cũ. Cần giữ lại đúng hàm, cùng kiểu sự kiện và giá trị capture tương ứng. [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)

Không cần xóa shadow tree mỗi lần disconnect. Làm vậy thường trộn việc kết thúc tài nguyên bên ngoài với việc phá hủy trạng thái hiển thị của instance.

### 4.1. Vì sao vẫn có kiểm tra quyền trong timer?

Hủy timer là bước giải phóng tài nguyên. Kiểm tra phiên là bước bảo vệ tính đúng của kết quả. Hai việc bổ sung cho nhau.

Callback giữ một biến `session` riêng. Trước khi tăng bộ đếm, nó kiểm tra:

```js
if (
  this._session !== session ||
  !this.isConnected ||
  this.ownerDocument !== session.doc
) {
  return;
}
```

Nếu kết quả từ phiên cũ đến muộn, nó không còn quyền làm thay đổi trạng thái. So sánh chính đối tượng phiên tránh trường hợp một lần reconnect vào cùng document khiến kiểm tra document đơn thuần vẫn vượt qua.

Đây cũng là cách suy nghĩ hữu ích cho công việc bất đồng bộ dài hơn. Dừng yêu cầu và bỏ qua kết quả lỗi thời là hai trách nhiệm khác nhau. Bài thực hành không gửi yêu cầu mạng.

### 4.2. Không đồng nhất disconnect với sự kiện rời trang

Đừng dựa vào `disconnectedCallback()` như một cơ chế lưu dữ liệu cuối cùng khi người dùng đóng tab hoặc tiến trình bị dừng. Bài này giải quyết việc thao tác cây DOM trong lúc ứng dụng chạy. Dữ liệu quan trọng cần chiến lược lưu riêng, không chờ một callback “chắc chắn sẽ chạy vào phút cuối”.

## 5. adoptedCallback: tài liệu mới không phải đối tượng mới

Chữ “adopt” trong DOM nghĩa là nhận một node vào document khác. `adoptNode()` chuyển chính node, không sao chép nó, và không tự chèn node vào vị trí đích. [MDN: Document.adoptNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/adoptNode)

Thuật toán DOM tháo node khỏi cha cũ nếu cần, cập nhật tài liệu sở hữu khi document khác nhau và xếp phản ứng adopted cho custom element. [WHATWG DOM: Adopting a node](https://dom.spec.whatwg.org/#concept-node-adopt)

Điều đó dẫn tới các lựa chọn của demo:

- Giữ nguyên mã instance và bộ đếm đã có.
- Kết thúc tài nguyên gắn với tài liệu cũ, kể cả khi disconnect đã dọn trước đó.
- Không mở timer chỉ vì đã adopted.
- Chờ một lần connect hợp lệ để lấy tài nguyên của document mới.

`ownerDocument` của một node không phải biến `document` toàn cục mà đoạn script được viết trong đó. Sau khi chuyển tài liệu, hai giá trị có thể khác nhau. [MDN: Node.ownerDocument](https://developer.mozilla.org/en-US/docs/Web/API/Node/ownerDocument)

`defaultView` trả về window gắn với document, hoặc `null` nếu không có. Bởi vậy một tài liệu tạo ra để xử lý nội dung không nhất thiết có môi trường cửa sổ để chạy giao diện như trang đang mở. [MDN: Document.defaultView](https://developer.mozilla.org/en-US/docs/Web/API/Document/defaultView)

Ví dụ chỉ thao tác với iframe do chính trang tạo, có nội dung `srcdoc` cố định và cùng nguồn. Không cần, và cũng không được suy ra, quyền đọc tài liệu khác nguồn. Việc adopt không phải một cách vượt giới hạn truy cập.

## 6. Ví dụ hoàn chỉnh: một instance, nhiều lần kết nối

### 6.1. Tình huống và giới hạn

**Đầu vào cụ thể:** một object `probe` được tạo ở trang chính; hai vùng A/B đã có trong DOM; bộ đếm khởi đầu bằng 0; iframe có `srcdoc` cố định, không tải tài nguyên ngoài. Các nút gửi yêu cầu tới đúng object đó, không tạo object mới cho mỗi lần gắn.

**Đầu ra cần nghiệm thu:** một tệp HTML hoàn chỉnh bên dưới, một thẻ giữ nguyên mã instance và tổng nhịp hợp lệ, cùng nhật ký giúp đối chiếu thao tác. Khi đã gắn và có window, chỉ có một bộ tài nguyên của phiên; khi tháo hoặc chỉ adopt mà chưa chèn, bộ tài nguyên đó phải được thu hồi. Tốc độ tăng nhịp không phải tiêu chí thời gian chính xác.

Ứng dụng thử một thẻ quan sát vòng đời:

- Thẻ đếm số lần callback timer thực sự được phép xử lý.
- Có hai vùng A/B trong trang chính.
- Có một iframe nội bộ để thử nhận/chèn thẻ sang document khác.
- Có thể tháo thẻ, gắn lại, chuyển A/B, chỉ adopt, chèn vào iframe và đưa về.
- Nhật ký giữ tối đa 60 dòng gần nhất để tránh tăng DOM vô hạn.

Đây không phải đồng hồ chính xác. Timer có thể bị trì hoãn, đặc biệt khi tab hoặc iframe không được ưu tiên. Không dùng số nhịp để đo thời gian học hay tính tiền. [MDN: Window.setInterval()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval)

Phần hiển thị của thẻ không phải live region: không tự đọc lên mỗi nhịp. Chỉ thông báo hành động do người dùng bấm mới dùng `role="status"` ở trang chứa. Thẻ cũng không tự chuyển focus sau khi di chuyển.

Lưu toàn bộ mã sau thành một file HTML rồi mở trong trình duyệt có hỗ trợ Custom Elements và Shadow DOM. Không có tải thư viện, tài khoản, mạng, dữ liệu cá nhân hoặc thao tác lưu trữ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử vòng đời custom element</title>
  <style>
    body { font: 1rem/1.5 system-ui; max-width: 68rem; margin: 2rem auto; padding: 0 1rem; }
    button { font: inherit; margin: .25rem; padding: .45rem .7rem; }
    button:focus-visible { outline: 3px solid #7047c2; outline-offset: 3px; }
    .regions { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: 1rem; }
    section { border: 1px solid #777; padding: 1rem; min-height: 7rem; }
    iframe { width: 100%; min-height: 15rem; border: 1px solid #777; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #eee; color: #111; }
  </style>
</head>
<body>
  <h1>Quan sát ba callback vòng đời</h1>
  <p>Mọi thao tác chỉ tác động tới một thẻ minh họa trong trang này.</p>
  <div role="group" aria-label="Điều khiển bài thực hành">
    <button id="detach" type="button">Tháo thẻ</button>
    <button id="mount" type="button">Gắn về A</button>
    <button id="move" type="button">Đổi A/B bằng append</button>
    <button id="adopt" type="button" disabled>Chỉ adopt sang iframe</button>
    <button id="insert-frame" type="button" disabled>Chèn vào iframe</button>
    <button id="return" type="button">Đưa về trang chính</button>
    <button id="clear-log" type="button">Xóa nhật ký</button>
  </div>
  <p id="action-status" role="status">Đang chuẩn bị iframe nội bộ.</p>
  <div class="regions">
    <section aria-labelledby="title-a">
      <h2 id="title-a">Vùng A</h2>
      <div id="region-a"></div>
    </section>
    <section aria-labelledby="title-b">
      <h2 id="title-b">Vùng B</h2>
      <div id="region-b"></div>
    </section>
  </div>
  <h2>Tài liệu trong iframe</h2>
  <div id="frame-slot"></div>
  <h2>Nhật ký để đọc thủ công</h2>
  <pre id="log"></pre>

  <script>
    let nextInstanceId = 0;

    class LifecycleProbe extends HTMLElement {
      constructor() {
        super();
        this._id = ++nextInstanceId;
        this._ticks = 0;
        this._session = null;
        this.report = () => {};

        const root = this.attachShadow({ mode: "open" });
        const doc = this.ownerDocument;
        const style = doc.createElement("style");
        style.textContent =
          ":host{display:block;border:2px solid #246;padding:.8rem;background:#f4f8fc;color:#123}" +
          "h3{margin:.1rem 0 .5rem}p{margin:.4rem 0;overflow-wrap:anywhere}";
        const heading = doc.createElement("h3");
        heading.textContent = "Thẻ quan sát vòng đời";
        this._readout = doc.createElement("p");
        this._context = doc.createElement("p");
        root.append(style, heading, this._readout, this._context);
        this._readout.textContent = "Instance " + this._id + ": chưa có phiên.";
        this._context.textContent = "Chờ kết nối.";
      }

      connectedCallback() {
        if (!this.isConnected) {
          this.report("connect được gọi nhưng thẻ hiện không còn kết nối");
          return;
        }
        this._start();
        this.report("connected | " + this._describe());
      }

      disconnectedCallback() {
        this._stop();
        this._render("đã kết thúc phiên kết nối");
        this.report("disconnected | " + this._describe());
      }

      adoptedCallback(oldDocument, newDocument) {
        this._stop();
        this._render("đã đổi document, chưa tự mở phiên");
        this.report(
          "adopted | " + oldDocument.title + " -> " + newDocument.title +
          " | " + this._describe()
        );
      }

      _start() {
        const doc = this.ownerDocument;
        const view = doc.defaultView;
        if (
          this._session &&
          this._session.doc === doc &&
          this._session.view === view
        ) {
          return;
        }

        this._stop();
        if (!view) {
          this._render("document không có defaultView");
          return;
        }

        const session = {
          doc,
          view,
          timer: null,
          onResize: null,
          onVisibility: null
        };
        this._session = session;

        const stillOwnsSession = () =>
          this._session === session &&
          this.isConnected &&
          this.ownerDocument === doc;

        session.onResize = () => {
          if (stillOwnsSession()) this._render("resize của window hiện tại");
        };
        session.onVisibility = () => {
          if (stillOwnsSession()) this._render("visibility của document hiện tại");
        };

        view.addEventListener("resize", session.onResize);
        doc.addEventListener("visibilitychange", session.onVisibility);
        session.timer = view.setInterval(() => {
          if (!stillOwnsSession()) return;
          this._ticks += 1;
          this._render("nhịp timer hợp lệ");
        }, 1000);
        this._render("đã mở một phiên");
      }

      _stop() {
        const session = this._session;
        this._session = null;
        if (!session) return;

        if (session.timer !== null) {
          session.view.clearInterval(session.timer);
        }
        session.view.removeEventListener("resize", session.onResize);
        session.doc.removeEventListener("visibilitychange", session.onVisibility);
      }

      _describe() {
        return (
          "instance=" + this._id +
          "; connected=" + this.isConnected +
          "; doc=" + this.ownerDocument.title +
          "; session=" + Boolean(this._session)
        );
      }

      _render(reason) {
        const doc = this.ownerDocument;
        this._readout.textContent =
          "Instance " + this._id + "; số nhịp đã xử lý: " + this._ticks +
          "; phiên đang mở: " + Boolean(this._session) + ".";
        this._context.textContent =
          "Document: " + doc.title +
          "; visibility: " + doc.visibilityState +
          "; cập nhật vì: " + reason + ".";
      }
    }

    customElements.define("lifecycle-probe", LifecycleProbe);

    const regionA = document.getElementById("region-a");
    const regionB = document.getElementById("region-b");
    const status = document.getElementById("action-status");
    const log = document.getElementById("log");
    const adoptButton = document.getElementById("adopt");
    const insertButton = document.getElementById("insert-frame");
    const lines = [];
    let lineNumber = 0;
    let frameDocument = null;
    let frameMount = null;

    function writeLog(text) {
      lineNumber += 1;
      lines.push(lineNumber + ". " + text);
      if (lines.length > 60) lines.shift();
      log.textContent = lines.join("\n");
    }

    function announce(text) {
      status.textContent = text;
    }

    const probe = document.createElement("lifecycle-probe");
    probe.report = writeLog;
    regionA.append(probe);

    function returnToA() {
      if (probe.ownerDocument !== document) {
        document.adoptNode(probe);
      }
      if (probe.parentNode !== regionA) regionA.append(probe);
    }

    document.getElementById("detach").addEventListener("click", () => {
      probe.remove();
      announce("Đã tháo thẻ. Tham chiếu instance vẫn được ứng dụng giữ.");
    });

    document.getElementById("mount").addEventListener("click", () => {
      returnToA();
      announce("Thẻ đang ở A; gắn lại không đặt bộ đếm về 0.");
    });

    document.getElementById("move").addEventListener("click", () => {
      if (probe.ownerDocument !== document || !probe.isConnected) {
        announce("Hãy gắn thẻ về A trước khi đổi A/B.");
        return;
      }
      const target = probe.parentNode === regionA ? regionB : regionA;
      target.append(probe);
      announce("Đã chuyển bằng append. Xem cặp callback trong nhật ký.");
    });

    adoptButton.addEventListener("click", () => {
      if (!frameDocument) return;
      if (probe.ownerDocument === frameDocument) {
        announce("Thẻ đã thuộc iframe. Không adopt lại cùng document.");
        return;
      }
      frameDocument.adoptNode(probe);
      announce("Đã adopt sang iframe nhưng chưa chèn: thẻ chưa có phiên mới.");
    });

    insertButton.addEventListener("click", () => {
      if (!frameDocument || !frameMount) return;
      if (probe.ownerDocument !== frameDocument) {
        frameDocument.adoptNode(probe);
      }
      if (probe.parentNode !== frameMount) frameMount.append(probe);
      announce("Thẻ đã được chèn vào document của iframe.");
    });

    document.getElementById("return").addEventListener("click", () => {
      returnToA();
      announce("Thẻ đã về document chính và gắn tại A.");
    });

    document.getElementById("clear-log").addEventListener("click", () => {
      lines.length = 0;
      lineNumber = 0;
      log.textContent = "";
      announce("Đã xóa phần nhật ký, không thay đổi instance hoặc tài nguyên.");
    });

    const frame = document.createElement("iframe");
    frame.title = "Tài liệu nội bộ để thử adoptedCallback";
    frame.addEventListener("load", () => {
      try {
        const doc = frame.contentDocument;
        const mount = doc && doc.getElementById("inside");
        if (!mount) throw new Error("Không tìm thấy vùng chèn nội bộ.");
        frameDocument = doc;
        frameMount = mount;
        adoptButton.disabled = false;
        insertButton.disabled = false;
        announce("Iframe nội bộ đã sẵn sàng. Không có truy cập mạng.");
      } catch (error) {
        frameDocument = null;
        frameMount = null;
        adoptButton.disabled = true;
        insertButton.disabled = true;
        announce("Không chuẩn bị được iframe. Vẫn có thể thử tháo/gắn và A/B.");
        writeLog("Khởi tạo iframe không thành công: " + error.message);
      }
    }, { once: true });
    frame.srcdoc =
      "<!doctype html><html lang='vi'><meta charset='utf-8'>" +
      "<title>Tài liệu phụ của bài thực hành</title>" +
      "<body style='font:1rem/1.5 system-ui;padding:1rem'>" +
      "<h2>Vùng C trong iframe</h2><div id='inside'></div></body></html>";
    document.getElementById("frame-slot").append(frame);
  </script>
</body>
</html>
```

### 6.2. Đọc sự phân chia trách nhiệm trong mã

**Phần một: constructor tạo cấu trúc, không mở timer.** Hai đoạn chữ trong shadow root thuộc chính instance. Việc gắn vào A, B hoặc iframe không chạy lại constructor của instance đang có. Vì vậy mã số giữ nguyên trong toàn bộ hành trình.

**Phần hai: một session chứa đủ cặp cấp phát/thu hồi.** Document, window, timer và hai hàm listener được đặt cùng nhau. Nếu chúng nằm trong nhiều biến toàn cục độc lập, rất dễ gỡ listener ở document mới trong khi listener thực tế còn nằm trên document cũ.

**Phần ba: adopted chỉ làm sạch và cập nhật ngữ cảnh.** Khi bấm “Chỉ adopt sang iframe”, thẻ chưa xuất hiện trong vùng C. Gọi `_start()` ngay trong adopted sẽ mở tài nguyên dù bài thực hành chưa có lần kết nối mới. Mã cố ý chờ bước “Chèn vào iframe”.

**Phần bốn: nhật ký là hạ tầng của trang chứa.** `probe.report` chỉ nối vào nhật ký của bài, không chuyển thẻ hay gọi ngược callback vòng đời. Không coi hook này là kênh đo chuẩn của nền tảng. Nếu đưa component vào sản phẩm, hãy định nghĩa hợp đồng sự kiện/chẩn đoán phù hợp thay vì giữ một phụ thuộc ngầm vào giao diện lab.

**Phần năm: không thêm state chỉ để tái hiện state đã có.** Hành động A/B đọc `parentNode`. Chuyển document đọc `ownerDocument`. Không duy trì thêm một cờ `isInFrame` có thể lệch khỏi DOM.

### 6.3. Hành trình đối chiếu

Thực hiện từng bước, chờ đủ để quan sát bộ đếm nhưng không đòi chính xác một nhịp mỗi giây:

1. Mở file, chờ iframe sẵn sàng. Thẻ ở A có phiên đang mở.
2. Ghi lại mã instance và số nhịp.
3. Bấm “Tháo thẻ”. Đọc nhật ký disconnected; thẻ không còn hiển thị.
4. Chờ rồi bấm “Gắn về A”. Mã instance không đổi; đếm tiếp từ trạng thái đã giữ.
5. Bấm “Đổi A/B bằng append” vài lần. Mỗi lần chuyển có thể kết thúc rồi mở phiên, nhưng không để nhiều phiên chạy đồng thời.
6. Bấm “Chỉ adopt sang iframe”. Đọc disconnected rồi adopted trong ca đang gắn; chưa có connected mới.
7. Bấm “Chèn vào iframe”. Thẻ xuất hiện trong vùng C; tài nguyên dựa trên document phụ.
8. Bấm “Đưa về trang chính”. Thẻ giữ mã instance và bộ đếm; document trong thẻ đổi về document chính.
9. Bấm “Gắn về A” lần nữa khi đã ở A. Hàm điều khiển tránh append dư thừa.
10. Xóa nhật ký. Thẻ vẫn chạy; thao tác xóa log không phải thao tác hủy component.

Đây là **kết quả dự kiến để người học kiểm tra**, không phải báo cáo rằng demo đã được chạy trên mọi trình duyệt.

### 6.4. Điều kiện nghiệm thu và ngoại lệ

| Đầu vào / thao tác | Kết quả cần đối chiếu | Lý do thiết kế |
| --- | --- | --- |
| Gắn lại object cũ sau khi tháo | Mã instance và tổng nhịp còn; phiên mới có identity khác | Dữ liệu instance không phụ thuộc tuổi thọ timer |
| Chỉ adopt từ A sang iframe đã sẵn sàng | Owner document đổi; node chưa được chèn, không mở timer mới | Nhận quyền sở hữu không đồng nghĩa kết nối |
| Iframe không chuẩn bị được | Hai nút phụ thuộc iframe vẫn disabled; A/B và tháo/gắn còn dùng được | Lỗi nhánh phụ không khóa toàn bộ lab |
| Document hiện tại không có defaultView | Không gọi API window; hiển thị lý do không mở phiên | Không giả định mọi document đều có ngữ cảnh cửa sổ |
| Callback timer của phiên cũ bị gọi sau reconnect | Tổng nhịp không đổi bởi callback ấy | Identity phiên chặn kết quả cũ ngay cả khi document giống nhau |

Đối chiếu bằng mock chỉ chứng minh các điều kiện trong mã. Muốn ghi “trình duyệt đã phát disconnected rồi adopted” phải quan sát thao tác DOM thật trong môi trường được ghi nhận; bảng này không phải kết quả đo sẵn.

## 7. Các nhánh biên cần hiểu trước khi tái sử dụng

### 7.1. Thẻ được connect nhưng chưa nhìn thấy

`display: none`, vùng bị che hay kích thước bằng không không tự tạo một vòng disconnect/connect. Nếu yêu cầu sản phẩm là “chỉ cập nhật khi nhìn thấy”, đó là một chính sách bổ sung, không phải đặc tính có sẵn của ba callback này.

Demo vẫn giữ phiên khi tài liệu thay đổi visibility. Listener chỉ cập nhật dòng mô tả. Nó không tuyên bố đang tối ưu pin hay ngừng mọi hoạt động nền.

### 7.2. Document không có window

Có thể tạo document ngoài một ngữ cảnh cửa sổ dùng cho giao diện. Nếu `defaultView` là `null`, demo không mở timer/listener window. Kết nối với một document như vậy không đủ để chạy tài nguyên thuộc cửa sổ.

Nếu sau đó chính node được đưa vào tài liệu có window, lần connect phù hợp sẽ lấy môi trường mới. Không cache window ở constructor rồi dùng suốt đời.

### 7.3. Tháo/gắn rất nhanh

Demo chọn chính sách đơn giản: kết thúc tài nguyên ở disconnect và mở lại ở connect. Không trì hoãn cleanup bằng một timeout nhằm đoán xem node có sắp quay lại hay không.

Nếu sản phẩm cần giữ trạng thái giao diện đặc thù khi di chuyển, hãy đánh giá cơ chế di chuyển phù hợp và hỗ trợ của môi trường đích. Đừng thêm một hàm `connectedMoveCallback()` rỗng rồi cho rằng mọi kiểu `append()` sẽ tự được bảo toàn theo cách đó. [MDN: Lifecycle callbacks and state-preserving moves](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements#lifecycle_callbacks_and_state-preserving_moves)

### 7.4. Clone không phải adopt

Bài thực hành giữ một biến `probe` và chuyển chính object đó. Sao chép cây là tình huống khác, có đối tượng và vòng đời khác. Đừng dùng kết quả “mã instance không đổi khi adopt” để kết luận một bản clone phải giữ cùng phiên hoặc cùng listener.

Cũng không nên tự gọi `connectedCallback()` để giả lập việc gắn. Mã sản phẩm nên dùng thao tác DOM thực, để nền tảng gọi phản ứng tương ứng. Trong unit test có thể gọi phương thức có kiểm soát, nhưng phải ghi rõ đó là mô phỏng logic, không xác minh trình duyệt đã xếp lịch đúng.

### 7.5. Registry và môi trường thực thi không chuyển theo tên biến

Trong lab, instance đã được định nghĩa và tạo ở trang chính trước khi chuyển đi. Không có bước định nghĩa lại chỉ vì instance đã được nhận vào iframe. Điều đó không có nghĩa một lệnh tạo phần tử mới trong mọi document đều biết cùng định nghĩa.

Nếu ứng dụng tạo nhiều component mới trong iframe, cần thiết kế việc đăng ký của môi trường ấy riêng. Không suy ra rằng thay đổi `ownerDocument` làm toàn bộ closure JavaScript hay biến toàn cục tự đổi sang realm mới.

### 7.6. Component lồng nhau

Một thao tác với cha có thể ảnh hưởng nhiều custom element con. Không dựa vào một danh sách console ngắn để khẳng định mọi component khác đã hoàn tất setup. Mỗi component nên tự giữ đúng phiên của mình và kiểm tra trạng thái hiện tại khi bắt đầu công việc.

Nếu một callback cần dữ liệu của thành phần khác, hãy có giao thức sẵn sàng rõ ràng. Không giả định callback của anh em hoặc con đã chạy chỉ vì callback của mình vừa chạy.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Sai ở đâu | Hướng sửa trong mô hình bài |
| --- | --- | --- |
| Sau vài lần đổi vùng, số nhịp tăng nhanh hơn | Mỗi connect mở thêm timer nhưng không kết thúc timer cũ | Dùng một session; kết thúc phiên tại disconnect |
| Thẻ gắn lại nhưng không chạy nữa | Cờ “đã setup” bị giữ vĩnh viễn | Phân biệt cấu trúc một lần với tài nguyên mỗi phiên |
| Đã gỡ listener mà hàm vẫn chạy | Gỡ bằng một arrow function mới | Lưu đúng hàm và target trong session |
| Về iframe nhưng dòng ngữ cảnh vẫn của trang chính | Cache document/window toàn cục | Lấy ownerDocument/defaultView tại lần mở phiên |
| Callback cũ tăng đếm sau reconnect | Chỉ kiểm tra document, không kiểm tra phiên | So sánh identity của session trước khi cập nhật |
| Chỉ adopt đã mở timer dù chưa chèn | Nhầm đổi sở hữu với kết nối | adopted dọn/điều chỉnh; connect mới mở phiên |
| Tháo thẻ làm mất toàn bộ trạng thái | Cleanup phá luôn dữ liệu instance | Chỉ giải phóng tài nguyên mà phiên sở hữu |
| Ẩn bằng CSS nhưng vẫn có timer | Nhầm visible với connected | Xác định thêm chính sách hiển thị nếu thực sự cần |
| Thử nhiều document rồi hủy nhầm timer | Dùng window mới để quản lý tài nguyên cũ | Lưu cặp window/timer của cùng phiên |
| Log đúng bị coi là test đầy đủ | Chỉ kiểm tra chuỗi chữ, không kiểm tra tài nguyên | Đo số đăng ký hoạt động và kiểm tra callback lỗi thời |

Đừng dùng việc “chưa thấy lỗi” ở lần gắn đầu tiên làm bằng chứng cleanup đã đúng. Với vòng đời, các lần quay lại thường quan trọng hơn đường đi thuận đầu tiên.

## 8. Kiểm thử theo ba lớp bằng chứng

### 8.1. Lớp đọc mã và kiểm tra tĩnh

Có thể kiểm tra mà chưa chạy trình duyệt:

- Constructor có gọi `super()` trước khi dùng `this` không?
- Mỗi cấp phát timer/listener có đường thu hồi rõ ràng không?
- Cả target và function của listener có được giữ lại không?
- Callback muộn có kiểm tra session trước khi thay đổi dữ liệu không?
- Có phụ thuộc ngầm vào `document` toàn cục bên trong logic phiên không?
- Có dữ liệu nào bị đưa về giá trị ban đầu không đúng thời điểm không?

Kiểm tra tĩnh giúp tìm lỗi cấu trúc. Nó không thực thi thuật toán custom element của trình duyệt.

### 8.2. Lớp unit test có mock

Có thể cung cấp document/window giả với bộ đếm `addEventListener`, `removeEventListener` và timer. Sau đó tự điều khiển connect/disconnect để kiểm tra logic quản lý tài nguyên.

Ma trận gợi ý:

| Ca | Điều cần kiểm tra |
| --- | --- |
| Mở phiên đầu | Một timer, một listener window và một listener document |
| Gọi logic mở phiên lặp | Số tài nguyên hoạt động không tăng |
| Kết thúc phiên | Không còn tài nguyên do phiên đó cấp phát |
| Kết thúc phiên lần hai | Không lỗi, không xóa tài nguyên không liên quan |
| Gọi callback timer cũ | Không tăng bộ đếm |
| Mở phiên mới cùng document | Bộ đếm cũ còn, session mới có identity khác |
| Chuyển document | Các tài nguyên cũ được gỡ ở target cũ |
| Adopt nhưng chưa connect | Chưa tạo timer mới |
| Document không có defaultView | Không cố truy cập phương thức của null |

Một test gọi trực tiếp lifecycle method chỉ cho biết logic phương thức phản ứng ra sao với đầu vào giả. Nó không chứng minh thứ tự callback thực, tính liên kết của cây, hành vi iframe hay Shadow DOM đã đúng trên trình duyệt.

### 8.3. Lớp chạy trình duyệt

Khi chạy thật, ghi tên trình duyệt, phiên bản, hệ điều hành, hành động và kết quả quan sát. Kiểm tra ít nhất đường tháo/gắn, chuyển A/B, adopt riêng rồi chèn, đưa về và tương tác lặp nhiều lần.

Dùng DevTools để đặt breakpoint nếu cần phân biệt cấp phát với callback đã xử lý. Không đổi số nhịp timer thành một khẳng định hiệu năng: trình lập lịch có thể trì hoãn callback.

Về khả năng tiếp cận, cần thao tác các nút bằng bàn phím và quan sát thông báo hành động, focus, tên iframe. Nếu kiểm tra bằng công nghệ hỗ trợ, ghi cấu hình và lời đọc thực tế. Test syntax hoặc DOM mock không thay cho việc đó.

Bài này không báo cáo một kết quả chạy trình duyệt hay công nghệ hỗ trợ đã được quan sát sẵn.

## Bài thực hành

Các bài dùng riêng một bản sao lab ngoại tuyến và dữ liệu hư cấu. Phần yêu cầu chạy trình duyệt là việc người học cần thực hiện và ghi bằng chứng; không tự điền “PASS” từ kết quả mock hoặc từ văn bản dự kiến.

### Bài 1: Viết sổ tài nguyên

**Đầu vào:** class `LifecycleProbe` nguyên bản, gồm constructor, `_start()`, `_stop()` và hook `probe.report`. Không đổi code.

**Yêu cầu đầu ra:** lập bảng gồm tài nguyên/trạng thái, nơi tạo, nơi dọn và target/window phải giữ. Phân loại tối thiểu interval, hai listener, shadow tree, `_ticks` và hook nhật ký. Nêu thứ nào giữ qua reconnect và thứ nào kết thúc theo phiên.

### Bài 2: Thử reconnect nhiều lần

**Đầu vào:** một instance đang ở A và một bảng trống gồm lượt, mã instance, tổng nhịp trước/sau, tài nguyên đang hoạt động. Dùng nút điều khiển để tháo/gắn năm lượt; không sửa timer thành tần suất rất ngắn.

**Yêu cầu đầu ra:** ghi kết quả thực ở cả trạng thái tháo và gắn lại, giải thích sự ổn định của mã instance và tổng nhịp. Nếu dùng mock để đếm đăng ký, ghi cột bằng chứng riêng; không thay quan sát DOM thật bằng lời gọi callback thủ công.

### Bài 3: Tách adopt khỏi insert

**Đầu vào:** cùng instance đang ở A; iframe nội bộ đã báo sẵn sàng. Bấm chỉ adopt, chờ rồi mới chèn vào iframe.

**Yêu cầu đầu ra:** lập bảng ba mốc “trước adopt / sau adopt chưa chèn / sau chèn”, ghi `ownerDocument`, `isConnected`, phiên và tài nguyên dự kiến. Viết lý do có khoảng thời gian thẻ thuộc tài liệu mới nhưng chưa có phiên mới; nếu chạy thật, bổ sung log và cấu hình.

### Bài 4: Kiểm tra callback lỗi thời

**Đầu vào:** một test có document/window giả với bộ đếm đăng ký; instance đã mở phiên `S1`. Giữ tham chiếu callback interval cũ, kết thúc phiên, mở phiên `S2` vào **cùng document**, rồi gọi callback cũ thủ công.

**Yêu cầu đầu ra:** viết các assertion về identity, tổng nhịp và số tài nguyên trước/sau callback cũ; đối chiếu thêm callback của S2. Gọi rõ đây là kiểm tra logic với mock, không phải mô phỏng đầy đủ hàng đợi phản ứng native.

### Bài 5: Thiết kế một subscription thay cho timer

**Đầu vào:** nguồn thông báo cục bộ do ứng dụng cung cấp có `subscribe(handler)` trả về `unsubscribe()`; nguồn có thể phát giá trị ngay trong lúc subscribe. Nguồn này không dùng mạng. Component cần giữ giá trị hiển thị cuối cùng sau tháo/gắn, nhưng chỉ nhận thông báo khi phiên hiện tại hợp lệ.

**Yêu cầu đầu ra:** viết hợp đồng và giả mã mở/đóng phiên; chỉ ra nơi lưu unsubscribe, kiểm tra callback lỗi thời và cách đổi nguồn khi đang kết nối. Nêu điều kiện không đăng ký trùng và cách xử lý lỗi đăng ký mà không để phiên dở dang.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

| Mục | Nơi tạo / nhận | Nơi thu hồi / giữ lại | Tham chiếu cần giữ |
| --- | --- | --- | --- |
| Interval | `_start()` của một phiên | `_stop()` gọi clearInterval | Window và ID timer của cùng session |
| Listener resize | `_start()` | `_stop()` gọi removeEventListener | Window cũ và đúng hàm onResize |
| Listener visibilitychange | `_start()` | `_stop()` gọi removeEventListener | Document cũ và đúng hàm onVisibility |
| Shadow tree và mã instance | Constructor | Giữ cùng object qua reconnect | Field của instance |
| Tổng nhịp `_ticks` | Khởi tạo ở constructor; tăng bởi callback hợp lệ | Không reset khi cleanup | Field của instance, không đặt trong session |
| Hook `probe.report` | Trang chứa gán writeLog | Trang chứa quản lý hợp đồng/giải phóng tham chiếu khi bỏ lab | Không giả định đây là listener window của component |

Phiên sở hữu một interval, listener resize ở window và listener visibilitychange ở document. Cấu trúc shadow và dữ liệu `_ticks` không phải tài nguyên cần tạo lại mỗi connect. Hook nhật ký do trang chứa chủ động cung cấp. Cách phân loại này giúp cleanup không phá dữ liệu cần giữ, đồng thời không bỏ sót target cũ.

### Đáp án Bài 2

Mã instance giữ nguyên; bộ đếm không bị reset bởi cleanup; ở cuối chỉ có một phiên mở. Không kết luận từ tốc độ nhìn bằng mắt rằng không rò timer, hãy kết hợp kiểm tra cấp phát.

Ở mỗi mốc đã tháo xong, session phải là null, số interval/listener **do phiên đó tạo** bằng 0. Sau gắn lại vào document có window, kỳ vọng một interval, một listener resize và một listener visibilitychange. Không đếm cả listener của các nút trang chứa thành tài nguyên phiên. Tổng nhịp có thể tăng khác nhau giữa các lần quan sát; không ghi một dãy số cố định làm đáp án chung.

Năm lượt tháo/gắn phải dùng cùng tham chiếu object, không gọi createElement trong mỗi lượt. Khi có kết quả thật, lưu cấu hình và bảng quan sát; nếu mới đọc mã hoặc chạy mock thì ghi “chưa kiểm tra browser” thay vì suy ra keyboard, iframe hay AT đã đúng.

### Đáp án Bài 3

| Mốc trong luồng đơn giản của lab | Document sở hữu | Kết nối | Phiên dự kiến |
| --- | --- | --- | --- |
| Trước adopt, ở A | Trang chính | Có | Một phiên dùng window/document chính |
| Sau adopt chưa chèn | Document iframe | Không | Null; tài nguyên phiên cũ đã dọn |
| Sau chèn vào vùng C | Document iframe | Có | Một phiên mới dùng môi trường iframe |

Thay đổi sở hữu và kết nối là hai bước. `adoptNode()` không tự chọn vùng chèn. Trạng thái instance vẫn tồn tại trong biến của ứng dụng trong lúc node chưa hiển thị.

Trong ca bắt đầu ở A, các phản ứng disconnected và adopted được dự kiến cho cùng object; chỉ khi chèn mới có lần kết nối mới. Đây là đường đi đơn giản của lab, không phải thứ tự chung giữa nhiều custom element có callback tự sửa cây. Giữ nguyên mã instance không chứng minh registry hay closure đã tự chuyển sang realm mới.

### Đáp án Bài 4

Đặt tổng nhịp ban đầu là `n`. Sau dọn S1 và mở S2 cùng document, cần có `S1 !== S2`, `instance._session === S2` và số tài nguyên hoạt động không vượt một bộ của S2. Gọi callback timer đã giữ của S1: kỳ vọng `_ticks === n` và không tạo/gỡ tài nguyên của S2. Gọi callback S2 hợp lệ: kỳ vọng `_ticks === n + 1`. Sau dọn S2, gọi cả hai callback đều không tăng nữa.

`this._session === session` phải thất bại với phiên cũ. Nếu chỉ so ownerDocument, cả hai phiên có thể cùng document nên chưa đủ để bảo vệ bộ đếm. Thử thêm phiên hiện hành nhưng `isConnected` giả bằng false và phiên hiện hành nhưng owner document giả khác: cả hai đều phải bỏ cập nhật. Lời gọi trực tiếp này kiểm chứng các nhánh điều kiện, không kiểm chứng trình duyệt xếp hàng callback ra sao.

### Đáp án Bài 5

Unsubscribe thuộc phiên, được gọi khi kết thúc; handler kiểm tra phiên; connect lặp không subscribe nhiều lần; trạng thái người dùng cần giữ không bị xóa chỉ để dọn subscription. Nếu nguồn thay đổi, phải có chính sách đóng phiên cũ trước khi nhận nguồn mới.

Một hợp đồng đủ rõ:

1. Trang chứa cung cấp nguồn hợp lệ; `subscribe` trả một hàm thu hồi và phải tự rollback tài nguyên bên trong nếu nó ném lỗi trước khi trả về. Không một component bên ngoài nào gọi được unsubscribe chưa từng được nguồn trả về.
2. Khi mở, kiểm tra kết nối, môi trường và nguồn; nếu session hiện tại khớp cả document lẫn nguồn thì giữ nguyên. Nếu khác, kết thúc session cũ.
3. Tạo object phiên mới, đặt nó là phiên hiện tại **trước** khi subscribe. Handler chỉ ghi giá trị khi vẫn cùng identity, còn kết nối và đúng document. Việc này cho phép xử lý thông báo đồng bộ hợp lệ trong subscribe mà không tham chiếu một biến unsubscribe chưa khởi tạo.
4. Khi subscribe trả về, nếu phiên vẫn hiện hành thì lưu hàm unsubscribe vào phiên. Nếu trong lúc đăng ký phiên đã bị thu hồi do xử lý lồng nhau, gọi ngay hàm vừa nhận để không giữ đăng ký mồ côi.
5. Khi kết thúc, lấy phiên cũ rồi đặt field hiện tại thành null trước. Gọi và xóa hàm thu hồi đúng một lần; giữ giá trị cuối cùng của instance. Nếu có nhiều tài nguyên, dọn từng tài nguyên trong đường finally phù hợp để lỗi của một hàm thu hồi không bỏ qua phần còn lại.
6. Nếu đăng ký ném lỗi, thu hồi quyền của phiên mới, dọn các phần mà component đã nhận được và báo lỗi cục bộ; không giữ cờ “đang hoạt động” giả. Không nhận nguồn thay thế trước khi quy trình đóng phiên cũ đã xác định xong.

Giả mã cần thể hiện cả identity lẫn hợp đồng nguồn; chỉ viết “unsubscribe khi disconnect” chưa giải quyết thông báo đồng bộ hoặc việc thay nguồn trong cùng document.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lần gọi constructor không cho biết số lần connectedCallback sẽ chạy?
2. isConnected bằng true có chứng minh component đang nhìn thấy và người dùng tương tác được không?
3. Khi node được adopt sang document khác, những gì của cùng instance không tự đổi theo ownerDocument?
4. Vì sao phải đặt session hiện tại thành null trước khi gọi các hàm giải phóng?
5. connectedMoveCallback rỗng có khiến mọi lệnh append bảo toàn tài nguyên không?
6. Một bộ test gọi lifecycle method trực tiếp và in đúng log chứng minh được gì, chưa chứng minh được gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Constructor tạo nền của object; cùng object có thể bị tháo/gắn nhiều lần. Vì vậy số phiên kết nối và số lần cấp phát phải do logic phiên quản lý, không suy từ số lần tạo object.
2. Không. Kết nối chỉ nói về quan hệ cây với document; CSS, khả năng hiển thị và điều kiện tương tác là các vấn đề khác. Nếu sản phẩm cần dừng khi không nhìn thấy thì phải thiết kế thêm chính sách riêng.
3. Node đổi tài liệu sở hữu nhưng vẫn là object ấy. Mã instance, field dữ liệu, tham chiếu closure và nơi định nghĩa class không tự trở thành một bản sao mới hoặc tự chuyển sang realm của iframe; mọi tài nguyên theo môi trường cần được chọn lại rõ ràng.
4. Thu hồi identity trước giúp callback còn giữ phiên cũ mất quyền ghi, kể cả có việc gọi lồng nhau trong cleanup. Gỡ timer/listener vẫn cần để giải phóng tài nguyên; kiểm tra identity không phải cách thay thế cleanup.
5. Không. Cơ chế di chuyển bảo toàn trạng thái có API và điều kiện riêng; append trong lab vẫn được xử lý theo đường tháo/chèn thông thường. Chỉ thêm tên callback không thay đổi bản chất mọi thao tác DOM.
6. Nó chứng minh logic phương thức phản ứng với các đầu vào giả được kiểm soát, ví dụ không nhân tài nguyên hoặc bỏ callback cũ. Nó chưa chứng minh thuật toán native đã phát callback đúng thứ tự, iframe hoạt động thật, focus/keyboard/AT đúng hay không còn mọi dạng rò bộ nhớ.

</details>

## Checklist trước khi xuất bản

- [ ] Constructor chỉ tạo nền instance, không mở tài nguyên phụ thuộc kết nối.
- [ ] connectedCallback đọc trạng thái hiện tại và không mở phiên khi node đã không còn kết nối.
- [ ] Gọi mở lại với cùng document/window không nhân timer hoặc listener.
- [ ] Mỗi session giữ đúng document, window, ID timer và tham chiếu handler đã đăng ký.
- [ ] Cleanup thu hồi identity trước, gọi lặp không lỗi và không xóa dữ liệu instance cần giữ.
- [ ] Callback cũ không thay đổi bộ đếm sau reconnect vào cùng document.
- [ ] Adopt chưa insert không mở phiên mới; insert lấy môi trường mới thay vì window toàn cục cũ.
- [ ] Có nhánh an toàn khi defaultView là null hoặc iframe nội bộ không sẵn sàng.
- [ ] Thử riêng remove/reconnect, append A/B và adopt/insert; không gộp chúng thành một tên “move”.
- [ ] Nhật ký có giới hạn; không biến timer thành đồng hồ chính xác hoặc live region đọc liên tục.
- [ ] Ghi riêng bằng chứng tĩnh/mock, quan sát browser/keyboard và cấu hình AT; không suy một lớp thay lớp khác.
- [ ] Link tài liệu đúng chủ đề; ví dụ chỉ dùng dữ liệu ngoại tuyến và iframe cùng nguồn do lab kiểm soát.

## 9. Chốt lại cách thiết kế

Ba callback không phải ba chỗ thuận tiện để rải mã khởi tạo. Chúng giúp bạn đặt ranh giới cho tài nguyên:

- `connectedCallback()` mở công việc phụ thuộc kết nối hiện tại sau khi kiểm tra điều kiện.
- `disconnectedCallback()` đóng công việc mà phiên đó sở hữu, nhưng không mặc định phá trạng thái của instance.
- `adoptedCallback(oldDocument, newDocument)` nhận biết thay đổi tài liệu, thu hồi phụ thuộc cũ và để bước kết nối tiếp theo thiết lập môi trường phù hợp.

Khi một component sống qua nhiều lần điều hướng và di chuyển, câu hỏi quan trọng nhất là: **callback này còn sở hữu phiên đang hoạt động không, và đang dùng tài liệu nào?** Trả lời được hai điều đó thường hữu ích hơn việc cố ép vòng đời thành “mount một lần, destroy một lần”.

## Tài liệu tham khảo

- [WHATWG HTML: Custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance) để đối chiếu ràng buộc constructor và tình huống phản ứng connect đến muộn.
- [WHATWG HTML: Custom element reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-reactions) để đọc cơ chế phản ứng, không suy luận từ log của một ví dụ.
- [WHATWG DOM: Adopting a node](https://dom.spec.whatwg.org/#concept-node-adopt) để phân biệt thay đổi node document với chèn node vào cây.
- [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements) để xem các callback và lưu ý khi di chuyển.
- [MDN: Document.adoptNode()](https://developer.mozilla.org/en-US/docs/Web/API/Document/adoptNode) để tra API nhận một node có sẵn.
- [MDN: Node.ownerDocument](https://developer.mozilla.org/en-US/docs/Web/API/Node/ownerDocument), [Document.defaultView](https://developer.mozilla.org/en-US/docs/Web/API/Document/defaultView) và [Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected) để đọc đúng ngữ cảnh hiện tại.
- [MDN: removeEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener) và [setInterval()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval) để ghép đúng tài nguyên với đường thu hồi.
