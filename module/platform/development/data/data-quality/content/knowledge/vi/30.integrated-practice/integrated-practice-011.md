# Mô phỏng sự cố, điều tra nguyên nhân và xác minh khắc phục

Một sáng, bảng theo dõi chất lượng của hệ thống thanh toán báo đồng thời: tỷ lệ thiếu mã khách hàng tăng mạnh, một số tiền không chuyển được sang số, nhiều bản giao nhận trùng, một phân vùng đã đóng nhưng thiếu sự kiện, một phân vùng khác chưa đóng và vài phép kiểm tham chiếu bị timeout. Người vận hành không được phép kết luận ngay rằng **mọi cảnh báo có cùng nguyên nhân**, càng không được làm chúng biến mất bằng cách tăng ngưỡng hoặc bỏ các dòng lỗi.

Bài **“Mô phỏng sự cố, điều tra nguyên nhân và xác minh khắc phục”** thuộc chương **Thực hành tổng hợp** của module **DATA_QUALITY**. Bài hướng dẫn một cuộc diễn tập từ **phát hiện → xác định phạm vi → phân loại mức độ → bảo vệ downstream → thu thập bằng chứng → kiểm chứng giả thuyết nguyên nhân → sửa có phê duyệt → replay/re-evaluate → đối soát → xác minh phục hồi → đóng và cải tiến**. Các bước kết hợp **data profiling**, sáu chiều chất lượng dữ liệu (**độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**), toàn vẹn tham chiếu, trạng thái pipeline, SQL PostgreSQL và Java 17.

> **Nguyên tắc của bài:** Một sự cố chưa được xử lý xong khi dashboard hết đỏ. Sự cố chỉ được coi là phục hồi khi **nguồn đầy đủ và đúng phiên bản, các quy tắc bắt buộc đánh giá được, sai lệch được khắc phục hoặc được chấp nhận có kiểm soát, replay không sinh side effect mới, downstream được đối soát và có bằng chứng đóng**.

Tất cả sự kiện, số tiền, mã khách hàng, mốc giờ, nhóm chịu trách nhiệm và ngưỡng trong bài là **fixture giả lập**. Không có dữ liệu nhạy cảm hoặc giao dịch thật. SQL chỉ tạo bảng tạm trong phiên thử; Java là mẫu độc lập JDK 17. Không thực hiện thao tác production hay mặc nhiên tuyên bố mã đã được chạy, kiểm thử trong bước viết STEP 4; Content QA chuyên môn nằm ở quy trình sau.

## 1. Mục tiêu và sản phẩm đầu ra

Sau bài này, người học có thể:

1. Phân biệt **metric breach, finding, alert occurrence, incident, confirmed cause, remediation, recovery evidence**.
2. Thiết lập phạm vi kiểm tra theo **source snapshot, partition, manifest, tenant, logical key, policy version, business day**.
3. Phân biệt **bản ghi thiếu được xác nhận** trên nguồn CLOSED và **chênh lệch tạm thời** trên nguồn OPEN.
4. Phân biệt **field NULL, invalid numeric representation, orphan Customer, duplicate delivery, late event, CHECK_TIMEOUT** mà không gộp thành một loại lỗi.
5. Đo các tỷ lệ có **tử số, mẫu số, eligibility và evaluation coverage** rõ ràng; không gọi UNKNOWN là PASS/FAIL.
6. Nhận ra và xử lý **overlap** giữa nhiều findings trên một logical event.
7. Xác định severity và consumer gate theo **rủi ro thực tế**, không chỉ dựa vào % lỗi.
8. Giữ **raw evidence, checkpoint, source lineage, query build, reference health và audit** trong quá trình điều tra.
9. Dùng **timeline, segmentation, giả thuyết có thể bác bỏ, differential comparison và phản chứng** để xác minh root cause.
10. Phân biệt **hồi quy do mapper**, **thiếu nguồn do checkpoint**, **retry transport idempotent** và **lỗi hạ tầng kiểm tra**.
11. Đề xuất phương án **containment, restore, replay, source correction, re-evaluation, downstream reconciliation, rollback** an toàn.
12. Viết PostgreSQL tạo dữ liệu giả lập, tính metric trước/sau, kiểm duplicate và tham chiếu, xác minh mẫu số.
13. Dùng Java 17 sinh cùng fixture, kiểm logical-vs-physical grain và các kết quả phục hồi.
14. Xây **golden tests**, bảng điều kiện chấp nhận, cảnh báo tái phát và post-incident improvement.
15. Thực hành một biến thể khác, tự tính 50 câu hỏi và so lời giải.

**Sản phẩm học tập:** biên bản triage, ma trận findings/evaluation states, incident timeline, root-cause evidence log, kế hoạch sửa đã phê duyệt, bảng đối chiếu **before/after** có source versions, acceptance report và backlog chống tái diễn.

## 2. Ngôn ngữ sự cố: đừng gộp tín hiệu với sự thật

| Khái niệm | Nó nói điều gì? | Không tự nói điều gì? |
|---|---|---|
| **Metric result** | Giá trị đo ở một population/snapshot | Không tự chỉ ra nguyên nhân |
| **Rule finding** | Một đối tượng vi phạm một predicate có chứng cứ | Không luôn là một entity hỏng duy nhất |
| **Alert candidate** | Metric vượt ngưỡng tại checkpoint | Chưa chắc qua persistence/escalation |
| **Alert occurrence** | Lần cảnh báo ở checkpoint/generation cụ thể | Không nhất thiết incident mới |
| **Incident** | Đầu việc có owner, mức ảnh hưởng, containment và vòng đời | Không tự có verified cause |
| **Hypothesis** | Giả thuyết có thể kiểm | Chưa phải kết luận |
| **Verified root cause** | Nguyên nhân được phân lập bởi evidence + reproduction | Không chứng minh mọi alert cùng nguyên nhân |
| **Repair** | Sửa nguồn, chương trình hoặc chính sách có phê duyệt | Chưa tự chứng minh downstream đã phục hồi |
| **Recovery evidence** | So sánh kiểm tra trước/sau, nguồn đủ, consumer reconciled | Không tự xóa lịch sử sự cố |
| **Prevention** | Kiểm thử, contract, monitor và quy trình chống tái diễn | Không thay bằng lời hứa “theo dõi” |

Một `CUSTOMER_REF_NOT_FOUND` có thể do Customer thật sự vắng mặt, child ID rỗng, namespace sai, MDM chưa CLOSED, query lọc sai tenant hoặc validator timeout. **Runbook phải có các nhánh kết luận khác nhau** cho các trường hợp này.

### 2.1. Ba trạng thái song song

**Data rule outcome:** `PASS / FAIL / UNKNOWN / NOT_EVALUATED / NOT_APPLICABLE`. **Check execution:** `COMPLETED / TIMEOUT / CANCELLED / RESOURCE_EXHAUSTED`. **Incident/publication:** `OPEN / ACKED / MITIGATING / MONITORING / RESOLVED` và `HOLD / QUARANTINED / PROVISIONAL / FINAL`.

Ví dụ: với payment có Customer ID rỗng, rule required field là `FAIL`, Customer-reference rule là `NOT_EVALUATED_DEPENDENCY`; nếu lookup của payment khác timeout thì reference rule ở payment ấy là `UNKNOWN/CHECK_TIMEOUT`. Không được gọi cả hai là “Customer không tồn tại”.

### 2.2. Grain của một lần điều tra

| Grain | Khóa minh họa | Ý nghĩa |
|---|---|---|
| Physical delivery | `(snapshot,delivery_id)` | Một bản nhận; retry có thể trùng |
| Logical payment event | `(tenant,event_id,source_version)` | Một sự kiện nghiệp vụ theo version |
| Rule evaluation | `(run,event_id,rule_id,policy_version,generation)` | Một kết luận của một rule |
| Finding | `(event_id,rule_id,reason_code,source_version)` | Một lý do lỗi; nhiều findings trên một event |
| Impacted event | distinct `event_id` trong tập FAIL | Đếm sự kiện, không đếm findings |
| Source manifest | `(source,tenant,partition,snapshot)` | Quần thể nguồn và trạng thái CLOSE |
| Incident correlation | `(alert_family,asset,scope,window,policy)` | Nhiều alert occurrences, có thể một incident |
| Correction | `(source_key,old_version,new_version,approval)` | Bằng chứng before/after |
| Publication | `(run,source_snapshot,reference_snapshot,policy,generation)` | Kết quả consumers nhận |

**Cùng một `event_id` giao hai lần** có thể là 2 physical deliveries nhưng 1 logical event. **Cùng một logical event vi phạm hai rules** có thể là 2 findings nhưng 1 affected event. Không đổi grain giữa tử và mẫu của một tỷ lệ.

## 3. Bối cảnh diễn tập và bốn nguồn bằng chứng

Hệ thống mô phỏng `PAYMENT_EVENTS` cho tenant `T1` có ba phân vùng **A, B, C**, mỗi phân vùng theo source manifest chứa **100 logical event IDs kỳ vọng**: `A001–A100`, `B001–B100`, `C001–C100`. Mỗi event thuộc **ngày 09/12/2026 ở múi giờ Asia/Ho_Chi_Minh**. Mọi sự kiện trong fixture được source Payment gắn `SUCCESS` và `amount_text="1000"` VND khi dữ liệu chuẩn.

**Reference Customer** có 100 IDs `C001–C100` đã được publisher xác nhận trong một snapshot `CUST-MASTER-CLOSED-01`. Các Customer IDs trong Payment là khóa liên kết có phạm vi tenant, không phải dữ liệu cá nhân. **SUCCESS là tín hiệu do nguồn tự khai**, chưa chứng minh đã được ngân hàng quyết toán.

Có bốn lớp bằng chứng tách biệt:

1. **Source publisher manifest:** expected logical keys, partition state, source close deadline, version và completeness proof.
2. **Raw delivery ledger:** delivery IDs, source event IDs, raw fields, arrival/event-time, payload hash, producer version.
3. **DQ rule/evaluation ledger:** rule ID, planned/check states, evidence, source/ref snapshots và timestamp.
4. **Downstream/business ledger:** publication/consumer ACK, idempotent side-effect keys, nếu có settlement authority độc lập.

Chỉ một trong bốn lớp thường **không đủ** để khẳng định đã phục hồi toàn bộ hệ thống.

### 3.1. Timeline cố định

| Thời điểm (GMT+7) | Giả định/tín hiệu |
|---|---|
| **09/12 07:50** | Bắt đầu rollout mapper `transform-v2` cho partition B; đây là **giả thuyết nguyên nhân** ban đầu |
| **09/12 08:00** | Event-time chuẩn của 300 logical payment events trong ví dụ |
| **09/12 08:05** | Phần lớn events nhận tại ingest, latency 5 phút |
| **09/12 08:30** | B31–B35 nhận chậm, latency 30 phút |
| **10/12 09:20** | Deadline source close của tất cả partitions |
| **10/12 09:25** | Checkpoint `CP-0925` phát hiện các tín hiệu bất thường |
| **10/12 09:28** | Người trực ACK, chưa có verified root causes |
| **10/12 09:33** | Áp gate an toàn lên báo cáo full-scope theo policy giả lập |
| **10/12 10:15** | Các nhóm sở hữu phê duyệt sửa/replay sau xác minh evidence |
| **10/12 10:35** | Mô phỏng `SNAP-RECOVERED` được kiểm lại |
| **10/12 10:45** | Consumer ACK kết quả correction giả định |
| **10/12 11:15** | Có thể đóng incident theo minh họa nếu đã đạt các điều kiện ổn định |

Không được lấy thời điểm rollout làm confirmed incident-start chỉ vì hai thời điểm gần nhau. Cần so source partition, record examples và build/version trước khi kết luận.

## 4. Bộ dữ liệu BEFORE: một checkpoint có nhiều nguyên nhân có thể khác nhau

Tại `CP-0925`, manifest cho biết:

| Partition | Expected logical events | Observed logical events | Source state | Chênh lệch theo count | Cách diễn giải |
|---|---:|---:|---|---:|---|
| **A** | 100 | 100 | CLOSED | 0 | Không thấy count gap; cần key-set proof |
| **B** | 100 | **96** | CLOSED | **4** | Confirmed count gap trong closed snapshot |
| **C** | 100 | **90** | **OPEN sau deadline** | **10** | Pending gap, chưa là final missing |
| **Tổng** | **300** | **286** | **2 CLOSED, 1 OPEN** | **14 apparent** | Chỉ **4** có closed-source evidence |

- **A+B CLOSED**: expected=200, observed logical=196, count gap=4.
- **C OPEN**: 90/100 observed, **10 pending**, không tự gắn mười `MISSING_FINAL`.
- Toàn nguồn có 286 logical events quan sát, nhưng **292 physical delivery rows** vì B71–B76 được giao lại một lần, tổng thêm 6 rows.
- Nếu dùng `COUNT(*)` trong raw delivery thay cho logical-event count, dashboard có thể báo **292/300** và coi gap là 8 thay vì apparent gap 14. Đó là **sai số do trộn grain**.
- Trong closed cohort, `raw physical=202` so với `logical=196`; không tính 202 là số event có thật.

### 4.1. Những bất thường cố ý trên 196 events đã có ở partitions CLOSED

| Rule/failure mode | Affected IDs | Count | Ngữ nghĩa |
|---|---|---:|---|
| **Customer ID blank** | B001–B012 | **12** | Completeness FAIL |
| **Invalid integer text** | B009–B016 | **8** | Validity/conversion FAIL |
| **Physical Customer orphan** | B021–B023 ghi `C999` | **3** | Referential FAIL nếu master CLOSED |
| **Receive latency >10 phút** | B031–B035 | **5** | Timeliness FAIL |
| **Extra identical deliveries** | B071–B076 | **6** | Uniqueness/transport retry issue |
| **Reference check TIMEOUT** | B081–B085 | **5 checks** | CHECK_EXECUTION, không là data FAIL |
| **CLOSED source record gap** | B097–B100 vắng mặt | **4 IDs** | Completeness FAIL tại source-key grain |
| **OPEN-source pending** | C091–C100 chưa có | **10 IDs** | Source readiness UNKNOWN |

**B009–B012 thuộc cả hai nhóm** Customer ID blank và invalid integer text. Vì vậy hai con số **12 và 8** không được cộng thành 20 affected events; tập hợp của hai nhóm có **12+8−4=16 IDs**.

Các nhóm blank/invalid, orphan, late và duplicate-delivery affected là tách biệt ngoài overlap 4 vừa nêu. Do đó có **24 unique observed logical IDs với confirmed field/reference/timeliness FAIL**:

\[
12+8-4+3+5=\boxed{24}.
\]

Nếu thêm **6 IDs bị duplicate physical delivery**, union affected observed identities theo **năm failure groups** là **30**, không phải `12+8+3+5+6=34`. Năm CHECK_TIMEOUT IDs không là confirmed data FAIL. Bốn missing IDs thuộc expected source keys **chưa có trong observed cohort**, 10 pending C IDs không được gộp vào tập confirmed failures.

### 4.2. Mẫu raw minh họa

| ID | Customer raw | Amount raw | Received at | Delivery attempts | Kết luận |
|---|---|---|---|---:|---|
| A001 | C001 | 1000 | 08:05 | 1 | Các local checks trong mô hình PASS |
| B004 | **NULL** | 1000 | 08:05 | 1 | Customer required FAIL |
| B010 | **NULL** | **1O00** (chữ O) | 08:05 | 1 | Hai field findings trên một event |
| B014 | C014 | **1O00** | 08:05 | 1 | Integer lexical FAIL, không tự amount business FAIL |
| B022 | **C999** | 1000 | 08:05 | 1 | Reference orphan trên master CLOSED |
| B032 | C032 | 1000 | **08:30** | 1 | Timeliness FAIL, không tự amount FAIL |
| B073 | C073 | 1000 | 08:05 | **2** | Transport duplicate, một logical payment |
| B083 | C083 | 1000 | 08:05 | 1 | Reference check TIMEOUT/UNKNOWN |
| B098 | Chưa tới | Chưa tới | — | 0 | Confirmed missing theo B CLOSED |
| C095 | Chưa tới | Chưa tới | — | 0 | Pending vì C OPEN |

`1O00` chứa chữ hoa O, không phải chữ số 0. Parser được cấu hình nhận chuỗi integer ASCII `-?[0-9]+` sẽ từ chối. Không được thay O→0 bằng suy đoán để dập lỗi trước khi có source evidence.

## 5. Sổ đánh giá: không biến timeout thành Customer không tồn tại

Rule `CUSTOMER_REFERENCE` chỉ có thể được chấm khi Customer ID nonblank và reference snapshot CLOSED. Trên 196 observed events thuộc hai partitions CLOSED:

| Rule state | Số events | Diễn giải |
|---|---:|---|
| **PASS** | **176** | Nonblank key, lookup hoàn tất, đúng một parent |
| **FAIL_ORPHAN** | **3** | B021–B023, key C999 không có trong master CLOSED |
| **CHECK_TIMEOUT / UNKNOWN** | **5** | B081–B085, lookup không hoàn tất |
| **NOT_EVALUATED_DEPENDENCY** | **12** | B001–B012 không có Customer ID để lookup |
| **Tổng** | **196** | Bảo toàn số event của closed cohort |

Có **184 events với Customer ID nonblank** (`196−12`). Trong đó **179 checks hoàn tất** (`176 PASS+3 FAIL`) và **5 timeout**:

\[
\mathrm{ReferenceEvaluationCoverage}
=\frac{179}{184}\approx\boxed{97{,}28\%}.
\]

\[
\mathrm{ReferencePassGivenCompleted}
=\frac{176}{179}\approx\boxed{98{,}32\%}.
\]

Trên toàn **196 closed observed events**, chỉ có **176 PASS tham chiếu đã chứng minh**, tức `176/196≈89,80%`. Không công bố `98,32%` như tỷ lệ mọi event tham chiếu đúng; **12 thiếu tiền đề và 5 UNKNOWN** phải tiếp tục hiện rõ.

### 5.1. Tách bốn loại nguyên nhân có thể khác nhau

| Symptom | Hypothesis có thể kiểm | Đội sở hữu phù hợp |
|---|---|---|
| Blank Customer + malformed amount ở B | Mapper/serializer release làm sai hai fields | Producer/transform owner |
| B097–B100 thiếu dù B CLOSED | CDC offset, ingestion checkpoint hoặc publisher close sai | Source + ingestion owner |
| B071–B076 extra delivery attempts | ACK bị mất, at-least-once retry | Transport/idempotency owner |
| B081–B085 lookup TIMEOUT | Pool/DB/reference lookup overload | DQ runner/DBA |
| C091–C100 pending, C OPEN | Producer backlog hoặc source chưa hoàn tất | Source readiness owner |
| B031–B035 late | Buffer/queue lag hoặc producer clock skew | Event-time/transport owner |

**Các dòng trên là giả thuyết triage**, không phải kết luận đã chứng minh. Nếu cùng một release làm nhiều metric xấu, có thể correlate sau khi có evidence. Nếu không, vẫn phải có incident/actions riêng, không gộp tùy tiện.

## 6. Đo chất lượng ở checkpoint đầu tiên

### 6.1. Các tỷ lệ trên CLOSED observed cohort

\[
\mathrm{MissingCustomerId}
=\frac{12}{196}\times100
=\boxed{6{,}12\%}.
\]

\[
\mathrm{InvalidAmountText}
=\frac8{196}\times100
=\boxed{4{,}08\%}.
\]

\[
\mathrm{LateArrival}
=\frac5{196}\times100
=\boxed{2{,}55\%}.
\]

\[
\mathrm{ClosedCountGap}
=\frac4{200}\times100
=\boxed{2{,}00\%}.
\]

\[
\mathrm{ExtraPhysicalDeliveryRate}
=\frac6{286}\times100
\approx\boxed{2{,}10\%}
\]

Công thức cuối đo **extra delivery attempts trên số logical events quan sát toàn nguồn** theo fixture; không phải tỷ lệ giao dịch bị thu tiền hai lần. Nếu muốn tính theo physical deliveries, dùng `6/292≈2,05%` và phải đổi tên/ý nghĩa metric.

### 6.2. Alert threshold minh họa

| Alert rule | Candidate actual | Trigger policy ví dụ | Nhãn đúng |
|---|---:|---|---|
| `CUSTOMER_ID_MISSING` | 12/196=6,12% | >1% trên CLOSED | DATA_BREACH |
| `AMOUNT_LEXICAL_INVALID` | 8/196=4,08% | >1% trên CLOSED | DATA_BREACH |
| `CUSTOMER_REF_ORPHAN` | 3/179=1,68% completed checks | >0% trên completed | DATA_BREACH + coverage note |
| `RECEIVE_LATE` | 5/196=2,55% | >1% trên CLOSED | DATA_BREACH |
| `DELIVERY_DUPLICATE` | 6 extra attempts | >0 extra | TRANSPORT/IDEMPOTENCY |
| `CLOSED_SOURCE_GAP` | 4/200=2% | >0% | SOURCE_COMPLETENESS |
| `CUSTOMER_REF_CHECK_TIMEOUT` | 5 incomplete checks | >0 | CHECK_EXECUTION/UNKNOWN |
| `SOURCE_C_NOT_CLOSED` | OPEN sau 09:20 | Immediate readiness | SOURCE_READINESS |

Đây là **8 alert candidates** nếu cấu hình trigger minh họa là immediate, chưa có suppression/persistence và chưa chắc bằng **8 incidents độc lập**. Tuyệt đối không thêm **10 missing-final alerts** cho C091–C100: nguồn C OPEN, nên tình trạng đúng là **pending**.

### 6.3. Baseline và độ biến động

Khi so checkpoint trước/sau, phải biết **baseline population** có cùng tenant, partition readiness, schema/rule version và business window không. Một metric giảm từ `12/196` về `0/300` chỉ đáng tin nếu (a) nguồn mới đầy đủ, (b) quy tắc không bị nới lỏng, (c) 12 affected IDs được xác minh sửa, (d) không có event biến mất khỏi denominator vì lọc sai.

## 7. Mức độ nghiêm trọng và lựa chọn containment

Một phép kiểm có tỷ lệ lỗi nhỏ vẫn có thể critical nếu dữ liệu dùng để ghi tiền hoặc quyết định rủi ro không thể đảo. Trong diễn tập, **không thực hiện thao tác tài chính thật**; các gate dưới đây là quyết định giả định theo business contract.

| Nguy cơ | Hành động bảo vệ minh họa | Quyền và giới hạn |
|---|---|---|
| Full-day report cần đủ cả 300 events nhưng C OPEN và B thiếu 4 | **HOLD FINAL** full-scope; có thể PROVISIONAL A/B với gap | Data product/business owner |
| B001–B012 thiếu identity bắt buộc | QUARANTINE affected events cho consumer identity-critical | Owner xác định phạm vi; không tạo Customer mặc định |
| B009–B016 amount không parse | HOLD monetary side effects trên affected logical IDs | Không tự đổi `1O00` thành `1000` |
| B021–B023 Customer orphan | HOLD nếu cần verified Customer | MDM authority đã CLOSED mới kết luận orphan |
| B071–B076 duplicated delivery | Bật idempotency guard, đối soát side effects | Không xóa raw attempts |
| B081–B085 reference TIMEOUT | UNKNOWN/HOLD critical reference decisions | Bounded retry; không coi timeout là orphan |
| B031–B035 thực sự đến trễ | Cảnh báo SLA, xem consumer window | Không sửa event_at cho đúng hạn |
| C OPEN quá deadline | SOURCE_READINESS incident | Không tự đặt `CLOSED=true` |

### 7.1. Vì sao không thể dùng một nút “sửa hết”?

- **Dữ liệu sai:** cần source authority/correction.
- **Nguồn thiếu:** cần restore/replay đúng expected keys và xác minh close.
- **Transport retry:** cần dedup/idempotent side effects, không sửa business amount.
- **Checker timeout:** cần khôi phục checker/reference capacity và chạy lại; không sửa input.
- **Historical lateness:** đã xảy ra, không biến mất khi re-run; cần incident insight và theo dõi cohort sau.
- **Publication stale:** cần re-publish versioned result và consumer ACK, không sửa raw.

### 7.2. Bản tin triage mẫu

> Tại checkpoint 10/12/2026 09:25 (+07), `PAYMENT_EVENTS/T1` có 2/3 partitions CLOSED với 196/200 logical events; xác nhận **4 count-gap** trên partition B. Partition C đang OPEN với 90/100 observed nên **10 pending**, chưa kết luận missing-final. Trong 196 events CLOSED đã quan sát: 12 thiếu Customer ID, 8 amount text sai (4 events chồng lỗi), 3 Customer orphan, 5 nhận trễ; có 6 extra physical deliveries và 5 Customer-reference checks timeout. Chưa đủ bằng chứng để phát hành full-scope FINAL. Các nhóm source, transform, idempotency và DQ runner đang điều tra độc lập; kết quả sửa sẽ được đối chiếu bằng source/ref snapshots và consumer ACK.

Một bản tin tốt **công bố cái đã biết, cái chưa biết, hành động bảo vệ và owner**; không gắn tên release vào root cause trước khi chứng minh.

## 8. Thu thập bằng chứng trước khi sửa

**Không được ghi đè raw snapshot `SNAP-INITIAL`.** Nếu muốn so trước/sau, source phải giữ được đúng raw payload và các mã phân biệt từng lần giao nhận.

| Evidence item | Tối thiểu cần có |
|---|---|
| Source manifest | Tenant, partition, expected key IDs, close state/deadline, published version |
| Raw deliveries | Delivery ID, event ID/version, payload hash, raw fields, ingress offset, attempt number |
| Producer/transform | Deployment ID, image/build SHA, schema registry version, mapping config, feature flags |
| Data quality rules | Rule ID/version, predicate, applicability, expected population, denominator |
| Reference master | Customer keys, authority snapshot, CLOSED status, valid time, lookup health |
| Checker execution | Run/attempt IDs, planned/completed/timeouts, DB/query ID, resource telemetry |
| CDC/transport | Topic/partition/offset, producer outbox IDs, checkpoint, retries, ACK status |
| Consumer | Publication ID, business action/idempotency key, consumer ACK, rollback/restate status |
| Incident | First seen, hypothesis log, severity, action/approval, reason, next owner |

**Lưu ý bảo mật:** Log mã kỹ thuật, counts, hash và evidence refs có quyền. Không đưa số tài khoản, tên khách hàng thật, token hoặc full PII vào cảnh báo/chat/stack trace. Khi cần bảo toàn raw nhạy cảm, dùng kho kiểm toán có access control, encryption và retention.

### 8.1. Không lấy giá trị đã chuẩn hóa làm raw evidence

Nếu một parser chuyển `"1O00"` thành `1000` trước khi ghi raw, không còn dấu vết phân biệt sai nguồn với tự sửa của checker. Chỉ normalized values có policy/evidence và **không được thay thế raw immutable payload**.

### 8.2. Bằng chứng nhân quả khác tương quan thời gian

Một thay đổi deploy lúc 07:50 và alert lúc 09:25 hôm sau là tương quan cần kiểm. Để xác minh, phải chứng minh **cùng input nguồn** qua old/new transform cho outputs khác nhau và lý do; chỉ một dashboard spike không đủ. Tương tự, 6 retries có thể do mất ACK ở consumer chứ không phải producer tạo giao dịch trùng thật.


## 9. Quy trình điều tra nguyên nhân: giả thuyết → kiểm thử → kết luận

### 9.1. Tách “điểm quan sát” khỏi “vùng có nguyên nhân”

Trước khi mở debugger, hãy tạo một bảng **incident hypotheses**:

| ID | Symptom | Giả thuyết | Phép kiểm có thể bác bỏ | Evidence để xác nhận |
|---|---|---|---|---|
| H1 | B001–B012 Customer blank | Mapper `transform-v2` bỏ field ở một subset | Chạy **cùng raw** qua v1/v2; so map output | Bản raw producer có C001–C012, mapping v2 ghi NULL, v1 đúng |
| H2 | B009–B016 `1O00` | Serializer dùng chữ `O` do template lỗi | So raw upstream và downstream transform, trace code path | Upstream `1000`, v2 `1O00` trong đúng IDs |
| H3 | B097–B100 mất trên CLOSED B | Consumer offset đã commit trước khi durable sink write | So producer manifest/event IDs, offsets, sink ack và transaction log | Publisher có B097–B100, sink thiếu, checkpoint commit bất nhất |
| H4 | C091–C100 chưa có | C producer backlog/source chưa closed | Kiểm publisher/shard watermark và close status | Chưa có source close evidence, records pending |
| H5 | B071–B076 giao hai lần | Transport retry do ACK mất | So payment ID/version/payload hash, attempt IDs, downstream idempotency | Hai deliveries identical; chỉ một accepted business effect mỗi key |
| H6 | B081–B085 reference TIMEOUT | Reference pool cạn/lookup deadline quá ngắn | Query trace, pool usage, retry ở source/ref snapshot cố định | 5 requests deadline-exceeded, dữ liệu Customer vẫn có |
| H7 | B031–B035 nhận chậm | Queue buffering / producer retry delay | So event_at, produced_at, queue offsets, received_at | Tồn tại độ trễ 30 phút, clocks/offsets đáng tin |

**H1/H2 có thể chung một release** nhưng là **hai đường mapping defects khác nhau**; H3–H7 không tự được giải thích bởi H1. Trong report, giữ `confirmed_cause_id` theo từng cluster sau khi có chứng cứ, không ép một root cause duy nhất để đơn giản hóa postmortem.

### 9.2. Nguyên tắc kiểm giả thuyết

1. **Pin scope:** cùng tenant T1, shard B, source snapshot, input source version và deployment build.
2. **Lấy mẫu đối chứng:** B001–B016 lỗi, A001–A016 không lỗi, B017–B020 bình thường. Tránh chỉ nhìn lỗi rồi suy sai quy luật.
3. **So cùng raw qua hai phiên bản transform**; giữ input hash giống nhau.
4. **Đối chiếu expected keys với sink keys** bằng `NOT EXISTS` trên manifest đúng nguồn, không chỉ count gap.
5. **Tách transport attempts khỏi logical IDs** bằng source key + version, so hashes.
6. **Kiểm reference health** độc lập với 3 orphan thực.
7. **Dự đoán trước kết quả fix:** B1–12 không còn blank; B9–16 parse; B97–100 xuất hiện; lookup B81–85 hoàn tất; C đóng sau đủ keys.
8. **Đối chiếu sau fix** trên một source snapshot mới, không thay rule threshold.
9. **Tìm regression**: cố định dataset khác/shards A và C để phát hiện fix vô tình làm hỏng dữ liệu lành.
10. **Lưu falsified hypotheses** cùng evidence, để incident review không lặp điều tra sai.

### 9.3. Ví dụ “5 Whys” đúng giới hạn

Giả sử H3 được xác minh bằng traces:

1. **Tại sao B097–B100 thiếu?** Sink không có four IDs trong khi publisher CLOSED có.
2. **Tại sao sink không có?** Một batch flush failed nhưng consumer offset đã được advance.
3. **Tại sao offset advance?** Commit transport checkpoint và commit sink không nằm trong cùng cơ chế atomic/recovery.
4. **Tại sao không có kiểm tra phát hiện ngay?** Control chỉ so physical delivery count, không so exact expected key-set ở source CLOSE.
5. **Tại sao control yếu?** Nguồn expected manifest và DQ sink coverage chưa có ownership/alert gating chung.

Câu thứ ba là **lỗi cơ chế idempotency/transaction**, thứ tư và thứ năm là **lỗ hổng phát hiện/phòng ngừa**. “Hệ thống có lỗi do người vận hành” không phải RCA hữu ích. Không suy những câu trên là sự thật production; chỉ chấp nhận khi trace và cơ chế được tái hiện.

### 9.4. Bản đồ nguyên nhân có nhánh kiểm chứng

~~~mermaid
flowchart TD
 A["8 alert candidates at CP-0925"] --> B["Data/contract family"]
 A --> C["Completeness & readiness"]
 A --> D["Transport/idempotency"]
 A --> E["Checker execution"]
 B --> F["H1/H2 transform version tests"]
 B --> G["H7 event-time/ingest trace"]
 C --> H["H3 B closed key diff"]
 C --> I["H4 C publisher state"]
 D --> J["H5 delivery ID/hash comparison"]
 E --> K["H6 ref lookup deadlines"]
 F --> L["Approved source/transform correction"]
 H --> M["Bounded backfill of four keys"]
 I --> N["Publisher closes C after ten keys"]
 J --> O["Idempotent sink & effect reconciliation"]
 K --> P["Retry missing reference checks"]
 L --> Q["Versioned full re-evaluation"]
 M --> Q
 N --> Q
 O --> Q
 P --> Q
 Q --> R["Consumer ACK + stability evidence"]
~~~

## 10. Không có một “sửa” chung cho các nguyên nhân khác nhau

| Cluster | Sửa giả định sau khi chứng minh | Trạng thái lỗi lịch sử |
|---|---|---|
| H1 Customer mapping | Revert/fix mapper, dùng producer raw authority để khôi phục B001–B012 | Old 12 blank findings vẫn được giữ |
| H2 Amount representation | Fix serializer template, producer-approved text correction B009–B016 | Old 8 invalid findings vẫn còn trong history |
| H3 B source gap | Replay B097–B100 qua checkpoint/idempotent sink, reconcile expected key sets | Old four missing keys được ghi resolved ở generation mới |
| H4 C OPEN | Publisher phát đủ C091–C100 và CLOSED/EXHAUSTIVE | 10 pending → evaluated; **không gọi 10 data FAIL trong snapshot cũ** |
| H5 Retries | Xác nhận B071–B076 identical attempts và chỉ một downstream effect | 6 physical retries vẫn ở raw delivery history; không tăng logical events |
| H6 TIMEOUT | Khôi phục resource/circuit breaker, bounded retry B081–B085 | Old 5 UNKNOWN checks → new completed evaluations |
| H7 Real late arrival | Xử lý nguyên nhân buffer/lag, canary window mới đúng SLA | **5 historical late events vẫn late**, không đổi event-time |

Để kiểm recovery, phải phân biệt **lỗi đã sửa trong corrected snapshot**, **bằng chứng lịch sử không thay đổi** và **tình trạng theo dõi các kỳ tiếp theo**. Một hệ thống gọi “toàn bộ lỗi=0” sau fix bằng cách xóa late/duplicate history đã đánh mất tính kiểm toán.

### 10.1. Thứ tự khôi phục

1. **Freeze/pin** raw và source/reference snapshots, không overwrite.
2. **Contain** critical consumers, kiểm idempotent side effects trước replay.
3. **Khôi phục publisher/ingestion** để nguồn có đủ expected keys và CLOSED.
4. **Sửa transform và dữ liệu nguồn** có approval, không tự map invalid amount.
5. **Khôi phục checker capacity** và chấm lại các cases TIMEOUT.
6. **Re-evaluate toàn affected cohort** theo source snapshot/rule policy được pin, không chỉ “những lỗi trước đây”.
7. **Reconcile** source→sink→consumer; kiểm ACK đúng publication version.
8. **Giữ monitoring** đủ chu kỳ, mới đóng incident khi acceptance conditions đạt.

Nếu một bước phụ thuộc bằng chứng chưa có, giữ trạng thái **HOLD/PROVISIONAL** hoặc `UNKNOWN`, không nhảy thẳng sang `RESOLVED`.

## 11. Kịch bản AFTER và điều kiện chấp nhận

Trong bài diễn tập, một nhóm có thẩm quyền **giả định đã phê duyệt** snapshot mới `SNAP-RECOVERED`. Dữ liệu sửa giả định:

- **A001–A100, B001–B100, C001–C100 đều hiện diện:** tổng **300 logical events**, cả ba partitions CLOSED.
- B001–B012 đã có Customer IDs đúng `C001–C012`.
- B009–B016 có amount text hợp đồng `1000`.
- B021–B023 được reference owner và producer cùng xác nhận phải là `C021–C023` thay vì `C999`.
- B081–B085 được reference checker chạy lại thành công; master `C001–C100` không đổi.
- B071–B076 vẫn có **sáu bản giao nhận trùng trong raw audit history**; canonical hóa sau xác minh giữ một logical payment mỗi ID.
- B031–B035 vẫn có `received_at=08:30` với `event_at=08:00`: **lỗi trễ lịch sử không bị làm sạch giả**.

| KPI | BEFORE `SNAP-INITIAL` | AFTER `SNAP-RECOVERED` | Cách đọc |
|---|---:|---:|---|
| Expected logical IDs | 300 | 300 | Cùng manifest logical universe |
| Observed logical IDs | **286** | **300** | Khôi phục 14 expected IDs |
| Physical deliveries | **292** | **306** | Sáu duplicate attempts còn để audit |
| CLOSED partitions | **2/3** | **3/3** | C hoàn tất |
| Confirmed closed count gap | **4** | **0** | B backfill đủ |
| OPEN pending key gap | **10** | **0** | C CLOSED; không gọi before 10 FINAL missing |
| Customer blank (current closed cohort) | **12/196** | **0/300** | Mapping corrected |
| Invalid amount text | **8/196** | **0/300** | Conversion corrected |
| Confirmed Customer orphan | **3** | **0** | Source correction theo authority |
| Reference checker TIMEOUT | **5** | **0** | Resource/runner restored |
| Reference PASS / evaluable source | **176/196 known PASS** | **300/300 PASS** | AFTER đủ evidence |
| Extra delivery attempts | **6** | **6** | Lưu history + idempotency, không tự là double charge |
| Historical late arrivals | **5** | **5** | Giữ đúng lịch sử; cần monitor **kỳ mới** |
| Approved full-scope FINAL | **Không** | **Có thể** sau consumer acceptance | Không tự cho phép trước ACK/approval |

**Mẫu số thay đổi** từ closed observed 196 lên all-closed observed 300 vì C được đóng và B được backfill. So trực tiếp hai tỷ lệ không đủ: phải kiểm **per-key matched cohorts B001–B096**, event-level before/after, những keys mới 14 và đúng rule versions.

### 11.1. Đếm đúng các thay đổi

Trên **B001–B096** có thể so raw source fields trước/sau:
- 12 Customer ID corrections;
- 8 amount corrections, trong đó **4 events có cả hai**;
- 3 Customer ref identity corrections;
- 5 previously timed-out reference checks đã completed;
- 5 late arrival outcomes **không đổi**.

Tổng số **events có field-level source corrections** là `12+8−4+3=19` unique B IDs. Bốn missing B IDs được **backfill** và mười C IDs mới được **publisher hoàn tất**; không đếm tất cả là 33 “record đã sửa giá trị” vì loại hành động khác nhau.

### 11.2. Kết luận restoration cần hai tầng

- **Data snapshot recovery:** đủ 300 expected logical keys, ba CLOSED, 0 blank, 0 invalid amount, 0 confirmed Customer orphan; checker complete, dedup invariant.
- **Business/operational recovery:** không có duplicate side effects, consumer ACK correction đúng version, historical late events được ghi nhận/ảnh hưởng được giải thích, canary cohort sau sửa không có regression.

“Snapshot mới PASS local validators” **chưa chứng minh bank settlement accuracy**, vì không có PSP/bank authoritative ledger trong fixture; dùng nhãn **SOURCE_VALIDATED** hoặc **LOCAL_DQ_PASSED**, không `BANK_SETTLEMENT_CERTIFIED`.

## 12. PostgreSQL thực hành: mô phỏng BEFORE bằng TEMP tables

Các đoạn SQL **chạy theo thứ tự trong cùng PostgreSQL session**, trong một database thử nghiệm. Chúng **chỉ tạo bảng và view tạm**, không tác động business tables thật. Các source snapshots, approvals và reference data là giả lập. Không chạy script lỗi trên production hoặc gửi alert thật.

### 12.1. Manifest có ba partitions và deadline

~~~sql
CREATE TEMP TABLE dq_ir_manifest_v1 (
    tenant_id TEXT NOT NULL,
    shard TEXT NOT NULL,
    expected_n INTEGER NOT NULL CHECK (expected_n>=0),
    observed_n INTEGER NOT NULL CHECK (observed_n>=0),
    source_state TEXT NOT NULL
      CHECK (source_state IN ('OPEN','CLOSED')),
    close_deadline TIMESTAMPTZ NOT NULL,
    snapshot_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id,shard,snapshot_id)
);

INSERT INTO dq_ir_manifest_v1 (
    tenant_id,shard,expected_n,observed_n,
    source_state,close_deadline,snapshot_id
) VALUES
('T1','A',100,100,'CLOSED',
 '2026-12-10 09:20:00+07','SNAP-INITIAL'),
('T1','B',100, 96,'CLOSED',
 '2026-12-10 09:20:00+07','SNAP-INITIAL'),
('T1','C',100, 90,'OPEN',
 '2026-12-10 09:20:00+07','SNAP-INITIAL');
~~~

**Source-close phải là evidence được publisher xác nhận.** Một cờ `CLOSED` nhập tay trong bảng học tập không đủ để chứng minh production manifest có đủ expected keys; expected key-set của bài là cụ thể `A001..A100`, `B001..B100`, `C001..C100`.

### 12.2. Tạo 286 logical events từ phát sinh cố định

~~~sql
CREATE TEMP TABLE dq_ir_logical_v1 AS
WITH source_ids AS (
    SELECT 'A'::TEXT AS shard,gs AS seq
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'B',gs
    FROM generate_series(1,96) AS gs
    UNION ALL
    SELECT 'C',gs
    FROM generate_series(1,90) AS gs
)
SELECT
    'T1'::TEXT AS tenant_id,
    shard,
    seq,
    shard||lpad(seq::TEXT,3,'0') AS event_id,
    CASE
      WHEN shard='B' AND seq BETWEEN 1 AND 12
        THEN NULL::TEXT
      WHEN shard='B' AND seq BETWEEN 21 AND 23
        THEN 'C999'
      ELSE 'C'||lpad(seq::TEXT,3,'0')
    END AS customer_id,
    CASE
      WHEN shard='B' AND seq BETWEEN 9 AND 16
        THEN '1O00'
      ELSE '1000'
    END AS amount_text,
    'VND'::TEXT AS currency,
    'SUCCESS'::TEXT AS payment_status,
    TIMESTAMPTZ '2026-12-09 08:00:00+07'
      AS event_at,
    CASE
      WHEN shard='B' AND seq BETWEEN 31 AND 35
        THEN TIMESTAMPTZ '2026-12-09 08:30:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 08:05:00+07'
    END AS received_at,
    'SNAP-INITIAL'::TEXT AS snapshot_id
FROM source_ids;
~~~

Không có dữ liệu thật nào được tải. Rows B097–B100 và C091–C100 **cố ý chưa có**; không tạo NULL placeholder như thể đã đến. DQ completeness kiểm **expected key set**, không chỉ những row đang có.

### 12.3. Tạo 292 physical delivery attempts

~~~sql
CREATE TEMP TABLE dq_ir_deliveries_v1 AS
SELECT
    'd1-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v1 AS logical

UNION ALL

SELECT
    'd2-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v1 AS logical
WHERE shard='B'
  AND seq BETWEEN 71 AND 76;
~~~

`d1` và `d2` của sáu events cùng **payload/identity/snapshot**, nhưng khác delivery IDs. Đây là ví dụ **at-least-once delivery**, không mặc định là sáu khoản thu tiền mới. Trong hệ thật phải còn `source_event_version`, producer message ID và canonical payload hash để xác minh có phải identical retry.

### 12.4. Customer master giả định CLOSED/EXHAUSTIVE

~~~sql
CREATE TEMP TABLE dq_ir_customer_master (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    reference_snapshot TEXT NOT NULL,
    PRIMARY KEY (
      tenant_id,customer_id,reference_snapshot
    )
);

INSERT INTO dq_ir_customer_master (
    tenant_id,customer_id,reference_snapshot
)
SELECT
    'T1',
    'C'||lpad(gs::TEXT,3,'0'),
    'CUST-MASTER-CLOSED-01'
FROM generate_series(1,100) AS gs;
~~~

Reference master có **C001–C100**; `C999` không có. Nếu `CUST-MASTER-CLOSED-01` chỉ còn một phần hoặc lookup timeout, **không được dùng `NOT EXISTS` một mình để kết luận orphan FINAL**. Bài cố ý có 5 check timeouts, nên mỗi key cần một execution outcome.

### 12.5. Kiểm physical/logical counts

~~~sql
SELECT
    (SELECT COUNT(*) FROM dq_ir_logical_v1)
      AS observed_logical,
    (SELECT COUNT(*) FROM dq_ir_deliveries_v1)
      AS physical_deliveries,
    (SELECT COUNT(DISTINCT event_id)
     FROM dq_ir_deliveries_v1)
      AS distinct_event_ids,
    (SELECT COUNT(*) FROM dq_ir_customer_master)
      AS master_customer_ids;
~~~

Kỳ vọng:

~~~text
observed_logical     = 286
physical_deliveries  = 292
distinct_event_ids   = 286
master_customer_ids  = 100
~~~

Với biểu diễn production, không dùng `COUNT(DISTINCT event_id)` đơn lẻ nếu nhiều tenant hoặc source versions; dùng **composite logical event key** đúng hợp đồng.


## 13. PostgreSQL: tìm duplicate deliveries và sai lầm khi cộng thẳng

### 13.1. Profile identity trước khi canonicalize

~~~sql
CREATE TEMP VIEW dq_ir_identity_v1 AS
SELECT
    tenant_id,event_id,snapshot_id,
    COUNT(*) AS physical_attempts,
    COUNT(DISTINCT (
      shard,seq,customer_id,amount_text,currency,
      payment_status,event_at,received_at
    )) AS payload_variants
FROM dq_ir_deliveries_v1
GROUP BY tenant_id,event_id,snapshot_id;
~~~

~~~sql
SELECT event_id,physical_attempts,payload_variants
FROM dq_ir_identity_v1
WHERE physical_attempts>1
ORDER BY event_id;
~~~

Kỳ vọng: **B071–B076**, mỗi ID có **2 physical attempts** và **1 payload variant**. Nếu có `payload_variants>1`, đó là **conflicting duplicate**, không được chọn một dòng bằng `MIN/MAX` hoặc `ORDER BY received_at LIMIT 1`.

**Giới hạn của bảng demo:** composite payload không có producer-event-version và source hash; trong hệ thật, chỉ canonicalize khi contract quy định **đầy đủ các trường phân biệt logical event**. Hai retries có cùng content nhưng khác source business version có thể là correction hợp lệ, không phải exact duplicate.

### 13.2. Canonical view chỉ với identity đã kiểm

~~~sql
CREATE TEMP VIEW dq_ir_canonical_v1 AS
SELECT DISTINCT ON (d.tenant_id,d.event_id)
    d.*
FROM dq_ir_deliveries_v1 AS d
JOIN dq_ir_identity_v1 AS i
  ON i.tenant_id=d.tenant_id
 AND i.event_id=d.event_id
 AND i.snapshot_id=d.snapshot_id
WHERE i.payload_variants=1
ORDER BY
    d.tenant_id,d.event_id,d.delivery_id;
~~~

View giữ **286 logical events**, mỗi event một row. Kết quả đã xác nhận duplicate-identity invariant trong **fixture**, nhưng production vẫn phải xuất **conflict key count** và **canonicalization coverage**, không được bỏ keys có conflict khỏi mẫu số rồi công bố tất cả unique PASS.

### 13.3. Đếm chênh lệch trước/sau canonical

~~~sql
SELECT
  (SELECT COUNT(*) FROM dq_ir_deliveries_v1)
    AS raw_deliveries,
  (SELECT COUNT(*) FROM dq_ir_canonical_v1)
    AS canonical_events,
  (SELECT SUM(physical_attempts-1)
   FROM dq_ir_identity_v1)
    AS extra_attempts,
  (SELECT COUNT(*) FROM dq_ir_identity_v1
   WHERE payload_variants>1)
    AS conflicting_event_keys;
~~~

Kỳ vọng `292, 286, 6, 0`.

**Một phép thử chống fan-out:** Nếu đếm `SUM(CAST(amount_text AS BIGINT))` trên toàn raw thì chuỗi `1O00` làm query lỗi; nếu lờ lỗi rồi cộng, duplicate deliveries có thể tăng tiền giả. Không giải quyết bằng `SUM(DISTINCT 1000)`: 286 payments khác nhau cùng amount 1000 phải cộng theo IDs, không theo **distinct amount values**. Tách typed-conversion eligibility và logical-key dedup rồi mới aggregate.

## 14. PostgreSQL: source key-set reconciliation trước khi chấm DQ

### 14.1. Count manifest không đủ

~~~sql
SELECT
    source_state,
    COUNT(*) AS partitions,
    SUM(expected_n) AS expected_logical_n,
    SUM(observed_n) AS observed_logical_n,
    SUM(expected_n-observed_n)
      AS count_gap
FROM dq_ir_manifest_v1
GROUP BY source_state
ORDER BY source_state;
~~~

Kỳ vọng:

~~~text
CLOSED | 2 | 200 | 196 | 4
OPEN   | 1 | 100 |  90 | 10
~~~

**Dòng OPEN không phải final missing.** Trong production, `observed_n` phải được tính/đối soát với logical-key count trên đúng snapshot, không tự tin vào một con số của sink.

### 14.2. Anti-join exact expected keys chỉ ở partitions CLOSED

~~~sql
WITH expected AS (
  SELECT
      m.tenant_id,m.shard,
      m.shard||lpad(gs::TEXT,3,'0') AS event_id
  FROM dq_ir_manifest_v1 AS m
  CROSS JOIN LATERAL
    generate_series(1,m.expected_n) AS gs
  WHERE m.source_state='CLOSED'
)
SELECT
    e.shard,e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v1 AS actual
    WHERE actual.tenant_id=e.tenant_id
      AND actual.shard=e.shard
      AND actual.event_id=e.event_id
)
ORDER BY e.shard,e.event_id;
~~~

Kỳ vọng đúng **B097, B098, B099, B100**. Đây là bằng chứng về **missing logical keys** trong nguồn `CLOSED` theo fixture. Nếu source manifest không có expected identity universe mà chỉ có count, cần xem xét duplicate bù missing và cách xác minh nguồn trước khi kết luận chính xác “keys nào thiếu”.

### 14.3. Pending keys của C là trạng thái khác

~~~sql
SELECT
    shard,
    expected_n,
    observed_n,
    expected_n-observed_n AS pending_count_gap,
    CASE
      WHEN source_state='OPEN'
        THEN 'UNKNOWN_FINAL_COMPLETENESS'
      ELSE 'CLOSED_COUNT_GAP_REQUIRES_KEY_DIFF'
    END AS source_readiness_outcome
FROM dq_ir_manifest_v1
WHERE shard='C';
~~~

Trả `C,100,90,10,UNKNOWN_FINAL_COMPLETENESS`. Vì checkpoint 09:25 đã quá deadline 09:20, tạo **SOURCE_NOT_CLOSED_BY_DEADLINE**. Nhưng **không tạo thêm 10 confirmed missing-record findings** cho C091–C100 trong snapshot đầu.

### 14.4. Kiểm event count của manifest khớp canonical

~~~sql
SELECT
    m.shard,m.observed_n AS manifest_observed,
    COUNT(c.event_id) AS canonical_observed
FROM dq_ir_manifest_v1 AS m
LEFT JOIN dq_ir_canonical_v1 AS c
  ON c.tenant_id=m.tenant_id
 AND c.shard=m.shard
 AND c.snapshot_id=m.snapshot_id
GROUP BY m.shard,m.observed_n
ORDER BY m.shard;
~~~

Kỳ vọng A:100/100, B:96/96, C:90/90. Nếu sai, **không được tiếp tục gọi chỉ số DQ final** trên population có mâu thuẫn source-vs-sink. Tìm dữ liệu trùng, shard/tenant mismatch, stale source snapshot hoặc lỗi canonicalization.

## 15. PostgreSQL: phân loại field và rule outcomes

### 15.1. Không cast trước khi biết field parse được

Để kiểm **integer-only ASCII** theo synthetic contract, có thể dùng biểu thức regex. Production còn cần guard cho **signed BIGINT overflow**, NULL/blank, locale và schema type:

~~~sql
CREATE TEMP VIEW dq_ir_field_eval_v1 AS
SELECT
    c.*,
    CASE
      WHEN customer_id IS NULL OR btrim(customer_id)=''
        THEN 'FAIL_MISSING_CUSTOMER'
      ELSE 'PASS'
    END AS customer_presence_state,
    CASE
      WHEN amount_text IS NULL OR btrim(amount_text)=''
        THEN 'MISSING_REQUIRED_AMOUNT'
      WHEN amount_text !~ '^-?[0-9]+$'
        THEN 'INVALID_INTEGER_TEXT'
      ELSE 'PARSE_LEXICALLY_ELIGIBLE'
    END AS amount_representation_state,
    CASE
      WHEN received_at-event_at
           > INTERVAL '10 minutes'
        THEN 'FAIL_LATE'
      ELSE 'PASS_ON_TIME'
    END AS timeliness_state
FROM dq_ir_canonical_v1 AS c;
~~~

Trong fixture, mọi `amount_text` không lỗi có giá trị `1000` thuộc phạm vi BIGINT nên không tràn. **Regex đủ để minh họa lexical classification cho bộ dữ liệu này, không phải safe numeric parser tổng quát.** Nếu thêm `999999999999999999999999999`, cần range-check và error ledger trước khi cast.

### 15.2. Rule coverage chỉ trên source CLOSED

~~~sql
SELECT
    COUNT(*) AS closed_observed_n,
    COUNT(*) FILTER (
      WHERE customer_presence_state='FAIL_MISSING_CUSTOMER'
    ) AS customer_missing_n,
    COUNT(*) FILTER (
      WHERE amount_representation_state='INVALID_INTEGER_TEXT'
    ) AS invalid_amount_n,
    COUNT(*) FILTER (
      WHERE timeliness_state='FAIL_LATE'
    ) AS late_n
FROM dq_ir_field_eval_v1 AS e
JOIN dq_ir_manifest_v1 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

Kỳ vọng `196,12,8,5`. C có 90 events, nhưng chưa CLOSED; nếu hiển thị “all-observed provisional” cần một **metric scope khác**, không dùng nhãn CLOSED cho toàn bộ 286.

### 15.3. Kiểm chồng lỗi B009–B012

~~~sql
SELECT
    event_id,
    customer_presence_state,
    amount_representation_state
FROM dq_ir_field_eval_v1
WHERE customer_presence_state='FAIL_MISSING_CUSTOMER'
  AND amount_representation_state='INVALID_INTEGER_TEXT'
ORDER BY event_id;
~~~

Kỳ vọng **4 events** B009–B012. Không cộng 12+8 thành 20 affected observed events khi cả hai rules cùng tác động bốn logical keys.

## 16. PostgreSQL: Customer reference và CHECK_TIMEOUT

### 16.1. Thứ tự dependency

Ở source closed cohort, tham chiếu Customer cần:

1. Child Customer ID **nonblank**.
2. Master `CUST-MASTER-CLOSED-01` được publisher chốt.
3. Lookup/checker hoàn tất, không timeout.
4. Chính xác một eligible Customer parent theo tenant/namespace/as-of.
5. Nếu không có eligible parent, xác nhận loại `ORPHAN/INACTIVE/EXPIRED/AMBIGUOUS` theo rule.

Trong fixture, master có một row mỗi C001–C100, không có temporal dimension và đã CLOSED. Ta **cố ý mô phỏng 5 checker timeouts** ở B081–B085. Vì vậy **không dùng `NOT EXISTS` trực tiếp cho cả 196 events** rồi gọi các timeout là orphan hoặc PASS.

### 16.2. SQL từng event với trạng thái rõ

~~~sql
CREATE TEMP VIEW dq_ir_reference_eval_v1 AS
SELECT
    e.tenant_id,e.shard,e.seq,
    e.event_id,e.customer_id,
    e.amount_text,e.event_at,e.received_at,
    CASE
      WHEN e.customer_id IS NULL
        OR btrim(e.customer_id)=''
        THEN 'NOT_EVALUATED_DEPENDENCY'
      WHEN e.shard='B' AND e.seq BETWEEN 81 AND 85
        THEN 'CHECK_TIMEOUT'
      WHEN NOT EXISTS (
        SELECT 1
        FROM dq_ir_customer_master AS c
        WHERE c.tenant_id=e.tenant_id
          AND c.customer_id=e.customer_id
          AND c.reference_snapshot=
              'CUST-MASTER-CLOSED-01'
      ) THEN 'FAIL_ORPHAN'
      ELSE 'PASS'
    END AS reference_state
FROM dq_ir_canonical_v1 AS e
JOIN dq_ir_manifest_v1 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

Bảng `dq_ir_reference_eval_v1` chứa **196 rows**, mỗi logical event một outcome. Khi `CHECK_TIMEOUT` là sự cố thực thi, nó cần được lưu cùng `rule_id,attempt_id,deadline,backend_trace`; label trong query chỉ giả lập behavior, không phải query cố ý gây timeout thật.

### 16.3. Kiểm con số coverage

~~~sql
SELECT
    reference_state,
    COUNT(*) AS logical_events
FROM dq_ir_reference_eval_v1
GROUP BY reference_state
ORDER BY reference_state;
~~~

Kỳ vọng:

~~~text
PASS                       = 176
FAIL_ORPHAN                =   3
CHECK_TIMEOUT              =   5
NOT_EVALUATED_DEPENDENCY   =  12
TOTAL                      = 196
~~~

~~~sql
WITH counts AS (
  SELECT
    COUNT(*) FILTER (
      WHERE reference_state IN (
        'PASS','FAIL_ORPHAN'
      )
    ) AS completed_n,
    COUNT(*) FILTER (
      WHERE reference_state='PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
      WHERE reference_state<>'NOT_EVALUATED_DEPENDENCY'
    ) AS potentially_applicable_n
  FROM dq_ir_reference_eval_v1
)
SELECT
    completed_n,
    potentially_applicable_n,
    ROUND(100.0*completed_n
      /NULLIF(potentially_applicable_n,0),2)
      AS evaluation_coverage_pct,
    ROUND(100.0*pass_n
      /NULLIF(completed_n,0),2)
      AS pass_given_completed_pct
FROM counts;
~~~

Kỳ vọng `179/184=97,28%` coverage; `176/179=98,32%` conditional reference PASS. **`NULLIF` phòng mẫu số 0**; với denominator zero, kết quả là N/A/NULL, không mặc định 100%.

### 16.4. Orphan, dependency và timeout không được gộp

~~~sql
SELECT event_id,customer_id,reference_state
FROM dq_ir_reference_eval_v1
WHERE reference_state<>'PASS'
ORDER BY event_id;
~~~

Trả 20 non-PASS rows gồm 12 dependency, 3 confirmed orphan và 5 timeout. **20 là non-PASS rule states, không phải 20 confirmed data-quality violations**. Chỉ **3 là confirmed orphan**, còn **12 thiếu child key** đã có confirmed completeness FAIL và **5 checker failures** chưa được chấm referential.

## 17. PostgreSQL: union affected keys mà không đếm trùng

### 17.1. Findings theo năm nhóm

~~~sql
CREATE TEMP VIEW dq_ir_findings_v1 AS
SELECT
    event_id,
    'MISSING_CUSTOMER'::TEXT AS rule_id
FROM dq_ir_reference_eval_v1
WHERE customer_id IS NULL OR btrim(customer_id)=''

UNION ALL

SELECT
    event_id,'INVALID_AMOUNT_TEXT'
FROM dq_ir_reference_eval_v1
WHERE amount_text !~ '^-?[0-9]+$'

UNION ALL

SELECT
    event_id,'CUSTOMER_REF_ORPHAN'
FROM dq_ir_reference_eval_v1
WHERE reference_state='FAIL_ORPHAN'

UNION ALL

SELECT
    event_id,'ARRIVAL_LATE'
FROM dq_ir_reference_eval_v1
WHERE received_at-event_at
      > INTERVAL '10 minutes'

UNION ALL

SELECT
    event_id,'DUPLICATE_DELIVERY'
FROM dq_ir_identity_v1
WHERE physical_attempts>1;
~~~

**Chỉ những nhóm có confirmed event-level data/transport evidence** mới xuất hiện trong view này; `CHECK_TIMEOUT` không được biến thành data FAIL. Dù delivery duplicate group tính trên toàn raw snapshot, sáu duplicated IDs đều thuộc partition B CLOSED, nên năm nhóm cùng tham chiếu tập keys đã chốt trong fixture.

### 17.2. So số findings và unique affected IDs

~~~sql
SELECT
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT event_id)
      AS unique_affected_logical_ids
FROM dq_ir_findings_v1;
~~~

Kỳ vọng **34 finding rows, 30 unique affected IDs**. Chênh bốn là do B009–B012 có cả missing Customer và invalid amount. Không đem `4 source missing B097–B100` vào mẫu số `196 observed` như thể chúng đã có row để chấm từng field.

### 17.3. Báo theo group, không xóa dấu vết overlap

~~~sql
SELECT rule_id,
       COUNT(*) AS finding_events
FROM dq_ir_findings_v1
GROUP BY rule_id
ORDER BY rule_id;
~~~

Kỳ vọng counts `12,8,3,5,6` theo tên rule. Chúng là **dimension-specific counts** nên tổng 34 không thể gọi unique failed record count. Cần giữ cả `count distinct keys` của union và **finding count per rule** trên dashboard.

### 17.4. Negative controls

Nếu nguồn C chưa CLOSED, không được thêm C091–C100 như confirmed data violations. Nếu Customer lookup TIMEOUT, không được thêm B081–B085 vào `CUSTOMER_REF_ORPHAN`. Nếu một bảng result trống vì query crash, không được điền `finding_rows=0` như health green. Với hệ kiểm tốt, **coverage gap là tín hiệu vận hành riêng**.

## 18. PostgreSQL: golden checks cho BEFORE

~~~sql
DO $test$
DECLARE
  logical_n INTEGER;
  physical_n INTEGER;
  affected_n INTEGER;
  finding_n INTEGER;
  ref_pass INTEGER;
  ref_orphan INTEGER;
  ref_timeout INTEGER;
  ref_dependency INTEGER;
BEGIN
  SELECT COUNT(*) INTO logical_n
  FROM dq_ir_canonical_v1;

  SELECT COUNT(*) INTO physical_n
  FROM dq_ir_deliveries_v1;

  SELECT COUNT(*),COUNT(DISTINCT event_id)
  INTO finding_n,affected_n
  FROM dq_ir_findings_v1;

  SELECT
    COUNT(*) FILTER (
      WHERE reference_state='PASS'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='CHECK_TIMEOUT'
    ),
    COUNT(*) FILTER (
      WHERE reference_state='NOT_EVALUATED_DEPENDENCY'
    )
  INTO ref_pass,ref_orphan,ref_timeout,ref_dependency
  FROM dq_ir_reference_eval_v1;

  IF logical_n<>286
     OR physical_n<>292
     OR finding_n<>34
     OR affected_n<>30
     OR ref_pass<>176
     OR ref_orphan<>3
     OR ref_timeout<>5
     OR ref_dependency<>12
  THEN
    RAISE EXCEPTION
      'BEFORE fixture/assessment mismatch';
  END IF;
END
$test$;
~~~

Đây là **kết quả mong đợi từ golden fixture**, chưa phải kết quả kiểm chạy trong STEP 4. Nếu SQL báo mismatch ở một môi trường thử, cần xác minh data inserts, định nghĩa population và query version, không sửa assertion để che nguồn sai.


## 19. Kế hoạch khắc phục: quyền phê duyệt và ranh giới replay

Trước khi tạo snapshot `SNAP-RECOVERED`, nhóm diễn tập ghi bốn nhóm quyết định:

| Change ID | Root-cause evidence | Owner chấp thuận | Phạm vi can thiệp | Điều kiện rollback |
|---|---|---|---|---|
| `CH-MAPPER-01` | Cùng source raw cho output khác ở build v1/v2 | Transform + source owner | B001–B016; hai field policies | Sai typed values hoặc regression trên A/C |
| `CH-IDENTITY-02` | C999 sai mapping; authority xác minh C021–C023 | Customer/MDM + producer | B021–B023 | Source identity chưa đủ bằng chứng |
| `CH-SOURCE-03` | Expected keys B097–B100 có trong publisher nhưng sink bỏ sót | Source + platform | Backfill B 4, close C sau khi có C091–C100 | Replay thiếu idempotency/duplicate business effect |
| `CH-CHECKER-04` | Lookup trace TIMEOUT, master vẫn CLOSED | DQ runner/DBA | Retry B081–B085 trong capacity limit | Query ghost, lock/DB overload hoặc stale reference |

**H5 duplicate deliveries** có action vận hành riêng: xác minh hash/ACK và downsteam idempotency; không cần sửa `amount` của B071–B076. **H7 historical lateness** chỉ có thể cải thiện đường vận chuyển cho các cohorts sau; timestamp lịch sử phải giữ nguyên.

### 19.1. Preflight trước replay

1. Có snapshot raw bất biến trước khi sửa; manifest expected key-set đã xác minh.
2. Có `approved_change_id`, `source_owner` và `downstream_consumer_owner`.
3. Có **idempotency keys** bảo vệ side effects; không thực hiện charge/payment action lần hai.
4. Biết event nào là **approved correction**, event nào là **retry cùng payload**, event nào là **late arrival**.
5. Target sink có transactional/atomic commit hoặc recovery protocol đã kiểm, không commit offset trước durable sink evidence.
6. Có điều kiện `abort/rollback` rõ nếu source/ref/policy versions mismatch.
7. Có đủ khả năng đối soát raw counts, logical counts, failures, unknowns và ACK sau khi chạy.
8. Có chương trình rollback **publication**, nhưng không tự “undo” một side effect tài chính; compensation cần nghiệp vụ chấp thuận riêng.

### 19.2. Không gọi cập nhật trực tiếp dữ liệu là “RCA”

Một lệnh `UPDATE customer_id='C021' WHERE event_id='B021'` có thể làm bảng metric đẹp nhưng **không chứng minh ai có thẩm quyền sửa và giá trị mới đến từ đâu**. Trong bài, snapshot AFTER được dựng bằng **giả định đã có approval**; trong production, cần approved source correction/event version và raw-before/raw-after evidence.

## 20. PostgreSQL: dựng snapshot AFTER như một nguồn mới được phê duyệt

Đoạn này **không UPDATE hoặc DELETE `dq_ir_*_v1`**. Ta tạo một bộ TEMP mới giữ lại mọi evidence BEFORE. Đây là mô phỏng trạng thái **sau khi producer/source owners đã sửa và publisher chứng nhận đủ**, không phải script tự động sửa nguồn thực tế.

### 20.1. Manifest AFTER

~~~sql
CREATE TEMP TABLE dq_ir_manifest_v2 AS
SELECT
    tenant_id,
    shard,
    expected_n,
    expected_n AS observed_n,
    'CLOSED'::TEXT AS source_state,
    close_deadline,
    'SNAP-RECOVERED'::TEXT AS snapshot_id
FROM dq_ir_manifest_v1;
~~~

Kỳ vọng A/B/C đều `100/100 CLOSED`, expected all=300, observed=300. **Một control row CLOSED chỉ là fixture declaration**; production phải xác minh theo key-set và publisher close evidence.

### 20.2. Dựng 300 logical events ở snapshot sửa

~~~sql
CREATE TEMP TABLE dq_ir_logical_v2 AS
WITH source_ids AS (
    SELECT 'A'::TEXT AS shard,gs AS seq
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'B',gs
    FROM generate_series(1,100) AS gs
    UNION ALL
    SELECT 'C',gs
    FROM generate_series(1,100) AS gs
)
SELECT
    'T1'::TEXT AS tenant_id,
    shard,
    seq,
    shard||lpad(seq::TEXT,3,'0') AS event_id,
    'C'||lpad(seq::TEXT,3,'0') AS customer_id,
    '1000'::TEXT AS amount_text,
    'VND'::TEXT AS currency,
    'SUCCESS'::TEXT AS payment_status,
    TIMESTAMPTZ '2026-12-09 08:00:00+07'
      AS event_at,
    CASE
      WHEN shard='B' AND seq BETWEEN 31 AND 35
        THEN TIMESTAMPTZ '2026-12-09 08:30:00+07'
      ELSE TIMESTAMPTZ '2026-12-09 08:05:00+07'
    END AS received_at,
    'SNAP-RECOVERED'::TEXT AS snapshot_id
FROM source_ids;
~~~

Trong mô phỏng, cả A/B/C nhận đủ ID. Dữ liệu Customer và amount mới phản ánh **correction authority**; giá trị source ban đầu không bị thay hoặc xóa. **Lateness B031–B035 vẫn còn**, không tự hồi tố event receipt.

### 20.3. Retain extra deliveries để kiểm idempotency

~~~sql
CREATE TEMP TABLE dq_ir_deliveries_v2 AS
SELECT
    'd1-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v2 AS logical

UNION ALL

SELECT
    'd2-'||event_id AS delivery_id,
    logical.*
FROM dq_ir_logical_v2 AS logical
WHERE shard='B'
  AND seq BETWEEN 71 AND 76;
~~~

Số physical deliveries AFTER là **306** (300 canonical logical IDs + 6 retry attempts). Đây **không có nghĩa six new extra charges**. Nếu downstream effect ledger ghi hai accepted charges cùng idempotency key, incident chưa được phép đóng dù `COUNT(DISTINCT event_id)=300`.

### 20.4. Canonicalization có conflict guard

~~~sql
CREATE TEMP VIEW dq_ir_identity_v2 AS
SELECT
    tenant_id,event_id,snapshot_id,
    COUNT(*) AS physical_attempts,
    COUNT(DISTINCT (
      shard,seq,customer_id,amount_text,
      currency,payment_status,event_at,received_at
    )) AS payload_variants
FROM dq_ir_deliveries_v2
GROUP BY tenant_id,event_id,snapshot_id;

CREATE TEMP VIEW dq_ir_canonical_v2 AS
SELECT DISTINCT ON (d.tenant_id,d.event_id)
    d.*
FROM dq_ir_deliveries_v2 AS d
JOIN dq_ir_identity_v2 AS i
  ON i.tenant_id=d.tenant_id
 AND i.event_id=d.event_id
 AND i.snapshot_id=d.snapshot_id
WHERE i.payload_variants=1
ORDER BY
    d.tenant_id,d.event_id,d.delivery_id;
~~~

Kỳ vọng `300 canonical, 6 extra attempts, 0 conflicting payloads`.

### 20.5. Reference evaluation AFTER

~~~sql
CREATE TEMP VIEW dq_ir_reference_eval_v2 AS
SELECT
    e.tenant_id,e.shard,e.seq,
    e.event_id,e.customer_id,
    e.amount_text,e.event_at,e.received_at,
    CASE
      WHEN e.customer_id IS NULL
        OR btrim(e.customer_id)=''
        THEN 'NOT_EVALUATED_DEPENDENCY'
      WHEN NOT EXISTS (
        SELECT 1
        FROM dq_ir_customer_master AS c
        WHERE c.tenant_id=e.tenant_id
          AND c.customer_id=e.customer_id
          AND c.reference_snapshot=
              'CUST-MASTER-CLOSED-01'
      ) THEN 'FAIL_ORPHAN'
      ELSE 'PASS'
    END AS reference_state
FROM dq_ir_canonical_v2 AS e
JOIN dq_ir_manifest_v2 AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED';
~~~

Vì checker đã được khôi phục và Customer IDs đúng, **300 PASS/300 applicable** trong synthetic fixture. Query không còn cố ý trả timeout; **điều này chỉ hợp lệ sau khi có evidence 5 checks B081–B085 thật sự completed**. Không cho rằng xóa logic timeout khỏi SQL là bằng chứng một backend đã phục hồi.

## 21. PostgreSQL: so theo per-event before/after, không chỉ so tỷ lệ

### 21.1. So matched key sets ở hai snapshots

~~~sql
SELECT
    COUNT(*) AS matched_event_ids,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
    ) AS customer_field_changed,
    COUNT(*) FILTER (
      WHERE a.amount_text IS DISTINCT FROM b.amount_text
    ) AS amount_field_changed,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
        AND a.amount_text IS DISTINCT FROM b.amount_text
    ) AS both_fields_changed,
    COUNT(*) FILTER (
      WHERE a.customer_id IS DISTINCT FROM b.customer_id
        OR a.amount_text IS DISTINCT FROM b.amount_text
    ) AS unique_field_corrected_ids
FROM dq_ir_canonical_v1 AS a
JOIN dq_ir_canonical_v2 AS b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id;
~~~

Kỳ vọng:

~~~text
matched_event_ids         = 286
customer_field_changed    =  15
amount_field_changed      =   8
both_fields_changed       =   4
unique_field_corrected_ids=  19
~~~

Trong 15 Customer field changes có 12 blank→C001..C012 và 3 C999→C021..C023. Overlap giữa Customer changes và amount changes là **bốn events B009–B012**. Số logical IDs được sửa field là `15+8−4=19`, không phải 23.

### 21.2. Những expected events mới được nhận

~~~sql
SELECT b.event_id,b.shard
FROM dq_ir_canonical_v2 AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v1 AS a
    WHERE a.tenant_id=b.tenant_id
      AND a.event_id=b.event_id
)
ORDER BY b.shard,b.event_id;
~~~

Kỳ vọng **14 IDs**: B097–B100 (4) và C091–C100 (10). Không ghi 14 này là “14 records sai amount đã được chữa” — chúng là **source completeness/replay events**.

### 21.3. Snapshot AFTER: đối soát mọi expected key

~~~sql
WITH expected AS (
    SELECT
        m.tenant_id,
        m.shard,
        m.shard||lpad(gs::TEXT,3,'0') AS event_id
    FROM dq_ir_manifest_v2 AS m
    CROSS JOIN LATERAL
        generate_series(1,m.expected_n) AS gs
)
SELECT
    e.shard,e.event_id
FROM expected AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_ir_canonical_v2 AS actual
    WHERE actual.tenant_id=e.tenant_id
      AND actual.shard=e.shard
      AND actual.event_id=e.event_id
)
ORDER BY e.shard,e.event_id;
~~~

Kỳ vọng **0 rows**, nhưng chỉ khi publisher manifests, source identity universe và canonicalization đều chính xác. Bảo đảm key equality tốt hơn `COUNT(*)=300` đơn thuần: 300 events có thể chứa duplicate và missing bù nhau nếu chưa có unique key guarantee.

### 21.4. So trước/sau theo metric có scope rõ

~~~sql
WITH before_metrics AS (
  SELECT
    COUNT(*) AS observed_closed,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL OR btrim(customer_id)=''
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_text !~ '^-?[0-9]+$'
    ) AS invalid_amount,
    COUNT(*) FILTER (
      WHERE received_at-event_at>INTERVAL '10 minutes'
    ) AS late_events,
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ) AS orphan_events,
    COUNT(*) FILTER (
      WHERE reference_state='CHECK_TIMEOUT'
    ) AS checker_timeouts
  FROM dq_ir_reference_eval_v1
),
after_metrics AS (
  SELECT
    COUNT(*) AS observed_closed,
    COUNT(*) FILTER (
      WHERE customer_id IS NULL OR btrim(customer_id)=''
    ) AS missing_customer,
    COUNT(*) FILTER (
      WHERE amount_text !~ '^-?[0-9]+$'
    ) AS invalid_amount,
    COUNT(*) FILTER (
      WHERE received_at-event_at>INTERVAL '10 minutes'
    ) AS late_events,
    COUNT(*) FILTER (
      WHERE reference_state='FAIL_ORPHAN'
    ) AS orphan_events,
    0::BIGINT AS checker_timeouts
  FROM dq_ir_reference_eval_v2
)
SELECT 'BEFORE' AS phase,*
FROM before_metrics
UNION ALL
SELECT 'AFTER',*
FROM after_metrics;
~~~

Kỳ vọng:

| Phase | Observed closed | Missing Customer | Invalid amount | Late | Orphan | Checker TIMEOUT |
|---|---:|---:|---:|---:|---:|---:|
| BEFORE | **196** | **12** | **8** | **5** | **3** | **5** |
| AFTER | **300** | **0** | **0** | **5** | **0** | **0** |

**Cảnh báo về thiết kế query:** `checker_timeouts=0` ở AFTER là **giả định được mô phỏng** bởi một evaluation run thành công, không phải phép đếm error từ bảng runner độc lập. Khi triển khai thật, phải lấy từ **rule execution ledger**; nếu runner chưa chạy, không được hardcode 0 rồi công bố recovery.

### 21.5. Assertions cho AFTER

~~~sql
DO $check$
DECLARE
    logical_n INTEGER;
    physical_n INTEGER;
    pass_ref INTEGER;
    invalid_n INTEGER;
    missing_n INTEGER;
    late_n INTEGER;
    conflicts_n INTEGER;
BEGIN
    SELECT COUNT(*) INTO logical_n
    FROM dq_ir_canonical_v2;

    SELECT COUNT(*) INTO physical_n
    FROM dq_ir_deliveries_v2;

    SELECT COUNT(*) INTO pass_ref
    FROM dq_ir_reference_eval_v2
    WHERE reference_state='PASS';

    SELECT COUNT(*) INTO invalid_n
    FROM dq_ir_canonical_v2
    WHERE amount_text !~ '^-?[0-9]+$';

    SELECT COUNT(*) INTO missing_n
    FROM dq_ir_canonical_v2
    WHERE customer_id IS NULL OR btrim(customer_id)='';

    SELECT COUNT(*) INTO late_n
    FROM dq_ir_canonical_v2
    WHERE received_at-event_at
          >INTERVAL '10 minutes';

    SELECT COUNT(*) INTO conflicts_n
    FROM dq_ir_identity_v2
    WHERE payload_variants>1;

    IF logical_n<>300
       OR physical_n<>306
       OR pass_ref<>300
       OR invalid_n<>0
       OR missing_n<>0
       OR late_n<>5
       OR conflicts_n<>0
    THEN
       RAISE EXCEPTION
         'AFTER recovery fixture mismatch';
    END IF;
END
$check$;
~~~

Kỳ vọng assert hoàn tất không ném exception khi chạy đúng synthetic fixture. **Đây là textual example, không phải một lần chạy được xác nhận trong STEP 4.**

## 22. PostgreSQL: bảo vệ lịch sử và biểu diễn kết quả khắc phục

### 22.1. Audit decision ledger tối thiểu

~~~sql
CREATE TEMP TABLE dq_ir_change_evidence (
    change_id TEXT PRIMARY KEY,
    owner_role TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    before_snapshot TEXT NOT NULL,
    after_snapshot TEXT NOT NULL,
    expected_change TEXT NOT NULL,
    evidence_status TEXT NOT NULL
      CHECK (evidence_status IN (
        'ASSUMED_FOR_EXERCISE',
        'VERIFIED',
        'REJECTED'
      ))
);

INSERT INTO dq_ir_change_evidence (
    change_id,owner_role,approval_ref,
    before_snapshot,after_snapshot,
    expected_change,evidence_status
)
VALUES
('CH-MAPPER-01','SOURCE_TRANSFORM_OWNER',
 'APPROVAL-EXERCISE-01',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B001-B016 customer/amount mapping',
 'ASSUMED_FOR_EXERCISE'),
('CH-IDENTITY-02','MDM_STEWARD',
 'APPROVAL-EXERCISE-02',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B021-B023 customer identity correction',
 'ASSUMED_FOR_EXERCISE'),
('CH-SOURCE-03','SOURCE_PLATFORM_OWNER',
 'APPROVAL-EXERCISE-03',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B097-B100 backfill and C close',
 'ASSUMED_FOR_EXERCISE'),
('CH-CHECKER-04','DQ_RUNNER_OWNER',
 'APPROVAL-EXERCISE-04',
 'SNAP-INITIAL','SNAP-RECOVERED',
 'B081-B085 reference check rerun',
 'ASSUMED_FOR_EXERCISE');
~~~

`ASSUMED_FOR_EXERCISE` rất quan trọng: một chuỗi văn bản `APPROVAL-EXERCISE-01` không phải approval thật. Production cần actor identity, signed/authorized change request, input hash, before/after evidence, valid-time, result-generation và downstream ACK.

### 22.2. Outcome supersession và incident closure

Khi re-evaluation phát hiện B010 không còn lỗi Customer và amount, không cập nhật row findings BEFORE từ FAIL sang PASS mất lịch sử. Thay vào đó, giữ:

~~~text
before:
  source_snapshot = SNAP-INITIAL
  event_id=B010
  findings = [MISSING_CUSTOMER, INVALID_AMOUNT_TEXT]
  incident_id=INC-TRANSFORM-EXERCISE
  evaluation_generation=G1

after:
  source_snapshot = SNAP-RECOVERED
  event_id=B010
  typed fields = customer C010, amount 1000
  local rule states = PASS, PASS
  supersedes_generation=G1
  evaluation_generation=G2
  approved_correction_id=CH-MAPPER-01
  source_authority_evidence_ref=...
  consumer_ack_ref=...
~~~

Incident đóng khi evidence và business impact đáp ứng **policy**, không chỉ vì `SELECT ... WHERE FAIL` trả 0 ở một snapshot mới. Có thể một corrected source đã sạch nhưng previous publication vẫn được consumer sử dụng, tạo residual risk phải reconcile.

### 22.3. Cảnh báo số lượng giảm nhờ mất dữ liệu

Nếu AFTER chỉ có 160 events vì pipeline filter bỏ bớt B lỗi, missing/invalid/orphan counts có thể về 0, nhưng đó là **false recovery**. Acceptance phải đồng thời có **source key-set equality**, **rule coverage**, **logical entity conservation**, **no stale result**, **business reconciliation** và **no new regressions**.

### 22.4. Cảnh báo do nâng ngưỡng

Nếu đội trực đổi ngưỡng missing từ 1% lên 10%, 12/196 không còn vượt ngưỡng alert; **dữ liệu vẫn thiếu 12 Customer IDs**. Threshold change cần phê duyệt, effective time và policy version, không phải remediation cho source issue.


## 23. Java 17: mô phỏng BEFORE/AFTER có cùng event identities

PostgreSQL hữu ích khi kiểm theo tập hợp; Java 17 giúp mô hình hóa **per-event evidence, parse state, canonicalization và gating**. Ví dụ sau dùng JDK 17 chuẩn, không cần thư viện ngoài, tạo **cùng fixture A/B/C** và xác minh invariant bằng assertions.

Không có database hoặc network call; code chỉ mô phỏng đúng các số liệu học tập, **không thực hiện sửa source thực hay bắn alerts**. Với production cần persistent key/version ledger, schema registry, source manifests, authority snapshots, transactions, owner approvals, idempotent outbox, consumer ACK và rule runtime health.

### 23.1. Model và source generator

Đặt toàn bộ mã trong một file `IncidentRecoveryDemo.java`:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class IncidentRecoveryDemo {

    static final String TENANT="T1";

    static final Instant EVENT_TIME=
        Instant.parse("2026-12-09T01:00:00Z");

    static final Instant RECEIVED_NORMAL=
        Instant.parse("2026-12-09T01:05:00Z");

    static final Instant RECEIVED_LATE=
        Instant.parse("2026-12-09T01:30:00Z");

    record Event(
        String tenant,
        String shard,
        int seq,
        String eventId,
        String customerId,
        String amountText,
        String currency,
        String paymentStatus,
        Instant eventAt,
        Instant receivedAt,
        String snapshot
    ) {}

    record Delivery(
        String deliveryId,
        Event event
    ) {}

    record DataSet(
        String snapshot,
        List<Delivery> deliveries,
        Map<String,Integer> expected,
        Map<String,Boolean> closed
    ) {}

    static String id(String prefix,int seq) {
        return prefix+String.format(
            Locale.ROOT,"%03d",seq);
    }

    static DataSet generate(boolean recovered) {
        List<Delivery> deliveries=new ArrayList<>();

        Map<String,Integer> expected=Map.of(
            "A",100,"B",100,"C",100);

        Map<String,Boolean> closed=Map.of(
            "A",true,"B",true,"C",recovered);

        String snapshot=recovered
            ? "SNAP-RECOVERED"
            : "SNAP-INITIAL";

        for (String shard : List.of("A","B","C")) {
            int observedLimit;

            if (recovered || "A".equals(shard)) {
                observedLimit=100;
            } else if ("B".equals(shard)) {
                observedLimit=96;
            } else {
                observedLimit=90;
            }

            for (int i=1;i<=observedLimit;i++) {
                String customer=id("C",i);

                if (!recovered && "B".equals(shard)) {
                    if (i<=12) customer=null;

                    if (i>=21 && i<=23) {
                        customer="C999";
                    }
                }

                String amount=
                    (!recovered
                     && "B".equals(shard)
                     && i>=9 && i<=16)
                    ? "1O00" : "1000";

                boolean late=
                    "B".equals(shard)
                    && i>=31 && i<=35;

                Event event=new Event(
                    TENANT,shard,i,
                    id(shard,i),
                    customer,amount,
                    "VND","SUCCESS",
                    EVENT_TIME,
                    late?RECEIVED_LATE
                        :RECEIVED_NORMAL,
                    snapshot);

                deliveries.add(
                    new Delivery(
                        "d1-"+event.eventId(),event));

                // Six at-least-once retries:
                // two physical deliveries, one
                // logical event identity.
                if ("B".equals(shard)
                    && i>=71 && i<=76) {
                    deliveries.add(
                        new Delivery(
                            "d2-"+event.eventId(),event));
                }
            }
        }

        return new DataSet(
            snapshot,List.copyOf(deliveries),
            expected,closed);
    }

    static Map<String,Event> canonical(
        DataSet data
    ) {
        Map<String,Event> byId=
            new LinkedHashMap<>();

        for (Delivery delivery : data.deliveries()) {
            Event current=delivery.event();

            // In this single-tenant fixture,
            // eventId is globally unique.
            Event previous=byId.putIfAbsent(
                current.eventId(),current);

            if (previous!=null
                && !previous.equals(current)) {
                throw new IllegalStateException(
                    "CONFLICTING_DUPLICATE "+
                    current.eventId());
            }
        }

        return byId;
    }

    enum ReferenceState {
        PASS,
        FAIL_ORPHAN,
        NOT_EVALUATED_DEPENDENCY,
        CHECK_TIMEOUT
    }

    static Set<String> customerMaster() {
        Set<String> ids=new HashSet<>();

        for (int i=1;i<=100;i++) {
            ids.add(id("C",i));
        }

        return ids;
    }

    static ReferenceState checkReference(
        Event event,
        Set<String> master,
        boolean recovered
    ) {
        if (event.customerId()==null
            || event.customerId().isBlank()) {
            return ReferenceState
                .NOT_EVALUATED_DEPENDENCY;
        }

        if (!recovered
            && "B".equals(event.shard())
            && event.seq()>=81
            && event.seq()<=85) {
            return ReferenceState.CHECK_TIMEOUT;
        }

        return master.contains(event.customerId())
            ? ReferenceState.PASS
            : ReferenceState.FAIL_ORPHAN;
    }

    record Assessment(
        String snapshot,
        int physicalDeliveries,
        int logicalEvents,
        int closedExpected,
        int closedObserved,
        int confirmedClosedGap,
        int openPendingGap,
        int blankCustomer,
        int invalidAmount,
        int orphanCustomer,
        int lateArrival,
        int checkerTimeout,
        int referencePass,
        int referenceNotEvaluated,
        int extraAttempts,
        int findingRows,
        int uniqueAffectedObserved
    ) {}


    static Assessment assess(
        DataSet data,
        Set<String> customerMaster
    ) {
        Map<String,Event> events=canonical(data);

        Map<String,Integer> attempts=new HashMap<>();

        for (Delivery d : data.deliveries()) {
            attempts.merge(
                d.event().eventId(),1,
                Integer::sum);
        }

        Map<String,Integer> observedByShard=
            new HashMap<>();

        for (Event e : events.values()) {
            observedByShard.merge(
                e.shard(),1,Integer::sum);
        }

        int expectedClosed=0;
        int observedClosed=0;
        int pendingOpen=0;

        for (String shard : List.of("A","B","C")) {
            int expected=data.expected().get(shard);
            int observed=
                observedByShard.getOrDefault(shard,0);

            if (data.closed().get(shard)) {
                expectedClosed+=expected;
                observedClosed+=observed;
            } else {
                pendingOpen+=(expected-observed);
            }
        }

        int blank=0;
        int invalidAmount=0;
        int orphan=0;
        int late=0;
        int timeout=0;
        int refPass=0;
        int refDependency=0;
        int findingRows=0;

        Set<String> affected=new HashSet<>();

        boolean recovered=
            "SNAP-RECOVERED".equals(
                data.snapshot());

        for (Event e : events.values()) {
            if (!data.closed().get(e.shard())) {
                // Source OPEN: do not call
                // final per-partition DQ metrics.
                continue;
            }

            if (e.customerId()==null
                || e.customerId().isBlank()) {
                blank++;
                findingRows++;
                affected.add(e.eventId());
            }

            if (e.amountText()==null
                || !e.amountText()
                    .matches("-?[0-9]+")) {
                invalidAmount++;
                findingRows++;
                affected.add(e.eventId());
            }

            if (Duration.between(
                e.eventAt(),e.receivedAt())
                .compareTo(Duration.ofMinutes(10))>0) {
                late++;
                findingRows++;
                affected.add(e.eventId());
            }

            ReferenceState ref=checkReference(
                e,customerMaster,recovered);

            switch (ref) {
                case PASS -> refPass++;
                case FAIL_ORPHAN -> {
                    orphan++;
                    findingRows++;
                    affected.add(e.eventId());
                }
                case CHECK_TIMEOUT -> timeout++;
                case NOT_EVALUATED_DEPENDENCY ->
                    refDependency++;
            }

            if (attempts.get(e.eventId())>1) {
                // Transport finding, not a second
                // payment amount/business event.
                findingRows++;
                affected.add(e.eventId());
            }
        }

        return new Assessment(
            data.snapshot(),
            data.deliveries().size(),
            events.size(),
            expectedClosed,observedClosed,
            expectedClosed-observedClosed,
            pendingOpen,
            blank,invalidAmount,orphan,late,
            timeout,refPass,refDependency,
            data.deliveries().size()-events.size(),
            findingRows,affected.size());
    }

    static void require(
        long actual,long expected,String name
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                name+": expected="+expected+
                " actual="+actual);
        }
    }

    static void require(
        boolean result,String name
    ) {
        if (!result) {
            throw new AssertionError(name);
        }
    }

    static String percentage(
        long numerator,long denominator
    ) {
        if (denominator<=0) return "N/A";

        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    record Comparison(
        int matchedIds,
        int customerChanged,
        int amountChanged,
        int bothChanged,
        int anyFieldChanged,
        int newIds
    ) {}

    static Comparison compare(
        Map<String,Event> before,
        Map<String,Event> after
    ) {
        int matched=0;
        int customerChanged=0;
        int amountChanged=0;
        int both=0;
        int any=0;

        for (Map.Entry<String,Event> entry :
            before.entrySet()) {

            Event old=entry.getValue();
            Event current=after.get(entry.getKey());

            if (current==null) {
                throw new AssertionError(
                    "Old event vanished "+
                    entry.getKey());
            }

            matched++;

            boolean changedCustomer=
                !Objects.equals(
                    old.customerId(),
                    current.customerId());

            boolean changedAmount=
                !Objects.equals(
                    old.amountText(),
                    current.amountText());

            if (changedCustomer) customerChanged++;
            if (changedAmount) amountChanged++;

            if (changedCustomer && changedAmount) {
                both++;
            }

            if (changedCustomer || changedAmount) {
                any++;
            }

            // Event-time and physical receipt
            // must not be silently rewritten.
            require(
                Objects.equals(
                    old.eventAt(),
                    current.eventAt()),
                "event time unchanged "+
                old.eventId());

            require(
                Objects.equals(
                    old.receivedAt(),
                    current.receivedAt()),
                "receipt time unchanged "+
                old.eventId());
        }

        int additions=after.size()-matched;

        return new Comparison(
            matched,customerChanged,
            amountChanged,both,any,additions);
    }

    record ClosureEvidence(
        boolean sourceManifestClosed,
        boolean exactExpectedKeysPresent,
        boolean criticalRulesCompleted,
        boolean remainingCriticalFailsResolved,
        boolean sideEffectsReconciled,
        boolean consumerAcknowledged,
        boolean stableFollowupWindow,
        boolean ownerApproved
    ) {}

    static boolean canResolve(
        ClosureEvidence e
    ) {
        return e.sourceManifestClosed()
            && e.exactExpectedKeysPresent()
            && e.criticalRulesCompleted()
            && e.remainingCriticalFailsResolved()
            && e.sideEffectsReconciled()
            && e.consumerAcknowledged()
            && e.stableFollowupWindow()
            && e.ownerApproved();
    }

    public static void main(String[] args) {
        DataSet baseline=generate(false);
        DataSet repaired=generate(true);

        Set<String> master=customerMaster();

        Assessment before=assess(baseline,master);
        Assessment after=assess(repaired,master);

        require(before.logicalEvents(),286,
            "before logical events");
        require(before.physicalDeliveries(),292,
            "before delivery attempts");
        require(before.closedExpected(),200,
            "before expected CLOSED");
        require(before.closedObserved(),196,
            "before observed CLOSED");
        require(before.confirmedClosedGap(),4,
            "before closed gap");
        require(before.openPendingGap(),10,
            "before pending C");
        require(before.blankCustomer(),12,
            "before blank Customer");
        require(before.invalidAmount(),8,
            "before invalid amount");
        require(before.orphanCustomer(),3,
            "before orphan Customer");
        require(before.lateArrival(),5,
            "before historical late");
        require(before.checkerTimeout(),5,
            "before checker timeout");
        require(before.referencePass(),176,
            "before reference pass");
        require(before.referenceNotEvaluated(),12,
            "before reference dependency");
        require(before.extraAttempts(),6,
            "before extra deliveries");
        require(before.findingRows(),34,
            "before findings");
        require(before.uniqueAffectedObserved(),30,
            "before unique affected");

        require(after.logicalEvents(),300,
            "after logical events");
        require(after.physicalDeliveries(),306,
            "after delivery attempts");
        require(after.closedExpected(),300,
            "after expected CLOSED");
        require(after.closedObserved(),300,
            "after observed CLOSED");
        require(after.confirmedClosedGap(),0,
            "after no closed gap");
        require(after.openPendingGap(),0,
            "after no pending source");
        require(after.blankCustomer(),0,
            "after no missing Customer");
        require(after.invalidAmount(),0,
            "after no invalid amount");
        require(after.orphanCustomer(),0,
            "after no Customer orphan");
        require(after.lateArrival(),5,
            "after preserve historical lateness");
        require(after.checkerTimeout(),0,
            "after checker recovered");
        require(after.referencePass(),300,
            "after reference PASS");
        require(after.referenceNotEvaluated(),0,
            "after reference dependencies");
        require(after.extraAttempts(),6,
            "after raw delivery history");
        require(after.findingRows(),11,
            "after historical late+delivery findings");
        require(after.uniqueAffectedObserved(),11,
            "after 11 distinct historical issues");

        Comparison changed=compare(
            canonical(baseline),
            canonical(repaired));

        require(changed.matchedIds(),286,
            "matched before/after");
        require(changed.customerChanged(),15,
            "Customer field changes");
        require(changed.amountChanged(),8,
            "Amount field changes");
        require(changed.bothChanged(),4,
            "Both fields changed");
        require(changed.anyFieldChanged(),19,
            "Unique field-corrected IDs");
        require(changed.newIds(),14,
            "New expected event IDs");

        int refEligibleBefore=
            before.closedObserved()
            -before.referenceNotEvaluated();

        int refCompletedBefore=
            before.referencePass()
            +before.orphanCustomer();

        require(refEligibleBefore,184,
            "before eligible references");
        require(refCompletedBefore,179,
            "before completed references");

        ClosureEvidence incompleteEvidence=
            new ClosureEvidence(
                true,true,true,true,
                false,false,false,true);

        require(
            !canResolve(incompleteEvidence),
            "Incident must stay open without ACK");

        // Entirely assumed evidence for learning.
        // Never infer this from the metric table alone.
        ClosureEvidence approvedAfter=
            new ClosureEvidence(
                true,true,true,true,
                true,true,true,true);

        require(
            canResolve(approvedAfter),
            "Closure conditions satisfied in exercise");

        System.out.printf(Locale.ROOT,
            "BEFORE physical=%d logical=%d "+
            "closed=%d/%d closed_gap=%d "+
            "open_pending=%d%n",
            before.physicalDeliveries(),
            before.logicalEvents(),
            before.closedObserved(),
            before.closedExpected(),
            before.confirmedClosedGap(),
            before.openPendingGap());

        System.out.printf(Locale.ROOT,
            "BEFORE blank=%d invalid=%d orphan=%d "+
            "late=%d timeout=%d ref_pass=%d "+
            "findings=%d affected=%d%n",
            before.blankCustomer(),
            before.invalidAmount(),
            before.orphanCustomer(),
            before.lateArrival(),
            before.checkerTimeout(),
            before.referencePass(),
            before.findingRows(),
            before.uniqueAffectedObserved());

        System.out.printf(Locale.ROOT,
            "BEFORE ref_coverage=%s "+
            "ref_pass_given_completed=%s%n",
            percentage(
                refCompletedBefore,refEligibleBefore),
            percentage(
                before.referencePass(),
                refCompletedBefore));

        System.out.printf(Locale.ROOT,
            "AFTER physical=%d logical=%d "+
            "closed=%d/%d missing=%d invalid=%d "+
            "orphan=%d timeout=%d ref_pass=%d "+
            "historical_late=%d%n",
            after.physicalDeliveries(),
            after.logicalEvents(),
            after.closedObserved(),
            after.closedExpected(),
            after.blankCustomer(),
            after.invalidAmount(),
            after.orphanCustomer(),
            after.checkerTimeout(),
            after.referencePass(),
            after.lateArrival());

        System.out.printf(Locale.ROOT,
            "COMPARE matched=%d new_ids=%d "+
            "customer_changed=%d amount_changed=%d "+
            "both=%d changed_unique=%d%n",
            changed.matchedIds(),
            changed.newIds(),
            changed.customerChanged(),
            changed.amountChanged(),
            changed.bothChanged(),
            changed.anyFieldChanged());

        System.out.printf(Locale.ROOT,
            "CLOSURE before_ack=%s "+
            "after_full_approval=%s%n",
            canResolve(incompleteEvidence),
            canResolve(approvedAfter));
    }
}
~~~

### 23.2. Đầu ra kỳ vọng khi người học chạy

~~~text
BEFORE physical=292 logical=286 closed=196/200 closed_gap=4 open_pending=10
BEFORE blank=12 invalid=8 orphan=3 late=5 timeout=5 ref_pass=176 findings=34 affected=30
BEFORE ref_coverage=97.28% ref_pass_given_completed=98.32%
AFTER physical=306 logical=300 closed=300/300 missing=0 invalid=0 orphan=0 timeout=0 ref_pass=300 historical_late=5
COMPARE matched=286 new_ids=14 customer_changed=15 amount_changed=8 both=4 changed_unique=19
CLOSURE before_ack=false after_full_approval=true
~~~

**Quan trọng:** Output này là **kết quả mong đợi bằng suy luận trên synthetic fixture**; ở bước soạn bài không thực thi hay biên dịch Java. Class mô phỏng `ClosureEvidence` bằng booleans, **không phải chứng nhận có ACK thật**. Trong production, từng boolean phải được chứng minh qua immutable evidence refs/approval và không được tự đặt TRUE.

### 23.3. Điều gì khác khi triển khai production?

- `Map<String,Event>` chỉ dùng đơn tenant/namespace; production cần composite keys tenant/source/business version.
- `Event.equals` trên immutable record giúp phát hiện conflicting retry trong demo; production cần canonical payload comparison có source version/hash và retention.
- `generate` dựng raw đúng fixture, không chứng minh publisher đã phát đủ 300 events ngoài thực tế.
- `CHECK_TIMEOUT` được mô phỏng theo ID; production lấy từ execution ledger và deadline/trace.
- `referencePass=300` ở AFTER được suy trên assumption checker đã chạy và master CLOSED; không thay actual query execution evidence.
- `matchedIds` chỉ so các events tồn tại ở BOTH; phải báo thêm 14 new IDs, và đảm bảo **không có old IDs biến mất**.
- `Duration` tính theo `Instant`, không so prefix thời gian hay đổi timestamps để bỏ historical late findings.
- `findings=11` ở AFTER gồm **6 transport duplicate deliveries và 5 historical late events**, không phải 11 new monetary defects. Quyết định incident closure dựa trên **idempotent side-effect proof và SLA follow-up**, không chỉ bằng số zero.
- `ClosureEvidence` giữ điều kiện toàn diện; trong hệ thật cần policy version, evidence signature, change approvals, consumer ACK generation, external settlement reconciliation.
- Nếu có decimal money, cần `BigDecimal` hoặc integer minor units với currency/rounding policy; đừng dùng `double` để tính settlement accuracy.
- Code không mở incident, gửi notification hay sửa DB. Phần vận hành là quy trình điều phối và thử nghiệm bên ngoài class.


## 24. Điều phối incident và phân quyền phục hồi

Tám alert candidates có thể thuộc một **parent incident chất lượng toàn nguồn** nhưng vẫn cần các **workstreams riêng**, với root-cause evidence và tiêu chí đóng độc lập. Không tự suy tám nguyên nhân từ tám cảnh báo.

| Workstream | Owner chịu trách nhiệm | Chứng cứ phục hồi riêng |
|---|---|---|
| TRANSFORM_SCHEMA H1/H2 | Producer/transform owner | Raw source vs build cũ/mới, B001–B016 được sửa, regression tests |
| SOURCE_COMPLETENESS H3/H4 | Publisher + ingestion | B097–B100 backfill; C091–C100 đến đủ, manifest CLOSED |
| CUSTOMER_REFERENCE | MDM steward/producer | C999 được xác minh sửa B021–B023, đúng tenant/snapshot |
| TRANSPORT_IDEMPOTENCY H5 | Payment platform/consumer | B071–B076 một business effect mỗi ID; raw retries giữ audit |
| CHECKER_AVAILABILITY H6 | DQ runner/DBA | B081–B085 có terminal evaluation, không còn ghost queries |
| TIMELINESS H7 | Source/queue owner | 5 historical lateness giữ nguyên, canary cohort mới đúng SLA |
| PUBLICATION | Data product/business owner | New result generation, consumer ACK, downstream reconciliation |

### 24.1. Vòng đời và quyền hạn

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> ACKED: Người trực nhận
    ACKED --> MITIGATING: Containment + điều tra
    MITIGATING --> REVALIDATING: Approved correction/replay
    REVALIDATING --> MITIGATING: Acceptance failed
    REVALIDATING --> MONITORING: Source/rules/consumers đủ bằng chứng
    MONITORING --> RESOLVED: Follow-up stable + owner approval
    RESOLVED --> REOPENED: Recurrent incident theo policy
    REOPENED --> MITIGATING: Generation mới
~~~

**ACKED** chỉ xác nhận người nhận. **MITIGATING** có thể bao gồm HOLD full-scope, quarantine có kiểm soát và bounded retry. **REVALIDATING** chỉ được bắt đầu khi có source/ref/policy versions và approved actions. **MONITORING** đòi các kiểm tra quan trọng đã hoàn tất; **RESOLVED** còn phải có required consumer ACK và residual-risk acceptance. Không dùng việc alert biến mất vì dashboard timeout làm bằng chứng closed.

### 24.2. Mốc vận hành trong ví dụ

| Chỉ số một incident | Mốc | Giá trị |
|---|---|---:|
| Detection delay của source-close SLA | 09:20→09:25 | **5 phút** |
| Time to acknowledge | 09:25→09:28 | **3 phút** |
| Time to containment | 09:25→09:33 | **8 phút** |
| Time to local revalidation | 09:25→10:35 | **70 phút** |
| Revalidation→consumer ACK | 10:35→10:45 | **10 phút** |
| Incident first-seen→closure | 09:25→11:15 | **110 phút** |

Đây là **một tình huống đơn**, không phải `MTTD/MTTA/MTTR` trung bình tổ chức. Khi thống kê nhiều incidents phải có cohort, definition và cách xử lý unresolved/censored incidents.

### 24.3. Mẫu handover cho ca trực

~~~text
incident_id, first_seen, last_seen, severity, current_state
asset, tenant, business_window, snapshot_and_policy_versions
confirmed_source_gaps, pending_source_gaps
confirmed_field_failures, reference_unknowns, transport_retries
primary_owner, backup_owner, escalation_deadline
current_business_gate, affected_consumer_scope
source_manifest_ref, raw_evidence_ref, rule_execution_ref
hypotheses, confirmed_cause_ids, rejected_hypotheses
approved_change_ids, replay_idempotency_keys
before_after_metrics_ref, downstream_ack_ref
next_action_and_owner, next_update_due, residual_risk
~~~

Một status update cần nói rõ **đã biết gì, chưa biết gì, đang bảo vệ gì và điều kiện tiếp theo**; không tuyên bố producer có lỗi chỉ vì sự cố bắt đầu gần một lần deploy.

## 25. Runbook ngắn cho từng nhóm lỗi trong diễn tập

### 25.1. SOURCE_COMPLETENESS: B thiếu bốn keys dù CLOSED

**Detect:** `B=96/100 CLOSED`. **Verify:** expected key anti-join trả B097–B100, kiểm source publisher and sink offset trace. **Contain:** HOLD full-scope FINAL. **Repair:** backfill approved source events, durable sink commit trước checkpoint advance, replay idempotent. **Recheck:** expected key-set equality và required checks trên bốn keys mới. **Close:** consumer reconciled, không còn missing/duplicate business effects.

Không tự tạo bốn records `amount=1000` nếu không có publisher source evidence.

### 25.2. SOURCE_READINESS: C OPEN quá deadline

**Detect:** 09:25 C OPEN 90/100, deadline 09:20. **Verify:** producer backlog/watermark/manifest. **Contain:** 10 IDs pending không là FINAL missing. **Repair:** publisher gửi đủ C091–C100 và chốt CLOSED/EXHAUSTIVE. **Recheck:** source key-set + DQ rule completeness trên C. **Close:** scope có thể phát hành theo consumer contract. Không tự sửa control flag để xóa alert.

### 25.3. VALIDITY: amount `1O00`

**Detect:** B009–B016 invalid integer. **Verify:** raw upstream, serializer/transform version, parser lexical contract, compare cùng input qua old/new builds. **Contain:** giữ affected money actions. **Repair:** approved correction từ source authority. **Recheck:** integer parse, amount positivity, currency, reference và settlement checks được áp lại. **Close:** không còn invalid keys trên new generation và regression tests pass. Không gán `1O00→1000` bằng suy đoán.

### 25.4. CUSTOMER_REFERENCE: C999

**Detect:** B021–B023 nonblank C999, master CLOSED không tồn tại. **Verify:** tenant/namespace, customer authority, valid-time, duplicate parent. **Contain:** hold identity-critical actions. **Repair:** chỉ sửa thành C021–C023 khi authority xác nhận. **Recheck:** đúng một eligible parent, downstream identity proof. **Close:** reference outcomes PASS và correction history được giữ; không tạo “ghost C999”.

### 25.5. TRANSPORT_DUPLICATE: sáu extra deliveries

**Detect:** B071–B076 có hai attempts/ID. **Verify:** source version, canonical payload hash, ACKs và effect ledger. **Contain:** idempotency gate, không charge lại. **Repair:** ACK/retry protocol hoặc unique sink/upsert, không xóa raw evidence. **Recheck:** one accepted financial effect/logical payment, no double counting. **Close:** business effects reconciled.

### 25.6. TIMELINESS: năm events nhận trễ

**Detect:** B031–B035 có latency 30 phút, vượt 10 phút. **Verify:** event/produced/ingested times, clocks, offsets, queue trace. **Contain:** cảnh báo stale consumer decisions; xử lý late correction theo contract. **Repair:** queue/buffer/clock nguyên nhân thật cho cohorts tiếp theo. **Recheck:** canary latency and watermark; **giữ 5 historical late findings**. **Close:** owner chấp nhận impact lịch sử và theo dõi kỳ sau ổn định, không sửa event time.

### 25.7. CHECK_EXECUTION: năm lookup timeout

**Detect:** B081–B085 reference checks không hoàn tất. **Verify:** runner/DB pool, query deadline, cancellation, ref readiness. **Contain:** UNKNOWN; critical gate HOLD. **Repair:** bounded retry, restore capacity, đảm bảo không có ghost backend queries. **Recheck:** năm terminal PASS/FAIL có evidence và full reference coverage. **Close:** execution ledger và backend health ổn định, không tự gắn năm orphan giả.

### 25.8. PUBLICATION: consumer chưa ACK

**Detect:** source/rules đã hoàn tất nhưng old report vẫn FINAL, hoặc corrected report chưa được nhận. **Verify:** evaluation generation, publish/outbox ID, consumer ACK. **Contain:** đánh dấu old version stale, hạn chế quyết định quan trọng. **Repair:** versioned restatement và idempotent notification. **Recheck:** đúng consumer đã nhận/đối soát corrected version. **Close:** có ACK hoặc approved exception, không chỉ “đã gửi”.

## 26. Tiêu chí xác minh phục hồi: chấp nhận theo nhiều tầng

| Chứng cứ | BEFORE | AFTER giả định | Điều phải chứng minh |
|---|---|---|---|
| Source complete | 2/3 CLOSED | 3/3 CLOSED | Publisher approved manifests |
| Expected key sets | 4 confirmed missing,10 pending | 0 missing,0 pending | Exact expected→actual reconciliation |
| Logical uniqueness | 6 extra deliveries, 0 conflicts | 6 extra, 0 conflicts | Dedupe + effect ledger, không double charge |
| Customer ID | 12 FAIL | 0 FAIL | Per-key source correction |
| Integer representation | 8 FAIL | 0 FAIL | Raw, parser policy, typed values |
| Customer referential | 176 PASS,3 FAIL,5 TIMEOUT,12 dependency | 300 PASS | Authority CLOSED, 300 completed checks |
| Timeliness | 5 historical late | 5 historical late | Không xóa lịch sử; canary mới đạt SLA |
| Accuracy vs external settlement | UNKNOWN | UNKNOWN trong fixture | PSP/bank evidence nếu business-critical |
| Publication | HOLD full-scope | Có thể FINAL | Versioned result + consumer ACK |
| Stability | Chưa đủ | Giả định đến 11:15 | Nhiều windows không regression |
| Owner approval | Chưa | Giả định có | Authorized decision, residual risk |

### 26.1. Bốn mức bằng chứng

- **E0 — Dashboard-only:** một ảnh màn hình “green”, chưa đủ.
- **E1 — Aggregate-level:** metric mới có tử/mẫu, nhưng thiếu per-key history.
- **E2 — Entity-level:** per-key before/after, source versions, rule outcomes và authority.
- **E3 — Operational-level:** E2 + source readiness, checker coverage, idempotency, consumer reconciliation và approval.
- **E4 — Durable recovery:** E3 + canary, prevention action/test và monitoring stability.

Đây là mô hình đào tạo, không phải chuẩn pháp lý. Đối với tài chính, còn có thể cần bank/PSP settlement evidence và owner phê duyệt trước khi đóng incident.

### 26.2. Phản chứng chống phục hồi giả

- **Nếu bỏ 12 events blank khỏi input**, missing rate sẽ giảm, nhưng source key coverage giảm: không được đóng.
- **Nếu nới regex chấp nhận chữ O**, invalid rate giảm, nhưng value type semantics có thể sai: không được đóng.
- **Nếu bỏ các lookup timeout khỏi denominator**, conditional pass đẹp hơn nhưng coverage thấp: không được đóng.
- **Nếu đổi ngưỡng lên 10%**, alerts im lặng nhưng 12 blank vẫn còn: không được đóng.
- **Nếu xóa sáu delivery retries khỏi raw audit**, chỉ số attempts giảm nhưng không kiểm được side effects: chưa đủ.
- **Nếu đổi `received_at` thành `event_at`**, 5 late biến mất do sửa lịch sử: false recovery.
- **Nếu bỏ C khỏi reporting scope mà không đổi nhãn**, report có thể green trên A/B nhưng không phải full-scope: thiếu bằng chứng.
- **Nếu consumer chưa ACK**, source recovery chưa chắc business recovery: incident tiếp tục mở.

### 26.3. So theo cohort bất biến và cohort mới

Trên 286 IDs giao nhau, có 19 field-corrected IDs (15 Customer field changes, 8 amount changes, 4 overlap). Có 14 newly observed expected IDs sau phục hồi. Metric before `12/196` và after `0/300` không so được mà bỏ qua thay đổi mẫu số. Phải báo thêm **before/after trên matched B/A cohorts**, kết quả các keys mới, và policy/source snapshot cùng version.

## 27. Theo dõi tái phát và hành động cải tiến

| KPI | Grain/denominator | Tác dụng |
|---|---|---|
| `closed_source_key_coverage` | Expected CLOSED keys | Không che nguồn thiếu bằng counts |
| `open_partition_age` | Deadline và checkpoint | Cảnh báo readiness |
| `missing_customer_rate` | Applicable closed observed logical IDs | Completeness |
| `invalid_amount_text_rate` | Applicable typed-field source rows | Representation validity |
| `reference_evaluation_coverage` | Planned nonblank keys | Không coi UNKNOWN là FAIL/PASS |
| `reference_orphan_given_completed` | Completed reference checks | Chất lượng conditional |
| `extra_delivery_attempts` | Physical vs logical event count | Transport retry/idempotency |
| `duplicate_business_effects` | Business effect ledger | Đúng rủi ro double charge |
| `arrival_late_rate` | Typed event/receipt timestamps | Timeliness |
| `stale_publications` | Outbox/consumer versions | Publication quality |
| `consumer_ack_latency` | Correction publish→ACK | Business reconciliation |
| `repeat_incident_rate` | Verified causes over windows | Độ bền khắc phục |
| `MTTD/MTTA/MTTR` | Định nghĩa incident cohort | Hiệu quả vận hành |

### 27.1. Canary sau fix

Một cohort mới giả lập có **100 logical expected keys**, source CLOSED đủ 100, 0 Customer blank, 0 invalid amount, 0 reference orphan, 0 checker timeout và 0 late. Nó hỗ trợ kết luận **không tái phát trong cohort thử**, không chứng minh sự cố sẽ không bao giờ quay lại, hay amount đã được ngân hàng xác thực.

Nếu 100 events có **30 reference checks timeout và 0 known FAIL**, coverage chỉ `70/100=70%`; không tuyên bố mọi customer reference PASS. Nếu có delivery retry nhưng one business effect per key, báo extra attempts và effect ledger **hai số khác nhau**.

### 27.2. Bảng hành động phòng ngừa

| Improvement | Owner | Acceptance test |
|---|---|---|
| Contract test cho mapper/serializer | Producer/transform | B001–B016 v1/v2 same raw parity; không null/`1O00` |
| Canary side-by-side trước rollout | Release owner | Per-field delta và rule regressions được review |
| Closed manifest exact-key check | Source/data platform | B097–B100 gap kích hoạt HOLD |
| Atomic checkpoint/sink recovery | Ingestion owner | Inject flush failure, replay không mất/nhân event |
| Delivery idempotent effect guard | Payment platform | Same payload twice → one accepted effect |
| Reference timeout/coverage alert | DQ runner/DBA | Five timed-out checks → UNKNOWN/HOLD |
| Event-time SLA instrumentation | Source/queue | 5 delayed events vẫn reported; future cohort on-time |
| Versioned publication + ACK | Product/consumer owner | No premature RESOLVED khi ACK thiếu |
| Incident response/tabletop | DQ governance | Đúng triage, owner, audit và escalations |

Mỗi hành động có **owner, thời hạn, kiểm thử chấp nhận và phiên bản thay đổi**, không chỉ ghi “đã theo dõi”. Khi root cause được xác nhận, tách **lỗi tạo ra sự cố** khỏi **lỗ hổng phát hiện và phòng ngừa**; ví dụ mapper sai không giải thích tại sao thiếu source bị che bởi count vật lý.


## 28. Bài tập độc lập: sự cố của `SUBSCRIPTION_EVENTS`

Một đội khác vận hành data product `SUBSCRIPTION_EVENTS`, tenant `SHOP_X`, có ba phân vùng **X, Y, Z**. Mỗi shard có **40 expected logical event IDs**, tương ứng `X001–X040, Y001–Y040, Z001–Z040`. Tất cả raw events chuẩn có Customer IDs thuộc master `D001–D040`, amount text `"500"` VND, timestamps parse được và latency 5 phút. Reference master **CLOSED/EXHAUSTIVE**, trừ các lookup cố ý TIMEOUT trong checker. Chỉ quan sát facts của nguồn trước khi gắn root cause; mỗi lỗi có thể độc lập.

### 28.1. Manifest tại checkpoint

| Partition | Expected | Observed logical | Source state | Ghi chú |
|---|---:|---:|---|---|
| X | 40 | **40** | CLOSED | Key-set đủ theo fixture |
| Y | 40 | **38** | CLOSED | Y039–Y040 vắng mặt, confirmed missing-by-key |
| Z | 40 | **30** | **OPEN quá deadline** | Z031–Z040 pending; chưa final missing |
| **Tổng** | **120** | **108** | 2 CLOSED,1 OPEN | **12 apparent gap** |

Do **ba sự kiện Y030–Y032 có thêm một identical delivery attempt**, số **physical deliveries=111** trong khi logical observed=108. Trên hai partitions CLOSED, expected=80, observed logical=78, physical=81.

### 28.2. Lỗi cố ý trên Y001–Y038

| Nhóm | Affected IDs | Count | State |
|---|---|---:|---|
| Missing Customer ID | Y001–Y005 | **5** | Field completeness FAIL |
| Amount text `"5OO"` (hai chữ O) | Y004–Y007 | **4** | Conversion validity FAIL |
| Customer ref key `D999`, master CLOSED không có | Y010–Y011 | **2** | Referential FAIL |
| Ingest trễ 30 phút, SLA 10 phút | Y020–Y022 | **3** | Timeliness FAIL |
| Identical delivery retries | Y030–Y032 | **3** | Transport duplicates, not new business events |
| Customer-reference CHECK_TIMEOUT | Y034–Y035 | **2** | UNKNOWN/CHECK_EXECUTION |
| Missing source keys trong Y CLOSED | Y039–Y040 | **2** | Confirmed source completeness gap |
| Pending source keys Z OPEN | Z031–Z040 | **10** | UNKNOWN final completeness |

**Hai events Y004–Y005 có đồng thời missing Customer và invalid amount**. Các nhóm còn lại không overlap theo ID. Không có lỗi currency/status hay Customer valid-time trong bài tập này. Nếu người học thêm điều kiện khác phải chỉ rõ nó là giả định mới và version hóa rule.

### 28.3. Trạng thái phục hồi giả định

Sau khi các nhóm có authority sửa lỗi:

- X/Y/Z đều CLOSED, mỗi shard có **40 logical events**; tổng **120**.
- Y001–Y005 có Customer IDs `D001–D005`; Y004–Y007 có amount text `"500"`; Y010–Y011 được confirmed correction sang `D010–D011`.
- Y039–Y040 và Z031–Z040 được nguồn bổ sung, tổng **12 newly observed IDs**.
- Y034–Y035 reference checks hoàn tất; toàn bộ **120/120** Customer references PASS.
- Ba duplicate physical deliveries Y030–Y032 **vẫn có raw history**, canonical logical count không đổi.
- Ba late events Y020–Y022 **vẫn late trong lịch sử**; canary tương lai cần đo riêng.
- Physical deliveries ở snapshot phục hồi là **123** (`120+3 retries`). Không kết luận external settlement accurate từ fixture.

### 28.4. Thông tin sẵn có cho diễn tập

- Source publisher confirms Y CLOSED dù chỉ 38/40 observed; exact key universe được liệt kê.
- Z deadline đã qua nhưng chưa có close evidence; absence Z031–Z040 không được gọi data missing-final.
- Reference master D001–D040 CLOSED và đúng namespace của SHOP_X.
- Amount là signed integer ASCII nhưng hợp đồng business SUCCESS yêu cầu >0. `"5OO"` chưa parse được; không tự gắn positive/negative outcome.
- TIMEOUT được giả lập đúng ở Y034/Y035, không chứng minh Customer D034/D035 tồn tại hay không thông qua timeout; master có các IDs đó, có thể xác minh lại sau khi runner hồi phục.
- Không có consumer ACK thật trong bài; khi hỏi đóng incident, cần giả định explicit approved evidence hoặc giữ mở.

## 29. 50 câu hỏi diễn tập theo vòng đời sự cố

### 29.1. Phạm vi và phát hiện

1. Có bao nhiêu expected logical events ở toàn nguồn?
2. Có bao nhiêu observed logical events và physical deliveries tại checkpoint?
3. Số extra physical delivery attempts là bao nhiêu, thuộc IDs nào?
4. Có bao nhiêu CLOSED partitions, expected CLOSED và observed CLOSED?
5. Tính confirmed closed-source count gap và xác định keys.
6. Tính pending-source gap ở Z; vì sao không gọi là missing FINAL?
7. Tính apparent gap toàn nguồn và phân rã confirmed/pending.
8. Nếu chỉ dựa vào `COUNT(*)` raw deliveries, apparent gap bị tính sai thành bao nhiêu?
9. Nếu count observed bằng expected nhưng có duplicate bù thiếu, kiểm gì để phát hiện?
10. Lập hai population khác nhau dùng cho source completeness và field quality metrics.

### 29.2. Rule outcomes, metric và overlap

11. Tính Customer missing rate trên closed observed logical events.
12. Tính invalid amount text rate trên closed observed.
13. Tính late receipt rate trên closed observed.
14. Tính confirmed closed-source gap rate trên expected CLOSED.
15. Tính Customer-reference eligible population sau khi loại missing child IDs.
16. Đếm completed reference checks, CHECK_TIMEOUT và confirmed orphans.
17. Đếm Customer-reference PASS trên closed cohort.
18. Tính reference evaluation coverage trên eligible nonblank IDs.
19. Tính reference PASS given completed.
20. Tính known reference PASS share trên toàn closed observed.
21. Có bao nhiêu records đồng thời thiếu Customer và invalid amount?
22. Số unique affected observed events với confirmed **field/reference/timeliness FAIL** là bao nhiêu?
23. Nếu tính thêm duplicate-delivery affected keys, có bao nhiêu distinct impacted observed logical IDs?
24. Có bao nhiêu finding rows trong năm nhóm confirmed data/transport, và vì sao khác unique IDs?
25. Có được cộng 2 checker timeouts vào số confirmed orphan không?

### 29.3. Điều tra nguyên nhân và containment

26. Missing Customer Y001–Y005 và invalid amount Y004–Y007 có thể có chung root cause không? Cần evidence gì?
27. Có thể suy Y039–Y040 là lỗi producer chỉ từ count gap không?
28. Phân biệt Y039–Y040 và Z031–Z040 theo source readiness.
29. Y030–Y032 retries có chứng minh ba khoản thu tiền mới không?
30. Nếu sau recovery không còn invalid amount nhưng giảm số event được quan sát, có được tuyên bố phục hồi không?
31. Vì sao `"5OO"` là conversion error chứ không phải business amount≤0?
32. Y010–Y011 `D999` là orphan trong điều kiện nào? Nếu master OPEN thì khác thế nào?
33. Nếu Customer-reference runner TIMEOUT, publication nên phản ánh trạng thái nào?
34. Owner nào được quyền sửa Customer mapping/amount, ai chịu trách nhiệm CHECK_TIMEOUT?
35. Đề xuất hành động HOLD/QUARANTINE/PROVISIONAL phù hợp với consumer critical vs noncritical.

### 29.4. So trước–sau và triển khai

36. Sau approved repair có bao nhiêu logical events và physical deliveries?
37. Có bao nhiêu new event IDs, phân rã theo Y và Z?
38. Có bao nhiêu Customer-field changes ở các IDs đã thấy trước đó?
39. Có bao nhiêu amount-field changes; trong đó bao nhiêu overlap Customer changes?
40. Có bao nhiêu unique events được sửa ít nhất một raw field?
41. Các chỉ số blank, invalid, orphan và reference timeout AFTER là gì?
42. Reference evaluation coverage AFTER là bao nhiêu?
43. Lateness AFTER phải là mấy events, và vì sao không thể tự về 0?
44. Viết phác thảo PostgreSQL anti-join tìm missing keys chỉ ở CLOSED partitions.
45. Viết phác thảo Java 17 tách logical IDs với physical delivery attempts.

### 29.5. Đóng và ngăn tái phát

46. Các điều kiện tối thiểu trước khi đóng incident ngoài `0 invalid amount` là gì?
47. Nếu corrected publication đã phát nhưng consumer chưa ACK, có được đóng chưa?
48. Nêu 12 ca golden tests cần có cho tình huống này.
49. Tính detection delay nếu source-close deadline 09:20 và alert phát hiện 09:27; tính ACK latency nếu ACK 09:32.
50. Viết một bản tin stakeholder trung thực với counts, denominators, UNKNOWN và kế hoạch khắc phục.

**Gợi ý:** Trước khi xem đáp án, tự tạo bảng bốn cột: `rule_id, numerator, denominator, evaluation_status` và bảng `expected/observed/key differences`. Đảm bảo dữ liệu TIMEOUT, OPEN và duplicate deliveries không bị đếm lẫn thành data FAIL.


## 30. Đáp án 50 câu hỏi: tính đúng scope và bảo toàn bằng chứng

### 30.1. Nguồn, quần thể và grain

**Câu 1.** Expected toàn nguồn = `40+40+40=120 logical events`. Denominator thuộc source manifest, không suy từ số raw arrivals.

**Câu 2.** Observed logical = `40+38+30=108`. Vì ba Y030–Y032 mỗi event có một extra delivery, physical deliveries = `108+3=111`.

**Câu 3.** **3 extra delivery attempts**, thuộc Y030, Y031, Y032. Không tự nhân ba doanh thu/accepted effects; phải kiểm identity/version/hash và downstream idempotency.

**Câu 4.** Có **2 CLOSED partitions X/Y**, expected CLOSED `40+40=80`, observed CLOSED `40+38=78` logical events. Physical deliveries trong closed scope `78+3=81`; không thay 78 bằng 81 khi tính completeness.

**Câu 5.** Confirmed closed count gap = `80−78=2`, cụ thể **Y039, Y040** nếu publisher CLOSED/EXHAUSTIVE và key universe đáng tin. Exact key diff chứng minh identities; count difference một mình chưa đủ trong trường hợp duplicate bù missing.

**Câu 6.** Z OPEN có `40−30=10` pending keys **Z031–Z040**. Chúng là `SOURCE_NOT_READY / UNKNOWN_FINAL_COMPLETENESS`, không có bằng chứng publisher đã kết thúc nguồn để xác nhận missing FINAL.

**Câu 7.** Apparent gap toàn nguồn `120−108=12`, gồm **2 confirmed closed key gap** và **10 pending open key gap**. Không gộp thành 12 confirmed defects.

**Câu 8.** Nếu sai lầm tính `expected−physical deliveries=120−111=9` apparent gap, sẽ báo thiếu 9 thay vì 12. Trong CLOSED scope còn có thể báo sai `80−81=−1`, trong khi thật sự thiếu Y039/Y040. Nguyên nhân là physical retries bù gaps.

**Câu 9.** Dùng **expected key-set anti-join**, logical-key uniqueness và payload-version/identity audit. `COUNT(*)` bằng nhau không chứng minh `expected_ids=observed_ids`.

**Câu 10.** Source completeness denominator: **80 expected IDs trong CLOSED** (và 40 pending Z riêng). Field quality denominator: **78 observed logical IDs trong CLOSED**. Không dùng physical deliveries 81 hoặc toàn 108 khi metric có nhãn CLOSED.

### 30.2. Metrics và rule evidence

**Câu 11.** Customer missing rate:

\[
5/78\times100=\boxed{6{,}41\%}.
\]

**Câu 12.** Invalid amount rate:

\[
4/78\times100=\boxed{5{,}13\%}.
\]

**Câu 13.** Receipt lateness rate:

\[
3/78\times100=\boxed{3{,}85\%}.
\]

**Câu 14.** Confirmed CLOSED count gap rate:

\[
2/80\times100=\boxed{2{,}50\%}.
\]

**Câu 15.** Reference-eligible Customer keys = closed observed minus blank = `78−5=73`. Missing child IDs không được lookup để nhận một orphan giả.

**Câu 16.** Có **71 completed reference checks**, **2 CHECK_TIMEOUT** Y034–Y035 và **2 confirmed orphans** Y010–Y011. `71=73−2`; orphans là một phần của completed checks, không phải timeout.

**Câu 17.** PASS reference = `71 completed−2 orphan=69`. Trên toàn closed cohort có 69 known PASS, 2 FAIL, 2 UNKNOWN timeout và 5 NOT_EVALUATED_DEPENDENCY.

**Câu 18.** Reference evaluation coverage:

\[
71/73\times100
=\boxed{97{,}26\%}.
\]

**Câu 19.** PASS among completed checks:

\[
69/71\times100
=\boxed{97{,}18\%}.
\]

**Câu 20.** Known reference PASS share across **78 observed closed IDs**:

\[
69/78\times100
=\boxed{88{,}46\%}.
\]

Không gọi 97,18% là tỷ lệ tất cả 78 events có Customer reference đúng; năm thiếu key và hai timeout chưa được xác minh tham chiếu.

**Câu 21.** **2 events** Y004 và Y005 nằm trong cả nhóm Customer blank Y001–Y005 lẫn invalid amount Y004–Y007.

**Câu 22.** Distinct events với confirmed field/reference/timeliness FAIL:

\[
5+4-2+2+3=\boxed{12}.
\]

Bộ dữ liệu disjoint ngoài overlap hai events đã nêu.

**Câu 23.** Thêm ba IDs có duplicate physical deliveries Y030–Y032, không overlap các nhóm trước:

\[
12+3=\boxed{15\ \text{unique observed IDs}}.
\]

Đây là union giữa data-quality affected và transport-duplicate affected, không tự là số giao dịch thanh toán sai thật.

**Câu 24.** Năm nhóm có **17 findings** (`5+4+2+3+3`), nhưng chỉ **15 unique IDs** vì hai events Y004/Y005 có hai field findings. CHECK_TIMEOUT không nằm trong số confirmed data findings này.

**Câu 25.** **Không**. TIMEOUT=2 là **CHECK_EXECUTION/UNKNOWN**, không có evidence parent missing. Khi retry, các references có thể PASS hoặc FAIL; fixture phục hồi cho kết quả PASS.

### 30.3. RCA, ownership và containment

**Câu 26.** Có thể chung release/mapper nếu cùng producer version/time và **cùng source raw** qua old/new mapper cho outputs khác; cần build SHA, payload hash, segmentation đối chứng X/Y và reproduction. Overlap Y004/Y005 gợi ý liên quan nhưng **không chứng minh** cùng root cause.

**Câu 27.** Không. Y039/Y040 có trong expected publisher manifest nhưng sink thiếu, có thể do producer, CDC offset, sink write, filter, key namespace hoặc control bug. Phải kiểm source outbox/offsets, writer ACK, checkpoint và exact key diff để phân lập cause.

**Câu 28.** Y039/Y040 thuộc Y **CLOSED/EXHAUSTIVE**, nên là confirmed gap nếu manifest có authority. Z031–Z040 thuộc Z **OPEN**, chỉ pending. Cả hai có số chênh nhưng action và cách báo metric khác.

**Câu 29.** Không. Retry cùng ID/version/payload có thể xuất phát từ transport at-least-once. Cần effect ledger, settlement/outbox ACK và idempotency key để biết có side effects trùng không. Ba extra attempts không bằng ba giao dịch mới.

**Câu 30.** Không. Nếu pipeline filter mất malformed records, rate invalid giảm mà **source coverage thấp hơn**. Recovery phải chứng minh expected exact key sets, completed checks, unaffected cohort consistency, source ref readiness và downstream reconciliation.

**Câu 31.** `"5OO"` chứa hai chữ hoa O, không đúng regex integer ASCII `-?[0-9]+`; chưa có typed amount để chấm `amount≤0`. Kết luận là conversion validity FAIL, dependent business amount positivity `NOT_EVALUATED`.

**Câu 32.** Khi Customer master D001–D040 **CLOSED/EXHAUSTIVE** trong đúng tenant/namespace/as-of và lookup hoàn tất, Y010/Y011 D999 là physical orphan. Nếu master OPEN/lookup timeout, dùng `UNKNOWN_REFERENCE`/CHECK_ERROR, không kết luận parent vĩnh viễn vắng mặt.

**Câu 33.** Trạng thái đúng là `CHECK_TIMEOUT` ở execution và `UNKNOWN/NOT_EVALUATED` cho dependent reference outcome; critical publication có thể HOLD theo policy. Không chuyển TIMEOUT thành `FAIL_ORPHAN`, cũng không coi no-result là PASS.

**Câu 34.** Customer mapping/amount: producer/source owner cùng data contract owner phê duyệt correction. Reference timeout: DQ runner/DBA chịu trách nhiệm thực thi; Customer master steward kiểm readiness. Data product/business owner quyết định publish gate, không một cá nhân tự sửa tất cả.

**Câu 35.** Với consumer critical identity/payment, HOLD full-scope FINAL và QUARANTINE affected keys đã xác minh; hạn chế side effects. Với consumer analytical được phép dùng partial data, có thể PROVISIONAL X/Y CLOSED với gap, unknown và hạn dùng rõ, không coi là full-scope. Mọi exception cần business/risk owner chấp thuận.

### 30.4. Đối chiếu sau sửa và kỹ thuật

**Câu 36.** AFTER có **120 logical events** và **123 physical delivery attempts** (ba identical retries vẫn giữ evidence). Tất cả X/Y/Z CLOSED.

**Câu 37.** **12 new expected event IDs**, gồm Y039–Y040 (2) và Z031–Z040 (10). Số mới không đồng nghĩa 12 event bị “sửa field”.

**Câu 38.** Customer-field changes = **7**: năm blank→D001–D005 và hai D999→D010–D011.

**Câu 39.** Amount-field changes = **4**: Y004–Y007 `5OO→500`. Overlap Customer changes = **2** (Y004/Y005).

**Câu 40.** Unique field-corrected IDs:

\[
7+4-2=\boxed{9}.
\]

Không cộng 12 new event IDs vào số 9 rồi gọi 21 “field corrections”; hai loại hành động khác nhau.

**Câu 41.** AFTER: Customer blank **0/120**, invalid amount **0/120**, confirmed orphan **0**, checker TIMEOUT **0**. Ba historical late và ba extra delivery attempts vẫn được lưu, không “sạch giả”.

**Câu 42.** AFTER all 120 Customer keys nonblank, reference master CLOSED, 120 checks completed: coverage **120/120=100%**, `PASS given completed=120/120=100%` trong scope kiểm tham chiếu của fixture. **Không có nghĩa bank-settlement accuracy=100%**.

**Câu 43.** **3 historical late events** Y020–Y022 vẫn có received-at trễ 30 phút so event-time. Không chỉnh timestamp để thay outcome; kiểm recovery bằng canary cohort mới và xử lý ảnh hưởng đã xảy ra.

**Câu 44.** SQL phác thảo trên `ex_expected_keys`/`ex_observed_keys` cùng snapshot:

~~~sql
SELECT
    e.tenant_id,e.shard,e.event_id
FROM ex_expected_keys AS e
JOIN ex_source_manifest AS m
  ON m.tenant_id=e.tenant_id
 AND m.shard=e.shard
 AND m.snapshot_id=e.snapshot_id
WHERE m.source_state='CLOSED'
  AND NOT EXISTS (
    SELECT 1
    FROM ex_observed_keys AS o
    WHERE o.tenant_id=e.tenant_id
      AND o.shard=e.shard
      AND o.event_id=e.event_id
      AND o.snapshot_id=e.snapshot_id
  );
~~~

Kỳ vọng BEFORE trả Y039/Y040, không trả Z031–Z040 vì Z OPEN. Khi AFTER CLOSED đủ, trả 0 rows. Schema giả định; production cần source publisher authority và key uniqueness checks.

**Câu 45.** Phác thảo Java 17 dùng composite key thay vì chỉ `COUNT(deliveries)`:

~~~java
record Delivery(String tenant,String eventId,
                String sourceVersion,String payloadHash) {}

Map<String,String> canonicalHashes=new HashMap<>();

for (Delivery d : deliveries) {
    String logicalKey=d.tenant()+"|"+
        d.eventId()+"|"+d.sourceVersion();

    String old=canonicalHashes.putIfAbsent(
        logicalKey,d.payloadHash());

    if (old!=null && !old.equals(d.payloadHash())) {
        throw new IllegalStateException(
            "CONFLICTING_PAYLOAD");
    }
}

int physical=deliveries.size();
int logical=canonicalHashes.size();
int extraAttempts=physical-logical;
~~~

Ở fixture `physical=111, logical=108, extra=3`. Production cần typed composite key/tuple, source version semantics, durable unique constraint và collision-resistant audited hashes; không dựa vào dấu phân cách `|` nếu IDs có thể chứa nó.

### 30.5. Recovery acceptance và thông tin cho stakeholder

**Câu 46.** Cần source X/Y/Z CLOSED, expected keys đủ 120, source snapshot/policy được pin, all critical field/ref checks completed, per-key approved corrections, no conflicting duplicate effects, lịch sử lateness/risks được quản lý, consumer corrected publication ACK, monitoring canary và authorized closure decision. `invalid=0` một mình không đủ.

**Câu 47.** Chưa. Source recovery khác business/publication recovery; phải có consumer ACK hoặc approved alternate acceptance policy, đối soát các quyết định đã sử dụng report cũ và lưu version/supersession.

**Câu 48.** Một bộ tối thiểu 12 golden tests: (1) source CLOSED gap Y; (2) Z OPEN pending; (3) count equal nhưng key missing+duplicate; (4) Customer blank; (5) invalid integer `5OO`; (6) overlap Y004/Y005; (7) orphan D999 với master CLOSED; (8) master OPEN→UNKNOWN; (9) checker TIMEOUT→UNKNOWN; (10) delivery retry same payload no double effect; (11) same key conflicting payload HOLD; (12) historical lateness preserved; (13) after exact key equality; (14) field corrections count9; (15) downstream no ACK prevents closure; (16) source correction replay twice idempotent; (17) parser policy change not silent; (18) denominator zero N/A; (19) canary regression; (20) source/ref version mismatch stops FINAL.

**Câu 49.** Detection delay `09:27−09:20=7 phút`; acknowledgment latency `09:32−09:27=5 phút`. Đây là hai số của tình huống, không phải MTTD/MTTA trung bình.

**Câu 50.** Thông điệp mẫu:

> `SUBSCRIPTION_EVENTS/SHOP_X`, checkpoint giả lập: 2/3 partitions CLOSED với **78/80 logical events**, xác nhận **2 expected keys Y039–Y040 vắng mặt** theo manifest. Partition Z OPEN 30/40, có **10 keys pending**, chưa xác định final missing. Tổng nguồn hiện quan sát **108 logical events/111 physical deliveries**, gồm ba retry attempts identical. Trên 78 logical events CLOSED: **5 missing Customer IDs (6,41%)**, **4 invalid amount texts (5,13%)**, **2 confirmed Customer orphans**, **3 late arrivals (3,85%)**; hai records đồng thời missing và invalid. Customer reference có **69 PASS, 2 FAIL, 2 timeout UNKNOWN, 5 NOT_EVALUATED_DEPENDENCY**, coverage **71/73=97,26%**. Có **17 findings nhưng chỉ 15 distinct affected observed IDs** khi tính cả transport retry; chưa có đủ evidence phát hành full-scope FINAL. Nhóm nguồn, transform, Customer master và checker cần xác minh nguyên nhân, sửa có phê duyệt, đánh giá lại trên snapshot mới và đối soát consumer trước khi đóng.

Bản tin không biến pending Z thành confirmed missing, timeout thành orphan, delivery retry thành new payments hoặc 100% conditional PASS thành global accuracy.


## 31. Ma trận kiểm thử cho diễn tập và hệ đo chất lượng

Các ca bên dưới dùng **synthetic data** và chỉ được fault-inject trong môi trường thử. Một test PASS nghĩa là engine **phát hiện/đánh giá đúng theo yêu cầu**, không có nghĩa dữ liệu được kiểm luôn PASS. Mỗi ca phải gắn `source_snapshot,rule_version,expected_outcome,actual_outcome,test_run_id`.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | A100/B96/C90 | 286 logical, 292 physical deliveries |
| 2 | B CLOSED thiếu B097–B100 | 4 confirmed missing keys |
| 3 | C OPEN thiếu C091–C100 | 10 pending, không final missing |
| 4 | C quá close deadline 09:20 | SOURCE_READINESS alert |
| 5 | Dùng physical count thay logical count | Test bắt sai denominator |
| 6 | B071–B076 delivery retry giống payload | 6 extra attempts, không extra business events |
| 7 | Same logical ID nhưng conflicting payload | CONFLICT/HOLD, không arbitrary canonicalize |
| 8 | Hai logical IDs khác nhau cùng amount | Không `SUM(DISTINCT amount)` |
| 9 | Count bằng nhau nhưng key-set khác | Anti-join vẫn tìm missing |
| 10 | B001 Customer null | MISSING_CUSTOMER FAIL |
| 11 | B009–B012 null + `1O00` | Hai findings cho mỗi event |
| 12 | B013–B016 malformed amount nhưng Customer valid | Conversion FAIL, reference check vẫn có thể PASS |
| 13 | Parser tự thay chữ O bằng số 0 | Contract violation, không “khắc phục” |
| 14 | Amount null/blank | MISSING_REQUIRED_AMOUNT tách invalid lexical |
| 15 | Signed long overflow | OUT_OF_RANGE_LONG, chưa chấm amount business |
| 16 | Typed amount 0 hoặc âm | Business positivity FAIL, không conversion |
| 17 | B021–B023 C999 với master CLOSED | 3 confirmed Customer orphans |
| 18 | Customer master OPEN | UNKNOWN_REFERENCE, không orphan final |
| 19 | Tenant/namespace Customer không khớp | Không cross-tenant/namespace join |
| 20 | Hai ACTIVE parents trùng effective time | AMBIGUOUS, không LIMIT 1 |
| 21 | B081–B085 checker TIMEOUT | UNKNOWN/CHECK_EXECUTION, không data FAIL |
| 22 | Retry check cùng run/policy/generation | Không có hai terminal outcomes |
| 23 | Rule critical không chạy | Coverage gap, không báo 0 FAIL là healthy |
| 24 | 100% conditional PASS nhưng B/C chưa đủ | Không full-scope FINAL |
| 25 | B031–B035 latency 30 phút | 5 historical timeliness FAIL |
| 26 | Sửa received_at bằng event_at để làm đẹp | Bị phát hiện history tampering |
| 27 | AFTER giữ timestamps gốc | Vẫn 5 historical late |
| 28 | B backfill đúng expected keys | Source B full, không double effect |
| 29 | C đóng sau khi nhận C091–C100 | C CLOSED/EXHAUSTIVE |
| 30 | C gắn CLOSED khi còn thiếu key | Source control FAIL |
| 31 | AFTER source đủ 300 IDs | 300 canonical, 306 deliveries |
| 32 | AFTER Customer correction | 0 blank, 0 orphan, 300 reference PASS |
| 33 | AFTER amount correction | 0 lexical invalid, đúng typed value |
| 34 | Before/after per-key join | 286 matched, 14 new IDs |
| 35 | Customer field corrected | 15 field changes |
| 36 | Amount field corrected | 8 field changes |
| 37 | Both Customer+amount corrected | 4 overlap IDs |
| 38 | Union field-corrected keys | 19, không phải 23 |
| 39 | Pipeline bỏ lỗi khỏi sink để rate đẹp | Rejected by source key-set proof |
| 40 | Tăng threshold lên 10% | Data FAIL vẫn còn, policy change audited |
| 41 | Không có bank ledger nhưng local PASS | External accuracy NOT_VERIFIED |
| 42 | Correction same ID replay hai lần | Idempotent result/effect |
| 43 | Sink write fail trước checkpoint | Recovery không mất/nối duplicate event |
| 44 | Checkpoint commit không atomic với sink | Alert phát hiện source/sink mismatch |
| 45 | Backend overload khi retry reference | Bounded retry, cleanup, no ghost queries |
| 46 | Publication corrected nhưng consumer không ACK | Incident chưa RESOLVED |
| 47 | Downstream có double side effects | HOLD, business compensation authorized |
| 48 | Canary 0 FAIL nhưng 30 checks TIMEOUT | Coverage 70%, không global PASS |
| 49 | Snapshot đổi giữa evaluation | Pin/abort generation, không mixed result |
| 50 | Canary stable + approval + ACK | MONITORING→RESOLVED được phép |

### 31.1. Phân biệt test-result và data-result

Một bài test `B010 trả về hai findings` được đánh dấu **TEST_PASS** nếu hệ kiểm gắn đúng hai finding codes, nhưng event B010 vẫn **DATA_FAIL**. Hợp đồng output nên giữ:

~~~text
test_execution_result = PASS
data_quality_outcome   = FAIL
rule_ids               = CUSTOMER_REQUIRED, AMOUNT_LEXICAL
source_snapshot        = SNAP-INITIAL
evaluation_generation  = G1
~~~

Không dùng chung một biến `passed=true` cho cả test suite và sự thật nghiệp vụ.

### 31.2. Fault injection an toàn

- **Transform/schema drift:** mô phỏng mapper bỏ Customer ID, đổi `1000` thành `1O00`.
- **Transport retry:** phát lại identical business event, kiểm unique effect.
- **Conflicting duplicate:** cùng key/source version nhưng payload khác, bắt buộc hold.
- **Sink failure:** mô phỏng flush fail trước/giữa checkpoint, xác minh recovery.
- **Reference timeout:** ép năm checks UNKNOWN, verify gate và bounded retry.
- **Source OPEN:** chặn CLOSE manifest, không gắn final missing.
- **Late arrival:** giữ event-time, thay received time trong test có evidence.
- **Publication stale:** giả lập corrected version chưa được consumer ACK.
- **Rollback:** bảo toàn old source/evaluation ledger, rollback code không sửa audit.
- **Privacy:** không log raw PII/tokens ra alert payload.

Mọi fault injection phải có giới hạn scope, cleanup, rollback và owner; không chạy trên production hoặc gây side effects tài chính thật.


## 32. Checklist vận hành một cuộc diễn tập DATA_QUALITY

### 32.1. Chuẩn bị

- [ ] Mục tiêu, phạm vi và quyền thử nghiệm được phê duyệt; **không có giao dịch thật**.
- [ ] Có tenant/asset, business window/timezone, rule policy/version và severity rubric.
- [ ] Có expected key sets, source manifests, readiness và reference authority.
- [ ] Phân biệt physical delivery, logical payment, rule finding và incident occurrence.
- [ ] Có original raw snapshot bất biến, receipt timestamps, producer/transform versions.
- [ ] Có nhóm source, producer, data steward, DQ runner, DBA, payment consumer và incident coordinator.
- [ ] Có test data synthetic, golden outputs, cách dừng/rollback và cleanup sau test.
- [ ] Có data privacy, access control, audit và retention được mô tả.
- [ ] Có phương án HOLD/PROVISIONAL/QUARANTINE theo consumer contract.
- [ ] Có câu hỏi RCA với giả thuyết có thể kiểm chứng, không định sẵn “lỗi do ai”.

### 32.2. Phát hiện và bảo vệ

- [ ] Timestamp nguồn, event, receipt, evaluation và checkpoint được phân biệt.
- [ ] Source CLOSED và OPEN được phân loại riêng khi tính confirmed missing.
- [ ] Expected keys được anti-join, không chỉ dựa physical `COUNT(*)`.
- [ ] Đã kiểm duplicate payload variants và logical-key conflicts trước canonicalization.
- [ ] Presence/lexical/business/temporal/reference/execution được tách thành rules khác nhau.
- [ ] Có numerator/denominator, eligibility, source/ref snapshots cho mọi metric.
- [ ] CHECK_TIMEOUT/UNKNOWN/NOT_EVALUATED hiển thị rõ cùng coverage.
- [ ] Có union affected logical IDs và per-rule finding counts; không cộng chồng.
- [ ] Critical business actions được bảo vệ trước replay hay tự sửa.
- [ ] Đã chỉ định incident owner, backup, escalation và thông báo trung thực về unknowns.

### 32.3. Điều tra nguyên nhân

- [ ] Có producer source values và downstream mapped values của cùng events.
- [ ] Có deployment build SHA, schema versions, feature flags, regression/test fixtures.
- [ ] Hypotheses H1–H7 được ghi tách với confirmed causes, evidence và falsification tests.
- [ ] Có đối chứng shard A/source unaffected để loại suy từ temporal correlation.
- [ ] B097–B100 được đối chiếu publisher outbox/CDC offsets/sink checkpoints.
- [ ] C091–C100 không bị ghi data missing FINAL khi source còn OPEN.
- [ ] B071–B076 delivery retries được kiểm payload/version/idempotent effects.
- [ ] B081–B085 timeout có execution trace/resource root cause, không gắn orphan giả.
- [ ] B031–B035 lateness được kiểm clocks, queue và business SLA đúng.
- [ ] Reference C999 được source/MDM authority xác nhận trước correction.

### 32.4. Sửa và kiểm chứng

- [ ] Approved changes có ID, owner, before/after evidence, effective time và rollback guard.
- [ ] Immutable BEFORE giữ nguyên, AFTER có snapshot/version khác.
- [ ] Đã có durable replay/backfill, không commit offset trước sink recovery evidence.
- [ ] Logic event canonicalization giữ 1 business effect/ID sau transport retries.
- [ ] Không tạo ghost Customer hay tự thay `1O00` nếu không có source proof.
- [ ] Mọi affected IDs được re-evaluate; required rules hoàn tất và reference master CLOSED.
- [ ] Bảng matched IDs=286, customer changes=15, amount changes=8, overlap=4, unique corrected=19.
- [ ] Newly observed expected IDs=14, không gọi chúng là field repairs.
- [ ] Source key-set equality AFTER cho 300 expected keys đã được xác minh.
- [ ] Số data field/referential FAIL AFTER phù hợp zero, runner TIMEOUT zero.
- [ ] Sáu retries còn raw history; năm historical late còn evidence, không tẩy xóa.
- [ ] Java–SQL so **per-event IDs/reason codes/snapshots** và cả aggregate totals.
- [ ] No unapproved policy threshold/baseline change làm đẹp chart.
- [ ] Downstream business effects, publication version, consumers ACK được kiểm.

### 32.5. Đóng và cải tiến

- [ ] All required source partitions CLOSED/EXHAUSTIVE theo publisher evidence.
- [ ] No missing expected logical IDs hoặc unresolved conflicting duplicates.
- [ ] Critical rules có evaluation coverage đủ và không có UNKNOWN bị che.
- [ ] Correction và re-evaluation generation có audit/supersession links.
- [ ] Critical residual risks đã được business/risk owners chấp thuận hoặc incident còn OPEN.
- [ ] Historical late events được xử lý theo contract, canary future cohort đạt kỳ vọng.
- [ ] Consumer nhận publication đúng version và side effects đã đối soát.
- [ ] Có monitor stability window, recurrence detection và incident reopening path.
- [ ] RCA phân biệt fault-origin, detection gap và preventive actions.
- [ ] Mỗi cải tiến có owner, due date và golden acceptance test.
- [ ] Không dùng dashboard màu xanh làm thay immutable evidence.
- [ ] Không nhầm bước viết bài với việc đã biên dịch/chạy SQL hoặc Java chuyên môn.

### 32.6. Sáu câu hỏi tổng kết cho người trực

1. **Nguồn nào đã đủ, nguồn nào chưa đủ?** Có publisher/manifest evidence hay chỉ một số count từ sink?
2. **Có bao nhiêu logical IDs thật bị ảnh hưởng?** Đã trừ finding overlap, tách extra deliveries và pending keys chưa?
3. **Rule nào đã chạy, rule nào chưa?** Có bất kỳ UNKNOWN/TIMEOUT critical nào đang bị báo PASS hoặc FAIL giả không?
4. **Nguyên nhân đã được chứng minh bằng gì?** Same raw, versioned build, offsets, authority snapshot, counterfactual?
5. **Phục hồi có gây hại thêm không?** Replay, duplicate business effects, bank settlement, consumer decisions có được đối soát không?
6. **Bằng chứng nào cho phép đóng?** Source full, re-evaluation, ACK, approval, stable canary, no critical residual risk?

## 33. Ghi nhớ: sửa đúng là sửa có chứng cứ và không làm mất lịch sử

1. **Một checkpoint có nhiều triệu chứng chưa chắc có cùng root cause.** Mapper, source-close, retries, reference checker và timeliness cần nhánh kiểm chứng riêng.
2. **CLOSED vs OPEN quyết định mức chắc chắn về thiếu dữ liệu:** BEFORE chỉ có 4 B keys confirmed missing; 10 C keys pending vì source OPEN.
3. **Physical delivery ≠ logical event:** BEFORE 292/286, AFTER 306/300; không tự gọi retry là duplicate charge.
4. **Các metric cần đúng tử/mẫu và scope:** missing Customer 12/196, malformed amount 8/196, late 5/196, closed count gap 4/200.
5. **Overlap không được nhân impacted entities:** 34 findings từ năm nhóm nhưng chỉ 30 unique observed logical IDs vì B009–B012 có hai findings.
6. **Không dùng TIMEOUT làm data FAIL:** 5 reference checks chưa hoàn tất, conditional coverage chỉ 179/184=97,28%.
7. **Một con số PASS đẹp có thể che unknowns:** 176/179≈98,32% PASS trong completed reference checks chưa là tỷ lệ toàn bộ source đúng.
8. **RCA phải có giả thuyết kiểm được:** so same raw với old/new build, anti-join exact IDs, offset trace và reference health evidence.
9. **Containment đi trước sửa:** HOLD critical report, quarantine affected keys và bảo vệ idempotent business effects.
10. **Correction cần authority và history:** không tự tạo Customer hoặc thay chữ O→0; dùng source version/generation mới, không overwrite BEFORE.
11. **Per-key recovery có con số kiểm được:** 286 matched IDs, 19 unique field-corrected IDs, 14 newly available source IDs.
12. **Lateness lịch sử không biến mất:** AFTER 300 logical events và 300 PASS reference, nhưng vẫn 5 historical late events và 6 raw retry attempts.
13. **Khôi phục nguồn không đủ chứng minh độ chính xác ngoài hệ:** bank/PSP ledger và business authority có thể còn thiếu.
14. **Đóng incident cần E3/E4 operational evidence:** source readiness, key-set equality, checker coverage, no double effects, consumer ACK, approval và monitoring.
15. **SQL PostgreSQL** cho phép mô phỏng manifest, canonicalization, rule outcomes, before/after anti-join và golden assertions; **Java 17** biểu diễn logical-event model, checking và closure guard.
16. **Bài tập SHOP_X** minh họa cùng nguyên lý: 108 logical/111 physical, 2 confirmed missing, 10 pending, 17 findings/15 impacted IDs và 2 checker timeouts.
17. **Không làm đẹp bằng cách đổi filter/denominator/threshold:** phải giữ cùng policy semantics khi so chất lượng trước–sau.
18. **Cải tiến bền vững** đến từ producer contract tests, canary, atomic sink/checkpoints, idempotency, reference reliability, monitoring coverage và publication reconciliation.

**Câu hỏi cuối bài:** *“Nếu thấy tám cảnh báo cùng lúc, tôi có thể chỉ rõ lỗi nào đã được chứng minh, kiểm tra nào chưa chạy, nguồn nào chưa đóng, những side effects nào phải bảo vệ và bằng chứng per-key nào cho phép khẳng định đã phục hồi — mà không xóa lịch sử hay làm đẹp giả tỷ lệ không?”*

Khi người học có thể trả lời bằng **data profiling, SQL/Java, giả thuyết RCA đã được kiểm, correction có phê duyệt, re-evaluation có coverage và downstream reconciliation**, họ đã nắm được cách **mô phỏng sự cố, điều tra nguyên nhân và xác minh khắc phục** trong hệ thống **DATA_QUALITY** một cách có thể kiểm toán và cải tiến liên tục.
