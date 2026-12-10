# Theo dõi dữ liệu bị mất hoặc nhân lên khi nối và tổng hợp

## Mục tiêu học tập

Trong chương **Kiểm soát theo lô** thuộc module **DATA_QUALITY**, một pipeline có thể nạp đúng số dòng và các giá trị đều hợp lệ về kiểu dữ liệu, nhưng kết quả sau **JOIN** và **GROUP BY** vẫn sai. Một bản ghi biến mất vì không khớp dimension, một bản ghi khác bị nhân lên vì trùng khóa tham chiếu. Hai hiện tượng có thể **bù trừ số dòng**; phép kiểm tra đơn giản “trước JOIN bằng sau JOIN” sẽ báo đạt dù kết quả sai.

Bài học gắn với sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** của DATA_QUALITY: thực hành data profiling, đặt quy tắc và chỉ số, phát hiện bất thường, lưu bản ghi lỗi, giám sát pipeline, và kiểm soát bằng **SQL/PostgreSQL và Java 17**.

Sau bài học, người học có thể:

1. Xác định grain và quan hệ **1:1, N:1, 1:N, N:N** trước khi nối.
2. Tìm **bản ghi bị mất** do INNER JOIN, WHERE sau LEFT JOIN, sai khóa/kiểu và dimension thiếu.
3. Tìm **fanout/nhân dòng** do dimension trùng khóa, join nhiều bảng chi tiết hoặc lỗi SCD2.
4. Phân biệt **1:N hợp lệ ở line grain** với việc cộng sai measure cấp order sau JOIN.
5. Kiểm tra **coverage ID, unmatched, multi-match, excess rows, amount delta, line reconciliation, manifest** và mẫu số rõ ràng.
6. Giải thích ví dụ **8 orders** mà INNER JOIN có **8 rows** do một order mất và một order khác được nhân.
7. Thực hiện kiểm tra với **PostgreSQL** và **Java 17**, có PASS/FAIL/UNKNOWN và batch release gate.
8. Phác thảo cách xử lý orphan, duplicate, late dimension, quarantine, replay idempotent và audit.
9. Tránh cách sửa che lỗi như **DISTINCT ON, SUM(DISTINCT amount)** hoặc tự chọn MAX khi business key mâu thuẫn.

> **Nguyên tắc cốt lõi:** **Số dòng sau JOIN bằng số dòng trước JOIN không chứng minh bảo toàn dữ liệu.** Cần đối chiếu **định danh nguồn, số lần khớp theo khóa, tổng measure và population kỳ vọng** trước khi công bố.

## 1. Chốt grain và cardinality trước khi JOIN

**Grain** là đơn vị mà một hàng đại diện. Nó quyết định phép JOIN có được phép tạo thêm hàng không và measure nào có thể cộng trực tiếp.

| Bảng | Grain | Khóa dự kiến | Measure |
|---|---|---|---|
| **orders** | Một đơn hàng | order_id | order_total |
| **customer_dim_current** | Một khách hàng hiện hành | customer_id | Thuộc tính khách hàng |
| **order_lines** | Một dòng của đơn hàng | (order_id, line_no) | line_amount |
| **daily_channel_summary** | Ngày nghiệp vụ × kênh | (business_date, channel) | order_count, sales_amount |
| **customer_dim_scd2** | Một phiên bản thuộc tính khách hàng | (customer_id, valid_from, version) | Thuộc tính có hiệu lực theo thời gian |

Khi nối orders tới customer_dim_current, mỗi order được kỳ vọng có **đúng một customer row** theo data contract. Quan hệ từ fact sang dimension là **N:1**.

Khi nối orders tới order_lines, một order khớp **nhiều dòng** là hợp lệ nếu bảng kết quả ở **line grain**. Nhưng cộng nguyên cột orders.order_total trên kết quả nhiều dòng sẽ nhân tiền. Phép JOIN có thể đúng về mặt quan hệ mà phép **aggregation sai ngữ nghĩa**.

### 1.1. Đếm số match theo từng khóa nguồn

Với mỗi order o, gọi m(o) là số bản ghi dimension khớp:

\[
m(o)=\#\{d \mid d.customer\_id=o.customer\_id\}
\]

- **m=0:** unmatched; INNER JOIN sẽ mất order này.
- **m=1:** cardinality hợp lệ theo hợp đồng N:1.
- **m>1:** multiple matches; dữ liệu cấp order có nguy cơ bị nhân.
- **UNKNOWN:** reference/source chưa FINAL, chưa đủ bằng chứng để kết luận m=0 là lỗi lâu dài.

Không gọi mọi m>1 là lỗi: với **order_lines** thì nhiều match là quan hệ chi tiết hợp lệ. Phải xét **expected grain của output** và độ cộng được của measure.

### 1.2. Bảo toàn định danh và bảo toàn số tiền là hai kiểm tra riêng

\[
\{\text{source order IDs}\}\overset{?}{=}
\{\text{distinct output order IDs}\}
\]

\[
\sum_{\text{source order grain}} order\_total
\overset{?}{=}
\sum_{\text{output order grain}} order\_total
\]

Cùng số row có thể khác ID; cùng tập ID vẫn có thể chứa duplicate ID khiến SUM sai. Cần kiểm cả **set ID, multiplicity và amount**, trên cùng snapshot/timezone/currency/metric version.

### 1.3. Điều kiện đủ để một phép JOIN đáng tin

- Có một **source population** xác định độc lập với bảng kết quả.
- Nêu rõ **required vs optional dimension** và khả năng reference đến muộn.
- Kiểm tra **business key uniqueness ở đúng thời điểm hiệu lực**.
- Không lấy đường tắt DISTINCT để che row fanout hoặc làm mất số liệu.
- Đối chiếu **count, distinct IDs, unmatched IDs, duplicate matches, sums**.
- Sau cùng có **batch-level gate**, không cho consumer thấy dữ liệu chưa đạt.

## 2. Cách dữ liệu bị mất

### 2.1. INNER JOIN làm rơi unmatched

Ví dụ order O104 của customer C04 có amount 80 USD, nhưng dimension chưa có C04:

~~~text
orders: O104 (customer C04, amount 80)
    INNER JOIN customer_dim(C04)
    -> không có dòng kết quả
~~~

Nếu báo cáo cần đủ tất cả orders, đây là **mất bản ghi**. Nguyên nhân có thể là source reference chưa sync, ID mapping sai, dimension thiếu hoặc thời điểm effective-date lệch.

### 2.2. LEFT JOIN rồi lọc trong WHERE

~~~sql
-- Mẫu tham khảo; các bảng ở phần ví dụ SQL phía sau
-- không có cùng tên/cột is_active.
SELECT o.order_id, d.customer_name
FROM orders AS o
LEFT JOIN customer_dim AS d
  ON d.customer_id = o.customer_id
WHERE d.is_active = true;
~~~

Hàng unmatched có d.is_active=NULL nên bị WHERE loại bỏ. Điều kiện này biến LEFT JOIN thành phép lọc làm mất hàng unmatched.

Nếu muốn **giữ order kể cả khi không có dimension active**, đặt filter vào ON:

~~~sql
SELECT o.order_id, d.customer_name
FROM orders AS o
LEFT JOIN customer_dim AS d
  ON d.customer_id = o.customer_id
 AND d.is_active = true;
~~~

Đổi vị trí filter chỉ **giữ row fact**, không tự sửa thiếu dimension và không bảo đảm dimension duy nhất.

### 2.3. Khóa và thời gian không đồng nhất

- customer_id "0007" khác "7"; không tự loại leading zeros nếu có ý nghĩa nghiệp vụ.
- Fact theo event time nhưng dimension theo current state thay vì **phiên bản tại event_at**.
- Timestamp dùng timezone khác nhau; order gần nửa đêm có thể JOIN nhầm version.
- NULL join key không bằng NULL theo phép bằng SQL thông thường; không gán tất cả NULL vào cùng khách hàng giả.
- Customer reference đến sau order; cần chờ watermark/manifest rồi mới phân loại orphan bền vững.
- JOIN bằng name/email gây ambiguity; nên dùng stable business key được chuẩn hóa có version.

**Nếu reference chưa đủ dữ liệu, trả UNKNOWN_REFERENCE_LAG** và chặn công bố theo policy; không âm thầm xóa unmatched khỏi mẫu số.

## 3. Cách dữ liệu bị nhân

### 3.1. Trùng customer business key

~~~text
orders: O103 -> C03 -> order_total=150

customer_dim:
  dim_row_id 3: C03, customer_name=An-A
  dim_row_id 4: C03, customer_name=An-B

JOIN:
  O103 x row 3 = 150
  O103 x row 4 = 150

=> 2 rows; naive SUM(order_total)=300
~~~

Nếu mỗi customer phải có đúng một bản ghi hiện hành, hai row này vi phạm uniqueness. Không dùng MIN/MAX/FIRST để chọn một record khi chưa có version hoặc source authority xác nhận record thắng.

### 3.2. Nối 1:N hợp lệ nhưng SUM nhầm grain

Order O107 có ba order_lines, mỗi line 100 USD và order_total 300 USD:

~~~text
orders: O107 total=300
lines: (O107,1)=100, (O107,2)=100, (O107,3)=100

orders JOIN lines:
  row 1 order_total=300 line_amount=100
  row 2 order_total=300 line_amount=100
  row 3 order_total=300 line_amount=100
~~~

**SUM(line_amount)=300** đúng ở line grain. **SUM(order_total)=900** sai nếu mục tiêu là total của đơn hàng.

### 3.3. Nhiều bảng một-nhiều tạo tích nhân

Một order có ba line items và hai promotions. Nếu JOIN cả hai vào order mà không có allocation rule, có thể tạo **3 × 2 = 6 rows** cho một order. Cộng nguyên order_total hoặc line_amount có thể nhân sai.

Nếu phân bổ doanh thu theo promotion/category, phải có **allocation weights** đã được duyệt; không thể để SQL tự quyết định mỗi row nhận toàn bộ amount.

### 3.4. SCD Type 2: nhiều version không tự là duplicate

Một customer có thể có nhiều phiên bản thuộc tính theo thời gian. Nếu JOIN chỉ bằng customer_id thì một order lịch sử khớp nhiều version.

Mẫu logic tham khảo (không chạy với bảng tạm đơn giản ở phần sau):

~~~sql
SELECT o.order_id, d.customer_tier
FROM orders AS o
LEFT JOIN customer_dim_scd2 AS d
  ON d.customer_id = o.customer_id
 AND o.event_at >= d.valid_from
 AND (
       d.valid_to IS NULL
       OR o.event_at < d.valid_to
     );
~~~

Dùng khoảng hiệu lực **[valid_from, valid_to)** và kiểm tra mỗi order chỉ khớp **tối đa một version**. Nếu hai khoảng hiệu lực chồng lấn, vẫn có fanout; nếu có gap, có unmatched. **is_current=true** không thay cho temporal JOIN khi báo cáo lịch sử.


## 4. Chỉ số kiểm soát mất và nhân bản ghi

Định nghĩa trên **một batch đã được chốt**:

- **N_source:** số order IDs duy nhất ở đầu nguồn, đủ điều kiện theo metric contract.
- **m(o):** số dimension rows khớp order o tại thời điểm hiệu lực.
- **N_matched:** số order có m(o) ≥ 1.
- **N_unmatched:** số order có m(o) = 0.
- **N_multi:** số order có m(o) > 1.
- **E_fanout:** tổng số matches vượt mức một trên mỗi order.
- **R_inner:** tổng số rows sau INNER JOIN.
- **R_left:** tổng số rows sau LEFT JOIN.
- **A_source:** SUM(order_total) trên đúng order grain.
- **A_inner/A_left:** SUM(order_total) trên rows của từng JOIN, chưa khử fanout.

Các bất biến:

\[
N_{\mathrm{source}}=N_{\mathrm{matched}}+N_{\mathrm{unmatched}}
\]

\[
E_{\mathrm{fanout}}=\sum_o\max(m(o)-1,0)
\]

\[
R_{\mathrm{inner}}=N_{\mathrm{source}}-
N_{\mathrm{unmatched}}+E_{\mathrm{fanout}}
\]

\[
R_{\mathrm{left}}=N_{\mathrm{source}}+E_{\mathrm{fanout}}
\]

Vì vậy **R_inner = N_source không đủ chứng minh PASS**: khi một order mất và một order bị nhân thêm đúng một hàng, hai lỗi bù trừ.

| Metric | Công thức | Câu hỏi trả lời |
|---|---|---|
| **KEY_MATCH_COVERAGE** | N_matched / N_source | Bao nhiêu order có customer dimension |
| **UNMATCHED_ORDER_RATE** | N_unmatched / N_source | Tỷ lệ order sẽ mất nếu INNER |
| **MULTI_MATCH_ORDER_RATE** | N_multi / N_source | Tỷ lệ order bị multiple matches |
| **FANOUT_EXCESS_ROWS** | E_fanout | Có bao nhiêu matches thừa |
| **INNER_ROW_DELTA** | R_inner − N_source | Dấu hiệu tổng dòng, có thể bằng 0 giả |
| **INNER_ORDER_ID_COVERAGE** | COUNT DISTINCT output IDs / N_source | Mất định danh nguồn không? |
| **LEFT_ROW_EXPANSION** | R_left / N_source | LEFT JOIN tạo bao nhiêu rows |
| **INNER_AMOUNT_DELTA** | A_inner − A_source | SUM(order_total) bị sai bao nhiêu |
| **LEFT_AMOUNT_DELTA** | A_left − A_source | SUM sau LEFT có bị nhân không |
| **LINE_TOTAL_RECONCILIATION** | SUM(line_amount) − A_source | Line data có cân với order source |
| **NAIVE_ORDER_TOTAL_OVERCOUNT** | SUM(order_total sau line JOIN) − A_source | Mức nhân measure sai grain |
| **SOURCE_MANIFEST_COVERAGE** | Observed source IDs / manifest expected IDs | Đã có đủ input chưa |
| **UNKNOWN_REFERENCE_RATE** | Source IDs chưa xác minh / expected IDs | Tránh coi reference trễ là lỗi bền vững |

**Lưu tử số, mẫu số và trạng thái cùng tỷ lệ.** Nếu N_source=0, không chia cho 0 và không mặc định tỷ lệ 100%; có thể là tập rỗng hợp lệ hoặc lô không đến theo manifest.

### 4.1. Bản kiểm kê từng ID quan trọng hơn một tổng duy nhất

Mỗi order nên có một dấu vết chẩn đoán:

~~~text
source_batch_id / source_snapshot_id / order_id
customer_id / fact_event_time / source_amount
expected_customer_matches / actual_customer_matches
inner_join_occurrences / left_join_occurrences
line_count / line_amount_sum / order_vs_lines_delta
reason_codes / severity / evaluated_at / rule_version
~~~

Nếu chỉ lưu R_inner mà không lưu **order_id mất** hoặc **order_id được nhân**, sau này rất khó tìm nguồn lỗi và replay có kiểm soát.

### 4.2. Phân loại PASS/FAIL/UNKNOWN

- **PASS_JOIN_CARDINALITY:** nguồn đã FINAL và mỗi order có đúng một customer match.
- **FAIL_UNMATCHED_CUSTOMER:** customer bắt buộc đã xác minh không có dimension tương ứng.
- **FAIL_MULTIPLE_CUSTOMER_ROWS:** một order khớp nhiều current dimension rows trái contract.
- **FAIL_ORDER_TOTAL_RECONCILIATION:** tổng order-level bị mất hoặc nhân so nguồn.
- **FAIL_LINE_TOTAL_RECONCILIATION:** dòng chi tiết thiếu, trùng hoặc tổng không cân.
- **UNKNOWN_REFERENCE_LAG:** dimension chưa FINAL và có thể sẽ đến muộn.
- **UNKNOWN_SOURCE_POPULATION:** manifest/partition chưa đủ để biết N_source.
- **BLOCKED_BATCH:** một hoặc nhiều điều kiện bắt buộc chưa đạt, không publish.

Một order có thể có **nhiều reason codes**. Có thể chọn một primary reason cho alert nhưng phải giữ đầy đủ lỗi trong audit.

## 5. Ví dụ xuyên suốt: tám đơn hàng, một mất và một bị nhân

### 5.1. Source fact đã đối soát với manifest

Batch **B-20261120-01** gồm tám order đã PAID, currency USD. Hợp đồng giả định **order_id là khóa duy nhất**, mỗi order có đúng một customer_id và source total độc lập đã được xác nhận:

| order_id | customer_id | order_total (USD) |
|---|---|---:|
| O101 | C01 | 100 |
| O102 | C02 | 200 |
| **O103** | **C03** | **150** |
| **O104** | **C04** | **80** |
| O105 | C05 | 120 |
| O106 | C06 | 50 |
| O107 | C07 | 300 |
| O108 | C08 | 40 |
| **Tổng** | | **1.040** |

\[
A_{\mathrm{source}}=
100+200+150+80+120+50+300+40
=\mathbf{1.040\ USD}
\]

**Customer_id không phải khóa duy nhất của order**: một customer có thể mua nhiều lần. Việc đặt PRIMARY KEY lên customer_id trong fact sẽ gây mất order hợp lệ.

### 5.2. Dimension có một khóa thừa và một khóa thiếu

| dim_row_id | customer_id | customer_name | Tình trạng |
|---:|---|---|---|
| 1 | C01 | Lan | Một match |
| 2 | C02 | Minh | Một match |
| **3** | **C03** | **An-A** | **Duplicate business key** |
| **4** | **C03** | **An-B** | **Duplicate business key** |
| 5 | C05 | Hoa | Một match |
| 6 | C06 | Bình | Một match |
| 7 | C07 | Quân | Một match |
| 8 | C08 | Vy | Một match |

**C04 vắng mặt.** C03 có hai phiên bản đều được coi là current, chưa có nguồn thẩm quyền xác định bản đúng. Vì hợp đồng đòi **một customer row đang hiệu lực**, C03 có **hai matches trái contract**.

Bảng dimension có **8 rows, chỉ 7 distinct customer IDs**; nhìn một con số row count là không đủ để xác nhận uniqueness hay referential coverage.

### 5.3. Kết quả INNER JOIN: tám row nhưng sai cả ID lẫn tiền

| Order | m(o) | INNER output rows | SUM(order_total) sau JOIN |
|---|---:|---:|---:|
| O101 | 1 | 1 | 100 |
| O102 | 1 | 1 | 200 |
| **O103** | **2** | **2** | **300** thay vì 150 |
| **O104** | **0** | **0** | **0** thay vì 80 |
| O105 | 1 | 1 | 120 |
| O106 | 1 | 1 | 50 |
| O107 | 1 | 1 | 300 |
| O108 | 1 | 1 | 40 |
| **Tổng** | | **8** | **1.110** |

~~~text
Source order rows           8
INNER JOIN rows             8  <-- COUNT(*) tưởng như không đổi
Distinct inner order_ids    7  <-- O104 bị mất
Unmatched source orders     1
Multi-matched source orders 1  <-- O103 bị nhân
Fanout excess               1

Source amount               1040 USD
SUM after INNER JOIN        1110 USD
Delta                       +70 USD
~~~

\[
A_{\mathrm{inner}}=
A_{\mathrm{source}}-\underbrace{80}_{O104\ \mathrm{mất}}
+\underbrace{150}_{O103\ \mathrm{nhân}}
=\mathbf{1.110}
\]

\[
\Delta_{\mathrm{inner}}=1.110-1.040=\mathbf{+70\ USD}
\]

**Số row sau INNER bằng source vì một mất và một nhân bù nhau.** Điều đó không ngăn được lỗi SUM.

### 5.4. LEFT JOIN giữ đủ ID nhưng vẫn tạo fanout

LEFT JOIN xuất O104 với các cột dimension NULL và vẫn xuất O103 thành hai rows.

~~~text
LEFT JOIN output rows        = 9
Distinct output order_ids    = 8
Unmatched O104               = 1
Fanout extra O103            = 1
SUM(order_total) after LEFT  = 1190 USD
Source SUM                   = 1040 USD
Inflation                    = +150 USD
~~~

\[
A_{\mathrm{left}}=A_{\mathrm{source}}+150=\mathbf{1.190\ USD}
\]

Đổi INNER thành LEFT chỉ giúp **không đánh mất order_id**, không khắc phục customer duplicate và không bảo đảm SUM(order_total) đúng.

### 5.5. Tỷ lệ đúng theo population đầu nguồn

~~~text
Matched unique source IDs      7/8 = 87.50%
Unmatched source IDs           1/8 = 12.50%
Multi-matched source IDs       1/8 = 12.50%
Fanout excess rows             1
INNER row ratio                8/8 = 1.000
LEFT row ratio                 9/8 = 1.125
~~~

**INNER row ratio=1,000 không phải dấu hiệu PASS** khi source ID coverage chỉ đạt 87,50%.

### 5.6. Order lines: thêm 12 rows hợp lệ, nhưng không được nhân order_total

| order_id | line_amount values | Số lines | SUM(line_amount) | order_total |
|---|---|---:|---:|---:|
| O101 | 60, 40 | 2 | 100 | 100 |
| O102 | 200 | 1 | 200 | 200 |
| O103 | 70, 80 | 2 | 150 | 150 |
| O104 | 80 | 1 | 80 | 80 |
| O105 | 120 | 1 | 120 | 120 |
| O106 | 50 | 1 | 50 | 50 |
| O107 | 100, 100, 100 | 3 | 300 | 300 |
| O108 | 40 | 1 | 40 | 40 |
| **Tổng** | | **12** | **1.040** | **1.040** |

Đây là **JOIN 1:N hợp lệ** khi tạo bảng line-level. Tổng **line_amount = 1.040 USD** là đúng.

Nếu chạy JOIN orders → lines và tính **SUM(o.order_total)** thì:

~~~text
O101: 2 x 100 = 200
O102: 1 x 200 = 200
O103: 2 x 150 = 300
O104: 1 x  80 =  80
O105: 1 x 120 = 120
O106: 1 x  50 =  50
O107: 3 x 300 = 900
O108: 1 x  40 =  40
-------------------
SUM(order_total after line JOIN) = 1890 USD
SUM(order_total at source grain)  = 1040 USD
Overcount                        = +850 USD
~~~

**SUM(DISTINCT order_total) không phải cách sửa.** Nếu hai order khác nhau cùng có tổng 100 USD, SUM(DISTINCT) chỉ cộng 100 một lần, làm thiếu tiền. Cần **tổng hợp ở order grain trước JOIN** hoặc cộng **line_amount** đúng grain.

### 5.7. Các gate cấp batch của ví dụ

Hợp đồng:

- Manifest chốt **8 source order IDs** và **1.040 USD** theo nguồn thẩm quyền.
- Một order có **đúng một customer dimension match** (N:1 bắt buộc).
- Không có order_lines lạc nguồn, các line sums bằng order_total.
- Báo cáo cuối theo **order grain**, không được mất ID hoặc nhân amount.
- Bất kỳ unmatched/duplicate dimension chưa giải quyết → **không publish batch**.

~~~text
SOURCE_MANIFEST                 PASS (8 orders, 1040 USD)
CUSTOMER_MATCH                 FAIL (O104 m=0)
CUSTOMER_CARDINALITY           FAIL (O103 m=2)
ORDER_LINES_RECONCILIATION     PASS (12 lines, 1040 USD)
INNER_ORDER_TOTAL_CHECK        FAIL (+70 USD)
LEFT_ORDER_TOTAL_CHECK         FAIL (+150 USD)
NAIVE_LINE_JOIN_TOTAL_CHECK    FAIL (+850 USD)

FINAL_BATCH_VERDICT            FAIL_CUSTOMER_CARDINALITY
PUBLICATION                    BLOCKED
~~~

Giữ bảng JOIN chưa đạt trong **diagnostic staging** để tìm nguyên nhân; không công bố như nguồn báo cáo chính thức.


## 6. PostgreSQL: kiểm tra fanout và đối soát theo từng khóa

Các truy vấn dưới đây dùng **PostgreSQL** và **bảng/view tạm**, thực hiện theo thứ tự trong cùng phiên. Dataset cố ý có C03 trùng ở dimension và C04 vắng mặt. Không sửa dữ liệu production.

### 6.1. Tạo fact, dimension, order lines và manifest

~~~sql
CREATE TEMP TABLE dq_orders (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text NOT NULL,
    order_total numeric(12,2) NOT NULL CHECK (order_total >= 0),
    PRIMARY KEY (batch_id, order_id)
);

INSERT INTO dq_orders VALUES
('B-20261120-01', 'O101', 'C01', 100.00),
('B-20261120-01', 'O102', 'C02', 200.00),
('B-20261120-01', 'O103', 'C03', 150.00),
('B-20261120-01', 'O104', 'C04',  80.00),
('B-20261120-01', 'O105', 'C05', 120.00),
('B-20261120-01', 'O106', 'C06',  50.00),
('B-20261120-01', 'O107', 'C07', 300.00),
('B-20261120-01', 'O108', 'C08',  40.00);

CREATE TEMP TABLE dq_customer_dim_current (
    dim_row_id integer PRIMARY KEY,
    customer_id text NOT NULL,
    customer_name text NOT NULL
);

INSERT INTO dq_customer_dim_current VALUES
(1, 'C01', 'Lan'),
(2, 'C02', 'Minh'),
(3, 'C03', 'An-A'),
(4, 'C03', 'An-B'),
(5, 'C05', 'Hoa'),
(6, 'C06', 'Binh'),
(7, 'C07', 'Quan'),
(8, 'C08', 'Vy');

CREATE TEMP TABLE dq_order_lines (
    batch_id text NOT NULL,
    order_id text NOT NULL,
    line_no integer NOT NULL,
    line_amount numeric(12,2) NOT NULL CHECK (line_amount >= 0),
    PRIMARY KEY (batch_id, order_id, line_no)
);

INSERT INTO dq_order_lines VALUES
('B-20261120-01', 'O101', 1,  60.00),
('B-20261120-01', 'O101', 2,  40.00),
('B-20261120-01', 'O102', 1, 200.00),
('B-20261120-01', 'O103', 1,  70.00),
('B-20261120-01', 'O103', 2,  80.00),
('B-20261120-01', 'O104', 1,  80.00),
('B-20261120-01', 'O105', 1, 120.00),
('B-20261120-01', 'O106', 1,  50.00),
('B-20261120-01', 'O107', 1, 100.00),
('B-20261120-01', 'O107', 2, 100.00),
('B-20261120-01', 'O107', 3, 100.00),
('B-20261120-01', 'O108', 1,  40.00);

-- Trong thực tế manifest phải được cấp độc lập bởi nguồn.
CREATE TEMP TABLE dq_batch_manifest (
    batch_id text PRIMARY KEY,
    expected_orders integer NOT NULL CHECK (expected_orders >= 0),
    expected_amount numeric(14,2) NOT NULL,
    expected_lines integer NOT NULL CHECK (expected_lines >= 0),
    is_final boolean NOT NULL,
    reference_final boolean NOT NULL
);

INSERT INTO dq_batch_manifest VALUES
('B-20261120-01', 8, 1040.00, 12, true, true);
~~~

**Lưu ý khóa:** PRIMARY KEY trên bảng fact minh họa grain đã được chuẩn hóa; raw staging trước đó vẫn phải kiểm duplicate source order_id và ghi lý do reject. Bảng dimension cố ý **không UNIQUE(customer_id)** để tạo tình huống fanout.

**Lưu ý manifest:** Các số 8 orders, 1.040 USD, 12 lines được giả định nguồn độc lập đã đối soát. Nếu tự SELECT count từ bảng đích làm expected population, sẽ không phát hiện được batch đã mất dữ liệu ngay từ trước bước JOIN.

### 6.2. Profiling ở từng nguồn trước khi nối

~~~sql
SELECT
    batch_id,
    count(*) AS source_order_rows,
    count(DISTINCT order_id) AS distinct_source_orders,
    sum(order_total) AS source_amount
FROM dq_orders
GROUP BY batch_id;

SELECT
    count(*) AS dimension_rows,
    count(DISTINCT customer_id) AS dimension_distinct_ids
FROM dq_customer_dim_current;

SELECT customer_id, count(*) AS dimension_key_rows
FROM dq_customer_dim_current
GROUP BY customer_id
HAVING count(*) <> 1
ORDER BY customer_id;
~~~

Kỳ vọng:

~~~text
Source: 8 rows / 8 distinct IDs / 1040.00 USD
Dimension: 8 rows / 7 distinct customer IDs
Trùng key: C03 có 2 dòng
~~~

Chỉ nhìn dimension không thể phát hiện C04 bị thiếu, vì C04 **không có mặt** trong chính dimension. Phải xét **toàn bộ khóa đang được fact tham chiếu**.

### 6.3. Đếm matches theo đúng từng order nguồn

~~~sql
CREATE TEMP VIEW dq_customer_matches AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    count(d.dim_row_id)::integer AS match_count
FROM dq_orders AS o
LEFT JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id
GROUP BY
    o.batch_id, o.order_id,
    o.customer_id, o.order_total;
~~~

**Vì sao COUNT(d.dim_row_id) mà không COUNT(*)?** Với LEFT JOIN, order không tìm được dimension vẫn tạo một row có các cột d NULL. COUNT(*) sẽ thành **1**, che mất lỗi. COUNT(d.dim_row_id) đúng là **0**.

~~~sql
SELECT
    order_id,
    customer_id,
    order_total,
    match_count,
    CASE
        WHEN match_count = 0
            THEN 'FAIL_UNMATCHED_CUSTOMER'
        WHEN match_count > 1
            THEN 'FAIL_MULTIPLE_CUSTOMER_ROWS'
        ELSE 'PASS_CARDINALITY'
    END AS cardinality_verdict
FROM dq_customer_matches
ORDER BY order_id;
~~~

Kết quả:

~~~text
O103 -> C03 -> m=2 -> FAIL_MULTIPLE_CUSTOMER_ROWS
O104 -> C04 -> m=0 -> FAIL_UNMATCHED_CUSTOMER
Các orders khác -> m=1 -> PASS_CARDINALITY
~~~

Trong fixture, reference đã FINAL. Khi reference còn có thể đến trễ, m=0 phải gắn **UNKNOWN_REFERENCE_LAG** tới khi đủ điều kiện kết luận.

### 6.4. Đo coverage, fanout và dự đoán row counts

~~~sql
SELECT
    batch_id,
    count(*) AS source_order_ids,
    count(*) FILTER (
        WHERE match_count >= 1
    ) AS matched_order_ids,
    count(*) FILTER (
        WHERE match_count = 0
    ) AS unmatched_order_ids,
    count(*) FILTER (
        WHERE match_count > 1
    ) AS multi_matched_order_ids,
    sum(
        greatest(match_count - 1, 0)
    ) AS fanout_excess_rows,
    sum(match_count) AS expected_inner_rows,
    sum(greatest(1, match_count)) AS expected_left_rows,
    round(
        100.0 * count(*) FILTER (
            WHERE match_count >= 1
        ) / nullif(count(*), 0), 2
    ) AS matched_key_coverage_pct
FROM dq_customer_matches
GROUP BY batch_id;
~~~

Kỳ vọng:

~~~text
source_order_ids        = 8
matched_order_ids       = 7
unmatched_order_ids     = 1
multi_matched_order_ids = 1
fanout_excess_rows      = 1
expected_inner_rows     = 8
expected_left_rows      = 9
matched_key_coverage_pct= 87.50
~~~

Cột expected_inner_rows là số hàng tính từ match counts, **không phải số dòng manifest đầu nguồn**.

### 6.5. Đối chiếu INNER JOIN và LEFT JOIN

~~~sql
CREATE TEMP VIEW dq_inner_customer_join AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    d.dim_row_id,
    d.customer_name
FROM dq_orders AS o
JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id;

CREATE TEMP VIEW dq_left_customer_join AS
SELECT
    o.batch_id,
    o.order_id,
    o.customer_id,
    o.order_total,
    d.dim_row_id,
    d.customer_name
FROM dq_orders AS o
LEFT JOIN dq_customer_dim_current AS d
  ON d.customer_id = o.customer_id;
~~~

~~~sql
SELECT
    'SOURCE' AS stage,
    count(*) AS row_count,
    count(DISTINCT order_id) AS distinct_orders,
    sum(order_total) AS total_amount
FROM dq_orders
UNION ALL
SELECT 'INNER_JOIN',
       count(*),
       count(DISTINCT order_id),
       sum(order_total)
FROM dq_inner_customer_join
UNION ALL
SELECT 'LEFT_JOIN',
       count(*),
       count(DISTINCT order_id),
       sum(order_total)
FROM dq_left_customer_join;
~~~

| Stage | row_count | distinct_orders | total_amount |
|---|---:|---:|---:|
| **SOURCE** | **8** | **8** | **1.040** |
| **INNER_JOIN** | **8** | **7** | **1.110** |
| **LEFT_JOIN** | **9** | **8** | **1.190** |

**Chỉ so COUNT(*) của SOURCE và INNER_JOIN sẽ cho false PASS.** COUNT DISTINCT order_id trong phép nối giúp đo coverage ID, nhưng không có nghĩa đã kiểm soát được SUM và fanout.

### 6.6. Truy vết chính xác bản ghi bị mất và bị nhân

~~~sql
-- ID có ở source nhưng vắng trong INNER: O104.
SELECT o.order_id, o.customer_id, o.order_total
FROM dq_orders AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_inner_customer_join AS j
    WHERE j.batch_id = o.batch_id
      AND j.order_id = o.order_id
);

-- ID xuất hiện nhiều hơn một lần sau INNER: O103.
SELECT
    batch_id,
    order_id,
    count(*) AS joined_occurrences
FROM dq_inner_customer_join
GROUP BY batch_id, order_id
HAVING count(*) > 1;

-- Hàng LEFT JOIN có dimension NULL: O104.
SELECT order_id, customer_id, order_total
FROM dq_left_customer_join
WHERE dim_row_id IS NULL;
~~~

Ghi **order_id, batch_id, source snapshot, reason code và match_count** vào báo cáo DQ giúp sửa đúng phạm vi. Một batch tài chính có bất biến bắt buộc vẫn phải BLOCKED dù chỉ vài order có vấn đề.


### 6.7. JOIN 1:N với lines: phân biệt đúng grain và sai measure

~~~sql
SELECT
    o.batch_id,
    count(*) AS joined_line_rows,
    sum(l.line_amount) AS sum_line_amount,
    sum(o.order_total) AS naive_sum_order_total
FROM dq_orders AS o
JOIN dq_order_lines AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id
GROUP BY o.batch_id;
~~~

Kỳ vọng:

~~~text
joined_line_rows     = 12
sum_line_amount      = 1040.00
naive_sum_order_total= 1890.00
~~~

**Mười hai dòng sau JOIN không tự sai**: đó là mười hai order_lines hợp lệ. Sai lầm là SUM cột **order_total** vốn có grain một order trên một tập đã trở thành **một row mỗi order line**.

### 6.8. Tổng hợp lines về đúng order grain

~~~sql
CREATE TEMP VIEW dq_order_line_audit AS
WITH lines_per_order AS (
    SELECT
        batch_id,
        order_id,
        count(*) AS line_count,
        sum(line_amount) AS line_amount_total
    FROM dq_order_lines
    GROUP BY batch_id, order_id
)
SELECT
    o.batch_id,
    o.order_id,
    o.order_total,
    coalesce(l.line_count, 0) AS line_count,
    l.line_amount_total,
    CASE
        WHEN l.order_id IS NULL
            THEN 'FAIL_MISSING_LINES'
        WHEN l.line_amount_total <> o.order_total
            THEN 'FAIL_LINE_SUM'
        ELSE 'PASS_LINE_RECONCILIATION'
    END AS line_verdict
FROM dq_orders AS o
LEFT JOIN lines_per_order AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id;
~~~

~~~sql
SELECT
    batch_id,
    count(*) AS order_count,
    count(*) FILTER (
        WHERE line_verdict <> 'PASS_LINE_RECONCILIATION'
    ) AS invalid_line_orders,
    sum(order_total) AS source_total,
    sum(line_amount_total) AS line_total
FROM dq_order_line_audit
GROUP BY batch_id;
~~~

Kỳ vọng:

~~~text
order_count        = 8
invalid_line_orders= 0
source_total       = 1040.00
line_total         = 1040.00
~~~

Một order không có lines trả **FAIL_MISSING_LINES**, không tự biến NULL thành zero khi hợp đồng yêu cầu ít nhất một line.

### 6.9. Phát hiện orphan lines

View trước bắt đầu từ orders, vì vậy một order_line tham chiếu tới order không tồn tại **có thể bị bỏ khỏi view**. Cần kiểm từ phía lines:

~~~sql
SELECT
    l.batch_id,
    l.order_id,
    count(*) AS orphan_line_rows
FROM dq_order_lines AS l
LEFT JOIN dq_orders AS o
  ON o.batch_id = l.batch_id
 AND o.order_id = l.order_id
WHERE o.order_id IS NULL
GROUP BY l.batch_id, l.order_id;
~~~

Kỳ vọng **0 dòng**. Không được lọc bỏ orphan rồi chỉ kiểm những lines còn tồn tại trong JOIN, vì như vậy có thể che mất lỗi completeness/uniqueness.

### 6.10. Mẫu pre-aggregation an toàn và một bẫy DISTINCT

~~~sql
WITH line_totals AS (
    SELECT
        batch_id,
        order_id,
        sum(line_amount) AS line_total
    FROM dq_order_lines
    GROUP BY batch_id, order_id
)
SELECT
    o.order_id,
    o.order_total,
    l.line_total
FROM dq_orders AS o
LEFT JOIN line_totals AS l
  ON l.batch_id = o.batch_id
 AND l.order_id = o.order_id
ORDER BY o.order_id;
~~~

Bảng line_totals có tối đa **một hàng/order**, nên JOIN không làm nhân source amount. Tuy nhiên vẫn cần kiểm tra **line_total = order_total** trên từng order; chỉ tránh nhân dòng chưa chứng minh dữ liệu chi tiết đúng.

Nếu muốn không làm nhân rows khi tìm dimension, một phép biến đổi chỉ lấy các customer key **đã được xác nhận duy nhất** là:

~~~sql
WITH unique_customers AS (
    SELECT
        customer_id,
        min(customer_name) AS customer_name
    FROM dq_customer_dim_current
    GROUP BY customer_id
    HAVING count(*) = 1
)
SELECT
    o.order_id,
    o.order_total,
    d.customer_name
FROM dq_orders AS o
LEFT JOIN unique_customers AS d
  ON d.customer_id = o.customer_id
ORDER BY o.order_id;
~~~

MIN ở đây không chọn giữa hai bản C03 vì chỉ xét nhóm có **COUNT(*)=1**. C03 và C04 vẫn không có dimension hợp lệ. Bảng đầu ra giữ **8 orders, 1.040 USD**, nhưng **batch vẫn BLOCKED**; đây chỉ là một **diagnostic candidate**, không phải sửa xong lỗi dữ liệu.

**Không dùng SUM(DISTINCT order_total)** để chữa fanout. Nếu có hai orders khác nhau cùng amount=100 USD, SUM(DISTINCT amount) chỉ cộng 100 thay vì 200. Identity của một giao dịch là **order_id**, không phải số tiền.

### 6.11. Batch gate: kiểm tra nguồn, lines, dimension và phép nối

Một kết quả JOIN không được publish chỉ vì một chỉ số trông hợp lý. Bảng manifest độc lập là nguồn kỳ vọng, còn **quality gate** đưa các chỉ số vào một quyết định nhất quán.

~~~sql
CREATE TEMP VIEW dq_batch_gate AS
WITH source_summary AS (
    SELECT
        batch_id,
        count(*) AS source_orders,
        sum(order_total) AS source_amount
    FROM dq_orders
    GROUP BY batch_id
),
match_summary AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE match_count = 0
        ) AS unmatched_orders,
        count(*) FILTER (
            WHERE match_count > 1
        ) AS multi_match_orders,
        sum(
            greatest(match_count - 1, 0)
        ) AS fanout_excess
    FROM dq_customer_matches
    GROUP BY batch_id
),
inner_summary AS (
    SELECT
        batch_id,
        count(*) AS inner_rows,
        count(DISTINCT order_id) AS inner_distinct_orders,
        sum(order_total) AS inner_amount
    FROM dq_inner_customer_join
    GROUP BY batch_id
),
left_summary AS (
    SELECT
        batch_id,
        count(*) AS left_rows,
        count(DISTINCT order_id) AS left_distinct_orders,
        sum(order_total) AS left_amount
    FROM dq_left_customer_join
    GROUP BY batch_id
),
lines_summary AS (
    SELECT
        batch_id,
        count(*) AS line_rows,
        sum(line_amount) AS line_amount
    FROM dq_order_lines
    GROUP BY batch_id
),
line_issues AS (
    SELECT
        batch_id,
        count(*) FILTER (
            WHERE line_verdict <> 'PASS_LINE_RECONCILIATION'
        ) AS invalid_line_orders
    FROM dq_order_line_audit
    GROUP BY batch_id
),
orphan_lines AS (
    SELECT
        l.batch_id,
        count(*) AS orphan_line_rows
    FROM dq_order_lines AS l
    LEFT JOIN dq_orders AS o
      ON o.batch_id = l.batch_id
     AND o.order_id = l.order_id
    WHERE o.order_id IS NULL
    GROUP BY l.batch_id
)
SELECT
    m.batch_id,
    m.expected_orders,
    coalesce(s.source_orders, 0) AS source_orders,
    m.expected_amount,
    coalesce(s.source_amount, 0) AS source_amount,
    m.expected_lines,
    coalesce(li.line_rows, 0) AS line_rows,
    coalesce(li.line_amount, 0) AS line_amount,
    coalesce(mm.unmatched_orders, 0) AS unmatched_orders,
    coalesce(mm.multi_match_orders, 0) AS multi_match_orders,
    coalesce(mm.fanout_excess, 0) AS fanout_excess,
    coalesce(i.inner_rows, 0) AS inner_rows,
    coalesce(i.inner_distinct_orders, 0) AS inner_distinct_orders,
    coalesce(i.inner_amount, 0) AS inner_amount,
    coalesce(l.left_rows, 0) AS left_rows,
    coalesce(l.left_distinct_orders, 0) AS left_distinct_orders,
    coalesce(l.left_amount, 0) AS left_amount,
    CASE
        WHEN m.is_final IS NOT TRUE
          OR m.reference_final IS NOT TRUE
            THEN 'UNKNOWN_NOT_FINAL'
        WHEN coalesce(s.source_orders, 0) <> m.expected_orders
          OR coalesce(s.source_amount, 0) <> m.expected_amount
            THEN 'FAIL_SOURCE_MANIFEST'
        WHEN coalesce(li.line_rows, 0) <> m.expected_lines
          OR coalesce(li.line_amount, 0) <> m.expected_amount
          OR coalesce(v.invalid_line_orders, 0) > 0
          OR coalesce(ol.orphan_line_rows, 0) > 0
            THEN 'FAIL_LINE_RECONCILIATION'
        WHEN coalesce(mm.unmatched_orders, 0) > 0
          OR coalesce(mm.multi_match_orders, 0) > 0
            THEN 'FAIL_CUSTOMER_CARDINALITY'
        WHEN coalesce(i.inner_rows, 0) <> m.expected_orders
          OR coalesce(i.inner_distinct_orders, 0) <> m.expected_orders
          OR coalesce(i.inner_amount, 0) <> m.expected_amount
            THEN 'FAIL_JOIN_RECONCILIATION'
        ELSE 'PASS_RELEASE'
    END AS batch_verdict
FROM dq_batch_manifest AS m
LEFT JOIN source_summary AS s
  ON s.batch_id = m.batch_id
LEFT JOIN match_summary AS mm
  ON mm.batch_id = m.batch_id
LEFT JOIN inner_summary AS i
  ON i.batch_id = m.batch_id
LEFT JOIN left_summary AS l
  ON l.batch_id = m.batch_id
LEFT JOIN lines_summary AS li
  ON li.batch_id = m.batch_id
LEFT JOIN line_issues AS v
  ON v.batch_id = m.batch_id
LEFT JOIN orphan_lines AS ol
  ON ol.batch_id = m.batch_id;
~~~

~~~sql
SELECT
    batch_id,
    expected_orders,
    source_orders,
    expected_amount,
    source_amount,
    line_rows,
    line_amount,
    unmatched_orders,
    multi_match_orders,
    fanout_excess,
    inner_rows,
    inner_distinct_orders,
    inner_amount,
    left_rows,
    left_distinct_orders,
    left_amount,
    batch_verdict
FROM dq_batch_gate;
~~~

Kỳ vọng:

~~~text
source_orders=8, source_amount=1040.00
line_rows=12, line_amount=1040.00
unmatched_orders=1, multi_match_orders=1, fanout_excess=1
inner_rows=8, inner_distinct_orders=7, inner_amount=1110.00
left_rows=9, left_distinct_orders=8, left_amount=1190.00

batch_verdict=FAIL_CUSTOMER_CARDINALITY
~~~

**Ý nghĩa thứ tự gate:** Nếu nguồn hoặc manifest chưa đủ, không có cơ sở kết luận phép JOIN tốt. Nếu line reconciliation lỗi, cần xử lý phần đó. Nếu customer cardinality lỗi, phải dừng publish dù count của INNER có thể vẫn bằng 8.

Trong hệ thống thực, nên lưu **tất cả rule verdicts/reason codes** song song với primary batch_verdict để không che lỗi thứ hai hoặc thứ ba. Fixture không có checksum, source partitions và SCD2 effective joins; chúng cần được thêm theo data contract cụ thể.

### 6.12. Publication phải bảo vệ khỏi kiểm tra trước, sửa dữ liệu sau

~~~sql
SELECT
    batch_id,
    batch_verdict,
    batch_verdict = 'PASS_RELEASE' AS publish_allowed
FROM dq_batch_gate;
~~~

Kỳ vọng **publish_allowed=false**. Trong production, việc chuyển diagnostic/clean candidate sang bảng consumer phải dùng **transaction hoặc atomic snapshot switch**, có idempotency key và snapshot rõ ràng. Nếu dữ liệu nguồn thay đổi sau khi gate kiểm tra nhưng trước commit (**TOCTOU**), cần revalidate snapshot/transaction isolation thích hợp, không tin kết quả của run cũ.

**Không INSERT kết quả JOIN đang lỗi trực tiếp vào bảng báo cáo đã công bố.**


## 7. Java 17: đối soát cùng nguồn và cùng cardinality policy

Chương trình Java 17 dưới đây dùng **BigDecimal** cho tiền, **Map** theo khóa order và **List** cho bảng customer dimension để không vô tình xóa mất các bản ghi C03 trùng khóa. Bộ phân tích giữ riêng source total, số match, số rows INNER/LEFT và số dòng chi tiết.

Mục tiêu của ví dụ là **tính toán và đưa ra verdict**, không ghi dữ liệu thật vào bảng consumer. Việc publish production cần transaction/snapshot và phiên bản run được kiểm toán.

### 7.1. Chương trình Java 17 hoàn chỉnh

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class JoinAggregationBatchInspector {
    record Key(String batchId, String orderId) {}
    record LineKey(Key orderKey, int lineNo) {}

    record Order(
        Key key,
        String customerId,
        BigDecimal orderTotal
    ) {}

    record Customer(
        int dimRowId,
        String customerId,
        String customerName
    ) {}

    record Line(
        Key orderKey,
        int lineNo,
        BigDecimal lineAmount
    ) {}

    record Manifest(
        String batchId,
        int expectedOrders,
        BigDecimal expectedAmount,
        int expectedLines,
        boolean isFinal,
        boolean referenceFinal
    ) {}

    enum BatchVerdict {
        PASS_RELEASE,
        UNKNOWN_NOT_FINAL,
        FAIL_SOURCE_MANIFEST,
        FAIL_LINE_RECONCILIATION,
        FAIL_CUSTOMER_CARDINALITY,
        FAIL_JOIN_RECONCILIATION
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Key key(String batch, String order) {
        return new Key(batch, order);
    }

    static Order order(
            String batch, String id,
            String customer, String amount) {
        return new Order(
            key(batch, id), customer, money(amount));
    }

    static Line line(
            String batch, String id, int lineNo,
            String amount) {
        return new Line(
            key(batch, id), lineNo, money(amount));
    }

    static void assertInt(
            String label, int actual, int expected) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual);
        }
    }

    static void assertMoney(
            String label, BigDecimal actual, String expected) {
        if (actual.compareTo(money(expected)) != 0) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual);
        }
    }

    public static void main(String[] args) {
        String batch = "B-20261120-01";

        Manifest manifest = new Manifest(
            batch, 8, money("1040.00"), 12, true, true);

        List<Order> orders = List.of(
            order(batch, "O101", "C01", "100.00"),
            order(batch, "O102", "C02", "200.00"),
            order(batch, "O103", "C03", "150.00"),
            order(batch, "O104", "C04", "80.00"),
            order(batch, "O105", "C05", "120.00"),
            order(batch, "O106", "C06", "50.00"),
            order(batch, "O107", "C07", "300.00"),
            order(batch, "O108", "C08", "40.00")
        );

        // Không dùng Map<String,Customer> trực tiếp:
        // nó có thể che việc C03 có hai hàng dimension.
        List<Customer> customers = List.of(
            new Customer(1, "C01", "Lan"),
            new Customer(2, "C02", "Minh"),
            new Customer(3, "C03", "An-A"),
            new Customer(4, "C03", "An-B"),
            new Customer(5, "C05", "Hoa"),
            new Customer(6, "C06", "Binh"),
            new Customer(7, "C07", "Quan"),
            new Customer(8, "C08", "Vy")
        );

        List<Line> lines = List.of(
            line(batch, "O101", 1, "60.00"),
            line(batch, "O101", 2, "40.00"),
            line(batch, "O102", 1, "200.00"),
            line(batch, "O103", 1, "70.00"),
            line(batch, "O103", 2, "80.00"),
            line(batch, "O104", 1, "80.00"),
            line(batch, "O105", 1, "120.00"),
            line(batch, "O106", 1, "50.00"),
            line(batch, "O107", 1, "100.00"),
            line(batch, "O107", 2, "100.00"),
            line(batch, "O107", 3, "100.00"),
            line(batch, "O108", 1, "40.00")
        );

        Map<Key, Order> sourceById = new HashMap<>();
        for (Order o : orders) {
            if (!o.key().batchId().equals(batch)
                    || o.orderTotal().signum() < 0
                    || sourceById.putIfAbsent(
                        o.key(), o) != null) {
                throw new IllegalArgumentException(
                    "Source key invalid or duplicate: " + o.key());
            }
        }

        Map<String, List<Customer>> customerRows =
            new HashMap<>();
        for (Customer c : customers) {
            customerRows
                .computeIfAbsent(
                    c.customerId(),
                    ignored -> new ArrayList<>())
                .add(c);
        }

        Map<Key, List<Line>> linesByOrder =
            new HashMap<>();
        Set<LineKey> lineKeys = new HashSet<>();
        BigDecimal allLineAmount = BigDecimal.ZERO;
        int orphanLineRows = 0;

        for (Line l : lines) {
            if (!l.orderKey().batchId().equals(batch)
                    || l.lineNo() < 1
                    || l.lineAmount().signum() < 0
                    || !lineKeys.add(
                        new LineKey(l.orderKey(), l.lineNo()))) {
                throw new IllegalArgumentException(
                    "Line key/value invalid or duplicate: " + l);
            }
            linesByOrder
                .computeIfAbsent(
                    l.orderKey(), ignored -> new ArrayList<>())
                .add(l);
            allLineAmount = allLineAmount.add(l.lineAmount());

            if (!sourceById.containsKey(l.orderKey())) {
                orphanLineRows++;
            }
        }

        int matchedOrders = 0;
        int unmatchedOrders = 0;
        int multiMatchOrders = 0;
        int fanoutExcess = 0;
        int innerRows = 0;
        int leftRows = 0;
        int invalidLineOrders = 0;

        BigDecimal sourceAmount = BigDecimal.ZERO;
        BigDecimal innerAmount = BigDecimal.ZERO;
        BigDecimal leftAmount = BigDecimal.ZERO;
        BigDecimal naiveLineJoinAmount = BigDecimal.ZERO;

        for (Order o : orders) {
            int matches = customerRows
                .getOrDefault(o.customerId(), List.of())
                .size();

            if (matches == 0) unmatchedOrders++;
            else matchedOrders++;
            if (matches > 1) multiMatchOrders++;

            fanoutExcess += Math.max(matches - 1, 0);
            innerRows += matches;
            leftRows += Math.max(1, matches);

            sourceAmount = sourceAmount.add(o.orderTotal());
            innerAmount = innerAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(matches)));
            leftAmount = leftAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(Math.max(1, matches))));

            List<Line> orderLines =
                linesByOrder.getOrDefault(o.key(), List.of());

            BigDecimal lineTotal = BigDecimal.ZERO;
            for (Line l : orderLines) {
                lineTotal = lineTotal.add(l.lineAmount());
            }
            if (orderLines.isEmpty()
                    || lineTotal.compareTo(o.orderTotal()) != 0) {
                invalidLineOrders++;
            }

            // Sai có chủ ý: SUM(order_total) sau 1:N.
            naiveLineJoinAmount = naiveLineJoinAmount.add(
                o.orderTotal().multiply(
                    BigDecimal.valueOf(orderLines.size())));

            System.out.printf(
                Locale.ROOT,
                "%s customer=%s matches=%d lines=%d amount=%s%n",
                o.key().orderId(),
                o.customerId(),
                matches,
                orderLines.size(),
                o.orderTotal());
        }

        int sourceOrderRows = orders.size();
        int innerDistinctOrders = matchedOrders;
        int leftDistinctOrders = sourceOrderRows;

        BatchVerdict verdict;
        if (!manifest.isFinal() || !manifest.referenceFinal()) {
            verdict = BatchVerdict.UNKNOWN_NOT_FINAL;
        } else if (sourceOrderRows != manifest.expectedOrders()
                || sourceAmount.compareTo(
                    manifest.expectedAmount()) != 0) {
            verdict = BatchVerdict.FAIL_SOURCE_MANIFEST;
        } else if (lines.size() != manifest.expectedLines()
                || allLineAmount.compareTo(
                    manifest.expectedAmount()) != 0
                || invalidLineOrders > 0
                || orphanLineRows > 0) {
            verdict = BatchVerdict.FAIL_LINE_RECONCILIATION;
        } else if (unmatchedOrders > 0
                || multiMatchOrders > 0) {
            verdict = BatchVerdict.FAIL_CUSTOMER_CARDINALITY;
        } else if (innerRows != manifest.expectedOrders()
                || innerDistinctOrders != manifest.expectedOrders()
                || innerAmount.compareTo(
                    manifest.expectedAmount()) != 0) {
            verdict = BatchVerdict.FAIL_JOIN_RECONCILIATION;
        } else {
            verdict = BatchVerdict.PASS_RELEASE;
        }

        // Kết quả đối chiếu với SQL và tính tay.
        assertInt("source rows", sourceOrderRows, 8);
        assertInt("matched orders", matchedOrders, 7);
        assertInt("unmatched orders", unmatchedOrders, 1);
        assertInt("multi-matched orders", multiMatchOrders, 1);
        assertInt("fanout excess", fanoutExcess, 1);
        assertInt("inner rows", innerRows, 8);
        assertInt("inner distinct orders", innerDistinctOrders, 7);
        assertInt("left rows", leftRows, 9);
        assertInt("left distinct orders", leftDistinctOrders, 8);
        assertInt("line rows", lines.size(), 12);
        assertInt("orphan line rows", orphanLineRows, 0);
        assertInt("invalid line orders", invalidLineOrders, 0);

        assertMoney("source amount", sourceAmount, "1040.00");
        assertMoney("inner amount", innerAmount, "1110.00");
        assertMoney("left amount", leftAmount, "1190.00");
        assertMoney("sum(line_amount)", allLineAmount, "1040.00");
        assertMoney(
            "naive line JOIN SUM(order_total)",
            naiveLineJoinAmount, "1890.00");

        if (verdict !=
                BatchVerdict.FAIL_CUSTOMER_CARDINALITY) {
            throw new AssertionError(
                "Expected hold gate, got " + verdict);
        }

        System.out.println("SOURCE=8 IDs, 1040.00 USD");
        System.out.println("INNER=8 rows, 7 IDs, 1110.00 USD");
        System.out.println("LEFT=9 rows, 8 IDs, 1190.00 USD");
        System.out.println("LINES=12 rows, 1040.00 USD");
        System.out.println(
            "NAIVE_ORDER_TOTAL_AFTER_LINE_JOIN=1890.00 USD");
        System.out.println("BATCH_VERDICT=" + verdict);
        System.out.println("PUBLISH_BLOCKED");
    }
}
~~~

### 7.2. Kết quả cuối kỳ vọng

~~~text
O101 customer=C01 matches=1 lines=2 amount=100.00
O102 customer=C02 matches=1 lines=1 amount=200.00
O103 customer=C03 matches=2 lines=2 amount=150.00
O104 customer=C04 matches=0 lines=1 amount=80.00
O105 customer=C05 matches=1 lines=1 amount=120.00
O106 customer=C06 matches=1 lines=1 amount=50.00
O107 customer=C07 matches=1 lines=3 amount=300.00
O108 customer=C08 matches=1 lines=1 amount=40.00

SOURCE=8 IDs, 1040.00 USD
INNER=8 rows, 7 IDs, 1110.00 USD
LEFT=9 rows, 8 IDs, 1190.00 USD
LINES=12 rows, 1040.00 USD
NAIVE_ORDER_TOTAL_AFTER_LINE_JOIN=1890.00 USD
BATCH_VERDICT=FAIL_CUSTOMER_CARDINALITY
PUBLISH_BLOCKED
~~~

### 7.3. Các giới hạn của ví dụ Java

- Nó nhận các order đã có **source identity duy nhất**. Production phải bắt lỗi duplicate ngay từ raw staging, thay vì chỉ throw exception.
- Map để giữ customer dimension phải chứa **List mỗi customer**, không phải một Customer đơn, vì Map đơn sẽ xóa bằng chứng duplicate.
- Số tiền dùng **BigDecimal**, không dùng double khi đối soát USD.
- Việc đo count theo order không thay thế kiểm **source manifest và reference freshness**.
- Fixture chỉ có một batch và một current dimension snapshot; production phải group theo **batch_id, event time, metric version, partition, source**.
- Nếu customer reference chưa FINAL, missing match cần trạng thái **UNKNOWN**, không mặc định FAIL.
- Nếu customer có nhiều phiên bản SCD2 hợp lệ, phải tìm **match theo effective date** trước khi đếm cardinality.
- Dòng line có amount hợp lệ không chứng minh các items đều đúng nghiệp vụ; cần validity/accuracy của line và currency.
- Chương trình không ghi output đã publish; nó chỉ **mô phỏng gate**. Transaction/atomic publication phải được triển khai riêng.
- Cần kiểm thử bổ sung: source duplicate, customer dimension trùng và missing, line thiếu, orphan line, line amount sai, reference late, batch chưa FINAL và manifest bất nhất.


## 8. Ngăn lỗi mất/nhân dữ liệu trong pipeline

### 8.1. Các checkpoint bắt buộc

~~~mermaid
flowchart TD
    A["Manifest + source snapshot"] --> B["Raw staging và source uniqueness"]
    B --> C["Kiểm tra expected source IDs + total amount"]
    C --> D["Kiểm dimension cardinality và effective time"]
    D --> E{"Mỗi order có đúng một customer match?"}
    E -->|Không| F["Diagnostic + hold affected IDs"]
    E -->|Có| G["JOIN theo grain đã duyệt"]
    G --> H["Đối chiếu source/output ID set và multiplicity"]
    H --> I["Pre-aggregate lines đúng order grain"]
    I --> J["Đối chiếu SUM, counts, group totals"]
    J --> K{"Batch-level publication gate"}
    F --> K
    K -->|PASS| L["Atomic publication"]
    K -->|FAIL/UNKNOWN| M["BLOCKED + quarantine + replay"]
    M --> B
~~~

Nên lưu kiểm kê ở từng bước:

1. **Intake:** expected file/partition/source count từ manifest độc lập, checksum, schema version, cutoff.
2. **Source grain:** số order_id duy nhất, raw duplicate rate, status PAID, currency và source amount.
3. **Before JOIN:** dimension uniqueness theo grain và valid time, unmatched source IDs, reference FINAL.
4. **After JOIN:** row count, distinct source IDs, zero/multiple matches, fanout excess và amount delta.
5. **Before aggregation:** xác định measure nào additive ở output grain; pre-aggregate lines.
6. **After aggregation:** expected groups, tổng theo partition, numerator/denominator và business reconciliation.
7. **Publication:** batch gate, finalization, snapshot/rule version và atomic commit.

**Đừng chỉ kiểm final report.** Một báo cáo sai có thể xuất phát từ source thiếu, dimension trùng, filter sau JOIN hoặc SUM sai grain; checkpoint giúp xác định chính xác vị trí sai lệch.

### 8.2. Quarantine theo khóa và hold theo batch

| Source ID | Lỗi | Hành động ở staging | Tác động |
|---|---|---|---|
| O103 / C03 | Hai customer rows khớp | Lưu hai dim_row_ids và reason MULTI_MATCH | Batch đang BLOCKED |
| O104 / C04 | Không có dimension | Lưu orphan, đợi source/registry theo policy | Batch đang BLOCKED |
| O101/O102/O105–O108 | Dimension match đúng | Clean candidate | Chưa publish khi gate fail |
| 12 order lines | Hợp lệ và cân tổng | Có thể dùng diagnostic | Không sửa được dimension lỗi |

Hai order có lỗi cụ thể nhưng **toàn lô phải giữ** nếu consumer yêu cầu dữ liệu đã đối soát đầy đủ. Nếu một consumer khác cho phép partial output, cần **hợp đồng riêng** quy định source coverage, trạng thái PROVISIONAL, cỡ mẫu và revision.

### 8.3. Chỉ dedupe theo identity và version đã xác minh

C03 có hai dimension rows:

- Nếu là hai bản **replay giống hệt** cùng source ID/version, có thể áp policy dedupe idempotent.
- Nếu là hai bản **mâu thuẫn** cùng business key hiện hành, phải xác minh source authority/version.
- Nếu là hai bản **SCD2 không chồng khoảng hiệu lực**, cả hai có thể đúng; JOIN theo event time.
- Nếu hai khoảng **chồng lấn**, phải sửa lịch sử effective dating, không chọn mới nhất tùy tiện.
- Nếu reference chưa hoàn chỉnh, m=0 là **UNKNOWN_REFERENCE_LAG**, không tự kết luận mã khách hàng sai.

DISTINCT ON, MIN, MAX hoặc chọn dòng đầu chỉ che nguyên nhân nếu không có dữ liệu nghiệp vụ chứng minh bản thắng.

### 8.4. Đưa measure về grain gốc mà không làm mất bằng chứng

~~~sql
-- Tính doanh thu order-level độc lập với customer dimension.
SELECT
    batch_id,
    count(*) AS order_count,
    sum(order_total) AS total_amount
FROM dq_orders
GROUP BY batch_id;
~~~

Kết quả đúng **8 orders/1.040 USD**, ngay cả khi dimension đang lỗi. Nhưng nếu báo cáo cần phân nhóm theo **customer segment**, không được tự gán O103 hoặc O104 vào một nhóm khách hàng thiếu căn cứ. Cần báo **segment coverage, UNKNOWN group hoặc hold** theo hợp đồng.

Tương tự, pre-aggregate lines về một row/order chỉ giải quyết **fanout do JOIN lines**; nó vẫn cần đối soát missing lines, orphan lines, currency, version và line-total correctness.

## 9. Các bẫy khác khi tổng hợp

### 9.1. COUNT(*) khác COUNT(column) và COUNT(DISTINCT key)

| Phép đếm | Ý nghĩa | Bẫy |
|---|---|---|
| COUNT(*) | Đếm mọi joined rows, kể cả NULL-extended row của LEFT | Không biết dimension có bao nhiêu matches |
| COUNT(d.dim_row_id) | Đếm những dimension rows khớp | Phù hợp để tính m(o) |
| COUNT(DISTINCT o.order_id) | Đếm source IDs trong output | Không tự cho biết một ID bị nhân bao nhiêu lần |
| COUNT(DISTINCT d.customer_id) | Đếm customer IDs | Nhiều orders có thể thuộc một customer |

Dùng các phép đếm **kết hợp**, không chọn chỉ một.

### 9.2. SUM/AVG và tỷ lệ phải cùng grain

- SUM(order_total) chỉ cộng một lần cho mỗi order.
- SUM(line_amount) hợp lý ở line grain nếu các lines không bị nhân từ JOIN khác.
- AVG(order_total) sau JOIN 1:N thành trung bình **theo số line** của order, không còn trung bình theo order.
- AVG của những AVG theo nhóm không ra trung bình tổng nếu nhóm có số bản ghi khác nhau; lưu **SUM và COUNT eligible**.
- Một tỷ lệ refund/return cần cùng population ở tử số/mẫu số; duplicate một phía có thể làm sai tỷ lệ.
- COUNT DISTINCT order_id qua nhiều partition không luôn cộng được nếu một ID có thể xuất hiện ở nhiều partition.

Hợp đồng metric phải xác định **measure additive, semi-additive hay non-additive** theo chiều nào, và quy tắc phân bổ khi có nhiều danh mục.

### 9.3. GROUP BY chỉ hiện những nhóm có dữ liệu

Nếu một kênh, customer tier hoặc ngày **biến mất hoàn toàn** sau INNER JOIN, GROUP BY chỉ trả các nhóm còn tồn tại. Không thể phát hiện nhóm bị thiếu nếu không có **expected registry × period**.

Tạo tập kỳ vọng độc lập, LEFT JOIN kết quả aggregate, giữ riêng **NULL chưa có dữ liệu** và **zero thực sự có quan sát**.

### 9.4. WHERE/HAVING có thể che orphan

Đặt filter trên cột dimension ở WHERE sau LEFT JOIN có thể loại orphan trước khi thống kê. HAVING chỉ chọn nhóm đã được tạo, không tự sinh nhóm vắng mặt.

Luôn có bước **anti-join kiểm tra source IDs bị mất**, danh sách group keys kỳ vọng và reason codes trước khi lọc phục vụ nghiệp vụ.

### 9.5. NULL không có nghĩa bằng zero

SUM bỏ qua các giá trị NULL, COUNT(column) chỉ đếm non-NULL, còn COUNT(*) đếm rows. Nếu một order không có lines do dữ liệu đến muộn, **NULL line_total không bằng 0 USD đã được xác minh**.

Không dùng COALESCE quá sớm để biến missing data thành giá trị zero, rồi tự coi phép đối soát là đúng.

### 9.6. SUM bằng nguồn vẫn có thể che lỗi

Một order mất 100 USD và order khác được nhân thêm 100 USD có thể tạo **amount delta = 0**. Tổng tiền trông đúng nhưng **tập ID, giá trị theo customer và lineage đều sai**.

Vì vậy cần **cả tập ID, per-key cardinality, measure sums, source coverage, reference maturity và business invariants**. Không có một giá trị tổng nào chứng minh đủ mọi chiều dữ liệu.


## 10. Dữ liệu đến muộn, SCD2 và replay

### 10.1. Unmatched tạm thời không phải lỗi vĩnh viễn

Order O104 có thể được nhận trước khi customer C04 đến dimension. Nếu hợp đồng cho phép **15 phút trễ đồng bộ**, phép kiểm tra sớm phải ghi rõ:

~~~text
order_id=O104
customer_id=C04
observed_matches=0
reference_maturity=PROVISIONAL
reference_watermark=...
as_of=...
verdict=UNKNOWN_REFERENCE_LAG
publication=HOLD
~~~

Sau cutoff, nếu source reference đã FINAL nhưng vẫn không có C04, mới kết luận **FAIL_UNMATCHED_CUSTOMER** theo chính sách. Khi C04 đến muộn, phải **đánh giá lại snapshot, tạo run revision**; không xóa dấu vết rằng tại thời điểm trước đó dữ liệu chưa đủ.

### 10.2. Kiểm hiệu lực SCD Type 2

Một dimension SCD2 có thể chứa nhiều phiên bản hợp lệ của cùng customer. Phải quy định rõ khoảng **[valid_from, valid_to)**:

- **Overlap:** hai versions cùng hiệu lực tại event_at → có thể nhân order.
- **Gap:** không có version hiệu lực tại event_at → có thể mất order.
- **Boundary:** dùng nhất quán từ đầu bao gồm, cuối không bao gồm.
- **Timezone:** so timestamp theo cùng instant/timezone semantics.
- **Late correction:** snapshot mới không tự thay thế mọi verdict đã phát hành.

Không dùng thuộc tính current để gán cho fact lịch sử nếu báo cáo cần trạng thái customer **tại thời điểm đặt đơn**.

### 10.3. Sửa nguồn và replay có kiểm toán

Khi customer source xác minh bản C03 có hiệu lực đúng và bổ sung C04:

1. Giữ snapshot lỗi và incident ID.
2. Sửa source dimension/correction version với bằng chứng; không xóa lịch sử audit.
3. Chạy lại matches để có **m(O103)=1** và **m(O104)=1**.
4. Recalculate SUM, count distinct, line reconciliation, manifest gate.
5. Chỉ publish nếu tất cả điều kiện bắt buộc đạt.
6. Publish qua transaction/snapshot có **idempotency key**.
7. Nếu consumer đã dùng số sai, phát **revision** và thông báo phạm vi ảnh hưởng.

Không sửa báo cáo từ 1.110 thành 1.040 chỉ bằng một phép trừ 70 trong khi dữ liệu theo customer vẫn sai.

### 10.4. Replay có thể tạo fanout mới

Một retry INSERT lại order đã publish có thể nhân dữ liệu. Cần identity ổn định theo **source_system + batch_id + order_id + version**, phân biệt replay giống hệt và correction thật, unique constraints/upsert, transaction hoặc atomic snapshot switch, và lưu **supersedes_run_id**. Exactly-once của một hàm Java không tự bảo đảm exactly-once cho queue, DB và consumer.

## 11. Giám sát, cảnh báo và lịch sử kiểm soát theo lô

### 11.1. Alert routing theo nguyên nhân

| Tín hiệu | Mức ưu tiên minh họa | Hành động/owner |
|---|---|---|
| Manifest thiếu nguồn/partition | HIGH/BLOCK | Ingestion đối chiếu manifest/cutoff |
| Unmatched key tăng sau deploy | HIGH | Reference owner kiểm mapping/watermark |
| Multiple matches ở required dimension | HIGH/BLOCK | Dimension owner kiểm uniqueness/SCD2 |
| INNER rows bằng source nhưng distinct IDs giảm | CRITICAL | Platform điều tra lost + fanout |
| SUM sau JOIN khác ledger | CRITICAL | Data owner kiểm cardinality/currency |
| Line total lệch order total | HIGH/BLOCK | Line source owner kiểm missing/duplicate |
| Fanout excess tăng | HIGH | Pipeline owner kiểm JOIN conditions |
| UNKNOWN reference quá SLA | HIGH | Registry owner kiểm freshness |
| Batch đã publish phải sửa lại | AUDIT | Consumer và data owner nhận correction |
| Quarantine backlog tăng | MEDIUM/HIGH | DQ operations xử lý incident |

Mức ưu tiên phụ thuộc **consumer/business impact**. Dữ liệu tài chính có thể yêu cầu BLOCK ngay từ một sai lệch rất nhỏ; telemetry best effort có thể được phép partial output với coverage nếu contract cho phép.

### 11.2. Lưu nhiều gate verdicts thay vì một chữ FAIL

~~~text
SOURCE_MANIFEST:
  PASS / FAIL / UNKNOWN_SOURCE

REFERENCE_MATURITY:
  FINAL / PROVISIONAL / UNKNOWN

CUSTOMER_CARDINALITY:
  PASS / FAIL_UNMATCHED / FAIL_MULTIPLE / UNKNOWN_LAG

LINE_RECONCILIATION:
  PASS / FAIL / UNKNOWN_NOT_COMPLETE

JOIN_ID_COVERAGE:
  distinct_output_ids / expected_source_ids

AGGREGATE_RECONCILIATION:
  source_amount / output_amount / delta

PUBLICATION:
  PASS_RELEASE / BLOCKED / PENDING
~~~

Một batch có thể đồng thời thiếu dimension và nhân dòng. Nếu chỉ lưu một primary batch verdict, nhóm vận hành cần **reason codes và affected IDs** kèm theo để xử lý cả hai lỗi.

### 11.3. Lịch sử để tái hiện một run

~~~text
evaluation_run_id
batch_id / source_snapshot_id / dimension_snapshot_id
metric_id / metric_version / rule_version
event_time_zone / as_of / finalized_at
expected_orders / observed_source_orders
source_distinct_order_ids / source_total_amount
matched_order_ids / unmatched_order_ids
multi_matched_order_ids / fanout_excess_rows
inner_output_rows / inner_distinct_ids / inner_amount
left_output_rows / left_distinct_ids / left_amount
expected_line_rows / observed_line_rows / line_total
invalid_line_orders / orphan_line_rows
record_reason_codes / diagnostic pointers
gate_verdicts / primary_batch_verdict
publication_status / published_at
owner / incident_id / revision / supersedes_run_id
~~~

Nếu chỉ giữ tỷ lệ lỗi mà không có **tử số, mẫu số, source snapshot, grain và rule version**, sẽ khó tái hiện kết quả. Log chỉ nên chứa pointer bảo mật, không ghi PII không cần thiết.

### 11.4. Các quy tắc khi phát hành

- Diagnostic JOIN và clean candidates ở staging, không công bố sớm.
- Gate đánh giá trên **cùng snapshot** sẽ dùng để publish.
- Giữ FINAL/PROVISIONAL và coverage trong metadata của consumer.
- Atomic transaction/snapshot switch, không lộ partial batch.
- Correction/backfill tạo revision, không xóa lịch sử.
- Replay idempotent và kiểm cả source cũng như đích.
- Nếu lỗi do JOIN code, có kế hoạch rollback deployment, không chỉ sửa dimension.

Ít cảnh báo fanout **không tự chứng minh** dữ liệu tốt hơn nếu source bị thiếu hoặc các nhóm unmatched đã bị loại khỏi mẫu số. Luôn theo dõi **completeness, validity, accuracy, consistency, uniqueness và timeliness** độc lập.


## 12. Bài tập thực hành và tình huống

### Bài 1 — Đặt grain trước khi JOIN

Một báo cáo cần **một dòng trên mỗi order** và SUM(order_total). Nguồn order_lines có thể có ba dòng trên một order. Bạn có thể JOIN trực tiếp rồi SUM(order_total) không? Cần xác định grain và phương pháp nào?

### Bài 2 — Lỗi được bù trừ về số dòng

Nguồn có tám orders. O103 có hai dimension matches, O104 không có match, sáu order còn lại mỗi order khớp một. Tính tổng rows sau INNER JOIN, distinct source IDs sau INNER JOIN và số ID mất.

### Bài 3 — Số tiền sau INNER và LEFT

Nguồn total=1.040 USD. O103 có 150 USD và bị nhân một lần; O104 có 80 USD và mất trong INNER. Tính SUM(order_total) sau INNER, sau LEFT và hai amount deltas.

### Bài 4 — Coverage và fanout

Từ tám source orders: một unmatched, một multi-matched có hai matches. Tính **matched key coverage**, **unmatched key rate**, **multi-match key rate**, **fanout excess** và **LEFT row expansion**.

### Bài 5 — COUNT(*) trong LEFT JOIN

Một order không tìm được customer dimension. COUNT(*) trên nhóm LEFT JOIN đó là bao nhiêu? COUNT(d.dim_row_id) là bao nhiêu? Phép nào đúng để đo số dimension matches?

### Bài 6 — DISTINCT có chữa được lỗi tổng tiền?

Sau JOIN dimension trùng, một engineer dùng SUM(DISTINCT order_total) rồi thấy gần giống nguồn. Vì sao đây không phải cách sửa? Cho ví dụ hai order có cùng amount.

### Bài 7 — Tổng hợp order_lines

Bộ dữ liệu có 12 order_lines, SUM(line_amount)=1.040 USD, tổng source order_total=1.040 USD. Sau JOIN orders → lines, SUM(o.order_total)=1.890 USD. Xác định phép SUM nào đúng và overcount.

### Bài 8 — Chọn từ INNER sang LEFT

Nếu chuyển INNER sang LEFT, mọi order IDs đã được giữ. Điều này đủ để kết luận batch PASS chưa? Kiểm tra thêm những gì?

### Bài 9 — Điều kiện WHERE làm mất bản ghi

Một phép LEFT JOIN dimension theo customer_id, sau đó WHERE d.is_active=true. Nếu order không có dimension, kết quả sẽ thế nào? Làm sao giữ order mà chỉ xét những dimension active?

### Bài 10 — Nối nhiều bảng 1:N

Một order có ba lines và hai promotions. JOIN cả hai theo order_id có thể tạo bao nhiêu rows? Vì sao không được SUM nguyên doanh thu mỗi row? Cần quy tắc gì nếu muốn phân bổ doanh thu theo promotion?

### Bài 11 — SCD2 theo thời gian

Customer C03 có hai phiên bản dimension. Một order có event_at nằm đúng thời điểm chuyển phiên bản. Cần dùng điều kiện thời gian nào để tránh khớp cả hai? Nếu hai khoảng hiệu lực thực sự overlap thì verdict gì?

### Bài 12 — Reference đến muộn

Một order cần customer C04, nhưng nguồn customer chưa FINAL và còn trong SLA đồng bộ. Nên gán FAIL_UNMATCHED_CUSTOMER, UNKNOWN_REFERENCE_LAG hay PASS? Khi nào được đổi verdict?

### Bài 13 — Manifest thiếu nguồn

Manifest độc lập yêu cầu tám orders nhưng source staging chỉ nhận bảy; JOIN bảy order đều matched và không fanout. Có thể publish vì JOIN cardinality đạt không? Nêu chiều chất lượng đang vi phạm.

### Bài 14 — Tổng tiền cân nhưng vẫn mất/nhân

Một nguồn mất order 100 USD sau INNER JOIN và đồng thời nhân thêm một order khác có amount 100 USD. SUM cuối vẫn bằng SUM nguồn. Bằng chứng nào xác nhận kết quả vẫn sai?

### Bài 15 — SUM và AVG ở grain khác nhau

Hai orders A, B có order_total lần lượt 100 và 300. A có một line, B có ba lines. Trung bình order_total theo **order grain** bằng bao nhiêu? Trung bình lấy sau JOIN lines bằng bao nhiêu? Vì sao khác?

### Bài 16 — Correction và phát hành an toàn

Sau khi nguồn xác minh C03 có một bản đúng tại event time và bổ sung C04, bạn cần làm gì trước khi công bố? Nêu các gate, snapshot, idempotency và audit cần giữ.

### Bài 17 — Runbook cho fanout tăng sau deploy

Một tuần trước fanout_excess=0; ngay sau khi đổi JOIN logic, fanout_excess tăng mạnh ở nhiều batch dù source order_count giữ nguyên. Hãy đề xuất cách khoanh vùng, quyết định chặn phát hành, rollback và tính lại kết quả.

### Bài 18 — Đề xuất metric contract

Thiết kế các trường tối thiểu cho một kiểm soát **ORDER_CUSTOMER_JOIN_DQ**: grain, numerator/denominator, expected population, window, source/reference snapshots, thresholds, P/F/UNKNOWN, owner, severity và downstream remediation.

### Đáp án và gợi ý

1. **Không SUM trực tiếp order_total sau JOIN 1:N.** Measure là cấp order, còn output sau JOIN là cấp line. Giữ một record/order hoặc tổng hợp lines về order trước, dùng SUM(line_amount) khi đúng grain và đối soát line totals.
2. INNER rows = **6×1+2+0=8**; distinct source IDs = **7**; mất **O104**. Row count bằng 8 **không chứng minh PASS**.
3. INNER = **1.040−80+150 = 1.110 USD** (delta **+70**). LEFT = **1.040+150 = 1.190 USD** (delta **+150**).
4. Matched coverage = **7/8=87,5%**; unmatched = **1/8=12,5%**; multi-match = **1/8=12,5%**; excess=**1 row**; LEFT expansion=**9/8=1,125**.
5. COUNT(*) = **1** do NULL-extended row của LEFT; COUNT(d.dim_row_id) = **0**. Cần COUNT cột non-null của dimension để đo matches.
6. **Không.** DISTINCT trên amount gộp các order khác nhau có cùng giá trị. Hai orders đều 100 USD phải đóng góp **200 USD**, nhưng SUM(DISTINCT amount) chỉ cộng 100.
7. SUM(line_amount)=**1.040 USD** đúng line grain; SUM(source order_total)=**1.040 USD** đúng order grain; SUM(o.order_total) sau line JOIN **1.890 USD**, overcount **+850 USD**.
8. **Chưa đủ.** LEFT giữ order IDs nhưng O103 vẫn bị nhân; kiểm m(o), distinct IDs, fanout excess, SUM after LEFT, manifest/source completeness và reference maturity.
9. WHERE d.is_active=true loại unmatched (NULL), gây lost. Chuyển điều kiện vào **ON** để giữ fact rồi ghi unmatched; điều kiện JOIN vẫn cần kiểm uniqueness.
10. **3×2=6 rows**. Không SUM toàn amount mỗi row vì nhân nhiều lần. Cần **business allocation policy** hoặc tách metric đúng grain và phân bổ trọng số.
11. JOIN theo customer_id và **event_at ≥ valid_from, event_at < valid_to**, theo cùng timezone. Nếu các version overlap gây hai matches thì **FAIL_MULTIPLE_EFFECTIVE_VERSIONS** hoặc hold theo policy.
12. **UNKNOWN_REFERENCE_LAG**, giữ row và theo dõi watermark/SLA. Chỉ gán FAIL khi cutoff qua, reference đã đủ và xác minh không match; gán PASS khi có đúng một match hợp lệ.
13. **Không.** Source completeness **7/8** vi phạm manifest dù JOIN cardinality trên bảy dòng còn lại đạt; batch cần hold/backfill và đối soát.
14. Bảo toàn SUM không đủ. Tập **distinct source IDs**, per-key match counts, unmatched IDs và multi-matched IDs vẫn chỉ ra mất/nhân, kèm lệch theo customer/group.
15. Theo order: **(100+300)/2 = 200**. Sau line JOIN: **(100+300+300+300)/4 = 250**; mẫu số đã chuyển thành số lines và trọng số theo số line.
16. Giữ snapshot lỗi và nguồn correction, xác minh m(o)=1 cho mọi order, đối chiếu manifest, line totals, ID set, SUM; chạy gate cùng snapshot; chỉ publish atomically khi PASS; lưu rule version, idempotency key và revision.
17. Kiểm lịch deploy, ON conditions, source/reference snapshots, dimension uniqueness, SCD2 overlap, match_count distribution; **BLOCKED** những batch vi phạm; rollback JOIN code và replay idempotent với run revision, thông báo consumer.
18. Gồm **metric_id/version, grain=(batch_id,order_id), expected_source_ids, source/reference snapshots, event_time/as_of, matched/unmatched/multi-match numerators, denominator, fanout excess, source/output totals, rule threshold, gate verdict, owner, source SLA, incident/replay metadata**.

## 13. Checklist kiểm soát một batch trước khi công bố

- [ ] Đã xác định **source grain, output grain và expected cardinality** của từng JOIN.
- [ ] Có **manifest độc lập**, đầy đủ expected source/partition/date.
- [ ] Có **source order IDs** và total measure trước biến đổi.
- [ ] Kiểm tra **duplicate source keys** trước khi tạo clean fact.
- [ ] Kiểm tra **business key uniqueness** của dimension, đúng thời điểm hiệu lực.
- [ ] Phân biệt **unmatched vì thiếu thật** và **UNKNOWN do reference đến trễ**.
- [ ] Đã đếm **m(o) cho mỗi source ID**, không chỉ row count tổng.
- [ ] Đã lưu **unmatched IDs, multi-matched IDs và fanout excess**.
- [ ] Kiểm tra **distinct source IDs sau JOIN** có bảo toàn.
- [ ] Đối chiếu **SUM(order_total)** trước/sau ở **đúng order grain**.
- [ ] Đã nhận diện **JOIN 1:N hợp lệ** và tránh SUM measure cấp order trên line grain.
- [ ] Kiểm tra **order_line totals, orphan lines, missing lines và line PK**.
- [ ] Không dùng **DISTINCT ON, MAX/MIN, SUM(DISTINCT amount)** che dữ liệu mâu thuẫn.
- [ ] Không để **LEFT JOIN + WHERE trên dimension** làm mất unmatched ngoài ý muốn.
- [ ] Có chính sách cho **SCD2 overlap/gap, timezone và business effective date**.
- [ ] Có **PASS/FAIL/UNKNOWN**, tử số/mẫu số và source/reference maturity.
- [ ] Có **batch gate**, không tự publish clean candidates khi tổng lô chưa đạt.
- [ ] Có **diagnostic/quarantine, owner, SLA, replay idempotent và audit revision**.
- [ ] Lưu **source snapshot, dimension snapshot, rule version, run ID và publication state**.
- [ ] So sánh SQL và Java trên các fixture **mất+nhân bù trừ, 1:N, SCD2 và late data**.
- [ ] Đánh giá độc lập **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời** trước khi gọi batch đạt.

**Kết luận:** Kiểm soát mất/nhân dữ liệu khi JOIN và GROUP BY đòi hỏi **tư duy về grain, identity và measure**, không chỉ so COUNT(*) trước/sau. Một lỗi mất và một lỗi nhân có thể bù cả số dòng lẫn tổng tiền. Bằng việc kiểm từng khóa nguồn, đối chiếu manifest, đo fanout và bảo toàn measure ở đúng grain, rồi áp **batch publication gate với SQL/Java, audit và replay**, nhóm **DATA_QUALITY** có thể phát hiện sai lệch thật trước khi các con số bị méo đi vào báo cáo nghiệp vụ.
