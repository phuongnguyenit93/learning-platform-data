# Ngôn ngữ thông báo lỗi và yêu cầu giữ mã lỗi độc lập với bản dịch

Một API dùng chung cho ứng dụng tiếng Việt, ứng dụng tiếng Anh và hệ thống đối tác cần trả lời hai nhu cầu khác nhau khi gặp lỗi: **con người cần hiểu chuyện gì xảy ra**, còn **phần mềm cần xác định lỗi nào đã xảy ra để xử lý nhất quán**. Nếu lập trình viên viết logic `if (message === "Không thể hủy đơn hàng")`, chỉ cần bản dịch đổi dấu câu thành “Đơn hàng không thể hủy” là chức năng xử lý lỗi có thể hỏng.

Vì vậy, **ngôn ngữ của thông báo lỗi không được quyết định danh tính hay ý nghĩa của mã lỗi**. Mã lỗi cho máy phải ổn định qua các ngôn ngữ và thay đổi câu chữ; thông báo hiển thị cho người dùng có thể được dịch, điều chỉnh giọng điệu hoặc bổ sung ngữ cảnh mà không làm thay đổi cách client nhận diện lỗi.

Bài học thuộc chương **Thiết kế lỗi như một phần của hợp đồng** của module `INTEGRATION_API_FUNDAMENTALS`. Trong cách tiếp cận API như hợp đồng giao tiếp giữa các hệ thống, chúng ta sẽ phân biệt HTTP status, mã lỗi ứng dụng, ngôn ngữ thông báo và dữ liệu có cấu trúc; thiết kế thương lượng ngôn ngữ, bảo mật, khả năng quan sát, retry và kiểm thử tương thích cho API tích hợp.

Các URI, tên mã, cấu trúc extension và chính sách ngôn ngữ trong bài chỉ là **hợp đồng ví dụ**. Không được suy ra HTTP tự chuẩn hóa một danh sách mã lỗi doanh nghiệp hay một bộ bản dịch chung cho mọi API.

## 1. Một tình huống, hai ngôn ngữ, một lỗi nghiệp vụ

Giả sử đơn hàng `ord_2048` đã được giao cho đơn vị vận chuyển, nên người mua không còn được hủy qua thao tác thông thường.

Client tại Việt Nam gửi:

```http
POST /v1/orders/ord_2048/cancel HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Accept-Language: vi-VN
Content-Type: application/json

{"reason":"customer_changed_mind"}
```

Phản hồi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi-VN
Cache-Control: no-store
X-Request-ID: req_7f91

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Không thể hủy đơn hàng",
  "status": 409,
  "detail": "Đơn hàng đã bàn giao cho đơn vị vận chuyển.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_7f91"
}
```

Cùng điều kiện nghiệp vụ nhưng một client khác gửi:

```http
POST /v1/orders/ord_2048/cancel HTTP/1.1
Host: api.example.test
Accept: application/problem+json
Accept-Language: en-US
Content-Type: application/json

{"reason":"customer_changed_mind"}
```

Và nhận:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en-US
Cache-Control: no-store
X-Request-ID: req_8a12

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been handed to the carrier.",
  "instance": "/v1/orders/ord_2048",
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_8a12"
}
```

Trong hai phản hồi:

- **`409`, `type`, `code` và `currentState` không đổi** vì lỗi nghiệp vụ và trạng thái đơn không đổi.
- **`title` và `detail` thay đổi theo ngôn ngữ**.
- `Content-Language` cho biết ngôn ngữ của nội dung phản hồi, không phải loại file.
- `requestId` khác nhau vì hai request riêng biệt; nó hỗ trợ truy vết chứ không định danh loại lỗi.
- Đường dẫn `type` minh họa URI định danh loại vấn đề. `code` và `currentState` là **extension fields do API định nghĩa**, không phải trường chuẩn bắt buộc của Problem Details.

Client có thể dựa vào `code === "ORDER_NOT_CANCELLABLE"` để ẩn nút hủy, hiển thị hành động trả hàng nếu phù hợp và ghi telemetry, bất kể UI đang dùng tiếng Việt, tiếng Anh hay một ngôn ngữ khác.

**Tuyệt đối không xem `title`/`detail` được dịch là khóa điều khiển luồng chương trình.**

## 2. Bốn lớp ý nghĩa cần tách trong hợp đồng lỗi

Một phản hồi lỗi có thể chứa thông tin ở nhiều lớp, và mỗi lớp có độ ổn định khác nhau.

| Lớp | Ví dụ | Người dùng chính | Có được thay đổi theo ngôn ngữ? |
|---|---|---|---|
| **HTTP status** | `409 Conflict` | HTTP client, proxy, monitoring | **Không**: status code dạng số |
| **Problem type / mã lỗi ứng dụng** | `https://.../order-not-cancellable`, `ORDER_NOT_CANCELLABLE` | Logic client, tài liệu API, thống kê | **Không** |
| **Thông điệp cho con người** | `Không thể hủy đơn hàng`, `Order cannot be cancelled` | Người dùng cuối, hỗ trợ vận hành | **Có** |
| **Dữ liệu lỗi có cấu trúc** | `currentState: "shipped"`, `field: "/quantity"` | Form validation, workflow, logs | Khóa, code, enum **không dịch**; nhãn hiển thị có thể dịch riêng |

Thứ tự tư duy khi xử lý lỗi nên là:

1. Đọc **HTTP status** để nhận biết nhóm kết quả và hành vi HTTP chung.
2. Đọc **`type` hoặc `code` ổn định** để xác định tình huống nghiệp vụ cụ thể.
3. Đọc **extension fields có cấu trúc** nếu client cần chi tiết như field lỗi, giới hạn giá trị hay trạng thái hiện tại.
4. Dùng **`title`/`detail` để hiển thị hoặc hỗ trợ chẩn đoán**, không so khớp chuỗi.

### Vì sao HTTP status chưa đủ?

Nhiều nguyên nhân khác nhau có thể cùng trả `409 Conflict`:

- `ORDER_NOT_CANCELLABLE`: đơn đã qua giai đoạn cho phép hủy.
- `ORDER_ALREADY_SUBMITTED`: đơn không thể gửi lại từ trạng thái hiện tại.
- `RESERVATION_ALREADY_RELEASED`: yêu cầu giải phóng giữ hàng không còn phù hợp.
- `DUPLICATE_OPERATION`: một thao tác nghiệp vụ đã được xử lý hoặc xung đột với yêu cầu khác.

Nhìn vào status `409`, client biết có **xung đột với trạng thái hiện tại**. Nhưng để chọn bước tiếp theo — đọc lại, dừng, hướng người dùng tạo yêu cầu trả hàng — client cần nhận diện **loại vấn đề** qua mã ổn định.

### Vì sao mã lỗi chưa thay thế được status?

Một API có thể có mã `ORDER_NOT_CANCELLABLE` nhưng không nên lúc trả `200 OK`, lúc trả `409 Conflict` cho cùng kiểu thất bại mà không có chủ đích rõ. Status được HTTP client, proxy, retry policy và monitoring sử dụng. **Mã lỗi ứng dụng bổ sung độ chi tiết, không được dùng để che sai ngữ nghĩa HTTP.**

## 3. Problem Details: khung lỗi chuẩn và phần mở rộng

**Problem Details for HTTP APIs (RFC 9457)** mô tả cách biểu diễn các vấn đề trong HTTP response. Media type JSON thường dùng:

```http
Content-Type: application/problem+json
```

Các thành viên chuẩn thường gặp:

| Thành viên | Vai trò | Quy tắc thiết kế |
|---|---|---|
| `type` | URI reference nhận diện **loại vấn đề** | Chọn URI **ổn định**, không thay theo locale; nếu vắng mặt mặc định là `about:blank` |
| `title` | Tóm tắt ngắn gọn, dễ đọc về loại vấn đề | Về cơ bản ổn định theo loại vấn đề, **ngoại trừ bản địa hóa** |
| `status` | HTTP status của lần xảy ra vấn đề | Nếu cung cấp, phải nhất quán với status thực của response tại origin |
| `detail` | Giải thích dễ đọc về lần xảy ra vấn đề cụ thể | Có thể thay theo ngữ cảnh, ngôn ngữ; **không dành để parse** |
| `instance` | URI reference nhận diện lần xảy ra vấn đề cụ thể | Hữu ích cho truy vết; **không phải** định danh loại lỗi |

`type` và `instance` có vai trò khác nhau. `type` như `https://api.example.test/problems/order-not-cancellable` nhận diện **loại lỗi**. `instance` có thể tham chiếu occurrence cụ thể, ví dụ `/problems/occurrences/occ_8a12`, hoặc theo contract là URI request/resource liên quan; không dùng `instance` thay cho `code`.

Khi `type` không có hoặc là `about:blank`, loại vấn đề dựa vào HTTP status và `title` thường phản ánh reason phrase của status (có thể bản địa hóa). Với lỗi nghiệp vụ cụ thể cần client xử lý khác nhau, nên công bố **type URI chuyên biệt** hoặc mã ổn định có hợp đồng.

### Mã `code` không phải thành viên chuẩn bắt buộc

Một API có thể thêm:

```json
{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped"
}
```

`code` và `currentState` là **extension**. RFC 9457 không chuẩn hóa tên `code` hay một taxonomy mã lỗi chung. Vì vậy phải công bố rõ cách đặt mã, phạm vi áp dụng, giá trị, ý nghĩa và phiên bản tương thích trong OpenAPI/tài liệu.

Có thể chọn **chỉ `type` ổn định** nếu ứng dụng không cần `code` riêng. Nếu dùng cả hai, cần bảo đảm **ánh xạ có quy tắc**, tránh một `type` đi với nhiều mã mâu thuẫn hoặc cùng mã mang nhiều nghĩa.

### Cẩn thận với tính ổn định của `title`

`title` là thông điệp ngắn theo **loại vấn đề**; không nên biến nó thành chuỗi chứa từng ID, số tiền hoặc input riêng. Những chi tiết của lần lỗi cụ thể nên ở `detail` hay extension. Dù `title` có thể dịch, client **không** được dựa vào giá trị chính xác của nó để nhận diện loại lỗi.

## 4. Anti-pattern: lấy câu chữ làm API contract

Ví dụ một client sai:

```typescript
function handleError(error: { message: string }) {
  if (error.message === "Không thể hủy đơn hàng") {
    showReturnFlow();
  } else if (error.message.includes("thử lại")) {
    retryImmediately();
  } else {
    showGenericError();
  }
}
```

Có hàng loạt cách làm đoạn code này hỏng:

- Server chỉnh dấu câu, đổi giọng điệu hoặc dùng đại từ khác.
- App chuyển sang tiếng Anh.
- Dịch vụ bổ sung ID hoặc thông tin ngữ cảnh vào câu.
- Một bản dịch khác chứa từ “thử lại” nhưng lỗi thực tế không thể retry.
- Một lỗi xác thực bị thay thông điệp vì chính sách bảo mật.
- Mỗi môi trường staging/production dùng bản dịch khác nhau.

Thay bằng code/machine fields:

```typescript
type ApiProblem = {
  type?: string;
  status?: number;
  code?: string;
  title?: string;
  detail?: string;
  currentState?: string;
  requestId?: string;
};

function handleProblem(problem: ApiProblem) {
  switch (problem.code) {
    case "ORDER_NOT_CANCELLABLE":
      showReturnFlowIfAllowed();
      break;
    case "STALE_RESOURCE":
      promptReloadBeforeRetry();
      break;
    case "RATE_LIMITED":
      followRetryPolicyAndRetryAfter();
      break;
    default:
      showGenericErrorWithReference(problem.requestId);
  }
}
```

Đây là pseudocode TypeScript minh họa. `RATE_LIMITED` chỉ có ý nghĩa theo hợp đồng ví dụ; `Retry-After` là **response header** cần được parse nếu server cung cấp, không phải nằm ngầm trong chuỗi `detail`. Client vẫn phải xét **HTTP status, method, idempotency, giới hạn retry và quyền** trước khi tự động gửi lại request.

**Nguyên tắc:** thay đổi bản dịch phải được xem là cập nhật nội dung hiển thị, không phải cập nhật logic nghiệp vụ.

## 5. Thiết kế taxonomy mã lỗi ổn định

Một mã lỗi tốt có **định danh ổn định** và mô tả đủ cụ thể để consumer biết phải xử lý gì.

Ví dụ các mã do hệ thống giả định định nghĩa:

| Mã | HTTP status minh họa | Ý nghĩa ổn định | Hành vi client thường phù hợp |
|---|---|---|---|
| `INVALID_INPUT` | `400` hoặc `422` theo quy ước | Request vi phạm quy tắc dữ liệu | Hiển thị lỗi theo field, sửa input |
| `ORDER_NOT_CANCELLABLE` | `409` | Đơn không cho phép hủy qua hành động này | Dừng thao tác, hướng tới lựa chọn hợp lệ |
| `STALE_RESOURCE` | `412` | Điều kiện `If-Match` không khớp | GET lại, cân nhắc cập nhật |
| `PAYMENT_METHOD_REJECTED` | `422` hoặc mã khác theo contract | Phương thức thanh toán không được chấp nhận | Yêu cầu phương thức khác nếu an toàn |
| `QUOTA_EXCEEDED` | `429` hoặc `403` tùy chính sách quota | Vượt giới hạn theo gói/quyền hoặc tốc độ | Xem loại quota trước khi retry |
| `RATE_LIMITED` | `429` | Tạm bị giới hạn tần suất | Backoff/`Retry-After`, không gửi dồn |
| `DEPENDENCY_TEMPORARILY_UNAVAILABLE` | `503` | Dịch vụ phụ thuộc tạm không đáp ứng | Retry có giới hạn nếu thao tác an toàn |
| `RESOURCE_NOT_FOUND` | `404` | Không tìm thấy tài nguyên theo khả năng xem của caller | Kiểm tra ID/quyền, không đoán thêm |
| `ACCESS_DENIED` | `403` | Hành động bị từ chối theo quyền | Không retry với cùng quyền vô hạn |

Bảng này chỉ là **một phương án thiết kế**; HTTP status chính xác phụ thuộc hợp đồng. Mã lỗi không nên được đặt theo ngôn ngữ, ví dụ `DON_HANG_KHONG_THE_HUY` chỉ vì UI chính dùng tiếng Việt. Chọn **định danh ngôn ngữ trung lập trong cách sử dụng** (thường là ASCII uppercase snake case), rồi tài liệu hóa ý nghĩa chính xác bằng mọi ngôn ngữ cần hỗ trợ.

### Tiêu chí đặt mã

1. **Ngữ nghĩa hơn kỹ thuật nội bộ:** `ORDER_NOT_CANCELLABLE` tốt hơn `SERVICE_17_IF_421`.
2. **Không chứa câu dịch:** tránh `KHONG_THE_HUY_DON` và các biến thể phụ thuộc văn phong.
3. **Không nhét giá trị động vào mã:** dùng `ORDER_LIMIT_EXCEEDED` kèm `limit: 20`, không tạo `ORDER_LIMIT_EXCEEDED_20`.
4. **Không tái sử dụng mã cho nghĩa mới:** nếu thay chính sách lớn, cần đánh giá mã mới hoặc versioning.
5. **Một mã — một điều kiện xử lý có thể mô tả:** không gộp mọi lỗi xác thực, thanh toán và trạng thái vào `SOMETHING_WRONG` nếu client cần phân biệt.
6. **Quy định phạm vi:** mã dùng toàn API, từng domain hay từng operation? Tránh trùng mã khác nghĩa.
7. **Có mục tài liệu và test:** mỗi mã được công bố phải có điều kiện phát sinh, status tương ứng và hướng xử lý.

Không nhất thiết tạo hàng nghìn mã cực chi tiết cho từng tình huống tạm thời. Độ chi tiết phải phục vụ **quyết định hợp lý của consumer**, không phản chiếu mọi exception nội bộ.

## 6. Tách mã lỗi công khai khỏi khóa bản dịch

Một hệ thống có thể giữ ba trường nội bộ riêng:

```text
Public error code:     ORDER_NOT_CANCELLABLE
Problem type:          https://api.example.test/problems/order-not-cancellable
Internal message key:  errors.order.cancel.notAllowed
```

`ORDER_NOT_CANCELLABLE` là **hợp đồng với consumer**. `errors.order.cancel.notAllowed` là **khóa trong bộ catalog dịch nội bộ**; hệ thống có thể chuyển từ file JSON sang dịch vụ bản địa hóa, đổi key hoặc tổ chức lại nhóm câu mà không cần thay mã công khai.

Ví dụ catalog:

```json
{
  "vi": {
    "errors.order.cancel.notAllowed.title": "Không thể hủy đơn hàng",
    "errors.order.cancel.notAllowed.detail": "Đơn hàng đã vượt qua giai đoạn cho phép hủy."
  },
  "en": {
    "errors.order.cancel.notAllowed.title": "Order cannot be cancelled",
    "errors.order.cancel.notAllowed.detail": "The order is beyond the stage where cancellation is allowed."
  }
}
```

Lưu ý: đây là cấu trúc catalog minh họa, **không phải** API response. Client có thể nhận `code` và câu đã dịch mà không hề biết translation key nội bộ. Nếu app chọn **dịch phía client**, có thể ánh xạ `code` vào local resource key riêng của app; đó là một **quyết định kiến trúc**, không phải ràng buộc HTTP.

### Một mã có thể có nhiều câu hợp lệ

`ORDER_NOT_CANCELLABLE` có thể hiển thị:

- Tóm tắt ngắn: “Không thể hủy đơn hàng”.
- Giải thích chi tiết: “Đơn hàng đã bàn giao cho đơn vị vận chuyển”.
- Hướng dẫn: “Bạn có thể yêu cầu trả hàng sau khi nhận, nếu đủ điều kiện”.

Những câu này phục vụ **mục đích hiển thị khác nhau**. Không nên đổi mã chỉ vì muốn đổi giọng điệu hoặc vị trí xuất hiện. Ngược lại, nếu ý nghĩa lỗi thay đổi từ “đã giao” sang “không đủ quyền”, không thể coi đây chỉ là đổi thông điệp.

## 7. Accept-Language: client biểu đạt sở thích ngôn ngữ

`Accept-Language` là request header cho biết **ngôn ngữ nội dung** client ưu tiên khi server có khả năng lựa chọn. Nó **không xác định định dạng dữ liệu**.

Ví dụ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Trong trường hợp này:

- `Accept: application/json` nói về **media type** của response.
- `Accept-Language` thể hiện **ngôn ngữ ưu tiên**, ví dụ tiếng Việt rồi đến tiếng Anh.
- `Content-Type` trong response vẫn có thể là `application/json` hoặc `application/problem+json`.
- Nếu nội dung response dùng tiếng Việt, `Content-Language: vi` hoặc `vi-VN` phù hợp tùy biến thể nội dung thực sự được tạo.

**`Accept-Language` là sở thích, không phải danh tính, quốc tịch hoặc cơ chế phân quyền.** Server không được dựa vào header do client tự gửi để suy ra vai trò, khu vực pháp lý, quyền truy cập hoặc đơn vị tiền tệ một cách thiếu kiểm soát.

### Quality value q

`Accept-Language` có thể có nhiều language range với hệ số ưu tiên:

```http
Accept-Language: vi-VN, vi;q=0.8, en;q=0.6
```

- Không ghi `q` thường tương đương **mức ưu tiên 1**.
- `q=0` biểu thị range đó **không được chấp nhận** theo sở thích.
- Server cần dùng **cách matching và lựa chọn ngôn ngữ có quy tắc**, không tùy tiện split chuỗi theo dấu phẩy rồi chọn phần tử đầu.
- Ngôn ngữ như `vi` và biến thể `vi-VN` có quan hệ nhưng không phải **luôn** đồng nhất; cần chính sách fallback được công bố.

Ví dụ nếu server có `vi` và `en`, client gửi `vi-VN, vi;q=0.8, en;q=0.5`, hệ thống có thể chọn bản dịch `vi` khi `vi-VN` không có, theo fallback đã định nghĩa.

### Nếu client không gửi Accept-Language?

HTTP không quy định một ngôn ngữ mặc định duy nhất cho mọi API. Server phải chọn theo **hợp đồng hoặc cấu hình** của mình, ví dụ mặc định `en`, hoặc theo sở thích người dùng đã xác thực nếu đó là chính sách đã công bố.

Không nên giả định IP Việt Nam luôn đòi tiếng Việt hoặc rằng mọi client đều gửi header. Một job server-to-server có thể không có khái niệm ngôn ngữ người dùng cuối.

## 8. Content-Language: server mô tả ngôn ngữ thực đã sử dụng

`Content-Language` là response header mô tả **ngôn ngữ tự nhiên của representation** được trả về. Nó không cần giống nguyên văn `Accept-Language` nếu server chọn fallback.

Ví dụ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept-Language: fr-CA, en;q=0.5
Accept: application/json
```

Giả sử API chưa hỗ trợ tiếng Pháp và chọn fallback tiếng Anh:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_NOT_CANCELLABLE"
}
```

Header `Content-Language: en` nói rằng **bản dịch thực tế là tiếng Anh**, không phải ngôn ngữ client mong muốn nhất. Nếu server không có thông tin chắc chắn về ngôn ngữ của nội dung hoặc representation không có nội dung tự nhiên cần chỉ rõ, không được giả mạo header chỉ để lấp chỗ trống.

### Trường hợp nội dung pha nhiều ngôn ngữ

Một response có thể chứa cả văn bản dữ liệu người dùng nhập và thông điệp lỗi của server. `Content-Language` không có nghĩa mọi chuỗi trong JSON đều đã được dịch. Ví dụ:

```json
{
  "code": "INVALID_INPUT",
  "title": "Invalid input",
  "fieldErrors": [
    {
      "field": "/profile/displayName",
      "code": "TOO_LONG",
      "message": "Display name must contain no more than 80 characters."
    }
  ],
  "submittedValue": "Hà Nội"
}
```

Chuỗi `"Hà Nội"` là dữ liệu người dùng, không phải thành phần catalog cần dịch. Các định danh như `field`, `code`, `currentState`, SKU, ID hoặc currency code **không được dịch** chỉ vì response có `Content-Language`.

## 9. Thiết kế fallback và chính sách ngôn ngữ có thể dự đoán

Một API cần trả lời ít nhất năm câu hỏi:

1. **Có những ngôn ngữ nào được hỗ trợ?** Ví dụ `vi`, `en`.
2. **Client chọn ngôn ngữ bằng cơ chế nào?** `Accept-Language`, cấu hình người dùng, hay cả hai theo thứ tự ưu tiên?
3. **Nếu không có biến thể vùng cụ thể thì làm gì?** `vi-VN → vi`, `en-AU → en` theo policy.
4. **Nếu ngôn ngữ không được hỗ trợ thì làm gì?** Chọn ngôn ngữ mặc định được công bố.
5. **Nếu thiếu một khóa bản dịch thì làm gì?** Dùng bản ngôn ngữ gốc/fallback, đồng thời phát cảnh báo nội bộ; không đổi mã lỗi.

Một sơ đồ lựa chọn ví dụ:

```mermaid
flowchart TD
    A["Request có Accept-Language?"] --> B{"Có lựa chọn ngôn ngữ<br/>được chấp nhận và hỗ trợ?"}
    B -->|Có| C["Chọn locale có quy tắc<br/>và bản dịch tương ứng"]
    B -->|Không| D["Theo chính sách fallback<br/>ví dụ en"]
    C --> E{"Đủ khóa title/detail?"}
    D --> E
    E -->|Có| F["Tạo thông điệp đã dịch"]
    E -->|Không| G["Dùng chuỗi fallback đã kiểm duyệt<br/>và ghi lỗi catalog"]
    F --> H["Giữ nguyên status/type/code<br/>trả Content-Language thực"]
    G --> H
```

**Sơ đồ là policy minh họa**, không phải thuật toán bắt buộc của `Accept-Language`. Trong môi trường thực tế có thể cần parsing language range, quality values, wildcard, matching theo thư viện chuẩn và quy tắc riêng của sản phẩm.

### Bản dịch thiếu không được làm API chuyển sang lỗi khác

Nếu catalog tiếng Việt chưa có khóa `errors.order.cancel.notAllowed.detail`, server **không nên** biến `ORDER_NOT_CANCELLABLE` thành `INTERNAL_ERROR` chỉ vì thiếu bản dịch. Thay vào đó:

- Giữ **status, type, code** của lỗi gốc.
- Dùng bản dịch fallback đã chấp thuận.
- Ghi metric như `missing_translation{locale="vi", code="ORDER_NOT_CANCELLABLE"}` ở nội bộ, cẩn thận cardinality.
- Sửa catalog trong quy trình phát hành localization.

Trường hợp catalog không hoạt động do sự cố nghiêm trọng có thể cần một thông báo chung an toàn, nhưng **không được rò rỉ lỗi nội bộ hoặc đổi định danh nghiệp vụ một cách tùy tiện**.

### Sở thích ngôn ngữ và lỗi xác thực

Với endpoint cần xác thực, thông báo 401/403 vẫn phải tuân thủ chính sách an toàn. Một phản hồi tiếng Việt không được tiết lộ “tài khoản email này tồn tại nhưng chưa kích hoạt” nếu hệ thống tiếng Anh chủ động dùng thông điệp chung để tránh account enumeration. **Mọi bản dịch phải bảo toàn mức thông tin được phép công bố**, không chỉ bảo toàn sắc thái câu.

## 10. Hai chiến lược bản địa hóa: server dịch hay client dịch?

Có nhiều mô hình hợp lệ, tùy consumer và sản phẩm.

| Kiến trúc | Server trả gì? | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| **Server-side localization** | Code ổn định + `title`/`detail` đã dịch | Consumer đơn giản, tập trung bản dịch | Phải xử lý locale, cache, chuẩn hóa thông điệp |
| **Client-side localization** | Code + structured data; client chọn câu trong app | UI nhất quán và cá nhân hóa; điều khiển ngôn ngữ ngay trong app | Mỗi client cần catalog và phải xử lý mã mới |
| **Hybrid** | Code + message server + field data; client có thể chọn bản dịch riêng | Linh hoạt cho web/mobile/server-to-server | Cần quy tắc nguồn hiển thị và fallback tránh mâu thuẫn |

### Khi server dịch

```json
{
  "code": "ORDER_NOT_CANCELLABLE",
  "title": "Không thể hủy đơn hàng",
  "detail": "Đơn hàng đã bàn giao cho đơn vị vận chuyển."
}
```

Server sở hữu catalog và có thể thay câu chữ mà không đổi code. Một hệ thống đối tác thường cần thêm **Content-Language** để biết câu đã dịch sang ngôn ngữ nào, nhưng quyết định xử lý vẫn phải dựa trên code.

### Khi client dịch

```json
{
  "code": "ORDER_NOT_CANCELLABLE",
  "currentState": "shipped",
  "requestId": "req_7f91"
}
```

Client ánh xạ code vào catalog của mình để hiển thị. Tuy nhiên nếu API tuyên bố luôn trả `application/problem+json`, cần thiết kế response theo các thành viên bắt buộc/được khuyến nghị của Problem Details và khai báo nội dung có ý nghĩa. Một server có thể trả `type`/`title` mặc định an toàn cùng `code`, và client vẫn tự dịch từ code.

### Cách chọn theo môi trường tích hợp

- **Ứng dụng web/mobile có nhiều ngôn ngữ, copywriting phức tạp:** thường thuận lợi khi client chịu trách nhiệm trải nghiệm hiển thị.
- **Ứng dụng partner hoặc tự động hóa:** machine code và structured metadata là ưu tiên; human text giúp vận hành nhưng không nên bắt buộc cho logic.
- **Thông báo gửi trực tiếp từ server (email, SMS, trang lỗi):** server thường phải dịch theo ngôn ngữ của người nhận được xác minh.
- **Hệ thống nhiều nhóm tự quản:** hybrid hữu ích nhưng cần một **taxonomy mã lỗi chung** và quy tắc quản trị chặt.

Không nhất thiết chọn cùng một chiến lược cho mọi response. Nhưng **đường đi chính thức để machine client nhận diện lỗi phải nhất quán**.

## 11. Lỗi validation theo trường: giữ field code và path ổn định

Validation là nơi thông điệp thường chứa nhiều thông tin cụ thể. Ví dụ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/problem+json
Accept-Language: vi
```

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/input-invalid",
  "title": "Dữ liệu đầu vào không hợp lệ",
  "status": 422,
  "code": "INVALID_INPUT",
  "fieldErrors": [
    {
      "field": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0.",
      "params": {"minimumExclusive": 0}
    },
    {
      "field": "/shippingAddress/postalCode",
      "code": "INVALID_FORMAT",
      "message": "Mã bưu chính không đúng định dạng."
    }
  ]
}
```

Trong ví dụ:

- `fieldErrors` là **mảng extension do API này tự định nghĩa**, không phải trường chuẩn của RFC 9457.
- `field` dùng đường dẫn theo **cú pháp JSON Pointer** tới vị trí dữ liệu có vấn đề.
- `code` ở mức lỗi tổng `INVALID_INPUT` cho biết **nhóm lỗi**.
- `fieldErrors[i].code` cho biết **loại vi phạm cụ thể** (`MUST_BE_POSITIVE`, `INVALID_FORMAT`).
- `message` có thể dịch; `field`, `code`, `minimumExclusive` là dữ liệu máy **không dịch**.
- `params` cung cấp giá trị có cấu trúc để client có thể tạo thông điệp theo locale của mình.

### Tránh dùng câu tiếng Việt để xác định field lỗi

Không nên yêu cầu client phân tích:

> “Trường số lượng sản phẩm số 1 phải lớn hơn 0”

để tìm index hoặc kiểu lỗi. Câu hiển thị có thể đổi thành tiếng Anh, hoặc chuyển cách đánh số “số 1” thành “mặt hàng đầu tiên”.

Thay vào đó, client dựa trên:

```json
{
  "field": "/items/0/quantity",
  "code": "MUST_BE_POSITIVE",
  "params": {"minimumExclusive": 0}
}
```

Đường dẫn vẫn phụ thuộc vào **schema request công khai**; nếu đổi `items` thành `lines`, phải đánh giá tương thích. Nếu danh sách có thể bị reorder hoặc client cần chỉ đúng dòng theo ID, cân nhắc thêm `itemId` hoặc `lineId` có ý nghĩa nghiệp vụ, thay vì chỉ dùng index.

### Trường chứa dấu đặc biệt

Nếu dùng JSON Pointer, tên thuộc tính có dấu `/` hoặc `~` cần escape theo quy tắc:

```text
/metadata/a~1b   -> khóa "a/b"
/metadata/x~0y   -> khóa "x~y"
```

Server cần định nghĩa chính xác ý nghĩa `field`, tránh gửi đường dẫn nội bộ database không tương ứng với request của consumer.

## 12. Thông điệp có tham số: dịch cấu trúc, không nối chuỗi tùy tiện

Một mã `QUANTITY_LIMIT_EXCEEDED` có thể cần hiển thị số lượng tối đa cho phép. Không nên tạo mã khác cho từng con số như `QUANTITY_LIMIT_EXCEEDED_20`.

Dữ liệu có cấu trúc:

```json
{
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "field": "/items/0/quantity",
  "params": {
    "maximum": 20,
    "requested": 35
  },
  "message": "Số lượng tối đa cho phép là 20."
}
```

Khi dịch sang tiếng Anh:

```json
{
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "field": "/items/0/quantity",
  "params": {
    "maximum": 20,
    "requested": 35
  },
  "message": "The maximum allowed quantity is 20."
}
```

**`code`, `field` và `params` phải giữ nguyên ý nghĩa**, chỉ `message` đổi ngôn ngữ. Một app có thể render thông điệp của mình từ `code` + `params`. Trường `params` cần giới hạn giá trị/kích thước và đặt tên rõ để không phát sinh dữ liệu tùy ý từ client.

### Pluralization và định dạng theo locale

Đừng ghép câu bằng những đoạn cố định kiểu:

```typescript
const message = count + " lỗi được tìm thấy";
```

Trong tiếng Anh, tiếng Ả Rập hay nhiều ngôn ngữ khác, dạng số ít/số nhiều có thể khác. Với thông điệp hiển thị, nên dùng hệ thống localization hỗ trợ **plural rules**, **placeholder có tên**, định dạng số/ngày/tiền theo locale và khả năng đổi trật tự thành phần câu. Có thể sử dụng giải pháp dựa trên ICU MessageFormat hoặc nền tảng i18n tương đương, theo tiêu chuẩn và thư viện của tổ chức.

Ví dụ mô hình tham số:

```json
{
  "code": "VALIDATION_ERROR_COUNT",
  "params": {"count": 3}
}
```

Không nhúng cả ba lỗi thành một chuỗi khó parse. Nên gửi `fieldErrors` riêng để client có thể hiển thị theo trường, nhóm, trọng tâm bàn phím và hỗ trợ trợ năng.

### Tham số định dạng không phải ngữ nghĩa nghiệp vụ

Số tiền `250000` và `currency: "VND"` là dữ liệu máy. Cách hiển thị “250.000 ₫” hoặc “₫250,000” thay đổi theo locale/đối tượng, nhưng **không làm thay đổi giá trị và loại tiền**. Mã lỗi `AMOUNT_EXCEEDS_LIMIT` vẫn là một mã.

Tương tự, timestamp nên được trao đổi theo định dạng máy có vùng giờ rõ ràng, còn cách hiển thị ngày giờ cho người dùng được quyết định bởi locale và ngữ cảnh, không phải bằng cách dịch tên field hay giá trị trạng thái.

## 13. Ngôn ngữ không được điều khiển retry hoặc quy trình nghiệp vụ

Đây là ranh giới rất quan trọng trong API tích hợp.

**Sai:** client quét thông điệp và tự retry nếu có cụm “please try again”.

**Đúng:** client kết hợp **HTTP status**, **mã lỗi**, **header chỉ dẫn** và **tính an toàn/idempotency** của request.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Content-Language: vi
Retry-After: 30

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Đã vượt giới hạn yêu cầu",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Vui lòng thử lại sau."
}
```

Client cần dựa vào `429` và `Retry-After: 30` theo quy tắc HTTP, không tìm số giây trong câu `detail`. `Retry-After` có thể là số giây hoặc HTTP-date; client phải parse đúng và có backoff/giới hạn riêng.

Một phản hồi tiếng Anh có thể nói “Please try again later” nhưng hành vi máy **không được khác**.

### Bảng phân biệt hành động theo lỗi

| Status / code | Có thể làm gì? | Lưu ý |
|---|---|---|
| `400 / INVALID_INPUT` | Yêu cầu sửa payload | Không retry nguyên request vô hạn |
| `401` | Chạy cơ chế xác thực phù hợp | Không dựa vào câu “token expired”; theo auth contract |
| `403 / ACCESS_DENIED` | Dừng hoặc yêu cầu quyền hợp lệ | Không đổi sang retry chỉ vì dịch “thử lại” |
| `409 / ORDER_NOT_CANCELLABLE` | Đề xuất quy trình khác nếu có | Không tự chuyển sang DELETE đơn |
| `412 / STALE_RESOURCE` | GET lại rồi quyết định cập nhật | Không phát lại patch cũ mù quáng |
| `429 / RATE_LIMITED` | Backoff, tôn trọng Retry-After | Tránh retry storm |
| `503 / DEPENDENCY_TEMPORARILY_UNAVAILABLE` | Retry có điều kiện | Cần idempotency/đối soát nếu là POST/PATCH |

**Không có mã lỗi hay bản dịch nào tự bảo đảm retry là an toàn**. Một POST tạo thanh toán có thể đã commit trước khi response mất. Client cần idempotency key, truy vấn trạng thái hoặc cơ chế đối soát trước khi gửi lại.

## 14. Bảo mật: dịch thông báo nhưng không dịch mức độ tiết lộ

Bản địa hóa lỗi không đơn thuần là dịch sát nghĩa. Mọi ngôn ngữ phải tuân thủ **cùng chính sách bảo mật**.

### Không tiết lộ dữ liệu nhạy cảm qua detail

**Không nên:**

```json
{
  "code": "AUTHENTICATION_FAILED",
  "detail": "Password 'hunter2' for user alice@example.test is incorrect"
}
```

Một thông điệp như vậy có thể rò rỉ bí mật vào log, analytics, crash report và màn hình. Một phản hồi an toàn hơn:

```json
{
  "type": "https://api.example.test/problems/authentication-failed",
  "title": "Authentication failed",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "The provided credentials could not be verified."
}
```

Khi dùng HTTP authentication scheme, response `401` phải đáp ứng yêu cầu về `WWW-Authenticate` phù hợp; body Problem Details không thay thế giao thức xác thực. Cách xử lý chi tiết tùy scheme và chính sách API.

### Account enumeration và thông điệp phân biệt

Nếu một ngôn ngữ nói “Tài khoản không tồn tại” còn ngôn ngữ khác nói “Mật khẩu sai”, hai bản dịch có thể lộ **lượng thông tin khác nhau** và làm phát sinh account enumeration. Nên thiết kế **một lớp ý nghĩa public chung**, dùng thông điệp đủ tổng quát trong tất cả locale nếu cần bảo mật.

### Không phản chiếu input không kiểm soát

Không được nhúng nguyên văn dữ liệu do client cung cấp vào HTML/UI như chuỗi an toàn. Ví dụ detail:

```text
Invalid value: <script>alert(1)</script>
```

Khi render trong trình duyệt, client phải xử lý thông điệp như **văn bản không đáng tin cậy**, escape/sanitize đúng ngữ cảnh và không dùng HTML injection. Server cũng nên giới hạn chiều dài và che dữ liệu nhạy cảm khi dựng message từ input.

### Lỗi nội bộ không phải câu cho người dùng

Thông điệp exception của DB, URL nội bộ, stack trace, tên host, SQL hoặc token không nên xuất hiện trong `detail` công khai, dù đã dịch. Trả mã ổn định và câu an toàn; dùng `requestId`/trace ID để đội vận hành truy nguyên log nội bộ có phân quyền.

## 15. Log, metrics và hỗ trợ vận hành xuyên ngôn ngữ

Một hệ thống nhiều ngôn ngữ sẽ gặp vấn đề lớn nếu tổng hợp sự cố theo **chuỗi message**.

Ví dụ ba câu:

- “Không thể hủy đơn hàng.”
- “Order cannot be cancelled.”
- “Impossible d'annuler la commande.”

Nếu mỗi câu được tính là một lỗi khác nhau, dashboard sẽ chia nhỏ một vấn đề chung. Nên ghi và đếm theo **machine fields ổn định**.

Một event vận hành minh họa:

```json
{
  "timestamp": "2026-11-27T08:45:00Z",
  "service": "order-api",
  "route": "POST /v1/orders/{orderId}/cancel",
  "httpStatus": 409,
  "errorCode": "ORDER_NOT_CANCELLABLE",
  "problemType": "https://api.example.test/problems/order-not-cancellable",
  "requestId": "req_7f91",
  "traceId": "8bc1a0d4c09e48d1a234a62f95a2a03c",
  "locale": "vi-VN"
}
```

Các trường trong log không phải chuẩn chung. Đặc biệt:

- Metric nên dùng nhãn có **cardinality thấp** như `errorCode`, `route template`, `httpStatus`.
- **Không dùng `detail`, raw URL có ID, user input hoặc requestId** làm metric label gây cardinality lớn và nguy cơ dữ liệu nhạy cảm.
- `requestId`/`traceId` dùng để truy vết trong hệ thống log có phân quyền; không phải định danh lỗi nghiệp vụ.
- Có thể đo tỷ lệ lỗi theo locale **khi cần chẩn đoán i18n**, nhưng không suy ra lỗi chỉ phát sinh ở người dùng một quốc gia nếu locale là lựa chọn ứng dụng.
- Tránh ghi toàn bộ `Accept-Language` của người dùng khi không cần vì header có thể hé lộ sở thích ngôn ngữ và tăng lượng dữ liệu cá nhân được thu thập.

### Chất lượng bản dịch cũng có thể đo được

Các metric hoặc kiểm thử build có thể phát hiện:

- Thiếu key của một mã lỗi ở locale đã công bố.
- Placeholder `maximum` hoặc `count` không xuất hiện/không khớp.
- Bản dịch dài vượt giới hạn UI.
- Dấu câu, Unicode hoặc ngữ pháp không phù hợp.
- Bản dịch của 401/403 lộ thêm thông tin so với bản gốc.

Đây là **chất lượng nội dung**, không phải lý do để đổi `code`.

## 16. Vary, cache và ranh giới thương lượng ngôn ngữ

Nếu cùng một URI có thể trả các representation khác nhau theo `Accept-Language` và response đó **được cache**, cache cần biết rằng header này ảnh hưởng đến representation.

Ví dụ với tài liệu lỗi công khai có thể cache, nếu thực sự chọn ngôn ngữ từ request:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=300

{"code":"HELP_EXAMPLE","message":"Ví dụ bằng tiếng Việt"}
```

`Vary: Accept-Language` giúp cache phân biệt các lựa chọn request thích hợp; không coi response tiếng Việt là phù hợp với mọi request tiếng Anh.

Tuy nhiên, **đa số phản hồi lỗi nghiệp vụ có dữ liệu cá nhân hoặc liên quan quyền** không nên được public cache chỉ vì có `Vary`. Với các lỗi có dữ liệu order/user, `Cache-Control: no-store` thường là lựa chọn an toàn trong ví dụ này. `Vary` không thay thế chính sách bảo mật cache hay phân quyền.

### Các chiều thương lượng độc lập

| Header | Vai trò |
|---|---|
| `Accept` (request) | Client mong muốn media type nào, ví dụ `application/problem+json` |
| `Accept-Language` (request) | Client ưu tiên ngôn ngữ nội dung nào |
| `Content-Type` (response) | Body thực là định dạng gì |
| `Content-Language` (response) | Nội dung thực được dùng ngôn ngữ nào |
| `Vary` (response) | Request header nào ảnh hưởng lựa chọn representation và cache key |

Một response `Content-Type: application/problem+json` vẫn là JSON dù `Content-Language: vi`. Các trường máy như `code`, `type`, `status` và `field` không thay đổi theo language negotiation.

Với `Accept` không hỗ trợ định dạng lỗi, server cần có chính sách trả lỗi có thể dự đoán; đừng giả định mọi client đều hiểu Problem Details JSON nếu client chỉ nhận XML. Có thể tài liệu hóa rằng **error responses được biểu diễn bằng `application/problem+json`** và client cần hỗ trợ, hoặc hỗ trợ những biểu diễn lỗi khác có cùng mã máy ổn định.

## 17. Phiên bản hợp đồng: đổi câu chữ khác với đổi nghĩa mã lỗi

Quy định mức độ tương thích trước khi phát hành:

| Thay đổi | Thường ảnh hưởng logic client? | Gợi ý xử lý |
|---|---|---|
| Sửa lỗi chính tả `detail` tiếng Việt | **Không**, nếu client đúng hợp đồng | Có thể cập nhật bản dịch |
| Đổi cách diễn đạt `title` tiếng Anh | Không với client không parse chuỗi | Kiểm tra UI/test snapshot |
| Thêm ngôn ngữ mới | Thường không | Thêm catalog, test fallback |
| Thêm trường `requestId` tùy chọn | Thường không nếu consumer chấp nhận extension | Công bố field, tránh phá schema cũ |
| Thêm mã lỗi mới | Có thể với client chỉ xử lý danh sách cố định | Dự liệu unknown code và fallback |
| Đổi mã `ORDER_NOT_CANCELLABLE` thành mã khác | **Có** | Cần migration/deprecation/versioning |
| Giữ mã cũ nhưng đổi nghĩa nghiệp vụ | **Có**, nguy hiểm | Tránh tái sử dụng; tạo mã/type mới khi cần |
| Đổi `409` sang `200` với lỗi trong body | **Có**, phá HTTP semantics | Tránh; cân nhắc thay đổi hợp đồng có version |
| Đổi cấu trúc `fieldErrors` hoặc đường dẫn field | Có | Đánh giá client form/SDK, version/migration |
| Đổi status tương ứng với một mã do policy mới | Có thể | Công bố và thử nghiệm consumer |
| Đổi `type` URI công khai | Có thể | Duy trì redirect/tài liệu và migration nếu cần |

### Client cần xử lý mã chưa biết

Không thể giả định client nào cũng cập nhật ngay khi API bổ sung mã lỗi. Một client tốt:

```typescript
function renderApiError(p: ApiProblem) {
  const messageByCode: Record<string, string> = {
    ORDER_NOT_CANCELLABLE: "Không thể hủy đơn hàng.",
    STALE_RESOURCE: "Dữ liệu đã thay đổi. Vui lòng tải lại."
  };

  return (p.code && messageByCode[p.code])
    ?? p.detail
    ?? "Đã xảy ra lỗi. Vui lòng thử lại hoặc liên hệ hỗ trợ.";
}
```

Ví dụ này chỉ mô tả fallback hiển thị trong một app tiếng Việt. Trong thực tế, **không nên hiển thị `detail` không được kiểm soát** nếu server không thuộc nguồn tin cậy hoặc nội dung có thể nhạy cảm; kiểm tra nội dung và render như text. Logic hành động cần tách khỏi logic chọn câu hiển thị. Với mã chưa biết, client thường nên dùng hành vi an toàn theo HTTP status thay vì thử hành động nghiệp vụ đoán mò.

## 18. Ví dụ triển khai: tách catalog, mã và response

Pseudocode TypeScript minh họa một lớp mapping; không phụ thuộc framework:

```typescript
type PublicErrorCode =
  | "ORDER_NOT_CANCELLABLE"
  | "STALE_RESOURCE"
  | "INVALID_INPUT";

type ErrorDefinition = {
  status: number;
  problemType: string;
  titleKey: string;
  detailKey: string;
};

const ERROR_DEFINITIONS: Record<PublicErrorCode, ErrorDefinition> = {
  ORDER_NOT_CANCELLABLE: {
    status: 409,
    problemType: "https://api.example.test/problems/order-not-cancellable",
    titleKey: "errors.order.cancel.title",
    detailKey: "errors.order.cancel.detail"
  },
  STALE_RESOURCE: {
    status: 412,
    problemType: "https://api.example.test/problems/stale-resource",
    titleKey: "errors.stale.title",
    detailKey: "errors.stale.detail"
  },
  INVALID_INPUT: {
    status: 422,
    problemType: "https://api.example.test/problems/invalid-input",
    titleKey: "errors.invalidInput.title",
    detailKey: "errors.invalidInput.detail"
  }
};

// Pseudocode: resolveLocale phải dùng bộ xử lý language range/q
// và chính sách locale/fallback đáng tin cậy của ứng dụng.
function makeProblem(
  code: PublicErrorCode,
  acceptLanguage: string | undefined,
  requestId: string
) {
  const definition = ERROR_DEFINITIONS[code];
  const locale = resolveLocale(acceptLanguage, ["vi", "en"], "en");
  const title = translate(definition.titleKey, locale);
  const detail = translate(definition.detailKey, locale);

  return {
    httpStatus: definition.status,
    headers: {
      "Content-Type": "application/problem+json",
      "Content-Language": locale,
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    },
    body: {
      type: definition.problemType,
      title,
      status: definition.status,
      detail,
      code,
      requestId
    }
  };
}
```

Những hàm `resolveLocale` và `translate` ở đây là **stub khái niệm**, không phải hàm có sẵn. Khi triển khai:

- Sử dụng bộ parser/matcher ngôn ngữ phù hợp, xét `q`, wildcard, danh sách hỗ trợ và fallback.
- Kiểm tra catalog tại build/deploy, không ném exception ra response công khai khi thiếu key.
- Chỉ chọn **mã nằm trong danh mục công khai**; exception kỹ thuật chưa được xử lý phải map sang lỗi chung an toàn.
- Không cho locale thay đổi `status`, `problemType` hoặc `code`.
- Nếu response chứa dữ liệu theo lần lỗi, bổ sung field có schema rõ và chính sách che thông tin.
- Giữ quyền xử lý retry/auth dựa vào status và header, không dựa vào `title`/`detail`.

### Biểu đồ luồng thông điệp lỗi

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Domain service
    participant L as Localization catalog
    C->>A: Request + Accept-Language: vi-VN
    A->>D: Thực thi thao tác và kiểm tra quy tắc
    D-->>A: Domain error: ORDER_NOT_CANCELLABLE
    A->>A: Map code -> 409 + stable type
    A->>L: Lấy title/detail theo locale và fallback
    L-->>A: Chuỗi tiếng Việt đã kiểm duyệt
    A-->>C: 409 Problem Details<br/>code ổn định, text tiếng Việt
    Note over C: Logic dựa code/status<br/>UI hiển thị title/detail
```

Đường dịch chỉ ảnh hưởng **representation**, không ảnh hưởng điều kiện phát sinh lỗi ở domain service. Nếu thay locale thành `en`, server vẫn phải đưa ra cùng quyết định nghiệp vụ.

## 19. OpenAPI: công bố mã ổn định và trường bản địa hóa

Một mô tả OpenAPI rút gọn có thể đặt Problem Details cùng extension như sau:

```yaml
components:
  schemas:
    ApiProblem:
      type: object
      description: >
        Problem response. Codes and type URIs are stable identifiers
        and MUST NOT be translated. Title/detail may be localized.
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
          description: Stable public problem-type identifier
        title:
          type: string
          description: Localized human-readable summary
        status:
          type: integer
          description: HTTP status of the original error response
        detail:
          type: string
          description: Localized human-readable occurrence detail
        instance:
          type: string
          format: uri-reference
        code:
          type: string
          description: Stable machine-readable application error code
          example: ORDER_NOT_CANCELLABLE
        requestId:
          type: string
          description: Diagnostic reference; not an error type
    FieldError:
      type: object
      required: [field, code]
      properties:
        field:
          type: string
          description: JSON Pointer into the request document
        code:
          type: string
          description: Stable per-field validation error code
        message:
          type: string
          description: Optional localized presentation text
        params:
          type: object
          additionalProperties: true
paths:
  /v1/orders/{orderId}/cancel:
    post:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: Accept-Language
          in: header
          schema:
            type: string
      responses:
        '409':
          description: Order cannot be cancelled in its current state
          headers:
            Content-Language:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
```

Đây là **khung minh họa**, không phải toàn bộ OpenAPI production: một contract hoàn chỉnh cần request body, authentication, các response khác, cấu trúc `fieldErrors`, cách chọn locale, fallback, bảng mã và tài liệu tương thích. `format: uri-reference` chỉ có giá trị khi toolchain/schema hỗ trợ kiểm tra format này như mong đợi; không được coi schema đơn lẻ là đủ bảo đảm ý nghĩa.

### Viết phần mô tả mã lỗi như một hợp đồng hành vi

Với từng mã công khai, nên có một mục:

```text
Code: ORDER_NOT_CANCELLABLE
Problem type: https://api.example.test/problems/order-not-cancellable
HTTP status: 409
Meaning: An order cannot be cancelled through this operation
         in its current lifecycle state.
When: The server rejects a cancel action due to order state.
Client action: Do not blindly retry; refresh order state and
               show alternatives if available.
Localized text: vi, en (server chooses fallback per policy).
Stable extensions: currentState, requestId.
```

Nội dung mục được viết bằng ngôn ngữ nào cũng được, miễn **định danh và nghĩa công khai không bị thay đổi** khi dịch tài liệu.

## 20. Kiểm thử bản địa hóa và hợp đồng lỗi

Một API có nhiều ngôn ngữ cần kiểm thử **hai chiều**: tính đúng của bản dịch và tính bất biến của hành vi máy.

### Ma trận test đề xuất

| Tình huống | Kỳ vọng |
|---|---|
| Cùng lỗi với `Accept-Language: vi` và `en` | Cùng HTTP status, `type`, `code` và machine extensions; text dịch đúng |
| Đổi câu `detail` tiếng Việt | Client vẫn chọn đúng hành động theo `code` |
| `Accept-Language` trống | Chọn default được công bố |
| Locale không hỗ trợ, ví dụ `fr-CA` | Fallback nhất quán; `Content-Language` mô tả bản thực trả |
| `q=0` và nhiều language range | Parser/matcher tôn trọng mức chấp nhận theo policy |
| Thiếu một key catalog | Không biến lỗi nghiệp vụ thành lỗi khác; dùng fallback và ghi metric |
| Lỗi field ở nhiều ngôn ngữ | `field`, `code`, `params` giữ nguyên; `message` dịch |
| Giá trị Unicode dài hoặc ký tự đặc biệt | JSON UTF-8 hợp lệ, UI render an toàn, không lỗi cắt chuỗi |
| Text chứa ký tự HTML/script từ input | Không gây XSS; không lộ dữ liệu nhạy cảm |
| `401`/`403` ở mọi locale | Cùng giới hạn thông tin bảo mật và các header bắt buộc |
| Lỗi retry `429`/`503` | Client dựa vào status/header, không dựa vào chữ “thử lại” |
| Mã lỗi chưa biết | Client dùng fallback an toàn, không crash |
| Problem type/`code` bị đổi vô ý | Contract test phát hiện breaking change |
| Cache public có variant locale | `Vary` và cache policy ngăn trả nhầm ngôn ngữ |
| Lỗi có orderId/userId | Không public cache hoặc lộ dữ liệu giữa người dùng |
| Dịch vụ ngoài trả exception kỹ thuật | API map thành mã công khai an toàn, không truyền nguyên stack trace |

### Property-based test: bất biến qua locale

Nếu một nghiệp vụ có kết quả lỗi cố định, nên kiểm tra bất biến kiểu:

```typescript
for (const locale of ["vi", "vi-VN", "en", "en-US"]) {
  const response = await cancelShippedOrder({
    orderId: "ord_2048",
    acceptLanguage: locale
  });

  assert(response.status === 409);
  assert(response.body.code === "ORDER_NOT_CANCELLABLE");
  assert(
    response.body.type ===
      "https://api.example.test/problems/order-not-cancellable"
  );
  assert(response.body.currentState === "shipped");
  // title/detail có thể khác theo bản dịch và fallback.
  // Xác minh Content-Language theo locale THỰC được chọn.
}
```

Đây là test giả mã; mỗi request có thể có `requestId` khác nhau, nên **không so nguyên response body bằng nhau**. Nếu server chọn fallback `vi-VN → vi`, test cũng không nên ép Content-Language luôn bằng chính header client gửi.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng message làm điều kiện `if` | Đổi bản dịch làm hỏng logic | Dùng mã/type ổn định |
| Dịch cả `code` sang `DON_HANG...` | Client đa ngôn ngữ phải xử lý nhiều mã cho cùng lỗi | Không dịch machine identifiers |
| Dùng `title` làm định danh lỗi | Không phù hợp với Problem Details localization | Sử dụng `type` hoặc extension `code` |
| Chỉ trả `500` kèm message tiếng Việt cho mọi lỗi | Client không phân biệt validation, auth, conflict, server | Dùng HTTP status và taxonomy lỗi đúng |
| Cùng một `code` nhưng mỗi locale map sang status khác | Hành vi retry và SDK sai | Status/mã độc lập bản dịch |
| Thay mã lỗi chỉ vì đổi copywriting | Breaking change vô nghĩa | Tách public code và translation key |
| Tạo code chứa số lượng/ID động | Bùng nổ mã lỗi và telemetry | Đưa dữ liệu vào structured params |
| Chỉ trả câu validation không có path/code | Client phải parse ngôn ngữ | `fieldErrors` có field/code/params |
| Gửi Accept-Language rồi luôn khai Content-Language bằng header gốc | Header sai khi fallback | Trả ngôn ngữ thực được chọn |
| Dùng IP quốc gia để quyết định quyền/tiền tệ qua locale | Sai nghiệp vụ, rủi ro bảo mật | Tách locale với auth, tax, business policy |
| Public cache lỗi chứa user/order data vì đã có Vary | Rò rỉ thông tin | Cache-Control và auth policy đúng |
| Log/metric theo detail đã dịch | Dashboard bị chia theo ngôn ngữ và lộ dữ liệu | Đếm theo status/type/code và route template |
| Không có fallback khi mã mới xuất hiện | Client cũ crash | Default branch an toàn |
| Bản dịch 401/403 lộ nhiều hơn bản gốc | Account enumeration | Kiểm duyệt cùng mức tiết lộ trên mọi locale |
| Chuyển nguyên exception từ dịch vụ ngoài tới user | Lộ host, query, token, stack | Mapping public errors, correlation ID nội bộ |

## 22. Bài tập tình huống

Giả sử API đơn hàng dùng Problem Details, hỗ trợ tiếng Việt và tiếng Anh; các mã public `ORDER_NOT_CANCELLABLE`, `INVALID_INPUT`, `STALE_RESOURCE`, `RATE_LIMITED` có ý nghĩa như những mục trước.

**Câu 1.** Một client viết `if (error.detail === "Không thể hủy đơn hàng")` để quyết định mở quy trình trả hàng. Khi bản dịch đổi sang “Đơn hàng này không được phép hủy”, điều gì sai? Nên sửa thế nào?

**Câu 2.** Hai response có cùng `status: 409`, `type` và `code`, nhưng `title` tiếng Việt và tiếng Anh khác nhau. Chúng có phải hai loại lỗi khác nhau không?

**Câu 3.** Khi server dịch thông báo sang tiếng Việt, `code: "STALE_RESOURCE"` có nên đổi thành `"DU_LIEU_CU"` không? Vì sao?

**Câu 4.** Client gửi `Accept-Language: fr-CA, en;q=0.5`, API không hỗ trợ tiếng Pháp nhưng hỗ trợ tiếng Anh. Nếu chính sách fallback chọn tiếng Anh, response nên mô tả ngôn ngữ gì?

**Câu 5.** Một form gửi `quantity = -1`. API trả chuỗi “Số lượng phải lớn hơn 0” nhưng không có field code/path. Có thể cải thiện contract ra sao?

**Câu 6.** Client nhận `429`, `Retry-After: 30`, body tiếng Việt nói “Vui lòng thử lại sau”. Client nên lấy thời gian đợi từ đâu?

**Câu 7.** Team thay `ORDER_NOT_CANCELLABLE` thành `CANNOT_CANCEL_ORDER` để thống nhất phong cách đặt tên, nhưng giữ nguyên thông điệp. Đây có phải chỉ là đổi câu chữ không?

**Câu 8.** Một tài khoản không tồn tại, ứng dụng tiếng Anh trả “Invalid credentials”, nhưng ứng dụng tiếng Việt trả “Không tìm thấy email này”. Rủi ro là gì?

**Câu 9.** API cần truyền giới hạn số lượng tối đa 20. Tốt hơn là mã `QUANTITY_LIMIT_EXCEEDED_20` hay `QUANTITY_LIMIT_EXCEEDED` kèm `params.maximum = 20`?

**Câu 10.** Response `Content-Type: application/problem+json` và `Content-Language: vi`. Client có phải dịch `code` và `currentState` sang tiếng Việt không?

**Câu 11.** Dashboard đếm số lỗi bằng chuỗi `detail`. Khi triển khai 5 locale, số lượng loại lỗi hiển thị tăng gấp 5 dù chỉ một điều kiện nghiệp vụ. Nên chỉnh telemetry thế nào?

**Câu 12.** Client cũ nhận một error code mới mà nó chưa biết, nhưng `status = 409`. Hành vi fallback nào an toàn hơn: crash, đoán từ detail, hay dùng cách xử lý tổng quát theo status và hiển thị câu hợp lệ?

### Đáp án gợi ý

1. Sai vì **logic phụ thuộc câu có thể dịch**. So khớp `code === "ORDER_NOT_CANCELLABLE"` hoặc problem `type` ổn định; UI hiển thị bản dịch riêng.
2. **Không.** Đó là cùng loại lỗi, chỉ khác representation theo ngôn ngữ; requestId/instance cụ thể có thể khác cho từng lần.
3. **Không.** `STALE_RESOURCE` là định danh máy trong hợp đồng; bản dịch chỉ áp dụng title/detail và các nhãn người dùng nhìn thấy.
4. `Content-Language: en` (hoặc biến thể tiếng Anh thực tạo), **không** giả mạo `fr-CA`. Chính sách fallback phải được tài liệu hóa.
5. Trả `INVALID_INPUT` cùng `fieldErrors`, mỗi entry có `field: "/quantity"`, `code: "MUST_BE_POSITIVE"`, `params.minimumExclusive: 0` và thông điệp tùy locale.
6. Dựa vào **`Retry-After`** cùng retry policy/backoff/idempotency, không parse câu “thử lại sau”.
7. **Không.** Đó là **breaking change của public error code**; cần duy trì mã cũ, hỗ trợ chuyển tiếp hoặc versioning và cập nhật client.
8. **Account enumeration/information disclosure**: bản dịch tiếng Việt tiết lộ email tồn tại hay không. Các locale phải cùng mức thông tin an toàn.
9. `QUANTITY_LIMIT_EXCEEDED` + `params.maximum = 20`: giữ mã ổn định, tham số hóa dữ liệu và render theo locale.
10. **Không.** `code` và `currentState` là machine values; Content-Language chỉ mô tả ngôn ngữ nội dung tự nhiên của response.
11. Đếm theo **`errorCode`/`type`, HTTP status và route template**; locale là chiều phân tích bổ sung khi cần, không đưa detail làm nhãn metric.
12. **Dùng fallback an toàn** theo nhóm/status và hiển thị thông điệp phù hợp; không crash hoặc phân tích detail để đoán hành động.

## 23. Checklist trước khi phát hành hợp đồng lỗi đa ngôn ngữ

- [ ] Phân biệt rõ **HTTP status**, `type`/`code`, thông điệp và structured metadata.
- [ ] `code` và problem `type` là **định danh ổn định không dịch**, có bảng ý nghĩa và chính sách phiên bản.
- [ ] `title`/`detail` là dữ liệu người đọc, **không dùng làm điều kiện logic**.
- [ ] Các locale giữ cùng ngữ nghĩa, cùng status, cùng quyền và mức độ tiết lộ thông tin.
- [ ] Có chính sách `Accept-Language`, danh sách locale hỗ trợ, q/fallback/default và `Content-Language` chính xác.
- [ ] Client không dùng `Accept-Language` để suy ra auth, quốc tịch, tiền tệ hoặc logic thuế.
- [ ] Validation lỗi có `field`/`code` và `params`; message theo field chỉ là văn bản hiển thị.
- [ ] Template bản dịch dùng placeholder có tên, pluralization/locale formatting và kiểm thử Unicode.
- [ ] `401`/`403`/`404` không tiết lộ thông tin nhạy cảm; không phản chiếu input nguy hiểm vào UI.
- [ ] Hành vi retry dựa status, code, header và idempotency; không parse chữ “thử lại”.
- [ ] Logging/metrics dựa mã lỗi ổn định; không ghi PII hoặc tạo metric label theo raw message.
- [ ] Cache dùng `Vary` khi hợp lý và `Cache-Control` phù hợp với dữ liệu cá nhân/quyền.
- [ ] OpenAPI mô tả `application/problem+json`, extension codes/fieldErrors và response headers.
- [ ] Mọi thay đổi `code`/`type`/ý nghĩa lỗi được đánh giá tương thích; client có fallback cho mã chưa biết.
- [ ] Contract test xác minh cùng một điều kiện lỗi qua các locale vẫn cùng mã/status/type.
- [ ] Thiếu bản dịch không biến đổi lỗi nghiệp vụ hoặc trả stack trace cho consumer.

**Kết luận:** Trong API đa ngôn ngữ, **thông điệp lỗi phục vụ con người, còn mã lỗi phục vụ hợp đồng giữa các hệ thống**. `title`, `detail` và lời hướng dẫn có thể được dịch theo ngôn ngữ thực của người dùng; **HTTP status, problem `type`, mã `code` và dữ liệu máy không được phụ thuộc bản dịch**. Khi bổ sung cơ chế thương lượng ngôn ngữ, fallback, mã lỗi công khai ổn định, structured field errors và quy tắc bảo mật/retry rõ ràng, API có thể phục vụ nhiều client và nhiều ngôn ngữ mà vẫn giữ được độ tin cậy và khả năng tương thích lâu dài.
