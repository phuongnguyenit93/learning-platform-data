# Theo dõi việc dùng phiên bản cũ, quota và các tích hợp ít hoạt động

> **Chương:** Khả năng quan sát và vận hành API  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một nền tảng đào tạo đã công bố API v2 cho đối tác. Dashboard cho thấy phần lớn lưu lượng dùng v2, còn v1 chỉ chiếm một tỷ lệ nhỏ. Đội vận hành định ngừng v1 vì “gần như không còn ai gọi”. Cùng lúc, một đối tác khác liên tục nhận `429 Too Many Requests` sau khi chạy đồng bộ dữ liệu và một hệ thống báo “mất tích hợp” do không có request nào trong 20 ngày. Nhưng đối tác đầu tiên chạy **batch cuối tháng**, còn hệ thống thứ hai là **môi trường dự phòng** chỉ hoạt động khi cần. Quyết định dựa vào RPS tức thời có thể gây gián đoạn nghiệp vụ.

Ba câu hỏi vận hành cần trả lời riêng:
1. **Ai còn phụ thuộc phiên bản API cũ**, qua endpoint nào, tần suất nào và có kế hoạch chuyển đổi chưa?
2. **Ai đang dùng bao nhiêu quota**, vì giới hạn nào bị chặn, còn bao nhiêu ngân sách và khi nào có thể cạn?
3. **Tích hợp nào ít hoạt động hoặc im lặng bất thường**, và im lặng đó là trạng thái mong đợi hay sự cố?

Bài thuộc học phần `INTEGRATION_API_FUNDAMENTALS`, nơi API được xem như **hợp đồng giao tiếp giữa các hệ thống** bao gồm request–response, dữ liệu, HTTP, lỗi, version/compatibility, bảo mật, độ tin cậy và hiệu năng. Theo dõi usage không chỉ để vẽ biểu đồ; nó phải hỗ trợ các quyết định **không cắt nhầm client, không làm lộ dữ liệu và không đánh đồng attempt với nghiệp vụ thành công**.

**Quy ước:** mọi tên miền `example.test`, client ID, tenant ID, version, ngưỡng quota, lịch nghiệp vụ và dữ liệu ví dụ là **giả định phục vụ học tập**, không phải cấu hình một nhà cung cấp thật. Ngưỡng chính sách cần được đặt theo hợp đồng, telemetry và rủi ro của hệ thống đang vận hành.

Sau bài, bạn có thể:
1. Phân biệt **API version**, phiên bản SDK, bản deploy và resource validator/ETag.
2. Xây **inventory tích hợp** với owner, environment, version, phương thức xác thực, tần suất kỳ vọng và mức độ quan trọng.
3. Thiết kế **metrics, logs, traces và audit events** để nhận diện version được phục vụ, loại request, lỗi, quota và lịch sử hoạt động.
4. Theo dõi v1/v2 theo **consumer cohort**, không chỉ tỷ lệ traffic tổng.
5. Hiểu và phân biệt **rate limit**, usage quota, concurrency limit, budget và phần việc bất đồng bộ.
6. Tính **quota remaining, tốc độ tiêu thụ, thời điểm dự kiến hết** với giả định rõ ràng.
7. Phân loại tích hợp **active, low-activity, expected-idle, suspected-broken, retired hoặc unknown** dựa trên bằng chứng.
8. Thiết kế cảnh báo, runbook, liên lạc đối tác và quy trình **deprecation/sunset** không dựa vào một dashboard đơn lẻ.
9. Kiểm soát **cardinality, privacy, tenant isolation, log retention và sai lệch telemetry**.
10. Viết các acceptance tests và checklist vận hành cho API đang được nhiều hệ thống tích hợp sử dụng.

## 1. Quan sát phải phục vụ quyết định hành động

Một con số như “v1 còn 2% RPS” chưa trả lời được:
- 2% đó đến từ **một đối tác quan trọng** hay nhiều client thử nghiệm?
- Có bao nhiêu **ứng dụng đã đăng ký** vẫn được phép gọi v1 dù chưa phát request trong cửa sổ quan sát?
- Request là **nghiệp vụ thành công**, retry lỗi hay bot không xác thực?
- v1 có đang phục vụ **POST tạo tác dụng phụ** thay vì chỉ GET không?
- Có batch cuối tháng, hằng quý, webhook, disaster recovery hoặc thiết bị ngoại tuyến?
- Caller có owner và ngày migrate đã cam kết chưa?
- Collector có đầy đủ dữ liệu trong thời gian đo không?

Vì vậy, báo cáo vận hành nên tạo **một quyết định cụ thể**: liên hệ owner nào, tăng/giảm quota nào, cần điều tra sự cố nào, và phiên bản nào có thể ngừng theo quy trình.

### 1.1. Những loại quyết định khác nhau

| Câu hỏi | Dữ liệu cần thiết | Hành động |
| --- | --- | --- |
| V1 còn được dùng? | Resolved API version, distinct consumers, endpoint, last seen. | Lập migration cohort. |
| Một tenant sắp hết quota? | Limit, used, remaining, reset time, burn rate. | Cảnh báo/điều chỉnh nhịp hoặc cấp thêm theo chính sách. |
| Batch cuối tháng không chạy? | Lịch dự kiến, last success, completion evidence. | Kiểm job/credential/owner, không tự coi “idle” là nghỉ dùng. |
| 429 tăng đột biến? | Rate limit dimension, burst, attempts, retries, tenant. | Chặn retry storm, điều chỉnh client đúng contract. |
| Có thể sunset v1? | Usage dài hạn, owner acknowledgments, contract deadlines, rollback. | Phê duyệt ngừng hỗ trợ có kiểm soát. |
| Mất telemetry? | Pipeline health, ingest lag, dropped events, clock skew. | Khôi phục giám sát trước khi kết luận consumer vắng mặt. |

**Không coi một dashboard có đường biểu đồ giảm là bằng chứng rằng có thể tắt hệ thống.**

## 2. Phân biệt bốn loại phiên bản

| Loại | Ví dụ | Vai trò |
| --- | --- | --- |
| **API contract version** | `/v1/courses`, `Api-Version: 2`, `Accept: application/vnd.learning.v2+json` | Quy tắc request/response client đang sử dụng. |
| **SDK/client application version** | `partner-sdk/3.4.1`, ứng dụng mobile release 8.2 | Phiên bản thư viện/chương trình caller. |
| **Server deployment/build version** | `api-service build 2026.11.27.3` | Binary/cấu hình backend đang phục vụ. |
| **Resource/representation version** | `ETag: "cert-repr-9"` | Validator cho conditional requests, không chọn API contract. |

Một SDK release mới có thể vẫn gọi API v1. Một server deploy mới có thể phục vụ đồng thời v1/v2. ETag mới không có nghĩa caller nâng API version.

### 2.1. Quan sát **phiên bản thực sự được chọn**

Tùy thiết kế:
- URL: `/v1/...`, `/v2/...`.
- Header: `Api-Version: 2` do API quy định.
- Media type: `Accept: application/vnd.learning.course.v2+json`.
- Registration/default: API có thể gắn version mặc định theo chính sách.

**Không chỉ dựa vào chuỗi raw từ caller.** Gateway/server phải áp parser/routing đúng contract và ghi **`resolved_api_version` sau khi chọn**, kèm `version_selection_method` và kết quả resolve. Nếu request khai v9 nhưng bị từ chối, không ghi rằng server “đã phục vụ v9”.

## 3. Mô hình dữ liệu inventory cho từng tích hợp

Một **integration inventory** liên kết danh tính kỹ thuật, chủ sở hữu và kỳ vọng hoạt động. Đây là phần mà HTTP metrics đơn thuần không thể thay thế.

| Trường | Ý nghĩa |
| --- | --- |
| `integration_id` | Định danh ổn định của một tích hợp/ứng dụng đã đăng ký, không phải access token. |
| `consumer_owner` | Đầu mối chịu trách nhiệm và kênh liên hệ được phê duyệt. |
| `organization/tenant_scope` | Phạm vi tổ chức và quyền, có bảo vệ dữ liệu. |
| `environment` | Sandbox/production; không trộn số liệu. |
| `auth_registration` | Client/app registration, OAuth flow/API key metadata; **không lưu secret**. |
| `allowed_versions` | API versions được phép theo policy. |
| `observed_versions` | Versions được dùng thực tế trong cửa sổ đã chọn. |
| `critical_workflows` | Ví dụ đồng bộ chứng chỉ, nhận webhook, tra cứu khóa học. |
| `expected_schedule` | Liên tục, 5 phút/lần, hằng ngày, cuối tháng, hằng quý, dự phòng. |
| `expected_signal` | API call, job completion, webhook ack hay heartbeat đã định nghĩa. |
| `last_request_at` | Request cuối quan sát được, không đồng nghĩa thành công. |
| `last_success_at` | Lần cuối đáp ứng tiêu chí nghiệp vụ thành công. |
| `last_business_completion_at` | Job/đồng bộ hoàn tất nghiệp vụ lần gần nhất. |
| `contract_status` | Active/deprecated/migration-committed/sunset/retired. |
| `lifecycle_note` | Kế hoạch chuyển đổi, ngoại lệ đã duyệt, mốc liên hệ. |

### 3.1. Có đăng ký không đồng nghĩa có traffic

Một app có thể:
- Chưa từng kích hoạt sau onboarding;
- Dừng do token hết hạn;
- Chỉ được dùng trong DR;
- Dùng một webhook push mà **không gọi REST endpoint**;
- Chạy batch ít lần;
- Có chủ sở hữu không còn làm việc;
- Bị thu hồi quyền nhưng vẫn còn record lịch sử.

Do đó cần giữ cả **registration inventory** và **observed activity**, không dùng một dữ liệu để thay dữ liệu kia.

### 3.2. Không coi user agent là danh tính đáng tin

`User-Agent` có thể thiếu hoặc bị giả mạo; IP có thể là NAT/proxy dùng chung; path/token prefix có thể thay đổi. Ưu tiên **client_id hoặc integration_id đã xác minh tại authentication/gateway**, rồi mapping sang tenant/owner qua kho registry được bảo vệ. Với request chưa xác thực, đặt nhóm `unknown/unattributed`; không đoán tenant chỉ từ IP.

## 4. Chuẩn hóa sự kiện quan sát ở gateway và service

Một request có thể đi qua:

```mermaid
flowchart LR
    C[Partner Client] --> G[Gateway / Auth / Version Router]
    G --> A[API Service]
    A --> D[(Database)]
    A --> Q[Async Queue / Worker]
    G --> M[Metrics Aggregation]
    G --> L[Structured Request Events]
    A --> T[Traces + Outcome]
    Q --> O[Job Completion Events]
    L --> W[Usage Warehouse]
    O --> W
    W --> I[Integration Inventory Join]
    I --> R[Version / Quota / Dormancy Reports]
```

Gợi ý trách nhiệm:
- **Gateway**: route, resolved version, auth result, quota decision, status, request duration.
- **API service**: business outcome, resource-level authorization, retries, dependencies.
- **Worker**: accepted/running/terminal job state, delivery failures.
- **Registry**: owner, expected schedule, contract version và lifecycle.
- **Analytics**: aggregate có kiểm soát, cảnh báo và quyết định vận hành.

**Một event chỉ nên được tính một lần theo quy tắc đã định**, không cộng request log gateway với application log như hai HTTP calls riêng.

## 5. Ví dụ structured request event đã tối giản

```json
{
  "observedAt": "2026-11-27T08:30:00Z",
  "requestId": "req_demo_9101",
  "environment": "production",
  "routeTemplate": "GET /courses/{courseId}",
  "httpMethod": "GET",
  "requestedVersion": "1",
  "resolvedApiVersion": "1",
  "versionSelectionMethod": "URL",
  "authResult": "AUTHENTICATED",
  "integrationId": "int_demo_legacy_a",
  "tenantClass": "partner-business",
  "responseStatus": 200,
  "durationMs": 142,
  "quotaPolicyId": "partner-read-minute",
  "quotaDecision": "ALLOW",
  "businessOutcome": "READ_SUCCEEDED"
}
```

**Đây là schema gợi ý, không phải chuẩn log bắt buộc.** Những nguyên tắc quan trọng:
- `routeTemplate` thay cho path thật có ID tùy ý.
- `integrationId` là định danh đã xác minh, không phải credential hoặc PII.
- `requestedVersion` khác `resolvedApiVersion`; có thể `null` khi thiếu selector.
- `quotaPolicyId` cho biết quy tắc bị áp, không tiết lộ khóa nội bộ.
- `businessOutcome` chỉ được đặt khi hệ thống có bằng chứng; `202` chưa phải terminal success.
- Không log Authorization, API key, session cookie, private key, raw payload chứa học viên hay response body nhạy cảm.
- Phân quyền truy cập log, thời gian lưu và quy trình xóa phải theo chính sách bảo mật/dữ liệu.

### 5.1. Còn request không xác thực?

Một request `401` có thể không có `integrationId` đáng tin. Đừng gán nó cho một đối tác dựa trên client ID chưa được xác minh. Có thể lưu **unattributed failed request** theo route/version request mà không gắn danh tính cho đến khi có dữ liệu đáng tin. Nếu auth server biết một client registration bị sai secret, việc liên kết vào inventory cần theo policy audit an toàn và nguồn dữ liệu có thẩm quyền.

## 6. Metrics, logs, traces và audit giải quyết bốn câu hỏi khác nhau

| Nguồn | Mạnh ở điểm nào | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Metrics** | Xu hướng, alert, aggregate nhanh. | RPS v1/v2; 429 rate; quota burn. | High-cardinality labels tốn chi phí. |
| **Structured logs/events** | Điều tra một request và làm thống kê theo integration. | Request ID, selected version, quota policy. | Retention, ingest loss, dữ liệu nhạy cảm. |
| **Distributed traces** | Lý do request/job chậm, đường đi qua service. | 429 ở gateway hay retry sang downstream? | Sampling; không dùng một trace để tính tổng traffic. |
| **Audit/config events** | Ai cấp/sửa/revoke quota/version/credentials. | Nâng quota từ 100k lên 150k. | Không thay số liệu usage thực tế. |

Khi quyết định sunset v1, hãy kết hợp **aggregation dài hạn + registry owner + evidence business usage + status của telemetry**. Một span trace không thể cho biết có bao nhiêu client đang dùng v1 trong 90 ngày.

### 6.1. Thiết kế labels ít cardinality

**Phù hợp cho metrics:**
- `api_version`: v1/v2/unknown;
- `route_template` hoặc operation class được chuẩn hóa;
- `environment`;
- `status_class` 2xx/4xx/5xx hoặc nhóm lỗi giới hạn;
- `quota_policy` từ tập được quản lý;
- `client_tier` hoặc consumer cohort hữu hạn.

**Cần cân nhắc trước khi làm label:**
- `integration_id` nếu số lượng lớn;
- `tenant_id`;
- `user_id`;
- `request_id`, `operation_id`;
- Raw URL/path có UUID/ID;
- Token/IP/credential hash.

Prometheus-like metrics với một label riêng cho mỗi request có thể làm bùng nổ số time series. Giữ detail ở log/event store truy cập hạn chế rồi aggregate thành cohort có cardinality kiểm soát.

## 7. Cách đếm traffic đúng khi phân tích version cũ

Một chỉ số “v1 requests” phải nói rõ:
- **Requests vào** trước hay sau authentication?
- Chỉ request có **resolved version v1** hay tất cả có path text chứa `v1`?
- Đếm gateway attempts, application executions, hay business completions?
- Có bao gồm `401`, `403`, `404`, `429`, `5xx`?
- Có phân biệt requests do retry không?
- Có thử nghiệm synthetic/health check không?
- Thời gian theo UTC, minute/day/month và region nào?

### 7.1. Phân biệt attempt, accepted và success

```mermaid
flowchart TD
    A[HTTP attempt nhận ở edge] --> B{Xác thực và route?}
    B -->|Fail| C[401 / 404 / invalid version]
    B -->|Pass| D{Quota/authorization?}
    D -->|Reject| E[429 / 403]
    D -->|Allow| F{Đồng bộ hay async?}
    F -->|Sync| G[2xx / 4xx / 5xx theo xử lý]
    F -->|Async| H[202 accepted]
    H --> I[Pending / Running]
    I --> J[Terminal success / failure]
```

Các đại lượng:
- `attempts`: số request HTTP nhận thấy ở edge.
- `authenticated_requests`: những request đã gắn danh tính đáng tin.
- `admitted_requests`: request vượt qua rate/quota gate và được xử lý theo contract.
- `http_success_responses`: status 2xx (nhưng 202 chưa phải job hoàn thành).
- `business_success`: nghiệp vụ được xác nhận hoàn tất; một workflow có thể gồm nhiều HTTP attempts.
- `quota_rejected`: requests bị từ chối do policy quota/rate.
- `timeouts/transport_failures`: request không có response hợp lệ.

**Không cộng tất cả retry attempts để suy ra số chứng chỉ được cấp**, và không coi 202 là certificate đã phát hành.

### 7.2. Đếm cả “version cũ bị từ chối”

Khi v1 bị deprecated/sunset, có thể còn request tới `/v1/...` trả 404/410 hoặc lỗi version khác. Chúng **không là v1 served success**, nhưng cho thấy caller vẫn cố dùng client cũ. Dashboard migration nên tách:
1. **Legacy served successfully**;
2. **Legacy attempted but rejected**;
3. **Unknown/unsupported version requested**.

Nếu chỉ xem 2xx trên v1 sau sunset, biểu đồ bằng 0 rất dễ tạo kết luận sai “không ai dùng nữa”.

## 8. Đếm distinct consumers không đơn thuần là đếm RPS

Một đối tác GET v1 1 triệu lần/ngày có thể khiến v1 chiếm 90% traffic, trong khi 50 đối tác khác chỉ gọi một lần/tháng. Ngược lại, v1 còn 0,1% RPS nhưng gồm 10 giao dịch giá trị cao mỗi tháng.

Nên có hai báo cáo:
- **Volume view:** attempts/success/bytes/cost/RPS theo version.
- **Population view:** số lượng integration được xác thực có ít nhất một lần gọi theo version và cửa sổ.

### 8.1. Ví dụ đối chiếu

| Consumer group | Số tích hợp | Request v1/30 ngày | Ý nghĩa |
| --- | ---: | ---: | --- |
| Mobile clients cũ | 420 | 40.000 | Nhiều client nhỏ, khó upgrade đồng loạt. |
| Backend partner A | 1 | 950.000 | Một tích hợp tạo phần lớn tải. |
| Batch tài chính/kiểm toán | 3 | 24 | Ít request nhưng có thể rất quan trọng. |
| Disaster recovery | 2 | 0 | Có thể vẫn được yêu cầu giữ khả năng sử dụng. |

Đây là **dữ liệu giả định**, không phải thống kê nền tảng. Phân nhóm cần có cơ sở danh tính và quyền, không dùng IP hay user-agent như nhận diện chính.

### 8.2. Đặt cửa sổ đủ dài

- 1 giờ: hữu ích để phát hiện burst/đứt luồng.
- 1 ngày: hữu ích cho tích hợp liên tục/hằng ngày.
- 7 ngày: chu kỳ tuần.
- 30–45 ngày: batch cuối tháng và nghỉ lễ tùy chính sách.
- 90 ngày hoặc dài hơn: quy trình quý/DR; có thể vẫn chưa đủ cho hệ thống chỉ dùng hằng năm.

**Không có ngưỡng 30/90 ngày chuẩn cho mọi tổ chức.** Cửa sổ phải phủ **chu kỳ nghiệp vụ + sai lệch ngày lễ + độ trễ dữ liệu + khoảng thời gian thông báo**.

## 9. Dashboard theo dõi v1/v2 nên trả lời điều gì?

Bố cục đề xuất:

| Khu vực | Chỉ số | Quyết định hỗ trợ |
| --- | --- | --- |
| **Version adoption** | Requests và distinct active integrations theo version. | Ưu tiên cohort migration. |
| **Legacy dependency** | V1 successful, failed/attempted, critical workflow usage. | Không sunset khi còn phụ thuộc. |
| **Top consumers** | Integration/owner (trong báo cáo có quyền), routes, last_seen. | Liên hệ đúng đối tác. |
| **Quota** | Used/limit/remaining/reset, 429 rate, denied units. | Ngăn quota exhaustion. |
| **Activity health** | Expected next run, last business success, missed run. | Nhận diện tích hợp hỏng. |
| **Error / latency** | 401/403/429/5xx, p95/p99 theo API version. | Phân biệt auth/quota/provider incident. |
| **Data quality** | Ingestion lag, sampling, missing attribution, dropped logs. | Biết có thể tin dashboard không. |

Cần lọc **environment, operation group, API version và time window**. Biểu đồ chung trộn sandbox với production có thể làm mức độ dùng version cũ tăng/giảm ảo.

### 9.1. Không chỉ hiển thị phần trăm adoption

Nếu 99% RPS đã dùng v2 mà 1% còn lại chứa một nghiệp vụ thanh toán/đồng bộ chứng chỉ quan trọng, việc cắt v1 có thể không chấp nhận được. Dashboard cần **mức độ quan trọng nghiệp vụ** và **số consumer còn cam kết hỗ trợ**, không chỉ phần trăm.

## 10. “Lần hoạt động gần nhất” phải được định nghĩa

Các timestamp không tương đương:
- `last_request_at`: lần HTTP attempt cuối, kể cả 401/429.
- `last_authenticated_request_at`: request cuối xác thực được caller.
- `last_successful_http_at`: response hợp lệ theo HTTP/contract.
- `last_business_completion_at`: workflow hoàn tất như đã hứa.
- `last_webhook_ack_at`: receiver xác nhận webhook; chưa chắc xử lý xong nếu ACK trước khi xử lý.
- `last_heartbeat_at`: tín hiệu sống theo giao thức heartbeat được thỏa thuận.
- `last_contact_at`: ngày chủ sở hữu xác nhận kế hoạch sử dụng.

### 10.1. Ví dụ cảnh báo sai vì chọn nhầm timestamp

Một service gửi heartbeat GET mỗi phút, nhưng batch đồng bộ chứng chỉ bị lỗi 403 suốt ba ngày. `last_request_at` vẫn luôn “mới”, nhưng `last_business_completion_at` đã cũ. Nếu chỉ nhìn last request sẽ **không phát hiện sự cố nghiệp vụ**.

Ngược lại, tích hợp DR không gọi request trong 90 ngày có thể **đúng với dự kiến**. Nên gắn timestamp với **expected schedule** và type tín hiệu.

## 11. Phân loại trạng thái tích hợp có thể vận hành được

Gợi ý một state machine, không phải chuẩn bắt buộc:

| Trạng thái | Điều kiện ví dụ | Hành động |
| --- | --- | --- |
| **ACTIVE** | Có tín hiệu đúng lịch và business outcome đạt. | Theo dõi bình thường. |
| **LOW_ACTIVITY** | Ít request hơn baseline nhưng chưa vi phạm lịch/SLO. | Review xu hướng và dự báo. |
| **EXPECTED_IDLE** | Batch tháng/quý hoặc DR đúng thời gian chờ. | Không alert outage; giữ lịch tái kiểm. |
| **MISSED_EXPECTED_RUN** | Quá thời điểm kỳ vọng mà chưa thấy hoàn tất. | Báo owner, kiểm token/job/webhook. |
| **DEGRADED** | Có requests nhưng lỗi/429/timeout tăng, business success giảm. | Điều tra ngay theo mức quan trọng. |
| **NEVER_ACTIVATED** | Đăng ký nhưng chưa hoàn thành first-use verification. | Onboarding follow-up. |
| **RETIRED** | Owner và policy đã xác nhận ngừng sử dụng. | Thu hồi quyền/credential theo quy trình. |
| **UNKNOWN** | Thiếu metadata/telemetry không đáng tin. | Điều tra dữ liệu; **không tự sunset**. |

### 11.1. “Không hoạt động” cần ngữ cảnh

Một tích hợp không gọi API trong 20 ngày:
- **Đáng báo động** nếu lịch yêu cầu 5 phút/lần;
- **Bình thường** nếu chỉ chạy ngày cuối tháng;
- **Chưa đủ thông tin** nếu không có expected schedule;
- **Có thể quan trọng** nếu là DR plan;
- **Có thể đã nghỉ hẳn** nếu owner có biên bản xác nhận retired.

**Không viết quy tắc “30 ngày không có log → xóa client registration”** áp cho tất cả.

## 12. Mô hình lịch kỳ vọng thay vì ngưỡng ngày cứng

Có thể ghi:

```yaml
integration:
  id: int_demo_monthly
  owner_group: partner-operations
  environment: production
  expected_activity:
    kind: scheduled_batch
    timezone: Asia/Ho_Chi_Minh
    schedule_description: last-business-day-of-month
    allowed_delay_hours: 12
    expected_signal: terminal-sync-success
  lifecycle:
    api_contract: v1
    migration_status: planned
```

**`schedule_description` là nhãn mô tả**, không phải cron expression được hệ thống hiểu tự động. Một lịch “ngày làm việc cuối tháng” cần **business calendar**, ngày lễ, timezone và quy tắc chuyển ngày thực sự. Thiếu chúng thì scheduler có thể báo nhầm.

### 12.1. Những trường hợp hoạt động thưa

- **Batch hằng tháng/quý:** đo theo slot run và deadline hoàn thành.
- **Mobile/offline:** có client còn cài nhưng không phát request liên tục.
- **DR system:** không có lưu lượng là bình thường; cần bài test định kỳ đã được phê duyệt.
- **Webhook-only integration:** consumer chủ yếu **nhận** request; đừng lấy “outbound GET=0” để nói không hoạt động.
- **Partner thủ công:** API chỉ được dùng khi nhân viên xử lý một tình huống ngoại lệ.
- **IoT/thiết bị vùng mạng yếu:** có thể offline lâu nhưng vẫn trong thời hạn hỗ trợ.

Với mỗi loại, chọn **expected_signal và chu kỳ quan sát khác nhau**.

## 13. Phân biệt giảm sử dụng với bị hỏng

Một tích hợp giảm từ 10.000 request/ngày xuống 1.000 có thể do:
- Migrate một phần workload từ v1 sang v2;
- Cache tốt hơn, batching hiệu quả;
- Mùa vụ/ít người dùng;
- Đổi yêu cầu nghiệp vụ;
- Token bị thu hồi làm authenticated success giảm;
- Quota/rate limit chặn;
- Provider trả 5xx;
- Collector lỗi hoặc routing đổi;
- Đối tác chuyển môi trường/region khác.

### 13.1. Quy trình chẩn đoán

1. Kiểm **telemetry pipeline health** và phạm vi environment.
2. Đối chiếu `attempts`, `authenticated`, `2xx`, `429`, `401`, `403`, `5xx`, timeouts.
3. Kiểm `resolved_api_version`: có chuyển từ v1 sang v2 thật không?
4. Kiểm **business completion** thay vì chỉ HTTP success.
5. So với **lịch dự kiến, holidays và seasonality**.
6. Kiểm quota và token rotation/expiry.
7. Đối chiếu event log, tracing và runbook trong giới hạn quyền.
8. Liên hệ owner khi còn không chắc chắn, đừng suy luận từ IP/traffic một mình.

## 14. Một phần trăm “v1 gần bằng không” có thể gây quyết định sai

Giả sử một tháng có:
- 999.000 GET v2 của một portal;
- 800 GET v1 của ba mobile clients;
- 200 POST v1 cấp chứng chỉ của một đối tác chỉ chạy cuối tháng.

V1 chỉ là:

\[
\frac{800 + 200}{999000 + 800 + 200} = 0{,}1\%
\]

**0,1% requests** không nói rằng mức độ quan trọng chỉ 0,1%. Một POST v1 có thể tạo chứng chỉ pháp lý; một client mobile cũ có thể đã cài trên thiết bị khó nâng cấp.

Cần thêm **business criticality, distinct integrations, last successful use và migration status**. Khi sunset, “0 RPS tại thời điểm xem” chỉ là một trong nhiều tín hiệu.

## 15. Quản lý version cũ như một chương trình migration

Một migration inventory có thể phân nhóm:
- **v1 ACTIVE, owner known:** đang dùng và có kênh liên hệ.
- **v1 LOW_ACTIVITY, owner known:** vẫn có lịch/nhu cầu thưa.
- **v1 EXPECTED_IDLE:** DR hoặc batch chưa đến kỳ.
- **v1 UNKNOWN OWNER:** đang dùng nhưng chưa có đầu mối chính thức.
- **v1 MIGRATED:** có bằng chứng chuyển sang v2 và không còn phụ thuộc v1 trong chu kỳ đã định.
- **v1 RETIRED:** xác nhận ngừng sử dụng, credential/permission đã được thu hồi theo chính sách.

Một bảng vận hành nội bộ có thể có:

```text
Integration          Owner         v1 last success   Expected cadence    Migration
int_demo_mobile      Mobile Team   2026-11-26        interactive         pilot v2
int_demo_partner_a   Partner Ops   2026-11-27        daily               planned
int_demo_monthly     Batch Team    2026-10-31        month-end           waiting test
int_demo_dr          Infra Ops     none recent       DR-only              scheduled drill
```

Các tên và ngày **giả định**. `none recent` không đồng nghĩa `retired` khi expected cadence là DR-only.

### 15.1. Khi nâng version không chỉ sửa URL

Một consumer có thể phải đổi:
- JSON fields/enum/nullability;
- OAuth scopes hoặc issuer/audience;
- Default pagination/filter/sort;
- Error/status/retry semantics;
- Async 202 operation handling;
- ETag/If-Match;
- Webhook event schema;
- SDK/code generation;
- Rate/quota policy.

**Theo dõi adoption v2 phải xác minh nghiệp vụ v2 thành công**, không chỉ thấy một request thử tới v2 rồi đánh dấu “migrated”.

## 16. Quota không đồng nghĩa rate limit

Cả quota và rate limit đều có thể giới hạn mức sử dụng nhưng trả lời hai câu hỏi khác nhau:

- **Usage quota:** “Trong một kỳ, caller được dùng bao nhiêu đơn vị?” Ví dụ 120.000 API calls mỗi tháng, 50.000 chứng chỉ được xử lý mỗi kỳ, hoặc một dung lượng dữ liệu.
- **Rate limit:** “Trong một khoảng ngắn, caller có thể gửi bao nhiêu yêu cầu?” Ví dụ 50 requests/giây, burst 200, token bucket refill.
- **Concurrency limit:** “Có bao nhiêu request/job đồng thời được phép trong hệ thống?” Ví dụ tối đa 10 uploads đang chạy.
- **Cost/billing budget:** “Phí hoặc tài nguyên tiêu thụ còn trong hạn mức chi tiêu?” Không nhất thiết bằng request count.
- **Fair-use/abuse controls:** Bảo vệ hạ tầng trước lưu lượng bất thường, có thể áp dụng riêng ngoài entitlement.

### 16.1. Ví dụ các giới hạn hoạt động đồng thời

Một consumer có:
- 100.000 **read calls/tháng**;
- Tối đa 50 **request/giây** cho GET;
- 10 **POST issue requests/giây**;
- Tối đa 5 **jobs cấp chứng chỉ đang xử lý**;
- Một giới hạn **2 GiB export data/ngày**.

Consumer có thể vẫn còn 30.000 read calls nhưng bị `429` do gửi 500 GET trong một giây. Hoặc còn quota API calls nhưng bị giới hạn 5 job đang chạy. **Không kết luận “quota chưa hết thì 429 là bug”** nếu contract định nghĩa nhiều giới hạn.

### 16.2. Phân biệt đơn vị tính

| Limit | Đơn vị | Cách đo |
| --- | --- | --- |
| GET rate | Request/giây hoặc token/giây. | Arrival attempts được phép tính theo policy. |
| Monthly API quota | Request/kỳ. | Usage ledger đã đối soát. |
| Job concurrency | Job đang active. | Số job terminal chưa xong, theo trạng thái thật. |
| Export volume | Bytes/giờ/ngày/tháng. | Bytes do contract quy định (raw/compressed/egress). |
| Webhook deliveries | Delivery attempts hoặc event được gửi. | Phải tách retry deliveries và unique events. |
| Business credits | Operation/certificate thành công hoặc accepted. | Cần nghĩa của “chargeable unit” rõ. |

Không thể cộng “20 job” với “300 request” thành một usage tổng nếu không có conversion/charging policy chính thức.

## 17. Hợp đồng quota phải nêu phạm vi và cửa sổ

Một quota có nghĩa khi biết:
- **Subject:** API key, OAuth client, app registration, tenant, organization hay user?
- **Resource group:** toàn API, từng endpoint, read vs write, expensive export?
- **Unit:** HTTP attempt, accepted request, successful call, job, bytes hay cost?
- **Window:** fixed calendar month, rolling 30 days, sliding window, token bucket?
- **Timezone/reset:** mốc UTC hoặc timezone kinh doanh cụ thể; DST/holiday rules nếu có.
- **Tier/policy:** giới hạn nào đã cấp và có ngoại lệ tạm không?
- **Outcome:** vượt giới hạn trả status, error code, retry guidance và khi nào được tiếp tục?
- **Concurrency:** có limit đồng thời độc lập hay không?
- **Change policy:** nâng quota có hiệu lực từ khi nào, có audit và expiration không?

### 17.1. “Tháng” không tự đủ rõ

Các khả năng:
- 00:00 UTC ngày đầu tháng đến trước ngày đầu tháng kế tiếp;
- 00:00 giờ tại timezone hợp đồng;
- Rolling 30-day window;
- Kỳ thanh toán bắt đầu ngày 15;
- Một chu kỳ sử dụng theo hợp đồng.

Ví dụ về `quotaRemaining=100` không đủ nếu không biết **policy, đơn vị và thời điểm reset**.

### 17.2. Không trộn sandbox vào production quota

Một caller có thể có hai registration/tier. Usage sandbox không được cộng vào production trừ khi contract nói rõ. Khi tổng hợp, luôn nhóm `environment` và giữ nguồn usage có thẩm quyền.

## 18. Định nghĩa “đã dùng” nhất quán qua gateway và service

Một request có thể:
1. Bị gateway chặn do rate limit;
2. Được gateway cho qua nhưng application trả 500;
3. Được application chấp nhận 202, job xử lý sau;
4. Được client retry cùng idempotency key;
5. Đi qua hai gateway do chuyển vùng.

Quota có thể tính khác nhau theo loại.

### 18.1. Bảng nguyên tắc đề xuất

| Trường hợp | Đếm HTTP attempts? | Đếm nghiệp vụ hoàn tất? | Có tính quota? |
| --- | --- | --- | --- |
| GET 200 | Có. | Tùy use case. | Theo charge policy. |
| GET 401 | Có ở edge nếu thu được. | Không. | Theo policy, thường cần phân biệt thất bại xác thực. |
| GET 403 | Có. | Không. | Theo policy, không mặc nhiên miễn phí. |
| GET 429 | Có ở edge. | Không. | Thường không coi là business success; charging policy phải công bố. |
| POST 202 | Có. | **Chưa** hoàn tất. | Có thể tính theo accepted request hoặc terminal result, phải quyết định. |
| POST retry cùng key | Nhiều attempts. | Thường cùng một ý định. | Tùy quota policy; không dùng attempts để suy unique jobs. |
| Worker xử lý thành công | Có event nghiệp vụ. | Có. | Nếu quota business tính khi completed thì dùng ledger phù hợp. |
| Webhook retry | Nhiều delivery attempts. | Có thể cùng một event. | Phân biệt attempts vs unique deliveries. |

**Đếm request hợp lệ và đếm phí/nghiệp vụ là hai bài toán khác nhau.** Không được thay `usage counter` bằng `SUM(http_response_2xx)` mà không kiểm semantics.

### 18.2. Đếm chính xác trong hệ thống phân tán

Nếu có nhiều gateway:
- Chọn **điểm thu usage có thẩm quyền** hoặc cơ chế idempotent aggregation.
- Ghi request/event ID độc nhất và time window đúng.
- Phân biệt event được gửi lại từ collector với request HTTP thật.
- Đối soát counters với source-of-truth/usage ledger.
- Theo dõi ingest lag và duplicate event.
- Nếu quota cứng cần enforce nhất quán, thiết kế atomic/distributed quota allocation phù hợp hạ tầng.

Không thể kỳ vọng chỉ dùng một counter metric có eventual ingestion để **enforce chính xác** giới hạn cực thấp ở nhiều vùng cùng lúc. Enforcement và reporting có thể có độ trễ khác nhau; phải công bố sai số/consistency policy khi cần.

## 19. Rate limit và HTTP 429 cần contract rõ

Một phản hồi minh họa:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 4
Cache-Control: no-store
X-Request-Id: req_demo_limit_1

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_demo_limit_1"
}
```

Giải thích:
- `429` nói request bị từ chối do quá nhiều yêu cầu theo policy.
- `Retry-After: 4` biểu thị thời gian chờ gợi ý trong ví dụ; không bảo đảm sau 4 giây mọi request đều được chấp nhận.
- `code` là taxonomy ứng dụng, không phải field bắt buộc của HTTP.
- `X-Request-Id` giúp hỗ trợ điều tra.
- `Cache-Control: no-store` phù hợp với thông tin lỗi cá nhân trong ví dụ, nhưng API thật phải có policy cache rõ.

### 19.1. 429 khác 403 và 503

- `401`: chưa xác thực được caller.
- `403`: không được phép thực hiện hành động.
- `429`: bị giới hạn tần suất theo policy.
- `503`: service không sẵn sàng/quá tải; cũng có thể đưa `Retry-After`.
- Một **monthly plan quota exhausted** có thể được API biểu diễn bằng 429 hoặc mã lỗi khác tùy contract. Không tự gán mọi 429 là “hết quota tháng”.

Muốn chẩn đoán đúng, cần có `quota_policy_id` hoặc `limit_scope` (trong logs/headers được công bố) và phân loại lỗi theo policy; tránh lộ thông tin tenant khác.

### 19.2. Rate limit headers không phải nguồn sự thật duy nhất

Provider có thể công bố các trường `RateLimit-*` hoặc headers riêng. Tên trường, ý nghĩa `remaining`/`reset` và độ chính xác khác nhau theo giao thức/chính sách. Client phải **đọc tài liệu của provider và cú pháp thực tế**; không suy rằng mọi API có cùng bộ header hoặc rằng header là số liệu tính phí cuối cùng.

## 20. Tính remaining và dự báo cạn quota

Giả sử một tích hợp được cấp:
- **Quota kỳ:** 120.000 read calls;
- **Đã dùng:** 96.000 chargeable read calls;
- **Còn:** 24.000 calls;
- **Tốc độ trung bình gần đây:** 4.000 calls/ngày;
- **Còn 9 ngày** tới kỳ reset.

Quota remaining:

\[
Q_{\mathrm{remaining}} = \max(0, Q_{\mathrm{limit}}-Q_{\mathrm{used}})
= 120000-96000=24000
\]

Nếu consumption giữ 4.000 calls/ngày:

\[
T_{\mathrm{exhaust}}=\frac{24000}{4000}=6\ \text{ngày}
\]

Do còn 9 ngày mới reset, mức tiêu thụ theo giả định sẽ **cạn quota khoảng 3 ngày trước reset**. Đây là **dự báo**, không phải đảm bảo: nhu cầu có thể bùng vào cuối tháng hoặc giảm vì nghỉ lễ.

### 20.1. Burn rate và percent used

\[
\mathrm{UsedPercent}=\frac{Q_{\mathrm{used}}}{Q_{\mathrm{limit}}}\times100\%
=\frac{96000}{120000}\times100\%=80\%
\]

Một tín hiệu “đã dùng 80%” cần đi với **còn bao lâu tới reset** và **tốc độ tiêu thụ**. Nếu còn 1 ngày, có thể ổn. Nếu còn 20 ngày, đáng điều tra.

### 20.2. Dự báo tốt cần mô hình phù hợp

Không chỉ lấy một trung bình:
- Phân biệt weekday/weekend, cuối tháng, kỳ thi, enrollment season;
- Sử dụng cửa sổ ngắn và dài, chú ý outliers;
- Tính planned imports/batch lớn;
- Tách test traffic và retries;
- Kiểm quota policy thay đổi;
- Có mức bất định/range và cảnh báo phù hợp.

Nếu usage hiện tại bằng 0, **đừng chia cho 0** rồi báo “vô hạn an toàn”; có thể tích hợp đang hỏng hoặc chưa đến lịch batch.

## 21. Quota dashboard theo từng chiều hoạt động

Nên xem cùng lúc:
- `used`, `limit`, `remaining`, `reset_at`;
- `usage_window_start/end`;
- `usage_unit` và `policy_id`;
- `burn_rate` 1h/24h/7d (phù hợp loại quota);
- Dự báo `exhaustion_at` và độ tin cậy;
- `429_count`/`rejection_rate`;
- `allowed_rate`/`concurrent_jobs`;
- `status_class`, route, API version;
- `integration tier` và environment;
- `quota configuration changes` có owner.

### 21.1. Biểu đồ có thể hiểu sai nếu không có denominator

“100 request bị 429” có ý nghĩa khác khi:
- Tổng 1 triệu requests (0,01%);
- Tổng 200 requests (50%).

Tỷ lệ từ chối do quota:

\[
\mathrm{QuotaRejectionRate} =
\frac{\mathrm{quota\_rejected\_attempts}}
{\mathrm{eligible\_attempts}}
\]

Phải xác định `eligible_attempts` có gồm unauthenticated traffic hay không, các loại policy và cửa sổ, rồi dùng **cùng định nghĩa** khi so trend. Không chia quota rejections của một tenant cho tổng requests toàn nền tảng.

### 21.2. Quota usage và billing cần đối soát

Nếu quota được dùng để tính phí/credit:
- Có charging ledger/audit nguồn có thẩm quyền;
- Có cơ chế sửa sai/correction;
- Dữ liệu khách hàng được phân quyền;
- Không dựa vào sampling logs cho con số tính phí;
- Có sự nhất quán khi retry/idempotency;
- Theo dõi delayed jobs/retroactive adjustments.

Metrics là tín hiệu vận hành; **không mặc nhiên là sổ cái tính phí**.

## 22. Chính sách quota phải xử lý noisy neighbor

Một tenant gửi nhiều requests có thể gây cạn:
- Worker slots;
- DB connection pool;
- Shared cache;
- Provider quota;
- Queue capacity;
- Network egress;
- Một “quota chung” do nhiều đối tác dùng chung.

Một thiết kế có thể áp:
- Per-client/per-tenant quotas;
- Weighted cost cho endpoint nặng;
- Global safety limit;
- Concurrent job limit;
- Priority/queue fairness;
- Backpressure và reject sớm theo contract.

**Quota không phải authorization.** Một tenant có quota dư vẫn không được xem dữ liệu tenant khác. Một client bị chặn 429 không chứng minh nó bị revoke quyền; ngược lại, token hợp lệ không mặc định có unlimited quota.

### 22.1. Tránh cross-tenant leakage trong telemetry

Một dashboard cho đối tác A không được lộ:
- Quota/cost của đối tác B;
- Client IDs/tenant IDs khác;
- Đường dẫn chứa PII;
- Thời điểm hoạt động nhạy cảm;
- Chi tiết rate limit bypass/rules nội bộ.

Provider có thể hiển thị `remaining` của caller hiện tại nhưng cần kiểm identity và account scope trước khi trả số liệu.

## 23. Thiết kế cảnh báo từ trạng thái, không chỉ từ ngưỡng tĩnh

Một bộ cảnh báo minh họa:

| Tín hiệu | Điều kiện ví dụ | Ai nhận? | Phản ứng |
| --- | --- | --- | --- |
| **Quota dùng >80%** | Còn nhiều ngày trước reset, burn rate cao. | Owner tích hợp và quota admin. | Dự báo, giảm polling/retries hoặc xin nâng quota. |
| **Dự báo cạn sớm** | Exhaustion trước reset và có confidence đủ. | Owner + vận hành. | Kiểm lịch batch và budget. |
| **429 tăng bất thường** | Error ratio tăng theo client/policy. | Client owner + on-call khi nghiêm trọng. | Kiểm retry storm/quota policy. |
| **Missed scheduled success** | Quá deadline expected run. | Owner batch. | Kiểm token, job, queue và kết quả nghiệp vụ. |
| **Legacy version còn active gần sunset** | Có v1 success sau mốc yêu cầu migrate. | Migration owner + đối tác. | Liên hệ, test SDK/adapter. |
| **Unknown owner dùng v1** | Có authenticated v1 nhưng inventory không có owner. | Platform governance. | Tra registry theo nguồn đáng tin. |
| **Collector lag/missing data** | Event ingest trễ hoặc mất. | Observability on-call. | Không đưa quyết định sunset từ dữ liệu đó. |

**80% chỉ là ví dụ.** Ngưỡng thật phải gắn với loại quota, cycle length, biến động traffic, criticality và khả năng hành động. Một “quota 80%” cuối kỳ có thể hoàn toàn bình thường.

### 23.1. Tránh alert fatigue

Không gửi cùng cảnh báo 429 mỗi giây đến hàng trăm người:
- Có dedup/grouping theo integration-policy-incident;
- Dùng hysteresis/cooldown và severity;
- Phân cấp owner/on-call/escalation;
- Gắn runbook và thông tin hành động;
- Đóng cảnh báo khi hết điều kiện, không chỉ vì request tạm ngừng;
- Bảo đảm cảnh báo không chứa secret/PII.

### 23.2. Cảnh báo v1 cần thông tin migration

Một thông báo có thể bao gồm: environment, selected version, route group, owner, last successful use, deadline, guide v2, support contact. Không đưa raw Authorization, signed links hoặc nội dung người dùng vào email/chat.

## 24. Runbook khi một tích hợp bị 429 hoặc cạn quota

**Mục tiêu:** xác định policy nào bị chạm và bảo vệ tính đúng đắn, không chỉ tìm cách làm mất lỗi.

1. **Xác nhận danh tính:** integration/client/tenant được xác thực, environment đúng.
2. **Xác định giới hạn:** per-second, per-minute, monthly calls, jobs concurrency hay upstream global protection.
3. **Tìm nguyên nhân:** spike, retry storm, batch nạp dữ liệu, SDK đổi polling, cache miss hoặc một shared client ID bị dùng nhiều nơi.
4. **Đọc chứng cứ:** limit/used/remaining/reset, rejected count, status, request ID, policy version.
5. **Phân biệt tạm thời và dài hạn:** backoff/jitter/Retry-After có thể giải quyết burst; quota kỳ bị cạn cần điều chỉnh nhu cầu/quyền lợi theo policy.
6. **Giảm tải an toàn:** phân trang hợp lý, batching được phép, cache, tăng khoảng polling, queue ở client.
7. **Đối soát tác dụng phụ:** với POST timeout/retry, giữ idempotency key để không phát hành trùng chứng chỉ.
8. **Nâng quota có phê duyệt:** xác minh capacity, cost, fairness, security và thời hạn.
9. **Ghi audit:** ai đổi hạn mức, trước/sau, hiệu lực, lý do, thời hạn.
10. **Theo dõi hồi phục:** goodput, 429 ratio, business completions, queue depth, p95/p99.

### 24.1. Không bỏ limiter để chữa lỗi 429

Bỏ limiter có thể khiến một đối tác chiếm tài nguyên chung, DB bị nghẽn và tất cả tenant bị `503`. Cần tìm nguyên nhân đúng và thay đổi theo **policy được phê duyệt**. Không trả `200` giả cho request bị từ chối chỉ để dashboard “xanh”.

### 24.2. Token hết hạn không phải quota exhaustion

Nếu `401` tăng và successful calls giảm, tăng quota thường **không giúp gì**. Kiểm credential rotation, issuer/audience, token lifetime và auth flow; không cấp token admin vô điều kiện.

## 25. Thay đổi quota là thay đổi hợp đồng vận hành

Giảm quota, thay reset policy hoặc áp thêm concurrency limit có thể **làm consumer cũ bị từ chối** dù request schema không đổi. Nó có thể là behavioral/operational breaking change.

Một change record nên có:

```json
{
  "changeId": "quota_change_demo_410",
  "integrationId": "int_demo_partner_a",
  "environment": "production",
  "policyId": "partner-read-monthly",
  "unit": "chargeable-read-requests",
  "oldLimit": 100000,
  "newLimit": 150000,
  "effectiveAt": "2026-12-01T00:00:00Z",
  "expiresAt": "2027-01-01T00:00:00Z",
  "approvedByRole": "quota-administrator",
  "reasonCode": "approved-month-end-backfill"
}
```

Dữ liệu giả. Ngoài hệ thống thực cần audit trail, access controls, policy versioning và thông báo theo thỏa thuận.

### 25.1. Không cho caller tự quyết định quota

Header tự khai `X-Quota-Tier: premium`, query param hoặc body JSON không thể làm nguồn quyền lợi nếu chưa được server xác minh từ contract/registration. Tầng giới hạn phải dựa trên **identity và entitlement đã được xác thực**, không trên thông tin client tùy ý.

## 26. Theo dõi thành công của hệ thống ít hoạt động

Một tích hợp có thể không gửi HTTP request vì:
- Job chưa đến lịch;
- Worker không chạy;
- Credential hết hạn;
- Upstream không có dữ liệu mới nên không gọi;
- Nó nhận webhook thay vì chủ động GET;
- Hệ thống DR ở chế độ standby;
- Collector bị lỗi.

Muốn biết **tích hợp còn vận hành đúng**, cần chọn một **outcome signal**:
- Hệ thống đồng bộ: `sync_completed`, số bản ghi, checkpoint, watermark;
- Webhook consumer: delivery attempts, acknowledgment và đối soát kết quả downstream khi có;
- DR: kết quả drill định kỳ và quyền truy cập vẫn hợp lệ;
- Mobile: cohort còn được hỗ trợ, phiên bản app/SDK, thời gian active khi người dùng có phiên;
- Import batch: scheduled run ID và terminal status;
- Manual integration: owner xác nhận kế hoạch sử dụng, test vào chu kỳ đã thỏa thuận.

### 26.1. Không coi heartbeat là business success

Một heartbeat 200 không bảo đảm job đồng bộ đã thành công. Một webhook 200/202 không đảm bảo bên nhận đã ghi dữ liệu cuối cùng nếu ACK trước xử lý. Khi nghiệp vụ quan trọng, cần **status/outcome marker hoặc đối soát business data** theo quy trình được phép.

### 26.2. Không tự tắt một client vì vắng heartbeat

Nếu contract không quy định heartbeat, việc không thấy heartbeat không là lỗi. Nếu heartbeat có nhưng mất collector, vắng tín hiệu cũng chưa đủ chứng cứ client ngừng hoạt động.

## 27. Phân nhóm trách nhiệm cho các tích hợp ít dùng

Một quy trình đánh giá:

1. **Inventory check:** có owner, môi trường, lịch và criticality không?
2. **Telemetry check:** collector có khỏe, attribution có đúng không?
3. **Last known valid use:** thời điểm nào có 2xx hoặc business success đúng quyền?
4. **Schedule check:** đã vượt kỳ chạy kỳ vọng chưa?
5. **Version check:** có chuyển sang v2 không, hay chỉ v1 requests biến mất?
6. **Quota check:** có 401/403/429 trước lúc im lặng không?
7. **Owner outreach:** xác nhận sử dụng, migration intent, next scheduled run.
8. **Decision:** Active/Expected Idle/Degraded/Unknown/Retired, có bằng chứng và người phê duyệt.
9. **Follow-up:** lên lịch đánh giá lại hoặc migration test.
10. **Revocation:** chỉ sau khi owner/policy xác nhận retired, bảo đảm không làm hỏng nghiệp vụ.

### 27.1. “Retired” phải là trạng thái được xác nhận

Không sử dụng nhãn retired chỉ vì không có logs. Cần nguồn như owner acknowledgment, hợp đồng kết thúc, quyền bị thu hồi theo quy trình và retention/audit record. Với client còn contract hỗ trợ, việc tắt credential là hành động có tác dụng, cần quản trị thay đổi.

## 28. Phân biệt email nhắc migration với cảnh báo sự cố

- **Migration reminder:** “V1 sắp sunset, bạn còn có request v1 theo telemetry, đây là hướng dẫn nâng cấp và ngày dự kiến.”
- **Operational incident:** “Batch lúc 02:00 chưa hoàn tất; số request lỗi 401 tăng.”
- **Quota warning:** “Còn 12.000 chargeable calls; theo tốc độ gần đây sẽ cạn trước reset.”
- **Security incident:** “Có dấu hiệu credential abuse hoặc cross-tenant access; cần xử lý an ninh.”

Các thông điệp phải khác nhau về **người nhận, mức độ khẩn, bằng chứng, hành động**. Không gửi “tích hợp đã chết” khi chỉ biết nó chưa gọi API trong 14 ngày.

## 29. Lộ trình deprecation và sunset dựa trên bằng chứng

Một tiến trình gợi ý:

```mermaid
flowchart TD
    A[Đăng ký v2 và migration guide] --> B[Inventory v1 + owner + expected cadence]
    B --> C[Chạy song song và đo resolved version]
    C --> D[Thông báo deprecated và kế hoạch sunset]
    D --> E[Consumer migrate + verify business success]
    E --> F{Còn legacy dependency / unknown owners?}
    F -->|Có| G[Outreach, exception, thêm thời gian/adapter theo policy]
    G --> E
    F -->|Không| H[Pre-sunset review + telemetry health]
    H --> I{Approved change window?}
    I -->|Không| G
    I -->|Có| J[Sunset có kiểm soát]
    J --> K[Monitor failed legacy attempts + rollback contingency]
```

### 29.1. Những bằng chứng tối thiểu trước khi chốt ngày

- Danh sách **tích hợp được đăng ký và còn hợp đồng hỗ trợ**;
- Last v1 request/success theo chu kỳ đủ dài;
- Batch/quý/DR/offline cases đã kiểm;
- Client owners đã được liên hệ theo kế hoạch;
- Migration guide, SDK, test environment và support;
- Mức sử dụng v2 **nghiệp vụ thành công**, không chỉ thử endpoint;
- Security và compatibility tests cho cả v1/v2 trong thời gian chạy song song;
- Chất lượng telemetry được đánh giá;
- Ngoại lệ được phê duyệt và có hạn;
- Kế hoạch cutover/rollback/contingency cho data và side effects.

### 29.2. Header thông báo vòng đời chỉ là một kênh

Provider có thể sử dụng `Deprecation`/`Sunset` theo cú pháp HTTP phù hợp và công bố changelog/email/portal. Một client batch ít chạy có thể **không nhìn thấy header** trong một thời gian dài; thông báo quan trọng cần có nhiều kênh và owner mapping.

### 29.3. Sau sunset vẫn phải theo dõi attempts

Khi URL v1 không còn phục vụ, request mới có thể nhận lỗi 4xx được công bố (ví dụ 404/410 trong thiết kế phù hợp). Đừng xem biểu đồ `v1 successful responses=0` như sự biến mất của mọi dependency. **Attempts tới endpoint cũ sau sunset** là tín hiệu để hỗ trợ client còn sót.

## 30. Báo cáo migration readiness phải tách GO và UNKNOWN

Một release decision có thể là:
- **GO**: các consumer quan trọng đã migrate hoặc có exception đã duyệt, telemetry khỏe, vòng đời batch/DR đã kiểm, support/rollback sẵn.
- **NO-GO**: còn consumer bắt buộc sử dụng v1, chưa có khả năng tương thích, hoặc có rủi ro dữ liệu.
- **UNKNOWN / INVESTIGATE**: không có dữ liệu telemetry đủ tin cậy, thiếu owner hoặc lịch hoạt động.

“Không có bằng chứng sử dụng” khác “có bằng chứng đã ngừng phụ thuộc”. **UNKNOWN không nên tự biến thành GO** chỉ vì một dashboard trống.

## 31. Mẫu báo cáo theo dõi các tích hợp

Một snapshot báo cáo tổng hợp có thể dùng:

```json
{
  "reportTime": "2026-11-27T10:00:00Z",
  "environment": "production",
  "window": {
    "from": "2026-08-29T00:00:00Z",
    "to": "2026-11-27T00:00:00Z"
  },
  "telemetryHealth": "COMPLETE_WITH_DOCUMENTED_LAG",
  "apiVersionUsage": {
    "v1": {
      "authenticatedAttempts": 2300,
      "distinctObservedIntegrations": 4,
      "successfulBusinessOperations": 60
    },
    "v2": {
      "authenticatedAttempts": 250000,
      "distinctObservedIntegrations": 110,
      "successfulBusinessOperations": 5900
    }
  },
  "legacyCohorts": {
    "activeWithOwner": 2,
    "expectedIdle": 1,
    "unknownOwner": 1,
    "retiredConfirmed": 0
  },
  "warnings": [
    "An expected monthly batch has not yet run in the current window.",
    "One integration has usage but no confirmed owner."
  ]
}
```

**Toàn bộ dữ liệu giả định.** `distinctObservedIntegrations` chỉ là số integrations **quan sát được trong cửa sổ**, không phải toàn bộ đăng ký. `successfulBusinessOperations` cần định nghĩa nghiệp vụ/đối soát riêng, không lấy từ số HTTP 2xx một cách tự động. Cửa sổ ở trên chỉ minh họa; ngày tháng và kỳ báo cáo phải được tính chính xác theo quy tắc tổ chức.

### 31.1. Báo cáo consumer-level cần quyền truy cập

Một bảng chi tiết có thể hiển thị cho vận hành được phân quyền:

| Integration | Version dùng thật | Last request | Last business success | Lịch kỳ vọng | Quota trạng thái | Quyết định |
| --- | --- | --- | --- | --- | --- | --- |
| `int_mobile_legacy` | v1 | Hôm qua | Hôm qua | Interactive | Normal | Hướng dẫn nâng SDK. |
| `int_partner_daily` | v1 | Sáng nay | 2 ngày trước | Daily | 429 tăng | Điều tra retry/quota. |
| `int_batch_monthly` | v1 | Cuối tháng trước | Cuối tháng trước | Month-end | Normal | Expected idle, đợi kỳ mới. |
| `int_dr_backup` | Chưa thấy trong cửa sổ | Không có gần đây | Theo drill trước | DR-only | Không đủ dữ liệu | Xác nhận drill/lịch. |
| `int_portal_current` | v2 | Hôm nay | Hôm nay | Continuous | Normal | Hoạt động ổn định. |

Các mốc là dữ liệu minh họa, không xác nhận trạng thái bất kỳ hệ thống thật. Cần hiển thị **ngày giờ cụ thể và timezone** trong báo cáo vận hành thực; các cụm “hôm qua”, “cuối tháng trước” ở đây chỉ để dễ đọc.

## 32. Ví dụ truy vấn SQL để nhận diện v1 còn được dùng

Giả sử event warehouse có bảng **giả định** `api_request_events` và các cột:
- `observed_at` UTC;
- `environment`;
- `integration_id` đã xác minh hoặc NULL;
- `requested_version`;
- `resolved_api_version`;
- `response_status`;
- `business_outcome`;
- `auth_result`.

Truy vấn PostgreSQL minh họa:

```sql
-- Không phải bảng/query production sẵn có.
-- Cửa sổ có điểm bắt đầu và kết thúc cụ thể.
SELECT
    integration_id,
    COUNT(*) AS observed_attempts,
    COUNT(*) FILTER (
        WHERE resolved_api_version = '1'
    ) AS v1_served_attempts,
    COUNT(*) FILTER (
        WHERE requested_version = '1'
          AND resolved_api_version IS DISTINCT FROM '1'
    ) AS legacy_requested_not_served,
    MAX(observed_at) AS last_observed_request_at,
    MAX(observed_at) FILTER (
        WHERE auth_result = 'AUTHENTICATED'
    ) AS last_authenticated_request_at,
    MAX(observed_at) FILTER (
        WHERE business_outcome = 'READ_SUCCEEDED'
    ) AS last_read_success_at
FROM api_request_events
WHERE environment = 'production'
  AND observed_at >= TIMESTAMPTZ '2026-08-01 00:00:00+00'
  AND observed_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
  AND integration_id IS NOT NULL
GROUP BY integration_id
ORDER BY v1_served_attempts DESC;
```

### 32.1. Giới hạn phải giải thích

1. Kết quả chỉ bao phủ **cửa sổ được WHERE chọn**, không phải toàn bộ lịch sử.
2. `last_read_success_at` chỉ xét một loại business outcome; với POST/async cần tiêu chí khác.
3. `integration_id IS NOT NULL` loại traffic không định danh; **không suy là không có anonymous/failed legacy attempts**.
4. `requested_version='1'` từ nguồn raw/validated policy phải được đánh dấu đúng; không lấy substring không đáng tin.
5. Nếu có **log sampling, mất event hoặc collector lag**, `COUNT(*)` không đủ làm usage/billing source-of-truth.
6. Query không trả `expected_schedule` hay owner; cần **join registry** bằng khóa hợp lệ và kiểm permissions.
7. Nếu một HTTP request tạo nhiều event vì retry/dual export, cần dedup theo định nghĩa trước khi đếm.
8. `IS DISTINCT FROM` là cú pháp PostgreSQL; dialect khác có thể cần sửa.

Không dùng query này để **tự động thu hồi credential** mà không có policy/owner confirmation.

### 32.2. Nhận diện integration “không có request” phải bắt đầu từ registry

Một query chỉ từ `api_request_events` **không thể trả hàng của integration chưa từng gửi request**. Để phát hiện “chưa kích hoạt” hoặc “expected idle” cần:
- Bảng registry **tất cả integrations được đăng ký**;
- `LEFT JOIN` aggregates request/operation;
- Lịch kỳ vọng;
- Ngày kích hoạt;
- Thời điểm quan sát/thời gian collector khỏe;
- Quy tắc phân loại có review.

Không có row trong bảng events không có nghĩa rằng integration không tồn tại.

## 33. Ví dụ metrics và cảnh báo dạng PromQL

Giả sử provider có **metrics giả định**:
- `api_http_requests_total{environment,api_version,route,status_class}`;
- `api_quota_decisions_total{environment,quota_policy,decision}`.

Nếu dùng Prometheus, số request/giây của v1 production:

```promql
sum(
  rate(api_http_requests_total{
    environment="production",
    api_version="1"
  }[5m])
)
```

Phần traffic v1 so với v1 + v2 trong hai phiên bản đang được hỗ trợ:

```promql
sum(rate(api_http_requests_total{
  environment="production",
  api_version="1"
}[5m]))
/
clamp_min(
  sum(rate(api_http_requests_total{
    environment="production",
    api_version=~"1|2"
  }[5m])),
  0.000001
)
```

Tỷ lệ quota decisions bị từ chối theo **nhóm policy**:

```promql
sum by (quota_policy) (
  rate(api_quota_decisions_total{
    environment="production",
    decision="deny"
  }[5m])
)
/
clamp_min(
  sum by (quota_policy) (
    rate(api_quota_decisions_total{
      environment="production"
    }[5m])
  ),
  0.000001
)
```

### 33.1. Cảnh báo khi xem query

- Metrics trên là **tên giả định**, không phải metric có sẵn trong bất kỳ hệ thống nào.
- `api_version` chỉ nên là **resolved version**; request version không hợp lệ cần bucket riêng nếu theo dõi attempts.
- Trường hợp **không có time series** không phải lúc nào giống giá trị 0.
- `clamp_min` tránh chia 0, nhưng **không biến dữ liệu vắng thành một tỷ lệ có ý nghĩa**; dashboard cần hiển thị trạng thái no-data.
- Kết quả chia trên là **traffic share theo rate**, không phải tỷ lệ clients migrate.
- Nếu metric `api_quota_decisions_total` chỉ ghi denied mà không ghi allowed, mẫu số sẽ sai; schema metric phải được công bố.
- Không gắn `request_id`/`user_id`/raw path làm labels.
- PromQL theo request counters không thay **sổ cái quota tính phí** và không chứng minh business completion.

### 33.2. Kiểm tra version migration bằng hai đường

Một dashboard tốt nên so:
1. **v1 attempts/successes** theo thời gian; và
2. **v2 business-completion của cùng consumer**.

Nếu v1 giảm và v2 tăng nhưng business completion giảm mạnh, migration có thể **đang thất bại** chứ không phải thành công.

## 34. Telemetry cũng có lỗi: chất lượng dữ liệu là một SLI

Một tổ chức có thể tạo cảnh báo sai khi:
- Collector bị down, log rơi;
- Ingestion trễ nhiều giờ;
- Sampling thay đổi;
- Gateway mới đổi tên label version;
- Đồng hồ node lệch;
- Event duplicate sau retry;
- Region/cluster thiếu trong dashboard;
- Đường ghi usage ledger tắc;
- Auth metadata mapping thiếu;
- Thời gian reset quota dùng UTC ở server nhưng theo local time trên UI.

### 34.1. Theo dõi chính pipeline quan sát

| Tín hiệu data quality | Câu hỏi |
| --- | --- |
| Ingestion lag | Event mới nhất đã về đến warehouse chưa? |
| Dropped event count | Có phần traffic không được thu không? |
| Schema validation errors | Event mới có thiếu field version/consumer? |
| Duplicate rate | Retry export có làm đếm gấp đôi không? |
| Attribution coverage | Bao nhiêu authenticated requests có integration ID hợp lệ? |
| Region/source coverage | Có nguồn nào bị mất dữ liệu không? |
| Clock skew | Timestamp được chuẩn hóa và lệch bao nhiêu? |
| Sampling policy | Events nào đầy đủ, events nào chỉ sample? |
| Ledger reconciliation | Quota usage đếm có khớp charging source of truth? |

Khi data quality không đạt, dashboard nên thể hiện **incomplete/unknown** thay vì hiển thị 0 như một sự thật. Quyết định sunset, thu hồi client hoặc tính phí cần **bằng chứng đáng tin**.

### 34.2. Log retention ảnh hưởng quyết định sunset

Nếu raw logs chỉ giữ 7 ngày nhưng có batch mỗi 90 ngày, dashboard dựa vào raw log sẽ **không thấy lịch sử cần thiết**. Có thể cần aggregate/usage records dài hạn, với chính sách lưu phù hợp và bảo vệ dữ liệu. Không phải mọi dữ liệu phải giữ mãi: cân bằng khả năng quan sát, chi phí, quyền riêng tư và retention obligations.

## 35. Bảo mật và quyền riêng tư trong theo dõi tích hợp

**Có khả năng quan sát không có nghĩa thu thập mọi thứ.**

### 35.1. Nguyên tắc giảm dữ liệu

- Lưu `route_template`, không raw path chứa ID/PII.
- Lưu `integration_id` đã xác minh, không access token/API key.
- Chỉ lưu body metadata như kích thước/loại/schema version nếu cần, không raw payload chứng chỉ/học viên.
- Giới hạn `client_id`/tenant identity theo quyền truy cập và mục đích.
- Hạn chế metrics high-cardinality và cost.
- Không đưa IP/UA/raw query vào báo cáo rộng cho đối tác.
- Không dùng error `detail` chứa secret hoặc dữ liệu riêng của người khác.
- Áp log retention, encryption, audit access và quy trình xóa.
- Dùng cohort/aggregation cho dashboard chung; detail mapping chỉ cho vận hành được phân quyền.

### 35.2. Dữ liệu usage cũng là thông tin nhạy cảm

Một bảng cho biết đối tác A gọi API lúc nào, bao nhiêu lần, quota còn bao nhiêu, tenant nào tăng hoạt động có thể tiết lộ thông tin kinh doanh. Không trả API usage của tenant B cho tenant A. Nếu mở dashboard self-service, kiểm authorization trên **cả bảng, filter và export**, không chỉ giao diện.

### 35.3. Ẩn danh và hash không phải giấy phép để log tất cả

Hash user IDs vẫn có thể liên kết hoạt động qua thời gian và có rủi ro tái nhận diện. Chỉ thu thập định danh theo mục đích/retention policy, kiểm quyền và giảm phạm vi khi có thể.

## 36. Case study: quyết định về v1, quota và một batch vắng mặt

**Bối cảnh giả định:** Nền tảng cấp chứng chỉ đã có API v2 được hỗ trợ. Đội nền tảng muốn sunset v1 vào đầu năm sau. Có bốn tích hợp:

| Tích hợp | Dấu hiệu quan sát | Lịch kỳ vọng | Quota | Điều chưa biết |
| --- | --- | --- | --- | --- |
| **A — Portal web cũ** | Gọi v1 mỗi ngày, phần lớn GET thành công. | Liên tục. | Dư quota. | Có thể nâng client khi nào? |
| **B — Đồng bộ cuối tháng** | Không gọi trong 22 ngày; lần trước hoàn tất. | Ngày làm việc cuối tháng. | Dư quota. | Batch tới có sẵn v2 adapter chưa? |
| **C — Partner import** | 429 tăng, POST retry nhiều, business completion giảm. | Hằng ngày. | 80% monthly used, rate limit chạm. | Do burst hay quota kỳ? |
| **D — Disaster recovery** | Không có request trong 100 ngày. | Chỉ hoạt động khi failover/drill. | Không đủ usage. | Drill gần nhất và owner? |

### 36.1. Nhận định đúng

- **A:** còn phụ thuộc v1 rõ ràng; cần migration plan, không sunset ngay.
- **B:** không gọi 22 ngày **chưa phải retired**. Cần kiểm lịch cuối tháng, owner và thử v2 trong kỳ.
- **C:** tích hợp **đang hoạt động nhưng suy giảm**; điều tra 429 policy, retry storm, accepted vs business success. Không kết luận 429 do hết quota kỳ từ tỷ lệ đã dùng 80%.
- **D:** expected idle hoặc unknown tùy registry; cần xác nhận DR drill, không tự thu hồi credential.
- **Quyết định chung:** **NO-GO** cho sunset nếu chưa xử lý dependencies/unknowns. Đây là kết luận theo dữ liệu giả định, không áp cho một hệ thống cụ thể.

### 36.2. Khi nào có thể chuyển thành GO?

Sau khi:
1. A chạy v2 thành công qua các hành trình quan trọng;
2. B đã hoàn thành ít nhất chu kỳ batch đại diện trên v2 hoặc có exception/adapter được phê duyệt;
3. C ổn định quota/rate và business outcomes, không tạo duplicate jobs;
4. D có owner, DR plan và phương án tương thích được ký xác nhận;
5. Telemetry đầy đủ và policy notice đã thực hiện;
6. Có runbook và kế hoạch rollback/contingency;
7. Các security, contract, data consistency tests pass.

### 36.3. Một mẫu quyết định hoạt động

```yaml
review:
  subject: api-v1-sunset-readiness
  environment: production
  review_date: 2026-11-27
  decision: NO_GO
  blockers:
    - integration_A_uses_v1_daily
    - integration_B_month_end_dependency_unverified
    - integration_C_quota_and_retries_need_stabilization
    - integration_D_DR_ownership_unconfirmed
  data_quality:
    ingestion_coverage: needs_validation
    observed_window: 90_days_illustrative
  owner_actions:
    - contact_migration_owners
    - verify_next_month_end_batch
    - inspect_rate_limit_policy_and_attempts
    - schedule_approved_DR_drill
  notes:
    - Synthetic example; not an actual release decision.
```

Không dùng một flag `migration_status=COMPLETE` do quản trị viên gõ tay như bằng chứng duy nhất. Cần kiểm **request version và nghiệp vụ thực sự hoàn tất** trong kỳ đại diện.

## 37. Bài thực hành: xây màn hình vận hành tích hợp

**Dữ liệu giả lập:** Bạn quản trị Learning API có 200 integrations đăng ký, trong đó 160 dùng v2, 12 còn v1 quan sát được trong tháng, 18 chưa có hoạt động trong cửa sổ, 10 là DR/batch hiếm dùng. Các nhóm này **chưa được chứng minh là phân vùng loại trừ nhau**; có thể có chồng lấn. Muốn lập báo cáo, phải định nghĩa distinct registration và cohort priority.

### 37.1. Nhiệm vụ

1. Định nghĩa **integration ID** đáng tin và cách ánh xạ từ client registration tới owner/tenant.
2. Phân biệt API contract version, SDK version, server build và ETag.
3. Viết schema request event có resolved version, status, quota decision, request ID nhưng không có secret.
4. Chọn metrics labels có cardinality thấp; chọn trường nào chỉ lưu trong logs.
5. Xây báo cáo 7/30/90 ngày về **attempts, successful business operations và distinct integrations** theo version.
6. Giải thích vì sao 12 integrations thấy gọi v1 **không** chứng minh chỉ có 12 đang phụ thuộc v1.
7. Thiết kế registry cho 18 integrations không hoạt động trong cửa sổ, gồm expected cadence và owner.
8. Xây rule phân biệt ACTIVE, EXPECTED_IDLE, DEGRADED, MISSED_EXPECTED_RUN, RETIRED và UNKNOWN.
9. Đề xuất cách giám sát một batch cuối tháng và một DR-only integration.
10. So sánh usage quota 120.000/tháng, used 96.000, burn 4.000/ngày, còn 9 ngày reset; tính remaining, used percent và exhaust estimate.
11. Phân biệt 429 do rate limit 50 RPS với quota monthly exhausted.
12. Với POST 202, chỉ ra cách đếm attempt, accepted job và terminal success riêng.
13. Đề xuất alert quota dựa trên forecast và mức độ quan trọng, không chỉ ngưỡng 80%.
14. Lập runbook nếu 429 tăng cùng lúc 401 cũng tăng; tách hai nguyên nhân.
15. Thiết kế dashboard gồm adoption, legacy usage, quota, dormancy và telemetry health.
16. Viết SQL giả định để lấy last request/last success, giải thích giới hạn do window/sampling.
17. Nêu cách phát hiện **unknown version attempted** sau sunset.
18. Viết báo cáo migration GO/NO-GO có owner, exceptions và bằng chứng.
19. Nêu ba rủi ro privacy nếu công bố tenant-level activity cho mọi đối tác.
20. Đặt tiêu chí kiểm thử khi collector mất dữ liệu; không kết luận client idle từ dashboard trống.

### 37.2. Kết quả tính toán

Với quota giả định:
- `remaining = 120.000 − 96.000 = 24.000 calls`;
- `used percent = 96.000 / 120.000 = 80%`;
- `time to exhaust = 24.000 / 4.000 = 6 ngày`;
- Nếu kỳ reset còn 9 ngày, dự báo **cạn trước 3 ngày** nếu traffic giữ nguyên.

Một cảnh báo tốt ghi **mức tin cậy và các giả định về traffic**. Nếu lịch cuối tháng có thêm import spike, dự báo trung bình có thể lạc quan; cần dùng planned workload.

### 37.3. Kết luận vận hành kỳ vọng

- Không sunset v1 chỉ vì RPS v1 thấp.
- Không tăng quota mù quáng khi client bị 429 vì burst/retry storm.
- Không gọi một batch cuối tháng “đã chết” sau 20 ngày không request.
- Không coi 202 là completed business operation.
- Không suy “không có traffic” khi collector đang lỗi.
- Luôn có **owner, timeline, tiêu chí đủ bằng chứng và cơ chế dừng an toàn**.

## 38. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Nhận diện đúng API version thực sự được phục vụ

```gherkin
Given gateway hỗ trợ v1 và v2 theo policy
When client yêu cầu một version hợp lệ
Then telemetry ghi resolvedApiVersion theo version đã định tuyến
And không suy API version từ SDK release hay ETag
```

### AC-02 — Phân biệt requested và resolved version

```gherkin
Given client yêu cầu một version không được hỗ trợ
When gateway từ chối request
Then event ghi version đã yêu cầu và outcome bị từ chối
And không ghi rằng server đã phục vụ version không tồn tại
```

### AC-03 — Distinct integrations không phải request count

```gherkin
Given một integration gửi 1000 request còn integration khác gửi 1 request
When tính số integration đã dùng v1 trong cửa sổ
Then kết quả là 2 integrations được xác minh
And không kết luận có 1001 consumers
```

### AC-04 — Tỷ lệ traffic không đủ để quyết định sunset

```gherkin
Given traffic v1 chỉ còn 0.1% tổng số request
And một batch chứng chỉ quan trọng vẫn sử dụng v1
When đánh giá readiness để ngừng v1
Then hệ thống chưa tự động cho phép sunset
And cần đánh giá business criticality, owner và migration status
```

### AC-05 — Version cũ bị từ chối vẫn được theo dõi

```gherkin
Given API v1 không còn phục vụ request thành công
When client tiếp tục gửi request tới /v1/certificates
Then telemetry vẫn ghi legacy attempted and rejected theo policy
And dashboard không coi zero success là zero dependency
```

### AC-06 — Request IDs không dùng làm metric labels

```gherkin
Given API nhận nhiều request mỗi giây
When tạo metrics theo version và route
Then labels dùng tập giá trị được quản lý với cardinality phù hợp
And không gắn requestId, token hoặc raw resource ID làm time-series label
```

### AC-07 — Attribution dựa vào danh tính đã xác minh

```gherkin
Given một request không xác thực được caller
When tạo usage event
Then không tự gán integrationId chỉ dựa vào User-Agent hoặc IP
And thất bại được phân loại unattributed theo policy
```

### AC-08 — Scope tenant không bị lộ trong dashboard

```gherkin
Given partner A được xem quota và usage của chính mình
When A truy vấn dashboard hoặc export
Then API kiểm authorization theo tenant và registration
And không trả usage, owner hoặc quota của partner B
```

### AC-09 — Log không chứa credential

```gherkin
Given client gửi Authorization Bearer tới API
When gateway tạo request log
Then log không lưu raw Authorization, API key hay session cookie
And chỉ giữ metadata cần thiết và đã được phép
```

### AC-10 — Last request khác last business success

```gherkin
Given một integration vẫn gửi heartbeat nhưng đồng bộ chứng chỉ thất bại
When tính health status
Then lastRequestAt có thể mới nhưng lastBusinessCompletionAt vẫn cũ
And hệ thống có thể đánh dấu DEGRADED hoặc missed run theo policy
```

### AC-11 — Batch cuối tháng không bị báo retired sai

```gherkin
Given integration có lịch batch ngày làm việc cuối tháng
When không có request trong 20 ngày nhưng chưa đến deadline
Then trạng thái có thể là EXPECTED_IDLE
And không thu hồi credential chỉ vì 20 ngày không có traffic
```

### AC-12 — Missed expected run tạo cảnh báo đúng chủ sở hữu

```gherkin
Given batch được kỳ vọng hoàn thành trước một deadline có timezone rõ
When deadline qua mà không có terminal success
Then tạo alert MISSED_EXPECTED_RUN cho owner phù hợp
And có thông tin run/checkpoint để điều tra không lộ secret
```

### AC-13 — DR-only integration có kiểm tra riêng

```gherkin
Given một integration chỉ dùng khi failover
When API không thấy request trong 90 ngày
Then không tự kết luận integration đã bị loại bỏ
And dùng owner confirmation hoặc approved DR drill làm bằng chứng
```

### AC-14 — Webhook-only integration không bị chấm theo REST calls

```gherkin
Given một integration chỉ nhận webhook và không gọi REST API
When đánh giá activity
Then dùng delivery và acknowledgement/outcome signals được thỏa thuận
And không đánh giá inactive chỉ vì outbound REST requests bằng 0
```

### AC-15 — Quota unit và window được công bố

```gherkin
Given một đối tác được cấp monthly quota
When portal hiển thị used và remaining
Then có unit, limit, policy scope và resetAt cụ thể
And không trộn monthly quota với per-second rate limit
```

### AC-16 — Remaining được tính nhất quán

```gherkin
Given quota limit là 120000 chargeable calls
And usage ledger ghi 96000 chargeable calls
When tính quota remaining
Then remaining là 24000 calls
And used percentage là 80%
```

### AC-17 — Dự báo cạn quota dựa trên giả định

```gherkin
Given quota remaining là 24000 calls
And burn rate giả định là 4000 calls mỗi ngày
And thời điểm reset còn 9 ngày
When dự báo exhaustion
Then time to exhaust xấp xỉ 6 ngày
And báo cáo ghi rõ giả định traffic và độ bất định
```

### AC-18 — 429 do burst không đồng nghĩa hết quota kỳ

```gherkin
Given caller còn 30000 calls trong quota tháng
When gửi burst vượt rate limit mỗi giây
Then API có thể trả 429 theo rate policy
And support không kết luận monthly quota đã cạn
```

### AC-19 — 401 không được sửa bằng tăng quota

```gherkin
Given một integration nhận 401 do token không hợp lệ
When phân tích lỗi trong dashboard
Then phân loại authentication failure
And không tự tăng quota hoặc bỏ token validation để sửa
```

### AC-20 — 202 không được đếm là business completion

```gherkin
Given POST cấp chứng chỉ trả 202 cùng operationId
When pipeline tính HTTP success và business success
Then HTTP attempt/accepted request được ghi riêng
And chỉ ghi terminal business success khi có bằng chứng operation hoàn tất
```

### AC-21 — Retry không bị đếm thành nhiều ý định nghiệp vụ

```gherkin
Given một POST với idempotency key K bị mất response
When client retry cùng business intent và provider deduplicate đúng contract
Then hệ thống ghi các HTTP attempts riêng
And business operation chỉ được tính theo định nghĩa dedup/charging policy
```

### AC-22 — Collector lỗi không tạo “zero usage” giả

```gherkin
Given collector mất events từ một region
When dashboard tính traffic hoặc lastSeen
Then data quality được đánh dấu incomplete hoặc unknown
And không cho phép tự động sunset hoặc revoke theo zero traffic
```

### AC-23 — Quota counters có kiểm duplicate và ingest lag

```gherkin
Given usage events có thể bị gửi lại sau sự cố collector
When hệ thống đối soát quota reporting
Then deduplicate theo nguồn và định nghĩa có thẩm quyền
And thông báo latency hoặc sai lệch có thể có
```

### AC-24 — Cảnh báo hạn mức có người chịu trách nhiệm

```gherkin
Given forecast cho thấy quota sẽ cạn trước reset
When hệ thống tạo cảnh báo
Then cảnh báo nêu policy, đơn vị, mức dùng và owner phù hợp
And có runbook tối ưu client hoặc xin quota change đúng quy trình
```

### AC-25 — Điều chỉnh quota phải có audit

```gherkin
Given quota admin được phép tăng limit cho một integration
When quota policy được thay đổi
Then ghi giá trị trước/sau, thời điểm hiệu lực, lý do và người phê duyệt
And caller không tự cấp quyền lợi bằng header do mình gửi
```

### AC-26 — Rate limit bảo vệ tenant khác

```gherkin
Given tenant A phát tải rất cao
When quota/rate policy giới hạn A
Then hệ thống áp fair-use hoặc backpressure theo contract
And không cấp A quyền xem dữ liệu hoặc sử dụng quota của tenant B
```

### AC-27 — Chủ sở hữu tích hợp phải được xác nhận

```gherkin
Given một client v1 có traffic nhưng registry không có owner hợp lệ
When đánh giá migration cohort
Then đánh dấu UNKNOWN_OWNER và mở điều tra
And không tự ghi RETIRED chỉ từ thiếu thông tin
```

### AC-28 — Migration cần kiểm thành công nghiệp vụ v2

```gherkin
Given client v1 bắt đầu phát request thử tới v2
When migration dashboard hiển thị adoption
Then chỉ đánh dấu migrated theo tiêu chí operation/business success đã công bố
And không coi một GET smoke test v2 là toàn bộ workflow đã chuyển
```

### AC-29 — Sunset cần kiểm chu kỳ hoạt động thưa

```gherkin
Given có monthly batch và DR-only consumers
When owner đề xuất ngừng API v1
Then đánh giá chu kỳ kỳ vọng, owner sign-off và exception phù hợp
And không chỉ dựa trên số request v1 trong 7 ngày
```

### AC-30 — Sau sunset vẫn theo dõi legacy attempts

```gherkin
Given v1 đã sunset theo change policy
When vẫn có client gửi request tới route v1
Then thống kê được attempts bị từ chối và ảnh hưởng tới consumer
And support có khả năng xác định migration issue theo dữ liệu đã được phép
```

### AC-31 — Lịch kỳ vọng phải tôn trọng múi giờ

```gherkin
Given batch chạy vào ngày làm việc cuối cùng trong tháng theo múi giờ đã công bố
When hệ thống tính expected deadline
Then dùng business calendar và timezone phù hợp
And không báo missed run chỉ do chuyển đổi ngày UTC sai
```

### AC-32 — Quản trị log retention phù hợp lịch tích hợp

```gherkin
Given có một integration chỉ gọi mỗi quý
When thiết kế retention và báo cáo long-term usage
Then có aggregate hoặc bằng chứng hợp lệ đủ phủ chu kỳ theo policy
And không kết luận không có usage vì raw logs chỉ còn 7 ngày
```

### AC-33 — Quota không được suy từ sampled tracing

```gherkin
Given distributed traces được lấy mẫu 10%
When tính quota dùng để charge hoặc enforce
Then dùng usage ledger hoặc nguồn có thẩm quyền được đối soát
And không nhân ngẫu nhiên số traces để đưa ra số tính phí chắc chắn
```

### AC-34 — Version telemetry không giấu lỗi khác biệt

```gherkin
Given v1 có nhiều 429 còn v2 có nhiều 2xx
When dashboard hiển thị API version adoption
Then tách attempted, authenticated, admitted và business-completed events
And không tính lỗi 429 như successful business operation
```

### AC-35 — Quyết định release dựa trên bằng chứng

```gherkin
Given một báo cáo đề xuất sunset v1
And telemetry còn thiếu hoặc owner batch chưa xác nhận
When release committee xem quyết định
Then kết quả là NO_GO hoặc INVESTIGATE theo policy
And không cho UNKNOWN tự chuyển thành GO
```

## 39. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “V1 chỉ có 1% RPS, có thể tắt.” | RPS không thể hiện criticality. | Xem distinct clients, workflows và owner. |
| “Không ai gọi v1 hôm nay.” | Có thể batch, DR, offline. | Cửa sổ theo cadence, không chỉ 24h. |
| “Không thấy log nghĩa không dùng.” | Collector có thể lỗi/retention ngắn. | Kiểm data quality và registry. |
| “SDK v3 tương đương API v3.” | SDK có thể gọi API v1. | Theo dõi resolved API contract version. |
| “ETag v9 là API v9.” | ETag là validator representation. | Tách resource state và contract version. |
| “Client tự khai version nên đó là version phục vụ.” | Unsupported request có thể bị từ chối. | Requested khác resolved version. |
| “Một triệu requests là một triệu consumers.” | Một client có thể gửi rất nhiều attempts. | Distinct verified integration IDs. |
| “Một token prefix nhận dạng chắc người dùng.” | Token/secret nhạy cảm, có thể rotate. | Dùng identity được xác thực và registry. |
| “Lấy User-Agent/IP làm chủ sở hữu.” | Có thể giả, NAT, proxy. | Dựa auth registration và owner mapping. |
| “Last request mới là tích hợp khỏe.” | Heartbeat có thể sống nhưng business fail. | Theo dõi last business success. |
| “Không có GET nghĩa không có tích hợp.” | Có webhook-only integration. | Chọn expected signal đúng luồng. |
| “Không hoạt động 30 ngày thì retired.” | Có month-end/quý/DR. | Retired là trạng thái cần xác nhận. |
| “Quota tháng và RPS giống nhau.” | Khác thời gian/đơn vị. | Tách quota, rate, concurrency, budget. |
| “Quota còn thì 429 phải sai.” | Có thể vượt burst limit. | Kiểm policy dimension. |
| “429 chắc chắn hết quota tháng.” | Có thể rate limit ngắn hạn. | Có code/policy rõ. |
| “401 do quota hết.” | 401 liên quan authentication. | Kiểm token issuer/audience/expiry. |
| “202 là job thành công.” | Accepted khác completed. | Theo dõi terminal outcome. |
| “Retry cùng POST phải tính hai chứng chỉ.” | Có thể một business intent. | Đếm attempts và side effects riêng. |
| “Quota usage = đếm status 2xx.” | Charging policy có thể khác. | Ledger và unit semantics. |
| “Nhìn số traces nhân lên để tính phí.” | Sampling và bias. | Sử dụng nguồn đầy đủ/đối soát. |
| “80% quota luôn nguy hiểm.” | Phụ thuộc reset và tốc độ tiêu thụ. | Forecast + lịch + business context. |
| “Burn rate 0 nghĩa an toàn.” | Có thể integration ngừng hoạt động sai. | Kiểm expected schedule và collector. |
| “Tăng quota chữa được retry storm.” | Có thể tăng tải xấu. | Fix client backoff/batching. |
| “Tắt limiter giúp giải quyết sự cố.” | Gây noisy neighbor/cạn resource. | Kiểm governance/fairness. |
| “Metrics phải chứa tenant ID để tiện lọc.” | High cardinality và rò dữ liệu. | Aggregates metrics, detail trong store có ACL. |
| “Log đầy đủ token giúp debug.” | Lộ credential nghiêm trọng. | Redact và correlation ID. |
| “Migration xong khi client có một GET v2.” | Workflow/async có thể chưa chạy. | Business-success verification. |
| “Sunset xong thì không cần xem v1.” | Legacy requests vẫn đến và thất bại. | Theo dõi attempts bị từ chối. |
| “Chỉ cần gửi Deprecation header.” | Client hiếm chạy có thể không thấy. | Owner outreach, docs, thông báo đa kênh. |
| “Quota change chỉ là config nội bộ.” | Có thể phá client đang dùng. | Contract governance và audit. |
| “Telemetry có sẵn nghĩa luôn đúng.” | Ingest lag, sampling, duplicate. | Data-quality SLI và đối soát. |
| “Không có owner thì có thể xóa.” | Unknown chưa phải retired. | Điều tra/đối chiếu quyền và kế hoạch. |

## 40. Checklist trước khi ra quyết định vận hành API

- [ ] Có inventory integration theo **ID đã xác minh**, owner và tenant scope.
- [ ] Có environment sandbox/production và API version được công bố.
- [ ] Phân biệt API contract version, SDK release, server build và ETag.
- [ ] Có `resolved_api_version` theo gateway/server policy, không chỉ raw header/path.
- [ ] Theo dõi cả legacy served và legacy attempted-but-rejected.
- [ ] Đếm attempts, authenticated, admitted, 2xx, errors và business completion riêng.
- [ ] Distinct integration counts không bị đánh đồng với request volumes.
- [ ] Phân nhóm legacy consumers theo criticality, route, owner và migration status.
- [ ] Cửa sổ đo đủ phủ batch tháng/quý, DR hoặc người dùng ngoại tuyến liên quan.
- [ ] Có expected schedule và tín hiệu nghiệp vụ riêng cho tích hợp ít hoạt động.
- [ ] Last request, last success, last terminal completion, last contact được phân biệt.
- [ ] Không tự coi im lặng là retired hoặc delete client registration.
- [ ] Có trạng thái UNKNOWN khi thiếu owner/telemetry.
- [ ] Metrics labels có cardinality thấp; logs/traces có policy truy cập phù hợp.
- [ ] Không log Bearer token, API key, cookie, PII hoặc raw response nhạy cảm.
- [ ] Dashboard usage self-service có tenant-level authorization.
- [ ] Có monitoring ingest lag, dropped events, sampling và duplicate events.
- [ ] Có cách đối soát usage counters với ledger khi tính phí/quota cứng.
- [ ] Quota nêu subject, unit, policy, window, reset timezone và scope rõ.
- [ ] Rate limit ngắn hạn, usage quota, concurrency, cost và global protection được tách.
- [ ] 429 được phân loại theo policy; không nhầm với 401/403/503.
- [ ] Có retry guidance, backoff, jitter và budget cho consumer khi phù hợp.
- [ ] Quota remaining, used percent và burn-rate forecast được tính đúng.
- [ ] Dự báo cạn quota gắn với ngày reset, seasonality và planned batch.
- [ ] Có cảnh báo quota theo khả năng hành động và owner, không spam.
- [ ] Có runbook 429, 401, token rotate, job failure và collector outage.
- [ ] Quota change có phê duyệt, audit, thời điểm hiệu lực và expiry nếu tạm thời.
- [ ] Không bỏ limiter hoặc bỏ authentication để chữa một dashboard xấu.
- [ ] Tenant fairness và giới hạn chi phí resource nặng được xem xét.
- [ ] Có kiểm tra webhook-only, async và DR integrations bằng đúng expected signal.
- [ ] Có migration guide v2 và cách xác minh business workflow thành công.
- [ ] Đã liên hệ owners còn dùng v1, không chỉ nhìn tỷ lệ RPS.
- [ ] Có kế hoạch deprecation/sunset, thông báo qua nhiều kênh, exception có hạn.
- [ ] Có bằng chứng không còn dependency chưa xử lý hoặc có contingency đã được duyệt.
- [ ] Có pre-sunset review và điều kiện GO/NO-GO/UNKNOWN.
- [ ] Sau sunset vẫn theo dõi các request cố gọi v1, lỗi và support cases.
- [ ] Có runbook/canary/rollback cho routing, schema, permissions và dữ liệu nghiệp vụ.
- [ ] Không coi báo cáo hoàn thành local hoặc telemetry dashboard là chứng nhận học thuật hay sản phẩm đã phát hành.

**Ghi nhớ:** quản trị API vận hành cần quan sát đồng thời **phiên bản hợp đồng thực tế đang được phục vụ, mức sử dụng/quota theo chính sách và sức khỏe nghiệp vụ của từng tích hợp**. Traffic v1 thấp không có nghĩa không còn phụ thuộc; 429 không nhất thiết là cạn quota kỳ; không có HTTP request gần đây không có nghĩa một batch, webhook receiver hay hệ thống DR đã nghỉ dùng. Hãy kết hợp **inventory có owner, telemetry đáng tin, expected schedule, quota ledger, business completion và migration evidence**, rồi mới cảnh báo, tăng giới hạn hoặc sunset. Quyết định tốt phải giữ đúng hợp đồng tích hợp, quyền riêng tư, tính công bằng tài nguyên, độ tin cậy và khả năng tương thích.
