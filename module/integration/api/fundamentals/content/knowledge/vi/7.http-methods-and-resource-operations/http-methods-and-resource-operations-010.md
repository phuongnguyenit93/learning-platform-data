# Lựa chọn method cho tạo mới, cập nhật, xóa và hành động nghiệp vụ

Khi thiết kế API tích hợp, lựa chọn `POST`, `PUT`, `PATCH` hay `DELETE` không chỉ là thói quen đặt tên endpoint. **HTTP method là một phần của hợp đồng hành vi:** client, thư viện HTTP, gateway, cache và các hệ thống trung gian có thể dựa vào ngữ nghĩa method để quyết định cách gửi, lặp lại, lưu cache hoặc xử lý lỗi. Chọn method không phù hợp có thể khiến ứng dụng tạo đơn trùng khi retry, ghi đè dữ liệu mới hoặc dùng thao tác “xóa” để che giấu một quy trình hủy phức tạp.

Bài học nằm trong chương **Ngữ nghĩa phương thức HTTP và thao tác tài nguyên** của module `INTEGRATION_API_FUNDAMENTALS`. Trong định hướng xem API là hợp đồng giao tiếp giữa các hệ thống, chúng ta sẽ học cách chọn method dựa trên **ai quyết định URI, ý nghĩa của thao tác, tính an toàn (safety), tính lặp lại không đổi kết quả (idempotency), vòng đời tài nguyên và yêu cầu tương thích**. Bài đồng thời xem xét bảo mật, độ tin cậy, hiệu năng và hành vi lỗi khi tích hợp qua mạng.

Các ví dụ dùng tài nguyên **đơn hàng**, **địa chỉ giao hàng**, **giữ hàng** và **yêu cầu hủy đơn**. Các quy tắc nghiệp vụ nêu trong ví dụ là giả định để học thiết kế; mỗi hệ thống thực tế phải xác nhận lại với consumer và chủ sở hữu nghiệp vụ.

## 1. HTTP method biểu đạt ý định, không phải tên hàm trong code

Trong một lời gọi HTTP, method và URI cùng nhau mô tả ý định của client:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{"shippingAddressId":"addr_19"}
```

Cả hai request đều nhắm vào cùng một URI, nhưng có ngữ nghĩa khác nhau: một request **đọc biểu diễn**, request kia **yêu cầu sửa một phần tài nguyên**. Cũng không nên hiểu mọi thao tác nghiệp vụ bắt buộc phải ánh xạ thành việc sửa một trường JSON; ví dụ yêu cầu hoàn tiền là hành động có điều kiện, quyền, kết quả và tác động phụ có thể cần một resource riêng.

### Tách bốn quyết định

Trước khi đặt endpoint, hãy trả lời:

1. **Resource là gì?** `order`, `shipment`, `payment`, hay `cancellation-request`?
2. **Client muốn gì?** Tạo resource mới, thay toàn bộ biểu diễn, sửa một phần, xóa resource, hay đề nghị một bước nghiệp vụ?
3. **Ai quyết định URI của resource mới?** Server tạo ID khi nhận POST, hay client đã biết URI đích và muốn PUT vào đó?
4. **Nếu client gửi lại cùng request thì điều gì phải xảy ra?** Chỉ một hiệu ứng nghiệp vụ, hay mỗi request chủ đích tạo một đối tượng/sự kiện mới?

Nếu chưa trả lời được bốn câu này, quyết định “dùng POST cho tất cả cho tiện” hoặc “mỗi thao tác CRUD một method” đều có thể sai.

## 2. Tổng quan các phương thức HTTP thường dùng

| Method | Mục đích theo ngữ nghĩa HTTP | Safe? | Idempotent? | Ứng dụng API thường gặp |
|---|---|---|---|---|
| `GET` | Lấy biểu diễn hiện tại của tài nguyên | Có | Có | Đọc một đơn hoặc danh sách đơn |
| `HEAD` | Giống GET về ngữ nghĩa, nhưng không có response body | Có | Có | Kiểm tra metadata, ETag, tồn tại |
| `OPTIONS` | Hỏi các tùy chọn giao tiếp cho tài nguyên/server | Có | Có | Khám phá khả năng, CORS preflight |
| `POST` | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa riêng | Không | Không mặc định | Tạo trong collection, gửi hành động, tạo job |
| `PUT` | Tạo hoặc thay thế trạng thái của resource tại URI đích bằng biểu diễn gửi lên | Không | Có | Thay thế resource biết trước URI; upsert có hợp đồng rõ |
| `PATCH` | Áp dụng một tập thay đổi đối với resource đích | Không | Không mặc định | Sửa một phần tài nguyên |
| `DELETE` | Yêu cầu xóa liên kết của URI với chức năng hiện tại / loại bỏ resource theo ngữ nghĩa server | Không | Có | Xóa một bản nháp, gỡ mapping hoặc resource |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái tài nguyên như mục đích của thao tác. Server vẫn có thể ghi log truy cập hoặc thống kê khi nhận GET/HEAD; tác động phụ nội bộ đó không biến GET thành phương thức “ghi dữ liệu nghiệp vụ”.

**Idempotent** nghĩa là hiệu ứng dự định trên server của **nhiều request giống hệt nhau** phải giống hiệu ứng của một request. Nó **không** có nghĩa mọi phản hồi đều giống nhau, không có audit log, hoặc request được bảo đảm thành công. Ví dụ DELETE lần đầu có thể trả `204`, lần sau có thể trả `404` mà vẫn giữ ngữ nghĩa idempotent vì resource đã không còn tồn tại tại URI đó.

Các method an toàn như GET/HEAD/OPTIONS vốn cũng idempotent. PUT và DELETE idempotent theo định nghĩa phương thức; POST và PATCH **có thể được thiết kế** để thao tác cụ thể mang tính idempotent nhưng không được mặc định như vậy.

### Idempotency đặc biệt quan trọng qua mạng

Giả sử server đã lưu đơn thành công nhưng phản hồi bị mất do mạng. Client không thể dựa vào timeout để suy ra thao tác chưa xảy ra. Nếu retry POST tạo đơn thiếu biện pháp chống trùng, hệ thống có thể tạo hai đơn; nếu retry PUT thay thế cùng một trạng thái mong muốn, hiệu ứng dự định thường vẫn là một tài nguyên ở trạng thái đó. Tuy vậy, **tính idempotent của method không thay thế kiểm soát cạnh tranh và quyền**.

## 3. Chọn collection URI và item URI trước khi chọn method

Một mô hình URI phổ biến:

```text
/v1/orders                      collection đơn hàng
/v1/orders/{orderId}            một đơn hàng cụ thể
/v1/orders/{orderId}/shipments  collection đợt giao thuộc đơn
/v1/orders/{orderId}/shipments/{shipmentId}
                                một đợt giao cụ thể
```

Đây là quy ước dễ hiểu trong API hướng tài nguyên, không phải cú pháp duy nhất được HTTP bắt buộc. Quan trọng là URI có **ý nghĩa tài nguyên ổn định**, phản hồi và quyền truy cập nhất quán.

- Khi client **chưa biết ID và nhờ server tạo**, gửi POST đến **collection** là lựa chọn phổ biến.
- Khi client **biết URI resource và muốn tạo/thay thế ở đó**, cân nhắc PUT đến **item URI** nếu server cho phép.
- Khi thay một số thuộc tính của item, cân nhắc PATCH đến **item URI**.
- Khi muốn yêu cầu server loại bỏ resource, cân nhắc DELETE đến **item URI**.
- Khi muốn khởi động một **quy trình nghiệp vụ**, đánh giá POST đến **action URI** hoặc POST để tạo một **operation/request resource** có vòng đời riêng.

Không nên chỉ nhìn vào số lượng field được gửi để chọn method. Body một trường có thể là cả một hành động nghiệp vụ phức tạp; body hàng chục trường có thể là thay thế đầy đủ resource bằng PUT.

## 4. GET, HEAD và OPTIONS: làm rõ ranh giới “chỉ đọc”

Dù trọng tâm bài là tạo, sửa, xóa, cần đặt ranh giới với các phương thức đọc.

### GET không nên kích hoạt thay đổi nghiệp vụ

Ví dụ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "rev-7"
Cache-Control: private, no-store

{
  "id":"ord_2048",
  "status":"draft",
  "shippingAddressId":"addr_19"
}
```

Nếu muốn “xác nhận đơn”, tránh thiết kế `GET /v1/orders/ord_2048/confirm`. Crawler, prefetcher, cache hoặc client chỉ muốn đọc liên kết có thể thực hiện GET ngoài ý định người dùng, gây tác động nghiệp vụ không mong muốn.

Có thể GET resource hiển thị các **hành động được phép** cho UI, nhưng server vẫn phải kiểm tra lại quyền và trạng thái khi hành động được thực hiện.

### HEAD giống GET nhưng không trả nội dung biểu diễn

`HEAD /v1/orders/ord_2048` có thể trả các header như `ETag` và `Last-Modified` mà không gửi body response. Điều này hữu ích khi client cần kiểm tra metadata trước khi tải tài nguyên lớn, nếu server có triển khai phù hợp.

### OPTIONS không phải API nghiệp vụ

`OPTIONS` có thể mô tả khả năng giao tiếp với resource; trong web browser nó liên quan đến **CORS preflight**. Phản hồi `Allow` hay các header `Access-Control-Allow-*` không thay thế **kiểm tra ủy quyền nghiệp vụ**. CORS là chính sách truy cập từ browser, không phải cơ chế xác thực API.

## 5. POST để tạo tài nguyên khi server chọn định danh

Tình huống thường gặp: client cần tạo đơn nhưng không tự chọn ID hợp lệ; server sở hữu quy tắc cấp phát.

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-req-00091

{
  "customerId":"cus_17",
  "items":[{"sku":"SKU-51","quantity":2}]
}
```

Nếu server đã **tạo resource ngay**, một phản hồi phù hợp:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json
ETag: "rev-1"

{
  "id":"ord_2048",
  "status":"draft",
  "customerId":"cus_17",
  "items":[{"sku":"SKU-51","quantity":2}]
}
```

Ý nghĩa:

- `POST /v1/orders` yêu cầu collection xử lý một tạo mới; server chọn ID `ord_2048`.
- `201 Created` nói rằng một hoặc nhiều resource đã được tạo khi request xử lý xong.
- `Location` trỏ đến URI resource chính được tạo; có thể là absolute URI hoặc relative reference hợp lệ.
- Response body thường trả representation để client không phải GET thêm, nhưng hợp đồng có thể chọn `201` không kèm body.
- `ETag` nếu có là validator của representation tương ứng, dùng cho thao tác có điều kiện sau này.

### Khi tạo mới là công việc lâu

Nếu việc tạo bắt đầu công việc nhưng **chưa hoàn tất tạo resource nghiệp vụ**, có thể trả `202 Accepted` và URI theo dõi tác vụ. Không nên trả `201 Created` cho một đơn chưa tồn tại thực tế chỉ vì đã đưa công việc vào queue. Tuy nhiên, nếu server đã tạo **job resource** trong một POST khác, `201` có thể đúng cho việc tạo job đó; phải phân biệt rõ **resource nào đã được tạo**.

### POST không tự có tính idempotent

Khi client gửi cùng `POST /v1/orders` hai lần, server có thể tạo hai đơn nếu hợp đồng không quy định khác. Với nghiệp vụ cần retry an toàn, API có thể dùng `Idempotency-Key` theo quy ước do **nhà cung cấp định nghĩa**: cùng caller, cùng key và cùng payload trong thời hạn bảo lưu trả cùng kết quả; key cũ với payload khác bị từ chối. Không nên tuyên bố một header tùy ý “tự động” khiến mọi server có hành vi chống trùng.

## 6. PUT để tạo/thay thế resource tại URI đã biết

`PUT` thể hiện ý định: “Hãy làm cho resource tại URI đích có trạng thái theo biểu diễn tôi gửi.” Nó thường phù hợp khi **client đã biết resource URI**, thậm chí muốn tự chọn định danh trong phạm vi được phép.

Ví dụ một đối tác có quyền quản lý cấu hình nhận webhook theo tên cố định:

```http
PUT /v1/integrations/partner-17/webhook-config HTTP/1.1
Content-Type: application/json
If-None-Match: *

{
  "endpoint":"https://partner.example.test/webhooks/orders",
  "enabled":true,
  "subscribedEvents":["OrderConfirmed","OrderCancelled"]
}
```

Nếu resource chưa tồn tại và server cho phép tạo tại URI này:

```http
HTTP/1.1 201 Created
Location: /v1/integrations/partner-17/webhook-config
ETag: "cfg-v1"
```

`If-None-Match: *` ở đây là **precondition để chỉ tạo khi chưa có representation hiện hành**. Nếu đã tồn tại, server không nên ghi đè lặng lẽ mà sẽ trả lỗi điều kiện thích hợp (thường `412 Precondition Failed`).

Khi resource đã tồn tại, client thay thế với phiên bản mới nhất:

```http
PUT /v1/integrations/partner-17/webhook-config HTTP/1.1
Content-Type: application/json
If-Match: "cfg-v1"

{
  "endpoint":"https://partner.example.test/webhooks/new",
  "enabled":false,
  "subscribedEvents":["OrderConfirmed"]
}
```

Phản hồi có thể là `200 OK` nếu trả representation mới hoặc `204 No Content` nếu không gửi body. Đặc tính idempotent của PUT giúp **việc lặp lại cùng trạng thái mong muốn** không tạo thêm resource khác, nhưng precondition `If-Match` có thể khiến request lặp sau lần cập nhật thành công nhận `412` vì ETag đã đổi; điều đó **không mâu thuẫn** với ngữ nghĩa idempotent của PUT.

### PUT không đồng nghĩa “cập nhật bất kỳ vài field nào”

Khi thiết kế PUT như **thay thế representation**, nếu client gửi thiếu một field đang được chỉnh sửa độc lập, server có thể hiểu field đó phải trở về mặc định hoặc bị xóa. Nếu API định nghĩa “PUT nhưng chỉ sửa field được gửi”, consumer dễ nhầm với PATCH. Hãy tài liệu hóa rõ cách xử lý trường vắng mặt, trường chỉ đọc và các giá trị mặc định; nếu cần partial update thì chọn PATCH.

`PUT` không buộc mọi resource phải cho phép client đặt URI tùy ý. Server có thể từ chối tạo ở một URI không hợp lệ, giới hạn định danh hoặc chỉ cho phép PUT đối với resource đã tồn tại. **Không nên suy ra PUT luôn là upsert** nếu hợp đồng chưa công bố hỗ trợ tạo.

## 7. PATCH để sửa một phần tài nguyên

`PATCH` biểu đạt yêu cầu áp dụng **một tập thay đổi** vào resource đích. Nó phù hợp khi client chỉ muốn sửa một số trường mà không gửi lại đầy đủ biểu diễn.

### 7.1. JSON Merge Patch

`application/merge-patch+json` mô tả một biểu diễn chắp vá tương tự JSON object:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{
  "shippingAddressId":"addr_25",
  "note":"Giao giờ hành chính"
}
```

Nếu resource ở `draft` và actor có quyền, server có thể đổi hai trường này, giữ nguyên `items`. Với **JSON Merge Patch**, một thành viên có giá trị `null` thường có nghĩa **xóa thành viên** khỏi object đích, chứ không phải luôn “đặt giá trị null” theo nghĩa nghiệp vụ. Nếu API cần phân biệt giá trị null thật với thao tác xóa, cân nhắc JSON Patch hoặc một hợp đồng cập nhật khác.

Không nên hiểu mọi object gửi đến PATCH đều là Merge Patch. `Content-Type` phải công bố đúng **cú pháp và ngữ nghĩa patch** mà server chấp nhận. `application/json` thuần không tự xác định quy tắc nào cho việc merge.

### 7.2. JSON Patch

`application/json-patch+json` biểu diễn danh sách thao tác có thứ tự:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "rev-7"

[
  {"op":"test","path":"/status","value":"draft"},
  {"op":"replace","path":"/shippingAddressId","value":"addr_25"}
]
```

Thao tác `test` cho phép kiểm tra trạng thái dự kiến trong chính tài liệu patch; nếu điều kiện không đúng, **patch không được áp dụng dở dang**. Server phải đánh giá các thao tác như một đơn vị nguyên tử đối với resource, đồng thời tiếp tục kiểm tra authorization/guard.

`If-Match` vẫn hữu ích ngay cả khi có `test`: nó bảo vệ khỏi việc client sửa trên một **representation đã cũ**, còn `test` kiểm tra một điều kiện nội dung cụ thể.

### 7.3. PATCH có idempotent không?

Theo HTTP, **PATCH không idempotent mặc định**. Ví dụ:

```json
[
  {"op":"add","path":"/tags/-","value":"urgent"}
]
```

Nếu thêm vào mảng nhiều lần, kết quả có thể xuất hiện phần tử trùng. Ngược lại, một patch kiểu “replace giá trị thành X” **có thể** được thiết kế thành idempotent theo nghiệp vụ. Không dựa vào nhãn method để phỏng đoán: hãy xác định chính xác hiệu ứng khi retry, kết hợp ETag hoặc idempotency key khi cần.

### 7.4. Giới hạn trường được sửa theo state

Một tài nguyên `order` ở `draft` có thể cho phép sửa `shippingAddressId`; khi đã `shipped`, việc sửa địa chỉ có thể bị cấm hoặc phải đi qua một yêu cầu điều chỉnh vận chuyển riêng. **PATCH không bỏ qua vòng đời**. Body hợp lệ và schema hợp lệ vẫn chưa đủ; server phải áp dụng guard và phân quyền trên từng field.

## 8. DELETE để xóa resource, không phải từ đồng nghĩa với “hủy”

`DELETE` yêu cầu server **loại bỏ liên kết giữa URI đích và chức năng hiện tại**; cách xóa dữ liệu lưu trữ (xóa vật lý, đánh dấu xóa, lưu audit) là quyết định triển khai/hợp đồng của hệ thống. Không nên cam kết xóa vật lý tức thời nếu server thực tế cần lưu chứng từ hoặc audit.

Ví dụ xóa bản nháp chưa gửi:

```http
DELETE /v1/orders/ord_draft_19 HTTP/1.1
If-Match: "rev-3"
```

Nếu thực hiện xong, server có thể trả:

```http
HTTP/1.1 204 No Content
```

`204` nghĩa là request hoàn tất và **không có response body**. Một lời gọi DELETE khác có thể trả `200 OK` kèm representation về trạng thái/xác nhận nếu API định nghĩa như vậy; hoặc `202 Accepted` khi xóa được tiếp nhận nhưng xử lý chưa hoàn tất.

### DELETE có tính idempotent nhưng phản hồi có thể khác

Lần đầu DELETE thành công trả `204`; lần sau có thể `404 Not Found` vì không còn resource. Hiệu ứng dự định của các lần giống hệt nhau vẫn là **URI không còn gắn với resource hiện hành**, nên phương thức vẫn idempotent. Nếu client cần hiển thị kết quả đồng nhất sau retry, hợp đồng có thể định nghĩa phản hồi thích hợp; không phải HTTP bắt buộc mọi lần trả `204`.

### Khi “hủy” là nghiệp vụ, không nên chọn DELETE theo thói quen

Hủy một đơn đã được xác nhận có thể cần giải phóng tồn kho, hủy vận đơn, hoàn/giải phóng tiền và gửi thông báo. Đó là **chuyển trạng thái hoặc một quy trình nghiệp vụ** chứ không đơn thuần xóa resource. API thường cần giữ URI đơn để tra cứu lịch sử và audit sau khi hủy.

Một lựa chọn dễ hiểu hơn:

```http
POST /v1/orders/ord_2048/cancellation-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: cancel-ord-2048-req-1

{"reason":"customer_changed_mind"}
```

Lời gọi có thể tạo **cancellation request resource** theo dõi được. Nếu hủy ngay và hợp đồng cho phép, một action `POST /v1/orders/ord_2048/cancel` cũng có thể hợp lý. Không cần ép một mô hình URI duy nhất cho mọi tổ chức: chọn theo việc **hành động có danh tính, dữ liệu và vòng đời riêng hay không**.

## 9. Hành động nghiệp vụ: khi CRUD không diễn tả đủ

Một số thao tác mang ý nghĩa sâu hơn “sửa trường”:

- `submit` một đơn từ bản nháp sang chờ xác nhận.
- `capture` một khoản thanh toán đã ủy quyền.
- `approve` một yêu cầu tín dụng sau kiểm tra chính sách.
- `reserve` tồn kho cho một đơn và có thời gian hết hạn.
- `refund` một khoản tiền có chứng từ và kết quả riêng.
- `publish` một bản nội dung để nhiều hệ thống truy cập.

Hãy phân biệt ba thiết kế:

| Thiết kế | Ví dụ | Khi nên cân nhắc |
|---|---|---|
| **Cập nhật trạng thái bằng PATCH** | `PATCH /orders/{id}` với `{"status":"submitted"}` | Trạng thái công khai là thuộc tính cập nhật được, transition đơn giản và contract mô tả guard rõ |
| **Action endpoint dùng POST** | `POST /orders/{id}/submit` | Hành động có tên nghiệp vụ, guard/side effect rõ, không cần identity riêng |
| **Tạo request/operation resource bằng POST** | `POST /orders/{id}/cancellation-requests` | Hành động có vòng đời, trạng thái, lý do, lịch sử hoặc xử lý bất đồng bộ riêng |

**Không có quy tắc rằng mọi endpoint theo hướng tài nguyên đều cấm động từ trong path.** Điều quan trọng là cách biểu đạt này rõ ràng, ổn định, được tài liệu hóa và tránh trộn lẫn nhiều hành vi không liên quan.

### Action endpoint cần hợp đồng như một thao tác thực sự

Giả sử `POST /v1/orders/ord_2048/submit`:

```http
POST /v1/orders/ord_2048/submit HTTP/1.1
Content-Type: application/json
Idempotency-Key: submit-ord-2048-req-1

{"expectedRevision":7}
```

Server phải quy định: ai được gửi, trạng thái nào cho phép, trường nào bắt buộc, `expectedRevision` kiểm tra ra sao, trả mã gì nếu đơn không còn `draft`, và retry như thế nào.

`expectedRevision` là **precondition ở tầng hợp đồng ứng dụng**; nó không tự động tương đương với `If-Match` của HTTP. Nếu dùng `If-Match` trên `/orders/{id}/submit`, precondition đó theo HTTP áp dụng cho **target resource của request**, không nên mặc nhiên so với ETag của `/orders/{id}`. Khi muốn dùng ETag của đơn một cách trực tiếp, `PATCH /orders/{id}` có `If-Match` là biểu diễn đơn giản và rõ ràng hơn.

### Đừng biến POST thành một cổng "làm mọi việc"

Ví dụ không nên dùng khi không có lý do:

```http
POST /v1/action HTTP/1.1
Content-Type: application/json

{
  "entity":"order",
  "entityId":"ord_2048",
  "operation":"doSomething",
  "parameters":{"mode":3}
}
```

Cách này khiến hợp đồng khó khám phá, khó phân quyền và khó quan sát theo nghiệp vụ. Tốt hơn là resource/action cụ thể, schema và policy rõ ràng; chỉ nên dùng cơ chế command tổng quát nếu đó thực sự là sản phẩm/lớp tích hợp cần DSL có quản trị riêng.

## 10. Quy trình đầu cuối: một đơn hàng qua các method

Xét vòng đời minh họa:

```mermaid
stateDiagram-v2
  [*] --> draft: POST /orders tạo nháp
  draft --> draft: PATCH chỉnh trường cho phép
  draft --> submitted: POST /orders/{id}/submit
  submitted --> confirmed: Hệ thống xác nhận
  submitted --> rejected: Từ chối
  confirmed --> shipped: Tạo/bàn giao shipment
  draft --> deleted: DELETE /orders/{id} nếu chính sách cho phép
  submitted --> cancellation_pending: POST cancellation-requests
  confirmed --> cancellation_pending: POST cancellation-requests
  cancellation_pending --> cancelled: Hoàn tất hủy
  cancellation_pending --> confirmed: Hủy thất bại nếu trạng thái quay về confirmed hợp lệ
  shipped --> delivered: Giao thành công
  deleted --> [*]
  rejected --> [*]
  cancelled --> [*]
  delivered --> [*]
```

Sơ đồ này **minh họa phương án lựa chọn**, không phải workflow bắt buộc. Các đường chuyển còn phụ thuộc quy tắc thời điểm thanh toán, kho và vận chuyển; trong thực tế trạng thái `cancellation_pending` có thể là state của một **cancellation request resource** thay vì enum của Order. Khi đó cần mô hình rõ hai vòng đời, tránh dùng một sơ đồ diễn giải hai entity như một.

### Bảng ánh xạ thao tác

| Nhu cầu | Request ví dụ | Lý do chọn | Phản hồi minh họa |
|---|---|---|---|
| Tạo đơn, server cấp ID | `POST /v1/orders` | Tạo trong collection | `201 Created` + `Location` |
| Đọc đơn | `GET /v1/orders/{id}` | Không yêu cầu thay đổi | `200 OK` + JSON |
| Sửa địa chỉ ở bản nháp | `PATCH /v1/orders/{id}` | Sửa một phần, có guard | `200 OK`/`204 No Content` |
| Gửi đơn | `POST /v1/orders/{id}/submit` | Hành động nghiệp vụ có điều kiện | `200 OK` hoặc `202 Accepted` theo cách xử lý |
| Cập nhật toàn bộ cấu hình tích hợp có URI cố định | `PUT /v1/integrations/{id}/config` | Thay thế representation | `200`/`204`; `201` nếu tạo mới được phép |
| Xóa bản nháp | `DELETE /v1/orders/{id}` | Loại resource nháp theo chính sách | `204 No Content` |
| Yêu cầu hủy đơn đã xác nhận | `POST /v1/orders/{id}/cancellation-requests` | Tạo công việc/đề nghị riêng | `201 Created` nếu resource request được tạo; hoặc `202` nếu chỉ tiếp nhận xử lý |
| Tra cứu trạng thái hủy | `GET /v1/orders/{id}/cancellation-requests/{requestId}` | Đọc vòng đời tác vụ | `200 OK` |

**Sự khác nhau giữa `201` và `202` phải dựa trên resource nào được tạo và điều gì đã hoàn tất**, không dựa vào việc method là POST. Nếu tạo ngay một cancellation request resource và quy trình hủy chạy sau, `201 Created` kèm URI của resource mới là lựa chọn rõ; nếu chỉ tiếp nhận công việc chưa hoàn tất xử lý thì `202 Accepted` cần một cơ chế theo dõi.

## 11. Status code và header giúp mô tả đúng kết quả

| Mã / header | Dùng khi | Điều không nên hiểu sai |
|---|---|---|
| `200 OK` | Thao tác thành công và trả nội dung mô tả kết quả | Không bắt buộc cho mọi thành công |
| `201 Created` | Request tạo ra một hoặc nhiều resource | Không đồng nghĩa đã xong toàn bộ xử lý nền khác |
| `202 Accepted` | Request đã được nhận để xử lý, chưa hoàn tất | Không bảo đảm xử lý sẽ thành công |
| `204 No Content` | Thao tác đã thực hiện thành công, không có body | Không đặt body JSON sau status này |
| `400 Bad Request` | Cú pháp/tham số yêu cầu không hợp lệ theo hợp đồng | Không phải mọi lỗi nghiệp vụ đều là 400 |
| `401 Unauthorized` | Thiếu/chưa có xác thực hợp lệ cho tài nguyên được bảo vệ | Không chỉ là “người dùng không có quyền” |
| `403 Forbidden` | Đã hiểu yêu cầu nhưng từ chối quyền/điều kiện quyền | Không dùng để che thiếu xác thực một cách tùy tiện |
| `404 Not Found` | Resource không thấy hoặc chính sách không tiết lộ tồn tại | Không bắt client đoán đó là hủy hay xóa |
| `405 Method Not Allowed` | Method được biết nhưng không cho phép ở URI này | Nên trả header `Allow` liệt kê method hiện được hỗ trợ |
| `409 Conflict` | Xung đột trạng thái resource hiện tại | Không chỉ dùng cho database deadlock |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` không được đáp ứng | Khác với 409 do transition bị cấm |
| `415 Unsupported Media Type` | Không hỗ trợ `Content-Type` của request body | Không phải lỗi “JSON hợp lệ nhưng nghiệp vụ sai” |
| `422 Unprocessable Content` | Đúng cú pháp nhưng nội dung vi phạm quy tắc xử lý | Có thể dùng 409 nếu vấn đề là state conflict |
| `428 Precondition Required` | Server yêu cầu điều kiện trước khi cho sửa | Client phải cung cấp precondition hợp lệ |
| `429 Too Many Requests` | Vượt giới hạn gọi | Retry theo chính sách/backoff |
| `503 Service Unavailable` | Service tạm thời không đáp ứng | Không gộp với resource không tồn tại |
| `Location` | Trỏ URI resource được tạo hoặc trạng thái công việc theo contract | Không phải lúc nào cũng có với POST |
| `ETag` / `If-Match` | Version validator để cập nhật có điều kiện | Client không tự suy ra revision từ chuỗi ETag |

### Ví dụ lỗi hành động không hợp lệ

Đơn đang `shipped` nhưng caller yêu cầu `cancel`; việc này bị chính sách từ chối:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/invalid-order-transition",
  "title":"Invalid order transition",
  "status":409,
  "detail":"Shipped orders cannot be cancelled by this operation.",
  "instance":"/v1/orders/ord_2048",
  "code":"ORDER_TRANSITION_NOT_ALLOWED",
  "currentStatus":"shipped"
}
```

`application/problem+json` dùng định dạng Problem Details cho HTTP API; các trường `code` và `currentStatus` là extension riêng của ví dụ. URI `type` mang tính minh họa, không phải tài liệu thật có sẵn. Response lỗi phải tránh tiết lộ trạng thái tài nguyên cho caller không có quyền.

### Lỗi method và media type

Nếu `/v1/orders/{id}` chỉ hỗ trợ GET/PATCH/DELETE và caller gửi PUT:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, DELETE, OPTIONS
```

Danh sách Allow ở đây là **ví dụ giả định server thực sự triển khai các method đó**. Nếu server nhận JSON Patch nhưng client gửi dạng XML không được hỗ trợ, `415 Unsupported Media Type` thích hợp hơn `405` vì **method đúng nhưng định dạng body không được hỗ trợ**.

## 12. Tránh ghi đè dữ liệu: ETag và yêu cầu có điều kiện

Một thay đổi dù dùng PUT hay PATCH có thể ghi đè dữ liệu do người khác vừa sửa. Ví dụ:

1. Client A và B cùng đọc đơn `draft` có ETag `"rev-7"`.
2. A PATCH đổi địa chỉ, server cập nhật lên `"rev-8"`.
3. B PATCH trạng thái hoặc trường khác dựa trên biểu diễn cũ `"rev-7"`.

Nếu API yêu cầu `If-Match`:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "rev-7"

{"shippingAddressId":"addr_25"}
```

Sau khi A đã thay đổi, request B gửi với ETag cũ nhận:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/stale-resource",
  "title":"Resource version is stale",
  "status":412,
  "code":"STALE_RESOURCE"
}
```

Client cần GET lại, đọc dữ liệu mới và quyết định có thử cập nhật hay không. **Không nên tự động phát lại một PATCH cũ** nếu việc thay đổi mới ảnh hưởng đến quyết định của người dùng.

### Hai kiểu precondition thông dụng

- **`If-Match: "etag"`:** chỉ thực hiện cập nhật khi representation hiện hành khớp ETag đã biết. Đối với bảo vệ ghi đè, dùng strong validator thích hợp và kiểm tra nguyên tử tại server.
- **`If-None-Match: *`:** thường dùng để yêu cầu tạo resource tại URI **chỉ khi chưa có representation hiện hành**, nhất là PUT create-if-absent.

ETag là giá trị opaque do server cấp. Không nên biến `"rev-7"` thành cơ chế giao tiếp bắt client tự cộng lên `"rev-8"`. Server cần ràng buộc precondition với **đúng target resource** và hành động ghi tương ứng.

### `409` khác `412` thế nào?

- `412`: precondition HTTP trên resource đích không còn đúng; **representation/phiên bản cũ**.
- `409`: trạng thái nghiệp vụ hiện tại không cho phép thao tác, dù client đã đọc bản mới nhất; **transition conflict**.

Ví dụ đơn đã `shipped` có ETag hiện hành và user yêu cầu hủy: `409` thích hợp trong một contract dùng status này. Nếu user còn gửi ETag của lúc `draft`, có thể gặp `412` trước khi server xét transition. Server phải nhất quán trong thứ tự kiểm tra và không tiết lộ thông tin nhạy cảm qua lỗi.

## 13. Retry, idempotency key và giao tiếp thiếu chắc chắn

Tích hợp phân tán thường không phân biệt được **request chưa tới** với **request đã commit nhưng response mất**. Cần thiết kế phương án retry từ đầu.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant DB as Database
    C->>S: POST /orders (Idempotency-Key: K)
    S->>DB: Tạo đơn + ghi K và kết quả
    DB-->>S: Commit thành công
    S--xC: 201 Created (response bị mất)
    C->>S: Retry POST /orders (cùng K, cùng payload)
    S->>DB: Tra kết quả đã lưu theo K/caller
    DB-->>S: ord_2048 đã tạo
    S-->>C: Trả kết quả tương ứng, không tạo đơn mới
```

Đây là **một thiết kế minh họa**. Không phải mọi API có Idempotency-Key đều lưu response nguyên dạng; cần công bố rõ phạm vi khóa, thời hạn, cách phát hiện payload khác, kết quả trả khi request trước còn chạy và xử lý key hết hạn.

### Bảng retry theo method

| Method/tình huống | Có thể retry tự động không? | Điều kiện |
|---|---|---|
| `GET` / `HEAD` | Thường an toàn về ý định nghiệp vụ | Giới hạn retry, không tạo bão tải, kiểm tra quyền |
| `PUT` cùng payload | Method idempotent về hiệu ứng dự định | Cẩn thận `If-Match` đã thay đổi và side effect không idempotent trong code |
| `DELETE` cùng target | Method idempotent về hiệu ứng dự định | Lần sau có thể `404`; hiểu contract và quyền |
| `PATCH` | Không mặc định | Xác định patch idempotent hay dùng precondition/key/dedup |
| `POST` tạo/thu tiền | Không mặc định | Idempotency key hoặc cơ chế đối soát/tra cứu an toàn |
| `POST` action | Tùy hành động | Quy tắc lặp lại, trạng thái hiện hành, unique business key |

**Retry cần có giới hạn**: exponential backoff, jitter, timeout budget và xử lý `Retry-After` khi server cung cấp trong ngữ cảnh phù hợp. Đừng retry vô hạn một `409` do trạng thái không hợp lệ, `400` do payload sai hoặc `403` do thiếu quyền.

### Idempotency và “exactly once”

Idempotency giúp nhiều request tương đương không tạo **nhiều hiệu ứng nghiệp vụ ngoài dự kiến**. Nó không tự bảo đảm “exactly-once” cho mọi email, event, thanh toán hay consumer. Khi một action cần phát thông điệp, có thể kết hợp transaction/outbox, khóa nghiệp vụ, dedup phía consumer và đối soát.

## 14. Chọn method cho thao tác bất đồng bộ

Một POST có thể bắt đầu quy trình dài, chẳng hạn nhập 1 triệu bản ghi:

```http
POST /v1/import-jobs HTTP/1.1
Content-Type: application/json
Idempotency-Key: import-file-123

{"sourceFileId":"file_123","mode":"validate_and_import"}
```

Nếu server **tạo ngay resource job** và mới bắt đầu xử lý nghiệp vụ, một cách biểu diễn rõ là:

```http
HTTP/1.1 201 Created
Location: /v1/import-jobs/job_72
Content-Type: application/json

{
  "id":"job_72",
  "status":"queued",
  "statusUrl":"/v1/import-jobs/job_72"
}
```

`201` ở đây xác nhận đã tạo **job resource**, **không phải import đã hoàn tất**. Client tiếp tục GET `/v1/import-jobs/job_72` để theo dõi `queued → running → completed | failed`.

Một thiết kế khác không tạo resource được công bố ngay mà chỉ tiếp nhận công việc có thể dùng `202 Accepted` với thông tin giám sát thích hợp. Dù chọn cách nào, phải nói rõ:

- Phản hồi nào chỉ là **tiếp nhận** và phản hồi nào là **kết quả cuối**.
- Idempotency key và tài nguyên job có vòng đời/lưu trữ bao lâu.
- Ai được xem/hủy job, kết quả lỗi và link tải được bảo vệ ra sao.
- Hệ thống xử lý nếu client mất mạng, worker restart hoặc job bị retry.
- Tác vụ hủy có thực sự dừng/hoàn tác nghiệp vụ hay chỉ ghi nhận yêu cầu.

Không nên thay đổi GET thành POST chỉ vì GET trả lời chậm: cần phân tích **quy trình và representation**. Có thể một GET lấy resource lớn nên được tối ưu/paginate, hoặc một công việc chuẩn bị dữ liệu cần một job riêng.

## 15. Bảo mật, hiệu năng và cache phụ thuộc cách dùng method

### Phân quyền theo hành động và trạng thái

GET xem đơn có thể được cấp cho người mua; PATCH địa chỉ chỉ cho chủ đơn khi `draft`; POST xác nhận thanh toán chỉ cho service được ủy quyền; DELETE bản nháp có thể bị cấm khi `submitted`.

**Có token hợp lệ chưa đủ.** Server phải kiểm tra quyền trên đúng `orderId` và trạng thái tại lúc thao tác. Không dựa vào UI ẩn nút “Hủy” hay vào việc client không hiển thị URI của action.

### Đừng gửi dữ liệu nhạy cảm trong URI hoặc log

URI và query string có thể xuất hiện trong log, history, analytics và hạ tầng proxy. Không đưa token, bí mật hay thông tin thẻ vào path/query. Dùng TLS cho API và bảo vệ header/body, giới hạn logging. `GET` thích hợp để truy vấn **dữ liệu không tạo tác động nghiệp vụ**, không phải nơi nhét lệnh thay đổi trạng thái vào query.

### Cache và ngữ nghĩa method

- `GET` và `HEAD` có cơ chế cache theo ngữ nghĩa HTTP khi policy cho phép; cần thiết kế `Cache-Control`, `ETag` và quyền truy cập phù hợp.
- `POST` không phải phương thức được cache mặc định trong các client thông thường; HTTP có các trường hợp cache POST với metadata cụ thể, nhưng không nên dựa vào đó nếu chưa kiểm soát toàn bộ hạ tầng.
- Các thao tác ghi như PUT/PATCH/DELETE có thể ảnh hưởng tính hợp lệ của cached representations; server/proxy phải xử lý invalidation và tránh trả dữ liệu cũ không phù hợp.
- `If-None-Match` với GET có thể hỗ trợ phản hồi `304 Not Modified`, **khác mục đích** `If-Match` dùng để bảo vệ cập nhật.

Nếu resource là số dư tài khoản hoặc tồn kho sắp chốt bán, chính sách cache phải theo mức độ mới dữ liệu chấp nhận được; method đúng không đảm bảo dữ liệu luôn mới nhất.

### Giới hạn tải và body

PATCH với một số field thường tiết kiệm băng thông so với PUT đầy đủ, nhưng server cần merge/validate; PUT có thể đơn giản hơn về trạng thái đích khi representation đầy đủ. Không mặc định PATCH luôn nhanh hơn. Đo p95 latency, kích thước body, mức contention cập nhật và số lần truy vấn database.

POST tạo resource cần rate limit, kiểm soát kích thước, chống tạo trùng và quota. Các action đắt tiền như export/refund/cancel còn cần giới hạn tần suất/đồng thời riêng.

### Bảo mật khi dùng DELETE và thao tác nguy hiểm

Xóa có thể không thể đảo ngược hoặc đòi lưu trữ tuân thủ. Cần kiểm tra actor, policy, audit, xác nhận mức nghiệp vụ và thiết kế quy trình khôi phục nếu cần. Không nhầm việc dùng DELETE với **quyền thực hiện xóa**; method chỉ diễn đạt ý định, không cấp quyền.

## 16. Quy trình lựa chọn method dựa trên ý nghĩa nghiệp vụ

```mermaid
flowchart TD
  A["Consumer muốn làm gì<br/>với tài nguyên?"] --> B{"Chỉ đọc / lấy metadata?"}
  B -->|Có| C["GET hoặc HEAD"]
  B -->|Không| D{"Tạo resource mới?"}
  D -->|Có| E{"Client đã xác định URI đích<br/>và muốn trạng thái ở URI đó?"}
  E -->|Có| F["Cân nhắc PUT<br/>với create-if-absent hoặc replace"]
  E -->|Không| G["POST tới collection<br/>server cấp ID"]
  D -->|Không| H{"Thay đầy đủ representation?"}
  H -->|Có| I["PUT tại item URI"]
  H -->|Không| J{"Sửa một phần trạng thái?"}
  J -->|Có| K["PATCH nếu contract mô tả patch rõ"]
  J -->|Không| L{"Loại bỏ resource / mapping?"}
  L -->|Có| M["DELETE theo chính sách"]
  L -->|Không| N["POST action hoặc POST tạo<br/>operation/request resource"]
  C --> O["Kiểm tra safety, idempotency,<br/>cache, auth, lỗi và concurrency"]
  F --> O
  G --> O
  I --> O
  K --> O
  M --> O
  N --> O
```

**Quy trình áp dụng:**

1. Viết **kịch bản nghiệp vụ**, không bắt đầu bằng tên HTTP method.
2. Định danh **resource đích** và chủ thể sở hữu ID.
3. Tách **tạo resource** khỏi **yêu cầu thực hiện một quy trình**.
4. Xác định thao tác thay **toàn bộ** hay **một phần** representation, có guard/vòng đời không.
5. Chốt **idempotency và retry** khi mất response, đặc biệt với POST/PATCH.
6. Định nghĩa **status code, Location, ETag, precondition và lỗi Problem Details**.
7. Xác minh **quyền, cache, rate limit, quan sát và khả năng tương thích** với consumer.
8. Kiểm thử cùng request nhiều lần, gửi song song và khi hệ thống phụ thuộc chậm.

Một endpoint có phương thức “đúng theo bảng” nhưng không có hành vi retry và lỗi rõ ràng vẫn là hợp đồng tích hợp yếu.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| `GET /orders/{id}/cancel` để hủy đơn | Crawler/prefetch có thể kích hoạt hành động, vi phạm safe semantics | POST action/resource hủy |
| `POST /orders/{id}` để cập nhật mọi field mà không quy định gì | Khó hiểu replace hay partial, idempotency mơ hồ | PUT/PATCH hoặc POST action có contract rõ |
| PUT chỉ gửi vài field nhưng server âm thầm merge | Consumer hiểu sai replacement và lỗi khi thiếu trường | Dùng PATCH hoặc tài liệu hóa ngữ nghĩa cập nhật rõ |
| PATCH cho đổi tùy ý `status` | Bỏ qua guard, vòng đời và quyền | Chỉ cho phép transition hợp lệ hoặc action riêng |
| DELETE đã giao hàng như “hủy đơn” | Mất dấu lịch sử, bỏ qua refund/return | Thiết kế return/cancellation resources phù hợp |
| `201 Created` khi mới nhận job nhưng chưa tạo resource tương ứng | Client tưởng resource nghiệp vụ đã có | `202` hoặc `201` cho job resource thật |
| POST tạo đơn rồi retry khi timeout không có key | Đơn trùng/thu tiền trùng | Idempotency key, business unique key, đối soát |
| PUT/PATCH không kiểm tra phiên bản | Ghi đè cập nhật đồng thời | `If-Match` với ETag mạnh hoặc revision nguyên tử |
| Nhầm `412` với `409` | Client retry sai hoặc không biết đọc lại | Phân biệt stale precondition với business conflict |
| Dùng `200` kèm body ở mọi nơi | Không phân biệt tạo mới, chấp nhận xử lý, không có body | Dùng 201/202/204 khi đúng ngữ nghĩa |
| `405` không trả `Allow` | Khó khám phá method hợp lệ | Trả `Allow` cho các method hiện được phép |
| Đổi method công khai mà không lên kế hoạch | SDK/proxy/client cũ có thể hỏng | Versioning, deprecation, hỗ trợ song song và contract tests |

## 18. Bài tập tình huống và đáp án

Với từng yêu cầu, chọn method, URI và giải thích **ngữ nghĩa/idempotency**. Nếu có nhiều phương án hợp lệ, nêu điều kiện lựa chọn.

**Tình huống 1.** Một ứng dụng tạo đơn hàng mới, server tự cấp `orderId`. Sau khi gửi request, client có thể mất mạng trước khi nhận phản hồi.

**Tình huống 2.** Đối tác muốn thiết lập cấu hình tại `/integrations/partner-17/config`; URI đã biết, lần đầu tạo, các lần sau thay toàn bộ cấu hình.

**Tình huống 3.** Chủ đơn đổi riêng `shippingAddressId` khi đơn còn `draft`; server hỗ trợ JSON Merge Patch.

**Tình huống 4.** Một hệ thống muốn tăng `retryCount` thêm 1 trên mỗi yêu cầu và định gửi lại khi timeout. Có thể mặc định PATCH là idempotent không?

**Tình huống 5.** Người dùng muốn hủy đơn đã thanh toán; việc hoàn/giữ tiền và giải phóng tồn có thể cần vài phút.

**Tình huống 6.** Client gọi DELETE xóa bản nháp hai lần; lần đầu trả `204`, lần thứ hai trả `404`. Điều này có làm DELETE mất tính idempotent không?

**Tình huống 7.** Hai client cùng lấy ETag `"rev-7"`. Client A PUT thay cấu hình và nhận `"rev-8"`. Client B PUT với `If-Match: "rev-7"`. Server nên phản hồi ra sao?

**Tình huống 8.** Một client gửi `PATCH /orders/{id}` với `Content-Type: text/plain`, nhưng API chỉ chấp nhận `application/json-patch+json`.

**Tình huống 9.** Nhóm phát triển muốn đổi `POST /orders` thành `PUT /orders/{id}` mà không thông báo, vì nghĩ PUT “tối ưu hơn”. Điều gì cần đánh giá?

### Đáp án gợi ý

1. **`POST /v1/orders`**, trả `201 Created` và `Location` khi đơn thực sự được tạo; dùng **idempotency key** (hoặc business key/tra cứu kết quả) để chống tạo đơn trùng khi retry.
2. **`PUT /v1/integrations/partner-17/config`** nếu contract cho phép client chọn URI và thay thế toàn bộ representation. Lần tạo đầu có thể dùng `If-None-Match: *`; các lần thay có thể dùng `If-Match` và ETag.
3. **`PATCH /v1/orders/{id}`** với `application/merge-patch+json`, body chứa field cần sửa, `If-Match` nếu API dùng optimistic concurrency; server kiểm tra owner và state.
4. **Không.** PATCH không idempotent mặc định, thao tác “tăng 1” nếu lặp sẽ thay đổi nhiều lần. Cần redesign thành cập nhật một giá trị đích, có request ID/dedup hoặc cơ chế transaction bảo vệ ý định nghiệp vụ.
5. **`POST /v1/orders/{id}/cancellation-requests`** tạo request hủy hoặc `POST /v1/orders/{id}/cancel` nếu action tức thời có contract rõ. Khi xử lý lâu, phải phân biệt tiếp nhận với kết quả cuối (`201` cho request resource tạo ngay hoặc `202` cho xử lý được chấp nhận).
6. **Không.** DELETE idempotent về hiệu ứng dự định; response thứ hai có thể khác vì tài nguyên đã biến mất.
7. **`412 Precondition Failed`** vì ETag cũ; client GET lại, xem thay đổi trước khi quyết định PUT lần nữa.
8. **`415 Unsupported Media Type`** vì method có thể đúng nhưng định dạng phần thân không được hỗ trợ. `405` chỉ phù hợp khi method không được phép tại resource.
9. Phải xem **ai chọn URI/ID, thao tác là create hay replace, client có phụ thuộc response 201/Location, khả năng retry/compatibility của SDK**, và cung cấp kế hoạch di chuyển. Đổi method là thay đổi hợp đồng, không phải tối ưu vô hại.

## 19. Checklist thiết kế một thao tác API

- [ ] Đã xác định **resource, URI đích và ý định nghiệp vụ** trước khi chọn method.
- [ ] GET/HEAD/OPTIONS không bị dùng để kích hoạt thay đổi nghiệp vụ.
- [ ] POST tạo trong collection hoặc khởi phát action/job có contract rõ.
- [ ] PUT chỉ dùng khi thay thế/tạo tại URI đã biết và ngữ nghĩa field vắng mặt được công bố.
- [ ] PATCH công bố đúng media type, quy tắc patch, guard và tính nguyên tử.
- [ ] DELETE phản ánh xóa resource/mapping theo chính sách, không che giấu hủy/hoàn tiền phức tạp.
- [ ] Tính **safe/idempotent** và hành vi gửi lặp đã được xác định.
- [ ] Có `201`/`202`/`204`, `Location` và body phù hợp; không trả body với `204`.
- [ ] `409`, `412`, `415`, `405` và `428` được phân biệt nhất quán.
- [ ] Dùng ETag/`If-Match` hoặc revision nguyên tử khi có nguy cơ ghi đè.
- [ ] POST/PATCH/action có kế hoạch idempotency, retry có giới hạn và đối soát sau timeout.
- [ ] Authorization theo **actor, resource và state**, không chỉ xác thực token.
- [ ] Cache/rate limit, audit, lỗi dependency và tác động phụ có chính sách rõ.
- [ ] Có contract tests cho gọi lần đầu, gửi lại, gửi song song và phiên bản client cũ.

**Kết luận:** Chọn HTTP method là chọn **ngữ nghĩa có thể dự đoán và kiểm chứng** giữa các hệ thống. Thông thường, POST tạo resource do server cấp ID hoặc yêu cầu action; PUT tạo/thay thế resource ở URI xác định; PATCH sửa một phần; DELETE loại bỏ resource theo chính sách. Với hành động nghiệp vụ có vòng đời riêng, hãy mô hình hóa operation/request resource thay vì ép mọi thứ thành sửa hoặc xóa một trường. Khi kết hợp method phù hợp với URI, trạng thái HTTP, quyền, concurrency và retry, hợp đồng API sẽ vừa dễ sử dụng vừa an toàn khi mạng và các consumer thay đổi.
