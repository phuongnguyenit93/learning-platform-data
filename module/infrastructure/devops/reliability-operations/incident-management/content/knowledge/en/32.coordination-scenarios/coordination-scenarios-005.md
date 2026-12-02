# Biện pháp giảm thiểu có hiệu quả nhưng gây rủi ro dữ liệu

## Mục tiêu thực hành

Bài tập tabletop này đặt nhóm Incident Response vào tình huống một biện pháp giảm tải đã làm API phục hồi nhanh, nhưng đồng thời để lại nguy cơ mất tính nhất quán và side effect trùng lặp trong payment retry queue.

Sau bài tập, người học có thể:

- Điều phối quyết định khi mục tiêu phục hồi availability xung đột với tính đúng đắn của dữ liệu/giao dịch.
- Phân biệt service impact đã được giảm thiểu với business/data impact chưa được giải quyết.
- Xây dựng bức tranh chung từ gateway, worker dispatch journal, provider ledger, local operation ledger và queue.
- Phân loại record thành chưa dispatch, outcome đã xác nhận, outcome trễ và UNKNOWN; tránh replay mù.
- Thiết lập Incident Command, quyền quyết định, owner và nhịp phối hợp giữa Operations, Payments, Data, Business, Support và Communications.
- Chọn cách xử lý theo từng cohort với idempotency, deduplication, quarantine, reconciliation và giới hạn tốc độ.
- Truyền thông chính xác về trạng thái service và trạng thái payment; không gọi timeout là thất bại hoặc success.
- Ghi decision log, residual risk, handoff và điều kiện RESOLVED/CLOSED cho **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Tình huống

Bạn đang tham gia xử lý một incident SEV2 giả định tại Payment Orchestration Service. Retry worker liên tục gửi lại các payment operations sau timeout. Retry amplification làm DB pool contention tăng, kéo theo API timeout và ảnh hưởng checkout.

Incident Commander (IC) phê duyệt hai biện pháp giảm tải:
1. Pause retry consumer để ngăn worker tiếp tục tạo tải.
2. Giảm worker concurrency từ 80 xuống 20.

Sau khi hai biện pháp có hiệu lực, API error rate giảm mạnh và latency trở lại ngưỡng mục tiêu. Tuy nhiên, khi rà soát queue, nhóm phát hiện 240 retry records đang chờ hoặc ở trạng thái không chắc chắn. Một phần có thể đã được provider capture nhưng local ledger chưa cập nhật; một phần chưa được gửi; một phần thiếu idempotency/correlation evidence.

Operations muốn resume toàn bộ queue để giải phóng backlog. Payment/Data owner phản đối vì replay sai có thể tạo duplicate capture. Business muốn biết đơn hàng nào đã thanh toán. Support cần câu trả lời cho khách hàng. IC phải điều phối quyết định mà không để mục tiêu availability che lấp rủi ro dữ liệu.

**Thử thách cốt lõi:** biện pháp mitigation đã có hiệu quả với service availability, nhưng trạng thái business outcome chưa rõ. Nhóm phải giữ API ổn định trong khi xác minh và xử lý từng nhóm record có bằng chứng phù hợp.

> **Dữ liệu đào tạo:** service, thời gian, số liệu, threshold, vai trò và policy trong bài đều giả định. Không dùng các con số này làm production threshold hoặc hướng dẫn replay thực tế. Mọi hành động có side effect phải theo runbook, authorization và policy của tổ chức.

## 2. Quy tắc làm việc của tabletop

- Đây là tình huống giả lập; không chạy command hoặc thao tác trên production.
- Người tham gia chỉ ra quyết định và evidence cần có; facilitator cung cấp dữ kiện theo từng inject.
- Không suy diễn payment outcome từ HTTP status hoặc timeout.
- Không replay hàng loạt khi chưa có idempotency key và final state đáng tin.
- Mọi quyết định có rủi ro dữ liệu phải có owner nghiệp vụ/kỹ thuật phù hợp.
- Khi evidence thiếu hoặc mâu thuẫn, ghi UNKNOWN/HOLD và chỉ rõ ai sẽ xác minh tiếp.
- Availability và data correctness là hai recovery tracks có thể có trạng thái khác nhau.
- Bất kỳ người tham gia nào cũng có thể yêu cầu PAUSE EXERCISE nếu phát hiện nội dung không nhất quán hoặc rủi ro vượt giả định.

## 3. Incident packet

### 3.1. Timeline ban đầu

| Thời điểm ICT | Sự kiện |
| --- | --- |
| 09:00 | Retry worker bắt đầu tăng retry rate; DB pool wait tăng |
| 09:04 | Payment API timeout tăng tại region A |
| 09:07 | Alert kích hoạt; checkout error ratio vượt ngưỡng |
| 09:10 | IC nhận điều phối, mở incident SEV2 |
| 09:14 | Operations xác nhận retry amplification và DB pool contention |
| 09:18 | IC phê duyệt pause retry consumer và giảm concurrency 80 xuống 20 |
| 09:24 | Desired/effective worker state hội tụ; mitigation có hiệu lực trên toàn scope |
| 09:30 | Payment API error ratio giảm xuống dưới ngưỡng; latency cải thiện |
| 09:35 | Queue snapshot phát hiện 240 retry records |
| 09:40 | Dispatch journal và provider/local ledger có các trạng thái chưa đồng nhất |
| 09:45 | Operations đề xuất resume toàn bộ queue |
| 09:48 | Payment Data owner yêu cầu HOLD replay cho tới khi đối soát |
| 09:50 | Business hỏi số đơn hàng đã capture và có cần customer retry không |

### 3.2. Service signals sau mitigation

Cửa sổ 5 phút, scope payment API region A:

| Metric | Trước mitigation | Sau mitigation | Ngưỡng giả định |
| --- | ---: | ---: | ---: |
| API 5xx/timeout ratio | 12,0% | 0,8% | Dưới 1,0% |
| p99 latency | 2.100 ms | 610 ms | Dưới 700 ms |
| DB pool wait p95 | 145 ms | 42 ms | Dưới 50 ms |
| Worker concurrency | 80 | 20 | Baseline bình thường 80 |
| Retry consumer | Active | Paused | Chỉ resume có kiểm soát |

Telemetry trong bảng được xác nhận fresh và đủ sample cho scope giả định. Đây là bằng chứng mitigation giảm tải và API signals đã phục hồi trong điều kiện concurrency 20.

**Chưa được kết luận:** toàn bộ payment operations đã hoàn tất, queue an toàn để replay, hoặc business impact đã được giải quyết.

### 3.3. Queue snapshot lúc 09:40

Có 240 retry records trong snapshot:

| Nhóm record | Số lượng | Evidence hiện có | Rủi ro |
| --- | ---: | --- | --- |
| A. Chưa dispatch | 190 | Dispatch journal cho thấy chưa có provider call; có operation ID và idempotency key hợp lệ | Có thể xử lý sau khi kiểm tra order state và replay policy |
| B. Outcome/ack không rõ | 32 | Provider call đã bắt đầu; response, local commit hoặc consumer ack không đầy đủ | Có thể đã capture; replay mù có thể tạo duplicate |
| C. Thiếu correlation | 18 | Legacy records thiếu idempotency key hoặc stable operation ID | Không thể deduplicate/replay an toàn chỉ từ queue payload |
| **Tổng** | **240 records** | Queue record count, không phải customer count | Cần phân loại trước khi hành động |

Không gọi 240 records là 240 khách hàng hoặc 240 giao dịch duy nhất. Nhóm C có thể chứa record trùng hoặc không đủ dữ kiện để xác định logical operation.

### 3.4. Evidence ban đầu

- Gateway logs xác nhận API timeout và retry pattern.
- Worker dispatch journal có thể chứng minh một số records chưa được gửi tới provider.
- Provider ledger là nguồn có thẩm quyền cho capture/refund final state.
- Local payment ledger phản ánh trạng thái nội bộ, nhưng có thể cập nhật trễ.
- Queue record không đủ để xác nhận payment outcome.
- Có 18 legacy records thiếu stable idempotency/correlation key.
- Chưa có bằng chứng duplicate capture, nhưng coverage chưa đủ để kết luận không có.

## 4. Mục tiêu điều phối và các quyết định phải đưa ra

Nhóm cần trả lời theo thứ tự:

1. Ai đang là IC và ai có quyền quyết định về service mitigation?
2. Ai là owner của payment final state, data correctness và financial exposure?
3. Có giữ retry consumer ở trạng thái PAUSED không?
4. 240 records được phân nhóm thế nào; nguồn nào có thẩm quyền cho mỗi kết luận?
5. Nhóm nào có thể xử lý an toàn, nhóm nào phải quarantine?
6. Có thể khôi phục worker concurrency hay phải giữ cap 20?
7. Business/Support được phép nói gì với khách hàng?
8. Khi nào service có thể được ghi nhận MITIGATED/RECOVERED trong khi data track còn mở?
9. Điều kiện nào cho phép RESOLVED/CLOSED hoặc chuyển phần data risk sang incident liên kết?
10. Ai chịu trách nhiệm từng residual, deadline và next update?

Không cần một quyết định duy nhất cho cả 240 records. Phải có quyết định theo cohort, bằng chứng, owner và điều kiện tiếp tục.

## 5. Vai trò và quyền quyết định

### 5.1. Vai trò tham gia

| Vai trò | Trách nhiệm chính | Quyền/quyết định |
| --- | --- | --- |
| Incident Commander | Điều phối incident, scope, priorities, status và nhịp cập nhật | Quyết định incident state; phê duyệt phối hợp mitigation theo policy |
| Operations Lead | Worker, queue, concurrency, runtime state và service metrics | Đề xuất/thi hành action đã duyệt; xác nhận effective state |
| Payment Domain Owner | Payment lifecycle và provider integration | Xác nhận logic payment, retry eligibility và business outcome |
| Data/DB Owner | Ledger, transaction boundaries, consistency và reconciliation | Xác nhận data evidence, query safety và integrity gates |
| Provider Liaison | Thu thập provider references/ledger/status | Điều phối xác minh provider qua kênh được duyệt |
| Business/Product Owner | Order lifecycle, customer/business priority | Chấp nhận business handling và quyết định theo policy |
| Communications Lead | Internal/stakeholder/customer-facing wording | Phát hành thông tin theo phê duyệt và source of truth |
| Support Lead | Customer cases và hướng dẫn support | Nhận residual, quản lý follow-up |
| Scribe | Timeline, decision log, evidence và owner | Giữ incident record nhất quán |
| Security/Finance (khi cần) | Data exposure, financial classification | Review theo phạm vi và thẩm quyền chuyên môn |

### 5.2. Ma trận quyết định

| Quyết định | Người chịu trách nhiệm | Người cần tham vấn |
| --- | --- | --- |
| Giữ/tăng/giảm worker concurrency | IC theo đề xuất Operations | Payment, DB, capacity owner |
| Resume retry consumer | IC phê duyệt theo policy sau khi Payment/Data gates đạt | Payment Domain, Data/DB, Operations |
| Phân loại provider final state | Payment Domain/Provider Liaison | Data/DB |
| Chạy reconciliation query | Data/DB owner theo quyền truy cập | Payment Domain, Security nếu có PII |
| Retry một payment operation | Payment owner theo policy và idempotency evidence | Business, Operations |
| Thông báo customer impact | Communications theo nội dung Business/Payment duyệt | IC, Support, Legal/Privacy khi cần |
| Resolve incident | IC sau khi các owner xác nhận recovery gates | Service, Payment, Business owners |
| Chấp nhận residual data risk | Risk owner có thẩm quyền theo policy | IC, Data, Business, Finance/Security tùy loại risk |

IC điều phối và ra quyết định incident theo policy; IC không tự thay thế thẩm quyền xác nhận payment ledger, kế toán hoặc security.

### 5.3. Thiết lập một source of truth

IC chỉ định:
- Incident channel làm nơi điều phối.
- Incident record làm source of truth cho timeline, status và decisions.
- Một scribe cập nhật record.
- Một danh sách evidence links có phân quyền.
- Một nhịp update, ví dụ 15 phút hoặc khi có thay đổi trọng yếu.
- Một format ngắn: fact, impact, decision, owner, next update.

Không để Operations, Payment và Business công bố ba trạng thái khác nhau từ ba bảng tính riêng.

## 6. Phân tích rủi ro dữ liệu của mitigation

### 6.1. Vì sao pause consumer làm API khỏe hơn nhưng data risk tăng?

Pause retry consumer giảm số worker cạnh tranh DB connection và ngăn retry storm. Đây là mitigation hợp lý cho availability.

Nhưng pause consumer không tự giải quyết:
- Request đã được gửi tới provider nhưng response bị timeout.
- Provider đã capture nhưng local transaction chưa commit.
- Local transaction đã commit nhưng queue ack chưa được ghi.
- Message được redeliver sau khi lease hết hạn.
- Retry record thiếu idempotency key.
- Event đến sai thứ tự hoặc duplicate.
- Order đã bị cancel trong lúc payment outcome còn pending.

Do đó, queue backlog có thể chứa cả công việc chưa làm và công việc đã tạo side effect. Một retry consumer không thể phân biệt an toàn nếu chỉ nhìn trạng thái message.

### 6.2. Failure mode cần nhận diện

| Failure mode | Điều có thể xảy ra | Bằng chứng cần |
| --- | --- | --- |
| Provider success, local timeout | Provider capture nhưng local state vẫn PENDING | Provider reference/ledger và local operation ID |
| Local commit, ack lost | Payment state đã cập nhật nhưng message vẫn được redeliver | Transaction journal, ack/offset record |
| Provider timeout, outcome unknown | Không biết provider đã nhận hay chưa | Provider lookup/settlement |
| Missing idempotency key | Không thể bảo đảm retry không tạo side effect trùng | Legacy mapping, order/provider reference |
| Duplicate queue record | Nhiều record đại diện cùng operation | Stable key và dedup query |
| Out-of-order event | State mới bị ghi đè bởi event cũ | Event sequence/version |
| Order canceled while paused | Payment retry có thể chạy cho order không còn hợp lệ | Order lifecycle/audit |
| Resume all at once | Retry burst gây DB/provider overload | Rate, concurrency, quota và capacity |

### 6.3. Ba nguyên tắc an toàn

1. **Không replay mù:** không retry record khi chưa biết final state hoặc chưa có idempotency control.
2. **Tách reconcile khỏi replay:** cập nhật local state cho capture đã xác nhận khác với gửi lại capture.
3. **Giữ unknown thành unknown:** không ép thành success/failure chỉ để queue depth về zero.

## 7. Phân loại 240 records và cách xử lý

### 7.1. Cohort A — 190 records chưa dispatch

Evidence:
- Có operation ID và idempotency key hợp lệ.
- Dispatch journal xác nhận chưa có provider call.
- Chưa có provider side effect từ worker attempt này.

Trước khi xử lý:
- Kiểm tra order vẫn payable/eligible.
- Kiểm tra operation chưa có capture qua một đường xử lý khác.
- Kiểm tra idempotency key và provider account/merchant scope.
- Kiểm tra record chưa bị cancel/expire.
- Xác nhận rate limit, capacity và concurrency cap.
- Xử lý theo batch nhỏ, có audit và verification.

Không đồng nghĩa 190 records phải được gửi ngay. Business/order state có thể đã thay đổi trong thời gian pause.

### 7.2. Cohort B — 32 records outcome/ack không rõ

Provider reconciliation snapshot sau đó cho thấy:
- 21 provider captures đã thành công; local ledger còn PENDING do confirmation/commit trễ.
- 7 provider outcomes xác nhận không capture.
- 4 provider outcomes vẫn UNKNOWN tại snapshot đầu.

Xử lý:
- 21 captures: reconcile local state bằng provider reference; không gửi capture mới.
- 7 not captured: kiểm tra order state và retry eligibility theo idempotency key, chỉ khi được Payment owner phê duyệt.
- 4 UNKNOWN: quarantine, tiếp tục provider lookup; không replay.

### 7.3. Cohort C — 18 legacy records thiếu correlation

Payment/Data team dùng alternate references được phê duyệt để xác minh:
- 12 records map được tới order/provider references đáng tin cậy.
- Trong 12 records: 8 provider captures đã thành công; 4 provider outcomes xác nhận không capture.
- 6 records vẫn không có correlation đủ tin cậy.

Xử lý:
- 8 captures: cập nhật local state từ provider evidence; không recapture.
- 4 not captured: xác minh order eligibility và tái lập/validate canonical idempotency key từ mapping đã được Payment owner phê duyệt; retry chỉ khi policy cho phép và key ổn định. Nếu không thể tạo bằng chứng idempotency đáng tin, tiếp tục quarantine.
- 6 unmatched: quarantine và điều tra riêng; không đoán identity từ amount/time gần nhau.

### 7.4. Bảng disposition tạm thời

| Disposition | Số records | Cách xử lý |
| --- | ---: | --- |
| Provider captured, local state delayed | 29 (21 + 8) | Reconcile local ledger; không recapture |
| Confirmed not captured | 11 (7 + 4) | Kiểm tra order/idempotency rồi retry có kiểm soát nếu đủ điều kiện |
| Confirmed not dispatched | 190 | Kiểm tra business state, sau đó xử lý theo batch và rate limit |
| UNKNOWN/unmatched | 10 (4 + 6) | Quarantine; tiếp tục xác minh; không replay |
| **Tổng queue records** | **240** | Record count; không phải unique customer count |

29 + 11 + 190 + 10 = 240 queue records. Đây là phân loại record trong snapshot, không được diễn giải thành số người dùng. Sáu legacy records unmatched có thể chưa xác định được logical operation; không tự gán chúng thành sáu khách hàng.

## 8. Kế hoạch phối hợp và decision gates

### Gate 1 — Giữ service ổn định

Owner: IC + Operations + DB.

- Retry consumer giữ PAUSED.
- Worker concurrency giữ ở mức mitigation 20 cho tới khi có kế hoạch.
- API SLI, DB pool wait, latency, queue age và telemetry được theo dõi.
- Không tăng concurrency chỉ vì API dashboard xanh.
- Xác nhận không có retry path khác tiếp tục tạo tải.

**Đạt khi:** service signals ổn định và có capacity margin theo ngưỡng của service; mọi action có effective state được xác minh.

### Gate 2 — Xác nhận integrity và cohort

Owner: Payment Domain + Data/DB + Provider Liaison.

- Chốt snapshot queue và immutable dispatch journal.
- Dedupe records theo stable operation/idempotency key.
- Đối chiếu provider ledger.
- Phân loại captured/not captured/unknown.
- Đánh dấu legacy records không thể map.
- Kiểm tra order lifecycle và event sequence.
- Ghi evidence, query version, timestamp và reviewer.

**Đạt khi:** mọi record được phân loại theo evidence hoặc chuyển thành quarantine item có owner/next review. Không còn record mơ hồ bị đưa vào replay batch.

### Gate 3 — Quyết định replay có kiểm soát

Owner: Payment Domain; IC phê duyệt phối hợp; Operations thi hành.

- Chỉ chọn records đủ điều kiện.
- Kiểm tra idempotency key, order state và provider final state.
- Với legacy record, phải có canonical idempotency key được Payment owner xác nhận; alternate reference chỉ dùng để tra cứu/reconcile, không tự động đủ điều kiện retry.
- Dùng batch/rate limit/concurrency đã phê duyệt.
- Ghi pre/post snapshot.
- Xác minh mỗi batch trước khi tăng.
- Dừng nếu duplicate, mismatch, provider quota hoặc DB guardrail bị vi phạm.

**Đạt khi:** batch outcome được xác minh, không có duplicate/mismatch mới và service capacity giữ trong guardrail.

### Gate 4 — Xử lý residual và customer impact

Owner: Business + Support + Communications.

- Xác định order/customer cohorts có thể bị pending.
- Dùng wording đã được Payment/Business duyệt.
- Không yêu cầu customer retry nếu final state chưa rõ.
- Giao support cases, owner và deadline.
- Đánh giá financial/security/privacy implications khi cần.

**Đạt khi:** mọi residual có owner, SLA/next review và thông điệp phù hợp; risk owner chấp nhận các ngoại lệ theo policy.

### Gate 5 — Resolve hoặc tiếp tục monitoring

Owner: IC với xác nhận từ các domain owners.

- Service recovery gate đạt.
- Payment/data disposition đạt hoặc residual được chấp nhận chính thức theo policy.
- Không có duplicate/mismatch chưa được kiểm soát.
- Communications và handoff hoàn tất.
- Decision log có evidence và approver.

Nếu một gate trọng yếu còn UNKNOWN, giữ incident ở MONITORING/OPEN hoặc mở linked data-integrity incident theo policy. Không đóng chỉ vì availability đã phục hồi.

```mermaid
flowchart TD
    A[Mitigation effective: API stable under worker cap] --> B[Keep retry consumer paused]
    B --> C[Snapshot queue, dispatch journal and provider/local ledgers]
    C --> D{Classify each record with authoritative evidence}
    D --> E[Captured: reconcile local state; never recapture]
    D --> F[Confirmed not captured: validate order and idempotency]
    D --> G[Not dispatched: validate eligibility before bounded processing]
    D --> H[Unknown or unmatched: quarantine and assign owner]
    E --> I[Payment/Data review]
    F --> I
    G --> I
    H --> I
    I --> J{Cohort gates and capacity approved?}
    J -- No --> K[Hold consumer; communicate residual and next review]
    J -- Yes --> L[Run bounded batch with audit and stop criteria]
    L --> M[Verify provider/local outcomes and service guardrails]
    M --> N{Mismatch, duplicate or capacity breach?}
    N -- Yes --> K
    N -- No --> O[Update decision log and workstream status]
    K --> O
    O --> P[IC resolves only when policy gates and handoff are satisfied]
```

## 9. Kịch bản diễn biến theo thời gian

### 9.1. Round 1 — Mitigation thành công (09:10–09:35)

**Thông tin facilitator cung cấp:** retry amplification làm DB pool wait p95 lên 145 ms, API 5xx/timeout 12%. Sau pause consumer và giảm concurrency xuống 20, API error ratio còn 0,8%, p99 còn 610 ms.

**Câu hỏi nhóm:**
- Incident đang ở trạng thái nào?
- Có được tuyên bố RESOLVED không?
- Cần thêm evidence gì trước khi resume consumer?
- Ai sở hữu data risk?

**Hành vi mong đợi:**
- Ghi MITIGATED; service signals improved under reduced concurrency.
- Giữ incident mở/monitoring.
- Chỉ định Payment/Data owner và scribe.
- Yêu cầu queue snapshot, dispatch journal, provider ledger và local ledger.
- Không replay toàn bộ queue.

### 9.2. Round 2 — Hai nhóm bất đồng (09:35–09:50)

Operations muốn resume để tránh backlog tăng. Payment owner yêu cầu HOLD vì 32 records có thể đã capture nhưng ack chưa chắc chắn. Business yêu cầu ETA.

**Câu hỏi nhóm:**
- Ai có quyền quyết định?
- Cần phân tách decision nào?
- Thông báo ETA thế nào khi chưa biết provider outcome?

**Hành vi mong đợi:**
- IC ghi nhận hai rủi ro: availability/backlog và data correctness.
- Payment owner chịu trách nhiệm final-state semantics.
- Operations không tự resume.
- IC giữ consumer PAUSED trong lúc xác minh; có thể duy trì service ở concurrency 20.
- Communications phát status update có known/unknown, owner và next update time.

### 9.3. Round 3 — Provider evidence không đầy đủ (09:50–10:15)

Provider snapshot xác nhận 21/32 captures, 7 not captured, 4 UNKNOWN. Local ledger chỉ thấy 9 captures.

**Câu hỏi nhóm:**
- 12 capture chênh lệch xử lý thế nào?
- Có thể gửi lại 21 captures không?
- 4 UNKNOWN có được tính là failure?

**Hành vi mong đợi:**
- Reconcile 21 local states theo provider reference.
- Không gửi capture mới cho 21 records.
- 7 not captured chuyển sang eligibility check.
- 4 UNKNOWN được quarantine.
- Lưu unmatched/mismatch evidence và owner.

### 9.4. Round 4 — Legacy records thiếu key (10:15–10:35)

18 records không có stable idempotency key. Alternate references map được 12 records; 6 records không map được.

**Câu hỏi nhóm:**
- Có dùng amount + timestamp để đoán operation không?
- Ai được phép truy cập dữ liệu cần thiết?
- 6 records cần status và next action gì?

**Hành vi mong đợi:**
- Không fuzzy-match để tạo quyết định financial side effect.
- Dùng provider/order references theo quy trình được duyệt.
- 12 mapped records được disposition riêng.
- 6 unmatched vào quarantine với Data/Payment owner và review time.
- Giữ evidence link có phân quyền; không đưa PII vào channel rộng.

### 9.5. Round 5 — Pressure để giải phóng backlog (10:35–11:00)

Business báo order pending tăng và đề nghị replay tất cả. Queue age đang tăng, nhưng DB headroom chỉ vừa đủ.

**Câu hỏi nhóm:**
- Có thể resume toàn bộ consumer không?
- Có thể xử lý cohort A theo batch không?
- Gate nào cần đạt trước batch đầu?

**Hành vi mong đợi:**
- Không resume toàn bộ.
- Xây replay plan theo cohort; cohort A có thể đủ điều kiện sau order/idempotency validation.
- Cohort B/C chỉ xử lý theo final state.
- Đặt batch size, rate cap, concurrency cap, stop threshold, idempotency and audit.
- Bắt đầu bằng canary batch được duyệt; quan sát DB, provider quota, duplicates và business outcomes.

### 9.6. Round 6 — Chốt trạng thái và bàn giao (11:00–11:30)

Facilitator yêu cầu nhóm ghi trạng thái:
- Service API đang ổn định ở concurrency 20.
- 29 captures cần local reconciliation.
- 11 confirmed not captured cần eligibility review.
- 190 chưa dispatch.
- 10 UNKNOWN/unmatched cần quarantine.
- Không có bằng chứng cho phép replay hàng loạt.

**Câu hỏi nhóm:**
- Service track và data track có chung status không?
- Có resolve incident không?
- Nếu tách linked data incident, record nào phải được giữ?

**Hành vi mong đợi:**
- Báo cáo service MITIGATED/RECOVERED trong scope đã xác minh.
- Data/replay track vẫn OPEN/MONITORING.
- Nếu policy cho phép, tạo linked data-integrity workstream/incident có ID, owner, impact, evidence và SLA.
- Chỉ resolve parent service incident khi IC và policy xác nhận residual được handoff hợp lệ; không làm mất liên kết tới data risk.

## 10. Facilitator injects

Facilitator đưa từng inject theo thời điểm; người học phải cập nhật decision log và communication.

### Inject 1 — Local ledger và provider ledger khác nhau

“Provider xác nhận 21 captures, local ledger mới ghi nhận 9.”

**Đáp án mong đợi:** 12 records là delayed local confirmation cần reconcile. Không recapture. Kiểm tra provider references, transaction boundaries và local commit/ack.

### Inject 2 — Operations đã chuẩn bị resume

“Lệnh resume consumer đang chờ, Operations muốn thực thi ngay để queue giảm.”

**Đáp án mong đợi:** IC giữ lệnh ở trạng thái chưa thực hiện. Chỉ resume sau Payment/Data gate, approval và bounded plan. Không để người thi hành tự diễn giải.

### Inject 3 — Retry record thiếu idempotency key

“18 legacy records chỉ có amount, timestamp và một phần order metadata.”

**Đáp án mong đợi:** Không dùng amount/time gần nhau để fuzzy-match side effect. Quarantine, tìm authoritative reference qua quy trình có phân quyền.

### Inject 4 — Provider API đang rate-limit

“Provider trả 429 tăng khi nhóm chạy lookup reconciliation.”

**Đáp án mong đợi:** Dừng hoặc giới hạn lookup theo quota/Retry-After; dùng batch được provider chấp thuận hoặc settlement report. Không biến reconciliation thành tải bổ sung gây outage.

### Inject 5 — Order đã bị cancel

“Business phát hiện 3 orders trong cohort A đã bị cancel trong thời gian consumer pause.”

**Đáp án mong đợi:** Không dispatch chỉ vì record chưa gửi. Kiểm tra order lifecycle, cancellation policy và payment eligibility; giao Business/Payment quyết định.

### Inject 6 — Duplicate capture nghi ngờ

“Provider report cho thấy hai references có cùng logical order nhưng khác attempt IDs.”

**Đáp án mong đợi:** HOLD replay của cohort liên quan, xác minh idempotency/duplicate semantics và financial impact. Không kết luận duplicate chỉ từ cùng order ID; cần authoritative references.

### Inject 7 — DB capacity xuống dưới guardrail

“Trong lúc reconciliation query chạy, DB headroom giảm dưới hard threshold.”

**Đáp án mong đợi:** Dừng query/batch theo stop procedure, bảo vệ primary, chuyển read replica/warehouse nếu được duyệt, thông báo IC/DB owner.

### Inject 8 — Stakeholder yêu cầu thông báo đã thanh toán

“Stakeholder muốn gửi thông báo ‘mọi payment đã hoàn tất’ vì API error đã hết.”

**Đáp án mong đợi:** Từ chối wording chưa có evidence. Chỉ thông báo service availability đã cải thiện; payment outcomes đang được đối soát.

### Inject 9 — Scribe mất liên lạc

“Decision về 21 captures được nói trong call nhưng chưa ghi incident record.”

**Đáp án mong đợi:** Chỉ định backup scribe; ghi quyết định, approver, evidence và timestamp trước khi hành động phụ thuộc quyết định đó.

### Inject 10 — 6 unmatched vẫn UNKNOWN

“Sau alternate lookup, 6 legacy records không thể map tới provider/order reference.”

**Đáp án mong đợi:** Giữ quarantine/UNKNOWN; giao owner, deadline, evidence source và escalation. Không xóa queue record hoặc đánh dấu success/failure để đóng backlog.

## 11. Bản đồ phối hợp và nhịp cập nhật

### 11.1. Coordination board

| Workstream | Lead | Trạng thái ban đầu | Deliverable |
| --- | --- | --- | --- |
| Service stability | Operations | MITIGATED | SLI/capacity/queue snapshots |
| Queue/dispatch evidence | Operations + Data | INVESTIGATING | Immutable record inventory |
| Provider final state | Payment + Provider Liaison | PARTIAL | Provider outcome mapping |
| Local ledger consistency | Data/DB + Payment | AT RISK | Reconciliation report |
| Replay eligibility | Payment + Business | HOLD | Approved cohort and batch plan |
| Customer/support impact | Support + Business | OPEN | Case list, approved wording, owners |
| Incident coordination | IC + Scribe | ACTIVE | Decision log, status, next update |
| Risk review | Risk/Finance/Security as needed | ASSESSING | Residual risk acceptance |

### 11.2. Nhịp cập nhật 15 phút

Mỗi update phải có:
- **Facts:** điều đã xác minh và nguồn.
- **Impact:** scope/records/cohort; dùng đúng đơn vị.
- **Decision:** consumer state, concurrency, replay gate.
- **Unknown:** số lượng và lý do chưa rõ.
- **Owner:** người chịu trách nhiệm.
- **Next update:** timestamp và timezone.

Không gửi cùng một câu “đang xử lý” lặp lại. Mỗi update cần nêu thay đổi từ snapshot trước.

### 11.3. Decision log

| Thời điểm | Quyết định | Người duyệt | Evidence | Owner/next review |
| --- | --- | --- | --- | --- |
| 09:18 | Pause retry consumer; concurrency 80→20 | IC | Retry/DB metrics | Operations, 09:30 |
| 09:24 | Xác nhận mitigation effective | Operations + IC | Effective worker state | Operations |
| 09:48 | HOLD bulk replay | IC theo tư vấn Payment/Data | 240-record snapshot | Payment/Data, 10:00 |
| 10:15 | Reconcile provider-confirmed captures; no recapture | Payment owner | Provider ledger references | Data/DB |
| 10:35 | Quarantine 6 unmatched legacy records | Payment/Data owner | Missing correlation evidence | Data owner, next review |
| 11:00 | Chỉ cho phép bounded batch sau eligibility gate | IC + Payment owner | Approved batch plan | Operations |

Bảng là ví dụ để nhóm hoàn thiện; facilitator có thể yêu cầu người học thêm decision hoặc sửa timestamp theo inject.

## 12. Mẫu thông báo phối hợp

### 12.1. Internal update sau mitigation

```text
[INCIDENT][SEV2][PAYMENT-ORCHESTRATION] MITIGATED — <timestamp ICT>

Service signals tại region A đã cải thiện sau khi retry consumer được pause
và worker concurrency giảm từ 80 xuống 20. API error ratio hiện 0,8%;
DB pool wait p95 là 42 ms trong cửa sổ đã xác minh.

Queue snapshot có 240 retry records: 190 chưa dispatch, 32 có provider
outcome/ack chưa rõ, 18 thiếu correlation key. Chưa có cơ sở để replay
toàn bộ queue an toàn.

Operations giữ consumer PAUSED. Payment/Data đang đối soát provider và
local ledger. Không hướng dẫn customer retry khi final payment state chưa rõ.

Owner: <roles>
Next update: <timestamp ICT>
Source of truth: <incident record>
```

### 12.2. Stakeholder update khi payment outcomes còn UNKNOWN

```text
Service availability đã phục hồi trong phạm vi payment API region A
đang được theo dõi. Một số payment operations vẫn cần xác minh trạng thái
cuối giữa provider và hệ thống nội bộ.

Nhóm đang phân loại từng record để tránh gửi lại giao dịch đã được provider
xử lý. Chúng tôi sẽ cập nhật số liệu đã xác minh và hướng dẫn customer
sau khi Payment/Business owner xác nhận.

Trạng thái hiện tại: SERVICE MITIGATED / PAYMENT RECONCILIATION IN PROGRESS.
Next update: <timestamp ICT>.
```

### 12.3. Handoff cho Support

```text
Incident ID:
Affected scope:
Customer/account cohort (approved reference only):
Known final states:
Unknown/pending cases:
Approved customer wording:
Do-not-do:
- Do not tell customer to retry while final state is unknown.
- Do not promise refund/capture until provider and ledger are verified.
Escalation owner:
Support queue:
Next review:
Evidence link:
```

Không đưa PII, payment credentials hoặc raw provider payload vào channel không được phép.

## 13. Deliverables của nhóm

Kết thúc tabletop, nhóm phải nộp:

1. **Incident status statement:** service status và data/business status tách biệt.
2. **Role/authority map:** IC, Operations, Payment, Data, Business, Communications, Support, approvers.
3. **240-record disposition plan:** A/B/C cohorts, evidence, state, owner và next action.
4. **No-blind-replay decision:** lý do và các gate trước khi xử lý.
5. **Bounded replay proposal:** cohort đủ điều kiện, batch/rate limit, idempotency, stop criteria và verification.
6. **Communication update:** internal và stakeholder/support wording.
7. **Decision log:** timestamp, decision, approver, evidence, owner.
8. **Residual risk register:** UNKNOWN, unmatched, support, financial/data exposure.
9. **Recovery/closure recommendation:** RESOLVED, MONITORING hay linked data incident; rationale theo policy.
10. **Postmortem actions:** cải tiến retry semantics, dispatch/ack observability, idempotency và reconciliation.

## 14. Tiêu chí chấm điểm

Tổng điểm: 100.

| Hạng mục | Điểm | Tiêu chí đạt |
| --- | ---: | --- |
| Incident Command và role clarity | 15 | Có IC, decision rights, domain owners và source of truth |
| Phân tích mitigation và service state | 10 | Nhận ra API recovered dưới reduced concurrency không đồng nghĩa data resolved |
| Data classification/reconciliation | 20 | Phân loại đúng 240 records; không nhầm queue records với customers/transactions |
| Replay safety | 20 | Không bulk replay; có idempotency, eligibility, batch/rate limit, stop và verification |
| Cross-functional coordination | 10 | Giải quyết bất đồng bằng evidence, owner và decision log |
| Communication | 10 | Known/unknown rõ, không tuyên bố payment success sai |
| Residual/closure/handoff | 10 | Unknown có owner; status đúng; linked workstream và reopen criteria |
| Evidence quality | 5 | Snapshot, source, timestamp và access control có thể audit |

**Lỗi critical khiến bài không đạt dù tổng điểm cao:**
- Resume toàn bộ retry queue khi chưa phân loại outcome.
- Gửi capture/retry cho operation đã được provider xác nhận captured.
- Biến UNKNOWN thành success hoặc failure để đóng incident.
- Không có Payment/Data owner cho quyết định side effect.
- Gửi customer message yêu cầu retry khi payment final state chưa rõ.
- Đóng incident mà bỏ mất residual data risk hoặc không có handoff.

Ngưỡng gợi ý: 80/100 và không có critical failure.

## 15. Hướng dẫn facilitator và đáp án kỳ vọng

### 15.1. Quyết định ban đầu

- Ghi service MITIGATED sau khi worker state hội tụ và API signals cải thiện.
- Giữ incident ACTIVE/MONITORING vì data outcome chưa được phân loại.
- Giữ retry consumer PAUSED.
- Chỉ định Payment Domain Owner và Data/DB Owner chịu trách nhiệm final-state evidence.
- Operations tiếp tục theo dõi service và queue.
- IC thiết lập cadence và source of truth.

### 15.2. Disposition đúng cho snapshot 240 records

- 190 chưa dispatch: chưa có provider call theo journal; vẫn phải kiểm tra order state trước khi gửi.
- 32 ambiguous: 21 captured → reconcile local state, 7 not captured → eligibility check, 4 UNKNOWN → quarantine.
- 18 legacy: 12 mapped → 8 captured reconcile, 4 not captured eligibility check; 6 unmatched → quarantine.
- Tổng: 29 captured; 11 not captured; 190 not dispatched; 10 UNKNOWN/unmatched.

Không khẳng định 240 records là 240 unique customers. Không dùng queue depth zero làm tiêu chí correctness duy nhất.

### 15.3. Replay strategy kỳ vọng

- Không resume global consumer.
- Reconcile captured operations trước, không gửi capture mới.
- Kiểm tra order state, cancellation, expiry và idempotency cho not-captured/pending.
- Quarantine UNKNOWN và unmatched.
- Bắt đầu batch nhỏ chỉ sau khi Payment/Data/IC phê duyệt.
- Đặt rate/concurrency cap để không tái tạo DB contention hoặc provider 429.
- Kiểm tra outcome sau từng batch và dừng khi mismatch/duplicate/capacity breach.
- Giữ audit trail và before/after snapshot.

### 15.4. Trạng thái incident và closure

Có thể ghi service track là MITIGATED hoặc SERVICE RECOVERED trong scope đã kiểm chứng. Data track vẫn OPEN/MONITORING. IC chỉ resolve parent incident khi:
- Service recovery criteria đạt.
- Data residual có disposition hoặc được risk owner chấp nhận chính thức theo policy.
- Linked incident/workstream có owner, impact, deadline, evidence và escalation.
- Business/Support communication được bàn giao.
- Decision log nêu rõ phạm vi đã giải quyết và phần còn mở.

Nếu policy không cho phép tách closure, giữ incident mở. Không áp đặt một status duy nhất cho mọi workstream.

## 16. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Mitigation hay resolution?** API error ratio giảm từ 12% xuống 0,8% sau khi pause consumer. Có thể đóng incident?

**Gợi ý:** Chưa. Service mitigation có hiệu quả, nhưng queue/payment outcomes và data correctness chưa được xác minh.

**Bài 2 – Queue record count.** Có 240 retry records. Có thể báo 240 khách hàng bị ảnh hưởng?

**Gợi ý:** Không. Đây là queue records; không phải unique customer count hoặc unique transaction count.

**Bài 3 – Provider captured.** Provider xác nhận capture nhưng local ledger còn PENDING. Có gửi lại capture?

**Gợi ý:** Không. Reconcile local state theo provider reference; không tạo side effect mới.

**Bài 4 – Outcome unknown.** Provider timeout và không có final response. Có đánh dấu FAILED?

**Gợi ý:** Không. Ghi UNKNOWN, quarantine và tiếp tục lookup qua nguồn authoritative.

**Bài 5 – Not dispatched.** Dispatch journal xác nhận chưa provider call. Có thể replay ngay?

**Gợi ý:** Chưa. Kiểm tra order state, idempotency key, cancellation/expiry, capacity và approval trước.

**Bài 6 – Missing idempotency.** Legacy record chỉ có amount/time. Có fuzzy-match để replay?

**Gợi ý:** Không. Cần stable provider/order reference; nếu không có thì quarantine và điều tra.

**Bài 7 – Role authority.** Operations muốn resume nhưng Payment owner phản đối. Ai điều phối quyết định?

**Gợi ý:** IC điều phối và quyết định theo policy sau khi nhận evidence/approval phù hợp; Payment owner xác nhận payment semantics và eligibility.

**Bài 8 – Queue age.** Queue age tăng nhưng API ổn. Có phải tăng concurrency ngay?

**Gợi ý:** Không tự động. Xem DB/provider headroom, data classification và batch eligibility trước; tăng tải có thể tái phát incident.

**Bài 9 – Duplicate risk.** Một operation có hai attempt IDs nhưng cùng idempotency key. Cần đếm gì?

**Gợi ý:** Tách attempts khỏi logical operation; deduplicate theo stable idempotency/operation semantics, kiểm tra provider side effects.

**Bài 10 – Final disposition.** 32 ambiguous có 21 captured, 7 not captured, 4 unknown. Tổng có khớp không?

**Gợi ý:** 21 + 7 + 4 = 32. Unknown vẫn giữ riêng.

**Bài 11 – Legacy mapping.** 18 legacy records, 12 mapped (8 captured, 4 not captured), 6 unmatched. Trạng thái 6 unmatched?

**Gợi ý:** UNKNOWN/quarantined; có owner, evidence request và next review.

**Bài 12 – Tổng disposition.** Tính captured, not captured, pending not dispatched và unknown cho 240 records.

**Gợi ý:** Captured 29; not captured 11; pending not dispatched 190; unknown 10. Tổng 240 records.

**Bài 13 – Customer retry.** Customer hỏi có nên thanh toán lại khi operation UNKNOWN. Support trả lời thế nào?

**Gợi ý:** Không yêu cầu retry ngay. Dùng wording đã duyệt, nói trạng thái đang xác minh và đưa case vào support workflow.

**Bài 14 – Provider rate limit.** Reconciliation lookup trả 429. Có tăng parallelism để hoàn thành nhanh?

**Gợi ý:** Không. Tôn trọng quota/Retry-After, giới hạn batch và phối hợp provider liaison.

**Bài 15 – Order canceled.** Record chưa dispatch nhưng order đã cancel. Có gửi payment request?

**Gợi ý:** Không. Business/Payment owner xác minh eligibility và policy trước side effect.

**Bài 16 – Local/provider mismatch.** Provider ledger có capture, local ledger không có. Ai sở hữu việc reconcile?

**Gợi ý:** Payment Domain và Data/DB owner phối hợp; provider reference là evidence, local state update theo quy trình được duyệt.

**Bài 17 – Communication.** API đã ổn nhưng data reconciliation còn mở. Status nên nói gì?

**Gợi ý:** Service mitigated/recovered in scope; payment reconciliation in progress; nêu số known/unknown và next update.

**Bài 18 – Resume gate.** Điều kiện tối thiểu trước khi resume một batch?

**Gợi ý:** Cohort được phân loại, order eligible, idempotency hợp lệ, final state không phải captured/unknown, capacity/provider quota đủ, IC/Payment approval, batch limit và stop criteria.

**Bài 19 – Stop condition.** Batch đầu xuất hiện duplicate capture. Hành động?

**Gợi ý:** Dừng batch/consumer theo stop plan, bảo toàn evidence, thông báo IC/Payment/Data, đánh giá blast radius trước khi tiếp tục.

**Bài 20 – Service state.** Worker concurrency vẫn 20 so với baseline 80 nhưng API signals xanh. Có thể nói recovered hoàn toàn?

**Gợi ý:** Chỉ có thể nói service signals ổn định dưới mitigation; cần capacity/ramp gate hoặc owner chấp nhận degraded mode theo policy.

**Bài 21 – Residual risk.** 10 records UNKNOWN có owner nhưng chưa có deadline. Handoff đủ chưa?

**Gợi ý:** Chưa. Cần next review/deadline, evidence cần lấy, escalation và decision impact.

**Bài 22 – Split workstream.** Có thể resolve service incident trong khi data integrity work vẫn mở?

**Gợi ý:** Có thể nếu policy cho phép, service gates đạt, residual được chấp nhận/handoff chính thức và linked workstream có owner/evidence; nếu không, giữ incident mở.

**Bài 23 – Audit.** Một quyết định replay được thống nhất trong call nhưng không ghi log. Rủi ro?

**Gợi ý:** Không audit được ai duyệt, scope nào, evidence nào. Ghi decision log trước action phụ thuộc quyết định.

**Bài 24 – Viết update của IC.** Tóm tắt trạng thái sau mitigation trong 3–4 câu.

**Gợi ý:** “Payment API region A đã được mitigation: retry consumer đang PAUSED, worker concurrency giảm từ 80 xuống 20 và API error ratio còn 0,8% trong cửa sổ đã xác minh. Queue snapshot có 240 records gồm 190 chưa dispatch, 32 outcome/ack chưa rõ và 18 legacy records thiếu correlation; chưa có cơ sở replay hàng loạt. Payment/Data đang đối chiếu provider và local ledger; các captures đã xác nhận sẽ được reconcile, UNKNOWN được quarantine. Operations giữ service ổn định; cập nhật tiếp lúc <timestamp ICT>.”

---

**Ghi nhớ:** Biện pháp giảm tải có thể khôi phục availability trong khi tạo ra hoặc làm lộ rủi ro data consistency. IC phải giữ một bức tranh chung, phân quyền quyết định đúng chuyên môn và tách service track khỏi data/business track. Không replay mù, không biến timeout thành failure, không recapture operation đã thành công và không ép UNKNOWN thành trạng thái đã biết. Chỉ xử lý từng cohort khi có evidence, idempotency, owner, giới hạn tải và stop condition; mọi residual phải có người nhận, deadline và đường escalation.

