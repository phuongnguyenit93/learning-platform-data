# Trạng thái chờ, đang xử lý, thành công, thất bại và bị hủy

## 1. Vì sao tác vụ dài cần một hợp đồng trạng thái riêng?

Giả sử người dùng yêu cầu xuất báo cáo gồm hàng triệu đơn hàng. API phải kiểm tra quyền, truy vấn dữ liệu, kết xuất file, lưu file và thông báo kết quả. Quá trình này có thể mất nhiều phút; giữ nguyên một HTTP connection trong suốt thời gian đó dễ gặp timeout ở gateway, client và hệ thống phía sau.

Thay vì chờ cho đến khi file được tạo xong, API có thể **tiếp nhận một tác vụ bất đồng bộ**:

```http
POST /v1/report-exports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-2026-11-27

{
  "type": "orders",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-27",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "links": {
    "self": "/v1/operations/OP-1042"
  }
}
```

Client được một **operation ID** và có thể theo dõi tiến độ thay vì chờ một response kéo dài. Nhưng ngay lúc nhận `202`, báo cáo **chưa chắc đã được tạo**. Tác vụ có thể chuyển qua:

```text
queued → running → succeeded
                 ↘ failed
queued/running → cancellation_requested → cancelled
                                           hoặc succeeded / failed
```

Đối với tích hợp API, các trạng thái phải được hiểu như một **hợp đồng về cam kết và tác động nghiệp vụ**, không chỉ là chuỗi dùng để hiển thị thanh tiến độ.

Trong chương **Tác vụ dài, bất đồng bộ và webhook** của module `INTEGRATION_API_FUNDAMENTALS`, bài này phân tích cách xây dựng vòng đời trạng thái, response HTTP, polling, webhook, retry, idempotency và hủy tác vụ. Mục tiêu là thiết kế API như hợp đồng giao tiếp rõ ràng, có thể kiểm thử và vận hành tin cậy giữa các hệ thống.

## 2. Phân biệt HTTP request, operation và tài nguyên nghiệp vụ

Ba đối tượng này thường bị nhầm lẫn:

| Đối tượng | Mô tả | Ví dụ | Vòng đời |
| --- | --- | --- | --- |
| **HTTP request** | Một lần client gửi thông điệp và nhận response hoặc lỗi mạng. | `POST /report-exports`. | Mili-giây đến giây; có thể timeout. |
| **Operation/task/job** | Một đơn vị công việc logic được hệ thống nhận và theo dõi. | `OP-1042` tạo file báo cáo. | Giây đến phút/giờ; có thể tiếp tục sau khi HTTP request kết thúc. |
| **Business resource/result** | Đối tượng/kết quả mà operation tạo, sửa hoặc tác động. | File `REPORT-18` hoặc bản ghi refund. | Có vòng đời riêng, có thể tồn tại lâu hơn operation. |

Client có thể gửi **nhiều HTTP requests để tra cứu cùng một operation**. Operation có thể tạo **một hoặc nhiều tài nguyên nghiệp vụ**, hoặc thất bại mà không tạo được kết quả mong muốn.

### 2.1. HTTP 202 không phải trạng thái hoàn tất

Theo HTTP semantics, `202 Accepted` nghĩa là request đã được **chấp nhận để xử lý**, nhưng quá trình xử lý **chưa hoàn tất và cuối cùng có thể không được thực hiện**. HTTP không có cơ chế tự động “gửi lại status cuối” của một response `202` đã phát. API phải cung cấp cách theo dõi phù hợp, chẳng hạn operation resource hoặc webhook.

Ngược lại:

- `201 Created` có thể dùng khi **một resource thực sự đã được tạo**. Nếu resource đó là một *job* đang chờ, `201` chỉ chứng minh job resource đã được tạo, **không có nghĩa business result đã xong**.
- `200 OK` khi `GET /operations/{id}` nghĩa request tra cứu trạng thái thành công; ngay cả khi `status:"failed"`, response GET vẫn có thể là `200`.
- `204 No Content` có thể biểu thị một operation HTTP cụ thể đã hoàn tất mà không cần body, nhưng không nên dùng thay status resource cho một công việc còn đang chờ.

### 2.2. Không đồng nhất operation status với business status

Một operation “gửi yêu cầu hoàn tiền đến payment provider” có thể `succeeded` vì **đã gửi và được tiếp nhận thành công**, trong khi refund nghiệp vụ vẫn `pending_settlement`. Nếu consumer hiểu `succeeded` là “khách đã nhận tiền”, hệ thống sẽ thông báo sai.

Hợp đồng phải xác định **thành công của điều gì**: tạo file, hoàn thành xử lý batch, ghi nhận payment, hay settlement cuối. Nếu operation chỉ hoàn tất bước trung gian, hãy đặt tên và mô tả postcondition chính xác.

## 3. Năm trạng thái cơ bản và ý nghĩa của chúng

Một mô hình dễ tiếp cận gồm năm trạng thái: **chờ, đang xử lý, thành công, thất bại, bị hủy**.

| Trạng thái | Tên máy minh họa | Ý nghĩa phải cam kết |
| --- | --- | --- |
| **Chờ** | `queued` | Operation đã được tiếp nhận bền vững nhưng chưa bắt đầu thực hiện công việc chính. |
| **Đang xử lý** | `running` | Worker đang thực hiện hoặc operation thuộc giai đoạn xử lý chưa hoàn tất theo định nghĩa. |
| **Thành công** | `succeeded` | Những postconditions của **operation này** đã đạt theo hợp đồng. |
| **Thất bại** | `failed` | Operation kết thúc mà không đạt postconditions; server không còn tự retry operation này theo policy hiện tại. |
| **Bị hủy** | `cancelled` | Hủy đã có hiệu lực theo mức cam kết và sẽ không tiếp tục business effect nằm ngoài giới hạn hủy. |

Hai điều cần chú ý:

1. **Các tên không phải enum HTTP chuẩn**. HTTP không bắt buộc dùng `queued` hay `running`. API phải tài liệu hóa chính xác tên, kiểu, transition và ý nghĩa.
2. **`failed` thường nên là terminal failure**, trong khi một lần chạy (*attempt*) thất bại nhưng sắp được retry **chưa phải** operation thất bại cuối cùng.

Nếu hệ thống muốn phân biệt `pending`, `scheduled`, `retry_wait` hoặc `cancellation_requested`, có thể bổ sung các trạng thái trung gian; không nên dùng chúng tùy tiện nếu client chỉ hiểu năm trạng thái cơ bản.

### 3.1. Trạng thái “terminal” và “non-terminal”

Theo contract minh họa:

```text
Non-terminal: queued, running, cancellation_requested
Terminal:     succeeded, failed, cancelled
```

**Terminal** nghĩa operation đã ra quyết định cuối về kết quả. Client thường không tiếp tục poll liên tục; nó xử lý result/error, xác nhận hoặc lưu trạng thái.

Không tự coi `cancelled` đồng nghĩa `failed`. Khác biệt này quan trọng trong UI, audit, metrics và cách phục hồi; hủy có thể là ý định hợp lệ của user, không phải sự cố hệ thống.

## 4. Mô hình state machine: chuyển trạng thái nào được phép?

State machine là cách biến các từ “chờ/đang chạy/xong” thành những quy tắc có thể kiểm tra.

```mermaid
stateDiagram-v2
    [*] --> queued: accepted
    queued --> running: worker_start
    queued --> cancelled: cancel_before_start
    queued --> cancellation_requested: cancel_request
    running --> succeeded: commit_success
    running --> failed: terminal_error
    running --> queued: retry_scheduled
    running --> cancellation_requested: cancel_request
    cancellation_requested --> cancelled: cancellation_effective
    cancellation_requested --> succeeded: completed_before_cancel
    cancellation_requested --> failed: failed_during_cancel
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

Sơ đồ là **một thiết kế minh họa**. Không phải mọi API cho phép `running → queued` hay `queued → cancellation_requested`. Một operation quá ngắn có thể hoàn tất ngay từ `queued` nếu handler xử lý đồng bộ; một hệ khác có thể dùng `scheduled` hoặc `finalizing`.

### 4.1. Bảng transition minh họa

| Từ | Đến | Điều kiện chủ đạo | Ai được thực hiện? |
| --- | --- | --- | --- |
| Chưa có | `queued` | Xác thực/validate/authorize; lưu operation đủ bền vững. | API khi tiếp nhận. |
| `queued` | `running` | Worker claim job hợp lệ, chưa bị hủy/hết hạn, lease hợp lệ. | Scheduler/worker. |
| `running` | `succeeded` | Đã đạt các postconditions và commit bằng chứng kết quả. | Worker/domain service. |
| `running` | `queued` | Attempt lỗi có thể retry; chưa hết deadline/attempt budget. | Retry policy/worker. |
| `running` | `failed` | Lỗi cuối, hết retry budget hoặc không thể xử lý theo domain. | Worker/reconciliation. |
| `queued` | `cancelled` | Có thể ngăn job chưa bắt đầu; commit hủy thành công. | Cancellation handler. |
| `queued/running` | `cancellation_requested` | Hủy được tiếp nhận, chưa chắc đã có hiệu lực. | Cancellation handler. |
| `cancellation_requested` | `cancelled` | Worker đã ngừng theo cam kết và xử lý release/compensation cần thiết. | Worker/coordinator. |
| `cancellation_requested` | `succeeded` | Công việc commit hoàn tất trước khi yêu cầu hủy có hiệu lực. | Worker; phụ thuộc contract. |

Mọi transition phải được **bảo vệ tại nguồn trạng thái có thẩm quyền**, không chỉ kiểm trong controller rồi cập nhật sau.

### 4.2. Điều gì xảy ra khi nhận trạng thái cuối?

Với một mô hình terminal bất biến:

```text
succeeded → running      // Không hợp lệ
failed → succeeded       // Không hợp lệ nếu không có cơ chế sửa riêng
cancelled → running      // Không hợp lệ
```

Nếu nghiệp vụ cần chạy lại, nên tạo **operation mới** (hoặc một attempt mới trước khi operation cũ được đánh dấu terminal). Nếu buộc phải sửa lịch sử, cần bản ghi correction/reconciliation có audit rõ thay vì âm thầm đảo terminal status.

## 5. Thiết kế API để tiếp nhận tác vụ

### 5.1. Resource-oriented endpoint

```http
POST /v1/report-exports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 1e4aa0bc-2fe1-4787-bc67-demo

{
  "type": "orders",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-27",
  "format": "csv"
}
```

Giả sử server kiểm tra quyền xuất dữ liệu, lưu operation và dữ liệu để phục hồi công việc. Khi **chấp nhận xử lý bất đồng bộ**:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "statusVersion": 1,
  "links": {
    "self": "/v1/operations/OP-1042",
    "cancel": "/v1/operations/OP-1042/cancellation"
  }
}
```

`Location` ở đây trỏ đến **operation monitor** theo convention của API. Header này không tự định nghĩa “job được hoàn tất sau bao lâu”. Khi GET URI đó, client phải nhận thông tin trạng thái theo schema đã công bố.

### 5.2. Khi tạo job resource ngay bằng `201`

Một API có thể mô hình hóa `POST /v1/jobs` như **tạo một job resource** ngay:

```http
HTTP/1.1 201 Created
Location: /v1/jobs/J-42
Content-Type: application/json

{"id":"J-42","status":"queued"}
```

`201` là hợp lý nếu job resource đã được tạo; trạng thái `queued` nói rõ công việc chưa hoàn thành. **Không kết luận mọi task bất đồng bộ bắt buộc trả 202**. Chọn HTTP semantics theo tài nguyên và cam kết thực.

### 5.3. Một job không được “accepted” giả khi không lưu được

Nếu server đã trả `202` nhưng operation chỉ nằm trong memory và mất khi process crash, consumer có thể không bao giờ tìm thấy `OP-1042`. Khi contract hứa durable acceptance, provider phải lưu đủ dữ liệu để recover trước khi xác nhận, ví dụ transaction tạo operation + outbox/queue-intent.

Nếu admission control thấy hàng đợi đầy trước khi nhận request, cần từ chối phù hợp (`429`/`503` theo nguồn) chứ không trả `202` và âm thầm làm mất công việc.

## 6. Tài nguyên trạng thái: representation ổn định cho mọi giai đoạn

Một contract minh họa:

```json
{
  "id": "OP-1042",
  "kind": "orders_export",
  "status": "running",
  "statusVersion": 4,
  "createdAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:20Z",
  "finishedAt": null,
  "progress": {
    "completedUnits": 4000,
    "totalUnits": 10000,
    "unit": "orders",
    "percent": 40
  },
  "attempt": 1,
  "links": {
    "self": "/v1/operations/OP-1042",
    "cancel": "/v1/operations/OP-1042/cancellation"
  }
}
```

Trạng thái không chỉ là `status`; consumer còn cần **định danh, loại operation, mốc thời gian, kết quả/lỗi và liên kết hành động**. Tuy nhiên, mỗi field bổ sung phải có ý nghĩa và quyền truy cập rõ ràng.

| Field | Ý nghĩa theo contract | Lưu ý |
| --- | --- | --- |
| `id` | Định danh một logical operation. | Không sử dụng ID tuần tự để thay authorization. |
| `kind` | Loại công việc. | Giúp consumer chọn UI và schema kết quả. |
| `status` | Trạng thái canonical hiện tại. | Enum và transitions phải được công bố. |
| `statusVersion` | Số phiên bản tăng khi trạng thái/dữ liệu monitor được commit. | Dùng chống cập nhật ngược/out-of-order. |
| `createdAt` | Thời điểm operation được ghi nhận. | Server-side UTC và RFC 3339. |
| `startedAt` | Thời điểm bắt đầu xử lý theo định nghĩa. | Có thể rỗng khi queued; retry có thể cần timestamps riêng. |
| `finishedAt` | Mốc trạng thái terminal được ghi nhận. | Không nhất thiết bằng thời điểm khách nhận webhook. |
| `progress` | Tiến độ ước tính hoặc đơn vị đã hoàn tất. | Không nên hứa chính xác 100% nếu chỉ là heuristic. |
| `attempt` | Số lần thực thi worker cho operation. | Không phải số lần client đã gửi HTTP request. |
| `result`/`links.result` | Kết quả hoặc URI tải/tra kết quả. | Chỉ có khi thích hợp; phải authorize. |
| `error` | Lý do thất bại đã lọc. | Không chứa stack trace/token/PII. |
| `links.cancel` | Khả năng yêu cầu hủy theo contract. | Link xuất hiện không miễn kiểm tra quyền và state. |

### 6.1. Phân biệt field không có, `null` và giá trị thật

`finishedAt: null` khi đang chạy có nghĩa “chưa có mốc kết thúc” nếu schema định nghĩa như vậy. `result` không xuất hiện có thể là do chưa thành công hoặc không thuộc projection; client không nên suy ra `result:null` luôn đồng nghĩa thất bại. Với `error`, tốt nhất chỉ trả cấu trúc error cho trạng thái `failed` và có quy tắc rõ khi cancelled.

### 6.2. Hãy thiết kế theo snapshot nhất quán

Không trả `status:"succeeded"` cùng `finishedAt:null` và `result` chưa tồn tại do lấy ba giá trị từ các caches khác nhau, trừ khi contract cố ý hỗ trợ consistency kiểu đó và thông báo rõ. Tối thiểu, operation monitor nên biểu diễn **một snapshot hợp lý** của status và metadata đã commit.

## 7. Trạng thái chờ: accepted, pending, queued và scheduled

Các từ này thường xuất hiện trong UI nhưng không hoàn toàn đồng nghĩa:

- **`accepted`:** API đã chấp nhận công việc; có thể là **sự kiện tiếp nhận** chứ không phải một trạng thái dài hạn.
- **`pending`:** khái quát “chưa hoàn tất”; quá rộng nếu dùng để bao gồm cả chờ cấp tài nguyên và chờ điều kiện người dùng.
- **`queued`:** đã có trong luồng xử lý/đợi worker; hợp đồng cần nói liệu job đã persist bền vững hay chưa.
- **`scheduled`:** được hẹn chạy sau thời điểm xác định, không phải đang chờ ngay lập tức.
- **`retry_wait` hoặc `delayed`:** một attempt thất bại và được hoãn theo backoff, operation chưa terminal.

Nếu API chỉ dùng năm trạng thái cơ bản, có thể gom `scheduled`/`retry_wait` dưới `queued` nhưng bổ sung:

```json
{
  "status": "queued",
  "reasonCode": "RETRY_BACKOFF",
  "nextAttemptAt": "2026-11-27T09:06:00Z"
}
```

`nextAttemptAt` là **ước tính lịch xử lý của provider**, không phải SLA và không phải `Retry-After` bắt buộc của HTTP. Provider có thể không muốn công bố lý do chờ vì bảo mật hoặc sự biến động của scheduler.

### 7.1. Không nói “đã bắt đầu xử lý” khi mới nhận vào queue

Nếu UI hiển thị “Đang xử lý 70%” trong khi tác vụ còn chưa được worker nhận, người dùng có thể hiểu sai. Trạng thái `queued` có thể có **thứ tự queue ước tính**, nhưng hàng đợi và độ ưu tiên thay đổi liên tục, nên số thứ tự không được dùng như một cam kết thời gian hoàn tất.

### 7.2. Queue đầy: accepted khác rejected

Nếu job chưa được lưu bền vững, nên trả một response từ chối như `429` (caller vượt rate/quota) hoặc `503` (hết khả năng tiếp nhận toàn dịch vụ). Không trả `202` rồi dựa vào một job ID không thể tra cứu.

## 8. Trạng thái đang xử lý: một operation có thể có nhiều attempts

`running` có thể bao gồm các bước đọc dữ liệu, gọi downstream, tính toán, upload và finalize. Một attempt worker bị lỗi mạng không nhất thiết làm **logical operation** thất bại cuối cùng.

```text
09:00:00 queued, attempt=0
09:00:20 running, attempt=1
09:01:10 lỗi kết nối tạm thời → queued, nextAttemptAt=09:02
09:02:00 running, attempt=2
09:02:30 succeeded, finishedAt=09:02:30
```

Đây là **một operation thành công với hai attempts**, không phải hai operation độc lập. Client không nên gửi lại `POST` mới chỉ vì thấy attempt counter tăng.

### 8.1. Lease/heartbeat và worker bị chết

Một scheduler có thể cấp **lease** cho worker khi claim job. Worker gia hạn heartbeat; nếu lease hết hạn, hệ thống có thể cho worker khác nhận lại công việc.

| Vấn đề | Quy tắc cần có |
| --- | --- |
| Worker A bị dừng | Job cần được recover sau lease/deadline. |
| Worker A chưa chết nhưng mạng chậm | Worker B có thể nhận lại; cần **fencing token/version** để A không ghi kết quả stale. |
| Có hai attempts chạy chồng lấn | Phải bảo vệ business side effects, không chỉ status. |
| Heartbeat bị trễ | Không đánh dấu `failed` cuối chỉ vì một lần trễ; cần policy. |
| Attempt vượt deadline | Có thể timeout/retry hoặc terminal fail tùy ngân sách. |

### 8.2. Không để worker hồi sinh trạng thái cuối

Nếu user đã hủy job, worker A cũ tỉnh lại sau timeout và cố ghi `running` hoặc `succeeded`, storage cần từ chối transition không hợp lệ bằng expected version/lease token. Nếu external side effect đã commit thì status phải phản ánh thực tế; không được “ghi cancelled cho đẹp” để che thành công không thể đảo ngược.

## 9. Trạng thái thành công: mô tả postcondition, không chỉ kết thúc hàm

Một export có thể `succeeded` khi:

1. Tập dữ liệu được truy vấn theo quyền/snapshot đã công bố.
2. File được tạo, kiểm tra và lưu tại nơi có thẩm quyền.
3. Metadata kết quả và quyền tải file đã được commit.
4. Operation monitor trỏ tới kết quả có thể truy cập theo contract.

```http
GET /v1/operations/OP-1042 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "op-1042-v7"

{
  "id": "OP-1042",
  "status": "succeeded",
  "statusVersion": 7,
  "createdAt": "2026-11-27T09:00:00Z",
  "finishedAt": "2026-11-27T09:05:30Z",
  "result": {
    "reportId": "REPORT-18",
    "format": "csv"
  },
  "links": {
    "self": "/v1/operations/OP-1042",
    "result": "/v1/reports/REPORT-18/download"
  }
}
```

URI kết quả có **quyền truy cập riêng**. Nếu dùng signed download URL, cần TTL, giới hạn scope và tránh log; không mặc định bất kỳ ai có link trong response đều được tải.

### 9.1. `succeeded` của task không bảo đảm consumer đã nhận webhook

Webhook delivery là một **quá trình riêng**. Job có thể thành công lúc 09:05, trong khi webhook delivery thất bại vài lần và được gửi lúc 09:10. Không đảo trạng thái job từ `succeeded` về `running` chỉ vì callback chưa được giao đến consumer.

### 9.2. Thành công một phần

Nếu job xử lý 1000 items và 900 thành công, không nên ghi `succeeded` một cách mơ hồ. Có thể chọn:

- **All-or-nothing:** có item thất bại thì operation `failed` và rollback/bù theo contract.
- **Best-effort batch:** operation `succeeded` có nghĩa “đã hoàn tất duyệt batch”, nhưng `result` phải phân biệt 900 thành công/100 thất bại.
- **Partial terminal status:** thêm `partially_succeeded` nếu ứng dụng thật cần và client được chuẩn bị để xử lý.

Không có cách phổ quát; quan trọng là **postcondition có thể kiểm chứng và response không gây hiểu lầm**.

## 10. Trạng thái thất bại: attempt lỗi khác operation lỗi cuối

`failed` nên cho consumer biết không còn tiến trình tự động hoàn thành operation này trong workflow hiện tại, hoặc không thể đạt kết quả theo hợp đồng.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "failed",
  "statusVersion": 8,
  "finishedAt": "2026-11-27T09:07:00Z",
  "attempt": 3,
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Không thể hoàn tất xuất báo cáo.",
    "retryableByClient": false
  }
}
```

**`HTTP 200` ở đây là kết quả của GET operation, không phải kết quả thành công của export.** `retryableByClient` là extension minh họa: client không nên suy rằng tự gửi lại `POST` sẽ an toàn chỉ từ một boolean. Cần xét quyền, idempotency, business effect và workflow restart được hỗ trợ.

### 10.1. Phân loại nguyên nhân

| Nguyên nhân | Có thể xử lý nội bộ | Khi nào thành terminal `failed` |
| --- | --- | --- |
| Kết nối upstream chập chờn | Retry backoff, circuit breaker. | Hết deadline hoặc retry budget. |
| Không đủ quyền đọc dữ liệu | Có thể dừng ngay. | Quyền không còn và không có đường hợp lệ để tiếp tục. |
| Input nghiệp vụ trở nên không hợp lệ | Đối soát/reject nếu bất biến không thỏa. | Đã có kết luận cuối về operation. |
| Worker crash | Reclaim qua lease, chạy lại an toàn. | Không mặc định terminal nếu recover được. |
| Thao tác bên ngoài ở trạng thái không rõ | Query external status hoặc reconciliation. | Chỉ khi có kết luận đủ tin cậy, không đánh dấu “failed” vì timeout đơn lẻ. |
| Đã hết TTL của resource liên quan | Policy-specific. | Không thể hoàn thành đúng hợp đồng nữa. |

### 10.2. Tránh tiết lộ chi tiết nội bộ

Không đặt `stackTrace`, SQL, token, email, payment details hoặc internal hostnames vào `error` public. Dùng `code` ổn định, thông điệp an toàn và `requestId`/`operationId` để đội vận hành tra cứu logs có phân quyền.

### 10.3. `failed` không có nghĩa mọi side effect đã được đảo ngược

Một batch có thể đã gửi 30 emails rồi thất bại ở email thứ 31. Nếu operation `failed`, 30 emails **không thể bị thu hồi**. Hợp đồng phải nêu partial effects, compensation hoặc quyền tra cứu per-item results. Đối với money/ledger, không thể tuyên bố rollback giao dịch đã settlement chỉ vì task orchestration thất bại sau đó.

## 11. Trạng thái bị hủy: yêu cầu hủy không phải kết quả hủy

Một client muốn dừng export đang chạy:

```http
POST /v1/operations/OP-1042/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

Server có thể **tiếp nhận yêu cầu** nhưng worker vẫn đang ghi file hoặc gọi downstream. Trong trường hợp chưa xác nhận ngừng:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json

{
  "id": "OP-1042",
  "status": "cancellation_requested",
  "statusVersion": 5
}
```

Khi có hiệu lực:

```json
{
  "id": "OP-1042",
  "status": "cancelled",
  "statusVersion": 6,
  "finishedAt": "2026-11-27T09:03:00Z",
  "cancellation": {
    "requestedAt": "2026-11-27T09:02:50Z",
    "effectiveAt": "2026-11-27T09:03:00Z"
  }
}
```

### 11.1. Các mức cam kết hủy

| Mức hủy | Hệ thống cam kết gì? | Ví dụ |
| --- | --- | --- |
| **Best-effort cancellation** | Sẽ cố ngừng những bước chưa bắt đầu; có thể đã hoàn tất trước khi xử lý hủy. | Export gần xong, nén file không dừng ngay. |
| **Cooperative cancellation** | Worker kiểm cancel flag tại checkpoint rồi dừng an toàn. | Batch xử lý từng trang có checkpoint. |
| **Compensating cancellation** | Đã tạo một số effects nên phải bù theo workflow. | Đã reserve hàng, cần release reservation. |
| **Non-cancellable phase** | Sau commit/cutoff, không thể hủy operation đó. | Payment đã settlement; phải tạo refund nghiệp vụ mới. |

**Không thể hứa “cancelled = mọi thứ chưa hề xảy ra”** nếu operation đã phát side effects không thể đảo. Phải xác định checkpoint nào có thể dừng, tác động nào được giữ nguyên và điều kiện hủy được xem là thành công.

### 11.2. Hủy tác vụ không đồng nghĩa xóa monitor

`DELETE /operations/{id}` có thể có nghĩa xóa operation resource/metadata, **không mặc nhiên yêu cầu hủy công việc**. Nếu API chọn DELETE để yêu cầu cancel, phải công bố semantics rõ; với workflow có trạng thái và side effects, endpoint `POST /operations/{id}/cancellation` hoặc một cancellation subresource thường ít nhập nhằng hơn.

## 12. Race giữa thành công, thất bại và hủy

Một tình huống:

```text
T1 worker đang hoàn tất upload file
T2 user gửi cancel
T3 worker commit result
T4 cancel handler đọc state
```

Nếu worker và cancel handler cùng thao tác không có concurrency control, API có thể trả `cancelled` trong khi file đã có và webhook `succeeded` cũng đã được phát.

### 12.1. Bảng xử lý conflict

| Trạng thái có thẩm quyền tại thời điểm xử lý hủy | Phản hồi có thể phù hợp | Lưu ý |
| --- | --- | --- |
| `queued`, chưa worker claim | Chuyển atomically sang `cancelled`; trả `200`/`202` theo contract. | Chỉ terminal khi đã đảm bảo worker không thể chạy nữa. |
| `running`, còn có thể dừng | Ghi `cancellation_requested`, trả `202`. | Hủy chưa chắc thành công. |
| `succeeded` | `409 Conflict` hoặc `200` mô tả đã hoàn tất theo contract. | Không nói “đã hủy” nếu result đã commit. |
| `failed` | `409` hoặc trả trạng thái terminal có sẵn. | Không biến failed thành cancelled nếu không có lý do nghiệp vụ riêng. |
| `cancelled` | Trả lại trạng thái cancelled theo contract (idempotent cancel request). | Không tạo thêm cancellation effects. |
| `cancellation_requested` | Trả trạng thái đang xử lý hủy. | Không nhân đôi compensation. |

### 12.2. Một bước cập nhật có điều kiện

```sql
UPDATE operations
SET status = 'cancellation_requested',
    status_version = status_version + 1,
    cancellation_requested_at = CURRENT_TIMESTAMP
WHERE id = :operation_id
  AND tenant_id = :trusted_tenant_id
  AND status IN ('queued', 'running')
  AND status_version = :expected_version;
```

Lệnh chỉ có ý nghĩa khi transaction/DB isolation thực sự bảo vệ state. Sau update **0 rows**, phải đọc lại trạng thái theo quyền và quyết định response phù hợp. Nếu implementation cho hủy queued trực tiếp, logic phải ngăn worker claim cùng lúc. Nếu đã phát work to external provider, cần kiểm tra khả năng bù/đình chỉ bên đó.

### 12.3. Stale worker và fencing

Worker có thể giữ dữ liệu cũ trong memory, đặc biệt khi lease hết hạn. Một completion handler cần dùng expected version/lease token và kiểm tra cancellation policy. Nhưng nếu external side effect đã commit không thể đảo, không được đơn giản chặn cập nhật status và coi là xong: phải reconcile với nguồn có thẩm quyền, đưa operation tới outcome phản ánh thực tế.

## 13. Lỗi HTTP khi yêu cầu hủy hoặc tương tác trạng thái

| Tình huống | Status minh họa | Gợi ý xử lý |
| --- | --- | --- |
| Chấp nhận yêu cầu hủy, chưa có hiệu lực | `202 Accepted` | Theo dõi monitor; `cancellation_requested`. |
| Hủy đồng bộ thành công và trả representation | `200 OK` | Trả `cancelled` cùng version. |
| Hủy đồng bộ thành công, không trả body | `204 No Content` | Client GET monitor để biết trạng thái nếu cần. |
| Operation đã thành công và không thể hủy | `409 Conflict` | Cập nhật state; nếu cần dùng workflow bù riêng. |
| Version monitor đã thay đổi, `If-Match` sai | `412 Precondition Failed` | Re-fetch rồi xem xét lại. |
| API bắt buộc precondition nhưng thiếu | `428 Precondition Required` | Thêm conditional header đúng. |
| Operation không tồn tại/không được tiết lộ | `404 Not Found` | Không dò ID/tenant khác. |
| Monitor đã hết retention và bị loại bỏ có chủ đích | `410 Gone` khi biết và muốn công bố | Không phải mọi trường hợp xóa đều bắt buộc `410`. |
| Caller chưa xác thực hoặc thiếu quyền | `401`/`403` theo policy | Phân biệt token và authorization. |
| Vượt quota hoặc hệ thống quá tải | `429`/`503` | Backoff và retry có giới hạn. |

Các lựa chọn trên **không tự động do HTTP áp đặt**. Một API có thể chọn phản hồi idempotent `200` cho cancel operation đã cancelled/succeeded để consumer dễ đồng bộ, nếu không nói sai kết quả. Điều bắt buộc về mặt thiết kế là status code, state và side effects **phù hợp cùng một contract**.

## 14. Retry nội bộ, retry của client và operation identity

Có ba loại lặp cần tách:

1. **Client retry HTTP request tạo operation** khi mất response.
2. **Scheduler/worker retry một attempt** vì lỗi nội bộ.
3. **Webhook sender retry delivery** vì callback endpoint của consumer chưa ACK.

Chúng không nên tự tạo **ba operation mới**.

### 14.1. Idempotency khi tạo tác vụ

Một client gửi lại:

```http
POST /v1/report-exports HTTP/1.1
Idempotency-Key: export-orders-2026-11-27
Content-Type: application/json

{"type":"orders","fromDate":"2026-11-01","toDate":"2026-11-27","format":"csv"}
```

Theo contract minh họa, cùng key trong scope và **cùng request fingerprint** nên trả reference đến **cùng `OP-1042`**, không tạo hai exports độc lập. Nếu cùng key nhưng payload khác, trả lỗi có code ổn định, thường là `409` theo thiết kế API.

| Quy tắc idempotency | Cần nói rõ |
| --- | --- |
| Identity/scope | Tenant/client/endpoint nào dùng chung key? |
| Key format | Ký tự/độ dài; key phải đủ entropy hoặc được ràng buộc scope. |
| Fingerprint | Method, URI, body và những tham số nào phải giữ nguyên? |
| TTL | Server nhớ key bao lâu, sau TTL hành vi thế nào? |
| Đồng thời | Hai POST cùng key đến gần như cùng lúc được atomic dedup ra sao? |
| Replay | Server trả `202` cũ, operation hiện tại hay resource/result URL? |
| Hủy/hoàn tất | Retry cùng key vẫn trỏ operation cũ dù đã cancelled/failed/succeeded? |

**Cùng key không bảo vệ mọi tác động của worker**. Outbox/inbox, unique constraints và idempotency khi gọi external providers vẫn cần được thiết kế riêng.

### 14.2. Không suy ra thất bại từ timeout

```text
Client → POST export
Server → commit operation OP-1042
Gateway → mất response 202
Client → timeout
```

Client **không biết** request đã được tiếp nhận hay chưa. Dùng cùng idempotency key và query operation/status theo API hợp đồng thay vì tạo key mới. Với payment/refund, việc đổi key khi retry sau timeout có thể gây duplicate financial effects.

### 14.3. Attempt retry không làm operation quay về terminal thất bại

Nếu worker gặp lỗi tạm nhưng còn kế hoạch retry, có thể giữ status `queued` với `reasonCode=RETRY_BACKOFF` hoặc thêm `retrying`. Đừng đánh dấu `failed` cuối rồi lặng lẽ chuyển thành `running` nếu contract nói terminal status không đổi.

## 15. Polling: theo dõi operation mà không gây bão request

Một flow polling:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: POST /report-exports
    A-->>C: 202 + Location: /operations/OP-1042
    C->>A: GET /operations/OP-1042
    A-->>C: 200 queued
    W->>A: Update running
    C->>A: GET /operations/OP-1042
    A-->>C: 200 running
    W->>A: Commit result, succeeded
    C->>A: GET /operations/OP-1042
    A-->>C: 200 succeeded + result link
```

### 15.1. Hợp đồng polling nên định nghĩa

- Operation monitor URI lấy từ `Location` hoặc `links.self`; chỉ dùng URL/host do service tin cậy cung cấp.
- Query được phép, giới hạn tốc độ, cache behavior và auth/tenant scope.
- Cách phát hiện terminal state và khi nào ngừng polling.
- Nếu operation lâu hơn dự kiến thì có timeout/deadline client nào phù hợp?
- Nếu lỗi `429`/`503`, client nên dùng `Retry-After`, backoff có jitter, tránh retry cùng lúc.
- Nếu token hết hạn giữa quá trình, consumer lấy credential mới theo luồng được phép; không mất operation ID.
- Nếu status endpoint trả `404`/`410` sau retention, có cơ chế tìm kết quả nghiệp vụ khác không?

### 15.2. Dùng conditional GET để giảm tải

Nếu monitor trả ETag:

```http
GET /v1/operations/OP-1042 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "op-1042-v4"
```

Khi authorized representation chưa đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "op-1042-v4"
Cache-Control: private, no-cache
```

`304` là kết quả conditional GET, **không phải operation đã hoàn thành**. Client dùng lại representation phù hợp đã lưu. Bảo đảm kiểm tra quyền trước `304`; không trả validator về operation của tenant khác.

**Đừng lẫn `no-cache` với `no-store`:** `no-cache` có thể cho phép lưu response rồi revalidate; `no-store` yêu cầu không lưu response theo cache semantics. Nếu data nhạy cảm và policy không cho cache client, dùng `no-store`; khi đó lợi ích của conditional revalidation phụ thuộc việc client có representation cache hợp lệ hay không. Chọn một chính sách nhất quán thay vì phát các headers mâu thuẫn.

### 15.3. Điều tiết polling

Client thường nên chờ giữa requests và tăng khoảng chờ khi operation kéo dài. `Retry-After` nếu xuất hiện trên `429`/`503` là chỉ dẫn cần tôn trọng; API cũng có thể **công bố polling interval riêng** trong body hoặc docs. Không giả định `Retry-After` là thành phần bắt buộc của `202` và không xem nó như SLA cho thời điểm job hoàn thành.

Đặt **deadline tổng** cho UX/request workflow, nhưng không tự động gửi lệnh cancel chỉ vì người dùng đóng màn hình hoặc client ngừng poll. Operation có thể tiếp tục chạy độc lập.

## 16. Webhook: thông báo thay đổi trạng thái không thay thế nguồn sự thật

Nếu consumer có public callback endpoint, provider có thể gửi webhook khi trạng thái thay đổi thay vì yêu cầu polling liên tục. Một message minh họa:

```http
POST /integrations/orders-webhook HTTP/1.1
Host: partner.example.net
Content-Type: application/json
X-Webhook-Event-Id: evt-701
X-Webhook-Timestamp: 1795770350
X-Webhook-Signature: <signature-example>

{
  "eventId": "evt-701",
  "eventType": "operation.succeeded",
  "occurredAt": "2026-11-27T09:05:30Z",
  "operation": {
    "id": "OP-1042",
    "kind": "orders_export",
    "status": "succeeded",
    "statusVersion": 7
  }
}
```

**Tên headers và JSON schema ở đây là convention minh họa**, không phải format webhook bắt buộc cho mọi API. `X-Webhook-Timestamp` trong ví dụ là Unix epoch seconds giả định; trong triển khai thực phải công bố đơn vị, phương pháp ký và canonical input. Giá trị minh họa không phải chữ ký hợp lệ.

### 16.1. Webhook delivery không đồng nghĩa job status

```text
09:05:30 Job OP-1042 chuyển sang succeeded (đã commit)
09:05:31 Publisher gửi evt-701
09:05:36 Consumer timeout, provider chưa biết đã nhận chưa
09:06:00 Provider gửi lại evt-701
09:06:02 Consumer ACK thành công
```

Operation **vẫn succeeded** ở cả bốn mốc. Webhook sender thất bại không có nghĩa export phải chuyển `failed`. Nếu hệ thống cần theo dõi giao notification, hãy duy trì **delivery status** riêng với operation status.

### 16.2. Delivery thường có thể lặp hoặc đảo thứ tự

Không nên giả định callback được giao đúng một lần hoặc luôn theo đúng thứ tự trạng thái. Consumer cần:

- Lưu `eventId` trong scope sender để deduplicate.
- So sánh `statusVersion` hoặc version theo operation khi cập nhật projection.
- Nếu nhận `operation.running` cũ sau `operation.succeeded`, **không hồi sinh operation**.
- Dùng `GET /operations/{id}` như nguồn dữ liệu có thẩm quyền khi cần đối soát.
- ACK nhanh sau khi đã lưu event an toàn; xử lý nghiệp vụ ở worker nếu phù hợp.

Provider cần retry có giới hạn, exponential backoff, dead-letter/reconciliation và quan sát delivery failures. HTTP `2xx` từ callback chỉ chứng minh mức ACK theo webhook contract, **không bảo đảm consumer đã xử lý business effect xong**.

### 16.3. An toàn webhook

Receiver nên xác minh nguồn và toàn vẹn: một cách phổ biến là chữ ký HMAC trên **raw request body** cùng timestamp/metadata được định nghĩa trong protocol. Kiểm tra chữ ký bằng phép so sánh an toàn, giới hạn tuổi timestamp/replay window, TLS, secret rotation và quyền của event sender.

Không chỉ parse JSON rồi ký lại, vì chuẩn hóa whitespace/thuộc tính có thể làm khác bytes đã ký. Không tin các header ID/status do nguồn ngoài gửi nếu chưa xác minh signature/authentication. Tránh payload chứa raw access tokens, email/địa chỉ hoặc kết quả nhạy cảm khi consumer chỉ cần operation ID và trạng thái.

## 17. Lưu trạng thái bền vững và xử lý nguyên tử

Một mô hình storage tối giản:

```sql
CREATE TABLE operations (
  id VARCHAR(100) PRIMARY KEY,
  tenant_id VARCHAR(100) NOT NULL,
  kind VARCHAR(80) NOT NULL,
  status VARCHAR(40) NOT NULL,
  status_version BIGINT NOT NULL,
  request_fingerprint VARCHAR(128) NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  started_at TIMESTAMP WITH TIME ZONE NULL,
  finished_at TIMESTAMP WITH TIME ZONE NULL,
  next_attempt_at TIMESTAMP WITH TIME ZONE NULL,
  attempt_count INTEGER NOT NULL DEFAULT 0,
  result_ref VARCHAR(200) NULL,
  public_error_code VARCHAR(120) NULL
);

CREATE TABLE operation_keys (
  tenant_id VARCHAR(100) NOT NULL,
  operation_type VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(255) NOT NULL,
  operation_id VARCHAR(100) NOT NULL,
  request_fingerprint VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
```

Schema trên **chỉ là mô hình giảng giải**: chưa có tất cả FKs, checks, indexes, lease/fencing, retention, authorization, encryption hoặc transaction constraints. Production phải xác định rõ giá trị trạng thái hợp lệ và transition guards.

### 17.1. Tiếp nhận và enqueue cần cùng một cam kết bền vững

Một race phổ biến:

```text
1. INSERT operation status=queued vào DB
2. COMMIT
3. Publish queue message
4. Process crash trước bước 3
```

Client thấy operation `queued` nhưng không worker nào nhận. Một mẫu khắc phục là **transactional outbox**:

```text
BEGIN TRANSACTION
  INSERT operation
  INSERT operation-idempotency-key record
  INSERT outbox event TaskRequested
COMMIT

Publisher riêng đọc outbox và giao event tới worker queue
```

Nếu publisher giao message lặp khi mất ACK, consumer phải dedup/fencing để không nhân đôi tác động. Outbox giải quyết tính nguyên tử giữa **database record và ý định publish** trong một DB transaction, không tự biến broker hoặc external side effects thành exactly-once.

### 17.2. Completion có điều kiện tại commit

Một cách bảo vệ completion từ worker:

```sql
UPDATE operations
SET status = 'succeeded',
    status_version = status_version + 1,
    finished_at = CURRENT_TIMESTAMP,
    result_ref = :result_ref
WHERE id = :operation_id
  AND tenant_id = :tenant_id
  AND status = 'running'
  AND status_version = :expected_version
  AND lease_token = :current_lease_token;
```

Đây là **ví dụ cấu trúc**: `lease_token` cần tồn tại trong schema production, không có trong bảng rút gọn ở trên. Nếu UPDATE ảnh hưởng **0 rows**, worker không được tự phát `operation.succeeded`; cần tra cứu để biết đã cancelled, version cũ hay lease bị thu hồi.

Muốn công bố webhook chỉ sau khi completion commit, có thể ghi **outbox event cùng transaction** với cập nhật status và result reference. Tránh publish success trước commit rồi rollback, vì consumer sẽ tin một trạng thái chưa từng tồn tại.

## 18. Nhất quán giữa status, result và thông báo

Có ít nhất ba dữ liệu liên quan:

1. **Operation monitor:** `status`, version, timestamps và error.
2. **Business result:** file, refund, payment, shipment hoặc báo cáo đã được tạo.
3. **Notification delivery:** webhook/outbox/inbox trạng thái gửi/ACK.

Chúng không nhất thiết có cùng thời điểm hiển thị tại tất cả hệ thống.

### 18.1. Chọn rõ nguồn có thẩm quyền

Ví dụ, muốn `succeeded` nghĩa “file có thể tải”, server phải chỉ commit terminal status sau khi file đủ bền vững và download reference truy cập được theo policy. Nếu file chỉ được upload vào temporary storage và chờ antivirus scan, status có thể vẫn `running` hoặc `finalizing` cho đến khi đạt postcondition.

Với payment, `succeeded` có thể chỉ “payment authorization received”, trong khi settlement cuối do resource `payment` phản ánh. **Tên operation phải giúp người đọc hiểu postcondition**.

### 18.2. Snapshot và version giúp chống hiển thị ngược

Giả sử client nhận:

```text
Webhook evt-11: OP-1042 running, statusVersion=6
GET operation:   OP-1042 succeeded, statusVersion=7
Webhook evt-12: OP-1042 queued, statusVersion=4 (giao trễ)
```

Client nên giữ snapshot mới nhất `version=7` và bỏ qua version cũ. Nếu version không được cam kết tăng tuần tự hoặc có nhiều partitions, cần một quy tắc ordering/causality khác; **không mặc định timestamp client quyết định trật tự** vì clock skew.

### 18.3. Terminal status khác trạng thái kết quả hết hạn

Một export có thể đã `succeeded` nhưng file download đã hết TTL sau bảy ngày. **Không cần đổi operation thành `failed`** để biểu diễn điều đó. Resource download có retention riêng, ví dụ trả `410 Gone` hoặc `404` theo contract; monitor có thể lưu `resultExpiredAt`/`resultAvailable` nếu consumer cần.

## 19. Hủy an toàn: checkpoint, cleanup và compensation

Hủy không phải một ngoại lệ bị ném bất kỳ lúc nào. Nó cần **ranh giới an toàn**.

### 19.1. Một export theo từng bước

```text
Step 1: authorize + snapshot query
Step 2: read pages
Step 3: write temporary CSV
Step 4: finalize/upload
Step 5: publish report reference
```

Nếu nhận cancel ở step 2, worker có thể dừng ở cuối trang, xóa file tạm và commit `cancelled`. Nếu request hủy đến sau step 5, file đã sẵn sàng và operation có thể là `succeeded`; phải xử lý cleanup file bằng operation riêng nếu muốn xóa kết quả.

### 19.2. Có side effect không thể đảo

Với `POST /refunds`, nếu nhà cung cấp thanh toán đã thực hiện hoàn tiền, việc gọi cancel **không thể làm tiền quay ngược về số dư trước đó**. Cần phân biệt hủy orchestration với nghiệp vụ điều chỉnh/recovery.

| Giai đoạn | Có thể hủy thế nào? |
| --- | --- |
| Chưa gửi yêu cầu downstream | Dừng, release hold/reservation nếu có. |
| Đã gửi, chưa biết trạng thái | Đối soát trước khi quyết định; không giả định downstream chưa nhận. |
| Đang pending, provider hỗ trợ cancel | Gửi cancellation với idempotency riêng và theo dõi xác nhận. |
| Đã settled/committed không thể đảo | Không được ghi cancelled giả; dùng workflow refund/adjustment mới nếu nghiệp vụ cho phép. |

### 19.3. Cancellation SLA

Nếu sản phẩm hứa “hủy trong 10 giây”, phải định nghĩa mốc bắt đầu, mốc kết thúc, loại operation nào áp dụng và ngoại lệ non-cancellable phase. Một yêu cầu hủy được nhận trong 10 giây **khác** với business effect chắc chắn dừng trong 10 giây.

## 20. Hợp đồng lỗi HTTP và Problem Details

Endpoint tạo operation, lấy trạng thái và yêu cầu hủy thường có những lỗi khác nhau:

| Tình huống | HTTP status thường phù hợp | Client xử lý |
| --- | --- | --- |
| JSON/request invalid | `400`, hoặc `422` cho semantics sai theo contract | Sửa input, không retry nguyên request. |
| Chưa có token hợp lệ | `401 Unauthorized` | Lấy credential theo luồng được phép. |
| Không đủ quyền tạo/đọc/hủy | `403 Forbidden` hoặc `404` che tồn tại theo policy | Không vượt quyền. |
| Operation ID không tìm thấy | `404 Not Found` | Kiểm tra ID; không dò tenant khác. |
| Resource có lịch sử nhưng đã hết retention và không còn | `410 Gone` nếu server biết và muốn công bố | Xử lý expiry. |
| Hủy operation đã vượt điểm không thể hủy | `409 Conflict` | Đọc status hiện tại; chọn workflow khác. |
| `If-Match` cũ | `412 Precondition Failed` | Re-fetch và quyết định lại. |
| Thiếu precondition bắt buộc | `428 Precondition Required` | Thêm validator đúng. |
| Duplicate key với payload khác | `409` theo contract | Không coi như replay cùng operation. |
| Vượt quota request/queue theo client | `429 Too Many Requests` | Theo `Retry-After`, backoff/defer. |
| Service tạm quá tải | `503 Service Unavailable` | Backoff, giữ operation identity. |
| Gateway timeout sau POST | `504 Gateway Timeout` hoặc không có HTTP response | Chưa chắc request chưa commit; đối soát theo key. |

### 20.1. Problem Details khi hủy không được

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/operation-not-cancellable",
  "title": "Không thể hủy tác vụ trong trạng thái hiện tại",
  "status": 409,
  "code": "OPERATION_NOT_CANCELLABLE",
  "operationId": "OP-1042"
}
```

`code` và `operationId` là **extensions của API**, không phải members bắt buộc của RFC 9457. Không trả lý do “operation thuộc khách hàng khác đang xử lý refund” nếu caller không được quyền biết ID, trạng thái hoặc business effect.

### 20.2. Lỗi của GET monitor khác lỗi nghiệp vụ trong monitor

`GET /operations/OP-1042` trả `HTTP 200` với `status:"failed"` là một response tra cứu thành công. `GET` trả `HTTP 503` là lỗi **không tra cứu được monitor tại thời điểm đó**; không được tự ghi `status:"failed"` cho operation dựa vào sự cố tra cứu.

## 21. Phân quyền và quyền riêng tư xuyên toàn vòng đời

Một operation ID không phải credential. Dù ID đủ ngẫu nhiên, resource server vẫn phải:

1. Xác minh credential và audience.
2. Ràng buộc operation với tenant/owner/actor được phép.
3. Phân quyền riêng cho **tạo, theo dõi, xem kết quả, hủy**.
4. Không để status/error/progress tiết lộ dữ liệu tenant khác.
5. Bảo vệ kết quả download, signed URLs và retention.
6. Đặt quota cho polling, creation, cancellation và callback retries.

### 21.1. Không để operation status làm kênh dò nghiệp vụ

Nếu không có quyền, trả `404` theo policy có thể che giấu sự tồn tại. Đừng trả `409 OPERATION_ALREADY_SUCCEEDED` cho operation của user khác: như vậy đã tiết lộ state. Các field như `rowsProcessed`, `fileSize`, `errorDetails` và `resultUri` cũng có thể nhạy cảm.

### 21.2. Webhook callback là đầu vào/đầu ra nguy hiểm nếu không kiểm soát

Nếu API cho client đăng ký callback URL, provider phải kiểm soát **SSRF**: không gọi tùy ý localhost, metadata endpoints, địa chỉ nội bộ hoặc redirects không an toàn; dùng allowlist và egress policy, DNS/IP validation theo kiến trúc và TLS. Cần quản lý secret riêng theo subscription, ký payload, tránh log credentials, giới hạn retry/delivery size.

Đồng thời receiver không được tin bất kỳ webhook nào chỉ vì nó có hình thức hợp lệ. Cần signature verification, replay protection, subscription scope, event type allowlist và dedup.

### 21.3. Operation result và scope quyền thay đổi

Nếu user mất quyền đọc dữ liệu sau khi export đã tạo, không mặc định rằng `GET /reports/REPORT-18/download` vẫn được phép vĩnh viễn vì link đã xuất hiện trong monitor. Phải xác định policy: quyền kiểm tra tại lúc tạo snapshot hay tại lúc download, có yêu cầu revoke file/token khi role đổi không, và trường hợp offline export được xử lý thế nào.

## 22. Thời gian lưu monitor, trạng thái cuối và tương thích

Operation resource và business result có thể có retention khác nhau:

| Dữ liệu | Ý nghĩa retention | Tác động tới consumer |
| --- | --- | --- |
| Operation monitor | Tồn tại để client tra trạng thái, lỗi và audit. | Sau TTL, `GET /operations/{id}` có thể trả `404`/`410`. |
| Idempotency key record | Ngăn POST retry trong một cửa sổ đã công bố. | Hết TTL, gửi lại cùng key có thể tạo operation mới. |
| File/result | Cần để tải hoặc truy vấn kết quả. | Có thể expire sớm/muộn hơn monitor. |
| Webhook delivery record | Retry/đối soát trạng thái callback. | Không nên buộc client chờ webhook để biết job success. |
| Audit/traces | Phục vụ tuân thủ và điều tra. | Chính sách riêng về quyền và retention, tránh PII dư thừa. |

Một response terminal có thể cho biết:

```json
{
  "id": "OP-1042",
  "status": "succeeded",
  "finishedAt": "2026-11-27T09:05:30Z",
  "monitorExpiresAt": "2026-12-04T09:05:30Z",
  "result": {
    "downloadAvailableUntil": "2026-11-30T09:05:30Z"
  }
}
```

Các mốc trên chỉ là **policy minh họa**. Không có retention chuẩn HTTP áp cho mọi async operation. Cần đồng bộ TTL giữa idempotency, callback retry và thời hạn caller có thể phục hồi sau mất kết nối.

### 22.1. Thay đổi state enum ảnh hưởng SDK

Client cũ chỉ hiểu `queued`, `running`, `succeeded`, `failed`, `cancelled` có thể crash nếu server đột ngột thêm `cancellation_requested` hay `partially_succeeded`. Nên công bố enum tương thích, version hóa hoặc quy tắc unknown-state handling (coi là non-terminal/unknown theo policy an toàn, không tự cho là thành công).

### 22.2. Không đổi `failed` thành retryable sau release mà không thông báo

Nếu trước đây `failed` là terminal nhưng một phiên bản mới có thể tự retry và đổi `failed → running`, client cũ sẽ ngừng polling, có thể báo sai kết quả. Tốt hơn tách `retry_wait` khỏi final failure và giữ các terminal semantics ổn định.

## 23. OpenAPI 3.1: mô tả toàn bộ vòng đời operation

Đặc tả dưới đây tập trung vào **mô hình**: tạo report export, đọc monitor, yêu cầu hủy và hiểu terminal status. Để sản xuất, cần mô tả đầy đủ OAuth flows, tenant policy, error catalog và TTL.

```yaml
openapi: 3.1.0
info:
  title: Async Report Export API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateExport:
      type: object
      additionalProperties: false
      required: [type, fromDate, toDate, format]
      properties:
        type:
          type: string
          enum: [orders]
        fromDate:
          type: string
          format: date
        toDate:
          type: string
          format: date
        format:
          type: string
          enum: [csv]
    Operation:
      type: object
      required: [id, kind, status, statusVersion, createdAt, links]
      properties:
        id:
          type: string
        kind:
          type: string
          enum: [orders_export]
        status:
          type: string
          enum:
            - queued
            - running
            - cancellation_requested
            - succeeded
            - failed
            - cancelled
        statusVersion:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        startedAt:
          type: [string, "null"]
          format: date-time
        finishedAt:
          type: [string, "null"]
          format: date-time
        progress:
          type: object
          properties:
            completedUnits:
              type: integer
              minimum: 0
            totalUnits:
              type: [integer, "null"]
              minimum: 0
            unit:
              type: string
            percent:
              type: [number, "null"]
              minimum: 0
              maximum: 100
        result:
          type: object
          properties:
            reportId:
              type: string
        error:
          $ref: "#/components/schemas/OperationError"
        links:
          type: object
          required: [self]
          properties:
            self:
              type: string
              format: uri-reference
            result:
              type: string
              format: uri-reference
            cancel:
              type: string
              format: uri-reference
    OperationError:
      type: object
      required: [code, message]
      properties:
        code:
          type: string
        message:
          type: string
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
paths:
  /report-exports:
    post:
      summary: Tiếp nhận yêu cầu xuất báo cáo bất đồng bộ
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
          description: >
            Trong phạm vi tenant/operation, một key và fingerprint
            không tạo thêm logical operation trong TTL của hợp đồng.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExport"
      responses:
        "202":
          description: Operation đã được tiếp nhận; chưa hoàn tất
          headers:
            Location:
              description: URI để theo dõi operation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Input không hợp lệ
        "409":
          description: Idempotency key đã dùng cho request khác
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Quota tạo operation đã vượt
        "503":
          description: Hệ thống không thể tiếp nhận bền vững
  /operations/{operationId}:
    get:
      summary: Đọc trạng thái operation
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
        - name: If-None-Match
          in: header
          schema:
            type: string
          description: Revalidate cached operation representation nếu được phép
      responses:
        "200":
          description: Trạng thái monitor hiện tại kể cả khi failed/cancelled
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "304":
          description: Representation đã lưu vẫn hợp lệ, không có body
        "401":
          description: Chưa xác thực
        "404":
          description: Không tồn tại hoặc không được tiết lộ
        "410":
          description: Monitor đã hết retention, nếu API công bố
  /operations/{operationId}/cancellation:
    post:
      summary: Yêu cầu hủy operation nếu còn khả năng
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Trả representation có hiệu lực khi xử lý ngay
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "202":
          description: Đã tiếp nhận hủy, chưa xác nhận hoàn tất hủy
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "409":
          description: Operation không thể hủy ở trạng thái hiện tại
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "404":
          description: Operation không tồn tại/không được tiết lộ
```

### 23.1. Những thứ OpenAPI chưa tự bảo đảm

Schema không tự thực thi **chuyển trạng thái hợp lệ, quyền xem operation, retention, locking/fencing, webhook signature, idempotency, atomic outbox hoặc SLO**. Cần tài liệu hành vi bổ sung và contract/integration tests. Nếu dùng `status` enum trong code generation, consumer cần kế hoạch tương thích với các state mới.

### 23.2. Không suy semantics từ kiểu HTTP duy nhất

`status:"failed"` trong body GET là một **kết quả nghiệp vụ**. `HTTP 500` khi GET monitor là **lỗi của request GET**. OpenAPI cần thể hiện hai kênh thông tin khác nhau; nếu không, SDK có thể ném exception khi job failed dù GET thành công, hoặc ngược lại.

## 24. Pseudo-code phía server: chuyển trạng thái có điều kiện

Ví dụ TypeScript bên dưới chỉ mô tả những điểm bảo vệ. Các helper cần hiện thực tại storage/queue thích hợp; **không phải code production copy-paste**.

```typescript
type OperationStatus =
  | "queued"
  | "running"
  | "cancellation_requested"
  | "succeeded"
  | "failed"
  | "cancelled";

async function createExport(request: CreateExport, auth: AuthContext) {
  validateExportRequest(request);
  requirePermission(auth, "reports:export");

  const fingerprint = stableRequestFingerprint(request);
  const scope = { tenantId: auth.tenantId, type: "orders_export" };

  return db.transaction(async (tx) => {
    const existing = await tx.findOperationByIdempotencyKey(
      scope, request.idempotencyKey
    );
    if (existing) {
      if (existing.fingerprint !== fingerprint) {
        throw conflict("IDEMPOTENCY_KEY_REUSED");
      }
      return existing.operation;
    }

    // Atomic unique constraint trên scope+key phải chặn concurrent inserts.
    const op = await tx.insertOperation({
      tenantId: auth.tenantId,
      kind: "orders_export",
      status: "queued",
      statusVersion: 1,
      fingerprint
    });
    await tx.insertUniqueIdempotencyKey(
      scope, request.idempotencyKey, op.id, fingerprint
    );
    await tx.insertOutbox("TaskRequested", { operationId: op.id });
    return op;
  });
}

async function workerMarkSucceeded(opId: string, lease: Lease, result: Result) {
  return db.transaction(async (tx) => {
    const rowCount = await tx.compareAndSetStatus({
      operationId: opId,
      expectedStatus: "running",
      expectedLeaseToken: lease.fencingToken,
      nextStatus: "succeeded",
      resultRef: result.id
    });
    if (rowCount !== 1) {
      throw conflict("STALE_WORKER_OR_STATUS");
    }
    await tx.insertOutbox("OperationSucceeded", { operationId: opId });
  });
}

async function requestCancellation(opId: string, auth: AuthContext) {
  requirePermission(auth, "operations:cancel");
  return db.transaction(async (tx) => {
    const operation = await tx.findOwnedOperationForUpdate(
      opId, auth.tenantId, auth.userId
    );
    if (!operation) throw notFound();
    if (operation.status === "cancelled") return operation;
    if (["succeeded", "failed"].includes(operation.status)) {
      throw conflict("OPERATION_NOT_CANCELLABLE");
    }
    if (operation.status === "cancellation_requested") return operation;
    const updated = await tx.changeStatusWithVersion(
      operation, "cancellation_requested"
    );
    await tx.insertOutbox("CancellationRequested", {
      operationId: opId
    });
    return updated;
  });
}
```

### 24.1. Những race mà pseudo-code chưa tự giải quyết

- Hai requests cùng key có thể cùng thấy `existing=null`: **unique constraint** và logic bắt conflict rồi fetch operation cũ là bắt buộc.
- `workerMarkSucceeded` chỉ an toàn nếu result thực sự đã được tạo một cách phù hợp và transition bảo vệ cùng quyền/lease. External side effect không nằm trong DB transaction vẫn cần reconciliation.
- `requestCancellation` chưa trực tiếp đánh dấu `cancelled` vì phải đợi bước ngừng/cleanup được xác nhận.
- Nếu worker commit success trước cancellation, handler phải đọc state mới và trả conflict hoặc state cuối theo contract.
- Nếu worker mất lease nhưng vẫn có thể gọi downstream, cần sender fencing/idempotency phía downstream.
- Nếu service restart trước khi phát callback, outbox vẫn phải giữ event để publisher gửi sau.

## 25. Ví dụ client: polling có deadline và xử lý trạng thái cuối

Pseudo-code JavaScript có ý định minh họa cách client xử lý **logical operation** sau `202`. Chọn một API có `links.self` hoặc `Location` đáng tin, không tự suy URL từ ID ngẫu nhiên:

```javascript
const TERMINAL = new Set(["succeeded", "failed", "cancelled"]);

function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new Error("aborted"));
    const timer = setTimeout(done, ms);
    function done() {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }
    function onAbort() {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(new Error("aborted"));
    }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function retryAfterMillis(value) {
  if (value == null) return null;
  const trimmed = value.trim();
  if (/^[0-9]+$/.test(trimmed)) {
    const seconds = Number(trimmed);
    return Number.isSafeInteger(seconds) ? seconds * 1000 : null;
  }
  // Production: dùng parser HTTP-date nghiêm ngặt, xử lý server Date/skew.
  const dateMs = Date.parse(trimmed);
  return Number.isFinite(dateMs) ? Math.max(0, dateMs - Date.now()) : null;
}

async function waitForOperation(operationUrl, token, opts = {}) {
  const deadline = Date.now() + (opts.budgetMs ?? 90_000);
  const maxPolls = opts.maxPolls ?? 30;
  const signal = opts.signal;

  // Đảm bảo URL nằm trên API origin đã tin, không gửi token tới host khác.
  const url = new URL(operationUrl, opts.apiBase);
  const trustedOrigin = new URL(opts.apiBase).origin;
  if (url.protocol !== "https:" || url.origin !== trustedOrigin) {
    throw new Error("Untrusted operation URL");
  }

  let lastVersion = -1;
  for (let poll = 0; poll < maxPolls; poll++) {
    if (signal?.aborted) throw new Error("aborted");
    if (Date.now() >= deadline) throw new Error("polling budget expired");

    // Mỗi request production cần per-attempt timeout; omitted for brevity.
    const res = await fetch(url, {
      method: "GET",
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      },
      signal,
      redirect: "error"
    });

    if (res.status === 429 || res.status === 503) {
      const hint = retryAfterMillis(res.headers.get("Retry-After"));
      const backoff = Math.floor(Math.random() * Math.min(8000, 500 * 2 ** poll));
      const delay = Math.max(hint ?? 0, backoff);
      if (Date.now() + delay >= deadline) break;
      await sleep(delay, signal);
      continue;
    }

    if (!res.ok) throw new Error("Monitor HTTP error: " + res.status);
    const op = await res.json();
    if (typeof op.id !== "string" || typeof op.status !== "string") {
      throw new Error("Invalid operation representation");
    }

    if (Number.isInteger(op.statusVersion) &&
        op.statusVersion < lastVersion) {
      // Không quay ngược state nếu đọc qua replica/cache stale.
      continue;
    }
    if (Number.isInteger(op.statusVersion)) lastVersion = op.statusVersion;

    if (TERMINAL.has(op.status)) return op;
    if (!["queued", "running", "cancellation_requested"].includes(op.status)) {
      throw new Error("Unknown operation state: " + op.status);
    }

    const backoff = Math.floor(Math.random() * Math.min(8000, 500 * 2 ** poll));
    const delay = Math.max(500, backoff);
    if (Date.now() + delay >= deadline) break;
    await sleep(delay, signal);
  }
  throw new Error("Operation status remains unknown within polling budget");
}
```

### 25.1. Điều kiện an toàn không được bỏ qua

- `opts.apiBase` phải được truyền và là origin HTTPS tin cậy; không forward bearer token đến URI khác domain do server/client dữ liệu không đáng tin.
- `fetch` không có deadline riêng trong ví dụ; production cần kết hợp per-attempt timeout, tổng deadline và abort, đồng thời xử lý lỗi mạng với backoff.
- Khi deadline polling hết, **chỉ là client ngừng quan sát**; không tự kết luận operation `failed` hay `cancelled`.
- Sau khi nhận `failed`, lấy `error.code` theo contract để quyết định có tạo **operation mới** hay không; không retry vô hạn.
- Đối với `cancelled`, hiển thị đúng sự kiện hủy và kiểm tra partial effects theo business contract.
- Không xây URI kết quả bằng cách ghép `operationId`; dùng links hợp lệ và kiểm tra quyền.
- Thực tế nên có shared scheduler để nhiều tabs/instances không cùng poll liên tục và vượt quota.

## 26. Quan sát trạng thái và SLO vận hành

Chỉ đếm tỷ lệ `HTTP 202` không nói được bao nhiêu công việc **thực sự thành công**. Cần quan sát toàn vòng đời.

| Chỉ số | Câu hỏi vận hành |
| --- | --- |
| Accepted operations | Có bao nhiêu logical operations được tiếp nhận bền vững? |
| Queue wait time | Từ `createdAt` đến `startedAt` là bao lâu? P95/P99? |
| Processing duration | Thời gian chạy của attempt và tổng operation? |
| Terminal success/failure/cancel rate | Bao nhiêu operation đạt postconditions, thất bại hay được hủy? |
| Age of non-terminal operations | Có operation queued/running/cancellation_requested quá hạn? |
| Retry attempts | Bao nhiêu attempts trên một operation, loại lỗi chủ đạo? |
| Lease/heartbeat expiry | Worker bị treo hay network partition? |
| Cancellation latency | Từ yêu cầu hủy đến cancellation_effective là bao lâu? |
| Idempotency replay rate | Client gửi lặp vì timeout hoặc gọi sai? |
| Outbox age & webhook delivery lag | Callback đến consumer chậm bao lâu sau commit? |
| Duplicate/out-of-order events | Consumer có cần cải thiện dedup/ordering? |
| Result retention expiry | Bao nhiêu client phát hiện file hết hạn trước khi tải? |
| Authorization denials | Có dò operation IDs của tenants khác không? |

### 26.1. Tách SLO HTTP khỏi SLO nghiệp vụ

- **HTTP admission SLO:** `POST` trả `202` nhanh trong điều kiện hoạt động bình thường.
- **Queueing SLO:** phần lớn jobs được start trong thời gian mục tiêu.
- **Completion SLO:** tỷ lệ operations kết thúc đúng postconditions trong một thời hạn được công bố.
- **Webhook delivery SLO:** mức độ và độ trễ giao event đến callback đã đăng ký.

Một API có 99,99% requests `POST` thành công nhưng 30% jobs mắc kẹt `queued` **không phải dịch vụ bất đồng bộ khỏe mạnh**.

### 26.2. Không biến telemetry thành kênh lộ dữ liệu

Không log raw access tokens, địa chỉ, filename nhạy cảm, query dữ liệu cá nhân hoặc payload đầy đủ. Dùng `operationId`/correlation ID đã được quản trị quyền; tránh user IDs/emails trong metric labels cardinality cao. Audit có thể cần actor, thời điểm, trạng thái và quyết định hủy ở hệ thống được kiểm soát riêng.

## 27. Case study: xuất báo cáo thành công dù webhook đến sau yêu cầu hủy

### 27.1. Bối cảnh

Một đối tác tạo report export `OP-88`, nhận `202` và lưu `operationId`. Worker bắt đầu truy vấn dữ liệu. User gửi hủy gần lúc worker hoàn tất upload.

```text
09:00:00 POST report export → 202, OP-88 queued
09:00:03 Worker claim → running, version 2
09:02:00 Worker upload xong file tạm
09:02:01 User POST cancellation
09:02:02 Worker commit report result + succeeded, version 3
09:02:03 Cancellation handler đọc version 3, không thể hủy
09:02:05 Provider gửi operation.succeeded webhook
09:02:07 Consumer nhận webhook và cập nhật UI
```

Nếu cancellation handler cập nhật `cancelled` dựa trên thông tin `running` đã đọc lúc 09:02:01, không có compare-and-swap, hệ thống có thể hiển thị cancelled sau khi result đã commit. Nếu webhook `succeeded` tới chậm hơn callback `cancel_requested`, consumer cũng có thể lùi UI về state cũ.

### 27.2. Thiết kế bảo vệ

1. Mỗi operation có `statusVersion` và terminal transitions được thực thi atomically.
2. Worker chỉ commit `succeeded` khi result thực sự bền vững, cùng result reference.
3. Cancellation handler đọc state tại commit; nếu đã terminal thành công thì phản hồi không thể hủy theo contract.
4. Nếu hủy được yêu cầu trước commit và worker còn ở checkpoint có thể dừng, dùng `cancellation_requested` rồi commit `cancelled` sau cleanup; không trả cancelled sớm.
5. Cả completion và cancellation transition đều có outbox events sau commit; webhooks có event ID/version.
6. Consumer dedup callbacks và không áp version nhỏ hơn; `GET /operations/{id}` là nguồn trạng thái có thẩm quyền để đối soát.
7. Đối tác không tạo report export thứ hai chỉ vì callback đến muộn; polling hoặc tải result bằng URI được cấp quyền.

### 27.3. Kết quả kỳ vọng

Ở một lịch thực thi, **success thắng race**: operation `succeeded`, cancellation bị từ chối. Ở lịch khác, **cancellation thắng trước khi side effect commit**, worker ngừng và operation `cancelled`. Cả hai kết quả có thể hợp lệ nếu đúng hợp đồng và không ghi hai terminal statuses mâu thuẫn.

### 27.4. Biến thể: tác vụ hoàn tiền

Nếu operation là refund, việc “hủy nhanh” có thể không khả thi khi provider đã settlement. Cần phân biệt task orchestration với trạng thái refund nghiệp vụ; có thể phải tạo **compensating business operation** riêng thay vì gắn `cancelled` vào một giao dịch đã có hiệu lực.

## 28. Ma trận kiểm thử hợp đồng và tính nhất quán

| Trường hợp | Điều kiện | Kết quả cần kiểm |
| --- | --- | --- |
| Tạo operation | Payload hợp lệ, auth đủ | `202` + monitor URI, job persisted bền vững. |
| Tạo cùng idempotency key | Retry cùng payload/scope | Chỉ một logical operation, trỏ cùng ID. |
| Key khác payload | Hai POST cùng key, body khác | Từ chối conflict, không nhận thành request cũ. |
| Tạo concurrent cùng key | Hai POST cùng lúc | Unique constraint/transaction không tạo hai jobs. |
| Queue lỗi trước commit | Broker/storage unavailable | Không trả accepted giả; xử lý 429/503 theo nguồn. |
| Queue delivery trùng | TaskRequested được giao 2 lần | Không nhân đôi business effects. |
| Worker crash | Sau claim, trước commit | Reclaim theo lease, operation recover được. |
| Stale worker | Lease hết, worker cũ cố commit | Fencing/version chặn update stale. |
| Retryable attempt error | Có attempt budget | Operation chưa thành `failed` terminal quá sớm. |
| Permanent error | Hết attempts hoặc lỗi bất khả phục hồi | `failed` terminal với code an toàn. |
| Success postcondition | Worker báo xong | Result thật sự có thể truy cập/được commit theo contract. |
| Polling sau success | GET operation terminal | `200` + `succeeded`, không hiểu là POST vừa thành công. |
| Polling after failure | GET operation `failed` | `200` + `error`, không trả `500` thay business status. |
| Cancel trước worker claim | `queued` | `cancelled` theo transaction; worker không chạy nữa. |
| Cancel đang chạy | `running` | `cancellation_requested` rồi terminal theo kết quả thật. |
| Cancel và success cạnh tranh | Hai transitions gần đồng thời | Một terminal outcome theo version/lock, không mâu thuẫn. |
| Cancel terminal | `succeeded` hoặc `cancelled` | Response theo contract; không giả hủy thành công. |
| Webhook duplicate | Cùng `eventId` giao hai lần | Một business effect ở receiver. |
| Webhook out-of-order | Version 7 rồi version 4 | UI/projection không lùi state. |
| Webhook signature lỗi | HMAC/timestamp không hợp lệ | Từ chối, không ghi state. |
| Webhook ACK mất | Receiver xử lý rồi provider retry | Dedup an toàn, không tạo effect thứ hai. |
| Cross-tenant monitor | User B lấy `OP` của tenant A | Không lộ status/result; `403`/`404` theo policy. |
| Conditional GET | ETag không đổi, caller đủ quyền | `304` hợp lệ; không tiết lộ tài nguyên ngoài quyền. |
| Rate-limit polling | Nhiều clients poll dày | `429`/`Retry-After`, client backoff có budget. |
| Result expired | File hết TTL nhưng monitor còn | Status không bị biến thành failed; link/error hợp đồng đúng. |
| Monitor expired | GET sau retention | `404`/`410` theo policy, không suy quyền. |
| Restart/rollback | Tắt service giữa commit và callback | Outbox phục hồi delivery và monitor vẫn đúng. |

### 28.1. Kết hợp unit, integration, concurrency và fault injection

Một unit test handler trả `202` là chưa đủ. Cần kiểm tra state storage thật, concurrent compare-and-swap, transaction/outbox, message redelivery, authorization, gateway timeout, callback handling và expiry. Các lỗi quan trọng thường xảy ra **giữa hai dòng code hoặc giữa hai dịch vụ**, không xuất hiện khi chạy test tuần tự.

## 29. Bài tập vận dụng

**Bài 1 — HTTP vs business status.** Vì sao `POST` trả `202 Accepted` không chứng minh file đã tạo xong? Consumer cần làm gì tiếp?

**Bài 2 — Job resource.** API trả `201 Created` cùng `{"status":"queued"}`. Có mâu thuẫn không? Resource nào đã được tạo?

**Bài 3 — Terminal state.** Theo contract năm trạng thái, những trạng thái nào terminal? Vì sao `failed` thường không nên tự quay về `running`?

**Bài 4 — Retryable attempt.** Worker lỗi mạng lần 1 nhưng còn budget retry. Operation nên là `failed` cuối hay `queued/running` kèm attempt metadata?

**Bài 5 — Polling.** Client nhận `GET /operations/OP-1` với `HTTP 200` và `status:"failed"`. `200` có đồng nghĩa export thành công không?

**Bài 6 — Cancellation.** User bấm hủy, API trả `202` + `cancellation_requested`. Có nên hiển thị “Đã hủy thành công” ngay không?

**Bài 7 — Race.** Worker chuẩn bị commit `succeeded` thì cancellation handler dựa vào status cũ để ghi `cancelled`. Cần cơ chế gì?

**Bài 8 — Non-cancellable phase.** Refund đã settlement, user gửi cancel. Vì sao không thể chỉ đổi operation status sang `cancelled`?

**Bài 9 — Timeout sau POST.** Client tạo job, server commit operation nhưng response bị mất. Client nên retry với key mới hay cùng idempotency key?

**Bài 10 — Queue crash.** Server lưu `queued` rồi crash trước khi publish message, không có outbox. Vì sao đây là lỗi reliability?

**Bài 11 — Webhook trễ.** Consumer đã đọc `succeeded(version=7)` qua GET, sau đó nhận `running(version=4)`. Có nên cập nhật UI thành running?

**Bài 12 — Webhook duplicate.** Provider gửi cùng `eventId` hai lần vì mất ACK. Receiver cần làm gì trước khi thực hiện business effect?

**Bài 13 — GET 304.** Client nhận `304 Not Modified` khi poll. Có được coi là task đã thành công không? Dữ liệu status lấy ở đâu?

**Bài 14 — Expiry.** Operation monitor vẫn `succeeded` nhưng file download hết TTL. Có nên đổi monitor sang `failed` không?

**Bài 15 — Cross-tenant.** Caller có operation ID của tenant khác, token hợp lệ nhưng không có quyền. Tên ID khó đoán có đủ bảo vệ không?

**Bài 16 — Progress.** Job báo `percent=95` rồi phải chạy lại một phần do lỗi. Có được giảm percent xuống 70 không? Cần ghi semantics gì?

**Bài 17 — Failure và partial effects.** Batch gửi 100 email; 40 emails đã gửi thì worker lỗi terminal. Có được nói “không có email nào được gửi vì status failed” không?

**Bài 18 — 202 và webhook.** Provider giao webhook `operation.succeeded` sau 5 phút nhưng client đã ngừng poll từ phút thứ 2. Operation có tự chuyển `cancelled` không? Vì sao?

<details>
<summary>Gợi ý đáp án</summary>

1. `202` chỉ cam kết request được chấp nhận để xử lý, chưa hoàn tất. Client lưu operation ID, GET monitor hoặc nhận webhook rồi xác minh terminal status và result.
2. Không mâu thuẫn: `201` xác nhận **job resource** đã được tạo; công việc mà job biểu diễn vẫn `queued`.
3. `succeeded`, `failed`, `cancelled`. Nếu failed là terminal mà sau đó trở lại running, client cũ có thể đã ngừng poll và báo trạng thái sai.
4. Giữ non-terminal (`queued` với `retry_wait` hoặc `running` theo contract), tăng attempt counter, không đánh dấu terminal chỉ vì attempt lỗi.
5. Không. `200` là GET monitor thành công; body nói operation kết thúc thất bại.
6. Không. Chỉ báo “Đã tiếp nhận yêu cầu hủy” hoặc “Đang hủy” cho đến khi monitor thật sự `cancelled`.
7. Atomic compare-and-swap/version/lock tại nguồn có thẩm quyền, cùng cơ chế fencing worker. Không cho hai terminal commits mâu thuẫn.
8. External effect đã có hiệu lực, không tự bị đảo bởi việc đổi chuỗi status. Cần workflow refund/adjustment mới hoặc trả conflict theo chính sách.
9. Cùng key và cùng payload trong TTL theo contract để nhận lại cùng logical operation; tạo key mới có thể nhân đôi tác động.
10. Operation queued có thể kẹt mãi, consumer không nhận được kết quả. Transactional outbox và publisher recovery giúp lưu ý định publish cùng operation.
11. Không. Version 4 cũ hơn 7; giữ trạng thái mới và có thể GET monitor để đối soát.
12. Verify signature/timestamp, deduplicate theo event ID trong scope sender và ghi business effect atomically với inbox marker.
13. Không. `304` là validator cho cached representation; client dùng lại status đã lưu (nếu caching được phép), không suy task success từ HTTP status.
14. Không cần. Job đã hoàn tất; result có lifecycle/retention riêng. API có thể báo resource download expired hoặc trả `410`/`404` phù hợp.
15. Không. ID không phải quyền; kiểm tra tenant/actor/object-level permission trên mọi GET/cancel/result.
16. Tùy contract. Nếu percent mô tả work estimate có thể giảm, phải nói rõ; tránh UI giả định monotonic. Có thể công bố completedUnits/totalUnits, milestones hoặc tiến độ “ước tính”.
17. Không. `failed` không tự rollback side effects; hợp đồng phải công bố per-item result/partial effects và cách bù/đối soát.
18. Không. Ngừng poll chỉ là ngừng quan sát; operation tiếp tục độc lập. Webhook delivery có trạng thái riêng và không quyết định operation terminal.

</details>

## 30. Checklist khi công bố vòng đời operation

1. **Mục tiêu:** operation làm gì và “thành công” có nghĩa chính xác là postcondition nào?
2. **Resources:** HTTP request, operation monitor và business result có được tách rõ?
3. **Admission:** `202`/`201` chỉ được phát khi đã đạt cam kết tiếp nhận/tạo resource, không nhận job giả?
4. **State enum:** queued/running/succeeded/failed/cancelled và optional states có schema và ý nghĩa rõ?
5. **Transitions:** mọi cạnh hợp lệ, terminal states và forbidden transitions đã được công bố?
6. **Concurrency:** completion/cancellation/lease có CAS, version/fencing và transaction bảo vệ?
7. **Attempts:** retry internal khác operation failure; deadline/budget và backoff đã rõ?
8. **Idempotency:** cùng key/payload/scope tạo một logical operation; TTL/fingerprint/conflict handling được mô tả?
9. **Durability:** operation state/outbox được commit đủ bền, có crash recovery?
10. **Monitor:** GET URI, representation, timestamps, progress, result, errors và statusVersion có rõ?
11. **Polling:** interval, `Retry-After`/429/503, ETag/304, cache/privacy và client deadline có hợp lý?
12. **Webhook:** event schema, signature, timestamp/replay, at-least-once delivery, dedup và ordering?
13. **Cancellation:** request khác với effect; checkpoint/cleanup/compensation, non-cancellable phase và response conflicts?
14. **Result:** kết quả có thể truy cập đúng quyền, biết thời điểm commit/expiry, không giả thành công nếu chưa durable?
15. **Consistency:** terminal monitor, business state và webhook delivery có authority và reconciliation?
16. **Errors:** HTTP errors của request khác lỗi nghiệp vụ trong monitor; Problem Details không làm lộ thông tin?
17. **Authorization:** owner/tenant/scope được áp khi create, GET, cancel, download và webhook?
18. **Retention:** monitor, idempotency record, file, audit và webhook có TTL được công bố?
19. **Backward compatibility:** thêm state/đổi semantics failure/cancel/progress có migration cho consumer?
20. **Testing:** concurrent races, crashes, retries, duplicates/out-of-order, expiry và multi-tenant isolation được kiểm end-to-end?
21. **Observability:** tách SLO admission, queue wait, completion, cancellation và callback delivery?
22. **Tài liệu cho caller:** có hướng dẫn dừng polling, xử lý unknown state, mất response, lấy kết quả và khi nào không nên retry?

## 31. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `202 Accepted`, `201 Created`, `200 OK`, `204 No Content`, `409 Conflict`, `412 Precondition Failed`, `ETag` và conditional requests.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache directives, validators và revalidation.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): phản hồi lỗi có cấu trúc, định danh problem type và extensions.
- [RFC 7240 — Prefer Header for HTTP](https://www.rfc-editor.org/rfc/rfc7240): cách client bày tỏ preference như `respond-async` khi API có hỗ trợ; **không bắt buộc mọi API phải hỗ trợ bất đồng bộ qua header này**.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): quan hệ giữa các tài nguyên/links trong HTTP khi API sử dụng Link header.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả operation, response schemas, status transitions ở mức tài liệu.
- [CloudEvents Specification](https://github.com/cloudevents/spec): một format chuẩn hóa metadata events có thể được chọn cho webhook/event delivery; **không phải mọi webhook đều dùng CloudEvents**.
- [OWASP API Security Top 10 — 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization, unrestricted resource consumption và rủi ro của integrations.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): đọc mở rộng về message delivery, consistency, concurrency và fault tolerance.

**Điểm ghi nhớ:** **`queued`** nghĩa tác vụ được tiếp nhận nhưng chưa thực thi chính; **`running`** nghĩa đang xử lý hoặc thuộc workflow chưa hoàn tất; **`succeeded`** nghĩa postconditions của tác vụ đã được thỏa; **`failed`** là kết quả lỗi cuối, khác một attempt cần retry; **`cancelled`** nghĩa hủy đã có hiệu lực theo phạm vi cam kết, khác việc vừa nhận yêu cầu hủy. **HTTP `202` chỉ xác nhận chấp nhận xử lý, không hứa thành công cuối.** Để xây API bất đồng bộ đáng tin cậy, cần kết hợp state machine, operation monitor, idempotency, kiểm soát đồng thời, retry/cancel có giới hạn, webhook có xác minh và một nguồn trạng thái có thẩm quyền để client đối soát.
