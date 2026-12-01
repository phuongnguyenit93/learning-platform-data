# Xác nhận trách nhiệm xử lý khi có nhiều nhà cung cấp liên quan

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Người dùng không thể hoàn tất thanh toán. Ứng dụng chạy trên cloud provider A, DNS do provider B quản lý, CDN/edge do provider C cung cấp, cổng thanh toán do provider D vận hành và một đối tác tích hợp đứng giữa tổ chức với D. Mỗi bên có dashboard riêng. A thấy compute bình thường; B không ghi nhận DNS outage; C thấy edge response tốt; D nói API Operational; đối tác tích hợp đang điều tra. Trong khi các bên trao đổi về ranh giới dịch vụ, Incident Commander cần quyết định giảm traffic, giữ giao dịch UNKNOWN, cập nhật khách hàng và tổ chức điều tra chung.

Trong incident đa nhà cung cấp, câu hỏi “ai chịu trách nhiệm?” có thể mang nhiều nghĩa: **ai chỉ huy ứng phó, ai sở hữu thành phần, ai điều tra, ai phê duyệt thay đổi, ai chịu nghĩa vụ theo hợp đồng và ai chịu trách nhiệm về trải nghiệm cuối cùng của khách hàng**. Nếu không tách các nghĩa này, đội ứng phó dễ rơi vào tranh luận đổ lỗi, gửi yêu cầu trùng lặp hoặc chờ một vendor khác nhận lỗi mới hành động.

Nguyên tắc của DEVOPS_INCIDENT_MANAGEMENT là tổ chức sử dụng dịch vụ phải duy trì **quyền chỉ huy và trách nhiệm end-to-end đối với dịch vụ mình cung cấp**, đồng thời xác định rõ trách nhiệm kỹ thuật của từng nhà cung cấp theo bằng chứng và thỏa thuận hiện hành. Phân công công việc giúp phối hợp; nó không tự quyết định lỗi thuộc về ai hay nghĩa vụ pháp lý của bên nào.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Phân biệt service accountability, component ownership, incident command, technical responsibility và contractual liability.
2. Vẽ dependency graph có direct, transitive và shared dependencies.
3. Xác định service owner, IC, technical lead, vendor liaison, workstream lead và approver.
4. Lập RACI cho hoạt động ứng phó, khôi phục, dữ liệu, truyền thông và hậu kiểm.
5. Phân biệt vendor trực tiếp, reseller, prime contractor, subprocessor và nhà cung cấp hạ tầng phía sau.
6. Tổ chức nhiều workstream điều tra song song dưới một Incident Command.
7. Nối timeline, request IDs, traces, change records và provider evidence giữa các tổ chức.
8. Đánh giá giả thuyết theo mức độ tin cậy mà không kết luận vượt quá bằng chứng.
9. Escalate đúng tuyến và yêu cầu từng bên thực hiện hành động có thể kiểm chứng.
10. Quyết định mitigation theo blast radius, authority, data integrity và risk.
11. Truyền thông cho khách hàng/stakeholder mà không chuyển trách nhiệm qua lại.
12. Ghi nhận bài học và action items có owner, deadline, evidence và retest.

## 1. “Trách nhiệm” có nhiều lớp

Trong một incident, cần trả lời riêng các câu hỏi sau:

| Lớp trách nhiệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Service accountability** | Ai chịu trách nhiệm đảm bảo dịch vụ cuối cùng phục vụ khách hàng? | Service Owner của nền tảng checkout |
| **Incident command** | Ai điều phối ưu tiên, quyết định ứng phó và checkpoint? | Incident Commander nội bộ |
| **Component ownership** | Ai vận hành thành phần cụ thể? | Cloud provider, DNS provider, PSP |
| **Technical investigation** | Ai có dữ liệu/quyền để kiểm tra một giả thuyết? | Network lead, vendor engineer, integration team |
| **Change authority** | Ai có quyền phê duyệt thay đổi ở môi trường nào? | Internal change approver hoặc vendor change owner |
| **Business/data ownership** | Ai quyết định trạng thái nghiệp vụ, reconciliation và customer remedy? | Payments/Data/Business Owner |
| **Contractual responsibility** | Nghĩa vụ nào được quy định trong hợp đồng/SLA/DPA? | Procurement/Legal và contract owner xác minh |
| **Customer communication** | Ai phát hành thông tin chính thức tới khách hàng? | Communications Lead theo phê duyệt nội bộ |

Một người hoặc một tổ chức có thể giữ nhiều vai trò, nhưng không nên mặc định rằng một vai trò bao gồm tất cả các vai trò khác.

### 1.1. Tổ chức giữ trách nhiệm end-to-end

Khách hàng sử dụng dịch vụ checkout của tổ chức; họ không cần tự điều phối cloud, DNS, CDN, PSP và đối tác tích hợp. Vì vậy tổ chức cần:

- Có một Service Owner accountable cho hành trình;
- Có Incident Commander điều phối incident nội bộ;
- Chỉ định owner cho từng dependency/workstream;
- Duy trì phương án giảm thiểu và khôi phục;
- Theo dõi business outcome, data integrity và truyền thông;
- Làm việc với vendor theo hợp đồng và bằng chứng.

Việc một thành phần do vendor vận hành không làm mất nhu cầu quản lý tác động end-to-end của tổ chức.

### 1.2. Không nhầm accountability với việc nhận lỗi

Service Owner accountable cho chất lượng dịch vụ không có nghĩa họ gây ra lỗi kỹ thuật. Vendor sở hữu component không tự động có nghĩa họ là nguyên nhân. RACI chỉ định người làm và người quyết định công việc; **không phải kết luận root cause hoặc kết luận pháp lý**.

## 2. Bốn câu hỏi cần giữ tách biệt

Khi nhiều bên liên quan, hãy ghi bốn câu hỏi trong incident record:

1. **Ai đang chỉ huy?** Một Incident Commander chịu trách nhiệm điều phối nội bộ.
2. **Ai đang điều tra phần nào?** Mỗi workstream có technical owner và bằng chứng cần thu thập.
3. **Ai có quyền thay đổi?** Người có thẩm quyền trong hệ thống/contract tương ứng phê duyệt.
4. **Điều gì đã được xác nhận về nguyên nhân/nghĩa vụ?** Chỉ ghi theo evidence và quy trình contract/legal.

Không chờ câu 4 được giải quyết mới thực hiện câu 1–3.

## 3. Bản đồ phụ thuộc: từ dịch vụ tới các nhà cung cấp

Một dependency graph cần thể hiện các thành phần trực tiếp và những nhà cung cấp nằm phía sau:

~~~mermaid
flowchart TD
    U["Customer journey: checkout"] --> APP["Checkout service"]
    APP --> CLOUD["Cloud compute / network — Vendor A"]
    APP --> DNS["DNS resolution — Vendor B"]
    CLOUD --> EDGE["CDN / WAF / edge — Vendor C"]
    EDGE --> INT["Payment integration partner"]
    INT --> PSP["Payment provider — Vendor D"]
    PSP --> BANK["Acquirer / issuer / network"]
    APP --> DB["Order / payment ledger"]
    INT --> OBS["Logs / traces / request mapping"]
    CLOUD -.-> SHARED["Shared identity / KMS / certificate service"]
    DNS -.-> SHARED
    EDGE -.-> SHARED
~~~

Đây là sơ đồ khái niệm. Dependency thực tế phải được xác minh từ kiến trúc, hợp đồng, cấu hình và telemetry của tổ chức.

### 3.1. Direct dependency

Thành phần mà service gọi hoặc sử dụng trực tiếp, ví dụ checkout gọi integration API hoặc truy vấn DNS resolver.

### 3.2. Transitive dependency

Thành phần phía sau dependency trực tiếp, ví dụ PSP sử dụng cloud, DNS, identity hoặc acquiring network. Tổ chức có thể không có hợp đồng trực tiếp hoặc quyền truy cập telemetry của những bên này.

### 3.3. Shared dependency

Một dịch vụ dùng chung cho nhiều vendor hoặc nhiều internal services: DNS, certificate authority, identity, cloud region, network egress, KMS, observability hoặc message broker. Shared dependency có thể tạo ra triệu chứng đồng thời ở nhiều nhánh.

### 3.4. Dependency graph cần có owner và mức độ quan trọng

Mỗi node nên có:

- Service/component name và environment;
- Vendor/legal entity hoặc internal owner;
- Technical contact và support route đã xác minh;
- Contract/account/service tier reference;
- Critical journeys và operation types phụ thuộc;
- Region/tenant/account scope;
- Failure modes và fallback;
- Data classification và quyền chia sẻ evidence;
- RTO/RPO/SLO hoặc các cam kết liên quan nếu đã được xác nhận;
- Last reviewed date và người chịu trách nhiệm cập nhật.

Không ghi secret, private key, token hoặc PII vào dependency map.

## 4. Xác định loại quan hệ với nhà cung cấp

Tên thương mại trong dashboard không phải lúc nào cũng là pháp nhân hoặc bên ký hợp đồng. Xác định đúng quan hệ giúp biết **ai nhận ticket, ai có quyền điều tra và ai có nghĩa vụ theo thỏa thuận**.

| Quan hệ | Vai trò thường gặp | Điều cần làm rõ |
| --- | --- | --- |
| **Direct vendor** | Tổ chức ký trực tiếp với nhà cung cấp | Product, account, SLA, support entitlement, data terms |
| **Reseller** | Bên bán lại dịch vụ của nhà cung cấp khác | Ai vận hành, ai mở case upstream, escalation và nghĩa vụ phản hồi |
| **Prime contractor / integrator** | Bên cung cấp giải pháp tổng thể và quản lý subcontractors | Single point of contact, subcontractor visibility, flow-down obligations |
| **Subprocessor** | Bên xử lý dữ liệu thay mặt processor/controller theo thỏa thuận | DPA, notification, security/privacy escalation |
| **Cloud marketplace service** | Dịch vụ mua qua marketplace nhưng vận hành bởi bên khác | Billing/support boundary và technical support ownership |
| **Managed service provider** | Bên vận hành thay tổ chức | Ranh giới quyền truy cập, change authority, incident notification |

### 4.1. Reseller không nhất thiết là operator

Một reseller có thể là đầu mối hợp đồng nhưng không có quyền xem telemetry chi tiết của upstream provider. Cần hỏi:

- Reseller chịu trách nhiệm điều phối case tới upstream hay chỉ chuyển tiếp?
- Có một case ID xuyên hai hệ thống hay hai case liên kết?
- Ai cập nhật priority, severity và next checkpoint?
- Ai có quyền phê duyệt mitigation?
- Thông tin kỹ thuật nào được phép chuyển qua reseller?

### 4.2. Prime contractor không xóa trách nhiệm của consumer

Prime contractor có thể nhận nghĩa vụ tích hợp nhiều subcontractors, nhưng tổ chức sử dụng vẫn cần quản lý user impact, quyết định nghiệp vụ và thông tin khách hàng theo vai trò của mình. Xác định nghĩa vụ cụ thể bằng hợp đồng đã ký; không suy từ nhãn “prime”.

### 4.3. Không tự kết luận liability

Việc xác định vi phạm SLA, bồi thường, indemnity, data breach notification hoặc trách nhiệm pháp lý thuộc quy trình hợp đồng/pháp lý. Incident bridge tập trung facts, containment, recovery và bảo toàn evidence; Legal/Procurement đánh giá nghĩa vụ theo tài liệu có hiệu lực.

## 5. Ownership map cho một dịch vụ đa vendor

Trước incident, Service Owner nên duy trì bảng ownership:

| Thành phần | Operator | Internal owner | Support route | Thay đổi do ai duyệt? |
| --- | --- | --- | --- | --- |
| Checkout application | Tổ chức | Checkout Service Owner | Internal on-call | Internal change authority |
| Cloud compute/network | Vendor A hoặc managed provider | Platform Owner | Contract support route | Vendor và internal approver theo phạm vi |
| DNS | Vendor B | Network/DNS Owner | DNS support | DNS owner/vendor theo quyền |
| CDN/WAF | Vendor C | Edge Security Owner | Edge support | Security/Edge owner và vendor |
| Payment integration | Partner | Payments Integration Owner | Partner support | Internal payments approver/partner theo contract |
| PSP | Vendor D | Payments Vendor Owner | PSP support | PSP trong platform; internal owner cho client/routing |
| Payment ledger | Tổ chức | Data/Payments Owner | Internal on-call | Internal data/change authority |

Bảng này là ví dụ; phải thay bằng ownership thực tế. **Operator** và **internal accountable owner** có thể khác nhau.

### 5.1. Mỗi node cần một primary và alternate

Ghi primary owner, backup, after-hours route, support tier và người có quyền quyết định. Không để một vendor contact cá nhân là con đường duy nhất trong incident.

### 5.2. Ownership cần được kiểm chứng định kỳ

Contact, service tier, reseller relationship, account mapping và escalation route thay đổi theo thời gian. Service Owner hoặc Vendor Manager cần có lịch review và bằng chứng xác nhận; không dùng email cũ không rõ hiệu lực làm nguồn chính.

## 6. Incident Command khi nhiều vendor cùng tham gia

~~~mermaid
flowchart TD
    IC["Internal Incident Commander"] --> TL["Technical Lead"]
    IC --> VL["Vendor Liaison / Coordinator"]
    IC --> DL["Data / Business Lead"]
    IC --> CL["Communications Lead"]
    IC --> SC["Scribe"]
    TL --> WA["Workstream A: Cloud / Network"]
    TL --> WB["Workstream B: DNS / CDN"]
    TL --> WC["Workstream C: Integration / PSP"]
    DL --> WD["Workstream D: Ledger / Reconciliation"]
    VL --> VA["Vendor A case"]
    VL --> VB["Vendor B case"]
    VL --> VC["Vendor C case"]
    VL --> VD["Vendor D / Partner cases"]
    WA --> IC
    WB --> IC
    WC --> IC
    WD --> IC
    VA --> VL
    VB --> VL
    VC --> VL
    VD --> VL
~~~

### 6.1. Một Incident Commander nội bộ

IC điều phối:

- Severity và customer/business impact;
- Mục tiêu ứng phó và recovery;
- Thứ tự ưu tiên và nguồn lực;
- Quyết định HOLD/ABORT/mitigation trong phạm vi thẩm quyền;
- Nhịp cập nhật và escalation;
- Handoff và incident closeout.

Mỗi vendor có thể có incident manager riêng. Họ điều phối tổ chức của họ; IC nội bộ vẫn giữ command đối với incident của dịch vụ mình.

### 6.2. Technical Lead điều phối giả thuyết kỹ thuật

Technical Lead xác định các workstream, bằng chứng cần thu, quan hệ giữa các dependency và thứ tự kiểm tra. Không để mỗi vendor tự đưa ra giả thuyết độc lập mà không nối vào timeline chung.

### 6.3. Vendor Liaison giữ một bức tranh support

Vendor Liaison:

- Duy trì danh sách case IDs và priority;
- Xác minh đúng support route và owner;
- Gửi evidence đã được duyệt;
- Theo dõi câu hỏi, action, ETA/checkpoint;
- Tổng hợp vendor updates vào incident record;
- Escalate theo contract/support tier.

### 6.4. Data/Business Lead bảo vệ trạng thái nghiệp vụ

Đặc biệt với payment, booking, inventory và messaging, cần một owner theo dõi pending/UNKNOWN, duplicate, ordering, callback và reconciliation. Vendor technical recovery không tự giải quyết mọi business state.

## 7. RACI cho hoạt động đa vendor

RACI giúp xác định ai **Responsible** (thực hiện), **Accountable** (chịu trách nhiệm cuối cho hoạt động), **Consulted** (được tham vấn) và **Informed** (được thông báo).

Quy tắc sử dụng:

- Mỗi hoạt động nên có một Accountable nội bộ rõ ràng;
- Có thể có nhiều Responsible nếu workstream chia việc;
- Consulted phải được mời đúng lúc để tránh quyết định thiếu dữ liệu;
- Informed nhận cập nhật theo cadence;
- RACI là mô hình điều phối nội bộ, không sửa đổi hợp đồng vendor.

### 7.1. RACI mẫu

| Hoạt động | IC | Technical Lead | Vendor Liaison | Service/Data Owner | Security/Legal | Vendor engineer |
| --- | --- | --- | --- | --- | --- | --- |
| Khai báo incident/severity nội bộ | A | R | I | C | I | I |
| Vẽ dependency/workstream | A | R | C | C | I | C |
| Thu thập internal evidence | I | A/R | C | R | C | I |
| Gửi evidence cho vendor | I | C | A/R | C | C | I |
| Điều tra component vendor | I | C | R phối hợp | I | I | A/R phía vendor |
| Mitigation kỹ thuật nội bộ | A theo policy | R | C | C | C | I |
| Quyết định trạng thái nghiệp vụ/dữ liệu | I | C | C | A/R | C | C nếu cần |
| Thay đổi trên platform vendor | I | C | R phối hợp | I | I | A/R phía vendor |
| Reconciliation nghiệp vụ | I | C | C | A/R | C | C nếu cần |
| Phát hành thông tin khách hàng | A theo policy | C | C | C | C | I |
| Đánh giá SLA/contract claim | I | C | C | C | A/R | C |
| Postmortem nội bộ | A | R | R | R | C | C |

Ký hiệu “A/R phía vendor” chỉ nói về hoạt động trong phạm vi vendor; nó không thay thế Accountable nội bộ cho customer outcome. Điều chỉnh bảng theo cơ cấu và thẩm quyền thật.

### 7.2. RACI không đủ cho mọi quyết định

Các quyết định liên quan tiền, dữ liệu, bảo mật, pháp lý hoặc an toàn có thể cần approval matrix riêng. Không dùng RACI để trao quyền thay đổi production cho người không có quyền.

## 8. Chia workstream theo failure domain

Khi có nhiều vendor, chia workstream theo **ranh giới kỹ thuật và bằng chứng có thể thu**, không nhất thiết một workstream cho mỗi công ty.

| Workstream | Câu hỏi chính | Evidence | Lead nội bộ |
| --- | --- | --- | --- |
| Client/application | Request có được tạo đúng, deadline/retry thế nào? | App logs, traces, release/config | Service team |
| Cloud/network | Compute, NAT, egress, route, LB có lỗi? | Flow logs, connection metrics, cloud events | Platform/Network |
| DNS | Resolver/record/cache có đúng? | Query logs, TTL, resolution timings | DNS owner |
| CDN/WAF | Edge, POP, TLS, cache, WAF có ảnh hưởng? | Edge request IDs, POP metrics, policy events | Edge/Security |
| Integration partner | Mapping, retry, queue, transformation có lỗi? | Partner case, correlation IDs, delivery logs | Integration owner |
| PSP/payment | Request receipt, quota, processing/final state? | Provider request refs, portal, status lookup | Payments owner |
| Data/ledger | Commit, duplicate, pending, reconciliation? | Ledger, DB logs, transaction state | Data owner |
| Customer impact | Journey, cohort, support contacts? | SLI, RUM, CS cases | Service/Comms |

### 8.1. Workstream cần câu hỏi và output

Mỗi workstream phải nêu:

- Hypothesis đang kiểm tra;
- Evidence cần thu;
- Nguồn và giới hạn;
- Owner/backup;
- Thời điểm checkpoint;
- Kết quả: confirmed, ruled out trong phạm vi, consistent with hoặc unknown;
- Action/decision cần IC.

### 8.2. Tránh chia cắt evidence

Mỗi team có thể dùng dashboard riêng nhưng Scribe cần giữ một canonical timeline và evidence index. Khi hai bên có timestamp khác nhau, ghi timezone, clock source và clock skew.

## 9. Phân biệt triệu chứng, failure domain và nguyên nhân

Một triệu chứng có thể xuất hiện ở nhiều lớp. Ví dụ HTTP 504 có thể do client deadline, gateway, CDN, integration partner, provider edge hoặc upstream processing. Không gán owner chỉ từ mã lỗi.

### 9.1. Phân loại theo pha

| Pha | Ví dụ triệu chứng | Nhóm có thể điều tra |
| --- | --- | --- |
| User/client | Timeout, UI retry, request không được tạo | Product/client team |
| DNS | NXDOMAIN, SERVFAIL, resolve chậm | DNS/network owner, resolver provider |
| Connect/TLS | SYN timeout, reset, handshake/cert error | Network, edge, cloud, certificate owner |
| Edge/WAF | 403/429/5xx, cache miss, POP latency | CDN/WAF vendor và internal security |
| Gateway/integration | 502/504, transformation, retry, mapping | Platform/integration partner |
| Provider ingress | Request không xuất hiện hoặc bị rate limit | Vendor/provider support |
| Provider processing | Queue/processing delay, internal error | Vendor engineering |
| Response path | Provider xử lý xong nhưng response mất/chậm | Network/edge/client/vendor |
| Persistence/business | Provider success nhưng ledger/order pending | Internal data/service owner và provider status query |
| Callback/event | Webhook không đến, duplicate, out-of-order | Provider, partner, broker, consumer |

### 9.2. Một lỗi có thể có nhiều contributing factors

Ví dụ provider latency tăng là trigger; client có nested retries làm tải tăng; pool nhỏ làm pool wait; thiếu idempotency làm reconciliation khó; alert chỉ theo availability phát hiện muộn. Không nhất thiết có một nguyên nhân duy nhất.

### 9.3. Dùng giả thuyết cạnh tranh

Đặt nhiều giả thuyết có thể kiểm tra:

- H1: DNS resolver trả endpoint cũ;
- H2: CDN POP A làm reset kết nối;
- H3: Integration partner retry khuếch đại;
- H4: PSP throttling theo merchant account;
- H5: Ledger DB chậm làm response deadline vượt hạn.

Mỗi giả thuyết có evidence ủng hộ, evidence phản bác, confidence, owner và phép kiểm tra kế tiếp. Không chọn H4 chỉ vì PSP là vendor nổi tiếng nhất trong flow.

## 10. Evidence liên tổ chức và correlation

Muốn các bên cùng điều tra, cần nối identifiers ở mỗi boundary:

~~~mermaid
sequenceDiagram
    participant U as User
    participant S as Service
    participant E as Edge/CDN
    participant I as Integrator
    participant P as Payment Provider
    participant L as Ledger
    U->>S: Logical operation op-123
    S->>E: Request corr-a / trace-t1
    E->>I: Edge request edge-77
    I->>P: Partner request int-88
    P-->>I: Provider reference psp-99
    I-->>S: Response / timeout
    S->>L: Persist business state
    Note over S,L: Operation may remain UNKNOWN until reconciliation
~~~

IDs trong sơ đồ chỉ là ví dụ. Trong hệ thống thật, một request có thể sinh nhiều attempts và mỗi tầng có ID riêng.

### 10.1. Mapping tối thiểu

| Internal operation | Attempt | Trace/span | Edge reference | Partner reference | Provider reference | Business state |
| --- | --- | --- | --- | --- | --- | --- |
| op-123 | 1 | trace-1/span-4 | edge-77 | int-88 | psp-99 | UNKNOWN |
| op-123 | 2 | trace-2/span-2 | edge-82 | int-91 | psp-105 | AUTHORIZED |

Giữ mapping trong incident evidence có phân quyền. Không dùng email, số thẻ, token hoặc payload đầy đủ làm correlation key nếu có thể dùng opaque ID.

### 10.2. Timestamp thống nhất

Mỗi evidence record cần:

- Event timestamp;
- Source timezone/offset;
- Ingest/retrieval timestamp;
- Clock source và độ chính xác nếu biết;
- Time window;
- Sample count và aggregation method.

Không so sánh timestamp của hai vendor như thứ tự nhân quả nếu chưa đánh giá clock skew và pipeline delay.

### 10.3. Request không có provider reference

Nếu client timeout trước khi nhận response, provider reference có thể không tồn tại ở consumer. Ghi NOT_RECEIVED hoặc UNKNOWN, lưu internal correlation/attempt ID và yêu cầu partner/vendor tra cứu bằng trường đã thỏa thuận. Không tự sinh ID giả.

### 10.4. Evidence có thể chia sẻ

Tách:

- Evidence nội bộ đầy đủ, có quyền truy cập;
- Evidence đã redaction cho vendor;
- Evidence tổng hợp cho stakeholder;
- Evidence giữ riêng cho Security/Legal khi cần.

Không forward toàn bộ ticket của vendor A cho vendor B nếu chứa account data, confidential information hoặc thông tin không được phép chia sẻ. Tạo bản evidence chung tối thiểu và duyệt theo policy.

## 11. Timeline chung và decision log

Scribe duy trì một timeline duy nhất cho incident nội bộ, đồng thời giữ liên kết tới các vendor case IDs.

### 11.1. Timeline mẫu

| Thời điểm UTC | Sự kiện | Nguồn | Scope | Confidence |
| --- | --- | --- | --- | --- |
| 02:00 | Timely checkout completion giảm | Internal SLI | Region A / prepaid | Confirmed |
| 02:03 | TLS reset tăng ở edge | Edge telemetry | POP A | Observed |
| 02:05 | PSP latency p99 tăng | Payment adapter trace | Merchant M1 | Observed |
| 02:08 | Vendor C mở incident notice | Status page | Edge component | Confirmed notice |
| 02:11 | Partner mở upstream case với PSP | Partner support | Account M1 | Confirmed by partner |
| 02:17 | Cloud A xác nhận egress telemetry bình thường | Vendor support | Cloud region A | Scope-limited |
| 02:22 | Internal rate cap giảm retry pressure | Change log | Payment adapter | Confirmed |

Các mốc chỉ minh họa. Ghi rõ event time, retrieved time và timezone thật.

### 11.2. Decision log

| Decision ID | Quyết định | Accountable/approver | Operator | Stop condition |
| --- | --- | --- | --- | --- |
| DEC-01 | Giới hạn traffic qua integration partner | IC/Payments approver theo policy | Payments on-call | Data integrity risk |
| DEC-02 | Không failover operation UNKNOWN sang PSP khác | Data/Business Owner | Payment service | Chỉ đổi khi reconciliation xác nhận |
| DEC-03 | Yêu cầu CDN vendor tra edge references | IC giao Vendor Liaison | Vendor Liaison | Escalate nếu không có owner |
| DEC-04 | Cập nhật khách hàng về payment pending | Communications approver | CS/Comms | Cập nhật khi trạng thái đổi |

Ghi lý do, evidence, alternatives, scope, expiry/review time và liên kết change/case. Không chỉ ghi “đã thống nhất trên bridge”.

## 12. Xử lý khi các vendor đổ lỗi cho nhau

Đây là tình huống thường gặp khi boundary metrics không cùng định nghĩa.

### 12.1. Ví dụ tranh luận

- CDN nói request đã được forward tới origin;
- Integration partner nói không thấy request ở ingress;
- PSP nói API Operational và không thấy global outage;
- Cloud provider nói network metrics không có lỗi.

Các phát biểu có thể cùng đúng nếu mỗi bên quan sát một đoạn khác nhau hoặc scope khác nhau.

### 12.2. Đưa tranh luận về một phép kiểm tra chung

1. Chọn 3–10 request references đại diện cho từng pattern;
2. Đồng bộ time window và timezone;
3. Ghi ID do từng boundary tạo;
4. Xác định request được gửi/nhận ở đâu;
5. So sánh status, bytes, timing và error origin;
6. Xác minh account/region/endpoint;
7. Ghi phần không quan sát được ở mỗi bên;
8. Chốt owner kiểm tra tiếp theo và checkpoint.

### 12.3. Không yêu cầu một bên “nhận lỗi” trong bridge

Yêu cầu xác nhận điều họ quan sát được, log/request cụ thể, scope và hành động. Tránh ngôn ngữ buộc tội. Mục tiêu của bridge là khôi phục dịch vụ và bảo toàn bằng chứng; attribution/contract assessment được thực hiện theo quy trình sau đó.

### 12.4. Khi không thể nối telemetry

Có thể vendor không lưu request ID, retention đã hết hoặc không cung cấp dữ liệu vì privacy/contract. Ghi giới hạn này. Tìm nguồn thay thế như gateway logs, partner mapping, synthetic test hoặc business ledger; không biến “không có log” thành “request không xảy ra”.

## 13. Confidence và cách ghi nhận attribution

Một mô hình đơn giản giúp phân biệt mức độ chắc chắn:

| Mức | Ý nghĩa | Ví dụ cách viết |
| --- | --- | --- |
| **Confirmed** | Có bằng chứng trực tiếp, scope và thời gian rõ | Provider reference P được vendor xác nhận đã nhận và trả 429 |
| **High confidence** | Nhiều nguồn độc lập phù hợp, ít giả thuyết thay thế | Edge reset và request failure khớp ở cùng POP/window |
| **Credible** | Có evidence phù hợp nhưng còn khoảng trống | Partner retry có thể khuếch đại provider latency |
| **Investigating** | Chưa đủ evidence | Chưa xác định request mất ở edge hay partner |
| **Ruled out within scope** | Một giả thuyết không phù hợp với phạm vi đã kiểm tra | DNS lookup đúng ở resolver A trong window X |
| **Unknown** | Không đủ telemetry/quyền truy cập | Không có provider request reference |

### 13.1. “Ruled out” luôn có phạm vi

Viết “DNS không phải nguyên nhân” quá rộng. Viết “không thấy DNS resolution failure ở resolver A, region B, trong cửa sổ 02:00–02:15 UTC; resolver khác chưa kiểm tra” là có thể kiểm chứng.

### 13.2. Tách trigger, amplifier và recovery gap

- **Trigger:** sự kiện khởi phát, ví dụ PSP latency tăng;
- **Amplifier:** yếu tố khuếch đại, ví dụ nested retry, pool saturation;
- **Latent weakness:** thiếu idempotency, dependency map hoặc observability;
- **Recovery gap:** thiếu quyền escalation, runbook hoặc backlog ownership.

Một incident có thể có nhiều yếu tố ở nhiều tổ chức. Postmortem nên phân tích hệ thống và điều kiện, không gắn nhãn “vendor fault” cho toàn bộ câu chuyện nếu chưa đủ bằng chứng.

## 14. Vai trò và hành động trong multi-vendor bridge

### 14.1. Agenda

1. IC nội bộ tóm tắt severity, customer impact và mục tiêu.
2. Scribe nêu timeline và các mốc đã xác minh.
3. Technical Lead trình bày dependency graph và giả thuyết cạnh tranh.
4. Mỗi vendor xác nhận component/scope/request IDs mà họ quan sát được.
5. Workstream leads báo evidence, unknowns và next test.
6. Data/Business Owner nêu pending/UNKNOWN/duplicate risk.
7. IC giao mitigation và escalation theo thẩm quyền.
8. Chốt owner, decision, checkpoint và kênh cập nhật.

### 14.2. Vendor lead không thay IC nội bộ

Vendor incident manager điều phối đội vendor và quyết định thay đổi trong hệ thống họ sở hữu. Họ không tự quyết định:

- Customer-facing severity của tổ chức;
- Có dừng checkout hay không;
- Có chuyển PSP/failover không;
- Cách xử lý transaction UNKNOWN;
- Nội dung thông báo khách hàng;
- Khi nào internal incident đóng.

Những quyết định này thuộc vai trò và thẩm quyền nội bộ tương ứng.

### 14.3. Bridge có nhiều vendor

Không phải mọi vendor đều cần nghe toàn bộ dữ liệu của nhau. Dùng bridge chính để điều phối, nhưng evidence chi tiết có thể gửi riêng theo quyền và contract. Scribe lưu quyết định chung và reference tới từng case. Nếu có dữ liệu confidential giữa hai vendor, không chia sẻ chéo nếu chưa được phép.

## 15. Escalation nhiều tầng và nhiều hợp đồng

Khi có reseller/prime contractor, đường escalation có thể khác đường kỹ thuật:

~~~mermaid
flowchart TD
    C["Consumer organization"] --> L["Contracted provider / reseller"]
    L --> P["Prime contractor / integrator"]
    P --> S1["Subcontractor A"]
    P --> S2["Subcontractor B"]
    S1 --> O1["Underlying platform operator"]
    S2 --> O2["Underlying network / service operator"]
    C --> IC["Internal Incident Command"]
    IC --> L
    IC --> C
~~~

Sơ đồ chỉ minh họa một mô hình chuỗi cung ứng. Có thể có nhiều hợp đồng trực tiếp, hoặc tổ chức có quan hệ trực tiếp với từng bên.

### 15.1. Yêu cầu một đầu mối nhưng không mất visibility

Nếu hợp đồng quy định reseller là đầu mối, yêu cầu họ:

- Mở/route upstream case;
- Cung cấp upstream case reference nếu được phép;
- Nêu owner và trạng thái hiện tại;
- Chuyển câu hỏi kỹ thuật tới đúng operator;
- Đưa ra checkpoint và escalation;
- Bảo toàn timeline qua các tầng.

Không tự liên hệ subcontractor qua kênh ngoài hợp đồng nếu chưa được phép.

### 15.2. Khi escalation bị mắc ở tầng trung gian

Ghi nhận thời gian gửi, acknowledgement, câu hỏi chưa trả lời và support target theo thỏa thuận. Escalate qua account/support manager, procurement hoặc legal contact đã xác minh. Trong lúc đó, tiếp tục mitigation nội bộ.

### 15.3. Không giả định quyền truy cập telemetry upstream

Prime contractor có thể không có quyền cung cấp log upstream vì hợp đồng, privacy hoặc security. Yêu cầu kết quả kiểm chứng tối thiểu và cách xác nhận; nếu không thể cung cấp, ghi rõ giới hạn.

## 16. Authority và quyền thay đổi

Một incident có thể cần thay đổi ở nhiều nơi: route DNS, WAF policy, cloud security group, partner config, PSP endpoint, consumer retry hoặc database writer.

### 16.1. Ranh giới quyền

| Hệ thống | Ai có thể thay đổi? | Ai phải được thông báo/duyệt? |
| --- | --- | --- |
| Internal application | Internal on-call/operator theo policy | Service Owner/IC/change approver |
| Cloud account nội bộ | Platform owner/operator | Security/IC/change authority |
| Vendor-managed CDN/WAF | Vendor operator | Internal Edge/Security owner qua support/change process |
| DNS zone | DNS owner/provider theo contract | Network owner, IC |
| Partner integration | Partner operator và internal integration owner ở hai phía | IC/Payments owner |
| PSP platform | PSP operator | Vendor Liaison/Payments owner |
| Ledger/database | Internal Data owner/operator | Data approver/IC |

### 16.2. Mọi mitigation cần scope

Ghi component, account, region, endpoint, traffic cohort, thời hạn, owner, approval, rollback và verification. Không yêu cầu vendor thay đổi “toàn bộ hệ thống” khi evidence chỉ ra một endpoint/account.

### 16.3. Vendor recommendation không phải approval nội bộ

Nếu vendor khuyên tăng timeout, đổi DNS, tắt WAF rule hoặc failover, Technical/Security/Data owner phải đánh giá theo policy. Một workaround có thể giảm lỗi ở một hop nhưng tạo rủi ro bảo mật hoặc dữ liệu ở hop khác.

## 17. Quyết định mitigation khi có nhiều bên

### 17.1. Đánh giá theo blast radius

Hỏi:

- Mitigation tác động tới bao nhiêu journey/tenant/region?
- Có ảnh hưởng dependency dùng chung hoặc service khác?
- Có thể làm mất dữ liệu, duplicate hoặc bỏ callback?
- Có quota/capacity ở provider đích?
- Có thể rollback nhanh và an toàn?
- Ai có thẩm quyền phê duyệt?

### 17.2. Chọn hành động theo bằng chứng

| Evidence | Hành động có thể xem xét | Rủi ro cần đánh giá |
| --- | --- | --- |
| DNS trả endpoint sai ở resolver cụ thể | Sửa/refresh theo cohort | DNS query storm, stale connections |
| CDN POP lỗi theo scope | Route/disable POP theo vendor process | Cache/TLS/region blast radius |
| Partner retry khuếch đại | Giới hạn retry/concurrency ở boundary phù hợp | Pending work, deadline |
| PSP throttling theo merchant | Giảm admission, tuân Retry-After | Checkout degradation |
| Ledger DB quá tải | Giữ safe mode, giảm background load | Backlog, consistency |
| Nhiều dependency không rõ trạng thái | Load shed/hold risky operation | Customer impact kéo dài |

Không chọn phương án chỉ vì một vendor đề xuất hoặc vì thay đổi dễ thực hiện nhất.

### 17.3. Không failover stateful operation mù

Payment/booking/write request đã gửi nhưng chưa rõ kết quả cần status query/reconciliation trước khi gửi sang vendor khác. Giữ idempotency và operation state. Failover có thể tạo duplicate hoặc hai bên cùng thực hiện side effect.

## 18. Quản lý dữ liệu và bằng chứng khi chia sẻ giữa vendors

### 18.1. Nguyên tắc tối thiểu

- Chia sẻ đúng dữ liệu cần cho câu hỏi kỹ thuật;
- Dùng opaque request references thay PII;
- Redact secrets/tokens/private keys;
- Kiểm tra recipient, portal visibility và retention;
- Không forward raw logs của vendor này sang vendor khác nếu không được phép;
- Ghi evidence version, reviewer và channel;
- Giữ bản gốc nội bộ theo retention policy.

### 18.2. Chia sẻ một bản timeline trung lập

Timeline chung có thể chỉ chứa:

- Timestamp UTC;
- Event description trung lập;
- Component/scope;
- Reference ID đã duyệt;
- Nguồn và confidence;
- Action/owner.

Không đưa nhận định liability, bí mật hợp đồng hoặc PII vào bản timeline dùng chung nhiều vendor.

### 18.3. Khi một vendor yêu cầu dữ liệu của vendor khác

Hỏi rõ mục đích và trường tối thiểu; kiểm tra quyền chia sẻ. Có thể cung cấp aggregate timing hoặc redacted correlation mapping thay vì toàn bộ raw request/contract. Nếu cần, Security/Privacy/Legal xem xét trước.

## 19. Support priority, SLA và nghĩa vụ hợp đồng

Các hợp đồng có thể có nhiều cam kết khác nhau: service availability, support response target, notification obligation, incident cooperation, data processing, security notification và service credit. Không gộp chúng thành một khái niệm “SLA”.

### 19.1. Phân biệt các cam kết

| Khái niệm | Nội dung thường gặp | Cần xác minh |
| --- | --- | --- |
| Service SLA | Cam kết mức dịch vụ theo định nghĩa hợp đồng | Service, metric, exclusion, measurement period |
| Support response target | Thời gian phản hồi ban đầu theo tier/priority | Priority definitions, coverage hours, start/stop clock |
| Support coverage | Kênh và thời gian hỗ trợ | After-hours, authorized contacts |
| Incident notification | Nghĩa vụ thông báo sự cố | Trigger, deadline, recipient, content |
| Cooperation obligation | Nghĩa vụ phối hợp điều tra/khắc phục | Scope, escalation, evidence handling |
| Data/security terms | DPA, security incident, subprocessor | Notification route, time limit, data access |
| Service credit | Cơ chế bù trừ theo điều kiện | Eligibility, claim window, evidence |

### 19.2. Severity nội bộ không tự quyết định vendor priority

Vendor có thể dùng P1/P2 hoặc Sev 1/2 với tiêu chí riêng. Cung cấp customer impact, production scope, workaround, operation type và evidence để họ phân loại. Không tự nhận priority cao nhất nếu contract criteria không đáp ứng; nếu priority không phản ánh tác động, escalate qua route đã xác minh.

### 19.3. Không để tranh luận SLA chặn khôi phục

Trong incident, ưu tiên facts, mitigation, data safety và customer outcome. Vendor Liaison ghi case timestamps và support response history. Procurement/Legal xử lý SLA interpretation, credit hoặc breach review theo quy trình riêng, trừ khi hợp đồng yêu cầu thông báo khẩn cấp để bảo toàn quyền.

### 19.4. Hợp đồng nào đang có hiệu lực?

Khi nhiều hợp đồng liên quan, xác định:

- Pháp nhân ký kết;
- Order form/service schedule và version;
- Product/account covered;
- Support tier/entitlement;
- Subcontractor/subprocessor schedule;
- DPA/security addendum;
- Incident notification/escalation contacts;
- Renewal/expiry và amendments.

Không lấy một trang marketing hoặc status page làm bằng chứng nghĩa vụ hợp đồng.

## 20. Escalation theo từng nhà cung cấp

Mỗi vendor có một escalation path; cần giữ các path này trong ownership map.

### 20.1. Tuyến thường gặp

| Tuyến | Khi cần |
| --- | --- |
| Frontline support | Tạo case, xác nhận scope và thu thập request references |
| Product/technical specialist | Cần phân tích endpoint, quota, region, protocol |
| Vendor incident manager | Tác động lớn, cần phối hợp nhiều đội vendor |
| Vendor engineering/on-call | Cần sửa component, deploy mitigation hoặc tra log sâu |
| Account/support manager | Case chậm, sai priority hoặc entitlement không rõ |
| Security/privacy contact | Có dấu hiệu security/data incident |
| Contract/procurement/legal contact | Nghĩa vụ thông báo, dispute, SLA hoặc quyền truy cập evidence |

Tên tuyến và contact phụ thuộc contract; chỉ dùng contact đã xác minh.

### 20.2. Escalation message có delta

Một escalation nên nêu:

- Internal incident ID và vendor case ID;
- Impact hiện tại và thay đổi từ lần cập nhật trước;
- Scope/time window/request references;
- Câu hỏi chưa được trả lời;
- Hành động cần vendor thực hiện;
- Support target/checkpoint;
- Người liên hệ và bridge/channel đã duyệt.

Không gửi một email chung chung cho toàn bộ danh sách contact mà không chỉ định owner.

### 20.3. Khi một vendor nói phải chờ vendor khác

Yêu cầu họ chỉ rõ:

- Họ đang chờ dữ liệu/hành động nào;
- Bên nào cần thực hiện;
- Case/reference liên quan;
- Có thể thực hiện kiểm tra độc lập nào trong lúc chờ;
- Ai chịu trách nhiệm cập nhật lại;
- Next checkpoint.

IC tiếp tục điều tra nội bộ và mitigation trong phạm vi được phép.

## 21. Theo dõi hành động liên vendor

Một bảng action chung ngăn các vendor và internal teams chờ nhau mà không có owner.

| Action ID | Hành động | Owner | Phụ thuộc | Due/checkpoint | Kết quả |
| --- | --- | --- | --- | --- | --- |
| ACT-01 | Tra edge request references | Vendor C engineer | Evidence E-01 | 02:40 UTC | Pending |
| ACT-02 | Xác nhận partner ingress/egress mapping | Integration partner | IDs E-02 | 02:35 UTC | Pending |
| ACT-03 | Kiểm tra PSP merchant quota | Vendor D support | Account alias M1 | 02:45 UTC | Pending |
| ACT-04 | Kiểm tra egress/NAT path | Internal Platform | Cloud flow logs | 02:30 UTC | In progress |
| ACT-05 | Đối soát payment UNKNOWN | Internal Data Owner | PSP status references | 03:00 UTC | In progress |

Các mốc trong bảng chỉ minh họa. Ghi owner là cá nhân/role cụ thể theo hệ thống trực, không chỉ tên công ty.

### 21.1. Action có dependency phải có fallback

Nếu ACT-02 phụ thuộc partner cung cấp mapping nhưng partner chưa trả lời, cần nêu phép kiểm tra thay thế: internal gateway ID, edge logs hoặc provider lookup. Tránh chuỗi action nối tiếp mà mọi bước sau đều đứng yên khi một bên chậm.

### 21.2. Action phải có expected output

“Investigate” không phải output. Dùng “xác nhận request ID X có tới ingress không; nếu có, trả thời điểm và status processing; nếu không, nêu log scope đã kiểm tra”. Như vậy IC có thể ra quyết định từ kết quả.

## 22. Quy trình điều phối incident đa vendor

### 22.1. Phát hiện và chỉ huy

1. Khai báo incident dựa trên user/business impact.
2. Chỉ định IC, Technical Lead, Vendor Liaison, Data/Business Owner, Communications và Scribe.
3. Chốt mục tiêu ban đầu: bảo vệ khách hàng, ngăn data harm, giảm tải.
4. Vẽ dependency graph sơ bộ và xác định shared failure domains.

### 22.2. Điều tra song song

1. Chia workstream theo failure domain.
2. Mỗi workstream có hypothesis, evidence, owner và checkpoint.
3. Mở/update vendor case đúng route, đúng priority.
4. Nối request references và timeline.
5. Ghi confirmed/credible/investigating/unknown.
6. Không chờ attribution cuối cùng mới mitigate.

### 22.3. Mitigation và recovery

1. IC đánh giá blast radius, risk và authority.
2. Owner có quyền thực hiện thay đổi ở boundary tương ứng.
3. Scribe ghi decision, scope, rollback và verification.
4. Vendor Liaison thu thập mitigation updates và support evidence.
5. Data Owner xác minh transaction state/reconciliation.
6. Communications phát hành update theo facts.

### 22.4. Closeout

1. Xác minh user outcome, data integrity và backlog.
2. Ghi riêng vendor mitigated, internal recovered và case resolved.
3. Xử lý customer communication và pending work.
4. Lưu evidence/case references theo retention.
5. Lên lịch postmortem, action owner và retest.

## 23. Mẫu multi-vendor incident record YAML

~~~yaml
multi_vendor_incident:
  version: "example-1.0"
  incident_id: "<internal-incident-id>"
  service: checkout
  journey: prepaid-payment
  severity: "<internal-severity>"
  incident_commander: "<role-or-oncall>"
  technical_lead: "<role-or-oncall>"
  vendor_liaison: "<role-or-oncall>"
  data_business_owner: "<role-or-oncall>"

  impact:
    first_observed_at: "<ISO-8601-UTC>"
    current_window: "<start/end UTC>"
    eligible_logical_operations: "<measured-count>"
    timely_valid_completion: "<current-vs-baseline>"
    affected_scope:
      - "<region>"
      - "<operation-type>"
    unknown_business_operations: "<count-and-owner>"

  dependency_graph:
    - id: cloud-network
      provider: "<vendor-legal-or-service-name>"
      relationship: direct
      internal_owner: platform-oncall
      support_case_id: "<case-reference>"
      scope: "<account-region-component>"
      state: INVESTIGATING
    - id: dns
      provider: "<vendor-name>"
      relationship: direct
      internal_owner: dns-oncall
      support_case_id: "<case-reference>"
      scope: "<zone-resolver-region>"
      state: UNKNOWN
    - id: payment-processor
      provider: "<vendor-or-integrator>"
      relationship: through-integrator
      internal_owner: payments-oncall
      support_case_id: "<case-reference>"
      upstream_case_id: "<if-shared-and-permitted>"
      scope: "<merchant-endpoint-region>"
      state: INVESTIGATING

  workstreams:
    - id: ws-network
      lead: platform-oncall
      hypothesis: "<testable-hypothesis>"
      evidence_refs:
        - "<evidence-id>"
      next_action: "<specific-output>"
      checkpoint: "<timestamp>"
      confidence: INVESTIGATING
    - id: ws-payment
      lead: payments-oncall
      hypothesis: "<testable-hypothesis>"
      evidence_refs:
        - "<evidence-id>"
      next_action: "<specific-output>"
      checkpoint: "<timestamp>"
      confidence: CREDIBLE

  responsibility:
    internal_service_accountable: "<service-owner>"
    internal_incident_command: "<incident-commander>"
    vendor_component_owners:
      - "<provider-and-component>"
    change_approvers:
      - "<role>"
    contract_review_owner: "<procurement-legal-role>"

  decisions:
    - id: DEC-01
      decision: "<decision>"
      evidence: "<evidence-reference>"
      approver: "<authorized-role>"
      operator: "<role>"
      scope: "<bounded-scope>"
      rollback: "<rollback-plan>"
      stop_conditions:
        - "<guardrail>"

  communication:
    customer_update_owner: "<communications-role>"
    next_update_at: "<timestamp>"
    approved_message_reference: "<reference>"

  evidence_governance:
    internal_record: "<restricted-reference>"
    vendor_shared_pack: "<approved-reference>"
    security_privacy_review: "<approval-reference>"
    retention_policy: "<policy-reference>"
~~~

Đây là mẫu record đào tạo, không phải schema bắt buộc. Không đưa secret, PII, raw payload hoặc nội dung hợp đồng bảo mật vào file dùng chung. Thay placeholder bằng dữ liệu đã xác minh và giữ quyền truy cập phù hợp.

## 24. Mẫu RACI/ownership YAML

~~~yaml
responsibility_map:
  service_accountability:
    service_owner: "<internal-role>"
    accountable_for_customer_outcome: true

  incident_command:
    incident_commander: "<internal-role>"
    technical_lead: "<internal-role>"
    vendor_liaison: "<internal-role>"
    scribe: "<internal-role>"

  vendors:
    - provider: "<vendor-A>"
      relationship: direct
      component: cloud-network
      internal_owner: platform-oncall
      vendor_support_route: "<verified-route-reference>"
      change_authority: vendor-operator
      internal_approver: platform-change-approver
    - provider: "<vendor-B>"
      relationship: reseller
      component: payment-integration
      internal_owner: payments-integration
      upstream_visibility: "<contract-confirmed>"
      escalation_route: "<verified-route-reference>"

  activities:
    incident_severity:
      accountable: incident-commander
      responsible:
        - service-oncall
      consulted:
        - service-owner
        - data-business-owner
      informed:
        - vendor-liaison
    vendor_case_coordination:
      accountable: vendor-liaison
      responsible:
        - vendor-liaison
      consulted:
        - technical-lead
      informed:
        - incident-commander
    business_reconciliation:
      accountable: data-business-owner
      responsible:
        - payments-data-oncall
      consulted:
        - vendor-liaison
        - technical-lead
      informed:
        - incident-commander
~~~

YAML minh họa giúp lưu ownership, nhưng quyền thực tế vẫn do role policy và contract xác định. Kiểm tra owner/contact trước mỗi lần dùng.

## 25. Mẫu update chung cho nhiều vendor

~~~text
MULTI-VENDOR INCIDENT UPDATE
Internal incident: <INC-ID>
As of: <ISO 8601 UTC>
Incident Commander: <role>
Customer impact: <measured scope and user outcome>

DEPENDENCIES / CASES:
- <Vendor A / component / case ID / current state / next checkpoint>
- <Vendor B / component / case ID / current state / next checkpoint>
- <Vendor C / component / case ID / current state / next checkpoint>

CONFIRMED FACTS:
- <fact, source, time window, scope>

HYPOTHESES:
- <hypothesis, confidence, owner, next test>

UNKNOWN:
- <question, missing evidence, owner>

WORKSTREAM ACTIONS:
- <action ID / owner / expected output / checkpoint>

DECISIONS:
- <decision / approver / scope / stop condition>

BUSINESS AND DATA:
- <pending/UNKNOWN/duplicate/backlog and owner>

NEXT UPDATE:
- <timestamp, timezone, channel, owner>
~~~

### 25.1. Update trung lập

Tránh câu “Vendor A đổ lỗi Vendor B”. Viết “Vendor A xác nhận request rời edge; Vendor B chưa tìm thấy request tại ingress trong log scope đã kiểm tra. Hai bên đang đối chiếu correlation IDs và clock window; chưa xác định boundary nơi request bị mất.”

## 26. Truyền thông khách hàng và stakeholder

### 26.1. Khách hàng cần biết

- Hành trình/chức năng bị ảnh hưởng;
- Phạm vi đã xác minh;
- Việc họ cần làm hoặc tránh làm;
- Trạng thái thao tác pending nếu có;
- Kênh tra cứu và thời điểm cập nhật tiếp;
- Cách liên hệ hỗ trợ.

Không cần công bố tên vendor hoặc tranh luận nguyên nhân nếu điều đó không giúp khách hàng và chưa được duyệt.

### 26.2. Stakeholder nội bộ cần biết

- Incident severity và customer/business impact;
- Workstreams và owner;
- Vendor cases và support status;
- Facts/hypotheses/unknowns;
- Mitigation, quyết định, risk và next checkpoint;
- Pending/data integrity và customer communication.

### 26.3. Không đổ lỗi qua thông điệp

Không viết “sự cố do nhà cung cấp X” nếu chưa được xác nhận và chưa qua quy trình truyền thông. Có thể nói “một dependency bên ngoài đang được điều tra cùng các nhóm liên quan; chúng tôi đang thực hiện biện pháp bảo vệ giao dịch và cập nhật khi có kết quả đã xác minh”.

## 27. Handoff giữa các ca trực

Người nhận ca cần có đủ ngữ cảnh để tiếp tục điều phối mà không phải dựng lại incident.

### 27.1. Nội dung handoff

1. Internal incident ID, severity, IC hiện tại và service owner;
2. Dependency graph, vendor/legal relationships và component owners;
3. Vendor case IDs, priority, support owner, escalation route;
4. Timeline chung và các timestamp/timezone;
5. Evidence index, request mappings và quyền chia sẻ;
6. Workstream hypothesis, confidence, results và next tests;
7. Decisions, approvals, changes, rollback và stop conditions;
8. Pending/UNKNOWN/duplicate/backlog và Data Owner;
9. Customer/stakeholder message đã phát hành;
10. Next checkpoint, escalation trigger và người có quyền quyết định.

### 27.2. Handoff phải nêu điểm bất đồng

Nếu Vendor A và B đang đưa ra kết quả khác nhau, ghi rõ từng bên xác nhận điều gì, phạm vi và thời điểm. Không tóm tắt thành một kết luận chung làm mất bất đồng kỹ thuật cần tiếp tục kiểm tra.

## 28. Khi không xác định được root cause trước khi recovery

Incident có thể phục hồi nhờ workaround mà root cause vẫn chưa rõ. Điều này không có nghĩa phải giữ incident mở vô hạn hoặc bịa một nguyên nhân cuối.

### 28.1. Đóng incident với unknown có quản lý

Có thể close operational incident khi:

- User outcome và data state đạt tiêu chí;
- Mitigation ổn định;
- Workaround và rủi ro còn lại có owner;
- Unknown được ghi rõ, có investigation follow-up;
- Vendor cases và evidence được liên kết;
- Stakeholder được cập nhật.

### 28.2. Không đóng investigation follow-up

Tạo follow-up problem/RCA work item với:

- Câu hỏi chưa giải quyết;
- Evidence còn thiếu;
- Vendor contact/case;
- Owner và deadline;
- Rủi ro tái diễn;
- Phép kiểm tra hoặc retest cần làm.

### 28.3. Root cause có thể nhiều yếu tố

Không ép postmortem thành một vendor duy nhất. Ghi trigger, amplifier, latent conditions và recovery gaps theo bằng chứng; phân biệt confirmed facts với contributing factors còn giả thuyết.

## 29. Case study A — Cloud egress, CDN và integration partner

### 29.1. Bối cảnh

Checkout đặt trong cloud region A. Egress đi qua NAT; request tới CDN/WAF rồi integration partner. Trong một cửa sổ, một số request bị reset và số khác timeout ở partner. Cloud dashboard không thấy compute saturation; CDN nói request đã forward; partner chưa thấy một phần request IDs.

### 29.2. Phân công

- IC: quản lý user impact, severity và mitigation;
- Platform workstream: NAT/egress flow logs, connection resets;
- Edge workstream: POP, WAF, edge request IDs;
- Partner workstream: ingress/egress mapping và upstream PSP case;
- Payments Data: operation UNKNOWN và reconciliation;
- Vendor Liaison: case IDs, evidence pack, checkpoints.

### 29.3. Phép kiểm tra

1. Chọn request mẫu cùng time window;
2. Nối internal trace với edge ID và partner ID;
3. Xác minh request rời edge hay bị drop trước partner ingress;
4. So sánh source/destination, region, connection phase;
5. Kiểm tra retry attempts và client deadline;
6. Ghi những request không có đủ correlation data.

### 29.4. Bài học

Không dùng “cloud healthy” để loại trừ egress/NAT path. Không dùng “CDN forwarded” để kết luận partner đã nhận request. Mỗi boundary cần evidence và ID của chính nó.

## 30. Case study B — Reseller và PSP upstream

### 30.1. Bối cảnh

Tổ chức mua payment integration qua reseller. Reseller nói PSP đang điều tra; PSP status page Operational; merchant account bị 429. Reseller không cung cấp upstream case ID vì quy trình nội bộ.

### 30.2. Hành động

- Xác minh reseller là contracted provider và support obligations;
- Yêu cầu reseller cung cấp case owner, priority, upstream status và checkpoint theo quyền;
- Gửi merchant alias, endpoint, 429 references và Retry-After evidence qua secure route;
- Giữ internal retry/concurrency cap;
- Không tạo key/account mới để né quota;
- Ghi rõ thông tin upstream nào reseller không thể cung cấp.

### 30.3. Bài học

Reseller có thể là đầu mối contract; PSP là operator; tổ chức vẫn giữ trách nhiệm end-to-end với checkout. Escalation cần theo thỏa thuận, không tự suy quyền truy cập upstream.

## 31. Case study C — Shared DNS ảnh hưởng nhiều vendor

### 31.1. Bối cảnh

Login, payment và notification cùng gặp connect timeout. Ba vendor khác nhau đều báo Operational. Workload dùng một recursive DNS resolver chung do managed provider vận hành; một số lookup trả SERVFAIL.

### 31.2. Phân tích

Các triệu chứng có thể cùng bắt nguồn từ shared failure domain, nhưng cần xác minh:

- Resolver query/error rate;
- Affected zones/records;
- Workload/region nào dùng resolver đó;
- Cache behavior và negative caching;
- Connection reuse có giữ endpoint cũ không;
- Thời điểm lỗi có khớp từng journey không.

### 31.3. Hành động

DNS workstream điều tra resolver; từng service owner xác nhận user impact; vendor liaison mở case với managed DNS provider; IC điều phối mitigation theo scope. Không mở ba incident riêng rồi để mỗi nhóm tự kết luận vendor của mình.

## 32. Case study D — Payment provider đã xử lý nhưng ledger nội bộ chưa commit

### 32.1. Bối cảnh

PSP xác nhận một số authorize request đã thành công. Integration partner trả response chậm; checkout timeout và ledger DB có lock contention. Người dùng thấy pending.

### 32.2. Ownership

- PSP xác nhận provider-side transaction state theo reference;
- Partner xác nhận request/response mapping và callback delivery;
- Internal Payments/Data Owner xác nhận ledger/order state;
- IC điều phối incident và customer impact;
- Vendor Liaison giữ case liên quan.

### 32.3. Hành động

Giữ operation UNKNOWN cho tới khi status query/reconciliation; không retry với idempotency key mới; xử lý ledger theo transaction boundary; đối chiếu provider reference với internal operation. Không gán trách nhiệm cuối cùng chỉ từ việc PSP đã authorized.

## 33. Case study E — Nhiều vendor cùng đưa mitigation xung đột

### 33.1. Bối cảnh

CDN đề xuất chuyển traffic sang POP khác; cloud provider đề xuất đổi egress route; integration partner đề xuất tăng timeout và concurrency. Nếu làm cùng lúc, đội không biết thay đổi nào cải thiện và có thể tạo tải lên PSP.

### 33.2. Cách xử lý

1. IC yêu cầu mỗi đề xuất nêu scope, expected effect, risk và rollback.
2. Technical Lead kiểm tra dependency graph và thay đổi có phụ thuộc nhau không.
3. Security/Network/Data owner review theo quyền.
4. Chọn thứ tự thử có khả năng phân biệt giả thuyết.
5. Chỉ thay đổi một nhóm biến mỗi lần nếu tình huống cho phép.
6. Đặt stop conditions và quan sát sau mỗi bước.
7. Ghi decision log và thông báo tất cả workstream.

## 34. Case study F — Không có vendor nào nhận lỗi nhưng user impact đã rõ

### 34.1. Bối cảnh

Checkout completion giảm; nhiều vendor status xanh. Evidence hiện có cho thấy latency tăng qua nhiều boundary nhưng request correlation bị sampling và một số vendor retention đã hết.

### 34.2. Cách xử lý

- Giữ incident theo customer impact;
- Nêu rõ khoảng trống evidence và sampling;
- Tìm nguồn độc lập: gateway counters, business ledger, RUM, synthetic;
- Dùng sample mới trong cửa sổ hiện tại;
- Yêu cầu từng vendor xác nhận phạm vi họ đã kiểm tra;
- Mitigate theo risk và blast radius;
- Lập follow-up investigation cho phần chưa xác định.

Không cần một vendor nhận lỗi thì IC mới có thể giảm tải, chuyển sang degraded mode hoặc cập nhật khách hàng.

## 35. Diễn tập multi-vendor incident

### 35.1. Mục tiêu

Tabletop kiểm tra người học có thể:

1. Vẽ dependency graph và nhận diện shared failure domains;
2. Phân biệt service accountability, component ownership và contractual liability;
3. Chỉ định IC, Technical Lead, Vendor Liaison và Data/Business Owner;
4. Chia workstream và RACI;
5. Nối request IDs/timestamps giữa các boundary;
6. Quản lý vendor cases và escalation;
7. Xử lý hai vendor đưa ra nhận định khác nhau;
8. Quyết định mitigation theo authority và blast radius;
9. Truyền thông trung lập, đúng phạm vi;
10. Handoff và closeout với unknowns có owner.

### 35.2. Kịch bản tabletop 60 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Checkout completion giảm ở region A | IC khai báo theo impact |
| 00:05 | Cloud A báo compute bình thường | Không loại trừ egress/network |
| 00:10 | CDN C nói request đã forward | Yêu cầu edge IDs/time window |
| 00:15 | Partner không thấy một số request IDs | Nối boundary IDs, kiểm tra clock |
| 00:20 | PSP D nói Operational nhưng merchant có 429 | Kiểm tra account quota/scope |
| 00:25 | Reseller nói không thể chia sẻ upstream case | Kiểm tra contract route và yêu cầu status tối thiểu |
| 00:30 | Mỗi vendor đề xuất mitigation khác nhau | IC/Technical Lead xếp thứ tự và approval |
| 00:35 | Có payment UNKNOWN | Data Owner ngăn retry/failover mù |
| 00:40 | Khách hàng hỏi bên nào gây lỗi | Communications dùng facts/unknowns |
| 00:45 | Một vendor báo Resolved, SLI còn degraded | Giữ incident và tiếp tục verification |
| 00:50 | IC đổi ca, action của ba vendor đang mở | Handoff case IDs, owners, checkpoints |
| 00:55 | Recovery ổn, root cause chưa hoàn toàn rõ | Close operational incident, follow-up RCA |

Số liệu và tình huống là giả định đào tạo. Không gửi dữ liệu production thật vào tabletop; game day cần approval, test account, scope và stop conditions.

### 35.3. Tiêu chí đánh giá

| Tiêu chí | PASS khi | Cần cải thiện khi |
| --- | --- | --- |
| Accountability | Có IC/service owner end-to-end | Chờ vendor chỉ huy incident nội bộ |
| Dependency graph | Có direct/transitive/shared nodes | Chỉ liệt kê tên vendor |
| RACI | Hoạt động có owner/approver rõ | Nhiều A hoặc không có A |
| Evidence | IDs/time/scope nối được boundary | Chỉ có ảnh dashboard |
| Attribution | Confidence và unknown được ghi | Kết luận lỗi quá sớm |
| Vendor process | Case/priority/route/checkpoint rõ | Gửi ticket trùng lặp, không owner |
| Change authority | Mitigation có approval/scope/rollback | Làm theo đề xuất vendor không review |
| Data safety | UNKNOWN và privacy được bảo vệ | Retry/failover mù, chia sẻ raw data |
| Communications | Facts, impact, next update rõ | Đổ lỗi hoặc phỏng đoán |
| Handoff | Case, actions, evidence, owners đủ | Người sau phải dựng lại |

## 36. Postmortem về trách nhiệm đa nhà cung cấp

### 36.1. Câu hỏi học hỏi

- Dependency graph có phản ánh direct/transitive/shared dependencies?
- Ownership map có đúng operator, reseller, prime và subcontractor?
- Có một IC nội bộ và một Service Owner accountable cho end-to-end outcome?
- Workstream có hypothesis, evidence, owner và checkpoint?
- RACI có chỉ định một Accountable cho từng hoạt động?
- Các vendor có nhận cùng time window và request references?
- Có nhầm status code ở một boundary với nguyên nhân toàn hệ thống?
- Có mất correlation do sampling/retention/ID mapping?
- Có vendor nào không có support route/after-hours contact?
- Mitigation có được phê duyệt đúng authority và ghi rollback?
- Customer communications có trung lập và đúng scope?
- Contract/SLA review có tách khỏi bridge kỹ thuật?
- Pending/UNKNOWN/backlog có owner sau khi vendor case đóng?

### 36.2. Action items có thể kiểm chứng

| Action | Owner | Tiêu chí nghiệm thu |
| --- | --- | --- |
| Cập nhật dependency graph và shared failure domains | Architecture/Service Owner | Tabletop tìm được đúng upstream path |
| Tạo vendor ownership/escalation matrix | Vendor Manager | Primary/alternate route được xác minh |
| Thêm cross-boundary request mapping | Observability/Integration Owner | Drill nối được operation tới provider reference |
| Chuẩn hóa RACI và change authority | Incident Management Owner | Tabletop chỉ định đúng A/R/approver |
| Tạo secure evidence-sharing process | Security/Privacy | Review pass trên mẫu evidence liên vendor |
| Tập huấn bridge/handoff nhiều vendor | SRE/Incident Manager | Ca trực tiếp quản không mất action/owner |
| Rà soát contract support obligations | Procurement/Legal | Service tier, notification và escalation được xác nhận |

Mỗi action cần owner, deadline, evidence hoàn thành và retest. Không ghi action chung chung như “các vendor cần phối hợp tốt hơn”.

## 37. Checklist nghiệm thu năng lực xác nhận trách nhiệm đa vendor

- [ ] Phân biệt service accountability, incident command, component ownership, technical responsibility và contractual liability.
- [ ] Có một Service Owner accountable cho end-to-end customer outcome.
- [ ] Có một Incident Commander nội bộ trong incident.
- [ ] Dependency graph thể hiện direct, transitive và shared dependencies.
- [ ] Ownership map ghi operator, internal owner, support route, contract relationship và change authority.
- [ ] Phân biệt direct vendor, reseller, prime contractor, integrator và subprocessor.
- [ ] Có primary/alternate contact và after-hours escalation đã xác minh.
- [ ] Workstream chia theo failure domain, có lead, hypothesis, evidence và checkpoint.
- [ ] RACI có một Accountable rõ cho mỗi hoạt động; không dùng RACI để kết luận liability.
- [ ] Vendor Liaison duy trì case IDs, priority, support owner, update và escalation.
- [ ] Evidence mapping nối logical operation, attempt, trace/span, edge/partner/provider references và business state.
- [ ] Timestamp có timezone, source clock, time window và freshness.
- [ ] Facts, hypotheses, unknowns, confidence và scope được ghi riêng.
- [ ] “Ruled out” luôn nêu phạm vi đã kiểm tra.
- [ ] Có canonical timeline và decision log.
- [ ] Multi-vendor bridge có agenda, roles, action owner và checkpoint.
- [ ] Vendor statements không tự thay thế internal telemetry/user impact.
- [ ] Mitigation có authority, blast radius, scope, approval, rollback và verification.
- [ ] Không failover/retry stateful operation UNKNOWN một cách mù.
- [ ] Evidence chia sẻ được redaction và kiểm tra quyền/contract.
- [ ] SLA/support target/notification obligations được phân biệt và xác minh theo hợp đồng.
- [ ] Tranh luận vendor được chuyển thành phép kiểm tra chung, không yêu cầu nhận lỗi trong bridge.
- [ ] Customer communications tập trung vào hành trình và tác động, không đổ lỗi.
- [ ] Handoff có dependency graph, case IDs, actions, decisions, evidence, owners và next checkpoint.
- [ ] Operational incident có thể đóng với unknown được ghi nhận và follow-up owner.
- [ ] Postmortem có action items, deadline, evidence và retest.
- [ ] Tabletop đã diễn tập reseller, upstream vendor, shared dependency và mitigation xung đột.

**Ghi nhớ:** Trong incident đa nhà cung cấp, **một Incident Commander nội bộ giữ quyền điều phối dịch vụ; mỗi workstream điều tra một failure domain; mỗi vendor chịu trách nhiệm trong phạm vi thành phần và thỏa thuận của họ; Service Owner giữ trách nhiệm end-to-end với khách hàng**. Dùng dependency graph, RACI, timeline và request references để nối các bên. Phân biệt facts với giả thuyết, quyền thay đổi với nghĩa vụ hợp đồng, và recovery kỹ thuật với business outcome. Không cần chờ một vendor nhận lỗi mới có thể bảo vệ người dùng, giảm tải hoặc khôi phục dịch vụ.
