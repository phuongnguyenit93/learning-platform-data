# Biểu diễn thao tác nghiệp vụ khó quy về CRUD

## 1. Khi nghiệp vụ không đơn giản là tạo, đọc, sửa, xóa

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Thiết kế tài nguyên và URI giúp hai phía hiểu đối tượng được quản lý, nhưng nhiều nghiệp vụ thực tế không thể diễn đạt trọn vẹn bằng bốn từ **Create – Read – Update – Delete (CRUD)**.

Hãy xét các yêu cầu:

- **Duyệt** hoặc **từ chối** một đơn xin hoàn tiền.
- **Giữ hàng** cho giỏ mua sắm, có thời hạn và cơ chế giải phóng.
- **Hủy đơn hàng** tùy trạng thái giao hàng và chính sách thanh toán.
- **Chốt sổ** kỳ kế toán, rồi cấm sửa chứng từ đã chốt.
- **Thu tiền** một khoản đã được ủy quyền, với yêu cầu không thu trùng.
- **Xuất báo cáo** chạy nhiều phút và theo dõi khi hoàn thành.

Nếu đơn thuần dùng `PUT /orders/{id}` với body `{"status":"cancelled"}` cho mọi trường hợp, API dễ làm mất thông tin về **ý định nghiệp vụ**, **quy tắc chuyển trạng thái**, **hậu quả nhiều bước** và **quyền thực hiện**.

Ngược lại, nếu biến mọi thao tác thành `POST /doSomething`, API đánh mất lợi ích của **mô hình tài nguyên**, cách định danh bằng URI và ngữ nghĩa HTTP. Bài học này trình bày một cách cân bằng: **tìm tài nguyên và kết quả của nghiệp vụ trước, sau đó chọn cách biểu diễn hành động**.

### Phân biệt ba tầng

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tài nguyên (resource)** | Thứ gì cần có danh tính, trạng thái và vòng đời? | `/orders/ORD-42`, `/reservations/RSV-81` |
| **Thao tác nghiệp vụ (business operation)** | Bên gọi muốn thay đổi hoặc tính toán điều gì? | Hủy đơn, duyệt hoàn tiền, giữ hàng |
| **Biểu diễn qua HTTP** | Method, URI, body và status biểu đạt hợp đồng ra sao? | `POST /orders/ORD-42/cancellation-requests` |

**REST theo hướng tài nguyên không có nghĩa mọi nghiệp vụ phải là cập nhật một cột trạng thái.** HTTP cũng không cấm URI diễn đạt hành động. Điều quan trọng là thiết kế có quy tắc, ngữ nghĩa đúng và dễ tiến hóa.

## 2. Bắt đầu từ ý định, điều kiện và kết quả

Trước khi chọn URI, cần mô tả một thao tác bằng những yếu tố sau:

1. **Ý định:** người gọi muốn hệ thống làm gì? Ví dụ: hủy đơn chứ không chỉ “đổi status”.
2. **Đối tượng:** thao tác tác động vào tài nguyên nào? Một đơn hay nhiều đơn?
3. **Điều kiện trước:** ai được phép gọi, trạng thái hiện tại phải là gì, cần điều kiện về phiên bản không?
4. **Tác dụng phụ:** thay đổi dữ liệu nào, có hoàn tiền, giữ/nhả hàng, phát sự kiện hay gọi đối tác không?
5. **Ranh giới hoàn tất:** response thành công xác nhận yêu cầu đã được chấp nhận hay thao tác đã thực hiện xong?
6. **Kết quả cần theo dõi:** có ID, URI, trạng thái tiến trình, lịch sử quyết định hoặc bằng chứng kiểm toán không?
7. **Khả năng gửi lại:** nếu timeout sau khi server đã xử lý, client có cách tránh thực hiện trùng không?

Ví dụ `CancelOrder` được mô tả:

> Chỉ chủ đơn hoặc bộ phận vận hành được yêu cầu hủy. Đơn đã giao thì không thể hủy; đơn chưa giao có thể cần trả lại phần tồn kho đã giữ, còn đơn đã thu tiền có thể cần quy trình hoàn tiền. Client cần nhận biết yêu cầu bị từ chối, đang xử lý hay đã hoàn tất và không được tạo hai lần hoàn tiền khi retry.

Mô tả đó cho thấy một field `status` là **biểu diễn của trạng thái**, còn `CancelOrder` là **ý định kích hoạt quy tắc và hậu quả**.

## 3. Ba mẫu biểu diễn thao tác thường dùng

Không có một kiểu URI duy nhất phù hợp mọi hệ thống. Có thể cân nhắc ba mẫu:

| Mẫu | Ý tưởng | Ví dụ | Phù hợp khi |
| --- | --- | --- | --- |
| **A. Cập nhật tài nguyên** | Thay đổi representation bằng PUT/PATCH | `PATCH /v1/orders/ORD-42` | Thay đổi trường hoặc trạng thái có ngữ nghĩa rõ, không cần một đối tượng thao tác riêng |
| **B. Tạo tài nguyên biểu diễn hành động/kết quả** | POST tạo một thực thể nghiệp vụ có URI, trạng thái hoặc lịch sử | `POST /v1/orders/ORD-42/cancellation-requests` | Cần theo dõi yêu cầu, kiểm toán, kết quả, tác vụ bất đồng bộ |
| **C. Endpoint thao tác rõ tên** | POST tới một action endpoint | `POST /v1/orders/ORD-42:cancel` | Hành động chuyên biệt, khó tìm ra tài nguyên tự nhiên và không cần theo dõi đối tượng thao tác riêng |

Các ví dụ là **quy ước thiết kế minh họa**. Chuỗi `:cancel` không phải cú pháp hành động bắt buộc trong HTTP; nếu chọn kiểu này, nhóm thiết kế phải chuẩn hóa cách đặt tên và mô tả trong OpenAPI. Một số tổ chức dùng `/orders/{id}/cancel` hoặc `/orders/{id}/actions/cancel` thay thế.

### Cây quyết định thực hành

~~~mermaid
flowchart TD
    A["Mô tả ý định nghiệp vụ"] --> B{"Có thực thể kết quả/yêu cầu<br/>cần định danh và theo dõi?"}
    B -- "Có" --> C["POST tạo tài nguyên nghiệp vụ<br/>/orders/{id}/cancellation-requests"]
    B -- "Không" --> D{"Chỉ cập nhật biểu diễn<br/>của tài nguyên theo quy tắc rõ?"}
    D -- "Có" --> E["PUT/PATCH tài nguyên hiện tại"]
    D -- "Không" --> F["POST action endpoint rõ nghĩa"]
    C --> G["Chốt response, trạng thái,<br/>idempotency và quyền"]
    E --> G
    F --> G
~~~

Cây quyết định là **heuristic**, không thay cho việc xem xét tác dụng phụ, tính nguyên tử, cách đọc trạng thái và nhu cầu của client.

## 4. Mẫu A: Cập nhật tài nguyên bằng PUT hoặc PATCH

Với một thay đổi đơn giản mà client được phép quyết định trạng thái mới, có thể dùng **PUT/PATCH** và biểu diễn trạng thái trực tiếp.

Ví dụ cập nhật ghi chú của đơn hàng:

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"deliveryNote":"Giao trong giờ hành chính"}
~~~

Server kiểm tra quyền, điều kiện phiên bản và quy tắc trường được sửa, sau đó có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v8"

{
  "id":"ORD-42",
  "status":"confirmed",
  "deliveryNote":"Giao trong giờ hành chính"
}
~~~

Ở đây, **PATCH** hợp lý vì client mô tả **phần thay đổi của representation**. `If-Match` với ETag giúp bảo vệ trước cập nhật ghi đè trên phiên bản cũ; khi điều kiện không thỏa, phản hồi phù hợp là **412 Precondition Failed**.

### Khi cập nhật trạng thái là hợp lý

Ví dụ một thiết bị có thuộc tính `enabled` được quản trị viên bật/tắt, và hợp đồng quy định hành động đó chỉ điều chỉnh chính thuộc tính:

~~~http
PATCH /v1/devices/DEV-08 HTTP/1.1
Content-Type: application/merge-patch+json

{"enabled":false}
~~~

Nếu việc tắt thiết bị chỉ là cập nhật một trạng thái được phép, không tạo một yêu cầu cần theo dõi riêng, PATCH có thể rõ ràng.

### Khi cập nhật trạng thái gây hiểu nhầm

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"cancelled"}
~~~

Nếu hủy đơn còn cần **giải phóng tồn kho, tính phí hủy, hoàn tiền, gửi thông báo**, endpoint trên dễ gợi ý rằng client được tự do ghi trường `status`. Thực tế server phải kiểm tra và thực hiện một **chuyển trạng thái có quy tắc**.

Không phải cứ có tác dụng phụ là PATCH sai. Nhưng nếu người dùng cần khởi tạo một **quy trình độc lập**, có lý do, kết quả, thời gian xử lý và lịch sử, biểu diễn nó thành tài nguyên hoặc hành động riêng có thể rõ nghĩa hơn.

### PUT và PATCH không tương đương

- **PUT** yêu cầu tạo hoặc thay thế trạng thái của tài nguyên tại URI đích theo representation gửi lên; method này **idempotent theo ngữ nghĩa HTTP**.
- **PATCH** áp dụng một tập thay đổi được mô tả trong patch document. PATCH **không mặc định idempotent**; ý nghĩa còn phụ thuộc loại patch và logic phía server.
- **POST** có thể kích hoạt xử lý theo ngữ nghĩa của tài nguyên đích; **không mặc định idempotent**.

Chẳng hạn, PATCH với phép tăng `quantity += 1` có thể làm tăng thêm mỗi lần retry, còn PATCH gán `quantity = 5` thường có hiệu ứng lặp ổn định nếu không có tác dụng phụ khác.

## 5. Mẫu B: Biến hành động thành tài nguyên có danh tính

Nhiều nghiệp vụ có kết quả tự nhiên là một **yêu cầu**, **bằng chứng**, **giao dịch**, **lượt giữ hàng**, **lệnh xuất báo cáo** hoặc **công việc (job)**. Trong trường hợp đó, tạo tài nguyên thường là cách biểu diễn giàu thông tin và dễ tích hợp.

### 5.1. Yêu cầu hủy đơn

~~~http
POST /v1/orders/ORD-42/cancellation-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: cancel-ord42-attempt-1

{
  "reason":"CUSTOMER_REQUEST",
  "comment":"Khách thay đổi địa chỉ nhận"
}
~~~

Nếu server **đã tạo một tài nguyên yêu cầu hủy** với danh tính riêng, ngay cả khi việc hủy thực tế còn chờ duyệt, có thể trả **201 Created**:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42/cancellation-requests/CR-09
Content-Type: application/json

{
  "id":"CR-09",
  "orderId":"ORD-42",
  "state":"pending_review",
  "reason":"CUSTOMER_REQUEST"
}
~~~

Client có thể tiếp tục:

~~~http
GET /v1/orders/ORD-42/cancellation-requests/CR-09 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Ở đây:

- **201** xác nhận **tài nguyên cancellation request đã được tạo**.
- `pending_review` là trạng thái **nghiệp vụ của yêu cầu hủy**.
- 201 **không** có nghĩa đơn hàng đã hủy xong.
- Nếu chỉ mới tiếp nhận một công việc mà **chưa tạo tài nguyên kết quả tương ứng**, có thể cân nhắc **202 Accepted** và một cách truy vấn tiến trình theo hợp đồng.

Điểm quan trọng là phải ghi rõ **đối tượng nào đã được tạo** và **điều gì còn chờ xử lý**.

### 5.2. Hoàn tiền như một tài nguyên

Một khoản hoàn tiền có số tiền, lý do, thời điểm, trạng thái, mã đối soát và lịch sử xử lý. Vì vậy nó có danh tính riêng:

~~~http
POST /v1/payments/PAY-52/refunds HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: refund-pay52-case18

{"amountMinor":250000,"currency":"VND","reason":"RETURNED_ITEM"}
~~~

Ví dụ nếu hệ thống đã tạo **yêu cầu hoàn tiền RF-18**:

~~~http
HTTP/1.1 201 Created
Location: /v1/payments/PAY-52/refunds/RF-18
Content-Type: application/json

{
  "id":"RF-18",
  "paymentId":"PAY-52",
  "state":"processing",
  "amountMinor":250000,
  "currency":"VND"
}
~~~

Yêu cầu hoàn tiền được tạo không đồng nghĩa tiền đã về tài khoản khách. Client theo dõi `state` và xử lý các trạng thái cuối theo hợp đồng. Số tiền cần có quy tắc rõ ràng về **đơn vị nhỏ nhất của tiền tệ**, làm tròn, tiền tệ và giới hạn hoàn nhiều lần.

### 5.3. Giữ hàng là một tài nguyên độc lập

Thay vì endpoint trừ trực tiếp số lượng tồn:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: application/json

{"sku":"BOOK-42","quantity":2,"orderId":"ORD-42"}
~~~

Hệ thống có thể trả một tài nguyên `/v1/inventory-reservations/RSV-81` với `expiresAt`, `state` và cách giải phóng. Mô hình này làm rõ **lượt giữ hàng có vòng đời riêng**: tạo, hết hạn, được tiêu thụ hoặc giải phóng.

### 5.4. Job cho tác vụ mất nhiều thời gian

Xuất báo cáo thường không phù hợp một request đồng bộ kéo dài vài phút:

~~~http
POST /v1/report-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: report-2026-11-tenant81

{"reportType":"monthly-sales","period":"2026-11"}
~~~

Nếu job resource đã được lưu bền vững, response **201** có thể trả `Location: /v1/report-jobs/JOB-19` và `state: queued`. Nếu API chỉ xác nhận request đã được **chấp nhận xử lý** mà chưa tạo resource ngay, có thể trả **202** với URI/status monitor khi thích hợp.

Ví dụ truy vấn job:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"JOB-19",
  "state":"succeeded",
  "resultUrl":"/v1/reports/REP-19"
}
~~~

**GET job thành công** có thể trả 200 ngay cả khi body chứa `state: failed` cho tác vụ nền trước đó. HTTP status mô tả **kết quả của request GET**, còn `state` mô tả **kết quả nghiệp vụ của job**.

## 6. Mẫu C: Endpoint thao tác với động từ rõ nghĩa

Không phải mọi hành động đều cần một tài nguyên yêu cầu riêng. Khi nghiệp vụ là lệnh rõ ràng, có thể dùng **POST đến action endpoint**.

Ví dụ:

~~~http
POST /v1/invoices/INV-81:finalize HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: finalize-inv81-1

{"expectedVersion":7}
~~~

Nếu chốt hóa đơn hoàn tất và API muốn trả biểu diễn mới:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "invoice-v8"

{"id":"INV-81","state":"finalized","version":8}
~~~

Hoặc nếu thao tác hoàn tất và không cần body, **204 No Content** là lựa chọn phù hợp.

### Ưu điểm

- Tên operation diễn đạt **ý định**: `finalize`, `approve`, `reject`, `publish`.
- Có nơi riêng để kiểm tra quyền và validation cho từng hành động.
- Có thể quy định input đặc thù như `reason`, `approvalCode` hoặc `expectedVersion`.
- Tránh cho client tùy ý viết các trạng thái mà chỉ server mới có quyền quyết định.

### Giới hạn

- Dễ tạo rất nhiều đường dẫn không nhất quán nếu không có quy ước tên.
- POST không mặc định idempotent; retry phải được thiết kế.
- Lịch sử thao tác khó truy vấn hơn nếu server không tạo tài nguyên/kết quả riêng.
- Khi action chạy lâu, phải bổ sung trạng thái theo dõi thay vì để client chờ vô hạn.

### Đặt URI action như thế nào?

Có thể lựa chọn một quy ước rồi duy trì nhất quán:

| Quy ước | Ví dụ |
| --- | --- |
| Hậu tố hành động | `POST /v1/invoices/INV-81:finalize` |
| Segment hành động | `POST /v1/invoices/INV-81/finalize` |
| Nhóm hành động | `POST /v1/invoices/INV-81/actions/finalize` |

Không nên trộn tùy hứng cả ba trong một API. Với kiểu segment `/finalize`, tài liệu cần làm rõ đó là **đích xử lý POST** chứ không nhất thiết là một tài nguyên có thể GET. Cần chú ý định tuyến và ký tự đặc biệt nếu dùng dấu hai chấm `:`; không phải mọi framework hoặc gateway có cùng quy tắc route.

## 7. Chọn giữa cập nhật trạng thái và thực thi chuyển trạng thái

Một ứng dụng có thể đọc đơn hàng với:

~~~json
{
  "id":"ORD-42",
  "state":"awaiting_payment",
  "totalMinor":450000,
  "currency":"VND"
}
~~~

Nhưng nếu client yêu cầu `{"state":"paid"}`, liệu có đồng nghĩa server đã xác minh tiền thực sự được thu? Không. **Trạng thái được lưu** nên là kết quả của hành động hợp lệ, không phải một chuỗi bất kỳ client tự đặt.

### Mô hình máy trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> paid: capture payment
    confirmed --> cancelled: cancel
    paid --> fulfilling: start fulfillment
    fulfilling --> shipped: dispatch
    shipped --> delivered: confirm delivery
~~~

Sơ đồ minh họa một luồng đơn hàng; không phải mọi hệ thống đều có cùng trạng thái hay chính sách hủy. Với mỗi transition, cần xác định:

- **From state → to state** hợp lệ.
- **Ai được thực hiện** và cần điều kiện xác minh nào.
- **Thao tác có thể gửi lại** mà không tạo tác dụng phụ mới không.
- **Dữ liệu đầu vào** bổ sung: lý do, mã xác nhận, phiên bản, thông tin thanh toán.
- **Tác dụng phụ**: phát event, giữ/nhả hàng, gửi yêu cầu đến nhà vận chuyển.
- **Kết quả**: hoàn tất ngay, đang chờ hay bị từ chối.

Ví dụ bảng transition:

| Operation | Trạng thái cho phép | Kết quả | Điều cần bảo đảm |
| --- | --- | --- | --- |
| `ConfirmOrder` | `draft` | `confirmed` | Kiểm tra dữ liệu đơn |
| `CancelOrder` | `draft`, `confirmed` | `cancelled` hoặc `cancellation_pending` | Đúng quyền, không nhả hàng/hoàn tiền trùng |
| `CapturePayment` | `authorized` | `captured` | Không thu tiền hai lần |
| `DispatchShipment` | `ready_to_ship` | `shipped` | Có bằng chứng giao hàng, không tạo hai nhãn vận chuyển ngoài ý muốn |

Nếu chỉ cập nhật field `state` không thể diễn đạt đầy đủ các điều kiện trên, một **action endpoint** hoặc **tài nguyên giao dịch/yêu cầu** thường hợp lý hơn.

## 8. Thiết kế method và status code theo kết quả thực

Khi đặt một URI mới, phải chọn **HTTP method** theo ngữ nghĩa thay vì chỉ vì tên operation nghe giống CRUD.

| Tình huống | Method/response thường phù hợp | Ý nghĩa |
| --- | --- | --- |
| Đọc trạng thái của yêu cầu duyệt | **GET** → **200 OK** | Truy vấn không được tự phát sinh thay đổi nghiệp vụ có chủ ý |
| Sửa thuộc tính tài nguyên | **PATCH/PUT** → **200/204** | Thay đổi đã hoàn tất, có/không có representation |
| Tạo yêu cầu hoàn tiền có ID mới | **POST** → **201 Created** | Tài nguyên yêu cầu đã tồn tại; có thể cung cấp `Location` |
| Chạy action và hoàn tất ngay, trả kết quả | **POST** → **200 OK** | Action hoàn tất và có body |
| Chạy action hoàn tất, không cần body | **POST** → **204 No Content** | Action hoàn tất, không có response body |
| Yêu cầu tác vụ được tiếp nhận để chạy sau | **POST** → **202 Accepted** | Chưa cam kết tác vụ đã hoàn tất |
| Method truy cập không tồn tại hoặc sai quyền | **404/403** tùy chính sách | Tài nguyên/quyền không hợp lệ theo hợp đồng |
| Chuyển trạng thái xung đột trạng thái hiện tại | **409 Conflict** | Trạng thái hiện tại không cho phép yêu cầu |
| Điều kiện `If-Match` không khớp | **412 Precondition Failed** | Client cần đọc lại phiên bản |
| Dữ liệu có cú pháp hợp lệ nhưng sai quy tắc validation | **422 Unprocessable Content** hoặc mã được quy ước | Client cần sửa input |

**201 khác 202:** Nếu server đã **tạo resource yêu cầu/operation**, 201 mô tả việc tạo resource đó, kể cả khi nghiệp vụ còn `pending`. Nếu chỉ nhận request và chưa hoàn tất công việc, 202 diễn đạt sự chấp nhận xử lý. API phải nêu rõ **tài nguyên nào được tạo**, không dùng hai mã tùy ý.

**204 không có body**. Nếu trả JSON `{"success":true}` thì phải chọn response phù hợp có body, thường là 200.

### Không đặt hành động gây thay đổi trên GET

Ví dụ không nên làm:

~~~http
GET /v1/orders/ORD-42/cancel HTTP/1.1
Host: api.example.com
~~~

Theo ngữ nghĩa HTTP, **GET là safe**: client, cache, prefetcher hoặc crawler có thể gửi GET với kỳ vọng không gây thay đổi trạng thái do người dùng yêu cầu. Một URI `GET /cancel` có tác dụng hủy đơn là nguy hiểm. Nên dùng POST action hoặc tạo cancellation resource; nếu chỉ cần hiển thị điều kiện hủy, GET có thể trả thông tin **khả năng hủy** mà không thực hiện hủy.

## 9. Đầu vào và body của thao tác nghiệp vụ

URI nên xác định **đích** và **ý định chủ đạo**; body mang các tham số nghiệp vụ cần thiết. Không nhồi payload lớn hoặc dữ liệu nhạy cảm vào query string.

Ví dụ đề nghị duyệt hồ sơ:

~~~http
POST /v1/applications/APP-84:approve HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: approve-app84-rev2
If-Match: "application-v12"

{
  "decisionReason":"DOCUMENTS_VERIFIED",
  "reviewerNote":"Thông tin hợp lệ"
}
~~~

Hợp đồng cần mô tả:

| Trường/điều kiện | Cần chốt |
| --- | --- |
| `decisionReason` | Giá trị hợp lệ, ý nghĩa của từng mã lý do |
| `reviewerNote` | Tối đa bao nhiêu ký tự, có chứa PII không |
| `If-Match` | Phiên bản được duyệt có phải phiên bản vừa xem không |
| `Idempotency-Key` | Phạm vi, thời hạn lưu khóa, cách xử lý key trùng |
| Quyền duyệt | Ai có role/scope được duyệt hồ sơ này |
| Kết quả | Duyệt xong ngay hay gửi chờ một bước xác minh khác |

### Chú ý URI cho thao tác nhạy cảm

Không đưa **token, mã OTP, số thẻ, mật khẩu, mã bí mật hoặc thông tin riêng tư** vào path/query, vì URI có thể xuất hiện trong logs, lịch sử trình duyệt hoặc các hệ thống quan sát. Dữ liệu nhạy cảm cần đi qua kênh đã xác thực và được bảo vệ; body không mặc nhiên an toàn nếu không có TLS và quyền truy cập đúng.

## 10. Idempotency và lỗi sau khi server đã xử lý

Một thao tác như **duyệt**, **chốt sổ**, **giữ hàng**, **thu tiền** có thể đã thực hiện thành công trước khi client nhận response. Khi gateway timeout, việc tự gửi lại POST với một yêu cầu mới có thể gây tác dụng phụ lần hai.

### Tình huống thu tiền

~~~mermaid
sequenceDiagram
    participant C as OrderService
    participant A as Payment API
    participant P as Nhà cung cấp thanh toán
    C->>A: POST /payments/PAY-52:capture (key K)
    A->>P: Capture giao dịch
    P-->>A: Capture thành công
    A--xC: Response bị mất
    C->>A: Retry với key K
    A-->>C: Trả lại kết quả cùng ý định
~~~

Để sơ đồ hoạt động đúng, Payment API và bên cung cấp thanh toán cần thực sự hỗ trợ **định danh chống trùng** hoặc cách tra cứu giao dịch. Chỉ gửi một header idempotency không tự tạo bảo đảm này.

### Các quy tắc tối thiểu

1. **Một ý định = một khóa ổn định**: client giữ lại `Idempotency-Key` hoặc `clientRequestId` khi retry cùng thao tác.
2. **Phạm vi khóa**: phân biệt tenant, consumer, operation và tài nguyên để tránh trả nhầm kết quả.
3. **Không tái sử dụng khóa với payload khác**: server nên phát hiện và trả lỗi theo hợp đồng.
4. **Xử lý cạnh tranh**: hai request cùng khóa đến đồng thời không được vượt qua một bước kiểm tra không nguyên tử rồi tạo tác dụng phụ trùng.
5. **Lưu kết quả và trạng thái**: server cần một ranh giới dữ liệu đủ tin cậy để tra cứu lần thực thi trước.
6. **Retry có giới hạn**: deadline, backoff, jitter và khả năng xác minh kết quả phải được quy định.

Với thao tác có tính idempotent theo ngữ nghĩa HTTP, response **không nhất thiết y hệt** ở mọi lần gọi. Ví dụ PUT tạo mới có thể trả 201 lần đầu và 200/204 khi cập nhật lại; thuộc tính idempotency nói về **hiệu ứng mong muốn**.

### Trường hợp cùng lệnh nhưng tác dụng phụ đã chạy

Nếu `ApproveApplication` kích hoạt gửi email, ghi audit và phát sự kiện, retry không nên tạo hai email không cần thiết hoặc hai dòng audit nghiệp vụ trùng. Có thể dùng **operation ID**, unique constraint, transactional outbox và consumer deduplication tùy kiến trúc. Một transaction database không tự kiểm soát được mọi hệ thống bên ngoài.

## 11. Workflow dài và xử lý bất đồng bộ

Một số thao tác khó quy về CRUD vì thực tế là **quy trình nhiều bước**, không phải một thao tác nguyên tử ngắn:

~~~mermaid
flowchart LR
    R["Yêu cầu hủy đơn"] --> V["Kiểm tra điều kiện"]
    V --> I["Giải phóng giữ hàng"]
    I --> P["Xử lý hoàn tiền"]
    P --> N["Thông báo và kết thúc"]
~~~

Nếu mất vài phút, không nên giữ kết nối HTTP mãi chỉ để chờ toàn bộ workflow. Có thể tạo một **operation resource**:

~~~http
POST /v1/orders/ORD-42/cancellation-requests HTTP/1.1
Content-Type: application/json

{"reason":"CUSTOMER_REQUEST"}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-42/cancellation-requests/CR-09
Content-Type: application/json

{
  "id":"CR-09",
  "state":"processing",
  "orderId":"ORD-42"
}
~~~

Sau đó:

~~~http
GET /v1/orders/ORD-42/cancellation-requests/CR-09 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"CR-09",
  "state":"succeeded",
  "resultingOrderState":"cancelled"
}
~~~

Hợp đồng cần công bố:

- Những trạng thái nào tồn tại: `queued`, `running`, `succeeded`, `failed`, `cancelled`...
- Khi nào có thể đọc kết quả, cách polling, thời hạn lưu operation resource.
- Nếu thất bại giữa các bước, có cơ chế bù trừ/đối soát hay can thiệp thủ công không.
- Việc retry tạo lại yêu cầu có tạo hai workflow hay không.
- Consumer được nhận webhook/event nào, có thể mất/lặp/đến sai thứ tự không.
- Một response thành công xác nhận **đã tạo yêu cầu**, **đã tiếp nhận**, hay **đã hoàn tất toàn bộ nghiệp vụ**.

**Status code và trạng thái workflow là hai lớp khác nhau**. Ví dụ `GET .../CR-09` nhận HTTP 200 cùng `"state":"failed"` nghĩa là **lần GET đã thành công**, còn workflow trước đó thất bại.

## 12. Xử lý hàng loạt và thao tác trên nhiều tài nguyên

Nhiều nghiệp vụ là thao tác trên một **tập tài nguyên**: duyệt 500 hồ sơ, khóa 2.000 tài khoản, đồng bộ 10.000 SKU hoặc tái tính giá nhiều mặt hàng.

Một mẫu phù hợp là tạo **batch operation**:

~~~http
POST /v1/batch-approval-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: approve-batch-2026-11-27

{
  "applicationIds":["APP-81","APP-82","APP-83"],
  "reason":"POLICY_CHECK_PASSED"
}
~~~

Nếu tài nguyên job đã được tạo, response 201 có thể trả `Location: /v1/batch-approval-jobs/JOB-44`. Client tra cứu trạng thái và kết quả từng phần:

~~~json
{
  "id":"JOB-44",
  "state":"completed_with_errors",
  "total":3,
  "succeeded":2,
  "failed":1,
  "results":[
    {"applicationId":"APP-81","state":"approved"},
    {"applicationId":"APP-82","state":"approved"},
    {"applicationId":"APP-83","state":"rejected","reason":"OUTDATED_VERSION"}
  ]
}
~~~

Các kết quả trên là **mẫu dữ liệu nghiệp vụ do API tự định nghĩa**, không phải trạng thái HTTP tiêu chuẩn. Cần nói rõ **tính nguyên tử**: toàn bộ batch thành công hoặc rollback, hay chấp nhận thành công từng phần? Có giới hạn batch size, thứ tự xử lý, quota, quyền truy cập và cách retry từng phần không?

Không nên tự động dùng **207 Multi-Status** cho mọi API batch; mã đó có ngữ cảnh chuẩn riêng trong WebDAV và thường không cần thiết nếu API đã mô hình hóa kết quả batch rõ ràng bằng job resource và schema JSON.

## 13. Mô hình URI không nên sao chép sơ đồ database

Mục tiêu thiết kế URI là cung cấp **định danh ổn định và dễ hiểu cho consumer**, không phơi bày tên bảng nội bộ.

### 13.1. Các ví dụ nên ưu tiên

| Nhu cầu | Biểu diễn gợi ý | Giải thích |
| --- | --- | --- |
| Xem đơn hàng | `GET /v1/orders/ORD-42` | Tài nguyên đơn hàng có ID |
| Thay ghi chú | `PATCH /v1/orders/ORD-42` | Thay đổi representation |
| Gửi yêu cầu hủy | `POST /v1/orders/ORD-42/cancellation-requests` | Yêu cầu hủy có danh tính, trạng thái và lịch sử |
| Xem yêu cầu hủy | `GET /v1/orders/ORD-42/cancellation-requests/CR-09` | Theo dõi tài nguyên thao tác |
| Thu tiền đã ủy quyền | `POST /v1/payments/PAY-52/captures` | Bản ghi capture có thể cần đối soát |
| Chốt kỳ kế toán | `POST /v1/accounting-periods/PER-11:close` | Lệnh rõ nghĩa nếu không cần resource tác vụ riêng |
| Xuất báo cáo | `POST /v1/report-jobs` | Tác vụ dài có trạng thái và kết quả |
| Xem báo cáo đã tạo | `GET /v1/reports/REP-19` | Tài nguyên đầu ra có URI riêng |

Các đường dẫn là **phương án minh họa**. Trong thiết kế thực tế, cần chọn quy tắc đặt tên số ít/số nhiều, phiên bản, phân cấp và canonical URI nhất quán.

### 13.2. URI ngắn, ổn định, không phụ thuộc trạng thái

Tránh URI kiểu `/orders/pending/ORD-42` nếu đơn hàng có thể chuyển sang `shipped` vì trạng thái thay đổi sẽ kéo theo đường dẫn thay đổi hoặc khiến URI cũ có ý nghĩa khó hiểu. URI `/orders/ORD-42` định danh đơn hàng ổn định, còn body biểu diễn trạng thái hiện tại.

### 13.3. Phân cấp chỉ khi quan hệ thực sự có ý nghĩa

`/orders/ORD-42/cancellation-requests/CR-09` cho biết yêu cầu hủy thuộc đơn này. Nhưng nếu yêu cầu hủy cần được truy xuất độc lập bởi nhiều hệ thống, có thể cấp canonical URI dạng `/cancellation-requests/CR-09`, còn quan hệ với đơn hàng thể hiện qua `orderId` hoặc liên kết.

Không nên xây dựng path sâu kiểu:

~~~text
/companies/{companyId}/branches/{branchId}/customers/{customerId}/orders/{orderId}/actions/{actionId}/attempts/{attemptId}
~~~

chỉ vì các bảng có quan hệ khóa ngoại. URI quá sâu khó ổn định khi cấu trúc tổ chức thay đổi và khó tái sử dụng tài nguyên từ ngữ cảnh khác.

## 14. Tính khám phá: cho client biết hành động nào hợp lệ

Một API nhiều trạng thái có thể giúp consumer hiểu **hành động hiện được phép** thay vì buộc họ đoán dựa vào chuỗi trạng thái.

Ví dụ một representation có liên kết hành động:

~~~json
{
  "id":"ORD-42",
  "state":"confirmed",
  "links":{
    "self":"/v1/orders/ORD-42",
    "cancellationRequests":"/v1/orders/ORD-42/cancellation-requests"
  },
  "availableActions":["request_cancellation"]
}
~~~

`availableActions` ở đây là **trường do API tự định nghĩa**, không phải cơ chế HTTP tự phát sinh. Việc trả liên kết và hành động có thể giúp client hiển thị tùy chọn hợp lệ, nhưng **server vẫn phải kiểm tra quyền và trạng thái vào thời điểm thực thi**. Dữ liệu đọc trước đó có thể đã cũ, và hai client có thể cùng thao tác.

Không nên để UI là nơi duy nhất chặn thao tác sai: một client khác vẫn có thể gọi trực tiếp endpoint.

## 15. Bảo mật, độ tin cậy, hiệu năng và tương thích

### 15.1. Bảo mật theo hành động

Một người được phép **đọc đơn** chưa chắc được phép **hủy đơn** hoặc **hoàn tiền**. Nếu action nằm trong một endpoint ghi tổng quát quá rộng, rất dễ cho phép cập nhật trường nhạy cảm ngoài ý muốn.

Với từng operation cần quy định:

- Authentication và scope/role cụ thể.
- Phân quyền theo **tài nguyên và tenant**; không tin ID trong URI là bằng chứng có quyền.
- Tham số nào được client cung cấp, trường nào chỉ server tính.
- Audit trail: ai yêu cầu, ai duyệt, lý do, timestamp và kết quả.
- Chống replay, chống giả mạo và bảo vệ bí mật; giới hạn lưu lượng đối với hành động nhạy cảm.

### 15.2. Độ tin cậy và nhất quán

Operation có thể thay đổi nhiều hệ thống. Ví dụ đóng đơn hàng và hoàn tiền qua nhà cung cấp thanh toán không nằm trong cùng một transaction database. Cần công bố **ranh giới thành công**, trạng thái trung gian, idempotency, cách đối soát và bù trừ nếu lỗi xảy ra.

Không để việc client thấy timeout dẫn đến suy luận “server chưa làm gì”. Với thao tác có tác dụng phụ, phải có cơ chế **tra cứu kết quả bằng operation ID hoặc request ID** khi response bị mất.

### 15.3. Hiệu năng

Một thao tác nghiệp vụ phức tạp có thể mất lâu do nhiều bước downstream. Đặt timeout ngắn rồi giữ HTTP request đồng bộ đến khi hết hạn không làm công việc nhanh hơn. Hãy cân nhắc:

- Trả **202** khi chỉ chấp nhận xử lý sau, có cách theo dõi rõ.
- Tạo resource công việc với **201** nếu job đã tồn tại ngay.
- Dùng **batch** có giới hạn thay vì hàng nghìn request nhỏ nếu phù hợp.
- Tách **latency tiếp nhận** khỏi **thời gian hoàn tất nghiệp vụ** và độ mới dữ liệu.
- Đặt quota, hàng đợi có giới hạn, backoff để tránh retry storm.

### 15.4. Tương thích khi phát triển API

Khi chuyển từ `PATCH /orders/{id}` sang action endpoint, đó có thể là **breaking change** đối với client cũ. Nên xác định:

1. Có thể duy trì endpoint cũ trong thời gian chuyển đổi không?
2. Thay đổi status code từ 200 sang 202 có khiến client tưởng thao tác đã hoàn tất không?
3. Thêm các trạng thái mới như `pending_review` có làm client cũ xử lý sai không?
4. Có cần phiên bản mới của operation, schema, SDK hoặc tài liệu tích hợp không?
5. Hành vi redirect/deprecation có đủ bảo đảm an toàn cho POST có tác dụng phụ không?

Quản lý phiên bản và tương thích **bao gồm cả ý nghĩa nghiệp vụ**, không chỉ thay đổi tên trường trong JSON.

## 16. Ví dụ đầy đủ: thiết kế API duyệt yêu cầu hoàn tiền

### 16.1. Bối cảnh

Một khách gửi yêu cầu hoàn tiền; bộ phận tài chính kiểm tra, duyệt hoặc từ chối. Một yêu cầu có số tiền, lý do, trạng thái, người duyệt và lịch sử riêng.

**Các tài nguyên:**

~~~text
GET  /v1/refund-requests/RR-91
GET  /v1/refund-requests/RR-91/decisions
POST /v1/refund-requests/RR-91/decisions
GET  /v1/refund-requests/RR-91/decisions/DEC-27
~~~

Ở thiết kế này, một lần **ra quyết định** được biểu diễn thành tài nguyên `decision`, để có audit và ID riêng.

### 16.2. Ra quyết định

~~~http
POST /v1/refund-requests/RR-91/decisions HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: decision-rr91-20261127
If-Match: "refund-request-v3"

{
  "outcome":"approved",
  "reasonCode":"MERCHANDISE_RETURNED"
}
~~~

Nếu quyết định đã được lưu thành resource:

~~~http
HTTP/1.1 201 Created
Location: /v1/refund-requests/RR-91/decisions/DEC-27
Content-Type: application/json

{
  "id":"DEC-27",
  "refundRequestId":"RR-91",
  "outcome":"approved",
  "state":"recorded"
}
~~~

**Bản ghi quyết định đã tạo** chưa nhất thiết đồng nghĩa giao dịch hoàn tiền ngoài hệ thống đã hoàn tất. Nếu duyệt khởi động workflow hoàn tiền, cần thêm `refund resource` hoặc operation status để theo dõi.

### 16.3. Kịch bản lỗi

| Tình huống | Hợp đồng nên xử lý |
| --- | --- |
| Request thiếu `outcome` | 400/422 cùng lỗi validation được mô tả |
| Người gọi thiếu quyền duyệt | 403; không tiết lộ dữ liệu nhạy cảm |
| Yêu cầu đã được duyệt trước đó | 409 hoặc trả kết quả idempotent cùng key theo chính sách |
| `If-Match` không khớp | 412; client cần đọc lại yêu cầu |
| Timeout sau khi đã ghi quyết định | Retry cùng key hoặc truy vấn decision ID, tránh quyết định trùng |
| Bên hoàn tiền bên ngoài lỗi | Theo dõi workflow và đối soát; không tuyên bố hoàn tiền xong khi chưa có bằng chứng |

### 16.4. Kiểm thử tích hợp nên có

- Hai người duyệt cùng lúc chỉ tạo kết quả hợp lệ theo quy tắc đồng thời.
- Client retry sau khi response 201 bị mất không sinh quyết định nghiệp vụ trùng.
- Người đọc được yêu cầu nhưng không có quyền duyệt không thể gọi POST.
- Quyết định “approved” không được tự xem là tiền đã hoàn nếu giao dịch thanh toán còn xử lý.
- Các response được kiểm tra đúng status, headers, schema và ranh giới nghiệp vụ.

## 17. Các sai lầm thiết kế thường gặp

| Cách làm | Vấn đề | Hướng cải thiện |
| --- | --- | --- |
| `GET /orders/{id}/cancel` thay đổi đơn | GET có ngữ nghĩa safe, có thể bị tự gọi | Dùng POST action hoặc resource yêu cầu hủy |
| `PATCH {"state":"paid"}` không có xác minh thanh toán | Client tự đặt trạng thái không có bằng chứng | Dùng operation capture/confirm và trả trạng thái được server xác nhận |
| `POST /execute` với body `{"action":"x"}` cho mọi nghiệp vụ | Hợp đồng lẫn nhiều quyền, schema và kết quả | Tách method/URI theo miền và action cụ thể |
| `POST /cancel` không có ID đơn trong URI/body rõ ràng | Đích thao tác mơ hồ | Dùng URI nêu tài nguyên đích hoặc body có định danh được kiểm tra |
| Trả 200 ngay khi chỉ đưa job vào hàng đợi, không có status monitor | Client hiểu nhầm xử lý đã hoàn tất | 202 hoặc resource job phù hợp, tài liệu cách theo dõi |
| Trả 201 nhưng không nói resource nào đã tạo | Client không biết tiếp tục ở đâu | Cung cấp Location và schema/ID rõ |
| POST có tác dụng phụ retry tự động vô hạn | Tạo giao dịch trùng và khuếch đại tải | Idempotency, trạng thái, retry có giới hạn |
| Sử dụng một field `status` với hàng chục giá trị không công bố | Client không biết chuyển trạng thái hay xử lý lỗi | Định nghĩa state machine và hợp đồng từng operation |
| URI lồng quá sâu theo quan hệ bảng | Khó bảo trì, dễ đổi URI khi cấu trúc nội bộ thay đổi | Chọn URI ổn định và mối quan hệ thực sự có ý nghĩa |

## 18. Bài tập tự kiểm tra

**Bài 1 — Tắt/bật thông báo.** Một user có trường `emailNotificationsEnabled`; thay đổi chỉ là gán true/false. Chọn cập nhật tài nguyên hay action riêng?

**Bài 2 — Hủy đơn có hoàn tiền.** Client gọi hủy đơn và quy trình hoàn tiền có thể kéo dài nhiều phút. Thiết kế URI, request body, response, ID theo dõi và cách retry ra sao?

**Bài 3 — Duyệt hồ sơ.** Vì sao cho client PATCH trực tiếp `state: approved` có thể không diễn đạt hết nghiệp vụ? Khi nào nên có resource `decision`?

**Bài 4 — POST và GET.** Một developer đề xuất `GET /v1/invoices/INV-81/finalize` để “dễ thử bằng trình duyệt”. Điều gì sai về ngữ nghĩa HTTP?

**Bài 5 — Batch.** Một API duyệt 1.000 hồ sơ trả 202. Client cần thêm hợp đồng gì để biết từng hồ sơ thành công hay thất bại?

### Gợi ý lời giải

1. **PATCH** thuộc tính có thể đủ, nếu không có workflow độc lập và server xác minh quyền.
2. Có thể **POST /orders/{id}/cancellation-requests** rồi tạo yêu cầu với ID/Location, theo dõi trạng thái; dùng **idempotency key** và đối soát hoàn tiền. Nếu chỉ chấp nhận công việc, 202 cần status monitor.
3. Duyệt có thể yêu cầu quyền, bằng chứng, ghi lịch sử, xử lý đồng thời và nhiều hậu quả. `decision` phù hợp khi cần audit/truy vấn quyết định như một đối tượng riêng.
4. GET phải **safe**, không được chủ động tạo tác dụng phụ nghiệp vụ như chốt hóa đơn. Cần POST hoặc mô hình resource phù hợp.
5. Cần **operation/job ID**, endpoint tra cứu, trạng thái cuối và kết quả theo từng hồ sơ; làm rõ xử lý từng phần, retry và idempotency.

## 19. Checklist trước khi công bố hợp đồng API

- [ ] Đã mô tả **ý định nghiệp vụ, đối tượng, điều kiện trước, tác dụng phụ và kết quả cuối**.
- [ ] Đã chọn có chủ đích giữa **PUT/PATCH tài nguyên**, **POST tạo tài nguyên yêu cầu/giao dịch** và **POST action endpoint**.
- [ ] GET/HEAD không được dùng để thực hiện thay đổi nghiệp vụ có chủ ý.
- [ ] URI ổn định, dễ hiểu, đặt tên nhất quán và không phơi bày cấu trúc DB không cần thiết.
- [ ] Trạng thái và quy tắc chuyển trạng thái được mô tả, server có validation và phân quyền tương ứng.
- [ ] Status code **200/201/202/204** phù hợp **ranh giới thực thi**; response body/Location đúng hợp đồng.
- [ ] Lỗi **409**, **412**, **422**, **429** và lỗi server được dùng khi thích hợp, với thông tin khắc phục đủ rõ.
- [ ] Những thao tác có tác dụng phụ hỗ trợ **idempotency hoặc cơ chế xác minh kết quả**, nhất là khi timeout.
- [ ] Có phương án xử lý workflow dài, tác vụ hàng loạt, kết quả từng phần và khôi phục sau lỗi.
- [ ] Hợp đồng nêu rõ bảo mật, latency, quota, giới hạn payload và yêu cầu quan sát vận hành.
- [ ] Thay đổi URI, hành vi, status và schema có kế hoạch **tương thích phiên bản**.
- [ ] Đã kiểm thử tình huống đồng thời, phản hồi bị mất, retry, quyền truy cập và thất bại sau khi hệ thống đã thay đổi.

---

**Ghi nhớ:** Khi nghiệp vụ khó quy về CRUD, hãy **mô hình hóa ý định và kết quả** trước rồi mới chọn URI. **PATCH/PUT** phù hợp cho thay đổi representation có quy tắc; **POST tạo resource** phù hợp khi yêu cầu, giao dịch hay job có danh tính và vòng đời; **POST action** phù hợp với lệnh chuyên biệt không cần resource thao tác riêng. Hợp đồng tích hợp tốt phải kết hợp **ngữ nghĩa HTTP, trạng thái nghiệp vụ, bảo mật, idempotency và khả năng theo dõi kết quả**, để consumer hiểu đúng điều gì đã xảy ra và có thể khôi phục an toàn khi gặp lỗi.
