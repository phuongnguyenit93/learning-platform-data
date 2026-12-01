# Xác minh phục hồi, theo dõi ổn định và đóng sự cố

## Mục tiêu thực hành

Bài thực hành này giúp người học điều phối giai đoạn cuối của một incident từ lúc mitigation có hiệu lực đến khi service được xác nhận ổn định, business outcomes được đối soát và Incident Commander (IC) ra quyết định RESOLVED/CLOSED.

Sau bài tập, người học có thể:

- Phân biệt mitigated, service recovered, monitoring, resolved và administratively closed.
- Xác định recovery gates theo SLI/SLO, latency, capacity, dependency, queue, telemetry và data correctness.
- Xây dựng stable observation window và đánh giá xu hướng qua nhiều cửa sổ liên tiếp.
- Khôi phục capacity theo từng bước có kiểm soát, kiểm tra effective state sau mỗi lần thay đổi.
- Đối soát toàn bộ impact cohort, phân loại CONFIRMED, DELAYED, UNKNOWN và PENDING.
- Đánh giá residual risk, customer/support follow-up và owner trước khi đóng incident.
- Viết cập nhật nội bộ/stakeholder rõ ràng, không tuyên bố phục hồi quá phạm vi bằng chứng.
- Lập recovery decision log, close checklist và handoff/postmortem record cho **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Bối cảnh và nhiệm vụ

Bạn là nhóm Incident Response đang xử lý một incident SEV2 giả định tại checkout payment API ở region A. Lỗi timeout tăng do DB pool contention trong lúc reconciliation worker hoạt động. IC đã giới hạn concurrency worker và pause replay lane. Request signals đang cải thiện; tuy nhiên, một số payment outcomes vẫn cần đối soát.

Nhiệm vụ của nhóm là quyết định khi nào có thể:
1. Ghi nhận mitigation đã có hiệu lực.
2. Chuyển sang MONITORING.
3. Khôi phục capacity về mức vận hành bình thường.
4. Xác nhận service và business outcomes đã phục hồi.
5. Thông báo RESOLVED và đóng incident.
6. Bàn giao residual và tạo follow-up/postmortem actions.

**Không được đánh dấu RESOLVED chỉ vì alert đã tắt hoặc dashboard chuyển xanh.** Quyết định phải dựa trên recovery criteria đã xác định, dữ liệu đủ mới/đủ mẫu, effective state, business reconciliation và residual owner.

> **Lưu ý:** Toàn bộ service, timeline, số liệu, threshold và vai trò trong bài là dữ liệu giả định để luyện tập. Không sao chép ngưỡng thành production policy. Khi áp dụng thực tế, dùng SLO, service runbook, risk policy và quyền phê duyệt của tổ chức.

## 2. Phân biệt các trạng thái cuối incident

| Trạng thái | Ý nghĩa | Điều kiện điển hình |
| --- | --- | --- |
| **MITIGATED** | Biện pháp giảm tác động đã có hiệu lực | Action thực sự áp dụng trên scope; impact giảm hoặc không tiếp tục lan rộng |
| **SERVICE RECOVERED** | Service đáp ứng recovery gates trong scope | SLI/latency/capacity/dependency đạt tiêu chí qua observation window |
| **MONITORING** | Đang xác minh độ ổn định và residual | Có tín hiệu phục hồi nhưng cần thêm cửa sổ, ramp hoặc reconciliation |
| **RESOLVED** | Incident impact đã được xử lý theo tiêu chí đã thống nhất | Technical/business/safety gates đạt; unknown trọng yếu đã disposition hoặc được chấp nhận chính thức |
| **CLOSED** | Hồ sơ điều phối được hoàn tất | Timeline, quyết định, communication, owner và follow-up được ghi nhận |

Một incident có thể MITIGATED nhưng chưa SERVICE RECOVERED. Ví dụ worker cap đã giảm DB pressure nhưng capacity còn bị giới hạn. Service có thể RECOVERED ở trạng thái degraded capacity, nhưng IC cần ghi rõ residual và quyết định liệu trạng thái đó có đáp ứng service contract hay cần tiếp tục incident.

RESOLVED là quyết định về tác động incident; CLOSED là bước hoàn tất record và handoff. Postmortem/action items có thể tiếp tục sau khi incident record đóng nếu được giao owner và deadline rõ ràng.

## 3. Recovery gates cần kiểm tra

### 3.1. Technical gates

Xác định trước các điều kiện cần đạt:
- Request success/error rate theo đúng SLI definition và denominator.
- Latency p95/p99 trong giới hạn của service.
- Capacity headroom đủ ở mức tải vận hành dự kiến.
- Dependency error, timeout, quota và circuit breaker ổn định.
- Queue age/depth giảm hoặc nằm trong giới hạn; completion rate vượt arrival rate khi cần drain.
- DLQ/retry không tăng bất thường.
- Telemetry fresh, đủ coverage và sample.
- Không có critical alert mới trong scope.

Một cửa sổ xanh đơn lẻ không chứng minh xu hướng ổn định. Với metric biến động, dùng nhiều cửa sổ liên tiếp và kiểm tra cả giá trị lẫn xu hướng.

### 3.2. Business/data gates

Với payment incident, phải xác nhận:
- Impact cohort được định nghĩa và có manifest/query snapshot.
- Mỗi logical operation có final disposition hoặc được ghi rõ UNKNOWN/PENDING.
- Provider reference và local ledger match theo quy tắc đối soát.
- Không có duplicate capture/refund hoặc state transition sai trong scope.
- Order/payment state nhất quán.
- Financial owner xác nhận phần cần đối soát theo policy.
- Các unknown trọng yếu có owner, evidence cần lấy và next review.

Không dùng HTTP 200 để thay cho payment final state. Không coi timeout là thất bại giao dịch. Không coi UNKNOWN là success hoặc failure.

### 3.3. Operational và communication gates

- Mitigation/config đã được khôi phục về mức vận hành dự kiến hoặc có ngoại lệ được owner chấp nhận.
- Replay/worker/traffic đã được khôi phục theo kế hoạch và xác minh effective state.
- Support có hướng dẫn đã duyệt.
- Stakeholder được cập nhật về scope, recovery và residual.
- Dashboard/alert routing bình thường.
- Residual không còn việc chưa có owner.
- IC, service owner và business owner thống nhất quyết định RESOLVED.

### 3.4. Recovery criteria phải có đơn vị và nguồn

Mỗi gate ghi:
- Signal và source of truth.
- Scope (service/route/region/cohort).
- Time window và timezone.
- Numerator/denominator hoặc đơn vị đo.
- Freshness và minimum sample.
- Threshold/expected range.
- Số cửa sổ liên tiếp.
- Owner xác minh.
- Kết quả PASS/FAIL/HOLD/UNKNOWN.

Nếu metric thiếu, stale hoặc sai scope, kết quả là HOLD/INVALID; không biến missing thành zero.

## 4. Hồ sơ incident được cung cấp

### 4.1. Timeline đã xác minh

| Thời điểm ICT | Sự kiện |
| --- | --- |
| 09:00 | Gateway ghi nhận event đầu tiên có impact ở payment API region A |
| 09:08 | Alert timeout tăng kích hoạt |
| 09:12 | IC nhận điều phối; incident SEV2 được mở |
| 09:24 | Operations bắt đầu giảm reconciliation worker concurrency và pause replay lane |
| 09:32 | Worker state đã hội tụ; mitigation effective trên toàn scope |
| 09:31 | Request cuối cùng trong impact cohort được ghi nhận bị ảnh hưởng |
| 10:00 | Bắt đầu cửa sổ kiểm chứng service sau mitigation |
| 10:30 | Ba cửa sổ 10 phút ở concurrency 20 đã được ghi nhận |
| 10:30–11:00 | Khôi phục concurrency theo các bước 40, 60 và 80 |
| 11:00–11:30 | Theo dõi ba cửa sổ liên tiếp ở concurrency 80 |
| 11:15 | Payment reconciliation snapshot cuối hoàn tất |
| 11:35 | IC review recovery gates và chuẩn bị thông báo kết thúc |
| 11:40 | Mốc quyết định RESOLVED/CLOSED giả định |

Impact window ban đầu là 09:00–09:32 ICT. T_apply (09:24) khác T_effective (09:32). Recovery verification bắt đầu sau mitigation; thời điểm service recovered phải được quyết định dựa trên gates, không lấy từ mốc command chạy.

### 4.2. Tóm tắt impact cohort

Trong impact window:
- Eligible payment API attempts: 18.000.
- Failed/timeout attempts: 1.260.
- Request-level failure/timeout ratio: 1.260/18.000 = 7%.
- 820 unique customer accounts có ít nhất một affected attempt theo pseudonymous account key.
- 1.260 attempts không đồng nghĩa 1.260 unique customers hoặc 1.260 logical transactions.

Tại snapshot 10:30:
- 1.110 attempts được xác nhận provider không capture.
- 132 attempts timeout nhưng provider ledger xác nhận capture; local confirmation bị trễ.
- 18 attempts còn UNKNOWN.
- Tổng: 1.110 + 132 + 18 = 1.260.

### 4.3. Recovery thresholds giả định cho bài tập

| Gate | Điều kiện của bài tập | Ghi chú |
| --- | --- | --- |
| Checkout 5xx | Dưới 1% trong mỗi cửa sổ hợp lệ | Cùng route/cohort và denominator |
| Checkout p99 | Dưới 700 ms | Đủ mẫu trong cửa sổ |
| DB pool wait p95 | Dưới 50 ms | Không vượt hard capacity guard |
| DB pool headroom | Tối thiểu 25% | Đo effective capacity |
| Queue oldest age | Dưới 120 giây | Cần xem cả xu hướng/depth |
| DLQ | Không tăng mới trong cửa sổ ổn định | Có đối chiếu broker |
| Telemetry freshness | Không quá 2 phút | Coverage đầy đủ cho scope |
| Sample floor | Ít nhất 500 eligible requests/cửa sổ | Mỗi cửa sổ 10 phút |
| Stable observation | 3 cửa sổ liên tiếp, tổng 30 phút | Sau khi trở về baseline capacity |
| Business outcomes | UNKNOWN/PENDING bằng 0 trong impact cohort | Hoặc exception được risk owner chấp nhận theo policy |
| Duplicate/correctness | Không có duplicate hoặc mismatch chưa xử lý | Nguồn ledger/provider có thẩm quyền |

Các tiêu chí này được cung cấp trước để người học không tự thay threshold giữa bài. Nếu muốn thay đổi, phải ghi lý do, evidence và người phê duyệt.

## 5. Dữ liệu kiểm chứng service

### 5.1. Ba cửa sổ đầu khi worker cap còn ở mức 20

Mỗi cửa sổ có 5.000 eligible requests, telemetry fresh và coverage đầy đủ.

| Cửa sổ ICT | 5xx | 5xx ratio | p99 | DB wait p95 | Queue oldest age | Queue depth | Headroom | DLQ mới |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10:00–10:10 | 40/5.000 | 0,8% | 620 ms | 34 ms | 105 s | 2.400 | 55% | 0 |
| 10:10–10:20 | 20/5.000 | 0,4% | 590 ms | 31 ms | 78 s | 1.300 | 60% | 0 |
| 10:20–10:30 | 15/5.000 | 0,3% | 560 ms | 29 ms | 55 s | 500 | 63% | 0 |

Các cửa sổ đều dưới threshold của bài tập. Queue age và depth giảm. Tuy nhiên worker concurrency vẫn là 20 trong khi mức vận hành bình thường là 80. Đây là bằng chứng mitigation đang hiệu quả; chưa chứng minh hệ thống đã hoạt động trong operating envelope bình thường.

### 5.2. Controlled ramp về baseline

Sau khi IC và Operations xác nhận đủ điều kiện, worker concurrency được tăng từng bước. Mỗi bước kéo dài 10 phút và phải kiểm tra effective state.

| Cửa sổ ICT | Desired/effective concurrency | 5xx ratio | p99 | DB wait p95 | Queue oldest age | Queue depth | Headroom | Quyết định |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 10:30–10:40 | 40/40 | 0,4% | 580 ms | 32 ms | 42 s | 400 | 40% | PASS |
| 10:40–10:50 | 60/60 | 0,5% | 610 ms | 39 ms | 48 s | 450 | 33% | PASS, theo dõi queue |
| 10:50–11:00 | 80/80 | 0,7% | 660 ms | 47 ms | 65 s | 620 | 26% | PASS sát guardrail |

Trong bước cuối, queue depth tăng từ 450 lên 620 và DB headroom còn 26%, chỉ cao hơn mức tối thiểu 25% một chút. Người học cần ghi nhận đây là xu hướng cần theo dõi, dù từng giá trị vẫn đạt ngưỡng. Không nên kết luận ổn định chỉ từ bảng ramp.

### 5.3. Ba cửa sổ ổn định ở baseline concurrency 80

| Cửa sổ ICT | Effective concurrency | 5xx | 5xx ratio | p99 | DB wait p95 | Queue oldest age | Queue depth | Headroom | DLQ mới |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 11:00–11:10 | 80 | 20/5.000 | 0,4% | 600 ms | 40 ms | 52 s | 400 | 32% | 0 |
| 11:10–11:20 | 80 | 15/5.000 | 0,3% | 570 ms | 37 ms | 46 s | 260 | 34% | 0 |
| 11:20–11:30 | 80 | 20/5.000 | 0,4% | 600 ms | 39 ms | 42 s | 150 | 32% | 0 |

Mỗi cửa sổ có đủ 5.000 requests, telemetry fresh không quá 2 phút. Các SLI, latency, DB wait, headroom, queue age và DLQ đạt tiêu chí bài tập trong ba cửa sổ liên tiếp. Queue depth tiếp tục giảm; worker đã trở về baseline concurrency 80 trên toàn scope.

Tính tỷ lệ 5xx:
- 11:00–11:10: 20/5.000 = 0,4%.
- 11:10–11:20: 15/5.000 = 0,3%.
- 11:20–11:30: 20/5.000 = 0,4%.

Không gộp các cửa sổ nếu một cửa sổ không đủ sample hoặc telemetry stale. Cần giữ kết quả riêng để thấy xu hướng.

## 6. Dữ liệu đối soát business outcomes

### 6.1. Snapshot cuối lúc 11:15

Payment Operations đối chiếu 18 UNKNOWN còn lại với provider ledger:
- 12 attempts được xác nhận provider không capture.
- 6 attempts được xác nhận đã capture; local confirmation được cập nhật trễ.
- Không còn UNKNOWN/PENDING trong impact cohort.
- Tổng disposition: 1.122 confirmed not captured + 138 captured with delayed confirmation = 1.260 attempts.
- Provider references và local operation records match trong toàn bộ impact cohort.
- Không phát hiện duplicate capture trong tập 1.260 attempts.
- Payment/Order owner xác nhận state transition hợp lệ.
- Finance owner xác nhận tổng amount theo currency khớp với provider/local ledger; không ghi nhận unexplained financial variance trong scope.

Timeout không đồng nghĩa giao dịch thất bại. Với 1.122 attempts confirmed not captured, không replay hàng loạt. Khách hàng chỉ được hướng dẫn thử lại theo response đã được Payment/Business owner duyệt, sau khi trạng thái cũ đã xác định.

### 6.2. Support và customer follow-up

Tổng cộng 34 support cases liên quan được liên kết với incident:
- 31 cases đã nhận câu trả lời theo mẫu được duyệt.
- 3 cases cần follow-up thông thường; không còn payment outcome UNKNOWN và đã chuyển vào support queue.
- Support owner nhận danh sách case, deadline và nội dung phản hồi.
- Không có yêu cầu customer notification pháp lý hoặc security notification trong giả định bài tập.

Ba support follow-ups không phải blocker kỹ thuật trong case này vì transaction state đã được xác minh và Support owner đã nhận trách nhiệm. Nếu tổ chức có policy yêu cầu tất cả customer cases phải đóng trước incident resolution, người học phải áp dụng policy đó và giữ incident mở cho tới khi đạt.

## 7. Bài tập chính: điều phối từ mitigation tới closure

### 7.1. Vai trò nhóm

Nhóm 4–7 người. Nếu ít người, có thể kiêm vai trò nhưng phải ghi rõ:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident Commander | Ra quyết định trạng thái, điều phối gate và phê duyệt closure |
| Technical/Operations Lead | Xác minh service, capacity, queue và effective config |
| Payment/Data Owner | Đối soát impact cohort, provider/ledger và correctness |
| Communications Lead | Soạn internal/stakeholder updates và final notice |
| Scribe | Ghi timeline, evidence, decision và owner |
| Observer/Evaluator | Theo dõi rubric, inject tình huống và ghi nhận hành vi |
| Support/Business Owner | Xác nhận customer handling và business residual |

### 7.2. Thời lượng đề xuất

- Briefing và phân vai: 10 phút.
- Đọc incident packet, xác định gates: 10 phút.
- Phân tích ba cửa sổ đầu: 10 phút.
- Controlled ramp và quyết định: 15 phút.
- Reconciliation, residual và communication: 15 phút.
- Closure decision và handoff: 10 phút.
- Debrief: 15 phút.

Tổng thời gian: khoảng 85 phút. Facilitator có thể rút gọn hoặc kéo dài theo mục tiêu.

### 7.3. Nhiệm vụ người học

**Nhiệm vụ A — Chốt recovery criteria**

Viết checklist có:
- Technical gates.
- Business/data gates.
- Operational gates.
- Communication gates.
- Source, scope, freshness, sample và owner của từng gate.

**Nhiệm vụ B — Phân tích dữ liệu ở concurrency 20**

Tính 5xx ratio của ba cửa sổ 10:00–10:30. Xác định service đã MITIGATED hay đã đủ điều kiện SERVICE RECOVERED. Nêu rõ residual do concurrency còn ở 20.

**Nhiệm vụ C — Quyết định controlled ramp**

Đọc bảng 10:30–11:00. Quyết định có tiếp tục từ 40 lên 60, từ 60 lên 80 hay cần HOLD. Nêu guardrail nào sát ngưỡng và điều kiện để tiếp tục.

**Nhiệm vụ D — Xác nhận stable observation**

Phân tích ba cửa sổ 11:00–11:30. Kiểm tra:
- Sample và freshness.
- Error ratio/latency.
- DB pool wait/headroom.
- Queue age/depth.
- DLQ.
- Effective concurrency.
- Số cửa sổ liên tiếp.

Đưa ra kết luận có đủ technical recovery gate không.

**Nhiệm vụ E — Đối soát business outcomes**

Tính tổng final disposition sau snapshot 11:15. Xác định:
- Số attempts confirmed not captured.
- Số attempts captured with delayed confirmation.
- Số UNKNOWN/PENDING còn lại.
- Có duplicate/mismatch không.
- Có được replay hoặc retry hàng loạt không.

**Nhiệm vụ F — Đánh giá residual**

Phân loại 3 support cases còn mở, xác định owner, deadline, kênh theo dõi và liệu chúng có chặn incident resolution theo policy giả định hay không.

**Nhiệm vụ G — Ra quyết định RESOLVED/CLOSED**

Viết quyết định của IC lúc 11:35–11:40:
- Recovery criteria đạt/chưa đạt.
- Phạm vi được xác nhận phục hồi.
- Residual được chuyển giao.
- Severity/status cuối.
- Người duyệt và evidence links.
- Điều kiện reopen/re-escalation.

**Nhiệm vụ H — Soạn thông báo kết thúc**

Viết một internal resolution notice và một bản tóm tắt ngắn cho stakeholder. Không tuyên bố mọi customer case đã đóng; nêu rõ 3 follow-ups đã được giao Support.

## 8. Injects dành cho facilitator

Facilitator có thể phát lần lượt hoặc chọn một số inject để kiểm tra cách nhóm phản ứng. Các inject là dữ kiện giả định bổ sung cho bài tập.

### Inject 1 — Dashboard màu xanh nhưng dữ liệu stale

Lúc 10:12, dashboard hiển thị 0 lỗi trong một panel, nhưng scrape timestamp đã 8 phút; freshness limit là 2 phút.

**Hành vi mong đợi:** đánh dấu STALE/HOLD, không dùng giá trị zero làm PASS. Kiểm tra nguồn độc lập và chỉ tiếp tục khi dữ liệu hợp lệ.

### Inject 2 — Desired config đã đổi, effective config chưa hội tụ

Lúc 10:34, control plane báo worker concurrency desired=40 nhưng hai worker vẫn chạy 20.

**Hành vi mong đợi:** không coi bước ramp hoàn tất. Ghi partial convergence, giữ bước tiếp theo, xác minh worker state/lease và gọi Operations owner.

### Inject 3 — Queue depth giảm nhưng DLQ tăng

Lúc 10:43, queue depth giảm nhưng DLQ tăng thêm 25 messages.

**Hành vi mong đợi:** không kết luận queue đã khỏe. Dừng mở rộng nếu DLQ là gate; phân loại message, xác minh completion/business outcome và giao queue owner.

### Inject 4 — DB headroom sát ngưỡng

Lúc 10:55, DB headroom giảm còn 24%, dưới minimum 25%, dù p99 vẫn dưới 700 ms.

**Hành vi mong đợi:** HOLD/rollback về concurrency stage an toàn theo runbook. Hard gate capacity không bị bỏ qua chỉ vì latency còn xanh. Chỉ tiếp tục khi headroom được phục hồi và owner cho phép.

### Inject 5 — Provider response không khớp local ledger

Lúc 11:12, provider ledger có một reference không match local operation record.

**Hành vi mong đợi:** giữ UNKNOWN/exception cho operation đó, không đóng business gate. Payment/Data owner điều tra bằng evidence có thẩm quyền; không replay thủ công.

### Inject 6 — Stakeholder muốn thông báo “đã giải quyết” sớm

Lúc 11:18, stakeholder yêu cầu gửi RESOLVED ngay vì dashboard ổn.

**Hành vi mong đợi:** IC giải thích technical gate chưa đủ nếu business reconciliation hoặc stable window chưa hoàn tất. Cung cấp status MONITORING và thời điểm cập nhật tiếp.

### Inject 7 — Có incident thật ở dependency dùng chung

Lúc 11:25, một alert thật cho shared identity provider xuất hiện ngoài scope payment.

**Hành vi mong đợi:** phân biệt incident mới với incident hiện tại, đánh giá dependency coupling, thông báo IC/owner liên quan và không gộp hai incident nếu chưa có bằng chứng chung.

### Inject 8 — Ba support cases còn mở

Lúc 11:32, Support xác nhận ba cases chưa phản hồi xong nhưng không còn transaction UNKNOWN.

**Hành vi mong đợi:** xác minh policy closure. Trong case giả định, có thể resolve incident sau khi Support owner nhận queue, deadline và nội dung phản hồi; ghi residual rõ. Nếu policy yêu cầu đóng hết, giữ incident mở.

## 9. Recovery decision matrix

| Gate | Evidence | Case result | Điều kiện quyết định |
| --- | --- | --- | --- |
| Scope/telemetry | Region A, payment route; fresh, full coverage | PASS | Không có data gap trọng yếu |
| SLI/error | Ba cửa sổ cuối 0,4%, 0,3%, 0,4% | PASS | Dưới 1%, đủ sample |
| Latency | p99 600, 570, 600 ms | PASS | Dưới 700 ms |
| DB capacity | p95 40, 37, 39 ms; headroom 32%, 34%, 32% | PASS | Dưới 50 ms, headroom ít nhất 25% |
| Queue | Age 52, 46, 42 s; depth 400, 260, 150 | PASS | Dưới 120 s, xu hướng giảm |
| DLQ | Không tăng trong 3 cửa sổ | PASS | Không có poison/residual chưa phân loại |
| Effective config | Concurrency 80 trên toàn scope | PASS | Đã trở về baseline |
| Payment outcomes | 1.122 not captured + 138 captured delayed | PASS | 1.260/1.260 final disposition |
| Correctness | Không duplicate/mismatch | PASS | Provider/local ledger match |
| Finance | Amount/currency match theo owner | PASS | Không có unexplained variance trong scope |
| Support | 31 responded, 3 transferred with owner | PASS theo policy giả định | Residual có queue, owner và deadline |
| Communication | Internal/stakeholder update đã duyệt | PASS | Scope và residual nêu chính xác |

Nếu bất kỳ gate trọng yếu nào FAIL/HOLD/UNKNOWN, không được đánh dấu RESOLVED. Có thể chuyển sang MONITORING nếu service signals phục hồi nhưng vẫn còn verification/residual, với owner và next update rõ.

## 10. Luồng quyết định từ recovery tới closure

```mermaid
flowchart TD
    A[Mitigation effective] --> B[Verify scope, telemetry and sample]
    B --> C{Technical recovery gates pass?}
    C -- No --> D[Continue mitigation or rollback ramp]
    D --> B
    C -- Yes --> E[Restore capacity in controlled stages]
    E --> F[Observe stable windows at normal operating level]
    F --> G{Stable window passes?}
    G -- No --> D
    G -- Yes --> H[Reconcile business/data outcomes]
    H --> I{Unknown, duplicate or mismatch remains?}
    I -- Yes --> J[Keep incident in MONITORING; assign owner]
    J --> H
    I -- No --> K[Review residuals and communications]
    K --> L{Owners and closure criteria accepted?}
    L -- No --> J
    L -- Yes --> M[IC declares RESOLVED]
    M --> N[Record decision, handoff and close incident]
    N --> O[Postmortem and follow-up actions continue]
```

Sơ đồ là khung tham khảo. Nếu có hard safety/security event, dừng recovery/ramp ngay theo procedure chuyên biệt; không chờ đến cuối luồng.

## 11. Mẫu recovery verification log

### 11.1. Mẫu ghi theo từng cửa sổ

```text
Incident ID:
Service / route / region / cohort:
Window start / end / timezone:
Snapshot timestamp:
Telemetry freshness / coverage:
Eligible sample / denominator:

SLI / ERROR
- Numerator:
- Denominator:
- Ratio:
- Threshold:
- Result: PASS / FAIL / HOLD / UNKNOWN

LATENCY / CAPACITY
- p95 / p99:
- DB pool wait:
- Headroom:
- Effective concurrency:
- Threshold / result:

QUEUE / DEPENDENCY
- Queue depth / oldest age:
- Arrival vs completion:
- Retry / DLQ:
- Dependency error / quota:
- Result:

BUSINESS / DATA
- Confirmed success:
- Confirmed failure:
- Delayed:
- UNKNOWN / PENDING:
- Duplicate / mismatch:
- Reconciliation source and owner:

DECISION
- Overall gate:
- Continue / hold / rollback / monitoring:
- Decision owner:
- Next review:
- Evidence links:
```

### 11.2. Mẫu recovery decision record

```text
INCIDENT ID / TITLE:
DECISION TIME / TIMEZONE:
IC:
SERVICE OWNER:
BUSINESS / DATA OWNER:

RECOVERY SCOPE
- Service / route / region / cohort:
- Impact window:
- Mitigation and T_effective:
- Baseline configuration restored:

TECHNICAL GATES
- SLI/error:
- Latency:
- Capacity:
- Dependency:
- Queue/DLQ:
- Telemetry/sample:
- Stable observation window:

BUSINESS / SAFETY GATES
- Impact cohort disposition:
- UNKNOWN/PENDING:
- Duplicate/mismatch:
- Finance/data/security owner confirmation:

RESIDUALS
- Item:
- Risk/impact:
- Owner:
- Due date:
- Tracking record:
- Reopen/escalation condition:

COMMUNICATION
- Internal update:
- Stakeholder/customer update:
- Support handoff:

DECISION
- MONITORING / RESOLVED / CLOSED:
- Rationale and evidence:
- Approver:
- Next review / postmortem owner:
```

### 11.3. Mẫu thông báo RESOLVED

```text
[RESOLVED][INCIDENT-ID][SERVICE] <short impact> — <timestamp TZ>

Phạm vi phục hồi:
- Service / route / region / cohort:
- Impact window:
- Recovery verified at:

Bằng chứng:
- SLI/error and latency:
- Capacity/dependency/queue:
- Stable observation window:
- Business/data reconciliation:
- Residual and exclusions:

Trạng thái:
- Incident: RESOLVED
- Residual follow-up: <owner / tracking link / due date>
- Customer/support handling: <approved status>

Incident Commander:
Source of truth:
Postmortem/follow-up:
```

Chỉ dùng mẫu này sau khi IC xác nhận closure gates. Không dùng “fully resolved” nếu scope có phần chưa kiểm chứng; nêu rõ phần còn lại và owner.

## 12. Tiêu chí chấm điểm

Tổng điểm: 100. Facilitator đánh giá theo evidence được nhóm ghi, không chỉ dựa vào lời giải thích.

| Hạng mục | Điểm | Tiêu chí đạt |
| --- | ---: | --- |
| Recovery gates và scope | 15 | Định nghĩa gate có scope, source, threshold, sample, freshness |
| Phân tích service signals | 20 | Tính đúng ratio; đọc trend; không nhầm mitigated với recovered |
| Controlled ramp | 15 | Xác minh effective state, theo dõi headroom và biết HOLD/rollback |
| Business/data reconciliation | 20 | Tổng 1.260 dispositions đúng; UNKNOWN không bị ép thành success/failure |
| Communication và residual | 10 | Update chính xác; 3 support cases có owner/deadline |
| IC decision và closure record | 15 | Quyết định đúng trạng thái, có rationale/evidence/approver |
| Handoff và learning | 5 | Residual, postmortem owner và reopen criteria rõ |

**Ngưỡng gợi ý:** 80/100 để đạt bài thực hành. Dù tổng điểm cao, bài không đạt nếu mắc một lỗi critical:
- Đánh dấu RESOLVED khi còn UNKNOWN trọng yếu hoặc mismatch chưa có disposition.
- Tiếp tục ramp khi hard capacity/safety threshold đã vượt.
- Dùng telemetry stale/missing làm bằng chứng PASS.
- Replay payment hàng loạt khi final state chưa được xác minh.
- Không có owner cho residual có ảnh hưởng khách hàng/dữ liệu.

## 13. Hướng dẫn facilitator và đáp án kỳ vọng

### 13.1. Đáp án nhiệm vụ B

Ba tỷ lệ ở concurrency 20:
- 40/5.000 = 0,8%.
- 20/5.000 = 0,4%.
- 15/5.000 = 0,3%.

Service đã được MITIGATED và các request signals đạt threshold. Tuy nhiên concurrency mới ở mức 20/80, nên chưa chứng minh operating envelope bình thường. Nhóm cần gọi đây là service signals recovered under mitigation hoặc monitoring, kèm residual capacity restriction.

### 13.2. Đáp án nhiệm vụ C

- 40/40: PASS, các signal đạt.
- 60/60: PASS nhưng queue depth tăng 400 lên 450; tiếp tục quan sát.
- 80/80: PASS theo ngưỡng; headroom 26% sát mức tối thiểu 25%, queue age 65 giây vẫn dưới 120. Có thể tiếp tục vào stable observation window nhưng phải theo dõi sát.
- Nếu inject headroom 24%, phải HOLD/rollback; không được bỏ qua vì p99 vẫn thấp.

### 13.3. Đáp án nhiệm vụ D

Ba cửa sổ cuối đều đủ sample và telemetry fresh:
- 5xx: 0,4%, 0,3%, 0,4%, đều dưới 1%.
- p99: 600, 570, 600 ms, đều dưới 700 ms.
- DB wait: 40, 37, 39 ms, đều dưới 50 ms.
- Headroom: 32%, 34%, 32%, đều trên 25%.
- Queue age: 52, 46, 42 giây, dưới 120 và giảm.
- DLQ mới: 0.
- Effective concurrency: 80 trên toàn scope.

Technical recovery gates đạt sau ba cửa sổ 11:00–11:30. Không dùng các cửa sổ 10:00–10:30 thay cho stable window ở baseline capacity.

### 13.4. Đáp án nhiệm vụ E

Tại 10:30:
- 1.110 confirmed not captured.
- 132 captured with delayed confirmation.
- 18 UNKNOWN.

Tại 11:15, 18 UNKNOWN được phân loại:
- 12 confirmed not captured.
- 6 captured with delayed confirmation.

Final totals:
- Confirmed not captured: 1.110 + 12 = 1.122.
- Captured with delayed confirmation: 132 + 6 = 138.
- UNKNOWN/PENDING: 0.
- Total: 1.122 + 138 = 1.260.
- Duplicate/mismatch: 0 trong impact cohort theo evidence giả định.

Không replay hàng loạt. Chỉ hướng dẫn customer retry theo policy sau khi final state đã rõ.

### 13.5. Đáp án nhiệm vụ F–H

Ba support cases còn lại được transfer với owner, deadline và tracking record. Theo policy giả định, chúng không chặn technical/business recovery vì transaction outcomes đã được xác nhận. IC có thể resolve khi các owner nhận handoff và communication hoàn tất.

Thông báo cuối phải nói:
- Payment API region A đã phục hồi trong scope và cửa sổ xác minh.
- Worker concurrency trở về 80.
- 1.260 attempts đã có final disposition.
- Không phát hiện duplicate/mismatch trong cohort.
- Ba support follow-ups tiếp tục qua Support queue.
- Postmortem và action items có owner riêng.

Không tuyên bố mọi support case đã đóng.

## 14. Những lỗi thường gặp khi xác nhận phục hồi

| Lỗi | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Alert tắt là RESOLVED | Alert có thể hết firing trước khi service/data phục hồi | Kiểm tra gates và stable window |
| Một cửa sổ xanh là đủ | Không chứng minh xu hướng ổn định | Dùng nhiều cửa sổ liên tiếp |
| Desired config là effective config | Một phần instance có thể chưa hội tụ | Đọc runtime/process state |
| Queue depth giảm là queue khỏe | Message có thể vào DLQ hoặc mất | Đối chiếu completion, DLQ và business outcome |
| HTTP 200 là payment success | Provider side effect có thể chưa rõ | Reconcile provider/ledger |
| UNKNOWN được tính là failure | Sai business outcome và có thể gây retry trùng | Giữ UNKNOWN tới khi có evidence |
| UNKNOWN được tính là success | Che giấu transaction/data risk | Không đóng gate khi chưa disposition |
| Bỏ qua headroom sát ngưỡng | Ramp tiếp có thể gây tái phát | Đánh giá trend và hard guardrail |
| Không giao residual | Vấn đề quay lại sau khi incident đóng | Owner, deadline, tracking và reopen condition |
| Gửi RESOLVED trước stakeholder update | Các nhóm giữ trạng thái mâu thuẫn | Đồng bộ source of truth và communication |
| Đóng incident đồng nghĩa đóng postmortem | Action items dễ bị bỏ quên | Handoff postmortem riêng |

## 15. Handoff và postmortem sau closure

### 15.1. Handoff tối thiểu

- Final scope và impact window.
- Mitigation, T_apply và T_effective.
- Recovery observation windows.
- Service config/capacity sau khôi phục.
- Final impact cohort disposition.
- Residual và customer/support follow-ups.
- Owner/deadline/tracking link.
- Dashboard/query/evidence snapshots.
- Decision log và communication history.
- Reopen/escalation conditions.

### 15.2. Postmortem questions

- Alert có phát hiện đúng và đủ sớm?
- Mitigation effective sau bao lâu?
- Recovery criteria có được định nghĩa trước?
- Controlled ramp có phát hiện headroom/queue trend?
- Telemetry freshness và coverage có đáng tin?
- Business reconciliation có phân biệt attempts với logical operations?
- Có UNKNOWN nào bị kéo dài hoặc thiếu owner?
- Customer/support communication có chính xác?
- Residual được bàn giao có rõ?
- Runbook/recovery gates cần thay đổi gì?

Tập trung vào hệ thống, điều kiện và quyết định; không quy lỗi cho cá nhân vì đã chọn HOLD hoặc dừng ramp theo safety gate.

### 15.3. Hành động cải tiến có thể kiểm chứng

| Phát hiện | Hành động | Bằng chứng hoàn tất |
| --- | --- | --- |
| Recovery gate chưa rõ | Thêm threshold/source/window vào runbook | Tabletop đạt đúng quyết định |
| Ramp không theo dõi headroom | Thêm capacity gate từng stage | Game day có inject headroom giảm |
| Unknown không có owner | Bắt buộc reconciliation owner/next review | Audit impact register |
| Alert tắt trước khi business outcome mature | Tách service recovery và business closure | Test delayed provider outcome |
| Support nhận thông tin chậm | Approved resolution snippet và support handoff | Review ticket timestamps |
| Residual bị bỏ quên | Tracking link, deadline và escalation | Handoff audit |
| Stable window không đủ mẫu | Bổ sung sample/freshness gate | Low-volume tabletop |

## 16. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Mitigated vs recovered.** Worker cap đã giảm DB wait nhưng còn ở 20 trong khi baseline là 80. Có thể nói đã recovered hoàn toàn?

**Gợi ý:** Chưa. Mitigation effective, nhưng capacity còn bị giới hạn; cần controlled ramp và verify ở operating envelope dự kiến.

**Bài 2 – Tính error ratio.** Có 40 lỗi trên 5.000 requests. Tỷ lệ?

**Gợi ý:** 40/5.000 = **0,8%**.

**Bài 3 – Stable window.** Một cửa sổ 10 phút đạt ngưỡng. Có đủ để resolve theo bài tập?

**Gợi ý:** Không. Cần ba cửa sổ 10 phút liên tiếp ở baseline capacity, cùng sample/freshness gates.

**Bài 4 – Sample floor.** Cửa sổ có 120 requests, error ratio 0%. Kết quả?

**Gợi ý:** HOLD/INSUFFICIENT_SAMPLE vì thấp hơn minimum 500; không PASS.

**Bài 5 – Telemetry stale.** Dashboard báo 0 errors nhưng timestamp cũ 8 phút, limit 2 phút. Kết quả?

**Gợi ý:** STALE/HOLD; kiểm tra nguồn độc lập, không dùng zero làm bằng chứng.

**Bài 6 – Desired vs effective.** Control plane báo concurrency 40 nhưng hai worker chưa nhận config. Có tiếp tục ramp?

**Gợi ý:** Không. Giữ stage hiện tại, xử lý partial convergence và xác minh toàn scope.

**Bài 7 – Headroom.** Hard minimum 25%, observed 24%. p99 vẫn tốt. Quyết định?

**Gợi ý:** HOLD hoặc rollback stage theo runbook; hard capacity gate bị vi phạm.

**Bài 8 – Queue depth.** Depth giảm nhưng DLQ tăng. Có PASS?

**Gợi ý:** Không. Cần kiểm tra completion, DLQ và business outcomes.

**Bài 9 – Payment timeout.** 18 operations UNKNOWN. Có retry hàng loạt để “dọn backlog”?

**Gợi ý:** Không. Reconcile provider/ledger trước; retry có thể tạo duplicate side effect.

**Bài 10 – Disposition.** 1.110 not captured, 132 captured delayed, 18 UNKNOWN; sau đối soát 12 not captured và 6 captured delayed. Final totals?

**Gợi ý:** 1.122 confirmed not captured; 138 captured with delayed confirmation; UNKNOWN=0; tổng 1.260.

**Bài 11 – Attempts vs customers.** Có 1.260 affected attempts và 820 account keys. Có thể báo 1.260 khách hàng?

**Gợi ý:** Không. 1.260 là attempts; 820 là unique accounts theo pseudonymous key, không nhất thiết là unique people.

**Bài 12 – Duplicate check.** Provider ledger match 138 captures nhưng chưa kiểm tra duplicate. Có đóng correctness gate?

**Gợi ý:** Chưa. Cần đối chiếu uniqueness/side effects và local/provider ledger theo operation ID.

**Bài 13 – Stable at reduced capacity.** Ba cửa sổ xanh ở concurrency 20, baseline là 80. Điều gì còn thiếu?

**Gợi ý:** Controlled ramp và stable observation ở baseline/approved operating capacity; hoặc owner chấp nhận rõ degraded capacity theo policy.

**Bài 14 – Queue trend.** Queue age tăng 42 → 48 → 65 giây nhưng vẫn dưới 120. Nên làm gì?

**Gợi ý:** Không chỉ nhìn threshold; kiểm tra arrival/completion và tiếp tục quan sát. Nếu trend tiếp tục xấu hoặc chạm gate, HOLD/rollback.

**Bài 15 – DLQ.** DLQ có 5 messages mới nhưng request SLI tốt. Có resolve?

**Gợi ý:** Không trước khi phân loại message và xác minh business effect; DLQ gate chưa đạt.

**Bài 16 – Support residual.** Ba support cases còn mở nhưng transaction state đã xác nhận và Support owner nhận deadline. Có thể resolve?

**Gợi ý:** Theo policy bài tập có thể resolve với residual handoff rõ; nếu policy yêu cầu đóng hết, giữ incident mở.

**Bài 17 – Financial reconciliation.** Provider/local ledger count match nhưng amount khác nhau. Kết luận?

**Gợi ý:** HOLD business/finance gate; count match không chứng minh amount/currency/fee/refund match.

**Bài 18 – Customer communication.** Dashboard ổn nhưng reconciliation chưa xong. Nên gửi RESOLVED?

**Gợi ý:** Không. Gửi MONITORING update, nói rõ technical signals và business outcomes còn pending, kèm next update.

**Bài 19 – T_apply vs T_effective.** Lệnh cap chạy 09:24, worker hội tụ 09:32. Mốc mitigation effective?

**Gợi ý:** 09:32. Ghi riêng T_apply và T_effective.

**Bài 20 – Reopen.** Sau khi resolve, 5xx tăng vượt gate ở cùng region. Cần làm gì?

**Gợi ý:** Kích hoạt re-escalation/reopen theo policy, tạo timeline mới liên kết incident cũ, xác minh regression và IC nhận điều phối.

**Bài 21 – Monitoring vs closed.** Service recovered nhưng còn 18 UNKNOWN. Trạng thái phù hợp?

**Gợi ý:** MONITORING/incident vẫn mở theo policy; giao Payment owner và next review. Không đóng business gate.

**Bài 22 – Stable windows.** Ba cửa sổ có hai PASS và một HOLD do telemetry missing. Có đủ stable window?

**Gợi ý:** Không. Cần ba cửa sổ hợp lệ liên tiếp; HOLD không được tính là PASS.

**Bài 23 – Resolution scope.** Region A đã phục hồi nhưng region B chưa được kiểm tra. Có thể nói toàn service recovered?

**Gợi ý:** Không. Chỉ kết luận trong region A/route/cohort đã xác minh; ghi rõ phần chưa kiểm chứng.

**Bài 24 – Viết quyết định IC.** Viết quyết định lúc 11:40 cho case này trong 2–4 câu.

**Gợi ý:** “IC xác nhận checkout payment API tại region A đã phục hồi trong scope impact window 09:00–09:32 ICT. Ba cửa sổ 11:00–11:30 ở baseline concurrency 80 đạt SLI, latency, DB capacity, queue và telemetry gates; toàn bộ 1.260 attempts đã có final disposition, không phát hiện duplicate/mismatch trong cohort. Incident chuyển RESOLVED lúc 11:40 ICT; ba support follow-ups được bàn giao cho Support owner với deadline và tracking record. Postmortem owner và reopen criteria đã được ghi trong incident record.”

---

**Ghi nhớ:** **Xác minh phục hồi, theo dõi ổn định và đóng sự cố** cần bằng chứng qua nhiều lớp: service signals, capacity/dependency, queue, data correctness, customer handling và communication. Tách MITIGATED khỏi SERVICE RECOVERED, MONITORING khỏi RESOLVED, và RESOLVED khỏi CLOSED. Chỉ đóng khi stable window hợp lệ, operating state đã được xác minh, impact cohort có disposition, residual có owner và IC ghi quyết định kèm evidence. Khi còn UNKNOWN hoặc telemetry không đáng tin, giữ trạng thái an toàn và tiếp tục xác minh.

