# Phân biệt runbook thao tác với playbook điều phối ứng phó

> **Chương:** Runbook và playbook  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Hệ thống thanh toán bắt đầu timeout. Người trực mở tài liệu có tên “Payment Incident Runbook” và thấy hướng dẫn kiểm tra dashboard, xem provider status, mở support ticket, giảm retry, chuyển traffic và cập nhật khách hàng. Một kỹ sư làm theo từng dòng nhưng không biết ai có quyền phê duyệt failover, khi nào cần gọi Incident Commander, hay điều kiện nào cho phép khôi phục traffic. Tài liệu đang trộn thao tác kỹ thuật, quyết định ứng phó và truyền thông vào một danh sách dài.

Trong vận hành dịch vụ, **runbook** và **playbook** đều giúp đội ngũ hành động nhất quán khi có sự cố. Tuy nhiên, chúng giải quyết hai nhu cầu khác nhau:

- **Runbook thao tác** hướng dẫn thực hiện một công việc hoặc quy trình kỹ thuật cụ thể, có đầu vào, bước làm, kết quả mong đợi và cách xác minh.
- **Playbook điều phối ứng phó** hướng dẫn đội ngũ tổ chức phản ứng trước một tình huống hoặc loại sự cố: ai chỉ huy, mục tiêu nào ưu tiên, cần huy động vai trò nào, quyết định nào cần cân nhắc, và khi nào gọi các runbook liên quan.

Có thể nhớ ngắn gọn: **playbook giúp điều phối “chúng ta cần làm gì và ai quyết định”; runbook giúp thực hiện “làm việc này như thế nào và xác minh ra sao”.** Đây là cách phân biệt thực dụng, không phải chuẩn tên gọi bắt buộc. Một số tổ chức dùng hai từ thay thế nhau hoặc gộp nội dung; điều quan trọng là người đọc nhận ra loại hướng dẫn, phạm vi và quyền hạn ngay khi mở tài liệu.

Trong DEVOPS_INCIDENT_MANAGEMENT, năng lực quản lý sự cố bao gồm phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận phục hồi, truyền thông và postmortem. Playbook giữ bức tranh ứng phó tổng thể; các runbook cung cấp thao tác chuyên biệt ở từng workstream. Hai loại tài liệu cần liên kết, được duy trì và diễn tập cùng nhau.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Giải thích mục đích và phạm vi của runbook thao tác và playbook điều phối ứng phó.
2. Phân biệt hướng dẫn quy trình xác định trước với điều phối tình huống cần phán đoán.
3. Chọn loại tài liệu phù hợp cho một công việc hoặc kịch bản incident.
4. Thiết kế cấu trúc, metadata, trigger, owner và tiêu chí hoàn tất cho từng loại.
5. Liên kết playbook với các runbook theo từng workstream.
6. Phân biệt vai trò Incident Commander, operator, technical lead, approver, scribe và communications.
7. Ghi rõ điều kiện dừng, rollback, escalation và quyền phê duyệt.
8. Tích hợp automation với guardrails, audit và human approval phù hợp.
9. Dùng evidence, timeline, decision log và communication cadence trong playbook.
10. Kiểm thử tài liệu bằng walkthrough, tabletop, game day và review sau incident.
11. Quản lý version, ownership, freshness và liên kết tài liệu.
12. Cải tiến runbook/playbook từ postmortem mà không biến chúng thành tài liệu dài khó dùng.

## 1. Vì sao cần hai loại hướng dẫn?

Incident không chỉ là một chuỗi lệnh kỹ thuật. Người trực có thể phải:

- Xác định mức độ ảnh hưởng và mở incident;
- Tập hợp đúng vai trò và phân công workstream;
- Kiểm tra telemetry, logs, traces và dependency status;
- Giảm tải, bật safe mode hoặc áp dụng workaround;
- Phối hợp vendor và các nhóm nội bộ;
- Bảo vệ dữ liệu, giao dịch và quyền truy cập;
- Cập nhật stakeholder/khách hàng;
- Xác nhận phục hồi và quản lý công việc tồn;
- Tổ chức postmortem và theo dõi action items.

Một tài liệu đơn lẻ chứa tất cả các bước cho mọi tình huống dễ trở thành danh sách khổng lồ. Ngược lại, chỉ có các hướng dẫn kỹ thuật rời rạc khiến đội ứng phó thiếu command structure và không biết lúc nào nên gọi ai.

### 1.1. Runbook giải quyết tính nhất quán của thao tác

Runbook hữu ích khi một công việc có thể mô tả thành quy trình tương đối rõ:

- Kiểm tra trạng thái một dependency;
- Xác minh DNS/TLS;
- Thu thập evidence pack;
- Đối soát giao dịch UNKNOWN;
- Drain queue theo giới hạn;
- Restart một worker theo điều kiện;
- Kiểm tra replication lag;
- Rollback một deployment đã được phê duyệt.

Người thực hiện cần biết điều kiện trước, lệnh hoặc thao tác, output mong đợi, lỗi thường gặp và cách dừng an toàn.

### 1.2. Playbook giải quyết nhu cầu điều phối

Playbook hữu ích khi tình huống cần nhiều vai trò, nhiều lựa chọn hoặc quyết định dựa trên tác động:

- Payment provider suy giảm;
- Nhiều region cùng timeout;
- Rò rỉ credential hoặc nghi ngờ security incident;
- Database failover;
- Mất khả năng đăng nhập công cụ ứng phó;
- Nhiều vendor cùng tham gia;
- Khôi phục dịch vụ sau outage diện rộng.

Người điều phối cần biết mục tiêu, vai trò, workstream, decision points, escalation, communication và điều kiện chuyển trạng thái.

## 2. So sánh runbook và playbook

| Chiều | Runbook thao tác | Playbook điều phối ứng phó |
| --- | --- | --- |
| Câu hỏi chính | Thực hiện một việc cụ thể như thế nào? | Tổ chức phản ứng trước tình huống này ra sao? |
| Trọng tâm | Quy trình, lệnh, kiểm tra, kết quả | Mục tiêu, vai trò, ưu tiên, quyết định, phối hợp |
| Trigger | Một task hoặc điều kiện kỹ thuật | Một loại sự cố hoặc ngưỡng tác động |
| Độc giả chính | Operator, on-call, kỹ sư chuyên môn | IC, incident team, service owner, stakeholder leads |
| Cấu trúc | Preconditions → steps → verification → rollback | Trigger → command → assess → workstreams → decisions → recovery |
| Tính lặp lại | Thường cao hơn | Có thể thay đổi theo scope và severity |
| Phán đoán | Hạn chế trong phạm vi procedure | Cao hơn; cần đánh giá evidence và trade-offs |
| Quyền hạn | Nêu ai được chạy/thay đổi | Nêu ai chỉ huy, ai phê duyệt, ai thực hiện |
| Đầu ra | Một task hoàn thành và được xác minh | Incident được điều phối qua các trạng thái |
| Automation | Có thể tự động hóa các bước xác định | Có thể gọi automation nhưng cần orchestration/approval |
| Kiểm thử | Procedure test, command validation, rollback test | Tabletop, scenario exercise, cross-team drill |
| Cập nhật | Khi command, config, tool hoặc dependency thay đổi | Khi policy, roles, escalation, scenario hoặc lessons thay đổi |

### 2.1. Ranh giới không tuyệt đối

Một runbook có thể chứa decision tree nhỏ, ví dụ chọn region theo health check. Một playbook có thể chứa một số thao tác chi tiết. Điều đó không làm sai tài liệu nếu người đọc vẫn nhận ra:

- Phần nào là procedure có thể lặp lại;
- Phần nào là quyết định cần người có thẩm quyền;
- Điều kiện nào phải dừng và escalation;
- Runbook chuyên sâu nào cần mở tiếp.

Nếu một tài liệu có quá nhiều mục tiêu, nhiều vai trò và nhiều nhánh tình huống, hãy tách phần điều phối và procedure thành tài liệu riêng rồi liên kết chúng.

### 2.2. Tên file không quyết định bản chất

Tài liệu tên “database-playbook” nhưng chỉ có 8 bước restart database có thể thực chất là runbook. Tài liệu tên “incident-runbook” nhưng tổ chức IC, severity, communications và workstreams có thể thực chất là playbook. Đặt tên theo nội dung và cách sử dụng; nếu tên cũ đã quen thuộc, bổ sung loại tài liệu trong metadata/heading.

## 3. Mối quan hệ giữa playbook và runbook

Một playbook điều phối các workstream; mỗi workstream có thể gọi một hoặc nhiều runbook.

~~~mermaid
flowchart TD
    ALERT["Alert / customer report"] --> PB["Incident response playbook"]
    PB --> IC["Incident Commander and roles"]
    PB --> IMPACT["Assess severity and impact"]
    PB --> WS1["Observability workstream"]
    PB --> WS2["Platform / network workstream"]
    PB --> WS3["Service / data workstream"]
    PB --> WS4["Vendor / communications workstream"]
    WS1 --> RB1["Runbook: collect logs, metrics, traces"]
    WS2 --> RB2["Runbook: verify DNS / TLS / egress"]
    WS3 --> RB3["Runbook: inspect pending operations"]
    WS3 --> RB4["Runbook: bounded queue drain"]
    WS4 --> RB5["Runbook: open vendor support case"]
    PB --> DEC["Decision log / recovery gates"]
    DEC --> CLOSE["Verify recovery and closeout"]
~~~

### 3.1. Playbook là bản đồ điều phối

Playbook không cần lặp lại toàn bộ lệnh truy vấn, câu lệnh CLI hay hướng dẫn thao tác trong từng công cụ. Nó xác định:

- Khi nào gọi runbook;
- Ai chịu trách nhiệm chạy;
- Evidence nào cần trả lại;
- Kết quả nào ảnh hưởng decision point;
- Khi nào cần escalation hoặc dừng.

### 3.2. Runbook không tự quyết định incident strategy

Runbook có thể hướng dẫn cách thực hiện failover đã được phê duyệt, nhưng không nên tự tuyên bố rằng mọi incident đều phải failover. Playbook/IC và approval policy quyết định có dùng phương án đó trong tình huống hiện tại hay không.

### 3.3. Một runbook có thể được gọi từ nhiều playbook

Ví dụ runbook “xác minh database replication” có thể được dùng trong:

- Database failover playbook;
- Payment incident playbook;
- Data integrity incident playbook;
- Regional outage playbook.

Giữ một nguồn procedure chuẩn giúp tránh các bản sao khác nhau dần theo thời gian.

## 4. Khi nào nên tạo runbook?

Tạo hoặc cập nhật runbook khi:

- Một thao tác được lặp lại trong on-call;
- Có nhiều bước dễ quên hoặc dễ thực hiện sai;
- Cần evidence đầu ra có định dạng nhất quán;
- Có điều kiện trước/sau rõ;
- Có lệnh hoặc thay đổi cần kiểm soát;
- Một task cần handoff giữa nhiều người;
- Một thao tác có thể tự động hóa an toàn.

### 4.1. Dấu hiệu task phù hợp

Một task thường phù hợp với runbook nếu có:

1. Trigger hoặc mục tiêu rõ;
2. Preconditions có thể kiểm tra;
3. Bước thực hiện theo thứ tự;
4. Expected output;
5. Verification;
6. Error handling/rollback;
7. Owner và quyền thực hiện.

### 4.2. Ví dụ task

- Kiểm tra certificate expiry;
- Thu thập 10 provider request IDs đại diện;
- Kiểm tra queue oldest age và DLQ;
- Restart một deployment theo rolling strategy đã duyệt;
- Chạy status query cho payment UNKNOWN;
- Kiểm tra backup/replication status;
- Re-enable một consumer sau khi recovery gate pass.

### 4.3. Không tạo runbook cho một hành động không có điều kiện an toàn

Nếu thao tác có thể xóa dữ liệu, gây side effect, ảnh hưởng toàn bộ traffic hoặc thay đổi quyền, runbook cần nêu authority, scope, approval và rollback. Nếu không thể xác định điều kiện an toàn, tài liệu phải yêu cầu escalation thay vì đưa một lệnh “cứ chạy”.

## 5. Khi nào nên tạo playbook?

Tạo playbook khi một loại tình huống cần phối hợp nhiều vai trò hoặc có các quyết định phụ thuộc impact:

- Nhiều service/region bị ảnh hưởng;
- Có customer/business impact cần phân cấp;
- Có nhiều dependency/vendor;
- Cần Incident Command và workstream;
- Có các phương án mitigation khác nhau;
- Có truyền thông nội bộ/khách hàng;
- Cần quyết định recovery/closeout.

### 5.1. Dấu hiệu scenario phù hợp

- Alert có thể đại diện cho nhiều nguyên nhân;
- Một nhóm kỹ thuật không thể tự giải quyết toàn bộ;
- Thứ tự ưu tiên phụ thuộc severity và blast radius;
- Có nhiều lựa chọn với trade-off;
- Cần approval từ service/data/security/business owner;
- Cần phối hợp bên ngoài hoặc nhiều ca trực.

### 5.2. Ví dụ playbook

- Major service outage;
- Payment dependency degradation;
- Database failover;
- Regional network incident;
- Security-related service incident;
- Multi-vendor incident;
- Recovery after prolonged outage.

### 5.3. Không tạo playbook quá chung chung

“Mọi sự cố” thường quá rộng để hướng dẫn hữu ích. Có thể có một incident command framework chung, sau đó là các playbook theo scenario như payment, database, region, security hoặc vendor outage. Scenario playbook cần nêu trigger và decision points riêng.

## 6. Cấu trúc chuẩn của runbook thao tác

Một runbook cần giúp operator thực hiện đúng một task mà không phải suy đoán ý định tác giả.

### 6.1. Metadata

- Title và ID;
- Loại tài liệu: operational runbook;
- Service/component/environment;
- Owner và backup;
- Version, last reviewed, next review;
- Trigger/use case;
- Required access/tools;
- Risk/impact classification;
- Related playbooks và runbooks.

### 6.2. Nội dung

1. **Purpose:** task này giải quyết việc gì?
2. **When to use:** trigger và scope;
3. **When not to use:** điều kiện cần escalation;
4. **Preconditions:** quyền, health, backup, change approval;
5. **Inputs:** environment, account, region, IDs;
6. **Procedure:** các bước rõ, đánh số;
7. **Expected result:** output mong đợi;
8. **Verification:** cách chứng minh task thành công;
9. **Failure handling:** lỗi thường gặp và next action;
10. **Stop conditions:** khi nào dừng;
11. **Rollback/cleanup:** cách khôi phục trạng thái;
12. **Evidence:** dữ liệu cần ghi vào incident record;
13. **Escalation:** owner/contact khi procedure không phù hợp.

### 6.3. Mỗi bước cần nói đủ

Một bước tốt có:

- **Action:** làm gì;
- **Target:** ở environment/component nào;
- **Expected output:** kết quả bình thường;
- **Failure signal:** dấu hiệu bất thường;
- **Next action:** tiếp tục, dừng hay escalation.

Không viết “kiểm tra hệ thống” mà không chỉ rõ dashboard, metric, scope và tiêu chí.

## 7. Cấu trúc chuẩn của playbook điều phối ứng phó

Playbook cần giúp IC và incident team tổ chức hành động trong một scenario có thể thay đổi theo evidence.

### 7.1. Metadata

- Title và ID;
- Loại tài liệu: incident response playbook;
- Scenario và affected services;
- Trigger/activation criteria;
- Incident owner/maintainer;
- Version, last reviewed, next review;
- Related policies, service maps, runbooks;
- Escalation/support contacts.

### 7.2. Nội dung

1. **Purpose and scope:** scenario nào được bao phủ?
2. **Activation criteria:** khi nào kích hoạt?
3. **Initial objectives:** bảo vệ người dùng/dữ liệu, giảm tác động;
4. **Command structure:** IC, technical, data, communications, scribe;
5. **Initial assessment:** impact, severity, blast radius;
6. **Workstreams:** các nhánh điều tra song song;
7. **Decision points:** lựa chọn, điều kiện và thẩm quyền;
8. **Mitigation options:** safe mode, load shed, failover, workaround;
9. **Communications:** audience, cadence, approved message owner;
10. **Recovery gates:** tiêu chí phục hồi;
11. **Closeout:** backlog, handoff, postmortem;
12. **Linked runbooks:** procedure cụ thể cho từng task.

### 7.3. Playbook không phải kịch bản cứng

Không thể dự đoán mọi incident. Playbook cung cấp mục tiêu, vai trò, lựa chọn và guardrails; IC điều chỉnh dựa trên bằng chứng, policy và thẩm quyền. Nếu một nhánh không phù hợp, ghi lý do và chọn nhánh khác an toàn.

## 8. Trigger và điều kiện kích hoạt

Runbook thường bắt đầu từ một task; playbook bắt đầu từ một scenario hoặc điều kiện ảnh hưởng.

### 8.1. Trigger của runbook

Ví dụ:

- Alert TLS certificate còn dưới ngưỡng;
- On-call cần tra một provider request reference;
- Queue oldest age vượt threshold;
- Cần kiểm tra database replication lag.

Trigger cần nói rõ environment, scope, precondition và khi nào không áp dụng.

### 8.2. Trigger của playbook

Ví dụ:

- Timely completion của payment giảm dưới SLO trong cửa sổ đủ mẫu;
- Nhiều service cùng mất kết nối tới shared dependency;
- Có nghi ngờ mất tính toàn vẹn dữ liệu;
- Incident vượt một mức severity cần Incident Command;
- Vendor outage ảnh hưởng journey critical.

Activation criteria nên dựa trên impact/risk và policy, không chỉ một alert đơn lẻ.

### 8.3. Trigger không phải bằng chứng nguyên nhân

Alert “PSP timeout tăng” có thể kích hoạt payment dependency playbook. Nó không chứng minh PSP là nguyên nhân. Playbook phải mở các workstream để xác định failure domain.

## 9. Quyền quyết định: procedure không trao quyền

Một trong những lỗi nguy hiểm nhất là hiểu rằng vì runbook có lệnh, người đọc đương nhiên được phép chạy lệnh đó.

### 9.1. Ghi quyền theo hành động

| Hành động | Thực hiện | Approval có thể cần |
| --- | --- | --- |
| Đọc dashboard/log | On-call được cấp quyền | Theo access policy |
| Thu thập evidence đã redaction | Incident role được chỉ định | Security/Privacy nếu cần |
| Restart một instance | Authorized operator | Theo change/incident policy |
| Scale deployment | Platform operator | IC/change approver theo blast radius |
| Chuyển traffic/region | Authorized network/service owner | Incident/change authority |
| Tắt WAF/security control | Security authority | Security approver |
| Replay payment/booking | Authorized business/data operator | Data/Business Owner |
| Xóa queue/DLQ | Queue owner | Business/data approval; thường cần escalation |
| Failover database writer | DB operator | DB authority/IC theo policy |

### 9.2. Phân biệt operator và approver

Người chạy lệnh không nhất thiết là người phê duyệt. Runbook phải ghi rõ ai thực hiện, ai approve, ai verify. Playbook phải nêu ai có quyền quyết định giữa các phương án ứng phó.

### 9.3. Emergency authority

Nếu tổ chức có emergency change policy, playbook/runbook phải trỏ tới policy đó và ghi yêu cầu audit, scope, expiry và review sau hành động. Không tự tạo quyền khẩn cấp mới bằng một câu trong tài liệu.

## 10. Phân biệt command, coordination và execution

Trong Incident Command:

- **Incident Commander:** điều phối mục tiêu, ưu tiên, quyết định và checkpoint;
- **Technical Lead:** tổ chức điều tra kỹ thuật và đề xuất mitigation;
- **Workstream Lead:** sở hữu một nhánh công việc;
- **Operator:** thực hiện procedure trong phạm vi quyền;
- **Approver:** phê duyệt thay đổi/rủi ro theo policy;
- **Scribe:** ghi timeline, decision và action;
- **Communications Lead:** chuẩn bị và phát hành thông tin theo phê duyệt.

Playbook xác định command structure và cách giao việc. Runbook cung cấp procedure cho operator. Một người có thể giữ nhiều vai trò trong incident nhỏ, nhưng cần nói rõ ai đang giữ vai trò nào.

## 11. Decision point trong playbook và step trong runbook

Đây là hai loại chỉ dẫn dễ bị nhầm.

### 11.1. Decision point

Playbook có thể hỏi:

- Có đủ evidence để xác định blast radius không?
- Tác động có đạt ngưỡng severity cần mở incident?
- Có nên bật degraded mode hoặc load shedding?
- Có đủ readiness để failover?
- Có thể mở lại traffic hay phải giữ safe mode?
- Có cần Security/Legal/Business Owner tham gia?

Mỗi quyết định cần options, evidence, trade-offs, approver và stop condition.

### 11.2. Procedure step

Runbook có thể hướng dẫn:

- Mở dashboard cụ thể;
- Lọc theo service/region/account;
- Chạy query/command đã được kiểm thử;
- Ghi output và timestamp;
- Xác minh metric sau thay đổi;
- Dừng và escalation nếu output không khớp.

### 11.3. Ví dụ kết hợp

Playbook nói: “Nếu user impact lan sang nhiều region và local mitigation không hiệu quả, IC cùng Platform Owner đánh giá failover; chỉ thực hiện khi data/replication gate đạt.”

Runbook được liên kết nói: “Kiểm tra replication lag, xác minh writer ownership, chuẩn bị target, thực hiện failover qua quy trình được phê duyệt, kiểm tra read/write và rollback criteria.”

## 12. Liên kết tài liệu và tránh trùng lặp

Một hệ thống tài liệu tốt có thể tổ chức:

~~~mermaid
flowchart TD
    INDEX["Service documentation index"] --> POLICY["Incident policy / command framework"]
    INDEX --> PB1["Payment incident playbook"]
    INDEX --> PB2["Database failover playbook"]
    INDEX --> PB3["Regional outage playbook"]
    PB1 --> RB1["Runbook: payment status query"]
    PB1 --> RB2["Runbook: vendor evidence pack"]
    PB1 --> RB3["Runbook: bounded retry control"]
    PB2 --> RB4["Runbook: replication verification"]
    PB2 --> RB5["Runbook: database failover procedure"]
    PB3 --> RB6["Runbook: DNS / traffic verification"]
    PB3 --> RB7["Runbook: regional traffic shift"]
~~~

### 12.1. Single source of truth

Một procedure được dùng ở nhiều playbook nên có một bản chuẩn. Playbook trỏ tới runbook bằng link/ID và nêu phiên bản hoặc compatibility nếu cần. Không copy/paste cùng một lệnh vào năm tài liệu.

### 12.2. Liên kết hai chiều

- Playbook liên kết tới runbook được gọi;
- Runbook nêu scenario/playbook nào thường gọi nó;
- Cả hai liên kết tới policy, service map và escalation route phù hợp.

### 12.3. Liên kết phải bền vững

Dùng URL/ID ổn định hoặc repository path được quản lý. Kiểm tra link khi đổi tên/move file. Một playbook có link hỏng tới runbook failover có thể gây chậm trễ trong incident.

## 13. Evidence và output giữa playbook với runbook

Playbook giao một task cho workstream; runbook trả lại kết quả có thể dùng để ra quyết định.

### 13.1. Đầu ra của runbook

Một kết quả tốt nên gồm:

- Task/runbook ID và version;
- Người thực hiện và thời điểm;
- Environment, component, region/account;
- Inputs và command/query đã dùng (nếu được phép lưu);
- Output chính và nguồn;
- Expected vs actual;
- Kết quả PASS/FAIL/INCONCLUSIVE;
- Stop condition đã gặp hay chưa;
- Evidence reference;
- Next action hoặc escalation.

### 13.2. Không chỉ trả “đã kiểm tra”

Ví dụ kết quả hữu ích:

“Runbook RB-DNS-02 v1.4 đã chạy lúc 03:12 UTC ở resolver region A. 20/20 lookup trả đúng record; median 8 ms, max 14 ms; resolver B chưa kiểm tra. Kết quả PASS trong phạm vi resolver A; không loại trừ stale connection hoặc resolver khác.”

### 13.3. Playbook dùng output để cập nhật tình huống

IC/Technical Lead tổng hợp kết quả từ các runbook, cập nhật hypothesis/confidence, impact, decision log và next workstream. Không coi một runbook PASS là bằng chứng toàn bộ incident đã được giải quyết.

## 14. Automation trong runbook và playbook

Automation có thể giảm thao tác thủ công và lỗi nhập liệu, nhưng cần phân biệt **automation thực hiện procedure** với **automation điều phối hoặc quyết định**.

### 14.1. Automation phù hợp với runbook

- Thu thập metrics/logs/traces theo scope;
- Kiểm tra certificate/DNS/replication;
- Tạo evidence bundle đã redaction;
- Kiểm tra queue depth/oldest age;
- Chạy health/read-only probes;
- Thực hiện rolling restart đã được phê duyệt;
- Tạo support case draft hoặc incident timeline entry.

### 14.2. Automation trong playbook

Playbook có thể gọi workflow để:

- Tạo incident channel/bridge;
- Gán role và mở checklist;
- Tạo các workstream tasks;
- Thu thập status từ nhiều nguồn;
- Nhắc checkpoint;
- Tổng hợp impact và action status.

Các hành động thay đổi production hoặc ảnh hưởng khách hàng vẫn cần policy/authority phù hợp.

### 14.3. Automation guardrails

Mỗi automation cần nêu:

- Trigger và scope;
- Identity/service account;
- Least privilege;
- Preconditions;
- Dry-run/preview nếu phù hợp;
- Rate/concurrency limit;
- Timeout/retry/cancellation;
- Human approval khi rủi ro yêu cầu;
- Audit trail;
- Stop conditions;
- Rollback/compensation;
- Verification và owner.

### 14.4. Không tự động hóa quyết định mơ hồ

Không tự failover chỉ vì status page xanh; không tự xóa DLQ để giảm queue depth; không tự replay payment UNKNOWN; không tự tắt security control chỉ vì request bị chặn. Nếu automation không thể xác minh điều kiện an toàn, nó phải dừng và yêu cầu người có thẩm quyền đánh giá.

## 15. Cấu trúc ví dụ: runbook kiểm tra dependency

~~~markdown
# Runbook: Kiểm tra health của payment dependency

**ID:** RB-PAY-HEALTH-01
**Type:** Operational runbook
**Owner:** Payments On-call
**Version:** 1.2
**Use when:** Payment dependency alert hoặc được gọi từ Payment Incident Playbook

## Purpose
Thu thập bằng chứng về endpoint, latency, errors và request references.

## Preconditions
- Đã xác định production account alias và region.
- Có quyền read-only tới dashboard/log/trace.
- Không gửi PII, secret hoặc full payment payload.

## Procedure
1. Ghi internal incident ID và time window UTC.
2. Kiểm tra endpoint/method và client version.
3. Lấy request count, p95/p99, timeout, 429 và 5xx.
4. Chọn request references đại diện theo pattern.
5. Đối chiếu client phase timing và provider reference.
6. Ghi sample count, source freshness và cohort.

## Expected result
Có evidence index, scope và danh sách facts/unknowns.

## Stop conditions
- Không xác định được account/scope.
- Dashboard stale hoặc không đủ sample.
- Evidence có secret/PII chưa redaction.

## Escalation
Bàn giao Vendor Liaison/Technical Lead để mở support case hoặc chọn phép kiểm tra khác.
~~~

Đây là mẫu minh họa, không phải lệnh vận hành production. Runbook thực tế cần tên dashboard, metric, query và quyền truy cập đã được kiểm thử.

## 16. Cấu trúc ví dụ: playbook payment incident

~~~markdown
# Playbook: Payment dependency degradation

**ID:** PB-PAY-INC-01
**Type:** Incident response playbook
**Owner:** Payments Service Owner

## Activation
- Timely payment completion giảm theo impact policy.
- Timeout/429/5xx tăng hoặc payment state UNKNOWN.

## Objectives
1. Bảo vệ khách hàng và trạng thái giao dịch.
2. Giảm tác động và ngăn retry amplification.
3. Xác định failure domain bằng evidence.
4. Khôi phục an toàn và đối soát công việc tồn.

## Command
- IC: severity, priorities, decisions, cadence.
- Technical Lead: workstreams and technical hypotheses.
- Vendor Liaison: vendor cases and escalation.
- Data Owner: UNKNOWN, duplicates, reconciliation.
- Communications: approved customer/stakeholder updates.
- Scribe: timeline and decision log.

## Workstreams
- Client/gateway and network path.
- Payment adapter and retry behavior.
- Provider/account/region status.
- Ledger, callback and reconciliation.

## Decision points
- Is the impact within activation criteria?
- Should admission/retry be limited?
- Is failover safe for stateful operations?
- Have recovery gates passed?
- Can backlog draining begin?

## Linked runbooks
- RB-PAY-HEALTH-01: inspect payment dependency.
- RB-PAY-UNKNOWN-02: reconcile unknown transactions.
- RB-QUEUE-DRAIN-03: bounded queue drain.

## Recovery and closeout
- Verify timely valid completion and data integrity.
- Reconcile UNKNOWN and callbacks.
- Communicate verified status.
- Record follow-up actions and schedule postmortem.
~~~

Playbook này minh họa phần điều phối. Các trigger, severity threshold, quyền và runbook links thực tế phải theo policy của tổ chức.

## 17. Cách viết step trong runbook rõ ràng

### 17.1. Dùng động từ cụ thể

Ưu tiên:

- Mở dashboard X;
- Chọn environment production;
- Lọc theo region A và endpoint B;
- Ghi timestamp UTC;
- So sánh p95/p99 với baseline;
- Dừng nếu freshness vượt giới hạn;
- Gọi owner Y nếu condition Z xảy ra.

Tránh:

- Kiểm tra xem có vấn đề không;
- Đảm bảo hệ thống bình thường;
- Chạy lệnh phù hợp;
- Nếu lỗi thì xử lý như thường lệ.

### 17.2. Tách lệnh đọc và lệnh thay đổi

Nếu runbook có CLI/API commands, đánh dấu rõ:

- Read-only inspection;
- Dry-run/preview;
- Mutating action;
- Destructive action;
- Rollback/compensation.

Không đặt lệnh xóa/ghi đè cạnh lệnh đọc mà không cảnh báo, approval và xác nhận target.

### 17.3. Nêu expected output

Người trực cần biết output nào là bình thường, output nào yêu cầu dừng. Nếu output phụ thuộc version hoặc environment, ghi phiên bản và nguồn tham chiếu.

### 17.4. Lệnh cần có scope rõ

Không dùng ví dụ command có wildcard rộng hoặc placeholder mơ hồ mà người đọc có thể chạy nhầm. Đánh dấu placeholder bằng cú pháp dễ nhận ra và hướng dẫn thay thế; nếu thiếu input an toàn, yêu cầu escalation.

## 18. Cách viết decision point trong playbook

### 18.1. Câu hỏi trước, lựa chọn sau

Ví dụ: “Có đủ bằng chứng để failover không?”

Evidence cần:

- Primary path thực sự suy giảm;
- Secondary path đã được kiểm tra;
- Capacity/quota đủ;
- Data replication và writer ownership rõ;
- Stateful operations có idempotency/reconciliation;
- Approver có thẩm quyền.

Options có thể là:

- Continue safe mode;
- Limited canary;
- Failover theo runbook đã duyệt;
- Escalate vì chưa đủ evidence.

### 18.2. Ghi trade-off

Mỗi option nêu:

- Lợi ích kỳ vọng;
- Blast radius;
- Rủi ro dữ liệu/bảo mật;
- Phụ thuộc;
- Cách rollback;
- Thời gian quan sát;
- Người approve và verify.

### 18.3. Decision log

Playbook nên yêu cầu ghi:

- Decision ID;
- Timestamp/timezone;
- Evidence và scope;
- Options đã cân nhắc;
- Quyết định và lý do;
- Approver/operator;
- Stop conditions;
- Review/expiry time.

Không chỉ ghi “IC đồng ý” mà thiếu phạm vi và căn cứ.

## 19. Quản lý owner, version và freshness

Runbook sai có thể khiến operator làm hỏng dữ liệu; playbook lỗi thời có thể khiến cả đội gọi sai người hoặc chọn sai chiến lược. Cả hai phải có owner và chu kỳ review.

### 19.1. Ownership

Mỗi tài liệu cần:

- Một accountable owner chịu trách nhiệm nội dung;
- Technical reviewer cho procedure hoặc scenario;
- Security/Data/Business reviewer khi có rủi ro liên quan;
- Backup/maintainer;
- Kênh feedback và cách báo tài liệu sai.

Không dùng “team SRE” làm owner duy nhất nếu không có người chịu trách nhiệm cập nhật.

### 19.2. Version và lịch sử thay đổi

Ghi version, ngày hiệu lực, người review và change summary. Với runbook có lệnh/automation, liên kết tới commit hoặc release đã kiểm thử. Với playbook, ghi policy/role/escalation changes liên quan.

### 19.3. Review theo trigger

Review khi:

- Service architecture/dependency thay đổi;
- Endpoint, dashboard, CLI, API hoặc tool đổi;
- Incident policy/severity/role thay đổi;
- Vendor contract/support tier/contact thay đổi;
- Runbook được dùng nhưng bước không còn đúng;
- Postmortem phát hiện gap;
- Automation hoặc permission thay đổi.

Không chỉ review theo lịch năm nếu service thay đổi thường xuyên.

### 19.4. Freshness signal

Hiển thị:

- Last reviewed;
- Next review due;
- Owner;
- Last successfully tested;
- Dependencies/links chưa xác minh;
- Known limitations.

Nếu runbook có thao tác rủi ro cao quá hạn kiểm thử, playbook nên yêu cầu owner xác minh trước khi dùng hoặc escalation.

## 20. Kiểm thử runbook

Runbook cần được kiểm thử trong môi trường phù hợp trước khi dùng làm procedure ứng phó.

### 20.1. Các cấp kiểm thử

| Cấp | Cách kiểm tra | Mục tiêu |
| --- | --- | --- |
| Static review | Review câu chữ, links, placeholders, permissions | Phát hiện mơ hồ/sai scope |
| Read-through | Người khác làm theo trên giấy | Kiểm tra khả năng hiểu |
| Sandbox test | Chạy procedure ở test environment | Xác minh command/API/output |
| Dry-run | Chạy preview/read-only nếu có | Xác minh target và dự kiến thay đổi |
| Controlled test | Thực hiện trong scope được duyệt | Kiểm tra end-to-end và rollback |
| Production verification | Xác nhận bước quan sát an toàn | Kiểm tra dashboard/metric thực tế |

### 20.2. Kiểm tra cả failure path

Không chỉ kiểm tra đường thành công. Hãy xác minh:

- Permission denied;
- Missing dependency/credential;
- Timeout;
- Empty/partial output;
- Stale dashboard;
- Wrong environment/region;
- Rollback thất bại;
- Operator dừng giữa quy trình.

Runbook phải nói cách dừng và ai cần gọi khi gặp những trường hợp này.

### 20.3. Không test destructive action trên production tùy tiện

Restart, failover, delete, replay, revoke credential hoặc traffic shift cần môi trường/scope/approval phù hợp. Test procedure không tự tạo quyền thay đổi production.

## 21. Kiểm thử playbook

Playbook kiểm tra năng lực phối hợp và ra quyết định, không chỉ việc đọc hết checklist.

### 21.1. Các hình thức

- **Walkthrough:** đọc playbook và rà logic/roles/links;
- **Tabletop:** thảo luận scenario với inject;
- **Functional exercise:** một phần team thực hiện quy trình thật trong môi trường test;
- **Game day:** tạo điều kiện lỗi có kiểm soát để kiểm tra ứng phó;
- **Live incident review:** đánh giá playbook sau incident thực tế.

### 21.2. Điều cần đánh giá

- Kích hoạt có đúng trigger không?
- Có xác định IC và roles nhanh không?
- Severity/impact có được đánh giá từ evidence?
- Workstream có owner và checkpoint?
- Decision point có đủ thông tin và authority?
- Runbook links có đúng và dùng được?
- Communications có đúng audience/cadence?
- Recovery gates có bảo vệ dữ liệu?
- Handoff/closeout có đầy đủ?

### 21.3. Tabletop không chứng minh command đã hoạt động thật

Tabletop kiểm tra hiểu biết và coordination. Nó không chứng minh quyền truy cập, tool, paging, bridge, automation hay vendor support route thực sự hoạt động. Cần functional test hoặc game day phù hợp để kiểm tra các yếu tố đó.

## 22. Đo chất lượng runbook và playbook

Đo chất lượng dựa trên hiệu quả khi sử dụng, không phải số trang hoặc số checklist.

### 22.1. Chỉ số cho runbook

- Task completion rate;
- Procedure error/step retry rate;
- Thời gian từ bắt đầu tới verified result;
- Số lần phải escalation vì thiếu thông tin;
- Tỷ lệ command/API còn hợp lệ;
- Link/permission failure rate;
- Rollback success;
- Last tested age.

### 22.2. Chỉ số cho playbook

- Time to declare/activate;
- Time to assign IC/workstreams;
- Time to first useful assessment;
- Decision latency;
- Time to mitigation;
- Handoff completeness;
- Stakeholder update timeliness;
- Recovery gate compliance;
- Tabletop/game-day findings closed.

### 22.3. Tránh vanity metrics

“Có 100 runbooks” không chứng minh đội xử lý tốt. “100% checklist được tick” cũng không chứng minh quyết định đúng. Cần đánh giá outcome, safety, clarity, time-to-action và khả năng tái lập.

## 23. Anti-patterns thường gặp

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Một tài liệu dài cho mọi sự cố | Khó tìm phần cần dùng | Framework chung + scenario playbooks + task runbooks |
| Playbook chỉ là danh sách lệnh | Thiếu command/decision | Thêm roles, impact, workstreams và gates |
| Runbook chỉ ghi “kiểm tra” | Operator phải tự đoán | Nêu dashboard, metric, scope, expected output |
| Runbook không có stop condition | Tiếp tục khi dữ liệu/permission sai | Thêm hard stop và escalation |
| Playbook quyết định thay đổi không có authority | Rủi ro production | Nêu approver theo policy |
| Copy procedure sang nhiều playbooks | Các bản lệch nhau | Một runbook chuẩn, link từ nhiều playbooks |
| Không có owner/last reviewed | Tài liệu lỗi thời | Owner, review date và tested version |
| Link tới dashboard cá nhân | On-call không truy cập được | Link ổn định, role-based access |
| Lệnh có placeholder mơ hồ | Chạy nhầm environment | Validate target, explicit inputs, dry-run |
| Tự động hóa mọi decision | Hành động sai khi context đổi | Guardrails, bounded scope, human approval |
| Checklist không có evidence | Tick nhưng không chứng minh | Ghi output/source/timestamp |
| Không cập nhật sau incident | Cùng lỗi lặp lại | Action owner, deadline và retest |

## 24. Một playbook có thể điều phối nhiều runbook

Ví dụ payment dependency incident:

| Workstream | Runbook | Output trả về playbook |
| --- | --- | --- |
| Observability | RB-OBS-01: thu thập SLI/trace | Impact, time window, sample, cohort |
| Network | RB-NET-02: xác minh DNS/TLS/egress | Kết quả từng phase, resolver/region |
| Payment | RB-PAY-03: tra request reference | Provider receipt/status |
| Data | RB-DATA-04: đối soát UNKNOWN | Final state hoặc reconciliation owner |
| Queue | RB-QUEUE-05: bounded drain | Backlog, oldest age, throughput |
| Vendor | RB-VENDOR-06: mở support case | Case ID, priority, owner, checkpoint |
| Recovery | RB-REC-07: staged traffic ramp | Gate result, stage, stop conditions |

Playbook không cần chứa chi tiết từng query. Nó xác định lúc nào gọi mỗi runbook và kết quả nào ảnh hưởng quyết định.

## 25. Tình huống xuyên suốt: payment timeout

### 25.1. Phát hiện

Alert cho thấy timely payment completion giảm, gateway timeout tăng và một số operation UNKNOWN. Đây là trigger để IC xem xét kích hoạt Payment Incident Playbook.

### 25.2. Playbook điều phối

IC:

1. Xác nhận impact và severity theo policy;
2. Gọi Technical Lead, Vendor Liaison, Data Owner, Communications và Scribe;
3. Mở workstream network, payment adapter, provider và ledger;
4. Đặt mục tiêu bảo vệ giao dịch và giảm retry amplification;
5. Quyết định giữ safe mode trong khi thu thập evidence;
6. Đặt checkpoint và stakeholder update.

### 25.3. Runbook được gọi

- Observability runbook thu thập SLI/trace và evidence;
- Network runbook kiểm tra DNS/TLS/egress;
- Payment runbook tra provider references;
- Data runbook kiểm tra transaction UNKNOWN;
- Vendor runbook mở case qua secure support route.

Mỗi runbook trả output có scope, timestamp, source và kết quả PASS/FAIL/INCONCLUSIVE.

### 25.4. Quyết định

Nếu provider 429 tăng theo merchant account, IC và Payments Owner đánh giá giảm admission/retry. Nếu ledger còn UNKNOWN, Data Owner yêu cầu reconciliation trước khi replay. Nếu network path lỗi, Platform Owner đánh giá mitigation riêng.

Playbook điều phối các lựa chọn; runbook hướng dẫn thực hiện thao tác được phê duyệt.

### 25.5. Recovery

Playbook yêu cầu recovery gates: provider scope/quota, network, latency/errors, data integrity, queue và telemetry. Khi gates đạt, gọi runbook staged ramp và bounded queue drain. IC giữ incident ở Monitoring tới khi business outcomes được xác nhận.

## 26. Tình huống: database failover

### 26.1. Playbook

Database failover playbook cần:

- Activation criteria và blast radius;
- IC/DB lead/application owners;
- Read/write impact và data risk;
- Decision point về failover;
- Replication/writer gates;
- Communications và dependent service coordination;
- Recovery/consistency/closeout.

### 26.2. Runbooks liên quan

- Kiểm tra replication lag;
- Xác minh leader/writer ownership;
- Chuẩn bị failover target;
- Thực hiện promotion theo procedure;
- Cập nhật connection endpoints;
- Verify read/write/replication;
- Reconcile transaction state.

Không đưa một lệnh promote database vào playbook như thể mọi outage đều cần chạy lệnh đó. Decision và approval phải xảy ra trước procedure.

## 27. Tình huống: nghi ngờ security incident

Playbook security-related incident điều phối Security Incident Commander/Incident Commander theo policy, Security, Legal/Privacy, Service Owner, Communications và các workstream. Nó quyết định containment priorities, evidence preservation, access control, notification assessment và recovery gates.

Runbook có thể hướng dẫn:

- Thu thập audit logs;
- Rotate/revoke credential theo quy trình;
- Disable một integration account;
- Preserve forensic evidence;
- Verify key/certificate rotation;
- Restore service access sau approval.

Không để runbook tự xóa log, xóa tài khoản hoặc phát thông báo breach nếu chưa có thẩm quyền và quy trình tương ứng.

## 28. Tình huống: nhiều vendor và shared dependency

Playbook multi-vendor incident xác định IC, Vendor Liaison, workstreams, evidence sharing, escalation, bridge, communications và decision log.

Runbooks có thể gồm:

- Xác minh DNS resolver;
- Thu thập edge request IDs;
- Kiểm tra cloud egress/NAT;
- Nối integration partner IDs với provider references;
- Kiểm tra payment UNKNOWN;
- Xác minh status/freshness của vendor feeds.

Kết quả runbook được đưa về một timeline chung; playbook giúp IC phân biệt facts, hypotheses và unknowns.

## 29. Mẫu metadata cho runbook

~~~yaml
document:
  id: RB-PAY-HEALTH-01
  title: "Kiểm tra health của payment dependency"
  type: operational-runbook
  service: DEVOPS_INCIDENT_MANAGEMENT
  owner: payments-oncall
  backup_owner: payments-service-owner
  version: "1.2"
  status: active
  last_reviewed: "<date>"
  next_review_due: "<date>"
  last_tested: "<date-and-environment>"
  trigger:
    - payment-dependency-alert
    - invoked-by-payment-incident-playbook
  required_access:
    - read-only-observability
  risk_level: low
  related_playbooks:
    - PB-PAY-INC-01
  related_runbooks:
    - RB-PAY-UNKNOWN-02
~~~

## 30. Mẫu metadata cho playbook

~~~yaml
document:
  id: PB-PAY-INC-01
  title: "Payment dependency degradation"
  type: incident-response-playbook
  service: DEVOPS_INCIDENT_MANAGEMENT
  owner: payments-service-owner
  backup_owner: incident-management-lead
  version: "2.0"
  status: active
  last_reviewed: "<date>"
  next_review_due: "<date>"
  activation_criteria:
    - user-impact-threshold-met
    - payment-unknown-state-risk
  required_roles:
    - incident-commander
    - technical-lead
    - vendor-liaison
    - data-business-owner
    - communications-lead
    - scribe
  linked_runbooks:
    - RB-PAY-HEALTH-01
    - RB-PAY-UNKNOWN-02
    - RB-QUEUE-DRAIN-03
  recovery_gates:
    - provider-and-network-ready
    - user-sli-stable
    - data-integrity-verified
    - backlog-owned-or-resolved
~~~

Các metadata fields là ví dụ thiết kế, không phải schema bắt buộc. Dùng taxonomy và status lifecycle đã được tổ chức phê duyệt.

## 31. Quy trình review tài liệu sau incident

Sau incident hoặc exercise, review riêng hai lớp:

### 31.1. Runbook review

- Bước nào khó hiểu hoặc thiếu input?
- Command/API có còn đúng version?
- Expected output có khớp thực tế?
- Có thiếu stop condition/rollback?
- Permission/secret/access path có hoạt động?
- Evidence output có đủ cho playbook decision?
- Có thao tác nào nên tự động hóa an toàn?

### 31.2. Playbook review

- Trigger có kích hoạt đúng lúc?
- Role/backup/escalation có chính xác?
- Workstream có chồng chéo hoặc bỏ sót?
- Decision point có thiếu evidence/authority?
- Communication cadence có phù hợp?
- Runbook links có đúng và truy cập được?
- Recovery gates có xác minh business outcome?
- Handoff/closeout có rõ?

### 31.3. Chuyển finding thành action

Mỗi finding cần:

- Vấn đề quan sát được;
- Tác động;
- Tài liệu/section liên quan;
- Owner;
- Deadline;
- Cách nghiệm thu;
- Retest date.

Không sửa tài liệu trực tiếp trong lúc incident mà bỏ qua review/version control, trừ khi emergency correction process cho phép và có audit.

## 32. Checklist nghiệm thu phân biệt runbook và playbook

- [ ] Tài liệu ghi rõ type: operational runbook hoặc incident response playbook.
- [ ] Runbook trả lời task cụ thể cần thực hiện thế nào.
- [ ] Playbook trả lời scenario được điều phối ra sao, ai chỉ huy và quyết định gì.
- [ ] Trigger, scope và điều kiện không áp dụng được nêu rõ.
- [ ] Runbook có preconditions, inputs, steps, expected outputs, verification, stop, rollback và escalation.
- [ ] Playbook có activation criteria, objectives, command roles, impact assessment và workstreams.
- [ ] Playbook có decision points, options, trade-offs, approver và recovery gates.
- [ ] Operator, approver, verifier và Incident Commander được phân biệt.
- [ ] Runbook không tự trao quyền production hoặc buộc failover/replay khi chưa đủ điều kiện.
- [ ] Playbook liên kết đúng runbooks cho từng workstream.
- [ ] Runbook nêu playbook/scenario thường gọi nó.
- [ ] Procedure dùng chung có single source of truth, không copy/paste nhiều bản.
- [ ] Links/IDs bền vững và được kiểm tra.
- [ ] Automation có scope, least privilege, limits, audit, approval, stop và rollback.
- [ ] Evidence output có timestamp, source, scope, expected/actual và outcome.
- [ ] Runbook đã được read-through/sandbox/dry-run phù hợp.
- [ ] Playbook đã được walkthrough/tabletop hoặc exercise phù hợp.
- [ ] Có owner, backup, version, last reviewed, next review và last tested.
- [ ] Findings từ incident/exercise có owner, deadline, evidence và retest.
- [ ] Tài liệu ngắn gọn đủ để tìm nhanh trong incident, có link tới chi tiết chuyên sâu.

**Ghi nhớ:** Runbook và playbook bổ sung cho nhau. **Playbook điều phối incident, xác định vai trò, ưu tiên, decision points và recovery gates; runbook hướng dẫn operator thực hiện từng task với preconditions, bước làm, expected output, verification và stop/rollback.** Playbook gọi đúng runbook và nhận lại evidence để IC quyết định bước tiếp theo. Tách rõ command, approval và execution; liên kết tài liệu theo một nguồn chuẩn; kiểm thử và review cả hai sau incident. Mục tiêu không phải có thật nhiều tài liệu, mà là giúp người trực tìm đúng hướng dẫn, hành động trong đúng quyền và xác minh được kết quả.
