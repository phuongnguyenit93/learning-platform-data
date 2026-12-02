# Phân biệt thông tin điều phối kỹ thuật với cập nhật cho quản lý

> **Chương:** Truyền thông nội bộ  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một dịch vụ thanh toán đang timeout. Trong kênh điều phối kỹ thuật, các kỹ sư trao đổi về p99, connection pool, retry budget, provider request IDs, circuit breaker và kết quả từng phép kiểm tra. Một quản lý cấp cao hỏi: “Khách hàng đang bị ảnh hưởng thế nào, chúng ta đang làm gì, cần tôi quyết định điều gì và khi nào có cập nhật tiếp theo?” Người trực chuyển nguyên đoạn log và thuật ngữ kỹ thuật vào bản tin quản lý. Người nhận không biết mức độ ảnh hưởng, rủi ro kinh doanh, quyết định cần đưa ra hoặc việc gì đang chặn phục hồi.

Trong incident, đội kỹ thuật và quản lý cần cùng một bức tranh sự thật, nhưng họ cần thông tin ở độ chi tiết và cách trình bày khác nhau:

- **Thông tin điều phối kỹ thuật** giúp những người đang ứng phó hiểu trạng thái hệ thống, giả thuyết, evidence, hành động, phụ thuộc, giới hạn và bước kiểm tra kế tiếp.
- **Cập nhật cho quản lý** giúp người có trách nhiệm quản trị hiểu tác động tới khách hàng/dịch vụ, xu hướng, rủi ro, phương án, quyết định cần hỗ trợ, nguồn lực và thời điểm cập nhật tiếp.

Đây là hai góc nhìn của cùng một incident, không phải hai phiên bản sự thật. Cập nhật cho quản lý cần rút gọn chi tiết nhưng vẫn giữ đúng trạng thái xác minh, uncertainty, phạm vi và thời điểm. Không được biến “đang điều tra” thành “đã xác định nguyên nhân”, hoặc biến ETA dự kiến thành lời hứa.

Trong DEVOPS_INCIDENT_MANAGEMENT, Incident Commander chịu trách nhiệm duy trì nhịp điều phối và bảo đảm các nhóm có thể hành động. Technical Lead và workstream leads cung cấp dữ liệu kỹ thuật; Communications Lead hoặc incident scribe giúp chuyển thông tin thành bản cập nhật phù hợp; quản lý hỗ trợ quyết định, ưu tiên, nguồn lực và xử lý phụ thuộc vượt quyền của đội ứng phó.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Giải thích mục đích và audience của thông tin điều phối kỹ thuật và cập nhật cho quản lý.
2. Chọn đúng mức chi tiết theo vai trò và quyết định cần hỗ trợ.
3. Tóm tắt technical facts thành customer/service impact, risk và response status.
4. Phân biệt confirmed facts, observations, hypotheses, unknowns và estimates.
5. Viết cập nhật quản lý ngắn gọn có trạng thái, tác động, hành động, rủi ro và next update.
6. Viết cập nhật kỹ thuật có evidence, scope, owner, action và checkpoint.
7. Duy trì một timeline/decision log chung, tránh hai kênh có hai sự thật.
8. Thiết lập cadence và trigger cập nhật theo thay đổi có ý nghĩa.
9. Nêu rõ quyết định cần quản lý hỗ trợ và deadline thực tế.
10. Tránh đưa raw logs, secrets, PII hoặc chi tiết nhạy cảm vào sai kênh.
11. Điều phối escalation, handoff và cập nhật khi scope/severity thay đổi.
12. Kiểm tra chất lượng truyền thông bằng tabletop và review sau incident.

## 1. Hai nhóm người đọc, hai nhu cầu khác nhau

Thông tin cần thiết phụ thuộc vào việc người nhận phải làm gì tiếp theo.

| Chiều | Điều phối kỹ thuật | Cập nhật cho quản lý |
| --- | --- | --- |
| Audience | IC, Technical Lead, on-call, workstream leads, operators, vendor engineers | Service Owner, engineering/business leaders, executives, risk owners |
| Mục tiêu | Điều tra, phối hợp, thực hiện và xác minh hành động | Hiểu tác động, đánh giá rủi ro, quyết định ưu tiên/nguồn lực |
| Câu hỏi chính | Điều gì đang xảy ra trong hệ thống và phép kiểm tra tiếp theo là gì? | Ai/điều gì bị ảnh hưởng, mức độ ra sao và cần quyết định gì? |
| Chi tiết | Metrics, traces, request IDs, component, hypotheses, commands/results | User journey, scope, severity, trend, mitigation, risk, decision |
| Ngôn ngữ | Chính xác theo component/protocol/telemetry | Ngôn ngữ dịch vụ, khách hàng, kinh doanh và rủi ro |
| Nhịp cập nhật | Theo checkpoint kỹ thuật và thay đổi evidence | Theo cadence quản trị và sự kiện làm thay đổi tác động/decision |
| Đầu ra | Action, owner, evidence, technical decision | Decision/approval, resource allocation, escalation, stakeholder alignment |

### 1.1. Điều phối kỹ thuật cần khả năng hành động

Một kỹ sư đọc cập nhật kỹ thuật phải biết:

- Thành phần và scope nào đang lỗi;
- Evidence nào đã xác minh, evidence nào chưa đủ;
- Giả thuyết nào đang được kiểm tra;
- Ai đang sở hữu từng workstream;
- Hành động nào đã chạy và kết quả ra sao;
- Có rủi ro hoặc dependency nào cần phối hợp;
- Checkpoint tiếp theo là lúc nào và ai chịu trách nhiệm.

### 1.2. Quản lý cần khả năng quyết định

Một quản lý đọc cập nhật phải biết:

- Dịch vụ hoặc hành trình nào bị ảnh hưởng;
- Khách hàng, khu vực, giao dịch hoặc nhóm người dùng nào bị tác động;
- Mức độ và xu hướng đang tăng, giảm hay ổn định;
- Đội ứng phó đang làm gì để giảm tác động;
- Rủi ro lớn nhất còn lại;
- Có quyết định, ưu tiên hoặc nguồn lực nào cần họ hỗ trợ;
- Khi nào có bản cập nhật tiếp theo.

### 1.3. Không phải mọi quản lý đều cần cùng một bản tin

Service Owner có thể cần chi tiết về SLO, dependency và recovery gates. Executive sponsor có thể cần impact, business exposure, customer communication và decision requests. Business continuity/risk owner có thể cần thời gian gián đoạn, phương án thay thế và nghĩa vụ thông báo. Phân nhóm audience thay vì gửi một bản tin quá dài cho tất cả.

## 2. Hai góc nhìn nhưng một nguồn sự thật

Không duy trì hai timeline độc lập. Incident cần một nguồn ghi nhận chuẩn cho facts, decisions, actions và timestamps; từ đó tạo các bản cập nhật phù hợp với audience.

~~~mermaid
flowchart TD
    A["Telemetry / customer reports / vendor evidence"] --> B["Incident record: facts, timeline, actions, decisions"]
    B --> C["Technical coordination view"]
    B --> D["Management update view"]
    C --> E["Workstream actions and verification"]
    D --> F["Management decisions / resources / escalation"]
    E --> B
    F --> B
    B --> G["Customer / stakeholder communications as approved"]
~~~

### 2.1. Nguồn chuẩn cần giữ

- Incident ID và severity hiện tại;
- Thời điểm bắt đầu/ghi nhận và time zone;
- Scope/affected cohorts;
- Confirmed facts và nguồn;
- Hypotheses/unknowns cùng owner;
- Actions, owners, results và checkpoint;
- Decisions, approvers, scope và stop conditions;
- Current mitigation/recovery stage;
- Customer/stakeholder update references.

### 2.2. Bản cập nhật là một phép chiếu

Cập nhật kỹ thuật chọn evidence và hành động cần thiết cho workstream. Cập nhật quản lý chọn impact, trend, risk và decision cần thiết. Hai bản tin có thể khác độ dài và thuật ngữ nhưng không được khác:

- Severity đã được xác nhận;
- Phạm vi ảnh hưởng;
- Thời điểm và trạng thái hiện tại;
- Việc đã hoàn thành/chưa hoàn thành;
- Rủi ro/unknown;
- Decision đã được phê duyệt.

### 2.3. Nếu phát hiện thông tin mâu thuẫn

Ghi nhận mâu thuẫn trong incident record, xác định nguồn và thời điểm của từng thông tin, chỉ định owner xác minh. Tạm thời diễn đạt phần chưa chắc chắn là unknown hoặc conflicting evidence. Không tự chọn phiên bản thuận tiện cho bản tin quản lý.

## 3. Chuyển từ chi tiết kỹ thuật sang tác động dịch vụ

Quản lý không cần đọc raw metrics để hiểu tác động. Người viết cần nối technical signal với hành trình hoặc khả năng phục vụ.

| Chi tiết kỹ thuật | Cách diễn giải cho quản lý |
| --- | --- |
| p99 authorization latency tăng | Một số khách hàng phải chờ lâu hơn khi thanh toán; tỷ lệ hoàn tất đúng hạn đang giảm |
| Provider trả 429 theo merchant account | Nhà cung cấp đang giới hạn một phần yêu cầu; khả năng xử lý giao dịch bị giảm trong phạm vi account bị ảnh hưởng |
| Connection pool wait tăng | Ứng dụng đang phải chờ kết nối tới dependency, làm tăng timeout |
| Queue oldest age tăng | Một số công việc nền đang chậm xử lý; thông báo/cập nhật có thể đến muộn |
| Database replication lag tăng | Dữ liệu ở bản sao đọc có thể chưa cập nhật kịp; đội dữ liệu đang giữ các thao tác phụ thuộc consistency |
| Circuit breaker mở | Hệ thống đang chủ động hạn chế gọi dependency để ngăn lỗi lan rộng |
| DLQ tăng | Một số message không thể xử lý tự động và cần được phân loại/đối soát |
| DNS SERVFAIL ở resolver cụ thể | Một số workload không phân giải được địa chỉ dịch vụ qua resolver đó |

### 3.1. Giữ số đo khi nó giúp quyết định

Không loại bỏ mọi số liệu. Tỷ lệ giao dịch hoàn tất, số khách hàng/tenant bị ảnh hưởng, số lượng operation UNKNOWN, thời gian gián đoạn hoặc backlog age có thể quan trọng với quản lý. Chỉ bỏ chi tiết không giúp người nhận hiểu impact hoặc quyết định.

### 3.2. Nói rõ mẫu số và phạm vi

“10% lỗi” là thiếu ngữ cảnh. Nêu 10% của logical operations nào, trong thời gian nào, ở region/account nào và sample có đủ lớn không. Không so sánh tỷ lệ attempt với tỷ lệ business operation.

### 3.3. Không dùng technical proxy thay customer outcome

CPU trở lại bình thường không đồng nghĩa khách hàng đã thanh toán được. API 200 không đồng nghĩa mọi giao dịch cũ đã được đối soát. Quản lý cần biết user journey và business outcome, bên cạnh trạng thái kỹ thuật.

## 4. Nội dung của cập nhật điều phối kỹ thuật

Một bản cập nhật kỹ thuật nên hỗ trợ người đọc tiếp tục công việc mà không phải hỏi lại những dữ kiện cơ bản.

### 4.1. Cấu trúc gợi ý

1. Incident ID, thời điểm cập nhật và severity;
2. Component, environment, region, tenant/account và operation;
3. Current symptoms và measured impact;
4. Confirmed facts cùng nguồn/time window;
5. Hypotheses, confidence và evidence còn thiếu;
6. Workstreams, owner và action status;
7. Thay đổi đã thực hiện và kết quả;
8. Dependency/blocker/escalation;
9. Stop conditions và safety constraints;
10. Next checkpoint và expected output.

### 4.2. Viết evidence có thể kiểm tra

Thay vì “provider chậm”, hãy ghi:

- Endpoint/method và account alias;
- Time window/timezone;
- Request count/sample;
- Latency/error distribution;
- Provider reference hoặc correlation ID đã redaction;
- Nguồn telemetry và thời điểm ingest;
- Phần nào chưa được quan sát.

### 4.3. Tách facts khỏi hypotheses

Ví dụ:

- **Confirmed:** timeout tăng ở payment adapter trong region A từ 02:10 UTC.
- **Observed:** 429 tăng trên merchant alias M1.
- **Hypothesis:** quota account có thể bị giới hạn sau provider recovery.
- **Unknown:** provider processing region và quota reset time chưa được xác nhận.
- **Next test:** Vendor Liaison yêu cầu provider xác minh quota cho M1 trước 02:40 UTC.

Không viết “PSP gây ra incident” khi evidence chỉ mới cho thấy PSP trả 429 ở một phạm vi.

## 5. Nội dung của cập nhật cho quản lý

Một bản tin quản lý thường cần trả lời sáu câu hỏi:

1. **Status:** incident đang ở trạng thái nào?
2. **Impact:** dịch vụ/khách hàng nào bị ảnh hưởng?
3. **Trend:** tình hình đang tốt lên, xấu đi hay chưa đổi?
4. **Response:** đội đang làm gì và đã đạt kết quả nào?
5. **Risk/decision:** rủi ro nào còn lại, cần quản lý quyết định hoặc hỗ trợ gì?
6. **Next update:** khi nào có thông tin tiếp theo?

### 5.1. Cấu trúc gợi ý

- Incident ID, severity và as-of timestamp;
- Một câu tóm tắt;
- Affected service/journey và phạm vi;
- Business/customer impact đã đo;
- Current response/mitigation;
- Key risks/unknowns;
- Decision/resource request nếu có;
- ETA hoặc next checkpoint với mức độ tin cậy;
- Next update time và owner.

### 5.2. Bắt đầu bằng kết luận quan trọng

Ví dụ:

“Thanh toán thẻ đang bị suy giảm ở một phần merchant tại region A. Đội đã giới hạn retry để ngăn lỗi lan rộng; giao dịch mới có thể chậm hoặc cần thử lại theo hướng dẫn hỗ trợ. Một số giao dịch phát sinh trong cửa sổ gián đoạn vẫn đang được đối soát. Chưa có ETA phục hồi đầy đủ được xác nhận.”

Sau câu tóm tắt mới thêm các chi tiết hỗ trợ. Không mở đầu bằng stack trace, tên pod hoặc đoạn hội thoại giữa kỹ sư.

### 5.3. Nêu rõ điều quản lý cần làm

Nếu không cần quyết định, ghi “Chưa cần quyết định từ quản lý tại thời điểm này”. Nếu cần:

- Quyết định gì;
- Vì sao cần ngay;
- Options và trade-off;
- Khuyến nghị của Incident Commander/Service Owner;
- Người có thẩm quyền phê duyệt;
- Thời hạn quyết định và hậu quả nếu chậm.

Không gửi một yêu cầu mơ hồ như “cần leadership support”.

## 6. Thông tin điều phối kỹ thuật không phải nơi tranh luận không cấu trúc

Kênh kỹ thuật cần giữ được tín hiệu trong lượng trao đổi lớn.

### 6.1. Dùng format cho workstream update

Mỗi workstream nên cập nhật:

- Owner;
- Hypothesis/question;
- Scope;
- Evidence checked;
- Result: confirmed, ruled out within scope, inconclusive;
- Action/decision needed;
- Next checkpoint.

### 6.2. Đưa quyết định ra decision log

Không để quyết định chỉ nằm trong chat. Ghi người phê duyệt, scope, lý do, evidence, thời hạn và rollback/stop conditions.

### 6.3. Tách discussion khỏi status

Thread/chat có thể dùng để tranh luận kỹ thuật. Incident record giữ status đã tổng hợp. Khi có kết luận mới, cập nhật record và nêu nguồn, tránh để người đọc phải tìm qua hàng trăm tin nhắn.

## 7. Mức chi tiết và ngôn ngữ

### 7.1. Dùng thuật ngữ theo audience

Trong kênh kỹ thuật, các thuật ngữ như p99, connection pool, circuit breaker, retry budget, replication lag có thể chính xác và cần thiết. Trong bản tin quản lý, giải thích tác động trước; giữ thuật ngữ khi nó giúp quyết định.

Ví dụ:

- Kỹ thuật: “Half-open probe của 3/20 instances thành công; 429 vẫn tăng ở merchant M1.”
- Quản lý: “Thử nghiệm phục hồi ban đầu cho thấy một phần kết nối hoạt động, nhưng nhà cung cấp vẫn giới hạn yêu cầu ở một merchant. Chúng tôi đang giữ traffic ở mức an toàn.”

### 7.2. Tránh acronym không giải thích

Nếu phải dùng SLO, RTO, RPO, DLQ, PSP hoặc RUM trong bản tin cho nhóm không chuyên, giải thích ngắn lần đầu hoặc dùng cách diễn đạt theo dịch vụ.

### 7.3. Không làm nhẹ tác động bằng từ ngữ mơ hồ

“Một số vấn đề nhỏ” không có ý nghĩa nếu khách hàng không thanh toán được. Dùng phạm vi đã đo, mức severity và tác động cụ thể. Nếu chưa đo được, nói rõ đang xác minh.

## 8. Mức độ chắc chắn, ETA và dự báo

### 8.1. Phân biệt trạng thái thông tin

| Nhãn | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Confirmed | Đã có bằng chứng đủ và scope rõ | Có thể nêu như sự kiện |
| Observed | Đã thấy trong nguồn cụ thể | Ghi source/time window |
| Hypothesis | Giả thuyết đang kiểm tra | Nêu confidence và owner |
| Unknown | Chưa đủ dữ liệu | Ghi câu hỏi và next test |
| Estimate | Ước tính dựa trên dữ liệu/mô hình | Nêu giả định và độ tin cậy |
| Commitment | Cam kết được người có thẩm quyền chấp nhận | Ghi owner và điều kiện |

### 8.2. Không bịa ETA

Nếu chưa có cơ sở, viết “Chưa có ETA đáng tin cậy; cập nhật tiếp theo lúc 03:00 UTC.” Đây là thông tin hữu ích hơn một thời gian khôi phục phỏng đoán.

### 8.3. Nếu đưa ra estimate

Nêu:

- Estimate là cho mitigation hay full recovery;
- Căn cứ (vendor estimate, remaining tasks, historical duration);
- Giả định và phụ thuộc;
- Confidence/uncertainty;
- Thời điểm review lại.

### 8.4. Phân biệt restored với backlog resolved

Dịch vụ nhận request mới được không có nghĩa mọi operation cũ đã hoàn tất. Cập nhật quản lý cần nêu riêng service availability, business completion, pending/UNKNOWN và backlog.

## 9. Cadence cập nhật và event-driven updates

Cadence cần đủ đều để người nhận tin tưởng, nhưng không tạo quá nhiều thông điệp không có thay đổi.

### 9.1. Cadence theo severity/policy

Tổ chức có thể quy định tần suất khác nhau theo severity. Playbook nên tham chiếu policy chính thức. Không tự áp một lịch cố định cho mọi incident.

### 9.2. Cập nhật ngay khi có thay đổi quan trọng

Không chờ đến lần update định kỳ nếu:

- Severity tăng/giảm;
- Scope mở rộng hoặc thu hẹp đáng kể;
- Có data/security risk;
- Mitigation được bật/tắt;
- Có quyết định cần quản lý phê duyệt;
- ETA thay đổi đáng kể;
- Dịch vụ được phục hồi hoặc lỗi tái diễn;
- Có nghĩa vụ notification theo policy/contract.

### 9.3. Nếu không có thay đổi

Vẫn gửi update theo cadence đã cam kết, nhưng nói rõ:

“Chưa có thay đổi về scope hoặc trạng thái kể từ bản cập nhật 02:30 UTC. Workstream network đang chờ kết quả từ vendor; đội giữ mitigation hiện tại. Cập nhật tiếp theo lúc 03:00 UTC.”

### 9.4. Luôn ghi as-of time

Mỗi bản tin có timestamp và timezone. “Hiện tại” sẽ mất nghĩa khi tin được đọc lại hoặc chuyển tiếp.

## 10. Ai soạn, ai duyệt và ai phát hành?

| Vai trò | Trách nhiệm |
| --- | --- |
| Technical/workstream leads | Cung cấp facts, scope, evidence, blockers và next actions |
| Scribe | Duy trì timeline, decision/action records và as-of time |
| Incident Commander | Xác nhận incident status, severity, priorities và decision |
| Service/Business Owner | Xác nhận customer/business impact và trade-offs |
| Communications Lead | Chuyển thông tin thành thông điệp phù hợp audience |
| Management approver | Quyết định resource, priority hoặc business trade-off thuộc thẩm quyền |

### 10.1. Tránh nhiều người phát hành status độc lập

Chỉ định một owner cho mỗi audience/channel. Các nhóm gửi facts tới owner; không tự phát hành nhiều bản cập nhật quản lý với severity hoặc ETA khác nhau.

### 10.2. Không để IC trở thành nút thắt

IC không cần tự viết từng câu. Technical Lead xác minh kỹ thuật; Service Owner xác nhận impact; Communications Lead soạn bản tin; IC duyệt status/decision theo policy. Với incident nhỏ, một người có thể giữ nhiều vai trò nhưng trách nhiệm phải rõ.

## 11. Escalation và decision request

### 11.1. Khi nào cần escalation lên quản lý?

- Cần ưu tiên nguồn lực giữa nhiều service;
- Cần chấp nhận business trade-off hoặc degraded mode kéo dài;
- Cần phê duyệt customer remedy/operational policy;
- Cần liên hệ executive/vendor account escalation;
- Có nghĩa vụ pháp lý, privacy hoặc regulatory cần owner chuyên trách;
- Incident kéo dài vượt ngưỡng quản trị;
- Cần quyết định đóng/mở một chức năng có tác động lớn.

### 11.2. Decision request cần cụ thể

~~~text
DECISION REQUEST
Decision needed:
Why now:
Customer/service impact:
Options:
  A:
  B:
Recommendation:
Evidence and assumptions:
Risk of delay:
Approver:
Decision deadline:
Next checkpoint:
~~~

### 11.3. Nếu chưa có người quyết định

Ghi rõ decision owner đang được xác định, ai đang giữ safe state, và escalation route. Không để một thay đổi vượt quyền chỉ vì quản lý chưa phản hồi.

## 12. Bảo mật và phân loại thông tin

Không phải mọi chi tiết kỹ thuật đều phù hợp để chia sẻ rộng.

### 12.1. Thông tin cần hạn chế

- Secrets, tokens, private keys, credentials;
- PII, payment data, account identifiers nhạy cảm;
- Raw request/response payload;
- Security findings, exploit details, forensic artifacts;
- Vendor confidential information;
- Contract terms hoặc legal advice;
- Internal access paths có thể bị lạm dụng.

### 12.2. Dùng bản tóm tắt đã redaction

Trong bản tin quản lý, ưu tiên service/region/cohort aliases, aggregate metrics và evidence references có quyền truy cập. Không đính kèm raw logs nếu không cần thiết.

### 12.3. Security/privacy incident

Nếu có nghi ngờ data exposure hoặc credential compromise, tuân theo security/privacy communication policy. Giới hạn audience, giữ evidence và để owner chuyên trách đánh giá notification obligations. Không tự kết luận “không có data breach” chỉ từ việc chưa thấy bằng chứng.

## 13. Mẫu cập nhật điều phối kỹ thuật

~~~text
TECHNICAL INCIDENT UPDATE
Incident ID: <INC-ID>
As of: <timestamp + timezone>
Severity: <internal severity>
IC: <role>
Technical Lead: <role>

SCOPE:
- Service/component:
- Environment/region/tenant:
- Operation/endpoint:
- Affected cohort:

CURRENT SIGNALS:
- <metric, value, baseline, window, source freshness>

CONFIRMED FACTS:
- <fact, source, time window, evidence reference>

HYPOTHESES / UNKNOWNS:
- <hypothesis/question, confidence, owner, next test>

WORKSTREAMS:
- <owner, action, status, result>

CHANGES / DECISIONS:
- <what changed, approver, scope, verification, rollback>

BLOCKERS / DEPENDENCIES:
- <blocker, owner, escalation route>

NEXT CHECKPOINT:
- <time + timezone, owner, expected output>
~~~

### 13.1. Khi nào dùng?

Dùng trong incident bridge, kênh kỹ thuật hoặc incident record. Chỉ chia sẻ raw evidence ở nơi có quyền truy cập phù hợp; bản cập nhật nên trỏ tới evidence references thay vì dán payload lớn.

## 14. Mẫu cập nhật cho quản lý

~~~text
MANAGEMENT INCIDENT UPDATE
Incident: <INC-ID>
As of: <timestamp + timezone>
Severity: <internal severity>
Overall status: <Investigating / Mitigating / Monitoring / Recovered>

SUMMARY:
<One or two sentences: what service is affected and current response>

CUSTOMER / BUSINESS IMPACT:
- Affected journey/service:
- Confirmed scope:
- Measured impact and time window:
- Pending / UNKNOWN / backlog:

RESPONSE:
- Mitigation in place:
- Work underway:
- Result since last update:

KEY RISKS / UNKNOWNS:
- <risk, consequence, owner, next verification>

DECISION / SUPPORT NEEDED:
- <decision or "None at this time">
- Approver and deadline:
- Recommendation and risk of delay:

RECOVERY / ETA:
- <confirmed state or estimate with confidence and assumptions>

NEXT UPDATE:
- <timestamp + timezone, owner, channel>
~~~

### 14.1. Bản tin ngắn khi chưa cần quyết định

~~~text
<INC-ID> | <timestamp UTC> | <severity>

<Service/journey> đang bị ảnh hưởng tại <confirmed scope>.
Đội ứng phó đã <mitigation/action> và đang <next work>.
Tác động hiện tại: <measured impact and window>.
Rủi ro/unknown còn lại: <short statement>.
Chưa cần quyết định từ quản lý tại thời điểm này.
Cập nhật tiếp theo: <time UTC>.
~~~

## 15. Ví dụ chuyển đổi cùng một sự kiện sang hai audience

### 15.1. Facts chung

- Payment authorization latency p99 tăng ở region A;
- Merchant alias M1 có tỷ lệ 429 tăng;
- Retry rate đã được giới hạn;
- Provider chưa xác nhận quota reset time;
- Một số operation cũ còn UNKNOWN;
- Dashboard business completion chưa đủ sample để xác nhận recovery.

### 15.2. Bản điều phối kỹ thuật

~~~text
02:35 UTC — Payment workstream
Scope: production authorization, region A, merchant alias M1.
Observed: p99 latency tăng; 429 rate tăng trong 10-minute window.
Change: retry budget giảm theo decision DEC-04 lúc 02:28 UTC.
Result: retry amplification giảm; 429 vẫn còn.
Unknown: provider quota reset time và trạng thái một số operation UNKNOWN.
Actions:
- Vendor Liaison yêu cầu quota/status confirmation, checkpoint 02:45 UTC.
- Data Owner tra cứu UNKNOWN bằng provider references.
- SRE theo dõi timely completion với sample tối thiểu.
Stop: không tăng traffic hoặc replay UNKNOWN trước khi gates đạt.
~~~

### 15.3. Bản cập nhật quản lý

~~~text
02:35 UTC — Payment incident, đang Mitigating

Thanh toán thẻ vẫn bị chậm hoặc từ chối ở một phần merchant tại
region A. Đội đã giới hạn tự động gửi lại yêu cầu để giảm áp lực
lên nhà cung cấp. Tình trạng lỗi mới đã giảm ở một chỉ số kỹ thuật,
nhưng chưa đủ dữ liệu để xác nhận tỷ lệ thanh toán hoàn tất đã phục hồi.

Một số giao dịch phát sinh trong thời gian gián đoạn vẫn đang được
đối soát; đội đang kiểm tra trạng thái trước khi cho phép gửi lại.
Nhà cung cấp chưa xác nhận thời điểm quota trở lại bình thường.

Hiện chưa cần quyết định bổ sung từ quản lý. Cập nhật tiếp theo
dự kiến lúc 02:50 UTC.
~~~

Hai bản tin dùng cùng facts và timestamp. Bản kỹ thuật nêu metric, change ID, owner và stop condition; bản quản lý diễn giải tác động, mitigation, uncertainty và next update.

## 16. Ví dụ cập nhật khi cần quyết định quản lý

### 16.1. Tình huống

Mitigation hiện tại giữ payment authorization ở degraded mode. Để phục hồi nhanh hơn, đội cần thêm một nhóm Payments Engineers và sự hỗ trợ của Vendor Account Manager. Quyết định này liên quan ưu tiên nguồn lực giữa hai dự án production.

### 16.2. Bản tin quản lý

~~~text
DECISION REQUIRED — <INC-ID>
As of: 04:10 UTC

Impact:
Payment authorization vẫn bị suy giảm tại <confirmed scope>.
Mitigation đang hạn chế lỗi lan rộng nhưng làm giảm công suất xử lý.

Request:
Ưu tiên 2 Payments Engineers trong 2 giờ tới và yêu cầu
Vendor Account Manager tham gia escalation với provider.

Options:
A. Giữ nguồn lực hiện tại: rủi ro kéo dài degraded mode.
B. Chuyển 2 engineers từ workstream không critical: tăng khả năng
  hoàn tất reconciliation và xác minh recovery gates.

Recommendation:
Chọn B; Service Owner đánh giá workstream bị hoãn có thể chấp nhận.

Decision owner:
<authorized engineering leader>
Needed by:
04:25 UTC

Next update:
04:40 UTC hoặc sớm hơn nếu impact thay đổi đáng kể.
~~~

### 16.3. Điều gì làm request có thể quyết định?

- Nêu rõ quyết định;
- Có options và hậu quả;
- Có recommendation và căn cứ;
- Chỉ định đúng approver;
- Có deadline và lý do;
- Ghi việc gì xảy ra nếu chưa có quyết định.

## 17. Cách trình bày trend và metric cho quản lý

### 17.1. Ưu tiên metric phản ánh outcome

Ví dụ:

- Tỷ lệ logical operations hoàn tất đúng hạn;
- Số user/tenant/region bị ảnh hưởng;
- Số operation UNKNOWN/duplicate;
- Thời gian chờ lâu nhất;
- Backlog count và oldest age;
- Thời gian degraded mode;
- Số customer support contacts nếu có dữ liệu đáng tin cậy.

### 17.2. Giữ metric kỹ thuật làm bằng chứng hỗ trợ

Latency, error rate, CPU, pool saturation, queue throughput và provider quota giúp giải thích nguyên nhân hoặc khả năng phục hồi. Đưa chúng vào phần chi tiết hoặc link dashboard khi người nhận cần.

### 17.3. So sánh đúng baseline

Nêu time window, cohort và baseline tương đương. Nếu traffic thấp vì load shedding, error rate có thể giảm nhưng customer demand vẫn chưa được phục vụ. Đừng dùng số liệu đã bị ảnh hưởng bởi mitigation như thể nhu cầu bình thường.

### 17.4. Không dùng màu sắc thay nội dung

Green/Amber/Red có thể hỗ trợ đọc nhanh, nhưng cần ghi định nghĩa và trạng thái bằng chữ. Màu xanh không thay cho bằng chứng phục hồi; màu đỏ không nói rõ khách hàng nào bị ảnh hưởng.

## 18. Cadence theo giai đoạn incident

| Giai đoạn | Điều phối kỹ thuật | Cập nhật quản lý |
| --- | --- | --- |
| Detection/triage | Thu thập signals, xác minh scope, mở workstreams | Báo incident được khai báo nếu impact/threshold yêu cầu |
| Active mitigation | Update theo kết quả test/action và checkpoint | Nêu impact, mitigation, risk và quyết định cần hỗ trợ |
| Prolonged incident | Workstream status, blockers, hypotheses, shift handoff | Nêu xu hướng, business exposure, resource needs và next update |
| Recovery | Recovery gates, ramp stage, backlog/data checks | Nêu dịch vụ nào đã phục hồi, phần nào còn pending |
| Monitoring | Theo dõi regressions và guardrails | Nêu trạng thái monitoring và điều kiện close |
| Closeout | Evidence, actions, handoff, postmortem | Nêu customer outcome, residual risk và follow-up |

### 18.1. Đừng để cadence làm loãng tín hiệu

Nếu không có thay đổi, dùng bản cập nhật ngắn nêu rõ trạng thái giữ nguyên, blocker và checkpoint. Nếu có sự kiện quan trọng, phát hành update sớm hơn cadence.

### 18.2. Mỗi cadence cần owner

Ghi ai tổng hợp, ai duyệt, ai phát hành và kênh nào được dùng. Khi đổi ca, handoff cả lịch cập nhật để không bỏ lỡ mốc đã cam kết.

## 19. Truyền thông khi severity hoặc scope thay đổi

### 19.1. Severity tăng

Nêu:

- Điều kiện/evidence làm severity tăng;
- Scope mới;
- Vai trò/nguồn lực đã được gọi;
- Mitigation/decision thay đổi;
- Tác động quản lý cần biết.

### 19.2. Scope thu hẹp

Không nói “đã ổn” nếu chỉ một cohort hồi phục. Nêu cohort nào đã phục hồi, cohort nào còn lỗi và dữ liệu nào đang được xác minh.

### 19.3. Incident tái diễn

Nêu thời điểm regression, signal, scope và trạng thái so với lần update trước. Không dùng lại ETA cũ nếu điều kiện đã thay đổi.

## 20. Handoff giữa các ca trực

Handoff phải giúp ca sau tiếp tục điều phối mà không dựng lại timeline.

### 20.1. Handoff kỹ thuật

- Current service/component state;
- Scope, metrics, sources và freshness;
- Facts, hypotheses, unknowns;
- Workstream owners/actions/results;
- Change/decision IDs và rollback;
- Stop conditions;
- Next tests/checkpoints;
- Evidence references và access constraints.

### 20.2. Handoff cho quản lý

- Current severity/status;
- Customer/business impact và trend;
- Mitigation đang có;
- Residual risks/unknowns;
- Decisions đã được duyệt/chưa được duyệt;
- Resource/vendor escalation;
- Customer/stakeholder message đã phát hành;
- Next update time và owner.

### 20.3. Cùng một timestamp và trạng thái

Handoff kỹ thuật và bản tin quản lý cần dùng cùng incident record và as-of time. Nếu status thay đổi trong lúc viết, cập nhật lại hoặc ghi rõ bản tin phản ánh trạng thái tại thời điểm nào.

## 21. Những lỗi truyền thông thường gặp

| Lỗi | Tác động | Cách cải thiện |
| --- | --- | --- |
| Gửi nguyên log/stack trace cho quản lý | Người nhận không thấy impact/decision | Tóm tắt outcome, link evidence |
| Chỉ nói “đang xử lý” | Không biết tiến độ hay rủi ro | Nêu action, result, blocker, next checkpoint |
| Đưa ETA không có căn cứ | Mất niềm tin, quyết định sai | Nêu estimate/assumptions hoặc chưa có ETA |
| Dùng severity không nhất quán | Stakeholder hiểu sai mức độ | Dùng taxonomy chung và as-of time |
| Bản kỹ thuật và quản lý khác facts | Mất nguồn sự thật | Dùng canonical incident record |
| Chỉ báo vendor status | Bỏ sót account/local failure | Kết hợp internal user/business metrics |
| Gọi hệ thống recovered quá sớm | Backlog/UNKNOWN còn tồn | Tách service recovery và business recovery |
| Không nêu decision owner | Quyết định bị treo | Nêu approver, deadline, risk of delay |
| Cập nhật quá dày nhưng không có delta | Người nhận bỏ qua thông tin | Nêu change since last update |
| Dùng từ mơ hồ để giảm nhẹ | Che giấu customer impact | Nêu scope và số đo đã xác minh |
| Chia sẻ raw data nhạy cảm | Rủi ro security/privacy | Redact và dùng evidence references |

## 22. Quy trình tạo một bản cập nhật quản lý từ dữ liệu kỹ thuật

1. Lấy trạng thái mới nhất từ incident record, không lấy từ một đoạn chat cũ.
2. Xác nhận as-of timestamp và severity.
3. Chọn user/business impact đã đo; nêu scope và time window.
4. Chọn mitigation/actions có kết quả từ lần update trước.
5. Xác định residual risks, unknowns và điều gì đang chặn.
6. Xác định có decision/resource request nào cần quản lý.
7. Nếu có estimate, kiểm tra assumptions và confidence.
8. Viết summary trước, technical details sau hoặc đưa qua link.
9. Communications Lead/IC kiểm tra consistency, confidentiality và audience.
10. Phát hành đúng channel; ghi lại reference và next update owner.

## 23. Quản lý phiên bản và chất lượng thông tin

### 23.1. Status có thời điểm

Mỗi update cần:

- Incident ID;
- As-of time;
- Author/owner;
- Audience/channel;
- Version hoặc sequence nếu cần;
- Source incident record;
- Next update.

### 23.2. Sửa sai phải có dấu vết

Nếu bản tin trước có thông tin sai, phát hành correction nêu rõ phần được sửa và lý do. Không âm thầm chỉnh một bản đã gửi khiến người nhận không biết nội dung thay đổi.

### 23.3. Không sao chép thông tin cũ mà không xác minh

Khi dùng template, xóa dữ liệu cũ, kiểm tra severity, scope, timestamp, ETA, owner và next update. Một template cũ có thể giữ nguyên merchant/region/decision của incident trước.

## 24. Diễn tập phân biệt hai loại cập nhật

### 24.1. Mục tiêu

Tabletop kiểm tra người học có thể:

1. Viết technical update có scope, evidence, hypothesis, owner và checkpoint;
2. Chuyển technical facts thành customer/business impact;
3. Phân biệt facts với estimates/unknowns;
4. Nêu decision request có approver và deadline;
5. Giữ consistency giữa hai bản tin;
6. Cập nhật đúng cadence và event trigger;
7. Bảo vệ dữ liệu nhạy cảm;
8. Handoff không mất context.

### 24.2. Kịch bản tabletop 40 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Payment p99 tăng và 429 xuất hiện ở merchant M1 | Technical update nêu metric/scope/source |
| 00:05 | Quản lý hỏi tác động khách hàng | Management update dùng user outcome, không dán log |
| 00:10 | Provider chưa có ETA | Nêu chưa có ETA, đặt next checkpoint |
| 00:15 | Retry cap giảm lỗi nhưng throughput vẫn thấp | Phân biệt technical improvement với business recovery |
| 00:20 | Có 40 operation UNKNOWN | Nêu data risk và owner reconciliation |
| 00:25 | Cần điều chuyển hai kỹ sư | Decision request có options, approver và deadline |
| 00:30 | Scope lan sang region B | Cập nhật ngay, không chờ cadence |
| 00:35 | Ca trực đổi người | Handoff hai góc nhìn cùng incident record |

Các con số chỉ dùng cho huấn luyện. Thực tế phải lấy metric và policy của dịch vụ.

### 24.3. Tiêu chí PASS

- Technical update đủ evidence và next action;
- Management update có impact, response, risk và decision;
- Facts/unknowns/estimates được tách;
- Không có ETA giả;
- Hai bản tin nhất quán về severity/scope/status;
- Có timestamp/timezone và next update;
- Không lộ secrets/PII/raw payload;
- Handoff có owner và checkpoint.

## 25. Checklist nghiệm thu truyền thông nội bộ

- [ ] Audience của từng kênh được xác định.
- [ ] Technical update hỗ trợ điều tra và hành động.
- [ ] Management update hỗ trợ hiểu impact, risk và ra quyết định.
- [ ] Hai bản tin lấy từ một incident record/timeline chuẩn.
- [ ] Severity, scope, status và as-of time nhất quán.
- [ ] Facts, observations, hypotheses, unknowns, estimates và commitments được phân biệt.
- [ ] Technical metrics được diễn giải thành user/business outcome khi cập nhật quản lý.
- [ ] Có time window, cohort, denominator và source cho metric quan trọng.
- [ ] Không dùng technical proxy thay customer outcome.
- [ ] Bản tin quản lý có response, residual risk, decision request và next update.
- [ ] Decision request có options, recommendation, approver, deadline và risk of delay.
- [ ] ETA có căn cứ, assumptions và confidence; nếu chưa có thì nói rõ.
- [ ] Service recovery và business/backlog recovery được phân biệt.
- [ ] Cadence và event-driven update triggers được xác định.
- [ ] Có owner soạn/duyệt/phát hành theo audience.
- [ ] Escalation và handoff giữ được context.
- [ ] Secrets, PII, payment data, forensic details và vendor-confidential data được bảo vệ.
- [ ] Corrections và version history có dấu vết.
- [ ] Tabletop kiểm tra khả năng chuyển đổi giữa hai góc nhìn.
- [ ] Findings có owner, deadline, evidence và retest.

**Ghi nhớ:** Thông tin điều phối kỹ thuật giúp đội ứng phó hiểu hệ thống, evidence, giả thuyết, hành động và checkpoint. Cập nhật cho quản lý giúp người có trách nhiệm hiểu tác động tới khách hàng/dịch vụ, xu hướng, rủi ro, nguồn lực và quyết định cần hỗ trợ. Cả hai phải lấy từ một nguồn sự thật, giữ cùng severity/scope/time và phân biệt facts với unknowns/estimates. Chuyển chi tiết kỹ thuật thành outcome dễ hiểu, nhưng không làm mất độ chính xác. Không bịa ETA, không che giấu tác động và không gửi dữ liệu nhạy cảm sai kênh.
