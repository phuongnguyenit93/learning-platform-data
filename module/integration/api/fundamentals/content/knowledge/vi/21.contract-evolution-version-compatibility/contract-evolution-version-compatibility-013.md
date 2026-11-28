# Lập danh sách kiểm tra thay đổi hợp đồng trước mỗi lần phát hành

## 1. Vì sao một lần deploy thành công vẫn có thể là một lần phát hành API thất bại?

Đội phát triển triển khai phiên bản mới của **Shipment API**. Unit test xanh, container khởi động bình thường và request thử bằng công cụ HTTP trả `200 OK`. Thế nhưng ngay sau khi phát hành:

- Ứng dụng mobile cũ không hiển thị được trạng thái kiện vì API trả thêm giá trị `RETURNED` mà app chưa biết.
- Một đối tác đang đọc trường `estimatedDeliveryAt`; server đổi thành `deliveryWindow` khiến đối tác không còn dự kiến giao hàng.
- Một worker đã quen `POST /v1/shipments` trả `201 Created`, nay bất ngờ nhận `202 Accepted` nhưng vẫn lập tức sử dụng `shipmentId` chưa được tạo.
- Một client khi gặp `429` chỉ retry sau vài giây, nhưng thay đổi xử lý lỗi khiến `429` bị thay bằng `503` mà SDK của họ phân loại khác.
- Một cache trung gian tiếp tục trả dữ liệu sau khi quyền xem shipment bị thu hồi vì chính sách `Cache-Control` đã thay.

Các thay đổi trên có thể được coi là “nhỏ” khi nhìn từ code của bên cung cấp, nhưng lại **làm thay đổi hợp đồng mà consumer đang dựa vào**. API không phải chỉ là một tập endpoint chạy được: đó là giao diện gồm **cú pháp, ý nghĩa dữ liệu, hành vi HTTP, bảo mật, khả năng chịu lỗi, thời gian và những cam kết khi nâng cấp**.

Trong chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của mô-đun `INTEGRATION_API_FUNDAMENTALS`, bài học xây dựng một **danh sách kiểm tra có thể áp dụng trước mỗi lần phát hành** (*release contract checklist*). Mục đích là biến câu hỏi mơ hồ “Có breaking change không?” thành các **bằng chứng cụ thể** để reviewer, provider, consumer, QA và đội vận hành cùng đưa ra quyết định.

> **Quy tắc chủ đạo:** Không kết luận một thay đổi tương thích chỉ vì JSON vẫn parse được, OpenAPI diff không báo đỏ hoặc server có thể deploy không downtime. Cần xem **consumer thực tế dựa vào điều gì** và **hậu điều kiện nghiệp vụ** sau nâng cấp có còn đúng không.

### 1.1. Đầu ra của checklist

Một đợt rà soát hợp đồng có giá trị cần tạo ra:

1. **Bản mô tả thay đổi** giữa phiên bản đang chạy và bản dự định phát hành.
2. **Danh mục phạm vi ảnh hưởng** tới endpoint, request, response, client và hành vi vận hành.
3. **Đánh giá khả năng tương thích** và mức độ rủi ro, có lý do chứ không chỉ nhãn “safe”.
4. **Bằng chứng kiểm thử**, bao gồm contract tests, kiểm thử tích hợp và tình huống lỗi.
5. **Phương án triển khai và quay lui**, cùng chỉ số quyết định tiếp tục hay dừng.
6. **Tài liệu cho consumer**, thời điểm có hiệu lực và lộ trình di chuyển nếu cần.
7. **Quyết định phát hành**: GO, GO WITH CONDITIONS hay NO-GO, với người chịu trách nhiệm.

### 1.2. Danh sách kiểm tra không thay thế quy trình chuyên môn

Checklist giúp tránh bỏ sót câu hỏi và ghi lại bằng chứng, nhưng không tự chứng minh một API an toàn. Một câu trả lời `PASS` chỉ đáng tin khi có test, spec diff, quan sát môi trường thực hoặc xác nhận từ consumer tương ứng. Những thay đổi liên quan tiền, quyền, dữ liệu nhạy cảm và tính nhất quán có thể cần review riêng dù phần schema không khác.

## 2. Tình huống xuyên suốt: chuẩn bị phát hành Shipment API

Giả sử API phục vụ nền tảng bán hàng và các hãng vận chuyển. Bản đang chạy được nhóm gọi là `v1.8.2`; bản sắp phát hành là `v1.9.0`. Số phiên bản chỉ là **quy ước minh họa của đội**, không phải cam kết mọi API dùng Semantic Versioning.

### 2.1. Một số request và response hiện tại

Client đọc shipment:

```http
GET /v1/shipments/SHP-9027 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-9027-v7"
Cache-Control: private, no-store

{
  "id": "SHP-9027",
  "status": "IN_TRANSIT",
  "carrierId": "CAR-17",
  "estimatedDeliveryAt": "2026-11-29T10:00:00Z",
  "recipient": {
    "name": "Nguyễn An"
  }
}
```

Tạo shipment:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-5831-1

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

Phản hồi đang được công bố là `201 Created` với `Location` và một `shipmentId` đã có thể tra cứu theo hợp đồng hiện hành.

### 2.2. Các thay đổi dự định trong bản mới

Đội sản phẩm đề xuất:

| Mã thay đổi | Đề xuất | Nhận xét ban đầu |
| --- | --- | --- |
| CH-01 | Thêm trường response `trackingUrl` có thể vắng mặt | Có thể là mở rộng tương thích nhưng cần xét dữ liệu nhạy cảm và client nghiêm ngặt |
| CH-02 | Thêm giá trị enum `RETURNED` cho `status` | Có thể phá client dùng switch exhaustive |
| CH-03 | Đổi `estimatedDeliveryAt` thành `deliveryWindow` và bỏ trường cũ | Thay đổi phá vỡ consumer đang đọc trường cũ |
| CH-04 | Đổi POST từ xử lý đồng bộ `201` sang tiếp nhận bất đồng bộ `202` | Thay đổi hành vi và vòng đời resource, rủi ro cao |
| CH-05 | Khi tạo shipment, bắt buộc thêm `warehouseId` | Các request cũ có thể bị từ chối |
| CH-06 | Đổi lỗi validation từ `422` sang `400` | SDK/client xử lý lỗi có thể khác |
| CH-07 | Giảm `limit` tối đa của danh sách từ 100 xuống 50 | Client dùng page size 100 có thể lỗi |
| CH-08 | Bật cache shared cho GET shipment cá nhân hóa | Rủi ro riêng tư/quyền nếu không bảo vệ phù hợp |
| CH-09 | Giảm thời gian timeout phía server từ 20s xuống 5s | Có thể tạo thêm trạng thái kết quả chưa rõ cho lệnh ghi |
| CH-10 | Thêm endpoint `GET /v1/operations/{id}` | Mở rộng có lợi, nhưng cần xác định quyền và retention |

Một người chỉ xem file schema có thể chú ý CH-02, CH-03 và CH-05, nhưng bỏ qua CH-04, CH-08, CH-09. **Checklist phải bao phủ cả thay đổi “không có trong schema”.**

### 2.3. Ba góc nhìn phải có trong cuộc họp phát hành

**Provider:** “Tôi triển khai route và business rules mới như thế nào?”

**Consumer:** “Các giả định trong SDK, ứng dụng mobile, worker và quy trình đối soát của tôi có còn đúng không?”

**Vận hành và bảo mật:** “Một thay đổi ở cache, retry, timeouts, scopes hoặc webhook có làm tăng lỗi, tạo trùng hay lộ dữ liệu không?”

Không nên để chỉ một team tự định nghĩa “tương thích” mà không nhìn các consumer quan trọng.

## 3. Khái niệm tương thích: không chỉ có hai giá trị có/không

### 3.1. Bốn mức đánh giá thực tế

| Phân loại | Diễn giải | Ví dụ |
| --- | --- | --- |
| **Tương thích trong điều kiện đã công bố** | Client hợp lệ theo contract hiện tại vẫn hoạt động đúng | Thêm endpoint mới độc lập, không làm thay đổi endpoint cũ |
| **Có nguy cơ gây gián đoạn** | Có thể là mở rộng theo schema nhưng phụ thuộc hành vi client thực | Thêm enum status, thêm field trong response |
| **Breaking change** | Một client hợp lệ theo hợp đồng cũ có thể thất bại hoặc hiểu sai mà không được nâng cấp | Đổi tên trường bắt buộc, thay path, bắt buộc request field mới |
| **Không đủ bằng chứng** | Chưa biết consumer/semantics hoặc chưa kiểm thử | Thay timeout nhưng không có dữ liệu p99 và hành vi retry |

Mức “không đủ bằng chứng” không nên bị ép thành `PASS` vì cần chốt lịch. Với hệ thống quan trọng, thiếu bằng chứng chính là một **lý do NO-GO hoặc cần giảm phạm vi phát hành**.

### 3.2. Backward và forward compatibility

**Backward compatibility** thường được hiểu là **consumer cũ** tiếp tục làm việc đúng với **provider mới** trong phạm vi contract cũ. **Forward compatibility** đề cập khả năng một bên cũ chấp nhận dữ liệu/thông điệp từ bên mới theo quy ước mở rộng, ví dụ client bỏ qua trường response không biết tới.

Hai chiều không tự suy ra từ nhau. Một server mới có thể chấp nhận request body cũ, nhưng client cũ vẫn lỗi khi server trả enum mới. Với webhook, **provider webhook mới** gửi payload mới tới **receiver cũ** cũng cần một góc đánh giá riêng.

### 3.3. Tương thích cú pháp, ngữ nghĩa và hành vi

| Lớp | Thay đổi cần hỏi | Ví dụ phá vỡ dù JSON còn hợp lệ |
| --- | --- | --- |
| **Cú pháp / shape** | Tên field, kiểu dữ liệu, required/nullability, media type | `estimatedDeliveryAt` đổi thành object |
| **Ngữ nghĩa** | Trường/cờ/mã lỗi thật sự có ý nghĩa gì? | `amount` từ đơn vị VND chuyển sang đơn vị nhỏ hơn |
| **Hành vi** | HTTP method/status, side effects, ordering, retry | POST `201` chuyển `202` |
| **Bảo mật** | Ai được gọi, xem field nào, scope nào? | Thêm scope bắt buộc cho consumer cũ |
| **Thời gian / độ tin cậy** | Timeout, rate limit, retry, freshness | Giảm deadline hoặc kéo dài TTL |
| **Tương tác giữa các hệ thống** | Webhook, event, idempotency, callback | Event phát theo thứ tự khác |

**Một diff không có dòng JSON nào thay đổi vẫn có thể là breaking change** nếu server sửa cách diễn giải field, điều kiện idempotency hoặc thời gian tồn tại của operation.

### 3.4. “Additive = non-breaking” chỉ đúng trong điều kiện

Thêm response field thường được xem là mở rộng an toàn **nếu consumer theo hợp đồng chịu được trường lạ**. Nhưng:

- Một client dùng strict decoder có thể từ chối unknown property.
- Một mobile app dùng enum exhaustive có thể crash hoặc rơi vào nhánh sai khi thêm giá trị.
- Một field có dữ liệu nhạy cảm mới có thể làm thay đổi cacheability và quyền.
- Thêm một validation rule “hợp lý hơn” có thể từ chối request từng hợp lệ.
- Thêm scope được yêu cầu là thay đổi quyền, không phải chỉ thêm chuỗi trong spec.

Do đó, ghi rõ **điều kiện** của kết luận tương thích, rồi kiểm chứng bằng consumer contract tests và telemetry.

## 4. Bước đầu tiên của checklist: lập phạm vi thay đổi

### 4.1. Dùng baseline rõ ràng

Không review từ trí nhớ hoặc chỉ từ nhánh code hiện tại. Bản thay đổi cần so với:

1. **Hợp đồng đang được public và hỗ trợ**: OpenAPI, AsyncAPI, schema, tài liệu lỗi và usage rules.
2. **Hành vi production thực sự** nếu khác với spec: ghi nhận độ lệch, không tự cho đó là hợp đồng chính thức.
3. **Các phiên bản còn được hỗ trợ**, không chỉ release liền trước.
4. **Consumer đang hoạt động** và khả năng nâng cấp của từng nhóm.

Nếu team có nhiều regional deployment, không được mặc định tất cả vùng đều đang ở cùng một bản.

### 4.2. Inventory endpoint chịu ảnh hưởng

Một bảng thay đổi tối thiểu:

| Change ID | Endpoint/event | Trước | Sau | Consumer nghi vấn | Owner |
| --- | --- | --- | --- | --- | --- |
| CH-02 | `GET /v1/shipments/{id}` | `IN_TRANSIT / DELIVERED` | Thêm `RETURNED` | Mobile app, WMS worker | API team |
| CH-03 | `GET /v1/shipments/{id}` | `estimatedDeliveryAt: string/null` | `deliveryWindow: object` | Partner portal | API team |
| CH-04 | `POST /v1/shipments` | `201` và ID sẵn có | `202` và operation ID | ERP connector | Workflow team |
| CH-05 | `POST /v1/shipments` | `warehouseId` không bắt buộc | Bắt buộc | 3PL integrations | Domain owner |
| CH-08 | `GET /v1/shipments/{id}` | `private, no-store` | Shared cache đề xuất | Mọi tenant | Security |

Chỉ ghi “refactor API” trong release note là không đủ. Checklist cần **thay đổi quan sát được từ bên ngoài** và owner chịu trách nhiệm.

### 4.3. Phạm vi gồm cả phần không nhìn thấy từ route

Thay đổi có thể nằm trong:

- Data contract và serialization.
- HTTP status, header, redirect, cache directive.
- Error code, Problem Details và cách phân loại lỗi.
- Pagination/filter/sort/default.
- Authentication và authorization.
- Idempotency key, conditional update, transaction và event ordering.
- Async job, callback, webhook và delivery retry.
- Throttle, rate limit, timeout, retry và circuit breaker.
- SDK/code generator, ví dụ tài liệu, schema validation.
- Data retention, privacy, auditing và chính sách xóa.
- Các hành vi khi dependency lỗi, fallback hoặc thông tin stale.

**Scope rõ ràng là điều kiện tiên quyết** để thực hiện những phần còn lại của checklist.

## 5. Nhóm A — Kiểm tra request contract

### 5.1. Những câu hỏi phải trả lời

- Route/path có đổi tên, thay phân cấp hoặc chuyển tham số không?
- HTTP method có đổi, hoặc ý nghĩa `GET`/`PUT`/`PATCH`/`POST` khác trước không?
- Query parameter có đổi tên, required, default, giới hạn, encoding hoặc cách xử lý khi không biết tới không?
- Path/query/header có thay đổi quy tắc chữ hoa/chữ thường, kiểu dữ liệu hoặc khoảng giá trị không?
- `Content-Type` hoặc `Accept` có khác? Có còn hỗ trợ media type cũ không?
- Request body có thay kiểu, rename, required, nullable, format, unit hoặc độ dài không?
- Những giá trị trước được chấp nhận có nay bị từ chối bởi validation mới không?
- Những request trước đó có side effect nào nay xảy ra khác hoặc nhiều lần?

### 5.2. Thêm required field mới là breaking đối với request cũ

Trước:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

Sau:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "warehouseId": "WH-03"
}
```

Nếu server mới **bắt buộc** `warehouseId` với mọi request, một client theo contract cũ vẫn gửi body trước đó sẽ nhận lỗi. Cách tiến hóa có thể là:

1. Trước mắt cho phép thiếu `warehouseId` và dùng nguồn dữ liệu/ngữ cảnh có thẩm quyền để suy ra **một cách không mơ hồ** khi được phép.
2. Phát hành trường như tùy chọn, tài liệu hóa semantics, cập nhật SDK và thông báo migration.
3. Đo lượng consumer còn gửi thiếu và hỗ trợ nâng cấp.
4. Chỉ chuyển sang bắt buộc trong **contract version mới** hoặc sau quy trình có đồng thuận theo chính sách tương thích.

**Không tự đặt default `warehouseId=WH-DEFAULT`** nếu thực tế kho ảnh hưởng phí giao, quyền hoặc vận hành; default bịa có thể “giữ tương thích” trên giấy nhưng tạo tác dụng phụ sai.

### 5.3. Thay kiểu dữ liệu có thể gây lỗi chính xác

Ví dụ:

```json
{"weight": 2.5}
```

Nếu `weight` trước là kilogram nhưng giờ server diễn giải là gram, schema vẫn là `number` nhưng **ngữ nghĩa bị phá vỡ nặng**. Cần đổi tên/contract hoặc công bố field có đơn vị và chuyển đổi rõ, không dựa vào nhãn UI.

Tương tự, đổi `orderId` từ chuỗi sang số có thể mất leading zero; đổi số tiền từ integer nhỏ sang floating-point có thể gây sai rounding/precision.

### 5.4. Điều kiện validation mới

Giả sử `deliveryNote` trước hỗ trợ 500 ký tự, nay giảm còn 100 ký tự. Request dài 300 ký tự từng hợp lệ sẽ bị từ chối.

Ngay cả khi lý do là “tăng bảo mật”, đây vẫn là thay đổi hành vi cần:

- Đánh giá dữ liệu/consumer thực tế.
- Giải thích giới hạn mới và mã lỗi.
- Có kế hoạch chuyển đổi hoặc chấp nhận breaking change theo chính sách.
- Không dùng việc cập nhật OpenAPI như bằng chứng consumer tự nâng cấp.

Ngược lại, **nới** giới hạn cũng cần test an toàn và downstream: hệ thống ghi nhận có thể chỉ lưu 100 ký tự, làm mất dữ liệu dù ingress cho 500.

### 5.5. Header và hành vi versioning

Một SDK có thể phụ thuộc `Idempotency-Key`, `If-Match`, `Authorization`, `Accept`, `Content-Type` và custom trace headers. Việc đổi header bắt buộc hoặc thay semantics của header cần kiểm tra:

| Header/nhóm | Câu hỏi phát hành |
| --- | --- |
| `Authorization` | Credential/scheme hoặc scope mới có làm client cũ bị từ chối? |
| `Idempotency-Key` | Scope, TTL, same-payload và retry semantics có giữ nguyên? |
| `If-Match` | Có bắt buộc precondition mới? ETag có còn tương thích? |
| `Content-Type` | Client cũ gửi JSON như trước có còn được chấp nhận? |
| `Accept` | Default representation hoặc media type có đổi? |
| Correlation/tracing | Client đã tích hợp theo header công bố có bị mất trace ID không? |

Một header chỉ dùng nội bộ vẫn có thể là **contract** nếu consumer đã được hướng dẫn dựa vào nó.

## 6. Nhóm B — Kiểm tra response contract và ý nghĩa dữ liệu

### 6.1. Mỗi response cần review cả schema lẫn semantics

- Field nào bị **xóa/đổi tên/đổi vị trí**?
- Field nào từ required thành optional hoặc ngược lại?
- Field từng có giá trị nay có thể trả `null`?
- Number/string/boolean/array/object có đổi kiểu không?
- Có giá trị enum mới, trạng thái không biết tới hoặc mã mới không?
- Có thay đổi đơn vị, timezone, precision, rounding, business meaning không?
- Thứ tự collection hay thứ tự phần tử có còn bảo đảm như trước?
- Field nhạy cảm có được thêm vào representation công khai không?
- Header như `ETag`/`Cache-Control`/`Location`/`Retry-After` có còn đúng?

### 6.2. Trước/sau khi đổi trường thời gian giao

Trước:

```json
{
  "id": "SHP-9027",
  "estimatedDeliveryAt": "2026-11-29T10:00:00Z"
}
```

Sau nếu đổi trực tiếp:

```json
{
  "id": "SHP-9027",
  "deliveryWindow": {
    "start": "2026-11-29T08:00:00Z",
    "end": "2026-11-29T12:00:00Z"
  }
}
```

Consumer cũ truy cập `estimatedDeliveryAt` có thể không còn nhận thời điểm nào. Hơn nữa, một **khoảng thời gian** không tương đương một **timestamp**: không thể tùy tiện chọn `start` rồi gọi nó là estimate cũ.

Một phương án chuyển tiếp có thể là **giữ trường cũ với nghĩa chính xác, đồng thời thêm trường mới**, chỉ khi có thể tính trường cũ trung thực. Nếu không còn một timestamp tương đương, cần giới thiệu contract/version mới và lộ trình migration rõ, thay vì “alias” với giá trị bịa.

### 6.3. Mở rộng enum có thể phá consumer nghiêm ngặt

Trước:

```json
{"status":"IN_TRANSIT"}
```

Sau:

```json
{"status":"RETURNED"}
```

Một client:

```text
switch (shipment.status):
    IN_TRANSIT -> showTracking()
    DELIVERED  -> closeShipment()
    default    -> throw "Unexpected status"
```

có thể fail khi thêm `RETURNED`. Nếu contract trước yêu cầu client **chấp nhận trạng thái mới không biết tới** và xử lý an toàn, thay đổi có thể phù hợp; nhưng phải có **consumer tests** và xử lý default trong SDK. Với trạng thái ảnh hưởng tiền hoặc quyền, “unknown → thành công” thường nguy hiểm; cần safe fallback hoặc dừng tác vụ.

### 6.4. Trường mới trong response không hoàn toàn miễn phí

Thêm `trackingUrl` phải xét:

- Có chứa token hoặc signed URL không?
- URL có phải domain được phép mở? Có quyền hiển thị cho mọi tenant không?
- Client có parse strict và từ chối extra field không?
- JSON lớn hơn có ảnh hưởng performance, egress, cache/CDN không?
- Trường mới có ổn định hay thay đổi liên tục khiến ETag/chính sách cache đổi?
- Có dùng `null`, field absent hay empty string để biểu diễn chưa có URL?

Thêm field là cơ hội mở rộng, nhưng **vẫn cần kiểm tra toàn diện** trước khi tuyên bố non-breaking.

### 6.5. Không đổi semantics âm thầm

Ví dụ `estimatedDeliveryAt` từ “ETA của carrier” đổi thành “mô hình dự đoán nội bộ”. Body và kiểu `string` không đổi, nhưng consumer đang dùng nó làm cơ sở SLA có thể hiểu sai. Một trường dữ liệu còn cần contract về **nguồn, độ tin cậy, điều kiện cập nhật, phạm vi thời gian và trường hợp không có giá trị**.

Trong trường hợp mới, có thể thêm `estimateSource`/`asOf` và công bố chính sách thay vì gọi hai nguồn là tương đương. Nếu mức bảo đảm thật sự giảm, có thể là breaking behavioral change dù schema diff không tìm thấy.

## 7. Nhóm C — Kiểm tra HTTP status, error contract và retry guidance

### 7.1. Thành công không chỉ là 2xx

Một API trả `200`, `201`, `202` hoặc `204` có những cam kết khác nhau:

| Thay đổi | Câu hỏi cần review |
| --- | --- |
| `201 Created` → `202 Accepted` | Resource đã tồn tại chưa? Client phải poll operation ở đâu? |
| `200 OK` → `204 No Content` | Client có đang cần response body và ETag không? |
| `201` bỏ `Location` | SDK có dùng URL để GET tài nguyên vừa tạo không? |
| `200` → `206 Partial Content` | Có thực sự là HTTP range response hay bị dùng sai nghĩa cho partial business data? |
| `304 Not Modified` khi GET có điều kiện | Client có bản cache hợp lệ để tái dùng không? Quyền đã được kiểm tra chưa? |
| Redirect mới `301`/`307`/`308` | Method, body, auth header và redirect policy của client có an toàn không? |

Trong ví dụ CH-04, chuyển từ `201` sang `202` **không thể coi là đổi mã nhỏ**. Với `201`, server mô tả việc tạo tài nguyên đã hoàn tất theo contract; với `202`, server chỉ thông báo đã nhận yêu cầu để xử lý, **kết quả cuối chưa được cam kết**. Client phải thay đổi quy trình.

### 7.2. Kiểm tra từng nhóm lỗi

| Nhóm | Cần giữ hoặc công bố |
| --- | --- |
| `400` / `422` | Phân biệt request sai cú pháp hay validation theo chính sách; field errors có path và code ổn định |
| `401` / `403` / `404` | Chứng thực, quyền, chính sách che giấu tài nguyên và `WWW-Authenticate` khi phù hợp |
| `409` | Xung đột trạng thái nghiệp vụ; consumer có được retry ngay không? |
| `412` / `428` | Conditional request, ETag cũ hoặc thiếu precondition |
| `413` / `415` | Kích thước body, media type và thông báo tương thích |
| `429` | Quota/rate limit phía caller và `Retry-After` nếu được công bố |
| `500` / `502` / `503` / `504` | Lỗi server/gateway/dependency, timeout và kết quả thao tác có thể chưa rõ |

**Không tự động retry mọi mã 5xx** và không cho rằng request ghi chưa thực hiện nếu client nhận `503` hoặc timeout. Lần ghi đầu có thể đã commit trước khi response bị mất.

### 7.3. Problem Details và mã lỗi ổn định

Trước bản phát hành:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/carrierId", "code": "UNKNOWN_CARRIER"}
  ]
}
```

Sau bản phát hành nếu chỉ đổi thành `400`:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path": "/carrierId", "code": "UNKNOWN_CARRIER"}
  ]
}
```

Body gần như giống nhau, nhưng consumer có thể phân biệt nhánh xử lý theo HTTP `422`. Vì vậy phải:

1. Xác định lý do đổi status và tiêu chuẩn của API.
2. Kiểm tra consumer/SDK đang phân nhánh theo HTTP status, `type` hay `code`.
3. Nếu bắt buộc đổi, lên lộ trình song song/versioning hoặc kế hoạch migration.
4. Giữ `status` trong Problem Details tương ứng với HTTP status của response.
5. Test body lỗi không chứa thông tin nhạy cảm hoặc stack trace nội bộ.

`violations` và `code` là **extension của API minh họa**, không phải trường chuẩn bắt buộc trong mọi Problem Details. Đường dẫn lỗi có thể dùng JSON Pointer nếu hợp đồng đã quy định; **đổi format đường dẫn trường** cũng có thể phá client hiển thị lỗi form.

### 7.4. Retry-After và semantics retry

Nếu provider đổi chính sách `Retry-After: 10` thành không phát header, SDK có thể chuyển từ retry có hướng dẫn sang exponential backoff mặc định. Khi thêm `Retry-After` cũng phải công bố **ý nghĩa**: đây là hướng dẫn thời điểm thử lại, không phải bảo đảm request cũ đã rollback hoặc lần sau chắc chắn thành công.

Release checklist cần review **status + error code + retry advice + side effect semantics** cùng một nhóm, không tách chúng thành bốn công việc rời nhau.

## 8. Nhóm D — Authentication, authorization và quyền riêng tư

### 8.1. Bất kỳ thay đổi scope nào đều có thể ảnh hưởng tích hợp

Đội bảo mật muốn tăng yêu cầu cho `GET /v1/shipments/{id}` từ scope `shipments:read` thành `shipments:read:sensitive`. Một client cũ với token hợp lệ theo hợp đồng trước có thể nhận `403`.

Trước khi phát hành:

- Scope/role nào **được thêm, bỏ hoặc đổi tên**?
- Token cũ còn hiệu lực đến khi nào? Có cơ chế cấp quyền mới không?
- Object-level authorization còn kiểm tra đúng tenant/carrier assignment?
- Có đổi cách `401`, `403` hoặc `404` che giấu resource?
- Có tăng quyền của webhook sender/worker không?
- Có mở field dữ liệu cá nhân ở response mới hoặc log mới?
- Có thay đổi session lifetime, clock skew, mTLS certificate hoặc API key rotation?

**Thay chính sách bảo mật có thể cần áp dụng khẩn**, nhưng vẫn phải coi ảnh hưởng tới consumer là một **rủi ro phát hành** và chuẩn bị hướng dẫn/cơ chế phối hợp phù hợp. Không vì “security change” mà mặc định tương thích.

### 8.2. Field-level authorization khi thêm response data

`trackingUrl` có thể là một URL chứa token dùng để xem vị trí người nhận. Việc thêm field này vào `GET` công khai có thể lộ thông tin ngoài quyền.

Checklist:

| Câu hỏi | Điều cần chứng minh |
| --- | --- |
| Ai có quyền xem field mới? | Chính sách theo principal/tenant/resource |
| URL có được chia sẻ hoặc hết hạn không? | Thiết kế token/signed URL, TTL, revoke |
| Có bị cache tại edge/shared cache không? | `Cache-Control`, key scope, data classification |
| Field có xuất hiện trong log/analytics không? | Redaction/retention và quyền truy cập |
| SDK serializes hay hiển thị tự động? | Không tự gửi dữ liệu sang bên thứ ba ngoài yêu cầu |

**Thêm field có thể là breaking về bảo mật dù rất “additive” trong JSON.**

### 8.3. Sự tương thích của kiểm soát quyền theo tài nguyên

Đổi cách kiểm tra `carrierId` từ request body sang assignment trong DB có thể sửa một lỗ hổng, nhưng client cũ có thể bị từ chối nếu từng gửi event cho shipment không được gán quyền đúng. Cần giữ nguyên **nguyên tắc an toàn**; cách migration không được nới quyền ngoài chính sách chỉ để qua test.

### 8.4. Quyền riêng tư, retention và cache

Nếu đội sản phẩm muốn tăng HTTP cache TTL của GET shipment:

- Response có số điện thoại, địa chỉ, tracking link hay thông tin được cá nhân hóa không?
- `Cache-Control: private, no-store` có bị thay bằng `public` hoặc `s-maxage` không?
- Cache key có bao gồm mọi chiều tenant/role hoặc việc lưu ở shared cache bị cấm?
- Khi quyền bị thu hồi, CDN/cache có còn trả response cũ không?
- Có bản cache ở browser, gateway, Redis, in-process và đối tác nào cần purge không?
- Chính sách lưu dữ liệu cá nhân có đáp ứng được việc xóa/retention không?

**Tăng hit ratio không được đánh đổi cách ly tenant hoặc khả năng thu hồi quyền.** Đối với CH-08, nếu không có bằng chứng kiểm soát shared cache, nên phân loại **NO-GO**.

## 9. Nhóm E — Idempotency, concurrency và tính nhất quán

### 9.1. Một endpoint vẫn giữ schema nhưng đổi rủi ro tạo trùng

`POST /v1/shipments` vẫn nhận cùng JSON, nhưng backend mới chuyển qua worker bất đồng bộ. Nếu client timeout, nó có thể gửi lại request. Checklist phải xác minh:

- `Idempotency-Key` còn được chấp nhận?
- Key có được giữ qua queue và worker không?
- Scope của key là gì: tenant, account, operation hay toàn dịch vụ?
- Cùng key/cùng payload trả kết quả tương thích như trước?
- Cùng key/khác payload bị từ chối theo contract?
- TTL của key có đổi? Nó có bao phủ thời gian retry/operation không?
- Có thể tra cứu operation theo key hoặc business ID sau khi response mất?
- Có phát side effect hai lần khi một worker retry?

**Không thể kết luận “không breaking” vì JSON POST không đổi.** Chuyển điểm commit/ACK có thể thay đổi **thời điểm tài nguyên tồn tại và tình huống unknown outcome**.

### 9.2. ETag và conditional update

Nếu `PUT /v1/shipments/{id}` trước đây chấp nhận update không điều kiện, nay server yêu cầu:

```http
If-Match: "shipment-9027-v7"
```

thì client cũ thiếu header có thể nhận `428 Precondition Required`. Đây có thể là thay đổi an toàn để chống lost update, nhưng **phá hành vi cũ**. Cần:

1. Công bố cách GET ETag.
2. Giải thích `If-Match` dùng strong comparison và `412` khi validator cũ.
3. Cập nhật SDK, code mẫu, bài kiểm thử điều kiện cạnh tranh.
4. Không “tự bơm” ETag mới cho request từ body cũ, vì có thể làm mất cập nhật của người khác.
5. Có kế hoạch chuyển đổi cho các consumer chưa dùng conditional update.

### 9.3. Thay đổi transaction, ordering và eventual consistency

Những điều cần hỏi khi đổi database, queue hoặc nguồn đọc:

- Sau `201/200`, GET kế tiếp có thấy resource vừa ghi theo contract không?
- Một event mới có thể tới consumer trước event cũ không?
- Version/sequence có đổi phạm vi hoặc semantics không?
- Có thêm replica lag và biến read-your-writes thành eventual consistency không?
- Việc áp dụng hai update đồng thời còn bảo vệ lost update không?
- Event và tác dụng phụ có được ghi nhất quán bằng transaction/outbox?
- Thao tác không còn nguyên tử với các resource liên quan?

Nếu server mới trả `200` rồi chỉ ghi dữ liệu **về sau** mà contract cũ hứa đã commit, đây là một thay đổi **durability/consistency** cần xem xét như breaking, không chỉ là tối ưu backend.

### 9.4. Sơ đồ chuyển trạng thái khi thêm async

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING: Đã lưu operation bền vững
    PENDING --> RUNNING: Worker nhận việc
    RUNNING --> SUCCEEDED: Resource đã tạo
    RUNNING --> FAILED: Thất bại cuối cùng
    RUNNING --> PENDING: Retry nội bộ trong policy
    SUCCEEDED --> [*]
    FAILED --> [*]
```

Nếu đội phát hành CH-04, cần công bố:

- State machine của operation; có thể có `CANCELLED` hoặc `EXPIRED` không?
- `202` được trả **sau durable accept**, không phải sau khi nhận một request rồi bỏ.
- `Location`/`operationId` và endpoint polling.
- Retention của operation và thời hạn biết kết quả.
- Cách retry cùng ý định, idempotency và reconciliation khi outcome chưa rõ.
- Khi nào shipment resource chính có thể GET được.
- Error cuối cùng thể hiện ở operation, không bị giấu sau status HTTP `202`.

### 9.5. Đổi mức nhất quán phải kiểm tra dữ liệu cuối

Một test chỉ kiểm tra `202` đã trả không đủ. Test cần chứng minh:

```text
POST cùng ý định + cùng Idempotency-Key hai lần
  -> tối đa một shipment logic được tạo trong phạm vi cam kết
  -> operation trả trạng thái nhất quán
  -> event downstream không tạo hai nhãn/số dư/tác dụng phụ
```

Những khẳng định trên có thể cần integration test với DB, queue và worker thật, không chỉ mock controller.

## 10. Nhóm F — Tác vụ dài, webhook và event contract

### 10.1. Webhook là một API theo hướng ngược

Shipment provider vừa là **server HTTP** đối với client GET/POST, vừa là **sender** khi phát:

```http
POST /partner/webhooks HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt-0192
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature>

{
  "eventId": "evt-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027"
}
```

Thay đổi webhook có thể ảnh hưởng **receiver của partner**, dù OpenAPI của Shipment API không đổi.

### 10.2. Checklist cho event/webhook

| Bề mặt thay đổi | Câu hỏi |
| --- | --- |
| Event name/type | Có thêm, đổi hoặc bỏ event type? |
| Envelope | `eventId`, `eventType`, `occurredAt`, `schemaVersion` có đổi? |
| Data payload | Schema field, nullable, enum, units, ordering? |
| Signature | Signing input/raw bytes/canonicalization, thuật toán, key ID, secret rotation? |
| Replay defense | Timestamp window, event ID ổn định qua retry, dedup TTL? |
| Delivery | At-least-once, retry backoff, max retry duration, ACK semantics? |
| Ordering | Sequence/version per resource, delivery out of order? |
| Authorization | Sender identity có quyền với resource/tenant/event type không? |
| Failure handling | Dead letter, manual replay, reconciliation? |
| Consumer compatibility | Receiver cũ có parse được event mới và bỏ qua event không hỗ trợ an toàn? |

### 10.3. Thay đổi signing format là thay đổi hợp đồng bảo mật

Nếu bản cũ ký HMAC trên `rawBody` mà bản mới ký `timestamp + "." + rawBody`, receiver cũ sẽ từ chối chữ ký, dù body giống hệt. Một migration có thể dùng **signature version rõ ràng và khoảng chồng lấp có giới hạn**, theo provider/receiver contract, thay vì thay thuật toán âm thầm trong một đêm.

Không hỗ trợ thuật toán yếu hoặc chấp nhận khóa do request tự chỉ tới chỉ để “giữ tương thích”.

### 10.4. Khi thêm event type mới

Một receiver có thể có switch exhaustive cho các event đã biết. Thêm `shipment.returned` cần kiểm tra:

- Có gửi tới receiver cũ chưa hỗ trợ không?
- Unknown event được ACK và bỏ qua an toàn hay lỗi?
- Việc bỏ qua event có làm business state sai không?
- Có cơ chế subscribe per-event để chỉ gửi cho consumer đã opt-in?
- Có version/evolution policy cho event schema?

**Bỏ qua event mới an toàn về parser không có nghĩa an toàn về nghiệp vụ.** Ví dụ đối tác cần ngừng hoàn tiền khi kiện bị trả về; bỏ qua event có thể gây quyết định sai. Có thể cần một API đối soát trạng thái.

## 11. Nhóm G — Collection queries, phân trang và hợp đồng dữ liệu lớn

### 11.1. Đừng coi thay đổi filter/sort/default là nội bộ

Consumer có thể đang:

- Gọi `GET /v1/shipments?status=IN_TRANSIT`.
- Lấy tối đa `limit=100` mỗi trang.
- Dùng `cursor` để chạy đồng bộ theo lịch.
- Dựa vào thứ tự mặc định `createdAt desc`.
- Dừng khi `nextCursor=null`.

Một thay đổi sort mặc định, TTL cursor hoặc quy tắc filter có thể gây **bỏ sót hoặc xử lý trùng** ngay cả khi request/response vẫn hợp lệ.

### 11.2. Checklist cụ thể

| Thành phần | Cần kiểm tra |
| --- | --- |
| Default sort | Thứ tự có đổi và có ổn định khi nhiều record cùng key? |
| Filter semantics | Inclusive/exclusive, timezone, case sensitivity, status mapping |
| Limit/page size | Min/max/default có đổi; client cũ có bị từ chối hoặc âm thầm cap? |
| Cursor | Opaque format, thời hạn, scope với filter/sort và quy tắc xử lý hết hạn |
| Offset pagination | Dữ liệu đang thay đổi có thể tạo trùng/bỏ sót như thế nào? |
| Total count | Chính xác, ước lượng hay không cung cấp; ý nghĩa có đổi? |
| Empty result | Tập rỗng đã được xác minh khác lỗi dependency thế nào? |
| Authorization | Pagination không cho lộ bản ghi tenant khác |
| Rate/response size | Thay limit có ảnh hưởng performance và chi phí consumer? |

### 11.3. Ví dụ giảm limit

Trước:

```http
GET /v1/shipments?limit=100 HTTP/1.1
```

Sau, server chỉ hỗ trợ tối đa `limit=50`. Có hai hành vi khác nhau:

1. **Trả validation error** cho `limit=100`: client cũ có thể thất bại.
2. **Tự cap xuống 50**: client cũ vẫn nhận `2xx` nhưng nếu dùng số phần tử 100 để suy ra kết thúc trang, có thể **bỏ sót dữ liệu**.

Do đó, không kết luận phương án 2 luôn non-breaking. Cần định nghĩa rõ `hasMore`, `nextCursor` và semantics khi server cap.

### 11.4. Ví dụ thay cấu trúc response trang

Trước:

```json
{
  "data": [{"id":"SHP-9027"}],
  "nextCursor": "eyJvZmZzZXQiOjEwMH0",
  "hasMore": true
}
```

Sau nếu đổi `nextCursor` thành `nextPageToken` mà không giữ field cũ, consumer có thể dừng sai. Nếu muốn thay, có thể cung cấp cả hai trường trong giai đoạn migration khi semantics cho phép, hoặc phát hành phiên bản contract mới.

**Cursor nên được client coi là opaque**, không parse để tính offset/version nội bộ. Nhưng provider cũng không nên giả mọi consumer đã tuân điều này mà bỏ qua test/telemetry cho client thực.

## 12. Nhóm H — Hiệu năng, cache, giới hạn và độ tin cậy vận hành

### 12.1. Những thay đổi có thể phá SLA mà không đổi schema

- Giảm timeout từ 20 giây xuống 5 giây.
- Giảm max request body từ 2 MiB xuống 512 KiB.
- Đổi rate limit từ 100 request/giây sang 20 request/giây.
- Bật circuit breaker theo dependency nhưng thay lỗi `504` thành `503`.
- Thay retry policy làm một lệnh POST được thử lại nhiều lần ở backend.
- Chuyển từ read primary sang read replica, tạo khoảng đọc stale.
- Tăng HTTP `max-age` từ 30 giây lên 15 phút.
- Bật `stale-if-error` cho dữ liệu trước đây chỉ trả realtime.
- Đổi cơ chế gzip/streaming, ảnh hưởng client cũ hoặc proxy.
- Đổi max concurrency/pagination khiến tail latency tăng.

Tất cả đều cần đánh giá **từ phía consumer**, dù endpoint, JSON và mã thành công không đổi.

### 12.2. HTTP caching là phần hợp đồng

Ví dụ trước:

```http
Cache-Control: private, no-store
ETag: "shipment-9027-v7"
```

Sau nếu đổi:

```http
Cache-Control: public, s-maxage=600
```

Với shipment cá nhân hóa, đây là rủi ro **lộ dữ liệu qua shared cache** nếu không có bảo vệ tương ứng. Checklist không chỉ hỏi “có nhanh hơn không?”, mà phải hỏi:

1. Response có dữ liệu cá nhân hay phân quyền theo principal không?
2. Cache key có phân biệt tenant và representation đúng không?
3. Khi quyền bị thu hồi, cache nào có thể tiếp tục trả dữ liệu?
4. `ETag`/`304` còn xác minh đúng selected representation và quyền hiện hành?
5. `max-age`/`s-maxage`/`private`/`no-store` có tương thích với chính sách?
6. Có dữ liệu stale được dùng để quyết định thanh toán, giữ hàng hoặc quyền không?
7. Có đường purge browser/CDN/app cache, và độ trễ invalidation được đo không?

Nếu không chứng minh được câu 1–4 ở một thay đổi shared caching, không nên xem đó là tối ưu hiệu năng đơn thuần.

### 12.3. Timeouts và retry: kiểm thử kết quả chưa rõ

Giả sử `POST /v1/shipments` đã commit ở backend sau 6 giây nhưng API gateway timeout ở 5 giây. Client có thể nhận `504` hoặc mất kết nối, rồi tự retry. Dù thay đổi này không xuất hiện trong OpenAPI, nó có thể tạo **duplicate shipment** nếu thiếu idempotency.

Khi giảm timeout, cần đo:

- Phân phối p95/p99 latency, những request nào vượt ngưỡng mới.
- Transaction có tiếp tục chạy sau khi HTTP client bỏ cuộc không?
- Idempotency cache và operation lookup có đủ thời gian lưu không?
- Retry ở SDK/gateway/service có được phối hợp không?
- Circuit breaker/bulkhead/concurrency limit có đẩy thêm lỗi tạm?
- Có thay đổi SLA với đối tác không?

**Một lần timeout không chứng minh thao tác ghi chưa thực hiện.** Đây là một điều kiện quan trọng trong release checklist cho mọi endpoint có side effect.

### 12.4. Tối ưu response size cũng có thể là breaking

Đội phát triển loại bớt field khỏi response để giảm bandwidth. Nếu field đó thuộc contract đang hỗ trợ, việc loại bỏ là breaking. Phương án khác là cung cấp sparse fields hoặc projection tùy chọn với schema rõ, nhưng consumer cũ vẫn nhận representation đã cam kết trừ khi họ chủ động chọn format mới.

Không dùng “giảm chi phí egress” làm lý do bỏ field một cách im lặng.

## 13. Nhóm I — Phiên bản, thông báo thay đổi và thời gian ngừng hỗ trợ

### 13.1. Version là cách quản lý sự khác biệt, không thay thế compatibility analysis

Các cách biểu diễn version có thể gồm:

- Đường dẫn: `/v1/shipments`, `/v2/shipments`.
- Media type: `Accept: application/vnd.example.shipment-v2+json`, nếu API lựa chọn.
- Header version do provider định nghĩa.
- Event schema version trong envelope.
- Version của SDK/package và version của chính giao thức API.

**Không có một cách versioning duy nhất bắt buộc với mọi REST API.** Dù dùng cách nào, contract phải nêu **request nào chọn version gì**, thời hạn hỗ trợ, cách xử lý version không hỗ trợ, và có thể chạy song song các version hay không.

Tăng số phiên bản trong release pipeline mà **không tạo một đường tương thích cho client cũ** không tự giải quyết breaking change.

### 13.2. Một bản phát hành phần mềm khác một phiên bản hợp đồng

Ví dụ:

| Khái niệm | Ví dụ | Cách hiểu |
| --- | --- | --- |
| **Service build** | `2026.11.27.4` | Mã artifact đang triển khai |
| **Public API contract** | `/v1/shipments` | Tập cam kết consumer có thể dựa vào |
| **OpenAPI document revision** | `openapi revision r53` | Bản tài liệu machine-readable |
| **SDK package** | `logistics-sdk 2.7.0` | Thư viện đóng gói phía client |
| **Webhook schema version** | `shipment.delivered/2` | Cấu trúc và semantics event |
| **Database schema version** | Migration nội bộ | Chi tiết backend, thường không phải API public |

Một service build mới có thể **không đổi contract**. Ngược lại, cùng một `/v1` nhưng thay timeout, mã lỗi hoặc business meaning vẫn có thể là thay đổi hợp đồng. Phải đánh giá độc lập.

### 13.3. Chiến lược mở rộng rồi thu hẹp (expand–migrate–contract)

Khi cần rename field:

```mermaid
flowchart LR
    A["Expand: hỗ trợ field mới, giữ field cũ"] --> B["Publish docs + SDK migration"]
    B --> C["Migrate: consumer cập nhật và được đo"]
    C --> D["Contract: ngừng field cũ theo phiên bản/chính sách"]
```

**Expand:** thêm field mới mà không phá representation cũ, khi hai trường có nghĩa tương đương và có thể duy trì trung thực.

**Migrate:** thông báo thay đổi; cung cấp code mẫu, contract tests và telemetry để nhận ra consumer còn phụ thuộc field cũ.

**Contract:** loại bỏ field cũ **chỉ khi policy cho phép**, đã có version khác hoặc hoàn tất quy trình ngừng hỗ trợ với các consumer liên quan.

Nếu dữ liệu mới không thể map về ngữ nghĩa cũ mà không bịa, có thể phải **tách contract/version mới sớm**, không cố gắng duy trì song song bằng giá trị sai.

### 13.4. Deprecation khác ngừng hoạt động (sunset)

Một endpoint được đánh dấu **deprecated** có thể vẫn tiếp tục hoạt động trong giai đoạn được hỗ trợ. **Sunset** là thời điểm provider dự kiến ngừng cung cấp/đáp ứng một tài nguyên hoặc phiên bản theo chính sách đã công bố.

Checklist cần ghi:

- Khi nào công bố deprecation, bằng kênh nào?
- Consumer nào chịu ảnh hưởng và họ cần nâng cấp gì?
- Ngày dự kiến sunset, timezone và điều kiện thay đổi lịch?
- Có endpoint/version thay thế tương đương không?
- Có hướng dẫn di chuyển dữ liệu, credentials và webhook subscriptions không?
- Trước khi ngừng, đo consumer còn dùng contract cũ bằng cách nào?
- Khi vượt hạn, response/error sẽ như thế nào và ai hỗ trợ?

HTTP có thể hỗ trợ metadata như `Deprecation` và `Sunset` trong những thiết kế tuân chuẩn tương ứng, nhưng **không mặc định một header là đủ để thông báo đối tác**. Quan trọng vẫn là tài liệu, kế hoạch liên lạc và bảo đảm quá trình chuyển đổi.

### 13.5. Không xóa một version khi chưa biết còn ai dùng

Một app mobile có thể tồn tại nhiều tháng vì người dùng không cập nhật. Một worker on-premise của đối tác có thể chỉ được nâng cấp theo quý. Một webhook receiver cũ có thể do nhà cung cấp ngoài quản lý.

**Không có request trong 24 giờ** không tự chứng minh một consumer đã biến mất, đặc biệt với những flow hiếm như hoàn tiền hoặc dispute. Cần quan sát trong cửa sổ phù hợp, đối chiếu danh sách đăng ký và liên hệ owner các consumer quan trọng.

## 14. Nhóm J — Tài liệu, OpenAPI/AsyncAPI, SDK và ví dụ

### 14.1. Đừng để tài liệu chỉ mô tả “happy path”

Một contract hoàn chỉnh nên có:

- HTTP method/path, query/path/header, authentication và authorization.
- Request/response schemas, required/optional/nullability và giá trị enum.
- HTTP success/error status, Problem Details và error codes.
- Ví dụ **hợp lệ, dữ liệu biên, lỗi validation và concurrency conflict**.
- Idempotency, retry, timeout và khi outcome chưa rõ.
- Pagination/filter/sort và giới hạn.
- Conditional GET/PUT/PATCH, caching và freshness nếu có.
- Async job lifecycle, webhook signing/replay/ACK/dedup khi dùng.
- Compatibility/deprecation/version policy và changelog có khả năng kiểm tra.

Nếu SDK thay đổi nhưng tài liệu vẫn cũ, một consumer dùng raw HTTP có thể không nhận ra contract mới. Nếu OpenAPI mới nhưng code backend chưa thực hiện đúng, spec cũng không đủ. **Tài liệu, implementation và test phải thống nhất.**

### 14.2. OpenAPI diff rất hữu ích nhưng có giới hạn

Một so sánh machine-readable có thể phát hiện:

| Thay đổi dễ tìm bằng schema diff | Ví dụ |
| --- | --- |
| Remove path/method | Bỏ `DELETE /v1/shipments/{id}` |
| Request required field | Bắt buộc `warehouseId` |
| Response field removed | Bỏ `estimatedDeliveryAt` |
| Type/nullability changed | `string` → `object`, không còn nullable |
| Enum altered | Bỏ giá trị `IN_TRANSIT` hoặc thêm `RETURNED` |
| Response status/media type changed | Bỏ response `201`, thêm `202` |
| Parameter changed | `limit` max giảm từ 100 xuống 50 |
| Security requirements changed | Thêm OAuth scope bắt buộc |

Tuy nhiên, **máy diff thường không tự suy ra**:

- `shipment.status` vẫn là string nhưng có ý nghĩa nghiệp vụ khác.
- Rate limit/timeout thật của gateway đổi ngoài spec.
- Cache invalidation bị trễ khiến client dùng dữ liệu cũ hơn.
- State transition cho phép/từ chối thêm một trường hợp mà schema không mô tả.
- Same-payload idempotency được bảo đảm trong bao lâu.
- Webhook có chữ ký đúng nhưng field đã đổi nguồn có thẩm quyền.
- Một codepath mới tạo tác dụng phụ hai lần khi retry.

Vì vậy cần kết hợp **static diff + behavioral contract tests + kiểm thử vận hành/consumer**.

### 14.3. SDK và code generation có thể làm lộ lỗi tương thích

Một SDK typed có enum `Status { IN_TRANSIT, DELIVERED }` có thể:

- Throw khi gặp `RETURNED`.
- Map unknown enum thành `UNKNOWN`.
- Lưu raw string để consumer tự xử lý.

Hành vi phụ thuộc ngôn ngữ và cách generator được cấu hình. Khi thêm enum, cần **test các SDK còn được hỗ trợ**, không chỉ test một client JavaScript parse JSON mềm dẻo.

Tương tự, khi bỏ field, code đã compile với property cũ có thể vẫn chạy nhưng nhận `undefined`, dẫn tới **lỗi ngầm** thay vì crash dễ nhận biết.

### 14.4. Ví dụ request phải có thể đối chiếu bằng contract test

Ví dụ cũ:

```http
POST /v1/shipments HTTP/1.1
Content-Type: application/json

{"orderId":"ORD-5831","carrierId":"CAR-17"}
```

Nếu tài liệu mới chỉ đưa ví dụ có `warehouseId` và không nói rõ field bắt buộc, partner có thể không biết request cũ đã mất hiệu lực. Checklist phải xác minh **old examples vẫn chạy hoặc được đánh dấu migration**.

### 14.5. Changelog cần nói về tác động, không chỉ commit

Kém hữu ích:

```text
- Optimize fulfillment handler.
- Update shipping schema.
- Fix validation.
```

Hữu ích hơn:

```text
CH-05: POST /v1/shipments dự kiến yêu cầu warehouseId.
Tác động: request không có warehouseId sẽ bị từ chối ở contract mới.
Consumer cần làm: lấy warehouseId từ nguồn có thẩm quyền và gửi trong body.
Thời điểm: chỉ áp dụng cho /v2 sau khi migration /v1 hoàn tất.
Kiểm thử: consumer-contract test warehouse-old-request và warehouse-v2-required.
Owner liên hệ: API Integration Team.
```

Đây là ví dụ cấu trúc changelog, không phải thông báo phát hành thực tế.

## 15. Quy trình review trước release: từ thay đổi đến quyết định

### 15.1. Một đường đi rõ ràng

```mermaid
flowchart TD
    A["Nhận danh sách thay đổi + baseline contract"] --> B["Diff schema, docs và behavioral changes"]
    B --> C["Inventory consumer và bề mặt ảnh hưởng"]
    C --> D["Phân loại compatibility + risk"]
    D --> E{"Có breaking/risk cao?"}
    E -->|"Có"| F["Version/migration + security/domain review"]
    E -->|"Không"| G["Contract & integration tests"]
    F --> G
    G --> H{"Bằng chứng và acceptance gates đạt?"}
    H -->|"Không"| N["NO-GO / giảm phạm vi / sửa"]
    H -->|"Có"| I["Canary/rollout với metrics"]
    I --> J{"Chỉ số hậu phát hành đạt?"}
    J -->|"Không"| K["Stop/rollback/fallback đã chuẩn bị"]
    J -->|"Có"| L["Mở rộng rollout + công bố release"]
```

Phải ghi rõ **ai có quyền quyết định**, bằng chứng nào cần có và hành động khi không qua gate. Nếu không, checklist chỉ là tài liệu sau phát hành.

### 15.2. Bốn thời điểm kiểm tra

| Thời điểm | Mục tiêu | Đầu ra |
| --- | --- | --- |
| **Khi đề xuất thay đổi** | Phát hiện breaking sớm | Change ID, impact hypothesis, owner |
| **Trước merge/build** | Phát hiện schema diff và lỗi contract | CI results, review bảo mật/domain |
| **Trước rollout production** | Xác nhận consumer, migration, rollback, dashboard | GO/NO-GO có ký nhận |
| **Trong/sau rollout** | Đối chiếu tác động thật | Canary signals, incident actions, retrospective |

Nếu chỉ review ngay trước deploy, team có thể phát hiện cần migration nhiều tháng quá muộn. Checklist nên là **một phần của quá trình thiết kế thay đổi**.

### 15.3. Gợi ý phân vai

| Vai trò | Trách nhiệm chính |
| --- | --- |
| API owner | Chịu trách nhiệm quyết định cuối cùng về thay đổi hợp đồng và release plan |
| Domain owner | Xác minh semantics, bất biến và tác dụng phụ nghiệp vụ |
| Security/privacy reviewer | Xác minh auth, tenant isolation, dữ liệu nhạy cảm và retention |
| QA/contract testing | Thiết kế test cũ/mới, negative cases và lưu bằng chứng |
| Consumer representative | Xác nhận hành vi SDK/workflow thực của client |
| SRE/operations | Đánh giá rollout, observability, capacity và rollback |
| Documentation/SDK owner | Đồng bộ spec, examples, changelog và hướng dẫn migration |

Không bắt buộc mọi tổ chức có đủ các chức danh tách biệt, nhưng **trách nhiệm phải được gán người thực**.

## 16. Checklist release gate có thể dùng ngay

Để checklist hữu ích, nên dùng **mã kiểm tra, mức ưu tiên, bằng chứng và quyết định**, không chỉ một ô “Yes”.

### 16.1. Quy ước đánh giá

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Có bằng chứng đạt tiêu chí |
| **FAIL** | Có bằng chứng vi phạm |
| **N/A** | Không áp dụng và có lý do được reviewer chấp nhận |
| **PENDING** | Chưa có bằng chứng hoặc chờ consumer/owner xác nhận |

Phân mức ưu tiên:

- **P0:** có thể gây mất dữ liệu, thu tiền trùng, lộ dữ liệu, cấp quyền sai, làm hỏng các consumer quan trọng hoặc phá hợp đồng bắt buộc. `FAIL`/`PENDING` là **NO-GO** trừ khi phạm vi được loại khỏi release hoặc có cơ chế quyết định ngoại lệ theo chính sách đặc biệt.
- **P1:** ảnh hưởng rõ đến tương thích/độ tin cậy/hiệu năng nhưng có thể kiểm soát bằng migration, canary và giới hạn phạm vi. Cần kế hoạch giảm thiểu và owner.
- **P2:** yêu cầu tài liệu, cải thiện khả năng sử dụng, quan sát bổ sung; vẫn cần được ghi nhận với thời hạn.

Các mức là **quy ước kiểm tra nội bộ của bài học**, không phải chuẩn bắt buộc cho mọi tổ chức.

### 16.2. Bảng checklist trọng tâm

| ID | Mức | Câu hỏi/gate | Bằng chứng tối thiểu |
| --- | --- | --- | --- |
| R01 | P0 | Có baseline contract đã public và được hỗ trợ? | Link/revision của OpenAPI/docs đang chạy |
| R02 | P0 | Đã liệt kê mọi endpoint/event thay đổi và mọi chiều hành vi? | Change inventory có owner |
| R03 | P0 | Đã phân loại breaking/risky/compatible theo consumer? | Compatibility assessment có lý do |
| R04 | P0 | Request cũ còn hợp lệ, đúng semantics hoặc có migration? | Old-client fixtures, request tests |
| R05 | P0 | Response cũ còn được parse/hiểu đúng? | Consumer/SDK contract tests |
| R06 | P0 | Enum/nullability/field type/unit có được xem xét? | Schema diff và boundary tests |
| R07 | P0 | Status success/error và retry advice còn đúng? | HTTP response matrix |
| R08 | P0 | Scope, authentication, object/field authorization không bị nới sai? | Security test và sign-off |
| R09 | P0 | Cache/CDN không lộ dữ liệu chéo tenant hoặc quyền đã thu hồi? | Isolation tests, cache review |
| R10 | P0 | Thao tác ghi không tạo side effect trùng khi timeout/retry? | Idempotency + failure injection |
| R11 | P0 | Chống lost update/consistency bảo vệ bất biến tại điểm ghi? | Concurrency tests và DB assertions |
| R12 | P0 | Nếu sang async, đã có durable accept, operation lifecycle và reconciliation? | End-to-end async tests |
| R13 | P0 | Webhook signature/replay/auth/business dedup tương thích? | Receiver fixtures và security tests |
| R14 | P0 | Có rollback/stop strategy không làm sai dữ liệu? | Rollback rehearsal và constraints |
| R15 | P0 | Không có consumer quan trọng chưa được xét tới? | Consumer registry/owner acknowledgement |
| R16 | P1 | Pagination/filter/sort/cursor có đổi? | Pagination contract tests |
| R17 | P1 | Rate limit, timeout, queue và latency còn đáp ứng SLO? | Load tests + telemetry baseline |
| R18 | P1 | ETag/Cache-Control/TTL/freshness không giảm bảo đảm trái contract? | Header diff và freshness tests |
| R19 | P1 | SDK, tài liệu, examples và changelog đã đồng bộ? | Published artifact preview + tests |
| R20 | P1 | Đã lên migration/version/deprecation plan khi cần? | Timeline và thông báo consumer |
| R21 | P1 | Có canary/feature flag và tiêu chí ngừng? | Rollout plan + dashboards |
| R22 | P1 | Metrics phân biệt lỗi thật, retry, degraded, unknown outcome? | Dashboard và alert config |
| R23 | P1 | Contract tests trên nhiều phiên bản client/backend? | CI test matrix |
| R24 | P2 | Có runbook hỗ trợ và đường xử lý incident? | Link runbook, contact/owner |
| R25 | P2 | Có kế hoạch hậu phát hành và theo dõi consumer migration? | Follow-up owner và kỳ kiểm tra |

### 16.3. Cách dùng bảng, không đánh dấu chiếu lệ

Với CH-02 (enum mới), R05/R06 chỉ `PASS` khi có bằng chứng mobile/SDK cũ **xử lý `RETURNED` an toàn**, hoặc release plan giữ enum cũ cho những consumer chưa nâng cấp. Với CH-08 (shared cache), R08/R09 không thể `N/A` chỉ vì code nằm ở gateway chứ không ở controller.

Một ô `PASS` nên có ít nhất **mã test, link CI run hoặc biên bản review**, không chỉ ghi “đội đã xem”.

## 17. Biến checklist thành bằng chứng tự động trong CI

### 17.1. Static diff là cổng đầu tiên, không phải cổng cuối

Một pipeline minh họa:

```mermaid
flowchart TD
    A["Pull request thay API"] --> B["Validate OpenAPI/AsyncAPI/schema"]
    B --> C["Diff với contract supported"]
    C --> D["Phân loại breaking/risky/additive"]
    D --> E["Contract tests từ client cũ + mới"]
    E --> F["Behavioral/negative/integration tests"]
    F --> G["Security, concurrency, failure-injection tests"]
    G --> H["Generate release checklist và evidence links"]
    H --> I{"Các P0/P1 gates đạt?"}
    I -->|"Không"| N["Block merge/release theo policy"]
    I -->|"Có"| J["Review thủ công + rollout plan"]
```

Pipeline có thể dùng các công cụ kiểm tra tương thích OpenAPI, schema validators, consumer-driven contract testing hoặc integration suites của tổ chức. Không có một công cụ đơn lẻ tự phát hiện mọi breaking change.

### 17.2. Những kiểm tra nên tự động hóa

| Kiểm tra | Nguồn dữ liệu | Kỳ vọng |
| --- | --- | --- |
| OpenAPI/AsyncAPI parse và lint | Spec hiện tại và spec mới | Cấu trúc spec hợp lệ, không tham chiếu gãy |
| Breaking schema diff | Hai revision supported | Báo route/parameter/field/status/enum/security thay đổi |
| Schema examples validation | Ví dụ request/response | Các JSON example hợp lệ theo phiên bản tương ứng |
| Old consumer fixtures | Request/payload từ hợp đồng cũ | Provider mới tiếp tục hỗ trợ hoặc thay đổi được chặn |
| SDK deserialization | SDK phiên bản còn được hỗ trợ | Không crash/hiểu sai field/enum mới |
| Error contract tests | Case 400/401/403/409/412/422/429/5xx | HTTP status, code, schema và retry semantics đúng |
| Authorization tests | Role/tenant/resource matrix | Không lộ dữ liệu hoặc nâng quyền |
| Retry/concurrency | Fault injection + DB assertions | Không lặp side effect, không mất update |
| Webhook receiver tests | Event fixtures/signature/duplicate | Sender/receiver xử lý tương thích và an toàn |
| Cache/freshness tests | Headers, edge mock, clock | Cacheability và TTL đúng contract |
| Pagination tests | Dataset có thêm/xóa khi phân trang | Không bỏ sót/trùng ngoài semantics được công bố |
| Load/performance smoke | Baseline SLO và build mới | Không có regressions vượt ngưỡng |

### 17.3. Pseudocode release gate

```text
baseline = loadSupportedPublicContracts()
candidate = loadCandidateContracts()
changes = compareSchemasAndDeclaredBehaviors(baseline, candidate)

for change in changes:
    require(change.id)
    require(change.owner)
    require(change.compatibilityClassification)
    require(change.consumerImpactEvidence)

testResults = runContractAndIntegrationSuites(
    candidate,
    supportedConsumerVersions
)

if anyCriticalSecurityOrDataIntegrityFailure(testResults):
    return NO_GO

if anyP0CheckIsFailOrPending():
    return NO_GO

if anyBreakingChangeWithoutApprovedMigrationPlan(changes):
    return NO_GO

if not rolloutPlanHasAbortAndRecoveryCriteria():
    return NO_GO

return READY_FOR_HUMAN_RELEASE_DECISION
```

**Đây là logic minh họa**, không phải code của một CI tool hay chuẩn quản lý phát hành. Việc trả `READY_FOR_HUMAN_RELEASE_DECISION` nhấn mạnh **automation hỗ trợ quyết định**, không thay quyền review những thay đổi ngữ nghĩa, hợp đồng đối tác hoặc rủi ro dữ liệu.

### 17.4. Dữ liệu test phải đại diện cho consumer còn hỗ trợ

Nếu chỉ test provider mới với SDK mới, nhiều lỗi có thể bị bỏ qua. Cần chạy:

- **Client cũ → provider mới**: kiểm chứng backward compatibility.
- **Client mới → provider cũ**, nếu rollout không đồng thời và client mới có thể gặp server cũ.
- **Webhook sender mới → receiver cũ**.
- **Sender cũ → receiver mới** khi receiver cũng được nâng cấp.
- **Mixed backend instances** khi canary đang chạy đồng thời hai bản.

Không phải mọi tổ hợp đều phải hỗ trợ, nhưng tổ hợp nào được phép xuất hiện trong rollout phải **được test hoặc có ranh giới routing đảm bảo không thể xảy ra**.

## 18. Ma trận kiểm thử khả năng tương thích trước phát hành

### 18.1. Các trục kết hợp

| Client / provider | Provider cũ | Provider mới |
| --- | --- | --- |
| **Client cũ** | Baseline đang chạy; dùng làm đối chứng | Cặp quan trọng nhất cho backward compatibility |
| **Client mới** | Có thể xảy ra nếu app/SDK deploy trước hoặc nhiều vùng còn bản cũ | Target behavior |

Nếu không hỗ trợ client mới nói chuyện với provider cũ, **release plan phải đảm bảo** client mới không được triển khai sớm đến một server cũ, hoặc có feature negotiation. Viết “không hỗ trợ” trong tài liệu mà không có cơ chế rollout không giải quyết sự cố.

### 18.2. Ma trận kiểm thử cụ thể

| ID | Tình huống | Điều phải xác minh |
| --- | --- | --- |
| CT01 | Client cũ GET shipment trên provider mới | Các field cũ và ngữ nghĩa được giữ |
| CT02 | Client mới GET shipment trên provider cũ | Fallback/feature negotiation theo ma trận hỗ trợ |
| CT03 | Client cũ gửi body POST không có `warehouseId` | Không bị từ chối ngoài policy đã công bố |
| CT04 | Client mới gửi `warehouseId` | API xử lý đúng quyền/validation hoặc từ chối rõ ở version cũ |
| CT05 | Server thêm response field `trackingUrl` | SDK cũ parse an toàn, không lộ URL nhạy cảm |
| CT06 | Server thêm enum `RETURNED` | Old mobile/worker có default handling phù hợp |
| CT07 | Trường `estimatedDeliveryAt` bị bỏ | Test phát hiện client cũ vẫn phụ thuộc trường đó |
| CT08 | Timestamp đổi từ UTC string sang local timezone | Client tính giờ đúng hoặc chặn thay đổi |
| CT09 | Số tiền/đơn vị đổi | Không tính sai số tiền ở bất cứ client đang hỗ trợ |
| CT10 | Default query/sort thay đổi | Cùng request không bị hiểu sai thứ tự ngoài contract |
| CT11 | Giảm `limit` max | Client không bỏ sót record do server cap ngầm |
| CT12 | Cursor hết hạn sau thời gian mới | Client biết làm lại/đối soát, không đánh dấu đồng bộ thành công giả |
| CT13 | Response 201 đổi 202 | Client cũ không coi accepted là created |
| CT14 | Operation 202 chưa xong | Polling/status/result retention theo contract |
| CT15 | POST commit nhưng HTTP response timeout | Retry cùng idempotency key không tạo trùng |
| CT16 | Same idempotency key, payload khác | Không xử lý như một ý định mới hợp lệ |
| CT17 | Hai PUT cùng `If-Match` cũ | Chỉ một update phù hợp được ghi, client còn lại xử lý 412 |
| CT18 | Nếu bắt buộc `If-Match` mới | Old clients được phát hiện và có migration |
| CT19 | 422 đổi thành 400 | SDK/client error handling hoạt động hoặc thay đổi bị chặn |
| CT20 | Lỗi validation nhiều trường | `violations.path/code` không đổi ngữ nghĩa trái hợp đồng |
| CT21 | `429`/`503` có `Retry-After` | Client retry theo chính sách và không nhân tải |
| CT22 | Token cũ còn hiệu lực theo lộ trình | Không bị 401/403 không dự kiến |
| CT23 | Client không có quyền trên shipment khác | Không đọc/sửa hoặc suy existence qua lỗi |
| CT24 | Thêm field nhạy cảm | Field-level authorization và cache policy đúng |
| CT25 | GET dùng shared CDN cache | Không rò dữ liệu giữa tenant/principal |
| CT26 | ETag cũ, conditional GET | 304/200 đúng selected representation và quyền |
| CT27 | Cache TTL tăng | Không vượt business freshness contract |
| CT28 | Purge CDN và browser cache | Độ trễ invalidation được đo, không hứa tức thì sai |
| CT29 | Sender webhook đổi signing version | Receiver cũ/mới xử lý theo migration và trust policy |
| CT30 | Webhook giao lặp trong cùng cửa sổ timestamp | Business side effect không chạy hai lần |
| CT31 | Webhook đến sai thứ tự | Không ghi đè event mới bằng event cũ |
| CT32 | Body webhook có enum/event type mới | Consumer cũ xử lý an toàn hoặc không nhận event |
| CT33 | Giảm server timeout từ 20s xuống 5s | Lỗi kết quả chưa rõ được xử lý, không tạo trùng |
| CT34 | Load cao, rate/concurrency thấp hơn | SLO và error contract đúng |
| CT35 | Backend mới và cũ cùng phục vụ canary | Request, token, cache, DB và queue tương thích |
| CT36 | Rollback backend sau khi DB migration | Bản cũ vẫn đọc/ghi dữ liệu theo rollback plan |
| CT37 | Rollback khi còn async jobs mới trong queue | Không có job bị mất hoặc giải mã sai |
| CT38 | Rollback sau khi đã phát webhook schema mới | Không giả định có thể thu hồi event đã gửi |
| CT39 | Release note nói field là tùy chọn | Schema và runtime không bắt buộc field trái tài liệu |
| CT40 | Consumer hiếm chỉ chạy theo tháng | Có bằng chứng hỗ trợ hoặc kế hoạch migration, không xem thiếu traffic là hết dùng |
| CT41 | Primary dependency lỗi, fallback thay đổi | Không biến unknown thành 0/false/[], đúng semantics |
| CT42 | Một số client vẫn dùng header cũ | Hành vi header tương thích hoặc có thông báo chuyển đổi |
| CT43 | Dữ liệu PII bị thay đổi khả năng cache | Data handling/security review và test thu hồi quyền |
| CT44 | Schema không đổi nhưng thuật toán tính ETA thay đổi | Behavioral tests xác minh nguồn/ý nghĩa đã công bố |
| CT45 | Kênh webhook chuyển retry từ 24h sang 72h | Receiver dedup retention/TTL phù hợp thời gian mới |
| CT46 | Đồng bộ từ 2 phiên bản server sử dụng chung store idempotency | Không va key/sai kết quả do version nội bộ |

### 18.3. Kiểm thử lỗi âm tính cũng là kiểm thử tương thích

Đặc biệt cần xác minh:

1. Request từng hợp lệ nhưng nay bị từ chối có chủ đích hay vô ý?
2. Request không có quyền có bị **cho qua** vì logic mới sai?
3. Error code được công bố vẫn phát ra với đúng status/path?
4. Request có dữ liệu sát ranh giới (độ dài, null, enum, số âm, unicode) còn xử lý đúng?
5. Retry một lệnh ghi đã commit nhưng response mất có tạo trùng?
6. Consumer cũ có hiểu `UNKNOWN`/`RETURNED` như một trạng thái **thành công** dù chưa rõ?
7. Có event mới nào đến mà receiver cũ không biết và do đó mất tính đúng đắn nghiệp vụ?

**Một test “happy path 200” không phải contract compatibility test đầy đủ.**

## 19. Rollout, canary, rollback và quản lý rủi ro dữ liệu

### 19.1. Rollout từng bước để đo tác động

Một chiến lược khái niệm:

1. **Shadow/traffic observation** khi phù hợp và an toàn: đo giả định consumer, không thực thi side effect trên shadow.
2. **Internal testing** với client/SDK đại diện.
3. **Opt-in pilot** với một vài consumer đã chuẩn bị.
4. **Canary theo tỷ lệ hoặc tập khách hàng**, có feature flag/routing rõ.
5. **Mở rộng** khi error rates, contract violations, latency và tính đúng đắn dữ liệu đạt ngưỡng.
6. **Công bố hoàn thành** và tiếp tục theo dõi consumer chưa nâng cấp.

Không dùng shadow traffic để gửi lặp POST thanh toán, tạo nhãn hoặc webhook có side effect thật. Một bản sao request chỉ an toàn khi đã được thiết kế để **không tạo tác dụng phụ**.

### 19.2. Canary metrics không chỉ đo HTTP 5xx

| Tín hiệu | Dấu hiệu cần dừng rollout |
| --- | --- |
| Tỷ lệ 400/422 cho request cũ | Validation mới làm client cũ bị từ chối |
| Tỷ lệ 401/403 bất thường | Scope/token hoặc authorization đổi không đúng kế hoạch |
| Tỷ lệ deserialize errors ở SDK/mobile | Response/enum/type mới phá consumer |
| 201/202 usage và operation failures | Client coi async acceptance là resource created |
| Retry/duplicate side effects | Lỗi idempotency, tạo trùng shipment/payment |
| 409/412 spikes | Semantics concurrency mới chưa được client xử lý |
| 429/503/504 spikes, latency p95/p99 | Capacity/timeout/rate limit regression |
| Webhook delivery retry/dedup/DLQ | Receiver không tương thích hoặc event processing lỗi |
| Cache stale age/tenant isolation violations | Freshness giảm hoặc lộ dữ liệu |
| Độ lệch reconciliation của dữ liệu | Dữ liệu nghiệp vụ không nhất quán |

Ngưỡng abort phải được xác định **trước canary** dựa trên baseline, số lượng traffic và mức nguy hiểm. Không có ngưỡng phần trăm duy nhất phù hợp mọi API; **một lỗi lộ dữ liệu nghiêm trọng** có thể đủ để dừng ngay dù tỷ lệ nhỏ.

### 19.3. Rollback code không luôn rollback dữ liệu

Một ví dụ:

```text
Version mới:
  - ghi deliveryWindow vào database
  - bỏ estimatedDeliveryAt
  - phát webhook eventType=shipment.returned
  - nhận job theo schema mới

Rollback binary về version cũ:
  - binary cũ có thể không đọc được row mới
  - event đã gửi không thể thu hồi khỏi consumer
  - job schema mới đang chờ có thể không được xử lý
```

Do đó cần kiểm tra:

- DB migration **expand-first** có tương thích với binary cũ không?
- Trong thời gian rollback, old code có đọc được dữ liệu mới hoặc bỏ qua field lạ an toàn?
- Queue/outbox có message version mới cần xử lý thế nào?
- Event/webhook đã phát có thể phải **bù trừ/đối soát**, không thể “undo” bằng deploy.
- Cache và key namespace có cần purge/khôi phục sau rollback?
- Idempotency key/state đã tạo ở bản mới có được bản cũ hiểu không?
- Có feature flag để tắt **hành vi mới** mà không cần xóa dữ liệu đã commit?

**Đừng hứa rollback an toàn chỉ vì CI có nút redeploy image cũ.**

### 19.4. Tiêu chí GO/NO-GO

Một quyết định release có thể được diễn đạt:

| Quyết định | Khi nào |
| --- | --- |
| **GO** | P0 PASS, các P1 quan trọng có bằng chứng, rollout/rollback sẵn sàng |
| **GO WITH CONDITIONS** | Rủi ro còn lại được giới hạn, có owner, thời hạn, tính năng/consumer opt-in và tiêu chí dừng rõ; không bỏ qua P0 an toàn/dữ liệu |
| **NO-GO** | Breaking chưa có migration, P0 FAIL/PENDING, thiếu bảo vệ dữ liệu hoặc không có đường recovery khả thi |

Đối với CH-08 (shared cache shipment có PII), nếu chưa chứng minh tenant isolation thì không có “GO WITH CONDITIONS” kiểu **chạy thử production trên người dùng thật rồi xem có lộ dữ liệu không**. Phải loại thay đổi khỏi release hoặc đạt điều kiện bảo mật trước.

### 19.5. Sau rollout vẫn cần theo dõi

Một consumer chỉ thực hiện hoàn tiền vào cuối tháng có thể chưa chạy trong canary vài giờ. Vì vậy post-release monitoring nên bao gồm:

- Tỷ lệ sử dụng theo version/SDK/client segment theo cách bảo vệ privacy.
- Những flow hiếm được mô phỏng định kỳ.
- Lỗi mới trong webhook/async worker xuất hiện trễ.
- So sánh business outcomes với baseline và đối soát.
- Theo dõi đến khi migration hoàn tất, không dừng ngay lúc canary xanh.

## 20. Case study: đánh giá 10 thay đổi trong cùng một release

Quay lại CH-01 đến CH-10 ở phần 2. Đây là một **đánh giá giả định để luyện kỹ năng ra quyết định**, không phải kết quả kiểm thử của một hệ thống production thật.

### 20.1. Bảng đánh giá

| Change | Phân loại sơ bộ | Điều kiện để phát hành | Quyết định giả định |
| --- | --- | --- | --- |
| **CH-01** thêm `trackingUrl` | Có thể additive; rủi ro strict parser/privacy | SDK cũ xử lý unknown field; quyền/URL/cache được xác minh | **PENDING** security + consumer tests |
| **CH-02** thêm `RETURNED` | Có nguy cơ phá enum client | Unknown handling an toàn, partner được thông báo hoặc opt-in | **NO-GO** nếu mobile cũ không xử lý |
| **CH-03** bỏ `estimatedDeliveryAt` | Breaking rõ | Giữ field cũ có nghĩa đúng hoặc contract version/migration | **NO-GO** trong `/v1` hiện hành |
| **CH-04** 201 đồng bộ → 202 bất đồng bộ | Breaking behavior | Operation API, client opt-in/version mới, durable accept, idempotency | **NO-GO** trên route cũ chưa migration |
| **CH-05** `warehouseId` bắt buộc | Breaking request | Transitional optional đúng nghiệp vụ hoặc contract version mới | **NO-GO** trong `/v1` cũ |
| **CH-06** 422 → 400 | Có thể phá error handling | SDK/client tests, status policy và migration | **PENDING** evidence |
| **CH-07** max `limit` 100 → 50 | Có nguy cơ mất bản ghi/lỗi | Giữ limit cũ hoặc thông báo/version/test pagination | **PENDING** consumer test |
| **CH-08** bật shared cache cho shipment riêng | Rủi ro P0 dữ liệu | Chứng minh an toàn theo tenant/quyền hoặc loại bỏ | **NO-GO** nếu chưa chứng minh |
| **CH-09** timeout 20s → 5s | Behavioral/risk | p99, unknown outcome, retry/idempotency và SLO evidence | **PENDING** load/fault tests |
| **CH-10** thêm operation lookup endpoint | Additive tiềm năng | Auth trên operation, status semantics, retention, docs | **GO** nếu kiểm thử đạt |

**Kết luận giả định:** Release gộp cả mười thay đổi **không nên được duyệt như một khối**. Có thể tách các phần đủ bằng chứng, giữ hành vi cũ cho client đang được hỗ trợ và chuyển breaking changes vào một hợp đồng/version hoặc opt-in flow được thiết kế đầy đủ.

### 20.2. Chọn cách chia release an toàn hơn

Một phương án có thể là:

**Pha A — Chuẩn bị, không phá hợp đồng cũ**

- Thêm `GET /v1/operations/{id}` với quyền riêng và retention rõ (CH-10).
- Thêm telemetry để đo client đang dùng `estimatedDeliveryAt`, `limit=100`, error handling và HTTP timeouts.
- Công bố field `deliveryWindow` như extension nếu có thể tính mà **không làm sai dữ liệu cũ**.
- Phát hành SDK có cách xử lý enum không biết tới theo policy nghiệp vụ.
- Kiểm tra lại quyền riêng tư cho `trackingUrl` trước khi cho bất cứ consumer nào thấy.

**Pha B — Consumer opt-in và migration**

- Phát hành cách tạo shipment bất đồng bộ ở **contract mới**, không âm thầm đổi route cũ.
- Cập nhật SDK/client về operation lookup, idempotency, 202 và trạng thái kết quả cuối.
- Cho partner chạy contract tests trên môi trường tương thích và đăng ký opt-in.
- Duy trì path/behavior cũ trong thời hạn hỗ trợ công bố.

**Pha C — Ngừng hỗ trợ hành vi cũ có kiểm soát**

- Quan sát consumer thật đã migration theo cửa sổ đủ dài.
- Thông báo và hỗ trợ những consumer còn sử dụng bản cũ.
- Chỉ remove deprecated field/method khi đáp ứng policy version/sunset.
- Đảm bảo rollback hoặc ít nhất recovery/data reconciliation cho những thay đổi không thể đảo ngược.

**Không có nghĩa tất cả API đều cần ba pha theo tên này.** Điều quan trọng là **tách khả năng deploy code mới khỏi việc bắt client chấp nhận behavior mới ngay lập tức**.

### 20.3. Ví dụ đề xuất thay đổi hợp đồng tránh breaking

Thay vì đổi response `POST /v1/shipments` hiện có, provider có thể **giữ contract đồng bộ cũ** trong thời gian hỗ trợ và thêm một thao tác bất đồng bộ riêng:

```http
POST /v2/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-5831-1

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "warehouseId": "WH-03"
}
```

Server bản mới có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v2/operations/OP-912
Cache-Control: no-store

{
  "operationId": "OP-912",
  "status": "PENDING",
  "statusUrl": "/v2/operations/OP-912"
}
```

Client mới poll:

```http
GET /v2/operations/OP-912 HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Một khi worker hoàn tất, server có thể trả biểu diễn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "OP-912",
  "status": "SUCCEEDED",
  "resource": "/v2/shipments/SHP-9027"
}
```

Đây là **một thiết kế giả định**. Với operation thật cần nêu thêm trạng thái failed/cancelled, error schema, retry budget, retention, quyền truy cập `operationId` và cách truy vấn kết quả khi response ban đầu mất. **Có đường `/v2` không tự tạo tính lũy đẳng**, nhưng giúp phân biệt hợp đồng vòng đời mới với contract đồng bộ cũ.

## 21. Kịch bản Gherkin cho release contract

```gherkin
Feature: Giữ tương thích hợp đồng Shipment API qua lần phát hành

  Scenario: Client cũ tạo shipment theo contract đang hỗ trợ
    Given provider hiện tại hỗ trợ POST /v1/shipments không có warehouseId
    And client cũ chỉ gửi orderId và carrierId
    When provider mới nhận request trên contract /v1
    Then request không bị từ chối chỉ vì thiếu field mới
    And response giữ đúng semantics đã công bố của /v1

  Scenario: Client cũ gặp status mới
    Given SDK mobile đang được hỗ trợ
    And provider có thể trả shipment status RETURNED
    When mobile deserialize biểu diễn có status RETURNED
    Then mobile không tự xem RETURNED là DELIVERED
    And xử lý trạng thái chưa hỗ trợ an toàn theo hợp đồng

  Scenario: Không mất dữ liệu người nhận qua shared cache
    Given TENANT-A có shipment SHP-9027 chứa địa chỉ cá nhân
    And TENANT-B không có quyền đọc shipment đó
    When TENANT-B gọi GET shipment qua gateway có cache
    Then server không phục vụ representation riêng của TENANT-A
    And cache không bỏ qua object-level authorization

  Scenario: Thao tác mới đã nhận nhưng chưa xử lý xong
    Given client mới chọn POST /v2/shipments
    And server đã lưu operation bền vững
    When server trả 202 và operationId
    Then client không kết luận shipment đã tạo thành công
    And client có thể tra cứu kết quả cuối theo statusUrl

  Scenario: Timeout sau commit không tạo shipment trùng
    Given provider đã commit một shipment cho idempotency key K
    And response tạo shipment bị mất
    When client retry cùng ý định và cùng key K
    Then hệ thống không tạo một shipment logic thứ hai
    And client có cách đối soát trạng thái theo contract

  Scenario: Thay đổi error mapping được phát hiện
    Given client cũ xử lý lỗi validation theo HTTP 422
    When candidate provider trả HTTP 400 cho cùng loại vi phạm
    Then contract test ghi nhận khác biệt response status
    And release bị chặn cho đến khi có migration được duyệt

  Scenario: Rollback sau khi đã có job schema mới
    Given candidate đã ghi các operation version mới vào durable queue
    And đội vận hành yêu cầu rollback binary
    When rollout controller đánh giá rollback
    Then kế hoạch rollback xác minh job pending còn xử lý được
    And không tuyên bố rollback an toàn nếu các job sẽ bị mất
```

### 21.1. Một scenario chưa đủ chứng minh cả tính tương thích

Các Gherkin scenarios giúp các bên cùng diễn đạt hành vi, nhưng cần:

- Có test runner/fixtures chạy thật trên phiên bản consumer và provider được hỗ trợ.
- Bảo vệ dữ liệu độc lập với mock, nhất là authorization và cache.
- Kiểm thử concurrency/failure injection với queue/DB cho POST async.
- Đo hành vi rollout hỗn hợp khi có cả backend cũ và mới.
- Đối chiếu trạng thái DB và side effects, không chỉ assert HTTP status.

## 22. Mẫu biên bản review phát hành có thể tái sử dụng

Một record review ngắn nhưng kiểm chứng được có thể viết như sau:

```yaml
release:
  service: INTEGRATION_API_FUNDAMENTALS-EXAMPLE-SHIPMENTS
  candidate_build: "2026.11.27.4"
  public_contracts:
    - "/v1/shipments"
    - "/v2/shipments"
  baseline_spec_revision: "r52"
  candidate_spec_revision: "r53"
  release_owner: "API Owner - assigned internally"
  decision: "NO-GO"
  decision_reason: "Unmigrated breaking changes on /v1 and P0 cache risk"

changes:
  - id: "CH-03"
    title: "Replace estimatedDeliveryAt with deliveryWindow"
    compatibility: "BREAKING"
    impacted_consumer: "Partner portal"
    mitigation: "Keep v1 or release v2 with migration"
    gate_status: "FAIL"
  - id: "CH-08"
    title: "Enable shared caching for private shipment response"
    compatibility: "SECURITY_RISK"
    impacted_consumer: "All tenants"
    mitigation: "Do not enable without isolation evidence"
    gate_status: "PENDING"

evidence:
  schema_diff: "CI artifact reference"
  old_client_tests: "CI artifact reference"
  security_review: "Review reference"
  failure_injection: "Test run reference"
  rollout_dashboard: "Dashboard reference"

owners:
  api: "Assigned API owner"
  domain: "Assigned domain owner"
  security: "Assigned security reviewer"
  operations: "Assigned SRE"

next_step:
  action: "Split release and complete migration plan"
  due_date: "Agreed by release team"
```

Đây là **template minh họa** với placeholder về người chịu trách nhiệm và nguồn bằng chứng, **không phải một biên bản review đã được phê duyệt**. Khi dùng thật, phải điền artifact ID/URL, kết quả test, ngày phát hành, danh sách consumer và decision owner đã xác nhận.

### 22.1. Cần lưu gì để quyết định có thể audit?

Ít nhất:

1. Baseline spec và candidate spec có revision/content hash hoặc định danh bất biến.
2. Danh sách thay đổi có owner và mức rủi ro.
3. Consumer impact và phiên bản SDK/app có liên quan.
4. Kết quả automated checks và manual reviews.
5. Bằng chứng security/privacy approval.
6. Kế hoạch rollout, abort, rollback và đối soát dữ liệu.
7. Quyết định và người phê duyệt.
8. Bất kỳ ngoại lệ nào: lý do, owner, giới hạn phạm vi, thời hạn và kiểm soát bù trừ.

Nếu reviewer chỉ đánh dấu `PASS` mà không có revision spec tương ứng, sau vài tuần sẽ không biết **bài kiểm tra đã đánh giá đúng bản được triển khai hay không**.

## 23. Bài tập thực hành: bạn là người duyệt release của Orders API

Một team quản lý API đặt hàng cho đối tác muốn phát hành một bản mới. Họ chỉ gửi tới reviewer danh sách:

| Đề xuất | Trước | Sau |
| --- | --- | --- |
| A | `POST /v1/orders` trả `201` với order ID | Trả `202` với job ID |
| B | `currency` là enum `VND`/`USD` | Thêm `EUR` |
| C | `totalAmountMinor` là integer | Đổi thành number với hai chữ số thập phân |
| D | `GET /v1/orders` mặc định mới nhất trước | Mặc định cũ nhất trước |
| E | Client có thể gửi `limit=100` | Giảm tối đa xuống 50, server tự cap |
| F | Error validation trả `422` và `violations` | Trả `400` với `message` |
| G | Cache response order `private, no-store` | Bật shared CDN cache trong 300 giây |
| H | Webhook `order.paid` được ký HMAC trên raw body | Bổ sung timestamp vào signing input |
| I | API dùng token scope `orders:write` | Chuyển sang scope `orders:create` |
| J | Order mới xem được qua GET ngay sau `201` | Khi `202`, có thể mất 30 giây mới có order |

**Yêu cầu:**

1. Phân loại từng thay đổi: compatible, risky, breaking hoặc insufficient evidence.
2. Đánh dấu tiêu chí P0/P1 trong bảng phần 16 chịu ảnh hưởng.
3. Viết **ít nhất hai test** cho mỗi thay đổi gây rủi ro.
4. Chỉ ra thay đổi nào có thể gây **mất dữ liệu, tạo trùng hoặc lộ thông tin**.
5. Đề xuất phương án migration để một đối tác dùng SDK cũ vẫn hoạt động.
6. Soạn thông báo cho đối tác gồm thay đổi, ngày hiệu lực, việc cần làm, nơi test và kênh hỗ trợ.
7. Đề xuất cách canary và ba tiêu chí **abort ngay**.
8. Chuẩn bị rollback plan cho trường hợp đã có job async/schema mới trong queue.
9. Xác định có thể phát hành một phần nào **mà không phá contract hiện tại**, và phần nào nên tách version.
10. Điền mẫu biên bản review với decision và link bằng chứng giả định được ghi **rõ là placeholder**.

### 23.1. Hướng phân tích

**A/J — Chuyển đồng bộ sang bất đồng bộ:** thay đổi lifecycle, success semantics và thời điểm có order. Nên có contract/version hoặc opt-in flow mới, durable accept, operation polling, idempotency và reconciliation. Không được giữ response `201` “cho tương thích” nếu thực tế order chưa được tạo như trước.

**B — Thêm enum `EUR`:** có thể additive theo schema nhưng risky với client strict, đồng thời ảnh hưởng formatting/precision/logic thanh toán. Cần test enum unknown, conversion, rounding và scope thị trường.

**C — Đổi đơn vị hoặc cách biểu diễn amount:** rủi ro rất cao. `totalAmountMinor=850000` và `totalAmount=8500.00` có thể cùng chỉ 8.500 VND trong một cấu hình nhưng khác đơn vị/kiểu. Nếu vẫn giữ tên cũ mà đổi semantics, dễ gây sai số tiền. Nên giữ field/version cũ và thêm field mới có đơn vị được công bố trong contract mới.

**D/E — Sort và limit:** pagination có thể bỏ sót hoặc xử lý trùng nếu client giả định thứ tự/default/page size cũ. Test phải thực hiện trên collection thay đổi và kiểm tra mọi record cần thiết đều được quét theo semantics.

**F — Error contract:** client có thể phân nhánh theo `422` và đọc `violations` để hiển thị từng field. `400 + message` không tương đương; cần kế hoạch giữ extension cũ hoặc version mới.

**G — Shared cache:** nếu order chứa dữ liệu cá nhân và theo tenant, đây là rủi ro **P0**. Không bật khi chưa chứng minh đầy đủ mô hình quyền/cache isolation; một canary trên production không phải phương án thử an toàn.

**H — Webhook signature:** receiver cũ verify raw body sẽ từ chối chữ ký theo công thức mới. Cần version/rotation/migration, cùng test replay timestamp, raw bytes và dedup.

**I — Auth scope:** client cũ có token thiếu scope mới sẽ nhận `403`; cần quản lý cấp quyền/migration, không bỏ qua authorization để đạt backward compatibility.

**Quyết định:** Với gói thay đổi như mô tả, nên **NO-GO trên contract `/v1` hiện tại** cho đến khi tách các thay đổi breaking, bảo vệ thông tin riêng tư và chuẩn bị migration/test. Một số thay đổi có thể được phát hành dưới feature flag hoặc contract mới với consumer opt-in sau khi đạt gate, nhưng không nên coi cả gói là một bản nâng cấp “minor” an toàn.

## 24. Những nhầm lẫn thường gặp khi lập checklist

| Nhận định sai | Phản biện và cách làm đúng |
| --- | --- |
| “Chỉ cần OpenAPI diff không có breaking.” | Diff hữu ích nhưng bỏ sót semantics, timeout, cache, auth runtime và side effects |
| “Trường response mới luôn non-breaking.” | Strict clients, enum exhaustive, PII và cacheability có thể tạo rủi ro |
| “Request mới có default nên không breaking.” | Default có thể tạo hành vi nghiệp vụ sai hoặc thay chi phí/quyền |
| “Đổi 201 thành 202 vẫn là success.” | Created và Accepted có nghĩa khác, client lifecycle khác |
| “Đổi 422 thành 400 không ảnh hưởng JSON.” | Client có thể phân loại lỗi theo HTTP status và Problem Details |
| “Đổi đơn vị nhưng vẫn là number, không cần version.” | Semantics thay đổi có thể gây mất tiền hoặc sai đo lường |
| “Thêm scope bảo mật thì không cần migration.” | Cần bảo đảm an toàn và chủ động xử lý tác động client |
| “Chỉ cần đổi endpoint path lên /v2 là xong.” | Còn phải có migration, docs, SDK, test và thời gian hỗ trợ |
| “Chỉ có một consumer nên có thể đổi trực tiếp.” | Vẫn cần xác nhận owner, lịch nâng cấp và đường rollback |
| “Canary xanh nghĩa mọi consumer đều tốt.” | Luồng hiếm/mobile cũ có thể chưa chạy, lỗi có thể xuất hiện muộn |
| “Rollback container là rollback contract.” | DB/queue/event/cache/side effects có thể không đảo ngược |
| “Status 2xx chứng minh business action thành công.” | `202` chỉ accepted, một số 200 có thể mang dữ liệu suy giảm |
| “Timeout nghĩa chưa commit, retry POST thoải mái.” | Kết quả chưa rõ, cần idempotency và đối soát |
| “Unknown enum có thể map sang thành công.” | Có thể tạo quyết định sai; cần default an toàn theo nghiệp vụ |
| “Tăng TTL chỉ là tối ưu hiệu năng.” | Có thể phá độ mới dữ liệu/thu hồi quyền và làm sai quyết định |
| “Một check PASS không cần artifact.” | Không có bằng chứng thì không thể audit và khó xác định đã test build nào |
| “Đã deprecate thì xóa ngay được.” | Deprecation cần lộ trình và thời điểm sunset theo chính sách |
| “Một lệnh purge CDN xóa hết cache mọi nơi.” | Browser/app cache và edge khác vẫn có bản sao |
| “Webhook chữ ký đúng là business event mới.” | Có thể replay hoặc delivery lặp; cần dedup và authorization |
| “Nếu dữ liệu không xuất hiện trong OpenAPI thì không là contract.” | SLA, error handling, webhook signing và retry có thể là cam kết bên ngoài |

## 25. Checklist một trang trước khi nhấn nút phát hành

Trong buổi duyệt cuối, reviewer có thể đi từ mười câu hỏi sau và mở rộng sang bảng R01–R25 khi có rủi ro:

1. **Đang thay đổi gì?** Có diff giữa baseline được hỗ trợ và candidate, bao gồm behavior không nằm trong schema?
2. **Ai chịu ảnh hưởng?** Đã xác định client cũ/mới, đối tác, SDK/mobile, worker, webhook receiver và flow hiếm?
3. **Client cũ có tiếp tục hiểu đúng?** Request/response, enum, nullability, đơn vị, status và error code vẫn có semantics phù hợp?
4. **Có thay đổi rủi ro dữ liệu không?** Payment/reservation/idempotency, concurrency, event ordering, durability và unknown outcomes đã được test?
5. **Có thay đổi quyền/riêng tư không?** Object-level authorization, scopes, cache isolation, signed URL, dữ liệu cá nhân đã qua security gate?
6. **Có thay đổi tương tác ngoài HTTP thông thường không?** Async jobs, callback, webhook signing, retry, pagination, cache và data freshness?
7. **Bằng chứng ở đâu?** Schema diff, old-client tests, SDK tests, integration/fault/load/security tests có gắn đúng build và spec revision?
8. **Nếu breaking thì migration gì?** Có version/opt-in, communication, lịch hỗ trợ và deprecation/sunset rõ?
9. **Nếu phát hành lỗi thì làm gì?** Có canary, abort thresholds, rollback/forward fix và đối soát DB/queue/event không?
10. **Ai quyết định GO/NO-GO?** Các P0 đạt, rủi ro còn lại có owner và mọi ngoại lệ đều được ghi?

Đây là **cửa rà soát cuối**, không thay thế việc chủ động đánh giá compatibility khi vừa đề xuất thay đổi. Checklist tốt là checklist được dùng **trước khi code đã quá muộn để sửa thiết kế**.

## 26. Tổng kết

Lập danh sách kiểm tra thay đổi hợp đồng trước mỗi lần phát hành là cách biến **“API tương thích”** thành một quyết định có thể giải thích và kiểm chứng. Checklist cần bao phủ **request, response, schema, ngữ nghĩa, HTTP status/error, quyền, idempotency, concurrency, webhook, tác vụ bất đồng bộ, collection queries, cache, timeout, giới hạn tải và dữ liệu** — kể cả những thứ không xuất hiện trong OpenAPI diff.

Một release đáng tin cậy phải so với **baseline đang được hỗ trợ**, đánh giá theo **consumer thực tế**, có **bằng chứng kiểm thử** và lộ trình cho mọi thay đổi breaking. Khi nguy cơ tạo trùng, mất dữ liệu, lộ quyền hoặc hiểu sai business outcome chưa được giải quyết, quyết định đúng có thể là **NO-GO, tách phạm vi hoặc phát hành contract version mới**, thay vì cố đạt mốc deploy.

Cuối cùng, checklist chỉ thực sự hiệu quả khi đi kèm **owner, PASS/FAIL/PENDING có bằng chứng, migration, canary, rollback và theo dõi hậu phát hành**. Đó là nền tảng để API có thể phát triển qua nhiều phiên bản **mà các hệ thống tích hợp vẫn dựa vào hợp đồng một cách an toàn, nhất quán và có thể dự đoán**.





