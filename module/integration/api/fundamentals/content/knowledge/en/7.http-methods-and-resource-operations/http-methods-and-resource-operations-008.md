# Phân biệt phương thức an toàn với phương thức có tính lũy đẳng

Một ứng dụng bán hàng gửi yêu cầu giữ hàng đến dịch vụ kho nhưng bị **timeout** trước khi nhận phản hồi. Có nên gọi lại không? Nếu gọi `GET` để đọc tồn kho thì sao, nếu gọi `PUT` để cập nhật trạng thái thì sao, còn `POST` để tạo đơn giữ hàng thì sao? Câu trả lời phụ thuộc vào **ngữ nghĩa của phương thức HTTP** và **hợp đồng nghiệp vụ mà server thực sự bảo đảm**, chứ không chỉ vào việc request có được gửi thành công hay không.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**, bao gồm mô hình request–response, thao tác tài nguyên, cách xử lý lỗi, độ tin cậy, bảo mật, hiệu năng và khả năng tương thích. Bài này thuộc chương **Ngữ nghĩa phương thức HTTP và thao tác tài nguyên**, tập trung phân biệt hai tính chất nền tảng:

- **An toàn (*safe*):** một phương thức không được client dùng để yêu cầu thay đổi trạng thái của tài nguyên ở phía server.
- **Lũy đẳng (*idempotent*):** nhiều request **giống hệt nhau** dùng phương thức ấy có **tác động dự kiến lên server** như thực hiện một lần.

Hai tính chất **không đồng nghĩa**. Một method có thể **không an toàn nhưng vẫn lũy đẳng**; ví dụ điển hình là `PUT` hoặc `DELETE`. Hiểu đúng sự khác biệt giúp consumer tránh tạo giao dịch trùng, cho phép proxy hoặc HTTP client thực hiện một số tối ưu hợp lệ và thiết kế retry chính xác.

> Các endpoint, mã SKU, yêu cầu giữ hàng và số liệu trong bài chỉ là **ví dụ minh họa**. Ngữ nghĩa phương thức dựa trên HTTP Semantics (RFC 9110), nhưng hành vi chi tiết của từng endpoint còn phải được công bố trong hợp đồng API.

## 1. Định nghĩa và câu hỏi kiểm tra nhanh

### 1.1. Phương thức an toàn — client không yêu cầu thay đổi trạng thái

Một method được xem là **safe** nếu ngữ nghĩa xác định của method đó về bản chất là **chỉ đọc**: client không yêu cầu và không trông đợi server làm thay đổi trạng thái tài nguyên chỉ vì đã thực hiện request.

Ví dụ:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

Ý định là **xem tồn khả dụng**, không phải đặt giữ hàng, trừ tồn hay đánh dấu đã giao. Nếu client cần một hành động có tác dụng phụ nghiệp vụ, phải chọn method và endpoint diễn đạt đúng hành động đó.

**Safe không có nghĩa server không hề thay đổi bất cứ byte dữ liệu nào.** Server có thể ghi access log, metric hoặc đếm số lượt truy cập như những **tác dụng phụ phát sinh** mà client không yêu cầu. Điều quan trọng là request không yêu cầu thay đổi trạng thái nghiệp vụ của tài nguyên đích. Các tác dụng phụ tự động kiểu này không được làm biến một thao tác đọc thành giao dịch nghiệp vụ như thu tiền hoặc đặt hàng.

Định nghĩa gần với câu hỏi:

> “Nếu trình duyệt, crawler hay hệ thống prefetch tự gọi URI này bằng `GET`, nó có vô tình đặt mua, xóa dữ liệu hoặc gửi lệnh chuyển tiền không?”

Nếu **có**, API đang vi phạm kỳ vọng an toàn của `GET`.

### 1.2. Phương thức lũy đẳng — lặp lại không tích lũy tác động dự kiến

Một method là **idempotent** nếu **tác động dự kiến** trên server của nhiều request giống nhau giống như của một request. Có thể hình dung với phép biến đổi trạng thái `f`:

```text
f(f(state)) = f(state)
```

Công thức là mô hình đơn giản hóa: nó nói về **tác động dự kiến theo ngữ nghĩa method**, không phải mọi chi tiết trạng thái hệ thống phải bất biến từng byte. Server vẫn có thể ghi log hoặc metric khác nhau cho mỗi lần nhận request.

Ví dụ client muốn đặt tên hiển thị của một cấu hình thành `"Kho phía Nam"`:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "displayName": "Kho phía Nam",
  "allowBackorder": false
}
```

Nếu endpoint `PUT` được thiết kế đúng ngữ nghĩa thay thế trạng thái tài nguyên theo representation đã công bố, gửi lại **cùng request** không có nghĩa “đổi tên thêm một lần”, cũng không được tự tăng `allowBackorder`. Mục tiêu cuối cùng vẫn là cấu hình đã yêu cầu.

Tuy nhiên, **response có thể khác nhau**: lần đầu `201 Created` nếu tài nguyên mới, lần sau `200 OK` hoặc `204 No Content` khi tài nguyên đã tồn tại. Lũy đẳng không có nghĩa “response status/body luôn giống nhau”.

### 1.3. Bảng so sánh hai tính chất

| Tiêu chí | Safe | Idempotent |
| --- | --- | --- |
| Câu hỏi | Client **có yêu cầu thay đổi** trạng thái tài nguyên không? | **Gửi lại cùng request** có làm tăng/tích lũy tác động dự kiến không? |
| Quan tâm chính | Ý định **chỉ đọc**, tránh tác dụng phụ không mong muốn | Hành vi khi request bị **lặp**, nhất là do retry |
| Có được ghi access log/metric? | Có thể, dù method safe | Có thể, dù method idempotent |
| Có yêu cầu response các lần giống nhau? | Không | Không |
| Có tự bảo đảm được quyền truy cập? | Không | Không |
| Có tự bảo đảm giao dịch sẽ thành công? | Không | Không |
| Quan hệ | **Mọi method safe đều idempotent** theo HTTP | **Không phải mọi method idempotent đều safe** |

**Cần nhớ:** HTTP định nghĩa tính chất ở **cấp method**. Một endpoint triển khai sai có thể đi ngược tính chất chuẩn, nhưng không vì thế mà ta gọi `GET` là method không an toàn; ta phải sửa hợp đồng hoặc cách triển khai endpoint vi phạm.

## 2. Ma trận các phương thức HTTP

| Method | Safe theo HTTP? | Idempotent theo HTTP? | Ý định phổ biến | Điểm cần chú ý |
| --- | --- | --- | --- | --- |
| `GET` | **Có** | **Có** | Đọc representation | Dữ liệu có thể thay đổi giữa hai lần đọc do actor khác |
| `HEAD` | **Có** | **Có** | Lấy metadata như `GET` nhưng không có response body | Server vẫn có thể kiểm tra tài nguyên, tạo log |
| `OPTIONS` | **Có** | **Có** | Hỏi về tùy chọn giao tiếp | Có thể dùng trong CORS preflight |
| `TRACE` | **Có** | **Có** | Chẩn đoán vòng lặp request theo HTTP | Thường bị vô hiệu hóa do lo ngại bảo mật, không cần mở cho API |
| `PUT` | **Không** | **Có** | Tạo/thay thế trạng thái tài nguyên tại URI đã chọn | Có thể thay đổi tài nguyên, nhưng lặp cùng yêu cầu phải giữ tác động dự kiến |
| `DELETE` | **Không** | **Có** | Yêu cầu xóa liên kết/trạng thái tài nguyên | Lần gọi sau có thể trả `404` mà vẫn lũy đẳng |
| `POST` | **Không** | **Không mặc định** | Gửi dữ liệu để tạo/xử lý tác vụ | Có thể tạo nhiều giao dịch nếu gửi lặp |
| `PATCH` | **Không** | **Không mặc định** | Sửa một phần tài nguyên | Có thể thiết kế một loại patch cụ thể lũy đẳng hoặc không |
| `CONNECT` | **Không** | **Không** | Yêu cầu thiết lập tunnel | Không phải phương thức thao tác tài nguyên JSON thông thường |

Bảng thể hiện **ngữ nghĩa chuẩn của method**, không phải tuyên bố mọi server thực hiện đúng. Đặc biệt:

- **Safe kéo theo idempotent**: lặp một hành động không yêu cầu đổi trạng thái thì không tạo ra tác động nghiệp vụ tích lũy do yêu cầu đó.
- **`PUT` và `DELETE` là idempotent nhưng không safe**: chúng được phép yêu cầu thay đổi hoặc loại bỏ tài nguyên.
- **`POST` và `PATCH` không được bảo đảm idempotent từ method**: ứng dụng **có thể bổ sung** cơ chế để một loại request cụ thể an toàn khi lặp.
- `TRACE` là safe/idempotent theo ngữ nghĩa HTTP, nhưng nên hạn chế hoặc tắt nếu không có nhu cầu rõ; tính chất safe **không đồng nghĩa an toàn bảo mật**.

## 3. Ví dụ thực tế: GET an toàn nhưng kết quả đọc có thể khác

Giả sử kho có 12 đơn vị `SKU-101`. Client gửi:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
Accept: application/json
```

Lần đọc đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "inventory-v12"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12
}
```

Giữa hai lần gọi, **một hệ thống khác** có thể giữ 3 đơn vị. Lần gọi `GET` thứ hai trả `availableQuantity: 9` và `ETag` mới. Điều đó **không làm `GET` mất tính safe/idempotent**, bởi request đọc không yêu cầu thay đổi số lượng.

Phân biệt ba nguồn thay đổi:

1. Thay đổi do **caller yêu cầu**: ví dụ `POST` giữ hàng làm giảm tồn khả dụng.
2. Thay đổi do **actor khác hoặc thời gian**: người khác đặt hàng, đồng hồ hết hạn giữ hàng.
3. Tác dụng phụ **phụ trợ**: access log, request counter, tracing.

Tính an toàn và lũy đẳng của `GET` nói về **(1)**, không có nghĩa không thể xảy ra **(2)** hoặc **(3)**.

### 3.1. Anti-pattern: dùng GET để thực hiện hành động

Không nên thiết kế:

```http
GET /v1/orders/order-1042/confirm HTTP/1.1
Host: api.sales.example
```

nếu hành vi thực chất là **xác nhận đơn, thu tiền hoặc phát sự kiện giao vận**. Tương tự:

```text
GET /v1/reservations?sku=SKU-101&quantity=2&action=reserve
GET /v1/users/u-123?delete=true
GET /v1/payments/p-1?retryCharge=true
```

Các request này có thể bị **trình duyệt prefetch, crawler, cache refresh, công cụ giám sát hoặc hệ thống tạo preview liên kết** gửi mà không có ý định thực hiện giao dịch. Biến chúng thành thay đổi nghiệp vụ là vi phạm kỳ vọng an toàn của method.

Một cách thiết kế phù hợp hơn:

```http
POST /v1/orders/order-1042/confirm HTTP/1.1
Host: api.sales.example
Authorization: Bearer <access-token>
Idempotency-Key: confirm-order-1042
```

Đây là ví dụ **resource action** bằng `POST`. Nếu API quyết định mô hình hóa trạng thái đơn như một tài nguyên có thể cập nhật, `PUT`/`PATCH` với precondition cũng có thể hợp lý. Điều cốt lõi: **không dùng method safe để yêu cầu side effect nghiệp vụ**.

### 3.2. Safe không có nghĩa “ai cũng được đọc”

`GET` an toàn về **ngữ nghĩa trạng thái**, không phải về **bảo mật**. `GET /v1/customers/123` vẫn cần xác thực và phân quyền theo tài nguyên; URL có chứa token hoặc thông tin bí mật vẫn có thể bị ghi trong log, browser history, proxy và analytics.

Việc một API dùng HTTPS, CORS và `GET` không tự bảo đảm không lộ dữ liệu. Tương tự, gọi `GET` nhiều lần có thể gây chi phí tài nguyên hoặc vượt rate limit. **Safe không có nghĩa miễn phí, không lỗi hoặc luôn được phép retry không giới hạn**.

## 4. PUT: thay đổi trạng thái nhưng lũy đẳng

### 4.1. Cùng yêu cầu PUT xác lập cùng trạng thái mong muốn

Giả sử client quản lý một tài nguyên cấu hình:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "displayName": "Kho phía Nam",
  "allowBackorder": false,
  "reservationTimeoutMinutes": 30
}
```

Một chuỗi sự kiện minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API cấu hình kho
    participant D as Database
    C->>A: PUT /warehouse-settings/WH-HCM (cấu hình A)
    A->>D: Đặt trạng thái tài nguyên thành A
    D-->>A: Thành công
    A--xC: Response bị mất do mạng
    C->>A: Retry cùng PUT (vẫn cấu hình A)
    A->>D: Bảo đảm trạng thái mong muốn vẫn là A
    D-->>A: Thành công
    A-->>C: 200 / 204 theo hợp đồng
```

`PUT` **không safe** vì client yêu cầu thay đổi dữ liệu. Nhưng nó **idempotent** nếu hai lần gửi giống nhau cùng hướng tài nguyên về trạng thái mong muốn `A`, không tăng hiệu ứng như “cộng thêm 30 phút” mỗi lần.

Khi `PUT` tạo tài nguyên mới, `201 Created` phù hợp; khi thay thế tài nguyên hiện có, `200 OK` hoặc `204 No Content` có thể được dùng. **Status giữa lần đầu và lần sau không buộc trùng**.

### 4.2. Những thiết kế phá vỡ tính lũy đẳng

Sai ngữ nghĩa nếu endpoint `PUT` thực hiện:

```text
PUT /v1/warehouses/WH-HCM/stock
{"quantity":2}

Ý nghĩa nội bộ: availableQuantity += 2
```

Gọi hai lần đã **cộng thêm 4**, không giống một lần cộng 2. Đây là phép **tăng số lượng**, không phải “đặt số lượng thành 2”. Nên dùng một hợp đồng thao tác khác (thường `POST` cho giao dịch điều chỉnh, kèm chống trùng) hoặc thiết kế `PUT` để **đặt trạng thái** được định danh rõ.

Ngay cả khi server ghi audit log mỗi lần `PUT`, tính lũy đẳng của method vẫn hướng vào **tác động dự kiến** trên tài nguyên. Nhưng nếu mỗi lần gửi lặp lại thu thêm tiền, phát thêm lệnh vận chuyển hoặc tạo thêm đơn mới như tác động nghiệp vụ chính, thiết kế đã không giữ được kỳ vọng lũy đẳng.

### 4.3. PUT lũy đẳng vẫn có nguy cơ ghi đè cập nhật của người khác

Ví dụ:

1. Client A đọc cấu hình ở version `"v3"`.
2. Client B cập nhật cấu hình thành `"v4"`.
3. Client A retry một `PUT` cũ không có điều kiện và ghi đè thay đổi của B.

`PUT` vẫn có thể lũy đẳng đối với **request A**, nhưng không **tự giải quyết xung đột đồng thời**. Khi quan trọng, dùng **ETag + `If-Match`** hoặc cơ chế concurrency tương đương:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
If-Match: "v3"
Content-Type: application/json

{"displayName":"Kho phía Nam","allowBackorder":false,"reservationTimeoutMinutes":30}
```

Nếu ETag hiện tại đã khác `"v3"`, `412 Precondition Failed` có thể được trả để client đọc lại và xử lý xung đột. Nếu provider yêu cầu request cập nhật phải có precondition, `428 Precondition Required` có thể phù hợp khi thiếu `If-Match`. Lặp lại một request có điều kiện cũng có thể cho response khác sau lần đầu; **idempotency không yêu cầu thành công lặp lại**.

## 5. DELETE: lũy đẳng không có nghĩa trả cùng mã

Giả sử API công bố rằng:

```http
DELETE /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
```

sẽ **hủy một bản giữ hàng** (có thể là xóa logic, không nhất thiết xóa vật lý). Hai lần gọi:

| Lần gọi | Trạng thái trước | Trạng thái sau | Response có thể có |
| --- | --- | --- | --- |
| Lần 1 | `active` | `cancelled` | `204 No Content` |
| Lần 2 | `cancelled` | Vẫn `cancelled` | `404 Not Found`, `410 Gone` hoặc `204` theo hợp đồng |

**Tác động dự kiến** của gọi lặp không làm bản giữ hàng “hủy thêm lần nữa” hoặc trừ tồn thêm lần nữa; đó là lũy đẳng. Nhưng hai response **có thể không giống nhau**.

### 5.1. Cần công bố rõ chữ “xóa”

Method `DELETE` **không tự bảo đảm xóa vật lý mọi bản sao**. Server có thể xóa liên kết URI với dữ liệu, đánh dấu xóa logic, hủy một yêu cầu giữ hàng hoặc đưa việc xóa vào hàng đợi theo hợp đồng. Vì vậy, response `204` chỉ cho biết yêu cầu đã được xử lý thành công mà không kèm body, **không chứng minh backup/log cũng đã được purge**.

Nếu việc hủy tốn thời gian, API có thể dùng `202 Accepted` và cung cấp tài nguyên job để theo dõi kết quả. Không nói “đã hoàn tất” khi chỉ mới nhận lệnh.

### 5.2. Chú ý side effect khi DELETE bị retry

Một triển khai sai có thể “mỗi lần nhận DELETE, cộng lại tồn kho 2 đơn vị” mà không xét bản giữ hàng đã được hủy hay chưa. Lần thứ hai làm tăng tồn sai. Muốn giữ tính lũy đẳng, server phải đảm bảo việc **hủy giữ hàng và hoàn tồn** chỉ được áp dụng theo một chuyển trạng thái hợp lệ, ví dụ `active → cancelled`, và không thực hiện thêm khi tài nguyên đã `cancelled`.

Ở hệ thống phân tán, điều này có thể đòi cơ chế cập nhật trạng thái nguyên tử, khóa/kiểm soát cạnh tranh và dedup sự kiện; không thể dựa đơn thuần vào tên method.

## 6. POST: không lũy đẳng mặc định và vấn đề gửi lặp

`POST` rất thường dùng để tạo tài nguyên mới hoặc yêu cầu hệ thống thực hiện một nghiệp vụ. Ví dụ:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku":"SKU-101","quantity":2}]
}
```

Giả sử server tạo `res_8472` rồi gửi `201 Created`, nhưng response bị mất:

```mermaid
sequenceDiagram
    autonumber
    participant C as Hệ thống bán hàng
    participant S as API kho
    participant D as Kho dữ liệu
    C->>S: POST tạo giữ hàng order-1042
    S->>D: Tạo res_8472
    D-->>S: Commit
    S--xC: 201 Created bị mất
    Note over C: Timeout = không biết kết quả
    C->>S: Retry POST (chưa có chống trùng)
    S->>D: Có thể tạo res_8473 lần nữa
    D-->>S: Commit
    S-->>C: 201 Created res_8473
```

Kết quả có thể là **hai bản giữ hàng cho cùng một đơn**. Điều này không mâu thuẫn với HTTP vì `POST` **không được định nghĩa là idempotent mặc định**. Client chỉ nhìn timeout không thể biết giao dịch đầu đã commit hay chưa.

### 6.1. Idempotency-Key bổ sung bảo đảm ở cấp hợp đồng

Một API có thể công bố cơ chế:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-order-1042

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku":"SKU-101","quantity":2}]
}
```

Khi **cùng khóa và cùng payload** được gửi lại trong phạm vi hiệu lực, provider có thể bảo đảm **không tạo thêm giao dịch nghiệp vụ**, đồng thời trả lại kết quả gốc hoặc trạng thái được quy định.

Nhưng chỉ có tên header **không tự tạo bảo đảm**. Hợp đồng phải định nghĩa ít nhất:

1. **Phạm vi khóa** — theo tenant, caller, endpoint, kiểu hành động hay toàn hệ thống?
2. **Định nghĩa “cùng request”** — body giống từng byte, cùng ý nghĩa chuẩn hóa hay fingerprint nào? Method/URI có tham gia không?
3. **Thời hạn lưu** — khóa còn được nhận diện bao lâu? Hết hạn gửi lại thì xử lý thế nào?
4. **Request song song** — hai request cùng khóa đến đồng thời xử lý một lần bằng cơ chế nguyên tử ra sao?
5. **Khóa trùng, payload khác** — trả lỗi `409` hoặc hành vi đã được công bố, không âm thầm lấy kết quả giao dịch khác.
6. **Lần đầu đang xử lý** — trả `202`, `409`, chờ ngắn hoặc cơ chế theo dõi nào? Có phân biệt hoàn tất/thất bại không?
7. **Kết quả trả lại** — cùng ID/response hay lấy trạng thái mới qua API đọc?
8. **Khôi phục sau sự cố** — nếu server chết sau commit nhưng trước khi ghi nhận kết quả chống trùng thì xử lý thế nào?

Ví dụ **quy ước ứng dụng**, không phải mã status cố định của mọi hệ thống:

| Request | Kết quả mong đợi |
| --- | --- |
| Khóa mới + payload hợp lệ | Tạo đúng một `reservation`, trả `201 Created` |
| Cùng khóa + cùng payload, lần đầu đã hoàn tất | Trả kết quả phù hợp với giao dịch gốc, không tạo bản thứ hai |
| Cùng khóa + payload khác | `409 Conflict` với mã lỗi `IDEMPOTENCY_KEY_REUSED` |
| Cùng khóa khi request đầu đang xử lý | Trả trạng thái đang xử lý hoặc cơ chế chờ được API tài liệu hóa |
| Hết thời hạn hiệu lực khóa | Có thể được coi là request mới; consumer cần hiểu rủi ro và dùng đối soát |

Lưu ý: có thể dùng mã nghiệp vụ duy nhất như `externalOrderId`, ràng buộc uniqueness ở database hoặc API tra cứu theo mã đơn để bổ trợ chống trùng. **Một header idempotency không thay thế được giao dịch dữ liệu nguyên tử và quy tắc nghiệp vụ.**

### 6.2. Chống trùng không đồng nghĩa bảo đảm “exactly once”

Trong mạng phân tán, request có thể bị lặp ở client, proxy, message broker hoặc worker. Cơ chế idempotency nhằm bảo đảm **tác động nghiệp vụ tương ứng không bị nhân lên** trong phạm vi cam kết. Nó không tự chứng minh rằng request chỉ được gửi qua mạng đúng một lần, rằng mọi side effect ngoài hệ thống đều được thực thi đúng một lần, hoặc rằng kết quả đã được client nhận.

Nếu API tạo giữ hàng rồi phát event sang ERP, cả **ghi trạng thái**, **lưu khóa chống trùng** và **phát event** đều phải được thiết kế nhất quán. Có thể dùng transaction kết hợp outbox và consumer dedup khi phù hợp. Không nên quảng bá “exactly-once end-to-end” chỉ vì server có bảng `idempotency_keys`.

## 7. PATCH: không mặc định lũy đẳng nhưng có thể thiết kế lũy đẳng

`PATCH` diễn đạt thao tác **sửa một phần** tài nguyên theo patch document và media type được API hỗ trợ. Hai patch có cú pháp khác nhau có thể cho hai đặc tính rất khác.

### 7.1. PATCH đặt giá trị: có thể lũy đẳng

Ví dụ dùng JSON Merge Patch:

```http
PATCH /v1/orders/order-1042 HTTP/1.1
Host: api.sales.example
Content-Type: application/merge-patch+json

{"deliveryNote":"Giao sau 18h"}
```

Nếu hợp đồng nói thao tác chỉ **đặt `deliveryNote` thành một chuỗi cố định**, gửi lại cùng patch thường không thay đổi kết quả mong muốn. Tuy nhiên, phải kiểm tra các side effect như phát event, tăng version, đánh dấu cập nhật: nếu đây là các tác động nghiệp vụ cần đảm bảo không lặp thì provider phải xử lý chúng theo quy định. Đừng tuyên bố toàn bộ endpoint `PATCH` lũy đẳng chỉ vì một ví dụ đặt giá trị tình cờ lặp được.

### 7.2. PATCH dạng cộng dồn: không lũy đẳng

Ví dụ JSON Patch (RFC 6902) thêm một phần tử vào cuối mảng:

```http
PATCH /v1/orders/order-1042 HTTP/1.1
Host: api.sales.example
Content-Type: application/json-patch+json

[
  {"op":"add","path":"/tags/-","value":"priority"}
]
```

Nếu server cho phép mảng có phần tử lặp, lần thứ nhất thêm một tag và lần thứ hai thêm tag nữa. **Đây không phải thao tác lũy đẳng**. Các thao tác tăng `quantity += 2`, ghi nhận thêm một lịch sử, hay thêm một giao dịch cũng có thể tích lũy tác dụng.

Hãy đánh giá **ngữ nghĩa của patch document**, không chỉ tên method. Khi có nguy cơ xung đột, client có thể dùng `If-Match`; tuy nhiên, **precondition không tự biến mọi phép sửa thành lũy đẳng**. Nó giúp phát hiện trạng thái đã thay đổi để tránh áp dụng patch không phù hợp.

## 8. Khi timeout, nên retry request nào?

Tính safe/idempotent là **một đầu vào quan trọng** để lập chính sách retry, không phải quyền được retry vô hạn. Cần thêm **loại lỗi, kết quả đã biết hay chưa, hạn thời gian, tải và cơ chế dedup**.

```mermaid
flowchart TD
    S["Request bị lỗi mạng / timeout"]
    R{"Đã có kết quả cuối được xác nhận?"}
    F["Xử lý kết quả theo status và hợp đồng"]
    I{"Method idempotent hoặc endpoint có chống trùng được cam kết?"}
    K{"Có thể tra cứu kết quả theo mã nghiệp vụ?"}
    Q["Tra cứu / đối soát trạng thái trước khi quyết định"]
    N["Không retry mù; báo trạng thái chưa xác định"]
    B["Retry có giới hạn, backoff + jitter,<br/>timeout/deadline và kiểm tra quota"]
    S --> R
    R -->|"Có"| F
    R -->|"Chưa"| I
    I -->|"Có"| B
    I -->|"Không"| K
    K -->|"Có"| Q
    K -->|"Không"| N
```

### 8.1. Ma trận quyết định sơ bộ

| Thao tác | Khi response bị mất sau khi gửi | Cách xử lý |
| --- | --- | --- |
| `GET` đọc tồn kho | Không yêu cầu tác dụng phụ nghiệp vụ | Có thể đọc lại khi cần, giới hạn retry; dữ liệu có thể đã thay đổi |
| `HEAD` kiểm tra metadata | Safe/idempotent | Có thể thử lại với giới hạn phù hợp |
| `PUT` đặt cấu hình | Idempotent theo method, nhưng có thể ghi đè actor khác | Cân nhắc retry cùng request, đặc biệt kết hợp `If-Match` khi cần concurrency |
| `DELETE` hủy một tài nguyên | Idempotent theo method | Có thể retry theo chính sách; chấp nhận status khác giữa các lần |
| `POST` tạo giữ hàng không chống trùng | Kết quả có thể đã commit, không biết | **Không retry mù**; ưu tiên tra cứu theo mã đơn/đối soát |
| `POST` tạo giữ hàng có khóa chống trùng đáng tin | Có cam kết không nhân đôi trong phạm vi khóa | Có thể retry **cùng khóa và payload** khi còn hiệu lực, theo chính sách |
| `PATCH` cập nhật kiểu đặt giá trị với điều kiện phù hợp | Có thể được thiết kế lũy đẳng | Xác nhận ngữ nghĩa cụ thể và cơ chế concurrency trước khi retry |
| `PATCH` tăng số lượng/thêm phần tử | Có thể nhân đôi tác động | Không retry mù; dùng thao tác riêng có chống trùng hoặc tra cứu kết quả |

### 8.2. Không phải HTTP status nào cũng nên retry

- `400`, `415`, `422` do payload/schema sai: **sửa request**, không gửi lặp y nguyên.
- `401`, `403`: giải quyết xác thực/quyền; không retry liên tục chỉ vì method là idempotent.
- `404` với `GET`: có thể là tài nguyên không tồn tại, sai route hoặc chưa được tạo; phải theo ngữ nghĩa ứng dụng.
- `409` hoặc `412`: xử lý xung đột/trạng thái hoặc precondition; retry cùng request vô hạn thường không giải quyết.
- `429 Too Many Requests`: tôn trọng quota/`Retry-After` nếu có, backoff hợp lý; có thể dừng nếu đã vượt deadline.
- `503 Service Unavailable` hoặc một số lỗi gateway `502`/`504`: cân nhắc retry theo chính sách, **không mặc định side effect của request chưa xảy ra**.
- Kết nối bị từ chối **trước khi request được gửi** khác với timeout **sau khi server có thể đã xử lý**. Hãy dùng thông tin mà HTTP client thực sự biết, không suy đoán.

`Retry-After` có thể cho biết thời gian chờ dưới dạng số giây hoặc HTTP-date trong những trường hợp phù hợp; việc có thể retry thao tác có side effect **vẫn phải xét idempotency**.

### 8.3. Một chính sách retry có giới hạn

```text
Đầu vào: request, deadline chung, retry policy, idempotency contract

1. Gửi request, thiết lập timeout cho lần gọi.
2. Nếu nhận kết quả cuối rõ ràng: xử lý theo hợp đồng; không retry theo thói quen.
3. Nếu lỗi tạm thời và có cơ sở retry an toàn:
   - xác nhận method hoặc endpoint có bảo đảm cần thiết;
   - giữ nguyên method, target, payload và idempotency key nếu là retry;
   - kiểm tra đã hết deadline/giới hạn lần thử chưa;
   - trì hoãn bằng exponential backoff + jitter, tôn trọng Retry-After;
   - thử lại với cùng thông tin ngữ nghĩa.
4. Nếu chưa có cơ sở retry an toàn:
   - tra cứu trạng thái theo mã giao dịch hoặc idempotency key nếu hỗ trợ;
   - nếu vẫn không xác định, ghi nhận trạng thái "unknown" để đối soát.
5. Ghi metric/log/trace không lộ token hay dữ liệu nhạy cảm.
```

Retry giới hạn có lợi cho độ tin cậy nhưng có thể **khuếch đại tải** khi service đang quá tải. Các tầng client, SDK, gateway và worker không nên mỗi tầng tự retry nhiều lần mà không có ngân sách chung. Tự động thử lại kết hợp timeout và backoff cần được kiểm thử với độ trễ mạng và failover thực tế.

## 9. Những khái niệm gần nhau nhưng khác nhau

### 9.1. Safe khác cacheable

`GET` và `HEAD` là safe nhưng **không có nghĩa mọi response được phép lưu cache**. Khả năng cache phụ thuộc vào method, status, headers và quy tắc HTTP; response chứa dữ liệu theo người dùng có thể cần `Cache-Control: private` hoặc `no-store`.

`POST` trong những điều kiện nhất định cũng có thể được cache theo đặc tả nếu đủ điều kiện công bố rõ; không nên dạy rằng “chỉ `GET` mới liên quan đến cache”. **Cacheability là thuộc tính khác** với safe và idempotent.

### 9.2. Idempotent khác giao dịch nguyên tử

Lũy đẳng bảo đảm hành vi của request được lặp theo ngữ nghĩa, nhưng không tự đảm bảo:

- Hai thao tác **khác nhau** thực thi atomically hoặc có thứ tự mong muốn.
- Một giao dịch có nhiều tài nguyên sẽ thành công toàn bộ hoặc rollback toàn bộ.
- Retry không ghi đè thay đổi của actor khác.
- Tác dụng phụ tới hệ thống thứ ba chỉ được gửi đúng một lần.

Ví dụ, hai `PUT` khác nhau đến cùng một tài nguyên có thể tạo **last-write-wins**; mỗi `PUT` có thể idempotent khi lặp chính nó nhưng thứ tự xử lý vẫn ảnh hưởng trạng thái cuối.

### 9.3. Idempotent khác “đáp ứng như cũ”

Một `DELETE` có thể cho `204` rồi `404`. Một `PUT` đầu tiên tạo mới trả `201`, lần sau thay thế trả `204`. Một `GET` có thể trả nội dung khác do actor khác cập nhật. **Không kiểm thử idempotency bằng cách chỉ so sánh chuỗi response**; phải quan sát trạng thái/tác động nghiệp vụ cuối.

### 9.4. Safe không đồng nghĩa không cần bảo mật

`GET` có thể đọc thông tin cá nhân hoặc dữ liệu tài chính. Server vẫn phải xác thực và phân quyền. Một API dùng `GET` sai để làm hành động có side effect còn có thể bị kích hoạt ngoài ý muốn qua việc duyệt trang/link; CORS và SameSite cookie không phải lý do để cho phép đổi trạng thái bằng `GET`. Giữ ngữ nghĩa method là một lớp quan trọng của thiết kế an toàn, **không thay cho phòng vệ CSRF/authorization khi cần**.

### 9.5. Có cùng idempotency key không chắc là cùng request

`Idempotency-Key: order-1042` không đủ để nhận diện tương đương nếu request khác tenant, method, endpoint, payload hoặc hết hạn khóa. Server phải áp quy tắc so khớp đúng phạm vi, và không để caller dùng khóa của tenant khác để lấy kết quả giao dịch mà họ không có quyền xem.

## 10. Thiết kế kiểm thử hợp đồng cho safe và idempotent

Chỉ thử một response `200` không thể chứng minh endpoint giữ được ngữ nghĩa khi bị lặp hoặc khi mạng lỗi. Hãy kiểm tra **trạng thái trước–sau** và **tác dụng phụ nghiệp vụ**.

### 10.1. Ma trận ca kiểm thử minh họa

| ID | Điều kiện thử | Hành động | Bằng chứng cần kiểm tra |
| --- | --- | --- | --- |
| SAFE-01 | Kho có 12 đơn vị, không có thay đổi bên ngoài | Gửi cùng `GET inventory` hai lần | Không có giao dịch giữ hàng/trừ tồn do hai request tạo ra; log/metric có thể tăng |
| SAFE-02 | Có đơn ở trạng thái `pending` | Gửi `GET` tới mọi endpoint đọc mà client sẽ dùng | Không endpoint nào vô tình xác nhận đơn/gửi lệnh thanh toán |
| IDEMP-01 | Cấu hình kho ở version `v3` | Gửi cùng `PUT` hợp lệ hai lần | Trạng thái mong muốn giống lần một; không tích lũy thay đổi nghiệp vụ |
| IDEMP-02 | Một bản giữ hàng `active` | Gửi cùng `DELETE` hai lần | Chỉ chuyển `active → cancelled` một lần; không hoàn tồn hai lần |
| POST-01 | Không có chống trùng | Gửi hai `POST` tạo tài nguyên giống nhau trong môi trường thử | Quan sát rủi ro tạo trùng và xác định bảo vệ cần bổ sung |
| POST-02 | Có idempotency theo hợp đồng | Gửi lại cùng key/payload sau khi response bị mất | Một bản giữ hàng; có đường khôi phục kết quả |
| POST-03 | Có idempotency theo hợp đồng | Gửi cùng key nhưng payload khác | Lỗi được công bố, không dùng nhầm dữ liệu giao dịch trước |
| POST-04 | Có idempotency theo hợp đồng | Gửi đồng thời hai request cùng key | Chỉ một tác động nghiệp vụ; cơ chế cạnh tranh đúng |
| PATCH-01 | `note` có giá trị cũ | Gửi patch đặt `note` thành giá trị mới hai lần | Nếu được công bố idempotent, trạng thái nghiệp vụ cuối ổn định |
| PATCH-02 | Danh sách tag cho phép lặp | Gửi JSON Patch thêm tag vào cuối mảng hai lần | Nhận diện sự tích lũy; không phân loại endpoint là idempotent mặc định |
| CONC-01 | Client A/B cùng sửa một tài nguyên | A gửi `If-Match` đã cũ | Nhận `412`, không ghi đè cập nhật mới của B |
| NET-01 | Server đã commit nhưng response bị mất | Retry thao tác tương ứng | Phân biệt retry an toàn với trường hợp cần đối soát |

Đối với `POST-01`, **chỉ chạy trên dữ liệu/môi trường kiểm thử**; không cố ý tạo giao dịch trùng trên sản xuất.

### 10.2. Đừng bỏ qua môi trường và side effect

Một bài kiểm thử có ý nghĩa cần xác định:

- **Nguồn sự thật** để quan sát số tài nguyên và trạng thái sau các lần gọi.
- Có **job nền, event, email, thanh toán, thay đổi tồn kho** hay side effect nào khác không.
- Cách điều khiển dữ liệu ban đầu để test có thể chạy lại.
- Có proxy, HTTP client, gateway hoặc worker nào đang tự retry và làm tăng số request không.
- Thời gian lưu idempotency key, phạm vi tenant và cách xử lý yêu cầu song song.
- Phản hồi có thể khác nhau do tài nguyên vừa tạo, đã xóa, đổi ETag hay do thay đổi đồng thời hay không.

**Mục tiêu test không phải tất cả request lặp đều trả cùng JSON**, mà là **không có tác động nghiệp vụ ngoài ý định** và consumer nhận được hành vi phù hợp hợp đồng.

## 11. Bài tập tình huống và hướng giải

### Bài 1: GET dùng để gửi email xác nhận

Hệ thống thiết kế `GET /v1/orders/order-1042/send-confirmation-email`, mỗi lần gọi gửi thêm một email.

**Câu hỏi:** Method có safe và idempotent không? Sửa thế nào?

**Hướng giải:** `GET` theo chuẩn là safe/idempotent; endpoint này **đang triển khai sai ngữ nghĩa `GET`** vì nó yêu cầu side effect gửi email. Có thể chuyển sang `POST` cho lệnh gửi thông báo và thiết kế cơ chế chống trùng theo mã sự kiện/đơn nếu cần retry. Nếu chỉ muốn truy vấn trạng thái đã gửi, `GET` mới phù hợp.

### Bài 2: DELETE lần hai trả 404

`DELETE /v1/reservations/res_8472` lần đầu trả `204`, lần sau trả `404`. Database chỉ ghi nhận một lần hủy/hoàn tồn.

**Câu hỏi:** Có vi phạm idempotency không?

**Hướng giải:** Không. **Tác động dự kiến** lên tài nguyên giống nhau sau một hay nhiều request. HTTP status có thể khác vì tài nguyên không còn ở trạng thái ban đầu. Hợp đồng nên quy định cách consumer diễn giải `404` khi đang đối soát kết quả hủy.

### Bài 3: POST tạo thanh toán và bị timeout

Client gửi `POST /v1/payments`, timeout khi chờ response, không biết đã trừ tiền chưa.

**Câu hỏi:** Có nên gửi lại ngay một `POST` giống hệt?

**Hướng giải:** Không có căn cứ an toàn nếu endpoint không hỗ trợ idempotency/tra cứu. Cần dùng idempotency key hoặc mã thanh toán duy nhất và đường tra cứu/đối soát kết quả theo hợp đồng. Việc payment có side effect ngoài database càng đòi hỏi cơ chế chống trùng và kiểm soát tương tác với cổng thanh toán.

### Bài 4: PUT không tăng số lượng nhưng làm mất cập nhật của đồng nghiệp

Client A gửi lại `PUT` cấu hình cũ sau khi B đã đổi số phút giữ hàng.

**Câu hỏi:** `PUT` idempotent mà vẫn gây lỗi dữ liệu, vì sao?

**Hướng giải:** Idempotency chỉ nói về lặp **cùng một request**, không ngăn ghi đè từ **hai request khác nhau**. Dùng `ETag`/`If-Match`, kiểm tra version hoặc cơ chế concurrency phù hợp để tránh lost update.

### Bài 5: PATCH tăng điểm tích lũy

`PATCH /v1/loyalty-accounts/a-91` có body `{"incrementPoints":10}`. Gửi hai lần cộng 20 điểm.

**Câu hỏi:** Có thể coi PATCH là idempotent không?

**Hướng giải:** Không với ngữ nghĩa cộng dồn này. Nếu thao tác cần retry, hãy dùng command/transaction có định danh duy nhất và chống trùng, hoặc đổi sang thao tác đặt giá trị có precondition phù hợp khi nghiệp vụ cho phép. Không nên suy luận tính lũy đẳng từ tên method.

### Bài 6: GET trả dữ liệu khác sau một phút

`GET inventory` lần đầu trả 12, lần sau trả 9 vì một khách khác vừa đặt hàng.

**Câu hỏi:** Có trái safe/idempotent không?

**Hướng giải:** Không. Hai lần đọc không yêu cầu thay đổi dữ liệu; thay đổi do **actor khác**. Nếu consumer cần snapshot nhất quán, hợp đồng phải có cơ chế version, ETag, snapshot token hoặc giao dịch đọc phù hợp, thay vì kỳ vọng method `GET` tự cố định thế giới bên ngoài.

## 12. Checklist để chọn method và chính sách retry

1. **Hành động có thay đổi nghiệp vụ không?** Nếu có, không dùng `GET`/`HEAD` để kích hoạt.
2. **Tài nguyên/URI được chọn có đúng ý nghĩa không?** Đọc, tạo, thay thế, sửa một phần và xóa là các thao tác khác nhau.
3. **Nếu gửi lại cùng request, tác động dự kiến có nhân lên không?** Nếu có, endpoint không giữ lũy đẳng; cần chọn method/thiết kế khác hoặc bổ sung cơ chế chống trùng.
4. **Có tác dụng phụ ngoài tài nguyên chính không?** Event, tồn kho, hóa đơn, email, thanh toán và job nền cần được tính.
5. **Cùng key/payload được định nghĩa ra sao?** Nếu sử dụng idempotency, phải có scope, thời hạn, xử lý song song, sai payload và cách tra cứu kết quả.
6. **Timeout xảy ra ở đâu?** Client có chắc request chưa được gửi, hay server có thể đã commit?
7. **Có dữ liệu từ actor khác thay đổi đồng thời không?** Nếu có, xem `If-Match`, version và xử lý xung đột.
8. **Retry có giới hạn không?** Chốt tổng deadline, backoff, jitter, quota, `Retry-After` và ngân sách retry giữa các tầng.
9. **Có phân quyền đúng tài nguyên không?** Safe/idempotent không thay thế xác thực, authorization và chống rò dữ liệu.
10. **Có test lặp và mất response thực tế chưa?** Đo tác động nghiệp vụ cuối và các side effect, không chỉ so status hoặc JSON response.

## Ghi nhớ

**Safe = không yêu cầu thay đổi trạng thái nghiệp vụ. Idempotent = gửi cùng request nhiều lần có tác động dự kiến như gửi một lần.** Safe kéo theo idempotent, nhưng idempotent **không kéo theo** safe: `PUT` và `DELETE` được phép thay đổi tài nguyên mà vẫn lũy đẳng. `POST` và `PATCH` **không mặc định lũy đẳng**, dù từng endpoint có thể có cơ chế chống trùng hay ngữ nghĩa cập nhật phù hợp.

Trong một hợp đồng tích hợp đáng tin cậy, đừng dựa riêng vào tên method để quyết định retry. Hãy xác định **hành vi nghiệp vụ, khả năng quan sát kết quả, concurrency, thời hạn idempotency và các side effect xuyên hệ thống**. Đó là cách đảm bảo request–response, xử lý lỗi mạng, bảo mật và khả năng tương thích đi cùng nhau, thay vì để một lần timeout biến thành hai giao dịch không mong muốn.
