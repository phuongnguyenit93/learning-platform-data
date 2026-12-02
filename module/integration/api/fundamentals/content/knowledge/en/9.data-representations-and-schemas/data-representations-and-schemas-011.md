# Ví dụ dữ liệu hợp lệ, dữ liệu biên và dữ liệu không hợp lệ

## 1. Vì sao một hợp đồng schema cần cả ba nhóm ví dụ?

Hai hệ thống có thể thống nhất “API nhận JSON” nhưng vẫn hiểu dữ liệu khác nhau. Bên gọi gửi `"quantity": "2"`, trong khi bên cung cấp cần một số nguyên; hoặc gửi `"quantity": 0`, đúng kiểu số nhưng vô nghĩa với nghiệp vụ giữ hàng. Nghiêm trọng hơn, bên gọi gửi số lượng tối đa mà tài liệu không nêu rõ và chỉ gặp lỗi khi triển khai.

Để API là **hợp đồng giao tiếp có thể kiểm chứng**, ngoài mô tả trường và kiểu dữ liệu, cần cung cấp ba nhóm ví dụ:

1. **Dữ liệu hợp lệ (valid):** đúng cấu trúc, đúng các ràng buộc và đáp ứng điều kiện nghiệp vụ của tình huống.
2. **Dữ liệu biên (boundary):** nằm tại hoặc ngay sát các giới hạn; có trường hợp vẫn hợp lệ và trường hợp phải bị từ chối.
3. **Dữ liệu không hợp lệ (invalid):** sai cú pháp, sai schema, sai ngữ nghĩa hoặc vi phạm điều kiện nghiệp vụ; cần nêu rõ lý do và hành vi phản hồi.

Một bài kiểm tra chỉ gửi “happy path” sẽ bỏ sót lỗi ở những giá trị `0`, `null`, mảng rỗng, chuỗi quá dài, ngày hết hạn, số lớn và dữ liệu bị lặp. Một bài kiểm tra chỉ dùng dữ liệu sai lại không xác nhận được các giá trị biên **đúng hợp đồng** có được chấp nhận.

| Nhóm | Câu hỏi cần trả lời | Ví dụ ở API giữ hàng |
| --- | --- | --- |
| Hợp lệ | Server có tiếp nhận và xử lý dữ liệu đúng hợp đồng? | Giữ 2 sản phẩm với mã SKU đúng cấu trúc |
| Biên hợp lệ | Server có chấp nhận đúng giá trị nhỏ nhất/lớn nhất? | Số lượng `1` hoặc `100` khi giới hạn là 1–100 |
| Biên không hợp lệ | Server có từ chối ngay ngoài giới hạn? | `0` hoặc `101` |
| Sai cấu trúc | Client có nhận lỗi có thể sửa được? | `quantity` là chuỗi, thiếu `items` |
| Sai nghiệp vụ | Dữ liệu đúng schema nhưng không thể thực hiện? | Hàng tồn thực tế không đủ |

Trong chương **Biểu diễn dữ liệu và hợp đồng schema**, những ví dụ này nối phần biểu diễn JSON với HTTP request–response, lỗi, bảo mật, tính tương thích và việc kiểm thử tích hợp.

## 2. Xây một hợp đồng mẫu để dùng xuyên suốt bài

Giả sử một hệ thống bán hàng gọi **Inventory API** để giữ hàng cho một đơn. Hợp đồng ví dụ:

```http
POST /v1/inventory-reservations HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-ORD-0001

{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 2}
  ],
  "requester": {
    "accountId": "ACC-091",
    "note": "Ưu tiên kho gần khách"
  },
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

Giả định nghiệp vụ: client yêu cầu giữ một hoặc nhiều loại hàng cho đơn; server **kiểm tra quyền, tồn kho, trạng thái đơn và giới hạn thời gian** trước khi tạo lượt giữ. Header `Idempotency-Key` giúp chống tạo trùng nếu API triển khai cơ chế tương ứng; ở đây phạm vi và thời hạn khóa cần được công bố riêng.

### 2.1. Quy tắc trường và điều kiện minh họa

| Đường dẫn trường | Kiểu JSON | Bắt buộc? | Ràng buộc của ví dụ |
| --- | --- | --- | --- |
| `orderId` | `string` | Có | `ORD-` và 4–12 ký tự chữ hoa A–Z hoặc chữ số |
| `items` | `array` | Có | 1–20 phần tử |
| `items[i].sku` | `string` | Có | `SKU-` và chính xác 4 chữ số |
| `items[i].quantity` | `integer` (theo schema) | Có | Từ `1` tới `100`, tính cả hai đầu |
| `requester` | `object` | Có | Đối tượng đại diện ngữ cảnh yêu cầu |
| `requester.accountId` | `string` | Có | `ACC-` và chính xác 3 chữ số |
| `requester.note` | `string` | Không | Nếu xuất hiện: 1–200 ký tự theo quy tắc `minLength`/`maxLength` |
| `expiresAt` | `string` | Không | Thời điểm RFC 3339, theo `format: date-time` |

Ngoài schema, hợp đồng nghiệp vụ ví dụ còn quy định:

- Người gọi chỉ được giữ hàng cho `accountId` mà token được phân quyền; **không tin giá trị accountId trong body làm bằng chứng quyền**.
- `orderId` phải là đơn đang được phép giữ hàng; mỗi SKU chỉ xuất hiện **một lần** trong `items`.
- Tổng số lượng và số lượng tồn khả dụng phải đáp ứng chính sách kho; giới hạn trên của từng `quantity` **không đồng nghĩa** tồn kho đủ.
- `expiresAt`, nếu gửi, phải nằm trong tương lai và không quá 24 giờ kể từ thời điểm server kiểm tra; nếu không gửi, server áp dụng chính sách hết hạn mặc định đã công bố.

Các ràng buộc như “tương lai so với đồng hồ server”, “đơn chưa bị hủy”, “SKU không lặp theo khóa” và “đủ tồn kho” **không được suy ra chỉ từ kiểu dữ liệu**. Chúng cần validation ngữ nghĩa/nghiệp vụ riêng và phải được kiểm thử.

### 2.2. JSON Schema làm hợp đồng cấu trúc

Một JSON Schema **Draft 2020-12** độc lập cho phần body:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateInventoryReservationRequest",
  "type": "object",
  "additionalProperties": false,
  "required": ["orderId", "items", "requester"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^SKU-[0-9]{4}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    },
    "requester": {
      "type": "object",
      "additionalProperties": false,
      "required": ["accountId"],
      "properties": {
        "accountId": {
          "type": "string",
          "pattern": "^ACC-[0-9]{3}$"
        },
        "note": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        }
      }
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

Schema trên diễn tả **những ràng buộc của body**: trường bắt buộc, kiểu, mẫu chuỗi, số lượng phần tử và giới hạn giá trị. Nó **không mô tả** token, scope, status HTTP, tính idempotent, tồn kho hoặc chính sách retry. Những phần này thuộc hợp đồng API ở các lớp khác.

**Lưu ý quan trọng về `format`:** ở JSON Schema Draft 2020-12, `format` có thể chỉ là **annotation**; việc nó được thực thi như một assertion phụ thuộc vocabulary, cấu hình và thư viện validation. Nếu API bắt buộc thời điểm hợp lệ theo RFC 3339, bên cung cấp phải **bật validation phù hợp hoặc kiểm tra độc lập**; đừng giả định có `format: "date-time"` là mọi validator sẽ tự từ chối ngày sai.

`additionalProperties: false` ở đây là **chính sách chủ ý của API ví dụ**. Trong những API cần mở rộng schema linh hoạt, từ chối mọi trường mới có thể làm giảm tương thích ngược; lựa chọn này phải được thống nhất, không áp dụng máy móc.

## 3. Dữ liệu hợp lệ: không chỉ “JSON parse được”

### 3.1. Ví dụ tối thiểu vẫn hợp lệ

```json
{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 1}
  ],
  "requester": {
    "accountId": "ACC-091"
  }
}
```

Ví dụ này vượt qua ràng buộc schema vì:

- `orderId` đúng mẫu và đủ số ký tự sau tiền tố.
- `items` chứa một phần tử, có đủ `sku` và `quantity`.
- `quantity = 1` nằm đúng **biên dưới hợp lệ**.
- `requester.accountId` đúng mẫu.
- `note` và `expiresAt` **không bắt buộc**, nên được phép vắng mặt.

Đây là **hợp lệ về schema**. Để trở thành một request **thành công về nghiệp vụ**, token còn phải hợp lệ, caller có quyền với `ACC-091`, đơn `ORD-0001` được phép giữ hàng và kho còn ít nhất một sản phẩm `SKU-1024`.

### 3.2. Ví dụ đầy đủ hợp lệ trong một bối cảnh cụ thể

```json
{
  "orderId": "ORD-ABCD1234",
  "items": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-2048", "quantity": 5}
  ],
  "requester": {
    "accountId": "ACC-091",
    "note": "Giữ hàng cho đơn giao buổi sáng"
  },
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

Giả sử server tiếp nhận tại **09:00 UTC ngày 28/11/2026**, hai SKU đều đủ tồn, đơn đang mở và caller đủ quyền: thời điểm hết hạn cách thời điểm xử lý một giờ, nên request có thể được chấp nhận. Nếu cùng JSON này được gửi **sau** 10:00 UTC, `expiresAt` không còn thỏa điều kiện “tương lai”; hợp lệ về **hình dạng dữ liệu** nhưng không hợp lệ về **quy tắc thời điểm xử lý**.

Đây là khác biệt quan trọng: **tính hợp lệ nghiệp vụ có thể phụ thuộc thời gian và trạng thái hệ thống**, không phải chỉ phụ thuộc vào chuỗi JSON.

### 3.3. Một phản hồi thành công cũng phải có hợp đồng

Ví dụ API tạo lượt giữ hàng thành công có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/inventory-reservations/RSV-9027

{
  "reservationId": "RSV-9027",
  "orderId": "ORD-ABCD1234",
  "status": "ACTIVE",
  "reservedItems": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-2048", "quantity": 5}
  ],
  "expiresAt": "2026-11-28T10:00:00Z"
}
```

`201 Created` cho biết đã tạo tài nguyên; `Location` cho biết URI của tài nguyên mới. Trong một quy trình bất đồng bộ, API có thể thiết kế `202 Accepted` và URI theo dõi tiến độ, **không được gọi “đã giữ hàng thành công” chỉ vì lệnh được tiếp nhận**. Kiểu, trạng thái và ý nghĩa của phản hồi cũng phải được mô tả/kiểm thử như request.

## 4. Dữ liệu biên: giá trị ngay tại và ngay ngoài giới hạn

**Boundary-value analysis** chọn dữ liệu tại điểm giới hạn và các giá trị kế cận. Với một trường nguyên trong đoạn đóng `[1, 100]`, bộ kiểm thử tối thiểu thường là `0, 1, 2, 99, 100, 101`. Không cần thử mọi số từ 1 tới 100 để phát hiện phần lớn lỗi so sánh `<`/`<=` hoặc `>`/`>=`.

### 4.1. Biên của `quantity`

| Giá trị `quantity` | Kết quả schema | Lý do |
| --- | --- | --- |
| `-1` | Không hợp lệ | Nhỏ hơn `minimum: 1` |
| `0` | Không hợp lệ | Vượt ngoài biên dưới |
| `1` | Hợp lệ | **Biên dưới** được bao gồm |
| `2` | Hợp lệ | Ngay trên biên dưới |
| `99` | Hợp lệ | Ngay dưới biên trên |
| `100` | Hợp lệ | **Biên trên** được bao gồm |
| `101` | Không hợp lệ | Vượt ngoài biên trên |
| `1.5` | Không hợp lệ | Không phải giá trị nguyên |
| `"1"` | Không hợp lệ | Kiểu `string`, không phải `integer` |
| `null` | Không hợp lệ | Không cho phép kiểu `null` |

**Chi tiết dễ nhầm:** trong JSON Schema, `integer` có ý nghĩa **giá trị số không có phần thập phân**, không bắt buộc cú pháp JSON phải viết không có dấu chấm. Một số biểu diễn số như `1.0` hoặc `1e0` có giá trị toán học nguyên; cần kiểm tra cách validator xử lý theo đặc tả, không dùng biểu thức chuỗi đơn giản để phân biệt số nguyên. Khi chọn thư viện trong một ngôn ngữ cụ thể, cần để ý cách parser giữ giá trị số và tính tương thích dữ liệu.

### 4.2. Biên của mảng `items`

Schema cho phép **1 tới 20 phần tử**:

| Số phần tử | Kết quả schema | Lý do |
| --- | --- | --- |
| `0` | Không hợp lệ | `minItems: 1` |
| `1` | Hợp lệ | Biên dưới |
| `2` | Hợp lệ | Ngay trên biên dưới |
| `19` | Hợp lệ | Ngay dưới biên trên |
| `20` | Hợp lệ | Biên trên |
| `21` | Không hợp lệ | `maxItems: 20` |

Không nhất thiết phải chép thủ công 20 đối tượng JSON vào tài liệu. Có thể **tạo dữ liệu biên bằng code**:

```javascript
function requestWithItemCount(count) {
  return {
    orderId: "ORD-0001",
    items: Array.from({ length: count }, (_, i) => ({
      sku: "SKU-" + String(1000 + i).padStart(4, "0"),
      quantity: 1
    })),
    requester: { accountId: "ACC-091" }
  };
}

const boundaryCases = [0, 1, 2, 19, 20, 21].map(count => ({
  count,
  request: requestWithItemCount(count),
  schemaShouldAccept: count >= 1 && count <= 20
}));
```

Các SKU tạo ra đều có đúng bốn chữ số và khác nhau trong ví dụ này. Tuy nhiên, kết quả `schemaShouldAccept` chỉ là **kỳ vọng** từ số lượng phần tử; muốn xác nhận cần chạy validator thật và sau đó, nếu cần, kiểm thử điều kiện nghiệp vụ.

### 4.3. Biên của độ dài chuỗi

`requester.note` là trường tùy chọn, nhưng khi hiện diện phải có từ **1 đến 200 ký tự** theo JSON Schema:

| Giá trị của `note` | Kết quả schema |
| --- | --- |
| Không có trường `note` | Hợp lệ |
| `""` | Không hợp lệ: độ dài 0 |
| `"A"` | Hợp lệ: độ dài 1 |
| Chuỗi 199 ký tự | Hợp lệ |
| Chuỗi 200 ký tự | Hợp lệ |
| Chuỗi 201 ký tự | Không hợp lệ |
| `null` | Không hợp lệ: không phải chuỗi |

Ví dụ tạo chuỗi biên:

```javascript
const noteCases = [
  { note: "", expected: "invalid" },
  { note: "A", expected: "valid" },
  { note: "x".repeat(200), expected: "valid" },
  { note: "x".repeat(201), expected: "invalid" }
];
```

Trong JSON Schema, `minLength` và `maxLength` đếm **ký tự Unicode theo định nghĩa của đặc tả**, không đơn thuần đếm byte UTF-8. Ví dụ chữ có dấu hoặc emoji có thể dùng nhiều byte hay nhiều code unit trong một số ngôn ngữ; việc dùng trực tiếp `string.length` của JavaScript làm validator độ dài Unicode có thể không khớp hoàn toàn với cách một JSON Schema validator chuẩn đánh giá. Cần chọn bộ kiểm tra đúng quy tắc và thống nhất cách chuẩn hóa Unicode nếu nghiệp vụ cần.

### 4.4. Biên của `orderId` và mẫu chuỗi

Regex `^ORD-[A-Z0-9]{4,12}$` cho phép từ 4 đến 12 ký tự chữ hoa/chữ số **sau** `ORD-`:

| Giá trị | Hợp lệ theo pattern? | Giải thích |
| --- | --- | --- |
| `ORD-123` | Không | Chỉ 3 ký tự sau tiền tố |
| `ORD-1234` | Có | Đủ 4 ký tự |
| `ORD-AB12CD34EF56` | Có | Đúng 12 ký tự |
| `ORD-AB12CD34EF567` | Không | 13 ký tự |
| `ord-1234` | Không | Sai chữ hoa của tiền tố |
| `ORD-12_4` | Không | Dấu gạch dưới không thuộc tập cho phép |
| `ORD-ABCD` | Có | Đủ 4 chữ cái hợp lệ |

**Đừng đồng nhất** “ID đúng pattern” với “ID tồn tại trong hệ thống”. `ORD-ABCD` đúng cấu trúc, nhưng có thể không có đơn hàng đó; khi ấy lỗi liên quan **tài nguyên hoặc nghiệp vụ**, không phải lỗi regex.

## 5. Dữ liệu không hợp lệ vì sai cú pháp JSON

Trước khi áp dụng schema, server phải đọc được body như JSON. Các ví dụ sau **không phải JSON hợp lệ**:

### 5.1. Thiếu dấu phẩy giữa các trường

```text
{
  "orderId": "ORD-0001"
  "items": []
}
```

Giữa `"ORD-0001"` và `"items"` thiếu dấu phẩy. Không thể dùng schema `required` để giải thích lỗi này vì JSON chưa parse thành một object.

### 5.2. Dùng cú pháp không thuộc JSON

```text
{
  orderId: 'ORD-0001',
  "items": [],
}
```

JSON yêu cầu tên thuộc tính và chuỗi được đặt trong dấu nháy kép, đồng thời không cho phép dấu phẩy thừa cuối object/array. JSON cũng không có comment như JavaScript.

### 5.3. Body bị cắt giữa chừng

```text
{"orderId":"ORD-0001","items":[
```

Phải phân biệt **body nhận đủ nhưng JSON sai cú pháp** với **response/request bị gián đoạn trên mạng** khiến body không đầy đủ. Phần mềm có thể báo lỗi parse trong cả hai trường hợp, nhưng nguyên nhân, khả năng retry và cách theo dõi sự cố khác nhau.

Một API thường trả `400 Bad Request` cho body JSON có cú pháp sai. Nếu `Content-Type` không được hỗ trợ (ví dụ gửi `text/plain` vào endpoint chỉ nhận JSON), `415 Unsupported Media Type` có thể phù hợp hơn. Bộ kiểm tra không nên trả lỗi nghiệp vụ “không đủ hàng” khi chưa giải mã thành công request.

## 6. Dữ liệu JSON hợp lệ nhưng không khớp schema

Những ví dụ dưới đây **parse JSON thành công** nhưng phải bị từ chối theo schema đã công bố.

### 6.1. Thiếu trường bắt buộc

```json
{
  "orderId": "ORD-0001",
  "requester": {"accountId": "ACC-091"}
}
```

Thiếu `items`. Ràng buộc `required: ["orderId", "items", "requester"]` không được thỏa. Giá trị mặc định không tự xuất hiện chỉ vì schema biết trường đó; API cần quy định rõ có tự gán trường hay không.

### 6.2. Sai kiểu dữ liệu

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": "2"}],
  "requester": {"accountId": "ACC-091"}
}
```

`"2"` là chuỗi dù nội dung trông như số. Với schema `type: "integer"`, kiểu này không hợp lệ. Nếu server tự ép `"2"` thành `2` mà không công bố, bên gọi có thể tiếp tục gửi dữ liệu sai và các client khác có hành vi khác nhau.

### 6.3. Giá trị đúng kiểu nhưng vượt giới hạn

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 101}],
  "requester": {"accountId": "ACC-091"}
}
```

`101` là số nguyên, nhưng lớn hơn `maximum: 100`. **Đúng kiểu không đồng nghĩa đúng toàn bộ schema**.

### 6.4. Mảng trống

```json
{
  "orderId": "ORD-0001",
  "items": [],
  "requester": {"accountId": "ACC-091"}
}
```

`items` vẫn là array nhưng vi phạm `minItems: 1`. Khác với trường thiếu, một mảng rỗng được client **cố ý gửi** và có thể mang ngữ nghĩa riêng; API phải định nghĩa rõ nếu muốn cho phép “không giữ hàng nào”.

### 6.5. Sai định dạng mã

```json
{
  "orderId": "ord_0001",
  "items": [{"sku": "1024", "quantity": 2}],
  "requester": {"accountId": "account-91"}
}
```

Cả ba ID đều sai pattern. Đây là lỗi validation về **cú pháp định danh**, không phải bằng chứng các tài nguyên không tồn tại.

### 6.6. Trường bổ sung không được chấp nhận

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "debug": true
}
```

`debug` không được khai báo và schema chọn `additionalProperties: false`, nên request không hợp lệ. Nếu phía cung cấp muốn cho phép client thêm metadata mở rộng, cần đổi thiết kế schema có kiểm soát và thông báo tác động tương thích.

### 6.7. `null` không đồng nghĩa trường vắng mặt

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {
    "accountId": "ACC-091",
    "note": null
  },
  "expiresAt": null
}
```

Trong schema ví dụ, `note` và `expiresAt` là **tùy chọn nhưng không nullable**. Bỏ trường đi là hợp lệ; gửi `null` thì sai kiểu. Nếu API muốn nhận `null`, cần diễn tả rõ, ví dụ `"type": ["string", "null"]` đối với trường tương ứng, đồng thời định nghĩa ý nghĩa của `null` theo nghiệp vụ.

Trong các API cập nhật bằng PATCH, `null` có thể có ý nghĩa **xóa thuộc tính** tùy định dạng patch (chẳng hạn JSON Merge Patch), khác với request tạo mới. Vì vậy, không sao chép máy móc schema `POST` sang `PATCH` mà chưa xét ngữ nghĩa cập nhật.

### 6.8. Ngày có hình dạng chuỗi nhưng không hợp lệ

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "expiresAt": "2026-02-30T10:00:00Z"
}
```

Đây là JSON hợp lệ, và `expiresAt` có kiểu `string`, nhưng ngày 30/02 không tồn tại. **Nếu validator thực thi `date-time` như assertion hoặc server có kiểm tra thời gian RFC 3339**, request cần bị từ chối. Nếu thư viện coi `format` chỉ là annotation và server không bổ sung kiểm tra, lỗi này có thể lọt qua schema validation. Đó là một trường hợp cần kiểm thử cấu hình validator.

## 7. Hợp lệ theo schema nhưng sai ngữ nghĩa hoặc nghiệp vụ

Schema mô tả cấu trúc, nhưng một request có thể không được phép thực hiện dù đúng mọi ràng buộc ở mục 2.

### 7.1. Hai dòng hàng trùng SKU

```json
{
  "orderId": "ORD-0001",
  "items": [
    {"sku": "SKU-1024", "quantity": 2},
    {"sku": "SKU-1024", "quantity": 3}
  ],
  "requester": {"accountId": "ACC-091"}
}
```

Mỗi phần tử đều đúng schema và mảng có hai phần tử. Nhưng **nghiệp vụ ví dụ cấm lặp `sku`**, nên request sai ngữ nghĩa. Chú ý `uniqueItems: true` của JSON Schema, nếu thêm vào, chỉ cấm **hai phần tử JSON giống hệt nhau**; nó **không** bảo đảm các object có cùng `sku` nhưng khác `quantity` được coi là trùng theo khóa SKU. Muốn kiểm tra tính duy nhất theo một trường, phải dùng logic riêng hoặc một mô hình dữ liệu/schema khác thích hợp.

### 7.2. Số lượng đúng giới hạn nhưng kho thiếu hàng

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 100}],
  "requester": {"accountId": "ACC-091"}
}
```

`quantity: 100` nằm đúng biên trên schema. Nhưng nếu kho chỉ còn 20 sản phẩm khả dụng, server phải từ chối theo **quy tắc tồn kho**. Không nên đổi schema `maximum` thành 20 theo dữ liệu kho biến động; `maximum: 100` giới hạn kích thước yêu cầu, còn tồn kho thực tế là trạng thái nghiệp vụ tại thời điểm xử lý.

### 7.3. `expiresAt` đã qua hoặc quá xa

```json
{
  "orderId": "ORD-0001",
  "items": [{"sku": "SKU-1024", "quantity": 2}],
  "requester": {"accountId": "ACC-091"},
  "expiresAt": "2026-11-27T08:00:00Z"
}
```

Giả sử server nhận lúc `2026-11-27T09:00:00Z`, thời điểm hết hạn đã nằm trong quá khứ. Chuỗi đúng RFC 3339, nhưng không hợp lệ theo quy tắc “phải ở tương lai”. Tương tự, một thời điểm cách hiện tại 25 giờ cũng không thỏa giới hạn 24 giờ dù vẫn hợp lệ về schema.

### 7.4. Đúng dữ liệu nhưng không được quyền

Request có `requester.accountId: "ACC-091"` đúng schema không chứng minh token có quyền thao tác cho tài khoản đó. Một caller mang token của `ACC-092` mà cố yêu cầu giữ hàng cho `ACC-091` phải bị từ chối theo chính sách phân quyền. **Trả lỗi phù hợp và không làm lộ thông tin kho hoặc đơn của tài khoản khác**.

### 7.5. Đúng schema nhưng trạng thái đơn không cho phép

Đơn `ORD-0001` có thể đã `CANCELLED` hoặc đã có lượt giữ hàng đang hiệu lực. API phải xác định việc tạo lượt giữ mới là hợp lệ, xung đột hay yêu cầu đối chiếu. JSON Schema không thể tự xác minh trạng thái này từ body.

| Tình huống | Schema | Nguyên nhân thất bại thực |
| --- | --- | --- |
| Hai object cùng `sku`, số lượng khác nhau | Có thể hợp lệ | Cấm SKU trùng theo quy tắc nghiệp vụ |
| `quantity: 100` nhưng tồn kho 20 | Hợp lệ | Không đủ hàng |
| `expiresAt` có định dạng đúng nhưng đã qua | Hợp lệ về cấu trúc/format | Thời gian không thỏa quy tắc |
| `accountId` của tenant khác | Hợp lệ | Caller không có quyền |
| `orderId` đúng mẫu nhưng đơn đã hủy | Hợp lệ | Trạng thái đơn không cho phép |

## 8. Dữ liệu biên khác nhau ở tầng giao thức, schema và nghiệp vụ

Để phân loại đúng, nên dùng một chuỗi kiểm tra logic. Thứ tự thực thi thực tế có thể khác nhau vì server/gateway thường xác thực trước khi đọc toàn bộ body; sơ đồ dưới đây mô tả **loại điều kiện**, không áp đặt thứ tự triển khai duy nhất.

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B{"HTTP, media type, body có đọc/parse được?"}
    B -->|Không| E1["Lỗi giao thức/cú pháp: thường 400 hoặc 415"]
    B -->|Có| C{"Dữ liệu đúng JSON Schema?"}
    C -->|Không| E2["Lỗi cấu trúc: 400 hoặc 422 theo hợp đồng"]
    C -->|Có| D{"Danh tính và quyền hợp lệ?"}
    D -->|Không| E3["401/403 hoặc 404 che giấu theo chính sách"]
    D -->|Có| F{"Điều kiện nghiệp vụ và trạng thái thỏa?"}
    F -->|Không| E4["Lỗi nghiệp vụ: ví dụ 409"]
    F -->|Có| G["Thực thi, trả kết quả thành công theo hợp đồng"]
```

**Không được suy diễn mọi lỗi 4xx là sai schema.** `401` liên quan xác thực, `403` liên quan quyền, `404` có thể là tài nguyên không tồn tại hoặc bị che theo quyền, `409` thường mô tả xung đột trạng thái, còn `429` liên quan giới hạn lưu lượng. Mã HTTP là **tín hiệu**, còn `error.code` và hợp đồng là phần giải thích máy đọc được.

### 8.1. Ví dụ phản hồi cho lỗi cấu trúc

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
X-Request-Id: req-3107

{
  "error": {
    "code": "SCHEMA_VALIDATION_FAILED",
    "message": "Dữ liệu đầu vào không hợp lệ",
    "requestId": "req-3107",
    "violations": [
      {
        "path": "/items/0/quantity",
        "rule": "maximum",
        "message": "quantity không được lớn hơn 100"
      }
    ]
  }
}
```

`path` trong ví dụ dùng cách viết kiểu **JSON Pointer** để chỉ vị trí trường; cấu trúc `error` là **quy ước ứng dụng minh họa**, không phải mẫu bắt buộc của HTTP. Một API có thể dùng `422 Unprocessable Content` cho một số dạng validation; phải công bố cách chọn mã nhất quán.

Phản hồi không nên echo toàn bộ body chứa dữ liệu cá nhân, secret hoặc token vào log và `violations`. Với dữ liệu nhạy cảm, có thể chỉ trả tên trường và mã quy tắc; thông tin có thể tiết lộ sự tồn tại/tồn kho cũng phải giới hạn theo quyền.

### 8.2. Ví dụ phản hồi cho xung đột nghiệp vụ

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
X-Request-Id: req-3108

{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Không đủ tồn kho khả dụng",
    "requestId": "req-3108"
  }
}
```

Nếu hợp đồng cam kết không tạo lượt giữ mới khi trả `INSUFFICIENT_STOCK`, client có thể đưa người dùng tới hướng giảm số lượng hoặc đổi sản phẩm. **Không retry liên tục cùng request `quantity: 100`** chỉ vì response không phải 2xx. Nếu trạng thái kho thay đổi về sau, đó là một bối cảnh nghiệp vụ mới cần đánh giá riêng.

## 9. Ma trận kiểm thử toàn diện cho dữ liệu mẫu

Với mỗi tình huống, cần xác nhận ít nhất **kết quả validation**, **status/mã lỗi dự kiến** và **không phát sinh tác dụng phụ khi bị từ chối** nếu hợp đồng cam kết như vậy.

| Mã test | Dữ liệu/thao tác | Schema dự kiến | Kết quả tổng thể cần kiểm tra |
| --- | --- | --- | --- |
| V01 | Minimal request với `quantity: 1` | Pass | Thành công nếu có quyền và đủ tồn kho |
| V02 | Hai SKU khác nhau, `quantity: 2` và `5` | Pass | Tạo một lượt giữ đúng các dòng |
| B01 | `quantity: 0` | Fail | Lỗi ranh giới `minimum` |
| B02 | `quantity: 1` | Pass | Chấp nhận biên dưới |
| B03 | `quantity: 100` | Pass | Chấp nhận schema; nghiệp vụ có thể từ chối do tồn |
| B04 | `quantity: 101` | Fail | Lỗi ranh giới `maximum` |
| B05 | `items: []` | Fail | Lỗi `minItems` |
| B06 | `items` có 20 phần tử đúng mẫu | Pass | Chấp nhận biên trên |
| B07 | `items` có 21 phần tử | Fail | Lỗi `maxItems` |
| B08 | Bỏ `requester.note` | Pass | Trường tùy chọn |
| B09 | `requester.note: ""` | Fail | Có mặt nhưng vi phạm `minLength` |
| B10 | `note` dài đúng 200 ký tự | Pass | Chấp nhận biên trên |
| B11 | `note` dài 201 ký tự | Fail | Lỗi `maxLength` |
| B12 | `orderId: "ORD-123"` | Fail | Dưới số ký tự tối thiểu sau tiền tố |
| B13 | `orderId` có 12 ký tự hậu tố đúng mẫu | Pass | Chấp nhận mẫu biên trên |
| B14 | `orderId` có 13 ký tự hậu tố | Fail | Quá số ký tự cho phép |
| I01 | JSON thiếu dấu phẩy | Không parse được | `400` cho cú pháp |
| I02 | `quantity: "2"` | Fail | Lỗi kiểu dữ liệu |
| I03 | `quantity: null` | Fail | Không cho phép `null` |
| I04 | Thiếu `items` | Fail | Lỗi `required` |
| I05 | Có trường `debug` | Fail | Lỗi `additionalProperties` |
| I06 | `expiresAt` là 30/02 | Fail nếu kiểm tra `date-time` như assertion | Xác minh validator thực thi kiểm tra format |
| S01 | Hai phần tử trùng `sku` | Pass | Bị từ chối theo quy tắc duy nhất nghiệp vụ |
| S02 | Số lượng đúng schema nhưng thiếu tồn | Pass | `409 INSUFFICIENT_STOCK` theo hợp đồng ví dụ |
| S03 | `expiresAt` trong quá khứ | Pass về cấu trúc và định dạng | Từ chối theo quy tắc thời gian |
| S04 | Token thuộc tài khoản khác | Pass | Từ chối theo quyền; không lộ dữ liệu |
| S05 | Đơn đã `CANCELLED` | Pass | Từ chối do trạng thái nghiệp vụ |

**Điều kiện cần thiết cho test:** cố định dữ liệu nền (tồn kho, trạng thái đơn, danh tính caller) và đóng băng/kiểm soát đồng hồ khi kiểm thử `expiresAt`. Nếu không, cùng bộ dữ liệu có thể cho kết quả khác nhau vì thời gian hoặc tồn kho thay đổi, khiến test thiếu ổn định.

## 10. Viết test tự động thay vì sao chép hàng trăm JSON

Với ứng dụng có thư viện JSON Schema validator tương thích Draft 2020-12, có thể dùng **table-driven testing**: tạo một request hợp lệ làm nền, thay đổi một thuộc tính cho mỗi case, chạy validation, so kết quả dự kiến.

### 10.1. Mã giả kiểm tra schema

```text
baseRequest = {
  orderId: "ORD-0001",
  items: [{sku: "SKU-1024", quantity: 2}],
  requester: {accountId: "ACC-091"}
}

cases = [
  {name: "min-valid", change: quantity=1, expectSchemaPass: true},
  {name: "below-min", change: quantity=0, expectSchemaPass: false},
  {name: "max-valid", change: quantity=100, expectSchemaPass: true},
  {name: "above-max", change: quantity=101, expectSchemaPass: false},
  {name: "wrong-type", change: quantity="2", expectSchemaPass: false},
  {name: "missing-items", change: remove items, expectSchemaPass: false}
]

for each testCase:
  body = deepCopy(baseRequest)
  applyChange(body, testCase.change)
  actualPass = validateJsonSchema(body)
  assert actualPass == testCase.expectSchemaPass
```

Đây là **mã giả**, không phải một chương trình chạy độc lập vì `deepCopy`, `applyChange` và `validateJsonSchema` phải được hiện thực bằng thư viện phù hợp. Phân loại riêng các test nghiệp vụ: chúng cần môi trường server mô phỏng tồn kho, xác thực/ủy quyền và trạng thái đơn hàng, không chỉ chạy JSON Schema validator.

### 10.2. So sánh chính xác dữ liệu mong đợi

Không nên kiểm thử mỗi việc server “trả lỗi” bằng một assert chung. Với request sai kiểu, nên xác nhận server chỉ ra `/items/0/quantity` và rule `type`; với dữ liệu biên 101, rule `maximum`. Với lỗi nghiệp vụ, assert mã ổn định như `INSUFFICIENT_STOCK` thay vì so nguyên văn chuỗi tiếng Việt có thể được dịch.

Khi gửi request không hợp lệ, còn nên kiểm tra **không tạo reservation** và không làm giảm tồn kho. Tuy vậy, phải lấy hậu điều kiện từ **hợp đồng của API cụ thể**: một giao dịch có validation nhiều bước có thể có log/audit ngay cả khi bị từ chối; điều cần tránh là các hiệu ứng nghiệp vụ trái với lời cam kết.

### 10.3. Kiểm thử response schema, không chỉ request

Server có thể chấp nhận request hợp lệ nhưng trả response không phù hợp, ví dụ:

```json
{
  "reservationId": 9027,
  "status": "ACTIVE",
  "reservedItems": [
    {"sku": "SKU-1024", "quantity": "2"}
  ]
}
```

Nếu hợp đồng response yêu cầu `reservationId` và `quantity` có kiểu khác, đây là **vi phạm hợp đồng ở phía cung cấp**. Cần kiểm tra cả body phản hồi thành công và lỗi, status HTTP, `Content-Type`, `Location` khi tạo tài nguyên, và cách xử lý body trống ở `204 No Content` nếu endpoint cho phép.

## 11. Các trường hợp dễ bỏ sót khi có nhiều hệ thống và ngôn ngữ

### 11.1. Phân biệt `0`, `false`, `""`, `null` và trường không có

Năm trường hợp này khác nhau trong JSON:

| Biểu diễn | Kiểu JSON / trạng thái | Rủi ro triển khai |
| --- | --- | --- |
| `0` | `number` | Có thể là giá trị hợp lệ ở miền khác; không nên xem như trường “thiếu” vì falsy |
| `false` | `boolean` | Có ý nghĩa phủ định rõ ràng; không nên bỏ khi serialize chỉ vì falsy |
| `""` | `string` rỗng | Có thể sai `minLength` nhưng khác `null` |
| `null` | Kiểu `null` | Không đồng nghĩa vắng mặt nếu schema/semantics khác |
| Không có field | Thuộc tính vắng mặt | Hợp lệ hay sai phụ thuộc `required` và quy ước default |

Trong một số ngôn ngữ, code kiểu `if (!value)` có thể gộp nhiều giá trị ở trên và xử lý sai. Validation API cần phân biệt **trường tồn tại**, **kiểu giá trị** và **ràng buộc của giá trị**.

### 11.2. Số lớn và độ chính xác

JSON có kiểu `number` nhưng không có kiểu số thập phân tiền tệ riêng. Những số nguyên rất lớn có thể vượt vùng biểu diễn chính xác của một số runtime sử dụng IEEE 754 binary64, ví dụ JavaScript. Cần quy định phạm vi số an toàn, và với tiền tệ thường cân nhắc **số nguyên đơn vị nhỏ nhất** kèm đơn vị tiền hoặc biểu diễn thập phân dưới dạng chuỗi có quy tắc riêng.

Ví dụ tiền được biểu diễn bằng:

```json
{
  "amountMinor": 150000,
  "currency": "VND"
}
```

Trường này chỉ có nghĩa khi hợp đồng định nghĩa **`amountMinor` dùng đơn vị nào cho `currency`**. Không thể chỉ nhìn `150000` mà quyết định số tiền đúng. Trong API giữ hàng ở bài này, `quantity` là số đếm sản phẩm, không phải tiền hoặc số hộp; tên và kiểu cũng chưa đủ nếu đơn vị bị hiểu sai.

### 11.3. Dữ liệu Unicode, khoảng trắng và chuẩn hóa

Chuỗi tên hoặc ghi chú có thể chứa tiếng Việt, emoji, dấu cách đầu/cuối hoặc tổ hợp ký tự Unicode tương đương về hiển thị nhưng khác biểu diễn. Nếu nghiệp vụ cần trim, chuẩn hóa Unicode, cấm ký tự điều khiển hoặc giới hạn độ dài khi hiển thị, hãy **đưa quy tắc đó vào hợp đồng và test**. Không được âm thầm trim mọi trường, nhất là mật khẩu, chữ ký hoặc định danh mà whitespace có thể có ý nghĩa.

### 11.4. Thuộc tính trùng tên và thứ tự khóa

Một JSON object không được dùng thứ tự thuộc tính làm ý nghĩa nghiệp vụ. Ví dụ server không nên yêu cầu `orderId` xuất hiện trước `items` nếu schema không nói đến điều đó. Nếu request chứa **hai khóa JSON giống nhau** trong cùng object, các parser có thể xử lý khác nhau; một số lấy giá trị cuối, một số báo lỗi. Hệ thống tích hợp nên có chính sách rõ (thường từ chối đầu vào mơ hồ), nhất là trước khi xác minh chữ ký hoặc kiểm tra quyền.

### 11.5. Metadata HTTP và kích thước request

Schema không thay thế quy tắc giao thức: `Content-Type`, encoding, giới hạn body, auth, request ID và idempotency đều phải được xử lý. Một JSON hợp lệ nhưng có body quá lớn có thể bị từ chối `413 Content Too Large`; một request đúng schema nhưng thiếu token có thể nhận `401 Unauthorized`. Không nên báo mọi trường hợp này thành `SCHEMA_VALIDATION_FAILED`.

## 12. Tương thích schema: ví dụ thay đổi có thể phá hợp đồng

| Thay đổi từ phiên bản hiện tại | Tác động có thể xảy ra |
| --- | --- |
| Đổi `quantity` từ integer sang string | Client gửi số đúng hợp đồng cũ có thể bị từ chối; phá tương thích |
| Giảm `maximum` từ 100 xuống 50 | Các request hợp lệ với 51–100 trước đó trở thành không hợp lệ |
| Đổi `items.minItems` từ 1 thành 2 | Request một SKU hợp lệ trước đây bị từ chối |
| Biến `requester.note` từ tùy chọn thành bắt buộc | Client cũ bỏ `note` bị lỗi `required` |
| Cho phép thêm `metadata` tùy chọn | Có thể mở rộng tương thích nếu server/client và chính sách trường bổ sung phù hợp |
| Đổi `additionalProperties` từ `false` sang `true` | Server nới nhận input, nhưng cần cân nhắc bảo mật và xử lý dữ liệu không mong đợi |
| Siết regex `orderId` hoặc thay không gian ID | ID hợp lệ trước đây có thể không hợp lệ |
| Đổi ý nghĩa `expiresAt` từ UTC sang múi giờ địa phương | Rủi ro ngữ nghĩa lớn dù kiểu `string` không đổi |
| Thêm giá trị enum vào response | Client cũ có thể không xử lý được nếu giả định danh sách enum đóng |

**Hợp đồng có nhiều lớp:** cú pháp/schema, ý nghĩa trường, hành vi/lỗi và bảo mật. Một thay đổi nhìn như “chỉ sửa validation” có thể phá luồng nghiệp vụ của consumer. Trước khi áp dụng, cần có bộ test valid/invalid ở hai phía, thông báo đối tác, và kế hoạch chuyển đổi nếu thay đổi không tương thích.

## 13. Bài tập thực hành: thiết kế bộ ví dụ riêng

Một API giao vận nhận:

```json
{
  "shipmentId": "SHP-9027",
  "packages": [
    {
      "weightGrams": 500,
      "fragile": false
    }
  ],
  "deliveryNote": "Gọi trước khi giao"
}
```

Giả sử hợp đồng quy định:

- `shipmentId` là chuỗi không rỗng theo pattern được công bố.
- `packages` có 1–10 phần tử.
- `weightGrams` là số nguyên từ 1 đến 30.000, tính cả hai đầu.
- `fragile` là boolean bắt buộc.
- `deliveryNote` tùy chọn, nếu có dài không quá 300 ký tự; chuỗi rỗng được phép trong tình huống này.
- Tổng trọng lượng toàn kiện không vượt 50.000 gram; mỗi shipment chỉ thuộc bên gọi được phân quyền.

Hãy lập **ít nhất 12 test case**, chia thành: 3 hợp lệ, 4 biên (gồm cả biên hợp lệ và vượt biên), 3 sai kiểu/schema, 2 sai nghiệp vụ hoặc quyền.

Các câu hỏi kiểm tra:

1. `packages` có 10 phần tử, mỗi phần tử `weightGrams: 30000` có hợp lệ schema không? Có hợp lệ nghiệp vụ về **tổng trọng lượng** không?
2. `fragile: "false"` có tương đương `false` không?
3. `deliveryNote` vắng mặt, `null` và `""` có bắt buộc đồng nghĩa không?
4. Với trọng lượng `0` và `30001`, nên dùng loại validation nào?
5. Nếu token không có quyền với `shipmentId`, có thể bỏ qua kiểm tra quyền vì schema đúng không?

**Gợi ý đáp án:** mảng 10 phần tử có thể hợp lệ về số phần tử và từng trọng lượng 30.000 cũng đúng biên của mỗi phần tử, nhưng **tổng 300.000 gram vượt giới hạn 50.000**, nên không hợp lệ nghiệp vụ. `"false"` là chuỗi, không phải boolean. Trường vắng mặt chỉ tương đương `null`/`""` nếu hợp đồng nói rõ. `0`/`30001` vi phạm giới hạn số. Quyền luôn cần được xác minh độc lập với schema.

## 14. Checklist trước khi bàn giao hợp đồng dữ liệu

1. **Có ví dụ hợp lệ tối thiểu và đầy đủ:** thể hiện trường bắt buộc, trường tùy chọn, kiểu và ý nghĩa.
2. **Có cả biên được chấp nhận lẫn biên bị từ chối:** minimum/maximum, minItems/maxItems, minLength/maxLength, pattern, ngày giờ.
3. **Có ví dụ sai ở nhiều tầng:** cú pháp JSON, media type, schema, ngữ nghĩa, quyền và trạng thái nghiệp vụ.
4. **Phân biệt null, thiếu field, chuỗi rỗng và giá trị 0:** không dựa vào truthiness của ngôn ngữ.
5. **Validator thực thi đúng tiêu chuẩn và cấu hình:** đặc biệt `format`, số nguyên, Unicode, thuộc tính bổ sung và duplicate keys.
6. **Phản hồi lỗi ổn định và có ích:** HTTP status phù hợp, mã lỗi máy đọc được, đường dẫn field nếu an toàn, request ID.
7. **Không có hiệu ứng nghiệp vụ sai khi request bị từ chối:** kiểm tra tồn kho, trạng thái, dữ liệu liên quan và tính nguyên tử theo hợp đồng.
8. **Bảo vệ dữ liệu nhạy cảm:** không echo token/payload vào lỗi hoặc log; kiểm tra quyền theo đối tượng.
9. **Có ma trận test và dữ liệu nền kiểm soát:** đồng hồ, tồn kho, trạng thái, danh tính và quota.
10. **Đánh giá tương thích khi đổi schema:** ranh giới hợp lệ hôm nay không được âm thầm biến thành lỗi cho client ngày mai.

## 15. Tổng kết

**Ví dụ dữ liệu hợp lệ** chứng minh một request đáp ứng các yêu cầu đã cam kết; **dữ liệu biên** giúp tìm lỗi tại điểm chuyển giữa được phép và bị từ chối; **dữ liệu không hợp lệ** giúp xác định server phát hiện và giải thích đúng nguyên nhân. Cần phân biệt **JSON hợp lệ**, **khớp JSON Schema** và **được phép thực hiện về nghiệp vụ**: ba mức này không tự đồng nhất.

Trong API tích hợp, một hợp đồng dữ liệu tốt không chỉ liệt kê kiểu mà còn công bố giới hạn, ý nghĩa trường, quy tắc `null`/trường thiếu, thời gian, quyền, mã lỗi và hậu điều kiện xử lý. Kết hợp ví dụ thực tế với ma trận kiểm thử giúp hai hệ thống trao đổi dữ liệu đáng tin cậy, hạn chế lỗi sản xuất và quản lý thay đổi tương thích khi API phát triển.
