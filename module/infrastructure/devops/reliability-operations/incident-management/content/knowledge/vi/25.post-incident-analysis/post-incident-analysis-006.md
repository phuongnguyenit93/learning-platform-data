# Phân biệt điều kiện kích hoạt, yếu tố góp phần và lỗ hổng kiểm soát

Sau một sự cố, nhóm thường tìm thấy nhiều sự kiện gần thời điểm outage: một lần deploy, một thay đổi cấu hình, database tăng latency, retry tăng, cảnh báo không được gửi hoặc một runbook không được sử dụng. Nếu gọi tất cả là “nguyên nhân”, báo cáo sẽ không giải thích được yếu tố nào làm sự cố bắt đầu, yếu tố nào khiến nó lan rộng và hàng rào nào đáng lẽ phải ngăn hoặc giảm tác động. Nếu chỉ chọn một nguyên nhân duy nhất, nhóm có thể bỏ qua các điều kiện đã khiến một thay đổi nhỏ trở thành incident lớn.

**Phân biệt điều kiện kích hoạt, yếu tố góp phần và lỗ hổng kiểm soát** là năng lực xây dựng lời giải thích nhân quả có bằng chứng, có thể kiểm tra và có ích cho cải tiến. Nhóm cần xác định điều kiện hoặc sự kiện kích hoạt đường dẫn lỗi; những điều kiện làm lỗi dễ xảy ra hơn, nghiêm trọng hơn hoặc kéo dài hơn; và các kiểm soát dự kiến ngăn ngừa, phát hiện, giới hạn hoặc phục hồi nhưng không tồn tại, không bao phủ hoặc không hoạt động như mong đợi.

Ba nhóm khái niệm có thể liên quan nhưng không thay thế nhau. Một deployment có thể là trigger; retry policy và connection pool có thể là contributing factors; giới hạn concurrency hoặc cảnh báo saturation không hiệu quả có thể là control gaps. Cần chứng minh từng quan hệ bằng timeline, telemetry, cấu hình, change record, hành vi thực tế và phỏng vấn người tham gia. Mục tiêu là hiểu hệ thống đã tạo ra kết quả như thế nào để thiết kế kiểm soát tốt hơn, không tìm một cá nhân để quy trách nhiệm.

Bài học thuộc chương **Phân tích sau sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài học này tập trung vào cách phân loại và kiểm chứng các thành phần của lời giải thích nhân quả sau incident.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trigger condition, contributing factor, control gap, symptom và impact.
2. Dựng timeline để xác định sự kiện khởi phát và các điều kiện đã tồn tại trước đó.
3. Dùng evidence để kiểm tra quan hệ nhân quả thay vì suy luận từ việc hai sự kiện xảy ra gần nhau.
4. Phân tích cách yếu tố góp phần làm tăng xác suất, blast radius, mức độ hoặc thời lượng incident.
5. Đánh giá kiểm soát theo thiết kế, triển khai, phạm vi bao phủ, vận hành và hiệu quả thực tế.
6. Dùng counterfactual và causal graph một cách thận trọng, có nêu giới hạn.
7. Viết causal statement trung tính, có nguồn và thể hiện nhiều lớp nguyên nhân.
8. Chuyển phát hiện thành hành động cải tiến có owner, tiêu chí kiểm chứng và thời hạn.

## 1. Ba khái niệm và vai trò của chúng

### 1.1. Điều kiện kích hoạt (trigger condition)

Trigger condition là sự kiện hoặc điều kiện làm một failure path bắt đầu biểu hiện thành sự cố trong bối cảnh cụ thể. Nó thường gần với thời điểm incident khởi phát, nhưng không nhất thiết là nguyên nhân sâu xa hoặc yếu tố duy nhất.

Ví dụ:

- Một bản deploy đưa code path mới vào serving traffic.
- Certificate hết hạn khiến TLS handshake thất bại.
- Một upstream provider bắt đầu timeout.
- Một batch job bắt đầu xử lý một tập dữ liệu bất thường.
- Traffic vượt ngưỡng mà một shard hoặc connection pool có thể xử lý.
- Một feature flag bật hành vi mới cho cohort production.

Một trigger có thể chỉ kích hoạt lỗi khi các điều kiện nền đã tồn tại. Một deployment không tự nó chứng minh có bug; certificate expiry có thể là thời điểm lỗi biểu hiện, trong khi thiếu quy trình gia hạn mới là lỗ hổng kiểm soát.

### 1.2. Yếu tố góp phần (contributing factor)

Contributing factor là điều kiện, đặc điểm thiết kế, trạng thái hoặc hành vi làm tăng khả năng xảy ra incident, làm tăng mức độ tác động, mở rộng phạm vi hoặc kéo dài thời gian phục hồi. Nó có thể tồn tại từ lâu trước trigger.

Ví dụ:

- Retry không có jitter làm khuếch đại tải.
- Một hot shard khiến chỉ một cohort dễ bị ảnh hưởng.
- Timeout quá dài giữ thread và connection lâu hơn.
- Cache TTL dài làm trạng thái cũ tiếp tục được hiển thị.
- Một dependency không có bulkhead làm lỗi lan sang caller khác.
- Runbook thiếu bước xác minh side effect sau rollback.

Contributing factor có thể là đặc tính hệ thống đã biết, trade-off có chủ đích hoặc một điều kiện bất thường. Muốn gọi nó là yếu tố góp phần, phải giải thích nó thay đổi xác suất, scope, severity hoặc duration như thế nào.

### 1.3. Lỗ hổng kiểm soát (control gap)

Control gap là khoảng trống giữa mức bảo vệ được kỳ vọng và khả năng bảo vệ thực tế. Một kiểm soát có thể thiếu, thiết kế không phù hợp, triển khai sai, không bao phủ đúng phạm vi, bị vô hiệu, không được vận hành hoặc không tạo ra tín hiệu có thể hành động.

Ví dụ:

- Không có cơ chế tự động gia hạn certificate và không có owner chịu trách nhiệm.
- Có cảnh báo certificate expiry nhưng không có route tới on-call đang trực.
- Canary chỉ đo process health, không đo business completion.
- Retry policy không có budget hoặc giới hạn tổng số attempt.
- Không có idempotency guard cho một operation có side effect tài chính.
- Backup được tạo nhưng chưa từng kiểm tra khả năng restore.

Control gap không mặc nhiên có nghĩa ai đó đã làm sai. Cần xác định kiểm soát nào được kỳ vọng, vì sao kỳ vọng đó hợp lý, phạm vi áp dụng và evidence cho thấy nó không đạt mục tiêu.

### 1.4. Bảng phân biệt nhanh

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Trigger condition | Điều gì làm failure path bắt đầu biểu hiện lúc đó? | Certificate hết hạn |
| Contributing factor | Điều gì làm sự cố dễ xảy ra hơn, nặng hơn hoặc lâu hơn? | Không có certificate cache/rotation overlap |
| Control gap | Hàng rào nào đáng lẽ ngăn, phát hiện hoặc giới hạn nhưng không hiệu quả? | Không có cảnh báo expiry đủ sớm tới đúng owner |
| Symptom | Hệ thống quan sát thấy biểu hiện gì? | TLS handshake errors |
| Impact | Người dùng/nghiệp vụ chịu hậu quả gì? | Login thất bại |
| Recovery action | Việc gì làm hệ thống trở lại trạng thái chấp nhận được? | Cấp và triển khai certificate hợp lệ |

Một sự kiện có thể là trigger trong một phân tích và là contributing factor trong phân tích khác, tùy câu hỏi và phạm vi. Phải ghi rõ causal claim đang giải thích điều gì.

## 2. Đặt ba khái niệm vào chuỗi sự cố

Một mô hình hữu ích là nhìn incident qua các giai đoạn:

1. **Điều kiện nền:** kiến trúc, capacity, dependency, policy và controls trước incident.
2. **Trigger:** sự kiện/điều kiện làm failure path bắt đầu biểu hiện.
3. **Failure mechanism:** cách thành phần kỹ thuật chuyển từ trạng thái bình thường sang lỗi.
4. **Contributing factors:** điều kiện làm failure dễ xuất hiện, khuếch đại hoặc kéo dài.
5. **Control performance:** hàng rào phòng ngừa, phát hiện, containment và recovery đã hoạt động thế nào.
6. **Impact:** user journey, dữ liệu, doanh thu, SLA hoặc hoạt động bị ảnh hưởng.
7. **Recovery:** hành động đưa hệ thống về trạng thái có thể chấp nhận và xác minh kết quả.

```mermaid
flowchart TD
    A["Điều kiện nền của hệ thống"] --> B["Trigger condition"]
    A --> C["Contributing factors"]
    B --> D["Failure mechanism"]
    C --> D
    D --> E["Symptom / service degradation"]
    E --> F["User and business impact"]
    G["Preventive controls"] -. "có thể ngăn trigger/failure path" .-> D
    H["Detective controls"] -. "có thể phát hiện sớm" .-> E
    I["Mitigating controls"] -. "giới hạn lan rộng" .-> F
    J["Recovery controls"] -. "hỗ trợ phục hồi" .-> K["Verified recovery"]
    F --> K
```

Sơ đồ không phải chuỗi nhân quả tự động. Các mũi tên là quan hệ cần kiểm tra. Một control có thể hoạt động đúng nhưng không được thiết kế để ngăn loại lỗi đó; một control có thể phát hiện symptom nhưng không giảm impact nếu không có owner hoặc runbook hành động.

## 3. Phân biệt trigger với nguyên nhân sâu hơn

Trigger thường trả lời câu hỏi “vì sao sự cố biểu hiện vào lúc đó?”, còn phân tích sau incident cần giải thích “vì sao hệ thống cho phép trigger này dẫn tới impact như vậy?”.

Ví dụ: một lần deploy làm request timeout tăng.

- Trigger candidate: traffic bắt đầu đi qua revision mới lúc 10:05.
- Failure mechanism: revision mới mở thêm query đồng bộ trên critical path.
- Contributing factor: query có fan-out lớn; connection pool dùng chung với operation khác.
- Control gap: canary không theo dõi DB wait và business completion; không có guardrail tự động dừng rollout.
- Impact: checkout completion giảm ở cohort nhận revision mới.

Nếu chỉ ghi “deploy gây outage”, hành động khắc phục có thể dừng ở việc thêm bước phê duyệt deploy. Nhưng nếu thiếu guardrail, query fan-out và pool isolation vẫn có thể gây incident ở lần thay đổi tiếp theo.

### 3.1. Trigger không phải lúc nào cũng là change gần nhất

Một change gần thời điểm incident có thể chỉ trùng hợp. Các trigger khác có thể gồm:

- Một workload định kỳ bắt đầu.
- Một quota đạt ngưỡng.
- Một certificate/token đến thời điểm hết hạn.
- Một dependency thay đổi trạng thái.
- Một điều kiện dữ liệu hiếm xuất hiện.
- Một traffic pattern theo giờ/ngày.

Đối chiếu cả sự kiện hệ thống và điều kiện tự nhiên. Không mặc định “change gần nhất” là trigger.

### 3.2. Trigger có thể là tổ hợp điều kiện

Một incident có thể cần nhiều điều kiện đồng thời:

- Traffic tăng vượt ngưỡng.
- Một shard đã có hot key.
- Retry policy không giới hạn.

Không điều kiện nào riêng lẻ đủ gây outage, nhưng tổ hợp tạo failure path. Trong trường hợp này, ghi trigger condition là sự kết hợp đã được chứng minh, hoặc ghi rõ sự kiện kích hoạt và các điều kiện nền riêng biệt.

## 4. Phân biệt contributing factor với control gap

Hai khái niệm này thường bị gộp vì một control gap có thể làm yếu tố góp phần tồn tại lâu hơn hoặc tác động mạnh hơn. Tuy vậy, chúng trả lời hai câu hỏi khác nhau.

Ví dụ: database overload và không có per-caller concurrency limit.

- **Contributing factor:** nhiều caller gửi retry đồng thời làm connection demand tăng.
- **Control gap:** hệ thống không có giới hạn concurrency/bulkhead theo caller dù đây là một rủi ro đã biết và có thể kiểm soát.

Ví dụ: alert không phát hiện certificate sắp hết hạn.

- **Trigger:** certificate hết hạn.
- **Contributing factor:** renewal phụ thuộc thao tác thủ công và nhiều owner không rõ.
- **Control gap:** không có expiry monitor được kiểm tra end-to-end, không có escalation tới owner.

Một contributing factor không nhất thiết là control gap. Ví dụ traffic tăng theo mùa là điều kiện bình thường; nếu hệ thống được thiết kế với headroom phù hợp và không có yêu cầu kiểm soát bổ sung bị bỏ sót, không nên tự động gọi traffic tăng là control gap.

Một control gap cũng có thể không phải contributing factor của incident cụ thể. Ví dụ thiếu backup restore drill là lỗ hổng recovery, nhưng nếu incident không cần restore và không làm tăng duration, không nên tuyên bố nó đã góp phần gây impact.

## 5. Phân tích kiểm soát theo mục đích

Controls có thể được chia theo chức năng. Một incident thường cần xem xét nhiều lớp.

| Loại control | Mục tiêu | Ví dụ |
|---|---|---|
| Preventive | Ngăn điều kiện nguy hiểm hoặc failure path | Schema validation, permission boundary, rate limit |
| Detective | Phát hiện trạng thái bất thường | SLI alert, integrity check, expiry monitor |
| Mitigating/containment | Giới hạn tác động khi lỗi đã xảy ra | Circuit breaker, bulkhead, traffic shed, quarantine |
| Recovery/corrective | Khôi phục trạng thái đúng | Rollback, restore, reconciliation, replay an toàn |
| Governance/assurance | Bảo đảm controls có owner và được kiểm tra | Access review, restore drill, control test |

### 5.1. Control design

Control có được thiết kế để xử lý đúng failure mode không?

- Ngưỡng cảnh báo có phù hợp với business risk?
- Rate limit có phân đoạn theo caller/tenant?
- Idempotency key có bao phủ toàn bộ logical operation?
- Backup có nhất quán và độc lập với failure domain?
- Rollback có an toàn với schema/data migration?

Một control được thiết kế sai có thể hoạt động đúng theo cấu hình nhưng không bảo vệ mục tiêu cần thiết.

### 5.2. Control implementation

Control được triển khai đúng trên môi trường và thành phần cần bảo vệ không?

- Alert rule có được deploy vào production?
- Flag/guardrail có bao phủ mọi region?
- Permission policy có áp dụng cho service account thực tế?
- Consumer có dùng idempotency middleware?
- Backup job có ghi đúng database/object store?

### 5.3. Control coverage

Control có bao phủ đúng cohort, tenant, region, operation và dependency không?

- Canary chỉ bao phủ web nhưng không bao phủ mobile.
- Alert theo API availability nhưng bỏ qua async completion.
- Rate limit áp dụng một service nhưng không áp dụng batch worker.
- Backup bao phủ database nhưng bỏ sót object storage.

Control có thể tồn tại nhưng phạm vi quá hẹp để ngăn incident.

### 5.4. Control operation

Control có chạy và tạo kết quả như thiết kế không?

- Job có chạy đúng lịch?
- Alert có firing?
- Notification có đến đúng on-call?
- Runbook có được mở và thực hiện?
- Restore drill có hoàn thành?
- Access review có thực sự loại bỏ quyền dư thừa?

### 5.5. Control effectiveness

Control có đạt mục tiêu trong điều kiện incident thực tế không?

- Alert phát hiện đủ sớm để giảm impact?
- Circuit breaker mở trước khi caller cạn pool?
- Canary dừng trước khi rollout mở rộng?
- Backup có thể restore trong RTO/RPO?
- Runbook có giúp người trực thực hiện containment an toàn?

“Control enabled” không đồng nghĩa “control effective”. Cần evidence về kết quả.

## 6. Phân loại control gap

Khi phát hiện một control không đạt mục tiêu, mô tả gap cụ thể:

| Loại gap | Dấu hiệu | Ví dụ |
|---|---|---|
| Missing control | Không có hàng rào phù hợp | Không có idempotency cho side effect |
| Design weakness | Có control nhưng thiết kế không đủ | Alert chỉ dựa vào CPU, bỏ business failure |
| Implementation defect | Cấu hình/code triển khai sai | Alert route trỏ tới team cũ |
| Coverage gap | Chỉ bảo vệ một phần | Chỉ canary web, không có mobile cohort |
| Operational gap | Control không được vận hành đúng | Backup job lỗi nhiều ngày không có escalation |
| Ownership gap | Không có owner/authority rõ | Certificate renewal không có DRI |
| Verification gap | Không kiểm tra hiệu quả | Restore chưa từng được test |
| Response gap | Tín hiệu có nhưng phản ứng chậm/không rõ | Alert firing nhưng không có runbook/ack |

Không phải mọi control gap đều cần thêm một công cụ. Có thể cần thay đổi ownership, policy, thiết kế, telemetry, quy trình hoặc năng lực diễn tập.

## 7. Dựng timeline trước khi gắn nhãn nguyên nhân

Timeline là nền để phân biệt điều kiện đã tồn tại, trigger và phản ứng của controls.

### 7.1. Các mốc nên thu thập

- Last known good.
- Condition onset hoặc threshold crossing.
- Change proposed/approved/deployed/effective.
- First technical symptom.
- First user/business impact.
- Alert generated, delivered, acknowledged.
- Incident declared và IC assigned.
- Mitigation proposed/approved/applied/effective.
- Impact reduced hoặc recovery criteria đạt.
- Residual work hoàn tất.

### 7.2. Dùng timestamp có nguồn và timezone

Ưu tiên UTC hoặc ISO 8601. Ghi nguồn của timestamp: deployment audit, application log, metric bucket, customer report hoặc incident channel. Nếu clock skew hoặc ingestion delay có thể ảnh hưởng, nêu giới hạn.

Không gộp:

- Detection time với impact onset.
- Command accepted với runtime effective.
- Service health recovery với business/data recovery.

### 7.3. Timeline mẫu

| Thời điểm UTC | Quan sát | Phân loại ban đầu | Nguồn |
|---|---|---|---|
| 09:40 | Last known good | Baseline | Business SLI |
| 09:45 | Revision v2 bắt đầu serving 10% | Candidate trigger | Deployment audit |
| 09:47 | DB wait tăng ở caller Checkout | Symptom/mechanism candidate | DB telemetry |
| 09:49 | Checkout completion giảm | User impact | Business metric |
| 09:51 | Alert firing nhưng không có ack trong 6 phút | Control operation gap candidate | Alert audit |
| 10:02 | IC được assign | Response milestone | Incident record |
| 10:08 | Canary giảm về 0%, serving state xác nhận | Mitigation effective | Routing telemetry |
| 10:14 | Completion cải thiện; pending operations còn | Partial recovery | Business/ledger |

Các mốc và tên hệ thống trong bảng là ví dụ. Timeline chỉ ghi điều đã quan sát; cột phân loại là giả thuyết ban đầu, không phải kết luận nhân quả.

## 8. Dùng evidence để kiểm tra từng causal claim

Một causal claim nên chỉ rõ:

- Thành phần hoặc điều kiện nào?
- Thay đổi nào xảy ra?
- Thời điểm và phạm vi nào?
- Cơ chế kỹ thuật/kinh doanh nào nối nó với impact?
- Evidence nào hỗ trợ?
- Evidence nào có thể phản bác?
- Giới hạn nào còn tồn tại?

### 8.1. Evidence matrix

| Claim | Evidence hỗ trợ | Counter-evidence | Confidence/giới hạn |
|---|---|---|---|
| Revision v2 kích hoạt lỗi | Error tăng sau khi v2 nhận traffic; chỉ cohort v2 lỗi | Một phần v1 cũng tăng latency | Medium; cần kiểm tra dependency |
| Retry khuếch đại tải | Attempts/logical operation tăng; DB connection wait tăng | Một caller khác có retry thấp nhưng vẫn lỗi | High cho amplification ở Checkout, chưa phải origin |
| Alert không giúp phát hiện sớm | Alert firing sau business impact 5 phút; ack muộn | Metric có ingestion delay | Medium; cần kiểm tra rule và routing |

### 8.2. Nguồn evidence

- Deployment/config/feature flag audit.
- Traces, metrics, logs và event history.
- Dependency/service map và runtime traffic.
- Alert rule, notification delivery và acknowledgement logs.
- Runbook version, access history và incident channel.
- Backup/restore test, control test và audit reports.
- Phỏng vấn người trực và domain owners.

Phỏng vấn giúp giải thích bối cảnh và quyết định tại thời điểm đó, nhưng không thay thế telemetry hoặc audit khi cần xác nhận sự kiện.

### 8.3. Đánh giá chất lượng evidence

Ghi:

- Source có độc lập với symptom đang phân tích không?
- Timestamp có chính xác và đồng bộ không?
- Metric có sampling/aggregation không?
- Logs có retention gap không?
- Query có cùng scope, unit và window?
- Evidence có thể tái lập hoặc được reviewer kiểm tra không?

Không dùng nhiều nguồn phụ thuộc cùng một pipeline như thể chúng là bằng chứng độc lập.

## 9. Kiểm tra quan hệ nhân quả thay vì tương quan

Hai sự kiện cùng xảy ra không chứng minh sự kiện này gây ra sự kiện kia. Cần một cơ chế hợp lý và evidence nối chúng.

### 9.1. Các câu hỏi kiểm tra

1. Sự kiện được cho là trigger có xảy ra trước failure mechanism không?
2. Thành phần bị thay đổi có nằm trên path gây symptom không?
3. Cohort nhận thay đổi có khác cohort không nhận thay đổi?
4. Có telemetry cho thấy hành vi thay đổi sau trigger?
5. Có một nguyên nhân chung khác giải thích cả hai không?
6. Khi mitigation loại bỏ điều kiện nghi ngờ, symptom có giảm theo dự đoán không?
7. Có counter-evidence nào làm yếu giả thuyết?

### 9.2. So sánh cohort

Ví dụ rollout:

- Cohort nhận revision v2.
- Cohort vẫn ở revision v1.
- Region dùng dependency endpoint A.
- Region dùng endpoint B.
- Operation đi qua code path mới.
- Operation không đi qua code path đó.

So sánh cùng time window và workload càng tương đồng càng tốt. Một cohort không lỗi có thể ít tải hơn hoặc không dùng cùng dependency, vì vậy phải ghi khác biệt.

### 9.3. Thử nghiệm tự nhiên và mitigation

Nếu traffic được chuyển khỏi revision v2 và lỗi giảm ở đúng cohort, đó là evidence hỗ trợ vai trò của v2. Tuy nhiên, nếu cùng lúc database được scale hoặc traffic giảm tự nhiên, không thể gán toàn bộ cải thiện cho rollback. Ghi các thay đổi đồng thời và giới hạn suy luận.

Không tạo load test, failover hoặc thay đổi production chỉ để kiểm tra giả thuyết nếu không có authority, guardrail và kế hoạch an toàn.

## 10. Counterfactual: điều gì có thể đã khác?

Counterfactual là câu hỏi giả định giúp kiểm tra cơ chế:

- Nếu trigger không xảy ra, failure path có biểu hiện không?
- Nếu contributing factor không tồn tại, impact có nhỏ hơn không?
- Nếu control hoạt động đúng, incident có được ngăn, phát hiện sớm hoặc giới hạn không?

Ví dụ:

- Nếu canary có business SLI guardrail, rollout có dừng trước khi phần lớn traffic nhận revision mới không?
- Nếu retry có budget và jitter, database có tránh saturation không?
- Nếu certificate expiry alert được route và acknowledge đúng hạn, outage có thể tránh được không?
- Nếu backup restore được diễn tập, recovery có thể ngắn hơn không?

### 10.1. Counterfactual không phải bằng chứng tự thân

Không thể quan sát trực tiếp thế giới giả định. Câu “nếu có alert thì outage đã không xảy ra” cần được kiểm tra:

- Alert có thể phát hiện trước impact không?
- Có người trực và authority hành động không?
- Runbook có đủ rõ để xử lý không?
- Hành động có thực sự ngăn failure mechanism không?
- Có thể vẫn xảy ra qua path khác không?

Counterfactual giúp đặt câu hỏi; evidence và kiểm tra khả năng thực thi mới hỗ trợ kết luận.

## 11. Dùng causal graph để tránh “một nguyên nhân duy nhất”

Một sự cố thường có nhiều nhánh. Causal graph giúp phân biệt trigger, cơ chế, amplifier và control gaps.

```mermaid
flowchart TD
    A["Revision v2 được đưa vào serving traffic"] --> B["Query fan-out tăng"]
    C["Hot shard và connection pool dùng chung"] --> D["DB wait tăng"]
    B --> D
    D --> E["Caller timeout"]
    F["Retry thiếu budget/jitter"] --> G["Attempt volume tăng"]
    E --> G
    G --> H["Database saturation nặng hơn"]
    H --> D
    I["Canary thiếu business SLI guardrail"] -. "không dừng rollout sớm" .-> J["Traffic tiếp tục mở rộng"]
    J --> B
    K["Alert routing/ack chậm"] -. "kéo dài thời gian phát hiện" .-> L["Mitigation bắt đầu muộn"]
    L --> M["Impact duration tăng"]
    H --> N["Checkout completion giảm"]
```

Trong ví dụ:

- Revision v2 là trigger candidate.
- Query fan-out, hot shard và pool sharing là contributing factors.
- Retry policy có thể là amplifier.
- Thiếu business guardrail và alert acknowledgement có thể là control gaps.
- Completion giảm là impact.

Mỗi mũi tên cần được xác minh. Sơ đồ này là mô hình phân tích, không phải bằng chứng tự động.

## 12. Phân tích preventive, detective, mitigating và recovery controls

Đừng chỉ hỏi “tại sao alert không báo?”. Một control có thể thất bại ở nhiều lớp.

### 12.1. Preventive controls

Ví dụ:

- Code review, automated tests, schema validation.
- Canary limits, feature flags và rollout policy.
- Capacity planning, rate limit, concurrency cap.
- Idempotency, unique constraint và transaction boundaries.
- Access control, least privilege và separation of duties.

Câu hỏi:

- Control có nhắm đúng failure mode không?
- Có bao phủ mọi entry point, tenant và region không?
- Có được kiểm tra với workload/data shape thực tế không?
- Có bypass path không?

### 12.2. Detective controls

Ví dụ:

- Business SLI/SLO alerts.
- Data invariant checks và reconciliation.
- Dependency saturation/queue age alerts.
- Certificate/credential expiry monitoring.
- Audit log anomaly detection.

Câu hỏi:

- Tín hiệu có thể quan sát được không?
- Ngưỡng có phù hợp với impact không?
- Alert có firing đúng lúc không?
- Notification có đến đúng người và được acknowledge không?
- Có phân biệt symptom kỹ thuật với user impact không?

### 12.3. Mitigating controls

Ví dụ:

- Circuit breaker, bulkhead, load shedding.
- Rollback, traffic shift và feature disable.
- Quarantine tenant/partition.
- Pause consumer/destructive job.
- Rate limit và isolation.

Câu hỏi:

- Control có thể kích hoạt nhanh không?
- Có giới hạn blast radius không?
- Có stop condition và rollback path không?
- Có tạo side effect hoặc data loss không?

### 12.4. Recovery controls

Ví dụ:

- Backup, PITR, restore drills.
- Replay với idempotency và checkpoint.
- Reconciliation/compensation.
- Runbook và recovery automation.
- Validation bằng business invariants.

Câu hỏi:

- Backup có độc lập và nhất quán không?
- Restore đã được thử trong điều kiện gần thực tế chưa?
- Có giữ được write hợp lệ sau restore point không?
- Recovery criteria có đo user/business outcome không?

## 13. Control gap không đồng nghĩa “thiếu thêm alert”

Khi một incident không được phát hiện sớm, phản xạ thường là thêm alert. Nhưng cần tìm control gap cụ thể:

- Không có metric cần thiết?
- Có metric nhưng ngưỡng sai?
- Alert có firing nhưng không route?
- Route đúng nhưng on-call không acknowledge?
- Acknowledge có nhưng không có runbook?
- Runbook có nhưng không có quyền thực hiện?
- Mitigation có nhưng không được xác minh?

Mỗi tình huống cần giải pháp khác nhau. Thêm một alert vào pipeline không có owner hoặc escalation sẽ chỉ tăng noise.

### 13.1. Phân tích control end-to-end

```mermaid
flowchart LR
    A["Signal / telemetry"] --> B["Rule and threshold"]
    B --> C["Notification routing"]
    C --> D["On-call acknowledgement"]
    D --> E["Runbook / decision"]
    E --> F["Authorized action"]
    F --> G["Effectiveness verification"]
    G --> H["Escalation / next action"]
```

Một control chain chỉ có ích khi tín hiệu đi tới người có thể hành động, hành động được phép và kết quả được kiểm tra. Khi phân tích gap, chỉ rõ node/edge nào thiếu hoặc không hiệu quả.

## 14. Ví dụ xuyên suốt: certificate hết hạn

**Bối cảnh giả định:** Nhiều service trong region A không thể thiết lập TLS tới một dependency sau khi certificate hết hạn.

### 14.1. Phân loại

| Nhóm | Phát hiện |
|---|---|
| Trigger | Certificate đạt expiry time; handshake bắt đầu bị từ chối |
| Failure mechanism | Peer không chấp nhận certificate chain đã hết hạn |
| Contributing factors | Renewal thủ công; owner phân tán; một số client không hỗ trợ overlapping certificate |
| Control gaps | Expiry monitor không route tới đúng on-call; renewal drill không bao phủ dependency này |
| Impact | Nhiều service không gọi được dependency |
| Recovery | Cấp certificate mới, triển khai theo thứ tự và xác minh handshake theo cohort |

### 14.2. Evidence cần có

- Certificate metadata và expiry timestamp.
- TLS handshake errors theo service/region.
- Renewal job/audit history.
- Alert rule, delivery và acknowledgement logs.
- Inventory consumer và certificate rotation compatibility.
- Timeline triển khai certificate mới và recovery.

### 14.3. Causal statement

> “Các kết nối tới dependency bị từ chối sau khi certificate được sử dụng hết hạn. Quy trình gia hạn phụ thuộc thao tác thủ công và không có cảnh báo được route tới owner chịu trách nhiệm trong cửa sổ đủ sớm. Điều này khiến certificate hết hạn trở thành trigger trực tiếp và kéo dài thời gian phát hiện/khôi phục. Phạm vi client chưa hỗ trợ overlapping rotation làm quá trình triển khai certificate mới cần nhiều bước hơn.”

Không viết “Engineer quên gia hạn”. Câu đó không giải thích vì sao hệ thống phụ thuộc vào một thao tác cá nhân mà không có kiểm soát hiệu quả.

## 15. Ví dụ: retry khuếch đại database incident

**Bối cảnh giả định:** Một database shard tăng latency trong giờ cao điểm. Checkout và Reporting đều bắt đầu timeout.

### 15.1. Phân loại

- Trigger candidate: shard latency vượt ngưỡng khi workload cao.
- Contributing factors: hot key, shared pool và retry đồng bộ.
- Control gaps: không có per-caller concurrency cap; retry budget không giới hạn tổng attempts; alert tập trung CPU nên phát hiện muộn queue wait.
- Impact: Checkout completion giảm, Reporting backlog tăng.

### 15.2. Phân biệt origin và amplifier

Database shard latency có thể khởi phát symptom. Retry policy ở Checkout có thể làm overload nặng hơn. Reporting backlog có thể là residual impact sau khi database phục hồi. Không gọi Checkout là root cause duy nhất chỉ vì retry của nó cao nhất.

### 15.3. Hành động cải tiến

- Thiết kế retry budget theo operation và deadline.
- Thêm jitter và phân tích retry nhiều tầng.
- Tách bulkhead/pool theo workload.
- Alert trên connection wait, queue age và business completion.
- Diễn tập load shedding và recovery backlog.

Mỗi action phải có owner và test chứng minh control hoạt động.

## 16. Ví dụ: payment duplicate sau timeout

**Bối cảnh giả định:** Provider đã capture payment nhưng response bị timeout. Client retry và service tạo thêm một logical payment record.

### 16.1. Phân loại

- Trigger: response timeout sau khi provider nhận request.
- Failure mechanism: caller không biết transaction đã commit.
- Contributing factors: retry không giữ idempotency key ổn định; provider callback đến trễ; trạng thái pending không được tra cứu trước retry.
- Control gaps: không có reconciliation guard trước retry; duplicate detection chỉ chạy batch cuối ngày.
- Impact: duplicate capture hoặc order/payment state mismatch.

### 16.2. Evidence

- Logical operation ID và idempotency key.
- Provider request/response/receipt.
- Ledger posting và order state history.
- Retry attempts và callback timing.
- Deduplication retention và policy.

### 16.3. Phân tích đúng

Không kết luận “provider gây duplicate” chỉ vì response timeout. Provider có thể đã thực hiện đúng side effect; hệ thống nội bộ thiếu cách xử lý unknown commit outcome. Cần phân biệt provider operation, logical operation và internal record.

## 17. Ví dụ: backup có nhưng recovery chậm

**Bối cảnh giả định:** Một batch job làm sai dữ liệu; backup có sẵn nhưng restore mất nhiều giờ vì chưa có restore drill và thiếu log để replay các write hợp lệ.

- Trigger: batch job chạy với mapping sai.
- Contributing factors: dữ liệu đầu vào có timezone hiếm; job ghi theo batch lớn; thiếu checkpoint theo tenant.
- Control gaps: validation trước write không kiểm tra timezone semantics; restore chưa được diễn tập; log/CDC retention không đủ để tái tạo write sau restore point.
- Impact: dữ liệu sai trên một cohort và thời gian phục hồi kéo dài.

Backup tồn tại là một control được thiết kế, nhưng chưa chứng minh recovery control hiệu quả. Restore drill và replay plan là phần kiểm chứng cần thiết.

## 18. Phỏng vấn không đổ lỗi

Phỏng vấn giúp tái dựng bối cảnh, thông tin sẵn có và ràng buộc lúc quyết định. Mục tiêu là hiểu công việc thực tế, không tìm người chịu lỗi.

### 18.1. Câu hỏi hữu ích

- Bạn đang quan sát điều gì vào thời điểm đó?
- Bạn có những dashboard, alert hoặc thông tin nào?
- Điều gì khiến hành động đó có vẻ hợp lý lúc ấy?
- Runbook/policy hiện có hướng dẫn gì?
- Có ràng buộc quyền truy cập, thời gian, dependency hoặc staffing nào?
- Bạn kỳ vọng control nào sẽ phát hiện/ngăn vấn đề?
- Thông tin nào bạn không có lúc quyết định?
- Điều gì trong hệ thống khiến việc nhận biết hoặc xử lý khó hơn?

### 18.2. Tránh câu hỏi mang tính buộc tội

| Tránh hỏi | Nên hỏi |
|---|---|
| “Ai deploy bản lỗi?” | “Revision nào nhận traffic và timeline rollout ra sao?” |
| “Sao không rollback ngay?” | “Những điều kiện và rủi ro nào được cân nhắc trước khi rollback?” |
| “Ai bỏ qua alert?” | “Alert được route tới đâu, ai nhận được và acknowledgement diễn ra thế nào?” |
| “Tại sao không làm đúng runbook?” | “Runbook có sẵn, phù hợp và khả thi trong tình huống đó không?” |
| “Ai làm mất dữ liệu?” | “Mutation path nào tạo thay đổi và audit evidence cho thấy gì?” |

### 18.3. Bối cảnh công việc

Đánh giá quyết định theo thông tin và công cụ sẵn có tại thời điểm đó, không theo kiến thức có được sau khi biết kết quả. Đây là cách giảm hindsight bias và giữ postmortem tập trung vào thiết kế hệ thống.

## 19. Viết causal statement có chất lượng

Một causal statement tốt mô tả cơ chế và mức độ chắc chắn, không chỉ liệt kê sự kiện.

### 19.1. Cấu trúc đề xuất

> “Trong [bối cảnh/phạm vi], [trigger condition] làm [failure mechanism] bắt đầu biểu hiện. [Contributing factors] khiến [xác suất/mức độ/phạm vi/thời lượng] tăng. [Control] được kỳ vọng [mục tiêu], nhưng [gap cụ thể] khiến [phát hiện/containment/recovery] không đạt như dự kiến. Evidence gồm [nguồn]. [Unknown/counter-evidence] còn lại là [nội dung].”

### 19.2. Ví dụ tốt

> “Khi revision v2 bắt đầu nhận traffic ở region A, một query mới tăng số lần truy cập DB trên critical path. Shared connection pool và retry đồng bộ làm connection wait tăng nhanh hơn. Canary chỉ đo process health, không có guardrail cho business completion hoặc DB wait, nên rollout tiếp tục mở rộng sau khi symptom bắt đầu. Evidence gồm serving revision theo cohort, trace query count, DB wait metrics và rollout audit. Chưa xác định liệu hot shard có phải điều kiện bắt buộc hay chỉ làm tác động nặng hơn.”

### 19.3. Ví dụ yếu

> “Outage do deploy lỗi và monitoring kém.”

Câu này thiếu cơ chế, phạm vi, bằng chứng và định nghĩa cụ thể của control gap.

## 20. Từ phát hiện sang action item

Một postmortem không hoàn chỉnh nếu chỉ mô tả lỗi mà không thay đổi khả năng của hệ thống.

### 20.1. Action item cần gắn với causal claim

| Phát hiện | Action item phù hợp | Bằng chứng hoàn thành |
|---|---|---|
| Retry khuếch đại tải | Đặt retry budget và jitter theo operation | Load test/chaos test cho thấy attempt rate có giới hạn |
| Canary không thấy business impact | Thêm business SLI guardrail và auto-stop | Diễn tập rollout lỗi làm canary dừng |
| Certificate alert không tới owner | Sửa routing và expiry escalation | Synthetic expiry test tới đúng on-call |
| Restore chưa được kiểm chứng | Thực hiện restore drill có đo RTO/RPO | Restore evidence và reviewer sign-off |
| Duplicate payment không được phát hiện sớm | Idempotency + reconciliation guard | Duplicate simulation không tạo side effect thứ hai |

### 20.2. Viết action item có thể kiểm chứng

Một action item nên có:

- Control gap hoặc contributing factor được xử lý.
- Kết quả mong đợi.
- Owner chịu trách nhiệm.
- Due date hoặc priority theo quy trình.
- Acceptance criteria.
- Test/diễn tập chứng minh hiệu quả.
- Dependency và rủi ro triển khai.

Tránh action item như “cẩn thận hơn”, “tăng cường monitoring”, “nhắc team chú ý”. Chúng không mô tả thay đổi hệ thống hoặc bằng chứng hiệu quả.

### 20.3. Ưu tiên theo mức giảm rủi ro

Xem xét:

- Khả năng tái diễn và tần suất phơi nhiễm.
- Severity nếu tái diễn.
- Phạm vi control gap và số service bị ảnh hưởng.
- Thời gian triển khai và thời gian control có hiệu lực.
- Rủi ro mới do chính action tạo ra.
- Khả năng kiểm chứng và duy trì lâu dài.

Không ưu tiên chỉ dựa trên độ dễ của task hoặc mức độ hiển thị của người yêu cầu.

## 21. Mẫu phân tích nhân quả

Mẫu dưới đây giúp tách các loại thông tin trong postmortem. Thay field theo quy trình của tổ chức.

```yaml
post_incident_analysis:
  incident_id: "INC-EXAMPLE-006"
  service: "checkout"
  analysis_as_of: "2026-12-01T12:00:00Z"
  scope:
    environment: "production"
    region: "region-a"
    journey: "create-order"
    impact_window: "2026-12-01T09:45:00Z..10:20:00Z"

  impact:
    confirmed:
      - "Checkout completion fell below the service objective"
    magnitude:
      unit: "logical operations"
      failed: 180
      started: 1000
    unknowns:
      - "Unique customer count in mobile cohort"

  trigger_conditions:
    - id: "TRG-01"
      statement: "Revision v2 began serving production traffic"
      observed_at: "2026-12-01T09:45:00Z"
      evidence:
        - "Deployment audit reference"
        - "Routing telemetry"
      causal_status: "SUPPORTED"
      confidence: "MEDIUM"

  contributing_factors:
    - id: "CF-01"
      statement: "Query fan-out increased database work per checkout operation"
      effect: "Increased dependency load and request latency"
      evidence:
        - "Trace comparison by revision"
      confidence: "HIGH"
    - id: "CF-02"
      statement: "Synchronous retries amplified connection demand"
      effect: "Increased saturation and prolonged impact"
      evidence:
        - "Attempt-to-logical-operation ratio"
      confidence: "MEDIUM"

  control_gaps:
    - id: "CG-01"
      control: "Canary health guardrail"
      intended_objective: "Stop rollout when user outcome degrades"
      gap_type: "COVERAGE_AND_DESIGN"
      observed_gap: "Guardrail monitored process health but not business completion"
      evidence:
        - "Canary configuration"
        - "Rollout timeline"
      impact_on_incident: "Allowed rollout to continue after user impact began"
      confidence: "HIGH"
    - id: "CG-02"
      control: "Retry protection"
      intended_objective: "Bound load amplification"
      gap_type: "MISSING_CONTROL"
      observed_gap: "No operation-level retry budget"
      evidence:
        - "Client policy configuration"
      impact_on_incident: "Contributed to saturation"
      confidence: "MEDIUM"

  causal_model:
    mechanism: "Additional DB work increased wait; retries amplified demand"
    counter_evidence:
      - "A subset of v1 requests also showed elevated latency"
    alternative_hypotheses:
      - "Hot shard may have independently contributed"
    limitations:
      - "Not all mobile traces were sampled"

  controls_review:
    preventive:
      result: "Review completed"
    detective:
      result: "Business guardrail gap identified"
    mitigating:
      result: "Canary reduction limited further exposure"
    recovery:
      result: "Business completion and payment reconciliation verified for checked scope"

  actions:
    - id: "ACT-01"
      addresses: "CG-01"
      description: "Add business completion and DB wait auto-stop guardrails"
      owner: "Release Engineering"
      due_date: "2026-12-15"
      acceptance_criteria: "Fault injection in canary stops rollout before agreed impact threshold"
      verification: "Scheduled rollout exercise"
      status: "OPEN"

  review:
    facilitator: "Incident Review Facilitator"
    participants:
      - "Checkout"
      - "Platform"
      - "Release Engineering"
    blameless_review: true
    next_review_date: "2026-12-20"
```

Đây là ví dụ minh họa, không phải kết luận cho một incident thật. Các trạng thái và confidence cần theo quy ước của tổ chức.

## 22. Các lỗi thường gặp khi phân tích nguyên nhân

| Sai lầm | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| Gọi change gần nhất là root cause | Tương quan thời gian chưa chứng minh cơ chế | Xác minh path, cohort và behavior |
| Chỉ ghi một nguyên nhân | Bỏ qua amplifier và control gaps | Dựng causal graph nhiều lớp |
| Gọi symptom là cause | Không giải thích vì sao symptom xuất hiện | Tìm failure mechanism |
| Gọi mọi yếu tố là contributing factor | Không nói yếu tố thay đổi xác suất/impact ra sao | Nêu tác động và evidence |
| Gọi mọi thiếu sót là control gap | Có thể không có control expectation hợp lý | Xác định mục tiêu/control obligation |
| “Monitoring kém” | Không chỉ ra control nào thiếu hoặc không hiệu quả | Phân tích metric, rule, route, ack, action |
| “Con người mắc lỗi” | Không giải thích bối cảnh và thiết kế công việc | Phân tích thông tin, công cụ, quyền và guardrails |
| Dùng hindsight bias | Đánh giá quyết định bằng thông tin chỉ biết sau đó | Tái dựng context tại thời điểm quyết định |
| Không tìm counter-evidence | Causal claim dễ thành giả định | Ghi bằng chứng phản bác và alternative hypotheses |
| Dùng counterfactual như bằng chứng | Thế giới giả định không được quan sát | Kết hợp cơ chế, telemetry và test |
| Bỏ qua control operation | Control có trên giấy nhưng không hoạt động | Kiểm tra end-to-end delivery/effectiveness |
| Thêm alert cho mọi incident | Tăng noise mà không sửa failure path | Chọn preventive/mitigating/recovery control phù hợp |
| Action item không có acceptance criteria | Không biết đã giảm rủi ro chưa | Đặt test và evidence hoàn thành |
| Chỉ giao training | Vấn đề thiết kế vẫn còn | Sửa hệ thống, công cụ và quy trình |
| Đóng action khi code đã merge | Chưa chứng minh control hiệu quả production | Kiểm thử, rollout và diễn tập |

## 23. Tình huống thực hành

**Tình huống A — Certificate hết hạn.** TLS lỗi trên nhiều service; renewal alert không có acknowledgement.

*Gợi ý:* Tách expiry trigger, manual renewal/ownership factors và expiry monitoring/routing gap. Kiểm tra client compatibility và recovery sequence.

**Tình huống B — Deployment và database saturation.** Query latency tăng sau rollout; retry volume tăng nhanh hơn traffic.

*Gợi ý:* Deployment có thể là trigger; query fan-out và retry là contributing factors; canary guardrail và retry budget là control gaps cần kiểm chứng.

**Tình huống C — Alert firing nhưng không ai nhận.** Rule hoạt động, notification route trỏ tới nhóm đã giải thể.

*Gợi ý:* Detective rule có thể đúng; operational/routing ownership gap làm control chain thất bại. Không mô tả đơn giản là “monitoring không hoạt động”.

**Tình huống D — Không có alert nhưng impact nhỏ.** Một batch job xử lý chậm, không vi phạm SLO hoặc business invariant.

*Gợi ý:* Không mặc định mọi thiếu alert là control gap. Xác định control objective và risk acceptance.

**Tình huống E — Retry gây duplicate payment.** Provider response bị timeout, idempotency key thay đổi theo mỗi attempt.

*Gợi ý:* Timeout là trigger/symptom tùy causal question; unstable key là contributing factor; thiếu idempotency guard/reconciliation là control gap.

**Tình huống F — Backup tồn tại nhưng không restore được.** Backup job thành công, encryption key không truy cập được trong recovery.

*Gợi ý:* Backup creation là control step; key recovery/restore drill là control effectiveness gap. Xem xét dependency và ownership của key.

**Tình huống G — Một tenant bị ảnh hưởng do hot partition.** Các tenant khác hoạt động bình thường.

*Gợi ý:* Trigger có thể là workload/data shape; hot partition và tenant isolation là contributing factors; thiếu partition skew detection hoặc isolation là control gap nếu có control objective.

**Tình huống H — Runbook không được dùng.** On-call không tìm thấy runbook trong incident channel.

*Gợi ý:* Xem discoverability, link freshness, permissions, training và runbook fit. Đừng kết luận người trực bỏ qua tài liệu.

**Tình huống I — Canary không dừng rollout.** CPU và pod health bình thường nhưng business completion giảm.

*Gợi ý:* Detective/mitigating control gap ở signal coverage và auto-stop criteria. Xác minh telemetry, threshold và rollout controller.

**Tình huống J — Rollback làm lỗi schema.** Code cũ không tương thích với migration đã chạy.

*Gợi ý:* Rollback action là mitigation nhưng compatibility gap trong expand/contract migration làm recovery khó. Kiểm tra schema lifecycle control.

**Tình huống K — Queue backlog kéo dài sau khi origin phục hồi.**

*Gợi ý:* Origin trigger đã hết; consumer capacity, retry schedule và replay policy có thể là factors kéo dài impact; recovery control cần backlog drain/age gates.

**Tình huống L — Hai sự kiện trùng thời điểm.** Network packet loss tăng cùng lúc một deploy nhưng trace không đi qua path bị deploy.

*Gợi ý:* Ghi correlation và counter-evidence; không gán deploy là trigger nếu thiếu causal path.

**Tình huống M — Một access review bị bỏ lỡ.** Credential dư quyền tồn tại nhưng không được sử dụng trong incident.

*Gợi ý:* Có thể là control gap governance, nhưng không gọi là contributing factor của impact nếu chưa có quan hệ nhân quả. Đưa vào risk register/follow-up phù hợp.

**Tình huống N — Customer report phát hiện lỗi trước alert.**

*Gợi ý:* Xác định alert coverage, threshold và detection gap; phân biệt thời điểm customer observation với actual onset.

## 24. Checklist phân biệt trigger, contributing factor và control gap

**Causal model**

- [ ] Đã tách symptom, impact, trigger, failure mechanism và recovery.
- [ ] Trigger được gắn với mốc thời gian và evidence cụ thể.
- [ ] Contributing factors có giải thích ảnh hưởng đến likelihood, severity, scope hoặc duration.
- [ ] Control gap xác định control objective, loại gap và phạm vi.
- [ ] Không ép incident vào một nguyên nhân duy nhất nếu có nhiều nhánh.

**Evidence**

- [ ] Timeline có timezone, source và giới hạn timestamp.
- [ ] Causal claims có evidence hỗ trợ và counter-evidence.
- [ ] Đã xem xét alternative hypotheses và các sự kiện chỉ tương quan.
- [ ] Đã so sánh cohort/path khi phù hợp.
- [ ] Counterfactual được dùng như câu hỏi kiểm tra, không phải bằng chứng tự thân.
- [ ] Control được đánh giá theo design, implementation, coverage, operation và effectiveness.

**Blameless review**

- [ ] Phân tích quyết định theo thông tin/công cụ/quyền tại thời điểm đó.
- [ ] Câu hỏi phỏng vấn tập trung vào bối cảnh và cơ chế hệ thống.
- [ ] Tránh gán lỗi cá nhân hoặc dùng ngôn ngữ buộc tội.
- [ ] Unknowns và confidence được ghi rõ.

**Improvement**

- [ ] Action item gắn với causal claim hoặc control gap cụ thể.
- [ ] Có owner, priority, due date và acceptance criteria.
- [ ] Có test/diễn tập chứng minh control hoạt động.
- [ ] Có kế hoạch theo dõi hiệu quả sau triển khai.

## Ghi nhớ

**Trigger giải thích điều gì làm failure path bắt đầu biểu hiện; contributing factors giải thích vì sao sự cố dễ xảy ra hơn, nặng hơn hoặc kéo dài hơn; control gaps giải thích hàng rào nào đáng lẽ ngăn, phát hiện, giới hạn hoặc hỗ trợ phục hồi nhưng không đạt mục tiêu.** Chúng có thể liên quan nhưng không phải các nhãn thay thế cho nhau.

Hãy dựng timeline, xác định cơ chế, kiểm tra evidence và counter-evidence, phân tích controls từ thiết kế đến hiệu quả thực tế, rồi viết causal statement trung tính. Một postmortem có ích không dừng ở việc gọi tên trigger; nó biến hiểu biết về contributing factors và control gaps thành những thay đổi có owner, tiêu chí chấp nhận và bài kiểm tra chứng minh rủi ro đã giảm.
