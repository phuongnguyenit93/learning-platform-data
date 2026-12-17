# Lần theo đường dẫn import từ module gọi đến URL thực tế bằng import.meta.url và import map

> **Trọng tâm:** Lần ngược từ module chứa câu import để giải thích URL được chọn, thay vì đoán từ URL của trang hay thư mục dự án. **Nguyên tắc cốt lõi:** phân giải tên, tải tài nguyên và đánh giá module là ba bước khác nhau; import map chỉ thay đổi bước chọn module, không bảo đảm các bước sau thành công.

## Mục tiêu học tập

- Tính URL của import tương đối từ URL module gọi, không nhầm với base tài liệu.
- Phân biệt `new URL()`, `import.meta.resolve()` và `import()` bằng bằng chứng mà từng thao tác cung cấp.
- Thiết kế quy tắc import map khớp chính xác, tiền tố và scope cho hai nhóm module.
- Lập bảng dấu vết gồm module gọi, specifier, quy tắc map và URL thực tế trong Network.
- Chẩn đoán riêng lỗi phân giải, HTTP, MIME, export và dữ liệu mà không sửa alias tùy tiện.

Một lỗi tải module thường bị mô tả là “đường dẫn đúng mà trình duyệt vẫn không tìm thấy”. Để kiểm tra nhận định đó, cần ghi được ba dữ kiện: module nào đang import, chuỗi specifier là gì và URL cuối cùng được yêu cầu là URL nào. Tên file trên ổ đĩa chưa trả lời đủ ba câu hỏi.

Bài học thuộc phần JavaScript trong trình duyệt. Ta dùng một ứng dụng học tập nhỏ để phân biệt đường dẫn của tài liệu, đường dẫn của module và bí danh trong import map; sau đó đối chiếu phép suy luận với Console và Network. Các ví dụ chạy bằng native ES modules qua máy chủ HTTP tĩnh, không dùng bundler hay cơ chế tìm package của Node.js.

## 1. Bắt đầu từ module đang chứa câu import

Trong câu lệnh dưới đây, `"./utils/score.js"` là **module specifier**. Nó là đầu vào của quá trình phân giải, chưa phải một đường dẫn tuyệt đối:

```js
import { score } from "./utils/score.js";
```

Giả sử trình duyệt đang chạy module ở URL `https://learn.example/course/src/main.js`, không có quy tắc import map ghi đè URL này. Kết quả cần kiểm tra là `https://learn.example/course/src/utils/score.js`, không phải `https://learn.example/course/utils/score.js`.

Hãy tách hai cạnh tải:

| Cạnh cần lần theo | Đầu vào | Điểm neo cần kiểm tra |
| --- | --- | --- |
| HTML nạp module điểm vào | Thuộc tính `src` của `script type="module"` | Base URL của tài liệu |
| Module ngoài import module khác | Chuỗi trong `import` hoặc `import()` | Module đang chứa câu import, có xét import map |

Điều này giải thích một lỗi thường gặp: đổi vị trí file `main.js` nhưng giữ nguyên các import tương đối trong file. Trang HTML vẫn tìm được `main.js` nhờ `src` mới, trong khi các cạnh phụ thuộc phía dưới đã chuyển sang vị trí khác.

Có ba nhóm specifier hữu ích khi chẩn đoán:

- Tương đối: `./view.js`, `../shared/format.js`.
- URL bắt đầu ở gốc origin hoặc URL tuyệt đối: `/assets/view.js`, `https://static.example/assets/view.js`.
- Tên không phải dạng đường dẫn trên: `course-format`, `@ui/preview.js`. Đây thường được gọi là bare specifier; trong ví dụ native browser, chúng cần quy tắc phù hợp trong import map.

Không dựa vào giả định rằng trình duyệt sẽ tự thử `.js`, tìm `index.js` hoặc đọc `package.json` như một công cụ xây dựng. Nếu máy chủ có quy tắc rewrite riêng, URL không có đuôi có thể trả về JavaScript; đó là hợp đồng của máy chủ, không phải phép tìm file mặc định của native module loader. Có thể đối chiếu phạm vi của cơ chế này trong [HTML Standard: module specifier resolution](https://html.spec.whatwg.org/multipage/webappapis.html#module-specifier-resolution).

## 2. import.meta.url cho biết “module này ở đâu”

`import.meta` chỉ dùng trong module. Với module ngoài được trình duyệt tải, `import.meta.url` cho phép quan sát URL của chính module đó, gồm cả query hoặc fragment nếu có. Đây không phải URL của trang trên thanh địa chỉ và cũng không phải đường dẫn hệ thống file.

Đặt mã chẩn đoán vào đúng module cần kiểm tra:

```js
console.table({
  documentUrl: document.URL,
  documentBase: document.baseURI,
  currentModule: import.meta.url,
  sibling: new URL("./helper.js", import.meta.url).href,
});
```

Nếu trang là `https://learn.example/dashboard/index.html` nhưng module nằm ở `https://learn.example/assets/widgets/main.js`, thì `sibling` là `https://learn.example/assets/widgets/helper.js`. Giá trị không đổi sang `/dashboard/helper.js` chỉ vì người học đang đứng ở trang dashboard.

Trong module inline, không có một file JavaScript ngoài riêng để lấy làm neo; HTML xác định base URL của module từ base URL tài liệu khi tạo module. Vì vậy khi thử trong `script type="module"` inline, cần ghi cả `document.baseURI`, nhất là khi trang có phần tử `base`. Không suy kết quả của module ngoài từ một thử nghiệm inline khác bối cảnh.

Đối với tài nguyên đi cùng module, có thể dựng URL tường minh:

```js
const dataUrl = new URL("./data/course.json", import.meta.url);
const response = await fetch(dataUrl);

if (!response.ok) {
  throw new Error(`Không đọc được dữ liệu: HTTP ${response.status}`);
}

const course = await response.json();
console.log(dataUrl.href, course);
```

Mẫu này thể hiện ý định “dữ liệu nằm cạnh module”, không phải “dữ liệu nằm cạnh trang HTML”. Trong Window, `fetch("./data/course.json")` với chuỗi tương đối không tự dùng URL của file JavaScript gọi nó làm base. Nếu muốn quan hệ với module, hãy truyền URL đã dựng thay vì trông cậy vào vị trí câu lệnh trong file.

Thuộc tính host cung cấp cho `import.meta` được quy định trong [HTML Standard: HostGetImportMetaProperties](https://html.spec.whatwg.org/multipage/webappapis.html#hostgetimportmetaproperties); [MDN: import.meta](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import.meta) có ví dụ đối chiếu các môi trường.

## 3. Phân biệt tính URL, phân giải module và thực sự tải mã

Ba thao tác sau trả lời ba câu hỏi khác nhau:

| Thao tác | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- |
| `new URL(value, base).href` | URL sau khi áp dụng quy tắc URL với base đã chọn | Bí danh import map trỏ đi đâu |
| `import.meta.resolve(specifier)` | URL module mà resolver của module hiện tại chọn | Tài nguyên có tồn tại, MIME đúng hoặc mã chạy được |
| `await import(specifier)` | Khi thành công, nhận namespace của module được nạp và đánh giá | Không thay thế việc kiểm tra hợp đồng export hoặc dữ liệu ứng dụng |

Trong trình duyệt có hỗ trợ `import.meta.resolve()`, thao tác phân giải là đồng bộ và không tự tải module. Nó có thể trả về một URL không tồn tại. Đừng hiển thị “tính năng đã tải” chỉ vì phép resolve thành công. Xem [MDN: import.meta.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import.meta/resolve) để đối chiếu hành vi API.

Ví dụ đặt trong module có import map ánh xạ `course-format`:

```js
if (typeof import.meta.resolve === "function") {
  console.log("URL do module resolver chọn:",
    import.meta.resolve("course-format"));
}

console.log("URL thuần:",
  new URL("course-format", import.meta.url).href);
```

Hai kết quả không nhất thiết giống nhau. `new URL()` không đọc import map; nó có thể coi `course-format` là một thành phần đường dẫn cạnh module. Còn `import.meta.resolve()` biết quy tắc ánh xạ module trong bối cảnh hiện tại. Vì thế, không viết hàm “fallback” dùng `new URL()` cho mọi bare specifier rồi cho rằng nó tương đương import map.

Dùng `new URL()` khi cần neo tài nguyên thông thường như JSON hoặc ảnh vào module. Dùng module resolver khi cần quan sát lựa chọn cho một module specifier. Dùng `import()` khi thực sự cần tải tính năng. [URL Standard](https://url.spec.whatwg.org/#api) quy định phép dựng URL, không định nghĩa bảng bí danh của ứng dụng.

## 4. Import map tạo bí danh, không tạo file

Import map là một đối tượng JSON đặt trong `script type="importmap"`. Với bài thực hành này, khai báo một map inline trước module điểm vào để thứ tự xử lý rõ ràng:

```html
<script type="importmap">
{
  "imports": {
    "course-format": "./vendor/format-standard.js",
    "@ui/": "./widgets/"
  }
}
</script>
<script type="module" src="./src/main.js"></script>
```

Trong tài liệu `https://learn.example/course/index.html` không có `base` riêng, hai đích tương đối của map được chuẩn hóa từ base tài liệu: `/course/vendor/format-standard.js` và `/course/widgets/`. Chúng không được ghép lại từ `/course/src/` mỗi lần `main.js` import một tên.

Hai quy tắc có chủ ý khác nhau:

- `course-format` là một tên khớp chính xác. Nó không tự ánh xạ `course-format/tools.js`.
- `@ui/` là tiền tố kết thúc bằng `/`. Đích tiền tố cũng kết thúc bằng `/`; phần còn lại của `@ui/preview.js` tạo ra URL tới `widgets/preview.js`.

Tên `@ui` không có dấu `/` cuối không khớp quy tắc `@ui/`. Hãy dùng cặp quy tắc riêng nếu ứng dụng cần cả import tên package và import các module con.

Map chỉ tác động tới cơ chế phân giải module phù hợp, không đổi mọi URL trên trang: không dùng nó để đặt bí danh cho `img.src`, đối số `fetch()` hay `src` của module điểm vào. Import map cũng không cài một package, không tải file ngay khi khai báo và không biến một file CommonJS bất kỳ thành ES module hợp lệ.

Các lỗi JSON như comment, dấu phẩy thừa hoặc thiếu dấu ngoặc cần được sửa trước khi chẩn đoán URL. Không sửa text của map sau khi các import liên quan đã phân giải rồi kỳ vọng nó thay nóng module hiện có. Để kiểm thử cấu hình trong bài này, sửa map ở nguồn HTML và tải lại tài liệu. Đặc tả hiện hành có quy tắc merge nhiều import map; bài này không dựa vào cơ chế đó. Cấu trúc được mô tả tại [MDN: script type="importmap"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script/type/importmap).

## 5. Scope phụ thuộc module gọi, không phụ thuộc vị trí của lời gọi hàm

Một trang có thể cần hai bộ định dạng cho hai nhóm module. Thêm `scopes` vào map:

```json
{
  "imports": {
    "course-format": "./vendor/format-standard.js",
    "@ui/": "./widgets/"
  },
  "scopes": {
    "./widgets/": {
      "course-format": "./vendor/format-compact.js"
    }
  }
}
```

Trong cấu hình này:

| Module đang chứa import | Specifier | Module định dạng được chọn |
| --- | --- | --- |
| `src/main.js` | `course-format` | `vendor/format-standard.js` |
| `widgets/preview.js` | `course-format` | `vendor/format-compact.js` |
| `src/main.js` | `@ui/preview.js` | `widgets/preview.js` qua quy tắc ở `imports` |

Scope xét URL của module đang tham chiếu. Việc `main.js` gọi một hàm được export từ `preview.js` không biến các import trong `preview.js` thành import của `main.js`. Ngược lại, một hàm nằm ở `main.js` được preview gọi lại vẫn chứa mã của module `main.js`.

Nếu nhiều scope phù hợp, resolver ưu tiên scope cụ thể hơn; khi không tìm được ánh xạ cho specifier trong scope đó, nó có thể xét scope phù hợp kém cụ thể hơn rồi tới `imports`. Trong thí nghiệm này chỉ có một scope và hai đích là URL file cụ thể, nên có thể kiểm tra bằng một bảng ngắn thay vì mô phỏng toàn bộ thuật toán.

Scope không phải cơ chế phân quyền hay sandbox. Cả hai formatter dưới đây là mã thuộc ứng dụng học tập và trả về cùng dạng chuỗi; scope chỉ chọn file triển khai cho nhóm module gọi.

```mermaid
flowchart TD
    A["HTML đăng ký import map"] --> B["Nạp src/main.js"]
    B --> C["main import course-format"]
    C --> D["Formatter chuẩn từ imports"]
    B --> E["Người học bấm xem trước"]
    E --> F["import @ui/preview.js"]
    F --> G["preview import course-format"]
    G --> H["Scope widgets chọn formatter gọn"]
    H --> I["Trả chuỗi rồi cập nhật giao diện"]
```

## 6. Ví dụ hoàn chỉnh: truy dấu hai bộ định dạng của trang học

### Cấu trúc và kết quả cần quan sát

Tạo các file dưới đây trong **một thư mục thử nghiệm riêng** và phục vụ thư mục bằng máy chủ HTTP tĩnh đang có trong môi trường phát triển. Không mở `index.html` qua `file://`. Máy chủ phải trả file JavaScript với MIME phù hợp, không chuyển mọi đường dẫn thiếu thành trang HTML.

```text
course-demo/
  index.html
  src/
    main.js
    data/
      course.json
  widgets/
    preview.js
  vendor/
    format-standard.js
    format-compact.js
```

Dữ liệu giả định gồm 12 bài, hoàn thành 3 bài. Khi tải thành công, giao diện chính hiển thị `3 / 12 bài (25.0%)`. Khi bấm xem trước, vùng xem trước hiển thị `25% · 3/12`. Bảng dấu vết cho biết vì sao hai module cùng import `course-format` nhưng chọn hai URL khác nhau.

### index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Theo dấu module</title>
  <script type="importmap">
  {
    "imports": {
      "course-format": "./vendor/format-standard.js",
      "@ui/": "./widgets/"
    },
    "scopes": {
      "./widgets/": {
        "course-format": "./vendor/format-compact.js"
      }
    }
  }
  </script>
  <script type="module" src="./src/main.js"></script>
</head>
<body>
  <h1>Tiến độ khóa học</h1>
  <p id="status" role="status">Đang đọc dữ liệu…</p>
  <p id="progress"></p>
  <button id="preview" type="button" disabled>Xem trước</button>
  <p id="preview-result"></p>
  <h2>Dấu vết URL</h2>
  <pre id="trace"></pre>
</body>
</html>
```

### src/data/course.json

```json
{
  "title": "Nền tảng trình duyệt",
  "total": 12,
  "completed": 3
}
```

### vendor/format-standard.js

```js
export function formatProgress(completed, total) {
  return `${completed} / ${total} bài (${(completed / total * 100).toFixed(1)}%)`;
}

export const formatterUrl = import.meta.url;
```

### vendor/format-compact.js

```js
export function formatProgress(completed, total) {
  return `${Math.round(completed / total * 100)}% · ${completed}/${total}`;
}

export const formatterUrl = import.meta.url;
```

Hai hàm định dạng dùng cùng hợp đồng đầu vào: `total` là số nguyên dương, `completed` là số nguyên từ 0 đến `total`. Kiểm tra hợp đồng được thực hiện ở nơi đọc dữ liệu bên dưới; không coi hai formatter này là bộ kiểm tra dữ liệu công cộng độc lập.

### widgets/preview.js

```js
import { formatProgress, formatterUrl } from "course-format";

export function buildPreview(course) {
  return {
    text: formatProgress(course.completed, course.total),
    moduleUrl: import.meta.url,
    formatterUrl,
  };
}
```

Chính import nằm trong file này sẽ dùng scope `widgets/`. Không có tham số lựa chọn formatter được truyền từ `main.js`.

### src/main.js

```js
import { formatProgress, formatterUrl } from "course-format";

const status = document.querySelector("#status");
const progress = document.querySelector("#progress");
const button = document.querySelector("#preview");
const previewResult = document.querySelector("#preview-result");
const trace = document.querySelector("#trace");

if (!status || !progress || !button || !previewResult || !trace) {
  throw new Error("Trang thử nghiệm thiếu phần tử giao diện bắt buộc");
}

const dataUrl = new URL("./data/course.json", import.meta.url);
const evidence = {
  documentBase: document.baseURI,
  mainModule: import.meta.url,
  dataUrl: dataUrl.href,
  mainFormatter: formatterUrl,
};

if (typeof import.meta.resolve === "function") {
  evidence.previewResolved = import.meta.resolve("@ui/preview.js");
}

let course = null;
let previewBusy = false;

function showTrace() {
  trace.textContent = JSON.stringify(evidence, null, 2);
}

function validateCourse(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      typeof value.title !== "string" || value.title.trim() === "" ||
      !Number.isInteger(value.total) || value.total <= 0 ||
      !Number.isInteger(value.completed) || value.completed < 0 ||
      value.completed > value.total) {
    throw new Error("Dữ liệu tiến độ không hợp lệ");
  }
  return {
    title: value.title.trim(),
    total: value.total,
    completed: value.completed,
  };
}

async function loadCourse() {
  const response = await fetch(dataUrl);
  if (!response.ok) {
    throw new Error(`Không đọc được dữ liệu: HTTP ${response.status}`);
  }
  course = validateCourse(await response.json());
  progress.textContent = formatProgress(course.completed, course.total);
  status.textContent = `Đã đọc khóa học: ${course.title}`;
  button.disabled = false;
}

button.addEventListener("click", async () => {
  if (!course || previewBusy) return;
  previewBusy = true;
  button.disabled = true;
  status.textContent = "Đang tải phần xem trước…";

  try {
    const { buildPreview } = await import("@ui/preview.js");
    if (typeof buildPreview !== "function") {
      throw new Error("Module xem trước thiếu hàm buildPreview");
    }
    const result = buildPreview(course);
    previewResult.textContent = result.text;
    evidence.previewModule = result.moduleUrl;
    evidence.previewFormatter = result.formatterUrl;
    showTrace();
    status.textContent = "Đã tạo bản xem trước";
  } catch (error) {
    previewResult.textContent = "Không tạo được bản xem trước";
    status.textContent = "Kiểm tra Console và Network để xác định cạnh tải bị lỗi";
    console.error(error);
  } finally {
    previewBusy = false;
    button.disabled = false;
  }
});

showTrace();
loadCourse().catch((error) => {
  course = null;
  button.disabled = true;
  status.textContent = "Không đọc được dữ liệu khóa học";
  console.error(error);
});
```

### Chạy và đọc kết quả

Mở trang qua HTTP, mở DevTools, rồi tải lại trang. Trong Network, tìm `main.js`, hai formatter, `preview.js` và `course.json`. Khi chưa bấm xem trước, map không tự tải mọi đích; phần xem trước chỉ được yêu cầu bởi đường thực thi có `import()` trong ví dụ này.

Nếu gốc URL thí nghiệm là `http://localhost:8000/course-demo/`, các dòng dấu vết tương ứng là:

| Trường | Phần đường dẫn được kỳ vọng |
| --- | --- |
| `mainModule` | `/course-demo/src/main.js` |
| `dataUrl` | `/course-demo/src/data/course.json` |
| `mainFormatter` | `/course-demo/vendor/format-standard.js` |
| `previewResolved`, nếu API có sẵn | `/course-demo/widgets/preview.js` |
| `previewModule`, sau khi bấm | `/course-demo/widgets/preview.js` |
| `previewFormatter`, sau khi bấm | `/course-demo/vendor/format-compact.js` |

`formatterUrl` do chính formatter export ra là bằng chứng về module thực sự chạy. Dòng `previewResolved` chỉ là dự đoán phân giải; nó không chứng minh request đã thành công.

Để kiểm tra việc triển khai ở thư mục con, giữ nguyên cấu trúc tương đối và phục vụ cả thư mục dưới một tiền tố URL khác. Các đích trong ví dụ dùng `./`, không dùng `/vendor/`, nên không tự nhảy về gốc origin. Không chèn thêm `base` trong lượt so sánh này; nếu thêm, phải tính lại cả URL của map và URL điểm vào.

**Các quyết định thiết kế:**

1. `course.json` được neo bằng `import.meta.url` để mối quan hệ với `src/main.js` hiện rõ trong mã, độc lập với vị trí tài liệu gọi nó.
2. Hai formatter giữ cùng tên export và hợp đồng dữ liệu để khác biệt đầu ra đến từ lựa chọn module, không đến từ API lệch nhau.
3. `formatterUrl` được export từ chính file định dạng, còn `import.meta.resolve()` chỉ dùng như công cụ chẩn đoán tùy chọn. Ví dụ vẫn có bằng chứng khi API resolve không tồn tại.
4. Nhánh dữ liệu lỗi giữ nút ở trạng thái disabled; nhánh xem trước lỗi không làm mất tiến độ chính đã tính thành công.
5. Giao diện hiển thị dữ liệu và dấu vết bằng `textContent`, không diễn giải tên khóa học thành HTML.

**Thử các trường hợp biên trong bản sao:**

- Đổi `total` trong JSON thành `0`: giao diện báo lỗi dữ liệu, không chia cho 0 và không mở nút xem trước.
- Đổi đích scope thành `./vendor/khong-ton-tai.js`: phần tiến độ chính vẫn có thể chạy, nhưng lượt import preview bị từ chối. Kiểm tra URL bị lỗi ở Network, không chỉ kiểm tra `preview.js`.
- Đổi tên export của formatter gọn mà không sửa import trong preview: có thể tải được file nhưng không liên kết được export. Đây không phải lỗi tính base URL.

## 7. Lần theo một lỗi bằng bằng chứng, không sửa thử ngẫu nhiên

Khi gặp lỗi, hãy ghi lại cạnh tải trước khi sửa:

```text
Trang:        URL và document.baseURI
Module gọi:   URL của file chứa import
Specifier:    chuỗi nguyên văn được import
Map:          quy tắc exact/prefix và scope phù hợp
URL dự kiến:  kết quả resolve hoặc phép tính theo cấu hình
Request:      URL thực tế, status, Content-Type, redirect nếu có
Lỗi:          thông báo Console và thời điểm xuất hiện
```

Đọc Network theo chuỗi phụ thuộc. `main.js` tải thành công không đồng nghĩa các import của nó tải thành công. Trong ví dụ, preview phụ thuộc formatter gọn; nếu formatter hỏng thì callback thành công của `import("@ui/preview.js")` không được chạy.

Các nhóm biểu hiện cần tách:

| Biểu hiện | Điều cần kiểm tra trước |
| --- | --- |
| Không phân giải được bare specifier | Map đã được xử lý chưa, key có đúng không, scope nào áp dụng |
| Request đi sai thư mục | URL module gọi, base tài liệu, `./` so với `/`, đích trong map |
| 404 | URL dự kiến có đúng file trên máy chủ không, phân biệt chữ hoa/thường |
| 200 nhưng MIME là HTML | Máy chủ có trả trang fallback hoặc trang đăng nhập thay cho JavaScript không |
| Lỗi CORS khi lấy module khác origin | Cấu hình phục vụ module của origin đích; map không cấp quyền CORS |
| File tải được nhưng thiếu named export | Hợp đồng export/import và đúng phiên bản file |
| Dữ liệu Fetch không hợp lệ | Response thực tế và validation, không quy mọi lỗi về module loader |

Không xử lý lỗi MIME hoặc CORS bằng cách chỉ thay đổi chuỗi alias. Không đổi URL liên tục để né cache khi chưa xác định lỗi; query khác có thể làm thay đổi danh tính module và tạo thêm lượt thực thi. Với cập nhật thông thường của bài thử nghiệm, tải lại tài liệu và dùng công cụ Network để quan sát cache một cách có chủ đích.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Lấy thư mục của trang HTML để tính mọi `./helper.js` trong module ngoài. | Import nằm trong module ngoài dùng URL module gọi; dự đoán đi sai thư mục dù `main.js` đã tải. | Ghi `import.meta.url` trong chính file chứa import, dựng URL từ base đó và so với Request URL. |
| Dùng `new URL("course-format", import.meta.url)` để kiểm chứng alias. | URL API không dùng import map; đường dẫn tạo ra không mô tả lựa chọn của module resolver. | Dùng `import.meta.resolve()` nếu có hoặc export `import.meta.url` từ module đích để ghi bằng chứng thực thi. |
| Khai báo `"@ui/": "./widgets"` rồi mong ánh xạ cả thư mục. | Đích tiền tố thiếu dấu `/` cuối không đáp ứng quy tắc tiền tố; specifier con không có kết quả hợp lệ như dự kiến. | Dùng cặp `"@ui/": "./widgets/"`; kiểm tra `@ui/preview.js` thành URL kết thúc bằng `/widgets/preview.js`. |
| Nghĩ preview dùng formatter của main vì main gọi `buildPreview()`. | Scope chọn theo URL module chứa import, không theo stack gọi hàm; chọn sai phiên bản formatter. | Ghi URL `preview.js` và `formatterUrl` do formatter export để đối chiếu với scope `./widgets/`. |
| Đổi text import map sau khi import đã phân giải và mong module đổi ngay. | Module đã liên kết không được thay nóng bằng việc sửa nội dung phần tử; thí nghiệm tiếp tục dùng đồ thị cũ. | Sửa cấu hình trong HTML nguồn, tải lại tài liệu và quan sát lượt tải mới; không lấy việc đổi DOM làm bằng chứng đã áp dụng map. |
| Resolve thành công hoặc HTTP 200 nên báo tính năng đã sẵn sàng. | Resolve không tải file; HTTP 200 còn có thể là HTML fallback hoặc module thiếu export. | Chờ `import()` thành công, kiểm tra API cần dùng; khi lỗi, đọc Content-Type, Response và thông báo Console trước. |
| Tưởng alias dùng được cho `fetch("course-format")` hoặc `img.src`. | Đây không phải import module nên map không đổi URL của các thao tác đó; request có thể đi tới một route khác. | Dựng URL tài nguyên tường minh với base phù hợp; giữ map cho specifier của module và xác minh hai loại request riêng. |

## Bài thực hành

Thực hiện trên dữ kiện dưới đây; các URL `.example` chỉ dùng để tính toán, không yêu cầu truy cập chúng. Với bài chạy mã, dùng máy chủ HTTP thử nghiệm của bạn.

1. **Lập bảng cạnh import.** Trang ở `https://learn.example/ui/index.html`, module ngoài ở `https://cdn.example/course/src/main.js`, không có import map hay redirect. Từ module này lần lượt import `./parts/card.js`, `../shared/format.js` và `/common/log.js`. Nộp ba URL tuyệt đối và một câu giải thích URL nào cung cấp origin cho cạnh bắt đầu bằng `/`. Phân biệt kết quả tính URL với việc máy chủ cho tải module.
2. **Tạo cấu hình theo nhóm module.** Tài liệu ở `https://learn.example/demo/index.html`, không có `base`. Cần alias `progress-format` mặc định tới `./vendor/full.js`; tiền tố `@parts/` tới `./parts/`; riêng module dưới `./parts/compact/` dùng alias đó tới `./vendor/short.js`. Viết JSON map hoàn chỉnh, rồi nộp URL formatter khi import từ `src/main.js` và `parts/compact/card.js`, cùng URL của `@parts/card.js`.
3. **Neo dữ liệu vào module.** Tài liệu ở `https://learn.example/dashboard/index.html` dùng module `https://learn.example/assets/course/main.js`. JSON nằm ở `https://learn.example/assets/course/data/progress.json`. Viết đoạn module dựng URL từ `import.meta.url`, Fetch, kiểm tra HTTP và đọc JSON. Đầu ra phải là URL tuyệt đối cùng giá trị đọc được; nêu nhánh xử lý khi response là 404. Không thay đổi `base` của cả tài liệu.
4. **Thiết kế bảng chẩn đoán một lỗi tích hợp.** Với map của bài 2, `src/main.js` tải được và tiến độ chính đã hiển thị. Khi bấm nút, mã gọi `import("@parts/compact/card.js")`; Network ghi `card.js` trả JavaScript, nhưng request tới `vendor/short.js` trả HTTP 200, `Content-Type: text/html`, Response bắt đầu bằng `<!doctype html>`. Nộp chuỗi phụ thuộc kèm URL, chỉ ra lớp lỗi, đề xuất thay đổi tối thiểu ở máy chủ và ba điều kiện nghiệm thu. Giữ tiến độ chính khi tính năng phụ không tải được.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Kết quả lần lượt là `https://cdn.example/course/src/parts/card.js`, `https://cdn.example/course/shared/format.js` và `https://cdn.example/common/log.js`. Base của cạnh import là module trên `cdn.example`, nên `/` lấy gốc của origin đó, không phải `learn.example`. Đây chỉ là URL được chọn; HTTP, MIME và CORS vẫn là những điều kiện riêng cần kiểm chứng khi chạy.
2. Map có thể viết như sau:

```json
{
  "imports": {
    "progress-format": "./vendor/full.js",
    "@parts/": "./parts/"
  },
  "scopes": {
    "./parts/compact/": {
      "progress-format": "./vendor/short.js"
    }
  }
}
```

Module `src/main.js` dùng `https://learn.example/demo/vendor/full.js`; `parts/compact/card.js` dùng `https://learn.example/demo/vendor/short.js`. Specifier `@parts/card.js` chọn `https://learn.example/demo/parts/card.js`. Các đích và scope được chuẩn hóa từ base của tài liệu chứa map; scope áp dụng theo module đang import.

3. Đoạn mã sau phải nằm trong module đã nêu; `catch` ghi nhận cả HTTP lỗi, lỗi mạng và JSON không đọc được:

```js
const progressUrl = new URL("./data/progress.json", import.meta.url);

try {
  const response = await fetch(progressUrl);
  if (!response.ok) {
    throw new Error(`Không đọc được tiến độ: HTTP ${response.status}`);
  }
  const value = await response.json();
  console.log(progressUrl.href, value);
} catch (error) {
  console.error("Giữ trạng thái lỗi dữ liệu, chưa báo tải thành công", error);
}
```

URL là `https://learn.example/assets/course/data/progress.json`. 404 đi vào `catch` trước khi đọc JSON như dữ liệu thành công. Nếu cần dùng các trường của JSON để cập nhật UI, phải kiểm tra schema riêng; `response.json()` chỉ xác nhận cú pháp JSON có thể đọc được.

4. Chuỗi là `/demo/src/main.js` → `/demo/parts/compact/card.js` qua tiền tố `@parts/` → `/demo/vendor/short.js` qua scope của module compact. Map đã chọn URL đích; lỗi quan sát được là phản hồi HTML không phù hợp với JavaScript module. Sửa cấu hình máy chủ để đường dẫn đích trả đúng file JavaScript với MIME thích hợp, và trả lỗi HTTP thật nếu thiếu file thay vì HTML fallback. Nghiệm thu: request `short.js` có URL và nội dung JavaScript đúng; `import()` hoàn tất và export cần dùng tồn tại; UI phụ hiển thị kết quả đúng trong khi UI chính không bị xóa. Đổi sang `import()` chỉ tạo nơi bắt lỗi bất đồng bộ, không biến HTML thành JavaScript.

</details>

## Câu hỏi tự kiểm tra

1. Một trang ở `https://learn.example/app/index.html` tải module ngoài `/assets/course/main.js`. Nếu module import `./parts/view.js` và không có map ghi đè, URL được chọn là gì? Vì sao `/app/` không quyết định cạnh này?
2. Với map trong sản phẩm mẫu, vì sao `course-format` chọn formatter chuẩn từ `src/main.js` nhưng chọn formatter gọn từ `widgets/preview.js`, dù main gọi hàm do preview export?
3. Vì sao `new URL("course-format", import.meta.url).href` khác `import.meta.resolve("course-format")` không chứng minh trình duyệt bỏ qua map?
4. Nếu tệp JSON của sản phẩm mẫu không tồn tại nhưng `preview.js` vẫn hợp lệ, lỗi thuộc bước nào và nút xem trước cần ở trạng thái nào?
5. Một request module trả 200 cùng HTML của ứng dụng. Hai dữ kiện nào trong Network giúp phân biệt phản hồi này với module hợp lệ, và vì sao đổi static import thành dynamic import không sửa được tài nguyên?
6. Khi `import.meta.resolve()` trả một URL, liệu file đã được tải và hàm export đã chạy chưa? Cần bằng chứng nào để nói tính năng đã sử dụng được?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. URL là `https://learn.example/assets/course/parts/view.js`. Import tương đối nằm trong module ngoài nên lấy URL module đó làm base; URL tài liệu chỉ giúp nạp điểm vào ở cạnh trước.
2. URL module chứa import thuộc hoặc không thuộc scope `widgets/`. Việc gọi hàm không chuyển nơi định nghĩa import, nên preview vẫn dùng formatter gọn trong scope của nó.
3. URL API chỉ phân giải một chuỗi theo base đã truyền; module resolver có xét quy tắc import map. Hai công cụ trả lời hai câu hỏi khác nhau, nên phải so đúng kết quả với đúng cơ chế.
4. Fetch dữ liệu không nhận response thành công; dữ liệu hợp lệ chưa có nên giữ nút disabled. Module preview tồn tại không bù được điều kiện dữ liệu đầu vào chưa đạt.
5. Xem `Content-Type` và nội dung tab Response, đồng thời xác nhận Request URL đúng. Dynamic import vẫn đòi hỏi một tài nguyên module hợp lệ; khác biệt là cách mã nhận kết quả hoặc lỗi, không phải sửa response từ máy chủ.
6. Chưa: resolve chỉ chọn URL đồng bộ, không tải hoặc đánh giá module. Chờ import hoàn tất, kiểm tra export đúng hợp đồng và xác nhận đầu ra tính năng đáp ứng dữ liệu thử mới đủ kết luận ở cấp ứng dụng.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng URL của module chứa từng import trước khi tính URL đích.
- [ ] Tách base của module ngoài khỏi `document.baseURI` và ghi rõ nếu có `base`.
- [ ] Map là JSON hợp lệ, được khai báo trước điểm vào trong thí nghiệm.
- [ ] Quy tắc tiền tố có dấu `/` cuối ở cả key và đích.
- [ ] Kiểm tra lựa chọn scope bằng URL của module thực sự chứa import.
- [ ] Không dùng kết quả `new URL()` làm bằng chứng alias đã được phân giải.
- [ ] Ghi riêng kết quả resolve và bằng chứng tải/đánh giá module thành công.
- [ ] Trong Network, đối chiếu Request URL, status, Content-Type và Response khi lỗi.
- [ ] Thử thiếu JSON, thiếu module phụ và thiếu export; UI không báo thành công sai.
- [ ] Xác nhận lỗi phần xem trước không xóa kết quả chính đã hiển thị hợp lệ.

## Ghi nhớ

Để truy một import, bắt đầu từ **file đang chứa import**, không từ nơi người dùng bấm nút hay thư mục đang mở trong trình soạn thảo. Dùng `import.meta.url` để xác định module, import map để giải thích bí danh và scope, rồi Network để kiểm chứng việc tải. URL phân giải đúng là một điều kiện; tài nguyên, MIME, CORS, export và trạng thái ứng dụng vẫn cần được xác minh riêng.

## Tài liệu tham khảo

- [HTML Standard: Module specifier resolution và Import maps](https://html.spec.whatwg.org/multipage/webappapis.html#module-specifier-resolution) — nguồn chuẩn cho phân giải specifier, quy tắc ánh xạ và scope.
- [HTML Standard: HostGetImportMetaProperties](https://html.spec.whatwg.org/multipage/webappapis.html#hostgetimportmetaproperties) — nguồn chuẩn cho `import.meta.url` và hàm resolve trong trình duyệt.
- [HTML Standard: Document base URLs](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#document-base-url) — tra base URL của tài liệu và quan hệ với URL tương đối trong HTML.
- [URL Standard: URL API](https://url.spec.whatwg.org/#api) — tra `new URL()` và cách xử lý URL tương đối với base đã cho.
- [MDN: import.meta.resolve()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import.meta/resolve) — đối chiếu API phân giải với tải module và dựng URL thông thường.
- [MDN: script type="importmap"](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script/type/importmap) — tra cách khai báo JSON, key tiền tố và ví dụ scope.
