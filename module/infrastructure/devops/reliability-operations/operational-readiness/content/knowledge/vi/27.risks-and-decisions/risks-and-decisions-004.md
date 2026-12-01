# Xác định người có thẩm quyền chấp nhận rủi ro còn lại

Trước khi đưa một dịch vụ vào production, Operational Readiness Review (ORR) có thể phát hiện những điểm chưa đáp ứng hoàn toàn: restore test chưa đạt mục tiêu, failover chưa được diễn tập, một cảnh báo chưa có đường escalation, capacity headroom còn thấp hoặc một dependency chưa có phương án thay thế. Nhóm dự án có thể đề xuất biện pháp khắc phục, nhưng đôi khi cần thêm thời gian để hoàn tất. Khi đó, tổ chức phải quyết định có thể triển khai với phần rủi ro còn lại hay cần trì hoãn.

**Chấp nhận rủi ro còn lại (residual risk acceptance)** là quyết định có chủ đích của người hoặc cấp quản trị có thẩm quyền, sau khi đã hiểu rủi ro vẫn tồn tại dù các kiểm soát hiện có đã được áp dụng. Quyết định này xác nhận tổ chức tạm thời hoặc lâu dài chấp nhận khả năng và hậu quả của một kết quả bất lợi trong phạm vi, điều kiện và thời hạn cụ thể. Người thực hiện kỹ thuật có thể đánh giá, đề xuất và cung cấp bằng chứng; quyền chấp nhận phải thuộc đúng risk owner hoặc cấp được ủy quyền theo chính sách.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quyết định rủi ro là một phần của việc xác nhận dịch vụ sẵn sàng vận hành. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; do đó residual risk có thể liên quan đến khả năng phục hồi, data loss, detection, on-call coverage, vendor dependency, security/access hoặc năng lực xử lý sự cố. ORR cần chỉ rõ ai sở hữu rủi ro, ai có quyền chấp nhận, giới hạn nào áp dụng và bằng chứng nào cho thấy các điều kiện chấp nhận vẫn được duy trì.

## 1. Residual risk là gì?

Rủi ro thường được mô tả bằng mối liên hệ giữa nguyên nhân, sự kiện không mong muốn và hậu quả. Một cách viết hữu ích:

> Do **[nguyên nhân/điều kiện]**, **[sự kiện rủi ro]** có thể xảy ra, dẫn đến **[hậu quả đối với dịch vụ, dữ liệu, khách hàng hoặc tổ chức]**.

Ví dụ:

> Do replica database chạy bất đồng bộ và chưa có diễn tập promote trong điều kiện replication lag cao, failover có thể làm mất các transaction chưa được replicate, dẫn đến sai lệch ledger và thời gian phục hồi vượt RPO đã cam kết.

### 1.1. Inherent risk, current risk và residual risk

- **Inherent risk:** rủi ro trước khi tính đến các kiểm soát.
- **Current risk:** rủi ro trong trạng thái hiện tại, sau khi xét các kiểm soát đang hoạt động.
- **Residual risk:** phần rủi ro còn lại sau khi các biện pháp xử lý được triển khai hoặc được tính đến.
- **Target risk:** mức rủi ro dự kiến sau khi hoàn tất các hành động xử lý đã chọn.

Các tổ chức có thể dùng thuật ngữ khác nhau. Điều quan trọng là ghi rõ đang đánh giá trạng thái nào và kiểm soát nào thực sự đã hoạt động. Không tính một control trong residual risk nếu nó mới chỉ nằm trong kế hoạch nhưng chưa được triển khai hoặc kiểm chứng.

### 1.2. Residual risk không đồng nghĩa với lỗi đã được khắc phục

Một kiểm soát có thể giảm xác suất hoặc tác động nhưng không loại bỏ hoàn toàn rủi ro. Ví dụ, backup hằng ngày giảm khả năng mất toàn bộ dữ liệu, nhưng nếu chưa restore test thì vẫn chưa chứng minh được dữ liệu có thể phục hồi trong RTO. Nếu tổ chức chấp nhận phần rủi ro này trong một khoảng thời gian, đó là risk acceptance có điều kiện; trạng thái kiểm soát vẫn cần phản ánh đúng thực tế.

### 1.3. Rủi ro còn lại phải có chủ sở hữu

Người triển khai biện pháp kiểm soát không nhất thiết là người chịu trách nhiệm về rủi ro. Risk owner phải có đủ hiểu biết và quyền hạn để cân nhắc tác động tới mục tiêu của service hoặc tổ chức. Nếu rủi ro ảnh hưởng nhiều service, dữ liệu, đơn vị hoặc khách hàng, cần xác định cấp sở hữu phù hợp thay vì giao mặc định cho technical lead.

## 2. Phân biệt risk owner, control owner và approver

Một quyết định có chất lượng cần phân biệt người chịu trách nhiệm về rủi ro với người thực hiện công việc.

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Risk owner | Chịu trách nhiệm về rủi ro, lựa chọn treatment và theo dõi residual risk | Service Owner hoặc Business Owner được giao quyền |
| Control owner | Thiết kế, vận hành và cung cấp bằng chứng kiểm soát | Platform team vận hành backup/monitoring |
| Action owner | Thực hiện biện pháp khắc phục cụ thể | DBA hoàn tất restore exercise |
| Risk assessor | Phân tích likelihood, impact, uncertainty và residual exposure | SRE/security/data specialist |
| Recommender | Đưa ra phương án và khuyến nghị dựa trên evidence | Technical Lead/ORR facilitator |
| Approver/accepting authority | Phê duyệt trong giới hạn được ủy quyền | Risk authority theo risk tier hoặc delegation matrix |
| Independent reviewer | Kiểm tra tính đầy đủ, xung đột lợi ích và căn cứ quyết định | Risk, security, compliance hoặc assurance reviewer |

Một cá nhân có thể giữ nhiều vai trò trong rủi ro thấp nếu policy cho phép. Với rủi ro lớn hoặc có xung đột lợi ích, cần tách người đề xuất/triển khai khỏi người phê duyệt. Người chịu KPI delivery không nên tự mở rộng thẩm quyền để chấp nhận rủi ro vượt hạn mức chỉ nhằm giữ ngày release.

### 2.1. Risk owner không phải lúc nào cũng là người có quyền ký

Risk owner chịu trách nhiệm quản lý rủi ro trong phạm vi được giao. Nếu mức rủi ro vượt ngưỡng ủy quyền, risk owner phải chuyển hồ sơ lên cấp có thẩm quyền cao hơn. Việc risk owner ký nhận một rủi ro không tự động làm quyết định hợp lệ nếu policy yêu cầu approval ở cấp khác.

### 2.2. Người có chuyên môn cung cấp đánh giá, không thay thế quyền quyết định

SRE có thể xác nhận xác suất failover thất bại; Data Owner có thể đánh giá khả năng mất transaction; Security có thể phân tích exposure; Legal/Compliance có thể xác định nghĩa vụ bắt buộc. Những đánh giá này là đầu vào quan trọng. Người chấp nhận rủi ro cần cân nhắc các góc nhìn và có thẩm quyền đối với hậu quả được chấp nhận.

## 3. Xác định thẩm quyền chấp nhận rủi ro

Thẩm quyền phải được xác định trước khi xuất hiện một exception trong ORR. Không nên đợi đến buổi review mới tranh luận ai có quyền ký.

### 3.1. Dựa trên chính sách và delegated authority

Tìm nguồn quy định chính thức của tổ chức, ví dụ:

- Enterprise risk management policy.
- Technology/operational risk policy.
- Security exception hoặc vulnerability acceptance policy.
- Data governance/privacy policy.
- Business continuity/disaster recovery policy.
- Change/release governance và production readiness policy.
- Delegation of authority hoặc risk approval matrix.
- Hợp đồng, SLA hoặc yêu cầu pháp lý áp dụng.

Không tự đặt ra chức danh hoặc hạn mức tài chính/rủi ro nếu tổ chức chưa quy định. Khi không tìm thấy policy hoặc delegation rõ ràng, trạng thái phù hợp là cần escalation/xác minh thẩm quyền, không phải tự suy đoán rằng Service Owner có thể chấp nhận mọi rủi ro.

### 3.2. Các yếu tố quyết định cấp phê duyệt

Thẩm quyền thường phụ thuộc vào:

- Mức độ nghiêm trọng và phạm vi ảnh hưởng.
- Khả năng tác động tới khách hàng, dữ liệu hoặc nhiều service.
- Mức độ khó phục hồi và tính không thể đảo ngược.
- Rủi ro bảo mật, quyền riêng tư hoặc tuân thủ.
- Tác động tài chính, hợp đồng và danh tiếng.
- Mức độ vượt risk appetite/tolerance.
- Mức độ độc lập cần thiết trong phê duyệt.
- Điều kiện hoặc thời hạn của ngoại lệ.

Một rủi ro có thể có xác suất thấp nhưng hậu quả rất lớn, ví dụ mất dữ liệu không thể phục hồi. Không chỉ dựa vào điểm số trung bình để quyết định cấp phê duyệt.

### 3.3. Ma trận thẩm quyền tham khảo

Bảng dưới đây minh họa cách phân cấp; phải thay bằng policy và chức danh thực tế của tổ chức.

| Phạm vi rủi ro | Người đánh giá/đề xuất | Cấp xem xét/chấp nhận tham khảo |
|---|---|---|
| Thấp, giới hạn trong một service, dễ đảo ngược | Technical Lead/Control Owner | Service Owner trong hạn mức được giao |
| Trung bình, ảnh hưởng SLO hoặc một workflow quan trọng | SRE/Service Owner/Domain Owner | Service Owner hoặc Technology Risk Owner theo delegation |
| Cao, có thể ảnh hưởng nhiều service/khách hàng hoặc data recovery | Technical, Data, Security và Business owners | Technology/Business Risk Authority theo policy |
| Rất cao, có khả năng gây data loss lớn, security breach hoặc vi phạm nghĩa vụ | Các domain owner và independent risk reviewer | Cấp điều hành/ủy ban được chỉ định; có thể cần legal/compliance review |
| Không được phép miễn trừ theo luật, hợp đồng hoặc policy bắt buộc | Legal/Compliance/Security xác định nghĩa vụ | Không thể chấp nhận bằng risk waiver thông thường; phải đáp ứng yêu cầu hoặc dừng/đổi phạm vi |

Không dùng bảng minh họa này như ma trận phê duyệt chính thức. Mỗi tổ chức cần ghi tên role/group thực tế, hạn mức, loại rủi ro và đường escalation.

### 3.4. Kiểm tra authority tại thời điểm quyết định

Trước khi chấp nhận, xác minh:

- Người phê duyệt đang giữ role có thẩm quyền.
- Delegation còn hiệu lực và bao phủ loại rủi ro này.
- Mức rủi ro nằm trong hạn mức của người ký.
- Approval không bị hết hạn hoặc thu hồi.
- Người phê duyệt không có xung đột lợi ích chưa được xử lý.
- Có đủ approval bổ sung nếu policy yêu cầu nhiều bên.

Một email đồng ý hoặc lời nói trong cuộc họp không thay thế hồ sơ quyết định có thể kiểm tra nếu policy yêu cầu hệ thống approval chính thức.

## 4. Risk appetite, tolerance và acceptance criteria

Người có thẩm quyền cần biết tổ chức sẵn sàng chấp nhận loại rủi ro nào và trong giới hạn nào.

- **Risk appetite:** mức và loại rủi ro tổng thể mà tổ chức sẵn sàng theo đuổi/chấp nhận để đạt mục tiêu.
- **Risk tolerance:** giới hạn biến động hoặc mức lệch có thể chấp nhận quanh mục tiêu.
- **Risk capacity:** mức rủi ro tối đa tổ chức có thể chịu mà không đe dọa khả năng tồn tại hoặc nghĩa vụ cốt lõi.
- **Acceptance criteria:** điều kiện cụ thể để một rủi ro được chấp nhận trong một quyết định.

### 4.1. Chuyển nguyên tắc thành tiêu chí đo được

Ví dụ cho một service:

- RTO tối đa đã được Business Owner phê duyệt.
- RPO tối đa theo data class.
- SLO availability/latency và giới hạn error budget burn.
- Thời gian phát hiện và acknowledge incident.
- Maximum backlog age hoặc data reconciliation deadline.
- Giới hạn số tenant/region có thể bị ảnh hưởng.
- Thời gian tối đa cho một exception chưa khắc phục.

Các ngưỡng cần lấy từ business impact analysis, service tier, hợp đồng và policy thật. Không tự tạo một con số chung cho mọi service.

### 4.2. Có những rủi ro không được chấp nhận

Một số nghĩa vụ hoặc control có thể là bắt buộc, không được miễn bằng risk acceptance thông thường. Ví dụ, yêu cầu pháp lý, điều khoản hợp đồng, quy định bảo vệ dữ liệu, kiểm soát an toàn hoặc policy cấm rõ ràng. Khi phát hiện loại rủi ro này, cần hỏi đúng Legal/Compliance/Security authority và thực hiện yêu cầu, thay đổi phạm vi hoặc dừng release theo quy trình.

Không dùng câu “Business chấp nhận rủi ro” để hợp thức hóa việc vi phạm nghĩa vụ bắt buộc.

### 4.3. Acceptance phải có giới hạn

Một quyết định tốt xác định:

- Mức rủi ro và hậu quả cụ thể được chấp nhận.
- Service/environment/region/tenant/version nằm trong phạm vi.
- Điều kiện vận hành và guardrail phải duy trì.
- Thời điểm bắt đầu và hết hiệu lực.
- Người theo dõi risk indicator.
- Trigger buộc đánh giá lại hoặc dừng hoạt động.
- Hành động giảm thiểu và ngày hoàn tất.

Không chấp nhận một câu chung chung như “chấp nhận rủi ro vận hành trong giai đoạn đầu” mà không có scope, điều kiện và thời hạn.

## 5. Đánh giá residual risk trước khi trình duyệt

Người chấp nhận cần nhận một hồ sơ đủ rõ để hiểu điều gì còn có thể xảy ra.

### 5.1. Viết risk statement

Một risk statement nên có:

1. **Asset/objective:** service, dữ liệu, workflow hoặc cam kết cần bảo vệ.
2. **Cause/condition:** nguyên nhân hoặc điểm yếu hiện tại.
3. **Risk event:** sự kiện bất lợi có thể xảy ra.
4. **Consequence:** tác động đến người dùng, dữ liệu, uptime, tài chính hoặc nghĩa vụ.
5. **Scope:** môi trường, region, tenant, version và thời gian.

Tránh ghi “rủi ro cao do thiếu test”. Hãy viết sự kiện và hậu quả cụ thể để người phê duyệt hiểu điều họ đang chấp nhận.

### 5.2. Đánh giá likelihood và impact

Likelihood có thể dựa trên:

- Tần suất hoặc lịch sử sự cố.
- Độ phức tạp và số dependency.
- Mức độ kiểm soát đã được kiểm chứng.
- Tình trạng telemetry và khả năng phát hiện.
- Điều kiện tải, failure mode và khả năng tái diễn.

Impact có thể gồm:

- Customer/user impact.
- Service availability và SLO.
- Data loss, corruption, duplication hoặc confidentiality.
- Business operation và revenue.
- Contractual/regulatory obligations.
- Recovery effort, RTO/RPO và blast radius.
- Safety, trust và reputation.

Ghi rõ phương pháp chấm điểm và giả định. Không biến một score thành sự thật khách quan nếu dữ liệu chỉ là ước lượng định tính.

### 5.3. Tính đến hiệu lực của control

Với mỗi control, ghi trạng thái:

- Designed: mới được thiết kế.
- Implemented: đã triển khai.
- Operating: đang vận hành.
- Tested: đã được kiểm tra.
- Effective: evidence cho thấy giảm likelihood/impact như dự kiến.

Một runbook chưa được diễn tập không thể được xem là control đã chứng minh hiệu quả. Một alert rule chưa kiểm tra routing không bảo đảm on-call sẽ được thông báo.

### 5.4. Ghi uncertainty và evidence gap

Nếu thiếu dữ liệu để định lượng likelihood, RPO hoặc blast radius, ghi rõ uncertainty. Không giảm risk score chỉ vì không có incident history. Thiếu telemetry có thể làm rủi ro lớn hơn vì tổ chức không biết sự cố đã xảy ra hay chưa.

### 5.5. Xác định residual risk và target risk

Ghi rủi ro hiện tại sau control đã có và rủi ro mục tiêu sau remediation. Ví dụ:

| Trạng thái | Mô tả |
|---|---|
| Inherent | Nếu database primary mất, có thể mất transaction và gián đoạn workflow |
| Current | Có asynchronous replica, backup và alert replication lag; chưa diễn tập promote trong partition |
| Residual | Vẫn có khả năng promote replica stale hoặc split brain nếu fencing không được xác minh |
| Target | Fencing test, promotion gate và reconciliation exercise được hoàn tất; residual risk giảm theo evidence |

Không ghi target risk như thể đã đạt khi action còn pending.

## 6. Chọn phương án xử lý trước khi chấp nhận

Risk acceptance chỉ là một trong nhiều phương án. Người đề xuất cần trình bày lựa chọn thay thế và lý do.

| Phương án | Ý nghĩa | Ví dụ |
|---|---|---|
| Avoid | Tránh hoạt động tạo ra rủi ro | Không bật feature hoặc không phát hành service tới khi control đạt |
| Mitigate/Reduce | Giảm likelihood hoặc impact | Thêm alert, giới hạn blast radius, diễn tập restore |
| Transfer/Share | Chuyển giao hoặc chia sẻ một phần tác động qua hợp đồng/bảo hiểm/nhà cung cấp | Hợp đồng support hoặc service agreement; tổ chức vẫn giữ trách nhiệm còn lại |
| Accept | Chấp nhận residual risk trong giới hạn và điều kiện rõ | Cho phép release với degraded mode và remediation deadline |
| Defer | Hoãn quyết định hoặc hoạt động để thu thập thêm bằng chứng | Chờ restore test hoặc security assessment |

Transfer không loại bỏ trách nhiệm của tổ chức. Vendor SLA hoặc bảo hiểm có thể hỗ trợ bồi hoàn/ứng cứu nhưng không tự khôi phục dữ liệu hoặc loại bỏ customer impact.

### 6.1. So sánh các phương án

Hồ sơ nên nêu:

- Chi phí và thời gian của từng phương án.
- Risk reduction dự kiến và evidence hỗ trợ.
- Tác động nếu không phát hành.
- Tác động nếu chấp nhận.
- Tính đảo ngược và khả năng containment.
- Dependency hoặc approval cần thiết.
- Hệ quả pháp lý/hợp đồng nếu có.

Không chỉ trình bày phương án mà nhóm dự án ưa thích. Người chấp nhận cần biết các lựa chọn khả thi và trade-off.

## 7. Điều kiện để chấp nhận residual risk

Một quyết định chấp nhận có trách nhiệm thường cần tất cả các điều kiện sau:

1. Risk statement cụ thể và scope rõ.
2. Evidence về hiện trạng, control đã có và gap còn lại.
3. Likelihood, impact, uncertainty và residual exposure được đánh giá.
4. Các phương án tránh/giảm/chuyển giao/hoãn đã được xem xét.
5. Risk owner được xác định.
6. Người chấp nhận có thẩm quyền đúng mức.
7. Không vi phạm nghĩa vụ bắt buộc hoặc policy cấm waiver.
8. Guardrail, trigger và điều kiện dừng được định nghĩa.
9. Remediation/monitoring owner và deadline được giao.
10. Thời hạn acceptance hoặc lịch review được xác định.
11. Approval và rationale được lưu trong hệ thống có audit.
12. Các bên chịu tác động được thông tin theo policy.

### 7.1. Chấp nhận có điều kiện

Một số trường hợp có thể cho phép release với điều kiện như:

- Chỉ mở cho một cohort/tenant/region giới hạn.
- Tắt feature hoặc operation có rủi ro.
- Giới hạn concurrency/traffic hoặc bật degraded mode.
- Tăng cường monitoring và trực hỗ trợ trong launch window.
- Có rollback/kill switch đã được kiểm tra.
- Hoàn tất remediation trước ngày cụ thể.
- Dừng rollout nếu risk indicator vượt ngưỡng.

Điều kiện phải có cách kiểm tra. Không ghi “monitor closely” nếu không xác định metric, người theo dõi, tần suất và hành động khi ngưỡng bị vượt.

### 7.2. Chấp nhận tạm thời và acceptance không thời hạn

Với gap có thể khắc phục, ưu tiên acceptance có expiry date và remediation deadline. Acceptance không thời hạn chỉ phù hợp nếu policy cho phép, lý do lâu dài được chứng minh và risk owner có trách nhiệm review định kỳ. Không để ngoại lệ tạm thời tự động trở thành permanent exception.

### 7.3. Quyết định không chấp nhận

Người có thẩm quyền có thể từ chối acceptance nếu:

- Residual risk vượt appetite/tolerance hoặc authority limit.
- Hậu quả có thể không thể đảo ngược hoặc chưa định lượng được.
- Thiếu evidence để hiểu phạm vi.
- Control bắt buộc chưa đáp ứng.
- Không có containment, monitoring hoặc recovery path.
- Action owner/deadline không khả thi.
- Xung đột lợi ích hoặc approval không độc lập.

Khi từ chối, cần ghi phương án tiếp theo: remediation, defer, scope reduction hoặc no-go.

## 8. Các ranh giới không được vượt qua

Risk acceptance không phải giấy phép để bỏ qua mọi kiểm soát. Cần kiểm tra rõ:

- Yêu cầu pháp luật hoặc quy định bắt buộc.
- Điều khoản hợp đồng/SLA hoặc cam kết với khách hàng.
- Security policy và data handling restrictions.
- Safety requirement hoặc control cấm miễn trừ.
- Quyền hạn được ủy quyền và giới hạn ngân sách/rủi ro.
- Các yêu cầu bảo vệ dữ liệu, retention và notification.

Nếu chưa rõ một yêu cầu có thể waiver hay không, yêu cầu Legal/Compliance/Security authority xác nhận trước. Không tự chuyển một non-compliance thành residual risk thông thường.

## 9. Quy trình phê duyệt risk acceptance trong ORR

Một quy trình thống nhất giúp quyết định có thể kiểm tra và không bị thất lạc giữa các cuộc họp.

```mermaid
flowchart TD
    A[ORR identifies a gap] --> B[Write risk statement and scope]
    B --> C[Collect evidence and assess residual risk]
    C --> D[Identify mandatory requirements and authority]
    D --> E{Can this risk be accepted?}
    E -->|No / unclear| F[Escalate, remediate or no-go]
    E -->|Yes| G[Compare treatment options]
    G --> H[Prepare conditions, expiry and monitoring]
    H --> I[Submit to authorized risk owner]
    I --> J{Approved within delegation?}
    J -->|No| F
    J -->|Yes| K[Record acceptance and notify owners]
    K --> L[Monitor indicators and complete remediation]
    L --> M{Trigger, expiry or material change?}
    M -->|Yes| N[Reassess and renew, reduce or close]
    M -->|No| L
```

### 9.1. Bước 1 — ghi nhận gap

ORR facilitator ghi criterion ID, trạng thái, evidence và lý do chưa đạt. Không tự đổi FAIL thành N/A hoặc PASS để tránh escalation.

### 9.2. Bước 2 — mô tả rủi ro

Service Owner và domain owner viết risk statement, scope, impact, likelihood và residual risk. Ghi rõ phần chưa biết và giả định.

### 9.3. Bước 3 — xác định yêu cầu bắt buộc

Security, Legal, Compliance, Data Owner hoặc control owner xác nhận liệu gap có thể được chấp nhận hay có yêu cầu không thể waiver.

### 9.4. Bước 4 — so sánh treatment options

Trình bày remediation trước release, scope reduction, mitigation tạm thời, defer hoặc acceptance. Định lượng thời gian và tác động khi có thể.

### 9.5. Bước 5 — xác định thẩm quyền

Đối chiếu risk rating với delegation matrix. Nếu vượt authority limit, chuyển cấp phê duyệt cao hơn. Không chia nhỏ một rủi ro lớn thành nhiều exception nhỏ để né hạn mức.

### 9.6. Bước 6 — trình hồ sơ và ghi quyết định

Người chấp nhận nhận risk package, hỏi lại nếu evidence chưa đủ, rồi approve/reject/return for more information. Ghi actor, role, thời gian, điều kiện, expiry và reference.

### 9.7. Bước 7 — triển khai điều kiện và theo dõi

Action owner thực hiện guardrail và remediation. Control owner cung cấp bằng chứng. Risk owner theo dõi indicator và báo cáo khi điều kiện acceptance không còn đúng.

### 9.8. Bước 8 — đóng hoặc đánh giá lại

Khi remediation hoàn tất, kiểm tra lại control và cập nhật residual risk. Nếu hết hạn hoặc có trigger, risk owner phải xin gia hạn đúng thẩm quyền, giảm scope, dừng hoạt động hoặc đóng exception.

## 10. RACI tham khảo cho quyết định rủi ro

RACI cần được điều chỉnh theo cấu trúc tổ chức và policy.

| Hoạt động | Service Owner | Technical/Control Owner | Risk Authority | Security/Data/Legal | ORR Facilitator |
|---|---|---|---|---|---|
| Xác định gap | A | R | I | C | R |
| Thu thập evidence | A | R | I | C | C |
| Đánh giá kỹ thuật | A | R | I | C | C |
| Đánh giá nghĩa vụ bắt buộc | C | C | I | A/R theo domain | I |
| Đề xuất treatment | A/R | R | C | C | C |
| Chấp nhận trong authority limit | R hoặc A theo delegation | C | A/R | C hoặc A nếu policy yêu cầu | I |
| Theo dõi điều kiện | A | R | I | C | C |
| Đóng exception | A | R | I | C | C |

Trong bảng, `R` là người thực hiện, `A` là người chịu trách nhiệm cuối cùng, `C` là người được tham vấn và `I` là người được thông tin. Không được để nhiều người cùng được hiểu là có quyền phê duyệt cuối cùng nếu policy yêu cầu một authority rõ.

## 11. Hồ sơ trình chấp nhận rủi ro

Người phê duyệt cần một gói thông tin ngắn gọn nhưng đủ căn cứ.

### 11.1. Thành phần hồ sơ

- Risk ID, criterion/gap ID và ngày phát hiện.
- Service, release, environment, region, tenant và data scope.
- Risk statement và business objective bị ảnh hưởng.
- Inherent/current/residual risk cùng phương pháp đánh giá.
- Control đã có, control chưa có và evidence về effectiveness.
- Uncertainty, assumptions và evidence gap.
- Likelihood, impact, blast radius và worst credible outcome.
- Risk appetite/tolerance hoặc policy threshold liên quan.
- Mandatory/legal/contractual check.
- Treatment options và lý do đề xuất acceptance.
- Điều kiện acceptance, guardrail và stop trigger.
- Risk owner, action owner, control owner và approver.
- Expiry date, review cadence và remediation deadline.
- Communication plan và evidence reference.

### 11.2. Trình bày theo quyết định cần đưa ra

Đầu hồ sơ nên nói rõ đang yêu cầu người có thẩm quyền quyết định điều gì: cho phép release một cohort trong 14 ngày, chấp nhận một RPO gap cho một data class, hay chấp nhận một alert coverage gap trong khi có monitoring thay thế. Không buộc người duyệt phải tự tìm quyết định giữa nhiều trang technical notes.

### 11.3. Nêu worst credible outcome

Trình bày hậu quả nghiêm trọng nhưng hợp lý có thể xảy ra, không phóng đại giả định cực đoan và cũng không chỉ nêu kịch bản thuận lợi. Với rủi ro dữ liệu, nêu số lượng/loại transaction có thể ảnh hưởng và cách phát hiện. Với rủi ro availability, nêu operation, duration, region và customer segment.

## 12. Điều kiện, trigger và expiry sau khi chấp nhận

Acceptance phải được quản lý trong suốt thời gian hiệu lực.

### 12.1. Monitoring indicators

Chọn chỉ báo liên hệ trực tiếp với rủi ro:

- SLI/SLO và error budget burn.
- Replication lag, backup freshness và restore readiness.
- Queue oldest age, backlog, DLQ và processing rate.
- Alert coverage, notification delivery và acknowledgement time.
- Capacity headroom, saturation và dependency error.
- Vulnerability exposure hoặc privileged access state.
- Vendor availability, quota và support entitlement.
- Remediation progress và overdue action count.

Mỗi indicator cần owner, dashboard/source, threshold, review cadence và hành động khi vượt ngưỡng.

### 12.2. Trigger đánh giá lại

Đánh giá lại ngay khi:

- Risk indicator vượt guardrail.
- Incident hoặc near miss cho thấy likelihood/impact lớn hơn dự kiến.
- Scope, traffic, tenant, region hoặc data class thay đổi.
- Architecture, dependency hoặc control thay đổi.
- Evidence cho thấy control không hoạt động như giả định.
- Policy, regulation, contract hoặc risk appetite thay đổi.
- Owner hoặc approver thay đổi.
- Acceptance sắp hết hạn hoặc remediation trễ.

### 12.3. Hết hạn và gia hạn

Gia hạn cần cập nhật evidence và đánh giá lại residual risk. Không tự động gia hạn vì action owner chưa hoàn thành. Nếu gia hạn vượt authority limit hoặc tổng thời gian exception dài hơn policy cho phép, cần escalation.

### 12.4. Điều kiện đóng

Có thể đóng risk acceptance khi:

- Remediation hoàn tất và control đã được kiểm chứng.
- Rủi ro không còn tồn tại do scope/architecture thay đổi có kiểm soát.
- Service hoặc feature được retire.
- Rủi ro được chuyển giao hợp lệ và owner mới nhận trách nhiệm.

Ghi evidence đóng, residual risk mới và trạng thái của mọi action còn lại. Không đóng chỉ vì hết ngày expiry.

## 13. Ví dụ: chấp nhận rủi ro restore test chưa hoàn tất

Một service dùng managed database. Backup được cấu hình và provider báo job thành công, nhưng nhóm chưa thực hiện restore exercise trong môi trường có cấu hình gần production.

### 13.1. Risk statement

Do chưa xác minh restore end-to-end, khi database bị hỏng hoặc cần phục hồi sau lỗi vận hành, dữ liệu có thể không khôi phục được trong RTO/RPO đã cam kết, dẫn đến gián đoạn workflow và ảnh hưởng khách hàng.

### 13.2. Evidence và uncertainty

- Backup policy và retention được cấu hình.
- Provider backup job có trạng thái thành công.
- Encryption/access policy đã được kiểm tra.
- Chưa có restore exercise đo thời gian và xác minh consistency.
- Chưa chứng minh được quyền truy cập backup khi production identity provider gặp sự cố.

### 13.3. Treatment options

- Trì hoãn release đến khi restore exercise đạt.
- Thực hiện restore test trong sandbox trước, sau đó test có kiểm soát với dữ liệu đại diện.
- Giới hạn release/cohort và tăng cường monitoring trong thời gian ngắn.
- Chấp nhận tạm thời nếu policy cho phép và Business/Risk Authority hiểu rõ hậu quả.

### 13.4. Điều kiện nếu được chấp nhận

- Acceptance có expiry date ngắn theo policy.
- Backup owner xác minh job/retention hằng ngày.
- Restore exercise có action owner và deadline cụ thể.
- Không mở rộng data volume/tenant trước khi test đạt nếu đó là guardrail đã phê duyệt.
- Có incident runbook và contact provider.
- Nếu backup job lỗi hoặc evidence không còn mới, kích hoạt escalation và xem xét dừng rollout.

Không thể tuyên bố backup/restore control đã PASS chỉ vì exception được chấp nhận. Trạng thái control và risk acceptance phải được lưu riêng.

## 14. Ví dụ: chấp nhận giới hạn capacity trong giai đoạn rollout

Một service đã load test ở mức traffic hiện tại nhưng chưa chứng minh đủ headroom cho peak dự kiến. Business muốn phát hành trước một nhóm tenant giới hạn.

Hồ sơ cần nêu:

- Baseline traffic, peak forecast và load test evidence.
- Bottleneck: CPU, DB connection, queue, provider quota hay network.
- SLI/latency/error rate ở các mức tải.
- Maximum cohort/traffic share được phép.
- Autoscaling limit và downstream capacity.
- Kill switch/rollback và owner trực trong launch window.
- Threshold tự động pause rollout.
- Điều kiện mở rộng cohort và thời hạn hoàn tất capacity test.

Risk owner có thể chấp nhận rollout giới hạn nếu authority policy cho phép và guardrail đo được. Nếu peak demand có thể vượt capacity ngay từ cohort đầu hoặc downstream dependency không có cách bảo vệ, quyết định phù hợp có thể là defer/no-go.

## 15. Ví dụ: rủi ro alert/on-call chưa được kiểm chứng

Service có alert rule cho error rate nhưng chưa diễn tập notification tới primary/secondary on-call. Đây là rủi ro detection/response: sự cố có thể kéo dài vì người chịu trách nhiệm không nhận được cảnh báo.

Trước khi trình acceptance, cần xác minh:

- Alert rule có firing đúng với test event không.
- Routing matrix có đúng service owner không.
- Primary và secondary schedule có người trực không.
- Notification provider có receipt/ack evidence không.
- Runbook mở được với quyền của on-call không.
- Có fallback channel và escalation path không.

Nếu chỉ thiếu bài diễn tập nhưng cấu hình đã được kiểm tra từng phần, có thể đề xuất một acceptance ngắn hạn kèm end-to-end exercise trước ngày cụ thể, nếu policy cho phép. Nếu chưa có on-call owner hoặc alert không route đến ai, đây có thể là gap nghiêm trọng không nên chấp nhận cho production critical.

## 16. Rủi ro liên quan đến nhiều domain

Residual risk thường vượt ranh giới một team. Cần xác định ai có quyền chấp nhận từng loại hậu quả.

| Domain | Ví dụ residual risk | Bên cần tham gia |
|---|---|---|
| Reliability/availability | SLO chưa đạt, failover chưa test, dependency đơn điểm | Service Owner, SRE, Business Risk Owner |
| Data | RPO chưa được chứng minh, reconciliation chưa đầy đủ | Data Owner, DBA, Business Owner |
| Security | Credential scope rộng, patch gap, access review chưa hoàn tất | Security/Risk Authority, System Owner |
| Privacy/compliance | Data flow chưa được đánh giá hoặc retention chưa rõ | Privacy/Legal/Compliance và Data Owner |
| Capacity/performance | Peak load chưa test, provider quota thấp | Service Owner, Platform Owner, Business Owner |
| Vendor/contract | Support entitlement/renewal/exit chưa rõ | Procurement/Legal, Vendor Owner, Service Owner |
| Operations | Runbook thiếu, on-call chưa diễn tập, owner không rõ | Operations Manager, Service Owner, Incident Management |

Một người có thể chấp nhận phần rủi ro vận hành nhưng không có quyền chấp nhận rủi ro pháp lý hoặc privacy. Các approval domain-specific cần được thu thập trước khi quyết định cuối cùng.

## 17. Risk aggregation và rủi ro tích lũy

Nhiều exception nhỏ có thể tạo ra một rủi ro tổng thể lớn. Ví dụ, từng service riêng lẻ có thể chấp nhận thiếu một backup test, nhưng nếu tất cả service critical cùng dùng một backup platform chưa được restore exercise, rủi ro tập trung ở cấp nền tảng.

Khi đánh giá:

- Nhóm các risk record theo shared dependency/failure domain.
- Kiểm tra nhiều exception có cùng control owner hoặc remediation resource không.
- Xem xét tổng exposure theo tenant, region, data class và business process.
- Tránh chia một rủi ro thành nhiều ticket nhỏ để nằm dưới approval threshold.
- Escalate khi cumulative exposure vượt appetite dù từng exception riêng lẻ nằm trong hạn mức.

Risk register cần hỗ trợ liên kết service risk với platform/enterprise risk, không chỉ lưu từng ticket độc lập.

## 18. Audit trail và bằng chứng của quyết định

Một quyết định acceptance cần có thể tái dựng sau nhiều tháng hoặc khi owner thay đổi.

### 18.1. Những gì phải lưu

- Risk ID và liên kết ORR criterion/gap.
- Risk statement, scope và assessment version.
- Evidence references và giới hạn.
- Control hiện có và residual risk.
- Các phương án treatment đã xem xét.
- Risk appetite/tolerance và authority reference.
- Người đề xuất, reviewer, approver và role tại thời điểm quyết định.
- Decision: accept/reject/defer/return.
- Điều kiện, guardrail, expiry, review date và remediation deadline.
- Thông báo đến các owner/stakeholder.
- Lịch sử reassessment, extension, escalation và closure.

### 18.2. Integrity và access control

Lưu quyết định trong hệ thống risk/exception/change management được tổ chức phê duyệt. Giới hạn quyền sửa/xóa, giữ lịch sử version và liên kết evidence có RBAC. Không lưu secret, token hoặc dữ liệu nhạy cảm không cần thiết trong risk record.

### 18.3. Miệng đồng ý không đủ

Nếu quyết định được đưa ra trong incident bridge hoặc cuộc họp khẩn cấp, ghi nhận actor, thời điểm, rationale và authority basis ngay khi có thể. Sau đó hoàn thiện hồ sơ chính thức theo policy. Không giả định một câu “ok, cứ làm” trong chat là approval đầy đủ cho mọi hành động.

## 19. Mẫu risk acceptance record

```yaml
risk_acceptance:
  risk_id: RISK-ORR-[identifier]
  related_service: "[service name]"
  related_criterion: "[ORR criterion ID]"
  release: "[release/version]"
  scope:
    environments: [production]
    regions: ["[approved regions]"]
    tenants_or_cohorts: ["[approved scope]"]
  risk_statement:
    cause: "[condition/control gap]"
    event: "[what may happen]"
    consequence: "[service/data/business impact]"
  assessment:
    inherent_level: "[method and rating]"
    current_controls:
      - "[implemented and evidenced control]"
    residual_level: "[method and rating]"
    uncertainty: ["[known evidence limitation]"]
    worst_credible_outcome: "[credible impact]"
  treatment:
    options_considered:
      - avoid: "[option and consequence]"
      - mitigate: "[option and residual effect]"
      - transfer_or_share: "[option and remaining responsibility]"
      - defer: "[option and delivery impact]"
    proposed: accept_with_conditions
  acceptance:
    status: pending  # accepted | rejected | deferred | expired | closed
    risk_owner: "[role/team]"
    authorized_by: "[authorized role/identity]"
    authority_reference: "[delegation/policy reference]"
    decision_at: "[UTC timestamp]"
    expires_at: "[UTC timestamp]"
    rationale: "[why this residual risk is within approved tolerance]"
    conditions:
      - "[guardrail or scope limitation]"
    stop_triggers:
      - "[measurable trigger and required response]"
  actions:
    - id: ACT-001
      description: "[remediation]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      evidence_required: "[verification]"
      status: open
  monitoring:
    indicator: "[metric/dashboard/source]"
    threshold: "[approved threshold]"
    review_cadence: "[cadence]"
    reviewer: "[risk owner/delegate]"
  evidence:
    - "[restricted evidence reference]"
  reassessment_triggers:
    - "[incident, scope change, control failure or expiry]"
```

Đây là mẫu metadata tham khảo, không phải schema của một risk management platform cụ thể. Thay rating, role, approval state và field bằng taxonomy/policy chính thức. Không điền `accepted` trước khi approval có thẩm quyền thực sự được ghi nhận.

## 20. Mẫu agenda cho buổi risk acceptance review

1. Nêu quyết định cần đưa ra và thời điểm cần quyết định.
2. Xác nhận service, release, scope và ORR criterion liên quan.
3. Trình bày risk statement và business impact.
4. Xem evidence, controls hiện tại, uncertainty và residual rating.
5. Xác nhận nghĩa vụ bắt buộc và giới hạn waiver.
6. So sánh treatment options và khuyến nghị.
7. Xác định risk owner, authority và independent review cần thiết.
8. Chốt điều kiện, monitoring, expiry, action owner và deadline.
9. Approve/reject/defer hoặc yêu cầu bổ sung evidence.
10. Ghi decision record và thông báo stakeholder.

Buổi review không nên chỉ là việc ký vào danh sách exception. Người phê duyệt cần có cơ hội hỏi về giả định, hậu quả, phạm vi và phương án thay thế.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Technical lead tự chấp nhận mọi rủi ro | Quyết định vượt authority và business accountability | Xác định risk owner/authority theo delegation |
| Không có risk owner | Không ai theo dõi hậu quả và remediation | Gán owner trước khi trình duyệt |
| Chỉ nêu risk score | Người duyệt không hiểu sự kiện/hậu quả | Viết risk statement, scope và worst credible outcome |
| Tính control chưa triển khai là đã có | Đánh giá residual risk thấp giả tạo | Phân biệt designed/implemented/operating/tested/effective |
| Chấp nhận không thời hạn | Exception trở thành trạng thái vĩnh viễn | Expiry, review cadence và remediation deadline |
| Không nêu phương án khác | Người duyệt không thể so sánh trade-off | Trình bày avoid/mitigate/transfer/defer/accept |
| Dùng acceptance để bỏ qua nghĩa vụ bắt buộc | Tạo non-compliance | Xác minh Legal/Compliance/Security trước |
| Chia nhỏ risk để né hạn mức | Cumulative risk vượt appetite | Aggregate theo shared dependency và failure domain |
| Approval bằng chat không có record | Không thể audit hoặc xác minh authority | Lưu decision record chính thức |
| Không có trigger/monitoring | Không biết khi nào acceptance không còn an toàn | Indicator, threshold, owner và stop trigger |
| Gia hạn tự động vì remediation trễ | Kéo dài exposure không được đánh giá lại | Reassess và xin approval mới đúng cấp |
| Đóng risk khi hết hạn | Rủi ro vẫn tồn tại nhưng mất theo dõi | Revoke acceptance, remediate hoặc escalate khi expiry |

## 22. Checklist ORR cho thẩm quyền chấp nhận residual risk

Reviewer cần xác nhận:

1. Mỗi gap có risk statement mô tả cause, event, consequence và scope.
2. Inherent/current/residual risk được phân biệt và có phương pháp đánh giá.
3. Control được tính đến có trạng thái/evidence chứng minh đang hoạt động.
4. Uncertainty, evidence gap và worst credible outcome được nêu.
5. Risk owner và control/action owners được xác định riêng.
6. Authority/delegation matrix có role và hạn mức phù hợp.
7. Người phê duyệt có quyền đối với loại rủi ro và scope cụ thể.
8. Independent/security/data/legal review được thực hiện khi policy yêu cầu.
9. Nghĩa vụ pháp lý, hợp đồng và control bắt buộc không bị waiver sai cách.
10. Các phương án avoid, mitigate, transfer/share, defer và accept đã được cân nhắc.
11. Acceptance có scope, điều kiện, guardrail, expiry và reassessment trigger.
12. Monitoring indicator, threshold, owner và response được xác định.
13. Remediation action có owner, deadline và evidence cần đạt.
14. Cumulative risk/shared dependency được xem xét ở cấp platform/service portfolio.
15. Approval, rationale và authority reference được lưu trong hệ thống audit được.
16. Quy trình gia hạn, từ chối, escalation và đóng acceptance được định nghĩa.
17. Stakeholder cần biết về risk được thông báo theo policy.

Các thiếu sót có thể chặn quyết định gồm: không xác định được người có thẩm quyền; risk vượt delegation limit; thiếu evidence để hiểu residual exposure; acceptance có thể vi phạm nghĩa vụ bắt buộc; không có guardrail/monitoring; hoặc không có owner và thời hạn xử lý. Khi đó cần escalation, remediation, scope reduction hoặc no-go theo governance của tổ chức.

## 23. Tiêu chí hoàn thành

Một quyết định chấp nhận residual risk đủ rõ và có thể kiểm tra khi reviewer độc lập trả lời được:

- Rủi ro cụ thể nào còn tồn tại và ảnh hưởng đến mục tiêu nào?
- Control nào đã được triển khai/kiểm chứng, phần nào còn thiếu?
- Likelihood, impact, uncertainty và worst credible outcome là gì?
- Risk owner là ai và người nào có quyền chấp nhận theo delegation?
- Rủi ro có nằm trong appetite/tolerance và có nghĩa vụ nào không thể waiver không?
- Các phương án xử lý đã được so sánh như thế nào?
- Điều kiện, scope, guardrail, expiry và stop trigger là gì?
- Ai theo dõi indicator, remediation và ngày review?
- Approval và evidence được lưu ở đâu?
- Điều gì sẽ khiến acceptance bị thu hồi, đánh giá lại hoặc đóng?

Chấp nhận rủi ro còn lại là một quyết định quản trị có trách nhiệm, không phải thao tác đổi trạng thái checklist. Khi đúng risk owner và đúng cấp thẩm quyền hiểu rõ evidence, hậu quả, giới hạn, thời hạn và điều kiện theo dõi, tổ chức có thể đưa ra quyết định release minh bạch, giữ trách nhiệm rõ ràng và tiếp tục giảm rủi ro trong suốt vòng đời vận hành production.
