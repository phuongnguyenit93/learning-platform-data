# Đối chiếu hồ sơ theo phân vùng và nhóm nghiệp vụ

## Mục tiêu bài học

Trong module **DATA_QUALITY**, data profiling không chỉ liệt kê kiểu cột và tỷ lệ `NULL` của cả bảng. Để đánh giá dữ liệu đáng tin cậy hay không, ta phải **đối chiếu hồ sơ chất lượng ở đúng cấp độ sử dụng dữ liệu**: một phân vùng theo thời gian, một nhóm nghiệp vụ (kênh bán, khu vực, loại giao dịch, nguồn phát sinh...) và sự kết hợp của chúng.

Sau bài học thuộc chương **Khảo sát dữ liệu**, người học có thể:

1. Xác định đúng **hạt dữ liệu (grain)**, khóa phân vùng và khóa nhóm nghiệp vụ trước khi tính metric.
2. Lập hồ sơ cho từng **phân vùng × nhóm**, theo dõi độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.
3. Đối chiếu với phân vùng trước, cùng kỳ phù hợp, nhóm khác và sổ ghi nhận ở hệ thống nguồn.
4. Phát hiện nhóm/phân vùng bị thiếu hoàn toàn, thay đổi tỷ trọng nhóm, tăng tỷ lệ lỗi và sai khác tổng hợp.
5. Viết SQL để tạo hồ sơ, so sánh baseline, phát sinh cảnh báo; minh họa bước quyết định bằng Java.
6. Thiết kế kết quả profiling đủ truy vết để giám sát pipeline và khắc phục lỗi.

## 1. Vì sao cần đối chiếu theo phân vùng và nhóm?

Giả sử một bảng đơn hàng có 11 dòng ngày 08/12 và 7 dòng ngày 09/12. Câu hỏi “hôm nay ít hơn 4 dòng” chưa cho biết nguyên nhân. Nếu tách theo **kênh bán hàng**, ta thấy:

| Kênh | 08/12 | 09/12 | Biến động số dòng | Nhận xét |
| --- | ---: | ---: | ---: | --- |
| WEB | 5 | 5 | 0% | Số dòng ổn định; cần kiểm tra chất lượng bên trong. |
| APP | 4 | 2 | -50% | Giảm mạnh, cần xem lưu lượng thực tế và lịch vận hành. |
| STORE | 2 | **0** | -100% | Có thể mất toàn bộ dữ liệu của nhóm này. |
| **Tổng** | **11** | **7** | **-36,36%** | Tổng thể không chỉ ra nhóm nào bị ảnh hưởng. |

Nếu chỉ nhìn tổng, rất dễ kết luận sai rằng các nhóm giảm đồng đều. Trái lại, nếu nhóm WEB vẫn có 5 dòng nhưng xuất hiện trùng khóa, giá trị âm và dữ liệu đến muộn thì **số lượng ổn định cũng không có nghĩa dữ liệu tốt**.

Cần phân biệt ba cách đối chiếu:

- **Theo thời gian:** cùng nhóm WEB giữa các ngày/lần chạy; so với kỳ trước hoặc cùng thứ trong tuần trước.
- **Theo nhóm trong cùng phân vùng:** WEB, APP, STORE cùng ngày để phát hiện sai khác phân bố hoặc nhóm thiếu.
- **Theo nguồn/đích:** số dòng và tổng giá trị của cùng nhóm, cùng khoảng thời gian giữa nguồn, staging và curated để phát hiện mất, lặp hoặc biến đổi sai.

Một nhóm thiếu hẳn **không tự xuất hiện** trong câu lệnh `GROUP BY`. Vì vậy, đối chiếu phải dùng **tập phân vùng và nhóm dự kiến** từ lịch vận hành, data contract hoặc sổ ghi nhận nguồn; không thể chỉ dựa vào những nhóm đang có dữ liệu.

## 2. Thiết kế một hồ sơ có thể so sánh được

### 2.1. Định nghĩa khóa và thời điểm đo

Với ví dụ đơn hàng, mỗi dòng raw là **một lần hệ thống nhận bản ghi**. Khóa kỹ thuật `ingest_row_id` nhận diện lần ingest, còn `order_id` là khóa nghiệp vụ. Một `order_id` xuất hiện hai lần có thể là bản ghi retry hoặc là hai phiên bản hợp lệ của CDC. Bài thực hành này **giả định đơn hàng chỉ được nhận một lần trong cùng phân vùng/ngày và kênh**; hệ thống dùng CDC thực tế phải đổi quy tắc theo khóa `(order_id, version)` hoặc `event_id`.

Ta chọn:

- **Khóa phân vùng:** `event_date = date(event_at, UTC)`, tức ngày phát sinh giao dịch, không phải ngày pipeline nhận bản ghi.
- **Khóa nhóm:** `sales_channel` với các giá trị chuẩn `WEB`, `APP`, `STORE`. Giá trị không được nhận diện đi vào nhóm `UNKNOWN` để quan sát, không bị bỏ qua.
- **Thời điểm chốt hồ sơ:** sau khi phân vùng được coi là hoàn thành theo watermark/SLA; mọi phép đối chiếu phải ghi `as_of`.
- **Phiên bản quy tắc:** cùng `rule_version` và cùng định nghĩa metric, vì thay đổi quy tắc có thể tạo “biến động chất lượng” giả.
- **Trạng thái bản ghi:** nếu tính doanh thu, chỉ chọn giao dịch đạt điều kiện thanh toán và chống đếm đôi; hồ sơ raw ở đây đếm **mọi trạng thái** để quan sát chất lượng ingest.

> **Lưu ý múi giờ:** UTC chỉ dùng để ví dụ dễ tái lập. Nếu nghiệp vụ chốt ngày theo Việt Nam, cần dùng `(event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date` tại tất cả điểm tính partition, kỳ vọng và baseline. Không trộn ngày UTC với ngày địa phương khi so sánh.

Trường thời điểm sự kiện bị thiếu không có phân vùng xác định: kiểm tra riêng các dòng `event_at IS NULL` trong raw hoặc đưa vào bucket `UNASSIGNED_DATE` ở hệ thống profiler. Nếu chỉ nhóm theo ngày hợp lệ, những dòng này có thể lọt khỏi báo cáo hoàn toàn.

### 2.2. Những metric nên lưu theo khóa phân vùng × nhóm

| Metric | Cách tính | Đọc kết quả đúng cách |
| --- | --- | --- |
| `raw_rows` | Tổng dòng trong nhóm | Đo khối lượng nhận vào; so với manifest hoặc baseline. |
| `missing_order_id_rows` | Số dòng thiếu mã đơn sau khi trim | Đo completeness theo trường; cần thêm kiểm tra mất cả nhóm. |
| `missing_amount_rows` | Số dòng `amount IS NULL` | Mẫu số là `raw_rows` của **chính nhóm**. |
| `nonpositive_amount_rows` | Số dòng `amount <= 0` | Chỉ là ví dụ validity; nghiệp vụ hoàn tiền có quy tắc riêng. |
| `distinct_order_ids` | Số mã đơn không rỗng khác nhau | Không đồng nghĩa với số giao dịch đúng; phải định nghĩa grain. |
| `duplicate_excess_rows` | Số dòng có khóa hợp lệ trừ số khóa khác nhau | Cho biết số dòng dư theo giả định một khóa/một nhóm. |
| `late_over_30m_rows` | Số dòng `ingested_at - event_at > 30 phút` | Đo sự kiện đến muộn so với SLA minh họa. |
| `positive_amount_sum` | Tổng giá trị dương của raw | Dùng quan sát phân bố; **không dùng ngay làm doanh thu**. |
| `missing_amount_pct` | `missing_amount_rows / raw_rows × 100` | Khi `raw_rows = 0`, tỷ lệ **không xác định**, không phải 0%. |

Các metric trên trực tiếp hỗ trợ đầy đủ, hợp lệ, duy nhất và kịp thời. Để đánh giá **accuracy**, phải đối soát với nguồn có thẩm quyền như sổ thanh toán. Để đánh giá **consistency**, phải kiểm tra quan hệ và trạng thái giữa các bảng, giữa nguồn/đích hoặc giữa các nhóm có quy tắc chung. Không suy ra accuracy/consistency chỉ vì số dòng, tỷ lệ `NULL` và miền giá trị đều tốt.

Một hồ sơ có thể lưu với khóa duy nhất:

`(dataset, partition_key, business_group, profile_version, as_of)`

Ngoài metric, cần các trường `source_system`, `run_id`, `watermark`, `rule_version` và `record_count_expected` để truy vết về lô dữ liệu và kỳ vọng ban đầu. Baseline chỉ hợp lệ khi **cùng ngữ nghĩa**, cùng đơn vị đo, cùng trạng thái hoàn thành và cùng cách lọc bản ghi.

## 3. Ví dụ thực hành PostgreSQL: tạo hồ sơ cho hai ngày

Toàn bộ ví dụ SQL trong bài dùng cú pháp **PostgreSQL**; các bảng tạm tồn tại trong **cùng một session**. Dữ liệu minh họa có 18 dòng raw ở hai ngày 08–09/12/2026. Ta giả định hai ngày đã kết thúc và đủ điều kiện chốt để đối chiếu.

### 3.1. Tạo dữ liệu đầu vào

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint PRIMARY KEY,
    order_id      text,
    event_at      timestamptz,
    ingested_at   timestamptz,
    sales_channel text,
    amount_vnd    numeric(14, 2),
    status        text
);

INSERT INTO raw_orders
  (ingest_row_id, order_id, event_at, ingested_at,
   sales_channel, amount_vnd, status)
VALUES
  (1001, 'W001', '2026-12-08 08:00+00', '2026-12-08 08:05+00',
   'WEB',   100000, 'PAID'),
  (1002, 'W002', '2026-12-08 09:00+00', '2026-12-08 09:10+00',
   'WEB',   200000, 'PAID'),
  (1003, 'W003', '2026-12-08 10:00+00', '2026-12-08 10:08+00',
   'WEB',   150000, 'CANCELLED'),
  (1004, 'W004', '2026-12-08 11:00+00', '2026-12-08 11:04+00',
   'WEB',    50000, 'PAID'),
  (1005, 'W005', '2026-12-08 12:00+00', '2026-12-08 12:15+00',
   'WEB',   120000, 'PAID'),
  (1006, 'A001', '2026-12-08 08:30+00', '2026-12-08 08:40+00',
   'APP',    80000, 'PAID'),
  (1007, 'A002', '2026-12-08 09:40+00', '2026-12-08 09:45+00',
   'APP',    90000, 'PAID'),
  (1008, 'A003', '2026-12-08 10:30+00', '2026-12-08 10:35+00',
   'APP',    60000, 'NEW'),
  (1009, 'A004', '2026-12-08 12:10+00', '2026-12-08 12:12+00',
   'APP',   110000, 'PAID'),
  (1010, 'S001', '2026-12-08 10:00+00', '2026-12-08 10:03+00',
   'STORE',  50000, 'PAID'),
  (1011, 'S002', '2026-12-08 11:00+00', '2026-12-08 11:08+00',
   'STORE',  70000, 'PAID'),
  (1012, 'W006', '2026-12-09 08:00+00', '2026-12-09 08:02+00',
   'WEB',   100000, 'PAID'),
  (1013, 'W007', '2026-12-09 09:00+00', '2026-12-09 09:40+00',
   'WEB',   300000, 'PAID'),
  (1014, 'W007', '2026-12-09 09:00+00', '2026-12-09 09:41+00',
   'WEB',   300000, 'PAID'),
  (1015, 'W008', '2026-12-09 10:00+00', '2026-12-09 10:06+00',
   'WEB',     NULL, 'PAID'),
  (1016, 'W009', '2026-12-09 11:00+00', '2026-12-09 11:04+00',
   'WEB',    -1000, 'PAID'),
  (1017, 'A005', '2026-12-09 12:00+00', '2026-12-09 12:03+00',
   'APP',   140000, 'PAID'),
  (1018, 'A006', '2026-12-09 13:00+00', '2026-12-09 13:04+00',
   'APP',    70000, 'PAID');
~~~

Ba dấu hiệu đã cài trong dữ liệu 09/12: WEB có `W007` xuất hiện hai lần, một dòng thiếu số tiền và một dòng số tiền âm; APP giảm số dòng; STORE không có bản ghi nào. Hai dòng `W007` được nhận muộn hơn 30 phút.

### 3.2. Chuẩn hóa khóa nhóm và tạo profile

Chuẩn hóa các tên nhóm trước khi `GROUP BY` để tránh chia sai nhóm khi có khoảng trắng hoặc khác chữ hoa/thường. Ở đây ta giữ nhóm `UNKNOWN` để phát hiện nguồn gửi mã kênh lạ.

~~~sql
CREATE TEMP VIEW normalized_orders AS
SELECT
    ingest_row_id,
    order_id,
    (event_at AT TIME ZONE 'UTC')::date AS event_date,
    event_at,
    ingested_at,
    CASE
        WHEN UPPER(BTRIM(sales_channel)) IN ('WEB', 'APP', 'STORE')
            THEN UPPER(BTRIM(sales_channel))
        ELSE 'UNKNOWN'
    END AS channel,
    amount_vnd,
    status
FROM raw_orders;

CREATE TEMP VIEW profile_by_day_channel AS
SELECT
    event_date,
    channel,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_vnd <= 0
    ) AS nonpositive_amount_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS distinct_order_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
    ) - COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS duplicate_excess_rows,
    COUNT(*) FILTER (
        WHERE ingested_at - event_at > INTERVAL '30 minutes'
    ) AS late_over_30m_rows,
    COALESCE(
        SUM(amount_vnd) FILTER (WHERE amount_vnd > 0), 0
    ) AS positive_amount_sum
FROM normalized_orders
GROUP BY event_date, channel;
~~~

**Kiểm tra phụ bắt buộc:** hồ sơ trên giữ `event_date IS NULL` thành một nhóm riêng ở PostgreSQL, nhưng các phép JOIN với lịch ngày dự kiến phía sau **không khớp với NULL**. Hãy đo lượng bản ghi không gán được ngày và định tuyến sang kiểm tra riêng:

~~~sql
SELECT COUNT(*) AS unassigned_event_date_rows
FROM raw_orders
WHERE event_at IS NULL;

SELECT
    event_date,
    channel,
    raw_rows,
    missing_amount_rows,
    nonpositive_amount_rows,
    duplicate_excess_rows,
    late_over_30m_rows,
    ROUND(
        100.0 * missing_amount_rows / NULLIF(raw_rows, 0), 2
    ) AS missing_amount_pct
FROM profile_by_day_channel
ORDER BY event_date, channel;
~~~

Kết quả kỳ vọng theo mẫu:

| Ngày UTC | Nhóm | Dòng raw | Thiếu amount | Amount ≤ 0 | Dòng trùng dư | Đến muộn > 30 phút |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 08/12 | APP | 4 | 0 | 0 | 0 | 0 |
| 08/12 | STORE | 2 | 0 | 0 | 0 | 0 |
| 08/12 | WEB | 5 | 0 | 0 | 0 | 0 |
| 09/12 | APP | 2 | 0 | 0 | 0 | 0 |
| 09/12 | WEB | 5 | 1 | 1 | 1 | 2 |

**Không có dòng 09/12–STORE** trong kết quả `GROUP BY`. Đó chính là lý do phải tạo tập nhóm kỳ vọng ở bước tiếp theo.

Ở WEB ngày 09/12, tỷ lệ thiếu amount là **1/5 = 20%**, tỷ lệ amount không dương là **1/5 = 20%**, còn số dòng đến muộn là **2/5 = 40%**. Dòng trùng dư là **1**, khác với **2 dòng cùng thuộc nhóm khóa `W007` bị trùng**. Nếu cần đếm tất cả dòng nằm trong các nhóm khóa trùng, phải dùng `COUNT(*) OVER (PARTITION BY event_date, channel, order_id)` rồi đếm những dòng có `count > 1`.

Giá trị `positive_amount_sum` của WEB ngày 09/12 là **700.000 VND** vì gồm hai dòng `W007` giống nhau, trong khi 08/12 là **620.000 VND**, có cả đơn `CANCELLED`. Đây là tổng để profiling raw, **không được diễn giải là doanh thu đúng**.

## 4. Phát hiện nhóm/phân vùng bị thiếu

### 4.1. Dùng danh sách khóa dự kiến thay vì chỉ quan sát raw

Giả sử theo hợp đồng nguồn, ba kênh `WEB`, `APP`, `STORE` đều phát sinh bản ghi mỗi ngày trong kỳ minh họa. Ta dựng ma trận hai ngày × ba kênh; trong sản xuất, danh sách này phải lấy từ **lịch vận hành, registry hoặc manifest có thẩm quyền**, có ngoại lệ cho ngày nghỉ và nhóm chưa hoạt động.

~~~sql
CREATE TEMP TABLE expected_day_channel (
    event_date date NOT NULL,
    channel    text NOT NULL,
    PRIMARY KEY (event_date, channel)
);

INSERT INTO expected_day_channel (event_date, channel)
VALUES
  ('2026-12-08', 'WEB'),
  ('2026-12-08', 'APP'),
  ('2026-12-08', 'STORE'),
  ('2026-12-09', 'WEB'),
  ('2026-12-09', 'APP'),
  ('2026-12-09', 'STORE');

SELECT
    e.event_date,
    e.channel,
    COALESCE(p.raw_rows, 0) AS observed_rows,
    CASE
        WHEN p.event_date IS NULL THEN 'MISSING_GROUP'
        ELSE 'PRESENT'
    END AS group_presence,
    ROUND(
        100.0 * p.missing_amount_rows / NULLIF(p.raw_rows, 0), 2
    ) AS missing_amount_pct
FROM expected_day_channel AS e
LEFT JOIN profile_by_day_channel AS p
  ON p.event_date = e.event_date
 AND p.channel = e.channel
ORDER BY e.event_date, e.channel;
~~~

Kết quả có đủ **6 tổ hợp mong đợi**, trong đó **09/12–STORE = 0 dòng, `group_presence = MISSING_GROUP`**. `missing_amount_pct` của nhóm này là `NULL`, nghĩa là **không thể tính tỷ lệ khi không có bản ghi**. Không ghi tỷ lệ bằng 0% vì như vậy báo cáo có thể đánh lừa rằng nhóm thiếu hoàn toàn là nhóm “không có lỗi”.

Để kiểm tra **nhóm không được khai báo** (ví dụ xuất hiện `UNKNOWN`, `PARTNER`), đối chiếu theo chiều ngược lại:

~~~sql
SELECT p.event_date, p.channel, p.raw_rows
FROM profile_by_day_channel AS p
LEFT JOIN expected_day_channel AS e
  ON e.event_date = p.event_date
 AND e.channel = p.channel
WHERE e.event_date IS NULL;
~~~

Truy vấn này tìm các tổ hợp có dữ liệu nhưng không nằm trong registry kỳ vọng. Với mẫu hiện tại, nó không trả dòng nào.

### 4.2. Phân biệt “thiếu nhóm” và “nhóm hợp lệ có 0 giao dịch”

Không phải ngày nào kênh STORE cũng phải có giao dịch. Nếu lịch hoạt động ghi cửa hàng đóng cửa, `0` có thể là đúng. Vì vậy, chính sách cần phân biệt:

- **EXPECTED_NONEMPTY:** nhóm kỳ vọng có ít nhất một bản ghi, thiếu hoàn toàn là lỗi.
- **EXPECTED_MAY_BE_EMPTY:** nhóm hợp lệ nhưng có thể không có giao dịch; cần heartbeat hoặc manifest từ nguồn để chứng minh nguồn đã gửi đủ.
- **NOT_EXPECTED:** nhóm không nằm trong phạm vi hoạt động của ngày đó; xuất hiện dữ liệu có thể là sai phân nhóm, hoặc là sản phẩm mới cần cập nhật contract.

Cách mạnh hơn phép đối chiếu đơn thuần theo lịch là dùng **manifest**: nguồn công bố `partition_key`, `group_key`, số bản ghi, thời điểm chốt và checksum/tổng kiểm tra. Khi nguồn tuyên bố STORE có 2 đơn nhưng đích có 0, ta có bằng chứng về **thiếu dữ liệu**, thay vì chỉ suy đoán từ lịch sử.

## 5. Đối chiếu hồ sơ với baseline và nhóm khác

### 5.1. So sánh số lượng qua các ngày

Để có cả nhóm mất hoàn toàn, phải tính `LAG` trên **ma trận dự kiến đã LEFT JOIN**, không chỉ trên những dòng hiện diện trong profile.

~~~sql
WITH observed AS (
    SELECT
        e.event_date,
        e.channel,
        p.raw_rows,
        COALESCE(p.raw_rows, 0) AS observed_rows
    FROM expected_day_channel e
    LEFT JOIN profile_by_day_channel p
      ON p.event_date = e.event_date
     AND p.channel = e.channel
),
compared AS (
    SELECT
        *,
        LAG(observed_rows) OVER (
            PARTITION BY channel ORDER BY event_date
        ) AS previous_rows
    FROM observed
)
SELECT
    event_date,
    channel,
    observed_rows,
    previous_rows,
    ROUND(
        100.0 * (observed_rows - previous_rows)
              / NULLIF(previous_rows, 0), 2
    ) AS change_percent,
    CASE
        WHEN raw_rows IS NULL THEN 'MISSING_GROUP'
        WHEN previous_rows IS NULL THEN 'NO_BASELINE'
        WHEN previous_rows > 0
         AND observed_rows < previous_rows * 0.70 THEN 'VOLUME_DROP'
        ELSE 'OK'
    END AS volume_check
FROM compared
ORDER BY event_date, channel;
~~~

Ở ngày 09/12: **APP giảm 50%** nên `VOLUME_DROP`; **STORE thiếu** nên `MISSING_GROUP`; **WEB vẫn 5 dòng** nên chỉ xét volume sẽ là `OK`, dù các luật chất lượng trong ngày này đã xấu đi. Đây là ngưỡng minh họa **giảm trên 30%**. Với nhóm chỉ có 2–4 dòng, thay đổi 1–2 dòng có thể tạo tỷ lệ rất lớn; thực tế cần thêm ngưỡng số lượng tuyệt đối và độ tin cậy, không kết luận nguyên nhân chỉ từ phần trăm.

**Baseline hợp lý** nên xem xét giờ nhận đủ dữ liệu, thứ trong tuần, dịp lễ, khuyến mại, mùa vụ và lịch vận hành. So sánh ngày Thứ Hai với Chủ nhật dễ tạo cảnh báo giả. Với streaming, chỉ đối chiếu phân vùng đã qua **watermark + grace period**; trong thời gian đang nhận dữ liệu, hồ sơ chỉ là tạm thời và có thể được tính lại.

### 5.2. So sánh tỷ lệ thay vì chỉ số lượng tuyệt đối

Số dòng mỗi nhóm khác nhau, nên không thể so trực tiếp số dòng lỗi. Nếu WEB có 10 dòng lỗi trên 10.000 dòng, APP có 3 dòng lỗi trên 5 dòng, APP cần được ưu tiên dù số lỗi tuyệt đối nhỏ hơn.

Ví dụ truy vấn hiển thị tỷ lệ hợp lệ:

~~~sql
SELECT
    event_date,
    channel,
    raw_rows,
    ROUND(100.0 * missing_amount_rows / NULLIF(raw_rows, 0), 2)
        AS missing_amount_pct,
    ROUND(100.0 * nonpositive_amount_rows / NULLIF(raw_rows, 0), 2)
        AS nonpositive_amount_pct,
    ROUND(100.0 * late_over_30m_rows / NULLIF(raw_rows, 0), 2)
        AS late_over_30m_pct,
    ROUND(100.0 * duplicate_excess_rows / NULLIF(raw_rows, 0), 2)
        AS duplicate_excess_pct
FROM profile_by_day_channel
ORDER BY event_date, channel;
~~~

**Quan trọng về mẫu số và diễn giải:**

- Tỷ lệ `duplicate_excess_pct` là tỷ lệ **dòng dư theo khóa**, không phải tỷ lệ toàn bộ dòng thuộc nhóm khóa trùng.
- Một dòng có thể vi phạm nhiều luật; không cộng các tỷ lệ lỗi để kết luận “tỷ lệ dòng lỗi tổng”.
- Các tỷ lệ phân theo channel cần dùng **cùng tập bản ghi, cùng quy tắc lọc**. Khi tính chất lượng tổng, hãy cộng **tử số và mẫu số** rồi mới chia; trung bình các phần trăm nhóm có kích thước khác nhau sẽ gây sai lệch.
- Khi thay đổi tỷ trọng các nhóm, chất lượng toàn bảng có thể cải thiện dù mỗi nhóm xấu đi hoặc ngược lại. Đây là lý do phải xem cả **tỷ lệ theo nhóm** và **tỷ trọng nhóm trong tổng số dòng** (hiện tượng có liên quan đến nghịch lý Simpson).

Tỷ trọng nhóm trong mỗi ngày có thể tính như sau:

~~~sql
SELECT
    event_date,
    channel,
    raw_rows,
    ROUND(
        100.0 * raw_rows
              / NULLIF(SUM(raw_rows) OVER (PARTITION BY event_date), 0), 2
    ) AS share_of_day_percent
FROM profile_by_day_channel
WHERE event_date IS NOT NULL
ORDER BY event_date, channel;
~~~

Kết quả phản ánh tỷ trọng theo **các nhóm đã nhận được dữ liệu**. Nếu một nhóm mất hoàn toàn, nó sẽ không xuất hiện; cần kết hợp với ma trận kỳ vọng ở phần 4 để không che giấu tình trạng thiếu dữ liệu.

### 5.3. Đối chiếu với manifest hệ thống nguồn

Lịch sử chỉ giúp chỉ ra thay đổi, chưa chứng minh rằng thay đổi là lỗi. Khi có số liệu nguồn đáng tin cậy, ta có thể đối chiếu theo cùng `event_date` và `channel`:

~~~sql
WITH source_manifest(event_date, channel, source_orders) AS (
    VALUES
      (DATE '2026-12-09', 'WEB',   4::bigint),
      (DATE '2026-12-09', 'APP',   2::bigint),
      (DATE '2026-12-09', 'STORE', 2::bigint)
)
SELECT
    m.event_date,
    m.channel,
    m.source_orders,
    COALESCE(p.raw_rows, 0) AS received_raw_rows,
    COALESCE(p.distinct_order_ids, 0) AS distinct_order_ids,
    COALESCE(p.raw_rows, 0) - m.source_orders AS raw_row_delta,
    COALESCE(p.distinct_order_ids, 0) - m.source_orders
        AS distinct_order_delta
FROM source_manifest m
LEFT JOIN profile_by_day_channel p
  ON p.event_date = m.event_date
 AND p.channel = m.channel
ORDER BY m.channel;
~~~

Giả định `source_orders` trong manifest là **số đơn duy nhất theo khóa nghiệp vụ**. Ta thu được:

| Ngày 09/12 | Nguồn khai báo | Dòng raw đích | Mã đơn duy nhất | Lệch raw | Lệch mã duy nhất |
| --- | ---: | ---: | ---: | ---: | ---: |
| APP | 2 | 2 | 2 | 0 | 0 |
| STORE | 2 | 0 | 0 | -2 | -2 |
| WEB | 4 | 5 | 4 | +1 | 0 |

WEB có một lần nhận dư, STORE mất hai đơn so với nguồn. Việc số lượng khóa WEB khớp **chưa chứng minh** số tiền và trạng thái đúng. Đối chiếu tính chính xác phải bổ sung số tiền thực trả từ sổ thanh toán, trạng thái tại cùng thời điểm, khóa đối soát và kiểm tra những khóa chỉ tồn tại ở một phía bằng `FULL OUTER JOIN` hoặc `LEFT JOIN` thích hợp.

Trong hệ thống CDC, số dòng sự kiện có thể lớn hơn số đơn hiện hành; khi đó không được so số sự kiện nguồn với số khóa đơn đích. Hãy khai báo rõ manifest đo **events**, **changes** hay **business entities** trước khi lấy hiệu.

## 6. Tạo quyết định chất lượng và cảnh báo bằng Java

SQL tạo dữ liệu profile; Java có thể đọc các hàng kết quả này và quyết định **PASS / WARN / BLOCK** theo hợp đồng. Ví dụ độc lập sau dùng **Java 17+** và mô phỏng bước so sánh hai profile:

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class ProfileComparison {
    record Profile(
        LocalDate day,
        String channel,
        long rows,
        long missingAmount,
        long nonPositiveAmount,
        long duplicateExcess,
        long lateRows
    ) {}

    record Finding(String code, String message, String severity) {}

    static List<Finding> compare(
            Profile previous,
            Profile current,
            boolean expectedNonEmpty) {
        List<Finding> findings = new ArrayList<>();

        if (current == null) {
            if (expectedNonEmpty) {
                findings.add(new Finding(
                    "MISSING_GROUP", "Thiếu toàn bộ nhóm dự kiến", "BLOCK"));
            }
            return findings;
        }

        if (previous != null && previous.rows() > 0
                && current.rows() < previous.rows() * 0.70) {
            findings.add(new Finding(
                "VOLUME_DROP", "Số dòng giảm trên 30%", "WARN"));
        }
        if (current.missingAmount() > 0
                || current.nonPositiveAmount() > 0) {
            findings.add(new Finding(
                "AMOUNT_QUALITY", "Thiếu hoặc sai miền số tiền", "BLOCK"));
        }
        if (current.duplicateExcess() > 0) {
            findings.add(new Finding(
                "DUPLICATE_ORDERS", "Có dòng dư theo khóa đơn", "BLOCK"));
        }
        if (current.lateRows() > 0) {
            findings.add(new Finding(
                "LATE_ARRIVAL", "Có sự kiện đến muộn", "WARN"));
        }
        return List.copyOf(findings);
    }

    public static void main(String[] args) {
        LocalDate previousDay = LocalDate.parse("2026-12-08");
        LocalDate currentDay  = LocalDate.parse("2026-12-09");

        Profile oldWeb = new Profile(
            previousDay, "WEB", 5, 0, 0, 0, 0);
        Profile newWeb = new Profile(
            currentDay, "WEB", 5, 1, 1, 1, 2);

        Profile oldApp = new Profile(
            previousDay, "APP", 4, 0, 0, 0, 0);
        Profile newApp = new Profile(
            currentDay, "APP", 2, 0, 0, 0, 0);

        Profile oldStore = new Profile(
            previousDay, "STORE", 2, 0, 0, 0, 0);

        System.out.println("WEB:   " + compare(oldWeb, newWeb, true));
        System.out.println("APP:   " + compare(oldApp, newApp, true));
        System.out.println("STORE: " + compare(oldStore, null, true));
    }
}
~~~

Kết quả minh họa: **WEB có lỗi amount và trùng khóa ở mức BLOCK, cùng cảnh báo đến muộn; APP có cảnh báo volume giảm; STORE bị BLOCK do nhóm dự kiến không có dữ liệu**.

Ví dụ Java này cố ý chỉ xử lý một nhóm đã được chuẩn hóa; hệ thống thật cần thêm kiểm tra `day/channel` có khớp giữa profile và baseline, `profile_version` tương thích, `as_of/watermark` đã sẵn sàng, khối lượng tối thiểu để tránh cảnh báo nhiễu và ngoại lệ lịch vận hành. Trạng thái tổng của batch nên chọn theo độ nghiêm trọng cao nhất của các nhóm **bắt buộc**, đồng thời giữ chi tiết từng `Finding` để điều tra.

**Không so sánh ngày chưa chốt với ngày đã chốt.** Nếu một nhóm có 0 bản ghi vì pipeline đang xử lý, kết quả ban đầu là `PENDING/INCOMPLETE`; chỉ sau thời hạn SLA và kiểm tra manifest mới đưa ra `MISSING_GROUP` có ý nghĩa hành động.

## 7. Khắc phục và giám sát kết quả đối chiếu

Khi profile thay đổi, người vận hành cần trả lời **thay đổi ở đâu, xuất hiện từ khi nào, ảnh hưởng đến dữ liệu nào, cần làm gì để phục hồi?**

Một quy trình xử lý điển hình:

1. **Khoanh vùng:** từ `dataset + event_date + channel` xác định manifest nguồn, batch/run, partition vật lý, khóa liên quan và báo cáo downstream.
2. **Phân loại:** thiếu nhóm; giảm volume; tăng tỷ lệ lỗi; trùng khóa; đến muộn; thay đổi phân bố có thể hợp lệ. Kiểm tra lịch hoạt động và watermark trước khi gắn nhãn lỗi.
3. **Đối soát nguồn:** kiểm tra số lượng theo cùng grain, tập khóa thiếu/thừa, tổng theo loại tiền và trạng thái; phân biệt lỗi nguồn, lỗi ingest và lỗi transform.
4. **Giữ bằng chứng:** lưu profile trước/sau, rule version, sample đã khử thông tin nhạy cảm và ID bản ghi lỗi. Chỉ cách ly bản ghi cần xử lý; giữ raw gốc theo chính sách lưu trữ.
5. **Sửa tại nguồn hoặc khôi phục pipeline:** sửa mapping channel/schema, replay sự kiện bị mất hoặc xử lý retry idempotent theo khóa sự kiện/phiên bản.
6. **Tính lại hồ sơ:** sau backfill, chạy lại cùng phép đo cho partition/nhóm bị ảnh hưởng và đối chiếu với manifest. Đồng bộ lại downstream nếu báo cáo đã dùng dữ liệu sai.
7. **Đóng sự cố có chứng cứ:** ghi chủ sở hữu, nguyên nhân gốc, thời điểm sửa, độ lệch trước/sau và kiểm soát phòng ngừa tái phát.

Với dữ liệu minh họa, cần điều tra vì sao APP giảm 4 → 2, khôi phục/đối soát hai đơn STORE chưa nhận và kiểm tra retry của `W007`. Các dòng WEB thiếu/sai amount phải được cách ly hoặc chặn khỏi tập dữ liệu tin cậy trước khi tính toán tài chính. Đối với sự kiện đến muộn, cần xác nhận liệu cửa sổ tổng hợp đã đóng chưa để quyết định tính lại.

### Metric vận hành nên lưu lâu dài

| Phạm vi | Metric/nhãn | Mục đích |
| --- | --- | --- |
| Mỗi `dataset/partition/group` | `raw_rows`, `expected_rows`, `missing_group`, `freshness_minutes` | Biết phân vùng/nhóm có đến đủ và đúng hạn không. |
| Mỗi `dataset/partition/group/rule` | `violation_rows`, `violation_rate`, `severity` | Xác định luật và nhóm đang xấu đi. |
| Mỗi lần đối chiếu | `baseline_period`, `delta_count`, `delta_pct`, `profile_version` | Kiểm tra nguyên nhân của biến động. |
| Mỗi lần chạy | `run_id`, `watermark`, `status`, `checked_at` | Chẩn đoán, replay và theo dõi phục hồi. |

Đừng nhúng `order_id`, mã khách hàng hoặc payload vào nhãn metric của hệ thống time series; số lượng chuỗi nhãn sẽ bùng nổ và có nguy cơ lộ dữ liệu. Chi tiết từng bản ghi thuộc kho lỗi/quarantine có phân quyền. Cảnh báo nên chỉ rõ phân vùng, nhóm, luật, mức độ nghiêm trọng và đường dẫn run để người nhận xử lý được.

### Những sai lầm cần tránh

- **Chỉ so profile tổng:** bỏ qua nhóm nhỏ bị mất hoàn toàn hoặc lỗi tập trung ở một kênh.
- **Chỉ dùng `INNER JOIN` khi so nhóm:** nhóm có ở một phía mà không có ở phía kia sẽ biến mất. Dùng `LEFT JOIN` từ danh sách dự kiến hoặc `FULL OUTER JOIN` để xem cả hai phía.
- **Tính tỷ lệ 0% cho nhóm không có dòng:** sai về mẫu số; biểu diễn nhóm thiếu và tỷ lệ không xác định riêng biệt.
- **So số lượng theo hai grain khác nhau:** event so với entity, raw so với curated hoặc partition theo ngày ingest so với ngày nghiệp vụ.
- **So phân vùng chưa hoàn tất:** biến động chỉ do pipeline chưa xử lý xong, cần watermark/SLA.
- **Bỏ qua đổi quy tắc và đổi danh mục nhóm:** metric có thể không so được nếu version hoặc mapping channel khác.
- **Dựa vào ngưỡng tỷ lệ duy nhất:** nhóm nhỏ dao động lớn; cần ngưỡng tuyệt đối, lịch sử và bối cảnh nghiệp vụ.
- **Nhầm số dòng khớp với accuracy:** vẫn phải đối soát giá trị, khóa thiếu/thừa và nguồn có thẩm quyền.

## 8. Bài tập thực hành

Thực hiện các bài sau dựa trên SQL ở phần 3–5:

1. **Đọc profile:** xác nhận tổng 18 dòng; liệt kê số dòng theo năm tổ hợp `event_date × channel` có dữ liệu. Giải thích vì sao ma trận dự kiến gồm sáu tổ hợp.
2. **Đo biến động:** xác định nhóm thay đổi trên 30% số dòng; diễn giải riêng nhóm 0 dòng và một nhóm có số dòng không đổi nhưng chất lượng giảm.
3. **Đối chiếu tỷ lệ:** tính `missing_amount_pct`, `nonpositive_amount_pct` và `late_over_30m_pct` của WEB ngày 09/12. Giải thích vì sao không cộng chúng để ra tỷ lệ dòng lỗi tổng.
4. **So với manifest:** chạy truy vấn của phần 5.3; chỉ ra nhóm nào dư lần nhận và nhóm nào thiếu đơn. Đề xuất truy vấn tìm danh sách khóa bị thiếu bằng anti-join khi có bảng danh sách khóa nguồn.
5. **Thêm phân nhóm:** bổ sung `status` vào khóa hồ sơ để so WEB–PAID và WEB–CANCELLED. Khi đó, cần cập nhật bảng nhóm dự kiến thế nào để tránh kết luận sai rằng không có giao dịch CANCELLED là lỗi?
6. **Đổi ngày nghiệp vụ:** chuyển partition từ UTC sang `Asia/Ho_Chi_Minh` và xác định yêu cầu đồng bộ đối với manifest, watermark và baseline.
7. **Ứng phó sự cố:** phác thảo quy trình xử lý khi STORE mất hai đơn, WEB có khóa trùng, một dòng amount âm và sự kiện đến muộn; chỉ rõ điều kiện được phép công bố lại dữ liệu.

**Đáp án kiểm tra nhanh:** ngày 08/12 có 11 dòng (WEB 5, APP 4, STORE 2); ngày 09/12 có 7 dòng (WEB 5, APP 2, STORE 0). APP giảm **50%**; STORE **MISSING_GROUP** so với hợp đồng; WEB ngày 09/12 có **20% thiếu amount, 20% amount không dương, 40% đến muộn**, một dòng trùng dư, mặc dù số dòng không đổi. Manifest ngày 09/12 cho thấy WEB dư **1 dòng raw**, STORE thiếu **2 mã đơn**.

## Ghi nhớ

**Đối chiếu data profiling phải diễn ra ở cùng hạt dữ liệu, cùng cách chia phân vùng, cùng định nghĩa nhóm và cùng trạng thái hoàn tất.** Hãy đặt nhóm quan sát cạnh **nhóm dự kiến**, so mỗi nhóm với baseline phù hợp và so dữ liệu đích với nguồn có thẩm quyền. Nhờ đó có thể phát hiện cả **nhóm biến mất**, **khối lượng thay đổi**, **tỷ lệ lỗi tăng** và **sai khác nghiệp vụ** — những vấn đề mà một kiểm tra định dạng hay một profile tổng toàn bảng không phát hiện đầy đủ.
