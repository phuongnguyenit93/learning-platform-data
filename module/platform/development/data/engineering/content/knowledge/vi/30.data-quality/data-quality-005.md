# Xây dựng quy tắc nghiệp vụ cùng chủ sở hữu dữ liệu

## 1. Quy tắc tốt phải nói điều gì đúng và ai chịu trách nhiệm khi sai

Yêu cầu “đơn đã giao phải có thông tin vận chuyển” có vẻ đủ rõ để viết SQL. Nhưng nó còn nhiều cách hiểu:

- “Đã giao” là đã bàn giao cho hãng vận chuyển hay đã tới người nhận?
- Khách tự lấy tại cửa hàng có cần mã vận đơn không?
- Mã vận đơn đến trễ vài phút được coi là lỗi hay đang chờ?
- Bảng hiện tại hay lịch sử thay đổi trạng thái là nguồn quyết định?
- Một row thiếu timestamp là vi phạm hay không đủ bằng chứng đánh giá?
- Nếu rule fail, dừng toàn báo cáo, cách ly row hay chỉ cảnh báo?
- Ai sửa dữ liệu, ai quyết định ngoại lệ và ngoại lệ hết hạn khi nào?

Nếu kỹ sư tự điền các chỗ trống, code có thể chạy đúng theo logic đã viết nhưng áp sai nghiệp vụ. Nếu chỉ lưu một câu mô tả chưa đủ kiểm thử, chủ sở hữu khó biết code đã diễn giải thế nào.

Trong module **DATA_ENGINEERING**, quy tắc cần nối được ý nghĩa nghiệp vụ với thu thập/biến đổi dữ liệu, kiểm tra bằng SQL/dbt/Spark, điều phối quality gates và bằng chứng trong kho dữ liệu/lakehouse.

Kết quả của quá trình hợp tác nên là một **contract quy tắc có thể kiểm thử và vận hành**: ngôn ngữ nghiệp vụ rõ, ví dụ/counterexamples, predicate cụ thể, ownership và response policy.

Bài dùng tình huống học tập tự chứa. Các vai trò/chấp thuận trong tình huống là **giả lập**, không có chủ sở hữu thật nào được liên hệ hoặc phê duyệt trong lúc soạn. Code Python và mẫu dbt chưa được thực thi; con số là kỳ vọng từ fixture.

## 2. Phân biệt ý nghĩa quy tắc, phép đo và phản ứng vận hành

### 2.1. Ba lớp thường bị gộp thành một dòng test

| Lớp | Ví dụ | Ai cần thống nhất? |
|---|---|---|
| Business assertion | Courier order đã SHIPPED/DELIVERED cần tracking code theo thời hạn đã định | Owner nghiệp vụ, source owner, consumers |
| Measurement | Đọc snapshot nào, trim blank thế nào, xử lý null/duplicates/timezone ra sao | Owner cùng steward và implementation team |
| Response policy | Fail chặn publication nào, cảnh báo ai, exception có hiệu lực bao lâu | Owner chịu rủi ro cùng vận hành/consumers |

Đổi test severity thành warn không làm dữ liệu đúng hơn. Nó chỉ đổi hành động của hệ thống. Thêm filter loại records lỗi khỏi query cũng không phải một quyết định nghiệp vụ nếu owner chưa chấp thuận scope/exclusion đó.

Một rule ID nên giữ liên hệ giữa ba lớp nhưng version riêng khi cần. Thay grain/predicate, measurement implementation hoặc gate response có thể tạo các loại thay đổi khác nhau cần đánh giá tác động.

### 2.2. Business rules khác source schema checks

Schema check có thể xác nhận status là string và thuộc domain. Business rule liên kết status với delivery method, tracking và timeline.

Hai loại đều cần:

```text
Schema/prerequisite:
  key hợp lệ, timestamp parse được, snapshot đúng scope

Business assertion:
  điều kiện và quan hệ có nghĩa trong quy trình thực tế

Publication/action:
  output nào được phép dùng khi có issues?
```

Không gọi mọi null là một business violation chung. Null có thể là đúng với trạng thái PENDING, là vi phạm required data ở DELIVERED hoặc khiến một rule khác chưa đủ input để đánh giá. Owner cần xác định từng trường hợp.

### 2.3. Observed patterns chưa là quy tắc đã được xác nhận

Profiling cho thấy 99,8% shipped rows có tracking không chứng minh 0,2% còn lại đều sai. Chúng có thể là pickup, một kênh tích hợp mới, lỗi hoặc metadata chưa đến hạn.

Ngược lại, một pattern phổ biến vẫn có thể sai ở cả nguồn/đích. Đừng lấy dữ liệu đang có làm chuẩn tự động rồi đóng băng lỗi thành rule.

Baseline hữu ích để hỏi owner, ước lượng tác động và tìm counterexamples. Quyết định rule phải dựa vào ý nghĩa/rủi ro/quy trình và evidence, không chỉ tỷ lệ hiện tại.

## 3. Xác định người có thẩm quyền và trách nhiệm thực hiện

### 3.1. “Owner” không chỉ là người sở hữu tài khoản database

Một mapping học tập:

| Vai trò | Trách nhiệm liên quan |
|---|---|
| Business/data owner | Chịu trách nhiệm ý nghĩa/rủi ro của rule trong domain, quyết định scope/action |
| Data steward/domain analyst | Làm rõ định nghĩa, examples, glossary, triage và chất lượng thường ngày |
| Source-system owner/producer | Giải thích trạng thái/timestamp/lifecycle dữ liệu được tạo ở đâu |
| Data engineer | Hiện thực/pin inputs, đo lường, tests, lineage, retry và performance |
| Data product/consumer owner | Nêu tác động lên report/decision, yêu cầu publication/freshness |
| Operations/on-call | Nhận alerts, điều tra runtime và phối hợp recovery |
| Governance/security/privacy khi phù hợp | Quyền truy cập, exceptions/evidence retention theo yêu cầu tổ chức |

Tên chức danh thực tế tùy tổ chức. Không tự gán một người từ tên folder hoặc một bảng có field owner rồi coi họ có thẩm quyền phê duyệt mọi rule.

Một người có thể giữ nhiều vai trò, nhưng trách nhiệm cần được ghi đủ để không xuất hiện vòng “data team hỏi business, business hỏi source team” khi rule fail.

### 3.2. Quy tắc cross-domain cần nêu rõ bên quyết định gì

Rule “DELIVERED phải có delivered_at” có thể do fulfillment owner quyết định. Rule đối chiếu settlement amount có thể cần payment owner cho semantics khác. Một owner không tự có thẩm quyền sửa fields thuộc domain khác chỉ vì join vào cùng model.

Có thể chọn một vai trò accountable cho mỗi rule/action scope, cùng các bên consulted theo tổ chức. Không phải lúc nào cũng cần một RACI lớn; quan trọng là biết ai có quyền quyết định và ai phải làm việc khi dữ liệu sai.

Nếu hai owners chưa thống nhất nghĩa status, ghi OPEN_DECISION và chưa bật blocking gate theo một cách hiểu tự chọn. Vẫn có thể chạy measurement ở chế độ quan sát với nhãn proposed để thu evidence.

### 3.3. Ownership phải đi tới một đường xử lý

Rule catalog cần nêu:

```text
semantic owner
producer/correction owner
implementation maintainer
alert/triage route
consumer/publication scope
exception approver theo policy
review cadence/deprecation contact
```

Một email team chung không chứng minh có người nhận/đủ quyền xử lý. Cần kiểm tra route bằng drill/test notification trong quy trình triển khai được phép, không tự gửi messages chỉ vì tài liệu có tên vai trò.

Bài không gửi email/Slack hoặc tạo ticket cho ai. Các routes ở đây là nội dung thiết kế để người học áp dụng trong hệ thống của mình.

## 4. Làm việc với owner từ câu mơ hồ tới contract

### 4.1. Bắt đầu bằng quyết định dữ liệu phục vụ

Thay vì hỏi “cột nào phải not_null?”, làm rõ:

```text
Dữ liệu dùng cho quyết định/báo cáo nào?
Nếu sai, ai bị ảnh hưởng và hậu quả gì?
Cần phát hiện trước publication hay có thể sửa sau?
Dữ liệu mới trong bao lâu còn có thể hợp lệ thay đổi?
```

Đối với đơn giao hàng, rule có thể bảo vệ bảng theo dõi fulfillment hoặc consumer notifications. Tác động của một thiếu tracking code khác một timestamp giao trước khi gửi; response không nhất thiết giống nhau.

Không tự đưa legal/financial thresholds vào rule nếu tổ chức chưa cung cấp. Đơn vị/ngữ cảnh chưa rõ cần được ghi thành decision cần giải quyết, không điền mặc định tùy tiện.

### 4.2. Xin một bộ ví dụ gồm cả ngoại lệ

Dùng một decision table nhỏ có:

- Row chắc chắn pass.
- Row chắc chắn fail.
- Row không áp dụng.
- Row đang trong thời gian chờ.
- Biên đúng deadline.
- Null/missing reference/duplicate.
- Một tình huống business hiếm nhưng hợp lệ.

Owner đọc examples và expected outcomes thường dễ phát hiện hiểu sai hơn một đoạn SQL dài.

Ví dụ pickup không có tracking không nên bị gọi là “exception tạm thời” nếu nó là một nhánh nghiệp vụ bình thường. Nó thuộc applicability predicate của rule, không phải một row được tha riêng.

### 4.3. Đóng các quyết định trước khi code gate

Một câu phát biểu đủ cụ thể cần xác định:

```text
Đối tượng/grain/key
population và applicability
source fields/snapshots
time semantics và evaluation time
predicate, normalization và boundary
missing/unknown/dependency behavior
severity/action và affected output
exceptions/expiry
owner/version/evidence
```

Không để câu “đủ dữ liệu”, “giao thành công”, “đến trễ hợp lý” tồn tại như các constants chưa có định nghĩa.

Có thể viết predicate ngôn ngữ tự nhiên trước rồi cùng kiểm tra decision table. Kỹ sư ánh xạ sang SQL/Python, sau đó so expected/actual bằng test fixtures; owner không cần tự kiểm tra mọi chi tiết syntax nhưng phải hiểu outcomes và giới hạn.

### 4.4. Ghi những điểm chưa thống nhất

Một decision log ngắn:

| Câu hỏi | Options/evidence | Vai trò quyết định | Trạng thái |
|---|---|---|---|
| Pickup có tracking không? | Không cần theo quy trình học tập | Fulfillment owner giả lập | Quy định applicability |
| Thiếu courier tracking được chờ bao lâu? |15 phút trong scenario | Owner cùng producer giả lập | Training decision v1 |
| Hết hạn có chặn output nào? | Chặn candidate fulfillment snapshot | Data product owner giả lập | Training action policy |
| Thiếu shipped_at để tính hạn? | Không tự suy từ thời gian nhận | Owner/steward giả lập | BLOCKED measurement |

Bảng chỉ mô tả các quyết định được cấp trong tình huống học tập. Nó không là bằng chứng họp hay approval thật.

Nếu decision chưa có ở dự án thật, tiếp tục độc lập phần profiling/tests/candidate implementation có nhãn draft; không bật gate gây tác động trước khi có authority/phạm vi phù hợp.


## 5. Contract học tập cho hai quy tắc fulfillment

### 5.1. Snapshot và fields

```text
dataset: fulfillment_orders
snapshot: orders_s7
evaluation_at: 2026-01-02T10:00:00Z
scope: một current row/order_id của tenant giả lập
allowed statuses: PENDING, SHIPPED, DELIVERED
delivery_method: COURIER hoặc PICKUP
timestamps: UTC, precision giây
rule set: fulfillment_rules_v1
```

Bảng là một current-state snapshot đã được extract/commit đúng scope. Nó không là toàn event history. Không dùng now() thay evaluation_at khi replay report.

Preconditions cho snapshot gồm order_id hợp lệ/unique, status/method thuộc domain, timestamp parse được nếu có và identity/version readable. Nếu chúng không đạt, phải có structural report/blocker thích hợp trước khi chấm rules; không tùy ý chọn row đầu.

### 5.2. BR-FUL-001: tracking cho courier

**Phát biểu của scenario:**

Đối với order COURIER có status SHIPPED hoặc DELIVERED, tracking_code phải có ít nhất một ký tự sau khi trim space ASCII U+0020 đầu/cuối. Producer được 15 phút từ shipped_at để cung cấp tracking.

- Nếu đã có tracking hợp lệ, PASS.
- Nếu thiếu tracking và shipped_at đã biết, evaluation_at trước deadline → PENDING.
- Đúng deadline hoặc sau deadline mà vẫn thiếu → FAIL.
- Nếu thiếu shipped_at nên không tính được deadline, rule này BLOCKED; một prerequisite/data issue khác phải được triage.
- Khi thiếu tracking, nếu shipped_at ở tương lai so evaluation_at, không tự tính tuổi âm và cho pending; BLOCKED theo contract.
- PICKUP và status PENDING → NOT_APPLICABLE cho rule này.

```text
deadline = shipped_at +15 phút
missing_tracking AND evaluation_at < deadline  → PENDING
missing_tracking AND evaluation_at >= deadline → FAIL
```

Rule không biến mọi blank thành một mã tự sinh. Chuỗi tracking_code “0” có ký tự nên đạt rule presence trong scenario; điều đó chưa chứng minh mã tồn tại tại carrier. Nếu cần format/carrier lookup, đó là rule khác với source/authority riêng.

### 5.3. BR-FUL-002: thời gian của DELIVERED

Với status DELIVERED, shipped_at và delivered_at phải có để kiểm tra, và:

```text
shipped_at <= delivered_at <= evaluation_at
```

- Đúng thứ tự và không ở tương lai → PASS.
- delivered_at trước shipped_at hoặc sau evaluation_at → FAIL.
- Thiếu timestamp cần thiết → BLOCKED cho phép đo temporal ordering, kèm missing-required-data issue.
- Status khác DELIVERED → NOT_APPLICABLE.

Không áp quy tắc “delivered_at phải có” cho SHIPPED/PENDING chỉ vì cột đó null. Một rule khác có thể kiểm tra delivered_at không nên xuất hiện ở status chưa delivered, nhưng bài chưa định nghĩa assertion đó.

Trường hợp BLOCKED không có nghĩa dữ liệu được chấp nhận. Nó nói rule thiếu bằng chứng để đánh giá ordering; response policy của scenario vẫn chặn publication cho applicable blocked evaluations.

### 5.4. Snapshot rows đầy đủ

Dấu `NULL` dưới đây là thiếu giá trị, chuỗi `"   "` là ba spaces, và `""` là chuỗi rỗng.

| order_id | method | status | shipped_at UTC ngày 02 | delivered_at UTC ngày 02 | tracking_code |
|---|---|---|---|---|---|
| A1 | COURIER | SHIPPED |09:30:00 | NULL | TRK-A1 |
| A2 | COURIER | SHIPPED |09:50:00 | NULL | NULL |
| A3 | COURIER | SHIPPED |09:40:00 | NULL | "   " |
| A4 | PICKUP | DELIVERED |09:00:00 |09:20:00 | NULL |
| A5 | COURIER | DELIVERED |09:00:00 |08:55:00 | TRK-A5 |
| A6 | COURIER | DELIVERED |09:00:00 | NULL | TRK-A6 |
| A7 | COURIER | PENDING | NULL | NULL | NULL |
| A8 | COURIER | SHIPPED | NULL | NULL | "" |
| A9 | COURIER | SHIPPED |09:45:00 | NULL | NULL |

Mọi timestamp có ngày 2026-01-02, cùng evaluation_at 10:00. Không suy thêm ship/delivery events ngoài bảng.

### 5.5. Expected decision table theo rule

| Key | BR-FUL-001 | BR-FUL-002 | Lý do chính |
|---|---|---|---|
| A1 | PASS | NOT_APPLICABLE | Tracking đã có, chưa delivered |
| A2 | PENDING | NOT_APPLICABLE | Deadline 10:05, evaluate 10:00 |
| A3 | FAIL | NOT_APPLICABLE | Trim blank, deadline 09:55 đã qua |
| A4 | NOT_APPLICABLE | PASS | Pickup không cần tracking, temporal order đúng |
| A5 | PASS | FAIL | Có tracking nhưng delivered trước shipped |
| A6 | PASS | BLOCKED | Có tracking, thiếu delivered_at để chấm ordering |
| A7 | NOT_APPLICABLE | NOT_APPLICABLE | Chưa thuộc trạng thái áp dụng |
| A8 | BLOCKED | NOT_APPLICABLE | Thiếu tracking và shipped_at, không tính được hạn |
| A9 | FAIL | NOT_APPLICABLE | Đúng deadline 10:00 mà chưa có tracking |

Một row có thể pass rule này và fail/blocked rule khác. Không tổng hợp row status bằng “chỉ cần một PASS”.

A4 là branch hợp lệ không áp dụng tracking, không phải exception làm rule sai được miễn. A2 đang chờ không phải PASS, cũng không là failure đã quá hạn. A8 cần sửa dữ liệu thời gian/prerequisite, không tự lấy ingestion_at thay shipped_at.

### 5.6. Response policy giả lập

Cho candidate publication của snapshot orders_s7:

```text
FAIL của rule áp dụng       → chặn candidate publication
BLOCKED của rule áp dụng    → chặn candidate publication
PENDING                    → chưa nhận final publication, cần recheck
PASS/NOT_APPLICABLE         → không chặn riêng theo các rules này
active approved exception  → policy có thể WAIVE một FAIL đúng scope
```

Đây là policy training. Một sản phẩm có thể có provisional view riêng được owner chấp thuận, nhưng bài chưa định nghĩa view đó. Không gọi snapshot có PENDING là final pass.

Owner phải biết action chặn **candidate output nào**, consumers nào bị ảnh hưởng và cách giữ current output tốt nếu có. Không có quy tắc chung “một row fail thì ngừng toàn bộ data platform”.

### 5.7. Ngoại lệ có scope và expiry

Scenario có một **training exception giả lập**:

```text
exception_id: EX-TRAIN-01
rule_id: BR-FUL-001
rule_version: 1
order_id: A3
approved_by_role: fulfillment_owner_training
effective_from: 2026-01-02T09:00:00Z
expires_at: 2026-01-02T10:30:00Z
reason: carrier mapping incident, temporary tracking-data gap
approval_state: APPROVED_IN_TRAINING
```

Exception còn hiệu lực khi effective_from <= evaluation_at < expires_at. Đúng 10:30 không còn hiệu lực.

Nó chỉ đổi policy disposition cho failure A3 của BR-FUL-001/v1, không biến raw evaluation FAIL thành PASS và không áp cho A5 temporal failure. Row/report phải giữ exception ID cùng raw status.

Ngay cả khi waive A3, snapshot vẫn bị chặn vì A5/A9 FAIL, A6/A8 BLOCKED và A2 PENDING. Một waiver không tự cho cả batch pass.


## 6. Lưu rule catalog và evidence quyết định

### 6.1. Một rule card có thể review

```yaml
rule_id: BR-FUL-001
rule_version: 1
title: Courier tracking must be present within grace period
lifecycle: APPROVED_IN_TRAINING
dataset: fulfillment_orders
grain: one_current_row_per_order
key: [order_id]
semantic_owner_role: fulfillment_owner_training
producer_owner_role: carrier_integration_training
implementation_owner_role: data_engineering_training
consumer_scope: fulfillment_candidate_snapshot
applicability:
  delivery_method: COURIER
  status_in: [SHIPPED, DELIVERED]
required_for_deadline: [shipped_at]
presence_normalization: trim_outer_ascii_spaces_u0020
grace_period_seconds: 900
late_boundary: evaluation_at_greater_than_or_equal_deadline
missing_prerequisite: BLOCKED
pending_behavior: RECHECK_BEFORE_FINAL_PUBLICATION
fail_behavior: BLOCK_CANDIDATE_PUBLICATION
exception_policy: exact_rule_version_and_key_with_expiry
evidence:
  decision_table: training_fixture_A1_to_A9
  input_snapshot: orders_s7
  evaluation_at: "2026-01-02T10:00:00Z"
  implementation_version: tracking_predicate_v1
```

YAML là schema minh họa do bài thiết kế, không là cấu hình dbt/Airflow có thể đặt nguyên vào dự án rồi tự chạy. Lifecycle APPROVED_IN_TRAINING nhắc rằng authority ở đây thuộc tình huống giả lập.

Một rule thực tế cần decision/approval reference có thể truy nguyên theo workflow của tổ chức. Chữ approved trong một file không tự chứng minh người có thẩm quyền đã review.

### 6.2. Tách version của rule và implementation

Rule BR-FUL-001/v1 nói grace 15 phút và boundary >=. Implementation tracking_predicate_v1 hiện thực logic đó.

- Sửa syntax/performance mà giữ outcomes trên contract có thể chỉ đổi implementation revision theo policy.
- Đổi grace 15 thành 30 phút làm semantics thay đổi, cần rule version mới và owner decision.
- Đổi gate từ block sang warn đổi response policy, cần authority/risk review tương ứng.
- Đổi source field từ shipped_at sang ingested_at thay time semantics, không chỉ là refactor code.

Mỗi quality report cần pin đủ rule set, implementation và input/evaluation time. Nếu rule catalog latest thay giữa run, kết quả có thể không tái lập.

### 6.3. Acceptance examples là giao diện giữa owner và code

Decision table A1–A9 là acceptance evidence:

```text
pickup bình thường
courier có tracking
courier thiếu nhưng chưa hạn
courier thiếu sau hạn
đúng biên deadline
thiếu timestamp prerequisite
temporal order sai
delivered thiếu delivered_at
status PENDING chưa áp dụng
```

Owner/steward kiểm tra expected outcomes và lý do. Engineering biến chúng thành test fixtures. Khi có một row thực tế bị tranh luận, bổ sung một counterexample có scope rõ rồi quyết định version/policy, không sửa code theo từng ticket mà không giữ rationale.

Tests bắt lỗi implementation nhưng không tự xác nhận rule đúng nghiệp vụ. Ngược lại, mô tả owner-approved không tự chứng minh code đã làm đúng; cần cả hai mức evidence.

### 6.4. Exceptions không là một WHERE filter bí mật

Nếu query làm:

```sql
where order_id <> 'A3'
```

mà không có exception registry/version/evidence, row A3 biến mất khỏi denominator. Người đọc không biết có một violation đang được chấp nhận tạm thời.

Nên tính raw evaluation trước, rồi join/apply exception policy:

```text
raw_status=FAIL
exception_id=EX-TRAIN-01
disposition=WAIVED
violation vẫn được đếm trong raw findings
gate dùng policy disposition theo scope đã phê chuẩn
```

Exception phải có owner/authority, reason, exact scope, validity period, expiry/review/recheck action. Không để wildcard “mọi lỗi tracking” vô thời hạn nếu ý định chỉ là A3/v1 trong 30 phút.

## 7. Đo kết quả mà không che dữ liệu chưa đánh giá được

### 7.1. Metrics theo từng rule

Ở evaluation_at 10:00 với orders_s7:

| Raw status | BR-FUL-001 | BR-FUL-002 |
|---|---:|---:|
| PASS |3 |1 |
| FAIL |2 |1 |
| PENDING |1 |0 |
| BLOCKED |1 |1 |
| NOT_APPLICABLE |2 |6 |
| Tổng evaluations |9 |9 |

Rule 1 có 7 applicable orders;5 đã quyết định PASS/FAIL,1 pending,1 blocked. Rule 2 có 3 applicable;2 đã quyết định,1 blocked.

Tách hai tỷ lệ nếu cần:

```text
Rule1 resolved coverage =5/7 ≈71,43%
Rule1 pass trong resolved =3/5 =60%

Rule2 resolved coverage =2/3 ≈66,67%
Rule2 pass trong resolved =1/2 =50%
```

Đây là metrics diễn giải theo định nghĩa của bài, không là tiêu chuẩn quality score bắt buộc. Không công bố pass rate trên resolved mà giấu pending/blocked.

Nếu0 applicable rows, ghi NOT_APPLICABLE_SCOPE hoặc metric N/A theo contract, không tự khẳng định rule chứng minh dữ liệu 100% tốt. Nếu snapshot/source không đọc được, trạng thái là NOT_EVALUATED/BLOCKED_RUN, không phải0 failures.

### 7.2. Row count khác rule-evaluation count

Hai rules ×9 rows =18 evaluations, trong đó10 applicable và 8 NOT_APPLICABLE.

```text
raw FAIL evaluations =3: A3/rule1, A9/rule1, A5/rule2
raw BLOCKED evaluations =2: A8/rule1, A6/rule2
raw PENDING evaluations =1: A2/rule1
```

Có 3 unique orders bị FAIL trong fixture. Một row tương lai có thể fail cả hai rules; khi đó failed evaluations và failed orders không còn bằng nhau.

Không gọi18 là 18 đơn hàng, không cộng FAIL/BLOCKED/PENDING của các rules rồi suy trực tiếp unique affected population.

### 7.3. Sau khi áp training exception

Ở10:00, EX-TRAIN-01 còn active cho A3/rule 1/v1:

```text
raw FAIL evaluations vẫn3
waived FAIL evaluations =1
unwaived FAIL evaluations =2
BLOCKED =2
PENDING =1
final candidate gate =HOLD
```

Không đổi rule 1 raw pass3 thành4. Raw quality chưa được sửa; chỉ một failure có policy disposition tạm thời khác.

Gate HOLD vì nhiều điều kiện chưa đạt, không phải rule computation bị lỗi runtime. Execution error là một trạng thái khác và cũng không được cho publication.

### 7.4. Time passage không tự sửa dữ liệu

A2 có deadline 10:05. Đánh giá cùng values tại đúng 10:05 sẽ chuyển missing tracking từ PENDING sang FAIL theo rule. Nhưng đó là boundary test trên fixture, không bằng chứng A2 thật vẫn thiếu code trong hệ live.

Operational recheck nên resolve snapshot/as-of mới để thấy producer đã bổ sung tracking hay chưa, rồi pin snapshot mới/evaluation_at tương ứng. Không giữ input cũ nhưng diễn giải như ảnh chụp trạng thái mới.

Tương tự, exception hết hạn 10:30 cần được re-evaluate theo policy. Đừng chờ một cron tùy ý mà không biết publication/risk response khi waiver hết hiệu lực.

### 7.5. Quarantine/hold phải bảo toàn sự kiện gốc

Nếu row bị cách ly, giữ raw input/lineage và reason. Không xóa row khỏi nguồn rồi báo dataset không còn violations.

Quarantine chỉ xử lý đường công bố trong kiến trúc cụ thể; có thể làm completeness của output giảm. Owner/consumer cần biết impacted keys/counts và quyết định liệu partial output có được phép hay không.

Trong bài, action là hold candidate snapshot, chưa định nghĩa partial publication. Không tự cắt A5/A6/A8/A9 ra rồi công bố các rows còn lại dưới nhãn đầy đủ.


## 8. Lab Python: thực thi contract và áp policy riêng

### 8.1. Phạm vi thực hành

Code tự chứa, chỉ dùng thư viện chuẩn Python. Không gọi API/database, không ghi file, không gửi thông báo.

Nó giữ hai lớp:

```text
evaluate_rules → raw status/reason
apply_exception_policy → disposition/exception evidence
```

Preconditions phát hiện duplicate keys/domain/timestamp syntax trước evaluation. Rule-specific missing timestamps vẫn được phân loại BLOCKED theo contract.

Để normalization có cùng nghĩa ở Python và SQL của bài, tracking presence chỉ trim **space ASCII U+0020 đầu/cuối**. Những ký tự whitespace/code-format khác cần rule riêng nếu domain muốn cấm; không giả presence test xác nhận carrier code hợp lệ.

### 8.2. Code tự chứa

```python
from collections import Counter
from datetime import datetime, timedelta
import copy


def utc(text):
    if not isinstance(text, str) or not text.endswith("Z"):
        raise ValueError("Timestamp must be ISO UTC with Z")
    value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if value.utcoffset() != timedelta(0):
        raise ValueError("Timestamp must be UTC")
    return value


EVALUATION_AT = utc("2026-01-02T10:00:00Z")

ROWS = [
    {"order_id": "A1", "method": "COURIER", "status": "SHIPPED",
     "shipped_at": "2026-01-02T09:30:00Z", "delivered_at": None,
     "tracking_code": "TRK-A1"},
    {"order_id": "A2", "method": "COURIER", "status": "SHIPPED",
     "shipped_at": "2026-01-02T09:50:00Z", "delivered_at": None,
     "tracking_code": None},
    {"order_id": "A3", "method": "COURIER", "status": "SHIPPED",
     "shipped_at": "2026-01-02T09:40:00Z", "delivered_at": None,
     "tracking_code": "   "},
    {"order_id": "A4", "method": "PICKUP", "status": "DELIVERED",
     "shipped_at": "2026-01-02T09:00:00Z",
     "delivered_at": "2026-01-02T09:20:00Z", "tracking_code": None},
    {"order_id": "A5", "method": "COURIER", "status": "DELIVERED",
     "shipped_at": "2026-01-02T09:00:00Z",
     "delivered_at": "2026-01-02T08:55:00Z", "tracking_code": "TRK-A5"},
    {"order_id": "A6", "method": "COURIER", "status": "DELIVERED",
     "shipped_at": "2026-01-02T09:00:00Z", "delivered_at": None,
     "tracking_code": "TRK-A6"},
    {"order_id": "A7", "method": "COURIER", "status": "PENDING",
     "shipped_at": None, "delivered_at": None, "tracking_code": None},
    {"order_id": "A8", "method": "COURIER", "status": "SHIPPED",
     "shipped_at": None, "delivered_at": None, "tracking_code": ""},
    {"order_id": "A9", "method": "COURIER", "status": "SHIPPED",
     "shipped_at": "2026-01-02T09:45:00Z", "delivered_at": None,
     "tracking_code": None},
]

EXCEPTIONS = [
    {
        "exception_id": "EX-TRAIN-01",
        "rule_id": "BR-FUL-001",
        "rule_version": 1,
        "order_id": "A3",
        "approval_state": "APPROVED_IN_TRAINING",
        "approved_by_role": "fulfillment_owner_training",
        "effective_from": "2026-01-02T09:00:00Z",
        "expires_at": "2026-01-02T10:30:00Z",
        "reason": "training carrier mapping incident",
    },
]


def validate_rows(rows):
    required = {
        "order_id", "method", "status",
        "shipped_at", "delivered_at", "tracking_code",
    }
    seen = set()
    for row in rows:
        if set(row) != required:
            raise ValueError("SNAPSHOT_SCHEMA_BLOCKER")
        key = row["order_id"]
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("SNAPSHOT_KEY_BLOCKER")
        seen.add(key)
        if row["method"] not in {"COURIER", "PICKUP"}:
            raise ValueError("METHOD_DOMAIN_BLOCKER")
        if row["status"] not in {"PENDING", "SHIPPED", "DELIVERED"}:
            raise ValueError("STATUS_DOMAIN_BLOCKER")
        if (
            row["tracking_code"] is not None
            and not isinstance(row["tracking_code"], str)
        ):
            raise ValueError("TRACKING_TYPE_BLOCKER")
        for field in ("shipped_at", "delivered_at"):
            if row[field] is not None:
                utc(row[field])


def tracking_result(row, evaluation_at):
    applicable = (
        row["method"] == "COURIER"
        and row["status"] in {"SHIPPED", "DELIVERED"}
    )
    if not applicable:
        return "NOT_APPLICABLE", "OUTSIDE_TRACKING_SCOPE"

    code = row["tracking_code"]
    if code is not None and code.strip(" ") != "":
        return "PASS", "TRACKING_PRESENT"

    if row["shipped_at"] is None:
        return "BLOCKED", "MISSING_SHIPPED_AT_FOR_DEADLINE"
    shipped_at = utc(row["shipped_at"])
    if shipped_at > evaluation_at:
        return "BLOCKED", "FUTURE_SHIPPED_AT_FOR_DEADLINE"

    deadline = shipped_at + timedelta(minutes=15)
    if evaluation_at < deadline:
        return "PENDING", "TRACKING_WITHIN_GRACE_PERIOD"
    return "FAIL", "TRACKING_MISSING_AT_OR_AFTER_DEADLINE"


def delivered_result(row, evaluation_at):
    if row["status"] != "DELIVERED":
        return "NOT_APPLICABLE", "OUTSIDE_DELIVERED_SCOPE"
    if row["shipped_at"] is None or row["delivered_at"] is None:
        return "BLOCKED", "MISSING_REQUIRED_TEMPORAL_VALUE"

    shipped_at = utc(row["shipped_at"])
    delivered_at = utc(row["delivered_at"])
    if delivered_at < shipped_at:
        return "FAIL", "DELIVERED_BEFORE_SHIPPED"
    if delivered_at > evaluation_at:
        return "FAIL", "DELIVERED_AFTER_EVALUATION_TIME"
    return "PASS", "DELIVERED_TIME_ORDER_VALID"


def evaluate_rules(rows, snapshot_id, evaluation_at):
    validate_rows(rows)
    results = []
    evaluators = (
        ("BR-FUL-001", tracking_result),
        ("BR-FUL-002", delivered_result),
    )
    for row in rows:
        for rule_id, evaluator in evaluators:
            status, reason = evaluator(row, evaluation_at)
            results.append({
                "snapshot_id": snapshot_id,
                "evaluation_at": evaluation_at.isoformat(),
                "rule_id": rule_id,
                "rule_version": 1,
                "implementation_version": "training_predicates_v1",
                "order_id": row["order_id"],
                "raw_status": status,
                "reason": reason,
            })
    return results


def apply_exception_policy(results, exceptions, evaluation_at):
    for exception in exceptions:
        if (
            utc(exception["effective_from"])
            >= utc(exception["expires_at"])
            or not exception["reason"]
        ):
            raise ValueError("INVALID_EXCEPTION_RECORD")

    applied = []
    for result in results:
        candidates = [
            exception for exception in exceptions
            if exception["approval_state"] == "APPROVED_IN_TRAINING"
            and exception["approved_by_role"] == "fulfillment_owner_training"
            and exception["rule_id"] == result["rule_id"]
            and exception["rule_version"] == result["rule_version"]
            and exception["order_id"] == result["order_id"]
            and utc(exception["effective_from"]) <= evaluation_at
            < utc(exception["expires_at"])
        ]
        if len(candidates) > 1:
            raise ValueError("OVERLAPPING_EXCEPTION_BLOCKER")

        row = dict(result)
        row["disposition"] = row["raw_status"]
        row["exception_id"] = None
        if row["raw_status"] == "FAIL" and candidates:
            row["disposition"] = "WAIVED"
            row["exception_id"] = candidates[0]["exception_id"]
        applied.append(row)
    return applied


def gate(results):
    blocked_dispositions = {"FAIL", "BLOCKED", "PENDING"}
    return (
        "HOLD"
        if any(row["disposition"] in blocked_dispositions for row in results)
        else "READY"
    )


def per_rule_counts(results, field):
    return {
        rule_id: dict(Counter(
            row[field] for row in results if row["rule_id"] == rule_id
        ))
        for rule_id in ("BR-FUL-001", "BR-FUL-002")
    }


if __name__ == "__main__":
    raw = evaluate_rules(ROWS, "orders_s7", EVALUATION_AT)
    report = apply_exception_policy(raw, EXCEPTIONS, EVALUATION_AT)
    assert len(report) == 18
    counts = per_rule_counts(report, "raw_status")
    assert counts["BR-FUL-001"] == {
        "PASS": 3, "PENDING": 1, "FAIL": 2,
        "NOT_APPLICABLE": 2, "BLOCKED": 1,
    }
    assert counts["BR-FUL-002"] == {
        "NOT_APPLICABLE": 6, "PASS": 1, "FAIL": 1, "BLOCKED": 1,
    }
    assert sum(row["raw_status"] == "FAIL" for row in report) == 3
    assert sum(row["disposition"] == "WAIVED" for row in report) == 1
    assert gate(report) == "HOLD"

    # Boundary test riêng: đúng deadline vẫn thiếu tracking.
    a2 = next(row for row in ROWS if row["order_id"] == "A2")
    assert tracking_result(
        a2, utc("2026-01-02T10:04:59Z")
    )[0] == "PENDING"
    assert tracking_result(
        a2, utc("2026-01-02T10:05:00Z")
    )[0] == "FAIL"

    # Expiry test chỉ kiểm policy, không coi snapshot cũ là live state mới.
    after_expiry = apply_exception_policy(
        raw, EXCEPTIONS, utc("2026-01-02T10:30:00Z")
    )
    a3_result = next(
        row for row in after_expiry
        if row["order_id"] == "A3" and row["rule_id"] == "BR-FUL-001"
    )
    assert a3_result["raw_status"] == "FAIL"
    assert a3_result["disposition"] == "FAIL"
    assert a3_result["exception_id"] is None

    # Independent mutation: duplicate snapshot key phải block trước chấm rules.
    try:
        evaluate_rules(ROWS + [copy.deepcopy(ROWS[0])], "bad_keys", EVALUATION_AT)
    except ValueError as error:
        assert str(error) == "SNAPSHOT_KEY_BLOCKER"
    else:
        raise AssertionError("Duplicate key was accepted")

    # Snapshot sửa giả lập mới, cùng evaluation time cho test deterministic.
    fixed = copy.deepcopy(ROWS)
    for row in fixed:
        if row["order_id"] in {"A2", "A3", "A8", "A9"}:
            row["tracking_code"] = "TRK-" + row["order_id"]
        if row["order_id"] == "A5":
            row["delivered_at"] = "2026-01-02T09:10:00Z"
        if row["order_id"] == "A6":
            row["delivered_at"] = "2026-01-02T09:20:00Z"
        if row["order_id"] == "A8":
            row["shipped_at"] = "2026-01-02T09:50:00Z"

    fixed_raw = evaluate_rules(fixed, "orders_s8_training", EVALUATION_AT)
    fixed_report = apply_exception_policy(fixed_raw, [], EVALUATION_AT)
    assert gate(fixed_report) == "READY"
    assert sum(
        row["raw_status"] == "PASS" for row in fixed_report
    ) == 10
    assert sum(
        row["raw_status"] == "NOT_APPLICABLE" for row in fixed_report
    ) == 8
    assert not any(
        row["disposition"] == "WAIVED" for row in fixed_report
    )

    print("BASE_RAW", per_rule_counts(report, "raw_status"))
    print("BASE_DISPOSITION", per_rule_counts(report, "disposition"))
    print("BASE_GATE", gate(report))
    print("FIXED_GATE", gate(fixed_report))
```

### 8.3. Code không tự tạo approval hoặc sửa dữ liệu thật

Exception evaluator tin training fixture đã cho; nó không xác minh chữ ký, IAM, ticket hay approval system. Trong production, registry permissions và authority/version checks phải được thực hiện bởi cơ chế được tổ chức chấp thuận.

Snapshot sửa ở cuối code là mutation fixture để kiểm tra detector/gate có phản ứng đúng. Nó không hướng dẫn data engineer tự điền tracking/timestamps giả cho records thật. Corrections thực phải đến từ source/owner evidence hợp lệ.

Test expiry áp policy lên raw findings cũ để kiểm boundary, nên không tạo một report live mới đầy đủ. Production report cần phân biệt evaluation_at của raw rules, policy_evaluated_at và input snapshot/as-of khi recheck.

Gate READY chỉ nói hai rules này và prerequisites được code thực thi đều không chặn trong fixture. Nó không chứng minh mọi tính chất dữ liệu hoặc mọi business rules đã đúng.


## 9. Hiện thực bằng SQL và dbt

### 9.1. Query PostgreSQL 16 tự chứa

Query dưới là fixture chỉ đọc bằng CTE, không tạo/sửa tables. Nó dùng timestamp UTC và trim space ASCII rõ ràng, cùng các outcomes của Python.

Precondition blocker khiến query không trả các row evaluations như thể đã chấm hợp lệ. Training exception được áp sau raw status, giữ nguyên FAIL gốc.

```sql
WITH
run_context AS (
    SELECT
        'orders_s7'::text AS snapshot_id,
        TIMESTAMPTZ '2026-01-02 10:00:00+00' AS evaluation_at
),
orders(order_id, method, status, shipped_at, delivered_at, tracking_code) AS (
    VALUES
        ('A1'::text, 'COURIER'::text, 'SHIPPED'::text,
         TIMESTAMPTZ '2026-01-02 09:30:00+00', NULL::timestamptz, 'TRK-A1'::text),
        ('A2', 'COURIER', 'SHIPPED',
         TIMESTAMPTZ '2026-01-02 09:50:00+00', NULL, NULL),
        ('A3', 'COURIER', 'SHIPPED',
         TIMESTAMPTZ '2026-01-02 09:40:00+00', NULL, '   '),
        ('A4', 'PICKUP', 'DELIVERED',
         TIMESTAMPTZ '2026-01-02 09:00:00+00',
         TIMESTAMPTZ '2026-01-02 09:20:00+00', NULL),
        ('A5', 'COURIER', 'DELIVERED',
         TIMESTAMPTZ '2026-01-02 09:00:00+00',
         TIMESTAMPTZ '2026-01-02 08:55:00+00', 'TRK-A5'),
        ('A6', 'COURIER', 'DELIVERED',
         TIMESTAMPTZ '2026-01-02 09:00:00+00', NULL, 'TRK-A6'),
        ('A7', 'COURIER', 'PENDING', NULL, NULL, NULL),
        ('A8', 'COURIER', 'SHIPPED', NULL, NULL, ''),
        ('A9', 'COURIER', 'SHIPPED',
         TIMESTAMPTZ '2026-01-02 09:45:00+00', NULL, NULL)
),
key_counts AS (
    SELECT order_id, count(*) AS n
    FROM orders
    GROUP BY order_id
),
input_issues AS (
    SELECT 'INVALID_ID_OR_DOMAIN'::text AS reason
    FROM orders
    WHERE order_id IS NULL OR order_id = ''
       OR method IS NULL OR method NOT IN ('COURIER', 'PICKUP')
       OR status IS NULL OR status NOT IN ('PENDING', 'SHIPPED', 'DELIVERED')

    UNION ALL

    SELECT 'NON_UNIQUE_ORDER_KEY'
    FROM key_counts
    WHERE n <> 1
),
input_gate AS (
    SELECT count(*) AS issue_count FROM input_issues
),
rule_001 AS (
    SELECT
        c.snapshot_id,
        c.evaluation_at,
        o.order_id,
        'BR-FUL-001'::text AS rule_id,
        1 AS rule_version,
        CASE
            WHEN NOT (
                method = 'COURIER'
                AND status IN ('SHIPPED', 'DELIVERED')
            ) THEN 'NOT_APPLICABLE'
            WHEN tracking_code IS NOT NULL
             AND btrim(tracking_code, ' ') <> '' THEN 'PASS'
            WHEN shipped_at IS NULL THEN 'BLOCKED'
            WHEN shipped_at > c.evaluation_at THEN 'BLOCKED'
            WHEN c.evaluation_at < shipped_at + INTERVAL '15 minutes'
                THEN 'PENDING'
            ELSE 'FAIL'
        END AS raw_status,
        CASE
            WHEN NOT (
                method = 'COURIER'
                AND status IN ('SHIPPED', 'DELIVERED')
            ) THEN 'OUTSIDE_TRACKING_SCOPE'
            WHEN tracking_code IS NOT NULL
             AND btrim(tracking_code, ' ') <> '' THEN 'TRACKING_PRESENT'
            WHEN shipped_at IS NULL THEN 'MISSING_SHIPPED_AT_FOR_DEADLINE'
            WHEN shipped_at > c.evaluation_at
                THEN 'FUTURE_SHIPPED_AT_FOR_DEADLINE'
            WHEN c.evaluation_at < shipped_at + INTERVAL '15 minutes'
                THEN 'TRACKING_WITHIN_GRACE_PERIOD'
            ELSE 'TRACKING_MISSING_AT_OR_AFTER_DEADLINE'
        END AS reason
    FROM orders o
    CROSS JOIN run_context c
    WHERE (SELECT issue_count FROM input_gate) = 0
),
rule_002 AS (
    SELECT
        c.snapshot_id,
        c.evaluation_at,
        o.order_id,
        'BR-FUL-002'::text AS rule_id,
        1 AS rule_version,
        CASE
            WHEN status <> 'DELIVERED' THEN 'NOT_APPLICABLE'
            WHEN shipped_at IS NULL OR delivered_at IS NULL THEN 'BLOCKED'
            WHEN delivered_at < shipped_at THEN 'FAIL'
            WHEN delivered_at > c.evaluation_at THEN 'FAIL'
            ELSE 'PASS'
        END AS raw_status,
        CASE
            WHEN status <> 'DELIVERED' THEN 'OUTSIDE_DELIVERED_SCOPE'
            WHEN shipped_at IS NULL OR delivered_at IS NULL
                THEN 'MISSING_REQUIRED_TEMPORAL_VALUE'
            WHEN delivered_at < shipped_at THEN 'DELIVERED_BEFORE_SHIPPED'
            WHEN delivered_at > c.evaluation_at
                THEN 'DELIVERED_AFTER_EVALUATION_TIME'
            ELSE 'DELIVERED_TIME_ORDER_VALID'
        END AS reason
    FROM orders o
    CROSS JOIN run_context c
    WHERE (SELECT issue_count FROM input_gate) = 0
),
raw_results AS (
    SELECT * FROM rule_001
    UNION ALL
    SELECT * FROM rule_002
),
training_exception AS (
    SELECT
        'EX-TRAIN-01'::text AS exception_id,
        'BR-FUL-001'::text AS rule_id,
        1 AS rule_version,
        'A3'::text AS order_id,
        TIMESTAMPTZ '2026-01-02 09:00:00+00' AS effective_from,
        TIMESTAMPTZ '2026-01-02 10:30:00+00' AS expires_at,
        'APPROVED_IN_TRAINING'::text AS approval_state
),
policy_results AS (
    SELECT
        r.*,
        CASE
            WHEN r.raw_status = 'FAIL' AND e.exception_id IS NOT NULL
                THEN 'WAIVED'
            ELSE r.raw_status
        END AS disposition,
        CASE
            WHEN r.raw_status = 'FAIL' THEN e.exception_id
            ELSE NULL
        END AS exception_id
    FROM raw_results r
    LEFT JOIN training_exception e
      ON e.rule_id = r.rule_id
     AND e.rule_version = r.rule_version
     AND e.order_id = r.order_id
     AND e.approval_state = 'APPROVED_IN_TRAINING'
     AND e.effective_from <= r.evaluation_at
     AND r.evaluation_at < e.expires_at
),
output AS (
    SELECT
        snapshot_id, evaluation_at, order_id,
        rule_id, rule_version, raw_status, reason,
        disposition, exception_id
    FROM policy_results

    UNION ALL

    SELECT
        c.snapshot_id, c.evaluation_at, NULL::text,
        'SNAPSHOT_PREREQUISITE', 1, 'BLOCKED',
        'INPUT_KEY_OR_DOMAIN_BLOCKER', 'BLOCKED', NULL::text
    FROM run_context c
    WHERE (SELECT issue_count FROM input_gate) > 0
)
SELECT *
FROM output
ORDER BY rule_id, order_id NULLS FIRST;
```

Typed TIMESTAMPTZ literals ở fixture khiến parse errors phát sinh trước evaluation. Với raw source strings, cần một bước parse/type validation có report lỗi trước query này; không cast thất bại thành null rồi âm thầm bỏ qua.

Training exception CTE chỉ có một row đã xác định. Khi dùng exception registry thật, kiểm tra interval validity, authority, uniqueness/overlaps trước join; nhiều exception rows khớp một evaluation có thể nhân report và làm metrics sai.

### 9.2. Tự đối chiếu SQL

Expected18 evaluations của hai rules. Trong policy output:

```text
A3 / BR-FUL-001:
  raw_status=FAIL
  disposition=WAIVED
  exception_id=EX-TRAIN-01

A9 / BR-FUL-001:
  raw_status=FAIL
  disposition=FAIL

A5 / BR-FUL-002:
  raw_status=FAIL
  disposition=FAIL

A2 / BR-FUL-001:
  PENDING

A8 / BR-FUL-001, A6 / BR-FUL-002:
  BLOCKED
```

Không có predicate nào tự thay status dữ liệu nguồn hoặc điền tracking/timestamps. Query đo và áp policy; correction là workflow khác.

Đổi SQL time/grace/case order có thể đổi outcome. Ví dụ check deadline trước presence có thể làm một order có tracking hợp lệ bị fail chỉ vì nó đã cũ. Acceptance table bảo vệ chính semantics đó.

### 9.3. Một model findings và một dbt gate

Trong một project dbt đã có input/registry snapshot-pinned, tạo model evaluations tương đương logic trên, bao gồm:

```text
snapshot_id
evaluation_at và policy_evaluated_at khi khác nhau
rule_id/rule_version/implementation_version
order_id
raw_status/reason
disposition/exception_id
```

Test singular cho **final candidate gate của scenario** có thể là:

```sql
-- tests/fulfillment_candidate_is_ready.sql
{{ config(severity='error', error_if='!=0', warn_if='!=0') }}

select *
from {{ ref('fulfillment_rule_evaluations') }}
where disposition in ('FAIL', 'BLOCKED', 'PENDING')
```

Đây là fragment, không là dbt project tự chạy. Model ref phải thực sự chứa đúng input snapshot/evaluation time/rule set và prerequisite blockers. Không đọc latest hoặc chỉ trả failures mà làm mất coverage của execution.

Theo dbt, data tests là queries tìm records vi phạm;0 failing rows có nghĩa assertion của test pass khi query được thực thi đúng. [dbt data tests](https://docs.getdbt.com/docs/build/data-tests).

Base policy report trả 5 blocking evaluations: A9/rule 1, A5/rule 2, A8/rule 1, A6/rule 2 và A2/rule 1. Raw FAIL count 3 là metric khác; waiver A3 và pending/blocked làm hai counts không bằng nhau.

### 9.4. Đừng mã hóa sai đơn vị threshold

Một yêu cầu owner là “tối đa 0,5% applicable rows thiếu tracking đã quá hạn” không thể hiện trực tiếp bằng `error_if='>0.5'` nếu test đang trả count rows.

Phải định nghĩa:

```text
numerator: overdue tracking FAILs theo predicate nào
denominator: applicable orders, mature applicable hay resolved?
unknown/pending có được loại khỏi denominator không và vì sao?
đơn vị: ratio0..1, percent0..100 hay count?
minimum population và empty scope behavior
action threshold/boundary
```

Sau đó implement metric/gate đúng đơn vị. Với fixture, policy là zero unwaived FAIL và không applicable BLOCKED/PENDING cho final publication, không dùng threshold 0,5%.

dbt severity/error_if/warn_if điều khiển phản ứng theo failure value đã tính; đổi warn không sửa dữ liệu hoặc assertion nghiệp vụ. [Test severity](https://docs.getdbt.com/reference/resource-configs/severity).

### 9.5. Failure evidence có lifecycle riêng

Có thể dùng failure tables/report artifacts theo engine/dbt configuration, nhưng lưu current failures không tự là lịch sử audit append-only. dbt store_failures có behavior thay thế kết quả trước của cùng test theo tài liệu. [store_failures](https://docs.getdbt.com/reference/resource-configs/store_failures).

Nếu cần so rule v1/v2 qua nhiều snapshots, lưu report theo reconciliation/evaluation run ID với input/rule/evaluation identities và retention/access phù hợp. Không overwrite một report cũ rồi mất căn cứ tại sao candidate trước bị hold.

Orchestrator giữ status/count/report reference nhỏ. Detailed failing rows/exception reasons có thể nhạy cảm; không gửi toàn bộ dataset vào logs/XCom/notification.

## 10. Đưa rule vào vận hành cùng owner

### 10.1. Từ draft tới enforcement có giai đoạn

Một lifecycle khả thi:

```text
PROPOSED
    → SEMANTICS_REVIEWED
    → CANDIDATE_IMPLEMENTED
    → ACCEPTANCE_TESTED
    → SHADOW/OBSERVE
    → APPROVED_FOR_DEFINED_ACTION
    → ENFORCED
    → REVIEWED/REVISED/DEPRECATED
```

Đây là workflow mẫu, không là yêu cầu mọi tổ chức phải có đúng các tên states. Authority/approval phải theo tổ chức và authorization có sẵn, không tự thêm một vòng xin phép vì label trong bài.

Shadow mode ghi raw findings/coverage và hỏi owner về false positives/negatives, chưa tự chặn publication. Enforcement chỉ áp action scope đã thống nhất; không bật hàng trăm rules blocking cùng lúc vì tests parse được.

### 10.2. Review evidence, không chỉ số failures

Cùng owner xem:

- Examples pass/fail/pending/blocked/not-applicable.
- Mẫu lỗi theo nguồn/method/status/age/risk, với quyền truy cập phù hợp.
- Denominators, unknown counts và applicability.
- Impact nếu block/partial publish/warn.
- Chi phí scan/source load và alert volume.
- Corrective route, recheck window và exception expiry.

Một spike có thể do source outage, rule logic sai hoặc product rollout hợp lệ chưa cập nhật domain. Chẩn đoán trước khi tự động sửa data/threshold.

False negative cũng quan trọng: có tracking string nhưng mã vô nghĩa vẫn pass presence rule, nên owner phải hiểu rule này **chỉ đo presence**. Nếu cần carrier-validity assertion, thêm rule có nguồn/query/cost/privacy contract tương ứng.

### 10.3. Alert phải có người hành động được

Thông tin cần có:

```text
rule ID/version và business meaning ngắn
input snapshot/interval/evaluation time
impact counts/denominators/status buckets
affected output/gate state
report reference theo access policy
triage/correction owner route
runbook/recheck/exception expiry
```

Không gửi mỗi “test failed” với một SQL query dài. Không gửi payload nhạy cảm hoặc credential trong alerts.

Một lần producer chậm tạo hàng nghìn findings có thể cần group/dedup alerts theo incident/source/rule, thay vì một message mỗi row. Alert routing/aggregation không được làm findings biến mất khỏi report.

Bài chỉ mô tả nội dung alert, không gọi công cụ gửi tin nhắn cho các vai trò giả lập.

### 10.4. Khi rule fail, xác định lớp phải sửa

| Quan sát | Hướng triage |
|---|---|
| A3 blank tracking quá hạn | Producer/carrier mapping hoặc ingestion gap |
| A5 delivered trước shipped | Source timestamps/semantic mapping/version ordering |
| A6 delivered thiếu timestamp | Required-data completeness/source issue |
| A8 không có shipped_at để tính deadline | Prerequisite/producer timeline issue |
| A2 trong grace | Theo dõi/recheck, chưa kết luận overdue |
| Nhiều PICKUP bị tracking fail | Applicability implementation có thể sai |

Không biến mọi failure thành task infrastructure retry. Cùng snapshot/rule sai sẽ cho cùng kết quả; lặp SQL không sửa source nghiệp vụ.

Nếu implementation sai contract, sửa code và version report/recheck. Nếu contract cần đổi theo quy trình mới, owner quyết định semantics/version. Nếu data thật sai, source/correction workflow sửa có lineage.

### 10.5. Khắc phục và cutover đúng scope

Sau source fix, pin snapshot mới và đánh giá rule versions được phép. Không sửa values trực tiếp trong report để chuyển FAIL thành PASS.

Nếu candidate snapshot được hold, current output đã tốt có thể tiếp tục được phục vụ theo freshness/consumer policy. Ghi rõ stale/provisional state nếu có; không lặng lẽ dùng dữ liệu cũ mà nói mới.

Rerun chỉ checks/transform/output bị ảnh hưởng khi upstream artifacts còn hợp lệ. Nếu correction làm output business thay đổi, tạo generation/version mới và kiểm tra downstream impact.

Giải quyết issue cần bằng chứng recheck/status/time/rule/source version, không chỉ một comment “đã fix” hoặc một task màu xanh.


## 11. Thay đổi rule mà không viết lại lịch sử

### 11.1. Biến thể grace 30 phút

Giả sử owner trong một **thí nghiệm training độc lập** đề xuất BR-FUL-001/v2 đổi grace từ 15 lên 30 phút, các quyết định khác giữ nguyên.

Trên cùng orders_s7/evaluation_at 10:00:

```text
A2: deadline10:20 → PENDING
A3: deadline10:10 → PENDING thay cho FAIL
A9: deadline10:15 → PENDING thay cho FAIL
A1/A5/A6: có tracking → PASS
A8: không tính được deadline → BLOCKED
A4/A7: NOT_APPLICABLE
```

Rule 1/v2 có PASS 3,PENDING 3,BLOCKED 1,NOT_APPLICABLE 2,FAIL 0. Rule 2 không đổi, nên snapshot vẫn HOLD theo final policy.

Raw failure count giảm từ2 xuống 0 cho rule 1 vì semantics changed, không có source row nào được sửa. Dashboard phải hiển thị rule version và không diễn giải đó là producer quality đã phục hồi.

Training exception EX-TRAIN-01 gắn rule_version1, không tự áp v2. Dù A3/v2 đang pending nên chưa cần waive FAIL, version scoping vẫn quan trọng khi rules thay đổi khác.

### 11.2. Dual evaluation hỗ trợ đánh giá tác động

Chạy v1/v2 song song trên cùng snapshot/evaluation time giúp owner xem outcome changes:

```text
key/rule
old raw status + reason
new raw status + reason
input identity giữ nguyên
proposed action/gate impact
```

Không cộng evaluations của hai versions thành một quality rate chung. Mỗi version có contract/denominator/status counts riêng.

Khi effective date của rule thay đổi trong tương lai, cần policy quyết định historical replay dùng rule cũ hay rule mới. Một backfill kỹ thuật không tự được phép áp semantics hiện tại cho mọi lịch sử.

### 11.3. Những thay đổi cần version/review

| Thay đổi | Ý nghĩa có thể thay |
|---|---|
|15→30 phút grace | Khi nào thiếu tracking thành vi phạm |
|>=→> tại deadline | Outcome đúng biên |
|COURIER→mọi method | Applicability và false positives PICKUP |
|shipped_at→ingested_at | Clock/business event làm mốc |
|trim spaces→xóa mọi whitespace bên trong | Presence/format normalization |
|BLOCKED→PASS | Cách xử lý missing evidence |
|block→warn | Rủi ro/action publication |
|exception expiry bị bỏ | Khoảng chấp nhận failure |
|schema/key/grain đổi | Đơn vị đánh giá và uniqueness |

Một “refactor” cần giữ acceptance outcomes nếu semantics không đổi. Nếu outcome thay, giải thích tại sao và version đúng lớp; không sửa expected tests tự động cho code mới pass.

### 11.4. Gate phải kiểm tra evaluation coverage

Ngay cả predicate đúng, một implementation trả 0 rows vì filter sai có thể làm test `where disposition in (...)` pass.

Pipeline cần kiểm tra:

```text
snapshot đã được đọc đúng và có row count/keys hợp lệ
required rule IDs/versions có mặt
mỗi order/rule expected có đúng1 evaluation
không thiếu/duplicate evaluations
raw status/disposition thuộc domain
exceptions/registry được validate
required gate tests đã chạy, không skipped/missing
```

Với fixture, expected 9 keys ×2 rules =18 evaluations. Khi snapshot rỗng hợp lệ, expected0 nhưng report vẫn phải có run-level evidence/decision cho empty scope. Khi source unavailable, không dùng empty relation để giả pass.

Python gate trong lab nhận results đã sinh bởi evaluate_rules trên fixture hợp lệ. Khi production nhận external evaluation table, coverage/prerequisite checks là phần bắt buộc của integration contract, không chỉ gọi gate trên một list rỗng rồi nhận READY.

### 11.5. Review cadence và retirement

Rule có thể hết phù hợp khi quy trình fulfillment đổi, một source được thay hoặc consumers không dùng output nữa.

Review cần xem owner còn đúng, definitions/source fields có đổi, failures/exceptions có bị bỏ mặc, alert/action có tạo giá trị và cost có hợp lý không.

Deprecate có version/effective date và consumers impact; giữ reports/history cần audit. Không xóa một rule đang fail để dashboard xanh rồi không ghi lý do. Một rule retired hợp lệ là một quyết định về contract, không là proof dữ liệu lịch sử từng đạt.

## 12. Bài tập tự làm

Dùng snapshot orders_s7, evaluation_at 10:00 UTC, hai rules v1 và training exception đã cho. Các variants là thí nghiệm độc lập; không cộng kết quả chúng vào base.

### Bài 1 — Chuyển câu mơ hồ thành câu hỏi cụ thể

Với yêu cầu “đơn đã giao phải có tracking”, liệt kê các câu hỏi cần owner/source/consumer quyết định trước khi bật blocking gate.

Phân biệt ba lớp business assertion, measurement và response. Vì sao engineer không nên tự suy mọi null tracking là lỗi, còn owner không chỉ cần duyệt một tên test “not_null”?

### Bài 2 — Phân vai và authority

Chọn trách nhiệm cho semantic owner, producer owner, steward, data engineer, consumer owner và operations trong tình huống.

Nếu source team nói SHIPPED là “đã tạo nhãn” còn fulfillment owner nói là “đã bàn giao courier”, cần làm gì trước implementation? Có thể chạy measurement proposed/shadow không? Có được gọi training approval trong bài là phê duyệt thật không?

### Bài 3 — Điền decision table

Tại10:00, xác định raw outcomes cho A1–A9 của hai rules. Giải thích cụ thể:

- A2 so với A9.
- A4 pickup.
- A5 có tracking nhưng temporal order sai.
- A6/A8 thiếu bằng chứng.
- A7 PENDING.

Tại đúng 10:05, nếu giữ values A2 thiếu tracking, boundary test cho outcome nào?

### Bài 4 — Metrics và denominator

Tính raw status counts của từng rule, applicable population, resolved coverage và pass rate trong resolved.

Tính tổng rule evaluations/applicable evaluations/raw failures/blocked/pending. Vì sao không gọi18 evaluations là 18 orders hoặc chỉ công bố pass rate mà giấu BLOCKED/PENDING?

### Bài 5 — Exception có expiry

Áp EX-TRAIN-01 ở 10:00:

- Raw status A3 có đổi không?
- Disposition/exception evidence là gì?
- Batch gate có READY không?
- Đúng 10:30 exception còn active không?
- Có áp cho A5/rule 2 hoặc BR-FUL-001/v2 không?

Vì sao filter `order_id <> 'A3'` không là một exception workflow đủ?

### Bài 6 — Đọc implementation và dbt gate

Giải thích vì sao evaluate raw trước rồi apply exception policy, validate duplicate keys trước rules và pin evaluation_at thay now().

SQL trim space ASCII có cần khớp Python normalization không? Một tracking string hiện diện có chứng minh carrier code hợp lệ không?

Base singular gate trả bao nhiêu blocking evaluations? Nếu model trả 0 rows do lỗi scope, cần checks nào để tránh false PASS?

### Bài 7 — Thay rule version

Trong variant grace 30 phút, tính outcomes/counts BR-FUL-001/v2 trên cùng snapshot/evaluation time. Dữ liệu đã tốt lên chưa? Batch có final READY không khi rule 2 giữ nguyên?

Nêu evidence/version/effective-time decisions cần có khi áp rule mới cho future runs và historical backfill.

### Bài 8 — Sửa nguồn và vận hành

Owner/producer cung cấp corrections giả lập như fixed snapshot của lab: tracking cho A2/A3/A8/A9, temporal timestamps hợp lệ cho A5/A6 và shipped_at cho A8.

Nêu cách pin snapshot mới, recheck và publication. Không được làm gì với raw findings/report cũ hoặc values chưa có evidence thật?

Thiết kế một alert/action record đủ cho người sửa và ba failure-injection tests để bảo vệ contract khi đưa vào dbt/Spark/orchestrator.

## 13. Tự đối chiếu

### Đáp án 1

Cần hỏi grain/key, nghĩa status, method applicability, source/authority, clock/timestamp, grace/boundary, blank/null normalization, missing prerequisites, output scope/action, exception authority/expiry và recheck.

Business assertion nói khi nào dữ liệu được coi đúng. Measurement nói query/input/version/predicate được thực hiện ra sao. Response nói cảnh báo/hold/quarantine/publication nào bị ảnh hưởng.

PICKUP hoặc order PENDING không cần tracking theo scenario, nên not_null toàn cột tạo false positives. Owner cần duyệt semantics/examples/action chứ tên test không mô tả đủ outcomes. Engineer chịu trách nhiệm implementation nhưng không tự cấp business authority cho các assumptions chưa quyết.

### Đáp án 2

Semantic owner quyết định nghĩa/rủi ro/scope. Producer owner giải thích và sửa dữ liệu ở nơi tạo. Steward chuẩn hóa glossary/examples/triage. Engineer hiện thực/pin/test/lineage. Consumer owner quyết định tác động output. Operations xử lý execution/admission/alerts phối hợp các bên.

Nghĩa SHIPPED chưa thống nhất là OPEN_DECISION. Cần đối chiếu process/source events và chốt mapping, không chọn một nghĩa theo tên cột. Có thể profiling/shadow với nhãn proposed để thu evidence nhưng chưa gọi đó là enforcement đã được owner xác nhận.

Các approvals/roles trong bài chỉ training. Bài không liên hệ hoặc nhận phê duyệt từ người thật.

### Đáp án 3

| Key | Rule 1 tracking | Rule 2 delivered-time |
|---|---|---|
| A1 | PASS | NOT_APPLICABLE |
| A2 | PENDING | NOT_APPLICABLE |
| A3 | FAIL | NOT_APPLICABLE |
| A4 | NOT_APPLICABLE | PASS |
| A5 | PASS | FAIL |
| A6 | PASS | BLOCKED |
| A7 | NOT_APPLICABLE | NOT_APPLICABLE |
| A8 | BLOCKED | NOT_APPLICABLE |
| A9 | FAIL | NOT_APPLICABLE |

A2 deadline 10:05 chưa tới; A9 deadline 10:00 đúng biên nên fail. A4 pickup là normal not-applicable branch cho tracking, temporal still pass. A5 pass presence nhưng delivered 08:55 trước shipped 09:00 nên rule 2 fail.

A6 thiếu delivered_at, A8 thiếu shipped_at để tính tracking deadline: blocked measurement/prerequisite, không pass. A7 status PENDING chưa nằm applicability của cả hai rules.

Boundary test A2 tại đúng 10:05, values vẫn thiếu code → FAIL. Operational recheck thực tế cần snapshot/as-of mới để biết source đã bổ sung chưa.

### Đáp án 4

Rule 1:PASS 3,FAIL 2,PENDING 1,BLOCKED 1,NOT_APPLICABLE 2.
Applicable 7;resolved 5;coverage 5/7≈71,43%;pass trong resolved 3/5=60%.

Rule 2:PASS 1,FAIL 1,BLOCKED 1,NOT_APPLICABLE 6.
Applicable 3;resolved 2;coverage 2/3≈66,67%;pass trong resolved 1/2=50%.

Tổng 18 evaluations trên 9 orders;applicable 10;raw FAIL 3;BLOCKED 2;PENDING 1;NOT_APPLICABLE 8.

Một order có thể có hai evaluations khác outcome. Số failures theo evaluations khác unique affected keys nói chung. Bỏ blocked/pending khỏi report làm tỷ lệ trên resolved trông tốt dù nhiều data chưa đánh giá xong.

### Đáp án 5

Ở10:00, A3/rule 1/v1 vẫn raw_status FAIL. Policy disposition WAIVED, kèm EX-TRAIN-01 và authority/period evidence. Raw FAIL tổng vẫn 3;unwaived FAIL 2,blocked 2,pending 1 nên gate HOLD.

Đúng 10:30 không active vì interval exception loại cuối. Không áp A5/rule 2 hoặc rule 1/v2; scope gồm exact rule/version/key.

Filter A3 ra khỏi query làm mất raw failure/denominator/evidence và có thể tồn tại vô hạn không review. Exception hợp lệ cần raw findings còn nguyên, authority/reason/scope/expiry, action policy và recheck.

### Đáp án 6

Tách raw/policy giúp thấy data vẫn vi phạm dù được chấp nhận tạm. Precondition key validation tránh multiple rows một order làm metrics/predicate mất grain. Pin evaluation_at giúp replay cùng điều kiện thời gian thay vì kết quả đổi theo now().

Normalization phải cùng semantics. Lab Python strip(" ") và SQL btrim(...,' ') trim ASCII space đầu/cuối; không tự coi mọi whitespace hoặc mã tracking khác format là tương đương.

Presence không chứng minh carrier-validity. Đó là một assertion khác cần nguồn/authority/predicate riêng.

Gate base trả 5 blocking evaluations: A9/rule 1,A5/rule 2,A8/rule 1,A6/rule 2,A2/rule 1. A3 waiver không block nhưng raw FAIL vẫn được báo.

Cần expected coverage9×2=18, đúng rule versions/keys/one evaluation mỗi pair, prerequisite/run execution evidence và no missing/skipped required tests. Model/query rỗng vì lỗi không là0 violations đáng tin.

### Đáp án 7

Rule 1/v2 grace 30:

```text
A1/A5/A6 PASS
A2/A3/A9 PENDING
A8 BLOCKED
A4/A7 NOT_APPLICABLE
FAIL0
```

Counts PASS 3,PENDING 3,BLOCKED 1,NOT_APPLICABLE 2. Source rows không đổi; raw failures giảm do định nghĩa deadline đổi, không là producer đã sửa chất lượng.

Final gate vẫn HOLD vì pending/blocked và rule 2 còn A5 FAIL/A6 BLOCKED. EX-TRAIN-01 v1 không tự trở thành v2 exception.

Cần version/new decision rationale, dual-evaluation impact trên cùng snapshot/time, owner/action authority, effective date và historical-replay policy. Report histories giữ versions; không SUM hai versions thành một rate hoặc sửa expected tests vô cớ.

### Đáp án 8

Pin snapshot sửa mới, giữ evaluation/as-of theo mục tiêu kiểm thử, chạy prerequisites rồi rules/exception policy/gate đầy đủ. Training fixed fixture có 10 applicable PASS và 8 NOT_APPLICABLE, không cần WAIVED; READY chỉ trong phạm vi rules của bài.

Corrections thật cần source/owner evidence. Không tự tạo tracking/timestamps giả, không edit raw report cũ thành PASS và không xóa quarantine/errors khỏi denominator để làm dashboard xanh. Lưu link source fix/new snapshot/rule/report/publication generation.

Alert record nên có rule/version/business meaning, input/time, counts/coverage/statuses, impacted output/gate, protected report ref, correction/triage route, exception expiry và runbook/recheck action.

Ba tests quan trọng có thể là:

1. Đúng deadline và exception expiry: >= hoặc exclusive end đúng, không vô hạn pending/waiver.
2. Duplicate keys/missing prerequisites/empty evaluation output: blocked và coverage checks ngăn false PASS.
3. Rule/version/key không khớp hoặc overlapping exceptions: không waive nhầm, raw findings không biến mất.

Có thể thêm changed applicability/PICKUP và wrong snapshot/report identity. Unit/fixture pass chưa thay integration tests của storage/adapter/orchestrator và authority workflow.
