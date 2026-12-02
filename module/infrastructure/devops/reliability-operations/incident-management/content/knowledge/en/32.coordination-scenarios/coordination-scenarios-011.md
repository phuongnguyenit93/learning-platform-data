# Postmortem hoàn tất nhưng hành động phòng ngừa liên tục quá hạn

> **Chương:** Tình huống phối hợp  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

## 1. Mục tiêu tình huống

Một postmortem được hoàn tất và phê duyệt không có nghĩa là rủi ro đã được loại bỏ. Giá trị của postmortem chỉ được hiện thực hóa khi các hành động cải tiến được giao đúng người, có nguồn lực, xử lý phụ thuộc, triển khai, xác minh và chứng minh hiệu quả.

Tình huống này mô phỏng một nhóm đã viết postmortem sau incident nghiêm trọng nhưng các hành động phòng ngừa liên tục trễ hạn. Một số action không có owner rõ ràng, một số phụ thuộc nhóm khác, một số bị dời ngày nhiều lần, và có action được đánh dấu hoàn thành ngay khi merge pull request dù thay đổi chưa được triển khai hoặc chưa có bằng chứng vận hành.

Người học phải phối hợp giữa Service Owner, SRE, Engineering, Observability, Security, Product/Business và lãnh đạo để đưa action register trở lại trạng thái có thể kiểm soát. Mục tiêu là giảm rủi ro còn tồn tại, không biến cuộc họp theo dõi thành hoạt động truy lỗi cá nhân.

Sau tình huống, người học có thể:

- Phân biệt postmortem hoàn tất với action hoàn tất và rủi ro đã được giảm;
- Đánh giá action theo mức rủi ro, exposure, khả năng tái diễn và độ khó phát hiện;
- Viết action có outcome, acceptance criteria, owner, due date, dependency và evidence;
- Phân biệt accountable owner, action owner, dependency owner, verifier và risk owner;
- Xử lý action quá hạn, bị blocked hoặc không còn phù hợp;
- Escalate dựa trên rủi ro và thời gian tồn tại;
- Đàm phán năng lực, thứ tự ưu tiên và interim controls;
- Dời hạn có kiểm soát mà vẫn giữ lịch sử cam kết ban đầu;
- Xác minh thay đổi đã triển khai và có hiệu lực;
- Chấp nhận rủi ro có thẩm quyền, phạm vi và thời hạn;
- Báo cáo tiến độ trung thực cho leadership và các nhóm liên quan;
- Duy trì nhịp review sau khi incident đã đóng.

## 2. Thông tin tổ chức

| Thuộc tính | Giá trị |
| --- | --- |
| Hình thức | Tình huống phối hợp đa nhóm / tabletop |
| Thời lượng | 75 phút |
| Số người | 6–10 người |
| Vai trò điều phối | 1 facilitator |
| Bối cảnh | Sáu tuần sau một incident nghiêm trọng |
| Sản phẩm | Risk-ranked action register, owner map, escalation plan, replan, evidence plan và status update |
| Mức độ | Trung cấp |

Có thể chạy với 5 người bằng cách gộp Product/Business với Leadership Liaison và gộp Action Coordinator với Scribe. Người phê duyệt risk acceptance không nên tự xác minh action do chính mình thực hiện.

## 3. Quy tắc của bài tập

1. Tên service, incident ID, người, số liệu và ngày tháng đều là dữ liệu đào tạo.
2. Không sửa hệ thống production hoặc thực hiện thay đổi thật.
3. Không gửi email, Slack, ticket hay thông báo cho người thật.
4. Mọi quyết định trong bài đều là quyết định mô phỏng.
5. Không đổi trạng thái action thành DONE chỉ vì đã tạo ticket, mở pull request hoặc viết tài liệu.
6. Không xóa due date cũ khi lập kế hoạch mới.
7. Không hạ mức rủi ro chỉ để làm đẹp báo cáo.
8. Nếu action bị blocked, phải ghi blocker, dependency owner, interim control và ngày xem lại.
9. Nếu đề xuất chấp nhận rủi ro, phải chỉ rõ người có thẩm quyền, phạm vi, lý do và expiry.
10. Dùng timestamp UTC và không đưa dữ liệu nhạy cảm vào artifact.

## 4. Bối cảnh: postmortem đã đóng, rủi ro còn mở

Nền tảng giả lập Northstar Commerce đã gặp incident INC-2026-0412 sáu tuần trước. Trong incident, checkout bị suy giảm ở một region do retry amplification kết hợp với payment provider latency và giới hạn connection pool. Một phần payment operation rơi vào trạng thái UNKNOWN trong thời gian dài; telemetry không hiển thị đầy đủ một số cohort.

Postmortem đã được hoàn tất ba ngày sau incident. Tài liệu xác định các yếu tố góp phần, mô tả tác động và đề xuất hành động cải tiến. Incident được đánh dấu CLOSED. Tuy nhiên, sáu tuần sau, phần lớn hành động phòng ngừa vẫn chưa hoàn tất.

### 4.1. Những gì postmortem đã xác nhận

- Retry ở nhiều layer làm tổng số attempts tăng nhanh khi provider chậm;
- Một số retry không chia sẻ budget và thiếu jitter phù hợp;
- Operation UNKNOWN chưa có quy trình reconciliation nhất quán;
- Alert theo request error chưa phản ánh đầy đủ logical operation outcome;
- Một số dashboard tiếp tục hiển thị trạng thái cũ khi telemetry stale;
- Runbook không nêu rõ ai phê duyệt replay hoặc khi nào phải dừng;
- Action sau incident được giao cho nhiều nhóm nhưng chưa có cơ chế theo dõi dependency và escalation.

### 4.2. Điều đã hoàn tất

- Postmortem được review và phê duyệt;
- Timeline và customer impact được xác minh;
- Các giả thuyết chưa đủ bằng chứng được đánh dấu;
- Lessons learned được chia sẻ trong buổi review;
- Incident record được đóng.

Các mục trên là đầu ra của quá trình phân tích incident. Chúng không chứng minh các thay đổi phòng ngừa đã được triển khai.

## 5. Action register ban đầu

Tại ngày review hiện tại, register có chín hành động:

| ID | Hành động | Mức rủi ro ban đầu | Owner hiện tại | Hạn ban đầu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| PA-01 | Hợp nhất retry budget và thêm jitter cho payment adapter | Critical | Checkout Engineering | 6 tuần trước | OVERDUE |
| PA-02 | Dùng stable idempotency key và reconciliation cho operation UNKNOWN | Critical | Payments Platform | 5 tuần trước | BLOCKED |
| PA-03 | Alert khi UNKNOWN age vượt ngưỡng và theo logical operation | High | Observability | 4 tuần trước | OVERDUE |
| PA-04 | Bổ sung load/resilience test cho provider latency và retry storm | High | Performance Engineering | 4 tuần trước | BLOCKED |
| PA-05 | Cập nhật runbook replay và điều kiện dừng | High | SRE | 3 tuần trước | MARKED DONE |
| PA-06 | Thêm dashboard freshness/coverage và trạng thái telemetry partial | High | Observability | 3 tuần trước | IN PROGRESS |
| PA-07 | Chuẩn hóa hướng dẫn Support cho payment UNKNOWN | Medium | Support Operations | 2 tuần trước | DONE |
| PA-08 | Rà soát retry policy tại các service gọi dependency khác | High | Architecture / Service Owners | 2 tuần trước | NO OWNER |
| PA-09 | Diễn tập incident và handoff với các nhóm liên quan | Medium | Reliability Enablement | 1 tuần trước | OVERDUE |

### 5.1. Tín hiệu đáng lo

- PA-01 đã được dời hạn ba lần nhưng chưa có mitigation thay thế;
- PA-02 bị blocked vì chờ provider sandbox và chưa có người chịu trách nhiệm escalation với vendor;
- PA-03 bị trễ do thiếu capacity của Observability;
- PA-04 phụ thuộc PA-01 và môi trường provider test;
- PA-05 được đánh dấu DONE vì tài liệu đã merge, nhưng chưa có evidence rằng runbook đã được publish và người trực đã thực hành;
- PA-06 chỉ có một phần collector được cập nhật;
- PA-08 không có owner kể từ khi một kiến trúc sư chuyển nhóm;
- PA-09 chưa được lên lịch.

### 5.2. Rủi ro hiện tại

Service đã ổn định sau incident nhưng các failure mode có thể tái xuất hiện khi provider latency tăng hoặc traffic burst. Chưa có bằng chứng rằng retry amplification, UNKNOWN reconciliation và telemetry blind spot đã được kiểm soát đầy đủ.

Không giả định rằng việc chưa tái diễn trong sáu tuần chứng minh các action không còn cần thiết. Exposure trong kỳ có thể thấp hơn điều kiện từng gây incident.

## 6. Phân biệt trạng thái postmortem và trạng thái action

Các trạng thái sau phải được quản lý riêng:

| Đối tượng | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Incident | CLOSED | Hoạt động ứng phó incident đã kết thúc theo policy |
| Postmortem | APPROVED | Phân tích đã được review và chấp thuận |
| Action | OPEN / IN PROGRESS / BLOCKED / OVERDUE | Công việc cải tiến vẫn đang được theo dõi |
| Implementation | IMPLEMENTED | Thay đổi đã được triển khai vào môi trường mục tiêu |
| Verification | VERIFIED | Có evidence đáp ứng acceptance criteria |
| Effectiveness | EFFECTIVE / NEEDS REVIEW | Kiểm soát cho kết quả mong đợi trong điều kiện vận hành |
| Risk | OPEN / ACCEPTED / MITIGATED | Rủi ro còn tồn hoặc đã được xử lý theo thẩm quyền |

### 6.1. Một action không đóng chỉ vì code đã merge

Ví dụ PA-05: tài liệu runbook đã được merge nhưng chưa được publish vào nơi người trực sử dụng, chưa có owner xác nhận và chưa diễn tập. Trạng thái phù hợp có thể là IMPLEMENTED hoặc IN PROGRESS tùy acceptance criteria; chưa đủ căn cứ để VERIFIED.

### 6.2. Đóng action không đồng nghĩa risk biến mất

Một action có thể được xác minh hoàn tất nhưng residual risk vẫn còn. Risk owner cần xác nhận residual risk, monitoring và các kiểm soát bổ sung.

## 7. Nhóm vai trò trong tình huống phối hợp

| Vai trò | Trách nhiệm |
| --- | --- |
| Action Program Coordinator | Điều phối review, giữ action register, theo dõi overdue và chuẩn bị escalation |
| Service Owner | Chịu trách nhiệm rủi ro tổng thể của service và ưu tiên nguồn lực |
| Action Owner | Thực hiện action, cập nhật trạng thái, blocker và evidence |
| Dependency Owner | Gỡ hoặc điều phối phụ thuộc thuộc nhóm mình |
| Risk Owner | Quyết định xử lý residual risk trong phạm vi thẩm quyền |
| Verifier | Kiểm tra acceptance criteria và evidence độc lập với người thực hiện khi phù hợp |
| Engineering/Operations Lead | Đàm phán capacity, sequencing và technical approach |
| Leadership Sponsor | Giải quyết xung đột ưu tiên, cấp nguồn lực hoặc chấp nhận escalation |
| Scribe | Ghi quyết định, thay đổi hạn, risk acceptance và next review |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng không được để action không có accountable owner hoặc risk không có người chịu trách nhiệm.

## 8. Cách phân biệt owner và người hỗ trợ

Mỗi action cần ít nhất:

- **Accountable owner:** chịu trách nhiệm cuối cùng về kết quả action;
- **Action owner:** điều phối công việc thực hiện hằng ngày;
- **Dependency owner:** cung cấp thành phần hoặc quyết định mà action phụ thuộc;
- **Verifier:** xác minh evidence theo acceptance criteria;
- **Risk owner:** chịu trách nhiệm với residual risk nếu action trễ, thay đổi hoặc không thực hiện.

Không mặc định manager của team là action owner. Cần có người nhận nhiệm vụ và hiểu rõ kết quả cần giao.

## 9. Quy trình phối hợp đề xuất

~~~mermaid
flowchart TD
    A["Review action register"] --> B["Validate scope, owner, due date and evidence"]
    B --> C["Assess residual risk and overdue age"]
    C --> D{"Can action proceed?"}
    D -->|"Yes"| E["Commit owner, capacity and checkpoint"]
    D -->|"No"| F["Record blocker and dependency owner"]
    F --> G["Set interim control and escalate"]
    G --> H{"Risk accepted by authorized owner?"}
    H -->|"Yes, time-bound"| I["Record acceptance, expiry and review"]
    H -->|"No"| J["Resolve dependency or replan with sponsor"]
    E --> K["Implement"]
    J --> K
    K --> L["Verify acceptance evidence"]
    L --> M{"Effective and complete?"}
    M -->|"No"| J
    M -->|"Yes"| N["Close action; continue residual-risk monitoring"]
~~~

## 10. Cách ưu tiên action quá hạn

Không ưu tiên chỉ theo tuổi của ticket hoặc mức độ ồn ào của stakeholder. Ưu tiên theo rủi ro còn tồn tại và khả năng giảm rủi ro.

### 10.1. Các câu hỏi đánh giá

- Nếu failure mode tái diễn, impact có thể là gì?
- Exposure hiện tại cao hay thấp?
- Có workaround hoặc guardrail tạm thời không?
- Khả năng phát hiện lỗi hiện tại có đủ không?
- Action có giảm trực tiếp một failure mode quan trọng không?
- Action có phụ thuộc nhóm/vendor khác không?
- Có thể chia action thành các deliverable nhỏ hơn không?
- Nếu trễ thêm 7 hoặc 30 ngày, rủi ro tăng thế nào?

### 10.2. Ma trận ưu tiên

| Ưu tiên | Tiêu chí gợi ý | Cách xử lý |
| --- | --- | --- |
| P0 / Critical | Có thể gây lặp incident nghiêm trọng, data loss/duplicate effect, hoặc thiếu guardrail cho side effect nguy hiểm | Escalate ngay; đặt interim control; sponsor xác nhận capacity và checkpoint ngắn |
| P1 / High | Failure mode có impact lớn, detection/recovery yếu hoặc action phụ thuộc nhiều nhóm | Có owner, plan và ngày xử lý được cam kết; review thường xuyên |
| P2 / Medium | Giảm thời gian phản ứng hoặc tăng khả năng phát hiện, có workaround tạm | Đưa vào kế hoạch sprint/quarter có owner |
| P3 / Low | Cải thiện chất lượng hoặc tiện ích, residual risk thấp | Lập kế hoạch theo capacity; không để mất owner |

### 10.3. Không dùng điểm số máy móc

Một action có điểm tổng thấp vẫn có thể là P0 nếu liên quan tới data corruption, security hoặc financial side effect. Ma trận giúp cấu trúc thảo luận; quyết định cuối phải xét context và risk policy.

## 11. Định nghĩa action đủ tốt

Action như “cải thiện retry” hoặc “tăng monitoring” quá mơ hồ để theo dõi.

Một action cần nêu:

1. Failure mode hoặc risk được xử lý;
2. Outcome mong muốn;
3. Deliverable cụ thể;
4. Acceptance criteria có thể kiểm tra;
5. Owner và verifier;
6. Due date và checkpoint;
7. Dependencies;
8. Interim control nếu trễ;
9. Evidence cần lưu;
10. Residual risk sau khi hoàn tất.

### 11.1. Ví dụ action mơ hồ

“Sửa retry policy để tránh incident lặp lại.”

### 11.2. Ví dụ action có thể nghiệm thu

“Payment adapter dùng một retry budget có giới hạn cho mỗi logical operation, áp dụng jitter theo policy, không retry quá deadline và giữ nguyên idempotency key qua các attempts. Unit/component tests chứng minh attempts không vượt budget; integration test mô phỏng provider commit rồi drop response chứng minh không tạo duplicate charge. Thay đổi được deploy tới toàn bộ payment-adapter fleet và dashboard xác nhận cấu hình/version đang chạy. Payments Platform là owner; SRE verifier kiểm tra evidence.”

## 12. Acceptance criteria và bằng chứng

Không dùng trạng thái ticket thay cho bằng chứng.

### 12.1. Các loại evidence

- Pull request đã review và merge;
- Build artifact/version;
- Deployment record;
- Runtime config hoặc feature flag state;
- Automated test result;
- Dashboard/metric sau triển khai;
- Runbook đã publish đúng nơi;
- Attendance và kết quả diễn tập;
- Alert test hoặc synthetic result;
- Sign-off của verifier;
- Risk assessment và residual risk.

### 12.2. Phân biệt evidence theo mức

| Mức | Bằng chứng | Kết luận được phép |
| --- | --- | --- |
| Draft | Có tài liệu hoặc proposal | Đã đề xuất |
| Reviewed | Đã review/approve | Thiết kế được chấp thuận |
| Merged | Code/config đã merge | Thay đổi nằm trong source |
| Deployed | Đã triển khai đúng scope | Thay đổi đã vào môi trường |
| Verified | Acceptance tests/operational checks đạt | Đáp ứng tiêu chí đã định |
| Effective | Có quan sát cho thấy kiểm soát hoạt động trong điều kiện liên quan | Rủi ro đã giảm theo evidence |

### 12.3. Action phòng ngừa có thể cần thời gian để chứng minh hiệu quả

Một alert mới có thể deploy và test ngay, nhưng effectiveness cần xác nhận alert phát hiện đúng tín hiệu trong traffic thật hoặc diễn tập có kiểm soát. Ghi riêng ngày implementation, verification và effectiveness review.

## 13. Xử lý action quá hạn

Khi action quá hạn, không chỉ đổi due date. Thực hiện theo trình tự:

1. Xác nhận action vẫn cần thiết và scope còn đúng;
2. Xác định deliverable nào đã hoàn thành;
3. Ghi nguyên nhân trễ ở mức hệ thống/quy trình;
4. Xác định blocker và dependency owner;
5. Đánh giá residual risk và exposure;
6. Đặt interim control nếu risk chưa được kiểm soát;
7. Đàm phán capacity hoặc chia nhỏ action;
8. Chốt owner, checkpoint và due date mới;
9. Ghi lý do replan và giữ due date lịch sử;
10. Escalate nếu không có owner, capacity hoặc risk decision.

### 13.1. Tránh date-reset gaming

Nếu mỗi lần review chỉ cập nhật due date mới, dashboard có thể không còn thể hiện thời gian trễ thực. Giữ các trường:

- Original due date;
- Current committed due date;
- Number of revisions;
- Previous due dates;
- Reason for change;
- Approver;
- Risk during extension.

### 13.2. Replan không phải xóa cam kết

Ngày mới phản ánh kế hoạch hiện tại; ngày ban đầu vẫn cần để đánh giá governance và mức độ tồn tại của risk.

## 14. Blocked action và dependency management

“Blocked” không phải trạng thái cuối. Nó phải chỉ ra ai có thể gỡ blocker và cần quyết định gì.

### 14.1. Mỗi blocker cần có

- Dependency cụ thể;
- Dependency owner;
- Người chịu trách nhiệm escalation;
- Ngày bắt đầu blocked;
- Tác động nếu tiếp tục chờ;
- Interim control;
- Điều kiện unblock;
- Checkpoint tiếp theo.

### 14.2. Escalate theo đường phụ thuộc

Action owner trao đổi với dependency owner trước; nếu không có cam kết hoặc blocker vượt authority, chuyển lên accountable manager/sponsor. Không để ticket ở trạng thái BLOCKED nhiều tuần mà không có decision.

### 14.3. Vendor dependency

Nếu chờ provider sandbox, cần có vendor case owner, ngày follow-up, alternative test strategy và interim risk control. “Đang chờ vendor” không đủ để đóng action.

## 15. Đàm phán capacity và thứ tự ưu tiên

Nhóm có thể đồng ý rằng action quan trọng nhưng vẫn thiếu năng lực để thực hiện. Đây là vấn đề cần quyết định ở cấp quản lý.

### 15.1. Chuẩn bị trước cuộc họp

Action owner cần đưa ra:

- Effort estimate và skill cần thiết;
- Deliverable nhỏ nhất có thể giảm risk;
- Dependencies;
- Các công việc đang cạnh tranh capacity;
- Tác động nếu trễ;
- Interim control;
- Các phương án sequencing.

### 15.2. Các lựa chọn

- Chuyển capacity từ công việc ít rủi ro hơn;
- Chia action thành phase;
- Tạm dừng feature work theo quyết định của sponsor;
- Nhờ platform/security/architecture hỗ trợ;
- Thuê hoặc mượn chuyên gia có thời hạn;
- Dùng interim control trong lúc chờ thay đổi dài hạn;
- Chấp nhận residual risk có thời hạn nếu policy cho phép.

### 15.3. Không chấp nhận cam kết không có nguồn lực

Một due date không có người và capacity là một dự đoán, không phải kế hoạch. Ghi rõ nguồn lực được cấp và người xác nhận.

## 16. Risk acceptance có kiểm soát

Risk acceptance là quyết định có chủ đích của người có thẩm quyền, không phải cách hợp thức hóa action trễ.

### 16.1. Hồ sơ risk acceptance

- Risk statement;
- Failure mode và impact;
- Likelihood/exposure;
- Current controls;
- Residual risk;
- Lý do chưa xử lý ngay;
- Người có thẩm quyền chấp nhận;
- Phạm vi và thời hạn;
- Expiry/review date;
- Trigger buộc xem xét lại;
- Interim monitoring/control.

### 16.2. Điều kiện không nên chấp nhận

Không chấp nhận chỉ vì action owner bận, không có người nhận hoặc không muốn báo cáo overdue. Không vượt policy hoặc authority của người phê duyệt. Với risk liên quan data integrity, security hoặc financial side effect, áp dụng escalation path phù hợp.

### 16.3. Acceptance phải hết hạn

Risk acceptance cần ngày hết hạn hoặc review date. Khi hết hạn, risk quay lại trạng thái cần quyết định; không tự động gia hạn.

## 17. Theo dõi action bằng trạng thái rõ ràng

Một taxonomy trạng thái gợi ý:

| Trạng thái | Ý nghĩa |
| --- | --- |
| OPEN | Đã được chấp nhận, chưa bắt đầu |
| IN_PROGRESS | Có owner đang thực hiện |
| AT_RISK | Có khả năng trễ hoặc acceptance criteria gặp rủi ro |
| BLOCKED | Không thể tiếp tục vì dependency/blocker cụ thể |
| OVERDUE | Đã qua committed due date mà chưa đạt trạng thái kết thúc |
| IMPLEMENTED | Deliverable đã triển khai |
| VERIFIED | Verifier xác nhận acceptance criteria |
| EFFECTIVENESS_REVIEW | Đang theo dõi kết quả trong điều kiện vận hành |
| CLOSED | Action đã hoàn tất theo quy trình và residual risk được ghi nhận |
| RISK_ACCEPTED | Người có thẩm quyền chấp nhận residual risk có thời hạn |
| CANCELLED | Action không còn phù hợp; có rationale và approver |

### 17.1. Trạng thái và mức rủi ro là hai chiều riêng

Một action có thể vừa OVERDUE vừa CRITICAL. Không thay mức rủi ro bằng trạng thái ticket.

### 17.2. Không đóng action khi chỉ có deliverable

Nếu acceptance criteria yêu cầu deployment, test và operational evidence, action chỉ đạt VERIFIED khi đủ các điều kiện đó.

## 18. Nhịp review và escalation

Tần suất review phụ thuộc risk, không chỉ lịch họp cố định.

| Nhịp | Nội dung | Người tham gia |
| --- | --- | --- |
| Hằng ngày với P0/P1 | Blocker, interim controls, checkpoint, risk change | Action owner, Service Owner, Coordinator |
| Hằng tuần | Toàn bộ overdue/at-risk, capacity và dependencies | Service Owner, team leads, Coordinator |
| Hằng tháng | Residual risk, repeated overdue, action effectiveness | Leadership sponsor, risk owner, service leadership |
| Khi có trigger | Incident tái diễn, risk tăng, deadline bị lỡ, owner rời nhóm | IC/on-call, Service Owner, sponsor |

### 18.1. Trigger escalation

- Critical action quá hạn;
- Action bị dời hạn lần thứ hai mà không có mitigation;
- Không có owner hoặc owner không nhận nhiệm vụ;
- Dependency không có cam kết;
- Interim control không tồn tại hoặc thất bại;
- Risk acceptance hết hạn;
- Evidence cho thấy action không hiệu quả;
- Failure mode tái diễn hoặc near miss xuất hiện.

### 18.2. Escalation không phải trừng phạt

Mục tiêu là đưa quyết định tới người có authority và nguồn lực. Ghi rõ quyết định cần có, deadline và hậu quả rủi ro nếu không quyết định.

## 19. Tình huống inject theo thời gian

Facilitator phát lần lượt các thông tin sau trong 75 phút. Nhóm phải cập nhật action register và quyết định điều phối sau mỗi inject.

### Inject 1 — Phút 05: Một action critical bị dời hạn lần thứ ba

PA-01 đã trễ 18 ngày. Checkout Engineering báo đã hoàn thành 60% code nhưng không có capacity để chạy integration tests và rollout. Due date mới được đề xuất lùi thêm ba tuần.

**Nhóm cần quyết định:**

- PA-01 có tiếp tục là Critical không?
- Có thể chia deliverable để triển khai retry budget guardrail trước không?
- Interim control nào giảm risk trong ba tuần?
- Ai cấp capacity và ai xác nhận due date mới?
- Điều kiện nào phải đạt trước khi rollout?

### Inject 2 — Phút 12: Action được đánh dấu DONE nhưng chưa có evidence

PA-05 được đánh dấu DONE vì pull request runbook đã merge. SRE on-call xác nhận runbook chưa được publish vào incident portal và chưa ai diễn tập.

**Nhóm cần quyết định:**

- Trạng thái PA-05 phải sửa thành gì?
- Acceptance criteria còn thiếu là gì?
- Ai publish, ai verify và thời điểm nào?
- Có interim control nào trong lúc runbook chưa sẵn sàng?

### Inject 3 — Phút 20: Dependency owner chưa nhận trách nhiệm

PA-02 đang BLOCKED vì provider sandbox chưa hỗ trợ status lookup cho operation UNKNOWN. Vendor contact nói chưa có ETA. Payments Platform cho rằng việc follow-up thuộc Procurement; Procurement cho rằng Payments phải quản lý kỹ thuật.

**Nhóm cần quyết định:**

- Ai là accountable owner nội bộ?
- Ai là vendor liaison?
- Có thể kiểm thử bằng simulator hoặc contract test trong lúc chờ không?
- Interim reconciliation/manual review cần những guardrails nào?
- Khi nào escalate lên Service Owner hoặc sponsor?

### Inject 4 — Phút 28: Observability thiếu capacity

PA-03 và PA-06 cùng thuộc Observability. Team chỉ còn một engineer trong sprint do một incident khác. Manager đề nghị chọn một action và lùi action còn lại.

**Nhóm cần quyết định:**

- Action nào giảm risk trước mắt nhiều hơn?
- Có thể tách alert UNKNOWN age khỏi dashboard freshness không?
- Có thể mượn capacity hoặc thay đổi sprint priority không?
- Risk nào được giữ lại, ai sở hữu và đến khi nào?

### Inject 5 — Phút 38: Action không có owner

PA-08 chưa có owner từ khi kiến trúc sư cũ chuyển nhóm. Một service owner nói retry policy của service mình khác một chút nên không nằm trong phạm vi action.

**Nhóm cần quyết định:**

- Ai chịu trách nhiệm lập inventory các service gọi dependency?
- Phạm vi action bao gồm service nào?
- Cần một owner chương trình và các service-level owners ra sao?
- Acceptance criteria nào chứng minh review đã bao phủ đủ?

### Inject 6 — Phút 48: Một tín hiệu near miss xuất hiện

Monitoring phát hiện một payment operation UNKNOWN tồn tại 22 phút. Không có duplicate charge được xác nhận; Payments team đã reconcile thủ công và xác nhận trạng thái cuối là success. Action PA-02 vẫn chưa hoàn tất.

**Nhóm cần quyết định:**

- Đây là evidence làm thay đổi risk hay một incident mới?
- Có cần mở lại incident hay tạo follow-up event/action?
- Interim control có đủ không?
- Có cần escalation ngay cho Service Owner và risk owner?
- Điều gì phải được ghi trong action register?

### Inject 7 — Phút 58: Leadership muốn đóng hết action trước audit

Sponsor yêu cầu dashboard không còn action OVERDUE trước cuối tuần. Một manager đề nghị đổi PA-01 và PA-02 sang RISK_ACCEPTED trong sáu tháng để đạt mục tiêu báo cáo.

**Nhóm cần quyết định:**

- Ai có thẩm quyền chấp nhận risk này?
- Có đủ risk statement, interim control và expiry không?
- Risk acceptance sáu tháng có phù hợp với mức Critical không?
- Có thể trình bày trạng thái trung thực mà không làm sai số liệu audit như thế nào?
- Khi nào phải từ chối hoặc escalate đề xuất?

### Inject 8 — Phút 68: Verifier phát hiện acceptance criteria thiếu

PA-03 đã triển khai alert nhưng alert chỉ kích hoạt khi có request mới. Một operation UNKNOWN không có traffic tiếp theo có thể tồn tại vô thời hạn mà không phát alert.

**Nhóm cần quyết định:**

- PA-03 có thể VERIFIED không?
- Acceptance criteria cần sửa thế nào?
- Có phải tạo follow-up action mới hay mở lại action hiện tại?
- Ai chịu trách nhiệm và due date nào phản ánh scope bổ sung?

## 20. Quy trình điều phối trong cuộc họp

Action Program Coordinator dẫn dắt cuộc họp theo một thứ tự cố định:

1. Xác nhận postmortem, incident ID và failure modes còn liên quan;
2. Kiểm tra trạng thái action và evidence;
3. Xác định action P0/P1 và overdue lâu nhất;
4. Gọi từng owner xác nhận status, blocker và next deliverable;
5. Xác định dependency owner và người có authority gỡ blocker;
6. Đánh giá interim control và residual risk;
7. Đàm phán capacity/sequencing;
8. Chốt due date mới nếu có, giữ lịch sử;
9. Chốt verifier và acceptance criteria;
10. Ghi quyết định, escalation và next review.

Không biến cuộc họp thành vòng đọc status. Mỗi action cần một quyết định hoặc một bước tiến cụ thể.

## 21. Mẫu action register chuẩn

~~~text
POSTMORTEM ACTION RECORD
Action ID:
Incident / postmortem reference:
Failure mode / risk:
Priority:

EXPECTED OUTCOME:
Deliverable:
Acceptance criteria:

OWNERSHIP:
Accountable owner:
Action owner:
Dependency owner(s):
Verifier:
Risk owner:

SCHEDULE:
Original due date:
Current committed due date:
Previous due dates:
Checkpoint:
Date revision count:
Reason for revision:
Approver:

DEPENDENCIES / BLOCKERS:
Blocker:
Dependency decision needed:
Interim control:

EVIDENCE:
Implementation reference:
Deployment reference:
Test / operational evidence:
Verification result:
Effectiveness review date:

RISK:
Residual risk:
Risk acceptance reference:
Expiry / review date:

STATUS:
OPEN / IN_PROGRESS / AT_RISK / BLOCKED / OVERDUE /
IMPLEMENTED / VERIFIED / EFFECTIVENESS_REVIEW /
CLOSED / RISK_ACCEPTED / CANCELLED
Last updated:
Next review:
~~~

## 22. Mẫu escalation note

~~~text
ACTION ESCALATION
Action ID:
Incident reference:
Priority / residual risk:
Original due date:
Current due date:
Days overdue:

WHAT IS BLOCKED:
<specific dependency or capacity issue>

WHAT HAS BEEN DONE:
<completed deliverables and evidence>

INTERIM CONTROL:
<control, owner, coverage and limitations>

DECISION REQUIRED:
<capacity / dependency owner / priority / risk acceptance>

DECISION OWNER:
<role/name>

DECISION DEADLINE:
<UTC date/time>

CONSEQUENCE IF UNRESOLVED:
<failure mode and exposure>

NEXT CHECKPOINT:
<date/time and owner>
~~~

## 23. Mẫu quyết định replan

~~~text
ACTION REPLAN DECISION
Action ID:
Decision ID:
Date:
Decision owner:

Original commitment:
Current commitment:
Proposed new date:

Reason:
Scope changed?:
Completed portion:
Remaining deliverables:
Capacity confirmed by:
Dependencies:
Interim control:
Residual risk:
Acceptance criteria:
Verifier:
Next checkpoint:
Approver:
~~~

Replan phải nêu lý do và nguồn lực. Không xóa lịch sử hạn cũ hoặc cập nhật hàng loạt ngày để tránh overdue.

## 24. Mẫu risk acceptance

~~~text
TIME-BOUND RISK ACCEPTANCE
Risk ID:
Related action:
Incident / postmortem:

RISK STATEMENT:
Failure mode:
Potential impact:
Exposure / likelihood:
Current controls:
Residual risk:

REASON FOR ACCEPTANCE:
<why remediation is deferred>

INTERIM CONTROLS:
<owner, monitoring, fallback and limits>

ACCEPTANCE:
Authorized risk owner:
Approval reference:
Scope:
Accepted at:
Expires at:
Review date:

REOPEN / ESCALATION TRIGGERS:
<near miss, incident recurrence, control failure, expiry>
~~~

## 25. Ví dụ tái lập action register sau điều phối

Sau cuộc họp, nhóm có thể đưa register về trạng thái như sau. Đây là kết quả mẫu để so sánh; nhóm cần giải thích mọi lựa chọn khác.

| ID | Ưu tiên | Owner | Quyết định/next deliverable | Trạng thái sau review |
| --- | --- | --- | --- | --- |
| PA-01 | P0 | Checkout Engineering Lead | Chia phase: giới hạn retry budget trước; test và rollout có guardrail; sponsor cấp capacity | IN_PROGRESS, checkpoint 48 giờ |
| PA-02 | P0 | Payments Platform Lead | Giữ accountable owner nội bộ; vendor liaison được chỉ định; xây simulator/merchant reference reconciliation trong lúc chờ sandbox | BLOCKED một phần, interim control active |
| PA-03 | P1 | Observability Lead | Ưu tiên alert UNKNOWN age có periodic evaluation; verifier kiểm tra operation không có traffic mới | IN_PROGRESS |
| PA-04 | P1 | Performance Engineering Lead | Tách test harness khỏi provider sandbox; chạy latency/retry scenario bằng simulator | IN_PROGRESS, dependency còn mở |
| PA-05 | P1 | SRE Lead | Hạ từ DONE về IN_PROGRESS; publish runbook, review với on-call và tabletop | IN_PROGRESS |
| PA-06 | P1 | Observability Lead | Hoàn thiện collector coverage/freshness panel sau alert critical | AT_RISK, có checkpoint |
| PA-07 | P2 | Support Operations | Có nội dung, link và xác nhận sử dụng trong training | VERIFIED |
| PA-08 | P1 | Architecture Lead | Chỉ định owner chương trình; tạo inventory service/dependency và service-level owners | IN_PROGRESS |
| PA-09 | P2 | Reliability Enablement | Đặt lịch tabletop sau khi runbook cập nhật; ghi attendance và findings | OPEN |

### 25.1. Vì sao đây là kết quả hợp lý?

- PA-01 và PA-02 vẫn được coi là rủi ro cao vì chúng bảo vệ trực tiếp duplicate payment và retry amplification;
- PA-02 chưa bị đóng dù đã có phương án thay thế provider sandbox;
- PA-03 acceptance criteria được làm rõ để alert phát hiện UNKNOWN ngay cả khi không có request mới;
- PA-05 bị mở lại vì bằng chứng triển khai và adoption chưa đủ;
- PA-08 có owner chương trình và cách phân rã thành các service-level actions;
- PA-07 chỉ được VERIFIED khi có evidence rằng hướng dẫn được đưa vào quy trình Support.

## 26. Định nghĩa “hoàn tất” cho từng nhóm action

| Loại action | Acceptance criteria ví dụ |
| --- | --- |
| Code/config change | Review, test, deploy đúng scope, runtime state xác nhận |
| Alert/monitoring | Query đúng, test signal, routing đúng owner, stale/missing case được xử lý |
| Runbook | Published, owner rõ, link truy cập được, on-call review hoặc diễn tập |
| Training/tabletop | Có agenda, participants, outcome, gaps và follow-up owners |
| Vendor/dependency | Contract hoặc alternative path được xác minh, owner và escalation rõ |
| Architecture review | Inventory phạm vi, findings, decisions và actions được ghi |
| Process change | Quy trình mới được áp dụng, owner và evidence sử dụng |

### 26.1. Kiểm tra hiệu lực

Đối với action phòng ngừa, xác minh không chỉ “đã làm” mà còn “đã giảm failure mode nào”. Dùng test, metric, exercise hoặc evidence vận hành phù hợp.

### 26.2. Khi nào cần action mới?

Nếu acceptance criteria ban đầu thiếu một điều kiện quan trọng, xác định đó là:

- Phần còn thiếu trong cùng scope: mở lại action;
- Scope mới phát sinh: tạo follow-up action liên kết;
- Risk mới được phát hiện: ghi risk và tạo action tương ứng.

Không sửa tiêu chí sau khi hoàn tất để hợp thức hóa một kết quả chưa đạt.

## 27. Báo cáo tiến độ cho leadership

Một báo cáo tốt trình bày tình trạng rủi ro, không chỉ tỷ lệ ticket đóng.

### 27.1. Nên báo cáo

- Tổng action theo priority và trạng thái;
- Critical/high actions quá hạn;
- Overdue age và số lần dời hạn;
- Blocker/dependency chưa có owner;
- Interim controls và coverage;
- Actions đã VERIFIED/EFFECTIVE;
- Risk acceptance đang hiệu lực và expiry;
- Decisions cần leadership đưa ra;
- Sự kiện near miss hoặc incident recurrence;
- Next checkpoint.

### 27.2. Không dùng một tỷ lệ completion duy nhất

“80% actions complete” có thể che giấu hai action critical chưa làm. Báo cáo cần phân tầng theo risk và nêu các action còn mở quan trọng nhất.

### 27.3. Phân biệt implementation với effectiveness

Báo cáo riêng số action IMPLEMENTED, VERIFIED và EFFECTIVENESS_REVIEW. Không cộng chúng vào một số “completed” nếu định nghĩa khác nhau.

## 28. Mẫu leadership update

~~~text
POSTMORTEM ACTION HEALTH
As of:
Incident reference:
Service:

PORTFOLIO:
- Total actions:
- P0/P1 open:
- Overdue:
- Blocked:
- Implemented:
- Verified:
- Effectiveness review:
- Time-bound risk accepted:

TOP RESIDUAL RISKS:
1. <action, failure mode, exposure, interim control>
2. <action, failure mode, exposure, interim control>

BLOCKERS / DECISIONS NEEDED:
- <decision, owner, deadline>

CAPACITY / DEPENDENCY:
- <confirmed allocation and outstanding dependency>

NEXT CHECKPOINT:
- <date/time>

WHAT WOULD CHANGE OUR ASSESSMENT:
- <near miss, incident recurrence, test result, telemetry>
~~~

## 29. Tabletop 75 phút

| Thời gian | Hoạt động | Kết quả cần tạo |
| --- | --- | --- |
| 00–05 | Đọc postmortem summary và action register | Danh sách rủi ro ban đầu |
| 05–12 | Inject PA-01 trễ lần ba | Ưu tiên và interim control |
| 12–20 | Inject PA-05 DONE nhưng thiếu evidence | Sửa trạng thái và acceptance criteria |
| 20–28 | Inject PA-02 blocked do vendor | Owner map và escalation |
| 28–38 | Inject Observability thiếu capacity | Capacity decision và sequencing |
| 38–48 | Inject PA-08 không có owner và near miss | Accountable owner và risk escalation |
| 48–58 | Inject leadership yêu cầu đóng overdue | Risk acceptance hoặc từ chối có căn cứ |
| 58–68 | Inject verifier phát hiện alert không bắt UNKNOWN | Reopen/follow-up và acceptance update |
| 68–75 | Báo cáo leadership và debrief | Status, decision log và next checkpoint |

## 30. Rubric đánh giá

Chấm mỗi tiêu chí từ 0 đến 2:

- **0 — Chưa đạt:** không có quyết định hoặc quyết định không kiểm soát rủi ro;
- **1 — Đạt một phần:** có action nhưng thiếu owner, evidence, deadline hoặc authority;
- **2 — Đạt:** quyết định rõ, có người chịu trách nhiệm, evidence và checkpoint.

| Tiêu chí | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Risk prioritization | Xếp theo tuổi ticket | Có risk nhưng thiếu exposure | Ưu tiên theo impact, exposure và controls |
| Action quality | Mô tả mơ hồ | Có deliverable nhưng thiếu acceptance | Outcome, acceptance, owner và evidence rõ |
| Ownership | Không có owner | Có team nhưng không có người nhận | Accountable/action/dependency/verifier rõ |
| Overdue handling | Chỉ đổi ngày | Có replan nhưng thiếu interim control | Giữ lịch sử, risk, capacity và checkpoint |
| Dependency escalation | Chờ thụ động | Có liên hệ nhưng thiếu decision owner | Dependency owner, escalation path và deadline |
| Risk acceptance | Dùng để xóa overdue | Có approver nhưng thiếu expiry | Có authority, scope, controls, expiry và trigger |
| Verification | Đóng khi merge | Có test nhưng chưa runtime evidence | Deployed, verified và effectiveness criteria |
| Leadership reporting | Chỉ báo % complete | Có overdue nhưng thiếu risk | Nêu residual risk, decisions và next review |
| Coordination | Họp status | Có action nhưng không chốt quyết định | Mỗi action có owner, decision và checkpoint |
| Learning loop | Postmortem là điểm kết thúc | Có theo dõi nhưng không review hiệu lực | Theo dõi đến khi risk giảm và kiểm tra recurrence |

**Tổng điểm tối đa:** 20. Gợi ý đạt bài: từ 16 điểm và không có điểm 0 ở Ownership, Risk acceptance hoặc Verification.

## 31. Câu hỏi debrief

1. Vì sao postmortem đã APPROVED nhưng risk vẫn OPEN?
2. Action nào cần ưu tiên trước và bằng chứng nào hỗ trợ?
3. Có action nào bị đánh dấu DONE quá sớm?
4. Ai là accountable owner khi action phụ thuộc nhiều nhóm?
5. Khi nào cần chia nhỏ action và khi nào phải giữ scope ban đầu?
6. Interim control nào giảm risk trong lúc chờ remediation?
7. Lịch sử due date cần được giữ như thế nào?
8. Ai có quyền chấp nhận residual risk và trong bao lâu?
9. Khi nào nên mở lại action thay vì tạo action mới?
10. Làm sao chứng minh action thực sự làm giảm khả năng tái diễn?

## 32. Checklist hoàn thành tình huống

- [ ] Postmortem approval được phân biệt với action completion.
- [ ] Mỗi action liên kết với failure mode hoặc residual risk.
- [ ] P0/P1 được ưu tiên theo impact, exposure và interim controls.
- [ ] Action có outcome và acceptance criteria kiểm tra được.
- [ ] Accountable owner, action owner, dependency owner, verifier và risk owner được xác định.
- [ ] Original due date và lịch sử dời hạn được giữ.
- [ ] Blocked action có blocker cụ thể, dependency owner và checkpoint.
- [ ] Action quá hạn có interim control hoặc escalation.
- [ ] Capacity được xác nhận bởi người có authority.
- [ ] Replan có rationale, deliverables, nguồn lực và approver.
- [ ] Risk acceptance có thẩm quyền, phạm vi, controls, expiry và review trigger.
- [ ] DONE không được dùng thay cho IMPLEMENTED/VERIFIED/EFFECTIVE.
- [ ] Evidence triển khai và runtime được lưu.
- [ ] Verifier xác nhận acceptance criteria.
- [ ] Near miss và recurrence làm thay đổi risk assessment khi phù hợp.
- [ ] Leadership update nêu residual risk và decision cần thiết.
- [ ] Có nhịp review và escalation trigger.
- [ ] Action chỉ CLOSED khi tiêu chí hoàn tất đạt và residual risk được ghi nhận.

**Kết quả cần đạt:** Sau tình huống, nhóm có một action register đáng tin cậy: mỗi rủi ro có owner, mỗi action có acceptance criteria và evidence, mỗi blocker có người gỡ, mỗi hạn mới có lý do và nguồn lực, và mỗi residual risk có người chịu trách nhiệm cùng thời hạn xem xét. Postmortem chỉ hoàn tất phần học hỏi; vòng cải tiến chỉ có thể khép lại khi các kiểm soát được triển khai, xác minh và theo dõi hiệu quả.
