# Tổ chức buổi đánh giá có điểm chưa đạt và quyết định có điều kiện

Operational Readiness Review (ORR) không chỉ là cuộc họp đọc checklist. Đây là buổi đánh giá có cấu trúc, trong đó các nhóm đưa ra bằng chứng về khả năng vận hành service, làm rõ những điểm chưa đạt, đánh giá rủi ro còn lại và đưa ra quyết định go-live theo đúng thẩm quyền. Khi vẫn còn finding mở, ORR phải giúp người quyết định hiểu chính xác điều gì chưa đạt, hậu quả có thể xảy ra, biện pháp kiểm soát hiện có và điều kiện nào cho phép triển khai có giới hạn.

Một buổi ORR có chất lượng bắt đầu trước giờ họp: phạm vi được chốt, evidence pack được chuẩn bị, owner xác nhận dữ liệu, reviewer đọc trước và decision authority được chỉ định. Trong cuộc họp, facilitator dẫn dắt theo capability và risk, yêu cầu làm rõ evidence, phân biệt fact với assumption, xử lý bất đồng và ghi lại quyết định. Sau cuộc họp, action phải có owner, deadline, acceptance criteria, verification và cơ chế escalation; conditional go phải có guardrail, stop trigger, phạm vi rollout và ngày hết hiệu lực.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, ORR hỗ trợ quyết định đưa dịch vụ vào production và bàn giao cho operations. Service owner chịu trách nhiệm về readiness tổng thể; các technical owner cung cấp evidence; operations/SRE xác nhận khả năng trực và phục hồi; security/data/business owner đánh giá phần thuộc chuyên môn; decision authority quyết định trong risk tolerance đã được tổ chức phê duyệt. Cuộc họp không thể biến một capability chưa được kiểm chứng thành đạt chỉ bằng đồng thuận.

## 1. Kết quả cần đạt sau buổi ORR

Cuối buổi đánh giá, nhóm cần có các kết quả cụ thể:

- Phạm vi service, release, environment, region, tenant và capability được xác nhận.
- Các readiness criteria được đánh giá bằng evidence hiện có.
- Finding được xác minh, phân loại và gắn với yêu cầu/control bị ảnh hưởng.
- Residual risk, uncertainty, assumption và exception được nêu rõ.
- Các action cần hoàn thành trước go-live và sau go-live được tách riêng.
- Conditional-go guardrail, rollout scope, stop trigger và người có quyền dừng được xác định nếu áp dụng.
- Decision authority đưa ra GO, CONDITIONAL GO, NO-GO hoặc DEFER/HOLD theo policy.
- Decision rationale, evidence reference, dissent và điều kiện kèm theo được ghi.
- Owner, deadline, verification method và checkpoint được giao.
- Handover và communication sau quyết định có người chịu trách nhiệm.

Không đặt mục tiêu “đóng hết ticket trong buổi họp”. Mục tiêu là có một quyết định trung thực, có thể giải thích và có thể kiểm tra lại.

## 2. Phân biệt ORR với status meeting và approval meeting

| Loại cuộc họp | Câu hỏi chính | Đầu ra |
|---|---|---|
| Status meeting | Công việc đang ở đâu, có trễ không? | Tiến độ và blocker |
| Design review | Thiết kế có đáp ứng yêu cầu không? | Nhận xét và quyết định thiết kế |
| Test review | Kết quả kiểm thử có đạt tiêu chí không? | Test outcome và defect |
| Change approval | Thay đổi có được phép thực hiện trong cửa sổ không? | Change authorization |
| ORR | Service có thể được vận hành an toàn và có đủ bằng chứng để go-live không? | Readiness recommendation, risk decision và go/no-go |
| Handover review | Bên nhận có thể vận hành và chịu trách nhiệm không? | Acceptance và ownership transfer |

Một change được phê duyệt không tự động chứng minh service ready. Test suite pass cũng không chứng minh on-call, vendor escalation, restore và incident response đã sẵn sàng. ORR kết nối các góc nhìn đó để đánh giá toàn bộ capability vận hành.

## 3. Xác định phạm vi và điều kiện đánh giá

Trước khi mời họp, ghi rõ:

- Service name và service ID.
- Release/version hoặc artifact digest.
- Environment, region, cluster và tenant.
- Capability/business journey được đưa vào production.
- Upstream/downstream dependency.
- Deployment/cutover strategy.
- Thời điểm dự kiến go-live và maintenance window.
- Service tier/criticality và business impact.
- Tiêu chí readiness áp dụng.
- Các phần ngoài phạm vi và lý do.

### Tránh scope mơ hồ

“ORR cho platform” có thể bao gồm nhiều service và owner khác nhau. Chia phạm vi theo service/capability và chỉ tổ chức một review chung khi dependency, evidence và decision authority thực sự liên kết.

Nếu rollout theo phase, ghi rõ ORR đang đánh giá phase nào. Một quyết định conditional go cho internal tenant không tự động cho phép triển khai toàn bộ customer base hoặc region khác.

## 4. Chỉ định vai trò trong buổi đánh giá

Một ORR hiệu quả cần người chuẩn bị, người đánh giá, người điều phối và người có quyền quyết định. Các vai trò có thể kiêm nhiệm ở service nhỏ, nhưng trách nhiệm phải rõ.

| Vai trò | Trách nhiệm trước buổi họp | Trách nhiệm trong buổi họp |
|---|---|---|
| ORR Chair | Xác nhận scope, agenda và authority | Điều phối đánh giá và bảo đảm quyết định theo tiêu chí |
| Facilitator | Chuẩn bị câu hỏi và luồng review | Giữ thảo luận đúng chủ đề, làm rõ finding |
| Service Owner | Tổng hợp readiness và risk | Trình bày trạng thái, đề xuất và chịu trách nhiệm follow-up |
| Technical Lead | Chuẩn bị architecture/test/deployment evidence | Giải thích hành vi kỹ thuật và phương án xử lý |
| SRE/Operations Lead | Chuẩn bị SLI/SLO, monitoring, runbook, on-call và recovery evidence | Xác nhận khả năng vận hành, response và handover |
| Security/IAM | Chuẩn bị access, threat/control và security evidence | Đánh giá security risk và yêu cầu bắt buộc |
| Data/Database Owner | Chuẩn bị backup, restore, migration và integrity evidence | Xác nhận data correctness và recovery |
| Business Owner/SME | Xác định critical journey và business acceptance | Đánh giá tác động và chấp nhận thay đổi nghiệp vụ |
| Vendor Coordinator | Chuẩn bị entitlement, support contact và dependency evidence | Xác nhận support path và external obligation |
| Independent Reviewer | Đọc trước evidence và ghi câu hỏi | Challenge assumptions và kiểm tra tính đầy đủ |
| Scribe | Chuẩn bị decision/action log | Ghi finding, decision, rationale, owner và deadline |
| Decision Authority | Đọc risk summary và policy threshold | Đưa ra quyết định trong phạm vi thẩm quyền |

Người thực hiện remediation không nên là người duy nhất xác minh action quan trọng. Với risk cao, tách reviewer/verification owner khỏi người triển khai.

### Decision authority phải được xác định trước

Service owner có thể đưa ra recommendation nhưng không mặc nhiên có quyền chấp nhận mọi residual risk. Security, privacy, data, legal hoặc executive authority có thể phải phê duyệt theo loại và mức độ rủi ro. Nếu người có quyền không tham gia hoặc không chỉ định delegate hợp lệ, không tự coi facilitator là decision maker.

## 5. Chuẩn bị evidence pack

Evidence pack là bộ tài liệu và liên kết giúp reviewer hiểu service và kiểm tra kết luận mà không phải hỏi lại mọi thông tin cơ bản.

### Thành phần khuyến nghị

| Nhóm | Evidence điển hình |
|---|---|
| Service ownership | Service profile, owner, support hours, escalation |
| Architecture/dependency | Architecture diagram, data flow, dependency inventory |
| Quality objectives | SLI/SLO, error budget, service tier, RTO/RPO |
| Capacity/performance | Load test, traffic forecast, headroom, quota |
| Deployment/release | Release plan, artifact/version, change record |
| Data | Data classification, migration/reconciliation, backup/restore |
| Security/access | Threat/control review, IAM evidence, secret/certificate handling |
| Observability | Dashboard, metric, log/trace, alert test và routing |
| Incident readiness | On-call schedule, incident roles, exercise, communication |
| Runbook | Operational, troubleshooting, failover, rollback procedures |
| Vendor/integration | Support entitlement, contact, SLA/contract dependency |
| E2E validation | Startup/shutdown/restart/network failure test và business flow |
| Risk/actions | Finding register, residual risk, exception, remediation plan |
| Handover | Receiving owner, training, access và open action acceptance |

### Evidence index

Mỗi artifact nên có:
- Evidence ID.
- Tên và mô tả.
- Nhóm readiness/control liên quan.
- Service/version/environment/region.
- Timestamp và timezone.
- Owner/source.
- Link có phân quyền.
- Trạng thái: current, superseded, draft hoặc pending.
- Giới hạn/assumption nếu có.

Không đưa secret, token, private key, raw customer payload hoặc dữ liệu nhạy cảm không cần thiết vào pack. Dùng link đến kho được kiểm soát và xác nhận reviewer có quyền truy cập.

## 6. Yêu cầu pre-read và thời hạn chuẩn bị

Gửi evidence pack trước buổi họp đủ sớm để reviewer có thể kiểm tra. Thời gian cụ thể tùy độ phức tạp, nhưng không nên gửi tài liệu quan trọng ngay trước giờ họp rồi yêu cầu quyết định.

### Pre-read cần trả lời

- Service làm gì và ai sở hữu?
- Phạm vi release nào được đánh giá?
- Critical journey nào phải hoạt động?
- SLI/SLO và service tier là gì?
- Các dependency và failure mode chính?
- Evidence nào chứng minh capability?
- Finding/risk còn mở là gì?
- Có exception hoặc assumption nào?
- Quyết định cần đưa ra là gì?
- Có điều kiện nào bắt buộc trước go-live?

### Cách xử lý thiếu pre-read

Nếu evidence critical chưa được cung cấp:
- Ghi rõ thiếu artifact và owner.
- Xác định có thể đánh giá phần còn lại độc lập không.
- Đưa nội dung thiếu vào DEFER/HOLD nếu nó ảnh hưởng quyết định.
- Không dùng lời trình bày miệng thay thế bằng chứng cần thiết.
- Có thể tổ chức phiên bổ sung khi evidence đã sẵn sàng.

Không kéo dài cuộc họp để bù cho việc chuẩn bị thiếu nếu điều đó khiến reviewer không đủ thời gian kiểm tra.

## 7. Thiết kế agenda có thời lượng và đầu ra

Agenda cần dành thời gian cho evidence, finding và decision. Ví dụ buổi ORR 90 phút:

| Thời lượng | Nội dung | Người dẫn | Đầu ra |
|---|---|---|---|
| 0–5 phút | Mục tiêu, scope, decision authority và quy tắc | Chair | Scope/authority được xác nhận |
| 5–15 phút | Service profile, architecture và critical journey | Service Owner/Technical Lead | Context chung |
| 15–30 phút | SLI/SLO, capacity, monitoring và alert | SRE/Operations | Quality/observability assessment |
| 30–45 phút | Security, data, backup/restore và dependency | Security/Data/Platform | Control/recovery assessment |
| 45–60 phút | Incident readiness, on-call, runbook và handover | Operations/Support | Operational capability assessment |
| 60–75 phút | Finding, residual risk, exception và action | Facilitator/Owners | Risk/action disposition |
| 75–85 phút | Recommendation và điều kiện go-live | Service Owner/Chair | Decision proposal |
| 85–90 phút | Decision, owner, deadline và next checkpoint | Decision Authority/Scribe | Decision log hoàn chỉnh |

Với service critical hoặc nhiều dependency, cần phiên dài hơn hoặc chia thành domain review trước. Không ép mọi chủ đề vào 90 phút nếu evidence chưa được xem xét đầy đủ.

## 8. Quy tắc điều phối và cách đặt câu hỏi

Facilitator giữ cuộc họp dựa trên evidence và tiêu chí. Câu hỏi nên cụ thể:

- Yêu cầu nào đang được chứng minh?
- Evidence nào thể hiện kết quả?
- Evidence thuộc version/environment nào?
- Có đủ đại diện cho workload production không?
- Ai xác nhận kết quả?
- Nếu điều kiện thất bại, operator làm gì?
- Tác động tới user/business là gì?
- Có workaround nào đã được kiểm chứng?
- Điều gì chưa biết?
- Ai có quyền chấp nhận residual risk?
- Tiêu chí nào cho phép tiếp tục hoặc buộc dừng?

### Phân biệt fact, assumption và opinion

- **Fact:** có evidence hỗ trợ.
- **Assumption:** đang giả định đúng nhưng chưa xác minh.
- **Opinion:** nhận định hoặc kinh nghiệm cá nhân.
- **Decision:** kết luận của người có thẩm quyền theo tiêu chí.

Một chuyên gia nói “chúng tôi chưa từng gặp lỗi này” không chứng minh failure mode không xảy ra. Một dashboard xanh trong 10 phút không chứng minh SLO dài hạn đạt. Facilitator cần yêu cầu evidence hoặc ghi rõ uncertainty.

### Xử lý bất đồng

Khi các nhóm không thống nhất:
1. Nêu rõ câu hỏi và tiêu chí đang tranh luận.
2. Đưa evidence liên quan lên cùng một phạm vi/version/time window.
3. Phân biệt fact và interpretation.
4. Xác định cần thêm test, reviewer hay authority nào.
5. Ghi dissent nếu vẫn còn khác biệt.
6. Hold quyết định nếu thiếu bằng chứng hoặc quyền phê duyệt.

Không dùng biểu quyết để thay thế policy hoặc risk authority.

## 9. Đánh giá theo capability thay vì chỉ theo tài liệu

Tài liệu có thể đầy đủ nhưng capability chưa hoạt động. Với mỗi capability quan trọng, ORR cần kiểm tra evidence thực thi.

| Capability | Câu hỏi đánh giá | Evidence mạnh |
|---|---|---|
| Ownership | Có người chịu trách nhiệm và backup? | Service catalog, accepted RACI, on-call roster |
| Monitoring | Phát hiện được symptom và impact? | Alert test, dashboard, synthetic result |
| Incident response | Có thể nhận, chỉ huy và xử lý incident? | Tabletop/game day, paging delivery, incident record |
| Recovery | Có thể restore/failover trong mục tiêu? | Restore drill, RTO/RPO measurement |
| Capacity | Chịu được traffic và failure mode? | Load test, headroom, quota validation |
| Security | Access và control có đúng? | IAM audit, negative test, security review |
| Data integrity | Dữ liệu đúng sau migration/retry? | Reconciliation, invariant test, audit |
| Release/rollback | Có thể triển khai và dừng an toàn? | Rehearsal, rollback evidence, decision gate |
| Support/vendor | Có thể escalation khi cần? | Contact verification, entitlement, case exercise |
| Handover | Operations có thể tự vận hành? | Walkthrough, access test, receiving acceptance |

Với capability critical, chỉ có policy hoặc runbook chưa đủ; cần test, exercise, audit hoặc evidence tương đương phù hợp.

## 10. Phân loại finding trong buổi đánh giá

Dùng taxonomy nhất quán để mọi người hiểu tình trạng.

| Loại | Ý nghĩa | Cách ghi |
|---|---|---|
| Finding/observation | Điều phát hiện từ evidence hoặc review | Expected, observed, source |
| Gap/nonconformity | Tiêu chí chưa đạt | Requirement/control và mức lệch |
| Issue/defect | Vấn đề đang tồn tại hoặc đã xảy ra | Symptom, impact và status |
| Risk | Hậu quả tiềm tàng nếu điều kiện xảy ra | Cause–event–impact |
| Residual risk | Rủi ro còn lại sau control | Control, remaining exposure |
| Assumption | Điều chưa được chứng minh | Owner, cách xác minh |
| Exception/waiver | Sai lệch được yêu cầu phê duyệt | Scope, reason, expiry, approver |
| Blocker/dependency | Điều kiện đang ngăn readiness hoặc verification | Dependency owner và deadline |
| Accepted risk | Residual risk được chấp nhận hợp lệ | Approval, guardrail, expiry |

Một finding có thể dẫn đến nhiều action và risk. Không gộp các gap khác nguyên nhân thành một ticket chung không có acceptance criteria.

### Cấu trúc finding

- ID và title.
- Requirement/control.
- Expected state.
- Observed state.
- Evidence reference.
- Service/version/environment/scope.
- Impact và risk statement.
- Severity/priority và rationale.
- Owner.
- Action, deadline và dependency.
- Acceptance criteria.
- Verification owner.
- Status và related risk/exception.

## 11. Đánh giá severity và readiness impact

Severity cần dựa trên hậu quả, không dựa vào độ dễ sửa hoặc áp lực lịch phát hành.

Đánh giá:
- Availability và business continuity.
- Data integrity, loss và duplicate side effect.
- Security/privacy và privileged access.
- RTO/RPO và recovery capability.
- Blast radius theo tenant/region/service.
- Detectability và response delay.
- Workaround đã được xác minh.
- Dependency concentration.
- Uncertainty và evidence quality.
- Thời gian phơi nhiễm sau go-live.

### Severity tham khảo

| Mức | Diễn giải | Ví dụ |
|---|---|---|
| Critical | Có thể gây compromise, mất dữ liệu nghiêm trọng, outage diện rộng hoặc không thể phục hồi | Không có cách restore dữ liệu quan trọng; credential production bị lộ |
| High | Ảnh hưởng capability trọng yếu, kéo dài incident hoặc vượt mục tiêu phục hồi | Không có paging fallback; rollback critical chưa được kiểm chứng |
| Medium | Phạm vi hạn chế, có workaround an toàn đã xác minh | Một dashboard thiếu dimension nhưng có query thay thế |
| Low | Tác động nhỏ, không làm sai thao tác trọng yếu | Nhãn tài liệu không nhất quán |

Dùng risk taxonomy chính thức nếu tổ chức đã có. Không hạ severity để đạt kết quả GO.

## 12. Đánh giá mức sẵn sàng theo bốn trạng thái

Một trạng thái đơn giản có thể giúp review nhất quán:

- **PASS:** tiêu chí đạt và evidence đủ.
- **PARTIAL:** một phần đạt, còn gap cụ thể.
- **FAIL:** tiêu chí không đạt hoặc có rủi ro vượt tolerance.
- **NOT VERIFIED:** chưa có evidence đủ để kết luận.

Không đồng nhất NOT VERIFIED với PASS. Một capability chưa được thử có thể là risk đáng kể, đặc biệt với backup/restore, incident paging, rollback, data integrity và security.

Có thể bổ sung trạng thái NOT APPLICABLE nhưng phải có rationale và người chấp thuận; không dùng N/A để bỏ qua capability khó kiểm chứng.

## 13. Xử lý finding ngay trong cuộc họp

Không phải finding nào cũng cần giải quyết tại chỗ. Mục tiêu là phân loại và quyết định bước tiếp theo.

### Triage tại ORR

1. Xác nhận finding có evidence và đúng scope.
2. Liên kết requirement/control.
3. Phân loại gap, issue, risk, assumption hay blocker.
4. Đánh giá severity và readiness impact.
5. Xác định có thể khắc phục trước gate không.
6. Nếu không, xác định treatment hoặc risk acceptance.
7. Giao owner và verification owner.
8. Đặt deadline và checkpoint.
9. Ghi trạng thái decision: open, hold, accepted, deferred hoặc closed sau verify.

### Khi cần điều tra thêm

Ghi câu hỏi chưa giải đáp, evidence cần thu, owner điều tra và thời hạn. Nếu câu hỏi ảnh hưởng capability critical, kết luận phải là NOT VERIFIED hoặc HOLD cho đến khi có evidence. Không để câu “sẽ kiểm tra sau” trở thành điều kiện go-live không có deadline.

## 14. Phân biệt remediation, mitigation và risk acceptance

| Phương án | Ý nghĩa | Ví dụ |
|---|---|---|
| Remediation | Loại bỏ gap hoặc nguyên nhân | Sửa alert routing và test paging |
| Mitigation | Giảm likelihood/impact trong khi gap còn | Giới hạn rollout cohort và tăng on-call coverage |
| Compensating control | Control thay thế được xác minh | Manual reconciliation mỗi 30 phút với owner và threshold |
| Risk acceptance | Người có thẩm quyền chấp nhận residual risk | Chấp nhận thiếu dashboard phụ trong thời hạn |
| Defer/hold | Chưa quyết định hoặc chưa triển khai | Chờ restore drill trước khi mở gate |

Một workaround chỉ là compensating control khi có evidence rằng nó thực sự giảm risk, có owner, cadence, limit và expiry. Risk acceptance không thay thế nghĩa vụ pháp lý hoặc security requirement bắt buộc.

## 15. Điều kiện để đưa ra CONDITIONAL GO

Conditional go chỉ phù hợp khi capability trọng yếu đã đạt, residual risk còn lại nằm trong tolerance và các điều kiện triển khai có thể kiểm soát được. Nó không phải cách đổi tên NO-GO để giữ lịch phát hành.

### Điều kiện tối thiểu

- Không có Critical risk chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Không có mandatory security/privacy/legal control bị bỏ qua.
- Critical journey đã được kiểm chứng.
- Incident ownership, paging và escalation hoạt động.
- Monitoring/SLI đủ để phát hiện stop condition.
- Backup/restore hoặc recovery đáp ứng yêu cầu service tier.
- Data integrity và rollback boundary được hiểu rõ.
- Workaround/compensating control đã được thử và có owner.
- Rollout có thể giới hạn hoặc dừng an toàn.
- Decision authority chấp thuận rõ phạm vi, điều kiện và thời hạn.

Nếu thiếu một capability bắt buộc hoặc không thể giới hạn blast radius, conditional go không phù hợp.

### Nội dung conditional go

Một quyết định conditional go phải nêu:

1. Service, version, environment và scope được phép.
2. Tenant/region/feature/traffic cohort được phép.
3. Feature hoặc workflow bị tắt/giới hạn.
4. Residual risk và finding liên quan.
5. Guardrail metric và threshold.
6. Monitoring window và sample requirement.
7. Primary/secondary on-call và decision authority.
8. Stop/rollback trigger.
9. Action, owner, deadline và acceptance criteria.
10. Review/expiry date.
11. Điều kiện mở rộng scope.
12. Điều kiện tự động hết hiệu lực hoặc quay về HOLD.

Không ghi “go có điều kiện, theo dõi thêm” mà thiếu các trường này.

## 16. Khi nào phải NO-GO hoặc DEFER/HOLD

### NO-GO

Áp dụng khi có evidence cho thấy điều kiện không an toàn hoặc risk vượt tolerance, ví dụ:
- Data migration/reconciliation sai.
- Credential hoặc access có dấu hiệu compromise chưa containment.
- Critical dependency không có fallback và không đáp ứng availability need.
- Incident paging không hoạt động.
- Restore capability bắt buộc không đạt.
- Rollback không an toàn sau khi đã có write.
- Capacity không đủ và không thể giới hạn traffic.
- Security/privacy control bắt buộc chưa đạt.

### DEFER/HOLD

Áp dụng khi chưa đủ cơ sở để kết luận:
- Evidence critical chưa được cung cấp.
- Owner/decision authority không có mặt.
- Test result không thuộc đúng version/environment.
- Scope hoặc dependency chưa rõ.
- Reviewer không truy cập được artifact.
- Assumption quan trọng chưa được xác minh.

NO-GO nói rằng trạng thái hiện tại không đạt. DEFER/HOLD nói rằng chưa có đủ thông tin hoặc quyền để ra quyết định. Cả hai đều ngăn go-live cho đến khi điều kiện được giải quyết.

## 17. Xây dựng guardrail và stop trigger

Guardrail biến điều kiện conditional go thành tín hiệu có thể theo dõi.

Mỗi guardrail cần:
- Metric/SLI hoặc business signal.
- Query/source và owner.
- Threshold hoặc burn-rate.
- Evaluation window và sample size.
- Baseline.
- Alert route và severity.
- Hành động khi vi phạm.
- Người có quyền stop rollout.
- Điều kiện resume.
- Evidence và review cadence.

Ví dụ:
- Payment success rate không thấp hơn ngưỡng được phê duyệt trong hai cửa sổ liên tiếp.
- p95 latency không vượt giới hạn trong workload đại diện.
- Queue oldest age không tăng liên tục vượt threshold.
- Không có duplicate transaction hoặc reconciliation mismatch.
- Paging test và on-call acknowledgment đạt.
- Không có security alert thuộc mức bắt buộc phải hold.

Threshold phải theo SLO, business requirement và baseline. Không sao chép con số ví dụ vào production mà không đánh giá traffic và service tier.

### Stop trigger phải có hành động

Nếu guardrail vi phạm:
1. Dừng tăng traffic/rollout.
2. Gọi người có quyền dừng.
3. Giữ hoặc giảm scope theo plan.
4. Kích hoạt incident/rollback/contingency nếu cần.
5. Ghi evidence và thông báo.
6. Chỉ resume sau khi criteria được xác minh và authority chấp thuận.

## 18. Decision log và biên bản ORR

Biên bản phải cho người không dự họp hiểu vì sao quyết định được đưa ra.

### Trường thông tin

- Meeting ID, ngày giờ và timezone.
- Chair, facilitator, scribe và participants.
- Service/release/scope.
- Evidence pack version.
- Readiness criteria và trạng thái.
- Finding/risk/exception được thảo luận.
- Ý kiến/dissent quan trọng.
- Recommendation của Service Owner và reviewer.
- Decision: GO, CONDITIONAL GO, NO-GO hoặc DEFER/HOLD.
- Decision authority và rationale.
- Guardrail/condition/expiry.
- Action owner, deadline, acceptance criteria.
- Next checkpoint và communication.
- Evidence link và approval record.

### Ghi dissent

Nếu reviewer phản đối vì một control chưa được kiểm chứng, ghi ý kiến, evidence và phản hồi. Không xóa dissent chỉ vì cuối cùng decision authority chọn một phương án khác. Điều này giúp audit và review sau incident hiểu rõ quyết định.

### Mẫu decision record

~~~yaml
orr_decision:
  id: ORR-ORDER-2026-004
  service: order-service
  release: "2026.12.1"
  scope:
    environment: production
    rollout: internal-and-5-percent-tenant-cohort
  meeting_at: "2026-12-01T10:00:00+07:00"
  recommendation: conditional-go
  decision: conditional-go
  authority: production-readiness-board
  rationale: "Critical capabilities pass; one medium observability gap is controlled by a verified manual check."
  open_findings:
    - id: ORR-F-017
      severity: medium
      owner: sre-owner
      due_date: "2026-12-08"
  guardrails:
    - metric: order_success_rate
      threshold: "meets approved SLO"
      owner: primary-oncall
    - metric: reconciliation_mismatch
      threshold: "0 unexplained mismatch"
      owner: data-oncall
  stop_triggers:
    - "Any unexplained duplicate or missing order"
    - "Critical paging failure"
    - "Approved SLI guardrail breached"
  expiry_at: "2026-12-08T18:00:00+07:00"
  next_review: "2026-12-05T10:00:00+07:00"
  evidence:
    - "evidence://orr/order-service/2026-12-01"
~~~

Đây là cấu trúc minh họa. Các threshold, authority, ID và link phải lấy từ hệ thống thật. Không đưa secret hoặc thông tin cá nhân vào decision record.

## 19. Action register sau ORR

Mỗi finding cần action có thể hoàn thành và xác minh.

| Trường | Yêu cầu |
|---|---|
| Action ID | Duy nhất và liên kết finding/risk |
| Description | Động từ + đối tượng + outcome |
| Accountable owner | Một người/vai trò chịu trách nhiệm |
| Contributors | Nhóm hỗ trợ |
| Due date | Ngày hoàn tất |
| Milestones | Mốc trung gian và dependency |
| Acceptance criteria | Điều kiện pass đo được |
| Verification owner | Người kiểm tra kết quả |
| Evidence required | Test, log, approval hoặc report |
| Risk treatment | Remediate, mitigate, accept |
| Status | Planned, in progress, blocked, ready for verification, verified |
| Escalation | Người nhận khi trễ hoặc không đạt |
| Expiry/review | Nếu có risk acceptance/exception |

### Định nghĩa hoàn tất

- Ticket implementation Done không đồng nghĩa action Verified.
- Tài liệu đã sửa không đồng nghĩa operator dùng được.
- Alert đã cấu hình không đồng nghĩa paging delivery đạt.
- Backup job thành công không đồng nghĩa restore đạt.
- Service healthy không đồng nghĩa business reconciliation đúng.

Action chỉ đóng khi acceptance criteria đạt và evidence được review.

## 20. Điều phối follow-up và escalation

Sau ORR, Service Owner duy trì action register và báo cáo trạng thái theo cadence.

Escalate khi:
- Owner không nhận trách nhiệm.
- Critical/High action trễ.
- Guardrail không có người theo dõi.
- Risk acceptance sắp hết hạn.
- Workaround mất hiệu lực.
- Evidence retest không đạt.
- Scope hoặc dependency thay đổi.
- Incident thực tế làm thay đổi risk.
- Điều kiện conditional go bị vi phạm.

### Checkpoint

Một conditional go có thể cần:
- Checkpoint trước khi mở cohort tiếp theo.
- Review sau một observation window.
- Review khi đủ sample business transaction.
- Review khi action hoàn tất.
- Review trước expiry.
- Final acceptance khi chuyển sang steady-state operations.

Không mở rộng scope tự động theo thời gian nếu điều kiện guardrail chưa được xác nhận.

## 21. Tình huống thực hành: ORR cho Order Service có finding mở

Một Order Service chuẩn bị go-live cho một nhóm tenant đầu tiên. Service có API, background worker, database và integration với payment provider. Hầu hết readiness criteria đạt nhưng buổi pre-ORR phát hiện ba vấn đề:

1. Dashboard chưa có metric oldest-message-age cho một queue ít traffic.
2. Restore drill đạt data integrity nhưng thời gian phục hồi vượt mục tiêu RTO đã phê duyệt.
3. Secondary on-call chưa nhận paging khi primary không acknowledge trong exercise.

### Evidence được cung cấp

- Load test và smoke test đạt ở version dự kiến.
- Synthetic order transaction thành công.
- Payment provider test và vendor support contact đã xác minh.
- Backup được tạo và restore thành công; measured recovery time vượt RTO.
- Pager exercise log cho thấy secondary không nhận event.
- Queue dashboard thiếu oldest-message-age; broker metric có sẵn nhưng chưa được alert.
- Business owner yêu cầu go-live trong tuần này.

### Cách ORR xử lý

**Finding 1 – Observability gap**

Facilitator xác nhận queue này có thể tích tụ công việc và không có tín hiệu tuổi message. Nhóm kiểm tra broker metric và xác nhận có thể bổ sung alert nhanh. Có thể cân nhắc conditional go nếu:
- Manual query đã được kiểm chứng.
- Có operator cụ thể kiểm tra theo cadence.
- Backlog/age threshold và stop trigger rõ.
- Action thêm metric/alert có owner, deadline và retest.
- Phạm vi rollout giới hạn.

**Finding 2 – RTO không đạt**

Restore thành công nhưng vượt mục tiêu đã phê duyệt. Đây là gap về recovery capability, không phải chỉ là thiếu tài liệu. Nhóm phải xác định service tier có bắt buộc RTO đó không, nguyên nhân chậm, workaround có đạt business continuity không và ai có quyền thay đổi risk. Nếu RTO là mandatory gate hoặc không có phương án continuity đủ an toàn, conditional go không được dùng để bỏ qua. Cần hold/no-go hoặc một quyết định risk có thẩm quyền theo policy.

**Finding 3 – Secondary paging thất bại**

Incident response có thể bị chậm nếu primary unavailable. Trước go-live, cần sửa escalation policy và chạy lại exercise. Nếu đây là control critical, không được xem là accepted chỉ vì primary đang có mặt trong giờ làm việc.

### Kết quả quyết định mẫu

ORR có thể kết luận DEFER/HOLD cho đến khi RTO gap và secondary paging được xử lý theo policy. Sau khi retest:
- Secondary nhận paging đúng.
- Restore capability đạt RTO hoặc có quyết định thay đổi/exception hợp lệ.
- Queue metric có workaround và alert/monitoring theo điều kiện.
- Service Owner trình lại evidence.
- Decision authority đánh giá lại conditional go với cohort nhỏ, expiry và stop trigger.

Lịch phát hành không thay thế readiness criteria. Nếu không đủ evidence hoặc authority, quyết định đúng là chưa cho phép go-live.

## 22. Ví dụ quyết định có điều kiện cho một gap không critical

Một service nội bộ có dashboard thiếu phân tách latency theo một tenant phụ. SLI cấp service, alert và synthetic transaction vẫn hoạt động; query log có thể xác định tenant khi điều tra. Gap không ảnh hưởng security, data integrity hoặc critical journey.

Một conditional go có thể được cân nhắc nếu policy cho phép:
- Chỉ mở cho internal users và cohort nhỏ.
- SRE trực theo dõi SLI cấp service.
- Query thay thế được walkthrough và có quyền truy cập.
- Stop nếu error/latency vượt guardrail hoặc không xác định được impact.
- Action bổ sung dashboard có owner, deadline và acceptance criteria.
- Review trong thời hạn ngắn, không tự động mở rộng scope.

Nếu query thay thế chưa được thử hoặc không có operator chịu trách nhiệm, điều kiện kiểm soát chưa tồn tại và conditional go không có cơ sở.

## 23. Mẫu agenda, evidence tracker và action register

### Agenda mẫu

~~~text
ORR: [Service / Release]
Date/time/timezone:
Chair:
Decision authority:
Scribe:
Scope:
Decision required:

1. Scope, service profile and critical journey
2. Architecture and dependency
3. SLI/SLO, capacity and observability
4. Security, data and recovery
5. Incident readiness, on-call and runbooks
6. Findings, residual risks and exceptions
7. Recommendation and conditional controls
8. Decision, actions and next checkpoint
~~~

### Evidence tracker

| Evidence ID | Capability | Owner | Version/environment | Status | Reviewer note |
|---|---|---|---|---|---|
| EV-OWN-01 | Ownership | Service Owner | Production scope | Current | Backup owner confirmed |
| EV-SLO-02 | SLI/SLO | SRE | Release candidate | Current | Threshold reviewed |
| EV-REC-03 | Restore | Data Owner | Staging drill | Gap | RTO exceeded |
| EV-INC-04 | Paging | Operations | Exercise | Failed | Secondary delivery absent |
| EV-OBS-05 | Queue alert | SRE | Production config | Pending | Age signal not routed |

### Action register

| Action | Finding | Owner | Due | Acceptance criteria | Verification |
|---|---|---|---|---|---|
| Add queue age alert | ORR-F-017 | SRE Owner | 08 Dec | Alert fires and routes to on-call | Synthetic backlog test |
| Fix secondary paging | ORR-F-018 | On-call Owner | Before go-live | Secondary receives page after timeout | Repeat primary-unavailable exercise |
| Restore within approved RTO | ORR-F-019 | Data Owner | Before gate | Measured restore meets RTO and integrity checks | Independent restore drill |

Ngày và ID trong bảng chỉ là ví dụ. Mọi action cần deadline thực tế, owner có thẩm quyền và evidence được liên kết.

## 24. Những lỗi điều phối ORR thường gặp

- **Chỉ đọc checklist:** không xem evidence và hành vi thực tế.
- **Gửi pre-read quá muộn:** reviewer không có thời gian xác minh.
- **Không chốt scope:** thảo luận lan sang service hoặc release khác.
- **Không có decision authority:** cuộc họp kết thúc mà không có quyết định hợp lệ.
- **Để owner tự chấm PASS:** thiếu independent challenge.
- **Đánh đồng NOT VERIFIED với PASS:** biến thiếu bằng chứng thành readiness.
- **Hạ severity vì lịch phát hành:** che giấu risk.
- **Chấp nhận mọi finding bằng workaround:** không kiểm tra hiệu lực và owner.
- **Conditional go không giới hạn scope:** risk lan ra ngoài phạm vi đã đánh giá.
- **Không có expiry:** điều kiện tạm thời tồn tại vô thời hạn.
- **Không có stop trigger:** không biết khi nào phải dừng rollout.
- **Không ghi dissent:** mất bối cảnh cho quyết định sau này.
- **Đóng action khi code merge:** chưa có verification.
- **Không theo dõi sau họp:** điều kiện go-live không được thực thi.
- **Dùng đồng thuận thay authority:** không tuân thủ governance.

## 25. Bằng chứng cần có trong Operational Readiness Review

Chính buổi ORR cũng phải tạo ra evidence về cách đánh giá và quyết định.

| Nhóm evidence | Nội dung | Câu hỏi kiểm tra |
|---|---|---|
| Scope/agenda | Service, release, environment, capability và agenda | Review có đúng phạm vi không? |
| Attendance/authority | Vai trò, delegate và decision rights | Người tham gia có đủ chuyên môn và quyền không? |
| Pre-read/evidence index | Artifact, owner, version, source và access | Reviewer có thể kiểm tra trước và trong họp không? |
| Readiness assessment | PASS/PARTIAL/FAIL/NOT VERIFIED theo capability | Kết luận có dựa trên evidence không? |
| Finding register | Expected/observed, impact, severity và source | Gap có được mô tả và phân loại đúng không? |
| Risk/exception | Inherent/residual risk, control, approval và expiry | Risk có nằm trong tolerance và được chấp nhận đúng thẩm quyền không? |
| Conditional-go controls | Scope, guardrail, stop trigger, owner và expiry | Điều kiện có thể đo và thực thi không? |
| Decision record | Recommendation, decision, rationale, authority và dissent | Có thể giải thích quyết định sau này không? |
| Action register | Owner, deadline, acceptance criteria và verification | Finding có đường xử lý cụ thể không? |
| Handover acceptance | Operations owner, access, runbook và open action | Bên nhận có thể vận hành không? |
| Follow-up | Checkpoint, status, retest và escalation | Điều kiện sau họp có được theo dõi không? |

### Câu hỏi trước khi kết thúc buổi ORR

- Scope, version và rollout phase có được xác nhận?
- Critical capability có evidence đủ và đúng environment?
- Finding đã phân biệt fact, assumption và unknown?
- Severity/risk rationale có dựa trên impact và uncertainty?
- Mandatory control nào còn FAIL hoặc NOT VERIFIED?
- Workaround/compensating control có được thử và có owner?
- Conditional go có scope, threshold, observation window và stop authority?
- Có risk nào cần security/data/legal/executive approval?
- Decision authority có đưa ra quyết định rõ và rationale?
- Action có owner, deadline, acceptance criteria và verifier?
- Handover/on-call/support đã xác nhận?
- Decision log, evidence và dissent đã được lưu?
- Next checkpoint và expiry đã được đặt?

## 26. Checklist tổ chức buổi ORR có finding mở

1. Mục tiêu, service scope, version, environment và rollout phase đã rõ chưa?
2. Decision authority và alternate đã được xác nhận trước buổi họp chưa?
3. Chair, facilitator, service owner, technical owner, operations, security, data, business và scribe đã có chưa?
4. Evidence pack được gửi pre-read và link có thể truy cập không?
5. Mỗi capability có readiness criteria và evidence owner không?
6. Agenda có thời gian cho risk, finding và decision không?
7. Facilitator có phân biệt fact, assumption, opinion và decision không?
8. Finding có expected/observed/evidence/scope/impact không?
9. Risk có severity, likelihood, uncertainty và rationale không?
10. Mandatory controls và capability critical đã đạt chưa?
11. NOT VERIFIED có được xử lý như một trạng thái chưa kết luận không?
12. Remediation, mitigation, compensating control và risk acceptance có được phân biệt không?
13. Conditional go có đủ điều kiện tối thiểu và đúng authority không?
14. Guardrail có metric, threshold, window, owner và action không?
15. Stop trigger và rollback/incident path có rõ không?
16. Scope, tenant, region, feature và thời hạn conditional go có giới hạn không?
17. Decision log có recommendation, decision, rationale, authority và dissent không?
18. Action có một accountable owner, due date, acceptance criteria và verifier không?
19. Handover và communication có owner?
20. Checkpoint, expiry, escalation và final acceptance đã được lên lịch chưa?

Tổ chức buổi đánh giá có điểm chưa đạt và quyết định có điều kiện giúp ORR đưa ra kết luận thực tế về khả năng vận hành thay vì chỉ xác nhận checklist. Khi scope và authority được chốt, evidence được review trước, finding được phân loại theo impact, conditional go có guardrail và expiry, còn action được theo dõi đến khi verification đạt, tổ chức có thể kiểm soát phạm vi triển khai và giải thích rõ vì sao quyết định go-live được đưa ra.

