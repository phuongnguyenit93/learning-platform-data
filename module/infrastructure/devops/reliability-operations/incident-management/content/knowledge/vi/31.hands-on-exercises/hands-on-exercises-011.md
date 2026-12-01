# Viết postmortem cùng hành động khắc phục có thể nghiệm thu

Một postmortem có thể kể lại incident rất chi tiết nhưng vẫn không làm hệ thống an toàn hơn. Báo cáo ghi “đội đã rollback”, “on-call phản ứng chậm” hoặc “cần đào tạo thêm” thường không giải thích được điều kiện nào khiến sự cố xảy ra, vì sao các lớp bảo vệ không ngăn được tác động và thay đổi nào sẽ giảm khả năng tái diễn. Ngược lại, một postmortem hữu ích giúp người đọc hiểu tác động, diễn biến, bằng chứng, các điều kiện góp phần, quyết định trong bối cảnh lúc đó và những hành động cụ thể cần hoàn tất.

Viết postmortem không đổ lỗi không có nghĩa là né tránh trách nhiệm hoặc bỏ qua hành vi vi phạm policy. Nó có nghĩa là phân tích công việc trong bối cảnh hệ thống, thông tin, công cụ, mục tiêu và áp lực mà mọi người thực sự có tại thời điểm đó. Người viết không quy kết sự cố cho một cá nhân chỉ vì họ thực hiện thao tác cuối cùng. Thay vào đó, nhóm tìm hiểu vì sao thao tác đó hợp lý trong bối cảnh, vì sao guardrail không đủ hiệu quả, và làm thế nào để hành động an toàn hơn trở thành lựa chọn dễ thực hiện.

**Một postmortem tốt nối được ba lớp: evidence đáng tin cậy → giải thích có căn cứ về cách incident xảy ra → corrective actions có owner, tiêu chí nghiệm thu và bằng chứng kiểm chứng.** Nếu không truy ngược được một claim về evidence, phải đánh dấu uncertainty. Nếu action không thể xác định thế nào là hoàn thành, chưa thể coi đó là action có thể nghiệm thu.

Bài thuộc chương **Bài thực hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **viết postmortem cùng hành động khắc phục có thể nghiệm thu** thông qua một workshop có evidence packet, bài làm, rubric và ví dụ hoàn chỉnh.

> **Nguyên tắc:** Viết để học và cải thiện hệ thống, không viết để tìm người chịu tội. Giữ facts tách khỏi assumptions; mô tả quyết định theo thông tin có tại thời điểm đó; chỉ kết luận quan hệ nhân quả khi có cơ chế và evidence; mỗi action phải giải quyết một gap cụ thể và có cách chứng minh đã giảm rủi ro.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Xác định scope, audience, owner và mục tiêu của postmortem.
2. Thu thập, phân loại và dẫn chiếu evidence từ telemetry, business records, change audit, incident log và lời kể.
3. Viết impact statement có thời lượng, population, phạm vi và uncertainty.
4. Tái dựng timeline, phân biệt event time với recorded time và ghi confidence.
5. Viết incident narrative trung tính, không gán động cơ hoặc đổ lỗi cá nhân.
6. Phân biệt fact, inference, hypothesis, contributing condition và unknown.
7. Phân tích causal mechanism và các lớp phòng vệ đã không hoạt động như kỳ vọng.
8. Đánh giá detection, escalation, response, mitigation và recovery theo bối cảnh lúc đó.
9. Viết finding có evidence, risk và operational implication.
10. Chuyển finding thành corrective action cụ thể, có owner, deadline và dependency.
11. Định nghĩa acceptance criteria có thể quan sát, đo lường và kiểm tra độc lập.
12. Xác định verification method, evidence reference và cách đo hiệu quả sau triển khai.
13. Ưu tiên action theo mức giảm rủi ro, khả năng tái diễn, blast radius và effort.
14. Facilitate review meeting theo hướng blameless nhưng vẫn rõ accountability.
15. Hoàn thành một postmortem và action register có thể review, nghiệm thu và theo dõi.

## 1. Postmortem dùng để làm gì?

Postmortem là bản phân tích sau incident giúp tổ chức hiểu:
- tác động đã xảy ra với user/business;
- điều gì đã diễn ra và theo trình tự nào;
- nhóm biết gì ở từng thời điểm;
- cơ chế và điều kiện nào làm incident xảy ra hoặc lan rộng;
- hệ thống phát hiện, điều phối và giảm thiểu hoạt động ra sao;
- điều gì giúp hạn chế tác động;
- những thay đổi nào cần thực hiện để giảm rủi ro tái diễn.

Postmortem không phải:
- bản tường trình để quy trách nhiệm cá nhân;
- danh sách log được chép nguyên văn;
- bản tổng kết chỉ nói “mọi thứ đã ổn”;
- một cuộc họp tìm người làm sai;
- nơi biến giả thuyết thành kết luận;
- action backlog chung chung không có owner và verification.

### Kết quả mong đợi

Một người không tham gia incident có thể đọc postmortem và hiểu:
1. điều gì ảnh hưởng tới ai;
2. điều gì đã xảy ra;
3. evidence nào hỗ trợ câu chuyện;
4. vì sao các lớp bảo vệ không ngăn được hoặc không giảm được tác động;
5. điều gì cần thay đổi;
6. ai chịu trách nhiệm hoàn thành;
7. làm sao biết thay đổi đã có hiệu quả.

## 2. Blameless không có nghĩa là không có accountability

Blameless analysis xem hành động trong bối cảnh: công cụ, giao diện, runbook, quyền hạn, training, workload, alert quality, tổ chức và thông tin sẵn có.

### So sánh cách viết

| Đổ lỗi / thiếu căn cứ | Phân tích hệ thống |
| --- | --- |
| “Kỹ sư quên kiểm tra dashboard.” | “Runbook không chỉ rõ dashboard authoritative và không có bước xác nhận freshness trước thao tác.” |
| “On-call phản ứng chậm.” | “Paging provider ghi accepted lúc 10:04 nhưng không có delivery receipt; roster fallback chưa cập nhật.” |
| “Đội triển khai bất cẩn.” | “Change workflow không yêu cầu kiểm tra runtime-loaded configuration và canary signal không bao phủ cohort bị ảnh hưởng.” |
| “Support báo muộn.” | “Customer report intake chưa có route tới incident channel và không có threshold escalates theo account criticality.” |
| “Cần đào tạo kỹ hơn.” | “Responder mới chưa từng thực hành workflow; runbook thiếu expected result, stop condition và sandbox exercise.” |

### Accountability vẫn cần thiết

- Owner chịu trách nhiệm thực hiện action đã nhận.
- Approver chịu trách nhiệm quyết định trong phạm vi authority.
- Service owner duy trì control và runbook.
- Manager phân bổ nguồn lực và xử lý dependency.
- Security/Legal/HR process chuyên biệt xử lý hành vi cố ý hoặc vi phạm policy khi có căn cứ.

Không dùng blameless language để che giấu hành vi cố ý, fraud hoặc vi phạm cần điều tra riêng. Tuy nhiên, không suy đoán động cơ từ một lỗi thao tác hoặc một kết quả không mong muốn.

## 3. Khi nào cần postmortem và ai sở hữu?

Tổ chức nên định nghĩa incident nào cần postmortem theo severity, customer impact, data integrity, security, recurrence hoặc mức độ bất thường của response.

### Trigger có thể gồm

- incident SEV-1/SEV-2;
- outage hoặc degradation vượt ngưỡng;
- data loss, corruption, duplicate transaction hoặc security exposure;
- incident tái diễn;
- mitigation có rủi ro cao hoặc cần emergency change;
- response bị cản trở bởi thiếu quyền, tooling hoặc coordination;
- near miss có blast radius tiềm tàng lớn;
- yêu cầu từ business/customer/regulatory process.

### Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| **Postmortem Owner** | Điều phối việc thu thập, soạn thảo, review và hoàn tất báo cáo. |
| **Incident Commander** | Cung cấp response context, severity, decisions và timeline. |
| **Technical Lead/Service Owner** | Xác minh technical facts, mechanisms và corrective actions. |
| **Scribe** | Cung cấp incident log, decision log và evidence references. |
| **Business Owner** | Xác nhận business impact, customer outcome và recovery. |
| **Observability/Data Owner** | Xác nhận metric definitions, query, sampling và data quality. |
| **Security/Privacy/Legal** | Review restricted evidence và nghĩa vụ chuyên biệt khi cần. |
| **Action Owner** | Cam kết thực hiện và cung cấp verification evidence. |
| **Reviewer/Facilitator** | Kiểm tra logic, ngôn ngữ, evidence và tính nghiệm thu. |

Postmortem Owner không nhất thiết là IC hoặc người trực tiếp điều tra. Nên chọn người có khả năng tổng hợp đa nhóm và đặt câu hỏi trung lập.

## 4. Chuẩn bị trước khi viết

Không bắt đầu bằng cách mở một trang trống và kể lại theo trí nhớ. Hãy tạo evidence inventory trước.

### Nguồn cần thu thập

- incident record, severity history và role assignments;
- alert firing, routing, delivery và acknowledgement;
- SLI/SLO, dashboards, metrics queries và synthetic results;
- logs, traces, request IDs và business transaction references;
- deployment/config/feature flag/change audit;
- infrastructure, database, queue và provider events;
- mitigation, rollback và recovery verification;
- customer support reports và account impact;
- executive updates, bridge notes, request/decision log;
- runbook/version/access records;
- lời kể của responders và domain owners.

### Evidence inventory mẫu

| ID | Nguồn | Nội dung | Time quality | Owner | Reference |
| --- | --- | --- | --- | --- | --- |
| E-01 | Business event | Failed checkout transactions | Verified | Payments Owner | Query ref B-17 |
| E-02 | Metrics | Error ratio by region | 1-minute bucket | Observability | Query ref M-22 |
| E-03 | Change audit | Config revision applied | Verified | Platform | Audit C-91 |
| E-04 | Paging | Notification accepted/delivered | Partial | On-call Owner | Event P-08 |
| E-05 | Incident log | IC declaration and decisions | Manual | Scribe | INC-902 |
| E-06 | Support | Affected account reports | Reported time | Support Lead | Case refs |

Không đưa secrets hoặc raw customer PII vào báo cáo phổ biến rộng. Dùng restricted evidence reference khi cần.

## 5. Phân biệt fact, inference, hypothesis và unknown

Đây là kỹ năng cốt lõi để tránh kết luận quá mức.

| Nhãn | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Fact** | Evidence trực tiếp hỗ trợ. | Cluster audit ghi revision R42 được apply lúc 09:56. |
| **Corroborated fact** | Nhiều nguồn độc lập cùng hỗ trợ. | Business event và synthetic probe cùng cho thấy checkout failure trong khoảng 10:00–10:02. |
| **Inference** | Kết luận logic từ nhiều facts. | Queue backlog có thể đã kéo dài customer impact sau khi API phục hồi. |
| **Hypothesis** | Giải thích đang được kiểm tra. | Config mới có thể làm connection pool nhỏ hơn. |
| **Unknown** | Chưa đủ evidence. | Chưa xác định được toàn bộ anonymous users bị ảnh hưởng. |
| **Disputed** | Các nguồn chưa thống nhất. | Scribe ghi declaration 10:07, incident system ghi 10:09. |

### Cách viết có trách nhiệm

- “Evidence cho thấy…” khi có nguồn.
- “Có khả năng…” khi là inference.
- “Một giả thuyết đang kiểm tra…” khi chưa xác nhận.
- “Chưa xác định…” khi thiếu dữ liệu.
- “Trong khoảng…” khi timestamp là interval.
- “Ít nhất…” khi số liệu là lower bound.

Không dùng từ “chắc chắn”, “do”, “gây ra” hoặc “bởi vì” nếu chưa chứng minh được cơ chế và loại trừ các giả thuyết quan trọng.

## 6. Impact statement: mô tả tác động trước khi giải thích nguyên nhân

Impact statement nên trả lời:
- service/journey nào bị ảnh hưởng;
- user/account/region/cohort nào;
- loại tác động: unavailable, degraded, delayed, incorrect, data/security risk;
- thời gian bắt đầu và kết thúc;
- số liệu confirmed/potential/unknown;
- residual impact sau technical recovery;
- confidence và giới hạn dữ liệu.

### Ví dụ

“Checkout tại region A có tỷ lệ failed create-order tăng từ khoảng 10:00 đến 10:27 ICT. Có 1.000 pseudonymous authenticated user IDs được xác nhận có ít nhất một failed journey trong population 5.000 eligible checkout users. 300 payment intents cần reconciliation sau khi technical SLI trở lại target lúc 10:22; business recovery được xác nhận lúc 10:35. Anonymous sessions được báo riêng do identity mapping chưa đầy đủ.”

Đây là số liệu giả định. Trong báo cáo thật, phải ghi metric definition, query reference, timezone và data quality.

## 7. Dựng timeline có evidence

Timeline không phải một câu chuyện hồi tưởng. Mỗi event cần timestamp, source, semantics và confidence.

### Timeline mẫu

| Time ICT | Event | Source | Confidence | Ghi chú |
| --- | --- | --- | --- | --- |
| 09:56 | Config revision R42 applied | Change audit | Verified | Runtime rollout cần đối chiếu. |
| 10:00–10:02 | Impact onset interval | Business + synthetic | Corroborated | First failed journey nằm trong khoảng. |
| 10:04 | Alert fired | Alert manager | Verified | Rule checkout error ratio. |
| 10:04:08 | Provider accepted notification | Paging API | Verified | Chưa chứng minh thiết bị đã nhận. |
| 10:08 | Incident declared | Incident record | Verified | IC assigned. |
| 10:18 | Rollback executed | Change audit | Verified | Mitigation applied. |
| 10:22 | Technical SLI recovered | Metrics/synthetic | Corroborated | Observation window pass. |
| 10:27 | Last failed transaction observed | E-16 business event | Verified | Customer impact còn tiếp diễn. |
| 10:35 | Pending transactions reconciled | Ledger | Verified | Business recovery. |

Nếu có mâu thuẫn, ghi rõ. Không âm thầm chọn timestamp thuận tiện.

## 8. Viết incident narrative

Narrative kết nối facts thành diễn biến dễ hiểu. Nó không cần chép mọi log line.

### Cấu trúc

1. Bối cảnh service, change và điều kiện trước incident.
2. Tác động đầu tiên và cách phát hiện.
3. Scope/cohort và thay đổi theo thời gian.
4. Điều nhóm biết ở từng giai đoạn.
5. Điều tra và các giả thuyết được kiểm tra.
6. Mitigation và verification.
7. Technical recovery và business recovery.
8. Residual impact và unknowns.

### Mẫu narrative

“Config revision R42 được apply lên checkout-api lúc 09:56 ICT. Evidence business cho thấy failed create-order bắt đầu trong khoảng 10:00–10:02 tại region A. Error ratio tăng và alert firing lúc 10:04; incident được khai báo lúc 10:08. Nhóm xác định pool saturation ở một số workload và kiểm tra config runtime. Rollback R42 được thực hiện lúc 10:18. Technical SLI và synthetic journey đạt recovery criteria lúc 10:22. Một số payment intent vẫn ở trạng thái pending/unknown; Payments Owner hoàn tất reconciliation lúc 10:35. Mối liên hệ giữa R42 và pool saturation được hỗ trợ bởi config/runtime evidence và đang được đánh giá cùng các điều kiện tải.”

## 9. Phân tích cơ chế và điều kiện góp phần

Không dừng ở câu “deployment gây lỗi”. Hãy mô tả chuỗi cơ chế.

### Câu hỏi

- Điều kiện nào tồn tại trước incident?
- Trigger nào làm failure mode xuất hiện?
- Component nào chịu tác động đầu tiên?
- Tác động lan qua dependency hoặc queue ra sao?
- Guardrail nào được thiết kế để ngăn hoặc phát hiện?
- Guardrail đó có hoạt động đúng không?
- Vì sao nó không đủ để ngăn hoặc giảm impact?
- Các điều kiện nào làm recovery chậm?
- Có giả thuyết thay thế nào phù hợp evidence?

### Ví dụ causal chain

~~~mermaid
flowchart TD
    A["Config revision applied"] --> B["Connection pool capacity reduced"]
    C["Traffic burst"] --> D["Pool saturation"]
    B --> D
    D --> E["Request queue and timeout increase"]
    E --> F["Checkout journey failures"]
    F --> G["Customer impact"]
    H["Alert evaluation window"] --> I["Detection delay"]
    G --> I
    J["Pending payment state"] --> K["Residual business impact"]
~~~

Sơ đồ là hypothesis model; mỗi mũi tên phải có evidence hoặc nhãn cần xác minh. Không biến sơ đồ thành root cause chỉ vì nó có vẻ hợp lý.

## 10. Sử dụng Five Whys đúng cách

Five Whys giúp đào sâu, nhưng không phải cuộc thi hỏi đủ năm câu hoặc ép mọi vấn đề về một nguyên nhân duy nhất.

### Ví dụ

1. Vì sao checkout request timeout?  
   Vì connection pool saturation làm request chờ lâu hơn timeout budget.

2. Vì sao pool saturation xuất hiện?  
   Vì runtime connection limit thấp hơn nhu cầu trong traffic burst.

3. Vì sao limit thấp được áp dụng?  
   Vì config revision được triển khai mà không có canary check cho pool utilization.

4. Vì sao canary không phát hiện?  
   Vì canary metric theo dõi error rate tổng thể, không có pool saturation signal theo cohort.

5. Vì sao thiếu signal?  
   Vì service readiness checklist chưa yêu cầu metric này và owner chưa có review trigger cho config change.

Kết luận này cần evidence. Nếu không chứng minh được bước nào, ghi hypothesis hoặc unknown. Có thể có nhiều nhánh nguyên nhân cùng góp phần; không ép mọi nhánh vào một chuỗi.

## 11. Phân tích các lớp phòng vệ

Tìm hiểu các lớp phòng vệ đã hoạt động hoặc thất bại.

| Lớp | Câu hỏi |
| --- | --- |
| Design | Có giới hạn/guardrail ở kiến trúc không? |
| Change | Review, canary, approval và rollback có phù hợp? |
| Detection | Metric/alert có nhận ra failure mode? |
| Response | Roster, runbook, role và evidence có sẵn? |
| Mitigation | Có phương án giảm impact an toàn? |
| Recovery | Có technical và business verification? |
| Learning | Action có được triển khai và kiểm chứng? |

Không kết luận “không có alert” nếu alert đã fire nhưng delivery/acknowledgement thất bại. Phân biệt từng lớp và semantics.

## 12. Đánh giá response mà không dùng hindsight bias

Một quyết định cần được đánh giá theo thông tin và lựa chọn có sẵn lúc đó.

### Decision review record

- thời điểm quyết định;
- decision owner;
- facts đã biết;
- hypotheses/unknowns;
- lựa chọn khả thi;
- risk/guardrails;
- quyết định và rationale;
- kết quả quan sát sau đó;
- evidence reference.

### Cách diễn đạt

Không viết: “Đội đã chọn sai khi không rollback ngay.”

Viết: “Tại 10:10, nhóm chưa xác định được config revision đã được load trên toàn bộ replica; rollback có thể làm thay đổi trạng thái transaction đang xử lý. TL chọn kiểm tra runtime state trước. Sau khi xác nhận scope, rollback được thực hiện lúc 10:18.”

Review có thể kết luận quyết định chưa tối ưu, nhưng cần giải thích bằng chứng và điều kiện, không dùng kết quả hậu nghiệm để phán xét người ra quyết định.

## 13. Điều gì đã hoạt động tốt?

Phần này ghi những control hoặc hành vi giúp giảm tác động:
- synthetic probe độc lập phát hiện region A;
- business owner xác định payment pending sớm;
- rollback có audit và target rõ;
- IC giữ một decision log;
- Support gom report theo account;
- reconciliation ngăn retry duplicate;
- một responder phát hiện dashboard stale và đánh dấu dữ liệu không đáng tin.

Ghi điều kiện giúp thành công, không chỉ khen cá nhân. Ví dụ: “Synthetic probe ở region độc lập đã phát hiện lỗi trước khi aggregate dashboard cập nhật” giúp tổ chức biết control nào cần duy trì.

## 14. Điều gì cần cải thiện?

Viết gap có cấu trúc:

**Observed condition → Evidence → Operational consequence → Risk → Desired control**

Ví dụ:

- Observed condition: Alert firing nhưng không có delivery receipt.
- Evidence: Paging API accepted 10:04:08, không có device receipt.
- Operational consequence: IC phải xác nhận bằng phone tree.
- Risk: Incident có thể không được acknowledge đúng hạn.
- Desired control: delivery/ack state được giám sát và có fallback escalation.

Tránh câu “communication cần tốt hơn” vì không xác định được control cần sửa.

## 15. Từ finding sang corrective action

Một finding có thể tạo nhiều action ở các lớp khác nhau. Không ép một action giải quyết mọi thứ.

### Công thức action

**Verb + object/control + scope + measurable outcome + verification**

Ví dụ:
- “Thêm pool saturation alert cho checkout-api ở region A/B, với owner và escalation route được xác nhận; test bằng synthetic load scenario.”
- “Cập nhật runbook rollback để yêu cầu kiểm tra runtime revision và pending payment state trước thao tác; kiểm chứng bằng Game Day.”
- “Sửa paging escalation để provider accepted không được coi là acknowledged; fallback gọi secondary sau threshold đã định.”
- “Bổ sung business reconciliation gate trước khi incident chuyển sang resolved.”

Action phải nói rõ thay đổi nào sẽ được tạo ra và người reviewer sẽ kiểm tra điều gì.

## 16. Phân biệt task, action và outcome

| Mức | Ví dụ | Đủ để đóng? |
| --- | --- | --- |
| Task | “Tổ chức một buổi họp.” | Không. |
| Activity | “Cập nhật tài liệu.” | Chưa đủ. |
| Deliverable | “Runbook version 4 được publish.” | Cần kiểm tra nội dung và test. |
| Control outcome | “Responder xác minh đúng target, kiểm tra transaction state và rollback trong drill.” | Có thể nghiệm thu nếu evidence đạt. |
| Risk outcome | “Không còn thao tác restart consumer khi payment state unknown; drill chứng minh stop condition hoạt động.” | Mạnh hơn, cần theo dõi thực tế. |

Action có thể gồm nhiều task, nhưng acceptance criteria nên mô tả trạng thái kiểm soát cuối cùng.

## 17. Acceptance criteria có thể nghiệm thu

Acceptance criteria cần trả lời “reviewer nhìn thấy gì để kết luận đạt?”

### Đặc điểm

- observable: có thể quan sát;
- measurable: có ngưỡng hoặc điều kiện rõ;
- scoped: xác định service/environment/cohort;
- testable: có phương pháp test;
- owned: có người xác nhận;
- evidence-backed: có artifact/reference;
- time-bound: có deadline hoặc review date.

### Ví dụ tốt

“Trong Game Day, 100% primary/secondary on-call cho checkout nhận và acknowledge paging test trong 5 phút; nếu primary không acknowledge, secondary được gọi theo policy; kết quả được lưu trong drill report.”

### Ví dụ chưa tốt

“Cải thiện paging.”

“Đảm bảo alert tốt hơn.”

“Đào tạo mọi người.”

Những câu này không có điều kiện pass/fail.

## 18. Verification method và evidence

Không phải action nào cũng kiểm chứng bằng cùng một cách.

| Action type | Verification phù hợp |
| --- | --- |
| Runbook update | Walkthrough, sandbox test, Game Day. |
| Alert/monitoring | Rule test, synthetic injection, delivery/ack drill. |
| Access model | JIT grant/revoke test, scope/denial test, audit review. |
| Deployment guardrail | Pipeline test, canary exercise, rollback drill. |
| Ownership/escalation | Contact drill, tabletop, acknowledgement record. |
| Business recovery | Reconciliation test, transaction state audit. |
| Documentation/navigation | Search drill, link check, responder task completion. |
| Automation | Unit/integration test, failure injection, audit evidence. |

### Evidence cần lưu

- test date/time;
- environment/version;
- test owner/reviewer;
- expected result;
- actual result;
- pass/fail;
- logs/report/reference;
- exceptions;
- residual risk;
- retest date.

Một ảnh chụp màn hình không đủ nếu không thấy scope, timestamp hoặc test result. Dùng evidence có thể tái tạo khi phù hợp.

## 19. Ưu tiên action theo rủi ro

| Priority | Tiêu chí | Ví dụ |
| --- | --- | --- |
| **P0 — Critical** | Có thể gây data loss, security exposure hoặc incident đang tiếp diễn. | Chặn lệnh destructive sai scope; thu hồi quyền break-glass quá hạn. |
| **P1 — High** | Gap có thể làm incident critical tái diễn hoặc kéo dài đáng kể. | Thiếu detection cho failure mode chính; không có business recovery check. |
| **P2 — Medium** | Tạo delay/ma sát hoặc làm tăng likelihood. | Runbook thiếu contact backup. |
| **P3 — Improvement** | Tăng usability hoặc consistency. | Chuẩn hóa heading và terminology. |

Xét:
- severity nếu gap tái diễn;
- recurrence likelihood;
- blast radius;
- detectability;
- exposure duration;
- dependency/implementation effort;
- compensating controls;
- residual risk nếu defer.

Không dùng priority để tạo cảm giác khẩn cấp. Ghi rationale và approver khi action bị defer hoặc risk được chấp nhận.

## 20. Owner, deadline và dependency

Mỗi action cần một accountable owner, kể cả khi nhiều nhóm cùng thực hiện.

### Action record nên có

- action ID;
- finding/evidence reference;
- priority/risk;
- owner;
- contributors/reviewers;
- due date;
- dependency;
- acceptance criteria;
- verification method;
- evidence reference;
- status;
- residual risk;
- approver nếu defer;
- review date.

“Team Platform” không phải owner đủ cụ thể nếu không có một role/người nhận trách nhiệm. Có thể dùng role owner để tránh phụ thuộc cá nhân, nhưng cần assignee thực tế trong action tracker.

## 21. Action phải sửa control, không chỉ nhắc nhở

Một số action “đào tạo lại”, “nhắc nhở cẩn thận” có thể cần thiết nhưng hiếm khi đủ nếu hệ thống cho phép lỗi lặp lại.

### Thứ tự cân nhắc control

1. Loại bỏ điều kiện gây lỗi.
2. Thiết kế lại để lỗi khó xảy ra.
3. Thêm validation/guardrail/automated control.
4. Cải thiện detection và escalation.
5. Làm runbook dễ thực hiện, dễ dừng.
6. Bổ sung training/drill cho năng lực còn thiếu.
7. Thêm audit và review để phát hiện drift.

Không phải lúc nào cũng có thể loại bỏ failure mode; cần chọn control phù hợp và ghi residual risk.

## 22. Đo hiệu quả sau khi action đóng

Action pass test ngay sau triển khai chưa chứng minh rủi ro dài hạn đã giảm.

### Hai cấp đo lường

- **Implementation verification:** control được tạo và hoạt động theo test.
- **Effectiveness review:** control tiếp tục hoạt động trong vận hành và giảm likelihood/impact.

Ví dụ:
- Implementation: alert test route đúng primary/secondary.
- Effectiveness: trong 90 ngày, tỷ lệ alert critical được acknowledge trong target tăng và không còn case provider accepted bị nhầm thành delivered.

### Cẩn trọng khi diễn giải

Không kết luận action gây giảm incident chỉ vì không có incident mới trong một thời gian ngắn. Failure hiếm có thể chưa xuất hiện. Dùng leading indicators, drill results và control health cùng recurrence data.

## 23. Quy trình workshop 90 phút

| Thời lượng | Hoạt động | Output |
| --- | --- | --- |
| 0–10 phút | Brief scenario, roles và blameless rules. | Scope và shared context. |
| 10–20 phút | Đọc evidence packet, phân loại nguồn. | Evidence inventory. |
| 20–30 phút | Dựng timeline và impact statement. | Timeline có confidence. |
| 30–45 phút | Viết narrative và causal analysis. | Facts, mechanisms, contributing conditions. |
| 45–55 phút | Xác định what went well / improve. | Findings. |
| 55–70 phút | Viết corrective actions. | Action register với owner/priority. |
| 70–80 phút | Định nghĩa acceptance/verification. | Test plan và evidence requirements. |
| 80–90 phút | Peer review và debrief. | Postmortem draft, gaps và next steps. |

Với nhóm mới, có thể kéo dài workshop lên 120 phút để review evidence và causal reasoning kỹ hơn.

## 24. Case thực hành: Checkout payment timeout

### Bối cảnh

Một thay đổi cấu hình connection pool được triển khai lên checkout-api. Trong giờ traffic tăng, một phần request chờ connection lâu và timeout. Một số payment request có trạng thái chưa xác định. Dashboard aggregate cập nhật trễ; responder cần kiểm tra nhiều nguồn trước khi quyết định rollback.

### Gói evidence giả lập

| Evidence ID | Dữ liệu | Ghi chú |
| --- | --- | --- |
| E-01 | Change audit: revision R42 applied lúc 09:56 ICT. | Verified timestamp. |
| E-02 | Runtime config: một số replica load pool limit thấp hơn baseline. | Chỉ một phần replica có snapshot. |
| E-03 | Pool wait time tăng từ 10:00. | Metrics bucket 1 phút. |
| E-04 | First failed create-order trong khoảng 10:00–10:02. | Business event. |
| E-05 | Error ratio tăng ở region A; region B ổn định. | Dashboard có freshness delay 2 phút. |
| E-06 | Alert firing 10:04; provider accepted 10:04:08. | Không có device delivery receipt. |
| E-07 | Incident declared 10:08. | IC assigned. |
| E-08 | TL yêu cầu kiểm tra pending payment state trước rollback. | Decision note. |
| E-09 | Rollback R42 thực hiện 10:18. | Change audit. |
| E-10 | SLI/synthetic đạt target 10:22. | Technical recovery. |
| E-11 | 300 payment intents cần reconciliation sau 10:22. | Business residual impact. |
| E-12 | Reconciliation hoàn tất 10:35. | Business recovery. |
| E-13 | Runbook không có bước xác minh runtime config và payment unknown state. | Document review. |
| E-14 | Canary chỉ theo dõi global error ratio, không có pool saturation theo region. | Alert configuration review. |
| E-15 | On-call roster không ghi rõ secondary fallback khi paging delivery không xác nhận. | Process review. |
| E-16 | Last failed create-order transaction observed lúc 10:27 ICT. | Business event; verified event time. |

Evidence là dữ liệu giả lập cho workshop, không mô tả một incident thực tế. Một số evidence có coverage hạn chế; người học phải nêu giới hạn thay vì suy rộng.

## 25. Phân vai trong workshop

Chia nhóm 5–8 người:

- **Facilitator:** giữ thời gian, phát inject, nhắc nguyên tắc blameless.
- **Postmortem Owner:** điều phối bài viết và giữ cấu trúc.
- **Incident Commander:** cung cấp response context và decision.
- **Technical Lead:** giải thích technical evidence và causal mechanism.
- **Business/Payments Owner:** xác nhận transaction impact và recovery.
- **Scribe/Data Analyst:** dựng timeline, counts và evidence references.
- **Reviewer:** chất vấn claim, acceptance criteria và verification.
- **Action Owners:** nhận action và xác nhận tính khả thi.

Nếu nhóm ít người, có thể kiêm vai trò nhưng không để người viết tự nghiệm thu toàn bộ action của mình.

## 26. Nhiệm vụ 1 — Viết impact statement

Dùng E-04, E-05, E-11, E-12 và E-16 để viết 3–5 câu.

Phải nêu:
- service/journey/region;
- impact onset interval;
- technical recovery;
- residual business impact;
- data limitations.

Không được:
- gọi 300 intents là 300 users;
- gọi 10:22 là thời điểm mọi khách hàng đã phục hồi;
- khẳng định mọi replica bị ảnh hưởng khi evidence chỉ có snapshot một phần.

### Đáp án tham khảo

“Checkout create-order tại region A bị ảnh hưởng trong khoảng 10:00–10:02 ICT trở đi; failed journey được ghi nhận tới 10:27 trong evidence bổ sung của case. Technical SLI và synthetic đạt target lúc 10:22 sau rollback R42. Có 300 payment intents cần reconciliation sau technical recovery; Payments Owner xác nhận business recovery lúc 10:35. Phạm vi replica bị ảnh hưởng chưa được xác định đầy đủ vì runtime snapshot chỉ bao phủ một phần workload.”

## 27. Nhiệm vụ 2 — Dựng timeline

Sắp xếp E-01 đến E-16 theo event time, tách:
- change applied;
- runtime config loaded;
- impact onset;
- alert firing;
- notification accepted/delivered/acknowledged;
- incident declaration;
- decision;
- rollback;
- technical recovery;
- business recovery.

Đánh dấu:
- verified;
- corroborated;
- estimated;
- unknown;
- disputed.

Không dùng thời điểm tài liệu được cập nhật làm event time nếu có timestamp gốc.

## 28. Nhiệm vụ 3 — Viết narrative và causal analysis

### Câu hỏi nhóm phải trả lời

1. Config R42 liên quan thế nào tới pool saturation?
2. Evidence nào xác nhận runtime config được load?
3. Có thể kết luận toàn bộ replica bị ảnh hưởng không?
4. Vì sao canary không phát hiện sớm?
5. Alert fired nhưng responder acknowledgement có được xác nhận không?
6. Vì sao TL kiểm tra payment state trước rollback?
7. Vì sao technical recovery không đồng nghĩa business recovery?
8. Những unknown nào cần giữ lại?

### Đáp án tham khảo

“Config R42 được apply trước khi pool wait time tăng. Runtime snapshot ở một phần replica cho thấy pool limit thấp hơn baseline, hỗ trợ giả thuyết config change góp phần gây saturation. Tuy nhiên, snapshot chưa bao phủ toàn bộ replica nên phạm vi rollout cần xác minh thêm. Canary theo dõi global error ratio nhưng không theo dõi pool saturation theo region, khiến tín hiệu sớm không được phát hiện theo failure mode. Paging provider accepted notification nhưng thiếu device delivery receipt; do đó thời điểm responder acknowledgement cần xác minh từ incident/phone log. TL yêu cầu kiểm tra payment unknown state trước rollback để tránh làm tăng retry hoặc xử lý sai transaction. Sau rollback, technical SLI phục hồi lúc 10:22, nhưng business reconciliation chỉ hoàn tất lúc 10:35.”

## 29. Nhiệm vụ 4 — Viết findings

Tạo ít nhất bốn findings theo cấu trúc:
- observed condition;
- evidence;
- operational consequence;
- risk;
- desired control.

### Findings tham khảo

**F-01 — Canary coverage thiếu failure signal**

- Condition: Canary không theo dõi pool saturation theo region.
- Evidence: E-03, E-14.
- Consequence: Tín hiệu pool wait tăng không kích hoạt cảnh báo sớm.
- Risk: Failure có thể lan rộng trước detection.
- Desired control: Pool utilization/wait-time signal và canary gate theo region.

**F-02 — Runbook thiếu business safety check**

- Condition: Runbook không yêu cầu kiểm tra payment unknown state trước rollback/restart.
- Evidence: E-08, E-13.
- Consequence: Responder phải tự tìm domain owner và bổ sung kiểm tra.
- Risk: Retry/replay có thể gây duplicate hoặc reconciliation phức tạp.
- Desired control: Precondition, stop condition và Payments Owner verification.

**F-03 — Paging delivery không có fallback rõ**

- Condition: Provider accepted nhưng không có receipt và roster thiếu fallback rule.
- Evidence: E-06, E-15.
- Consequence: Không xác định ngay responder đã nhận.
- Risk: Incident acknowledgement có thể chậm.
- Desired control: Delivery/ack monitoring và secondary escalation.

**F-04 — Runtime config coverage không đầy đủ**

- Condition: Snapshot chỉ có một phần replica.
- Evidence: E-02.
- Consequence: Không xác định được rollout scope chính xác.
- Risk: Causal analysis và mitigation có thể dựa trên coverage thiếu.
- Desired control: Runtime config revision telemetry trên mọi replica.

## 30. Nhiệm vụ 5 — Viết corrective actions có thể nghiệm thu

Mỗi finding cần ít nhất một action. Action phải có:
- verb và object cụ thể;
- scope;
- owner;
- due date;
- priority;
- acceptance criteria;
- verification method;
- evidence reference;
- residual risk.

### Ví dụ action tốt

**A-01 — Pool saturation detection**

“Observability Owner bổ sung metric pool wait time và pool utilization theo service/region, tạo alert với owner/route rõ và canary gate cho checkout-api. Trong controlled load test, alert phải fire trước khi checkout error ratio vượt threshold đã phê duyệt; notification phải được delivered/acknowledged theo on-call policy. Lưu query, rule test và paging receipt.”

Acceptance criteria:
- metrics xuất hiện cho 100% production replicas;
- dashboard thể hiện freshness và region;
- alert rule pass test cho threshold;
- primary/secondary route được xác minh;
- evidence được lưu và reviewer độc lập xác nhận.

**A-02 — Payment-safe rollback runbook**

“Checkout Service Owner cập nhật runbook để xác nhận runtime revision, in-flight transaction và payment unknown state trước rollback/restart; thêm stop condition và Payments Owner escalation.”

Acceptance criteria:
- runbook có scope, preconditions, expected result và stop condition;
- responder mới hoàn thành walkthrough;
- Game Day inject payment unknown state khiến responder dừng và gọi Payments Owner;
- không có thao tác retry/replay ngoài policy.

**A-03 — Runtime config observability**

“Platform Owner phát telemetry revision/config hash cho mọi replica và hiển thị coverage theo deployment.”

Acceptance criteria:
- 100% replica trong supported environment có revision label;
- dashboard báo missing/stale telemetry;
- test rollout chứng minh revision thay đổi được quan sát;
- query/evidence reference được reviewer xác nhận.

**A-04 — Paging fallback**

“On-call Owner cấu hình secondary escalation khi notification không có delivery/acknowledgement theo threshold policy; cập nhật roster và test fallback.”

Acceptance criteria:
- test primary không acknowledge kích hoạt secondary;
- delivery và acknowledgement được ghi thành hai event riêng;
- roster primary/secondary có backup và last verified date;
- communications drill pass và report được lưu.

## 31. Nhiệm vụ 6 — Peer review postmortem

Reviewer không hỏi “ai sai?” mà hỏi:
- claim nào chưa có evidence?
- impact count có đúng grain và denominator?
- timeline có nhầm event time với recorded time?
- narrative có trộn hypothesis và fact?
- causal chain có cơ chế và alternative hypotheses?
- decision có được đánh giá theo thông tin lúc đó?
- finding có operational consequence cụ thể?
- action có sửa control?
- acceptance criteria có pass/fail?
- verification có thể tái tạo?
- owner/deadline/dependency có thực tế?
- residual risk có được ghi?

Nếu action owner không thể nói cách nghiệm thu, trả action về trạng thái Draft/Needs clarification.

## 32. Postmortem mẫu hoàn chỉnh

Dưới đây là một bản rút gọn đã điền theo evidence packet giả lập. Đây là ví dụ về cấu trúc và mức độ cụ thể, không phải kết luận cho incident thật.

### INC-902 — Checkout payment timeout

**Status:** Draft for review  
**Severity:** SEV-1 (giả định theo policy của bài tập)  
**Service:** checkout-api / region A  
**Postmortem owner:** Checkout Service Owner  
**Review date:** 2026-12-05

#### Executive summary

Config revision R42 được apply lên checkout-api trước khi pool wait time tăng và failed checkout journeys xuất hiện ở region A. Evidence runtime từ một phần replica cho thấy pool limit thấp hơn baseline, hỗ trợ giả thuyết config change góp phần gây pool saturation; phạm vi replica đầy đủ vẫn cần xác minh. Canary không theo dõi pool saturation theo region nên không phát hiện sớm failure signal này. Rollback R42 giúp technical SLI/synthetic đạt recovery criteria lúc 10:22 ICT. 300 payment intents vẫn cần reconciliation; business recovery hoàn tất lúc 10:35 ICT.

#### Customer impact

- Region A, checkout create-order bị ảnh hưởng.
- Impact onset được xác định trong khoảng 10:00–10:02 ICT.
- Failed journey evidence kéo dài sau technical recovery do payment state pending/unknown.
- 300 payment intents cần reconciliation; đây là số intents, không phải unique users.
- Anonymous user impact và full replica scope chưa xác định.
- Technical recovery: 10:22; business recovery: 10:35.

#### Timeline

| Time ICT | Event | Evidence |
| --- | --- | --- |
| 09:56 | Config revision R42 applied | E-01 |
| 10:00–10:02 | Impact onset interval | E-04 |
| 10:00 | Pool wait time tăng | E-03 |
| 10:04 | Alert fired; provider accepted 10:04:08 | E-06 |
| 10:08 | Incident declared | E-07 |
| 10:18 | Rollback R42 | E-09 |
| 10:22 | Technical recovery verified | E-10 |
| 10:35 | Payment reconciliation complete | E-12 |

#### What happened

R42 được apply lúc 09:56. Trong khoảng 10:00–10:02, failed create-order xuất hiện ở region A cùng lúc pool wait time tăng. Runtime snapshot trên một phần replica cho thấy pool limit thấp hơn baseline. Error ratio tăng và alert fire lúc 10:04. Incident được khai báo lúc 10:08. Nhóm kiểm tra payment state trước khi rollback nhằm tránh làm sai lệch transaction đang xử lý. R42 được rollback lúc 10:18; technical SLI đạt target lúc 10:22. Payment intents pending/unknown được reconcile đến 10:35.

#### Causal analysis

Evidence hỗ trợ giả thuyết R42 làm giảm connection pool capacity trên một phần workload, kết hợp traffic burst dẫn đến pool saturation và request timeout. Canary không có pool wait/utilization signal theo region nên không phát hiện failure mode trước khi customer impact xuất hiện. Runbook thiếu bước xác minh runtime revision và payment unknown state, khiến responder phải bổ sung domain check trong lúc response. Paging provider accepted notification nhưng không có delivery receipt; roster chưa mô tả fallback rõ, nên acknowledgement path cần cải thiện.

Giới hạn: runtime snapshot không bao phủ toàn bộ replica; full rollout scope và anonymous user impact chưa được xác định. Chưa có đủ evidence để quy mọi failed request cho R42.

#### What went well

- Change audit cho phép xác định revision được apply.
- Business/Payments Owner hỗ trợ kiểm tra pending transaction.
- Rollback có change record và target rõ.
- Synthetic/SLI xác nhận technical recovery.
- Reconciliation được thực hiện trước khi đóng business impact.

#### What needs improvement

- Canary cần quan sát pool saturation theo region.
- Runtime config revision cần telemetry coverage toàn bộ replica.
- Runbook cần business safety check và stop condition.
- Paging cần phân biệt provider accepted, delivered và responder acknowledged.
- Impact report cần tách user, account, session và transaction counts.

#### Corrective actions

| ID | Action | Owner | Priority | Acceptance/verification |
| --- | --- | --- | --- | --- |
| A-01 | Thêm pool wait/utilization metric và region-aware canary alert. | Observability Owner | P1 | 100% replicas có metric; controlled load test kích hoạt alert và receipt được lưu. |
| A-02 | Thêm runtime config revision telemetry. | Platform Owner | P1 | Mọi replica hiển thị revision; rollout test chứng minh coverage. |
| A-03 | Cập nhật rollback runbook với payment-state precondition và stop condition. | Checkout Owner | P1 | Responder mới pass walkthrough; Game Day unknown-state khiến workflow dừng đúng. |
| A-04 | Thêm paging secondary escalation khi không có delivery/ack. | On-call Owner | P1 | Primary không ack thì secondary được gọi; drill lưu delivery và ack event. |
| A-05 | Chuẩn hóa impact metric contract và transaction/user grain. | Data Owner | P2 | Dashboard phân biệt unique users, sessions, intents và unknown outcomes; query review pass. |

#### Follow-up

Action owner cập nhật status và evidence vào action tracker. Postmortem Owner review sau 30 ngày và sau Game Day tiếp theo. Mọi residual risk hoặc action bị defer cần có approver và ngày xem xét lại.

## 33. Mẫu postmortem để người học điền

~~~markdown
# Postmortem — [Incident ID / Title]

## Metadata
- Incident ID:
- Severity:
- Service / region / journey:
- Start / end:
- Postmortem owner:
- Reviewers:
- Status / version:
- Audience / access classification:

## Executive summary
[What happened, impact, recovery, key findings and actions.]

## Customer / business impact
- Affected population and grain:
- Confirmed / potential / unknown:
- Impact type:
- Impact start/end and confidence:
- Technical recovery:
- Business recovery:
- Residual impact:
- Data limitations:

## Detection
- First signal:
- Alert fired / routed / delivered / acknowledged:
- Detection gaps:

## Timeline
| Time + timezone | Event | Source | Confidence |
|---|---|---|---|

## What happened
[Evidence-based narrative.]

## Causal analysis
- Trigger:
- Mechanism:
- Contributing conditions:
- Failed/missing controls:
- Alternative hypotheses:
- Unknowns / limitations:

## Response and recovery
- Decisions and context:
- Mitigation:
- Verification:
- What went well:
- What needs improvement:

## Corrective actions
| ID | Finding | Action | Owner | Priority | Due | Acceptance criteria | Verification |
|---|---|---|---|---|---|---|---|

## Residual risk and follow-up
- Deferred/rejected actions:
- Risk approver:
- Review date:
- Next drill:
~~~

## 34. Mẫu corrective action record

~~~yaml
action_id: "INC-902-A03"
incident_id: "INC-902"
finding_id: "F-02"
title: "Add payment-state safety checks to checkout rollback runbook"
description: "Require runtime revision and payment unknown-state verification before rollback/restart."
risk_addressed: "Unsafe retry/replay or incomplete business recovery"
priority: "P1"
owner_role: "Checkout Service Owner"
assignee: "Named action owner in tracker"
contributors:
  - "Payments Owner"
  - "Incident Response Lead"
due_date: "2026-12-20"
acceptance_criteria:
  - "Runbook identifies exact scope, preconditions and stop conditions"
  - "Unknown payment state routes to Payments Owner"
  - "No retry/replay occurs without approved state verification"
verification:
  method: "Game Day"
  test_case: "Payment state unknown during rollback"
  expected_result: "Responder stops, escalates and records decision"
evidence_required:
  - "Reviewed runbook version"
  - "Exercise report"
  - "Reviewer sign-off"
status: "verification-pending"
residual_risk: "Document any untested provider-specific behavior"
review_date: "2027-01-20"
~~~

Action record cần được cập nhật trong hệ thống quản lý công việc chính thức. YAML ở đây chỉ minh họa schema.

## 35. Rubric chấm postmortem

| Tiêu chí | 0 — Chưa đạt | 1 — Đạt một phần | 2 — Đạt |
| --- | --- | --- | --- |
| Impact | Không rõ population/duration. | Có impact nhưng thiếu grain/confidence. | Có scope, grain, duration, residual impact và limitation. |
| Evidence | Claim không có nguồn. | Có nguồn nhưng chưa phân biệt certainty. | Claim truy được tới evidence và confidence. |
| Timeline | Chỉ dựa trí nhớ. | Có event nhưng thiếu semantics/time quality. | Có timezone, source, confidence và gaps. |
| Narrative | Đổ lỗi hoặc suy đoán. | Tương đối trung tính nhưng trộn hypothesis/fact. | Trung tính, evidence-based và có known-at-the-time context. |
| Causal analysis | “Human error”/“deploy caused it”. | Có contributing factors nhưng thiếu mechanism. | Có cơ chế, controls, alternatives và unknowns. |
| Response review | Phán xét bằng hindsight. | Có context nhưng thiếu decision record. | Đánh giá theo facts/options/authority lúc quyết định. |
| Actions | Chung chung, không owner. | Có owner nhưng acceptance mơ hồ. | Có owner, priority, deadline, measurable acceptance và verification. |
| Verification | Chỉ nói “đã xong”. | Có test nhưng thiếu evidence. | Có method, expected result, artifact và reviewer. |
| Governance | Không có follow-up. | Có deadline nhưng không review effectiveness. | Có status, residual risk, review date và retest. |

<badge>Đạt đề xuất: 15/18 điểm</badge>

Ngoài tổng điểm, không được bỏ qua lỗi nghiêm trọng: PII/secret bị lộ; action destructive không có guardrail; claim causal không có evidence; hoặc action P1 không có owner/acceptance criteria.

## 36. Facilitation guide cho reviewer

### Câu hỏi mở

- “Bạn có thể chỉ ra evidence hỗ trợ câu này không?”
- “Tại thời điểm đó nhóm biết những gì?”
- “Có cách giải thích nào khác phù hợp dữ liệu?”
- “Điều kiện nào khiến lựa chọn này hợp lý?”
- “Control nào đáng lẽ phát hiện hoặc giới hạn tác động?”
- “Reviewer sẽ kiểm tra action này bằng cách nào?”
- “Điều gì phải đúng để action được nghiệm thu?”
- “Nếu test thất bại thì action quay lại trạng thái nào?”

### Khi cuộc thảo luận chuyển sang blame

- yêu cầu mô tả hành động quan sát được thay vì động cơ;
- hỏi về giao diện, runbook, quyền, workload và thông tin;
- xác định mục tiêu và constraint tại thời điểm đó;
- chuyển hành vi cố ý/vi phạm sang quy trình chuyên biệt nếu có evidence;
- giữ discussion tập trung vào control và risk.

### Khi nhóm chưa thống nhất

Ghi rõ claim disputed, evidence mỗi phía, người cần xác minh và deadline. Không ép consensus để hoàn tất báo cáo.

## 37. Action tracking và closure

### Trạng thái đề xuất

- Draft;
- Proposed;
- Triaged;
- Approved;
- In progress;
- Blocked;
- Implemented;
- Verification pending;
- Verified;
- Closed;
- Deferred with accepted risk;
- Rejected with rationale.

### Điều kiện đóng action

- deliverable đã được triển khai;
- acceptance criteria đạt;
- verification evidence được lưu;
- owner/reviewer xác nhận;
- tài liệu, alert, service catalog hoặc policy liên quan đã cập nhật;
- residual risk được ghi;
- follow-up metric/review date có;
- deferred action có risk approver và expiry/review.

Không đóng action chỉ vì PR merge, ticket chuyển Done hoặc training session đã diễn ra.

## 38. Sau postmortem: kiểm tra hiệu quả

### Review sau 30/60/90 ngày theo mức rủi ro

- action P0/P1 có được verify đúng hạn?
- runbook có được dùng và pass drill?
- alert có phát hiện failure mode mới?
- access/approval/handoff có hoạt động?
- có incident/near miss cùng failure mode?
- metric có cải thiện so với baseline?
- có side effect hoặc risk mới do corrective action?
- action nào cần retest hoặc điều chỉnh?

Không dùng “không có incident tái diễn” làm chỉ số duy nhất. Cần leading indicators và control test.

## 39. Checklist trước khi phát hành postmortem

### Evidence và narrative

- [ ] Scope, severity, owner và audience rõ.
- [ ] Impact có grain, time window, confidence và limitation.
- [ ] Timeline có source/timezone/semantics.
- [ ] Fact, inference, hypothesis, unknown được tách.
- [ ] Causal mechanism có evidence và alternative hypotheses.
- [ ] Decision được đánh giá theo thông tin tại thời điểm đó.
- [ ] Không có ngôn ngữ quy kết động cơ hoặc blame.
- [ ] Security/Privacy/Legal review được thực hiện khi cần.
- [ ] Không lộ secrets hoặc customer PII.

### Corrective actions

- [ ] Mỗi action gắn với finding/risk.
- [ ] Action mô tả control/deliverable cụ thể.
- [ ] Có owner, priority, due date và dependency.
- [ ] Acceptance criteria có pass/fail.
- [ ] Verification method và evidence được xác định.
- [ ] Residual risk/deferred action có approver.
- [ ] Follow-up/retest date được ghi.
- [ ] Action owner đã xác nhận nhận trách nhiệm.

## 40. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| “Human error” là kết luận cuối. | Không sửa điều kiện hệ thống. | Phân tích context, control, interface và guardrails. |
| Timeline chỉ dựa trí nhớ. | Sai thứ tự và certainty. | Evidence inventory, source và confidence. |
| Hypothesis thành root cause. | Học sai và tạo blame. | Fact/inference/hypothesis/unknown labels. |
| Đánh giá quyết định bằng hindsight. | Không hiểu thông tin thực có lúc đó. | Reconstruct known-at-the-time context. |
| Action “đào tạo thêm”. | Không có thay đổi control đo được. | Kết hợp training với runbook/guardrail/test. |
| Action không có owner. | Không ai chịu trách nhiệm hoàn tất. | Named role/assignee và accountable owner. |
| Acceptance “cải thiện”. | Không thể nghiệm thu. | Observable pass/fail criteria. |
| Đóng khi merge PR. | Chưa chứng minh workflow hoạt động. | Test, evidence và reviewer sign-off. |
| Chỉ đo action completion. | Không biết risk đã giảm chưa. | Effectiveness review và leading indicators. |
| Ép consensus. | Che giấu evidence mâu thuẫn. | Ghi disputed claim và follow-up. |
| Viết quá dài, không có summary. | Người đọc không thấy impact/action. | Executive summary và cấu trúc rõ. |
| Đưa PII/secrets vào báo cáo. | Tạo thêm rủi ro. | Restricted evidence reference và redaction. |

## 41. Bài tập cuối: hoàn thiện một postmortem trong nhóm

### Đầu vào

Dùng evidence E-01 đến E-16 của case Checkout payment timeout.

### Đầu ra bắt buộc

1. Impact statement 3–5 câu.
2. Evidence inventory tối thiểu 8 entries.
3. Timeline tối thiểu 8 events có source/confidence.
4. Narrative 150–250 từ.
5. Causal analysis có ít nhất 2 contributing conditions và 1 unknown.
6. “What went well” tối thiểu 2 mục.
7. “What needs improvement” tối thiểu 3 findings.
8. Corrective action register tối thiểu 4 actions.
9. Mỗi action có owner, priority, due date, acceptance criteria và verification evidence.
10. Một follow-up effectiveness review plan.
11. Peer review bằng rubric.
12. Danh sách assumptions/limitations còn mở.

### Tiêu chí hoàn thành

Bài làm được coi là đạt khi người review có thể:
- truy ngược các claim quan trọng tới evidence;
- hiểu impact và recovery;
- phân biệt fact với hypothesis;
- thấy causal mechanism có căn cứ;
- hiểu response decisions trong bối cảnh;
- nghiệm thu từng action bằng pass/fail criteria;
- xác định owner và thời điểm review;
- đọc báo cáo mà không cần tham gia incident.

## 42. Ghi nhớ

**Postmortem có giá trị khi biến evidence thành hiểu biết và hiểu biết thành thay đổi có thể nghiệm thu.** Mô tả impact, timeline và narrative bằng nguồn cùng confidence; tách fact, inference, hypothesis và unknown; giải thích causal mechanism và các điều kiện hệ thống thay vì quy lỗi cho cá nhân. Đánh giá quyết định theo thông tin có tại thời điểm đó. Mỗi finding cần evidence, operational consequence và risk; mỗi corrective action cần control cụ thể, owner, priority, deadline, acceptance criteria, verification method và evidence. Nghiệm thu khi test đạt và reviewer xác nhận, sau đó đo effectiveness và residual risk theo thời gian. **Đừng đóng action chỉ vì đã viết báo cáo, merge code hoặc tổ chức training; hãy chứng minh responder có thể làm việc an toàn hơn và control mới thực sự hoạt động.**
