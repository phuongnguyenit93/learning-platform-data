# Xác thực cấu trúc dữ liệu nhận được tại ranh giới API

> **Trọng tâm bài học:** Xác thực giá trị vừa giải mã ngay tại ranh giới API, rồi chỉ giao mô hình đã được chấp nhận cho giao diện. **Nguyên tắc cốt lõi:** Kiểm tra theo hợp đồng tường minh, không ép kiểu để che lỗi và không công bố một trang nửa hợp lệ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách kiểm tra HTTP, loại nội dung, cú pháp JSON, cấu trúc và quy tắc dữ liệu.
- Viết một hợp đồng có thể kiểm thử cho trường bắt buộc, trường tùy chọn và giá trị `null`.
- Kiểm tra số, chuỗi, mảng và quan hệ giữa các mục mà không ép kiểu ngầm.
- Trả lỗi có đường dẫn và mã ổn định, thay vì phát tán payload hoặc thông báo ngoại lệ tùy ý.
- Chuyển đối tượng đầu vào thành một mô hình nhỏ mới, rồi chỉ cho giao diện dùng kết quả đã được chấp nhận.
- Tự kiểm chứng cả nhánh thành công, dữ liệu rỗng và các lỗi hợp đồng bằng fixture ngoại tuyến.

Một trang danh mục có thể nhận phản hồi HTTP 200, đọc được JSON và vẫn không thể hiển thị đúng. Giá đang là chuỗi, trường danh sách bị đổi thành `null`, một mục thiếu mã, hoặc hai mục mang cùng mã đều là những vấn đề khác với cú pháp JSON. Nếu để chúng đi sâu vào DOM, lỗi thường xuất hiện ở một nơi xa nguyên nhân: phép cộng thành nối chuỗi, nút không chọn được mục, hoặc thông báo thành công đi cùng danh sách rỗng.

Bài này xây một ranh giới rõ ràng giữa **giá trị vừa giải mã** và **dữ liệu ứng dụng được phép sử dụng**. Ta làm việc với JavaScript trong trình duyệt, nhưng toàn bộ phòng thực hành dùng phản hồi tổng hợp và danh mục nhúng tại chỗ. Không gọi dịch vụ, không cần tài khoản và không gửi dữ liệu ra ngoài.

Bạn cần hiểu `async`/`await`, `Response`, `response.json()`, mảng và các thao tác DOM cơ bản. Không cần một thư viện xác thực. Bộ kiểm tra thủ công ở đây có phạm vi nhỏ, được viết để thấy rõ từng quyết định, không phải bộ xử lý mọi dạng schema.

## 1. Ranh giới API là một chuỗi quyết định

Một cách tổ chức hữu ích là:

```text
Response tổng hợp
  → chấp nhận HTTP và loại nội dung theo hợp đồng
  → đọc body, phân tích JSON
  → kiểm tra cấu trúc và điều kiện dữ liệu
  → tạo mô hình ứng dụng mới
  → render trạng thái và danh sách
```

Mỗi mũi tên có thể dừng ở một loại kết quả khác nhau. Không gọi chung mọi thất bại là “lỗi mạng”.

| Lớp | Câu hỏi | Ví dụ trong bài | Đầu ra khi không đạt |
| --- | --- | --- | --- |
| HTTP | Mã này có được hợp đồng đọc danh mục chấp nhận? | Chỉ nhận 200; 503 không được đưa vào parser danh mục | `http` |
| Loại nội dung | Body được khai báo bằng loại nào? | Nhận `application/json`, cho phép tham số sau dấu chấm phẩy | `media` |
| Đọc và cú pháp | Có đọc, giải mã được JSON không? | Dấu phẩy thiếu làm parser thất bại | `parse` hoặc `read` |
| Schema | Các trường có đúng kiểu, giới hạn và quan hệ không? | `priceVnd` phải là số nguyên, không phải `"5000"` | `schema` |
| Mô hình ứng dụng | Phần nào thật sự được giữ lại? | Bỏ trường lạ; chuẩn hóa `name`; tạo `available` | Đối tượng mới |
| Giao diện | Trạng thái nào cần hiện? | Danh sách hợp lệ nhưng rỗng là `empty`, không phải lỗi | Render |

`response.json()` cung cấp bước tiêu thụ body và phân tích JSON, không phải bộ xác thực cấu trúc danh mục. Quy tắc phương thức đọc nằm trong [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin). Việc một chuỗi JSON hợp lệ tạo ra object, array, string, number, boolean hay `null` thuộc ngữ nghĩa [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse).

Các giới hạn 200, 8 mục hay 100 triệu đồng dưới đây là **hợp đồng của bài học**, không phải giới hạn chung của Fetch hoặc JSON.

### Sơ đồ quyết định của cổng kiểm tra

Sơ đồ mô tả chính sách của demo, không phải thuật toán đầy đủ của Fetch. Nhánh lỗi nào cũng dừng trước khi công bố danh mục; lỗi schema có báo cáo hữu hạn nhưng quyết định dựa trên tổng lỗi.

```mermaid
flowchart TD
    A["Chọn một fixture cố định"] --> B["Tạo Response mới trong bộ nhớ"]
    B --> C{"Status đúng 200?"}
    C -->|Không| D["Trả lỗi HTTP, không parse danh mục"]
    C -->|Có| E{"Loại nội dung được hợp đồng nhận?"}
    E -->|Không| F["Trả lỗi media"]
    E -->|Có| G["Đọc body và parse JSON một lần"]
    G --> H{"Đọc và parse thành công?"}
    H -->|Không| I["Giữ phân loại read hoặc parse"]
    H -->|Có| J{"Root và envelope đúng hợp đồng?"}
    J -->|Không| K["Ghi lỗi có mã và đường dẫn ổn định"]
    J -->|Có| L["Kiểm tra từng mục, giới hạn và mã trùng"]
    L --> M{"Tổng lỗi bằng 0?"}
    M -->|Không| K
    M -->|Có| N["Tạo mô hình mới theo danh sách trường"]
    N --> O{"Mảng có mục?"}
    O -->|Không| P["Hiển thị empty hợp lệ"]
    O -->|Có| Q["Hiển thị danh mục đã kiểm tra"]
    D --> R["Xóa kết quả cũ, hiện loại lỗi"]
    F --> R
    I --> R
    K --> R
```

### 1.1. Kiểm tra ở nơi dữ liệu đi vào

Đừng bắt mỗi thành phần giao diện tự đoán lại cấu trúc. Nếu danh sách, bộ lọc và phần tổng kết đều kiểm tra theo cách riêng, cùng một phản hồi có thể được ba nơi hiểu khác nhau.

Tốt hơn là đặt một hàm nhỏ ở tầng truy cập dữ liệu:

- Nhận giá trị vừa parse, chưa được coi là danh mục.
- Trả một trong hai nhánh rõ ràng: thành công kèm dữ liệu, hoặc thất bại kèm mô tả ngắn.
- Không chạm DOM, không tự gọi lại, không ghi storage.
- Không sửa đối tượng đầu vào để “làm cho nó hợp lệ”.

Như vậy, controller không cần biết giá trị `items` ban đầu là `null` hay giá bị đổi thành chuỗi. Nó chỉ cần xử lý nhánh lỗi schema và quyết định cách báo cho người dùng.

### 1.2. Xác thực không thay cho mọi trách nhiệm khác

Một danh mục đúng schema không chứng minh dữ liệu còn mới, người dùng có quyền mua hàng, kho vẫn còn số lượng hay một thao tác ghi đã được dịch vụ chấp nhận. Bài này chỉ xác nhận dữ liệu đọc **đáp ứng hợp đồng cục bộ tại thời điểm kiểm tra**.

Tương tự, giới hạn số mục sau `json()` không giới hạn số byte đã tải hoặc lượng bộ nhớ parser đã dùng. Phòng thực hành hữu hạn, nhúng sẵn nên không phải ví dụ về đọc phản hồi lớn. Ứng dụng có yêu cầu về kích thước cần thiết kế việc đọc có giới hạn riêng trước khi parse.

## 2. Viết hợp đồng bằng dữ kiện cụ thể

Giả sử lớp truy cập API nhận một trang danh mục văn phòng phẩm. Không sử dụng dữ liệu này để tính tiền thật. Đơn vị tiền trong bài là đồng Việt Nam nguyên, không có phần lẻ.

Một phản hồi được chấp nhận có dạng:

```json
{
  "schemaVersion": 1,
  "currency": "VND",
  "items": [
    {
      "id": "p1",
      "name": " Bút bi ",
      "priceVnd": 5000,
      "stock": 12,
      "active": true,
      "note": " Mực xanh "
    },
    {
      "id": "p2",
      "name": "Vở ô ly",
      "priceVnd": 12000,
      "stock": 0,
      "active": false
    }
  ],
  "nextCursor": null
}
```

### 2.1. Hợp đồng của envelope

| Đường dẫn | Có bắt buộc? | Điều kiện | Kết quả ứng dụng |
| --- | --- | --- | --- |
| `$` | Có | Object dữ liệu, không `null`, không array | Object mới |
| `$.schemaVersion` | Có | Đúng số `1`, không tự nhận phiên bản khác | `1` |
| `$.currency` | Có | Đúng chuỗi `VND` | `VND` |
| `$.items` | Có | Array từ 0 đến 8 phần tử | Mảng các mục đã kiểm tra |
| `$.nextCursor` | Không | Nếu có: `null` hoặc chuỗi 1–40 ký tự ASCII gồm chữ, số, `_`, `-` | Thiếu hoặc `null` thành `null` |
| Trường khác | Không dùng | Bỏ qua, không sao chép vào mô hình | Không có trong đầu ra |

Cursor chỉ là token dữ liệu của ví dụ; bài không gửi nó tới đâu. Không diễn giải token thành đường dẫn hoặc URL.

### 2.2. Hợp đồng của từng mục

| Trường | Điều kiện | Có chuẩn hóa? |
| --- | --- | --- |
| `id` | Chuỗi `p` theo sau bởi 1–4 chữ số; không trùng mã trong cùng trang | Không trim, không đổi hoa/thường |
| `name` | Chuỗi; sau `trim()` dài 1–60 Unicode code point | Có trim |
| `priceVnd` | Số nguyên an toàn, trong khoảng 0–100.000.000 | Không ép chuỗi sang số |
| `stock` | Số nguyên an toàn, trong khoảng 0–10.000 | Không làm tròn |
| `active` | Boolean thực sự | Không gọi `Boolean()` |
| `note` | Không bắt buộc; nếu có là `null` hoặc chuỗi trim dài tối đa 120 code point | Thiếu/`null` thành chuỗi rỗng |
| Trường khác | Không tham gia hợp đồng | Bỏ qua |

Mã đầu ra bổ sung `available = active && stock > 0`. Đây là trạng thái gợi ý hiển thị trong danh mục giả, không phải lời hứa tồn kho của sản phẩm thật.

Độ dài theo code point giúp bài không vô tình tính một số ký tự bổ sung thành hai đơn vị UTF-16. Nó vẫn **không phải số ký tự người đọc cảm nhận**: chữ kèm dấu tổ hợp hoặc một cụm emoji có thể gồm nhiều code point. Hãy ghi chính xác đơn vị của giới hạn, không chỉ viết “60 ký tự” rồi để người tích hợp đoán.

### 2.3. Thiếu, `null`, rỗng và sai kiểu không giống nhau

- Không có `note`: bên gửi không cung cấp ghi chú; hợp đồng này cho phép.
- `note: null`: bên gửi chủ ý biểu diễn không có ghi chú; hợp đồng cũng cho phép.
- `note: "   "`: sau trim là chuỗi rỗng; vẫn cho phép vì ghi chú không bắt buộc.
- `note: 12`: sai kiểu; không đổi số thành chữ giúp bên gửi.
- Không có `active`: lỗi, dù ta có thể nghĩ mặc định `false` là an toàn.
- `stock: 0`: dữ kiện hợp lệ; không thay bằng giá trị dự phòng vì nó falsy.

Một phép gán như `const stock = raw.stock || 10` phá hỏng phân biệt giữa số 0 hợp lệ và không có trường. `??` cũng không thay cho schema: nó vẫn gộp thiếu và `null`, trong khi hợp đồng có thể cần phân biệt chúng.

## 3. Tránh ba kiểu “xác thực” chỉ làm dịu lỗi

### 3.1. Không ép dữ liệu thành kiểu mình mong muốn

```javascript
const received = { priceVnd: "5000", active: "false" };
console.log(Number(received.priceVnd)); // 5000, nhưng đã đổi hợp đồng
console.log(Boolean(received.active)); // true, không phải false
```

Hai chuyển đổi này có thể là một quy tắc nhập liệu hợp lý trong ngữ cảnh khác. Nhưng chúng không xác nhận rằng API đã trả giá số và cờ boolean. Trong bài, sai kiểu phải được phát hiện ngay tại ranh giới.

Một hệ thống muốn tương thích với cả giá số lẫn giá chuỗi cần một hợp đồng chuyển đổi riêng: chuỗi theo định dạng nào, giới hạn nào, ca nào từ chối, giữ lại bằng chứng gì. Không thêm ngoại lệ chỉ để fixture đang lỗi chuyển sang xanh.

### 3.2. Không kiểm tra chỉ phần tử đầu tiên

Mảng có thể có mục thứ nhất đúng và mục thứ hai sai. Có thể hai mục đều đúng từng trường nhưng trùng `id`. Các kiểm tra cấp mảng và kiểm tra từng mục phải cùng tồn tại.

Phòng thực hành chọn **tính nguyên khối**: chỉ nhận cả trang khi mọi mục đáp ứng hợp đồng. Không lọc âm thầm những mục sai. Nếu chỉ hiện một phần, người dùng có thể hiểu nhầm danh sách đã đầy đủ. Sản phẩm muốn hiển thị phần hợp lệ phải có hợp đồng khác, số mục bị bỏ và nhãn trạng thái rõ ràng.

### 3.3. Không dùng kiểu tĩnh để thay kiểm tra lúc chạy

JSDoc hoặc TypeScript có ích khi viết mã, nhưng một khai báo kiểu hay type assertion không tự kiểm tra byte vừa được giải mã. Hàm xác thực runtime mới là nơi quyết định một giá trị có được nhận vào mô hình hay không.

Cũng đừng dùng `typeof value === "object"` một mình: `null` và array cần được phân biệt. Hàm `isRecord` trong demo chỉ dùng cho dữ liệu JSON đã parse và các fixture plain object của bài; không được giới thiệu như bộ kiểm tra mọi object JavaScript, getter hay instance tùy ý.

## 4. Thiết kế đầu ra lỗi trước khi viết giao diện

Thay vì ném toàn bộ dữ liệu hoặc ghép message native vào màn hình, mỗi lỗi schema có ba phần:

```json
{
  "path": "$.items[0].priceVnd",
  "code": "type",
  "expected": "số nguyên an toàn từ 0 đến 100000000"
}
```

- `path` xác định vị trí theo cú pháp do bài quy ước; đây không được gọi là JSON Pointer.
- `code` là mã chương trình ổn định như `required`, `type`, `range`, `format`, `duplicate`.
- `expected` là mô tả do chính ứng dụng viết, không phải bản sao giá trị nhận được.

Demo chỉ giữ tối đa tám chi tiết nhưng vẫn đếm tổng lỗi để báo số chi tiết bị lược. Không được để “đã đủ tám chi tiết” vô tình trở thành “dữ liệu hợp lệ”. Một biến đếm lỗi riêng quyết định kết quả tổng thể.

Đối với HTTP hoặc parser, controller nhận `stage` và `code` riêng. Nó không trình bày stack trace, body thô hay thông tin tài khoản. Lỗi của UI được đánh dấu `internal`, không bị đổi tên thành lỗi schema.

Trong công cụ phát triển nội bộ, một nhóm có thể cần thêm request ID hoặc mã phiên bản. Chỉ bổ sung những trường thực sự cần thiết và phù hợp với dữ liệu của hệ thống; bài học không thu thập hay lưu log bền vững.

## 5. Ví dụ hoàn chỉnh: cổng kiểm tra danh mục ngoại tuyến

**Kịch bản đầu-cuối để đối chiếu:** chạy `valid` để nhận hai mục, tên đầu `Bút bi` và `available: true`; sau đó chạy `wrong-type` để thấy lỗi `schema` tại `$.items[0].priceVnd`, mã `type`, không còn hai dòng cũ. Chạy `empty` phải nhận danh mục rỗng hợp lệ, không phải lỗi. Đầu vào của mỗi lượt là một mã trong 12 fixture; đầu ra là nhánh kết quả, mô hình mới hoặc báo cáo lỗi và trạng thái DOM tương ứng.

**Các lựa chọn thiết kế cần quan sát:** chấp nhận cả trang hoặc không công bố trang; tách lỗi theo tầng; tạo mô hình theo danh sách trường; đếm tổng lỗi độc lập với tám chi tiết; và render bằng text. Phần 6 giải thích từng quyết định cùng giới hạn của chúng.

Lưu toàn bộ khối dưới thành một tệp HTML và mở bằng trình duyệt hỗ trợ `Response`, `Object.hasOwn`, `Number.isSafeInteger` và `async`/`await`. Không cần server, package hay kết nối Internet.

Trang có 12 ca cố định. Mỗi lần chạy tạo một `Response` mới từ dữ liệu trong bộ nhớ. `fixtureTransport` là tên của adapter giả, **không phải native fetch**, không có URL đích và không thực hiện vận chuyển HTTP. Các thuộc tính của `Response` tổng hợp không chứng minh cache, CORS hay máy chủ thật đã tham gia.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
<title>Cổng kiểm tra danh mục ngoại tuyến</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; max-width: 62rem; margin: 2rem auto; padding: 0 1rem; }
  fieldset { display: flex; gap: .6rem; flex-wrap: wrap; align-items: center; }
  button, select { font: inherit; padding: .45rem; }
  :focus-visible { outline: 3px solid #154cce; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f3f6; padding: 1rem; }
  li { margin: .5rem 0; }
</style>
</head>
<body>
<h1>Cổng kiểm tra danh mục</h1>
<p>Dữ liệu cố định trong trang. Không gửi mạng, không đọc cookie, không lưu kết quả.</p>
<form id="catalog-form">
  <fieldset id="controls">
    <legend>Chọn dữ kiện kiểm thử</legend>
    <label for="fixture">Tình huống</label>
    <select id="fixture">
      <option value="valid">01 — Hợp lệ</option>
      <option value="empty">02 — Danh sách rỗng</option>
      <option value="wrong-type">03 — Giá là chuỗi</option>
      <option value="missing">04 — Thiếu active</option>
      <option value="nullable">05 — Ghi chú null</option>
      <option value="duplicate">06 — Trùng mã</option>
      <option value="extra">07 — Có trường bổ sung</option>
      <option value="bad-version">08 — Phiên bản khác</option>
      <option value="bad-root">09 — Root là array</option>
      <option value="bad-json">10 — JSON thiếu dấu đóng</option>
      <option value="http-error">11 — HTTP 503 tổng hợp</option>
      <option value="many-errors">12 — Nhiều trường sai</option>
    </select>
    <button type="submit">Kiểm tra một ca</button>
    <button id="checks" type="button">Chạy tự kiểm</button>
  </fieldset>
</form>
<p id="status" role="status">Chưa kiểm tra.</p>
<ul id="catalog"></ul>
<pre id="report" aria-label="Kết quả theo hợp đồng"></pre>
<script>
"use strict";

const MAX_ITEMS = 8;
const MAX_ISSUES = 8;
const FIXTURE_KEYS = Object.freeze([
  "valid", "empty", "wrong-type", "missing", "nullable", "duplicate",
  "extra", "bad-version", "bad-root", "bad-json", "http-error", "many-errors"
]);

function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function codePoints(text) {
  return Array.from(text).length;
}

function basePayload() {
  return {
    schemaVersion: 1,
    currency: "VND",
    items: [
      { id: "p1", name: " Bút bi ", priceVnd: 5000, stock: 12,
        active: true, note: " Mực xanh " },
      { id: "p2", name: "Vở ô ly", priceVnd: 12000, stock: 0, active: false }
    ],
    nextCursor: null
  };
}

function validateCatalog(raw) {
  let total = 0;
  const issues = [];
  function issue(path, code, expected) {
    total += 1;
    if (issues.length < MAX_ISSUES) {
      issues.push(Object.freeze({ path, code, expected }));
    }
  }
  function fail() {
    return Object.freeze({
      ok: false,
      issues: Object.freeze(issues),
      omitted: total - issues.length
    });
  }
  function need(record, key, path) {
    if (Object.hasOwn(record, key)) return true;
    issue(path + "." + key, "required", "có trường này");
    return false;
  }
  function integer(value, min, max) {
    return Number.isSafeInteger(value) && value >= min && value <= max;
  }

  if (!isRecord(raw)) {
    issue("$", "type", "object dữ liệu, không null hoặc array");
    return fail();
  }
  if (need(raw, "schemaVersion", "$") && raw.schemaVersion !== 1) {
    issue("$.schemaVersion", "version", "đúng số 1");
  }
  if (need(raw, "currency", "$") && raw.currency !== "VND") {
    issue("$.currency", "literal", "đúng chuỗi VND");
  }

  let nextCursor = null;
  if (Object.hasOwn(raw, "nextCursor") && raw.nextCursor !== null) {
    if (typeof raw.nextCursor !== "string") {
      issue("$.nextCursor", "type", "null hoặc chuỗi token");
    } else if (!/^[A-Za-z0-9_-]{1,40}$/.test(raw.nextCursor)) {
      issue("$.nextCursor", "format", "1–40 chữ/số ASCII, _ hoặc -");
    } else {
      nextCursor = raw.nextCursor;
    }
  }

  const items = [];
  const ids = new Set();
  if (need(raw, "items", "$")) {
    if (!Array.isArray(raw.items)) {
      issue("$.items", "type", "array");
    } else if (raw.items.length > MAX_ITEMS) {
      issue("$.items", "range", "tối đa 8 mục");
    } else {
      for (let i = 0; i < raw.items.length; i += 1) {
        const path = "$.items[" + i + "]";
        const row = raw.items[i];
        if (!isRecord(row)) {
          issue(path, "type", "object dữ liệu");
          continue;
        }
        const before = total;
        let name = "";
        let note = "";
        if (need(row, "id", path)) {
          if (typeof row.id !== "string") {
            issue(path + ".id", "type", "chuỗi mã");
          } else if (!/^p[0-9]{1,4}$/.test(row.id)) {
            issue(path + ".id", "format", "p theo sau bởi 1–4 chữ số");
          } else if (ids.has(row.id)) {
            issue(path + ".id", "duplicate", "mã duy nhất trong trang");
          } else {
            ids.add(row.id);
          }
        }
        if (need(row, "name", path)) {
          if (typeof row.name !== "string") {
            issue(path + ".name", "type", "chuỗi tên");
          } else {
            name = row.name.trim();
            if (codePoints(name) < 1 || codePoints(name) > 60) {
              issue(path + ".name", "range", "1–60 code point sau trim");
            }
          }
        }
        if (need(row, "priceVnd", path) && !integer(row.priceVnd, 0, 100000000)) {
          issue(path + ".priceVnd", typeof row.priceVnd === "number" ? "range" : "type",
            "số nguyên an toàn từ 0 đến 100000000");
        }
        if (need(row, "stock", path) && !integer(row.stock, 0, 10000)) {
          issue(path + ".stock", typeof row.stock === "number" ? "range" : "type",
            "số nguyên an toàn từ 0 đến 10000");
        }
        if (need(row, "active", path) && typeof row.active !== "boolean") {
          issue(path + ".active", "type", "boolean");
        }
        if (Object.hasOwn(row, "note") && row.note !== null) {
          if (typeof row.note !== "string") {
            issue(path + ".note", "type", "null hoặc chuỗi ghi chú");
          } else {
            note = row.note.trim();
            if (codePoints(note) > 120) {
              issue(path + ".note", "range", "tối đa 120 code point sau trim");
            }
          }
        }
        if (total === before) {
          items.push(Object.freeze({
            id: row.id, name, priceVnd: row.priceVnd, stock: row.stock,
            active: row.active, note, available: row.active && row.stock > 0
          }));
        }
      }
    }
  }
  if (total > 0) return fail();
  return Object.freeze({
    ok: true,
    data: Object.freeze({
      schemaVersion: 1, currency: "VND",
      items: Object.freeze(items), nextCursor
    })
  });
}

async function fixtureTransport(key) {
  if (!FIXTURE_KEYS.includes(key)) throw new TypeError("UNKNOWN_FIXTURE");
  const payload = basePayload();
  let value = payload;
  let status = 200;
  switch (key) {
    case "empty": payload.items = []; break;
    case "wrong-type": payload.items[0].priceVnd = "5000"; break;
    case "missing": delete payload.items[0].active; break;
    case "nullable": payload.items[0].note = null; break;
    case "duplicate": payload.items[1].id = "p1"; break;
    case "extra":
      payload.batchLabel = "Đợt A";
      payload.items[0].displayColor = "xanh";
      break;
    case "bad-version": payload.schemaVersion = 2; break;
    case "bad-root": value = []; break;
    case "http-error": status = 503; value = { message: "Tạm nghỉ" }; break;
    case "many-errors":
      payload.items = [0, 1, 2].map((index) => ({
        id: "p" + (index + 1), name: 7, priceVnd: "5000",
        stock: -1, active: "false", note: 5
      }));
      break;
  }
  const body = key === "bad-json" ? '{"schemaVersion":1' : JSON.stringify(value);
  return new Response(body, {
    status, headers: { "Content-Type": "application/json; charset=utf-8" }
  });
}

async function readCatalog(response) {
  if (response.status !== 200) {
    return { ok: false, stage: "http", code: "HTTP_STATUS", status: response.status };
  }
  const media = (response.headers.get("Content-Type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (media !== "application/json") {
    return { ok: false, stage: "media", code: "JSON_MEDIA_REQUIRED" };
  }
  let raw;
  try {
    raw = await response.json();
  } catch (error) {
    return {
      ok: false,
      stage: error instanceof SyntaxError ? "parse" : "read",
      code: error instanceof SyntaxError ? "INVALID_JSON" : "BODY_READ_FAILED"
    };
  }
  const result = validateCatalog(raw);
  if (!result.ok) {
    return { ok: false, stage: "schema", code: "CATALOG_CONTRACT",
      issues: result.issues, omitted: result.omitted };
  }
  return { ok: true, data: result.data };
}

async function runChecks() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("CHECK_FAILED: " + label);
    passed += 1;
  }
  const matrix = [
    ["valid", "ok", 2], ["empty", "ok", 0],
    ["wrong-type", "schema"], ["missing", "schema"], ["nullable", "ok", 2],
    ["duplicate", "schema"], ["extra", "ok", 2], ["bad-version", "schema"],
    ["bad-root", "schema"], ["bad-json", "parse"],
    ["http-error", "http"], ["many-errors", "schema"]
  ];
  for (const [key, expected, count] of matrix) {
    const response = await fixtureTransport(key);
    const result = await readCatalog(response);
    check(result.ok === (expected === "ok"), key + ": nhánh");
    check(result.ok ? result.data.items.length === count : result.stage === expected,
      key + ": nội dung kết quả");
  }
  const test = (change) => { const raw = basePayload(); change(raw); return validateCatalog(raw); };
  check(!validateCatalog(null).ok, "root null");
  check(!validateCatalog([]).ok, "root array");
  check(!test(x => { x.schemaVersion = "1"; }).ok, "version chuỗi");
  check(!test(x => { delete x.currency; }).ok, "currency bắt buộc");
  check(!test(x => { x.items = null; }).ok, "items null");
  check(!test(x => { x.items = Array.from({ length: 9 }, (_, i) => ({ ...x.items[0], id: "p" + i })); }).ok,
    "quá tám mục");
  check(test(x => { x.items[0].priceVnd = 0; }).ok, "giá không");
  check(!test(x => { x.items[0].priceVnd = -1; }).ok, "giá âm");
  check(!test(x => { x.items[0].priceVnd = 1.5; }).ok, "giá lẻ");
  check(test(x => { x.items[0].priceVnd = 100000000; }).ok, "giá cận trên");
  check(!test(x => { x.items[0].priceVnd = 100000001; }).ok, "giá vượt cận");
  check(test(x => { x.items[0].stock = 10000; }).ok, "stock cận trên");
  check(!test(x => { x.items[0].stock = true; }).ok, "stock boolean");
  check(test(x => { x.items[0].active = false; }).ok, "boolean false");
  check(!test(x => { x.items[0].active = "false"; }).ok, "boolean chuỗi");
  check(!test(x => { x.items[0].name = "   "; }).ok, "tên trắng");
  check(test(x => { x.items[0].name = "🖊".repeat(60); }).ok, "60 code point");
  check(!test(x => { x.items[0].name = "🖊".repeat(61); }).ok, "61 code point");
  check(test(x => { x.items[0].note = null; }).data.items[0].note === "", "note null");
  check(test(x => { delete x.items[0].note; }).data.items[0].note === "", "note thiếu");
  check(!test(x => { x.items[0].note = "a".repeat(121); }).ok, "note quá dài");
  check(test(x => { delete x.nextCursor; }).data.nextCursor === null, "cursor thiếu");
  check(test(x => { x.nextCursor = "trang_2-A"; }).data.nextCursor === "trang_2-A", "cursor hợp lệ");
  check(!test(x => { x.nextCursor = 2; }).ok, "cursor số");
  const original = basePayload();
  original.extra = "bỏ qua";
  original.items[0].extra = "bỏ qua";
  const normalized = validateCatalog(original);
  check(normalized.ok && normalized.data.items[0].name === "Bút bi", "trim đầu ra");
  check(original.items[0].name === " Bút bi ", "không đổi đầu vào");
  check(!Object.hasOwn(normalized.data, "extra") && !Object.hasOwn(normalized.data.items[0], "extra"),
    "chỉ sao chép trường đã chọn");
  check(Object.isFrozen(normalized.data) && Object.isFrozen(normalized.data.items), "đóng băng envelope/mảng");
  check(Object.isFrozen(normalized.data.items[0]), "đóng băng mục");
  check(normalized.data.items[0].available && !normalized.data.items[1].available, "available dẫn xuất");
  const duplicate = test(x => { x.items[1].id = "p1"; });
  check(!duplicate.ok && duplicate.issues[0].path === "$.items[1].id", "đường dẫn trùng mã");
  const many = await readCatalog(await fixtureTransport("many-errors"));
  check(!many.ok && many.issues.length === 8 && many.omitted === 7, "giới hạn chi tiết, vẫn báo tổng");
  const wrongMedia = await readCatalog(new Response("{}", { headers: { "Content-Type": "text/plain" } }));
  check(!wrongMedia.ok && wrongMedia.stage === "media", "loại nội dung không khớp");
  return passed;
}

const form = document.querySelector("#catalog-form");
const controls = document.querySelector("#controls");
const select = document.querySelector("#fixture");
const checkButton = document.querySelector("#checks");
const statusLine = document.querySelector("#status");
const catalog = document.querySelector("#catalog");
const report = document.querySelector("#report");
let running = false;

function render(result) {
  catalog.replaceChildren();
  if (!result.ok) {
    statusLine.textContent = "Không nhận danh mục: " + result.stage + ".";
    report.textContent = JSON.stringify(result, null, 2);
    return;
  }
  for (const item of result.data.items) {
    const li = document.createElement("li");
    li.textContent = item.name + " — " + item.priceVnd + " VND — " +
      (item.available ? "có thể chọn trong mô hình" : "chưa thể chọn trong mô hình") +
      (item.note ? " — " + item.note : "");
    catalog.append(li);
  }
  statusLine.textContent = result.data.items.length === 0 ?
    "Danh mục hợp lệ nhưng chưa có mục." : "Đã nhận " + result.data.items.length + " mục hợp lệ.";
  report.textContent = JSON.stringify({ ok: true, data: result.data }, null, 2);
}

async function runAction(action) {
  if (running) return;
  running = true;
  controls.disabled = true;
  catalog.replaceChildren();
  report.textContent = "";
  statusLine.textContent = "Đang kiểm tra dữ liệu nhúng…";
  try {
    await action();
  } catch {
    catalog.replaceChildren();
    statusLine.textContent = "Lỗi nội bộ của bản thực hành.";
    report.textContent = JSON.stringify({ ok: false, stage: "internal", code: "DEMO_FAILURE" }, null, 2);
  } finally {
    running = false;
    controls.disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const key = select.value;
  void runAction(async () => render(await readCatalog(await fixtureTransport(key))));
});
checkButton.addEventListener("click", () => {
  void runAction(async () => {
    const passed = await runChecks();
    statusLine.textContent = "Tự kiểm hợp đồng đạt " + passed + " điều kiện.";
    report.textContent = "Đây là kiểm tra fixture và logic; không phải bằng chứng thử trình duyệt hay dịch vụ thật.";
  });
});
</script>
</body>
</html>
```

## 6. Đọc thiết kế theo trách nhiệm, không chỉ theo dòng mã

### 6.1. Cổng vào không sửa lỗi thay bên gửi

`validateCatalog` kiểm tra các trường bắt buộc bằng `Object.hasOwn`. Sau đó mới đọc và kiểm tra giá trị. Nó không dùng `in` để coi trường thừa kế là dữ kiện của object đầu vào. Ngữ nghĩa kiểm tra thuộc tính riêng được mô tả trong [ECMAScript: Object.hasOwn](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.hasown).

`need()` giúp một trường thiếu tạo lỗi `required`, không đồng thời tạo thêm lỗi `type` cho cùng sự thiếu đó. Mục tiêu không phải tạo càng nhiều lỗi càng tốt, mà là tạo lỗi giúp người tích hợp sửa đúng điểm.

Bộ kiểm tra vẫn tiếp tục với các mục khác trong giới hạn tám mục để có báo cáo hữu ích. Nhưng nếu tổng lỗi khác không, toàn bộ trang bị từ chối; mảng tạm `items` không được công bố. Vì vậy, kiểm tra mục thứ nhất đúng không thể vô tình đưa một trang nửa đúng vào giao diện.

### 6.2. Phân biệt kiểm tra và chuẩn hóa có chủ ý

Ta cho phép trim tên và ghi chú vì hợp đồng đã công bố quyết định đó. Không trim mã hoặc đổi `vnd` thành `VND` một cách ngầm định. Mọi thay đổi đều có ý nghĩa cụ thể, không phải “cố sửa mọi thứ”.

`Number.isSafeInteger` không ép kiểu chuỗi thành số. Nó cũng loại giá trị không phải số nguyên an toàn; giới hạn nghiệp vụ hẹp hơn tiếp tục được kiểm tra bằng khoảng. Xem [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger). Với tiền lẻ hoặc loại tiền khác, cần thay hợp đồng dữ liệu, không chỉ thay cách in chữ `VND`.

`available` được tính từ hai trường đã kiểm tra. UI không cần lặp lại biểu thức với dữ liệu chưa biết kiểu. Nếu quy tắc nghiệp vụ đổi, điểm tạo mô hình là nơi dễ tìm và kiểm thử hơn nhiều thành phần DOM rải rác.

### 6.3. Tạo bản sao theo danh sách trường được giữ

Không có `return { ...raw }` hoặc `return { ...row }` trong nhánh thành công. Danh mục ứng dụng chỉ giữ các trường đã định nghĩa. Một trường bổ sung như `displayColor` được bỏ qua; đó là lựa chọn tương thích của bài, không phải lỗi mặc định của JSON.

Chiến lược này cho phép bên gửi thêm một trường không liên quan mà client cũ vẫn hoạt động. Nhưng đổi kiểu của `priceVnd` hoặc đổi ý nghĩa phiên bản là thay đổi khác: bộ kiểm tra không coi chúng là phần mở rộng vô hại.

`Object.freeze` trong demo giúp phát hiện sửa đổi ngoài ý định trên mô hình đầu ra. Freeze thông thường là nông, nên mã chủ động freeze từng mục, mảng và envelope; các trường mục ở đây đều là primitive. Nếu thêm một object lồng bên trong, phải xem lại chính sách sở hữu và sao chép. Không được gọi cách này là “đóng băng sâu cho mọi object”.

### 6.4. Ranh giới bắt ngoại lệ đủ nhỏ

Trong `readCatalog`, `try` chỉ bao quanh bước đọc JSON. `SyntaxError` được phân loại thành `parse`; lỗi đọc khác thành `read`. Đây là phân loại cho `Response` và phạm vi cùng môi trường của bài, không phải cam kết mọi ngoại lệ từ adapter tùy ý đều có cùng dạng.

Validator không dựa vào `throw` cho dữ liệu không đáp ứng hợp đồng. Nó trả một kết quả bình thường, nên sai giá không làm nhảy qua nhiều tầng `catch`. Nếu lập trình viên làm hỏng UI hoặc fixture, `runAction` đánh dấu `internal`, rồi mở lại điều khiển trong `finally`.

Không biến một lỗi chưa biết thành danh mục rỗng. `empty` là một kết quả hợp lệ có `items: []`; `schema` là dữ liệu không thể nhận. Hai trạng thái có thể cùng không có thẻ sản phẩm trên màn hình nhưng không được dùng chung thông báo.

### 6.5. Danh sách cũ phải được xử lý có chủ đích

Trang xóa danh sách cũ khi bắt đầu mỗi lượt và khi render. Chạy ca hợp lệ rồi ca sai giá không được để lại hai mục thành công bên dưới thông báo từ chối. Một sản phẩm có thể chọn giữ dữ liệu lần trước, nhưng phải có nhãn và quy tắc riêng; không để trạng thái cũ ngụy trang thành kết quả vừa được kiểm tra.

Tất cả tên và báo cáo đi qua `textContent`. Kiểm tra schema không phải giấy phép để dùng dữ liệu làm HTML. Bài cũng không cố chứng minh khả năng tiếp cận chỉ từ sự có mặt của `label`, `role="status"` và kiểu focus: bàn phím, trình đọc màn hình và bố cục vẫn cần thử bằng công cụ thật khi đánh giá trải nghiệm đó.

### 6.6. Giới hạn đúng chỗ, không hứa quá mức

Tám mục và tám chi tiết lỗi làm fixture nhỏ, dễ đối chiếu. Nó không phải biện pháp giới hạn HTTP body trước parser. `codePoints` duyệt chuỗi đã có trong bộ nhớ; một giới hạn sau đó không đảo ngược chi phí đã dùng để parse hay tạo chuỗi.

Demo không có retry, cache, tải trang tiếp, lưu trữ, đăng nhập hay vận chuyển thật. Meta CSP nêu ý định không kết nối, nhưng bằng chứng quan trọng trong mã là không có lời gọi gửi mạng. Mọi báo cáo thử nghiệm phải giữ nguyên phạm vi này.

## 7. Ma trận thao tác và kết quả tự đối chiếu

Mỗi ca bắt đầu từ một payload mới. Không cộng dồn thay đổi từ ca trước.

| Ca | Kết quả cần thấy | Điều đang được kiểm tra |
| --- | --- | --- |
| `valid` | Hai mục, tên đầu là `Bút bi`, ghi chú `Mực xanh` | Nhận dữ liệu và chuẩn hóa có khai báo |
| `empty` | Thông báo danh mục hợp lệ nhưng chưa có mục | Rỗng không phải lỗi schema |
| `wrong-type` | `schema`, đường dẫn `$.items[0].priceVnd`, mã `type` | Không ép chuỗi giá |
| `missing` | `schema`, đường dẫn `$.items[0].active`, mã `required` | Thiếu không thành giá trị mặc định |
| `nullable` | Thành công; ghi chú mục đầu thành `""` | `null` được cho phép đúng trường |
| `duplicate` | `schema`, đường dẫn `$.items[1].id`, mã `duplicate` | Ràng buộc giữa nhiều mục |
| `extra` | Thành công; không có `batchLabel` hoặc `displayColor` trong đầu ra | Chỉ sao chép trường hợp đồng |
| `bad-version` | `schema` với mã `version` | Không đoán hợp đồng phiên bản mới |
| `bad-root` | `schema` ở `$` | Array không phải envelope |
| `bad-json` | `parse`, không có báo cáo lỗi trường | Parser dừng trước schema |
| `http-error` | `http`, status 503 | Không đưa body thông báo vào validator danh mục |
| `many-errors` | Tám chi tiết, `omitted: 7` | Tổng 15 lỗi vẫn bị từ chối dù giới hạn chi tiết |

Hành trình nên thử:

1. Chạy `valid`, đọc hai dòng danh mục và báo cáo đã chuẩn hóa.
2. Chuyển sang `wrong-type`; xác nhận hai dòng cũ biến mất và giá không bị đổi thành 5000.
3. Chạy `empty`; so sánh thông báo với lỗi ở bước trước.
4. Chạy `extra`; tìm trong báo cáo để thấy chỉ các trường đã chọn còn lại.
5. Chạy `many-errors`; đếm tám chi tiết và kiểm tra bảy chi tiết bị lược.
6. Chạy tự kiểm; bản gốc trả 57 điều kiện đạt. Dùng kết quả này làm đối chiếu logic, không thay cho hành trình thật trên trình duyệt.

## 8. Thiết kế kiểm thử để biết chính xác điều gì đã đạt

`runChecks()` có hai lớp: ma trận đi từ `Response` tổng hợp qua parser đến validator; và các phép kiểm tra trực tiếp giá trị biên của validator. Nó kiểm tra trim, không sửa nguồn, cờ dẫn xuất, mảng rỗng, giới hạn và bỏ trường bổ sung.

Không chỉ kiểm tra `ok === false`. Với một lỗi cụ thể, còn cần xác nhận `stage`, `path` hoặc `code` mong đợi. Nếu một lỗi sai bị chặn ở nhầm nơi, kết quả đỏ có thể che lỗi thiết kế. Ví dụ, bài thử “thiếu active” phải hỏng ở schema, không vì fixture vô tình có JSON sai cú pháp.

Hãy tách ít nhất những nhóm sau khi đưa ý tưởng vào dự án:

- **Kiểm thử validator thuần:** tạo object nhỏ; xét từng trường, cận và quan hệ.
- **Kiểm thử adapter:** nhận đúng mã, media type, parse và ánh xạ kết quả schema.
- **Kiểm thử controller:** lỗi rồi thành công lại, hai hành trình độc lập, mở khóa giao diện.
- **Kiểm thử trình duyệt:** thao tác thật, thông báo đọc được, focus không mất và dữ liệu cũ không gây nhầm.
- **Kiểm thử tích hợp có hợp đồng:** đối chiếu với phản hồi mẫu đã được nhóm API phê duyệt trong môi trường được phép.

Hai nhóm cuối không được suy ra từ Node-native `Response` hoặc một DOM shim. Ngược lại, một lượt bấm thành công trên trình duyệt cũng không thay hết các kiểm tra biên của hàm thuần.

### Chọn thư viện hoặc mô tả schema khi hợp đồng lớn hơn

Khi có nhiều object lồng, kiểu hợp, phiên bản hoặc hợp đồng dùng chung nhiều client, việc giữ mọi nhánh thủ công có thể khó kiểm soát. Khi đó, một mô tả schema có máy đọc được và bộ kiểm tra phù hợp có thể giúp giảm sai lệch. Nhưng vẫn phải quyết định chính sách: ép kiểu hay từ chối, có giữ trường lạ không, lỗi được trình bày thế nào và chỗ nào tạo mô hình ứng dụng.

Bài không giả định cài một thư viện nào. Đừng thay validator rồi coi mọi mặc định của công cụ là quyết định sản phẩm. Đối chiếu lại toàn bộ ca có chủ ý, đặc biệt số không, `false`, trường thiếu và `null`.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Giá từ số thành chuỗi mà vẫn báo thành công | Dùng `Number()` để làm dịu lỗi hợp đồng | Kiểm tra kiểu số trước; giữ mã `type` |
| Hàng có stock 0 thành stock mặc định | Dùng `\|\|` cho dữ liệu hợp lệ falsy | Xác thực hiện diện và khoảng; không tự điền |
| Danh mục bị thiếu vài mục nhưng không có cảnh báo | Lọc mục sai rồi trả thành công | Áp chính sách nguyên khối hoặc thiết kế kết quả một phần riêng |
| `null` gây lỗi truy cập thuộc tính sâu | Dùng `typeof` đơn lẻ hoặc destructure quá sớm | Kiểm tra record trước khi truy cập |
| Mục thứ hai ghi đè mục thứ nhất | Không kiểm tra `id` trùng trong trang | Dùng `Set` sau khi mã đáp ứng định dạng |
| Thêm field không liên quan làm toàn bộ ứng dụng hỏng | Chính sách trường lạ chưa được thống nhất | Công bố bỏ qua hoặc từ chối; kiểm thử đúng chính sách đã chọn |
| Lỗi parse bị mô tả thành lỗi trường | `try/catch` ôm mọi tầng và mất dấu giai đoạn | Giữ `stage` riêng và validator trả kết quả |
| Tên sau chuẩn hóa đổi cả dữ liệu nguồn | Sửa trực tiếp object vừa parse | Tạo mô hình mới bằng danh sách trường |
| Đủ tám lỗi rồi bất ngờ trả thành công | Dùng độ dài mảng bị cắt làm bằng chứng không còn lỗi | Tách tổng lỗi khỏi danh sách chi tiết |
| Kiểm tra đúng nhưng UI vẫn hiểu sai | Giao diện dùng raw hoặc trạng thái cũ | Chỉ render `result.data` khi `ok`; xử lý dữ liệu cũ có chủ đích |

## Bài thực hành

Mỗi bài bắt đầu từ một bản sao HTML gốc. Chỉ thay dữ liệu hoặc hàm cục bộ được chỉ định; không thêm gọi mạng hay tài khoản. Đặt đoạn kiểm tra bổ sung trong cùng `script`, sau khai báo các hàm và trước các thao tác sử dụng nếu cần.

### Bài 1. Viết dự đoán trước khi chạy (cơ bản)

Từ `basePayload()`, tạo ba bản độc lập:

1. Đặt giá mục đầu bằng 0.
2. Đặt `active` mục đầu bằng chuỗi `"false"`.
3. Xóa `note` mục đầu.

Với mỗi bản, viết `ok`, giá trị hoặc đường dẫn lỗi mong đợi. Chạy `validateCatalog` để đối chiếu; không thay validator.

### Bài 2. Chứng minh không trả trang nửa hợp lệ (biên dữ liệu)

Chỉ sửa `stock` mục thứ hai thành -1. Viết một phép kiểm tra xác nhận kết quả không có `data`, dù mục thứ nhất đúng. Sau đó khôi phục stock và xác nhận cả hai mục lại được nhận. Không viết bộ lọc để giữ một mục.

### Bài 3. Thử ranh giới mà không kết nối dịch vụ (đối chiếu các tầng)

Dùng `readCatalog` với ba `Response` tổng hợp mới:

- Status 200, `application/json`, body `null` theo cú pháp JSON.
- Status 200, `text/plain`, body chứa JSON hợp lệ của danh mục.
- Status 200, `application/json; charset=utf-8`, body danh mục gốc.

Ghi rõ `stage` hoặc số mục cho từng ca. Giải thích vì sao đổi header không tự làm giá trị `null` thành danh mục.

### Bài 4. Thêm trường bắt buộc có tập giá trị hữu hạn (mở rộng hợp đồng)

Bổ sung `unit` vào từng mục, chỉ nhận `"cai"` hoặc `"quyen"`. Hai mục gốc lần lượt dùng hai giá trị này. Giữ `unit` trong mô hình đầu ra.

Yêu cầu kiểm tra: thiếu trường, `null`, `"hop"` đều bị từ chối; hai giá trị đúng được nhận; không tự suy đơn vị từ tên sản phẩm. Điều chỉnh payload gốc và các nhánh tự tạo mục như `many-errors` để các ca độc lập khác không hỏng chỉ vì cùng thiếu trường mới.

### Bài 5. Đổi chính sách trường lạ một cách có chủ ý (thiết kế và hồi quy)

Trong bản sao riêng, yêu cầu từ chối trường lạ **chỉ ở envelope**. Các khóa được nhận là `schemaVersion`, `currency`, `items`, `nextCursor`. Trường bổ sung trên mục vẫn bị bỏ qua như cũ.

Kết quả cần đạt: `batchLabel` ở envelope tạo lỗi `unknown`; `displayColor` trên mục riêng lẻ không tạo lỗi. Giữ quy tắc tám chi tiết và tổng lỗi hiện có.

<details>
<summary>Đáp án gợi ý năm bài thực hành</summary>

### Bài 1

Giá 0 hợp lệ và giữ nguyên số 0. Chuỗi `"false"` không phải boolean, nên lỗi tại `$.items[0].active` với mã `type`; không có danh mục đầu ra. Ghi chú thiếu được chuẩn hóa thành `""`, không tạo lỗi.

```javascript
const zero = basePayload();
zero.items[0].priceVnd = 0;
console.assert(validateCatalog(zero).data.items[0].priceVnd === 0);

const textFlag = basePayload();
textFlag.items[0].active = "false";
const rejectedFlag = validateCatalog(textFlag);
console.assert(!rejectedFlag.ok && rejectedFlag.issues[0].path === "$.items[0].active");

const noNote = basePayload();
delete noNote.items[0].note;
console.assert(validateCatalog(noNote).data.items[0].note === "");
```

### Bài 2

```javascript
const partlyWrong = basePayload();
partlyWrong.items[1].stock = -1;
const rejectedPage = validateCatalog(partlyWrong);
console.assert(!rejectedPage.ok && !Object.hasOwn(rejectedPage, "data"));
console.assert(rejectedPage.issues.some(x => x.path === "$.items[1].stock"));
partlyWrong.items[1].stock = 0;
console.assert(validateCatalog(partlyWrong).data.items.length === 2);
```

Dữ liệu của mục thứ nhất có thể được tạo trong biến tạm nhưng không được công bố khi trang có lỗi. Sau khi sửa đúng, một lần kiểm tra mới tạo mô hình mới.

### Bài 3

```javascript
async function checkBoundaryExamples() {
  const a = await readCatalog(new Response("null", {
    headers: { "Content-Type": "application/json" }
  }));
  const b = await readCatalog(new Response(JSON.stringify(basePayload()), {
    headers: { "Content-Type": "text/plain" }
  }));
  const c = await readCatalog(new Response(JSON.stringify(basePayload()), {
    headers: { "Content-Type": "application/json; charset=utf-8" }
  }));
  console.assert(!a.ok && a.stage === "schema");
  console.assert(!b.ok && b.stage === "media");
  console.assert(c.ok && c.data.items.length === 2);
  return [a.ok ? "ok" : a.stage, b.ok ? "ok" : b.stage, c.ok ? c.data.items.length : c.stage];
}
```

Hàm trả `['schema', 'media', 2]`. `null` là JSON parse được nhưng không phải envelope. Header chỉ mô tả biểu diễn theo hợp đồng, không tạo ra các trường bị thiếu.

### Bài 4

Trong payload gốc, thêm `unit: "cai"` và `unit: "quyen"` ở hai mục. Trong object mà nhánh `many-errors` tự tạo, thêm `unit: "cai"` để ca này vẫn có đúng 15 lỗi cũ. Trong vòng lặp validator, trước kiểm tra `total === before`, thêm kiểm tra sau; khi tạo mô hình, thêm `unit: row.unit`.

```javascript
// Đặt trong vòng lặp có row/path/need/issue của validateCatalog.
if (need(row, "unit", path) && row.unit !== "cai" && row.unit !== "quyen") {
  issue(path + ".unit", "enum", "cai hoặc quyen");
}
```

Đoạn này không chạy độc lập ngoài validator. Khi thiếu trường, `need` báo `required`. Khi có `null` hoặc chuỗi lạ, nó báo `enum`. Hợp đồng của bài tập dùng một mã chung cho mọi giá trị ngoài tập; nếu muốn tách `type` và `enum`, phải sửa cả mô tả lẫn kiểm tra mong đợi.


Để tự kiểm tra phần tích hợp, đặt hàm sau trong cùng script **sau khi** đã sửa đúng ba chỗ: `basePayload`, nhánh tạo mục của `many-errors`, và validator/mô hình đầu ra. Hàm không tự thay validator. Gọi `checkUnitContract()` phải trả 6; bản tự kiểm gốc vẫn phải trả 57 sau các thay đổi này.

```javascript
function checkUnitContract() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("UNIT_CHECK_FAILED: " + label);
    passed += 1;
  }
  const accepted = validateCatalog(basePayload());
  check(accepted.ok && accepted.data.items[0].unit === "cai" &&
    accepted.data.items[1].unit === "quyen", "giữ hai đơn vị hợp lệ");
  for (const bad of [undefined, null, "hop"]) {
    const raw = basePayload();
    if (bad === undefined) delete raw.items[0].unit;
    else raw.items[0].unit = bad;
    const result = validateCatalog(raw);
    const expectedCode = bad === undefined ? "required" : "enum";
    check(!result.ok && result.issues.some(x =>
      x.path === "$.items[0].unit" && x.code === expectedCode), "từ chối đơn vị");
  }
  for (const unit of ["cai", "quyen"]) {
    const raw = basePayload();
    raw.items[0].unit = unit;
    check(validateCatalog(raw).data.items[0].unit === unit, "không suy đơn vị từ tên");
  }
  return passed;
}
```

Giữ nguyên tên sản phẩm khi đổi `unit` vẫn hợp lệ: tập giá trị của trường là hợp đồng riêng. Không dùng một bảng suy đoán đơn vị từ tên để làm các ca sai vượt kiểm tra.

### Bài 5

Đặt sau nhánh xác nhận root là record và trước các kiểm tra trường:

```javascript
// Đặt bên trong validateCatalog, nơi có raw và issue.
const allowedEnvelope = new Set(["schemaVersion", "currency", "items", "nextCursor"]);
for (const key of Object.keys(raw)) {
  if (!allowedEnvelope.has(key)) issue("$", "unknown", "chỉ có các trường envelope đã công bố");
}
```

Đường dẫn lỗi để ở `$` và không đưa tên khóa lạ vào báo cáo. Đây là lựa chọn đơn giản của bài tập. Không thêm cùng vòng lặp vào từng mục, nếu không chính sách đã bị mở rộng ngoài đề. Ca `extra` trong ma trận tự kiểm gốc sẽ cần đổi kỳ vọng thành `schema` cho bản sao bài tập này. Phần kiểm tra `normalized` của hàm tự kiểm cũ cũng cố ý thêm `original.extra`; bỏ dòng thêm trường envelope đó trong bản sao này, còn giữ `original.items[0].extra` để đối chiếu trường lạ trên mục. Không nhận một lượt tự kiểm cũ bị đỏ do thay hợp đồng là lỗi của parser.


Đây là bộ đối chiếu đầy đủ cho chính sách mới; đặt định nghĩa cùng script, rồi gọi `checkEnvelopePolicy().then(console.log)` để quan sát giá trị Promise fulfilled. Nó kiểm tra riêng envelope, mục và tổng lỗi để tránh sửa lan ra ngoài đề. Hàm trả 4; `runChecks()` sau khi cập nhật hai kỳ vọng nêu trên vẫn trả 57.

```javascript
async function checkEnvelopePolicy() {
  let passed = 0;
  function check(condition, label) {
    if (!condition) throw new Error("ENVELOPE_CHECK_FAILED: " + label);
    passed += 1;
  }
  const withEnvelopeExtra = basePayload();
  withEnvelopeExtra.batchLabel = "Đợt A";
  const rejected = validateCatalog(withEnvelopeExtra);
  check(!rejected.ok && !Object.hasOwn(rejected, "data") &&
    rejected.issues.some(x => x.path === "$" && x.code === "unknown"), "envelope bị từ chối");
  const withItemExtra = basePayload();
  withItemExtra.items[0].displayColor = "xanh";
  const accepted = validateCatalog(withItemExtra);
  check(accepted.ok && !Object.hasOwn(accepted.data.items[0], "displayColor"),
    "trường thêm trên mục vẫn được bỏ qua");
  const many = await readCatalog(await fixtureTransport("many-errors"));
  check(!many.ok && many.issues.length === 8 && many.omitted === 7, "không đổi giới hạn báo cáo");
  const extra = await readCatalog(await fixtureTransport("extra"));
  check(!extra.ok && extra.stage === "schema", "adapter giữ đúng tầng lỗi");
  return passed;
}
```


</details>

## Câu hỏi tự kiểm tra

1. Vì sao HTTP 200 và `response.json()` fulfilled vẫn chưa đủ để giao dữ liệu cho renderer?
2. `Object.hasOwn` giúp phân biệt trường bắt buộc bị thiếu với giá trị sai như thế nào? Nó có tự kiểm tra kiểu của giá trị không?
3. Khi `items` là `[]`, `stock` bằng 0 và `active` bằng `false`, những giá trị nào phải được giữ theo hợp đồng? Vì sao `||` dễ làm sai?
4. Vì sao giới hạn báo cáo tám chi tiết không được dùng làm điều kiện kết luận toàn bộ dữ liệu hợp lệ?
5. `Object.freeze` ở envelope có tự bảo vệ mọi object lồng bên trong không? Demo có những bước sao chép và freeze nào?
6. Kiểm tra `name` tối đa 60 code point sau `json()` có chứng minh đã giới hạn byte mạng hoặc số ký tự người đọc cảm nhận không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. HTTP chỉ qua lớp mã trạng thái; `json()` chỉ cho giá trị đã đọc và parse. Giá trị có thể là `null`, sai cấu trúc hoặc sai quan hệ giữa các mục. Chỉ nhánh `ok: true` từ cổng kiểm tra mới cung cấp mô hình cho UI.
2. Nó kiểm tra thuộc tính riêng tồn tại. Hàm `need` ghi `required` khi không có trường; nếu có, kiểm tra tiếp mới quyết định `type`, `range` hoặc mã khác. Có trường không đồng nghĩa giá trị đúng.
3. Cả ba đều có ý nghĩa hợp lệ: danh mục rỗng, hết tồn kho và cờ tắt. `||` chọn nhánh dự phòng cho mọi giá trị falsy nên có thể thay dữ kiện thật; schema kiểm tra hiện diện và giá trị theo từng trường.
4. Mảng chi tiết bị cắt chỉ phục vụ trình bày. Tổng lỗi vẫn có thể là 15 hoặc hơn tám; biến `total` quyết định từ chối còn `omitted` cho biết phần không được liệt kê.
5. Không. Freeze thông thường không duyệt cả đồ thị. Demo tạo object mới chỉ từ các trường đã chọn, freeze từng mục có trường primitive, rồi freeze mảng và envelope. Thêm object lồng phải thiết kế lại quyền sở hữu.
6. Không. Giới hạn này xét chuỗi đã có sau parse; byte và chi phí parser đã phát sinh trước đó. Code point cũng khác grapheme mà người dùng cảm nhận. Cần hợp đồng và phép đọc có giới hạn riêng nếu phạm vi dữ liệu lớn hơn.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ nhánh HTTP, media, read, parse và schema bằng các ca cố định.
- [ ] Chỉ nhận HTTP 200 và loại nội dung đã công bố; không coi header là bằng chứng schema.
- [ ] Kiểm tra root trước truy cập trường; từ chối `null` và array ở envelope.
- [ ] Trường bắt buộc dùng kiểm tra hiện diện riêng; không tự điền dữ liệu thiếu.
- [ ] Giá/stock không bị ép từ chuỗi hay boolean; giữ đúng 0 và `false` hợp lệ.
- [ ] Tên/ghi chú được trim và đo code point theo hợp đồng; mã và phiên bản không được sửa ngầm.
- [ ] Kiểm tra mọi mục và mã trùng; một mục sai khiến cả trang không có `data`.
- [ ] Tổng lỗi độc lập danh sách tám chi tiết; `many-errors` vẫn báo `omitted: 7`.
- [ ] Chỉ sao chép trường đã chọn, không sửa đầu vào; freeze đúng các tầng hiện có.
- [ ] Renderer chỉ nhận mô hình đã kiểm tra, dùng text và không để danh mục cũ đi cùng lỗi mới.
- [ ] Năm bài thực hành độc lập, có kết quả và đáp án đối chiếu; bản gốc tự kiểm trả 57.
- [ ] Báo đúng lớp bằng chứng; không nhận Node/DOM shim là thử browser, HTTP, bàn phím hay AT.

## Ghi lại giới hạn bằng chứng

Khi báo bài thực hành, tách điều đã kiểm tra khỏi điều chưa kiểm tra:

| Phạm vi | Có thể xác nhận bằng kiểm tra cục bộ trong bài | Không được suy ra |
| --- | --- | --- |
| Validator thuần | Giá trị biên, trường bắt buộc, lỗi trùng mã, mô hình mới | Mọi phản hồi của dịch vụ tương lai đều hợp lệ |
| `Response` tổng hợp | Parser và metadata của đối tượng được tạo | HTTP, CORS, cache hoặc timeout thật đã chạy |
| DOM shim nếu dùng khi kiểm thử | Callback và text mà logic gán trong mô hình có kiểm soát | Bố cục, focus, bàn phím hoặc trình đọc màn hình thật |
| Trình duyệt khi tự thao tác | Chỉ các hành trình, phiên bản và công cụ thực sự đã thử | Hỗ trợ mọi engine hoặc đạt toàn bộ yêu cầu tiếp cận |

Bộ tự kiểm công bố trong HTML không gọi `fetch`. Các hàm lỗi chỉ xử lý dữ kiện thường của danh mục, không phải bài thử khai thác. Nếu chuyển ý tưởng sang sản phẩm, hãy dùng hợp đồng được thống nhất và môi trường kiểm thử được phép, không đổi fixture thành một endpoint tùy ý.

## Kết luận

Điểm quan trọng không phải viết thật nhiều `if`, mà là khiến dữ liệu chỉ vượt qua một ranh giới có nghĩa: HTTP được chấp nhận, JSON parse được, hợp đồng đáp ứng và mô hình đầu ra rõ quyền sở hữu. Một lần thất bại phải giữ đúng loại lỗi; một lần thành công phải cho UI dữ liệu nhỏ, nhất quán và đã được kiểm tra.

Dữ liệu rỗng, giá 0, cờ `false`, trường thiếu và `null` đều cần được đối xử theo hợp đồng, không theo độ tiện tay của phép ép kiểu. Khi những quyết định đó được đặt ở ranh giới API và có fixture đối chiếu, phần điều khiển giao diện trở nên đơn giản hơn mà không phải giả vờ mọi đầu vào đều hoàn hảo.

## Tài liệu tham khảo

- [WHATWG Fetch: Body mixin](https://fetch.spec.whatwg.org/#body-mixin): đối chiếu tiêu thụ body và các phương thức đọc; schema danh mục là thiết kế riêng của bài.
- [ECMAScript: JSON.parse](https://tc39.es/ecma262/multipage/structured-data.html#sec-json.parse): tra bước phân tích JSON và giá trị JavaScript nhận được.
- [ECMAScript: Object.hasOwn](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.hasown): tra kiểm tra thuộc tính riêng cho trường bắt buộc.
- [ECMAScript: Number.isSafeInteger](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.issafeinteger): tra điều kiện số nguyên an toàn không ép kiểu.
- [ECMAScript: Object.freeze](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.freeze): đối chiếu việc hạn chế thay đổi object; không tự đóng băng toàn bộ đồ thị lồng nhau.
