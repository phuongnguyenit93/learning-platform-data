# Cung cấp trạng thái tiến độ, lịch sử và cách tiếp tục khi thao tác bị gián đoạn

## 1. Tình huống mở đầu: yêu cầu còn chạy khi người dùng đã rời khỏi màn hình

Một developer mở **Internal Developer Platform (IDP)** để cấp database cho dịch vụ `team-commerce/orders-api` ở staging. Sau khi gửi yêu cầu, portal hiển thị "Đang tạo tài nguyên". Developer chuyển sang họp, máy tính mất kết nối mạng. Hai mươi phút sau, họ quay lại portal và không thấy màn hình vừa thao tác. Họ không biết yêu cầu đã được tiếp nhận hay chưa, có cần gửi lại không, database đã tạo xong hay đang lỗi một phần.

Khi thiếu **trạng thái bền vững, lịch sử có thể truy vết và đường tiếp tục công việc**, một thao tác self-service dễ trở thành ticket hỏi đội platform. Việc người dùng đóng tab, đổi máy, hết phiên đăng nhập hoặc chuyển sang CLI là bình thường; những việc đó không nên làm mất dấu tiến trình của workflow.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** hỗ trợ developer tự tạo dịch vụ, cấp tài nguyên, triển khai theo *golden paths*, đồng thời sử dụng service catalog, template, API, chính sách bảo vệ và chỉ số trải nghiệm nhà phát triển. Vì vậy, **giao diện tự phục vụ** cần giúp người dùng luôn trả lời được bốn câu hỏi:

1. **Việc của tôi đang ở đâu?** Mốc tiến trình hiện tại, người hoặc hệ thống đang chờ, thời điểm cập nhật gần nhất.
2. **Điều gì đã xảy ra?** Lịch sử những bước đã hoàn tất, quyết định phê duyệt, lần thử lại, lỗi và tài nguyên đã tạo.
3. **Tôi nên làm gì tiếp?** Chờ, cung cấp thêm thông tin, mở PR, sửa yêu cầu, retry bước phù hợp, hủy hoặc liên hệ đầu mối.
4. **Nếu màn hình hoặc kết nối bị gián đoạn, làm sao quay lại?** Tra cứu bằng service/request/operation ID, liên kết bền vững và trạng thái độc lập với phiên trình duyệt.

**Nguyên tắc trọng tâm:** tiến trình thuộc về **workflow bền vững của nền tảng**, còn portal, CLI, API và Git chỉ là các điểm quan sát và tương tác. Đóng cửa sổ không phải hủy công việc; làm mới trang không phải gửi lại yêu cầu.

### Kết quả học tập

Sau bài này, bạn có thể:

- Thiết kế timeline tiến độ có ý nghĩa, phân biệt **operation**, **step**, **approval** và **resource health**.
- Lưu và truy vấn lịch sử thay đổi trạng thái bằng định danh, timestamp, người thực hiện và nguyên nhân.
- Thiết kế **resume/handoff** khi refresh trang, mất mạng, đổi thiết bị, CI timeout hoặc PR cần review.
- Chọn cơ chế polling, event streaming, webhook và reconciliation phù hợp.
- Phân biệt **tiếp tục theo dõi**, **tiếp tục workflow sau khi chờ**, **retry**, **cancel** và **tạo yêu cầu mới**.
- Xác thực quyền, tránh thao tác trùng lặp và đo mức tự phục hồi của trải nghiệm.

## 2. Ba lớp thông tin: trạng thái hiện tại, lịch sử, hành động tiếp theo

Một màn hình trạng thái hữu ích không chỉ hiển thị một nhãn `RUNNING`. Nó cần kết hợp ba lớp:

| Lớp thông tin | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Trạng thái hiện tại (current status)** | Bây giờ workflow đang ở giai đoạn nào? | "Đang cấu hình quyền kết nối database" |
| **Lịch sử (history/timeline)** | Những sự kiện nào đã xảy ra và vào lúc nào? | "14:05 tạo database; 14:06 thêm secret reference; 14:07 chờ binding" |
| **Hành động tiếp theo (next actions)** | Ai cần làm gì để tiếp tục? | "Không cần thao tác; nền tảng đang chạy" hoặc "Bổ sung owner approval tại PR #42" |

Cả ba cùng dùng **một định danh operation** và có thể được đọc từ các kênh khác nhau. Khi workflow hoàn tất, lịch sử vẫn có giá trị phục vụ audit và điều tra; khi tài nguyên tiếp tục hoạt động, **resource health** được quan sát riêng.

### Ví dụ cách diễn đạt khác nhau

**Mơ hồ:**

> Đang xử lý...

**Có thể hành động:**

> **Đang cấp database** cho `orders-api` ở staging. Bước hiện tại: cấu hình service binding. Đã hoàn thành tạo database và thiết lập tham chiếu secret. Cập nhật lần cuối lúc 14:07. Mã thao tác: `op-2042`. Bạn có thể rời trang; tiếp tục theo dõi từ Service Catalog → Orders API → Activity.

Nếu không xác minh được trạng thái mới nhất, **không thay "đang xử lý" bằng "thất bại"**. Hãy thể hiện trạng thái nguồn, lần cập nhật cuối và tình trạng mất kết nối riêng.

## 3. Mô hình domain: request, operation, step, resource và event

Một IDP thường có nhiều loại đối tượng; cần tách chúng để lịch sử không bị mâu thuẫn.

| Đối tượng | Vai trò | ID/thuộc tính quan trọng |
| --- | --- | --- |
| **Request** | Ý định tạo, sửa, triển khai hoặc thu hồi | `requestId`, actor, target, input version, createdAt |
| **Operation** | Một quá trình thực thi có vòng đời và kết quả xác định | `operationId`, type, state, workflow version, parent request |
| **Step** | Một công đoạn trong operation | `stepId`, state, attempt, startedAt, completedAt, output/error |
| **Event** | Bản ghi một việc đã xảy ra trong lịch sử | `eventId`, sequence, occurredAt, type, actor, correlationId |
| **Resource** | Tài nguyên tồn tại và được quản lý độc lập với operation | `resourceId`, desired state, observed state, health |
| **Approval** | Quyết định cần người/nhóm có thẩm quyền | `approvalId`, reviewer, decision, reason, timestamps |
| **Change/PR** | Đề nghị thay đổi khai báo, có review và commit | `changeId`, PR URL, commit, applied revision |
| **Recovery operation** | Lần sửa lỗi, retry hoặc cleanup được ủy quyền | `operationId` mới hoặc attempt mới, liên kết `causedBy` |

Một request có thể tạo operation "sinh PR", tiếp đó tạo operation "reconcile" và "verify". Nếu chỉ có một ID dài hạn cho toàn hành trình cũng được, nhưng hệ thống cần công bố rõ **loại operation và completion contract** để "PR tạo thành công" không bị hiểu là "production sẵn sàng".

### Sơ đồ liên kết

~~~mermaid
flowchart TD
    U["Người dùng / CI"] --> R["Request req-2042"]
    R --> O["Operation op-2042"]
    O --> E["Timeline events"]
    O --> S1["Step: validate"]
    O --> S2["Step: provision"]
    O --> S3["Step: bind service"]
    O --> S4["Step: verify"]
    S2 --> DB["Database resource"]
    S3 --> Bind["Service binding"]
    O --> A["Approval / PR nếu cần"]
    O --> Next["Next-action resolver"]
    DB --> H["Runtime health"]
    E --> View["Portal / CLI / API"]
    H --> View
    Next --> View
~~~

**Service catalog** giúp tìm lại hành trình từ service và owner; **operation store** giữ lịch sử tiến trình; **runtime/observability** cung cấp health hiện tại. Không nên dùng chỉ mỗi log CI hay chỉ mỗi database trạng thái portal làm nguồn sự thật cho toàn hệ thống.

## 4. Định nghĩa trạng thái cho từng loại đối tượng

Những từ "thành công", "đang xử lý", "sẵn sàng" có thể có nghĩa khác nhau. Thiết kế tốt bắt đầu từ **hợp đồng trạng thái và điều kiện chuyển**.

### Operation states tham khảo

| Trạng thái | Ý nghĩa | Hành động của người dùng |
| --- | --- | --- |
| `RECEIVED` | Yêu cầu đã có mã theo dõi | Theo dõi; chưa coi tài nguyên sẵn sàng |
| `VALIDATING` | Kiểm tra input, quyền, policy, quota | Theo dõi hoặc sửa sau khi bị từ chối |
| `WAITING_APPROVAL` | Chờ reviewer/approval | Mở PR, xem nhóm duyệt và điều kiện |
| `WAITING_INPUT` | Cần thêm thông tin hoặc quyết định từ người gửi | Bổ sung yêu cầu qua hành động được hỗ trợ |
| `QUEUED` | Đủ điều kiện để xếp hàng thực thi | Theo dõi; xem nguyên nhân chờ nếu có |
| `RUNNING` | Các bước tự động đang chạy | Xem bước hiện tại và cập nhật gần nhất |
| `RETRYING` | Đang thử lại bước có lỗi tạm thời | Theo dõi lần thử và giới hạn retry |
| `VERIFYING` | Đã cấp/áp dụng phần chính, đang kiểm tra khả năng dùng được | Chưa coi capability READY |
| `SUCCEEDED` | Operation đạt completion contract cụ thể | Mở resource/PR/deployment đúng loại |
| `FAILED` | Workflow không đạt kết quả theo hợp đồng | Xem phần đã tạo, lỗi và đường phục hồi |
| `REJECTED` | Yêu cầu bị từ chối do validation/policy/reviewer | Sửa đầu vào hoặc xin quyền khi phù hợp |
| `CANCELLING` | Đã nhận yêu cầu hủy, đang xử lý side effects | Theo dõi, chưa khẳng định đã hủy |
| `CANCELLED` | Đã kết thúc hủy theo bảo đảm công bố | Xem tài nguyên còn tồn tại và cleanup |
| `EXPIRED` | Yêu cầu/phê duyệt hết hạn trước khi thực thi | Xem có thể gia hạn hoặc gửi mới |

Đây là ví dụ thiết kế, không phải enum bắt buộc cho mọi IDP. Các operation riêng có thể có trạng thái ít hơn. Việc thêm state mới phải có quy tắc tương thích để CLI và automation xử lý được giá trị không biết trước.

### Step states

`PENDING` → `RUNNING` → `SUCCEEDED` / `FAILED` / `SKIPPED`, có thể `RETRYING`. **Step retry count** khác với số lần người dùng gửi lại request. Cần lưu attempts với thời điểm và nguyên nhân để audit.

### Resource states

Resource có thể `CREATING`, `ACTIVE`, `UPDATING`, `DELETING`; health có thể `READY`, `DEGRADED`, `UNAVAILABLE` hoặc `UNKNOWN`. Một operation nâng cấu hình đang RUNNING **không nhất thiết làm resource mất READY**. Operation tạo hôm qua SUCCEEDED **không đảm bảo resource hôm nay còn healthy**.

### State machine operation

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: invalid / denied
    VALIDATING --> WAITING_APPROVAL: review required
    VALIDATING --> QUEUED: accepted for execution
    WAITING_APPROVAL --> WAITING_INPUT: details requested
    WAITING_INPUT --> WAITING_APPROVAL: details supplied
    WAITING_APPROVAL --> REJECTED: review denied
    WAITING_APPROVAL --> QUEUED: approved
    QUEUED --> RUNNING
    RUNNING --> RETRYING: transient failure
    RETRYING --> RUNNING: retry scheduled
    RUNNING --> VERIFYING: steps applied
    VERIFYING --> SUCCEEDED: completion criteria passed
    RUNNING --> FAILED: terminal error
    VERIFYING --> FAILED: verification failed
    WAITING_APPROVAL --> EXPIRED: request timed out
    SUCCEEDED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
~~~

Sơ đồ chưa thể hiện mọi nhánh cancel/rollback. Hệ thống sản xuất phải định nghĩa rõ transitions hợp lệ, ai được phép thực hiện và cách xử lý event đến trễ.

## 5. Hiển thị tiến độ bằng milestone thật, không phải phần trăm tưởng tượng

Một workflow cấp database có thể gồm nhiều bước với thời gian rất khác nhau. Việc gán 10% cho mỗi bước tạo ra **thanh tiến độ không phản ánh thời gian còn lại**.

### Milestone có ý nghĩa

| Mốc | Dữ liệu cần hiển thị | Khi thất bại |
| --- | --- | --- |
| Ghi nhận | Request ID, createdAt | Nếu không nhận được response, tra cứu an toàn |
| Kiểm tra đầu vào | Field/schema/policy validation | Gắn lỗi với field hoặc quyền có thể sửa |
| Phê duyệt | Nhóm duyệt, PR link, updatedAt | Nêu lý do từ chối hoặc yêu cầu bổ sung |
| Xếp hàng | Đã vào queue, lý do đợi nếu biết | Không bịa thứ tự/ETA nếu chưa đo được |
| Tạo resource | Loại tài nguyên và bước đang chạy | Hiện step error và side effects |
| Gắn dependency | IAM, network, secret reference, binding | Hiện điều kiện chưa đạt |
| Verify | Readiness/health checks bắt buộc | Không đánh dấu READY nếu check chưa đạt |
| Bàn giao | Resource ID, liên kết, hướng dẫn sử dụng | Bàn giao phần đã tạo và đường xử lý nếu partial |

### Khi nào hiển thị phần trăm?

Chỉ dùng `%` khi có **khối lượng công việc xác định và đo được**: upload `bytesSent/totalBytes`, di chuyển dữ liệu có tổng số đối tượng đáng tin, rollout có số target healthy/desired và điều kiện đã rõ.

Khi không biết tổng lượng công việc, dùng:

- **Timeline/mốc:** mốc đã xong, đang chạy, chưa bắt đầu.
- **Tên bước và mô tả:** "Đang kiểm tra kết nối từ ứng dụng".
- **Thời điểm cập nhật:** "Lần cập nhật gần nhất ...".
- **Thời gian đã chờ:** nếu người dùng cần đánh giá có bị treo không.
- **Trạng thái điều kiện:** "Đang chờ reviewer" thay vì spinner.
- **Đường điều tra:** liên kết logs/runbook có phân quyền nếu đã chậm bất thường.

Nếu có SLO hoặc phân vị thời gian lịch sử, có thể hiển thị mức tham khảo với nhãn rõ. **Không biến thống kê quá khứ thành đồng hồ đếm ngược chắc chắn cho request hiện tại.**

## 6. Timeline phải giúp người dùng phân biệt "ai đang chờ ai"

Một danh sách chỉ ghi "Started / Updated / Finished" không giúp tìm điểm nghẽn. Timeline nên thể hiện **trạng thái và chủ thể chịu trách nhiệm**.

Ví dụ:

~~~text
Yêu cầu: Tạo database orders-db cho orders-api / staging
Operation: op-2042

14:00  ĐÃ NHẬN                 Người gửi: developer thuộc team-commerce
14:00  ĐÃ KIỂM TRA             Schema, quyền, policy, quota: PASS
14:01  ĐÃ VÀO HÀNG ĐỢI         Nền tảng đang lập lịch
14:02  ĐÃ TẠO DATABASE         Resource: team-commerce/staging/orders-db
14:04  ĐÃ CẤU HÌNH SECRET      Tạo tham chiếu, không hiển thị giá trị bí mật
14:05  ĐANG THIẾT LẬP BINDING  Hệ thống đang cấp quyền kết nối
       CHƯA KIỂM TRA KẾT NỐI   Bước tiếp theo khi binding hoàn tất
~~~

Nếu cần approval, timeline phải tách:

~~~text
09:10  REQUEST ACCEPTED
09:11  POLICY REVIEW REQUIRED
09:12  PR #42 CREATED
09:13  WAITING APPROVAL — nhóm chủ sở hữu production
       NEXT ACTION — reviewer đánh giá thay đổi tại PR #42
~~~

Tránh hiển thị mọi mốc pending như lỗi. Với yêu cầu cần người dùng bổ sung dữ liệu, **gán trách nhiệm cho actor cụ thể** và cung cấp nút/link đúng chỗ. Người gửi không nên phải đoán cần reply trong PR, gửi ticket hay sửa form.

### Giữ thông tin đúng theo mức quyền

Một developer có thể xem mốc "đang cấu hình network" và error code, nhưng không có quyền xem định danh subnet nội bộ. Các phần log sâu dành cho operator phải được bảo vệ. Timeline dễ hiểu không đòi hỏi lộ kiến trúc hạ tầng hoặc secret.

## 7. Lịch sử khác với log kỹ thuật và audit

Ba loại dữ liệu phục vụ mục đích khác nhau:

| Loại | Người dùng chính | Nội dung |
| --- | --- | --- |
| **User-facing activity history** | Developer/service owner | Những mốc có ý nghĩa nghiệp vụ, lý do, liên kết và hành động tiếp |
| **Diagnostic logs/traces** | Platform/on-call | Chi tiết thực thi, duration, exception, provider request IDs |
| **Audit trail** | Security/compliance/owner có quyền | Ai thực hiện, quyền/policy nào, thay đổi gì, khi nào, kết quả và phê duyệt |

Một hành động có thể có cùng operation ID và correlation ID xuyên cả ba, nhưng **mức độ chi tiết và quyền xem** khác nhau. Không copy toàn bộ stack trace vào activity feed.

### Sự kiện lịch sử tối thiểu

Mỗi event có thể chứa:

- `eventId` duy nhất; `operationId` và `requestId` tương ứng.
- `sequence` tăng theo operation hoặc version để xác định thứ tự logic.
- `type` và `stepId` có tên ổn định, ví dụ `operation.step.completed`.
- `occurredAt` là thời điểm sự kiện xảy ra; `recordedAt` khi nhận vào hệ thống nếu cần.
- `actorType`, `actorId` hoặc service identity theo phạm vi xem.
- `fromState`, `toState`, `attempt` và nguyên nhân chuyển.
- `resourceRefs`, PR/commit và liên kết tới log được phép.
- `messageCode`, `details` đã lọc, cùng `correlationId`.
- `workflowVersion`/`templateVersion` nếu liên quan tới quyết định.

Ví dụ sự kiện minh họa:

~~~json
{
  "eventId": "evt-2042-005",
  "operationId": "op-2042",
  "requestId": "req-2042",
  "sequence": 5,
  "type": "operation.step.completed",
  "stepId": "provision-database",
  "attempt": 1,
  "fromState": "RUNNING",
  "toState": "SUCCEEDED",
  "occurredAt": "2026-12-01T07:02:15Z",
  "recordedAt": "2026-12-01T07:02:16Z",
  "resourceRefs": ["team-commerce/staging/orders-db"],
  "correlationId": "trace-example-2042",
  "messageCode": "DATABASE_PROVISIONED"
}
~~~

Các tên và thời điểm chỉ là **dữ liệu ví dụ**, không phải giao thức mặc định của IDP.

### Bền vững và truy vấn được

Lịch sử phải nằm trong nguồn lưu trữ bền vững hoặc được dẫn xuất từ event/audit store tin cậy, **không chỉ giữ trong state của trình duyệt**. Có thể dùng event append-only kèm snapshot hiện tại để truy vấn nhanh, hoặc workflow engine có lịch sử chuyển trạng thái đáng tin. Chọn kiến trúc dựa trên quy mô và nhu cầu kiểm toán, không nhất thiết triển khai event sourcing toàn diện chỉ để có timeline.

## 8. Thứ tự sự kiện, event trùng và dữ liệu tới muộn

Hệ thống phân tán có thể gửi event tới portal, API projection và webhook ở thời điểm khác nhau. Nếu chỉ lấy sự kiện **đến sau cùng**, UI có thể đi lùi từ `VERIFYING` về `RUNNING` do event cũ đến muộn.

### Những quy tắc có ích

1. Dùng **sequence/version theo operation** nếu cần xác định thứ tự logic; timestamp máy khác nhau chưa chắc đủ.
2. Event có ID để **deduplicate**, vì webhook và message queue có thể giao nhiều lần.
3. Bản ghi trạng thái phải được cập nhật theo **transition hợp lệ** và version/compare-and-swap phù hợp.
4. Client nhận push event nên kiểm tra version, bỏ qua event cũ hoặc đọc lại snapshot từ status API.
5. Khi stream bị gián đoạn, client dùng **cursor** hoặc `lastEventId` để xin sự kiện bị lỡ nếu hệ thống hỗ trợ, rồi đối chiếu snapshot.
6. Một event quá cũ không được làm biến mất lỗi mới hoặc đưa resource từ `FAILED` thành `RUNNING`.
7. Với dữ liệu từ các hệ thống khác nhau, ghi rõ source/`observedAt`; "cập nhật lúc" không tự chứng minh mọi nguồn đã đồng bộ.

~~~mermaid
sequenceDiagram
    participant W as Workflow
    participant E as Event store
    participant UI as Portal
    W->>E: Event seq=10 RUNNING
    W->>E: Event seq=11 VERIFYING
    E-->>UI: seq=11 VERIFYING
    E-->>UI: seq=10 RUNNING arrives late
    Note over UI: Ignore stale seq=10
    UI->>E: Read current snapshot if unsure
    E-->>UI: seq=11 VERIFYING
~~~

Sơ đồ nói về **một operation**. Khi nhiều operation cùng tác động lên resource, cần thêm resource version và quy tắc concurrency; không được so sánh sequence cục bộ của hai operation như một thứ tự toàn cục.

## 9. Trạng thái hiện tại nên là bản tóm tắt của một lịch sử có thể đối chiếu

Một `GET operation` thường cần trả nhanh trạng thái hiện tại. Danh sách event history có thể dài và được phân trang. Hai phần này phải **nhất quán về định danh và version**.

Ví dụ status response:

~~~json
{
  "operationId": "op-2042",
  "requestId": "req-2042",
  "type": "managed-database.provision",
  "state": "RUNNING",
  "stateVersion": 11,
  "currentStep": {
    "id": "configure-service-binding",
    "label": "Thiết lập quyền kết nối từ orders-api",
    "state": "RUNNING",
    "attempt": 1
  },
  "target": {
    "serviceId": "team-commerce/orders-api",
    "environment": "staging"
  },
  "resourceRefs": ["team-commerce/staging/orders-db"],
  "createdAt": "2026-12-01T07:00:00Z",
  "updatedAt": "2026-12-01T07:05:00Z",
  "nextActions": [
    {"type": "WAIT", "label": "Đợi hệ thống hoàn tất"}
  ],
  "links": {
    "self": "/v1/operations/op-2042",
    "events": "/v1/operations/op-2042/events",
    "portal": "/operations/op-2042"
  }
}
~~~

Nên công bố sự khác biệt giữa:

- `updatedAt`: khi trạng thái operation được ghi nhận/cập nhật.
- `observedAt`: khi một thành phần ngoài hệ thống được quan sát.
- `heartbeatAt`: lần cuối worker/controller xác nhận còn hoạt động nếu có.
- `completedAt`: khi operation đạt terminal state, nếu đã kết thúc.

Nếu heartbeat mất lâu, không tự động coi operation thất bại khi chưa có quy tắc timeout/reconciliation. Có thể hiện "Chưa có cập nhật mới; nền tảng đang kiểm tra" và liên kết hỗ trợ khi vượt ngưỡng vận hành.

## 10. Hợp đồng API cho tiến độ, lịch sử và hành động tiếp tục

Để các kênh cùng theo dõi, API nên có các năng lực:

| Mục đích | Endpoint minh họa | Ý nghĩa |
| --- | --- | --- |
| Gửi yêu cầu | `POST /v1/capability-requests` | Trả request/operation ID |
| Xem trạng thái | `GET /v1/operations/{id}` | Snapshot mới nhất được quyền xem |
| Xem lịch sử | `GET /v1/operations/{id}/events` | Events có phân trang/cursor |
| Liệt kê theo service | `GET /v1/services/{id}/operations` | Tìm lại công việc khi quên ID |
| Liệt kê công việc của tôi | `GET /v1/operations?requestedBy=me` | Trang hoạt động cá nhân |
| Xem hành động khả dụng | Thông qua `nextActions` hoặc endpoint capability | Không đoán quyền từ UI |
| Cung cấp input cần bổ sung | Endpoint action cụ thể, có version/authorization | Tiếp tục sau `WAITING_INPUT` |
| Retry/cancel nếu hợp lệ | Endpoint action riêng | Không tạo trùng hoặc xóa ngoài ý muốn |

Đây là **thiết kế API minh họa**, không phải endpoint của một sản phẩm có thật. Khi xây API, dùng hợp đồng có version, schema công bố, phân quyền theo actor và chống lộ dữ liệu giữa các team.

### Lịch sử có phân trang

~~~http
GET /v1/operations/op-2042/events?limit=20
Authorization: Bearer <access-token>
Accept: application/json
~~~

Phản hồi:

~~~json
{
  "operationId": "op-2042",
  "events": [
    {
      "eventId": "evt-2042-010",
      "sequence": 10,
      "type": "operation.step.started",
      "stepId": "configure-service-binding",
      "occurredAt": "2026-12-01T07:04:00Z"
    },
    {
      "eventId": "evt-2042-011",
      "sequence": 11,
      "type": "operation.progress.updated",
      "stepId": "configure-service-binding",
      "occurredAt": "2026-12-01T07:05:00Z"
    }
  ],
  "nextCursor": "opaque-cursor-example",
  "snapshotVersion": 11
}
~~~

Cursor nên là chuỗi **opaque** để client không tự suy luận logic phân trang. API cần công bố thứ tự trả, giới hạn page, xử lý event mới được thêm trong lúc phân trang và thời hạn lưu dữ liệu. Một số hệ thống có thể cho phân trang từ mới đến cũ; quan trọng là nhất quán và không bỏ lỡ event khi client nối lại.

### Cách nhận trạng thái sau submit

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-db-staging-001
Content-Type: application/json

{
  "capability": "managed-relational-database",
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "name": "orders-db"
}
~~~

Phản hồi khi công việc đang xử lý:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "requestId": "req-2042",
  "operationId": "op-2042",
  "state": "RECEIVED",
  "message": "Yêu cầu đã được tiếp nhận; việc cấp tài nguyên còn tiếp diễn.",
  "links": {
    "status": "/v1/operations/op-2042",
    "history": "/v1/operations/op-2042/events"
  }
}
~~~

`202 Accepted` không có nghĩa resource đã READY. API có thể kiểm tra trước một số điều kiện và từ chối ngay; những kiểm tra khác chỉ xảy ra trong workflow. Tài liệu phải nói rõ loại validation nào nằm ở từng giai đoạn.

## 11. Cách quay lại sau khi người dùng đóng tab hoặc làm mới trang

Tính năng "tiếp tục" đầu tiên là **tiếp tục quan sát đúng operation**, không nhất thiết là tiếp tục thực thi.

### Điều kiện thiết kế

1. Khi submit được nhận, lưu request/operation ID trên backend cùng actor và target.
2. Trả **deep link ổn định**, ví dụ `/operations/op-2042`; không chứa bearer token hoặc secret trong URL.
3. Từ **Service Catalog → Service → Activity**, cho phép tìm operation theo service, môi trường, loại thao tác và thời gian.
4. Có trang **My Requests** theo danh tính hiện tại, bao gồm công việc đang chạy, chờ tôi và đã kết thúc trong thời hạn lưu.
5. Khi tải lại, trang phải **truy vấn lại snapshot từ backend**; trạng thái frontend trước khi đóng không phải nguồn sự thật.
6. Khi session hết hạn, yêu cầu đăng nhập lại, rồi điều hướng về cùng resource nếu user còn quyền.
7. Giao diện có thể giữ filter/step trình bày, nhưng không được dựa vào browser storage để giữ lịch sử duy nhất.

### Mô phỏng hành trình

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal
    participant API as Platform API
    participant WF as Workflow
    Dev->>Portal: Submit create database
    Portal->>API: Request with idempotency key
    API-->>Portal: 202 + op-2042
    Portal-->>Dev: Show deep link /operations/op-2042
    Dev->>Portal: Close browser / lose connection
    WF->>WF: Continue steps independently
    Dev->>Portal: Sign in again, open Activity
    Portal->>API: GET op-2042
    API-->>Portal: Current state + next actions
    Portal-->>Dev: Restore timeline and context
~~~

Một nút **"Tiếp tục theo dõi"** nên mở lại trang trạng thái, còn **"Tiếp tục thao tác"** chỉ xuất hiện nếu workflow thực sự cần input hoặc quyết định mới.

## 12. Mất mạng hoặc refresh đúng lúc bấm Submit: trường hợp quan trọng nhất

Không phải lúc nào người dùng cũng nhận được operation ID. Ví dụ backend đã nhận request, nhưng response bị mất trên đường truyền. Nếu frontend hiển thị "Gửi thất bại" rồi user bấm lại, nền tảng có thể cấp trùng resource.

### Cơ chế tránh trùng

- **Submission ID/idempotency key:** frontend tạo trước khi gửi, giữ ổn định cho cùng ý định trong giới hạn đã công bố.
- **Lookup/retry theo key:** nếu response thất lạc, dùng cùng key và payload để lấy lại operation cũ hoặc tra cứu bằng submission ID có phân quyền.
- **Unique resource identity:** backend ngăn hai yêu cầu tranh tạo cùng một resource theo quy tắc đặt tên và kiểm soát đồng thời.
- **Không tái tạo idempotency key mỗi lần HTTP retry** cho cùng yêu cầu chưa rõ kết quả.
- **Định nghĩa phạm vi và thời hạn:** key gắn với actor/team/action/payload hash; hết thời hạn không hứa vẫn chống trùng.
- **Không bỏ qua workflow đã chạy:** nếu operation FAILED một phần, tìm trạng thái resource hiện có trước khi đề xuất retry.

### Bảng xử lý trong giao diện

| Tình huống | Điều đã biết | Cách phản hồi |
| --- | --- | --- |
| Submit nhận `202` | Operation đã được ghi nhận | Chuyển đến timeline có operation ID |
| Client timeout, chưa nhận response | Không biết server có nhận hay chưa | "Chưa xác minh được kết quả gửi"; tra cứu/retry idempotent |
| Người dùng click nhiều lần | Có thể cùng một intent | Disable nút trong lúc gửi; backend deduplicate |
| Refresh khi đang gửi | Browser có thể mất response | Khôi phục theo submission ID hoặc tìm recent requests |
| Đổi máy sau khi gửi | Không có local state | Tra `My Requests` hoặc service activity từ backend |
| User cố tình tạo resource thứ hai | Ý định khác | Yêu cầu mới và định danh khác; vẫn kiểm tra policy |
| Yêu cầu cũ FAILED nhưng resource còn tồn tại | Có side effect | Mở operation cũ, xem retry/cleanup; không tạo trùng |

**Nguyên tắc nội dung:** không thông báo "Yêu cầu chưa được gửi" chỉ vì HTTP request timeout. Thông báo chính xác là **"Chưa xác minh được việc gửi"** cho đến khi có bằng chứng từ backend.

## 13. Tiếp tục sau khi workflow chờ người dùng hoặc chờ reviewer

Một operation có thể **tạm dừng có chủ đích**: cần phê duyệt production, xác nhận chi phí hoặc bổ sung thông tin tương thích dữ liệu. Trạng thái như `WAITING_APPROVAL` và `WAITING_INPUT` phải được phân biệt với lỗi hệ thống.

### Luồng chờ thông tin

~~~mermaid
flowchart TD
    Op["Operation đang chạy"] --> Need{"Cần quyết định hoặc dữ liệu?"}
    Need -- "Không" --> Run["Tiếp tục thực thi"]
    Need -- "Cần approval" --> Review["WAITING_APPROVAL"]
    Need -- "Cần user input" --> Input["WAITING_INPUT"]
    Review --> Approved{"Được chấp thuận?"}
    Approved -- "Có" --> Revalidate["Revalidate plan, policy và phiên bản"]
    Approved -- "Không" --> Rejected["REJECTED + lý do"]
    Input --> Supplied["User cung cấp thông tin có version"]
    Supplied --> Revalidate
    Revalidate --> Run
    Revalidate --> Stale["Plan thay đổi: yêu cầu xem lại"]
~~~

### Thông tin cần hiển thị

| Trạng thái | Nên hiển thị | Hành động khả dụng |
| --- | --- | --- |
| `WAITING_APPROVAL` | Đang chờ nhóm/role nào, lý do, PR link, thời điểm yêu cầu | Xem PR, bổ sung giải thích, hủy khi được phép |
| `WAITING_INPUT` | Câu hỏi cần trả lời, field liên quan, thời hạn nếu có | Sửa và gửi bổ sung, không tạo request khác |
| `REJECTED` | Quyết định từ chối, lý do được phép công bố | Điều chỉnh yêu cầu hoặc mở ngoại lệ theo policy |
| `EXPIRED` | Vì sao hết hạn, còn dữ liệu nào dùng lại được | Tạo request mới từ bản nháp hoặc xin review lại |
| `REVALIDATING` | Đang kiểm tra lại thay đổi sau khi chờ | Theo dõi; đọc plan mới nếu có khác biệt |

Không nên "resume" bằng cách tiếp tục áp dụng một plan production đã bị thay đổi mà không kiểm tra lại quota, policy, quyền và source revision. Nếu review áp dụng cho nội dung xác định, khi payload đổi phải đánh giá lại approval theo quy trình.

### Tránh đánh mất ngữ cảnh khi chuyển qua PR

Trang operation nên có liên kết đến PR, reviewer, manifest diff, policy checks và operation kết nối sau merge. Ngược lại, PR nên chứa operation/request ID để developer quay lại portal sau review.

## 14. Tiếp tục sau lỗi một phần: retry, repair, cancel hay tạo mới?

Một thao tác bị gián đoạn có thể do **người dùng mất kết nối** hoặc **workflow thực sự thất bại**. Hai tình huống đòi hỏi hành động khác nhau.

| Hành động | Dùng khi nào | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Resume viewing** | Người dùng quay lại trang sau mất kết nối | Không được tự chạy lại command tạo resource |
| **Resume workflow** | Operation đang `WAITING_INPUT` và user cung cấp đúng dữ liệu | Revalidate và quản lý phiên bản input |
| **Retry step** | Bước thất bại tạm thời, có thể chạy lại idempotent | Không tạo resource/binding trùng |
| **Retry operation/recovery** | Thất bại nhiều bước, cần workflow phục hồi riêng | Liên kết lịch sử và biết side effects cũ |
| **Repair manually** | Cần operator can thiệp sau lỗi không thể tự sửa | Có owner, runbook, audit và trạng thái mới |
| **Cancel** | Công việc còn hủy được và policy cho phép | Hủy không luôn đồng nghĩa rollback/cleanup |
| **Rollback/compensate** | Có kế hoạch phục hồi phù hợp | Không hứa hoàn nguyên dữ liệu không thể đảo ngược |
| **New request** | Người dùng muốn thay đổi ý định hoặc yêu cầu cũ đã kết thúc | Không tái dùng mù quáng tên/key và quyền cũ |

### Ví dụ database lỗi một phần

Workflow tạo database gồm: tạo resource, cấu hình secret reference, service binding và kiểm tra kết nối. Đến bước binding, API IAM lỗi.

~~~text
Operation op-2042: FAILED (PARTIAL EFFECTS)
- provision-database:      SUCCEEDED
- create-secret-reference: SUCCEEDED
- bind-service-identity:   FAILED (temporary dependency error)
- verify-connection:       NOT_STARTED

Resource exists: team-commerce/staging/orders-db
Capability ready: NO
Available next action: Retry binding step (authorized)
Alternative: Open platform support runbook
~~~

Nút **Retry binding** cần biết operation ID, failed step, attempt và trạng thái resource thực tế. Nó không được gọi lại quy trình **create database** từ đầu. Nếu provider response không rõ resource đã được tạo hay chưa, cần đối soát trước khi retry.

### Cách hiển thị lỗi có thể hành động

> **Chưa thể hoàn tất kết nối database.** Database đã được cấp nhưng service binding thất bại ở lần thử thứ hai. Tài nguyên chưa sẵn sàng cho ứng dụng. Bạn có thể yêu cầu thử lại bước binding hoặc mở yêu cầu hỗ trợ. Mã operation: `op-2042`.

Không dùng toast ngắn tự biến mất làm nơi duy nhất chứa lỗi quan trọng.

## 15. Điều phối hành động "Tiếp tục" theo trạng thái và quyền

Đừng tạo một nút **Resume** hoạt động giống nhau với mọi trạng thái. Nền tảng nên có **next-action resolver** xác định hành động theo state, policy, actor và side effects.

| Operation state | Hành động mặc định | Những điều cần kiểm tra |
| --- | --- | --- |
| `RECEIVED` / `VALIDATING` | Xem tiến trình | Không gửi trùng |
| `WAITING_APPROVAL` | Xem review/PR | Ai được duyệt, payload có đổi? |
| `WAITING_INPUT` | Bổ sung thông tin | Ai được sửa, schema/plan còn hợp lệ? |
| `QUEUED` / `RUNNING` | Theo dõi | Có cancel được không, có heartbeat không? |
| `RETRYING` | Xem lần thử và giới hạn | Không tạo thêm attempt thủ công không cần thiết |
| `VERIFYING` | Theo dõi readiness | Không gọi tài nguyên READY quá sớm |
| `FAILED` | Xem lỗi và phục hồi | Retryable? Có resource tồn tại? Ai được retry? |
| `REJECTED` | Sửa/đề nghị mới khi hợp lệ | Lý do và review policy |
| `CANCELLED` | Xem kết quả cleanup | Có side effects còn lại không? |
| `SUCCEEDED` | Mở kết quả và tài liệu | Resource hiện tại còn healthy không? |

**Hành động có thể không tồn tại** nếu user không đủ quyền hoặc quy trình không hỗ trợ. Backend phải xác thực lại mọi action; không dựa vào việc portal ẩn nút.

### Response gợi ý cho next actions

~~~json
{
  "operationId": "op-2042",
  "state": "WAITING_INPUT",
  "stateVersion": 17,
  "nextActions": [
    {
      "type": "PROVIDE_INPUT",
      "label": "Bổ sung thông tin kết nối",
      "actionId": "act-17-input",
      "targetStep": "review-connection",
      "requiredFields": ["approvedServiceRef"]
    },
    {
      "type": "CANCEL",
      "label": "Hủy yêu cầu",
      "actionId": "act-17-cancel"
    }
  ]
}
~~~

Đây chỉ là **ví dụ contract**. Thực tế phải kiểm soát quyền, phiên bản trạng thái và việc thực thi một lần của action. `actionId` hoặc `stateVersion` giúp phát hiện user bấm nút trên trang cache cũ.

## 16. API cho hành động tiếp tục: tránh race condition và replay

Một hành động sau khi workflow tạm dừng cũng có thể bị gửi lặp hoặc cạnh tranh giữa hai người dùng. Cần dùng điều kiện phiên bản, idempotency và audit.

Ví dụ user cung cấp input cho một operation đang `WAITING_INPUT`:

~~~http
POST /v1/operations/op-2042/actions/provide-input
Authorization: Bearer <access-token>
Idempotency-Key: op-2042-provide-input-v17
If-Match: "17"
Content-Type: application/json

{
  "approvedServiceRef": "team-commerce/orders-api",
  "actionId": "act-17-input"
}
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "operationId": "op-2042",
  "state": "VALIDATING",
  "message": "Đã nhận thông tin bổ sung; đang kiểm tra lại."
}
~~~

Nếu trong lúc user chỉnh form, operation đã bị hủy hoặc stateVersion đổi, backend có thể trả `409 Conflict` hoặc `412 Precondition Failed` theo hợp đồng. UI cần nói **"Trạng thái đã thay đổi; tải lại tiến trình trước khi tiếp tục"**, giữ dữ liệu đã nhập nếu có thể.

Không coi `If-Match` là tính năng bảo mật; authorization vẫn phải áp dụng dựa trên actor và resource.

### Hủy và rollback

`Cancel` phải mô tả **tác động thực tế**: operation sẽ ngừng ở điểm có thể hủy, những resource đã tạo có thể còn tồn tại chờ cleanup, một số bước có thể không thể đảo ngược. Với thao tác xóa database hoặc migrate dữ liệu, hủy giữa chừng cần chính sách riêng; đừng hứa quay lại trạng thái ban đầu nếu không có bằng chứng.

## 17. Polling, long polling, SSE và webhook: cơ chế cập nhật tiến độ

Không phải mọi hệ thống cần realtime phức tạp. Chọn cách truyền thông phù hợp số lượng request, yêu cầu trễ và độ tin cậy.

| Cơ chế | Ưu điểm | Hạn chế / điều cần thiết |
| --- | --- | --- |
| **Polling `GET` định kỳ** | Dễ triển khai, dễ phục hồi khi refresh | Tốn request nếu quá thường xuyên; cần backoff/rate limit |
| **Long polling** | Ít request rỗng, client đơn giản hơn stream | Server giữ kết nối; cần timeout và reconnect |
| **Server-Sent Events (SSE)** | Phù hợp push cập nhật một chiều cho portal | Cần auth, reconnect, cursor/replay hoặc snapshot khi mất sự kiện |
| **WebSocket** | Hai chiều, thích hợp tương tác phức tạp | Quản lý kết nối, auth, mở rộng và phục hồi phức tạp hơn |
| **Webhook cho CI/hệ thống ngoài** | Không cần pipeline poll liên tục | Delivery có thể trùng/mất/trễ; cần chữ ký, retry, idempotency |
| **Git/PR status checks** | Thấy tiến độ ngay nơi review | Chưa chắc cập nhật toàn bộ workflow; phải liên kết tới status chung |

### Quy tắc chọn mặc định

Với MVP IDP, **polling có backoff và một status endpoint bền vững** thường đủ để bắt đầu. Khi nhu cầu trải nghiệm và quy mô tăng, bổ sung SSE/webhook, nhưng **không bỏ nguồn snapshot để phục hồi**.

### Reconnect sau khi mất kết nối

1. Client giữ operation ID và sequence/cursor cuối cùng đã xử lý nếu có.
2. Khi mạng trở lại, xác thực lại phiên nếu cần.
3. Đọc snapshot hiện tại từ status API.
4. Đọc các event mới hơn cursor nếu API hỗ trợ.
5. Bỏ event trùng/cũ và render lại timeline theo thứ tự logic.
6. Nếu cursor hết hạn, tải lại lịch sử theo cách phân trang khả dụng.
7. Không chạy lại thao tác tạo tài nguyên chỉ vì kết nối cập nhật bị đứt.

**Quan trọng:** push notification là cách tối ưu độ trễ hiển thị; nó không thay thế nguồn lịch sử bền vững.

## 18. Webhook và event: thiết kế cho ít nhất một lần giao, không suy đoán exactly-once

Khi CI cần biết resource đã READY để chạy migration hoặc smoke test, nền tảng có thể gửi event hoàn tất:

~~~json
{
  "eventId": "evt-ready-2042",
  "eventType": "platform.operation.completed",
  "operationId": "op-2042",
  "operationType": "managed-database.provision",
  "state": "SUCCEEDED",
  "resourceId": "team-commerce/staging/orders-db",
  "resourceReadiness": "READY",
  "occurredAt": "2026-12-01T07:08:00Z",
  "sequence": 23
}
~~~

Consumer nhận event cần:

- Xác minh danh tính/chữ ký và quyền của sender.
- Deduplicate theo `eventId` hoặc khóa ổn định theo loại sự kiện.
- Đọc lại trạng thái khi event có thể cũ hoặc đến sai thứ tự.
- Chỉ chạy bước phụ thuộc khi đáp ứng **completion/readiness contract**.
- Có retry/backoff, dead-letter hoặc đường điều tra giao event lỗi.
- Không tin rằng webhook sẽ luôn được gửi chính xác một lần; cần hỗ trợ at-least-once/đối soát.
- Không chuyển secret hay dữ liệu nhạy cảm không cần thiết vào payload.

Nếu consumer bỏ lỡ webhook, nó vẫn có thể truy vấn operation ID hoặc tìm theo correlation/request ID trong phạm vi được phép.

## 19. Service catalog và "My Requests" là điểm quay về cho người dùng

Người dùng có thể quên operation ID. Nên có **hai lối tìm lại** bổ sung cho deep link.

### Từ Service Catalog

Trang service có mục **Activity / Changes** lọc được theo:

- Môi trường: dev, staging, production, preview.
- Loại công việc: create service, provision resource, deploy, grant access, decommission.
- Trạng thái: đang chạy, chờ approval, cần input, thất bại, hoàn tất.
- Thời gian: gần đây, theo khoảng ngày hoặc commit/PR.
- Actor và team khi người dùng có quyền xem.
- Tài nguyên liên quan, operation ID, PR ID và kết quả.

### Từ My Requests

Trang cá nhân nên ưu tiên ba nhóm kết quả: **cần hành động của tôi**, **đang chờ hệ thống/người khác** và **đã hoàn tất/cần xem lại**. Với doanh nghiệp có nhiều service, chức năng này giúp tìm lại request sau khi đổi máy mà không phụ thuộc lịch sử trình duyệt.

Một hàng tóm tắt có thể hiển thị:

| Yêu cầu | Trạng thái | Cập nhật cuối | Điều cần làm |
| --- | --- | --- | --- |
| Tạo DB cho `orders-api` / staging | `RUNNING` | 14:07 | Theo dõi |
| Tăng memory `payments-api` / production | `WAITING_APPROVAL` | 13:20 | Mở PR #42 |
| Tạo preview PR #184 | `FAILED` | 11:05 | Xem lỗi image pull |
| Thu hồi preview PR #172 | `SUCCEEDED` | Hôm qua | Xem lịch sử cleanup |

Các mốc và tên trong bảng là dữ liệu minh họa. Cột "Điều cần làm" phải từ **next-action policy**, không tự suy đoán chỉ từ nhãn trạng thái.

## 20. Handoff giữa portal, CLI, API và Git không được làm mất hành trình

Developer có thể bắt đầu trên portal, kiểm tra tiến độ bằng terminal, xử lý PR bằng Git và nhận thông báo từ CI. Mỗi điểm chạm cần dùng **định danh và ngôn ngữ trạng thái nhất quán**.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal
    participant API as Platform API
    participant CLI
    participant Git as PR / GitOps
    Dev->>Portal: Request change for production
    Portal->>API: Submit intent
    API-->>Portal: op-3401, review required
    Portal-->>Dev: Deep link + PR reference
    Dev->>Git: Review PR and provide comment
    Git->>API: Approval event
    Dev->>CLI: idp operations get op-3401
    CLI->>API: Read operation and events
    API-->>CLI: RECONCILING / current step
    CLI-->>Dev: Same IDs and next action
~~~

### Thông tin handoff chuẩn

- `serviceId` / `resourceId` và environment.
- `requestId`, `operationId`, `correlationId`.
- PR URL, commit SHA và desired/applied revision khi có.
- Operation type, state hiện tại, next actions và updatedAt.
- Link trở về portal/status API, runbook, dashboard theo quyền.
- Không có token/credential trong URL hoặc lệnh được sao chép.

### CLI sử dụng được sau khi portal đóng

~~~bash
# Cú pháp minh họa, không phải CLI có thật
idp operations list --service team-commerce/orders-api --status active
idp operations get op-2042 --output json
idp operations history op-2042 --limit 50
idp operations wait op-2042 --until terminal --timeout 15m
~~~

Lệnh `wait` hết thời gian chờ **không hủy workflow**. CLI phải trả operation ID, trạng thái quan sát cuối và hướng kiểm tra lại. Exit code của lệnh `request` có thể báo đã submit thành công trong khi resource chưa READY; tài liệu phải phân biệt nghĩa này.

## 21. GitOps: lịch sử PR chưa thay được lịch sử rollout

Với cấu hình khai báo qua Git, có ít nhất bốn mốc:

1. **PR_CREATED:** yêu cầu thay đổi đã xuất hiện để review.
2. **PR_MERGED:** desired state được chấp thuận ở commit mới.
3. **RECONCILED/APPLIED:** controller đã áp dụng revision hoặc đang đồng bộ.
4. **READY/HEALTHY:** deployment/resource đạt tiêu chí thực tế.

Một operation "tạo PR" có thể `SUCCEEDED` sau bước 1, nhưng hành trình triển khai còn kéo dài. Timeline của người dùng phải **liên kết các operation**, nêu rõ completion contract và thời điểm rollout.

### Ví dụ chuyện gì xảy ra khi gián đoạn

PR được approve và merge lúc 10:00, GitOps controller mất kết nối lúc 10:01. Developer quay lại lúc 10:10 và thấy PR đã merge. Nếu portal chỉ đọc PR state, nó sẽ báo hoàn tất sai. Thay vào đó:

> **PR đã merge, đang chờ đồng bộ hạ tầng.** Desired revision: `abc123`; observed revision: `older456` (cập nhật lần cuối 10:01). Workload chưa được xác nhận READY. Xem operation `op-3401` để theo dõi reconciliation.

Khi controller kết nối lại, nó reconcile và gửi event; portal/CLI hiển thị revision, health và kết quả mới. Nếu rollout thất bại, trạng thái phải liên kết tới log, runbook và rollback/revert phù hợp.

## 22. Trạng thái khó xác định: UNKNOWN, STALE và nghi ngờ treo

Giao diện tiến độ cần tránh hai sai lầm: **cho rằng không có cập nhật nghĩa là lỗi** và **cho rằng không có lỗi nghĩa là vẫn khỏe**.

### Một số trường hợp cần phân biệt

| Tình huống | Ý nghĩa | Hành vi UI |
| --- | --- | --- |
| Worker đang chạy, có heartbeat | Có bằng chứng tiến trình đang hoạt động | Hiển thị bước hiện tại và lần cập nhật |
| Step lâu nhưng chưa quá timeout | Chưa có kết luận cuối | Hiện elapsed time, SLO tham khảo nếu có |
| Worker mất heartbeat | Chưa chắc workflow thất bại | Hiển thị "đang kiểm tra trạng thái", trigger reconciliation/escalation theo policy |
| Status API không truy cập được | UI không biết trạng thái mới | Hiển thị snapshot cuối với nhãn `STALE`, thời điểm và thử lại |
| Provider trả timeout | Không chắc resource đã được tạo | Đánh dấu cần đối soát; không retry tạo mù quáng |
| Event stream bị đứt | Có thể mất event trung gian | Tải snapshot, phát hiện event bị lỡ từ cursor |
| Catalog chưa cập nhật | Resource có thể đã READY ở runtime | Giải thích nguồn/trễ đồng bộ, link theo quyền |

**Không tự động chuyển operation thành FAILED từ client chỉ vì mất kết nối.** Trạng thái terminal phải được quyết định bởi workflow/controller theo quy tắc công bố, có đối soát trạng thái thực.

### Ví dụ hiển thị

> **Chưa xác minh được tiến trình mới nhất.** Lần cập nhật thành công: 14:07, trạng thái khi đó: `RUNNING`. Việc cấp tài nguyên có thể vẫn tiếp tục ở nền tảng. Hãy thử tải lại trạng thái; nếu vượt ngưỡng vận hành, mở hỗ trợ cùng mã `op-2042`.

Không chỉ đưa nút "Tạo lại" khi trạng thái chưa rõ, vì có thể phát sinh tài nguyên trùng.

## 23. Retention và khả năng xem lại lịch sử

Lịch sử cần tồn tại đủ lâu để user quay lại sau một ngày hoặc để đội platform điều tra sự cố, nhưng không nên giữ mọi log và dữ liệu nhạy cảm vô thời hạn.

### Các quyết định cần công bố

- **Operation history retention:** thời hạn giữ events, errors, steps và kết quả.
- **Audit retention:** chính sách riêng theo pháp lý/nội bộ, có thể dài hơn UI history.
- **Diagnostic log retention:** giới hạn chi tiết, khả năng tìm theo correlation ID.
- **Cursor/event replay retention:** lưu event được hỗ trợ trong bao lâu cho SSE/webhook reconnect.
- **Archived/deleted operation:** UI xử lý thế nào khi lịch sử đã được lưu trữ hoặc hết hạn.
- **Resource lifecycle:** resource có thể vẫn tồn tại sau khi operation history được lưu trữ.
- **Personal data minimization:** chỉ lưu actor và thông tin cần thiết, tránh payload chứa secret.
- **Access control:** người đổi team/quyền chỉ xem phần history được chính sách hiện hành cho phép.

Đừng cam kết "lúc nào cũng xem lại được" nếu hệ thống chỉ giữ lịch sử 30 ngày. Nên ghi rõ thời hạn hoặc đường audit/support khi dữ liệu cũ được lưu trữ.

### Bất biến hữu ích cho lịch sử

- Mỗi state transition quan trọng có event.
- Không sửa lại event cũ để "làm đẹp" timeline; nếu có chỉnh sửa vận hành, ghi event correction với provenance.
- Các event phản ánh **điều đã xảy ra**, không tự dự đoán.
- Request và operation ID giữ nguyên trong thời gian lưu trữ; việc đổi tên service không cắt đứt đường liên kết.
- Thông tin bị ẩn do quyền phải được xử lý rõ, không lộ qua preview hoặc error.
- Thời gian theo chuẩn máy đọc được (ví dụ ISO 8601), UI hiển thị múi giờ người dùng.

## 24. Bảo mật và quyền hành động trên trạng thái, lịch sử và recovery

Một operation ID là định danh, **không phải giấy phép truy cập**. Người biết ID không đương nhiên được xem timeline, log hoặc bấm retry.

Nên phân biệt:

| Quyền | Nội dung |
| --- | --- |
| **View own operation** | Đọc trạng thái yêu cầu của bản thân với dữ liệu phù hợp |
| **View service activity** | Xem lịch sử team/service trong phạm vi được cấp |
| **View diagnostics** | Xem log/trace/provider error ở mức operator |
| **Approve/reject** | Ra quyết định review theo policy |
| **Provide input** | Sửa field khi operation đang chờ và còn hợp lệ |
| **Retry/repair** | Chạy lại bước hoặc workflow phục hồi đã được định nghĩa |
| **Cancel/rollback** | Dừng hoặc hoàn nguyên theo quy tắc và tác động |
| **Export audit** | Xem/báo cáo lịch sử đầy đủ theo quyền kiểm toán |

Phân quyền tại backend cho cả status `GET` và action `POST`. Tránh:

- Để ID tuần tự dễ dò với endpoint không kiểm tra quyền.
- Gửi bearer token hoặc secret trong deep link, PR comment hay notification.
- Đưa stack trace có credential vào user-facing history.
- Cho phép user thường đọc log chứa topology, network ID hoặc thông tin riêng của team khác.
- Coi quyền của người gửi tại thời điểm cũ là quyền truy cập vĩnh viễn dù họ đã bị thu hồi.
- Tự chạy retry/cancel qua `GET`; action có side effects phải là API có kiểm soát và audit.

Với hoạt động CI, dùng workload identity phù hợp và token ngắn hạn. Khi webhook push trạng thái sang hệ thống ngoài, kiểm tra nơi nhận có quyền với dữ liệu được gửi.

## 25. Khả năng phát hiện và hỗ trợ: không bỏ mặc khi tự phục vụ hết khả năng

Ngay cả khi UI tốt, có những lỗi không thể người dùng tự sửa: provider outage, resource bị khóa, sai lệch hạ tầng phức tạp hoặc cần khôi phục dữ liệu.

### Giao diện escalation nên có

- **Mô tả dễ hiểu:** "Bước cấp quyền network thất bại; platform cần kiểm tra".
- **Operation ID và service ID:** thông tin tra cứu đủ để hỗ trợ.
- **Timeline và failed step:** không bắt người dùng thuật lại từng click.
- **Correlation ID:** phục vụ tìm trace/log trong hệ thống operator.
- **Người/nhóm chịu trách nhiệm:** platform support/on-call/capability owner theo catalogue.
- **Mức độ ảnh hưởng:** production hay dev, resource có tồn tại một phần không.
- **Hành động an toàn:** mở ticket kèm context, xem runbook, retry khi được phép.
- **Trạng thái hỗ trợ:** nếu có ticket/incident, liên kết lại tới operation.

Các liên kết và contact phải được cấu hình từ hệ thống thật; không tạo địa chỉ email hay kênh hỗ trợ không tồn tại.

### Thông điệp bàn giao thích hợp

> Bước `configure-service-binding` thất bại sau những lần thử tự động được phép. Database đã được tạo nhưng ứng dụng chưa sử dụng được. Nhóm platform cần kiểm tra. Khi mở yêu cầu hỗ trợ, mã `op-2042` và `trace-example-2042` sẽ giúp xác định lịch sử; bạn không cần tạo lại database.

## 26. Đo trải nghiệm tiếp tục công việc bằng hành trình đầu cuối

Đếm số lượt mở trang trạng thái hoặc số event phát ra **không đủ** để biết developer có vượt qua gián đoạn hay không.

| Chỉ số | Định nghĩa gợi ý | Câu hỏi được trả lời |
| --- | --- | --- |
| **Resume success rate** | Tỷ lệ người dùng quay lại và tiếp tục đúng operation sau gián đoạn | Deep link/activity/history có hiệu quả? |
| **Time to recover context** | Thời gian từ mở lại tới khi user biết trạng thái và next action | Trang trạng thái có rõ ràng? |
| **Operation completion rate** | Tỷ lệ workflow đạt completion contract | Golden path có đáng tin? |
| **Time to usable capability** | Từ request tới resource/operation đạt READY theo hợp đồng | Self-service có đem lại kết quả? |
| **Time in waiting states** | Thời gian ở approval/input/queue | Người dùng đang chờ ai, ở đâu? |
| **Status freshness lag** | Chênh lệch event source và UI/API snapshot | Tiến trình có được cập nhật kịp? |
| **Duplicate request rate** | Tỷ lệ request trùng do refresh/retry mạng | Idempotency và UX submit có tốt? |
| **Recovery success rate** | Tỷ lệ FAILED/PARTIAL được repair đúng mà không tạo trùng | Đường retry/cleanup có an toàn? |
| **Manual escalation rate** | Tỷ lệ phải nhờ platform team, theo error code | Thiếu tự phục vụ ở bước nào? |
| **Abandoned waiting rate** | Yêu cầu chờ input/approval đến hết hạn hoặc bị bỏ | Thông báo và next action có dễ tìm? |
| **History lookup success** | Tỷ lệ tìm thấy operation cũ từ service/My Requests | Khả năng khám phá có đủ? |
| **Developer satisfaction** | Khảo sát sau hành trình và phỏng vấn tình huống lỗi | Người dùng có tin trạng thái không? |

**Phân tích theo capability, môi trường, workflow version và kênh** để không đánh đồng yêu cầu tạo preview dev với thay đổi database production. Một operation kéo dài vì approval không nên được "sửa" bằng tăng tài nguyên worker; cần cải thiện nơi review nếu đó là nguyên nhân.

### Event phục vụ telemetry (minh họa)

~~~json
{
  "event": "platform.operation.view_resumed",
  "operationId": "op-2042",
  "serviceId": "team-commerce/orders-api",
  "entryChannel": "portal",
  "previousChannel": "cli",
  "lastKnownState": "RUNNING",
  "currentState": "VERIFYING",
  "interruptionType": "session-ended",
  "hasNextAction": false
}
~~~

Không lưu payload nhạy cảm, token hay dữ liệu người dùng không cần thiết. Với event có thể lặp, deduplicate hoặc định nghĩa sample window để metric không bị phóng đại.

## 27. Ma trận nghiệm thu cho trạng thái, lịch sử và resume

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Submit thành công, API trả `202` | Có operation ID và link; UI ghi "đã nhận", không báo resource READY |
| Đóng tab khi workflow đang chạy | Backend vẫn tiếp tục; mở lại từ deep link đúng operation |
| Session hết hạn | Yêu cầu đăng nhập rồi điều hướng lại; trạng thái không mất |
| Quên operation ID | Tìm lại từ service catalog/My Requests trong phạm vi quyền |
| API response mất sau submit | Tra cứu/retry bằng key mà không tạo resource trùng |
| Người dùng bấm Submit nhiều lần | Backend idempotent và trả cùng operation trong phạm vi hợp đồng |
| Workflow có approval | Timeline nêu nhóm chờ, PR link và next action |
| Workflow chờ thêm input | Thông điệp rõ field cần bổ sung, form giữ ngữ cảnh |
| User sửa input trong lúc operation đổi state | Conflict/version được báo, không ghi đè trạng thái mới |
| Worker crash giữa bước cấp phát | Operation history bền vững; retry đối soát resource |
| Step thất bại một phần | Hiển thị phần đã tạo, mã lỗi, đường repair/cleanup |
| Event push đến sai thứ tự | UI bỏ event cũ; snapshot không đi lùi |
| SSE/webhook bị gián đoạn | Reconnect qua cursor/snapshot, không mất tiến trình |
| Trạng thái chưa cập nhật | Có timestamp, source và thông điệp `STALE`/`UNKNOWN` |
| PR merged nhưng GitOps chưa áp dụng | Timeline tách PR merge, reconcile, rollout và READY |
| Resource health suy giảm sau khi tạo | Operation tạo vẫn SUCCEEDED; resource health cập nhật |
| User không có quyền đọc operation | API và portal lọc/không tiết lộ metadata nhạy cảm |
| Retry action thực hiện hai lần | Idempotency/version ngăn hai recovery workflow xung đột |
| Cancel khi resource đã tạo | Công bố side effects còn lại, không hứa cleanup đã xong khi chưa verify |
| Lịch sử quá thời hạn retention | Thông báo lưu trữ/hết hạn và đường audit theo quyền |

### Một số tiêu chí Given–When–Then

**Given** developer đã nhận `op-2042`, **when** họ đóng trình duyệt trong lúc provisioning, **then** workflow tiếp tục; khi quay lại từ Service Catalog, trạng thái mới nhất và lịch sử có thể truy vấn được.

**Given** mạng timeout sau submit, **when** user gửi lại cùng idempotency key và payload còn hiệu lực, **then** backend trả về operation đã có hoặc xử lý request đúng một lần, không cấp thêm database.

**Given** operation đang `WAITING_INPUT`, **when** user bổ sung thông tin đã được yêu cầu với phiên bản state hợp lệ, **then** workflow kiểm tra lại và tiếp tục; lịch sử ghi actor, timestamp và field được cập nhật phù hợp quyền.

**Given** database đã tạo nhưng service binding lỗi, **when** user quay lại sau một ngày, **then** timeline vẫn cho biết resource đã tồn tại, failed step và hành động repair; nút retry không tạo database mới.

**Given** event `VERIFYING` mới đến trước event `RUNNING` cũ, **when** portal xử lý, **then** snapshot hiện tại không bị làm lùi sang `RUNNING`.

**Given** người dùng bị thu hồi quyền trên service, **when** họ mở deep link cũ, **then** backend áp dụng quyền hiện tại và không lộ diagnostics không được phép.

## 28. Bài tập tình huống: preview environment bị gián đoạn giữa lúc tạo

**Bối cảnh:** developer yêu cầu preview environment cho pull request `#184` của `orders-api` với TTL 24 giờ.

Lịch sử backend thực tế:

~~~text
10:00  POST request accepted; operation op-3105 created
10:01  Namespace created
10:02  GitOps manifest committed
10:03  Reconciler started
10:04  Developer closed browser
10:05  Image pull failed, retry scheduled
10:08  Retry succeeded, pods created
10:09  Readiness checks passed
10:10  Preview endpoint available; READY
10:12  Developer signed in from another device
~~~

Portal phiên bản cũ không lưu operation link, chỉ hiển thị spinner trong tab. Tại 10:12, developer tưởng yêu cầu đã bị mất, tạo lại môi trường thứ hai.

### Thiết kế mới

1. Ngay 10:00, portal hiển thị mã `op-3105` và deep link, thêm operation vào Activity của `orders-api`.
2. Backend lưu event theo sequence cho từng bước, gồm lần image pull retry và kết quả.
3. Khi developer đóng tab, workflow không bị hủy.
4. Tại 10:12, user vào My Requests hoặc Service Activity; hệ thống đọc snapshot và lịch sử từ backend.
5. UI hiển thị `SUCCEEDED` cùng preview `READY`, URL, commit/PR, TTL và thời điểm hết hạn.
6. Nếu developer bấm Submit lại cùng intent vì không chắc kết quả, idempotency/deduplication trả về operation cũ trong phạm vi hợp đồng.
7. Khi TTL hết, một operation cleanup riêng được theo dõi đến khi resource thực sự được thu hồi.

### Câu hỏi tự đánh giá

1. Những event nào phải nằm trong lịch sử của operation?
2. Nếu image pull thất bại ba lần rồi phục hồi, timeline nên trình bày như thế nào để không tạo cảm giác operation đã FAILED terminal?
3. Khi user mở lại sau 12 phút, hệ thống cần dữ liệu nào để phục hồi ngữ cảnh?
4. Nếu push event `RUNNING` đến sau `READY`, client phải xử lý thế nào?
5. Nếu user không còn quyền trên repository, có được mở operation cũ không? Vì sao?
6. Nếu TTL cleanup thất bại, resource và operation tạo ban đầu nên hiển thị trạng thái gì?
7. Khi nào nút **Retry** hợp lý? Khi nào chỉ nên có **Xem kết quả**?

Một thiết kế đạt yêu cầu sẽ chứng minh **không cần giữ kết nối trình duyệt liên tục** mà vẫn theo dõi và tiếp tục công việc an toàn.

## 29. Lộ trình triển khai thực tế cho nhóm platform

Khi chưa có hệ thống quản lý operation thống nhất, nên bắt đầu bằng **một hành trình hoàn chỉnh** thay vì xây dashboard timeline đẹp cho nhiều workflow rời rạc.

1. **Chọn capability có giá trị cao:** tạo service chuẩn, cấp database hoặc preview environment.
2. **Định nghĩa completion contract:** đâu là `SUCCEEDED` của operation và `READY` của resource; tách approval/GitOps/deployment.
3. **Chuẩn hóa ID và state machine:** request ID, operation ID, resource ID, step IDs và terminal states.
4. **Lưu workflow state bền vững:** hỗ trợ restart, crash, retry và truy vấn history, không phụ thuộc tab đang mở.
5. **Xây status API + event API:** snapshot, timeline, pagination, authorization, timestamps, version và errors.
6. **Tạo deep link và Activity:** tra cứu từ service catalog, My Requests và operation ID.
7. **Bổ sung next-action resolver:** trạng thái chờ, cần input, retry, cancel, support theo quyền và side effects.
8. **Triển khai idempotency/reconciliation:** chống gửi trùng, đối soát provider sau timeout và retry bước an toàn.
9. **Thêm push/webhook khi cần:** giữ snapshot API làm nền phục hồi, xử lý event đến trễ/trùng.
10. **Kiểm thử các gián đoạn thật:** refresh tab, logout, mất mạng sau submit, worker crash, PR merge trước rollout, provider timeout.
11. **Quan sát và cải tiến:** theo dõi khả năng quay lại, tìm lịch sử, phục hồi lỗi, time to usable resource và tickets.

**Ownership cần rõ:** Product owner của IDP chịu trách nhiệm trải nghiệm đầu cuối; capability owner định nghĩa completion/readiness; workflow/platform team sở hữu state transitions và history; security sở hữu quyền và audit; operator cung cấp runbook/health/incident status. Khi trách nhiệm tách nhiều nhóm, phải có một người/nhóm duy trì hợp đồng trạng thái chung.

## 30. Checklist công bố trạng thái và khả năng tiếp tục

- [ ] Mọi yêu cầu bất đồng bộ được ghi nhận có request/operation ID ổn định và deep link.
- [ ] Portal, CLI, API và Git phân biệt tiếp nhận, xử lý, chờ phê duyệt và kết quả cuối.
- [ ] Operation state khác resource lifecycle, readiness và runtime health.
- [ ] Mỗi workflow công bố state machine, step labels và tiêu chí hoàn thành.
- [ ] Trạng thái hiện tại có timestamp/source; dữ liệu cũ được đánh dấu khi quan trọng.
- [ ] Timeline có lịch sử sự kiện, attempts, bước lỗi, ai chịu trách nhiệm và liên kết liên quan.
- [ ] Lịch sử bền vững sau refresh, logout, đổi thiết bị và controller restart.
- [ ] Có My Requests và Service Activity để tìm lại operation khi không nhớ ID.
- [ ] Có thể reconnect sau mất stream bằng snapshot/cursor mà không gửi lại side effect.
- [ ] Submit và retry an toàn bằng idempotency; backend chống tạo trùng khi response thất lạc.
- [ ] Next actions phù hợp `WAITING_APPROVAL`, `WAITING_INPUT`, `FAILED`, `CANCELLED` và quyền hiện tại.
- [ ] Retry step, retry operation, resume viewing và new request được phân biệt về ngữ nghĩa.
- [ ] Thất bại một phần hiển thị resource tồn tại, trạng thái phục hồi và hướng cleanup.
- [ ] Hủy không bị hiểu nhầm là rollback/cleanup đã hoàn tất.
- [ ] PR merge, reconcile, rollout và READY được liên kết rõ và báo kết quả độc lập.
- [ ] Event trùng/sai thứ tự không làm timeline đi lùi hoặc chạy lại action.
- [ ] Status, events, logs, next-action endpoints và webhook đều có phân quyền phù hợp.
- [ ] Không lộ secret, credential hoặc chi tiết nhạy cảm trong timeline và notification.
- [ ] Có retention policy, log/audit linkage và cách xử lý lịch sử quá hạn.
- [ ] Có kiểm thử gián đoạn mạng, hết phiên, provider timeout, worker crash và user đổi quyền.
- [ ] Có chỉ số đo resume success, time to recover context, time to READY và support escalation.

## 31. Kết luận

Một IDP có trải nghiệm tự phục vụ đáng tin cậy **không đặt tiến trình vào tuổi thọ của một tab trình duyệt**. Nền tảng cần giữ được yêu cầu và trạng thái thực thi, công bố lịch sử những điều đã xảy ra, chỉ ra ai hoặc hệ thống nào đang chờ và luôn đưa ra bước tiếp theo phù hợp.

Khi **trạng thái tiến độ, lịch sử và hành động tiếp tục** dùng chung một hợp đồng qua service catalog, portal, CLI, API và Git, developer có thể mất mạng, đóng máy, chuyển công cụ hoặc gặp lỗi từng phần mà vẫn tìm lại đúng việc và hoàn thành an toàn. Đó là năng lực cốt lõi để Internal Developer Platform thực sự hoạt động như **một sản phẩm nội bộ**, giảm phụ thuộc hỗ trợ thủ công và cải thiện thời gian từ yêu cầu đến kết quả sử dụng được.
