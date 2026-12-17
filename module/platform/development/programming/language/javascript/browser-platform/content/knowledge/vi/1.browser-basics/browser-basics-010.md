# Thiết lập dự án trình duyệt với máy chủ phát triển và DevTools

> **Trọng tâm:** Thiết lập một địa chỉ HTTP ổn định rồi lần theo tài nguyên, thực thi và DOM bằng đúng panel của DevTools. **Nguyên tắc cốt lõi:** mỗi kết luận phải gắn với một lượt tái hiện và một bằng chứng cụ thể; tệp đã lưu, phản hồi `200` và giao diện đã cập nhật là ba điều kiện khác nhau.

## Mục tiêu học tập

- Phân biệt nơi chạy máy chủ Node.js với nơi thực thi JavaScript và DOM của trang.
- Ánh xạ đúng một tệp nguồn sang URL mà máy chủ thử nghiệm cung cấp.
- Kiểm chứng một lượt tải bằng Request URL, status, Content-Type và Response trong Network.
- Kết hợp Console, breakpoint và Elements để xác định lỗi tải, lỗi dữ liệu hoặc lỗi cập nhật DOM.
- Tái hiện một trường hợp biên, sửa đúng tệp và lưu bằng chứng không chứa thông tin riêng.

Một đoạn JavaScript chạy được trong Console chưa chứng minh dự án đã được thiết lập đúng. Trang còn cần tải đúng HTML, nhận đúng tệp JavaScript và CSS, chạy module, lấy dữ liệu khi người dùng thao tác và hiển thị được lỗi. Để sửa vấn đề có hệ thống, ta cần một địa chỉ chạy ổn định cùng bằng chứng về tài nguyên và trạng thái thực thi.

Bài này xây dựng trang đọc danh sách bài học từ JSON và hiển thị tổng thời lượng, không dùng framework. Máy chủ chỉ phục vụ các tệp đã khai báo trên máy cá nhân. Người học dùng Network, Console, Elements và Sources để lần theo một lượt thao tác từ đầu đến cuối. Đây là nền tảng trước khi tích hợp API, lưu trữ, xử lý nền hoặc các chức năng phức tạp hơn vào ứng dụng JavaScript trong trình duyệt.

## 1. Tách môi trường phát triển khỏi nơi JavaScript của trang chạy

| Thành phần | Trách nhiệm trong dự án | Không nên suy ra |
| --- | --- | --- |
| Trình soạn thảo và thư mục dự án | Lưu các tệp nguồn mà ta chủ động sửa | Tệp đã lưu không có nghĩa trình duyệt đã tải bản mới |
| Tiến trình máy chủ phát triển | Nhận yêu cầu HTTP, trả nội dung cùng status và kiểu dữ liệu | Máy chủ không thực thi mã DOM thay trình duyệt |
| Trang đang mở | Phân tích HTML, nạp module, xử lý sự kiện và cập nhật DOM | Trang còn hiển thị không chứng minh máy chủ vẫn chạy |

Node.js được dùng bên dưới để chạy **máy chủ thử nghiệm**. `document`, nút bấm và danh sách vẫn thuộc **mã trình duyệt** trong `public/app.js`. Chạy `node public/app.js` không phải cách mở ứng dụng: tệp đó phụ thuộc DOM và được HTML tham chiếu dưới dạng module.

Không cần bắt đầu bằng bundler, transpiler và hệ thống build nếu bài thực hành chỉ dùng HTML, CSS và JavaScript chuẩn. Một máy chủ HTTP nhỏ làm rõ đường đi của từng tài nguyên. Khi dùng công cụ phát triển khác, vẫn cần biết máy chủ phục vụ từ đâu, URL nào đang mở và mã nào thực sự chạy.

### Vì sao không chỉ nhấp đúp HTML?

Mở tệp bằng `file://` không mô phỏng đầy đủ cách ứng dụng được triển khai qua HTTP. Việc tải module, yêu cầu dữ liệu và cách trình duyệt xác định nguồn có những khác biệt. Với bài có `import` hoặc `fetch()`, hãy dùng máy chủ phát triển, không sửa cờ bảo mật để ép tệp cục bộ chạy.

Qua HTTP, một yêu cầu có URL, status và response có thể kiểm tra. `404` cho một đường dẫn không tồn tại khác hẳn ngoại lệ JavaScript xuất hiện sau khi tệp đã tải thành công.

## 2. Chọn thư mục gốc và một địa chỉ chạy nhất quán

Cấu trúc dự án:

```text
browser-lab/
├── server.mjs
└── public/
    ├── index.html
    ├── styles.css
    ├── app.js
    ├── lib/
    │   └── format.js
    └── data/
        └── lessons.json
```

`public` chứa các tệp được phép gửi tới trình duyệt; tên thư mục ấy **không** xuất hiện trong URL công khai của máy chủ mẫu.

| Tệp trong dự án | URL tương ứng |
| --- | --- |
| `public/index.html` | `http://127.0.0.1:5173/` |
| `public/styles.css` | `http://127.0.0.1:5173/styles.css` |
| `public/app.js` | `http://127.0.0.1:5173/app.js` |
| `public/lib/format.js` | `http://127.0.0.1:5173/lib/format.js` |
| `public/data/lessons.json` | `http://127.0.0.1:5173/data/lessons.json` |

Đừng viết `/public/app.js` chỉ vì tệp nằm trong thư mục `public`. Đường dẫn trên đĩa và đường dẫn HTTP là hai lớp do máy chủ ánh xạ.

Giữ `http://127.0.0.1:5173` nhất quán trong một lượt kiểm thử. Đổi sang `localhost`, đổi cổng hoặc đổi scheme làm thay đổi một phần của nguồn. Điều đó có thể ảnh hưởng đến yêu cầu tài nguyên và dữ liệu gắn với nguồn ở các bài sau. Nếu đổi cổng, ghi lại URL mới thay vì mở nhiều tab với những cổng khác nhau rồi không biết tab nào là bản hiện tại.

Máy chủ mẫu chỉ gắn vào `127.0.0.1`, không mở trên tất cả giao diện mạng. Chỉ dùng dữ liệu giả và tệp thực hành. Không dùng nó làm máy chủ sản phẩm; không đặt khóa API hay mật khẩu trong JavaScript gửi tới trình duyệt.

## 3. Tạo sản phẩm mẫu đọc danh sách bài học

Đầu vào là hai bản ghi trong JSON. Sau một lần bấm nút, đầu ra mong đợi gồm hai tên bài cùng thông báo **“Đã tải 2 bài, tổng 45 phút.”** Dữ liệu là dữ liệu học tập giả định, không kết nối tài khoản hay dịch vụ bên ngoài.

### Máy chủ `server.mjs`

Máy cần có Node.js; kiểm tra `node --version` trong terminal. Dùng một bản Node còn được hỗ trợ, có các module chuẩn `node:http` và `node:fs/promises`. Ví dụ không cài gói bên ngoài.

```javascript
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const HOST = "127.0.0.1";
const PORT = 5173;
const BASE_URL = `http://${HOST}:${PORT}`;

const routes = new Map([
  ["/", ["./public/index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["./public/index.html", "text/html; charset=utf-8"]],
  ["/styles.css", ["./public/styles.css", "text/css; charset=utf-8"]],
  ["/app.js", ["./public/app.js", "text/javascript; charset=utf-8"]],
  ["/lib/format.js", ["./public/lib/format.js", "text/javascript; charset=utf-8"]],
  ["/data/lessons.json", ["./public/data/lessons.json", "application/json; charset=utf-8"]]
]);

const server = createServer(async (request, response) => {
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("X-Content-Type-Options", "nosniff");

  if (request.method !== "GET" && request.method !== "HEAD") {
    response.writeHead(405, { Allow: "GET, HEAD" });
    response.end();
    return;
  }

  let pathname;
  try {
    pathname = new URL(request.url ?? "/", BASE_URL).pathname;
  } catch {
    response.writeHead(400);
    response.end();
    return;
  }

  console.log(`${request.method} ${pathname}`);
  const route = routes.get(pathname);
  if (!route) {
    response.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    response.end(request.method === "HEAD" ? undefined : "Không có tài nguyên này.");
    return;
  }

  try {
    const [file, contentType] = route;
    const body = await readFile(new URL(file, import.meta.url));
    response.writeHead(200, { "Content-Type": contentType });
    response.end(request.method === "HEAD" ? undefined : body);
  } catch (error) {
    console.error("Không đọc được tệp đã cấu hình:", error);
    response.writeHead(500, { "Content-Type": "text/plain; charset=utf-8" });
    response.end(request.method === "HEAD" ? undefined : "Không thể đọc tài nguyên.");
  }
});

server.on("error", (error) => {
  console.error("Không khởi động được máy chủ:", error.message);
  process.exitCode = 1;
});

server.listen(PORT, HOST, () => {
  console.log(`Mở ${BASE_URL}/`);
});
```

Danh sách `routes` cố ý cố định: không biến mọi URL thành một đường dẫn tệp tùy ý, không liệt kê toàn bộ thư mục dự án. Thêm tài nguyên vào ví dụ phải thêm cả ánh xạ và kiểu nội dung. Đây là sự đánh đổi để bài thực hành nhỏ và dễ quan sát, không phải thiết kế máy chủ tổng quát.

`new URL(file, import.meta.url)` giải đường dẫn từ vị trí `server.mjs`. Các tệp vì thế được đọc theo vị trí dự án đã khai báo, không phụ thuộc giả định ngầm về thư mục làm việc hiện tại. Lệnh khởi động vẫn được trình bày tại thư mục gốc để tránh chạy nhầm một `server.mjs` khác.

### Trang `public/index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành trình duyệt</title>
  <link rel="icon" href="data:,">
  <link rel="stylesheet" href="./styles.css">
  <script type="module" src="./app.js"></script>
</head>
<body>
  <main>
    <h1>Danh sách bài học</h1>
    <p>Bấm nút để tải dữ liệu thử nghiệm từ chính máy chủ này.</p>
    <button id="load-lessons" type="button">Tải bài học</button>
    <p id="status" role="status">Chưa tải dữ liệu.</p>
    <ul id="lessons"></ul>
  </main>
</body>
</html>
```

`type="module"` cho biết `app.js` dùng cú pháp module. Với thẻ module không có `async` này, mã khởi tạo được xử lý theo cơ chế module sau khi HTML đã phân tích; không cần thời gian chờ cố định để đoán lúc nút xuất hiện. `format.js` được nhập từ `app.js`, không cần thêm thẻ script thứ hai cho nó.

### Kiểu dáng `public/styles.css`

```css
:root {
  font-family: system-ui, sans-serif;
  line-height: 1.6;
  color: #172032;
  background: #f3f6fa;
}

main {
  max-width: 42rem;
  margin: 2rem auto;
  padding: 1.5rem;
  background: white;
  border: 1px solid #d8e0eb;
  border-radius: 0.75rem;
}

button {
  padding: 0.6rem 1rem;
  font: inherit;
  cursor: pointer;
}

button:disabled {
  cursor: wait;
}

#status {
  min-height: 1.6em;
}

#status[data-state="error"] {
  color: #a22020;
}
```

### Hàm định dạng `public/lib/format.js`

```javascript
export function formatSummary(lessons) {
  const totalMinutes = lessons.reduce((sum, lesson) => sum + lesson.minutes, 0);
  return `Đã tải ${lessons.length} bài, tổng ${totalMinutes} phút.`;
}
```

### Dữ liệu `public/data/lessons.json`

```json
[
  { "title": "Đọc Network", "minutes": 20 },
  { "title": "Đặt breakpoint", "minutes": 25 }
]
```

### Giao diện `public/app.js`

```javascript
import { formatSummary } from "./lib/format.js";

const button = document.querySelector("#load-lessons");
const status = document.querySelector("#status");
const list = document.querySelector("#lessons");

if (!(button instanceof HTMLButtonElement) ||
    !(status instanceof HTMLElement) ||
    !(list instanceof HTMLUListElement)) {
  throw new Error("Thiếu phần tử bắt buộc của trang bài học.");
}

function validateLessons(value) {
  if (!Array.isArray(value)) {
    throw new Error("Dữ liệu phải là một mảng bài học.");
  }
  const valid = value.every((lesson) =>
    lesson !== null &&
    typeof lesson === "object" &&
    typeof lesson.title === "string" &&
    lesson.title.trim().length >= 1 &&
    lesson.title.trim().length <= 80 &&
    Number.isInteger(lesson.minutes) &&
    lesson.minutes > 0 &&
    lesson.minutes <= 180
  );
  if (!valid) {
    throw new Error("Mỗi bài cần tên hợp lệ và thời lượng nguyên từ 1 đến 180 phút.");
  }
  return value;
}

async function loadLessons() {
  button.disabled = true;
  status.dataset.state = "loading";
  status.textContent = "Đang tải dữ liệu...";
  list.replaceChildren();

  try {
    const response = await fetch("./data/lessons.json");
    if (!response.ok) {
      throw new Error(`Máy chủ trả HTTP ${response.status}.`);
    }
    const lessons = validateLessons(await response.json());
    const fragment = document.createDocumentFragment();

    for (const lesson of lessons) {
      const item = document.createElement("li");
      item.textContent = `${lesson.title} — ${lesson.minutes} phút`;
      fragment.append(item);
    }

    list.replaceChildren(fragment);
    status.dataset.state = "ready";
    status.textContent = formatSummary(lessons);
    console.info("Đã hiển thị danh sách", { count: lessons.length });
  } catch (error) {
    status.dataset.state = "error";
    status.textContent = "Không tải được danh sách. Xem Console và Network.";
    console.error("Tải bài học thất bại:", error);
  } finally {
    button.disabled = false;
  }
}

button.addEventListener("click", loadLessons);
console.info("Ứng dụng đã khởi tạo", { url: location.href });
```

JSON cùng nguồn với trang nên không cần cấu hình CORS cho ví dụ. Mảng rỗng được chấp nhận: 0 dòng và tổng 0 phút là kết quả hợp lệ, khác với lỗi tải. Bản ghi có `minutes: "20"` bị từ chối vì hợp đồng yêu cầu số nguyên, không tự đoán từ chuỗi.

Ba quyết định giúp sản phẩm dễ kiểm thử:

- **Tách tải và xác thực:** HTTP thành công mới qua bước đọc JSON, rồi còn phải kiểm tra cấu trúc dữ liệu. Không dùng một tín hiệu “200” để thay cho mọi điều kiện.
- **Tách tính toán khỏi DOM:** `formatSummary()` chỉ phụ thuộc mảng dữ liệu, có thể kiểm thử riêng. Trên trang, có thể dừng tại lúc gọi hàm để đối chiếu đầu vào.
- **Một nơi hiển thị trạng thái:** `loading`, `ready` và `error` đi cùng thông báo. `finally` bật lại nút cả khi lỗi để người học sửa tệp và thử lại, không cần tải lại chỉ để thoát trạng thái khóa nút.

Tên bài được ghi bằng `textContent` nên được hiển thị như văn bản. Không cần biến JSON thành HTML để tạo danh sách.

**Nhánh biên của sản phẩm:** Thay toàn bộ JSON bằng `[]`, lưu rồi bấm lại. Yêu cầu vẫn nhận `200`, danh sách không có dòng và trạng thái phải là `ready` với thông báo “Đã tải 0 bài, tổng 0 phút.” Đây là kết quả nghiệp vụ rỗng, không phải lỗi kết nối. Sau đó thử một bản ghi có `minutes: "20"`: dù nhận `200`, trang phải chuyển sang `error`, không để lại danh sách cũ và bật lại nút. Khôi phục hai bản ghi số nguyên để xác nhận đầu ra 45 phút trở lại. Hai lượt đối chứng tách rõ “không có dữ liệu” khỏi “dữ liệu sai hợp đồng”.

## 4. Khởi động và xác minh từng lớp

Mở terminal tại `browser-lab` rồi chạy:

```sh
node --version
node server.mjs
```

Lệnh thứ hai chiếm terminal trong lúc máy chủ chạy. Khi thấy dòng `Mở http://127.0.0.1:5173/`, mở **đúng URL HTTP đó**. Không mở lại bản `index.html` dạng tệp cục bộ trong lịch sử trình duyệt.

Lượt đối chiếu ban đầu:

1. Trang có tiêu đề “Danh sách bài học”, nút tải và thông báo “Chưa tải dữ liệu”. JSON chưa được ứng dụng yêu cầu.
2. Mở DevTools từ menu trình duyệt, chọn Network, bảo đảm đang ghi và tải lại trang.
3. Kiểm tra document, CSS, `app.js`, `format.js` đều nhận thành công với kiểu nội dung phù hợp.
4. Trong Console, tìm “Ứng dụng đã khởi tạo” cùng URL đúng. Không có thông báo này thì chưa nên đi tìm lỗi dữ liệu JSON.
5. Bấm “Tải bài học”; JSON xuất hiện trong Network, trang có hai dòng và tổng 45 phút.

Máy chủ không tự mở tab, không tự tải lại trang và không có hot module replacement. Sau khi sửa HTML, CSS, JavaScript hoặc JSON, **lưu tệp rồi tải lại hoặc thực hiện lại thao tác liên quan**. Máy chủ đọc nội dung tệp cho từng yêu cầu. Nếu sửa chính `server.mjs`, dừng bằng `Ctrl+C`, khởi động lại rồi kiểm tra cấu hình mới.

Nếu cổng bị dùng, lỗi như `EADDRINUSE` ở terminal không phải lỗi DOM. Xác định tiến trình của chính mình hoặc đổi `PORT`, khởi động lại và dùng URL mới được in ra. Không dừng tiến trình không rõ mục đích chỉ để giành một cổng. Trang cũ vẫn hiển thị không chứng minh máy chủ mới đã khởi động thành công.

## 5. Dùng DevTools để lần theo một lượt bấm

Bắt đầu từ nơi có bằng chứng, không từ thói quen sửa mã:

```mermaid
flowchart TD
    A["Mở đúng URL HTTP"] --> B["Network: nhận HTML và module đúng?"]
    B --> C["Console: khởi tạo hay ngoại lệ?"]
    C --> D["Bấm tải và quan sát yêu cầu JSON"]
    D --> E["Sources: dừng để kiểm tra dữ liệu"]
    E --> F["Elements: kiểm tra DOM sau cập nhật"]
    F --> G["Ghi nguyên nhân, sửa nguồn, thử lại"]
```

### Network: thứ mà máy chủ thực sự gửi

Chọn đúng yêu cầu JSON và đọc **Request URL**, **Status**, **Content-Type**, **Response**. URL mẫu kết thúc bằng `/data/lessons.json`, response là mảng hai bản ghi. **Initiator** giúp tìm lời gọi tạo request. Nếu không thấy nó, bỏ bộ lọc có thể đang che rồi tái hiện thao tác.

Dùng Clear trước lượt thử để tách bằng chứng. Khi cần giữ lịch sử qua điều hướng mới dùng Preserve log. Không gọi việc thiếu request trong bảng vừa được xóa là “máy chủ không trả dữ liệu”; phải thực hiện lại thao tác tạo request.

### Console: đối chiếu ngữ cảnh và lỗi của lượt thử

Console xem log và thử biểu thức trong ngữ cảnh trang được chọn:

```javascript
location.href
document.querySelector("#status").dataset.state
document.querySelectorAll("#lessons > li").length
```

Sau lượt thành công, hai giá trị cuối là `"ready"` và `2`. Nếu DevTools thuộc tab khác hoặc đang chọn iframe khác, chúng không mô tả trang cần kiểm tra. Đọc tên tệp và tái hiện tối thiểu trước khi gán một lỗi đỏ từ phần mở rộng hoặc tab cũ cho lần sửa vừa làm.

Không dán lệnh không hiểu vào Console của website đang đăng nhập. Bài này chỉ cần mã tự viết trên trang thử nghiệm của mình.

### Sources: nhìn dữ liệu trước khi sửa

Mở `app.js`, đặt breakpoint tại dòng tạo `fragment`, sau bước xác thực. Bấm nút; khi dừng, xem `lessons`, Scope và Call Stack. Tiếp tục từng bước để thấy `li` được tạo và danh sách được thay. Nếu chưa tới breakpoint, kiểm tra ngoại lệ hoặc nhánh trước đó, không thêm độ trễ tùy ý.

Lỗi bị `catch` có thể được ghi ra Console mà không làm trang dừng theo thiết lập mặc định. Khi cần, chọn chế độ dừng ở exception phù hợp để quan sát điểm phát sinh; tắt lại sau lượt điều tra để tránh dừng ở ngoại lệ không liên quan.

### Elements: DOM đang có khác nguồn đã lưu

Chọn `#status` để kiểm tra `data-state` và văn bản, chọn `#lessons` để xem các phần tử con. Có thể sửa thử CSS trong Elements để kiểm chứng giả thuyết. Thay đổi tạm đó không tự trở thành nội dung của `styles.css`; lưu vào tệp nguồn rồi tải lại để xác nhận.

Ví dụ không có build nên mã nhận được khá trực tiếp. Khi dùng công cụ biên dịch ở dự án khác, phân biệt nguồn hiển thị qua source map với JavaScript thực tế được gửi. Breakpoint trong bản cũ không mô tả bản mới chỉ vì tên tệp giống nhau.

## 6. Tạo lỗi có kiểm soát để kiểm tra cách quan sát

Mỗi lượt chỉ đổi một điều trong **bản sao thực hành**, ghi dự đoán, thử rồi hoàn nguyên. Không tạo lỗi trên dự án đang phục vụ người khác.

| Thay đổi chủ động | Bằng chứng dự kiến | Cách đưa về đúng |
| --- | --- | --- |
| HTML đổi `./app.js` thành `./app-wrong.js` | Request module `404`; không có log khởi tạo | Sửa URL, lưu HTML, tải lại |
| Import đổi thành `./lib/missing.js` | Entry có thể `200` nhưng phụ thuộc `404`; ứng dụng không khởi tạo bình thường | Kiểm tra cả đồ thị import |
| Fetch đổi thành `./data/missing.json` | Bấm nút mới thấy `404`; trang báo lỗi, nút được bật lại | Khôi phục đường dẫn và thử lại |
| JSON đổi số `20` thành chuỗi `"20"` | HTTP `200` nhưng kiểm tra dữ liệu thất bại | Sửa hợp đồng dữ liệu, không tắt xác thực |
| Bỏ dấu phẩy giữa các thuộc tính JSON | HTTP có thể `200` nhưng parse JSON thất bại | Đọc Response, sửa cú pháp JSON |
| Đổi `id="status"` trong HTML thành tên khác | Module đã tải nhưng lỗi phần tử bắt buộc trước khi gắn listener | Đối chiếu selector với DOM |

Đặc biệt, URL `.js` có thể nhận `200` nhưng body lại là HTML vì cấu hình fallback sai. Trình duyệt không coi HTML là module chỉ vì tên đường dẫn kết thúc bằng `.js`. Kiểm tra Content-Type, Response và ánh xạ máy chủ; không tắt kiểm tra của trình duyệt làm cách sửa.

`fetch()` không tự từ chối Promise chỉ vì status HTTP là `404`, nên ví dụ kiểm tra `response.ok`. Khi máy chủ dừng hẳn, yêu cầu có thể thất bại trước lúc có phản hồi HTTP. Đối chiếu Network và terminal thay vì lệ thuộc vào một chuỗi thông báo lỗi giống nhau trên mọi trình duyệt.

## 7. Kiểm soát cache và trạng thái thử nghiệm

Máy chủ gửi `Cache-Control: no-store` để giảm nhiễu lưu trữ phản hồi. Điều đó không xóa mọi trạng thái: DOM đang mở vẫn tồn tại đến lúc thay đổi hoặc tải lại; cookie, local storage và service worker là những cơ chế riêng.

Khi điều tra môi trường có cache, tra Network reference về Disable cache khi DevTools mở và cách đọc nguồn phản hồi. Ghi lại điều kiện thử, không coi thiết lập đặc biệt của máy mình là hành vi của mọi người dùng. Với dự án mẫu, mỗi lần bấm đều gọi Fetch; không cần xóa toàn bộ dữ liệu trình duyệt để thử lại JSON.

Giữ vòng kiểm tra nhỏ: lưu đúng tệp, dùng đúng URL, phân biệt tab cũ và đọc Response hoặc Sources để tìm phần vừa sửa. Ghi cả việc có bật mô phỏng Offline/Throttling hay không. Không chẩn đoán CORS bằng cách liên tục thay cổng mà không ghi lại nguồn. HTML và JSON ở đây dùng chung địa chỉ; tách backend sang cổng khác trong bài sau là thay đổi kiến trúc có chủ đích.

## 8. Lưu bằng chứng hữu ích và kết thúc phiên

Một ghi nhận có thể ngắn nhưng phải tái hiện được:

```text
Bối cảnh: bản sao browser-lab, Node chạy server.mjs.
Trang: http://127.0.0.1:5173/
Thao tác: tải lại, bấm Tải bài học một lần.
Mong đợi: 2 dòng, tổng 45 phút.
Thực tế: thông báo lỗi, nút vẫn bấm lại được.
Network: /data/lessons.json trả 200, Content-Type application/json.
Response: minutes của bản ghi đầu là chuỗi "20".
Console: lỗi hợp đồng dữ liệu tại validateLessons.
Kết luận: phản hồi đã tới; lỗi nằm ở kiểu dữ liệu, không phải cổng.
Sửa: đổi về số 20, lưu JSON, bấm lại; đầu ra đúng.
```

Ảnh DevTools hay bản ghi mạng của môi trường thật có thể chứa token, cookie, URL riêng hoặc dữ liệu người dùng. Chỉ lấy phần cần thiết và kiểm tra trước khi chia sẻ. Dữ liệu giả giúp luyện quan sát mà không cần lộ thông tin nhạy cảm.

Kết thúc bằng `Ctrl+C` trong đúng terminal sở hữu máy chủ. Nếu mở nhiều dự án, kiểm tra thư mục và địa chỉ trước khi dừng. Đừng để hàng loạt máy chủ không rõ nguồn gốc chạy nền. Muốn tiếp tục hôm sau, lưu nguồn cùng lệnh khởi động; ảnh chụp DOM đã sửa tạm không thay cho mã nguồn.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả thực tế | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chạy `node public/app.js` để “mở trang”, rồi gặp lỗi không có `document` | Tệp giao diện cần môi trường trình duyệt; Node đang chạy mã ở môi trường khác | Chạy `node server.mjs`, mở URL HTTP được in, tìm log khởi tạo trong Console của trang. |
| Mở lại `file://` sau khi đã bật máy chủ | Tab không dùng origin HTTP đang kiểm thử; module và Fetch có thể không hoạt động như dự kiến | Nhập đúng URL `http://127.0.0.1:5173/`, xác nhận `location.href` rồi tạo một lượt Network mới. |
| Đổi URL script thành `/public/app.js` vì thấy thư mục `public` trên đĩa | Máy chủ không có ánh xạ đó nên trả `404`; mã chưa được thực thi | Đối chiếu `routes`, sửa thành `/app.js`, lưu HTML và tải lại; kiểm tra cả status và body. |
| Chỉ thấy entry `200` rồi bỏ qua module phụ thuộc bị lỗi | Đồ thị module chưa nạp xong nên listener có thể chưa được gắn | Mở request của phụ thuộc và Initiator, sửa đúng import hoặc ánh xạ, xác nhận lại log khởi tạo trước khi bấm nút. |
| Gỡ kiểm tra dữ liệu vì JSON đã trả `200` | Thành công HTTP không bảo đảm parse và schema; dữ liệu sai có thể tạo đầu ra không đáng tin | Giữ `response.ok`, bước parse và `validateLessons()` riêng; sửa kiểu hoặc miền giá trị theo lỗi quan sát được. |
| Chụp DOM đã sửa trong Elements rồi coi là bản sửa đã lưu | Đó là trạng thái tạm của tài liệu; tải lại vẫn có thể nhận CSS hoặc HTML cũ | Sửa tệp nguồn, lưu rồi tải lại; kiểm tra Response hoặc Sources cùng DOM mới. |
| Thử lại ở tab cũ sau khi máy chủ đổi cổng, hoặc quên tắt mô phỏng Offline | Kết quả thuộc origin hay điều kiện mạng khác, khiến việc sửa đi sai hướng | Ghi URL mới, mở đúng tab, khôi phục điều kiện mạng chủ định, Clear rồi tái hiện lại một thao tác. |

## Bài thực hành

Mỗi bài dùng một bản sao hoặc bộ dữ kiện riêng. Ghi dự đoán và kết quả trước khi mở gợi ý.

1. **Từ tệp sang URL.** Một máy chủ tại `http://127.0.0.1:5173` chỉ ánh xạ `/` tới `public/index.html`, `/assets/ui.js` tới `public/ui.js` và `/data/units.json` tới `public/data/units.json`. Trang ở `/` khai báo `<script type="module" src="./assets/ui.js"></script>`; trong module có `fetch("./data/units.json")`. Lập bảng URL tuyệt đối và tệp đĩa cho hai request. Ghi thêm status dự kiến khi thử `/public/ui.js` và cách xác nhận ánh xạ trong Network.
2. **Khoanh vùng module chưa khởi tạo.** Ở dự án mẫu, một lượt tải lại có document `200`, `/app.js` `200`, `/lib/format.js` `404`, không có log “Ứng dụng đã khởi tạo”. Bấm nút không sinh request JSON. Nộp kết luận ở đúng lớp, hai bằng chứng cần xem trong Network và một điều kiện đạt sau sửa. Không chỉnh công thức tổng thời lượng để xử lý lỗi này.
3. **Phân biệt rỗng, sai và hợp lệ.** Giữ nguyên code mẫu, lần lượt cho JSON là A: `[]`; B: `[{"title":"Đọc DOM","minutes":"20"}]`; C: `[{"title":"Đọc DOM","minutes":10},{"title":"Đặt breakpoint","minutes":30}]`. Mỗi phản hồi đều là `200` và JSON đúng cú pháp. Với mỗi lượt bấm đã hoàn tất, nộp `data-state`, số dòng, nội dung thông báo chính và trạng thái khóa nút. Giải thích bước nào phân biệt B với A.
4. **Thiết kế một lượt bàn giao có thể tái hiện.** Bạn sửa bản sao mẫu để `PORT = 5174`, đổi màu trong `styles.css` và đổi JSON thành hai bài “DOM” 120 phút, “Fetch” 60 phút. Tiến trình cũ ở 5173 vẫn đang chạy trong terminal của chính bạn; không có chế độ theo dõi tệp. Lập quy trình khởi động và nghiệm thu gồm: xử lý đúng tiến trình, URL đích, bằng chứng CSS, dữ liệu và DOM, rồi cách kết thúc. Nộp bản ghi ngắn chứa URL, thao tác, đầu ra mong đợi, đầu ra thực tế và ít nhất hai bằng chứng, không gửi log có token hay dữ liệu thật.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Module được yêu cầu ở `http://127.0.0.1:5173/assets/ui.js` và máy chủ đọc `public/ui.js`. Fetch trong cửa sổ giải URL tương đối theo base của tài liệu ở `/`, nên yêu cầu là `http://127.0.0.1:5173/data/units.json`, đọc `public/data/units.json`; nó không tự dùng thư mục `/assets/` của file JavaScript. `/public/ui.js` nhận `404` vì không có route. Xem Request URL, status và Response để đối chiếu, thay vì suy đường công khai từ cây thư mục.
2. Đây là lỗi nạp phụ thuộc của đồ thị module, xảy ra trước lượt tải dữ liệu của handler. Xem Request URL/Response của `/lib/format.js` và Initiator hoặc import trong `/app.js`. Sửa file hay ánh xạ để phụ thuộc tải đúng kiểu nội dung; sau tải lại phải thấy log khởi tạo, rồi bấm mới thấy JSON và đầu ra 45 phút. Entry `200` riêng lẻ không chứng minh toàn bộ module đã được đánh giá.
3. A: `ready`, 0 dòng, “Đã tải 0 bài, tổng 0 phút.”, nút không khóa. B: `error`, 0 dòng, “Không tải được danh sách. Xem Console và Network.”, nút không khóa; Console nêu lỗi hợp đồng vì `minutes` là chuỗi. C: `ready`, 2 dòng, “Đã tải 2 bài, tổng 40 phút.”, nút không khóa. `validateLessons()` chấp nhận mảng rỗng nhưng từ chối kiểu chuỗi của B; bước `finally` bật lại nút ở cả ba lượt.
4. Lưu các tệp; dừng tiến trình 5173 bằng `Ctrl+C` trong terminal đã xác định thuộc mình, rồi chạy lại `node server.mjs`. Chờ xác nhận lắng nghe và mở `http://127.0.0.1:5174/`, không dùng tab 5173 làm bằng chứng. Tải lại với Network đang ghi: xác nhận CSS phản hồi chứa màu mới; bấm nút, kiểm tra JSON là số 120 và 60, rồi xác nhận 2 `li`, trạng thái `ready` và tổng 180 phút. Bản ghi có thể ghi “URL 5174; tải lại và bấm một lần; mong đợi/thực tế 2 bài, 180 phút; Network JSON 200 đúng body; Elements 2 li và màu từ CSS mới”. Kết thúc bằng `Ctrl+C` ở terminal sở hữu tiến trình mới. Cần khởi động lại vì thay `PORT` là thay mã máy chủ đang được nạp; chỉ lưu tệp không chuyển tiến trình sang cổng mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `public/app.js` được nhận qua `/app.js` mà không phải `/public/app.js`?
2. `app.js` trả `200` nhưng `format.js` trả `404` thì thiết lập JavaScript đã thành công chưa?
3. JSON trả `200` nhưng trang báo lỗi dữ liệu: nên kiểm tra gì trước khi đổi cổng?
4. Sau khi sửa màu trong Elements, vì sao tải lại có thể làm màu trở về?
5. Sửa `server.mjs` khác sửa `lessons.json` thế nào với tiến trình mẫu?
6. Trang vẫn hiển thị sau khi dừng máy chủ. Điều đó chứng minh được máy chủ đang phục vụ không? Cần thao tác nào để kiểm tra lại và vì sao?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. URL do máy chủ ánh xạ trong `routes`. Tên thư mục đĩa `public` không tự trở thành tiền tố URL; request phải khớp đường công khai đã khai báo.
2. Chưa. Entry còn phụ thuộc module nhập vào; lỗi tải phụ thuộc chặn việc khởi tạo bình thường. Cần kiểm tra đồ thị import và log khởi tạo, không chỉ một dòng `200`.
3. Đọc Response và Console để tách lỗi parse khỏi lỗi hợp đồng dữ liệu. Phản hồi tới được máy không chứng minh dữ liệu dùng được; đổi cổng không sửa kiểu `minutes` sai.
4. Elements sửa trạng thái đang xem, không mặc nhiên ghi lại `styles.css`. Muốn giữ màu, đưa thay đổi vào nguồn, lưu và tải lại để kiểm chứng nội dung mới.
5. Máy chủ đọc JSON mỗi yêu cầu nên sửa tệp đã lưu có thể thấy ở lượt bấm tiếp theo. `server.mjs` đã được tiến trình nạp, nên thay cấu hình cần dừng và khởi động lại vì mẫu không có cơ chế theo dõi.
6. Không. DOM của tài liệu đã tải có thể còn trong tab; nó không phải phép thử liveness của máy chủ. Tạo một request mới, chẳng hạn tải lại hoặc bấm tải JSON, rồi đối chiếu Network và terminal; ghi điều kiện cache/mạng để không nhầm phản hồi cũ với phục vụ mới.

</details>

## Checklist nghiệm thu

- [ ] Lệnh khởi động đang chạy đúng `server.mjs` của bản sao cần thử và không có lỗi lắng nghe.
- [ ] Tab đang mở đúng scheme, host và cổng được tiến trình in ra, không phải `file://` hay tab cũ.
- [ ] Document, CSS, entry module và phụ thuộc đều có status, kiểu nội dung và Response đúng mong đợi.
- [ ] Console của đúng ngữ cảnh có log khởi tạo; mọi ngoại lệ liên quan đã được tái hiện và giải thích.
- [ ] Sau một lần bấm, JSON đúng URL, đầu vào là hai thời lượng số 20 và 25.
- [ ] Elements cho thấy đúng 2 dòng, `data-state="ready"` và thông báo tổng 45 phút.
- [ ] Mảng rỗng cho trạng thái thành công với 0 dòng; dữ liệu sai hợp đồng cho lỗi và bật lại nút.
- [ ] Thay đổi muốn giữ đã lưu vào nguồn và vẫn có hiệu lực sau khi tải lại, không chỉ trong Elements.
- [ ] Bản ghi kiểm thử ghi URL, thao tác, điều kiện cache/mạng, mong đợi và thực tế, không chứa thông tin riêng.
- [ ] Máy chủ thử nghiệm được dừng trong đúng terminal khi kết thúc; không dừng tiến trình chưa rõ chủ sở hữu.

## Ghi nhớ

Mục tiêu không phải mở đủ mọi panel mà là tạo vòng lặp ngắn: **lưu nguồn → yêu cầu đúng tài nguyên → xác minh dữ liệu → quan sát thực thi → kiểm tra DOM → sửa đúng nguyên nhân**. Giữ môi trường và lượt tái hiện nhất quán để mỗi bằng chứng trả lời đúng câu hỏi đang điều tra.

## Tài liệu tham khảo

- [Node.js HTTP documentation](https://nodejs.org/api/http.html) — tra cứu tạo máy chủ, sự kiện lỗi, header và kết thúc phản hồi.
- [Node.js File system documentation](https://nodejs.org/api/fs.html) — tra cứu Promise API và `readFile()` khi đọc tệp đã khai báo.
- [WHATWG HTML Standard: Scripting](https://html.spec.whatwg.org/multipage/scripting.html) — đối chiếu `type="module"`, phụ thuộc module và xử lý script.
- [Chrome DevTools: Inspect network activity](https://developer.chrome.com/docs/devtools/network/) — thực hành ghi nhận yêu cầu và kiểm tra tài nguyên.
- [Chrome DevTools: Network features reference](https://developer.chrome.com/docs/devtools/network/reference/) — tra cứu Preserve log, bộ lọc và kiểm tra cache.
- [Chrome DevTools: Console overview](https://developer.chrome.com/docs/devtools/console/) — thử biểu thức và đọc log trong ngữ cảnh trang.
- [Chrome DevTools: Pause your code with breakpoints](https://developer.chrome.com/docs/devtools/javascript/breakpoints/) — chọn breakpoint dòng mã hoặc exception theo câu hỏi điều tra.
- [Chrome DevTools: Viewing and changing the DOM](https://developer.chrome.com/docs/devtools/dom/) — đối chiếu cây DOM hiện tại và chỉnh sửa tạm trong Elements.
