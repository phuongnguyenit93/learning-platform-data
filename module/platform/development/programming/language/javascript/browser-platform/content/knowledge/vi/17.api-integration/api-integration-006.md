# Xử lý data trả về một phần cùng errors và phân biệt lỗi GraphQL với lỗi HTTP

> **Trọng tâm bài học:** Tách kết luận HTTP, hình dạng kết quả GraphQL và chính sách dùng dữ liệu một phần trước khi dựng giao diện. **Nguyên tắc cốt lõi:** Giữ nguyên phần đã kiểm tra cùng cảnh báo đúng vị trí, nhưng không dùng mã thành công, giá trị null hoặc câu lỗi thô để thay thế hợp đồng của màn hình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách lỗi vận chuyển, HTTP, đọc body, cú pháp JSON, envelope GraphQL và hợp đồng dữ liệu của màn hình.
- Phân biệt không có thuộc tính `data` với `data: null`; không dùng phép kiểm tra truthy để gộp hai trường hợp.
- Giữ dữ liệu còn dùng được khi một trường phụ lỗi, đồng thời gắn cảnh báo thay vì báo thành công đầy đủ.
- Giữ đúng vị trí của phần tử bị null để không gán sai cảnh báo cho khóa học khác.
- Đọc phản hồi GraphQL được nhận diện đúng media type ngay cả khi `ok` là false, nhưng không tin mọi JSON lỗi HTTP là GraphQL.
- Chỉ đưa thông tin đã chuẩn hóa ra giao diện; không xuất nguyên `message`, `extensions` hay body lỗi.


Một trang danh mục có thể nhận được HTTP 200, đọc JSON thành công, nhưng chỉ có tên và thời lượng của một số khóa học. Nếu trang chỉ kiểm tra `response.ok`, nó có thể báo “Đã tải đầy đủ”. Nếu trang cứ thấy `errors` là bỏ toàn bộ `data`, những tên khóa học vẫn dùng được lại biến mất.

Bài này tổ chức một bộ đọc có hai kết luận riêng: **đã quan sát được gì ở HTTP/GraphQL** và **giao diện được phép dùng phần nào**. Phòng thực hành là một tệp HTML chỉ đọc dữ liệu nhúng. Nó không kết nối đến dịch vụ GraphQL thật, không chứa tài khoản và không chạy một GraphQL engine.


Cần biết `async/await`, `Request`/`Response`, đọc body một lần, DOM cơ bản và hình dạng một truy vấn GraphQL. Không cần thư viện hoặc máy chủ.

## 1. Không ép mọi kết quả vào một cờ thành công

Trong ứng dụng của bài, một lượt đọc đi qua các ranh giới sau:

| Ranh giới | Câu hỏi tại ranh giới | Dữ kiện cần giữ |
|---|---|---|
| Vận chuyển | Có nhận được đối tượng phản hồi không? | Chưa có status khi adapter bị từ chối |
| HTTP | Mã phản hồi và kiểu nội dung là gì? | `status`, `ok`, media type đã chuẩn hóa |
| Body | Có đọc xong nội dung không? | Lỗi đọc không bị đổi tên thành lỗi cú pháp |
| JSON | Chuỗi có phân tích thành giá trị được không? | Chưa có kết luận về GraphQL |
| Envelope | Có `data`, `errors` đúng dạng cơ bản không? | `hasData`, số lỗi, dạng kết quả |
| Màn hình | Dữ liệu có khớp lựa chọn và quy tắc hiển thị không? | Danh mục, vị trí trống, nhãn trường phụ |
| Trình bày | Người dùng được biết điều gì? | Kết quả đầy đủ, một phần, rỗng hoặc chưa dùng được |

Đây là cách chia trách nhiệm của bài, không phải một danh sách lớp lỗi bắt buộc của mọi client GraphQL.

### Sơ đồ quyết định của bộ đọc

Sơ đồ mô tả consumer đóng của phòng thực hành, không phải thuật toán thực thi GraphQL. Mỗi điểm dừng giữ stage riêng; nhánh partial không bỏ cảnh báo để giả làm success.

```mermaid
flowchart TD
  A["Gọi adapter fixture cố định"] --> B{"Nhận Response?"}
  B -->|Không| C["transport-error; chưa có status"]
  B -->|Có| D{"Type và media cho phép đọc?"}
  D -->|Không| E["Dừng ở HTTP hoặc media"]
  D -->|Có| F{"Đọc text trong giới hạn lab?"}
  F -->|Không| G["Dừng ở body"]
  F -->|Có| H{"JSON và envelope đúng hình dạng?"}
  H -->|Không| I["Dừng ở json hoặc envelope"]
  H -->|Có| J{"Có own data?"}
  J -->|Không| K["graphql-error; request-error"]
  J -->|Có| L{"Data khác null và HTTP non-2xx?"}
  L -->|Có| M["protocol-error; http-contract"]
  L -->|Không| N{"Data khớp schema màn hình?"}
  N -->|Không| O["protocol-error; schema"]
  N -->|Có| P{"Có panel dùng được?"}
  P -->|Không| Q["graphql-error hoặc no-data theo errors"]
  P -->|Có| R{"Có errors?"}
  R -->|Có| S["partial; giữ vị trí và cảnh báo"]
  R -->|Không| T{"Danh sách rỗng?"}
  T -->|Có| U["empty; kết quả hợp lệ"]
  T -->|Không| V["success; dữ liệu đã kiểm tra"]
```


Một số tổ hợp cần giữ nguyên thay vì “sửa cho đẹp”:

- HTTP 294 có `ok === true` nhưng envelope vẫn có lỗi thực thi.
- HTTP 422 có `ok === false` nhưng body đúng media type vẫn cho biết một request error GraphQL.
- HTTP 503 với JSON thông thường có thể do một thành phần HTTP trả về; chưa đủ cơ sở gọi đó là GraphQL.
- HTTP 200 với dữ liệu sai kiểu là vi phạm hợp đồng màn hình, không tự trở thành lỗi thực thi GraphQL.
- Một trường tùy chọn bằng null, không có lỗi, có thể là dữ liệu vắng hợp lệ.

`ok` chỉ phân loại mã trong khoảng 200–299. Nó không kiểm chứng kết quả nghiệp vụ hoặc envelope. Quy tắc nền nằm trong [WHATWG Fetch: statuses và Response.ok](https://fetch.spec.whatwg.org/#ok-status).

## 2. Đọc ba hình dạng envelope trước khi chọn chính sách giao diện

Theo [GraphQL September 2026, phần Response](https://spec.graphql.org/September2026/#sec-Response), kết quả có thực thi chứa `data`; request error trước thực thi không chứa `data` và có `errors`. Khi có lỗi thực thi, `data` có thể còn một phần hoặc bằng null. `errors`, khi hiện diện, là danh sách không rỗng. Mỗi lỗi có `message`; `path` dùng tên trong phản hồi, gồm cả alias và chỉ số danh sách.

### 2.1. Dữ liệu hợp lệ, không có lỗi

Trong ví dụ tự thiết kế dưới đây, `panel` là alias của `catalog`:

```graphql
query CatalogPanel {
  revision: catalogRevision
  panel: catalog {
    courses {
      id
      title
      minutes
      badge
    }
  }
}
```

Envelope thành công:

```json
{
  "data": {
    "revision": "r1",
    "panel": {
      "courses": [
        { "id": "dom-01", "title": "DOM căn bản", "minutes": 40, "badge": null }
      ]
    }
  }
}
```

Không có `errors`. `badge: null` không khiến ứng dụng tự phát minh ra lỗi. Chính sách của màn hình hiển thị “Chưa công bố” cho trường này.

### 2.2. Dữ liệu một phần và lỗi thực thi cùng tồn tại

```json
{
  "data": {
    "revision": "r1",
    "panel": {
      "courses": [
        { "id": "dom-01", "title": "DOM căn bản", "minutes": 40, "badge": "Mới" },
        { "id": "events-02", "title": "Sự kiện", "minutes": 35, "badge": null }
      ]
    }
  },
  "errors": [
    {
      "message": "Nhãn của khóa học hiện chưa có.",
      "path": ["panel", "courses", 1, "badge"]
    }
  ]
}
```

Chính sách danh mục cho phép giữ hai tiêu đề và thời lượng, ghi rõ kết quả một phần, đánh dấu mục thứ hai có cảnh báo. Nó không tự thay null bằng một phù hiệu đoán được.

Đây là chính sách phù hợp với **màn hình giới thiệu khóa học**. Không bê nguyên chính sách “còn gì hiện nấy” sang một màn hình mà thiếu trường quan trọng sẽ làm thay đổi quyết định của người dùng.

### 2.3. Không có data và data bằng null không cùng nghĩa

```json
{
  "errors": [
    { "message": "Thao tác không phù hợp hợp đồng của dịch vụ." }
  ]
}
```

Bộ đọc nhận diện đây là dạng request error. Nó không đoán lỗi validation cụ thể từ câu chữ trong `message`.

Còn:

```json
{
  "data": null,
  "errors": [
    { "message": "Không tạo được phiên bản danh mục.", "path": ["revision"] }
  ]
}
```

Ở đây khóa `data` có mặt nhưng không còn object dữ liệu để màn hình sử dụng. Bài nhận diện dạng kết quả thực thi có lỗi, rồi không dựng danh mục.

Phép kiểm tra phù hợp là `Object.hasOwn(envelope, "data")`. Phép kiểm tra `if (!envelope.data)` đánh mất sự khác biệt trước khi chương trình kịp chọn nhánh.

## 3. Giữ hợp đồng HTTP và phiên bản tài liệu rõ ràng

Bài đối chiếu **GraphQL September 2026** và **GraphQL over HTTP September 2026**, không áp dụng nhãn “chuẩn hiện hành” cho mọi triển khai đang tồn tại.

Trong [GraphQL over HTTP §5.4](https://http-spec.graphql.org/September2026/#sec-Status-Codes), client nên xử lý `application/graphql-response+json` không phụ thuộc status. Bản này quy định `data` khác null đi với 2xx, khuyên 294 cho `data` cùng `errors` và khuyên 422 cho validation/operation/variable coercion; lỗi parse tài liệu vẫn khuyên 400. Đây không phải mọi nơi đều dùng các mã đó. Chính ví dụ field-error ở §5.4.1 còn ghi 200; phần Conformance xác định ví dụ là non-normative. `SHOULD` là khuyến nghị có mức độ, không phải từ đồng nghĩa với `MUST`. Vì vậy demo chấp nhận cả 200 và 294 cho dữ liệu một phần; không coi 294 là dấu hiệu duy nhất.

Phần ghi chú [Partial success](https://http-spec.graphql.org/September2026/#sec-Partial-success) nêu 294 là mã tự đề xuất, chưa đăng ký IANA tại thời điểm bản tài liệu đó. Bài không yêu cầu bạn thay cấu hình dịch vụ hoặc hạ tầng.

**Hợp đồng client của phòng thực hành:**

1. Chấp nhận `application/graphql-response+json` để đọc envelope ở bất kỳ mã HTTP nào có body đọc được.
2. Chấp nhận `application/json` **chỉ với 2xx**, như nhánh tương thích được đặt tên rõ của demo.
3. JSON thường ở non-2xx dừng tại lớp HTTP; không tìm `errors` để đoán nguồn trả về.
4. JSON hay HTML sai loại ở 2xx không được biến thành “danh sách rỗng”.
5. Nếu envelope có `data` khác null nhưng HTTP không phải 2xx, bài vẫn phân tích được dạng GraphQL, nhưng giữ kết quả `protocol-error` và không công bố danh mục do tổ hợp trái hợp đồng.

Hợp đồng trên không phải bộ kiểm chứng đầy đủ mọi máy chủ GraphQL. Nhánh tương thích cũng không có nghĩa là bất kỳ `application/json` 200 nào đều đáng tin: JSON vẫn phải qua envelope và schema của màn hình.

## 4. Đặt ngân sách null và chính sách dùng dữ liệu ngay từ thiết kế

Schema mô tả dữ kiện của phòng thực hành:

```graphql
type Query {
  catalogRevision: String!
  catalog: Catalog
}

type Catalog {
  courses: [Course]!
}

type Course {
  id: ID!
  title: String!
  minutes: Int
  badge: String
}
```

Đây chỉ là hợp đồng để đọc các fixture đã cho. Tệp HTML không cài schema này và không thực thi resolver.

Các lựa chọn của màn hình:

| Tình trạng dữ liệu đã kiểm tra | Chính sách của demo |
|---|---|
| Danh sách có khóa học, không có errors | Hiển thị, nhãn kết quả `success` |
| Danh sách bằng `[]`, không có errors | Nhãn `empty`, không phải lỗi |
| `minutes` hoặc `badge` bằng null | Hiển thị “Chưa công bố”; tự nó không gây `partial` |
| Có errors và còn danh mục đúng hợp đồng | Nhãn `partial`; giữ cảnh báo cấp trang và vị trí liên quan |
| Một phần tử bằng null | Giữ một ô trống có nhãn; không dồn chỉ số |
| `panel` bằng null, không có errors | `no-data` do chính sách màn hình, không giả làm lỗi GraphQL |
| `panel` hoặc `data` null cùng errors | `graphql-error`, không dựng danh mục |
| Một mục có `minutes` là chuỗi | `protocol-error` tại schema, không lén ép kiểu |

Một lỗi ở `title: String!` có thể khiến phần tử Course nullable thành null. `path` vẫn có thể chỉ tới trường sâu đã gây lỗi. Một lỗi ở `catalogRevision: String!` tại gốc có thể làm `data` null. Hướng đọc cơ chế lan null xem [GraphQL Learn: Execution](https://graphql.org/learn/execution/) và [GraphQL Learn: Response](https://graphql.org/learn/response/). Những ô trống, nhãn và giới hạn của bảng là lựa chọn riêng của bài.

Không được nối “lỗi tại chỉ số 1” với “phần tử thứ hai của một mảng đã lọc null”. Chỉ số thuộc **phản hồi gốc**, không thuộc danh sách sau khi biến đổi.

## 5. Đường biên giữa chẩn đoán và thông báo cho người học

Bộ đọc chỉ trả về các trường được thiết kế sẵn:

- `kind` và `stage`: quyết định trình bày và ranh giới dừng.
- `httpStatus`, `httpOk`, `media`: dữ kiện HTTP.
- `graphqlKind`: chưa đọc, hoàn chỉnh, request error hoặc execution error.
- `errorCount` và `areas`: số lỗi và nhóm vùng bị ảnh hưởng lấy từ bảng tên đóng.
- `items`: bản sao dữ liệu màn hình đã kiểm tra; có vị trí, nhãn và cờ cảnh báo.
- `reason`: mã nội bộ cố định; không chép câu lỗi từ nguồn vào mã này.

`message` dùng để kiểm tra hình dạng lỗi, nhưng không được trả ra view. `extensions` có thể chứa nhiều thông tin tùy triển khai; demo chỉ kiểm tra nó là object khi có, rồi bỏ qua. Không giả định `extensions.code` là enum chuẩn GraphQL.

Ngay cả dữ kiện không nhạy cảm trong fixture cũng được xử lý theo ranh giới này, để thói quen “in nguyên lỗi cho tiện” không lọt vào thiết kế. Đừng chỉ thay `innerHTML` bằng `textContent` rồi cho rằng việc lộ thông tin đã được giải quyết: một chuỗi bí mật hiện dưới dạng văn bản vẫn là tiết lộ.

[GraphQL Learn: Error Handling](https://graphql.org/learn/error-handling/) còn phân biệt lỗi ngoại lệ với kết quả nghiệp vụ được mô hình hóa bằng dữ liệu. Vì vậy, một trường nghiệp vụ như `userErrors` trong schema khác không tự là `errors` cấp cao mà bộ đọc này đang xử lý.

## 6. Ví dụ hoàn chỉnh: bàn đọc kết quả danh mục ngoại tuyến

**Kịch bản nghiệm thu đầu-cuối:** chạy `complete` để thấy DOM căn bản và Sự kiện, rồi `partial294` để giữ hai mục nhưng chỉ mục 2 có cảnh báo. Chuyển sang `missingSlot`: ô 1 giữ chỗ, Sự kiện vẫn ở vị trí 2. Cuối cùng chạy `gateway503`: danh mục cũ bị xóa, báo lớp HTTP và không xuất lỗi thô. Mọi kết quả phải đọc từ lượt hiện tại, không từ trạng thái còn sót.

Lưu nguyên khối sau thành tệp HTML của riêng bạn rồi mở bằng trình duyệt có `Request`, `Response`, `ReadableStream` và `async/await`. Không cần máy chủ hoặc thư viện.

Dữ liệu chỉ gồm hai khóa học cố định. Tham số ca thử không được gửi trong query GraphQL; nó chỉ chọn factory trong adapter mô phỏng. Mỗi lần chạy có một Request và một Response mới. Không có lời gọi native `fetch`, không cookie, không lưu trữ và không URL nhập tự do.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Phòng đọc GraphQL ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 54rem; margin: 2rem auto; padding: 0 1rem; color: #172635; }
    label, button, select { font: inherit; }
    select { max-width: 100%; }
    button { margin: .5rem .5rem .5rem 0; padding: .35rem .75rem; }
    :focus-visible { outline: 3px solid #075ca8; outline-offset: 3px; }
    li { border: 1px solid #b9c7d0; margin: .6rem 0; padding: .65rem; }
    li[data-warning="true"] { border-left: .4rem solid #8a5700; }
    #status { min-height: 3em; font-weight: 600; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #eef3f6; padding: .8rem; }
    .note { color: #394c5a; }
  </style>
</head>
<body>
  <h1>Đọc một kết quả, giữ hai lớp kết luận</h1>
  <p class="note">Mô phỏng đóng, chỉ đọc. Không truy cập dịch vụ GraphQL thật.</p>
  <form id="form">
    <label for="fixture">Ca thử</label>
    <select id="fixture"></select>
    <button id="run" type="submit">Đọc ca này</button>
    <button id="checks" type="button">Chạy tự kiểm mô hình</button>
  </form>
  <p id="status" role="status" aria-atomic="true">Chọn ca rồi bấm Đọc.</p>
  <section aria-labelledby="result-title">
    <h2 id="result-title">Danh mục của lượt hiện tại</h2>
    <ol id="catalog"></ol>
  </section>
  <h2>Dữ kiện đã chuẩn hóa, không phải lỗi thô</h2>
  <pre id="report">Chưa có kết quả.</pre>
<script>
"use strict";

const GQL_MEDIA = "application/graphql-response+json";
const JSON_MEDIA = "application/json";
const ENDPOINT = "https://catalog.example.test/graphql";
const QUERY = [
  "query CatalogPanel {",
  "  revision: catalogRevision",
  "  panel: catalog {",
  "    courses { id title minutes badge }",
  "  }",
  "}"
].join("\n");
const own = (value, key) => Object.hasOwn(value, key);
const mapLike = value =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const jsonCopy = value => JSON.parse(JSON.stringify(value));

const COURSES = [
  { id: "dom-01", title: "DOM căn bản", minutes: 40, badge: "Mới" },
  { id: "events-02", title: "Sự kiện", minutes: 35, badge: "Phổ biến" }
];
const goodData = () => ({
  revision: "r1",
  panel: { courses: jsonCopy(COURSES) }
});
const gqlError = path => ({
  message: "Một phần dữ liệu của fixture chưa có.",
  path: path.slice()
});
function jsonResponse(value, status = 200, media = GQL_MEDIA) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": media + "; charset=utf-8" }
  });
}
function partialData() {
  const data = goodData();
  data.panel.courses[1].badge = null;
  return {
    data,
    errors: [gqlError(["panel", "courses", 1, "badge"])]
  };
}

const CASES = Object.freeze({
  complete: {
    label: "01 · Đầy đủ, HTTP 200",
    make: () => jsonResponse({ data: goodData() })
  },
  empty: {
    label: "02 · Danh sách rỗng hợp lệ",
    make: () => jsonResponse({
      data: { revision: "r1", panel: { courses: [] } }
    })
  },
  nullable: {
    label: "03 · Null tùy chọn, không errors",
    make: () => {
      const data = goodData();
      data.panel.courses[0].minutes = null;
      data.panel.courses[0].badge = null;
      return jsonResponse({ data });
    }
  },
  partial294: {
    label: "04 · Một phần, HTTP 294",
    make: () => jsonResponse(partialData(), 294)
  },
  partial200: {
    label: "05 · Một phần, JSON tương thích HTTP 200",
    make: () => jsonResponse(partialData(), 200, JSON_MEDIA)
  },
  missingSlot: {
    label: "06 · Một mục null, giữ chỉ số",
    make: () => {
      const data = goodData();
      data.panel.courses[0] = null;
      return jsonResponse({
        data,
        errors: [gqlError(["panel", "courses", 0, "title"])]
      }, 294);
    }
  },
  absentPanel: {
    label: "07 · Panel null hợp lệ, không errors",
    make: () => jsonResponse({
      data: { revision: "r1", panel: null }
    })
  },
  failedPanel: {
    label: "08 · Panel null cùng lỗi",
    make: () => jsonResponse({
      data: { revision: "r1", panel: null },
      errors: [gqlError(["panel", "courses"])]
    }, 294)
  },
  rootNull: {
    label: "09 · Data null cùng lỗi",
    make: () => jsonResponse({
      data: null,
      errors: [gqlError(["revision"])]
    }, 294)
  },
  request422: {
    label: "10 · Request error GraphQL, HTTP 422",
    make: () => jsonResponse({
      errors: [{ message: "Thao tác không phù hợp hợp đồng fixture." }]
    }, 422)
  },
  gateway503: {
    label: "11 · HTTP 503, JSON thường",
    make: () => jsonResponse(
      { notice: "Dữ liệu mô phỏng chưa sẵn sàng." }, 503, JSON_MEDIA
    )
  },
  wrongMedia: {
    label: "12 · HTTP 200, sai media type",
    make: () => new Response("Nguồn mô phỏng chưa sẵn sàng.", {
      status: 200,
      headers: { "Content-Type": "text/plain; charset=utf-8" }
    })
  },
  badJSON: {
    label: "13 · HTTP 200, JSON chưa hoàn chỉnh",
    make: () => new Response('{"data":', {
      status: 200,
      headers: { "Content-Type": GQL_MEDIA }
    })
  },
  badEnvelope: {
    label: "14 · Errors là mảng rỗng",
    make: () => jsonResponse({ data: goodData(), errors: [] })
  },
  badData: {
    label: "15 · Minutes sai kiểu của màn hình",
    make: () => {
      const data = goodData();
      data.panel.courses[0].minutes = "40";
      return jsonResponse({ data });
    }
  },
  transportReject: {
    label: "16 · Adapter không trả Response",
    make: () => { throw new TypeError("Từ chối mô phỏng."); }
  },
  bodyReadFail: {
    label: "17 · Có metadata nhưng đọc body lỗi",
    make: () => new Response(new ReadableStream({
      start(controller) {
        controller.error(new Error("Lỗi nguồn body mô phỏng."));
      }
    }), {
      status: 200,
      headers: { "Content-Type": GQL_MEDIA }
    })
  },
  statusConflict: {
    label: "18 · Data khác null nhưng HTTP 500",
    make: () => jsonResponse(partialData(), 500)
  }
});

function makeRequest() {
  return new Request(ENDPOINT, {
    method: "POST",
    credentials: "omit",
    headers: {
      "Content-Type": JSON_MEDIA,
      "Accept": GQL_MEDIA + ", application/json;q=0.9"
    },
    body: JSON.stringify({
      query: QUERY,
      operationName: "CatalogPanel",
      variables: {}
    })
  });
}

async function fixtureTransport(key, request) {
  if (!own(CASES, key)) throw new RangeError("Ca ngoài bảng.");
  if (request.url !== ENDPOINT ||
      request.method !== "POST" ||
      request.credentials !== "omit") {
    throw new TypeError("Request ngoài hợp đồng.");
  }
  if (request.headers.get("Content-Type") !== JSON_MEDIA ||
      request.headers.get("Accept") !==
        GQL_MEDIA + ", application/json;q=0.9") {
    throw new TypeError("Header ngoài hợp đồng.");
  }
  const body = await request.json();
  if (!mapLike(body) || body.query !== QUERY ||
      body.operationName !== "CatalogPanel" ||
      !mapLike(body.variables) ||
      Object.keys(body.variables).length !== 0) {
    throw new TypeError("Body ngoài hợp đồng.");
  }
  return CASES[key].make();
}

function baseResult() {
  return {
    kind: "protocol-error",
    stage: "envelope",
    reason: "UNCLASSIFIED",
    httpStatus: null,
    httpOk: null,
    media: null,
    graphqlKind: "not-read",
    errorCount: 0,
    areas: [],
    revision: null,
    missingCount: 0,
    items: []
  };
}
function result(meta, patch) {
  const value = Object.assign(baseResult(), meta, patch);
  value.areas = Object.freeze(value.areas.slice());
  value.items = Object.freeze(
    value.items.map(item => Object.freeze(Object.assign({}, item)))
  );
  return Object.freeze(value);
}
function fail(meta, stage, reason, kind = "protocol-error", extra = {}) {
  return result(meta, Object.assign({
    kind, stage, reason, items: [], missingCount: 0
  }, extra));
}
function mediaType(header) {
  if (typeof header !== "string") return "";
  return header.split(";", 1)[0].trim().toLowerCase();
}
function check(condition, reason) {
  if (!condition) throw new TypeError(reason);
}

function validateErrors(value) {
  check(Array.isArray(value) && value.length >= 1 &&
        value.length <= 8, "ERROR_LIST");
  return value.map(error => {
    check(mapLike(error) && typeof error.message === "string" &&
          error.message.length <= 240, "ERROR_SHAPE");
    if (own(error, "path")) {
      check(Array.isArray(error.path) && error.path.length >= 1 &&
            error.path.length <= 8, "ERROR_PATH");
      check(error.path.every(segment =>
        (typeof segment === "string" && segment.length >= 1 &&
          segment.length <= 40) ||
        (Number.isInteger(segment) && segment >= 0)
      ), "ERROR_PATH");
    }
    if (own(error, "locations")) {
      check(Array.isArray(error.locations) &&
            error.locations.length <= 8, "ERROR_LOCATIONS");
      check(error.locations.every(location =>
        mapLike(location) &&
        Number.isInteger(location.line) && location.line >= 1 &&
        Number.isInteger(location.column) && location.column >= 1
      ), "ERROR_LOCATIONS");
    }
    if (own(error, "extensions")) {
      check(mapLike(error.extensions), "ERROR_EXTENSIONS");
    }
    return { path: own(error, "path") ? error.path.slice() : null };
  });
}

function inspectEnvelope(value) {
  check(mapLike(value), "ENVELOPE_MAP");
  const hasData = own(value, "data");
  const hasErrors = own(value, "errors");
  check(hasData || hasErrors, "NO_RESULT");
  const errors = hasErrors ? validateErrors(value.errors) : [];
  if (own(value, "extensions")) {
    check(mapLike(value.extensions), "RESULT_EXTENSIONS");
  }
  if (hasData) {
    check(value.data === null || mapLike(value.data), "DATA_MAP");
    check(value.data !== null || hasErrors, "NULL_WITHOUT_ERRORS");
  }
  // Không sao chép entry lạ hoặc extensions ra kết quả màn hình.
  return {
    hasData,
    data: hasData ? value.data : null,
    errors,
    graphqlKind: !hasData ? "request-error" :
      hasErrors ? "execution-error" : "complete"
  };
}

function affectedArea(path) {
  if (!path) return "không xác định vùng";
  if (path[0] === "revision") return "phiên bản danh mục";
  if (path[0] !== "panel") return "vùng ngoài danh mục";
  if (path[1] !== "courses") return "danh mục";
  if (!Number.isInteger(path[2])) return "danh sách khóa học";
  if (path[3] === "badge") return "phù hiệu khóa học";
  if (path[3] === "minutes") return "thời lượng khóa học";
  if (path[3] === "title") return "tên khóa học";
  return "một mục khóa học";
}
function pathTouchesIndex(errors, index) {
  return errors.some(error =>
    error.path && error.path[0] === "panel" &&
    error.path[1] === "courses" && error.path[2] === index
  );
}
function presentText(value, max) {
  return typeof value === "string" &&
    value.trim().length >= 1 && value.length <= max;
}

function decodeData(data, errors) {
  if (data === null) return { available: false, revision: null, items: [] };
  check(own(data, "revision") && presentText(data.revision, 30), "REVISION");
  check(own(data, "panel"), "PANEL_MISSING");
  if (data.panel === null) {
    return { available: false, revision: data.revision, items: [] };
  }
  check(mapLike(data.panel) && own(data.panel, "courses") &&
        Array.isArray(data.panel.courses) &&
        data.panel.courses.length <= 5, "COURSES");
  const seen = new Set();
  const items = data.panel.courses.map((course, index) => {
    const warning = pathTouchesIndex(errors, index);
    if (course === null) {
      return {
        position: index + 1,
        id: null,
        title: "Mục không có dữ liệu",
        minutesLabel: "—",
        badgeLabel: "—",
        missing: true,
        warning
      };
    }
    check(mapLike(course) && own(course, "id") &&
          typeof course.id === "string" &&
          /^[a-z][a-z0-9-]{0,23}$/.test(course.id) &&
          !seen.has(course.id), "COURSE_ID");
    seen.add(course.id);
    check(own(course, "title") && presentText(course.title, 80), "COURSE_TITLE");
    check(own(course, "minutes") &&
          (course.minutes === null ||
           (Number.isInteger(course.minutes) &&
            course.minutes >= 0 && course.minutes <= 600)), "COURSE_MINUTES");
    check(own(course, "badge") &&
          (course.badge === null || presentText(course.badge, 30)), "COURSE_BADGE");
    return {
      position: index + 1,
      id: course.id,
      title: course.title,
      minutesLabel: course.minutes === null ?
        "Chưa công bố" : course.minutes + " phút",
      badgeLabel: course.badge === null ? "Chưa công bố" : course.badge,
      missing: false,
      warning
    };
  });
  return { available: true, revision: data.revision, items };
}

async function consumeResponse(response) {
  if (!(response instanceof Response)) {
    return fail({}, "transport", "NOT_RESPONSE", "transport-error");
  }
  const meta = {
    httpStatus: response.status,
    httpOk: response.ok,
    media: mediaType(response.headers.get("Content-Type"))
  };
  if (["error", "opaque", "opaqueredirect"].includes(response.type)) {
    return fail(meta, "http", "UNAVAILABLE_RESPONSE");
  }
  const graphMedia = meta.media === GQL_MEDIA;
  const legacySuccess = meta.media === JSON_MEDIA && meta.httpOk;
  if (!graphMedia && !legacySuccess) {
    return meta.httpOk ?
      fail(meta, "media", "UNSUPPORTED_MEDIA") :
      fail(meta, "http", "HTTP_WITHOUT_GRAPHQL", "http-error");
  }
  let text;
  try {
    text = await response.text(); // Một đường đọc duy nhất.
  } catch {
    return fail(meta, "body", "BODY_READ");
  }
  // Chỉ là ràng buộc đầu vào nhỏ của lab, không giới hạn tải mạng theo luồng.
  if (text.length > 16000) return fail(meta, "body", "LAB_TEXT_BUDGET");
  let value;
  try {
    value = JSON.parse(text);
  } catch {
    return fail(meta, "json", "JSON_SYNTAX");
  }
  let envelope;
  try {
    envelope = inspectEnvelope(value);
  } catch {
    return fail(meta, "envelope", "ENVELOPE_SHAPE");
  }
  const summary = {
    graphqlKind: envelope.graphqlKind,
    errorCount: envelope.errors.length,
    areas: [...new Set(envelope.errors.map(error => affectedArea(error.path)))]
  };
  if (!envelope.hasData) {
    return fail(meta, "graphql", "REQUEST_ERROR", "graphql-error", summary);
  }
  if (envelope.data !== null && !meta.httpOk) {
    return fail(meta, "http-contract", "DATA_ON_NON_2XX",
                "protocol-error", summary);
  }
  let decoded;
  try {
    decoded = decodeData(envelope.data, envelope.errors);
  } catch {
    return fail(meta, "schema", "CATALOG_CONTRACT", "protocol-error", summary);
  }
  if (!decoded.available) {
    return result(meta, Object.assign(summary, {
      kind: envelope.errors.length ? "graphql-error" : "no-data",
      stage: envelope.errors.length ? "graphql" : "policy",
      reason: envelope.errors.length ? "NO_USABLE_DATA" : "PANEL_ABSENT",
      revision: decoded.revision
    }));
  }
  const kind = envelope.errors.length ? "partial" :
    decoded.items.length === 0 ? "empty" : "success";
  return result(meta, Object.assign(summary, {
    kind,
    stage: "ready",
    reason: "CATALOG_CHECKED",
    revision: decoded.revision,
    items: decoded.items,
    missingCount: decoded.items.filter(item => item.missing).length
  }));
}

async function loadCase(key) {
  if (!own(CASES, key)) return fail({}, "config", "UNKNOWN_CASE");
  let response;
  try {
    response = await fixtureTransport(key, makeRequest());
  } catch {
    return fail({}, "transport", "ADAPTER_REJECTED", "transport-error");
  }
  return consumeResponse(response);
}

const EXPECTED = Object.freeze([
  ["complete", "success", "ready", 200, "complete", 2],
  ["empty", "empty", "ready", 200, "complete", 0],
  ["nullable", "success", "ready", 200, "complete", 2],
  ["partial294", "partial", "ready", 294, "execution-error", 2],
  ["partial200", "partial", "ready", 200, "execution-error", 2],
  ["missingSlot", "partial", "ready", 294, "execution-error", 2],
  ["absentPanel", "no-data", "policy", 200, "complete", 0],
  ["failedPanel", "graphql-error", "graphql", 294, "execution-error", 0],
  ["rootNull", "graphql-error", "graphql", 294, "execution-error", 0],
  ["request422", "graphql-error", "graphql", 422, "request-error", 0],
  ["gateway503", "http-error", "http", 503, "not-read", 0],
  ["wrongMedia", "protocol-error", "media", 200, "not-read", 0],
  ["badJSON", "protocol-error", "json", 200, "not-read", 0],
  ["badEnvelope", "protocol-error", "envelope", 200, "not-read", 0],
  ["badData", "protocol-error", "schema", 200, "complete", 0],
  ["transportReject", "transport-error", "transport", null, "not-read", 0],
  ["bodyReadFail", "protocol-error", "body", 200, "not-read", 0],
  ["statusConflict", "protocol-error", "http-contract", 500, "execution-error", 0]
]);

async function runChecks() {
  let passed = 0;
  function assert(value, label) {
    if (!value) throw new Error("CHECK_" + label);
    passed += 1;
  }
  for (const [key, kind, stage, status, graphqlKind, count] of EXPECTED) {
    const value = await loadCase(key);
    assert(value.kind === kind, key + "_kind");
    assert(value.stage === stage, key + "_stage");
    assert(value.httpStatus === status, key + "_status");
    assert(value.graphqlKind === graphqlKind, key + "_graphql");
    assert(value.items.length === count, key + "_items");
    assert(!own(value, "errors") && !own(value, "extensions"), key + "_boundary");
  }
  const partial = await loadCase("partial294");
  assert(partial.httpOk === true && partial.errorCount === 1, "partial_not_complete");
  assert(!partial.items[0].warning && partial.items[1].warning, "correct_position");
  const nullable = await loadCase("nullable");
  assert(nullable.items[0].minutesLabel === "Chưa công bố" &&
         nullable.errorCount === 0, "null_not_error");
  const missing = await loadCase("missingSlot");
  assert(missing.missingCount === 1 && missing.items[1].position === 2 &&
         missing.items[1].id === "events-02", "no_reindex");
  const requestError = await loadCase("request422");
  assert(requestError.httpOk === false && requestError.errorCount === 1,
         "non_2xx_body_read");
  const first = await loadCase("complete");
  const second = await loadCase("complete");
  assert(first !== second && first.items !== second.items, "fresh_results");
  assert(Object.isFrozen(first) && Object.isFrozen(first.items) &&
         Object.isFrozen(first.items[0]), "result_frozen");
  return { passed, cases: EXPECTED.length };
}

const form = document.getElementById("form");
const select = document.getElementById("fixture");
const runButton = document.getElementById("run");
const checkButton = document.getElementById("checks");
const statusNode = document.getElementById("status");
const listNode = document.getElementById("catalog");
const reportNode = document.getElementById("report");
let busy = false;

for (const [key, entry] of Object.entries(CASES)) {
  const option = document.createElement("option");
  option.value = key;
  option.textContent = entry.label;
  select.append(option);
}
function setBusy(value) {
  busy = value;
  select.disabled = value;
  runButton.disabled = value;
  checkButton.disabled = value;
  form.setAttribute("aria-busy", String(value));
}
function clearResult(message) {
  statusNode.textContent = message;
  listNode.replaceChildren();
  reportNode.textContent = "Chưa công bố kết quả của lượt này.";
}
function render(value) {
  listNode.replaceChildren();
  const messages = {
    success: "Đã kiểm tra kết quả danh mục.",
    empty: "Danh mục hợp lệ và hiện chưa có khóa học.",
    partial: "Chỉ có kết quả một phần. Xem cảnh báo của từng mục và vùng bị ảnh hưởng.",
    "no-data": "Phản hồi hợp lệ nhưng hiện không có panel danh mục.",
    "graphql-error": "Có thông tin lỗi GraphQL; chưa có danh mục dùng được.",
    "http-error": "Có lỗi HTTP, chưa nhận diện được kết quả GraphQL.",
    "transport-error": "Adapter mô phỏng không trả được phản hồi.",
    "protocol-error": "Kết quả không đáp ứng hợp đồng đọc của màn hình."
  };
  statusNode.textContent = messages[value.kind];
  for (const item of value.items) {
    const li = document.createElement("li");
    li.dataset.warning = String(item.warning);
    li.textContent = item.position + ". " + item.title +
      " · Thời lượng: " + item.minutesLabel +
      " · Phù hiệu: " + item.badgeLabel +
      (item.warning ? " · Có cảnh báo dữ liệu tại vị trí này" : "") +
      (item.missing ? " · Giữ chỗ, không có thao tác mở khóa học" : "");
    listNode.append(li);
  }
  reportNode.textContent = JSON.stringify({
    kind: value.kind,
    stage: value.stage,
    reason: value.reason,
    httpStatus: value.httpStatus,
    httpOk: value.httpOk,
    media: value.media,
    graphqlKind: value.graphqlKind,
    errorCount: value.errorCount,
    affectedAreas: value.areas,
    revision: value.revision,
    positions: value.items.length,
    missingCount: value.missingCount
  }, null, 2);
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (busy) return;
  const key = select.value;
  setBusy(true);
  clearResult("Đang đọc fixture đã chọn…");
  try {
    render(await loadCase(key));
  } catch {
    clearResult("Có lỗi điều khiển trang; không công bố danh mục.");
    reportNode.textContent = "CONTROLLER_FAILURE";
  } finally {
    setBusy(false);
  }
});
checkButton.addEventListener("click", async () => {
  if (busy) return;
  setBusy(true);
  clearResult("Đang chạy tự kiểm mô hình…");
  try {
    const value = await runChecks();
    statusNode.textContent = "Đạt " + value.passed + " điều kiện trên " +
      value.cases + " ca. Đây không phải kiểm thử browser hoặc máy chủ.";
    reportNode.textContent = JSON.stringify(value, null, 2);
  } catch {
    clearResult("Có điều kiện tự kiểm không đạt; không coi là đã xác minh.");
    reportNode.textContent = "CHECK_FAILURE";
  } finally {
    setBusy(false);
  }
});
</script>
</body>
</html>
```

### 6.1. Vì sao adapter không phải một máy chủ GraphQL?

`fixtureTransport` chỉ kiểm tra Request có đúng tài liệu, operationName và variables cố định, rồi chọn một factory. Nó không parse tài liệu GraphQL, không validate theo schema, không chạy resolver và không tự tạo null propagation.

Các envelope trong `CASES` là dữ kiện có chủ đích. Những ca `badEnvelope`, `badData` và `statusConflict` còn cố ý vi phạm một ranh giới để thử consumer. Đừng dùng việc consumer nhận diện chúng làm bằng chứng rằng một máy chủ thực tế đã hoạt động theo một cách nào đó.

### 6.2. Vì sao đọc text rồi mới JSON.parse?

Bài cần hai điểm quan sát: đọc body thất bại và chuỗi không phải JSON hoàn chỉnh. Một lệnh `response.json()` có thể bị từ chối do cả hai lớp. Chia hai thao tác giúp demo đặt tên ranh giới chính xác hơn, vẫn chỉ tiêu thụ body một lần.

Giới hạn `16000` là số code unit của chuỗi **sau khi đã đọc**, không phải ngân sách byte HTTP trước cấp phát. Fixture nhỏ, hữu hạn và không có transport mạng. Nếu đưa tư duy này vào một bộ đọc dữ liệu lớn, phải thiết kế ngân sách đọc theo luồng và hủy riêng; không tuyên bố phép kiểm tra độ dài sau đọc đã ngăn tải lớn.

### 6.3. Vì sao inspectEnvelope không phải bộ kiểm chuẩn GraphQL?

Hàm kiểm tra một phần hình dạng cần dùng, kèm giới hạn riêng: tối đa tám lỗi, path tối đa tám segment, message tối đa 240 code unit. Những con số này là ngân sách của lab, không phải giới hạn của GraphQL.

Hàm không đối chiếu mọi path với tài liệu hoặc schema. Nó cũng không xác nhận một lỗi đã thực sự phát sinh trong engine. Nó bỏ qua entry cấp cao chưa biết thay vì đưa chúng ra view. Muốn gọi một triển khai là conforming cần nhiều kiểm tra khác ngoài bộ đọc này.

### 6.4. Vì sao không có một catch cho tất cả?

Mỗi catch bảo vệ một ranh giới cụ thể. Lỗi ở `decodeData` có `stage: "schema"`. Lỗi ở `JSON.parse` có `stage: "json"`. Lỗi của adapter có status null.

Nếu chính `render` lỗi, handler ngoài cùng không đổi tên nó thành “GraphQL thất bại”. Nó xóa kết quả chưa hoàn thành và báo `CONTROLLER_FAILURE`. Quy tắc đó tránh để lỗi giao diện che lấp thông tin nguồn dữ liệu.

### 6.5. Vì sao giữ cả cảnh báo cấp trang và cờ từng mục?

Một lỗi tại danh sách hoặc phiên bản có thể không khớp một chỉ số khóa học cụ thể. Vì vậy `areas` tóm tắt vùng cấp cao, còn `warning` chỉ được bật khi path thuộc đúng `panel.courses[index]`.

Không cần ép mọi lỗi vào một hàng. Nếu path không nằm trong nhóm đã biết, nhãn là “vùng ngoài danh mục” hoặc “không xác định vùng”, không thực thi path và không suy nguyên nhân từ message.

### 6.6. Vì sao chỉ có một lượt hoạt động?

Trong lúc đọc, select và hai nút bị khóa; cờ `busy` còn chặn sự kiện được phát thêm bằng mã. Đây là tuần tự hóa trong một trang, không phải chiến lược “kết quả mới nhất thắng” cho nhiều yêu cầu thực.

Mỗi lượt bắt đầu đều xóa danh mục cũ. Một sản phẩm khác có thể giữ snapshot cũ, nhưng cần nhãn tuổi và nguồn rõ ràng. Không để dữ liệu cũ đứng cạnh lỗi mới mà vẫn mang nhãn “vừa tải thành công”.

## 7. Hành trình thao tác và kết quả đối chiếu

Bắt đầu từ tệp gốc, chạy từng ca độc lập. Không cộng dồn thay đổi.

| Ca | kind / stage | HTTP và GraphQL cần quan sát | Danh mục |
|---|---|---|---|
| complete | success / ready | 200, complete, 0 lỗi | Hai mục |
| empty | empty / ready | 200, complete, 0 lỗi | Không mục, không lỗi |
| nullable | success / ready | Null tùy chọn không tạo errors | Hai mục; mục 1 có nhãn “Chưa công bố” |
| partial294 | partial / ready | 294, ok true, execution-error | Hai mục; mục 2 có cảnh báo |
| partial200 | partial / ready | 200, JSON tương thích, execution-error | Như partial294 |
| missingSlot | partial / ready | Lỗi tại title của vị trí 0 | Ô 1 giữ chỗ; Sự kiện vẫn ở vị trí 2 |
| absentPanel | no-data / policy | complete, 0 lỗi | Không mục; không gọi là request error |
| failedPanel | graphql-error / graphql | 294, execution-error | Không mục |
| rootNull | graphql-error / graphql | 294, ok true, data null | Không mục |
| request422 | graphql-error / graphql | 422, ok false, request-error | Không mục; body đã được đọc |
| gateway503 | http-error / http | 503, JSON thường, not-read | Không mục |
| wrongMedia | protocol-error / media | 200, text/plain | Không mục |
| badJSON | protocol-error / json | Có metadata nhưng JSON sai | Không mục |
| badEnvelope | protocol-error / envelope | errors rỗng bị từ chối | Không mục |
| badData | protocol-error / schema | complete nhưng minutes sai kiểu | Không mục |
| transportReject | transport-error / transport | status null, chưa có phản hồi | Không mục |
| bodyReadFail | protocol-error / body | 200 nhưng không đọc được text | Không mục |
| statusConflict | protocol-error / http-contract | 500 và execution-error đã nhận diện | Không công bố dữ liệu trái hợp đồng |

Ba hành trình đặc biệt nên tự đối chiếu:

1. **complete → partial294 → complete:** cảnh báo xuất hiện rồi biến mất đúng lượt; không lưu cờ lỗi vĩnh viễn.
2. **complete → badData:** danh mục thành công cũ bị xóa; không có ép `"40"` thành 40 để che sai hợp đồng.
3. **missingSlot → nullable:** chỉ số hiển thị không bị dồn; null tùy chọn ở lượt sau không tự mang cảnh báo của lượt trước.

Nút tự kiểm phải trả `passed: 115`, `cases: 18` trên mã gốc. Đó là 108 điều kiện trong ma trận và bảy điều kiện bổ sung, không phải 115 loại bảo đảm về trình duyệt.

## 8. Kiểm thử đúng lớp và nói rõ điều chưa biết

Có thể chia kiểm thử thành bốn lớp:

| Lớp | Đầu vào | Điều có thể chứng minh |
|---|---|---|
| inspectEnvelope | Giá trị JavaScript hữu hạn | Phân biệt absent/null, kiểm tra errors và bỏ entry lạ |
| decodeData | Data của màn hình, path đã chuẩn hóa | Kiểu trường, ô trống, vị trí, sao chép dữ liệu |
| consumeResponse | Response tổng hợp | Nhánh media/HTTP/body/JSON/envelope/schema |
| Handler + DOM | Sự kiện và node | Xóa dữ liệu cũ, thông báo, khóa/mở điều khiển |

Chạy trong Node có thể dùng constructor và body reader của môi trường đó. Một DOM shim chỉ kiểm tra logic với các method giả đã cung cấp, không kiểm tra bố cục, focus, hành vi form gốc hoặc trình đọc màn hình.

Không có bằng chứng từ lab về:

- HTTP thực, GraphQL engine, intermediary, redirect, CORS, cache hay cookie.
- Cách một nền tảng triển khai mã 294.
- Hiển thị trên nhiều kích thước, Tab/Enter thật và phát thông báo bằng công nghệ hỗ trợ.
- Ngân sách đọc theo byte, kết quả streaming/incremental hoặc subscription.
- Cơ chế retry an toàn cho mutation; bài chỉ mô phỏng đọc và không tự retry.

Vùng `role="status"` cùng `aria-atomic` là ý định thông báo không đổi focus, không phải chứng nhận tiếp cận. Hướng dẫn [W3C WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) giúp đặt mục tiêu kiểm thử bằng công cụ thật.

## Lỗi thường gặp và cách sửa

| Cách làm / biểu hiện | Vì sao sai | Cách sửa trong phạm vi bài |
|---|---|---|
| Chỉ kiểm tra ok rồi báo đầy đủ | partial294 vẫn ok true | Giữ GraphQLKind và chính sách dùng dữ liệu |
| Gặp non-2xx thì bỏ body luôn | Mất request error của request422 | Nhận diện media type trước, đọc envelope đúng hợp đồng |
| Coi mọi JSON 503 là GraphQL | Body có thể từ lớp HTTP khác | Dừng HTTP với JSON thường ở non-2xx |
| Dùng `if (!data)` | Gộp absent với null | Dùng kiểm tra own property |
| Cứ có null là có lỗi | Nullable có thể vắng hợp lệ | Tách dữ liệu null khỏi errors và quy tắc màn hình |
| Cứ có errors là xóa toàn bộ data | Mất hai tiêu đề còn dùng được | Chọn chính sách cụ thể theo trường và nhiệm vụ |
| Lọc null rồi dùng path.index cũ | Cảnh báo trỏ nhầm hàng | Giữ position gốc hoặc tạo ánh xạ tường minh |
| Coi lỗi schema là GraphQL execution error | Chưa có chứng cứ lỗi resolver | Ghi stage schema và không công bố dữ liệu |
| Phụ thuộc `extensions.code` không có hợp đồng | Trường mở rộng không phải enum chung | Chỉ dùng nếu có thỏa thuận riêng; lab bỏ qua |
| Đưa message/stack/raw body ra màn hình | Ranh giới thông tin bị mở rộng | Trả mã nội bộ và nhãn vùng đóng |
| Đọc json rồi text trên cùng Response | Body đã tiêu thụ | Một đường text → JSON.parse của demo |
| Gắn cờ partial vào state cũ | Cảnh báo tồn tại sau lượt đầy đủ | Tạo kết quả mới và render từ snapshot đó |

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc, không cộng dồn sửa đổi. Chỉ dùng fixture đã nhúng; không thêm kết nối mạng hay tài khoản.

### Bài 1. Viết bảng phân loại trước khi chạy

Với `partial294`, `request422`, `gateway503`, `badData`, ghi:

- `httpOk`;
- `graphqlKind`;
- `kind` và `stage`;
- có được hiển thị hai khóa học không.

Giải thích tại sao hai ca có `httpOk === true` vẫn không cùng kết luận.

### Bài 2. Chứng minh null không tạo lỗi và 0 không bị mất

Thay duy nhất factory `nullable.make` để mục đầu có `minutes: 0` và `badge: null`.

Yêu cầu:

- Vẫn `success`, errorCount 0.
- Nhãn thời lượng là “0 phút”, không phải “Chưa công bố”.
- Mục thứ hai giữ nguyên.
- Không sửa decoder bằng `minutes || "Chưa công bố"`.

### Bài 3. Một path sâu không được làm lệch mục

Bắt đầu từ `missingSlot`: phần tử đầu null, lỗi ở `["panel", "courses", 0, "title"]`.

Viết một phép kiểm tra xác nhận:

- `items.length` vẫn là 2.
- Ô đầu có `position: 1`, `id: null` và warning true.
- Khóa học `events-02` vẫn ở position 2 và không mang cảnh báo của ô đầu.

Nêu tại sao không được dùng `filter(Boolean)` trước khi ánh xạ lỗi.

### Bài 4. Chính sách không nhận bất kỳ kết quả có errors

Tạo hàm `requireComplete(value)` làm tầng chính sách **sau** `consumeResponse`.

Nếu `kind === "partial"`, trả về một kết quả mới:

- `kind: "no-data"`;
- `stage: "policy"`;
- `reason: "COMPLETE_REQUIRED"`;
- không có items;
- vẫn giữ status, graphqlKind, errorCount và areas.

Không sửa giá trị đầu vào, không đổi partial thành request-error, không đổi nội dung fixture. Đối chiếu partial294 và complete.

### Bài 5. Nhận diện entry lạ mà không xuất ra view

Dùng `inspectEnvelope` trực tiếp trên:

```javascript
const input = {
  data: {
    revision: "r2",
    panel: { courses: [] }
  },
  extensions: { displayHint: "Dữ kiện riêng của fixture" },
  futureEntry: { label: "Không thuộc hợp đồng màn hình" }
};
```

Yêu cầu:

1. Vẫn nhận diện complete.
2. Không sao chép `extensions` hoặc `futureEntry` vào envelope chuẩn hóa hay kết quả màn hình.
3. Không đổi policy thành từ chối mọi entry lạ cấp cao.
4. Phân biệt việc bỏ entry chưa biết với việc bỏ qua `minutes` sai kiểu.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở lời giải và giải thích cho năm bài thực hành</summary>

### Bài 1

| Ca | httpOk | graphqlKind | kind / stage | Hai khóa học? |
|---|---|---|---|---|
| partial294 | true | execution-error | partial / ready | Có, kèm cảnh báo |
| request422 | false | request-error | graphql-error / graphql | Không |
| gateway503 | false | not-read | http-error / http | Không |
| badData | true | complete | protocol-error / schema | Không |

partial294 và badData đều có HTTP thuộc nhóm thành công. Ca đầu còn dữ liệu đúng hợp đồng nhưng thiếu một phần; ca sau có dữ liệu không khớp kiểu của màn hình nên không được công bố.

### Bài 2

Thay factory bằng:

```javascript
make: () => {
  const data = goodData();
  data.panel.courses[0].minutes = 0;
  data.panel.courses[0].badge = null;
  return jsonResponse({ data });
}
```

Nhánh `course.minutes === null` chỉ nhận null. Số 0 qua kiểm tra số nguyên và được nối thành “0 phút”. `||` sẽ coi 0 là falsy, trái yêu cầu.

### Bài 3

Đặt trong cùng scope với các hàm của HTML hoặc dùng harness cùng scope:

```javascript
async function checkOriginalPositions() {
  const value = await loadCase("missingSlot");
  const first = value.items[0];
  const second = value.items[1];
  if (value.items.length !== 2 ||
      first.position !== 1 || first.id !== null ||
      !first.missing || !first.warning ||
      second.position !== 2 || second.id !== "events-02" ||
      second.warning) {
    throw new Error("POSITION_CONTRACT");
  }
  return "PASS";
}
```

`filter(Boolean)` làm `events-02` chuyển sang index 0 của mảng mới, trong khi path của lỗi vẫn nói về vị trí 0 của phản hồi gốc. Giữ placeholder là một cách tránh phải duy trì hai hệ chỉ số.

### Bài 4

```javascript
function requireComplete(value) {
  if (value.kind !== "partial") return value;
  return result(value, {
    kind: "no-data",
    stage: "policy",
    reason: "COMPLETE_REQUIRED",
    revision: value.revision,
    items: [],
    missingCount: 0
  });
}

async function checkCompletePolicy() {
  const source = await loadCase("partial294");
  const strict = requireComplete(source);
  const full = await loadCase("complete");
  if (strict.kind !== "no-data" ||
      strict.stage !== "policy" ||
      strict.items.length !== 0 ||
      strict.httpStatus !== 294 ||
      strict.graphqlKind !== "execution-error" ||
      strict.errorCount !== 1 ||
      source.items.length !== 2 ||
      requireComplete(full) !== full) {
    throw new Error("COMPLETE_POLICY");
  }
  return "PASS";
}
```

Bộ đọc vẫn phản ánh điều nhận được. Tầng chính sách mới phản ánh yêu cầu nghiêm ngặt hơn của một màn hình khác. Không giả mạo lịch sử thực thi bằng cách đổi execution-error sang request-error.

### Bài 5

```javascript
async function checkUnknownEntries() {
  const input = {
    data: { revision: "r2", panel: { courses: [] } },
    extensions: { displayHint: "Dữ kiện riêng của fixture" },
    futureEntry: { label: "Không thuộc hợp đồng màn hình" }
  };
  const envelope = inspectEnvelope(input);
  const value = await consumeResponse(jsonResponse(input));
  if (envelope.graphqlKind !== "complete" ||
      own(envelope, "extensions") || own(envelope, "futureEntry") ||
      value.kind !== "empty" || value.revision !== "r2" ||
      own(value, "extensions") || own(value, "futureEntry")) {
    throw new Error("UNKNOWN_ENTRY_BOUNDARY");
  }
  return "PASS";
}
```

Entry chưa biết cấp cao được bỏ khỏi giá trị chuẩn hóa. Còn `minutes` là trường được màn hình dùng, có miền kiểu đã công bố; bỏ qua sai kiểu ở đó sẽ thay đổi dữ liệu nghiệp vụ chứ không phải tương thích tương lai.

</details>

## Câu hỏi tự kiểm tra

1. `errors: []` cùng data hợp lệ có được bộ đọc chấp nhận như không có lỗi không? Vì sao?
2. Nếu đổi riêng media type của request422 sang application/json, kết luận của consumer thay đổi ở ranh giới nào?
3. Vì sao một lỗi ở title Non-Null có thể để lại path sâu dù ô Course đã thành null?
4. Nhận diện graphqlKind là execution-error có bắt buộc màn hình phải hiển thị dữ liệu còn lại không?
5. Tách response.text và JSON.parse giúp phân biệt điều gì, và phép đo text.length sau đọc chưa bảo đảm điều gì?
6. Nếu render dùng textContent cho nguyên error.message, ranh giới thông tin đã đủ an toàn chưa?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Không. Khi entry errors hiện diện, nó phải là danh sách không rỗng trong hình dạng được nhận; lab dừng ở envelope thay vì tự xóa entry để sửa dữ kiện nguồn.
2. Dừng tại HTTP với HTTP_WITHOUT_GRAPHQL và graphqlKind not-read. 422 không thuộc nhánh JSON tương thích 2xx; consumer không thể nhận diện nguồn GraphQL chỉ bằng tên một field trong JSON thường.
3. Path chỉ vị trí đã phát sinh lỗi trong phản hồi gốc. Null propagation có thể thay cả object cha bằng null nhưng không đổi nơi lỗi bắt đầu; vì thế placeholder phải giữ hệ chỉ số ban đầu.
4. Không. graphqlKind ghi dạng đã quan sát, còn policy quyết định có công bố hay không. requireComplete có thể từ chối partial mà vẫn giữ execution-error, status và số lỗi.
5. Nó đặt điểm dừng body riêng với lỗi cú pháp JSON. text.length đếm code unit sau cấp phát, không giới hạn byte vận chuyển hoặc bộ nhớ trước khi đọc; bài chỉ dùng fixture nhỏ hữu hạn.
6. Chưa. textContent không thực thi markup nhưng vẫn có thể làm lộ nội dung ngoài hợp đồng. Demo chỉ chuyển mã nội bộ và nhãn vùng đóng ra view, không hiển thị message hoặc extensions.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt transport, HTTP, body, JSON, envelope, schema và policy bằng ca thử riêng, không dùng một catch đặt tên tất cả.
- [ ] Ghi đúng edition và mức MUST/SHOULD; không bắt consumer coi 294 là điều kiện duy nhất cho partial.
- [ ] request422 chỉ được phân tích như GraphQL khi media type đúng hợp đồng; gateway503 JSON thường vẫn dừng ở HTTP.
- [ ] Phân biệt own data vắng, data null và panel null; không dùng truthiness để suy loại kết quả.
- [ ] errors hiện diện phải qua kiểm tra danh sách không rỗng và hình dạng; không tự sửa errors rỗng thành thành công.
- [ ] Optional null không tự tạo lỗi; giá trị 0 vẫn được hiển thị là 0 phút.
- [ ] Giữ position của ô null và cảnh báo theo path phản hồi gốc, kể cả khi field dùng alias.
- [ ] Chỉ công bố items sau khi schema màn hình đạt; không ép minutes dạng chuỗi thành số.
- [ ] Kết quả partial có nhãn cấp trang và cảnh báo đúng hàng; lượt complete tiếp theo không giữ cờ lỗi cũ.
- [ ] Mọi lượt xóa kết quả cũ, khóa và mở lại điều khiển trong finally; không có native fetch hoặc lưu trữ.
- [ ] Không trả message, extensions hay entry lạ ra view; chính sách requireComplete giữ dữ kiện chẩn đoán nhưng xóa items.
- [ ] Nút tự kiểm trả 115/18 trên mã gốc; báo riêng các kiểm thử browser/HTTP/GraphQL engine/keyboard/AT chưa thực hiện.

## Chốt lại cách ra quyết định

Hãy giữ câu trả lời cho ba câu hỏi riêng:

1. **Đã quan sát gì?** Có hay chưa có Response; mã HTTP; đọc body và JSON có hoàn tất không.
2. **Envelope nói gì?** Không có data, có data null, có dữ liệu cùng errors hay kết quả không có errors.
3. **Màn hình được dùng gì?** Trường phụ có thể vắng, vị trí phải giữ, hay dữ liệu chưa đủ để công bố.

Một kết quả một phần không phải thành công đầy đủ và cũng không tự là thất bại toàn bộ. Quyết định hiển thị phải có hợp đồng, có dấu hiệu cho người dùng và có kiểm thử đối chiếu. Mã HTTP vẫn được giữ để chẩn đoán; nó không bị bỏ đi và cũng không được dùng thay cho việc đọc kết quả GraphQL.

## Tài liệu tham khảo

- [GraphQL September 2026 — Response](https://spec.graphql.org/September2026/#sec-Response): hình dạng kết quả, data, errors và response path.
- [GraphQL over HTTP September 2026 — Status Codes](https://http-spec.graphql.org/September2026/#sec-Status-Codes): media type và mức MUST/SHOULD; đối chiếu cả ví dụ khi triển khai thực tế.
- [GraphQL Learn — Response](https://graphql.org/learn/response/): giải thích vòng đời phản hồi và dữ liệu một phần.
- [GraphQL Learn — Execution](https://graphql.org/learn/execution/): cách các trường góp vào kết quả; dùng để hiểu nullable và Non-Null.
- [GraphQL Learn — Error Handling](https://graphql.org/learn/error-handling/): phân biệt ngoại lệ cấp cao với kết quả nghiệp vụ trong schema.
- [WHATWG Fetch](https://fetch.spec.whatwg.org/): Request, Response, body và ý nghĩa của ok.
- [W3C WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): mục tiêu thông báo trạng thái mà không chuyển focus.
