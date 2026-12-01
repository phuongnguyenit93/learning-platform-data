# Phân biệt điều kiện bắt buộc chặn phát hành với cải tiến có thể theo dõi sau

Trong Operational Readiness Review (ORR), một danh sách có nhiều mục chưa hoàn tất không tự động có nghĩa là phải hoãn phát hành. Ngược lại, một checklist gần như toàn màu xanh cũng không chứng minh dịch vụ đã an toàn nếu còn một lỗ hổng nghiêm trọng, không có cách khôi phục dữ liệu hoặc không ai chịu trách nhiệm khi production gặp sự cố. Nhóm cần phân biệt rõ điều kiện bắt buộc phải đạt trước khi phát hành với những cải tiến có thể đưa vào backlog sau go-live.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quyết định phát hành phải dựa trên rủi ro vận hành và bằng chứng: quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook, bảo mật, backup/restore, continuity và ứng phó sự cố. Bài học này hướng dẫn cách định nghĩa release gate, đánh giá mức độ ảnh hưởng và khả năng kiểm soát, xác định blocker/no-go, phân loại cải tiến sau phát hành, xử lý conditional go và risk acceptance, phân quyền quyết định, rồi theo dõi cam kết sau go-live. Mục tiêu là bảo vệ những điều kiện thiết yếu cho vận hành an toàn, đồng thời tránh biến mọi việc cải tiến thành lý do trì hoãn phát hành.

## 1. Vì sao phải phân biệt blocker và improvement?

Mỗi phát hiện trong ORR cần có quyết định phù hợp với mức độ rủi ro. Nếu xem mọi thiếu sót như blocker, nhóm sẽ tạo ra backlog release gate quá lớn, trì hoãn giá trị mà không giảm được rủi ro tương ứng. Nếu xem mọi thiếu sót là việc có thể làm sau, nhóm có thể đưa vào production khi chưa kiểm soát được mất dữ liệu, sự cố bảo mật, outage kéo dài hoặc không có người ứng phó.

Hai nhóm có mục đích khác nhau:

- **Release blocker:** điều kiện chưa đạt khiến rủi ro còn lại vượt ngưỡng chấp nhận hoặc vi phạm yêu cầu bắt buộc. Phát hành phải dừng cho đến khi điều kiện được khắc phục hoặc có quyết định ngoại lệ hợp lệ theo policy.
- **Post-release improvement:** cải tiến có giá trị nhưng việc trì hoãn ngắn hạn không làm dịch vụ vượt risk tolerance, không vi phạm nghĩa vụ bắt buộc và không làm mất khả năng vận hành an toàn. Công việc vẫn cần owner, priority và deadline.

Phân loại không dựa trên việc task dễ hay khó, tốn bao nhiêu giờ hoặc ai yêu cầu. Nó dựa trên tác động nếu phát hành khi điều kiện chưa đạt, khả năng phát hiện/giảm thiểu, nghĩa vụ phải tuân thủ và thẩm quyền chấp nhận rủi ro.

### 1.1. Ba câu hỏi quyết định

Với mỗi finding, hỏi:

1. Nếu phát hành ngay, điều gì có thể xảy ra với người dùng, dữ liệu, bảo mật, nghĩa vụ kinh doanh và khả năng khôi phục?
2. Các kiểm soát hiện tại có đủ để ngăn, phát hiện và giới hạn tác động trong ngưỡng đã duyệt không?
3. Ai có thẩm quyền chấp nhận phần rủi ro còn lại, trong phạm vi và thời hạn nào?

Nếu chưa thể trả lời bằng evidence, không nên tự xếp finding vào nhóm improvement chỉ để giữ lịch phát hành.

### 1.2. Phân biệt task, finding, risk và decision

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Task | Công việc cần thực hiện. | Thêm dashboard cho một metric phụ. |
| Finding | Khoảng cách giữa trạng thái hiện tại và tiêu chí. | Dashboard chưa có phân rã theo một dimension quan trọng. |
| Risk | Hậu quả và khả năng xảy ra nếu khoảng cách tồn tại. | Có thể bỏ sót lỗi chỉ xảy ra ở một nhóm tenant. |
| Mitigation/control | Biện pháp giảm khả năng hoặc tác động. | Có alert tổng, synthetic test theo tenant class và quy trình kiểm tra thủ công. |
| Decision | Kết luận có thẩm quyền về việc phát hành hoặc chấp nhận rủi ro. | Không chặn release; tạo action có owner và hạn hoàn thành. |

Một task chưa hoàn tất chưa chắc là risk lớn. Một risk có thể tồn tại dù không có task mở nếu kiểm soát đã đủ. Một finding chỉ được đóng khi có bằng chứng khắc phục hoặc decision chấp nhận exception đúng thẩm quyền.

## 2. Xác định các release gate bắt buộc

Release gate là điều kiện phải được xác minh trước khi thực hiện bước phát hành đã định. Gate nên được xác định từ service criticality, business impact, architecture, policy và risk appetite trước khi tới ngày release.

### 2.1. Nguồn xác định gate

- Nghĩa vụ pháp lý, hợp đồng, privacy và compliance.
- Security baseline, threat model và access policy.
- Business critical journey và business impact analysis.
- SLI/SLO, availability target, latency và error budget policy.
- RTO/RPO và data integrity requirement.
- Capacity, scaling và dependency constraints.
- Incident response, on-call coverage và escalation policy.
- Change/release, rollback, recovery và deployment policy.
- Vendor support lifecycle và continuity requirement.
- Các incident/postmortem trước đó và risk register.

Không dùng một checklist chung mà không xét loại dịch vụ. Dịch vụ xử lý thanh toán, dữ liệu nhạy cảm hoặc identity có thể có gate khác dịch vụ báo cáo nội bộ ít critical hơn.

### 2.2. Đặc điểm của gate tốt

Một gate cần:

- Có ID và mô tả điều kiện cụ thể.
- Có phạm vi service, release, environment và component.
- Nêu lý do/risk mà gate bảo vệ.
- Có verification method và expected result.
- Chỉ rõ evidence cần thu thập.
- Có owner, reviewer và decision authority.
- Nêu hậu quả khi fail: stop, remediate, restrict hoặc escalate.
- Có trigger cần đánh giá lại khi thay đổi.

### 2.3. Ví dụ các gate thường gặp

| Domain | Gate có thể bắt buộc | Lý do |
|---|---|---|
| Ownership | Có service owner, technical owner và on-call/escalation path cho service critical. | Khi có sự cố phải có người chịu trách nhiệm và hành động. |
| Security | Không còn vulnerability/finding vượt ngưỡng policy; quyền truy cập và secret được kiểm soát. | Tránh đưa exposure không chấp nhận vào production. |
| Data | Migration/restore/data integrity được kiểm chứng; không có nguy cơ mất hoặc nhân đôi giao dịch chưa kiểm soát. | Bảo vệ dữ liệu và kết quả nghiệp vụ. |
| Recovery | Có phương án khôi phục phù hợp RTO/RPO hoặc continuity control đã duyệt. | Giới hạn thời gian và mức mất dữ liệu khi sự cố. |
| Observability | Có tín hiệu phát hiện lỗi critical và alert tới người trực đúng tuyến. | Sự cố không bị kéo dài do không phát hiện. |
| Incident response | Có quy trình xử lý và người trực đủ khả năng ứng phó. | Có thể điều phối và giảm tác động khi production lỗi. |
| Capacity | Load/capacity evidence đáp ứng traffic profile và headroom đã duyệt. | Tránh overload ngay sau go-live. |
| Change/recovery | Có rollout strategy và recovery/forward-fix path đã kiểm tra. | Giảm blast radius khi release thất bại. |
| Dependency | Dependency critical còn được hỗ trợ và có fallback/continuity phù hợp. | Tránh phụ thuộc không kiểm soát vào bên ngoài. |

Đây là nhóm ví dụ. Gate cụ thể phải theo policy và risk profile của service; không phải mọi service đều có cùng ngưỡng.

## 3. Đánh giá rủi ro thay vì đếm số mục chưa hoàn tất

Số lượng finding không phản ánh trực tiếp mức độ nguy hiểm. Một blocker duy nhất có thể quan trọng hơn hàng chục cải tiến nhỏ. ORR cần xem xét cả impact, likelihood, exposure, detectability, duration và effectiveness của control.

### 3.1. Các chiều đánh giá

| Chiều | Câu hỏi |
|---|---|
| Impact | Nếu xảy ra, ảnh hưởng đến người dùng, dữ liệu, doanh thu, safety hoặc compliance ở mức nào? |
| Likelihood | Sự kiện có thể xảy ra thường xuyên đến đâu theo evidence và threat/failure model? |
| Exposure | Thành phần có public-facing, privileged, internet reachable hoặc xử lý dữ liệu nhạy cảm không? |
| Blast radius | Bao nhiêu service, tenant, region, transaction hoặc user journey bị ảnh hưởng? |
| Detectability | Có thể phát hiện sớm bằng telemetry/alert hay chỉ phát hiện sau khi người dùng báo? |
| Recoverability | Có thể khôi phục trong RTO/RPO và có dữ liệu/evidence cần thiết không? |
| Control effectiveness | Mitigation đã được thử và chứng minh hay chỉ là kế hoạch? |
| Duration | Rủi ro tồn tại trong bao lâu và có deadline bên ngoài không? |
| Reversibility | Có thể dừng, rollback, failover hoặc compensation an toàn không? |
| Uncertainty | Có thiếu dữ liệu đến mức không thể ước lượng rủi ro đáng tin cậy không? |

### 3.2. Inherent risk và residual risk

- **Inherent risk:** mức rủi ro trước khi tính các kiểm soát hiện có.
- **Control:** biện pháp ngăn ngừa, phát hiện, giới hạn hoặc phục hồi.
- **Residual risk:** phần rủi ro còn lại sau khi đánh giá hiệu lực của control.

Không giảm risk rating chỉ vì một control được mô tả trong tài liệu. Cần evidence rằng control tồn tại, áp dụng đúng scope và hoạt động trong điều kiện liên quan.

### 3.3. Ma trận định tính

Tổ chức có thể sử dụng ma trận likelihood/impact đã phê duyệt. Ví dụ dưới đây chỉ minh họa cách thảo luận, không thay thế risk matrix nội bộ.

| Impact / Likelihood | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Thấp | Thấp | Trung bình |
| Trung bình | Thấp | Trung bình | Cao |
| Cao | Trung bình | Cao | Rất cao |

Risk rất cao thường cần remediation trước release hoặc quyết định ở cấp có thẩm quyền cao hơn. Tuy nhiên, một số điều kiện bắt buộc như luật, policy cấm hoặc data integrity critical không được waiver chỉ vì điểm ma trận thấp.

### 3.4. Khi thiếu evidence

Không có dữ liệu không đồng nghĩa likelihood thấp. Nếu chưa chạy restore test, chưa biết khả năng phục hồi. Nếu alert chưa được thử, chưa biết người trực có nhận được page. Ghi uncertainty rõ ràng và xác định test tối thiểu cần thiết trước khi kết luận.

### 3.5. Không dùng điểm tổng để che hard gate

Không cộng điểm tốt của capacity, documentation và UX để bù cho một security blocker hoặc data integrity failure. Hard gate là điều kiện riêng; chỉ cần một hard gate fail là quyết định release phải tuân theo no-go/hold policy dù tổng điểm readiness cao.

## 4. Khi nào một finding là release blocker?

Một finding nên được xếp blocker khi việc phát hành trong trạng thái hiện tại tạo ra rủi ro vượt tolerance, vi phạm điều kiện bắt buộc hoặc không có cách kiểm soát tác động đáng tin cậy.

### 4.1. Nhóm blocker thường gặp

**Security và privacy**

- Có vulnerability/exposure vượt ngưỡng policy hoặc đang bị khai thác.
- Secret, credential hoặc key bị lộ/chưa được rotate sau sự kiện có liên quan.
- Authorization/tenant isolation không bảo vệ được dữ liệu hoặc hành động nhạy cảm.
- Audit/security control bắt buộc bị vô hiệu hóa hoặc không có evidence.
- Data handling vi phạm nghĩa vụ pháp lý/hợp đồng không thể waiver.

**Data integrity và transaction correctness**

- Migration có thể làm mất, hỏng hoặc nhân đôi dữ liệu quan trọng.
- Không xác định được trạng thái giao dịch/side effect và không có reconciliation.
- Không có backup/recovery point phù hợp với yêu cầu bắt buộc.
- Restore hoặc rollback dữ liệu đã thất bại và chưa có phương án an toàn.

**Khả năng vận hành và ứng phó**

- Không có owner hoặc on-call coverage cho service critical.
- Không phát hiện được lỗi của critical journey trong thời gian chấp nhận.
- Không có cách xử lý incident hoặc escalation path khả dụng.
- Không có runbook cho thao tác rủi ro cao và người thực hiện chưa được huấn luyện.
- Không có recovery path khả thi khi release làm service mất khả năng phục vụ.

**Capacity và dependency**

- Test cho thấy hệ thống không đạt capacity/latency objective ở traffic dự kiến.
- Dependency critical đã EOL/EOS hoặc có sunset trước khi service có thể migration, không có workaround được kiểm chứng.
- Failover target không đủ capacity hoặc có nguy cơ split-brain/data divergence.
- Queue/storage có thể đầy nhanh hơn khả năng xử lý và không có admission control.

**Change/release control**

- Artifact/config chưa được xác định hoặc không thể biết phiên bản nào đang chạy.
- Migration không có checkpoint/recovery plan trong khi thay đổi không đảo ngược.
- Production change vượt approval hoặc vi phạm change freeze/policy.
- Stop/rollback/forward-fix path không rõ cho một thay đổi có blast radius lớn.

### 4.2. Dấu hiệu cần giữ trạng thái blocker

- Impact có thể nghiêm trọng và control chưa được thử.
- Không xác định được phạm vi ảnh hưởng hoặc owner.
- Không thể chứng minh tính toàn vẹn hoặc khả năng phục hồi.
- Có điều kiện pháp lý, hợp đồng hoặc policy cấm phát hành.
- Mitigation phụ thuộc vào thao tác thủ công không có capacity hoặc audit.
- Rủi ro có thể lan sang nhiều service/tenant và không có stop mechanism.
- Bằng chứng mâu thuẫn, sai scope hoặc đã stale ở phần critical.

### 4.3. Blocker không nhất thiết phải là lỗi code

Thiếu người trực, không có vendor escalation, certificate hết hạn trong maintenance window, quyền admin không kiểm soát hoặc không có restore evidence đều có thể là blocker. ORR đánh giá khả năng vận hành tổng thể, không chỉ chất lượng build.

## 5. Khi nào có thể theo dõi như post-release improvement?

Một việc có thể chuyển thành improvement sau go-live khi nó không làm mất một điều kiện bắt buộc và rủi ro còn lại nằm trong tolerance đã được xác định.

### 5.1. Đặc điểm thường thấy

- Không vi phạm pháp lý, hợp đồng hoặc policy bắt buộc.
- Không ảnh hưởng đến data integrity, security boundary hoặc critical user journey.
- Có kiểm soát hiện tại đủ để phát hiện/giảm thiểu vấn đề.
- Tác động nếu xảy ra được giới hạn và có phương án xử lý.
- Không làm mất khả năng đáp ứng SLO/RTO/RPO đã cam kết.
- Có owner, priority, deadline và cách xác minh hoàn thành.
- Có thể thực hiện sau release mà không tạo rủi ro lớn hơn.

### 5.2. Ví dụ improvement

- Bổ sung dashboard phân tích sâu cho metric phụ trong khi critical alert và SLI đã được giám sát đầy đủ.
- Tự động hóa báo cáo vận hành đang làm thủ công nhưng quy trình hiện tại có kiểm soát và owner.
- Cải thiện tài liệu kiến trúc hoặc sơ đồ dependency không ảnh hưởng đến thao tác hiện tại.
- Tối ưu chi phí hoặc query không ảnh hưởng đến capacity headroom và SLO hiện tại.
- Bổ sung test cho edge case ít rủi ro khi behavior cốt lõi đã có coverage phù hợp.
- Cải thiện self-service workflow khi quy trình hiện tại vẫn an toàn và có audit.
- Chuẩn hóa format report hoặc metadata không làm thay đổi quyết định vận hành.

Ví dụ chỉ được coi là improvement khi evidence xác nhận các điều kiện critical liên quan đã đạt. Một dashboard “phụ” có thể trở thành blocker nếu đó là tín hiệu duy nhất phát hiện một failure mode critical.

### 5.3. Improvement vẫn cần quản lý

Không dùng nhãn improvement để bỏ quên công việc. Mỗi item cần:

- Finding/action ID và mô tả kết quả mong muốn.
- Owner/team chịu trách nhiệm.
- Priority và due date.
- Risk nếu quá hạn.
- Dependency và milestone.
- Evidence hoặc acceptance criteria để đóng.
- Review/escalation trigger nếu điều kiện thay đổi.

## 6. Ma trận phân loại blocker và improvement

Ma trận dưới đây hỗ trợ triage; policy và authority matrix nội bộ vẫn là nguồn quyết định cuối cùng.

| Câu hỏi | Blocker/no-go có khả năng cao | Improvement có khả năng cao |
|---|---|---|
| Có vi phạm nghĩa vụ bắt buộc? | Có. | Không. |
| Có thể gây mất dữ liệu, compromise hoặc hỏng giao dịch? | Có, chưa có control đủ tin cậy. | Không đáng kể hoặc đã có control được thử. |
| Critical journey có thể không hoạt động? | Có và không có fallback đạt yêu cầu. | Không; chỉ ảnh hưởng chức năng phụ. |
| Có phát hiện và ứng phó trong thời gian chấp nhận? | Không có alert/on-call/runbook cần thiết. | Có control hiện tại; improvement chỉ tăng tiện lợi. |
| Có thể khôi phục trong RTO/RPO? | Không có phương án hoặc evidence. | Đạt mục tiêu; chỉ cần cải thiện hiệu quả. |
| Có owner và quyết định rõ? | Không có người chịu trách nhiệm cho risk critical. | Có owner; action đã được lên lịch. |
| Có thể giới hạn blast radius? | Không có stop/containment. | Có giới hạn và phương án xử lý. |
| Cần thực hiện trước release? | Có theo policy/risk. | Không; trì hoãn có kiểm soát được. |

Nếu câu trả lời chưa rõ, giữ finding ở trạng thái cần đánh giá thêm. Đừng phân loại improvement chỉ dựa trên kỳ vọng rằng “chắc sẽ không xảy ra”.

## 7. Phân biệt no-go, conditional go và go

ORR cần tạo ra một quyết định rõ ràng. Tên trạng thái có thể khác giữa tổ chức, nhưng ý nghĩa và authority phải được định nghĩa trước.

### 7.1. No-go / Hold

Áp dụng khi:

- Có hard gate chưa đạt.
- Residual risk vượt risk tolerance hoặc chưa được đánh giá đủ.
- Bằng chứng critical thiếu, sai scope hoặc không đáng tin.
- Có vi phạm policy không thể waiver.
- Điều kiện an toàn/khôi phục/ứng phó không được chứng minh.

Quyết định cần ghi blocker, evidence, remediation, owner, deadline và điều kiện để review lại. No-go không chỉ là “chưa sẵn sàng”; phải nêu chính xác điều gì cần thay đổi để có thể ra quyết định mới.

### 7.2. Conditional go

Chỉ áp dụng nếu policy cho phép và tất cả điều kiện kèm theo được kiểm soát. Thường phù hợp khi:

- Không còn hard blocker.
- Residual risk đã được đánh giá và nằm trong thẩm quyền chấp nhận.
- Việc còn lại không làm mất critical control.
- Có guardrail, monitoring, owner, deadline và stop condition.
- Có thể giới hạn rollout/canary hoặc phạm vi người dùng.
- Có tiêu chí tự động dừng hoặc rollback/forward recovery nếu điều kiện xấu đi.

Conditional go không phải cách đổi tên một blocker. Nếu một hard gate không thể waiver, conditional go không hợp lệ.

### 7.3. Go

Áp dụng khi:

- Tất cả hard gate đạt hoặc có exception hợp lệ theo policy.
- Residual risk nằm trong risk tolerance và đã được chấp nhận đúng authority.
- Evidence đủ và còn hiệu lực cho scope/release.
- Ownership, monitoring, on-call, runbook và recovery sẵn sàng.
- Các điều kiện rollout và stop/rollback đã được xác định.
- Improvement còn lại đã được giao owner và deadline.

### 7.4. Defer / Re-review

Có thể cần defer nếu evidence chưa đủ để đánh giá, owner/approver quan trọng vắng mặt hoặc test chưa hoàn tất. Defer khác no-go về mặt trạng thái quản trị nhưng không cho phép phát hành trong lúc quyết định chưa được đưa ra.

## 8. Risk acceptance và giới hạn thẩm quyền

Risk acceptance là quyết định có chủ đích chấp nhận residual risk trong phạm vi và thời gian xác định. Nó không phải cách bỏ qua remediation hoặc hợp thức hóa mọi vi phạm.

### 8.1. Nội dung tối thiểu

Một risk acceptance record cần:

- Risk ID, finding/criterion liên quan.
- Mô tả trạng thái hiện tại và nguyên nhân chưa khắc phục.
- Affected service, release, environment, user/data scope.
- Inherent risk và residual risk.
- Evidence và assumption dùng trong đánh giá.
- Impact, likelihood, exposure và uncertainty.
- Compensating controls đã kiểm chứng.
- Người đề xuất, risk owner và approver.
- Thời hạn hiệu lực, expiry và review date.
- Điều kiện thu hồi acceptance hoặc dừng service.
- Remediation plan, owner và milestone.

### 8.2. Ai có quyền chấp nhận?

Authority phụ thuộc policy, loại risk và mức độ tác động. Service owner có thể chấp nhận một số risk vận hành trong phạm vi được giao; security, privacy, legal, data owner hoặc executive risk authority có thể cần phê duyệt riêng. Người thực hiện remediation không tự động có quyền chấp nhận residual risk.

### 8.3. Không thể waiver bằng risk acceptance thông thường

Không dùng risk acceptance để bỏ qua:

- Nghĩa vụ pháp lý hoặc điều khoản hợp đồng không thể waiver.
- Policy cấm rõ ràng hoặc control bắt buộc theo quy định.
- Rủi ro ảnh hưởng đến safety hoặc quyền của người dùng vượt thẩm quyền tổ chức.
- Thiếu authority hợp lệ để phê duyệt.
- Bằng chứng giả, sai phạm vi hoặc cố ý che giấu trạng thái.

Nếu không rõ policy có cho phép waiver hay không, phải xin ý kiến đúng governance owner trước khi đưa ra quyết định release.

### 8.4. Expiry và tự động review

Acceptance phải có ngày hết hạn hoặc điều kiện kết thúc. Khi expiry đến, risk quay lại trạng thái cần quyết định; không mặc nhiên gia hạn. Có thể tạo alert trước expiry và escalation khi remediation milestone trễ.

## 9. Kiểm soát conditional go trong production

Conditional go cần được chuyển thành điều kiện vận hành cụ thể, không chỉ ghi trong biên bản họp.

### 9.1. Giới hạn scope

- Canary theo tỷ lệ traffic hoặc nhóm tenant đã chọn.
- Giới hạn region, feature hoặc user cohort.
- Tắt chức năng không thiết yếu.
- Đặt quota/rate limit và capacity ceiling.
- Không mở rộng rollout trước khi criteria được xác minh.

### 9.2. Monitoring tăng cường

Chỉ định metric, dashboard, alert threshold, on-call và thời gian heightened monitoring. Monitoring phải liên quan trực tiếp đến risk được chấp nhận. Ví dụ, nếu risk là queue backlog, theo dõi oldest age, growth rate, DLQ và catch-up capacity; dashboard tổng availability không đủ.

### 9.3. Stop condition

Ghi trigger dừng rollout hoặc chuyển về trạng thái an toàn, ví dụ:

- SLI vượt recovery threshold.
- Data invariant hoặc reconciliation mismatch.
- Security alert có mức severity đã định.
- Queue age/storage gần vượt giới hạn.
- Capacity headroom xuống dưới guardrail.
- Alert không route được hoặc on-call không acknowledge trong thời gian policy.

Stop condition cần chỉ rõ ai có quyền dừng và hành động tiếp theo. Không phụ thuộc vào một người phải có mặt để phát hiện mọi tình huống nếu có thể tự động bảo vệ.

### 9.4. Exit condition

Conditional go kết thúc khi action hoàn tất và evidence được review, hoặc bị thu hồi khi risk tăng. Ghi rõ ai xác nhận kết thúc, cần test nào và cập nhật decision record ra sao.

## 10. Ví dụ phân loại theo domain

### 10.1. Observability

**Tình huống A:** Critical journey đã có SLI, alert được thử và route tới on-call. Dashboard phân tích thêm theo một dimension ít quan trọng chưa hoàn thiện.

Kết luận có thể là improvement: control phát hiện và ứng phó critical đã có; dashboard bổ sung có owner và deadline.

**Tình huống B:** Service không có alert cho lỗi payment authorization; nhóm chỉ phát hiện khi khách hàng báo.

Đây có thể là blocker: failure mode critical không được phát hiện kịp thời, trừ khi có một control tương đương đã được chứng minh.

### 10.2. Backup và restore

**Tình huống A:** Restore exercise đạt RTO/RPO và integrity; automation tạo report vẫn đang được cải tiến.

Có thể là improvement nếu quy trình hiện tại vẫn cung cấp evidence đầy đủ và có owner.

**Tình huống B:** Backup job xanh nhưng chưa từng restore, không biết dữ liệu có thể phục hồi.

Đây có thể là blocker đối với service có recovery requirement bắt buộc. Backup success không chứng minh restore readiness.

### 10.3. Security

**Tình huống A:** Một finding low-risk trong công cụ scan đã có disposition, không ảnh hưởng exposure production và có action plan.

Có thể theo dõi sau release nếu security policy cho phép và owner có thẩm quyền chấp nhận.

**Tình huống B:** Credential production bị lộ trong log và chưa rotate/revoke.

Đây thường là blocker cho đến khi containment, rotation và verification hoàn tất theo incident/security policy.

### 10.4. Capacity

**Tình huống A:** Load test đạt traffic target và headroom; một dashboard cost breakdown chưa có.

Có thể là improvement nếu không ảnh hưởng cost guardrail hoặc vận hành.

**Tình huống B:** Load test cho thấy database connection pool cạn trước mức traffic dự kiến và không có admission control.

Đây có thể là blocker vì service có khả năng outage ngay khi tải thực tế tăng.

### 10.5. Documentation

**Tình huống A:** Sơ đồ kiến trúc có một số label chưa theo format mới; owner và runbook thao tác vẫn chính xác.

Có thể là improvement.

**Tình huống B:** Runbook rollback dùng lệnh cho version cũ và có thể gây mất dữ liệu nếu chạy với release hiện tại.

Đây có thể là blocker cho release hoặc operation liên quan cho đến khi procedure được sửa và kiểm tra.

### 10.6. Ownership và support

**Tình huống A:** Backup owner chưa được thêm vào tài liệu nhưng primary rotation, escalation queue và coverage đã được xác nhận theo policy.

Có thể là improvement nếu không tạo single-person dependency vượt tolerance.

**Tình huống B:** Không có team nào nhận trách nhiệm service production và không có on-call.

Đây thường là blocker vì không có cơ chế ứng phó khi service gặp sự cố.

## 11. Quản lý action sau phát hành

Một improvement được chấp nhận sau go-live phải trở thành cam kết có thể theo dõi. Nếu không, nhóm sẽ mất dấu các risk đã quyết định trì hoãn.

### 11.1. Action record

Ghi:

- Action ID và finding/criterion gốc.
- Mô tả outcome, không chỉ tên task.
- Owner và backup/team.
- Priority, due date và milestone.
- Dependency và nguồn lực cần thiết.
- Risk nếu quá hạn.
- Acceptance criteria và evidence cần nộp.
- Status và lần review gần nhất.
- Escalation/expiry trigger.

### 11.2. Theo dõi overdue

Khi action quá hạn:

1. Xác minh trạng thái và nguyên nhân.
2. Đánh giá residual risk có thay đổi không.
3. Kiểm tra compensating control còn hiệu lực.
4. Escalate theo criticality và policy.
5. Gia hạn chỉ khi approver có thẩm quyền đồng ý và ghi expiry mới.
6. Cân nhắc hạn chế feature/traffic hoặc mở lại decision nếu risk tăng.

Không tự động đổi due date để làm dashboard sạch hơn.

### 11.3. Reopen decision

Decision cần được xem lại khi có incident liên quan, SLI/SLO suy giảm, threat mới, vendor notice, architecture change, owner mất khả năng thực hiện hoặc mitigation không còn hiệu quả. Risk acceptance có thể bị thu hồi trước expiry nếu giả định ban đầu không còn đúng.

## 12. Quy trình ra quyết định release

### Bước 1: Chốt scope

Ghi service, release, environment, region, tenant và thời điểm quyết định. Xác định thay đổi nào nằm ngoài scope.

### Bước 2: Review hard gates

Kiểm tra các điều kiện bắt buộc theo policy: security, data, ownership, monitoring, incident response, recovery, capacity và dependency. Không để điểm tổng che gate fail.

### Bước 3: Review evidence và uncertainty

Đối chiếu criterion với evidence đúng scope và còn hiệu lực. Ghi missing/stale/ambiguous evidence và test cần bổ sung.

### Bước 4: Đánh giá residual risk

Xem impact, likelihood, exposure, blast radius, detectability, recoverability và effectiveness của control. Phân biệt inherent với residual risk.

### Bước 5: Phân loại finding

Gán blocker, high-risk condition, accepted exception hoặc post-release improvement theo policy. Mỗi finding có owner, action và deadline.

### Bước 6: Kiểm tra authority

Xác nhận người đưa ra quyết định có thẩm quyền và các approval bắt buộc đã có. Không tự suy diễn quyền chấp nhận risk.

### Bước 7: Đưa ra go/no-go/conditional go/defer

Ghi quyết định, điều kiện, scope, stop trigger, monitoring và rollback/recovery path.

### Bước 8: Theo dõi sau quyết định

Theo dõi action, exception expiry, heightened monitoring và re-review trigger. Cập nhật decision record khi có thay đổi.

## 13. Mẫu decision record

```yaml
release_decision:
  id: ORR-DEC-2026-014
  service: checkout-service
  release: "2026.12.1"
  environment: production
  scope:
    regions: [region-a]
    rollout: canary
  decision: conditional_go
  decided_at: "2026-12-01T13:00:00Z"
  decision_owner: production-readiness-authority
  hard_gates:
    security: pass
    data_integrity: pass
    recovery: pass
    oncall_and_alerting: pass
    capacity: pass
  findings:
    - id: IMP-OBS-021
      classification: post_release_improvement
      description: add a secondary dashboard breakdown
      owner: observability-team
      due_date: "2026-12-15"
      risk_if_overdue: low
  conditions:
    - id: COND-001
      description: maintain canary scope until SLI checks pass
      owner: release-manager
      stop_if:
        - critical_sli_breach
        - data_integrity_alert
  monitoring:
    heightened_until: "2026-12-01T18:00:00Z"
    dashboard_ref: dashboards/checkout-release
  approvals:
    service_owner: approved
    security_owner: approved
  review_required_on:
    - critical_incident
    - stop_condition_triggered
```

Đây là ví dụ cấu trúc, không phải quyết định thực tế. Các giá trị, approval, threshold và thời gian phải lấy từ hồ sơ release cụ thể. Không dùng mẫu YAML để tự động biến một hard gate fail thành conditional go.

## 14. Mẫu risk acceptance và post-release action

### 14.1. Risk acceptance record

```yaml
risk_acceptance:
  id: RISK-ACC-008
  finding_id: FIND-OBS-017
  service: reporting-service
  release: "2026.12"
  description: secondary diagnostic dashboard is not yet available
  inherent_risk: medium
  residual_risk: low
  evidence_refs:
    - EV-OBS-101
    - EV-OBS-102
  compensating_controls:
    - critical_sli_alerts_enabled
    - oncall_runbook_verified
    - synthetic_journey_active
  owner: service-owner
  approver: operational-risk-authority
  accepted_at: "2026-12-01T13:00:00Z"
  expires_at: "2026-12-15T00:00:00Z"
  remediation:
    action_id: IMP-OBS-021
    due_date: "2026-12-12"
  status: active
```

Risk acceptance phải có authority thực tế. Trường `residual_risk: low` chỉ được điền sau khi đánh giá evidence; không phải giá trị mặc định.

### 14.2. Post-release improvement record

```yaml
improvement:
  id: IMP-OBS-021
  source: ORR-DEC-2026-014
  service: checkout-service
  outcome: improve diagnostic visibility for regional latency
  owner: observability-team
  priority: medium
  due_date: "2026-12-15"
  acceptance_criteria:
    - dashboard_has_region_breakdown
    - query_is_versioned
    - service_owner_reviewed
  risk_if_overdue: low
  review_date: "2026-12-08"
  status: planned
```

Improvement record cần được liên kết với decision và criterion gốc để khi risk thay đổi, nhóm biết cần xem lại điều gì.

## 15. Bằng chứng cần có cho quyết định

| Nội dung quyết định | Evidence cần xem |
|---|---|
| Hard gate đạt | Criterion register, test result, security/data/operational review. |
| Finding là blocker | Impact analysis, policy requirement, failure evidence và control gap. |
| Finding là improvement | Evidence cho thấy critical control hiện tại vẫn đủ và residual risk thấp trong tolerance. |
| Risk acceptance | Risk assessment, compensating control test, authority và expiry. |
| Conditional go | Scope limit, canary plan, monitoring, stop condition và owner. |
| Go/no-go | Decision record, approver, open blocker và condition summary. |
| Post-release closure | Action evidence, reviewer sign-off và updated risk state. |

Evidence cần ghi nguồn, timestamp/timezone, release/environment scope, owner và reviewer. Một email “đồng ý” không đủ nếu không thể xác minh người gửi có authority và nội dung chấp nhận risk cụ thể nào.

## 16. Những lỗi thường gặp

**Đếm số finding để quyết định.** Nhiều improvement nhỏ không thể bù cho một hard blocker. Review theo criticality và risk.

**Hạ severity để giữ lịch release.** Lịch không làm giảm impact. Dùng policy và evidence để phân loại.

**Xem mọi thiếu sót là blocker.** Tạo gate không cần thiết và làm chậm cải tiến. Đánh giá residual risk và control hiện có.

**Xem mọi việc còn lại là improvement.** Có thể bỏ qua security/data/recovery gap. Kiểm tra hard gate trước.

**Dùng điểm tổng để bù gate fail.** Một điểm tốt không bù được điều kiện bắt buộc. Hard gate phải có quyết định riêng.

**Chấp nhận risk không đúng authority.** Quyết định không hợp lệ. Xác minh authority matrix và approver.

**Risk acceptance không có expiry.** Residual risk tồn tại vô thời hạn. Đặt expiry, review date và trigger thu hồi.

**Conditional go không có stop condition.** Không biết khi nào phải dừng rollout. Gắn metric, threshold, owner và hành động.

**Giao improvement không có owner.** Việc sau release bị quên. Tạo action record và theo dõi overdue.

**Dùng kế hoạch thay cho evidence.** Chưa chứng minh control hoạt động. Ghi pending và yêu cầu test.

**Không mở lại decision khi risk thay đổi.** Mitigation có thể mất hiệu lực sau incident hoặc architecture change. Định nghĩa re-review trigger.

## 17. Điều kiện nghiệm thu cho risk-based release decision

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| RDEC-GATE-01 | Hard gate được xác định từ policy, criticality và risk. | Release gate register. |
| RDEC-CRIT-02 | Mỗi gate có criterion, scope, verification và owner. | Criteria/evidence matrix. |
| RDEC-EVD-03 | Evidence critical đúng scope, mới và đáng tin. | Test/config/operational records. |
| RDEC-RISK-04 | Inherent và residual risk được đánh giá. | Risk assessment và control evidence. |
| RDEC-BLOCK-05 | Blocker/no-go được nhận diện và có remediation. | Finding register và no-go decision. |
| RDEC-IMPR-06 | Improvement có owner, priority, due date và acceptance criteria. | Post-release action register. |
| RDEC-AUTH-07 | Risk acceptance được đúng authority phê duyệt. | Approval/decision record. |
| RDEC-EXP-08 | Exception có expiry, review và revocation trigger. | Risk acceptance register. |
| RDEC-COND-09 | Conditional go có scope limit, monitoring và stop condition. | Canary/conditional release plan. |
| RDEC-REC-10 | Recovery/rollback/forward-fix path phù hợp thay đổi. | Recovery rehearsal/change plan. |
| RDEC-DEC-11 | Go/no-go/defer decision được ghi rõ và truy vết. | ORR decision log. |
| RDEC-FUP-12 | Action sau release được theo dõi và re-review khi risk đổi. | Action dashboard/review record. |

Không đánh dấu đạt chỉ vì có tài liệu. Reviewer cần xác minh nội dung, phạm vi và hiệu lực của evidence; approver cần đúng thẩm quyền với loại risk.

## 18. Checklist trước khi chốt quyết định phát hành

- [ ] Release scope, service, version, environment và thời điểm được xác định.
- [ ] Hard gate bắt buộc được lập từ policy, business impact và risk profile.
- [ ] Mỗi gate có criterion và verification method cụ thể.
- [ ] Evidence critical đúng scope, còn hiệu lực và có nguồn xác thực.
- [ ] Security, privacy, data integrity và recovery blocker đã được kiểm tra.
- [ ] Ownership, on-call, alert, runbook và escalation path sẵn sàng.
- [ ] Capacity và dependency đáp ứng traffic/service objective.
- [ ] Inherent risk, controls và residual risk được đánh giá.
- [ ] Không dùng điểm tổng hoặc số lượng finding để che hard gate fail.
- [ ] Blocker có remediation, owner, deadline và điều kiện re-review.
- [ ] Improvement có owner, priority, due date và acceptance criteria.
- [ ] Risk acceptance có approver đúng authority, scope và expiry.
- [ ] Conditional go có giới hạn rollout, monitoring, stop và exit condition.
- [ ] Recovery/rollback/forward-fix path được xác minh cho thay đổi liên quan.
- [ ] Decision là go, no-go, conditional go hoặc defer và được ghi lại.
- [ ] Stakeholder và on-call nhận điều kiện/giới hạn sau quyết định.
- [ ] Post-release action và exception được đưa vào hệ thống theo dõi.
- [ ] Re-review trigger được xác định cho incident, change hoặc risk tăng.

Một quyết định phát hành tốt không đòi hỏi mọi cải tiến phải hoàn tất, nhưng phải chứng minh mọi hard gate đều đạt hoặc được xử lý theo ngoại lệ hợp lệ. Những cải tiến còn lại phải có owner, deadline và cách xác minh; mọi risk được chấp nhận phải có authority, phạm vi và expiry. Khi phân biệt rõ blocker với improvement, ORR có thể bảo vệ các điều kiện thiết yếu của vận hành production mà vẫn cho phép nhóm tiếp tục cải tiến có kiểm soát sau go-live.
