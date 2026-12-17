# Rà soát mã và đối soát kết quả trước khi công bố

## Mục tiêu học tập

Trong chương **Tái lập và tự động hóa** của module **DATA_ANALYTICS**, một kết quả phân tích chỉ hữu ích khi người khác có thể hiểu nó được tạo ra từ đâu, kiểm tra các phép biến đổi, tái chạy với cùng đầu vào và đối soát số liệu trước khi công bố. Một notebook chạy hết không đồng nghĩa kết quả đúng. Một biểu đồ khớp với dashboard cũng chưa chắc độc lập xác nhận vì cả hai có thể dùng chung một bảng nguồn bị sai.

Câu hỏi trọng tâm của bài:

> **Làm thế nào rà soát mã phân tích và đối soát dữ liệu, công thức, đầu ra trước khi công bố để kết quả có thể tái lập, kiểm tra và chịu được thay đổi trong quy trình tự động?**

Sau bài, người học có thể:

1. Xác định phạm vi review theo **câu hỏi kinh doanh, metric contract, nguồn dữ liệu và quyết định**.
2. Phân biệt **code review, data QA, analytical validation, reproducibility review và publication approval**.
3. Lập manifest cho mỗi lần chạy: commit, snapshot, query, parameters, environment, seed, thời gian và outputs.
4. Phân biệt dữ liệu bất biến theo snapshot với bảng nguồn luôn cập nhật.
5. Kiểm tra grain, khóa, uniqueness, nulls, schema, freshness, coverage và late-arriving records.
6. Đối soát control totals từ nguồn tới intermediate tables và kết quả cuối.
7. Thiết kế unit, contract, invariant, golden, integration, end-to-end và regression tests.
8. Review SQL/Python/R, notebook, pipeline và báo cáo với tiêu chí rõ ràng.
9. Phát hiện join fanout, filter leakage, denominator drift, double counting và sai lệch đơn vị.
10. Kiểm tra random seeds, nondeterminism, environment lock và versioning.
11. Review phân tích thử nghiệm, regression, forecasting và mô hình dự báo để phát hiện leakage.
12. Tự động hóa quality gates trước khi tạo báo cáo hoặc publish dashboard.
13. Viết review comments, evidence log và release notes đủ để audit.
14. Tái tạo ví dụ bằng PostgreSQL, Python/pandas và base R.
15. Hoàn thành 24 bài tập có đáp án về review và reconciliation.

> **Toàn bộ dữ liệu trong bài là giả lập**, chỉ dùng minh họa kỹ thuật. Không phải số liệu khách hàng, doanh thu hoặc vận hành thật của Rental App. Ví dụ không chứng minh tác động nhân quả. `SPECIAL_NOTE` được truyền rỗng; bài tập trung vào đề bài và phạm vi module DATA_ANALYTICS: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao phải review và đối soát trước khi công bố?

Một analyst có thể viết query đúng cú pháp nhưng:

- Đếm một booking nhiều lần sau khi nối payment attempts.
- Dùng bảng hiện tại để tái tạo báo cáo của tháng trước, dù status đã được cập nhật.
- Lọc theo outcome trước khi tính denominator.
- Chọn train/test split ngẫu nhiên cho dữ liệu thời gian và vô tình đưa tương lai vào train.
- Tính conversion rate bằng trung bình các tỷ lệ nhóm thay vì ratio of sums.
- Chạy notebook theo thứ tự cell đã lưu trong kernel, nhưng người khác restart kernel thì lỗi.
- Dùng một package version mới làm kết quả thay đổi.
- Chỉ kiểm tra tổng số dòng, không kiểm tra uniqueness hoặc missing segments.
- Công bố một p-value từ hàng trăm phép thử mà không ghi multiple comparisons.
- Dùng random seed cố định nhưng vẫn lấy input không cố định và gọi đó là reproducible.

**Review mã** hỏi cách triển khai có rõ, an toàn, bảo trì được và đúng logic không. **Đối soát phân tích** hỏi kết quả có khớp nguồn, định nghĩa, phép tính độc lập và kỳ vọng nghiệp vụ không. Hai việc bổ trợ nhau.

### 1.1. Năm lớp kiểm tra

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Business/metric review** | Kết quả có trả lời đúng câu hỏi và dùng đúng định nghĩa? | Metric contract, numerator/denominator, cohort |
| **Data review** | Input có đầy đủ, đúng grain, đúng thời điểm? | Snapshot ID, row counts, uniqueness, null checks |
| **Code review** | Query/script có đúng logic, rõ ràng và dễ bảo trì? | PR diff, SQL plan, function, notebook |
| **Analytical validation** | Kết luận có được kiểm bằng phép tính hoặc phương pháp độc lập? | Reconciliation, baseline, sensitivity, holdout |
| **Publication/operations review** | Đầu ra có thể tái tạo và có thể phát hành an toàn? | Manifest, automated tests, approval, artifact hash |

Không nên chỉ có một nhãn “reviewed” mà không cho biết **đã review điều gì và phạm vi nào**.

### 1.2. Một quy trình từ câu hỏi tới publication

~~~mermaid
flowchart TD
    A["Business question and decision"] --> B["Metric / estimand contract"]
    B --> C["Pin input snapshot and environment"]
    C --> D["Review source, grain and transformations"]
    D --> E["Run automated data and code tests"]
    E --> F["Reconcile independent control totals"]
    F --> G["Review statistical design and interpretation"]
    G --> H{"All required gates pass?"}
    H -- "No" --> I["Block release, record defect and owner"]
    I --> D
    H -- "Yes" --> J["Build versioned report and artifacts"]
    J --> K["Peer approval and publication"]
    K --> L["Monitor refresh, drift and restatements"]
~~~

Đây là **gating workflow**: nếu một kiểm tra trọng yếu thất bại, kết quả liên quan cần được đánh dấu blocked/provisional; không tiếp tục chỉ vì biểu đồ đã dựng xong.

## 2. Khóa câu hỏi và metric contract trước khi review code

Trước khi mở pull request, reviewer cần biết output nào đang được tính và nó sẽ hỗ trợ quyết định nào.

Một metric contract tối thiểu gồm:

| Trường | Ví dụ giả lập |
| --- | --- |
| Business question | Trong tháng, bao nhiêu booking có trạng thái paid tại snapshot? |
| Metric | Paid booking count và paid booking amount |
| Unit/grain | Một dòng cho mỗi `booking_id` |
| Numerator | Unique bookings có status `paid` |
| Denominator | Nếu báo paid share: tất cả created bookings cùng cohort/as-of |
| Time anchor | `created_at` theo tháng báo cáo |
| As-of cutoff | 2026-02-20 23:59:59 UTC |
| Inclusion | Booking tạo trong kỳ, không bị xóa theo policy |
| Status policy | Một status hiện hành cho mỗi booking tại snapshot |
| Currency | VND, số nguyên đồng |
| Exclusions | Test bookings và duplicate IDs theo rule được duyệt |
| Owner | Business metric owner + data owner |
| Version | `booking-paid-v1` |

**Không review một công thức mà không biết nó phải đại diện cho điều gì.** Cùng một cột `amount` có thể là gross booking value, captured payment, refund, net revenue hoặc expected value. Tên cột không thay thế định nghĩa nghiệp vụ.

### 2.1. Review estimand và population

Đối với phân tích thử nghiệm, cần biết:

- Đơn vị assignment: user, account, booking, store hay region?
- Population đủ điều kiện tại thời điểm nào?
- Treatment là assignment hay actual exposure?
- Outcome được đo trong cửa sổ nào?
- Có loại non-compliance, crossover hay missing outcomes không?
- Primary metric và guardrails nào được định trước?

Đối với dự báo:

- Forecast origin, horizon và frequency.
- Target variable và target availability time.
- Training window, validation window, test window.
- Baseline forecast.
- Loss function/metric.
- Những biến nào thực sự có sẵn tại thời điểm dự báo.

Review phải phát hiện nếu code đang trả lời **một câu hỏi khác** với câu hỏi được phê duyệt.

## 3. Reproducibility contract: mỗi lần chạy phải có danh tính

Một báo cáo không nên chỉ ghi “được tạo hôm nay”. Cần một **run manifest** để người khác có thể truy vết và tái tạo.

### 3.1. Các thành phần của manifest

| Thành phần | Nội dung cần lưu | Lý do |
| --- | --- | --- |
| Run ID | ID duy nhất của lần chạy | Liên kết log, output và review |
| Code revision | Git commit/tag hoặc source revision | Xác định chính xác mã |
| Input snapshot | Table snapshot, extract ID hoặc immutable object version | Không dùng nhầm dữ liệu đã thay đổi |
| Input hashes | Hash file/manifest nếu phù hợp | Phát hiện file bị thay thế |
| Query version | SQL file/revision, parameters | Truy lại logic lấy dữ liệu |
| Metric contract | Version và owner | Phát hiện thay đổi định nghĩa |
| Environment | Python/R, OS, packages, lockfile | Giảm khác biệt runtime |
| Parameters | Filters, dates, horizons, thresholds | Tái tạo cấu hình |
| Randomness | Seed, RNG algorithm, parallel settings | Kiểm soát stochastic steps |
| Time context | UTC cutoff, timezone báo cáo, run time | Tránh lệch ngày và cohort |
| Outputs | File names, row counts, hashes, schema | Xác nhận artifact |
| Logs | Test results, warnings, failures | Audit |
| Reviewer | Người review, phạm vi và thời điểm | Ownership |
| Publication version | Báo cáo/dashboard version | Truy lại điều đã phát hành |

### 3.2. Ví dụ manifest YAML

~~~yaml
run_id: analytics-2026-02-20-001
analysis_name: paid-booking-reconciliation
code_revision: "git:7f31a9c"
input_snapshot:
  booking_fact: "snapshot-2026-02-20T23:59:59Z"
  payment_attempt: "snapshot-2026-02-20T23:59:59Z"
metric_contract: "booking-paid-v1"
as_of_utc: "2026-02-20T23:59:59Z"
reporting_timezone: "Asia/Ho_Chi_Minh"
parameters:
  start_date: "2026-01-01"
  end_date_exclusive: "2026-03-01"
  currency: "VND"
environment:
  python: "3.x (pin exact patch in lockfile)"
  pandas: "pinned by environment lock"
randomness:
  seed: null
outputs:
  - "paid-booking-summary.csv"
  - "reconciliation-report.json"
review:
  status: "pending"
~~~

Manifest này là **ví dụ cấu trúc**, không tuyên bố package version hoặc commit revision thật. Trong production, thay placeholder bằng giá trị thực, không ghi `3.x` hay `pending` như một manifest hoàn chỉnh.

### 3.3. Snapshot bất biến và nguồn mutable

Nếu query chạy lại trên bảng có status hiện tại, một booking đã pending ngày 10/02 có thể thành paid ngày 18/02. Kết quả tháng 1 được tái tạo ngày 20/02 có thể khác kết quả đã gửi ngày 10/02.

Cần phân biệt:

- **Event time:** sự kiện xảy ra khi nào.
- **Ingestion/available time:** hệ thống biết sự kiện khi nào.
- **Snapshot/as-of:** trạng thái dữ liệu được phép dùng cho lần chạy.
- **Restatement:** công bố lại kết quả cũ khi có dữ liệu đến trễ hoặc sửa nguồn.

Một pipeline reproducible phải lưu snapshot hoặc cách tái tạo **as-of state**. Ghi ngày chạy mà không ghi cutoff không đủ.

## 4. Bộ dữ liệu giả lập để đối soát xuyên suốt

Giả sử analyst kiểm tra paid bookings trong hai tháng. Mọi dữ liệu đều là **toy data**. `booking_fact` có đúng một dòng cho mỗi booking, trạng thái được chốt theo snapshot **2026-02-20 23:59:59 UTC**.

### 4.1. Booking fact

| Booking ID | Created date | Account | Region | Channel | Booking amount (VND) | Status as-of |
| --- | --- | --- | --- | --- | ---: | --- |
| BK001 | 2026-01-05 | A01 | Bắc | Organic | 1.000.000 | paid |
| BK002 | 2026-01-08 | A02 | Bắc | Paid | 800.000 | cancelled |
| BK003 | 2026-01-12 | A01 | Nam | Organic | 1.200.000 | paid |
| BK004 | 2026-02-02 | A03 | Bắc | Paid | 900.000 | pending |
| BK005 | 2026-02-10 | A04 | Nam | Organic | 1.500.000 | paid |
| BK006 | 2026-02-15 | A02 | Nam | Paid | 600.000 | paid |

Định nghĩa:

- Một row = một `booking_id`.
- `booking_amount` là **giá trị booking**, không tự động gọi là recognized revenue.
- `status_asof` là trạng thái tại cutoff, không phải status cuối cùng trong tương lai.
- `paid` là status được đối soát theo toy contract; một booking paid có một captured payment tương ứng.
- `cancelled`, `paid`, `pending` loại trừ nhau và bao phủ cả sáu bookings.
- Currency là VND; amount là integer đồng, không phải triệu đồng.
- Account có thể tạo nhiều bookings; không được coi số bookings là số accounts.

### 4.2. Payment attempts: grain khác booking fact

| Attempt ID | Booking ID | Attempt status | Captured amount (VND) |
| --- | --- | --- | ---: |
| PA001 | BK001 | captured | 1.000.000 |
| PA002 | BK002 | failed | 0 |
| PA003 | BK003 | captured | 1.200.000 |
| PA004 | BK005 | captured | 1.500.000 |
| PA005 | BK006 | failed | 0 |
| PA006 | BK006 | captured | 600.000 |

Mỗi row ở đây là **một payment attempt**. BK006 có hai attempts; chỉ một attempt captured. BK004 chưa có payment attempt trong fixture.

### 4.3. Control totals đã tính từ fixture

| Control | Expected value |
| --- | ---: |
| Booking rows | 6 |
| Unique booking IDs | 6 |
| Distinct account IDs | 4 |
| Paid bookings | 4 |
| Cancelled bookings | 1 |
| Pending bookings | 1 |
| Sum booking amount | 6.000.000 VND |
| Paid booking amount | 4.300.000 VND |
| Cancelled booking amount | 800.000 VND |
| Pending booking amount | 900.000 VND |
| Captured payment amount | 4.300.000 VND |
| Payment attempt rows | 6 |
| Unique payment attempt IDs | 6 |

Các phương trình đối soát:

\[
6=4+1+1
\quad\text{(paid + cancelled + pending bookings).}
\]

\[
6.000.000
=4.300.000+800.000+900.000.
\]

\[
CapturedPayment=PaidBookingAmount=4.300.000.
\]

Đây là **expected controls** cho đúng fixture này. Trong dữ liệu thực, captured payments có thể khác booking amount do partial capture, fees, refunds, multi-currency hoặc payment allocation; khi đó cần reconciliation contract chi tiết hơn thay vì ép hai tổng bằng nhau.

## 5. Đối soát từ source tới report

Một kiểm tra tốt không chỉ xác nhận kết quả cuối cùng. Nó đối chiếu từng bước biến đổi:

1. Source row counts và snapshot IDs.
2. Unique keys và duplicate handling.
3. Inclusion/exclusion và date boundaries.
4. Join cardinality.
5. Aggregation grain.
6. Status/amount reconciliation.
7. Final report totals.
8. Published artifact và manifest.

### 5.1. Control totals cần được lưu theo từng tầng

| Layer | Booking rows | Unique bookings | Amount (VND) | Paid count | Paid amount |
| --- | ---: | ---: | ---: | ---: | ---: |
| Raw booking snapshot | 6 | 6 | 6.000.000 | 4 | 4.300.000 |
| Clean booking fact | 6 | 6 | 6.000.000 | 4 | 4.300.000 |
| Monthly aggregate summed back | 6 | 6 equivalent | 6.000.000 | 4 | 4.300.000 |
| Published report | 6 | 6 | 6.000.000 | 4 | 4.300.000 |

Bảng này giả định không có filter nào ngoài date range và policy đã nêu. Nếu report chỉ lấy Paid, row count của output có thể là 4; khi đó manifest phải ghi rõ scope và reviewer cần đối chiếu paid subset, không đòi output row count bằng raw count.

### 5.2. Reconciliation khác kiểm tra hai số có bằng nhau

Nếu raw table và dashboard đều được tạo từ cùng một bảng intermediate sai, chúng có thể khớp hoàn toàn. Một reconciliation có giá trị cần **independent control**:

- Một query độc lập từ raw source.
- Một ledger/control report do hệ thống tài chính phát hành.
- Một phép tính từ transaction IDs thay vì aggregate đã có.
- Một known fixture/golden dataset.
- Một checksum/schema/row count do upstream snapshot tạo.
- Một sample record trace từ nguồn tới output.

Không gọi hai bản sao cùng pipeline là hai nguồn xác nhận độc lập.

## 6. Review grain và join cardinality

### 6.1. Vì sao join payment attempts làm phình booking amount?

`booking_fact` có 6 rows. `payment_attempt` có 6 rows, nhưng BK006 có hai attempts. Khi `LEFT JOIN` booking với attempts:

- BK001: 1 row.
- BK002: 1 row.
- BK003: 1 row.
- BK004: 1 row có attempt NULL.
- BK005: 1 row.
- BK006: 2 rows.

Kết quả có **7 rows**, không phải 6. Nếu `SUM(booking_amount)` sau join, BK006 600.000 bị tính hai lần:

\[
6.000.000+600.000=\boxed{6.600.000}.
\]

Đây là **join fanout**. Cột `captured_amount` ở grain attempt có thể cộng được, nhưng `booking_amount` ở grain booking không được SUM trực tiếp sau one-to-many join.

### 6.2. Quy tắc review

- Ghi grain của mỗi bảng trong comment/schema.
- Kiểm unique key trước và sau join.
- Nêu cardinality mong đợi: one-to-one, many-to-one, one-to-many, many-to-many.
- Dùng `validate=` trong pandas merge khi có thể.
- Pre-aggregate bảng child về grain parent trước khi join nếu mục tiêu cần một row/parent.
- Dùng `COUNT(DISTINCT booking_id)` khi đó đúng metric, nhưng đừng xem DISTINCT là thuốc chữa mọi fanout.
- Không join chỉ bằng `account_id` nếu cần thêm `booking_id`, month hoặc attribution key.
- Reconcile sums ở đúng grain và đúng amount field.

### 6.3. Một query reviewable cần nói rõ tại sao join

Reviewer nên hỏi:

1. Join key có unique ở bên nào?
2. Có NULL keys hoặc unmatched records không?
3. Có thể một parent khớp nhiều child?
4. Có child records duplicate do retry/version?
5. Amount/status thuộc grain nào?
6. Nếu cần giữ parent count, đã aggregate child chưa?
7. Unmatched rows được giữ, loại hay báo riêng?
8. Có kiểm expected row count trước và sau join?


## 7. SQL review và reconciliation bằng PostgreSQL

SQL dễ đọc không tự động là SQL đúng. Reviewer cần kiểm tra **grain, predicate placement, join cardinality, date boundaries, null semantics, aggregation và query determinism**.

### 7.1. Tạo fixture tự chứa

~~~sql
WITH booking_fact(
    booking_id,created_date,account_id,region,channel,
    booking_amount,status_asof
) AS (
    VALUES
      ('BK001',DATE '2026-01-05','A01','Bắc','Organic',1000000,'paid'),
      ('BK002',DATE '2026-01-08','A02','Bắc','Paid',800000,'cancelled'),
      ('BK003',DATE '2026-01-12','A01','Nam','Organic',1200000,'paid'),
      ('BK004',DATE '2026-02-02','A03','Bắc','Paid',900000,'pending'),
      ('BK005',DATE '2026-02-10','A04','Nam','Organic',1500000,'paid'),
      ('BK006',DATE '2026-02-15','A02','Nam','Paid',600000,'paid')
)
SELECT
    COUNT(*) AS booking_rows,
    COUNT(DISTINCT booking_id) AS unique_bookings,
    COUNT(DISTINCT account_id) AS unique_accounts,
    SUM(booking_amount) AS booking_amount,
    COUNT(*) FILTER (WHERE status_asof='paid') AS paid_count,
    SUM(booking_amount) FILTER (
        WHERE status_asof='paid'
    ) AS paid_booking_amount,
    COUNT(*) FILTER (
        WHERE status_asof='cancelled'
    ) AS cancelled_count,
    COUNT(*) FILTER (
        WHERE status_asof='pending'
    ) AS pending_count
FROM booking_fact;
~~~

Kỳ vọng: rows = unique bookings = **6**; unique accounts **4**; booking amount **6.000.000 VND**; Paid **4 bookings / 4.300.000 VND**; Cancelled **1 / 800.000 VND**; Pending **1 / 900.000 VND**.

### 7.2. Tạo payment attempts và đối soát riêng ở đúng grain

~~~sql
WITH payment_attempt(
    attempt_id,booking_id,attempt_status,captured_amount
) AS (
    VALUES
      ('PA001','BK001','captured',1000000),
      ('PA002','BK002','failed',0),
      ('PA003','BK003','captured',1200000),
      ('PA004','BK005','captured',1500000),
      ('PA005','BK006','failed',0),
      ('PA006','BK006','captured',600000)
)
SELECT
    COUNT(*) AS attempt_rows,
    COUNT(DISTINCT attempt_id) AS unique_attempts,
    COUNT(*) FILTER (
        WHERE attempt_status='captured'
    ) AS captured_attempts,
    SUM(captured_amount) AS captured_amount
FROM payment_attempt;
~~~

Kỳ vọng: **6 attempts**, **6 attempt IDs duy nhất**, **4 captured attempts**, tổng captured **4.300.000 VND**.

### 7.3. Ví dụ query sai: SUM booking amount sau join

~~~sql
-- WRONG: payment_attempt has multiple rows for one booking.
WITH booking_fact(booking_id,booking_amount) AS (
    VALUES
      ('BK001',1000000),('BK002',800000),
      ('BK003',1200000),('BK004',900000),
      ('BK005',1500000),('BK006',600000)
),
payment_attempt(booking_id,attempt_id) AS (
    VALUES
      ('BK001','PA001'),('BK002','PA002'),
      ('BK003','PA003'),('BK005','PA004'),
      ('BK006','PA005'),('BK006','PA006')
)
SELECT
    COUNT(*) AS joined_rows,
    SUM(booking_amount) AS wrong_booking_amount
FROM booking_fact AS b
LEFT JOIN payment_attempt AS p USING(booking_id);
~~~

Expected: **7 joined rows**, **6.600.000 VND** bị tính sai. Nếu query chỉ cần captured payments, aggregate attempt table ở grain booking hoặc tính từ ledger trực tiếp; nếu cần booking amount, không SUM nó sau fanout.

### 7.4. Cách đúng: aggregate child trước khi join

~~~sql
WITH booking_fact(booking_id,booking_amount,status_asof) AS (
    VALUES
      ('BK001',1000000,'paid'),('BK002',800000,'cancelled'),
      ('BK003',1200000,'paid'),('BK004',900000,'pending'),
      ('BK005',1500000,'paid'),('BK006',600000,'paid')
),
payment_attempt(booking_id,attempt_id,attempt_status,captured_amount) AS (
    VALUES
      ('BK001','PA001','captured',1000000),
      ('BK002','PA002','failed',0),
      ('BK003','PA003','captured',1200000),
      ('BK005','PA004','captured',1500000),
      ('BK006','PA005','failed',0),
      ('BK006','PA006','captured',600000)
),
payment_by_booking AS (
    SELECT
        booking_id,
        COUNT(*) AS attempt_count,
        SUM(captured_amount) AS captured_amount,
        COUNT(*) FILTER (
            WHERE attempt_status='captured'
        ) AS captured_attempt_count
    FROM payment_attempt
    GROUP BY booking_id
),
one_row_per_booking AS (
    SELECT
        b.booking_id,b.booking_amount,b.status_asof,
        COALESCE(p.attempt_count,0) AS attempt_count,
        COALESCE(p.captured_amount,0) AS captured_amount,
        COALESCE(p.captured_attempt_count,0)
            AS captured_attempt_count
    FROM booking_fact AS b
    LEFT JOIN payment_by_booking AS p USING(booking_id)
)
SELECT
    COUNT(*) AS bookings,
    COUNT(DISTINCT booking_id) AS unique_bookings,
    SUM(booking_amount) AS booking_amount,
    SUM(captured_amount) AS captured_amount,
    COUNT(*) FILTER (
        WHERE status_asof='paid'
    ) AS paid_bookings,
    COUNT(*) FILTER (
        WHERE status_asof='paid'
          AND captured_amount<>booking_amount
    ) AS paid_amount_mismatches
FROM one_row_per_booking;
~~~

Kỳ vọng: **6 bookings**, **6 unique IDs**, booking amount **6.000.000**, captured **4.300.000**, paid bookings **4**, paid amount mismatches **0** theo toy contract. Query tạo một row/booking trước khi SUM booking amount.

### 7.5. Date boundary và timezone

Một lỗi thường gặp là lọc từ đầu ngày tới đúng giây cuối ngày bằng BETWEEN. Nếu cột timestamp có microseconds hoặc timezone, record cuối ngày có thể bị bỏ sót. Ưu tiên khoảng nửa mở:

~~~sql
WHERE created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00'
~~~

Trong production, thống nhất kiểu timestamp có timezone, timezone business và cách chuyển từ UTC. Đừng so ngày local với timestamp UTC mà không công bố quy tắc.

### 7.6. SQL review checklist

- Predicate trong WHERE có vô tình biến LEFT JOIN thành INNER JOIN?
- Filter có làm mất eligible/non-outcome rows?
- COUNT(*), COUNT(column), COUNT(DISTINCT id) có đang đếm đúng entity?
- SUM(amount) có bị fanout?
- NULL status có bị xem là paid/failed mặc định?
- NOT IN có chịu ảnh hưởng NULL không?
- COALESCE có che missing data thành 0 không?
- GROUP BY có đủ dimensions để giữ grain?
- Window functions có tính denominator trước khi filter display rows?
- ORDER BY có ổn định nếu dùng LIMIT?
- Query có ghi as-of snapshot và date boundary?
- Có control query độc lập để đối chiếu?

## 8. Python/pandas: validation, merge và assertions

Các khối Python bên dưới tự tạo fixture. Chúng minh họa các kiểm tra có thể chạy trong CI hoặc trước khi xuất báo cáo. Đây là **code mẫu**, không phải kết quả đã chạy trên dữ liệu thật.

### 8.1. Tạo hai bảng ở hai grain khác nhau

~~~python
import pandas as pd

bookings = pd.DataFrame([
    ("BK001","2026-01-05","A01","Bắc","Organic",1_000_000,"paid"),
    ("BK002","2026-01-08","A02","Bắc","Paid",800_000,"cancelled"),
    ("BK003","2026-01-12","A01","Nam","Organic",1_200_000,"paid"),
    ("BK004","2026-02-02","A03","Bắc","Paid",900_000,"pending"),
    ("BK005","2026-02-10","A04","Nam","Organic",1_500_000,"paid"),
    ("BK006","2026-02-15","A02","Nam","Paid",600_000,"paid"),
], columns=[
    "booking_id","created_date","account_id","region",
    "channel","booking_amount","status_asof"
])

attempts = pd.DataFrame([
    ("PA001","BK001","captured",1_000_000),
    ("PA002","BK002","failed",0),
    ("PA003","BK003","captured",1_200_000),
    ("PA004","BK005","captured",1_500_000),
    ("PA005","BK006","failed",0),
    ("PA006","BK006","captured",600_000),
], columns=[
    "attempt_id","booking_id","attempt_status","captured_amount"
])

assert len(bookings)==6
assert bookings["booking_id"].is_unique
assert len(attempts)==6
assert attempts["attempt_id"].is_unique
assert bookings["booking_id"].notna().all()
assert attempts["booking_id"].notna().all()

assert set(bookings["status_asof"]) <= {
    "paid","cancelled","pending"
}
assert (bookings["booking_amount"]>=0).all()
assert (attempts["captured_amount"]>=0).all()

print("SOURCE_GRAIN_AND_DOMAIN_QA=PASS")
~~~

### 8.2. Reconcile controls từ bảng booking

~~~python
controls = {
    "booking_rows": len(bookings),
    "unique_bookings": bookings["booking_id"].nunique(),
    "unique_accounts": bookings["account_id"].nunique(),
    "booking_amount": int(bookings["booking_amount"].sum()),
    "paid_count": int(bookings["status_asof"].eq("paid").sum()),
    "cancelled_count": int(bookings["status_asof"].eq("cancelled").sum()),
    "pending_count": int(bookings["status_asof"].eq("pending").sum()),
    "paid_amount": int(
        bookings.loc[
            bookings["status_asof"].eq("paid"),
            "booking_amount"
        ].sum()
    )
}

expected = {
    "booking_rows": 6,
    "unique_bookings": 6,
    "unique_accounts": 4,
    "booking_amount": 6_000_000,
    "paid_count": 4,
    "cancelled_count": 1,
    "pending_count": 1,
    "paid_amount": 4_300_000
}

assert controls == expected
assert (
    controls["paid_count"]
    + controls["cancelled_count"]
    + controls["pending_count"]
    == controls["booking_rows"]
)

print(controls)
~~~

### 8.3. Aggregate attempts về booking trước khi merge

~~~python
payment_by_booking = (
    attempts.groupby("booking_id",as_index=False)
    .agg(
        attempt_count=("attempt_id","nunique"),
        captured_amount=("captured_amount","sum"),
        captured_attempt_count=(
            "attempt_status",
            lambda s: int(s.eq("captured").sum())
        )
    )
)

reconciled = bookings.merge(
    payment_by_booking,
    on="booking_id",
    how="left",
    validate="one_to_one",
    indicator=True
)

reconciled["attempt_count"] = (
    reconciled["attempt_count"].fillna(0).astype(int)
)
reconciled["captured_amount"] = (
    reconciled["captured_amount"].fillna(0).astype("int64")
)
reconciled["captured_attempt_count"] = (
    reconciled["captured_attempt_count"].fillna(0).astype(int)
)

assert len(reconciled)==len(bookings)==6
assert reconciled["booking_id"].is_unique
assert int(reconciled["booking_amount"].sum())==6_000_000
assert int(reconciled["captured_amount"].sum())==4_300_000

paid_rows=reconciled["status_asof"].eq("paid")
assert (
    reconciled.loc[paid_rows,"captured_amount"].to_numpy()
    == reconciled.loc[paid_rows,"booking_amount"].to_numpy()
).all()

print("BOOKING_PAYMENT_RECONCILIATION=PASS")
~~~

`validate="one_to_one"` làm merge thất bại nếu bảng payment đã aggregate vẫn có nhiều hơn một row cho booking. Nếu không aggregate child, `validate="one_to_many"` có thể cho phép fanout về mặt kỹ thuật; reviewer vẫn phải bảo vệ phép tính ở grain parent.

### 8.4. Negative test: chứng minh join trực tiếp gây fanout

~~~python
naive = bookings.merge(
    attempts,
    on="booking_id",
    how="left",
    validate="one_to_many"
)

assert len(naive)==7
wrong_amount=int(naive["booking_amount"].sum())
correct_amount=int(bookings["booking_amount"].sum())

assert wrong_amount==6_600_000
assert correct_amount==6_000_000
assert wrong_amount!=correct_amount

print({
    "joined_rows":len(naive),
    "wrong_booking_amount":wrong_amount,
    "correct_booking_amount":correct_amount
})
~~~

Đây là một **negative test có chủ đích**: kiểm tra rằng người review nhận ra kết quả sai. Trong test suite thực tế, không nhất thiết giữ một pipeline lỗi; có thể lưu fixture nhỏ và assertion kỳ vọng join raw tạo 7 rows để kiểm cardinality.

### 8.5. Kiểm trạng thái, amount và tháng

~~~python
status_amount = (
    bookings.groupby("status_asof")
    .agg(
        booking_count=("booking_id","nunique"),
        booking_amount=("booking_amount","sum")
    )
)

assert status_amount.loc["paid","booking_count"]==4
assert status_amount.loc["cancelled","booking_count"]==1
assert status_amount.loc["pending","booking_count"]==1
assert status_amount["booking_amount"].sum()==6_000_000

bookings["created_date"] = pd.to_datetime(
    bookings["created_date"],errors="raise"
)
bookings["month"] = (
    bookings["created_date"].dt.to_period("M").astype(str)
)
bookings["paid_amount"] = bookings["booking_amount"].where(
    bookings["status_asof"].eq("paid"),0
)

monthly = (
    bookings.groupby("month")
    .agg(
        booking_count=("booking_id","nunique"),
        booking_amount=("booking_amount","sum"),
        paid_count=(
            "status_asof",lambda s:int(s.eq("paid").sum())
        ),
        paid_amount=("paid_amount","sum")
    )
)

assert monthly.loc["2026-01","booking_count"]==3
assert monthly.loc["2026-02","booking_count"]==3
assert monthly["booking_count"].sum()==6
assert monthly["booking_amount"].sum()==6_000_000
assert monthly["paid_amount"].sum()==4_300_000

print(monthly)
~~~

Đối với pipeline production, tránh lambda dựa vào index của DataFrame ngoài trong aggregation nếu logic khó review; có thể tạo cột flag is_paid trước, sau đó tổng hợp rõ ràng. Code càng dễ đọc thì reviewer càng dễ phát hiện sai logic.


## 9. Base R: tái tạo control totals độc lập

Đoạn R dưới đây tạo cùng fixture, tính control totals và đối soát payment attempts. Đây là một implementation độc lập để kiểm tra logic, không phải yêu cầu output phải có cùng định dạng với pandas.

### 9.1. Tạo booking và payment tables

~~~r
bookings <- data.frame(
  booking_id=c("BK001","BK002","BK003","BK004","BK005","BK006"),
  created_date=as.Date(c(
    "2026-01-05","2026-01-08","2026-01-12",
    "2026-02-02","2026-02-10","2026-02-15"
  )),
  account_id=c("A01","A02","A01","A03","A04","A02"),
  region=c("Bắc","Bắc","Nam","Bắc","Nam","Nam"),
  channel=c("Organic","Paid","Organic","Paid","Organic","Paid"),
  booking_amount=c(1000000,800000,1200000,900000,1500000,600000),
  status_asof=c("paid","cancelled","paid","pending","paid","paid"),
  stringsAsFactors=FALSE
)

attempts <- data.frame(
  attempt_id=c("PA001","PA002","PA003","PA004","PA005","PA006"),
  booking_id=c("BK001","BK002","BK003","BK005","BK006","BK006"),
  attempt_status=c(
    "captured","failed","captured",
    "captured","failed","captured"
  ),
  captured_amount=c(1000000,0,1200000,1500000,0,600000),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(bookings)==6,
  !anyDuplicated(bookings$booking_id),
  nrow(attempts)==6,
  !anyDuplicated(attempts$attempt_id),
  all(bookings$booking_amount>=0),
  all(attempts$captured_amount>=0)
)
~~~

### 9.2. Tính control totals

~~~r
controls <- c(
  booking_rows=nrow(bookings),
  unique_bookings=length(unique(bookings$booking_id)),
  unique_accounts=length(unique(bookings$account_id)),
  booking_amount=sum(bookings$booking_amount),
  paid_count=sum(bookings$status_asof=="paid"),
  cancelled_count=sum(bookings$status_asof=="cancelled"),
  pending_count=sum(bookings$status_asof=="pending"),
  paid_amount=sum(
    bookings$booking_amount[bookings$status_asof=="paid"]
  )
)

expected <- c(
  booking_rows=6,
  unique_bookings=6,
  unique_accounts=4,
  booking_amount=6000000,
  paid_count=4,
  cancelled_count=1,
  pending_count=1,
  paid_amount=4300000
)

stopifnot(identical(unname(controls),unname(expected)))

stopifnot(
  controls["paid_count"]+
  controls["cancelled_count"]+
  controls["pending_count"]==
  controls["booking_rows"]
)

print(controls)
~~~

### 9.3. Aggregate attempts rồi merge one-to-one

~~~r
payment_by_booking <- aggregate(
  cbind(captured_amount) ~ booking_id,
  data=attempts,
  FUN=sum
)

attempt_count <- aggregate(
  attempt_id ~ booking_id,
  data=attempts,
  FUN=length
)
names(attempt_count)[2] <- "attempt_count"

payment_summary <- merge(
  payment_by_booking,
  attempt_count,
  by="booking_id",
  all=TRUE
)

stopifnot(!anyDuplicated(payment_summary$booking_id))

reconciled <- merge(
  bookings,
  payment_summary,
  by="booking_id",
  all.x=TRUE,
  sort=FALSE
)

reconciled$captured_amount[
  is.na(reconciled$captured_amount)
] <- 0
reconciled$attempt_count[
  is.na(reconciled$attempt_count)
] <- 0

stopifnot(
  nrow(reconciled)==nrow(bookings),
  !anyDuplicated(reconciled$booking_id),
  sum(reconciled$booking_amount)==6000000,
  sum(reconciled$captured_amount)==4300000,
  all(
    reconciled$captured_amount[
      reconciled$status_asof=="paid"
    ] ==
    reconciled$booking_amount[
      reconciled$status_asof=="paid"
    ]
  )
)

cat("R_BOOKING_PAYMENT_RECONCILIATION=PASS\n")
~~~

### 9.4. Tổng hợp theo tháng

~~~r
bookings$month <- format(bookings$created_date,"%Y-%m")

monthly <- aggregate(
  cbind(booking_amount) ~ month,
  data=bookings,
  FUN=sum
)

monthly_count <- aggregate(
  booking_id ~ month,
  data=bookings,
  FUN=function(x) length(unique(x))
)
names(monthly_count)[2] <- "booking_count"

monthly_paid <- aggregate(
  booking_amount ~ month,
  data=bookings[bookings$status_asof=="paid",],
  FUN=sum
)
names(monthly_paid)[2] <- "paid_amount"

monthly <- Reduce(
  function(x,y) merge(x,y,by="month",all=TRUE),
  list(monthly,monthly_count,monthly_paid)
)

stopifnot(
  monthly$booking_count[monthly$month=="2026-01"]==3,
  monthly$booking_count[monthly$month=="2026-02"]==3,
  sum(monthly$booking_amount)==6000000,
  sum(monthly$paid_amount)==4300000
)

print(monthly)
~~~

R base không có một kiểu merge validation tương đương pandas. Vì vậy cần kiểm uniqueness trước khi merge và xác minh row counts/keys sau merge.

## 10. Các loại test trong analytics codebase

Không phải mọi test đều phải gọi cả database. Chọn test theo **loại lỗi cần ngăn**.

| Test | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Unit test** | Hàm nhỏ, logic thuần | Tính tỷ lệ hoặc chuyển timezone |
| **Schema/contract test** | Cấu trúc và domain | Cột bắt buộc, kiểu dữ liệu, status hợp lệ |
| **Uniqueness test** | Khóa/grain | Một row/booking ID |
| **Invariant test** | Quy luật phải luôn đúng | Paid + cancelled + pending = total |
| **Golden test** | Output known fixture | 6 bookings, 4 paid, 4,3 triệu |
| **Property-based test** | Tính chất tổng quát với nhiều input | Shuffle rows không đổi tổng |
| **Integration test** | Kết nối giữa thành phần | SQL extract → transform → output |
| **End-to-end test** | Pipeline đầy đủ | Snapshot → report artifact |
| **Regression test** | So sánh với phiên bản đã duyệt | Không đổi KPI ngoài change request |
| **Statistical validation** | Phương pháp/assumptions | Calibration, backtesting, simulation coverage |
| **Operational test** | Lịch chạy, retry, alert | Job fail không publish report |

### 10.1. Unit tests cho metric functions

Ví dụ một hàm ratio:

~~~python
def safe_rate(numerator,denominator):
    if denominator is None or denominator==0:
        return None
    if numerator is None:
        return None
    if numerator<0 or numerator>denominator:
        raise ValueError("Numerator outside valid range")
    return numerator/denominator

assert safe_rate(4,10)==0.4
assert safe_rate(0,10)==0
assert safe_rate(1,0) is None

try:
    safe_rate(11,10)
except ValueError:
    pass
else:
    raise AssertionError("Expected invalid numerator to fail")
~~~

Một test tốt kiểm cả normal case, boundary case và invalid input. Không chỉ test một con số trung bình thuận lợi.

### 10.2. Invariants

Với fixture này:

\[
N_{booking}=N_{paid}+N_{cancelled}+N_{pending}=6.
\]

\[
Amount_{booking}
=Amount_{paid}+Amount_{cancelled}+Amount_{pending}
=6.000.000.
\]

\[
CapturedAmount=PaidBookingAmount=4.300.000.
\]

Các invariants chỉ đúng theo **toy contract**. Trong production, payment partial/refund/fee có thể khiến equality cuối cùng không còn hợp lệ. Không mang invariant từ bài tập vào production mà không kiểm tra metric contract.

### 10.3. Property-based tests

Một số tính chất đáng kiểm:

- Shuffle thứ tự rows không thay tổng.
- Chia dữ liệu thành hai partitions rời nhau rồi cộng lại phải bằng tổng.
- Đổi thứ tự cột không thay metric.
- Thêm một booking paid hợp lệ phải tăng paid count đúng một.
- Thêm một payment attempt failed không được làm paid amount tăng.
- Duplicate một booking ID phải khiến uniqueness test fail.
- Thêm một retry event không được nhân đôi booking amount.
- Thay đổi timezone representation của cùng một instant không được đổi cohort sau khi chuẩn hóa đúng.

Property-based tests có thể sinh nhiều input giả lập, nhưng không chứng minh model assumptions đúng. Nó kiểm **tính chất của code**, không xác nhận nguồn dữ liệu đại diện thực tế.

### 10.4. Golden tests và thay đổi hợp lệ

Golden output hữu ích để phát hiện regression, nhưng có thể làm test cứng nhắc khi metric contract thay đổi hợp lệ. Khi đổi definition:

1. Tạo change request có owner.
2. Nêu metric version cũ và mới.
3. Tính lại historical bridge nếu có thể.
4. Review tác động lên decision/report.
5. Cập nhật expected values có phê duyệt.
6. Giữ artifact cũ để audit, không ghi đè lịch sử.

Không cập nhật golden file chỉ để làm CI xanh khi chưa giải thích được vì sao kết quả thay đổi.

## 11. Data quality tests: kiểm cả số thiếu và số thừa

### 11.1. Kiểm tra cơ bản

- Schema/column types đúng.
- Primary/business keys không NULL và unique.
- Foreign keys hợp lệ hoặc unmatched được báo.
- Amount không âm trừ khi metric cho phép credit/refund.
- Timestamp nằm trong range hợp lý.
- Status thuộc tập cho phép.
- Required dimensions không bị mất.
- Snapshot freshness đạt SLA.
- Null rates theo từng cột/segment.
- Row counts và totals nằm trong tolerance đã định.
- Duplicate/retry/backfill được xử lý theo contract.

### 11.2. Kiểm coverage và distribution

Một bảng có đúng tổng số dòng vẫn có thể mất toàn bộ dữ liệu của một channel hoặc platform. Review thêm:

- Counts theo ngày, region, channel, device/platform.
- Unknown/unattributed share.
- Null/missing rates theo segment.
- Min/max/quantiles và distribution shifts.
- Late-arrival lag.
- Status transitions và tỷ lệ restatement.
- Source-to-target coverage.
- Unmatched IDs ở từng phía join.

Đặt ngưỡng cảnh báo theo baseline, nhưng phân biệt **warning** với **blocker**. Một thay đổi phân phối có thể là sự kiện kinh doanh thật; nó cần investigation, không tự động sửa để giống lịch sử.

### 11.3. Reconciliation tolerance

Với số nguyên tiền VND và fixture không có rounding, tolerance có thể là **0 đồng**. Với currency conversion, floating-point hoặc allocation fractional, cần quy tắc rounding/tolerance rõ.

Không dùng một tolerance quá lớn để che lỗi. Nêu:

- Đơn vị so sánh.
- Absolute tolerance.
- Relative tolerance.
- Aggregation level.
- Rounding stage.
- Owner phê duyệt ngoại lệ.

Ví dụ, chênh 100 đồng trong một allocation có thể chấp nhận nếu policy quy định; chênh 100 triệu không thể được bỏ qua chỉ vì phần trăm nhỏ so với tổng lớn.

## 12. Review notebook và exploratory analysis

Notebook có thể lưu state ẩn, khiến output không tái tạo.

### 12.1. Checklist notebook

- [ ] Kernel restart + run all thành công.
- [ ] Cell execution order đúng từ trên xuống.
- [ ] Không phụ thuộc biến tạo trong cell chạy thủ công rồi bị xóa.
- [ ] Không đọc file theo đường dẫn local của tác giả mà người khác không có.
- [ ] Không hard-code secret/token/password.
- [ ] Input snapshot và as-of cutoff được ghi.
- [ ] Random seed và stochastic dependencies được ghi.
- [ ] Không có output cũ không khớp source code hiện tại.
- [ ] Chart title/axis/unit/denominator đầy đủ.
- [ ] Warnings/errors không bị giấu.
- [ ] Exploratory cells được tách khỏi production transformation.
- [ ] Kết luận/limitations được lưu cùng artifact.

### 12.2. Vì sao “Run all” quan trọng?

Một notebook có thể chạy từng cell khi kernel đang giữ object cũ. Nếu một cell định nghĩa lại DataFrame nhưng người dùng không chạy cell đó, chart vẫn hiển thị từ trạng thái cũ. **Restart kernel + Run all** kiểm tra phụ thuộc execution order và state ẩn.

Tuy nhiên, notebook chạy hết chưa chứng minh phân tích đúng. Vẫn cần unit/invariant/reconciliation và review giả định.

### 12.3. Tách exploration khỏi production logic

- Exploration: thử giả thuyết, vẽ phân phối, kiểm dữ liệu.
- Reusable transformation: hàm/module có input/output rõ, test được.
- Production pipeline: cấu hình, logging, retries, idempotency, versioned output.
- Report: chỉ tiêu đã duyệt và limitations.

Không cần biến mọi cell thử nghiệm thành service. Chỉ đưa logic ổn định, được review và cần tái sử dụng vào pipeline.


## 13. Review statistical analysis và mô hình

Một script có thể reproducible nhưng kết luận thống kê vẫn sai. Reviewer cần kiểm tra **thiết kế phân tích, assumptions, estimand, leakage, uncertainty và cách diễn giải**.

### 13.1. Hypothesis testing

Review các câu hỏi:

- Hypothesis/null hypothesis có được định nghĩa trước?
- Outcome, population và time window có khớp câu hỏi?
- Unit of analysis có phải unit of assignment?
- Có repeated measures, clustering hoặc dependence không?
- Test statistic và assumptions có phù hợp phân phối dữ liệu?
- Có kiểm sample size/power hoặc precision mục tiêu?
- Có nhiều metrics/subgroups/time windows được thử?
- Có multiple-comparison correction hoặc holdout khi cần?
- Effect size và confidence interval có được báo cùng p-value?
- Missing outcomes và exclusions có thể làm thay đổi estimand không?

**Không review p-value riêng lẻ**. Một p-value đúng số học vẫn có thể đến từ thiết kế sai, selection bias hoặc outcome bị chọn sau khi nhìn dữ liệu.

### 13.2. Regression

- Target có đúng đơn vị và thời điểm không?
- Features có sẵn tại thời điểm prediction/decision không?
- Categorical encoding, scaling và imputation có fit trên training data בלבד không?
- Có multicollinearity, separation, heteroskedasticity hoặc dependence cần xử lý?
- Có kiểm nonlinearities/interactions và specification sensitivity?
- Standard errors có phù hợp clustering/heterogeneity?
- Model coefficients được diễn giải theo đúng scale/link function?
- Có phân biệt association với causal coefficient?

### 13.3. Phân khúc

- Segment được định nghĩa trước outcome hay sau outcome?
- Threshold có ổn định qua kỳ không?
- Segment nhỏ có đủ sample để trình bày không?
- Có segment overlap hoặc không thuộc segment nào?
- Có kiểm coverage/unknown segment?
- Có tránh chọn subgroup tốt nhất sau nhiều phép thử?
- Có test stability trên holdout/time period khác?

Một segment có activation cao hơn không tự chứng minh segment assignment gây ra activation.

## 14. Review experiment code và tránh sample leakage

### 14.1. Assignment và exposure

Đối với A/B test:

- Assignment ID và randomization unit có unique không?
- Một user/account có bị gán nhiều variants?
- Allocation ratio có khớp design?
- Có sample ratio mismatch (SRM) cần điều tra?
- Assignment và exposure event có phân biệt?
- Có crossover, contamination, interference hoặc noncompliance?
- Analysis dùng intention-to-treat hay per-protocol? Có ghi rõ?
- Guardrail/primary metric có được khóa trước?

Không loại những người “không làm theo treatment” khỏi analysis một cách tùy tiện nếu estimand là intention-to-treat.

### 14.2. Time window và outcome maturity

- Start time có dựa assignment hay exposure?
- Conversion window có được định nghĩa trước?
- Các arms có cùng thời gian quan sát?
- Late events và ingestion delay có được xử lý giống nhau?
- Có censoring hoặc account chưa mature?
- Có dùng status hiện tại để backfill kết quả quá khứ mà không lưu as-of?

### 14.3. Unit of analysis

Nếu randomize theo account nhưng đo outcome theo booking, nhiều bookings của một account không phải nhiều randomized units độc lập. Cần tính uncertainty phù hợp clustering/assignment. Reviewer cần xem code có dùng booking rows làm sample size để suy inference cho một experiment randomized by account không.

### 14.4. Sample ratio mismatch

Giả sử design chia 50/50 nhưng observed assignment là 5.800 treatment và 4.200 control. Trước khi đọc uplift, kiểm:

- Eligibility và allocation logs.
- Assignment persistence.
- Variant exposure.
- Duplicate identities.
- Bot/internal/test accounts.
- Missing assignment records.
- Rollout ramp hoặc intentional allocation changes.

SRM là **tín hiệu kiểm tra hệ thống/selection**, không phải bằng chứng treatment tốt hay xấu. Không tiếp tục diễn giải effect như bình thường khi SRM chưa được giải thích.

### 14.5. Pre-analysis plan và analysis code review

Trước khi mở outcome data nếu quy trình cho phép, ghi:

- Primary hypothesis/metric.
- Population và assignment unit.
- Treatment/control definitions.
- Exclusion rules.
- Analysis window.
- Statistical method.
- Multiple testing plan.
- Stopping rule.
- Guardrails.
- Planned subgroup analyses.

Reviewer so code thực thi với plan. Nếu thay đổi sau khi xem kết quả, ghi đó là **exploratory/post hoc**, không giả vờ đã đăng ký trước.

## 15. Review forecasting code và temporal leakage

Forecasting có một dạng lỗi đặc biệt: code có thể dùng dữ liệu tương lai trong training/feature creation dù notebook không báo lỗi.

### 15.1. Time-aware split

Ví dụ dự báo tháng 3:

- Train: dữ liệu đến hết tháng 12.
- Validation: tháng 1.
- Test: tháng 2.
- Forecast origin: cuối tháng 2, dự báo tháng 3.

Không shuffle ngẫu nhiên các dòng tháng 1–3 rồi chia train/test nếu mục tiêu là dự báo tương lai. Có thể dùng rolling/expanding window backtesting.

### 15.2. Leakage thường gặp

- Feature tổng hợp cả tháng nhưng được gán cho từng ngày trong chính tháng đó.
- Target encoding tính trên toàn dataset trước khi split.
- Imputer/scaler fit trên cả train và test.
- Rolling mean không shift nên chứa target hiện tại/tương lai.
- Dùng actual promotion/price được quyết định sau forecast origin.
- Join bảng hiện tại có backfilled future status vào lịch sử.
- Dùng booking completion time để dự báo outcome trước khi completion xảy ra.
- Tuning hyperparameters trên test set lặp đi lặp lại.

### 15.3. Review temporal feature

Ví dụ rolling 7-day count cho ngày t:

- Nếu dự báo **sau khi ngày t kết thúc**, dùng dữ liệu đến t có thể hợp lệ.
- Nếu dự báo **đầu ngày t**, feature chỉ được dùng đến t−1.
- Nếu target là booking của t, không dùng chính booking target để tạo feature.

Reviewer phải hỏi **forecast origin chính xác là lúc nào**, không chỉ hỏi cột có timestamp gì.

### 15.4. Backtesting và baseline

- So với naive/seasonal naive baseline.
- Đánh giá trên nhiều forecast origins.
- Báo metrics theo horizon.
- Kiểm prediction intervals/coverage nếu mô hình cung cấp.
- Theo dõi performance theo segment và regime.
- Tách model selection period khỏi final test.
- Ghi actual data availability cutoff tại mỗi origin.

Một model có MAE tốt hơn trên một holdout duy nhất chưa đủ chứng minh ổn định qua thời gian.

## 16. Randomness và deterministic execution

### 16.1. Seed giúp gì?

Đặt seed giúp tái tạo một số bước stochastic như random sampling, train/test split, bootstrap hoặc model initialization. Nhưng seed không cố định:

- Input snapshot.
- Package versions.
- Parallel execution order.
- GPU nondeterminism.
- External APIs.
- Timezone/current time.
- Database rows thay đổi.
- File listing order.
- Unspecified sort/tie-breaking.
- Floating-point differences across hardware/libraries.

Do đó **seed cố định không đồng nghĩa toàn bộ pipeline reproducible**.

### 16.2. Seed cần được quản lý rõ

~~~python
import numpy as np

SEED=20260220
rng=np.random.default_rng(SEED)

sampled_indices=rng.choice(
    np.arange(1000),
    size=100,
    replace=False
)

assert len(sampled_indices)==100
assert len(np.unique(sampled_indices))==100

print("seed:",SEED)
~~~

Nên truyền RNG object vào hàm thay vì gọi global random state ở nhiều nơi. Với nhiều bước, dùng seed con được ghi lại theo component để một thay đổi không làm mọi kết quả stochastic đổi ngoài dự kiến.

### 16.3. Parallelism và numerical reproducibility

Một số phép tính song song cộng số thực theo thứ tự khác nhau có thể cho sai số làm tròn nhỏ. Đối với tiền tệ:

- Lưu VND integer hoặc decimal chính xác khi phù hợp.
- Chỉ chuyển sang float cho phép tính có chủ ý.
- Ghi rounding policy.
- Đặt tolerance hợp lý cho numeric outputs.
- Không dùng tolerance để che sai lệch business lớn.
- Ghi hardware/runtime nếu kết quả nhạy với implementation.

Không nên đòi mọi phép tính floating-point trên mọi thiết bị phải bit-for-bit giống nhau nếu thuật toán không bảo đảm; thay vào đó xác định **tính tái lập cần đạt** và tolerance được phê duyệt.

### 16.4. Ba mức reproducibility

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Logical reproducibility** | Cùng logic/định nghĩa, kết quả tương đương trong tolerance | SQL và R cho cùng totals |
| **Statistical reproducibility** | Cùng quy trình ngẫu nhiên/assumptions, phân phối tương đương | Monte Carlo với seed/algorithm ghi rõ |
| **Bitwise reproducibility** | Artifact/bytes giống hệt | Build deterministic trên environment được khóa |

Không phải dự án nào cũng cần bitwise reproducibility. Chọn mức phù hợp với rủi ro, audit requirements và loại phép tính.

## 17. Environment và dependency management

### 17.1. Pin dependencies

Ghi version thực tế của:

- Python hoặc R.
- Core libraries (pandas, NumPy, SciPy, statsmodels, scikit-learn hoặc packages R).
- Database driver/ODBC.
- System libraries nếu ảnh hưởng kết quả.
- Notebook/kernel version nếu cần.
- OS/container image.

Ưu tiên lockfile/environment export có thể cài lại. File requirements chỉ có lower bounds như pandas >= 1.0 không khóa environment đủ chặt cho audit.

### 17.2. Tránh cài package tùy tiện trong notebook

Các lệnh cài package ngay trong cell có thể làm lần chạy hôm nay và lần chạy sau khác nhau. Nếu cần setup:

- Khai báo dependency trong project config/lockfile.
- Tạo environment riêng.
- Dùng CI để kiểm cài đặt từ lockfile.
- Ghi version trong run manifest.
- Cập nhật dependency qua review có kiểm tra.

### 17.3. External data và APIs

Nếu nguồn dữ liệu bên ngoài thay đổi, lưu:

- Endpoint/source name.
- Query parameters.
- Retrieval timestamp.
- Response version/hash nếu policy cho phép.
- License/usage constraints.
- Retry/cache behavior.
- Schema validation.

Không gọi API live trong một test cần deterministic output nếu không dùng mock hoặc fixture snapshot.

## 18. Tự động hóa quality gates

Tự động hóa nên chạy những kiểm tra lặp lại, có kết quả rõ và có thể block publication khi thất bại.

### 18.1. Một pipeline CI minh họa

~~~yaml
name: analytics-quality-gates

on:
  pull_request:
  workflow_dispatch:

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout exact revision
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install locked dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.lock

      - name: Static checks
        run: |
          ruff check .
          python -m compileall src

      - name: Unit and data contract tests
        run: |
          pytest -q

      - name: Reconciliation tests
        run: |
          pytest -q tests/reconciliation

      - name: Build report artifacts
        run: |
          python -m analytics_pipeline.build_report

      - name: Validate outputs
        run: |
          python -m analytics_pipeline.validate_artifacts
~~~

Đây là ví dụ minh họa theo GitHub Actions. Production phải khóa action versions theo chính sách tổ chức, bảo vệ secrets, pin runtime, kiểm quyền truy cập dữ liệu và chỉ publish sau approval. Không dùng workflow file mẫu như cấu hình sẵn của workspace.

### 18.2. Gate nên phân tầng

- **Fast checks:** lint, syntax, unit tests, schema/contract tests.
- **Data checks:** freshness, row counts, uniqueness, nulls, domain, control totals.
- **Analytical checks:** golden outputs, baseline, model diagnostics, sensitivity.
- **Build checks:** notebook restart/run-all, report generation, artifact validation.
- **Approval checks:** owner/reviewer sign-off, metric version, publication scope.
- **Post-publish monitoring:** refresh status, drift, late data, restatements.

PR có thể chạy fast checks nhanh; full data integration tests chạy trong environment được kiểm soát. Không cần tải dữ liệu production nhạy cảm vào mọi CI runner.

### 18.3. Fail closed với kiểm tra trọng yếu

Nếu test quan trọng thất bại:

- Job trả non-zero.
- Report artifact không được publish như bản approved.
- Lưu logs và failed assertions.
- Gán owner và severity.
- Cho phép phát hành ngoại lệ chỉ khi có approval/documented risk acceptance theo policy.

Không tự động biến failure thành warning chỉ để pipeline xanh. Ngược lại, cũng không block mọi release vì một warning không ảnh hưởng metric mà không có phân cấp severity.


## 19. Code review: reviewer cần nhìn gì trong một pull request?

### 19.1. Review theo thay đổi và rủi ro

Một PR analytics nên có:

- Business question và decision supported.
- Metric/estimand contract và owner.
- Input tables/snapshots và date range.
- Grain và join diagram hoặc mô tả cardinality.
- Những transformation chính.
- Output schema và expected controls.
- Tests mới/đã chạy.
- Thay đổi định nghĩa hoặc assumptions.
- Known limitations và risks.
- Cách rollback hoặc tái tạo artifact.

Reviewer nên bắt đầu bằng **diff và tác động**, không chỉ đọc file theo thứ tự. Một thay đổi nhỏ trong join key có thể ảnh hưởng hàng chục KPI downstream.

### 19.2. Checklist review logic

| Vùng | Câu hỏi |
| --- | --- |
| Naming | Tên biến/hàm có phản ánh metric và unit? |
| Grain | Mỗi row đang đại diện entity/event nào? |
| Keys | Unique keys/foreign keys có được kiểm? |
| Filters | Date, status, eligibility, exclusions có đúng? |
| Joins | Cardinality có đúng, có fanout/unmatched? |
| Aggregation | Ratio of sums, distinct union, snapshot logic có phù hợp? |
| Nulls | Missing có bị biến thành 0/false? |
| Time | Timezone, cutoff, maturity và late data có rõ? |
| Units | VND vs million VND, seconds vs milliseconds? |
| Types | Integer/decimal/date/categorical có an toàn? |
| Determinism | Sorting, seeds, input snapshot, tie-breaking? |
| Performance | Có scan/join không cần thiết hoặc memory explosion? |
| Security | Secrets, PII, permissions và access scope? |
| Output | Schema, labels, denominator, provenance, limitations? |
| Tests | Có test cho lỗi có khả năng xảy ra không? |

### 19.3. Review comments phải chỉ ra lỗi có thể hành động

Comment mơ hồ:

> “Query này có vẻ sai, xem lại.”

Comment tốt:

> “Bảng payment_attempt có nhiều dòng trên BK006, trong khi booking_amount ở grain booking. LEFT JOIN trực tiếp tạo 7 rows và làm tổng booking amount tăng từ 6.000.000 lên 6.600.000 VND. Hãy aggregate attempts về booking_id trước khi join, hoặc tính booking totals từ booking_fact riêng; thêm assertion giữ 6 unique booking IDs và tổng 6.000.000.”

Một comment review hữu ích có:

1. Vị trí/logic gây vấn đề.
2. Tác động lên metric hoặc decision.
3. Cách tái tạo hoặc expected value.
4. Hướng sửa hoặc câu hỏi cần xác nhận.
5. Mức độ nghiêm trọng.

### 19.4. Phân loại severity

| Mức | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **Blocker** | Có thể làm sai kết luận/vi phạm access/không tái tạo được output quan trọng | Không approve/publish |
| **Major** | Có thể ảnh hưởng đáng kể một metric hoặc segment | Sửa trước release hoặc có risk acceptance rõ |
| **Minor** | Không đổi kết quả hiện tại nhưng làm khó hiểu/bảo trì | Có thể tạo follow-up có owner |
| **Suggestion** | Cải thiện phong cách/performance | Trao đổi, không giả làm lỗi correctness |

Không hạ severity của lỗi số liệu vì “chart trông vẫn hợp lý”. Ngược lại, không chặn báo cáo vì một naming preference nếu không ảnh hưởng correctness hoặc maintainability.

### 19.5. Review independence

Tác giả không nên là người duy nhất tự xác nhận logic quan trọng. Phân vai phù hợp:

- Analyst author: giải thích câu hỏi, assumptions, metric.
- Peer analyst: review logic/interpretation/statistics.
- Data engineer/owner: xác nhận source, lineage, pipeline.
- Business metric owner: phê duyệt definition và decision use.
- Publisher/approver: xác nhận release scope và access.

Với báo cáo rủi ro thấp, có thể gộp vai trò theo policy; với phân tích ảnh hưởng tài chính/experiment quan trọng, cần review độc lập hơn.

## 20. Automation vận hành: idempotency, retry và backfill

### 20.1. Idempotency

Một pipeline idempotent có thể chạy lại cùng input/version mà không tạo hiệu ứng phụ không mong muốn.

Các nguyên tắc:

- Dùng run ID/snapshot ID.
- Ghi output theo partition/version, không append mù.
- Upsert theo khóa ổn định khi phù hợp.
- Dedupe theo business key/event ID.
- Tách temporary output khỏi published artifact.
- Ghi trạng thái job và checkpoint.
- Publish chỉ sau validation.
- Retry không nhân đôi notification/records.

Idempotency không có nghĩa mọi job đều phải overwrite cùng một bảng; cần xác định rõ **write contract**.

### 20.2. Retry an toàn

Retry phù hợp với lỗi tạm thời như timeout/network interruption. Không retry vô hạn khi:

- Schema thay đổi.
- Required column biến mất.
- Metric invariant fail.
- Access denied.
- Snapshot không tồn tại.
- Duplicate key vượt ngưỡng.
- Input quality gate bị block.

Đó là lỗi cần investigation, không phải lỗi mạng có thể tự hết.

### 20.3. Backfill và restatement

Khi có late-arriving events hoặc sửa source:

1. Xác định partition/date range bị ảnh hưởng.
2. Lưu snapshot/logic trước khi restate.
3. Recompute từ input có version.
4. Đối chiếu chênh lệch old/new.
5. Nêu metric/report bị ảnh hưởng.
6. Có approval nếu thay số đã công bố.
7. Publish version mới và lưu liên kết tới version cũ.
8. Không xóa audit trail.

Một dashboard “tự cập nhật” có thể làm số lịch sử thay đổi âm thầm. Hệ thống phải cho biết đó là **refresh thường kỳ** hay **restatement**.

### 20.4. Scheduling và freshness

Một job chạy lúc 08:00 không đảm bảo nguồn dữ liệu đã hoàn tất tới 08:00. Thiết kế cần:

- Source watermark hoặc SLA.
- Ingestion buffer.
- Data freshness check.
- Late-data tolerance.
- Calendar/timezone.
- Holiday/weekend behavior.
- Dependency ordering.
- Retry/backoff.
- Alert owner và escalation path.

Nếu snapshot chưa mature, job có thể xuất bản provisional status thay vì gắn nhãn final.

## 21. Artifact và publication contract

Kết quả được công bố nên có artifact đủ để người khác hiểu và tái tạo.

### 21.1. Publication package

| Artifact | Nội dung |
| --- | --- |
| Executive report | Câu hỏi, kết quả, giới hạn, khuyến nghị |
| Metric definitions | Numerator/denominator, grain, window, exclusions |
| Reconciliation report | Source controls, row counts, totals, exceptions |
| Run manifest | Code, input, environment, parameters, run ID |
| Test report | Pass/fail, skipped tests, warnings |
| Query/code revision | Git commit hoặc immutable revision |
| Data dictionary | Output columns, types, units |
| Charts | Source values, axis, labels, denominator |
| Change log | Thay đổi so với version trước |
| Approval record | Reviewer, owner, timestamp, scope |

Không nhất thiết mọi người xem đều nhận toàn bộ raw data. Package phải tuân thủ access/privacy policy; manifest và hashes có thể lưu mà không chứa PII.

### 21.2. Artifact schema minh họa

~~~json
{
  "run_id": "analytics-2026-02-20-001",
  "metric_contract": "booking-paid-v1",
  "input_as_of_utc": "2026-02-20T23:59:59Z",
  "code_revision": "7f31a9c",
  "status": "validated",
  "controls": {
    "booking_rows": 6,
    "unique_booking_ids": 6,
    "booking_amount_vnd": 6000000,
    "paid_booking_count": 4,
    "paid_booking_amount_vnd": 4300000,
    "captured_payment_amount_vnd": 4300000
  },
  "tests": {
    "schema": "passed",
    "uniqueness": "passed",
    "reconciliation": "passed",
    "join_cardinality": "passed"
  },
  "limitations": [
    "Synthetic training fixture",
    "Status is as-of snapshot, not future-final"
  ]
}
~~~

Đây là output contract giả lập. Production có thể dùng schema khác, nhưng cần phân biệt `validated`, `provisional`, `blocked`, `published` và không đặt `published` trước approval.

### 21.3. Report không nên chỉ có một con số

Ví dụ một báo cáo Paid booking:

- Paid bookings: **4**.
- Paid booking amount: **4.300.000 VND**.
- All bookings: **6**.
- Paid share: \(4/6=\boxed{66,67\%}\).
- Captured payment amount: **4.300.000 VND**.
- As-of: **2026-02-20 23:59:59 UTC**.
- Booking grain: one row per unique booking ID.
- Payment grain: one row per attempt ID.
- Limitation: toy fixture, không suy diễn doanh thu kế toán.

KPI cần hiển thị **count, amount, denominator, unit và as-of** nếu người xem có thể hiểu sai.

### 21.4. Privacy và security review

Trước publish, kiểm:

- Không đưa access tokens, passwords hoặc secrets vào notebook/log.
- Không xuất PII không cần thiết.
- Không lưu raw customer identifiers vào artifact công khai.
- Aggregates có small-cell suppression nếu policy yêu cầu.
- Row-level/column-level access được giữ qua export.
- Data retention và permitted use.
- Link/artifact access scope.
- Logs không chứa payload nhạy cảm.
- Hashes/metadata không vô tình encode dữ liệu nhạy cảm.

Không coi một artifact đã aggregate là tự động vô hại; nhóm nhỏ vẫn có thể tiết lộ thông tin.

## 22. Release checklist và quy trình xử lý mismatch

### 22.1. Trước khi approve

- [ ] Business question và decision use đã rõ.
- [ ] Metric contract/version được owner duyệt.
- [ ] Input snapshot, cutoff và code revision được pin.
- [ ] Grain, keys và join cardinality đã review.
- [ ] Source schema/domain/coverage/freshness tests pass.
- [ ] Control totals từ raw tới output đã reconcile.
- [ ] SQL/Python/R logic được peer review.
- [ ] Statistical design/assumptions/limitations được kiểm.
- [ ] Notebook restart/run-all hoặc pipeline rerun pass.
- [ ] Environment/dependencies/parameters được ghi.
- [ ] Artifact schema, units, denominator và labels đúng.
- [ ] Privacy/security/access review pass.
- [ ] Reviewer/owner approvals được ghi.

### 22.2. Khi đối soát thất bại

1. **Dừng publish** output liên quan.
2. Ghi run ID, snapshot ID, code revision và failed control.
3. Xác định mismatch bắt đầu ở source, transform, join, aggregation hay report.
4. Tạo minimal reproducible example/fixture.
5. Kiểm duplicate, missing, late events, timezone, schema changes và filter context.
6. Sửa code hoặc metric contract qua review.
7. Chạy lại từ input đã pin.
8. Đối soát lại tất cả downstream controls.
9. Ghi nguyên nhân gốc, impact và affected reports.
10. Chỉ release khi gate đạt hoặc exception có approval rõ.

### 22.3. Mismatch có thể do business event thật

Không phải mọi lệch đều là bug. Ví dụ captured payments có thể không bằng paid bookings vì:

- Partial capture.
- Refund/chargeback.
- Fee/tax.
- Currency conversion.
- Multiple installments.
- Booking status cập nhật trễ.
- Ledger cutoff khác warehouse cutoff.

Khi phát hiện khác biệt, xác định **định nghĩa và thời điểm** trước khi điều chỉnh số. Đừng sửa source amount cho khớp một dashboard.

### 22.4. Template review record

~~~text
Run ID:
Analysis / metric:
Decision supported:
Code revision:
Input snapshot / as-of:
Metric contract version:
Reviewer(s):
Checks performed:
- Source schema / freshness:
- Grain / uniqueness:
- Join cardinality:
- Control totals:
- Statistical assumptions:
- Reproducibility:
- Privacy / access:
Expected vs observed:
Exceptions / limitations:
Severity:
Required action / owner / due date:
Approval status:
Publication version:
~~~

Template này là record review, không thay thế approval workflow của tổ chức. Chỉ đánh dấu PASS khi có bằng chứng tương ứng.


## 23. Bài tập thực hành

**Bài 1–24** sử dụng booking/payment fixture ở mục 4, trừ khi ghi rõ một tình huống độc lập. Mọi số tiền tính bằng VND. Phân biệt booking amount với captured payment amount; status là as-of snapshot 2026-02-20 23:59:59 UTC.

### Bài 1 — Phạm vi review

Một notebook tạo chart paid bookings và gửi cho lãnh đạo. Liệt kê ít nhất năm lớp review cần có trước khi công bố và nêu một bằng chứng cho mỗi lớp.

### Bài 2 — Metric contract

Viết grain, numerator, time anchor, status policy và currency cho metric paid booking count trong fixture.

### Bài 3 — Control totals

Tính booking rows, unique booking IDs, unique account IDs và tổng booking amount. Có được gọi booking count là account count không?

### Bài 4 — Status reconciliation

Tính paid/cancelled/pending counts và chứng minh ba trạng thái cộng bằng tổng bookings.

### Bài 5 — Amount reconciliation

Tính paid, cancelled, pending booking amounts. Tổng các nhóm có bằng tổng booking amount không?

### Bài 6 — Payment ledger

Tính số payment attempts, unique attempt IDs, số captured attempts và tổng captured amount. Vì sao số attempt khác số bookings?

### Bài 7 — Fanout

Nếu nối trực tiếp booking fact với payment attempts, có bao nhiêu rows? Tổng booking amount sai là bao nhiêu? Giải thích.

### Bài 8 — Aggregate trước join

Mô tả cách đưa payment attempts về grain booking trước khi join. Sau đó nêu số rows và booking amount đúng.

### Bài 9 — Paid share

Tính paid booking share trên toàn bộ bookings. Nêu cả numerator, denominator và as-of.

### Bài 10 — Monthly reconciliation

Tính booking count, booking amount và paid amount của tháng 1 và tháng 2. Kiểm tra tổng tháng bằng tổng toàn kỳ.

### Bài 11 — Manifest

Liệt kê tối thiểu tám trường cần lưu để một người khác tái tạo lần chạy phân tích. Vì sao chỉ lưu ngày chạy không đủ?

### Bài 12 — Snapshot và restatement

Một booking pending ngày 10/02 trở thành paid ngày 18/02. Báo cáo as-of ngày 10/02 và ngày 20/02 có nhất thiết bằng nhau không? Cần lưu gì?

### Bài 13 — Test types

Phân loại các kiểm tra: unique booking ID; paid+cancelled+pending=6; chạy SQL extract tới report; so output với fixture đã biết; kiểm package/runtime.

### Bài 14 — Negative test

Nêu một assertion để phát hiện join fanout trong fixture. Vì sao chỉ kiểm tổng số rows của bảng cuối có thể không đủ?

### Bài 15 — Notebook reproducibility

Một notebook chạy được khi tác giả mở sẵn kernel nhưng lỗi khi restart. Liệt kê bốn nguyên nhân thường gặp và cách kiểm.

### Bài 16 — Randomness

Đặt seed có bảo đảm toàn bộ pipeline reproducible không? Nêu ít nhất bốn yếu tố khác cần khóa hoặc ghi.

### Bài 17 — Experiment review

Một thử nghiệm randomize theo account nhưng code dùng mỗi booking row làm một independent observation. Vấn đề là gì? Cần kiểm gì?

### Bài 18 — Forecast leakage

Một model dự báo booking ngày mai dùng rolling average có chứa bookings của chính ngày mai. Đây là lỗi gì? Sửa thế nào?

### Bài 19 — Sample ratio mismatch

Experiment 50/50 nhưng assignment logs có 5.800 treatment và 4.200 control. Nêu các bước kiểm tra trước khi diễn giải effect.

### Bài 20 — Idempotency

Một scheduled job retry sau timeout và append lại toàn bộ partition, khiến số bookings tăng gấp đôi. Đề xuất ba cơ chế phòng tránh.

### Bài 21 — CI gate

Một reconciliation assertion trọng yếu fail nhưng report vẫn được publish. Vì sao đây là lỗi quy trình? Thiết kế gate phù hợp.

### Bài 22 — Environment

Một analyst cập nhật pandas và output thay đổi. Cần ghi/kiểm những gì để xác định thay đổi do code, dependency hay input?

### Bài 23 — Review comment

Viết một review comment cụ thể cho query SUM booking_amount sau LEFT JOIN payment_attempt; nêu expected totals và cách sửa.

### Bài 24 — Publication package

Soạn danh sách artifact và approval cần có để công bố một báo cáo paid booking có thể audit, reproducible và an toàn.

### Gợi ý tự đối chiếu

1. **Bài 1:** Business/metric review (contract và decision); data review (snapshot, keys, coverage); code review (query/notebook diff); analytical validation (control totals, baseline); publication/operations (manifest, tests, access/approval). Bằng chứng tương ứng là contract, source QA report, PR approval, reconciliation output và release record.
2. **Bài 2:** Grain **một row/booking_id**; numerator là số booking ID unique có status as-of = paid; time anchor created_date theo kỳ báo cáo; status snapshot cutoff 2026-02-20 23:59:59 UTC; currency VND. Paid share nếu có thêm denominator là tất cả created bookings trong cùng cohort/snapshot.
3. **Bài 3:** 6 booking rows, 6 unique booking IDs, 4 unique account IDs, tổng booking amount **6.000.000 VND**. Không gọi 6 bookings là 6 accounts vì A01 và A02 đều có nhiều hơn một booking.
4. **Bài 4:** Paid **4**, Cancelled **1**, Pending **1**; \(4+1+1=\boxed{6}\). Điều này đúng theo toy status contract, không bảo đảm status thực tế không có unknown/other.
5. **Bài 5:** Paid **4.300.000**, cancelled **800.000**, pending **900.000 VND**; \(4.300.000+800.000+900.000=\boxed{6.000.000}\), khớp booking amount.
6. **Bài 6:** 6 attempt rows, 6 unique attempt IDs, 4 captured attempts, captured amount **4.300.000 VND**. BK006 có hai attempts (failed rồi captured); một booking có thể có nhiều attempts.
7. **Bài 7:** 7 joined rows vì BK006 match hai attempts; booking amount sai \(6.000.000+600.000=\boxed{6.600.000}\). Amount thuộc grain booking nhưng bị lặp theo grain attempt.
8. **Bài 8:** Group payment attempts by booking_id, tính captured amount và attempt count trước, sau đó left join bảng đã aggregate về một row/booking. Kết quả 6 rows, 6 unique booking IDs, booking amount đúng **6.000.000**, captured **4.300.000**.
9. **Bài 9:** Paid share \(4/6=\boxed{66,67\%}\), numerator 4 paid unique bookings, denominator 6 unique created bookings, as-of snapshot đã nêu. Không gọi đây là recognized revenue share.
10. **Bài 10:** Jan có 3 bookings, amount **3.000.000**, paid amount **2.200.000**. Feb có 3 bookings, amount **3.000.000**, paid amount **2.100.000**. Cộng tháng: 6 bookings, 6.000.000 amount, 4.300.000 paid amount, khớp toàn kỳ.
11. **Bài 11:** Run ID; code revision; input snapshot IDs/hashes; query version; metric contract; filters/parameters; Python/R/runtime and package lock; random seed/algorithm nếu có; as-of/timezone; outputs/schema/hashes; test logs; reviewer. Ngày chạy không pin source state, code hoặc parameters.
12. **Bài 12:** Không nhất thiết bằng nhau vì status thay đổi theo thời gian. Cần snapshot/as-of, event-time, available/ingestion time, restatement version, source lineage và approval khi công bố lại.
13. **Bài 13:** Unique booking ID = **uniqueness test**; trạng thái cộng bằng 6 = **invariant test**; SQL tới report = **integration/end-to-end test**; output fixture đã biết = **golden test**; package/runtime = **environment reproducibility check**.
14. **Bài 14:** Ví dụ: `assert len(joined)==bookings["booking_id"].nunique()` chỉ đúng nếu mục tiêu output one row/booking; hoặc `assert joined["booking_id"].is_unique` sau khi đã aggregate child. Chỉ kiểm row count có thể bỏ sót một booking bị duplicate trong khi booking khác bị mất, làm count tình cờ bằng nhau; cần key-level anti-join/uniqueness.
15. **Bài 15:** Cell execution order sai; biến ẩn trong kernel; input path local; output cũ chưa rerun; random state; package/environment khác. Restart kernel + Run all, pin input/env, kiểm logs và output timestamp/hash.
16. **Bài 16:** Seed không khóa input snapshot, package versions, parallel/GPU nondeterminism, timezone/current time, API live data, sort/tie order, DB changes. Ghi seed/RNG, pin environment và snapshot, ổn định sort, kiểm tolerance.
17. **Bài 17:** Assignment unit là account; bookings của cùng account không độc lập và có thể bị lặp. Phân tích theo account hoặc dùng phương pháp xử lý clustering/repeated outcomes phù hợp; kiểm assignment persistence, exposure, crossover và estimand ITT/per-protocol.
18. **Bài 18:** Đây là **temporal leakage**. Shift/lag feature để chỉ dùng observations available trước forecast origin; time-based split/backtesting; fit preprocessing trên train only; kiểm feature availability.
19. **Bài 19:** Kiểm assignment logs/eligibility, randomization unit, allocation configuration, duplicate identities, missing assignments, exposure vs assignment, rollout ramp, bots/test users và source ingestion. SRM cần được giải thích trước khi diễn giải effect.
20. **Bài 20:** Dùng partition overwrite/versioned output hoặc upsert theo stable key; run ID/idempotency key; checkpoint/transaction; dedupe business IDs; chỉ publish sau validation. Retry không append mù.
21. **Bài 21:** Gate đã không bảo vệ publication khỏi output sai. Test trọng yếu fail phải trả non-zero và block publish; lưu failed assertion, owner/severity; exception chỉ khi được phê duyệt và công bố risk.
22. **Bài 22:** So code revision, input snapshot/hash, package lock, runtime/OS, query/parameters, random seeds và output diffs. Tạo environment cũ để rerun cùng snapshot; cập nhật dependency có review và regression tests.
23. **Bài 23:** Ví dụ: “Payment attempts có nhiều rows trên BK006 trong khi booking_amount ở grain booking. LEFT JOIN tạo 7 rows và làm booking amount tăng 6.000.000→6.600.000 VND. Hãy aggregate attempts theo booking_id trước khi join hoặc tính booking totals riêng từ booking_fact; thêm tests 6 unique bookings, booking amount 6.000.000 và captured amount 4.300.000.”
24. **Bài 24:** Executive report; metric contract; data dictionary; source snapshot/as-of; run manifest/code revision/environment; SQL/notebook revision; reconciliation controls; test report; charts với units/denominators; limitations/change log; privacy/access check; reviewer và metric owner approval; publication version. Chỉ publish khi quality gates pass hoặc exception được phê duyệt rõ.

## 24. Kết luận

**Rà soát mã và đối soát kết quả trước khi công bố** là một phần của phân tích dữ liệu, không phải thủ tục cuối cùng để hoàn thiện tài liệu. Bắt đầu từ câu hỏi và metric contract, xác định grain và nguồn, pin snapshot/code/environment, review phép join và transformation, chạy tests, đối chiếu control totals độc lập, kiểm thiết kế thống kê và giới hạn, rồi mới đóng gói và phát hành artifact có version.

Trong fixture giả lập, có **6 bookings, 4 paid, 1 cancelled, 1 pending**, tổng booking amount **6.000.000 VND** và captured payment **4.300.000 VND**. Payment attempts có grain khác booking; join trực tiếp làm booking amount tăng sai lên **6.600.000 VND** vì BK006 có hai attempts. Aggregate child trước khi join giữ đúng 6 bookings và tổng booking amount. Ví dụ này cho thấy một lỗi cardinality nhỏ có thể làm sai KPI dù SQL chạy thành công và biểu đồ vẫn hiển thị bình thường.

Một quy trình tái lập cần ghi **code revision, input snapshot, metric version, parameters, environment, seed, as-of, outputs và test evidence**. Unit/invariant/golden/integration tests bảo vệ các lớp khác nhau; CI phải block publish khi kiểm tra trọng yếu fail. Đối với experiment, regression và forecasting, reviewer còn phải kiểm unit of assignment, sample selection, multiple testing, preprocessing, temporal leakage và assumptions. Nếu mismatch xuất hiện, lưu run ID, tái tạo minimal example, xác định root cause, sửa qua review và chạy lại từ input đã pin.

Một kết quả được công bố có trách nhiệm phải cho người đọc biết **đã kiểm điều gì, kết quả nào đã đối soát, dữ liệu/giả định nào còn giới hạn và ai chịu trách nhiệm phê duyệt**. Tự động hóa giúp các kiểm tra được lặp lại nhất quán; nó không thay thế tư duy phản biện, hiểu biết nghiệp vụ hoặc review độc lập. Khi kết hợp các yếu tố này, nhóm DATA_ANALYTICS có thể chuyển phân tích thành **khuyến nghị kinh doanh có căn cứ và có thể tái lập**.
