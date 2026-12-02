# Phân biệt mã lỗi ổn định với thông điệp giải thích có thể thay đổi

Một API trả về `409 Conflict` cùng câu “Không đủ hàng trong kho”. Ứng dụng bán hàng dựa vào câu này để quyết định hiển thị nút “Chọn kho khác”. Vài tháng sau, API sửa thông điệp thành “Số lượng tồn khả dụng không đáp ứng yêu cầu” hoặc trả lời bằng tiếng Anh: `"Insufficient available stock"`. **Giao dịch vẫn thất bại vì cùng một nguyên nhân**, nhưng ứng dụng cũ đột ngột không nhận ra lỗi.

Vấn đề không nằm ở việc thay câu chữ. Vấn đề là **client đã nhầm văn bản dành cho con người với định danh dành cho chương trình**. Hợp đồng lỗi tốt phải tách:

- **HTTP status**: cho biết loại kết quả ở tầng giao thức.
- **Mã lỗi ứng dụng ổn định**: xác định nguyên nhân hoặc tình huống đã được hợp đồng định nghĩa để consumer xử lý tự động.
- **Thông điệp giải thích**: giúp con người hiểu lỗi, có thể được dịch, viết lại, bổ sung ngữ cảnh hoặc rút gọn.

Bài thuộc chương **Thiết kế lỗi như một phần của hợp đồng** trong module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response và HTTP, đến schema lỗi, bảo mật, độ tin cậy, khả năng tương thích và quy tắc nâng cấp. Ví dụ xuyên suốt là hệ thống bán hàng gọi **API kho** để tạo một bản giữ hàng.

Các URI, mã lỗi và schema trong bài đều là **ví dụ hợp đồng**, không phải từ điển bắt buộc của HTTP hoặc tên mã lỗi chuẩn của một nhà cung cấp.

## 1. Một lỗi có hai nhóm độc giả khác nhau

Khi một API thất bại, có ít nhất ba đối tượng đọc response:

1. **HTTP client, gateway và bộ giám sát** quan tâm tới `4xx`, `5xx`, header, khả năng retry và thời gian phản hồi.
2. **Chương trình của consumer** cần biết nên chuyển sang kho khác, yêu cầu đăng nhập, cập nhật lại dữ liệu, chờ quota hay dừng hẳn.
3. **Người dùng và đội hỗ trợ** cần một lời giải thích dễ hiểu, có thể bằng nhiều ngôn ngữ và phù hợp với quyền được biết.

Một trường `message` đơn lẻ không thể phục vụ ổn định cả ba nhóm khi nó có thể thay đổi theo nội dung, ngôn ngữ, policy và giao diện.

| Thành phần | Ví dụ | Người đọc chính | Mức ổn định mong đợi |
| --- | --- | --- | --- |
| HTTP status | `409 Conflict` | HTTP stack, client, hệ thống quan sát | Theo ngữ nghĩa chuẩn; mapping cụ thể của endpoint là phần hợp đồng. |
| Problem type | `https://api.warehouse.example/problems/insufficient-stock` | Chương trình, tài liệu hợp đồng | **Danh tính và ngữ nghĩa** nên giữ ổn định trong phạm vi version/cam kết. |
| Mã lỗi ứng dụng | `INSUFFICIENT_STOCK` | Logic xử lý của consumer | **Ổn định, không đổi nghĩa** khi sửa lời giải thích. |
| Title/message | `"Không đủ tồn khả dụng"` | Người vận hành/hiển thị | **Có thể thay đổi** và được bản địa hóa. |
| Detail | `"Kho WH-HCM còn 1, yêu cầu 3."` | Người xử lý lỗi, hỗ trợ | Thay đổi theo request và ngữ cảnh; không parse như giao thức máy. |
| Dữ liệu cấu trúc bổ sung | `warehouseId`, `requestedQuantity` | Consumer cần hành động | Key, kiểu, đơn vị và quyền truy cập phải có hợp đồng rõ. |
| Request/correlation ID | `req-7b91` | Hỗ trợ, log, tracing | Giá trị mới cho từng lần yêu cầu; **không phải mã phân loại lỗi**. |

**Phân biệt cốt lõi:** “Ổn định” nói về **định danh và ý nghĩa của lỗi**, không phải từng byte response. Một response cùng mã lỗi có thể có thông điệp, request ID, timestamp và dữ liệu ngữ cảnh khác nhau.

## 2. Ví dụ xuyên suốt: giữ hàng thất bại

### 2.1. Request

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/problem+json
Accept-Language: vi
Idempotency-Key: checkout-order-1042

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 3}
  ]
}
```

Giả sử ở thời điểm xử lý, kho `WH-HCM` chỉ còn một đơn vị có thể giữ. Hợp đồng ví dụ chọn `409 Conflict` cho trường hợp không thể tạo reservation vì xung đột tồn hiện tại.

### 2.2. Response lỗi có mã ổn định

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Không đủ tồn khả dụng",
  "status": 409,
  "detail": "Kho WH-HCM hiện không thể giữ 3 sản phẩm SKU-101.",
  "code": "INSUFFICIENT_STOCK",
  "instance": "/v1/requests/req-7b91",
  "warehouseId": "WH-HCM",
  "sku": "SKU-101",
  "requestedQuantity": 3
}
```

Trong ví dụ:

- `409` là **HTTP status**. Cơ chế HTTP không hiểu tự động định nghĩa `INSUFFICIENT_STOCK`.
- `type` là **định danh loại vấn đề** theo cách biểu diễn Problem Details (RFC 9457).
- `code` là **trường mở rộng do API này công bố**, phục vụ consumer không muốn phân loại theo URI `type`.
- `title` và `detail` là **văn bản giải thích**; có thể thay đổi câu chữ hoặc ngôn ngữ.
- `warehouseId`, `sku`, `requestedQuantity` là **dữ liệu cấu trúc** theo schema lỗi riêng của API, nếu được cho phép tiết lộ.
- `X-Request-Id` là mã đối chiếu sự cố theo quy ước tích hợp; nó **không phải mã lỗi**, cũng không phải bằng chứng xác thực.

Một API có thể chọn **chỉ `type` ổn định** và không bổ sung `code`. Trong bài này ta chủ động thiết kế **cả hai**: `type` là định danh loại vấn đề, `code` là alias ngắn máy đọc được, và hợp đồng phải bảo đảm chúng **không mâu thuẫn**.

### 2.3. Cùng nguyên nhân, thông điệp thay đổi

Một phiên bản cải tiến nội dung hoặc một client yêu cầu tiếng Anh có thể nhận:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Insufficient available stock",
  "status": 409,
  "detail": "The selected warehouse cannot reserve the requested quantity.",
  "code": "INSUFFICIENT_STOCK"
}
```

Consumer vẫn xác định **cùng loại lỗi** vì `code` và `type` giữ ý nghĩa. Nếu cần hiển thị thông báo, client có thể dùng message do server cung cấp theo mức độ tin cậy và chính sách UI; nếu cần xử lý nghiệp vụ, nó dùng định danh lỗi và những thuộc tính **có schema ổn định**.

Không bắt buộc HTTP response trả theo `Accept-Language`; API phải công bố có hỗ trợ bản địa hóa hay không. `Content-Language` cho biết ngôn ngữ biểu diễn được gửi trong ví dụ. **Không được suy luận** rằng consumer luôn nhận tiếng Việt chỉ vì client gửi header ấy.

## 3. Ba tầng định danh: HTTP status, problem type và application code

### 3.1. HTTP status trả lời câu hỏi ở tầng giao thức

| HTTP status | Ý nghĩa khái quát | Một lỗi nghiệp vụ có thể có |
| --- | --- | --- |
| `400 Bad Request` | Request không thể được xử lý vì có vấn đề với request, ví dụ cú pháp không hợp lệ | `INVALID_JSON`, `MALFORMED_REQUEST` |
| `401 Unauthorized` | Thiếu hoặc chưa có thông tin xác thực hợp lệ cho tài nguyên | `AUTHENTICATION_REQUIRED`, `TOKEN_INVALID` |
| `403 Forbidden` | Server hiểu request nhưng từ chối thực hiện | `WAREHOUSE_ACCESS_DENIED` |
| `404 Not Found` | Tài nguyên đích không tìm thấy hoặc server không công bố sự tồn tại | `RESERVATION_NOT_FOUND` |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | `INSUFFICIENT_STOCK`, `INVALID_STATE_TRANSITION` |
| `412 Precondition Failed` | Một HTTP precondition trong request không đạt | `ETAG_MISMATCH` |
| `422 Unprocessable Content` | Nội dung có cú pháp hiểu được nhưng không xử lý được theo ngữ nghĩa | `VALIDATION_FAILED` |
| `429 Too Many Requests` | Caller gửi quá nhiều request theo chính sách hạn mức | `RATE_LIMIT_EXCEEDED` |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể xử lý yêu cầu | `DEPENDENCY_UNAVAILABLE` |

Bảng chỉ nêu **ví dụ mapping**. Không có quy tắc “một HTTP status tương ứng đúng một application code”. `409` có thể diễn đạt hàng loạt xung đột khác nhau; `VALIDATION_FAILED` có thể được tổ chức ánh xạ sang `400` hoặc `422` tùy chính sách và định nghĩa cụ thể.

**HTTP status vẫn phải đúng.** Không trả `200 OK` rồi giấu lỗi ứng dụng trong body:

```json
{
  "success": false,
  "code": "INSUFFICIENT_STOCK",
  "message": "Không đủ hàng"
}
```

Nếu trên wire là `200` nhưng thao tác tạo giữ hàng thực sự thất bại, nhiều client, proxy và hệ thống quan sát sẽ hiểu sai kết quả. Chỉ sử dụng `2xx` khi ý nghĩa HTTP của thao tác và mô hình endpoint thật sự phù hợp (ví dụ response cho một tác vụ tổng hợp có kết quả riêng), không biến `200` thành vỏ bọc cho mọi lỗi.

### 3.2. Problem type xác định loại vấn đề

RFC 9457 mô tả định dạng **Problem Details for HTTP APIs**, với media type `application/problem+json`. `type` là URI nhận diện loại vấn đề; mặc định khi không có `type` là `about:blank`.

Ví dụ:

```json
{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "Trạng thái hiện tại không cho phép thao tác",
  "status": 409,
  "code": "INVALID_STATE_TRANSITION"
}
```

URI `type` nên giữ **định danh ổn định** và nên trỏ tới tài liệu giải thích khi khả thi, gồm ý nghĩa lỗi, cách khắc phục, thuộc tính mở rộng và quy tắc tương thích. Mặt khác, `type` **không phải endpoint mà client phải gọi trước mỗi lần xử lý lỗi**. Client có thể so sánh URI đã biết trực tiếp theo hợp đồng.

Nếu dùng `about:blank`, đó là loại vấn đề không có ngữ nghĩa bổ sung ngoài HTTP status; `title` nên tương ứng reason phrase phù hợp. Không dùng cùng một `type` riêng để biểu diễn hai lỗi nghiệp vụ có **cách xử lý khác nhau căn bản** rồi trông chờ consumer parse `detail` để phân biệt.

### 3.3. Application code là định danh máy đọc được do API định nghĩa

Một API có thể bổ sung:

```json
{
  "code": "RESERVATION_ALREADY_CANCELLED"
}
```

Đây là **extension field**, không phải trường được RFC 9457 định nghĩa bắt buộc. Hợp đồng cần công bố: code có duy nhất trong toàn API hay theo service; viết hoa hay thường; từ vựng, phạm vi version, cách thêm mã mới, mapping với `type` và HTTP status.

Quy ước ví dụ:

```text
Code format: UPPER_SNAKE_CASE
Scope: duy nhất trong API Warehouse v1
Identity: không tái sử dụng code cho một nguyên nhân khác
Meaning: mô tả tình huống máy có thể xử lý
Message: không phải thành phần xác định danh tính lỗi
```

Không cần nhất thiết dùng `UPPER_SNAKE_CASE`. Một hệ thống có thể dùng mã số, slug hoặc URI; quan trọng là **định danh không thay đổi ý nghĩa** và **consumer biết cách nhận diện mã chưa hỗ trợ**.

### 3.4. Mã lỗi và thông điệp không phải quan hệ một–một

Một code có thể xuất hiện với nhiều câu giải thích:

```text
code = INSUFFICIENT_STOCK
title = "Không đủ tồn khả dụng"
detail = "Kho WH-HCM không đủ để giữ 3 đơn vị SKU-101."

code = INSUFFICIENT_STOCK
title = "Insufficient available stock"
detail = "Requested quantity cannot be reserved at this warehouse."
```

Ngược lại, câu chung “Không thể xử lý yêu cầu” có thể xuất hiện với **nhiều code**. Không nên suy ra code từ title hay dùng title làm khóa để phân loại.

## 4. Quy tắc thiết kế mã lỗi ổn định

### 4.1. Đặt tên theo nguyên nhân hoặc hành động của consumer

Một code hữu ích phải đủ **cụ thể** để giúp client chọn hành động:

| Code minh họa | Ý nghĩa ổn định | Consumer nên cân nhắc |
| --- | --- | --- |
| `INSUFFICIENT_STOCK` | Không thể giữ số lượng yêu cầu theo tình trạng tồn hiện tại | Chọn số lượng/kho khác hoặc thông báo hết hàng. |
| `RESERVATION_ALREADY_CANCELLED` | Không thể thực hiện thao tác vì reservation đã bị hủy | Dừng hành động hiện tại; tải trạng thái mới. |
| `ETAG_MISMATCH` | HTTP conditional update với `If-Match` không đạt | `GET` lại và giải quyết xung đột. |
| `VALIDATION_FAILED` | Dữ liệu request không đạt schema/quy tắc validation | Sửa trường theo danh sách lỗi cấu trúc. |
| `RATE_LIMIT_EXCEEDED` | Caller vượt hạn mức theo chính sách | Tôn trọng retry policy/`Retry-After` nếu có. |
| `DEPENDENCY_UNAVAILABLE` | Một phụ thuộc thiết yếu tạm thời không thể cung cấp dịch vụ | Retry có giới hạn khi thao tác an toàn và phù hợp deadline. |
| `WAREHOUSE_ACCESS_DENIED` | Caller không được phép thao tác trên kho | Không tự retry bằng cùng credential; điều chỉnh quyền/quy trình. |

Tên `ERROR_001` hoặc `FAILED` có thể ổn định nhưng quá chung để hữu ích. Tên quá gắn với chi tiết implementation như `MYSQL_DUPLICATE_ENTRY_1062` lại làm rò công nghệ nội bộ và dễ vỡ khi đổi database.

**Code mô tả loại lỗi chứ không mã hóa từng instance.** Không làm:

```text
INSUFFICIENT_STOCK_SKU101_WH_HCM_3
```

Thay bằng:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "requestedQuantity": 3
}
```

Nhờ đó code ổn định dù SKU, kho hoặc số lượng thay đổi; các dữ liệu tham số có tên, kiểu và giới hạn riêng trong schema.

### 4.2. Tính ổn định là cam kết về ngữ nghĩa

Một code nên giữ các điều sau trong phạm vi version đã công bố:

1. **Không đổi nghĩa** code cũ để biểu diễn một nguyên nhân khác.
2. **Không thay đổi âm thầm hành động khắc phục** mà client đã được phép dựa vào.
3. **Không đổi code chỉ vì sửa câu chữ**, đổi ngôn ngữ, thay framework hoặc đổi exception nội bộ.
4. **Không tái sử dụng code đã ngừng phát hành** cho mục đích mới.
5. **Không biến thuộc tính mở rộng tùy chọn thành bắt buộc** mà không đánh giá khả năng tương thích.

Code không phải bất biến mãi trong mọi phiên bản. Khi thực sự thay đổi ngữ nghĩa nghiệp vụ, có thể cần code **mới** và một lộ trình migration; trong giai đoạn hỗ trợ version cũ, giữ mã cũ theo thỏa thuận.

### 4.3. Chọn độ hạt vừa đủ

Nếu mọi lỗi được gộp vào `BUSINESS_ERROR`, consumer vẫn phải parse message để nhận biết nguyên nhân. Nếu tách từng lỗi theo từng SKU hoặc từng thay đổi câu chữ, danh mục mã trở nên không kiểm soát được.

Một nguyên tắc thực dụng:

> Tạo code riêng khi consumer cần **một cách xử lý khác nhau và ổn định**, không chỉ vì câu thông báo khác nhau.

Ví dụ `INSUFFICIENT_STOCK` và `WAREHOUSE_ACCESS_DENIED` cần khác code vì một lỗi cho phép chọn kho khác, lỗi kia liên quan tới quyền. Ngược lại, “Còn một đơn vị” và “Chỉ còn hai đơn vị” có thể dùng chung `INSUFFICIENT_STOCK` với dữ liệu có cấu trúc.

### 4.4. Danh mục mã lỗi như một phần của contract registry

Một bảng công bố tối thiểu nên có:

| Trường | Nội dung mong đợi |
| --- | --- |
| `code` | Định danh duy nhất, ổn định. |
| `type` | URI định danh problem type nếu dùng Problem Details. |
| `httpStatus` | Status thường được trả, cùng ngoại lệ/mapping nếu có. |
| `meaning` | Điều kiện nghiệp vụ/kỹ thuật để phát lỗi. |
| `recoverability` | Lỗi có thể sửa bằng dữ liệu mới, xác thực lại, chờ/retry hay yêu cầu hỗ trợ. |
| `retryPolicy` | Có được retry không, có cần idempotency, có thể dùng `Retry-After` không. |
| `extensions` | Trường dữ liệu máy có thể dựa vào, kiểu, đơn vị, có bắt buộc không. |
| `security` | Dữ liệu nào được phép lộ theo vai trò/tenant. |
| `introducedIn`, `deprecatedIn` | Vòng đời code và hướng chuyển đổi nếu cần. |
| `examples` | Request–response mẫu và tình huống kiểm thử. |

Danh mục này hữu ích cho SDK, tài liệu OpenAPI, test contract, hệ thống hỗ trợ và dashboard. Không phải field nào cũng phải trả về trong **mỗi response lỗi**; nhiều thuộc tính chỉ nằm trong tài liệu hợp đồng.

## 5. Thông điệp giải thích: được thay đổi những gì?

### 5.1. `title` khác `detail`

Trong Problem Details:

- `title` là mô tả **ngắn, dễ đọc** của **loại vấn đề**. Với một `type` cụ thể, nội dung title nhìn chung ổn định về ý nghĩa, ngoại trừ bản địa hóa hoặc cải tiến câu chữ.
- `detail` mô tả **lần xảy ra cụ thể**, có thể chứa số lượng, ngữ cảnh hoặc hướng dẫn an toàn; nó không phải chỗ chứa cú pháp để chương trình phân tích.
- `instance` có thể là URI nhận diện lần xảy ra vấn đề, không phải mã loại lỗi.

Ví dụ:

```json
{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "title": "Không đủ tồn khả dụng",
  "detail": "Kho WH-HCM chỉ có thể giữ 1 trong 3 đơn vị SKU-101.",
  "instance": "/v1/requests/req-7b91",
  "code": "INSUFFICIENT_STOCK"
}
```

Khi muốn client đề xuất số lượng nhỏ hơn, **không bắt client tách con số `1` từ `detail`**. Nếu nghiệp vụ cho phép, bổ sung một trường máy đọc được như `currentlyReservableQuantity` với kiểu integer, đơn vị và cam kết freshness; giá trị đó vẫn có thể đổi khi client thực hiện lần giữ hàng tiếp theo.

### 5.2. Bản địa hóa là lý do rõ nhất không parse message

Nhà cung cấp có thể trả:

| Ngôn ngữ | `title` | `code` |
| --- | --- | --- |
| Tiếng Việt | “Không đủ tồn khả dụng” | `INSUFFICIENT_STOCK` |
| Tiếng Anh | “Insufficient available stock” | `INSUFFICIENT_STOCK` |
| Câu chữ cải tiến | “Số lượng yêu cầu vượt tồn có thể giữ” | `INSUFFICIENT_STOCK` |

Consumer có thể dùng `Accept-Language` và `Content-Language` khi API hỗ trợ, nhưng **locale không được làm đổi định danh lỗi**.

Nếu client muốn hiển thị message của chính mình, nó có thể ánh xạ `code` sang chuỗi UI do client quản lý. Cách này nhất quán về trải nghiệm và dịch thuật, nhưng phải có **fallback** cho code mới mà client chưa biết.

### 5.3. Không coi detail là kênh vận chuyển thông tin máy

Sai:

```javascript
if (response.detail.includes("chỉ còn")) {
  enableChooseSmallerQuantity();
}
```

Đúng hơn:

```javascript
if (problem.code === "INSUFFICIENT_STOCK") {
  showAlternativeWarehouseOrQuantity();
}
```

Nếu phải lấy số lượng, dùng thuộc tính riêng đã được schema hóa:

```javascript
if (
  problem.code === "INSUFFICIENT_STOCK" &&
  Number.isInteger(problem.currentlyReservableQuantity)
) {
  showQuantitySuggestion(problem.currentlyReservableQuantity);
}
```

Các đoạn JavaScript minh họa ý tưởng xử lý, chưa bao gồm HTTP error handling, validation đầy đủ và phân quyền.

### 5.4. Tính an toàn của thông điệp cũng là một phần hợp đồng

Không đưa dữ liệu nhạy cảm vào `detail` chỉ để giúp debug. Tránh:

```json
{
  "code": "AUTHENTICATION_FAILED",
  "detail": "Token eyJ... không hợp lệ; database auth-primary-03 lỗi tại dòng ..."
}
```

Thông điệp này có thể lộ credential, hệ thống nội bộ hoặc thông tin cho kẻ tấn công. Nên dùng thông báo an toàn và correlation ID:

```json
{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Không thể xác thực yêu cầu",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "Thông tin xác thực không hợp lệ hoặc đã hết hạn.",
  "requestId": "req-7b91"
}
```

Với `401`, phải tuân thủ các yêu cầu HTTP về `WWW-Authenticate` phù hợp với cơ chế xác thực; body mã lỗi **không thay thế** header giao thức đó. Không mặc định trả khác biệt “tài khoản có tồn tại hay không” cho người chưa xác thực nếu điều đó làm lộ dữ liệu.

## 6. Thiết kế response lỗi bằng Problem Details

### 6.1. Phân biệt các trường tiêu chuẩn và trường mở rộng

| Trường | Thuộc RFC 9457? | Ý nghĩa |
| --- | --- | --- |
| `type` | **Có** | URI nhận diện loại vấn đề, mặc định `about:blank` khi vắng. |
| `title` | **Có** | Tóm tắt ngắn bằng ngôn ngữ tự nhiên về loại vấn đề. |
| `status` | **Có** | Bản sao số HTTP status do origin sinh cho lần xảy ra; status **trên wire** vẫn là nguồn của HTTP stack. |
| `detail` | **Có** | Giải thích về lần xảy ra cụ thể; không phải giao thức máy parse. |
| `instance` | **Có** | URI nhận diện lần xảy ra; có thể tương đối. |
| `code` | **Không, extension** | Mã lỗi ứng dụng ổn định, nếu hợp đồng công bố. |
| `invalidParams` | **Không, extension** | Danh sách trường sai theo schema riêng. |
| `requestId` | **Không, extension** | Mã liên kết với log/trace theo chính sách. |
| `retryable` | **Không, extension** | Gợi ý do provider định nghĩa; **không tự bảo đảm retry an toàn**. |

Khi dùng `application/problem+json`, consumer không được kỳ vọng mọi response luôn có `detail` hoặc `code` nếu endpoint không công bố những trường đó. **HTTP status và content type** là lớp phân loại ban đầu; sau đó dùng `type`/`code` theo schema đã thống nhất.

`status` trong JSON có ích khi nội dung lỗi được lưu ở nơi không còn HTTP envelope, nhưng response trực tiếp phải giữ nó **nhất quán với HTTP status thực tế**. Đừng trả `HTTP/1.1 200 OK` với body `{"status": 409}` cho một thao tác thất bại chỉ vì framework mặc định trả 200.

### 6.2. Có nên bắt buộc cả `type` và `code`?

Có hai chiến lược hợp lý:

**Chiến lược A — `type` là định danh chính.** Consumer so sánh URI `type`; `code` có thể không tồn tại. Phù hợp khi tổ chức tận dụng đầy đủ Problem Details.

**Chiến lược B — `type` cộng `code`.** Consumer có thể so sánh code ngắn, còn URI type là định danh được tài liệu hóa. Phải có ánh xạ nhất quán, đặc biệt khi hai trường cùng xuất hiện.

Không nên phát song song:

```json
{
  "type": "https://api.warehouse.example/problems/insufficient-stock",
  "code": "TOKEN_EXPIRED"
}
```

vì hai định danh chỉ tới hai nguyên nhân khác nhau. Hợp đồng cần test để tránh các trường “nói ngược nhau”. Việc chọn một hay hai định danh là quyết định thiết kế API, **không phải quy tắc RFC bắt buộc thêm `code`**.

### 6.3. Validation: máy cần path và rule, người cần lời giải thích

Request:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": -2}
  ]
}
```

Một response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/validation-failed",
  "title": "Dữ liệu yêu cầu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "Kiểm tra các trường được liệt kê và gửi lại.",
  "invalidParams": [
    {
      "pointer": "/items/0/quantity",
      "rule": "MIN_VALUE",
      "minimum": 1,
      "message": "Số lượng phải lớn hơn hoặc bằng 1."
    }
  ]
}
```

Ở đây `invalidParams`, `pointer`, `rule`, `minimum` và `message` là các **extension tự định nghĩa**. `pointer` dùng cú pháp **JSON Pointer** cho vị trí trong document ví dụ. `rule: "MIN_VALUE"` là định danh loại vi phạm ổn định **nếu API cam kết**, còn `message` có thể thay đổi ngôn ngữ/câu chữ.

Consumer có thể đánh dấu ô nhập bằng `pointer` và đưa hướng dẫn UI từ `rule`/`minimum`. Không cần tìm từ “lớn hơn” trong message. Nhưng cũng không được coi mọi JSON Pointer là đường dẫn an toàn để ghi hoặc thay dữ liệu mà không kiểm tra.

### 6.4. Không để lộ schema nội bộ trong phản hồi

Kể cả khi `invalidParams` máy đọc được, API chỉ nên công bố các đường dẫn và ràng buộc thuộc **request contract**, không trả stack trace, SQL query, tên bảng nội bộ hoặc thông tin của tenant khác. Nếu caller không có quyền biết tài nguyên tồn tại, cấu trúc lỗi cũng không nên trở thành kênh tiết lộ.

## 7. Tổ chức luồng phân loại lỗi: nguyên nhân trước, câu chữ sau

Một service có thể gặp exception nội bộ, lỗi phụ thuộc, validation hoặc xung đột trạng thái. Không nên sao chép trực tiếp `exception.getMessage()` ra wire rồi yêu cầu consumer phân tích nó.

```mermaid
flowchart TD
    A["Request đến API"]
    B["Phân tích / xác thực / phân quyền"]
    C{"Thao tác có thể xử lý?"}
    D["Phân loại lỗi theo contract<br/>HTTP status + type + code"]
    E["Dữ liệu cấu trúc an toàn<br/>field pointer / state / retry hints"]
    F["Bộ tạo title / detail<br/>locale và ngữ cảnh được phép"]
    G["Response Problem Details<br/>Content-Type + headers"]
    H["Xử lý nghiệp vụ và side effects"]
    I["Response 2xx"]
    A --> B
    B --> C
    C -->|"Không"| D
    D --> E
    E --> F
    F --> G
    C -->|"Có"| H
    H --> I
```

Với ví dụ lỗi tồn kho:

```text
Domain condition: not enough reservable inventory
HTTP status:     409 Conflict (theo hợp đồng ví dụ)
Problem type:    /problems/insufficient-stock
Application code: INSUFFICIENT_STOCK
Safe parameters: sku, warehouseId, requestedQuantity
Localized title: "Không đủ tồn khả dụng" / "Insufficient available stock"
Localized detail: được dựng từ dữ liệu an toàn đã kiểm tra
```

Lỗi framework `NullPointerException` hay lỗi SQL cụ thể **không tự động là application code**. Chúng có thể được ghi vào hệ thống quan sát nội bộ với kiểm soát dữ liệu và được ánh xạ ra một code phù hợp, ví dụ `INTERNAL_ERROR` trong response `500`, tránh lộ implementation.

### 7.1. Quy tắc phân loại ở nhiều tầng

```mermaid
sequenceDiagram
    autonumber
    participant C as Client bán hàng
    participant G as API Gateway
    participant S as Service kho
    participant D as Inventory DB
    C->>G: POST /v1/reservations
    G->>S: Request đã xác thực theo chính sách
    S->>D: Kiểm tra tồn và giữ hàng
    D-->>S: Không đủ tồn khả dụng
    S->>S: Map domain error -> 409 + INSUFFICIENT_STOCK
    S-->>G: Problem Details + mã lỗi ổn định
    G-->>C: Giữ nguyên ngữ nghĩa lỗi theo contract
    Note over C: Dùng code để quyết định luồng xử lý
    Note over C: Dùng title/detail để giải thích cho người dùng
```

Nếu gateway thay `503` thành `200` hoặc đổi code ứng dụng, consumer sẽ thấy lỗi khác với điều service muốn truyền. Hợp đồng cần chỉ rõ **gateway có được biến đổi status, type, code, detail hoặc request ID hay không**. Những thay đổi ở edge cũng phải được kiểm thử end-to-end.

## 8. Consumer xử lý mã lỗi thế nào để vẫn tương thích?

### 8.1. Không biết mã mới không được làm chương trình hỏng

Một API có thể thêm code mới trong tương lai. Consumer cũ cần chiến lược dự phòng: xử lý mã quen thuộc, và với mã không biết, phản ứng **an toàn theo HTTP status/nhóm lỗi** và ngữ nghĩa endpoint.

Ví dụ TypeScript minh họa:

```typescript
type Problem = {
  type?: string;
  title?: string;
  status?: number;
  detail?: string;
  code?: string;
  requestId?: string;
};

function handleReservationError(httpStatus: number, problem: Problem) {
  switch (problem.code) {
    case "INSUFFICIENT_STOCK":
      return { action: "offer-alternative-quantity" };

    case "RESERVATION_ALREADY_CANCELLED":
      return { action: "refresh-reservation" };

    case "ETAG_MISMATCH":
      return { action: "fetch-current-representation" };

    case "VALIDATION_FAILED":
      return { action: "show-validated-form-errors" };
  }

  // Code chưa biết: không đoán nghiệp vụ từ title/detail.
  if (httpStatus === 401) return { action: "reauthenticate" };
  if (httpStatus === 403) return { action: "stop-and-show-access-error" };
  if (httpStatus >= 400 && httpStatus < 500) {
    return { action: "show-generic-client-error" };
  }
  if (httpStatus >= 500) return { action: "show-temporary-service-error" };
  return { action: "review-unexpected-response" };
}
```

Đoạn code **không tự động retry** khi gặp `5xx`. Việc retry cần xét method có idempotent không, request có thể đã commit chưa, còn deadline không và API có cơ chế chống trùng hay không.

Đối với code chưa biết, hãy ghi `httpStatus`, `type`, `code` và request ID phù hợp vào telemetry đã loại dữ liệu nhạy cảm. Tránh log toàn bộ request body hoặc token.

### 8.2. Không nhầm retryable với retry an toàn

Nếu API phát:

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "retryable": true
}
```

thì `retryable` là **gợi ý do provider định nghĩa**, không bảo đảm request tạo đơn có thể gửi lại vô điều kiện. Ví dụ `POST` đã commit một phần trước khi response lỗi có thể tạo tác động trùng khi retry nếu không có idempotency.

Consumer nên kiểm tra:

1. Đây có phải **cùng request** hay consumer đang tạo một thao tác mới?
2. Method/endpoint có bảo đảm **idempotent** hoặc hỗ trợ `Idempotency-Key` đáng tin không?
3. Lần trước **chắc chắn chưa xử lý** hay kết quả chưa rõ?
4. Có cần `GET` tra trạng thái giao dịch trước không?
5. Có tôn trọng `Retry-After`, rate limit, backoff và deadline?

Lỗi có code ổn định giúp **phân loại**; nó không thay thế thiết kế retry và giao dịch.

### 8.3. Mã lỗi không thay thế xác thực và phân quyền

`AUTHENTICATION_REQUIRED` không đủ nếu HTTP status, `WWW-Authenticate` và cơ chế xác thực không đúng. `WAREHOUSE_ACCESS_DENIED` cũng không trao quyền thử truy cập tenant khác. Đừng dựa vào một `code` do client tự gửi để ra quyết định bảo mật; code lỗi phải do provider tạo từ trạng thái đã kiểm tra.

## 9. Tương thích: điều gì được đổi và điều gì phải quản lý?

### 9.1. Ma trận thay đổi

| Thay đổi của provider | Thông thường có an toàn với consumer cũ không? | Quy tắc |
| --- | --- | --- |
| Viết lại `detail` cho rõ hơn | **Có** nếu consumer không parse message và semantics không đổi | Không đổi `code`/`type` vì sửa câu chữ. |
| Dịch `title`/`detail` sang ngôn ngữ khác | **Có** với client tuân hợp đồng | Thể hiện locale theo chính sách; client xử lý message như văn bản. |
| Bổ sung trường `requestId` tùy chọn | Thường có nếu consumer tolerant reader | Không bắt client cũ phải hiểu field mới. |
| Thêm code lỗi mới trong nhóm đã công bố | **Cần kiểm tra** | Consumer phải có fallback; provider cần công bố ý nghĩa/code. |
| Đổi `INSUFFICIENT_STOCK` sang `STOCK_ERROR` nhưng cùng nguyên nhân | **Có nguy cơ breaking** | Client đã nhánh theo mã cũ sẽ hỏng. |
| Dùng lại `INSUFFICIENT_STOCK` cho lỗi quyền | **Breaking và sai ngữ nghĩa** | Không tái sử dụng định danh lỗi. |
| Đổi HTTP status `409` thành `422` | **Có thể breaking** | Client/gateway/SDK có thể nhánh theo status. |
| Bỏ `code` khỏi endpoint đã cam kết bắt buộc | **Breaking** | Có kế hoạch chuyển sang `type` hoặc version mới. |
| Thêm trường vào `invalidParams[]` | Thường ổn với tolerant reader | Không biến trường tùy chọn thành điều kiện bắt buộc không có lộ trình. |
| Thay kiểu `requestedQuantity` integer thành string | **Breaking ở schema** | Chọn version/schema mới hoặc migration rõ. |
| Đổi `type` URI nhưng giữ code | **Có thể breaking** | Client dùng `type` có thể không nhận ra lỗi. |

**Tính tương thích không chỉ là JSON parse được.** Nếu client dựa vào mã lỗi để tự động hoàn tiền hoặc dừng giao hàng, đổi semantics của mã có thể gây thiệt hại nghiệp vụ dù field/kiểu không đổi.

### 9.2. Đăng ký code mới và deprecate

Một quy trình phát triển hợp đồng có thể là:

```text
1. Xác định tình huống lỗi thật sự khác về cách xử lý.
2. Kiểm tra danh mục code/type hiện có để tránh trùng nghĩa.
3. Chọn code mới và type URI ổn định.
4. Định nghĩa HTTP status, nguyên nhân, field extension, retry policy.
5. Viết thông điệp mặc định và bản địa hóa (không dùng làm API key).
6. Thêm schema/OpenAPI và test hợp đồng.
7. Phát hành, thông báo cho consumer bị ảnh hưởng.
8. Đo tỷ lệ xuất hiện, bổ sung tài liệu hỗ trợ.
9. Khi ngừng dùng, đánh dấu deprecated và giữ lịch sử; không tái sử dụng mã.
```

Không nhất thiết tăng major version mỗi lần thêm một code mới, **nếu hợp đồng đã cho phép unknown code và consumer có fallback an toàn**. Nhưng bổ sung một loại lỗi vào một luồng trước đây luôn thành công, hoặc thay mã/status quan trọng, có thể là thay đổi đáng kể; cần thử với consumer thực tế.

### 9.3. Alias hoặc chuyển tiếp mã cũ: có nên không?

Khi hợp nhất hai code thành một, có thể hỗ trợ song song trong thời gian chuyển đổi, nhưng **không** nên tùy tiện trả hai code mâu thuẫn trong cùng một field. Có thể dùng versioned endpoint, capability được công bố hoặc trường `legacyCode` tùy chọn nếu thật sự cần; mục tiêu là consumer có đường chuyển đổi rõ và không mất khả năng phân loại.

Nếu thay đổi bản chất lỗi (ví dụ từ “đang thiếu tồn” sang “đã cấm đặt hàng theo quy định”), tốt hơn tạo **code mới** thay vì giữ code cũ và chỉ đổi message.

## 10. Mô hình schema và OpenAPI cho hợp đồng lỗi

Một schema máy đọc được giúp provider và consumer thống nhất các field có thể dựa vào. Ví dụ OpenAPI 3.1:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
          description: URI nhận diện problem type, ổn định theo contract.
        title:
          type: string
          description: Giải thích ngắn cho con người; có thể bản địa hóa.
        status:
          type: integer
          minimum: 400
          maximum: 599
          description: Bản sao của HTTP status trên wire theo hợp đồng lỗi.
        code:
          type: string
          pattern: '^[A-Z][A-Z0-9_]*$'
          description: Mã lỗi ứng dụng, không dùng câu chữ UI.
        detail:
          type: string
          description: Giải thích lần xảy ra; không dành cho client parse.
        instance:
          type: string
          format: uri-reference
        requestId:
          type: string
      additionalProperties: true
```

Đây là **schema riêng của API ví dụ**, không phải mọi Problem Details chuẩn đều bắt buộc `type/title/status/code`. Việc đặt `required` như trên là **cam kết thêm của API**; tài liệu phải chỉ rõ endpoint nào áp dụng. `additionalProperties: true` giúp có extension như `invalidParams` hoặc `requestedQuantity`, nhưng nếu muốn kiểm soát chặt kiểu dữ liệu, cần các schema con cho từng problem type.

### 10.1. Đặc tả từng mã lỗi, không chỉ một schema chung

Ví dụ một response `409`:

```yaml
paths:
  /v1/reservations:
    post:
      responses:
        '201':
          description: Bản giữ hàng được tạo.
        '409':
          description: Không thể tạo giữ hàng do xung đột nghiệp vụ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
              examples:
                insufficientStock:
                  value:
                    type: https://api.warehouse.example/problems/insufficient-stock
                    title: Không đủ tồn khả dụng
                    status: 409
                    code: INSUFFICIENT_STOCK
                    detail: Không thể giữ số lượng yêu cầu tại kho đã chọn.
                    warehouseId: WH-HCM
                    sku: SKU-101
                    requestedQuantity: 3
```

Ví dụ OpenAPI giúp đọc, nhưng **chưa đủ để bảo đảm** trường `requestedQuantity` đúng kiểu ở mọi `type`; cần schema chuyên biệt hoặc kiểm thử runtime. Nếu API có nhiều loại lỗi trong `409`, nên công bố **danh sách code/type** và những extension phù hợp cho mỗi loại.

### 10.2. Tách định danh máy và thông điệp trong SDK

Với một SDK, nên có mô hình lỗi:

```typescript
interface ApiError {
  httpStatus: number;       // status thực tế trong HTTP response
  type?: string;            // problem type URI
  code?: string;            // application error code
  title?: string;           // chỉ để đọc/hiển thị
  detail?: string;          // chỉ để đọc/hiển thị
  requestId?: string;
}
```

Nếu SDK chỉ ném exception với chuỗi `"Error: Không đủ hàng"` và bỏ mất `code`/`type`, nó đã làm giảm chất lượng hợp đồng cho consumer. SDK nên cung cấp **các thuộc tính riêng**, giữ HTTP status và có fallback cho code chưa biết.

## 11. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách thiết kế thay thế |
| --- | --- | --- |
| `if (message === "Không đủ hàng")` | Hỏng khi dịch hoặc chỉnh câu chữ | So sánh `code` hoặc `type`. |
| Mọi lỗi trả `200` với `success=false` | Proxy/SDK/metrics hiểu nhầm thành công | Dùng HTTP status đúng. |
| Dùng HTTP status như mã nghiệp vụ duy nhất | Không phân biệt được các xung đột cùng `409` | Thêm định danh loại lỗi ổn định khi cần. |
| Code có số lượng, SKU, tên kho | Code thay đổi theo request, bùng nổ biến thể | Dữ liệu tham số đưa vào field có schema. |
| Đổi code cùng lúc đổi bản dịch | Client cũ xử lý sai | Giữ code/type, đổi message độc lập. |
| Trả nguyên exception/stack trace | Rò thông tin nội bộ, lộ dữ liệu nhạy cảm | Map sang lỗi công khai và request ID. |
| Mọi `5xx` đều tự retry | Có thể tạo giao dịch trùng/tăng tải | Retry theo idempotency, deadline, backoff và policy. |
| Body `type` và `code` không tương ứng | Consumer có hai cách phân loại mâu thuẫn | Danh mục mapping và contract test. |
| Chỉ có `detail` cho validation | Client phải parse ngôn ngữ tự nhiên | `invalidParams`, `pointer`, `rule` có schema. |
| Đổi `409` thành `412` chỉ vì đều là xung đột | Sai ngữ nghĩa HTTP precondition | `412` cho conditional request không đạt; `409` cho xung đột trạng thái phù hợp. |
| Dùng `requestId` như mã lỗi | Mỗi lỗi có ID khác, không phân nhóm được | Tách request/correlation ID khỏi `code`. |

## 12. Bảo mật, logging và khả năng quan sát

### 12.1. Mã lỗi công khai, thông tin chi tiết có giới hạn

Một hệ thống có thể có lỗi nội bộ:

```text
SQLException at InventoryDao, deadlock, host db-inventory-02
```

Nhưng response công khai chỉ nên trả mức phù hợp:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-9fd2

{
  "type": "https://api.warehouse.example/problems/dependency-unavailable",
  "title": "Dịch vụ tạm thời chưa sẵn sàng",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "detail": "Không thể hoàn tất yêu cầu tại thời điểm này."
}
```

Đây chỉ là **một lựa chọn mapping theo tình huống**; deadlock nội bộ không bắt buộc luôn thành `503`. Provider phải chọn status theo bản chất sự cố, không để lỗi hệ thống bị biến thành lỗi validation `4xx` chỉ vì dễ triển khai.

Log nội bộ có thể lưu nguyên nhân kỹ thuật và trace gắn với `requestId` theo chính sách bảo mật, giữ dữ liệu tối thiểu cần thiết. Consumer chỉ cần cung cấp request ID cho đội hỗ trợ, không cần nhận tên host, câu SQL hay credential.

### 12.2. Tránh dùng message để quyết định security behavior

Ví dụ không nên phân biệt “email chưa từng tồn tại” và “mật khẩu sai” một cách làm lộ danh tính khi chưa phù hợp chính sách. Mã lỗi có tính máy đọc được cũng có thể tiết lộ thông tin, nên phải áp dụng **quyền công bố mã và thuộc tính** tương ứng với ranh giới bảo mật.

Nếu caller tenant A gọi tài nguyên thuộc tenant B, trả `RESERVATION_NOT_FOUND`/`404` hoặc lỗi không tiết lộ theo chính sách có thể phù hợp hơn việc công khai `WAREHOUSE_ACCESS_DENIED_FOR_TENANT_B`. **Stable code không có nghĩa mọi caller đều được biết cùng mức chi tiết.**

### 12.3. Đo tỷ lệ lỗi theo code, không theo message

Metric tốt:

```text
http_requests_total{route="/v1/reservations",status="409",error_code="INSUFFICIENT_STOCK"}
```

Không nên dùng nguyên `detail` chứa order ID, SKU tùy ý hoặc email làm **label metric**, vì cardinality có thể tăng rất lớn, tốn chi phí và làm lộ dữ liệu. `code` có số lượng giới hạn giúp thống kê ổn định hơn qua các bản dịch thông điệp. Vẫn cần tránh đưa dữ liệu nhạy cảm vào các extension field/log mà không có kiểm soát.

### 12.4. Contract thông báo cho người dùng và hành động khôi phục

Có thể tách:

- **Lỗi thuộc API**: `code = INSUFFICIENT_STOCK`, đủ cho consumer nhận diện.
- **Hướng dẫn tự động**: `action = choose_alternative_warehouse` nếu đó là field được công bố.
- **Thông điệp cho người dùng**: lời giải thích phù hợp ngôn ngữ, UX và mức độ tiết lộ.
- **Chi tiết hỗ trợ**: `requestId` để truy vết nội bộ.

Không nên đặt câu “Vui lòng thử lại sau 5 phút” cố định trong message nếu hệ thống chưa bảo đảm điều đó; khi có gợi ý thời gian thử lại, sử dụng quy tắc `Retry-After` phù hợp và coi đó là **gợi ý**, không phải cam kết kết quả sẽ thành công.

## 13. Kiểm thử hợp đồng để chứng minh tính ổn định

Đừng chỉ kiểm tra `status = 409`. Hãy kiểm tra **ngữ nghĩa code**, **tính nhất quán giữa field**, **fallback khi có thay đổi không phá vỡ** và **tác động nghiệp vụ**.

| ID | Tình huống | Kết quả cần xác nhận |
| --- | --- | --- |
| ERR-01 | Không đủ tồn để tạo reservation | HTTP `409`, `code=INSUFFICIENT_STOCK`, `type` tương ứng, không tạo giữ hàng. |
| ERR-02 | Cùng lỗi nhưng `Accept-Language: en` | `code`/`type` không đổi; title/detail có thể khác ngôn ngữ nếu API hỗ trợ. |
| ERR-03 | Cùng lỗi, provider cải tiến câu chữ | Consumer cũ vẫn chọn đúng luồng xử lý theo code/type. |
| ERR-04 | Thay SKU, kho, số lượng | Code không thay; các tham số riêng chứa dữ liệu tương ứng khi được phép. |
| ERR-05 | Body request không đúng JSON | HTTP status phù hợp, code `INVALID_JSON` theo contract; không thực thi ghi. |
| ERR-06 | `items[0].quantity=-2` | Code `VALIDATION_FAILED`, danh sách `invalidParams` có pointer/rule đúng. |
| ERR-07 | Lỗi validation chứa message khác | UI không parse message; xử lý qua `pointer`/`rule`. |
| ERR-08 | ETag cũ, `If-Match` không đạt | HTTP `412`, code `ETAG_MISMATCH`, không ghi đè tài nguyên. |
| ERR-09 | Trạng thái reservation bị hủy, precondition hiện tại đạt | HTTP `409`, code `RESERVATION_ALREADY_CANCELLED` theo hợp đồng. |
| ERR-10 | Thiếu token hoặc token sai | HTTP `401` và `WWW-Authenticate` theo cơ chế, không lộ token. |
| ERR-11 | Thiếu quyền thao tác kho | Status/code theo policy; không lộ thông tin tenant khác. |
| ERR-12 | Quá hạn mức | HTTP `429`, code phù hợp; nếu có `Retry-After` thì cú pháp và hành vi đúng. |
| ERR-13 | Phụ thuộc tạm thời không sẵn dùng | HTTP `503` theo mapping, code ổn định, không lộ stack trace; retry không mặc định an toàn. |
| ERR-14 | Response lỗi có `status` trong body | Số status trùng status thực trên wire theo hợp đồng. |
| ERR-15 | `type` và `code` cùng có mặt | Ánh xạ đúng, không trỏ hai nguyên nhân khác nhau. |
| ERR-16 | Provider bổ sung một extension field tùy chọn | Client cũ chấp nhận, bỏ qua trường chưa biết an toàn. |
| ERR-17 | Provider phát code mới | Consumer cũ có fallback theo HTTP status và không tự động làm việc nguy hiểm. |
| ERR-18 | Thay text mà vẫn cùng code | Contract test không khẳng định `detail` phải bằng một chuỗi cố định. |
| ERR-19 | SDK đọc Problem Details | Bảo toàn `httpStatus`, `type`/`code`, không chỉ trả exception message. |
| ERR-20 | Gateway đi qua đường production-like | HTTP status, content type và các định danh máy không bị đổi ngữ nghĩa. |
| ERR-21 | Log và metric của nhiều lỗi cùng mã | Metric gắn code ổn định, không gắn message động/PII làm label. |
| ERR-22 | Client timeout khi POST giữ hàng | Không retry mù chỉ vì code nói transient; đối soát hoặc idempotency theo hợp đồng. |

### 13.1. Tiêu chí nghiệm thu dạng Given–When–Then

```text
AC-ERR-01: Mã ổn định khi đổi ngôn ngữ
Given client gửi cùng request giữ hàng vượt tồn hiện tại
When  API được yêu cầu trả tiếng Việt rồi tiếng Anh
Then  HTTP status đều là 409
And   code luôn là INSUFFICIENT_STOCK
And   title/detail được phép khác nhau
And   không tạo bản giữ hàng nào

AC-ERR-02: Xử lý cấu trúc thay vì parse text
Given consumer nhận problem có code VALIDATION_FAILED
And   invalidParams chứa pointer /items/0/quantity và rule MIN_VALUE
When  provider đổi message của rule sang một câu khác
Then  consumer vẫn gắn lỗi đúng trường và xử lý rule hợp đồng

AC-ERR-03: Fallback với code chưa biết
Given consumer chưa được nâng cấp để biết code STOCK_ALLOCATION_PENDING
When  API trả HTTP 409 và code đó
Then  consumer không crash và không tự coi yêu cầu đã thành công
And   consumer hiển thị lỗi chung, không tự động tạo thêm đơn
```

Các mã mới trong test là minh họa cho việc mở rộng danh mục lỗi. Khi đưa vào dự án, cần phiên bản hợp đồng, dữ liệu test, quyền caller, kết quả database/event và bằng chứng chạy end-to-end.

## 14. Tình huống luyện tập

### Tình huống A — Ứng dụng parse câu “không đủ hàng”

Client hiện kiểm tra `detail.includes("không đủ")`. API chuẩn bị hỗ trợ bản địa hóa.

**Cách xử lý:** Thay điều kiện chuỗi bằng `code=INSUFFICIENT_STOCK` hoặc `type` tương ứng; nếu cần số lượng hoặc kho, thêm extension field có schema. Việc cải tiến câu chữ không nên là breaking change.

### Tình huống B — API trả HTTP 200 kèm code `VALIDATION_FAILED`

Provider cho rằng body đã giải thích đầy đủ nên không cần status khác 200.

**Cách xử lý:** Nếu request bị từ chối do validation, response cần HTTP status phù hợp như `400` hoặc `422` theo hợp đồng. Dùng `200` có thể làm SDK, proxy và metrics hiểu sai; body code không thay thế ngữ nghĩa HTTP.

### Tình huống C — Code lỗi chứa order ID

Server phát `ORDER_1042_ALREADY_CANCELLED`, `ORDER_1043_ALREADY_CANCELLED`.

**Cách xử lý:** Dùng mã cố định như `RESERVATION_ALREADY_CANCELLED`, đưa ID vào trường dữ liệu riêng khi được phép; tránh làm code bùng nổ, làm tăng cardinality metric và khiến client phải parse code.

### Tình huống D — Response có `409` vì ETag cũ

Client gửi `If-Match: "v4"` khi tài nguyên đang `"v5"`; API trả `409` với message “Dữ liệu thay đổi”.

**Cách xử lý:** Với conditional request chuẩn và precondition không đạt, `412 Precondition Failed` thường là mã phù hợp, kèm code như `ETAG_MISMATCH`. `409` phù hợp hơn khi trạng thái/quan hệ nghiệp vụ đang xung đột dù precondition đã đạt. Không chọn theo câu chữ “dữ liệu thay đổi”.

### Tình huống E — API mới phát lỗi chưa từng có

Consumer cũ thấy `code=STOCK_ALLOCATION_PENDING` và không có nhánh tương ứng.

**Cách xử lý:** Dùng fallback an toàn theo HTTP status và contract endpoint. Không coi lỗi là thành công, không retry vô hạn, không suy ra cách khắc phục từ title. Theo dõi telemetries và cập nhật SDK khi cần.

### Tình huống F — Token lỗi và thông điệp quá chi tiết

API trả `detail` chứa nguyên JWT và địa chỉ dịch vụ xác thực nội bộ.

**Cách xử lý:** Không trả bí mật, host nội bộ hoặc stack trace. Dùng HTTP `401`, `WWW-Authenticate` và mã xác thực phù hợp; log nội bộ được bảo vệ có request ID để hỗ trợ truy vết.

### Tình huống G — Response có thêm `retryable: true`

Client muốn lập tức retry lại một `POST` tạo thanh toán sau timeout.

**Cách xử lý:** Không suy từ field ấy rằng retry là an toàn. Phải kiểm tra idempotency, trạng thái giao dịch, deadline và backoff. `retryable` là gợi ý, không tự bảo đảm không nhân đôi tác dụng phụ.

### Tình huống H — API thay `INSUFFICIENT_STOCK` bằng `WAREHOUSE_RESTRICTED` nhưng giữ message cũ

Nhà cung cấp nghĩ cùng một câu “Không thể giữ hàng” nghĩa là hai code tương đương.

**Cách xử lý:** Hai code diễn tả hai nguyên nhân khác nhau: thiếu tồn và kho bị hạn chế có hành động khắc phục khác nhau. Không quyết định đổi code từ message; phải xét semantics và tương thích consumer, tạo hoặc giữ mã phù hợp cho từng loại.

## 15. Checklist trước khi công bố error contract

1. **HTTP status:** phản ánh đúng loại kết quả ở tầng HTTP và không che lỗi bằng `200`?
2. **Problem type/code:** có định danh máy ổn định cho những lỗi mà consumer cần xử lý khác nhau?
3. **Ánh xạ:** `type` và `code` có nhất quán; mapping HTTP status được tài liệu hóa?
4. **Thông điệp:** `title`/`detail` được coi là lời giải thích có thể đổi, không phải khóa logic?
5. **Bản địa hóa:** quy tắc ngôn ngữ, `Accept-Language`/`Content-Language` và fallback có rõ?
6. **Dữ liệu máy:** validation pointer, rule, quantity, retry hint có schema, kiểu, đơn vị và giới hạn không?
7. **Bảo mật:** response có che secret, stack trace, tenant info và dữ liệu ngoài quyền?
8. **Retry:** code có giải thích khả năng khắc phục nhưng không kích hoạt retry nguy hiểm khi request có side effect?
9. **SDK:** ứng dụng đọc được `status`, `type`, `code` và metadata cần thiết mà không parse message?
10. **Tương thích:** thêm code, thay status/type/code, thêm extension hay deprecate có chiến lược nâng cấp consumer?
11. **Quan sát:** metric theo code ổn định, request ID cho hỗ trợ, log được kiểm soát và không chứa PII không cần thiết?
12. **Kiểm thử:** có test ngôn ngữ khác nhau, status/type/code nhất quán, code lạ, gateway, lỗi quyền, validation và tác dụng phụ?

## Ghi nhớ

**Mã lỗi ổn định là một phần của hợp đồng máy đọc được; thông điệp giải thích là nội dung dành cho con người và có thể thay đổi.** HTTP status cho biết lớp kết quả, `type` hoặc `code` giúp client phân loại loại lỗi cụ thể, còn `title`/`detail` giúp người dùng và đội hỗ trợ hiểu tình huống. Khi cần ra quyết định bằng dữ liệu, hãy cung cấp **thuộc tính cấu trúc có schema** thay vì buộc consumer tách thông tin từ câu chữ.

Một API có error contract tốt cho phép provider **cải tiến thông báo, hỗ trợ nhiều ngôn ngữ và thay đổi implementation** mà vẫn giữ được luồng nghiệp vụ của consumer. Đó là nền tảng quan trọng của tích hợp có khả năng tương thích, bảo mật, quan sát được và phục hồi đúng khi xảy ra lỗi.
