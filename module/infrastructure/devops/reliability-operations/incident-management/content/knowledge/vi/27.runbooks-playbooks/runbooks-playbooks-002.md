# Xác định đối tượng sử dụng, phạm vi và điều kiện kích hoạt

> **Chương:** Runbook và playbook  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một cảnh báo “payment errors high” xuất hiện lúc nửa đêm. Người trực mở playbook thanh toán, nhưng tài liệu giả định người đọc là Payments Engineer có quyền truy cập provider portal. Ca trực hiện tại là SRE tổng quát, chỉ có quyền đọc dashboard. Tài liệu không nói playbook áp dụng cho sandbox hay production, có bao gồm refund hay chỉ authorization, có cần kích hoạt Incident Commander hay không. Một người bắt đầu chạy lệnh dành cho production trong môi trường test; người khác mở incident lớn dù cảnh báo chỉ ảnh hưởng một cohort nhỏ.

Một runbook/playbook chỉ hữu ích khi người dùng biết ngay ba điều:

1. **Tài liệu dành cho ai?** Người đọc có vai trò, kiến thức, quyền truy cập và trách nhiệm gì?
2. **Tài liệu áp dụng ở đâu và tới đâu?** Service, component, environment, operation, region, tenant, dữ liệu và tình huống nào được bao phủ?
3. **Khi nào nên dùng?** Trigger nào khiến người đọc mở tài liệu, điều kiện nào cần kích hoạt playbook, và khi nào phải dừng hoặc chuyển sang tài liệu khác?

Nếu ba điều này mơ hồ, tài liệu dễ bị dùng sai người, sai môi trường hoặc sai thời điểm. Hậu quả có thể là chậm ứng phó, thay đổi vượt quyền, điều tra sai failure domain hoặc gây thêm tác động cho khách hàng.

Trong DEVOPS_INCIDENT_MANAGEMENT, việc xác định audience, scope và activation conditions giúp đội ngũ biến hướng dẫn thành một phần đáng tin cậy của hệ thống ứng phó: phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu, phục hồi, truyền thông và postmortem.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Xác định primary/secondary audience cho runbook và playbook.
2. Phân biệt người đọc, người thực hiện, người phê duyệt và người chịu trách nhiệm cuối.
3. Mô tả năng lực, quyền truy cập và kiến thức tiên quyết cần có.
4. Định nghĩa phạm vi theo service, component, environment, region, operation và data.
5. Ghi rõ in-scope, out-of-scope, exclusions và dependencies.
6. Phân biệt symptom, trigger, activation criteria và root cause.
7. Thiết kế trigger có threshold, duration, sample, source và owner.
8. Phân biệt alert, mở incident, kích hoạt playbook và gọi runbook.
9. Xử lý trigger không đủ dữ liệu, nhiều trigger đồng thời và tình huống ngoài phạm vi.
10. Viết applicability matrix, decision tree và metadata có thể duy trì.
11. Chọn đúng tài liệu theo vai trò và tình huống thực tế.
12. Kiểm thử audience/scope/trigger qua walkthrough, tabletop và incident review.

## 1. Ba câu hỏi phải trả lời trước khi viết nội dung

Trước khi soạn các bước, hãy hoàn thành một câu mô tả ngắn:

> Tài liệu này dành cho **[vai trò/người dùng]**, áp dụng cho **[service/component/scope]**, và được sử dụng khi **[trigger/activation condition]**.

Ví dụ:

“Runbook này dành cho on-call Payments và SRE được ủy quyền, áp dụng cho payment authorization API ở production, dùng khi cần kiểm tra latency, timeout, 429 hoặc provider request references.”

“Playbook này dành cho Incident Commander, Technical Lead, Payments Owner, Vendor Liaison và Communications Lead, áp dụng khi payment journey bị suy giảm vượt ngưỡng impact policy hoặc có nguy cơ data integrity, được kích hoạt sau đánh giá ban đầu theo incident policy.”

### 1.1. Vì sao câu mô tả này quan trọng?

- Người đọc có thể nhận ra tài liệu có dành cho mình không;
- Search/index có thể phân loại đúng;
- On-call không nhầm procedure chuyên môn với quyền quyết định;
- Tài liệu không bị áp dụng ngoài environment hoặc operation đã kiểm chứng;
- Trigger có thể được kiểm thử và đo;
- Người duy trì biết phải review khi audience, scope hoặc service thay đổi.

## 2. Xác định audience: ai sẽ mở tài liệu trong thực tế?

Không xác định audience bằng chức danh chung như “engineer” hoặc “operations”. Hãy xác định **vai trò trong tình huống và việc họ cần hoàn thành**.

### 2.1. Primary audience

Primary audience là nhóm cần dùng tài liệu trực tiếp để hoàn thành mục tiêu chính.

Ví dụ:

- Runbook kiểm tra database: Database On-call/DBA có quyền đọc metrics và query được phép;
- Runbook evidence vendor: Vendor Liaison hoặc Technical Lead đã được cấp quyền truy cập evidence;
- Playbook major incident: Incident Commander và incident response team;
- Playbook security incident: Security Incident Lead, Security Engineering, Service Owner và các vai trò theo policy.

### 2.2. Secondary audience

Secondary audience cần tham khảo hoặc nhận đầu ra, nhưng không nhất thiết thực hiện các bước chính:

- Service Owner;
- Product/Business Owner;
- Communications/Customer Support;
- Security/Privacy/Legal;
- Procurement/Vendor Manager;
- Executive stakeholder;
- Auditor hoặc reviewer sau incident.

Nêu rõ họ cần đọc phần nào và nhận thông tin nào. Không bắt mọi stakeholder đọc toàn bộ procedure kỹ thuật.

### 2.3. Người đọc không đồng nghĩa người được phép thực hiện

Một tài liệu có thể truy cập rộng để tăng visibility, nhưng chỉ một số role được chạy lệnh hoặc phê duyệt thay đổi. Ghi rõ:

- Who may read;
- Who may execute;
- Who may approve;
- Who verifies;
- Who receives updates.

Đây là các quyền khác nhau. Việc đọc được runbook không tự trao quyền production.

## 3. Persona và vai trò thường gặp trong incident

| Persona/role | Nhu cầu khi mở tài liệu | Nội dung cần thấy sớm |
| --- | --- | --- |
| **On-call responder** | Xác định bước tiếp theo và khi nào gọi hỗ trợ | Trigger, quick checks, stop conditions, escalation |
| **Service/Component Owner** | Đánh giá phạm vi và rủi ro dịch vụ | Scope, dependencies, SLI, recovery criteria |
| **Incident Commander** | Tổ chức đội và quyết định ưu tiên | Activation, command roles, impact, workstreams, decisions |
| **Technical Lead** | Điều phối điều tra kỹ thuật | Hypotheses, evidence, workstream map, linked runbooks |
| **Workstream Lead** | Hoàn thành một nhánh công việc | Task scope, owner, expected output, checkpoint |
| **Operator** | Thực hiện procedure an toàn | Preconditions, permissions, steps, expected result, rollback |
| **Approver** | Đánh giá thay đổi và risk | Options, blast radius, evidence, approval boundary |
| **Vendor Liaison** | Điều phối support case và evidence | Vendor scope, case route, IDs, support tier, secure channel |
| **Data/Business Owner** | Bảo vệ transaction và business state | UNKNOWN, duplicate, ordering, reconciliation |
| **Communications Lead** | Cập nhật đúng audience | Impact, confirmed facts, unknowns, next update |
| **Scribe** | Duy trì timeline và decision log | Timestamp, source, decision, owner, checkpoint |
| **Stakeholder/Customer Support** | Hiểu dịch vụ bị ảnh hưởng và hướng dẫn khách | User impact, customer action, approved message |

### 3.1. Một người có thể giữ nhiều vai trò

Trong incident nhỏ, một on-call có thể vừa làm Technical Lead vừa là Scribe. Playbook nên cho phép gộp vai trò khi phù hợp, nhưng phải nói rõ vai trò nào đang được đảm nhiệm và khi nào cần tách ra do tải công việc hoặc xung đột quyết định.

### 3.2. Không để một vai trò tự phê duyệt chính mình khi policy yêu cầu tách biệt

Ví dụ operator thực hiện thay đổi có rủi ro cao có thể cần approver khác. Tài liệu cần tuân separation of duties, emergency change policy và audit requirements của tổ chức.

## 4. Xác định năng lực và kiến thức tiên quyết

Audience không chỉ là tên role. Cần biết người đó có kiến thức và kỹ năng nào.

### 4.1. Runbook: yêu cầu năng lực cụ thể

Ví dụ:

- Biết phân biệt production/staging;
- Biết dùng dashboard/log query ở mức read-only;
- Hiểu request ID, trace ID và timestamp;
- Có quyền truy cập công cụ được nêu;
- Được đào tạo về command có side effect nếu runbook có thao tác thay đổi;
- Biết cách dừng và escalation.

### 4.2. Playbook: yêu cầu năng lực điều phối

Ví dụ:

- Hiểu incident policy và severity model;
- Biết kích hoạt Incident Command;
- Có thể phân công workstream;
- Biết đọc user impact và SLI;
- Hiểu authority/approval matrix;
- Biết phối hợp Security, Data, Vendor và Communications;
- Có thể ghi decision và handoff.

### 4.3. Ghi prerequisite thành điều kiện rõ

Tránh ghi “cần có kinh nghiệm phù hợp”. Nêu:

- Training/course cần hoàn thành;
- Role/group access cần có;
- Tool/portal cần truy cập;
- Policy cần biết;
- Người có thể hỗ trợ nếu prerequisite thiếu.

### 4.4. Nếu người đọc không có đủ quyền

Tài liệu phải có đường đi thay thế:

1. Dừng trước bước cần quyền;
2. Ghi environment/scope và output đã thu;
3. Gọi role được ủy quyền;
4. Handoff rõ task đang chờ;
5. Không dùng credential của người khác hoặc vượt quyền.

## 5. Audience khác nhau giữa runbook và playbook

| Loại tài liệu | Primary audience | Secondary audience | Điều cần tránh |
| --- | --- | --- | --- |
| Operational runbook | Operator/on-call chuyên môn | Technical Lead, reviewer | Viết như tài liệu điều phối executive |
| Incident playbook | IC và incident response roles | Service Owner, stakeholders | Giả định IC phải tự chạy mọi command |
| Recovery playbook | IC, Technical Lead, service/data owners | Communications, vendor leads | Thiếu approval và business gates |
| Vendor coordination playbook | IC, Vendor Liaison, Technical Lead | Procurement/Legal, Service Owner | Giả định mọi vendor có cùng contract/support route |
| Security response playbook | Security incident roles theo policy | Service/Legal/Privacy/Comms | Phổ biến forensic details vượt quyền |

### 5.1. Viết theo nhiều lớp đọc

Một tài liệu có thể có:

- **Quick orientation:** mục đích, audience, scope, trigger;
- **Responder view:** bước đầu và escalation;
- **Lead view:** workstreams, decisions, roles;
- **Operator details:** procedure/runbook links;
- **Stakeholder view:** impact, communications, closeout.

Không cần lặp cùng một nội dung năm lần; dùng heading/link và phân quyền nếu cần.

## 6. Xác định scope: tài liệu áp dụng cho cái gì?

Scope nên được mô tả theo nhiều chiều, vì “payment service” hoặc “database” có thể quá rộng.

| Chiều | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Service | Checkout, identity, notification | Dịch vụ nào? |
| Component | Authorization API, webhook receiver | Phần nào của dịch vụ? |
| Environment | Production, staging, sandbox | Môi trường nào? |
| Region/zone/POP | Region A, edge POP B | Phạm vi địa lý nào? |
| Tenant/account | Merchant M1, project P2 | Nhóm account nào? |
| Operation | Authorize, capture, refund, query | Loại nghiệp vụ nào? |
| Protocol/interface | REST, gRPC, DB connection, event | Đường giao tiếp nào? |
| Version | API v2, SDK 4.x | Phiên bản nào? |
| Data | Payment state, PII, logs | Dữ liệu nào được xử lý? |
| Lifecycle | Detection, mitigation, recovery | Giai đoạn nào được bao phủ? |

### 6.1. Scope cần đủ cụ thể để tránh áp dụng nhầm

Ví dụ “production payment” vẫn chưa đủ nếu runbook chỉ dành cho authorization API, một merchant account và một region. Nêu rõ những chiều quan trọng và ghi UNKNOWN/not applicable khi chưa biết.

### 6.2. Scope phải phản ánh kiến trúc hiện tại

Service map, endpoint, region, tenant và dependency có thể thay đổi. Owner cần xác minh scope từ kiến trúc/cấu hình thực tế, không suy ra từ tên tài liệu hoặc tên team.

## 7. In-scope, out-of-scope và exclusions

Ba phần này có vai trò khác nhau:

- **In-scope:** những gì tài liệu chủ động hướng dẫn;
- **Out-of-scope:** các hoạt động/tình huống cần tài liệu hoặc owner khác;
- **Exclusions/limitations:** điều kiện cụ thể khiến procedure không áp dụng hoặc không thể kết luận.

### 7.1. Ví dụ runbook payment status query

**In-scope**

- Tra cứu provider status cho payment authorization đã có reference;
- Đối chiếu provider reference với internal operation;
- Ghi final state và evidence.

**Out-of-scope**

- Tạo payment mới;
- Refund/capture;
- Thay đổi merchant quota;
- Failover sang PSP khác.

**Exclusions/limitations**

- Sandbox không dùng dữ liệu production;
- Không tra cứu nếu thiếu quyền hoặc reference không được xác minh;
- Không kết luận giao dịch thất bại chỉ vì status query timeout.

### 7.2. Ví dụ payment incident playbook

**In-scope**

- Suy giảm authorization/checkout;
- Incident command, workstreams, vendor coordination;
- Mitigation và recovery gates;
- Reconciliation các operation UNKNOWN.

**Out-of-scope**

- Điều tra gian lận chuyên sâu;
- Legal claim hoặc SLA dispute;
- Security breach response chi tiết nếu có playbook riêng.

**Exclusions**

- Nếu nghi ngờ credential compromise, gọi Security response process;
- Nếu có data corruption, kích hoạt Data Integrity process song song;
- Nếu chỉ sandbox test fail, không kích hoạt production incident.

### 7.3. Out-of-scope không có nghĩa bỏ qua

Tài liệu cần chỉ rõ nơi chuyển tiếp: playbook khác, owner, contact hoặc escalation route. “Không thuộc phạm vi” mà không có handoff tạo ra khoảng trống trách nhiệm.

## 8. Scope của runbook: giới hạn task và thao tác

Runbook cần mô tả:

- Task bắt đầu và kết thúc ở đâu;
- Component/environment được thao tác;
- Input bắt buộc;
- Các trạng thái/điều kiện không được vượt qua;
- Tác động có thể xảy ra;
- Điều kiện stop;
- Output cần trả cho caller.

### 8.1. Một runbook nên có một mục tiêu chính

Ví dụ “kiểm tra TLS certificate” nên tập trung kiểm tra expiry, chain, hostname và source. Nếu tài liệu còn hướng dẫn rotate certificate, restart toàn fleet, đổi DNS và thông báo khách hàng, hãy tách các task và liên kết với playbook thích hợp.

### 8.2. Scope có thể bao gồm nhiều environment nhưng phải tách procedure

Production và staging có thể khác endpoint, quyền, data handling và side effects. Nếu một runbook hỗ trợ cả hai, dùng bảng rõ ràng và validation trước khi chạy. Không để placeholder environment dễ bị thay nhầm.

### 8.3. Giới hạn blast radius

Ghi rõ:

- Một instance hay toàn fleet;
- Một tenant hay toàn bộ tenant;
- Một region hay global;
- Một operation type hay tất cả;
- Một queue/partition hay toàn bộ broker;
- Một account hay mọi account.

## 9. Scope của playbook: scenario và lifecycle

Playbook cần nêu giai đoạn nào được bao phủ:

| Giai đoạn | Câu hỏi |
| --- | --- |
| Detection/activation | Alert/report nào có thể kích hoạt? |
| Initial assessment | Ai xác minh impact và severity? |
| Command | Ai chỉ huy và vai trò nào cần gọi? |
| Investigation | Workstream nào được mở? |
| Mitigation | Những lựa chọn nào được xem xét? |
| Recovery | Gates nào phải đạt? |
| Closeout | Backlog, customer updates, handoff ra sao? |
| Learning | Postmortem/action items thuộc quy trình nào? |

### 9.1. Playbook có thể bao phủ một phase

Không phải playbook nào cũng bao trùm toàn bộ lifecycle. Có thể có:

- Detection and triage playbook;
- Major incident command playbook;
- Dependency recovery playbook;
- Data reconciliation playbook;
- Security incident playbook.

Nếu chỉ bao phủ một phase, nêu rõ điểm vào, điểm ra và playbook tiếp theo.

### 9.2. Tránh khoảng trống giữa các phase

Ví dụ detection playbook kết thúc sau khi mở incident. Nó phải bàn giao severity, evidence, owner và next action cho major incident playbook. Không chỉ ghi “escalate to incident management”.

## 10. Dependency và boundary nằm trong scope

Đối với incident phụ thuộc, scope phải xác định:

- Direct dependencies;
- Transitive/shared dependencies nếu biết;
- API/endpoint/method;
- Account/tenant/region;
- Request/trace/provider IDs;
- Vendor/support relationship;
- Data flow và callback/event path.

### 10.1. Không mặc định mọi upstream đều có trong quyền điều tra

Playbook có thể yêu cầu Vendor Liaison mở case upstream, nhưng không có nghĩa tổ chức có quyền truy cập log nội bộ của vendor hoặc subcontractor. Ghi rõ evidence nào có thể yêu cầu và kênh chia sẻ được duyệt.

### 10.2. Scope phải ghi unknown

Nếu chưa xác định provider processing region, ghi UNKNOWN. Không suy ra từ region của workload hoặc vị trí người dùng.

## 11. Trigger, symptom, activation và root cause

Các khái niệm này cần được phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Symptom** | Điều quan sát được | Timeout tăng |
| **Signal/alert** | Một phép đo vượt điều kiện | p99 vượt threshold 5 phút |
| **Trigger** | Điều kiện khiến người dùng mở tài liệu hoặc bắt đầu task | Alert payment latency |
| **Activation criteria** | Điều kiện kích hoạt playbook/Incident Command | User impact vượt policy hoặc có data risk |
| **Root cause** | Nguyên nhân được xác định sau điều tra | Một config change làm route sai |
| **Decision gate** | Điều kiện để chọn bước tiếp theo | Có đủ evidence/capacity để failover |

Một trigger không phải root cause. Tài liệu được mở vì có triệu chứng; nó không được dùng để khẳng định nguyên nhân trước khi điều tra.

## 12. Trigger của runbook

Runbook thường được gọi khi có một task cụ thể cần làm.

Ví dụ:

- Cần xác minh DNS/TLS sau khi connect timeout;
- Cần thu thập provider request IDs;
- Cần kiểm tra database replication lag;
- Cần tra cứu payment UNKNOWN;
- Cần xác nhận queue oldest age;
- Cần kiểm tra certificate expiry.

### 12.1. Trigger phải có điều kiện áp dụng

Ghi:

- Alert/task request;
- Service/component/environment;
- Inputs tối thiểu;
- Role được phép thực hiện;
- Khi nào runbook không áp dụng;
- Khi nào cần escalation.

### 12.2. Runbook không nên tự kích hoạt thay đổi lớn

Alert có thể gọi runbook thu thập evidence tự động. Nhưng restart, failover, replay hoặc thay đổi routing cần authority và gate phù hợp; không suy từ việc trigger xuất hiện.

## 13. Trigger của playbook

Playbook thường được kích hoạt khi một tình huống cần điều phối nhiều vai trò hoặc có mức impact/risk nhất định.

### 13.1. Các nhóm trigger

- **Impact-based:** tỷ lệ user journey hoàn tất đúng hạn giảm;
- **Error/latency-based:** timeout, 429, 5xx hoặc tail latency vượt guardrail;
- **Data-risk-based:** UNKNOWN, duplicate, data divergence hoặc mất callback;
- **Scope-based:** nhiều region/service/tenant cùng bị ảnh hưởng;
- **Dependency-based:** vendor/shared dependency công bố incident có khả năng ảnh hưởng;
- **Security-based:** nghi ngờ credential compromise hoặc data exposure;
- **Manual report:** customer support, business owner hoặc on-call báo sự cố.

### 13.2. Trigger nên kết hợp nhiều tín hiệu khi phù hợp

Một alert đơn lẻ có thể do telemetry lỗi hoặc sample nhỏ. Activation criteria nên xét:

- Mức impact;
- Duration;
- Sample count;
- Affected cohort;
- Data/security risk;
- Workaround hiện có;
- Telemetry freshness;
- Policy severity threshold.

Không bắt buộc mọi tình huống phải có nhiều alert cùng lúc. Data integrity/security risk có thể cần escalation ngay theo policy dù volume thấp.

### 13.3. Trigger thủ công

Playbook nên cho phép IC hoặc authorized responder kích hoạt khi có evidence định tính đáng tin cậy, kể cả dashboard chưa đạt threshold. Ghi ai kích hoạt, lý do và evidence; không buộc người trực chờ metric hoàn hảo khi khách hàng đang chịu tác động.

## 14. Thiết kế threshold có ý nghĩa

Một threshold tốt cần định nghĩa:

- Metric và nguồn;
- Aggregation window;
- Threshold và unit;
- Minimum sample/denominator;
- Duration;
- Cohort/region/operation scope;
- Baseline/SLO;
- Missing/stale-data behavior;
- Owner nhận alert.

### 14.1. Ví dụ trigger metric

Thay vì:

“Payment error rate > 5%”

Hãy mô tả:

“Tỷ lệ logical payment operations không hoàn tất đúng hạn vượt ngưỡng theo payment SLO trong cửa sổ 5 phút, với mẫu tối thiểu theo policy, trên production authorization flow; phân đoạn theo region và merchant cohort; loại trừ synthetic test và cancelled operations theo định nghĩa SLI.”

Ngưỡng số cụ thể phải lấy từ SLO/impact policy của tổ chức, không sao chép từ ví dụ.

### 14.2. Tách attempts khỏi logical operations

Một logical operation có thể tạo nhiều retry attempts. Nếu denominator dùng attempts, retry storm có thể làm tỷ lệ trông tốt hoặc xấu sai lệch. Trigger business impact cần dùng định nghĩa logical operation nhất quán.

### 14.3. Missing data không phải healthy

Nếu telemetry stale hoặc sample không đủ, trạng thái phải là UNKNOWN/INSUFFICIENT DATA theo policy. Không chuyển thành zero errors hoặc healthy. Có thể cần trigger riêng cho monitoring/observability incident.

## 15. Severity và activation không phải một khái niệm

Severity phân loại mức độ nghiêm trọng theo policy. Activation là quyết định gọi playbook/Incident Command. Một playbook có thể được mở để triage trước khi severity cuối cùng được xác định.

### 15.1. Ví dụ

- Một cảnh báo latency nhỏ có thể chỉ gọi runbook kiểm tra;
- Nhiều cohort bị ảnh hưởng có thể kích hoạt playbook dependency degradation;
- Data integrity risk có thể kích hoạt playbook ngay dù số lượng operation thấp;
- Một vendor status đỏ nhưng service không dùng component đó có thể chỉ cần theo dõi blast radius.

### 15.2. Ghi rõ ai xác định severity

Playbook nên trỏ tới severity policy và nêu role chịu trách nhiệm. Không tạo một severity taxonomy riêng trong mỗi playbook nếu tổ chức đã có taxonomy chung.

## 16. Activation matrix

| Điều kiện quan sát | Tài liệu nên mở | Người quyết định/owner | Hành động ban đầu |
| --- | --- | --- | --- |
| Một metric bất thường, impact chưa rõ | Diagnostic runbook | On-call | Kiểm tra source/scope/freshness |
| Task cụ thể cần evidence | Task runbook | Workstream Lead | Thực hiện procedure read-only |
| Một journey suy giảm vượt policy | Scenario playbook | IC/authorized responder | Đánh giá severity, mở roles |
| Nhiều service/shared dependency cùng lỗi | Major/dependency playbook | IC | Tạo workstreams và dependency map |
| Data integrity hoặc security risk | Data/Security playbook theo policy | Data/Security authority | Bảo toàn evidence, containment |
| Vendor incident có khả năng ảnh hưởng | Dependency/vendor playbook | IC/Vendor Liaison | Xác minh scope và user impact |
| Vendor xanh nhưng user SLI đỏ | Service/dependency playbook | IC | Điều tra local/account/endpoint scope |
| Không đủ telemetry critical | Observability runbook/playbook | SRE/IC | Đánh dấu UNKNOWN, khôi phục visibility |

## 17. Điều kiện không kích hoạt hoặc chuyển sang tài liệu khác

Tài liệu nên ghi rõ trường hợp không áp dụng:

- Environment không nằm trong scope;
- Component/version khác procedure;
- User impact chưa đạt activation criteria và không có risk đặc biệt;
- Người dùng không có quyền cần thiết;
- Dữ liệu/telemetry không đủ để chạy bước tiếp theo;
- Có dấu hiệu security/data incident cần quy trình chuyên biệt;
- Dependency khác hoặc failure domain ngoài scope;
- Vendor/support route không được phép sử dụng.

### 17.1. Không dùng “không kích hoạt” để trì hoãn ứng phó

Nếu tình huống ngoài scope nhưng impact đang tăng, người trực phải escalate tới IC/service owner hoặc playbook phù hợp. Ghi rõ lý do không áp dụng và nơi bàn giao.

### 17.2. Kích hoạt nhiều playbook

Một incident có thể cần playbook chính và playbook chuyên biệt song song, ví dụ major incident + security response hoặc payment incident + data integrity. IC và các incident leads cần thống nhất command relationship, tránh hai playbook đưa ra quyết định xung đột.

## 18. Decision tree chọn runbook/playbook

~~~mermaid
flowchart TD
    A["Alert / request / report"] --> B{"Is there an immediate safety, security or data risk?"}
    B -->|"Yes"| C["Escalate and activate relevant incident playbook"]
    B -->|"No / unknown"| D{"Is a specific bounded task required?"}
    D -->|"Yes"| E["Check runbook audience, scope and preconditions"]
    E --> F{"Authorized and in scope?"}
    F -->|"Yes"| G["Run procedure and capture evidence"]
    F -->|"No"| H["Stop and hand off to authorized owner"]
    D -->|"No / broad impact"| I{"Does impact meet activation criteria?"}
    I -->|"Yes"| J["Activate scenario playbook and assign IC"]
    I -->|"No / insufficient data"| K["Triage, verify telemetry and reassess"]
    G --> L["Return output to caller / playbook"]
    K --> I
    C --> M["Coordinate workstreams and decisions"]
    J --> M
    M --> N["Recovery gates and closeout"]
~~~

## 19. Preconditions và contraindications

Runbook cần nói rõ điều kiện phải đạt trước khi thực hiện; playbook cần nói rõ điều kiện nào yêu cầu một response path khác.

### 19.1. Preconditions cho runbook

- Đúng environment/region/account;
- Có authorization/role cần thiết;
- Inputs/IDs hợp lệ;
- Telemetry đủ mới;
- Change approval đã có nếu cần;
- Backup/rollback/compensation sẵn sàng;
- Dependency và target đã xác minh.

### 19.2. Contraindications

Là điều kiện không được tiếp tục procedure hoặc cần escalation:

- Không chắc đang ở production hay staging;
- Target identifier không khớp;
- Có nguy cơ ghi/xóa dữ liệu ngoài scope;
- Provider state UNKNOWN và thao tác có side effect;
- Thiếu approval;
- Telemetry stale ở một gate quan trọng;
- Security incident nghi ngờ nhưng procedure chưa được phê duyệt;
- Runbook version không tương thích với service release.

### 19.3. Preconditions cho playbook

- Có responder nhận trách nhiệm;
- Có cách liên hệ IC/backup;
- Có access tới incident record/bridge hoặc fallback;
- Biết severity/activation policy;
- Biết service owner và escalation path.

Nếu công cụ ứng phó chính không truy cập được, playbook nên chỉ ra fallback channel đã được kiểm thử.

## 20. Scope và trigger trong môi trường nhiều team/vendor

Một service có thể có nhiều team, region, account và vendor. Tài liệu cần nói rõ:

- Team nào thuộc command structure;
- Team nào chỉ nhận thông báo;
- Vendor nào là direct provider/reseller/prime/subprocessor;
- Case nào cần mở ở vendor nào;
- Evidence nào được phép chia sẻ;
- Trigger nào mở workstream;
- Ai có quyền thay đổi ở từng boundary.

### 20.1. Trigger theo dependency không đồng nghĩa impact

Vendor status page có thể báo major incident ở region không được sử dụng. Đây có thể là trigger để đánh giá risk, nhưng chưa chắc cần kích hoạt major incident playbook. Ngược lại, một account-specific failure có thể không xuất hiện trên status page nhưng vẫn ảnh hưởng nghiêm trọng.

### 20.2. Ghi scope đã biết và chưa biết

Ví dụ:

- Confirmed: production, merchant alias M1, authorization endpoint, region A;
- Not observed: refund và COD;
- Unknown: provider processing region, các merchant khác;
- Excluded: sandbox traffic.

Không suy rộng impact ra toàn bộ vendor hoặc toàn bộ dịch vụ.

## 21. Handoff khi scope thay đổi

Trong điều tra, scope có thể mở rộng hoặc thu hẹp. Khi đó:

1. Ghi evidence mới và thời điểm;
2. Cập nhật affected components/cohorts;
3. Kiểm tra audience/roles mới cần tham gia;
4. Xem có cần playbook khác hoặc thêm workstream;
5. Cập nhật exclusions và customer message;
6. Ghi owner/decision/next checkpoint.

Không sửa âm thầm scope ban đầu mà bỏ mất lịch sử. Giữ version/timeline để biết vì sao response được mở rộng.

## 22. Mẫu mô tả audience, scope và activation

~~~text
DOCUMENT TYPE:
<Operational Runbook / Incident Response Playbook>

PRIMARY AUDIENCE:
<roles and responsibilities>

SECONDARY AUDIENCE:
<roles and information needs>

REQUIRED KNOWLEDGE:
<training, policy, technical concepts>

REQUIRED ACCESS:
<tools, roles, portals; no secrets>

WHO MAY EXECUTE:
<authorized operator roles>

WHO MAY APPROVE:
<approval roles / policy reference>

SERVICE / COMPONENT:
<exact service and component>

ENVIRONMENT:
<production / staging / sandbox>

REGION / TENANT / ACCOUNT:
<scope or UNKNOWN>

OPERATIONS / INTERFACES:
<API methods, event types, read/write actions>

IN SCOPE:
- <included tasks/scenarios>

OUT OF SCOPE:
- <excluded tasks/scenarios and handoff>

TRIGGER:
<signal, task request or report>

ACTIVATION CRITERIA:
<impact/risk/threshold/duration/sample>

DO NOT USE WHEN:
- <precondition missing / scope mismatch / contraindication>

ESCALATION:
<role, contact reference, alternate route>

EXPECTED OUTPUT:
<evidence/decision/task completion>
~~~

## 23. Mẫu YAML cho audience và scope

~~~yaml
document:
  id: PB-PAY-INC-01
  type: incident-response-playbook
  title: Payment dependency degradation

  audience:
    primary:
      - incident-commander
      - technical-lead
      - payments-service-owner
      - vendor-liaison
      - data-business-owner
    secondary:
      - communications-lead
      - customer-support
      - security-privacy
    required_knowledge:
      - incident-severity-policy
      - payment-operation-lifecycle
      - evidence-and-data-handling
    execution_roles:
      - authorized-service-operator
    approval_roles:
      - incident-approver
      - data-business-approver

  scope:
    services:
      - checkout
      - payment-adapter
    environment:
      - production
    operations:
      - authorization
      - status-query
    regions:
      - "<configured-region>"
    accounts:
      - "<approved-account-alias>"
    in_scope:
      - payment-latency-degradation
      - provider-throttling
      - payment-unknown-outcomes
    out_of_scope:
      - fraud-investigation
      - contract-dispute
    handoff:
      - security-incident-playbook
      - data-integrity-playbook

  activation:
    triggers:
      - user-impact-sli
      - data-integrity-risk
      - authorized-manual-declaration
    criteria:
      metric: timely-valid-completion
      threshold: "<service-policy-reference>"
      duration: "<policy-window>"
      minimum_sample: "<policy-sample>"
      source: "<dashboard-reference>"
    on_insufficient_data: UNKNOWN_AND_ESCALATE

  governance:
    owner: payments-service-owner
    backup_owner: incident-management-lead
    last_reviewed: "<date>"
    next_review_due: "<date>"
    related_runbooks:
      - RB-PAY-HEALTH-01
      - RB-PAY-UNKNOWN-02
~~~

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Threshold, role và region phải lấy từ policy/config đã được phê duyệt. Không sao chép placeholder vào production.

## 24. Tình huống A — Runbook dành cho người không có quyền production

### 24.1. Bối cảnh

Một SRE tổng quát nhận alert payment timeout nhưng không có quyền truy cập PSP portal hoặc chạy status query. Runbook cũ yêu cầu operator đăng nhập portal và query giao dịch.

### 24.2. Vấn đề

Audience không khớp với required access. Người trực có thể mượn credential, chờ người khác mà không handoff, hoặc tự đoán kết quả.

### 24.3. Cải thiện

- Primary audience của runbook được ghi là Payments On-call có quyền read-only portal;
- SRE tổng quát có một triage runbook chỉ đọc dashboard nội bộ;
- Nếu cần provider lookup, giao task cho Payments/Vendor Liaison;
- Ghi output mong đợi và cách handoff;
- Không yêu cầu chia sẻ credential.

## 25. Tình huống B — Playbook scope quá rộng

### 25.1. Bối cảnh

“Database Incident Playbook” áp dụng cho production, staging, analytics warehouse, payment ledger và mọi database engine. Tài liệu có nhiều nhánh không liên quan.

### 25.2. Vấn đề

Người trực không biết nhánh nào áp dụng, quyền thay đổi khác nhau và recovery criteria khác nhau.

### 25.3. Cải thiện

- Có framework command chung;
- Tách playbook theo database engine/critical journey khi decision khác nhau;
- Dùng runbook chuyên biệt cho replication, failover, restore và connection pool;
- Ghi scope/out-of-scope rõ;
- Có decision tree dẫn tới đúng tài liệu.

## 26. Tình huống C — Trigger chỉ dựa vào vendor status page

### 26.1. Bối cảnh

Playbook payment chỉ kích hoạt khi PSP public status page chuyển Degraded. Một merchant account bị 429 nhưng status page vẫn Operational.

### 26.2. Vấn đề

Trigger bỏ qua account-specific throttling và user impact. Incident được mở muộn.

### 26.3. Cải thiện

Kết hợp internal timely completion, 429/quota, account/endpoint scope, data UNKNOWN và vendor status. Cho phép manual activation theo incident policy khi evidence đáng tin cậy, kể cả status page chưa đổi.

## 27. Tình huống D — Alert trigger quá nhạy

### 27.1. Bối cảnh

Một synthetic probe thất bại một lần khiến playbook major incident tự động mở và page nhiều team.

### 27.2. Vấn đề

Probe có thể lỗi do runner, DNS cục bộ hoặc test credential. Trigger không xét sample, duration, freshness hay user impact.

### 27.3. Cải thiện

- Tách alert probe failure với user-impact activation;
- Kiểm tra runner/telemetry health;
- Dùng retry/confirmation có giới hạn;
- Có manual escalation cho data/security risk;
- Chỉ page roles tương ứng với mức tác động.

## 28. Tình huống E — Một incident cần nhiều playbook

### 28.1. Bối cảnh

Payment dependency outage đồng thời có dấu hiệu duplicate transaction và nghi ngờ credential compromise.

### 28.2. Cách tổ chức

- Major Incident Playbook giữ command structure và customer impact;
- Security Incident Playbook điều phối containment/evidence theo Security policy;
- Data Integrity Playbook xử lý duplicate/ledger reconciliation;
- Payment Dependency Playbook quản lý vendor, retry, status và recovery.

IC và Security Incident Lead thống nhất command relationship, quyết định nào thuộc Security authority và thông tin nào được chia sẻ. Không để nhiều playbook tạo nhiều chỉ huy cạnh tranh.

## 29. Kiểm thử audience và scope

### 29.1. Read-through theo vai trò

Nhờ một người đúng primary audience đọc tài liệu mà không được giải thích thêm. Hỏi:

- Bạn có biết tài liệu dành cho mình không?
- Bạn có quyền thực hiện bước đầu không?
- Bạn có biết environment và component nào áp dụng?
- Bạn có biết trường hợp nào không áp dụng?
- Bạn có biết khi nào dừng và gọi ai?
- Bạn có biết output nào phải trả về?

Nếu người đọc phải hỏi tác giả để hiểu những điều này, tài liệu chưa đủ rõ.

### 29.2. Scope test

Đưa các tình huống:

- Production vs staging;
- Region được hỗ trợ vs region ngoài scope;
- Authorization vs refund;
- Một tenant vs global;
- Direct dependency vs transitive dependency;
- Data incident/security incident cần playbook khác.

Người học phải chọn đúng tài liệu và giải thích phạm vi.

### 29.3. Trigger test

Đưa alert với:

- Metric vượt ngưỡng nhưng sample nhỏ;
- Vendor status đỏ nhưng service không dùng component;
- User SLI đỏ nhưng vendor status xanh;
- Telemetry stale;
- Security/data risk với volume thấp;
- Một alert đơn lẻ đã tự phục hồi.

Người học phải phân biệt runbook, playbook, manual declaration, UNKNOWN và escalation.

## 30. Kiểm thử trigger và activation trong tabletop

### 30.1. Kịch bản 35 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Payment timeout alert ở production | Chọn triage runbook, xác minh scope |
| 00:05 | Responder không có PSP portal access | Handoff cho role được ủy quyền |
| 00:10 | Vendor status xanh nhưng merchant 429 tăng | Kích hoạt/duy trì dependency investigation theo impact |
| 00:15 | Synthetic probe fail ở staging | Không mở production major incident chỉ từ probe |
| 00:20 | Một operation UNKNOWN có giá trị cao | Data risk escalation theo policy |
| 00:25 | Có dấu hiệu credential compromise | Kích hoạt Security response song song |
| 00:30 | Incident lan sang region khác | Cập nhật scope, audience và workstreams |

### 30.2. Tiêu chí PASS

- Người học xác định đúng audience;
- Không thực hiện bước vượt quyền;
- Xác định đúng environment/operation/scope;
- Biết in-scope/out-of-scope và handoff;
- Không nhầm trigger với root cause;
- Xử lý missing/stale data là UNKNOWN;
- Kích hoạt đúng playbook và vai trò;
- Có owner, decision và next checkpoint.

## 31. Quản trị thay đổi audience, scope và trigger

Ba yếu tố này thay đổi theo thời gian:

- Team on-call thay đổi hoặc chuyển giao vendor;
- Service thêm region, tenant, endpoint hoặc operation;
- Tool/permission thay đổi;
- SLO và severity policy thay đổi;
- Dependency được thay thế;
- Vendor support tier/contract thay đổi;
- Incident/postmortem phát hiện trigger sai.

### 31.1. Review triggers

Review tài liệu khi có:

- Architecture/deployment change;
- API/SDK version change;
- New region/account/tenant;
- Role/access model change;
- SLO/severity/alert threshold change;
- New vendor/subprocessor;
- Incident exercise hoặc incident thật;
- Security/privacy policy update.

### 31.2. Ownership

Mỗi tài liệu có:

- Content owner;
- Technical reviewer;
- Service/Business/Security reviewer khi cần;
- Backup owner;
- Last reviewed và next review;
- Last tested;
- Feedback route.

### 31.3. Không để threshold rải rác

Nếu cùng một SLO/threshold được dùng trong nhiều playbooks, tham chiếu tới policy/config source chuẩn. Nếu phải lặp lại vì tính tự chứa, ghi version/source và quy trình đồng bộ. Tránh để mỗi playbook tự định nghĩa severity khác nhau.

## 32. Checklist nghiệm thu audience, scope và activation

- [ ] Tài liệu có một câu mô tả rõ dành cho ai, áp dụng ở đâu và dùng khi nào.
- [ ] Primary audience và secondary audience được phân biệt.
- [ ] Reader, executor, approver, verifier và informed roles được tách rõ.
- [ ] Năng lực, training, policy knowledge và access prerequisites được ghi.
- [ ] Có handoff khi responder không đủ quyền.
- [ ] Scope xác định service, component, environment, region, tenant/account, operation/interface và data khi phù hợp.
- [ ] In-scope, out-of-scope, exclusions và limitations được ghi rõ.
- [ ] Out-of-scope có owner/tài liệu/handoff route.
- [ ] Runbook scope giới hạn task, target, preconditions, output và blast radius.
- [ ] Playbook scope xác định scenario và lifecycle phase được bao phủ.
- [ ] Direct/transitive/shared dependencies được nhận diện khi liên quan.
- [ ] Trigger, symptom, alert, activation criteria và root cause không bị đánh đồng.
- [ ] Trigger có metric/source, threshold, duration, sample, cohort và freshness khi phù hợp.
- [ ] Có manual activation theo policy khi data/security/business risk yêu cầu.
- [ ] Missing/stale/insufficient telemetry không bị coi là healthy.
- [ ] Severity và playbook activation được phân biệt.
- [ ] Có decision tree chọn runbook/playbook.
- [ ] Có contraindications và stop conditions.
- [ ] Nhiều playbooks có command relationship rõ, tránh incident commander cạnh tranh.
- [ ] Scope change được ghi timeline và cập nhật audience/workstreams.
- [ ] Metadata có owner, backup, version, review/test dates.
- [ ] Read-through, scope test và trigger tabletop đã được thực hiện.
- [ ] Findings có owner, deadline, evidence và retest.

**Ghi nhớ:** Một tài liệu vận hành tốt phải cho người đọc biết **ai nên dùng, dùng trong phạm vi nào và điều kiện nào khiến tài liệu được mở**. Audience xác định kiến thức, quyền và trách nhiệm; scope giới hạn service, environment, operation, data và lifecycle; trigger xác định thời điểm bắt đầu mà không kết luận trước nguyên nhân. Ghi rõ in-scope/out-of-scope, prerequisites, contraindications, escalation và handoff. Runbook bắt đầu từ một task; playbook được kích hoạt bởi scenario/impact cần điều phối. Khi các điều kiện này rõ ràng, người trực có thể chọn đúng hướng dẫn, hành động trong đúng quyền và chuyển giao kết quả có thể kiểm chứng.
