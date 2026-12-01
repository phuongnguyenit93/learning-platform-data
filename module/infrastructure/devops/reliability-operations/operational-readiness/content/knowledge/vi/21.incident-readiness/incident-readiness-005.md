# Kiểm chứng thu thập bằng chứng và xác định phạm vi ảnh hưởng

Khi một cảnh báo production xuất hiện, nhóm vận hành thường phải trả lời hai câu hỏi trước khi chọn biện pháp xử lý: điều gì thực sự đã xảy ra và ai hoặc thành phần nào đang bị ảnh hưởng? Một dashboard đỏ chưa đủ để kết luận toàn bộ dịch vụ ngừng hoạt động; một vài request thành công cũng chưa chứng minh sự cố đã được giới hạn. Nếu nhóm chỉ dựa vào một log hoặc một giả thuyết ban đầu, họ có thể bỏ sót tác động, thực hiện mitigation sai phạm vi hoặc đóng incident khi dữ liệu và workflow vẫn chưa phục hồi.

**Thu thập và kiểm chứng bằng chứng** là quá trình tìm, bảo toàn, đối chiếu và đánh giá dữ liệu từ nhiều nguồn để xác định sự kiện, trình tự thời gian, nguyên nhân khả dĩ và mức độ tin cậy của kết luận. **Xác định phạm vi ảnh hưởng (impact scoping)** là việc xác định dịch vụ, operation, region, tenant, người dùng, dữ liệu và khoảng thời gian bị ảnh hưởng, đồng thời phân biệt phần đã xác nhận, phần có nguy cơ và phần chưa đủ dữ liệu để kết luận.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, năng lực này là nền tảng cho ứng phó sự cố và bàn giao production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và xử lý incident; vì vậy người trực cần biết thu thập bằng chứng có thể truy vết, xác định blast radius, cập nhật mức độ ảnh hưởng khi có dữ liệu mới và chứng minh recovery. Operational Readiness Review (ORR) cần xác nhận các nguồn dữ liệu, quyền truy cập, quy trình ghi nhận và kỹ năng điều tra đã được kiểm thử.

## 1. Mục tiêu của việc thu thập bằng chứng

Trong incident, bằng chứng cần giúp nhóm trả lời theo thứ tự:

1. Có sự cố thật hay chỉ là lỗi telemetry, cảnh báo sai hoặc thay đổi được dự kiến?
2. Sự cố bắt đầu khi nào, còn tiếp diễn không và diễn biến ra sao?
3. Hành vi hoặc cam kết nào của người dùng đang bị ảnh hưởng?
4. Service, operation, region, tenant, version hoặc dependency nào liên quan?
5. Dữ liệu hoặc giao dịch nào có thể bị mất, trùng, sai hoặc chưa hoàn tất?
6. Những thay đổi nào xảy ra gần thời điểm bắt đầu?
7. Giả thuyết nào được bằng chứng hỗ trợ hoặc bác bỏ?
8. Mitigation nào có thể giảm tác động mà không làm mất bằng chứng hoặc tạo lỗi thứ cấp?
9. Điều kiện nào chứng minh phạm vi đã được kiểm soát và dịch vụ đã phục hồi?

Không cần biết root cause hoàn chỉnh trước khi bắt đầu giảm tác động. Có thể hành động bảo vệ người dùng dựa trên triệu chứng đã xác nhận, trong khi tiếp tục điều tra nguyên nhân. Tuy nhiên, cần ghi rõ đâu là sự kiện đã quan sát, đâu là giả thuyết và đâu là quyết định dựa trên rủi ro.

### 1.1. Bằng chứng khác với giả thuyết

| Loại thông tin | Ví dụ | Cách ghi nhận |
|---|---|---|
| Sự kiện quan sát được | Tỷ lệ 5xx của `create_order` tăng từ 0,2% lên 8% trong 5 phút | Nguồn metric, query, filter và time range |
| Bản ghi cụ thể | Request có trace ID X kết thúc bằng timeout ở payment provider | Log/trace reference, timestamp và scope |
| Thay đổi đã xảy ra | Release `2026.12.01-rc3` được rollout lúc 10:04 UTC | Deployment event hoặc change record |
| Giả thuyết | Release mới làm tăng thời gian giữ database connection | Giả thuyết, bằng chứng hỗ trợ và bằng chứng còn thiếu |
| Kết luận tạm thời | Canary có regression rõ so với stable sau rollout | Mức confidence, phạm vi và điều kiện đánh giá lại |
| Quyết định | Pause rollout để ngăn mở rộng tác động | Người quyết định, thời điểm, lý do và expected result |

Không ghi giả thuyết thành root cause đã xác nhận. Khi bằng chứng thay đổi, cập nhật kết luận và giữ lịch sử quyết định để nhóm khác hiểu vì sao hướng điều tra được điều chỉnh.

### 1.2. Bằng chứng cần phục vụ hành động

Mỗi dữ liệu thu thập nên gắn với một câu hỏi hoặc quyết định: xác nhận impact, khoanh vùng, chọn mitigation, đánh giá rủi ro dữ liệu hoặc chứng minh recovery. Thu thập quá nhiều log không có mục tiêu có thể làm chậm incident response và tạo thêm rủi ro về quyền riêng tư.

## 2. Nguyên tắc thu thập bằng chứng trong incident

### 2.1. Bảo toàn trước khi thay đổi

Trước khi restart, redeploy, failover, replay hoặc xóa resource, hãy cân nhắc dữ liệu nào sẽ biến mất hoặc thay đổi sau thao tác. Ví dụ:

- Container restart có thể làm mất log cục bộ hoặc trạng thái process.
- Failover có thể thay đổi role và metric của primary/replica.
- Queue replay có thể thay đổi offset, delivery count và thứ tự message.
- Rollback có thể làm mất khả năng so sánh trực tiếp giữa hai version.
- Xóa pod hoặc node có thể làm mất ephemeral filesystem, process state và local diagnostics.

Nếu an toàn và được phép, thu thập các thông tin dễ mất trước: alert payload, current resource state, event timeline, process/runtime diagnostics, queue offset và log reference. Không trì hoãn biện pháp khẩn cấp cần thiết để bảo vệ người dùng hoặc dữ liệu; hãy ghi lại lý do khi phải thay đổi trước khi thu thập đầy đủ.

### 2.2. Thu thập theo thứ tự ưu tiên

Một trình tự tham khảo:

1. Ghi nhận alert/incident ID, người phát hiện, thời điểm và triệu chứng.
2. Lưu snapshot dashboard SLI, error rate, latency, traffic và saturation.
3. Ghi lại phạm vi service/operation/region/version đang bị ảnh hưởng.
4. Thu thập event deploy, config, failover, scaling và dependency change.
5. Lưu log/trace mẫu đại diện cùng query/filter đã dùng.
6. Kiểm tra data correctness, pending/unknown transaction, queue backlog và DLQ.
7. Thu thập diagnostics sâu hơn theo giả thuyết, nếu cần và được phép.
8. Ghi lại mitigation, kết quả trước/sau và phạm vi còn lại.

Thứ tự có thể thay đổi theo loại sự cố. Với security incident, cần tuân thủ quy trình bảo toàn chứng cứ và giới hạn truy cập của đội security; không tự ý truy cập hoặc sao chép dữ liệu vượt quyền.

### 2.3. Giữ nguyên nguồn và ngữ cảnh

Khi lưu một kết quả, ghi kèm:

- Nguồn hệ thống và môi trường.
- Query, filter, label và time range.
- Timestamp hiển thị cùng timezone.
- Người hoặc service identity đã truy vấn.
- Thời điểm truy xuất và nơi lưu reference.
- Sampling, retention hoặc giới hạn dữ liệu nếu có.
- Có redaction, aggregation hoặc biến đổi nào đã thực hiện không.

Một ảnh chụp màn hình không có filter hoặc thời gian có thể khó kiểm chứng. Ưu tiên lưu query/version và link đến dữ liệu có kiểm soát truy cập; dùng snapshot khi cần cố định trạng thái tại một thời điểm.

### 2.4. Không làm tăng blast radius khi điều tra

Tránh chạy query nặng trên database đang bão hòa, dump toàn bộ payload, tăng log verbosity không giới hạn hoặc replay message chỉ để tái hiện lỗi. Mọi thao tác chẩn đoán có thể tạo tải hoặc side effect cần có scope, giới hạn, owner và điều kiện dừng.

## 3. Các nguồn bằng chứng

Không một nguồn telemetry nào trả lời mọi câu hỏi. Kết hợp nhiều nguồn giúp kiểm chứng kết luận.

### 3.1. Metrics và SLI

Metrics giúp xác định xu hướng và mức độ trên toàn bộ traffic hoặc một phân đoạn.

Nhóm tín hiệu thường cần:

- Availability/success rate theo service và operation.
- Error rate theo error class/status.
- Latency p50/p95/p99 và timeout.
- Request/arrival/processing rate.
- Queue depth, oldest message age, consumer lag và DLQ.
- CPU, memory, GC, thread, connection pool, disk và network saturation.
- Database sessions, lock wait, replication lag và storage health.
- SLO/error budget burn rate.
- Telemetry pipeline health và ingest lag.

Khi dùng metric, ghi rõ aggregation và denominator. Tỷ lệ lỗi 50% trên 2 request không tương đương 50% trên 2 triệu request. Percentile trên sample rất nhỏ có thể không đại diện. Nếu traffic thấp, dùng số lượng tuyệt đối, cửa sổ dài hơn hoặc synthetic check bổ sung.

### 3.2. Logs

Structured logs giúp kiểm tra sự kiện cụ thể:

- Request bị từ chối hoặc timeout ở bước nào.
- Error class, status code và dependency response.
- Job/consumer đã nhận, xử lý, retry hoặc đưa message vào DLQ.
- Config revision hoặc feature flag được nạp.
- Authentication/authorization failure.
- Business validation và reconciliation result.

Log cần có timestamp, service/version, environment, operation và correlation context phù hợp. Không coi một log `ERROR` là bằng chứng toàn dịch vụ bị lỗi; phải đặt nó trong volume, tỷ lệ và phạm vi liên quan.

### 3.3. Distributed traces

Trace giúp thấy đường đi của một request qua gateway, application, database, broker và external provider. Nó có thể chỉ ra span nào chậm, retry xuất hiện ở đâu hoặc context bị mất tại boundary nào.

Trace thường có sampling. Vì vậy:

- Không dùng số trace thu được làm tổng request.
- Ghi sampling policy và tỷ lệ giữ nếu biết.
- Dùng metrics để định lượng impact, trace để điều tra đường đi cụ thể.
- Ưu tiên trace lỗi/latency cao theo policy có kiểm soát.
- Liên kết producer/consumer hoặc workflow bất đồng bộ bằng trace context và correlation reference.

### 3.4. Events và change records

Event timeline có thể gồm:

- Deployment bắt đầu/kết thúc và version theo cohort.
- Config/secret/feature flag revision.
- Scaling, restart, node replacement và failover.
- Schema migration, data backfill và queue replay.
- Network, DNS, certificate hoặc identity change.
- Maintenance window, provider incident và quota change.
- Alert state, acknowledgement, mitigation và incident update.

Thời điểm thay đổi gần lúc sự cố bắt đầu là manh mối, không tự chứng minh nguyên nhân. Cần đối chiếu phạm vi thay đổi với phạm vi lỗi và bằng chứng kỹ thuật.

### 3.5. Audit và dữ liệu nghiệp vụ

Audit log có thể cho biết ai đã thay đổi quyền, cấu hình hoặc resource. Business records giúp xác định giao dịch nào thành công, pending, duplicate hoặc không nhất quán.

Với giao dịch quan trọng, dùng business reference an toàn, provider reference, idempotency key hoặc reconciliation record để xác minh trạng thái. Không suy luận giao dịch thất bại chỉ từ HTTP timeout; provider có thể đã commit trước khi response bị mất.

### 3.6. Synthetic checks và báo cáo người dùng

Synthetic check giúp xác nhận một luồng quan trọng từ góc nhìn bên ngoài. Báo cáo từ customer support hoặc người dùng có thể phát hiện impact chưa được telemetry nội bộ phân đoạn.

Kiểm tra:

- Synthetic probe có cùng region, network path và identity với người dùng mục tiêu không.
- Có lỗi do test account hoặc test data riêng không.
- Báo cáo người dùng có timestamp, operation, region và symptom đủ để đối chiếu không.
- Có thể liên kết nhiều báo cáo thành một failure pattern không.

Synthetic success không chứng minh mọi tenant hoặc region đều khỏe; synthetic failure cũng cần loại trừ lỗi riêng của probe.

## 4. Đánh giá chất lượng bằng chứng

Một kết luận chỉ đáng tin khi nguồn dữ liệu đủ chất lượng cho câu hỏi đang xét.

| Tiêu chí | Câu hỏi kiểm tra | Rủi ro nếu không đạt |
|---|---|---|
| Provenance | Dữ liệu đến từ hệ thống nào, ai truy vấn, query nào? | Không thể tái tạo hoặc kiểm chứng |
| Completeness | Có thiếu instance, region, tenant hoặc thời gian không? | Đánh giá thiếu phạm vi |
| Freshness | Dữ liệu trễ bao lâu so với sự kiện? | Kết luận dựa trên trạng thái cũ |
| Accuracy | Metric/log có đúng semantics và đơn vị không? | Đếm sai lỗi hoặc thời gian |
| Representativeness | Sample có đại diện cho traffic/segment cần đánh giá không? | Suy rộng từ mẫu nhỏ |
| Integrity | Dữ liệu có bị sửa hoặc mất dấu nguồn không? | Khó tin cậy evidence |
| Accessibility | Người có vai trò phù hợp có thể truy cập không? | Handoff bị gián đoạn |
| Privacy | Có chứa dữ liệu nhạy cảm vượt mức cần thiết không? | Tăng rủi ro bảo mật và tuân thủ |

### 4.1. Telemetry gap không đồng nghĩa không có impact

Nếu log pipeline ngừng ingest hoặc exporter mất kết nối, dashboard có thể trống. Trạng thái đó là `unknown`, không phải `healthy`. Kiểm tra telemetry health, heartbeat, dropped data, collector backlog và nguồn độc lập như synthetic checks.

Phân biệt rõ:

- `HEALTHY`: có đủ bằng chứng phù hợp cho thấy hành vi nằm trong guardrail.
- `IMPACTED`: có bằng chứng xác nhận hành vi hoặc dữ liệu bị ảnh hưởng.
- `AT_RISK`: chưa có impact xác nhận nhưng có dependency hoặc điều kiện có thể lan rộng.
- `UNKNOWN`: dữ liệu thiếu, trễ hoặc không đủ để kết luận.
- `NOT_APPLICABLE`: thành phần không thuộc phạm vi incident đã xác định.

Không gán `HEALTHY` cho một region/tenant chỉ vì không thấy alert nếu telemetry của vùng đó không hoạt động.

### 4.2. Kiểm tra tính đại diện của sample

Khi lấy mẫu log/trace, hãy hỏi:

- Sampling là head hay tail sampling?
- Có ưu tiên lỗi hoặc latency cao không?
- Có bỏ qua traffic của tenant/region cụ thể không?
- Có giới hạn retention hoặc ingest drop trong incident không?
- Sample có tập trung vào một instance hoặc một client version không?

Không suy rộng tỷ lệ từ sample thiên lệch mà không nêu giới hạn. Dùng metrics aggregate để định lượng tổng thể và chọn trace mẫu cho chẩn đoán.

### 4.3. Kiểm tra đồng hồ và timestamp

Hệ thống phân tán có thể lệch đồng hồ. Khi dựng timeline:

- Chuẩn hóa instant về UTC để so sánh xuyên hệ thống.
- Giữ local timezone/offset gốc nếu có ý nghĩa nghiệp vụ.
- Phân biệt event time, ingest time, processing time và query time.
- Ghi nhận clock skew hoặc độ không chắc chắn của timestamp.
- Không kết luận quan hệ nhân quả chỉ từ thứ tự timestamp nếu độ lệch đồng hồ lớn hơn khoảng cách sự kiện.

## 5. Bảo toàn và quản lý evidence

### 5.1. Evidence register

Mỗi bằng chứng nên có một record để người khác biết nó là gì và tìm lại ở đâu.

| Trường | Nội dung |
|---|---|
| Evidence ID | Định danh duy nhất trong incident |
| Incident ID | Incident liên quan |
| Source | Metrics/logs/traces/events/audit/business record |
| Scope | Service, operation, region, tenant, version hoặc resource |
| Time range | Khoảng thời gian và timezone |
| Query/reference | Query, link hoặc vị trí lưu |
| Collected by | Actor/service identity đã thu thập |
| Collected at | Thời điểm truy xuất |
| Transformations | Aggregation, redaction, export hoặc sampling |
| Integrity | Hash/checksum hoặc version/reference nếu phù hợp |
| Access classification | Nhóm được phép truy cập |
| Limitation | Sampling, missing data, retention hoặc clock uncertainty |

### 5.2. Chain of custody và integrity

Với incident cần điều tra bảo mật, pháp lý hoặc dữ liệu nhạy cảm, tuân thủ quy trình evidence handling của tổ chức. Có thể cần:

- Lưu bản gốc hoặc reference bất biến theo policy.
- Ghi actor, timestamp, nguồn và mọi lần chuyển giao.
- Tính checksum/hash cho artifact được export khi quy trình yêu cầu.
- Giới hạn quyền đọc, tải xuống và chia sẻ.
- Lưu audit truy cập và thời hạn retention.
- Không chỉnh sửa bản gốc; tạo bản đã redaction riêng và ghi rõ phép biến đổi.

Không phải mọi incident vận hành đều cần quy trình forensic đầy đủ. Incident Commander phối hợp security/legal khi có dấu hiệu xâm nhập, dữ liệu nhạy cảm hoặc yêu cầu bảo toàn chứng cứ đặc biệt.

### 5.3. Bảo vệ dữ liệu nhạy cảm

Evidence có thể chứa email, địa chỉ IP, access token, session cookie, payment reference, payload nghiệp vụ hoặc dữ liệu cá nhân. Chỉ thu thập trường cần thiết; mask/tokenize dữ liệu; không gửi raw payload vào chat công khai hoặc incident channel có quyền quá rộng.

Không đưa secret vào incident timeline, screenshot, YAML report hoặc ticket. Dùng secure reference đến hệ thống có RBAC. Khi chia sẻ với vendor, chỉ cung cấp dữ liệu đã được tổ chức phê duyệt và loại bỏ thông tin không cần thiết.

### 5.4. Retention và cleanup

Giữ evidence theo policy của tổ chức, loại dữ liệu và yêu cầu điều tra. Không tự xóa log hoặc snapshot trong lúc incident đang mở. Sau incident, xử lý dữ liệu tạm theo retention/cleanup policy và giữ lại reference cần thiết cho post-incident review.

## 6. Xây dựng timeline sự cố

Timeline giúp nhóm hiểu diễn biến, so sánh thay đổi và tránh tranh luận dựa trên trí nhớ.

### 6.1. Các mốc nên ghi

- `T0`: sự kiện hoặc dấu hiệu đầu tiên được quan sát.
- Alert created/firing và notification delivered.
- On-call acknowledged và Incident Commander được chỉ định.
- Impact scope được xác nhận hoặc mở rộng.
- Các deployment/config/feature flag/failover liên quan.
- Giả thuyết được đưa ra, kiểm tra và bác bỏ/xác nhận.
- Mitigation bắt đầu/kết thúc.
- SLI và business workflow bắt đầu phục hồi.
- Backlog/data reconciliation hoàn tất.
- Incident de-escalated/closed và handoff.

### 6.2. Phân biệt thời điểm sự kiện và thời điểm phát hiện

Sự cố có thể bắt đầu trước khi alert firing. Ghi riêng:

- Thời điểm sự kiện thực tế nếu xác định được.
- Thời điểm telemetry ghi nhận.
- Thời điểm hệ thống ingest/index dữ liệu.
- Thời điểm người vận hành nhìn thấy.
- Thời điểm người trực acknowledge.

Điều này giúp đo detection latency và alert delivery latency chính xác hơn. Nếu không biết `T0`, ghi khoảng ước lượng và evidence dùng để ước lượng.

### 6.3. Decision log

Với mỗi quyết định quan trọng, ghi:

- Quyết định và phạm vi.
- Người có thẩm quyền đưa ra.
- Thời điểm và incident severity.
- Bằng chứng đã xem.
- Giả định/rủi ro còn lại.
- Expected result và điều kiện dừng.
- Kết quả sau khi thực hiện.

Decision log giúp người tiếp nhận ca trực biết vì sao đã pause rollout, chuyển traffic hoặc tạm dừng job, thay vì lặp lại một hành động đã được cân nhắc.

## 7. Xác định phạm vi ảnh hưởng

Impact scoping cần mô tả cả chiều ngang (thành phần/người dùng nào) và chiều dọc (mức độ, thời gian, dữ liệu và workflow bị ảnh hưởng).

### 7.1. Các chiều phân đoạn chính

| Chiều | Câu hỏi |
|---|---|
| Service | Service nào bị ảnh hưởng trực tiếp hoặc gián tiếp? |
| Operation/API | Endpoint hoặc workflow nào lỗi/chậm? |
| Region/zone | Một region, zone hay toàn bộ deployment? |
| Tenant/customer segment | Tenant hoặc nhóm người dùng nào bị ảnh hưởng? |
| Version/cohort | Chỉ canary, một release hay tất cả version? |
| Instance/node | Một replica, một node pool hay nhiều cluster? |
| Dependency | Database, broker, provider, identity hoặc network nào liên quan? |
| Time | Bắt đầu/kết thúc trong khoảng nào? Có gián đoạn từng đợt không? |
| Data | Record, event, transaction hoặc partition nào có nguy cơ? |
| Workflow | Bước nào hoàn tất, pending, duplicate hoặc unknown? |

Chỉ dùng dimension thực sự có dữ liệu và được phép truy cập. Với tenant/user identity, ưu tiên nhóm hoặc tokenized reference; không đưa danh sách định danh cá nhân vào dashboard/alert nếu không cần thiết.

### 7.2. Phân biệt direct impact và dependency risk

- **Directly impacted:** có bằng chứng operation hoặc dữ liệu của đối tượng bị lỗi/sai/chậm.
- **Potentially impacted:** phụ thuộc vào thành phần lỗi hoặc nằm trong phạm vi chưa thể xác minh.
- **At risk:** hiện chưa thấy lỗi nhưng có điều kiện có thể dẫn đến tác động, ví dụ backlog đang tăng.
- **Confirmed unaffected:** đã kiểm tra bằng nguồn đủ tin cậy và không thấy tác động trong khoảng xác định.
- **Unknown:** thiếu telemetry, coverage hoặc evidence để kết luận.

Không gọi một tenant “unaffected” chỉ vì không có ticket khi log của tenant đó không được thu thập.

### 7.3. Xác định blast radius qua dependency graph

Vẽ hoặc tham chiếu dependency graph để hiểu sự cố có thể lan theo hướng nào.

```mermaid
flowchart TD
    U[User checkout] --> E[Edge/API Gateway]
    E --> O[Order API]
    O --> D[(Order Database)]
    O --> P[Payment Provider]
    O --> Q[Message Broker]
    Q --> W[Notification Worker]
    W --> N[Notification Provider]
```

Nếu payment provider timeout, checkout có thể bị ảnh hưởng trực tiếp; notification worker có thể vẫn hoạt động. Nếu broker bị lỗi, order creation có thể thành công nhưng workflow hậu xử lý bị trễ. Dependency graph cần được đối chiếu với telemetry và kiến trúc thực tế, vì trace tự động có thể bỏ sót scheduled jobs, backup, secret rotation hoặc luồng ít xảy ra.

### 7.4. Phân biệt phạm vi lỗi và phạm vi cảnh báo

Một alert có thể group nhiều replica; một service có thể phát nhiều alert cho cùng failure domain. Không đếm số alert làm số service bị ảnh hưởng. Hãy deduplicate theo incident/failure domain và xác minh bằng service/operation/tenant evidence.

## 8. Định lượng mức độ ảnh hưởng

Impact scoping nên đưa ra con số có mẫu số và giới hạn rõ.

### 8.1. Số lượng và tỷ lệ

Ví dụ báo cáo:

- 1 trong 3 region có lỗi xác nhận.
- 2 trong 8 operation critical có success rate dưới SLO.
- 6,4% request `create_order` trong 15 phút bị lỗi.
- 420 transaction đang ở trạng thái `UNKNOWN` cần reconciliation.
- 18.000 message có oldest age vượt deadline.

Khi nêu tỷ lệ, ghi mẫu số, cửa sổ, filter và nguồn. Nếu chỉ có sample, ghi đó là sample và không khẳng định là tỷ lệ toàn bộ.

### 8.2. User/customer impact

Đếm người dùng/tenant bị ảnh hưởng chỉ khi có định nghĩa và dữ liệu hợp lệ. Một user có thể tạo nhiều request; một request có thể thuộc một workflow có nhiều bước. Phân biệt:

- Số request lỗi.
- Số workflow không hoàn tất.
- Số transaction có trạng thái chưa rõ.
- Số user/tenant duy nhất bị ảnh hưởng.
- Số người có nguy cơ bị ảnh hưởng do backlog/dependency.

Không cộng các con số khác đơn vị vào một tổng duy nhất.

### 8.3. Duration và recurrence

Ghi thời gian tác động liên tục và các khoảng gián đoạn. Một service có thể phục hồi rồi lỗi lại. Dùng timeline để phân biệt một incident kéo dài với nhiều đợt tác động.

### 8.4. Business impact

Khi có thể, mô tả tác động bằng outcome nghiệp vụ:

- Giao dịch không hoàn tất hoặc ở trạng thái unknown.
- Báo cáo/dữ liệu chậm hơn deadline.
- Thông báo không được gửi trước thời điểm yêu cầu.
- Đơn hàng được tạo nhưng downstream workflow chưa chạy.
- Người dùng không thể thực hiện một hành động critical.

Không tự suy ra thiệt hại tài chính hoặc số khách hàng nếu chưa có dữ liệu và domain owner xác nhận.

## 9. Đối chiếu theo thời gian và thay đổi gần nhất

Thay đổi gần `T0` là một hướng điều tra quan trọng nhưng cần xác minh phạm vi.

### 9.1. Thu thập change timeline

Kiểm tra:

- Release/version theo từng region, instance và cohort.
- Config/secret/feature flag revision.
- Database migration và index change.
- Network/DNS/TLS/firewall/routing change.
- Autoscaling, node replacement và capacity change.
- Dependency/provider incident hoặc quota change.
- Scheduled job, batch, backfill hoặc replay.

### 9.2. So sánh cohort

Nếu có canary/stable, so sánh cùng operation, region, traffic class và cửa sổ. Không so canary traffic thấp vào giờ yên tĩnh với stable traffic peak. Cần kiểm tra workload mix và dữ liệu đầu vào tương đương.

### 9.3. Tương quan không phải nhân quả

Một release xảy ra trước sự cố có thể chỉ trùng thời điểm. Để củng cố giả thuyết:

- Error fingerprint hoặc latency regression xuất hiện ở version mới.
- Cohort stable không có cùng mức suy giảm trong điều kiện tương đương.
- Trace/log chỉ ra path mới hoặc hành vi thay đổi.
- Rollback/pause làm tín hiệu cải thiện theo dự đoán, nếu thao tác an toàn và đã được phê duyệt.
- Các giả thuyết khác như provider outage hoặc traffic spike được kiểm tra.

Rollback response có thể hỗ trợ giả thuyết nhưng không tự chứng minh root cause nếu đồng thời có thay đổi khác.

## 10. Điều tra dữ liệu và tính đúng đắn nghiệp vụ

Availability và latency tốt không bảo đảm dữ liệu đúng. Incident có thể làm mất, trùng, sai thứ tự hoặc trì hoãn record mà dashboard kỹ thuật vẫn xanh.

### 10.1. Phân loại trạng thái giao dịch

Với workflow quan trọng, xác định:

- `SUCCEEDED`: có bằng chứng commit/hoàn tất.
- `FAILED`: có bằng chứng thao tác không commit và có thể retry theo policy.
- `PENDING`: đang xử lý trong giới hạn thời gian.
- `UNKNOWN`: timeout hoặc mất response khiến không rõ side effect đã xảy ra chưa.
- `DUPLICATE`: nhiều side effect cho cùng logical operation.
- `INCONSISTENT`: các hệ thống liên quan có trạng thái không khớp.

Không chuyển `UNKNOWN` thành `FAILED` chỉ để retry. Tra cứu provider reference, idempotency key, outbox/inbox, ledger hoặc source of truth trước.

### 10.2. Reconciliation

Reconciliation giúp so sánh các nguồn độc lập:

- Application transaction record.
- Database ledger/source of truth.
- Message broker publish/consume state.
- External provider transaction status.
- Downstream projection hoặc report.

Định nghĩa key đối chiếu, khoảng thời gian, trạng thái expected và cách xử lý mismatch. Lưu kết quả và số record được kiểm tra; không chỉ ghi “đã đối soát”.

### 10.3. Watermark và dữ liệu đến muộn

Với pipeline bất đồng bộ, kiểm tra event time, processing time, watermark, oldest message age và allowed lateness. Một báo cáo có thể đang thiếu dữ liệu dù job đã báo thành công. Cần xác định kỳ nào chưa final và có cần backfill/correction không.

## 11. Đánh giá giả thuyết và mức confidence

Incident thường có nhiều giả thuyết cùng lúc. Dùng bảng giả thuyết để tránh tập trung quá sớm vào một nguyên nhân.

| Giả thuyết | Bằng chứng hỗ trợ | Bằng chứng phản bác/còn thiếu | Confidence | Bước tiếp theo |
|---|---|---|---|---|
| Release mới gây regression | Canary error rate tăng ngay sau rollout | Chưa kiểm tra stable cùng workload | Medium | So sánh cohort và trace |
| Database bão hòa | Pool pending và lock wait tăng | DB CPU còn thấp, cần xem query/lock | Low–Medium | Kiểm tra active sessions và query |
| Provider timeout | Trace có upstream timeout | Chưa đối chiếu provider request status | Medium | Tra cứu provider reference |
| Telemetry pipeline bị trễ | Dashboard ingest lag tăng | Synthetic probe cũng báo lỗi | Low | Đối chiếu nguồn độc lập |

### 11.1. Dùng confidence nhất quán

Có thể dùng quy ước:

- **Low:** một tín hiệu gián tiếp hoặc dữ liệu chưa đủ.
- **Medium:** nhiều nguồn phù hợp nhưng còn giả thuyết cạnh tranh hoặc thiếu coverage.
- **High:** nhiều nguồn độc lập xác nhận, phạm vi và timeline nhất quán, các giải thích thay thế quan trọng đã được kiểm tra.

Đây là quy ước giao tiếp, không phải xác suất thống kê. Ghi rõ bằng chứng và giới hạn thay vì chỉ gắn nhãn confidence.

### 11.2. Không đợi root cause để xác định impact

Nhóm có thể xác nhận “checkout tại region A bị lỗi 8%” với confidence cao dù root cause vẫn unknown. Impact và cause là hai kết luận riêng. Điều này cho phép chọn mitigation theo tác động trong khi tiếp tục điều tra.

## 12. Phối hợp nhóm và phân công thu thập

Thu thập evidence cần có điều phối để tránh nhiều người chạy query trùng, thay đổi cùng resource hoặc đưa ra kết luận mâu thuẫn.

### 12.1. Vai trò

- **Incident Commander (IC):** giữ mục tiêu, ưu tiên, phạm vi hiện tại và quyết định escalation.
- **Technical Lead:** điều phối giả thuyết và các luồng điều tra kỹ thuật.
- **Evidence/Scribe:** duy trì timeline, evidence register, decision log và trạng thái dữ liệu.
- **Service Owner:** giải thích semantics service, SLI và dependency.
- **Domain/Data Owner:** xác nhận business impact, correctness và reconciliation.
- **Security/Privacy:** hướng dẫn khi evidence có dữ liệu nhạy cảm hoặc dấu hiệu compromise.
- **Operators/On-call:** thực hiện query/runbook trong phạm vi được giao và báo kết quả.

Với incident nhỏ, một người có thể giữ nhiều vai trò. Khi incident lớn, tách người điều tra khỏi người ghi nhận và điều phối để tránh mất timeline.

### 12.2. Giao nhiệm vụ thu thập rõ ràng

Mỗi work item cần nêu:

- Câu hỏi cần trả lời.
- Phạm vi và time range.
- Nguồn cần kiểm tra.
- Người chịu trách nhiệm.
- Thời hạn cập nhật.
- Evidence cần trả về.
- Thao tác có thể gây side effect hay không.

Ví dụ: “Database owner kiểm tra lock wait và active sessions của cluster region A trong 10:00–10:20 UTC, chỉ dùng query read-only; trả về query reference, timestamp và giới hạn coverage”.

### 12.3. Handoff giữa ca trực

Handoff cần chuyển:

- Impact scope hiện tại và phần unknown.
- Timeline và T0 ước lượng.
- Evidence register và link có quyền truy cập.
- Giả thuyết, confidence và bước điều tra tiếp.
- Mitigation đã thực hiện và kết quả.
- Decision/approval đang có hiệu lực.
- Data reconciliation hoặc backlog còn lại.
- Owner và deadline của từng việc.

Không chỉ chuyển một đoạn chat dài. Người nhận cần biết trạng thái hiện tại, điều gì đã được xác nhận và hành động tiếp theo an toàn.

## 13. Từ bằng chứng đến quyết định containment/mitigation

Evidence phục vụ hành động giảm tác động. Cần cân nhắc lợi ích và rủi ro của mỗi lựa chọn.

| Hành động | Bằng chứng cần trước khi thực hiện | Rủi ro cần xem |
|---|---|---|
| Pause rollout | Regression theo version/cohort hoặc guardrail breach | Giữ nguyên trạng thái lỗi nhưng ngăn mở rộng |
| Rollback | Version liên quan, compatibility của schema/data và rollback plan | Rollback có thể không đảo ngược migration |
| Disable feature | Feature flag scope, dependency và fallback behavior | Workflow có thể chuyển sang degraded mode |
| Reduce producer/load | Arrival rate, queue age và downstream capacity | Tác động đến deadline/tenant priority |
| Scale workers | Processing bottleneck và downstream headroom | Có thể làm DB/provider quá tải |
| Failover | Health, replication lag, consistency và runbook | Split brain, data loss hoặc capacity mismatch |
| Replay/backfill | Commit state, idempotency, data window và dedup | Duplicate side effect hoặc tải đột biến |
| Revoke credential | Identity, scope, evidence compromise và dependency | Có thể làm gián đoạn workload hợp lệ |

Không phải lúc nào cũng cần root cause hoàn chỉnh để containment. Nhưng hành động high-impact cần precondition, approver và stop condition theo policy.

## 14. Xác minh recovery và phạm vi còn lại

Một alert chuyển sang resolved chỉ chứng minh điều kiện rule không còn firing. Nó không tự chứng minh mọi workflow, dữ liệu hoặc tenant đã phục hồi.

### 14.1. Recovery evidence

Kiểm tra:

- SLI availability, latency, completion, freshness và correctness trở lại guardrail.
- Tín hiệu được đánh giá trên cửa sổ đủ dài và sample đủ đại diện.
- Queue backlog và oldest age được drain hoặc có kế hoạch rõ.
- Pending/unknown transaction được reconciliation.
- DLQ, retry và duplicate count không còn tăng bất thường.
- Dependency, replica và resource capacity ổn định.
- Các region/tenant/version từng bị ảnh hưởng được kiểm tra lại.
- Telemetry pipeline healthy và dữ liệu mới đã đến.

### 14.2. Phân biệt recovery kỹ thuật và recovery nghiệp vụ

API có thể trả 200 trở lại trong khi transaction trước đó vẫn pending hoặc report còn thiếu dữ liệu. Ghi riêng:

- Service restored: request path hoạt động lại.
- Workflow restored: quy trình nghiệp vụ hoàn tất đúng.
- Data reconciled: dữ liệu đã được đối chiếu/sửa theo policy.
- Backlog cleared: công việc tồn đọng đã xử lý hoặc được phân loại.
- Customer impact closed: tác động còn lại đã được xử lý hoặc thông báo.

### 14.3. Theo dõi sau mitigation

Chọn một observation window phù hợp với traffic và SLO. Theo dõi lỗi tái xuất hiện, retry storm, reconnect storm, backlog và tác động phụ. Không đóng incident ngay khi metric vừa chạm ngưỡng tốt trong một phút nếu sự cố có chu kỳ hoặc workload có độ trễ dài.

## 15. Ví dụ thực hành: checkout timeout và payment ở trạng thái không rõ

Giả sử alert báo tỷ lệ timeout của checkout tăng. Một số request từ client nhận timeout, nhưng chưa rõ payment provider đã ghi nhận giao dịch hay chưa.

### 15.1. Bằng chứng ban đầu

| Nguồn | Quan sát | Ý nghĩa |
|---|---|---|
| Checkout SLI | Timeout tăng ở `create_checkout` tại region A | Xác nhận impact ở operation |
| Trace | Span gọi payment provider kéo dài rồi timeout | Dependency có liên quan |
| Application log | Một số request có provider request reference nhưng không có final response | Trạng thái giao dịch có thể unknown |
| Provider status | Một phần reference đã được provider ghi nhận thành công | Không được retry như giao dịch thất bại |
| Queue metric | Payment reconciliation queue tăng | Có backlog cần theo dõi |
| Release event | Release mới được triển khai ở một cohort trước khi lỗi tăng | Manh mối cần so sánh, chưa phải kết luận |

### 15.2. Xác định phạm vi

- Service: checkout API và payment integration.
- Operation: `create_checkout`.
- Region: region A đã xác nhận; region B cần kiểm tra độc lập.
- Version: cohort mới có tỷ lệ timeout cao hơn stable trong cùng cửa sổ.
- Transactions: phân loại thành success, failed, pending và unknown theo provider reference.
- Users/tenants: chỉ báo số lượng từ dữ liệu đã đối chiếu; không suy ra từ số request.

### 15.3. Quyết định và điều tra

IC có thể pause rollout để ngăn mở rộng cohort lỗi. Payment owner đối chiếu provider reference và idempotency key; application owner kiểm tra trace, connection pool và release diff; data owner xác nhận ledger. Không replay hoặc gửi lại payment cho transaction `UNKNOWN` trước khi reconciliation.

### 15.4. Xác minh phục hồi

Kiểm tra checkout SLI theo region/version, payment completion, unknown transaction count, reconciliation backlog và duplicate charge invariant. Chỉ kết luận customer impact đã đóng khi các transaction liên quan có trạng thái xác định và quy trình xử lý ngoại lệ đã có owner.

## 16. Ví dụ thực hành: queue backlog sau khi worker dừng

Một worker không xử lý message trong 25 phút. Dashboard cho thấy queue depth tăng, nhưng một phần message có thể đã được xử lý trước khi worker mất heartbeat.

Thu thập:

1. Consumer group, partition và offset tại thời điểm bắt đầu.
2. Arrival rate, processing rate, oldest message age và DLQ.
3. Worker logs, restart events và release version.
4. Database/provider health và rate limit.
5. Execution ledger hoặc idempotency record cho message đang xử lý.
6. Business completion SLI và deadline của message.

Phạm vi cần phân biệt message chưa được nhận, đã nhận nhưng chưa commit, đã commit nhưng chưa ack và message đã vào DLQ. Khi resume consumer, dùng idempotency và checkpoint; không replay toàn bộ queue chỉ vì depth cao.

## 17. Mẫu evidence register và impact assessment

Mẫu dưới đây là cấu trúc tham khảo để duy trì evidence và scope trong incident.

```yaml
incident_assessment:
  incident_id: "INC-[identifier]"
  status: INVESTIGATING
  assessed_at: "[UTC timestamp]"
  coordinator: "[incident commander role/team]"
  timeline:
    first_observed_at: "[UTC timestamp or unknown]"
    alert_fired_at: "[UTC timestamp]"
    acknowledged_at: "[UTC timestamp]"
    impact_window_start: "[UTC timestamp]"
  impact:
    services:
      - service: checkout-api
        operations: [create_checkout]
        regions:
          - region-a
        versions:
          - "[affected version/cohort]"
        state: IMPACTED
        evidence_ids: [EV-001, EV-002]
    tenants:
      state: UNKNOWN
      count: null
      reason: "Tenant-level coverage not yet verified"
    data:
      state: AT_RISK
      categories: [pending_payment, unknown_payment]
  hypotheses:
    - id: H-001
      statement: "New release increases provider request latency"
      confidence: MEDIUM
      supporting_evidence: [EV-002, EV-003]
      missing_evidence: [provider_status_comparison]
      next_action: "Compare provider references by version and time window"
  decisions:
    - at: "[UTC timestamp]"
      action: "Pause rollout"
      authority: "[approver/IC role]"
      reason: "Canary SLI regression"
      expected_result: "Prevent expansion of affected cohort"
  recovery:
    service_restored: false
    data_reconciled: false
    backlog_cleared: false

evidence_register:
  - id: EV-001
    source: metrics
    reference: "[dashboard/query reference]"
    scope: "checkout-api / create_checkout / region-a"
    time_range: "[start,end] UTC"
    collected_at: "[UTC timestamp]"
    collected_by: "[actor/team]"
    limitation: "[sample/coverage/freshness limitation]"
    classification: "internal"
```

Không đưa thông tin cá nhân, token hoặc payload nhạy cảm vào mẫu. Dùng secure reference đến hệ thống evidence có RBAC. Các trạng thái và trường cần được điều chỉnh theo incident management system của tổ chức.

## 18. Mẫu báo cáo phạm vi ảnh hưởng

Một impact statement ngắn cần có thời gian, phạm vi, mức độ, bằng chứng và phần chưa rõ.

```text
Incident: INC-[id]
As of: [UTC timestamp]

Confirmed impact:
- Service/operation: [name]
- Region/version: [scope]
- Impact window: [start - current/end]
- User/workflow symptom: [observable outcome]
- Quantification: [count/rate + denominator + query reference]

Potentially impacted:
- [dependency/tenant/region] because [evidence or dependency relationship]

Confirmed unaffected:
- [scope] checked using [source and time window]

Unknown:
- [scope/data] because [telemetry or reconciliation gap]

Data integrity:
- [success/failed/pending/unknown/duplicate/inconsistent counts]

Current hypothesis:
- [statement + confidence + supporting/missing evidence]

Actions and decisions:
- [action, owner, timestamp, expected result]

Next update:
- [owner and time]
```

Impact statement phải cập nhật khi phạm vi thay đổi. Giữ các phiên bản hoặc timestamp update để stakeholder không dùng nhầm con số cũ.

## 19. Runbook thu thập bằng chứng và xác định phạm vi

### 19.1. Bước xác nhận

1. Lấy alert/incident ID, summary, severity và thời điểm phát hiện.
2. Xác nhận đúng service, environment và operation.
3. Kiểm tra telemetry freshness và nguồn độc lập.
4. Xác định SLI/guardrail đang vi phạm và cửa sổ đo.
5. Tạo evidence register và timeline ban đầu.

### 19.2. Bước mở rộng phạm vi

1. Phân đoạn theo region/zone, version/cohort, operation và dependency.
2. Kiểm tra tenant/workload class bằng dimension an toàn.
3. Đối chiếu alert group với metric và request/workflow evidence.
4. Xác định direct impact, potential impact, at risk và unknown.
5. Kiểm tra data correctness, pending/unknown transaction và backlog.
6. So sánh change timeline và các failure domain liên quan.

### 19.3. Bước bảo toàn và kết luận

1. Lưu query/reference và snapshot cần thiết.
2. Mask dữ liệu nhạy cảm và giới hạn quyền truy cập.
3. Ghi giả thuyết, confidence và bằng chứng thiếu.
4. Cập nhật impact statement và giao workstream tiếp theo.
5. Ghi decision log trước/sau mitigation.
6. Xác minh SLI, workflow, data và backlog khi recovery.
7. Chuyển giao evidence và phần unknown cho ca trực tiếp theo.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dựa vào một dashboard | Bỏ sót region, tenant hoặc workflow khác | Đối chiếu nhiều nguồn và phân đoạn |
| Nhầm telemetry gap với healthy | Kết luận sai rằng không có impact | Theo dõi freshness, dropped data và synthetic probe |
| Dùng log sample để tính tỷ lệ tổng | Định lượng sai do sampling | Dùng metric aggregate cho tỷ lệ, trace/log để chẩn đoán |
| Không ghi query/time range | Evidence không thể tái tạo | Lưu query, filter, timezone và collected_at |
| Gộp event time và processing time | Timeline và business window sai | Ghi riêng các loại timestamp |
| Coi thay đổi gần nhất là root cause | Điều tra thiên lệch | Dùng giả thuyết và kiểm tra giải thích thay thế |
| Đếm alert thay cho phạm vi impact | Phóng đại hoặc đánh giá thiếu số service | Deduplicate theo failure domain và xác minh SLI |
| Gọi tenant không có log là unaffected | Bỏ sót nhóm người dùng | Đánh dấu unknown nếu coverage không đủ |
| Retry giao dịch unknown | Duplicate charge hoặc side effect | Reconcile provider/source of truth trước |
| Restart trước khi bảo toàn evidence | Mất process state và dữ liệu chẩn đoán | Thu thập volatile evidence nếu an toàn |
| Chia sẻ raw payload trong chat | Rò rỉ dữ liệu nhạy cảm | Mask và dùng secure reference |
| Đóng incident khi alert clear | Workflow/backlog/dữ liệu vẫn chưa phục hồi | Xác minh service, business và data recovery riêng |

## 21. Checklist ORR cho evidence và impact scoping

Reviewer cần xác nhận:

1. On-call có quyền truy cập metrics, logs, traces, events, audit và business evidence cần thiết.
2. Các nguồn có service/version/environment identity và timestamp nhất quán.
3. Telemetry health, freshness, completeness và sampling limitation được quan sát.
4. Có quy trình tạo timeline, evidence register và decision log.
5. Có quy tắc bảo toàn dữ liệu trước restart, failover, replay hoặc rollback khi an toàn.
6. Evidence được lưu bằng reference có RBAC, integrity và retention phù hợp.
7. Quy trình mask secret, token, PII và dữ liệu nghiệp vụ nhạy cảm rõ ràng.
8. Impact có thể phân đoạn theo service, operation, region, tenant/workload class, version và time window.
9. Trạng thái impacted, at risk, unknown và confirmed unaffected được phân biệt.
10. Có dependency map hoặc inventory để đánh giá blast radius.
11. Tỷ lệ/count có denominator, time range, query và giới hạn sample.
12. Có quy trình xác minh data correctness, unknown transaction, duplicate và reconciliation.
13. Giả thuyết được ghi riêng với evidence, confidence và bước kiểm tra tiếp.
14. Có role/owner cho evidence collection, impact assessment và handoff.
15. Recovery được xác minh bằng SLI, workflow, data và backlog, không chỉ alert state.
16. Đã diễn tập một incident để chứng minh người trực có thể thu thập và trình bày impact statement.

Các thiếu sót có thể chặn phát hành gồm: on-call không thể truy cập nguồn evidence quan trọng; telemetry gap không được phát hiện; không thể phân biệt vùng chưa có dữ liệu với vùng không bị ảnh hưởng; không có cách bảo toàn evidence hoặc xác minh giao dịch unknown; và dữ liệu nhạy cảm bị đưa vào kênh không phù hợp. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 22. Tiêu chí hoàn thành

Việc thu thập bằng chứng và xác định phạm vi được xem là đủ cho một quyết định vận hành khi nhóm có thể trình bày:

- Sự kiện nào đã được xác nhận và nguồn nào chứng minh?
- Timeline có mốc phát hiện, tác động, thay đổi và mitigation nào?
- Service, operation, region, tenant, version và data window nào bị ảnh hưởng?
- Phần nào đã xác nhận không bị ảnh hưởng, phần nào chỉ có nguy cơ và phần nào vẫn unknown?
- Các con số có denominator, query, time range và giới hạn coverage không?
- Giả thuyết nào đang được kiểm tra và confidence dựa trên gì?
- Evidence đã được bảo toàn, phân quyền và mask phù hợp chưa?
- Mitigation đã thay đổi điều gì và kết quả được đo ra sao?
- SLI, workflow, dữ liệu và backlog nào chứng minh recovery?
- Người nhận ca trực tiếp theo có thể truy cập và tiếp tục điều tra không?

Khi bằng chứng có nguồn gốc, thời gian, phạm vi và giới hạn rõ ràng, nhóm có thể đưa ra quyết định nhanh hơn mà vẫn kiểm chứng được. Impact scoping chính xác giúp tập trung nguồn lực vào đúng service và người dùng, tránh bỏ sót dữ liệu chưa xác định và tạo cơ sở tin cậy cho containment, recovery, handoff và post-incident review.
