# Đo tỷ lệ trùng và số nhóm bản ghi trùng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **grain, khóa nghiệp vụ, phạm vi thời gian và phiên bản dữ liệu** trước khi nói một bản ghi là trùng.
2. Phân biệt **nhóm khóa trùng**, **số bản ghi nằm trong nhóm trùng**, **số bản ghi dư**, **số nhóm khóa duy nhất** và các tỷ lệ tương ứng.
3. Thiết lập mẫu số rõ ràng; phân loại **thiếu khóa**, **bản sao chính xác**, **cùng khóa nhưng payload mâu thuẫn** và **nhiều phiên bản hợp lệ**.
4. Viết **PostgreSQL** để thống kê nhóm trùng, phân bố kích thước nhóm, tìm bằng chứng đến cấp dòng và theo dõi chỉ số theo nguồn/partition.
5. Dùng **Java 17+** để tính chỉ số ở grain đúng, bảo toàn khả năng tái hiện và phân loại các nhóm cần điều tra, không tự ý xóa một bản ghi.
6. Tích hợp kiểm soát tính duy nhất vào pipeline cùng **completeness, validity, accuracy, consistency và timeliness**; thiết kế dashboard, cảnh báo và quy trình xử lý có truy vết.

**Bối cảnh:** Bài thuộc chương **Tính duy nhất** của module **DATA_QUALITY**. Module đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java.

Điểm trọng tâm của bài: **“Có bao nhiêu bản ghi bị ảnh hưởng bởi trùng lặp?”**, **“Có bao nhiêu nhóm thực thể/sự kiện bị trùng?”** và **“Có bao nhiêu bản ghi vượt quá số lượng được phép?”** là **ba câu hỏi khác nhau**. Nếu gọi chung là “duplicate rate” mà không định nghĩa, các nhóm có thể báo ba con số khác nhau nhưng đều tưởng đang đo cùng một chỉ số.

## 1. Tình huống mở đầu: một bảng, nhiều kết quả đếm trùng

Giả sử hệ thống giao dịch mong muốn **đúng một bản ghi hiện hành trên mỗi `(tenant_id, transaction_id)`** trong một snapshot đã chốt. Sau bước landing, dữ liệu gồm:

| `row_id` | `tenant_id` | `transaction_id` | `amount_vnd` | Ghi chú minh họa |
| ---: | --- | --- | ---: | --- |
| 1 | A | T-01 | 100000 | Nhóm T-01 |
| 2 | A | T-01 | 100000 | Nhóm T-01 |
| 3 | A | T-01 | 100000 | Nhóm T-01 |
| 4 | A | T-01 | 100000 | Nhóm T-01 |
| 5 | A | T-02 | 200000 | Nhóm T-02 |
| 6 | A | T-02 | 200000 | Nhóm T-02 |
| 7 | A | T-02 | 210000 | Nhóm T-02, giá trị khác |
| 8 | A | T-03 | 50000 | Một bản ghi |
| 9 | A | T-04 | 60000 | Một bản ghi |
| 10 | A | T-05 | 70000 | Một bản ghi |
| 11 | A | T-06 | 80000 | Một bản ghi |
| 12 | A | T-07 | 90000 | Một bản ghi |

Theo **khóa nghiệp vụ đã duyệt**, có hai **nhóm trùng**:

- `(A, T-01)` có **4 dòng**.
- `(A, T-02)` có **3 dòng**.

Năm khóa còn lại có một dòng mỗi khóa. Tổng:

| Đại lượng | Giá trị | Diễn giải |
| --- | ---: | --- |
| Số bản ghi hợp lệ để đánh giá khóa (`N`) | 12 | Tổng dòng thuộc tập kiểm tra |
| Số nhóm khóa phân biệt (`K`) | 7 | 7 giá trị khóa nghiệp vụ khác nhau |
| Số **nhóm trùng** (`D`) | 2 | 2 khóa xuất hiện ít nhất hai lần |
| Số **dòng thuộc nhóm trùng** (`R_dup`) | 7 | 4 dòng T-01 + 3 dòng T-02 |
| Số **dòng dư** (`E`) | 5 | `(4-1)+(3-1)=5` |
| Số nhóm không trùng (`S`) | 5 | 5 khóa chỉ xuất hiện một lần |

Ba phép đo tỷ lệ đều hợp lý **nếu đặt tên đúng**:

\[
\text{Duplicate-group rate}=\frac{D}{K}=\frac27\approx28{,}57\%.
\]

\[
\text{Rows-in-duplicate-groups rate}
=\frac{R_{\mathrm{dup}}}{N}=\frac7{12}\approx58{,}33\%.
\]

\[
\text{Excess-row rate}=\frac{E}{N}=\frac5{12}\approx41{,}67\%.
\]

**58,33% không có nghĩa cần xóa 58,33% dòng.** Trong các nhóm trùng, một bản ghi **có thể** được giữ làm đại diện nếu có chính sách chọn bản ghi đáng tin. Số dòng vượt mức “một dòng/khóa” là **5**, nhưng **không tự động** được phép xóa cả 5: nhóm T-02 có dữ liệu mâu thuẫn và cần điều tra xem đâu là giá trị có thẩm quyền.

## 2. Định nghĩa “trùng” luôn gắn với grain và quy tắc nghiệp vụ

**Tính duy nhất (uniqueness)** là một thuộc tính chất lượng phụ thuộc **phạm vi**: trong tập đối tượng đang đánh giá, mỗi khóa hoặc mỗi thực thể phải xuất hiện **bao nhiêu lần** theo hợp đồng.

Các ví dụ cho thấy không tồn tại một khóa trùng phổ quát:

| Bảng/luồng | Grain mong muốn | Khóa kiểm tra thường gặp | Trường hợp xuất hiện nhiều lần có thể hợp lệ |
| --- | --- | --- | --- |
| `orders_current` | Một dòng hiện hành / đơn / tenant | `tenant_id + order_id` | Nhiều snapshot khác thời điểm, nhưng **không** trong một snapshot |
| `payment_events` | Một sự kiện duy nhất do producer phát | `producer_id + event_id` | Một giao dịch có nhiều event khác nhau |
| `payment_transactions` | Một trạng thái hiện hành / giao dịch | `tenant_id + transaction_id` | Nhiều lần thanh toán cần `payment_attempt_id` hoặc grain khác |
| `order_lines` | Một dòng mặt hàng / đơn | `order_id + line_id` | Cùng `sku` xuất hiện trong nhiều dòng là hợp lệ nếu `line_id` khác |
| `customer_history` (SCD Type 2) | Một **phiên bản có hiệu lực** / khách hàng | `customer_id + valid_from` hoặc surrogate version ID | Nhiều phiên bản lịch sử của cùng khách hàng |
| `sensor_readings` | Một phép đo / thiết bị / mốc / loại cảm biến | `device_id + sample_at + metric_code` | Cùng timestamp cho các metric khác nhau |
| `invoice_line_items` | Một dòng hóa đơn | `invoice_id + line_no` | Cùng sản phẩm ở nhiều dòng nếu hợp đồng cho phép |

**Quy tắc nền tảng:** *Không thể đo tỷ lệ trùng đúng nếu chưa xác định “mỗi một cái gì chỉ được xuất hiện một lần”*.

### 2.1. Tình huống một sự kiện đến nhiều lần

Một message broker có thể giao lại cùng event khi consumer retry. Nếu landing lưu cả hai lần với cùng `event_id`, có thể đây là **sự lặp khi truyền (delivery duplicate)**, trong khi producer chỉ tạo một sự kiện. Một trường khác như `attempt_no` hoặc `delivered_at` có thể khác nhau giữa hai lần giao.

Tùy mục tiêu:

- Trong **raw delivery log**, hai lần nhận có thể là **hai bản ghi vận hành hợp lệ**, cần giữ để theo dõi retry.
- Trong **bảng event chuẩn hóa**, hai dòng cùng `event_id` thường là **lỗi tính duy nhất** nếu hợp đồng yêu cầu một sự kiện một dòng.
- Trong **bảng current state**, nhiều bản ghi cùng `transaction_id` có thể do replay không idempotent, hoặc do cố tình lưu nhiều phiên bản nhưng quên đưa `version_id` vào grain.

Không xóa bản ghi raw chỉ vì hai hàng giống nhau. Hãy xác định **tầng dữ liệu** và **điều kiện uniqueness được cam kết**.

### 2.2. Tình huống cùng khóa nhưng payload khác

Trong ví dụ đầu bài, ba dòng T-02 có `amount_vnd` lần lượt 200.000, 200.000 và 210.000. Đó **không đơn giản là ba bản sao**. Có thể:

- Bản ghi 210.000 là bản **điều chỉnh có hiệu lực sau** nhưng bảng quên kiểm soát phiên bản.
- Dữ liệu bị **ghi đè một phần** khi job retry.
- Producer tái sử dụng khóa sự kiện trong khi nội dung khác, vi phạm contract.
- Khác biệt đến từ **đơn vị hoặc biến đổi** không nhất quán.

Đếm nhóm trùng chỉ phát hiện vấn đề **cardinality**. Phát hiện payload mâu thuẫn cần thêm rule consistency/accuracy, phiên bản, nguồn sự kiện và bằng chứng. **Không chọn `MIN(amount)`, `MAX(amount)` hoặc dòng mới nhất làm sự thật nếu chưa có chính sách**.

## 3. Bốn loại “trùng” cần phân biệt khi profiling

| Loại | Khái niệm | Khả năng xử lý |
| --- | --- | --- |
| **Exact row duplicate** | Các trường nghiệp vụ và khóa giống nhau trong cùng phạm vi | Có thể là replay; vẫn cần xem metadata và lịch sử trước khi khử |
| **Duplicate key, same payload** | Cùng khóa duy nhất, cùng payload đã canonical hóa | Nghi ngờ replay/idempotency, nhưng hash hoặc canonicalization cần được thẩm định |
| **Duplicate key, conflicting payload** | Cùng khóa duy nhất nhưng khác ít nhất một thuộc tính | Cần điều tra version, cập nhật, nguồn có thẩm quyền; không tự xóa |
| **Potential duplicate entity** | Khác khóa nhưng có thể biểu diễn cùng một người/thực thể | Bài toán entity resolution/fuzzy matching; chưa được chứng minh trùng |

Ví dụ hai khách hàng `customer_id=C-1` và `C-2` có cùng họ tên **không đủ** để kết luận cùng một người. Ngược lại, cùng `order_id=123` ở hai tenant khác nhau cũng không thể xem là trùng nếu ID chỉ duy nhất trong tenant. **Duplicate-key detection** là kiểm tra một ràng buộc chính thức; **potential-duplicate detection** thường là phân tích ứng viên, cần cơ chế xác minh.

### 3.1. “Dòng vật lý” khác “thực thể logic”

Một bảng sau `JOIN` có thể chứa nhiều dòng cho một giao dịch chỉ vì liên kết với các bảng một-nhiều. Nếu chỉ đếm `COUNT(*)` trên kết quả join, bạn đang đo **dòng kết quả của phép join**, không nhất thiết là số giao dịch ở nguồn.

Ví dụ một đơn có 3 dòng hàng, 2 mã ưu đãi; join trực tiếp hai bảng con có thể sinh **6 dòng cho một đơn**. Đây có thể là lỗi mô hình join, không phải sáu bản ghi đơn bị lặp tại nguồn. Nên đo uniqueness **trước** các phép join hoặc nhóm lại đúng grain đã công bố.

## 4. Hệ thống chỉ số: từ số nhóm đến số dòng dư

Xét tập các bản ghi **đủ điều kiện đánh giá** sau khi cố định snapshot, grain và phạm vi. Giả sử có `K` khóa phân biệt, kích thước mỗi nhóm khóa là `n_i ≥ 1`, và:

\[
N=\sum_{i=1}^{K}n_i.
\]

Định nghĩa:

\[
D=\sum_{i=1}^{K}\mathbb{1}(n_i\ge2)
\quad \text{(số nhóm khóa trùng)}.
\]

\[
R_{\mathrm{dup}}=
\sum_{i:n_i\ge2}n_i
\quad \text{(số dòng thuộc nhóm trùng)}.
\]

\[
E=\sum_{i=1}^{K}\max(n_i-1,0)
=N-K
\quad \text{(số dòng vượt quy tắc một dòng/khóa)}.
\]

\[
S=\sum_{i=1}^{K}\mathbb{1}(n_i=1)
=K-D.
\]

Vì mỗi nhóm trùng có một đại diện về mặt **số lượng**, ta có bất biến quan trọng:

\[
\boxed{R_{\mathrm{dup}}=E+D}.
\]

Trong kiểm tra tự động, nếu `rows_in_duplicate_groups ≠ excess_rows + duplicate_groups` thì nhiều khả năng code tổng hợp đang dùng **mẫu số không đồng nhất** hoặc đếm lặp nhóm.

### 4.1. Năm chỉ số nên đặt tên riêng

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| `duplicate_group_count` | `D` | Bao nhiêu khóa bị lặp |
| `rows_in_duplicate_groups` | `R_dup` | Bao nhiêu dòng nằm trong các nhóm bị lặp |
| `excess_row_count` | `E=N-K` | Bao nhiêu dòng vượt định mức một dòng/khóa |
| `duplicate_group_rate` | `D/K` | Tỷ lệ **nhóm khóa** có nhiều hơn một dòng |
| `rows_in_duplicate_groups_rate` | `R_dup/N` | Tỷ lệ **dòng** nằm trong nhóm trùng |
| `excess_row_rate` | `E/N` | Tỷ lệ dòng vượt giới hạn tính trên dòng đã đánh giá |
| `unique_key_ratio` | `K/N` | Tỷ lệ khóa phân biệt so với số dòng; `1 - excess_row_rate` |

**Cảnh báo về `unique_key_ratio`:** Nó không tương đương “tỷ lệ bản ghi không bị trùng”, vì `K` bao gồm **cả khóa của nhóm trùng**. Tỷ lệ các dòng thuộc nhóm chỉ có đúng một dòng là `S/N`. Với ví dụ 12 dòng: `K/N=7/12≈58,33%` nhưng `S/N=5/12≈41,67%`.

### 4.2. Nếu không có nhóm nào hoặc không có dòng?

- Nếu `N=0`, `K=0`, `D=0`, các **số đếm** vẫn bằng 0. Nhưng `E/N` và `D/K` **không xác định**; không tự biến thành “100% đạt uniqueness”.
- Nếu `N>0` mà mỗi khóa xuất hiện một lần, `D=R_dup=E=0`; các tỷ lệ trùng = 0%.
- Nếu một khóa có `100` dòng và các khóa khác chỉ một dòng, `D` có thể chỉ là 1 nhưng `E` và `R_dup` lớn. Vì vậy cần cả **số nhóm** và **số dòng ảnh hưởng**.

### 4.3. Hai dữ liệu có cùng số dòng dư nhưng khác mức phân tán

Tập A có **một nhóm kích thước 6** và nhiều nhóm đơn. Tập B có **năm nhóm kích thước 2** và nhiều nhóm đơn. Cả hai có thể có `E=5` nếu tổng số dòng và số nhóm phù hợp, nhưng:

- Tập A: `D=1`, lỗi tập trung ở một khóa; có thể là một sự kiện bị replay nhiều lần.
- Tập B: `D=5`, lỗi rải trên nhiều khóa; có thể là lỗi idempotency toàn luồng.

Nếu chỉ nhìn `excess_row_rate`, ta không thấy bản chất sự cố. Nên đo thêm:

- **Phân bố kích thước nhóm**: bao nhiêu nhóm kích thước 2, 3, 4, …?
- **`max_duplicate_group_size`**: nhóm lớn nhất có mấy dòng?
- **`p95_duplicate_group_size`** trên **các nhóm trùng** nếu có đủ số nhóm để percentile có ý nghĩa.
- **Top nhóm theo quy mô và mức ảnh hưởng** (số tiền, độ ưu tiên nghiệp vụ), không chỉ theo số dòng.

## 5. Phạm vi và mẫu số: sai ở đây thì mọi tỷ lệ đều sai

Một chỉ số nên được xác định bằng bộ ngữ cảnh:

```text
dataset + snapshot_id + grain + business_key
+ source_system/tenant + business_window
+ inclusion_policy + normalization_version
+ rule_id/rule_version + as_of
```

### 5.1. Chọn toàn tập đúng thời điểm

Trong một bảng lưu nhiều snapshot, `COUNT(*)` trên **toàn bộ lịch sử** sẽ khiến các đơn xuất hiện lặp lại theo thời gian, dù từng snapshot hoàn toàn duy nhất. Nếu quy tắc là “mỗi order chỉ có một dòng **trong snapshot hiện hành**”, phải lọc `snapshot_id` trước khi nhóm khóa.

Ngược lại, nếu quy tắc là “mỗi event ID của producer không được tái sử dụng **trên toàn bộ lịch sử**”, chỉ nhóm trong từng partition ngày có thể **bỏ lọt trùng xuyên ngày**. Cửa sổ kiểm tra phải theo **phạm vi tính duy nhất của khóa**.

### 5.2. Chọn khóa hợp thành

`transaction_id='T-101'` có thể được dùng bởi cả tenant A và tenant B. Nếu hợp đồng nói duy nhất theo `(tenant_id, transaction_id)`, nhóm theo `transaction_id` đơn lẻ sẽ tạo nhóm trùng giả.

Ngược lại, nếu lỡ đưa `ingested_at` hoặc `row_id` vào khóa nghiệp vụ, mỗi lần replay lại trở thành khóa khác, khiến số nhóm trùng biến mất. Khóa phải biểu diễn **định danh logic cần duy nhất**, không chứa thuộc tính được tạo lại mỗi lần nhận.

### 5.3. Thiếu khóa không phải một nhóm trùng khổng lồ

SQL `GROUP BY` sẽ gộp các giá trị `NULL` thành một nhóm cho mục đích group. Nhưng hai dòng `transaction_id=NULL` **không đủ bằng chứng** rằng chúng là cùng một giao dịch. Chúng có thể là hai giao dịch khác nhau cùng thiếu ID.

Thiết kế đúng:

- Các bản ghi thiếu thành phần khóa đi vào nhóm **`INCOMPLETE_KEY`** hoặc rule completeness riêng.
- Tập **`eligible_rows`** chỉ gồm dòng có khóa đủ dùng theo contract.
- Đếm `incomplete_key_rows` và công bố `key_coverage=eligible_rows/target_rows`.
- Chỉ tính `D, R_dup, E` trên tập đủ khóa; không tự gộp tất cả `NULL` thành một “nhóm trùng”.
- Nếu hợp đồng cho phép null ở một phần khóa và có **quy tắc xác định tương đương riêng**, phải giải thích quy tắc đó thay vì dùng mặc định SQL.

Ví dụ trong batch 1.000 dòng, có 20 dòng thiếu `transaction_id` và 980 dòng có khóa đầy đủ. Nếu số dòng dư trong 980 dòng là 10, công bố `excess_row_rate=10/980≈1,02%` **trên eligible**, đồng thời `key_coverage=980/1000=98%`. Không dùng `10/1000` rồi che 20 dòng chưa thể đánh giá.

### 5.4. Chuẩn hóa khóa có thể đổi kết quả đếm

Các cặp `"tx-01"`/`"TX-01"`, `"00123"`/`"123"`, `"Á"`/`"A"`, `"TX-01 "`/`"TX-01"` **có thể là cùng hoặc khác định danh** tùy contract. Một quy tắc chuẩn hóa quá mạnh tạo trùng giả; không chuẩn hóa khi contract yêu cầu thì bỏ lọt trùng logic.

Giữ `raw_key` và `canonical_key` cùng `normalization_version`. Chỉ chuẩn hóa theo quy tắc được chủ sở hữu duyệt; không tự bỏ dấu/leading zero/case chỉ vì giúp giảm số khóa phân biệt.

## 6. Thiết kế bộ kết quả kiểm tra có bằng chứng

Thay vì chỉ trả `is_duplicate=true`, một rule nên tạo kết quả ở **hai grain**:

1. **`KEY_GROUP`**: một kết quả cho mỗi khóa có `group_size>=2`, kèm số dòng, số dòng dư và phân loại payload.
2. **`ROW`**: những dòng nào nằm trong nhóm trùng, tham chiếu tới group ID và vị trí theo thứ tự ổn định.

Ví dụ kết quả nhóm:

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE",
  "rule_version": "1.2.0",
  "dimension": "UNIQUENESS",
  "source_system": "payment-cdc",
  "dataset": "payment_current_snapshot",
  "snapshot_id": "payment-snap-20261210-1200",
  "scope_type": "KEY_GROUP",
  "scope_key": {"tenant_id": "A", "transaction_id": "T-02"},
  "group_size": 3,
  "excess_rows": 2,
  "outcome": "FAIL",
  "reason_code": "DUPLICATE_BUSINESS_KEY",
  "payload_relation": "CONFLICTING_PAYLOAD_REQUIRES_REVIEW",
  "evidence_row_refs": ["row-5", "row-6", "row-7"],
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z",
  "remediation_state": "OPEN"
}
```

Nếu payload nhạy cảm, không đưa nguyên văn dữ liệu khách hàng vào evidence công khai; chỉ lưu `row_ref`, field path, cờ khác biệt, metadata và liên kết kho bằng chứng có quyền truy cập. Không đánh dấu một dòng cụ thể là “dòng sai” nếu chưa có tiêu chí xác nhận đâu là bản ghi đại diện.

### 6.1. Kết quả cấp batch

```json
{
  "run_id": "dq-run-20261210-01",
  "rule_id": "DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE",
  "scope_type": "DATASET",
  "snapshot_id": "payment-snap-20261210-1200",
  "target_rows": 12,
  "eligible_rows": 12,
  "incomplete_key_rows": 0,
  "distinct_key_groups": 7,
  "duplicate_group_count": 2,
  "rows_in_duplicate_groups": 7,
  "excess_row_count": 5,
  "duplicate_group_rate_pct": "28.57",
  "rows_in_duplicate_groups_rate_pct": "58.33",
  "excess_row_rate_pct": "41.67",
  "as_of": "2026-12-10T05:00:00Z",
  "outcome": "FAIL"
}
```

Số liệu minh họa ở đây chỉ áp dụng cho **tập 12 dòng ở ví dụ**; trong hệ thống thật cần lưu thêm `source_commit_id`, cửa sổ, source manifest, phiên bản canonicalization và điều kiện bao gồm/bỏ qua bản ghi.

## 7. PostgreSQL: data profiling số lượng theo khóa

Giả sử bảng landing đã được quản lý theo snapshot:

```text
payment_current_snapshot(
    row_id BIGINT PRIMARY KEY,
    snapshot_id TEXT NOT NULL,
    source_system TEXT,
    tenant_id TEXT,
    transaction_id TEXT,
    payment_status TEXT,
    amount_vnd NUMERIC(18,0),
    payload_fingerprint TEXT,
    source_event_version BIGINT,
    received_at TIMESTAMPTZ,
    available_at TIMESTAMPTZ
)
```

**Giả định:** Mỗi snapshot mong muốn một bản ghi hiện hành cho mỗi cặp `(tenant_id, transaction_id)` **trong phạm vi toàn snapshot**, không nhóm thêm theo `source_system` nếu ID không được định nghĩa duy nhất theo từng nguồn. `row_id` là định danh vật lý, không được dùng để xác định trùng nghiệp vụ. `payload_fingerprint` chỉ là dấu hiệu phụ trợ về payload đã chuẩn hóa theo version; fingerprint giống nhau không phải chứng minh hai bản ghi chắc chắn cùng sự kiện.

### 7.1. Phân loại thiếu khóa trước khi nhóm

```sql
-- PostgreSQL. Snapshot đã chốt, được chọn theo cutoff cố định.
WITH scoped AS (
    SELECT *
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
)
SELECT
    source_system,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR transaction_id IS NULL
           OR BTRIM(transaction_id) = ''
    ) AS incomplete_key_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND transaction_id IS NOT NULL
          AND BTRIM(transaction_id) <> ''
    ) AS eligible_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
              AND transaction_id IS NOT NULL
              AND BTRIM(transaction_id) <> ''
        ) / NULLIF(COUNT(*), 0), 2
    ) AS key_coverage_pct
FROM scoped
GROUP BY source_system
ORDER BY source_system;
```

**Chú ý:** Phân nhóm ở đây theo `source_system` để chẩn đoán **mức thiếu khóa**. Nếu `(tenant_id,transaction_id)` chỉ duy nhất **trong từng source_system**, phải mở rộng khóa uniqueness sang `(source_system,tenant_id,transaction_id)`. Nếu khóa chỉ duy nhất trên **toàn bộ kho**, khi tính nhóm trùng **không đưa `source_system` vào group key**, nếu không có thể bỏ sót khóa được dùng lại sai giữa hai nguồn.

`BTRIM` dùng để phát hiện chuỗi trống/chỉ có dấu cách theo giả định hợp đồng. Nếu cần xử lý tab hoặc ký tự Unicode khác, phải chốt phép kiểm tra/chuẩn hóa phù hợp cả SQL và Java; không tự đồng nhất mọi ký tự whitespace giữa các runtime.

### 7.2. Truy vấn nhóm trùng, số dòng dư và ba tỷ lệ

```sql
WITH scoped AS (
    SELECT row_id, tenant_id, transaction_id, source_system
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
),
eligible AS (
    SELECT *
    FROM scoped
    WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
key_groups AS (
    SELECT
        tenant_id,
        transaction_id,
        COUNT(*) AS group_size
    FROM eligible
    GROUP BY tenant_id, transaction_id
),
agg AS (
    SELECT
        COUNT(*) AS distinct_key_groups,
        COALESCE(SUM(group_size), 0) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE group_size >= 2
        ) AS duplicate_group_count,
        COALESCE(SUM(group_size) FILTER (
            WHERE group_size >= 2
        ), 0) AS rows_in_duplicate_groups,
        COALESCE(SUM(group_size - 1), 0) AS excess_row_count,
        COALESCE(MAX(group_size), 0) AS max_group_size
    FROM key_groups
)
SELECT *,
    ROUND(
        100.0 * duplicate_group_count
        / NULLIF(distinct_key_groups, 0), 2
    ) AS duplicate_group_rate_pct,
    ROUND(
        100.0 * rows_in_duplicate_groups
        / NULLIF(eligible_rows, 0), 2
    ) AS rows_in_duplicate_groups_rate_pct,
    ROUND(
        100.0 * excess_row_count
        / NULLIF(eligible_rows, 0), 2
    ) AS excess_row_rate_pct,
    (rows_in_duplicate_groups =
        excess_row_count + duplicate_group_count)
        AS duplicate_count_identity_holds
FROM agg;
```

**Cách đọc:**

- `key_groups` là một dòng trên **mỗi khóa hợp lệ**, với `group_size` là số hàng vật lý xuất hiện.
- `duplicate_group_count` đếm **bao nhiêu khóa có `group_size>=2`**.
- `rows_in_duplicate_groups` cộng **tất cả** dòng của các nhóm trùng, kể cả một dòng có thể được giữ làm đại diện.
- `excess_row_count` cộng `group_size - 1` của **mọi nhóm**; với nhóm đơn đóng góp 0.
- `max_group_size` giúp phát hiện replay tập trung một khóa.
- `NULLIF` giữ các tỷ lệ là `NULL` khi mẫu số bằng 0; kết quả batch rỗng không tự thành “đạt 100%”.
- Điều kiện cuối là **kiểm tra bất biến của chính phép đo**, phải là `true` khi CTE nhất quán.

Nếu dữ liệu có **20 dòng thiếu khóa**, ba tỷ lệ trên **không tính 20 dòng đó**. Ghép báo cáo `key_coverage` ở truy vấn 7.1 để tránh hiểu nhầm rằng toàn bộ dữ liệu đều được đánh giá uniqueness.

### 7.3. Liệt kê các nhóm trùng có quy mô lớn nhất

```sql
WITH eligible AS (
    SELECT *
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id,
    transaction_id,
    COUNT(*) AS group_size,
    COUNT(*) - 1 AS excess_rows,
    COUNT(DISTINCT payload_fingerprint)
        AS nonnull_fingerprint_count,
    COUNT(*) FILTER (
        WHERE payload_fingerprint IS NULL
    ) AS missing_fingerprint_rows,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM eligible
GROUP BY tenant_id, transaction_id
HAVING COUNT(*) >= 2
ORDER BY group_size DESC, tenant_id, transaction_id
LIMIT 100;
```

**Lưu ý:** `COUNT(DISTINCT payload_fingerprint)` **bỏ qua NULL**. Nếu `nonnull_fingerprint_count=1` nhưng có một số dòng `payload_fingerprint IS NULL`, chưa đủ bằng chứng để khẳng định payload mọi bản ghi đều giống nhau. Ngay cả khi tất cả fingerprint bằng nhau, việc canonicalization/version/hash phù hợp phải được kiểm chứng trước khi quy là bản sao chính xác. `first_received_at` và `last_received_at` cho thấy khoảng thời gian nhận lặp, không tự chứng minh bản ghi được tạo lặp ở producer.

### 7.4. Phân bố kích thước nhóm

```sql
WITH eligible AS (
    SELECT tenant_id, transaction_id
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
group_sizes AS (
    SELECT tenant_id, transaction_id,
           COUNT(*) AS group_size
    FROM eligible
    GROUP BY tenant_id, transaction_id
)
SELECT
    group_size,
    COUNT(*) AS number_of_key_groups,
    SUM(group_size) AS rows_covered,
    SUM(group_size - 1) AS excess_rows_covered
FROM group_sizes
GROUP BY group_size
ORDER BY group_size;
```

Ví dụ có một hàng `group_size=4, number_of_key_groups=1` và một hàng `group_size=3, number_of_key_groups=1`; các nhóm đơn tạo hàng `group_size=1, number_of_key_groups=5`. Phân bố này giúp phát hiện sự thay đổi cấu trúc lỗi khi chỉ số tổng gần như không đổi.

## 8. PostgreSQL: từ nhóm trùng đến bằng chứng cấp dòng

Muốn người vận hành tìm được **những dòng cụ thể** mà không nhân số bản ghi, có thể dùng hàm cửa sổ:

```sql
WITH eligible AS (
    SELECT
        row_id,
        tenant_id,
        transaction_id,
        source_system,
        amount_vnd,
        payment_status,
        payload_fingerprint,
        source_event_version,
        received_at
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
),
ranked AS (
    SELECT e.*,
        COUNT(*) OVER (
            PARTITION BY tenant_id, transaction_id
        ) AS group_size,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, transaction_id
            ORDER BY received_at NULLS LAST, row_id
        ) AS position_in_group
    FROM eligible AS e
)
SELECT
    row_id,
    tenant_id,
    transaction_id,
    source_system,
    group_size,
    group_size - 1 AS group_excess_rows,
    position_in_group,
    source_event_version,
    received_at,
    payload_fingerprint
FROM ranked
WHERE group_size >= 2
ORDER BY tenant_id, transaction_id, position_in_group;
```

**Điểm cần hiểu chính xác:** `position_in_group=1` là vị trí **theo một thứ tự kỹ thuật** trong ảnh chụp, **không chứng minh đó là bản ghi đúng hoặc bản ghi cần giữ**. Một sự kiện tới muộn có thể là phiên bản nghiệp vụ hợp lệ hơn; dòng nhận sớm có thể có payload sai. `ROW_NUMBER` giúp tái hiện thứ tự bằng chứng, nhưng **không phải chính sách dedup/sửa dữ liệu**.

### 8.1. Tạo evidence tham chiếu nhóm và số dòng, không log payload nhạy cảm

Nếu nhóm trùng có hàng triệu lần replay, không nên nhét toàn bộ `row_id` vào một JSON hay log. Lưu **group ID, tổng số dòng, ID tham chiếu tới bảng chi tiết**, và có thể lấy vài dòng mẫu:

```sql
WITH ranked AS (
    SELECT
        row_id, tenant_id, transaction_id,
        COUNT(*) OVER (
            PARTITION BY tenant_id, transaction_id
        ) AS group_size,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, transaction_id
            ORDER BY row_id
        ) AS sample_rank
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id, transaction_id,
    MAX(group_size) AS group_size,
    MAX(group_size) - 1 AS excess_rows,
    ARRAY_AGG(row_id ORDER BY row_id)
        FILTER (WHERE sample_rank <= 3) AS sampled_row_refs
FROM ranked
WHERE group_size >= 2
GROUP BY tenant_id, transaction_id
ORDER BY group_size DESC, tenant_id, transaction_id;
```

**Giới hạn:** ba `row_id` chỉ là **mẫu có chủ đích**, không đại diện thống kê cho toàn bộ payload của nhóm. Nếu lưu `sampled_row_refs`, vẫn cần khả năng tra **toàn bộ group** ở kho có phân quyền để xử lý sự cố. Trong môi trường nhiều tenant hoặc dữ liệu nhạy cảm, kiểm soát việc hiển thị `transaction_id` và quyền tra cứu theo `tenant_id`.

## 9. Nhận diện bản sao giống nhau và cùng khóa nhưng mâu thuẫn

Một phần quan trọng của báo cáo uniqueness là **phân loại nhóm trùng trước khi chọn phương án xử lý**.

| Nhóm | Dấu hiệu gợi ý | Không được kết luận vội |
| --- | --- | --- |
| `POSSIBLE_REDELIVERY` | Cùng khóa, cùng `producer_event_id` và cùng fingerprint theo version | Chưa đủ để xóa raw delivery log |
| `CONFLICTING_VALUES` | Cùng khóa nhưng khác amount/status hoặc phiên bản payload | Không biết ngay bên nào đúng |
| `MULTIPLE_VERSIONS` | Cùng ID nhưng `version_id`/`valid_from` khác | Có thể hợp lệ nếu bảng là lịch sử |
| `KEY_REUSE` | Cùng khóa nhưng metadata producer hoặc thực thể khác | Có thể vi phạm contract định danh |
| `UNCERTAIN_PAYLOAD` | Fingerprint thiếu, quá trình canonicalization không được biết | Không tự gọi là “exact duplicate” |

### 9.1. Ví dụ kiểm tra mâu thuẫn số tiền

```sql
WITH eligible AS (
    SELECT tenant_id, transaction_id, amount_vnd, payment_status
    FROM payment_current_snapshot
    WHERE snapshot_id = 'payment-snap-20261210-1200'
      AND available_at <= TIMESTAMPTZ '2026-12-10 12:00:00+07'
      AND tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
      AND transaction_id IS NOT NULL
      AND BTRIM(transaction_id) <> ''
)
SELECT
    tenant_id, transaction_id,
    COUNT(*) AS group_size,
    COUNT(DISTINCT amount_vnd)
        AS distinct_nonnull_amounts,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL)
        AS missing_amount_rows,
    COUNT(DISTINCT payment_status)
        AS distinct_nonnull_statuses,
    COUNT(*) FILTER (WHERE payment_status IS NULL)
        AS missing_status_rows
FROM eligible
GROUP BY tenant_id, transaction_id
HAVING COUNT(*) >= 2
ORDER BY group_size DESC, tenant_id, transaction_id;
```

**Không coi `COUNT(DISTINCT amount_vnd)=1` là đã chắc chắn cùng payload** khi có dòng `amount_vnd=NULL`, vì `COUNT(DISTINCT)` bỏ qua null. Ngay cả khi mọi số tiền bằng nhau, các trường khác như currency, trạng thái hoặc source version có thể khác. Nếu cần bằng chứng chính xác hơn, so **tập trường có ngữ nghĩa** theo phiên bản chuẩn hóa và kho lưu bằng chứng bảo mật.

### 9.2. Nếu grain là bảng lịch sử SCD Type 2

Trong bảng lịch sử khách hàng, hai dòng cùng `customer_id` nhưng `valid_from` khác nhau thường được phép cùng tồn tại. Các rule phù hợp có thể là:

- **Duy nhất `(customer_id, valid_from)`** trong kho phiên bản.
- **Đúng một bản ghi current** tại một thời điểm `as_of`, nếu hợp đồng không cho nhiều phiên bản hiện hành.
- **Không chồng lấn khoảng hiệu lực `[valid_from,valid_to)`** cho cùng khách nếu lịch sử chỉ cho một giá trị tại một thời điểm.

Đây là ba quy tắc **khác nhau**. Việc thấy hai dòng cùng `customer_id` không đủ để gọi chúng là trùng; phải biết **grain, version và hiệu lực thời gian**.

## 10. Java 17+: đo đầy đủ số nhóm và số dòng dư

Ví dụ dưới đây triển khai các công thức `N, K, D, R_dup, E` từ một tập bản ghi của **một snapshot đã chốt**. Mã sử dụng bản ghi Java (`record`) và `Map<Key,List<Row>>` để gom theo khóa hợp thành. Các trường thiếu khóa được đếm riêng, **không** gom thành một nhóm trùng.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class DuplicateMetrics {
    record Key(String tenantId, String transactionId) {}

    record Row(
        long rowId,
        String tenantId,
        String transactionId,
        String payloadFingerprint
    ) {
        Key businessKey() {
            return new Key(tenantId, transactionId);
        }
    }

    enum GroupEvidence {
        CONSISTENT_FINGERPRINT,
        CONFLICTING_FINGERPRINT,
        FINGERPRINT_INCOMPLETE
    }

    record DuplicateGroup(
        Key key,
        long groupSize,
        long excessRows,
        GroupEvidence evidence,
        List<Long> rowRefs
    ) {}

    record Summary(
        long targetRows,
        long eligibleRows,
        long incompleteKeyRows,
        long distinctKeyGroups,
        long duplicateGroupCount,
        long rowsInDuplicateGroups,
        long excessRowCount,
        long maxGroupSize,
        List<DuplicateGroup> duplicateGroups
    ) {
        double duplicateGroupRatePct() {
            return distinctKeyGroups == 0 ? Double.NaN
                : 100.0 * duplicateGroupCount / distinctKeyGroups;
        }
        double rowsInDupGroupsRatePct() {
            return eligibleRows == 0 ? Double.NaN
                : 100.0 * rowsInDuplicateGroups / eligibleRows;
        }
        double excessRowRatePct() {
            return eligibleRows == 0 ? Double.NaN
                : 100.0 * excessRowCount / eligibleRows;
        }
    }

    static boolean missing(String keyPart) {
        return keyPart == null || keyPart.isBlank();
    }

    static Summary evaluate(List<Row> rows) {
        Objects.requireNonNull(rows);
        Map<Key, List<Row>> groups = new HashMap<>();
        long incomplete = 0;

        for (Row row : rows) {
            Objects.requireNonNull(row);
            if (missing(row.tenantId())
                    || missing(row.transactionId())) {
                incomplete++;
                continue;
            }
            groups.computeIfAbsent(
                row.businessKey(), ignored -> new ArrayList<>()
            ).add(row);
        }

        long eligible = rows.size() - incomplete;
        long duplicatedGroups = 0;
        long rowsInDuplicateGroups = 0;
        long excessRows = 0;
        long maxSize = 0;
        List<DuplicateGroup> duplicates = new ArrayList<>();

        for (Map.Entry<Key, List<Row>> entry : groups.entrySet()) {
            List<Row> groupRows = entry.getValue();
            long size = groupRows.size();
            maxSize = Math.max(maxSize, size);
            if (size < 2) {
                continue;
            }
            duplicatedGroups++;
            rowsInDuplicateGroups += size;
            excessRows += size - 1;

            Set<String> fingerprints = new HashSet<>();
            boolean hasMissingFingerprint = false;
            List<Long> rowRefs = new ArrayList<>();
            for (Row row : groupRows) {
                rowRefs.add(row.rowId());
                if (missing(row.payloadFingerprint())) {
                    hasMissingFingerprint = true;
                } else {
                    fingerprints.add(row.payloadFingerprint());
                }
            }
            rowRefs.sort(Long::compare);
            GroupEvidence evidence = hasMissingFingerprint
                ? GroupEvidence.FINGERPRINT_INCOMPLETE
                : (fingerprints.size() == 1
                    ? GroupEvidence.CONSISTENT_FINGERPRINT
                    : GroupEvidence.CONFLICTING_FINGERPRINT);
            duplicates.add(new DuplicateGroup(
                entry.getKey(), size, size - 1,
                evidence, List.copyOf(rowRefs)
            ));
        }
        duplicates.sort((a, b) -> {
            int bySize = Long.compare(b.groupSize(), a.groupSize());
            if (bySize != 0) return bySize;
            int byTenant = a.key().tenantId()
                .compareTo(b.key().tenantId());
            if (byTenant != 0) return byTenant;
            return a.key().transactionId()
                .compareTo(b.key().transactionId());
        });

        if (eligible - groups.size() != excessRows
                || rowsInDuplicateGroups
                   != excessRows + duplicatedGroups) {
            throw new IllegalStateException(
                "Duplicate count invariants violated"
            );
        }
        return new Summary(
            rows.size(), eligible, incomplete, groups.size(),
            duplicatedGroups, rowsInDuplicateGroups,
            excessRows, maxSize, List.copyOf(duplicates)
        );
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row(1, "A", "T-01", "same-01"),
            new Row(2, "A", "T-01", "same-01"),
            new Row(3, "A", "T-01", "same-01"),
            new Row(4, "A", "T-01", "same-01"),
            new Row(5, "A", "T-02", "same-02"),
            new Row(6, "A", "T-02", "same-02"),
            new Row(7, "A", "T-02", "different-02"),
            new Row(8, "A", "T-03", "h03"),
            new Row(9, "A", "T-04", "h04"),
            new Row(10, "A", "T-05", "h05"),
            new Row(11, "A", "T-06", "h06"),
            new Row(12, "A", "T-07", "h07")
        );
        Summary m = evaluate(rows);
        System.out.println(m.targetRows());            // 12
        System.out.println(m.distinctKeyGroups());     // 7
        System.out.println(m.duplicateGroupCount());   // 2
        System.out.println(m.rowsInDuplicateGroups()); // 7
        System.out.println(m.excessRowCount());         // 5
        System.out.printf("%.2f%%%n", m.excessRowRatePct());
        // 41.67%
    }
}
```

### Giải thích những quyết định trong Java

- `Key` là khóa hợp thành bất biến. `rowId` chỉ dùng làm tham chiếu bằng chứng, không đi vào khóa nhóm.
- Dòng thiếu `tenantId` hoặc `transactionId` được ghi vào `incompleteKeyRows`, không biến tất cả thành một khóa null.
- `eligibleRows=N`, `distinctKeyGroups=K` và `excessRows=E` được đối chiếu lại bằng **hai bất biến**, giúp phát hiện lỗi cài đặt.
- `Double.NaN` ở tỷ lệ có mẫu số bằng 0 là tín hiệu **không xác định**, không phải một tỷ lệ 0% hoặc 100%. Tầng API nên biểu diễn bằng `null`/`NOT_EVALUABLE`, không xuất JSON NaN nếu serializer không hỗ trợ số đặc biệt.
- Kết quả fingerprint chỉ là **dấu hiệu so dấu vân tay**. Cùng fingerprint không tự chứng minh hai payload hoàn toàn bằng nhau hoặc có thể xóa an toàn; cần biết thuật toán, canonicalization, version và nguồn bằng chứng.
- Ví dụ giữ mọi `rowRef` trong bộ nhớ để dễ học; dữ liệu lớn nên lưu danh sách ở kho chi tiết có phân quyền và chỉ xuất mẫu nhóm giới hạn vào dashboard.
- `HashMap` không bảo đảm thứ tự; mã chủ động sắp nhóm theo kích thước/khóa và `rowRefs` theo ID để kết quả có thứ tự ổn định.
- Đoạn mã **không chọn “bản ghi đúng để giữ”** và không sửa/xóa dữ liệu. Đó là công việc của chính sách khắc phục riêng.

### 10.1. Lưu ý tương đương SQL và Java

Hai engine có thể cho kết quả khác khi chuẩn hóa khóa:

- SQL `BTRIM` mặc định xử lý một tập ký tự dấu cách; Java `String.isBlank()` có tập whitespace khác.
- PostgreSQL có collation/case sensitivity tùy cấu hình; Java `String.equals` so chuỗi theo nội dung ký tự.
- Một bên nhóm trên `tenant_id + transaction_id` nhưng bên kia lại thêm `source_system`.
- Một bên lọc snapshot/cutoff sau `GROUP BY` trong khi bên kia lọc trước.
- Một bên chỉ nhận bản ghi `FINALIZED` nhưng bên kia nhận cả bản ghi chưa chốt.

Vì vậy cần một **data contract thống nhất**, dataset test biên và `rule_version`/`normalization_version`. Nếu hai engine phát hiện số nhóm khác nhau, hãy xác minh lại **grain, tập đầu vào và chuẩn hóa**, không tự chọn một kết quả “đúng” theo cảm tính.

## 11. Phân vùng, streaming và tính duy nhất theo thời gian

### 11.1. Trùng xuyên partition

Nếu bảng được chia theo `ingest_date` nhưng `transaction_id` phải duy nhất trong toàn bộ thời gian lưu, một sự kiện nhận lại hôm sau sẽ xuất hiện ở partition khác. Chạy:

```sql
GROUP BY ingest_date, tenant_id, transaction_id
```

có thể báo **không có trùng** trong từng ngày, dù giao dịch được ghi hai lần trên toàn kho. Cần có **khóa duy nhất ở phạm vi đúng**, ví dụ index/key state toàn kỳ hoặc kiểm soát xuyên partition. Nếu ràng buộc chỉ là duy nhất theo ngày giao dịch, phải dùng `business_date` theo contract chứ không mặc định `ingest_date`.

### 11.2. Snapshot chưa hoàn tất và watermark

Trong streaming, một event đến muộn có thể làm một nhóm từ kích thước 1 thành kích thước 2. Nếu dashboard tính “số nhóm trùng hôm nay” trên cửa sổ đang mở, chỉ số có thể thay đổi mà không phải pipeline vừa phát sinh lỗi mới. Cần lưu:

1. `event_time_window` và `processing_as_of`.
2. `watermark`/`grace_period` và chính sách event đến muộn.
3. `source_snapshot_id` hoặc `source_offset`, `target_snapshot_id`, `rule_version`.
4. Trạng thái kỳ `OPEN`, `FINALIZED` hoặc `REVISED`.

Một nhóm trùng thấy trong batch chưa chốt có thể được cảnh báo sớm, nhưng báo cáo kiểm toán cần tính tại **cutoff được duyệt**. Nếu backfill thay đổi lịch sử, tạo **run/version mới**, giữ số đo gốc và ghi lý do revision.

### 11.3. Phân biệt số lượng tăng với chất lượng giảm

Khi số giao dịch tăng gấp 10 lần, `duplicate_group_count` có thể tăng dù **duplicate_group_rate** giảm. Ngược lại, một nhóm bị replay 10.000 lần sẽ làm `excess_row_rate` tăng mạnh nhưng `duplicate_group_count` chỉ tăng 1. Nên giám sát:

- **Count** cho khối lượng sự cố cần xử lý.
- **Rate** cho xu hướng tương đối khi mẫu số thay đổi.
- **Group-size distribution** để thấy lỗi tập trung hay phân tán.
- **Uniqueness evaluation coverage** để biết tỷ lệ đầu vào đã đủ khóa và đã chốt.
- **Source/partition breakdown** để định vị nguyên nhân.

## 12. Định nghĩa một bảng kết quả và cơ chế giám sát

Có thể lưu ba lớp:

```text
dq_uniqueness_runs(
    run_id,
    rule_id,
    rule_version,
    dataset,
    grain,
    snapshot_id,
    source_manifest_id,
    as_of,
    run_status,
    evaluated_at
)

dq_uniqueness_metrics(
    run_id,
    scope_type,
    scope_key,
    target_rows,
    eligible_rows,
    incomplete_key_rows,
    distinct_key_groups,
    duplicate_group_count,
    rows_in_duplicate_groups,
    excess_row_count,
    max_group_size
)

dq_duplicate_groups(
    run_id,
    rule_id,
    normalized_business_key_ref,
    group_size,
    excess_rows,
    payload_relation,
    evidence_ref,
    remediation_state
)
```

**Khóa idempotent:** mỗi `(run_id,rule_id,scope_type,canonical_scope_key)` chỉ có **một kết quả có hiệu lực**; một retry phải ghi đè đúng attempt đang xử lý hoặc tạo revision có kiểm soát. Nếu không, dashboard có thể đếm lại cùng nhóm qua các lần chạy và làm `D` tăng giả. Khi so qua nhiều snapshot, không cộng `duplicate_group_count` của các kỳ để suy ra số nhóm từng trùng trong toàn lịch sử nếu cùng khóa xuất hiện ở nhiều snapshot.

### 12.1. Các chỉ số trên dashboard

| Nhóm chỉ số | Ý nghĩa | Phân tách hữu ích |
| --- | --- | --- |
| `target_rows` | Tổng dòng thuộc scope gốc | `snapshot_id`, nguồn, ngày nghiệp vụ |
| `eligible_rows` và `key_coverage` | Bao nhiêu dòng có khóa đầy đủ để đánh giá | Nguồn, phiên bản schema |
| `duplicate_group_count` | Bao nhiêu khóa có hơn một dòng | Tenant, nguồn, partition |
| `rows_in_duplicate_groups` | Có bao nhiêu dòng nằm trong nhóm bị trùng | Theo mức ảnh hưởng |
| `excess_row_count` | Bao nhiêu dòng vượt quy tắc một dòng/khóa | Theo cửa sổ/nguyên nhân |
| `duplicate_group_rate` | Tỷ lệ nhóm khóa trùng | So xu hướng giữa snapshot cùng định nghĩa |
| `rows_in_duplicate_groups_rate` | Tỷ lệ dòng nằm trong nhóm trùng | Đo phạm vi bản ghi bị ảnh hưởng |
| `excess_row_rate` | Tỷ lệ dòng vượt định mức | Quan sát mức replay/dedup cần xử lý |
| `max_group_size` / phân bố `group_size` | Nhóm lớn bất thường và dạng lỗi | Tách replay diện rộng và nhóm phát lại liên tục |
| `conflicting_payload_group_count` | Số nhóm cùng khóa nhưng fingerprint/giá trị khác | Cần xác minh version, integrity |
| `quarantine_backlog` | Số nhóm chờ xử lý | Kèm tuổi tồn, severity và owner |

Một dashboard nên ghi rõ **định nghĩa đơn vị, mẫu số, snapshot/cutoff, rule version và phạm vi** ngay cạnh chỉ số. Ví dụ:

> `DQ.PAYMENT.CURRENT_TRANSACTION_UNIQUE` v1.2.0 — snapshot đã chốt 12:00 — 100.000 dòng đầu vào, 99.800 đủ khóa, 120 nhóm trùng, 400 dòng trong nhóm trùng, 280 dòng dư. `excess_row_rate=280/99.800≈0,281%` trên tập đủ khóa; `key_coverage=99.800/100.000=99,8%`.

Vì `400=280+120`, các số đếm nhất quán. Báo cáo còn phải chỉ rõ **200 dòng chưa đủ khóa**, không được gọi toàn bộ 100.000 dòng đã được kiểm tra uniqueness.

### 12.2. Cảnh báo và phân loại mức độ

Một policy cảnh báo có thể:

- **Cảnh báo khẩn** khi cùng `event_id` xuất hiện nhiều lần ở **bảng giao dịch đã chốt** và có nguy cơ nhân số tiền hoặc tạo vận đơn/giao dịch lặp.
- **Cách ly nhóm mâu thuẫn** khi một khóa có hai payload khác nhau; điều tra version, producer và nguồn có thẩm quyền trước khi quyết định giữ bản nào.
- **Cảnh báo mức quan sát** cho retry lặp trong raw delivery log nếu số lần gửi lại cao nhưng bảng kết quả chuẩn vẫn idempotent.
- **Theo dõi nhóm thiếu khóa** riêng, vì chúng có thể che lỗi uniqueness dù tỷ lệ trùng nhìn thấp.

Các ngưỡng như `0,1%` hay `1%` chỉ là ví dụ; SLA và phản ứng phải dựa vào **độ nghiêm trọng nghiệp vụ**. Trong tài chính, **một bản ghi lặp có khả năng ghi tiền hai lần** có thể quan trọng hơn hàng nghìn log telemetry bị phát lại hợp lệ.

## 13. Khắc phục trùng lặp: đo trước, quyết định sau

Một quy trình nên tách:

```mermaid
flowchart TD
    A["Snapshot + grain + khóa / cutoff"] --> B["Đếm nhóm theo khóa hợp lệ"]
    B --> C["Metrics: D, R_dup, E, coverage"]
    C --> D["Evidence KEY_GROUP + ROW"]
    D --> E{"Phân loại nhóm"}
    E -->|"Cùng payload / có dấu replay"| F["Kiểm tra producer/consumer idempotency"]
    E -->|"Payload mâu thuẫn"| G["Điều tra phiên bản, nguồn và hợp đồng"]
    E -->|"Nhiều version hợp lệ"| H["Xác định lại grain/history rule"]
    E -->|"Thiếu khóa"| I["Rule completeness + bổ sung ID"]
    F --> J["Khắc phục theo policy được duyệt"]
    G --> J
    H --> J
    I --> J
    J --> K["Backfill/idempotent reprocess"]
    K --> L["Re-evaluate + giữ lịch sử"]
```

### 13.1. Không dùng `DELETE` hoặc `DISTINCT` làm biện pháp đầu tiên

`SELECT DISTINCT *` chỉ loại các dòng giống nhau ở **mọi cột được chọn**; nó bỏ lọt cùng khóa nhưng khác `received_at` hoặc `amount_vnd`. `DISTINCT ON (business_key)` chọn một dòng theo thứ tự; nếu thứ tự không được định nghĩa bằng chính sách xác minh, ta có thể **giữ bản ghi sai và làm mất chứng cứ mâu thuẫn**.

Thứ tự xử lý an toàn hơn:

1. Xác định **khóa nghiệp vụ và grain** đã được phê duyệt.
2. Phân loại **trùng do replay** hay **nhiều version hợp lệ**; kiểm tra nhóm payload khác nhau.
3. Xác định **nguồn có thẩm quyền** và bằng chứng chọn đại diện (nếu cần).
4. Tạo tập dữ liệu **dẫn xuất/deduplicated view** có `survivor_rule_version` và `source_row_refs`; giữ nguyên raw.
5. Cách ly những nhóm không đủ bằng chứng thay vì ép còn một dòng.
6. Sửa nguyên nhân ở ingestion/consumer (idempotency key, unique constraint, partition key, retry) để không tái phát.
7. Chạy lại phép đo theo snapshot mới, báo tách **chất lượng đầu vào** và **chất lượng sau xử lý**.

### 13.2. Bản ghi dư về số lượng không đồng nghĩa dòng cần xóa

Trong một nhóm kích thước 5, `E=4` có nghĩa muốn đưa về đúng **một dòng/khóa** thì cần **giảm số dòng ở bảng dẫn xuất đi 4**, *nếu* hợp đồng đúng là một bản ghi. Nó **không** chỉ ra bốn `row_id` cụ thể được phép xóa.

Nếu không có chứng cứ bản đại diện, nhóm đó nên ở trạng thái `NEEDS_REVIEW`. Nếu `event_id` bị tái sử dụng cho **hai sự kiện thực tế khác nhau**, cách khắc phục có thể là **sửa định danh/grain**, không phải loại bỏ dữ liệu.

### 13.3. Kiểm soát ở nguồn và đích

- **Unique key/constraint** tại nơi phù hợp giúp ngăn nhiều bản ghi hiện hành cùng khóa, nhưng phải biết phạm vi partition và trạng thái/soft delete.
- **Idempotent consumer** dùng `producer_event_id`/`idempotency_key` đúng định nghĩa; retry không làm nhân số lần ghi kết quả.
- **MERGE/UPSERT** cần điều kiện phiên bản và conflict policy rõ, không âm thầm ghi đè payload mới nhất mà không xét thứ tự/cạnh tranh cập nhật.
- **CDC** cần quản lý sequence/offset, retry, transaction boundary và snapshot cutover; mất một offset cũng có thể gây vấn đề completeness.
- **Monitoring** vẫn cần dù có constraint: log raw và job trung gian có thể phát sinh trùng hoặc constraint bị vô hiệu hóa trong một số đường nạp.

## 14. Các bẫy làm số đo trùng bị sai

| Bẫy | Tác hại | Cách tránh |
| --- | --- | --- |
| Không xác định grain | Gắn nhãn trùng cho lịch sử nhiều version | Ghi rõ đối tượng/khóa, current hay history |
| Chỉ dùng `COUNT(*) - COUNT(DISTINCT id)` | Mất số nhóm và vị trí lỗi; NULL làm lệch | Group key, đếm `D`, `R_dup`, `E` riêng |
| Gọi `R_dup/N` là “tỷ lệ cần xóa” | Phóng đại số dòng dư | Dùng đúng `E/N` cho lượng vượt định mức |
| Gọi `E/N` là “tỷ lệ nhóm trùng” | Nhầm dòng với nhóm | Dùng `D/K` |
| Đưa `row_id`/`ingested_at` vào khóa | Replay luôn có khóa mới | Dùng khóa nghiệp vụ ổn định |
| Thiếu `tenant_id` trong khóa | Trùng giả giữa tenant | Khóa hợp thành đúng contract |
| `GROUP BY NULL` | Gom mọi bản ghi thiếu khóa thành nhóm trùng | Tách `INCOMPLETE_KEY` khỏi eligible |
| Tự `TRIM/UPPER` mọi ID | Tạo trùng giả hoặc làm mất leading zero | Canonicalization có version |
| Nhóm theo ngày ingest | Bỏ lọt replay xuyên ngày | Phạm vi uniqueness phù hợp key |
| Nhóm toàn bộ lịch sử current snapshots | Tạo trùng giả theo phiên bản snapshot | Lọc đúng snapshot trước group |
| Đếm trùng sau join 1–n | Nhân dòng kỹ thuật thành lỗi nghiệp vụ | Đo trước join hoặc ở đúng grain |
| `DISTINCT *` để sửa | Che exact replay nhưng bỏ lỗi khác payload | Phân loại nhóm và giữ evidence |
| Chọn `MIN/MAX` làm survivor | Có thể giữ giá trị sai | Nguồn/version/cutoff có thẩm quyền |
| Đếm bản ghi bị ảnh hưởng qua nhiều rule | Một dòng bị đếm lại | Distinct row/group đúng run/grain |
| Tính tỷ lệ khi `N=0` thành 100% | Báo “đạt” dù không có dữ liệu | Rate `NULL` và coverage/rundata riêng |
| Chỉ nhìn số nhóm `D` | Một khóa replay 10.000 lần không nổi bật | Theo dõi `R_dup`, `E`, `max_group_size` |
| Tỷ lệ giảm sau quarantine | Che lỗi đầu vào do đổi mẫu số | Công bố raw vs after-treatment |
| Không version/manifest | Khó giải thích số liệu thay đổi | Lưu snapshot, as-of, rule và source lineage |

## 15. Bài tập tình huống

Một kho phân tích lưu dữ liệu **một dòng trạng thái hiện hành / giao dịch / tenant** ở snapshot cuối ngày. Bạn nhận bảng có:

| `row_id` | Tenant | Transaction | Amount VND | Payload fingerprint |
| ---: | --- | --- | ---: | --- |
| 1 | A | P-01 | 100000 | h1 |
| 2 | A | P-01 | 100000 | h1 |
| 3 | A | P-02 | 250000 | h2 |
| 4 | A | P-02 | 250000 | h2 |
| 5 | A | P-02 | 260000 | h3 |
| 6 | A | P-03 | 50000 | h4 |
| 7 | B | P-01 | 80000 | h5 |
| 8 | B | P-02 | 90000 | h6 |
| 9 | B | P-02 | 90000 | h6 |
| 10 | B | P-04 | 20000 | h7 |
| 11 | B | `NULL` | 30000 | h8 |
| 12 | A | `NULL` | 40000 | h9 |

Quy tắc: `(tenant_id, transaction_id)` phải duy nhất trong snapshot, trường ID bắt buộc; mỗi bản ghi `NULL` ở transaction ID là **chưa đủ khóa để đánh giá uniqueness**.

### Câu hỏi

1. Tính `target_rows`, `incomplete_key_rows`, `eligible_rows`, `distinct_key_groups`, `duplicate_group_count`, `rows_in_duplicate_groups`, `excess_row_count`.
2. Tính `key_coverage`, `duplicate_group_rate`, `rows_in_duplicate_groups_rate` và `excess_row_rate`. Ghi rõ mỗi mẫu số.
3. Nhóm `(A,P-02)` có hai fingerprint `h2` và `h3`; bạn có thể chọn amount **250.000 VND** theo số đông rồi xóa dòng 260.000 không? Cần biết thêm gì?
4. Hai dòng `(A,P-01)` có fingerprint giống nhau. Có thể khẳng định đó là hai lần giao lại cùng sự kiện không? Cần metadata nào để xác minh?
5. Vì sao `(A,P-01)` và `(B,P-01)` **không** được gộp vào một nhóm trùng?
6. Nếu bảng còn giữ 30 snapshot lịch sử và mỗi giao dịch xuất hiện mỗi ngày, nên lọc gì trước khi group? Khi nào lại phải kiểm tra trùng xuyên snapshot?
7. Viết SQL trả `group_size`, `excess_rows` và `sampled_row_refs` cho từng nhóm trùng. Cần hạn chế dữ liệu nào trong evidence?
8. Một job làm `JOIN` mỗi giao dịch với 3 dòng hàng; kết quả có 3 hàng cùng transaction ID. Đó có phải lỗi trùng ở bảng giao dịch nguồn không? Bạn kiểm tra bằng cách nào?
9. Producer chuyển từ ID viết hoa sang viết thường sau phát hành. Khi số nhóm trùng thay đổi, phải kiểm tra canonicalization và version thế nào?
10. Sau backfill, một nhóm trùng không còn xuất hiện ở snapshot mới. Có xóa kết quả `FAIL` của snapshot cũ không? Thiết kế `run_id`, `rule_version` và lịch sử remediation.

### Đáp án định hướng

Hai dòng có `transaction_id=NULL` không đủ điều kiện nhóm, nên:

- `target_rows=12`, `incomplete_key_rows=2`, `eligible_rows=10`.
- Các khóa đủ điều kiện là `(A,P-01)`, `(A,P-02)`, `(A,P-03)`, `(B,P-01)`, `(B,P-02)`, `(B,P-04)`, vậy `K=6`.
- Nhóm trùng `(A,P-01)` kích thước 2, `(A,P-02)` kích thước 3 và `(B,P-02)` kích thước 2. Vì vậy `D=3`, `R_dup=2+3+2=7`, `E=(2-1)+(3-1)+(2-1)=4`.
- `key_coverage=10/12≈83,33%`.
- `duplicate_group_rate=3/6=50%`.
- `rows_in_duplicate_groups_rate=7/10=70%`.
- `excess_row_rate=4/10=40%`.
- Kiểm tra bất biến `R_dup=E+D`: `7=4+3`.

**Kết luận nghiệp vụ:** Cùng fingerprint chỉ là dấu hiệu, chưa đủ để xóa raw; fingerprint khác ở cùng khóa cần điều tra version/nguồn có thẩm quyền. Không tự ghép tenant khác, không gộp null thành một thực thể, không xóa kết quả lịch sử khi đã khắc phục. Một dữ liệu có uniqueness rate tốt vẫn có thể thiếu khóa, sai số tiền hoặc đến muộn: cần theo dõi **các chiều chất lượng** khác cùng lúc.

## Checklist trước khi xuất bản chỉ số tính duy nhất

- [ ] Định nghĩa grain, khóa nghiệp vụ, namespace/tenant, phạm vi uniqueness và tầng dữ liệu.
- [ ] Chỉ rõ snapshot/partition/window, cutoff, trạng thái nguồn đã chốt và version của rule.
- [ ] Tách dòng thiếu khóa khỏi tập eligible và công bố `key_coverage`.
- [ ] Không dùng `row_id` hay timestamp ingest như thành phần khóa nghiệp vụ nếu nó đổi mỗi retry.
- [ ] Xác định chính sách chuẩn hóa khóa và lưu `normalization_version`.
- [ ] Đo đủ `N, K, D, R_dup, E`; kiểm tra `E=N-K` và `R_dup=E+D`.
- [ ] Báo `duplicate_group_rate=D/K`, `rows_in_duplicate_groups_rate=R_dup/N`, `excess_row_rate=E/N` với tên/mẫu số rõ.
- [ ] Nếu `N=0`/`K=0`, tỷ lệ tương ứng không xác định; không tự báo 100% đạt.
- [ ] Tách duplicate-key detection khỏi fuzzy entity matching và lịch sử nhiều version hợp lệ.
- [ ] Kiểm tra nhóm có payload xung đột, thiếu fingerprint và metadata retry/CDC.
- [ ] Lưu kết quả cấp `KEY_GROUP` và bằng chứng cấp `ROW`, giữ `row_refs` và quyền truy cập phù hợp.
- [ ] Đếm nhóm trùng trước mọi phép join 1–n; không để nhân bản kết quả do join hoặc retry.
- [ ] Không dùng `DISTINCT`, `DELETE` hoặc `MIN/MAX` để âm thầm chọn survivor không có căn cứ.
- [ ] Theo dõi `max_group_size`, phân bố kích thước, nguồn/partition và số nhóm tồn đọng.
- [ ] Phân biệt quality của dữ liệu đầu vào và quality sau dedup/quarantine.
- [ ] Giữ lịch sử `FAIL`, snapshot, rule version và remediation state; chạy lại có kiểm soát.

## Ghi nhớ

**Đo tính duy nhất** không chỉ là “đếm các dòng bị trùng”. Cần xác định **khóa và grain đúng**, tách **thiếu khóa** khỏi nhóm trùng, rồi công bố riêng **số nhóm trùng (`D`)**, **số dòng nằm trong nhóm trùng (`R_dup`)** và **số dòng vượt định mức (`E`)**. Các tỷ lệ **`D/K`**, **`R_dup/N`** và **`E/N`** đo những khía cạnh khác nhau; không dùng tên gọi mơ hồ “duplicate rate” cho tất cả. Trong **DATA_QUALITY**, PostgreSQL và Java giúp tự động hóa việc đo, còn bằng chứng, snapshot/version, mẫu số minh bạch và chính sách xử lý có căn cứ mới giúp phân biệt replay, cập nhật hợp lệ và dữ liệu sai mà không làm mất lịch sử nghiệp vụ.
