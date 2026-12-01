# Thực hành: Cấp môi trường và tài nguyên phụ trợ bằng công việc có trạng thái bền vững

## Bối cảnh

Một nhóm phát triển vừa tạo dịch vụ `catalog-api` từ service catalog. Để bắt đầu làm việc, nhóm cần một môi trường dùng chung gồm namespace chạy ứng dụng, cơ sở dữ liệu, bucket lưu tệp, thông tin kết nối được quản lý an toàn, bản ghi DNS và cấu hình quan sát. Việc tạo các thành phần này có thể mất vài phút; một số bước phụ thuộc vào bước trước, có thể bị giới hạn tốc độ hoặc tạm thời thất bại.

Nếu API tạo môi trường giữ kết nối HTTP mở cho đến khi mọi tài nguyên sẵn sàng, người dùng có thể gặp timeout dù hệ thống vẫn đang làm việc. Nếu API chỉ gửi một thông điệp vào hàng đợi rồi trả thành công, thông điệp có thể bị mất hoặc xử lý lặp mà trạng thái yêu cầu không phản ánh được kết quả thực tế. Người dùng cũng không biết yêu cầu đang chờ, đang chạy, thất bại hay đã hoàn tất.

Trong bài thực hành này, bạn xây dựng luồng cấp phát bất đồng bộ dựa trên một bản ghi công việc được lưu bền vững. API tiếp nhận yêu cầu và trả về mã theo dõi; worker thực hiện từng bước; người dùng truy vấn trạng thái; hệ thống có thể tiếp tục sau khi worker khởi động lại. Hàng đợi chỉ giúp đánh thức worker. Cơ sở dữ liệu lưu trạng thái và là nơi hệ thống dựa vào để khôi phục tiến trình.

Kết quả mong đợi là một luồng có thể quan sát và kiểm tra được: một yêu cầu cấp môi trường có mã định danh, trạng thái rõ ràng, danh sách bước cấp phát, lịch sử thử lại, thông tin tài nguyên đã tạo và cách xử lý khi hủy hoặc dọn dẹp.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Thiết kế API tiếp nhận yêu cầu cấp môi trường theo kiểu bất đồng bộ và trả về mã theo dõi ổn định.
- Lưu yêu cầu, trạng thái tổng thể và trạng thái từng bước vào kho dữ liệu bền vững.
- Tổ chức worker xử lý công việc có thể chạy lại an toàn sau lỗi hoặc khởi động lại.
- Áp dụng tính lặp an toàn (idempotency), khóa/lease, retry có giới hạn và cơ chế đối soát tài nguyên.
- Theo dõi tiến độ, lỗi, thời gian cấp phát và liên kết công việc với chủ sở hữu trong service catalog.
- Hủy hoặc thu hồi môi trường theo thứ tự phụ thuộc, có kiểm soát và có thể kiểm toán.

## Thời lượng và cách làm

Thời lượng gợi ý: 100–140 phút. Làm cá nhân hoặc theo nhóm hai người. Một người phụ trách API và mô hình dữ liệu; người còn lại phụ trách worker, mô phỏng nhà cung cấp tài nguyên và kiểm thử lỗi. Đổi vai ở phần kiểm thử để cả hai cùng hiểu toàn bộ vòng đời.

Các đoạn SQL, HTTP và giả mã trong bài là hợp đồng tham chiếu có thể triển khai bằng công nghệ của nhóm. Hãy thay tên endpoint, công cụ hàng đợi và API nhà cung cấp bằng thành phần trong sandbox của bạn. Nếu chưa có nền tảng IDP thật, dùng các adapter giả lập lưu tài nguyên vào một bảng hoặc tệp cục bộ; vẫn phải giữ nguyên các yêu cầu về trạng thái bền vững và xử lý lặp.

## Điều kiện tiên quyết

- Đã hiểu service catalog, template tạo dịch vụ và quy trình self-service trong Internal Developer Platform.
- Có thể đọc và gọi API HTTP, đọc JSON, và làm việc với một cơ sở dữ liệu quan hệ như PostgreSQL.
- Có môi trường phát triển hoặc sandbox để chạy API, worker và cơ sở dữ liệu thử nghiệm.
- Có quyền sử dụng các tài nguyên thử nghiệm hoặc adapter giả lập. Không dùng tài khoản cloud cá nhân có quyền quản trị rộng hay môi trường production.
- Có thể xem log và cấu hình biến môi trường. Không đưa mật khẩu, token hoặc private key vào mã nguồn, log hay bằng chứng nộp bài.

## Kiến trúc đích

Luồng có năm thành phần:

1. **Portal hoặc service catalog** gửi yêu cầu tạo môi trường cùng định danh dịch vụ, chủ sở hữu, template và cấu hình mong muốn.
2. **Provisioning API** xác thực người gọi, kiểm tra chính sách, ghi yêu cầu và các bước cần thực hiện vào cơ sở dữ liệu. API trả `202 Accepted` cùng `request_id`.
3. **Outbox và hàng đợi** chuyển tín hiệu công việc đến worker. Bản ghi outbox được ghi cùng transaction với yêu cầu để tránh tình huống dữ liệu đã lưu nhưng thông điệp đánh thức worker bị mất.
4. **Worker** nhận công việc, giành lease, thực hiện các bước cấp phát qua adapter, lưu kết quả từng bước và cập nhật trạng thái tổng thể.
5. **Status API và giao diện portal** đọc trạng thái đã lưu, hiển thị tiến độ, lỗi có thể xử lý và liên kết đến tài nguyên.

```mermaid
flowchart LR
    U[Developer / Portal] --> API[Provisioning API]
    API --> DB[(Durable job store)]
    API --> OB[Transactional outbox]
    OB --> Q[Queue]
    Q --> W[Provisioning worker]
    W --> DB
    W --> A[Resource adapters]
    A --> R[Namespace, database, bucket, DNS]
    U --> S[Status API]
    S --> DB
    W --> M[Logs, metrics, events]
```

Hàng đợi có thể giao một thông điệp nhiều lần; worker có thể dừng ở bất kỳ thời điểm nào. Vì vậy, thông điệp chỉ mang `request_id` và gợi ý rằng có việc cần xử lý. Worker phải đọc trạng thái bền vững trước khi hành động. Một thông điệp trùng lặp không được tạo ra một môi trường thứ hai.

## Hoạt động 1 — Xác định yêu cầu và hợp đồng trạng thái

### 1.1. Chọn một yêu cầu mẫu

Sử dụng dịch vụ `catalog-api` trong không gian tên thử nghiệm. Yêu cầu mẫu có thể có dạng:

```json
{
  "service_id": "catalog-api",
  "owner": "team-commerce",
  "template": "standard-service-v2",
  "environment": "development",
  "region": "sandbox-region-1",
  "resources": {
    "namespace": true,
    "database": { "engine": "postgres", "size": "small" },
    "object_storage": { "class": "standard", "quota_gib": 5 },
    "dns": true,
    "observability": true
  },
  "ttl_hours": 72
}
```

Đây là cấu hình mong muốn, không phải nơi lưu bí mật. Thông tin kết nối phải được tạo hoặc lấy từ secret manager; cơ sở dữ liệu công việc chỉ lưu tham chiếu đến secret, chẳng hạn `secret://sandbox/catalog-api/db-credentials`.

### 1.2. Thiết kế vòng đời

Dùng tập trạng thái tổng thể sau:

| Trạng thái | Ý nghĩa | Trạng thái tiếp theo hợp lệ |
|---|---|---|
| `QUEUED` | Đã lưu yêu cầu, đang chờ worker | `VALIDATING`, `CANCEL_REQUESTED`, `FAILED` |
| `VALIDATING` | Đang kiểm tra quyền, quota và chính sách | `PROVISIONING`, `FAILED`, `CANCEL_REQUESTED` |
| `PROVISIONING` | Đang tạo hoặc cấu hình tài nguyên | `READY`, `RETRY_WAIT`, `FAILED`, `CANCEL_REQUESTED` |
| `RETRY_WAIT` | Có lỗi tạm thời; chờ thời điểm thử lại | `PROVISIONING`, `FAILED`, `CANCEL_REQUESTED` |
| `READY` | Tất cả bước bắt buộc đã hoàn tất | `DELETING` |
| `CANCEL_REQUESTED` | Đã nhận yêu cầu hủy; worker cần dừng an toàn và bù trừ | `CANCELLED`, `FAILED` |
| `DELETING` | Đang thu hồi tài nguyên | `DELETED`, `DELETE_FAILED` |
| `FAILED` / `DELETE_FAILED` | Công việc kết thúc với lỗi cần can thiệp | Chỉ tiếp tục qua thao tác retry/reconcile có kiểm soát |
| `CANCELLED` / `DELETED` | Trạng thái kết thúc | Không tự chạy lại |

Không cho phép cập nhật trạng thái tùy ý. Mọi chuyển trạng thái cần kiểm tra trạng thái hiện tại và phiên bản bản ghi. Ví dụ, worker cũ không được ghi `READY` sau khi người dùng đã yêu cầu hủy.

### 1.3. Chia yêu cầu thành các bước

Tạo danh sách bước theo phụ thuộc. Một thứ tự tham khảo:

| Thứ tự | Bước | Phụ thuộc | Bằng chứng đầu ra |
|---:|---|---|---|
| 1 | `validate_policy` | Không | Kết quả kiểm tra quyền, quota và template |
| 2 | `create_namespace` | 1 | ID namespace và nhãn chủ sở hữu |
| 3 | `create_database` | 2 | ID database và tham chiếu secret |
| 4 | `create_bucket` | 1 | ID bucket và quota |
| 5 | `configure_dns` | 2 | Tên DNS và bản ghi đã áp dụng |
| 6 | `configure_observability` | 2 | ID dashboard hoặc cấu hình scrape |
| 7 | `publish_ready` | 3, 4, 5, 6 | URL portal và thời điểm sẵn sàng |

Nếu nhóm muốn chạy song song các bước không phụ thuộc, phải lưu rõ điều kiện hoàn tất và xử lý trường hợp một nhánh thành công trong khi nhánh khác thất bại.

**Thực hiện:** Vẽ đồ thị phụ thuộc cho yêu cầu mẫu. Đánh dấu bước nào có thể chạy song song, bước nào tạo tài nguyên có tính phí, và bước nào cần bù trừ nếu quy trình thất bại. Ghi lại quyết định trong `provisioning-design.md` hoặc tài liệu tương đương.

## Hoạt động 2 — Lưu công việc vào kho dữ liệu bền vững

Tạo bảng yêu cầu và bảng bước. Điều chỉnh kiểu dữ liệu theo hệ quản trị của bạn; ví dụ sau dùng PostgreSQL:

```sql
CREATE TABLE environment_requests (
    request_id        uuid PRIMARY KEY,
    idempotency_key   text NOT NULL UNIQUE,
    request_fingerprint text NOT NULL,
    service_id        text NOT NULL,
    owner             text NOT NULL,
    requested_by      text NOT NULL,
    spec              jsonb NOT NULL,
    status            text NOT NULL,
    status_reason     text,
    version           bigint NOT NULL DEFAULT 1,
    lease_owner       text,
    lease_expires_at  timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    expires_at        timestamptz,
    completed_at      timestamptz
);

CREATE TABLE provisioning_steps (
    step_id           uuid PRIMARY KEY,
    request_id        uuid NOT NULL REFERENCES environment_requests(request_id),
    step_name         text NOT NULL,
    sequence_no       integer NOT NULL,
    status            text NOT NULL,
    attempt_count     integer NOT NULL DEFAULT 0,
    next_attempt_at   timestamptz,
    external_ref      text,
    output_summary    jsonb,
    error_code        text,
    error_message     text,
    started_at        timestamptz,
    completed_at      timestamptz,
    UNIQUE (request_id, step_name)
);

CREATE TABLE provisioning_outbox (
    event_id          uuid PRIMARY KEY,
    request_id        uuid NOT NULL REFERENCES environment_requests(request_id),
    event_type        text NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    published_at      timestamptz
);
```

Trong triển khai thật, bổ sung chỉ mục cho các truy vấn worker thường dùng, chẳng hạn công việc `QUEUED` hoặc `RETRY_WAIT` đến hạn. Giới hạn kích thước `spec` và `output_summary`; không lưu toàn bộ log hay dữ liệu bí mật vào hai trường JSON này.

### 2.1. Tiếp nhận yêu cầu bằng transaction

API nhận `Idempotency-Key` do portal tạo cho một thao tác gửi. Trong một transaction, API:

1. Xác thực người gọi và quyền tạo môi trường cho `service_id`.
2. Kiểm tra cấu hình theo schema, quota, template được phép và thời hạn TTL.
3. Tạo `environment_requests` với `status = 'QUEUED'`.
4. Tạo các hàng `provisioning_steps` ở trạng thái `PENDING`.
5. Tạo sự kiện `REQUEST_CREATED` trong outbox.
6. Commit rồi trả `202 Accepted`.

Nếu cùng một `Idempotency-Key` được gửi lại, API tính fingerprint từ payload đã chuẩn hóa và so sánh với `request_fingerprint`. Nếu fingerprint trùng, API trả về `request_id` đã tồn tại và trạng thái hiện tại của yêu cầu đó. Nếu key cũ được dùng với payload khác, trả lỗi xung đột để người gọi không vô tình thay đổi yêu cầu đã ghi nhận.

Ví dụ hợp đồng HTTP:

```http
POST /api/v1/environment-requests
Idempotency-Key: 2c3d6a0e-8c12-4c45-a96f-0e0b3d0b8a11
Content-Type: application/json
Authorization: Bearer <sandbox-token>
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/environment-requests/8a60c4f7-...
Content-Type: application/json
```

```json
{
  "request_id": "8a60c4f7-...",
  "status": "QUEUED",
  "status_url": "/api/v1/environment-requests/8a60c4f7-..."
}
```

**Thực hiện:** Viết handler tiếp nhận yêu cầu hoặc mô phỏng bằng transaction SQL. Gửi cùng một request hai lần với cùng key. Xác minh chỉ có một yêu cầu và một tập bước. Sau đó gửi cùng key với `ttl_hours` khác; xác minh API trả xung đột và không sửa yêu cầu ban đầu.

### 2.2. Phát tín hiệu qua outbox

Một tiến trình publisher đọc các hàng outbox chưa phát, gửi `request_id` đến hàng đợi rồi đánh dấu `published_at`. Nếu publisher dừng sau khi gửi nhưng trước khi đánh dấu, thông điệp có thể được gửi lại. Đây là hành vi chấp nhận được vì worker phải xử lý lặp an toàn.

Không ghi yêu cầu vào database rồi mới gọi queue như hai thao tác độc lập mà không có outbox hoặc cơ chế tương đương. Nếu database commit thành công nhưng tiến trình dừng trước khi gửi queue, yêu cầu có thể nằm mãi ở `QUEUED`. Một bộ quét công việc đến hạn vẫn nên tồn tại để phát hiện và khôi phục những yêu cầu chưa được worker nhận.

## Hoạt động 3 — Xây dựng worker có thể khôi phục

### 3.1. Giành quyền xử lý

Worker nhận `request_id`, đọc bản ghi từ database và chỉ tiếp tục nếu trạng thái cho phép. Dùng transaction ngắn để giành lease hoặc khóa công việc. Một cách làm với PostgreSQL là chọn công việc đến hạn bằng `FOR UPDATE SKIP LOCKED`; nếu dùng lease, lưu `lease_owner` và `lease_expires_at` ở bản ghi yêu cầu để worker khác có thể tiếp quản khi lease hết hạn.

Không giữ transaction database mở trong lúc gọi API cloud hoặc chờ một thao tác dài. Transaction chỉ nên bao quanh việc kiểm tra trạng thái, giành quyền xử lý và ghi kết quả. Khi worker dừng bất thường, lease hết hạn cho phép tiến trình khác tiếp tục.

Giả mã luồng xử lý:

```text
handle(request_id):
    request = load_request(request_id)
    if request.status is terminal:
        return

    lease = acquire_lease(request_id)
    if lease not acquired:
        return

    while lease is valid:
        request = reload_request(request_id)
        if request.status == CANCEL_REQUESTED:
            compensate_completed_steps_in_reverse_order()
            mark CANCELLED
            return

        step = next_due_step_whose_dependencies_are_complete()
        if no step remains:
            mark READY
            return

        mark step RUNNING and increment attempt_count
        result = adapter.ensure_resource_exists(
            desired_spec,
            stable_idempotency_token = request_id + step_name
        )
        persist external_ref and safe output summary
        mark step SUCCEEDED
```

Đây là giả mã để thể hiện trình tự. Mã thật cần bắt lỗi theo từng loại, gia hạn lease cho công việc dài, xác minh lease trước khi ghi, và bảo đảm chỉ worker đang giữ lease hợp lệ mới được cập nhật trạng thái.

### 3.2. Làm cho mỗi bước lặp an toàn

Worker có thể nhận cùng thông điệp nhiều lần. Worker cũng có thể tạo thành công tài nguyên bên ngoài rồi dừng trước khi ghi `SUCCEEDED`. Vì vậy, mỗi adapter cần thao tác kiểu `ensure`: tìm tài nguyên đã tồn tại theo định danh ổn định hoặc tạo mới nếu chưa có.

Áp dụng các quy tắc sau:

- Dùng tên hoặc tag ổn định chứa `request_id`, `service_id`, môi trường và chủ sở hữu.
- Gửi idempotency token ổn định đến nhà cung cấp nếu API hỗ trợ.
- Trước khi tạo, tìm tài nguyên đã gắn tag của yêu cầu và kiểm tra nó khớp cấu hình mong muốn.
- Lưu `external_ref` của nhà cung cấp ngay khi có thể; chỉ lưu metadata cần thiết.
- Nếu tài nguyên tồn tại nhưng cấu hình khác, dừng với lỗi xung đột có thể chẩn đoán; không tự ý ghi đè.
- Không tạo tên ngẫu nhiên mới ở mỗi lần retry.

Ví dụ, adapter `create_database` nên có hành vi tương đương `ensure_database(request_id, spec)`. Nếu lần chạy đầu đã tạo database `db-123` nhưng worker chết trước khi lưu kết quả, lần chạy tiếp theo tìm database có tag `provisioning-request=8a60c4f7-...`, xác minh cấu hình, rồi trả lại `db-123`.

### 3.3. Retry có giới hạn

Phân loại lỗi trước khi thử lại:

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Tạm thời | Timeout, HTTP 429, lỗi 5xx, giới hạn API ngắn hạn | Retry với exponential backoff và jitter; tôn trọng `Retry-After` |
| Cấu hình | Region không hợp lệ, quota vượt mức, template không tồn tại | Đánh dấu bước thất bại và cung cấp lý do có thể hành động |
| Quyền | Người gọi hoặc service account thiếu quyền | Dừng; yêu cầu chủ sở hữu hoặc quản trị viên sửa quyền |
| Xung đột | Tài nguyên cùng tên nhưng thuộc yêu cầu khác | Dừng an toàn và yêu cầu xử lý thủ công |
| Không xác định | Adapter không phân loại được phản hồi | Giới hạn số lần thử, lưu mã lỗi và chuyển sang trạng thái cần can thiệp |

Một chính sách mẫu: tối đa 5 lần thử, thời gian chờ tăng theo cấp số nhân từ 5 giây, có jitter và không vượt 5 phút. Đây là thông số thực hành; điều chỉnh theo giới hạn của nhà cung cấp. Mỗi lần thử phải cập nhật `attempt_count`, `next_attempt_at`, mã lỗi và thời điểm. Không retry vô hạn vì sẽ che giấu lỗi cấu hình và tiêu tốn quota.

**Thực hiện:** Cố ý làm adapter database trả timeout ở hai lần đầu và thành công ở lần thứ ba. Xác minh yêu cầu chuyển sang `RETRY_WAIT`, bước database giữ nguyên định danh, bộ đếm lần thử tăng đúng và yêu cầu chỉ chuyển `READY` sau khi tất cả bước bắt buộc thành công.

## Hoạt động 4 — Tạo API theo dõi và thao tác công việc

Triển khai hoặc mô phỏng các endpoint:

| Endpoint | Mục đích | Kết quả cần có |
|---|---|---|
| `POST /api/v1/environment-requests` | Tạo yêu cầu | `202`, `request_id`, `status_url` |
| `GET /api/v1/environment-requests/{id}` | Xem trạng thái | Trạng thái, tiến độ, bước, thời gian, liên kết tài nguyên an toàn |
| `POST /api/v1/environment-requests/{id}/cancel` | Yêu cầu hủy | `202` hoặc `409` nếu đã ở trạng thái không thể hủy |
| `POST /api/v1/environment-requests/{id}/retry` | Yêu cầu thử lại có kiểm soát | Chỉ cho phép với lỗi được hỗ trợ và người có quyền |

Ví dụ kết quả truy vấn trạng thái:

```json
{
  "request_id": "8a60c4f7-...",
  "service_id": "catalog-api",
  "owner": "team-commerce",
  "status": "PROVISIONING",
  "progress": { "completed": 3, "total": 7 },
  "steps": [
    { "name": "validate_policy", "status": "SUCCEEDED", "attempts": 1 },
    { "name": "create_namespace", "status": "SUCCEEDED", "attempts": 1 },
    { "name": "create_database", "status": "RETRY_WAIT", "attempts": 2,
      "next_attempt_at": "2026-12-01T06:10:00Z", "error_code": "PROVIDER_TIMEOUT" },
    { "name": "create_bucket", "status": "SUCCEEDED", "attempts": 1 }
  ],
  "created_at": "2026-12-01T06:00:00Z",
  "updated_at": "2026-12-01T06:08:00Z"
}
```

Chỉ trả thông tin cần thiết cho người gọi. Không trả access token, mật khẩu database, secret value, thông tin mạng nội bộ nhạy cảm hoặc stack trace. Phân quyền truy vấn theo service, owner hoặc vai trò quản trị. Ghi lại ai đã tạo, hủy, retry và xem thông tin quản trị.

Giao diện portal nên hiển thị trạng thái và thời điểm cập nhật, tiến độ từng bước, lỗi có thể xử lý cùng hướng dẫn tiếp theo, và nút hủy khi trạng thái cho phép. Dùng polling có khoảng nghỉ tăng dần hoặc server-sent events/WebSocket nếu nền tảng hỗ trợ. Dù dùng cách cập nhật nào, status API vẫn phải đọc nguồn trạng thái bền vững.

**Thực hiện:** Gọi API tạo yêu cầu, lưu `request_id`, rồi truy vấn trạng thái định kỳ. Xác minh phản hồi ban đầu nhanh chóng trả về ngay cả khi các bước cấp phát vẫn đang chạy. Khi yêu cầu hoàn tất, portal hiển thị liên kết đến namespace, database hoặc dashboard theo quyền của người dùng.

## Hoạt động 5 — Kiểm tra phục hồi, chạy lặp và hủy

Đây là phần quan trọng nhất của bài thực hành. Một luồng chỉ chạy thành công trong điều kiện bình thường chưa chứng minh được trạng thái công việc bền vững.

### 5.1. Gửi lặp cùng yêu cầu

Gửi lại payload ban đầu với cùng `Idempotency-Key`. Xác minh API trả cùng `request_id`, số lượng bản ghi yêu cầu không tăng và không tạo thêm tài nguyên. Gửi cùng key với payload khác để kiểm tra xung đột.

### 5.2. Dừng worker giữa chừng

Cho worker dừng ngay sau khi adapter tạo database thành công nhưng trước khi bước `create_database` được đánh dấu `SUCCEEDED`. Khởi động lại worker hoặc để worker khác tiếp quản sau khi lease hết hạn.

Xác minh:

- Yêu cầu vẫn tồn tại trong database và không bị mất khi tiến trình dừng.
- Worker mới đọc lại trạng thái, phát hiện bước đang dở và gọi adapter theo cùng idempotency token.
- Adapter tìm thấy database đã tạo và trả lại cùng `external_ref`.
- Không có database trùng lặp và worker tiếp tục các bước còn lại.

### 5.3. Yêu cầu hủy trong khi đang cấp phát

Gửi yêu cầu hủy khi trạng thái là `PROVISIONING`. API chỉ ghi nhận `CANCEL_REQUESTED`; worker kiểm tra trạng thái giữa các bước, dừng tạo tài nguyên mới và thu hồi tài nguyên đã tạo theo thứ tự ngược với quan hệ phụ thuộc. Ví dụ, xóa DNS và cấu hình quan sát trước, sau đó bucket/database, cuối cùng namespace nếu không còn tài nguyên phụ thuộc.

Nếu một thao tác xóa thất bại, ghi bước bù trừ ở trạng thái lỗi và chuyển yêu cầu sang `DELETE_FAILED` hoặc trạng thái tương đương để có thể retry có kiểm soát. Không đánh dấu `CANCELLED` khi tài nguyên còn tồn tại mà hệ thống chưa ghi nhận rõ.

### 5.4. Đối soát định kỳ

Tạo một tác vụ reconciliation chạy định kỳ để tìm:

- Yêu cầu `QUEUED` quá lâu chưa có worker nhận.
- Lease đã hết hạn nhưng công việc chưa kết thúc.
- Bước `RUNNING` quá thời gian dự kiến.
- Tài nguyên có tag của yêu cầu nhưng không có `external_ref` tương ứng trong database.
- Yêu cầu `READY` nhưng tài nguyên bắt buộc đã bị xóa hoặc mất khả năng truy cập.
- Môi trường đã quá `expires_at`.

Reconciler so sánh trạng thái mong muốn trong database với trạng thái thực tế qua adapter. Nó có thể phát lại công việc an toàn, sửa tham chiếu thiếu, hoặc tạo cảnh báo để con người quyết định. Không tự động xóa tài nguyên chỉ dựa trên tên gần giống; cần đối chiếu tag, owner và `request_id`.

**Thực hiện:** Chạy ít nhất hai tình huống lỗi ở trên và lưu log, trạng thái trước/sau, số lần thử và danh sách tài nguyên. Ghi rõ hành động phục hồi nào tự động, hành động nào cần người vận hành.

## Hoạt động 6 — Quan sát và vận hành

Gắn `request_id`, `service_id`, `owner`, `step_name` và `attempt` vào log có cấu trúc. Không ghi giá trị bí mật hoặc toàn bộ payload nhạy cảm. Tạo các chỉ số tối thiểu:

| Chỉ số | Cách dùng |
|---|---|
| Số yêu cầu theo trạng thái | Phát hiện backlog và tỷ lệ lỗi |
| Thời gian từ `QUEUED` đến `READY` | Đo thời gian người phát triển phải chờ |
| Thời gian từng bước | Xác định adapter hoặc nhà cung cấp chậm |
| Số lần retry theo bước và mã lỗi | Phát hiện lỗi chập chờn hoặc cấu hình sai |
| Tuổi của công việc lâu nhất | Phát hiện công việc bị kẹt |
| Số tài nguyên được tạo, xóa và còn mồ côi | Theo dõi chi phí và vệ sinh môi trường |

Tạo cảnh báo cho công việc quá SLA, backlog tăng liên tục, tỷ lệ lỗi cao, lease hết hạn lặp lại và tài nguyên mồ côi. Dashboard nên lọc được theo service, owner, môi trường và template. Khi xử lý sự cố, người vận hành phải đi từ `request_id` đến từng bước, lần thử, log tương ứng và ID tài nguyên bên ngoài.

**Thực hiện:** Tạo một dashboard hoặc báo cáo đơn giản hiển thị tổng yêu cầu theo trạng thái, thời gian cấp phát trung vị, số lần retry và công việc cũ nhất. Nếu chưa có hệ thống metrics, xuất các giá trị từ database và log thành bảng có thể kiểm tra.

## Hoạt động 7 — Hết hạn và dọn dẹp an toàn

Môi trường phát triển cần TTL để tránh tài nguyên thử nghiệm tồn tại vô thời hạn. Khi tạo yêu cầu, lưu `expires_at` theo chính sách của template. Trước khi hết hạn, portal có thể thông báo cho owner và cho phép gia hạn nếu chính sách cho phép.

Tác vụ hết hạn chỉ chọn môi trường `READY` đã quá hạn và xác minh owner, nhãn môi trường, `request_id` cùng chính sách lưu giữ. Sau đó chuyển sang `DELETING`, thu hồi tài nguyên theo thứ tự phụ thuộc ngược, ghi kết quả từng bước và kết thúc ở `DELETED` hoặc `DELETE_FAILED`.

Thực hành cleanup:

1. Chỉ dùng tài nguyên được tạo trong sandbox của bài.
2. Lấy danh sách tài nguyên theo `request_id` từ database và đối chiếu tag ở nhà cung cấp.
3. Kiểm tra không có dữ liệu cần giữ hoặc workload dùng chung.
4. Thực hiện xóa qua cùng adapter có tính lặp an toàn; không xóa thủ công bằng wildcard.
5. Xác minh tài nguyên đã biến mất hoặc được đánh dấu rõ là chưa xóa được.
6. Giữ lại bản ghi công việc và lịch sử audit theo chính sách; xóa hoặc che dữ liệu nhạy cảm theo thời hạn lưu trữ.

Không xóa database dùng chung, namespace dùng chung, secret dùng chung hoặc tài nguyên không có tag chứng minh thuộc yêu cầu của bạn. Nếu không xác định được chủ sở hữu, dừng cleanup và chuyển cho người vận hành.

## Bộ kiểm thử nghiệm thu

Chạy các kiểm tra sau và ghi kết quả PASS/FAIL cùng bằng chứng:

| Mã | Kiểm tra | Điều kiện đạt |
|---|---|---|
| T01 | Tạo yêu cầu hợp lệ | API trả `202` và `request_id`; bản ghi cùng các bước được lưu |
| T02 | Gửi lặp cùng idempotency key | Cùng `request_id`; không nhân đôi yêu cầu hoặc tài nguyên |
| T03 | Dùng key cũ với payload khác | Trả xung đột; dữ liệu ban đầu không đổi |
| T04 | Truy vấn khi đang chạy | Trạng thái và tiến độ phản ánh dữ liệu đã lưu |
| T05 | Lỗi tạm thời ở một bước | Có retry hữu hạn, thời điểm retry và mã lỗi rõ ràng |
| T06 | Worker dừng sau side effect | Worker khác tiếp tục mà không tạo tài nguyên trùng |
| T07 | Hủy trong lúc chạy | Không tạo bước mới sau khi nhận hủy; bù trừ theo thứ tự phụ thuộc |
| T08 | Lỗi khi cleanup | Không báo đã xóa hoàn tất; có trạng thái và cách retry |
| T09 | Quyền truy cập | Người không sở hữu không đọc hoặc hủy yêu cầu trái phép |
| T10 | Bảo vệ bí mật | Response, log và artifact không chứa secret value |
| T11 | Hết TTL | Chỉ tài nguyên đúng owner và `request_id` được đưa vào quy trình xóa |

Yêu cầu chỉ được đánh dấu `READY` khi mọi bước bắt buộc thành công và trạng thái đã commit. Yêu cầu chỉ được đánh dấu `DELETED` khi tất cả tài nguyên bắt buộc đã được thu hồi hoặc có quy tắc lưu giữ được ghi nhận rõ.

## Sản phẩm bàn giao và bằng chứng

Nộp một thư mục hoặc liên kết artifact gồm:

1. `provisioning-design.md`: sơ đồ thành phần, state machine, đồ thị phụ thuộc, chính sách retry, lease, idempotency và cleanup.
2. Mã nguồn hoặc cấu hình của API, worker, outbox publisher và các adapter được dùng trong sandbox.
3. Migration hoặc schema database cho request, step và outbox.
4. Một request mẫu đã ẩn thông tin nhạy cảm, phản hồi `202`, cùng ảnh chụp hoặc JSON đã làm sạch từ status API ở các trạng thái `QUEUED`, `PROVISIONING`, `READY`.
5. Bằng chứng kiểm thử T01–T11, bao gồm log hoặc truy vấn thể hiện phục hồi sau khi worker dừng giữa chừng và không tạo tài nguyên trùng lặp.
6. Dashboard hoặc báo cáo chỉ số vận hành, kèm một ví dụ truy vết từ `request_id` đến lỗi của một bước.
7. Bằng chứng cleanup: danh sách tài nguyên sandbox trước và sau khi dọn dẹp, cùng trạng thái cuối của yêu cầu.

Trong artifact, thay token, địa chỉ nội bộ, thông tin định danh cá nhân và secret bằng giá trị giả. Mỗi ảnh chụp cần có chú thích ngắn nêu kiểm tra nào đang được chứng minh.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Yêu cầu ở `QUEUED` quá lâu | Outbox publisher dừng, queue không hoạt động hoặc worker không đọc được DB | Kiểm tra tuổi outbox chưa phát, độ sâu queue, log publisher và quyền kết nối; chạy reconciliation sau khi khôi phục |
| Yêu cầu ở `PROVISIONING` mãi | Worker chết, lease không hết hạn hoặc một adapter bị treo | Kiểm tra lease, heartbeat và thời gian bước; đặt timeout cho adapter, cho phép tiếp quản lease hết hạn |
| Tài nguyên bị tạo trùng | Tên không ổn định, thiếu idempotency token hoặc worker không kiểm tra tag | Tra cứu theo `request_id`, sửa adapter theo kiểu `ensure`, rồi đối soát tài nguyên trước khi retry |
| Retry liên tục nhưng không tiến triển | Lỗi cấu hình bị phân loại nhầm là tạm thời | Xem mã lỗi và phản hồi nhà cung cấp; chuyển lỗi vĩnh viễn sang `FAILED`, không retry vô hạn |
| Portal báo `READY` nhưng tài nguyên thiếu | Worker cập nhật trạng thái quá sớm hoặc không kiểm tra kết quả adapter | Đối chiếu tất cả bước bắt buộc; chỉ publish `READY` sau khi kết quả đã lưu và được xác minh |
| Hủy thành công trên API nhưng tài nguyên vẫn còn | API chỉ ghi yêu cầu hủy, worker chưa chạy bù trừ hoặc xóa thất bại | Hiển thị `CANCEL_REQUESTED`/`DELETE_FAILED`, theo dõi từng bước cleanup và retry có kiểm soát |
| Người dùng xem được yêu cầu của nhóm khác | Thiếu kiểm tra quyền ở status API hoặc cancel API | Áp dụng authorization trên từng request theo owner/service; kiểm thử cả đọc, retry và hủy |

## Câu hỏi phản tư

1. Nếu hàng đợi mất toàn bộ thông điệp nhưng các bản ghi yêu cầu còn trong database, hệ thống của bạn phát hiện và khôi phục công việc như thế nào?
2. Có thể xảy ra tình huống nào mà adapter đã tạo tài nguyên nhưng database chưa ghi nhận? Bạn chứng minh lần chạy sau không tạo tài nguyên trùng bằng cách nào?
3. Bước nào trong đồ thị cấp phát có thể chạy song song? Nếu một nhánh thất bại, tài nguyên của nhánh thành công được xử lý ra sao?
4. Bạn chọn giới hạn retry và SLA cho từng bước dựa trên dữ liệu nào? Khi nào cần chuyển từ retry tự động sang can thiệp của người vận hành?
5. Làm thế nào để người phát triển biết ai sở hữu môi trường, khi nào môi trường hết hạn và cách yêu cầu gia hạn?
6. Nếu một tài nguyên bị xóa trực tiếp bên ngoài IDP, reconciliation nên tự sửa, cảnh báo hay đánh dấu môi trường không còn `READY`? Giải thích theo mức độ rủi ro của tài nguyên.
7. Bạn cần lưu những trường nào để kiểm toán một yêu cầu mà vẫn tránh lưu secret hoặc dữ liệu cá nhân không cần thiết?

## Tiêu chí hoàn thành

Bài thực hành hoàn tất khi bạn có thể chứng minh một yêu cầu cấp môi trường đi từ lúc gửi đến `READY`, có thể truy vấn bằng `request_id`, xử lý an toàn khi gửi lặp và khi worker dừng giữa chừng, retry lỗi tạm thời có giới hạn, và thu hồi được tài nguyên sandbox theo đúng thứ tự. Các trạng thái, lần thử, lỗi và tài nguyên phải truy vết được; không có bí mật trong log hoặc artifact. Nếu một kiểm tra chưa đạt, ghi rõ nguyên nhân, tác động và bước khắc phục tiếp theo thay vì đánh dấu PASS.
