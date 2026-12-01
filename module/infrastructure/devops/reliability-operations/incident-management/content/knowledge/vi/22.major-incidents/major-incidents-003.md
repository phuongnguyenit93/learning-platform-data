# Thiết lập các nhóm công việc và đầu mối báo cáo

Sự cố checkout lan từ ứng dụng sang cổng thanh toán, mạng và cơ sở dữ liệu. Chỉ một nhóm SRE không thể giải quyết hết: nhóm ứng dụng cần kiểm tra rollout, nhóm hạ tầng cần xem tuyến mạng, nhóm dữ liệu phải đánh giá giao dịch đang xử lý, còn bộ phận chăm sóc khách hàng cần thông tin để hỗ trợ người dùng. Incident Commander (IC) đã huy động đủ người, nhưng sau mười phút xuất hiện vấn đề khác: sáu luồng chat cùng có câu “đang kiểm tra”, hai nhóm đều tưởng nhóm kia chịu trách nhiệm xác nhận tính nhất quán dữ liệu, và IC không biết thay đổi nào có thể được triển khai an toàn.

Việc gọi nhiều người **không đồng nghĩa đã tổ chức được công việc**. Một đội ứng phó hiệu quả cần các **nhóm công việc (workstreams)** có ranh giới rõ, đầu mối chịu trách nhiệm, mục tiêu kiểm chứng được, nguồn thông tin chuẩn và đường báo cáo nhất quán. Thông tin quan trọng phải đi từ người thực hiện đến đầu mối luồng, đến Technical Lead/Incident Commander và người ghi nhận; yêu cầu quyết định phải quay ngược về đúng owner mà không bị mất giữa nhiều phòng.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun hướng tới năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này đi sâu vào câu hỏi **thiết lập nhóm nào, giao việc ra sao, ai báo cho ai, báo điều gì, vào lúc nào và cách xử lý khi kết quả hai nhóm mâu thuẫn**.

> **Nguyên tắc:** Mỗi nhóm công việc có **một đầu mối chịu trách nhiệm báo cáo**, nhưng có thể có nhiều chuyên gia làm việc song song. **Một người điều phối incident** giữ bức tranh tác động và ưu tiên chung; các đầu mối báo cáo làm rõ kết quả, rủi ro, đề xuất cần quyết định và công việc tiếp theo. Tránh cả hai cực đoan: mọi người tự quyết không liên lạc, hoặc mọi truy vấn nhỏ đều phải xin phép IC.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân rã mục tiêu khôi phục thành các workstreams **không bỏ sót, không giao trùng trách nhiệm đầu ra**.
2. Phân biệt team tham gia, workstream, Workstream Lead, Action Owner, Reviewer, Liaison, Technical Lead, Incident Commander và Communications Lead.
3. Viết *workstream charter* đủ ngắn để dùng trong major incident nhưng có objective, phạm vi, quyền, dependency, đầu ra, người nhận báo cáo và mốc cập nhật.
4. Thiết kế đường báo cáo kỹ thuật và nghiệp vụ sao cho thông tin được tổng hợp một lần, khẩn cấp được escalation ngay, không làm IC thành nút cổ chai.
5. Sử dụng *reporting cadence* theo severity/rủi ro; phân biệt cập nhật định kỳ với tín hiệu buộc báo ngay.
6. Chuẩn hóa báo cáo với quan sát, bằng chứng, giả thuyết, kết quả, blocker, hành động đang chạy, đề xuất và quyết định cần chốt.
7. Dùng bảng assignment, dependency và action/evidence board để phối hợp các nhóm và kiểm tra trạng thái thực.
8. Xử lý tình huống đổi người trực, nhóm mới tham gia, nhà cung cấp ngoài, security/privacy track và nhiệm vụ nhiều chủ sở hữu.
9. Điều phối việc kết thúc workstream sau khôi phục mà không làm mất unknowns, retention-sensitive evidence hay action items hậu kiểm.
10. Thực hành trên một sự cố checkout giả định, tạo mẫu runbook và checklist áp dụng cho diễn tập Incident Command.

## 2. Từ mục tiêu ứng phó đến các nhóm công việc

Điểm xuất phát không phải “đang có bao nhiêu team trong danh bạ”, mà là **người dùng bị ảnh hưởng thế nào và phải chứng minh điều gì để khôi phục an toàn**.

Ví dụ, checkout tăng HTTP 503 và thanh toán thất bại. IC xác định mục tiêu:

> “Giảm lỗi thanh toán tại prod/sg mà không gây ghi giao dịch trùng; xác minh đường checkout end-to-end và đối soát backlog trong phạm vi sự cố.”

Từ mục tiêu này mới phân rã câu hỏi:

- **Tác động:** Request và giao dịch nào thất bại, vùng/cohort nào, tín hiệu còn đang diễn biến không?
- **Ứng dụng/rollout:** Phiên bản nào thực tế phục vụ request, feature flag có hiệu lực không?
- **Hạ tầng/dependency:** Latency của provider, routing, kết nối, capacity và database có vấn đề gì?
- **Dữ liệu nghiệp vụ:** Retry/idempotency/settlement có tạo trạng thái sai không?
- **Giảm thiểu:** Những phương án nào an toàn, có thể đảo ngược, cần thay đổi thứ tự ra sao?
- **Xác nhận khôi phục:** SLI, synthetic, transaction outcomes, traffic volume và backlog đủ điều kiện chưa?
- **Thông tin và bằng chứng:** Ai ghi mốc UTC, quyết định, owner và giới hạn chưa biết?
- **Truyền thông:** Ai phát thông tin cho nội bộ, Support, đối tác, khách hàng?

Một workstream có thể phụ trách một hoặc vài câu hỏi liên quan. Không cần lập một phòng họp riêng cho từng câu, nhưng **không nên gộp mọi thứ vào một nhánh “Technical investigation” không có deliverable**.

### 2.1. Workstream là gì?

**Workstream** là một tập công việc có mục tiêu chung, đầu ra có thể quan sát hoặc kiểm chứng, một người chịu trách nhiệm tổng hợp trạng thái và một đường báo cáo rõ. Nó có thể gồm nhiều team tổ chức hoặc chỉ một chuyên gia.

| Thuật ngữ | Định nghĩa vận hành | Ví dụ |
| --- | --- | --- |
| **Team** | Nhóm theo cơ cấu tổ chức | SRE, Networking, Payments |
| **Workstream** | Luồng công việc theo mục tiêu sự cố, tồn tại trong giai đoạn phù hợp | WS-DEPENDENCY kiểm tra tuyến thanh toán |
| **Workstream Lead** | Người accountable cho đầu ra và trạng thái luồng | Network Lead phụ trách báo cáo WS-DEPENDENCY |
| **Task/Action Owner** | Người thực hiện một phép đo hoặc thao tác cụ thể | Kỹ sư chạy truy vấn E14 hoặc action A04 |
| **Technical Lead** | Người tổng hợp các nhánh kỹ thuật và đưa đề xuất cho IC | Checkout Technical Lead |
| **Incident Commander** | Đầu mối điều phối toàn incident, chốt ưu tiên/quyết định trong quyền | Duty IC |
| **Scribe** | Ghi timeline, evidence, decision, action, unknowns | Incident Scribe |
| **Communications Lead** | Chuẩn bị bản cập nhật theo đối tượng và phê duyệt | Incident Comms |
| **Liaison** | Nối hai kênh/nhóm/tổ chức, đưa dữ kiện cần thiết về đầu mối | Vendor Liaison |
| **Verification Owner** | Xác minh kết quả phục hồi độc lập với người thực hiện khi khả thi | SRE + Business Verification |

Một workstream **không phải đơn vị quyền lực tự trị**: lead báo cáo theo nhiệm vụ nhưng thao tác production vẫn phải tuân thủ quyền IAM, service owner và change/security policy. IC có thể yêu cầu người khác hỗ trợ nhưng không mặc định được cấp quyền đọc dữ liệu tài chính hay xóa chứng cứ bảo mật.

### 2.2. Tiêu chí tách và gộp workstream

**Tách** khi các nhánh có đầu ra, quyền hoặc rủi ro khác nhau: phân tích connection pool nên tách khỏi đối soát dữ liệu thanh toán, vì cần chuyên môn và thẩm quyền khác. **Gộp** khi hai nhánh thực tế cùng owner và cùng câu hỏi: “kiểm tra packet loss” và “kiểm tra edge upstream timeout” có thể nằm trong một WS-NETWORK thay vì hai channel.

| Câu hỏi phân ranh | Nếu câu trả lời là “có” |
| --- | --- |
| Hai việc có thể chạy song song mà không làm thay đổi điều kiện kiểm tra của nhau? | Có thể tách |
| Hai việc cần approval hoặc nguồn dữ liệu khác nhau đáng kể? | Cân nhắc tách |
| Một người có thể báo kết quả chung mà không phải làm hai loại nghiệp vụ độc lập? | Có thể gộp |
| Một luồng đang chứa nhiều nhiệm vụ P0 cạnh tranh và lead không còn theo dõi được? | Chia thành hai workstreams hoặc thêm deputy |
| Việc chỉ cần hỏi chuyên gia trong vài phút, không có đầu ra liên tục? | Dùng consultation, không nhất thiết mở workstream |
| Một nhiệm vụ không ảnh hưởng recovery hoặc hậu quả của incident này? | Đưa sang backlog thông thường nếu phù hợp |

Mục tiêu là **phân chia để mọi câu hỏi quan trọng có người chịu trách nhiệm**, không tăng số nhóm cho có hình thức.

## 3. Thiết kế bộ khung cho major incident

Một cấu trúc tham khảo gồm core command và các luồng theo mục tiêu. Thành phần có thể khác theo loại dịch vụ và mức severity.

| Lớp | Vai trò/nhóm | Trọng trách |
| --- | --- | --- |
| **Core command** | IC, Deputy IC khi cần, Scribe | Scope/severity, ưu tiên, quyết định/chuyển ca, nguồn thông tin chuẩn |
| **Technical coordination** | Technical Lead | Tổng hợp bằng chứng/hypothesis, phụ thuộc kỹ thuật, proposal an toàn |
| **Functional workstreams** | App, Platform, Network, Database/Storage, Dependency | Điều tra và phục hồi các thành phần liên quan |
| **Data & customer impact** | Business/Payments/Data Lead, Support Lead | Tính nhất quán, giao dịch tồn đọng, báo cáo người dùng |
| **Verification** | SRE/Business Verification | SLI, synthetic, traffic, backlog và correctness sau action |
| **Communications** | Comms, Stakeholder Liaison | Cập nhật theo audience, lịch và nội dung đã duyệt |
| **Specialized authority** | Security/Privacy/Legal/Change Owner | Nhánh quyền và hồ sơ hạn chế khi có rủi ro tương ứng |
| **External liaison** | Vendor/Cloud/Provider Liaison | Đầu mối ngoài tổ chức, external incident IDs và dependency status |

Không nhất thiết huy động tất cả vai trò vào mọi sự cố. Một sự cố network một vùng không có business-data risk có thể chỉ cần IC/Scribe/TL/Network/SRE/Comms. Ngược lại, một sự cố thanh toán có nguy cơ double settlement cần Business/Data ngay từ đầu dù lỗi chỉ hiện trong một nhóm nhỏ.

### 3.1. Sơ đồ quan hệ báo cáo

~~~mermaid
flowchart TD
    IC["Incident Commander<br/>một trạng thái điều phối"] --> TL["Technical Lead<br/>tổng hợp workstreams kỹ thuật"]
    IC --> SC["Scribe<br/>source of truth"]
    IC --> CO["Communications Lead"]
    IC --> VR["Verification Owner<br/>user recovery"]
    IC --> BI["Business / customer impact lead"]
    TL --> AP["WS-APP<br/>ứng dụng & rollout"]
    TL --> PL["WS-PLATFORM<br/>runtime/capacity"]
    TL --> NW["WS-DEPENDENCY<br/>network/provider"]
    TL --> DB["WS-DATA-PLATFORM<br/>database/queue"]
    BI --> DC["WS-RECONCILIATION<br/>đối soát giao dịch"]
    TL --> VL["Vendor Liaison<br/>kết quả kỹ thuật"]
    IC -. "phối hợp thẩm quyền" .-> SE["Security / Privacy Lead"]
    VR -. "bằng chứng từ" .-> AP
    VR -. "bằng chứng từ" .-> DC
~~~

Sơ đồ thể hiện **đường thông tin**, không có ý nghĩa cấp quyền IAM hoặc phê duyệt pháp lý. Security/Privacy có thể có cơ chế chỉ huy riêng; cần liaison để phối hợp thay đổi tác động production mà không công khai dữ liệu nhạy cảm.

### 3.2. “Một đầu mối” có hai tầng

- **Cấp incident:** IC là đầu mối trạng thái và điều phối quyết định **toàn incident**, không có hai IC cùng ra chỉ thị xung đột trong cùng phạm vi.
- **Cấp workstream:** một lead accountable cho mục tiêu và báo cáo của nhánh, dù có nhiều người thực hiện.

Đầu mối duy nhất không đồng nghĩa mọi chuyên gia chỉ được nói với một người. Các chuyên gia có thể làm việc trực tiếp, nhưng **kết quả ảnh hưởng quyết định và thay đổi trạng thái phải đi vào nguồn thông tin chuẩn**. Một người có thể báo thẳng IC khi có rủi ro khẩn, song phải đồng thời cập nhật lead để tránh tạo hai phiên bản.

## 4. Viết charter cho từng workstream

*Workstream charter* là hợp đồng công việc ngắn trong incident, trả lời “nhóm này được lập ra để làm gì, giới hạn ở đâu, ai nhận kết quả và khi nào báo”. Không cần văn bản hành chính dài, nhưng phải đủ để người nhận ca tiếp tục mà không hỏi lại từ đầu.

### 4.1. Các trường không nên thiếu

| Trường | Câu hỏi cần giải quyết | Ví dụ |
| --- | --- | --- |
| `workstream_id` | Mã ổn định nào gắn với evidence/task? | WS-APP |
| `objective` | Câu hỏi/đầu ra quan trọng là gì? | Xác định actual runtime version/flag của request lỗi |
| `success_criteria` | Khi nào xem là hoàn tất? | Có bảng version×variant×error, scope/time |
| `accountable_lead` | Ai chịu trách nhiệm status và deliverable? | App Lead |
| `report_to` | Ai tiếp nhận báo cáo? | Technical Lead |
| `contributors` | Ai hỗ trợ, ai cần review? | Feature Owner, Deployment Owner |
| `scope` | Service, env, region, cohort và UTC window? | checkout/prod/sg/10:04–10:24Z |
| `allowed_actions` | Được đọc, phân tích hay thay đổi gì? | Read-only logs, query approved metrics |
| `approval_dependencies` | Những thao tác nào cần quyết định khác? | Disable flag cần owner/change process |
| `evidence_refs` | Bằng chứng hiện có ở đâu? | E03, E06 |
| `deliverables` | Cụ thể sẽ bàn giao gì? | E12 matrix và proposal P02 |
| `next_update_at_utc` | Bao giờ cần báo tiến độ? | 10:25Z |
| `blocker_escalation` | Thiếu quyền/dữ liệu hay phụ thuộc ai? | IAM Owner/IC |
| `close_or_handoff_rule` | Khi nào giải phóng nhóm, chuyển việc? | Sau runtime verified + postmortem ticket |

Một trong các lỗi dễ gặp nhất là **“owner” bị dùng cho nhiều nghĩa**. Người tạo workstream có thể là IC; người tổng hợp status là Lead; người thực thi action là Action Owner; người review evidence là SME khác; người có quyền phê duyệt là Change/Data/Security Owner. Cần ghi riêng để không hiểu “được giao nghiên cứu” thành “được phép thay database”.

### 4.2. Mẫu YAML minh họa

~~~yaml
incident_id: INC-20261014-214
workstream_id: WS-APP
title: "Runtime rollout and flag verification"
objective: "Determine version/flag exposure of failing checkout requests"
scope:
  environment: prod
  service: checkout-api
  region: sg
  request_window_utc:
    from: "2026-10-14T10:04:00Z"
    to: "2026-10-14T10:24:00Z"
accountable_lead_role: Checkout App Lead
report_to_role: Technical Lead
contributors:
  - Deployment Owner
  - Feature Flag Owner
permitted_work:
  - "Read-only queries to approved logs/traces and deploy audit"
not_preapproved:
  - "Rollback release or change flag evaluation"
known_evidence: [E03, E06]
deliverables:
  - "E12: version/flag/error distribution with confidence and sampling"
  - "P02: proposed mitigation with risks, if supported"
success_criteria:
  - "Scope and coverage documented"
  - "Conflicting/missing runtime evidence explicitly noted"
dependencies:
  - "Observability access via approved entitlement"
next_update_at_utc: "2026-10-14T10:25:00Z"
escalate_on:
  - "Credible data loss or new affected region"
  - "Required raw evidence nearing retention expiry"
state: ACTIVE
~~~

Đây là **mẫu nội dung**, không phải cấu hình tự động cấp quyền hoặc tạo công việc. Các mã đều giả định; giờ cập nhật không phải lời hứa hoàn tất root cause. Một charter tốt ghi rõ **phần chưa biết và mức độ phủ dữ liệu**, không buộc lead tuyên bố chắc chắn khi trace đang sampled.

### 4.3. Tách nhiệm vụ tìm hiểu và nhiệm vụ thao tác

Ví dụ trong WS-DEPENDENCY:

- **Investigation task I11:** kiểm tra packet loss theo provider route, chỉ đọc; có thể tự làm trong quyền.
- **Proposal P11:** chuyển 10% traffic tới provider dự phòng, phải trình IC và owners liên quan.
- **Decision D11:** người có thẩm quyền chốt scope/prerequisites/stop conditions.
- **Action A11:** Network Lead thực thi sau approval.
- **Verification E21:** SRE/Business đo kết quả.

Nếu chỉ ghi “WS-NET xử lý route” thì người thực hiện có thể hiểu nhầm là đã được phép chuyển 100% traffic. Ghi **trạng thái công việc và quyền hành động khác nhau** là điều kiện để phối hợp an toàn.

## 5. Sổ phân công: một đầu ra, một người chịu trách nhiệm chính

Những workstream lớn có nhiều task, nhưng cần một sổ phân công ngắn để IC thấy **ai đang làm việc gì**.

### 5.1. Bảng Workstream Board

| ID | Mục tiêu | Lead | Báo cáo cho | Ưu tiên | Trạng thái | Next update | Kết quả mong đợi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WS-IMPACT | Phạm vi lỗi/người dùng | SRE Lead | IC/TL | P0 | ACTIVE | 10:18Z | E09 impact window/cohorts |
| WS-APP | Runtime version & flag | App Lead | TL | P1 | ACTIVE | 10:21Z | E12 exposure matrix |
| WS-DEPENDENCY | Timeout provider/routing | Network Lead | TL | P0 | ACTIVE | 10:19Z | E13 + P01 |
| WS-DATA | Transaction consistency | Payments Lead | IC/Business Lead | P0 | ACTIVE | 10:22Z | E14 reconciliation |
| WS-VERIFY | Recovery checks | Verification Owner | IC | P0 | PREPARING | 10:20Z | E20 synthetic/business |
| WS-COMMS | Stakeholder updates | Communications Lead | IC | P1 | ACTIVE | 10:25Z | C01 status đã duyệt |

Các mức P0/P1 là **nhãn công việc giả định**, không tương đương severity của toàn incident. Nhóm có thể tiến hành nhiều task nhưng workstream status chỉ nên diễn giải là tình trạng **đầu ra**, không chỉ số người đang online.

### 5.2. Trạng thái workstream nên có nghĩa xác định

| Trạng thái | Ý nghĩa | Điều kiện thay đổi |
| --- | --- | --- |
| **PROPOSED** | Có nhu cầu nhưng chưa cấp owner/phạm vi | IC/TL xác nhận có cần tách không |
| **ASSIGNED** | Có lead, objective và kênh; chưa bắt đầu | Lead ACK và điều kiện truy cập sẵn sàng |
| **ACTIVE** | Nhóm đang kiểm tra/thực hiện công việc được phép | Bổ sung bằng chứng, trạng thái và next review |
| **BLOCKED** | Chưa tiếp tục được vì thiếu quyền, nguồn hoặc decision | Ghi blocker, người giải quyết, thời điểm escalation |
| **WAITING_EXTERNAL** | Chờ provider/đội khác, lead nội bộ vẫn chịu trách nhiệm | Ghi external ID, owner liaison, next follow-up |
| **READY_FOR_REVIEW** | Có deliverable nhưng còn cần xác minh | Reviewer kiểm tra source/scope/confidence |
| **COMPLETE** | Đầu ra đã đáp ứng success criteria | Evidence refs/decision/verification ghi trong incident doc |
| **RELEASED** | Nhóm không còn cần tham gia nhịp khẩn | Owner còn lại/handoff, on-call contact, open followups rõ |

Chuyển `ACTIVE → COMPLETE` không được chỉ dựa vào “đã gửi tin nhắn”; lead phải có đầu ra tương ứng. Một nhóm có thể `COMPLETE` công việc “xác định runtime version” mà incident vẫn đang `MAJOR_ACTIVE`; ngược lại một nhóm có thể `RELEASED` khỏi war room trong khi action hậu kiểm còn OPEN với người chịu trách nhiệm.

### 5.3. Quy tắc ACK và thay owner

Khi một người được gán nhiệm vụ, nên có xác nhận:

> “WS-APP: Tôi nhận objective xác định actual version/variant cho checkout/sg, chỉ dùng nguồn được phân quyền. Tôi sẽ cập nhật E12 hoặc blocker lúc 10:25Z; nếu cần thay flag sẽ trình P02.”

Không có ACK thì assignment có thể bị trôi. Khi người được gọi không phản hồi, IC/TL dùng backup/escalation route; **không coi việc tag tên trong chat là đã bàn giao trách nhiệm**. Nếu owner đổi, phải ghi owner cũ/mới, thời điểm và những action còn đang chạy.

## 6. Xác định đường báo cáo mà không tạo nút cổ chai

### 6.1. Đường thường lệ và đường khẩn cấp

Có thể thiết kế ba loại báo cáo:

1. **Định kỳ:** Workstream Lead → TL (nhánh kỹ thuật) hoặc trực tiếp IC (business/verification) → Scribe ghi, IC cập nhật ưu tiên.
2. **Yêu cầu quyết định:** Lead gửi proposal có rủi ro/option → TL tổng hợp → IC phối hợp đúng approvers → Action Owner nhận decision và thực thi.
3. **Escalation khẩn:** Bất kỳ người có bằng chứng đáng tin về rủi ro dữ liệu, an toàn, security, lan rộng vùng hoặc production action gây hại phải báo trực tiếp IC/đường an toàn quy định **ngay**, đồng thời báo Workstream Lead. Không chờ đến lịch status.

Sự phân biệt này giúp TL không trở thành “bức tường chặn” mọi cảnh báo P0, đồng thời IC không cần lắng nghe từng giả thuyết nhỏ. Một tổ chức có thể cho workstream kỹ thuật báo trực tiếp IC nếu chưa có TL, nhưng **phải quy định rõ** ai tổng hợp để tránh nhận bốn phiên bản trùng nhau.

### 6.2. Tính chất của đường báo cáo

~~~mermaid
flowchart LR
    SME["Engineer / SME"] --> WL["Workstream Lead"]
    WL --> TL["Technical Lead / Functional Coordinator"]
    TL --> IC["Incident Commander"]
    WL --> SC["Scribe / source of truth"]
    IC --> CM["Communications Lead"]
    IC --> AC["Action Owner / delegated lead"]
    AC --> WL
    WL -. "rủi ro nghiêm trọng: báo trực tiếp" .-> IC
    IC -. "phê duyệt theo thẩm quyền" .-> AU["Service / Business / Security Approver"]
    AU -. "điều kiện an toàn" .-> AC
~~~

**Không phải mọi báo cáo phải đi qua đúng số tầng**: nếu sự cố nhỏ, WL báo IC trực tiếp; nếu có nhiều nhóm, TL tổng hợp. Quan trọng là có một **đường rõ với accountability và báo cáo ngoại lệ ngay**. Scribe không được làm “bộ lọc” khiến cảnh báo khẩn tới IC muộn; Scribe ghi lại quyết định và kết quả.

### 6.3. Ma trận người nhận theo loại thông tin

| Nội dung | Người gửi/chịu trách nhiệm | Người nhận chính | Những người cần được biết |
| --- | --- | --- | --- |
| Query/trace mới | Engineer → WL | Technical Lead | Scribe nếu tác động giả thuyết/quyết định |
| Phạm vi lỗi thay đổi | WS-IMPACT Lead | IC và TL | Comms, Verification |
| Đề xuất thay traffic | Network Lead | TL → IC/approvers | App, Payments, Verification |
| Thực hiện action đã duyệt | Action Owner | WL/IC theo mức rủi ro | Scribe, Verification |
| Giao dịch bị xử lý trùng có căn cứ | Payments Lead | IC ngay + Business/Data Owner | TL, Security nếu có liên quan |
| Có thể lộ credential/PII | Security/Privacy Lead | Security command/IC liaison đúng quyền | Chỉ các nhóm có nhiệm vụ |
| Trạng thái khôi phục | Verification Owner | IC | TL, Scribe, Comms |
| Khách hàng/đối tác hỏi ETA | Support/Vendor Liaison | Communications Lead | IC khi cần quyết định nội dung |
| Workstream blocked/quá hạn | Workstream Lead | TL hoặc IC theo criticality | Resource/IAM Owner nếu giúp tháo gỡ |
| Handoff ca trực | Outgoing Lead | Incoming Lead + TL/IC | Scribe, người có action đang chạy |

Đối với dữ liệu chuyên trách, “informed” không đồng nghĩa được đọc raw evidence. Có thể dùng sanitized status và reference tới kho giới hạn, tuân thủ quy trình truy cập.

## 7. Quy định nhịp báo cáo (*reporting cadence*) và ngoại lệ

### 7.1. Cadence phục vụ quyết định, không phải điểm danh

Một incident lớn thay đổi nhanh cần nhịp báo cáo dày. Nhưng nếu bắt mười workstreams báo mỗi hai phút, IC không còn thời gian quyết định; nếu báo quá thưa, các nhóm thao tác dựa trên thông tin cũ.

Nên xác định:

- **Tần suất định kỳ:** theo severity, tốc độ biến động, số action pending, không có một con số chung bắt buộc.
- **Deadline cho yêu cầu quyết định:** khi nào cần phê duyệt để tránh chờ vô hạn?
- **Nhóm nào báo trực tiếp:** TL tổng hợp kỹ thuật, Business/Verification báo kết quả liên quan an toàn phục hồi, Comms quản lý lịch stakeholder.
- **Những sự kiện buộc báo ngay:** ảnh hưởng lan rộng, dữ liệu sai, production regression, security exposure, block của mitigation.
- **Khi không có tiến triển:** vẫn nêu blocker/source đang chờ và next step, không biến thành tin nhắn “đang xử lý” trống.

### 7.2. Ba nhịp thời gian riêng

| Nhịp | Ai | Mục tiêu |
| --- | --- | --- |
| **Workstream sync** | WL và SMEs | Tóm quan sát, kết quả query, proposals, blocker, next test |
| **Command sync** | TL/functional leads, IC, Scribe, Verification | Chốt ưu tiên, trình tự thay đổi, safety, tình hình toàn incident |
| **Stakeholder update** | Communications Lead + IC/approver | Thông báo trạng thái đã xác minh cho từng audience |

Các nhịp **không nhất thiết trùng thời điểm**. Ví dụ, cập nhật khách hàng có lịch cố định nhưng một thay đổi khẩn ở production phải được báo IC ngay khi xảy ra. Nếu nhịp SRE tổng hợp dài hơn độ trễ cần thiết để dừng một action nguy hiểm, đó là thiết kế sai.

### 7.3. Ví dụ cadence minh họa, không phải chuẩn áp dụng

Giả sử policy hư cấu chọn:

- Workstream active: cập nhật ít nhất mỗi **10 phút** khi chưa có quyết định đang chạy.
- Command checkpoint: mỗi **15 phút** hoặc sau action lớn.
- Stakeholder update: mỗi **30 phút** khi đang active, điều chỉnh theo phạm vi/đối tượng.
- **Immediate escalation**: trong lúc có rủi ro dữ liệu, blast radius mới hoặc action regression; không chờ bất kỳ mốc nào.

Các con số trên chỉ để thấy **mối quan hệ của các nhịp**. Một sự cố SEV rất cao hoặc phương án failover có cửa sổ vài giây cần nhịp khác; một incident đã stabilizing có thể giảm tần suất để nhân lực làm việc hiệu quả.

### 7.4. Báo cáo khi không có bằng chứng mới

Một status có giá trị ngay cả khi chưa có kết luận:

~~~text
WS-DEPENDENCY | 10:24 UTC | BLOCKED
Question: Có phải provider P đang gây timeout cho checkout/sg?
Known: E11 latency tăng trên route P, chưa có nguồn provider độc lập.
Completed since last update: Đã đối chiếu 2 cửa sổ log edge (Q17/Q18).
Blocker: Cần quyền đọc provider telemetry, chờ IAM ticket T-91.
Risk: Không thể xác nhận an toàn của phương án chuyển route 100%.
Request: IAM Owner hỗ trợ entitlement; IC ưu tiên phương án giảm blast radius.
Owner: Network Lead
Next review: 10:30 UTC
~~~

Mẫu này tránh “No update” vô nghĩa và **nêu đúng tình trạng chưa biết**. Nhóm không nên báo “không có vấn đề” chỉ vì không được phép mở dashboard.

## 8. Mẫu báo cáo workstream: đủ ngắn để dùng khi áp lực

Một báo cáo tốt phục vụ ba câu hỏi của người chỉ huy:

1. **Có điều gì thay đổi bức tranh tác động hoặc rủi ro?**
2. **Nhóm đã kiểm chứng gì và đang làm gì tiếp?**
3. **Cần quyết định, nguồn lực hoặc phối hợp gì từ IC/TL?**

### 8.1. Mẫu tám trường

~~~text
[WS UPDATE]
Incident / WS ID:
Reported at UTC / lead:
Status + priority:
Objective / affected scope:
Facts changed since prior update: <E IDs, confidence, sample/time>
Current hypothesis or limit: <clearly marked>
Next action + owner + expected evidence:
Decision/blocker needed? <who, by when, why> / next report at UTC:
~~~

Nếu có production action, bổ sung **D/A IDs, prerequisites, actual started/completed, rollback/stop condition và Verification Owner**. Nếu có sự kiện security, không gắn raw credentials vào báo cáo chung.

### 8.2. Ví dụ một báo cáo có thể ra quyết định

~~~text
[WS UPDATE]
Incident: INC-20261014-214
Workstream: WS-APP
Reported: 2026-10-14T10:20:00Z
Lead: Checkout App Lead
Status: ACTIVE / P1
Objective: Phân biệt lỗi liên quan image v2.7.1 hay flag cohort.
Scope: checkout-api / prod / sg / request window 10:04–10:19Z

NEW FACTS:
- E12: 320/360 request có version/variant labels phù hợp query.
- Trong tập đã gắn nhãn, lỗi tập trung hơn ở variant ON.
- 40 request thiếu labels; sampling và cohort mix còn giới hạn.

HYPOTHESES:
- H02 flag path có thể liên quan timeout; chưa có kết luận nhân quả.
- H03 provider suy giảm đồng thời vẫn có thể xảy ra.

NEXT:
- Join trace spans với effective flag audit (read-only).
- Action owner: Feature Owner; evidence dự kiến E15.

REQUEST:
- Chưa yêu cầu production change.
- TL cần đối chiếu WS-DEPENDENCY trước khi trình P02.

NEXT UPDATE: 10:30 UTC
~~~

Thay vì “do flag mới”, báo cáo phân biệt **quan sát, phạm vi và điều chưa biết**. Nếu 320/360 không phải một mẫu đại diện thì không suy tỷ lệ ảnh hưởng của toàn bộ khách hàng.

### 8.3. Điều gì không nên nằm trong báo cáo chung?

- Raw Authorization header, cookie, API key, private key, session token, signed URL.
- Danh sách giao dịch khách hàng với tên/email/số điện thoại nếu không cần cho command.
- Stacktrace/payload dài gây nhiễu người chỉ huy; dùng evidence ref phân quyền.
- Đánh giá mang tính đổ lỗi “đội A làm hỏng” khi chưa có phân tích hệ thống.
- ETA phục hồi hoặc root cause chắc chắn khi chỉ có giả thuyết.
- Thay đổi trạng thái “đã rollback thành công” nếu mới là deployment job complete mà chưa kiểm chứng runtime.

Bản raw có thể nằm ở nguồn hạn chế được phép với retention/audit. Bản tổng hợp phải **đủ thông tin để hành động nhưng không vượt quyền người nhận**.


## 9. Chuyển báo cáo thành quyết định, hành động và kiểm chứng

Workstream reporting không được dừng ở việc “đã gửi kết quả cho IC”. Một thông tin hữu ích phải dẫn đến một trong các việc: **cập nhật tác động, bác bỏ/củng cố giả thuyết, yêu cầu thử nghiệm, chọn phương án, thực hiện thay đổi hoặc kiểm chứng khôi phục**.

### 9.1. Vòng thông tin đầy đủ

~~~mermaid
flowchart TD
    A["SME quan sát / chạy kiểm tra"] --> B["Workstream Lead rà soát nguồn và phạm vi"]
    B --> C{"Báo cáo loại nào?"}
    C -- "Evidence / hypothesis" --> D["TL tổng hợp giả thuyết và hệ quả"]
    C -- "Impact / risk khẩn" --> E["IC nhận ngay, giao owner/response"]
    C -- "Proposal" --> F["TL tổng hợp options, dependencies, safety"]
    D --> F
    F --> G{"Cần change/decision?"}
    G -- "Không" --> H["Task owner tiếp tục trong quyền đã có"]
    G -- "Có" --> I["IC và approvers chốt quyết định D ID"]
    I --> J["Action Owner nhận/nhắc lại scope và điều kiện"]
    J --> K["Action thực tế A ID và audit"]
    K --> L["Verification Owner đo E IDs sau action"]
    E --> I
    H --> B
    L --> M["IC cập nhật trạng thái; Scribe ghi source of truth"]
    M --> N["Comms thông tin theo phạm vi đã duyệt"]
~~~

Sơ đồ chỉ ra **quy trình logic**, không yêu cầu mọi việc read-only phải đi qua IC. Câu hỏi “có cần decision?” phụ thuộc quyền và mức rủi ro. Một thao tác nằm trong delegated runbook có thể được thực hiện không cần xin lại approval từng lần, nhưng vẫn phải báo/ghi khi nó thay đổi trạng thái incident hoặc chồng chéo công việc khác.

### 9.2. Tách bảy loại thông tin

| Loại | ID minh họa | Ai xác nhận | Không được hiểu nhầm thành |
| --- | --- | --- | --- |
| Observation/evidence | E11 | Người kiểm tra nguồn và scope | Kết luận root cause |
| Hypothesis | H02 | Technical Lead đánh giá độ phù hợp | Fact |
| Workstream task | WS-APP/T12 | Workstream Lead | Thao tác production đã được duyệt |
| Proposal | P03 | Người đề xuất + TL đánh giá | Decision |
| Decision | D05 | IC/approver đúng quyền | Action đã được thực hiện |
| Action | A05 | Action Owner và audit thực tế | Phục hồi được xác nhận |
| Verification | E20 | Verification Owner và Business Owner khi cần | Bảo đảm tất cả user/cohort đều phục hồi |

Một bản báo cáo “D05 hoàn tất” có thể là nhầm lẫn: **decision được chốt** nhưng action A05 có thể chưa bắt đầu. Cần ghi mốc `decided_at_utc`, `started_at_utc`, `completed_at_utc` và `verified_at_utc` khi có, không đánh đồng.

### 9.3. Cơ chế closed-loop cho nhiệm vụ quan trọng

Ví dụ:

> **IC:** “D05: Thử chuyển 10% traffic checkout cohort C1 từ P sang Q sau xác nhận an toàn idempotency và đủ capacity. Network Lead sở hữu A05; Verification Owner theo dõi error, success và retries. Dừng nếu route đích overload hoặc xuất hiện double settlement.”
>
> **Network Lead:** “Tôi nhận A05, chỉ 10% cohort C1 tại prod/sg. Chưa triển khai cho tới khi Payments Lead xác nhận điều kiện E17.”
>
> **Payments Lead:** “E17 ghi kết quả kiểm tra idempotency trong scope. Có 3 giao dịch pending và đã có biện pháp xử lý riêng; tôi sẽ theo dõi sau chuyển tuyến.”
>
> **Network Lead:** “A05 hoàn tất lúc 10:26 UTC, route revision r-12; chờ E20.”
>
> **Verification Owner:** “E20: thành công checkout tăng trên C1, sample còn nhỏ; chưa kết luận toàn vùng phục hồi.”

Vòng phản hồi giúp phân biệt **“đã nghe chỉ thị”, “đã thực hiện” và “đã kiểm chứng”**. Khi một nhóm có quyền thao tác khẩn trong runbook, họ có thể bắt đầu trước khi IC phản hồi; song phải thông báo action, scope và verification sớm để tránh xung đột.

## 10. Phụ thuộc giữa workstreams: ai phải chờ ai?

Một major incident hiếm khi gồm các việc hoàn toàn độc lập. WS-NETWORK có thể chờ Payments Lead xác nhận idempotency trước khi failover; WS-APP chờ SRE xác nhận traffic sample; WS-DATA chờ log/backend còn đầy đủ trước khi đối soát. Nếu các phụ thuộc không được ghi, **mỗi nhóm tưởng nhóm khác sẽ tự thực hiện điều kiện**.

### 10.1. Dependency board theo các điều kiện thực thi

| Dependency ID | Bên cần | Bên cung cấp | Điều kiện cụ thể | Trạng thái | Escalation |
| --- | --- | --- | --- | --- | --- |
| DEP-01 | WS-DEPENDENCY | WS-DATA | Xác nhận idempotency/fallback an toàn cho cohort C1 | WAITING | IC + Payments Lead nếu tới review vẫn chưa có |
| DEP-02 | WS-APP | WS-IMPACT | Error/traffic segmented by actual flag variant | ACTIVE | TL điều phối source |
| DEP-03 | WS-VERIFY | WS-DEPENDENCY | Routing revision thực sự có hiệu lực | WAITING | Network Lead báo runtime evidence |
| DEP-04 | WS-DATA | IAM/Records Owner | Quyền read-only ledger và phạm vi dữ liệu | BLOCKED | Business/Data Owner qua quy trình |
| DEP-05 | Communications | IC/Verification | Status khôi phục đã duyệt cùng scope | WAITING | IC xác định mốc cập nhật, không bịa ETA |

Một dependency cần có **đầu ra kiểm chứng được**, không chỉ ghi “chờ App team”. Ví dụ “chờ App team” không cho người giải quyết biết phải đưa gì. “Chờ E18 – runtime flag evaluation theo 5 phút gần nhất, có scope và count” rõ hơn.

### 10.2. Hai loại blocker khác nhau

- **Blocker kỹ thuật/nguồn:** chưa có log, provider API không phản hồi, kết quả trace mâu thuẫn, không thể tái hiện an toàn.
- **Blocker quyền/quyết định:** chưa có approver, thiếu entitlement, chưa có người chốt data safety, thay đổi có nguy cơ bị cấm.

Các blocker cần tuyến xử lý khác nhau. Technical Lead có thể giúp so sánh query; IAM/Privacy hoặc Business Owner quyết định quyền truy cập dữ liệu; IC huy động đúng người và sắp thứ tự ưu tiên, không tự biến một blocker quyền thành “đã được cho phép” bằng tin nhắn.

### 10.3. Phát hiện vòng chờ

Giả sử:

1. Network Lead chờ Payments Lead xác nhận idempotency trước khi routing.
2. Payments Lead chờ Network Lead đưa route target/capacity để kiểm tra idempotency.
3. Cả hai báo “đang chờ nhóm khác” ở lần cập nhật tiếp theo.

Đây là một **dependency cycle**. IC/TL cần cắt nhỏ yêu cầu:

- Network Lead cung cấp **proposal route target** và expected traffic, không thao tác thật.
- Payments Lead dùng proposal để kiểm tra an toàn của in-flight transaction và fallback.
- Khi điều kiện đạt, IC/approvers chốt việc triển khai.
- Nếu thiếu dữ liệu, xác định phương án nhỏ hơn hoặc bảo vệ người dùng bằng degraded mode được phê duyệt.

Mấu chốt là tách **thông tin cần để quyết định** khỏi **hành động phải chờ quyết định**.

### 10.4. Không tự giải quyết dependency bằng cách vượt quyền

Một Workstream Lead có thể nói “tôi cần xem toàn bộ ledger để kiểm tra nhanh”. Quy trình đúng là nhờ Data Owner định phạm vi và phương pháp an toàn, cấp quyền thích hợp hoặc trả về bản aggregate/pseudonymous. IC có thể nâng ưu tiên nhưng không mặc nhiên cấp quyền đọc dữ liệu khách hàng qua chat.

Tương tự, nếu provider chưa trả lời thì đội không nên tự gán provider downtime làm nguyên nhân rồi báo đã kết luận. Có thể giảm tác động nội bộ song song, giữ status `WAITING_EXTERNAL` và đánh giá bằng chứng còn thiếu.

## 11. Khi nào phải escalation ngoài cadence?

Một workstream có thể báo định kỳ 10 phút, nhưng có tín hiệu **không được đợi**. Runbook phải ghi cụ thể những ngưỡng **interrupt now**.

### 11.1. Nhóm sự kiện cần báo ngay

| Nhóm rủi ro | Tín hiệu minh họa | Đường báo cáo |
| --- | --- | --- |
| **Customer/data integrity** | Phát hiện giao dịch có thể bị double settlement hoặc ghi sai | Payments/Data Lead → IC ngay và authority tương ứng |
| **Blast radius** | 5xx lan từ sg sang eu hoặc identity shared dependency bắt đầu lỗi | Workstream Lead / bất cứ người phát hiện → IC + TL |
| **Mitigation regression** | Sau failover, checkout success giảm mạnh hoặc tuyến đích overload | Action Owner/Verification → IC, kích hoạt stop rule |
| **Security/privacy** | Credible token exposure, unauthorized access hoặc rò rỉ PII | Security process ngay; liaison báo IC phù hợp quyền |
| **Evidence at risk** | Log/trace quan trọng sắp hết TTL hoặc node bị thay làm mất local evidence | SRE/Observability → TL/IC, Records Owner theo policy |
| **Authority failure** | IC không liên lạc được trong lúc decision khẩn cần phê duyệt | Backup IC/secondary escalation theo runbook |
| **Contradictory active actions** | Hai nhóm sắp thay cùng route/flag hoặc deployment đang conflict | Các lead → IC/TL trước khi chồng thao tác |
| **Information integrity** | Một dữ kiện đã dùng chốt quyết định bị phát hiện sai scope/clock | Lead phát hiện → IC, Scribe đính chính + re-evaluate |

Những tín hiệu “có thể” phải **có nguồn hoặc mô tả cơ sở tin cậy**; không cần đợi khẳng định root cause để escalation. Nhưng không nên công khai PII/secret để chứng minh báo động.

### 11.2. Đường báo cáo khi Workstream Lead vắng mặt

Một người phát hiện rủi ro cao không nên trì hoãn vì lead đang mất kết nối. Quy trình có thể là:

1. Báo trực tiếp IC/TL qua kênh khẩn theo policy.
2. Cung cấp **sự kiện quan sát, scope, lúc nào, mức tin cậy, rủi ro và hành động đang chạy**.
3. Tag lead hoặc backup; xác nhận ai nhận trách nhiệm theo dõi tiếp.
4. Scribe ghi E/U ID và quyết định liên quan, không phát raw nhạy cảm.
5. Nếu IC không phản hồi, kích hoạt backup/escalation, **không tự hình thành hai IC song song**.

Một escalation có thể **vượt tầng báo cáo** khi an toàn yêu cầu; đây không phải “bỏ qua chỉ huy”, mà là một ngoại lệ được thiết kế để bảo vệ người dùng.

### 11.3. Phân biệt escalation và yêu cầu hỗ trợ

Ví dụ:

- “Thiếu quyền xem trace, cần IAM Owner giải quyết trước 10:30”: **BLOCKER**, cần TL/IC giúp.
- “Telemetry cho thấy replication lag rất lớn và đang có dấu hiệu ghi sai vào replica”: **URGENT RISK**, cần IC/Data Owner đánh giá ngay.
- “Tôi muốn một chuyên gia Go review stacktrace”: **CONSULTATION**, không nhất thiết phát tín hiệu khẩn toàn incident.

Nếu mọi yêu cầu đều dùng `URGENT`, kênh sẽ mất tác dụng phân biệt. Đào tạo theo ví dụ và phản hồi sau diễn tập.

## 12. IC tổng hợp nhiều báo cáo thành một trạng thái incident

IC không cần sao chép mọi status từ các workstreams vào bản cập nhật lãnh đạo. IC cần một **bức tranh ưu tiên** trả lời: người dùng đang bị ảnh hưởng thế nào, rủi ro nào cần quyết định, mitigation nào đang chạy và có căn cứ phục hồi gì.

### 12.1. Bảng điều phối dạng “command brief”

| Phần | Câu hỏi IC cần trả lời |
| --- | --- |
| **Impact now** | Hành trình/vùng/cohort nào suy giảm? Xu hướng và traffic count? |
| **Most important change** | Điều mới từ lần cập nhật trước có làm đổi ưu tiên hay severity? |
| **Top risks/unknowns** | Dữ liệu, bảo mật, backlog, rủi ro lan rộng nào còn mở? |
| **Active actions** | Những thay đổi production đang chạy/được phê duyệt/on hold? |
| **Best current options** | Các phương án kèm lợi ích/rủi ro và quyền cần có |
| **Blockers/dependencies** | Ai đang chặn việc nào, IC cần hỗ trợ gì? |
| **Verification** | Kết quả trước–sau và scope đã chứng minh, chưa biết gì? |
| **Next checkpoint** | Khi nào quyết định lại, cập nhật bên liên quan? |

### 12.2. Ví dụ command brief 10:30 UTC

~~~text
[COMMAND BRIEF]
Incident: INC-20261014-214
Time: 2026-10-14T10:30:00Z
Mode: MAJOR_ACTIVE (theo policy giả định)

IMPACT:
  E03: Checkout 5xx/prod-sg tăng so baseline ở cohort C1.
  E05: Synthetic checkout fail ở 2 điểm.
  Traffic count và user journey vẫn được theo dõi; chưa xác nhận các region khác.

WORKSTREAMS:
  WS-APP: E12 variant ON tương quan lỗi; còn 40 request thiếu labels.
  WS-DEPENDENCY: E13 packet loss/timeout tới route P; provider chưa xác nhận.
  WS-DATA: U01 retry/settlement đang đối soát, chưa báo double charge.
  WS-VERIFY: Chuẩn bị baseline và kiểm chứng sau action.

TOP DECISION:
  P01 chuyển 10% C1 sang route Q; cần Payments safety check.
  IC giữ P02 rollback image ON_HOLD để không chạy đồng thời.

REQUEST / BLOCKER:
  Data Owner xác minh quyền ledger hạn chế cho WS-DATA.
  Next decision review: 10:35Z.

COMMUNICATION:
  Comms cập nhật stakeholder 10:40Z, không nêu root cause.
~~~

Một brief hiệu quả **không gộp mọi giả thuyết thành một lời kết luận**. Khi có dữ liệu mâu thuẫn, nêu chỗ mâu thuẫn và người chịu trách nhiệm phân giải.

### 12.3. Từ status nội bộ sang thông tin cho stakeholder

| Nhóm người nhận | Nội dung dùng được | Không mặc định đưa |
| --- | --- | --- |
| **Technical incident team** | E/D/A/U IDs, biểu đồ, scope, changes và risk | Raw credentials/PII ngoài need-to-know |
| **Lãnh đạo/nghiệp vụ** | Hành trình bị ảnh hưởng, quy mô đã xác nhận, trạng thái khôi phục và quyết định ưu tiên | Query nguyên văn, route private, giả thuyết đổ lỗi |
| **Customer Support** | Hướng dẫn xử lý ticket, workaround được duyệt, mốc update | Toàn bộ ledger/customer IDs của người khác |
| **Khách hàng** | Tính năng ảnh hưởng, tình trạng hiện tại, thời điểm cập nhật tiếp theo | Root cause chưa xác nhận, thông tin bảo mật nội bộ |
| **Nhà cung cấp** | Triệu chứng dependency, scope/timestamps/log đã làm sạch, câu hỏi cần trả lời | Full incident doc chứa hệ thống khác/PII |

Communications Lead phải có thể **truy ra căn cứ** của từng câu trạng thái, nhưng người nhận cuối không nhất thiết cần mở bằng chứng gốc. Link raw và query có quyền hạn chế nên nằm ở kho phù hợp.

### 12.4. Khi hai nhóm báo trạng thái trái ngược

Ví dụ:

- WS-APP: “Tỷ lệ 5xx giảm xuống dưới ngưỡng ở route checkout”.
- WS-DATA: “Retry queue và số giao dịch pending vẫn đang tăng”.
- WS-VERIFY: “Synthetic mới thành công tại một cohort”.

IC không nên yêu cầu chọn một dòng để thông báo “đã phục hồi”. Ba nguồn có thể **đúng về ba chiều khác nhau**: lỗi HTTP tức thời, tác động tích lũy, khả năng người dùng mới giao dịch. Command brief nên ghi:

> “Lưu lượng checkout mới đã cải thiện trong vùng đã đo, nhưng hậu quả giao dịch đang được đối soát; chưa xác nhận khôi phục toàn diện. WS-DATA vẫn giữ rủi ro P0, owner và mốc kiểm tra theo runbook.”

Không có root cause cũng không ngăn việc thực hiện giảm thiểu an toàn, nhưng **điều kiện khôi phục** cần phản ánh dữ liệu/bộ phận nghiệp vụ chứ không chỉ error rate.

## 13. Điều phối với Security/Privacy và nhà cung cấp mà không phá ranh giới quyền

### 13.1. Security/Privacy workstream có thể có command structure riêng

Trong sự cố availability, một nhóm thấy log export có Authorization header. Đây là rủi ro bảo mật cần báo đúng quy trình, không phải một nhánh Technical Lead có thể tự giải quyết bằng cách dán token vào war room.

Nên thiết kế:

- **Security/Privacy Lead** chịu trách nhiệm đánh giá exposure, audit, credential validity và preservation theo policy.
- **Liaison** cung cấp cho IC trạng thái **đủ an toàn**: rủi ro có thể ảnh hưởng production không, có thao tác revoke/rotate cần phối hợp không, yêu cầu owner nào.
- **Credential/System Owner** cùng IC đánh giá rotation/failover gây outage thứ cấp, với người có quyền chốt.
- **Comms** chỉ phát hành thông tin nhạy cảm theo Security/Privacy/Legal approvals nếu có liên quan.
- **Scribe** ghi mã security evidence/case hạn chế, không đưa raw secret vào incident doc rộng.

Mô hình **một đầu mối báo cáo tới IC cho trạng thái availability** không có nghĩa Security Lead mất quyền chuyên trách hoặc phải chia sẻ dữ liệu không được phép.

### 13.2. Khi provider có incident riêng

Một provider có thể có incident ID riêng và ETA chưa đáng tin. Workstream WS-DEPENDENCY cần một **Vendor Liaison** làm đầu mối theo dõi.

Mẫu trao đổi:

~~~text
[EXTERNAL DEPENDENCY STATUS]
Internal incident: INC-20261014-214
External ticket: PROVIDER-EXAMPLE-993
Internal liaison: Integration Lead
Provider point of contact: Provider support incident liaison
Observed internally: E13 checkout timeouts to endpoint P in prod-sg
Shared with provider: sanitized route, status, aggregated counts, UTC window
Provider response at: 10:29 UTC
Provider statement: "Investigating elevated latency in one region"
Confidence: Provider report; no root cause confirmed.
Impact to internal plan: P01 route shift remains contingent on Q capacity.
Next external follow-up: 10:45 UTC
Report to: WS-DEPENDENCY Lead, TL, IC when decision changes
~~~

Không suy “provider đã thừa nhận root cause” khi họ chỉ nói đang điều tra latency. Không cấp provider quyền xem log toàn tổ chức chỉ vì họ đang hỗ trợ. Nếu có hợp đồng/địa bàn hạn chế dữ liệu, dùng phương thức được phê duyệt.

### 13.3. Tránh vòng lặp báo cáo chéo giữa các tổ chức

Một lỗi thường gặp: SRE hỏi provider → provider hỏi Account Manager → Account Manager hỏi Support → Support hỏi SRE, cuối cùng mỗi người nhận một câu trả lời khác. **Một liaison nội bộ** nên quản lý external ticket, timestamp, phiên bản thông tin đã nhận và câu hỏi chưa trả lời; người đó không cần ra quyết định kỹ thuật thay provider.

Nếu thông tin vendor thay đổi, cập nhật **nguồn và thời điểm** trong command brief, tránh để IC đưa quyết định dựa trên status cũ.

## 14. Tình huống xuyên suốt: dựng workstreams cho sự cố checkout

Tình huống sau **hoàn toàn giả định** để luyện thiết lập nhóm và đầu mối báo cáo. Ngày 14/10/2026, checkout tại prod/sg trả 503 tăng sau một đợt phát hành ứng dụng và thay đổi feature flag. Cùng lúc, payment provider P có latency bất thường và Database xuất hiện pool waits. IC khai báo major incident theo chính sách hư cấu, không cần xác nhận ngay root cause.

### 14.1. Dữ kiện ban đầu

| UTC | Sự kiện | Nguồn | Mức độ chắc chắn |
| --- | --- | --- | --- |
| 09:54 | CD job checkout v2.7.1 báo completed | E01 | Build/deploy job complete, chưa chứng minh actual traffic |
| 10:01 | Flag rule `new-payment-routing` publish cho C1 | E02 | Publish khác runtime evaluation |
| 10:04–10:05 | Checkout 5xx tăng theo bucket | E03 | Có tín hiệu, cần denominator và business outcome |
| 10:06 | Synthetic checkout lỗi ở hai điểm | E04 | Ảnh hưởng journey trong scope test |
| 10:07 | IC kích hoạt major mode theo policy giả định | D01 | Cơ chế điều phối có hiệu lực, root cause chưa biết |
| 10:09 | Traces timeout ở payment dependency | E05 | Sampled spans; chưa biết toàn bộ request |
| 10:10 | DB connection pool wait tăng | E06 | Có thể là nguyên nhân hoặc hệ quả retry |
| 10:11 | Network báo packet loss trên route P | E07 | Cần so với route Q/regions |
| 10:12 | Support báo người dùng retry nhiều lần | E08 | Có nguy cơ dữ liệu, chưa xác nhận trùng settlement |

IC xác định **mục tiêu chung**: “Khôi phục checkout an toàn, không tạo giao dịch trùng, xác định scope, kiểm chứng đủ điều kiện trước khi hạ major mode.” Scribe tạo Incident ID `INC-20261014-214`, bảng WS và kênh main.

### 14.2. Workstream charter rút gọn

| Workstream | Lead chịu trách nhiệm | Báo cáo cho | Đầu ra và dependency |
| --- | --- | --- | --- |
| **WS-IMPACT** | SRE Lead | IC + TL | E09: scope traffic/error/customer impact; cần Support signals |
| **WS-APP** | Checkout App Lead | TL | E12: version × flag × error; phụ thuộc telemetry runtime |
| **WS-DEPENDENCY** | Network/Integration Lead | TL | E13: route/latency, provider reply; có Vendor Liaison |
| **WS-DB** | Database Lead | TL | E14: connections/locks, mức chấp nhận và proposal |
| **WS-DATA** | Payments Lead | IC/Business Lead | E15: reconciliation, idempotency, pending/duplicate |
| **WS-VERIFY** | Verification Owner | IC | E20: SLI, synthetic, business success, queue before/after |
| **WS-COMMS** | Communications Lead | IC | C01/C02: stakeholder-safe updates |
| **WS-SCRIBE** | Scribe | IC | Timeline, D/A/U register, decision handoff |

Gọi cả tám đầu mối **không nhất thiết** phải tham gia một cuộc gọi không ngắt. Workstream lead có thể gửi cập nhật qua main channel; chuyên gia phân tích sử dụng thread riêng, trả kết quả có nguồn. Core command giữ nhịp điều phối.

### 14.3. Giao tiếp trong 10 phút đầu

**10:09 — IC:** “Mỗi workstream xác nhận objective, lead, quyền và lúc báo tiếp. Trong lúc chưa có quyết định phối hợp, chỉ thực hiện các truy vấn an toàn được ủy quyền; nếu có bằng chứng rủi ro dữ liệu/region mới thì báo ngay.”

**10:11 — WS-DEPENDENCY:** “E07 thấy packet loss, đang kiểm tra theo route. Chưa đề xuất chuyển traffic cho đến khi biết capacity Q và idempotency.”

**10:12 — WS-APP:** “E05 có timeout nhưng chưa phân biệt flag/cohort; sẽ báo E12 lúc 10:20. Chưa đề xuất rollback vì schema compatibility chưa rõ.”

**10:13 — WS-DATA:** “Đã nhận mục tiêu kiểm tra giao dịch pending/retry. Bản raw chỉ xử lý trong hệ thống hạn chế; sẽ báo count và giới hạn.”

**10:14 — IC:** “Technical Lead tổng hợp P01/P02 sau khi có E12/E13. Verification Owner chuẩn bị baseline E16. Scribe ghi blocker và các thay đổi được giữ ở trạng thái PROPOSED.”

### 14.4. Conflict khi hai luồng yêu cầu thay đổi

Đến 10:20:

- WS-APP đề xuất **P01** tắt flag cho cohort C1.
- WS-DEPENDENCY đề xuất **P02** chuyển 10% C1 sang provider Q.
- WS-DB cảnh báo tăng replicas đồng thời có thể đẩy pool lên giới hạn.
- WS-DATA chưa xác nhận fallback idempotency.

TL ghi **dependency**: P02 cần capacity và data safety check; P01 cần hiệu lực flag và tính tương thích request đang xử lý. IC **không thể chỉ nói “cả hai nhóm cứ thử”** nếu điều đó làm kết quả không thể đánh giá hoặc tăng rủi ro tài chính.

Bảng quyết định ngắn:

| Đề xuất | Trạng thái | Điều kiện còn thiếu | Người báo lại |
| --- | --- | --- | --- |
| P01 disable flag C1 | PROPOSED | Runtime effect/compatibility và owner approval | WS-APP Lead |
| P02 shift 10% C1 sang Q | PROPOSED | Capacity Q, Payments idempotency và backout | WS-DEPENDENCY Lead |
| P03 tăng DB pool | ON_HOLD | Chứng cứ DB là nguyên nhân chính, giới hạn connections | WS-DB Lead |
| P04 scale checkout | ON_HOLD | Đánh giá DB/traffic ripple và capacity | WS-PLATFORM nếu được gọi |

IC yêu cầu **read-only checks chạy song song**; các đề xuất thay đổi production được phân thứ tự theo rủi ro và authority. Scribe liên kết quyết định với evidence và owner, không đổi trạng thái proposal thành approved vì thấy một lead ủng hộ.

### 14.5. Một quyết định và vòng báo cáo

Giả sử 10:25, các điều kiện cho P02 đã được chủ sở hữu liên quan xác nhận trong scope, IC và approvers phê duyệt D02 cho thử 10% C1:

~~~yaml
incident_id: INC-20261014-214
decision_id: D02
decision_at_utc: "2026-10-14T10:25:00Z"
summary: "Shift limited C1 checkout traffic to provider Q for verification"
decision_owner_role: Incident Commander
required_approvals: ["Network Owner", "Payments/Data Owner"]
action_id: A02
action_owner_role: Network Lead
scope: "prod/sg, cohort C1, 10% of target traffic"
prerequisite_evidence: [E12, E13, E15, E16]
concurrency_control:
  on_hold: [P01, P03]
verification_owner_role: SRE Verification Owner
success_measures:
  - "Successful checkout transactions and request count by cohort"
  - "Latency/5xx of source and target routes"
  - "Retry queue and double-settlement risk"
stop_conditions:
  - "Provider Q overload"
  - "New data integrity signal"
  - "Checkout success regression"
next_review_at_utc: "2026-10-14T10:35:00Z"
status: APPROVED_CONDITIONAL
~~~

Đây là **mẫu giả định**; bản ghi approval không tự cấp quyền hay thực thi. Action A02 phải được Action Owner báo thời gian bắt đầu, phiên bản routing có hiệu lực và kết quả; Verification Owner phải đo độc lập theo phạm vi.

### 14.6. Sau action, workstream báo khác nhau — IC kết luận thế nào?

| Mốc | Nhóm | Báo cáo | IC cần hiểu |
| --- | --- | --- | --- |
| 10:29 | WS-DEPENDENCY | A02 complete; route revision r-21 | Thay đổi đã áp dụng, **chưa** là recovery |
| 10:31 | WS-VERIFY | C1 success tăng trên mẫu đầu, chưa đủ thời gian ổn định | Tín hiệu tốt nhưng scope hạn chế |
| 10:33 | WS-DATA | 12 giao dịch pending cần đối soát; chưa thấy double-settlement trong tập đã kiểm tra | Chưa xác nhận toàn bộ dữ liệu |
| 10:34 | WS-DB | Pool wait giảm đồng thời | Chưa chứng minh DB pool là root cause |
| 10:35 | WS-APP | Flag vẫn ON ở phần cohort đang thử; version labeling đủ trên 85% request | Còn khoảng trống telemetry và root-cause hypothesis |

**Command brief đúng:** “Biện pháp chuyển 10% C1 đã áp dụng và một phần checkout thành công tăng; chưa có đủ bằng chứng hạ major mode, đang đo traffic/đối soát pending transactions. Những giả thuyết về dependency, flag và DB chưa được phân giải.”

**Command brief sai:** “Network đã tìm ra root cause và sửa xong hệ thống.” Có thể định tuyến khác giúp giảm lỗi mà không chứng minh cơ chế gốc, đặc biệt khi nhiều thành phần thay đổi gần thời điểm đó.

### 14.7. Bàn giao và thu hẹp workstream

Giả sử sau một cửa sổ quan sát được phê duyệt, các luồng người dùng đã đạt tiêu chí phục hồi, nhưng vẫn còn:

- U01: đối soát 12 pending transactions.
- U02: vì sao canary không phát hiện timeout.
- U03: xác định scope log bị thiếu của một node cũ.
- P05: cải tiến report cadence từ provider.

IC có thể **release WS-NETWORK** khỏi nhịp khẩn nếu route đã ổn định, có owner theo dõi và đường gọi lại; chuyển WS-DATA thành một công việc hậu kiểm/đối soát có owner; giữ WS-VERIFY theo dõi trong giai đoạn monitoring. Scribe chuyển các U IDs sang ticket/action tracker; Comms nêu phạm vi phục hồi được xác minh, **không xóa những việc còn mở**.

### 14.8. Kết luận của tình huống

Workstream thiết kế tốt làm cho mỗi nhóm biết **đầu ra của mình**, IC biết **mình cần quyết định gì**, và người nhận ca biết **trạng thái thực tế**. Không cần mọi nhóm thống nhất root cause ngay để giảm tác động; cần cùng một nơi giữ evidence, proposal, decision, action và verification. Điều này giảm nguy cơ thay đổi chồng chéo, báo cáo mâu thuẫn hoặc để dữ liệu nghiệp vụ không ai theo dõi sau khi dashboard xanh.


## 15. Điều hành nhịp phối hợp khi có quá nhiều báo cáo

Khi số workstreams tăng, rủi ro không chỉ là thiếu thông tin mà còn là **quá nhiều tin nhắn không có cấu trúc**. IC cần biết phương án nào đang chờ quyết định và ảnh hưởng người dùng thay đổi ra sao; không cần đọc trực tiếp toàn bộ stacktrace mà mỗi chuyên gia gửi.

### 15.1. Tách thảo luận chuyên sâu khỏi command traffic

Một quy ước hữu ích:

- **Main incident channel:** những sự kiện có thể thay đổi ưu tiên, rủi ro, quyết định, hành động hoặc trạng thái toàn sự cố.
- **Workstream subchannel/thread:** truy vấn chi tiết, nhiều giả thuyết, so code, logs và trao đổi SME.
- **Incident document:** bản ghi chuẩn của impact, source/evidence refs, decision/action/unknowns, owner, timestamp và trạng thái.
- **Restricted channel:** bảo mật/PII/credential và các dữ liệu chuyên trách có quyền khác.
- **Stakeholder channel:** bản tóm tắt đã rà soát, không biến technical speculation thành thông báo.

Dù nhóm dùng công cụ nào, phải có **một liaison chịu trách nhiệm trả kết quả từ subchannel về main**. Không để một nhóm thay đổi production trong phòng phụ mà IC chỉ biết qua dashboard sau đó.

### 15.2. Kỹ thuật điều hành một checkpoint ngắn

IC có thể cấu trúc mỗi checkpoint theo thứ tự:

1. **Impact/Verification** — điều đã thay đổi so với mốc trước, có nguồn và denominator.
2. **Risks/P0 unknowns** — rủi ro dữ liệu, user journey, security, blast radius, mất evidence.
3. **Active actions** — action nào đang chạy, đã hoàn tất, cần stop/rollback hay không.
4. **Technical proposals** — TL chỉ đưa 1–3 lựa chọn đủ điều kiện xét, không phát lại toàn bộ tranh luận.
5. **Decisions/owners** — ai chốt gì, ai thực thi, conditions và kiểm chứng.
6. **External updates** — thông điệp và mốc tiếp theo, ai duyệt.
7. **Next review** — thời gian và tiêu chí cần có, workstreams nào cần escalation.

Nếu không có thay đổi trạng thái, checkpoint có thể rút ngắn. Nhưng nếu xuất hiện double-settlement alarm, **dừng agenda và escalation ngay**, không bắt nhóm báo “theo thứ tự slide”.

### 15.3. Giảm tải nhận thức cho IC và TL

| Dấu hiệu quá tải | Tác động | Cách điều chỉnh |
| --- | --- | --- |
| 20 người nói trong main, nhiều người giải thích một vấn đề | IC bỏ lỡ quyết định và rủi ro mới | Workstream Lead báo, SMEs sang subchannel; TL tổng hợp |
| IC tự copy logs, vừa viết update vừa đưa lệnh | Decision bị chậm, trạng thái không thống nhất | Tách Scribe, Comms, Verification và Action Owner |
| Mỗi nhóm nói “đang tìm root cause” | Không có đầu ra kiểm chứng được | Charter hóa câu hỏi/giả thuyết/phép thử |
| Các nhóm báo “xong” nhưng board không đổi | Không biết action thật đã hoàn tất | Trạng thái có evidence, timestamp và người xác nhận |
| IC nhận bốn proposals không có safety | Quyết định theo cảm tính | TL dùng một mẫu option/risk/owner/verification |
| Có nhiều yêu cầu đọc raw evidence trên main | Tăng rủi ro dữ liệu | E refs và kênh hạn chế theo quyền |
| Phòng incident không có nhịp cập nhật | Người mới hỏi lại liên tục | Command brief pinned, review cadence và bản handoff |

Đừng ép tất cả workstream leads dự một cuộc họp kéo dài liên tục nếu họ cần thực hiện truy vấn. Có thể cho họ gửi **update ngắn dạng chuẩn**, chỉ gọi khi có quyết định hoặc blocker.

### 15.4. Một *status broadcast* không phải lúc nào cũng là *decision meeting*

Nếu IC chỉ cần công bố “đã tắt flag, đang đo kết quả” thì không cần một cuộc họp tranh luận. Khi có quyết định rủi ro cao, cần đúng người:

- Người có quyền/phạm vi phê duyệt.
- Chủ sở hữu tài nguyên.
- Người hiểu rủi ro dữ liệu/nghiệp vụ.
- Người chịu trách nhiệm thực hiện.
- Người xác minh và Scribe.

**Đúng người đúng thời điểm** giúp giảm tải và tránh kêu gọi “all hands” bất cứ khi nào có một câu hỏi.

## 16. Handoff, kết thúc workstream và chuyển việc sang hậu kiểm

Một team có thể không còn cần tham gia khẩn sau khi phương án đã ổn định, nhưng **không có nghĩa công việc của họ tự biến mất**. Tương tự, đổi ca không có nghĩa “tất cả owner giữ nguyên” nếu người cũ không còn online.

### 16.1. Handoff workstream có ACK

Khi chuyển trách nhiệm từ Lead A sang Lead B:

1. Lead A tóm objective, scope, trạng thái, facts/hypotheses, evidence IDs.
2. Xác định actions đang chạy/đang chờ, thay đổi nào bị giữ và vì sao.
3. Ghi blockers, dependencies, approvals còn cần, những dữ liệu sắp hết retention.
4. Lead B xác nhận đã nhận, có quyền truy cập cần thiết và đã hiểu stop conditions.
5. TL/IC công bố Lead B là đầu mối từ thời điểm UTC nào; Scribe đổi assignment.
6. Lead A rời kênh active hoặc hỗ trợ chuyển giao theo yêu cầu, tránh hai lead cùng ban chỉ thị.

### 16.2. Mẫu workstream handoff

~~~text
[WORKSTREAM HANDOFF]
Incident: INC-20261014-214
WS: WS-DEPENDENCY
Outgoing lead: Network Lead (shift A)
Incoming lead: Network Lead (shift B)
Effective transfer: 2026-10-14T11:47:00Z

OBJECTIVE:
  Validate provider routing and monitor post-failover checkout health.

STATUS:
  A02 completed: route Q handling 10% C1; revision r-21.
  E20: checkout success improved on measured sample, coverage limited.
  P01 binary rollback ON_HOLD due to unresolved schema risk.
  DEP-01: provider capacity Q still under review.
  U02: provider root cause not confirmed.

NEXT:
  Recheck route traffic split, target saturation, 5xx/business success.
  Report to Technical Lead at 11:55 UTC.
  Stop condition: provider Q overload or data consistency alert.

ACCESS / SOURCE:
  Dashboard and restricted evidence refs available to approved role.

Incoming ACK: YES
Notified: Technical Lead, IC and Scribe
~~~

Nếu người nhận chưa có quyền hoặc không thể mở evidence, **handoff chưa thể coi là hoàn tất**. Dùng backup hoặc cơ chế cấp quyền theo policy; không nhờ họ dùng tài khoản của người trực cũ.

### 16.3. Điều kiện kết thúc một workstream

| Câu hỏi trước release | Yêu cầu |
| --- | --- |
| Objective đã hoàn thành chưa? | Có deliverable/E ID hoặc lý do giới hạn |
| Có production action đang chạy không? | Có owner tiếp nhận, không release người duy nhất biết trạng thái |
| Có unknown/blocker liên quan người dùng không? | Đã giao owner và thời gian review; rủi ro P0 đã được IC đánh giá |
| Còn thao tác tạm cần dọn dẹp không? | Có ticket/runbook, rollback/cleanup owner và điều kiện |
| Cần theo dõi liên tục không? | Monitoring/dashboard và contact mới rõ |
| Evidence sắp hết retention? | Owner đánh giá nguồn và quy trình preservation hợp lệ |
| Đối tác/khách hàng chờ thông tin? | Liaison và Comms có mốc cập nhật/đường liên hệ |
| Có rủi ro tái phát? | Re-escalation trigger/backup contact được ghi |

Có thể đánh dấu `COMPLETE` cho workstream “đối chiếu flag exposure” dù root cause chưa biết, nếu đầu ra là bảng dữ liệu đã có scope. Nhưng không được đánh dấu “Payments reconciliation complete” khi còn giao dịch pending chưa có owner.

### 16.4. Phân biệt release khỏi war room và đóng ticket

- **Workstream RELEASED:** lead không còn tham gia nhịp khẩn, nhưng có thể còn trách nhiệm monitoring và hậu kiểm.
- **Action COMPLETED:** thao tác hoặc deliverable thực tế hoàn tất theo tiêu chí.
- **Unknown CLOSED:** câu hỏi đã được trả lời đúng phạm vi hoặc giới hạn được chấp nhận có thẩm quyền.
- **Incident RESOLVED:** tiêu chí phục hồi và closure theo policy của tổ chức đã đạt.
- **Postmortem APPROVED:** phân tích và action items được review, không đồng nghĩa mọi action đã triển khai.

Không gộp các trạng thái này vào một nhãn “DONE”. Một quá trình khôi phục có thể hoàn tất trước khi root cause được xác nhận; điều này không cho phép bỏ các nhiệm vụ đối soát dữ liệu hoặc security đang mở.

### 16.5. Postmortem không đổ lỗi: xem cấu trúc báo cáo như một hệ thống

Những câu hỏi hữu ích:

- Workstreams có được lập theo triệu chứng/câu hỏi hay chỉ theo tên phòng ban?
- Có task nào không có owner, hoặc hai workstreams cùng tin mình là owner?
- Đường escalation có cho phép báo rủi ro P0 trực tiếp mà không bị kẹt tầng trung gian?
- TL có kịp tổng hợp options trước khi IC ra quyết định?
- Báo cáo có tách observation, hypothesis, proposal, action và verification không?
- Scribe có ghi những hành động ở subchannel không? Công cụ có giúp đồng bộ?
- Chính sách quyền có khiến team phải dùng tài khoản chia sẻ hoặc bỏ lỡ log TTL?
- Handoff có ACK và timestamp không? Công việc bị quên khi đổi ca ở đâu?
- Ai chịu trách nhiệm các thông điệp mâu thuẫn khi Support và SRE nhìn khác nhau?
- Có quy trình nào tạo tiếng ồn không cần thiết hoặc trì hoãn giảm thiểu an toàn?

Mục tiêu là tìm **điều kiện hệ thống, tooling, đào tạo, ủy quyền và thiết kế giao tiếp** để cải tiến. Không biến báo cáo thành bằng chứng một cá nhân “chậm” khi kênh, quyền và công cụ không đáp ứng nhu cầu.

## 17. Những lỗi thường gặp và biện pháp khắc phục

| Lỗi vận hành | Dấu hiệu/hệ quả | Cách sửa |
| --- | --- | --- |
| Tạo workstream theo tên tất cả phòng ban | Nhiều nhóm không biết cần làm gì | Từ mục tiêu incident → câu hỏi → đầu ra → team cần thiết |
| Một workstream chứa mọi việc “Technical” | TL bị quá tải, bỏ sót dữ liệu | Tách nhánh theo quyền/rủi ro và deliverable |
| Hai lead cùng accountable cho một deliverable | Cả hai tưởng người kia báo | Một lead nhận status, contributors/reviewers rõ |
| IC tự xem mọi log và tự viết thông báo | Command chậm, đánh rơi rủi ro mới | Scribe/Comms/Verification/Technical Lead |
| Giao việc bằng tag tên nhưng không có ACK | Không ai chắc người nhận đã nhận nhiệm vụ | Assignment, next update, backup escalation |
| “Đang xử lý” không ghi nguồn hoặc việc tiếp | Status không giúp quyết định | Facts changed, blocker, next action, evidence |
| Báo “root cause là release” từ tương quan | Hướng điều tra lệch, thông báo sai | HYPOTHESIS và test phân biệt, evidence ủng hộ/phản bác |
| Đề xuất bị hiểu thành lệnh | Thay production chưa có approval | P/D/A/E IDs và quyền rõ |
| Action “đã xong” nhưng không có verification | Báo phục hồi sớm | Mốc action và kết quả user journey riêng |
| Chỉ gửi kết quả trong subchannel | IC quyết định bằng dữ liệu cũ | Liaison bắt buộc tóm tắt về main/source of truth |
| Mọi tin đều tag IC “urgent” | Mất tín hiệu rủi ro thật | Định nghĩa interrupt now vs normal status |
| Chờ đủ nhịp báo cáo khi data integrity đang nguy hiểm | Hành động cứu dữ liệu chậm | Escalation ngay theo policy, đồng thời báo lead |
| Không có dependency board | Hai team chờ nhau vô thời hạn | Ghi điều kiện cụ thể, nguồn cung cấp, review time |
| Hai nhóm đổi traffic và flag cùng lúc | Khó biết tác động, có nguy cơ dữ liệu | Action board, trình tự/stop conditions, owner |
| Dùng một người làm thực thi và verifier duy nhất | Dễ bỏ sót tác động khác scope | Phân vai Verification độc lập khi có thể |
| Đưa raw customer/credential vào status | Lộ PII/secret, phân quyền sai | Sanitized summary + restricted evidence refs |
| Mời provider vào full war room | Tiết lộ hệ thống/khách hàng ngoài hợp đồng | External Liaison, kênh chia sẻ riêng |
| IC thay security authority | Quyết định vượt thẩm quyền, rủi ro bảo mật | Track chuyên trách + điều phối production liên quan |
| Đổi ca không xác nhận handoff | Hai đầu mối song song hoặc không owner | ACK, UTC chuyển giao, quyền và action list |
| Release lead khi action đang chạy | Mất người chịu trách nhiệm stop/rollback | Bàn giao action/monitoring owner trước release |
| Đóng workstream vì dashboard “xanh” | Bỏ sót retry/backlog/data effects | Success criteria đủ user journey và dữ liệu |
| Chấm điểm nhóm qua số lượng tin nhắn | Khuyến khích báo nhiều nhưng ít giá trị | Đo clarity, decision latency, actionable updates |
| Trừng phạt người nêu giả thuyết sai | Giảm báo cáo rủi ro/cảnh báo sớm | Blameless review dựa trên evidence tại thời điểm |

## 18. Bài tập thực hành: dựng nhóm và đường báo cáo

### 18.1. Tình huống A — login sự cố đa nhóm

Giả sử prod/sg gặp tăng lỗi `POST /login`, impact start đang được kiểm tra. Đây là dữ kiện **hư cấu**:

~~~text
09:00 UTC | Synthetic login sg fail; dashboard 5xx chưa đủ mẫu.
09:03 UTC | Support nhận 15 tickets người dùng bị đăng xuất lặp.
09:05 UTC | App Lead nghi feature flag new-auth-flow có liên quan.
09:07 UTC | Network thấy dependency timeout tới identity provider.
09:08 UTC | Platform thấy một node vừa bị thay, previous log có nguy cơ mất.
09:10 UTC | Security thấy một trace export có thể chứa session cookie.
09:12 UTC | IC kích hoạt major mode theo policy giả định.
09:15 UTC | App đề xuất tắt flag; Network đề xuất đổi route; Data muốn
          kiểm tra session state trước khi thao tác.
09:17 UTC | Login 5xx aggregate giảm, nhưng login attempts giảm 40%.
~~~

**Nhiệm vụ:**

1. Xác định ít nhất **năm workstreams**; chọn objective, lead, report_to, evidence, success criteria và cadence.
2. Thiết kế đường báo cáo đối với kỹ sư đang ở subthread, workstream lead, TL, IC, Scribe, Comms và Security.
3. Lập hai **dependency IDs** giữa App/Network/Security/Data và nêu ai tháo gỡ.
4. Viết bản status của WS-IMPACT khi RPS giảm 40%; tránh kết luận người dùng đã phục hồi.
5. Ghi proposal cho tắt flag và đổi route; giải thích vì sao cả hai chưa được thực hiện đồng thời.
6. Đề xuất giao thức escalation ngay nếu session data có dấu hiệu sai hoặc token thật bị lộ.
7. Cho biết những phép kiểm tra tối thiểu trước de-escalation và những unknowns cần owner sau đó.

### 18.2. Đáp án gợi ý A: Workstream Board

| WS | Lead | Báo cáo | Đầu ra và phạm vi |
| --- | --- | --- | --- |
| WS-IMPACT | SRE Lead | IC/TL | Error count, login attempts, successful sessions, region/cohort và nguồn |
| WS-APP | Auth App Lead | TL | Actual flag evaluation, runtime version và lỗi theo cohort |
| WS-DEPENDENCY | Network/Integration Lead | TL | Timeout/route của identity provider, capacity và option |
| WS-PLATFORM | Platform Lead | TL | Pod/node events, log availability, capacity và tác động replacement |
| WS-SESSION | Auth Data Lead | IC/TL | Session consistency, reauth loops, risk khi tắt flag/chuyển route |
| WS-VERIFY | Verification Owner | IC | Synthetic multi-region, login success, session refresh, RPS |
| WS-SECURITY | Security Lead | Security track + IC liaison | Credential assessment và hành động đúng quyền |
| WS-COMMS | Communications Lead | IC | Status đã rà soát và thời điểm cập nhật |
| WS-SCRIBE | Scribe | IC | E/D/A/U refs, timeline, charter và board |

Với đội nhỏ, WS-APP và WS-SESSION có thể chia một Lead nếu năng lực/phạm vi cho phép, nhưng **không làm mất responsibility đối với session correctness**. Không buộc Security chia sẻ raw cookie cho mọi lead.

### 18.3. Đáp án gợi ý A: status và dependency

**WS-IMPACT tại 09:17:**

> “E09 cho thấy tỷ lệ lỗi tổng thể giảm, đồng thời số lần login attempts giảm khoảng 40% so với baseline trong cùng phép đo. Chưa xác nhận đây là sự phục hồi người dùng; có thể traffic bị chuyển, client ngừng retry hoặc mất telemetry. SRE sẽ đối chiếu edge attempts, success sessions, region split và synthetic ở nhiều điểm; mốc review tiếp theo do IC xác nhận. Không đề xuất de-escalation chỉ từ error rate.”

**Hai dependency:**

- `DEP-A`: Network Lead cần Auth Data Lead xác nhận session continuity/fallback khi đổi route; đầu ra là safety assessment, **không phải lệnh đổi route**.
- `DEP-B`: Auth App Lead cần Feature Owner và Platform cung cấp actual flag evaluations/runtime version trong cohort lỗi trước khi đưa proposal có phạm vi.
- Có thể thêm `DEP-C`: Security Lead cần Credential Owner đánh giá token còn hiệu lực và phương án revoke/rotate, liên kết IC để tránh outage thứ cấp.

**Đề xuất thay đổi:** tắt flag và đổi route cùng lúc có thể làm cả hai số liệu/điều kiện thay đổi, khó quy tác động, tăng rủi ro session fallback. TL trình option/risk/stop criteria; IC và approvers chọn thứ tự/cỡ thử, Verification Owner giám sát.

### 18.4. Tình huống B — báo cáo mâu thuẫn giữa các nhóm

Trong một incident giả định, các bản cập nhật:

- WS-NET: “Route Q hoạt động, traffic shift job SUCCESS”.
- WS-APP: “5xx source region đã về 0”.
- WS-VERIFY: “Synthetic end-to-end tại route đích vẫn thất bại”.
- WS-DATA: “Queue retry tăng; còn giao dịch pending”.
- Comms dự kiến đăng “dịch vụ đã hoạt động bình thường”.

Yêu cầu:

1. Ai cần phản hồi IC **ngay**, ai cần tiếp tục đo nguồn?
2. Có thể dùng job SUCCESS làm evidence của user recovery không?
3. Soạn **command brief 4–6 câu** thống nhất các kết quả không mâu thuẫn về phạm vi.
4. Nêu decision liên quan Communications Lead và mốc next update.
5. Xác định workstream nào còn cần active để tránh premature release.

**Đáp án gợi ý:** WS-VERIFY phải báo IC ngay vì synthetic route đích fail; WS-DATA nêu rủi ro backlog/transaction correctness. Job SUCCESS chỉ nói về action, không bảo đảm actual serving hoặc end-to-end outcome. IC giữ major response theo tiêu chí của bài tập, yêu cầu kiểm tra traffic nguồn/đích, business success, queue và session/data state; Comms dùng bản đã duyệt phản ánh sự thật và chưa tuyên bố phục hồi.

Mẫu brief:

> “Biện pháp chuyển tuyến đã được công cụ báo hoàn tất, nhưng chưa có bằng chứng xác nhận khôi phục trải nghiệm checkout toàn bộ. Tỷ lệ 5xx tại vùng nguồn giảm đồng thời với thay đổi traffic, trong khi synthetic tại tuyến đích còn thất bại và retry queue vẫn tăng. Verification và Data Leads đang kiểm tra đường đích, giao dịch tồn đọng và tính nhất quán theo scope. IC chưa chốt de-escalation; Communications Lead sẽ cập nhật trạng thái đang xử lý và mốc tiếp theo, không tuyên bố dịch vụ bình thường.”

### 18.5. Tình huống C — bàn giao luồng và IC

Major incident kéo dài qua ca. WS-DATA Lead cũ nghỉ ca; IC hiện tại cũng sẽ chuyển quyền, nhưng action A12 đối soát còn chạy. Hãy tạo hai báo cáo:

1. **Workstream handoff**: state, E/U/A IDs, credentials/permissions phù hợp, owner mới ACK, review time, action stop criteria.
2. **IC handoff**: severity/mode, impact, workstream board, mọi quyết định chưa chốt, action production running/on hold, stakeholder update, người nhận ACK và mốc chuyển quyền UTC.

Chỉ được ghi “handoff complete” sau khi người mới **xác nhận trách nhiệm và khả năng tiếp tục công việc**. Không để hai IC ra chỉ thị song song. Nếu IC cũ quay lại sau khi backup đã tiếp nhận, phải bàn giao theo quy trình thay vì tự quay lại chỉ huy.

### 18.6. Thước đo tự đánh giá

Một bài làm đạt khi:

1. Các workstreams xuất phát từ mục tiêu recovery, không thuần tên phòng ban.
2. Mỗi đầu ra chính có một accountable lead và đường báo cáo rõ.
3. Có charter/task board, ACK, trạng thái, evidence và next update.
4. Biết khi nào báo cáo thường lệ, khi nào escalation rủi ro trực tiếp IC.
5. Tách proposal, decision, action và verification với ID, owner và timestamp.
6. Không nhầm giảm 5xx khi RPS giảm với người dùng đã phục hồi.
7. Có dependency board ngăn chờ vòng tròn và production actions chồng chéo.
8. Có ranh giới quyền giữa IC, Service Owner, Data/Security và đối tác.
9. Handoff có người nhận, mốc và quyền hợp lệ, không có hai người chịu trách nhiệm chính song song.
10. Postmortem tìm lỗi thiết kế điều phối/observability/runbook thay vì quy lỗi cá nhân.

## 19. Mẫu runbook và checklist cuối bài

### 19.1. Runbook “Workstreams & reporting lines”

~~~markdown
# Major incident — workstream setup and reporting

## A. Incident command
- Incident ID / severity / response mode / declared at UTC:
- Critical user journey and current impact:
- IC / Deputy / Technical Lead / Scribe / Verification / Comms:
- Main incident channel and source-of-truth document:
- Security/privacy/partner coordination boundaries:
- Next command checkpoint and next stakeholder update:

## B. Workstream inventory
| WS ID | Objective | Accountable lead | Report to | Scope | Deliverable | Update at UTC | State |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WS-IMPACT | ... | ... | IC | ... | E... | ... | ... |
| WS-APP | ... | ... | TL | ... | E... | ... | ... |
| WS-DATA | ... | ... | IC/TL | ... | E... | ... | ... |

- Each lead acknowledged assignment?:
- Contributors and standby experts:
- Who may perform read-only checks and who may change production?:
- Approval references and data-access constraints:

## C. Reporting protocol
- Normal workstream update cadence:
- Immediate escalation triggers:
- Status fields: facts/E IDs, hypothesis, blockers, action, decision needed, next update:
- Liaison from subchannels/provider/security:
- Where are status and decisions recorded?:
- Who compiles technical proposals into one command brief?:

## D. Dependencies and actions
| Dependency ID | Needs | Supplier | Deliverable | State | Escalation owner |
| --- | --- | --- | --- | --- | --- |
| DEP-01 | ... | ... | ... | ... | ... |
- Proposed changes (P IDs) and concurrency conflicts:
- Decision/approval IDs with owner and scope:
- Action IDs and started/completed UTC:
- Stop/backout criteria:
- Verification Owner, SLI/business/data checks:

## E. Command status
- Current scope, request volume, user impact and confidence:
- Latest material change:
- Top unknowns, data/security risks:
- Workstreams BLOCKED / WAITING_EXTERNAL:
- Active production actions, approved but not started, on hold:
- Next decision / next comms update:

## F. Handoff and release
- Outgoing/incoming lead; handoff ACK and effective UTC:
- Open tasks, action stop conditions and evidence refs:
- Current access entitlements and data retention risks:
- Workstreams RELEASED and standby contacts:
- Monitoring owner and re-escalation trigger:
- Postmortem owner, remaining U IDs, action items:
~~~

Đây là mẫu quản trị công việc, **không tự thực thi thay đổi, cấp quyền, đặt retention hay phát thông báo**. Cần điền bằng thông tin và policy thật của hệ thống, không chép credential/PII vào tài liệu phối hợp rộng.

### 19.2. Checklist “thiết lập nhóm”

- **Mục tiêu:** Đã nêu tác động người dùng và kết quả phục hồi cần đạt?
- **Phân rã:** Những câu hỏi về impact, dependency, data integrity, mitigation, verification và communications có owner?
- **Ranh giới:** Workstreams có mục tiêu/đầu ra khác nhau, tránh trùng hoặc bỏ sót?
- **Người chịu trách nhiệm:** Mỗi luồng có một accountable lead, contributor và reviewer khi cần?
- **Thẩm quyền:** Điều tra read-only khác production change; các approval đúng role?
- **ACK:** Người nhận đã xác nhận assignment, access, scope và mốc cập nhật?
- **Liaison:** Subchannels, security track, vendor và business teams có đường đưa thông tin về main?
- **Đầu ra:** Có Evidence ID, proposal, decision hoặc verification cụ thể, không chỉ “đang xử lý”?

### 19.3. Checklist “đường báo cáo và điều phối”

- **Một đầu mối toàn incident:** IC hiện tại được công bố và có backup/escalation?
- **TL tổng hợp:** Những nhánh kỹ thuật có đầu mối tổng hợp không?
- **Scribe:** Timeline, charter, board, E/D/A/U IDs có cập nhật?
- **Cadence:** Ai báo cho ai, khi nào, và khi có rủi ro khẩn thì báo ngay thế nào?
- **Evidence:** Mỗi observation có source/scope/UTC, không biến hypothesis thành fact?
- **Phụ thuộc:** Có dependency board, tình trạng blocker và người tháo gỡ?
- **Production changes:** Có P/D/A riêng, action owner và kiểm soát thao tác chồng chéo?
- **Closed-loop:** Quyết định rủi ro cao có người nhắc lại scope, báo hoàn tất và Verification Owner?
- **Privacy:** Raw data có ACL, không lộ token/customer data trong main và Comms?
- **Stakeholder status:** Nội dung đã được duyệt, có next update thay vì ETA không căn cứ?
- **Recovery:** Đã kiểm tra error/traffic, synthetic, business outcomes, queue và data consistency?
- **Handoff:** Owner mới ACK, quyền hợp lệ, mốc UTC và hành động đang chạy được biết rõ?
- **Release:** Workstream chỉ release sau khi có deliverable hoặc người nhận tiếp công việc; unknowns có owner?

**Ghi nhớ:** Thiết lập nhóm công việc trong một major incident không phải thêm càng nhiều người vào cuộc gọi càng tốt. Đó là việc biến mục tiêu phục hồi thành **những câu hỏi, quyền hạn, đầu ra và đường báo cáo có thể vận hành**. Mỗi workstream cần một lead accountable; Technical Lead tổng hợp kỹ thuật; IC giữ quyết định chung và nhịp ưu tiên; Scribe giữ sự thật và lịch sử; Verification Owner chứng minh người dùng đã phục hồi; Comms phát thông tin đúng phạm vi. Khi báo cáo ngắn, đúng nguồn và đúng người nhận, các chuyên gia được tự chủ trong việc đã được giao mà không tạo thay đổi xung đột. Khi gặp điều chưa biết, ghi giới hạn và việc tiếp theo. Khi đổi ca hay hạ chế độ, bàn giao đầy đủ. Đây là nền tảng cho Incident Command hiệu quả, postmortem không đổ lỗi và cải tiến runbook qua mỗi lần diễn tập.



