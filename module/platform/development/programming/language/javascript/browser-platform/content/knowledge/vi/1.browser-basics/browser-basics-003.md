# Browsing context, tab, iframe và cây ngữ cảnh duyệt

> **Trọng tâm:** Vẽ riêng cây vùng nhúng và cây DOM để xác định tài liệu mà mã đang thao tác. Nguyên tắc cốt lõi là chọn đúng cửa sổ, kiểm tra quyền truy cập và đọc lại tài liệu hiện tại thay vì suy từ bố cục đang thấy.

## Mục tiêu học tập

- Phân biệt tab, navigable, browsing context và tài liệu đang hoạt động trong một tình huống nhúng cụ thể.
- Vẽ quan hệ cha–con của iframe và tách quan hệ mở tab khỏi quan hệ nhúng.
- Dự đoán giá trị của `parent`, `top` và `frames.length` tại từng vùng trong cây.
- Chọn đúng giữa truy vấn DOM cùng origin và trao đổi thông điệp có kiểm tra dữ liệu.
- Thiết kế phép kiểm chứng sau điều hướng để không dùng nhầm nút của tài liệu cũ.

Một màn hình khóa học có thể gồm trang chính, khung xem trước và khung ghi chú. Nhìn trên màn hình, chúng có vẻ là một giao diện; với JavaScript, câu hỏi đầu tiên lại là: **mã đang chạy trong tài liệu nào, và tài liệu cần thao tác nằm ở đâu?**

Bài này xây dựng một mô hình để đọc quan hệ giữa các vùng ấy, chọn đúng đối tượng khi truy vấn DOM và kiểm thử tích hợp iframe. Các ví dụ chỉ làm việc với những trang do chính ứng dụng kiểm soát; không tìm cách vượt chính sách của trình duyệt.

## 1. Tách vùng điều hướng khỏi tài liệu đang hiển thị

Một URL mới có thể được tải vào cùng một tab hoặc cùng một iframe. Vì vậy, “vùng hiển thị” và “tài liệu hiện tại” không phải một thứ:

| Khái niệm | Dùng để trả lời câu hỏi nào? |
| --- | --- |
| Tab/cửa sổ trên giao diện trình duyệt | Người dùng đang mở vùng nào? |
| Navigable | Vùng nào có thể chuyển giữa các tài liệu? |
| Browsing context | Chuỗi tài liệu được biểu diễn cho mã thông qua ngữ cảnh nào? |
| `Document` | Tài liệu cụ thể nào đang được truy vấn? |
| `WindowProxy` | Tham chiếu cửa sổ mà API cung cấp đang đại diện cho ngữ cảnh nào? |

HTML Standard hiện phân biệt **navigable** và **browsing context**; không nên dịch cả hai thành “tab”. Browsing context tương ứng với một `WindowProxy`, còn một navigable có thể trải qua việc đổi browsing context. Trong bài, “cây ngữ cảnh duyệt” là cách gọi thực hành cho quan hệ nhúng giữa các vùng điều hướng đang hoạt động, không phải khẳng định mọi danh tính đều giữ nguyên qua mọi lần điều hướng. [HTML Standard: Infrastructure for sequences of documents](https://html.spec.whatwg.org/multipage/document-sequences.html).

Điều này dẫn tới một quyết định thiết kế: khi xử lý lần tải mới của iframe, hãy lấy lại tài liệu hiện tại, thay vì coi biến `oldDocument` hay `oldButton` đã lưu là đại diện vĩnh viễn cho nội dung của khung.

## 2. Cây iframe khác cây DOM

Giả sử trang A có hai iframe B và D. B chứa thêm iframe C. A còn có liên kết mở trang E ở tab riêng.

```mermaid
flowchart TD
    A["A: tab khóa học"] --> B["B: iframe xem trước"]
    A --> D["D: iframe trợ giúp"]
    B --> C["C: iframe ghi chú"]
    A -. "liên kết mở tab riêng" .-> E["E: tab tham khảo"]
```

Cạnh liền mô tả **nhúng**, cạnh chấm chỉ hành động mở tab. E không trở thành con của A trong cây iframe.

Trong DOM của A có phần tử `<iframe>` đại diện cho B. Các phần tử bên trong tài liệu B thuộc một `Document` khác; chúng không trở thành hậu duệ DOM mà `document.querySelector()` của A tự đi xuyên vào. Quan hệ cây nút được định nghĩa trong [DOM Standard: Trees](https://dom.spec.whatwg.org/#trees).

Ví dụ, nếu A và B đều có `h1`:

```js
// Mã đang chạy tại A:
const mainHeading = document.querySelector("h1");
```

Biến `mainHeading` trỏ đến tiêu đề của A. Việc thấy tiêu đề B trên màn hình không làm selector này tìm trong B. Ngay cả khi hai tài liệu cùng origin, mã vẫn phải chọn đúng tài liệu để truy vấn.

Một cách ghi chú hữu ích khi gỡ lỗi là vẽ **hai sơ đồ**: cây vùng nhúng A → B → C, và cây DOM riêng của tài liệu đang kiểm tra. Đừng dùng sơ đồ này thay cho sơ đồ kia.

## 3. Đọc `self`, `parent`, `top`, `frames` và `opener`

`parent` biểu diễn cấp cha trực tiếp; ở vùng cấp cao nhất, nó trỏ về chính cửa sổ đó. `top` biểu diễn cấp cao nhất của cây nhúng. Do đó C có thể cần nói chuyện với B bằng `parent`, trong khi `top` đưa nó về A. [MDN: Window.parent](https://developer.mozilla.org/en-US/docs/Web/API/Window/parent), [MDN: Window.top](https://developer.mozilla.org/en-US/docs/Web/API/Window/top).

Với sơ đồ trên, trong trạng thái các tài liệu đã được tạo đầy đủ:

| Mã chạy tại | `self === parent` | `self === top` | `parent` biểu diễn | `top` biểu diễn |
| --- | --- | --- | --- | --- |
| A | `true` | `true` | A | A |
| B | `false` | `false` | A | A |
| C | `false` | `false` | B | A |
| D | `false` | `false` | A | A |
| E | `true` | `true` | E | E |

Các phép so sánh trên là cách kiểm tra quan hệ; chúng không đọc DOM của tài liệu khác.

`window.frames` cho phép truy cập các khung con trực tiếp, còn `window.length`/`frames.length` cho biết số khung con ấy. Đây không phải tổng số iframe trong mọi tài liệu hậu duệ. [MDN: Window.frames](https://developer.mozilla.org/en-US/docs/Web/API/Window/frames).

Theo sơ đồ: A có 2 con, B có 1, C và D có 0. Tab E không làm `A.frames.length` tăng. Có thể ghi log tại từng context:

```js
console.table({
  isTop: self === top,
  isOwnParent: self === parent,
  directChildren: frames.length,
  currentTitle: document.title
});
```

`opener` là quan hệ khác: nó có thể tham chiếu cửa sổ đã mở một cửa sổ mới, nhưng không tạo cạnh cha–con iframe. Không thiết kế tính năng với giả định mọi tab mới đều có `opener`; `noopener` và chính sách opener có thể loại bỏ quan hệ đó. [MDN: Window.opener](https://developer.mozilla.org/en-US/docs/Web/API/Window/opener).

Nếu chỉ mở tài liệu tham khảo, ứng dụng không cần liên kết điều khiển giữa hai tab:

```html
<a href="reference.html" target="_blank" rel="noopener">
  Mở tài liệu tham khảo
</a>
```

Trình duyệt quyết định cách thể hiện vùng mới, chẳng hạn tab hay cửa sổ. Đừng lấy hình thức UI đó làm điều kiện của logic ứng dụng.

## 4. Có tham chiếu cửa sổ chưa chắc đọc được tài liệu

Từ phần tử iframe đã chọn:

```js
const preview = document.querySelector("#preview");
const childWindow = preview.contentWindow;
const childDocument = preview.contentDocument;
```

Hai biến cuối có mục đích khác nhau. `contentWindow` là tham chiếu cửa sổ; `contentDocument` cho phép truy vấn tài liệu nếu điều kiện truy cập phù hợp, và có thể là `null`. Hãy kiểm tra trước khi gọi selector. [MDN: HTMLIFrameElement.contentDocument](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/contentDocument).

Với tài liệu HTTP(S) thông thường, origin liên quan đến scheme, host và port. Từ `https://courses.example`:

| URL tài liệu con | So sánh origin |
| --- | --- |
| `https://courses.example/preview` | Cùng origin |
| `https://courses.example:443/preview` | Cùng origin: 443 là cổng mặc định của HTTPS |
| `https://courses.example:8443/preview` | Khác origin |
| `https://preview.courses.example/` | Khác origin |
| `http://courses.example/preview` | Khác origin |

Bảng giả định không có sandbox làm thay đổi nguồn gốc hay chuyển hướng sang tài liệu khác. Ranh giới nguồn gốc là độc lập với vị trí cha–con. [HTML Standard: Origins](https://html.spec.whatwg.org/multipage/browsers.html#origin).

Không sửa cấu hình CORS để “cho phép truy vấn DOM của iframe”. CORS phục vụ quyền đọc phản hồi của yêu cầu mạng; tích hợp tài liệu khác nguồn cần hợp đồng giao tiếp riêng. Trong nhiều ứng dụng, ngay cả hai khung cùng nguồn cũng nên trao đổi dữ liệu thay vì đọc trực tiếp cấu trúc DOM của nhau, nhằm giảm phụ thuộc vào cách trang con trình bày.

## 5. Ví dụ hoàn chỉnh: bảng kiểm tra khung xem trước

### Chuẩn bị ba tài liệu

Tạo ba file dưới đây trong một thư mục thử nghiệm, phục vụ bằng máy chủ HTTP tĩnh của môi trường học tập. Ví dụ, mở `http://localhost:8000/index.html`. Không dùng `file://` cho phép thử cùng origin này.

Ứng dụng không tải thư viện hoặc gọi API. Mục tiêu quan sát là:

- A có hai iframe con trực tiếp: xem trước và trợ giúp.
- B có một iframe ghi chú.
- Nút bên trong B chỉ thay tiêu đề của B.
- A đọc lại B mỗi lần người học yêu cầu kiểm tra.
- Liên kết tham khảo mở E riêng, không tăng số con trực tiếp của A.

File `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng kiểm tra khung</title>
</head>
<body>
  <h1>Trang khóa học</h1>
  <p>
    <a href="reference.html" target="_blank" rel="noopener">
      Mở tài liệu tham khảo
    </a>
  </p>

  <iframe id="preview" title="Xem trước bài học"></iframe>
  <iframe
    title="Trợ giúp"
    srcdoc="<!doctype html><html lang='vi'><meta charset='utf-8'><title>Trợ giúp</title><body><h2>Khung trợ giúp</h2><p>Khung này không có iframe con.</p></body></html>">
  </iframe>

  <p><button id="inspect" type="button">Kiểm tra khung hiện tại</button></p>
  <pre id="result" role="status">Đang chờ tài liệu xem trước.</pre>

  <script>
    "use strict";

    const preview = document.querySelector("#preview");
    const inspect = document.querySelector("#inspect");
    const result = document.querySelector("#result");

    function show(value) {
      result.textContent = JSON.stringify(value, null, 2);
    }

    function readPreview() {
      const childWindow = preview.contentWindow;
      const childDocument = preview.contentDocument;
      const marker = childDocument?.querySelector("[data-preview-root]");
      const heading = childDocument?.querySelector("h1");

      if (!childWindow || !marker || !heading) {
        show({
          ready: false,
          reason: "Chưa có tài liệu xem trước đúng hợp đồng."
        });
        return;
      }

      show({
        ready: true,
        mainTitle: document.title,
        mainDirectChildren: frames.length,
        previewParentIsMain: childWindow.parent === window,
        previewTopIsMain: childWindow.top === window,
        previewDirectChildren: childWindow.frames.length,
        previewHeading: heading.textContent.trim()
      });
    }

    preview.addEventListener("load", readPreview);
    inspect.addEventListener("click", readPreview);
    preview.src = "preview.html";
  </script>
</body>
</html>
```

File `preview.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Xem trước bài học</title>
</head>
<body data-preview-root>
  <h1>Bài học chưa đánh dấu</h1>
  <button id="mark" type="button">Đánh dấu đã xem</button>
  <iframe
    title="Ghi chú của bài học"
    srcdoc="<!doctype html><html lang='vi'><meta charset='utf-8'><title>Ghi chú</title><body><h2>Ghi chú</h2><p>Đây là một tài liệu con nữa.</p></body></html>">
  </iframe>

  <script>
    "use strict";

    const mark = document.querySelector("#mark");
    const heading = document.querySelector("h1");
    mark.addEventListener("click", () => {
      heading.textContent = "Bài học đã được xem";
    });
  </script>
</body>
</html>
```

File `reference.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tài liệu tham khảo</title>
</head>
<body>
  <h1>Tài liệu ở vùng cấp cao nhất riêng</h1>
  <p>Trang này không nhúng iframe và không cần liên lạc với trang đã mở nó.</p>
</body>
</html>
```

### Kiểm chứng kết quả thay vì đoán theo màn hình

Khi bản xem trước đã tải đúng, kết quả của A gồm:

```json
{
  "ready": true,
  "mainTitle": "Bảng kiểm tra khung",
  "mainDirectChildren": 2,
  "previewParentIsMain": true,
  "previewTopIsMain": true,
  "previewDirectChildren": 1,
  "previewHeading": "Bài học chưa đánh dấu"
}
```

Thực hiện theo thứ tự:

1. Đọc số con trực tiếp của A và B, đối chiếu với sơ đồ năm vùng.
2. Bấm “Đánh dấu đã xem” bên trong khung B. Tiêu đề lớn của A vẫn là “Trang khóa học”.
3. Bấm “Kiểm tra khung hiện tại” ở A. Trường `previewHeading` mới đổi thành “Bài học đã được xem”. Việc đổi văn bản không làm iframe tải lại tài liệu.
4. Mở trang tham khảo E. Quay lại A và kiểm tra: số con trực tiếp vẫn là 2.
5. Trong bản sao thử nghiệm, đổi `preview.src` thành `khong-ton-tai.html`. Kết quả phải không báo `ready: true` nếu tài liệu nhận được không có marker của ứng dụng.

Ba lựa chọn quan trọng trong ví dụ:

- **Chọn iframe bằng `id` thay vì vị trí.** Thêm khung trợ giúp trước khung xem trước không được làm bảng kiểm tra đọc nhầm trang.
- **Lấy lại tài liệu mỗi lần.** Bảng đọc DOM hiện hành, không giữ tiêu đề cũ sau lần điều hướng tiếp theo.
- **Kiểm tra dấu hiệu nghiệp vụ.** Việc có `contentDocument` hay nhận `load` chưa chứng minh trang mong đợi đã hiển thị. Một trang thông báo lỗi HTTP cũng là tài liệu, nhưng không phải bản xem trước hợp lệ.

`srcdoc` trong ví dụ chỉ chứa HTML tĩnh do ứng dụng viết sẵn. Không đưa văn bản nhập tùy ý của người dùng vào thuộc tính này. `iframe` có tài liệu riêng và các thuộc tính như `src`, `srcdoc`, `sandbox` quy định cách nhúng; tham khảo [HTML Standard: The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element).

## 6. Khi trang con khác origin, dùng thông điệp có hợp đồng

Nếu bản xem trước được triển khai tại `https://preview.example`, A không dựa vào việc truy vấn `h1` trong đó. Hai bên thống nhất một thông điệp dữ liệu nhỏ. Đây là thiết kế tích hợp, không phải cách bỏ qua quyền truy cập DOM.

Minh họa phía A tại `https://courses.example`, với iframe `#preview` và vùng văn bản `#preview-status` đã tồn tại:

```js
const preview = document.querySelector("#preview");
const status = document.querySelector("#preview-status");
const previewOrigin = "https://preview.example";

window.addEventListener("message", (event) => {
  if (event.origin !== previewOrigin) return;
  if (event.source !== preview.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "preview:status" || data.version !== 1) return;
  if (typeof data.title !== "string" || data.title.length > 120) return;

  status.textContent = data.title;
});
```

Phía B, chỉ gửi khi đã tính được trạng thái cần báo:

```js
parent.postMessage(
  { type: "preview:status", version: 1, title: "Bài học sẵn sàng" },
  "https://courses.example"
);
```

`parent` chỉ đến A trong cấu trúc một cấp này. Nếu B được chuyển vào một lớp wrapper, hợp đồng phải được xem xét lại; thay `parent` bằng `top` một cách máy móc có thể gửi cho sai bên điều phối.

Bên nhận kiểm tra origin, cửa sổ gửi và dạng dữ liệu; bên gửi chỉ định origin đích. Không nhận một chuỗi rồi diễn giải nó thành HTML hay mã thực thi. Hệ thống có điều hướng nhiều phiên nên bổ sung mã phiên/yêu cầu để loại thông điệp cũ. [HTML Standard: Cross-document messaging](https://html.spec.whatwg.org/multipage/web-messaging.html).

## 7. Điều hướng làm thay đổi cái gì cần đọc lại?

Đổi `iframe.src` có thể bắt đầu tải tài liệu mới. Liên kết bên trong iframe cũng có thể điều hướng vùng đó mà không sửa giá trị thuộc tính `src` trên phần tử cha. Do vậy, thuộc tính `src` không phải bằng chứng đầy đủ về trạng thái nội dung hiện tại.

Đối với lần điều hướng sang tài liệu mới, hãy phân biệt ba thứ:

| Tham chiếu đã lưu | Quyết định thực hành |
| --- | --- |
| Phần tử `<iframe>` trong DOM của A | Có thể tiếp tục dùng nếu chính phần tử này chưa bị tháo hoặc thay thế |
| `Document`/nút DOM từ tài liệu B trước đó | Không dùng nó như tài liệu/nút của lần tải mới |
| Tham chiếu cửa sổ của B | Không suy từ việc còn giữ tham chiếu rằng quyền đọc DOM hoặc tài liệu vẫn như trước |

Thay đổi fragment hay một số thao tác lịch sử có thể không tạo `Document` mới. Khi viết ứng dụng, định nghĩa rõ sự kiện “bản xem trước mới” thuộc lần tải tài liệu hay thuộc tuyến đường bên trong ứng dụng con, rồi chọn tín hiệu phù hợp. Phần này là hướng dẫn thiết kế dựa trên mô hình `Window`/`WindowProxy`, không phải lời hứa rằng mọi lần điều hướng đều có cùng cơ chế nội bộ. [HTML Standard: Window and navigation APIs](https://html.spec.whatwg.org/multipage/nav-history-apis.html).

Nếu bảng kiểm tra dùng observer hoặc listener gắn trực tiếp vào nút của B, lần tài liệu mới phải thiết lập lại các kết nối ấy. Giữ trách nhiệm này trong một hàm gắn kết có bước hủy kết nối cũ, thay vì rải khắp các callback.

## 8. Quy trình chẩn đoán khi “khung có nhưng mã không thấy”

Trước khi đổi selector hay thêm thời gian chờ cố định:

1. **Xác định nơi mã đang chạy.** Trong DevTools Console, chọn execution context của trang cha hoặc iframe rồi kiểm tra `document.title`.
2. **Chọn đúng phần tử iframe.** Đối chiếu `id`, `title` và phần tử thật trong DOM, không dựa vào `frames[0]` nếu trang có nhiều khung.
3. **Phân loại quan hệ.** Ghi lại `self === top`, `self === parent` và số con trực tiếp tại context đang xét.
4. **Tách lỗi tải khỏi quyền truy cập.** Kiểm tra Network của tài liệu con; sau đó xem `contentDocument` có được cung cấp không.
5. **Tách tài liệu có thật khỏi ứng dụng đã sẵn sàng.** Dùng marker hoặc thông điệp đã thống nhất, không chỉ sự kiện tải.
6. **Đọc lại sau điều hướng.** So sánh kết quả hiện tại, không dùng nút được lưu từ một tài liệu cũ.

Một báo cáo lỗi tốt nêu tên context đã chọn, URL đang kiểm tra, thao tác gây lỗi và kết quả mong đợi. “Selector không chạy” mà không cho biết tài liệu nào thường chưa đủ để tái hiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| A có hai con B, D và B có con C, nhưng kiểm thử đòi `A.frames.length === 3`. | Nhầm tổng số khung hậu duệ với số con trực tiếp; báo lỗi dù cây đúng. | Vẽ cạnh A→B, A→D, B→C. Kiểm tra A bằng 2, B bằng 1, C và D bằng 0. |
| Selector ở A không thấy nút đang hiển thị trong B. | Nút thuộc `Document` khác, nên selector của A không tìm tới nó. | Chọn execution context của B hoặc, khi được phép, truy vấn qua `iframe.contentDocument`; xác nhận tên tài liệu trước khi đọc nút. |
| Thêm iframe trợ giúp làm tính năng xem trước đọc sai trang. | Mã gắn ý nghĩa nghiệp vụ với `frames[0]`; thứ tự phần tử đã đổi. | Chọn phần tử theo `id` ổn định và đối chiếu marker của tài liệu, không dựa vào vị trí hiển thị. |
| Có `contentWindow` nên gọi `contentWindow.document` không kiểm tra quyền. | Tham chiếu cửa sổ không cấp quyền đọc DOM; tài liệu khác origin có thể khiến thao tác bị chặn. | Với DOM, kiểm tra `contentDocument` trước khi truy vấn. Nếu hai bên khác origin, dùng hợp đồng thông điệp thay vì đổi CORS để đọc DOM. |
| Bảng vẫn hiển thị tiêu đề của bài cũ sau điều hướng. | Biến giữ nút của tài liệu trước; nút ấy không tự đổi thành nút trong tài liệu mới. | Lấy lại tài liệu và selector sau mỗi lần tải; khi không còn marker, đặt trạng thái chưa sẵn sàng, không dùng lại kết quả cũ. |
| Đánh dấu thành công ngay khi iframe phát `load`. | Tài liệu lỗi hay tài liệu không đúng ứng dụng cũng có thể được tải; sự kiện không chứng minh bản xem trước đạt hợp đồng. | Trong handler, kiểm tra marker và dữ liệu bắt buộc. Thử URL không tồn tại và xác nhận kết quả không báo `ready: true`. |
| Nhận mọi thông điệp có đúng origin nhưng không kiểm tra cửa sổ và cấu trúc. | Có thể trộn trạng thái từ khung khác cùng origin hoặc xử lý dữ liệu sai phiên bản. | So sánh `event.source` với đúng khung, rồi kiểm tra `type`, `version` và kiểu/độ dài trường dữ liệu trước khi cập nhật văn bản. |

## Bài thực hành

1. **Lập bảng tích hợp theo URL.** Trang cha ở `https://class.example/course` nhúng lần lượt `https://class.example/preview`, `https://class.example:8443/preview` và `https://preview.class.example/`. Giả định cả ba đã tải đúng và không có sandbox hay chuyển hướng. Nộp bảng gồm quan hệ origin, khả năng đọc DOM trực tiếp và cơ chế nhận tiêu đề nên chọn cho từng URL; không dùng cấu hình CORS để thay cho quyền DOM.
2. **Đọc tiêu đề mà không giữ DOM cũ.** Viết `readHeading(frame)` cho iframe cùng origin. Hàm trả `{ ready: true, title }` khi tài liệu hiện tại có cả `[data-preview-root]` và `h1`, ngược lại trả `{ ready: false }`. Không lưu `Document` bên ngoài hàm. Nộp kết quả cho ba tài liệu liên tiếp: marker + `h1` chứa “Biểu mẫu”; trang thông báo lỗi không có marker; marker có nhưng không có `h1`.
3. **Viết bảng kiểm cho vùng lồng.** A nhúng B và D; B nhúng C; C không có khung con. DevTools đang chọn C. Nộp bốn trường `self === parent`, `self === top`, `frames.length` và vùng được `parent` đại diện tại C. Sau đó chỉ ra phải chuyển context nào để đếm số khung con trực tiếp của A; không cộng C vào số đó.
4. **Kiểm thử hợp đồng thông điệp.** A chỉ nhận thông điệp từ cửa sổ P của iframe xem trước tại `https://preview.example`. Dữ liệu hợp lệ có `type: "preview:status"`, `version: 1` và `title` là chuỗi không quá 120 ký tự. Cho năm ca độc lập: (a) đúng mọi trường, tiêu đề “Sẵn sàng”; (b) đúng origin và dữ liệu nhưng source là cửa sổ Q; (c) đúng source và dữ liệu nhưng origin là `https://help.example`; (d) đúng source/origin nhưng `title: 42`; (e) đúng source/origin và title nhưng `version: 2`. Nộp quyết định nhận/bỏ qua, lý do từng ca và số lần UI được phép cập nhật. Trước mỗi ca, đặt UI về “Đang chờ”.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. URL thứ nhất cùng origin, có thể đọc DOM trực tiếp sau khi kiểm tra tài liệu; ứng dụng cũng có thể chủ động chọn thông điệp để giảm phụ thuộc cấu trúc. Hai URL còn lại khác origin do đổi port hoặc host, nên không đọc DOM trực tiếp và cần phối hợp bằng `postMessage` nếu hai bên có hợp đồng. Cả ba đều phải xác nhận đúng bản xem trước, không chỉ đúng URL đã cấu hình.
2. Một cách cài đặt là:

   ```js
   function readHeading(frame) {
     const doc = frame.contentDocument;
     const marker = doc?.querySelector("[data-preview-root]");
     const heading = doc?.querySelector("h1");
     if (!marker || !heading) return { ready: false };
     return { ready: true, title: heading.textContent.trim() };
   }
   ```

   Ba kết quả theo thứ tự là `{ ready: true, title: "Biểu mẫu" }`, `{ ready: false }`, `{ ready: false }`. Mỗi lượt gọi lấy tài liệu mới từ iframe, nên trang lỗi không kế thừa tiêu đề cũ và marker một mình không đủ xác nhận có tiêu đề.
3. Tại C, hai phép so sánh đều là `false`, `frames.length` là 0 và `parent` biểu diễn B. Chuyển DevTools sang A để đếm; kết quả ở A là 2 vì chỉ có B và D là con trực tiếp. Console của C không tự biến thành Console của A khi nhìn giao diện bao quanh.
4. Chỉ ca (a) được nhận và UI đổi thành “Sẵn sàng”. (b) sai cửa sổ gửi; (c) sai origin; (d) sai kiểu của tiêu đề; (e) sai phiên bản hợp đồng. Bốn ca bị bỏ qua giữ nguyên “Đang chờ”, nên tổng cộng chỉ có **1** lần UI được phép cập nhật trong bộ năm ca. Phải kiểm tra mọi điều kiện, không coi một điều kiện đúng là thay thế cho các điều kiện còn lại.

</details>

## Câu hỏi tự kiểm tra

Trước khi xem phần gợi ý, hãy trả lời năm câu hỏi:

1. Trong cây A → B → C, A còn nhúng D. Vì sao `A.frames.length` không bằng 3? Tại C, `parent` và `top` khác nhau ra sao?
2. A và B cùng origin. A gọi `document.querySelector("#mark")` nhưng nhận `null`, trong khi nút ở B đang hiển thị. Cần chọn lại đối tượng nào? Có cần đổi origin hay CORS không?
3. B đã tải đúng, sau đó điều hướng sang một trang không có marker. A còn giữ `oldHeading` của B cũ. Đề xuất một cách kiểm tra để bảng không báo trạng thái của bài cũ là trạng thái hiện tại.
4. Trang E được mở bằng liên kết `target="_blank" rel="noopener"`. Vì sao không được coi E là con iframe của A hay dựa vào `E.opener` để điều khiển giao diện?
5. Vì sao `contentWindow` còn tồn tại hoặc sự kiện `load` đã phát vẫn chưa đủ chứng minh bản xem trước sẵn sàng cho nghiệp vụ?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. A chỉ đếm hai con trực tiếp B và D; C là con của B. Tại C, `parent` biểu diễn B còn `top` biểu diễn A. Có ba iframe trong toàn bộ cấu trúc nhưng không có ba con trực tiếp của A.
2. Truy vấn tài liệu B, chẳng hạn từ `preview.contentDocument` sau khi đã kiểm tra tài liệu phù hợp. Origin chỉ liên quan quyền truy cập; nó không làm selector của A tự đi qua ranh giới tài liệu. CORS không giải quyết việc chọn nhầm DOM.
3. Lấy lại `preview.contentDocument`, kiểm tra marker và lấy tiêu đề từ chính tài liệu đó. Nếu thiếu marker, hiển thị trạng thái chưa sẵn sàng thay vì dùng `oldHeading`. Với tích hợp qua thông điệp, dùng mã phiên mới và chỉ nhận trạng thái thuộc phiên đang chờ.
4. Mở vùng cấp cao nhất mới không tạo quan hệ nhúng, nên E không được đếm trong `A.frames.length`. Với `noopener`, E không có quan hệ opener để dùng theo cách đó; khi chỉ mở tài liệu tham khảo, thiết kế nên hoạt động độc lập.
5. Một tham chiếu chỉ cho biết có đối tượng để liên hệ, còn `load` là tín hiệu tải tài liệu. Tài liệu hiện tại có thể là trang lỗi, khác origin hoặc không có marker của ứng dụng; phải kiểm tra hợp đồng nội dung hoặc nhận thông điệp sẵn sàng đã xác thực.

</details>

## Checklist nghiệm thu

- [ ] Vẽ riêng cạnh nhúng iframe và cạnh mở vùng cấp cao nhất; không đếm tab tham khảo như một khung con.
- [ ] Ghi rõ execution context đang chạy trước mỗi phép thử DOM hoặc đếm khung.
- [ ] Đối chiếu `frames.length` với số con trực tiếp tại cả trang cha và một iframe lồng.
- [ ] Chọn iframe bằng định danh ổn định; thử chèn thêm khung trước nó mà không đổi kết quả nghiệp vụ.
- [ ] Kiểm tra origin hiện tại và khả năng truy cập tài liệu trước khi đọc DOM của khung.
- [ ] Lấy lại tài liệu và nút sau điều hướng; thử trang mới không có marker để loại dữ liệu cũ.
- [ ] Không báo sẵn sàng chỉ từ `load`; kiểm tra đủ marker và trường bắt buộc của bản xem trước.
- [ ] Khi nhận thông điệp, kiểm tra origin, source, phiên bản và kiểu dữ liệu; các ca sai phải giữ nguyên UI.
- [ ] Chỉ đưa nội dung đã kiểm soát vào `srcdoc`; dữ liệu hiển thị thông thường đi qua `textContent`.
- [ ] Xác nhận liên kết chỉ mở tài liệu tham khảo có `rel="noopener"` và không phụ thuộc vào quan hệ opener.

## Tổng kết

Khi mã không tìm thấy một phần tử trong iframe, bắt đầu từ **tài liệu đang chạy**, **cây nhúng** và **quyền truy cập**, rồi mới kiểm tra selector. Sau điều hướng, đọc lại tài liệu; khi khác origin, trao đổi dữ liệu theo hợp đồng thay vì cố đọc DOM.

## Tài liệu tham khảo

- [HTML Standard: Infrastructure for sequences of documents](https://html.spec.whatwg.org/multipage/document-sequences.html) — phân biệt navigable, browsing context và tài liệu đang hoạt động.
- [HTML Standard: APIs related to navigation and session history](https://html.spec.whatwg.org/multipage/nav-history-apis.html) — tra `WindowProxy`, truy cập khung và các tham chiếu cửa sổ liên quan.
- [HTML Standard: The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element) — tra giao diện phần tử iframe, nguồn tài liệu và thuộc tính nhúng.
- [DOM Standard: Trees](https://dom.spec.whatwg.org/#trees) — đối chiếu cây nút với cây vùng điều hướng.
- [HTML Standard: Cross-document messaging](https://html.spec.whatwg.org/multipage/web-messaging.html) — kiểm tra hợp đồng gửi/nhận thông điệp giữa tài liệu.
- [HTML Standard: Origins](https://html.spec.whatwg.org/multipage/browsers.html#origin) — xác định ranh giới nguồn gốc thay vì suy từ vị trí nhúng.
