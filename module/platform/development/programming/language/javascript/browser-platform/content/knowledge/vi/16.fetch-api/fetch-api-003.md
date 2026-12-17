# Xây dựng header, query string và phần thân yêu cầu

> **Trọng tâm bài học:** Dựng URL/query, header và body sao cho cùng diễn tả đúng một hợp đồng dữ liệu. **Nguyên tắc cốt lõi:** Chuẩn hóa giá trị trước khi mã hóa, để header khớp với body và phân biệt việc dựng `Request` với việc gửi yêu cầu thành công.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt vai trò của URL/query, header và body trong một yêu cầu cụ thể.
- Dùng `URL` cùng `URLSearchParams` thay vì nối chuỗi query thủ công.
- Chọn đúng cách biểu diễn: JSON, biểu mẫu URL-encoded hoặc `FormData`.
- Giữ header mô tả đúng body, nhất là `Content-Type` và multipart boundary.
- Kiểm tra bản yêu cầu bằng cách đọc một bản sao nhỏ, không tiêu thụ body gốc.
- Phân biệt kiểm thử việc dựng yêu cầu với kiểm thử gửi yêu cầu trong trình duyệt.

### Bối cảnh và kiến thức cần có

Một yêu cầu API có thể đúng cú pháp JavaScript nhưng diễn tả sai dữ liệu: số lượng thành chuỗi ngoài ý muốn, một nhãn bị mất vì dùng sai thao tác query, hoặc header báo JSON trong khi body là dữ liệu biểu mẫu. Bài này tập trung vào bước **xây dựng và quan sát `Request` trước khi có bất kỳ hoạt động gửi nào**.

Trong phạm vi JavaScript trên nền tảng trình duyệt, ta nối ba lớp công việc: đọc dữ liệu biểu mẫu, chuẩn hóa thành dữ liệu có kiểu của ứng dụng, rồi chọn cách biểu diễn phù hợp cho API. Mọi dữ liệu thực hành là danh mục khóa học giả lập có sẵn trong mã. Bài không dùng tài khoản, cookie, token, máy chủ thật hay lời gọi mạng.

Bạn cần biết object, array, `Map`, `JSON.stringify()`, hàm `async`, `await`, thao tác DOM cơ bản và sự kiện `submit`. Chưa cần một backend. Chạy demo bằng trình duyệt hiện đại có `Request`, `Headers`, `URL`, `URLSearchParams`, `FormData`, `TextDecoder`; không cài thư viện.

## 1. Hợp đồng dữ liệu đứng trước cách mã hóa

Trước khi viết mã, hãy trả lời: endpoint nào, phương thức nào, dữ liệu có những trường gì, mỗi trường có kiểu gì và nằm ở đâu? Không có quy tắc rằng mọi dữ liệu đều nên đặt trong query hoặc mọi API đều nhận JSON.

| Thành phần | Câu hỏi cần trả lời | Quy ước của ví dụ trong bài |
| --- | --- | --- |
| URL/path | Ta đang mô tả thao tác nào? | Một địa chỉ cố định cho bản xem trước danh mục |
| Query string | Những tham số nào thuộc URL? | Các trường biểu diễn bằng chuỗi; `tag` có thể lặp |
| Header | Thông tin mô tả nào đi kèm? | `Accept` và `Content-Type` khi cần |
| Body | Nội dung có cấu trúc nào đi kèm phương thức? | Một bản lựa chọn khóa học; có ba cách mã hóa POST |
| Phương thức | Hợp đồng API cho phép gì? | GET không có body; POST có body |

`new Request(url, options)` chỉ tạo đối tượng yêu cầu. Nó **không tự gửi** yêu cầu. Trong Fetch của trình duyệt, GET và HEAD không nhận body; constructor ném `TypeError` nếu cấu hình có body không rỗng theo nghĩa không phải `null`. Một body là chuỗi rỗng vẫn là body, không phải `null`. Nguồn chuẩn: [WHATWG Fetch, Request class](https://fetch.spec.whatwg.org/#request-class).

Demo dùng duy nhất `https://catalog.example.invalid/api/catalog-preview` làm định danh giả lập. Địa chỉ này không phải API để truy cập. Không thêm thao tác gửi nhằm “xem server trả gì”. Một `Request` tạo được cũng không chứng minh server tồn tại, server chấp nhận hợp đồng hay trình duyệt sẽ truyền thành công.

### Hợp đồng giả lập dùng xuyên suốt

Một bản lựa chọn có các trường:

| Trường | Kiểu trong ứng dụng | Ràng buộc của bài |
| --- | --- | --- |
| `courseId` | string | Một trong ba mã khóa học cố định |
| `title` | string | Tra từ danh mục, không lấy từ ô nhập tự do |
| `copies` | number nguyên | Từ 1 đến 5 |
| `includeOutline` | boolean | Có/không kèm đề cương |
| `tags` | string[] | Tra từ danh mục, giữ đúng thứ tự |

Đây là hợp đồng học tập do ta đặt ra, không phải chuẩn chung của API khóa học. Trong một sản phẩm thật, tài liệu API phải quy định cách server chuyển chuỗi biểu mẫu trở lại số, boolean và danh sách.

### Luồng quyết định biểu diễn

```mermaid
flowchart TD
  A["Đọc lựa chọn khóa học, số bản và đề cương"] --> B{"Dữ liệu đúng hợp đồng?"}
  B -->|Không| C["Báo lỗi; không tạo bản xem trước"]
  B -->|Có| D["Tạo bản ghi có kiểu và các cặp trường"]
  D --> E{"Cách biểu diễn đã chọn?"}
  E -->|Query| F["GET: URLSearchParams trong URL, không body"]
  E -->|JSON| G["POST: JSON.stringify và Content-Type JSON"]
  E -->|URL-encoded| H["POST: body URLSearchParams, kiểu tự sinh"]
  E -->|Multipart| I["POST: body FormData, boundary tự sinh"]
  F --> J["Dựng Request; không gửi mạng"]
  G --> J
  H --> J
  I --> J
  J --> K["Đọc bản sao body nhỏ nếu có"]
  K --> L{"Kết quả còn cùng revision?"}
  L -->|Có| M["Hiển thị snapshot bằng textContent"]
  L -->|Không| N["Bỏ kết quả cũ, giữ trạng thái mới"]
```

Các nhánh chia sẻ cùng schema nhưng có biểu diễn khác nhau. Nhánh lỗi dừng trước constructor; nhánh kết quả cũ dừng trước khi cập nhật DOM. Sơ đồ không có bước gửi mạng hay suy luận phản hồi server.

## 2. Dựng query bằng dữ liệu chưa mã hóa

Một URL hoàn chỉnh nên được xử lý bằng `URL`. Thuộc tính `searchParams` cung cấp `URLSearchParams` cho phần query. API này làm việc với các cặp tên/giá trị dạng chuỗi, không tự thiết kế schema cho ứng dụng.

```js
{
  const url = new URL("https://catalog.example.invalid/api/catalog-preview");
  url.searchParams.set("title", "JavaScript + Fetch");
  url.searchParams.set("copies", String(2));
  url.searchParams.append("tag", "javascript");
  url.searchParams.append("tag", "fetch");

  console.log(url.searchParams.get("title")); // JavaScript + Fetch
  console.log(url.searchParams.getAll("tag")); // ["javascript", "fetch"]
  console.log(url.searchParams.get("copies")); // "2", không phải number
  console.log(url.search);
  // ?title=JavaScript+%2B+Fetch&copies=2&tag=javascript&tag=fetch
}
```

`set()` đặt một giá trị cho tên đó và bỏ những giá trị trùng tên còn lại; `append()` thêm một cặp mới. Với danh sách, dùng các cặp lặp và đọc bằng `getAll()`. Không đưa cả URL vào constructor `URLSearchParams`; dùng `new URL(fullUrl).searchParams`. Xem [MDN: URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams).

### Dấu cộng, khoảng trắng và việc mã hóa hai lần

`URLSearchParams` dùng bộ tuần tự hóa `application/x-www-form-urlencoded`: khoảng trắng được biểu diễn thành `+`, còn dấu cộng trong dữ liệu thành `%2B`. Hãy truyền **giá trị nguyên gốc**, không gọi `encodeURIComponent()` trước rồi lại đưa kết quả vào `searchParams`. Đối chiếu [WHATWG URL, URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams).

```js
{
  const params = new URLSearchParams();
  params.set("title", "Sự kiện & biểu mẫu");
  const serialized = params.toString();
  const restored = new URLSearchParams(serialized);
  console.assert(restored.get("title") === "Sự kiện & biểu mẫu");
}
```

Tiêu chí kiểm tra nên là **khôi phục đúng dữ liệu**, không phải chuỗi URL nhìn giống văn bản ban đầu. Với ví dụ trên, ký tự `&` thuộc tiêu đề vẫn nằm trong một giá trị, không trở thành dấu phân cách tham số.

Trong ứng dụng, quyết định trước cách xử lý giá trị vắng mặt. Bài này luôn ghi rõ `includeOutline=true` hoặc `includeOutline=false`; không dùng sự hiện diện của tham số thay cho boolean. Không dùng `Boolean("false")` để đọc lại, vì chuỗi không rỗng đó cho kết quả `true`. Nếu endpoint quy định bỏ hẳn trường khi chưa chọn, hãy bỏ cặp tương ứng, không ghi chuỗi `"undefined"`.

## 3. Header: mô tả dữ liệu, không biến đổi dữ liệu

`Accept` nêu loại biểu diễn phản hồi mà phía gọi mong muốn. `Content-Type` mô tả biểu diễn nội dung đang mang theo. Hai header có hướng nghĩa khác nhau. Đặt `Content-Type: application/json` không tự chuyển một object thành JSON; đặt `Accept: application/json` không bảo đảm phản hồi thực tế là JSON. Nền tảng HTTP: [RFC 9110, Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3) và [Accept](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1).

```js
{
  const headers = new Headers();
  headers.set("Accept", "application/json");
  headers.set("Content-Type", "application/json");

  console.log(headers.get("content-type")); // application/json
  console.log([...headers]);
  // Tên header thường được hiển thị ở dạng chữ thường.
}
```

`Headers` chuẩn hóa tên, bỏ khoảng trắng đầu/cuối của giá trị và cung cấp `set()`, `get()`, `has()`, `delete()`, `append()`. Với một trường đơn như `Content-Type`, dùng `set()`, không ghép nhiều giá trị bằng `append()`. Quyền sửa header còn phụ thuộc đối tượng và ngữ cảnh; một `Headers` độc lập không phải giấy phép điều khiển mọi header của trình duyệt. Xem [MDN: Headers](https://developer.mozilla.org/en-US/docs/Web/API/Headers).

Trong bài, tập tên header và giá trị đều cố định. Không có ô nhập header tự do, thông tin xác thực hoặc thử sửa các header do trình duyệt quản lý. Header quan sát được trên đối tượng `Request` cũng không phải bản chụp đầy đủ của các header tầng truyền tải mà trình duyệt có thể bổ sung khi gửi.

### Chụp dữ liệu tại thời điểm dựng

```js
{
  const url = new URL("https://catalog.example.invalid/api/catalog-preview");
  const headers = new Headers({ Accept: "application/json" });
  const request = new Request(url, { headers, credentials: "omit" });

  url.searchParams.set("copies", "5");
  headers.set("Accept", "text/plain");
  console.assert(new URL(request.url).searchParams.has("copies") === false);
  console.assert(request.headers.get("accept") === "application/json");
}
```

Trong ví dụ constructor nhận URL và headers mới, sửa các biến nguồn sau đó không cập nhật đối tượng yêu cầu đã dựng. Muốn phản ánh dữ liệu biểu mẫu mới, hãy dựng yêu cầu mới từ snapshot dữ liệu đã kiểm tra. Không coi `Request` là liên kết sống tới các control DOM. Tham khảo tham số constructor tại [MDN: Request()](https://developer.mozilla.org/en-US/docs/Web/API/Request/Request).

## 4. Chọn body theo hợp đồng

| Cách biểu diễn | Dữ liệu thích hợp trong bài | Cách tạo body | Xử lý `Content-Type` |
| --- | --- | --- | --- |
| JSON | Bản ghi có number, boolean, array | `JSON.stringify(record)` | Đặt `application/json` |
| URL-encoded | Các cặp tên/giá trị văn bản | Đối tượng `URLSearchParams` | Để constructor suy ra |
| Multipart | Các trường biểu mẫu; demo chỉ có văn bản | Đối tượng `FormData` | Để constructor tạo kèm boundary |
| Không body | Nhánh GET với query | Không truyền thuộc tính `body` | Không gắn kiểu body chỉ cho có |

Fetch quy định cách trích xuất body từ các kiểu đầu vào. Một chuỗi thông thường mặc định có kiểu `text/plain;charset=UTF-8`; `URLSearchParams` có kiểu `application/x-www-form-urlencoded;charset=UTF-8`; `FormData` có kiểu multipart kèm boundary khi chưa có `Content-Type` do ứng dụng cung cấp. Xem [WHATWG Fetch, BodyInit/extract](https://fetch.spec.whatwg.org/#concept-bodyinit-extract).

### 4.1. JSON giữ cấu trúc dữ liệu của bản ghi này

```js
{
  const record = {
    courseId: "fetch-101",
    copies: 2,
    includeOutline: false,
    tags: ["javascript", "fetch"]
  };
  const request = new Request(
    "https://catalog.example.invalid/api/catalog-preview",
    {
      method: "POST",
      credentials: "omit",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(record)
    }
  );
  console.log(request.headers.get("content-type"));
}
```

Ở đây ta chủ động chọn các trường cần dùng; không serialize toàn bộ object trạng thái giao diện. Số `2` và boolean `false` vẫn có kiểu tương ứng khi parse JSON. Array `tags` vẫn là array. Không truyền trực tiếp plain object làm body và mong Fetch tự hiểu đó là JSON.

### 4.2. URL-encoded: số và boolean phải có quy ước chuỗi

```js
{
  const fields = new URLSearchParams([
    ["courseId", "fetch-101"],
    ["copies", "2"],
    ["includeOutline", "false"],
    ["tag", "javascript"],
    ["tag", "fetch"]
  ]);
  const request = new Request(
    "https://catalog.example.invalid/api/catalog-preview",
    { method: "POST", credentials: "omit", body: fields }
  );
  console.log(request.headers.get("content-type"));
  // application/x-www-form-urlencoded;charset=UTF-8
}
```

Truyền chính `URLSearchParams` giúp constructor nhận biết loại body. Nếu đổi thành `fields.toString()`, bạn đã truyền chuỗi; đừng giả định thông tin kiểu biểu mẫu vẫn tự đi kèm. Các trường lặp được giữ bằng mảng cặp, không bằng một object có khóa trùng nhau.

### 4.3. FormData: để bộ mã hóa quản lý boundary

```js
{
  const fields = new FormData();
  fields.append("courseId", "forms-101");
  fields.append("copies", "1");
  fields.append("includeOutline", "true");
  const request = new Request(
    "https://catalog.example.invalid/api/catalog-preview",
    { method: "POST", credentials: "omit", body: fields }
  );
  console.log(request.headers.get("content-type"));
  // multipart/form-data; boundary=... (giá trị boundary do bộ mã hóa tạo)
}
```

Không tự đặt `Content-Type: multipart/form-data` khi body là `FormData`. Phần header cần boundary khớp với body đã mã hóa; để nền tảng tạo đồng bộ hai phần. `FormData` không chỉ dành cho tệp, nhưng bài này chỉ dùng các trường văn bản cố định, không có tải tệp. Xem [MDN: Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects).

Một bản ghi có lồng object không tự trở thành cấu trúc lồng tương đương trong biểu mẫu. Hãy chọn schema rõ ràng: JSON cho cấu trúc, hoặc cặp trường theo đúng hợp đồng API. Đừng suy ra từ việc giao diện có một biểu mẫu rằng endpoint nhất định phải nhận `FormData`.

## 5. Quan sát body mà không đọc mất bản gốc

Body của yêu cầu là luồng có trạng thái sử dụng, không phải thuộc tính chuỗi để đọc tùy ý nhiều lần. Với body không `null`, sau khi đọc hết bằng `text()` hoặc một phương thức đọc tương đương, `bodyUsed` phản ánh việc đã đọc. Xem [MDN: Request.bodyUsed](https://developer.mozilla.org/en-US/docs/Web/API/Request/bodyUsed).

```js
{
  const request = new Request(
    "https://catalog.example.invalid/api/catalog-preview",
    { method: "POST", credentials: "omit", body: "Bản xem trước cố định" }
  );
  const preview = request.clone();
  preview.text().then((text) => {
    console.log(text);
    console.assert(preview.bodyUsed === true);
    console.assert(request.bodyUsed === false);
  });
}
```

Gọi `clone()` trước khi body bị sử dụng. Bản sao này cho phép quan sát body nhỏ của demo mà không tiêu thụ bản gốc. Nó không khiến dữ liệu lớn trở nên miễn phí: hai nhánh đọc khác tốc độ có thể làm phát sinh bộ đệm. Không dùng cách xem trước toàn bộ này cho luồng lớn hay vô hạn. Xem [MDN: Request.clone()](https://developer.mozilla.org/en-US/docs/Web/API/Request/clone).

Không dùng riêng `bodyUsed === false` làm bảo đảm `clone()` luôn thành công: luồng đang bị khóa bởi một reader cũng làm body không dùng được cho thao tác này. Demo không tự lấy reader; nó clone ngay trước khi đọc bản sao. Đối chiếu [WHATWG Fetch, Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

Bài chỉ đọc các body nhỏ được tạo từ danh mục ba mục. Con số byte trong demo là byte body của **đối tượng đã dựng**, không phải tổng dung lượng một lần truyền HTTP; không dùng nó để tự đặt header độ dài. Với multipart, boundary có thể khác giữa các yêu cầu mới, nên không kiểm thử bằng cách so khớp toàn bộ chuỗi boundary cố định.

## 6. Ví dụ hoàn chỉnh: xưởng dựng yêu cầu ngoại tuyến

Lưu đoạn sau thành một tệp HTML rồi mở trong trình duyệt. Tệp không tải tài nguyên ngoài, không có thao tác gửi, không lưu dữ liệu và không dùng quyền truy cập tài khoản. Trường địa chỉ đích không cho sửa. Chính sách `connect-src 'none'` và `form-action 'none'` là lớp chặn thêm; việc không có lệnh gửi trong mã mới là đặc điểm chính của bài thực hành.

Chọn khóa học và cách biểu diễn, nhập số bản từ 1 đến 5, rồi bấm **Dựng bản xem trước**. Đầu ra là mô tả của `Request`, không phải phản hồi server. Nút đặt lại xóa kết quả cũ. Nếu sửa dữ liệu khi việc đọc bản sao chưa xong, kết quả cũ không được phép ghi đè trạng thái mới.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="connect-src 'none'; form-action 'none'">
  <title>Xưởng dựng Request ngoại tuyến</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.6 system-ui, sans-serif; color: #17253b; }
    label { display: block; margin-top: 1rem; font-weight: 600; }
    select, input, button { font: inherit; padding: .45rem; max-width: 100%; }
    button { margin: 1rem .5rem 0 0; }
    :focus-visible { outline: 3px solid #1557bd; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
          padding: 1rem; background: #f0f3f7; border: 1px solid #8593a8; }
    .check { display: flex; align-items: center; gap: .5rem; }
  </style>
</head>
<body>
  <main>
    <h1>Xưởng dựng Request ngoại tuyến</h1>
    <p id="scope">Chỉ dựng đối tượng từ danh mục giả lập. Không gửi mạng,
      không nhận phản hồi server và không dùng thông tin đăng nhập.</p>
    <form id="builder" aria-describedby="scope">
      <label for="course">Khóa học</label>
      <select id="course" name="course" required>
        <option value="dom-101">DOM căn bản</option>
        <option value="forms-101">Sự kiện &amp; biểu mẫu</option>
        <option value="fetch-101">JavaScript + Fetch</option>
      </select>

      <label for="copies">Số bản, từ 1 đến 5</label>
      <input id="copies" name="copies" type="number" min="1" max="5"
             step="1" value="2" required aria-describedby="copies-help">
      <p id="copies-help">Chỉ chấp nhận số nguyên trong phạm vi bài tập.</p>

      <label class="check" for="outline">
        <input id="outline" name="outline" type="checkbox" checked>
        Kèm đề cương
      </label>

      <label for="format">Cách biểu diễn</label>
      <select id="format" name="format" required>
        <option value="query">GET với query, không body</option>
        <option value="json">POST với JSON</option>
        <option value="urlencoded">POST với URLSearchParams</option>
        <option value="multipart">POST với FormData, chỉ văn bản</option>
      </select>
      <button id="build" type="submit" disabled>Dựng bản xem trước</button>
      <button type="reset">Đặt lại</button>
    </form>
    <noscript>Hãy bật JavaScript để dựng bản xem trước. Không có dữ liệu được gửi.</noscript>
    <p id="status" role="status" aria-live="polite">Chưa dựng yêu cầu.</p>
    <h2 id="result-title">Đối tượng yêu cầu đã dựng</h2>
    <pre id="result" aria-labelledby="result-title">Chưa có kết quả.</pre>
  </main>
  <script>
    "use strict";

    // Toàn bộ dữ liệu nguồn là danh mục cố định của bài thực hành.
    const CATALOG = new Map([
      ["dom-101", {
        title: "DOM căn bản", tags: ["javascript", "dom"]
      }],
      ["forms-101", {
        title: "Sự kiện & biểu mẫu", tags: ["javascript", "forms"]
      }],
      ["fetch-101", {
        title: "JavaScript + Fetch", tags: ["javascript", "fetch"]
      }]
    ]);
    const ENDPOINT = "https://catalog.example.invalid/api/catalog-preview";
    const FORMATS = new Set(["query", "json", "urlencoded", "multipart"]);

    /**
     * @param {{courseId: string, copies: number,
     *   includeOutline: boolean, format: string}} raw
     */
    function normalizeSelection(raw) {
      if (!raw || !CATALOG.has(raw.courseId)) {
        throw new TypeError("Hãy chọn khóa học trong danh mục cố định.");
      }
      if (!Number.isInteger(raw.copies) || raw.copies < 1 || raw.copies > 5) {
        throw new TypeError("Số bản phải là số nguyên từ 1 đến 5.");
      }
      if (typeof raw.includeOutline !== "boolean" || !FORMATS.has(raw.format)) {
        throw new TypeError("Cách biểu diễn hoặc lựa chọn đề cương không hợp lệ.");
      }
      const course = CATALOG.get(raw.courseId);
      return {
        format: raw.format,
        record: {
          courseId: raw.courseId,
          title: course.title,
          copies: raw.copies,
          includeOutline: raw.includeOutline,
          tags: [...course.tags]
        }
      };
    }

    // Quy ước riêng của hợp đồng giả lập: tag là trường lặp.
    function selectionPairs(record) {
      return [
        ["courseId", record.courseId],
        ["title", record.title],
        ["copies", String(record.copies)],
        ["includeOutline", String(record.includeOutline)],
        ...record.tags.map((tag) => ["tag", tag])
      ];
    }

    function buildRequest(raw) {
      const { format, record } = normalizeSelection(raw);
      const url = new URL(ENDPOINT);
      const headers = new Headers({ Accept: "application/json" });
      const common = { credentials: "omit", headers };
      const pairs = selectionPairs(record);

      if (format === "query") {
        url.search = new URLSearchParams(pairs).toString();
        return new Request(url, { ...common, method: "GET" });
      }

      let body;
      if (format === "json") {
        headers.set("Content-Type", "application/json");
        body = JSON.stringify(record);
      } else if (format === "urlencoded") {
        body = new URLSearchParams(pairs);
      } else {
        body = new FormData();
        for (const [name, value] of pairs) body.append(name, value);
      }
      // Không đặt Content-Type thủ công cho URLSearchParams hoặc FormData.
      return new Request(url, { ...common, method: "POST", body });
    }

    async function inspectRequest(request) {
      let bodyBytes = 0;
      let bodyText = "";
      if (request.body !== null) {
        const bytes = await request.clone().arrayBuffer();
        bodyBytes = bytes.byteLength;
        bodyText = new TextDecoder().decode(bytes);
      }
      return {
        scope: "Đối tượng Request ngoại tuyến, không phải bản ghi truyền mạng",
        method: request.method,
        url: request.url,
        queryPairs: [...new URL(request.url).searchParams],
        headers: Object.fromEntries(request.headers),
        credentials: request.credentials,
        hasBody: request.body !== null,
        bodyBytes,
        bodyText,
        originalBodyUsed: request.bodyUsed
      };
    }

    const form = document.querySelector("#builder");
    const courseInput = document.querySelector("#course");
    const copiesInput = document.querySelector("#copies");
    const outlineInput = document.querySelector("#outline");
    const formatInput = document.querySelector("#format");
    const buildButton = document.querySelector("#build");
    const statusNode = document.querySelector("#status");
    const resultNode = document.querySelector("#result");
    let revision = 0;
    let running = false;

    function invalidatePreview() {
      revision += 1;
      resultNode.textContent = "Chưa có bản xem trước cho dữ liệu hiện tại.";
      statusNode.textContent = "Dữ liệu đã đổi. Hãy dựng lại bản xem trước.";
    }
    form.addEventListener("input", invalidatePreview);
    form.addEventListener("change", invalidatePreview);
    form.addEventListener("reset", () => {
      revision += 1;
      resultNode.textContent = "Chưa có kết quả.";
      statusNode.textContent = "Đã đặt lại. Chưa dựng yêu cầu.";
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (running || !form.reportValidity()) return;
      const mine = ++revision;
      running = true;
      buildButton.disabled = true;
      resultNode.textContent = "Đang tạo bản xem trước...";
      statusNode.textContent = "Đang đọc bản sao nhỏ của đối tượng yêu cầu.";
      try {
        const request = buildRequest({
          courseId: courseInput.value,
          copies: copiesInput.valueAsNumber,
          includeOutline: outlineInput.checked,
          format: formatInput.value
        });
        const snapshot = await inspectRequest(request);
        if (mine !== revision) return;
        resultNode.textContent = JSON.stringify(snapshot, null, 2);
        statusNode.textContent = "Đã dựng bản xem trước. Không có yêu cầu được gửi.";
      } catch (error) {
        if (mine !== revision) return;
        resultNode.textContent = "Không có bản xem trước hợp lệ.";
        statusNode.textContent = error instanceof Error
          ? error.message : "Không dựng được bản xem trước.";
      } finally {
        running = false;
        buildButton.disabled = false;
      }
    });

    const supported = ["Request", "Headers", "URL", "URLSearchParams",
      "FormData", "TextDecoder"].every((name) => typeof globalThis[name] === "function");
    buildButton.disabled = !supported;
    if (!supported) {
      statusNode.textContent = "Trình duyệt thiếu API cần thiết. Hãy dùng trình duyệt hiện đại.";
    }
  </script>
</body>
</html>
```

### Đọc đầu ra theo từng lớp

Với `fetch-101`, số bản `2`, bật đề cương và chọn JSON, bạn cần nhìn thấy:

- `method` là `POST`, URL vẫn là endpoint cố định, `queryPairs` rỗng.
- `content-type` là `application/json`, `accept` là `application/json`.
- `bodyText` chứa bản ghi có `copies: 2`, `includeOutline: true` và `tags` là array sau khi parse.
- `credentials` là `omit`; đây là cấu hình của đối tượng, không phải bằng chứng có hoạt động truyền.
- `originalBodyUsed` vẫn `false` vì phần quan sát đã đọc bản sao.

Đổi sang query: `method` thành GET, `hasBody` là `false`, `bodyBytes` bằng `0`, và các trường chuyển vào `queryPairs`. Đổi sang URL-encoded: body là chuỗi biểu mẫu, số và boolean nằm ở dạng văn bản. Đổi sang multipart: `content-type` có boundary do nền tảng tạo; đọc các trường theo ngữ nghĩa thay vì so boundary giữa hai lần dựng.

### Vì sao tách ba hàm?

`normalizeSelection()` bảo vệ hợp đồng ứng dụng. `selectionPairs()` quyết định quy ước chuyển sang chuỗi và trường lặp. `buildRequest()` quyết định vị trí dữ liệu và loại body. Khi kiểm thử thất bại, bạn có thể phân biệt lỗi schema, lỗi biểu diễn và lỗi giao diện thay vì đổ tất cả cho “API lỗi”.

`inspectRequest()` chỉ dùng cho dữ liệu nhỏ này. Các nhánh GET/POST đều dùng cùng một nguồn bản ghi, nhưng không phải vì thế chúng tương đương trên mọi server. Một API thật có thể chỉ cung cấp một trong các phương thức hoặc một loại body.

Biến `revision` là quyền sở hữu kết quả giao diện: chỉ lần dựng còn tương ứng với dữ liệu hiện tại mới được hiển thị. Nó không hủy việc đọc bản sao đã bắt đầu. Vì dữ liệu nhỏ, thao tác cũ chỉ hoàn thành rồi bị bỏ kết quả; không có vòng lặp gửi hay công việc nền kéo dài.

### Quyết định thiết kế và các nhánh biên

1. **Danh mục và đích cố định:** Mã khóa học phải thuộc `CATALOG`, còn tiêu đề và tag được tra lại. Nhờ vậy dữ liệu đầu vào hữu hạn, phép round-trip có kết quả xác định và bản xem trước không trở thành nơi nhập địa chỉ tùy ý.
2. **Tách schema khỏi biểu diễn:** Cùng một bản ghi đi qua bốn nhánh. JSON giữ kiểu của bản ghi này; query và biểu mẫu dùng quy ước chuỗi rõ ràng, nên không dùng sự hiện diện của trường thay cho boolean.
3. **Để nền tảng mã hóa đúng lớp:** `URLSearchParams` lo query/URL-encoded; `FormData` tạo body lẫn boundary tương ứng. Chỉ nhánh JSON tự ghép `JSON.stringify()` với header JSON.
4. **Quan sát và giao diện có chủ sở hữu riêng:** `clone()` dành cho body nhỏ, còn `revision` quyết định snapshot nào được hiện. Chặn nút trong lúc xử lý tránh thao tác dựng chồng; sửa trường hoặc đặt lại vẫn vô hiệu hóa kết quả cũ.

Với số bản `0`, `6`, `1.5` hoặc ô trống, kiểm tra biểu mẫu phải chặn thao tác thông thường; gọi trực tiếp `buildRequest()` với dữ liệu ngoài hợp đồng vẫn bị `normalizeSelection()` từ chối. Với một lần đọc đang chờ rồi người dùng sửa dữ liệu, nhánh `mine !== revision` bỏ kết quả cũ và `finally` mở lại nút. Những tiêu chí này cần phân biệt với việc đã thử điều khiển bàn phím hoặc bộ xác thực gốc trong trình duyệt.

## 7. Kiểm thử hợp đồng dựng yêu cầu, không kiểm thử mạng

Sau khi mở tệp demo, chạy khối sau trong Console của **chính trang demo**. Khối dùng các hàm đã khai báo ở trên, tạo đối tượng trong bộ nhớ và đọc các body nhỏ. Không có địa chỉ tùy ý, tài khoản hay hoạt động truyền. Khi một điều kiện sai, hàm ném lỗi có nhãn để bạn tìm đúng phần cần đối chiếu.

```js
void (async () => {
  let checks = 0;
  function check(condition, label) {
    if (!condition) throw new Error("Không đạt: " + label);
    checks += 1;
  }
  function expectTypeError(action, label) {
    let caught = false;
    try { action(); } catch (error) { caught = error instanceof TypeError; }
    check(caught, label);
  }
  const input = {
    courseId: "fetch-101", copies: 2, includeOutline: false, format: "query"
  };
  const sameTags = (values) =>
    JSON.stringify(values) === JSON.stringify(["javascript", "fetch"]);

  const query = buildRequest(input);
  const queryUrl = new URL(query.url);
  check(query.method === "GET", "GET cho query");
  check(query.body === null, "GET không có body");
  check(query.credentials === "omit", "không dùng credentials");
  check(queryUrl.origin === "https://catalog.example.invalid", "đích cố định");
  check(queryUrl.searchParams.get("title") === "JavaScript + Fetch", "khôi phục dấu cộng");
  check(sameTags(queryUrl.searchParams.getAll("tag")), "giữ các tag lặp");
  check(queryUrl.searchParams.get("includeOutline") === "false", "boolean theo hợp đồng chuỗi");
  check(query.headers.has("content-type") === false, "GET không có kiểu body dư thừa");

  const json = buildRequest({ ...input, format: "json" });
  check(json.method === "POST", "POST cho JSON");
  check(json.headers.get("content-type") === "application/json", "header JSON");
  const jsonData = await json.clone().json();
  check(jsonData.copies === 2 && typeof jsonData.copies === "number", "JSON giữ số");
  check(jsonData.includeOutline === false, "JSON giữ boolean");
  check(sameTags(jsonData.tags), "JSON giữ array");
  check(json.bodyUsed === false, "đọc bản sao không đọc bản gốc");

  const encoded = buildRequest({ ...input, format: "urlencoded" });
  check(encoded.headers.get("content-type") ===
    "application/x-www-form-urlencoded;charset=UTF-8", "kiểu URL-encoded tự sinh");
  const encodedFields = new URLSearchParams(await encoded.clone().text());
  check(encodedFields.get("copies") === "2", "biểu mẫu chứa số dạng chuỗi");
  check(sameTags(encodedFields.getAll("tag")), "URL-encoded giữ tag lặp");

  const multipart = buildRequest({ ...input, format: "multipart" });
  check(multipart.headers.get("content-type").startsWith("multipart/form-data; boundary="),
    "kiểu multipart có boundary");
  const multipartFields = await multipart.clone().formData();
  check(multipartFields.get("title") === "JavaScript + Fetch", "đọc trường multipart");
  check(sameTags(multipartFields.getAll("tag")), "multipart giữ tag lặp");
  check(multipart.bodyUsed === false, "multipart gốc chưa dùng");

  for (const format of ["query", "json", "urlencoded", "multipart"]) {
    const request = buildRequest({ ...input, format });
    const snapshot = await inspectRequest(request);
    check(snapshot.originalBodyUsed === false, "preview giữ bản gốc: " + format);
    check(snapshot.hasBody === (format !== "query"), "trạng thái body: " + format);
    check((snapshot.bodyBytes > 0) === (format !== "query"), "byte body: " + format);
  }

  const vietnamese = buildRequest({ ...input, courseId: "forms-101" });
  check(new URL(vietnamese.url).searchParams.get("title") === "Sự kiện & biểu mẫu",
    "khôi phục Unicode và dấu &");
  expectTypeError(() => buildRequest({ ...input, copies: 0 }), "từ chối dưới cận");
  expectTypeError(() => buildRequest({ ...input, copies: 6 }), "từ chối trên cận");
  expectTypeError(() => buildRequest({ ...input, copies: 1.5 }), "từ chối số lẻ");
  expectTypeError(() => buildRequest({ ...input, copies: "2" }), "không ngầm nhận chuỗi số");
  expectTypeError(() => buildRequest({ ...input, includeOutline: "false" }),
    "không ngầm nhận chuỗi boolean");
  expectTypeError(() => buildRequest({ ...input, courseId: "missing-course" }),
    "từ chối mã ngoài danh mục");
  expectTypeError(() => buildRequest({ ...input, format: "other" }),
    "từ chối kiểu biểu diễn ngoài hợp đồng");

  const boundaryLow = buildRequest({ ...input, copies: 1 });
  const boundaryHigh = buildRequest({ ...input, copies: 5 });
  check(new URL(boundaryLow.url).searchParams.get("copies") === "1", "nhận cận dưới");
  check(new URL(boundaryHigh.url).searchParams.get("copies") === "5", "nhận cận trên");
  const consumed = buildRequest({ ...input, format: "json" });
  await consumed.text();
  check(consumed.bodyUsed === true, "bản được đọc hết đã dùng body");
  expectTypeError(() => consumed.clone(), "không clone sau khi dùng body");
  console.log("Đạt " + checks + " điều kiện dựng yêu cầu, chưa kiểm thử truyền mạng.");
})().catch((error) => console.error(error));
```

Khối kiểm tra trên có 45 điều kiện khi tất cả nhánh chạy xong. Đây là các khẳng định về kiểu dữ liệu và đối tượng, không xác nhận browser transport, CORS, trạng thái HTTP, tính tương thích server hay việc lưu dữ liệu. Nếu chạy bản tương đương bằng Node, kết quả vẫn chỉ nói về môi trường đó; không suy ra hành vi header do trình duyệt quản lý.

### Kiểm tra giao diện bằng tay

| Thao tác | Kết quả cần quan sát |
| --- | --- |
| Mở trang khi chưa bấm nút | Có trạng thái ban đầu, không có phản hồi server giả |
| Chọn lần lượt bốn cách biểu diễn | Method, vị trí dữ liệu và kiểu body thay đổi đúng bảng |
| Đặt số bản là 1 rồi 5 | Hai cận hợp lệ |
| Để trống, nhập 0 hoặc số không nguyên | Không hiển thị yêu cầu thành công mới |
| Sau một kết quả, sửa một trường | Bản cũ được xóa, trang yêu cầu dựng lại |
| Bấm đặt lại | Kết quả bị xóa, control trở về giá trị mặc định |
| Dùng Tab, Space, Enter | Đến được control, thấy focus, thực hiện được thao tác |
| Dùng công cụ hỗ trợ đọc màn hình nếu có | Nhãn và trạng thái ngắn có ý nghĩa, không đọc cả JSON liên tục |

Các hàng về bàn phím và công nghệ hỗ trợ là tiêu chí bạn phải thử trong trình duyệt thực tế, không phải cam kết đã được kiểm chứng chỉ từ mã. Không dùng DevTools Network để suy ra header trên dây khi bài không gửi bất kỳ request API nào.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Chuỗi query chứa phần trăm không như dự kiến | Dữ liệu đã được mã hóa trước khi đưa vào `searchParams` | Đưa lại giá trị nguyên gốc và kiểm tra round-trip |
| Chỉ còn một `tag` | Dùng `set()` cho trường lặp hoặc dùng object một khóa | Dùng mảng cặp và `append()`/`getAll()` |
| JSON có số lượng là `"2"` | Chưa chuyển kiểu ở biên đọc giao diện | Dùng `valueAsNumber`, kiểm tra số nguyên và phạm vi |
| Bỏ chọn đề cương nhưng mã vẫn hiểu là có | Dùng `Boolean()` cho chuỗi `"false"` | Giữ boolean trong ứng dụng, chuyển sang chuỗi có quy ước |
| Header báo JSON nhưng body không phải JSON | Chỉ đặt header, quên serialize bản ghi | Ghép `JSON.stringify(record)` với đúng `Content-Type` |
| Body URL-encoded bị gắn kiểu văn bản | Truyền `.toString()` thay cho đối tượng mà không quản lý kiểu | Truyền `URLSearchParams` như trong builder |
| Multipart thiếu thông tin phân tách | Tự đặt Content-Type làm mất boundary tương ứng | Để nền tảng sinh header cho `FormData` |
| Không thể đọc/clone body theo mong muốn | Đã tiêu thụ body trước đó | Quan sát bản sao trước khi dùng; không đọc body gốc để log |
| Sửa input nhưng vẫn thấy kết quả cũ | Giao diện không vô hiệu hóa snapshot cũ | Theo dõi revision và xóa kết quả khi dữ liệu đổi |
| Dựng Request thành công nhưng chưa có kết quả nghiệp vụ | Đang nhầm bước dựng với bước gửi và xử lý phản hồi | Ghi rõ phạm vi kiểm thử; bài này dừng trước mạng |

Không sửa lỗi kiểu dữ liệu bằng cách đổi cấu hình CORS, thêm header không liên quan hay chuyển sang chế độ khác để “bỏ qua” trình duyệt. Những việc đó không làm hợp đồng dữ liệu trở nên đúng. Không đưa dữ liệu nhạy cảm vào bản xem trước hoặc URL; các trường trong bài đều là dữ liệu giả lập công khai.

## Bài thực hành

### Bài 1. Dự đoán rồi kiểm chứng

Giữ `fetch-101`, `copies = 2`, `includeOutline = false`.

1. Viết ra kiểu dữ liệu của `copies`, `includeOutline`, `tags` sau khi đọc JSON.
2. Viết ra giá trị nhận được bằng `get("copies")`, `get("includeOutline")`, `getAll("tag")` với URL-encoded.
3. Giải thích vì sao chuỗi query có `%2B` nhưng giá trị đọc lại chứa dấu `+`.
4. Nêu hai điều chưa biết dù đối tượng `Request` đã dựng thành công.

### Bài 2. Bổ sung kiểm thử, không bổ sung hoạt động gửi

Trong phần kiểm thử, thêm các điều kiện cho `dom-101`, `copies = 1`, bật đề cương:

- Tiêu đề round-trip đúng `DOM căn bản` ở cả query và hai dạng biểu mẫu.
- JSON có `includeOutline === true`.
- Cả bốn cách biểu diễn đều có header `accept` đúng hợp đồng.
- Đọc preview không làm `bodyUsed` của bản gốc thành `true`.

Chỉ dùng ba mục sẵn có của danh mục; không thêm địa chỉ hoặc header tùy ý. Bài tập thay đổi kiểm thử dữ liệu, không biến demo thành công cụ gửi yêu cầu.

### Bài 3. Kiểm tra cận và kiểu ở lớp dữ liệu

Dùng `courseId: "forms-101"`, `includeOutline: false`, `format: "json"`; lần lượt thay `copies` bằng `1`, `5`, `0`, `1.5`, `"2"` và `NaN` khi gọi trực tiếp `buildRequest()`. Thêm một ca riêng giữ `copies: 2` nhưng dùng `format: "other"`.

Lập bảng bảy ca gồm: đầu vào, tạo được `Request` hay ném `TypeError`, và lý do theo hợp đồng. Với hai ca hợp lệ, đọc JSON từ bản sao và kiểm tra kiểu của `copies`. Không đổi giới hạn hoặc ép kiểu âm thầm chỉ để các ca sai chạy qua. Đây là kiểm tra hàm, không thay thế thử `reportValidity()` trong trình duyệt.

### Bài 4. Theo dấu một kết quả hết hạn

Xét một phiên xử lý giả lập, không cần làm chậm browser hay thêm công việc nền: lúc submit bắt đầu, `mine = revision = 7`, `running = true`, nút dựng đang khóa. Trong khi `inspectRequest()` chưa hoàn thành, người dùng đổi lựa chọn đề cương, làm `invalidatePreview()` tăng `revision` lên `8`. Sau đó promise của lần dựng số `7` hoàn thành.

Viết bảng ba mốc: sau đổi trường, sau khi promise hoàn thành và sau `finally`. Ở mỗi mốc, nêu kết quả nào được hiện, nút có khóa không và giá trị `running`. Giải thích vì sao chỉ khóa nút submit chưa đủ ngăn bản xem trước cũ xuất hiện. Không thêm thao tác gửi mạng vào tình huống.

### Bài 5. Đánh giá một lựa chọn thiết kế

Một nhóm muốn lưu cùng dữ liệu bằng JSON thay vì URL-encoded. Hãy mô tả những gì đổi và không đổi:

- Lớp đọc/kiểm tra dữ liệu biểu mẫu.
- `body` và `Content-Type`.
- Cách biểu diễn array, number, boolean.
- Hợp đồng server mà nhóm phải thống nhất trước khi tích hợp thật.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1:** JSON khôi phục `copies` thành number, `includeOutline` thành boolean, `tags` thành array. Biểu mẫu trả `"2"`, `"false"`, `["javascript", "fetch"]`. `%2B` là biểu diễn dấu cộng trong chuỗi tuần tự hóa; nó không thay đổi giá trị logic. Chưa biết server có tồn tại/chấp nhận hợp đồng và chưa biết việc gửi từ trình duyệt có thành công hay không.

**Bài 2:** Tạo `Request` riêng cho từng format với `{ courseId: "dom-101", copies: 1, includeOutline: true, format }`. Với query, đọc tiêu đề từ `new URL(request.url).searchParams`; với URL-encoded, parse văn bản từ bản sao thành `URLSearchParams`; với multipart, đọc `formData()` trên bản sao. Các giá trị tiêu đề đều phải bằng `"DOM căn bản"`. Với JSON, `await request.clone().json()` phải có `includeOutline === true`, không phải chuỗi. Ở từng format, kiểm tra `request.headers.get("accept") === "application/json"`; sau `await inspectRequest(request)`, cả `snapshot.originalBodyUsed` và `request.bodyUsed` phải là `false`. Clone giữ body gốc chưa đọc; không so nguyên văn multipart boundary vì nó do bộ mã hóa tạo.

**Bài 3:**

| Ca | Kết quả | Vì sao |
| --- | --- | --- |
| `copies: 1` | Tạo được Request; JSON có number `1` | Cận dưới là số nguyên hợp lệ |
| `copies: 5` | Tạo được Request; JSON có number `5` | Cận trên được tính trong phạm vi |
| `copies: 0` | `TypeError` | Dưới cận dưới |
| `copies: 1.5` | `TypeError` | Không phải số nguyên |
| `copies: "2"` | `TypeError` | Chuỗi số không thỏa `Number.isInteger()` |
| `copies: NaN` | `TypeError` | Không phải số nguyên hợp lệ |
| `copies: 2`, `format: "other"` | `TypeError` | Định dạng không nằm trong `FORMATS` |

Đọc hai JSON bằng `request.clone().json()` để giữ nguyên body gốc. Việc gọi hàm trực tiếp chứng minh hàng rào schema, chưa chứng minh thông báo xác thực hay điều khiển bàn phím của trình duyệt.

**Bài 4:**

| Mốc | Kết quả và trạng thái | Nút / `running` |
| --- | --- | --- |
| Sau đổi trường | `revision = 8`; bản cũ bị xóa, yêu cầu dựng lại cho dữ liệu hiện tại | Vẫn khóa / `true` vì lần dựng cũ chưa kết thúc |
| Sau promise, trước `finally` | `mine` vẫn là `7`; điều kiện `mine !== revision` đúng, nên không ghi snapshot hay thông báo thành công cũ | Vẫn khóa / `true` |
| Sau `finally` | Giữ nội dung yêu cầu dựng lại, không phục hồi kết quả hết hạn | Mở lại / `false` |

`return` bên trong `try` vẫn đi qua `finally`. Khóa nút không khóa các control dữ liệu; người dùng vẫn có thể sửa đầu vào. Do đó revision mới là hàng rào sở hữu kết quả, không phải nút khóa. Luồng đọc nhỏ đã bắt đầu không bị hủy, chỉ kết quả của nó bị bỏ qua.

**Bài 5:** Schema ứng dụng có thể giữ nguyên, gồm kiểm tra mã khóa học, số nguyên từ 1 đến 5 và boolean thật. Biểu diễn body và cách đọc phía server đổi: dùng `JSON.stringify(record)` cùng header JSON thay cho body `URLSearchParams` và kiểu URL-encoded. JSON giữ number/boolean/array của bản ghi này; biểu mẫu có các chuỗi và trường `tag` lặp. Header phải theo body, không chỉ đổi header rồi giữ nguyên chuỗi biểu mẫu. Hai phía phải thống nhất phương thức, schema, tên trường, cách đọc tag và loại nội dung chấp nhận; không suy khả năng server từ việc constructor tạo được đối tượng.

</details>

## Câu hỏi tự kiểm tra

1. `Accept: application/json` và `Content-Type: application/json` mô tả hai điều khác nhau nào? Header nào tự biến plain object thành JSON?
2. Vì sao việc sửa `url.searchParams` và đối tượng `headers` nguồn sau constructor trong ví dụ không cập nhật `request` đã dựng?
3. Vì sao đổi body từ đối tượng `URLSearchParams` sang kết quả `.toString()` có thể làm kiểu nội dung suy ra thay đổi dù phần ký tự giống nhau?
4. `FormData` có bắt buộc chứa tệp không? Vì sao không tự đặt boundary cho demo này?
5. `bodyUsed === false` có đủ để khẳng định `clone()` sẽ thành công trong mọi tình huống không? Khác biệt giữa body chưa đọc và luồng đang bị khóa là gì?
6. Nếu một môi trường Node chạy qua toàn bộ 45 điều kiện, ta đã và chưa chứng minh những gì về trang trong trình duyệt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `Accept` thể hiện loại phản hồi mong muốn; `Content-Type` mô tả nội dung đang mang theo. Không header nào tự serialize object: nhánh JSON cần `JSON.stringify()` để tạo đúng body. Header là mô tả, không phải bộ chuyển đổi dữ liệu.
2. Với constructor và các biến nguồn của ví dụ, yêu cầu được dựng từ dữ liệu tại thời điểm tạo, không phải liên kết sống tới URL hoặc control. Cần dựng Request mới sau khi kiểm tra snapshot đầu vào mới; chỉ sửa biến nguồn không cập nhật nó.
3. Constructor trích xuất body dựa vào kiểu đầu vào. Đối tượng `URLSearchParams` cho kiểu URL-encoded; một chuỗi thường cho kiểu văn bản nếu ứng dụng chưa đặt header. Vì thế chuỗi giống nhau không bảo toàn thông tin loại đối tượng.
4. Không: `FormData` có thể chỉ gồm trường văn bản như demo. Bộ mã hóa sinh boundary khớp giữa header và body; tự ghi header dễ làm hai phần không đồng bộ. Nên truyền đối tượng và để nền tảng tạo thông tin này.
5. Không đủ. `bodyUsed` phản ánh việc luồng đã bị đọc; một reader đang giữ khóa có thể khiến body không dùng được cho `clone()` dù chưa đọc. Trong bài, clone được tạo trước mọi đọc/giữ reader và chỉ cho body nhỏ. Quy tắc không phải “cứ false là clone được”.
6. Đã có bằng chứng trong môi trường đó về schema, biểu diễn và đối tượng Request được kiểm tra. Chưa có bằng chứng về transport, header do browser quản lý, chính sách trình duyệt, phản hồi server, bộ xác thực biểu mẫu gốc, bàn phím hay công nghệ hỗ trợ. Cần thử đúng môi trường cho từng tuyên bố tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Mã khóa học chỉ lấy từ ba mục danh mục; tiêu đề/tag được tra lại, không nhận đích hay header tùy ý.
- [ ] `copies` nhận hai cận 1 và 5 nhưng từ chối số lẻ, ngoài cận, `NaN` và chuỗi số tại lớp schema.
- [ ] `includeOutline` giữ boolean trong ứng dụng; nhánh query/biểu mẫu dùng quy ước chuỗi rõ ràng.
- [ ] Tiêu đề có Unicode, `&` và dấu `+` round-trip đúng; trường lặp `tag` giữ đủ và đúng thứ tự.
- [ ] Nhánh GET không có body hoặc `Content-Type` dư; ba nhánh POST ghép body với kiểu tương ứng.
- [ ] JSON dùng `JSON.stringify()`; URL-encoded truyền `URLSearchParams`; multipart không tự ghi header/boundary.
- [ ] Preview chỉ đọc bản sao body nhỏ, không tiêu thụ bản gốc và không coi byte body là kích thước truyền HTTP.
- [ ] Sửa trường/đặt lại xóa kết quả cũ; revision ngăn snapshot hết hạn ghi DOM, `finally` mở lại nút.
- [ ] Không có lời gọi gửi mạng, lưu trữ bền, dữ liệu nhạy cảm hay tài nguyên ngoài; đầu ra ghi rõ chỉ là đối tượng đã dựng.
- [ ] Kiểm tra hàm được ghi đúng môi trường; bàn phím, nhãn, trạng thái, focus và xác thực gốc được thử riêng trong browser trước khi tuyên bố đã đạt.

## Kết luận

Một yêu cầu tốt bắt đầu bằng hợp đồng dữ liệu rõ ràng. Chuẩn hóa dữ liệu ở biên giao diện, dùng `URLSearchParams` cho các cặp query, ghép đúng body với `Content-Type`, và chỉ quan sát bản sao nhỏ khi cần. Luôn ghi rõ: **đã dựng đúng đối tượng** khác với **đã truyền đúng và được server xử lý**. Trong bài này, ta chỉ chứng minh phần thứ nhất bằng dữ liệu danh mục cố định và kiểm tra ngoại tuyến.

## Tài liệu tham khảo

1. [WHATWG Fetch — Request class](https://fetch.spec.whatwg.org/#request-class). Tra constructor, điều kiện GET/HEAD không body và phép clone yêu cầu; các mục BodyInit/Body cùng đặc tả giải thích trích xuất body, kiểu nội dung và trạng thái sử dụng.
2. [WHATWG URL — URLSearchParams class](https://url.spec.whatwg.org/#interface-urlsearchparams). Tra danh sách cặp, `append()`, `set()`, `getAll()` và cách tuần tự hóa URL-encoded để kiểm chứng dữ liệu lặp, dấu cộng và round-trip.
3. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html). Tra mục 8.3 về `Content-Type`, mục 8.3.3 về multipart và mục 12.5.1 về `Accept` để phân biệt mô tả nội dung với ưu tiên phản hồi.
