# Window, Document, Navigator và quan hệ giữa các đối tượng toàn cục

> **Trọng tâm:** Chọn đúng đối tượng theo trách nhiệm: Window cho môi trường trang, Document cho tài liệu và Navigator cho tín hiệu hoặc khả năng của môi trường. Trước khi dùng một API hay truy vấn DOM, xác định đúng tài liệu, phạm vi khai báo và điều kiện thực thi; một tên toàn cục không tự chứng minh các điều kiện ấy đã thỏa mãn.

## Mục tiêu học tập

- Phân loại thao tác đọc viewport, đổi tiêu đề và chọn ngôn ngữ vào đúng đối tượng.
- Kiểm chứng quan hệ giữa cửa sổ, tài liệu và Navigator bằng các phép so sánh rõ ràng.
- Dự đoán khác biệt giữa binding cấp cao nhất trong classic script và trong module.
- Chẩn đoán selector thất bại bằng cách tách tài liệu, thời điểm và quyền truy cập.
- Thiết kế một panel môi trường có kiểm tra đầu vào, nhánh thiếu phần tử và quy tắc gỡ listener.

Một trang học trực tuyến cần đổi tiêu đề, hiển thị bài học, theo dõi trạng thái cửa sổ và chọn cách gọi một API. Các việc ấy đều viết bằng JavaScript nhưng không do cùng một đối tượng đảm nhiệm. Phân biệt nơi thực thi, tài liệu đang hiển thị và thông tin môi trường giúp truy vấn đúng DOM, tránh phụ thuộc biến toàn cục ngầm và tìm nguyên nhân khi mã chạy tốt ở tab này nhưng lỗi ở iframe hoặc Worker.

Trong bài này, `Window`, `Document`, `Navigator` là tên các interface; `window`, `document`, `navigator` thường là tên dùng để lấy những đối tượng tương ứng trong một trang. Không cần, và không nên, gọi `new Window()` hay `new Navigator()` để sử dụng chúng. Trình duyệt cung cấp các đối tượng ấy cho môi trường trang.

## 1. Ba câu hỏi để chọn đúng đối tượng

| Câu hỏi của ứng dụng | Điểm bắt đầu phù hợp | Ví dụ |
| --- | --- | --- |
| Trang đang chạy trong cửa sổ/ngữ cảnh nào? | `window` | Nhận sự kiện `resize`, đọc `innerWidth` |
| Tôi cần đọc hoặc thay đổi phần nào của tài liệu? | `document` | Tìm nút, tạo phần tử, đổi `title` |
| Môi trường cung cấp thông tin hoặc khả năng nào? | `navigator` và các API liên quan | Đọc ngôn ngữ ưu tiên, kiểm tra khả năng có mặt |
| Tôi cần tham chiếu toàn cục mà không giả định đang ở trang? | `globalThis` | Kiểm tra một hàm có được môi trường cung cấp |

`Window` không phải phần tử HTML ngoài cùng. Phần tử gốc của một tài liệu HTML là `document.documentElement`, thường tương ứng với `<html>`; `document` là nút tài liệu chứa cây ấy. `navigator` không nằm trong cây DOM.

Có thể hình dung quan hệ thường dùng trong một trang đang hoạt động:

```mermaid
flowchart TD
    Code["Mã của trang đang chạy"] --> View["window và globalThis của trang"]
    View --> Doc["document: tài liệu hiện tại"]
    View --> Nav["navigator: tín hiệu và khả năng"]
    View --> Events["Sự kiện và viewport của cửa sổ"]
    Doc --> Root["documentElement: phần tử html"]
    Root --> Head["head: metadata của tài liệu"]
    Root --> Body["body: nội dung giao diện"]
    Doc --> Nodes["querySelector: node trong tài liệu"]
```

Đây là sơ đồ quan hệ tham chiếu để đọc mã, không phải cây kế thừa. `Window` không kế thừa `Document`, `Document` không chứa `Navigator` như một phần tử con.

Trong trang thử nghiệm do bạn quản lý, chạy:

```js
console.log(window.document === document);       // true
console.log(window.navigator === navigator);     // true
console.log(window === globalThis);              // true
console.log(document === window);                // false
console.log(document.documentElement.localName); // "html" với tài liệu HTML này
```

Các phép so sánh giả định mã đang ở môi trường trang bình thường, không có tên cục bộ che khuất các tên trên. Chúng thể hiện các đường truy cập tới đối tượng, không có nghĩa mọi đối tượng cùng một vòng đời. Quan hệ `Window`, tài liệu và `WindowProxy` được quy định trong [HTML Standard: APIs related to navigation and session history](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-window-object).

## 2. Window là điểm nối với môi trường của trang

Trong mã ứng dụng, `window` là nơi thường tìm thấy các khả năng như kích thước vùng hiển thị, định thời, điều hướng và sự kiện cấp cửa sổ. Ví dụ, kích thước viewport thay đổi thì đăng ký listener trên `window`; người dùng bấm nút thì đăng ký trên chính nút.

```js
const viewportLabel = document.querySelector("#viewport-label");

if (viewportLabel) {
  const updateViewport = () => {
    viewportLabel.textContent = `${window.innerWidth} × ${window.innerHeight}`;
  };

  window.addEventListener("resize", updateViewport);
  updateViewport();
}
```

Hai đối tượng tham gia nhưng có hai trách nhiệm: `window` cung cấp tín hiệu và kích thước, còn `document` tìm vùng kết xuất. Đoạn mã không cho biết kích thước vật lý màn hình; `innerWidth` và `innerHeight` là kích thước viewport theo CSS pixel. Cũng không nên gọi mọi kích thước này là chiều rộng của phần tử `<body>`.

`window` còn là một `EventTarget`. Cùng cách gọi `addEventListener`, nhưng đích nhận sự kiện khác nhau:

```js
window.addEventListener("online", () => {
  console.log("Tín hiệu online của môi trường đã thay đổi");
});

document.addEventListener("visibilitychange", () => {
  console.log("Trạng thái hiển thị tài liệu:", document.visibilityState);
});
```

Để tìm đúng đích đăng ký, tra tài liệu của **sự kiện**, không chọn `window` cho mọi trường hợp. Một listener đặt ở nơi sai có thể không chạy dù tên sự kiện được viết đúng.

Không dùng các thuộc tính có sẵn làm kho lưu trữ tùy tiện. Chẳng hạn, `window.name` vốn có ý nghĩa của nền tảng; đặt tên người học vào đó khiến dữ liệu ứng dụng lẫn với trạng thái cửa sổ. Ưu tiên biến trong module:

```js
const learnerState = {
  displayName: "An",
  selectedLesson: "dom-introduction",
};
```

Chỉ công khai thuộc tính trên `globalThis` khi có một hợp đồng tích hợp rõ ràng, kèm tên tránh va chạm và quy tắc quản lý vòng đời. Với ứng dụng thông thường, truyền tham số hoặc `import`/`export` dễ theo dõi hơn.

## 3. Document là tài liệu cụ thể, không phải mọi DOM trên màn hình

`document` là lối vào cây DOM của **tài liệu hiện tại**. Từ đây có thể truy vấn phần tử, tạo node và đọc metadata của tài liệu. Các phép đọc DOM không tự đi sang tài liệu bên trong iframe.

```js
const heading = document.querySelector("h1");
const paragraph = document.createElement("p");
paragraph.textContent = "Bài học đã sẵn sàng.";

if (heading) {
  heading.after(paragraph);
}
```

`querySelector()` có thể trả về `null`. Cần tách ít nhất ba nguyên nhân: selector không khớp; phần tử chưa được tạo tại thời điểm chạy; hoặc đang truy vấn nhầm tài liệu. Không nên thêm thời gian chờ cố định trước khi xác định nguyên nhân.

Với node đã lấy được, `ownerDocument` chỉ tài liệu sở hữu node. Thuộc tính `document.defaultView` giúp đi từ tài liệu tới cửa sổ liên quan nếu có. Không phải tài liệu nào cũng được hiển thị trong một tab:

```js
const detachedDocument = new DOMParser().parseFromString(
  "<!doctype html><title>Bản nháp</title><p>Nội dung riêng</p>",
  "text/html",
);

const draftParagraph = detachedDocument.querySelector("p");

console.log(draftParagraph.ownerDocument === detachedDocument); // true
console.log(detachedDocument === document);                      // false
console.log(detachedDocument.defaultView);                        // null
console.log(document.defaultView === window);                     // true trong trang này
```

Tài liệu tạo bằng `DOMParser` ở đây dùng dữ liệu cố định của ví dụ. Nó không tự thay nội dung trang đang xem. Muốn hiển thị dữ liệu trong ứng dụng cần một bước cập nhật DOM có chủ đích; không coi việc parse là thao tác điều hướng.

Mô hình node và `Document` được mô tả trong [DOM Standard: Document](https://dom.spec.whatwg.org/#interface-document), còn các thuộc tính dành cho tài liệu HTML nằm trong [HTML Standard: The Document object](https://html.spec.whatwg.org/multipage/dom.html#the-document-object).

### Chọn đúng mức của một trạng thái

| Giá trị | Cho biết điều gì? | Không kết luận được điều gì? |
| --- | --- | --- |
| `document.title` | Tiêu đề tài liệu | Tên người dùng đã xác thực |
| `document.readyState` | Tiến trình tải/phân tích tài liệu | Toàn bộ Fetch của ứng dụng đã xong |
| `document.visibilityState` | Trạng thái hiển thị tài liệu | Người dùng chắc chắn đang đọc |
| `element.ownerDocument` | Tài liệu sở hữu node | Node còn nằm trong DOM đang hiển thị |

Bảng này là cách thiết kế phép kiểm tra. Ví dụ, khi danh sách bài học vẫn đang Fetch, không đổi nhãn “Đang tải bài học” chỉ vì `readyState` đã là `complete`; trạng thái yêu cầu dữ liệu phải được theo dõi riêng.

## 4. Navigator cung cấp tín hiệu, không thay thế kiểm tra kết quả

`navigator` tập hợp thông tin về user agent và các điểm truy cập tới một số API. Một số thuộc tính ổn định lâu đời, một số khả năng được đặc tả riêng và có điều kiện sử dụng. [HTML Standard: System state and capabilities](https://html.spec.whatwg.org/multipage/system-state.html#the-navigator-object) là nguồn để tra `Navigator`, ngôn ngữ ưu tiên và tín hiệu online.

Ba cách sử dụng nên phân biệt:

- **Đọc tín hiệu:** `navigator.language` gợi ý ngôn ngữ ưu tiên của môi trường, không chứng minh nơi ở, quốc tịch hay lựa chọn ngôn ngữ đã lưu trong tài khoản.
- **Kiểm tra sự hiện diện:** `typeof navigator.sendBeacon === "function"` cho biết phương thức đang được cung cấp ở điểm kiểm tra.
- **Thực hiện và xử lý kết quả:** API có mặt vẫn có thể thất bại do quyền, chính sách, trạng thái tài liệu hoặc dữ liệu đầu vào. Không coi phép kiểm tra hiện diện là một lần thao tác thành công.

Đặc biệt, `navigator.onLine === true` không bảo đảm máy chủ bài học có thể truy cập được. Người dùng có thể kết nối mạng cục bộ nhưng không ra Internet, hoặc máy chủ cụ thể đang lỗi. Vì vậy:

```js
function describeNetworkHint(nav) {
  return nav.onLine
    ? "Môi trường báo online; chưa kiểm tra kết nối đến máy chủ."
    : "Môi trường báo offline; yêu cầu mạng có thể chưa thực hiện được.";
}

console.log(describeNetworkHint(navigator));
```

Một ứng dụng đồng bộ nên dựa thêm vào kết quả yêu cầu thật, mã lỗi thích hợp và chính sách thử lại. Sự kiện `online` là cơ hội xem xét thử lại, không phải bằng chứng lần đồng bộ tiếp theo sẽ thành công.

Không dùng chuỗi `userAgent` làm công tắc chính cho tính năng. Nếu cần một phương thức cụ thể, kiểm tra phương thức ấy. Nếu có thêm yêu cầu secure context, quyền người dùng hoặc thao tác trực tiếp của người dùng, đánh giá từng điều kiện theo API tương ứng. Tránh thu thập toàn bộ thông tin môi trường chỉ để quyết định một nút có cần hiện hay không.

## 5. Tên toàn cục không đồng nghĩa thuộc tính trên Window

Trong môi trường trang, nhiều tên có thể dùng trực tiếp: `document`, `navigator`, `setTimeout`. Việc bỏ tiền tố không biến chúng thành biến do ứng dụng tạo. Ngược lại, khai báo một biến ở cấp cao nhất cũng không luôn tạo thuộc tính trên `window`.

Ví dụ sau phải đặt trong **classic script**, không phải `type="module"`, ở một trang thử nghiệm mới để tránh tên đã được khai báo trước:

```html
<script>
  var pageDemoCount = 2;
  let pageDemoMode = "practice";
  const pageDemoLimit = 5;

  console.log(window.pageDemoCount);                 // 2
  console.log(pageDemoMode, pageDemoLimit);          // "practice", 5
  console.log("pageDemoMode" in window);             // false
  console.log("pageDemoLimit" in window);            // false
  console.log(this === window);                     // true
</script>
```

Khi đổi sang module, các khai báo cấp cao nhất thuộc phạm vi module và `this` ở cấp cao nhất là `undefined`:

```html
<script type="module">
  var moduleDemoCount = 2;
  const moduleDemoMode = "practice";

  console.log(moduleDemoCount, moduleDemoMode);      // 2, "practice"
  console.log("moduleDemoCount" in window);          // false
  console.log(this === undefined);                  // true
  console.log(globalThis === window);               // true
</script>
```

Đây là lý do một hàm đã khai báo trong module không tự trở thành `window.myFunction`. Đừng chuyển ngược sang classic script chỉ để làm một tên xuất hiện trên `window`; hãy khai báo quan hệ phụ thuộc bằng module hoặc đăng ký listener ngay trong module.

Cơ chế phân biệt binding và thuộc tính nằm trong [ECMAScript: Global Environment Records](https://tc39.es/ecma262/multipage/executable-code-and-execution-contexts.html#sec-global-environment-records). Còn [ECMAScript: globalThis](https://tc39.es/ecma262/multipage/global-object.html#sec-globalthis) quy định điểm truy cập giá trị toàn cục; nó không hứa cung cấp DOM trong mọi môi trường.

### Tránh hai loại phụ thuộc ngầm

**Tên bị che khuất bởi tham số hoặc biến cục bộ:**

```js
function readLanguage(navigator) {
  return navigator.language;
}

console.log(readLanguage({ language: "vi" }));
```

Ở đây, `navigator` là tham số nhận một object, không phải tự động là đối tượng của trình duyệt. Đổi tên tham số thành `nav` giúp người đọc thấy rõ việc truyền phụ thuộc.

**Phần tử HTML xuất hiện như một tên trên Window:**

Một số phần tử có `id`/`name` tham gia named access của `Window`. Đừng cập nhật `lessonPanel.textContent` bằng tên ngầm chỉ vì có `id="lessonPanel"`. Thay đổi HTML, trùng tên nền tảng hoặc nhiều phần tử cùng tên có thể làm cách truy cập ngầm cho kết quả khác. Dùng truy vấn rõ ràng:

```js
const lessonPanelElement = document.querySelector("#lessonPanel");
if (lessonPanelElement) {
  lessonPanelElement.textContent = "Chọn một bài học để bắt đầu.";
}
```

## 6. Mỗi iframe có môi trường và tài liệu riêng

Một trang cha nhúng iframe không hợp nhất hai cây DOM. Trong iframe, tên `document` chỉ tài liệu của iframe; trong trang cha, cùng tên ấy chỉ tài liệu cha.

Với iframe cùng origin do ứng dụng kiểm soát, có thể lấy tài liệu con qua `contentDocument` khi phù hợp. Với tài liệu khác origin, quyền truy cập trực tiếp bị giới hạn. Việc có `contentWindow` không tự cấp quyền đọc DOM. Khi cần tích hợp khác origin, dùng một hợp đồng giao tiếp được hai bên hỗ trợ, thay vì cố truy vấn tài liệu bị chặn.

Cần phân biệt thêm `Window` với `WindowProxy`. Khi mã giữ một tham chiếu cửa sổ như `iframe.contentWindow`, trình duyệt dùng lớp gián tiếp `WindowProxy`; qua một lần điều hướng sang tài liệu mới trong cùng ngữ cảnh, đích `Window` bên trong có thể thay đổi. Vì thế, một biến giữ `Document` hoặc node cũ không tự biến thành tài liệu hay node mới. Phần [WindowProxy của HTML Standard](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-windowproxy-exotic-object) giải thích cơ chế này.

Hệ quả cho thiết kế bảng xem trước bài học:

1. Tách trạng thái “đã có phần tử iframe” khỏi “đã có tài liệu bài học mong muốn”.
2. Khi iframe tải tài liệu mới, lấy lại tham chiếu cần dùng; không dùng node của lần tải trước.
3. Kiểm tra khả năng truy cập trước khi thao tác, và xử lý trạng thái không thể đọc như một nhánh bình thường.
4. Khi gỡ iframe hoặc hủy giao diện, bỏ các tham chiếu và listener của tính năng cũ.

Trong DevTools, kiểm tra execution context đang chọn trước khi chạy `document.title`. Console có thể đang đánh giá mã trong iframe khác với nơi bạn nhìn thấy phần giao diện cần sửa.

## 7. Không mang giả định Window vào Worker

Trong Web Worker, không có DOM tài liệu của trang và không có `window`. Worker có môi trường toàn cục riêng, có `self`, `globalThis` và `navigator` thuộc kiểu `WorkerNavigator`, với tập API không hoàn toàn giống `Navigator` của trang. Đừng suy ra có DOM chỉ vì thấy tên `navigator`.

Một hàm thuần nên nhận đúng dữ liệu cần dùng thay vì đọc cả `window`:

```js
function chooseDisplayLanguage(preferredLanguage, supportedLanguages) {
  const normalized = preferredLanguage.toLowerCase();
  const exact = supportedLanguages.find(
    (language) => language.toLowerCase() === normalized,
  );
  if (exact) return exact;

  const base = normalized.split("-")[0];
  return supportedLanguages.find(
    (language) => language.toLowerCase() === base,
  ) ?? "en";
}

console.log(chooseDisplayLanguage("vi-VN", ["vi", "en"])); // "vi"
console.log(chooseDisplayLanguage("fr-FR", ["vi", "en"])); // "en"
```

Ví dụ có hợp đồng đầu vào là chuỗi ngôn ngữ và danh sách chuỗi, với `en` là ngôn ngữ dự phòng của ứng dụng. Chính sách này do ứng dụng lựa chọn, không phải quy tắc tự động của `Navigator`. Khi cần hỗ trợ nhiều vùng/ngôn ngữ phức tạp hơn, phải định nghĩa chính sách khớp và dự phòng đầy đủ thay vì kéo dài phép tách chuỗi tùy tiện.

Trong trang, gọi hàm với `navigator.language`; trong kiểm thử, truyền dữ liệu mẫu; trong Worker, truyền dữ liệu thích hợp vào. Phần xử lý không cần biết đối tượng đến từ đâu. Tham chiếu `globalThis` chỉ giải quyết cách tiếp cận phạm vi toàn cục, không làm API của các môi trường giống nhau.

## 8. Ví dụ hoàn chỉnh: bảng kiểm tra môi trường của trang học

Ví dụ sau tạo một bảng chỉ hiển thị tại máy người học, không gửi thông tin môi trường ra mạng. Đầu vào là trạng thái tài liệu, kích thước cửa sổ và một số tín hiệu/API hiện có. Đầu ra là JSON dễ đối chiếu trong `<pre>`, cùng phản hồi khi đổi tiêu đề bài học.

Đặt hai file trong cùng thư mục, phục vụ bằng máy chủ phát file tĩnh của môi trường học tập và mở `index.html` qua HTTP/HTTPS. Không cần framework, backend hay quyền đặc biệt. Dùng module để tránh tạo thêm biến ứng dụng trên `window`.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng kiểm tra môi trường</title>
  <script type="module" src="./app.js"></script>
</head>
<body>
  <main>
    <h1>Bảng kiểm tra môi trường trang học</h1>
    <p>Bảng chỉ quan sát trang hiện tại, không kiểm tra kết nối máy chủ.</p>

    <form id="lesson-form">
      <label for="lesson-title">Tên bài học</label>
      <input id="lesson-title" name="lessonTitle"
             value="Làm việc với DOM" maxlength="80" required>
      <button type="submit">Đổi tiêu đề tài liệu</button>
    </form>

    <p id="feedback" role="status"></p>
    <button id="refresh-report" type="button">Đọc lại môi trường</button>
    <pre id="environment-report" aria-label="Thông tin môi trường"></pre>
  </main>
</body>
</html>
```

File `app.js`:

```js
function collectEnvironment(view, doc, nav) {
  return {
    title: doc.title,
    readyState: doc.readyState,
    visibility: doc.visibilityState,
    viewport: {
      width: view.innerWidth,
      height: view.innerHeight,
    },
    preferredLanguage: nav.language,
    networkHint: nav.onLine ? "online" : "offline",
    secureContext: view.isSecureContext,
    relations: {
      documentMatchesWindow: view.document === doc,
      documentHasThisView: doc.defaultView === view,
      navigatorMatchesWindow: view.navigator === nav,
      isTopLevelWindow: view === view.top,
    },
    capabilities: {
      fetchPresent: typeof view.fetch === "function",
      sendBeaconPresent: typeof nav.sendBeacon === "function",
    },
  };
}

function mountEnvironmentPanel(view, doc, nav) {
  const form = doc.querySelector("#lesson-form");
  const titleInput = doc.querySelector("#lesson-title");
  const feedback = doc.querySelector("#feedback");
  const refreshButton = doc.querySelector("#refresh-report");
  const report = doc.querySelector("#environment-report");

  if (!form || !titleInput || !feedback || !refreshButton || !report) {
    console.error("Không khởi tạo: giao diện thiếu phần tử bắt buộc.");
    return null;
  }

  function render() {
    const snapshot = collectEnvironment(view, doc, nav);
    report.textContent = JSON.stringify(snapshot, null, 2);
  }

  function renameLesson(event) {
    event.preventDefault();
    const nextTitle = titleInput.value.trim();

    if (nextTitle.length === 0 || nextTitle.length > 80) {
      feedback.textContent = "Nhập tên bài có từ 1 đến 80 ký tự.";
      return;
    }

    doc.title = `${nextTitle} | Trang học`;
    feedback.textContent = "Đã đổi tiêu đề của tài liệu này.";
    render();
  }

  form.addEventListener("submit", renameLesson);
  refreshButton.addEventListener("click", render);
  view.addEventListener("resize", render);
  view.addEventListener("online", render);
  view.addEventListener("offline", render);
  doc.addEventListener("visibilitychange", render);
  doc.addEventListener("readystatechange", render);
  render();

  return function dispose() {
    form.removeEventListener("submit", renameLesson);
    refreshButton.removeEventListener("click", render);
    view.removeEventListener("resize", render);
    view.removeEventListener("online", render);
    view.removeEventListener("offline", render);
    doc.removeEventListener("visibilitychange", render);
    doc.removeEventListener("readystatechange", render);
  };
}

mountEnvironmentPanel(window, document, navigator);
```

Vì module không có `async`, ví dụ được thực thi sau khi HTML đã được phân tích, nên có thể tìm các phần tử ban đầu. Việc gắn thêm `readystatechange` giúp báo cáo tự phản ánh mốc tải tài liệu tiếp theo. Đây không phải theo dõi trạng thái yêu cầu dữ liệu của ứng dụng.

### Cách đọc kết quả

- Ba phép so sánh đầu trong `relations` phải là `true` khi gọi bằng bộ ba của chính trang như trên.
- `isTopLevelWindow` là `true` khi mở trang trực tiếp; nếu nhúng trang trong iframe thì nó là `false`. Phép so sánh này không đọc DOM của cửa sổ cấp trên.
- Đổi kích thước cửa sổ và đối chiếu `viewport`; không cần tải lại trang.
- Nhập “Sự kiện DOM”, gửi biểu mẫu rồi kiểm tra tiêu đề tab và trường `title` trong báo cáo. Cả hai phản ánh cùng một tài liệu.
- Chuyển sang tab khác rồi quay lại để quan sát `visibility`. Không diễn giải trạng thái này thành hoạt động của một người cụ thể.
- Nút “Đọc lại môi trường” không tạo Fetch. Giá trị `networkHint` vẫn chỉ là tín hiệu, không có phép thử máy chủ ẩn phía sau.

### Bốn quyết định thiết kế của sản phẩm mẫu

**1. Truyền phụ thuộc thay vì tìm biến toàn cục ngầm.** `collectEnvironment()` chỉ đọc giá trị từ các tham số, không tự tìm một cửa sổ khác. Nhờ vậy có thể kiểm thử phép tạo snapshot bằng các object mẫu, không cần biến thật của hệ điều hành.

**2. Tách dữ liệu khỏi thao tác giao diện.** `mountEnvironmentPanel()` làm phần tích hợp: chọn node qua `doc`, nhận sự kiện cửa sổ qua `view` và tín hiệu môi trường qua `nav`. Cách tách này giúp thấy ngay nếu một người sửa mã và vô tình dùng `document` toàn cục trong lúc cần thao tác tài liệu được truyền vào.

**3. Kết xuất dữ liệu như văn bản.** Dùng `textContent` để kết xuất JSON khiến chuỗi chỉ được hiển thị như văn bản. Không cần dựng HTML từ các giá trị môi trường. Tên hàm và biến nằm trong module, không phụ thuộc phần tử có cùng `id` tự xuất hiện trên `window`.

**4. Có điểm kết thúc rõ cho listener.** Hàm `dispose()` dành cho vòng đời của một giao diện có thể tháo và lắp lại. Trong trang tĩnh này, ví dụ chỉ mount một lần; nếu tích hợp vào ứng dụng có điều hướng nội bộ, bên quản lý màn hình phải giữ hàm trả về và gọi nó khi tháo panel. Không mount thêm một bản lên cùng giao diện mà bỏ quên listener cũ.

### Trường hợp biên để kiểm chứng

Trong một bản sao của ví dụ, bỏ phần tử `#environment-report`. Khi tải lại, ứng dụng phải báo thiếu giao diện ở Console và không gắn listener nào của panel; không được tiếp tục gọi `report.textContent` trên `null`.

Tiếp theo, khôi phục phần tử và thử tên bài chỉ gồm khoảng trắng. Kiểm tra trong hàm xử lý chặn giá trị rỗng sau `trim()`, giữ tiêu đề tài liệu cũ và báo lý do. Quy tắc này bổ sung cho kiểm tra `required` của HTML.

## Lỗi thường gặp và cách sửa

Khi gặp lỗi, ghi lại URL, execution context, loại script và đối tượng thực sự đang được dùng. Đối chiếu biểu hiện với nguyên nhân và phép sửa có thể kiểm chứng, thay vì thêm thời gian chờ hoặc đổi biến ngẫu nhiên.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa và kiểm chứng |
| --- | --- | --- |
| Đọc `window.innerWidth` trong Worker rồi gặp `ReferenceError` | Worker không có Window của trang; mã dừng trước khi xử lý dữ liệu | Đọc viewport ở trang và truyền giá trị cần dùng; kiểm thử hàm xử lý bằng một object mẫu không có DOM. |
| Nút đang hiển thị trong iframe nhưng `document.querySelector()` ở trang cha trả `null` | Hai tài liệu có hai cây DOM; selector không tự đi qua ranh giới tài liệu | Chọn đúng execution context. Với iframe cùng origin do ứng dụng kiểm soát, lấy đúng tài liệu sau khi sẵn sàng; với khác origin, dùng hợp đồng thông điệp đã thỏa thuận. |
| Dùng `window.pageDemoMode` để đọc biến `let` của classic script | Binding lexical không được tạo thành thuộc tính Window; mã nhận `undefined` dù tên trực tiếp có giá trị | Dùng binding trong đúng phạm vi, hoặc truyền giá trị qua tham số; so sánh tên trực tiếp và phép kiểm tra thuộc tính trên trang thử nghiệm mới. |
| Gọi hàm module bằng `window.myFunction` | Khai báo trong module không tự xuất hiện trên Window; trình xử lý không gọi được hàm | Dùng `import`/`export` hoặc gắn listener trong module; xác nhận tương tác chạy mà không thêm thuộc tính toàn cục. |
| Báo “đồng bộ thành công” chỉ vì `navigator.onLine` là `true` | Kết nối môi trường không chứng minh máy chủ đã nhận yêu cầu; giao diện báo sai trạng thái | Ghi nhãn “tín hiệu online”, chỉ báo thành công sau kết quả yêu cầu hợp lệ; thử nhánh máy chủ lỗi khi tín hiệu online vẫn là true. |
| Tiếp tục sửa node đã lưu sau khi iframe điều hướng sang tài liệu mới | Tham chiếu cũ vẫn thuộc tài liệu cũ; thay đổi không cập nhật giao diện mới | Lấy lại Document và node của lần điều hướng mới, bỏ tham chiếu cũ; kiểm tra `ownerDocument` và giá trị trên trang đang hiển thị. |
| Mở lại panel nhiều lần làm một lượt tương tác chạy nhiều handler | Mỗi lần mount thêm listener mà không gọi hàm dọn dẹp; kết xuất và xử lý bị lặp | Lưu và gọi `dispose()` trước khi tháo panel, rồi mount lại đúng một lần; sau khi dispose, phát sự kiện thử và xác nhận bản cũ không kết xuất. |

Không lấy log một object mở rộng muộn trong Console làm bằng chứng duy nhất cho giá trị tại thời điểm trước đó. Với việc so sánh hai mốc, hãy ghi snapshot các giá trị đơn giản như chuỗi, số, boolean, như ví dụ đã tạo. Cách Console trình bày object là công cụ quan sát, không phải hợp đồng lưu lịch sử trạng thái cho ứng dụng.

## Bài thực hành

1. **Chọn đúng chủ sở hữu.** Một panel cần bốn dữ liệu: tiêu đề tài liệu hiện tại, chiều rộng viewport, ngôn ngữ ưu tiên và tên phần tử gốc của tài liệu HTML. Với các tham số `view`, `doc`, `nav` đã được truyền đúng, viết object có bốn trường `title`, `width`, `language`, `rootElement`. Nộp object và giải thích vì sao trường cuối không lấy từ Navigator.
2. **Kiểm thử phạm vi khai báo.** Tạo hai trang thử nghiệm mới, không có tên trùng. Trang A chạy classic script với `var lessonCount = 2` và `let lessonMode = "review"`; trang B chạy module với cùng hai khai báo. Lập bảng cho mỗi trang gồm giá trị tên trực tiếp, `"lessonCount" in window`, `"lessonMode" in window` và `this === undefined` tại cấp cao nhất. Giải thích vì sao đổi loại script làm kết quả khác.
3. **Không suy quá tín hiệu.** Cho dữ liệu mẫu `{ language: "vi-VN", onLine: true }` và kết quả lần gọi máy chủ bài học là HTTP 503. Viết ba nhãn giao diện cho ngôn ngữ ưu tiên, tín hiệu mạng và trạng thái tải bài học. Đầu ra không được khẳng định quốc tịch, vị trí người học hay tải thành công; nêu sự kiện nào đủ để đổi nhãn tải sang thành công.
4. **Nghiệm thu mount và tháo panel.** Trong sản phẩm mẫu, lần A bỏ phần tử `#environment-report`; lần B khôi phục đủ phần tử, mount một lần, gửi tên chỉ có khoảng trắng, sau đó gọi `dispose()` rồi phát `resize`. Lập danh sách kết quả mong đợi ở bốn mốc: mount A, mount B, gửi tên rỗng sau trim và resize sau dispose. Nêu nơi phải giữ hàm dọn dẹp trong màn hình có điều hướng nội bộ.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Có thể tạo `{ title: doc.title, width: view.innerWidth, language: nav.language, rootElement: doc.documentElement.localName }`. Với tài liệu HTML đang xét, `rootElement` là `"html"`. Nó mô tả một phần tử của cây tài liệu; Navigator không sở hữu cây ấy và không có nhiệm vụ cung cấp tên node gốc.
2. Ở cả hai trang, tên trực tiếp có giá trị `2` và `"review"`. Trang A có `"lessonCount" in window === true`, `"lessonMode" in window === false`, phép so sánh `this === undefined` cho `false`. Trang B có cả hai phép kiểm tra thuộc tính là `false` và `this === undefined` là `true`. Classic script tạo global var binding gắn với đối tượng, còn let thuộc lexical binding; cả hai khai báo của module thuộc phạm vi module. Điều kiện trang mới tránh thuộc tính cũ làm sai phép thử.
3. Ví dụ: “Ngôn ngữ ưu tiên: vi-VN”; “Môi trường báo online”; “Tải bài học thất bại: máy chủ trả 503”. Một phản hồi thành công theo hợp đồng API, kèm dữ liệu đã kiểm tra hợp lệ, mới đủ đổi trạng thái tải. Chỉ đổi `onLine` hoặc nhận sự kiện `online` không chứng minh yêu cầu thành công.
4. Mount A trả `null`, ghi lỗi và không đăng ký listener của panel. Mount B trả một hàm dọn dẹp và tạo báo cáo ban đầu. Tên chỉ có khoảng trắng bị chặn sau `trim()`, giữ nguyên tiêu đề cũ và hiện phản hồi kiểm tra đầu vào. Sau dispose, resize không gọi render của bản panel đã tháo; báo cáo cũ không được bản ấy cập nhật. Bộ quản lý màn hình giữ giá trị trả về và gọi nó trước khi tháo hoặc mount thay thế, vì chính nơi đó biết vòng đời giao diện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `document.documentElement` không phải là `window` dù cả hai đều là điểm bắt đầu thường gặp khi đọc mã giao diện?
2. Một Document được tạo bằng DOMParser có thể có `defaultView === null` mà vẫn truy vấn được phần tử không? Điều ấy nói gì về quan hệ tài liệu và cửa sổ?
3. Nếu `typeof navigator.sendBeacon === "function"`, có thể kết luận một lần gửi đã thành công chưa? Còn thiếu bước đánh giá nào?
4. Vì sao `globalThis` giúp mã tiếp cận toàn cục ở nhiều môi trường nhưng không làm DOM xuất hiện trong Worker?
5. Một biến giữ Document của iframe trước điều hướng có tự trỏ sang Document mới không, dù tham chiếu WindowProxy vẫn được giữ?
6. `document.readyState === "complete"` có đủ để bỏ trạng thái “Đang tải bài học” cho một Fetch khởi chạy sau đó không? Vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. `documentElement` là phần tử gốc của cây tài liệu, thường là html; Window thuộc môi trường trang và cung cấp các khả năng ngoài cây DOM. Hai đối tượng khác trách nhiệm, không phải hai tên của cùng một node.
2. Có. Tài liệu tạo bằng DOMParser trong ví dụ tồn tại độc lập với cửa sổ hiển thị, nên vẫn có cây và phương thức truy vấn dù không có defaultView. Không phải mọi Document đều là trang đang hiển thị trong tab.
3. Chưa. Phép thử chỉ xác nhận phương thức hiện diện; còn phải thực hiện thao tác, xét điều kiện sử dụng và diễn giải kết quả theo hợp đồng API. Không biến feature detection thành bằng chứng gửi hoặc xử lý ở máy chủ.
4. globalThis cung cấp điểm tiếp cận giá trị toàn cục do môi trường quy định; nó không bổ sung API. Worker có global riêng và không có Document của trang, nên phần xử lý DOM phải ở trang hoặc được thay bằng trao đổi dữ liệu.
5. Không. Biến Document vẫn giữ tài liệu cũ; WindowProxy có thể chuyển đích Window khi điều hướng. Phải lấy lại tài liệu hoặc node phù hợp sau vòng đời mới, và vẫn tôn trọng quyền truy cập.
6. Không. readyState theo dõi tải/phân tích tài liệu chứ không gom mọi yêu cầu dữ liệu của ứng dụng. Phải kết thúc trạng thái tải theo thành công hoặc lỗi của Fetch đang được quản lý.

</details>

## Checklist nghiệm thu

- [ ] Mỗi giá trị trong panel được đọc từ đúng view, doc hoặc nav đã truyền vào.
- [ ] Các phép so sánh quan hệ trong sản phẩm mẫu khớp bộ ba của cùng một trang.
- [ ] Ví dụ classic script và module được thử trên trang mới, không dựa vào tên toàn cục cũ.
- [ ] Truy vấn DOM kiểm tra đúng tài liệu và kiểm tra null trước khi dùng node.
- [ ] Trạng thái online chỉ được gắn nhãn tín hiệu, không thay kết quả yêu cầu thật.
- [ ] Nhánh thiếu phần tử dừng trước khi gắn bất kỳ listener nào của panel.
- [ ] Tên chỉ có khoảng trắng không làm thay đổi tiêu đề tài liệu.
- [ ] Sau khi dispose, sự kiện không còn gọi handler của bản panel đã tháo.
- [ ] Kết xuất dữ liệu môi trường dùng textContent và không gửi thông tin ra mạng.

## Ghi nhớ

Khi đọc chuỗi thao tác bắt đầu từ `window.document` rồi truy vấn phần tử, hãy xác định môi trường trang, tài liệu của môi trường đó và cây nơi truy vấn diễn ra. Nếu thiếu một bước xác định phạm vi, kết quả đúng trong tab đơn chưa bảo đảm đúng khi có nhiều khung.

## Tài liệu tham khảo

- [WHATWG HTML Standard: The Window object và WindowProxy](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-window-object) — tra các điểm truy cập `window`, `document`, `defaultView`, named access và hành vi của tham chiếu cửa sổ.
- [WHATWG DOM Standard: Document](https://dom.spec.whatwg.org/#interface-document) — tra mô hình tài liệu, node và các thao tác với cây DOM.
- [WHATWG HTML Standard: The Document object](https://html.spec.whatwg.org/multipage/dom.html#the-document-object) — tra phần mở rộng cho tài liệu HTML.
- [WHATWG HTML Standard: System state and capabilities](https://html.spec.whatwg.org/multipage/system-state.html#the-navigator-object) — tra `Navigator`, ngôn ngữ ưu tiên và giới hạn của tín hiệu `onLine`.
- [ECMAScript: Global Environment Records](https://tc39.es/ecma262/multipage/executable-code-and-execution-contexts.html#sec-global-environment-records) — phân biệt global lexical binding với binding gắn qua đối tượng toàn cục.
- [ECMAScript: globalThis](https://tc39.es/ecma262/multipage/global-object.html#sec-globalthis) — tra điểm truy cập giá trị toàn cục, không gắn riêng với `Window`.
