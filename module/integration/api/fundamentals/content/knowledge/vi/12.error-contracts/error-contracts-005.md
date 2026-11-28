# Biểu diễn lỗi kiểm tra hợp lệ với đường dẫn trường và nhiều vi phạm

## 1. Vì sao chỉ trả “Dữ liệu không hợp lệ” là chưa đủ?

Một đối tác gửi yêu cầu tạo giao hàng. Request có tám vấn đề: mã đơn sai mẫu, tên người nhận rỗng, số điện thoại sai định dạng, hai kiện có cân nặng ngoài giới hạn, thiếu địa chỉ giao tận nhà, lại có mã điểm lấy hàng không phù hợp và thời gian không hợp lệ. Nếu API chỉ trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"message": "Invalid request"}
```

thì phía gọi không biết **trường nào** cần sửa. Họ phải đoán, gọi lại nhiều lần, có thể ghi log toàn bộ dữ liệu cá nhân để điều tra, làm tăng tải và độ trễ tích hợp. Một hợp đồng lỗi hữu ích cần trả lời được:

1. **Request thất bại vì loại lỗi nào?** Sai cú pháp JSON, vi phạm schema, điều kiện liên trường, phân quyền hay xung đột nghiệp vụ?
2. **Lỗi nằm ở đâu?** Body, query, path parameter hoặc header; với JSON lồng nhau, chỉ đúng thuộc tính hoặc phần tử mảng.
3. **Có bao nhiêu vi phạm có thể xác định an toàn?** Client có thể sửa nhiều trường trong một lần thay vì gửi thử từng lỗi.
4. **Bên gọi nên dựa vào dữ liệu nào để xử lý?** HTTP status, mã lỗi ổn định và đường dẫn trường; không phân nhánh logic dựa vào câu thông báo tự nhiên.
5. **API đã thực hiện tác dụng phụ nào chưa?** Với lỗi validation được cam kết từ chối toàn bộ, không được tạo một phần giao hàng ngoài ý muốn.

Trong chương **Thiết kế lỗi như một phần của hợp đồng**, lỗi không phải nội dung tùy ý thêm sau khi lập trình xong. Nó là **một loại response có schema và ngữ nghĩa ổn định**, tương tự response thành công. Việc thiết kế này phục vụ mục tiêu xây dựng API tích hợp tin cậy, an toàn, có khả năng kiểm thử và phát triển tương thích giữa nhiều hệ thống.

### 1.1. Phân biệt lỗi tổng thể và từng vi phạm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **HTTP status** | Tín hiệu lớp HTTP về kết quả request | `422 Unprocessable Content` |
| **Mã lỗi tổng thể** | Phân loại nguyên nhân ở cấp request | `INPUT_VALIDATION_FAILED` |
| **Vi phạm (violation)** | Một quy tắc cụ thể không được đáp ứng | `OUT_OF_RANGE` ở `/packages/0/weightGrams` |
| **Đường dẫn trường** | Xác định vị trí dữ liệu bị ảnh hưởng | `/recipient/phone` |
| **Thông điệp cho người đọc** | Giúp sửa lỗi, có thể bản địa hóa | “Số điện thoại không đúng định dạng” |
| **Thông số của quy tắc** | Giới hạn hoặc điều kiện có thể dùng hiển thị | `{"minimum": 1, "maximum": 30000}` |
| **Request/correlation ID** | Liên hệ phản hồi với log và trace | `req-7731` |

Một request có thể nhận **một lỗi tổng thể nhưng nhiều vi phạm**. Đó không phải nhiều HTTP response và cũng không có nghĩa server đã xử lý thành công một phần dữ liệu.

## 2. Hợp đồng mẫu: API tạo yêu cầu giao hàng

Để minh họa nhất quán, giả sử API nhận:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "deliveryMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901234567"
  },
  "packages": [
    {"weightGrams": 1200}
  ],
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "countryCode": "VN"
  },
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

Hợp đồng minh họa quy định:

| Dữ liệu | Quy tắc |
| --- | --- |
| `orderId` | Bắt buộc; mẫu `^ORD-[A-Z0-9]{4,12}$` |
| `deliveryMethod` | Bắt buộc; `HOME_DELIVERY` hoặc `PICKUP` |
| `recipient.name` | Bắt buộc; chuỗi 1–80 Unicode code point |
| `recipient.phone` | Bắt buộc; chuỗi dạng số điện thoại quốc tế theo quy tắc đã công bố |
| `packages` | Mảng bắt buộc; 1–10 kiện |
| `packages[i].weightGrams` | Số nguyên 1–30.000 gram |
| `deliveryAddress` | Bắt buộc nếu `HOME_DELIVERY`; không cho phép khi `PICKUP` |
| `deliveryAddress.line1` | Bắt buộc nếu có địa chỉ; chuỗi 1–160 ký tự |
| `deliveryAddress.countryCode` | Bắt buộc nếu có địa chỉ; mã quốc gia được hỗ trợ |
| `pickupPointId` | Bắt buộc nếu `PICKUP`; không cho phép khi `HOME_DELIVERY` |
| `readyAt` | Bắt buộc; chuỗi thời gian RFC 3339 hợp lệ, có offset |

Ngoài cấu trúc, server còn kiểm tra **tổng khối lượng không quá 50.000 gram**, quyền với đơn và trạng thái đơn tại thời điểm ghi. Đây là những điều kiện nghiệp vụ có thể cần logic riêng, không nhất thiết được quyết định bởi JSON Schema.

### 2.1. Một body không hợp lệ với nhiều nguyên nhân

```json
{
  "orderId": "ORD-58",
  "deliveryMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "",
    "phone": "090-abc"
  },
  "packages": [
    {"weightGrams": 0},
    {"weightGrams": 35000}
  ],
  "pickupPointId": "PUP-HCM01",
  "readyAt": "2026-02-30T09:00:00Z"
}
```

Đây là **JSON hợp lệ về cú pháp**. Server có thể parse thành object, sau đó phát hiện tám vi phạm: `orderId` không khớp pattern; `name` quá ngắn; `phone` sai định dạng; `weightGrams` ở phần tử 0 dưới mức tối thiểu; `weightGrams` ở phần tử 1 vượt mức tối đa; thiếu `deliveryAddress`; `pickupPointId` không được phép đối với giao tận nhà; và `readyAt` là ngày không tồn tại.

Nếu hệ thống thực thi kiểm tra định dạng ngày giờ theo hợp đồng, nó có đủ thông tin để báo vi phạm về `readyAt`. Chỉ có keyword `format: "date-time"` trong JSON Schema không mặc nhiên bảo đảm mọi validator sẽ từ chối ngày sai: trong một số cấu hình Draft 2020-12, `format` chỉ là annotation.

## 3. Một response lỗi có cấu trúc và nhiều vi phạm

Có hai hướng thiết kế phổ biến:

- Tạo **định dạng lỗi riêng** với một object `error` và mảng `violations`.
- Dùng **Problem Details for HTTP APIs** (RFC 9457), media type `application/problem+json`, rồi mở rộng thêm các thuộc tính do API định nghĩa, ví dụ `code`, `requestId` và `violations`.

Bài học chọn hướng thứ hai cho ví dụ chính. **RFC 9457 không định nghĩa sẵn một chuẩn mảng `violations` có cấu trúc bắt buộc**; đây là phần **mở rộng của hợp đồng API minh họa**. API khác có thể dùng định dạng riêng nếu ghi tài liệu và giữ nhất quán.

### 3.1. HTTP response minh họa

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-7731
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "Yêu cầu có 8 vi phạm dữ liệu đầu vào",
  "instance": "urn:example:problem-occurrence:req-7731",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-7731",
  "violations": [
    {
      "location": "body",
      "path": "/orderId",
      "code": "PATTERN_MISMATCH",
      "message": "Mã đơn không đúng định dạng",
      "params": {"patternId": "ORDER_ID"}
    },
    {
      "location": "body",
      "path": "/recipient/name",
      "code": "TOO_SHORT",
      "message": "Tên người nhận không được để rỗng",
      "params": {"minLength": 1}
    },
    {
      "location": "body",
      "path": "/recipient/phone",
      "code": "INVALID_PHONE_FORMAT",
      "message": "Số điện thoại không đúng định dạng được hỗ trợ"
    },
    {
      "location": "body",
      "path": "/packages/0/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Khối lượng phải từ 1 đến 30000 gram",
      "params": {"minimum": 1, "maximum": 30000}
    },
    {
      "location": "body",
      "path": "/packages/1/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Khối lượng phải từ 1 đến 30000 gram",
      "params": {"minimum": 1, "maximum": 30000}
    },
    {
      "location": "body",
      "path": "/deliveryAddress",
      "code": "REQUIRED",
      "message": "Cần địa chỉ khi giao tận nhà"
    },
    {
      "location": "body",
      "path": "/pickupPointId",
      "code": "FORBIDDEN_FOR_METHOD",
      "message": "Không gửi điểm lấy hàng khi giao tận nhà"
    },
    {
      "location": "body",
      "path": "/readyAt",
      "code": "INVALID_DATE_TIME",
      "message": "Thời gian không tồn tại hoặc không đúng RFC 3339"
    }
  ],
  "truncated": false
}
```

Trong ví dụ này:

- `422` là quy ước API chọn cho nội dung JSON parse được nhưng **không thể xử lý do các quy tắc validation**. Một API khác có thể chọn `400` cho lỗi schema và vẫn hợp lý nếu nhất quán.
- `type` định danh **loại vấn đề**; `title` mô tả ngắn; `status` lặp lại status HTTP để hỗ trợ các tình huống đọc biểu diễn; `detail` mô tả tình huống cụ thể; `instance` định danh lần phát sinh lỗi theo cách ứng dụng lựa chọn.
- `code` là **mã lỗi cấp request** ổn định dành cho client; `violations[].code` là **mã quy tắc cụ thể**, không phải status HTTP.
- `location: "body"` cho biết đường dẫn trong phần JSON request, không phải URL trên máy chủ hay đường dẫn file.
- `path` dùng cú pháp **JSON Pointer** để xác định vị trí trường, kể cả chỉ số phần tử trong mảng.
- `params` là thông số hiển thị có thể an toàn để chia sẻ. Không bắt buộc mọi vi phạm phải có `params`.
- `truncated: false` cho biết phản hồi **không bị giới hạn số vi phạm theo chính sách của ví dụ**; nếu có cắt bớt danh sách, server cần báo rõ.

**Lưu ý về `instance`:** một URI tham chiếu có thể giúp liên hệ lần phát sinh lỗi, nhưng không mặc định là endpoint có thể GET. Ở ví dụ này, `urn:example:problem-occurrence:req-7731` chỉ là định danh minh họa, không phải URI một tài nguyên công khai mà client có quyền truy cập.

### 3.2. Các trường nào nên ổn định?

| Trường | Client nên dùng để làm gì? | Có nên phụ thuộc nguyên văn? |
| --- | --- | --- |
| HTTP status | Phân biệt nhóm kết quả ở HTTP | Có, theo ngữ nghĩa và hợp đồng |
| `type` | Nhận diện loại Problem Details | Có, nếu API công bố và quản lý URI này |
| `code` | Phân nhánh xử lý ở cấp request | Có, theo bộ mã công bố |
| `violations[].code` | Quyết định cách đánh dấu/sửa trường | Có, theo bộ mã công bố |
| `location` + `path` | Gắn thông báo với vị trí input | Có, theo quy tắc vị trí và schema |
| `params` | Hiển thị giới hạn, gợi ý sửa | Có điều kiện, theo từng mã quy tắc |
| `message`/`detail` | Hiển thị và hỗ trợ người dùng | **Không** nên parse hoặc so chuỗi để ra quyết định |
| `requestId` | Tìm log/trace và gửi yêu cầu hỗ trợ | Không dùng như định danh nghiệp vụ |
| `truncated` | Biết danh sách còn có thể thiếu lỗi | Có, nếu đã được chuẩn hóa |

Khi sử dụng Problem Details, `status` trong body **không thay thế** status của HTTP response thực tế. Server phải giữ chúng nhất quán; client xử lý response HTTP nên ưu tiên status của thông điệp đang nhận khi quyết định ở tầng HTTP.

## 4. Đường dẫn trường JSON Pointer: xác định chính xác vị trí

**JSON Pointer** (RFC 6901) là cú pháp chỉ tới một vị trí trong một giá trị JSON. Trong dạng chuỗi JSON thường dùng tại trường `path`:

- Đường dẫn **rỗng `""`** chỉ toàn bộ giá trị JSON gốc.
- `/recipient/name` chỉ trường `name` trong object `recipient`.
- `/packages/0/weightGrams` chỉ trường cân nặng của phần tử mảng ở **chỉ số 0**.
- Mỗi đoạn sau dấu `/` là một token; thứ tự token theo cấu trúc JSON.

Ví dụ:

```json
{
  "recipient": {
    "name": "Nguyễn An"
  },
  "packages": [
    {"weightGrams": 1200},
    {"weightGrams": 800}
  ]
}
```

| Pointer | Vị trí |
| --- | --- |
| `""` | Toàn bộ JSON object |
| `/recipient` | Object `recipient` |
| `/recipient/name` | Thuộc tính `name` |
| `/packages` | Mảng `packages` |
| `/packages/0` | Phần tử đầu tiên |
| `/packages/1/weightGrams` | Cân nặng của phần tử thứ hai |

### 4.1. Dấu `~` và `/` trong tên thuộc tính

Tên thuộc tính JSON **có thể chứa** dấu gạch chéo hoặc dấu ngã. Theo RFC 6901, khi đặt tên thuộc tính vào một token của JSON Pointer:

1. Thay `~` bằng `~0`.
2. Thay `/` bằng `~1`.

Ví dụ:

```json
{
  "metadata": {
    "sales/region": "north",
    "owner~team": "ops"
  }
}
```

| Tên thuộc tính thật | Pointer |
| --- | --- |
| `sales/region` | `/metadata/sales~1region` |
| `owner~team` | `/metadata/owner~0team` |
| `a~1b` | `/metadata/a~01b` nếu thuộc tính này tồn tại |

Khi giải mã token, phải thay `~1` thành `/` **trước**, sau đó thay `~0` thành `~`. Ví dụ `~01` được giải mã thành chuỗi ký tự `~1`, **không** phải dấu `/`. Nhầm thứ tự có thể khiến client đánh dấu sai trường hoặc tạo rủi ro xử lý dữ liệu không tin cậy.

### 4.2. Trường bắt buộc bị thiếu: pointer có thể chỉ nơi chưa có giá trị

Giả sử request thiếu `deliveryAddress`. Trong response, API minh họa chọn:

```json
{
  "location": "body",
  "path": "/deliveryAddress",
  "code": "REQUIRED",
  "message": "Thiếu trường deliveryAddress"
}
```

**Pointer này biểu thị vị trí trường cần bổ sung nhưng hiện chưa tồn tại trong input.** Do đó, client không thể mặc định chạy “đọc giá trị theo `path`” rồi nhận được một giá trị. Hợp đồng cần nói rõ `path` là **vị trí trường liên quan đến vi phạm**, không phải lời hứa pointer luôn resolve được trong request đã gửi.

Một lựa chọn khác là dùng pointer của object cha và bổ sung `field: "deliveryAddress"`. Cả hai đều có thể sử dụng được, **nhưng không nên trộn lẫn tùy hứng giữa các endpoint**. Bài này chọn trỏ trực tiếp tới trường thiếu để phía giao diện dễ ánh xạ.

### 4.3. Lỗi toàn body và lỗi giữa nhiều trường

Nếu request đáng lẽ là object nhưng client gửi một array, vi phạm có thể trỏ tới gốc:

```json
{
  "location": "body",
  "path": "",
  "code": "EXPECTED_OBJECT",
  "message": "Body phải là một JSON object"
}
```

Với quy tắc **tổng khối lượng tất cả kiện không quá 50.000 gram**, không có một trường `weightGrams` duy nhất là thủ phạm. Có thể dùng:

```json
{
  "location": "body",
  "path": "/packages",
  "code": "TOTAL_WEIGHT_EXCEEDED",
  "message": "Tổng khối lượng vượt 50000 gram",
  "params": {"maximumTotalGrams": 50000}
}
```

Nếu cần một quy tắc phụ thuộc hai trường như `readyAt` phải trước `deliverBefore`, API có thể dùng `path: "/deliverBefore"` làm vị trí cần sửa và thêm `relatedPaths: ["/readyAt"]` theo hợp đồng mở rộng. Không nên lặp cùng một vi phạm thành hai lỗi giả chỉ để gắn được hai trường.

### 4.4. Phân biệt pointer trong body với query, path và header HTTP

`/recipient/name` là **vị trí trong JSON body**, không phải đường dẫn URI `/v1/recipients/name`. Với tham số HTTP, nên công bố vị trí riêng:

```json
{
  "violations": [
    {
      "location": "query",
      "name": "limit",
      "code": "OUT_OF_RANGE",
      "message": "limit phải từ 1 đến 100"
    },
    {
      "location": "path",
      "name": "orderId",
      "code": "PATTERN_MISMATCH",
      "message": "Mã đơn không đúng cấu trúc"
    },
    {
      "location": "header",
      "name": "If-Match",
      "code": "INVALID_HEADER_VALUE",
      "message": "Header không đúng định dạng được yêu cầu"
    }
  ]
}
```

Ở ví dụ này, với `location = "body"` thì `path` là JSON Pointer; với `query`, `path` hoặc `header` thì dùng `name` là **tên tham số HTTP**, tránh diễn giải nhầm query string thành JSON. Cần công bố cách xử lý trường hợp một query parameter xuất hiện nhiều lần, header lặp hoặc tên header không phân biệt hoa/thường.

**Không nên nhồi dữ liệu nhạy cảm của header `Authorization` vào `message` hoặc `params`**. Kiểm tra thông tin xác thực có thể cần response `401` riêng, không phải chỉ một `violation` thông thường.

## 5. Gộp nhiều vi phạm trong một response như thế nào?

Một yêu cầu có thể sai ở nhiều trường độc lập. Trả nhiều vi phạm giúp client sửa một lần; nhưng gom lỗi cũng có giới hạn về bảo mật, chi phí tính toán và các điều kiện phụ thuộc.

### 5.1. Khi nào nên gom nhiều lỗi?

- JSON **parse được**, body không vượt giới hạn và có thể đánh giá nhiều ràng buộc.
- Các quy tắc độc lập, ví dụ `recipient.name` quá ngắn và `packages/0/weightGrams` bằng 0.
- Client là một form hoặc hệ thống đồng bộ cần danh sách lỗi rõ ràng để sửa dữ liệu.
- Việc thực hiện validation không cần truy vấn nhạy cảm hoặc không làm lộ trạng thái tài nguyên không có quyền.

Nếu JSON bị cắt giữa chừng, không có cây dữ liệu hoàn chỉnh để đánh giá mọi field; **không nên bịa một mảng lỗi schema đầy đủ**. Nếu token không có quyền xem đối tượng, cũng không nên kiểm tra rồi tiết lộ toàn bộ trạng thái nội bộ để tạo danh sách lỗi.

### 5.2. Fail-fast và collect-all là hai lựa chọn hợp lệ

| Chiến lược | Ưu điểm | Hạn chế | Trường hợp phù hợp |
| --- | --- | --- | --- |
| **Fail-fast** | Ít chi phí; không xử lý sâu dữ liệu đáng ngờ | Client phải sửa và gửi lại từng lần | Cú pháp hỏng, auth thất bại, body quá lớn |
| **Collect-all** | Client sửa nhiều lỗi trong một vòng; form dễ hiển thị | Tốn chi phí, cần quản lý thứ tự và giới hạn | Validation cấu trúc với dữ liệu đã được phép kiểm tra |
| **Có điều kiện theo tầng** | Trả nhiều lỗi ở tầng an toàn, dừng trước khi dùng trạng thái nhạy cảm | Client không nhận được mọi vi phạm tiềm ẩn | Phần lớn API tích hợp thực tế |

Một trình tự hợp lý: giới hạn kích thước và kiểm tra lớp truy cập cần thiết; parse JSON; đánh giá các ràng buộc schema độc lập; sau đó xử lý ràng buộc liên trường; cuối cùng kiểm tra quyền/điều kiện nghiệp vụ ở các vị trí thích hợp. Thứ tự triển khai có thể khác, nhưng **không tạo tác dụng phụ nghiệp vụ trước khi các điều kiện bắt buộc được đáp ứng**, và không tiết lộ kết quả kiểm tra nhạy cảm khi caller chưa được phép biết.

### 5.3. Giới hạn số vi phạm và công bố việc cắt bớt

Một body có 10.000 phần tử sai có thể gây ra 10.000 thông điệp lỗi nếu server gom tất cả. Điều này tốn CPU, bộ nhớ, băng thông và dễ trở thành bề mặt lạm dụng. API nên giới hạn số lỗi trả về, ví dụ **tối đa 20 vi phạm** trong hợp đồng minh họa.

```json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "violations": [
    {
      "location": "body",
      "path": "/packages/0/weightGrams",
      "code": "OUT_OF_RANGE",
      "message": "Khối lượng không hợp lệ"
    }
  ],
  "truncated": true
}
```

Để ngắn gọn, ví dụ này rút gọn mảng còn một phần tử nhưng `truncated: true` mô tả trường hợp hệ thống **không trả hết những vi phạm đã xác định**; response thực tế có thể chứa tới 20 phần tử. **Đừng hiểu số phần tử trong `violations` là tổng số lỗi** nếu danh sách bị cắt. Không nhất thiết phải tiết lộ tổng số lỗi thật, đặc biệt khi việc tính đầy đủ tốn tài nguyên hoặc liên quan dữ liệu nhạy cảm.

### 5.4. Thứ tự, trùng lặp và các lỗi có điều kiện

Một số validator trả lỗi theo thứ tự field trong schema; validator khác theo thứ tự input. Nếu client dựa vào “phần tử đầu là lỗi quan trọng nhất”, đổi thư viện có thể phá hợp đồng. Vì vậy:

- Nếu thứ tự **có ý nghĩa**, công bố thứ tự rõ, ví dụ theo thứ tự schema/JSON Pointer hoặc một trường `priority`.
- Nếu thứ tự **không có ý nghĩa**, client không được dùng vị trí mảng làm cơ sở quyết định.
- Một đường dẫn có thể có **nhiều quy tắc vi phạm**: `/recipient/name` vừa không đúng pattern vừa quá dài. Không được giả định mỗi `path` chỉ có một lỗi.
- Nếu `deliveryAddress` vắng mặt, không cần tạo thêm các lỗi “thiếu `line1`” và “thiếu `countryCode`” dưới một object **chưa tồn tại**, trừ khi hợp đồng cố ý thiết kế như vậy. Báo thiếu object cha thường rõ hơn.
- Nếu một trường sai kiểu, ví dụ `packages: "abc"`, validator nên tránh những thông điệp phụ thuộc vô nghĩa như `/packages/0/weightGrams` thiếu, vì phần tử mảng chưa có để xét.

Việc loại lỗi trùng nên dựa vào **ý nghĩa quy tắc**, không đơn thuần ghép mảng rồi xóa theo text `message`, vì thông điệp có thể được dịch.

## 6. Phân biệt lỗi cú pháp, validation, quyền và xung đột nghiệp vụ

Không phải mọi request không được thực hiện đều là “validation error”, và không có quy tắc HTTP bắt buộc mọi lỗi dữ liệu phải trả cùng một status.

| Tình huống | HTTP status thường phù hợp | Có mảng field violations? |
| --- | --- | --- |
| JSON sai cú pháp, chưa parse được | `400 Bad Request` | Có thể trả lỗi toàn body; không giả định có pointer tới field |
| `Content-Type` không được hỗ trợ | `415 Unsupported Media Type` | Thường mô tả vấn đề media type, không phải lỗi từng field |
| Body quá lớn | `413 Content Too Large` | Không nên parse hết chỉ để xây mảng lỗi |
| Field thiếu, sai kiểu, sai giới hạn | `400` hoặc `422 Unprocessable Content` theo hợp đồng | Có thể trả nhiều violations |
| Quan hệ trường mâu thuẫn | `400` hoặc `422` theo hợp đồng | Có thể trả một hay nhiều vi phạm có ngữ nghĩa |
| Thiếu xác thực hợp lệ | `401 Unauthorized` | Không trả chi tiết nghiệp vụ nhạy cảm |
| Không có quyền với tài nguyên | `403 Forbidden` hoặc `404` theo chính sách | Không đưa trạng thái tài nguyên vào violations |
| Đơn đã hủy, không thể tạo giao | `409 Conflict` nếu là xung đột trạng thái | Nên dùng mã lỗi nghiệp vụ riêng |
| `If-Match` không còn khớp | `412 Precondition Failed` | Lỗi điều kiện HTTP, không mặc định là sai field |
| Quá giới hạn lưu lượng | `429 Too Many Requests` | Xử lý tốc độ/`Retry-After`, không sửa JSON |
| Lỗi phụ thuộc/server | `5xx` thích hợp | Không bịa lỗi field để che nguyên nhân hệ thống |

Với **`422`**, giả định là server hiểu media type và cú pháp của nội dung nhưng không thể xử lý các chỉ dẫn trong body. Một API cũng có thể dùng **`400` cho validation**; cần công bố một quy tắc và kiểm thử nhất quán, không thiết kế client chỉ dựa vào lời văn `message`.

### 6.1. Cú pháp JSON hỏng: không có pointer tới trường đáng tin

Ví dụ body:

```text
{"recipient": {"name": "Nguyễn An",}, "packages": [
```

JSON bị lỗi cú pháp. Parser có thể cung cấp **vị trí dòng/cột/offset byte** nơi phát hiện lỗi, nhưng đó không nhất thiết là field path có thể dereference theo JSON Pointer. Một response phù hợp:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-json",
  "title": "Invalid JSON",
  "status": 400,
  "code": "INVALID_JSON",
  "detail": "Không thể đọc body dưới dạng JSON"
}
```

Nếu API muốn trả vị trí parser, hãy dùng field riêng như `line` và `column` với đơn vị/định nghĩa được công bố. **Không biến vị trí parser thành JSON Pointer giả**; và không echo một đoạn body có thông tin nhạy cảm vào thông báo lỗi.

### 6.2. Lỗi nghiệp vụ có thể cần context thay vì field path

Request có `orderId` đúng định dạng, đủ địa chỉ và cân nặng, nhưng đơn `ORD-5831` đã bị hủy. Lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_NOT_SHIPPABLE",
  "detail": "Đơn không ở trạng thái cho phép tạo giao hàng"
}
```

Ở đây chỉ ra `/orderId` có thể giúp giao diện định vị đơn, nhưng **nguyên nhân không phải `orderId` sai cú pháp**. Nên phân biệt mã `ORDER_NOT_SHIPPABLE` với `PATTERN_MISMATCH` để client không cố thay một ID hợp lệ thành ID khác một cách mù quáng.

### 6.3. Một response lỗi validation không phải “thành công một phần”

Trong hợp đồng ví dụ, khi server trả `422`, **không tạo yêu cầu giao hàng mới**. Không nên dùng `207 Multi-Status` chỉ vì có nhiều field sai: `207` thuộc mô hình nhiều trạng thái của WebDAV, không phải cách chuẩn để báo nhiều vi phạm trong một JSON request đơn lẻ. Với API xử lý theo lô có kết quả từng item, cần **hợp đồng batch riêng** về thành công từng phần, rollback và retry.

Với lỗi validation bị từ chối toàn bộ, server vẫn có thể ghi log/audit kỹ thuật. Bảo đảm “không tạo nghiệp vụ” không đồng nghĩa “không ghi bất cứ dấu vết nào”.

## 7. Thiết kế bộ mã vi phạm dễ xử lý máy

Mã vi phạm nên **ổn định, ngắn gọn, không phụ thuộc ngôn ngữ hiển thị** và có ý nghĩa rõ trong tài liệu công khai.

| `violations[].code` | Điều kiện điển hình | Thông số an toàn có thể cung cấp |
| --- | --- | --- |
| `REQUIRED` | Thiếu thuộc tính bắt buộc | `field` nếu dùng vị trí object cha |
| `TYPE_MISMATCH` | Gửi chuỗi thay vì số hoặc object | `expectedType` |
| `TOO_SHORT` | Độ dài dưới giới hạn | `minLength` |
| `TOO_LONG` | Độ dài vượt giới hạn | `maxLength` |
| `OUT_OF_RANGE` | Số ngoài `minimum`/`maximum` | `minimum`, `maximum`, `unit` |
| `PATTERN_MISMATCH` | Mã đơn hoặc định danh sai mẫu | `patternId` thay vì lộ regex phức tạp |
| `INVALID_PHONE_FORMAT` | Số điện thoại sai cách biểu diễn đã hỗ trợ | Mã format được công bố |
| `INVALID_DATE_TIME` | Chuỗi thời gian không hợp lệ | `format: date-time` hoặc tên quy tắc |
| `INVALID_ENUM_VALUE` | Giá trị không thuộc tập chấp nhận | Danh sách giá trị cho phép nếu không nhạy cảm |
| `TOO_MANY_ITEMS` | Mảng vượt giới hạn | `maxItems` |
| `DUPLICATE_ITEM` | Hai phần tử trùng theo khóa nghiệp vụ | `relatedPaths` nếu hữu ích |
| `FORBIDDEN_FOR_METHOD` | Trường không được phép với lựa chọn hiện tại | `method` khi an toàn |
| `INVALID_COMBINATION` | Hai trường mâu thuẫn | `relatedPaths` hoặc tên ràng buộc |
| `TOTAL_WEIGHT_EXCEEDED` | Tổng khối lượng vượt mức được hỗ trợ | `maximumTotalGrams` |

Không nhất thiết phải phát minh mã khác cho mọi thuộc tính: `OUT_OF_RANGE` có thể dùng ở nhiều đường dẫn, kèm `minimum`/`maximum`. Nhưng nếu client cần một quyết định nghiệp vụ khác biệt, có thể có mã chuyên biệt như `TOTAL_WEIGHT_EXCEEDED`.

### 7.1. Không sử dụng `message` làm khóa điều khiển

Hôm nay server trả “Tên người nhận không được để rỗng”; ngày mai đội nội dung sửa thành “Vui lòng nhập tên người nhận”, hoặc phản hồi chuyển sang tiếng Anh. Cùng một vi phạm nên vẫn giữ `code: "TOO_SHORT"` và `path: "/recipient/name"`.

Client có thể:

- Hiển thị `message` đã được server bản địa hóa.
- Hoặc tự dịch theo `code` và các `params` có ý nghĩa, nếu cả hai bên thống nhất.

Không nên parse số “80” từ một câu thông báo để xác định `maxLength`; dùng tham số có schema riêng nếu việc hiển thị giới hạn là nhu cầu của client.

### 7.2. Ngữ cảnh của `params` cần được mô tả

`params: {"maximum": 30000}` chưa đủ nếu client không biết đơn vị. Có thể công bố `"unit": "gram"` hoặc giới hạn cố định trong schema của field. Không đưa nguyên giá trị người dùng nhập, token, địa chỉ đầy đủ hoặc danh sách đối tượng họ không có quyền xem vào `params`.

Thông số chỉ nên được cung cấp khi **có ích, ổn định và không làm lộ thông tin nhạy cảm**. Không phải mọi phép validation đều phải có `params`.

## 8. Định nghĩa schema cho response lỗi

Một đội API nên mô tả response lỗi trong OpenAPI hoặc tài liệu hợp đồng tương ứng, thay vì chỉ đặt ví dụ vào README. Dưới đây là **JSON Schema Draft 2020-12 minh họa** cho phần mở rộng validation của Problem Details:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ValidationProblem",
  "type": "object",
  "required": ["type", "title", "status", "code", "violations"],
  "properties": {
    "type": {"type": "string"},
    "title": {"type": "string"},
    "status": {"type": "integer", "const": 422},
    "detail": {"type": "string"},
    "instance": {"type": "string"},
    "code": {"type": "string", "const": "INPUT_VALIDATION_FAILED"},
    "requestId": {"type": "string"},
    "truncated": {"type": "boolean"},
    "violations": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "required": ["location", "code", "message"],
        "properties": {
          "location": {
            "type": "string",
            "enum": ["body", "query", "path", "header"]
          },
          "path": {"type": "string"},
          "name": {"type": "string"},
          "code": {"type": "string", "minLength": 1},
          "message": {"type": "string"},
          "params": {"type": "object"},
          "relatedPaths": {
            "type": "array",
            "items": {"type": "string"}
          }
        },
        "if": {
          "properties": {"location": {"const": "body"}},
          "required": ["location"]
        },
        "then": {"required": ["path"]},
        "else": {"required": ["name"]}
      }
    }
  }
}
```

Schema này chỉ mô tả **response lỗi validation theo quy ước của API ví dụ**: status cố định `422`, tối đa 20 phần tử, `location: body` cần `path` còn các vị trí HTTP khác cần `name`. Nếu API dùng `400` cho một số lỗi validation, cần thêm schema/response thích hợp thay vì sửa con số bằng tay trong runtime rồi tạo mâu thuẫn hợp đồng.

Vì Problem Details cho phép các **extension members**, schema trên không cấm thuộc tính bổ sung. Client nên bỏ qua những thuộc tính mở rộng không hiểu, nhưng vẫn kiểm tra các trường mà chính nó sử dụng. Nếu muốn cấm field lạ, cần cân nhắc tác động tương thích khi provider thêm metadata mới.

**Schema không tự chứng minh `path` là JSON Pointer hợp lệ hoặc trỏ đúng vị trí**; chỉ `type: "string"` chưa đủ. Server cần kiểm thử logic tạo pointer (bao gồm escape `~`, `/`), việc đặt `path` cho trường thiếu và cách ánh xạ `location`. Cũng cần kiểm tra rằng `status` trong body khớp status HTTP thật và media type đúng `application/problem+json`.

### 8.1. Thiết kế của API và chuẩn chung phải được tách bạch

Problem Details tiêu chuẩn hóa các trường lõi, **không quy định cách đặt `code` hay cấu trúc `violations` cho mọi nhà cung cấp**. Vì vậy, khi công bố:

1. Ghi rõ version của hợp đồng lỗi.
2. Cung cấp ví dụ cụ thể cho field, mảng và lỗi nhiều trường.
3. Công bố bộ mã lỗi và cách ánh xạ tới status HTTP.
4. Phân biệt những trường **bắt buộc** với những trường tùy chọn.
5. Công bố quy tắc pointer, thứ tự, giới hạn danh sách và hành vi khi `truncated`.
6. Quy định việc thêm mã lỗi hoặc `params` mới có ảnh hưởng consumer như thế nào.

## 9. Cách client đọc và gắn nhiều lỗi vào giao diện

Một giao diện hoặc service consumer thường cần **phân loại response trước**, rồi mới sử dụng `violations`. Không nên coi mọi phản hồi không phải 2xx đều có mảng lỗi field.

```mermaid
flowchart TD
    A["Client nhận HTTP response"] --> B{"Có response hoàn chỉnh?"}
    B -->|Không| N["Lỗi mạng/timeout: kết quả có thể chưa rõ"]
    B -->|Có| C{"Content-Type + status + loại lỗi đã công bố?"}
    C -->|"422 + validation problem"| D["Đọc violations và kiểm tra schema"]
    C -->|"401/403"| E["Xử lý xác thực/quyền"]
    C -->|"409/412"| F["Xử lý xung đột/trạng thái hiện tại"]
    C -->|"429/503"| G["Điều tiết request/retry an toàn"]
    C -->|"Khác"| H["Xử lý lỗi tổng thể theo hợp đồng"]
    D --> I["Nhóm theo location và path/name"]
    I --> J["Đánh dấu field và hiển thị lỗi toàn form"]
```

### 9.1. Ví dụ ánh xạ JSON Pointer trong JavaScript

Mã minh họa sau **chỉ chuyển pointer thành các token vị trí**, không truy cập object theo những khóa không tin cậy:

```javascript
function decodeJsonPointer(pointer) {
  if (pointer === "") return [];
  if (typeof pointer !== "string" || !pointer.startsWith("/")) {
    throw new Error("Invalid JSON Pointer");
  }
  return pointer
    .slice(1)
    .split("/")
    .map(token => token.replace(/~1/g, "/").replace(/~0/g, "~"));
}

const examples = [
  "/recipient/name",
  "/packages/1/weightGrams",
  "/metadata/sales~1region",
  "/metadata/owner~0team"
];

for (const path of examples) {
  console.log(path, decodeJsonPointer(path));
}
// /recipient/name           -> ["recipient", "name"]
// /packages/1/weightGrams   -> ["packages", "1", "weightGrams"]
// /metadata/sales~1region   -> ["metadata", "sales/region"]
// /metadata/owner~0team     -> ["metadata", "owner~team"]
```

Trong production, nên **kiểm tra thêm cú pháp escape `~` hợp lệ** (ví dụ chỉ chấp nhận `~0`, `~1`), giới hạn chiều dài pointer và số token, không dùng các token không tin cậy để truy cập thuộc tính nguy hiểm như `__proto__` qua các thao tác ghi động. Nên ánh xạ pointer vào **bảng field đã biết của form**, thay vì cho server tùy ý chỉ định một cấu trúc đối tượng bất kỳ.

### 9.2. Gắn lỗi cho mảng động

Nếu form có hai kiện và nhận `path: "/packages/1/weightGrams"`, client gắn lỗi vào trường cân nặng của **kiện thứ hai trong request đã gửi**. Đường dẫn phản ánh **vị trí trong bản input được validation**, không phải ID vĩnh viễn của kiện.

Nếu người dùng xóa hoặc sắp xếp lại kiện **sau lúc gửi** nhưng trước lúc response đến, dùng ngay index 1 trên giao diện mới có thể gắn sai hàng. Có thể giải quyết bằng cách giữ snapshot/phiên bản form của request, đối chiếu request ID hoặc ánh xạ vị trí sang ID ổn định phía giao diện khi xây request.

### 9.3. Hiển thị lỗi nhiều trường và lỗi toàn form

| Vi phạm | Gợi ý xử lý phía client |
| --- | --- |
| `/recipient/name` `TOO_SHORT` | Đánh dấu input tên, hiển thị hướng dẫn nhập tên |
| `/packages/0/weightGrams` `OUT_OF_RANGE` | Đánh dấu cân nặng kiện thứ nhất |
| `/packages` `TOTAL_WEIGHT_EXCEEDED` | Hiển thị lỗi ở phần danh sách kiện, không gán bừa cho một kiện |
| `/deliveryAddress` `REQUIRED` | Mở phần địa chỉ và nhắc nhập thông tin |
| `""` `EXPECTED_OBJECT` | Hiển thị lỗi toàn form/request |
| `location: "query", name: "limit"` | Sửa tham số request hoặc báo lỗi tích hợp; không ép gắn vào JSON form |

**API không nên trả mã lỗi khiến client phải tự suy đoán cách sửa**. Nhưng phía gọi cũng không nên tự động sửa dữ liệu mang ý nghĩa nghiệp vụ (ví dụ giảm số lượng đơn hàng từ 30 xuống 20) khi chưa có quyết định của người dùng hoặc quy tắc được ủy quyền.

## 10. Bảo mật, độ tin cậy và hiệu năng của error response

### 10.1. Không rò rỉ dữ liệu đầu vào và dữ liệu nội bộ

Một response lỗi có thể bị lưu tại client, gateway, log, APM hoặc hệ thống hỗ trợ. Vì vậy:

- Không echo bearer token, mật khẩu, khóa API, thông tin thẻ, địa chỉ đầy đủ hay toàn bộ body vào `detail`/`message`.
- Không đưa raw SQL, stack trace, tên bảng, shard hoặc đường dẫn tệp trong mã lỗi trả cho consumer.
- Không tiết lộ “mã đơn có tồn tại ở tenant khác” chỉ để trả được một vi phạm thật chi tiết.
- Chỉ trả `params` có ý nghĩa công khai; ví dụ mức giới hạn độ dài thường an toàn, nhưng số dư tài khoản khác có thể không.
- Có thể kiểm tra xác thực và phân quyền thích hợp **trước khi công bố lỗi nghiệp vụ hoặc dữ liệu liên quan**, theo mô hình bảo mật của API.

Một mã `X-Request-Id` giúp hai phía đối chiếu log, nhưng **không phải một bí mật cấp quyền** và không nên chứa dữ liệu cá nhân hay ID nội bộ dễ suy đoán.

### 10.2. Giới hạn chi phí validation và số lỗi

Gom nhiều lỗi có thể tăng chi phí khi input cực lớn hoặc regex quá phức tạp. Bên cung cấp nên giới hạn:

- Kích thước body và độ sâu JSON trước khi validation nặng.
- Số phần tử mảng và số lần kiểm tra liên trường.
- Số lượng violations có thể thu thập/trả về.
- Thời gian kiểm tra và tài nguyên dùng cho regex.
- Chi phí xử lý các quy tắc cần truy vấn database/đối tác.

Một API không cần truy cập database để phát hiện `quantity: "abc"` sai kiểu. Ngược lại, kiểm tra “tồn kho đủ” có thể cần trạng thái động và **không nên được trả như lỗi schema tĩnh**.

### 10.3. Validation thất bại và tác dụng phụ nghiệp vụ

Trong API tạo giao hàng minh họa, một response `422 INPUT_VALIDATION_FAILED` cam kết **không tạo shipment request**. Bên cung cấp phải kiểm tra các điều kiện cần thiết trước khi ghi, hoặc bảo đảm rollback/ngữ nghĩa transaction phù hợp. Không được tạo một số kiện rồi mới trả `422` như thể toàn bộ request bị từ chối, trừ khi API đã công bố mô hình xử lý từng phần khác hẳn.

Với các hệ thống phân tán, validation thành công tại thời điểm đọc chưa bảo đảm điều kiện còn đúng lúc ghi; cần bảo vệ bất biến trước race condition. Lỗi validation **không giải quyết** bài toán retry `POST` sau timeout: client vẫn cần idempotency key hoặc cách đối chiếu kết quả khi response bị mất.

### 10.4. Quan sát lỗi mà không tạo dữ liệu metric quá nhiều

Nên đo số request validation thất bại, tỉ lệ mã `code`/`violations[].code`, endpoint, phiên bản consumer và vùng triển khai phù hợp. **Không dùng nguyên giá trị `path` có ID, UUID hoặc chỉ số động tùy ý làm nhãn metric không giới hạn**, vì có thể gây cardinality quá cao. Chuẩn hóa đường dẫn như `/packages/{index}/weightGrams` để tổng hợp nếu cần.

Ghi log đủ correlation ID và mã quy tắc; hạn chế lưu raw payload nhạy cảm. Một tăng đột biến `TYPE_MISMATCH` sau khi phát hành SDK mới có thể cho thấy consumer bị lỗi triển khai, còn một tăng đột biến `409` thường cần phân tích trạng thái nghiệp vụ khác với lỗi schema.

## 11. Validation trong POST, PUT và PATCH: pointer trỏ vào đâu?

Ở request `POST` tạo mới với body là biểu diễn tài nguyên, `path` trỏ vào input body rất tự nhiên. Nhưng các kiểu cập nhật có ngữ nghĩa khác:

| Phương thức / định dạng | Điểm cần làm rõ |
| --- | --- |
| `POST` tạo tài nguyên | Pointer thường trỏ tới request body gửi để tạo |
| `PUT` thay thế tài nguyên | Pointer trỏ tới biểu diễn thay thế; field thiếu có thể khác nghĩa với PATCH |
| `PATCH application/merge-patch+json` | Body chỉ có những thay đổi; field vắng mặt thường giữ nguyên, `null` yêu cầu loại bỏ thuộc tính theo JSON Merge Patch |
| `PATCH application/json-patch+json` | Body là **mảng operation**; con trỏ tới operation sai khác con trỏ tới field đích trên resource |

Ví dụ JSON Patch:

```http
PATCH /v1/shipments/SHP-9027 HTTP/1.1
Host: shipping.example.test
Content-Type: application/json-patch+json
If-Match: "shipment-rev-4"

[
  {"op": "replace", "path": "/packages/0/weightGrams", "value": -2}
]
```

Có ít nhất **hai vị trí khác nhau**:

- `/0/value`: nơi chứa giá trị `-2` **trong request patch document**.
- `/packages/0/weightGrams`: vị trí tài nguyên đích mà patch muốn thay đổi.

Nếu API chỉ có trường `path`, client có thể nhầm hai phạm vi. Một lựa chọn là thêm `pathSpace: "request-body"` hoặc `"target-resource"` theo hợp đồng, hoặc dùng `path` luôn trỏ request body và `targetPath` biểu thị vị trí đích. **Không tự đổi ý nghĩa `path` giữa POST và PATCH mà không công bố**.

Nếu patch hợp lệ về cấu trúc nhưng không phù hợp với phiên bản tài nguyên hiện tại, `412 Precondition Failed` có thể đúng khi `If-Match` không khớp. Nếu trạng thái nghiệp vụ không cho cập nhật, `409 Conflict` có thể phù hợp. Mọi phép cập nhật còn cần kiểm tra quyền, schema trạng thái sau thay đổi và bảo đảm không ghi dữ liệu không hợp lệ.

## 12. Khả năng tương thích của hợp đồng lỗi

Hợp đồng lỗi thay đổi cũng có thể phá client, dù endpoint thành công giữ nguyên.

| Thay đổi | Nguy cơ đối với consumer |
| --- | --- |
| Đổi `code: "INPUT_VALIDATION_FAILED"` thành mã mới | Nhánh xử lý lỗi tổng thể không còn hoạt động |
| Đổi `path` từ JSON Pointer sang `recipient.name` | Client không xác định được vị trí trường |
| Đổi chỉ số mảng từ 0-based sang 1-based | Gắn lỗi nhầm phần tử |
| Đổi `location`/`name` thành đường dẫn lẫn lộn | Client không phân biệt query/header/body |
| Xóa `violations` hoặc đổi từ array sang object | Parser và giao diện lỗi |
| Đổi `status` từ 422 sang 200 rồi “báo lỗi trong body” | Sai kỳ vọng HTTP, ảnh hưởng gateway/SDK |
| Thay `message` tiếng Việt thành tiếng Anh | Không nên phá client nếu đã dựa vào `code` thay vì text |
| Thêm mã vi phạm hoặc `params` mới | Client cần fallback cho mã chưa biết |
| Bỏ giới hạn danh sách hoặc thay `truncated` | Có thể tăng tải và làm UI hiểu sai số lỗi |

Để mở rộng an toàn:

1. Giữ **đường dẫn và ý nghĩa** ổn định cho các rule đã công bố.
2. Client cần có **fallback** cho mã lỗi mới, không crash khi gặp thuộc tính mở rộng không biết.
3. Với thay đổi breaking, công bố version/contract mới hoặc thời hạn hỗ trợ phù hợp.
4. Kiểm thử cả **HTTP status, media type, schema response, mã lỗi, pointer và hậu điều kiện**, không chỉ text của body.
5. Đánh giá việc thêm/sửa validation ở request: một trường từng hợp lệ nhưng nay bị từ chối là thay đổi hành vi đối với consumer, dù response lỗi được thiết kế đúng.

## 13. Ma trận kiểm thử dành riêng cho lỗi nhiều vi phạm

| Mã test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| E01 | Request hợp lệ | Không có validation problem; kết quả thành công theo hợp đồng |
| E02 | `recipient.name` rỗng | Một violation `TOO_SHORT` đúng pointer `/recipient/name` |
| E03 | `packages[0].weightGrams = 0` | `OUT_OF_RANGE` tại `/packages/0/weightGrams` |
| E04 | `packages[1].weightGrams = 35000` | Pointer chỉ đúng phần tử thứ hai, không phải thứ nhất |
| E05 | Hai field độc lập cùng sai | Một response gồm cả hai violations, không mất lỗi |
| E06 | Thiếu `deliveryAddress` khi `HOME_DELIVERY` | `REQUIRED` tại `/deliveryAddress` dù thuộc tính chưa tồn tại |
| E07 | `HOME_DELIVERY` có `pickupPointId` | `FORBIDDEN_FOR_METHOD` tại field không được phép |
| E08 | Mâu thuẫn tổng trọng lượng | Lỗi tại `/packages` hoặc quy ước liên trường được công bố |
| E09 | JSON root là array thay vì object | Lỗi toàn body với `path: ""` nếu có cây JSON |
| E10 | JSON sai cú pháp | `400 INVALID_JSON`, không bịa field pointer |
| E11 | Content type `text/plain` | `415` hoặc phản hồi media type theo hợp đồng |
| E12 | Body vượt giới hạn | `413`, không parse/echo toàn body |
| E13 | Field có tên chứa `/` hoặc `~` | Pointer được escape `~1` và `~0` đúng |
| E14 | Hơn 20 vi phạm có thể xác định | Tối đa 20 phần tử và `truncated: true` theo hợp đồng |
| E15 | Một field vi phạm hai quy tắc | Cả hai code được biểu đạt hoặc quy tắc ưu tiên được công bố |
| E16 | Lỗi độc lập nhưng một object cha sai kiểu | Không tạo hàng loạt lỗi con không có nghĩa |
| E17 | Token không có quyền với đơn | Không rò rỉ trạng thái hoặc field lỗi nội bộ |
| E18 | API trả bản dịch `message` khác | `code` và `path` giữ nghĩa, client xử lý như cũ |
| E19 | Server trả status HTTP 422 nhưng body `status: 400` | Contract test phát hiện bất nhất |
| E20 | Form thay đổi thứ tự mảng trong khi chờ response | Client không gắn lỗi nhầm phần tử |
| E21 | `PATCH` với giá trị sai | Phân biệt pointer trong patch document và target resource |
| E22 | Request bị từ chối vì validation | Không tạo shipment request/tác dụng phụ nghiệp vụ ngoài cam kết |
| E23 | `type` hoặc `code` chưa biết với client cũ | Client có fallback an toàn |
| E24 | Request ID được ghi ở header và body | Có thể đối chiếu log; không chứa bí mật |

### 13.1. Kiểm thử dạng kịch bản

```gherkin
Feature: Trả danh sách vi phạm của yêu cầu giao hàng

  Scenario: Nhiều trường độc lập bị sai
    Given người gọi đã được xác thực và được phép sử dụng API
    And body là JSON hợp lệ nhưng tên người nhận rỗng
    And khối lượng kiện đầu tiên là 0
    When client gọi POST /v1/shipment-requests
    Then server trả HTTP 422 và Content-Type application/problem+json
    And code tổng thể là INPUT_VALIDATION_FAILED
    And violations có TOO_SHORT tại /recipient/name
    And violations có OUT_OF_RANGE tại /packages/0/weightGrams
    And không có shipment request mới được tạo

  Scenario: Thiếu một trường bắt buộc
    Given body HOME_DELIVERY không có deliveryAddress
    When client gửi yêu cầu hợp lệ ở những trường còn lại
    Then violations chứa REQUIRED tại /deliveryAddress
    And client không cần đọc được giá trị ở pointer đó

  Scenario: Giới hạn lỗi
    Given body có nhiều hơn 20 vi phạm có thể xác định
    When server xác thực và kiểm tra body
    Then response có tối đa 20 violations
    And truncated là true
```

Những kịch bản này cố ý chọn `422` và giới hạn 20 theo **API minh họa**; không nên xem đó là ràng buộc chung của tất cả REST API. Khi hiện thực, cần test thực tế đúng schema và quy tắc lỗi của dịch vụ.

## 14. Bài tập thực hành: thiết kế lỗi cho API đăng ký khóa học

Giả sử `POST /v1/enrollments` nhận:

```json
{
  "courseId": "CRS-101",
  "learner": {
    "email": "not-an-email",
    "displayName": ""
  },
  "sessions": [
    {"sessionId": "SES-001", "seats": 0},
    {"sessionId": "SES-002", "seats": 101}
  ],
  "deliveryMode": "ONLINE",
  "campusId": "CAMPUS-1"
}
```

Hợp đồng ví dụ: `displayName` dài 1–80 ký tự, email phải đúng định dạng được hỗ trợ, `seats` từ 1 đến 10, khi `ONLINE` thì **không gửi `campusId`**, khi `ON_CAMPUS` thì `campusId` bắt buộc. Câu hỏi:

1. Hãy chỉ ra ít nhất năm vi phạm trong request và tạo `path` JSON Pointer tương ứng.
2. Viết response HTTP `422` dạng Problem Details có `code` cấp request và mảng `violations`. Có cần `params` cho `seats` không?
3. Nếu request thiếu hẳn `learner` thì trả lỗi ở `/learner` hay đồng thời báo thiếu `/learner/email` và `/learner/displayName`? Chọn quy ước và giải thích.
4. Nếu `email` sai định dạng nhưng lại thuộc một người dùng không được phép xem, được trả chi tiết tài khoản tồn tại không?
5. Nếu nhập thêm 100 session sai, server nên trả toàn bộ 100 lỗi hay dùng giới hạn? Client biết response có bị cắt không bằng cách nào?
6. Nếu client đổi thứ tự `sessions` trong khi đang chờ response, phải ánh xạ lỗi theo chỉ số ra sao?

**Gợi ý:** những pointer có thể có gồm `/learner/email`, `/learner/displayName`, `/sessions/0/seats`, `/sessions/1/seats` và `/campusId`. `params: {"minimum":1,"maximum":10}` có ích cho lỗi seats. Với object cha thiếu, nên báo một lỗi `REQUIRED` ở `/learner` nếu đó là quy ước của API; không được phát sinh chi tiết về dữ liệu người dùng hoặc khóa học mà caller không có quyền biết. Client nên gắn lỗi vào bản request được gửi, không tự gắn theo thứ tự form đã thay đổi.

## 15. Checklist trước khi công bố error contract

1. **HTTP status đúng ngữ nghĩa:** phân biệt 400/415/413 với 422, 401/403, 409/412 và lỗi hệ thống.
2. **Định dạng lỗi nhất quán:** media type, `type`, `code`, `requestId`, `violations` và các trường tùy chọn rõ ràng.
3. **Mã máy đọc được:** mã tổng thể và mã từng quy tắc ổn định; `message` có thể bản địa hóa.
4. **Đường dẫn thống nhất:** body dùng JSON Pointer, mảng dùng index bắt đầu từ 0, escape `~` và `/` đúng.
5. **Trường thiếu và lỗi root có quy ước:** pointer có thể chỉ vị trí chưa tồn tại; `""` dùng cho toàn body khi có ý nghĩa.
6. **Phân biệt vị trí HTTP:** query, path parameter, header và body không bị trộn thành một kiểu đường dẫn.
7. **Quan hệ liên trường rõ:** lỗi tổng hợp có một vị trí gắn thích hợp hoặc `relatedPaths` theo hợp đồng.
8. **Nhiều vi phạm có giới hạn:** xác định collect-all, thứ tự, ưu tiên, số tối đa và `truncated`.
9. **Bảo vệ thông tin:** không echo secret/PII, không tiết lộ sự tồn tại dữ liệu không có quyền, giới hạn chi phí.
10. **Kiểm thử schema và hậu điều kiện:** HTTP status/body nhất quán, lỗi không tạo tác dụng phụ trái cam kết, client có fallback khi gặp mã mới.
11. **Quy tắc cập nhật rõ:** POST/PUT/PATCH phải định nghĩa pointer chỉ input hay tài nguyên đích.
12. **Kế hoạch tương thích:** không đổi cú pháp pointer hay ý nghĩa mã lỗi âm thầm sau khi consumer đã sử dụng.

## 16. Tổng kết

Một lỗi kiểm tra hợp lệ tốt không chỉ nói “request sai” mà phải **biểu diễn được từng vi phạm**, gồm **vị trí trường, mã quy tắc, thông điệp và các giới hạn cần thiết**. JSON Pointer giúp xác định chính xác thuộc tính lồng và phần tử mảng; một mảng `violations` có cấu trúc giúp phía gọi sửa nhiều lỗi trong một vòng mà không phải đoán từ text.

Khi kết hợp với **HTTP status phù hợp**, Problem Details hoặc định dạng lỗi được công bố rõ, kiểm soát số lỗi, phân quyền, giới hạn thông tin nhạy cảm, xử lý đồng thời và kiểm thử hợp đồng, response lỗi trở thành một giao diện ổn định giữa các hệ thống. **Đường dẫn đúng, mã lỗi ổn định và ngữ nghĩa từ chối toàn bộ** là nền tảng để API dễ tích hợp, an toàn và phát triển tương thích theo thời gian.
