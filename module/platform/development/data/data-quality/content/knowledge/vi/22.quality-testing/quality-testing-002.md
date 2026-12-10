# Thiết kế bộ dữ liệu mẫu có kết quả mong đợi rõ ràng

## Mục tiêu học tập

Trong chương **Kiểm thử chất lượng** của module **DATA_QUALITY**, một kiểm thử chỉ có giá trị khi xác định rõ **dữ liệu đầu vào, hợp đồng cần kiểm, bằng chứng tham chiếu và kết quả mong đợi**. Câu lệnh SQL chạy không lỗi hoặc một phép assert trả true chưa chứng minh dữ liệu đủ, chính xác hay được phép công bố. Ngược lại, một hàng lỗi được dự đoán **FAIL** và bị hệ thống chặn đúng cách là **một kiểm thử thành công**.

Module DATA_QUALITY đánh giá dữ liệu theo **độ đầy đủ (completeness), tính hợp lệ (validity), độ chính xác (accuracy), tính nhất quán (consistency), tính duy nhất (uniqueness) và tính kịp thời (timeliness)** thay vì chỉ kiểm định dạng. Trong bài này, người học thiết kế một bộ dữ liệu mẫu có cả các trường hợp **PASS, FAIL và UNKNOWN**, dùng **data profiling**, định nghĩa **tử số/mẫu số**, đối chiếu nguồn tham chiếu độc lập, kiểm soát các bản ghi bị lỗi và kiểm tra cổng phát hành lô bằng **PostgreSQL và Java 17**.

Hoàn thành bài học, người học có thể:

1. Viết một **test contract** mô tả grain, scope, rule version, ngưỡng, cửa sổ thời gian và phụ thuộc nguồn.
2. Thiết kế **fixture** bao phủ trường hợp hợp lệ, biên, sai định dạng, sai nghiệp vụ, lặp khóa, thiếu tham chiếu, trễ và chưa đủ bằng chứng.
3. Tạo **expected result (test oracle)** độc lập với logic đang được kiểm, tránh tự lấy output hệ thống làm chuẩn.
4. Dự đoán verdict **ở từng hàng**, số lượng P/F/UNKNOWN, tổng amount được chấp nhận và trạng thái **batch gate**.
5. Giải thích tình huống **18 dòng đầu vào vẫn thiếu một order_id kỳ vọng** do một order khác bị lặp.
6. Viết SQL kiểm từng rule, khóa lỗi, đối soát **expected ID set** và xây bảng kết quả đủ để so với oracle.
7. Viết Java 17 với **BigDecimal, Instant, Regex và assertion** cho bộ dữ liệu tương tự.
8. Bổ sung **boundary tests, metamorphic tests, mutation tests, negative tests và fault injection** mà không tạo PASS giả.
9. Thiết kế **quarantine, versioned fixtures, regression suite, CI gate, replay và báo cáo DQ** có thể tái hiện.

> **Quy tắc thực hành:** Một fixture tốt không chỉ chứa “dữ liệu đẹp”. Nó phải **làm rõ chính xác điều gì được phép xảy ra và điều gì không**, có đủ bằng chứng cho kỳ vọng, và thất bại khi triển khai sai.

## 1. Kiểm thử chất lượng dữ liệu khác chạy thử truy vấn

### 1.1. Ba tầng cần tách

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| **Input fixture** | Những row, reference snapshots và metadata nào được cung cấp? | 18 deliveries chứa order_id, customer_id, amount_text, thời gian |
| **Oracle** | Hệ thống **phải** trả kết quả gì theo hợp đồng? | R13 FAIL_AMOUNT_MISMATCH, R17 UNKNOWN_LEDGER_NOT_FINAL |
| **System under test** | SQL/Java/pipeline thật đã trả gì? | DQ result table và quyết định BLOCKED/PASS_RELEASE |

**Fixture không tự là oracle.** Một nguồn CSV có thể ghi amount_text=75.00; nếu nguồn nghiệp vụ được kiểm toán cho biết order này phải là 70.00 thì số 75 không thể được dùng làm “expected accuracy” chỉ vì nó có mặt trong input.

**Oracle không được tính bằng chính hàm đang kiểm.** Nếu test gọi cùng logic xử lý ở cả nhánh “actual” và nhánh “expected”, một lỗi có thể xuất hiện ở cả hai bên mà phép so sánh vẫn PASS.

### 1.2. Bốn loại kết quả quan sát

- **PASS:** bản ghi đáp ứng các quy tắc bắt buộc, phụ thuộc đã đủ bằng chứng.
- **FAIL:** có bằng chứng xác nhận vi phạm một hay nhiều quy tắc; cần mã nguyên nhân.
- **UNKNOWN:** chưa có đủ nguồn/chốt tham chiếu để xác minh; không được coi tự động là PASS hoặc FAIL.
- **NOT_APPLICABLE / SKIPPED:** rule cụ thể không áp dụng cho population đó; phải có lý do, và **không âm thầm bỏ bản ghi khỏi kiểm kê toàn batch**.

Trong ví dụ chính, mỗi row có **một primary verdict** thuộc PASS/FAIL/UNKNOWN. Một record có thể có nhiều lý do lỗi trong sản phẩm thật; bài đặt **thứ tự ưu tiên** để hai cách cài đặt SQL và Java cho ra cùng primary reason. Ngoài primary reason, nên giữ **all_rule_results** để không che lỗi thứ hai.

### 1.3. Hãy xác định grain trước khi chọn mẫu

**Grain của input:** một delivery row với khóa **row_no**, ví dụ R01.

**Grain của business order:** một order có **order_id**; trong batch này manifest yêu cầu **18 order_id riêng biệt**.

**Grain của output kiểm thử:** một verdict trên **row_no**, kèm order_id để điều tra.

**Grain của nguồn chuẩn:** một hàng trên order_id trong **ledger snapshot** và một hàng trên customer_id trong **customer reference snapshot**.

Nếu so COUNT(*) của 18 delivery rows với expected 18 orders mà không kiểm DISTINCT order_id, một duplicate có thể bù chính xác cho order bị thiếu. Nếu tổng hợp mức khách hàng mà chưa chốt uniqueness của order, có thể nhân số tiền.

### 1.4. Tiêu chí của một bộ test đáng tin

Một fixture chất lượng cần:

- **Cố định:** cùng input, reference snapshots, cutoff và rule_version → cùng expected.
- **Tối thiểu có chủ đích:** mỗi negative case nêu rõ **quy tắc chủ yếu** bị phá.
- **Đủ phạm vi:** happy path, biên, lỗi định dạng, thiếu dữ liệu, lỗi tham chiếu, trùng, thời gian.
- **Có độc lập:** expected amounts, expected IDs và source maturity không lấy từ output đang kiểm.
- **Dễ giải thích:** mỗi row có mã tình huống, primary verdict và lý do.
- **Có thể replay:** giữ source ID, snapshot, timestamps, phiên bản, không dùng đồng hồ hiện tại ngẫu nhiên.
- **Có khẳng định cấp batch:** expected rows, expected ID set, P/F/UNKNOWN, amounts và publication decision.
- **Có kiểm thử ngược:** nếu sửa sai một rule, test phải FAIL để chứng minh oracle thật sự bắt lỗi.

## 2. Thiết kế test contract trước khi sinh dữ liệu

### 2.1. Hợp đồng minh họa: PAID orders

Giả sử dữ liệu phục vụ một báo cáo đơn hàng đã thanh toán ở USD; batch **DQ-FIXTURE-001** được đánh giá tại thời điểm cố định:

~~~text
evaluation_as_of  = 2026-11-20T12:00:00Z
batch_id          = DQ-FIXTURE-001
source_snapshot   = orders-fixture-v1
ledger_snapshot   = verified-ledger-v1
customer_snapshot = customer-registry-v1
rule_version      = paid-order-quality-v1
expected_rows     = 18
expected_unique_order_ids = 18
expected_ids      = O101 ... O118 (tập ID độc lập)
~~~

Bộ quy tắc:

| Rule | Kết luận | Điều kiện |
|---|---|---|
| **R-IDENTITY** | FAIL_DUPLICATE_ORDER_ID | Một order_id xuất hiện lần thứ hai trong batch, theo thứ tự row_no đã cố định |
| **R-COMPLETENESS** | FAIL_MISSING_CUSTOMER / FAIL_MISSING_AMOUNT | customer_id hoặc amount_text null/empty |
| **R-FORMAT** | FAIL_AMOUNT_FORMAT | amount_text không phải số thập phân không âm với tối đa hai chữ số sau dấu chấm |
| **R-DOMAIN** | FAIL_AMOUNT_RANGE | 0 < amount ≤ 1000 USD |
| **R-LEDGER-MATURITY** | UNKNOWN_LEDGER_NOT_FINAL | Ledger của order chưa chốt |
| **R-CUSTOMER-MATURITY** | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL | Customer lookup chưa chốt |
| **R-REFERENTIAL** | FAIL_CUSTOMER_NOT_FOUND | Customer không tồn tại, reference đã FINAL |
| **R-CONSISTENCY** | FAIL_CUSTOMER_MISMATCH | customer_id khác nguồn ledger đã xác minh |
| **R-ACCURACY** | FAIL_AMOUNT_MISMATCH | amount sau parse khác expected amount từ ledger độc lập |
| **R-TIMELINESS** | FAIL_EVENT_LATENCY | received_at − event_at không thuộc khoảng 0–300 giây |
| **R-ALL** | PASS_VALID_ORDER | Các điều kiện bắt buộc khác đều đạt |

Quy tắc bổ sung:

- Mọi order ở fixture có trạng thái nghiệp vụ **PAID**, đồng tiền **USD**; kiểm trạng thái/currency là một **rule bắt buộc ở production**, nhưng bộ 18 row tập trung vào các rule trong bảng.
- Định dạng amount được nhận là **số dương theo biểu diễn thập phân**, ví dụ 19.90, 1000.00, 0.01. Chuỗi 12.345 sai format dù có thể parse bằng một số parser.
- Số 0.00 **đúng format nhưng sai miền nghiệp vụ**; không được báo FAIL_AMOUNT_FORMAT.
- Ngưỡng **300 giây được chấp nhận**; 301 giây là FAIL_EVENT_LATENCY. Nếu received_at < event_at và chưa có chính sách clock skew, cũng FAIL theo contract.
- **UNKNOWN** chỉ do tham chiếu chưa FINAL, không phải cách “hoãn” một lỗi định dạng đã chắc chắn.
- Khi có lỗi dữ liệu rõ ràng và dependency chưa FINAL cùng lúc, bài ưu tiên các lỗi **identity/completeness/format/domain** trước UNKNOWN; cần giữ đủ all_rule_results để giải thích đầy đủ.

### 2.2. Phân biệt valid/invalid/unknown với assertion pass/fail

Hai lớp trạng thái khác nhau:

**Trạng thái của dữ liệu mẫu:** R13 có expected **FAIL_AMOUNT_MISMATCH**.

**Trạng thái của kiểm thử phần mềm:** nếu hệ thống thật trả FAIL_AMOUNT_MISMATCH cho R13, assertion **PASS**.

Nếu hệ thống trả PASS cho R13, assertion **FAIL** dù dữ liệu mẫu có thể được nạp trơn tru.

Không nên gọi “có 8 bản ghi FAIL” là “có 8 unit tests thất bại”. Bản ghi lỗi được dự đoán chính là **negative test cases**.

### 2.3. Data contract phải nêu rõ phụ thuộc

**Ledger** là nguồn thẩm quyền cho expected amount và expected customer_id của một order. **Customer registry** xác nhận khóa khách hàng tồn tại và đã chốt hay chưa.

- Nếu ledger của O117 chưa FINAL, bản ghi R17 là **UNKNOWN_LEDGER_NOT_FINAL**, dù amount hiện tại trông hợp lệ.
- Nếu customer registry của C07 chưa FINAL, R18 là **UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL**, dù không có customer hiện hành trong snapshot.
- Nếu registry đã FINAL và xác nhận C99 không tồn tại, R15 là **FAIL_CUSTOMER_NOT_FOUND**.
- Nếu ledger đã FINAL và chứng minh amount O113 phải là 70.00 nhưng input là 75.00, R13 là **FAIL_AMOUNT_MISMATCH**.

**Độ chính xác cần nguồn chứng cứ.** Không thể tự suy một amount là đúng chỉ vì đúng định dạng, hoặc vì tất cả các row của batch nhất quán với nhau.

## 3. Phương pháp thiết kế fixture có chủ đích

### 3.1. Ma trận trường hợp trước khi viết SQL

| Nhóm test | Case cần có | Kiểu dự kiến |
|---|---|---|
| Happy path | Đơn hợp lệ ở giá trị thông thường | PASS |
| Lower boundary | Amount nhỏ nhất được chấp nhận, 0.01 | PASS |
| Upper boundary | Amount đúng 1000.00; latency đúng 300 s | PASS |
| Missing field | customer_id NULL | FAIL |
| Missing measure | amount_text NULL | FAIL |
| Invalid syntax | 12.345 (ba chữ số thập phân) | FAIL |
| Invalid domain | amount=0.00 | FAIL |
| Accuracy against oracle | 75.00 khác ledger 70.00 | FAIL |
| Duplicate key | Delivery lặp O101 | FAIL trên row xuất hiện sau |
| Reference violation | C99 được xác minh không tồn tại | FAIL |
| Timeliness | Latency 1200 s >300 s | FAIL |
| Reference not final | Ledger O117 chưa chốt | UNKNOWN |
| Reference not final | Customer C07 chưa chốt | UNKNOWN |
| Population reconciliation | Input có 18 row nhưng thiếu O114 | FAIL batch |

Bộ chính thức có **8 PASS, 8 FAIL, 2 UNKNOWN** ở row grain; cùng lúc **source ID set thiếu O114** ở batch grain.

### 3.2. Chỉ thay một nguyên nhân chính ở mỗi case

Nếu muốn kiểm FAIL_AMOUNT_FORMAT, nên giữ các thuộc tính khác hợp lệ hoặc xác minh được. Nếu cùng một row có amount sai format, customer thiếu, timestamp lỗi và ledger chưa FINAL, **không dễ biết hệ thống đang trả đúng reason hay chỉ dừng ở lỗi đầu tiên**.

Bộ ví dụ tránh việc thay quá nhiều thuộc tính cùng lúc ở các case chính. Sau khi đã có test baseline, nên bổ sung **multi-fault cases** để kiểm **thứ tự ưu tiên** và danh sách all_rule_results.

### 3.3. Freeze time: không phụ thuộc NOW()

Timestamp của fixture dùng UTC và **evaluation_as_of=2026-11-20T12:00:00Z**. Việc tính SLA phải dựa trên cặp **event_at và received_at** đã cố định, không lấy ngày hiện tại.

Sai:

~~~sql
-- Không phù hợp với fixture hồi quy:
-- WHERE now() - event_at > interval '5 minutes';
~~~

Nếu chạy lại sau một tuần, phép kiểm như vậy có thể đổi verdict chỉ vì thời gian trôi qua. Nếu rule thật cần time-as-of, truyền thời điểm đánh giá dưới dạng **tham số đóng băng** và lưu cùng kết quả.

### 3.4. Đặt tên và xác định chủ sở hữu oracle

Một test case nên có:

~~~text
case_id=R13
batch_id=DQ-FIXTURE-001
rule_version=paid-order-quality-v1
source_snapshot=orders-fixture-v1
ledger_snapshot=verified-ledger-v1
expected_primary_verdict=FAIL
expected_reason=FAIL_AMOUNT_MISMATCH
expected_evidence=amount_text=75.00 vs ledger=70.00
owner=order-ledger-data-owner (vai trò giả định)
~~~

**Expected** phải được một người/đầu mối nghiệp vụ xác nhận khi có tranh luận, không chỉ được copy từ SELECT của pipeline đang triển khai.

## 4. Bộ dữ liệu mẫu 18 deliveries và tập chuẩn độc lập

### 4.1. Những row hợp lệ và giá trị biên

| Row | order_id | customer_id | amount_text | Latency (s) | Expected |
|---|---|---|---:|---:|---|
| **R01** | O101 | C01 | 100.00 | 40 | PASS_VALID_ORDER |
| **R02** | O102 | C02 | **0.01** | 240 | PASS_VALID_ORDER |
| **R03** | O103 | C03 | **1000.00** | **300** | PASS_VALID_ORDER |
| **R04** | O104 | C04 | 19.90 | 90 | PASS_VALID_ORDER |
| **R05** | O105 | C05 | 200.00 | 180 | PASS_VALID_ORDER |
| **R06** | O106 | C06 | 50.00 | 180 | PASS_VALID_ORDER |
| **R07** | O107 | C01 | 15.00 | 110 | PASS_VALID_ORDER |
| **R08** | O108 | C02 | 99.99 | 240 | PASS_VALID_ORDER |

Các khách hàng C01..C06 ở snapshot tham chiếu đều tồn tại, đã FINAL. Ledger cho tám order trên có amount/customer đúng như input, đã FINAL.

**Tổng amount của tám PASS:**

\[
100.00+0.01+1000.00+19.90+200.00+50.00+15.00+99.99
=\mathbf{1484.90\ USD}
\]

Đây là **PASS candidate total**, không phải doanh thu đã được phép publish khi cả batch còn lỗi.

### 4.2. Những row đã xác minh sai

| Row | order_id | customer_id | amount_text | Vi phạm chính | Expected |
|---|---|---|---|---|---|
| **R09** | O109 | **NULL** | 12.00 | Thiếu customer | FAIL_MISSING_CUSTOMER |
| **R10** | O110 | C03 | **NULL** | Thiếu measure | FAIL_MISSING_AMOUNT |
| **R11** | O111 | C01 | **12.345** | Sai precision biểu diễn | FAIL_AMOUNT_FORMAT |
| **R12** | O112 | C04 | **0.00** | Amount không dương | FAIL_AMOUNT_RANGE |
| **R13** | O113 | C02 | **75.00** | Ledger xác nhận 70.00 | FAIL_AMOUNT_MISMATCH |
| **R14** | **O101** | C01 | 100.00 | Delivery lặp O101 của R01 | FAIL_DUPLICATE_ORDER_ID |
| **R15** | O115 | **C99** | 22.00 | Registry FINAL: C99 không tồn tại | FAIL_CUSTOMER_NOT_FOUND |
| **R16** | O116 | C05 | 18.00 | Latency **1200 giây** | FAIL_EVENT_LATENCY |

**R14** cố ý dùng lại **O101**, không phải O114. Cùng order_id và business payload với R01, nhưng delivery có row_no/received_at khác. Hợp đồng của bài yêu cầu **một row cho mỗi order** trong batch; theo chiến lược được duyệt **first-appearance-wins**, R01 giữ PASS, R14 được lưu làm bằng chứng duplicate và không vào clean candidates.

**Không dùng ROW_NUMBER tự sinh không ổn định.** row_no=1..18 là thứ tự intake đã được xác nhận. Nếu pipeline thật không có nguồn sequence đáng tin, không được tự tùy chọn “bản thắng” bằng ordering không xác định.

### 4.3. Hai trường hợp chưa đủ bằng chứng

| Row | order_id | customer_id | amount_text | Tình trạng tham chiếu | Expected |
|---|---|---|---:|---|---|
| **R17** | O117 | C06 | 44.00 | Ledger O117 **chưa FINAL** | UNKNOWN_LEDGER_NOT_FINAL |
| **R18** | O118 | **C07** | 33.00 | Customer registry của C07 **chưa FINAL** | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL |

Không được coi R17 là FAIL_AMOUNT_MISMATCH chỉ vì chưa có expected amount đã chốt. Không được coi C07 là customer không tồn tại khi reference còn đang đồng bộ.

### 4.4. Tập ID nguồn kỳ vọng có thể phát hiện lỗi mà COUNT(*) che giấu

**Manifest độc lập** yêu cầu các ID:

~~~text
O101 O102 O103 O104 O105 O106 O107 O108 O109
O110 O111 O112 O113 O114 O115 O116 O117 O118
~~~

**Quan sát từ raw input:**

~~~text
18 rows
17 distinct order_id
O101 xuất hiện hai lần: R01, R14
O114 không có row
Không có unexpected order_id ngoài manifest
~~~

Vì vậy:

\[
\mathrm{ObservedRows}=18=\mathrm{ExpectedRows}
\]

nhưng:

\[
\mathrm{DistinctObservedIDs}=17\ne18
\]

Điểm kiểm **row-count-only** sẽ báo PASS giả. **Manifest ID-set gate** đúng phải là **FAIL_SOURCE_ID_SET**; bản ghi R14 còn bị phân loại FAIL_DUPLICATE_ORDER_ID ở row grain.

### 4.5. Kết quả tổng hợp chính xác được khóa trước khi chạy code

| Chỉ số | Expected |
|---|---:|
| Raw input rows | **18** |
| Distinct observed order IDs | **17** |
| Expected distinct order IDs | **18** |
| Missing expected IDs | **1 (O114)** |
| Unexpected IDs | **0** |
| Duplicate-row count | **1 (R14)** |
| Row PASS | **8** |
| Row FAIL | **8** |
| Row UNKNOWN | **2** |
| PASS candidate amount | **1484.90 USD** |
| Strict PASS rate | **8/18 ≈ 44.44%** |
| Confirmed FAIL rate | **8/18 ≈ 44.44%** |
| UNKNOWN rate | **2/18 ≈ 11.11%** |
| Held (FAIL+UNKNOWN) rate | **10/18 ≈ 55.56%** |
| Verified-only PASS rate | **8/(8+8) = 50.00%** |
| Batch verdict | **FAIL_SOURCE_ID_SET** |
| Publication | **BLOCKED** |

Chú ý số **1484.90 USD** là tổng riêng tám row PASS; **không phải expected source gross revenue** của 18 order. Khi ledger có O117 chưa FINAL, không được bịa một tổng nguồn đầy đủ đã đối soát.

### 4.6. Tập chuẩn thực sự độc lập

Các nguồn tham chiếu test oracle cần đóng băng:

- **Manifest expected orders:** chính xác O101–O118, 18 IDs.
- **Ledger expected amount và customer:** một row/order; O113 xác nhận **70.00**, O117 **not final**.
- **Customer registry:** C01–C06 **exists=true/final=true**; C99 **exists=false/final=true**; C07 **exists=false/final=false** (chưa biết cuối cùng có hay không).
- **Contract:** amount 0 < x ≤ 1000 USD; latency 0–300 s; first-appearance-wins.
- **As-of:** cố định UTC, không phụ thuộc đồng hồ máy chạy test.

Trong bài, các bảng tham chiếu là **fixture riêng được tạo từ kỳ vọng đã khai báo**. Không được tạo chúng bằng cách GROUP BY / MIN / MAX các giá trị của bảng input cần kiểm.

## 5. Test oracle và độ tin cậy của kỳ vọng

### 5.1. Bảng expected row-level

Một test oracle dễ dùng nhất gồm **row_no, expected_primary_verdict và expected_reason_code**:

| Row | Expected verdict | Expected reason code |
|---|---|---|
| R01–R08 | PASS | PASS_VALID_ORDER |
| R09 | FAIL | FAIL_MISSING_CUSTOMER |
| R10 | FAIL | FAIL_MISSING_AMOUNT |
| R11 | FAIL | FAIL_AMOUNT_FORMAT |
| R12 | FAIL | FAIL_AMOUNT_RANGE |
| R13 | FAIL | FAIL_AMOUNT_MISMATCH |
| R14 | FAIL | FAIL_DUPLICATE_ORDER_ID |
| R15 | FAIL | FAIL_CUSTOMER_NOT_FOUND |
| R16 | FAIL | FAIL_EVENT_LATENCY |
| R17 | UNKNOWN | UNKNOWN_LEDGER_NOT_FINAL |
| R18 | UNKNOWN | UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL |

Đây là **11 nhóm reason** nhưng 18 row IDs, gồm 8 PASS cùng reason. Nếu kiểm “PASS count=8” mà không kiểm **đúng các row_id đạt**, một row false positive và một row false negative có thể bù nhau.

### 5.2. Tách expected verdict và expected side effect

Một row PASS có thể vào **clean candidate**. Một row FAIL phải được **quarantine** với reason và vẫn được tính trong denominator của batch. Một row UNKNOWN đi vào **pending review/retry**, không tự gán amount hay customer để làm đẹp thống kê.

Kiểm thử cần xác nhận:

~~~text
PASS    -> candidate row giữ nguyên dữ liệu cần thiết
FAIL    -> không publish, có quarantine reason/owner
UNKNOWN -> không publish, có pending dependency + cutoff/SLA
~~~

Ngoài số lượng và primary reason, có thể assert **không có side effect** cho FAIL/UNKNOWN, **không mất raw evidence**, và event ID/version dùng để replay vẫn ổn định.

### 5.3. Lỗi nghiệp vụ không chứng minh được bằng định dạng

Một input R13 amount_text="75.00" hoàn toàn hợp lệ về syntax và range. Nó chỉ bị kết luận **FAIL_AMOUNT_MISMATCH** vì có **ledger độc lập** xác nhận 70.00.

Nếu không có nguồn thẩm quyền và ledger chưa FINAL, hệ thống phải có cách báo **UNKNOWN_REFERENCE** thay vì tự lấy amount thực nhận làm “accuracy truth”.

### 5.4. Golden dataset cần người duyệt và version

Mỗi lần thay policy (ví dụ tăng ngưỡng latency từ 300 thành 600 s), kết quả expected có thể đổi. Khi đó phải:

1. Xác nhận đây là **thay đổi hợp đồng**, không âm thầm sửa oracle để làm test xanh.
2. Tạo **rule_version mới**, mô tả row nào đổi verdict.
3. Đánh giá tác động tới production/consumer và dữ liệu lịch sử.
4. Chạy regression trên **cả phiên bản cũ và mới** nếu cần so sánh.
5. Gắn approval/owner, snapshot và changelog với golden dataset.

Nếu đổi input hoặc expected không có version, kết quả test của hai lần chạy không còn so sánh được.


## 6. PostgreSQL: dựng fixture có thể lặp lại

Các truy vấn từ mục 6.1 trở đi dùng **PostgreSQL 15+**, các bảng/view **TEMP** trong cùng một kết nối. SQL không đụng tới bảng production. Dữ liệu và expected được khai báo **tách biệt**; thực tế fixture phải được phê duyệt và version hóa.

### 6.1. Dựng raw input đúng grain delivery

~~~sql
CREATE TEMP TABLE dq_raw_orders (
    row_no integer PRIMARY KEY,
    batch_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    amount_text text,
    business_status text NOT NULL,
    currency_code text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL
);

INSERT INTO dq_raw_orders
(row_no, batch_id, order_id, customer_id, amount_text,
 business_status, currency_code, event_at, received_at)
VALUES
(1,'DQ-FIXTURE-001','O101','C01','100.00','PAID','USD',
 '2026-11-20 11:57:00+00','2026-11-20 11:57:40+00'),
(2,'DQ-FIXTURE-001','O102','C02','0.01','PAID','USD',
 '2026-11-20 11:54:00+00','2026-11-20 11:58:00+00'),
(3,'DQ-FIXTURE-001','O103','C03','1000.00','PAID','USD',
 '2026-11-20 11:50:00+00','2026-11-20 11:55:00+00'),
(4,'DQ-FIXTURE-001','O104','C04','19.90','PAID','USD',
 '2026-11-20 11:54:30+00','2026-11-20 11:56:00+00'),
(5,'DQ-FIXTURE-001','O105','C05','200.00','PAID','USD',
 '2026-11-20 11:55:00+00','2026-11-20 11:58:00+00'),
(6,'DQ-FIXTURE-001','O106','C06','50.00','PAID','USD',
 '2026-11-20 11:56:00+00','2026-11-20 11:59:00+00'),
(7,'DQ-FIXTURE-001','O107','C01','15.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:50+00'),
(8,'DQ-FIXTURE-001','O108','C02','99.99','PAID','USD',
 '2026-11-20 11:52:00+00','2026-11-20 11:56:00+00'),
(9,'DQ-FIXTURE-001','O109',NULL,'12.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(10,'DQ-FIXTURE-001','O110','C03',NULL,'PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(11,'DQ-FIXTURE-001','O111','C01','12.345','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(12,'DQ-FIXTURE-001','O112','C04','0.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(13,'DQ-FIXTURE-001','O113','C02','75.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(14,'DQ-FIXTURE-001','O101','C01','100.00','PAID','USD',
 '2026-11-20 11:57:00+00','2026-11-20 11:59:01+00'),
(15,'DQ-FIXTURE-001','O115','C99','22.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(16,'DQ-FIXTURE-001','O116','C05','18.00','PAID','USD',
 '2026-11-20 10:59:00+00','2026-11-20 11:19:00+00'),
(17,'DQ-FIXTURE-001','O117','C06','44.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00'),
(18,'DQ-FIXTURE-001','O118','C07','33.00','PAID','USD',
 '2026-11-20 11:58:00+00','2026-11-20 11:59:00+00');
~~~

**Điểm có chủ ý:** bảng chỉ có PRIMARY KEY(row_no), **không có UNIQUE(order_id)**, để R14 có thể đi vào raw và phép kiểm DQ phát hiện lặp. Ở clean/published table, ràng buộc uniqueness vẫn là cần thiết; raw staging không được âm thầm nuốt các bản ghi bị lỗi.

### 6.2. Tạo manifest và tập expected order IDs độc lập

~~~sql
CREATE TEMP TABLE dq_fixture_manifest (
    batch_id text PRIMARY KEY,
    expected_rows integer NOT NULL,
    expected_unique_order_ids integer NOT NULL,
    source_final boolean NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_fixture_manifest VALUES
('DQ-FIXTURE-001',18,18,true,
 '2026-11-20 12:00:00+00');

CREATE TEMP TABLE dq_expected_order_ids (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    PRIMARY KEY (batch_id, order_id)
);

INSERT INTO dq_expected_order_ids VALUES
('DQ-FIXTURE-001','O101'),
('DQ-FIXTURE-001','O102'),
('DQ-FIXTURE-001','O103'),
('DQ-FIXTURE-001','O104'),
('DQ-FIXTURE-001','O105'),
('DQ-FIXTURE-001','O106'),
('DQ-FIXTURE-001','O107'),
('DQ-FIXTURE-001','O108'),
('DQ-FIXTURE-001','O109'),
('DQ-FIXTURE-001','O110'),
('DQ-FIXTURE-001','O111'),
('DQ-FIXTURE-001','O112'),
('DQ-FIXTURE-001','O113'),
('DQ-FIXTURE-001','O114'),
('DQ-FIXTURE-001','O115'),
('DQ-FIXTURE-001','O116'),
('DQ-FIXTURE-001','O117'),
('DQ-FIXTURE-001','O118');
~~~

**Không sinh expected IDs bằng SELECT DISTINCT từ dq_raw_orders.** Nếu làm vậy, O114 biến mất khỏi cả expected set và chỉ số coverage có thể báo đạt giả.

### 6.3. Tạo ledger và customer registry nguồn chuẩn

~~~sql
CREATE TEMP TABLE dq_ledger_reference (
    order_id text PRIMARY KEY,
    expected_customer_id text NOT NULL,
    expected_amount numeric(12,2),
    ledger_final boolean NOT NULL
);

INSERT INTO dq_ledger_reference VALUES
('O101','C01',100.00,true),
('O102','C02',  0.01,true),
('O103','C03',1000.00,true),
('O104','C04', 19.90,true),
('O105','C05',200.00,true),
('O106','C06', 50.00,true),
('O107','C01', 15.00,true),
('O108','C02', 99.99,true),
('O109','C03', 12.00,true),
('O110','C03', 25.00,true),
('O111','C01', 12.34,true),
('O112','C04', 30.00,true),
('O113','C02', 70.00,true),
('O114','C04',  5.00,true),
('O115','C99', 22.00,true),
('O116','C05', 18.00,true),
('O117','C06', NULL,false),
('O118','C07', 33.00,true);

CREATE TEMP TABLE dq_customer_reference (
    customer_id text PRIMARY KEY,
    exists_in_registry boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_customer_reference VALUES
('C01',true,true),
('C02',true,true),
('C03',true,true),
('C04',true,true),
('C05',true,true),
('C06',true,true),
('C99',false,true),
('C07',false,false);
~~~

**Đây là hai nguồn oracle, không phải output từ raw.** C99 có bằng chứng **không tồn tại sau khi chốt**, nên R15 là FAIL. C07 **chưa chốt**, nên không được coi R18 là FAIL_CUSTOMER_NOT_FOUND. O117 chưa có expected amount cuối cùng; mặc dù trong raw là 44.00, hệ thống **không thể chứng minh accuracy**.

### 6.4. Profiling nguồn trước khi chấm rule

~~~sql
SELECT
    batch_id,
    count(*) AS raw_rows,
    count(DISTINCT order_id) AS distinct_order_ids,
    count(*) FILTER (
        WHERE customer_id IS NULL
    ) AS missing_customer_rows,
    count(*) FILTER (
        WHERE amount_text IS NULL
    ) AS missing_amount_rows,
    count(*) FILTER (
        WHERE amount_text IS NOT NULL
          AND amount_text !~
              '^[0-9]{1,8}(\.[0-9]{1,2})?$'
    ) AS amount_format_errors
FROM dq_raw_orders
GROUP BY batch_id;
~~~

Kỳ vọng:

~~~text
raw_rows              = 18
distinct_order_ids    = 17
missing_customer_rows = 1
missing_amount_rows   = 1
amount_format_errors  = 1
~~~

Regex fixture chấp nhận tối đa **8 chữ số phần nguyên và tối đa 2 chữ số thập phân**, nhằm tránh overflow khi cast numeric; miền nghiệp vụ vẫn giới hạn amount ≤ 1000. Một giá trị có syntax hợp lệ nhưng vượt 1000 được phân loại **FAIL_AMOUNT_RANGE**, không phải FAIL_AMOUNT_FORMAT.

**Không dùng** một phép cast amount_text::numeric trên toàn bảng trước khi kiểm regex: R11 có ba chữ số thập phân và một test mutation có thể đưa chuỗi hoàn toàn không phải số, khiến truy vấn lỗi thay vì tạo row verdict.

### 6.5. Phát hiện row bị lặp và missing expected ID

~~~sql
SELECT
    batch_id,
    order_id,
    count(*) AS occurrences,
    array_agg(row_no ORDER BY row_no) AS source_rows
FROM dq_raw_orders
GROUP BY batch_id, order_id
HAVING count(*) > 1
ORDER BY order_id;
~~~

Kỳ vọng **O101 xuất hiện hai lần: row_no 1 và 14**.

~~~sql
SELECT e.order_id AS missing_expected_order_id
FROM dq_expected_order_ids AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_raw_orders AS r
    WHERE r.batch_id = e.batch_id
      AND r.order_id = e.order_id
)
ORDER BY e.order_id;
~~~

Kỳ vọng đúng **một row: O114**.

~~~sql
SELECT DISTINCT
    r.order_id AS unexpected_observed_order_id
FROM dq_raw_orders AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_expected_order_ids AS e
    WHERE e.batch_id = r.batch_id
      AND e.order_id = r.order_id
)
ORDER BY r.order_id;
~~~

Kỳ vọng **0 rows**. Cả ba phép kiểm là cần thiết: count, set membership và multiplicity trả lời những câu hỏi khác nhau.

### 6.6. Tách parse an toàn khỏi đối soát accuracy

~~~sql
CREATE TEMP VIEW dq_parsed_orders AS
SELECT
    r.*,
    row_number() OVER (
        PARTITION BY r.batch_id, r.order_id
        ORDER BY r.row_no
    ) AS occurrence_no,
    CASE
        WHEN r.amount_text ~
            '^[0-9]{1,8}(\.[0-9]{1,2})?$'
        THEN r.amount_text::numeric(12,2)
        ELSE NULL
    END AS parsed_amount,
    extract(
        epoch FROM (r.received_at - r.event_at)
    ) AS latency_seconds
FROM dq_raw_orders AS r;
~~~

Kiểm hai biên:

~~~sql
SELECT
    row_no,
    order_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    occurrence_no
FROM dq_parsed_orders
WHERE row_no IN (2,3,11,12,14,16)
ORDER BY row_no;
~~~

Kỳ vọng:

~~~text
R02 amount=0.01, latency=240, occurrence=1
R03 amount=1000.00, latency=300, occurrence=1
R11 amount=12.345 -> parsed_amount=NULL
R12 amount=0.00  -> parsed_amount=0.00
R14 O101 occurrence_no=2
R16 latency=1200
~~~

**Độ chính xác và tính hợp lệ là hai tầng:** R11 không qua syntax nên không được lấy kết quả cast tùy tiện để so ledger. R13 qua syntax+range nhưng **sai accuracy so với ledger**.


### 6.7. View đánh giá từng row, có thứ tự ưu tiên nguyên nhân

~~~sql
CREATE TEMP VIEW dq_order_audit AS
WITH enriched AS (
    SELECT
        p.*,
        l.expected_customer_id,
        l.expected_amount,
        l.ledger_final,
        l.order_id AS ledger_order_id,
        c.customer_id AS checked_customer_id,
        c.exists_in_registry,
        c.reference_final
    FROM dq_parsed_orders AS p
    LEFT JOIN dq_ledger_reference AS l
      ON l.order_id = p.order_id
    LEFT JOIN dq_customer_reference AS c
      ON c.customer_id = p.customer_id
),
classified AS (
    SELECT
        *,
        CASE
            WHEN occurrence_no > 1
                THEN 'FAIL_DUPLICATE_ORDER_ID'
            WHEN customer_id IS NULL
              OR btrim(customer_id) = ''
                THEN 'FAIL_MISSING_CUSTOMER'
            WHEN amount_text IS NULL
              OR btrim(amount_text) = ''
                THEN 'FAIL_MISSING_AMOUNT'
            WHEN amount_text !~
                '^[0-9]{1,8}(\.[0-9]{1,2})?$'
                THEN 'FAIL_AMOUNT_FORMAT'
            WHEN parsed_amount <= 0
              OR parsed_amount > 1000
                THEN 'FAIL_AMOUNT_RANGE'
            WHEN business_status <> 'PAID'
                THEN 'FAIL_BUSINESS_STATUS'
            WHEN currency_code <> 'USD'
                THEN 'FAIL_CURRENCY'
            WHEN ledger_order_id IS NULL
                THEN 'FAIL_LEDGER_REFERENCE_MISSING'
            WHEN ledger_final IS NOT TRUE
                THEN 'UNKNOWN_LEDGER_NOT_FINAL'
            WHEN checked_customer_id IS NULL
              OR reference_final IS NOT TRUE
                THEN 'UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL'
            WHEN exists_in_registry IS NOT TRUE
                THEN 'FAIL_CUSTOMER_NOT_FOUND'
            WHEN customer_id IS DISTINCT FROM
                 expected_customer_id
                THEN 'FAIL_CUSTOMER_MISMATCH'
            WHEN parsed_amount IS DISTINCT FROM
                 expected_amount
                THEN 'FAIL_AMOUNT_MISMATCH'
            WHEN latency_seconds NOT BETWEEN 0 AND 300
                THEN 'FAIL_EVENT_LATENCY'
            ELSE 'PASS_VALID_ORDER'
        END AS reason_code
    FROM enriched
)
SELECT
    row_no,
    'R' || lpad(row_no::text, 2, '0') AS case_id,
    batch_id,
    order_id,
    customer_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    occurrence_no,
    expected_customer_id,
    expected_amount,
    ledger_final,
    reference_final,
    reason_code,
    CASE
        WHEN reason_code LIKE 'PASS_%' THEN 'PASS'
        WHEN reason_code LIKE 'FAIL_%' THEN 'FAIL'
        ELSE 'UNKNOWN'
    END AS row_verdict
FROM classified;
~~~

**Đây là primary verdict được cố định bởi contract.** Nếu row vừa trùng ID, vừa thiếu amount, kết quả chính là FAIL_DUPLICATE_ORDER_ID vì rule uniqueness được kiểm trước. Production nên ghi **thêm tất cả rule violations**, không chỉ dòng đầu tiên của CASE.

Lưu ý semantics của reference: C99 đã được chốt **không tồn tại** nên FAIL; C07 chưa chốt nên UNKNOWN. Không thể suy “không có customer row hiện tại” là FAIL một cách tự động khi phụ thuộc chưa FINAL.

### 6.8. Kiểm từng verdict và mẫu số

~~~sql
SELECT
    case_id,
    order_id,
    amount_text,
    parsed_amount,
    latency_seconds,
    row_verdict,
    reason_code
FROM dq_order_audit
ORDER BY row_no;
~~~

Kỳ vọng:

~~~text
R01..R08: PASS / PASS_VALID_ORDER
R09: FAIL / FAIL_MISSING_CUSTOMER
R10: FAIL / FAIL_MISSING_AMOUNT
R11: FAIL / FAIL_AMOUNT_FORMAT
R12: FAIL / FAIL_AMOUNT_RANGE
R13: FAIL / FAIL_AMOUNT_MISMATCH
R14: FAIL / FAIL_DUPLICATE_ORDER_ID
R15: FAIL / FAIL_CUSTOMER_NOT_FOUND
R16: FAIL / FAIL_EVENT_LATENCY
R17: UNKNOWN / UNKNOWN_LEDGER_NOT_FINAL
R18: UNKNOWN / UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL
~~~

~~~sql
SELECT
    batch_id,
    count(*) AS observed_rows,
    count(*) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_rows,
    count(*) FILTER (
        WHERE row_verdict = 'FAIL'
    ) AS fail_rows,
    count(*) FILTER (
        WHERE row_verdict = 'UNKNOWN'
    ) AS unknown_rows,
    sum(parsed_amount) FILTER (
        WHERE row_verdict = 'PASS'
    ) AS pass_candidate_amount,
    round(
        100.0 * count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM dq_order_audit
GROUP BY batch_id;
~~~

Kỳ vọng:

~~~text
observed_rows         = 18
pass_rows             = 8
fail_rows             = 8
unknown_rows          = 2
pass_candidate_amount = 1484.90
strict_pass_pct       = 44.44
~~~

**Không loại những row FAIL/UNKNOWN khỏi denominator**, bởi chỉ làm như vậy sẽ tăng pass rate giả. Riêng phép đo verified-only pass có thể là **8/16=50%**, nhưng phải ghi rõ đó là metric khác, không thay strict pass.

### 6.9. Khai báo expected oracle riêng biệt, theo từng row

~~~sql
CREATE TEMP TABLE dq_expected_row_results (
    row_no integer PRIMARY KEY,
    expected_verdict text NOT NULL,
    expected_reason text NOT NULL
);

INSERT INTO dq_expected_row_results VALUES
( 1,'PASS','PASS_VALID_ORDER'),
( 2,'PASS','PASS_VALID_ORDER'),
( 3,'PASS','PASS_VALID_ORDER'),
( 4,'PASS','PASS_VALID_ORDER'),
( 5,'PASS','PASS_VALID_ORDER'),
( 6,'PASS','PASS_VALID_ORDER'),
( 7,'PASS','PASS_VALID_ORDER'),
( 8,'PASS','PASS_VALID_ORDER'),
( 9,'FAIL','FAIL_MISSING_CUSTOMER'),
(10,'FAIL','FAIL_MISSING_AMOUNT'),
(11,'FAIL','FAIL_AMOUNT_FORMAT'),
(12,'FAIL','FAIL_AMOUNT_RANGE'),
(13,'FAIL','FAIL_AMOUNT_MISMATCH'),
(14,'FAIL','FAIL_DUPLICATE_ORDER_ID'),
(15,'FAIL','FAIL_CUSTOMER_NOT_FOUND'),
(16,'FAIL','FAIL_EVENT_LATENCY'),
(17,'UNKNOWN','UNKNOWN_LEDGER_NOT_FINAL'),
(18,'UNKNOWN','UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL');
~~~

Bảng **dq_expected_row_results** được viết trực tiếp theo bảng case đã phê duyệt. **Không tạo bằng SELECT từ dq_order_audit**, vì như vậy oracle luôn bằng actual bất kể implementation sai.

### 6.10. So sánh expected và actual bằng FULL JOIN

~~~sql
CREATE TEMP VIEW dq_oracle_mismatches AS
SELECT
    coalesce(e.row_no, a.row_no) AS row_no,
    e.expected_verdict,
    a.row_verdict AS actual_verdict,
    e.expected_reason,
    a.reason_code AS actual_reason
FROM dq_expected_row_results AS e
FULL JOIN dq_order_audit AS a
  ON a.row_no = e.row_no
WHERE e.expected_verdict IS DISTINCT FROM a.row_verdict
   OR e.expected_reason IS DISTINCT FROM a.reason_code;
~~~

~~~sql
SELECT *
FROM dq_oracle_mismatches
ORDER BY row_no;
~~~

Kỳ vọng **0 dòng**. FULL JOIN có thể phát hiện **row thiếu ở một phía** và mismatch verdict, không chỉ các row trùng khóa sẵn có.

~~~sql
SELECT
    CASE
        WHEN count(*) = 0 THEN 'PASS_TEST_ORACLE'
        ELSE 'FAIL_TEST_ORACLE'
    END AS test_result,
    count(*) AS mismatch_rows
FROM dq_oracle_mismatches;
~~~

Kỳ vọng:

~~~text
test_result=PASS_TEST_ORACLE
mismatch_rows=0
~~~

Đây là **PASS của bài kiểm thử phần mềm**, dù dữ liệu có 8 row FAIL và 2 row UNKNOWN. Phân biệt hai khái niệm này là thiết yếu khi đưa metric vào CI.

### 6.11. Cổng kiểm soát batch dùng cả ID set và record verdict

~~~sql
CREATE TEMP VIEW dq_fixture_batch_gate AS
WITH raw_counts AS (
    SELECT
        batch_id,
        count(*) AS raw_rows,
        count(DISTINCT order_id) AS distinct_order_ids
    FROM dq_raw_orders
    GROUP BY batch_id
),
quality_counts AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE row_verdict = 'PASS'
        ) AS passed,
        count(*) FILTER (
            WHERE row_verdict = 'FAIL'
        ) AS failed,
        count(*) FILTER (
            WHERE row_verdict = 'UNKNOWN'
        ) AS unknown
    FROM dq_order_audit
    GROUP BY batch_id
),
id_set_deltas AS (
    SELECT
        m.batch_id,
        (
            SELECT count(*)
            FROM dq_expected_order_ids AS e
            WHERE e.batch_id = m.batch_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM dq_raw_orders AS r
                  WHERE r.batch_id = e.batch_id
                    AND r.order_id = e.order_id
              )
        ) AS missing_expected_ids,
        (
            SELECT count(DISTINCT r.order_id)
            FROM dq_raw_orders AS r
            WHERE r.batch_id = m.batch_id
              AND NOT EXISTS (
                  SELECT 1
                  FROM dq_expected_order_ids AS e
                  WHERE e.batch_id = r.batch_id
                    AND e.order_id = r.order_id
              )
        ) AS unexpected_observed_ids
    FROM dq_fixture_manifest AS m
)
SELECT
    m.batch_id,
    m.expected_rows,
    coalesce(r.raw_rows,0) AS observed_rows,
    m.expected_unique_order_ids,
    coalesce(r.distinct_order_ids,0) AS distinct_order_ids,
    d.missing_expected_ids,
    d.unexpected_observed_ids,
    coalesce(q.passed,0) AS passed,
    coalesce(q.failed,0) AS failed,
    coalesce(q.unknown,0) AS unknown,
    CASE
        WHEN m.source_final IS NOT TRUE
            THEN 'UNKNOWN_SOURCE_NOT_FINAL'
        WHEN coalesce(r.raw_rows,0) <> m.expected_rows
            THEN 'FAIL_SOURCE_ROW_COUNT'
        WHEN coalesce(r.distinct_order_ids,0)
                <> m.expected_unique_order_ids
          OR d.missing_expected_ids <> 0
          OR d.unexpected_observed_ids <> 0
            THEN 'FAIL_SOURCE_ID_SET'
        WHEN coalesce(q.failed,0) > 0
            THEN 'FAIL_RECORD_VALIDATION'
        WHEN coalesce(q.unknown,0) > 0
            THEN 'HOLD_UNKNOWN_DEPENDENCY'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_fixture_manifest AS m
LEFT JOIN raw_counts AS r
  ON r.batch_id = m.batch_id
LEFT JOIN quality_counts AS q
  ON q.batch_id = m.batch_id
JOIN id_set_deltas AS d
  ON d.batch_id = m.batch_id;
~~~

~~~sql
SELECT *
FROM dq_fixture_batch_gate;
~~~

Kỳ vọng:

~~~text
expected_rows=18
observed_rows=18
expected_unique_order_ids=18
distinct_order_ids=17
missing_expected_ids=1
unexpected_observed_ids=0
passed=8
failed=8
unknown=2
batch_verdict=FAIL_SOURCE_ID_SET
~~~

**Vì sao batch_verdict không là FAIL_RECORD_VALIDATION?** Theo thứ tự gate đã được công bố, **mất ID đầu nguồn** được kiểm trước lỗi cấp record. Nhóm vận hành **vẫn phải giải quyết 8 FAIL và 2 UNKNOWN**; lưu từng gate rule status riêng để primary verdict không che các nguyên nhân khác.

### 6.12. Kiểm tra amount của clean candidate mà không publish

~~~sql
SELECT
    count(*) AS clean_candidate_rows,
    sum(parsed_amount) AS clean_candidate_amount
FROM dq_order_audit
WHERE row_verdict = 'PASS';
~~~

Kỳ vọng **8 rows và 1484.90 USD**. Trong bài **không INSERT** những hàng này vào bảng published; bài kiểm thử chỉ tạo **diagnostic candidates**. Product yêu cầu **full validated batch**, nên batch còn FAIL/UNKNOWN hoặc source ID set thiếu sẽ **BLOCKED**.

### 6.13. Test oracle tổng hợp riêng với kiểm thử từng hàng

Một hồi quy nên kiểm cùng lúc:

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_oracle_mismatches) = 0
         AND (SELECT passed
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 8
         AND (SELECT failed
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 8
         AND (SELECT unknown
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 2
         AND (SELECT missing_expected_ids
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001') = 1
         AND (SELECT batch_verdict
              FROM dq_fixture_batch_gate
              WHERE batch_id = 'DQ-FIXTURE-001')
             = 'FAIL_SOURCE_ID_SET'
         AND (SELECT sum(parsed_amount)
              FROM dq_order_audit
              WHERE row_verdict = 'PASS') = 1484.90
        THEN 'PASS_FIXTURE_ASSERTIONS'
        ELSE 'FAIL_FIXTURE_ASSERTIONS'
    END AS fixture_test_result;
~~~

Kỳ vọng **PASS_FIXTURE_ASSERTIONS**.

**Nhận xét:** Phép kiểm trên là một tập assertion thuận tiện, không thay việc kiểm **expected set**, **reason codes** và kết quả sau khi cố ý gây đột biến để chứng minh test đủ nhạy.

### 6.14. Mutation test: cố ý làm thay input và đòi test báo lệch

Một bộ kiểm thử đáng tin phải **báo sai khi input bị sửa trái oracle**.

~~~sql
BEGIN;

-- Gây lỗi hồi quy cố ý: R03 latency 301s thay vì 300s.
UPDATE dq_raw_orders
SET received_at = event_at + interval '301 seconds'
WHERE row_no = 3;

-- Kiểm actual reason đã đổi.
SELECT
    case_id,
    row_verdict,
    reason_code
FROM dq_order_audit
WHERE row_no = 3;

-- Bảng mismatch PHẢI hiện R03.
SELECT *
FROM dq_oracle_mismatches
WHERE row_no = 3;

ROLLBACK;
~~~

Kỳ vọng **trong transaction trước ROLLBACK**:

~~~text
R03 actual = FAIL_EVENT_LATENCY
R03 expected = PASS_VALID_ORDER
dq_oracle_mismatches có 1 row R03
Sau ROLLBACK: R03 lại PASS; mismatch_count về 0
~~~

Bài test **thành công** khi oracle **phát hiện mutation**, không phải khi mọi mutation đều trả PASS. Đây là một cách đánh giá liệu bộ test có bắt được lỗi biên 300/301 giây hay không.

### 6.15. Một mutation test khác: sửa đúng amount làm expected oracle sai

~~~sql
BEGIN;

UPDATE dq_raw_orders
SET amount_text = '70.00'
WHERE row_no = 13;

SELECT
    case_id,
    reason_code
FROM dq_order_audit
WHERE row_no = 13;

SELECT *
FROM dq_oracle_mismatches
WHERE row_no = 13;

ROLLBACK;
~~~

Trong mutation, R13 đã được sửa để khớp ledger: **actual trở thành PASS_VALID_ORDER**, trong khi oracle gốc dự đoán FAIL_AMOUNT_MISMATCH. Expected mismatch **phải xuất hiện**, chứng minh test kiểm cả chính xác các negative-case outcomes. Sau rollback, mọi dữ liệu mẫu trở lại baseline.

### 6.16. Failure-path test cho manifest

~~~sql
BEGIN;

-- Giả lập một delivery bị mất sau intake.
DELETE FROM dq_raw_orders
WHERE row_no = 18;

SELECT
    expected_rows,
    observed_rows,
    batch_verdict
FROM dq_fixture_batch_gate;

ROLLBACK;
~~~

Kỳ vọng **observed_rows=17**, batch_verdict **FAIL_SOURCE_ROW_COUNT** (ưu tiên trước ID-set). Test này minh họa rằng **manifest cần độc lập**: nếu ta lấy expected_rows từ chính bảng raw sau DELETE, có thể không nhận ra mất dòng.

### 6.17. Giới hạn của ví dụ SQL

- Bảng raw đã có **row_no cố định** và order_id NOT NULL. Production phải thêm kiểm invalid order_id/null, ingest framing và duplicate source key khi chưa thể nạp đúng kiểu.
- Regex/CAST chỉ minh họa một format đã duyệt. Đầu vào số có dấu âm, separator địa phương, giá trị overflow, NaN hoặc exponent cần safe parse và policy riêng.
- Reference snapshots và manifest ở đây là **fixture literals**, không phải truy xuất production source-of-truth.
- PRIMARY KEY reference ngăn duplicate reference key. Khi raw reference thật bị lặp, cần một bước DQ riêng trước khi tạo bản tham chiếu sạch.
- Chỉ số latency dùng **received_at−event_at** trên dữ liệu UTC, chưa xét clock skew hay các bước ingest/processing lag khác.
- View nêu một primary reason. Production cần multi-rule audit và record-level provenance nếu nhiều lỗi cùng một row.
- Các câu SQL là ví dụ thực hành, **không tự phát hành dữ liệu ra consumer**.


## 7. Java 17: test oracle độc lập và assertion có thể tái hiện

Trong ví dụ Java này, **BigDecimal** được dùng cho tiền, **Instant/Duration** cho thời gian, **Pattern** cho định dạng và các bảng oracle được khai báo **tách khỏi hàm phân loại**. Không cần chạy database hoặc một thư viện thứ ba để hiểu cách kiểm fixture.

### 7.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

public final class DataQualityFixtureOracle {
    static final Pattern MONEY = Pattern.compile(
        "^[0-9]{1,8}(\\.[0-9]{1,2})?$");

    static final BigDecimal ZERO = BigDecimal.ZERO;
    static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000.00");

    record Raw(
        int rowNo,
        String orderId,
        String customerId,
        String amountText,
        String businessStatus,
        String currencyCode,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record Ledger(
        String orderId,
        String expectedCustomerId,
        BigDecimal expectedAmount,
        boolean finalized
    ) {}

    record Customer(
        String customerId,
        boolean exists,
        boolean finalized
    ) {}

    record Audit(
        int rowNo,
        String orderId,
        String verdict,
        String reason
    ) {}

    static BigDecimal money(String text) {
        return text == null ? null : new BigDecimal(text);
    }

    static Raw raw(
            int rowNo,
            String orderId,
            String customerId,
            String amountText,
            String eventAt,
            String receivedAt) {
        return new Raw(
            rowNo,
            orderId,
            customerId,
            amountText,
            "PAID",
            "USD",
            Instant.parse(eventAt),
            Instant.parse(receivedAt));
    }

    static Ledger ledger(
            String orderId,
            String customerId,
            String expectedAmount,
            boolean finalized) {
        return new Ledger(
            orderId, customerId, money(expectedAmount), finalized);
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static String classify(
            Raw r,
            boolean duplicate,
            Map<String, Ledger> ledger,
            Map<String, Customer> registry) {

        if (duplicate) {
            return "FAIL_DUPLICATE_ORDER_ID";
        }
        if (r.customerId() == null
                || r.customerId().isBlank()) {
            return "FAIL_MISSING_CUSTOMER";
        }
        if (r.amountText() == null
                || r.amountText().isBlank()) {
            return "FAIL_MISSING_AMOUNT";
        }
        if (!MONEY.matcher(r.amountText()).matches()) {
            return "FAIL_AMOUNT_FORMAT";
        }

        // Chỉ parse SAU khi format đã hợp lệ.
        BigDecimal amount = money(r.amountText());
        if (amount.compareTo(ZERO) <= 0
                || amount.compareTo(MAX_AMOUNT) > 0) {
            return "FAIL_AMOUNT_RANGE";
        }
        if (!"PAID".equals(r.businessStatus())) {
            return "FAIL_BUSINESS_STATUS";
        }
        if (!"USD".equals(r.currencyCode())) {
            return "FAIL_CURRENCY";
        }

        Ledger reference = ledger.get(r.orderId());
        if (reference == null) {
            return "FAIL_LEDGER_REFERENCE_MISSING";
        }
        if (!reference.finalized()) {
            return "UNKNOWN_LEDGER_NOT_FINAL";
        }

        Customer c = registry.get(r.customerId());
        if (c == null || !c.finalized()) {
            return "UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL";
        }
        if (!c.exists()) {
            return "FAIL_CUSTOMER_NOT_FOUND";
        }
        if (!r.customerId().equals(
                reference.expectedCustomerId())) {
            return "FAIL_CUSTOMER_MISMATCH";
        }
        if (amount.compareTo(reference.expectedAmount()) != 0) {
            return "FAIL_AMOUNT_MISMATCH";
        }

        // So thời gian với độ chính xác nanos, không làm tròn.
        Duration lag = Duration.between(
            r.eventAt(), r.receivedAt());
        if (lag.isNegative()
                || lag.compareTo(Duration.ofSeconds(300)) > 0) {
            return "FAIL_EVENT_LATENCY";
        }
        return "PASS_VALID_ORDER";
    }

    static String verdictFor(String reason) {
        if (reason.startsWith("PASS_")) {
            return "PASS";
        }
        if (reason.startsWith("FAIL_")) {
            return "FAIL";
        }
        return "UNKNOWN";
    }

    public static void main(String[] args) {
        Instant asOf = Instant.parse(
            "2026-11-20T12:00:00Z");
        boolean sourceFinal = true;
        int expectedRows = 18;
        int expectedDistinctOrders = 18;

        List<Raw> raw = List.of(
            raw(1, "O101", "C01", "100.00",
                "2026-11-20T11:57:00Z",
                "2026-11-20T11:57:40Z"),
            raw(2, "O102", "C02", "0.01",
                "2026-11-20T11:54:00Z",
                "2026-11-20T11:58:00Z"),
            raw(3, "O103", "C03", "1000.00",
                "2026-11-20T11:50:00Z",
                "2026-11-20T11:55:00Z"),
            raw(4, "O104", "C04", "19.90",
                "2026-11-20T11:54:30Z",
                "2026-11-20T11:56:00Z"),
            raw(5, "O105", "C05", "200.00",
                "2026-11-20T11:55:00Z",
                "2026-11-20T11:58:00Z"),
            raw(6, "O106", "C06", "50.00",
                "2026-11-20T11:56:00Z",
                "2026-11-20T11:59:00Z"),
            raw(7, "O107", "C01", "15.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:50Z"),
            raw(8, "O108", "C02", "99.99",
                "2026-11-20T11:52:00Z",
                "2026-11-20T11:56:00Z"),
            raw(9, "O109", null, "12.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(10, "O110", "C03", null,
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(11, "O111", "C01", "12.345",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(12, "O112", "C04", "0.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(13, "O113", "C02", "75.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(14, "O101", "C01", "100.00",
                "2026-11-20T11:57:00Z",
                "2026-11-20T11:59:01Z"),
            raw(15, "O115", "C99", "22.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(16, "O116", "C05", "18.00",
                "2026-11-20T10:59:00Z",
                "2026-11-20T11:19:00Z"),
            raw(17, "O117", "C06", "44.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z"),
            raw(18, "O118", "C07", "33.00",
                "2026-11-20T11:58:00Z",
                "2026-11-20T11:59:00Z")
        );

        // Manifest độc lập: KHÔNG tạo từ raw.
        Set<String> expectedOrderIds = Set.of(
            "O101", "O102", "O103", "O104", "O105",
            "O106", "O107", "O108", "O109", "O110",
            "O111", "O112", "O113", "O114", "O115",
            "O116", "O117", "O118"
        );

        List<Ledger> ledgerRows = List.of(
            ledger("O101", "C01", "100.00", true),
            ledger("O102", "C02", "0.01", true),
            ledger("O103", "C03", "1000.00", true),
            ledger("O104", "C04", "19.90", true),
            ledger("O105", "C05", "200.00", true),
            ledger("O106", "C06", "50.00", true),
            ledger("O107", "C01", "15.00", true),
            ledger("O108", "C02", "99.99", true),
            ledger("O109", "C03", "12.00", true),
            ledger("O110", "C03", "25.00", true),
            ledger("O111", "C01", "12.34", true),
            ledger("O112", "C04", "30.00", true),
            ledger("O113", "C02", "70.00", true),
            ledger("O114", "C04", "5.00", true),
            ledger("O115", "C99", "22.00", true),
            ledger("O116", "C05", "18.00", true),
            ledger("O117", "C06", null, false),
            ledger("O118", "C07", "33.00", true)
        );

        Map<String, Ledger> ledger = new HashMap<>();
        for (Ledger entry : ledgerRows) {
            check(ledger.putIfAbsent(
                entry.orderId(), entry) == null,
                "Duplicate ledger key");
        }

        List<Customer> registryRows = List.of(
            new Customer("C01", true, true),
            new Customer("C02", true, true),
            new Customer("C03", true, true),
            new Customer("C04", true, true),
            new Customer("C05", true, true),
            new Customer("C06", true, true),
            new Customer("C99", false, true),
            new Customer("C07", false, false)
        );

        Map<String, Customer> registry = new HashMap<>();
        for (Customer c : registryRows) {
            check(registry.putIfAbsent(
                c.customerId(), c) == null,
                "Duplicate customer registry key");
        }

        // Oracle literal: KHÔNG gọi classify để tạo expected.
        Map<Integer, String> expectedReasons = Map.ofEntries(
            Map.entry( 1, "PASS_VALID_ORDER"),
            Map.entry( 2, "PASS_VALID_ORDER"),
            Map.entry( 3, "PASS_VALID_ORDER"),
            Map.entry( 4, "PASS_VALID_ORDER"),
            Map.entry( 5, "PASS_VALID_ORDER"),
            Map.entry( 6, "PASS_VALID_ORDER"),
            Map.entry( 7, "PASS_VALID_ORDER"),
            Map.entry( 8, "PASS_VALID_ORDER"),
            Map.entry( 9, "FAIL_MISSING_CUSTOMER"),
            Map.entry(10, "FAIL_MISSING_AMOUNT"),
            Map.entry(11, "FAIL_AMOUNT_FORMAT"),
            Map.entry(12, "FAIL_AMOUNT_RANGE"),
            Map.entry(13, "FAIL_AMOUNT_MISMATCH"),
            Map.entry(14, "FAIL_DUPLICATE_ORDER_ID"),
            Map.entry(15, "FAIL_CUSTOMER_NOT_FOUND"),
            Map.entry(16, "FAIL_EVENT_LATENCY"),
            Map.entry(17, "UNKNOWN_LEDGER_NOT_FINAL"),
            Map.entry(18,
                "UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL")
        );

        List<Audit> audits = new ArrayList<>();
        Set<String> observedOrderIds = new HashSet<>();
        Set<Integer> observedRowNos = new HashSet<>();

        int passed = 0;
        int failed = 0;
        int unknown = 0;
        int mismatches = 0;
        BigDecimal passAmount = BigDecimal.ZERO;

        // Sắp theo thứ tự intake được xác nhận, không theo
        // thứ tự tình cờ của danh sách được nạp vào bộ nhớ.
        List<Raw> ordered = new ArrayList<>(raw);
        ordered.sort(
            java.util.Comparator.comparingInt(Raw::rowNo));

        for (Raw row : ordered) {
            check(observedRowNos.add(row.rowNo()),
                "Duplicate row_no");

            check(!row.receivedAt().isAfter(asOf),
                "Fixture has future receive timestamp");

            // First appearance wins; row_no/iteration order fixed.
            boolean isDuplicate =
                !observedOrderIds.add(row.orderId());
            String reason = classify(
                row, isDuplicate, ledger, registry);
            String verdict = verdictFor(reason);

            audits.add(new Audit(
                row.rowNo(), row.orderId(), verdict, reason));

            if ("PASS".equals(verdict)) {
                passed++;
                passAmount = passAmount.add(
                    money(row.amountText()));
            } else if ("FAIL".equals(verdict)) {
                failed++;
            } else {
                unknown++;
            }

            String expectedReason =
                expectedReasons.get(row.rowNo());
            if (!reason.equals(expectedReason)) {
                mismatches++;
                System.out.printf(
                    "MISMATCH row=%d expected=%s actual=%s%n",
                    row.rowNo(), expectedReason, reason);
            }
            System.out.printf(
                Locale.ROOT,
                "R%02d %-4s %-43s order=%s%n",
                row.rowNo(), verdict, reason, row.orderId());
        }

        Set<String> missingExpectedIds =
            new HashSet<>(expectedOrderIds);
        missingExpectedIds.removeAll(observedOrderIds);

        Set<String> unexpectedIds =
            new HashSet<>(observedOrderIds);
        unexpectedIds.removeAll(expectedOrderIds);

        // Thứ tự gate trùng với ví dụ PostgreSQL.
        String batchVerdict;
        if (!sourceFinal) {
            batchVerdict = "UNKNOWN_SOURCE_NOT_FINAL";
        } else if (raw.size() != expectedRows) {
            batchVerdict = "FAIL_SOURCE_ROW_COUNT";
        } else if (observedOrderIds.size()
                    != expectedDistinctOrders
                || !missingExpectedIds.isEmpty()
                || !unexpectedIds.isEmpty()) {
            batchVerdict = "FAIL_SOURCE_ID_SET";
        } else if (failed > 0) {
            batchVerdict = "FAIL_RECORD_VALIDATION";
        } else if (unknown > 0) {
            batchVerdict = "HOLD_UNKNOWN_DEPENDENCY";
        } else {
            batchVerdict = "PASS_RELEASE";
        }

        // Các assert độc lập phải giữ bất biến qua rerun.
        check(raw.size() == 18, "Observed rows");
        check(observedRowNos.equals(expectedReasons.keySet()),
            "Expected and observed row_no set");
        check(mismatches == 0, "Expected reason mismatch");
        check(audits.size() == 18, "Audit row coverage");

        check(passed == 8, "PASS count");
        check(failed == 8, "FAIL count");
        check(unknown == 2, "UNKNOWN count");
        check(passed + failed + unknown == 18,
            "Every row needs a verdict");
        check(passAmount.compareTo(
            new BigDecimal("1484.90")) == 0,
            "PASS candidate amount");

        check(observedOrderIds.size() == 17,
            "Distinct observed business IDs");
        check(missingExpectedIds.equals(Set.of("O114")),
            "Missing expected ID set");
        check(unexpectedIds.isEmpty(),
            "Unexpected IDs");
        check("FAIL_SOURCE_ID_SET".equals(batchVerdict),
            "Batch gate");

        System.out.println("ORACLE_MISMATCHES=" + mismatches);
        System.out.println("OBSERVED_ROWS=" + raw.size());
        System.out.println(
            "DISTINCT_ORDER_IDS=" + observedOrderIds.size());
        System.out.println(
            "MISSING_EXPECTED_IDS=" + missingExpectedIds);
        System.out.println(
            "PASS=" + passed + " FAIL=" + failed
            + " UNKNOWN=" + unknown);
        System.out.println(
            "PASS_CANDIDATE_AMOUNT_USD=" + passAmount);
        System.out.println("BATCH_VERDICT=" + batchVerdict);
        System.out.println("PUBLICATION_BLOCKED");
    }
}
~~~

### 7.2. Output mong đợi

Đầu ra từng hàng phải là:

~~~text
R01 PASS PASS_VALID_ORDER
R02 PASS PASS_VALID_ORDER
R03 PASS PASS_VALID_ORDER
R04 PASS PASS_VALID_ORDER
R05 PASS PASS_VALID_ORDER
R06 PASS PASS_VALID_ORDER
R07 PASS PASS_VALID_ORDER
R08 PASS PASS_VALID_ORDER
R09 FAIL FAIL_MISSING_CUSTOMER
R10 FAIL FAIL_MISSING_AMOUNT
R11 FAIL FAIL_AMOUNT_FORMAT
R12 FAIL FAIL_AMOUNT_RANGE
R13 FAIL FAIL_AMOUNT_MISMATCH
R14 FAIL FAIL_DUPLICATE_ORDER_ID
R15 FAIL FAIL_CUSTOMER_NOT_FOUND
R16 FAIL FAIL_EVENT_LATENCY
R17 UNKNOWN UNKNOWN_LEDGER_NOT_FINAL
R18 UNKNOWN UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL
~~~

Chương trình còn in order_id ở cuối mỗi dòng; phần trên chỉ lược bỏ cột này để tập trung vào oracle.

Tổng cuối:

~~~text
ORACLE_MISMATCHES=0
OBSERVED_ROWS=18
DISTINCT_ORDER_IDS=17
MISSING_EXPECTED_IDS=[O114]
PASS=8 FAIL=8 UNKNOWN=2
PASS_CANDIDATE_AMOUNT_USD=1484.90
BATCH_VERDICT=FAIL_SOURCE_ID_SET
PUBLICATION_BLOCKED
~~~

**Set có một phần tử O114**, nên Java in dạng [O114]. Không dùng thứ tự xuất của HashSet để so các tập có nhiều phần tử; dùng **Set.equals**.

### 7.3. Vì sao code không dùng double?

Nếu so tiền bằng **double == double**, các số thập phân như 0.01 hoặc 19.90 có thể gây kết quả sai do biểu diễn nhị phân. BigDecimal nhận **chuỗi thập phân** và dùng **compareTo** để so giá trị nghiệp vụ.

Việc format đầu vào phải kiểm trước parse; một giá trị "12.345" có thể được BigDecimal đọc thành 12.345 nhưng vẫn **không hợp lệ theo contract hai chữ số thập phân**. Không tự làm tròn rồi cho PASS vì như vậy test đã che lỗi của source.

### 7.4. Những giả định Java cần ghi rõ

- **row_no là thứ tự intake đã chốt**; Java sắp xếp theo row_no trước khi áp first-appearance-wins. Trong production đa luồng cần nguồn sequence ổn định và database uniqueness, không tin thứ tự xử lý của HashMap/queue.
- **Ledger và registry chỉ là fixture đóng băng**; nếu nguồn chưa FINAL, verdict phải UNKNOWN.
- **expectedReasons khai báo literal**; nếu tự dùng classify để sinh expected, test không còn độc lập.
- **asOf là timestamp cố định**; không dùng Instant.now() để thay đổi verdict giữa các lần chạy.
- **PASS candidate amount** không được publish tự động vì batch gate FAIL.
- **Mã reason chính** là kết quả của thứ tự ưu tiên; một hệ thống audit đầy đủ phải ghi tất cả rule violations.
- **Test chạy được về mặt ngữ nghĩa với JDK 17**, không dùng external dependencies. Việc xác minh bằng compiler/runtime là phần kiểm thử kỹ thuật của môi trường triển khai, không thay việc phê duyệt oracle nghiệp vụ.

## 8. Không dừng lại ở 18 case: cách mở rộng coverage

### 8.1. Boundary-value analysis

Giả sử amount hợp lệ khi **0 < amount ≤ 1000**, latency hợp lệ khi **0 ≤ delay ≤ 300 giây**.

| Biên | Input | Expected |
|---|---|---|
| Amount dưới min | 0.00 | FAIL_AMOUNT_RANGE |
| Amount nhỏ nhất ở precision USD | 0.01 | PASS nếu ledger đồng ý |
| Amount gần upper | 999.99 | PASS nếu ledger đồng ý |
| Amount đúng upper | 1000.00 | PASS |
| Amount vượt upper | 1000.01 | FAIL_AMOUNT_RANGE |
| Amount 3 decimal digits | 12.345 | FAIL_AMOUNT_FORMAT |
| Negative amount | -1.00 | FAIL_AMOUNT_FORMAT theo syntax policy fixture |
| Latency âm | -1 s | FAIL_EVENT_LATENCY |
| Latency tại min | 0 s | PASS |
| Latency gần upper | 299 s | PASS |
| Latency đúng upper | 300 s | PASS |
| Latency vượt upper | 301 s | FAIL_EVENT_LATENCY |

**Expected PASS tại boundary** chỉ đúng nếu các quy tắc khác cũng đạt. Muốn test độc lập cho latency, phải giữ amount/customer/ledger/hợp đồng còn lại hợp lệ.

### 8.2. Equivalence partitioning

Thay vì tạo nghìn giá trị ngẫu nhiên, có thể chọn một đại diện cho mỗi nhóm:

- Amount hợp lệ: số thập phân 2 chữ số, dương và ≤1000.
- Amount sai cú pháp: rỗng, "N/A", "12.345", "1,000.00" khi chưa cho dấu phẩy.
- Amount sai miền: "0.00", "1000.01".
- Customer xác nhận tồn tại: C01.
- Customer xác nhận không tồn tại: C99.
- Customer chưa chốt: C07.
- Ledger FINAL đúng: O101.
- Ledger FINAL sai: O113.
- Ledger chưa FINAL: O117.
- Unique ID: O102; duplicate: O101 ở row thứ hai.
- Latency hợp lệ: 40/300 s; trễ: 1200 s.

Mỗi partition nên có **expected verdict** và reason. Nếu hai input thuộc cùng partition nhưng chạy khác nhau, kiểm lại chính sách và fixture setup.

### 8.3. Test nhiều lỗi đồng thời

Bộ baseline dùng một nguyên nhân chính mỗi negative case. Sau đó phải kiểm các tổ hợp như:

~~~text
customer_id NULL + amount_text NULL
duplicate order_id + invalid amount
ledger chưa FINAL + amount sai syntax
customer registry chưa FINAL + timeliness vượt ngưỡng
amount đúng format + ledger mismatch + late delivery
~~~

Hợp đồng bài ưu tiên **identity → completeness → format → range → maturity → reference → accuracy → timeliness**. Test cần assert **primary_reason** đúng ưu tiên và **all_rule_results** giữ được các lỗi độc lập, không biến UNKNOWN thành PASS.

### 8.4. Kiểm state từ phụ thuộc đến muộn

Một row R17 có thể đổi từ UNKNOWN khi ledger chưa FINAL sang:

- PASS nếu ledger chốt và amount/customer khớp.
- FAIL_AMOUNT_MISMATCH nếu ledger chốt nhưng expected khác 44.00.
- FAIL_CUSTOMER_MISMATCH nếu ledger chốt customer khác C06.

Điều này phải được thực hiện trên **reference snapshot mới có version**, không sửa lặng lẽ expected của run cũ. Với R18, customer registry final có thể xác nhận C07 tồn tại → PASS (nếu điều kiện khác đạt), hoặc xác nhận không tồn tại → FAIL_CUSTOMER_NOT_FOUND.

### 8.5. Test idempotent replay

Cùng một fixture được chạy lại với **run_id mới nhưng source/ledger/rule snapshots không đổi** thì expected verdicts phải **giống hệt**. Việc ghi kết quả vào bảng kiểm toán phải có identity/upsert phù hợp, không nhân thêm accepted business effects.

Nếu hệ thống backfill dữ liệu đã FINAL vào consumer, cần so cả **published snapshot version** và idempotency key; test “cùng kết quả SELECT” chưa bảo đảm không gửi thông báo hay ghi ledger hai lần.


## 9. Tổ chức bộ kiểm thử trong pipeline và CI

### 9.1. Một bài test không nên phụ thuộc vào một câu SELECT duy nhất

Luồng kiểm thử gợi ý:

~~~mermaid
flowchart TD
    A["Frozen raw fixture + source manifest"] --> B["Schema / parse / grain checks"]
    B --> C["Independent ledger and registry snapshots"]
    C --> D["Record rules: completeness/validity/accuracy/..."]
    D --> E["Expected-vs-actual oracle comparison"]
    E --> F["ID set + multiplicity + amount reconciliation"]
    F --> G["Batch release gate"]
    G --> H{"Assertions đúng kỳ vọng?"}
    H -->|Có| I["CI TEST PASS - ngay cả khi dữ liệu mẫu FAIL"]
    H -->|Không| J["CI TEST FAIL - không merge/release"]
    J --> K["Giữ diff, input, rule version, logs"]
~~~

**Quy tắc cốt lõi:** Với fixture này, cổng phát hành dữ liệu **phải** trả **FAIL_SOURCE_ID_SET**. Một CI test trả **PASS** khi nó quan sát đúng kết quả đó. Nếu pipeline bất ngờ xuất bản batch, đó là **lỗi kiểm thử phải chặn**.

### 9.2. Các lớp kiểm thử bổ trợ

| Lớp | Đầu vào | Kết quả cần khẳng định |
|---|---|---|
| **Parser/schema tests** | NULL, chuỗi lạ, precision cao, timestamps | Không crash, phân loại FAIL_FORMAT/MISSING |
| **Rule unit tests** | Một row một điều kiện | Đúng P/F/UNKNOWN và reason |
| **Reference integration tests** | Ledger/customer snapshot có chốt hoặc chưa | Không tự suy accuracy nếu nguồn chưa FINAL |
| **Population tests** | Manifest expected IDs + raw IDs | Phát hiện O114 mất dù 18/18 rows |
| **Aggregation tests** | Clean candidate amounts + duplicate order | 1484.90 chỉ cộng tám PASS đúng order |
| **Batch gate tests** | Manifest + row verdicts | FAIL_SOURCE_ID_SET, BLOCKED |
| **Mutation/metamorphic tests** | Thay biên, sửa nguồn, đảo thứ tự nạp | Oracle nhạy với lỗi, không đổi khi biến đổi vô hại |
| **Replay/idempotency tests** | Chạy lại cùng source/rule snapshot | Không nhân business side effects |
| **End-to-end contract tests** | Pipeline từ raw tới staging/publish | Quarantine/pending tồn tại, không rò FAIL vào consumer |

**Không phải mọi rule có thể kiểm trong một unit test thuần.** Ví dụ tính duy nhất cần nhìn ít nhất hai hàng, completeness của manifest cần **tập kỳ vọng độc lập**, accuracy cần ledger/ground truth.

### 9.3. Điều kiện để đánh dấu một fixture test là PASS

Các assertion tối thiểu:

1. **Input được tải đủ**: 18 raw rows đúng row_no 1..18, không lỗi parse bất ngờ.
2. **Expected oracle hoàn chỉnh**: đúng 18 expected verdict/reasons, không có row thiếu.
3. **Mỗi row khớp lý do**: không có mismatch về verdict hoặc reason.
4. **Số liệu tổng khớp**: 8 PASS, 8 FAIL, 2 UNKNOWN.
5. **Source-set mismatch được phát hiện**: missing O114, duplicate O101/R14.
6. **Amount candidate khớp**: 1484.90 USD và không cộng FAIL/UNKNOWN.
7. **Batch verdict khớp**: FAIL_SOURCE_ID_SET, publication=BLOCKED.
8. **Quarantine/pending được giữ**: tám FAIL và hai UNKNOWN có reason/owner.
9. **Test mutations đủ nhạy**: sửa R03 từ 300→301 giây làm ít nhất một oracle assertion thất bại.
10. **Không có side effect ngoài scope**: test không cập nhật production hoặc publish dữ liệu đã được đánh FAIL.

Nên chốt các assertion này thành một **CI job thất bại khi có mismatch**, không chỉ in SELECT ra log rồi vẫn exit 0.

### 9.4. Tránh snapshot tests quá dễ vỡ

Nếu test chỉ so toàn bộ một file JSON được pipeline xuất, thứ tự object fields, timestamp xử lý, ID được tạo ngẫu nhiên hoặc thứ tự rows có thể khiến test fail dù logic đúng. Cần:

- So **tập key và giá trị có ngữ nghĩa**, không dựa vào thứ tự không được contract bảo đảm.
- Với tiền, so numeric sau canonical decimal, không so string formatting khi format không phải yêu cầu.
- Với timestamp, so UTC instant và rule về inclusive/exclusive boundary.
- **Không xóa các field gây khác biệt một cách tùy tiện**: source ID, reason code, rule version và status là thông tin quan trọng.
- Nếu output có generated run_id, tách **run metadata** khỏi expected business result.
- Với báo cáo lô, lưu **tử số/mẫu số** và source scope thay vì chỉ snapshot một tỷ lệ đã làm tròn.

### 9.5. Cấu trúc dữ liệu kiểm thử có thể bảo trì

Một fixture hoàn chỉnh nên có **bốn loại nội dung độc lập về mặt khái niệm**:

~~~text
test-contract:
    schema version, grain, rules, thresholds, as_of

fixture-input:
    raw rows và source delivery metadata

fixture-oracle:
    expected per-row verdict/reason, expected ID set,
    expected summary và batch verdict

reference-evidence:
    ledger snapshot, customer registry snapshot,
    finalization/watermark evidence
~~~

Trong bài học, chúng được trình bày ngay trong Markdown và SQL. Ở hệ thống thật có thể là các nguồn cấu hình/tệp versioned nhưng **không được dùng code xử lý dữ liệu để tự sinh expected rồi coi đó là chuẩn độc lập**.

### 9.6. Ai được cập nhật expected?

Một quy trình kiểm soát thay đổi:

- Developer phát hiện mismatch và xác minh **actual sai hay expected cũ**.
- Data owner hoặc người sở hữu contract duyệt ý nghĩa nghiệp vụ.
- Khi thay rule, ghi **rule_version mới, lý do, các case bị ảnh hưởng**.
- Không bấm cập nhật golden snapshot hàng loạt chỉ để CI xanh.
- Với dữ liệu tài chính, đối chiếu nguồn ledger độc lập trước khi sửa expected amount.
- Chạy lại các negative cases để bảo đảm sửa một lỗi không làm bỏ sót lỗi khác.
- Giữ audit của expected cũ khi có thay đổi chính sách hoặc backfill.

## 10. Đo chất lượng của **bộ test** và của **dữ liệu** tách biệt

### 10.1. Hai nhóm metric không thể gộp

| Metric | Đơn vị và mẫu số | Expected của fixture | Diễn giải |
|---|---|---|---|
| **DATA_STRICT_PASS_RATE** | PASS data rows / observed data rows | 8/18=44.44% | Chất lượng dữ liệu mẫu cố ý thấp |
| **DATA_FAIL_RATE** | FAIL data rows / observed data rows | 8/18=44.44% | Negative cases có chủ đích |
| **DATA_UNKNOWN_RATE** | UNKNOWN / observed data rows | 2/18=11.11% | Chưa đủ reference |
| **MANIFEST_ROW_COVERAGE** | 18 observed / 18 expected | 100% | Chỉ kiểm lượng hàng, **có false PASS** |
| **MANIFEST_ID_COVERAGE** | 17 expected IDs hiện diện / 18 expected IDs | 94.44% | Bắt lỗi O114 thiếu |
| **DUPLICATE_DELIVERY_COUNT** | Raw rows ngoài lần đầu theo key | 1 | R14 lặp O101 |
| **ORACLE_ROW_MATCH_RATE** | Actual row verdict/reason khớp oracle / expected row cases | 18/18=100% | **Chất lượng implementation test** |
| **MUTATION_DETECTION_RATE** | Mutations bị test phát hiện / mutations được chạy | Chưa đo trong ví dụ | Độ nhạy bộ test |
| **BATCH_PUBLICATION_CORRECTNESS** | Cổng đúng với expected policy | BLOCKED đúng | Kiểm việc bảo vệ consumer |
| **CLEAN_CANDIDATE_AMOUNT** | USD ở PASS row grain | 1484.90 | Không phải nguồn tổng doanh thu FINAL |
| **CI_TEST_PASS_RATE** | Kiểm thử phần mềm đạt / kiểm thử đã chạy | 100% nếu mọi assert đúng | Không nói rằng dữ liệu mẫu tốt |

**Không dùng data pass rate 44.44% để kết luận bộ test kém.** Một negative dataset tốt phải chứa dữ liệu lỗi và dự đoán đúng lỗi đó.

### 10.2. Test oracle coverage không chỉ là số hàng

Một bộ test 100 trường hợp đều happy path có **nhiều rows** nhưng rất ít coverage ngữ nghĩa. Nên có ma trận:

- **Dimension coverage:** completeness/validity/accuracy/consistency/uniqueness/timeliness.
- **Rule coverage:** mỗi rule bắt buộc ít nhất một PASS và một FAIL/UNKNOWN thích hợp.
- **Boundary coverage:** min-1, min, max, max+1 và NULL/empty.
- **State coverage:** source FINAL vs NOT FINAL, reference exists vs missing vs pending.
- **Integration coverage:** JOIN/manifest/aggregate/publish.
- **Fault-handling coverage:** parse errors, dependency outages, replay, duplicate.
- **Version coverage:** schema/rule version hiện hành và phiên bản còn được hỗ trợ.

**Một case có thể bao phủ nhiều quy tắc**, nhưng muốn kiểm nguyên nhân riêng, nên có các case cô lập từng rule và thêm multi-fault cases.

### 10.3. Cách xác định expected population

Có ba đại lượng dễ bị nhầm:

- **Raw rows observed:** 18, bao gồm một delivery lặp.
- **Distinct business keys observed:** 17, không đồng nghĩa có 17 đơn hợp lệ.
- **Business keys expected from manifest:** 18, bao gồm O114 chưa xuất hiện.

Do đó:

\[
\mathrm{ExpectedKeyCoverage}=
\frac{\#(\mathrm{ExpectedIDs}\cap\mathrm{ObservedIDs})}
{\#\mathrm{ExpectedIDs}}=\frac{17}{18}
\]

và:

\[
\mathrm{ObservedRowCountRatio}=\frac{18}{18}=1
\]

Hai tỷ lệ dùng **mẫu số khác nhau**, đo các tính chất khác nhau. Không thể thay thế metric coverage key bằng row ratio.

### 10.4. UNKNOWN cần đi kèm SLA

Một record UNKNOWN phải giữ:

~~~text
record_id / order_id
dependency_type (LEDGER / CUSTOMER_REFERENCE)
reference_snapshot_id / reference_final
as_of / source_cutoff / next_retry_at
unknown_reason / owner
expected_resolution_SLA
re_evaluation_run_id / supersedes_run_id
~~~

Nếu bỏ UNKNOWN khỏi cả tử số và mẫu số, metric pass có thể trông tốt hơn nhưng **không phản ánh tính đầy đủ của việc đánh giá**.

### 10.5. Không ngầm đo accuracy bằng chính input

Giả sử R13 có amount_text=75.00. Nếu tự lấy trung bình/median của batch làm expected amount hoặc so với tổng sau transform, không thể chứng minh **sai lệch của đơn cụ thể**. Nguồn **ledger=70.00**, đã FINAL, mới là căn cứ trong bài.

Ở dữ liệu thực, có những trường hợp không tồn tại ground truth đủ tin cậy. Khi đó phải đổi mục tiêu kiểm (ví dụ **plausibility, consistency hoặc anomaly detection**) và đặt verdict tương ứng, **không trình bày một heuristics là xác minh accuracy tuyệt đối**.

## 11. Giám sát, xử lý bản ghi lỗi và điều tra hồi quy

### 11.1. Diễn giải primary verdict theo bước xử lý

| Record(s) | Tình trạng | Luồng xử lý |
|---|---|---|
| R01–R08 | PASS | Clean candidates trong staging |
| R09–R10 | FAIL completeness | Quarantine, yêu cầu source điền required fields |
| R11 | FAIL amount syntax | Quarantine, không tự làm tròn 12.345 |
| R12 | FAIL amount domain | Quarantine, không tự đổi 0.00 thành 0.01 |
| R13 | FAIL accuracy | Kiểm ledger 70.00 và source payload 75.00 |
| R14 | FAIL duplicate identity | Ghi duplicate evidence, không cộng O101 lần hai |
| R15 | FAIL referential consistency | Kiểm nguồn C99 đã FINAL và mapping |
| R16 | FAIL timeliness | Tìm source/network/queue lag 1200 giây |
| R17 | UNKNOWN ledger not final | Pending; retry khi ledger chốt |
| R18 | UNKNOWN customer not final | Pending; retry khi registry chốt |
| **O114** | Expected key không xuất hiện | Source completeness incident, không có row để quarantine |

**O114 không có record trong input**, vì thế một bảng chỉ lưu row-level failures **không thể tự chứa bản ghi O114**. Phải có riêng **manifest gap table** và owner để backfill.

### 11.2. Runbook khi một kiểm thử đang PASS đột ngột FAIL

1. Xác nhận **input/snapshot/rule_version/as_of** thực sự giống baseline.
2. Đọc **mismatch theo row_no, expected reason, actual reason**, không nhìn chỉ số tổng.
3. Kiểm nguồn tham chiếu có thay đổi hoặc chưa FINAL.
4. Xác định code deploy nào làm thay đổi parser/regex, JOIN hoặc ngưỡng thời gian.
5. Nếu chỉ thay formatting không có ý nghĩa, chuẩn hóa **đúng quy tắc hợp đồng** và so lại semantic output.
6. Nếu business contract đổi, yêu cầu approval và phát hành golden dataset version mới.
7. Nếu implementation sai, sửa code, chạy lại cả positive/negative/mutation tests.
8. Nếu phát hiện output sai đã publish, **chặn batch, đối soát consumer và tạo revision**.
9. Lưu incident ID, owner, linked PR/build, run snapshot và kết quả sau remediation.

Một test đỏ không có nghĩa luôn phải sửa expected. Ngược lại, một test xanh sau khi **giảm rule severity** hoặc xóa negative cases có thể là hồi quy về năng lực kiểm tra.

### 11.3. Cách xử lý false positives/false negatives

| Tình huống | Định nghĩa ở test suite | Cách điều tra |
|---|---|---|
| **False PASS** | Actual PASS nhưng expected FAIL/UNKNOWN | Rule bị bỏ sót, default sai, reference giả |
| **False FAIL** | Actual FAIL nhưng expected PASS | Parser/threshold/timezone/over-strict policy |
| **False UNKNOWN** | Actual UNKNOWN khi expected PASS/FAIL đã đủ bằng chứng | Reference lookup hoặc maturity flag sai |
| **False certainty** | Actual PASS/FAIL khi expected UNKNOWN | Pipeline tự đoán nguồn chưa chốt |
| **Wrong reason** | Actual verdict khớp nhưng reason khác expected | Thứ tự ưu tiên hoặc mapping lỗi |
| **Silent row loss** | Actual không có result cho một row expected | JOIN/filter/UNNEST làm mất bản ghi |
| **Aggregate-only false pass** | Tổng PASS/FAIL đúng nhưng row IDs sai | Cần per-ID oracle FULL JOIN |
| **Publication leak** | Batch có FAIL/UNKNOWN nhưng consumer nhận snapshot FINAL | Gate hoặc atomic publication lỗi |

Nên đo **số lượng wrong reasons**, không chỉ binary actual PASS vs expected PASS.

### 11.4. Lưu audit đủ tái hiện

Một lần chạy cần lưu:

~~~text
test_run_id / build_id / code_commit
fixture_id / fixture_version
input_snapshot_id / input_checksum
manifest_snapshot_id / expected_id_set_version
ledger_snapshot_id / customer_registry_snapshot_id
rule_id / rule_version / schema_version
evaluation_as_of / timezone / cutoff
row_no / business_id / primary_verdict / all_rule_results
expected_verdict / expected_reason
actual_verdict / actual_reason / mismatch_type
expected_rows / observed_rows / expected_ids / observed_ids
missing_expected_ids / unexpected_ids / duplicate_ids
pass_count / fail_count / unknown_count / pass_amount
batch_expected_verdict / batch_actual_verdict
quarantine_ref / pending_dependency_ref / owner / SLA
publication_state / replay_run_id / supersedes_run_id
~~~

Không đưa PII hoặc payload nghiệp vụ nhạy cảm trực tiếp vào log CI. Dùng **synthetic fixtures** và pointer/hash có kiểm soát khi cần tham chiếu raw.

### 11.5. Tránh dữ liệu mẫu không ổn định

- Không lấy sample ngẫu nhiên từ production rồi gọi đó là ground truth nếu không gắn snapshot và approval.
- Không sử dụng thời gian thực cho bài hồi quy yêu cầu kết quả cố định.
- Không dựa vào thứ tự rows không có ORDER BY hoặc input sequence đáng tin.
- Không dùng số thực double cho tài chính khi test so exact amount.
- Không dùng một **reference source đang cập nhật trực tiếp** mà không chốt version/as_of.
- Không để test tự sửa output expected khi actual thay đổi.
- Không chia sẻ nguyên văn dữ liệu cá nhân trong fixture nếu có thể tổng hợp synthetic.
- Không xóa các row FAIL khỏi input khi tính pass rate; như vậy test trở thành happy-path-only.

### 11.6. Dừng phát hành khác với dừng mọi hoạt động chẩn đoán

Với batch **DQ-FIXTURE-001**, pipeline có thể tiếp tục **lưu raw, tính metrics, ghi clean candidates, quarantine và tìm O114**, nhưng **không được xuất bản toàn batch đã được gắn nhãn FINAL**.

Việc cho phép **partial dataset** phải có hợp đồng riêng, phạm vi, coverage, danh sách omitted IDs và nhãn PROVISIONAL; không thể lấy 8 PASS rồi tự gọi là 18 đơn hàng sạch.


## 12. Bài tập thiết kế fixture và đọc kết quả oracle

### Bài 1 — Phân biệt dữ liệu lỗi với kiểm thử lỗi

Bộ fixture có 8 row mà expected verdict là FAIL. Khi hệ thống trả đúng 8 reason codes, nên gọi **test suite PASS** hay **test suite FAIL**? Giải thích vì sao hai tầng trạng thái khác nhau.

### Bài 2 — Lỗi được che bởi row count

Manifest có 18 order IDs O101–O118. Raw có 18 rows nhưng O101 xuất hiện hai lần và O114 không xuất hiện. Tính raw row ratio, distinct order ID coverage, số duplicate extra rows và số missing expected IDs.

### Bài 3 — Thiết kế expected theo từng row

Vì sao chỉ khẳng định **PASS=8, FAIL=8, UNKNOWN=2** chưa đủ? Hãy cho một ví dụ mà tổng ba con số giữ nguyên dù phân loại một row sai.

### Bài 4 — Lower/upper boundary

R02 amount=0.01, R03 amount=1000.00 và latency=300 s. Với amount range 0 < x ≤ 1000 và delay 0–300 s, hai record có vi phạm quy tắc boundary không? Những quy tắc nào vẫn cần thỏa để PASS toàn record?

### Bài 5 — Khác nhau giữa format và domain

R11 amount_text=12.345, R12 amount_text=0.00. Record nào là FAIL_AMOUNT_FORMAT và record nào là FAIL_AMOUNT_RANGE? Vì sao không nên dùng một mã “invalid amount” cho cả hai?

### Bài 6 — Accuracy cần nguồn độc lập

R13 có customer C02, amount_text=75.00. Ledger xác nhận expected amount=70.00 và đã FINAL. Dữ liệu đầu vào đúng syntax/range; verdict và lý do đúng là gì? Nếu ledger chưa FINAL, nên xử lý ra sao?

### Bài 7 — Phân biệt FAIL với UNKNOWN theo nguồn tham chiếu

R15 dùng C99 và registry đã FINAL xác nhận không tồn tại. R18 dùng C07 nhưng registry chưa FINAL. Vì sao hai record không được nhận cùng một FAIL_CUSTOMER_NOT_FOUND?

### Bài 8 — Ledger chưa chốt

R17 amount_text=44.00, đúng syntax và range. Ledger của O117 chưa FINAL và chưa có expected amount tin cậy. Có thể gọi amount accuracy của R17 là PASS không? Verdict đúng là gì?

### Bài 9 — Ràng buộc uniqueness theo grain

R14 là lần giao thứ hai của O101, khác row_no nhưng cùng order_id và amount. Vì sao chỉ đặt PRIMARY KEY(row_no) chưa ngăn được duplicate business order? Nếu đặt UNIQUE(order_id) ngay trên raw table thì mất loại bằng chứng nào?

### Bài 10 — Cộng tiền và cấp grain

Tính tổng amount của tám PASS R01–R08. Có được lấy tổng này làm doanh thu của toàn batch 18 order không? Vì sao?

### Bài 11 — Tính bốn tỷ lệ

Với 18 rows, PASS=8, FAIL=8, UNKNOWN=2, hãy tính strict pass rate, confirmed fail rate, unknown rate, held rate. Nếu chỉ tính trên 16 record đã được kết luận, verified-only pass là bao nhiêu?

### Bài 12 — Oracle phải độc lập

Một developer viết **expected_reason = classify(raw)** rồi so với **actual_reason = classify(raw)**. Test trả 100% khớp. Vì sao test đó không chứng minh implementation đúng? Nêu cách xây expected tốt hơn.

### Bài 13 — FULL JOIN và những row bị mất

Vì sao khi so bảng expected_row_results với actual cần FULL JOIN thay vì INNER JOIN? Nếu pipeline không phát result cho R10, phép JOIN nào có thể làm lỗi đó biến mất khỏi màn hình?

### Bài 14 — Giá trị latency đúng bằng ngưỡng

R03 có latency=300 s và PASS. Khi cố ý sửa received_at thành event_at+301 s, expected actual reason cần đổi thành gì? Vì sao chính oracle baseline phải báo mismatch trước ROLLBACK?

### Bài 15 — Mutation “sửa” input thành hợp lệ

R13 ban đầu amount=75.00 (FAIL_AMOUNT_MISMATCH). Trong transaction, sửa amount_text=70.00. Actual verdict lúc đó cần là gì, và oracle cố định ban đầu phải phát hiện gì? Bài test mutation thành công khi nó báo PASS hay báo mismatch?

### Bài 16 — Phép kiểm thiếu timestamp

Một mutation gửi event_at=NULL hoặc một timestamp text không parse được. Bảng dq_raw_orders của fixture hiện đặt NOT NULL cho event_at, vậy lỗi sẽ bị chặn ở tầng nào? Cần bổ sung lớp raw nào để kiểm được chính xác lỗi parse timestamp trong production?

### Bài 17 — Thiếu manifest source row

Xóa R18 trong một transaction. Raw count giảm từ 18 còn 17, nhưng expected manifest vẫn 18. Primary batch verdict theo thứ tự gate đã thiết kế là gì? Tại sao cần giữ expected_rows độc lập?

### Bài 18 — Một row có nhiều lỗi

Một row bị lặp order_id và có amount_text="N/A", đồng thời registry chưa FINAL. Theo thứ tự ưu tiên hiện tại, primary reason là gì? Có nên bỏ qua hai vấn đề còn lại trong audit hay không?

### Bài 19 — Đổi ngưỡng và version

Một nhóm nghiệp vụ tăng allowed latency từ 300 lên 600 giây. Những expected cases nào có thể thay đổi? Có nên sửa golden dataset cũ tại chỗ để CI xanh không?

### Bài 20 — Rủi ro của thời gian thực

Một test dùng now() để đánh giá độ trễ. Hôm nay PASS, tuần sau FAIL dù fixture không đổi. Nêu nguyên nhân và cách thiết kế để cùng input/contract luôn cho cùng kết quả.

### Bài 21 — Thứ tự nguồn không ổn định

Hai workers nhận R01 và R14 theo thứ tự khác nhau. Nếu tự chọn first arrival theo thứ tự thực thi, kết quả có thể thay đổi như thế nào? Bài SQL/Java bảo vệ tính xác định bằng những dữ liệu nào?

### Bài 22 — Reference chốt sau khi test baseline

Một ngày sau, registry xác nhận C07 có tồn tại; ledger O117 chốt amount=44.00 và customer=C06. R17/R18 có thể đổi thành gì trong lần đánh giá mới? Cần giữ metadata nào để không làm mất lịch sử UNKNOWN?

### Bài 23 — Kiểm soát publish

Batch có PASS candidates 8/18, missing expected O114 và 8 FAIL + 2 UNKNOWN. Có được phát hành báo cáo FINAL chỉ chứa 8 PASS không? Phân biệt sạch ở staging với tập dữ liệu đã kiểm toán đầy đủ.

### Bài 24 — Thiết kế test contract mới

Hãy viết hợp đồng kiểm thử cho bảng **shipment_events** với grain một event_id, expected manifest, time window, trạng thái delivered, tracking number, event duplicates, người nhận và nguồn đối soát độc lập. Tạo ít nhất sáu test cases gồm PASS, FAIL và UNKNOWN.

### Bài 25 — Test coverage và mutation score

Một suite có 100 happy-path rows nhưng không có negative cases. Một suite khác có 20 case bao phủ mỗi rule, boundary, UNKNOWN và manifest gap. Suite nào đáng tin hơn? Mutation detection rate được tính thế nào?

### Bài 26 — Yêu cầu báo cáo kiểm thử

Hãy phác thảo output của một lần CI chạy fixture: thông tin build/commit, source/ledger snapshots, expected/actual per-row, oracle mismatch count, summary P/F/UNKNOWN, manifest gap, expected vs actual batch verdict và hành động sau test fail.

### Đáp án và giải thích

1. **Test suite PASS** khi kết quả actual khớp expected, dù trong fixture có 8 data records expected FAIL. PASS/FAIL dữ liệu khác với PASS/FAIL của assertion phần mềm.
2. Raw row ratio=**18/18=100%**; distinct expected key coverage=**17/18≈94.44%**; có **1 duplicate extra row (R14)** và **1 missing expected ID (O114)**.
3. Chưa đủ vì có thể R09 sai thành PASS và R01 sai thành FAIL: tổng vẫn 8/8/2. Cần **so expected/actual theo row_no và reason code**.
4. Hai boundary đều **PASS ở quy tắc amount/latency**; vẫn phải đạt required fields, format, uniqueness, registry, ledger accuracy, trạng thái PAID và currency USD.
5. R11=**FAIL_AMOUNT_FORMAT** (ba chữ số thập phân). R12=**FAIL_AMOUNT_RANGE** (0.00 đúng syntax nhưng không dương). Hai reason giúp sửa parser khác với sửa nghiệp vụ.
6. R13=**FAIL_AMOUNT_MISMATCH** vì 75.00 khác ledger 70.00. Nếu ledger chưa FINAL, cần **UNKNOWN_LEDGER_NOT_FINAL** trước khi quyết định accuracy.
7. C99 có bằng chứng FINAL không tồn tại → **FAIL_CUSTOMER_NOT_FOUND**. C07 chưa chốt → **UNKNOWN_CUSTOMER_REFERENCE_NOT_FINAL**, không thể tự kết luận không tồn tại.
8. **Không.** R17=**UNKNOWN_LEDGER_NOT_FINAL**; một amount đúng format không chứng minh accuracy khi nguồn chuẩn chưa chốt.
9. row_no chỉ là **delivery identity**, còn order_id là **business identity**. Nếu UNIQUE(order_id) trên raw, row lặp có thể bị reject trực tiếp mà không lưu evidence/duplicate count và provenance.
10. **1484.90 USD**. Đây là tổng của tám PASS candidates, không phải tổng doanh thu xác minh cho 18 orders vì có missing ID, FAIL và UNKNOWN.
11. Strict pass=**8/18≈44.44%**, fail=**8/18≈44.44%**, unknown=**2/18≈11.11%**, held=**10/18≈55.56%**; verified-only pass=**8/16=50%**.
12. Expected và actual cùng dùng một hàm sai sẽ luôn khớp. Cần **oracle literal/ledger độc lập, business approval và kiểm mutation**.
13. FULL JOIN phát hiện **expected-only** và **actual-only** rows. INNER JOIN có thể làm R10 biến mất nếu actual không có kết quả, khiến thiếu hàng bị che.
14. 301 s vượt ngưỡng → **FAIL_EVENT_LATENCY**. Oracle baseline vẫn kỳ vọng PASS_VALID_ORDER; mismatch xuất hiện chứng minh test nhạy với boundary, sau rollback trở về baseline.
15. R13 tạm thời thành **PASS_VALID_ORDER**; oracle gốc vẫn kỳ vọng FAIL_AMOUNT_MISMATCH, nên test phải **báo mismatch**. Đây là mutation test thành công.
16. Bảng typed hiện tại chặn tại **DDL/ingest constraint**; muốn test lỗi parser, cần raw text staging với event_at_text, parse-safe validation và reason FAIL_INVALID_TIMESTAMP/FAIL_MISSING_TIMESTAMP trước khi cast.
17. **FAIL_SOURCE_ROW_COUNT**, vì source count được kiểm trước ID-set. Nếu expected_rows suy từ raw sau DELETE, phép kiểm có thể báo 17/17 đạt giả.
18. Primary reason theo policy là **FAIL_DUPLICATE_ORDER_ID**. Vẫn phải lưu amount format và reference maturity như các rule results độc lập, tránh che lỗi.
19. Những case ở **301–600 s** có thể đổi từ FAIL thành PASS nếu các rule khác đạt; R16=1200 s vẫn FAIL. Cần version mới và phê duyệt thay đổi, không sửa golden baseline cũ âm thầm.
20. now() khiến expected phụ thuộc thời điểm chạy, tạo test **flaky**. Freeze event_at, received_at và evaluation_as_of, đặt rule version và timezone.
21. Nếu “bản đầu” là thread được CPU xử lý trước, R14 có thể thắng R01 ngoài ý muốn. SQL dùng **row_no ORDER BY**, Java **sort row_no**, production cần source sequence và uniqueness bền vững.
22. Khi ledger/registry chốt đúng như dự đoán, R17 và R18 có thể **PASS** trong evaluation run mới; giữ old run_id, snapshot IDs, source maturity, as_of, reason và supersedes link.
23. **Không được công bố FINAL** theo hợp đồng hiện tại. Tám PASS là **staging clean candidates**. Nếu partial output được phép, cần một product contract riêng với coverage, omitted IDs và nhãn PROVISIONAL.
24. Một đáp án tốt nêu grain=(source,event_id), expected ID manifest, tracking status transition, delivered_at lag, tracking_id validity, recipient reference finalization và nguồn delivery proof độc lập. Có ít nhất PASS normal, FAIL missing tracking, FAIL duplicate event, FAIL invalid transition, FAIL late, UNKNOWN proof not final.
25. **Coverage ngữ nghĩa và mutation detection** quan trọng hơn chỉ số lượng rows. Mutation detection rate = **mutants bị assertion phát hiện / mutants được chạy có ý nghĩa**, ghi rõ loại mutations và exclusions.
26. Báo cáo cần **build/commit, fixture/version, source/ledger/registry snapshots, rule version, as_of, expected/actual theo row, mismatches, 8/8/2, 17/18 IDs, O114 missing, 1484.90 USD clean candidates, batch verdict FAIL_SOURCE_ID_SET, publication blocked**, cùng owner và triage link.

## 13. Checklist thiết kế một bộ dữ liệu mẫu có expected rõ ràng

- [ ] Xác định **chủ đề test, business consumer và rủi ro dữ liệu** cần kiểm.
- [ ] Có **grain của input, business ID, reference và output**.
- [ ] Ghi rõ **rule_id/version, schema_version, timezone và as_of**.
- [ ] Có manifest/expected population **độc lập**, không suy từ raw đã lọc.
- [ ] Có **ground truth cho accuracy** hoặc nêu rõ chưa thể xác minh.
- [ ] Có source/reference **FINAL/PROVISIONAL**, cutoff và UNKNOWN policy.
- [ ] Có **happy paths**, không chỉ các bản ghi lỗi.
- [ ] Có **negative cases** cho required fields, format, domain và consistency.
- [ ] Có **boundary** thấp/cao, inclusive/exclusive và giá trị sát biên.
- [ ] Có **duplicate key và missing ID bù nhau** để bắt count-only false PASS.
- [ ] Có **late event** và timestamp frozen để test không phụ thuộc thời gian chạy.
- [ ] Có **UNKNOWN cases** do ledger/reference chưa chốt.
- [ ] Không dùng thuật toán đang kiểm để tự sinh expected verdicts.
- [ ] Có **expected verdict + reason trên mỗi row**, không chỉ tổng counts.
- [ ] Có **expected summary và batch gate verdict** được khóa trước.
- [ ] Kiểm **PASS+FAIL+UNKNOWN = raw expected/observed population**.
- [ ] Kiểm **set membership, multiplicity, amount aggregation** bên cạnh COUNT(*).
- [ ] Giữ **all_rule_results** khi một row có nhiều nguyên nhân; primary reason theo hợp đồng.
- [ ] Có **quarantine, pending dependency, owner và SLA** cho row không đạt.
- [ ] Có kiểm thử **SQL/Java cùng fixture**, dùng decimal/time semantics nhất quán.
- [ ] Có **assert khi sai**: per-row mismatch, count mismatch và publication leak phải làm CI đỏ.
- [ ] Có **mutation tests** chứng minh assertion bắt được boundary và accuracy changes.
- [ ] Có **metamorphic tests**: biến đổi không liên quan không làm verdict thay đổi.
- [ ] Có **replay/idempotency** để không nhân business effects khi rerun.
- [ ] Dùng **synthetic data** và bảo vệ thông tin nhạy cảm trong fixture/log.
- [ ] Khi đổi policy, có **review, version, changelog và regression** cho expected.
- [ ] Không được **publish clean candidates như final** khi batch gate còn FAIL/UNKNOWN.
- [ ] Xác nhận test suite bao phủ sáu chiều **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

**Kết luận:** Một bộ dữ liệu mẫu có giá trị không phải bộ dữ liệu chỉ toàn các dòng hợp lệ, mà là một **hợp đồng kiểm chứng rõ ràng**: biết trước từng trường hợp cần PASS, FAIL hay UNKNOWN; dùng **nguồn chuẩn độc lập**, kiểm cả **grain, set ID, measure và thời gian**, đối chiếu expected/actual theo từng row và thử làm sai có chủ đích để chứng minh bộ test đủ nhạy. Khi thêm batch publication gate, quarantine và lịch sử source/rule versions, **DATA_QUALITY** có thể sử dụng SQL/Java để phát hiện bất thường thật mà không nhầm dữ liệu mẫu lỗi với lỗi của chính bài kiểm thử.
