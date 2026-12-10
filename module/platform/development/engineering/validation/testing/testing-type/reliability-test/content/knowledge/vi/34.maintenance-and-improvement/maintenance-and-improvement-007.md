# Quản lý người phụ trách và thời hạn xử lý khoảng trống

## Mục tiêu học tập

Sau bài học, người học có thể:

- Ghi nhận khoảng trống reliability từ kiểm thử, incident, review kiến trúc và quan sát vận hành thành các hạng mục có thể theo dõi.
- Đánh giá mức độ rủi ro và ưu tiên xử lý dựa trên tác động nghiệp vụ, khả năng xảy ra, phạm vi ảnh hưởng và mức độ không chắc chắn.
- Chỉ định một người chịu trách nhiệm cuối cùng, các bên phối hợp và người có quyền chấp nhận rủi ro.
- Đặt thời hạn xử lý có cơ sở, xét tới mức độ khẩn cấp, phụ thuộc, effort và cửa sổ triển khai.
- Chia khoảng trống lớn thành hành động cụ thể có đầu ra, tiêu chí hoàn tất và bằng chứng xác minh.
- Theo dõi tuổi tồn đọng, quá hạn, blocker, rủi ro tạm thời và hiệu quả sau khi đóng.
- Tích hợp action tracking vào quy trình reliability test, incident review, release và SLO review.

## 1. Khoảng trống reliability là gì?

Trong kiểm thử độ tin cậy, một khoảng trống (gap) là khác biệt giữa hành vi hoặc năng lực hiện tại của hệ thống với yêu cầu, mục tiêu hay biện pháp kiểm soát đã xác định. Khoảng trống có thể được phát hiện qua test fail, fault injection, soak test, failover/restore drill, incident review, SLO review, audit cấu hình hoặc quan sát production.

Ví dụ:

- Test cho thấy retry không có jitter làm số lần gọi dependency tăng mạnh khi dependency chậm.
- Bài restore vượt RTO vì phải chờ cấp quyền KMS thủ công.
- Queue không có giới hạn và oldest-message age tiếp tục tăng khi consumer bị chậm.
- Không có transaction ledger nên không thể chứng minh RPO sau một lần phục hồi.
- Runbook có bước chuyển writer nhưng không có bằng chứng fencing writer cũ.
- Alert phát hiện CPU cao nhưng không phát hiện business transaction failure hoặc queue age.
- Một test quan trọng bị quarantine nhiều tuần mà chưa có biện pháp kiểm soát thay thế.

Một phát hiện chỉ trở thành hành động cải tiến có thể quản lý khi nó được mô tả đủ rõ: điều gì đang thiếu, tại sao quan trọng, phạm vi nào bị ảnh hưởng, ai chịu trách nhiệm, khi nào cần xử lý và bằng chứng nào xác nhận đã khắc phục.

Không nên quản lý mọi phát hiện như một task chung chung. “Cải thiện reliability” quá rộng để giao và xác minh. Hãy diễn đạt thành kết quả cụ thể, ví dụ: “Giới hạn fallback concurrency ở mức đã được database owner phê duyệt và chứng minh p99/DB QPS vẫn trong guardrail khi cache unavailable”.

## 2. Nguồn phát hiện và cách ghi nhận gap

Khoảng trống có thể đến từ nhiều nguồn. Mỗi nguồn cung cấp một loại bằng chứng và mức độ chắc chắn khác nhau.

| Nguồn | Ví dụ phát hiện | Bằng chứng nên liên kết |
| --- | --- | --- |
| Load/stress/soak test | Latency tăng, memory leak, queue không drain | Scenario version, workload, metric, log và test run ID. |
| Fault injection | Circuit breaker không mở hoặc blast radius vượt phạm vi | Fault profile, target, timeline, trace và guardrail. |
| Failover/DR exercise | RTO/RPO không đạt, fencing thiếu | Recovery timeline, watermark, transaction ledger và runbook. |
| Incident/postmortem | Retry storm, data mismatch, phát hiện chậm | Incident ID, timeline, RCA và business impact. |
| Production telemetry | Error budget burn, dependency latency, stale data | Dashboard, SLI window, trace và alert history. |
| Architecture/security review | Shared failure domain, quyền khẩn cấp quá rộng | Design decision, threat/risk analysis và policy reference. |
| Maintenance/release | Migration không resume được, drain thiếu | Release ID, deployment log, migration checkpoint. |
| SLO/capacity review | Workload forecast vượt headroom hoặc RTO mới chưa đáp ứng | Forecast, SLO revision, capacity model và test baseline. |

Khi ghi nhận, giữ lại nguồn gốc để người khác truy ngược được. Không chỉ chép một câu kết luận từ cuộc họp; gắn link hoặc ID của test run, incident, dashboard, trace, commit hay tài liệu vận hành theo quy tắc lưu trữ của tổ chức.

### 2.1 Phân biệt gap đã xác nhận và giả thuyết

Một số phát hiện đã có bằng chứng trực tiếp; một số mới là giả thuyết cần kiểm tra. Dùng trạng thái rõ ràng:

- **Confirmed:** có bằng chứng cho thấy yêu cầu/guardrail bị vi phạm hoặc năng lực còn thiếu.
- **Suspected:** có dấu hiệu nhưng chưa đủ bằng chứng để kết luận.
- **Accepted limitation:** giới hạn đã biết, được người có thẩm quyền chấp nhận trong phạm vi và thời hạn xác định.
- **Not applicable:** đã đánh giá và có lý do rõ ràng vì sao không áp dụng.
- **Duplicate:** cùng một vấn đề đã được quản lý ở một action khác; phải liên kết thay vì tạo hai luồng xử lý độc lập.

Không biến một giả thuyết thành bug đã xác nhận chỉ vì nó nghe hợp lý. Với gap suspected, hành động đầu tiên có thể là thu thập bằng chứng hoặc chạy một thử nghiệm xác minh, kèm thời hạn và owner.

## 3. Viết mô tả gap có thể hành động

Một bản ghi tốt cần đủ thông tin để người nhận hiểu vấn đề mà không phải dựng lại toàn bộ cuộc trao đổi.

Nội dung tối thiểu:

1. **Title:** mô tả ngắn kết quả hoặc rủi ro cần xử lý.
2. **Observed condition:** điều gì đã xảy ra, trong điều kiện nào.
3. **Expected condition:** yêu cầu, SLI/SLO, RTO/RPO hoặc invariant nào cần đạt.
4. **Impact:** tác động tới người dùng, nghiệp vụ, dữ liệu hoặc khả năng phục hồi.
5. **Scope:** service, endpoint, region, tenant, phiên bản và môi trường liên quan.
6. **Evidence:** test run, metric, trace, log, ledger hoặc incident reference.
7. **Uncertainty:** phần đã xác nhận, giả thuyết và dữ liệu còn thiếu.
8. **Proposed outcome:** trạng thái mong muốn sau khi xử lý.

Ví dụ mô tả chưa đủ:

> Retry đang có vấn đề, cần sửa sớm.

Ví dụ mô tả có thể hành động:

> Trong scenario `dependency-latency-v4` ở 250 RPS, khi inventory API tăng latency lên 2 giây, order service tạo trung bình 4,8 attempt cho mỗi logical request và queue age vượt 90 giây. SLO p99 bị vi phạm ở hai endpoint không trực tiếp gọi inventory. Cần giới hạn retry theo deadline, thêm jitter và bulkhead cho inventory; xác minh lại bằng cùng workload/fault profile, đo attempt ratio, p99, queue age và business duplicate.

Mô tả thứ hai giúp xác định phạm vi, cơ chế, biện pháp dự kiến và cách xác minh. Owner có thể đề xuất giải pháp khác, nhưng phải đáp ứng kết quả mong đợi và tiêu chí bằng chứng.

## 4. Ưu tiên theo rủi ro, không chỉ theo độ dễ làm

Không phải mọi gap đều có cùng mức khẩn cấp. Một lỗi có thể dễ sửa nhưng tác động nhỏ; một khoảng trống về backup key hoặc fencing có thể ít xuất hiện nhưng hậu quả rất lớn.

Đánh giá tối thiểu các chiều:

- **Impact:** mức ảnh hưởng tới critical journey, dữ liệu, doanh thu, an toàn hoặc nghĩa vụ dịch vụ.
- **Likelihood/exposure:** khả năng xảy ra hoặc tần suất hệ thống tiếp xúc với điều kiện đó.
- **Blast radius:** số service, region, tenant hoặc người dùng có thể bị ảnh hưởng.
- **Detectability:** khả năng phát hiện trước khi hậu quả lan rộng.
- **Recovery difficulty:** thời gian, thao tác và dependency cần để phục hồi.
- **Evidence confidence:** mức chắc chắn của bằng chứng và giả định.
- **Existing controls:** biện pháp giảm thiểu đang có và mức hiệu quả đã được chứng minh.

### 4.1 Ma trận ưu tiên đơn giản

Có thể dùng ma trận impact và likelihood như điểm khởi đầu:

| Impact \ Likelihood | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Thấp | P4 – theo dõi | P4 – kế hoạch | P3 – xử lý theo lịch |
| Trung bình | P3 – kế hoạch | P3 – ưu tiên | P2 – sớm |
| Cao | P2 – sớm | P1 – khẩn | P1 – khẩn |

Đây là ví dụ phân loại, không phải chuẩn bắt buộc. Tổ chức cần định nghĩa ý nghĩa của từng mức và điều chỉnh theo risk appetite. Một gap có thể được nâng ưu tiên dù likelihood thấp nếu hậu quả là mất dữ liệu không thể phục hồi hoặc vi phạm nghĩa vụ quan trọng.

### 4.2 Không để điểm số che mất rủi ro đặc biệt

Điểm tổng hợp có thể giúp sắp xếp danh sách nhưng không thay thế phán đoán kỹ thuật. Một vấn đề về authorization, data integrity, split-brain hoặc khả năng giải mã backup có thể cần xử lý ngay dù điểm likelihood thấp.

Hãy ghi rõ lý do khi ưu tiên khác với ma trận. Nếu một rủi ro được chấp nhận tạm thời, phải có người có thẩm quyền, phạm vi, biện pháp bù trừ và ngày hết hạn chấp nhận.

### 4.3 Kết nối với SLO và error budget

Gap làm tiêu thụ error budget nhanh hoặc đe dọa critical SLO thường cần ưu tiên cao. Tuy nhiên, availability error budget không phản ánh đầy đủ correctness, data loss hoặc security impact. Cần xét các invariant nghiệp vụ và recovery objective song song.

Ví dụ:

- p99 vượt SLO trong giờ peak: ưu tiên theo mức độ ảnh hưởng và tần suất.
- RPO không chứng minh được vì thiếu ledger: rủi ro bằng chứng và phục hồi cần owner rõ, dù chưa quan sát thấy mất dữ liệu.
- Duplicate payment trong test: ưu tiên cao vì correctness và tác động tài chính, dù availability vẫn xanh.

## 5. Chỉ định người phụ trách rõ ràng

Mỗi gap cần một **Accountable Owner** chịu trách nhiệm cuối cùng về việc đưa vấn đề tới kết quả đã thống nhất. Có thể có nhiều người thực hiện, nhưng không nên để trách nhiệm cuối cùng thuộc về một nhóm chung chung.

Vai trò thường gặp:

- **Accountable Owner:** chịu trách nhiệm về kết quả, cập nhật trạng thái, điều phối và xin quyết định khi có blocker.
- **Implementer:** thực hiện thay đổi code, cấu hình, hạ tầng hoặc runbook.
- **Reliability/Test Owner:** cập nhật scenario, chạy xác minh và lưu bằng chứng.
- **Service/Business Owner:** xác nhận mức chấp nhận được của hành vi và tác động nghiệp vụ.
- **Dependency Owner:** xử lý thành phần phụ thuộc như database, network, broker hoặc provider.
- **Risk Approver:** người có quyền chấp nhận rủi ro còn lại theo quy trình.

Một người có thể giữ nhiều vai trò ở nhóm nhỏ. Điều quan trọng là trách nhiệm và quyền quyết định không bị mơ hồ.

### 5.1 Dùng RACI khi có nhiều nhóm

RACI giúp làm rõ ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần tham vấn và ai cần được thông báo.

| Công việc | Service Owner | Implementer | Test/Reliability | Dependency Owner | Risk Approver |
| --- | --- | --- | --- | --- | --- |
| Xác định impact và outcome | A | C | R/C | C | I |
| Thiết kế giải pháp | A | R | C | C | I |
| Triển khai thay đổi | A | R | C | C | I |
| Xác minh bằng test | A | C | R | C | I |
| Chấp nhận rủi ro còn lại | C | I | C | C | A/R |

`R` là Responsible, `A` là Accountable, `C` là Consulted, `I` là Informed. Mỗi action nên có một Accountable Owner duy nhất; nếu cần nhiều bên chịu trách nhiệm cho các phần khác nhau, tách thành các action liên kết.

### 5.2 Owner phải có quyền và năng lực phù hợp

Không giao một gap cho người không có quyền truy cập, quyền thay đổi hoặc khả năng điều phối dependency cần thiết. Nếu owner phụ thuộc team khác, ghi dependency và người liên hệ; owner chính vẫn chịu trách nhiệm theo dõi tới khi kết quả đạt.

Khi thay đổi nhân sự hoặc tổ chức, phải chuyển giao owner bằng một handoff rõ ràng: bối cảnh, bằng chứng, quyết định đã có, việc còn lại, deadline và link artifact. Không để action ở trạng thái “unassigned” kéo dài.

## 6. Đặt thời hạn có cơ sở

Deadline cần phản ánh mức rủi ro và công việc thực tế. Không nên đặt mọi việc là “ASAP” hoặc chọn ngày chỉ để làm dashboard xanh.

Khi ước lượng deadline, xét:

- Mức ưu tiên và thời gian phơi nhiễm với rủi ro.
- Effort triển khai, review, rollout và rollback.
- Dependency bên ngoài và thời gian chờ phê duyệt.
- Maintenance window, release freeze và lịch peak.
- Thời gian cần để thu thập baseline và chạy test xác minh.
- Khả năng có biện pháp giảm thiểu tạm thời trong lúc chờ fix lâu dài.
- Năng lực của owner và các công việc ưu tiên khác.

### 6.1 Deadline theo lớp ưu tiên

Ví dụ một chính sách nội bộ có thể quy định:

| Mức | Ý nghĩa | Mốc phản hồi/định hướng |
| --- | --- | --- |
| P1 | Rủi ro nghiêm trọng, impact lớn hoặc kiểm soát quan trọng đang thiếu | Có owner ngay, kế hoạch containment tức thời và deadline fix được incident/risk owner phê duyệt. |
| P2 | Rủi ro cao, có thể ảnh hưởng SLO hoặc recovery | Kế hoạch và owner trong thời gian ngắn; ưu tiên trong sprint/release gần nhất. |
| P3 | Rủi ro trung bình, có workaround hoặc phạm vi giới hạn | Đưa vào kế hoạch release/sprint đã thống nhất. |
| P4 | Cải thiện nhỏ hoặc rủi ro thấp | Lên backlog có lịch xem xét, không để mất dấu. |

Các mốc cụ thể phải do tổ chức thống nhất theo quy mô và risk appetite. Không áp dụng một bảng thời gian mẫu như SLA mặc định nếu chưa được phê duyệt.

### 6.2 Tách deadline triển khai và deadline xác minh

Một thay đổi được merge không có nghĩa gap đã đóng. Cần tách các mốc:

- **Containment due:** hoàn thành biện pháp giảm tác động tạm thời.
- **Implementation due:** thay đổi chính được triển khai.
- **Verification due:** test hoặc phép đo chứng minh kết quả.
- **Review/expiry date:** ngày xem lại nếu rủi ro được chấp nhận tạm thời.

Ví dụ, đội có thể giới hạn retry ngay trong ngày để giảm blast radius, nhưng cần thêm một sprint để triển khai deadline propagation và chạy fault test. Ghi riêng hai mốc giúp người theo dõi biết hệ thống đang được bảo vệ tạm thời hay đã xử lý tận gốc.

### 6.3 Dùng ngày cụ thể và cập nhật dự báo

Ghi ngày có timezone hoặc quy ước lịch rõ. Nếu deadline thay đổi, lưu ngày cũ, ngày mới, lý do và người chấp thuận. Không âm thầm đẩy ngày để xóa dấu quá hạn.

Nếu chưa thể đưa ra deadline đáng tin cậy, đặt một mốc ngắn cho việc phân tích/ước lượng và một owner. “Chưa biết” không nên trở thành trạng thái không có thời hạn.

## 7. Chia gap lớn thành các action có thể hoàn tất

Một gap có thể cần nhiều nhóm và nhiều giai đoạn. Chia nhỏ theo đầu ra có thể kiểm chứng, không chia chỉ theo tên team.

Ví dụ gap “RTO restore database vượt mục tiêu” có thể tách:

1. Đo thời gian từng bước restore và xác định bottleneck.
2. Tự động hóa quyền truy cập backup catalog/KMS.
3. Tối ưu provisioning và network path.
4. Điều chỉnh parallel restore hoặc log replay theo hướng được hỗ trợ.
5. Bổ sung transaction ledger và reconciliation automation.
6. Chạy lại restore drill với dataset đại diện.
7. Cập nhật runbook và đào tạo người trực.

Mỗi action có owner, deadline, dependency và acceptance criteria riêng. Gap cha chỉ đóng khi các action bắt buộc hoàn tất hoặc rủi ro còn lại được chấp nhận đúng thẩm quyền.

### 7.1 Acceptance criteria phải đo được

Tiêu chí hoàn tất nên mô tả kết quả thay vì hoạt động:

| Mô tả yếu | Tiêu chí hoàn tất tốt hơn |
| --- | --- |
| Thêm circuit breaker | Trong fault scenario đã version, breaker mở đúng ngưỡng, request mới không vượt retry budget và recovery không tạo burst. |
| Cải thiện backup | Restore drill khôi phục dữ liệu tới recovery point đã ghi, transaction ledger được đối chiếu và RTO/RPO nằm trong mục tiêu. |
| Sửa queue | Queue có capacity hữu hạn, oldest age được cảnh báo và backlog drain trong giới hạn sau overload. |
| Cập nhật runbook | Người trực khác tác giả thực hiện drill theo runbook và hoàn thành các bước trong thời gian mục tiêu. |
| Làm test ổn định | Test có flake rate được đo, artifact khi fail đầy đủ và không quarantine lỗi correctness. |

### 7.2 Definition of Done cho reliability action

Một action có thể yêu cầu:

- Thay đổi được review và triển khai đúng môi trường.
- Cấu hình/feature flag/rollback path được ghi nhận.
- Test tương ứng chạy với workload và fault profile đã thống nhất.
- Metric/trace/ledger chứng minh tiêu chí đạt.
- Runbook, alert hoặc dashboard được cập nhật nếu liên quan.
- Owner nghiệp vụ hoặc service xác nhận outcome.
- Rủi ro còn lại và giới hạn áp dụng được ghi rõ.

Không đóng action chỉ vì PR merged hoặc task chuyển sang Done nếu acceptance criteria chưa có bằng chứng.

## 8. Quản lý dependency và blocker

Một action có thể bị chặn bởi team khác, vendor, security review, procurement, maintenance window hoặc môi trường test. Blocker cần được ghi thành dữ liệu quản lý:

- Mô tả điều đang chặn và vì sao.
- Dependency owner hoặc bên cần quyết định.
- Ngày bắt đầu blocker và lần cập nhật gần nhất.
- Tác động tới deadline và rủi ro trong thời gian chờ.
- Biện pháp tạm thời và ngày hết hạn.
- Ngày escalation nếu chưa được giải quyết.

Không chuyển trạng thái sang “blocked” rồi bỏ quên. Accountable Owner vẫn theo dõi, cập nhật dự báo và escalation theo quy trình.

### 8.1 Dependency graph cho action

Ví dụ, restore drill có thể phụ thuộc:

```text
Backup catalog access
          |
          v
KMS / recovery identity ready
          |
          v
Recovery environment provisioned
          |
          v
Database restore + log replay
          |
          v
Cross-system reconciliation
          |
          v
Business validation and RTO/RPO report
```

Nếu một bước trễ, các bước sau cũng trễ. Ghi dependency giúp lập deadline thực tế và xác định đường găng. Có thể chạy song song các phần độc lập như chuẩn bị môi trường và xác minh ledger, nhưng không được bỏ qua điều kiện phụ thuộc.

### 8.2 Escalation

Escalate khi:

- P1/P2 không có owner hoặc không có containment.
- Blocker vượt quá thời hạn đã thống nhất.
- Deadline có nguy cơ trễ và rủi ro trong thời gian chờ tăng.
- Dependency owner không xác nhận kế hoạch.
- Cần quyết định chấp nhận rủi ro vượt thẩm quyền của service owner.
- Có bằng chứng mới cho thấy impact hoặc blast radius lớn hơn.

Escalation cần mang theo dữ liệu: gap, impact, deadline, blocker, lựa chọn xử lý, rủi ro mỗi lựa chọn và quyết định cần có. Tránh chỉ gửi thông báo “đang bị block”.

## 9. Quản lý rủi ro tạm thời và chấp nhận rủi ro

Không phải gap nào cũng có thể xử lý ngay. Trong thời gian chờ, cần biện pháp bù trừ (compensating control) để giảm exposure.

Ví dụ:

- Chưa có circuit breaker: giảm concurrency tới dependency và bật alert theo queue age.
- Restore chưa đạt RTO: giữ DR capacity ấm hơn hoặc tăng tần suất diễn tập cho tới khi cải thiện.
- Test correctness đang flaky: giữ một kiểm tra đối soát độc lập và chạy test trong job riêng có owner.
- Fencing chưa tự động: yêu cầu xác minh hai người và giữ write path cũ bị khóa bằng policy.

Một quyết định chấp nhận rủi ro cần ghi:

- Rủi ro cụ thể và phạm vi áp dụng.
- Lý do chưa xử lý ngay.
- Người có thẩm quyền phê duyệt.
- Biện pháp bù trừ và cách theo dõi.
- Ngày hết hạn hoặc ngày xem xét lại.
- Điều kiện khiến quyết định phải được xem lại sớm.

Risk acceptance không phải cách đóng gap vĩnh viễn. Khi hết hạn, cần xử lý, gia hạn có phê duyệt hoặc nâng cấp mức rủi ro. Nếu điều kiện vận hành thay đổi, ví dụ traffic tăng hoặc dependency mới được thêm, quyết định cũ có thể không còn hợp lệ.

## 10. Theo dõi trạng thái, tuổi tồn đọng và deadline

Một workflow đơn giản có thể gồm:

```text
New
  |
  v
Triaged
  |
  v
Assigned
  |
  v
In progress ------> Blocked
  |                    |
  |<-------------------+
  v
Ready for verification
  |
  +---- Fail ----> In progress
  |
  v
Verified
  |
  v
Closed
```

Các trạng thái cần có định nghĩa rõ. `Verified` nghĩa là acceptance criteria có bằng chứng đạt; `Closed` nghĩa là owner/approver đã chấp nhận kết quả và artifact được lưu. Nếu quy trình đơn giản không cần hai trạng thái riêng, vẫn phải giữ bước xác minh trước khi đóng.

### 10.1 Aging và overdue

Theo dõi:

- **Age:** thời gian từ khi gap được tạo tới hiện tại hoặc lúc đóng.
- **Time in state:** thời gian nằm ở từng trạng thái.
- **Overdue:** đã qua deadline mà chưa đạt trạng thái yêu cầu.
- **Blocked age:** thời gian liên tục bị chặn.
- **Reopen count:** số lần action bị mở lại sau khi xác minh.
- **Risk exposure time:** thời gian hệ thống vận hành khi gap còn tồn tại.

Một gap P1 tồn tại 2 ngày có thể cần escalation khác với gap P4 tồn tại 60 ngày. Dashboard cần lọc theo priority, critical service và loại rủi ro, không chỉ hiển thị tổng số task.

### 10.2 WIP và khả năng hoàn thành

Quá nhiều action đang làm cùng lúc làm giảm khả năng hoàn tất. Có thể giới hạn work in progress theo team hoặc loại công việc, ưu tiên đóng các action gần hoàn thành có rủi ro cao và tránh tạo nhiều ticket trùng.

Không tối ưu số lượng task Done bằng cách chia nhỏ quá mức hoặc đóng action chưa có bằng chứng. Chất lượng hoàn tất quan trọng hơn throughput task đơn thuần.

## 11. Dashboard và chỉ số quản lý gap

Một dashboard reliability action có thể gồm:

| Chỉ số | Cách đọc | Câu hỏi quản lý |
| --- | --- | --- |
| Open gaps theo priority | Số gap P1/P2/P3/P4 đang mở | Rủi ro nghiêm trọng nào còn tồn tại? |
| Overdue rate | Tỷ lệ action quá hạn trên action đến hạn | Kế hoạch có thực tế và owner có đủ nguồn lực không? |
| Median/p90 age | Tuổi tồn đọng trung vị và tail | Có nhóm gap bị bỏ quên lâu không? |
| Time to assign | Thời gian từ triage tới có owner | Gap có được tiếp nhận nhanh không? |
| Time to verify | Từ assigned tới có bằng chứng đạt | Nút thắt nằm ở implementation hay verification? |
| Blocked age | Thời gian action bị chặn | Dependency nào cần escalation? |
| Reopen rate | Tỷ lệ action mở lại sau verify | Acceptance criteria hoặc fix có thiếu không? |
| Risk accepted expiring | Số quyết định risk acceptance sắp hết hạn | Có biện pháp tạm thời cần xem lại không? |
| Verification coverage | Tỷ lệ action có test/evidence reference | Có đóng dựa trên bằng chứng không? |
| Repeat incident/gap | Vấn đề tương tự tái xuất hiện | Cải tiến có xử lý đúng cơ chế không? |

Không dùng một KPI để đánh giá cá nhân. Các chỉ số này nhằm phát hiện điểm nghẽn của hệ thống cải tiến và rủi ro còn tồn tại, không phải khuyến khích đóng ticket nhanh bằng mọi giá.

## 12. Ví dụ: quản lý gap từ một bài failover test

Giả sử bài kiểm thử failover database cho kết quả:

- RTO thực tế 11 phút, trong khi mục tiêu là 5 phút.
- Có 7 giao dịch đã được xác nhận nhưng chưa xuất hiện sau recovery.
- Runbook yêu cầu một thao tác cấp quyền KMS thủ công.
- Replication lag không được cảnh báo theo ngưỡng nghiệp vụ.
- Bằng chứng transaction ledger chỉ được lưu trong test runner.

### 12.1 Tạo các gap riêng

| Gap | Priority minh họa | Owner phù hợp | Acceptance criteria |
| --- | --- | --- | --- |
| RTO vượt mục tiêu do cấp quyền KMS thủ công | P1/P2 theo criticality | DR/Platform Owner | Recovery identity được chuẩn bị theo policy; drill mới đạt RTO mục tiêu. |
| 7 giao dịch confirmed chưa đối chiếu | P1 | Database/Business Service Owner | Từng transaction được phân loại và giải quyết; không còn unknown trong ledger. |
| Thiếu alert replication lag | P2 | Database Observability Owner | Alert kích hoạt ở ngưỡng đã duyệt và có runbook xử lý. |
| Ledger phụ thuộc test runner | P2 | Reliability Test Owner | Ledger lưu ở nguồn độc lập, có transaction ID và được đối chiếu sau restore. |

Không nên gộp cả bốn thành một ticket “sửa DR”. Chúng có owner, dependency và cách xác minh khác nhau. Có thể liên kết chúng dưới một gap cha hoặc incident action group.

### 12.2 Đặt thời hạn và biện pháp tạm thời

Trong khi automation KMS chưa hoàn tất, có thể yêu cầu recovery identity được xác minh trước diễn tập, có người trực chịu trách nhiệm và checklist truy cập được kiểm tra. Biện pháp này có ngày hết hạn và không được xem là fix lâu dài.

Với bảy giao dịch chưa đối chiếu, ưu tiên điều tra ngay vì liên quan correctness. Không chờ tới khi tối ưu RTO xong mới xử lý dữ liệu. Các action độc lập có thể chạy song song nhưng phải có một owner điều phối tổng thể.

### 12.3 Xác minh đóng

Sau khi triển khai:

1. Chạy lại cùng scenario version hoặc ghi rõ khác biệt.
2. Đo từng giai đoạn RTO và xác nhận tổng thời gian.
3. Dùng ledger độc lập để đối chiếu transaction confirmed.
4. Kiểm tra alert replication lag và hành động runbook.
5. Lưu log, metric, watermark và report.
6. Service owner xác nhận kết quả; risk approver xem xét các giới hạn còn lại.

Chỉ đóng các gap có acceptance criteria đạt. Nếu RTO đã đạt nhưng data reconciliation còn unknown, gap dữ liệu vẫn mở.

## 13. Mẫu bản ghi gap và action

Có thể dùng cấu trúc sau trong issue tracker hoặc risk register:

```text
Gap ID:
Title:
Source / evidence reference:
Service / environment / release:
Observed condition:
Expected condition (SLI/SLO/RTO/RPO/invariant):
Business and technical impact:
Scope / blast radius:
Confidence: confirmed / suspected / accepted limitation
Priority and rationale:

Accountable owner:
Implementer(s):
Test / verification owner:
Dependency owner(s):
Risk approver (if needed):

Containment action:
Implementation action:
Acceptance criteria:
Verification scenario / evidence:
Dependencies / blockers:
Implementation due:
Verification due:
Risk review / expiry date:
Status:
Last update:
Decision log:
```

Một action con có thể có mẫu riêng nhưng cần liên kết về gap cha. Không ghi secret, token hoặc payload nhạy cảm; dùng ID và tham chiếu có kiểm soát truy cập.

## 14. Họp review và quy tắc cập nhật

Review gap nên tập trung vào quyết định và rủi ro, không chỉ đọc danh sách task.

Một nhịp review có thể gồm:

1. P1/P2 mới và thay đổi impact.
2. Gap chưa có owner hoặc chưa có deadline.
3. Action quá hạn và blocker cần escalation.
4. Risk acceptance sắp hết hạn.
5. Action chờ verification hoặc bị reopen.
6. Incident/test mới phát hiện gap trùng hoặc gap mới.
7. Quyết định cần service owner/risk approver.

Tần suất review phụ thuộc criticality và tốc độ thay đổi. P1 có thể cần theo dõi hàng ngày trong incident window; backlog P3/P4 có thể xem trong sprint hoặc reliability review định kỳ. Không áp một cadence giống nhau cho mọi mức.

Owner cập nhật khi có thay đổi thực chất: tiến độ, blocker, deadline forecast, bằng chứng mới hoặc risk decision. Một trạng thái “in progress” không có ghi chú trong nhiều tuần không giúp người quản lý biết điều gì đang xảy ra.

## 15. Những lỗi thường gặp khi quản lý gap

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Giao cho một team thay vì một owner | Không ai chịu trách nhiệm cuối cùng. | Chỉ định một Accountable Owner và các contributor. |
| Mô tả quá chung | Không thể ước lượng, triển khai hoặc xác minh. | Ghi observed/expected condition, impact và evidence. |
| Đặt mọi deadline là ASAP | Không phân biệt mức khẩn và không dự báo được năng lực. | Ưu tiên theo rủi ro, tách containment/implementation/verification due. |
| Chỉ đóng khi PR merge | Chưa chứng minh hành vi reliability đã cải thiện. | Yêu cầu test, metric, ledger hoặc drill đạt acceptance criteria. |
| Quên dependency và blocker | Deadline trễ nhưng không có escalation. | Ghi dependency owner, blocked age và ngày escalation. |
| Chấp nhận rủi ro không thời hạn | Biện pháp tạm thời trở thành trạng thái vĩnh viễn. | Ghi approver, compensating control và expiry/review date. |
| Gộp nhiều vấn đề vào một ticket | Owner và bằng chứng của từng vấn đề không rõ. | Tách action theo outcome, liên kết gap cha. |
| Đẩy deadline mà không lưu lịch sử | Mất dấu mức trễ và quyết định. | Lưu due date cũ/mới, lý do và approver. |
| Đo hiệu quả bằng số ticket Done | Khuyến khích đóng nhanh nhưng không xử lý rủi ro. | Theo dõi verification coverage, reopen và repeat incident. |
| Không xem lại sau thay đổi workload/SLO | Risk acceptance hoặc priority cũ không còn đúng. | Tái đánh giá khi context và exposure thay đổi. |

## 16. Checklist trước khi đóng một reliability gap

- [ ] Gap có mô tả observed/expected condition và impact cụ thể.
- [ ] Nguồn phát hiện và bằng chứng có thể truy vết.
- [ ] Priority có lý do theo risk/exposure, không chỉ theo effort.
- [ ] Có một Accountable Owner và các vai trò phối hợp rõ.
- [ ] Deadline triển khai và xác minh có cơ sở.
- [ ] Dependency, blocker và escalation được quản lý.
- [ ] Biện pháp tạm thời có owner và ngày hết hạn nếu cần.
- [ ] Acceptance criteria đo được và gắn với SLI/SLO/RTO/RPO/invariant phù hợp.
- [ ] Thay đổi đã triển khai trong phạm vi mục tiêu.
- [ ] Reliability test hoặc phép đo độc lập xác minh kết quả.
- [ ] Artifact, metric, log, trace hoặc ledger được lưu và liên kết.
- [ ] Không còn giao dịch unknown hoặc rủi ro quan trọng bị bỏ sót.
- [ ] Risk approver đã chấp nhận giới hạn còn lại nếu có.
- [ ] Gap cha và action liên quan được cập nhật nhất quán.
- [ ] Có ngày review tiếp theo nếu rủi ro vẫn được chấp nhận tạm thời.

## Kết luận

Quản lý khoảng trống reliability cần biến phát hiện từ test, incident và vận hành thành hành động có owner, deadline, dependency và tiêu chí hoàn tất rõ ràng. Ưu tiên theo tác động và exposure, chỉ định một người chịu trách nhiệm cuối cùng, tách containment khỏi fix và verification, đồng thời theo dõi tuổi tồn đọng, blocker và risk acceptance. Một gap chỉ nên đóng khi có bằng chứng cho thấy hành vi hệ thống đã đạt mục tiêu hoặc rủi ro còn lại được người có thẩm quyền chấp nhận trong phạm vi và thời hạn xác định.
