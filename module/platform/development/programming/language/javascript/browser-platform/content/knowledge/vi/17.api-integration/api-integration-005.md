# Gửi truy vấn GraphQL với operationName, variables và tài liệu truy vấn qua fetch

> **Trọng tâm bài học:** Dựng một envelope có tài liệu GraphQL ổn định, tên operation khớp và biến đúng kiểu, rồi phân loại kết quả trước khi hiển thị. **Nguyên tắc cốt lõi:** Tách mô tả yêu cầu, vận chuyển, HTTP/media type, kết quả GraphQL và dữ liệu màn hình; không dùng thành công ở một lớp để bỏ kiểm tra lớp tiếp theo.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tên operation, tên field và địa chỉ endpoint bằng chính tài liệu CourseCards.
- Dựng envelope có variables dạng object, giữ số là số và tên biến JSON không chứa ký hiệu $.
- Kiểm chứng Request tổng hợp có method, header và body đúng hợp đồng mà không gửi mạng.
- Phân loại lỗi transport, đọc body, JSON, envelope và dữ liệu danh mục bằng ca đầu vào cụ thể.
- Chọn và kiểm thử chính sách hiện partial hoặc chặn partial mà không biến lỗi thành danh sách rỗng.
- Lập phiếu thử tách kết quả mô hình ngoại tuyến khỏi GraphQL engine, HTTP và trình duyệt chưa kiểm thử.

## 1. Ba phần phải đi cùng nhau

Một màn hình danh mục cần lấy mã, tên, thời lượng và lời giới thiệu ngắn của vài khóa học. Dữ liệu lọc thay đổi theo lựa chọn người dùng, còn tập trường cần đọc không đổi. Nếu trộn cả hai vào một chuỗi, rất khó nhìn ra phần nào là chương trình GraphQL, phần nào là dữ liệu của một lượt đọc.

Bài này đặt ba phần cạnh nhau:

| Phần | Vai trò | Giá trị trong bài |
| --- | --- | --- |
| `query` trong JSON gửi đi | Văn bản tài liệu GraphQL | Hằng `COURSE_CARDS` |
| `operationName` | Chọn operation có tên tương ứng trong tài liệu | Chuỗi `"CourseCards"` |
| `variables` | Cung cấp giá trị đầu vào đã tách khỏi tài liệu | `{ level: "BEGINNER", first: 2 }` |

Tên thuộc tính `query` của giao thức không đồng nghĩa mọi tài liệu chỉ chứa operation loại `query`. Bài chủ động giới hạn ở **một operation chỉ đọc**, không có mutation, subscription hay truy vấn tùy ý.

Mục tiêu thực hành là tự dựng được `Request` theo hình dạng mà một lời gọi Fetch sử dụng, đọc `Response` và quyết định giao diện bằng cả HTTP lẫn kết quả GraphQL. Demo dùng transport thay thế, tuyệt đối không gọi Fetch mạng. Tạo `Request` không phải gửi yêu cầu; tạo `Response` không phải chạy một GraphQL server.

### Kiến thức cần có

Bạn nên đã biết `async`/`await`, Promise, object/array, `JSON.stringify`, `JSON.parse`, `Request`, `Response` và cách cập nhật DOM bằng `textContent`.

## 2. Đọc tài liệu truy vấn trước khi viết transport

Đây là schema **hư cấu được cung cấp sẵn**, không phải kết quả khám phá schema của một dịch vụ:

```graphql
enum CourseLevel {
  BEGINNER
  INTERMEDIATE
}

type Course {
  id: ID!
  title: String!
  minutes: Int!
  tagline: String
}

type Query {
  courses(level: CourseLevel!, first: Int!): [Course!]!
}
```

Trường `tagline` cho phép null. `courses` là danh sách không null, phần tử không null. Đây là dữ kiện để giải thích các kết quả mẫu ở dưới; nó không có nghĩa một client có thể sửa schema bằng cách đổi query.

Tài liệu duy nhất của demo:

```graphql
query CourseCards($level: CourseLevel!, $first: Int!) {
  courses(level: $level, first: $first) {
    id
    title
    minutes
    tagline
  }
}
```

Đọc từ ngoài vào:

1. `query` là loại operation chỉ đọc được chọn cho bài.
2. `CourseCards` là tên operation.
3. `$level` và `$first` là hai biến khai báo tại operation.
4. `courses` là field của `Query`, không phải tên operation.
5. `level: $level` truyền giá trị biến vào argument của field.
6. `id`, `title`, `minutes`, `tagline` là selection set cần lấy cho mỗi khóa học.

Dấu `!` là dấu không-null, không phải quy tắc “số dương” hay “tối đa ba”. Giới hạn `first` từ 1 đến 3 là **hợp đồng ứng dụng của bài**. GraphQL `Int` không tự tạo giới hạn nghiệp vụ ấy.

Tách giá trị động vào `variables` giúp giữ tài liệu ổn định. Không nối lựa chọn giao diện vào mã nguồn GraphQL. [GraphQL: Queries, operation names và variables](https://graphql.org/learn/queries/)

### 2.1. operationName không phải cách đặt tên lại field

Với tài liệu trên, envelope dùng `operationName: "CourseCards"`. Dùng `"courses"` không chọn được operation đó. Khi có nhiều operation trong một tài liệu, phía thực thi cần biết operation nào được chọn; mỗi lượt không tự chạy tất cả operation.

Demo chỉ chấp nhận đúng tài liệu cố định và đúng tên. Điều này là một **fixture đóng để học ranh giới**, không phải trình phân tích cú pháp GraphQL. Một thay đổi khoảng trắng hợp lệ trong GraphQL cũng bị fixture này từ chối nếu không khớp hằng; đừng dùng phép so sánh chuỗi ấy làm validator cho server.

### 2.2. Variables là object, không phải JSON nằm trong JSON

Envelope đúng của bài:

```json
{
  "query": "query CourseCards($level: CourseLevel!, $first: Int!) { courses(level: $level, first: $first) { id title minutes tagline } }",
  "operationName": "CourseCards",
  "variables": {
    "level": "BEGINNER",
    "first": 2
  }
}
```

Trong demo, tài liệu có xuống dòng; ví dụ trên chỉ thu gọn để dễ nhìn. Hai văn bản là cùng ý nghĩa GraphQL nhưng fixture sử dụng chính hằng trong HTML.

Các ranh giới cần giữ:

| Dữ kiện | Cách hiểu |
| --- | --- |
| `variables.first = 2` | Số JSON, đúng hợp đồng cục bộ |
| `variables.first = "2"` | Chuỗi; demo từ chối, không ép ngầm |
| `variables.level = "BEGINNER"` | Enum được biểu diễn bằng chuỗi trong JSON |
| Khóa `"$first"` | Sai khóa với hợp đồng của bài |
| `variables` là chuỗi chứa JSON | Sai tầng biểu diễn |
| Thiếu biến bắt buộc hoặc truyền null | Không phải cùng một giá trị với số 2 |
| Giá trị `undefined` trong object JavaScript | Có thể bị bỏ khi stringify; đừng dùng để diễn đạt một giá trị GraphQL |

Đối với biến tùy chọn trong thiết kế khác, bỏ qua giá trị và truyền `null` có thể dẫn đến hành vi khác nhau. Ở đây cả hai biến đều bắt buộc và không có default; client kiểm tra chúng trước khi tạo request. Phía dịch vụ thật vẫn phải tự kiểm tra và coercion theo schema. [GraphQL September 2026: Variables và Execution](https://spec.graphql.org/September2026/)

## 3. Đặt đúng lớp HTTP quanh tài liệu GraphQL

Demo chọn POST có body JSON, dù operation bên trong chỉ đọc. HTTP method và loại operation GraphQL là hai quyết định khác nhau.

```javascript
const envelope = {
  query: COURSE_CARDS,
  operationName: "CourseCards",
  variables: { level: "BEGINNER", first: 2 }
};

const request = new Request("https://catalog.example.test/graphql", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/graphql-response+json, application/json;q=0.9"
  },
  credentials: "omit",
  redirect: "error",
  cache: "no-store",
  body: JSON.stringify(envelope)
});
```

Đoạn trên chỉ minh họa **dựng mô tả**; không gọi endpoint. Trong bản HTML, các tên hằng có đầy đủ và transport luôn là hàm ngoại tuyến.

`Content-Type` mô tả body gửi; `Accept` nêu kiểu phản hồi client hiểu. Không gửi riêng tài liệu thô rồi khai `application/json`, cũng không stringify `variables` lần nữa trước khi đưa vào envelope. [GraphQL over HTTP September 2026: Request và JSON Encoding](https://http-spec.graphql.org/September2026/#sec-Request)

### 3.1. Vì sao reader không throw ngay ở mọi non-2xx?

Client của bài nhận hai media type:

- Với `application/graphql-response+json`, nó vẫn đọc kết quả GraphQL ở non-2xx.
- Với `application/json` tương thích hệ thống cũ, nó chỉ diễn giải GraphQL ở 2xx. Non-2xx được giữ là lỗi HTTP, không mặc định rằng JSON trung gian là kết quả GraphQL.
- Media type khác bị từ chối trước khi phân tích body.

Không có quy tắc “GraphQL luôn HTTP 200”. Với bản September 2026, §5.4 khuyến nghị **SHOULD 294** khi có data cùng errors, kể cả data null. Bản này khuyến nghị 400 cho lỗi parse tài liệu, 422 cho validation/chọn operation/coercion; không gộp mọi lỗi request thành 422. Ví dụ field-errors ở §5.4.1 vẫn ghi 200, khác khuyến nghị tổng quát. Vì vậy, bài nêu rõ phiên bản và mức khuyến nghị, không suy status từ riêng chữ errors. Fixture request-error chọn 422 để mô hình hóa validation; partial/data-null chọn 294. Client vẫn kiểm tra envelope và dữ liệu, không đòi mọi partial phải mang đúng 294. [GraphQL over HTTP: Status Codes, September 2026](https://http-spec.graphql.org/September2026/#sec-Status-Codes)

Hàm đọc phía dưới vẫn kiểm tra cấu trúc JSON nhận được. Một header hợp lệ không làm byte sai cú pháp trở thành JSON đúng. Các fixture cố tình có ca body sai để kiểm tra điều đó.


### 3.2. Đường đi mà client thực sự kiểm tra

Sơ đồ mô tả consumer của bài, không mô phỏng parser hay resolver GraphQL. Mỗi lớp chỉ tiếp tục khi hợp đồng của lớp trước đã đạt.

```mermaid
flowchart TD
  A["Chụp level và first"] --> B{"Đúng hợp đồng biến?"}
  B -->|Không| C["INPUT; không dựng yêu cầu"]
  B -->|Có| D["Dựng Request với tài liệu và tên cố định"]
  D --> E["Gọi transport ngoại tuyến"]
  E --> F{"Có Response?"}
  F -->|Không| G["TRANSPORT; không có danh sách"]
  F -->|Có| H{"Media type được nhận?"}
  H -->|Không| I["MEDIA; bỏ body không dùng"]
  H -->|Có| J{"JSON tương thích cũ và non-2xx?"}
  J -->|Có| K["HTTP; không suy GraphQL từ body"]
  J -->|Không| L["Đọc body một lần và parse JSON"]
  L -->|Đọc được| M{"Envelope có cấu trúc hợp lệ?"}
  L -->|Lỗi đọc hoặc JSON| N["BODY, JSON hoặc ENVELOPE theo điểm dừng"]
  M -->|Không| N
  M -->|Có| O{"Thiếu data hoặc data null?"}
  O -->|Có| P["request-error hoặc execution-error"]
  O -->|Không| Q["Kiểm tra status và schema danh mục"]
  Q --> R{"Dữ liệu hợp lệ?"}
  R -->|Không| S["PROTOCOL hoặc DATA"]
  R -->|Có| T["success, empty hoặc partial có cảnh báo"]
```

## 4. Chọn chính sách dữ liệu không đầy đủ trước khi render

Ba kết quả khác nhau cần được nhìn riêng:

```json
{
  "data": {
    "courses": [
      { "id": "dom-101", "title": "DOM căn bản", "minutes": 90, "tagline": null }
    ]
  },
  "errors": [
    { "message": "Lời giới thiệu chưa có", "path": ["courses", 0, "tagline"] }
  ]
}
```

Đây là dữ liệu cùng lỗi thực thi mẫu. Trong schema hư cấu, `tagline` nullable nên bản ghi còn lại có thể tồn tại.

```json
{
  "errors": [
    { "message": "Không thể bắt đầu operation với đầu vào này" }
  ]
}
```

Ca này không có khóa `data`. Fixture gọi nó là lỗi request; không thực thi một danh mục rồi trả về mảng rỗng.

```json
{
  "data": null,
  "errors": [
    { "message": "Không thể hoàn tất danh mục", "path": ["courses"] }
  ]
}
```

Ca này có `data` nhưng null, khác với thiếu khóa. Không đổi cả ba thành `[]` rồi hiện “Không có khóa học”. [GraphQL: Response](https://graphql.org/learn/response/)

### Chính sách của màn hình trong bài

Bài chọn chính sách **hiện phần dữ liệu đã qua kiểm tra, kèm cảnh báo rõ**:

- `data.courses` hợp lệ và không có lỗi: `success` hoặc `empty`.
- `data.courses` hợp lệ cùng `errors`: `partial`, hiện danh sách có cảnh báo.
- Không có `data` cùng `errors`: `request-error`, không có danh sách.
- `data: null` cùng `errors`: `execution-error`, không có danh sách.
- Có dữ liệu nhưng sai hợp đồng client: `DATA`, không có danh sách.
- Body/envelope sai: báo lớp lỗi tương ứng, không ép về thành công.

`partial` không có nghĩa “bỏ mọi kiểm tra miễn có một chút data”. Demo kiểm tra toàn bộ các trường mà màn hình sử dụng. Nếu `minutes` là chuỗi hoặc phần tử là null, nó từ chối. `tagline` null có nhãn dự phòng do thiết kế giao diện, không tự điền một lời giới thiệu bịa ra.

Các giới hạn tối đa bốn lỗi, độ dài message/path và ba bản ghi trong code là hợp đồng nhỏ của lab, không phải giới hạn chuẩn GraphQL. Reader này chỉ phục vụ operation và màn hình đã nêu; nó không phải thư viện GraphQL tổng quát.

Chính sách này phù hợp màn hình đọc danh mục minh họa. Màn hình khác có thể yêu cầu dữ liệu toàn vẹn và từ chối mọi `errors`. Phải ghi quyết định ấy trong hợp đồng, không để mỗi component đoán khác nhau.

## 5. Ví dụ hoàn chỉnh: bàn đọc CourseCards ngoại tuyến

**Hành trình nghiệm thu đầu-cuối:** chọn BEGINNER/2/ok, nhận hai khóa học đúng thời lượng. Đổi sang partial: vẫn có hai mục nhưng dòng đầu dùng nhãn thiếu lời giới thiệu và báo một lỗi. Đổi sang request-error: danh sách cũ bị xóa; báo operation chưa thực thi, status 422. Trở lại ok phải phục hồi hai mục và mở điều khiển. Đây là đầu ra cần đối chiếu trên bản sao, không phải xác nhận đã chạy trình duyệt.

### 5.1. Dữ kiện và giới hạn

Lưu nguyên khối sau thành một tệp HTML rồi mở trong trình duyệt hỗ trợ `Request`, `Response` và `ReadableStream`. Không cần tài khoản, dịch vụ, package hay máy chủ để tạo dữ liệu.

Có ba khóa học:

| Mã | Cấp độ | Thời lượng |
| --- | --- | --- |
| dom-101 | BEGINNER | 90 phút |
| events-101 | BEGINNER | 75 phút |
| fetch-201 | INTERMEDIATE | 120 phút |

Biến `first` chỉ nhận số nguyên 1–3. `level` nhận đúng hai giá trị trong bảng chọn. Mọi endpoint là chuỗi cố định hư cấu; không có ô nhập URL, cookie, bí mật, lưu trữ bền vững hay lời gọi mạng.

Mười ba fixture là dữ kiện mô phỏng, không phải 13 dịch vụ:

| Ca | Kết quả trọng tâm |
| --- | --- |
| ok | Dữ liệu đầy đủ |
| empty | Danh sách rỗng hợp lệ |
| partial | Dữ liệu hợp lệ cùng một lỗi ở tagline nullable |
| request-error | Không có data, errors không rỗng, HTTP 422; giả định validation |
| data-null | data null cùng errors, HTTP 294 |
| wrong-data | minutes sai kiểu, client từ chối |
| bad-json | Body không phải JSON hợp lệ |
| wrong-media | Media type ngoài hợp đồng |
| legacy-ok | JSON 2xx tương thích |
| legacy-error | JSON 200 nhưng errors không có data |
| legacy-http | JSON non-2xx, không diễn giải như GraphQL |
| transport-error | Transport giả reject trước khi có Response |
| body-error | Có Response nhưng nguồn body tổng hợp thất bại |

`empty` là ca đóng chủ động trả rỗng; không suy ra rằng bộ dữ liệu gốc không có bản ghi. `partial` chủ động làm null tagline của bản ghi đầu trong kết quả lọc.

### 5.2. Toàn bộ HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>CourseCards — mô hình GraphQL ngoại tuyến</title>
  <style>
    body { max-width: 60rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #17202a; }
    form { display: flex; flex-wrap: wrap; gap: 1rem; align-items: end; }
    label { display: grid; gap: .25rem; }
    button, select { font: inherit; padding: .45rem; }
    :focus-visible { outline: 3px solid #146c94; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f0f3f5; padding: 1rem; }
    #notice { border-left: .3rem solid #39738a; padding-left: .75rem; }
    li { margin-block: .6rem; }
  </style>
</head>
<body>
  <h1>CourseCards ngoại tuyến</h1>
  <p>Mọi kết quả do fixture trong tệp tạo ra. Không gọi mạng hay server GraphQL.</p>
  <form id="form">
    <label>Cấp độ
      <select id="level">
        <option value="BEGINNER">Căn bản</option>
        <option value="INTERMEDIATE">Trung cấp</option>
      </select>
    </label>
    <label>Số mục tối đa
      <select id="first">
        <option value="1">1</option>
        <option value="2" selected>2</option>
        <option value="3">3</option>
      </select>
    </label>
    <label>Fixture
      <select id="fixture">
        <option>ok</option><option>empty</option><option>partial</option>
        <option>request-error</option><option>data-null</option>
        <option>wrong-data</option><option>bad-json</option>
        <option>wrong-media</option><option>legacy-ok</option>
        <option>legacy-error</option><option>legacy-http</option>
        <option>transport-error</option><option>body-error</option>
      </select>
    </label>
    <button type="submit" id="run">Đọc một ca</button>
    <button type="button" id="test">Chạy tự kiểm mô hình</button>
  </form>
  <p id="notice" role="status" aria-live="polite">Sẵn sàng.</p>
  <ul id="list"></ul>
  <h2>Envelope được dựng</h2>
  <pre id="requestView">Chưa có.</pre>
  <h2>Báo cáo lớp kết quả</h2>
  <pre id="report">Chưa có.</pre>

<script>
"use strict";

const ENDPOINT = "https://catalog.example.test/graphql";
const OPERATION_NAME = "CourseCards";
const GQL_MEDIA = "application/graphql-response+json";
const COURSE_CARDS = [
  "query CourseCards($level: CourseLevel!, $first: Int!) {",
  "  courses(level: $level, first: $first) {",
  "    id",
  "    title",
  "    minutes",
  "    tagline",
  "  }",
  "}"
].join("\n");
const CASES = Object.freeze([
  "ok", "empty", "partial", "request-error", "data-null",
  "wrong-data", "bad-json", "wrong-media", "legacy-ok",
  "legacy-error", "legacy-http", "transport-error", "body-error"
]);
const CATALOG = Object.freeze([
  Object.freeze({ id: "dom-101", title: "DOM căn bản", minutes: 90,
    tagline: "Đọc và cập nhật cây tài liệu", level: "BEGINNER" }),
  Object.freeze({ id: "events-101", title: "Sự kiện trong trang", minutes: 75,
    tagline: "Tổ chức tương tác có chủ đích", level: "BEGINNER" }),
  Object.freeze({ id: "fetch-201", title: "Đọc dữ liệu với Fetch", minutes: 120,
    tagline: "Phân biệt metadata và body", level: "INTERMEDIATE" })
]);

class ClientFault extends Error {
  constructor(kind, meta = {}) {
    super(kind);
    this.name = "ClientFault";
    this.kind = kind;
    this.meta = Object.freeze({ ...meta });
  }
}
const record = value =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const owns = (object, key) =>
  Object.prototype.hasOwnProperty.call(object, key);

function normalizeVariables(raw) {
  if (!record(raw) ||
      Object.keys(raw).length !== 2 ||
      !owns(raw, "level") || !owns(raw, "first") ||
      !["BEGINNER", "INTERMEDIATE"].includes(raw.level) ||
      !Number.isInteger(raw.first) || raw.first < 1 || raw.first > 3) {
    throw new ClientFault("INPUT");
  }
  return Object.freeze({ level: raw.level, first: raw.first });
}

function makeRequest(raw) {
  const variables = normalizeVariables(raw);
  return new Request(ENDPOINT, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Accept": GQL_MEDIA + ", application/json;q=0.9"
    },
    credentials: "omit",
    cache: "no-store",
    redirect: "error",
    body: JSON.stringify({
      query: COURSE_CARDS,
      operationName: OPERATION_NAME,
      variables
    })
  });
}

function projectCourses(variables) {
  return CATALOG.filter(course => course.level === variables.level)
    .slice(0, variables.first)
    .map(({ id, title, minutes, tagline }) =>
      ({ id, title, minutes, tagline }));
}

function jsonResponse(value, status = 200, media = GQL_MEDIA) {
  return new Response(JSON.stringify(value), {
    status, headers: { "Content-Type": media + "; charset=utf-8" }
  });
}

function createOfflineTransport(caseId) {
  if (!CASES.includes(caseId)) throw new ClientFault("FIXTURE");
  return async function offlineTransport(request) {
    if (!(request instanceof Request) ||
        request.url !== ENDPOINT || request.method !== "POST" ||
        request.credentials !== "omit" ||
        request.headers.get("Content-Type") !== "application/json") {
      throw new ClientFault("FIXTURE_REQUEST");
    }
    const input = await request.json();
    // So khớp mẫu cố định, không parse/validate ngôn ngữ GraphQL.
    if (!record(input) || Object.keys(input).length !== 3 ||
        input.query !== COURSE_CARDS ||
        input.operationName !== OPERATION_NAME) {
      throw new ClientFault("FIXTURE_DOCUMENT");
    }
    const variables = normalizeVariables(input.variables);
    const courses = projectCourses(variables);

    switch (caseId) {
      case "transport-error":
        throw new TypeError("Fixture không cung cấp phản hồi");
      case "body-error":
        return new Response(new ReadableStream({
          start(controller) {
            controller.error(new Error("Nguồn byte tổng hợp dừng"));
          }
        }), { headers: { "Content-Type": GQL_MEDIA } });
      case "wrong-media":
        return new Response("<p>Dịch vụ mẫu chưa sẵn sàng</p>", {
          status: 503, headers: { "Content-Type": "text/html" }
        });
      case "bad-json":
        return new Response("{", { headers: { "Content-Type": GQL_MEDIA } });
      case "request-error":
        return jsonResponse({
          errors: [{ message: "Fixture: operation chưa thể bắt đầu" }]
        }, 422);
      case "legacy-error":
        return jsonResponse({
          errors: [{ message: "Fixture: request không thực thi" }]
        }, 200, "application/json");
      case "legacy-http":
        return jsonResponse({
          errors: [{ message: "Không diễn giải body này như GraphQL" }]
        }, 503, "application/json");
      case "data-null":
        return jsonResponse({
          data: null,
          errors: [{ message: "Fixture: danh mục chưa hoàn tất",
            path: ["courses"] }]
        }, 294);
      case "wrong-data":
        courses[0].minutes = "90";
        return jsonResponse({ data: { courses } });
      case "partial":
        courses[0].tagline = null;
        return jsonResponse({
          data: { courses },
          errors: [{ message: "Fixture: lời giới thiệu chưa có",
            path: ["courses", 0, "tagline"] }]
        }, 294);
      case "empty":
        return jsonResponse({ data: { courses: [] } });
      case "legacy-ok":
        return jsonResponse({ data: { courses } }, 200, "application/json");
      case "ok":
        return jsonResponse({ data: { courses } });
    }
    throw new ClientFault("FIXTURE");
  };
}

function decodeErrors(value) {
  if (!Array.isArray(value) || value.length < 1 || value.length > 4) {
    throw new ClientFault("ENVELOPE");
  }
  for (const error of value) {
    if (!record(error) || typeof error.message !== "string" ||
        error.message.length < 1 || error.message.length > 160) {
      throw new ClientFault("ENVELOPE");
    }
    if (owns(error, "path") &&
        (!Array.isArray(error.path) || error.path.length < 1 ||
         error.path.length > 5 ||
         !error.path.every(part =>
           (typeof part === "string" && part.length > 0 && part.length <= 40) ||
           (Number.isInteger(part) && part >= 0)))) {
      throw new ClientFault("ENVELOPE");
    }
  }
  // Giao diện chỉ nhận số lỗi, không in message hoặc extensions thô.
  return value.length;
}

function decodeCourses(data) {
  if (!record(data) || !Array.isArray(data.courses) ||
      data.courses.length > 3) throw new ClientFault("DATA");
  const ids = new Set();
  return Object.freeze(data.courses.map(course => {
    if (!record(course) ||
        typeof course.id !== "string" || course.id.length < 1 ||
        course.id.length > 30 || ids.has(course.id) ||
        typeof course.title !== "string" || course.title.trim().length < 1 ||
        course.title.length > 100 ||
        !Number.isInteger(course.minutes) ||
        course.minutes < 1 || course.minutes > 300 ||
        !(course.tagline === null ||
          (typeof course.tagline === "string" &&
           course.tagline.length <= 120))) {
      throw new ClientFault("DATA");
    }
    ids.add(course.id);
    return Object.freeze({
      id: course.id, title: course.title,
      minutes: course.minutes, tagline: course.tagline
    });
  }));
}

async function discardBody(response) {
  if (response.body && !response.body.locked) {
    try { await response.body.cancel(); } catch { /* Không che lỗi chính. */ }
  }
}

async function readGraphQL(response) {
  if (!(response instanceof Response)) throw new ClientFault("TRANSPORT_RESULT");
  const status = response.status;
  const media = (response.headers.get("Content-Type") || "")
    .split(";", 1)[0].trim().toLowerCase();
  if (![GQL_MEDIA, "application/json"].includes(media)) {
    await discardBody(response);
    throw new ClientFault("MEDIA", { status });
  }
  if (media === "application/json" && !response.ok) {
    await discardBody(response);
    throw new ClientFault("HTTP", { status });
  }

  let text;
  try { text = await response.text(); }
  catch { throw new ClientFault("BODY", { status }); }
  let result;
  try { result = JSON.parse(text); }
  catch { throw new ClientFault("JSON", { status }); }
  if (!record(result)) throw new ClientFault("ENVELOPE", { status });
  const hasData = owns(result, "data");
  const hasErrors = owns(result, "errors");
  const errorCount = hasErrors ? decodeErrors(result.errors) : 0;
  if (!hasData && !hasErrors) throw new ClientFault("ENVELOPE", { status });
  const base = { status, media, errorCount };

  if (!hasData) {
    return Object.freeze({ ...base, kind: "request-error", courses: [] });
  }
  if (result.data === null) {
    if (!hasErrors) throw new ClientFault("ENVELOPE", { status });
    return Object.freeze({ ...base, kind: "execution-error", courses: [] });
  }
  // Hợp đồng HTTP không cho data khác null đi cùng non-2xx.
  if (!response.ok) throw new ClientFault("PROTOCOL", { status });
  const courses = decodeCourses(result.data);
  return Object.freeze({
    ...base,
    kind: hasErrors ? "partial" : (courses.length ? "success" : "empty"),
    courses
  });
}

function createClient(transport) {
  if (typeof transport !== "function") throw new ClientFault("TRANSPORT");
  return Object.freeze({
    async courseCards(raw) {
      const request = makeRequest(raw);
      let response;
      try { response = await transport(request); }
      catch (error) {
        if (error instanceof ClientFault) throw error;
        throw new ClientFault("TRANSPORT");
      }
      return readGraphQL(response);
    }
  });
}

async function runChecks() {
  let passed = 0;
  const check = (condition, label) => {
    if (!condition) throw new Error("Tự kiểm không đạt: " + label);
    passed++;
  };
  const values = { level: "BEGINNER", first: 2 };
  const request = makeRequest(values);
  check(request.method === "POST", "POST");
  check(request.credentials === "omit", "omit");
  check(request.headers.get("Content-Type") === "application/json", "request media");
  const envelope = await request.json();
  check(envelope.operationName === OPERATION_NAME, "operationName");
  check(envelope.query === COURSE_CARDS, "document");
  check(envelope.variables.first === 2, "number");
  check(!owns(envelope.variables, "$first"), "variable key");
  for (const raw of [
    { level: "BEGINNER", first: "2" },
    { level: "BEGINNER", first: 0 },
    { level: "BEGINNER", first: 4 },
    { level: "OTHER", first: 2 },
    { level: "BEGINNER" }
  ]) {
    let kind;
    try { makeRequest(raw); } catch (error) { kind = error.kind; }
    check(kind === "INPUT", "input");
  }
  const expected = {
    ok: "success", empty: "empty", partial: "partial",
    "request-error": "request-error", "data-null": "execution-error",
    "wrong-data": "DATA", "bad-json": "JSON", "wrong-media": "MEDIA",
    "legacy-ok": "success", "legacy-error": "request-error",
    "legacy-http": "HTTP", "transport-error": "TRANSPORT", "body-error": "BODY"
  };
  for (const caseId of CASES) {
    let kind;
    try {
      const result = await createClient(createOfflineTransport(caseId))
        .courseCards(values);
      kind = result.kind;
      check(result.status >= 200, "metadata " + caseId);
    } catch (error) {
      if (!(error instanceof ClientFault)) throw error;
      kind = error.kind;
    }
    check(kind === expected[caseId], "case " + caseId);
  }
  const partial = await createClient(createOfflineTransport("partial"))
    .courseCards(values);
  check(partial.courses[0].tagline === null, "nullable tagline");
  check(partial.errorCount === 1, "error count");
  const intermediate = await createClient(createOfflineTransport("ok"))
    .courseCards({ level: "INTERMEDIATE", first: 3 });
  check(intermediate.courses.length === 1, "filter");
  check(intermediate.courses[0].id === "fetch-201", "projection");
  return { passed };
}

const form = document.querySelector("#form");
const level = document.querySelector("#level");
const first = document.querySelector("#first");
const fixture = document.querySelector("#fixture");
const run = document.querySelector("#run");
const test = document.querySelector("#test");
const notice = document.querySelector("#notice");
const list = document.querySelector("#list");
const requestView = document.querySelector("#requestView");
const report = document.querySelector("#report");
let busy = false;

const labels = Object.freeze({
  success: "Danh mục đầy đủ.",
  empty: "Danh mục hợp lệ, không có mục trong ca này.",
  partial: "Dữ liệu không đầy đủ: vẫn hiển thị các trường đã kiểm tra.",
  "request-error": "Operation chưa được thực thi; không phải danh sách rỗng.",
  "execution-error": "Thực thi không có dữ liệu sử dụng được.",
  INPUT: "Biến không đúng hợp đồng.",
  DATA: "Dữ liệu danh mục không đúng hợp đồng.",
  JSON: "Body không phải JSON hợp lệ.",
  BODY: "Chưa đọc xong body.",
  MEDIA: "Kiểu nội dung ngoài hợp đồng.",
  HTTP: "HTTP không thành công; không diễn giải body tương thích cũ.",
  TRANSPORT: "Transport mô phỏng không cung cấp Response.",
  PROTOCOL: "Status và dữ liệu không khớp hợp đồng.",
  ENVELOPE: "Envelope kết quả không hợp lệ."
});

function lock(value) {
  for (const control of [level, first, fixture, run, test]) {
    control.disabled = value;
  }
  form.setAttribute("aria-busy", String(value));
}
function render(result) {
  list.replaceChildren();
  for (const course of result.courses) {
    const li = document.createElement("li");
    li.textContent = course.title + " — " + course.minutes + " phút. " +
      (course.tagline === null ? "Chưa có lời giới thiệu." : course.tagline);
    list.append(li);
  }
  notice.textContent = labels[result.kind];
  report.textContent = JSON.stringify({
    kind: result.kind, status: result.status, media: result.media,
    errorCount: result.errorCount, count: result.courses.length
  }, null, 2);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  busy = true;
  lock(true);
  list.replaceChildren();
  notice.textContent = "Đang đọc fixture ngoại tuyến…";
  report.textContent = "Chưa có kết quả lượt này.";
  requestView.textContent = "Chưa dựng envelope.";
  try {
    const variables = normalizeVariables({
      level: level.value, first: Number(first.value)
    });
    // Bản hiển thị và request dùng cùng hằng và snapshot biến.
    requestView.textContent = JSON.stringify({
      query: COURSE_CARDS, operationName: OPERATION_NAME, variables
    }, null, 2);
    const result = await createClient(createOfflineTransport(fixture.value))
      .courseCards(variables);
    render(result);
  } catch (error) {
    const kind = error instanceof ClientFault ? error.kind : "UNEXPECTED";
    notice.textContent = labels[kind] || "Ca chưa hoàn tất; không hiển thị dữ liệu.";
    report.textContent = JSON.stringify({
      kind,
      ...(error instanceof ClientFault ? error.meta : {})
    }, null, 2);
  } finally {
    busy = false;
    lock(false);
  }
});

test.addEventListener("click", async () => {
  if (busy) return;
  busy = true;
  lock(true);
  list.replaceChildren();
  requestView.textContent = "Tự kiểm dùng nhiều request tổng hợp trong bộ nhớ.";
  notice.textContent = "Đang tự kiểm mô hình, không kiểm thử mạng hay server.";
  try {
    report.textContent = JSON.stringify(await runChecks(), null, 2);
    notice.textContent = "Tự kiểm mô hình hoàn tất; chưa phải kiểm thử trình duyệt.";
  } catch {
    report.textContent = "Tự kiểm mô hình chưa đạt; kiểm tra lại bản chép.";
    notice.textContent = "Tự kiểm chưa hoàn tất.";
  } finally {
    busy = false;
    lock(false);
  }
});
</script>
</body>
</html>
```

### 5.3. Lần theo một lượt thành công

Chọn `BEGINNER`, `2`, `ok`:

1. Handler chụp biến thành giá trị số/enum đã kiểm tra.
2. `makeRequest` tạo JSON có đúng ba khóa giao thức.
3. Transport đọc request body một lần, nhận đúng tài liệu mẫu và chiếu hai khóa học.
4. `readGraphQL` đọc media type rồi body một lần.
5. `decodeCourses` tạo các bản ghi mới chỉ gồm dữ liệu màn hình dùng.
6. DOM nhận “DOM căn bản — 90 phút” và “Sự kiện trong trang — 75 phút”.
7. `finally` mở lại điều khiển.

Không có bước phân tích GraphQL hay resolver thật. Hàm `projectCourses` chỉ là logic trả fixture được lập trình sẵn, không phải một GraphQL engine thu nhỏ.

### 5.4. Vì sao không cho message lỗi đi thẳng tới giao diện?

Fixture có message để biểu diễn hình dạng GraphQL error. Client chỉ trả `errorCount` và nhãn đã định nghĩa. Nó không ghi toàn bộ body, stack, `extensions` hay variables vào một log dùng chung.

Trong demo, request view chỉ chứa lựa chọn danh mục công khai. Đừng sao chép nguyên cách hiện toàn bộ variables sang một màn hình có dữ liệu riêng tư. Quyết định ghi log cần dựa vào dữ liệu thực tế và người được xem, không dựa vào việc envelope có tên operation rõ.

### 5.5. Bốn ranh giới cố ý tách

**Dựng yêu cầu với thực thi yêu cầu.** Constructor chạy được chỉ xác nhận những quy tắc constructor áp dụng; không xác nhận endpoint tồn tại, CORS cho phép hay service hiểu query. Trong lab không có yêu cầu mạng nào để đưa ra các kết luận đó. [WHATWG Fetch: Request, Response và Body](https://fetch.spec.whatwg.org/#fetch-api)

**Transport với GraphQL result.** `TypeError` của fixture vận chuyển được đổi thành `TRANSPORT`. Nó không được gọi là “mất Internet” hay “GraphQL validation failed”. Ca `request-error` có Response và một envelope, thuộc đường khác.

**Cú pháp với dữ liệu dùng được.** `JSON.parse` thành công chưa bảo đảm `data.courses` hợp lệ. `decodeCourses` kiểm tra trường màn hình dùng; server thật cũng có trách nhiệm của nó, không được thay bằng kiểm tra client.

**Dữ liệu thành công với một phần dữ liệu.** `partial` giữ `errorCount`, status và cảnh báo. Nó không chạy qua nhánh success thông thường chỉ vì danh sách khác rỗng.

## 6. Kiểm tra theo hành trình, không chỉ theo một response

Thực hiện trên bản sao HTML của chính bạn:

| Bước | Thao tác | Điều phải nhìn thấy |
| --- | --- | --- |
| 1 | BEGINNER/2/ok | Hai khóa học, `success` |
| 2 | Giữ biến, đổi partial | Vẫn hai khóa học; dòng đầu thiếu tagline; `partial`, errorCount 1 |
| 3 | Đổi request-error | Danh sách cũ bị xóa; `request-error`, status 422 |
| 4 | Đổi empty | `empty`, không đồng nhất với bước 3 |
| 5 | Đổi bad-json | Lớp `JSON`, không phải `TRANSPORT` |
| 6 | Đổi legacy-http | `HTTP`, status 503; không in message trong body |
| 7 | Đổi INTERMEDIATE/3/ok | Một khóa học Fetch 120 phút |
| 8 | Chạy tự kiểm | Số điều kiện đã đạt; các nút được mở lại |

Trong lúc xử lý, khóa điều khiển và cờ `busy` giữ một lượt có quyền cập nhật UI. Đây là chiến lược tuần tự hóa của demo, không phải cơ chế “kết quả mới nhất thắng” cho nhiều yêu cầu thật chạy đồng thời.

Với bản mã nguyên gốc, nút tự kiểm trả `passed: 36`. Đây là số điều kiện của hàm `runChecks`, không phải số lần kiểm thử trình duyệt.

Nút tự kiểm chạy các hàm core, không click toàn bộ giao diện tự động. Mỗi lần cần body mới đều tạo request/response mới. Nó không gọi `request.json()` hai lần trên cùng request rồi kỳ vọng cả hai đều thành công.

## 7. Cách tổ chức khi dùng tư duy này trong ứng dụng

Có thể tách mã thành các trách nhiệm sau mà không đổi hợp đồng:

| Trách nhiệm | Nhận | Trả |
| --- | --- | --- |
| Tài liệu operation | Không có dữ liệu của lượt | Hằng tài liệu và tên operation |
| Chuẩn hóa input | Giá trị từ giao diện | Snapshot biến hoặc INPUT |
| Dựng request | Snapshot đã kiểm tra | Request mới |
| Transport | Request | Promise của Response |
| Đọc envelope | Response | Kết quả đã phân loại hoặc lỗi lớp đọc |
| Kiểm tra domain | data | Khóa học mà màn hình sử dụng |
| Render | Kết quả đã kiểm tra | DOM và thông báo trạng thái |

Không nhất thiết tạo bảy tệp cho bài nhỏ. Ranh giới được chứng minh bằng đầu vào/đầu ra và test, không bởi số thư mục.

Khi một ứng dụng thật được phép nối API, transport có thể là một lớp quanh Fetch của nền tảng. Trước bước ấy còn phải chốt URL, quyền, giới hạn thời gian/body, hủy, chính sách HTTP, tương thích máy chủ và kiểm thử trình duyệt. Demo không nối sẵn để tránh biến bài học thành thao tác lên một dịch vụ thật.

### Những phần demo chưa triển khai

- Không parser/validator GraphQL và không resolver/server.
- Không thay transport bằng mạng, không credential, không retry.
- Không hủy hay timeout cho toàn bộ body.
- Không đo hoặc giới hạn byte trước `response.text()`; fixture nhỏ hữu hạn không đại diện luồng lớn.
- Không phân trang, cache GraphQL, normalized cache hay cập nhật mutation.
- Không nhận multipart, incremental delivery hoặc subscription.
- Không chứng minh focus/Tab/live-region bằng bộ đọc màn hình.

Các giới hạn này không phủ nhận giá trị của mô hình. Chúng xác định chính xác điều cần bổ sung trước khi áp dụng vào sản phẩm.

## Lỗi thường gặp và cách sửa

### 1. Chọn operation bằng tên field

**Biểu hiện:** envelope ghi `operationName: "courses"` trong khi tài liệu khai báo `CourseCards`.

**Nguyên nhân:** nhầm điểm vào dữ liệu với tên operation.

**Cách sửa:** đối chiếu với phần khai báo ngay sau từ khóa `query`; test riêng tên operation và tài liệu trước transport.

### 2. Mã hóa variables hai lần

**Biểu hiện:** sau khi đọc request JSON, `typeof input.variables` là `"string"`.

**Nguyên nhân:** gọi stringify cho variables rồi lại stringify envelope.

**Cách sửa:** giữ variables là object; chỉ serialize toàn envelope tại ranh giới HTTP. Đọc lại request tổng hợp trong test để kiểm tra kiểu, không chỉ so chuỗi trên màn hình.

### 3. Lấy HTTP 200 làm kết luận cuối

**Biểu hiện:** `legacy-error` hiện thông báo thành công.

**Nguyên nhân:** bỏ qua khóa `data`, `errors` và hợp đồng danh mục.

**Cách sửa:** phân loại envelope sau HTTP/media/body; không biến lỗi request thành mảng rỗng.

### 4. Throw non-2xx trước khi nhìn media type

**Biểu hiện:** `request-error` chỉ còn nhãn HTTP, mất phân loại GraphQL.

**Nguyên nhân:** dùng một reader JSON chung không biết hợp đồng GraphQL-over-HTTP.

**Cách sửa:** có nhánh rõ cho `application/graphql-response+json`. Vẫn giữ status, nhưng diễn giải body theo media type và kiểm tra cấu trúc.

### 5. Hiện partial như full success

**Biểu hiện:** người đọc không biết một trường chưa hoàn tất.

**Nguyên nhân:** bỏ `errors` sau khi lấy được data.

**Cách sửa:** giữ nhãn partial/cảnh báo; kiểm tra các trường sẽ hiển thị. Nếu màn hình yêu cầu đầy đủ, chọn chính sách từ chối rõ ràng thay vì lặng lẽ bỏ lỗi.

### 6. Đặt lỗi parse JSON chung tên với lỗi cú pháp GraphQL

**Biểu hiện:** ca `bad-json` bị gọi là “query sai cú pháp”.

**Nguyên nhân:** cả hai có chữ parse nhưng ở hai đầu khác nhau.

**Cách sửa:** JSON body sai thuộc reader client; GraphQL document sai thuộc xử lý operation phía dịch vụ. Fixture `bad-json` không chạy parser GraphQL nào.

### 7. Chép schema types thành niềm tin runtime

**Biểu hiện:** `wrong-data` hiện “90 phút” dù API gửi chuỗi.

**Nguyên nhân:** coi việc biết schema là bằng chứng mọi byte nhận được đúng schema.

**Cách sửa:** xác nhận dữ liệu tại ranh giới; không ép kiểu tùy tiện để làm test xanh.

### 8. Tự kiểm mô hình rồi báo đã tích hợp server

**Biểu hiện:** báo “CORS/GraphQL server đạt” chỉ vì runChecks hoàn tất.

**Nguyên nhân:** đánh đồng fixture với môi trường thực.

**Cách sửa:** báo đúng lớp constructor/body/model; để native browser, HTTP và GraphQL execution là chưa kiểm thử khi chưa thực hiện.

## Bài thực hành

Mỗi bài bắt đầu từ một bản HTML gốc. Không cộng dồn thay đổi, không đổi đích, không thêm transport mạng hay query tùy ý.

### Bài 1. Đọc envelope trước khi chạy

Với BEGINNER/2, viết ra:

1. Tên ba khóa cấp cao.
2. Kiểu của `variables` và `variables.first` sau khi request body được parse.
3. Giá trị nào chọn operation, giá trị nào chọn field.
4. Lý do `$first` không xuất hiện trong tên khóa variables.

Sau đó thêm một kiểm tra vào `runChecks` để xác nhận variables có đúng hai khóa `level` và `first`.

### Bài 2. Bảo vệ kiểu biến

Gọi `makeRequest` với năm giá trị dưới trong cùng scope script:

- `{ level: "BEGINNER", first: 3 }`
- `{ level: "BEGINNER", first: 1.5 }`
- `{ level: "BEGINNER", first: null }`
- `{ level: "INTERMEDIATE", first: 1 }`
- `{ level: "INTERMEDIATE", first: 1, note: "thêm" }`

Lập bảng chấp nhận/từ chối theo **hợp đồng local**. Với giá trị hợp lệ, đọc envelope của Request mới và chứng minh `first` vẫn là số. Không khẳng định mọi quy tắc chặt hơn ở client đều là quy tắc bắt buộc của GraphQL.

### Bài 3. Chính sách màn hình nghiêm ngặt

Màn hình mới không chấp nhận dữ liệu cùng `errors`. Không sửa fixture. Sau khi `decodeCourses` thành công, trả kết quả `blocked-partial` với courses rỗng khi có errors; thêm nhãn UI tương ứng.

Dự đoán `ok`, `partial`, `request-error` và `data-null`. Sửa kỳ vọng trong bộ tự kiểm cho nhánh partial, không đổi mọi lỗi thành chung một loại.

### Bài 4. Cùng data, khác metadata

Tạo hai `Response` tổng hợp mới từ cùng `{ data: { courses: [] } }`:

1. HTTP 200, media GraphQL.
2. HTTP 503, media GraphQL.

Đưa qua `readGraphQL`. Giải thích vì sao ca đầu empty còn ca sau PROTOCOL, dù JSON đều parse được. Tạo thêm một Response HTTP 503/media application/json; dự đoán lớp lỗi của nó trước khi chạy.

### Bài 5. Bằng chứng tối thiểu cho một lần thay đổi

Bạn sửa nhãn partial cho rõ hơn, không đổi core. Thiết kế phiếu thử gồm:

- Một ca full success.
- Một ca partial.
- Một ca request error.
- Một ca parse body lỗi.
- Một lần phục hồi từ lỗi sang success.
- Các mục còn chưa thử trên browser/keyboard/AT.

Ghi đầu vào, kết quả mong đợi, kết quả quan sát và lớp môi trường. Không điền PASS vào một thao tác chưa chạy.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Các khóa là `query`, `operationName`, `variables`. Variables là object, first là number. `CourseCards` chọn operation; `courses` là field trong selection. Ký hiệu `$` thuộc tham chiếu biến trong tài liệu, không thuộc tên khóa dữ liệu JSON.

Thêm sau chỗ đọc `envelope` trong `runChecks`:

```javascript
check(
  Object.keys(envelope.variables).sort().join(",") === "first,level",
  "two variable keys"
);
```

Đây là test hợp đồng fixture đang dùng, không phải validator mọi GraphQL request.

### Bài 2

Ca 1 và 4 hợp lệ. Ca 2, 3, 5 là INPUT. Khóa thừa bị từ chối vì quy tắc local trong normalizeVariables, không phải một phát biểu về mọi server GraphQL.

Đoạn đối chiếu độc lập, đặt cùng script nơi có `makeRequest`:

```javascript
async function checkVariableExamples() {
  const examples = [
    [{ level: "BEGINNER", first: 3 }, true],
    [{ level: "BEGINNER", first: 1.5 }, false],
    [{ level: "BEGINNER", first: null }, false],
    [{ level: "INTERMEDIATE", first: 1 }, true],
    [{ level: "INTERMEDIATE", first: 1, note: "thêm" }, false]
  ];
  for (const [value, accepted] of examples) {
    let request;
    try { request = makeRequest(value); }
    catch (error) {
      if (accepted || error.kind !== "INPUT") throw error;
      continue;
    }
    if (!accepted) throw new Error("Đáng lẽ phải từ chối");
    const envelope = await request.json();
    if (typeof envelope.variables.first !== "number") {
      throw new Error("first không còn là số");
    }
  }
  return "5 ca biến đúng kỳ vọng";
}
```

### Bài 3

Trong `readGraphQL`, ngay sau `const courses = decodeCourses(result.data);`:

```javascript
if (hasErrors) {
  return Object.freeze({
    ...base, kind: "blocked-partial", courses: []
  });
}
```

Thêm `"blocked-partial": "Có dữ liệu không đầy đủ; màn hình này yêu cầu đầy đủ."` vào `labels`. Trong `expected` đổi `partial: "partial"` thành `partial: "blocked-partial"`.

Hai dòng kiểm tra riêng biến `partial` ở cuối `runChecks` cũng phải đổi, vì chính sách đã thay:

```javascript
check(partial.kind === "blocked-partial", "strict partial");
check(partial.courses.length === 0 && partial.errorCount === 1,
  "strict partial has warning without rows");
```

`ok` vẫn success. `request-error` và `data-null` đi qua các nhánh trước, không bị gộp vào blocked-partial. Không bỏ kiểm tra data chỉ để nhận mọi envelope có errors.

### Bài 4

Dùng Response mới cho từng lần đọc:

```javascript
async function checkMetadataExamples() {
  const payload = { data: { courses: [] } };
  const empty = await readGraphQL(jsonResponse(payload, 200));
  const observations = [empty.kind];
  for (const [status, media] of [
    [503, GQL_MEDIA],
    [503, "application/json"]
  ]) {
    try {
      await readGraphQL(jsonResponse(payload, status, media));
      observations.push("unexpected-success");
    } catch (error) {
      observations.push(error.kind);
    }
  }
  if (observations.join(",") !== "empty,PROTOCOL,HTTP") {
    throw new Error("Metadata không được xử lý như dự đoán");
  }
  return observations;
}
```

GraphQL media cho phép client phân tích body non-2xx, không cấp quyền bỏ qua mâu thuẫn hợp đồng. Nhánh legacy non-2xx không diễn giải GraphQL body, nên dừng ở HTTP trước.

### Bài 5

Bắt đầu bằng phiếu chưa chạy; không chép kết quả mong đợi sang cột quan sát:

| Đầu vào / hành trình | Kết quả mong đợi | Quan sát trước khi chạy | Lớp cần ghi |
| --- | --- | --- | --- |
| BEGINNER/2/ok | success, hai mục đúng 90/75 phút | NOT_TESTED | Model hoặc browser thực tế đã dùng |
| BEGINNER/2/partial | partial, hai mục, errorCount 1; tagline đầu có nhãn thiếu | NOT_TESTED | Như trên |
| BEGINNER/2/request-error | request-error, status 422, danh sách rỗng | NOT_TESTED | Như trên |
| BEGINNER/2/bad-json | JSON; không còn danh sách cũ | NOT_TESTED | Như trên |
| Sau bad-json, chạy ok | success với hai mục; điều khiển mở lại | NOT_TESTED | Như trên |
| Tab, focus và thông báo AT | Ghi trình duyệt/công cụ, kết quả riêng | NOT_TESTED | Native browser và AT |


Một phiếu có thể dùng BEGINNER/2 với ok, partial, request-error, bad-json rồi ok. Ghi nhãn/result thực tế của từng bước. Sau lỗi, danh sách cũ phải được xóa; sau ok cuối phải có hai mục và điều khiển dùng lại được.

Nếu bạn chỉ chạy bằng hàm hoặc harness DOM giả, ghi đúng như vậy. Các mục Tab/focus/live-region cần thao tác với trình duyệt và công nghệ hỗ trợ thật. Một tệp có `role="status"` chưa phải kết quả nghiệm thu khả năng tiếp cận.

</details>


## Câu hỏi tự kiểm tra

1. Nếu tài liệu chỉ có CourseCards, operationName có đặt tên lại courses trong phản hồi không? Vì sao?
2. Vì sao Request constructor chấp nhận body chưa chứng minh variables phù hợp schema GraphQL?
3. Response media GraphQL có HTTP non-2xx có nên bị bỏ body ngay như nhánh JSON tương thích cũ không?
4. Thiếu khóa data và có data null khác nhau ở đường phân loại nào? Vì sao cả hai không phải empty?
5. Tại sao reader không dùng riêng response.ok để quyết định có hiện cảnh báo partial?
6. Giữ tài liệu cố định và chỉ đổi variables đã đủ để gọi fixture so khớp chuỗi là GraphQL validator chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Không. CourseCards chọn operation; courses là field được lựa chọn. Đặt tên operation không sửa khóa dữ liệu trả về.
2. Constructor xử lý mô tả HTTP/body, không chạy coercion hay validation theo schema. Demo kiểm tra hợp đồng local riêng; dịch vụ thật vẫn phải thực thi phần của nó.
3. Không bỏ chỉ vì non-2xx. Reader chọn đường theo media type, giữ status rồi kiểm tra body/envelope. Header GraphQL không biến mọi nội dung thành dữ liệu hợp lệ.
4. Thiếu data cùng errors đi thành request-error; data null cùng errors đi thành execution-error. Empty là danh sách đã kiểm tra hợp lệ nhưng không có mục, không phải cách che lỗi.
5. partial và success đều có thể ở lớp 2xx. Cần xét errors cùng data đã kiểm tra để giữ cảnh báo; data sai kiểu vẫn dừng ở DATA.
6. Chưa. Fixture chỉ nhận một chuỗi hằng và tập biến hữu hạn; không phân tích ngữ pháp, validate hay chạy resolver. Test của nó không chứng minh GraphQL execution đã đạt.

</details>

## Checklist trước khi xuất bản

- [ ] Tài liệu và operationName cùng chọn CourseCards; không chọn operation bằng tên field.
- [ ] query là chuỗi, variables là object level/first, first vẫn là số sau parse.
- [ ] Giới hạn first 1–3, enum và khóa thừa được ghi rõ là hợp đồng local.
- [ ] Request chỉ dựng từ endpoint cố định, credentials omit; không có Fetch mạng.
- [ ] Content-Type mô tả JSON gửi; Accept khớp hai media type reader nhận.
- [ ] Metadata được xét trước body; mỗi lần cần đọc mới dùng Request/Response mới.
- [ ] JSON tương thích cũ non-2xx dừng ở HTTP, không coi body trung gian là GraphQL.
- [ ] success, empty, partial, request-error, execution-error có đầu ra khác nhau.
- [ ] Dữ liệu được kiểm tra trước render; tagline null dùng nhãn chứ không bịa nội dung.
- [ ] UI giữ cảnh báo/errorCount, không in message/extensions thô hoặc variables riêng tư.
- [ ] Lỗi không giữ danh sách cũ; sau lỗi điều khiển mở lại và lần ok tiếp theo hoạt động.
- [ ] Phiếu thử ghi đúng lớp model/constructor/UI shim; browser/HTTP/engine chưa chạy vẫn NOT_TESTED.

## Chốt lại hợp đồng trước khi nối API

Bài học không nằm ở việc thay URL bằng một endpoint “đang chạy”. Nó nằm ở chuỗi quyết định có thể kiểm tra:

**tài liệu cố định → tên operation khớp → biến đúng kiểu → JSON envelope → Request → transport → media/HTTP → body → GraphQL result → dữ liệu màn hình → DOM có trạng thái đúng.**

Mỗi mũi tên có đầu vào, đầu ra và lỗi riêng. Khi dùng hợp đồng ấy, bạn không phải gọi mọi lỗi là mất mạng, mọi HTTP 200 là thành công hay mọi mảng rỗng là kết quả tìm kiếm rỗng.

## Tài liệu tham khảo

Các nguồn để tra ngữ nghĩa, không phải bằng chứng demo đã chạy trên server:

- [GraphQL September 2026](https://spec.graphql.org/September2026/): operation, biến, quá trình thực thi và hình dạng kết quả.
- [GraphQL over HTTP September 2026](https://http-spec.graphql.org/September2026/): request JSON, media type và mã HTTP.
- [GraphQL Learn: Queries](https://graphql.org/learn/queries/): cách đọc tên operation và biến.
- [GraphQL Learn: Response](https://graphql.org/learn/response/): phân biệt dữ liệu, lỗi request và lỗi thực thi.
- [WHATWG Fetch](https://fetch.spec.whatwg.org/#fetch-api): constructor, body reader và ranh giới API trình duyệt.
