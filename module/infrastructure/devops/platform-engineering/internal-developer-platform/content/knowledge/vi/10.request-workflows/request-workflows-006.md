# Lưu mã công việc và cho phép người dùng kiểm tra kết quả

Một lập trình viên gửi yêu cầu **“Cấp PostgreSQL cho dịch vụ”** trên Internal Developer Platform (IDP). API trả lời sau vài trăm mili giây, nhưng quá trình tạo database, thiết lập network, backup và đăng ký service catalog có thể kéo dài nhiều phút. Nếu giao diện chỉ hiện “Đã gửi” mà không cấp mã theo dõi, người dùng không biết công việc còn chạy hay đã thất bại; khi gặp timeout, họ có thể bấm “Tạo lại” và vô tình phát sinh tài nguyên trùng.

Trong module **`DEVOPS_INTERNAL_DEVELOPER_PLATFORM`**, IDP là một **sản phẩm nội bộ** để lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua các **lộ trình chuẩn (golden paths)**. Một phần thiết yếu của trải nghiệm là: **mỗi yêu cầu được tiếp nhận phải có định danh bền vững, trạng thái có thể tra cứu và kết quả có thể kiểm chứng**. Service catalog chứa thông tin về dịch vụ/tài nguyên, template quy định cách thực hiện, policy/guardrail kiểm soát tính hợp lệ, còn API và hệ thống workflow cung cấp đường theo dõi tiến độ.

Bài học trong chương **Quy trình yêu cầu** tập trung vào việc **lưu mã công việc và cho phép người dùng kiểm tra kết quả**: phân biệt các mã định danh, thiết kế API tạo và truy vấn yêu cầu, lưu trạng thái đáng tin, xử lý retry, bảo vệ quyền xem kết quả và tổ chức trải nghiệm portal/CLI. Các API và schema bên dưới là **ví dụ minh họa**, không phải chuẩn bắt buộc của một sản phẩm IDP cụ thể.

## 1. Vì sao phải lưu mã công việc?

Hành động tự phục vụ thường là **bất đồng bộ (asynchronous)**: API chỉ tiếp nhận và xếp lịch, còn công việc thật được xử lý sau đó bởi worker hoặc workflow engine. Có ít nhất bốn thời điểm khác nhau:

1. **Gửi yêu cầu:** người dùng xác thực và cung cấp đầu vào.
2. **Tiếp nhận hợp lệ:** backend kiểm tra quyền/chính sách, ghi một request record; nếu cần thì chuyển sang chờ duyệt.
3. **Thực thi:** workflow được tạo hoặc đưa vào hàng đợi; worker cấp tài nguyên qua nhiều bước.
4. **Hoàn tất:** hệ thống xác minh tài nguyên và postconditions, ghi kết quả cùng liên kết sử dụng.

Các thời điểm này có thể cách nhau lâu. Mã theo dõi cho phép người dùng hỏi **“Yêu cầu của tôi đang ở đâu?”**, còn đội nền tảng có thể truy tìm chính xác worker, tác động hạ tầng và nguyên nhân lỗi.

| Thiếu mã theo dõi | Có mã theo dõi bền vững |
|---|---|
| Người dùng gửi lại sau timeout vì không biết request đã được lưu chưa | Retry cùng khóa và tìm lại được yêu cầu cũ |
| Portal không hiển thị tiến độ ngoài spinner | Portal hiện chờ duyệt, đang chạy, thành công hoặc thất bại |
| Khó liên hệ log với tài nguyên | Request ID nối API, queue, worker và service catalog |
| Người hỗ trợ chỉ nhận mô tả “không tạo được DB” | Người hỗ trợ tra cứu theo mã và correlation ID |
| Có nguy cơ tạo tài nguyên trùng hoặc bỏ sót | Trạng thái/định danh hỗ trợ idempotency và đối soát |

**Nguyên tắc quan trọng:** HTTP `202 Accepted` có nghĩa hệ thống đã tiếp nhận yêu cầu để xử lý theo hợp đồng, **không có nghĩa tài nguyên đã sẵn sàng**. Phải có endpoint hoặc kênh sự kiện riêng để đọc kết quả cuối.

## 2. Phân biệt các mã định danh trong workflow

Không nên gọi mọi định danh là “job ID”, vì một yêu cầu nghiệp vụ có thể có nhiều job, nhiều lần thử hoặc nhiều tài nguyên.

| Định danh | Đại diện cho | Khi nào được tạo? | Tính ổn định |
|---|---|---|---|
| **`requestId`** | Một ý định tự phục vụ của người dùng | Khi API lưu request thành công | **Ổn định xuyên suốt** phê duyệt, queue, retry, kết quả |
| **`jobId`** | Một đơn vị thực thi của orchestrator | Khi request được phép tạo executable job | Ổn định trong một job; có thể có nhiều job/attempt theo thiết kế |
| **`stepId` / `attemptId`** | Bước hoặc lần chạy của job | Khi workflow chạy một bước hoặc thử lại | Thay đổi theo bước/lần thử |
| **`resourceId`** | Tài nguyên được tạo trong cloud/Kubernetes/catalog | Khi provider cấp phát hoặc đăng ký | Dùng để quản lý vòng đời tài nguyên |
| **`correlationId` / `traceId`** | Một chuỗi lời gọi/log/trace | Khi xử lý HTTP/event | Dùng điều tra, không thay cho request ID |
| **`Idempotency-Key`** | Ý định tạo yêu cầu mà client có thể gửi lại | Do client/SDK tạo trước khi gửi | Giữ nguyên khi retry **cùng một ý định** |

### 2.1. Vì sao nên lấy `requestId` làm mã người dùng theo dõi?

Giả sử `req_6201` yêu cầu cấp PostgreSQL nhưng cần chủ ngân sách phê duyệt. Trong thời gian chờ duyệt, **chưa có executable job**, nên `jobId` có thể là `null`. Sau khi được duyệt, nền tảng tạo `job_8801`. Nếu job bị mất worker và có các attempt mới, giao diện vẫn nên cho người dùng tra cứu **`req_6201`**.

Mối quan hệ điển hình:

~~~text
requestId = req_6201
  ├─ policy decision + approval record
  ├─ jobId = job_8801
  │    ├─ step: provision-database, attempts 1..2
  │    ├─ step: configure-access
  │    └─ step: register-catalog
  ├─ result.resourceId = pg_billing_dev_01
  └─ audit / correlationId / timestamps
~~~

Trong sản phẩm, có thể hiển thị **“Mã yêu cầu”** cho mọi trường hợp và **“Mã công việc”** khi có workflow kỹ thuật. Nếu thiết kế chỉ có một đơn vị công việc cho một request và dùng chung ID, phải công bố chính xác ngữ nghĩa thay vì ngầm giả định hai mã luôn bằng nhau.

### 2.2. Yêu cầu đối với định danh

- **Duy nhất trong phạm vi hệ thống:** nhiều tenant, môi trường và action không được vô tình dùng chung một mã.
- **Ổn định khi retry:** cùng request phải trở lại cùng `requestId`, không tạo request mới vì người dùng gửi lại.
- **Khó đoán nếu dùng làm URL công khai:** có thể dùng UUID hoặc định danh ngẫu nhiên; tuy nhiên **mã khó đoán không thay thế phân quyền**.
- **Không chứa bí mật:** tránh nhúng email, token, thông tin cá nhân, tên secret hoặc cấu hình nhạy cảm vào ID.
- **Được lưu bền vững:** bản ghi không mất khi API restart, queue gửi lại event hay worker crash.
- **Có quan hệ rõ với service catalog:** khi thành công, kết quả trả liên kết tới resource và owner xác thực được.

## 3. Vòng đời yêu cầu và kết quả có thể tra cứu

Mỗi request cần một **trạng thái hiện tại** và lý tưởng là có **lịch sử chuyển trạng thái**.

| Trạng thái minh họa | Diễn giải | `jobId` | Kết quả người dùng nhận |
|---|---|---|---|
| `PENDING_APPROVAL` | Đang chờ người có thẩm quyền xét duyệt | Chưa có | Vai trò duyệt, lý do, thời hạn |
| `QUEUED` | Đủ điều kiện thực thi, đã vào hàng đợi | Có thể có | Mã job, thời điểm vào queue |
| `RUNNING` | Worker đang thực hiện các bước | Có | Bước hiện tại, số lần thử, thời gian cập nhật |
| `SUCCEEDED` | Các điều kiện sau thực thi đã được kiểm chứng | Có | Resource ID, catalog URL, hướng dẫn truy cập |
| `FAILED` | Không hoàn tất theo hợp đồng workflow | Có hoặc chưa có | Mã lỗi, bước lỗi, khả năng thử lại, trạng thái cleanup |
| `CANCEL_REQUESTED` | Yêu cầu hủy đã được nhận, chưa xác nhận dừng | Có thể có | Trạng thái đang xử lý hủy |
| `CANCELLING` | Worker dừng/bù trừ những bước được phép | Có thể có | Tiến độ dọn dẹp |
| `CANCELLED` | Đã đạt tiêu chí hủy theo chính sách | Có thể có | Tác động còn lại và thông tin cleanup |
| `REJECTED` | Thiếu quyền, vi phạm chính sách hoặc bị từ chối duyệt | Thường chưa có | Lý do an toàn, hướng xử lý |
| `EXPIRED` | Yêu cầu chờ phê duyệt hoặc giữ chỗ quá thời hạn | Có thể chưa có | Lý do hết hạn, cách gửi yêu cầu mới |

Có thể bổ sung `RECEIVED`/`VALIDATING` trong quá trình admission, nhưng các trạng thái này không nhất thiết được lưu như một request đã tiếp nhận nếu API có thể từ chối trước khi commit. Tên trạng thái có thể khác ở từng IDP; điều quan trọng là **hợp đồng định nghĩa rõ lúc vào/ra, ý nghĩa và trạng thái kết thúc**.

### 3.1. Sơ đồ tra cứu xuyên vòng đời

~~~mermaid
flowchart TD
    A["Client gửi POST tự phục vụ"] --> B["Backend xác thực và kiểm tra policy"]
    B -->|Không đủ điều kiện| X["4xx/5xx + mã lỗi; không tạo job"]
    B -->|Chờ phê duyệt| P["Lưu requestId, PENDING_APPROVAL"]
    B -->|Cho phép tự động| Q["Lưu requestId và job/outbox, QUEUED"]
    P -->|Duyệt hợp lệ + kiểm tra lại| Q
    P -->|Từ chối / quá hạn / hủy| T["Terminal: REJECTED/EXPIRED/CANCELLED"]
    Q --> R["Worker thực hiện; RUNNING"]
    R -->|Đạt postconditions| S["SUCCEEDED + resourceId + catalog"]
    R -->|Lỗi cuối cùng| F["FAILED + lỗi + cleanup"]
    R -->|Yêu cầu hủy| C["CANCEL_REQUESTED/CANCELLING"]
    C -->|Đạt tiêu chí hủy| T2["CANCELLED + cleanup"]
    C -->|Không thể hoàn tất phục hồi| F
    G["GET /v1/requests/:requestId"] -.-> P
    G -.-> Q
    G -.-> R
    G -.-> S
    G -.-> F
    G -.-> T
    G -.-> T2
~~~

**GET là thao tác chỉ đọc**: gọi nhiều lần để theo dõi không tự tạo job, không thực hiện retry cấp phát và không thay đổi trạng thái nghiệp vụ. Nếu cần retry hoặc hủy, phải sử dụng một **hành động API riêng** có phân quyền và điều kiện cụ thể.

## 4. Thiết kế API: tạo yêu cầu và trả mã ngay khi đã lưu bền vững

Giả sử IDP cung cấp action `database.postgresql.provision`. Người dùng gọi:

~~~http
POST /v1/actions/database.postgresql.provision/requests
Authorization: Bearer <access-token>
Idempotency-Key: 7383b44c-c36b-4ca1-9fd9-b13547df018f
Content-Type: application/json

{
  "serviceId": "billing-api",
  "environment": "dev",
  "resourceName": "billing-report-db",
  "plan": "small"
}
~~~

API kiểm tra authentication, authorization theo service và môi trường, input schema, policy, quota và các điều kiện cần thiết. Khi quyết định cho phép, backend **ghi request và ý định thực thi** trước khi trả về:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_6201
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_6201",
  "jobId": "job_8801",
  "status": "QUEUED",
  "statusUrl": "/v1/requests/req_6201",
  "submittedAt": "2026-12-01T09:00:00Z"
}
~~~

`Location` giúp client biết nơi tra cứu request. `statusUrl` có thể được trả thêm để SDK sử dụng trực tiếp; nếu trả URL tuyệt đối, phải sử dụng host đáng tin từ cấu hình server, tránh xây URL từ header chưa kiểm chứng. `Cache-Control: no-store` là lựa chọn hợp lý khi phản hồi chứa trạng thái hoặc metadata nội bộ nhạy cảm.

**Điều kiện để trả `202`:** server đã lưu bền vững mã request cùng trạng thái và ý định xử lý tương ứng. Không trả thành công khi job mới nằm trong bộ nhớ tiến trình và có thể mất ngay nếu API restart.

### 4.1. Yêu cầu cần duyệt vẫn có mã theo dõi

Ví dụ thay `environment` thành `staging` và `plan` thành `medium`, khiến policy yêu cầu phê duyệt:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req_6202
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_6202",
  "jobId": null,
  "status": "PENDING_APPROVAL",
  "statusUrl": "/v1/requests/req_6202",
  "approval": {
    "reasonCode": "STAGING_COST_APPROVAL",
    "approverRole": "service-budget-owner",
    "expiresAt": "2026-12-02T09:00:00Z"
  }
}
~~~

Vẫn có `requestId` dù chưa có `jobId`. Sau khi duyệt và kiểm tra lại quyền, policy, quota, hệ thống mới phát hành executable job và cập nhật bản ghi request. Không cho người dùng nhận một mã mới khiến họ mất lịch sử từ thời điểm chờ duyệt.

### 4.2. Phản hồi bị từ chối trước khi tiếp nhận

Nếu người dùng không có quyền với dịch vụ hoặc đầu vào sai, API có thể trả lỗi thay vì tạo request có thể thực thi:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "SERVICE_NOT_AUTHORIZED",
    "message": "Bạn không có quyền yêu cầu thao tác này với dịch vụ đã chọn.",
    "correlationId": "corr_7612"
  }
}
~~~

`correlationId` giúp đội hỗ trợ tìm log cho lần gọi bị từ chối, khi chưa tồn tại `requestId`. Mã lỗi và thông báo phải được thiết kế để không tiết lộ thông tin tài nguyên của tenant khác. Một số sản phẩm chọn lưu **rejected request record** để kiểm toán; khi đó phải tách nó khỏi **executable job** và công bố rõ cách tra cứu.

## 5. Thiết kế API tra cứu trạng thái và kết quả

Đường truy vấn chính nên ổn định theo request:

~~~http
GET /v1/requests/req_6201
Authorization: Bearer <access-token>
Accept: application/json
~~~

Backend kiểm tra người gọi có quyền **xem request này** trước khi trả dữ liệu. Đây là quyền riêng với quyền **tạo** tài nguyên: người từng có quyền tạo có thể đã bị thu hồi; người quản lý mới có thể được phép xem thông tin phù hợp.

### 5.1. Khi đang chạy

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "req_6201-v7"

{
  "requestId": "req_6201",
  "actionId": "database.postgresql.provision",
  "serviceId": "billing-api",
  "status": "RUNNING",
  "statusVersion": 7,
  "isTerminal": false,
  "job": {
    "jobId": "job_8801",
    "currentStep": "configure-network",
    "completedSteps": 2,
    "totalSteps": 5,
    "attempt": 1
  },
  "submittedAt": "2026-12-01T09:00:00Z",
  "startedAt": "2026-12-01T09:00:15Z",
  "updatedAt": "2026-12-01T09:02:20Z",
  "links": {
    "self": "/v1/requests/req_6201"
  }
}
~~~

`ETag` minh họa mã phiên bản biểu diễn để client có thể hỏi có thay đổi hay không. Nếu server trả `Cache-Control: no-store` và xử lý `If-None-Match`, cần triển khai **đánh giá điều kiện trên biểu diễn được bảo vệ**, không trông chờ cache công cộng. `statusVersion` tăng khi dữ liệu trạng thái thay đổi và hỗ trợ chống event đến sai thứ tự.

### 5.2. Khi thành công

Chỉ ghi `SUCCEEDED` khi các **postconditions** của golden path được kiểm chứng: database sẵn sàng, network và quyền đúng, backup theo chuẩn, owner được gắn và bản ghi đã xuất hiện trong catalog.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "requestId": "req_6201",
  "status": "SUCCEEDED",
  "statusVersion": 12,
  "isTerminal": true,
  "result": {
    "resourceId": "pg_billing_report_dev",
    "environment": "dev",
    "catalogUrl": "/catalog/resources/pg_billing_report_dev",
    "endpointRef": "catalog://resources/pg_billing_report_dev",
    "credentialRef": "secret://billing-api/dev/report-db"
  },
  "finishedAt": "2026-12-01T09:06:45Z"
}
~~~

**`credentialRef` chỉ là tham chiếu**, không phải mật khẩu, token hay secret được trả thẳng. Khi người dùng mở resource từ catalog, hệ thống tiếp tục phân quyền theo danh tính hiện tại. Nếu tạo tài nguyên thành công nhưng không đăng ký catalog được và đăng ký catalog là postcondition bắt buộc, request chưa được báo `SUCCEEDED`.

### 5.3. Khi thất bại

~~~json
{
  "requestId": "req_6203",
  "status": "FAILED",
  "isTerminal": true,
  "job": {
    "jobId": "job_8803",
    "failedStep": "register-catalog"
  },
  "error": {
    "code": "CATALOG_REGISTRATION_FAILED",
    "message": "Chưa thể hoàn tất đăng ký tài nguyên vào catalog.",
    "retryable": false,
    "correlationId": "corr_6203"
  },
  "cleanup": {
    "status": "PENDING",
    "affectedResourceRefs": ["cloud://postgres/pg-billing-6203"]
  },
  "nextAction": "Theo dõi tiến độ khắc phục hoặc liên hệ đội nền tảng."
}
~~~

`FAILED` không đồng nghĩa tài nguyên không tồn tại. Worker có thể đã tạo database rồi lỗi ở bước catalog. Do đó kết quả phải chỉ rõ tài nguyên bị ảnh hưởng, `cleanup.status` và phương án xử lý. `retryable=false` trong ví dụ nghĩa là không nên bấm **tạo mới** lại một cách mù quáng; đội vận hành vẫn có thể phục hồi bằng workflow riêng.

### 5.4. Khi bị hủy

~~~json
{
  "requestId": "req_6204",
  "status": "CANCELLED",
  "isTerminal": true,
  "cancelledAt": "2026-12-01T09:08:00Z",
  "cleanup": {
    "status": "SUCCEEDED",
    "affectedResourceRefs": []
  }
}
~~~

Nếu người dùng vừa bấm hủy nhưng workflow chưa dừng, API nên trả `CANCEL_REQUESTED` hoặc `CANCELLING`; không vội trả `CANCELLED`. Tên trạng thái kết thúc phải phản ánh đúng tiêu chí dừng và tác động còn lại theo hợp đồng.

### 5.5. Quy tắc HTTP nên nhất quán

| Tình huống | HTTP minh họa | Nghĩa đối với client |
|---|---|---|
| Tạo request đã lưu và xử lý bất đồng bộ | `202 Accepted` + `Location` | Nhận `requestId` để tra cứu |
| GET một request đang chạy hoặc đã kết thúc | `200 OK` | Đọc `status` trong JSON |
| GET với validator và biểu diễn chưa thay đổi | `304 Not Modified` | Giữ dữ liệu đã có theo hợp đồng cache có điều kiện |
| Chưa đăng nhập hoặc token không hợp lệ | `401 Unauthorized` | Xác thực lại |
| Không được xem request | `403 Forbidden` hoặc `404 Not Found` để che giấu | Không hiển thị thông tin nhạy cảm |
| Request thực sự không tồn tại | `404 Not Found` | Kiểm tra ID hoặc khoảng thời gian lưu trữ |
| Kết quả đã hết thời hạn lưu và hệ thống còn biết ID từng tồn tại | `410 Gone` nếu contract hỗ trợ | Không thể tra cứu bản ghi cũ theo endpoint này |
| Quá nhiều lần poll | `429 Too Many Requests` | Giảm tần suất, tôn trọng `Retry-After` |
| Nguồn trạng thái tạm thời không khả dụng | `503 Service Unavailable` | Retry có giới hạn và jitter |

Một request có `status=FAILED` thường vẫn được trả qua **`GET 200 OK`** vì thao tác **truy vấn trạng thái thành công**, còn công việc nền đã thất bại. Không biến mọi trạng thái `FAILED` thành HTTP `500`; nếu làm vậy, client không phân biệt được lỗi của GET với kết quả nghiệp vụ.

## 6. Lưu request, job và kết quả trong kho bền vững

Để người dùng tra cứu sau khi API/worker khởi động lại, cần lưu ít nhất **bản ghi trạng thái hiện tại**, **mã request ổn định**, **liên kết job/tài nguyên**, và **lịch sử cần thiết để điều tra**.

Mô hình dữ liệu gợi ý:

| Thành phần | Trường tiêu biểu | Mục đích |
|---|---|---|
| `self_service_requests` | request ID, tenant, actor, action/version, service, status/version, thời điểm | Bản ghi chính cho GET |
| `workflow_jobs` | job ID, request ID, engine run ID, attempt, state | Theo dõi tác vụ kỹ thuật |
| `request_transitions` | event ID, request ID, from/to, actor, reason, timestamp | Audit và tái dựng tiến trình |
| `request_results` | request ID, resource refs, postconditions, error/cleanup | Kết quả cuối hoặc trung gian cần giữ |
| `outbox_events` | event ID, request ID, loại event, thời điểm publish | Gửi queue đáng tin sau commit |
| `idempotency_records` | scope, key, fingerprint, request ID, expiry | Gửi lại cùng ý định trả đúng mã cũ |

Trong PostgreSQL, một schema **rút gọn** có thể như sau:

~~~sql
CREATE TABLE self_service_requests (
    request_id      uuid PRIMARY KEY,
    tenant_id       text NOT NULL,
    requested_by    text NOT NULL,
    action_id       text NOT NULL,
    action_version  integer NOT NULL,
    service_id      text NOT NULL,
    status          text NOT NULL,
    status_version  bigint NOT NULL DEFAULT 1,
    submitted_at    timestamptz NOT NULL DEFAULT now(),
    started_at      timestamptz,
    finished_at     timestamptz,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE workflow_jobs (
    job_id          uuid PRIMARY KEY,
    request_id      uuid NOT NULL REFERENCES self_service_requests(request_id),
    engine_run_ref  text,
    attempt         integer NOT NULL DEFAULT 1,
    status          text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE request_results (
    request_id      uuid PRIMARY KEY
                    REFERENCES self_service_requests(request_id),
    result_data     jsonb,
    error_data      jsonb,
    cleanup_status  text,
    recorded_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE request_transitions (
    event_id        uuid PRIMARY KEY,
    request_id      uuid NOT NULL REFERENCES self_service_requests(request_id),
    version         bigint NOT NULL,
    from_status     text,
    to_status       text NOT NULL,
    reason_code     text,
    occurred_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (request_id, version)
);

CREATE TABLE outbox_events (
    event_id        uuid PRIMARY KEY,
    request_id      uuid NOT NULL REFERENCES self_service_requests(request_id),
    event_type      text NOT NULL,
    payload         jsonb NOT NULL,
    published_at    timestamptz
);

CREATE INDEX idx_requests_tenant_user_time
    ON self_service_requests(tenant_id, requested_by, submitted_at DESC);
~~~

Schema minh họa chưa có đủ constraint cho mọi trạng thái, retention, RBAC, index và cơ chế mã hóa/lọc trường nhạy cảm. Trong hệ thống thật, cần bổ sung chính sách migration, backup, high availability và partition nếu lượng request lớn.

**Không mặc định `requestId` là khóa duy nhất của job**: một request có thể có nhiều attempt hoặc job con. Nếu muốn ánh xạ một request–một executable job, thêm ràng buộc phù hợp với mô hình thực tế, thay vì để thiết kế ngầm hiểu.

### 6.1. Đảm bảo mã được lưu trước khi trả response

Lưu ý hai lỗi thường gặp:

~~~text
Lỗi A: API phát message rồi mới ghi request.
        Worker có thể chạy trước, GET không tìm thấy mã.

Lỗi B: API ghi request nhưng crash trước khi publish message.
        GET thấy QUEUED mãi mãi, job chưa từng được thực thi.
~~~

Một giải pháp là **transactional outbox**:

1. Trong cùng transaction, ghi request record, job hoặc intent thực thi và outbox event.
2. Commit transaction trước khi trả `202 Accepted`.
3. Outbox publisher gửi event sang broker, rồi ghi nhận tiến độ publish.
4. Worker nhận event và kiểm tra job record hợp lệ trước khi thực thi.
5. Có reconciler phát hiện outbox chưa publish hoặc request ở `QUEUED` quá lâu.

Transactional outbox giúp bảo đảm **ý định gửi job được ghi bền vững cùng request**. Broker có thể phát event lặp, nên worker phải idempotent. Nó không tạo một giao dịch nguyên tử xuyên cloud provider; nếu worker tạo tài nguyên rồi crash, cần dùng provider token/định danh ổn định và đối soát trạng thái ngoài.

### 6.2. Worker cập nhật trạng thái theo phiên bản

Worker không nên tùy ý ghi đè `status`, đặc biệt khi một người dùng đang hủy request hoặc event cũ đến muộn. Có thể dùng optimistic concurrency:

~~~sql
UPDATE self_service_requests
SET status = 'RUNNING',
    status_version = status_version + 1,
    started_at = COALESCE(started_at, NOW()),
    updated_at = NOW()
WHERE request_id = :request_id
  AND status = 'QUEUED'
  AND status_version = :expected_version;
~~~

Nếu **số dòng cập nhật bằng 0**, worker phải đọc lại request và xác định bước tiếp theo, không gượng ép trạng thái. Khi ghi transition và outbox event, cần gói các thay đổi liên quan trong giao dịch nhất quán.

Một request đã `SUCCEEDED`, `FAILED` hoặc `CANCELLED` theo hợp đồng terminal không được quay lại `RUNNING` chỉ vì message bị phát lại. Để phục hồi có thể thiết kế action/recovery riêng, với attempt và audit rõ ràng.

## 7. Idempotency: gửi lại yêu cầu vẫn nhận cùng mã

Tình huống:

~~~text
09:00:00 Client POST với Idempotency-Key=K
09:00:01 Server commit requestId=req_6201
09:00:02 Response HTTP 202 bị mất trên mạng
09:00:03 Client retry POST với cùng key và payload
09:00:04 Server trả requestId=req_6201, không tạo req_6205
~~~

**Idempotency-Key** giúp client nhận lại mã request khi không biết lần gửi trước đã thành công hay chưa. Hợp đồng nên xác định:

- **Scope:** ví dụ tenant + actor + action + key, hoặc phạm vi ổn định khác được công bố.
- **Fingerprint:** hash payload đã chuẩn hóa, bao gồm action version, service, môi trường và các đầu vào ảnh hưởng kết quả.
- **Cùng scope/key và fingerprint:** trả cùng request ID, trạng thái hiện tại hoặc response gốc theo chính sách API.
- **Cùng scope/key nhưng fingerprint khác:** trả `409 IDEMPOTENCY_KEY_REUSED`.
- **Unique constraint tại database:** ngăn hai request đồng thời cùng tạo hai record.
- **TTL hợp lý:** giữ khóa đủ lâu cho workflow chờ duyệt/chạy và thời gian retry dự kiến.

Ngay cả khi key đã hết TTL, tài nguyên vẫn có thể tồn tại. Vì thế cần thêm **ràng buộc duy nhất của tài nguyên logic** và đối soát với service catalog/cloud; idempotency key không thay thế việc kiểm tra hai request khác key cùng muốn tạo một tài nguyên.

Khi trả request cũ, API vẫn phải xác thực/phân quyền **quyền xem kết quả**. Biết hoặc đoán được key không được xem là bằng chứng cho phép đọc thông tin của người khác.

## 8. Polling: người dùng kiểm tra tiến độ mà không làm quá tải nền tảng

Cách đơn giản nhất để theo dõi request là client gọi `GET /v1/requests/:requestId` định kỳ. Nhưng nếu mọi portal tab gọi mỗi 200 ms, hệ thống trạng thái sẽ chịu tải lớn khi hàng nghìn người cùng sử dụng.

### 8.1. Quy tắc polling phù hợp

- **Bắt đầu sau khi nhận `202` và lưu request ID**; không tạo thêm POST cho cùng ý định.
- **Dùng khoảng chờ hợp lý**, ví dụ vài giây ở workflow thông thường; có thể tăng dần nếu chưa có thay đổi.
- **Thêm jitter** để các client không cùng dồn truy vấn vào một thời điểm.
- **Tôn trọng `Retry-After`** nếu API trả `429` hoặc `503` cùng gợi ý thời gian.
- **Không tăng tốc vô hạn** khi lỗi mạng; retry có giới hạn, backoff và chỉ số theo dõi.
- **Dừng polling khi terminal:** `SUCCEEDED`, `FAILED`, `CANCELLED`, `REJECTED`, `EXPIRED` theo hợp đồng.
- **Dừng/giảm tần suất khi giao diện ẩn**, và tiếp tục bằng GET khi người dùng quay lại.
- **Không xem timeout của GET là job thất bại**; nó chỉ là lỗi tra cứu tạm thời.

Một thuật toán giả:

~~~text
trackRequest(requestId):
    delay = 2 seconds

    loop:
        response = GET /v1/requests/{requestId}
        if response == 200:
            render(response.status, response.progress, response.result)
            if response.isTerminal:
                stop
            delay = chooseDelayWithJitter(response.status, delay)
        else if response == 304:
            delay = chooseDelayWithJitter(previousStatus, delay)
        else if response == 429 or response == 503:
            delay = respectRetryAfterOrBackoff(response, delay)
        else if response == 401:
            askForReauthentication()
            stop
        else if response == 403 or response == 404 or response == 410:
            showAccessOrRetentionMessage()
            stop
        else:
            showTemporaryStatusError()
            delay = boundedBackoff(delay)

        wait(delay)
~~~

Đây là pseudocode, không phải ứng dụng hoàn chỉnh. Thời gian poll phải cân đối với SLO, tải API và nhu cầu trải nghiệm: action cấp namespace nhanh có thể cần nhịp khác với yêu cầu chờ duyệt nhiều giờ.

### 8.2. Có thể tối ưu bằng ETag/conditional GET

Nếu API trả:

~~~http
HTTP/1.1 200 OK
ETag: "req_6201-v7"
Cache-Control: private, no-cache
Content-Type: application/json
~~~

client có thể gửi:

~~~http
GET /v1/requests/req_6201
Authorization: Bearer <access-token>
If-None-Match: "req_6201-v7"
~~~

Nếu biểu diễn không đổi, server có thể trả `304 Not Modified` (không body) và client giữ dữ liệu đã có. `private, no-cache` ở ví dụ cho phép private cache lưu biểu diễn nhưng buộc revalidate trước khi dùng lại; với dữ liệu nhạy cảm hơn, tổ chức có thể chọn `no-store` và không dựa vào cơ chế cache này. **Không được để cache công cộng lưu kết quả request nội bộ**, và server vẫn phải phân quyền trước khi quyết định trả `304`.

`statusVersion`/ETag nên thay đổi khi **bất kỳ trường hiển thị quan trọng** nào thay đổi, không chỉ khi tên trạng thái đổi. Nếu progress tăng nhưng ETag giữ nguyên, client có thể không thấy cập nhật.

### 8.3. Polling hay push notification?

| Cơ chế | Điểm mạnh | Giới hạn |
|---|---|---|
| **Polling GET** | Dễ tích hợp portal, CLI, script; khôi phục được sau mất mạng | Tăng lượng request, có độ trễ theo chu kỳ |
| **Server-Sent Events (SSE)** | Portal nhận cập nhật gần thời gian thực, đơn giản cho một chiều | Cần quản lý kết nối, resume và phân quyền |
| **WebSocket** | Tương tác hai chiều nếu sản phẩm thực sự cần | Phức tạp hơn về kết nối, scale và bảo mật |
| **Webhook/event notification** | Phù hợp tích hợp automation và hệ thống ngoài portal | Cần xác minh người nhận, chữ ký, retry, dedup và bảo vệ nội dung |

Dù dùng push, **GET vẫn nên là nguồn xác minh trạng thái hiện tại**. Sau mất mạng hoặc reconnect, client lấy snapshot mới rồi xử lý event tiếp theo; không tự kết luận công việc thất bại vì bỏ lỡ một notification.

## 9. Phân quyền khi đọc mã và kết quả

Mã request thường xuất hiện trong URL, log hỗ trợ hoặc thông báo. Vì vậy phải coi `requestId` là **định danh**, không phải secret hoặc giấy phép truy cập.

### 9.1. Tránh lỗ hổng đọc chéo đối tượng (IDOR)

Một API nguy hiểm:

~~~text
GET /v1/requests/req_6201
-> SELECT * FROM requests WHERE request_id = 'req_6201'
-> trả toàn bộ bản ghi cho bất kỳ ai đoán được ID
~~~

Một API an toàn cần:

1. Xác thực người gọi qua IdP/token phù hợp.
2. Tra cứu request trong **tenant/phạm vi** người dùng được phép xem.
3. Kiểm tra quan hệ owner/service, role hỗ trợ hoặc chính sách chia sẻ cụ thể.
4. Chỉ trả trường phù hợp với quyền hiện tại; dữ liệu nhạy cảm có thể cần lọc hoặc không trả.
5. Audit những truy vấn nhạy cảm; áp dụng rate limit để hạn chế dò quét ID.

Có thể dùng `403` hoặc `404` để che giấu tồn tại của request ngoài quyền, theo chính sách sản phẩm. Không đưa tên dịch vụ bí mật, email người duyệt hay ID tài nguyên nhạy cảm trong thông báo lỗi cho người không được phép.

### 9.2. Quyền xem request, job và resource khác nhau

- Người gửi có thể được xem trạng thái request, nhưng chưa chắc được xem toàn bộ log kỹ thuật của worker.
- Service owner có thể được xem request liên quan tới dịch vụ dù không phải người tạo, tùy policy.
- Đội nền tảng có thể có quyền tra cứu audit/log phục vụ hỗ trợ, phải được kiểm soát và truy vết.
- Người xem request `SUCCEEDED` không tự động có quyền lấy secret hoặc kết nối database; catalog và secret manager phải **phân quyền độc lập**.

Không đưa access token, giá trị credential, private key, chuỗi kết nối chứa mật khẩu hoặc payload nhạy cảm vào kết quả/notification.

## 10. Thiết kế lưu trạng thái khi worker có thể crash hoặc event đến trùng

Mã request chỉ hữu ích nếu trạng thái được cập nhật đúng. Hệ thống phân tán thường gặp **event lặp, cập nhật sai thứ tự và tác động đã xảy ra nhưng callback bị mất**.

### 10.1. Không được chỉ dựa vào trạng thái của queue

Một message bị queue xóa sau khi được ack không phải bản ghi lịch sử cho người dùng. Cần lưu request state tại **persistent store** riêng; workflow engine có thể lưu execution state chi tiết nhưng API phải có cách truy cập ổn định, kể cả khi engine chạy lại hoặc chuyển phiên bản.

Nếu worker crash sau khi cloud tạo database nhưng trước khi ghi `resourceId`, reconciler nên tìm tài nguyên theo provider idempotency token, tên/label và owner đáng tin, sau đó cập nhật request. Không phát job tạo database mới bằng định danh mới chỉ vì GET còn thấy `RUNNING`.

### 10.2. Chống event đến sai thứ tự

Giả sử có hai event:

~~~text
E1: request RUNNING, version = 7
E2: request SUCCEEDED, version = 12

Broker truyền E2 trước rồi E1.
~~~

Portal phải ưu tiên snapshot/version mới hơn. Backend cần lưu version tăng đơn điệu và chỉ chấp nhận **chuyển trạng thái hợp lệ** bằng cập nhật có điều kiện. Một event cũ không được làm request từ `SUCCEEDED` trở về `RUNNING`.

### 10.3. Yêu cầu bị kẹt

Cần có watchdog/reconciler tìm những request:

- `PENDING_APPROVAL` đã qua hạn nhưng chưa xử lý `EXPIRED`.
- `QUEUED` lâu bất thường vì outbox chưa publish hoặc worker hết capacity.
- `RUNNING` không có heartbeat/tiến độ trong ngưỡng cho phép.
- `FAILED` hoặc `CANCELLED` nhưng `cleanup.status` vẫn `PENDING` lâu.
- `SUCCEEDED` mà resource không có trong service catalog như hợp đồng đã cam kết.

Watchdog **không được coi mất heartbeat là bằng chứng tài nguyên chưa được tạo**. Trước khi retry hoặc chuyển `FAILED`, kiểm tra workflow/provider state và tác động dở dang. Nếu kết quả chưa thể biết chắc, giữ trạng thái/chi tiết phục hồi minh bạch và gửi cảnh báo vận hành.

## 11. Quản lý thời gian lưu và khả năng truy vấn lịch sử

API cần công bố **retention** cho request và kết quả. Một request có thể hoàn thành sau vài phút nhưng vẫn cần tra cứu nhiều ngày để hỗ trợ, kiểm toán hoặc đối soát chi phí.

| Dữ liệu | Yêu cầu giữ lại | Khi hết hạn |
|---|---|---|
| Bản ghi request và trạng thái cuối | Đủ cho nhu cầu người dùng, vận hành và audit | Archive hoặc xóa theo chính sách, có thông báo tra cứu phù hợp |
| Idempotency key lookup | Đủ dài cho retry/approval/workflow dự kiến | Key có thể hết hiệu lực nhưng target uniqueness vẫn cần bảo vệ |
| Job logs/trace | Đủ để điều tra sự cố, có kiểm soát nhạy cảm | Tổng hợp/expire theo policy log |
| Resource record trong catalog | Trong suốt vòng đời tài nguyên | Chỉ xóa/đánh dấu retired theo quy trình resource lifecycle |
| Audit trail phê duyệt và thay đổi | Theo nghĩa vụ quản trị nội bộ | Lưu bảo vệ hoặc archive có kiểm soát |

Một lựa chọn là sau khi hết retention, `GET` trả `410 Gone` nếu hệ thống còn biết request đã tồn tại và policy cho tiết lộ điều đó; nếu record đã xóa hoàn toàn thì `404` thường hợp lý hơn. Client cần được thông báo trước về thời gian tra cứu kết quả, tránh phụ thuộc mã request vô thời hạn.

**Không xóa tài nguyên thật chỉ vì request record hết hạn.** Vòng đời tài nguyên, backup và chính sách dọn dẹp phải được điều phối riêng.

## 12. Trải nghiệm người dùng trên portal, CLI và service catalog

### 12.1. Portal

Sau khi người dùng gửi yêu cầu, portal nên hiển thị ngay **mã request có thể sao chép**, trạng thái, đường dẫn theo dõi và mô tả rõ “đang xử lý” thay vì spinner vô hạn. Khi mở lại trang hoặc đổi thiết bị, người dùng tra cứu trong **“Yêu cầu của tôi”** hoặc trang service tương ứng.

| Thời điểm | Nội dung giao diện |
|---|---|
| `PENDING_APPROVAL` | Lý do cần duyệt, vai trò approver, hạn và quyền hủy |
| `QUEUED` | Mã request, thời điểm đã nhận, thông tin đang chờ worker |
| `RUNNING` | Bước đang chạy, cập nhật gần nhất, trạng thái retry |
| `SUCCEEDED` | Link tài nguyên trong catalog, cách sử dụng, owner và thời hạn |
| `FAILED` | Mã lỗi, phần đã tạo, trạng thái cleanup và hướng hỗ trợ |
| `CANCEL_REQUESTED` | Đã ghi nhận yêu cầu hủy, công việc có thể còn chạy |
| `CANCELLED` | Đã hủy theo tiêu chí và tình trạng tài nguyên còn lại |

Giao diện có thể cho phép **Copy request ID** và link deep-link; không nên hiển thị mật khẩu/secret trong toast hoặc bảng lịch sử. Cần có cách tìm theo service, action, thời gian, trạng thái và người yêu cầu trong phạm vi quyền đọc cho phép.

### 12.2. CLI

CLI có thể trả một thông báo dễ dùng:

~~~text
$ idp database create --service billing-api --env dev --plan small
Accepted request: req_6201
Job: job_8801
Track: https://idp.example.internal/requests/req_6201

$ idp request get req_6201
Status: RUNNING
Current step: configure-network
Updated: 2026-12-01T09:02:20Z

$ idp request wait req_6201
Status: SUCCEEDED
Resource: pg_billing_report_dev
Catalog: /catalog/resources/pg_billing_report_dev
~~~

Đây là **lệnh giả định**, không phải CLI thực đã tồn tại. Chế độ `wait` nên dựa vào GET/polling có backoff, hỗ trợ timeout phía client và giữ lại request ID khi hết thời gian chờ. **Timeout của CLI không được kích hoạt tạo lại tài nguyên**. Nếu CLI hỗ trợ xuất JSON, các trường `requestId`, `status` và `result` nên ổn định cho automation.

### 12.3. Service catalog

Service catalog là nơi người dùng tìm **dịch vụ và tài nguyên sau khi cấp phát**, còn request API cho biết **lộ trình tạo tài nguyên**. Hai nơi nên liên kết với nhau:

- Từ trang service: xem danh sách request liên quan (theo quyền).
- Từ request `SUCCEEDED`: mở resource trong catalog.
- Từ catalog resource: xem request/job đã tạo hoặc thay đổi resource đó để hỗ trợ truy vết.
- Khi catalog chậm đồng bộ: hiển thị trạng thái phù hợp và không tuyên bố postcondition catalog đã đạt nếu chưa kiểm chứng.

Mối liên kết này biến self-service thành trải nghiệm trọn vẹn: **yêu cầu → tiến độ → kết quả → quản lý vòng đời tài nguyên**.

## 13. Quan sát và đo chất lượng tra cứu kết quả

Nền tảng cần theo dõi cả **độ tin cậy của công việc** lẫn **độ tin cậy của cơ chế tra cứu**.

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Tỷ lệ POST nhận `202` kèm request ID bền vững | Có yêu cầu nào đã được nhận nhưng không thể theo dõi không? |
| Thời gian POST → request record có thể GET | Người dùng thấy trạng thái nhanh đến đâu? |
| Độ trễ cập nhật worker → GET | Tiến độ hiển thị có bị cũ không? |
| p50/p95 từ `QUEUED` đến `RUNNING` và `SUCCEEDED` | Workflow chậm ở hàng đợi hay lúc chạy? |
| Tỷ lệ `FAILED` theo action/template version | Golden path nào cần cải tiến? |
| Số request `QUEUED/RUNNING` quá ngưỡng | Có job bị thất lạc hoặc worker kẹt không? |
| Tỷ lệ retry cùng Idempotency-Key trả lại request cũ | Đã ngăn được bao nhiêu yêu cầu trùng? |
| Lượng poll GET, `304`, `429` và lỗi `503` | API tra cứu có chịu tải hợp lý không? |
| Số cleanup `PENDING/FAILED` | Có tài nguyên dở dang cần giải quyết không? |
| Tỷ lệ link kết quả mở được trong catalog | Người dùng có thực sự sử dụng được kết quả không? |

Log và audit nên có `requestId`, `jobId`, `correlationId`, `actionId`, `serviceId`, actor/tenant theo quyền, phiên bản policy/template, thay đổi trạng thái, lỗi và thời điểm. Không log token hoặc secret. Thiết kế truy vấn nên hỗ trợ tìm theo mã mà không cần phát tán thông tin nhạy cảm qua kênh hỗ trợ.

Để đo **trải nghiệm nhà phát triển**, kết hợp telemetry với khảo sát: người dùng có tìm được mã yêu cầu không, có biết khi nào cần hành động không, có gặp trạng thái “đang chạy mãi” không, và có phải liên hệ Platform Team để biết kết quả không.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Trả `202` nhưng không trả mã theo dõi | Người dùng không biết tra cứu ở đâu | Trả `requestId` và `Location` |
| Lưu mã chỉ trong bộ nhớ API | Restart làm mất yêu cầu | Persistent store và transaction |
| Chỉ có `jobId`, không có request ID trước approval | Người dùng mất dấu yêu cầu chờ duyệt | Dùng request ID ổn định xuyên vòng đời |
| Client timeout rồi tạo key mới | Tạo thêm request/job và tài nguyên | Retry cùng Idempotency-Key |
| GET trạng thái gây retry/cấp phát | Polling tạo tác động nghiệp vụ | GET thuần đọc, retry là action riêng |
| Dùng HTTP `500` cho request có `status=FAILED` | Khó phân biệt lỗi truy vấn và lỗi công việc | GET `200` cùng trạng thái/lỗi nghiệp vụ |
| Không phân quyền GET theo object | Rò rỉ thông tin request tenant khác | Authorization cho từng request |
| Trả password trong `result` | Rò rỉ secret qua browser/log/cache | Chỉ trả credential reference |
| Worker ghi trạng thái không có version/guard | Event cũ ghi đè terminal state | CAS/version và state machine |
| Queue ack nhưng không lưu result | Không có kết quả bền vững | Persist state/result, outbox và reconciliation |
| Giao diện poll cực nhanh không backoff | Tải lớn và rate limit | Delay hợp lý, jitter, `Retry-After` |
| Coi `SUCCEEDED` là “script trả exit 0” | Resource chưa sẵn sàng | Kiểm chứng postconditions |
| `FAILED` không nói rõ tài nguyên đã tạo một phần | Rò rỉ tài nguyên và chi phí | Lưu affected resource/cleanup |
| Xóa request khi hết TTL key | Mất lịch sử và liên kết resource | Tách retention request, key, catalog |

## 15. Tiêu chí chấp nhận và bộ kiểm thử

Bộ kiểm thử phải xác nhận **có mã ổn định, GET phản ánh đúng trạng thái thực, và việc theo dõi không tạo thêm tác động**.

| Tình huống | Kết quả mong đợi | Điều cần kiểm chứng |
|---|---|---|
| POST hợp lệ, action tự động | `202`, `requestId`, `statusUrl` | Request lưu được trước response |
| POST cần approval | `202`, `PENDING_APPROVAL`, `jobId=null` | Có request, chưa có executable job |
| Người dùng GET ngay sau `202` | Có thể đọc request theo hợp đồng | Không `404` do bản ghi chưa commit |
| Worker bắt đầu | `QUEUED → RUNNING` | Tiến độ và timestamp cập nhật |
| Worker hoàn tất mọi postcondition | `SUCCEEDED` + resource/catalog link | Tài nguyên thực sự sẵn sàng |
| Worker create DB xong nhưng catalog lỗi | Chưa `SUCCEEDED`; có lỗi/cleanup | Tài nguyên dở dang được theo dõi |
| Client mất response POST, retry cùng key | Cùng `requestId` | Không tạo job/tài nguyên mới |
| Nhiều client poll cùng request | GET ổn định, không đổi nghiệp vụ | Không phát thêm job khi GET |
| ETag không thay đổi | `304` nếu conditional GET được hỗ trợ | Không trả body nhầm hoặc bỏ sót progress |
| Event `RUNNING` đến sau `SUCCEEDED` | Vẫn `SUCCEEDED` | Version/guard chặn lùi trạng thái |
| Người khác tenant đoán được request ID | Không đọc được thông tin | Authorization và lọc dữ liệu |
| Token hết hạn khi poll | `401` | CLI/portal yêu cầu xác thực lại |
| Request hoàn tất và secret được tạo | Chỉ trả tham chiếu credential | Không lộ secret trong API/log |
| Queue publish lỗi sau commit | Reconciler phát hiện/tiếp tục | Request không “mất tích” |
| Worker crash sau cloud create | Reconcile resource và ghi trạng thái | Không tạo bản sao |
| Request `QUEUED` quá lâu | Có cảnh báo và hướng điều tra | Không tự chuyển thành thành công/thất bại vô căn cứ |
| Request bị hủy khi worker đang chạy | `CANCEL_REQUESTED` trước khi xác nhận dừng | Không báo `CANCELLED` quá sớm |
| Request hết retention | `404/410` theo contract | Không xóa nhầm resource đang hoạt động |

Đối với integration test, kiểm tra **request store, outbox, queue, workflow engine, provider resource, catalog và API response**, không chỉ mã HTTP. Với kiểm thử chịu tải, tăng số client polling và sự kiện trùng để xác nhận truy vấn không làm thay đổi nghiệp vụ hoặc làm quá tải tài nguyên nền tảng.

## 16. Mẫu hợp đồng ngắn để áp dụng cho một action mới

Đối với các hành động **“Tạo dịch vụ từ template”**, **“Cấp namespace”**, **“Tạo preview environment”** hoặc **“Triển khai lên staging”**, đội nền tảng có thể bắt đầu từ checklist:

1. **Định danh:** request ID được tạo khi nào, có bền vững không, có tách job ID và resource ID không?
2. **Tiếp nhận:** khi nào API trả `202`; đã commit request/job/outbox chưa?
3. **Tra cứu:** endpoint GET nào, schema status/progress/result/error ra sao?
4. **Quyền:** ai được GET, xem job log, mở resource và truy cập credential?
5. **Trạng thái:** chờ duyệt, queued, running, succeeded, failed, cancelled được định nghĩa thế nào?
6. **Idempotency:** cùng ý định gửi lại có trả đúng request ID không; hai key cùng target bị chặn thế nào?
7. **Độ tin cậy:** worker crash/event trùng, outbox và reconciliation xử lý ra sao?
8. **Thông báo:** portal/CLI dùng polling, SSE hay webhook; sau mất mạng lấy snapshot thế nào?
9. **Retention:** request, idempotency key, audit và catalog có thời hạn lưu gì?
10. **Chất lượng:** thời gian cập nhật trạng thái, số request bị kẹt và tỷ lệ kết quả tra cứu được đo thế nào?

### Bài tập thực hành: theo dõi yêu cầu tạo preview environment

Hãy thiết kế endpoint cho action **“Tạo môi trường preview từ pull request”**. Môi trường dùng template chuẩn, quota giới hạn, dữ liệu giả và TTL 48 giờ. Yêu cầu có thể chạy tự động hoặc chờ phê duyệt nếu vượt ngưỡng chi phí.

Xét bốn kịch bản:

- **A.** Người dùng gửi request chuẩn và nhận `req_preview_1`. Giao diện đóng trước khi job xong. Khi mở lại, GET phải trả **cùng request ID** và trạng thái thực tế, không tạo preview mới.
- **B.** Người dùng gửi request cần duyệt. API trả `PENDING_APPROVAL` và `jobId=null`. Sau khi duyệt, GET cùng request trả `QUEUED`/`RUNNING` và mã job mới.
- **C.** Worker tạo namespace, mất kết nối trước khi ghi resource ID. Reconciler phải **tìm resource theo identity đáng tin**, xác minh owner và cập nhật kết quả; không tạo namespace trùng.
- **D.** Job tạo preview thành công nhưng gắn TTL thất bại. Nếu TTL là postcondition bắt buộc, request chưa được báo `SUCCEEDED`; cần ghi rõ lỗi hoặc trạng thái retry/cleanup.

Hãy định nghĩa `POST`, `GET`, schema JSON và ít nhất sáu phép kiểm thử, bao gồm GET trái quyền, retry cùng key, kết quả `FAILED`, poll quá nhanh, event đến muộn và retention hết hạn.

**Một mã yêu cầu bền vững biến hành động bất đồng bộ thành trải nghiệm có thể theo dõi và tin cậy.** Khi IDP lưu request trước khi phản hồi, liên kết đúng job và tài nguyên, cập nhật trạng thái bằng cơ chế an toàn và cho phép GET có phân quyền, lập trình viên có thể tự kiểm tra tiến độ, nhận kết quả và xử lý lỗi mà không phụ thuộc vào việc hỏi thủ công đội nền tảng.
