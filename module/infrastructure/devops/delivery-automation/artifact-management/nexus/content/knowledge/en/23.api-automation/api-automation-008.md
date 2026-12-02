# Quản lý tác vụ và theo dõi kết quả tự động hóa

> **Chương:** API và tự động hóa. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: tự động hóa bảo trì nhưng phải biết việc đã hoàn tất

Một tổ chức vận hành Nexus Repository với hàng chục repository Maven, npm, NuGet, Docker và Raw. Nhóm platform cần chạy các tác vụ định kỳ như cleanup, reconcile metadata, rebuild browse/search index hoặc bảo trì repository. Tạo task thủ công trên UI cho từng môi trường gây sai lệch cấu hình; gọi API chạy task mà không kiểm tra kết quả lại khiến pipeline báo thành công dù task thất bại ở phía server.

REST API của Nexus cho phép liệt kê, tạo, cập nhật, chạy, dừng và xóa scheduled task. Tự động hóa đúng cần quản lý cả vòng đời cấu hình lẫn kết quả chạy: xác định đúng task type, lấy template, cấu hình frequency, lưu task ID, kích hoạt, theo dõi state/result, thu thập log/metric và xử lý lỗi.

Sau bài này, người học có thể:

1. Khám phá REST API và task templates đúng với phiên bản Nexus đang chạy.
2. Liệt kê/lọc task, đọc trạng thái và nhận diện task đang chạy hoặc đã thất bại.
3. Tạo/cập nhật task với frequency manual, once, hourly, daily, weekly, monthly hoặc cron.
4. Chạy/dừng task bằng API và hiểu HTTP response của từng thao tác.
5. Xây dựng workflow theo dõi task bằng ID, polling có giới hạn và lưu execution record.
6. Bảo vệ API credential, phân quyền tối thiểu và tránh chạy trùng task phá hoại.
7. Giám sát automation qua log, status/metrics endpoint và alert.

Tên host, task, type ID, repository và giá trị cấu hình là ví dụ. API contract của instance đang vận hành là nguồn quyết định cuối cùng.

## 2. Kiến trúc điều khiển automation

Một task trong Nexus có hai phần: **định nghĩa** (type, cấu hình, lịch chạy, enabled) và **execution** (trạng thái hiện tại, lần chạy gần nhất, kết quả, thông điệp). API quản lý cả hai phần nhưng request chạy task thường hoàn tất trước khi công việc nền kết thúc.

```mermaid
flowchart TD
    A["CI / Scheduler / Ops automation"] --> B["Authenticate to Nexus REST API"]
    B --> C["Discover templates and tasks"]
    C --> D["Create or update task definition"]
    D --> E["Store task ID and configuration"]
    E --> F["POST run or wait for schedule"]
    F --> G["GET task status by ID"]
    G --> H{"Current state / last result"}
    H -- "Running" --> G
    H -- "Success" --> I["Record success + execution evidence"]
    H -- "Failure" --> J["Collect logs, alert, incident"]
    H -- "Unexpected state" --> K["Inspect task schedule and history"]
```

Đừng đồng nhất HTTP 204 từ Run endpoint với kết quả task thành công. 204 cho biết yêu cầu chạy đã được chấp nhận; phải theo dõi task tới trạng thái/kết quả cuối và đối chiếu log khi cần.

## 3. REST API, Swagger và quyền truy cập

### 3.1. API base path

Với Nexus Repository 3, REST API thường có base path:

```text
https://nexus.example.internal/service/rest/v1/
```

Tài liệu OpenAPI theo đúng instance có thể lấy từ:

```text
https://nexus.example.internal/service/rest/swagger.json
```

Swagger UI có trong Nexus, thường ở Settings → System → API. Tài liệu instance giúp kiểm tra endpoint, schema, required fields và response code của đúng phiên bản. Từ Nexus Repository 3.81.0, Jetty 12 áp dụng URL parsing nghiêm ngặt hơn; query parameter chứa ký tự đặc biệt cần percent-encode theo RFC 3986. Xem [Automation](https://help.sonatype.com/en/automation.html).

### 3.2. Xác thực và least privilege

Task API cần quyền phù hợp để view/create/update/delete task. Tài liệu Tasks nêu privilege nexus-tasks cho truy cập cấu hình task. Endpoint cụ thể vẫn có thể yêu cầu privilege khác tùy thao tác và phiên bản.

Quy tắc vận hành:

- Dùng service account riêng cho automation; không dùng tài khoản admin mặc định.
- Cấp privilege vừa đủ cho workflow: đọc task, tạo/cập nhật task hoặc chạy task theo trách nhiệm.
- Bảo vệ token/password bằng CI secret store hoặc vault.
- Không ghi Authorization header, password hoặc token vào log.
- Dùng HTTPS với certificate chain được tin cậy.
- Rotate/revoke credential theo quy trình quản trị.
- Tách credential read-only monitoring khỏi credential có thể sửa/xóa task.

Ví dụ đặt thông tin xác thực vào environment của runner:

```bash
export NEXUS_URL="https://nexus.example.internal"
export NEXUS_USER="ci-task-operator"
export NEXUS_PASSWORD="$SECRET_FROM_CI"
```

Trong pipeline thật, SECRET_FROM_CI phải được inject từ secret manager; không commit giá trị hoặc echo ra console. Không đặt secret trực tiếp trong URL query string vì URL có thể bị ghi log.

### 3.3. Task API và task-specific payload

Task API cung cấp các endpoint chung, nhưng payload phụ thuộc task type. Trước khi tạo task, lấy task template và dùng đúng field do instance trả về. Không tự đoán tên field, enum, repository ID hoặc default value từ ví dụ của phiên bản khác.

## 4. Khám phá task và templates

Các endpoint chính:

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| GET | /service/rest/v1/tasks | Liệt kê task |
| GET | /service/rest/v1/tasks/{id} | Lấy task theo ID |
| GET | /service/rest/v1/tasks/templates | Liệt kê template |
| GET | /service/rest/v1/tasks/templates/{typeId} | Lấy template của một type |
| POST | /service/rest/v1/tasks | Tạo task |
| PUT | /service/rest/v1/tasks/{taskId} | Cập nhật task |
| POST | /service/rest/v1/tasks/{id}/run | Chạy task |
| POST | /service/rest/v1/tasks/{id}/stop | Yêu cầu dừng task |
| DELETE | /service/rest/v1/tasks/{id} | Xóa định nghĩa task |

### 4.1. Liệt kê task

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks"
```

Có thể lọc theo type:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks?type=assetBlob.cleanup"
```

Ví dụ response:

```json
{
  "items": [
    {
      "id": "3f0173a8-c379-44c3-8ba3-2f0d0290bbfa",
      "name": "Rebuild all browse trees",
      "type": "create.browse.nodes",
      "message": null,
      "currentState": "WAITING",
      "lastRunResult": null,
      "nextRun": null,
      "lastRun": null
    }
  ],
  "continuationToken": null
}
```

Các trường quan trọng:

- id: định danh task; lưu lại để chạy/đọc/cập nhật.
- name: tên hiển thị do quản trị viên đặt.
- type: task type ID; dùng để tìm template.
- currentState: trạng thái scheduler/execution hiện tại.
- lastRunResult: kết quả lần chạy gần nhất.
- lastRun: thời điểm chạy gần nhất.
- nextRun: lần chạy theo lịch tiếp theo.
- message: thông tin bổ sung nếu có.
- continuationToken: token tiếp tục khi kết quả được phân trang.

Nếu response có continuationToken khác null, làm theo contract trong OpenAPI của instance để lấy trang tiếp theo; không giả định danh sách luôn đầy đủ trong một request. Không tự ghép tham số pagination nếu API của phiên bản không khai báo.

### 4.2. Lấy task theo ID

```bash
TASK_ID="3f0173a8-c379-44c3-8ba3-2f0d0290bbfa"

curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID"
```

Dùng endpoint này sau khi Run để theo dõi tiến trình. Task list phù hợp inventory; GET theo ID phù hợp poll một execution đã được kích hoạt.

### 4.3. Lấy templates trước khi tạo task

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/templates"
```

Lấy một template cụ thể:

```bash
TASK_TYPE="tags.cleanup"
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/tasks/templates/$TASK_TYPE"
```

Template mô tả field task type yêu cầu, kiểu dữ liệu, giá trị mặc định và field đặc thù. Với Cleanup, Repair, Rebuild hoặc task plugin, cấu hình khác nhau. Lấy template trước khi tạo/cập nhật thay vì sao chép payload từ bài blog cũ.

## 5. Tạo task qua REST API

API tạo task được Sonatype ghi nhận từ Nexus Repository 3.70.0. Endpoint:

```text
POST /service/rest/v1/tasks
```

Payload task thường chứa type, name, enabled, frequency và các field đặc thù theo template. Ví dụ dưới đây minh họa cấu trúc cơ bản; phần task-specific phải lấy từ template của instance:

```json
{
  "type": "tags.cleanup",
  "name": "Cleanup unused tags - weekly",
  "enabled": true,
  "frequency": {
    "schedule": "weekly",
    "startDate": 0,
    "timeZoneOffset": "+07:00",
    "recurringDays": [1]
  }
}
```

Đây là skeleton để giải thích frequency. Nếu template trả về field bắt buộc khác, phải thêm đúng field đó. Ví dụ tags.cleanup có thể cần field riêng tùy phiên bản; không gửi payload trên như cấu hình production hoàn chỉnh.

### 5.1. Tạo task bằng curl

Lưu request body thành file JSON được review, sau đó gửi:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --request POST \
  --data-binary @task-create.json \
  "$NEXUS_URL/service/rest/v1/tasks"
```

Tài liệu Sonatype minh họa create/update với header NX-ANTI-CSRF-TOKEN và X-Nexus-UI. Một số request từ UI cần các header này; API contract và cách xác thực của instance quyết định header nào cần thiết. Dùng đúng Swagger/example do instance cung cấp, không copy token CSRF tĩnh từ ví dụ. CSRF token không phải API credential.

### 5.2. Tạo theo kiểu idempotent

REST create không nên được gọi lặp mỗi lần pipeline chạy nếu task đã tồn tại. Nếu tạo trùng task, scheduler có thể chạy nhiều bản cleanup/rebuild giống nhau.

Workflow reconcile an toàn:

1. GET task list.
2. Tìm task theo tên convention ổn định và type ID.
3. Nếu chưa có, lấy template rồi POST create.
4. Lưu task ID vào configuration/state store.
5. Nếu đã có, GET task theo ID và so sánh desired configuration.
6. Chỉ PUT update khi cấu hình thực sự khác.
7. Không tạo task mới chỉ vì request create trước đó timeout; tìm lại task theo name/type trước khi retry.

Tên task không thay thế task ID. Hai task khác nhau có thể dùng cùng display name; automation nên duy trì mapping giữa task name, type, ID, environment và owner.

## 6. Cấu hình lịch chạy

Task API dùng field frequency. Các schedule được Sonatype liệt kê:

| Schedule | Ý nghĩa |
| --- | --- |
| manual | Chỉ chạy thủ công/API |
| once | Chạy một lần vào thời điểm bắt đầu |
| hourly | Lặp theo giờ |
| daily | Lặp hằng ngày |
| weekly | Lặp theo ngày trong tuần |
| monthly | Lặp theo ngày trong tháng |
| cron | Lịch theo CRON expression; tương ứng Advanced trong UI |

Các thuộc tính thường gặp:

| Field | Ý nghĩa |
| --- | --- |
| schedule | Kiểu lịch |
| startDate | Unix timestamp milliseconds cho thời điểm bắt đầu; không áp dụng với manual |
| timeZoneOffset | Offset timezone; mặc định GMT/0 nếu không truyền |
| recurringDays | Các ngày lặp; weekly dùng 1–7, monthly dùng 1–31 theo tài liệu |
| cronExpression | CRON expression khi schedule là cron |

### 6.1. Chú ý timezone

Không mặc định task chạy theo timezone người thao tác hoặc browser. Tài liệu API nêu mặc định GMT (0) nếu không truyền timezone offset. Với hệ thống tại Việt Nam, nếu muốn schedule theo giờ địa phương, truyền +07:00 nếu instance chấp nhận và xác minh trên UI/GET task.

Lịch once không có nghĩa chạy ngay lập tức nếu startDate đặt ở tương lai. Với manual, dùng endpoint Run để kích hoạt khi cần.

### 6.2. Cron expression

Ví dụ cấu hình theo kiểu Quartz CRON được UI/API Nexus minh họa:

```json
{
  "schedule": "cron",
  "timeZoneOffset": "+07:00",
  "cronExpression": "0 0 2 * * ?"
}
```

Ví dụ biểu đạt chạy lúc 02:00 theo timezone cấu hình. Xác nhận cú pháp CRON và timezone với template/help của phiên bản; đừng lấy biểu thức cron 5 field của Linux rồi mặc định tương thích với Quartz 6 field. Kiểm tra nextRun sau khi lưu task.

### 6.3. Lịch bảo trì và tác động vận hành

Tránh đặt nhiều task nặng chạy đồng thời như blob cleanup, rebuild index, compaction/maintenance và backup. Trước khi lên lịch:

- Kiểm tra task chạy lâu trong giờ cao điểm.
- Tránh overlap với backup/restore hoặc migration.
- Đặt cửa sổ bảo trì và owner.
- Xem tác động task trên blob store, database, CPU, heap và I/O.
- Với task ảnh hưởng dữ liệu, chạy thử trên staging và review release note.

## 7. Chạy, theo dõi và dừng task

### 7.1. Chạy task

Endpoint:

```text
POST /service/rest/v1/tasks/{id}/run
```

Ví dụ:

```bash
curl --include --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID/run"
```

Tài liệu Tasks API minh họa response 204 No Content. Response này chỉ xác nhận yêu cầu Run được chấp nhận; không chứa kết quả cuối cùng của task.

### 7.2. Theo dõi execution

Sau Run, gọi GET task theo ID và đọc:

- currentState: task đang WAITING, RUNNING hoặc trạng thái tương ứng của phiên bản.
- lastRunResult: kết quả lần chạy cuối khi có.
- lastRun: thời điểm chạy gần nhất.
- message: thông tin tiến trình hoặc lỗi nếu task cung cấp.
- nextRun: lịch tiếp theo nếu task được schedule.

Không hardcode toàn bộ state enum nếu API version có thêm trạng thái. Xử lý trạng thái chưa biết như trạng thái cần điều tra, không tự coi là success.

### 7.3. Polling có deadline và backoff

```text
run task → record accepted time
repeat until deadline:
    GET task by ID
    record currentState, lastRunResult, lastRun, message
    if task is running or waiting for execution:
        sleep with bounded backoff
        continue
    if lastRunResult indicates success for this run:
        mark execution successful
        stop
    if lastRunResult indicates failure:
        collect logs and alert
        stop
if deadline exceeded:
    mark execution timed out/unknown
    inspect Nexus logs and state before retry
```

Dùng backoff tăng dần, có jitter và deadline tổng. Ví dụ poll mỗi 2, 5, 10, 20 rồi 30 giây thay vì gọi API liên tục mỗi 100 ms. Với task chạy nhiều giờ, polling thưa hơn và dùng monitoring/alert bổ sung.

Một GET response có thể trả lastRunResult của lần chạy trước nếu task mới chỉ vừa nhận yêu cầu Run. Vì thế nên lưu baseline trước khi kích hoạt, ghi timestamp/request ID, sau đó xác định lastRun đã tiến lên và trạng thái kết quả thuộc lần chạy mới. Không chỉ kiểm tra lastRunResult == OK mà không đối chiếu timestamp.

### 7.4. Dừng task

Endpoint:

```text
POST /service/rest/v1/tasks/{id}/stop
```

Ví dụ:

```bash
curl --include --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --request POST \
  "$NEXUS_URL/service/rest/v1/tasks/$TASK_ID/stop"
```

Không phải task nào cũng phản hồi cancellation. Sonatype minh họa HTTP 409 Conflict khi gửi Stop cho task không chạy. 409 trong tình huống này có nghĩa task không ở trạng thái running khi yêu cầu dừng được xử lý; không nhất thiết là lỗi server.

Stop là yêu cầu hủy, không đảm bảo mọi thay đổi đã thực hiện trước đó được rollback. Với cleanup hoặc task đã ghi dữ liệu, xác minh trạng thái repository sau khi dừng.

## 8. Cập nhật và xóa task an toàn

### 8.1. Cập nhật

Endpoint:

```text
PUT /service/rest/v1/tasks/{taskId}
```

Ví dụ cập nhật schedule:

```json
{
  "name": "Cleanup unused tags - weekly",
  "enabled": false,
  "frequency": {
    "schedule": "weekly",
    "startDate": 0,
    "timeZoneOffset": "+07:00",
    "recurringDays": [1]
  }
}
```

Payload minh họa field chung; dùng schema GET/template cho task type thực tế. Task type có thể immutable khi update. Giữ field task-specific mà template yêu cầu; không gửi payload thiếu field rồi giả định Nexus giữ nguyên mọi cấu hình cũ.

Trước PUT:

1. GET task hiện tại và lưu snapshot cấu hình.
2. Lấy template nếu chưa rõ field.
3. So desired state với current state.
4. Nếu task đang RUNNING, cân nhắc đợi hoàn tất hoặc dừng có kiểm soát.
5. PUT update, sau đó GET lại và xác minh schedule/enabled.

### 8.2. Xóa

Endpoint:

```text
DELETE /service/rest/v1/tasks/{id}
```

Chỉ xóa task definition khi đã xác nhận đúng task ID/name/type, task không đang chạy, owner xác nhận task không còn được sử dụng, cấu hình đã được lưu và tác động đã được đánh giá. Xóa task không đồng nghĩa xóa artifact hay hoàn tác công việc task từng thực hiện.

Không dùng DELETE như cách reset khi task báo lỗi. Giữ task và execution evidence để điều tra trước.

## 9. Workflow quản lý task bằng automation client

```mermaid
flowchart TD
    A["Load desired task config"] --> B["GET task list / templates"]
    B --> C{"Task exists?"}
    C -- "No" --> D["POST create from template"]
    C -- "Yes" --> E["GET task by ID"]
    E --> F{"Config drift?"}
    F -- "Yes" --> G["PUT update"]
    F -- "No" --> H["Keep existing task"]
    D --> I["Persist task ID"]
    G --> I
    H --> I
    I --> J{"Run now?"}
    J -- "Yes" --> K["POST run"]
    J -- "No" --> L["Wait for schedule"]
    K --> M["Poll GET task"]
    L --> N["Monitor next/last run"]
    M --> O["Record result"]
    N --> O
```

### 9.1. Bản ghi execution

| Field | Mục đích |
| --- | --- |
| Nexus instance/environment | Phân biệt dev/staging/prod |
| Task ID, name, type | Nhận diện task |
| Config hash/version | Biết cấu hình nào đã chạy |
| Trigger source | Manual, CI pipeline, schedule |
| Requested at/by | Audit |
| Run accepted response | HTTP code và thời điểm |
| LastRun before/after | Xác định execution mới |
| Current state/result/message | Kết quả |
| Duration | Phát hiện task chạy lâu |
| Log reference | Điều tra lỗi |
| Correlation/build ID | Liên kết với CI release |

Lưu dữ liệu ở monitoring database, artifact hoặc hệ thống log được tổ chức phê duyệt. Không lưu secret hoặc response có dữ liệu nhạy cảm ngoài nhu cầu.

### 9.2. Tránh chạy trùng và race condition

Hai pipeline có thể cùng phát hiện task cần chạy và cùng POST Run. Nếu task không cho chạy đồng thời, một request có thể bị từ chối; nếu task cho phép overlap, repository chịu tải không cần thiết.

Kiểm soát:

- Dùng distributed lock ở orchestration layer theo Nexus instance + task ID.
- Trước Run, GET task và xác nhận trạng thái phù hợp.
- Ghi execution intent/idempotency key trong hệ thống gọi API, dù endpoint task không tự cung cấp idempotency key.
- Không retry POST Run mù sau network timeout; GET task trước để xác định request đầu có được nhận không.
- Giới hạn số task nặng chạy song song.

Không giả định POST lặp là idempotent. Với cleanup/rebuild task, chạy trùng có thể tăng tải hoặc cạnh tranh storage.

## 10. Theo dõi kết quả, log và metrics

Task API cho biết state/result ở mức task. Khi task thất bại, liên kết thời điểm với Nexus application logs, request logs, database/blob store metrics và system status.

Thông tin cần theo dõi: currentState, lastRunResult, message, lastRun, nextRun; số lần thất bại liên tiếp; duration; task RUNNING lâu hơn baseline; task WAITING quá lâu; task bị disable ngoài kế hoạch; CPU, heap/GC, thread pool, database latency và blob store free space/IOPS.

### 10.1. System status và metrics API

Sonatype công bố status và metrics endpoint theo version:

| Endpoint | Có từ | Dùng để |
| --- | --- | --- |
| /service/rest/v1/status | 3.16.0 | Sẵn sàng cho read operations |
| /service/rest/v1/status/writable | 3.16.0 | Instance có thể nhận write (không frozen) |
| /service/rest/v1/status/check | 3.20.0 | System status checks; yêu cầu quyền |
| /service/rest/metrics/data | 3.81.0 | JSON metrics |
| /service/rest/metrics/ping | 3.81.0 | HTTP connector ping |
| /service/rest/metrics/threads | 3.81.0 | Thread dump |
| /service/rest/metrics/prometheus | 3.81.0 | Metrics định dạng Prometheus |

Trước 3.81.0, metrics endpoint dùng path /service/metrics/... theo tài liệu Sonatype. Các metrics endpoint yêu cầu administrator hoặc privilege nx-metrics-all. /status/check cũng cần quyền; response 200 không đồng nghĩa mọi check đều pass, phải đọc body chi tiết. /status và /status/writable biểu diễn lỗi bằng 503. Kiểm tra version trước khi tích hợp. Xem [System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository).

### 10.2. Alert

| Điều kiện | Phản ứng |
| --- | --- |
| lastRunResult là failure | Alert owner và đính task ID/log reference |
| Task RUNNING vượt timeout baseline | Kiểm tra tiến trình, tài nguyên và task log |
| Task WAITING sau nextRun bất thường | Kiểm tra scheduler/lifecycle và server state |
| Task disabled ngoài change window | Xác minh thay đổi và owner |
| Task failure lặp liên tiếp | Dừng auto-retry, mở incident |
| Nexus writable status 503 | Dừng workflow ghi/publish và kiểm tra instance |
| Blob store gần đầy | Escalate trước khi cleanup task hoặc upload mới gây lỗi |

## 11. Script và automation: chọn REST API trước

Một số use case cũ dùng Groovy script trong Nexus để tạo repository, user, task hoặc logic quản trị. Sonatype thông báo hỗ trợ Groovy scripting dự kiến end-of-life vào tháng 12/2026 và khuyến nghị dùng UI/REST API làm phương án được hỗ trợ cho tự động hóa cấu hình. Nếu chức năng chưa có API/UI, gửi feature request thay vì xây thêm phụ thuộc lâu dài vào script.

Khi phải duy trì script legacy trong giai đoạn chuyển đổi:

- Inventory script, task gọi script, owner và tác động.
- Xác định API/UI thay thế.
- Không cho script chạy với admin quyền rộng nếu không cần.
- Version control source, review và audit execution.
- Lập thời hạn chuyển đổi theo thông báo Sonatype.

Task API quản lý lịch/chạy task; nó không biến mọi script thành API được hỗ trợ lâu dài. Xem [Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html).

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 401 Unauthorized | Credential sai/hết hạn hoặc endpoint yêu cầu auth khác | Kiểm tra service account, token và HTTPS |
| 403 Forbidden | Thiếu nexus-tasks hoặc privilege thao tác | Kiểm tra role và endpoint permission |
| 404 khi gọi API | Sai path/base URL, task ID không tồn tại hoặc URL encoding sai | Đối chiếu swagger.json và task ID |
| 400 khi create/update | Payload thiếu field hoặc sai type | GET task template và so schema |
| 409 khi stop | Task không chạy tại thời điểm Stop | GET task state; không coi là server failure mặc định |
| 204 từ Run nhưng không thấy success | 204 chỉ accepted; task vẫn chạy hoặc sau đó thất bại | GET theo ID và xem lastRunResult |
| Task create bị trùng | Pipeline retry sau response timeout | List tasks, tìm theo name/type trước POST lại |
| Task chạy sai giờ | timeZoneOffset/startDate không đúng | GET task, kiểm tra nextRun/timezone |
| Task không chạy theo cron | Sai dialect hoặc timezone | Lấy template, kiểm tra cronExpression/nextRun |
| Task dừng không được | Task type không hỗ trợ cancellation hoặc đã hoàn tất | Đọc task docs/log và state |
| List task thiếu item | Response có continuationToken | Tiếp tục theo pagination contract |
| GET task báo result cũ | Lần Run mới chưa bắt đầu/lastRun chưa cập nhật | So baseline và timestamp |
| API query trả 404 trên Nexus mới | URL không RFC 3986 compliant | Percent-encode ký tự đặc biệt |
| Metrics endpoint 404 | Dùng path không phù hợp version | Kiểm tra version và endpoint path |

### Quy trình điều tra nhanh

1. Đọc swagger.json của instance và xác nhận endpoint.
2. GET task list; lọc đúng type/name và lấy task ID.
3. GET task template nếu create/update payload lỗi.
4. Kiểm tra quyền nexus-tasks và quyền cụ thể.
5. Đối chiếu currentState, lastRun, lastRunResult, nextRun và message.
6. Mở Nexus application log tại timestamp execution.
7. Kiểm tra system status, database và blob store nếu task thất bại do backend.
8. Sửa nguyên nhân trước khi retry; không tạo task mới để che lỗi.

## 13. Bài thực hành: tạo và theo dõi task cleanup qua API

**Bối cảnh lab:** Nexus self-hosted có một repository test riêng, service account ci-task-operator với quyền task phù hợp và một task cleanup test. Chỉ thao tác trên repository/dữ liệu thử nghiệm; không chạy cleanup thử nghiệm trên production.

### Thực hiện

1. **Khám phá:** tải /service/rest/swagger.json và /service/rest/v1/tasks/templates; lưu version Nexus và type ID có sẵn.
2. **Inventory:** GET /service/rest/v1/tasks; ghi ID/name/type/state/last result/next run.
3. **Template:** GET template của task cleanup được chọn; xác định required fields và field đặc thù.
4. **Tạo task:** POST task với tên nhận diện rõ, schedule manual hoặc daily/cron trong lab và config repository test.
5. **Persist:** lưu task ID, type, desired config hash và owner trong hệ thống automation.
6. **Run:** POST /tasks/{id}/run; ghi HTTP response và thời điểm accepted.
7. **Poll:** GET /tasks/{id} theo backoff có deadline; lưu currentState, lastRun, lastRunResult và message.
8. **Verify effect:** kiểm tra kết quả chức năng trên repository test; không chỉ dựa status field.
9. **Failure test:** dùng cấu hình không hợp lệ trên task lab để quan sát failure; thu thập log và alert.
10. **Stop test:** với task chạy đủ lâu trong lab, POST stop và xác nhận behavior; thử stop khi task không chạy để quan sát 409.
11. **Update:** PUT sửa frequency hoặc enabled; GET lại để xác nhận cấu hình mới.
12. **Delete:** xóa task test sau khi xác nhận không chạy; lưu execution evidence trước khi xóa.
13. **Monitoring:** gọi status endpoint/metrics phù hợp phiên bản và thử alert task failure.
14. **Runbook:** ghi task owner, purpose, schedule/timezone, repository scope, privilege, timeout và rollback/disable steps.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| API-TASK-01 | Khám phá đúng OpenAPI của instance | swagger.json và version |
| API-TASK-02 | Liệt kê task và xử lý continuationToken | Inventory hoàn chỉnh |
| API-TASK-03 | Lấy template đúng task type | Template response |
| API-TASK-04 | Tạo task với payload hợp lệ | HTTP response và task ID |
| API-TASK-05 | Task schedule/timezone đúng yêu cầu | GET task và nextRun |
| API-TASK-06 | Run được yêu cầu thành công | HTTP response 204 hoặc contract |
| API-TASK-07 | Theo dõi đúng execution mới | currentState/lastRun/lastRunResult |
| API-TASK-08 | Verify tác động cleanup thực tế | Repository test evidence |
| API-TASK-09 | Stop/409 được xử lý đúng | Task state và request log |
| API-TASK-10 | Update/delete đúng task ID | GET sau update và delete record |
| API-TASK-11 | Credential/role least privilege | Service account và permission review |
| API-TASK-12 | Có alert, dashboard và runbook | Monitoring evidence |

**Câu hỏi tự kiểm tra:** Vì sao phải lấy task template trước khi POST create? HTTP 204 từ Run chứng minh điều gì? Vì sao phải so lastRun trước/sau khi chạy task? nexus-tasks dùng cho mục đích gì? Schedule cron trong API khác gì schedule hiển thị trong UI? Vì sao phải lưu task ID thay vì chỉ lưu name? Khi nào response 409 từ Stop là kết quả dự kiến? Metrics endpoint khác task status endpoint thế nào? Vì sao không nên retry POST Run mù sau network timeout?

Người học đạt yêu cầu khi tạo được task đúng schema, kích hoạt task, theo dõi đúng execution mới đến kết quả cuối, xác minh tác động trên repository thử nghiệm và lưu bằng chứng vận hành có thể audit.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Tasks API](https://help.sonatype.com/en/tasks-api.html): list/get/create/update/run/stop/delete task, templates, frequency và response fields.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): quyền nexus-tasks, trạng thái, lịch, lần chạy gần nhất và task maintenance.
- [Sonatype — Automation](https://help.sonatype.com/en/automation.html): REST API, OpenAPI/Swagger theo instance và URL parsing.
- [Sonatype Support — System Status and Metrics REST API](https://support.sonatype.com/hc/en-us/articles/226254487-System-Status-and-Metrics-REST-API-for-Sonatype-Nexus-Repository): status và metrics endpoints theo version.
- [Sonatype — Managing and Running Scripts](https://help.sonatype.com/en/managing-and-running-scripts.html): script execution hiện tại và mốc EOL Groovy scripting.
