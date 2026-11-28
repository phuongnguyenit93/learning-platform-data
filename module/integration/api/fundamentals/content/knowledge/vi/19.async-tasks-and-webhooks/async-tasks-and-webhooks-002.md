# Thiết kế tiếp nhận tác vụ với 202 và tài nguyên theo dõi tiến độ

Một hệ thống báo cáo cần xuất lịch sử đơn hàng của một tenant trong 12 tháng, gồm hàng triệu bản ghi. Nếu `POST /v1/report-exports` giữ kết nối HTTP trong vài phút để chờ kết xuất xong, client dễ bị timeout, gateway có thể đóng kết nối và người dùng không biết báo cáo đã được tạo hay chưa. Nếu client gửi lại một `POST` mới, hệ thống còn có nguy cơ khởi tạo **hai công việc xuất báo cáo tốn tài nguyên**.

Một thiết kế phù hợp là **tiếp nhận yêu cầu nhanh**, trả `202 Accepted` cùng **tài nguyên theo dõi tác vụ**, xử lý nền và cho client kiểm tra tiến độ hoặc kết quả sau. Tuy nhiên, chỉ trả `202` không giải quyết được tính tin cậy: **đã nhận** khác **đã hoàn thành**; mất response vẫn có thể tạo trùng job; trạng thái tiến độ có thể bị đọc nhầm giữa các tenant; worker có thể thất bại hoặc xử lý lại một message.

Bài thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module **INTEGRATION_API_FUNDAMENTALS**. Module hướng đến thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, HTTP và dữ liệu trao đổi đến lỗi, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Trọng tâm của bài là **hợp đồng giữa một lời gọi khởi tạo công việc và toàn bộ vòng đời theo dõi nó**, không chỉ cú pháp status code.

Ví dụ xuyên suốt là xuất báo cáo bằng `POST /v1/report-exports` và kiểm tra `GET /v1/operations/{operationId}`. Tất cả hostname, ID, TTL, hạn mức, trạng thái và error code trong bài là **quy ước API minh họa**, không phải quy tắc được HTTP tự động triển khai.

## 1. Khi nào nên dùng mô hình bất đồng bộ?

Không phải endpoint nào cũng cần job nền. Một API đồng bộ thuận tiện khi kết quả được tạo nhanh, việc xử lý có deadline rõ và client thực sự cần kết quả ngay. Mô hình bất đồng bộ phù hợp hơn khi:

- Tác vụ **vượt thời gian chờ thực tế** của client, proxy hoặc load balancer.
- Cần quét khối lượng dữ liệu lớn, dựng PDF/video, nhập file hoặc thực hiện nhiều bước ngoài hệ thống.
- Hệ thống cần **đưa yêu cầu vào hàng đợi** để giới hạn tài nguyên hay ưu tiên công việc.
- Có lỗi tạm thời phải retry ở worker theo **chính sách dài hơn một HTTP request**.
- User có thể rời màn hình, thiết bị mất mạng, nhưng kết quả vẫn cần được lưu và tra cứu.
- Cần audit tiến trình, trạng thái cuối cùng, thất bại từng bước và khả năng hủy.

Ví dụ:

| Nghiệp vụ | Đồng bộ thường phù hợp | Bất đồng bộ thường phù hợp |
| --- | --- | --- |
| Đọc chi tiết một đơn | Truy vấn nhanh, response nhỏ | Trừ khi phụ thuộc lâu hoặc cần tổng hợp rất lớn |
| Xuất báo cáo một năm | Chỉ khi dữ liệu rất nhỏ, tính xong trong deadline | Job export, lưu file và trả URL kết quả |
| Nhập hàng trăm nghìn dòng CSV | Kiểm tra cấu trúc request ban đầu | Parse, validate từng dòng và ghi dữ liệu ở worker |
| Gửi một email | Có thể nhận yêu cầu nhanh nhưng delivery ngoài hệ thống vẫn bất đồng bộ | Trả job/notification status nếu caller cần theo dõi |
| Xử lý ảnh/video | Ảnh nhỏ và pipeline đơn giản có thể đồng bộ | Render/encode dài, tốn CPU/GPU |
| Tạo một payment charge | Chỉ khi provider và nghiệp vụ hỗ trợ kết quả trong deadline | Có thể dùng operation status nếu outcome phụ thuộc bên ngoài; **cần idempotency và đối soát đặc biệt** |

**Không dùng `202` chỉ vì muốn API phản hồi nhanh.** Nếu sau khi trả `202` server có thể làm mất công việc mà không có dấu vết, client sẽ bị đánh lừa rằng yêu cầu đã được tiếp nhận bền vững. Cần định nghĩa chính xác **accepted nghĩa là gì trong hệ thống này**.

### 1.1. Hợp đồng gồm ít nhất hai loại tài nguyên

Trong ví dụ xuất báo cáo:

1. **Operation resource:** `/v1/operations/op_5001` — mô tả *quá trình thực hiện*, trạng thái, tiến độ, lỗi và liên kết kết quả.
2. **Result resource:** `/v1/reports/rpt_1042` — tài nguyên nghiệp vụ được sinh ra sau khi thành công, có chính sách quyền và thời hạn riêng.

Hai tài nguyên **không có cùng lifecycle**. Operation có thể bị xóa sau một thời gian giữ trạng thái; report có thể còn được phép tải xuống lâu hơn, hoặc ngược lại. Không nên dùng duy nhất một boolean `done` để biểu diễn mọi việc.

## 2. Ý nghĩa chính xác của `202 Accepted`

Trong HTTP, `202 Accepted` cho biết request **đã được chấp nhận để xử lý**, nhưng xử lý **chưa nhất thiết hoàn tất** và thậm chí **có thể không được thực hiện thành công**. Đây là một phản hồi *noncommittal*: response `202` của request ban đầu **không tự chuyển thành `200` hay `500`** sau khi worker kết thúc.

Phân biệt:

| HTTP response | Điều caller có thể kết luận | Điều chưa được bảo đảm |
| --- | --- | --- |
| `200 OK` | Request HTTP hiện tại thành công theo semantics endpoint | Không mặc định có một job nền hoặc kết quả mới |
| `201 Created` | Tài nguyên mới đã được tạo theo semantics response | Không đồng nghĩa một job chạy dài đã hoàn tất nếu chỉ có operation shell |
| **`202 Accepted`** | Yêu cầu **đã được nhận để xử lý theo hợp đồng** | Tác vụ chắc chắn thành công, hoàn thành ngay hoặc đã có report |
| `204 No Content` | Request hiện tại thành công nhưng không có response body | Không tự có status URL để poll |
| `303 See Other` | Client được hướng đến URI khác bằng `Location` theo semantics HTTP | Không tự là response bắt buộc sau mọi job bất đồng bộ |

**`202` không bắt buộc phải có `Location` hoặc một schema JSON cụ thể theo HTTP.** Tuy nhiên, một API hữu ích nên công bố **cách theo dõi trạng thái**, bằng link trong body, `Location` trỏ tới operation hoặc cả hai. Đây là **thiết kế hợp đồng ứng dụng**, không phải một payload do HTTP áp đặt.

### 2.1. “Đã nhận” không đồng nghĩa “đã đưa vào RAM”

Một điểm dễ lỗi:

```text
API nhận request
  -> đưa job vào queue trong bộ nhớ của process
  -> trả 202
  -> process chết trước khi worker nhìn thấy job
```

Client đã được báo “accepted” nhưng công việc biến mất. Một hợp đồng đáng tin nên coi acceptance thành công **chỉ sau khi đã ghi bền ý định xử lý** vào database/outbox hoặc broker có cơ chế xác nhận lưu bền phù hợp.

Không phải mọi API đều phải dùng cùng một loại queue. Nhưng **điểm commit của acceptance** và khả năng khôi phục sau crash phải có định nghĩa và kiểm thử.

### 2.2. Validation đồng bộ vẫn quan trọng

Trước khi trả `202`, nên thực hiện các kiểm tra **có thể quyết định ngay và đủ tin cậy**:

- Authentication và authorization cho việc **tạo export** ở tenant tương ứng.
- JSON syntax, required fields, enum, khoảng ngày và giới hạn kích thước.
- Quota tạo job, số job đồng thời, giới hạn số report trong kỳ.
- Cú pháp và namespace của `Idempotency-Key` khi endpoint yêu cầu.

Nếu request bị từ chối ngay, trả **`400`/`401`/`403`/`409`/`422`/`429`** phù hợp, **không trả `202` rồi tạo job thất bại ngay chỉ vì validation cơ bản thiếu**.

Những điều không thể biết trước khi xử lý — ví dụ file nguồn thực tế hỏng ở hàng thứ 45.000 hoặc dependency mất kết nối giữa job — sẽ được báo trong **trạng thái cuối của operation**.

## 3. Hợp đồng khởi tạo một tác vụ dài

Ví dụ consumer muốn xuất báo cáo đơn hàng tháng 11/2026 theo UTC:

```http
POST /v1/report-exports HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8

{
  "reportType": "orders",
  "format": "csv",
  "period": {
    "from": "2026-11-01T00:00:00Z",
    "toExclusive": "2026-12-01T00:00:00Z"
  }
}
```

Provider nhận yêu cầu, xác thực caller, kiểm tra giới hạn, lưu operation và ý định enqueue một cách bền vững, sau đó trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_5001
Content-Type: application/json
Cache-Control: private, no-store
Retry-After: 3

{
  "operationId": "op_5001",
  "status": "queued",
  "submittedAt": "2026-11-27T10:00:00Z",
  "statusUrl": "/v1/operations/op_5001",
  "result": null
}
```

Ở đây:

- `Location` trỏ tới **operation status resource**, không phải file CSV chưa tồn tại.
- `operationId` là ID do provider cấp, ổn định xuyên suốt vòng đời.
- `status=queued` cho biết công việc đang chờ thực hiện, **chưa thành công**.
- `statusUrl` cho consumer biết nơi gọi `GET`; hợp đồng dùng cùng URI như `Location`.
- `Retry-After: 3` được dùng như **gợi ý polling của API minh họa**. Nó không biến `202` thành một chuẩn HTTP tự động quy định thời gian poll mọi API.
- `Cache-Control: private, no-store` tránh lưu response nhạy cảm trong cache theo profile ví dụ.

Nếu chọn URI tương đối, tài liệu phải quy định cách resolve trên API base URL và có thể dùng URL tuyệt đối khi phù hợp. Không để consumer đoán operation ID từ request body hoặc tự nối đường dẫn chưa được công bố.

### 3.1. Một số quyết định phải viết thành contract

| Quyết định | Lựa chọn của ví dụ | Tại sao quan trọng |
| --- | --- | --- |
| Endpoint khởi tạo | `POST /v1/report-exports` | Tạo **yêu cầu export mới**, không sửa một report cũ |
| Response khi accept | `202 Accepted` | Chưa có kết quả cuối |
| Điểm tiếp nhận bền | Operation record + ý định enqueue đã commit | Không mất job sau response |
| Status resource | `GET /v1/operations/{id}` | Tra kết quả sau khi HTTP request đầu kết thúc |
| Operation ID | Opaque, không chứa dữ liệu cá nhân | Không dùng ID làm bằng chứng quyền |
| Retry tạo job | `Idempotency-Key` bắt buộc | Không enqueue hai job do response đầu mất |
| Polling | Khoảng chờ gợi ý, backoff và deadline client | Không gây storm khi nhiều job được tạo |
| Thành công | `status=succeeded` + result URL | Phân biệt operation và report |
| Thất bại | `status=failed` + error có cấu trúc | Client xử lý theo code ổn định |
| Retention trạng thái | Ví dụ bảy ngày sau terminal state | Client biết phải tra trong bao lâu |

Không phải API nào cũng cần endpoint tạo export riêng: một số dùng `POST /v1/operations` với loại tác vụ, nhưng **type và quyền phải có allowlist**; tránh một “run arbitrary command” công khai và không kiểm soát.

## 4. Vòng đời operation: từ queued đến kết quả cuối

Một mô hình trạng thái đơn giản:

```text
queued -> running -> succeeded
                 -> failed
queued/running -> cancel_requested -> cancelled
                                     -> succeeded hoặc failed nếu quá muộn để hủy
```

Đây là **state machine của API ví dụ**, không phải bộ enum được HTTP chuẩn hóa.

### 4.1. Sơ đồ state machine

```mermaid
stateDiagram-v2
    [*] --> queued: Durable acceptance
    queued --> running: Worker claims job
    running --> succeeded: Result committed
    running --> failed: Terminal failure
    running --> queued: Retry scheduled / requeue
    queued --> cancel_requested: Cancel accepted
    running --> cancel_requested: Cancel requested
    cancel_requested --> cancelled: Cancellation confirmed
    cancel_requested --> succeeded: Job already completed
    cancel_requested --> failed: Job terminates in failure
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

Với việc worker có thể chạy lại, không nên biến `running -> queued` thành một lỗi nghiệp vụ mới; đây có thể chỉ là **requeue để retry**. Nếu client cần chi tiết, có thể dùng `phase=retry_wait` hoặc `nextAttemptAt`.

### 4.2. Các trạng thái có nghĩa gì?

| `status` | Ý nghĩa | Terminal? | Caller nên làm gì? |
| --- | --- | --- | --- |
| `queued` | Yêu cầu đã được nhận bền, chờ worker | Không | Poll theo chính sách, không tạo job khác |
| `running` | Worker đang thực hiện | Không | Hiển thị tiến độ nếu có, poll có giới hạn |
| `cancel_requested` | Yêu cầu hủy đã ghi nhận nhưng kết quả hủy chưa chắc chắn | Không | Tiếp tục theo dõi, không coi là đã hủy |
| `succeeded` | Kết quả đã hoàn tất/commit theo hợp đồng | **Có** | Truy cập `result` theo quyền và hạn lưu |
| `failed` | Tác vụ kết thúc thất bại, không còn retry tự động theo workflow | **Có** | Đọc `error.code`, cân nhắc tạo operation mới sau khi sửa nguyên nhân |
| `cancelled` | Tác vụ xác nhận đã hủy theo bảo đảm công bố | **Có** | Không tiếp tục chờ; kiểm tra side effect/cleanup nếu policy yêu cầu |

**Terminal** nghĩa vòng đời operation đó đã có kết quả cuối theo hợp đồng, không phải tài nguyên kết quả sẽ tồn tại vĩnh viễn. Sau thời hạn retention, operation có thể không còn truy xuất được.

### 4.3. Tránh một số trạng thái gây hiểu nhầm

- `status=accepted` có thể trùng nghĩa `queued`; nếu dùng cả hai phải phân biệt chính xác.
- `done=true` không đủ để phân biệt thành công, thất bại và hủy.
- `progress=100` không tự chứng minh job đã commit thành công; có thể còn upload, checksum, transaction hoặc publish result.
- `status=failed` không nên được đặt chỉ vì một **attempt** thất bại và worker vẫn sẽ retry.
- Một request hủy được nhận **không đồng nghĩa job đã dừng**; cần `cancel_requested` riêng nếu việc dừng không tức thời.

### 4.4. Không thay đổi kết quả terminal tùy tiện

Theo contract minh họa, `succeeded`, `failed` và `cancelled` là **terminal bất biến** cho một operation. Nếu cần xử lý lại sau khi terminal failure, tạo **operation mới** hoặc một cơ chế resume/retry được định nghĩa rõ. Không lặng lẽ chuyển `failed` thành `running` rồi khiến client đã dừng theo dõi mất kết quả mới.

Nếu nghiệp vụ cho phép “phục hồi” operation cũ, đó là **một hợp đồng state machine khác** và cần chỉ ra sự thay đổi có thể quan sát được.

## 5. Tài nguyên theo dõi tiến độ trả gì?

Client gọi:

```http
GET /v1/operations/op_5001 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Accept: application/json
```

Nếu job đang chạy:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Retry-After: 4

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "running",
  "phase": "generating_csv",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:05Z",
  "updatedAt": "2026-11-27T10:01:08Z",
  "completedAt": null,
  "progress": {
    "processedItems": 62000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 62
  },
  "result": null,
  "error": null
}
```

**Vì sao `GET` trả `200 OK` dù job đang chạy?** Vì **việc đọc tài nguyên operation** đã thành công. `200` ở đây không nói bản báo cáo đã xuất xong. Kết quả của công việc được diễn đạt trong `status`.

Một số API chọn trả `202` từ status endpoint khi job còn chạy; điều đó cũng có thể được tài liệu hóa, nhưng **profile xuyên suốt bài chọn `GET operation -> 200`** cho mọi trạng thái đọc được. Như vậy client có một schema cố định và đọc `status` để biết tiến trình.

### 5.1. Mẫu schema ổn định

| Field | Kiểu gợi ý | Ý nghĩa |
| --- | --- | --- |
| `id` | string | Opaque operation ID do server tạo |
| `type` | enum/string có danh mục | Loại tác vụ, ví dụ `orders.export` |
| `status` | enum | Trạng thái state machine công khai |
| `phase` | string nullable/optional | Bước mô tả, chẳng hạn `loading_data`, `generating_csv`, `publishing` |
| `submittedAt` | RFC 3339 instant | Thời điểm tiếp nhận bền |
| `startedAt` | RFC 3339 hoặc null | Thời điểm worker bắt đầu, có thể chưa có |
| `updatedAt` | RFC 3339 instant | Lần cập nhật snapshot operation |
| `completedAt` | RFC 3339 hoặc null | Thời điểm có terminal outcome |
| `progress` | object hoặc null | Số liệu tiến độ có đơn vị và giới hạn rõ |
| `result` | object hoặc null | Liên kết/tóm tắt kết quả, chỉ có khi thành công theo profile |
| `error` | object hoặc null | Mã lỗi và thông tin an toàn, dùng khi thất bại |
| `expiresAt` | RFC 3339 hoặc null | Thời hạn lưu status theo chính sách nếu xác định |

Không nên dùng field `message` tự do làm **nguồn duy nhất** để machine quyết định terminal state hoặc retry. Thông điệp có thể được dịch hoặc thay đổi mà không đổi code.

### 5.2. Khi tác vụ thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "succeeded",
  "phase": "completed",
  "submittedAt": "2026-11-27T10:00:00Z",
  "startedAt": "2026-11-27T10:00:05Z",
  "updatedAt": "2026-11-27T10:02:20Z",
  "completedAt": "2026-11-27T10:02:20Z",
  "progress": {
    "processedItems": 100000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 100
  },
  "result": {
    "reportId": "rpt_1042",
    "resourceUrl": "/v1/reports/rpt_1042",
    "format": "csv"
  },
  "error": null
}
```

Client sau đó **gọi resource URL kết quả**, không cố giải mã file CSV từ status response:

```http
GET /v1/reports/rpt_1042 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "rpt_1042",
  "status": "ready",
  "format": "csv",
  "downloadUrl": "/v1/reports/rpt_1042/download",
  "expiresAt": "2026-12-04T10:02:20Z"
}
```

Việc tải file qua `GET /v1/reports/rpt_1042/download` có thể có Content-Type `text/csv` và `Content-Disposition` phù hợp. Đây là **tài nguyên kết quả** riêng; mỗi lần tải cũng cần xác thực/quyền và giới hạn tài nguyên, không lấy operation ID làm mật khẩu.

### 5.3. Khi tác vụ kết thúc thất bại

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_5001",
  "type": "orders.export",
  "status": "failed",
  "updatedAt": "2026-11-27T10:01:12Z",
  "completedAt": "2026-11-27T10:01:12Z",
  "progress": null,
  "result": null,
  "error": {
    "type": "https://api.reports.example/problems/export-source-unavailable",
    "title": "Không thể hoàn tất báo cáo",
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "retryable": false
  }
}
```

`200 OK` ở đây là **thành công khi đọc status resource**; `status=failed` nói **tác vụ xuất báo cáo** đã thất bại. Không trả HTTP `500` cho `GET /operations/op_5001` chỉ vì một job đã thất bại trong quá khứ — làm thế có thể kích hoạt SDK retry lỗi HTTP vô ích.

`error` trong body là **problem-like object do profile này định nghĩa**, có `type/title/code`; nó **không tự là response `application/problem+json`** của request `GET`. Nếu chọn nhúng đầy đủ Problem Details với field `status`, phải nêu rõ field ấy phản ánh lỗi của **tác vụ nền**, không phải HTTP status của request GET trả `200`.

### 5.4. Kết quả chưa tồn tại thì không được suy đoán

Khi `status=queued` hoặc `running`, `result=null` đúng hơn là trả sẵn một `downloadUrl` trông hợp lệ nhưng chưa có nội dung. Nếu cần cấp trước URI kết quả, phải công bố response khi caller truy cập quá sớm, ví dụ `404`/`409`/`425` theo **hợp đồng cụ thể**, không để các client tự suy.

## 6. Thiết kế tiến độ có thể hiểu và kiểm chứng

Tiến độ không chỉ là một số từ 0 đến 100. Với một job xuất báo cáo, worker có thể:

1. Xác định tập đơn cần đọc.
2. Lấy dữ liệu theo nhiều batch.
3. Chuyển đổi và tạo CSV.
4. Kiểm tra tính toàn vẹn.
5. Upload file và công bố result resource.

Vì vậy **đếm số dòng đã đọc bằng 100% chưa chắc job đã hoàn tất**.

### 6.1. Chọn đơn vị tiến độ

| Cách báo | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| `processedItems / totalItems` | Tổng số item ổn định và biết được | Tổng có thể thay đổi khi dữ liệu tiếp tục phát sinh |
| `processedBytes / expectedBytes` | Upload/download có tổng byte biết trước | Nén hoặc transform có thể thay đổi kích thước |
| `phase` | Pipeline nhiều bước có ý nghĩa với người dùng | Không nói rõ phần trăm thời gian còn lại |
| `percent` | Có mô hình tiến độ được định nghĩa | Có thể chỉ là ước lượng; không phải SLA |
| `estimatedCompletionAt` | Có thống kê đủ tin cậy | Dễ biến động khi queue/dependency thay đổi |
| `null` hoặc không có `progress` | Không thể đo đáng tin | Client cần trạng thái “đang xử lý” thay vì hiển thị giả |

Một profile có thể định nghĩa:

```json
{
  "status": "running",
  "phase": "transforming",
  "progress": {
    "processedItems": 62000,
    "totalItems": 100000,
    "unit": "orders",
    "percent": 62,
    "isEstimate": true
  }
}
```

`percent` phải là giá trị hữu hạn 0–100, kiểu số và cách làm tròn được công bố. Nếu không có mẫu số đáng tin, **đừng dựng progress 50% tùy ý** chỉ để giao diện trông có chuyển động.

### 6.2. Tiến độ có cần tăng đơn điệu?

Không mặc nhiên. Nếu worker retry từ một checkpoint cũ, đổi thuật toán hoặc phát hiện thêm dữ liệu, `processedItems` có thể giảm hoặc `totalItems` tăng. Có hai chính sách:

- **Tiến độ theo snapshot cố định:** khóa tập dữ liệu/ước lượng và bảo đảm số phần trăm không giảm. Cần chi phí để duy trì snapshot.
- **Tiến độ ước lượng:** cho phép phần trăm điều chỉnh, có `isEstimate` và `updatedAt`; UI không coi 60% là SLA.

Đừng hứa “chạy từ 0 tới 100 không bao giờ lùi” nếu backend không thể giữ lời khi failover hoặc retry.

### 6.3. Phân biệt `updatedAt`, `startedAt` và `completedAt`

`updatedAt` phản ánh thời điểm cập nhật trạng thái, **không nhất thiết là heartbeat mỗi giây**. Nếu không đổi trong 20 giây, client không thể kết luận worker đã chết trừ khi hợp đồng có timeout/heartbeat SLA.

Nếu cần phát hiện stuck job, server nên có **lease/heartbeat và cơ chế recovery nội bộ**; không biến logic “client thấy timestamp cũ thì tự tạo một job khác” thành mặc định.

## 7. Polling: client kiểm tra trạng thái mà không gây thêm sự cố

Một consumer có thể định kỳ `GET /v1/operations/op_5001`. Polling hợp lý khi không có kết nối push bền, nhưng nó tạo tải nếu mỗi client hỏi quá thường xuyên.

### 7.1. Luồng client–server

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Reports API
    participant Q as Job store / Queue
    participant W as Worker
    C->>A: POST /v1/report-exports + key K
    A->>Q: Persist operation + enqueue intent
    Q-->>A: Durable acceptance confirmed
    A-->>C: 202 + Location: /v1/operations/op_5001
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=queued, Retry-After: 3
    Q->>W: Dispatch job
    W->>Q: Persist state=running and progress
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=running, progress=62%
    W->>Q: Persist result and state=succeeded
    C->>A: GET /v1/operations/op_5001
    A-->>C: 200 status=succeeded + result URL
    C->>A: GET /v1/reports/rpt_1042
    A-->>C: 200 report metadata
```

Với hàng nghìn operation, API có thể đề xuất **minimum polling interval** và giới hạn quota theo tenant/client. Một giá trị minh họa là **không poll thường hơn ba giây**, tăng lên khi job kéo dài hoặc API báo quá tải.

### 7.2. `Retry-After` và polling

Profile ví dụ sử dụng `Retry-After` trên `202` và `200` của operation resource để **gợi ý lần kiểm tra trạng thái tiếp theo**. Đây là **quy ước được ghi trong API contract**, không phải mọi `200` hoặc `202` trong HTTP đều có cùng semantics “poll sau N giây”.

Nếu server gửi `Retry-After: 5`, client theo profile này nên đợi **ít nhất năm giây** trước lần polling tiếp theo. Với HTTP-date, cần parse đúng định dạng, cân nhắc clock skew. Nếu không có hint, dùng lịch polling local có giới hạn.

### 7.3. Backoff và jitter cho polling

Lịch polling có thể tăng dần:

\[
d_k = \min(d_{\max},\ d_0 2^{k-1})
\]

Với **full jitter**, lấy ngẫu nhiên `Uniform(0, d_k)` để tránh nhiều client cùng poll một lúc. Tuy nhiên khi API áp **polling floor** hoặc `Retry-After`, random không được làm client poll **sớm hơn giới hạn**.

Ví dụ:

```text
basePoll = 2 giây
maxPoll = 30 giây
serverHint = 5 giây
randomBackoff = 3 giây
wait = max(serverHint, randomBackoff) = 5 giây
```

Để tránh tất cả client cùng thử đúng mốc 5 giây, có thể thêm **jitter dương** sau mốc tối thiểu. Cần giới hạn tổng thời gian theo **client deadline** hoặc vòng đời giao diện, không poll vô hạn.

### 7.4. Không đánh đồng lỗi polling với thất bại của job

Nếu `GET /operations/op_5001` tạm trả `503` do status service bị lỗi, điều đó **không chứng minh job nền đã failed**. Client có thể retry **GET** có giới hạn theo error contract. Nếu `GET` trả `401`/`403`, cần xử lý authentication/quyền chứ không tiếp tục poll vô hạn.

Nếu operation tồn tại nhưng `status=failed`, client **dừng polling thành công về mặt giao thức** rồi hiển thị lỗi tác vụ.

### 7.5. Deadline của client và lifecycle của server khác nhau

Một mobile app có thể dừng polling sau 30 giây hoặc khi người dùng đóng màn hình. Điều đó **không hủy job đã accepted**. Nếu người dùng quay lại, app dùng operation ID để xem trạng thái, miễn operation còn trong retention và caller vẫn có quyền.

Nếu muốn thực sự **hủy job**, phải gọi cancellation API được thiết kế riêng; đóng socket hoặc hủy HTTP `GET` không tự hủy công việc nền.

## 8. Caching trạng thái và điều kiện HTTP

Polling thường trả nội dung giống nhau nhiều lần. Có thể cân nhắc `ETag` để giảm dữ liệu truyền, nhưng phải giữ semantics cache và trạng thái chính xác.

### 8.1. Profile đơn giản: không cache

Trong các ví dụ chính, response dùng:

```http
Cache-Control: private, no-store
```

Điều này hữu ích khi operation chứa dữ liệu nhạy cảm, progress thay đổi và không muốn intermediary/browser lưu trữ. Đổi lại, mỗi lần poll đều tải response, nên cần **polling interval và quota**.

### 8.2. Profile tùy chọn: ETag và revalidation

Nếu API cho phép response trạng thái được lưu **riêng tư và luôn revalidate trước khi dùng lại**, có thể thiết kế:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "op_5001-v5"

{"id":"op_5001","status":"running","phase":"generating_csv"}
```

Client gửi:

```http
GET /v1/operations/op_5001 HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
If-None-Match: "op_5001-v5"
```

Nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "op_5001-v5"
Cache-Control: private, no-cache
```

`304` **không có body**; client dùng bản representation phù hợp đã lưu nếu được phép. Không thiết kế `304` như một trạng thái “job chưa xong”, vì `304` chỉ nói **representation của resource chưa thay đổi** theo validator.

Không nên gắn `ETag` rồi vẫn dùng `no-store` nhưng kỳ vọng browser cache có thể được tái sử dụng; `no-store` yêu cầu không lưu response, làm giảm ích lợi của conditional reuse theo mô hình cache thông thường. Lựa chọn profile phải nhất quán với bảo mật.

### 8.3. `ETag` không thay operation ID hoặc status

`ETag` giúp kiểm tra sự thay đổi representation, không xác định một job logic. `Idempotency-Key` giúp chống tạo trùng operation; `operationId` giúp định vị tài nguyên; `ETag` hỗ trợ conditional fetch. Ba giá trị có **mục đích khác nhau**.

## 9. Idempotency cho lời gọi khởi tạo job

Giả sử `POST /report-exports` đã ghi `op_5001`, nhưng response `202` bị mất. Client gửi lại request với **key mới**; backend có thể tạo `op_5002` và hai job cùng xuất một báo cáo. Để tránh điều này, hợp đồng ví dụ bắt buộc:

```http
Idempotency-Key: 7f419cea-2f50-4db4-956b-9db8788e42b8
```

Client tạo **một key cho một thao tác export logic**, giữ **cùng key và cùng request tương đương** xuyên suốt retry. Server áp namespace ví dụ:

```text
idempotencyNamespace = (
  authenticatedTenantId,
  authenticatedClientId,
  logicalOperation="report-export.create.v1",
  idempotencyKey
)
```

Ngoài namespace, server lưu **request fingerprint** để phát hiện key đã dùng cho nội dung khác. Với lần gửi lại đúng key và fingerprint, server trả **cùng operation ID**.

### 9.1. Ma trận nhận diện retry

| Lần gọi | Namespace/key | Request | Hành vi theo hợp đồng |
| --- | --- | --- | --- |
| Lần đầu | Tenant A / Client X / `K` | Export tháng 11 | Tạo `op_5001` và trả `202` |
| Retry sau mất response | Tenant A / Client X / `K` | Cùng request | Trả **`op_5001`**, không enqueue job khác |
| Retry khi `op_5001` đang running | Tenant A / Client X / `K` | Cùng request | Trả cùng operation, có thể `202`/body trạng thái theo profile |
| Key `K` nhưng đổi tháng 12 | Tenant A / Client X / `K` | Request khác | **422** mismatch theo profile, không coi là retry |
| Tenant B dùng `K` | Namespace khác | Request của tenant B | Không trả dữ liệu tenant A; xử lý độc lập sau authz |
| Key mới `K2`, request giống | Namespace mới | Cùng request | Có thể tạo **operation mới**, trừ khi business uniqueness/quota quy định khác |

**Idempotency key không phải token truy cập.** Mỗi lần retry cần xác thực và kiểm tra quyền hiện tại; biết đúng key không cho phép lấy operation của tenant khác.

### 9.2. Atomic claim để ngăn hai request đồng thời

Sai:

```text
if not exists(K):
    enqueueJob()
    save(K -> operationId)
```

Hai request đồng thời có thể cùng thấy key chưa có, cùng enqueue hai job.

Đúng hơn, server phải **claim namespace/key một cách nguyên tử**, liên kết với operation record và ý định enqueue bền vững:

```text
BEGIN TRANSACTION
  INSERT idempotency(tenant, client, operation, key, fingerprint)
      -- unique constraint/cas đảm bảo chỉ một caller thắng
  INSERT operations(id=op_5001, status=queued, ...)
  INSERT outbox(eventId, operationId=op_5001, eventType=export.requested)
COMMIT
-> trả 202 cho client
-> publisher dispatch outbox ra queue
```

Đây là **một phương án kiến trúc** khi ledger, operation và outbox nằm trong một transactional store. Nếu dùng broker lưu bền trực tiếp hoặc nhiều datastore, cần bảo đảm tương đương cho acceptance và recovery; không thể chỉ ghi “enqueue succeeded” trong log để chứng minh đã commit.

### 9.3. Retention của key và operation khác nhau

Ví dụ:

```text
Idempotency key retention: 24 giờ
Operation status retention: 7 ngày sau terminal state
Report artifact retention: 7 ngày kể từ tạo report
```

Đây là ba **đồng hồ khác nhau**:

- Key hết TTL thì retry cũ có thể thành **operation mới**, trừ khi business uniqueness/lookup còn bảo vệ.
- Operation status còn nhưng report đã bị xóa: client có thể vẫn biết job từng thành công nhưng link download không còn hợp lệ.
- Report còn nhưng operation status đã hết hạn: vẫn có thể tải bằng resource ID đã lưu nếu có quyền.

Nếu client có thể offline lâu hơn TTL, provider nên có cơ chế tra theo **business reference** hoặc giữ key/operation đủ lâu; không hứa exactly-once vô thời hạn chỉ nhờ key có TTL ngắn.

## 10. Kiến trúc bền vững từ HTTP acceptance đến worker

### 10.1. Phân tách ingress, operation store, outbox và worker

```mermaid
flowchart LR
    C["Client"]
    A["API: authn/authz, validation<br/>idempotency claim"]
    D[("Operation store<br/>+ idempotency ledger")]
    O[("Transactional outbox")]
    Q["Durable queue"]
    W["Worker pool<br/>lease + retry budget"]
    R[("Result storage")]
    P["Status API<br/>GET /operations/{id}"]
    C -->|"POST create"| A
    A -->|"Atomic commit"| D
    A -->|"Same commit"| O
    O -->|"Publish / retry"| Q
    Q -->|"Deliver at-least-once"| W
    W -->|"Progress / terminal outcome"| D
    W -->|"Artifact commit"| R
    C -->|"Poll"| P
    P --> D
    P --> R
```

Một broker có thể giao cùng message **nhiều lần**; worker phải có idempotency/dedup hoặc checkpoint theo `operationId`. Không cho rằng “HTTP đã có `Idempotency-Key`” thì message handler tự được bảo vệ khỏi duplicate delivery.

### 10.2. Ba thời điểm commit phải được xác định

1. **Acceptance commit:** đã lưu operation và ý định thực thi đủ bền để phục hồi sau crash → có thể trả `202`.
2. **Business/result commit:** report/artifact đã tạo đủ bền và nhất quán theo nghiệp vụ.
3. **Terminal status commit:** operation `succeeded` hoặc `failed` được ghi, liên kết đúng kết quả hoặc lỗi.

Tại hệ thống đơn giản, các bước 2–3 có thể cùng transaction. Với object storage và database riêng, thường không có transaction nguyên tử chung: cần **thứ tự publish, kiểm tra artifact, reconciliation, garbage collection và khôi phục sau lỗi** để không trả `succeeded` khi file chưa truy cập được.

### 10.3. Nếu worker crash sau khi tạo file

Trường hợp:

```text
Worker tạo rpt_1042 và upload file thành công.
Worker chết trước khi ghi operations.status=succeeded.
Queue giao lại job cho worker khác.
```

Nếu worker mới tự sinh report mới không kiểm tra, hệ thống có thể tạo bản trùng và tính phí hai lần. Cần một trong các phương án:

- Tên artifact/business reference **ổn định theo operation ID** và ghi atomically/conditionally.
- Worker truy vấn kết quả đã tạo trước khi tiếp tục.
- Bảo vệ bằng database uniqueness, object storage conditional write, lease/fencing hoặc provider idempotency thích hợp.
- Có reconciliation xác nhận đã tạo kết quả và cập nhật operation terminal state.

**Không thể hứa “chỉ một lần xử lý” tuyệt đối trên mạng phân tán chỉ nhờ có hàng đợi.** Mục tiêu thực dụng là **một kết quả nghiệp vụ logic không bị nhân đôi** dưới các giả định/giới hạn được thiết kế và kiểm chứng.

### 10.4. Worker có thể retry nhưng API status không đổi thành lỗi ngay

Ví dụ worker thử đọc dữ liệu từ warehouse và gặp lỗi transient. Nó có thể:

```text
status = running
phase = retry_wait
attemptNumber = 2
nextAttemptAt = 2026-11-27T10:01:30Z
```

Đừng chuyển `status=failed` trong lúc hệ thống còn **retry tự động** nếu `failed` được định nghĩa là terminal. Cần retry budget, deadline/maximum job age, backoff+jitter và dead-letter/terminal failure khi hết retry.

## 11. Hủy job: yêu cầu hủy khác hủy thành công

Một tác vụ dài có thể cần chức năng hủy, nhưng không phải job nào cũng **có thể rollback**. Ví dụ đã gửi email hoặc chuyển tiền rồi thì không thể chỉ xóa một message để hoàn tác side effect.

Profile ví dụ chọn:

```http
POST /v1/operations/op_5001/cancel HTTP/1.1
Host: api.reports.example
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

Nếu server **nhận yêu cầu hủy để xử lý tiếp**:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op_5001

{
  "id": "op_5001",
  "status": "cancel_requested"
}
```

Một response `202` ở đây nghĩa **đã nhận yêu cầu hủy**, chưa phải job đã được hủy. Client tiếp tục `GET /operations/op_5001` tới khi thấy `cancelled`, `succeeded` hoặc `failed`.

### 11.1. Quy tắc cần định nghĩa

| Tình huống | Lựa chọn hợp đồng minh họa |
| --- | --- |
| Job đang `queued` | Đánh dấu hủy, ngăn worker bắt đầu nếu kịp |
| Job đang `running` | Yêu cầu dừng tại safe checkpoint; có thể còn việc đang thực hiện |
| Job đã `succeeded` | `409` hoặc trả terminal state theo policy; không tuyên bố đã rollback |
| Hai request cancel giống nhau | Idempotent semantics hoặc key riêng theo hợp đồng; không tạo hai tác động mâu thuẫn |
| Caller ngoài tenant | Từ chối theo authz, có thể che tài nguyên bằng `404` |
| Worker không thể dừng tức thì | `cancel_requested` vẫn còn, sau đó terminal outcome phản ánh thực tế |

Nếu API chọn `DELETE /v1/operations/{id}` để biểu diễn **hủy**, phải phân biệt với **xóa record trạng thái**; hai ý nghĩa khác nhau. `DELETE` có semantics HTTP riêng nhưng không tự bảo đảm hủy các side effect đã phát sinh.

### 11.2. Cancellation và commit race

Client gửi cancel trong khi worker đang hoàn tất upload. Nếu upload/result đã commit trước khi hủy được enforce, operation có thể chuyển `succeeded` dù `cancel_requested` đã xuất hiện. Contract phải nêu **điểm có thể hủy**, ưu tiên và cách client quan sát race. Không nên xóa result artifact và tuyên bố `cancelled` khi thực tế report đã được công bố ngoài ý định.

## 12. Thời hạn lưu trạng thái, kết quả và thông tin lỗi

Không nên giữ mọi operation record, log tiến độ và file xuất **vĩnh viễn**. Cần retention riêng:

| Đối tượng | Ví dụ TTL | Sau khi hết hạn |
| --- | --- | --- |
| Idempotency record | 24 giờ | Có thể không còn dedup retry cũ |
| Operation status | 7 ngày sau terminal | `GET` có thể trả `410 Gone` nếu server biết đã từng tồn tại, hoặc `404` theo chính sách bảo mật |
| Report artifact | 7 ngày kể từ tạo | Link tải không còn hợp lệ; operation có thể vẫn chứa lịch sử |
| Audit record | Theo chính sách quản trị và quyền riêng tư | Không nhất thiết bị xóa cùng operation |
| Temporary/intermediate file | Ngắn hơn artifact chính | Cleanup theo quy tắc an toàn và phục hồi |

**`410 Gone` là lựa chọn khi server biết tài nguyên trước đây tồn tại nhưng không còn khả dụng và có thể công bố thông tin ấy**. Nếu cần che tồn tại để chống dò ID giữa tenant, `404` có thể phù hợp. Không trả `410` kèm dữ liệu của operation ngoài quyền.

### 12.1. Giữ đủ thông tin để consumer đối soát

Consumer có thể lưu:

```json
{
  "operationId": "op_5001",
  "idempotencyKeyReference": "local-attempt-314",
  "submittedAt": "2026-11-27T10:00:00Z",
  "lastKnownStatus": "running"
}
```

`idempotencyKeyReference` ở đây là **tham chiếu local**, không phải key raw. Tùy client, cần giữ operation ID bền qua reload/đổi thiết bị và thiết kế nơi lưu an toàn. Không lưu access token hay secret trong cùng log hiển thị công khai.

### 12.2. Tải kết quả có thể cần credential khác

File báo cáo có dữ liệu nhạy cảm nên `downloadUrl` không mặc nhiên là một URL công khai. Có thể dùng endpoint có authentication/authorization theo tenant hoặc một **signed URL thời hạn ngắn** với quyền tải đúng artifact.

Nếu dùng signed URL, nó là **bearer capability nhạy cảm** trong thời hạn hiệu lực: không ghi vào log, telemetry, analytics hoặc chia sẻ tùy tiện. Hết hạn signed URL **không đồng nghĩa report đã bị xóa**, nếu API có thể cấp URL mới cho caller đủ quyền.

## 13. Security: mỗi lần poll cũng cần phân quyền

**Operation ID không phải chứng cứ sở hữu.** Caller có thể đoán, thu thập từ log hoặc nhận ID do người khác chia sẻ. Server phải kiểm tra:

- Principal đã xác thực có quyền **tạo operation** cho tenant/resource ban đầu.
- `GET /operations/{id}` chỉ trả trạng thái của operation caller được phép xem.
- `result.resourceUrl` và `downloadUrl` yêu cầu quyền độc lập phù hợp.
- `POST /operations/{id}/cancel` chỉ thành công khi caller có quyền hủy đúng job.
- Không trả lỗi chi tiết có khả năng tiết lộ tên khách hàng, địa chỉ kho, số tiền hoặc topology của tenant khác.
- Quota tạo job, poll, hủy và tải kết quả áp theo phạm vi **đã xác minh**, không theo `tenantId` do body tự khai.

### 13.1. BOLA/IDOR trên operation resource

Sai:

```text
GET /v1/operations/op_5001
  -> SELECT * FROM operations WHERE id = :operationId
  -> return row to any authenticated user
```

Đúng hơn:

```text
GET /v1/operations/op_5001
  -> authenticate caller
  -> authorize viewing this operation and its tenant/project
  -> query scoped by authorized tenant/resource
  -> project only fields caller may see
```

Ngay cả khi operation status không chứa file gốc, nó có thể lộ **job type, người thực hiện, report scope, URL kết quả và lý do thất bại**, đều có thể là dữ liệu nhạy cảm.

### 13.2. Không tin lại danh tính client tự khai trong job payload

Một job được enqueue sau authn có thể chứa `requestedBy` hoặc `tenantId` để audit. Worker phải sử dụng **context đã được xác minh và ghi bền**, không chỉ một trường JSON do caller tự chọn. Nếu job chạy sau khi quyền user bị thu hồi, phải có chính sách rõ về **authorization tại thời điểm acceptance** và **đánh giá lại tại thời điểm execution** hoặc grant có thời hạn.

### 13.3. Quota và chống lạm dụng

| Bề mặt | Rủi ro | Kiểm soát |
| --- | --- | --- |
| `POST /report-exports` | Tạo vô hạn job nặng | Rate limit, concurrent jobs, dữ liệu/chi phí tối đa theo tenant |
| `GET /operations/{id}` | Poll quá dày | Polling floor, `429`, backoff+jitter |
| `POST /operations/{id}/cancel` | Spam lệnh điều khiển job | Quyền, dedup/idempotent policy, quota |
| `GET /reports/{id}/download` | Tải file lớn lặp lại | Quyền và băng thông/giới hạn tải |
| Worker retry | Tải queue/DB/third-party tăng theo cấp số nhân | Retry budget, deadline, circuit breaker, dedup |

## 14. Lỗi khi tạo job khác lỗi của job đã nhận

### 14.1. Lỗi ở request khởi tạo

| Tình huống | Response gợi ý | Giải thích |
| --- | --- | --- |
| JSON không parse được | `400 Bad Request` | Không tiếp nhận job |
| Thiếu phạm vi ngày hoặc sai kiểu | `422 Unprocessable Content` theo hợp đồng | Không enqueue công việc vô nghĩa |
| Không có credential | `401 Unauthorized` kèm challenge phù hợp | Không tạo job |
| Đã xác thực nhưng thiếu quyền export | `403 Forbidden` | Không tạo job |
| Cùng key nhưng payload khác | `422` + `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` | Không tạo job thứ hai |
| Vượt giới hạn tạo job | `429 Too Many Requests`, có thể kèm `Retry-After` | Giảm tải theo quota |
| Không thể ghi bền operation/queue intent | `503 Service Unavailable` có thể phù hợp | **Không trả `202`** nếu chưa có acceptance bền theo hợp đồng |
| Request được lưu bền, đã nhận xử lý | **`202 Accepted`** | Trả operation ID và status URL |

### 14.2. Lỗi trong job sau khi đã `202`

| Tình huống | Trong operation resource | Consumer xử lý |
| --- | --- | --- |
| Lỗi mạng transient, worker còn retry | `running` + `phase=retry_wait` hoặc metadata retry | Tiếp tục poll có giới hạn |
| Dữ liệu nguồn không hợp lệ phát hiện trong lúc parse | `failed` + code `EXPORT_INPUT_INVALID` | Cho người dùng sửa dữ liệu/tạo job mới |
| Backend hết retry budget | `failed` + code `EXPORT_SOURCE_UNAVAILABLE` | Hiển thị lỗi cuối, có thể cho retry operation mới theo chính sách |
| Job bị hủy trước điểm commit | `cancelled` | Dừng hiển thị tiến độ |
| Tạo report thành công | `succeeded` + `result` | Đọc report resource |

**Không cố “sửa lại” response `202` của request cũ**. Sau khi HTTP response đã gửi, kết quả được công bố qua **operation status resource** hoặc cơ chế thông báo bổ trợ.

### 14.3. Problem Details cho lỗi API

Ví dụ request khởi tạo sai phạm vi ngày:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.reports.example/problems/invalid-export-period",
  "title": "Khoảng thời gian xuất báo cáo không hợp lệ",
  "status": 422,
  "code": "INVALID_EXPORT_PERIOD",
  "invalidParams": [
    {
      "name": "period.toExclusive",
      "reason": "Cận kết thúc phải sau cận bắt đầu."
    }
  ]
}
```

`application/problem+json` theo **Problem Details (RFC 9457)** có các trường chuẩn như `type`, `title`, `status`, `detail`; `code` và `invalidParams` là **extensions của API ví dụ**. Consumer nên xử lý bằng **mã ổn định**, không parse câu lỗi tiếng Việt.

### 14.4. `GET` status tạm lỗi không phải operation failed

Nếu status endpoint trả `502`/`503` tạm thời, SDK có thể retry việc **đọc status** theo chính sách, nhưng không được tự sửa `operation.status` thành `failed` hoặc tạo lại job. Ngược lại, status `failed` trong JSON đi cùng HTTP `200` là kết quả job cuối cùng, không phải một lỗi HTTP cần retry GET.

## 15. Webhook và push notification bổ sung cho status resource

Ở chương này, webhook là một cách **báo tin khi job đổi trạng thái**, không phải yêu cầu phải có webhook thì mới dùng được `202`.

Một workflow có thể:

1. Client tạo operation và nhận `202` + `operationId`.
2. Provider xử lý job.
3. Provider gửi webhook `operation.succeeded` hoặc `operation.failed` tới callback đã đăng ký.
4. Client nhận event, **xác minh chữ ký/nguồn**, dedup và dùng `GET /operations/{id}` để đối chiếu trạng thái mới nhất.

### 15.1. Ví dụ payload webhook

```json
{
  "eventId": "evt_9021",
  "eventType": "operation.succeeded",
  "occurredAt": "2026-11-27T10:02:20Z",
  "operationId": "op_5001",
  "status": "succeeded",
  "resourceUrl": "/v1/operations/op_5001"
}
```

Receiver cần xác minh bằng chứng nguồn gửi theo profile (chữ ký HMAC/bất đối xứng hoặc cơ chế bảo vệ tương đương), kiểm tra timestamp/chống replay, giới hạn quyền và dedup `eventId` theo sender. **Webhook có thể đến trễ, đến trùng hoặc đảo thứ tự**; không được cho rằng mỗi trạng thái được gửi chính xác một lần và đúng thứ tự.

### 15.2. Polling là đường kiểm tra khi webhook thất lạc

Webhook delivery có thể thất bại vì receiver offline. Operation status resource là một **nguồn đối chiếu có thể truy vấn**; consumer có thể poll định kỳ hoặc khi nhận event. Nếu chỉ dựa vào webhook rồi xóa operation ngay sau khi push, client dễ mất khả năng phục hồi.

### 15.3. Không chuyển bí mật vào webhook

Không đính kèm access token nội bộ, signed download URL dài hạn hay toàn bộ file báo cáo trong webhook trừ khi có thiết kế bảo mật đặc biệt. Thường chỉ cần **event ID, operation ID, status và link tra cứu có phân quyền**.

## 16. Tính nhất quán, checkpoint và kết quả một phần

### 16.1. Job nhiều bước có thể nhìn thấy trạng thái trung gian

Ví dụ:

```text
queued -> running / phase=reading
       -> running / phase=rendering
       -> running / phase=uploading
       -> succeeded
```

Một job có thể lưu một số file trung gian nhưng chưa hoàn tất. Nếu `resultUrl` trỏ tới file chưa được xác nhận, client có thể tải nội dung **thiếu hoặc sai**.

Nên công bố result resource **sau khi artifact đủ điều kiện thành công**, có checkpoint/transaction/reconciliation thích hợp. Nếu API chủ động hỗ trợ **partial result**, phải có schema và trạng thái riêng cho độ đầy đủ; không dùng `succeeded` để che thất bại từng phần.

### 16.2. Trạng thái có thể eventual consistent

Operation store và worker ở hai cụm khác nhau có thể tạo **độ trễ quan sát**. Ví dụ worker đã ghi một artifact nhưng status API chưa thấy cập nhật. Hợp đồng cần nêu:

- Độ trễ đồng bộ/độ mới trạng thái theo kỳ vọng hoặc SLO khi có.
- Việc `GET` ngay sau `202` có luôn thấy operation không; nếu không, giải thích rõ điều kiện hiển thị và lỗi đặc biệt.
- Terminal status có được ghi trước khi result resource có thể đọc không.
- Client có nên dùng ETag/polling và cần làm gì khi đọc một snapshot cũ.

Đối với profile minh họa, **`202` được trả sau khi operation record đã commit tại nơi status API có thể tra**, để `GET /operations/{id}` ngay sau đó không bị `404` do chưa có record trong hệ thống. Nếu status API đọc replica eventual-consistency, cần cơ chế read-your-writes hoặc contract cho độ trễ rõ, không hứa mạnh hơn triển khai.

### 16.3. Sự cố sau khi server đã trả `202`

Nếu queue publisher hỏng sau acceptance, outbox vẫn còn intent và publisher có thể retry. Nếu worker crash, job state/lease và dedup cho phép khôi phục. Nếu báo cáo đã được upload nhưng DB update lỗi, reconciliation xác định artifact đã tồn tại trước khi retry tạo mới.

Đây là những tình huống mà **độ tin cậy của 202** phải được kiểm chứng bằng fault injection, không chỉ test response happy path.

## 17. Pseudocode server: tiếp nhận bền rồi trả `202`

Ví dụ thiên về trách nhiệm hệ thống, **không phải implementation production**:

```typescript
async function startReportExport(req: ApiRequest) {
  const principal = await authenticate(req);
  const input = validateExportRequest(req.body);
  authorize(principal, "report.export", input);

  const key = validateIdempotencyKey(req.headers["idempotency-key"]);
  const scope = {
    tenantId: principal.tenantId,
    clientId: principal.clientId,
    operation: "report-export.create.v1"
  };
  const fingerprint = fingerprintSemanticRequest(input);

  const accepted = await database.transaction(async tx => {
    // Phải là unique claim nguyên tử, không phải SELECT rồi INSERT.
    const existing = await tx.findOrClaimIdempotency(
      scope, key, fingerprint
    );

    if (existing.fingerprintMismatch) {
      throw apiProblem(422, "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST");
    }
    if (existing.operationId) {
      // Không tạo job mới; khi replay vẫn kiểm tra quyền hiện tại.
      await authorizeOperationRead(principal, existing.operationId, tx);
      return { operationId: existing.operationId, replay: true };
    }

    const op = await tx.createOperation({
      type: "orders.export",
      tenantId: principal.tenantId,
      status: "queued",
      input
    });
    await tx.appendOutboxEvent({
      eventType: "report-export.requested",
      operationId: op.id
    });
    await tx.attachOperationToIdempotency(scope, key, op.id);
    return { operationId: op.id, replay: false };
  });

  return {
    httpStatus: 202,
    headers: {
      "Location": "/v1/operations/" + accepted.operationId,
      "Cache-Control": "private, no-store"
    },
    body: {
      operationId: accepted.operationId,
      statusUrl: "/v1/operations/" + accepted.operationId
    }
  };
}
```

Hàm `findOrClaimIdempotency` trong pseudocode **phải thực sự** được đảm bảo bằng unique constraint/transaction hoặc cơ chế tương đương. Khi transaction gặp lỗi trước commit, endpoint **không trả `202`**. Khi commit thành công nhưng response thất lạc, request retry với cùng key phải tìm được operation cũ.

Pseudocode chưa thể hiện mọi chi tiết security, fingerprint versioning, validation bảo mật và transaction isolation; người triển khai phải bổ sung.

### 17.1. Worker phát hành kết quả theo thứ tự an toàn

```text
worker receives operationId
  -> acquire lease/fencing generation
  -> load operation with tenant/scope
  -> skip if terminal / already completed
  -> transition queued -> running atomically
  -> read source in bounded batches and checkpoint
  -> write artifact with stable identity
  -> verify artifact and access policy
  -> commit result reference + terminal succeeded
  -> emit operation.succeeded event via outbox

on transient failure:
  -> retry with backoff, jitter, budget and durable checkpoint
on terminal failure:
  -> persist error code and terminal failed
  -> emit operation.failed event via outbox
```

Nếu worker sau khi mất lease vẫn có thể ghi kết quả, cần **fencing/generation** hoặc ràng buộc nguyên tử để ngăn worker cũ ghi đè terminal state. Không giải quyết bằng một distributed lock có TTL nhưng không được enforce ở nơi ghi.

## 18. Client polling có giới hạn: ví dụ TypeScript

Ví dụ sau minh họa **lịch polling** dựa trên response và trạng thái, có deadline và cancellation. Đây là skeleton giáo dục; triển khai thực phải dùng HTTP client/SDK bảo mật, parser lỗi chuẩn và quản lý vòng đời UI.

```typescript
type Operation = {
  id: string;
  status: "queued" | "running" | "cancel_requested"
        | "succeeded" | "failed" | "cancelled";
  result?: { resourceUrl: string } | null;
  error?: { code: string; title: string } | null;
};

const terminal = new Set(["succeeded", "failed", "cancelled"]);

function parseRetryAfterMs(value: string | null): number | null {
  if (value == null) return null;
  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    return Number.isSafeInteger(seconds) ? seconds * 1000 : null;
  }
  const timestamp = Date.parse(raw);
  return Number.isFinite(timestamp)
    ? Math.max(0, timestamp - Date.now())
    : null;
}

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(signal.reason);
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    function onAbort() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

async function pollOperation(
  statusUrl: string,
  token: string,
  signal: AbortSignal,
  deadlineMs = 120_000
): Promise<Operation> {
  const deadline = performance.now() + deadlineMs;
  let polls = 0;

  while (performance.now() < deadline) {
    if (signal.aborted) throw signal.reason;
    const response = await fetch(statusUrl, {
      headers: { "Authorization": "Bearer " + token },
      cache: "no-store",
      signal
    });

    if (response.status === 401 || response.status === 403) {
      throw new Error("Authentication/authorization required");
    }
    if (response.status === 404 || response.status === 410) {
      throw new Error("Operation unavailable or expired");
    }
    if (response.status === 429 || response.status === 503) {
      // Cần retry budget/timeout/error mapping riêng trong SDK thật.
    } else if (!response.ok) {
      throw new Error("Status endpoint failed");
    } else {
      const operation = (await response.json()) as Operation;
      if (terminal.has(operation.status)) return operation;
    }

    polls += 1;
    const nominal = Math.min(30_000, 2_000 * 2 ** Math.min(polls - 1, 5));
    const fullJitter = Math.random() * nominal;
    const fromServer = parseRetryAfterMs(
      response.headers.get("Retry-After")
    );
    const waitMs = Math.max(2_000, fullJitter, fromServer ?? 0);
    const remaining = deadline - performance.now();
    if (waitMs >= remaining) break;
    await pause(waitMs, signal);
  }

  throw new Error("Polling deadline exceeded; job outcome is not known");
}
```

**Giới hạn của ví dụ:** `performance.now()` đo duration trong browser/runtime hỗ trợ; đây là code **client-side**, không phải lệnh shell hay worker server. Trong SDK thật cần giới hạn **per-request timeout** và đảm bảo fetch bị hủy khi deadline hết, tránh một request treo quá deadline; thêm retry budget, phân loại lỗi network, reauthentication khi phù hợp và tránh token đặt trong log. `Math.random()` chỉ để phân tán thời điểm poll, **không dùng sinh secret/idempotency key**.

### 18.1. Vì sao không bắt buộc poll tới khi terminal?

Client có thể hết thời gian, bị hủy hoặc bị mất kết nối. Khi đó kết quả của job là **unknown-to-client**, không phải `failed`. Ứng dụng có thể lưu operation ID để tra sau, hiển thị “vẫn đang xử lý” và không tạo job khác chỉ vì vòng polling kết thúc.

### 18.2. Không biến `GET` polling thành tác vụ có side effect

`GET /operations/{id}` nên có ngữ nghĩa **safe**: trả snapshot, không khởi động lại worker hoặc tạo report mới. Việc tăng counter truy cập/telemetry là hiệu ứng phụ vận hành có thể có, nhưng không nên đổi nghiệp vụ của operation vì client poll.

## 19. OpenAPI 3.1 mô tả operation contract

OpenAPI có thể thể hiện request khởi tạo, status resource, schema và lỗi. Bản rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Reports API
  version: "1.0"
components:
  schemas:
    ExportRequest:
      type: object
      required: [reportType, format, period]
      properties:
        reportType:
          type: string
          enum: [orders]
        format:
          type: string
          enum: [csv]
        period:
          type: object
          required: [from, toExclusive]
          properties:
            from: {type: string, format: date-time}
            toExclusive: {type: string, format: date-time}
    Progress:
      type: object
      required: [unit]
      properties:
        processedItems: {type: integer, minimum: 0}
        totalItems: {type: [integer, "null"], minimum: 0}
        unit: {type: string, enum: [orders]}
        percent: {type: [number, "null"], minimum: 0, maximum: 100}
    Operation:
      type: object
      required: [id, type, status, submittedAt, updatedAt]
      properties:
        id: {type: string}
        type: {type: string, enum: [orders.export]}
        status:
          type: string
          enum: [queued, running, cancel_requested, succeeded, failed, cancelled]
        phase: {type: [string, "null"]}
        submittedAt: {type: string, format: date-time}
        startedAt: {type: [string, "null"], format: date-time}
        updatedAt: {type: string, format: date-time}
        completedAt: {type: [string, "null"], format: date-time}
        progress:
          anyOf:
            - {$ref: "#/components/schemas/Progress"}
            - {type: "null"}
        result:
          type: [object, "null"]
          properties:
            reportId: {type: string}
            resourceUrl: {type: string, format: uri-reference}
        error:
          type: [object, "null"]
          properties:
            type: {type: string, format: uri}
            title: {type: string}
            code: {type: string}
paths:
  /v1/report-exports:
    post:
      operationId: requestReportExport
      summary: Tiếp nhận yêu cầu xuất báo cáo
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: "#/components/schemas/ExportRequest"}
      responses:
        "202":
          description: Đã nhận bền yêu cầu; chưa bảo đảm job hoàn tất
          headers:
            Location:
              description: URI của operation status resource
              schema: {type: string, format: uri-reference}
            Retry-After:
              description: Gợi ý polling của API theo hợp đồng
              schema: {type: string}
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status, statusUrl]
                properties:
                  operationId: {type: string}
                  status: {type: string, enum: [queued]}
                  statusUrl: {type: string, format: uri-reference}
                  result: {type: "null"}
        "400": {description: Request sai cú pháp}
        "401": {description: Thiếu thông tin xác thực hợp lệ}
        "403": {description: Không được phép export}
        "422": {description: Giá trị không hợp lệ hoặc key mismatch}
        "429": {description: Vượt quota tạo job}
        "503": {description: Không thể bảo đảm tiếp nhận lúc này}
  /v1/operations/{operationId}:
    get:
      operationId: getOperation
      summary: Đọc trạng thái và kết quả tác vụ
      parameters:
        - name: operationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: Đọc được snapshot, kể cả khi job chưa xong hoặc đã failed
          content:
            application/json:
              schema: {$ref: "#/components/schemas/Operation"}
        "401": {description: Chưa xác thực hợp lệ}
        "403": {description: Không đủ quyền xem operation}
        "404": {description: Không tồn tại hoặc không công bố resource}
        "410": {description: Operation hết thời hạn lưu nếu policy cho phép công bố}
        "429": {description: Poll quá thường xuyên}
  /v1/operations/{operationId}/cancel:
    post:
      operationId: cancelOperation
      summary: Yêu cầu hủy job nếu còn có thể
      parameters:
        - name: operationId
          in: path
          required: true
          schema: {type: string}
      responses:
        "202": {description: Đã nhận yêu cầu hủy, chưa bảo đảm đã hủy}
        "403": {description: Không có quyền hủy}
        "404": {description: Không công bố operation}
        "409": {description: Đã quá muộn hoặc không thể hủy}
```

Đây là **fragment học thuật**, chưa đầy đủ `securitySchemes`, request/response của report resource, schema Problem Details, constraint giữa ngày bắt đầu/kết thúc, quota, signed download URL, examples và mô hình quyền theo tenant. Một số code generator hỗ trợ OpenAPI 3.1/JSON Schema chưa đồng đều; cần kiểm thử với `type: ["object", "null"]` và `uri-reference` trong thực tế.

### 19.1. Schema không tự bảo đảm state machine

Enum `status` trong schema chỉ chặn giá trị ngoài danh mục; nó không tự cấm chuyển từ `succeeded` về `running`. Các quy tắc **transition, quyền, retention và kết quả sau commit** phải có trong tài liệu prose, logic server và contract tests.

### 19.2. API versioning và mở rộng field

Thêm `phase` hoặc một trường metadata tùy chọn có thể tương thích với client biết bỏ qua field mới. Nhưng:

- Đổi nghĩa `202` thành “xong rồi” là thay đổi phá hợp đồng.
- Đổi endpoint `Location` từ operation sang result mà không báo là breaking với client đang poll.
- Thêm trạng thái terminal mới vào enum có thể làm SDK dùng exhaustive switch bị lỗi.
- Đổi nghĩa `percent` từ số liệu chính xác sang ước lượng có thể thay UX.
- Giảm retention từ bảy ngày xuống một giờ có thể khiến mobile app không tra được job cũ.

Hãy quản lý thay đổi theo contract và có ví dụ nâng cấp consumer.

## 20. Ma trận kiểm thử contract cho `202` và operation resource

Kiểm thử phải quan sát **HTTP response, operation store, queue/outbox, worker, artifact và quyền truy cập**, không chỉ assert một status code.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| ASYNC-01 | Export hợp lệ, caller đủ quyền, acceptance commit thành công | `202`, có `Location`/`statusUrl` đúng, operation record bền |
| ASYNC-02 | `GET` ngay sau `202` | Tìm thấy operation theo chính sách read-after-acceptance |
| ASYNC-03 | Job `queued` | `GET` trả `200` và `status=queued`, không giả thành công |
| ASYNC-04 | Worker chuyển `queued -> running` | Poll thấy trạng thái và `updatedAt` hợp lý |
| ASYNC-05 | Job hoàn tất | `status=succeeded`, `result.resourceUrl` trỏ tới report đã commit |
| ASYNC-06 | Client lấy resource URL khi đã succeeded | Được phép tải/đọc report theo quyền |
| ASYNC-07 | Job terminal failure | `GET` status vẫn `200`, body `status=failed` + error code ổn định |
| ASYNC-08 | Worker lỗi transient nhưng còn retry | Không set `failed` terminal quá sớm |
| ASYNC-09 | Job đang running mà `progress=null` | Consumer vẫn hiển thị trạng thái hợp lệ, không giả 0/50% |
| ASYNC-10 | `percent=100` nhưng artifact chưa commit | Không chuyển succeeded chỉ dựa vào percent |
| ASYNC-11 | Progress tổng item thay đổi trong lúc chạy | Theo đúng policy estimate/monotonic của profile |
| ASYNC-12 | `POST` sai JSON hoặc thiếu required fields | Trả `400`/`422`, không enqueue |
| ASYNC-13 | Không có credential | `401` và không tạo operation |
| ASYNC-14 | Không có quyền export tenant | `403`, không tạo operation |
| ASYNC-15 | Tenant A thử `GET` operation của tenant B | Bị từ chối/ẩn theo policy, không lộ metadata B |
| ASYNC-16 | Tenant A thử download report của tenant B | Bị chặn dù biết report ID/link |
| ASYNC-17 | `POST` vượt quota hoặc concurrent jobs | `429`/mã lỗi đúng, không vượt worker budget |
| ASYNC-18 | DB/outbox không commit được nhưng API định trả `202` | Không trả accepted; lỗi rõ |
| ASYNC-19 | Commit acceptance thành công nhưng response `202` bị mất | Retry cùng key tìm lại **cùng operation ID** |
| ASYNC-20 | Cùng key/fingerprint gửi đồng thời từ hai request | Một operation được tạo; unique claim chặn trùng |
| ASYNC-21 | Cùng key với request thay đổi period | `422` key mismatch, không enqueue thêm |
| ASYNC-22 | Key trùng giữa tenant khác | Namespace riêng, không nhận status hay result tenant trước |
| ASYNC-23 | Key mới nhưng payload giống | Theo business uniqueness/quota; không nhầm là retry cũ |
| ASYNC-24 | Client retry sau key TTL | Hành vi đúng contract và có cơ chế đối soát cần thiết |
| ASYNC-25 | Outbox publisher crash sau commit | Công việc vẫn được dispatch lại hoặc phục hồi |
| ASYNC-26 | Queue deliver cùng message hai lần | Worker dedup, không tạo hai report/side effect không mong muốn |
| ASYNC-27 | Worker crash sau upload, trước status succeeded | Reconcile artifact cũ và cập nhật operation, không tạo trùng |
| ASYNC-28 | Worker mất lease rồi ghi muộn | Fencing/atomic transition ngăn ghi đè sai |
| ASYNC-29 | Client poll nhanh hơn floor | Bị giới hạn/gợi ý wait theo hợp đồng |
| ASYNC-30 | `GET` poll nhận `503` | Client retry GET có giới hạn, không tạo export mới |
| ASYNC-31 | `GET` trả `status=failed` | Client dừng polling, không xem là lỗi HTTP |
| ASYNC-32 | `Retry-After` lớn hơn deadline polling còn lại | Client dừng, không cố poll trước mốc hint |
| ASYNC-33 | Client mất mạng/đóng tab sau `202` | Job vẫn chạy; operation ID dùng để tra lại |
| ASYNC-34 | Hai lần cancel cùng job | Không tạo side effect hủy sai hoặc trả kết quả mâu thuẫn |
| ASYNC-35 | Cancel khi job đã succeeded | Không tuyên bố hủy thành công/rollback nếu không thực hiện |
| ASYNC-36 | Cancel tới trước result commit | Trạng thái cuối theo checkpoint/cancel policy |
| ASYNC-37 | Status resource hết retention | `404`/`410` theo policy, không lộ operation ngoài quyền |
| ASYNC-38 | Result URL hết hạn nhưng operation còn | Response cho biết availability đúng, không coi job chưa từng succeeded |
| ASYNC-39 | `If-None-Match` đúng với cache profile hỗ trợ ETag | `304` không body, giữ cache semantics |
| ASYNC-40 | Response chọn `no-store` | Không kỳ vọng conditional cache reuse không hợp lệ |
| ASYNC-41 | Webhook event về sau bị giao trùng/đảo thứ tự | Consumer verify signature/dedup và đối chiếu status resource |
| ASYNC-42 | Token/signed URL xuất hiện trong telemetry | Redaction và xử lý vi phạm theo policy |
| ASYNC-43 | Status enum có giá trị mới trên phiên bản API mới | Consumer có fallback hoặc được nâng phiên bản theo hợp đồng |
| ASYNC-44 | Job failed sau khi trả `202` | Audit tách `accepted` và `failed`; không ghi hai success |
| ASYNC-45 | Caller thay operation ID trên cancel endpoint | Không hủy job ngoài quyền |

### 20.1. Acceptance criteria dạng Given–When–Then

```text
AC-ASYNC-01: 202 chỉ sau durable acceptance
Given request export hợp lệ và caller có quyền
When  server ghi operation và outbox thành công
Then  response là 202 Accepted với Location tới operation
And   GET operation có thể tra được theo consistency policy
And   job có đường khôi phục nếu process API chết

AC-ASYNC-02: Timeout không tạo hai job
Given POST export với key K đã commit op_5001
And   response 202 bị mất trên mạng
When  caller retry với cùng scope, key K và payload tương đương
Then  server trả lại op_5001
And   chỉ một logical export được enqueue/xử lý theo contract

AC-ASYNC-03: Job failed không biến GET thành 500
Given op_5001 đã chuyển terminal failed
When  caller đủ quyền GET /v1/operations/op_5001
Then  HTTP response là 200 với status=failed
And   body có mã lỗi cuối an toàn, không có result giả

AC-ASYNC-04: Không lộ operation ngoài tenant
Given op_5001 thuộc tenant-A
When  caller tenant-B GET status hoặc cancel op_5001
Then  API từ chối/ẩn tài nguyên theo policy
And   không trả report link, input, progress hay metadata nhạy cảm A

AC-ASYNC-05: Hủy yêu cầu không đồng nghĩa đã hủy
Given job đang running và có thể hủy tại checkpoint
When  caller được phép POST cancel
Then  server có thể trả 202 với status=cancel_requested
And   client tiếp tục theo dõi tới terminal state
And   không coi 202 cancel là bảo đảm rollback mọi side effect

AC-ASYNC-06: Worker phục hồi sau commit từng phần
Given worker đã upload artifact nhưng chưa commit terminal status
When  worker crash và message được giao lại
Then  cơ chế idempotency/reconciliation tìm được artifact đã tạo
And   status cuối liên kết đúng một kết quả nghiệp vụ
And   không publish kết quả thiếu hoặc trùng
```

## 21. Bài tập tình huống có hướng giải

### Tình huống A — “Trả 202 rồi mới enqueue trong RAM”

API trả `202` trước khi ghi queue; service restart đúng lúc ấy.

**Hướng giải:** Acceptance chưa bền. Ghi operation/intent vào transactional storage hoặc broker có durable acknowledgment trước khi trả `202`; có cơ chế recovery publisher/worker. Kiểm thử crash đúng giữa các bước.

### Tình huống B — “202 nghĩa là báo cáo đã xong”

Frontend thấy `202` và lập tức hiển thị nút tải file, dù worker chưa tạo file.

**Hướng giải:** `202` chỉ là accepted. Client cần giữ operation ID và poll `GET /operations/{id}` tới `succeeded`, rồi dùng `result.resourceUrl`. Có thể hiển thị queued/running/progress trong thời gian chờ.

### Tình huống C — “Job thất bại thì GET status trả 500”

Worker bị lỗi nguồn, ghi `failed` nhưng status endpoint trả HTTP `500` mỗi lần gọi.

**Hướng giải:** Đọc operation vẫn thành công → `GET` trả `200` với `status=failed` và `error.code`. `500` chỉ phù hợp khi **việc đọc status resource** thực sự lỗi.

### Tình huống D — “Retry tạo thêm ba báo cáo”

Mobile app mất mạng sau `202`, mỗi lần gửi lại `POST` dùng UUID mới.

**Hướng giải:** Dùng một **Idempotency-Key cho logical export**, cùng payload, giữ key qua retry. Server claim atomically trong namespace tenant/client/operation và trả cùng operation ID.

### Tình huống E — “Tổng progress đột ngột tăng”

Trong lúc export, tổng đơn dự kiến tăng từ 100.000 lên 130.000; `percent` giảm từ 70 xuống 54.

**Hướng giải:** Hoặc chốt snapshot/tập dữ liệu để có progress đơn điệu, hoặc đánh dấu `isEstimate` và cho phép điều chỉnh. Không coi sự giảm phần trăm là lỗi API nếu profile cho phép.

### Tình huống F — “Đóng tab đồng nghĩa hủy job”

Frontend đóng request GET polling và kỳ vọng backend ngừng tính.

**Hướng giải:** Hủy polling **không phải hủy tác vụ nền**. Cần cancel endpoint có phân quyền và định nghĩa các safe checkpoint; client vẫn có thể tra job sau khi mở lại ứng dụng.

### Tình huống G — “Job đã upload nhưng worker chết”

Worker upload CSV, rồi crash trước khi ghi `status=succeeded`. Message được giao lại.

**Hướng giải:** Worker mới cần đối soát report/artifact theo operation ID hoặc business reference, rồi hoàn tất status. Không tự tạo file thứ hai nếu hệ thống đã commit side effect.

### Tình huống H — “Webhook đã gửi thành công thì xóa operation”

Provider gửi event completed và xóa operation ngay, nhưng receiver đang offline và bỏ lỡ event.

**Hướng giải:** Duy trì operation resource theo retention để consumer tra cứu, xem webhook là thông báo bổ sung. Event cần chữ ký, dedup và retry có giới hạn.

### Tình huống I — “Biết operation ID là đọc được CSV”

Một user trong tenant B tìm thấy `op_5001` của tenant A từ log và gọi `GET /operations/op_5001`.

**Hướng giải:** Đây là lỗ hổng object-level authorization. Phải kiểm tra caller/tenant/quyền khi đọc operation và khi tải report; ID khó đoán không thay thế phân quyền.

### Tình huống J — “Hủy được nhận trước khi worker hoàn tất 20 ms”

Server trả `202` cho cancel, nhưng worker đã commit file trước khi nhìn thấy tín hiệu hủy.

**Hướng giải:** `202` cancel không bảo đảm job đã hủy. Kết quả terminal có thể là `succeeded` nếu commit xảy ra trước điểm chặn an toàn. Contract phải nêu quy tắc race và side effect không thể hoàn tác.

### Tình huống K — “Poll 100 ms cho hàng nghìn job”

Dashboard mở 2.000 job và mỗi job gọi status 10 lần/giây.

**Hướng giải:** Đây là 20.000 requests/giây chỉ để hỏi tiến độ. Dùng floor/backoff/jitter, batch/list status API nếu phù hợp, quota, caching có revalidation hoặc push event bổ sung; không cho frontend poll vô hạn.

### Tình huống L — “Trạng thái succeeded nhưng file chưa đọc được”

DB ghi `succeeded` trước khi object storage upload hoàn tất.

**Hướng giải:** Phải đảm bảo **artifact đủ điều kiện đọc** trước khi công bố terminal success, hoặc công bố consistency delay có cơ chế phục hồi rõ. Trong profile ví dụ, commit kết quả/kiểm tra availability trước khi ghi `succeeded`.

## 22. Checklist thiết kế `202` và status resource

1. **Nhu cầu:** tác vụ có thực sự dài hoặc cần hàng đợi không, hay xử lý đồng bộ đơn giản hơn?
2. **Ý nghĩa acceptance:** `202` chỉ được trả sau sự kiện lưu bền nào? Khi API process crash thì phục hồi ra sao?
3. **Request validation:** authn/authz, schema, quota, idempotency được kiểm tra ở ingress như thế nào?
4. **Operation ID:** ai cấp, có ổn định, opaque và không dùng thay quyền không?
5. **Location/statusUrl:** có trỏ đúng operation resource, URI có được công bố và sử dụng nhất quán?
6. **Status GET:** trả HTTP `200` với snapshot kể cả job failed, có schema công khai và không tạo side effect?
7. **State machine:** queued/running/cancel_requested/succeeded/failed/cancelled có nghĩa và transition rõ?
8. **Tiến độ:** percent/unit/total/phase có đo đáng tin, có nullable và ước lượng khi cần?
9. **Kết quả:** result URL chỉ được công bố khi artifact đã commit và có thể đọc theo quyền?
10. **Lỗi:** lỗi request khởi tạo khác lỗi job về sau; code ổn định, không lộ nội bộ?
11. **Polling:** floor, `Retry-After`, backoff/jitter, deadline, cancellation và `429` có được công bố?
12. **Caching:** no-store hay private revalidation/ETag được chọn nhất quán với bảo mật?
13. **Idempotency:** cùng key trong caller/operation scope có cho cùng operation ID, và body mismatch bị từ chối?
14. **Concurrency:** unique claim, lease/fencing và dedup worker ngăn tạo job/result trùng?
15. **Durability:** operation store, outbox/broker và artifact có recovery sau crash/mất response?
16. **Cancellation:** yêu cầu hủy khác kết quả hủy, race/rollback/checkpoint được định nghĩa?
17. **Retention:** thời hạn key, operation, report và audit có rõ; `404`/`410` sau expiry theo chính sách?
18. **Security:** quyền theo tenant cho create/status/cancel/download; credential và signed URL được bảo vệ?
19. **Webhooks:** event có verify/dedup, có polling làm nguồn đối chiếu khi webhook mất?
20. **Consistency:** status read-after-acceptance, terminal result visibility và stale snapshot được cam kết trong giới hạn gì?
21. **Observability:** log/audit/metrics theo operation ID, status, độ dài queue, thời gian xử lý và failure rate không chứa secret?
22. **Kiểm thử:** có fault injection, mất response, crash sau commit, queue redelivery, tiến độ bất thường và truy cập chéo tenant?

## Ghi nhớ

**`202 Accepted` nghĩa là yêu cầu đã được chấp nhận để xử lý theo hợp đồng, không phải kết quả nghiệp vụ đã hoàn tất.** Một API tác vụ dài cần thêm **operation resource ổn định** để caller kiểm tra `queued/running/succeeded/failed/cancelled`, quan sát tiến độ khi có, đọc lỗi cuối và đến tài nguyên kết quả khi thực sự thành công.

Thiết kế đáng tin không dừng ở status code: **acceptance phải đủ bền để phục hồi, retry `POST` phải có idempotency, polling phải có giới hạn, worker phải chịu được message trùng và crash, cancel phải phản ánh trạng thái thật, kết quả phải được phân quyền và giữ theo retention rõ ràng**. Webhook có thể giảm nhu cầu hỏi liên tục nhưng không thay thế nguồn trạng thái có thể đối chiếu. Khi các điều kiện này được ghi trong API contract và kiểm thử bằng failure scenarios, consumer mới có thể khởi tạo, theo dõi và phục hồi một tác vụ dài mà không nhầm “đã nhận” với “đã xong”.
