# Hợp đồng về hủy tác vụ, hết hạn và truy xuất lại kết quả

## 1. Tác vụ dài không kết thúc khi server trả HTTP 202

Một hệ thống quản lý đơn hàng có endpoint xuất báo cáo đối soát. Báo cáo có thể cần vài phút để đọc dữ liệu, tổng hợp và tạo file CSV. Client gọi:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-tenant9-2026-11-v1
Content-Type: application/json
Accept: application/json

{
  "periodFrom": "2026-11-01T00:00:00Z",
  "periodBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

Server nhận yêu cầu và trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "state": "QUEUED",
  "statusUrl": "/v1/operations/op_901"
}
```

**`202 Accepted` không có nghĩa báo cáo đã được tạo thành công.** Nó cho biết yêu cầu được tiếp nhận để xử lý, nhưng kết quả cuối cùng chưa có tại thời điểm response. Việc dùng `Location` để chỉ tài nguyên theo dõi là **lựa chọn thiết kế của API ví dụ**, không phải mọi response 202 trong HTTP đều bắt buộc có status URL.

Từ đây xuất hiện những câu hỏi không thể bỏ qua:

- Người dùng bấm **Hủy** trong khi job đang chạy: server có thể ngừng ngay không?
- Nếu job hoàn thành đúng lúc request hủy tới, client sẽ thấy `SUCCEEDED` hay `CANCELLED`?
- Nếu status URL tồn tại 7 ngày nhưng file chỉ giữ 24 giờ, client lấy file sau 2 ngày sẽ nhận gì?
- Nếu URL tải ký hết hạn sau 5 phút nhưng file còn tồn tại, có thể xin link mới không?
- Nếu người dùng đóng ứng dụng sau khi gửi yêu cầu, họ tìm lại operation như thế nào?
- Nếu webhook báo thành công đến muộn hơn thời điểm file bị xóa thì phải hiểu event ra sao?
- Nếu request tạo job đã commit nhưng response bị mất, retry có tạo job thứ hai không?

Tất cả là **hợp đồng về vòng đời tác vụ**, không chỉ là chuyện triển khai queue.

Bài thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu của module là thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ request–response, dữ liệu trao đổi, HTTP, lỗi và phiên bản đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

**Sau bài học**, bạn có thể thiết kế trạng thái operation, phân biệt hủy với rollback, công bố chính sách thời hạn, cho client truy xuất lại kết quả an toàn, xử lý webhook và retry có giới hạn, đồng thời kiểm thử các tình huống tranh chấp và mất kết nối.

## 2. Ba khái niệm phải tách: tác vụ, tài nguyên kết quả và lệnh hủy

Trong một API bất đồng bộ thường có ít nhất ba khái niệm:

| Khái niệm | Vai trò | URI minh họa |
|---|---|---|
| **Yêu cầu tạo tác vụ** | Khởi tạo một ý định nghiệp vụ dài | `POST /v1/report-exports` |
| **Operation/status resource** | Xem trạng thái, thời gian, lỗi và liên kết kết quả | `GET /v1/operations/op_901` |
| **Result resource** | Đọc dữ liệu hoặc tải file đã tạo | `GET /v1/report-exports/exp_901/content` |
| **Lệnh yêu cầu hủy** | Yêu cầu hệ thống dừng công việc nếu còn có thể | `POST /v1/operations/op_901/cancel` |

Một **operation** mô tả quá trình xử lý; **result** là tài nguyên đầu ra có thể tồn tại sau khi worker đã dừng; **cancel** là một yêu cầu chuyển trạng thái, không đồng nhất với xóa operation hoặc xóa result.

Đừng tự coi:

```text
DELETE /v1/operations/op_901
```

là “hủy việc” hoặc “xóa bản ghi trạng thái” nếu hợp đồng chưa nói rõ. HTTP `DELETE` mang ngữ nghĩa yêu cầu xóa association của tài nguyên đích, không tự quy định thao tác hủy công việc đang chạy. Có API cố ý dùng DELETE để cancel theo contract, nhưng điều đó phải được mô tả và kiểm thử; một số API tách riêng `POST .../cancel` cho dễ phân biệt.

### 2.1. Operation ID là định danh, không phải bằng chứng quyền

`op_901` có thể được trả trong `Location`, lưu vào bookmark hoặc xuất hiện trong log. Chỉ biết ID này **không có nghĩa caller được phép xem trạng thái hoặc tải kết quả**. Mỗi endpoint phải xác thực và phân quyền theo tenant, người dùng/ứng dụng và operation cụ thể.

### 2.2. Công việc có thể không tạo kết quả dạng file

Một số tác vụ là gửi thông báo, khởi chạy quy trình kiểm tra, nhập dữ liệu hoặc đồng bộ với đối tác. Kết quả có thể là:

- Một tài nguyên mới, ví dụ `/v1/imports/imp_901`.
- Một file CSV/PDF có URL tải.
- Một representation JSON với số bản ghi đã xử lý.
- Chỉ trạng thái thành công và một số thống kê, không có body dữ liệu.
- Một lỗi cuối cùng được ghi trong operation.

Hợp đồng phải nêu **khả năng truy xuất nào tồn tại**, không buộc client suy ra mọi `SUCCEEDED` đều đi kèm file tải xuống.

## 3. Trạng thái tác vụ cần rõ và có điểm kết thúc

Một mô hình trạng thái minh họa:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Tạo operation
    QUEUED --> RUNNING: Worker nhận việc
    QUEUED --> CANCEL_REQUESTED: Yêu cầu hủy
    RUNNING --> CANCEL_REQUESTED: Yêu cầu hủy
    QUEUED --> CANCELLED: Hủy trước khi bắt đầu
    RUNNING --> SUCCEEDED: Commit thành công
    RUNNING --> FAILED: Lỗi cuối cùng
    RUNNING --> TIMED_OUT: Vượt deadline xử lý
    CANCEL_REQUESTED --> CANCELLED: Worker dừng và xác nhận
    CANCEL_REQUESTED --> SUCCEEDED: Đã vượt điểm không thể hủy
    CANCEL_REQUESTED --> FAILED: Xử lý thất bại trước khi dừng
    CANCEL_REQUESTED --> TIMED_OUT: Không kết thúc trước deadline
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
```

Các tên là **enum ứng dụng ví dụ**, không phải trạng thái chuẩn của HTTP hay webhook. Có hệ thống dùng `PENDING`, `PROCESSING`, `DONE`, `ABORTED` hoặc các tên khác; điều quan trọng là **ngữ nghĩa và chuyển trạng thái**.

| State | Ý nghĩa | Có phải terminal? | Client nên làm gì |
|---|---|---|---|
| `QUEUED` | Công việc đã được ghi nhận, chưa có worker xử lý | Không | Theo dõi theo lịch hợp đồng |
| `RUNNING` | Worker đang xử lý | Không | Theo dõi, có thể yêu cầu hủy nếu cho phép |
| `CANCEL_REQUESTED` | Hệ thống đã ghi nhận yêu cầu hủy, nhưng chưa xác nhận công việc dừng | Không | Chờ trạng thái cuối; không tuyên bố đã hủy |
| `CANCELLED` | Quy trình đã hoàn tất việc dừng theo chính sách | Có | Kiểm tra thông tin cleanup và tác động còn lại |
| `SUCCEEDED` | Công việc đạt tiêu chí hoàn thành nghiệp vụ | Có | Truy xuất result nếu còn trong thời hạn |
| `FAILED` | Công việc kết thúc bằng lỗi cuối cùng | Có | Đọc lỗi có cấu trúc, xem có thể khởi tạo ý định mới không |
| `TIMED_OUT` | Deadline thực thi đã hết và hệ thống xác lập trạng thái cuối này | Có | Đọc thông tin recovery/cleanup; không suy ra rollback hoàn toàn |

**Không nhất thiết có trạng thái `EXPIRED` trong cùng state machine xử lý.** Hết hạn giữ **status resource** hoặc **result resource** là chuyện retention, có thể xảy ra sau khi operation đã `SUCCEEDED` hoặc `CANCELLED`. Nếu hệ thống muốn dùng `EXPIRED` như một trạng thái, phải nói rõ **hết hạn xử lý, hết hạn dữ liệu hay hết hạn truy cập** để tránh mơ hồ.

### 3.1. Trạng thái terminal nên bất biến về kết quả đã được xác lập

Một operation đã terminal không nên tự nhảy lại `RUNNING` khi client retry. Nếu cần làm lại, nên tạo **operation/attempt mới có quan hệ rõ ràng**. Nếu lỗi kiểm tra nghiệp vụ xảy ra sau đó, hãy công bố một sự kiện hoặc resource trạng thái liên quan theo contract, không âm thầm viết lại lịch sử đã xác nhận.

## 4. Mô hình representation của operation

Một representation đọc được, có ý nghĩa ổn định:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "op_901-v3"

{
  "id": "op_901",
  "kind": "REPORT_EXPORT",
  "state": "RUNNING",
  "submittedAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:04Z",
  "finishedAt": null,
  "progress": {
    "completedUnits": 1600,
    "totalUnits": 4200
  },
  "cancelable": true,
  "cancelRequestedAt": null,
  "executionDeadlineAt": "2026-11-27T09:30:00Z",
  "statusExpiresAt": "2026-12-04T09:00:00Z",
  "result": null,
  "error": null,
  "_links": {
    "self": "/v1/operations/op_901",
    "cancel": "/v1/operations/op_901/cancel"
  }
}
```

Đây là **schema minh họa**, gồm các field do API đặt. Không phải mọi operation cần công bố `progress`; tiến độ có thể chỉ là số ước tính, có khi tổng không biết.

### Các trường đáng cân nhắc

| Trường | Vai trò |
|---|---|
| `id`/`kind` | Định danh và loại tác vụ |
| `state` | Trạng thái chính thức đã được lưu |
| `submittedAt`/`startedAt`/`finishedAt` | Các mốc trong vòng đời |
| `progress` | Tiến độ có thể công bố, với caveat về độ chính xác |
| `cancelable` | Cho biết **tại thời điểm representation được tạo** có thể gửi yêu cầu hủy không |
| `cancelRequestedAt` | Ghi nhận ý định hủy đã được chấp nhận |
| `executionDeadlineAt` | Mốc tối đa được phép chạy theo policy |
| `statusExpiresAt` | Khi status resource dự kiến hết quyền truy xuất |
| `result` | Thông tin kết quả chỉ khi đã có và phù hợp quyền |
| `error` | Mã/thông tin lỗi cuối cùng theo policy |
| `_links` | URI để client điều hướng mà không tự suy đoán mẫu path |

**`cancelable: true` là một snapshot**, không phải bảo đảm rằng vài mili-giây sau yêu cầu hủy sẽ thành công; công việc có thể vừa vượt qua điểm không thể dừng.

## 5. Tạo tác vụ: trả mã nhận yêu cầu và đường truy xuất

Hợp đồng khởi tạo có thể chọn:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 10
Cache-Control: private, no-store

{
  "id": "op_901",
  "state": "QUEUED",
  "statusUrl": "/v1/operations/op_901"
}
```

Những điều cần nói rõ:

- **`202`**: yêu cầu được tiếp nhận để xử lý, chưa bảo đảm thành công cuối cùng.
- **`Location`**: ví dụ này trỏ tài nguyên theo dõi; đây là quy ước sản phẩm.
- **`Retry-After: 10`**: có thể được API dùng **làm gợi ý chờ trước khi poll**; RFC HTTP không áp đặt mọi `202` phải có semantics polling như vậy.
- **`Cache-Control`**: response chứa thông tin người dùng/tenant nên không được tái sử dụng sai.
- **Operation ID**: phải đủ để client lưu bền vững và tra cứu sau khi ứng dụng khởi động lại.
- **Idempotency**: nếu client không nhận được `202`, retry yêu cầu tạo phải có cách tìm lại operation gốc thay vì tạo bản mới.

### Khi task hoàn thành nhanh

Một API có thể trả kết quả ngay nếu tác vụ hoàn thành đồng bộ, hoặc vẫn trả `202` rồi operation chuyển nhanh sang `SUCCEEDED`. Cả hai đều có thể chấp nhận nếu **response semantics được công bố nhất quán**. Đừng làm client mặc định rằng cứ POST là `202` nhưng một phiên bản mới âm thầm đổi schema thành file binary.

## 6. Mất response của yêu cầu tạo: tìm lại operation thay vì tạo thêm

Giả sử server đã tạo `op_901`, nhưng response `202` bị mất. Client chỉ thấy timeout. Đây là trạng thái **không biết chắc kết quả request**, không phải bằng chứng việc tạo thất bại.

Một giải pháp là gắn `Idempotency-Key` với **một ý định nghiệp vụ**:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-tenant9-2026-11-v1
Content-Type: application/json

{
  "periodFrom": "2026-11-01T00:00:00Z",
  "periodBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

Khi retry **cùng key, cùng nội dung có ý nghĩa, trong thời hạn được hỗ trợ**, server có thể trả lại `op_901` hoặc representation trạng thái của ý định đã được ghi, không tạo export thứ hai.

**Không dùng cùng key cho nội dung khác** như thay `periodBefore` hoặc đổi định dạng CSV → PDF. Server phải đối chiếu fingerprint và trả lỗi ổn định, thay vì âm thầm gắn kết quả cũ vào yêu cầu mới.

### Cần công bố riêng

- Namespace của key theo tenant, client và operation.
- Cách so khớp những trường có ý nghĩa, kể cả filter và format.
- Thời hạn giữ kết quả idempotency (có thể khác `statusExpiresAt`).
- Hành vi khi operation đã hoàn thành nhưng key vẫn được giữ.
- Khả năng tra cứu theo `clientRequestId` hoặc mục đích nghiệp vụ khi key đã hết hạn.

Một task tồn tại 7 ngày không có nghĩa key idempotency cũng giữ 7 ngày, và một key giữ 24 giờ **không phải cam kết chống tạo report trùng vĩnh viễn**.

## 7. “Hủy tác vụ” thực chất là yêu cầu gì?

Hủy có thể có nhiều nghĩa trong nghiệp vụ:

1. **Ngừng lập lịch** một việc chưa bắt đầu.
2. **Yêu cầu worker dừng** tại điểm có thể dừng an toàn.
3. **Ngăn bước tiếp theo** nhưng giữ lại phần đã hoàn thành.
4. **Hoàn tác/compensate** một phần tác động đã xảy ra bằng nghiệp vụ khác.
5. **Không cho công bố kết quả** nhưng không thể dừng side effect đang chạy ở hệ thống ngoài.

**Không được đồng nhất “hủy” với “rollback tất cả”.** Với một báo cáo CSV đang tổng hợp, ngừng worker và xóa file tạm có thể khá đơn giản. Với yêu cầu gửi tiền, phát email hay gọi API đối tác, một số side effect đã xảy ra có thể không thể đảo ngược.

Hợp đồng cần nói rõ:

- Có thể yêu cầu hủy trong những trạng thái nào?
- Sau khi nhận yêu cầu, server có cam kết **ngừng hoàn toàn** hay chỉ **best effort**?
- Có **điểm không thể hủy** (point of no return) không?
- Hủy có tác động đến kết quả đã sinh, file tạm, thông báo, phí xử lý?
- Khi đã có side effect, có quy trình **compensation** riêng không?
- Mốc thời gian để xác định request hủy đến **trước hay sau commit** là gì?
- Client biết hủy thành công hay không bằng cách đọc tài nguyên nào?

Một API đáng tin cậy không dùng từ `CANCELLED` cho cả “đã nhận yêu cầu” lẫn “đã xác nhận dừng”.

## 8. Thiết kế endpoint yêu cầu hủy

Một cách dễ diễn giải là **command resource**:

```http
POST /v1/operations/op_901/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response khi server đã ghi nhận yêu cầu nhưng chưa dừng xong:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_901",
  "state": "CANCEL_REQUESTED",
  "cancelRequestedAt": "2026-11-27T09:05:00Z",
  "cancelable": false,
  "statusUrl": "/v1/operations/op_901"
}
```

**`202` ở đây nghĩa là yêu cầu hủy đã được tiếp nhận**, không phải xác nhận kết quả cuối đã là `CANCELLED`.

### 8.1. Hủy ngay trước khi worker chạy

Nếu operation còn `QUEUED` và server có thể ngăn scheduler lấy việc, nó có thể chuyển thẳng sang `CANCELLED` và trả `200 OK` cùng representation terminal, hoặc `204 No Content` theo contract. Không cần ép mọi trường hợp phải đi qua `CANCEL_REQUESTED`, nhưng behavior phải rõ.

### 8.2. Hủy tác vụ đang chạy

Một job `RUNNING` thường cần cooperative cancellation. Server nên trả `202` hoặc trạng thái đã ghi nhận, rồi worker kiểm tra cờ hủy và chuyển sang terminal theo kết quả thực tế.

### 8.3. Hủy sau khi terminal

Nếu operation đã `SUCCEEDED`, có hai lựa chọn hợp đồng:

- Trả `409 Conflict` với mã `OPERATION_ALREADY_COMPLETED` và không thay kết quả.
- Trả `200` cùng representation `SUCCEEDED` và thông tin cancel không còn áp dụng, nếu command được định nghĩa là idempotent/no-op.

**Không có một HTTP status duy nhất bắt buộc** cho mọi yêu cầu hủy quá muộn. Điều không được làm là xác nhận `CANCELLED` khi job thực sự đã `SUCCEEDED`.

### 8.4. Hủy khác xóa metadata

Nếu người dùng muốn xóa file report hoặc lịch sử operation sau khi hoàn tất, nên có **xử lý retention/delete** riêng. Đừng để `POST .../cancel` xóa luôn bằng chứng audit trong khi job thực tế đã gửi dữ liệu đến bên thứ ba.

## 9. Chấp nhận yêu cầu hủy không có nghĩa chắc chắn hủy được

Hãy xét luồng:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    participant DB as Operation Store
    C->>A: POST /operations/op_901/cancel
    A->>DB: Đặt CANCEL_REQUESTED (atomic)
    DB-->>A: Ghi nhận thành công
    A-->>C: 202 Accepted / CANCEL_REQUESTED
    W->>DB: Kiểm tra cờ hủy tại safe point
    W->>W: Dừng việc, dọn tài nguyên có thể dọn
    W->>DB: Ghi terminal CANCELLED
    C->>A: GET /operations/op_901
    A-->>C: 200 OK / CANCELLED
```

Đây là **một đường đi thành công của việc hủy**, không phải cam kết mọi workload đều có safe point. Khi worker xử lý tác vụ bên ngoài không có API cancel, nó có thể chỉ ghi `CANCEL_REQUESTED` rồi chờ kết quả từ hệ thống kia để xác định terminal.

### 9.1. Hủy cần bền vững qua restart

Cờ hủy chỉ lưu trong RAM của API instance sẽ mất khi process khởi động lại. Với hàng đợi/worker phân tán, yêu cầu hủy phải được **persist** và được mọi worker liên quan quan sát.

### 9.2. Không để client quyết định trạng thái terminal

Client gửi request hủy là một **ý định**, không phải bằng chứng worker đã dừng. API không nên cho client PATCH trực tiếp `state=CANCELLED` nếu không có cơ chế quyền và transition do server kiểm soát.

## 10. Race giữa hoàn thành và hủy: phải có thứ tự có thẩm quyền

Một tác vụ có thể hoàn thành đúng khi request hủy đến:

```text
T1: Worker hoàn thành việc tạo file
T2: Client gửi POST /cancel
T3: Worker ghi SUCCEEDED
T4: API xử lý yêu cầu hủy
```

Hoặc thứ tự lưu có thể là:

```text
T1: API ghi CANCEL_REQUESTED
T2: Worker chưa kịp đọc cờ hủy
T3: Worker commit kết quả SUCCEEDED
```

Chỉ nhìn thứ tự **gửi** request không xác định kết quả. Phải có một **điểm quyết định có thẩm quyền** tại store/coordinator để định nghĩa trạng thái cuối.

### Quy tắc chuyển trạng thái bằng compare-and-swap

Ví dụ pseudocode:

```text
requestCancel(op):
    CAS(op, state IN [QUEUED, RUNNING], state = CANCEL_REQUESTED)
    nếu op đã terminal:
        trả terminal state / conflict theo contract

workerComplete(op, result):
    kiểm tra quyền commit và version của op
    nếu cancellation đã thắng trước điểm commit bắt buộc:
        dừng/cleanup, chuyển CANCELLED
    nếu business result đã commit trước và không thể đảo:
        chuyển SUCCEEDED; cancel đến sau bị từ chối/no-op
```

Đây là **mô hình tư duy**, không phải thuật toán đủ để tự xử lý mọi side effect ngoài database. Nếu external provider đã thực hiện giao dịch nhưng DB local chưa ghi, cần reconciliation để không tuyên bố `CANCELLED` sai.

### Quy tắc client cần biết

- **`CANCEL_REQUESTED` có thể kết thúc bằng `SUCCEEDED`**, nếu policy công bố cancellation là best effort và operation đã vượt điểm không thể dừng.
- Trạng thái terminal **`SUCCEEDED` hoặc `CANCELLED`** phải phản ánh thực tế nghiệp vụ, không phụ thuộc client nào đến trước theo giờ máy riêng.
- Retry cancel không được tạo operation mới hoặc khởi chạy compensation nhiều lần.
- Webhook có thể đến không đúng thứ tự; GET authoritative operation status phải giải quyết trạng thái hiện hành.

## 11. Hủy một lần hay nhiều lần: thiết kế retry an toàn

Client gửi `POST .../cancel`, server ghi cờ nhưng response bị mất. Khi client retry, server không nên khởi tạo thêm “quy trình hủy” thứ hai làm xóa dữ liệu lặp hoặc gửi nhiều lệnh cancel xuống đối tác.

Một policy hợp lý:

```text
Cancel command đối với op_901:
- Chấp nhận một ý định cancel cho operation khi còn trong cửa sổ hủy.
- Nếu đã CANCEL_REQUESTED và nhận lại cùng yêu cầu:
  trả trạng thái hiện tại, không tạo side effect thứ hai.
- Nếu đã CANCELLED:
  trả terminal state hoặc kết quả idempotent đã công bố.
- Nếu đã SUCCEEDED/FAILED:
  trả terminal state hoặc conflict theo policy.
```

Nếu cancel có payload nghiệp vụ (ví dụ `reason`, `refundMode`), phải phân biệt retry **cùng nội dung** với request có ý nghĩa khác. Có thể dùng `Idempotency-Key` với fingerprint hoặc một command ID riêng cho những thao tác hủy phức tạp.

Không phải mọi cancel cần header idempotency: một command có thể được server định nghĩa **idempotent theo operation ID**, nhưng cách so khớp phải được ghi rõ.

## 12. Cooperative cancellation trong worker

Một worker xuất CSV có thể kiểm tra tín hiệu hủy ở các điểm an toàn:

```text
for mỗi batch dữ liệu:
    verify operation vẫn được lease và chưa có cancel flag
    đọc batch trong giới hạn
    ghi vào file staging
    cập nhật checkpoint có thể phục hồi

trước khi publish:
    kiểm tra cancel flag và quyền commit lần cuối
    nếu được phép:
        publish một version kết quả cố định
        ghi SUCCEEDED + resultRef theo transaction/policy
    nếu cancel thắng:
        dọn staging hoặc ghi lịch cleanup
        ghi CANCELLED
```

Đây là pseudocode khái niệm. Với nhiều worker, cần phân biệt:

- **Cancel flag:** ý định dừng.
- **Lease/ownership:** worker nào có quyền xử lý operation hiện tại.
- **Fencing/version:** không cho worker cũ tỉnh lại ghi đè kết quả mới.
- **Checkpoint:** tiến độ có thể dùng để retry/resume an toàn nếu cần.
- **Terminal commit:** nơi xác lập thành công hay hủy theo điều kiện nhất quán.
- **Cleanup:** thao tác tài nguyên tạm có thể chạy riêng, không bị quên khi worker crash.

### 12.1. Safe point tùy nghiệp vụ

- Khi đang tính toán: có thể dừng giữa những batch.
- Khi đang upload file lên storage: có thể hủy multipart upload nếu provider hỗ trợ.
- Khi đang gửi email: sau khi provider nhận email, có thể không lấy lại được.
- Khi đang gọi thanh toán: yêu cầu cancel có thể không đảo charge; cần nghiệp vụ void/refund riêng.
- Khi đang tạo dữ liệu theo transaction: chỉ được rollback trước commit; sau commit cần compensation nếu phù hợp.

**Không gắn nhãn `CANCELLED` một cách đơn giản nếu side effect không thể đảo đã xảy ra và hợp đồng nói hủy nghĩa là “không có hiệu lực”.** Nếu hủy chỉ ngừng phần còn lại, phải công bố trạng thái tác động từng phần.

## 13. Hủy không tự động hoàn tác: partial effects và compensation

Giả sử một batch import đã tạo 800 trong 1.000 tài nguyên thì nhận yêu cầu hủy. Có ít nhất ba chính sách có thể tồn tại:

| Chính sách | Ý nghĩa | Điều cần công bố |
|---|---|---|
| **All-or-nothing** | Không công bố thành công nếu chưa xử lý toàn bộ; rollback nếu có transaction phù hợp | Có thật sự rollback được tất cả side effect ngoài không? |
| **Stop future work, keep committed work** | 800 tài nguyên đã tạo vẫn tồn tại; 200 chưa làm | Phải trả số liệu và cách tra cứu những tài nguyên đã tạo |
| **Compensating workflow** | Dừng xử lý rồi thực hiện các hành động bù để đảo tác động có thể đảo | Compensation cũng có thể thất bại, cần status và audit riêng |

Một representation về hủy có tác động từng phần:

```json
{
  "id": "op_import_77",
  "state": "CANCELLED",
  "progress": {
    "completedUnits": 800,
    "totalUnits": 1000
  },
  "effects": {
    "committedRecords": 800,
    "rolledBackRecords": 0,
    "cleanupState": "PENDING"
  },
  "finishedAt": "2026-11-27T09:08:00Z"
}
```

Đây là **schema ví dụ**, không chuẩn hóa cho mọi API. `CANCELLED` trong contract này phải được định nghĩa là “đã ngừng xử lý thêm”, **không phải “chưa có bản ghi nào từng được tạo”**.

Nếu tác vụ là thanh toán, refund sau cancel có thể là **một nghiệp vụ riêng** với quyền, tính lũy đẳng và trạng thái riêng; không thể giả vờ rằng tiền chưa từng chuyển.

## 14. Deadline xử lý khác timeout của HTTP client

Có hai đồng hồ thường bị nhầm:

1. **HTTP request timeout:** ví dụ client đợi response của `POST /report-exports` tối đa 10 giây.
2. **Execution deadline:** ví dụ worker được phép chạy tác vụ đến 09:30 UTC.
3. **Retention deadline:** status/file được giữ lại đến những mốc sau khi hoàn tất.

Nếu client timeout sau 10 giây, **operation có thể vẫn chạy**. HTTP timeout không phải lệnh hủy job trừ khi API và hạ tầng có contract rõ về truyền cancellation.

Ví dụ:

```text
09:00:00 Client POST export
09:00:01 Server commit op_901 = QUEUED
09:00:10 Client timeout vì mất response
09:00:11 Worker nhận việc và bắt đầu chạy
09:08:00 Operation SUCCEEDED
```

Nếu client coi timeout là failed rồi gửi POST mới với key mới, có thể tạo hai report và tăng tải. Cần giữ intent ID/idempotency key và tìm lại operation.

### 14.1. Job timeout có thể cần xử lý cleanup

Khi đến `executionDeadlineAt`:

- Không cho worker tiếp tục chiếm tài nguyên vô hạn.
- Xác định trạng thái `TIMED_OUT` hoặc `FAILED` theo schema.
- Cô lập những side effect đã xảy ra.
- Dừng/cancel request tới upstream nếu hỗ trợ, nhưng không suy ra upstream chưa commit.
- Giữ bằng chứng đủ để retry/đối soát và không tạo trùng.

**Hết execution deadline không có nghĩa xóa trạng thái operation hoặc result ngay lập tức.**

## 15. Hết hạn: phải có nhiều chính sách độc lập

Một hệ thống có thể cần ít nhất sáu “đồng hồ”:

| Loại thời hạn | Mốc minh họa | Điều gì hết hạn? |
|---|---|---|
| **Request/initiation window** | Client được phép khởi tạo trước 18:00 | Quyền **bắt đầu** tác vụ theo lịch nghiệp vụ |
| **Execution deadline** | `executionDeadlineAt` = 09:30 | Công việc không được chạy quá mốc theo policy |
| **Cancel window** | Đến khi bước publish/commit bắt đầu | Quyền **yêu cầu hủy có hiệu lực** |
| **Operation status retention** | `statusExpiresAt` = sau 7 ngày | Quyền đọc lại **operation/status resource** |
| **Result retention** | `resultExpiresAt` = sau 24 giờ | Quyền truy xuất **dữ liệu/file kết quả** |
| **Signed URL expiry** | URL tải còn 5 phút | Một **capability liên kết tải cụ thể** hết hiệu lực |
| **Idempotency record retention** | Sau kết quả cuối ít nhất 24 giờ | Bằng chứng để nhận diện request tạo trùng |
| **Webhook delivery retention** | Event được thử gửi trong một khoảng đã công bố | Khả năng gửi lại notification, không phải tuổi thọ result |

**Các mốc 5 phút, 24 giờ, 7 ngày chỉ là ví dụ thiết kế, không phải chuẩn HTTP.**

### Đừng dùng một TTL cho mọi thứ

Nếu xóa operation status sau 5 phút nhưng file giữ 24 giờ, client có thể không biết file ở đâu. Nếu giữ status 7 ngày nhưng file chỉ giữ 24 giờ, status phải diễn giải rõ **result đã hết hạn**, không đưa link chết rồi để user đoán.

Nếu idempotency record hết hạn trước khi client retry sau sự cố, một POST cũ có thể tạo operation mới; có thể cần thêm business uniqueness hoặc endpoint tra cứu theo intent ID.

### Phân biệt expiry với revocation

File có thể **bị thu hồi sớm** do quyền người dùng thay đổi, yêu cầu xóa dữ liệu hoặc kết quả bị phát hiện không an toàn. Đó là thay đổi **quyền truy cập/retention**, không nhất thiết là “đã tới TTL”. Client cần lỗi/cách phục hồi phù hợp mà không lộ lý do nhạy cảm.

## 16. Biểu diễn các mốc thời gian trong hợp đồng

Một operation thành công có thể trả:

```json
{
  "id": "op_901",
  "state": "SUCCEEDED",
  "submittedAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:04Z",
  "finishedAt": "2026-11-27T09:08:00Z",
  "statusExpiresAt": "2026-12-04T09:00:00Z",
  "result": {
    "kind": "FILE",
    "resourceUrl": "/v1/report-exports/exp_901/content",
    "resultExpiresAt": "2026-11-28T09:08:00Z",
    "contentType": "text/csv",
    "sizeBytes": 529440
  }
}
```

Quy ước nên được công bố:

- Timestamp dùng dạng có offset/UTC rõ (ví dụ RFC 3339).
- Mốc **inclusive/exclusive**: tại chính `resultExpiresAt`, hệ thống có còn cho đọc không?
- TTL tính từ **submittedAt**, **finishedAt** hay **lần tải cuối**? Không suy đoán.
- Hết hạn thực tế có thể chịu độ trễ cleanup, nhưng **quyền truy xuất logic** phải tuân thủ quy tắc công bố.
- Nếu result bị xóa trước hạn do policy, representation có chỉ ra không (trong phạm vi được phép tiết lộ)?
- Nếu status hết hạn, có còn endpoint tra cứu job cũ theo business ID không?
- Đồng hồ giữa client và server có thể lệch; với mốc quan trọng, SDK cần ước lượng thời gian và tránh gọi sát hạn một cách quá lạc quan.

**Không mặc định object vẫn đọc được chỉ vì cleanup vật lý chưa chạy.** Policy truy cập có thể từ chối ngay khi thời hạn logic kết thúc.

## 17. Khi tài nguyên đã hết hạn, HTTP nên trả gì?

Khi đọc một URI operation/result đã từng tồn tại nhưng nay bị xóa theo retention, một lựa chọn hợp lệ là `410 Gone` nếu server **biết và sẵn sàng công bố** rằng tài nguyên không còn khả dụng, và điều này có khả năng là lâu dài.

Ví dụ:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/result-expired",
  "title": "Result is no longer available",
  "status": 410,
  "code": "RESULT_EXPIRED",
  "detail": "The report file has passed its retention period."
}
```

`code` là extension member do API định nghĩa, không phải thành phần bắt buộc của RFC 9457.

### 17.1. 404 hay 410?

| Tình huống | Chính sách có thể phù hợp |
|---|---|
| URI/ID chưa từng tồn tại | `404 Not Found` |
| Tài nguyên từng tồn tại, đã bị loại bỏ và server muốn công bố | `410 Gone` |
| Caller không có quyền biết tồn tại hay đã hết hạn | `404` theo chính sách che giấu hoặc `403` nếu phù hợp |
| Result hết hạn nhưng status còn | `GET operation` vẫn trả `200` với trạng thái `SUCCEEDED` và thông tin result không còn truy xuất |
| Signed URL hết hạn nhưng result còn | Cấp URL mới sau auth nếu policy cho phép; không tự kết luận file đã bị xóa |
| Operation bị xóa nên server không còn biết lịch sử tồn tại | Có thể chỉ trả `404`, không thể chắc chắn `410` |

**`410` không phải status bắt buộc mọi khi TTL hết hạn.** Nó chỉ có ý nghĩa khi hệ thống biết tài nguyên đã không còn khả dụng và muốn thể hiện điều đó. Phân quyền/riêng tư quan trọng hơn sự tiện lợi của việc tiết lộ rằng một operation từng tồn tại.

### 17.2. Không hứa tái tạo được kết quả cũ nếu không có nguồn

Khi result đã hết hạn, server có thể cho phép tạo báo cáo mới với **snapshot/time-range** được công bố, hoặc yêu cầu user tạo operation mới. Nhưng dữ liệu nguồn có thể thay đổi, nên report mới **không nhất thiết giống file cũ**. Hợp đồng cần phân biệt **tải lại cùng kết quả đã lưu** với **chạy lại tác vụ**.

## 18. Truy xuất lại kết quả: một số hình thức khác nhau

Có thể tách:

1. **Lấy trạng thái:** `GET /v1/operations/{id}`.
2. **Lấy metadata kết quả:** `GET /v1/report-exports/{id}`.
3. **Tải bytes:** `GET /v1/report-exports/{id}/content`.
4. **Lấy URL tải ngắn hạn:** API trả link mới nếu result còn và caller có quyền.
5. **Tái tạo báo cáo mới:** tạo operation mới, không phải retry download.

### 18.1. Result JSON nhỏ

Với job tính toán KPI:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_301",
  "state": "SUCCEEDED",
  "result": {
    "processedOrders": 4200,
    "totalAmountMinor": 813000000
  }
}
```

Nếu payload nhỏ, API có thể nhúng result trực tiếp vào operation representation hoặc cung cấp một resource riêng. Cần giới hạn body, quyền và tính nhất quán.

### 18.2. File lớn

Với CSV vài trăm MB, status nên chứa **metadata/link** thay vì nhúng Base64 vào JSON. Download nên hỗ trợ streaming; nếu file bất biến, API có thể hỗ trợ `Range` và `ETag` để tiếp tục tải khi kết nối bị đứt, theo HTTP range semantics.

### 18.3. Redirect đến result

Một số API chọn dùng `303 See Other` để hướng client lấy result sau khi operation hoàn tất:

```http
HTTP/1.1 303 See Other
Location: /v1/report-exports/exp_901/content
Cache-Control: private, no-store
```

Đây là **một lựa chọn hợp đồng**, không phải bắt buộc với mọi asynchronous operation. Nếu dùng trên status endpoint, cần cân nhắc client SDK đang trông đợi `200` JSON hay tự follow redirect; không tự thay đổi trong phiên bản API đã triển khai mà không có kế hoạch tương thích.

### 18.4. Khi không còn result nhưng operation vẫn còn

```json
{
  "id": "op_901",
  "state": "SUCCEEDED",
  "result": {
    "kind": "FILE",
    "available": false,
    "reason": "EXPIRED",
    "resultExpiresAt": "2026-11-28T09:08:00Z"
  }
}
```

Không đổi state sang `FAILED` chỉ vì file hết hạn **sau khi operation đã hoàn thành thành công**. Lịch sử “tác vụ thành công” và sự thật “file hiện không còn tải được” là hai thông tin khác nhau.

## 19. URL tải ký có hạn khác thời hạn giữ file

Giả sử report còn 24 giờ, nhưng API cấp link ký có thời hạn 5 phút:

```json
{
  "download": {
    "url": "https://downloads.example.test/temporary/opaque-signature",
    "expiresAt": "2026-11-27T09:13:00Z"
  },
  "resultExpiresAt": "2026-11-28T09:08:00Z"
}
```

Link trên chỉ là URL giả lập, không phải chữ ký thật. Khi hết hạn lúc 09:13, **result vẫn có thể tồn tại tới ngày hôm sau**.

Quy trình đúng:

1. Client xác thực tới API để lấy metadata/URL tải mới.
2. Server kiểm tra operation/result còn thời hạn và quyền của caller hiện tại.
3. Server cấp URL ký mới với TTL ngắn, phạm vi object, method và các điều kiện cần thiết.
4. Client tải file và xử lý hạn của link; không cố sửa chữ ký hoặc giả định link cũ có thể gia hạn bằng cách đổi tham số.

Nếu file đã hết `resultExpiresAt` hoặc đã bị thu hồi, API không được cấp URL mới chỉ vì trước đây từng tạo link thành công.

### Cần kiểm soát URL ký như một capability

URL ký thường chứa credential trong query. Không đưa URL nguyên vẹn vào analytics, logs công khai, referer không kiểm soát hoặc webhook cho bên không cần. Giới hạn thời hạn, quyền HTTP method, object/version và các ràng buộc phù hợp provider. Một link có thời hạn không tự thay thế chính sách BOLA/tenant khi **cấp** link.

## 20. Download file: độ tin cậy và ngữ nghĩa HTTP

Một kết quả file đã sẵn sàng có thể được tải:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-2026-11.csv"
Content-Length: 529440
ETag: "exp_901-file-v1"
Cache-Control: private, no-store

<CSV bytes>
```

Đây là minh họa; `Content-Length` chỉ đúng khi khớp số byte thực. Đối với tài liệu riêng tư, chính sách cache phải được lựa chọn cẩn trọng.

### 20.1. Tải tiếp với Range

Khi file bất biến và server hỗ trợ byte ranges:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=100000-
If-Range: "exp_901-file-v1"
```

Nếu range hợp lệ và representation không đổi, response có thể là `206 Partial Content` kèm `Content-Range` và bytes tương ứng. `416 Range Not Satisfiable` có thể dùng khi range không hợp lệ/không thể thỏa. Nếu file đã hết thời hạn hoặc quyền bị gỡ, phải **kiểm tra truy cập trước**, không trả bytes vì client biết ETag.

**`206` không phải mã mặc định cho polling hay JSON pagination**; nó có ngữ nghĩa HTTP range riêng.

### 20.2. Checksum và tính toàn vẹn

Khi consumer cần kiểm tra file tải có đúng bản được tạo, API có thể công bố `sha256`/digest và kích thước của **đúng phiên bản file**. ETag không phải lúc nào cũng là hash mật mã của file trong mọi backend. Nếu file được tái tạo, phải dùng version/result ID mới hoặc đổi validator phù hợp.

### 20.3. File nhạy cảm và Content-Disposition

Với dữ liệu có PII, thường chọn `Content-Disposition: attachment` và `Cache-Control: private, no-store` theo chính sách. Header filename cần escape/encode đúng chuẩn, không nối tùy ý tên gốc của user vào HTTP response.

## 21. Webhook là tín hiệu sự kiện, không thay thế nguồn trạng thái có thẩm quyền

Thay vì poll liên tục, client có thể đăng ký webhook để được thông báo khi operation thay đổi. Ví dụ:

```http
POST /callbacks/report-events HTTP/1.1
Host: consumer.example.test
Content-Type: application/json
X-Webhook-Event-Id: evt_809
X-Webhook-Timestamp: 1795770480
X-Webhook-Signature: <signature-example>

{
  "id": "evt_809",
  "type": "report-export.succeeded",
  "occurredAt": "2026-11-27T09:08:00Z",
  "data": {
    "operationId": "op_901",
    "state": "SUCCEEDED",
    "statusUrl": "https://api.example.test/v1/operations/op_901"
  }
}
```

**Tên header, schema và kiểu chữ ký là quy ước API minh họa.** Không mặc định mọi webhook có những field này hoặc chữ ký giống nhau.

### 21.1. Webhook có thể đến trễ, lặp hoặc không theo thứ tự

Tình huống:

```text
09:05:00 operation RUNNING
09:05:01 client yêu cầu hủy
09:05:02 operation CANCEL_REQUESTED
09:05:03 operation SUCCEEDED do job đã commit
09:05:04 webhook succeeded được phát
09:05:06 webhook cancel_requested đến muộn
```

Consumer **không nên ghi đè state `SUCCEEDED` bằng `CANCEL_REQUESTED`** chỉ vì event đến muộn. Dùng operation version/sequence hoặc GET authoritative status để xác định trạng thái hiện tại.

### 21.2. Event “succeeded” không bảo đảm file còn tồn tại khi nhận

Nếu webhook delivery bị chậm qua vài ngày, sự kiện có thể vẫn phản ánh đúng **việc tác vụ đã hoàn thành tại T1**, nhưng result đã hết hạn tại T2. Client cần kiểm tra `resultExpiresAt` và thực hiện GET có phân quyền; đừng hiểu event cũ là một quyền tải vĩnh viễn.

### 21.3. Phát lại webhook không tạo tác vụ mới

Webhook consumer thường cần **dedup theo event ID và scope**. Một event được gửi nhiều lần không được làm downstream gửi nhiều email, ghi nhiều bút toán hoặc tạo nhiều report mới ngoài ý định.

## 22. Bảo mật webhook và dữ liệu callback

Webhook là một HTTP request đến hệ thống bên tiêu thụ; cả hai phía cần quy định trust model:

- Producer cần biết **callback destination** nào được phép; tránh cho caller tùy ý đặt URL nội bộ dẫn đến SSRF.
- Consumer cần kiểm tra **chữ ký/HMAC hoặc cơ chế xác thực tương đương** theo contract, không tin `type`/`operationId` từ body chưa xác thực.
- Nếu dùng HMAC theo raw body, phải tính xác minh trên **đúng bytes được ký**, không parse JSON rồi serialize lại theo thứ tự field khác.
- Kiểm tra timestamp/nonce hoặc replay window theo chính sách, đồng thời dùng event dedup bền vững.
- Dùng HTTPS và quản lý/rotation secrets; không đưa secret vào log.
- Chỉ đưa **metadata tối thiểu** vào webhook; không gửi link tải ký có quyền rộng hoặc dữ liệu cá nhân không cần.
- Ghi nhận callback attempts, retry/backoff và trạng thái delivery riêng với operation status.

Một webhook có thể xác thực thành công nhưng caller không còn được quyền tải report. Quyền trên result phải được kiểm tra **khi truy cập**, không chỉ tại thời điểm phát event.

### Delivery semantics

Nhiều hệ thống webhook cung cấp **at-least-once delivery** trong một cửa sổ retry, nghĩa là có thể nhận sự kiện lặp; một số hệ thống chỉ best effort. Hợp đồng phải nói rõ delivery window, thứ tự, cách ACK, retryable status và cách tìm sự kiện/trạng thái bị lỡ.

**Không hứa exactly-once delivery chỉ bằng việc có event ID.** Chống trùng hiệu ứng đòi consumer lưu dedup state và áp dụng xử lý nghiệp vụ có tính lũy đẳng.

## 23. Polling: nhịp kiểm tra, Retry-After và thundering herd

Khi không dùng webhook hoặc cần xác minh trạng thái hiện tại, client gọi:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Một response trạng thái đang chạy có thể dùng **quy ước riêng**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 15
Cache-Control: private, no-store

{"id":"op_901","state":"RUNNING"}
```

Ở đây `Retry-After: 15` được API dùng làm **gợi ý chờ 15 giây trước khi poll tiếp**. HTTP `Retry-After` có định dạng chuẩn, nhưng cách gắn vào response polling `200` này phải được tài liệu hóa; client **không được mặc định mọi `200` mang header đều có nghĩa giống nhau**.

### Chính sách polling tốt

- Đặt khoảng chờ tối thiểu, dùng exponential backoff/jitter khi phù hợp.
- Không poll quá dày khi worker còn `QUEUED` hoặc có `CANCEL_REQUESTED`.
- Khi `429 Too Many Requests`, tuân thủ `Retry-After` và điều phối những pollers cùng quota.
- Có tổng deadline/cancellation khi người dùng không còn theo dõi.
- Không giữ mãi thread/connection để chờ một response kéo dài, trừ khi dùng long polling theo hợp đồng riêng.
- Sau khi client restart, đọc lại operation ID đã lưu thay vì tạo task mới.
- Có cơ chế dừng polling khi terminal; result hết hạn là trạng thái truy cập riêng.

### 23.1. Webhook và polling có thể kết hợp

Webhook giúp giảm latency và request polling; GET status giúp xác nhận trạng thái hiện tại khi event đến trễ/lặp hoặc bị mất. Một client thường dùng **webhook làm notification, API status làm source of truth**, tùy theo mức độ nhất quán đã công bố.

## 24. ETag và conditional GET cho status resource

Nếu status thay đổi ít, API có thể hỗ trợ conditional request:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-None-Match: "op_901-v3"
```

Nếu representation không thay đổi và precondition khớp, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "op_901-v3"
Cache-Control: private, no-cache
```

Đây là tối ưu **bandwidth**, không tự giảm số request hoặc thay thế rate limit. Trong ví dụ này, `private, no-cache` cho phép private cache lưu representation nhưng **phải tái xác thực trước khi sử dụng lại**; `no-cache` khác `no-store`. Với dữ liệu nhạy cảm cần `no-store`, có thể không dùng cơ chế lưu representation/`304` ở client. Cần có quy tắc về validators, quyền, cache và representation khi user/tenant khác nhau; không dùng cùng một ETag dẫn đến chia sẻ nhầm thông tin giữa người gọi.

Nếu status thay đổi sang `SUCCEEDED`, server trả `200` với ETag mới và representation mới. **Không dùng `304` khi quyền truy cập đã bị thu hồi** chỉ vì ETag của client khớp một bản cũ.

## 25. Hợp đồng lỗi và recovery theo từng endpoint

Các lỗi xuất hiện ở **tạo operation**, **cancel**, **đọc status** và **lấy result** có ngữ nghĩa khác nhau.

| Status | Tình huống minh họa | Hành động client |
|---|---|---|
| `200 OK` | Đọc operation/metadata thành công, hoặc cancel đã hoàn tất theo contract | Xem `state` và nội dung, không suy luận chỉ từ status |
| `201 Created` | Tạo operation resource đã hoàn tất đồng bộ theo thiết kế | Lưu URI được trả |
| `202 Accepted` | Yêu cầu khởi tạo/hủy được tiếp nhận nhưng kết quả cuối chưa có | Theo dõi status; không coi như thành công nghiệp vụ |
| `204 No Content` | Cancel/no-op đã kết thúc và API không trả body | GET status nếu cần biết terminal state |
| `303 See Other` | API hướng sang result resource khi hoàn thành | Truy cập `Location` theo quyền và redirect policy |
| `400 Bad Request` | Payload thiếu/không hợp lệ, không nhận dạng cancel command | Sửa request |
| `401 Unauthorized` | Thiếu/sai credential | Xử lý xác thực |
| `403 Forbidden` | Không có quyền xem/hủy/tải của operation | Không suy ra ID là quyền |
| `404 Not Found` | Operation/result không tồn tại hoặc được che theo privacy | Kiểm tra ID và quyền |
| `409 Conflict` | Hủy quá muộn, terminal không cho hủy, state conflict | Đọc lại state và xử lý theo mã lỗi |
| `410 Gone` | Result/status đã bị loại khỏi khả năng truy xuất và server công bố điều đó | Không retry download cũ; cân nhắc tạo job mới |
| `412 Precondition Failed` | `If-Match` version guard không khớp | Đọc lại ETag/version trước thay đổi |
| `429 Too Many Requests` | Poll/hủy/tạo vượt quota | Giảm tốc theo `Retry-After`/hạn mức |
| `500`/`503`/`504` | Lỗi service, upstream hoặc mất kết nối | Không suy ra task chưa tạo/side effect chưa xảy ra; tra cứu/reconcile |

### 25.1. Ví dụ hủy quá muộn

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/operation-not-cancelable",
  "title": "Operation cannot be canceled",
  "status": 409,
  "code": "OPERATION_ALREADY_COMPLETED",
  "detail": "The operation has already reached a terminal state.",
  "statusUrl": "/v1/operations/op_901"
}
```

`code` và `statusUrl` là extension members theo RFC 9457. Không trả stack trace, nội dung tài liệu của người dùng hoặc thông tin thao tác của tenant khác.

### 25.2. Lỗi cuối của job khác lỗi HTTP khi đọc status

Nếu job `FAILED`, `GET /operations/op_901` vẫn có thể trả **`200 OK`** cùng representation:

```json
{
  "id": "op_901",
  "state": "FAILED",
  "finishedAt": "2026-11-27T09:09:00Z",
  "error": {
    "code": "SOURCE_DATA_UNAVAILABLE",
    "message": "Report data source was unavailable.",
    "retryable": true
  }
}
```

HTTP `200` nghĩa là **đọc tài nguyên status thành công**, không nghĩa job đã thành công. Nếu API muốn biểu diễn lỗi nghiệp vụ bằng một cấu trúc khác, phải phân biệt được hai lớp và không khiến client nhầm.

## 26. Phân quyền, cô lập tenant và quyền riêng tư

Operation status có thể tiết lộ:

- Tên báo cáo, kỳ dữ liệu và tenant.
- Mức tiến độ, lỗi nội bộ, số bản ghi đã quét.
- Đường dẫn kết quả hoặc signed URL.
- Người dùng khởi tạo và các tham số nhạy cảm.

Do đó, những đường đọc sau đều cần **authorization theo operation và result**:

```text
GET  /v1/operations/op_901
POST /v1/operations/op_901/cancel
GET  /v1/report-exports/exp_901
GET  /v1/report-exports/exp_901/content
POST /v1/report-exports/exp_901/download-links
```

### Nguyên tắc kiểm tra

1. Caller đã được xác thực và có đúng loại quyền (application/delegated).
2. Operation thuộc tenant và đối tượng người dùng/nhóm được cấp quyền.
3. Quyền **hủy** có thể khác quyền **xem trạng thái**.
4. Quyền **tải kết quả** có thể khác quyền **khởi tạo job**; cần đánh giá ở thời điểm tải.
5. Thời hạn lưu và yêu cầu xóa dữ liệu được thực thi cả tại storage, CDN, preview và backup theo chính sách.
6. Không tin owner/tenant ID tự khai trong request khi quyết định quyền.
7. Không dùng operation ID ngẫu nhiên hoặc URL ký như lý do bỏ object-level authorization khi cấp/quản lý liên kết.

### 26.1. User bị thu hồi quyền giữa lúc job chạy

Một nhân viên tạo export rồi bị chuyển bộ phận. Hợp đồng phải quyết định:

- Job đang chạy có tiếp tục được không?
- Ai có quyền hủy job và ai có quyền truy xuất kết quả?
- Có cần tái kiểm tra quyền khi worker đọc nguồn, khi publish và khi download không?
- Result đang ở storage có cần bị thu hồi ngay không?

Không có một chính sách phù hợp mọi hệ thống; nhưng **quyền tại thời điểm POST không nên mặc định là quyền đọc result vĩnh viễn**.

## 27. Nhất quán giữa operation, storage và webhook

Một workflow thực tế có nhiều thành phần:

```text
API → Operation DB → Queue → Worker → Object Storage → Webhook Delivery
```

Các lỗi có thể xảy ra tại ranh giới:

- Queue nhận job nhưng Operation DB chưa ghi.
- Worker tạo file nhưng crash trước khi cập nhật `SUCCEEDED`.
- Operation DB ghi `SUCCEEDED` nhưng file chưa được publish an toàn.
- Webhook `succeeded` được gửi trước khi link download đọc được.
- Client yêu cầu cancel trong lúc worker đang finalize file.
- Worker retry sau lease expired và vô tình tạo file thứ hai.

### Một quy tắc commit hữu ích

Chỉ chuyển `SUCCEEDED` khi kết quả nghiệp vụ và metadata tham chiếu đã **được ghi nhận đủ tin cậy** theo hợp đồng. Nếu cần publish file ra storage khác hệ giao dịch, dùng quy trình staging → finalize/version → transaction/commit trạng thái với khả năng reconciliation. Không tuyên bố thành công rồi hy vọng file sẽ xuất hiện sau mà không có đảm bảo nhất quán được công bố.

Với event/webhook, có thể dùng **transactional outbox** để liên kết state transition đã commit với bản ghi event cần gửi. Consumer phải vẫn **idempotent** vì delivery có thể bị lặp.

### Worker recovery

Một worker crash không có nghĩa job thất bại ngay; hệ thống có thể dùng lease timeout và retry có kiểm soát. Trước khi chạy lại, worker mới phải đối chiếu:

- Operation có `CANCEL_REQUESTED` không?
- Kết quả đã commit chưa?
- Có object/version đã publish không?
- Side effect downstream đã xảy ra chưa?
- Worker cũ có còn khả năng thực hiện sau khi lease hết hạn không?

Fencing/unique constraint và business idempotency giúp tránh hai worker cùng công bố một result, nhưng không tự rollback side effect bên ngoài.

## 28. Ví dụ end-to-end: hoàn thành, hủy và hết hạn

### 28.1. Đường hoàn thành bình thường

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    participant S as Result Storage
    C->>A: POST /report-exports + Idempotency-Key K
    A-->>C: 202 /operations/op_901
    W->>S: Tạo bản report private, xác nhận version
    W->>A: Commit SUCCEEDED + resultRef
    C->>A: GET /operations/op_901
    A-->>C: 200 state=SUCCEEDED, result URL
    C->>A: GET /report-exports/exp_901/content
    A-->>C: 200 bytes file (nếu còn quyền và retention)
```

### 28.2. Đường hủy khi đang xử lý

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    C->>A: POST /operations/op_901/cancel
    A-->>C: 202 state=CANCEL_REQUESTED
    W->>W: Nhận cancel flag tại safe point
    W->>W: Dọn staging / xử lý partial effect
    W->>A: Commit CANCELLED + cleanup metadata
    C->>A: GET /operations/op_901
    A-->>C: 200 state=CANCELLED
```

### 28.3. Đường result hết hạn

```text
Ngày 27/11 09:08: operation SUCCEEDED, file exp_901 đã tạo
Ngày 27/11 09:13: link ký đầu tiên hết hạn
Ngày 27/11 10:00: client xin link mới và tải file vẫn thành công
Ngày 28/11 09:08: resultExpiresAt, không được cấp link tải mới
Ngày 28/11 10:00: GET /operations/op_901 vẫn trả 200/SUCCEEDED,
                    nhưng result.available=false, reason=EXPIRED
Ngày 04/12 09:00: statusExpiresAt; đọc operation có thể nhận 410/404
                    theo chính sách tồn tại/quyền
```

Đây là **timeline ví dụ** với các thời hạn riêng. Nó cho thấy **link hết hạn**, **file hết hạn** và **operation status hết hạn** không diễn ra đồng thời.

## 29. Mô tả hợp đồng trong OpenAPI 3.1

Một bản OpenAPI rút gọn, tập trung các điểm caller cần biết:

```yaml
openapi: 3.1.0
info:
  title: Async Report API
  version: 1.0.0
paths:
  /v1/report-exports:
    post:
      summary: Tạo công việc xuất báo cáo
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [periodFrom, periodBefore, format]
              properties:
                periodFrom:
                  type: string
                  format: date-time
                periodBefore:
                  type: string
                  format: date-time
                format:
                  type: string
                  enum: [csv]
      responses:
        "202":
          description: Operation đã được nhận, chưa bảo đảm hoàn tất
          headers:
            Location:
              schema:
                type: string
            Retry-After:
              description: Gợi ý nhịp polling theo hợp đồng này
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Tham số không hợp lệ
        "409":
          description: Xung đột trạng thái/idempotency theo chính sách
  /v1/operations/{operationId}:
    get:
      summary: Xem trạng thái operation
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Trạng thái hiện tại
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "404":
          description: Không tìm thấy hoặc bị che theo chính sách
        "410":
          description: Operation status đã bị loại khỏi thời hạn truy xuất
        "429":
          description: Vượt hạn mức polling
  /v1/operations/{operationId}/cancel:
    post:
      summary: Yêu cầu hủy operation nếu còn có thể
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Đã ghi nhận yêu cầu hủy; chưa chắc đã dừng
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "200":
          description: Trả trạng thái cuối theo chính sách command
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "403":
          description: Caller không có quyền hủy
        "404":
          description: Không tìm thấy hoặc bị che
        "409":
          description: Không thể hủy vì trạng thái hiện tại
  /v1/report-exports/{exportId}/content:
    get:
      summary: Tải file đã tạo khi còn hạn và còn quyền
      parameters:
        - name: exportId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: File báo cáo
          content:
            text/csv:
              schema:
                type: string
                format: binary
        "404":
          description: Không tìm thấy hoặc bị che
        "410":
          description: File đã hết thời hạn truy xuất
components:
  schemas:
    Operation:
      type: object
      required: [id, state, submittedAt, statusExpiresAt]
      properties:
        id:
          type: string
        state:
          type: string
          enum:
            - QUEUED
            - RUNNING
            - CANCEL_REQUESTED
            - CANCELLED
            - SUCCEEDED
            - FAILED
            - TIMED_OUT
        submittedAt:
          type: string
          format: date-time
        startedAt:
          type: [string, "null"]
          format: date-time
        finishedAt:
          type: [string, "null"]
          format: date-time
        statusExpiresAt:
          type: string
          format: date-time
        cancelable:
          type: boolean
        result:
          type: [object, "null"]
          properties:
            resourceUrl:
              type: string
            resultExpiresAt:
              type: string
              format: date-time
        error:
          type: [object, "null"]
          properties:
            code:
              type: string
            message:
              type: string
```

Đây là **schema đào tạo rút gọn**, chưa đầy đủ cho production: cần security schemes, chính sách tenant/role, lỗi `application/problem+json`, cách xác minh idempotency key, schema version/ETag, giới hạn tốc độ, quyền download và cơ chế webhook nếu có.

Phần mô tả **văn bản** vẫn cần làm rõ:

- `202` là chấp nhận tạo hay hủy, không phải terminal success.
- State transitions, khả năng hủy, điểm không thể hủy và partial effects.
- Chính sách TTL cho status/result/signed URL/idempotency/webhook.
- Nếu result hết hạn nhưng status còn, representation thay đổi thế nào.
- Cách tra lại operation sau mất response và khi client restart.
- Lỗi `404`/`410` có công bố lịch sử tồn tại hay không.
- Polling/webhook retry, event ordering, dedup và quyền truy cập.

## 30. Ma trận kiểm thử hợp đồng: trạng thái, hủy, hết hạn, truy xuất

Một test chỉ xác nhận `POST` trả `202` chưa chứng minh job có thể hủy hay result có thể tải lại. Phải kiểm tra **nghiệp vụ đã commit và trạng thái được lưu**, kể cả khi nhiều worker chạy đồng thời.

| Tình huống | Kỳ vọng |
|---|---|
| Tạo job hợp lệ | `202`, operation ID/status URL, không hứa đã hoàn thành |
| Mất response `202` sau khi server ghi job | Retry cùng idempotency key tìm lại operation gốc, không tạo job thứ hai |
| Retry cùng key nhưng khác period/format | Lỗi mismatch; không tráo kết quả cũ sang yêu cầu mới |
| Operation QUEUED nhận cancel | Không có worker chạy tiếp nếu policy cho phép ngăn |
| Operation RUNNING nhận cancel | `CANCEL_REQUESTED`, không tự báo đã `CANCELLED` |
| Worker đọc cancel ở safe point | Terminal `CANCELLED`, cleanup được ghi theo policy |
| Job đã commit kết quả trước cancel | `SUCCEEDED` được giữ; cancel không xóa hoặc sửa kết quả trái phép |
| Hai cancel requests đồng thời | Chỉ một ý định hủy được áp; không chạy compensation trùng |
| Cancel response bị mất | Retry cancel hoặc GET status không tạo side effect hủy lần hai |
| Job không thể dừng downstream | Policy best-effort/partial effects được phản ánh trung thực |
| Job timeout | `TIMED_OUT` hoặc trạng thái được định nghĩa; không nhầm HTTP timeout với job deadline |
| HTTP POST timeout trước nhận `202` | Client không mặc định job chưa tồn tại |
| Job FAILED | GET status trả representation lỗi cuối phù hợp, không bắt buộc HTTP `5xx` |
| GET status trong QUEUED/RUNNING | Có state và gợi ý polling, không lộ dữ liệu ngoài quyền |
| GET status khi SUCCEEDED | Có resultRef đúng phiên bản và mốc resultExpiresAt |
| Status retention dài hơn result retention | Operation vẫn có lịch sử `SUCCEEDED`, result không còn tải |
| Signed URL hết hạn nhưng file còn | Có thể xin link mới sau kiểm tra auth |
| File đã hết resultExpiresAt | Không phát link mới hoặc trả bytes dù cleanup vật lý trễ |
| Status hết hạn | `410` hoặc `404` theo chính sách và quyền |
| Người dùng tenant B biết op_901 của tenant A | Không đọc, hủy hoặc tải được dữ liệu của A |
| Người dùng được xem status nhưng không được hủy | `GET` thành công, `POST /cancel` bị từ chối |
| Người dùng bị thu hồi quyền sau khởi tạo | Download/link mới phải áp quyền hiện tại theo policy |
| Webhook delivered nhiều lần | Consumer dedup event, không tạo side effect trùng |
| Webhook đến không theo thứ tự | Không ghi đè terminal state bằng event cũ |
| Webhook đến sau khi result hết hạn | Client không giả định file còn sẵn |
| Worker crash sau khi upload file nhưng trước commit status | Reconcile, không tạo kết quả trùng hoặc công bố file chưa hợp lệ |
| Hai worker cùng nhận job do lease hết hạn | Chỉ một worker được commit terminal state/result theo fencing/version |
| `429 Retry-After` khi poll | Client giảm tốc và không poll nóng |
| `ETag` status khớp | `304` chỉ khi quyền/representation còn hợp lệ |
| Download file bị ngắt giữa chừng | Range/ETag nếu hỗ trợ, không tạo job mới để tải tiếp |
| Request tải file khi chưa `READY`/`SUCCEEDED` | Trả trạng thái/lỗi phù hợp, không phát file tạm |
| Job đã thành công nhưng result bị xóa sớm do policy | Không nhầm thành job `FAILED`; lỗi truy cập riêng |
| Cleanup sau CANCELLED | Không xóa nhầm ledger/audit hoặc side effect cần lưu |
| Lỗi 403/404/410 giữa hai tenant | Không lộ tenant ID, tên báo cáo hoặc sự tồn tại nhạy cảm |

### 30.1. Mô phỏng bằng fake clock

Để kiểm thử các thời hạn mà không đợi 7 ngày ngoài đời:

```text
Fake clock T0:
    job op_901 SUCCEEDED
    resultExpiresAt = T0 + 24h
    statusExpiresAt = T0 + 7d
    signedUrlExpiresAt = T0 + 5m

T0 + 4m:
    signed URL còn hợp lệ nếu chưa bị thu hồi

T0 + 6m:
    signed URL cũ hết hạn
    API có thể cấp link mới vì result chưa hết hạn

T0 + 25h:
    API không cấp link mới
    GET result không trả bytes
    GET operation vẫn hiển thị lịch sử SUCCEEDED

T0 + 8d:
    GET operation trả 404/410 theo policy retention
```

Cần kiểm thử **ranh giới chính xác tại expiresAt**, sự khác nhau giữa đồng hồ client/server và việc cleanup chạy muộn mà không làm mở quyền đọc quá thời hạn.

## 31. Bài tập tình huống: báo cáo đối soát và webhook

Một nền tảng bán hàng có `POST /v1/report-exports`, `GET /v1/operations/{id}` và `POST /v1/operations/{id}/cancel`.

Yêu cầu sản phẩm:

- Báo cáo chạy từ 2–15 phút, đôi khi lâu hơn do dữ liệu lớn.
- Người dùng có thể yêu cầu hủy nếu tác vụ chưa vượt bước publish.
- Tác vụ có deadline tối đa 30 phút.
- Operation status giữ 7 ngày sau khi tạo.
- File CSV giữ 24 giờ sau khi hoàn tất.
- URL tải ký có hạn 5 phút và có thể cấp lại khi file còn.
- Webhook báo `report-export.succeeded`, `failed` và `cancelled`; delivery có thể lặp và trễ.
- Người dùng có thể chuyển tenant/nhóm trong thời gian xử lý.
- Một số worker chỉ chạy một lần, một số có thể retry sau khi lease expired.
- Client web đôi khi mất response `202`, và hệ thống đang đề xuất gửi POST lần nữa bằng key mới.
- Nhóm phát triển muốn trả `200 OK, state=CANCELLED` ngay khi nhận request hủy để UI “đỡ phức tạp”.
- Đội vận hành muốn xóa operation status ngay sau khi file hết hạn để tiết kiệm database.

**Câu hỏi:**

1. Thiết kế một state machine ít nhất gồm `QUEUED`, `RUNNING`, `CANCEL_REQUESTED`, `CANCELLED`, `SUCCEEDED` và `FAILED`.
2. Vì sao không nên trả ngay `CANCELLED` khi mới nhận ý định hủy?
3. Khi job commit `SUCCEEDED` đúng lúc cancel đến, cơ chế nào quyết định terminal state?
4. Làm thế nào để client tìm lại `op_901` sau khi response tạo job bị mất?
5. Phân biệt **execution deadline**, **status expiry**, **result expiry** và **signed URL expiry**.
6. Nếu URL ký hết hạn sau 5 phút nhưng file còn 20 giờ, user phải làm gì?
7. Nếu file hết hạn sau 24 giờ nhưng status còn 7 ngày, representation nên trả gì?
8. Khi webhook `succeeded` đến trễ sau `cancel_requested`, client tin điều gì là trạng thái hiện tại?
9. Một worker crash sau khi đã tạo file nhưng chưa ghi `SUCCEEDED`: cần recovery ra sao?
10. User thuộc tenant khác biết được `operationId` có quyền xem status/cancel/download không?
11. Có thể dùng `410 Gone` cho những trường hợp nào? Khi nào nên trả `404`?
12. Đề xuất tối thiểu mười contract tests bảo đảm hủy, hết hạn và truy xuất không sai.

### Gợi ý giải quyết

- **(1)** State machine có nhánh hủy hợp tác, và terminal states không bị ghi đè tùy tiện. `TIMED_OUT` là một state riêng nếu policy yêu cầu.
- **(2)** Hệ thống có thể chưa dừng worker, đang chờ safe point hoặc downstream không hỗ trợ cancel; `202/CANCEL_REQUESTED` phản ánh trung thực hơn.
- **(3)** So sánh phiên bản/transaction tại nguồn có thẩm quyền; không dựa vào thứ tự gửi request theo đồng hồ client.
- **(4)** Dùng `Idempotency-Key` ổn định, lưu kết quả idempotency và endpoint tra cứu theo intent khi cần.
- **(5)** Deadline giới hạn thời gian chạy; status retention là thời gian tra cứu lịch sử; result retention là thời gian giữ dữ liệu; URL TTL chỉ giới hạn link cụ thể.
- **(6)** Xin URL mới sau kiểm tra quyền, không sửa chữ ký cũ; chỉ khi result còn hợp lệ.
- **(7)** Giữ operation `SUCCEEDED`, đánh dấu `result.available=false`/`EXPIRED` hoặc có lỗi tải riêng; không đổi job thành failed.
- **(8)** Event là thông báo có thể trễ/lặp. GET authoritative operation hoặc dùng sequence/version để xác định trạng thái thực.
- **(9)** Reconcile file version và metadata, commit kết quả nếu hợp lệ hoặc cleanup; ngăn hai worker cùng publish.
- **(10)** Không. Cần kiểm tra tenant, object permission và quyền thao tác; ID không phải token.
- **(11)** `410` khi biết resource đã bị loại bỏ và được phép công bố; `404` khi chưa tồn tại, không biết lịch sử hoặc cần che theo privacy.
- **(12)** Test race cancel/complete, duplicate cancel, lost `202`, job timeout, status vs result TTL, expired link, auth revoked, cross-tenant access, webhook reorder/dedup, crash recovery và cleanup.

**Bài tập mở rộng:** Viết OpenAPI gồm ba endpoint tạo, status và cancel; bổ sung `GET /report-exports/{id}/content` với `410`. Vẽ hai sơ đồ sequence: (a) cancel được chấp nhận rồi worker dừng ở safe point; (b) cancel đến sau khi job đã commit. Thử bốn mốc đồng hồ bằng fake clock và giải thích vì sao không thể dùng một trường `expiresAt` duy nhất.

## 32. Checklist trước khi công bố hợp đồng tác vụ bất đồng bộ

- [ ] Tài nguyên operation có ID và status URL được trả/lưu đáng tin cậy sau `202`.
- [ ] API phân biệt nhận yêu cầu tạo với thành công nghiệp vụ cuối cùng.
- [ ] State machine, terminal states và transition rules được tài liệu hóa.
- [ ] Hủy là **yêu cầu** có thể best effort; trạng thái `CANCEL_REQUESTED` khác `CANCELLED`.
- [ ] Đã công bố trạng thái nào hủy được và point of no return.
- [ ] Race cancel-vs-complete có nguồn quyết định có thẩm quyền và không ghi đè sai terminal state.
- [ ] Cancel retry/idempotency không làm compensation/cleanup lặp ngoài ý định.
- [ ] Worker có cơ chế kiểm tra cancel, lease/fencing, safe points và crash recovery.
- [ ] Partial effects, rollback/compensation và cleanup được mô tả trung thực.
- [ ] HTTP timeout của caller không bị nhầm thành job execution timeout.
- [ ] Execution deadline, cancel window, status retention và result retention là các mốc riêng.
- [ ] Signed URL TTL không bị nhầm với tuổi thọ file; có cách cấp link mới nếu được phép.
- [ ] Idempotency key retention có contract riêng và client có đường tìm lại job sau mất response.
- [ ] Hết result không tự đổi `SUCCEEDED` thành `FAILED`; có khả năng biểu diễn result không còn.
- [ ] `404`/`410`/`403` có chính sách rõ và không rò lịch sử tài nguyên nhạy cảm.
- [ ] Result download/preview/Range/caching đều kiểm tra quyền và thời hạn.
- [ ] Polling có nhịp, `Retry-After` nếu dùng theo contract, backoff, jitter và rate limit.
- [ ] Webhook có xác thực, event ID, retry/dedup, xử lý thứ tự và expiry/delivery window.
- [ ] Webhook là notification, không phải quyền tải file vĩnh viễn hoặc nguồn trạng thái bất biến.
- [ ] Có audit cho actor/user/tenant, cancel, result access và state transitions mà không log token/PII thừa.
- [ ] Có giám sát stuck jobs, cancel latency, expired result access và storage cleanup backlog.
- [ ] Contract tests bao gồm duplicate POST, cancel-vs-commit race, worker crash, expiry boundaries, auth revoked và webhook delay.

## 33. Ghi nhớ

**Hợp đồng của tác vụ bất đồng bộ không kết thúc ở `202 Accepted`.** Client cần một operation resource có trạng thái rõ, cách yêu cầu hủy, thời hạn thực thi, thời hạn giữ trạng thái và thời hạn truy xuất kết quả.

**Hủy không đồng nghĩa rollback:** `CANCEL_REQUESTED` chỉ xác nhận yêu cầu, còn `CANCELLED` phải phản ánh worker đã dừng theo chính sách. Khi hủy tranh chấp với hoàn thành, cần một thứ tự commit có thẩm quyền; công việc đã có side effect có thể cần compensation hoặc vẫn được xác nhận `SUCCEEDED`.

**Hết hạn có nhiều lớp:** execution deadline khác status TTL, result TTL, signed URL expiry, idempotency retention và webhook delivery window. File hết hạn không làm thay đổi lịch sử một operation đã thành công; link ký hết hạn không đồng nghĩa file bị xóa; timeout của HTTP client không chứng minh job chưa bắt đầu.

**Truy xuất lại phải an toàn và đáng tin:** lưu operation ID/idempotency key, GET status có phân quyền, tải bản kết quả đúng version trong thời hạn, xử lý `404`/`410` theo chính sách, dùng polling/webhook với backoff và dedup. Các cam kết này gắn với HTTP, bảo mật, tính nhất quán và khả năng tương thích như những phần bắt buộc của thiết kế API.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (`202`, `200`, `204`, `303`, `404`, `409`, `410`, `412` và điều kiện HTTP); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cache/validator); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (lỗi có cấu trúc); [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (`429`); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (liên kết điều hướng); [RFC 6266 — Content-Disposition](https://www.rfc-editor.org/rfc/rfc6266) (filename tải về); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (tính toàn vẹn); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả operation và response).
