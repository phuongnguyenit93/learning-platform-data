# Đối chiếu số lượng mong đợi với số lượng thực nhận

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **tính đầy đủ (completeness)** không chỉ là tỷ lệ ô dữ liệu không rỗng. Một bảng có 100% giá trị `NOT NULL` trong những dòng đã nhận vẫn có thể thiếu một nửa số giao dịch, mất nguyên một phân vùng hoặc trùng một bản ghi để “bù” cho bản ghi khác bị thất lạc.

Bài học thuộc chương **Tính đầy đủ** hướng dẫn đối chiếu **số lượng mong đợi** (*expected count*) với **số lượng thực nhận** (*received count*) ở cấp nguồn, phân vùng, nhóm nghiệp vụ và các bước pipeline. Nội dung kết hợp **data profiling**, quy tắc chất lượng, chỉ số đo lường, phát hiện bất thường và kiểm soát bằng **SQL/Java**; đồng thời chỉ rõ ranh giới giữa tính đầy đủ và các chiều chất lượng **hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**.

Sau bài học, người học có thể:

1. Xác định nguồn kỳ vọng có thẩm quyền, **hạt dữ liệu (grain)**, khoảng thời gian và điều kiện chốt.
2. Tính và diễn giải độ lệch số lượng, tỷ lệ bao phủ và số bản ghi còn thiếu.
3. Phát hiện trường hợp **số dòng khớp nhưng dữ liệu vẫn thiếu** do nạp trùng, sai nhóm hoặc thừa bản ghi không thuộc nguồn.
4. Phát hiện nhóm/phân vùng hoàn toàn không có dữ liệu nhờ ma trận khóa kỳ vọng.
5. Đối chiếu danh sách **event ID** bằng anti-join, kiểm tra dữ liệu ở từng bước pipeline.
6. Đưa ra quyết định **PASS / WARN / BLOCK / HOLD**, điều tra và khôi phục dữ liệu có dấu vết.

## 1. “Đầy đủ” có nhiều cấp độ

Ví dụ, một hệ thống đơn hàng có ba bảng:

- **Nguồn giao dịch** phát ra sự kiện đơn hàng;
- **Raw/staging** nhận các sự kiện;
- **Curated** lưu trạng thái đơn hàng cuối cùng để phục vụ báo cáo.

Một kiểm tra như `COUNT(*)` ở raw chỉ cho biết số **dòng vật lý** đang tồn tại. Nó chưa trả lời nguồn đã phát bao nhiêu sự kiện, đã nhận đúng những sự kiện nào và có lặp do cơ chế retry hay không.

| Cấp kiểm tra | Đơn vị được đo | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Trường** | Ô dữ liệu trên một dòng | `order_id` hoặc `amount_vnd` có thiếu không? |
| **Bản ghi** | Một dòng thỏa điều kiện nghiệp vụ | Đơn đã thanh toán có đủ mã khách, thời điểm và số tiền không? |
| **Tập dữ liệu** | Sự kiện, khóa nghiệp vụ, partition, nhóm | Đã nhận đủ các đơn/sự kiện kỳ vọng chưa? |
| **Quy trình** | Tập bản ghi đi qua một stage | Nguồn gửi 1.000 sự kiện, vì sao đích chỉ có 985? |

Bài này tập trung vào **đầy đủ theo tập và quy trình**. Một pipeline có thể đạt tỷ lệ đầy đủ theo trường rất cao nhưng thất bại trong phép đối chiếu số lượng. Ngược lại, đủ số lượng vẫn có thể chứa giá trị sai tiền, sai trạng thái hoặc bản ghi trùng.

### 1.1. Phân biệt ba phép đếm

- **Dòng vật lý nhận được** (`raw_rows`): mỗi lần hệ thống ghi một bản ghi, kể cả retry.
- **Khóa sự kiện duy nhất** (`distinct_event_ids`): số mã sự kiện không rỗng, sau quy tắc chuẩn hóa đã công bố.
- **Khóa kỳ vọng thực sự có mặt** (`matched_expected_ids`): số mã trong danh sách sự kiện nguồn được tìm thấy ở đích, **đúng phân vùng và nhóm**.

Ba đại lượng này chỉ bằng nhau khi dữ liệu không trùng, không thừa, không thiếu mã và khớp danh sách nguồn. Nếu một sự kiện được ghi hai lần và một sự kiện khác bị mất:

\[
\text{raw\_rows}=\text{expected\_events}
\]

nhưng

\[
\text{matched\_expected\_ids}<\text{expected\_events}.
\]

Vì vậy, việc so `COUNT(*)` với một tổng kỳ vọng là **điểm khởi đầu**, chưa phải bằng chứng đầy đủ tuyệt đối.

### 1.2. Phải xác định grain trước khi đối chiếu

Giả sử nguồn gửi 100 **sự kiện thay đổi trạng thái đơn** qua CDC, nhưng đích lưu 70 **đơn hàng hiện hành**. Kết luận “thiếu 30 đơn” là sai nếu một đơn có nhiều sự kiện.

| Nguồn / đích | Grain | Khóa so sánh phù hợp |
| --- | --- | --- |
| Outbox/event stream | Một sự kiện phát ra | `event_id` |
| CDC history | Một phiên bản thay đổi | `(order_id, version)` hoặc khóa sự kiện nguồn |
| Curated current orders | Một đơn hàng hiện hành | `order_id` |
| Tổng hợp ngày | Một nhóm/ngày | `(business_date, channel)` và số lượng theo phép biến đổi |

Khi grain thay đổi do **lọc, gộp, JOIN 1:N hoặc phân rã dữ liệu**, không dùng tỷ lệ `output_rows / input_rows` làm completeness nếu chưa xác định số dòng đầu ra **đáng lẽ có** theo phép biến đổi. Phải có hợp đồng biến đổi hoặc đối chiếu **tập khóa**.

## 2. Xác định số lượng mong đợi từ nguồn đáng tin cậy

### 2.1. Ưu tiên manifest hoặc sổ sự kiện nguồn

**Manifest** là bản mô tả lô dữ liệu được nguồn công bố, thường gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `source_system` | Hệ thống nào phát hành dữ liệu |
| `business_date` / `partition_key` | Phạm vi sự kiện và cách chốt ngày |
| `channel` / `business_group` | Nhóm nghiệp vụ nếu số liệu được phân tách |
| `expected_events` | Số sự kiện duy nhất mà nguồn khẳng định thuộc phạm vi |
| `snapshot_id` / `batch_id` | Phiên bản chụp nguồn, dùng cho truy vết và replay |
| `finalized_at` | Thời điểm nguồn xác nhận đã chốt phạm vi |
| `schema_version` / `checksum` | Thông tin bổ trợ để phát hiện lệch phiên bản hoặc nội dung |

Nguồn phát hành manifest phải là **nguồn có thẩm quyền** cho đơn vị đo đã ghi. Nếu manifest khai báo số **đơn duy nhất** nhưng raw đếm **event log**, ta vẫn đang so sai mẫu số.

Cách thiết kế nguồn kỳ vọng đáng tin:

1. Nguồn phát sự kiện với `event_id` ổn định, duy nhất trong phạm vi đã công bố.
2. Nguồn chốt manifest bằng thao tác có quy tắc, bảo đảm con số được tính trên snapshot cụ thể.
3. Pipeline nhận và ghi `snapshot_id`, partition, `event_id`, dấu thời gian nhận.
4. Bộ kiểm tra đối chiếu cùng **snapshot, grain, múi giờ và cửa sổ chốt**.
5. Nếu có nhật ký khóa sự kiện nguồn, đối chiếu danh sách ID để xác định bản ghi bị mất hoặc nhận dư.

**Không lấy số dòng đã nhận làm số kỳ vọng**, vì khi mất dữ liệu cả tử số và mẫu số sẽ cùng giảm, khiến chỉ số luôn bằng 100%.

### 2.2. Khi chưa có manifest

Có thể dùng một số căn cứ thay thế, tùy độ tin cậy:

- **Sequence/offset có bảo đảm không gián đoạn:** kiểm tra khoảng ID hoặc offset còn thiếu; chỉ hợp lệ nếu nhà phát hành quy định rõ phạm vi, tính liên tục và trường hợp tombstone.
- **Danh sách khóa hoặc sổ xuất dữ liệu:** so số lượng và từng khóa, có snapshot.
- **Báo cáo kiểm soát của nguồn:** số giao dịch theo ngày, nguồn, loại nghiệp vụ.
- **Baseline thống kê:** cùng thứ trong tuần, ngày lễ, giờ hoạt động hoặc phân bố lịch sử.

Baseline thống kê giúp **phát hiện bất thường**, nhưng không thể chứng minh chính xác “thiếu 27 giao dịch” khi nguồn không cung cấp bằng chứng. Hãy phân biệt **expected theo contract/manifest** với **expected ước lượng** trong metric và severity.

### 2.3. Chốt thời gian và múi giờ

Một phân vùng `2026-12-09` có thể là **ngày nghiệp vụ theo Việt Nam** hoặc **ngày UTC**. Hai cách xác định khác nhau sẽ tạo số lượng khác nhau tại ranh giới ngày. Hợp đồng phải thống nhất:

- `event_at` (khi sự kiện xảy ra), `ingested_at` (khi pipeline nhận), và `as_of` (khi kiểm tra).
- Múi giờ và quy tắc tính `business_date`.
- **Watermark**, thời gian chờ dữ liệu muộn (*grace period*) và thời điểm `finalized_at`.
- Trường hợp nguồn chốt xong nhưng bổ sung sự kiện hồi tố: **tạo manifest phiên bản mới** và tính lại so sánh, không lặng lẽ sửa lịch sử.

Chỉ kết luận thiếu dữ liệu khi kỳ đã đến hạn và có đủ bằng chứng nguồn. Khi chưa chốt, nên trả **HOLD/PENDING** hoặc trạng thái **PROVISIONAL**.

## 3. Mô hình đo và công thức

Với mỗi tổ hợp `(source_system, business_date, channel, snapshot_id)`, ký hiệu:

- \(E\): số sự kiện duy nhất nguồn công bố.
- \(R\): số dòng raw vật lý nhận được.
- \(U\): số mã sự kiện khác rỗng, duy nhất trong phạm vi.
- \(M\): số mã kỳ vọng có mặt đúng phạm vi tại đích.
- \(X\): số mã sự kiện đích không có trong danh sách kỳ vọng hoặc nằm sai phạm vi.
- \(D\): số lần nạp trùng dư trong phạm vi, **chỉ tính cho mã sự kiện hợp lệ không rỗng**.

Các chỉ số quan trọng:

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| `raw_delta` | \(R-E\) | Chênh lệch **dòng vật lý**, có thể bị trùng/thừa bù cho dòng mất. |
| `distinct_delta` | \(U-E\) | Chênh lệch mã duy nhất, vẫn chưa xác định chúng có đúng là các mã nguồn hay không. |
| `raw_to_expected_pct` | \(100R/E\) | Tỷ số số dòng nhận được trên số sự kiện nguồn, **có thể trên 100%**. |
| `distinct_to_expected_pct` | \(100U/E\) | Chỉ số sơ bộ theo số mã duy nhất; không chứng minh khớp từng mã. |
| **`key_coverage_pct`** | \(100M/E\) | Độ phủ khóa nguồn khi có danh sách khóa kỳ vọng đầy đủ. |
| **`missing_expected_keys`** | \(E-M\) | Số khóa nguồn chưa tìm thấy đúng phạm vi. |
| `duplicate_excess_rows` | Số dòng có ID không rỗng − \(U\) | Số dòng nạp dư do lặp ID trong phạm vi. |

Với \(E=0\), mọi tỷ số có \(E\) ở mẫu số phải biểu diễn là **`NULL`/không xác định**, không tự động 100%. Trường hợp nguồn **đã chốt và xác nhận 0 sự kiện**, đích cũng 0 là một trạng thái **MATCH_EMPTY** hợp lệ; ngược lại, chưa nhận manifest là **UNKNOWN/HOLD**, không thể coi là nguồn khẳng định 0.

Một số nguyên tắc khi tổng hợp:

- Cộng **tử số và mẫu số theo các phạm vi không chồng lấn** trước khi tính tỷ lệ toàn hệ thống.
- `raw_delta = 0` không chứng minh không mất bản ghi.
- `R > E` có thể do retry, phát trùng hoặc sai scope; không cắt tỷ lệ về 100%.
- `U = E` vẫn có thể thiếu khóa đúng nếu một khóa ngoài nguồn thay thế một khóa thất lạc.
- Nếu mỗi nguồn có khóa khác định dạng, cần quy tắc chuẩn hóa và định danh namespace rõ ràng.
- Nếu `event_id` rỗng, phải có **metric lỗi riêng**: không đưa dòng đó vào `U` để làm sai phép đếm.

## 4. Thực hành PostgreSQL: số lượng khớp nhưng vẫn thiếu sự kiện

Bộ dữ liệu sau chạy trên **PostgreSQL**, trong **cùng một session** vì sử dụng bảng tạm. Tất cả thời điểm minh họa tính theo UTC. Ta giả định mỗi `event_id` đại diện **một sự kiện nguồn duy nhất**, và manifest được chốt trước mốc kiểm tra `2026-12-10 10:00:00+00`.

### 4.1. Tạo manifest kỳ vọng

~~~sql
CREATE TEMP TABLE source_manifest (
    business_date  date NOT NULL,
    channel        text NOT NULL,
    snapshot_id    text NOT NULL,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at   timestamptz,
    PRIMARY KEY (business_date, channel)
);

INSERT INTO source_manifest
    (business_date, channel, snapshot_id, expected_events, finalized_at)
VALUES
    ('2026-12-08', 'WEB',   'snap-008', 3, '2026-12-09 00:00+00'),
    ('2026-12-08', 'APP',   'snap-008', 2, '2026-12-09 00:00+00'),
    ('2026-12-08', 'STORE', 'snap-008', 1, '2026-12-09 00:00+00'),
    ('2026-12-09', 'WEB',   'snap-009', 4, '2026-12-10 09:45+00'),
    ('2026-12-09', 'APP',   'snap-009', 3, '2026-12-10 09:45+00'),
    ('2026-12-09', 'STORE', 'snap-009', 2, '2026-12-10 09:45+00');
~~~

Nguồn công bố **6 sự kiện ngày 08/12** và **9 sự kiện ngày 09/12**, tổng cộng **15 sự kiện**. Trong ví dụ, cả sáu tổ hợp ngày × kênh đều được kỳ vọng xuất hiện.

### 4.2. Tạo dữ liệu raw thực nhận

~~~sql
CREATE TEMP TABLE raw_events (
    ingest_row_id bigint PRIMARY KEY,
    event_id      text,
    business_date date,
    channel       text,
    order_id      text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_events
    (ingest_row_id, event_id, business_date, channel, order_id,
     event_at, ingested_at)
VALUES
    ( 1, 'E001', '2026-12-08', 'WEB',   'O001',
      '2026-12-08 08:00+00', '2026-12-08 08:02+00'),
    ( 2, 'E002', '2026-12-08', 'WEB',   'O002',
      '2026-12-08 08:10+00', '2026-12-08 08:12+00'),
    ( 3, 'E003', '2026-12-08', 'WEB',   'O003',
      '2026-12-08 08:20+00', '2026-12-08 08:21+00'),
    ( 4, 'E004', '2026-12-08', 'APP',   'O004',
      '2026-12-08 08:30+00', '2026-12-08 08:33+00'),
    ( 5, 'E005', '2026-12-08', 'APP',   'O005',
      '2026-12-08 08:40+00', '2026-12-08 08:42+00'),
    ( 6, 'E006', '2026-12-08', 'STORE', 'O006',
      '2026-12-08 08:50+00', '2026-12-08 08:53+00'),
    ( 7, 'E007', '2026-12-09', 'WEB',   'O007',
      '2026-12-09 08:00+00', '2026-12-09 08:03+00'),
    ( 8, 'E008', '2026-12-09', 'WEB',   'O008',
      '2026-12-09 08:10+00', '2026-12-09 08:12+00'),
    ( 9, 'E008', '2026-12-09', 'WEB',   'O008',
      '2026-12-09 08:10+00', '2026-12-09 08:13+00'),
    (10, 'E009', '2026-12-09', 'WEB',   'O009',
      '2026-12-09 08:20+00', '2026-12-09 08:23+00'),
    (11, 'E010', '2026-12-09', 'APP',   'O010',
      '2026-12-09 08:30+00', '2026-12-09 08:32+00'),
    (12, 'E011', '2026-12-09', 'APP',   'O011',
      '2026-12-09 08:40+00', '2026-12-09 08:41+00');
~~~

Ngày 09/12, WEB nhận 4 dòng nhưng chỉ có 3 mã sự kiện duy nhất vì `E008` bị nạp hai lần. APP nhận 2 dòng thay vì 3; STORE không nhận dòng nào dù nguồn khai báo có 2 sự kiện.

### 4.3. Lập hồ sơ số lượng thực nhận

~~~sql
CREATE TEMP VIEW observed_profiles AS
SELECT
    business_date,
    channel,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT NULLIF(BTRIM(event_id), '')) AS distinct_event_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(event_id), '') IS NULL
    ) AS missing_event_id_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
    )
      - COUNT(DISTINCT NULLIF(BTRIM(event_id), ''))
        AS duplicate_excess_rows
FROM raw_events
GROUP BY business_date, channel;

SELECT *
FROM observed_profiles
ORDER BY business_date, channel;
~~~

Hồ sơ trả **5 nhóm có dữ liệu**, không có dòng cho ngày **09/12 – STORE**. Cần đối chiếu từ manifest để nhóm mất hoàn toàn vẫn xuất hiện.

### 4.4. LEFT JOIN từ tập nhóm kỳ vọng

~~~sql
SELECT
    m.business_date,
    m.channel,
    m.expected_events,
    COALESCE(p.raw_rows, 0) AS raw_rows,
    COALESCE(p.distinct_event_ids, 0) AS distinct_event_ids,
    COALESCE(p.duplicate_excess_rows, 0) AS duplicate_excess_rows,
    COALESCE(p.missing_event_id_rows, 0) AS missing_event_id_rows,
    COALESCE(p.raw_rows, 0) - m.expected_events AS raw_delta,
    COALESCE(p.distinct_event_ids, 0) - m.expected_events
        AS distinct_delta,
    ROUND(
        100.0 * COALESCE(p.raw_rows, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS raw_to_expected_pct,
    ROUND(
        100.0 * COALESCE(p.distinct_event_ids, 0)
              / NULLIF(m.expected_events, 0), 2
    ) AS distinct_to_expected_pct,
    CASE
        WHEN m.finalized_at IS NULL
          OR m.finalized_at > TIMESTAMPTZ '2026-12-10 10:00:00+00'
            THEN 'HOLD_NOT_FINALIZED'
        WHEN m.expected_events = 0
          AND COALESCE(p.raw_rows, 0) = 0 THEN 'MATCH_EMPTY'
        WHEN m.expected_events = 0 THEN 'UNEXPECTED_ROWS'
        WHEN COALESCE(p.raw_rows, 0) = 0 THEN 'MISSING_GROUP'
        WHEN COALESCE(p.missing_event_id_rows, 0) > 0
            THEN 'MISSING_EVENT_ID'
        WHEN COALESCE(p.distinct_event_ids, 0) <> m.expected_events
            THEN 'DISTINCT_COUNT_MISMATCH'
        WHEN COALESCE(p.duplicate_excess_rows, 0) > 0
            THEN 'DUPLICATES'
        WHEN COALESCE(p.raw_rows, 0) <> m.expected_events
            THEN 'RAW_COUNT_MISMATCH'
        ELSE 'COUNT_MATCH'
    END AS count_check_status
FROM source_manifest m
LEFT JOIN observed_profiles p
  ON p.business_date = m.business_date
 AND p.channel = m.channel
ORDER BY m.business_date, m.channel;
~~~

Kết quả đối chiếu (chỉ số làm tròn hai chữ số):

| Ngày UTC | Nhóm | Kỳ vọng \(E\) | Raw \(R\) | ID duy nhất \(U\) | Dòng trùng dư | Trạng thái |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 08/12 | WEB | 3 | 3 | 3 | 0 | COUNT_MATCH |
| 08/12 | APP | 2 | 2 | 2 | 0 | COUNT_MATCH |
| 08/12 | STORE | 1 | 1 | 1 | 0 | COUNT_MATCH |
| 09/12 | WEB | 4 | **4** | **3** | 1 | DISTINCT_COUNT_MISMATCH |
| 09/12 | APP | 3 | **2** | **2** | 0 | DISTINCT_COUNT_MISMATCH |
| 09/12 | STORE | 2 | **0** | **0** | 0 | MISSING_GROUP |
| **Tổng** | | **15** | **12** | **11** | **1** | Không đạt |

Tổng `raw_to_expected_pct` là **12/15 = 80%**; tổng `distinct_to_expected_pct` là **11/15 ≈ 73,33%**. Tuy nhiên, tỷ lệ thứ hai vẫn chỉ là **so số lượng mã khác nhau**. Để chứng minh đúng danh sách sự kiện, cần thực hiện phần tiếp theo.

**Quan sát quan trọng:** Riêng WEB ngày 09/12, `raw_rows = expected_events = 4`. Một phép so `COUNT(*)` đơn thuần sẽ **báo đạt sai**. Kiểm tra mã duy nhất phát hiện một lần nạp trùng và dấu hiệu còn thiếu một sự kiện.

## 5. Đối chiếu theo ID: biết chính xác sự kiện nào thiếu

Nếu nguồn cung cấp danh sách `event_id` đầy đủ tại cùng snapshot, ta có thể phân biệt:

- ID nguồn **chưa nhận**;
- ID đích **không thuộc danh sách nguồn** hoặc thuộc sai phân vùng/nhóm;
- ID đích **đã nhận nhiều lần**.

### 5.1. Tạo danh sách khóa nguồn

~~~sql
CREATE TEMP TABLE source_expected_keys (
    event_id      text PRIMARY KEY,
    business_date date NOT NULL,
    channel       text NOT NULL,
    FOREIGN KEY (business_date, channel)
        REFERENCES source_manifest (business_date, channel)
);

INSERT INTO source_expected_keys (event_id, business_date, channel)
VALUES
    ('E001', '2026-12-08', 'WEB'),
    ('E002', '2026-12-08', 'WEB'),
    ('E003', '2026-12-08', 'WEB'),
    ('E004', '2026-12-08', 'APP'),
    ('E005', '2026-12-08', 'APP'),
    ('E006', '2026-12-08', 'STORE'),
    ('E007', '2026-12-09', 'WEB'),
    ('E008', '2026-12-09', 'WEB'),
    ('E009', '2026-12-09', 'WEB'),
    ('E012', '2026-12-09', 'WEB'),
    ('E010', '2026-12-09', 'APP'),
    ('E011', '2026-12-09', 'APP'),
    ('E013', '2026-12-09', 'APP'),
    ('E014', '2026-12-09', 'STORE'),
    ('E015', '2026-12-09', 'STORE');
~~~

Vì manifest nói số lượng nguồn, trước khi dựa vào danh sách khóa để kết luận, kiểm tra hai nguồn bằng chứng có khớp nhau hay không:

~~~sql
SELECT
    m.business_date,
    m.channel,
    m.expected_events,
    COUNT(k.event_id) AS source_keys_listed
FROM source_manifest m
LEFT JOIN source_expected_keys k
  ON k.business_date = m.business_date
 AND k.channel = m.channel
GROUP BY m.business_date, m.channel, m.expected_events
HAVING COUNT(k.event_id) <> m.expected_events;
~~~

Với dữ liệu mẫu, truy vấn **không trả dòng nào**: số khóa khai báo trùng với manifest ở mọi nhóm. Nếu có chênh lệch, cần coi bằng chứng nguồn chưa nhất quán và **HOLD/BLOCK theo chính sách**, thay vì tự chọn con số thuận tiện hơn.

### 5.2. Tìm ID còn thiếu bằng anti-join

~~~sql
WITH received_keys AS (
    SELECT DISTINCT
        business_date,
        channel,
        NULLIF(BTRIM(event_id), '') AS event_id
    FROM raw_events
    WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
)
SELECT
    e.business_date,
    e.channel,
    e.event_id AS missing_event_id
FROM source_expected_keys e
LEFT JOIN received_keys r
  ON r.business_date = e.business_date
 AND r.channel = e.channel
 AND r.event_id = e.event_id
WHERE r.event_id IS NULL
ORDER BY e.business_date, e.channel, e.event_id;
~~~

Kết quả thiếu **4 sự kiện**:

| Ngày | Kênh | ID nguồn chưa nhận |
| --- | --- | --- |
| 09/12 | WEB | `E012` |
| 09/12 | APP | `E013` |
| 09/12 | STORE | `E014`, `E015` |

Như vậy có **15 − 4 = 11 ID nguồn thực sự được nhận**; tỷ lệ bao phủ khóa là **11/15 ≈ 73,33%**. Trong mẫu này, độ phủ khóa trùng với tỷ lệ ID duy nhất trên kỳ vọng **vì không có ID đích ngoài nguồn**; trong dữ liệu thực, hai tỷ lệ có thể khác nhau rất lớn.

### 5.3. Tìm ID thừa hoặc sai phạm vi

~~~sql
WITH received_keys AS (
    SELECT DISTINCT
        business_date,
        channel,
        NULLIF(BTRIM(event_id), '') AS event_id
    FROM raw_events
    WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
)
SELECT
    r.business_date,
    r.channel,
    r.event_id AS unexpected_event_id
FROM received_keys r
LEFT JOIN source_expected_keys e
  ON e.business_date = r.business_date
 AND e.channel = r.channel
 AND e.event_id = r.event_id
WHERE e.event_id IS NULL;
~~~

Kết quả mẫu là **0 dòng**. Phép kiểm tra này vẫn cần trong sản xuất: một ID đến nhầm kênh/ngày hoặc không thuộc snapshot nguồn có thể làm số lượng trông khớp trong khi một ID hợp lệ đang bị thiếu.

### 5.4. Tìm các lần nạp trùng

~~~sql
SELECT
    business_date,
    channel,
    event_id,
    COUNT(*) AS received_copies,
    COUNT(*) - 1 AS duplicate_excess_rows
FROM raw_events
WHERE NULLIF(BTRIM(event_id), '') IS NOT NULL
GROUP BY business_date, channel, event_id
HAVING COUNT(*) > 1
ORDER BY business_date, channel, event_id;
~~~

Kết quả: `E008` được nhận **2 lần**, tạo **1 dòng trùng dư**. Vì bài giả định `event_id` duy nhất trên toàn nguồn, cần kiểm tra thêm các ID lặp **qua nhiều nhóm/phân vùng** nếu không thể bảo đảm việc nhóm đã đúng. Quy tắc trùng theo `(business_date, channel, event_id)` ở trên chỉ phát hiện trùng **trong cùng nhóm**.

Quan hệ số học của bộ mẫu là:

\[
\underbrace{15}_{\text{nguồn}}
-
\underbrace{4}_{\text{ID nguồn bị thiếu}}
+
\underbrace{1}_{\text{dòng nạp trùng}}
=
\underbrace{12}_{\text{dòng raw thực nhận}}.
\]

Đẳng thức này đúng trong ví dụ vì không có ID ngoài nguồn, không có ID rỗng và mỗi sự kiện nguồn có một ID duy nhất. Không dùng nó như một đẳng thức bắt buộc cho mọi hệ thống.

## 6. Thiết kế đối chiếu xuyên suốt pipeline

Một pipeline thường đi qua các tầng:

~~~mermaid
flowchart LR
    S["Source + manifest E"] --> I["Ingest: raw R"]
    I --> D["Khử retry theo event_id U"]
    D --> V["Validation: accepted + quarantined"]
    V --> C["Curated: tập theo grain đích"]
    S -.-> K["Danh sách event_id kỳ vọng"]
    K -.-> A{"Đối chiếu tập khóa"}
    D -.-> A
    A --> G{"Quality gate"}
    G -->|PASS| P["Công bố"]
    G -->|BLOCK / HOLD| Q["Điều tra + replay"]
~~~

Không phải phép biến đổi nào cũng bảo toàn số dòng. Do đó cần định nghĩa **bất biến** phù hợp cho từng stage.

### 6.1. Ví dụ bất biến có thể kiểm tra

Giả sử raw nhận \(R=12\) dòng, gồm 11 sự kiện duy nhất hợp lệ và 1 dòng retry:

\[
R = U + D = 11 + 1 = 12.
\]

Nếu sau khi khử trùng, validation phân loại **mỗi event ID duy nhất** vào đúng một trong hai tập không giao nhau:

\[
U = \text{accepted\_unique} + \text{quarantined\_unique}.
\]

Ví dụ validation chấp nhận 9 ID và cách ly 2 ID thì \(11 = 9 + 2\). Nhưng đây chỉ là **đẳng thức về số lượng**; vẫn phải kiểm tra tập ID để phát hiện một ID vừa có ở accepted vừa có ở quarantine, trong khi ID khác bị rơi.

Có thể đối chiếu set bằng cách kiểm tra:

- Mỗi ID đầu vào sau dedupe xuất hiện **đúng một lần** trong hợp của accepted/quarantine.
- Không có ID đầu ra **không tồn tại** ở tập đầu vào.
- Không có ID xuất hiện ở **cả hai** nhánh, trừ khi contract giải thích rõ.
- Trạng thái của một event có thể được nối với kết quả phân loại và `rule_code` để replay.
- Curated có thể gộp nhiều event thành một entity: cần đối chiếu lineage/phiên bản, **không lấy số dòng curated = số event raw**.

### 6.2. Partition và nhóm nghiệp vụ

Nên đối chiếu tại ít nhất hai chiều:

- **Ngày nghiệp vụ / giờ:** phát hiện phân vùng không đến hoặc đến muộn.
- **Nguồn / kênh / loại giao dịch:** phát hiện lỗi chỉ tập trung vào một hệ thống hoặc nhóm.

Tổng 12/15 dòng raw của ví dụ là 80%, nhưng chi tiết cho biết **STORE ngày 09/12 mất toàn bộ**, APP mất một sự kiện và WEB có trùng che mất một sự kiện khác. Dashboard tổng toàn bảng không thể mô tả đầy đủ tác động này.

Khi nguồn cho phép một nhóm có **0 sự kiện hợp lệ**, manifest phải xác nhận 0 và kỳ đã được chốt. Nếu không có dòng của nhóm đó và cũng không có manifest, **không thể suy ra** nhóm “không phát sinh dữ liệu”.

### 6.3. Đối chiếu số lượng chưa đủ cho các chiều chất lượng còn lại

- **Validity:** event ID đúng nhưng `amount_vnd <= 0` vẫn có thể lỗi.
- **Accuracy:** một sự kiện có mặt đúng ID nhưng số tiền khác sổ thanh toán.
- **Consistency:** cùng ID nhưng mã khách hàng giữa các bảng không khớp.
- **Uniqueness:** retry trùng tạo số raw cao hơn số sự kiện duy nhất.
- **Timeliness:** event cuối cùng đến sau deadline dù cuối cùng đã đủ số lượng.

Do đó gate completeness nên kết hợp với các gate về giá trị, quan hệ, đối soát và thời gian; không đưa ra kết luận “dữ liệu chất lượng cao” chỉ vì nhận đủ sự kiện.

## 7. Xây dựng quality gate với Java 17+

SQL cung cấp bằng chứng đếm và so tập khóa; Java dùng kết quả đó để đưa ra quyết định có giải thích được. Ví dụ dưới đây chỉ dùng thư viện chuẩn, giả định các metric đều thuộc **cùng snapshot và nhóm** và danh sách khóa nguồn đã được xác minh đầy đủ.

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class CompletenessGate {
    enum State { PASS, WARN, BLOCK, HOLD }

    record Evidence(
        LocalDate day,
        String channel,
        Long expected,
        Long rawRows,
        Long distinctEventIds,
        Long matchedExpectedIds,
        Long unexpectedIds,
        Long lateEvents,
        boolean manifestFinalized,
        boolean keyListVerified
    ) {}

    record Result(State state, List<String> findings) {}

    static Result evaluate(Evidence e) {
        List<String> findings = new ArrayList<>();

        if (!e.manifestFinalized() || !e.keyListVerified()
                || e.expected() == null || e.rawRows() == null
                || e.distinctEventIds() == null
                || e.matchedExpectedIds() == null
                || e.unexpectedIds() == null || e.lateEvents() == null) {
            return new Result(State.HOLD,
                List.of("EVIDENCE_NOT_READY"));
        }

        long expected = e.expected();
        long raw = e.rawRows();
        long distinct = e.distinctEventIds();
        long matched = e.matchedExpectedIds();
        long unexpected = e.unexpectedIds();
        long late = e.lateEvents();

        if (expected < 0 || raw < 0 || distinct < 0
                || matched < 0 || unexpected < 0 || late < 0
                || distinct > raw || matched > distinct
                || matched > expected || unexpected > distinct
                || late > raw) {
            return new Result(State.HOLD,
                List.of("INVALID_EVIDENCE"));
        }

        if (raw != expected) {
            findings.add("RAW_COUNT_MISMATCH");
        }
        if (distinct != expected) {
            findings.add("DISTINCT_COUNT_MISMATCH");
        }
        if (matched != expected) {
            findings.add("MISSING_EXPECTED_KEYS");
        }
        if (raw > distinct) {
            findings.add("DUPLICATE_EVENT_ROWS");
        }
        if (unexpected > 0) {
            findings.add("UNEXPECTED_EVENT_KEYS");
        }

        boolean hasBlockingFindings = !findings.isEmpty();
        if (late > 0) findings.add("LATE_ARRIVAL");

        State state = hasBlockingFindings ? State.BLOCK
                    : late > 0 ? State.WARN
                    : State.PASS;

        return new Result(state, List.copyOf(findings));
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-12-09");

        Evidence web = new Evidence(
            day, "WEB", 4L, 4L, 3L, 3L, 0L, 0L, true, true
        );
        Evidence app = new Evidence(
            day, "APP", 3L, 2L, 2L, 2L, 0L, 0L, true, true
        );
        Evidence store = new Evidence(
            day, "STORE", 2L, 0L, 0L, 0L, 0L, 0L, true, true
        );
        Evidence pending = new Evidence(
            day, "WEB", 4L, 4L, 3L, 3L, 0L, 0L, false, true
        );

        System.out.println("WEB: " + evaluate(web));
        System.out.println("APP: " + evaluate(app));
        System.out.println("STORE: " + evaluate(store));
        System.out.println("PENDING: " + evaluate(pending));
    }
}
~~~

Kết quả mong đợi: WEB, APP và STORE ngày 09/12 đều **BLOCK** vì còn thiếu khóa/nhóm; WEB đồng thời có **dòng trùng**. Khi `manifestFinalized = false`, ví dụ trả **HOLD** ngay cả khi có số liệu sơ bộ.

Quy tắc `late > 0` tạo **WARN** nếu tất cả bằng chứng đầy đủ đã đạt, thể hiện chính sách minh họa chấp nhận dữ liệu đến muộn. Với báo cáo thời gian thực có SLA bắt buộc, cần đổi luật lateness thành **BLOCK**. Trong sản xuất, phải có deadline để trạng thái HOLD chuyển thành sự cố BLOCK khi bằng chứng nguồn quá hạn, thay vì chờ vô hạn.

**Giới hạn:** phương pháp so số lượng cần bổ sung checks cho `rule_version`, `source_snapshot_id`, `as_of`, tính nhất quán của bằng chứng và quan hệ `matched + unexpected = distinct` khi mọi khóa đã được phân loại. Java ở đây minh họa cách ra quyết định, không thay thế các phép kiểm tra set và manifest bằng SQL.

## 8. Các trạng thái đối chiếu và cách xử lý

| Tình huống | Cách phân loại | Hành động |
| --- | --- | --- |
| Manifest chưa chốt / chưa tới watermark | **HOLD** | Chờ mốc chốt; cảnh báo nguồn nếu quá hạn. |
| Kỳ vọng 0 và đã chốt, thực nhận 0 | **MATCH_EMPTY** | Có thể PASS completeness nếu chứng cứ nguồn hợp lệ. |
| Kỳ vọng lớn hơn 0, thực nhận 0 | **MISSING_GROUP / BLOCK** | Kiểm tra nguồn, subscription, phân vùng, kết nối và replay. |
| Raw count khớp, distinct ID ít hơn kỳ vọng | **DUPLICATE + POSSIBLE_MISSING / BLOCK** | So tập khóa và retry; không tuyên bố đủ dữ liệu. |
| Raw/unique count bằng kỳ vọng nhưng danh sách ID khác | **KEY_SET_MISMATCH / BLOCK** | Tìm missing/extra bằng anti-join, kiểm tra sai scope. |
| Thực nhận nhiều hơn kỳ vọng | **OVER_RECEIVED / INVESTIGATE** | Kiểm tra retry, dữ liệu hồi tố, bản ghi ngoài snapshot. |
| Đủ tập khóa nhưng đến muộn | **WARN hoặc BLOCK theo SLA** | Tính lại partition/cửa sổ, ghi sự cố độ trễ. |
| Khối lượng giảm nhưng không có manifest | **ANOMALY / HOLD hoặc WARN** | So baseline, xác minh bằng chứng nguồn trước khi kết luận thiếu. |

Trong một báo cáo gate, lưu **tất cả findings**; đừng chỉ lưu trạng thái tổng. Nếu vừa thiếu sự kiện vừa đến muộn, mức quyết định có thể là BLOCK nhưng sự cố lateness vẫn phải được ghi.

### 8.1. Một quy trình khắc phục đúng

1. **Khoanh vùng:** xác định `source_system`, snapshot, ngày, kênh, run và stage có chênh lệch đầu tiên.
2. **Lưu bằng chứng:** raw bất biến, manifest đã chốt, danh sách khóa, metric trước sửa và `run_id`.
3. **Tìm ID thiếu/thừa/trùng:** dùng anti-join hai chiều, thống kê retry và trạng thái event trong hàng đợi.
4. **Điều tra nguyên nhân:** subscription bị ngắt, sai partition, sai mapping ngày/múi giờ, mất sự kiện khi transform, retry tạo trùng hoặc manifest không đồng nhất.
5. **Sửa đúng nơi:** sửa source/mapping/offset theo chính sách; tránh tự tạo bản ghi giả để làm đủ `COUNT(*)`.
6. **Replay idempotent:** nhận lại những `event_id` còn thiếu; không biến retry thành bản ghi nghiệp vụ mới. Giữ lineage với source snapshot và phiên bản xử lý.
7. **Đối chiếu lại:** số lượng, tập khóa, tính duy nhất, các trường bắt buộc, tổng tiền và dữ liệu downstream; cập nhật báo cáo theo snapshot mới.
8. **Công bố lại có kiểm soát:** quality gate quyết định PASS/WARN/BLOCK; nếu có partial publish, công bố metadata về phạm vi thiếu và người chấp thuận ngoại lệ.

Không nên “sửa” mất sự kiện bằng cách sao chép một dòng khác hoặc điền dữ liệu từ giá trị trung bình. Việc đó che khuất lỗi completeness và có thể tạo thêm lỗi **accuracy, consistency**.

## 9. Giám sát sự đầy đủ trong pipeline

Một dashboard và hệ thống cảnh báo nên ghi số đo theo **từng nguồn, partition, channel, batch, version và thời điểm kiểm tra**:

| Metric | Grain | Cách dùng |
| --- | --- | --- |
| `expected_events` | Nguồn × kỳ × nhóm | Mẫu số có thẩm quyền cho đối chiếu. |
| `received_raw_rows` | Nguồn × kỳ × nhóm × stage | Theo dõi dòng vật lý, phát hiện hụt/dư. |
| `distinct_event_ids` | Nguồn × kỳ × nhóm | Nhận biết retry và thiếu ID. |
| `missing_expected_keys` | Snapshot nguồn × kỳ × nhóm | Khoanh vùng bản ghi chưa được nhận. |
| `unexpected_event_keys` | Snapshot × kỳ × nhóm | Phát hiện thừa hoặc sai phân vùng. |
| `duplicate_excess_rows` | Nguồn × kỳ × nhóm | Theo dõi các lần nạp lặp. |
| `key_coverage_pct` | Nguồn × kỳ × nhóm | Đo độ phủ khóa khi đã có danh sách kỳ vọng đầy đủ. |
| `manifest_lag_minutes` | Nguồn × kỳ | Nhận biết chậm chốt/cung cấp manifest. |
| `late_event_pct` | Nguồn × kỳ × nhóm | Theo dõi tình trạng đến muộn, không đánh đồng với thiếu. |
| `gate_status` | Run × kỳ × policy version | Giải thích quyết định công bố. |

Để theo dõi tổng thể, có thể tính:

\[
\text{Coverage tổng} =
100\times\frac{\sum_{\text{nhóm chốt}}M}
{\sum_{\text{nhóm chốt}}E}.
\]

Chỉ gộp **nhóm không chồng lấn và đã chốt**, cùng grain/snapshot. Không lấy trung bình các tỷ lệ phần trăm nhóm: nhóm 2 sự kiện không nên có trọng số bằng nhóm 20.000 sự kiện. Đặt nhãn riêng cho các nhóm **chưa chốt** và **thiếu manifest**.

Chỉ đưa các nhãn có cardinality hữu hạn như nguồn, kênh, ngày, loại metric và `rule_code` vào time-series metric; không đưa `event_id`, mã khách hàng hoặc payload nhạy cảm vào nhãn. Danh sách khóa thiếu để trong kho bằng chứng có phân quyền.

### 9.1. Cảnh báo gắn với hành động

Một cảnh báo hữu ích cần cho biết:

- Nguồn và partition đã đến hạn hay chưa;
- Nhóm nào thiếu/thừa, số kỳ vọng, số nhận, tỷ lệ và sai lệch;
- Có bản ghi trùng, ID rỗng hoặc ngoài nguồn không;
- Stage đầu tiên ghi nhận chênh lệch và link đến run/manifest;
- Người chịu trách nhiệm, mức độ nghiêm trọng và hành động gợi ý.

Ví dụ, “STORE 09/12: expected 2, received 0, manifest finalized → BLOCK” hành động được ngay; cảnh báo “completeness = 0%” không có ngữ cảnh nguồn và nhóm sẽ khó điều tra.

## 10. Bài tập thực hành

Sử dụng các bảng `source_manifest`, `raw_events`, `source_expected_keys` và view `observed_profiles` trong bài:

1. **Đo số lượng:** tính \(E\), \(R\), \(U\) theo từng ngày/kênh và toàn kỳ. Giải thích tại sao `raw_to_expected_pct` và `distinct_to_expected_pct` khác nhau.
2. **Phát hiện nhóm mất hoàn toàn:** dùng `LEFT JOIN` từ manifest để tìm ngày/kênh không có dòng raw. Điều gì xảy ra nếu dùng `INNER JOIN`?
3. **Tìm bản ghi bị thiếu:** chạy anti-join khóa nguồn → raw; liệt kê bốn ID chưa nhận.
4. **Tìm trùng và sai cân bằng:** chạy truy vấn tìm `event_id` trùng. Chứng minh vì sao WEB 09/12 đạt 4 dòng raw nhưng vẫn thiếu một sự kiện.
5. **Bổ sung một ID ngoài nguồn:** thêm một dòng raw có `event_id='EXTRA01'` vào APP ngày 09/12. So lại số lượng và tập khóa; chỉ số nào có thể bị đánh lừa nếu không kiểm tra extra?
6. **Ngày có 0 sự kiện hợp lệ:** thêm một nhóm vào manifest có `expected_events=0`, đã chốt. Phân biệt `MATCH_EMPTY` với trường hợp thiếu manifest.
7. **Dữ liệu chưa chốt:** đổi `finalized_at` của một nhóm thành `NULL`; nêu quyết định HOLD và quy tắc xử lý quá hạn.
8. **Đổi grain:** nguồn gửi sự kiện CDC nhưng đích lưu một dòng/đơn; đề xuất số lượng và khóa phù hợp để đối chiếu, không so số sự kiện với số đơn hiện hành.
9. **Replay:** giả định bổ sung đủ `E012`, `E013`, `E014`, `E015` vào raw nhưng vẫn giữ dòng `E008` bị lặp. So `raw_rows`, `distinct_event_ids` và `key_coverage_pct`; gate completeness có được PASS không trước khi xử lý duplicate?
10. **Thiết kế cảnh báo:** viết một sự kiện cảnh báo cho STORE ngày 09/12 có đủ nguồn, manifest, snapshot, thời điểm chốt, số lượng, người xử lý và cách replay.

### Đáp án kiểm tra nhanh

- Ngày 08/12: kỳ vọng **6**, raw **6**, ID duy nhất **6**.
- Ngày 09/12: kỳ vọng **9**, raw **6**, ID duy nhất **5**; WEB có 4 dòng/3 ID, APP có 2 dòng/2 ID, STORE có 0 dòng.
- Toàn kỳ: kỳ vọng **15**, raw **12** (**80%**), ID duy nhất/ID nguồn thực có mặt **11** (**73,33%**); có **4 ID thiếu** (`E012`, `E013`, `E014`, `E015`) và **1 dòng retry dư** (`E008`).
- Nếu replay đủ bốn ID nhưng chưa khử retry, raw là **16**, ID duy nhất là **15**, key coverage **100%**. Chính sách bắt buộc không trùng vẫn **BLOCK** cho đến khi xử lý bản sao.
- Nếu không có danh sách khóa nguồn, chênh lệch số lượng là dấu hiệu **cần điều tra**, chưa tự chứng minh được danh tính các sự kiện bị mất.
- Khi các nhóm đã chốt, gate trong Java trả **BLOCK** cho WEB, APP và STORE ngày 09/12; trường hợp manifest chưa chốt là **HOLD**.

## Ghi nhớ

**Đối chiếu số lượng mong đợi với thực nhận** là phép kiểm tra completeness ở cấp tập dữ liệu và pipeline. Luôn xác định **nguồn kỳ vọng, grain, phân vùng, nhóm, snapshot, thời điểm chốt và mẫu số** trước khi tính chỉ số. Kết hợp **số dòng vật lý**, **mã sự kiện duy nhất** và **tập khóa nguồn** để không bị retry hoặc bản ghi ngoài nguồn đánh lừa; dùng ma trận kỳ vọng để phát hiện nhóm rỗng. Một phép kiểm tra tốt phải kết thúc bằng hành động: **PASS/WARN/BLOCK/HOLD → điều tra → khôi phục idempotent → đối soát lại → giám sát**.
