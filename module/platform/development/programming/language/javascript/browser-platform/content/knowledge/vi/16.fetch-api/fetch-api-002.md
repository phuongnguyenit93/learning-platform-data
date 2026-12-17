# Gửi GET, POST, PUT, PATCH và DELETE

> **Trọng tâm:** Chọn phương thức theo ý định đọc, tạo, thay thế, sửa một phần hoặc xóa; luôn đặt nó trong hợp đồng cụ thể của tài nguyên. **Nguyên tắc cốt lõi:** Phân biệt hiệu ứng nghiệp vụ với mã phản hồi, kiểm tra trạng thái, chỉ đọc body khi contract yêu cầu và không tiêu thụ cùng body hai lần trước khi kết luận thao tác đã thành công.

## Mục tiêu học tập

- Chọn GET, POST, PUT, PATCH hoặc DELETE và đúng URL danh sách/mục cho một yêu cầu nghiệp vụ.
- Dựng query bằng URLSearchParams và body JSON kèm Content-Type phù hợp.
- Phân biệt thay thế đầy đủ bằng PUT với sửa trường được chỉ định bằng PATCH trong contract mẫu.
- Xử lý riêng lỗi transport, HTTP và giải mã, kể cả phản hồi 204 không có body.
- Kiểm chứng trạng thái sau thay đổi và giải thích vì sao idempotent không có nghĩa là cùng mã phản hồi.
- Ghi đúng giới hạn của bằng chứng từ mô hình ngoại tuyến, runtime JavaScript và tương tác trình duyệt.

Trong ứng dụng JavaScript chạy trên trình duyệt, một thao tác trên giao diện cần được diễn đạt thành yêu cầu có **đích, phương thức và dữ liệu** rõ ràng. Bài này dùng danh mục văn phòng phẩm giả lập để thực hành đọc, tạo, thay thế, sửa một phần và xóa một mục.

**Phạm vi thực hành:** toàn bộ yêu cầu được một hàm trong bộ nhớ xử lý. Không gọi mạng, không cần tài khoản, không dùng khóa API, không lưu vào localStorage, sessionStorage hoặc IndexedDB. Địa chỉ trong mã chỉ là nhãn của mô hình, không phải dịch vụ để truy cập. Việc thay toàn bộ, xóa và khôi phục dữ liệu mẫu đều có bước xác nhận.

## 1. Bối cảnh và kiến thức cần có

Cần biết biến, hàm, object, array, Promise, async/await và cách gắn sự kiện click. Có thể chạy ví dụ bằng một tệp HTML tự tạo, mở trực tiếp trong trình duyệt hiện đại hỗ trợ Request và Response. Mỗi ca thử bắt đầu từ hai sản phẩm mẫu, trừ khi đề nói rõ một trạng thái khác; không dùng kết quả của ca trước làm đầu vào ngầm.

## 2. Chọn phương thức theo ý định

### 2.1. Ngữ nghĩa HTTP và hợp đồng ứng dụng là hai lớp khác nhau

| Phương thức | Ý nghĩa ngắn gọn | Ý định trong danh mục mẫu |
| --- | --- | --- |
| GET | Lấy biểu diễn hiện tại | Đọc danh sách hoặc một sản phẩm |
| POST | Nhờ tài nguyên đích xử lý nội dung gửi lên | Thêm sản phẩm vào danh sách |
| PUT | Tạo hoặc thay thế trạng thái tại đích theo biểu diễn gửi lên | Thay cả tên và giá của sản phẩm đã có |
| PATCH | Áp dụng tập thay đổi | Chỉ đặt lại giá, giữ tên |
| DELETE | Bỏ liên kết giữa đích và chức năng hiện tại của nó | Bỏ sản phẩm khỏi danh mục mẫu |

GET là safe: người gọi không yêu cầu thay đổi nghiệp vụ. GET, PUT và DELETE có ngữ nghĩa idempotent: lặp lại yêu cầu giống nhau có cùng hiệu ứng dự định như một lần; **không bắt buộc cùng mã phản hồi**. POST không có bảo đảm đó. DELETE không mặc nhiên cam kết xóa mọi bản sao lưu vật lý. Đây là các đặc tính của phương thức, không phải cơ chế cấp quyền. [RFC 9110, mục 9.2 và 9.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9).

PATCH không mặc định idempotent; định dạng và ý nghĩa bản vá phải được hợp đồng xác định. Một lần áp dụng bản vá phải trọn vẹn hoặc không áp dụng gì. [RFC 5789, mục 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2).

### 2.2. Ví dụ suy luận trên cùng một sản phẩm

Dữ liệu ban đầu:

```json
{"id":"p1","name":"Bút bi","price":5000}
```

- GET mục p1: vẫn là dữ liệu trên.
- POST vào danh sách với tên “Bút xanh”, giá 7000: mô hình cấp một ID mới; p1 không bị đổi.
- PUT p1 với cả tên “Bút xanh”, giá 7000: kết quả p1 có hai giá trị mới.
- PATCH p1 với riêng giá 7000: tên p1 vẫn là “Bút bi”.
- DELETE p1 sau xác nhận: p1 không còn trong danh mục đang làm việc.

Ở đây price là **số nguyên đồng Việt Nam**, không phải chuỗi đã định dạng như “7.000 đ”. ID do mô hình quản lý, không nằm trong dữ liệu sửa.

**Tình huống minh họa:** Nếu gửi PUT chỉ có price thì sao? Trong hợp đồng của bài, yêu cầu bị từ chối 422 vì thiếu name. Không suy ra rằng mọi máy chủ đều có cùng quy tắc. Tương tự, bài chỉ cho PUT cập nhật mục đã có; khả năng tạo mới bằng PUT trong HTTP không được triển khai ở mô hình này.

## 3. Hình dạng của yêu cầu và phản hồi

### 3.1. Cấu trúc cần nhận diện

```js
// Chỉ dựng đối tượng; không gửi yêu cầu ra mạng.
const draft = new Request("https://catalog.example.invalid/products/p1", {
  method: "PUT",
  headers: {
    Accept: "application/json",
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ name: "Bút xanh", price: 7000 })
});

console.log(draft.method); // PUT
console.log(draft.headers.get("Content-Type")); // application/json
```

method mặc định của Fetch là GET. Fetch không nhận body cho GET/HEAD; với bài này, tìm kiếm nằm trong query. Accept nói kiểu phản hồi mong muốn; Content-Type mô tả nội dung đang gửi. JSON.stringify tạo chuỗi, không thay thế việc khai báo kiểu nội dung. response.ok đúng với trạng thái 200–299; phản hồi HTTP 404/500 không tự làm Promise của fetch bị reject. Lỗi mạng hoặc đầu vào không hợp lệ thuộc nhánh khác. [WHATWG Fetch, Request, Response và fetch methods](https://fetch.spec.whatwg.org/#fetch-api).

```js
// URLSearchParams mã hóa giá trị tìm kiếm, không ghép chuỗi thủ công.
const url = new URL("/products", "https://catalog.example.invalid");
url.searchParams.set("q", "Bút xanh");
const draft = new Request(url); // GET, không có body
console.log(url.searchParams.get("q")); // Bút xanh
```

Các đoạn trên chưa chạy fetch. Trong thực hành dưới đây, hàm catalogFetch nhận hình dạng yêu cầu tương tự rồi trả Response do chính mã mẫu tạo ra.

### 3.2. Ba việc không nên nhập làm một

```mermaid
flowchart TD
    A["Ý định và dữ liệu từ giao diện"] --> B["Chọn method, URL, header và body"]
    B --> C["Kiểm tra đầu vào và xác nhận khi cần"]
    C --> D{"Đủ điều kiện thực hiện?"}
    D -->|Không| E["Dừng trước transport, giữ dữ liệu"]
    D -->|Có| F["Gọi catalogFetch ngoại tuyến"]
    F --> G{"Nhận được Response?"}
    G -->|Không| H["Báo lỗi transport, không tự thử lại"]
    G -->|Có| I["Đọc body một lần; bỏ qua đọc ở 204"]
    I --> J{"Đúng contract và HTTP thành công?"}
    J -->|Không| K["Giữ thông tin lỗi và mã nếu có"]
    J -->|Có| L["Hiển thị kết quả; GET đối chiếu khi cần"]
```

Trong ứng dụng thực, transport có thể là fetch của trình duyệt. Trong bài, transport là catalogFetch. Việc thay transport bằng hàm giả giúp bài chạy ngoại tuyến, **không biến kiểm thử hàm giả thành bằng chứng về mạng của trình duyệt**.

Body là luồng tiêu thụ một lần. Hãy đọc một lần bằng text rồi JSON.parse, hoặc dùng json một lần; không gọi cả hai trên cùng Response. Nếu cần hai người đọc, phải clone trước khi đọc. [WHATWG Fetch, Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

## 4. Hợp đồng của danh mục giả lập

Đây là **quy tắc riêng của ví dụ**, không phải danh sách bắt buộc đối với mọi API HTTP.

### 4.1. Dữ liệu và giới hạn

Ban đầu có hai mục:

| ID | name | price (VND) |
| --- | --- | ---: |
| p1 | Bút bi | 5000 |
| p2 | Vở ô ly | 12000 |

- Một mục có id, name và price.
- name sau trim dài 1–60 đơn vị mã UTF-16.
- price là số nguyên từ 0 đến 1 000 000.
- Không nhận trường ngoài name và price trong body.
- Tối đa 8 sản phẩm, 40 lần gọi transport cho mỗi lần khôi phục.
- Chuỗi JSON gửi lên tối đa 512 đơn vị mã UTF-16.
- q dài tối đa 40 đơn vị mã UTF-16; chỉ lọc tên, không phân biệt chữ hoa/thường. Bộ lọc không bỏ dấu tiếng Việt.
- Chỉ có /products và /products/p1, /products/p2… với tối đa ba chữ số sau p.
- Không có phân trang, tài khoản, đồng bộ nhiều người, điều kiện phiên bản, retry hay hàng đợi.

Giới hạn giữ bài hữu hạn, dễ dự đoán. Chạm giới hạn thì kiểm tra thông báo rồi khôi phục mẫu, không tăng vòng lặp để tiếp tục gọi.

### 4.2. Bảng đường dẫn

| Yêu cầu giả lập | Body | Kết quả thành công |
| --- | --- | --- |
| GET /products | Không có | 200, array sản phẩm |
| GET /products?q=Bút | Không có | 200, array đã lọc |
| GET /products/p1 | Không có | 200, một sản phẩm |
| POST /products | Đủ name và price | 201, sản phẩm mới và Location |
| PUT /products/p1 | Đủ name và price | 200, biểu diễn thay thế |
| PATCH /products/p1 | Một hoặc hai trường được phép | 200, sản phẩm sau sửa |
| DELETE /products/p1 | Không có | 204, không body |

PATCH ở đây dùng object application/json: trường có mặt được đặt thành giá trị mới; trường vắng mặt giữ nguyên. Đó là **contract riêng**, không phải JSON Patch hay JSON Merge Patch. Không nhận null để xóa trường, không tự hiểu phép tăng/giảm.

Các phản hồi lỗi của mô hình có dạng:

```json
{"error":"Thiếu name hoặc price"}
```

| Mã của mô hình | Khi nào xuất hiện |
| --- | --- |
| 400 | Query không hợp lệ, JSON hỏng hoặc body không được phép |
| 404 | Không có đường dẫn/mục tương ứng |
| 405 | Một trong năm phương thức nhưng dùng sai loại đích; có Allow |
| 409 | Danh mục đã đủ 8 sản phẩm |
| 413 | Chuỗi body quá dài |
| 415 | Body không khai báo application/json |
| 422 | Object/trường/giá trị không phù hợp |
| 429 | Đã dùng quá 40 lượt của phiên mô phỏng |

Lượt gọi có lỗi vẫn tính vào 40 lượt. Hộp xác nhận bị hủy hoặc validation của giao diện thất bại thì chưa gọi transport, không tính lượt.

## 5. Ví dụ hoàn chỉnh: một tệp HTML, không kết nối mạng

Tạo tệp HTML và chép **toàn bộ** khối sau. Mở tệp rồi dùng các nút trong trang. Không cần mở Console để bắt đầu. Có thể tắt kết nối mạng mà bài vẫn hoạt động.

Mã tách ba lớp:

1. createCatalog: dữ liệu và quy tắc phản hồi trong bộ nhớ.
2. requestJSON: đóng gói yêu cầu, đọc body một lần và chuyển HTTP lỗi thành HttpError.
3. Giao diện: đọc input, xác nhận ý định thay thế/xóa, khóa thao tác khi đang chạy và hiển thị bằng textContent.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh mục ngoại tuyến: năm phương thức HTTP</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 58rem;
      margin: 2rem auto; padding: 0 1rem; }
    label { display: block; margin-top: .75rem; }
    input { font: inherit; max-width: 100%; }
    button { font: inherit; margin: .5rem .4rem .2rem 0; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f2f4f7; padding: 1rem; }
    :focus-visible { outline: 3px solid #075ac0; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Danh mục giả lập trong bộ nhớ</h1>
  <p>Không gửi mạng, không lưu bền dữ liệu. Giá tính bằng VND.
    GET danh sách để đối chiếu sau mỗi lần thay đổi.</p>

  <fieldset id="controls">
    <legend>Yêu cầu giả lập</legend>
    <label for="query">Tìm tên, chỉ dùng cho GET danh sách</label>
    <input id="query" maxlength="40" autocomplete="off">

    <label for="productId">ID, dùng cho GET mục, PUT, PATCH, DELETE</label>
    <input id="productId" value="p1" maxlength="4" autocomplete="off">

    <label for="name">Tên, dùng cho POST và PUT</label>
    <input id="name" value="Bút xanh" maxlength="60" autocomplete="off">

    <label for="price">Giá nguyên, dùng cho POST, PUT và PATCH</label>
    <input id="price" type="number" value="7000"
      min="0" max="1000000" step="1">

    <div>
      <button type="button" data-op="list">GET danh sách</button>
      <button type="button" data-op="one">GET một mục</button>
      <button type="button" data-op="post">POST thêm</button>
      <button type="button" data-op="put">PUT thay toàn bộ</button>
      <button type="button" data-op="patch">PATCH chỉ giá</button>
      <button type="button" data-op="delete">DELETE xóa mục</button>
      <button type="button" id="reset">Khôi phục mẫu</button>
    </div>
  </fieldset>

  <p id="status" role="status" aria-live="polite">Sẵn sàng.</p>
  <h2>Yêu cầu gần nhất</h2>
  <pre id="sent">Chưa gọi transport.</pre>
  <h2>Phản hồi gần nhất</h2>
  <pre id="result">Nhấn GET danh sách để xem dữ liệu.</pre>

<script>
"use strict";

const BASE = "https://catalog.example.invalid";

function createCatalog() {
  const rows = new Map([
    ["p1", { id: "p1", name: "Bút bi", price: 5000 }],
    ["p2", { id: "p2", name: "Vở ô ly", price: 12000 }]
  ]);
  let nextId = 3;
  let calls = 0;

  function json(value, status = 200, extra = {}) {
    return new Response(JSON.stringify(value), {
      status,
      headers: { "Content-Type": "application/json", ...extra }
    });
  }

  function fail(status, message, extra) {
    return json({ error: message }, status, extra);
  }

  function validate(value, partial) {
    if (value === null || typeof value !== "object" ||
        Array.isArray(value)) return "Body phải là object";
    const keys = Object.keys(value);
    if (!keys.length || keys.some(key => !["name", "price"].includes(key))) {
      return "Chỉ nhận trường name và price, không được rỗng";
    }
    if (!partial && (!Object.hasOwn(value, "name") ||
        !Object.hasOwn(value, "price"))) return "Thiếu name hoặc price";
    if (Object.hasOwn(value, "name") &&
        (typeof value.name !== "string" || !value.name.trim() ||
        value.name.trim().length > 60)) return "Tên phải dài 1–60";
    if (Object.hasOwn(value, "price") &&
        (!Number.isInteger(value.price) || value.price < 0 ||
        value.price > 1000000)) return "Giá phải là số nguyên 0–1000000";
    return null;
  }

  // Transport đóng: tạo Request/Response nhưng tuyệt đối không gọi fetch().
  return async function catalogFetch(input, init) {
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (url.origin !== BASE || url.hash) {
      throw new TypeError("Chỉ nhận URL của mô hình catalog");
    }
    calls += 1;
    if (calls > 40) return fail(429, "Hết 40 lượt; hãy khôi phục mẫu");

    const collection = url.pathname === "/products";
    const match = /^\/products\/(p[1-9]\d{0,2})$/.exec(url.pathname);
    if (!collection && !match) return fail(404, "Không có đường dẫn");
    const id = match ? match[1] : null;
    const method = request.method;
    const allow = collection ? "GET, POST" : "GET, PUT, PATCH, DELETE";

    if (!allow.split(", ").includes(method)) {
      return fail(405, "Phương thức không dùng cho đích này", { Allow: allow });
    }
    const queryKeys = [...url.searchParams.keys()];
    if (queryKeys.some(key => key !== "q") ||
        url.searchParams.getAll("q").length > 1 ||
        ((!collection || method !== "GET") && queryKeys.length)) {
      return fail(400, "Query không phù hợp");
    }
    const q = url.searchParams.get("q") ?? "";
    if (q.length > 40) return fail(400, "q tối đa 40 ký tự");

    if (method === "GET") {
      if (collection) {
        const needle = q.toLocaleLowerCase("vi");
        return json([...rows.values()].filter(row =>
          row.name.toLocaleLowerCase("vi").includes(needle)));
      }
      return rows.has(id) ? json(rows.get(id)) : fail(404, "Không có sản phẩm");
    }

    if (method === "DELETE") {
      if (request.body !== null) return fail(400, "DELETE mẫu không có body");
      if (!rows.has(id)) return fail(404, "Không có sản phẩm");
      rows.delete(id);
      return new Response(null, { status: 204 });
    }

    if (id && !rows.has(id)) return fail(404, "Không có sản phẩm");
    const media = (request.headers.get("Content-Type") ?? "")
      .split(";")[0].trim().toLowerCase();
    if (media !== "application/json") return fail(415, "Cần application/json");

    const raw = await request.text();
    if (raw.length > 512) return fail(413, "Body quá 512 đơn vị mã");
    let value;
    try {
      value = JSON.parse(raw);
    } catch {
      return fail(400, "JSON không hợp lệ");
    }
    const problem = validate(value, method === "PATCH");
    if (problem) return fail(422, problem);

    // Chỉ tạo giá trị ứng viên sau khi toàn bộ dữ liệu đã hợp lệ.
    const clean = {};
    if (Object.hasOwn(value, "name")) clean.name = value.name.trim();
    if (Object.hasOwn(value, "price")) clean.price = value.price;

    if (method === "POST") {
      if (rows.size >= 8) return fail(409, "Tối đa 8 sản phẩm");
      const newId = "p" + nextId++;
      const product = { id: newId, name: clean.name, price: clean.price };
      rows.set(newId, product);
      return json(product, 201, { Location: "/products/" + newId });
    }

    const product = method === "PUT"
      ? { id, name: clean.name, price: clean.price }
      : { ...rows.get(id), ...clean };
    rows.set(id, product);
    return json(product);
  };
}

class HttpError extends Error {
  constructor(status, data) {
    super("HTTP " + status);
    this.name = "HttpError";
    this.status = status;
    this.data = data;
  }
}

async function requestJSON(send, path, method = "GET", value) {
  const headers = { Accept: "application/json" };
  const options = { method, headers };
  if (value !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(value);
  }
  const response = await send(new URL(path, BASE), options);

  // 204 không có nội dung để parse.
  const raw = response.status === 204 ? "" : await response.text();
  let data = null;
  if (raw !== "") {
    const media = (response.headers.get("Content-Type") ?? "")
      .split(";")[0].trim().toLowerCase();
    if (media !== "application/json") {
      throw new Error("Phản hồi ngoài contract: không phải application/json");
    }
    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error("Phản hồi ngoài contract: JSON không hợp lệ");
    }
  }
  if (!response.ok) throw new HttpError(response.status, data);
  return {
    status: response.status,
    location: response.headers.get("Location"),
    data
  };
}

// UI: không thay globalThis.fetch, không tự gửi khi trang vừa mở.
let catalog = createCatalog();
let busy = false;
const byId = id => document.getElementById(id);
const controls = byId("controls");
const statusNode = byId("status");
const sentNode = byId("sent");
const resultNode = byId("result");

function setBusy(value) {
  busy = value;
  controls.disabled = value;
}

function planOperation(op) {
  const methods = {
    list: "GET", one: "GET", post: "POST",
    put: "PUT", patch: "PATCH", delete: "DELETE"
  };
  if (!Object.hasOwn(methods, op)) throw new Error("Thao tác không hợp lệ");
  const method = methods[op];
  let path = "/products";
  let value;
  if (!["list", "post"].includes(op)) {
    const id = byId("productId").value.trim();
    if (!/^p[1-9]\d{0,2}$/.test(id)) throw new Error("ID có dạng p1 đến p999");
    path += "/" + id;
  }
  if (op === "list") {
    const q = byId("query").value.trim();
    if (q.length > 40) throw new Error("Từ tìm kiếm quá dài");
    if (q) path += "?" + new URLSearchParams({ q }).toString();
  }
  if (["post", "put", "patch"].includes(op)) {
    const input = byId("price");
    if (input.value.trim() === "" || !input.reportValidity()) {
      throw new Error("Nhập giá nguyên từ 0 đến 1000000");
    }
    const price = input.valueAsNumber;
    if (!Number.isInteger(price) || price < 0 || price > 1000000) {
      throw new Error("Giá không phù hợp");
    }
    value = { price };
    if (op !== "patch") {
      const name = byId("name").value.trim();
      if (!name || name.length > 60) throw new Error("Tên phải dài 1–60");
      value = { name, price };
    }
  }
  return { path, method, value };
}

async function runOperation(op) {
  if (busy) return;
  let plan;
  try {
    plan = planOperation(op);
  } catch (error) {
    statusNode.textContent = error.message + ". Chưa gọi transport.";
    return;
  }
  const { path, method, value } = plan;
  if (method === "PUT" && !window.confirm(
    "Thay toàn bộ tên và giá của " + path + " bằng " +
    JSON.stringify(value) + "? Chỉ thay dữ liệu trong bộ nhớ."
  )) {
    statusNode.textContent = "Đã hủy PUT. Dữ liệu không đổi.";
    return;
  }
  if (method === "DELETE" && !window.confirm(
    "Xóa " + path + " khỏi danh mục giả lập trong bộ nhớ?"
  )) {
    statusNode.textContent = "Đã hủy DELETE. Dữ liệu không đổi.";
    return;
  }

  setBusy(true);
  statusNode.textContent = "Đang xử lý yêu cầu giả lập.";
  sentNode.textContent = method + " " + path +
    (value === undefined ? "\n(không body)" :
      "\nContent-Type: application/json\n" + JSON.stringify(value));
  try {
    const answer = await requestJSON(catalog, path, method, value);
    resultNode.textContent = JSON.stringify(answer, null, 2);
    statusNode.textContent = "Hoàn tất giả lập, HTTP " + answer.status +
      ". Có thể dùng GET để đối chiếu.";
  } catch (error) {
    resultNode.textContent = error instanceof HttpError
      ? JSON.stringify({ status: error.status, data: error.data }, null, 2)
      : error.message;
    statusNode.textContent = error instanceof HttpError
      ? "Yêu cầu bị từ chối, HTTP " + error.status + ". Không tự thử lại."
      : "Không hoàn tất đọc/gửi dữ liệu. Không tự thử lại.";
  } finally {
    setBusy(false);
  }
}

document.querySelectorAll("[data-op]").forEach(button => {
  button.addEventListener("click", () => runOperation(button.dataset.op));
});

byId("reset").addEventListener("click", () => {
  if (busy) return;
  if (!window.confirm(
    "Khôi phục hai sản phẩm mẫu và 40 lượt? Mọi sửa đổi trong bộ nhớ sẽ mất."
  )) {
    statusNode.textContent = "Đã hủy khôi phục.";
    return;
  }
  catalog = createCatalog();
  sentNode.textContent = "Chưa gọi transport sau khôi phục.";
  resultNode.textContent = "Dữ liệu đã về mẫu. Nhấn GET danh sách.";
  statusNode.textContent = "Đã khôi phục mẫu; không ghi vào kho lưu trữ.";
});
</script>
</body>
</html>
```

### 5.1. Điều quan trọng khi đọc mã

**createCatalog không phải máy chủ.** Map nằm trong cùng trang; await request.text chỉ đọc body của Request đã tạo. Response là đối tượng phản hồi tổng hợp, không có chuyến đi HTTP nào. Giá trị Location ở ví dụ là đường dẫn tương đối được mô hình tự đặt.

**PUT không dùng merge.** Nhánh PUT dựng object mới với đủ hai trường. Nhánh PATCH lấy trạng thái cũ rồi chỉ ghi đè các trường đã được kiểm tra. Nếu sau này thêm description vào schema, phải cập nhật rõ contract PUT, không vô tình giữ trường cũ chỉ vì dùng chung toán tử spread.

**PATCH được kiểm tra trước khi commit.** Nếu cả name lẫn price được gửi nhưng price sai, validate trả lỗi trước rows.set, nên name cũng không bị đổi.

**Nhánh 204 trả null.** Không tạo Response với chuỗi rỗng làm body cho 204. requestJSON nhận data: null thay vì gọi JSON.parse trên nội dung không có. Mã 204 không có nội dung phản hồi. [RFC 9110, mục 15.3.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.5).

**Khóa bận là quy tắc giao diện của bài.** Nó ngăn người học bấm liên tiếp trong cùng phiên xử lý. Nó không phải cơ chế chống trùng lặp phía dịch vụ, không xử lý nhiều tab hay nhiều người dùng.

**Xác nhận không phải phân quyền.** window.confirm giúp người dùng thấy đích và ý định trước khi thay toàn bộ/xóa dữ liệu mô phỏng. Dịch vụ thật vẫn phải kiểm tra quyền và điều kiện nghiệp vụ riêng. Không thay mô hình bằng một URL thật để thử bài này.

## 6. Kịch bản thao tác có kết quả đối chiếu

Thực hiện trên một lần mở mới hoặc sau khi xác nhận **Khôi phục mẫu**. Xóa q trước những lần GET danh sách muốn xem toàn bộ.

| Bước | Thao tác | Kết quả phải thấy |
| --- | --- | --- |
| 1 | GET danh sách | 200; p1 giá 5000 và p2 giá 12000 |
| 2 | Nhập q = Bút, GET danh sách | 200; chỉ p1 |
| 3 | Xóa q; tên Bút xanh, giá 7000; POST thêm | 201; p3; Location là /products/p3 |
| 4 | ID p3; GET một mục | 200; tên Bút xanh, giá 7000 |
| 5 | Tên Bút đỏ, giá 8000; PUT rồi hủy xác nhận | Không gọi transport; p3 vẫn như bước 4 |
| 6 | PUT lần nữa, đọc đích và xác nhận | 200; p3 có tên Bút đỏ, giá 8000 |
| 7 | Giữ ID p3, sửa ô tên thành Bút tím, giá thành 9000; PATCH chỉ giá | 200; tên vẫn Bút đỏ, giá 9000 |
| 8 | DELETE p3 rồi hủy | Không gọi transport; GET p3 vẫn 200 |
| 9 | DELETE p3 và xác nhận | 204; data là null |
| 10 | GET p3 | 404, có thông báo lỗi; không phải lỗi mạng |
| 11 | GET danh sách không q | 200; chỉ còn p1 và p2 |

Ô tên ở bước 7 cố ý khác để chứng minh **UI của PATCH chỉ đóng gói price**, không phải “ô nào vừa sửa thì tự gửi”. Muốn sửa tên bằng PATCH phải mở rộng thao tác có chủ ý.

Không yêu cầu kết quả của mọi thao tác đều là 200. Hãy đọc cả status, data, Location và GET kiểm chứng. Không lấy thông báo trên nút làm bằng chứng thay đổi đã được áp dụng.

## 7. Lặp yêu cầu và quyết định thử lại

### 7.1. Kiểm tra trong mô hình

Sau khôi phục, thực hiện từng cặp độc lập:

| Cặp thao tác | Quan sát của contract mẫu |
| --- | --- |
| Hai GET danh sách | Không tạo/sửa sản phẩm |
| Hai POST với cùng name và price | Tạo p3 rồi p4, có hai mục khác ID |
| Hai PUT p1 cùng tên và giá | Trạng thái nghiệp vụ cuối của p1 giống sau PUT đầu |
| Hai PATCH p1 cùng price | Giá cuối không đổi so với sau PATCH đầu |
| Hai DELETE p1, đều xác nhận | Lần đầu 204; lần sau 404; p1 vẫn không tồn tại |

PATCH mẫu đặt một giá trị tuyệt đối nên cặp trong bảng có hiệu ứng lặp ổn định. Không suy rộng rằng mọi PATCH đều như vậy. Ví dụ ý tưởng “tăng số lượng một đơn vị” khác với “đặt số lượng thành 5”; bài không triển khai phép tăng.

### 7.2. Không tự động gửi lại thao tác ghi

Trong bài, không có retry. Khi ứng dụng thực mất kết nối sau khi người dùng bấm tạo, có thể chưa biết dịch vụ đã xử lý hay chưa. Đổi thông báo thành “thất bại chắc chắn” rồi tự gửi POST lần nữa có thể tạo bản ghi trùng.

Thiết kế thực tế cần hợp đồng của dịch vụ về đối chiếu trạng thái, khóa chống trùng hoặc điều kiện phiên bản trước khi bổ sung thử lại. Idempotent không có nghĩa là cứ bỏ qua xác nhận của người dùng hoặc gửi vô hạn. Những cơ chế đó nằm ngoài lab ngoại tuyến này.

## 8. Đọc lỗi mà không làm mất thông tin

requestJSON tách được:

1. **Không có Response sử dụng được:** lời gọi send bị reject, ví dụ một transport kiểm thử chủ động báo không khả dụng.
2. **HTTP lỗi:** có phản hồi đúng contract, như 404 với object error; ném HttpError mang status và data.
3. **Sai contract phản hồi:** có nội dung nhưng không đúng kiểu hoặc JSON hỏng.

Trong mẫu đóng, mọi phản hồi lỗi do catalog tạo đều là JSON. Đối với dịch vụ khác, cần quyết định cách giữ mã HTTP ngay cả khi body lỗi không phải JSON. Không khẳng định lớp helper nhỏ này xử lý được mọi định dạng lỗi, stream, nội dung nhị phân hoặc phản hồi opaque.

### 8.1. Kiểm tra nhánh lỗi bằng dữ liệu tạm riêng

Khối sau chạy sau khi phần định nghĩa createCatalog, HttpError và requestJSON đã được nạp. Có thể thêm nó vào cuối script của tệp HTML, trước thẻ đóng script, rồi gọi runReadChecks từ Console. Nó **chỉ đọc hoặc gửi dữ liệu không hợp lệ vào bản sao tạm**, không thay đổi danh mục đang hiển thị, không có DELETE và không dùng mạng.

```js
async function runReadChecks() {
  let passed = 0;
  function check(condition, message) {
    if (!condition) throw new Error("FAIL: " + message);
    passed += 1;
  }

  const temp = createCatalog();
  const read = await requestJSON(temp, "/products/p1");
  check(read.status === 200 && read.data.price === 5000, "GET dữ liệu mẫu");

  try {
    await requestJSON(temp, "/products/p9");
    throw new Error("Thiếu HttpError");
  } catch (error) {
    check(error instanceof HttpError && error.status === 404, "HTTP 404");
  }

  try {
    await requestJSON(temp, "/products/p1", "PUT", { price: 8000 });
    throw new Error("Thiếu lỗi PUT");
  } catch (error) {
    check(error instanceof HttpError && error.status === 422, "PUT thiếu name");
  }

  try {
    await requestJSON(temp, "/products/p1", "PATCH",
      { name: "Tên không được ghi", price: -1 });
    throw new Error("Thiếu lỗi PATCH");
  } catch (error) {
    check(error instanceof HttpError && error.status === 422, "PATCH sai giá");
  }

  const unchanged = await requestJSON(temp, "/products/p1");
  check(unchanged.data.name === "Bút bi" && unchanged.data.price === 5000,
    "Không áp dụng một phần dữ liệu không hợp lệ");

  const unavailable = async () => { throw new TypeError("Giả lập không khả dụng"); };
  try {
    await requestJSON(unavailable, "/products");
    throw new Error("Thiếu lỗi transport");
  } catch (error) {
    check(error instanceof TypeError && !(error instanceof HttpError),
      "Lỗi giả lập transport khác HTTP");
  }
  return { passed, scope: "Chỉ contract, không mạng" };
}
// Chạy có chủ ý: await runReadChecks()
// Mong đợi: { passed: 6, scope: "Chỉ contract, không mạng" }
```

unavailable chỉ là hàm được tiêm để kiểm tra catch. Nó **không tái hiện** lỗi DNS, TLS, CORS hay thời điểm thất bại thật của fetch.

### 8.2. Ca biên nên tự thử trên giao diện

- Để trống giá: giao diện báo lỗi trước khi gọi transport; tránh Number("") trở thành 0.
- Nhập giá 0: hợp lệ, không dùng if (!price) để từ chối.
- Nhập tên chỉ có khoảng trắng: bị từ chối.
- Nhập ID p9 chưa có: GET trả 404.
- Nhấn POST nhiều lần có chủ ý với dữ liệu mẫu, dừng khi đủ 8 mục: lần tiếp theo bị từ chối 409.
- Sau khôi phục, tối đa 40 lần GET đơn lẻ để quan sát giới hạn; lần 41 trả 429. Không dùng vòng lặp chạy nền, không tăng tần suất hay thử trên một dịch vụ bên ngoài.
- Tải lại trang: mọi thay đổi mất, hai sản phẩm mẫu xuất hiện lại khi GET.
- Trên trang mới mở, q có thể làm danh sách trông thiếu mục: xóa q trước khi kết luận thao tác tạo thất bại.

Không cần đạt giới hạn để hiểu năm phương thức; đây là kiểm tra tùy chọn, có chặn cứng trong mô hình.

## Lỗi thường gặp và cách sửa

| Lỗi suy luận hoặc mã | Hậu quả | Cách sửa trong bài |
| --- | --- | --- |
| Dùng GET cho thao tác xóa | Ý định đọc và thay đổi bị lẫn | Chọn DELETE, nêu rõ ID và xác nhận |
| Gửi object trực tiếp làm body JSON | Không có JSON đúng contract | JSON.stringify và Content-Type phù hợp |
| Gửi query bằng body GET | Không phù hợp Fetch | URLSearchParams trên URL |
| Dùng PUT khi chỉ có một trường | Thiếu biểu diễn thay thế | Thu thập đủ name/price hoặc chọn PATCH |
| Tưởng mọi PATCH nhận cùng định dạng | Hợp đồng không khớp | Đọc media type và quy tắc bản vá của API |
| Chỉ dùng catch để biết 404 | Bỏ sót lỗi HTTP | Kiểm tra response.ok rồi giữ status |
| Luôn gọi response.json | Lỗi ở 204 hoặc body không phải JSON | Nhánh không nội dung và kiểm tra kiểu |
| Gọi text rồi json trên cùng Response | Đọc body lần hai thất bại | Đọc một lần, parse chuỗi đó |
| Coi DELETE 404 lần hai là mất tính idempotent | Đánh đồng trạng thái và hiệu ứng | So trạng thái cuối: mục vẫn vắng |
| Tự gửi lại POST khi chưa rõ kết quả | Có thể tạo trùng ở dịch vụ thật | Đối chiếu theo contract, không tự retry |
| Dùng innerHTML cho phản hồi | Biến dữ liệu thành HTML ngoài ý định | textContent cho dữ liệu hiển thị |
| Coi nút bị khóa là kiểm tra quyền | Thiếu kiểm soát phía dịch vụ | Tách trải nghiệm UI khỏi quy tắc dịch vụ |
| Coi Response tự tạo là mạng đã chạy | Kết luận sai về trình duyệt | Ghi rõ phạm vi bằng chứng |

Tên phương thức không quyết định máy chủ sẽ chấp nhận. Với bài, POST vào /products/p1 trả 405 và Allow của đích. Đối với dịch vụ thật, phải biết hợp đồng được cho phép, không thử hàng loạt phương thức hoặc đường dẫn để đoán.

## Bài thực hành

Làm từng bài trên bản sao HTML tự tạo, dùng danh mục trong bộ nhớ, không thay BASE thành dịch vụ thật. Các bài độc lập: mở lại trang để có p1 = “Bút bi”, giá 5000 và p2 = “Vở ô ly”, giá 12000, trừ khi đề ghi trạng thái khác. Không đánh dấu “đã quan sát” cho ca chưa thực sự chạy.

### Bài 1. Chọn yêu cầu từ ý định

**Đầu vào:** contract mẫu, hai sản phẩm ban đầu. Xét riêng từng ý định dưới đây, không ghép thành một chuỗi phụ thuộc:

1. Tìm sản phẩm có tên chứa “Vở”.
2. Tạo “Thước”, giá 6000.
3. Đặt lại đầy đủ p2 thành “Vở dày”, giá 20000.
4. Chỉ đổi giá p2 thành 18000.
5. Xóa p2 sau khi người dùng đọc và xác nhận đích.

**Đầu ra:** bảng năm dòng gồm method, path, body hoặc “không có”; ghi thêm bước xác nhận cho thao tác thay thế/xóa. Dùng URLSearchParams để tạo query, không tự nối giá trị tiếng Việt chưa mã hóa.

### Bài 2. Đối chiếu phản hồi 204

**Đầu vào:** một phiên mới, POST “Bút xanh”, giá 7000 tạo p3; người dùng sau đó xác nhận DELETE p3. Không có thay đổi khác trong phiên.

**Yêu cầu:** giải thích vì sao data là null không phải thất bại; dự đoán DELETE lần hai, GET p3 và GET danh sách. Không đọc JSON từ body DELETE và không thực hiện trên hệ thống ngoài mô hình.

**Đầu ra:** bảng bốn phép đối chiếu gồm DELETE thứ nhất, DELETE thứ hai, GET p3, GET danh sách; nêu status, trạng thái dữ liệu và lý do hai DELETE khác status vẫn phù hợp idempotent. Nếu không tự chạy, ghi bảng là “dự đoán”, không phải bằng chứng quan sát.

### Bài 3. Phân loại lỗi phản hồi

**Đầu vào:** helper requestJSON không đổi và ba transport tạm độc lập: (a) trả Response status 404, Content-Type application/json và JSON hợp lệ {"error":"Không có sản phẩm"}; (b) trả Response status 500, Content-Type application/json và chuỗi body "{"; (c) reject bằng TypeError("Giả lập không khả dụng"). Không dùng mạng và không sửa danh mục đang hiển thị.

**Yêu cầu:** phân biệt lỗi HTTP, lỗi contract và lỗi transport. Với ca (b), xác định helper ném lỗi gì trước và thông tin nào chưa được giữ.

**Đầu ra:** bảng ba dòng ghi loại lỗi, dữ liệu chẩn đoán còn giữ và lý do; thêm thiết kế object lỗi tối thiểu có thể giữ cả status lẫn lỗi giải mã. Chỉ cần một ca hữu hạn cho mỗi nhánh, không xây thư viện tổng quát.

### Bài 4. Mở rộng PATCH chỉ tên có chủ ý

**Đầu vào:** trang mới với p1 giá 5000; ô tên nhập “  Bút mới  ” và ô giá để trống. Thêm nút “PATCH chỉ tên” vào bản sao HTML tự làm.

**Yêu cầu:**

- Tạo khóa thao tác patchName riêng, gửi PATCH tới mục đã chọn, chỉ có name đã trim; không gửi price đang cũ hoặc trống.
- Kiểm tra tên 1–60 đơn vị mã UTF-16 trước khi gọi transport.
- Dùng cùng requestJSON và danh mục trong bộ nhớ; không thay logic PUT thành merge.
- GET đối chiếu tên mới và price vẫn 5000; thử riêng tên chỉ gồm khoảng trắng và kiểm tra không gọi transport.

**Đầu ra:** nút và các thay đổi có phạm vi trong planOperation, kèm bảng hai ca tên hợp lệ/tên trắng, body mong đợi và trạng thái cuối. GET/POST/PUT/PATCH giá/DELETE cũ phải còn cùng ý nghĩa.

### Bài 5. Tổng hợp bằng chứng có giới hạn

**Đầu vào:** trang mới, p1 ban đầu giá 5000. Các ca độc lập cần ghi: GET p1; PUT p1 với tên “Bút đỏ”, giá 8000 nhưng hủy xác nhận; PATCH chỉ giá p1 thành 0; và gọi runReadChecks trên dữ liệu tạm.

**Yêu cầu:** lập bảng thao tác, kết quả mong đợi và kết quả tự quan sát; ghi môi trường/runtime/trình duyệt nếu đã chạy, dữ liệu chỉ ở bộ nhớ, và những bước chưa thử. Phân biệt kiểm tra DOM, bàn phím, hộp thoại và công nghệ hỗ trợ.

**Đầu ra:** bảng bốn ca, một đoạn kết luận chỉ ra điều đã có bằng chứng và điều chưa thể kết luận. Không lấy việc hàm kiểm tra trả passed: 6 để khẳng định CORS, mạng, bàn phím hoặc trình đọc màn hình đã được kiểm tra.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

### Bài 1

| Ý định | Lời giải trong mô hình | Giải thích |
| --- | --- | --- |
| Tìm “Vở” | GET /products?q=V%E1%BB%9F, không body | Đây là đọc danh sách có bộ lọc, không thay trạng thái |
| Tạo mục | POST /products, {"name":"Thước","price":6000} | Danh sách cấp ID mới, không ghi đè p1/p2 |
| Thay đầy đủ | PUT /products/p2, {"name":"Vở dày","price":20000}; xác nhận trước khi gửi | Contract yêu cầu đủ cả hai trường của biểu diễn thay thế |
| Đổi giá | PATCH /products/p2, {"price":18000} | Không có name trong body nên giữ tên cũ |
| Xóa | Xác nhận p2, rồi DELETE /products/p2, không body | Ý định bỏ mục được gắn với đúng ID |

Không chấm theo cách hiển thị dấu cách hoặc dạng chữ hoa/thường của phần trăm mã hóa nếu URLSearchParams giải mã về đúng giá trị. Chấm theo đích và dữ liệu sau giải mã.

### Bài 2

| Phép đối chiếu sau POST p3 | Kết quả theo contract | Lý do |
| --- | --- | --- |
| DELETE p3 lần thứ nhất, đã xác nhận | 204, data null; p3 vắng | Thành công không kèm nội dung, không có JSON để parse |
| DELETE p3 lần thứ hai, đã xác nhận | 404, object error; p3 vẫn vắng | Không có mục hiện tại để bỏ tiếp |
| GET p3 | 404 | Đối chiếu đúng ID sau thao tác, không suy từ thông báo UI |
| GET danh sách không q | 200, chỉ p1 và p2 | Đối chiếu toàn danh mục, không bị bộ lọc che kết quả |

Hai DELETE có cùng hiệu ứng dự định cuối: p3 không còn. Idempotent so hiệu ứng đó, không đòi cùng status. Nếu DELETE nhận 404 ngay lần đầu thì cần đọc lại đúng ID, không hiển thị như vừa xóa thành công.

### Bài 3

| Transport tạm | Lỗi hiện tại | Thông tin và lý do |
| --- | --- | --- |
| 404 với JSON hợp lệ | HttpError | status 404 và object error được giữ; giải mã xong mới kiểm tra response.ok |
| 500 với JSON hỏng | Error về JSON ngoài contract | JSON.parse thất bại trước nhánh HttpError, nên lỗi hiện tại chưa giữ status 500 |
| Reject TypeError | TypeError từ transport | Chưa nhận Response; không tự gán HTTP status và không suy là một lỗi mạng trình duyệt đã được tái hiện |

Một thiết kế lỗi có thể dùng category, status và cause: category phân biệt http/decode/transport; status là số khi đã nhận Response, null nếu chưa có; cause giữ lỗi gốc nếu có. Với ca 500 JSON hỏng, giữ category decode và status 500, đồng thời UI vẫn có thể biểu thị HTTP không thành công. Chỉ lưu dữ liệu chẩn đoán cần thiết, không mặc định đưa mọi nội dung phản hồi vào nhật ký. Đây là giới hạn đã biết của helper nhỏ, không phải bằng chứng mất kết nối.

### Bài 4

Thêm button type="button", data-op="patchName"; listener sẵn có sẽ nhận nút nếu nút nằm trong HTML ngay từ đầu. Thêm patchName: "PATCH" vào methods. Khóa này không thuộc list/post nên vẫn dựng đường dẫn mục như hiện tại.

Tách việc thu thập dữ liệu thành hai điều kiện, không lồng đọc tên trong nhánh bắt buộc đọc giá:

1. Với post, put, patch: kiểm tra ô giá như cũ và khởi tạo value = { price }.
2. Với post, put, patchName: đọc, trim và kiểm tra tên; dùng value = { ...(value ?? {}), name }. Nhờ đó patchName không đọc reportValidity của giá, trong khi post/put vẫn có đủ name và price.
3. Các thao tác đọc/xóa giữ value undefined. requestJSON và nhánh PUT của createCatalog không cần đổi.

| Ca độc lập từ trạng thái mẫu | Body / kết quả | Vì sao |
| --- | --- | --- |
| “  Bút mới  ”, giá trống | {"name":"Bút mới"}; GET p1 có name mới, price 5000 | Chỉ trường được gửi mới bị PATCH; ô giá không tham gia thao tác này |
| Tên toàn khoảng trắng | Báo lỗi trước transport; GET p1 giữ name “Bút bi”, price 5000 | Trim tạo chuỗi rỗng nên chặn ngay từ bước lập kế hoạch |

Không sửa nhánh PUT để “tiện dùng chung”: thay thế biểu diễn và cập nhật một trường là hai ý định khác nhau. Nếu thêm nút bằng JavaScript sau khi listener đã được gắn, phải gắn listener cho nút mới hoặc dùng cơ chế ủy quyền sự kiện có chủ ý; querySelectorAll ban đầu không tự theo dõi nút mới.

### Bài 5

| Ca độc lập | Kết quả mong đợi | Cách ghi bằng chứng trung thực |
| --- | --- | --- |
| GET p1 | 200; name “Bút bi”, price 5000 | Ghi đúng runtime hoặc trình duyệt đã quan sát |
| PUT nhưng hủy | Không gọi transport; p1 giữ nguyên | Chỉ ghi đã thử hộp thoại/bàn phím nếu thực sự thao tác; dùng GET riêng để đối chiếu |
| PATCH giá 0 | 200; p1 price 0, name giữ nguyên | Chứng minh 0 hợp lệ, không nhầm với giá trống |
| runReadChecks | passed: 6, scope “Chỉ contract, không mạng” | Sáu kiểm tra chạy trên dữ liệu tạm, không xác nhận mạng hay trợ năng |

Phân biệt rõ các dòng sau, không đánh dấu thay cho nhau:

| Bằng chứng | Cho phép kết luận | Không cho phép kết luận |
| --- | --- | --- |
| Kiểm tra hàm với fixture riêng | Route, schema, quy tắc PUT/PATCH, trạng thái mẫu đúng với test đó | Máy chủ thật tuân theo cùng contract |
| Request/Response chạy trong runtime JavaScript | Runtime đó chấp nhận và đọc các đối tượng kiểm tra | Trình duyệt thật đã gửi mạng |
| Mở HTML bằng trình duyệt, bấm các nút | Tương tác DOM của trang trên trình duyệt đã dùng | CORS, cookie hoặc dịch vụ thật đã hoạt động |
| Thử Tab, Enter/Space và hủy/xác nhận hộp thoại | Các bước bàn phím đã thực sự thử | Đã kiểm tra mọi công nghệ hỗ trợ |

Nếu chỉ dự đoán hoặc đọc mã, ghi rõ như vậy. Không điền thay kết quả thực tế cho người học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao GET được gọi là safe dù một hệ thống vẫn có thể ghi nhật ký khi xử lý GET?
2. Có nên coi application/json trong một PATCH là đủ để biết ý nghĩa mọi trường của bản vá không? Vì sao?
3. Accept và Content-Type mô tả hai phía nào của việc trao đổi dữ liệu?
4. Điều gì xảy ra nếu gọi text rồi json trên cùng một Response mà không clone trước?
5. Vì sao một phản hồi HTTP lỗi không đồng nghĩa Promise của fetch bị reject?
6. Khóa nút khi busy và hộp thoại xác nhận có thay được kiểm tra quyền ở dịch vụ không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Safe mô tả ý định đọc của người gọi, không cam kết mọi tác dụng phụ triển khai đều bằng không. Nhật ký không biến GET thành thao tác người dùng yêu cầu sửa dữ liệu nghiệp vụ.
2. Không. Media type cho biết kiểu biểu diễn nhưng object PATCH trong bài còn cần quy tắc trường vắng/hiện/null, kiểm tra dữ liệu và tính nguyên tử. Contract này không tự trở thành JSON Patch hay JSON Merge Patch.
3. Accept nói kiểu phản hồi người gọi mong nhận; Content-Type mô tả nội dung đang gửi ở thông điệp tương ứng. JSON.stringify chỉ mã hóa object thành chuỗi, không thay vai trò header.
4. Body bị tiêu thụ từ lần đọc đầu; lần đọc lại thất bại. Đọc một lần rồi parse chuỗi, hoặc clone trước khi đọc nếu thực sự cần hai người đọc.
5. Fetch có thể hoàn tất việc lấy Response có status lỗi; người gọi vẫn phải kiểm tra response.ok/status. Reject thuộc nhánh không hoàn tất quá trình fetch hoặc đầu vào không hợp lệ; lỗi đọc body có thể xảy ra ở bước đọc sau đó.
6. Không. Hai cơ chế này điều phối trải nghiệm của một giao diện và xác nhận ý định, không xác lập quyền truy cập hay xử lý mọi cạnh tranh nhiều người dùng. Mô hình ngoại tuyến không triển khai lớp dịch vụ đó.

</details>

## Ranh giới kiểm chứng

Bài không triển khai HTTP server, xác thực, CORS, cookie, cache, redirect, offline Service Worker, hủy yêu cầu hay tranh chấp nhiều người sửa. Không có trường nhập URL tùy ý và không có đoạn gọi fetch ra bên ngoài. Không có yêu cầu truy cập hoặc thay đổi tài nguyên không được cấp quyền.

Khi tự chạy trang, những kiểm tra trình duyệt nên làm riêng là: mở trang khi ngoại tuyến, dùng Tab đến từng nút, kích hoạt bằng bàn phím, kiểm tra hủy PUT/DELETE không gọi transport, kiểm tra trạng thái bận được gỡ và đọc thông báo bằng công nghệ hỗ trợ nếu có. Đây là **danh sách cần kiểm tra**, không phải tuyên bố đã có kết quả kiểm tra trình duyệt, bàn phím hoặc trình đọc màn hình.

## Checklist nghiệm thu

- [ ] Chọn được method và URL danh sách/mục đúng cho cả năm ý định trong bảng contract.
- [ ] GET dùng query dựng bằng URLSearchParams, không có body; JSON gửi lên có Content-Type phù hợp.
- [ ] PUT gửi đủ name và price; PATCH giá không làm đổi name và PATCH dữ liệu sai không ghi một phần.
- [ ] Xác nhận PUT/DELETE/khôi phục nêu rõ đích và tác dụng; hủy thì không gọi transport tương ứng.
- [ ] Giá 0 được chấp nhận, giá trống và tên trắng bị chặn; kiểm tra giới hạn theo đơn vị mã đã nêu.
- [ ] Phản hồi 204 đi vào nhánh không nội dung; các Response khác chỉ được đọc body một lần.
- [ ] HTTP 404 được phân biệt với reject transport; giới hạn của helper với JSON hỏng ở 500 được ghi rõ.
- [ ] GET đối chiếu sau thay đổi dùng đúng ID và bỏ q khi cần xem toàn bộ danh mục.
- [ ] Mọi tương tác chỉ dùng catalog trong bộ nhớ; không gọi mạng, không ghi kho lưu trữ, không tự retry hoặc gọi nền.
- [ ] Khóa busy được gỡ cả khi lỗi; kết quả được hiển thị bằng textContent, không diễn giải phản hồi như HTML.
- [ ] Ghi môi trường và bước thực sự đã thử; DOM giả/runtime không được báo là kiểm tra trình duyệt, bàn phím hoặc công nghệ hỗ trợ.
- [ ] Các ca độc lập bắt đầu từ dữ liệu mẫu và không dùng nhầm kết quả phiên trước làm giả định ngầm.

## Ghi nhớ

**Điểm chốt:** method diễn đạt ý định, contract quyết định chi tiết, status và body cung cấp hai loại thông tin khác nhau. Hãy gửi đúng dữ liệu, chỉ cập nhật giao diện theo phản hồi đã kiểm tra, và ghi đúng phạm vi bằng chứng của mình.

## Tài liệu tham khảo

- [WHATWG Fetch Standard — Fetch API](https://fetch.spec.whatwg.org/#fetch-api): tra Request, Response, quy tắc body, response.ok và sự khác nhau giữa nhận phản hồi HTTP với lỗi fetch.
- [RFC 9110 — HTTP Semantics, mục 9](https://www.rfc-editor.org/rfc/rfc9110.html#section-9): tra ý nghĩa GET, POST, PUT, DELETE cùng thuộc tính safe/idempotent; phần mã trạng thái của văn bản giải thích phản hồi 204 không nội dung.
- [RFC 5789 — PATCH Method for HTTP, mục 2](https://www.rfc-editor.org/rfc/rfc5789.html#section-2): tra bản vá, yêu cầu áp dụng trọn vẹn và lý do không suy mọi PATCH đều idempotent.
