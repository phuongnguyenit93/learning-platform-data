# Xử lý trường hợp thiếu bằng chứng hoặc các bên chưa thống nhất

Operational Readiness Review (ORR) thường có nhiều nhóm tham gia: service owner, development, SRE/operations, security, data, platform, support và business owner. Mỗi nhóm nhìn dịch vụ từ một trách nhiệm khác nhau. Có thể nhóm phát triển cho rằng một luồng đã được kiểm thử, nhóm vận hành chưa có bằng chứng restore, security chưa xác nhận quyền production, còn business owner tin rằng rủi ro có thể chấp nhận vì release đang gần tới hạn. Nếu thiếu bằng chứng hoặc các bên chưa thống nhất, cuộc review dễ biến thành tranh luận dựa trên cảm nhận, áp lực tiến độ hoặc chức danh.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, mục tiêu là đánh giá mức sẵn sàng vận hành của dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Quyết định triển khai và bàn giao cần dựa trên bằng chứng có thể kiểm tra, mức rủi ro còn lại và thẩm quyền chấp nhận rủi ro. Khi dữ liệu chưa đủ hoặc ý kiến khác nhau, tổ chức cần một quy trình minh bạch để làm rõ điều đã biết, điều chưa biết, quyết định nào đang được đề nghị và ai có quyền quyết định.

Bài học này hướng dẫn cách nhận diện và phân loại evidence gap, đánh giá nguồn gốc và độ tin cậy của bằng chứng, lựa chọn bằng chứng thay thế, điều phối bất đồng, ghi nhận ý kiến thiểu số, xác định decision rights, quản lý residual risk và đưa ra Go/No-go/Conditional Go. Mục tiêu là giúp ORR tiếp tục dựa trên dữ kiện ngay cả khi thông tin chưa hoàn chỉnh hoặc các bên chưa đồng thuận.

## 1. Nguyên tắc xử lý thiếu bằng chứng và bất đồng

Một quyết định readiness có chất lượng phải phân biệt được sự kiện đã xác nhận, giả thuyết, giả định, đánh giá chuyên môn và quyết định chấp nhận rủi ro. Khi các loại thông tin này bị trộn lẫn, người tham gia có thể hiểu một nhận định là sự thật hoặc hiểu việc không nhìn thấy lỗi là bằng chứng hệ thống an toàn.

### Các nguyên tắc nền tảng

- **Minh bạch:** nói rõ bằng chứng hiện có, bằng chứng còn thiếu, giới hạn và giả định.
- **Truy xuất:** mỗi kết luận quan trọng cần liên kết tới nguồn, thời điểm, phạm vi và người xác minh.
- **Tương xứng với rủi ro:** yêu cầu bằng chứng sâu hơn cho rủi ro có impact lớn, khó đảo ngược hoặc ảnh hưởng dữ liệu/bảo mật.
- **Không suy diễn:** thiếu bằng chứng không đồng nghĩa hệ thống thất bại, nhưng cũng không thể coi là đã đạt.
- **Tách chuyên môn và thẩm quyền:** người có chuyên môn giải thích rủi ro; người có thẩm quyền quyết định có chấp nhận rủi ro đó hay không.
- **Ghi nhận bất đồng:** không ép các bên đồng ý giả tạo hoặc xóa ý kiến khác biệt khỏi biên bản.
- **Quyết định có điều kiện:** nếu policy cho phép, giới hạn phạm vi, thời hạn và guardrail phải được ghi rõ.
- **Theo dõi tới kết quả:** action, exception và risk acceptance cần owner, deadline hoặc expiry, cùng bằng chứng đóng.

### Không biến sự im lặng thành đồng thuận

Việc một nhóm không phản hồi hoặc không tham gia cuộc họp không có nghĩa nhóm đó đã phê duyệt. Với kiểm soát thuộc trách nhiệm của security, data hoặc operations, cần có xác nhận từ vai trò được chỉ định hoặc quy trình thay thế đã được policy cho phép.

### Không dùng áp lực lịch phát hành làm bằng chứng

Các lý do như đã đặt lịch release, đã thông báo khách hàng hoặc đã tiêu tốn nhiều công sức không chứng minh tiêu chí kỹ thuật đã đạt. Chúng có thể là đầu vào để cân nhắc chi phí trì hoãn, nhưng phải được xem cùng mức độ và khả năng kiểm soát rủi ro.

## 2. Phân biệt evidence gap, defect, assumption và risk acceptance

Những trạng thái này cần được ghi riêng vì chúng dẫn tới cách xử lý khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Evidence gap | Chưa có đủ bằng chứng để xác nhận một tiêu chí | Có backup job nhưng chưa có restore report |
| Defect/failure | Bằng chứng cho thấy tiêu chí không đạt | Restore exercise vượt RTO đã phê duyệt |
| Assumption | Điều đang được giả định nhưng chưa xác minh đầy đủ | Vendor quota được cho là đủ cho peak traffic |
| Disagreement | Các bên diễn giải bằng chứng hoặc mức rủi ro khác nhau | SRE đánh giá alert chưa actionable, service team cho rằng đủ |
| Residual risk | Rủi ro còn lại sau các kiểm soát hiện có | Một dependency critical chưa có fallback |
| Risk acceptance | Quyết định có thẩm quyền chấp nhận residual risk trong điều kiện xác định | Cho phép rollout giới hạn trong khi hoàn thiện fallback |

### Evidence gap không tự động là defect

Nếu chưa chạy restore test, chưa thể kết luận restore thất bại. Tuy nhiên, cũng chưa thể kết luận khả năng phục hồi đã được chứng minh. Trạng thái phù hợp là chưa xác minh hoặc blocked, kèm theo mức rủi ro và kế hoạch thu thập bằng chứng.

### Defect không thể được đổi tên thành gap để tránh gate

Nếu test cho thấy dữ liệu sai hoặc recovery vượt giới hạn, đây là kết quả không đạt. Cần ghi defect/finding, impact, mitigation và quyết định xử lý. Việc thiếu một cách diễn đạt thống nhất không làm thay đổi kết quả kỹ thuật.

### Assumption phải có owner và thời hạn

Nếu quyết định tạm dựa trên một giả định, ghi:

- Nội dung giả định.
- Lý do hiện tại phải dùng giả định.
- Bằng chứng cần thu thập để xác minh.
- Người chịu trách nhiệm.
- Thời điểm phải xác minh.
- Rủi ro nếu giả định sai.
- Hành động bảo vệ trong thời gian chờ.

Không để assumption không có ngày hết hạn tồn tại như một sự thật đã được xác nhận.

## 3. Phân loại evidence gap theo mức độ ảnh hưởng

Không phải khoảng trống bằng chứng nào cũng có cùng mức nghiêm trọng. Cần xác định tiêu chí bị ảnh hưởng, rủi ro liên quan và hậu quả nếu kết luận sai.

### Nhóm gap thường gặp

- **Coverage gap:** một hành trình, dependency hoặc failure mode chưa được kiểm tra.
- **Quality gap:** bằng chứng có nhưng không đủ chi tiết, không tái lập hoặc không đáng tin.
- **Freshness gap:** bằng chứng cũ, được tạo trước thay đổi quan trọng.
- **Scope gap:** bằng chứng đúng nhưng áp dụng cho environment, region, tenant hoặc version khác.
- **Provenance gap:** không xác định được nguồn, người tạo hoặc cách tạo.
- **Access gap:** người review không thể truy cập hoặc xác minh nguồn.
- **Measurement gap:** thiếu metric, baseline hoặc cách đo phù hợp.
- **Ownership gap:** không có người chịu trách nhiệm cung cấp hoặc xác nhận.
- **Independence gap:** kết luận chỉ dựa trên người thực hiện tự xác nhận trong trường hợp cần review độc lập.
- **Decision gap:** có finding nhưng chưa có người quyết định cách xử lý.

### Xếp hạng theo rủi ro

| Mức | Đặc điểm | Hướng xử lý |
|---|---|---|
| Critical | Gap liên quan dữ liệu, security, business journey hoặc recovery có impact nghiêm trọng; không có kiểm soát thay thế đáng tin | Dừng gate liên quan, bổ sung bằng chứng hoặc xử lý trước Go |
| High | Có thể làm SLO, support hoặc khả năng phục hồi không đạt | Có owner, thời hạn ngắn, mitigation và review có thẩm quyền |
| Medium | Ảnh hưởng giới hạn, có thể phát hiện và xử lý trong phạm vi kiểm soát | Kế hoạch khắc phục, monitoring và điều kiện review |
| Low | Thiếu sót ít ảnh hưởng tới quyết định readiness | Bổ sung theo backlog có owner |

Mức phân loại phải theo risk policy của tổ chức. Không hạ một gap về data integrity hoặc security chỉ vì hiện chưa có incident.

### Xem xét khả năng phát hiện

Một rủi ro có impact lớn nhưng được phát hiện ngay và có biện pháp tự động giảm thiểu có thể khác với rủi ro cùng impact nhưng không có telemetry. Đánh giá cần xem cả likelihood, impact, detectability, blast radius và recoverability.

## 4. Đánh giá chất lượng và độ phù hợp của bằng chứng

Evidence phải hỗ trợ đúng kết luận cần đưa ra. Một report có thật nhưng không đúng service/version hoặc không bao phủ điều kiện quan trọng vẫn có thể không phù hợp.

### Nguồn gốc (provenance)

Xác minh:

- Hệ thống hoặc người tạo bằng chứng.
- Thời điểm tạo và khoảng thời gian được quan sát.
- Service, component, environment, region và version.
- Phương pháp thu thập hoặc test.
- Người thực hiện và reviewer.
- Cách dữ liệu được lưu, biến đổi hoặc tổng hợp.
- Link tới nguồn gốc và quyền truy cập.

### Tính toàn vẹn

Kiểm tra:

- Record có bị sửa sau khi tạo không?
- Có audit trail hoặc version history không?
- Report có liên kết tới run ID, commit, artifact hoặc change ID không?
- Có thể xác minh chữ ký, checksum hoặc nguồn hệ thống khi cần không?
- Bằng chứng có được lưu ở nơi có quyền truy cập và retention phù hợp không?

Không cần áp dụng một cơ chế mật mã phức tạp cho mọi screenshot. Mức bảo vệ cần tương xứng với rủi ro và yêu cầu audit.

### Tính đầy đủ và tính đại diện

Hỏi:

- Bằng chứng có bao phủ đúng hành trình hoặc failure mode không?
- Workload, data volume và thời gian test có đại diện không?
- Có bao gồm peak/burst hoặc điều kiện dependency suy giảm không?
- Có đo cả kết quả kỹ thuật lẫn business outcome không?
- Có ghi các giới hạn hoặc bước chưa thực hiện không?

### Tính mới (freshness)

Bằng chứng có thể mất hiệu lực sau:

- Release hoặc thay đổi config.
- Schema/database migration.
- Thay đổi IAM, network, certificate hoặc secret.
- Thay đổi vendor API, quota hoặc region.
- Thay đổi traffic, capacity hoặc topology.
- Incident hoặc exercise làm lộ failure mode mới.

Không có một thời hạn chung cho mọi evidence. Owner cần xác định freshness window theo tốc độ thay đổi, criticality và policy. Với một cấu hình ít thay đổi, report cũ có thể vẫn phù hợp; với quyền production hoặc quota biến động, cần xác minh gần thời điểm quyết định hơn.

### Độ độc lập

Với tiêu chí có rủi ro cao, cân nhắc reviewer độc lập với người tạo hoặc thực hiện test. Độc lập không nhất thiết là một bộ phận khác hoàn toàn; cần tránh xung đột lợi ích và bảo đảm người review có năng lực để kiểm tra.

## 5. Chọn bằng chứng thay thế khi không thể thu thập bằng chứng lý tưởng

Đôi khi không thể thực hiện đúng test mong muốn trước thời điểm ORR vì vendor không có sandbox, môi trường DR chưa sẵn sàng hoặc một exercise có blast radius lớn. Có thể xem xét bằng chứng thay thế nếu nó hỗ trợ được kết luận với giới hạn rõ ràng.

### Ví dụ bằng chứng thay thế

| Bằng chứng lý tưởng | Bằng chứng thay thế có thể xem xét | Giới hạn cần ghi |
|---|---|---|
| Full restore exercise | Restore test gần nhất, backup verification và kiến trúc recovery review | Không chứng minh thời gian/behavior của lần restore hiện tại |
| Production failover exercise | Staging failover trên topology tương đương, kèm production config review | Khác biệt môi trường và capacity |
| Vendor failure test | Contract/SLA, status history, synthetic checks và tabletop exercise | Không chứng minh behavior khi outage thực tế |
| Live on-call page exercise | Paging test trong test schedule và acknowledgement record | Không chứng minh xử lý incident thực tế |
| Full peak load test | Load test theo profile hiệu chỉnh và capacity model | Giả định về traffic và môi trường |
| Security penetration test mới | Assessment gần nhất, scan hiện tại và change-impact review | Không thay thế test khi attack surface đã đổi |

### Tiêu chí chấp nhận evidence thay thế

- Có liên quan trực tiếp tới criterion.
- Phạm vi và khác biệt được ghi rõ.
- Nguồn đáng tin cậy và có thể truy xuất.
- Rủi ro còn lại được định lượng hoặc mô tả.
- Có người chuyên môn review.
- Có mitigation trong thời gian chưa có bằng chứng đầy đủ.
- Có kế hoạch và hạn thực hiện kiểm chứng còn thiếu.

### Không dùng tài liệu quảng bá làm bằng chứng kiểm soát nội bộ

Vendor brochure, kiến trúc tham khảo hoặc trang marketing có thể cung cấp bối cảnh nhưng không chứng minh cấu hình account của tổ chức, quyền đã được cấp hoặc recovery đã được thử. Cần phân biệt tài liệu mô tả khả năng sản phẩm với bằng chứng cho cách tổ chức đang sử dụng sản phẩm.

### Khi không có bằng chứng thay thế đủ tin cậy

Ghi rõ gap và không suy ra pass. Tùy mức rủi ro, quyết định có thể là:

- Hoãn gate hoặc release.
- Giới hạn phạm vi rollout.
- Bổ sung guardrail và tăng monitoring.
- Chuyển sang phương án kiến trúc khác.
- Xin risk acceptance đúng thẩm quyền nếu policy cho phép.

## 6. Tổ chức evidence gap register

Evidence gap cần được theo dõi như một record có thể giao việc và review, thay vì chỉ ghi một dòng trong biên bản họp.

### Trường thông tin

- Gap ID.
- ORR item/criterion/risk liên quan.
- Mô tả bằng chứng còn thiếu hoặc không phù hợp.
- Loại gap: coverage, quality, freshness, scope, provenance, access, measurement, ownership hoặc decision.
- Criticality và impact.
- Evidence hiện có và giới hạn.
- Evidence cần thu thập.
- Owner và collaborator.
- Due date.
- Mitigation tạm thời.
- Status và blocker.
- Reviewer/approver.
- Quyết định và link tới action.
- Ngày review tiếp theo.

### Trạng thái tham khảo

- Open: đã xác nhận gap.
- Investigating: đang làm rõ nguyên nhân hoặc phạm vi.
- Evidence Requested: đã yêu cầu nguồn hoặc test.
- Evidence Received: đã có dữ liệu, chờ review.
- Accepted Alternative: bằng chứng thay thế được chấp nhận có điều kiện.
- Blocked: chưa thể thu thập do dependency hoặc quyền.
- Risk Accepted: residual risk được chấp nhận theo thẩm quyền.
- Resolved: evidence đủ và reviewer xác nhận.
- Closed: record đã được đóng và liên kết tới quyết định.

Không chuyển từ Evidence Received sang Resolved chỉ vì file đã được upload. Reviewer phải xác nhận bằng chứng phù hợp với criterion.

### Ví dụ gap record

~~~yaml
evidence_gap:
  id: "GAP-ORR-REC-004"
  criterion_id: "REC-DB-RESTORE-01"
  risk_id: "R-DATA-RECOVERY-01"
  type: "coverage"
  description: "Chưa có restore exercise cho database version hiện tại"
  existing_evidence:
    - "Backup job success report"
  missing_evidence:
    - "Restore completion record"
    - "Data integrity validation"
    - "Measured recovery duration"
  impact: "high"
  owner: "database-service-owner"
  due_date: "2026-12-10"
  mitigation: "Không thay đổi backup policy; tăng giám sát backup và giữ recovery specialist sẵn sàng"
  status: "open"
  reviewer: "recovery-reviewer"
~~~

Các ID và ngày trong ví dụ chỉ minh họa. Record thực tế phải liên kết tới hệ thống quản lý công việc và evidence repository đang được tổ chức sử dụng.

## 7. Xác định ai có quyền quyết định

Bất đồng thường kéo dài khi không rõ ai có quyền kết luận một tiêu chí đã đạt, ai có thể chấp nhận rủi ro và ai có quyền cho phép production rollout.

### Các loại quyết định

- **Technical finding:** bằng chứng có đáp ứng tiêu chí kỹ thuật hay không.
- **Operational readiness:** đội vận hành có thể giám sát, hỗ trợ và phục hồi hay không.
- **Security/data approval:** kiểm soát bảo mật, quyền và dữ liệu có đạt yêu cầu bắt buộc không.
- **Business risk acceptance:** tổ chức có chấp nhận hậu quả còn lại hay không.
- **Release go/no-go:** có cho phép triển khai theo phạm vi và điều kiện đã xác định hay không.

Một người có thể giữ nhiều vai trò theo quy mô tổ chức, nhưng các thẩm quyền cần được ghi rõ và không được vượt qua policy bắt buộc.

### Ma trận trách nhiệm tham khảo

| Vai trò | Trách nhiệm trong ORR |
|---|---|
| Service owner | Chịu trách nhiệm readiness tổng thể, scope, owner và action |
| Technical/domain owner | Xác nhận thiết kế, test, failure mode và evidence chuyên môn |
| SRE/operations reviewer | Đánh giá SLI/SLO, alert, runbook, capacity và recovery |
| Security/data reviewer | Xác nhận control thuộc domain và nêu điều kiện bắt buộc |
| Business owner | Giải thích impact, tolerance và ưu tiên nghiệp vụ |
| Risk owner | Đánh giá và chấp nhận residual risk trong phạm vi thẩm quyền |
| ORR chair | Điều phối review, bảo đảm ý kiến và evidence được ghi nhận |
| Release authority | Ra quyết định go/no-go theo policy |

### Thẩm quyền không thay thế bằng chứng

Một lãnh đạo có thể có quyền chấp nhận rủi ro kinh doanh, nhưng không thể biến một test thất bại thành pass. Người ra quyết định có thể chấp nhận residual risk nếu policy cho phép; kết quả kỹ thuật và ngoại lệ vẫn phải được ghi đúng trạng thái.

### Hard gate và quyền phủ quyết

Một số tổ chức quy định các điều kiện không thể được miễn trừ bởi ORR thông thường, ví dụ:

- Vi phạm pháp lý hoặc nghĩa vụ bảo mật bắt buộc.
- Không có biện pháp bảo vệ dữ liệu tối thiểu.
- Không thể kiểm soát quyền truy cập đặc quyền.
- Không có khả năng khôi phục dữ liệu critical theo policy.

Xác định trước các hard gate và vai trò có quyền dừng release. Không đợi tới lúc bất đồng mới tranh luận về thẩm quyền.

## 8. Phân biệt bất đồng về dữ kiện và bất đồng về mức chấp nhận rủi ro

Hai loại bất đồng này cần cách giải quyết khác nhau.

### Bất đồng về dữ kiện

Ví dụ:

- Nhóm phát triển cho rằng latency p95 đạt mục tiêu.
- SRE cho rằng dashboard đang lọc mất một region.
- Hai nhóm dùng khoảng thời gian hoặc traffic sample khác nhau.

Cách xử lý:

1. Xác định câu hỏi cụ thể đang bất đồng.
2. Chuẩn hóa metric, query, timeframe và scope.
3. Kiểm tra nguồn dữ liệu và cách tổng hợp.
4. Chạy lại query/test nếu cần.
5. Nhờ reviewer độc lập xác nhận.
6. Ghi kết luận cùng evidence reference.

Không bỏ phiếu để quyết định một metric có đúng hay không.

### Bất đồng về diễn giải kỹ thuật

Ví dụ, một nhóm cho rằng retry giúp tăng khả năng thành công, nhóm khác lo retry amplification gây quá tải dependency.

Cách xử lý:

- Ghi các giả thuyết và điều kiện mỗi bên đang giả định.
- Xác định failure mode có thể phân biệt hai giả thuyết.
- Chạy test hoặc mô phỏng có kiểm soát.
- So sánh kết quả với SLO, quota và capacity.
- Ghi residual uncertainty nếu chưa thể kết luận.

### Bất đồng về risk appetite

Ví dụ, business owner chấp nhận rollout giới hạn với một gap medium, trong khi operations muốn hoãn vì thiếu thời gian diễn tập.

Đây không còn là tranh luận về dữ kiện đơn thuần. Cần:

- Xác nhận dữ kiện và giới hạn đã thống nhất.
- Mô tả các phương án và hậu quả.
- Xác định ai có quyền chấp nhận rủi ro.
- Ghi điều kiện, guardrail, thời hạn và trigger dừng.
- Để lại ý kiến khác biệt nếu chưa đồng thuận.

Không yêu cầu chuyên gia kỹ thuật rút lại đánh giá chuyên môn chỉ vì người có thẩm quyền chọn một phương án kinh doanh.

## 9. Quy trình điều phối bất đồng trong ORR

Facilitator cần giữ cuộc trao đổi tập trung vào câu hỏi, evidence, risk và decision. Một quy trình rõ giúp tránh tranh luận vòng quanh hoặc chuyển thành xung đột cá nhân.

### Bước 1: Phát biểu câu hỏi quyết định

Viết câu hỏi trung lập, ví dụ:

- Bằng chứng hiện có có chứng minh restore đạt RTO/RPO không?
- Alert có phát hiện payment degradation trước khi SLO bị vi phạm không?
- Có thể mở rộng canary khi dependency quota chưa được xác minh không?

Tránh câu hỏi dẫn dắt như “Tại sao team X chưa làm tốt?”.

### Bước 2: Tách dữ kiện, giả định và quan điểm

Facilitator lập ba nhóm:

- Facts: sự kiện có nguồn xác nhận.
- Assumptions: điều đang được giả định.
- Opinions/interpretations: nhận định chuyên môn hoặc đánh giá.

Ghi nguồn và mức độ chắc chắn cho từng fact. Đánh dấu rõ điều chưa được xác minh.

### Bước 3: Cho mỗi bên trình bày lập luận

Yêu cầu mỗi bên nêu:

- Kết luận đang đề xuất.
- Evidence hỗ trợ.
- Giả định sử dụng.
- Rủi ro nếu kết luận sai.
- Bằng chứng nào có thể làm họ thay đổi nhận định.

Điều cuối giúp biến bất đồng thành câu hỏi có thể kiểm tra.

### Bước 4: Xác định cách phân giải

Chọn một hoặc nhiều cách:

- Truy vấn lại nguồn dữ liệu.
- Chạy test bổ sung.
- Review bởi chuyên gia độc lập.
- Thực hiện tabletop hoặc exercise.
- Đọc lại contract/policy có hiệu lực.
- Thu thập thêm bằng chứng từ vendor.
- Giới hạn rollout để thu thập dữ liệu an toàn.

### Bước 5: Đưa ra kết luận hoặc ghi nhận chưa thể kết luận

Nếu evidence đủ, ghi kết luận và căn cứ. Nếu chưa đủ, ghi trạng thái unresolved, owner, deadline và decision path. Không ép một câu trả lời có/không khi dữ kiện chưa hỗ trợ.

### Bước 6: Ghi quyết định và dissent

Ghi ai quyết định, ai review, điều kiện và ý kiến còn khác biệt. Người bất đồng có thể xác nhận biên bản phản ánh đúng lập luận của họ mà không nhất thiết đồng ý với quyết định cuối.

## 10. Sử dụng risk framing để so sánh phương án

Khi không thể có một lựa chọn hoàn hảo, hãy so sánh các phương án theo rủi ro, lợi ích, khả năng phát hiện và khả năng đảo ngược.

### Các phương án thường gặp

- Go theo phạm vi đầy đủ.
- No-go và hoàn tất bằng chứng còn thiếu.
- Conditional go với canary/phased rollout.
- Tắt hoặc giới hạn capability có rủi ro.
- Dùng fallback hoặc degraded mode.
- Hoãn một phần chức năng.
- Chấp nhận residual risk có thời hạn.
- Thay đổi kiến trúc hoặc dependency.

### Bảng so sánh quyết định

| Phương án | Lợi ích | Rủi ro/chi phí | Điều kiện cần |
|---|---|---|---|
| Go đầy đủ | Đáp ứng lịch phát hành và đầy đủ chức năng | Phạm vi tác động lớn nếu giả định sai | Tất cả gate đạt hoặc risk được chấp nhận đúng thẩm quyền |
| No-go | Có thời gian xử lý gap | Trễ release và chi phí cơ hội | Kế hoạch khắc phục và ngày review |
| Conditional go | Thu thập dữ liệu với blast radius giới hạn | Cần giám sát và có thể rollback | Canary, guardrail, owner, stop condition |
| Disable capability | Giảm rủi ro của luồng chưa sẵn sàng | Mất một phần chức năng | Feature flag, communication và test |
| Alternative evidence | Có thể ra quyết định sớm hơn | Độ tin cậy thấp hơn test lý tưởng | Rationale, limitation và residual risk |

### Đánh giá khả năng đảo ngược

Ưu tiên cách tiếp cận có thể dừng hoặc quay lại an toàn khi uncertainty cao. Nhưng không mặc định mọi rollout nhỏ đều an toàn: migration dữ liệu, side effect bên ngoài hoặc cấp quyền rộng có thể không đảo ngược dù traffic canary nhỏ.

## 11. Thiết kế Conditional Go có kiểm soát

Conditional Go chỉ phù hợp khi policy cho phép, residual risk được giới hạn và có khả năng dừng trước khi tác động vượt ngưỡng.

### Thành phần bắt buộc

- Phạm vi rollout: percentage, tenant, region hoặc capability.
- Rủi ro cụ thể được chấp nhận.
- Evidence hiện có và evidence còn thiếu.
- Guardrail kỹ thuật và vận hành.
- Metric/alert cần theo dõi.
- Người chịu trách nhiệm theo dõi.
- Stop/rollback trigger.
- Quyền quyết định mở rộng hoặc dừng.
- Deadline cho action còn mở.
- Expiry hoặc review time của quyết định.

### Ví dụ điều kiện

Một service có thể được phép chạy canary giới hạn khi:

- Các functional và security gate bắt buộc đã đạt.
- Một report capacity bổ sung còn thiếu nhưng load test hiện tại đủ hỗ trợ mức traffic canary thấp.
- Autoscaling, quota và error rate được theo dõi sát.
- Có giới hạn traffic và feature flag.
- Có người trực chuyên trách trong cửa sổ rollout.
- Dừng mở rộng nếu p95 latency, error rate hoặc queue age vượt ngưỡng đã định.
- Hoàn thành test còn thiếu trước ngày review tiếp theo.

Ví dụ này không phải quy tắc cho mọi dịch vụ. Nếu gap liên quan data integrity, quyền đặc quyền hoặc nghĩa vụ bắt buộc, Conditional Go có thể không được phép.

### Không biến điều kiện thành lời hứa

“Sẽ bổ sung sau release” không phải điều kiện kiểm soát nếu không có owner, deadline, mitigation và cách xác minh. Điều kiện phải được theo dõi như action có thể kiểm tra.

## 12. Xác định khi nào phải No-go

No-go là quyết định cần thiết khi mức rủi ro không thể kiểm soát trong phạm vi cho phép hoặc bằng chứng không đủ để chứng minh điều kiện bắt buộc.

### Các dấu hiệu No-go

- Critical business journey thất bại.
- Data integrity, backup/restore hoặc RPO/RTO không đạt gate.
- Security control bắt buộc thiếu hoặc có lỗ hổng chưa được kiểm soát.
- Không có owner/on-call hoặc escalation cho service critical.
- Không thể phát hiện hoặc ứng phó failure mode nghiêm trọng.
- Capacity/quota không đủ cho workload dự kiến.
- Dependency critical không có fallback và không có risk acceptance hợp lệ.
- Bằng chứng thiết yếu sai scope, quá cũ hoặc không xác minh được.
- Hard gate theo policy chưa đạt.
- Không có người có thẩm quyền chấp nhận residual risk.

### No-go record

Ghi:

- Gate không đạt và evidence liên quan.
- Impact và residual risk.
- Phạm vi release bị chặn.
- Mitigation hiện tại.
- Action cần hoàn tất.
- Owner và deadline.
- Điều kiện để mở lại ORR.
- Người ra quyết định và ngày review.

No-go không phải thất bại của nhóm. Nó là kết quả kiểm soát giúp tránh triển khai khi điều kiện an toàn chưa được chứng minh.

## 13. Ghi nhận dissent và ý kiến thiểu số

Trong một số quyết định, các bên có thể không đạt đồng thuận dù đã xem xét evidence. Biên bản cần giữ lại ý kiến khác biệt để người xem sau hiểu rủi ro đã được nhận diện như thế nào.

### Dissent record

Ghi:

- Decision ID.
- Người/nhóm nêu ý kiến khác biệt và vai trò.
- Kết luận của đa số hoặc decision authority.
- Lập luận của ý kiến thiểu số.
- Evidence và giả định liên quan.
- Rủi ro mà ý kiến đó cảnh báo.
- Điều kiện hoặc dữ kiện có thể làm thay đổi ý kiến.
- Người quyết định và lý do chọn phương án.

### Không biến dissent thành đánh giá hiệu suất

Người nêu rủi ro có thể đang thực hiện đúng trách nhiệm nghề nghiệp. Không dùng biên bản bất đồng để quy kết cá nhân hoặc làm giảm động lực báo cáo vấn đề.

### Xác nhận biên bản

Người tham gia có thể xác nhận biên bản phản ánh đúng ý kiến của họ. Xác nhận nội dung không đồng nghĩa chấp nhận quyết định. Ghi rõ hai khái niệm này.

## 14. Quản lý risk acceptance và người chấp nhận rủi ro

Risk acceptance là quyết định có chủ đích về residual risk. Nó cần được thực hiện bởi người có thẩm quyền phù hợp với mức tác động và policy.

### Nội dung risk acceptance

- Risk ID và mô tả.
- Nguyên nhân hoặc điều kiện chưa được xử lý.
- Likelihood, impact và residual risk.
- Evidence hiện có và evidence gap.
- Phạm vi service/capability/tenant chịu ảnh hưởng.
- Mitigation và monitoring.
- Người chấp nhận rủi ro.
- Căn cứ thẩm quyền.
- Ngày chấp nhận và expiry/review date.
- Trigger làm mất hiệu lực quyết định.
- Action và owner để giảm rủi ro.

### Ai có thể chấp nhận?

Tùy governance, có thể là business risk owner, service owner, security authority hoặc cấp quản lý được ủy quyền. Người chấp nhận cần hiểu hậu quả và có thẩm quyền chịu trách nhiệm cho phạm vi đó.

Người thực hiện test không tự động có quyền chấp nhận rủi ro. ORR chair cũng không mặc nhiên có quyền miễn trừ mọi policy.

### Rủi ro không thể chấp nhận

Một số yêu cầu pháp lý, security baseline hoặc data protection không thể được miễn trừ bởi quyết định kinh doanh thông thường. Nếu policy cấm chấp nhận, cần xử lý hoặc dừng triển khai.

### Expiry và review

Risk acceptance cần có thời hạn hoặc sự kiện review. Khi hết hạn:

- Xác minh action đã hoàn thành chưa.
- Đánh giá residual risk mới.
- Gia hạn bởi người có thẩm quyền nếu policy cho phép.
- Thu hồi hoặc thay đổi quyết định nếu điều kiện không còn đúng.

Không để một ngoại lệ tạm thời trở thành trạng thái vĩnh viễn vì không ai theo dõi ngày hết hạn.

## 15. Quản lý action khi các bên chưa thống nhất

Không phải mọi bất đồng đều được giải quyết ngay trong một cuộc họp. Có thể tạo một action để thu thập thêm dữ liệu hoặc làm rõ policy.

### Các loại action

- Evidence collection: lấy report, query, log hoặc contract.
- Re-test: chạy lại test trong điều kiện chuẩn hóa.
- Independent review: mời chuyên gia hoặc reviewer độc lập.
- Design clarification: làm rõ kiến trúc, ownership hoặc failure mode.
- Policy clarification: xác nhận yêu cầu và thẩm quyền.
- Risk mitigation: thêm guardrail, fallback hoặc giới hạn rollout.
- Decision escalation: chuyển tới risk owner hoặc release authority.

### Action record

Mỗi action cần:

- Mô tả câu hỏi cần giải quyết.
- Kết quả mong đợi.
- Owner và collaborator.
- Due date.
- Evidence cần tạo.
- Reviewer.
- Decision point sau khi hoàn tất.
- Escalation nếu quá hạn.

### Nếu action không thể hoàn thành trước ngày release

Đánh giá lại:

- Có thể thu thập bằng chứng thay thế đáng tin không?
- Có thể giảm scope hoặc disable capability không?
- Có thể trì hoãn release mà không tạo rủi ro lớn hơn không?
- Có mitigation tạm thời và stop condition không?
- Ai có quyền chấp nhận phần rủi ro còn lại?

Không tự động đóng action hoặc chuyển sang accepted chỉ vì release date đã tới.

## 16. Giao tiếp và ghi biên bản quyết định

Decision record cần đủ rõ để người không tham gia ORR vẫn hiểu lý do, phạm vi và điều kiện.

### Cấu trúc decision record

- Decision ID và ngày.
- Service, release, environment và scope.
- ORR item/gate liên quan.
- Câu hỏi cần quyết định.
- Evidence được xem và nguồn.
- Evidence gap, assumptions và limitation.
- Các phương án đã cân nhắc.
- Rủi ro và residual risk.
- Ý kiến đồng thuận và dissent.
- Quyết định: Go, No-go, Conditional Go hoặc Deferred.
- Decision authority và risk approver.
- Điều kiện, guardrail và stop trigger.
- Action owner, due date và expiry/review date.
- Link tới evidence và risk register.

### Trạng thái quyết định

- Draft: đang chuẩn bị, chưa có hiệu lực.
- Pending Evidence: chờ dữ liệu hoặc test.
- Pending Approval: chờ người có thẩm quyền.
- Go: được triển khai trong phạm vi đã ghi.
- Conditional Go: được triển khai với điều kiện cụ thể.
- No-go: không được triển khai.
- Deferred: chưa thể quyết định, có kế hoạch review lại.
- Superseded: bị thay bởi quyết định mới.

Không dùng trạng thái “Approved” chung chung nếu không thể biết nó cho phép điều gì, ở môi trường nào và trong thời gian nào.

### Giao tiếp với stakeholder

Thông báo cần nêu:

- Kết quả quyết định.
- Phạm vi và thời điểm có hiệu lực.
- Gate đạt/chưa đạt.
- Rủi ro đã chấp nhận và điều kiện.
- Action mở và owner.
- Stop/rollback trigger.
- Ngày review tiếp theo.

Không chia sẻ raw evidence nhạy cảm trong thông báo rộng. Dùng link có quyền truy cập phù hợp.

## 17. Theo dõi quyết định sau ORR

Quyết định không kết thúc khi cuộc họp đóng. Cần theo dõi điều kiện, action và các tín hiệu khiến quyết định phải được xem lại.

### Theo dõi Conditional Go

- Kiểm tra guardrail có hoạt động không.
- Theo dõi metric và alert trong rollout.
- Xác nhận người trực và escalation.
- Theo dõi action và due date.
- Dừng mở rộng khi trigger xảy ra.
- Review residual risk vào ngày đã định.

### Khi nào phải mở lại quyết định?

- Có incident hoặc near miss liên quan.
- Metric vượt ngưỡng hoặc SLO burn rate tăng.
- Assumption bị chứng minh sai.
- Vendor hoặc dependency thay đổi.
- Phạm vi rollout vượt điều kiện được chấp nhận.
- Mitigation không hoạt động.
- Risk acceptance hết hạn.
- Có bằng chứng mới làm thay đổi kết luận.

### Kết thúc action

Action chỉ đóng khi:

- Thay đổi được triển khai.
- Acceptance criteria được kiểm tra.
- Evidence được lưu và reviewer xác nhận.
- Residual risk được đánh giá lại.
- Risk acceptance được thu hồi hoặc cập nhật nếu không còn cần.

## 18. Ví dụ: bất đồng về khả năng phục hồi của Order Service

Giả sử Order Service chuẩn bị production. Team phát triển cho biết database backup job chạy thành công mỗi ngày. Operations yêu cầu restore exercise để chứng minh RTO/RPO. Business owner muốn release đúng lịch vì backup report đang xanh.

### Dữ kiện ban đầu

- Backup job report cho thấy các lần chạy gần nhất thành công.
- Chưa có restore exercise trên database engine version hiện tại.
- Runbook restore được cập nhật trước lần nâng cấp gần nhất.
- Mục tiêu RPO/RTO đã được phê duyệt.
- Không có bằng chứng đo thời gian restore và đối soát dữ liệu.

### Phân loại

- Backup job success là evidence về việc tạo backup.
- Restore capability là một criterion riêng và hiện đang có coverage gap.
- Compatibility của runbook sau nâng cấp là assumption chưa xác minh.
- Rủi ro liên quan tới khả năng mất dữ liệu hoặc phục hồi chậm.

### Các quan điểm

- Development: backup đã chạy, chưa có dấu hiệu lỗi.
- Operations: chưa thể xác nhận recovery vì chưa restore.
- Business: muốn giữ lịch phát hành.

Facilitator ghi lại các lập luận, xác định câu hỏi kỹ thuật và không dùng biểu quyết để kết luận restore có đạt hay không.

### Phương án

1. Hoãn release để thực hiện restore exercise.
2. Dùng restore test gần nhất nếu engine, schema, backup path và điều kiện tương đương, kèm limitation.
3. Nếu policy cho phép, rollout giới hạn một capability không phụ thuộc dữ liệu critical trong khi giữ chức năng ghi giao dịch bị tắt.
4. Chấp nhận residual risk chỉ khi người có thẩm quyền được phép và có mitigation, expiry cùng điều kiện dừng.

### Quyết định minh họa

ORR xác định restore là gate bắt buộc theo criticality của dữ liệu, do đó chưa cho phép mở chức năng ghi giao dịch production. Team tạo action cho restore exercise, runbook compatibility review và data validation. Quyết định cùng dissent được lưu; sau khi exercise đạt RTO/RPO và reviewer xác nhận evidence, ORR được mở lại.

Ví dụ cho thấy việc ghi nhận rõ evidence gap giúp các bên chuyển từ tranh luận về niềm tin sang một câu hỏi có thể kiểm chứng.

## 19. Mẫu decision record

Mẫu YAML dưới đây minh họa cách ghi quyết định, gap và ý kiến khác biệt:

~~~yaml
orr_decision:
  id: "ORR-ORDER-2026-017"
  service: "order-service"
  release: "3.4.0"
  scope: "production-write-path"
  status: "deferred"
  question: "Restore capability đã được chứng minh theo RTO/RPO chưa?"
  evidence_reviewed:
    - id: "EV-BACKUP-REPORT-2026-11"
      conclusion: "Backup job thành công"
      limitation: "Không chứng minh restore"
  evidence_gaps:
    - id: "GAP-RESTORE-04"
      description: "Thiếu restore exercise trên database version hiện tại"
      severity: "critical"
      owner: "database-service-owner"
      due_date: "2026-12-10"
  positions:
    - role: "development"
      view: "Backup report cho thấy backup job hoạt động"
    - role: "operations"
      view: "Chưa thể xác nhận recovery nếu chưa restore"
    - role: "business-owner"
      view: "Đề nghị giữ lịch release"
  decision:
    outcome: "no-go-for-production-write"
    authority: "release-go-no-go-authority"
    rationale: "Recovery gate chưa có evidence đủ"
  next_review:
    condition: "Restore exercise và data validation được reviewer xác nhận"
    date: "2026-12-11"
~~~

Các ID, vai trò và ngày là ví dụ. Record thực tế cần liên kết tới evidence repository, action tracker và policy có hiệu lực.

## 20. Bằng chứng cần có trong Operational Readiness Review

ORR cần chứng minh các evidence gap và bất đồng đã được nhận diện, xử lý theo quy trình, và quyết định cuối có đúng thẩm quyền.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Evidence register | Nguồn, scope, version, timestamp, owner và reviewer |
| Evidence gap register | Loại gap, risk, owner, deadline và trạng thái |
| Alternative evidence assessment | Rationale, giới hạn và residual risk |
| Risk assessment | Likelihood, impact, detectability và recoverability |
| Decision rights/RACI | Ai xác nhận kỹ thuật, ai chấp nhận risk, ai ra go/no-go |
| Disagreement record | Các lập luận, evidence, giả định và dissent |
| Risk acceptance | Approver, authority, mitigation, expiry và review |
| Go/no-go record | Outcome, scope, rationale, điều kiện và stop trigger |
| Action register | Owner, due date, acceptance criteria và verification |
| Follow-up record | Điều kiện mở lại quyết định và kết quả review sau rollout |

### Câu hỏi ORR

- Các tiêu chí quan trọng có evidence phù hợp và đủ mới không?
- Gap được phân biệt với defect, assumption và risk acceptance chưa?
- Evidence có đúng service, version, environment và phạm vi không?
- Bằng chứng thay thế có rationale và limitation rõ không?
- Bất đồng về dữ kiện đã được giải quyết bằng kiểm tra nguồn/test chưa?
- Bất đồng về risk appetite đã được chuyển tới đúng decision authority chưa?
- Ý kiến thiểu số có được ghi lại trung thực không?
- Hard gate có được áp dụng theo policy không?
- Conditional Go có scope, guardrail, stop trigger, owner và expiry không?
- Risk acceptance có đúng thẩm quyền và có thời hạn không?
- Action còn mở có được theo dõi sau ORR không?
- Quyết định có thể truy vết tới evidence và người chịu trách nhiệm không?

Nếu không xác định được nguồn bằng chứng hoặc người có quyền chấp nhận rủi ro, ORR chưa có cơ sở để ghi nhận một quyết định Go hợp lệ.

## 21. Checklist xử lý thiếu bằng chứng hoặc bất đồng

Trước khi kết thúc ORR:

- [ ] Câu hỏi quyết định và criterion liên quan được viết rõ.
- [ ] Evidence hiện có và evidence còn thiếu được liệt kê.
- [ ] Gap được phân loại theo coverage, quality, freshness, scope, provenance hoặc ownership.
- [ ] Fact, assumption, opinion và decision được tách riêng.
- [ ] Evidence được kiểm tra nguồn, tính toàn vẹn, scope và freshness.
- [ ] Bằng chứng thay thế có rationale và limitation.
- [ ] Risk được đánh giá theo impact, likelihood, detectability và recoverability.
- [ ] Có owner và due date cho evidence gap.
- [ ] Bất đồng về dữ kiện được giải quyết bằng nguồn/test/reviewer phù hợp.
- [ ] Bất đồng về risk appetite được chuyển tới đúng authority.
- [ ] Dissent và ý kiến thiểu số được ghi trung thực.
- [ ] Hard gate và quyền dừng release được xác định.
- [ ] Risk acceptance có authority, mitigation và expiry.
- [ ] Conditional Go có scope, guardrail, monitoring và stop trigger.
- [ ] No-go có điều kiện mở lại và action cụ thể.
- [ ] Decision record liên kết tới evidence, gap và risk register.
- [ ] Có lịch follow-up và trigger mở lại quyết định.

## Kết luận

Khi bằng chứng chưa đầy đủ hoặc các bên chưa thống nhất, ORR cần làm rõ câu hỏi, phân biệt dữ kiện với giả định, đánh giá chất lượng evidence và ghi nhận residual risk. Evidence gap cần owner và kế hoạch; bất đồng về dữ kiện cần được kiểm tra bằng nguồn hoặc test; bất đồng về mức chấp nhận rủi ro cần được chuyển tới người có thẩm quyền. Ý kiến thiểu số và giới hạn của bằng chứng phải được giữ trong decision record.

Go, No-go và Conditional Go đều cần có căn cứ, phạm vi, người quyết định và điều kiện theo dõi. Khi gap, risk acceptance, action và follow-up được quản lý minh bạch, tổ chức có thể đưa ra quyết định triển khai và bàn giao an toàn ngay cả khi không phải mọi thông tin đều hoàn hảo.
