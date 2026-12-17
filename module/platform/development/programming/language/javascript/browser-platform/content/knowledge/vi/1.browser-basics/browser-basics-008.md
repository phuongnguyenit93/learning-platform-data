# Đường dẫn tương đối, base URL và phân giải tài nguyên

> **Trọng tâm:** Từ một chuỗi đường dẫn, xác định đúng base và URL kết quả trước khi chẩn đoán việc tải tài nguyên. **Nguyên tắc cốt lõi:** tài nguyên gắn với tài liệu, module và stylesheet có thể dùng những mốc khác nhau; URL được phân giải thành công vẫn chưa chứng minh yêu cầu đã thành công.

## Mục tiêu học tập

- Tính URL kết quả từ tham chiếu tương đối, query và fragment với một base HTTP(S) cụ thể.
- Phân biệt địa chỉ tài liệu, base tài liệu và URL của module khi đọc cùng một đoạn mã.
- Chọn mốc tường minh cho tài nguyên cần di chuyển cùng module hoặc cùng ứng dụng.
- Đối chiếu URL dự kiến với Request URL, status và nội dung phản hồi trong Network.
- Thiết kế phép thử triển khai dưới đường dẫn con và xử lý dữ liệu hoặc tài nguyên không hợp lệ.

Một ảnh tồn tại trong thư mục dự án nhưng trình duyệt vẫn nhận `404`. Một tệp JavaScript tải được, còn `fetch("./data.json")` viết bên trong nó lại tìm dữ liệu cạnh trang HTML. Một ứng dụng hoạt động ở `/` nhưng mất tài nguyên khi được triển khai dưới `/academy/`. Những tình huống này cần được giải thích bằng **URL đầu vào, base URL và nơi sử dụng URL**, không bằng vị trí đang mở trong trình soạn thảo.

Bài học thuộc nền tảng JavaScript trong trình duyệt. Mục tiêu thực hành là lần từ chuỗi đường dẫn trong mã tới địa chỉ trình duyệt thực sự dùng, rồi chọn cách gắn tài nguyên với trang hoặc module cho đúng chủ đích.

## 1. Trình duyệt phân giải URL, không dò cây thư mục dự án

Xét tài liệu đang được phục vụ ở địa chỉ giả định:

```text
https://learn.example/academy/browser/index.html?lang=vi#intro
```

Phân biệt ba loại dữ kiện:

- **Chuỗi đầu vào:** ví dụ `./images/dom.svg`, chưa tự mô tả đầy đủ đích.
- **Base URL:** địa chỉ dùng làm mốc khi phân giải chuỗi tương đối.
- **URL kết quả:** ví dụ `https://learn.example/academy/browser/images/dom.svg`.

Kết quả này vẫn chỉ là địa chỉ. Việc tạo được URL không chứng minh máy chủ có tài nguyên, cho phép truy cập hoặc trả về đúng loại nội dung.

Với URL HTTP(S) có đường dẫn phân cấp, có thể quan sát thuật toán qua `new URL(input, base)`. Đừng tự ghép chuỗi bằng `base + input` hoặc coi `..` là một lệnh thay đổi thư mục làm việc của JavaScript. [URL Standard](https://url.spec.whatwg.org/) quy định việc phân tích và chuẩn hóa URL; máy chủ quyết định địa chỉ đó ánh xạ tới tệp hay tuyến xử lý nào.

```js
const base = "https://learn.example/academy/browser/index.html?lang=vi#intro";
const result = new URL("./images/dom.svg", base);

console.log(result.href);
// https://learn.example/academy/browser/images/dom.svg
console.log(result.pathname);
// /academy/browser/images/dom.svg
```

Đoạn mã trên chỉ tính toán địa chỉ, không tải ảnh. Khi chẩn đoán `404`, so sánh `result.href` với địa chỉ mà máy chủ phải cung cấp trước khi sửa tên tệp ngẫu nhiên.

## 2. Đọc hình dạng tham chiếu và dấu gạch chéo cuối base

Dùng cùng base của phần trước để tự đối chiếu:

| Chuỗi đầu vào | URL kết quả |
| --- | --- |
| `images/dom.svg` | `https://learn.example/academy/browser/images/dom.svg` |
| `./images/dom.svg` | `https://learn.example/academy/browser/images/dom.svg` |
| `../shared/dom.svg` | `https://learn.example/academy/shared/dom.svg` |
| `/shared/dom.svg` | `https://learn.example/shared/dom.svg` |
| `?lang=en` | `https://learn.example/academy/browser/index.html?lang=en` |
| `#exercise` | `https://learn.example/academy/browser/index.html?lang=vi#exercise` |
| `https://assets.example/dom.svg` | `https://assets.example/dom.svg` |

Đây là các kết quả có thể kiểm chứng trực tiếp:

```js
const base = "https://learn.example/academy/browser/index.html?lang=vi#intro";
const inputs = [
  "images/dom.svg",
  "./images/dom.svg",
  "../shared/dom.svg",
  "/shared/dom.svg",
  "?lang=en",
  "#exercise",
  "https://assets.example/dom.svg"
];

console.table(inputs.map(input => ({
  input,
  resolved: new URL(input, base).href
})));
```

### Mốc có và không có dấu `/` cuối khác nhau

```js
console.log(new URL("lesson.html", "https://learn.example/academy/browser").href);
// https://learn.example/academy/lesson.html

console.log(new URL("lesson.html", "https://learn.example/academy/browser/").href);
// https://learn.example/academy/browser/lesson.html
```

Ở trường hợp đầu, `browser` là đoạn đường dẫn cuối được thay thế khi phân giải tên mới. Ở trường hợp sau, tên mới được đặt sau đường dẫn kết thúc bằng `/`. Trình phân giải không hỏi máy chủ liệu `browser` thực chất là thư mục hay tuyến ứng dụng. Vì vậy, một redirect từ `/academy/browser` sang `/academy/browser/` có thể làm thay đổi mốc của những tham chiếu tiếp theo trong tài liệu được phục vụ.

`/shared/dom.svg` là đường dẫn bắt đầu ở gốc của URL cùng scheme và authority của base, **không** có nghĩa là gốc của repository hoặc gốc của ứng dụng triển khai dưới `/academy/`.

Chuỗi bắt đầu bằng `//assets.example/dom.svg` còn có thể chọn host khác và giữ scheme của base. Trong mã ứng dụng mới, nên dùng địa chỉ HTTPS rõ ràng cho tài nguyên ngoài thay vì để người đọc nhầm nó với đường dẫn cùng ứng dụng.

### Query và fragment là các thành phần riêng

Nếu muốn thêm tham số tìm kiếm, hãy thao tác trên URL đã chọn:

```js
const target = new URL("./search.html", "https://learn.example/academy/");
target.searchParams.set("q", "DOM & sự kiện");
target.hash = "results";
console.log(target.href);
// https://learn.example/academy/search.html?q=DOM+%26+s%E1%BB%B1+ki%E1%BB%87n#results
```

Ở đây `&` thuộc dữ liệu tìm kiếm, không phải dấu phân tách do mã tự nối. Khi đọc lại giá trị, dùng `target.searchParams.get("q")`. Không mã hóa nguyên URL bằng `encodeURIComponent()` rồi đưa kết quả vào `href`: thao tác đó biến cả các dấu phân cách cấu trúc thành dữ liệu.

## 3. Base của tài liệu: `document.URL` và `document.baseURI`

Trong trang HTML HTTP(S) thông thường không có `<base href>`, `document.baseURI` dùng mốc của tài liệu. Tuy nhiên, **địa chỉ của tài liệu** và **mốc phân giải URL của tài liệu** không phải lúc nào cũng giống nhau.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tra cứu đường dẫn</title>
  <base href="https://learn.example/academy/">
</head>
<body>
  <a id="lesson" href="browser/dom.html">Mở bài DOM</a>
</body>
</html>
```

Giả sử HTML này được phục vụ ở `https://learn.example/preview/index.html`, hãy quan sát trong Console:

```js
const link = document.querySelector("#lesson");
console.table({
  documentURL: document.URL,
  baseURI: document.baseURI,
  rawHref: link.getAttribute("href"),
  resolvedHref: link.href
});
```

Kết quả đáng chú ý:

- `document.URL` vẫn là địa chỉ của tài liệu đang xem.
- `document.baseURI` là `https://learn.example/academy/`.
- `getAttribute("href")` trả chuỗi `browser/dom.html` đang lưu trong thuộc tính.
- `link.href` trả địa chỉ đã phân giải: `https://learn.example/academy/browser/dom.html`.

[`<base>` trong HTML Standard](https://html.spec.whatwg.org/multipage/semantics.html#the-base-element) cho phép cấu hình mốc này. Tài liệu hợp lệ chỉ nên có một `<base>`; nếu có nhiều phần tử mang `href`, mốc của phần tử đầu tiên được dùng. Khi có `href`, đặt nó trước những phần tử khác chứa thuộc tính URL. Không dùng `<base>` như một bản vá cục bộ cho duy nhất một ảnh: nó có thể tác động nhiều liên kết, script và yêu cầu dùng mốc tài liệu.

Một liên kết `href="#exercise"` cũng được phân giải với base. Nếu base chỉ sang tài liệu khác, nhấn liên kết có thể điều hướng sang tài liệu đó kèm fragment, chứ không chỉ cuộn trong trang đang xem. Khi thiết kế điều hướng nội trang, hãy kiểm tra URL đầy đủ của liên kết sau khi ứng dụng cấu hình base.

Bài này dùng tài liệu HTTP(S) được tải bình thường. Các tài liệu như `about:blank` hoặc `srcdoc` có quy tắc fallback riêng; không lấy tên URL hiển thị của chúng để suy ra mọi base.

## 4. Cùng một chuỗi nhưng khác nơi dùng thì khác mốc

Giả định trang ở `/academy/index.html`, module ở `/academy/scripts/main.js`, stylesheet ngoài ở `/academy/styles/site.css`, không có import map làm thay đổi các tên module bên dưới.

| Nơi dùng `./data.json` hoặc tài nguyên tương đối | Mốc cần xem |
| --- | --- |
| Thuộc tính `src` hoặc `href` của phần tử HTML | Base của tài liệu chứa phần tử |
| `fetch("./data.json")` chạy trong Window | API base URL của môi trường trang, không tự đổi sang thư mục chứa tệp JS |
| `import "./helper.js"` trong module ngoài | URL của module nhập nó, có tính tới cơ chế phân giải module |
| `new URL("./data.json", import.meta.url)` trong module | URL module được truyền tường minh vào constructor |
| `url("./background.svg")` trong stylesheet ngoài | URL của stylesheet đó |

[Fetch Standard](https://fetch.spec.whatwg.org/#dom-request) phân giải chuỗi đầu vào của `Request` bằng API base URL của môi trường liên quan. Việc chuyển mã từ script inline sang tệp `.js` không tự chuyển mốc của `fetch()` sang thư mục tệp đó.

```js
// Mã nằm tại /academy/scripts/main.js và được trang /academy/index.html chạy.
console.log(new URL("./data.json", document.baseURI).href);
// Trong giả định này: https://learn.example/academy/data.json

console.log(new URL("./data.json", import.meta.url).href);
// Trong module ngoài đó: https://learn.example/academy/scripts/data.json
```

[`import.meta.url` theo HTML Standard](https://html.spec.whatwg.org/multipage/webappapis.html) cung cấp URL mốc của module hiện hành. Dùng nó khi tài nguyên thuộc về chính module:

```js
const dictionaryURL = new URL("../data/dictionary.json", import.meta.url);
const response = await fetch(dictionaryURL);
```

`new URL()` là phép phân giải URL chung, không thay thế cơ chế import map. Ví dụ, tên trần `course-tools` có thể cần import map để nhập như module; `new URL("course-tools", import.meta.url)` lại tính một URL giống tên tệp tương đối. Không dùng hai phép đó thay thế tùy ý cho nhau.

Với CSS, [CSS Values and Units](https://www.w3.org/TR/css-values-4/#relative-urls) quy định URL tương đối trong stylesheet ngoài lấy mốc từ stylesheet, không từ trang được tạo kiểu. Nếu `site.css` ở `/academy/styles/site.css` chứa `url("../images/paper.svg")`, đích là `/academy/images/paper.svg`. Khi di chuyển stylesheet sang thư mục khác, cần xét lại quan hệ này, ngay cả khi HTML không đổi.

### Sơ đồ chọn mốc và kiểm chứng tài nguyên

```mermaid
flowchart TD
    A["Chuỗi tham chiếu trong mã"] --> B{"Được dùng ở đâu?"}
    B -->|"HTML hoặc Fetch của trang"| C["Xác định base của tài liệu hoặc môi trường"]
    B -->|"Tài nguyên gắn với module"| D["Chọn import.meta.url tường minh"]
    B -->|"URL trong CSS ngoài"| E["Xác định URL stylesheet"]
    C --> F["Phân giải bằng cơ chế tương ứng"]
    D --> F
    E --> F
    F --> G["Đối chiếu URL đầy đủ với đích dự kiến"]
    G --> H["Quan sát yêu cầu trong Network"]
    H --> I["Kiểm tra status và loại nội dung"]
    I --> J["Kiểm tra dữ liệu rồi cập nhật giao diện"]
```

Sơ đồ phân biệt quyết định về mốc với kiểm chứng phản hồi. Ví dụ danh mục ở dưới chọn nhánh module để định vị JSON, nhưng vẫn phải kiểm tra HTTP và schema trước khi dựng các liên kết.

## 5. Sản phẩm mẫu: danh mục bài học triển khai dưới một đường dẫn con

### Bối cảnh và bố trí tệp

Tạo bản thử nghiệm với cấu trúc sau trong một thư mục học tập riêng, phục vụ nó bằng máy chủ HTTP tĩnh đang dùng trong môi trường phát triển. Không mở trang bằng `file://`.

```text
lab/
  catalog/
    index.html
    scripts/
      main.js
    data/
      catalog.json
    lessons/
      dom.html
      events.html
```

Nếu máy chủ phục vụ thư mục chứa `lab`, trang thử nghiệm có địa chỉ như `http://localhost:8000/lab/catalog/index.html`. Có thể dùng cổng khác; tất cả tệp trong ví dụ phải nằm dưới cùng mốc triển khai tương ứng.

Ứng dụng cần tải danh sách, dựng liên kết tới hai bài, hiển thị các mốc URL để kiểm tra và báo lỗi rõ khi dữ liệu không hợp lệ. Dữ liệu là dữ liệu giả định dùng cho thực hành.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh mục bài trình duyệt</title>
  <script type="module" src="./scripts/main.js"></script>
</head>
<body>
  <main>
    <h1>Danh mục bài học</h1>
    <button id="reload" type="button">Tải lại danh mục</button>
    <p id="status" role="status">Chưa tải dữ liệu.</p>
    <ul id="lessons"></ul>
    <h2>Các mốc URL</h2>
    <pre id="diagnostics"></pre>
  </main>
</body>
</html>
```

### Tệp `scripts/main.js`

```js
const button = document.querySelector("#reload");
const status = document.querySelector("#status");
const list = document.querySelector("#lessons");
const diagnostics = document.querySelector("#diagnostics");

if (!button || !status || !list || !diagnostics) {
  throw new Error("Trang thiếu thành phần bắt buộc của danh mục.");
}

const appRoot = new URL("../", import.meta.url);
const dataURL = new URL("../data/catalog.json", import.meta.url);

function validateCatalog(value) {
  if (!Array.isArray(value) || value.length > 100) {
    throw new Error("Danh mục phải là mảng tối đa 100 bài.");
  }

  return value.map((item, index) => {
    if (
      !item ||
      typeof item.title !== "string" ||
      !item.title.trim() ||
      typeof item.path !== "string" ||
      !/^lessons\/[a-z0-9-]+\.html$/.test(item.path)
    ) {
      throw new Error(`Bài thứ ${index + 1} không đúng định dạng.`);
    }

    return {
      title: item.title.trim(),
      href: new URL(item.path, appRoot).href
    };
  });
}

function showDiagnostics() {
  diagnostics.textContent = JSON.stringify({
    documentURL: document.URL,
    documentBase: document.baseURI,
    moduleURL: import.meta.url,
    appRoot: appRoot.href,
    catalogURL: dataURL.href
  }, null, 2);
}

async function loadCatalog() {
  if (button.disabled) return;
  button.disabled = true;
  status.textContent = "Đang tải danh mục.";
  list.replaceChildren();
  showDiagnostics();

  try {
    const response = await fetch(dataURL);
    if (!response.ok) {
      throw new Error(`Máy chủ trả HTTP ${response.status}.`);
    }

    const entries = validateCatalog(await response.json());
    const fragment = document.createDocumentFragment();

    for (const entry of entries) {
      const li = document.createElement("li");
      const link = document.createElement("a");
      link.textContent = entry.title;
      link.href = entry.href;
      li.append(link);
      fragment.append(li);
    }

    list.replaceChildren(fragment);
    status.textContent = entries.length
      ? `Đã tải ${entries.length} bài.`
      : "Danh mục chưa có bài học.";
  } catch (error) {
    console.error("Không tải được danh mục", {
      url: dataURL.href,
      error
    });
    status.textContent = "Không tải được danh mục. Kiểm tra Console và Network.";
  } finally {
    button.disabled = false;
  }
}

button.addEventListener("click", loadCatalog);
loadCatalog();
```

### Tệp `data/catalog.json`

```json
[
  { "title": "Đọc cây DOM", "path": "lessons/dom.html" },
  { "title": "Xử lý sự kiện", "path": "lessons/events.html" }
]
```

### Tệp `lessons/dom.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đọc cây DOM</title>
</head>
<body>
  <h1>Đọc cây DOM</h1>
  <p>Đây là trang đích dùng để kiểm tra liên kết của danh mục.</p>
  <a href="../index.html">Về danh mục</a>
</body>
</html>
```

### Tệp `lessons/events.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Xử lý sự kiện</title>
</head>
<body>
  <h1>Xử lý sự kiện</h1>
  <p>Đây là trang đích thứ hai của dữ liệu thực hành.</p>
  <a href="../index.html">Về danh mục</a>
</body>
</html>
```

### Kiểm tra luồng thành công

1. Mở đúng `lab/catalog/index.html` qua HTTP. Vùng trạng thái phải báo hai bài.
2. Kiểm tra `moduleURL` kết thúc bằng `/lab/catalog/scripts/main.js` và `catalogURL` bằng `/lab/catalog/data/catalog.json`.
3. Trong Network, tìm yêu cầu JSON và đối chiếu **Request URL**, không chỉ cột tên `catalog.json`.
4. Kiểm tra hai liên kết trỏ tới `/lab/catalog/lessons/dom.html` và `/lab/catalog/lessons/events.html`.
5. Mở từng liên kết, sau đó dùng “Về danh mục”. Hai chiều điều hướng đều phải đúng.
6. Sao chép nguyên `catalog/` sang vị trí khác dưới máy chủ, chẳng hạn `/lab/courses/`, rồi mở `index.html` ở vị trí mới. Các mốc từ module phải đi theo thư mục mới; mã không hard-code `/lab/catalog/`.

### Vì sao chọn thiết kế này?

- **Tài nguyên đi cùng module được định vị từ `import.meta.url`.** Tệp JSON vẫn là anh em của `scripts/` khi toàn bộ ứng dụng được dời sang một đường dẫn con khác.
- **Liên kết bài học dùng `appRoot` đã chọn rõ.** Chuỗi trong JSON có hợp đồng cụ thể: `lessons/<slug>.html`, không phải URL tùy ý. Sau khi kiểm tra định dạng, `new URL()` đảm nhiệm phân giải, thay vì ghép host và pathname bằng tay.
- **Hiển thị mốc URL trước khi tải.** Người kiểm thử có bằng chứng về tài nguyên dự kiến ngay cả khi yêu cầu thất bại. Cần tách “tính sai URL” khỏi “URL đúng nhưng máy chủ trả lỗi”.
- **Dựng danh sách sau khi kiểm tra toàn bộ dữ liệu.** Một dòng sai không để lại danh mục nửa đúng nửa hỏng. Tiêu đề được ghi bằng `textContent`, không diễn giải thành HTML.

### Nhánh lỗi có thể tái hiện

Trong bản sao thử nghiệm, đổi tên `catalog.json` thành `catalog-old.json` nhưng không đổi mã. Nhấn “Tải lại”: không có liên kết cũ còn trên trang, trạng thái báo lỗi và Console ghi URL đã yêu cầu. Nếu máy chủ trả `404`, lỗi HTTP được phát hiện trước khi phân tích JSON. Nếu máy chủ dùng fallback và trả HTML với trạng thái `200`, việc đọc JSON sẽ thất bại và vẫn đi vào nhánh báo lỗi. Hãy mở Response trong Network để phân biệt hai tình huống.

Khôi phục tên JSON, thay một `path` thành `dom.html`. Quy tắc dữ liệu của ví dụ không cho phép giá trị này, nên việc kiểm tra phải báo lỗi thay vì âm thầm tạo một liên kết cạnh `index.html`. Khi đưa `path` về `lessons/dom.html`, danh sách hoạt động lại.

Để quan sát tác động của base mà không làm sai URL tải module từ đầu, hãy **đợi ứng dụng đã tải xong**, rồi chỉ trong bản thử nghiệm thêm base qua Console:

```js
const experimentBase = document.createElement("base");
experimentBase.href = new URL("../", document.URL).href;
document.head.prepend(experimentBase);
console.log(document.URL, document.baseURI);
```

Nhấn “Tải lại danh mục”. `documentBase` thay đổi, nhưng `moduleURL`, `appRoot` và `catalogURL` của module đã tải vẫn giữ mốc đã dùng. Không biến thao tác chẩn đoán này thành cách cấu hình production; base thật nên được khai báo đúng từ HTML đầu vào. Kết thúc thử nghiệm bằng `experimentBase.remove()` hoặc tải lại trang gốc.

## 6. Chẩn đoán theo thứ tự: chuỗi, mốc, URL, phản hồi

Với một tài nguyên lỗi, thu thập đủ bốn dữ kiện sau:

1. Chuỗi gốc trong HTML, CSS hoặc JavaScript là gì?
2. Cơ chế đang dùng lấy base từ đâu?
3. URL đã phân giải và URL Network yêu cầu có khớp dự kiến không?
4. Máy chủ thực sự trả status, Content-Type và nội dung gì?

Ví dụ ở trang `/academy/unit/index.html`, dòng `<script src="/scripts/main.js">` không có nghĩa “lấy script trong academy”. Nó chọn `/scripts/main.js` ở gốc host. Nếu Network xác nhận yêu cầu này, việc sửa CORS hay thêm thời gian chờ không thể chuyển nó thành `/academy/scripts/main.js`.

Ngược lại, một request đã tới đúng URL nhưng bị máy chủ từ chối, bị chính sách trang chặn hoặc trả MIME không phù hợp cần được xử lý ở lớp tương ứng. `new URL()` không cấp quyền truy cập, không kiểm tra sự tồn tại của tệp và không vượt qua các chính sách của trình duyệt.

Không kết luận chỉ bằng mã `200`: máy chủ phát ứng dụng một trang có thể trả HTML cho một đường dẫn JSON hoặc JavaScript không tồn tại. Đọc Response và Content-Type. Không dùng `mode: "no-cors"` để sửa một đường dẫn sai; mã cần đọc JSON sẽ không có phản hồi đọc được như mong muốn.

Khi lỗi chỉ xuất hiện sau điều hướng ứng dụng, ghi lại cả `document.URL` lẫn `document.baseURI` tại thời điểm tạo yêu cầu. Nếu ứng dụng dùng History API hoặc cấu hình `<base>`, URL gốc của tài liệu có thể không còn là giả định đúng cho mọi thao tác về sau. Tài nguyên gắn với module nên có mốc tường minh thay vì phụ thuộc tình cờ vào tuyến hiện tại.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đặt `fetch("./data.json")` vào `scripts/main.js` rồi chờ request đến `scripts/data.json`. | Vị trí tệp JS không tự trở thành base của Fetch trong Window; request có thể đến cạnh tài liệu. | Khi JSON đi cùng module, truyền `new URL("./data.json", import.meta.url)`; kiểm tra URL đầy đủ trong Network. |
| Dùng `/data/catalog.json` cho ứng dụng đặt dưới `/training/browser/`. | Dấu `/` đầu chọn gốc host, nên môi trường mới có thể nhận 404 hoặc dữ liệu của ứng dụng khác. | Chọn hợp đồng mốc cho ứng dụng và dựng URL từ `appRoot`; chạy phép thử di chuyển cả thư mục dưới đường dẫn con. |
| Xem base `https://learn.example/course` như `https://learn.example/course/`. | Với tên tương đối mới, đoạn cuối của base không có slash bị thay thế; URL đi lên một mức so với dự kiến. | Đọc kết quả `new URL()` và chuẩn hóa URL triển khai hoặc redirect theo cấu hình máy chủ, không dựa vào tên thư mục trong editor. |
| Thêm `<base>` để sửa một ảnh rồi bỏ qua các liên kết khác. | Base có phạm vi ở tài liệu, có thể đổi đích liên kết, script và URL nội trang. | Kiểm tra `document.baseURI` và từng `element.href/src`; nếu chỉ một tài nguyên cần mốc riêng, dùng URL tường minh cho tài nguyên ấy. |
| Chỉ xem `getAttribute("href")` rồi kết luận đích tải đúng. | Thuộc tính giữ chuỗi đầu vào; nó chưa cho thấy URL đã phân giải theo base hiện tại. | Ghi cả giá trị gốc lẫn thuộc tính `href` của liên kết và đối chiếu với điều hướng thực tế. |
| Thấy HTTP 200 nên dùng ngay phản hồi như JSON hoặc JavaScript. | Máy chủ có thể trả trang HTML fallback cho một tuyến tài nguyên không tồn tại; status không bảo đảm loại nội dung. | Đọc Response và Content-Type; báo lỗi đọc JSON riêng, sửa tuyến máy chủ hoặc URL thật thay vì đổi chế độ Fetch. |
| Dùng `new URL("course-tools", import.meta.url)` thay cho việc phân giải một tên module trần. | URL constructor không áp dụng import map; kết quả có thể là tên tệp không liên quan đến ánh xạ module. | Dùng cơ chế import cho module theo cấu hình import map; dùng URL constructor khi hợp đồng đầu vào thực sự là tham chiếu URL. |

## Bài thực hành

Hãy ghi dự đoán trước khi chạy Console hoặc mở Network.

1. Cho base `https://learn.example/course/unit/index.html?view=compact`, tính URL của `../images/chart.svg`, `/images/chart.svg`, `?view=full` và `#practice`. Giải thích mỗi kết quả dựa trên thành phần nào được giữ lại.
2. Một trang ở `/course/index.html` tải `/assets/main.js`. Trong module, so sánh `new URL("./data.json", document.baseURI)` với `new URL("./data.json", import.meta.url)`. Viết địa chỉ JSON mà mỗi biểu thức hướng tới, giả định không có `<base>`.
3. Với ví dụ danh mục, tạo dữ liệu `[]`, dữ liệu JSON sai cú pháp và đường dẫn bài sai hợp đồng. Ghi lại kết quả giao diện, URL yêu cầu và nguyên nhân thuộc lớp URL, HTTP, cú pháp dữ liệu hay schema.
4. Dời toàn bộ ứng dụng từ `/lab/catalog/` sang `/training/browser/`. Chỉ ra các đường dẫn vẫn đúng, rồi giải thích vì sao một phiên bản dùng `/data/catalog.json` sẽ không tự đi theo thư mục mới.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Lần lượt là `/course/images/chart.svg`, `/images/chart.svg`, `/course/unit/index.html?view=full` và `/course/unit/index.html?view=compact#practice`, cùng scheme và host ban đầu. Mỗi dạng tham chiếu chọn phần được thay thế khác nhau.
2. Mốc tài liệu hướng tới `/course/data.json`; mốc module hướng tới `/assets/data.json`. Vị trí câu lệnh không làm `document.baseURI` biến thành URL module.
3. Với trang ví dụ ở `http://localhost:8000/lab/catalog/index.html`, cả ba lượt vẫn yêu cầu `http://localhost:8000/lab/catalog/data/catalog.json`. Mảng rỗng hợp lệ làm danh sách trống và báo “Danh mục chưa có bài học.” JSON sai cú pháp thất bại khi đọc dữ liệu; một `path` như `dom.html` thất bại ở kiểm tra schema sau khi parse. Hai lỗi sau đều làm danh sách trống, hiện thông báo không tải được và mở lại nút. Nếu HTTP thành công ở cả ba lượt thì nguyên nhân nằm ở nội dung hoặc schema, không phải chỉ vì URL sai; đối chiếu URL và Response để kết luận.
4. Các quan hệ `./scripts/main.js`, `../data/catalog.json` từ module, `lessons/<slug>.html` từ `appRoot` và `../index.html` ở trang đích vẫn đi theo bố trí tương đối. Ở vị trí mới, script nằm tại `/training/browser/scripts/main.js`, JSON tại `/training/browser/data/catalog.json`, hai bài tại `/training/browser/lessons/dom.html` và `/training/browser/lessons/events.html`; liên kết quay lại về `/training/browser/index.html`. Dấu `/` đầu của `/data/catalog.json` chọn gốc host, không chọn thư mục ứng dụng.

</details>

## Câu hỏi tự kiểm tra

1. Khi `new URL()` trả về một URL hợp lệ, điều gì vẫn chưa được kiểm chứng về tài nguyên?
2. Vì sao `new URL("lesson.html", "https://learn.example/course")` không cho cùng kết quả với base kết thúc bằng `/course/`?
3. Sau khi thêm `<base href="https://learn.example/assets/">`, `document.URL` có phải đổi theo không? Vì sao chuỗi `href` trong HTML và thuộc tính `link.href` có thể khác nhau?
4. Chuyển một câu lệnh Fetch từ script inline sang module ngoài có tự làm request tương đối đi theo thư mục module không?
5. Di chuyển riêng stylesheet ngoài sang một thư mục khác có thể ảnh hưởng ảnh nền của nó dù tài liệu HTML giữ nguyên URL không?
6. Nếu một import map ánh xạ tên `course-tools`, vì sao không nên suy rằng `new URL("course-tools", import.meta.url)` sẽ trả URL của ánh xạ đó?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Chưa biết tài nguyên có tồn tại, được phép truy cập, trả status thành công hay chứa đúng dữ liệu. Phân giải URL là bước tính địa chỉ, không phải kiểm chứng phản hồi.
2. Base không có slash cuối có đoạn đường dẫn cuối được thay thế bởi tên mới, cho `https://learn.example/lesson.html`. Với `/course/`, tên mới được đặt sau thư mục ấy, cho `https://learn.example/course/lesson.html`.
3. Không. `document.URL` là địa chỉ của tài liệu, còn base điều khiển việc phân giải tham chiếu; `getAttribute("href")` cho chuỗi lưu trong thuộc tính, `link.href` biểu diễn URL đã phân giải.
4. Không. Fetch của trang vẫn sử dụng mốc môi trường phù hợp; khi dữ liệu đi cùng module, phải biểu đạt lựa chọn ấy bằng một URL dựng từ `import.meta.url`.
5. Có. Tham chiếu ảnh tương đối trong stylesheet ngoài lấy mốc từ stylesheet, nên di chuyển riêng CSS có thể đổi URL ảnh; cần giữ quan hệ tệp hoặc sửa tham chiếu.
6. Hai cơ chế có hợp đồng khác nhau. Import map tham gia phân giải module specifier, trong khi constructor URL xử lý chuỗi ấy như tham chiếu URL theo base được truyền vào.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ chuỗi đầu vào, nơi sử dụng và base của từng tài nguyên cần kiểm thử.
- [ ] Kiểm tra base có hoặc không có slash cuối bằng một URL kết quả cụ thể.
- [ ] Không dùng đường dẫn gốc host khi tài nguyên phải đi cùng thư mục triển khai.
- [ ] Tài nguyên gắn với module được dựng từ mốc module, không phụ thuộc tuyến trang một cách ngầm định.
- [ ] Đối chiếu thuộc tính URL gốc với URL đã phân giải và Request URL.
- [ ] Kiểm tra tác động của base lên script, liên kết thông thường và fragment trong tài liệu.
- [ ] Kiểm tra riêng URL ảnh tương đối trong stylesheet ngoài khi di chuyển CSS.
- [ ] Thử danh mục rỗng, JSON sai cú pháp và đường dẫn bài sai schema; giao diện không giữ liên kết cũ.
- [ ] Khi nhận HTTP 200, vẫn xác nhận phản hồi đúng loại dữ liệu mong muốn.
- [ ] Di chuyển toàn bộ ví dụ sang một đường dẫn con khác và kiểm tra cả đường đi lẫn liên kết quay lại.

## Ghi nhớ

Khi thấy chuỗi tương đối, câu hỏi đầu tiên là **“tương đối với mốc nào?”**. Sau đó dùng API để quan sát URL kết quả và dùng Network để kiểm tra việc tải thực tế. Chọn `document.baseURI` cho tài nguyên cố ý gắn với tài liệu, chọn `import.meta.url` khi tài nguyên đi cùng module, và đừng coi việc phân giải URL thành công là bằng chứng tài nguyên đã tồn tại hay đã tải được.

## Tài liệu tham khảo

- [WHATWG URL Standard](https://url.spec.whatwg.org/) — tra cách phân giải URL tương đối, constructor `URL` và thao tác query qua `URLSearchParams`.
- [WHATWG HTML Standard: The base element](https://html.spec.whatwg.org/multipage/semantics.html#the-base-element) — tra cách khai báo base cho tài liệu và quy tắc phần tử base đầu tiên có `href`.
- [WHATWG HTML Standard: URLs and fetching](https://html.spec.whatwg.org/multipage/urls-and-fetching.html) — tra mốc URL của tài liệu và việc phân giải URL theo môi trường.
- [WHATWG HTML Standard: Web application APIs](https://html.spec.whatwg.org/multipage/webappapis.html) — tra `import.meta.url`, base của module và module specifier resolution.
- [WHATWG Fetch Standard: Request class](https://fetch.spec.whatwg.org/#dom-request) — tra cách chuỗi đầu vào được phân giải theo API base URL trước khi thực hiện yêu cầu.
- [W3C CSS Values and Units: Relative URLs](https://www.w3.org/TR/css-values-4/#relative-urls) — tra mốc của URL trong stylesheet ngoài và stylesheet nhúng; tài liệu này là bản Working Draft.
