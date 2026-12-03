# Observability hỗ trợ security thế nào

> **Chương:** Observability  
> **Chủ đề:** Observability hỗ trợ security thế nào  
> **Ngữ cảnh:** Security Design — Secure Design Principles. Thiết kế hệ thống an toàn với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **observability (khả năng quan sát)** giúp phát hiện, điều tra và kiểm chứng các cơ chế bảo mật ngay từ giai đoạn thiết kế.
2. Phân biệt **logs, metrics, traces, security events và audit records** theo mục đích, độ chi tiết, độ tin cậy và chính sách lưu giữ.
3. Chọn tín hiệu có ý nghĩa tại các ranh giới tin cậy như xác thực, phân quyền, API, hàng đợi, cơ sở dữ liệu, dịch vụ nền và hệ thống lưu trữ.
4. Thiết kế ngữ cảnh định danh và mã tương quan xuyên service mà không tin dữ liệu do client tự khai báo.
5. Dùng telemetry để phát hiện sớm hành vi tấn công, sai lệch chính sách, quyền truy cập bất thường và dấu hiệu thiếu hụt giám sát.
6. Bảo vệ chính pipeline observability trước lộ bí mật, log injection, spoofing, sửa/xóa log, làm ngập và đứt luồng sự kiện.
7. Đề xuất telemetry contract, chỉ số chất lượng, cảnh báo, kiểm thử lỗi và checklist review kiến trúc phù hợp mức rủi ro.

## 1. Tại sao hệ thống an toàn cần có khả năng quan sát?

Một hệ thống có thể áp dụng xác thực, phân quyền và mã hóa đúng thiết kế nhưng vẫn khó đảm bảo an toàn trong thực tế nếu không thấy **lúc nào biện pháp kiểm soát hoạt động, lúc nào nó bị bỏ qua và hậu quả thực tế là gì**.

Hãy xét một ứng dụng SaaS phục vụ nhiều tổ chức. API cho phép người có quyền tải báo cáo; worker chạy nền tạo file; một thay đổi chính sách vừa được triển khai. Sau đó có hàng nghìn yêu cầu xuất dữ liệu trong vài phút. Nếu hệ thống chỉ thấy CPU tăng hoặc API trả HTTP 200, đội vận hành chưa biết:

- Các yêu cầu đến từ chủ thể, tenant và phạm vi quyền nào?
- Tỷ lệ từ chối phân quyền có tăng hay đã giảm bất thường?
- Một tài khoản có truy cập nhiều đối tượng ngoài thói quen trước đây không?
- Worker tạo file thành công hay người dùng thực sự tải file ra ngoài?
- Tốc độ phát sinh sự kiện bảo mật tăng vì lưu lượng hợp lệ, lạm dụng tài khoản hay collector bị lỗi?
- Sau khi cập nhật chính sách, mọi đường thực thi đã áp dụng quy tắc mới chưa?

**Observability** là khả năng hiểu trạng thái và hành vi bên trong hệ thống dựa trên những tín hiệu được hệ thống phát ra. Khi dùng trong bảo mật, observability giúp:

- **Detect:** nhận thấy hành vi bất thường, tấn công, vi phạm chính sách và lỗi trong cơ chế bảo vệ.
- **Investigate:** nối các bước xuyên nhiều service để tái dựng nguyên nhân và phạm vi ảnh hưởng.
- **Validate:** xác minh kiểm soát bảo mật hoạt động đúng sau thay đổi, rollout, sự cố và phục hồi.
- **Respond:** cung cấp dữ liệu đủ nhanh để cô lập, giảm tác động và đánh giá hiệu quả xử lý.
- **Improve:** nhận diện điểm mù giám sát, quyền quá rộng, đường tắt hoặc bề mặt tấn công mới trong thiết kế.

Điểm mấu chốt: **có dữ liệu quan sát không đồng nghĩa hệ thống đã an toàn**. Observability cung cấp bằng chứng và phản hồi. Authentication, authorization, network controls, encryption và các biện pháp phòng vệ vẫn phải thực thi độc lập.

## 2. Phân biệt các tín hiệu cơ bản

### 2.1. Logs, metrics và traces

| Tín hiệu | Nội dung tiêu biểu | Câu hỏi bảo mật có thể hỗ trợ | Giới hạn cần nhớ |
|---|---|---|---|
| **Logs** | Bản ghi sự kiện có timestamp, actor, action, outcome, lý do. | Ai thử truy cập? Vì sao bị từ chối? Service nào phát hiện lỗi? | Có thể sai, thiếu, bị giả hoặc lộ dữ liệu; không mặc định là bằng chứng bất biến. |
| **Metrics** | Giá trị số tổng hợp theo thời gian: counter, gauge, histogram. | Tỷ lệ đăng nhập thất bại có tăng? Có tenant gặp nhiều lỗi phân quyền? | Thường không chứa đầy đủ ngữ cảnh từng hành động; labels cần ít giá trị khác nhau. |
| **Traces** | Chuỗi span đại diện cho các bước của request/job xuyên service. | Một request đã qua gateway, policy engine, queue, worker nào? | Trace thường được lấy mẫu; trace ID không xác nhận danh tính hay tính hợp lệ. |
| **Security events** | Sự kiện có ngữ nghĩa bảo mật như access.denied, credential.changed. | Có thay đổi quyền, dùng đặc quyền, truy cập bất thường? | Phải định nghĩa schema, điểm phát và chính sách độ bền rõ ràng. |
| **Audit records** | Bản ghi được quản lý để truy cứu quyết định và hành động quan trọng. | Ai thực hiện thao tác nhạy cảm, theo quyền nào, kết quả gì? | Đòi hỏi bảo đảm độ đầy đủ, bảo vệ bằng chứng và lưu giữ riêng; khác log debug. |

Các loại này **bổ trợ nhưng không thay thế nhau**. Ví dụ, metric cho biết tỷ lệ authorization denied tăng 15 lần, log cho biết các resource type liên quan, trace cho biết policy engine chậm do dependency, còn audit record cho phép tái dựng hành động thay đổi quyền đã commit.

### 2.2. Ví dụ một luồng và các tín hiệu

Khi U42 yêu cầu tải tài liệu D7:

1. API xác thực phiên, kiểm tra quyền đọc D7 trong tenant T9.
2. Hệ thống tăng counter cho phép/từ chối theo route, decision và resource type.
3. Trace tạo các span gateway → API → policy service → storage.
4. Structured log ghi lý do lỗi kỹ thuật nếu có, liên kết request_id và trace_id.
5. Nếu thao tác là xuất tài liệu nhạy cảm, hệ thống phát security/audit event có actor đáng tin, tài nguyên, kết quả và operation_id.

Có thể kiểm tra request chạy nhanh bằng trace mà vẫn chưa chứng minh người dùng có quyền. Có thể thấy metric tăng mà không chỉ ra một request cụ thể. Thiết kế phù hợp là chọn **từng tín hiệu cho từng câu hỏi bảo mật**, không gửi tất cả vào một loại log.

## 3. Observability liên hệ với nguyên tắc secure design

Trong module thiết kế an toàn, observability hỗ trợ các nguyên tắc theo cách có thể kiểm chứng:

| Nguyên tắc | Vai trò observability | Câu hỏi kiểm chứng |
|---|---|---|
| **Least privilege** | Ghi các lần dùng quyền quản trị, escalation, service account, quyền ít dùng. | Có tài khoản nào dùng quyền vượt nhu cầu nghiệp vụ? |
| **Secure by default** | Theo dõi trạng thái cấu hình, policy mặc định, yêu cầu bị từ chối. | Bản triển khai mới có mở tính năng hoặc quyền ngoài dự kiến? |
| **Defense in depth** | Liên kết tín hiệu từ identity, gateway, ứng dụng, dữ liệu và hạ tầng. | Một lớp phòng vệ bị vượt qua thì lớp khác có phát hiện được không? |
| **Fail secure** | Đo lỗi xác thực/phân quyền và cách hệ thống xử lý khi dependency không khả dụng. | Policy engine timeout thì yêu cầu bị từ chối hay được cho qua? |
| **Complete mediation** | Kiểm tra coverage của các đường API, batch, worker và admin tools. | Có đường thao tác nào không gọi điểm kiểm soát quyền? |
| **Trust boundary** | Ghi dấu nơi danh tính được xác minh, quyền được quyết định, dữ liệu rời hệ thống. | Sau mỗi ranh giới, thông tin nào được tin và dựa trên cơ chế gì? |
| **Reduce attack surface** | Nhận diện endpoint, tính năng hoặc đường admin ít dùng nhưng có truy cập bất thường. | Có thể đóng hoặc giới hạn các điểm tiếp xúc nào? |

Observability giúp **chứng minh thiết kế vận hành gần với kỳ vọng**. Nó không được dùng làm lý do chấp nhận lỗ hổng kiến trúc, ví dụ cho phép mặc định rồi chỉ giám sát sau.

## 4. Security telemetry được thiết kế từ threat model

Khởi đầu từ tài sản, luồng dữ liệu, ranh giới tin cậy và hành vi cần ngăn chặn. Sau đó hỏi: **khi kẻ tấn công thử hành vi này, hệ thống có tạo tín hiệu nào để biết không?**

Ví dụ cho ứng dụng đa tenant:

| Tài sản / vùng | Hành vi rủi ro | Tín hiệu cần có | Điểm phát đáng tin |
|---|---|---|---|
| Danh tính | Thử mật khẩu hàng loạt, credential stuffing. | Authentication outcomes, challenge outcomes, risk flags và tốc độ theo nguồn. | Identity provider / auth service. |
| Quyền truy cập | Truy cập tài nguyên tenant khác, leo thang vai trò. | Authorization denied, role changes, tenant/resource mismatch. | Policy enforcement point / IAM service. |
| Session | Token bị sử dụng khác thường, refresh liên tục, session bị thu hồi. | Session lifecycle, token validation failure code, device/risk change. | Authentication/session service. |
| Dữ liệu | Export hàng loạt, download bất thường, xóa số lượng lớn. | Export requested/authorized/completed, bytes, object type và actor. | Service sở hữu tài nguyên, worker, storage. |
| Hạ tầng | Thay đổi network policy, security group, IAM hoặc secret. | Configuration changes, privileged access, deployment identity. | Control plane và quản trị hạ tầng. |
| Dịch vụ | SSRF, injection, request lỗi bất thường, gọi internal endpoint. | Request rejection reason, outbound connection violation, WAF signals. | Gateway, ứng dụng, egress control. |
| Audit pipeline | Collector dừng, event bị loại, quyền xem bị đổi. | Source heartbeat, dropped events, delivery lag, integrity failures. | Collector, storage và control plane độc lập. |

Một threat model hữu ích còn xét **đối thủ tác động vào chính telemetry**. Kẻ tấn công có thể gửi payload để làm bẩn log, làm ngập collector, giả mạo header trace, phát event sai bằng một service account bị lộ hoặc vô hiệu hóa agent.

### 4.1. Định nghĩa câu hỏi trước khi định nghĩa event

Không nên bắt đầu bằng “ghi tất cả request”. Hãy xác định:

1. **Hành động nào nguy hiểm?** Ví dụ cấp quyền, xuất dữ liệu, đổi email khôi phục.
2. **Điều gì phân biệt hợp lệ và đáng ngờ?** Tenant, quyền, thời điểm, khối lượng, thứ tự thao tác, risk context.
3. **Phải phát tín hiệu tại đâu?** Ở service thực thi quyền hoặc thay đổi trạng thái, không chỉ ở browser.
4. **Mức tin cậy yêu cầu?** Debug log có thể lấy mẫu; audit sự kiện thay quyền cần lưu bền.
5. **Ai sẽ xử lý?** Người nhận cảnh báo, runbook, điều kiện đóng sự cố, cách xác minh.

Làm rõ năm câu hỏi này giúp tránh tạo rất nhiều log nhưng không thể điều tra sự cố cụ thể.

## 5. Quan sát tại ranh giới tin cậy

Ranh giới tin cậy là nơi dữ liệu hoặc yêu cầu chuyển giữa các miền có mức kiểm soát khác nhau. Các ranh giới này cũng là vị trí quan trọng nhất để tạo tín hiệu bảo mật.

### 5.1. Client → gateway

Client có thể kiểm soát URL, body, một phần header, cookie, User-Agent và các mã nhận dạng tự khai báo. Gateway nên quan sát:

- Kết quả kiểm tra TLS và xác thực được hỗ trợ tại gateway.
- Route / method / response class, kích thước request và lý do từ chối hợp lý.
- Tín hiệu rate limit, WAF, loại lỗi cú pháp, tần suất request.
- Dấu hiệu thiếu token, token không hợp lệ hoặc bị giới hạn truy cập.

Không dùng actor_id do client gửi để gán danh tính. Không mặc định tin X-Forwarded-For hoặc traceparent nếu chưa kiểm soát proxy và nguồn. Khi cần địa chỉ IP, xác định địa chỉ nguồn theo chain proxy đáng tin và chính sách riêng tư.

### 5.2. Gateway → API nghiệp vụ

Sau khi xác thực thành công, service cần biết principal, tenant, scope và mức xác thực từ **ngữ cảnh đã được bảo vệ**. Tín hiệu bảo mật quan trọng nhất thường được phát khi service ra quyết định theo resource thực.

Ví dụ: gateway đã cho phép request hợp lệ tới API, nhưng policy engine từ chối vì principal không thuộc tenant của tài liệu. Nếu chỉ quan sát HTTP 200 của gateway thì sẽ không thấy lý do. Service phải tạo event authorization.denied với action, resource type, tenant từ ngữ cảnh tin cậy và policy reason.

### 5.3. API → database và storage

Đây là vùng ghi nhận tác động thực tế:

- Thay đổi quyền đã commit hay transaction rollback?
- Export được xếp hàng hay đã tạo file?
- File được sinh ra hay thực sự được tải xuống?
- Storage policy có từ chối một thao tác không hợp lệ không?
- Có truy cập trực tiếp không qua API nghiệp vụ không?

Khi cần truy cứu hành động nhạy cảm, dùng audit event phù hợp và đối soát với trạng thái nghiệp vụ. DB telemetry và storage access log là nguồn bổ sung, không tự khẳng định hoàn toàn ai đã yêu cầu hành động.

### 5.4. API → queue → worker

Trong luồng bất đồng bộ, principal khởi tạo và service thực thi có thể khác nhau. Cần nối request_id/operation_id/job_id và lưu thông tin initiator đã được xác minh từ hệ thống nguồn.

Worker không được tin payload tự khai là đã được cấp quyền vô thời hạn. Nó cần xác thực message/capability hoặc kiểm tra quyền lại theo chính sách. Trace và event phản ánh:

- Job được tạo, được xếp hàng, bắt đầu, retry, hủy và hoàn tất.
- Service identity thực hiện; principal/tenant được ủy nhiệm.
- Quyền tại thời điểm thực thi, nếu cần reauthorization.
- Kết quả và tài nguyên đầu ra có thể đối soát.

### 5.5. Service → hệ thống quan sát

Hạ tầng telemetry cũng là một ranh giới tin cậy. Collector phải xác thực nguồn, giới hạn quyền ghi, kiểm tra schema và cỡ payload, gắn received_at tại vùng tin cậy và bảo vệ kho dữ liệu. Khả năng một producer tự ghi “severity=critical”, “actor=admin” hoặc “trusted=true” không có nghĩa các trường đó đã được chứng minh.

## 6. Kiến trúc tham chiếu cho security observability

~~~mermaid
flowchart LR
    U["Client / user"] --> G["Gateway"]
    G --> ID["Identity service"]
    G --> API["Business API"]
    API --> P["Policy enforcement"]
    API --> DB[("Business DB")]
    API --> Q["Queue"]
    Q --> W["Worker"]
    W --> ST[("Storage")]

    ID --> T["Telemetry instrumentation"]
    G --> T
    API --> T
    P --> T
    W --> T
    ST --> T

    T --> C["Authenticated collector"]
    C --> F["Validate / redact / enrich"]
    F --> O[("Observability store")]
    F --> D["Detection and alerting"]
    D --> IR["Incident response"]

    API --> AX[("Durable security audit outbox")]
    AX --> AL[("Protected audit store")]
    AL --> IR
    O --> IR
~~~

Sơ đồ minh họa hai yêu cầu khác nhau:

- **Telemetry dùng để quan sát và chẩn đoán:** log, metric, trace có thể dùng sampling, aggregation, retention ngắn và tối ưu truy vấn.
- **Audit của hành động nhạy cảm:** cần chính sách độ bền, chống sửa đổi, đối soát và truy cập độc lập. Có thể dùng chung một số thành phần hạ tầng nếu đáp ứng yêu cầu, nhưng không được xem debug log là audit bền mặc định.

Đường dữ liệu phải được bảo vệ bằng mạng, danh tính workload, mã hóa khi truyền và phân quyền phù hợp. Collector, nơi xử lý và kho log không cần cùng một nhà cung cấp; quyết định quan trọng là **đường tin cậy và hợp đồng dữ liệu**.

### 6.1. Phân tầng phòng vệ

Quan sát ở nhiều lớp tạo cơ hội đối chiếu:

| Lớp | Ví dụ nguồn | Giá trị |
|---|---|---|
| Identity | Login, MFA, session, token validation. | Nhận biết rủi ro liên quan đến danh tính. |
| Edge | Rate limit, WAF, routing, mTLS failures. | Nhận biết quét, abuse, request sai chuẩn. |
| Application | Policy decision, operation result, domain event. | Hiểu ý nghĩa nghiệp vụ và quyền trên tài nguyên. |
| Data | Database access, query audit, object access. | Kiểm tra tác động lên dữ liệu và đường truy cập bỏ qua ứng dụng. |
| Platform | Deployment, IAM, control plane, container runtime. | Gắn sự cố với thay đổi hạ tầng, quyền vận hành hoặc workload. |
| Telemetry control plane | Collector health, retention, ingest drops, access to logs. | Biết hệ thống quan sát có còn đáng tin và hoạt động không. |

Nếu chỉ có một lớp, sự kiện có thể bị bỏ sót hoặc giải thích sai. Ví dụ gateway thấy request cho phép, nhưng ứng dụng có thể từ chối do policy của tenant. Khi điều tra cần nối chúng bằng correlation chứ không dựa vào một nguồn duy nhất.

## 7. Thiết kế security event chuẩn hóa

Một sự kiện bảo mật hữu ích phải mô tả **điều gì đã xảy ra**, nguồn tin cậy, đối tượng, quyết định và kết quả. Tên event nên cố định, có phiên bản schema và quy tắc phân loại.

### 7.1. Trường dữ liệu khuyến nghị

| Nhóm | Trường ví dụ | Cách dùng an toàn |
|---|---|---|
| Định danh | event_id, schema_version | Event ID duy nhất, schema version hỗ trợ thay đổi không phá truy vấn. |
| Thời gian | occurred_at, received_at | Timestamp UTC ở nguồn và ở collector; không suy luận thứ tự tuyệt đối chỉ từ đồng hồ. |
| Ngữ nghĩa | event_type, action, decision, outcome | Phân biệt authentication, authorization, execution và tác động thực tế. |
| Danh tính | actor_id, actor_type, executor_id | Lấy từ authentication/workload identity đáng tin; khi chưa xác thực phải ghi trạng thái unknown. |
| Phạm vi | tenant_id, resource_type, resource_id | Bảo đảm ràng buộc tenant, tránh lộ nội dung tài nguyên. |
| Liên kết | request_id, trace_id, operation_id, job_id | Ghép log/metric/trace/event mà không coi ID tương quan là chứng cứ danh tính. |
| Chính sách | policy_id, policy_version, reason_code | Cho biết căn cứ ra quyết định mà không lộ quy tắc hoặc dữ liệu nhạy cảm. |
| Nguồn | service, environment, workload_identity | Phân biệt producer và mức tin cậy. |
| Rủi ro | severity, rule_id, detection_version | Hỗ trợ alert; các nhãn này do hệ thống có thẩm quyền định nghĩa. |

### 7.2. Ví dụ structured security event

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-6312f",
  "occurred_at": "2026-11-06T03:20:18.109Z",
  "event_type": "authorization.denied",
  "action": "report.export",
  "decision": "deny",
  "outcome": "not_executed",
  "reason_code": "TENANT_POLICY_DENIED",
  "actor": {
    "id": "U42",
    "type": "human",
    "verified": true
  },
  "executor": {
    "id": "report-api",
    "type": "service"
  },
  "tenant_id": "T9",
  "resource": {
    "type": "financial_report",
    "id": "R77"
  },
  "policy": {
    "id": "financial-export",
    "version": "v23"
  },
  "request_id": "req-927a",
  "trace_id": "b4e03f926a9b47cda09a83f278dec981",
  "source": {
    "service": "report-api",
    "environment": "production"
  }
}
~~~

Đây là dữ liệu giả lập. Thông tin actor_verified chỉ có ý nghĩa khi được xác minh bởi thành phần tin cậy; client tự gửi “verified=true” không mang giá trị. Trường reason_code dùng danh mục mã có kiểm soát để tránh payload tự do chứa secret hoặc thông tin cấm tiết lộ.

### 7.3. Kết quả phải đúng thời điểm

Một thao tác xuất dữ liệu có thể sinh nhiều event:

~~~text
report.export.requested
report.export.authorization.allowed
report.export.job.queued
report.export.job.started
report.export.file.created
report.export.downloaded
report.export.job.failed
~~~

Không phải mỗi request đều phát tất cả event. Tên **requested** không chứng minh dữ liệu đã được xuất; **file.created** không chứng minh người dùng đã tải; **downloaded** cần dựa vào tín hiệu truy cập storage/proxy phù hợp. Việc dùng trạng thái và operation_id giúp điều tra tránh nhầm thời điểm và hậu quả.

## 8. Logs an toàn: cấu trúc trước, nội dung sau

Log ứng dụng hỗ trợ tìm root cause rất tốt nếu người viết log tránh dữ liệu tùy ý và mô tả rõ trạng thái.

### 8.1. Chọn dữ liệu ghi đúng mục đích

Ví dụ một request bị từ chối do chính sách tenant:

**Không phù hợp:**

~~~text
ERROR access denied; headers={Authorization: Bearer eyJ...};
body={name, personal_details, password}; user=U42
~~~

Log này có nguy cơ lộ token, mật khẩu và dữ liệu nghiệp vụ. Token bị rò có thể cho phép truy cập ngay cả khi nghiệp vụ đã từ chối request trước đó.

**Phù hợp hơn:**

~~~json
{
  "level": "WARN",
  "event": "authorization.denied",
  "request_id": "req-927a",
  "service": "report-api",
  "route_template": "/v1/reports/{report_id}/exports",
  "method": "POST",
  "tenant_id": "T9",
  "actor_id": "U42",
  "resource_type": "financial_report",
  "reason_code": "TENANT_POLICY_DENIED"
}
~~~

Cần lưu log ở hệ thống có quyền hạn thích hợp; actor_id và tenant_id cũng có thể là dữ liệu nhạy cảm trong nhiều ngữ cảnh, không nên công khai trong dashboard chung.

### 8.2. Quy tắc chống log injection và data leakage

- Ghi structured fields qua logger có khả năng escape; không nối chuỗi raw request thành một dòng log.
- Tránh ghi toàn bộ header, cookie, body, authorization token, API key, private key, secret và connection string.
- Chuẩn hóa/giới hạn chiều dài user-controlled fields; loại ký tự điều khiển và dữ liệu quá lớn ở điểm phát.
- Với lỗi SQL, chỉ ghi error class, operation/statement template, mã tương quan; không ghi tham số chứa dữ liệu cá nhân hoặc secret.
- Định nghĩa danh sách trường cho phép ghi; cần review mỗi lần thêm trường mới vào security telemetry.
- Định nghĩa độ nhạy khác nhau giữa debug, operations và security events.
- Bảo vệ luồng log chống người dùng hoặc service khác đọc trộm, sửa hoặc xóa trái phép.

Log có thể chứa dữ liệu do kẻ tấn công kiểm soát, vì vậy hệ thống downstream phải coi các trường này là dữ liệu, không diễn dịch như truy vấn, HTML, shell command hay chỉ thị thực thi.

## 9. Metrics giúp nhìn thấy mô hình tấn công và chất lượng kiểm soát

Metrics thích hợp để nhận thấy sự thay đổi tổng thể, theo dõi sức khỏe cơ chế bảo vệ và tạo tín hiệu cảnh báo nhanh.

### 9.1. Ví dụ metric hữu ích

| Metric | Nhãn nên có | Câu hỏi |
|---|---|---|
| auth_attempts_total | outcome, auth_method, client_class | Có tăng thất bại đăng nhập theo loại client/phương pháp? |
| authorization_decisions_total | action, decision, resource_type | Tỷ lệ allow/deny của hành động nhạy cảm có thay đổi? |
| security_policy_errors_total | policy_id, error_type | Policy engine có timeout hoặc lỗi quyết định không? |
| privileged_actions_total | action, outcome | Có tăng hoạt động đặc quyền trong khoảng ngắn? |
| sensitive_exports_total | resource_type, outcome | Tần suất xuất dữ liệu nhạy cảm đang thế nào? |
| telemetry_dropped_events_total | source, reason | Có sự kiện nào bị loại do vượt quota hoặc sai schema? |
| audit_delivery_lag_seconds | source, priority_class | Bằng chứng bắt buộc có đang bị chậm? |
| workload_identity_failures_total | service, failure_class | Kết nối service-to-service có thất bại bất thường? |

Nhãn metric phải có **cardinality có kiểm soát**. Không nên dùng user_id, request_id, trace_id hoặc resource_id làm nhãn cho counter theo từng request vì số chuỗi thời gian có thể bùng nổ. Thay vào đó, đưa ID vào event/log/traces có retention phù hợp rồi ghép khi điều tra.

### 9.2. Từ số liệu đến dấu hiệu đáng ngờ

Một tín hiệu đơn độc thường có nhiều cách giải thích. Ví dụ số lần authorization denied tăng có thể do kẻ tấn công quét ID tài nguyên, cũng có thể do lỗi giao diện vừa triển khai.

Quy trình hợp lý:

1. Theo dõi tỷ lệ deny so với tổng quyết định, chia theo route/action/resource type.
2. So sánh thời gian phát sinh với deployment, policy changes, load và tình trạng dependency.
3. Dùng logs/events để xác định actor/tenant và mã lỗi cụ thể, theo quyền truy cập được cấp.
4. Kết hợp dữ liệu về volume, địa chỉ nguồn hoặc risk signal để phân loại.
5. Chỉ kích hoạt ngăn chặn tự động khi điều kiện có độ tin cậy phù hợp, có giới hạn tác động và đường khôi phục.

Các metric phản ánh **một phần** tín hiệu. Việc dùng tỷ lệ lỗi mà không biết tổng mẫu số dễ dẫn đến kết luận sai; một request bị từ chối trong tổng một request là 100% nhưng chưa chắc là tấn công.

### 9.3. Dùng histogram đúng chỗ

Latency p95/p99 của policy engine, authentication hoặc collector có thể giúp phát hiện vùng rủi ro. Nếu policy engine chậm, có thể phát sinh timeout; hành vi fail-open ở đường lỗi sẽ tạo rủi ro nghiêm trọng. Metric phải đi cùng event xác nhận service **đã từ chối** hay **cho qua** khi dependency lỗi, thay vì chỉ nhìn latency.

## 10. Distributed tracing cho luồng bảo mật

Traces hỗ trợ tìm đường đi của request xuyên nhiều thành phần. Trong thiết kế bảo mật, chúng đặc biệt hữu ích khi hành vi đáng ngờ có nhiều bước liên quan.

### 10.1. Truy vết thay đổi quyền và xuất dữ liệu

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Export API
    participant P as Policy engine
    participant Q as Queue
    participant W as Worker
    participant S as Storage

    C->>G: Request export
    G->>A: Authenticated request
    A->>P: Check principal, resource, tenant
    P-->>A: allow / deny
    alt allowed
        A->>Q: Create job with operation_id
        Q-->>A: job_id
        A-->>C: Accepted
        Q->>W: Deliver job
        W->>P: Reauthorize if required
        W->>S: Write export object
        W-->>A: Completion event
    else denied
        A-->>C: Forbidden
    end
~~~

Trace tương ứng có thể chứa span cho auth verification, authorization decision, queue publish, worker job và storage operation. Khi luồng chạy bất đồng bộ, dùng **span links**, operation_id hoặc job_id để kết nối thay vì luôn giả định mọi thao tác thuộc cùng một parent-child trace.

### 10.2. Các trường trace có giá trị

- service.name, span.name và route template chuẩn hóa.
- operation_id và job_id khi có, để liên kết với domain event.
- authorization.decision, policy identifier hoặc reason_code an toàn.
- error type, retry count và trạng thái dependency.
- Tên vùng/đường mạng/endpoint đã chuẩn hóa, không lấy nguyên URI chứa token.

Không đưa access token, cookie, request body, password, nguyên văn câu SQL nhạy cảm hay dữ liệu khách hàng vào span attributes.

### 10.3. Trace context không tự chứng minh nguồn

Một client có thể gửi header traceparent hoặc baggage. Đó là **ngữ cảnh liên kết**, không phải danh tính đã xác minh. Thiết kế phải:

- Kiểm soát loại/độ dài header và baggage được chấp nhận.
- Không tin thuộc tính như user_role, is_admin, tenant hoặc auth_status được truyền từ client.
- Tạo hoặc chuẩn hóa correlation ID ở vùng tin cậy nếu cần.
- Ngăn baggage làm lộ dữ liệu cá nhân qua nhiều domain, downstream service hoặc bên thứ ba.
- Kiểm tra quyền trên principal/resource độc lập với span metadata.

Không dùng trace_id làm khóa bảo mật, khóa cho phép truy cập hoặc bằng chứng “người dùng này đã làm”.

### 10.4. Sampling và khoảng trống điều tra

Distributed trace thường dùng head-based hoặc tail-based sampling để giảm lưu lượng. Vì vậy không thể giả định mọi thao tác nhạy cảm đều có trace đầy đủ. Các nguyên tắc:

- Audit/security events bắt buộc phải có đường ghi riêng theo độ bền yêu cầu, không phụ thuộc trace sampling.
- Có thể ưu tiên giữ trace có lỗi xác thực, lỗi phân quyền, latency bất thường hoặc risk signal; cân nhắc khả năng làm ngập nếu chỉ dựa vào hành vi do đối thủ điều khiển.
- Khi trace bị lấy mẫu, vẫn giữ event ID và operation ID cần thiết cho điều tra.
- Định nghĩa rõ những gì **không thể suy luận** khi thiếu trace: thiếu span không đồng nghĩa hành động chưa xảy ra.

## 11. Xây dựng detection và cảnh báo có thể hành động

Quan sát tốt phải dẫn đến một quyết định cụ thể: kiểm tra, ngăn chặn, điều tra, giảm quyền hay sửa cấu hình.

### 11.1. Các mẫu phát hiện

| Mẫu | Tín hiệu kết hợp | Hành động xem xét |
|---|---|---|
| Credential stuffing | Authentication failed tăng, nhiều tài khoản mục tiêu, nguồn truy cập bất thường. | Rate limit, adaptive challenge, điều tra nguồn và bảo vệ tài khoản. |
| Enumeration | Nhiều 403/404 trên ID tuần tự, tốc độ request cao, resource_type nhạy cảm. | Giảm bề mặt, giới hạn truy cập, kiểm tra IDOR/BOLA. |
| Privilege escalation | Role/permission thay đổi, sau đó xuất dữ liệu hoặc truy cập đặc quyền. | Review phê duyệt, xác minh chủ thể, thu hồi quyền nếu cần. |
| Data exfiltration | Export/download volume cao, tài nguyên nhạy cảm, điểm đến hoặc giờ bất thường. | Xác minh quyền và mục đích, chặn theo chính sách, bảo vệ bằng chứng. |
| Service credential abuse | Workload identity gọi action ngoài phạm vi thông thường, privilege changes. | Kiểm tra rotation, giới hạn permission, điều tra secret exposure. |
| Security control regression | Deny giảm đột ngột, policy error tăng, cấu hình thay đổi. | Kiểm tra rollout, rollback an toàn, đánh giá đường fail secure. |
| Telemetry tampering | Source im lặng, collector restart lạ, thay retention, integrity alert. | Đánh giá độ tin cậy của bằng chứng, kích hoạt nguồn đối chiếu. |

Các mẫu này là **giả thuyết cần kiểm chứng**, không tự động chứng minh kẻ tấn công. Chẳng hạn tăng download có thể đến từ job hợp lệ cuối tháng, hoặc giảm deny do UI ngừng gửi request không hợp lệ.

### 11.2. Cấu trúc một cảnh báo tốt

Một cảnh báo bảo mật có thể sử dụng cần:

1. **Tên và điều kiện kích hoạt:** điều gì vượt mức thông thường hoặc trái chính sách.
2. **Mức ưu tiên và mức độ tin cậy:** căn cứ nào làm sự kiện đáng chú ý.
3. **Phạm vi ảnh hưởng:** tenant, principal class, service, region, resource type.
4. **Evidence links:** event IDs, trace ID, dashboard và khoảng thời gian, theo quyền của người điều tra.
5. **Người chịu trách nhiệm:** nhóm nhận cảnh báo, thời gian phản hồi và escalation path.
6. **Runbook:** các bước kiểm tra trước khi khóa tài khoản, chặn traffic hoặc thay chính sách.
7. **Điều kiện đóng:** bằng chứng xác nhận false positive, hoạt động hợp lệ hoặc sự cố đã được xử lý.

Nếu mọi request bị từ chối đều tạo alert cấp cao, đội vận hành sẽ kiệt sức và bỏ lỡ tín hiệu thực. Dùng aggregation, suppression có kiểm soát, baseline, rate-of-change và thông tin nghiệp vụ để giảm noise.

## 12. Xử lý lỗi observability theo hướng bảo vệ hệ thống

Collector, queue, agent hoặc storage có thể lỗi đúng lúc hệ thống đang bị tấn công. Thiết kế cần nói rõ **khi mất khả năng quan sát, hành động nghiệp vụ nào được tiếp tục và rủi ro nào không thể chấp nhận**.

### 12.1. Phân lớp độ bền theo hành động

| Nhóm dữ liệu / thao tác | Hành vi khuyến nghị khi telemetry không khả dụng | Lý do |
|---|---|---|
| Debug traces và logs thông thường | Có thể giảm mức ghi hoặc drop có kiểm soát, kèm metric báo thiếu. | Hạn chế việc pipeline quan sát làm sập chức năng cốt lõi. |
| Metrics vận hành | Buffer/aggregation với giới hạn tài nguyên, cảnh báo mất nguồn. | Duy trì dịch vụ nhưng đánh dấu khoảng trống dữ liệu. |
| Security signals ưu tiên cao | Queue/buffer bền, retry, backpressure, theo dõi tuổi backlog. | Giảm khả năng mất dữ liệu quan trọng trong im lặng. |
| Audit của thay đổi quyền hoặc hành động có rủi ro cao | Ghi bền trong transaction/outbox hoặc hoãn/từ chối theo chính sách. | Thao tác nhạy cảm cần bằng chứng đáng tin. |
| Quyết định phân quyền | Nếu không xác minh được quyền vì policy engine lỗi, mặc định từ chối theo chính sách. | Observability không được biến timeout thành quyền truy cập. |

**Fail secure** có nghĩa quyết định kiểm soát an toàn vẫn được thực thi khi thành phần phụ trợ gặp lỗi. Không nhất thiết mọi lỗi metrics đều phải làm dịch vụ ngừng; lựa chọn phải dựa trên độ quan trọng của thao tác và chính sách rủi ro.

### 12.2. Tình huống dual write

Nếu service cập nhật database rồi gửi log đến collector bằng một HTTP call, database commit có thể thành công nhưng HTTP call thất bại. Với thay đổi quyền quan trọng, bản ghi chỉ nằm trong bộ nhớ hoặc log best-effort là chưa đủ.

Mô hình transactional outbox phù hợp khi dữ liệu nghiệp vụ và event outbox ở cùng database transaction:

~~~text
BEGIN TRANSACTION
  UPDATE member_role ...
  INSERT INTO security_event_outbox(event_id, payload, created_at) ...
COMMIT

Outbox relay:
  read pending event
  publish event -> protected store
  acknowledge durable receipt
  mark event delivered
~~~

Mô hình này bảo đảm thay đổi nghiệp vụ và bản ghi outbox cùng commit/rollback tại database đó. Event có thể gửi trễ hoặc gửi lặp, nên cần retry, deduplication theo event_id và cảnh báo backlog. Nó **không bảo đảm exactly-once xuyên toàn bộ các hệ thống** nếu không có giao thức bổ sung.

### 12.3. Khi phải hy sinh một phần telemetry

Nếu lượng log tăng đột biến, hệ thống có thể ưu tiên:

1. Không làm rơi dữ liệu audit bắt buộc mà không có cơ chế xử lý và cảnh báo đã duyệt.
2. Giảm verbosity debug, sampling traces thông thường và giới hạn enrichment nặng.
3. Giữ metric về số event đã được chấp nhận, bị drop, độ trễ và nguồn mất liên lạc.
4. Bảo vệ ứng dụng trước backpressure không kiểm soát; xác định rõ điểm chuyển sang hoãn/từ chối các thao tác rủi ro cao.
5. Khi phục hồi, đối soát sự kiện với trạng thái nghiệp vụ và tạo báo cáo khoảng trống.

Không coi “collector hết lỗi” là đủ; còn phải xác định **dữ liệu nào đã mất** và liệu có thể phục hồi bằng nguồn khác.

## 13. Bảo vệ chính pipeline telemetry

Observability có thể trở thành bề mặt tấn công: dữ liệu nhạy cảm đổ về một chỗ, hàng loạt service có quyền ghi, dashboard cho phép nhiều người truy vấn, alert có thể kích hoạt phản ứng tự động.

### 13.1. Threat model của hệ thống quan sát

| Đe dọa | Cách xảy ra | Kiểm soát cần cân nhắc |
|---|---|---|
| Log injection | Input chứa newline, JSON giả, chuỗi điều khiển khiến người đọc nhầm record. | Structured logging, escape/validate, giới hạn độ dài và schema. |
| Secret leakage | Log vô tình chứa token, cookie, password, payload PII. | Field allowlist, redaction tại nguồn, kiểm tra DLP, phân quyền và retention. |
| Telemetry spoofing | Producer không được xác thực gửi event “admin approved”. | Producer authentication, signed transport/mTLS, identity workload và trusted metadata. |
| Tampering / deletion | Người có quyền xóa hoặc sửa lịch sử sau sự cố. | Kho tách quyền, immutable retention phù hợp, integrity verification, audit quản trị. |
| Flooding / cardinality attack | Tạo nhiều nhãn metric, log quá lớn, trace baggage bất thường. | Quota, rate limit, cardinality budgets, payload size limits và lọc dữ liệu. |
| Collector outage | Hết disk, mất mạng, cấu hình lỗi. | Durable queue, retry, health checks, cảnh báo source missing và recovery runbook. |
| Alert manipulation | Gửi payload làm kích hoạt hành động tự động nguy hiểm. | Kết hợp tín hiệu đáng tin, điều kiện xác nhận, giới hạn quyền automation. |
| Query abuse | Người xem dashboard truy xuất dữ liệu tenant khác. | RBAC/ABAC cho observability, data scoping, audit hành động truy vấn và export. |
| Supply-chain compromise | Agent/plugin/SDK bị thay đổi hoặc cấu hình sai. | Version pinning, kiểm soát phát hành, kiểm tra integrity và giảm quyền collector. |

### 13.2. Giới hạn quyền

- Service producer chỉ cần quyền xuất tín hiệu đã cấp, không cần quyền xóa hoặc truy vấn toàn bộ lịch sử.
- Collector chỉ truy cập nguồn và đích cần thiết; giới hạn các destination, credential và network access.
- Người vận hành dashboard chỉ xem đúng tenant, hệ thống hoặc dữ liệu họ phụ trách.
- Quản trị viên kho audit, quản trị ứng dụng và người phê duyệt xóa theo retention nên được phân quyền độc lập khi phù hợp.
- Automation xử lý alert cần quyền có phạm vi, thời hạn, dry-run hoặc cơ chế phê duyệt cho hành động rủi ro cao.

Áp dụng **defense in depth** cho đường telemetry: bảo vệ đầu vào, đường truyền, xử lý, lưu trữ, truy vấn và hành động được kích hoạt bởi cảnh báo.

## 14. Quyền riêng tư và tối thiểu hóa dữ liệu quan sát

Observability có thể ghi lại hoạt động của người dùng, hành vi truy cập tài liệu, địa chỉ IP và thông tin liên quan đến tài khoản. Hệ thống bảo mật không nên tự tạo kho dữ liệu nhạy cảm khổng lồ mà thiếu kiểm soát.

### 14.1. Mô hình quyết định cho từng trường

Với mỗi trường muốn đưa vào log, metric hoặc trace, hãy hỏi:

1. **Mục đích:** trường này giải đáp câu hỏi điều tra, vận hành hoặc kiểm soát nào?
2. **Nguồn:** được xác minh ở đâu, có thể bị client giả mạo không?
3. **Mức độ nhạy cảm:** có tiết lộ danh tính, nội dung khách hàng hoặc bí mật vận hành không?
4. **Tính thay thế:** có thể dùng ID tham chiếu, loại dữ liệu hoặc mã kết quả thay cho nội dung gốc không?
5. **Phạm vi người xem:** developer, SRE, security, auditor hay từng tenant được xem?
6. **Lưu giữ và xóa:** thời hạn nào cần thiết, có yêu cầu pháp lý/hợp đồng đặc thù không?
7. **Bên nhận:** telemetry có chuyển tới bên thứ ba hoặc vùng địa lý khác không?

### 14.2. Phân loại dữ liệu

| Loại dữ liệu | Hướng xử lý |
|---|---|
| Token, secret, private key, mật khẩu | Không đưa vào logs, metrics, spans, crash dumps hoặc alert payload. |
| Payload chứa dữ liệu cá nhân/kinh doanh | Tránh ghi nguyên văn; dùng loại sự kiện và ID tham chiếu khi đủ. |
| User ID, tenant ID, resource ID | Chỉ đưa vào log/event bảo mật có quyền truy cập phù hợp; tránh dùng làm metric labels. |
| Request URL | Dùng route template; loại query string chứa token hoặc định danh nhạy cảm. |
| IP, User-Agent, device fingerprint | Thu thập theo mục đích cụ thể và chính sách bảo vệ/retention. |
| Trace ID, request ID | Dùng để liên kết; giới hạn length và loại thông tin nhạy cảm nhúng bên trong ID. |
| Mã lỗi / policy reason | Chuẩn hóa và tránh tiết lộ logic nhạy cảm cho client ngoài. |

Redaction ở collector là lớp hỗ trợ; **không nên dựa hoàn toàn vào redaction downstream** vì bí mật có thể đã đi qua agent, network buffer hoặc queue trước khi bị loại.

### 14.3. Truy cập vào kho quan sát cũng cần quan sát

Đối với dữ liệu nhạy cảm, cần ghi nhận dashboard/query/export access, thay đổi quyền người xem, thay đổi retention và việc vô hiệu hóa collector. Log của hệ thống quan sát cần có đường lưu và quyền truy cập thích hợp để tránh tình huống quản trị viên có thể xóa cả bằng chứng về việc mình đã xóa log.

## 15. Lấy mẫu, độ trễ và thời hạn lưu giữ

Một hệ thống nhiều request không thể mặc nhiên giữ vô hạn mọi debug trace và payload. Cần thiết kế **độ bao phủ theo rủi ro**.

### 15.1. Chính sách cho từng tín hiệu

| Tín hiệu | Mức đầy đủ thường cần | Giải thích |
|---|---|---|
| Metrics tổng hợp | Bao phủ cao, labels giới hạn. | Phát hiện xu hướng và sức khỏe hệ thống với chi phí kiểm soát. |
| Debug traces | Có thể lấy mẫu. | Hỗ trợ chẩn đoán request; dữ liệu có thể rất lớn. |
| Error traces | Có thể ưu tiên lấy mẫu cao hơn. | Tăng khả năng điều tra lỗi và đường xử lý bất thường. |
| Security detection event | Theo chính sách rủi ro; một số loại cần đầy đủ. | Tránh mất tín hiệu quan trọng do sampling ngẫu nhiên. |
| Audit records bắt buộc | Theo yêu cầu độ bền/đầy đủ riêng. | Không phụ thuộc việc trace được lấy mẫu hay không. |
| Raw request payload | Thường không cần lưu; trường hợp đặc biệt có kiểm soát. | Hạn chế leak, chi phí và trách nhiệm quản lý dữ liệu. |

### 15.2. Sai lệch khi quan sát

Sampling, ingestion delay, deduplication, clock drift, event drop và parser error có thể khiến dữ liệu “trông khác” hành vi thực. Khi phân tích một cuộc tấn công, cần biết:

- Tổng số yêu cầu là bao nhiêu và bao nhiêu trace được giữ?
- Có event type nào bị drop theo quota hoặc schema validation?
- Có khoảng thời gian collector mất kết nối?
- Timestamp ở nguồn và received_at lệch nhau thế nào?
- Có bản ghi trùng do retry hoặc event chưa được xác nhận?
- Một dashboard chỉ tính thành công trong một service hay cả luồng nghiệp vụ?

**Không có alert không chứng minh không có sự cố.** Giá trị của một khoảng thời gian “yên tĩnh” phụ thuộc vào coverage và độ tin cậy của nguồn phát tín hiệu.

## 16. Ví dụ triển khai: API xuất báo cáo nhạy cảm

Tình huống: người dùng yêu cầu xuất báo cáo tài chính. Service phải xác thực, kiểm tra quyền dựa trên tenant/resource, tạo job và phát tín hiệu. Mẫu pseudocode sau tập trung vào **nơi phát tín hiệu và cách giữ ngữ nghĩa bảo mật**.

~~~python
# Pseudocode minh họa; cần thay các hàm giả bằng implementation
# phù hợp framework, transaction manager và auth provider thực tế.

def request_sensitive_export(request):
    request_id = new_server_request_id()
    route = "/reports/{report_id}/exports"

    # Không tin actor_id, role, tenant do body/header tự khai báo.
    try:
        principal = authenticate_and_verify(request)
    except AuthenticationError as exc:
        metrics.increment(
            "auth_attempts_total",
            labels={"outcome": "failed", "auth_method": "session"},
        )
        emit_auth_security_event(
            event_type="authentication.failed",
            request_id=request_id,
            reason_code=exc.safe_reason_code,
            actor_id=None,                 # chưa xác minh danh tính
        )
        raise Unauthorized()

    report = load_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        metrics.increment(
            "resource_access_total",
            labels={"outcome": "not_found", "resource_type": "report"},
        )
        raise NotFound()

    decision = authorize(
        principal=principal,
        resource=report,
        action="report.export",
    )

    metrics.increment(
        "authorization_decisions_total",
        labels={
            "decision": "allow" if decision.allowed else "deny",
            "action": "report.export",
            "resource_type": "report",
        },
    )

    security_context = {
        "actor_id": principal.id,          # identity đã xác thực
        "tenant_id": principal.tenant_id,
        "resource_type": "report",
        "resource_id": report.id,
        "request_id": request_id,
        "policy_version": decision.policy_version,
    }

    if not decision.allowed:
        emit_required_security_event({
            **security_context,
            "event_type": "authorization.denied",
            "reason_code": decision.safe_reason_code,
            "outcome": "not_executed",
        })
        raise Forbidden()

    operation_id = new_operation_id()
    with database.transaction() as tx:
        job_id = tx.create_export_job(
            actor_id=principal.id,
            tenant_id=principal.tenant_id,
            report_id=report.id,
            operation_id=operation_id,
            status="queued",
        )
        tx.insert_security_outbox({
            **security_context,
            "event_id": new_event_id(),
            "event_type": "report.export.requested",
            "operation_id": operation_id,
            "job_id": job_id,
            "outcome": "queued",
            "policy_version": decision.policy_version,
        })

    # Đây chỉ là debug telemetry; không thay thế event outbox.
    logger.info(
        "Export request queued",
        extra={
            "request_id": request_id,
            "operation_id": operation_id,
            "event": "report.export.queued",
        },
    )
    metrics.increment(
        "export_jobs_total",
        labels={"result": "queued", "resource_type": "report"},
    )
    return {"status": "queued", "job_id": job_id}
~~~

### 16.1. Cách đọc mẫu thiết kế

- Tín hiệu xác thực thất bại được phát tại lớp xác thực, nơi không có danh tính đáng tin để gán cho actor.
- Metric dùng labels có số giá trị hữu hạn; actor_id và report.id nằm trong security event theo quyền truy cập riêng.
- Authorization được kiểm tra trên resource thực có tenant rõ ràng, độc lập với logger.
- Đường allowed ghi event vào outbox cùng transaction tạo job; kết quả queued **không phải** export thành công.
- Worker sau đó phải phát job.started/job.completed/job.failed và giữ initiator/executor qua operation_id.
- Quy định riêng xử lý lỗi khi không thể ghi sự kiện denial bắt buộc, khi database rollback hoặc khi hệ thống đang tạm gián đoạn.
- Các hàm quan sát phải tránh phát exception message có token, query parameter hoặc dữ liệu nhạy cảm.

### 16.2. Đường chạy lỗi có cần observability?

Có. Security failures cũng là hành vi có ý nghĩa:

- Token hết hạn không đồng nghĩa token giả, nhưng nên thống kê đúng mã lỗi.
- Quyền bị từ chối phải phân biệt với service timeout hoặc resource không tồn tại khi có thể.
- Policy engine timeout phải sinh metric lỗi và kết quả fail secure, không làm rơi dấu vết.
- Nếu collector hỏng, cần có đường báo sức khỏe độc lập hoặc dấu hiệu missing-source ở bên ngoài collector đó.

## 17. Tình huống điều tra: xuất dữ liệu sau thay đổi quyền

**Bối cảnh giả lập:** Vào 09:02, tài khoản U42 được cấp quyền quản trị tài liệu trong tenant T9. Vào 09:05, hệ thống nhận nhiều yêu cầu export. Worker tạo file, object storage ghi nhận truy cập.

### 17.1. Dữ liệu thu được

| Nguồn | Quan sát | Độ tin cậy / giới hạn |
|---|---|---|
| IAM event | member.role.changed: U77 đổi role của U42, policy v19. | Cho biết thay đổi quyền; cần kiểm chứng phê duyệt và actor. |
| API metrics | sensitive_exports_total tăng nhanh trong 5 phút. | Phát hiện thay đổi khối lượng; chưa biết từng thao tác. |
| Application security event | report.export.requested của U42, tenant T9, operation J8. | Cho biết yêu cầu đã xác thực; chưa chứng minh có download. |
| Trace | API → policy → queue → worker; worker retry một lần. | Giúp phân tích luồng và lỗi; có thể không đầy đủ vì sampling. |
| Worker event | report.export.file.created, J8, object O21. | Xác nhận file được tạo. |
| Storage access event | GET object O21 qua một phiên hợp lệ. | Chỉ ra truy cập object; cần đối chiếu phiên và danh tính. |
| Collector health | Delivery lag tăng 90 giây ở một vùng. | Cảnh báo timeline có thể không phản ánh thứ tự theo ingest. |

### 17.2. Từ tín hiệu đến kết luận

1. Đối chiếu IAM event với ticket/approval: quyền U42 được cấp đúng quy trình hay không?
2. Kiểm tra request/security events về action, tenant, resource type, principal đã xác thực và kết quả policy.
3. Dùng operation_id để nối API request với worker và object storage.
4. Kiểm tra nguồn dữ liệu đã tạo file, truy cập nào thực sự xảy ra và có khoảng trống ingest hay không.
5. Phân biệt hoạt động hợp lệ cuối kỳ với lạm dụng tài khoản bằng mục đích, tần suất, khối lượng và chính sách.
6. Nếu phát hiện bất thường, giảm quyền/thu hồi session bằng quy trình có kiểm soát; giữ event và dấu vết truy cập theo yêu cầu điều tra.

Không kết luận “U42 lấy dữ liệu” chỉ từ metric export tăng, cũng không kết luận “không bị tải dữ liệu” chỉ vì một trace không có span download. Kết luận cần tương xứng với **bằng chứng đã được xác minh và điểm mù còn lại**.

## 18. Kiểm thử khả năng quan sát bảo mật

Kiểm thử nên đi từ **sự kiện nghiệp vụ** tới tín hiệu và hành động mà đội vận hành có thể dùng, bao gồm lỗi của chính pipeline.

| Kịch bản | Cách tạo điều kiện | Kết quả mong đợi |
|---|---|---|
| Đăng nhập thất bại | Gửi phiên/token không hợp lệ trong môi trường test. | Ghi outcome/vi phạm rõ; không ghi token; không gắn actor đã xác minh giả. |
| Vượt tenant | Principal T1 gọi report thuộc T2. | Bị từ chối, không lộ dữ liệu; event/metric thể hiện lý do phù hợp. |
| Policy timeout | Cho dependency xác thực/phân quyền lỗi có kiểm soát. | Fail secure; error metric và dấu quyết định cuối cùng đúng. |
| Cấp quyền nhạy cảm | Thay role qua API được phép. | Sự kiện commit gắn actor, resource, policy version và operation ID. |
| Rollback transaction | Gây lỗi ngay trước commit. | Không có audit success event; có tín hiệu failure theo chính sách. |
| Worker retry | Giao lặp cùng job trong môi trường test. | Giữ operation_id, không tính nhân đôi tác động; event/outcome rõ. |
| Trace sampling | Hạ tỷ lệ lưu trace trong test. | Security event bắt buộc vẫn tồn tại. |
| Header spoofing | Client giả trace/baggage, tenant và actor. | Không đổi principal/quyền; ID đầu vào được validate/normalize. |
| Log injection | Gửi chuỗi xuống dòng, JSON giả, payload rất dài. | Log có cấu trúc, không bị thêm record giả, giới hạn kích thước. |
| Secret in payload | Dùng dữ liệu mẫu giống token trong request lỗi. | Không thấy secret ở logs, traces, metrics, alert payload. |
| Collector outage | Dừng network tới collector sau khi nghiệp vụ bắt đầu. | Retry/buffer hoặc drop được đo; thao tác rủi ro cao tuân theo chính sách. |
| Metric cardinality | Gửi nhiều resource IDs khác nhau. | Số time series được kiểm soát; resource ID không bị dùng làm label. |
| Disabled source | Vô hiệu nguồn test đã có heartbeat. | Missing-source alert phát đúng, không lẫn với “không có traffic”. |
| Audit access abuse | Thử truy vấn tenant khác hoặc xóa event bằng quyền ứng dụng. | Truy cập bị chặn và được ghi nhận, dữ liệu lưu giữ được bảo vệ. |

Một thử nghiệm được coi là có ích khi kiểm tra **nội dung thực tế và đường xử lý của tín hiệu**, thay vì chỉ kiểm tra lời gọi hàm logger hoặc việc request trả đúng status code.

### 18.1. Kiểm thử detection end-to-end

Ví dụ kiểm thử rule “nhiều authorization deny trong 5 phút”:

1. Dùng bộ dữ liệu giả với một actor, tenant, khoảng thời gian và danh mục reason_code xác định.
2. Phát các event với timestamp đúng, cùng event_id duy nhất và schema hợp lệ.
3. Kiểm tra rule nhận tín hiệu, gộp nhóm đúng và không tạo quá nhiều alert trùng.
4. Kiểm tra alert chứa liên kết tra cứu bằng chứng, mức ưu tiên và chủ sở hữu.
5. Kiểm tra cảnh báo không rò dữ liệu nhạy cảm cho người không được cấp quyền.
6. Chèn sự kiện đến trễ hoặc gửi lặp để đánh giá giới hạn dedup/windowing.
7. Xác minh runbook đưa người vận hành đến được câu hỏi và dữ liệu cần xác thực.

## 19. Chỉ số chất lượng cho security observability

Không chỉ đo lượng log. Cần đo **bao phủ**, **độ trễ**, **khả năng dùng**, **độ tin cậy** và **chi phí/rủi ro dữ liệu**.

### 19.1. Các nhóm chỉ số

| Chỉ số | Cách đánh giá |
|---|---|
| **Detection coverage** | Trong tập tình huống tấn công/kiểm soát đã định nghĩa, bao nhiêu tình huống tạo được tín hiệu và rule có thể phát hiện? |
| **Required-event coverage** | Trong các thao tác nhạy cảm đã commit, bao nhiêu có event bắt buộc tương ứng? |
| **Ingest latency** | Độ trễ từ occurred_at tới durable receipt, đo p50/p95/p99 và tuổi backlog. |
| **Missing-source duration** | Khoảng thời gian từ lúc source ngừng gửi đến khi cảnh báo xuất hiện. |
| **Dropped event rate** | Tỷ lệ event bị bỏ do lỗi schema, overload, quota hoặc timeout; chia theo loại tín hiệu. |
| **Schema quality** | Tỷ lệ event hợp lệ, trường bắt buộc đầy đủ, reason_code nhất quán. |
| **Alert usefulness** | Tỷ lệ alert được xác minh, thời gian triage, trùng lặp, số cảnh báo không có runbook. |
| **Investigation readiness** | Có thể truy vấn event theo operation_id, tenant/action, trace link và policy version không? |
| **Sensitive-data leakage** | Số phát hiện secret/PII không phù hợp trong telemetry qua kiểm tra định kỳ. |
| **Pipeline reliability** | Trạng thái collector, hàng đợi, storage, số lần lỗi publish và phục hồi. |

### 19.2. Mục tiêu minh họa

Một nhóm có thể đặt mục tiêu nội bộ như:

- 100% thay đổi vai trò quản trị đã commit có bản ghi security outbox liên quan.
- 99,9% security event ưu tiên cao đi vào kho trong vòng 60 giây khi hệ thống vận hành bình thường.
- Source quan trọng mất heartbeat quá 3 phút phải có cảnh báo.
- Không có token/secret trong mẫu kiểm tra telemetry định kỳ.
- Mọi alert mức cao có owner, runbook và cách truy xuất event liên quan.

**Các con số là ví dụ**, không phải chuẩn bắt buộc. Mục tiêu phải tính theo kiến trúc, yêu cầu rủi ro, lưu lượng và khả năng vận hành thực tế; cần ghi rõ cách đo, điều kiện loại trừ và hành vi khi mất dữ liệu.

## 20. Sở hữu dữ liệu và vận hành sự cố

Security observability liên quan nhiều nhóm. Một pipeline hoàn chỉnh vẫn có thể vô dụng nếu thiếu người sở hữu schema, xử lý cảnh báo hoặc duy trì collector.

| Nhóm / vai trò | Trách nhiệm thường gặp |
|---|---|
| Product owner | Xác định hành động nhạy cảm, tác động nghiệp vụ và mức chấp nhận rủi ro. |
| Security architect | Đặt yêu cầu quan sát từ threat model, trust boundaries và mục tiêu kiểm soát. |
| Application team | Instrument tại điểm quyết định, bảo đảm ngữ nghĩa event và lọc dữ liệu nhạy cảm. |
| Platform/SRE | Quản lý agent/collector, queue, storage, performance, retention kỹ thuật và lỗi đường telemetry. |
| Detection/SOC | Viết detection rules, phân loại alert, duy trì runbook và điều tra sự cố. |
| Privacy/compliance | Xem xét thông tin cá nhân, quyền xem, lưu giữ, chia sẻ và quy trình bằng chứng. |

### 20.1. Runbook khi phát hiện khoảng trống giám sát

Một runbook tối thiểu có thể gồm:

1. Xác định service/source, thời gian bắt đầu gián đoạn và loại tín hiệu bị ảnh hưởng.
2. Kiểm tra sức khỏe agent, collector, queue, storage và thay đổi cấu hình gần nhất.
3. Xác định các thao tác nhạy cảm đã xảy ra trong khoảng trống qua DB transaction, outbox, storage access và nguồn độc lập.
4. Nếu không thể bảo đảm chính sách audit bắt buộc, áp dụng biện pháp tạm thời cho thao tác rủi ro cao.
5. Khôi phục pipeline, xử lý backlog/dedup và đánh dấu dữ liệu đã được bù hay không thể phục hồi.
6. Ghi incident timeline, tác động, nguyên nhân và hành động ngăn tái diễn.

Điều tra hệ thống quan sát bị lỗi cần dùng nguồn kiểm chứng khác và dữ liệu hạ tầng. Không chỉ dựa vào một dashboard đang có khả năng mất dữ liệu.

## 21. Các sai lầm kiến trúc thường gặp

**“Chỉ cần theo dõi HTTP status code.”** HTTP 200 có thể là request được chấp nhận, còn export chưa hoàn tất; HTTP 403 không cho biết nguồn danh tính, loại policy hay ranh giới tin cậy.

**“Tất cả log ứng dụng đều là audit.”** Log debug có thể bị lấy mẫu, thay đổi format và xóa theo retention ngắn. Bằng chứng audit cần yêu cầu độ bền, độ đầy đủ và quyền kiểm soát riêng.

**“Trace ID chứng minh ai đã thực hiện.”** Trace ID chỉ liên kết xử lý. Danh tính phải được xác thực và quyền phải được thực thi bằng nguồn đáng tin.

**“Ghi nguyên request để khi điều tra có đủ dữ liệu.”** Cách này thường tạo kho token, PII và payload nhạy cảm không cần thiết. Chọn trường có mục đích, dùng ID tham chiếu và chính sách truy cập.

**“Càng nhiều nhãn metric thì càng chi tiết.”** Nhãn chứa user_id hoặc request_id có thể gây cardinality explosion, tăng chi phí và tạo đường từ chối dịch vụ.

**“Có metric deny là đủ phát hiện mọi lỗ hổng phân quyền.”** Nếu đường API bị bỏ qua policy và vẫn trả success, metric deny có thể bằng không. Cần kiểm thử coverage và đối chiếu thay đổi trạng thái.

**“Không có sự kiện nghĩa là không có tấn công.”** Sự im lặng có thể đến từ sampling, source bị tắt, parser lỗi hoặc collector bị phá hoại. Cần missing-source detection.

**“Khi collector lỗi có thể bỏ qua mọi sự kiện cho ổn định.”** Việc drop debug telemetry khác với mất bằng chứng của thay đổi quyền hoặc truy cập nhạy cảm. Cần chính sách theo rủi ro.

**“Dashboard bảo mật tự thực thi bảo mật.”** Dashboard và alert không thay thế authorization, tenant isolation, network controls, mã hóa hoặc fail secure.

**“Observability chỉ thêm vào sau khi chạy production.”** Nếu không instrument tại điểm xác thực, phân quyền và state transition từ đầu, có thể không còn cách đáng tin để tái dựng hành vi sau sự cố.

## 22. Checklist review observability cho secure design

Dùng checklist này khi đánh giá thiết kế trước triển khai:

- [ ] Đã xác định câu hỏi bảo mật từ threat model và tài sản cần bảo vệ.
- [ ] Đã chọn tín hiệu bắt buộc cho authentication, authorization, data access, admin changes và break-glass khi phù hợp.
- [ ] Tín hiệu được phát tại **điểm thực thi/ra quyết định đáng tin**, không dựa vào client tự khai báo.
- [ ] Event schema có phiên bản, action, outcome, source, timestamp và correlation IDs hợp lý.
- [ ] Có cơ chế phân biệt request/allow/deny/queued/committed/completed/failed.
- [ ] Có thể nối actor, executor, tenant, resource và policy version qua API, queue, worker.
- [ ] Trace context và các trường từ client được chuẩn hóa, không được dùng để cấp quyền.
- [ ] Metrics dùng labels cardinality thấp; ID chi tiết để ở event/log/traces có quyền thích hợp.
- [ ] Debug logs/traces có sampling phù hợp; sự kiện bắt buộc có độ bền và coverage riêng.
- [ ] Đã xác định ngưỡng, người nhận alert, runbook và cách đánh giá false positive.
- [ ] Đã kiểm soát log injection, secret leakage, producer spoofing và lạm dụng truy vấn.
- [ ] Service producer, collector, viewer và admin audit có quyền tách biệt phù hợp.
- [ ] Có chính sách retention, data residency, masking, encryption và quyền xem theo tenant.
- [ ] Đã thiết kế retry, buffer, backpressure, đo dropped events và source heartbeat.
- [ ] Đã định nghĩa hành vi khi không thể lưu bằng chứng của thao tác rủi ro cao.
- [ ] Đã kiểm thử rollback, collector outage, retry, cardinality attack, spoofing và privacy.
- [ ] Có tiêu chí đo telemetry coverage, chất lượng event và incident readiness.
- [ ] Kiểm soát bảo mật cốt lõi vẫn hoạt động khi observability không khả dụng.

### 22.1. Mẫu quyết định kiến trúc

~~~text
Quyết định: Bổ sung security observability cho export API và worker.
Tài sản: Báo cáo tài chính nhạy cảm của từng tenant.
Rủi ro: Cross-tenant access, xuất dữ liệu bất thường, mất audit event.
Điểm instrument:
  - identity: authentication outcome
  - policy: allow / deny / error + policy version
  - API: export requested + operation_id
  - worker: job started / completed / failed
  - storage: object access events và volume
Dữ liệu bắt buộc: Actor đáng tin, tenant, resource type, action, outcome.
Correlation: request_id, operation_id, job_id, trace link.
Metrics: Counters theo decision, action và resource type;
         không dùng user_id/tenant_id tùy ý làm metric labels.
Độ bền: Outbox trong transaction cho export request đã commit.
Sampling: Debug traces có thể lấy mẫu; security events theo policy.
Fail secure: Không bỏ qua authorization khi policy dependency lỗi.
Pipeline: Collector được xác thực, queue bền, RBAC, alert missing source.
Privacy: Không ghi token, payload báo cáo, cookie hoặc nội dung file.
Detection: Export volume tăng, quyền thay đổi gần thời điểm export.
Điều tra: Liên kết identity event, export job và storage access.
Kiểm thử: Spoofed actor, rollback, collector down, retry, leak test.
Owner: Application + Security + SRE, runbook chung.
~~~

Đây là mẫu để review; mỗi hệ thống cần xác định rõ retention, mục tiêu độ trễ, vùng dữ liệu, loại bằng chứng bắt buộc và vai trò chịu trách nhiệm theo chính sách riêng.

## 23. Bài tập thực hành

**Tình huống:** Nền tảng học tập nội bộ có dịch vụ đăng nhập, API quản lý khóa học, worker xuất tiến độ học tập và dashboard cho giảng viên. Người dùng thuộc nhiều tổ chức. Một bản cập nhật bổ sung khả năng xuất danh sách người học. Sau rollout, lượng request vào endpoint export tăng mạnh và đội vận hành muốn biết có dữ liệu bị lộ giữa các tổ chức hay không.

Hãy đề xuất thiết kế:

1. Các **ranh giới tin cậy** từ browser tới storage và nơi cần phát security event.
2. Ba loại logs, metrics và traces tối thiểu để xác định nguyên nhân lưu lượng tăng.
3. Cách xác định actor, tenant, resource và worker executor mà không dựa vào trường do client gửi.
4. Event taxonomy phân biệt yêu cầu export, được cho phép, worker hoàn tất và người dùng tải file.
5. Quy tắc detection cho tình huống nhiều export, kết hợp với thay đổi quyền và lỗi tenant isolation.
6. Hành vi của hệ thống khi policy engine lỗi hoặc đường audit bắt buộc không khả dụng.
7. Giới hạn metric labels để tránh cardinality cao và các trường không nên ghi vì riêng tư.
8. Cách kiểm thử một lỗ hổng giả định mà API bị bỏ qua authorization nhưng vẫn trả 200.

### 23.1. Gợi ý lời giải

- Đặt tín hiệu tại identity service, gateway, policy engine, API, queue, worker, storage và collector health. Mỗi điểm phát chỉ mô tả điều nó có thể biết đáng tin.
- Dùng metric authorization_decisions_total và export_jobs_total theo outcome/action/resource_type; dùng structured security event có actor_id, tenant_id, operation_id, policy version; dùng trace để nối đường gọi và chẩn đoán latency.
- Ghi các event requested, authorization.allowed/denied, queued, completed/failed và downloaded với nguồn phù hợp; không suy luận download từ completed.
- Khi policy engine lỗi, mặc định từ chối nếu không xác minh được quyền. Với export nhạy cảm, cân nhắc hoãn/từ chối nếu không lưu bền event bắt buộc theo chính sách.
- Xây rule kết hợp export volume tăng, quyền mới được cấp, nhiều tài nguyên nhạy cảm và các dấu tenant mismatch. Điều tra bằng event và nguồn storage, tránh chặn nhầm export hợp lệ hàng loạt.
- Kiểm thử bỏ qua policy bằng cách tạo một đường gọi lỗi trong môi trường kiểm soát: công cụ đối soát giữa DB/storage changes và security events phải phát hiện chênh lệch coverage ngay cả khi metric deny không tăng.
- Bảo vệ telemetry bằng authenticated collector, hạn mức, RBAC, retention và phát hiện missing-source; tuyệt đối không ghi danh sách người học hoặc access token vào log.

## 24. Kết luận học thuật

Observability hỗ trợ security bằng cách làm cho **hành vi thực tế của hệ thống và hiệu quả của các cơ chế bảo vệ trở nên có thể kiểm chứng**. Logs giải thích sự kiện, metrics phát hiện xu hướng, traces liên kết chuỗi xử lý, còn security/audit events cung cấp ngữ nghĩa và bằng chứng phù hợp cho hành động rủi ro cao.

Một thiết kế tốt đặt instrumentation tại ranh giới tin cậy, xác minh danh tính trước khi gắn với sự kiện, phân biệt quyết định quyền với kết quả thực thi và bảo vệ pipeline telemetry như một tài sản nhạy cảm. Khả năng phát hiện, điều tra và phục hồi phải được xét ngay trong kiến trúc cùng với **least privilege, secure defaults, defense in depth và fail secure**.

Khi review một hệ thống, hãy chọn một tình huống tấn công cụ thể và tự hỏi: **Nếu điều này xảy ra ngày mai, tín hiệu nào sẽ xuất hiện, lấy từ đâu, đáng tin tới mức nào, mất bao lâu để phát hiện và ai sẽ hành động?** Nếu không trả lời được, đó là khoảng trống cần khép lại trước khi đưa hệ thống vào vận hành.
