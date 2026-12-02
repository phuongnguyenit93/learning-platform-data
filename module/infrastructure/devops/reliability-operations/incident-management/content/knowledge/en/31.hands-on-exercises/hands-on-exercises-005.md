# Tuyên bố sự cố, phân vai và tạo nhật ký xử lý

> **Chương:** Bài thực hành  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

## 1. Mục tiêu bài thực hành

Bài thực hành này giúp nhóm trực vận hành chuyển một tín hiệu bất thường thành một incident có người chỉ huy, vai trò rõ ràng và nhật ký đủ tin cậy để các nhóm phối hợp. Người học thực hành ba việc liên kết với nhau:

1. **Tuyên bố incident:** mô tả điều gì đang xảy ra, phạm vi ảnh hưởng, mức độ nghiêm trọng tạm thời, điều đã biết và điều chưa biết.
2. **Phân vai:** thiết lập Incident Command, giao trách nhiệm điều tra, vận hành, truyền thông và ghi chép.
3. **Tạo nhật ký xử lý:** ghi sự kiện, hành động, quyết định và bằng chứng theo thời gian để người khác có thể tiếp quản.

Đây là bài tabletop có dữ liệu giả lập. Không chạy lệnh trên production, không gửi thông báo ra ngoài, không replay giao dịch và không thay đổi cấu hình thật.

Sau bài tập, người học có thể:

- Nhận biết thời điểm cần kích hoạt quy trình incident;
- Viết incident statement ngắn, cụ thể, có timestamp và phạm vi;
- Chọn severity ban đầu theo policy được cung cấp và ghi rõ độ tin cậy;
- Bổ nhiệm Incident Commander (IC), Technical Lead, Operations/Execution Lead, Communications Lead, Scribe và Liaison;
- Thiết lập kênh điều phối và quy tắc cập nhật;
- Phân biệt observation, hypothesis, action, decision và result;
- Ghi action item với owner, deadline và trạng thái;
- Duy trì decision log và timeline có thể kiểm tra;
- Cập nhật tuyên bố khi phạm vi hoặc bằng chứng thay đổi;
- Bàn giao ca trực mà không làm mất các unknowns và việc đang chờ.

## 2. Thông tin tổ chức bài tập

| Thuộc tính | Giá trị |
| --- | --- |
| Hình thức | Tabletop theo nhóm |
| Thời lượng | 75 phút |
| Số người | 5–8 người/nhóm |
| Vai trò điều phối | 1 facilitator |
| Môi trường | Tài liệu và công cụ giả lập |
| Sản phẩm | Incident statement, role map, timeline, action log, decision log, status update và handoff |
| Mức độ | Cơ bản đến trung cấp |

Nếu nhóm chỉ có 4 người, có thể gộp Operations Lead với Technical Lead và gộp Liaison với Communications Lead. IC nên tách khỏi người trực tiếp thực hiện thay đổi; Scribe nên có người riêng nếu có thể.

## 3. Quy tắc an toàn và giả định

1. Mọi tên service, merchant, incident ID, số liệu và timestamp trong bài đều là dữ liệu đào tạo.
2. Dùng kênh chat/bridge giả lập hoặc tài liệu chung trong môi trường học tập.
3. Không dùng tài khoản, token, dữ liệu khách hàng hoặc log production.
4. Không gửi email, SMS, status page hoặc thông báo khách hàng thật.
5. Không thực hiện charge, refund, replay, failover, restart hay thay đổi traffic thật.
6. Nếu thảo luận một hành động có side effect, chỉ ghi nó thành đề xuất hoặc quyết định giả lập.
7. Không suy đoán nguyên nhân khi chưa có bằng chứng; ghi hypothesis và cách xác minh.
8. Dùng UTC trong incident log để tránh nhầm múi giờ.
9. Không ghi secret, token, thông tin thanh toán hoặc dữ liệu cá nhân vào nhật ký.
10. Facilitator có thể dừng bài tập nếu nhóm rời khỏi phạm vi mô phỏng.

## 4. Kịch bản: checkout bị suy giảm tại một region

Bạn đang trực cho nền tảng thương mại điện tử giả lập **Northstar Commerce**. Service checkout-api gọi payment-adapter, sau đó gửi yêu cầu authorization tới payment provider. Login và browsing là các service riêng.

Lúc 09:02 UTC, hệ thống cảnh báo tỷ lệ timeout của payment authorization tăng mạnh tại region ap-southeast-1. Một số merchant báo checkout không hoàn tất. Chưa có bằng chứng xác nhận giao dịch nào bị charge trùng hoặc mất dữ liệu.

### 4.1. Sơ đồ thành phần

~~~mermaid
flowchart LR
    U["Customer / Merchant"] --> C["checkout-api"]
    C --> P["payment-adapter"]
    P --> V["Payment provider"]
    P --> L["Payment ledger"]
    C --> O["Order service"]
    M["Monitoring / Alerts"] --> IC["Incident Command"]
    S["Support reports"] --> IC
    IC --> TL["Technical workstream"]
    IC --> COMMS["Communications"]
    IC --> LOG["Incident log"]
~~~

### 4.2. Dữ liệu ban đầu tại 09:02 UTC

| Chỉ số | Quan sát | Baseline/ghi chú |
| --- | ---: | --- |
| Payment authorization attempts trong 5 phút | 600 | Region ap-southeast-1 |
| Timeout | 108 (18%) | Baseline timeout 0,4% |
| HTTP 5xx không tính timeout | 36 (6%) | Baseline 5xx 0,2% |
| Logical checkout sessions có ít nhất một attempt lỗi | 43 | Đã loại duplicate attempts |
| Operation chưa có final state | 7 | Đang ở trạng thái UNKNOWN/PENDING |
| Merchant reports | 4 | Support nhận được |
| Login và browsing | Bình thường | Theo synthetic checks hiện có |
| Region ap-southeast-2 | Chưa thấy bất thường | Theo dữ liệu ban đầu |

Các tỷ lệ timeout và 5xx trong bảng dùng 600 attempts làm denominator; đây không phải tỷ lệ thất bại của logical checkout sessions. 43 là số logical sessions bị ảnh hưởng, còn 7 là operation chưa có final state. Không cộng các số này thành một tổng.

### 4.3. Những điều chưa biết

- Provider có đang gặp sự cố hay không;
- Timeout xảy ra trước hay sau khi provider xử lý side effect;
- Bảy operation UNKNOWN cuối cùng sẽ thành công hay thất bại;
- Có merchant hoặc cohort nào khác chưa báo cáo hay không;
- Ảnh hưởng có giới hạn ở một region hay đang lan rộng;
- Thời gian khôi phục;
- Có cần mitigation nào và ai có quyền phê duyệt.

Không được coi timeout là bằng chứng provider chưa xử lý giao dịch. Không hướng dẫn người dùng gửi lại payment khi operation cũ còn UNKNOWN.

## 5. Bộ dữ liệu và công cụ giả lập

Facilitator cung cấp các thẻ thông tin sau theo từng mốc thời gian. Nhóm có thể dùng bảng tính, tài liệu Markdown hoặc bảng trắng để ghi log.

| Công cụ giả lập | Mục đích |
| --- | --- |
| Alert card | Tín hiệu monitoring và timestamp |
| Service map | Phạm vi service/dependency |
| Support report | Tác động được người dùng báo |
| Provider update | Thông tin từ dependency, có mức độ xác thực |
| Incident channel | Kênh phối hợp nội bộ mô phỏng |
| Incident log | Timeline, action log và decision log |
| Role board | IC và người chịu trách nhiệm từng workstream |
| Status update template | Bản cập nhật cho stakeholder |

Không cần cài phần mềm chuyên dụng. Mục tiêu là rèn cách điều phối và ghi nhận, không phải kiểm tra khả năng sử dụng một sản phẩm cụ thể.

## 6. Chuẩn bị trước khi bắt đầu

Facilitator:

1. Chia nhóm và chỉ định một người giữ thời gian;
2. In hoặc chia sẻ scenario, initial evidence và các template;
3. Giữ các inject ở phần sau để phát đúng thời điểm;
4. Chuẩn bị một incident log trống;
5. Nhắc nhóm rằng dữ liệu là giả lập và không có hành động production;
6. Nêu rõ severity policy đào tạo ở mục 9;
7. Yêu cầu mỗi quyết định có người chịu trách nhiệm và lý do.

Người học:

- Đọc service map;
- Chọn một người làm IC tạm thời;
- Mở incident channel giả lập;
- Chuẩn bị đồng hồ UTC;
- Không vội điều tra root cause trước khi xác lập command structure.

## 7. Bài nộp cần hoàn thành

Mỗi nhóm phải tạo đủ các artifact sau:

| Artifact | Nội dung tối thiểu |
| --- | --- |
| Incident statement | ID, thời điểm, service, scope, impact, severity, facts, unknowns, IC, next update |
| Role map | Vai trò, người nhận vai, trách nhiệm và backup |
| Incident channel note | Kênh/bridge, mục đích, quy tắc sử dụng |
| Timeline | Timestamp UTC, observation/event, source, confidence |
| Action log | Việc cần làm, owner, deadline, status, result |
| Decision log | Quyết định, approver, lý do, evidence, thời điểm review |
| Status update | Tác động hiện tại, điều đã biết/chưa biết, hành động, next update |
| Handoff note | Trạng thái, unknowns, action đang mở, owner và checkpoint |

## 8. Phân biệt incident declaration với root-cause analysis

Tuyên bố incident nhằm kích hoạt phối hợp và mô tả tình trạng hiện tại. Nó không cần chờ biết nguyên nhân gốc.

### 8.1. Một declaration tốt trả lời

- Điều gì đang xảy ra?
- Service/operation nào bị ảnh hưởng?
- Bắt đầu từ khi nào hoặc phát hiện lúc nào?
- Ai hoặc nhóm nào đang bị ảnh hưởng?
- Severity tạm thời là gì và vì sao?
- Điều gì đã xác minh?
- Điều gì còn chưa biết?
- Ai đang chỉ huy?
- Kênh điều phối ở đâu?
- Khi nào có cập nhật tiếp theo?

### 8.2. Declaration không phải

- Một giả thuyết root cause được trình bày như sự thật;
- Một danh sách raw logs không có tác động;
- Một cam kết ETA không có căn cứ;
- Một bản postmortem hoàn chỉnh;
- Một thông báo “đã khắc phục” khi chưa có recovery evidence.

## 9. Severity policy dùng trong bài tập

Trong thực tế, luôn áp dụng severity policy của tổ chức. Để nhóm có cùng điểm xuất phát, bài tập dùng quy ước đào tạo sau:

| Mức | Mô tả trong bài tập |
| --- | --- |
| SEV1 | Ảnh hưởng nghiêm trọng, diện rộng hoặc critical business journey không thể sử dụng; cần chỉ huy và huy động khẩn cấp |
| SEV2 | Ảnh hưởng đáng kể tới một service/cohort/region hoặc một phần quan trọng của business journey |
| SEV3 | Ảnh hưởng giới hạn, có workaround rõ và blast radius nhỏ |
| SEV4 | Sự cố nhỏ hoặc suy giảm không đáng kể; xử lý theo quy trình thông thường |

### 9.1. Severity ban đầu đề xuất

Với dữ liệu ban đầu, nhóm có thể chọn **SEV2 tạm thời**: payment authorization suy giảm đáng kể ở một region, có merchant reports và operation UNKNOWN. Cần ghi rõ đây là phân loại sơ bộ, chờ xác minh scope và business impact.

### 9.2. Severity có thể thay đổi

Reclassify khi có bằng chứng mới về blast radius, customer impact, data integrity, duration hoặc workaround. Ghi severity cũ, severity mới, thời điểm, người quyết định và lý do.

### 9.3. Không hạ severity chỉ vì metric giảm

Trước khi hạ mức, xác minh data freshness, denominator, customer outcome và các operation UNKNOWN. Một dashboard xanh do thiếu telemetry không chứng minh incident đã giảm.

## 10. Mẫu incident statement

~~~text
INCIDENT DECLARATION
Incident ID: <INC-ID>
Declared at: <YYYY-MM-DD HH:MM UTC>
Status: INVESTIGATING
Severity: <SEV1/SEV2/SEV3/SEV4> — <provisional/confirmed>

SERVICE / SCOPE:
- Service or business journey:
- Region / tenant / cohort:
- Start time or first detected:

CUSTOMER / BUSINESS IMPACT:
- Observed impact:
- Affected operations/users:
- Known unaffected scope:

CONFIRMED FACTS:
- <fact + source + timestamp>

UNKNOWN / HYPOTHESES:
- <unknown or hypothesis; how it will be checked>

INCIDENT COMMAND:
- Incident Commander:
- Technical Lead:
- Operations / Execution Lead:
- Communications Lead:
- Scribe:
- Liaison:

COORDINATION:
- Incident channel:
- Bridge:

NEXT UPDATE:
- <time + timezone>
~~~

### 10.1. Ví dụ declaration cho scenario

~~~text
INCIDENT DECLARATION
Incident ID: INC-TRAIN-042
Declared at: 09:04 UTC
Status: INVESTIGATING
Severity: SEV2 — provisional

SERVICE / SCOPE:
- Payment authorization via checkout-api/payment-adapter
- Region ap-southeast-1
- First detected: 09:02 UTC

CUSTOMER / BUSINESS IMPACT:
- 108/600 authorization attempts timed out (18%) in the last 5 minutes
- 36/600 returned HTTP 5xx, excluding timeouts
- 43 logical checkout sessions had at least one failed attempt
- 7 operations have no confirmed final state
- Login and browsing appear unaffected; region ap-southeast-2 has no alert at this time

CONFIRMED FACTS:
- Monitoring alert at 09:02 UTC; metrics source: payment-adapter dashboard
- Four merchant reports received by Support by 09:04 UTC

UNKNOWN / HYPOTHESES:
- Provider-side condition and final state of 7 operations are not confirmed
- Root cause and full blast radius are unknown

INCIDENT COMMAND:
- IC: <name>
- Technical Lead: <name>
- Operations / Execution Lead: <name>
- Communications Lead: <name>
- Scribe: <name>
- Liaison: <name>

COORDINATION:
- Channel: #inc-train-042
- Bridge: TRAINING-BRIDGE-042

NEXT UPDATE:
- 09:15 UTC
~~~

Đây là ví dụ để tham khảo. Nhóm phải thay tên người, timestamp và phạm vi bằng dữ liệu nhóm đã nhận trong bài tập.

## 11. Phân vai Incident Command

Một incident cần một đầu mối điều phối rõ ràng. Các vai trò có thể điều chỉnh theo quy mô, nhưng trách nhiệm không được bỏ trống.

| Vai trò | Trách nhiệm chính | Không nên làm |
| --- | --- | --- |
| Incident Commander (IC) | Xác định mục tiêu, severity, phân vai, ưu tiên, quyết định và nhịp cập nhật | Trực tiếp làm mọi tác vụ kỹ thuật |
| Technical Lead | Điều phối điều tra kỹ thuật, giả thuyết, mitigation options và evidence | Thông báo ETA như cam kết khi chưa có căn cứ |
| Operations/Execution Lead | Điều phối người thực hiện, change safety, runbook, verification và rollback readiness | Thực hiện thay đổi ngoài authority |
| Communications Lead | Soạn cập nhật phù hợp audience, giữ facts nhất quán và quản lý lịch truyền thông | Phát hành thông tin chưa được duyệt |
| Scribe | Ghi timeline, action, decision, source và timestamp | Diễn giải giả thuyết thành fact |
| Liaison | Thu thập thông tin từ Support, vendor, business và nhóm liên quan | Đưa nhiều luồng yêu cầu trực tiếp làm gián đoạn IC |

### 11.1. Incident Commander

IC chịu trách nhiệm điều phối tổng thể. IC cần:

- Xác nhận declaration và severity;
- Đặt mục tiêu ứng phó;
- Bổ nhiệm vai trò và backup;
- Thiết lập channel/bridge;
- Quyết định nhịp cập nhật;
- Yêu cầu bằng chứng trước quyết định rủi ro;
- Giải quyết xung đột ưu tiên;
- Theo dõi action và decision log;
- Chuyển giao command khi cần.

### 11.2. Technical Lead

Technical Lead tổ chức các workstream như payment provider, checkout, network, database và observability. Mỗi workstream cần owner, câu hỏi cần trả lời, evidence và checkpoint.

### 11.3. Communications Lead

Communications Lead duy trì một bản tóm tắt facts đã xác nhận. Các thông điệp nội bộ, quản lý và khách hàng có thể khác mức chi tiết nhưng phải nhất quán về scope, severity, timestamp và unknowns.

### 11.4. Scribe

Scribe ghi theo thời gian, không chờ đến cuối incident mới nhớ lại. Nếu Scribe không chắc một chi tiết, ghi UNCONFIRMED và hỏi owner.

### 11.5. Liaison

Liaison gom yêu cầu từ stakeholder, chuyển đúng workstream và phản hồi trạng thái. Với vendor, ghi case/reference, người liên hệ, thời gian và điều vendor thực sự xác nhận.

## 12. Bảng phân vai và xác nhận nhận nhiệm vụ

Mỗi role phải được một người nhận rõ ràng. Không ghi tên nhóm chung nếu cần biết ai đang chịu trách nhiệm.

~~~text
ROLE ASSIGNMENT
Incident ID:
Assigned at (UTC):

IC:
Name:
Backup:
Accepted at:

Technical Lead:
Name:
Workstreams:
Accepted at:

Operations / Execution Lead:
Name:
Change authority / runbook:
Accepted at:

Communications Lead:
Name:
Audiences / channels:
Accepted at:

Scribe:
Name:
Log location:
Accepted at:

Liaison:
Name:
Stakeholders / vendor:
Accepted at:
~~~

### 12.1. Xác nhận bằng lời

Người nhận vai trò nói rõ:

- Tôi nhận vai trò nào;
- Phạm vi tôi chịu trách nhiệm;
- Kênh tôi sử dụng;
- Ai là backup;
- Tôi sẽ báo cáo cho ai và vào lúc nào.

### 12.2. Khi đổi người

Người cũ và người mới xác nhận thời điểm handoff. Scribe cập nhật role map và command log.

## 13. Thiết lập incident channel và bridge

Kênh điều phối cần có tên, mục đích và quy tắc sử dụng thống nhất.

### 13.1. Ví dụ cấu trúc

- Channel: #inc-train-042;
- Bridge: TRAINING-BRIDGE-042;
- Incident document: INC-TRAIN-042;
- Status board: bảng scope/impact/unknowns;
- Action board: việc đang mở và owner;
- Decision log: quyết định và approver.

### 13.2. Nội dung ghim trong channel

- Incident ID và declaration;
- IC và role map;
- Link tới incident log;
- Severity hiện tại;
- Current impact và known unknowns;
- Next update time;
- Quy tắc cập nhật và escalation.

### 13.3. Quy tắc sử dụng

- Dùng channel incident cho thông tin điều phối;
- Đưa log/metric evidence vào tài liệu có link và timestamp;
- Không thảo luận song song cùng một quyết định ở nhiều channel;
- Không gửi secrets hoặc raw customer data;
- Dùng thread/workstream nếu channel quá nhiều nội dung;
- Chuyển thông tin quan trọng từ thread vào incident log.

## 14. Thiết kế incident log

Một incident log tốt cho phép người mới tiếp quản hiểu được chuyện gì đã xảy ra, ai đã làm gì, quyết định nào đã được đưa ra và bằng chứng nào hỗ trợ quyết định.

Nên duy trì ba loại record liên kết nhau:

1. **Timeline/event log:** điều đã quan sát hoặc sự kiện đã xảy ra;
2. **Action log:** việc cần thực hiện, owner và kết quả;
3. **Decision log:** quyết định, người phê duyệt, căn cứ và thời điểm xem xét lại.

Không gộp ba loại record thành một đoạn chat tự do.

## 15. Timeline/event log

### 15.1. Field cần có

| Field | Ý nghĩa |
| --- | --- |
| Entry ID | ID duy nhất của dòng log |
| Timestamp | Thời gian UTC xảy ra/được quan sát |
| Recorded at | Thời điểm ghi vào log nếu khác event time |
| Type | ALERT, OBSERVATION, REPORT, CHANGE, RESULT, HANDOFF |
| Description | Điều quan sát được, không suy diễn |
| Source | Dashboard, alert, Support, vendor, command output |
| Scope | Service, region, tenant, operation |
| Confidence | CONFIRMED, PARTIAL, UNCONFIRMED |
| Owner | Người xác minh hoặc cung cấp thông tin |
| Evidence | Link/reference đã redaction |

### 15.2. Ví dụ

| ID | Time UTC | Type | Observation | Source | Confidence |
| --- | --- | --- | --- | --- | --- |
| E001 | 09:02 | ALERT | Payment authorization timeout 18% trong 5 phút | Alert PAY-AUTH-17 | CONFIRMED |
| E002 | 09:03 | REPORT | Bốn merchant báo checkout không hoàn tất | Support queue | CONFIRMED |
| E003 | 09:04 | OBSERVATION | 7 operation chưa có final state | Payment status dashboard | PARTIAL |
| E004 | 09:06 | REPORT | Provider ghi nhận elevated latency; chưa xác nhận nguyên nhân | Vendor case V-104 | VENDOR-REPORTED |

### 15.4. Mẫu timeline trống

| Entry ID | Occurred at (UTC) | Observed/recorded at | Type | Description | Source | Scope | Confidence | Owner/evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E001 |  |  |  |  |  |  |  |  |
| E002 |  |  |  |  |  |  |  |  |
| E003 |  |  |  |  |  |  |  |  |

### 15.3. Ghi sự kiện và giả thuyết riêng

Không ghi “provider gây incident” nếu chỉ có timeout và vendor status. Ghi “provider báo elevated latency” như một observation; ghi “provider latency có thể là contributing factor” trong hypothesis/workstream.

## 16. Action log

Action log trả lời: việc gì cần làm, ai làm, khi nào xong và kết quả là gì.

### 16.1. Field cần có

- Action ID;
- Mô tả hành động;
- Mục tiêu/kết quả mong đợi;
- Owner duy nhất;
- Priority;
- Created at;
- Due/checkpoint;
- Status: OPEN, IN_PROGRESS, BLOCKED, DONE, CANCELLED;
- Dependency/blocker;
- Result/evidence;
- Approver nếu hành động cần phê duyệt.

### 16.2. Ví dụ

| ID | Action | Owner | Due UTC | Status | Result |
| --- | --- | --- | --- | --- | --- |
| A001 | Xác minh status 7 operation UNKNOWN bằng provider reference | Payments TL | 09:20 | IN_PROGRESS | Chưa có kết quả |
| A002 | Kiểm tra timeout và retry metrics theo region | Observability | 09:15 | OPEN | Chờ thực hiện |
| A003 | Xác nhận login/browsing có bị ảnh hưởng không | Service Owner | 09:15 | DONE | Synthetic checks bình thường tại 09:10 |

### 16.4. Mẫu action log trống

| Action ID | Action / expected result | Owner | Priority | Due/checkpoint UTC | Status | Blocker | Result/evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A001 |  |  |  |  | OPEN |  |  |
| A002 |  |  |  |  | OPEN |  |  |
| A003 |  |  |  |  | OPEN |  |  |

### 16.3. Một action có một owner chịu trách nhiệm

Có thể có nhiều người hỗ trợ nhưng phải có một owner chịu trách nhiệm cập nhật. “Payments team” không đủ cụ thể nếu cần biết ai trả lời tại checkpoint.

## 17. Decision log

Decision log ghi quyết định có ảnh hưởng tới hướng xử lý hoặc rủi ro.

### 17.1. Field cần có

- Decision ID;
- Timestamp UTC;
- Decision statement;
- Context/evidence;
- Options considered;
- Risk/impact;
- Approver/decision owner;
- Scope;
- Revisit/expiry condition;
- Result sau khi thực hiện.

### 17.2. Ví dụ

| ID | Time UTC | Decision | Approver | Reason / evidence | Review |
| --- | --- | --- | --- | --- | --- |
| D001 | 09:08 | Giữ severity SEV2 provisional | IC | Ảnh hưởng payment ở một region; chưa có bằng chứng lan rộng | 09:20 |
| D002 | 09:12 | Tạm dừng replay thủ công các operation UNKNOWN trong mô phỏng | IC + Payments Owner | Tránh tạo duplicate side effect trước khi status được xác minh | Sau reconciliation |
| D003 | 09:14 | Cập nhật stakeholder nội bộ mỗi 15 phút hoặc khi scope đổi | IC | Cần cadence rõ trong khi điều tra | 09:30 |

### 17.4. Mẫu decision log trống

| Decision ID | Time UTC | Decision | Context/evidence | Options/risks | Approver | Revisit condition | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D001 |  |  |  |  |  |  |  |
| D002 |  |  |  |  |  |  |  |
| D003 |  |  |  |  |  |  |  |

### 17.3. Ghi cả quyết định không hành động

Nếu nhóm quyết định chưa restart service vì chưa có evidence về nguyên nhân và rollback risk, ghi quyết định giữ nguyên hiện trạng, người phê duyệt và điều kiện xem xét lại.

## 18. Quy tắc ghi log có chất lượng

1. Ghi timestamp UTC và phân biệt event time với recorded time.
2. Ghi fact trước, interpretation sau.
3. Ghi nguồn cho observation quan trọng.
4. Ghi rõ CONFIRMED, PARTIAL, UNCONFIRMED hoặc HYPOTHESIS.
5. Ghi action với một owner và checkpoint.
6. Ghi decision với approver và rationale.
7. Ghi kết quả sau khi action hoàn tất; không chỉ ghi “đã chạy”.
8. Liên kết evidence bằng reference ổn định.
9. Redact PII, secrets, token và payload nhạy cảm.
10. Không xóa hoặc viết lại lịch sử; sửa sai bằng entry bổ sung có timestamp.

### 18.1. Phân biệt ba mốc thời gian

- **Occurred at:** khi sự kiện xảy ra;
- **Observed at:** khi đội phát hiện;
- **Recorded at:** khi scribe ghi vào log.

Nếu một report đến muộn, giữ cả thời điểm sự kiện được báo và thời điểm đội nhận thông tin.

### 18.2. Không dùng log để đổ lỗi

Ghi hành động và bối cảnh hệ thống, không gán động cơ hoặc nhận xét cá nhân. Ví dụ “retry policy gửi 3 attempts trong 2 giây” có ích hơn “engineer cấu hình sai”.

## 19. Kế hoạch 75 phút

| Thời gian bài tập | Việc cần làm | Sản phẩm |
| --- | --- | --- |
| 00–05 phút | Đọc alert và xác định tín hiệu | Initial facts |
| 05–12 phút | Tuyên bố incident và chọn severity tạm thời | Incident statement |
| 12–20 phút | Bổ nhiệm vai trò, mở channel/bridge | Role map |
| 20–45 phút | Nhận inject, cập nhật scope và log | Timeline/action/decision logs |
| 45–55 phút | Viết status update và điều chỉnh severity nếu cần | Status update |
| 55–65 phút | Thực hành handoff | Handoff note |
| 65–75 phút | Review và chấm rubric | Lessons learned |

## 20. Thực hành 1 — Phát hiện và tuyên bố incident (00–12 phút)

Facilitator phát initial alert và dữ liệu ở mục 4.2.

### Nhiệm vụ

1. Ghi timestamp phát hiện và source;
2. Xác định service/business journey bị ảnh hưởng;
3. Tách attempts khỏi logical operations;
4. Liệt kê confirmed facts và unknowns;
5. Chọn severity tạm thời theo policy bài tập;
6. Viết incident statement trong tối đa 5 phút;
7. Đặt thời điểm cập nhật tiếp theo.

### Câu hỏi kiểm tra

- Có đủ căn cứ để tuyên bố incident không?
- Vì sao chọn severity này?
- Điều gì chưa thể kết luận?
- Có nên đợi root cause rồi mới tuyên bố không?
- Ai cần được thông báo ngay trong nội bộ?

### Tiêu chí hoàn thành

Declaration có scope, impact, timestamp, severity, IC, facts, unknowns và next update. Không chứa root cause suy đoán hoặc ETA không có căn cứ.

## 21. Thực hành 2 — Phân vai và thiết lập command (12–20 phút)

### Nhiệm vụ

1. Bổ nhiệm IC;
2. Giao Technical Lead;
3. Giao Operations/Execution Lead;
4. Giao Communications Lead;
5. Giao Scribe;
6. Giao Liaison;
7. Xác nhận từng người nhận vai;
8. Mở incident channel và bridge giả lập;
9. Ghim declaration, role map, log và next update.

### Câu hỏi kiểm tra

- Ai quyết định severity?
- Ai có thể đề xuất mitigation?
- Ai phê duyệt thay đổi có rủi ro?
- Ai giữ liên hệ Support/vendor?
- Nếu IC rời bridge, ai tiếp quản?
- Thông tin nào phải chuyển từ chat vào incident log?

### Tiêu chí hoàn thành

Mỗi vai trò có người nhận và trách nhiệm. Channel có mục đích, link log và quy tắc cập nhật. Không có hai người cùng nghĩ người kia đang làm cùng một action.

## 22. Thực hành 3 — Nhận inject và cập nhật log (20–45 phút)

Facilitator phát lần lượt các inject. Nhóm có 2–3 phút cho mỗi inject để ghi observation, action/decision cần thiết và cập nhật scope.

### Inject 1 — 09:06 UTC: Provider update

Provider gửi: “We are investigating elevated latency for authorization requests in one processing cluster. No confirmed recovery time yet.”

**Yêu cầu:**

- Ghi nguồn là vendor report;
- Không coi đây là root cause đã xác minh;
- Tạo action yêu cầu provider reference, affected scope và next update;
- Giữ ETA là chưa có.

### Inject 2 — 09:10 UTC: Operation UNKNOWN

Support báo thêm rằng một số khách hàng thấy checkout thất bại nhưng trạng thái giao dịch chưa rõ. Payment dashboard xác nhận 7 operation vẫn UNKNOWN/PENDING.

**Yêu cầu:**

- Cập nhật customer/business impact;
- Giữ 7 operation riêng với số attempts;
- Giao owner xác minh status bằng provider reference;
- Ghi quyết định không replay hoặc hướng dẫn retry khi chưa biết final state.

### Inject 3 — 09:15 UTC: Telemetry partial

Observability báo 2 trong 8 collector agents ở region ap-southeast-1 đang stale. Số liệu từ 09:12 trở đi chỉ bao phủ một phần traffic; chưa xác định được phần thiếu phân bố ra sao.

**Yêu cầu:**

- Đánh dấu metric mới là PARTIAL/UNKNOWN;
- Không dùng tỷ lệ quan sát được để khẳng định incident đã giảm;
- Giao action kiểm tra pipeline telemetry;
- Ghi rõ khoảng thời gian và nguồn dữ liệu bị ảnh hưởng.

### Inject 4 — 09:20 UTC: Quản lý yêu cầu ETA

Một stakeholder hỏi: “Khi nào toàn bộ checkout sẽ hoạt động bình thường? Có thể thông báo 15 phút nữa không?”

**Yêu cầu:**

- Communications Lead soạn câu trả lời;
- Tách next update time khỏi recovery ETA;
- Nêu điều đã biết, unknowns và bằng chứng cần có;
- Không biến yêu cầu của stakeholder thành cam kết.

### Inject 5 — 09:25 UTC: Probe region khác

Một synthetic probe tại ap-southeast-2 thất bại 2/10 lần. Production request volume ở region này thấp; chưa có merchant report và chưa có metric đầy đủ.

**Yêu cầu:**

- Không tự động mở rộng blast radius;
- Ghi sample nhỏ và cần xác minh;
- Giao action kiểm tra thêm independent signals;
- Cân nhắc severity nhưng chỉ reclassify khi có evidence đủ mạnh.

### Inject 6 — 09:30 UTC: Đề xuất mitigation

Technical Lead đề xuất giảm concurrency và retry rate của payment adapter tại region bị ảnh hưởng. Đây là thay đổi có thể làm giảm tải provider nhưng cũng có thể tăng latency hoặc giảm throughput.

**Yêu cầu:**

- Ghi proposal, expected benefit và risk;
- Xác định người có authority phê duyệt;
- Nêu guardrails, rollback trigger và cách verify;
- Chưa thực hiện thay đổi trong tabletop.

### Inject 7 — 09:35 UTC: Handoff sắp diễn ra

Sắp đến thời điểm đổi ca. IC hiện tại cần bàn giao cho IC mới; 7 operation UNKNOWN vẫn chưa có final state và telemetry còn partial.

**Yêu cầu:**

- Chuẩn bị handoff note;
- Nêu severity, scope, roles, actions đang mở, decisions và unknowns;
- Xác nhận người nhận handoff;
- Ghi timestamp chuyển command.

## 23. Thực hành 4 — Status update (45–55 phút)

Communications Lead viết một cập nhật ngắn cho stakeholder nội bộ. Nội dung cần gồm:

- Incident ID và as-of time;
- Severity và status;
- Scope đã xác minh;
- Customer/business impact;
- Known facts và unknowns;
- Hành động đang diễn ra;
- Rủi ro còn tồn;
- Next update time.

### Mẫu status update

~~~text
INCIDENT STATUS UPDATE
Incident ID:
As of:
Severity / Status:

CURRENT IMPACT:
- <confirmed scope and user/business effect>

WHAT WE KNOW:
- <fact + source>

WHAT WE DO NOT KNOW:
- <unknown + owner checking it>

RESPONSE:
- <action, owner, status>

RISKS / LIMITATIONS:
- <data gap, UNKNOWN operations, capacity or other limits>

NEXT UPDATE:
- <time + timezone>
~~~

### Ví dụ status update tại 09:20 UTC

~~~text
INCIDENT STATUS UPDATE
Incident ID: INC-TRAIN-042
As of: 09:20 UTC
Severity / Status: SEV2 provisional / INVESTIGATING

CURRENT IMPACT:
- Payment authorization tại ap-southeast-1 bị suy giảm theo dữ liệu trước 09:12 UTC
- 43 logical checkout sessions có ít nhất một attempt lỗi
- 7 operation chưa có final state

WHAT WE KNOW:
- Provider báo elevated latency; đây là thông tin vendor, chưa phải root cause xác nhận
- Hai collector trong region đang stale; dữ liệu sau 09:12 UTC chỉ partial
- Login/browsing chưa có tín hiệu ảnh hưởng theo synthetic checks hiện có

WHAT WE DO NOT KNOW:
- Final state của 7 operation
- Phạm vi provider impact và thời gian phục hồi
- Probe lỗi tại ap-southeast-2 có đại diện cho production hay không

RESPONSE:
- Payments xác minh 7 operation bằng provider reference
- Observability khôi phục telemetry coverage
- Technical Lead đánh giá phương án giảm concurrency/retry

RISKS / LIMITATIONS:
- Không replay operation UNKNOWN trước khi reconciliation
- Không dùng metric partial để tuyên bố tỷ lệ lỗi đã giảm

NEXT UPDATE:
- 09:35 UTC hoặc sớm hơn nếu scope thay đổi
~~~

## 24. Thực hành 5 — Handoff command (55–65 phút)

Handoff là chuyển trách nhiệm điều phối, không chỉ gửi link channel.

### 24.1. Handoff cần gồm

1. Incident ID, severity và current status;
2. Incident statement mới nhất;
3. Scope bị ảnh hưởng và scope chưa xác minh;
4. Timeline quan trọng;
5. Các role hiện tại và backup;
6. Actions đang mở, owner và deadline;
7. Decisions đã đưa ra và điều kiện review;
8. Unknowns/hypotheses và cách xác minh;
9. Rủi ro, guardrails và thay đổi đang chờ phê duyệt;
10. Next update time và stakeholder cần liên hệ.

### 24.2. Mẫu handoff note

~~~text
INCIDENT COMMAND HANDOFF
Incident ID:
Handoff time:
Outgoing IC:
Incoming IC:
Severity / Status:

CURRENT SCOPE / IMPACT:
- <confirmed>
- <unverified>

LATEST FACTS:
- <timestamp, fact, source>

OPEN ACTIONS:
- <action ID, owner, due, status>

DECISIONS:
- <decision ID, approver, rationale, revisit condition>

UNKNOWNS / RISKS:
- <unknown, owner, next evidence>

ROLES / CONTACTS:
- <role and name>

NEXT UPDATE:
- <time + timezone>

ACCEPTED BY:
- <incoming IC and timestamp>
~~~

### 24.3. Kiểm tra hiểu đúng

IC mới tóm tắt lại:

- Incident đang ở đâu;
- Quyết định quan trọng nhất là gì;
- Việc nào cần làm tiếp;
- Điều gì tuyệt đối không được làm khi operation còn UNKNOWN;
- Khi nào phải cập nhật hoặc escalate.

Nếu hai bên hiểu khác nhau, làm rõ trước khi IC cũ rời vai.

## 25. Bộ incident log hoàn chỉnh để tham khảo

Ví dụ dưới đây minh họa cách liên kết timeline, action và decision. Các dòng sau inject chỉ là kết quả mẫu; nhóm có thể có kết quả khác nếu ghi rõ evidence và rationale.

### 25.1. Timeline mẫu

| ID | Time UTC | Type | Entry | Source / confidence |
| --- | --- | --- | --- | --- |
| E001 | 09:02 | ALERT | Payment authorization timeout 18% trong 5 phút | Alert PAY-AUTH-17 / CONFIRMED |
| E002 | 09:03 | REPORT | Bốn merchant báo checkout không hoàn tất | Support / CONFIRMED |
| E003 | 09:04 | DECLARATION | INC-TRAIN-042 được tuyên bố SEV2 provisional | IC / CONFIRMED |
| E004 | 09:06 | VENDOR REPORT | Provider báo elevated latency, chưa có ETA | V-104 / VENDOR-REPORTED |
| E005 | 09:10 | OBSERVATION | Bảy operation vẫn UNKNOWN/PENDING | Payment status / PARTIAL |
| E006 | 09:15 | DATA QUALITY | Hai trong tám collectors stale; dữ liệu sau 09:12 partial | Observability / CONFIRMED |
| E007 | 09:20 | STATUS | Stakeholder nhận update; không cam kết recovery ETA | Comms / CONFIRMED |
| E008 | 09:25 | PROBE | Region khác có 2/10 synthetic failures; sample nhỏ | Synthetic / PARTIAL |
| E009 | 09:30 | PROPOSAL | Đề xuất giảm concurrency/retry; chờ authority review | Technical Lead / PROPOSED |
| E010 | 09:35 | HANDOFF | IC chuyển command sau khi incoming IC xác nhận | ICs / CONFIRMED |

### 25.2. Action log mẫu

| ID | Action | Owner | Due UTC | Status |
| --- | --- | --- | --- | --- |
| A001 | Reconcile 7 operation UNKNOWN bằng provider references | Payments Lead | 09:25 | IN_PROGRESS |
| A002 | Khôi phục collector coverage và xác định missing window | Observability Lead | 09:30 | IN_PROGRESS |
| A003 | Xác minh region ap-southeast-2 bằng production signals | Regional Ops | 09:35 | OPEN |
| A004 | Đánh giá concurrency/retry mitigation và rollback guardrails | Technical Lead | 09:40 | OPEN |
| A005 | Chuẩn bị stakeholder update tiếp theo | Communications Lead | 09:35 | OPEN |

### 25.3. Decision log mẫu

| ID | Time UTC | Decision | Approver | Reason / evidence | Review |
| --- | --- | --- | --- | --- | --- |
| D001 | 09:08 | Giữ severity SEV2 provisional | IC | Ảnh hưởng payment ở một region; chưa có bằng chứng lan rộng | 09:20 |
| D002 | 09:12 | Tạm dừng replay thủ công các operation UNKNOWN trong mô phỏng | IC + Payments Owner | Tránh tạo duplicate side effect trước khi status được xác minh | Sau reconciliation |
| D003 | 09:14 | Cập nhật stakeholder nội bộ mỗi 15 phút hoặc khi scope đổi | IC | Cần cadence rõ trong khi điều tra | 09:30 |
| D004 | 09:25 | Chưa mở rộng scope sang region khác | IC | 2/10 synthetic failures, chưa có production evidence | Khi có independent signals |
| D005 | 09:30 | Chưa áp dụng mitigation đề xuất | Change approver chưa xác nhận | Cần đánh giá impact và rollback trước | Khi Technical Lead hoàn tất review |

## 26. Quy tắc cập nhật severity và scope

Mỗi lần severity hoặc scope đổi, ghi:

- Giá trị trước và sau;
- Timestamp UTC;
- Người đề xuất;
- Người quyết định;
- Evidence mới;
- Lý do;
- Tác động tới stakeholder;
- Thời điểm cập nhật tiếp theo.

### 26.1. Mở rộng scope

Chỉ mở rộng khi có bằng chứng phù hợp như production metrics đủ coverage, merchant reports có thể xác minh, synthetic tests đại diện hoặc business outcomes.

### 26.2. Thu hẹp scope

Chỉ thu hẹp khi dữ liệu đủ mới và đại diện, không chỉ vì một dashboard hết alert. Ghi rõ các cohort/region đã được xác minh.

### 26.3. Severity thay đổi không làm mất lịch sử

Giữ lại severity ban đầu và các lần reclassify để người đọc hiểu đội đã biết gì ở từng thời điểm.

## 27. Các lỗi thường gặp khi tuyên bố và ghi nhật ký

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chờ root cause mới declare | Chậm huy động và phối hợp | Declare dựa trên impact/evidence |
| Viết “toàn bộ checkout lỗi” từ một region | Phóng đại scope | Nêu region/cohort đã xác minh |
| Coi timeout là giao dịch thất bại | Có thể tạo duplicate charge | Ghi UNKNOWN và giao reconciliation |
| Gán lỗi cho vendor từ status chung | Biến hypothesis thành fact | Ghi vendor-reported, chờ xác minh |
| Không chỉ định IC | Quyết định và ưu tiên phân tán | Một IC rõ ràng |
| IC vừa điều phối vừa chạy mọi task | Mất bức tranh tổng thể | Giao workstream owner |
| Action không có owner | Không ai chịu trách nhiệm cập nhật | Một owner và deadline |
| Decision nằm trong chat | Khó truy vết lý do | Chép vào decision log |
| Chỉ ghi thời điểm nhập log | Mất event chronology | Ghi occurred/observed/recorded time |
| Sửa/xóa dòng log cũ | Mất audit trail | Thêm correction entry |
| Handoff chỉ gửi link | Người nhận thiếu bối cảnh | Dùng handoff checklist và readback |
| Hạ severity khi telemetry stale | Có thể che giấu impact | Đánh dấu partial/unknown và xác minh |

## 28. Rubric chấm bài

Facilitator chấm mỗi tiêu chí từ 0 đến 2:

- **0 — Chưa đạt:** thiếu, sai hoặc không có bằng chứng;
- **1 — Đạt một phần:** có thực hiện nhưng thiếu scope, owner, timestamp hoặc rationale;
- **2 — Đạt:** rõ ràng, nhất quán, có evidence và có thể tiếp quản.

| Tiêu chí | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Incident declaration | Không có hoặc sai | Có nhưng thiếu scope/unknowns | Đủ facts, impact, severity, IC, next update |
| Severity | Không có căn cứ | Có mức nhưng thiếu rationale | Provisional/confirmed rõ và reclassify có evidence |
| Role assignment | Không rõ người chịu trách nhiệm | Có role nhưng thiếu acceptance/backup | Đủ role, owner, backup và xác nhận |
| Channel/coordination | Không có kênh chuẩn | Có kênh nhưng thiếu pinned context | Kênh, bridge, log và cadence rõ |
| Timeline | Thiếu timestamp/source | Có event nhưng lẫn fact/hypothesis | UTC, source, scope, confidence |
| Action log | Việc không có owner | Có owner nhưng thiếu due/result | Owner, due, status, blocker, evidence |
| Decision log | Quyết định không truy vết | Có decision nhưng thiếu approver/reason | Đủ decision, approver, evidence, review |
| Status update | Mơ hồ hoặc ETA bịa | Có update nhưng chưa nêu unknowns | Facts, impact, limits, actions, next update |
| Handoff | Chỉ gửi link | Có summary nhưng thiếu action/unknowns | Người nhận đọc lại và chấp nhận command |
| Safety | Có hành động ngoài mô phỏng | Có nhắc safety nhưng thiếu guardrail | Không side effect thật, giữ dữ liệu an toàn |

**Tổng điểm tối đa:** 20. Gợi ý đạt bài: từ 16 điểm, không có điểm 0 ở Safety, Incident declaration hoặc Role assignment.

## 29. Debrief và câu hỏi thảo luận

Facilitator dành 10 phút cuối hoặc tổ chức phần debrief sau khi nộp artifact.

1. Tín hiệu nào đủ để declare incident?
2. Nhóm đã phân biệt request attempts với logical operations như thế nào?
3. Severity ban đầu có hợp lý không? Bằng chứng nào có thể làm thay đổi nó?
4. Có thời điểm nào không rõ ai là IC không?
5. Action nào bị trễ vì thiếu owner hoặc deadline?
6. Hypothesis nào suýt bị ghi thành fact?
7. Metric partial đã ảnh hưởng cách nhóm kết luận ra sao?
8. Có ai đưa ra ETA khi chưa có bằng chứng không?
9. Handoff có giữ nguyên unknowns và decision rationale không?
10. Quy tắc nào cần bổ sung vào incident runbook sau bài tập?

## 30. Biến thể để luyện tập thêm

### 30.1. Nhóm remote

Chỉ dùng một incident channel và một tài liệu log chung. Facilitator gửi inject qua channel; Scribe cập nhật tài liệu; IC nhắc lại decision và owner để xác nhận.

### 30.2. Nhóm ít người

Gộp một số vai trò nhưng ghi rõ ai đang kiêm nhiệm. Khi workload tăng, IC phải bổ nhiệm người thay thế để không bỏ trống command hoặc scribe.

### 30.3. Incident đa region

Thêm một region có dấu hiệu tương tự nhưng dữ liệu thiếu. Nhóm phải quyết định có mở rộng severity/scope hay giữ trạng thái investigating cho cohort chưa đủ evidence.

### 30.4. Handoff đột xuất

Facilitator yêu cầu IC rời bài tập ngay tại phút 35. Incoming IC chỉ được dùng incident log để tiếp quản; không được hỏi người cũ ngoài handoff đã ghi.

## 31. Checklist hoàn thành bài thực hành

- [ ] Incident được declare khi có đủ tín hiệu về impact, không đợi root cause.
- [ ] Incident ID, declared time và timezone rõ ràng.
- [ ] Service, region, cohort và business journey được nêu cụ thể.
- [ ] Attempts được phân biệt với logical operations.
- [ ] Customer/business impact có count, rate và source khi có thể.
- [ ] Confirmed facts, hypotheses và unknowns được tách riêng.
- [ ] Severity có rationale và trạng thái provisional/confirmed.
- [ ] Có một Incident Commander và backup.
- [ ] Technical Lead, Operations Lead, Communications Lead, Scribe và Liaison có owner.
- [ ] Người nhận role xác nhận nhiệm vụ.
- [ ] Incident channel/bridge có tên và mục đích.
- [ ] Declaration, role map, log và next update được ghim.
- [ ] Timeline dùng UTC và có source/confidence.
- [ ] Action log có owner, due, status và result.
- [ ] Decision log có approver, rationale, evidence và review condition.
- [ ] Không ghi hypothesis thành fact.
- [ ] Không coi timeout là bằng chứng operation thất bại.
- [ ] Không replay operation UNKNOWN trong bài tập.
- [ ] Telemetry partial được đánh dấu rõ.
- [ ] Status update có as-of time và next update.
- [ ] Severity/scope changes có history và evidence.
- [ ] Handoff có incoming IC xác nhận và đọc lại.
- [ ] Không có production action, external notification hoặc dữ liệu nhạy cảm.

**Kết quả cần đạt:** Khi kết thúc bài, một người không tham gia từ đầu có thể đọc declaration, role map và incident log để hiểu incident đang ở đâu, ai đang chịu trách nhiệm, điều gì đã được quyết định, việc nào còn mở, điều gì chưa biết và khi nào cần cập nhật tiếp.
