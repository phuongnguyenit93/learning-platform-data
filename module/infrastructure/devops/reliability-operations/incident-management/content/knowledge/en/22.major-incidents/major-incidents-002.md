# Huy động nhiều nhóm nhưng giữ một đầu mối chỉ huy

Lúc 10:06, tỷ lệ lỗi thanh toán của hệ thống checkout tăng đột biến. Nhóm Ứng dụng nghi bản phát hành vừa triển khai; SRE thấy CPU và memory vẫn bình thường; nhóm Network phát hiện mất gói trên một tuyến; nhóm Database ghi nhận connection pool tăng; đối tác thanh toán thông báo độ trễ API bất thường. Cả bốn nhóm đều có giả thuyết hợp lý, và mỗi nhóm có thể đưa ra một thay đổi nhanh trên production. Nếu họ thực hiện đồng thời mà không có điều phối, kết quả khó đánh giá, biện pháp có thể triệt tiêu nhau và một thay đổi có thể làm trầm trọng sự cố.

Ngược lại, nếu mọi câu hỏi nhỏ đều phải chờ một người đọc từng dòng log, **Incident Commander (IC)** trở thành nút thắt và tốc độ phục hồi giảm. Thách thức của sự cố nghiêm trọng là **huy động đủ năng lực chuyên môn nhưng duy trì một đầu mối điều phối, quyết định ưu tiên và quản lý thay đổi có tác động chung**.

Bài học này thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm bài là thiết kế mô hình phối hợp nhiều nhóm trong một *major incident*: một nơi cập nhật trạng thái chuẩn, **một IC chịu trách nhiệm điều phối**, nhiều nhóm chuyên trách được giao quyền rõ, quyết định có bằng chứng và khả năng bàn giao liên tục.

> **Nguyên tắc:** *Một đầu mối chỉ huy không có nghĩa một người tự làm tất cả hoặc một người quyết thay mọi chủ sở hữu hệ thống.* IC giữ trách nhiệm điều phối toàn sự cố, còn trưởng các luồng kỹ thuật, nghiệp vụ, truyền thông và bảo mật thực hiện phần việc trong quyền hạn của họ. Đối với hành động có rủi ro hoặc tác động chéo, phải có một quyết định điều phối được ghi nhận; với tác vụ nhỏ đã ủy quyền, không cần tạo hàng đợi xin phép IC cho từng bước.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Giải thích vì sao cần một IC khi nhiều nhóm cùng ứng phó và vì sao không nên biến IC thành người trực tiếp debug mọi thành phần.
2. Phân biệt **chỉ huy sự cố**, **đầu mối kỹ thuật**, **người sở hữu thao tác trên tài nguyên**, **người xác minh khôi phục** và **người phát ngôn**.
3. Thiết kế cơ cấu huy động theo luồng công việc (*workstreams*) có owner, mục tiêu, quyền hạn, đầu ra và thời điểm cập nhật.
4. Tổ chức **single source of truth**, một kênh điều phối chính và cách liên kết các phòng kỹ thuật phụ, tránh nhiều war room không thống nhất.
5. Chuẩn hóa trao đổi bằng trạng thái, bằng chứng, giả thuyết, đề xuất, quyết định, hành động và kết quả; dùng giao thức yêu cầu–xác nhận rõ.
6. Phân quyền quyết định theo mức rủi ro; ngăn các thay đổi production đồng thời hoặc mâu thuẫn, nhưng không trì hoãn thao tác an toàn đã được ủy quyền.
7. Thiết kế quy trình huy động, escalation, tiếp nhận nhóm mới, bàn giao vai trò IC và phối hợp với đối tác.
8. Kết hợp phân loại severity, cập nhật stakeholder, theo dõi dữ liệu/queue và điều kiện chuyển khỏi major-incident mode.
9. Áp dụng vào ví dụ sự cố checkout đa nhóm, diễn tập tình huống có chỉ thị xung đột và tự đánh giá qua checklist.
10. Tạo đề xuất cải tiến runbook và postmortem không đổ lỗi khi cơ chế điều phối gây chậm hoặc làm thay đổi chồng chéo.

## 2. Vì sao huy động nhiều nhóm mà thiếu chỉ huy dễ thất bại?

Mỗi nhóm thường nhìn cùng một sự cố qua nguồn dữ liệu và mục tiêu cục bộ:

| Nhóm | Điều họ có thể nhìn rõ | Điều họ có thể bỏ sót nếu làm độc lập |
| --- | --- | --- |
| **Ứng dụng** | Exceptions, runtime version, feature flag, request paths | Mất gói, failover DB, ảnh hưởng tới các dịch vụ khác |
| **SRE/Observability** | SLI, alert, traffic, saturation, tracing | Phức tạp nghiệp vụ, idempotency, giao dịch đang chờ |
| **Platform/Kubernetes** | Pod/node health, scheduling, autoscaler, deployment state | Người dùng có hoàn thành checkout hay không |
| **Network/Edge** | Routing, DNS, TLS, packet loss, upstream health | Logic ứng dụng và tác động khi retry |
| **Database/Data** | Connections, replication, locks, transaction health | Cách ứng dụng xử lý cache, retry và user journey |
| **Security/Privacy** | Credentials, truy cập bất thường, bảo toàn chứng cứ | Rủi ro availability do ngay lập tức thu hồi một secret |
| **Support/Business** | Khiếu nại, giao dịch không hoàn tất, nhóm khách hàng | Ngữ nghĩa clock/log, scope kỹ thuật chính xác |
| **Nhà cung cấp/đối tác** | Trạng thái hệ của họ, API limits và incidents phía họ | Topology nội bộ, quyết định traffic/rollback của ta |

Khi thiếu điều phối, bốn vấn đề xuất hiện cùng lúc:

- **Tranh quyền hành động:** nhóm A rollback image, nhóm B tắt flag, nhóm C chuyển route và nhóm D tăng retry limit. Sau đó khó biết thay đổi nào có tác dụng; tổ hợp hành động có thể phá idempotency.
- **Thông tin phân mảnh:** mỗi nhóm báo kết quả trong một thread khác nhau; IC hoặc khách hàng nhận ba phiên bản của cùng một sự kiện.
- **Bỏ trống trách nhiệm:** ai cũng tưởng nhóm khác đang xác minh backlog hoặc cập nhật khách hàng, nên cuối cùng không ai làm.
- **Ra quyết định dựa trên ưu tiên cục bộ:** nhóm Database muốn bảo vệ primary, nhóm Application muốn tăng traffic, trong khi lợi ích toàn dịch vụ cần trade-off và người chốt trong quyền quy định.

**Một IC có quyền điều phối rõ** giúp giữ một danh sách mục tiêu chung, một thứ tự ưu tiên, một decision log và một nhịp trạng thái. Nhưng IC **không thay thế** quyền chuyên môn/điều hành hệ thống theo chính sách, cũng không phải người duy nhất được phép báo động hoặc đưa ra thông tin.

### 2.1. Khác biệt giữa “một chỉ huy” và “độc đoán kỹ thuật”

| Mô hình | Dấu hiệu | Hệ quả |
| --- | --- | --- |
| **Không có đầu mối** | Nhiều người ra lệnh production không thông báo; hai phòng họp riêng | Thao tác chồng chéo, thất lạc quyết định |
| **IC làm mọi việc** | IC tự truy log, review từng lệnh, viết cập nhật và thao tác | Nút thắt, người chịu trách nhiệm kiệt sức |
| **Chỉ huy đơn nhất có ủy quyền** | IC chốt mục tiêu/rủi ro/ưu tiên, các lead sở hữu workstream và cập nhật đúng cadence | Phối hợp nhanh, quyết định có trách nhiệm |
| **Chỉ huy theo nhóm quyền khác nhau có liên kết** | Availability IC và Security Lead có quyền chuyên biệt nhưng chung mục tiêu và giao thức phối hợp | Tránh vượt quyền và mâu thuẫn khi hai quy trình cùng diễn ra |

Chế độ tốt không yêu cầu mọi tín hiệu đều phải đi qua IC trước khi người được giao quyền được xem metric hoặc đánh giá giả thuyết. Nó yêu cầu **các thay đổi có tác động chéo, ưu tiên chung và quyết định quan trọng** được điều phối bởi một đầu mối.

## 3. Cơ cấu chỉ huy: một IC, nhiều trưởng luồng

### 3.1. Incident Commander: người giữ bức tranh chung

Trong major incident, IC thường chịu trách nhiệm:

- Xác định **mục tiêu ứng phó hiện tại**: giảm thiểu ảnh hưởng người dùng, giữ dữ liệu an toàn, phục hồi đường nghiệp vụ trọng yếu.
- Theo dõi và điều chỉnh **severity, phạm vi, trạng thái và nhịp đánh giá lại** theo policy.
- Thiết lập Incident ID, kênh điều phối chính, tài liệu chuẩn và người ghi nhận.
- Chia việc cho các workstream và chỉ định một owner chịu trách nhiệm đầu ra mỗi luồng.
- Tổng hợp đề xuất/rủi ro đối với thao tác ảnh hưởng nhiều luồng, chọn trình tự và người có quyền phê duyệt.
- Duy trì kỷ luật giao tiếp: không tranh luận tràn kênh, thông báo theo format, ghi decision/action/evidence IDs.
- Escalate khi thiếu người, thiếu quyền, conflict giữa chủ sở hữu hoặc cần quyết định nghiệp vụ/bảo mật.
- Bảo đảm **verification** không bị bỏ quên khi nhóm kỹ thuật thấy một thay đổi “có vẻ thành công”.
- Bàn giao IC khi đổi ca và chuyển công việc còn tồn sang hậu kiểm.

IC **không cần là người có kiến thức sâu nhất** về Kubernetes, database hay payment logic. Giá trị của IC là khả năng giữ quyết định, phân quyền và phối hợp trong điều kiện thời gian, bằng chứng và nhân lực hạn chế.

### 3.2. Technical Lead: tổng hợp giả thuyết và phương án kỹ thuật

Technical Lead (TL) chịu trách nhiệm điều phối **đường phân tích kỹ thuật**: ai điều tra upstream, downstream, release, hạ tầng; nguồn nào đáng tin; cần phép kiểm tra nào để phân biệt giả thuyết. TL thường **đề xuất phương án giảm thiểu** kèm bằng chứng, rủi ro và cách kiểm chứng; IC phối hợp với người có quyền quyết định để chốt triển khai phù hợp.

TL có thể chia nhánh cho các **workstream leads** như Application Lead, Platform Lead, Network Lead, Data Lead. TL không mặc định có quyền sửa sản phẩm/data của tất cả team; thực thi theo service owner và người phê duyệt được quy định.

### 3.3. Scribe, Communications và Verification là vai trò thật

- **Scribe:** quản lý tài liệu chuẩn, timeline, chứng cứ, unknowns, decision/action log, owner và thời điểm. Không phải chỉ “người chép hội thoại”.
- **Communications Lead:** thu thập trạng thái đã được IC duyệt, chuẩn bị update nội bộ/khách hàng theo lịch, tách xác nhận và giả thuyết, tránh lộ thông tin nhạy cảm.
- **Verification Owner:** xác nhận hiệu quả với **SLI, traffic volume, synthetic end-to-end, business outcomes, queue/backlog và dữ liệu**. Không cho phép job hoàn tất thay thế bằng chứng người dùng đã phục hồi.
- **Safety/Privacy/Security role khi cần:** bảo vệ dữ liệu, đánh giá các quyết định nhạy cảm, tuân thủ quy trình chuyên trách.

Trong sự cố nhỏ, một người có thể kiêm vai; nhưng khi đã huy động nhiều nhóm, **tách Scribe và Communications khỏi IC** thường giảm nguy cơ mất nhịp điều phối.

### 3.4. Mô hình trực quan

~~~mermaid
flowchart TD
    IC["Incident Commander — một đầu mối điều phối"] --> TL["Technical Lead — ưu tiên điều tra"]
    IC --> SCR["Scribe — timeline / decision log"]
    IC --> COM["Communications Lead — updates"]
    IC --> VER["Verification Owner — user recovery"]
    TL --> APP["Application workstream"]
    TL --> PLAT["Platform / infrastructure workstream"]
    TL --> DATA["Database / data workstream"]
    TL --> NET["Network / edge workstream"]
    IC -. "liaison theo thẩm quyền" .-> SEC["Security / Privacy response lead"]
    IC -. "liaison theo thẩm quyền" .-> BIZ["Business / customer-impact lead"]
    TL -. "technical contact" .-> VEN["External provider / vendor"]
~~~

Sơ đồ mô tả **luồng điều phối**, không khẳng định IC có quyền quản trị mọi bộ phận hoặc nhà cung cấp. Nhiều tổ chức dùng thêm Operations Lead, Deputy IC, Logistics Coordinator, Liaison Officer hoặc Unified Command. Các vị trí cần được thiết kế theo quy mô và policy, không nhân bản vai trò cho đủ sơ đồ.

## 4. Một nguồn thông tin chuẩn và các kênh làm việc phụ

### 4.1. “Một nơi ghi” không có nghĩa mọi cuộc trao đổi phải ở một phòng

Các nhóm cần trao đổi kỹ thuật nhanh, có thể dùng thread hoặc phòng phụ để đọc log và phân tích. Nhưng **những điều làm thay đổi bức tranh toàn sự cố** phải quay về một nơi chuẩn:

- Thay đổi impact/severity hoặc phạm vi.
- Một giả thuyết bị bác bỏ hoặc có bằng chứng mới quan trọng.
- Đề xuất thao tác production có ảnh hưởng chéo.
- Quyết định phê duyệt/từ chối và người chịu trách nhiệm.
- Hành động bắt đầu, hoàn tất, thất bại hoặc rollback.
- Kết quả verification và rủi ro còn lại.
- Điều cần thông báo cho stakeholder và lịch cập nhật tiếp.

**Incident document** là tài liệu chuẩn để tra cứu; **main war room** là kênh phối hợp thời gian thực. Một nhóm có thể dùng thread riêng cho chi tiết nhưng không được âm thầm thay cấu hình rồi báo vào hôm sau.

### 4.2. Kênh nào dùng để làm gì?

| Kênh | Mục đích | Nội dung nên có |
| --- | --- | --- |
| **Main incident channel/bridge** | Điều phối, phân công, quyết định và kết quả | Impact, status, decision IDs, action owners, blockers |
| **App/Platform/Data subthread** | Phân tích sâu, log/query, hypothesis tests | Link nguồn có quyền, kết quả được tóm tắt trở lại main |
| **Incident document** | Source of truth có thể bàn giao | Timeline UTC, E/D/A/U IDs, owner, status và next update |
| **Restricted evidence store** | Raw logs/traces/dumps/PII và dữ liệu nhạy cảm | ACL, nguồn, retention, audit; không paste raw vào main |
| **Security/privacy room** | Điều tra chuyên trách khi có threat/data exposure | Dữ liệu hạn chế, escalation/decision đúng quyền |
| **Customer/support channel** | Thông báo đã duyệt và phản hồi | Ảnh hưởng, workaround, tiến độ, không lộ root cause đoán |
| **Vendor liaison channel** | Trao đổi với provider, theo hợp đồng và quyền | Dữ liệu đã làm sạch, câu hỏi cụ thể, escalation IDs |

Mỗi phòng phụ cần **một liaison/owner** chịu trách nhiệm đưa quyết định và kết quả quan trọng trở về kênh chính. Nếu nhóm chỉ trao đổi nội bộ mà không cập nhật, quyết định tổng thể sẽ dựa trên dữ liệu lỗi thời.

### 4.3. Mẫu cập nhật từ nhóm kỹ thuật về main channel

~~~text
[WORKSTREAM UPDATE]
Incident: INC-20261014-203
Time UTC: 2026-10-14T10:19:00Z
Workstream: NETWORK/EDGE
Owner: Network Lead
Status: INVESTIGATING
Observed: E11 — packet loss trên route tới provider P, cửa sổ 10:10–10:17Z.
Confidence: SOURCE_OBSERVED; chưa xác nhận root cause của checkout 5xx.
Proposed next test: So request timeout theo edge route/region trong 5 phút.
Risk/production change: READ-ONLY; không thay routing trong bước này.
Decision needed from IC: NO
Next update at UTC: 10:24Z
~~~

Thông điệp như vậy **đủ thông tin để tổng hợp**, không cần copy hàng nghìn dòng log. Cụm “Decision needed from IC: NO” không có nghĩa một nhóm được tự bật failover; nó chỉ nói bước tiếp theo đang được trình bày không cần phê duyệt IC.

### 4.4. Giữ nhịp thông tin thay vì cập nhật từng giây

Một IC có thể áp dụng nhịp:

1. Mỗi workstream cập nhật theo cadence được chỉ định, **hoặc ngay khi có biến cố thay đổi quyết định**.
2. TL tóm tắt 2–3 giả thuyết hàng đầu và đề xuất cần xét.
3. IC chốt ưu tiên/owner, công bố quyết định quan trọng.
4. Verification Owner nêu chỉ số và phạm vi đang phục hồi hay suy giảm.
5. Communications Lead phát bản phù hợp người nhận theo lịch riêng.

Cadence phải phù hợp severity và tốc độ thay đổi, không áp dụng máy móc “mỗi 5 phút” cho mọi nơi. Không đợi đến giờ họp định kỳ khi vừa phát hiện dữ liệu đang bị xử lý trùng hoặc có rủi ro nghiêm trọng.

## 5. Huy động người theo mục tiêu và luồng công việc

### 5.1. Không huy động “cả công ty” khi chưa biết cần ai

Đội ứng phó phải cân bằng **độ phủ chuyên môn** với tiếng ồn và tổn thất nhân lực. Nên phân rã vấn đề thành câu hỏi có owner:

| Câu hỏi/luồng | Nhóm cần gọi | Đầu ra theo thời gian ngắn |
| --- | --- | --- |
| 5xx tăng ở route nào, user journey nào? | SRE/Observability + App | Metric, traffic, affected cohorts, baseline |
| Có liên quan release/flag? | Deployment Owner + Feature Owner | Runtime image/digest, effective flag, diff và timestamps |
| Có dependency timeout? | Network + App + Vendor liaison | Trace/link RTT, upstream status, đối chiếu |
| Có connection pool/replication vấn đề? | Database/Storage Owner | DB health, lock/connection/replication scope |
| Có rủi ro dữ liệu trùng/mất? | Business/Payments + Data Owner | Transaction reconciliation, idempotency, pending count |
| Cần chuyển traffic/rollback không? | TL + relevant Service Owners + IC | Proposal: benefit, risk, scope, owner, verification, fallback |
| Có nghi credential/PII exposure? | Security/Privacy Lead | Restricted handling, risk/response track |
| Có thông báo bên ngoài? | Communications + Support/Business | Stakeholder-safe statement và lịch update |

Chỉ gọi nhóm nếu có **mục đích cụ thể** hoặc dự kiến rủi ro sớm cần năng lực đó. Có thể để các nhóm khác ở mức **informed/standby** với ngưỡng gọi lại. Nếu triệu chứng mở rộng, IC kích hoạt thêm lead thích hợp.

### 5.2. Quy tắc gán công việc: một owner, đầu ra đo được

Một assignment tốt cần có:

- **Incident ID / Workstream ID**.
- **Nhiệm vụ/câu hỏi:** ví dụ “đối chiếu actual flag variant trên những request 503”.
- **Owner accountable:** người/vai trò chịu trách nhiệm đưa kết quả trở về main.
- **Những người hỗ trợ:** reviewer, SME, vendor nếu cần.
- **Phạm vi:** service/region/cohort/time window.
- **Quyền hạn:** đọc, phân tích hay được phép thay đổi gì; cần approval nào.
- **Đầu ra:** Evidence ID, proposal, decision hoặc verification.
- **Next review at UTC:** thời điểm báo trạng thái, không phải lời hứa tìm ra nguyên nhân.
- **Blocker/escalation:** nếu thiếu dữ liệu/quyền, ai giúp tháo gỡ.

Ví dụ:

~~~yaml
incident_id: INC-20261014-203
workstream_id: WS-DATA
objective: "Check duplicate settlement risk for checkout retries"
owner_role: Payments/Data Lead
scope:
  environment: prod
  region: sg
  event_window_utc:
    from: "2026-10-14T10:04:00Z"
    to: "2026-10-14T10:24:00Z"
authorized_activities:
  - "Read-only reconciliation by approved tools"
restricted:
  - "No raw customer data copied into war room"
  - "No retry replay or payment mutation without separate approval"
deliverable:
  - "Count and status of checked transactions; limitations"
  - "Evidence reference and residual risk"
dependencies: ["Transaction ledger access by approved role"]
assigned_at_utc: "2026-10-14T10:15:00Z"
next_review_at_utc: "2026-10-14T10:30:00Z"
status: IN_PROGRESS
~~~

Các trường là **ví dụ quản lý công việc**, không phải permission grant tự sinh. Owner phải có quyền thực tế theo policy; IC không thể cấp quyền truy xuất dữ liệu tài chính bằng cách viết một dòng YAML.

### 5.3. Không mời một người chỉ để họ nghe suốt war room

Chuyên gia có thể đóng góp bằng **consultation ngắn, trả lời câu hỏi cụ thể, review phương án** rồi trở về standby. Người giữ workstream chịu trách nhiệm cập nhật kết quả. Điều này giúp bảo toàn năng lực ứng phó khi một tổ chức có nhiều incident song song.

Nhóm trực tiếp thao tác cần ở lại kênh phù hợp; nhóm chỉ cung cấp thông tin có thể theo dõi tài liệu và được gọi lại khi cần. Một quyết định ưu tiên nhân lực của IC không thay thế quy định bảo đảm đủ on-call cho các dịch vụ khác.

## 6. Giao thức giao tiếp: nói đúng loại thông tin

Trong war room, câu “Payment đang hỏng vì network” có thể trộn **quan sát**, **giả thuyết** và **kết luận**. Nếu một nhóm nghe như mệnh lệnh và đổi route ngay, rủi ro tăng.

### 6.1. Các loại bản ghi cần tách

| Loại | Diễn giải | Ví dụ |
| --- | --- | --- |
| **OBSERVATION** | Điều hệ đo/người phụ trách quan sát trong scope | “E03: 5xx checkout/sg 24% với 500 requests/5m” |
| **HYPOTHESIS** | Giải thích cần chứng minh/bác bỏ | “H02: release mới tăng connection reuse lỗi” |
| **PROPOSAL** | Phương án chưa được chốt | “P01: tắt flag ở 10% traffic trước để kiểm tra” |
| **DECISION** | Điều được người có thẩm quyền chốt, có căn cứ/rủi ro | “D03: cho phép failover sau khi Payments Lead kiểm tra idempotency” |
| **ACTION** | Điều thực tế được thực hiện, started/completed | “A03: routing changed 10:24Z, job ID ...” |
| **VERIFICATION** | Kết quả được đo sau action, còn giới hạn gì | “E18: synthetic thành công, backlog chưa ổn định” |
| **UNKNOWN / BLOCKER** | Câu hỏi chưa rõ, thiếu quyền/dữ liệu hoặc điều kiện | “U04: chưa có transaction reconciliation” |

Một proposal kỹ thuật **không phải chỉ thị**. Một decision không phải action đã hoàn tất. Một action hoàn tất không phải recovery được xác minh.

### 6.2. Đóng vòng giao tiếp (closed-loop communication)

Khi chỉ thị quan trọng được ban hành, nên có vòng **người chỉ đạo → người nhận nhắc lại phạm vi → người ra quyết định xác nhận → người thực hiện báo kết quả**. Ví dụ giả định:

> **IC:** “D07: Phê duyệt chuyển 10% traffic checkout/sg sang tuyến dự phòng theo runbook; chỉ trong cohort C1, do Network Lead thực hiện, Payments Lead xác nhận idempotency trước thay đổi. Nếu double-settlement alarm kích hoạt hoặc 5xx vùng đích tăng, dừng và báo lại.”
>
> **Network Lead:** “Xác nhận tôi sở hữu A07: chỉ 10% checkout/sg, cohort C1, không chuyển toàn vùng. Chưa thao tác cho tới khi Payments Lead xác nhận điều kiện an toàn.”
>
> **Payments Lead:** “Đã kiểm tra điều kiện P07 trong phạm vi đang có; không có blocker từ hệ thống idempotency theo phép kiểm tra đã ghi E16. Tôi không khẳng định rủi ro bằng 0.”
>
> **IC:** “Cho phép bắt đầu A07; Scribe ghi thời gian bắt đầu và theo dõi.”
>
> **Network Lead:** “A07 bắt đầu 10:25 UTC, hoàn tất 10:26 UTC; route revision r-18, đang chờ Verification Owner.”
>
> **Verification Owner:** “E20: checkout success cải thiện ở C1 nhưng mẫu còn nhỏ; theo dõi thêm, chưa xác nhận recovery toàn vùng.”

**Nhắc lại chỉ thị** không phải nghi thức xã giao; nó phát hiện sớm nhầm scope, region, tài nguyên và điều kiện. Tuy nhiên, không cần làm đủ năm lượt cho một truy vấn log chỉ đọc đã được ủy quyền. Áp dụng mức chặt chẽ tương xứng rủi ro.

### 6.3. Giao thức nói khi có bất đồng chuyên môn

Trong incident, App Lead có thể muốn rollback trong khi DB Lead cảnh báo schema không tương thích. Bất đồng không phải chống lệnh; nó là **dữ kiện an toàn cần đưa vào quyết định**.

Gợi ý trình bày:

1. “Tôi quan sát E12…”.
2. “Tôi lo rollback có thể gây… vì…”.
3. “Giới hạn hiểu biết hiện tại là…”.
4. “Tôi đề xuất kiểm tra/biện pháp thay thế…”.
5. “Mốc để quyết định lại hoặc dừng thao tác là…”.

IC điều phối quyết định trong phạm vi thẩm quyền; với vấn đề cần DBA/Security/Business approval, IC phải phối hợp người có quyền. **Không ép một chuyên gia tuyên bố phương án an toàn khi người đó chưa đủ căn cứ.**

## 7. Phân quyền quyết định và kiểm soát thay đổi đồng thời

### 7.1. Quyết định tập trung, thực hiện phân tán

Cần phân biệt hai lớp:

- **Mục tiêu/ưu tiên/rủi ro toàn incident** do IC điều phối và chốt trong phạm vi quyền được giao.
- **Thao tác kỹ thuật cụ thể** do Action Owner/Service Owner thực hiện theo runbook và quyền thực tế. Với các hành động có ảnh hưởng chéo hoặc rủi ro cao, phải xin quyết định/phê duyệt đúng cơ chế.

Một người làm mạng có thể có quyền thao tác load balancer nhưng **không nên tự chuyển toàn bộ traffic khi App/DB đang chạy migration**, nếu điều đó làm thay đổi điều kiện kiểm thử và gây tác động dữ liệu. Ngược lại, một kỹ sư được ủy quyền thực hiện **truy vấn chỉ đọc an toàn** không cần chờ IC xác nhận từng cú click.

### 7.2. Ma trận quyền hành động tham khảo

| Loại hành động | Người có thể chủ động | Khi nào cần IC/phê duyệt khác |
| --- | --- | --- |
| Xem dashboard, log/trace theo quyền | SME/on-call được phân công | Không cần chờ IC, nhưng phải tuân ACL và tránh chặn hệ |
| Lấy sample log/query read-only có phạm vi | Technical/Observability Owner | Nếu có rủi ro I/O, secrets/PII hoặc export ra nơi khác cần chính sách riêng |
| Thay traffic routing, failover, scale lớn | Service/Network/Platform Owner | Cần phối hợp IC và approvals theo blast radius/runbook |
| Rollback image/feature flag | Deployment/Feature Owner | IC chốt trình tự khi nhiều thay đổi, kiểm tra compatibility và rủi ro dữ liệu |
| Restart pod đơn lẻ theo runbook | Authorized on-call | Có thể được ủy quyền khi impact nhỏ; báo IC nếu ảnh hưởng rộng hoặc làm mất bằng chứng |
| Database failover/schema/data mutation | Database/Data Owner có quyền | Quy trình rủi ro cao, IC phối hợp với approver và data/business owner |
| Revoke/rotate credential | Security/Credential Owner | Phối hợp availability IC để giảm rủi ro outage thứ cấp |
| Gửi thông báo khách hàng | Communications Lead | Theo phê duyệt/cadence, không phụ thuộc IC tự viết mọi câu |
| Đóng major mode | IC hoặc vai trò được ủy quyền theo policy | Cần verification và bàn giao các rủi ro còn lại |

**Ma trận này không cấp quyền thực tế.** Chính sách, phân quyền IAM, change-management và điều khoản sự cố đặc biệt của tổ chức quyết định ai có quyền. Không thể “IC bảo rồi” để làm điều một chủ sở hữu hệ thống, Security hoặc quy định pháp lý không cho phép.

### 7.3. Một sổ thao tác tập trung để tránh xung đột

Trong các sự cố đa nhóm, nên giữ bảng *Change/Action Board*:

| Action ID | Resource/scope | Owner | Trạng thái | Decision/approval | Started/complete UTC | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| A01 | Flag `new-payment-routing` / sg | Feature Owner | PROPOSED | D04 đang xét | — | Đo variant và checkout success |
| A02 | Route provider P → Q / cohort C1 | Network Lead | APPROVED, NOT_STARTED | D05 + Payments check | — | E20 SLI/ledger |
| A03 | DB connection-pool size / checkout | Database Owner | ON_HOLD | Chưa có approval | — | Kiểm tra saturation |
| A04 | Rollback image checkout v2.7.1 | Deployment Owner | BLOCKED | Chờ schema compatibility | — | ImageID, traffic, SLI |
| A05 | Collector diagnostic read-only | Observability Owner | RUNNING | Đã ủy quyền | 10:19Z / ... | E14 |

Mọi nhóm thấy **những thay đổi nào đang chờ/đang chạy**, tránh khởi động hai thao tác có thể làm sai phép thử. Nếu action A02 đang chạy, IC có thể tạm giữ A01/A03 để đủ cửa sổ đo hiệu quả, trừ khi tình hình khẩn buộc thay đổi nhanh hơn. Khi buộc thực hiện song song, phải ghi rõ lý do và thừa nhận **khó quy kết hiệu quả của từng thay đổi**.

### 7.4. Không biến “change freeze” thành một khẩu hiệu vô điều kiện

Trong major incident, có thể cần **tạm ngưng thay đổi không liên quan** để giảm nhiễu và rủi ro. Tuy nhiên, một freeze toàn hệ thống có thể ngăn đội khác xử lý một vấn đề an toàn độc lập. Cần xác định:

- **Phạm vi:** service, environment, region, dependency hay toàn tổ chức?
- **Thời gian/điều kiện:** bắt đầu, người chốt, khi nào xem xét lại?
- **Ngoại lệ:** security fixes, recovery actions và thay đổi an toàn có quyền.
- **Cơ chế thông báo:** ai đang deploy, quy trình xin ngoại lệ.
- **Hồ sơ:** decision ID, lý do và thời gian gỡ freeze.

IC không nhất thiết có thẩm quyền đóng toàn bộ lịch phát hành; phối hợp Release/Change Owner theo policy.

## 8. Quản lý hai nhóm muốn thao tác mâu thuẫn nhau

Giả sử lúc 10:15, Application Lead đề nghị rollback image, trong khi Network Lead đề nghị chuyển traffic ngay và Database Lead cảnh báo kết nối cũ vẫn còn đang xử lý. Nếu thực hiện cả ba, có thể phá phiên giao dịch hoặc xóa dấu vết giúp xác định nguyên nhân.

### 8.1. Quy trình giải quyết xung đột

1. **Gọi tên xung đột:** “P01 rollback và P02 route change tác động cùng checkout, có thể làm kết quả không tách được”.
2. **Đặt dịch vụ và an toàn người dùng trước:** rủi ro mất tiền/dữ liệu có thể cao hơn tốc độ hạ 5xx nhất thời.
3. **Yêu cầu đề xuất đủ cấu trúc:** mục tiêu, chứng cứ, scope, prerequisites, blast radius, thời gian thao tác, verification và backout.
4. **Tham vấn chuyên gia sở hữu điều kiện an toàn:** DB/Payments nếu có consistency, Security nếu có credential risk.
5. **Chọn thứ tự/giới hạn:** áp dụng một hành động có thể đảo ngược trước nếu phù hợp; hoặc làm song song có kiểm soát nếu cần giảm tác động ngay.
6. **Ghi D ID và Action Owner:** không chỉ nói “thống nhất rồi”.
7. **Phản hồi cho cả hai nhóm:** phương án nào được chọn, phương án nào on hold, khi nào review lại.
8. **Đo kết quả và kiểm tra giả định:** thấy improvement hay regression, có ảnh hưởng vùng/cohort khác?

### 8.2. Khung proposal để IC so sánh

| Tiêu chí | Rollback image | Disable flag | Chuyển tuyến provider |
| --- | --- | --- | --- |
| **Triệu chứng nhắm tới** | Lỗi sau code change | Lỗi trong nhánh tính năng mới | Timeout dependency |
| **Căn cứ** | Runtime/version correlation | Tỷ lệ lỗi theo actual flag variant | Trace/latency đến provider |
| **Phạm vi** | Service và vùng rollout | Cohort được flag phục vụ | Luồng thanh toán và tuyến network |
| **Rủi ro** | Schema incompatibility, in-flight requests | Cache/config propagation, session | Idempotency, capacity, hợp đồng |
| **Thẩm quyền** | Deployment Owner/IC theo policy | Feature Owner/IC theo policy | Network/Payments Owner theo policy |
| **Kiểm chứng** | ImageID và SLI | Variant và business success | Traffic split và ledger/retries |
| **Điều kiện dừng** | Regression, data error, partial rollback | Variant inconsistent | Double-settlement alarm, target overload |

Mục đích bảng là làm rõ **lựa chọn và trade-off**, không mặc định có một cách luôn tốt nhất. Trong tình huống cực kỳ cấp bách, IC có thể rút ngắn bước phân tích nhưng cần giữ kiểm soát tối thiểu để không làm hỏng dịch vụ thứ cấp.

### 8.3. Nếu một nhóm tự hành động trước khi IC biết

Đây có thể là **khoảng trống quy trình**, không tự kết luận lỗi cá nhân. Cần lập tức:

- Xác minh hành động nào đã chạy và scope/runtime result.
- Ghi `ACTION_UNCOORDINATED` như thuộc tính công việc cho tới khi có đủ dữ kiện, không gắn tên theo hướng quy lỗi.
- Đánh giá có cần dừng hành động khác đang xung đột hoặc rollback tác động phụ.
- Cập nhật main channel và change/action board.
- Hỏi vì sao đường escalation chưa hoạt động: không có quyền gọi IC, khẩn cấp quá nhanh, runbook không rõ delegated authority hay kênh bị lỗi?
- Sau recovery, tạo cải tiến quy trình để vừa **không trì hoãn thao tác cứu dịch vụ** vừa tránh các thay đổi chồng lấn.

Không bắt một kỹ sư chờ IC nếu hành động cứu người dùng thuộc **quyền khẩn cấp đã được xác lập rõ trong runbook** và điều kiện an toàn được đáp ứng. Nhưng phải ghi và thông báo sớm để toàn đội có cùng trạng thái.


## 9. Huy động, thay thế và giải phóng nguồn lực

### 9.1. Huy động theo năng lực cần thiết, không theo danh sách mời dài

Mỗi lần gọi thêm nhóm, IC/TL nên trả lời được:

- **Vì sao gọi:** câu hỏi gì cần chuyên môn, ảnh hưởng/rủi ro nào phụ thuộc câu trả lời?
- **Cần ai:** người có thể xem nguồn, đề xuất, triển khai hay phê duyệt?
- **Khi nào:** cần có mặt ngay, đến mốc review, hay chỉ đứng sẵn?
- **Đầu ra:** evidence, proposal, decision input, verification hay support impact?
- **Kênh nào:** main incident, thread kỹ thuật hay liaison riêng?
- **Khi nào release:** việc hoàn tất, role backup đã nhận hoặc triệu chứng không còn?

Nếu không xác định được mục tiêu, nên cân nhắc để nhóm ở trạng thái được thông báo thay vì tham gia toàn bộ cuộc gọi. Khi dịch vụ tăng blast radius, cách huy động phải mở rộng tương ứng.

### 9.2. Cấu trúc “core team” và “specialist on demand”

| Lớp nhân lực | Ví dụ vai trò | Cách tham gia |
| --- | --- | --- |
| **Core command** | IC, Technical Lead, Scribe, Verification, Communications | Giữ trạng thái liên tục và nhịp điều phối |
| **Active workstreams** | App Lead, Platform, Network, Database, Payments | Điều tra/thao tác theo nhiệm vụ, báo kết quả định kỳ |
| **On-demand specialists** | DNS/identity/queue/cloud provider specialist | Câu hỏi hẹp, thời gian cố định, có liaison |
| **Decision authorities** | Change Approver, Security/Privacy/Data Owner, Business Owner | Tham gia khi có điều kiện an toàn/phê duyệt |
| **Standby/recovery reserve** | Secondary on-call, người có thể nhận ca | Không nhất thiết ở war room, có đường gọi nhanh |

Tổ chức có thể gom nhiều vai trò vào một người trong đội nhỏ, nhưng nên cẩn thận với **xung đột trách nhiệm**: người đang thực hiện failover không nên đồng thời là người duy nhất xác minh kết quả và gửi trạng thái ra bên ngoài nếu có lựa chọn khác.

### 9.3. Sức khỏe ca trực và khả năng tiếp tục vận hành

Major incident kéo dài có thể ảnh hưởng năng lực nhận định. IC cần xem:

- Người nào đã trực liên tục quá lâu hoặc đang phải xử lý nhiều sự cố?
- Vai trò nào không có người thay thế hoặc đường escalation dự phòng?
- Có cần Deputy IC hoặc Workstream Deputy để đảm bảo bàn giao mượt không?
- Có chuyên gia nào chỉ cần làm 20 phút rồi được release?
- Ai tiếp tục giám sát các dịch vụ khác khi phần lớn SRE tham gia?
- Mốc giao ca đã chuẩn bị và quyền truy cập đã kiểm tra chưa?

Mục tiêu không phải bảo một cá nhân “chịu trách nhiệm 24 giờ”, mà là thiết kế **continuity of command**. Một ca sau cần có thể tiếp tục ngay, không phải dựng lại toàn bộ câu chuyện từ chat.

## 10. Bàn giao quyền chỉ huy mà không tạo hai IC song song

### 10.1. Handoff là sự kiện được công bố và ghi nhận

Một trong những rủi ro lớn nhất là IC cũ kết thúc ca, IC mới tham gia nhưng chưa rõ ai có quyền chốt. Do đó cần một **giao thức bàn giao xác nhận hai chiều**:

1. IC hiện tại nêu trạng thái: severity/mode, ảnh hưởng, biện pháp đang chạy, rủi ro và decisions chờ chốt.
2. Scribe đảm bảo incident doc, action board và unknowns register được cập nhật.
3. IC mới xác nhận đã hiểu và **chấp nhận vai trò**; kiểm tra quyền, kênh, danh sách lead.
4. Người bàn giao công bố mốc chuyển quyền ở main channel; Scribe ghi UTC và hai vai trò.
5. Các workstream được thông báo **đầu mối chỉ huy từ thời điểm đó**; các delegated permissions vẫn giữ hay cần review?
6. IC cũ chuyển thành cố vấn ngắn hạn/standby hoặc được release, không tiếp tục ra quyết định song song.

### 10.2. Mẫu handoff từ IC A sang IC B

~~~text
[IC HANDOFF]
Incident ID: INC-20261014-203
Handoff proposed at UTC: 2026-10-14T11:45:00Z
Outgoing IC: Duty IC (shift A)
Incoming IC: Duty IC (shift B)

CURRENT STATE:
  Mode: MAJOR_ACTIVE / MONITORING
  Severity: SEV-1 (theo policy ví dụ)
  Impact: Checkout / prod-sg, lỗi giảm nhưng queue retry còn tồn.
  Verified: E21 — SLI và traffic; E22 — synthetic, cần theo dõi thêm.
  Unknowns: U01 — đối soát giao dịch, U02 — dependency root cause.
  Critical risks: Không chạy rollback image song song với route shift.
  Approved but not started: D08 / A08 — dự phòng, chủ sở hữu Network.
  In progress: A07 — backlog drain, Payments Lead.
  On hold: A09 — pool configuration, chờ TL kiểm tra.
  Next decision review: 11:55 UTC
  Next comms update: 12:00 UTC
  Workstream owners: APP, PLATFORM, NETWORK, DATA, SUPPORT.
  Evidence/incident doc: links with approved access; no secrets in channel.

Incoming IC ACK: YES
Effective handoff at UTC: 2026-10-14T11:47:00Z
Main channel notified: YES
~~~

Thời gian, mã và trạng thái đều **giả định**. Nếu IC mới chưa có quyền đọc nguồn hoặc chưa nhận trách nhiệm, không ghi “handoff complete”; giữ người chỉ huy hiện tại hoặc dùng cơ chế backup theo policy. Mốc bàn giao có thể cần nhanh nhưng **phải rõ ai đang quyết định**.

### 10.3. Bàn giao theo luồng kỹ thuật

Không chỉ IC đổi ca; một App Lead hay Database Lead cũng có thể được thay. Với mỗi workstream cần bàn giao:

- Objective và việc đang kiểm tra.
- Source/evidence refs và giới hạn dữ liệu.
- Action đang chạy và những việc **không được làm song song**.
- Trạng thái quyền/chờ approval/đối tác.
- Phép kiểm tra kế tiếp, mốc review và owner tiếp nhận.
- Tất cả runtime changes đã có và trạng thái rollback path.

Một owner mới chưa nhận việc có thể tạo **BLOCKED_OWNER_HANDOFF**, cần IC/TL xử lý, không giả định nhóm chat có thêm tên là đủ.

## 11. Phối hợp khi có nhiều tổ chức, nhà cung cấp hoặc luồng bảo mật

### 11.1. Một đầu mối **trong incident** không có nghĩa một người có quyền trên tất cả tổ chức

Khi payment provider hoặc cloud platform có major incident riêng, phía nội bộ vẫn có IC cho **ảnh hưởng của dịch vụ mình**. Nhà cung cấp có chỉ huy riêng và quyền quyết định trên hạ tầng của họ. Cần một **liaison** có trách nhiệm giao tiếp, không cố “điều khiển” runbook của đối tác.

Một kịch bản nhiều tổ chức có thể cần **unified coordination** hoặc cơ chế gần với *unified command*, nơi các bên có thẩm quyền riêng thống nhất mục tiêu, kênh trao đổi và quy trình quyết định liên quan nhau. Điều đó **không phủ nhận** nguyên tắc một đầu mối điều phối nội bộ cho Incident ID. Trong hệ thống có pháp lý/quyền quản trị phân tách, không nên áp đặt một IC duy nhất lên các quyền mà họ không sở hữu.

### 11.2. Mẫu liaison với provider

| Trường | Ghi rõ |
| --- | --- |
| Internal incident ID | Mã nội bộ, không chứa customer/credential |
| External incident/ticket ID | Mã của nhà cung cấp nếu họ cung cấp |
| Internal liaison | Một người/vai trò nhận và chuyển kết quả |
| Provider contact | Vai trò/đường escalation hợp lệ |
| Affected endpoints/scope | Chỉ thông tin được phép tiết lộ |
| Current observation | Timeout/error class, timestamps UTC, request count |
| Question asked | Provider đang suy giảm ở API/region nào, ETA có đủ căn cứ không |
| Provider reply | Thời điểm, nguồn, mức tin cậy; không biến trả lời suy đoán thành fact |
| Next coordination point | Mốc cập nhật tiếp, không hứa thời gian phục hồi |
| Decision dependencies | Hành động nội bộ nào chờ/chịu ảnh hưởng từ provider |

Đối tác không nên được mời vào full war room chứa log dữ liệu khách hàng nếu không có nhu cầu và quyền. Cung cấp **sanitized summary** hoặc restricted channel được phê duyệt.

### 11.3. Khi Security Incident Command có quy trình riêng

Ví dụ, trong lúc checkout 5xx tăng, một nhóm phát hiện token xác thực của API thanh toán có thể bị lộ. Hai mục tiêu có thể xung đột:

- Security muốn revoke/rotate token để ngăn truy cập trái phép.
- Availability IC lo rotation trên production làm tăng 5xx khi cấu hình chưa đồng bộ.
- Business Owner lo in-flight transactions và khả năng trùng giao dịch.

Hướng xử lý:

1. Security/Privacy Lead giữ quyền theo quy trình bảo mật riêng, phân loại mức độ và bằng chứng.
2. Availability IC phối hợp phạm vi/điều kiện kỹ thuật để thay token an toàn, nhận yêu cầu khẩn.
3. Ghi **đường quyền phê duyệt riêng** cho revoke/rotate, rollout config và truyền thông.
4. Thống nhất một kế hoạch liên quan hai track với action owner, stop criteria, verification và liên hệ nhanh.
5. Không phát raw credential hoặc thông tin điều tra nhạy cảm trong main incident doc.
6. Nếu hai incident/case IDs cùng tồn tại, lưu liên kết và người đầu mối, không gộp quyền truy cập toàn bộ nguồn.

Một IC trong sự cố availability **không được tự vô hiệu hóa yêu cầu bảo toàn chứng cứ hoặc thay quyết định pháp lý**; ngược lại, Security cần phối hợp tác động vận hành trong phạm vi chính sách. Đây là chỗ cần **một kế hoạch phối hợp, không phải một người nắm mọi quyền**.

### 11.4. Phòng họp trùng nhau và cách hợp nhất

Khi App và Platform đều mở phòng riêng vì cùng dependency, IC có thể:

- Kiểm tra có cùng user impact, cùng dependency và cùng Incident ID mục tiêu không.
- Quyết định một **main incident room** và các thread/subrooms chuyên môn.
- Chuyển timeline, action đang chạy, những quyết định đã chốt và owner từ các phòng vào tài liệu chuẩn.
- Công bố room nào là primary và ai làm liaison cho mỗi nhánh.
- Giữ room Security/Privacy riêng nếu cần quyền hạn phân tách.
- Đánh dấu những thao tác xảy ra trước khi hợp nhất; không xóa dấu vết chỉ để timeline đẹp.

Nếu thực sự có hai sự cố độc lập, không ép hợp nhất cho tiện mà làm mất trách nhiệm từng nhóm. Có thể **liên kết hai incident IDs** với người điều phối cấp cao và ranh giới rõ.

## 12. Truyền thông: một tiếng nói về trạng thái, không bóp nghẹt tín hiệu kỹ thuật

### 12.1. Khác biệt giữa thông tin kỹ thuật và thông điệp tổ chức

Không cần bắt mọi kỹ sư nói đúng một câu khi phân tích. Kỹ sư phải có quyền **nêu giả thuyết cạnh tranh và phản biện an toàn**. Nhưng thông báo tới lãnh đạo, Support, khách hàng và nhà cung cấp cần có một **bức tranh trạng thái thống nhất theo bằng chứng**.

| Loại thông tin | Có thể phân tán theo nhóm? | Cần nhất quán ở đâu? |
| --- | --- | --- |
| Hypothesis kỹ thuật | Có, trong kênh phù hợp và gắn nhãn | TL tổng hợp giả thuyết và evidence |
| Alert/log/trace observations | Có, tùy quyền | E IDs với nguồn, scope, time window |
| Quyết định rủi ro/thay đổi chéo | Không tự chốt phân tán | IC/approver, decision log |
| Action đang chạy | Nhiều owner khác nhau | Một action board chính |
| Verification | Nhiều phép đo và SMEs | Một nhận định recovery có phạm vi |
| Severity/mode | Một trạng thái chính theo policy | IC và incident record |
| Thông báo stakeholder | Chuẩn bị bởi Comms, review trong quyền | Kênh phát hành chính thức |
| Raw PII/secrets/security evidence | Không gửi rộng | Kho hạn chế và track chuyên trách |

Thông điệp **đã duyệt** không phải là kết luận vĩnh viễn. Khi có bằng chứng mới, Communications Lead cần phát update/đính chính có mốc thời gian; Scribe giữ lịch sử thông tin đã gửi.

### 12.2. Mẫu tổng hợp tình hình của IC

~~~text
[INCIDENT STATUS — 10:30 UTC]
Incident: INC-20261014-203
Mode/severity: MAJOR_ACTIVE / SEV-1 (per local policy)
Impact: Checkout success giảm ở prod-sg, một phần cohort chưa xác minh.
Known: E03 5xx tăng và E04 synthetic fail; E20 mới nhất cho thấy C1 cải thiện.
Uncertain: U01 double settlement assessment; U02 root cause; U03 EU scope.
Current actions:
  A07 route shift 10% — completed, verification in progress.
  A08 rollback image — on hold pending schema compatibility.
  A09 ledger reconciliation — Payments Lead in progress.
Next decision: IC review at 10:35Z.
Next stakeholder update: 10:40Z.
Data handling: raw transaction IDs restricted; war room uses safe refs.
~~~

Một status tốt có **thay đổi so với lần trước, rủi ro còn lại và bước kế tiếp**, không chỉ “đang điều tra”. Khi không có dữ kiện mới, ghi blocker/câu hỏi đang chờ và hành động đang tiếp diễn thay vì phát biểu nguyên nhân chưa chắc chắn.

### 12.3. Mẫu báo cáo khách hàng

> “Chúng tôi đang xử lý tình trạng một số giao dịch checkout không hoàn tất tại khu vực bị ảnh hưởng. Nhiều nhóm kỹ thuật đang phối hợp theo quy trình xử lý sự cố nghiêm trọng để giảm tác động và xác minh trạng thái giao dịch. Chúng tôi đang theo dõi kết quả khôi phục và sẽ cập nhật qua kênh trạng thái chính thức khi có thông tin đã xác nhận.”

Chỉ đưa thông tin cụ thể về vùng, số lượng khách hàng, nguyên nhân hoặc thời gian dự kiến khi đã có cơ sở và thẩm quyền. Việc “kích hoạt major mode” là thông tin quản trị nội bộ; nội dung khách hàng cần ưu tiên **ảnh hưởng và hành động phục hồi** theo chính sách.

### 12.4. Khi có thông điệp mâu thuẫn từ các đội

Giả sử Support nói “dịch vụ đã phục hồi”, trong khi SRE cho biết backlog vẫn tăng. Không ép một trong hai nhóm im lặng. IC yêu cầu phân biệt:

- Support thấy người dùng mới đặt hàng thành công ở một cohort.
- SRE đo retry backlog, có thể là hậu quả từ các giao dịch trong quá khứ.
- Business SME có thể chưa xác nhận trạng thái thanh toán đầy đủ.

Thông điệp hợp nhất có thể là “checkout mới đã cải thiện theo dữ kiện hiện tại; đang xử lý giao dịch tồn đọng và tiếp tục giám sát”, thay vì khẳng định “mọi thứ ổn” hoặc “mọi thứ hỏng”.

## 13. Đánh giá lại, rút nhóm và đóng cấu trúc chỉ huy

### 13.1. Chỉ huy thống nhất cần có điểm kết thúc rõ

Một major incident không nên giữ mọi đội trong war room chỉ vì chưa xác định root cause. Khi SLI và user journey đã phục hồi, dữ liệu/queue có owner, các thay đổi nguy cơ cao đã hoàn tất hoặc được quản lý, IC có thể **hạ nhịp điều phối**, release một số nhóm, chuyển một phần điều tra sang postmortem. Tuy nhiên, việc **de-escalate major response** và **resolve incident** là hai quyết định khác nhau.

### 13.2. Điều kiện trước khi release một workstream

| Workstream | Có thể release khi | Phải bàn giao trước khi rời |
| --- | --- | --- |
| Network/Edge | Routing ổn định, không còn thao tác mở hoặc rủi ro cần theo dõi gấp | Revision, traffic split, rollback/monitoring owner |
| Deployment | Runtime version/flag ở mục tiêu và không có rollout pending | Artifact digest, config effective, version mix và owner |
| Database/Data | Không còn tác vụ khẩn, reconciliation đang được quản lý trong quy trình riêng | Pending transactions, data safety, next review |
| Platform | Capacity/health ổn trong phạm vi, node replacement không tạo rủi ro mới | Resource IDs, scaling/failover state, evidence gaps |
| Security/Privacy | Track bảo mật có đầu mối và xử lý theo quyền riêng | Case refs an toàn, risk/hold owner, không raw vào main |
| Support/Comms | Thông điệp, kênh và cadence tiếp tục đã rõ | Stakeholder update owner, ticket routing |
| IC/Scribe | Chuyển mode/incident status theo policy, tài liệu đã chốt trạng thái | Timeline, decisions, unknowns, postmortem owner và handoff |

Nếu một nhóm vẫn đang làm **hành động rủi ro trong production** thì không release owner không có người thay thế. Release người tham gia họp không đồng nghĩa **đóng toàn bộ công việc của nhóm**.

### 13.3. Hạ cấp mà không mất khả năng đáp ứng nếu lỗi quay lại

Cần có:

- Điều kiện **re-activate** major mode nếu SLI, data integrity hoặc rủi ro phục hồi xấu lại.
- Contact/on-call của những lead đã release.
- Audit của những thay đổi tạm và kế hoạch đưa hệ về trạng thái mục tiêu sau incident.
- Monitoring owner, cảnh báo về queue/retry và synthetic.
- Thời gian cập nhật stakeholder kế tiếp.
- Unknown register với priority, owner và review at UTC.
- Dữ liệu chứng cứ cần giữ theo policy và các giới hạn đã biết.

Một de-escalation tốt **không xóa lịch sử command**. Nó chuyển cách vận hành từ nhịp khẩn sang trách nhiệm bình thường có kiểm soát.

### 13.4. Trường hợp không thể giảm chế độ dù app metric xanh

Nếu thanh toán mới thành công nhưng có dấu hiệu **duplicate settlement** đang tiếp diễn, hoặc credential có thể bị lộ mà chưa được kiểm soát, cần duy trì mức phản ứng phù hợp theo policy và track chuyên trách. Mục tiêu ưu tiên không chỉ là latency hoặc 5xx: **an toàn dữ liệu và người dùng** có thể quyết định trạng thái.

Nếu tình huống đã được kiểm soát nhưng còn câu hỏi sâu về root cause, có thể de-escalate và đưa vào postmortem. Đừng giữ phòng họp khẩn chỉ vì muốn câu trả lời hoàn hảo.


## 14. Tình huống xuyên suốt: checkout suy giảm, bốn nhóm cùng muốn sửa

Tình huống sau **hoàn toàn giả định**, được xây dựng để luyện phân vai và điều phối khi nhiều nhóm cùng tham gia. Không dùng các timestamp, ngưỡng hay quyền hành động ở đây làm chính sách của một hệ thống thật.

### 14.1. Bối cảnh và dấu hiệu

Ngày 14/10/2026, vùng Singapore của `checkout-api` gặp lỗi 5xx tăng trong lúc triển khai một nhánh routing thanh toán mới. Gateway gọi đến payment provider có dấu hiệu timeout. Platform cũng nhận được alert về node health; Database Owner thấy connection-pool wait tăng. Support báo một số khách hàng thử thanh toán nhiều lần.

| UTC | Quan sát hoặc sự kiện | Nguồn | Nhận định đúng |
| --- | --- | --- | --- |
| 10:00 | CD job phát hành checkout v2.7.1 báo complete | E01 | Job complete, chưa đủ chứng minh mọi request chạy bản mới |
| 10:01 | Feature flag `new-payment-routing` publish cho cohort C1 | E02 | Rule publish, chưa chắc đã effective ở runtime |
| 10:04–10:05 | 5xx checkout/sg tăng trong metric bucket | E03 | Tác động kỹ thuật có tín hiệu; cần business success và request count |
| 10:06 | Synthetic checkout từ hai điểm đo thất bại | E04 | User journey đang suy giảm trong các điểm kiểm thử |
| 10:07 | On-call và IC phát hiện, kích hoạt major mode theo policy ví dụ | D01 | Cần điều phối, chưa phải root cause |
| 10:09 | App Lead thấy exception payment timeout; Network Lead thấy packet loss trên route P | E05/E06 | Hai quan sát có thể liên quan, nhưng chưa là cơ chế đã chứng minh |
| 10:10 | DB Lead thấy connection pool wait tăng | E07 | Có thể là nguyên nhân, hậu quả của retry hoặc vấn đề khác |
| 10:11 | Platform báo node N7 degraded, chuẩn bị auto-replace | E08 | Dữ liệu local có thể mất, không tự khẳng định node gây checkout lỗi |
| 10:12 | Support báo khách hàng có nhiều lần retry | E09 | Chưa biết có double settlement hay không |

### 14.2. Chuyện gì xảy ra nếu không có một IC?

Giả sử các nhóm phản ứng đồng thời:

- **Application:** triển khai rollback checkout v2.7.1 trên mọi pod.
- **Network:** chuyển 100% traffic provider P sang Q.
- **Database:** tăng connection-pool size để giảm waiting.
- **Platform:** scale thêm replicas, làm tăng tổng connection tới DB.
- **Support:** thông báo khách hàng “lỗi do đối tác và đã xử lý”.

Những hành động này có thể triệt tiêu hoặc khuếch đại nhau. Scale replicas cộng tăng pool có thể vượt giới hạn DB. Chuyển provider khi rollback đang diễn ra có thể làm trạng thái idempotency khó đối soát. Một thông báo root cause sai có thể khiến khách hàng hiểu nhầm, trong khi nguyên nhân chưa có bằng chứng.

**Sự cố nghiêm trọng cần kiểm soát nhịp thay đổi**, không đơn thuần tập hợp chuyên gia.

### 14.3. Cách IC thiết lập cấu trúc ở 10:08

IC công bố:

> “Chúng ta vận hành một incident duy nhất INC-20261014-203. Mục tiêu đầu là giảm lỗi checkout **mà không tạo giao dịch trùng**. Các nhóm tiếp tục read-only investigation trong phạm vi quyền; mọi thay đổi production ảnh hưởng routing, binary, pool hoặc payment state phải ghi proposal và kiểm tra dependency, approval theo runbook trước khi thực hiện. Technical Lead tổng hợp các phương án. Scribe ghi E/D/A/U IDs. Communications Lead quản lý cập nhật. Mốc xem lại quyết định tiếp theo là 10:15 UTC, hoặc ngay nếu xuất hiện rủi ro dữ liệu mới.”

Phân công:

| Workstream ID | Lead | Việc phải trả lời | Đầu ra |
| --- | --- | --- | --- |
| WS-APP | Checkout App Lead | Lỗi theo version/flag, exception path và khả năng rollback | E10 version/trace, P01 |
| WS-NET | Network Lead | Packet loss/timeout theo tuyến P/Q, dự phòng và năng lực | E11/E12 route metrics, P02 |
| WS-DB | Database Lead | Pool waits do traffic/retry hay DB lock? | E13 scope, threshold và P03 |
| WS-PLAT | Platform Lead | Node replacement/replica health, ảnh hưởng deploy và mất evidence | E14 pod/node IDs, replacement audit |
| WS-PAY | Payments Business Lead | Idempotency, retries, pending/duplicate settlement risk | E15 reconciliation plan và safety gate |
| WS-VERIFY | On-call SRE | SLI, synthetic, traffic split, backlog, business success | E16 baseline + E20 hậu thao tác |
| WS-COMMS | Communications Lead | Cập nhật nội bộ/khách hàng có scope và next update | C01/C02 bản duyệt |
| WS-SCRIBE | Scribe | Timeline, decision, action board, unknowns và handoff | T/D/A/U register |

Nhóm Data/Payments không bị buộc phải tham gia từng trao đổi debug network. Họ được gọi đúng lúc để chốt **an toàn giao dịch** của phương án.

### 14.4. Hai đề xuất cạnh tranh ở 10:13

**P01 — rollback binary từ v2.7.1 về v2.7.0:** App Lead có dữ kiện lỗi tập trung trên một số pod mới nhưng chưa xác minh tương thích của schema. **P02 — chuyển 10% checkout cohort C1 từ payment route P sang Q:** Network Lead có chứng cứ packet loss, nhưng provider Q có giới hạn capacity và quy trình idempotency cần kiểm tra.

Technical Lead so sánh và yêu cầu:

- Deployment Owner kiểm tra rollback compatibility/readiness.
- Network Lead xác minh scope/rollback path và traffic capacity ở Q.
- Payments Lead xác nhận cách xử lý in-flight requests, idempotency keys và nguy cơ double settlement.
- Verification Owner chuẩn bị truy vấn 5xx/business success theo cohort và cả region đích.
- Scribe giữ P01/P02 ở trạng thái **PROPOSED** tới khi có quyết định.

IC không bắt cả bốn nhóm chờ để được nhìn thêm log. Họ tiếp tục các phép kiểm tra chỉ đọc đã được giao, đồng thời kiểm soát **thời điểm thay đổi trạng thái production**.

### 14.5. Quyết định D02 có điều kiện

Ví dụ quyết định:

~~~yaml
incident_id: INC-20261014-203
decision_id: D02
decided_at_utc: "2026-10-14T10:17:00Z"
decision_owner_role: Incident Commander
decision: "Approve limited traffic shift for cohort C1, then verify"
approved_action_id: A02
proposed_by_role: Network Lead
execution_owner_role: Network Lead
scope:
  service: checkout-api
  region: sg
  cohort: C1
  traffic_shift_percent: 10
  from_route: P
  to_route: Q
prerequisites:
  - "Payments Lead validates idempotency/fallback safety under approved runbook"
  - "Network Lead verifies route Q capacity and backout path"
  - "Verification Owner records pre-action baseline E16"
concurrency:
  - "Keep binary rollback P01 ON_HOLD during this measurement window"
  - "Keep pool-size change P03 ON_HOLD unless incident risk materially changes"
verification:
  - "5xx numerator/denominator and p95 on C1 and remaining cohorts"
  - "Synthetic checkout and business transaction outcome"
  - "Retry/backlog and duplicate-settlement indicators"
stop_conditions:
  - "Target provider overload"
  - "Unexpected data consistency signal"
  - "Regression of customer success rate"
next_review_at_utc: "2026-10-14T10:27:00Z"
source_evidence: [E03, E04, E11, E12, E16]
status: APPROVED_WITH_PREREQUISITES
~~~

Tất cả ID, ngưỡng, scope và quy tắc đều **giả định**. Trong thực tế, người phê duyệt kỹ thuật hoặc dữ liệu có thể khác IC; record cần liên kết các approval bắt buộc theo policy. D02 không tự chứng minh các prerequisite đã đạt hoặc A02 đã thực hiện.

### 14.6. Hành động và kiểm chứng

| UTC | Mốc | Loại | Diễn giải |
| --- | --- | --- | --- |
| 10:17 | D02 approved with prerequisites | Decision | Cần kiểm tra điều kiện an toàn trước execute |
| 10:19 | Payments Lead và Network Lead báo điều kiện P02 đạt trong scope | Evidence E17/E18 | Quyền hạn/chấp thuận theo policy đã được kiểm tra |
| 10:20 | Action Owner bắt đầu A02 | Action | 10% cohort C1, không phải 100% vùng |
| 10:22 | Traffic split có hiệu lực ở edge/runtime | Evidence E19 | Ghi actual routing, không chỉ job success |
| 10:25 | Synthetic và checkout success của C1 cải thiện | Evidence E20 | Chưa đại diện toàn prod-sg |
| 10:27 | IC đánh giá lại, giữ P01 ON_HOLD | Decision D03 | Tránh thay đổi đồng thời khi đang theo dõi C1 |
| 10:31 | Retry queue của giao dịch cũ còn cao | Evidence E21 | Không đủ để tuyên bố phục hồi toàn bộ |
| 10:36 | Business SME xác nhận một số giao dịch pending cần đối soát | Unknown U01 | Giữ owner và kế hoạch xử lý an toàn |
| 10:44 | Có đủ bằng chứng để mở rộng phương án theo approval riêng | Proposal P04 | Không tự nâng 10% lên 100% |
| 11:00 | Các chỉ số và business checks trong scope được xác nhận ổn định theo runbook giả định | Evidence E25 | Chuẩn bị review hạ cấp, chưa tự khẳng định root cause |

### 14.7. Một nhóm báo “đã sửa xong” thì IC phản hồi thế nào?

Network Lead báo “đổi route thành công, giờ checkout đã ổn”. IC nên hỏi:

- “Actual traffic split tới Q đã đạt mức mục tiêu chưa?”.
- “Trong thời gian quan sát, số request đủ và business success có tăng không?”.
- “Cohort khác và vùng khác có regression không?”.
- “Retry/backlog và pending transactions đang được quản lý thế nào?”.
- “Ai xác nhận theo tiêu chí recovery và trong cửa sổ nào?”.
- “Có thay đổi khác chạy đồng thời làm khó quy kết hiệu quả không?”.

IC không cần tự thực hiện truy vấn PromQL; Verification Owner và các lead cung cấp **bằng chứng có phương pháp, scope và giới hạn**.

### 14.8. Trường hợp Security phát hiện rủi ro song song

Giả sử ở 10:40, Security nhận được thông tin một bản trace export có thể chứa credential. IC không dán raw file vào war room, cũng không tự quyết rằng credential đã bị lộ. IC chỉ định liaison với Security Lead, xác định:

- Có cần hạn chế quyền truy cập link, đánh giá phạm vi tiếp xúc không?
- Credential loại nào và còn hiệu lực không? Security/Credential Owner có cần rotation?
- Rotation có làm thay đổi luồng checkout đang hồi phục không? Có thể phối hợp staging/rolling update an toàn?
- Ai chịu trách nhiệm truyền thông riêng nếu dữ liệu/riêng tư thực sự bị ảnh hưởng?
- Những bằng chứng nào được lưu trong hồ sơ hạn chế thay vì main document?

Track Security có quyền riêng, nhưng **kế hoạch production liên quan checkout** cần được phối hợp để không tạo một outage mới do hai nhóm không biết hành động của nhau.

### 14.9. Kết quả và bài học của tình huống

Từ cùng một tập triệu chứng, đội có thể thấy nhiều giả thuyết hợp lý. Mô hình một IC cho phép **không cần chọn root cause ngay**, nhưng vẫn ra quyết định giảm thiểu theo rủi ro và bằng chứng; workstreams tự điều tra theo thẩm quyền; Scribe/Comms/Verification làm rõ tình trạng; các thay đổi chéo không xảy ra vô thức. Nếu nguyên nhân còn bất định sau phục hồi, các giả thuyết cạnh tranh và telemetry gaps vẫn được giữ để hậu kiểm.

Không nên kết luận “Network đúng, App sai” chỉ vì phương án chuyển route cải thiện lỗi. Thao tác giảm tác động có thể giúp người dùng phục hồi mà chưa chứng minh toàn bộ cơ chế sự cố.

## 15. Các tình huống đặc biệt cần điều chỉnh mô hình chỉ huy

### 15.1. Một IC không phản hồi hoặc mất kết nối

Nếu IC đang điều phối nhưng mất quyền truy cập, mất điện/mạng hoặc quá tải, phải có **backup/deputy path**. Người nhận quyền cần được công bố; không để mọi nhóm tiếp tục tự đoán “IC có lẽ đang xử lý”.

Quy trình tối thiểu:

1. Gọi IC theo kênh ưu tiên; ghi mốc và kết quả.
2. Kích hoạt Deputy/Backup IC theo policy, không tự tạo hai leader.
3. Đọc bản status/decisions/action board gần nhất.
4. Công bố người giữ quyền điều phối từ UTC cụ thể.
5. Rà soát các actions đang chạy và approvals cần thiết.
6. Khi IC cũ quay lại, xác định vai trò tiếp theo qua handoff, không mặc định giành lại quyền ngay.

### 15.2. Chuyên gia giỏi nhất không muốn dừng debug để nghe IC

Một chuyên gia đang kiểm tra một race condition hiếm có thể mang giá trị lớn. IC có thể giao một **workstream liaison** phụ trách báo cáo, để chuyên gia tập trung kỹ thuật. Điều không thể bỏ là thông báo cho điều phối **trước khi thực hiện thay đổi rủi ro** và cung cấp kết quả ảnh hưởng tới quyết định.

### 15.3. Nhóm khác bắt đầu một thao tác khẩn nằm trong quyền được giao

Một service owner có thể được policy ủy quyền restart một instance đang gây tổn hại nghiêm trọng mà không cần IC phê duyệt từng bước. Khi đó phải:

- Xác định đây thực sự là hành động nằm trong quyền/runbook và điều kiện đã thỏa.
- Ghi action ID, resource scope, started/completed, reason và expected verification.
- Báo IC/TL càng sớm càng phù hợp, tránh thay đổi khác xung đột.
- Đo kết quả và tác động phụ.
- Đánh giá sau sự cố nếu giao thức thông báo chưa kịp thời.

Không biến “một IC” thành yêu cầu **trì hoãn mọi can thiệp an toàn đã được phê duyệt sẵn**.

### 15.4. Nhiều incident xảy ra đồng thời và dùng chung SRE

Nếu checkout và identity cùng suy giảm nhưng **nguyên nhân/tác động khác nhau**, có thể cần hai IC, mỗi người chỉ huy một incident; một cấp điều phối nguồn lực hoặc Duty Manager thống nhất ưu tiên nhân sự. Không nên nhập hai sự cố thành một để tránh số lượng war room, cũng không nên tạo hai IC cùng chỉ huy một sự cố duy nhất.

Câu hỏi phân biệt:

- Có cùng nguồn phụ thuộc và cùng người dùng bị ảnh hưởng không?
- Có một kế hoạch giảm thiểu chung hay hai kế hoạch độc lập?
- Quyết định của incident A có làm tác động incident B không?
- Nếu chia, ai điều phối các hành động xung đột trên shared infrastructure?
- Nếu gộp, có mất khả năng theo dõi riêng dữ liệu/severity/communications không?

### 15.5. Incident lớn vượt phạm vi một tổ chức

Một sự cố cloud provider diện rộng có thể kéo theo hàng trăm khách hàng, mỗi bên có IC riêng. Nội bộ cần một IC điều phối việc **phục hồi dịch vụ của mình** và một liaison tới nhà cung cấp; không có quyền ban lệnh trên hạ tầng provider. Trong bối cảnh có nhiều cơ quan hoặc đơn vị với thẩm quyền pháp lý khác nhau, *unified command* có thể điều phối mục tiêu chung nhưng không xóa ranh giới quyết định. Ghi rõ mỗi bên là **owner của việc gì**.

### 15.6. Tranh luận gây căng thẳng trong war room

Một IC hiệu quả cần:

- Cắt ngang tranh luận kéo dài bằng câu hỏi: “Điều gì đã được quan sát? Phép thử nào phân biệt hai giả thuyết? Ai có thể làm trong 5 phút tiếp theo?”.
- Đưa vấn đề ít liên quan sang thread riêng; giữ main channel cho quyết định/risks.
- Mời ý kiến phản biện khi hành động có nguy cơ, không coi bất đồng là bất tuân.
- Không “thắng thua” cá nhân hóa giữa các team; mọi giả thuyết có thể được sửa.
- Cân nhắc nghỉ/đổi ca khi người tham gia quá tải.

Một quyết định cần dừng thao tác vì rủi ro dữ liệu **không phải thất bại của người đề xuất**; đó là thực hiện điều phối trong môi trường chưa đủ dữ kiện.

## 16. Đo chất lượng phối hợp và học từ postmortem không đổ lỗi

### 16.1. Cách đánh giá sau sự cố

Những thước đo hữu ích phải phản ánh **mức độ phục hồi và tính nhất quán quyết định**, không thưởng cho việc báo severity thấp hay giấu escalation.

| Chỉ số/câu hỏi | Ý nghĩa | Giới hạn cần nêu |
| --- | --- | --- |
| Thời gian phát hiện → triệu tập IC | Khả năng chuyển từ alert sang command | Bị ảnh hưởng bởi alert lag, clock skew, on-call availability |
| Thời gian triệu tập → phân vai đủ | Khả năng thiết lập core command | “Đủ” theo scope, không nhất thiết luôn có đủ mọi chuyên gia |
| Số action chồng chéo hoặc không báo | Chất lượng change coordination | Đọc trong bối cảnh quyền khẩn cấp và diễn biến |
| Thời gian từ proposal đến quyết định | Khả năng xử lý trade-off | Không tối ưu tốc độ bằng bỏ kiểm tra dữ liệu |
| Tỷ lệ action có owner/scope/verifier | Chất lượng vận hành và truy vết | Chú ý thao tác rất nhỏ không cần record nặng |
| Số lần thông tin ngoài nhất quán | Chất lượng source of truth/comms | Cần phân biệt bổ sung thông tin hợp lệ với mâu thuẫn |
| Tốc độ xác minh recovery end-to-end | Khả năng đóng vòng người dùng | Phụ thuộc telemetry và business checks |
| Độ đầy đủ handoff | Khả năng tiếp tục ứng phó | Không phải chỉ có tài liệu dài là tốt |
| Tỷ lệ unknowns có owner và review | Kiểm soát rủi ro hậu kiểm | Không nên đo “càng ít unknown càng tốt” |
| Người/giờ tham gia war room | Chi phí huy động | Không dùng riêng để kết luận huy động quá mức |

Không có một KPI đơn lẻ nào chứng minh Incident Command thành công. Một đội huy động sớm và sau đó de-escalate khi phát hiện false positive **có thể đã ra quyết định tốt** theo bằng chứng lúc đó.

### 16.2. Câu hỏi postmortem hướng tới hệ thống

- Runbook có phân biệt rõ quyền IC, TL, Action Owner và approver không?
- Khi có hai đề xuất thay đổi chồng chéo, điều gì giúp/không giúp IC nhận ra xung đột?
- Có nguồn nào không thể mở được do quyền hoặc quá ngắn retention?
- Vì sao một nhóm gửi thông tin ở phòng khác mà main channel không nhận?
- Cần cải thiện dashboard/trace/version labels nào để workstreams đưa ra cùng bức tranh?
- Có đủ nguồn lực để IC/Scribe/Comms làm đúng vai trò khi severity tăng?
- Bàn giao giữa ca có mốc công bố người chỉ huy mới và kế hoạch actions mở không?
- Có người/nhóm ngoài tổ chức nào được cấp quyền rộng hơn nhu cầu không?
- Có security track riêng nhưng thiếu giao thức phối hợp thay đổi production không?
- Hành động nào được thực hiện “đồng thời vô thức”, làm giảm khả năng đánh giá hiệu quả?

Không hỏi “ai đã phá quy trình?” như một kết luận sẵn. Cần xem **thiết kế quyền, kênh, tooling, tải nhận thức, áp lực thời gian và lịch on-call** khiến hành vi nào trở nên dễ xảy ra.

### 16.3. Ví dụ action items có tiêu chí nghiệm thu

| Vấn đề hệ thống | Cải tiến | Owner vai trò | Acceptance criteria |
| --- | --- | --- | --- |
| Hai thay đổi production có thể chạy cùng lúc | Tạo action board có flag conflicting operations | Incident Tooling Owner | Diễn tập cho thấy A01/A02 không bị phê duyệt mâu thuẫn ngoài ý muốn |
| Main room không nhận kết quả từ nhánh Data | Mẫu status và owner liaison cho mỗi workstream | IC Program Owner | Trong drill, tất cả nhánh có update E/D/A đúng cadence |
| IC quá tải do kiêm Scribe/Comms | Bổ sung rota Scribe/Comms cho SEV cao | Operations Management | Roster có backup và diễn tập activation |
| Handoff mất owner | Checklist handoff kèm ACK và mốc UTC | Reliability Lead | Drill đổi ca không có hai IC đồng thời |
| Không đủ quyền xem trace lúc cần | JIT access theo scope và nguồn evidence hạn chế | IAM/Observability Owner | SME có quyền đúng policy, grant/expiry được audit |
| Thiếu xác minh business recovery | Thêm synthetic, transaction outcomes và queue view | Business+SRE Owners | Tiêu chí recovery đo được trong tabletop/staging |
| Provider reply nằm ở inbox riêng | Vendor liaison workflow | Integration Owner | Status quan trọng từ provider có evidence ref và trở về main |

Các ví dụ nên được ưu tiên theo rủi ro thực tế và khả năng triển khai; không biến postmortem thành danh sách hành động quá dài không owner.

## 17. Bài tập thực hành: điều phối sáu nhóm trong major incident

### 17.1. Đề bài A — xây cấu trúc chỉ huy

Giả sử 09:00 UTC, `auth-api` tại prod/sg bắt đầu tăng 5xx khi login. Cùng lúc:

~~~text
09:01 | SRE thấy error-rate /login tăng, RPS giảm 30%.
09:02 | Identity App Lead nghi feature flag vừa bật.
09:03 | Network Lead thấy timeout tới auth provider.
09:04 | Platform Lead nói một node vừa bị thay, muốn restart thêm pods.
09:05 | Security Lead báo có nghi vấn token nhạy cảm xuất hiện trong log export.
09:06 | Support nhận báo cáo khách hàng bị logout lặp.
09:07 | IC được kích hoạt, cần điều phối phản ứng.
09:08 | Database Lead muốn reset connection pool đang waiting.
09:09 | Technical Lead muốn xác nhận actual flag evaluations trước khi quyết định.
~~~

Yêu cầu:

1. Vẽ/sắp xếp cấu trúc **một IC** với các workstreams cần thiết; ai có quyền chỉ huy điều phối, ai là người sở hữu service và security track?
2. Viết ít nhất **sáu assignments** có objective, owner, scope, đầu ra, quyền hành động và thời điểm review.
3. Xác định **hai cặp thao tác có thể xung đột** và cách IC xử lý.
4. Chọn nguồn giúp xác định user recovery khi RPS giảm, không chỉ 5xx.
5. Viết bản status đầu tiên theo định dạng OBSERVED/UNKNOWN/DECISION/ACTION.
6. Nếu Security cần revoke token nhưng Auth đang rollback config, mô tả giao thức phối hợp đúng thẩm quyền.

### 17.2. Đáp án gợi ý A

**Một cấu trúc phù hợp:** IC giữ quyết định toàn incident; Technical Lead dẫn các luồng App/Platform/Network/Database; Scribe ghi timeline; Verification Owner đo login end-to-end; Communications Lead quản lý thông báo; Security Lead điều phối sự kiện token trong kênh chuyên trách và có liaison tới IC. Service owners tiếp tục giữ quyền thao tác trên hệ thống thuộc trách nhiệm.

| Assignment | Owner | Đầu ra | Giới hạn |
| --- | --- | --- | --- |
| WS-APP: Flag effective? | Auth App Lead | Actual variant/version theo request và trace | Read-only tới khi có approval change |
| WS-NET: Dependency timeout? | Network Lead | Route/latency/packet loss theo region | Không tự đổi route production |
| WS-PLAT: Node impact? | Platform Lead | Pod UID, node events, scaling/health | Không restart hàng loạt khi chưa có điều kiện |
| WS-DB: Pool/DB health? | Database Lead | Connection wait/lock metrics, proposal | Không reset pool hoặc DB tự phát |
| WS-VERIFY: Login khôi phục? | SRE + Auth Business Owner | Login success, RPS, synthetic nhiều điểm, session health | Không dùng 5xx aggregate làm kết luận duy nhất |
| WS-SEC: Credential exposure? | Security Lead | Scope, credential assessment, action theo quyền | Raw token chỉ trong kho hạn chế |
| WS-COMMS: Cập nhật? | Communications Lead | Stakeholder-safe status, next update | Không kết luận root cause chưa có bằng chứng |

**Cặp xung đột:** restart pods đồng thời rollback flag làm khó so hiệu quả; reset DB pool trong lúc replica scaling có thể khuếch đại connection pressure. Rotation token đồng thời thay cấu hình auth phải phối hợp để bảo đảm phiên bản mới/old cùng sử dụng credential đúng, không tạo lỗ hổng hoặc outage thứ cấp. IC và các approver chọn thứ tự, action owner, verification/stop conditions.

**Phục hồi:** đo login attempts và successful sessions, traffic split, latency, error count, synthetics đa điều kiện, authentication session refresh, re-login loops, support feedback và ảnh hưởng theo cohort.

### 17.3. Đề bài B — xử lý chỉ thị mâu thuẫn

Tại 10:15, Network Lead nói “đổi 100% route ngay”, Application Lead nói “rollback ngay”, Database Lead nói “cấm rollback vì migration”, trong khi IC chưa xem evidence và khách hàng vẫn lỗi. Bạn là Technical Lead. Hãy:

1. Viết **ba câu hỏi an toàn** cần được trả lời trước thao tác.
2. Viết bản proposal ngắn cho phương án ít blast radius hơn, nếu có.
3. Nêu cách tiếp tục điều tra song song để không chặn tiến độ.
4. Viết quyết định ở trạng thái `PROPOSED`, không giả mạo IC approval.
5. Viết thông điệp cho hai nhóm chưa được chọn, giữ nguyên tinh thần phản biện kỹ thuật.

**Gợi ý:** ghi các tiền điều kiện compatibility và idempotency, trạng thái in-flight, capacity dự phòng; chuẩn bị kiểm chứng cùng stop triggers. Dùng A01/A02 board, giữ các phương án on hold tới khi có thẩm quyền. Nếu hệ thống đang gây hại nghiêm trọng và có thao tác khẩn được policy cho phép, không cản trở một hành động cứu dịch vụ đã được ủy quyền; phải cập nhật IC và ghi rõ lịch sử.

### 17.4. Đề bài C — bàn giao IC giữa ca

Giả sử incident kéo dài từ ca sáng sang ca chiều. IC cũ mất kết nối ngay lúc một action đang chạy, IC dự phòng được gọi. Hãy hoàn thiện:

~~~text
Incident: INC-EXERCISE-HANDOFF
Current severity/mode: ...
Impact and scope: ...
Decisions approved: ...
Actions RUNNING / ON_HOLD: ...
Current workstream owners: ...
Unverified recovery criteria: ...
Sensitive/restricted evidence: ...
Next stakeholder update: ...
Outgoing IC available? ...
Incoming IC ACK at UTC: ...
Effective command transfer at UTC: ...
Who announces the transfer: ...
~~~

Yêu cầu nêu rõ **không được để hai người ra lệnh song song**. Nếu IC cũ quay lại, quyền có chuyển về ngay không? Vì sao? Liên hệ tình trạng IAM/quyền đọc, các thao tác còn chạy và nguyên tắc cấp quyền theo policy.

### 17.5. Đề bài D — chọn cách kết thúc war room

Cho các tình huống giả định:

| Tình huống | Có nên de-escalate major mode ngay? | Lý do cần kiểm chứng |
| --- | --- | --- |
| 5xx về 0 vì service không nhận traffic, vùng đích chưa đo | Chưa đủ căn cứ | Target RPS, success, latency, routing |
| HTTP 5xx ổn, synthetic checkout tốt, queue retry còn tăng | Chưa vội | Backlog, business state, data integrity |
| SLI và nghiệp vụ ổn, còn điều tra vì sao alert đến trễ | Có thể cân nhắc | Hậu kiểm có owner, recovery/risks đã quản lý |
| Có nghi double settlement chưa đánh giá | Thường không đủ căn cứ | Payments/Business Owner kiểm soát rủi ro, policy |
| Một vendor xác nhận họ đã khôi phục, nội bộ chưa kiểm chứng | Chưa đủ căn cứ | Internal SLI và user journey |
| Major mode đã kéo dài 4 giờ nhưng tác động vẫn nghiêm trọng | Không hạ chỉ vì thời lượng | Dựa trên risk/impact và nguồn hiện tại |

Một nhóm đạt khi **không đánh đồng kết thúc command khẩn với xác nhận root cause hoặc đóng mọi ticket**.

### 17.6. Tiêu chí tự chấm

Bài làm tốt phải thể hiện:

- Có **một IC chịu trách nhiệm điều phối** trong phạm vi incident, không có hai mệnh lệnh sản xuất mâu thuẫn.
- Mọi workstream có objective, owner, outcome, scope, quyền và mốc cập nhật.
- TL đưa ra dự đoán kiểm chứng chứ không ép các nhóm chọn một nguyên nhân sớm.
- Action có decision/approval, resource scope, started/completed, verification và stop conditions.
- Các bước read-only an toàn chạy song song được, không biến IC thành bottleneck.
- Có handling riêng cho credential/PII và security authority.
- Truyền thông tổng thể không nói quá dữ liệu hoặc đưa root cause đoán.
- Handoff có ACK và mốc chuyển quyền rõ.
- De-escalation dựa trên user impact, business correctness, backlog và ownership.
- Postmortem rút ra cải tiến hệ thống, không đổ lỗi vì bất đồng chuyên môn.

## 18. Runbook mẫu và checklist cuối bài

### 18.1. Mẫu runbook “One commander, many workstreams”

~~~markdown
# Major incident multi-team command — <INCIDENT_ID>

## A. Khai báo và mục tiêu
- Declared at UTC / severity / policy ref:
- Affected service, journey, region, cohort:
- Current user impact and evidence refs:
- First priority for safe mitigation:
- Incident document/source of truth:
- Main incident channel and permitted subchannels:

## B. Một đầu mối chỉ huy
- Current IC / backup or deputy:
- Technical Lead:
- Scribe:
- Communications Lead:
- Verification Owner:
- Escalation when IC unavailable:
- Authority boundaries (service, security, data, legal):

## C. Active workstreams
| WS ID | Objective | Owner | Scope | Deliverable | Next update UTC | Status |
| --- | --- | --- | --- | --- | --- | --- |
| WS-APP | ... | ... | ... | ... | ... | ... |
| WS-NET | ... | ... | ... | ... | ... | ... |
| WS-DATA | ... | ... | ... | ... | ... | ... |

## D. Decision and change coordination
- Observations (E IDs) and hypotheses (H IDs):
- Proposed mitigations (P IDs):
- Conflict/depends-on matrix among proposals:
- Approvals, authority and prerequisites:
- Action board (A IDs): pending / approved / running / complete / held
- Backout, stop conditions and verification owner:
- Restriction on parallel production changes:

## E. Communication
- Workstream update format/cadence:
- Which liaison reports from each subroom:
- Next leadership/business/support/customer update:
- Status approved by:
- Sensitive evidence and external audience boundaries:

## F. Verification and reassessment
- SLI/errors, latency, traffic count, baseline:
- End-to-end synthetic and business outcomes:
- Queue/backlog, retries, data integrity, security risks:
- Current unknowns (U IDs), owner and review time:
- Criteria for continuing, changing severity or de-escalating:
- Next IC decision review:

## G. Handoff and closure
- Outgoing IC / incoming IC / ACK / transfer time UTC:
- Running or held actions and ownership:
- Workstreams released and their standby contacts:
- Decision/action/evidence timeline readback:
- Ongoing risks and recovery monitoring owner:
- Communications status, postmortem owner and action items:
~~~

Các trường ở mẫu là **đầu vào cho con người và hệ thống quản lý incident**, không tự phê duyệt một hành động production. Quyền và cách áp dụng phải theo chính sách thực tế. Không dán raw credentials, PII, dumps hoặc signed URLs có quyền truy cập vào bản runbook chia sẻ rộng.

### 18.2. Checklist trước và trong khi huy động nhiều nhóm

- **Một IC:** Người có quyền điều phối hiện tại được công bố rõ, có backup và đường escalation?
- **Mục tiêu chung:** Mọi nhóm hiểu user impact và ưu tiên an toàn trước root cause?
- **Source of truth:** Incident ID, main channel, document và action board có thống nhất?
- **Vai trò:** Technical Lead, Scribe, Comms và Verification có owner, không dồn tất cả cho IC?
- **Workstreams:** Mỗi nhiệm vụ có câu hỏi, scope, đầu ra và thời điểm cập nhật?
- **Read-only:** Các việc điều tra an toàn có thể chạy song song, không cần IC duyệt từng bước?
- **Production changes:** Các proposal đã được thấy cùng nhau, xung đột/điều kiện tiền quyết đã kiểm tra?
- **Thẩm quyền:** Service, Data, Security, Change Approver có đúng người cho các quyết định rủi ro?
- **Closed-loop:** Chỉ thị quan trọng có scope, người nhận xác nhận, action state và verification?
- **Bằng chứng:** OBSERVATION/HYPOTHESIS/DECISION/ACTION/VERIFICATION được ghi riêng, có UTC và refs?
- **Dữ liệu nhạy cảm:** Raw logs/traces/credentials nằm trong kho phân quyền; vendor/Support chỉ nhận bản phù hợp?
- **Nhà cung cấp:** Có một liaison nội bộ theo dõi tình trạng và liên kết external ticket?
- **Truyền thông:** Comms phát bản đã duyệt theo scope, không có nhiều phiên bản mâu thuẫn?
- **Handoff:** Khi đổi IC hoặc workstream lead, có ACK và mốc chuyển trách nhiệm?
- **Recovery:** Có cả traffic, SLI, synthetic, business success, retry/backlog và data integrity?
- **De-escalation:** Major mode kết thúc khi điều kiện phù hợp, không chỉ theo đồng hồ hoặc alert cleared?
- **Hậu kiểm:** Unknowns, telemetry gaps, action items và owner đã bàn giao, không đổ lỗi cá nhân?

**Ghi nhớ:** Huy động nhiều nhóm là cách mở rộng năng lực nhận định và khôi phục; giữ **một đầu mối chỉ huy** là cách biến năng lực ấy thành hành động nhất quán. IC chốt ưu tiên, điều phối quyết định có tác động chéo và duy trì nguồn thông tin chuẩn; TL và các trưởng luồng dẫn kỹ thuật; service/data/security owners thực thi trong thẩm quyền của họ; Scribe, Communications và Verification bảo đảm hành động được ghi, thông tin được truyền đạt trung thực và phục hồi được chứng minh bằng tác động người dùng. Khi có bất đồng, hãy yêu cầu bằng chứng, lựa chọn và điều kiện an toàn thay vì tìm người “thắng”; khi incident kéo dài, bàn giao rõ; khi dịch vụ phục hồi, hạ cấp có căn cứ và đưa phần chưa biết vào postmortem không đổ lỗi. Đó là nền tảng để một tổ chức xử lý sự cố nghiêm trọng nhanh hơn mà không đánh đổi sự an toàn và khả năng học hỏi.



