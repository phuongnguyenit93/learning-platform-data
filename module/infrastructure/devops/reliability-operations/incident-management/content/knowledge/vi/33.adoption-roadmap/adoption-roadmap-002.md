# Chọn dịch vụ thí điểm và tiêu chí thành công đo được

Một tổ chức muốn nâng cao năng lực quản lý sự cố. Các nhóm đã có alert, dashboard, kênh chat và một số runbook, nhưng cách ứng phó khác nhau giữa các dịch vụ. Có nơi phân cấp severity rõ ràng; nơi khác chỉ gọi incident khi outage đã lan rộng. Một số nhóm có Incident Commander (IC) được đào tạo, nhưng quyền quyết định mitigation vẫn không rõ. Postmortem được viết không đều và action sau sự cố thường không có người xác minh. Lãnh đạo muốn triển khai một chương trình chung, nhưng nếu bắt đầu đồng loạt trên hàng chục dịch vụ thì khó biết điều gì đang hiệu quả, nhóm nào cần hỗ trợ và rủi ro nào phát sinh từ chính quá trình thay đổi.

Một dịch vụ thí điểm tốt giúp tổ chức kiểm tra quy trình, vai trò, công cụ, dữ liệu đo lường và cách huấn luyện trong phạm vi có thể kiểm soát. Tuy nhiên, chọn dịch vụ dễ nhất có thể tạo ra kết quả quá lạc quan; chọn dịch vụ quan trọng nhất có thể đưa chương trình vào rủi ro quá lớn trước khi các năng lực nền tảng sẵn sàng. Chọn theo đề xuất của một nhóm nhiệt tình mà không có baseline sẽ khiến kết quả khó đánh giá. Đặt mục tiêu “giảm MTTR 30%” mà không xác định cách tính, loại incident và chất lượng dữ liệu có thể khuyến khích phân loại severity thấp hoặc đóng incident sớm.

**Chọn pilot là quyết định cân bằng giữa giá trị học hỏi, mức độ đại diện, khả năng đo lường, sự sẵn sàng và rủi ro.** Trước khi bắt đầu, cần xác định kết quả mà chương trình muốn cải thiện, chọn một dịch vụ có owner và dữ liệu đủ tin cậy, ghi baseline, đặt outcome metrics cùng safety guardrails, rồi xác định trước điều kiện tiếp tục, điều chỉnh, dừng hoặc mở rộng. Một pilot thành công phải tạo bằng chứng có thể kiểm tra và bài học có thể áp dụng cho dịch vụ khác.

Bài học thuộc chương **Lộ trình áp dụng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này giúp lập chương trình thí điểm để đưa các năng lực đó vào vận hành có thứ tự, có người chịu trách nhiệm và có tiêu chí thành công đo được.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định kết quả kinh doanh và vận hành mà chương trình incident management cần cải thiện.
2. Đánh giá dịch vụ ứng viên theo giá trị học hỏi, mức độ đại diện, readiness, khả năng đo lường và rủi ro.
3. Áp dụng các điều kiện loại trừ trước khi chấm điểm để không chọn pilot thiếu ownership hoặc không thể vận hành an toàn.
4. Chọn phạm vi pilot đủ nhỏ để kiểm soát nhưng đủ thực tế để tạo bài học có thể nhân rộng.
5. Xác định baseline, nguồn dữ liệu, định nghĩa metric và giới hạn so sánh.
6. Viết mục tiêu SMART và acceptance criteria cho outcome, adoption và safety.
7. Phân biệt outcome metrics, process metrics, leading indicators và guardrails.
8. Đặt mục tiêu định lượng dựa trên baseline và risk, không sao chép target tùy tiện.
9. Thiết kế lộ trình triển khai theo discovery, baseline, readiness, dry run, live pilot và review.
10. Phân công sponsor, service owner, incident lead, measurement owner và các domain owner.
11. Đặt go/no-go, pause, rollback và expansion gates.
12. Đánh giá kết quả mà không nhầm tương quan với quan hệ nhân quả hoặc khuyến khích gaming.
13. Chuyển finding thành action có owner, deadline và acceptance criteria.
14. Quyết định mở rộng, điều chỉnh hoặc dừng pilot dựa trên bằng chứng.

## 2. Bắt đầu từ kết quả cần cải thiện

### 2.1. Không bắt đầu bằng danh sách công cụ

Một chương trình có thể mua incident platform, triển khai paging, tạo template postmortem và viết runbook mới nhưng vẫn không cải thiện phản ứng nếu vấn đề thực sự là:
- Không ai có authority rõ để điều phối.
- Alert không gắn với customer impact hoặc service ownership.
- Responder không biết khi nào nâng severity.
- Các workstream thay đổi hệ thống thiếu phối hợp.
- Handoff làm mất decision hoặc action đang mở.
- Recovery được tuyên bố dựa trên dashboard kỹ thuật mà thiếu data/business verification.
- Postmortem có nội dung nhưng action không được hoàn tất.
- Nhóm không được diễn tập hoặc không có thời gian thực hành.

Hãy mô tả thay đổi mong muốn trong hành vi và kết quả vận hành trước khi chọn công cụ hoặc dịch vụ.

### 2.2. Chọn một vấn đề ưu tiên

Ví dụ các vấn đề có thể chọn:
- Critical alert không được ACK trong thời gian mục tiêu.
- Incident được khai báo muộn vì không rõ severity criteria.
- Không có IC hoặc command structure khi nhiều nhóm tham gia.
- Customer update thiếu owner hoặc trễ cam kết.
- Handoff giữa ca không có read-back và action acceptance.
- Mitigation gây sự cố thứ cấp do thiếu change coordination.
- Recovery thiếu xác minh dữ liệu hoặc user journey.
- Postmortem/action follow-up không nhất quán.
- Runbook chỉ tác giả mới sử dụng được.
- Integration event/paging bị duplicate hoặc không có fallback.

Không cố giải quyết tất cả trong một pilot. Chọn một đến ba vấn đề có quan hệ rõ, có owner và có thể đo bằng dữ liệu hiện có hoặc có thể bổ sung an toàn.

### 2.3. Viết outcome statement

Một outcome statement nên nêu:
- Đối tượng và phạm vi.
- Vấn đề hiện tại.
- Hành vi/kết quả muốn thay đổi.
- Thời hạn đánh giá.
- Metric và guardrail.

Ví dụ:

> Trong phạm vi dịch vụ Checkout API, cải thiện khả năng nhận diện và điều phối major incident bằng severity criteria, IC roster, decision log và handoff chuẩn; đánh giá sau giai đoạn pilot bằng thời gian từ alert đủ điều kiện đến incident declaration, tỷ lệ critical page được ACK, độ đầy đủ của handoff và tỷ lệ recovery có business/data verification. Không làm tăng customer impact, false page hoặc thay đổi trái authority.

Outcome này cụ thể hơn mục tiêu “triển khai incident management cho Checkout”.

## 3. Tiêu chí chọn dịch vụ thí điểm

### 3.1. Giá trị học hỏi và mức độ đại diện

Dịch vụ nên giúp kiểm tra một số năng lực sẽ dùng lại ở nhiều nơi:
- Có dependency nội bộ hoặc bên thứ ba.
- Có on-call và các vai trò cần phối hợp.
- Có customer/business impact đo được.
- Có alert, telemetry và incident history.
- Có mitigation/recovery path.
- Có ít nhất một tình huống cần phối hợp giữa nhiều nhóm.
- Có thể thử runbook, communication và postmortem trong phạm vi pilot.

Một service quá đơn giản có thể không bộc lộ coordination gap. Một service quá phức tạp có thể khiến pilot bị chi phối bởi kiến trúc đặc thù. Chọn service đủ đại diện cho nhóm dịch vụ mà chương trình muốn mở rộng.

### 3.2. Readiness của service owner và đội vận hành

Đánh giá:
- Có service owner và backup rõ không?
- Có primary/secondary on-call roster?
- Có người có thể làm IC hoặc được đào tạo?
- Có domain owner cho application, platform, database, network, security và business?
- Có kênh liên lạc và escalation dự phòng?
- Có runbook hiện hành?
- Có quyền truy cập hợp lệ cho người trực?
- Có capacity tham gia training, exercise và review?
- Có sponsor sẵn sàng xử lý blocker liên nhóm?

Readiness không đòi hỏi mọi thứ hoàn hảo. Pilot có thể được chọn để sửa một số gap, nhưng không nên bắt đầu nếu không có người chịu trách nhiệm hoặc không thể dừng an toàn.

### 3.3. Khả năng đo lường

Ưu tiên dịch vụ có:
- Incident records và timestamp đủ tin cậy.
- Severity và incident type được phân loại tương đối nhất quán.
- Paging delivery/ACK data.
- Monitoring/alert history.
- Deployment/change records.
- Customer/business impact signals.
- Action tracking và postmortem history.
- Dữ liệu có thể truy cập theo policy.

Nếu dữ liệu chưa đủ, có thể bổ sung instrumentation trước pilot. Ghi rõ metric nào chưa đáng tin; không tạo baseline giả từ log không đầy đủ.

### 3.4. Mức độ rủi ro và khả năng kiểm soát

Xem xét:
- Business criticality và blast radius.
- Data sensitivity, privacy và security constraints.
- Regulatory/contractual obligations.
- Dependency complexity.
- Release/change frequency.
- Khả năng rollback hoặc forward-fix.
- Mức độ ổn định của kiến trúc.
- Mùa cao điểm, freeze window hoặc migration lớn.
- Khả năng tạo test/synthetic scenario mà không tác động khách hàng.

Dịch vụ critical không tự động bị loại. Nó có thể là pilot phù hợp nếu có sponsorship, guardrails và readiness đủ mạnh. Ngược lại, service ít critical nhưng không có owner hoặc telemetry vẫn có thể là lựa chọn kém.

## 4. Điều kiện loại trừ trước khi chấm điểm

Một số điều kiện nên là gate, không nên bù bằng điểm cao ở tiêu chí khác.

Không chọn pilot production cho tới khi có phương án xử lý nếu:
- Không xác định được accountable service owner.
- Không có người chịu trách nhiệm on-call/escalation.
- Không có authority hoặc contact để phê duyệt mitigation quan trọng.
- Không thể truy cập evidence cần thiết theo policy.
- Không có cách nhận diện customer impact hoặc xác minh recovery.
- Exercise/change có thể gây side effect nhưng không có stop/rollback path.
- Dịch vụ đang trong migration lớn hoặc incident kéo dài làm baseline không ổn định, trừ khi chính đó là mục tiêu có phê duyệt riêng.
- Data/security/legal restriction chưa được giải quyết.
- Sponsor không thể cung cấp thời gian và nguồn lực tối thiểu.

Nếu một gate chưa đạt, ghi gap, owner và điều kiện để đủ readiness. Có thể thực hiện discovery hoặc tabletop ở mức không tác động hệ thống trong lúc chuẩn bị.

## 5. Ma trận chấm điểm dịch vụ ứng viên

### 5.1. Thang điểm

Chấm từng tiêu chí từ 1 đến 5:
- **1 — Rất yếu:** thiếu năng lực/dữ liệu, khó kiểm soát.
- **2 — Yếu:** có một phần nhưng phụ thuộc cá nhân hoặc chưa ổn định.
- **3 — Đạt cơ bản:** có owner và quy trình tối thiểu, còn gap có thể xử lý.
- **4 — Tốt:** được duy trì, có bằng chứng và backup.
- **5 — Rất tốt:** được thực hành, đo lường và kiểm chứng định kỳ.

Không dùng điểm để thay thế gate về safety, ownership hoặc authority.

### 5.2. Tiêu chí và trọng số minh họa

| Tiêu chí | Trọng số | Câu hỏi đánh giá |
| --- | ---: | --- |
| Learning value / representativeness | 20% | Có đại diện cho loại service và dependency cần mở rộng? |
| Ownership / leadership readiness | 15% | Owner, on-call, IC candidate và sponsor rõ? |
| Observability / measurement readiness | 15% | Có baseline và evidence đủ tin cậy? |
| Operational process readiness | 15% | Có runbook, escalation, change control và recovery path? |
| Cross-team coordination value | 10% | Có tương tác workstream đủ để kiểm tra phối hợp? |
| Risk controllability | 15% | Có scope, test safety, rollback và domain authority? |
| Capacity / adoption commitment | 10% | Nhóm có thời gian và cam kết tham gia? |
| **Tổng** | **100%** | |

Điểm tổng có thể tính:

\[
\text{Weighted Score}=\sum_i \left(\frac{\text{Score}_i}{5}\times \text{Weight}_i\right)
\]

Kết quả nằm trong khoảng 0–100. Trọng số là ví dụ; chương trình phải điều chỉnh theo mục tiêu, criticality và loại service.

### 5.3. Ví dụ chấm điểm

| Tiêu chí | Trọng số | Service A | Service B | Service C |
| --- | ---: | ---: | ---: | ---: |
| Đại diện/học hỏi | 20 | 5 | 3 | 4 |
| Ownership/readiness | 15 | 4 | 5 | 2 |
| Observability | 15 | 4 | 4 | 2 |
| Process readiness | 15 | 3 | 5 | 2 |
| Coordination value | 10 | 5 | 2 | 4 |
| Risk controllability | 15 | 3 | 5 | 2 |
| Capacity/commitment | 10 | 4 | 5 | 2 |
| **Weighted score** | **100** | **81** | **82** | **52** |

Service A và B có điểm gần nhau nhưng đem lại giá trị khác nhau. A có giá trị học hỏi về phối hợp cao hơn; B sẵn sàng vận hành hơn. Nếu mục tiêu pilot là kiểm tra phối hợp nhiều workstream, A có thể phù hợp hơn khi risk gate đạt. Nếu mục tiêu là kiểm chứng quy trình cơ bản và đo baseline nhanh, B có thể phù hợp hơn. Service C có điểm thấp và ownership/observability/risk gap cần giải quyết trước.

### 5.4. Cách diễn giải điểm

Một ngưỡng minh họa:
- 80–100: ứng viên ưu tiên nếu tất cả gates đạt.
- 65–79: có thể chọn với điều kiện readiness/action plan rõ.
- Dưới 65: ưu tiên khắc phục gap trước.

Không xem đây là chuẩn phổ quát. Một dịch vụ có điểm cao nhưng fail safety gate vẫn không được đưa vào pilot production.

## 6. Chọn phạm vi pilot vừa đủ

### 6.1. Phạm vi nên có ranh giới

Ghi rõ:
- Service và subservice.
- Environment.
- Region/tenant/cohort.
- Incident type/severity được bao phủ.
- Team và role tham gia.
- Các năng lực nằm trong pilot.
- Các năng lực chưa nằm trong pilot.
- Dependency bên ngoài.
- Thời gian và giờ hỗ trợ.
- Dữ liệu và kênh được phép sử dụng.

### 6.2. Chọn một lát cắt có ý nghĩa

Ví dụ scope ban đầu:
- Một service production có on-call roster.
- Hai loại incident phổ biến và một scenario major incident.
- Severity assessment, IC activation, paging/handoff, communication, recovery verification và postmortem.
- Tabletop và simulation trong staging.
- Không tự động thực hiện destructive remediation.
- Controlled fault injection chỉ ở staging sau khi safety gate đạt.

Scope này đủ để kiểm tra chuỗi ứng phó nhưng vẫn giới hạn blast radius.

### 6.3. Tránh scope quá nhỏ hoặc quá rộng

Quá nhỏ:
- Chỉ viết template nhưng không thử trong incident/drill.
- Chỉ đo alert ACK mà không xem incident declaration hoặc action.
- Chỉ kiểm tra một cá nhân, không kiểm tra handoff và backup.

Quá rộng:
- Cùng lúc thay toàn bộ incident platform, paging, monitoring, org chart và mọi runbook.
- Nhiều service có maturity khác nhau nhưng dùng một target duy nhất.
- Đưa tất cả severity và mọi failure mode vào một pilot.
- Không đủ thời gian phân tích kết quả.

## 7. Xây dựng baseline trước khi thay đổi

### 7.1. Vì sao baseline quan trọng?

Không có baseline, nhóm không thể biết thay đổi đã tạo ra tiến bộ hay chỉ thay đổi cách ghi nhận. Ví dụ, số incident tăng có thể do detection tốt hơn; MTTR giảm có thể do incident nhẹ hơn; page ACK nhanh hơn có thể vì roster được thu hẹp nhưng coverage giảm.

Baseline giúp:
- Hiểu mức hiện tại.
- Xác định metric có chất lượng đủ dùng không.
- Chọn target thực tế.
- So sánh theo incident type/severity.
- Phát hiện tác động phụ.
- Giải thích giới hạn khi đánh giá.

### 7.2. Chọn khoảng thời gian baseline

Khoảng baseline phụ thuộc tần suất incident và seasonality. Có thể dùng một cửa sổ vài tuần đến vài tháng nếu dữ liệu đủ; với service ít incident, bổ sung historical data, synthetic tests và tabletop results. Ghi rõ thay đổi lớn trong khoảng baseline như migration, peak season, provider outage hoặc thay đổi traffic.

Không kéo dài baseline chỉ để có số đẹp nếu dữ liệu hiện tại đã đủ trả lời câu hỏi. Cũng không so sánh hai giai đoạn có traffic, severity mix hoặc business calendar rất khác mà không điều chỉnh.

### 7.3. Kiểm tra chất lượng dữ liệu

- Timestamp có timezone và đồng bộ?
- Incident start/detection/declaration/resolution có định nghĩa thống nhất?
- Severity được phân loại nhất quán?
- Có incident bị gộp hoặc tách?
- Paging data có đủ delivery và ACK?
- Action owner/due/completion có lưu?
- Recovery có technical và business/data verification?
- Missing data được ghi rõ?
- Có alert mute/suppression hoặc tooling migration trong kỳ?

Nếu metric không đáng tin, đưa việc cải thiện data quality thành workstream của pilot.

## 8. Thiết kế tiêu chí thành công đo được

### 8.1. SMART objective

Một mục tiêu tốt:
- **Specific:** nói rõ hành vi/kết quả.
- **Measurable:** có metric, denominator và nguồn dữ liệu.
- **Achievable:** phù hợp baseline và nguồn lực.
- **Relevant:** gắn với incident response outcome.
- **Time-bound:** có mốc đánh giá.

Ví dụ:

> Trong 8 tuần pilot, ít nhất 90% critical page đủ điều kiện có ACK hoặc escalation được ghi nhận theo policy; ít nhất 90% major incident trong phạm vi có IC được chỉ định và decision log; 100% incident được tuyên bố recovered phải có evidence phù hợp với recovery gates. Các mục tiêu là ngưỡng minh họa, cần hiệu chỉnh theo baseline và policy thực tế.

### 8.2. Phân biệt các loại tiêu chí

| Loại | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Outcome | Kết quả vận hành có tốt hơn? | Giảm thời gian từ detection đủ điều kiện đến mitigation bắt đầu |
| Process | Quy trình có được thực hiện? | Tỷ lệ incident có IC, scribe và decision log |
| Adoption | Nhóm có dùng năng lực mới? | Tỷ lệ on-call hoàn thành training và drill |
| Quality | Thực hiện có đúng và đầy đủ? | Handoff completeness, recovery evidence |
| Safety guardrail | Có tác động phụ không chấp nhận? | Không tăng customer impact hoặc unauthorized change |
| Sustainability | Có duy trì được? | Owner, review cadence, action closure |

Không dùng một metric duy nhất để đại diện toàn bộ thành công.

### 8.3. Định nghĩa metric trước khi đo

Mỗi metric cần:
- Tên và mục đích.
- Numerator/denominator.
- Inclusion/exclusion criteria.
- Start/end timestamp.
- Severity/incident type.
- Source of truth.
- Owner.
- Frequency.
- Segmentation.
- Data quality caveat.
- Target và guardrail.

Ví dụ:

**Critical page ACK rate**

\[
\text{ACK Rate}=\frac{\text{Số critical page được ACK trong policy window}}{\text{Tổng critical page đủ điều kiện}}\times100\%
\]

Phải xác định page được gửi tới ai, ACK là explicit acknowledgement hay chỉ delivery, cách xử lý escalation và các trường hợp test/duplicate.

### 8.4. Metric không được khuyến khích gaming

Nếu chỉ đặt mục tiêu giảm MTTR, team có thể:
- Khai báo incident muộn hơn.
- Chọn severity thấp hơn.
- Đóng incident trước khi data verification xong.
- Gộp incident khác nhau.
- Không ghi incident nhỏ.
- Tối ưu workaround ngắn hạn thay vì xử lý root cause.

Ghép metric với guardrail: detection timeliness, customer impact, reopening, data integrity, severity distribution, post-incident action quality và customer communication.

## 9. Bộ metric tham khảo cho incident management pilot

| Năng lực | Metric | Cách diễn giải |
| --- | --- | --- |
| Detection | Time to detect / alert coverage | Hệ thống phát hiện sớm và đúng phạm vi? |
| Declaration | Time from qualifying signal to incident declaration | Nhóm có nhận diện và kích hoạt đúng lúc? |
| Command | IC assignment rate / time to assign | Có command owner rõ? |
| Paging | Delivery, ACK và escalation rate | Người phù hợp có nhận và xác nhận? |
| Coordination | Handoff completeness / unowned action rate | Context và ownership có được duy trì? |
| Decision | Decision log completeness / approval traceability | Quyết định có authority và rationale? |
| Mitigation | Time to first safe mitigation / rollback rate | Có giảm impact mà không tạo rủi ro mới? |
| Communication | Update timeliness, completeness, correction rate | Stakeholder nhận thông tin đúng lúc và chính xác? |
| Recovery | Recovery verification coverage / reopen rate | Đã xác minh service, business và data? |
| Learning | Postmortem completion / action verification rate | Bài học có biến thành cải tiến? |
| Runbook | Independent task success / critical error rate | Người trực có thể dùng runbook? |
| Readiness | Exercise coverage / competency evidence | Vai trò có được thực hành? |

### 9.1. Dùng median, percentile và segmentation

Incident duration thường lệch mạnh do một số major incident rất dài. Báo cáo median và percentile phù hợp, đồng thời phân tích theo severity, incident type, service path và business impact. Không chỉ dùng average nếu outlier làm sai cách diễn giải.

### 9.2. Đếm theo exposure

Nếu traffic hoặc số transaction thay đổi lớn, số incident tuyệt đối có thể gây hiểu nhầm. Khi phù hợp, theo dõi:
- Incident trên mỗi service-month.
- Customer-impact minutes.
- Failed transaction rate.
- Critical page trên mỗi on-call shift.
- Incident trên mỗi triệu request hoặc một đơn vị exposure phù hợp.

Không tạo normalization phức tạp nếu denominator không đáng tin.

## 10. Đặt guardrails và điều kiện dừng

### 10.1. Guardrails bảo vệ khách hàng và hệ thống

Ví dụ:
- Không có customer impact ngoài scope đã được phê duyệt do hoạt động pilot.
- Không có unauthorized production change.
- Không làm giảm security/privacy control.
- Không làm tăng data loss, duplicate transaction hoặc reconciliation gap.
- Không giảm alert coverage để đạt ACK/MTTR target.
- Không tăng false page đến mức gây alert fatigue.
- Không tuyên bố recovery khi acceptance criteria chưa đạt.
- Không sử dụng dữ liệu thật trong exercise nếu không có authority.
- Không để training/drill làm suy giảm coverage của ca trực.

### 10.2. Pause/stop conditions

Pause hoặc dừng pilot nếu:
- Xuất hiện incident thật có thể bị ảnh hưởng bởi exercise/change.
- Service owner hoặc incident authority mất khả năng giám sát.
- Có side effect ngoài scope.
- Telemetry không đủ để biết tình trạng hệ thống.
- Có data/security/privacy concern chưa được xử lý.
- Key role/on-call coverage không đủ.
- Một change không có rollback/containment path.
- Metrics cho thấy guardrail bị vi phạm.

Dừng pilot không đồng nghĩa chương trình thất bại. Ghi lý do, containment, owner và điều kiện để resume.

### 10.3. Go/no-go trước khi bắt đầu

Gate tối thiểu:
- Sponsor và service owner xác nhận scope.
- On-call/IC roster và backup có hiệu lực.
- Severity, escalation và authority matrix được công bố.
- Runbook critical được review.
- Source of truth và measurement owner xác định.
- Baseline và metric definitions được chốt.
- Training/drill hoàn thành cho role liên quan.
- Safety, rollback và communication plan đạt.
- Privacy/Security/Legal review được thực hiện nếu có trigger.

## 11. Thiết kế pilot có thể đánh giá được

### 11.1. Chọn cách so sánh

Có thể dùng:
- **Before/after:** so sánh cùng service trước và sau; đơn giản nhưng chịu ảnh hưởng seasonality, traffic và incident mix.
- **Matched comparison:** so với service tương tự chưa triển khai; cần bảo đảm mức tương đồng và không có khác biệt lớn.
- **Staged rollout:** triển khai theo capability hoặc cohort theo từng giai đoạn; dễ quan sát thay đổi nhưng cần quản lý dependency.
- **Scenario-based evaluation:** dùng cùng một set scenario trước/sau để kiểm tra decision, task và safety; hữu ích khi incident thật hiếm.
- **Mixed evidence:** kết hợp incident records, synthetic test, drill, interview và audit.

Không giữ lại năng lực an toàn cần thiết cho một nhóm chỉ để tạo control group. Nếu không thể có nhóm so sánh hợp lệ, báo cáo kết quả là association/observed change, không tuyên bố quan hệ nhân quả chắc chắn.

### 11.2. Tách triển khai và đo lường

- Ghi ngày thay đổi process/tool/training.
- Ghi version runbook và severity policy.
- Theo dõi mức adoption theo role.
- Không gộp incident trước khi capability được áp dụng vào post-period.
- Ghi các thay đổi đồng thời khác.
- Nêu giới hạn sample size và confidence.

### 11.3. Khi incident thật hiếm

Không đợi một major incident mới biết pilot có hoạt động. Dùng:
- Synthetic alert-to-page test.
- Tabletop theo scenario chuẩn.
- Runbook usability test với người độc lập.
- Handoff role-play.
- Recovery verification simulation.
- Integration failure test trong staging.

Những bài test này không thay thế kết quả production, nhưng tạo bằng chứng về process/tool readiness.

## 12. Lộ trình pilot theo giai đoạn

~~~mermaid
flowchart TD
    A["1. Define outcomes and scope"] --> B["2. Select candidate and pass gates"]
    B --> C["3. Baseline and data quality"]
    C --> D["4. Design capability and measures"]
    D --> E["5. Prepare roles, runbooks and training"]
    E --> F["6. Dry run / tabletop / simulation"]
    F --> G{"Readiness gate passed?"}
    G -- "No" --> E
    G -- "Yes" --> H["7. Operate limited pilot"]
    H --> I["8. Review metrics, incidents and feedback"]
    I --> J{"Outcome and guardrails met?"}
    J -- "Adjust" --> D
    J -- "Stop" --> K["Contain, learn and close pilot"]
    J -- "Expand" --> L["9. Replicate with adaptation"]
~~~

### 12.1. Giai đoạn 1 — Define

- Xác định business/operational problem.
- Chọn 1–3 outcomes.
- Xác định scope, exclusion và sponsor.
- Xác định metric và guardrails sơ bộ.
- Chốt decision authority.

### 12.2. Giai đoạn 2 — Select

- Lập longlist dịch vụ.
- Áp dụng exclusion gates.
- Chấm điểm có trọng số.
- Phỏng vấn service/on-call owners.
- Chọn primary pilot và backup candidate.
- Ghi rationale và risk acceptance.

### 12.3. Giai đoạn 3 — Baseline

- Kiểm tra dữ liệu lịch sử.
- Chuẩn hóa severity/timestamp/incident type.
- Đo paging, handoff, update, recovery và action metrics.
- Ghi data quality gaps.
- Chốt target dựa trên baseline.

### 12.4. Giai đoạn 4 — Design

- Xác định role/authority.
- Cập nhật incident lifecycle và escalation.
- Chọn runbook critical.
- Xác định communication templates.
- Thiết lập decision/action register.
- Xác định recovery gates và postmortem workflow.
- Thiết kế dashboard và measurement ownership.

### 12.5. Giai đoạn 5 — Prepare

- Đào tạo role.
- Xác nhận access và roster.
- Kiểm chứng runbook với người độc lập.
- Tabletop và simulation.
- Kiểm tra fallback.
- Đóng critical safety findings.
- Hoàn tất go/no-go.

### 12.6. Giai đoạn 6 — Operate

- Áp dụng quy trình trong scope đã duyệt.
- Theo dõi metric và guardrail.
- Review incident/drill sau mỗi event phù hợp.
- Ghi deviation và action.
- Không mở rộng scope tự phát.
- Có weekly review để gỡ blocker.

### 12.7. Giai đoạn 7 — Evaluate

- So sánh với baseline và context.
- Đánh giá outcome, adoption, quality và guardrails.
- Phân tích qualitative feedback.
- Kiểm tra action completion/verification.
- Ghi giới hạn và uncertainty.
- Đưa ra recommendation: expand, adjust, pause hoặc stop.

### 12.8. Giai đoạn 8 — Expand

- Chọn nhóm service tiếp theo theo archetype.
- Giữ core standard nhưng điều chỉnh theo domain.
- Chuyển giao owner và coach.
- Đào tạo facilitator/IC mới.
- Theo dõi drift và sustainability.
- Không nhân rộng template mà chưa kiểm chứng ở bối cảnh mới.

## 13. Vai trò và governance của pilot

| Vai trò | Trách nhiệm |
| --- | --- |
| Executive Sponsor | Bảo trợ mục tiêu, ưu tiên và nguồn lực; giải quyết blocker cấp tổ chức |
| Program Owner | Thiết kế framework, scope, cadence và báo cáo tổng thể |
| Pilot Service Owner | Chịu trách nhiệm adoption và operational outcome của service |
| Incident Management Lead | Severity, command model, role training và response practice |
| On-call/IC Lead | Roster, readiness, handoff và exercise |
| SRE/Technical Lead | Monitoring, runbook, mitigation/recovery và technical evidence |
| Measurement Owner | Metric definitions, baseline, data quality và analysis |
| Business Owner | Customer/business impact và business recovery criteria |
| Security/Privacy/Legal | Review theo domain, data classification và nghĩa vụ |
| Communications/Support | Audience, update cadence, message quality và feedback |
| Change/Platform Owner | Change control, tooling, integration và fallback |
| Independent Reviewer | Kiểm tra runbook, scorecard và kết luận theo evidence |

Một người có thể kiêm nhiều vai trò trong pilot nhỏ, nhưng không nên để người chịu trách nhiệm triển khai tự xác nhận mọi guardrail và outcome mà không có review phù hợp.

## 14. Ví dụ hoàn chỉnh: chọn Checkout API làm pilot

Tình huống giả định. Điểm số, số liệu và target dưới đây chỉ minh họa cách lập kế hoạch; cần hiệu chỉnh theo policy và baseline thực tế.

### 14.1. Lý do chọn

Checkout API có:
- Business impact quan sát được qua transaction success.
- On-call và service owner.
- Dependency với payment provider, queue, database và platform.
- Incident history đủ để phân tích.
- Monitoring và paging data.
- Cơ hội kiểm tra coordination giữa application, platform, database, business và support.

Rủi ro cần kiểm soát:
- Payment/data integrity.
- Retry/replay side effect.
- Customer communication.
- Peak traffic và provider dependency.

### 14.2. Scope

Trong 8 tuần:
- Hai incident patterns: elevated checkout errors và payment confirmation pending.
- Severity classification, IC activation, paging/ACK, workstream coordination, handoff, customer update, recovery verification và postmortem.
- Tabletop một major incident.
- Simulation trong staging cho alert-to-incident-to-page.
- Không thực hiện destructive production fault injection trong pilot đầu tiên.
- Production mitigation chỉ theo change/approval policy hiện hành.

### 14.3. Baseline và target minh họa

| Metric | Baseline giả định | Target pilot minh họa | Guardrail |
| --- | --- | --- | --- |
| Critical page ACK trong policy window | 78% | >= 92% | Không giảm backup coverage |
| Major incident có IC ghi nhận | 70% | >= 95% | IC có authority và roster rõ |
| Handoff có read-back và owner ACK | 35% | >= 90% | Không chuyển command khi critical gap chưa rõ |
| Recovery có business/data verification | 50% | 100% trong scope | Không đóng khi reconciliation còn unknown |
| Critical runbook task success độc lập | 60% | >= 85% | Không có critical unsafe action |
| Action có owner và due date | 65% | >= 95% | Không tạo action chỉ để đạt số |
| Unauthorized change | 0 | 0 | Stop/review nếu xảy ra |

Baseline và target là giả định minh họa, không phải dữ liệu của tổ chức. Nếu baseline chưa có nguồn đáng tin, cần đo lại trước khi chốt target.

### 14.4. Kết quả cần thu

- Incident records có severity, IC và timestamps.
- Paging delivery/ACK logs.
- Handoff records và read-back.
- Decision/action register.
- Recovery verification evidence.
- Runbook independent test report.
- Tabletop/simulation observer notes.
- Postmortem/action closure data.
- Customer/business feedback phù hợp policy.

### 14.5. Quyết định cuối pilot

- **Expand:** outcome đạt hoặc cải thiện có bằng chứng, guardrails đạt, owner và capacity sẵn sàng, critical findings đóng.
- **Adjust:** một số outcome chưa đạt nhưng có nguyên nhân xác định, risk vẫn kiểm soát được và action có owner.
- **Pause:** dữ liệu, staffing, safety hoặc system change làm đánh giá không đáng tin.
- **Stop:** guardrail quan trọng bị vi phạm hoặc mô hình pilot không phù hợp; cần containment và review trước khi tiếp tục.

## 15. Go/no-go và decision gates

### 15.1. Gate 0 — Candidate selection

GO khi:
- Outcome và scope rõ.
- Service owner/sponsor xác nhận.
- Exclusion gates đạt.
- Risk và representativeness được đánh giá.
- Có measurement path.

NO-GO nếu owner/authority hoặc safety path chưa rõ.

### 15.2. Gate 1 — Baseline readiness

GO khi:
- Metric definitions được thống nhất.
- Source of truth có owner.
- Baseline có đủ context.
- Data quality caveats được ghi.
- Target không tạo incentive sai.

Nếu dữ liệu thiếu, thực hiện instrumentation/data cleanup trước.

### 15.3. Gate 2 — Operational readiness

GO khi:
- Roster/backup và IC roles sẵn sàng.
- Severity/escalation và decision rights rõ.
- Critical runbook được kiểm tra.
- Communication path và fallback hoạt động.
- Training/drill hoàn thành.
- Critical findings được đóng hoặc risk accepted đúng authority.

### 15.4. Gate 3 — Pilot operation

GO khi:
- Scope và change control được phê duyệt.
- Measurement/dashboard hoạt động.
- On-call coverage không bị suy giảm.
- Stop/rollback/communication plan sẵn sàng.

### 15.5. Gate 4 — Expand

GO khi:
- Outcome metrics có cải thiện đủ ý nghĩa.
- Guardrails không bị vi phạm.
- Kết quả không phụ thuộc một cá nhân duy nhất.
- Action critical được xác minh.
- Có owner, capacity và plan cho nhóm tiếp theo.
- Giới hạn và khác biệt giữa service archetype được hiểu.

## 16. Đánh giá kết quả và tránh kết luận sai

### 16.1. Phân biệt “đạt target” với “cải thiện thật”

Một target có thể đạt do:
- Incident sample quá nhỏ.
- Severity mix thay đổi.
- Traffic giảm.
- Team bỏ sót incident.
- Alert bị suppress.
- Handoff được đánh dấu hoàn tất nhưng không có read-back.
- Recovery được đóng sớm.
- Action được đóng theo trạng thái ticket, không có evidence.

Đọc metric cùng case sample và audit evidence.

### 16.2. Kết hợp định lượng và định tính

Dùng:
- Incident data và telemetry.
- Paging/handoff/communication records.
- Runbook test results.
- Tabletop/simulation evidence.
- Interview người trực và stakeholder.
- Postmortem và action verification.
- Customer/business feedback khi phù hợp.

Định lượng cho biết điều gì thay đổi; định tính giúp hiểu vì sao và điều gì khó đo.

### 16.3. Nêu rõ giới hạn

Báo cáo cần ghi:
- Sample size và severity mix.
- Khoảng thời gian.
- Thay đổi đồng thời.
- Missing data.
- Metric definitions và caveats.
- Scenario chưa test.
- Confidence/uncertainty.
- Điều gì chưa thể kết luận.

Nếu một pilot có ít incident thật, có thể kết luận process readiness được cải thiện qua drill và synthetic test, nhưng chưa có đủ bằng chứng về outcome production.

## 17. Mở rộng sang dịch vụ khác

### 17.1. Nhân rộng theo archetype

Phân nhóm dịch vụ theo đặc điểm:
- Customer-facing synchronous API.
- Asynchronous/event-driven service.
- Data pipeline hoặc batch.
- Stateful database/storage.
- Identity/security-critical service.
- Internal platform/shared dependency.
- Third-party integration.

Mỗi archetype có recovery criteria, signal, dependency và risk khác nhau. Core incident lifecycle có thể thống nhất; runbook và metrics phải thích ứng.

### 17.2. Mở rộng theo waves

- Wave 1: service có readiness cao và đại diện tốt.
- Wave 2: service có dependency/coordination phức tạp hơn.
- Wave 3: service critical hoặc có constraint đặc biệt sau khi governance và safety được chứng minh.
- Wave 4: shared platform và cross-service scenarios.

Không dùng một pilot làm bằng chứng mọi service đều sẵn sàng. Mỗi wave cần gate và owner.

### 17.3. Core standard và local adaptation

Core standard có thể gồm:
- Severity model.
- Incident roles và command principles.
- Decision/action/timeline records.
- Communication expectations.
- Recovery verification principles.
- Blameless postmortem.
- Training và exercise governance.

Local adaptation có thể gồm:
- Service-specific alert thresholds.
- Domain approver.
- Recovery/data integrity checks.
- Vendor contact/escalation.
- Runbook command và dependency map.
- Business impact metrics.

## 18. Sustainability sau pilot

### 18.1. Ownership lâu dài

Sau khi pilot kết thúc, chỉ định:
- Ai sở hữu incident process?
- Ai cập nhật severity criteria?
- Ai duy trì IC/on-call roster?
- Ai kiểm tra runbook và access?
- Ai quản lý training/drill calendar?
- Ai theo dõi action và postmortem quality?
- Ai chịu trách nhiệm metric/data quality?
- Ai phê duyệt thay đổi và exception?

Nếu tất cả việc duy trì phụ thuộc vào program owner, pilot khó nhân rộng bền vững.

### 18.2. Review cadence

Một cadence tham khảo:
- Hàng tuần trong pilot: review blocker, adoption, safety và metric anomalies.
- Sau mỗi incident/drill phù hợp: debrief và action.
- Hàng tháng: review trend, data quality và action closure.
- Mỗi quý hoặc theo risk: kiểm tra roster, runbook, access, integration và exercise.
- Sau thay đổi kiến trúc/owner/tooling lớn: retest capability liên quan.

Cadence cần điều chỉnh theo criticality, incident frequency và policy.

### 18.3. Theo dõi drift

Các dấu hiệu drift:
- On-call roster cũ.
- IC candidate rời nhóm.
- Runbook link/command lỗi.
- Contact vendor thay đổi.
- Severity criteria không còn phù hợp.
- Handoff thiếu ACK.
- Action tồn đọng.
- Dashboard không còn phản ánh user journey.
- Exercise bị hoãn liên tục.
- Metric được đo khác định nghĩa ban đầu.

Đặt owner và trigger review; không đợi audit định kỳ nếu một thay đổi đã làm quy trình mất hiệu lực.

## 19. Mẫu pilot charter

~~~yaml
pilot:
  id: "IM-PILOT-001"
  service: "checkout-api"
  sponsor_role: "Executive Sponsor"
  service_owner_role: "Checkout Service Owner"
  program_owner_role: "Incident Management Program Owner"
  objective: "Improve incident detection, command, handoff and recovery verification"
  scope:
    incident_types:
      - "elevated-api-errors"
      - "payment-confirmation-pending"
    capabilities:
      - "severity-and-declaration"
      - "incident-command"
      - "paging-and-ack"
      - "workstream-coordination"
      - "handoff"
      - "stakeholder-updates"
      - "recovery-verification"
      - "postmortem-actions"
    excluded:
      - "unapproved-production-fault-injection"
  baseline:
    window: "to-be-agreed"
    source_owner: "Measurement Owner"
    data_quality_notes: []
  measures:
    - id: "critical-page-ack-rate"
      definition: "Eligible critical pages acknowledged within policy window"
      baseline: null
      target: null
      guardrail: "No reduction in responder coverage"
    - id: "handoff-readback-rate"
      definition: "Eligible handoffs with recorded read-back and owner acceptance"
      baseline: null
      target: null
      guardrail: "No transfer with unresolved critical ownership gap"
    - id: "recovery-verification-coverage"
      definition: "Recovered incidents with required technical and business/data evidence"
      baseline: null
      target: null
      guardrail: "No closure while critical verification is unknown"
  gates:
    candidate_selection: "pending"
    baseline_ready: "pending"
    operational_ready: "pending"
    pilot_start: "pending"
    expansion: "pending"
  stop_conditions:
    - "Customer impact caused by pilot activity"
    - "Unauthorized production change"
    - "Loss of required safety monitoring"
    - "Unresolved data/security concern"
  review:
    cadence: "weekly"
    final_decision: "expand | adjust | pause | stop"
~~~

Đây là cấu trúc mẫu; giá trị thật phải được thống nhất và phê duyệt trước khi dùng.

## 20. Scorecard đánh giá dịch vụ ứng viên

~~~text
[PILOT SERVICE CANDIDATE SCORECARD]
Service:
Business owner:
Technical owner:
Sponsor:
Candidate reviewer:
Date:

Eligibility gates:
- Accountable service owner: PASS / FAIL
- On-call and backup: PASS / FAIL
- Mitigation authority: PASS / FAIL
- Recovery evidence path: PASS / FAIL
- Safe test/stop path: PASS / FAIL
- Data/security review: PASS / FAIL

Weighted criteria (1-5):
- Representativeness / learning value:
- Ownership / leadership readiness:
- Observability / measurement:
- Operational process readiness:
- Cross-team coordination value:
- Risk controllability:
- Capacity / adoption commitment:

Weighted score:
Key strengths:
Critical gaps:
Required pre-pilot actions:
Risk acceptance authority:
Recommendation: SELECT / CONDITIONAL / DEFER / REJECT
Decision and rationale:
~~~

## 21. Mẫu metric registry và review note

~~~markdown
# Incident management pilot metric registry

| Field | Definition |
| --- | --- |
| Metric ID / name | Unique identifier and readable name |
| Objective | Outcome/process/quality/guardrail |
| Numerator / denominator | Exact calculation |
| Inclusion / exclusion | Which incidents/pages/tasks count |
| Start / end event | Timestamp semantics |
| Segmentation | Severity, incident type, service, region |
| Source of truth | System/table/dashboard |
| Data owner | Accountable owner |
| Collection cadence | Real-time / weekly / monthly |
| Baseline window | Dates and context |
| Target / guardrail | Approved threshold |
| Caveats | Missing data and known bias |
| Review owner | Person/role responsible for interpretation |

## Weekly pilot review
- Period / attendees:
- Outcome metrics and trend:
- Adoption/process metrics:
- Safety guardrails:
- Data quality anomalies:
- Incidents/drills reviewed:
- Findings and open actions:
- Decisions / owner / due date:
- Risks and blockers:
- Continue / adjust / pause recommendation:
~~~

## 22. Anti-patterns khi chọn và vận hành pilot

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chọn service dễ nhất | Kết quả không đại diện | Cân bằng readiness và learning value |
| Chọn service critical nhất để tạo chú ý | Risk vượt khả năng kiểm soát | Áp dụng safety/authority gates |
| Chọn theo người đề xuất | Thiếu tiêu chí minh bạch | Scorecard và decision rationale |
| Không có baseline | Không chứng minh cải thiện | Instrumentation và baseline trước pilot |
| Chỉ đặt target MTTR | Gaming và recovery sớm | Balanced metrics và guardrails |
| Dùng average duy nhất | Outlier che khuất phân bố | Median, percentile, segmentation |
| Thay đổi nhiều capability cùng lúc | Không biết điều gì tạo tác động | Staged rollout và change log |
| Bỏ qua data quality | Kết luận sai | Metric owner và caveats |
| Không có sponsor | Blocker liên nhóm không được giải quyết | Sponsor và escalation path |
| Không có service owner | Không ai duy trì | Accountability gate |
| Mở rộng sau một drill thành công | Kết luận vượt bằng chứng | Kết hợp live data, drill và retest |
| Giữ pilot kéo dài vô hạn | Không có quyết định | Timebox và decision gates |
| Đóng action theo ticket status | Không xác nhận thay đổi | Acceptance criteria và evidence |
| Áp dụng một target cho mọi service | Không phù hợp archetype | Core standard + local target |
| Không ghi stop condition | Pilot có thể tạo thêm incident | Safety plan và stop authority |

## 23. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Chọn giữa ba dịch vụ

- Service A: đại diện tốt, nhiều dependency, owner nhiệt tình, telemetry khá; một số runbook cần cải thiện.
- Service B: rất sẵn sàng, ít dependency, incident hiếm.
- Service C: critical, thiếu backup owner, recovery evidence không rõ.

**Đáp án gợi ý:** A có thể là pilot tốt nếu gate về owner, authority và safety đạt; B phù hợp làm pilot quy trình cơ bản hoặc comparison nhưng giá trị học hỏi coordination thấp hơn; C cần khắc phục ownership/recovery trước khi chọn production pilot.

### Bài tập 2 — Target MTTR giảm 30%

Baseline có ba major incident, post-period chỉ có một incident nhẹ.

**Đáp án gợi ý:** Không đủ sample hoặc severity comparability để kết luận MTTR cải thiện. Báo sample size, phân loại incident; dùng thêm scenario-based evidence và process metrics. Không tuyên bố causal effect.

### Bài tập 3 — ACK rate tăng nhưng false page tăng

**Đáp án gợi ý:** Outcome có cải thiện bề mặt nhưng guardrail alert quality bị xấu. Kiểm tra page eligibility, routing và duplicate; tối ưu đúng responder coverage mà không tăng alert fatigue.

### Bài tập 4 — Không có incident trong pilot

**Đáp án gợi ý:** Không thể đo outcome production trong kỳ. Thực hiện synthetic event, tabletop, runbook usability và integration simulation; ghi rõ bằng chứng về readiness khác với production outcome.

### Bài tập 5 — Service owner rời nhóm giữa pilot

**Đáp án gợi ý:** Pause expansion; kích hoạt backup owner, xác nhận authority/roster, chuyển knowledge và đánh giá lại gate. Không để program owner mặc nhiên trở thành service owner.

### Bài tập 6 — Metric recovery verification đạt 100%

Một số incident được đóng nhưng transaction reconciliation còn unknown.

**Đáp án gợi ý:** Metric definition hoặc audit không đủ. Kiểm tra evidence và reopen finding; sửa numerator/denominator để chỉ tính incident có đủ business/data gate. Không giữ 100% chỉ vì dashboard đã ghi resolved.

### Bài tập 7 — Chọn target từ benchmark bên ngoài

Một benchmark nói ACK trong 2 phút là tốt.

**Đáp án gợi ý:** Benchmark là input, không phải target mặc định. Xem response policy, roster, channel, time zone, severity và baseline; thử nghiệm và phê duyệt target phù hợp.

### Bài tập 8 — Pilot đạt metric nhưng team quá tải

On-call phải dành quá nhiều giờ cho báo cáo và ceremony.

**Đáp án gợi ý:** Adoption chưa bền vững. Đo operational overhead, đơn giản hóa template/automation, điều chỉnh cadence và nguồn lực; không mở rộng khi workload gây risk cho ca trực.

### Bài tập 9 — Một service khác muốn áp dụng ngay

Service khác có kiến trúc event-driven và recovery phụ thuộc data replay.

**Đáp án gợi ý:** Không copy runbook và target trực tiếp. Phân nhóm archetype, map dependency/data integrity, chọn recovery metric và kiểm chứng trong tabletop/sandbox trước khi pilot.

### Bài tập 10 — Sponsor muốn mở rộng dù guardrail bị vi phạm

Trong pilot có một unauthorized change nhưng outcome metrics tốt.

**Đáp án gợi ý:** Không expand. Contain và điều tra, ghi finding, sửa authority/change controls, retest và yêu cầu risk acceptance đúng thẩm quyền. Outcome tốt không bù vi phạm safety gate.

### Bài tập 11 — Baseline bị ảnh hưởng bởi migration

Service vừa đổi database và traffic tăng mạnh trong baseline window.

**Đáp án gợi ý:** Đánh dấu confounder, chọn cửa sổ baseline ổn định hơn nếu có, phân đoạn pre/post migration hoặc bổ sung synthetic test. Nếu không có comparison đáng tin, báo cáo uncertainty.

### Bài tập 12 — Đóng action theo trạng thái ticket

Action “update runbook” được đánh dấu done nhưng chưa có independent test.

**Đáp án gợi ý:** Action chưa verified. Yêu cầu evidence, test bởi người phù hợp, acceptance criteria và update version. Chỉ đóng khi kết quả được xác nhận.

### Diễn tập lập pilot charter 45 phút

- **Phút 0–5:** Facilitator nêu mục tiêu chương trình và ba dịch vụ ứng viên.
- **Phút 5–12:** Nhóm kiểm tra exclusion gates.
- **Phút 12–20:** Chấm điểm weighted score và thảo luận representativeness/risk.
- **Phút 20–27:** Chọn scope và viết outcome statement.
- **Phút 27–34:** Chọn baseline, metric definitions, targets và guardrails.
- **Phút 34–40:** Xác định roles, gates, stop conditions và timeline.
- **Phút 40–45:** Trình bày quyết định select/conditional/defer cùng rationale và unknowns.

Observer đánh giá:
- Có phân biệt gate với weighted score?
- Lựa chọn có cân bằng learning value và risk?
- Baseline có nguồn và caveat?
- Metric có numerator/denominator và owner?
- Guardrail có thể đo và có quyền dừng?
- Scope có thể kiểm soát?
- Go/no-go có authority?
- Kết luận có ghi uncertainty?

## 24. Ghi nhớ

Chọn dịch vụ thí điểm không phải cuộc thi tìm service dễ nhất hoặc quan trọng nhất. Hãy bắt đầu từ outcome cần cải thiện, chọn dịch vụ đại diện có ownership, telemetry, capacity và risk control phù hợp. Dùng exclusion gates để loại các trường hợp chưa thể vận hành an toàn; sau đó mới chấm điểm theo learning value, readiness, measurement, coordination và adoption commitment. Giữ phạm vi đủ nhỏ để kiểm soát nhưng đủ thực tế để kiểm tra incident lifecycle.

Đo baseline trước khi thay đổi. Mỗi success criterion cần định nghĩa, nguồn, owner, target và guardrail. Kết hợp outcome, process, adoption, quality và sustainability metrics. Dùng median/percentile và segmentation khi phù hợp; ghi sample size, confounder và data quality caveat. Đặt stop conditions và go/no-go gates trước pilot. Chỉ mở rộng khi outcome có bằng chứng, safety guardrails đạt, critical findings được xử lý và có người duy trì.

**Một pilot tốt không chỉ chứng minh một dịch vụ có thể dùng quy trình mới. Nó phải cho biết điều gì có tác dụng, điều kiện nào cần thiết, rủi ro nào còn lại và cách áp dụng bài học cho dịch vụ tiếp theo.**

