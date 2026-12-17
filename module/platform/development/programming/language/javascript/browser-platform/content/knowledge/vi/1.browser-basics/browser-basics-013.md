# Nạp JSON module với import attributes và chẩn đoán lỗi kiểu tài nguyên hoặc MIME

> **Trọng tâm:** Tách loại module được yêu cầu, phản hồi HTTP thực nhận và cấu trúc dữ liệu mà giao diện chấp nhận trước khi sửa lỗi. Nguyên tắc cốt lõi là kiểm chứng từng lớp bằng mã nguồn, Network và bước xác thực dữ liệu; một tệp có đuôi `.json` hoặc một phản hồi `200` chưa chứng minh cả ba lớp đã đúng.

## Mục tiêu học tập

- Phân biệt JSON module, JavaScript module xuất một object và dữ liệu đọc bằng Fetch.
- Viết static import và dynamic import có `with: { type: "json" }`, rồi lấy đúng default export.
- Tính URL JSON từ module gọi và đối chiếu status, MIME, Response của yêu cầu thực tế.
- Chẩn đoán riêng lỗi nạp, lỗi JSON syntax và lỗi hợp đồng dữ liệu mà không tắt bảo vệ trình duyệt.
- Thiết kế một tính năng nạp danh mục có trạng thái chờ, báo lỗi, dữ liệu rỗng và đầu ra có thể kiểm chứng.

Một danh mục khóa học có thể được lưu trong tệp JSON và dùng như một phụ thuộc của giao diện. Tuy vậy, đuôi `.json`, nội dung trông giống JSON và cách trình duyệt nạp tài nguyên là ba vấn đề khác nhau. Đổi đường dẫn đúng chưa đủ nếu câu import yêu cầu sai loại module hoặc máy chủ trả về trang HTML thay cho dữ liệu.

Bài học này dùng JavaScript chạy trực tiếp trong trình duyệt, không dựa vào phép biến đổi của bundler. Mục đích là biết mình đang yêu cầu loại tài nguyên nào, đọc giá trị JSON đã được phân tích và lần theo bằng chứng trong Network khi quá trình nạp thất bại. Khi thử nghiệm, dùng máy chủ phát tệp HTTP của môi trường học tập và một trình duyệt mục tiêu hỗ trợ cú pháp đang dùng; không mở trực tiếp bằng `file://`.

## 1. JSON module khác tệp JavaScript xuất một đối tượng

Xét hai tài nguyên có cùng ý nghĩa nghiệp vụ:

```json
{
  "title": "Nền tảng trình duyệt",
  "lessonCount": 14
}
```

```js
export default {
  title: "Nền tảng trình duyệt",
  lessonCount: 14
};
```

Khối đầu là dữ liệu JSON; khối sau là mã nguồn JavaScript module. Tệp JSON không có từ khóa `export`, không cho phép comment JavaScript và không dùng dấu phẩy thừa sau phần tử cuối. Không thêm `export default` vào một tệp vẫn được phục vụ như JSON để chữa lỗi import: việc ấy làm nội dung không còn là JSON hợp lệ.

Khi nạp một JSON module thành công, phía nhập nhận giá trị JSON thông qua **default export**. Đó không phải một chuỗi để tiếp tục `JSON.parse()`. Đó cũng không mặc nhiên là một object có đúng các field ứng dụng muốn dùng: JSON hợp lệ có thể biểu diễn mảng, chuỗi, số, boolean hoặc `null`.

```js
import course from "./course.json" with { type: "json" };

console.log(course.title);
```

Trong ví dụ này, `course` là tên biến cục bộ do bên nhập chọn. Tên đó không phải field có sẵn trong JSON. Cách viết `import { title } from "./course.json" with { type: "json" }` đòi một named export mà JSON module không cung cấp; hãy nhận default export rồi đọc thuộc tính từ giá trị đã nhận.

Nếu cần đổi tên để dễ đọc, dùng tên default khác:

```js
import courseData from "./course.json" with { type: "json" };

const title = courseData.title;
```

Ba hợp đồng cần giữ riêng:

| Hợp đồng | Ví dụ câu hỏi | Nơi kiểm chứng |
| --- | --- | --- |
| Module được yêu cầu | Câu import yêu cầu JavaScript hay JSON? | Mã nguồn bên nhập và import attributes |
| Tài nguyên thực nhận | URL cuối cùng trả mã trạng thái, MIME và phần thân nào? | Network của yêu cầu đó |
| Dữ liệu nghiệp vụ | `lessonCount` có phải số nguyên hợp lệ không? | Hàm kiểm tra dữ liệu của ứng dụng |

Một JSON module tải thành công chỉ chứng minh được các bước nạp và phân tích cần thiết của module. Nó không thay cho kiểm tra dữ liệu nghiệp vụ.

## 2. Import attributes diễn đạt loại được mong đợi

Với static import, dùng mệnh đề `with` sau specifier:

```js
import catalog from "./catalog.json" with { type: "json" };
```

Với dynamic import, truyền thuộc tính trong đối số thứ hai:

```js
const namespace = await import("./catalog.json", {
  with: { type: "json" }
});
const catalog = namespace.default;
```

`import()` trả một Promise. Sau khi Promise được thực hiện thành công, kết quả là namespace của module; giá trị JSON nằm ở `namespace.default`. Đừng nhầm namespace với chính dữ liệu và viết `namespace.courses` khi field ấy thực ra nằm trong `namespace.default.courses`.

Nếu bỏ thuộc tính `type: "json"`, yêu cầu import thông thường được xử lý như yêu cầu JavaScript module trong môi trường web, không tự suy loại JSON từ đuôi tệp. Một phản hồi `application/json` vì thế không phải cách sửa cho câu import thiếu loại; hãy khai báo loại JSON đúng ở bên nhập, đồng thời giữ MIME JSON đúng ở máy chủ.

Trong hai cách trên, `type: "json"` thể hiện loại tài nguyên mà bên nhập mong đợi. Nó không phải tùy chọn tự sửa phản hồi máy chủ, không đổi một trang HTML thành JSON và không gắn header `Content-Type` cho tài nguyên từ phía ứng dụng.

Tài liệu hoặc mã cũ có thể dùng `assert { type: "json" }`. Đó là cú pháp import assertions trước đây, không phải cách viết mới trong bài này. Không trộn `assert` và `with`, không đổi cú pháp theo cảm tính khi lỗi thực sự nằm ở URL hoặc MIME. Hãy chọn cú pháp dựa trên yêu cầu triển khai và kiểm chứng trên trình duyệt mục tiêu.

### Static import: phụ thuộc bắt buộc trước khi entry chạy

Static import phù hợp khi module cần dữ liệu ngay khi được khởi tạo. Trình duyệt xử lý đồ thị phụ thuộc trước khi chạy thân module nhập. Nếu JSON không nạp hoặc không phân tích được, những câu lệnh ở thân entry có thể chưa được chạy.

```js
import catalog from "./catalog.json" with { type: "json" };

console.log("Entry đã chạy", catalog);
```

Nếu không thấy dòng log, đừng vội kết luận `console.log` bị hỏng. Kiểm tra lỗi của phụ thuộc trong Console và yêu cầu JSON trong Network trước.

### Dynamic import: nạp theo hành động và xử lý lỗi tại chỗ

Dynamic import phù hợp với nút mở một danh mục ít khi dùng hoặc với tính năng có trạng thái đang nạp riêng. Vì nhận Promise, bên gọi có thể `await` trong `try...catch` và hiển thị thất bại của tính năng mà không giả rằng cả trang đã tải được dữ liệu.

```js
async function readCatalog() {
  try {
    const module = await import("./catalog.json", {
      with: { type: "json" }
    });
    console.log("Đã nhận giá trị JSON", module.default);
  } catch (error) {
    console.error("Không nạp được JSON module", error);
  }
}
```

`catch` ở đây bắt được lỗi của lần gọi dynamic import khi mã chứa lời gọi đã được phân tích và chạy. Nó không bảo đảm cứu được một entry mà chính cú pháp của entry không được engine hỗ trợ. Vì vậy, kiểm thử khả năng hỗ trợ trên môi trường đích là việc riêng, không thay bằng giả định rằng “đã có catch thì chạy ở đâu cũng được”.

## 3. MIME là metadata của phản hồi, không phải tên tệp

Trong môi trường HTTP của bài học, cấu hình rõ:

```http
Content-Type: application/json
```

Đó là lựa chọn đơn giản cho `catalog.json`. Chuẩn MIME còn định nghĩa nhóm JSON MIME rộng hơn, gồm `text/json` và subtype kết thúc bằng `+json`. Tuy nhiên, không cần đổi sang loại lạ để thử vận may; hãy dùng loại phù hợp với hợp đồng của tài nguyên và kiểm chứng header thực trả.

Đối với `main.js`, dùng JavaScript MIME phù hợp, thông thường `text/javascript`. Mỗi tài nguyên trong đồ thị có kiểu riêng. Việc entry JavaScript nạp thành công không chứng minh phản hồi JSON cũng có MIME đúng.

Các tình huống sau khác nhau dù cùng URL trong mã:

| Phản hồi thực nhận | Kết luận ban đầu | Việc nên kiểm tra |
| --- | --- | --- |
| `200`, `application/json`, JSON hợp lệ | Có cơ sở để nạp như JSON module | Sau khi nhận, kiểm tra schema ứng dụng |
| `200`, `text/plain`, thân là JSON | Nội dung và metadata không cùng hợp đồng nạp module | Sửa MIME ở máy chủ cho tài nguyên ấy |
| `200`, `text/html`, thân là trang chủ | Thường là rewrite hoặc đường dẫn vào sai route | Đọc Request URL, redirect và Response |
| `404`, thân là trang lỗi HTML | Tài nguyên yêu cầu không tồn tại ở URL đang dùng | Sửa URL, thư mục phục vụ hoặc tệp triển khai |
| `200`, `application/json`, JSON sai cú pháp | MIME đúng nhưng nội dung không phân tích được | Tìm comment, dấu phẩy thừa, dấu nháy sai hoặc nội dung bị cắt |
| JSON module nạp được, dữ liệu là `null` | Không phải lỗi MIME hay lỗi JSON syntax | Sửa hợp đồng dữ liệu hoặc hàm kiểm tra |

Đuôi `.json` trong URL không buộc máy chủ trả JSON. Một development server cấu hình fallback cho ứng dụng một trang có thể trả `index.html` với mã `200` khi không tìm thấy `catalog.json`. Đây là lý do cần xem cả mã trạng thái, header và phần thân; chỉ nhìn chữ `200` hoặc tên file chưa đủ.

Không tắt kiểm tra kiểu tài nguyên của trình duyệt để chữa tình huống trên. Hãy làm cho câu import, cấu hình máy chủ và nội dung thực sự khớp nhau.

## 4. URL của dữ liệu thuộc module đang nhập

Giả sử cấu trúc thử nghiệm là:

```text
json-module-lab/
  index.html
  app/
    main.js
    catalog.json
```

Bên trong `app/main.js`, specifier `"./catalog.json"` chỉ đến `app/catalog.json`, không phải tệp nằm cạnh `index.html`. Có thể ghi rõ mốc để đưa URL dự kiến lên giao diện hoặc log chẩn đoán:

```js
const dataURL = new URL("./catalog.json", import.meta.url);
console.log(dataURL.href);

const module = await import(dataURL.href, {
  with: { type: "json" }
});
```

`new URL()` chỉ tính địa chỉ. Nó chưa thực hiện yêu cầu mạng và chưa chứng minh tài nguyên tồn tại. Trong Network, đối chiếu địa chỉ tính được với Request URL của yêu cầu thực tế; sau redirect, kiểm tra phản hồi đích chứ không chỉ đường dẫn ban đầu.

Không thay `import.meta.url` bằng một chuỗi đường dẫn ổ đĩa. Máy chủ ánh xạ thư mục ra URL theo cấu hình riêng; trình duyệt không dò ổ đĩa để tìm file giống tên.

Nếu triển khai dưới một đường dẫn con, ví dụ `/training/browser/`, hãy thử đúng đường dẫn ấy. Một ví dụ chạy ở gốc `/` có thể vô tình che lỗi khi mã dùng `"/catalog.json"` và làm mất tiền tố triển khai.

## 5. Sản phẩm mẫu: nạp danh mục bài học khi bấm nút

### Đầu vào và kết quả mong đợi

Ta tạo một trang có nút “Nạp danh mục”. Ban đầu chưa có yêu cầu nạp `catalog.json` từ mã này. Khi người học bấm:

1. Giao diện báo đang nạp và không nhận thêm lượt bấm đồng thời.
2. Entry yêu cầu JSON module với loại `json`.
3. Ứng dụng kiểm tra version, tiêu đề, mã bài và thời lượng.
4. Dữ liệu hợp lệ được kết xuất thành danh sách văn bản; mỗi lần hiển thị không sửa object nhập từ module.
5. Nếu import hoặc kiểm tra thất bại, danh sách không được giả báo thành công và nút được mở lại.

Đây là danh mục tĩnh kèm phiên bản triển khai. Nó không phải endpoint phải tải dữ liệu mới ở mỗi lượt bấm.

Giữ đúng cấu trúc ba tệp ở mục trước. Máy chủ cần trả `app/main.js` với JavaScript MIME và `app/catalog.json` với `application/json`. Dùng cùng origin cho cả ba tệp để việc thử đầu tiên không lẫn thêm cấu hình tích hợp xuyên origin.

Tệp `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử nạp JSON module</title>
  <script type="module" src="./app/main.js"></script>
</head>
<body>
  <h1>Danh mục bài học</h1>
  <button id="load-catalog" type="button">Nạp danh mục</button>
  <p id="catalog-status" role="status">Chưa nạp danh mục.</p>
  <p>URL dữ liệu: <code id="catalog-url"></code></p>
  <ul id="catalog-list"></ul>
</body>
</html>
```

Tệp `app/catalog.json`:

```json
{
  "version": 1,
  "title": "Thực hành nền tảng trình duyệt",
  "courses": [
    { "id": "dom", "title": "Truy vấn DOM", "minutes": 25 },
    { "id": "events", "title": "Sự kiện", "minutes": 30 },
    { "id": "forms", "title": "Biểu mẫu", "minutes": 35 }
  ]
}
```

Tệp `app/main.js`:

```js
const dataURL = new URL("./catalog.json", import.meta.url);
const button = document.querySelector("#load-catalog");
const status = document.querySelector("#catalog-status");
const list = document.querySelector("#catalog-list");
const urlOutput = document.querySelector("#catalog-url");

function validateCatalog(value) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError("Danh mục phải là một object.");
  }
  if (value.version !== 1) {
    throw new TypeError("Phiên bản danh mục chưa được hỗ trợ.");
  }
  if (typeof value.title !== "string" || value.title.trim() === "") {
    throw new TypeError("Tiêu đề danh mục phải có nội dung.");
  }
  if (!Array.isArray(value.courses) || value.courses.length > 50) {
    throw new TypeError("courses phải là mảng có tối đa 50 bài.");
  }

  const ids = new Set();
  const courses = value.courses.map((item, index) => {
    const position = index + 1;
    if (item === null || typeof item !== "object" || Array.isArray(item)) {
      throw new TypeError(`Bài ${position} phải là object.`);
    }
    if (typeof item.id !== "string" || !/^[a-z][a-z0-9-]{0,31}$/.test(item.id)) {
      throw new TypeError(`Mã của bài ${position} không hợp lệ.`);
    }
    if (ids.has(item.id)) {
      throw new TypeError(`Mã bài bị trùng: ${item.id}`);
    }
    ids.add(item.id);
    if (typeof item.title !== "string" || item.title.trim() === "") {
      throw new TypeError(`Tiêu đề của bài ${position} đang trống.`);
    }
    if (!Number.isInteger(item.minutes) || item.minutes < 1 || item.minutes > 480) {
      throw new TypeError(`Thời lượng của bài ${position} phải từ 1 đến 480 phút.`);
    }
    return {
      id: item.id,
      title: item.title.trim(),
      minutes: item.minutes
    };
  });

  return { title: value.title.trim(), courses };
}

async function importJSON(url) {
  return import(url, { with: { type: "json" } });
}

if (!button || !status || !list || !urlOutput) {
  console.error("Thiếu phần tử giao diện bắt buộc của danh mục.");
} else {
  let pending = false;
  urlOutput.textContent = dataURL.href;

  button.addEventListener("click", async () => {
    if (pending) return;
    pending = true;
    button.disabled = true;
    list.setAttribute("aria-busy", "true");
    status.textContent = "Đang nạp JSON module…";
    list.replaceChildren();
    let stage = "import";

    try {
      const namespace = await importJSON(dataURL.href);
      stage = "validate";
      const catalog = validateCatalog(namespace.default);
      stage = "render";
      const fragment = document.createDocumentFragment();
      for (const course of catalog.courses) {
        const item = document.createElement("li");
        item.textContent = `${course.title} — ${course.minutes} phút`;
        fragment.append(item);
      }
      list.replaceChildren(fragment);
      status.textContent = catalog.courses.length === 0
        ? `${catalog.title}: chưa có bài học.`
        : `${catalog.title}: ${catalog.courses.length} bài học.`;
    } catch (error) {
      const message = stage === "import"
        ? "Không nạp được JSON module. Kiểm tra Console và Network."
        : stage === "validate"
          ? "JSON đã nạp nhưng dữ liệu không đúng hợp đồng danh mục."
          : "Không hiển thị được danh mục.";
      list.replaceChildren();
      status.textContent = message;
      console.error("Danh mục thất bại", {
        stage,
        url: dataURL.href,
        error
      });
    } finally {
      pending = false;
      button.disabled = false;
      list.setAttribute("aria-busy", "false");
    }
  });
}
```

### Chạy và quan sát đúng từng bước

Phục vụ thư mục `json-module-lab` bằng máy chủ HTTP tĩnh sẵn có của môi trường phát triển, rồi mở `index.html` qua địa chỉ HTTP. Không cần dịch vụ bên ngoài, API thật hoặc thư viện giao diện.

Trong Network, mở công cụ trước khi tải lại trang. Xác nhận `main.js` nạp thành công. Giá trị “URL dữ liệu” phải chỉ vào `app/catalog.json` của đúng origin và đúng tiền tố triển khai.

Bấm “Nạp danh mục”. Đối chiếu:

- Yêu cầu dữ liệu: URL đúng, mã trạng thái thành công, `Content-Type: application/json`, Response có ba bài mẫu.
- Giao diện: có ba dòng với 25, 30 và 35 phút; không hiển thị JSON thô.
- Trạng thái: báo ba bài sau khi danh sách đã được kết xuất.
- Nút: không còn disabled sau khi công việc kết thúc.

Đừng dùng thời điểm `load` của trang làm dấu hiệu danh mục sẵn sàng. Trong ví dụ này, người học có thể bấm nút sau khi trang đã phát `load` từ lâu.

### Vì sao ví dụ tách các bước như vậy?

- **URL được tính từ module:** di chuyển entry và JSON cùng nhau không đòi mã biết URL của tài liệu HTML.
- **Nhận `namespace.default` rồi kiểm tra:** dữ liệu JSON hợp lệ chưa chắc đúng cấu trúc danh mục; việc kiểm tra diễn ra trước khi tạo danh sách.
- **Tạo dữ liệu đầu ra mới:** `validateCatalog()` chỉ lấy những field ứng dụng dùng, làm sạch khoảng trắng và không đổi object nguồn đã nhập.
- **`textContent` là điểm kết xuất:** tiêu đề được hiển thị như văn bản, không trở thành HTML do dữ liệu quyết định.
- **`stage` giúp đọc log:** lỗi phân tích JSON trong import không bị gọi nhầm là lỗi schema; lỗi schema cũng không bị quy hết cho MIME. `error.name` riêng lẻ không đủ để phân loại mọi lỗi giữa các engine.

### Những nhánh biên có thể tự kiểm chứng

Trong một bản sao thử nghiệm, thay `courses` bằng `[]`, tải lại trang và bấm nút. Đây là dữ liệu được hợp đồng của ví dụ cho phép: trang báo “chưa có bài học”, không báo lỗi nạp.

Tiếp theo, đặt `minutes` của một bài bằng `0`. JSON vẫn đúng cú pháp và MIME không đổi, nhưng ứng dụng phải báo sai hợp đồng dữ liệu; Console ghi `stage: "validate"`. Sửa thành `25` rồi tải lại trang để bắt đầu lượt thử sạch.

Cuối cùng, đổi tên tệp `catalog.json` trong bản sao nhưng không sửa import. Đây là lỗi địa chỉ/tài nguyên, không phải lý do nới điều kiện trong `validateCatalog()`. Ghi lại URL, status, MIME và phần thân thực nhận trước khi sửa.

## 6. Đọc lỗi theo đường đi của tài nguyên

Đừng sửa đồng thời import, JSON và cấu hình máy chủ. Mỗi lượt chỉ thay một điều kiện và lưu bằng chứng trước/sau để biết thay đổi nào giải quyết vấn đề.

```mermaid
flowchart TD
    A["Đọc URL và loại import yêu cầu"] --> B["Tìm yêu cầu tương ứng trong Network"]
    B --> C{"Status và tài nguyên đích đúng?"}
    C -->|Không| D["Sửa đường dẫn hoặc route phục vụ"]
    C -->|Có| E{"MIME thuộc loại JSON?"}
    E -->|Không| F["Sửa Content-Type của phản hồi"]
    E -->|Có| G{"Phần thân là JSON hợp lệ?"}
    G -->|Không| H["Sửa nội dung hoặc bước tạo dữ liệu"]
    G -->|Có| I["Kiểm tra default export và hợp đồng ứng dụng"]
```

### Không thấy yêu cầu JSON

Trước hết xác nhận entry chạy và listener đã được đăng ký. Nếu `main.js` không nạp hoặc lỗi cú pháp trước khi gắn listener, nút vẫn hiện trong HTML nhưng không gọi dynamic import. Nếu còn dùng static import, đọc lỗi đồ thị phụ thuộc thay vì chờ log trong thân entry.

Kiểm tra có lọc sai Network không. Request do module loader tạo không nhất thiết nằm trong bộ lọc Fetch/XHR của mọi DevTools; bắt đầu bằng All và tìm theo tên tài nguyên. Các lần nạp thành công trước cũng có thể được đáp ứng từ cache hoặc module map, nên đừng suy rằng mỗi lần bấm phải có một lần truyền dữ liệu mới.

### Có yêu cầu nhưng nhận HTML

Đọc tab Response và xem đó là trang chủ, trang đăng nhập hay trang lỗi của máy chủ. Xác minh redirect nếu có. `type: "json"` không làm trình duyệt đi tìm một tệp khác khi route đã trả HTML. Sửa địa chỉ hoặc quy tắc phục vụ của chính môi trường thử nghiệm.

### MIME đúng nhưng JSON parse thất bại

Kiểm tra nội dung thô: chỉ dùng dấu nháy kép cho khóa và chuỗi, không comment, không dấu phẩy cuối, không chèn đoạn JavaScript. Xác minh dữ liệu được truyền đủ. Cũng phân biệt một object JSON với một chuỗi JSON chứa văn bản giống object: cả hai có thể đúng cú pháp nhưng mang hai giá trị khác nhau.

### Import thành công nhưng trường dữ liệu không tồn tại

Với dynamic import, kiểm tra đã đi qua `.default` chưa. Sau đó xác nhận kiểu của giá trị và tên field. Không sửa header chỉ vì dữ liệu không có `courses`, và không bỏ kiểm tra schema để làm cho giao diện hết báo lỗi.

### Nguồn khác origin

Đối với tích hợp được hai bên cho phép, module từ origin khác còn phải thỏa điều kiện nạp xuyên origin và chính sách của trang. JSON import attributes không thay cho CORS, CSP hay quyền truy cập của dịch vụ. Bắt đầu chẩn đoán bằng ví dụ cùng origin; khi mở rộng, kiểm tra riêng từng điều kiện với phía cung cấp tài nguyên, không tắt bảo vệ của trình duyệt.

## 7. Chọn module hay Fetch theo vòng đời dữ liệu

JSON module phù hợp với dữ liệu cấu hình hoặc nội dung tĩnh đi cùng một phiên bản ứng dụng. Nó tham gia cơ chế nạp và nhận diện module của môi trường. Sau khi cùng module đã được nạp thành công trong cùng môi trường, gọi `import()` lại không phải cam kết tải một bản dữ liệu mới từ máy chủ.

Đặc biệt, giá trị object hoặc mảng nhận từ JSON không tự trở thành bất biến. Hai nơi dùng cùng module có thể quan sát cùng object xuất ra. Nếu một nơi gọi `courses.push()`, nơi khác có thể chịu ảnh hưởng. Tránh dùng object nhập làm nơi lưu trạng thái người dùng; ánh xạ sang cấu trúc riêng như ví dụ hoặc sao chép theo nhu cầu thật. Sao chép một cấp không tự tách toàn bộ object lồng sâu.

Nếu yêu cầu là “lấy danh mục mới nhất theo bộ lọc”, “hủy yêu cầu khi đổi trang” hoặc “hiển thị status HTTP cụ thể”, Fetch thường cho ứng dụng hợp đồng điều khiển thích hợp hơn. Một cách đọc độc lập là:

```js
async function fetchCatalog(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) {
    throw new Error(`Không tải được danh mục: HTTP ${response.status}`);
  }
  const value = await response.json();
  return validateCatalog(value);
}
```

Đoạn này dùng lại `validateCatalog()` đã định nghĩa trong sản phẩm mẫu. `response.json()` đọc và phân tích phần thân; nó không phải phép thử JSON module và không chứng minh server đang đặt MIME đủ điều kiện cho module loader. Một endpoint có thể đọc được bằng Fetch nhưng vẫn sai hợp đồng phục vụ khi dùng làm JSON module.

Không tự động đổi sang Fetch sau mọi lỗi import chỉ để che lỗi cấu hình. Nếu cần hỗ trợ một môi trường không có JSON modules, hãy chọn một nhánh triển khai có chủ đích và kiểm thử nhánh ấy. Ghi rõ hai nhánh có vòng đời, caching và khả năng điều khiển khác nhau.

Trong bài thực hành, sau khi sửa tệp JSON, dùng một lượt tải trang mới và kiểm tra cấu hình cache để đối chiếu dữ liệu. Không thêm chuỗi truy vấn ngẫu nhiên vô hạn vào mỗi import để giả làm nút refresh; mỗi URL mới có thể tạo thêm danh tính module và không giải quyết thiết kế vòng đời của dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Import JSON bằng câu import không khai báo loại. | Đuôi tệp không tự đổi yêu cầu JavaScript module thành JSON module; MIME JSON không thỏa loại đang yêu cầu. | Thêm `with { type: "json" }` cho static import hoặc options `{ with: { type: "json" } }` cho dynamic import. Giữ server trả MIME JSON, rồi thử một lượt tải trang mới. |
| Ghi `namespace.courses` ngay sau `await import()`. | Kết quả là module namespace; field nghiệp vụ nằm trong giá trị default nên mã đọc `undefined`. | Lấy `namespace.default`, xác thực giá trị đó, rồi mới đọc `courses`. Kiểm thử cả danh mục hợp lệ và `null`. |
| Thấy `200` nên bỏ qua MIME và Response. | Route fallback có thể trả HTML thành công; đây không phải JSON module hợp lệ. | Trong Network đối chiếu URL cuối, `Content-Type` và phần thân. Sửa route hoặc đường dẫn đúng của tài nguyên, không đổi kiểu import sang JavaScript. |
| MIME là JSON nhưng nội dung có comment hoặc dấu phẩy cuối. | Module loader không phân tích được JSON nên ứng dụng chưa tới bước kiểm tra schema. | Sửa nội dung thành JSON hợp lệ; đối chiếu Response thực nhận với tệp vừa sửa trước khi kiểm tra lại `stage`. |
| Import thành công nên kết xuất ngay `courses` mà không kiểm tra. | JSON hợp lệ có thể là `null`, mảng, chuỗi hoặc object sai field; giao diện có thể báo sai hay phát sinh lỗi. | Chạy `validateCatalog(namespace.default)` trước khi tạo node. Thử `courses: []`, `courses: {}` và `minutes: 0` để phân biệt hợp lệ rỗng với sai hợp đồng. |
| Dùng `"/catalog.json"` khi module và JSON nằm dưới một đường dẫn triển khai con. | Dấu slash đầu lấy gốc origin, làm mất tiền tố triển khai; server có thể trả `404` hoặc trang fallback. | Tính `new URL("./catalog.json", import.meta.url)` và so URL đầy đủ với Request URL. Thử dưới `/lab/json/`, không chỉ thử tại `/`. |
| Bấm “nạp lại” rồi mặc định tin rằng server đã gửi bản JSON mới, hoặc sửa trực tiếp object nhập. | Nhận diện module có thể dùng lại kết quả đã nạp; object xuất không tự bất biến nên nơi khác có thể quan sát thay đổi. | Với dữ liệu tĩnh, ánh xạ sang state riêng và dùng phiên bản triển khai rõ ràng. Với dữ liệu phải làm mới theo yêu cầu, chọn Fetch có chủ đích; không thêm vô hạn URL ngẫu nhiên để né thiết kế vòng đời. |

## Bài thực hành

Mỗi bài dùng một bản sao hoặc bộ dữ kiện riêng. Các URL `.example` chỉ dùng để tính toán; không cần gửi yêu cầu đến chúng. Ghi dự đoán và bằng chứng trước khi mở đáp án.

1. **Lấy đúng giá trị nhập.** Có tệp `catalog.json` hợp lệ với `{"version":1,"title":"Thử DOM","courses":[{"id":"dom","title":"DOM","minutes":25}]}`. Trong entry module cùng thư mục, viết hai cách lấy danh mục: static import và một hàm dynamic import. Đầu ra của mỗi cách là tiêu đề “Thử DOM” và số bài `1`; không dùng `JSON.parse()`. Chỉ rõ biến nào là namespace trong cách động.
2. **Tính URL trước khi sửa server.** Tài liệu ở `https://learn.example/lab/json/index.html`, entry ở `https://learn.example/lab/json/app/main.js`. Không có import map hay redirect. Lập bảng URL của `new URL("./catalog.json", import.meta.url)`, `new URL("../catalog.json", import.meta.url)` và `new URL("/catalog.json", import.meta.url)`. Với yêu cầu dùng URL đầu nhận `200 text/html` và thân là trang chủ, nộp kết luận đúng lớp lỗi cùng hai bằng chứng phải giữ trước khi sửa.
3. **Phân loại kết quả theo từng lớp.** Dùng cùng URL, cùng code dynamic import hợp lệ và một môi trường hỗ trợ JSON modules. Cho A: `200 application/json`, `courses: []` trong danh mục version 1 có title hợp lệ; B: `200 application/json`, `courses` là object; C: `200 application/json`, phần thân có dấu phẩy cuối; D: `404 text/html`. Lập bảng cho biết có tới `validateCatalog()` không, trạng thái cuối và lớp cần sửa. Với A nêu chính xác số node `li`; với B–D không để danh sách cũ tồn tại.
4. **Kiểm thử tính năng mà không cấp dữ liệu thật.** Với sản phẩm mẫu, thay hàm import bằng một stub trả Promise do bài thử điều khiển. Thiết kế ba ca độc lập: Promise đang chờ khi phát hai lượt bấm; Promise từ chối rồi một lượt bấm sau thành công; Promise thực hiện thành công với `namespace.default` chứa hai bài trùng `id`. Nộp số lần gọi importer, trạng thái nút/`aria-busy`, nội dung danh sách và `stage` lỗi nếu có. Giữ danh mục nguồn không bị sửa trong cả ba ca.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Static import lấy trực tiếp default export; dynamic import nhận namespace rồi chọn `.default`:

   ```js
   import catalog from "./catalog.json" with { type: "json" };

   console.log(catalog.title, catalog.courses.length);

   async function inspectCatalog() {
     const namespace = await import("./catalog.json", {
       with: { type: "json" }
     });
     const data = namespace.default;
     return { title: data.title, count: data.courses.length };
   }
   ```

   Cả hai cho tiêu đề “Thử DOM” và số lượng `1`. Giá trị đã được phân tích nên không cần `JSON.parse()`; trong cách động, `namespace` khác `data`.

2. Ba URL lần lượt là `https://learn.example/lab/json/app/catalog.json`, `https://learn.example/lab/json/catalog.json` và `https://learn.example/catalog.json`. URL đầu giữ đúng vị trí cạnh entry; URL cuối bỏ tiền tố triển khai. Nếu URL đúng nhưng phản hồi là HTML, kiểm tra hợp đồng route/phục vụ tài nguyên trước khi đụng schema. Giữ Request URL/redirect cuối và cặp header `Content-Type` với Response thực nhận: `200` riêng lẻ chưa xác định đó là JSON.

3. A tới bước xác thực, kết thúc thành công rỗng với `0` node `li` và thông báo “chưa có bài học”; mảng rỗng được code cho phép. B tới bước xác thực nhưng lỗi ở `validate`; sửa hình dạng `courses`, không sửa MIME. C thất bại trong import vì JSON syntax, chưa vào hàm xác thực; sửa phần thân. D thất bại ở import vì không nhận tài nguyên thành công tại URL đó; sửa địa chỉ/tệp/route. Trong B–D, nhánh lỗi giữ danh sách rỗng, hiển thị lỗi phù hợp và `finally` mở lại nút, đặt `aria-busy="false"`.

4. Khi Promise còn chờ, hai lần gọi handler liên tiếp chỉ gọi importer `1` lần: cờ `pending` chặn lần thứ hai; nút disabled, `aria-busy="true"`, danh sách chưa có kết quả. Nếu lượt đầu từ chối, lỗi có `stage: "import"`; sau `finally`, nút bật lại và `aria-busy="false"`. Lượt bấm mới gọi importer lần thứ `2`; một kết quả hợp lệ được xác thực và hiển thị. Với hai `id` trùng nhau, importer được gọi `1` lần và đã thành công, nhưng `validateCatalog()` ném lỗi ở `validate`; danh sách không nhận dữ liệu một phần và nút vẫn được mở lại. Dùng dữ liệu đầu vào đóng băng hoặc so sánh trước/sau để khẳng định hàm xác thực chỉ tạo object đầu ra mới, không sửa nguồn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `with { type: "json" }` không thể sửa một route trả HTML, dù URL kết thúc bằng `.json`?
2. `import()` đã thực hiện thành công và trả namespace, nhưng `namespace.default === null`. Đây có phải lỗi MIME không, và bước nào của giao diện phải quyết định chấp nhận?
3. Vì sao `try...catch` quanh lời gọi dynamic import không bảo đảm một engine không hỗ trợ cú pháp của chính entry vẫn chạy được?
4. Mỗi lần bấm đều gọi `import()` với cùng URL đã nạp thành công trong cùng môi trường. Có thể kết luận mỗi lần đều truyền dữ liệu mới qua mạng không?
5. Nếu một nơi đẩy thêm phần tử vào mảng được nhập từ JSON module, vì sao nơi khác dùng cùng module có thể thấy thay đổi? Việc chỉ sao chép object ngoài có luôn tách mọi mảng lồng không?
6. Một endpoint đọc được bằng `response.json()`. Vì sao bằng chứng ấy chưa đủ để kết luận endpoint dùng được làm JSON module?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. Thuộc tính import khai báo loại bên nhập mong đợi; nó không thay nội dung hoặc metadata phản hồi. Phải sửa URL hoặc cách server phục vụ để nhận đúng dữ liệu cùng JSON MIME.
2. Không: `null` là một giá trị JSON hợp lệ. Hàm xác thực của ứng dụng quyết định có chấp nhận giá trị đó hay không; trong danh mục mẫu, nó bị từ chối trước khi kết xuất.
3. Engine phải phân tích được entry rồi mới có thể chạy khối `try`. Nếu cú pháp entry không được hỗ trợ, handler chưa tồn tại để bắt lỗi. Khả năng triển khai cần được kiểm thử riêng.
4. Không. Cơ chế nhận diện và lưu module có thể trả lại kết quả đã nạp; lời gọi không phải hợp đồng “làm mới dữ liệu”. Muốn kiểm soát yêu cầu dữ liệu động cần thiết kế như Fetch và cách cache phù hợp.
5. Object xuất không tự bất biến; các nơi dùng có thể giữ tham chiếu chung. Sao chép một cấp chỉ tách lớp ngoài, nên mảng/object bên trong vẫn có thể dùng chung. Tạo state riêng theo đúng phần dữ liệu cần thay đổi.
6. `response.json()` tiêu thụ và phân tích phần thân theo API Fetch, không áp dụng toàn bộ hợp đồng nạp JSON module. Vẫn phải kiểm chứng import attributes, JSON MIME thực nhận và điều kiện nạp module ở môi trường đích.

</details>

## Checklist nghiệm thu

- [ ] Entry thực sự chạy như module trên môi trường trình duyệt mục tiêu hỗ trợ cú pháp đang dùng.
- [ ] Cả static và dynamic import khai báo đúng loại JSON theo hình thức tương ứng.
- [ ] Giá trị nghiệp vụ được lấy từ default export, không nhầm với module namespace.
- [ ] URL tính từ module gọi khớp Request URL cả khi triển khai dưới đường dẫn con.
- [ ] Đã xem status, `Content-Type` và Response thực nhận, không chỉ nhìn đuôi tệp.
- [ ] JSON đúng cú pháp và vẫn qua kiểm tra version, title, mảng, mã trùng và thời lượng.
- [ ] Ca `courses: []` kết thúc hợp lệ với danh sách rỗng, không bị gắn nhãn lỗi mạng.
- [ ] Ca lỗi import và lỗi schema đều xóa dữ liệu cũ, giải thích đúng lớp lỗi và mở lại nút.
- [ ] Hai lượt bấm khi đang chờ không tạo hai lượt importer đồng thời.
- [ ] Dữ liệu nhập không dùng làm state thay đổi; yêu cầu làm mới dữ liệu đã có thiết kế vòng đời riêng.

## Ghi nhớ

Chẩn đoán theo chuỗi: loại yêu cầu → URL/phản hồi → JSON syntax → default export → hợp đồng giao diện. Đổi đúng một lớp theo bằng chứng; không tắt kiểm tra MIME, không bỏ xác thực dữ liệu và không dùng một phản hồi `200` làm lời hứa rằng tính năng đã sẵn sàng.

## Tài liệu tham khảo

- [ECMAScript Language Specification: Imports](https://tc39.es/ecma262/multipage/ecmascript-language-scripts-and-modules.html#sec-imports) — tra cứu cú pháp import và mệnh đề thuộc tính của yêu cầu module.
- [ECMAScript Language Specification: Import Calls](https://tc39.es/ecma262/multipage/ecmascript-language-expressions.html#sec-import-calls) — tra cứu đối số của dynamic import và xử lý thuộc tính trong options.
- [HTML Standard: Web application APIs](https://html.spec.whatwg.org/multipage/webappapis.html) — đối chiếu phần nạp module, module map và tạo JSON module script trong môi trường web.
- [MIME Sniffing Standard: MIME type groups](https://mimesniff.spec.whatwg.org/#mime-type-groups) — xác định nhóm JSON MIME và phân biệt metadata phản hồi với tên tệp.
- [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — tra cứu entry `type="module"` và cách phần tử script được xử lý.
- [Fetch Standard: Body mixin](https://fetch.spec.whatwg.org/#body-mixin) — tra cứu cách `Response.json()` tiêu thụ phần thân khi ứng dụng chọn Fetch thay vì module.
