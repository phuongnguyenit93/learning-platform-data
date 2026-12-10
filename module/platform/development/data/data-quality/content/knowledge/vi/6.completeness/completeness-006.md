# Phát hiện phân vùng thiếu và khoảng trống trong chuỗi thời gian

Trong **DATA_QUALITY**, một bảng có thể có đủ trường, mọi giá trị đều hợp lệ, không có khóa trùng, nhưng vẫn **thiếu nguyên một ngày dữ liệu**. Nếu chỉ tính tỷ lệ NULL trên các dòng đã nhận, hệ thống có thể báo “100% đầy đủ” dù không nhận được dữ liệu của một số phân vùng. Tình huống tương tự xảy ra với chuỗi thời gian: các bản ghi đến đều hợp lệ, nhưng **một số khung giờ đáng lẽ phải có dữ liệu lại không xuất hiện**.

Bài học thuộc chương **Tính đầy đủ** này hướng dẫn xác định **những phân vùng hoặc mốc thời gian được kỳ vọng**, so sánh với dữ liệu quan sát, phân biệt thiếu thật với dữ liệu chưa đến hạn hoặc kỳ hợp lệ không phát sinh bản ghi, rồi đo lường và giám sát bằng **SQL/Java**. Những kỹ thuật này bổ sung cho data profiling, kiểm tra quy tắc, phát hiện bất thường và xử lý bản ghi lỗi trong pipeline.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **thiếu giá trị trong bản ghi**, **thiếu bản ghi**, **thiếu phân vùng** và **khoảng trống trong chuỗi thời gian**.
2. Xây dựng tập **expected** từ lịch, manifest, khóa nguồn hoặc cam kết SLA thay vì chỉ nhìn tập đã nhận.
3. Phân loại phân vùng thành **chưa đến hạn**, **thiếu bằng chứng bàn giao**, **đã nhận nhưng không đủ số dòng**, hoặc **đã đối soát đầy đủ**.
4. Dùng PostgreSQL tìm phân vùng thiếu bằng phép nối expected/observed, tìm các đoạn thời gian thiếu liên tiếp bằng `generate_series` và hàm cửa sổ.
5. Viết Java 17 để kiểm tra tính đầy đủ theo ngày và tạo thông tin có thể dùng cho giám sát.
6. Đặt mẫu số, độ trễ cho phép và thời điểm chốt nhất quán; tránh báo động sai do kỳ không hoạt động, dữ liệu đến muộn, lệch múi giờ hoặc tải lại dữ liệu.

## 2. Tính đầy đủ có nhiều cấp độ

| Cấp độ | Câu hỏi | Ví dụ | Bằng chứng cần có |
|---|---|---|---|
| **Trường (field completeness)** | Một giá trị bắt buộc có được cung cấp? | Đơn PAID thiếu customer_id | Danh sách trường và điều kiện bắt buộc |
| **Bản ghi (record completeness)** | Những đối tượng/sự kiện phải có đã xuất hiện đủ? | Thiếu 3 trong 100 giao dịch nguồn đã xác nhận | Danh sách ID hoặc bộ đếm từ nguồn độc lập |
| **Phân vùng (partition completeness)** | Các ngày/giờ/khu vực phải bàn giao có được nhận và hoàn tất? | Kho dữ liệu chưa có phân vùng ngày 03/12 | Lịch và receipt/manifest/bằng chứng vật lý |
| **Chuỗi thời gian (temporal completeness)** | Các mốc hoặc khoảng thời gian phải có dữ liệu có được phủ đủ? | Không có heartbeat trong hai khung giờ liên tiếp | Tần suất kỳ vọng, lịch hoạt động, watermark |

Các cấp độ không thay thế nhau. Một phân vùng **tồn tại** chưa chứng minh có đủ mọi dòng. Ngược lại, một ngày có **0 sự kiện thật** không nhất thiết là thiếu phân vùng; nếu hợp đồng yêu cầu gửi **receipt kể cả khi số dòng bằng 0**, thiếu receipt vẫn là lỗi bàn giao.

**Điểm cốt lõi:** muốn phát hiện cái **không xuất hiện**, phải có một cách xác định **cái đáng lẽ phải xuất hiện**.

## 3. Phân vùng vật lý và phân vùng logic không giống nhau

Một hệ thống có thể phân vùng theo:

- **Ngày sự kiện:** `event_date` hoặc `event_at`, phục vụ báo cáo nghiệp vụ.
- **Ngày nạp:** `ingestion_date`, phục vụ quản trị batch và truy vết pipeline.
- **Giờ hoặc khu vực:** `hour`, `region`, `tenant_id`; có thể là khóa phân vùng kết hợp.
- **Định dạng lưu trữ:** thư mục object storage, partition trong Hive/Delta/Iceberg hoặc declarative partition của PostgreSQL.

Ví dụ, đường dẫn `orders/business_date=2026-12-03/` **không tồn tại** trong kho object storage, nhưng các dòng sự kiện ngày 03/12 có thể đang nằm trong vùng staging hoặc bị nạp nhầm sang ngày khác. Đây là **thiếu bằng chứng phân vùng vật lý**, chưa chắc toàn bộ sự kiện đã mất. Ngược lại, thư mục đã tồn tại nhưng chứa **0 dòng** cũng chưa khẳng định dữ liệu ngày đó đầy đủ.

Để giải thích đúng, nên kiểm tra ba bằng chứng riêng:

1. **Metadata / sự tồn tại:** phân vùng đã được tạo hoặc đăng ký chưa?
2. **Sự hoàn tất:** producer hoặc pipeline đã phát tín hiệu đóng kỳ, success marker hoặc manifest chưa?
3. **Nội dung:** số dòng, danh sách ID, checksum hoặc số tổng kiểm soát có khớp nguồn được tin cậy không?

Không lấy việc có thư mục hoặc có ít nhất một bản ghi làm định nghĩa duy nhất của “đã đủ dữ liệu”.

## 4. Xây tập phân vùng được kỳ vọng

Giả sử đơn hàng được bàn giao mỗi **ngày nghiệp vụ**. Trước khi so sánh, phải định nghĩa:

| Thành phần | Ví dụ | Lý do |
|---|---|---|
| **Dataset** | orders | Tập dữ liệu cần giám sát |
| **Partition key** | business_date | Tránh dùng nhầm ngày nạp |
| **Timezone** | Asia/Ho_Chi_Minh | Quy đổi ngày nghiệp vụ |
| **Window** | [01/12/2026, 08/12/2026) | Bao gồm 7 ngày 01–07/12 |
| **Expected schedule** | Mỗi ngày, kể cả ngày nghỉ | Mỗi ngày cần có receipt |
| **Due time** | 08:00 ngày kế tiếp (+07) | Chỉ kết luận thiếu sau hạn |
| **As-of / evaluated_at** | 09:00 ngày 08/12/2026 (+07) | Ảnh chụp dùng để chấm |
| **Reference source** | Manifest do hệ thống nguồn công bố | Nơi lấy số dòng cần có |
| **Late-data policy** | Khi nhận sau chốt, tạo phiên bản mới hoặc đánh dấu đến muộn | Tránh âm thầm thay đổi báo cáo |

Tập expected có thể đến từ lịch và một **delivery manifest** chứa `partition_date`, `expected_rows`, phiên bản nguồn và mã lô. Nếu nguồn không thể cam kết số dòng, vẫn có thể đo **có/không có receipt**, nhưng chưa kết luận đủ nội dung.

### 4.1. Không phải mọi ngày đều bắt buộc có dữ liệu

Nếu nguồn chỉ hoạt động **thứ Hai đến thứ Sáu**, thứ Bảy và Chủ nhật không nằm trong tập expected, trừ khi hợp đồng yêu cầu heartbeat hoặc receipt rỗng. Nếu cửa hàng chỉ hoạt động khi có đơn, khoảng thời gian không có giao dịch có thể hoàn toàn hợp lệ.

Cần nguồn chứng cứ cho kỳ phải hoạt động, ví dụ:

- Lịch sản xuất / ngày giao dịch / ca làm việc.
- Danh sách phân vùng dự kiến từ orchestration.
- Manifest của producer.
- Tổng sự kiện đã tạo từ log nguồn hoặc hệ thống giao dịch độc lập.
- Tín hiệu heartbeat bắt buộc theo tần suất đã thỏa thuận.

Nếu không có một tập expected đáng tin cậy, kết quả thường chỉ là **ứng viên thiếu**, không nên tuyên bố mất dữ liệu chắc chắn.

## 5. Phân loại trạng thái thay vì gán thiếu ngay lập tức

Giả sử mỗi phân vùng ngày có hạn giao vào **08:00 ngày kế tiếp**, nhận dữ liệu đến muộn đến mốc được quy định và cần một receipt đã chốt. Có thể dùng các trạng thái:

| Trạng thái | Điều kiện minh họa | Ý nghĩa vận hành |
|---|---|---|
| **NOT_DUE** | Chưa đến hạn chốt của ngày đó | Chưa được kết luận thiếu; chỉ theo dõi tiến độ |
| **MISSING_RECEIPT** | Đã đến hạn nhưng không có receipt hoàn tất nhìn thấy tại `evaluated_at` | Chưa có bằng chứng bàn giao; kiểm tra producer, scheduler, storage |
| **COUNT_MISMATCH** | Có receipt nhưng số dòng nạp khác số dòng manifest | Có thể thiếu, dư hoặc trùng; cần đối soát danh sách ID |
| **COMPLETE** | Có receipt hoàn tất, số dòng khớp và các kiểm tra kiểm soát bắt buộc đạt | Đủ theo **mức bằng chứng đã định** |
| **UNKNOWN** | Không thể xác định lịch, nguồn đối chiếu hoặc trạng thái chốt | Chưa đủ điều kiện kết luận |

**COUNT_MISMATCH** không nhất thiết là “thiếu”; nhiều hơn dự kiến có thể là duplicate hoặc dữ liệu ngoài phạm vi. Ngay cả **COUNT_MATCH**, hai tập có cùng số dòng vẫn có thể khác ID, nên mức “COMPLETE” cần gắn với phương pháp đối soát đã nêu. Với dữ liệu tài chính, có thể yêu cầu cả **khớp ID giao dịch** hoặc **checksum/số tổng kiểm soát**, thay vì chỉ khớp số lượng.

### 5.1. Quy tắc xử lý thời gian

Hạn chốt và thời điểm quan sát là hai mốc khác nhau. Ví dụ:

- Ngày sự kiện 07/12 kết thúc lúc **08/12 00:00 +07**.
- Hạn receipt là **08/12 08:00 +07**.
- Job đánh giá chạy lúc **08/12 09:00 +07**.

Nếu đánh giá lúc 07:30, chưa có receipt **chưa được gọi là thiếu sau hạn**. Nếu một receipt được phát lúc 08:20, nó **đã đến**, nhưng vi phạm SLA kịp thời 20 phút. Một phân vùng có thể **đầy đủ về nội dung** đồng thời **không kịp thời**. Hai chiều DATA_QUALITY cần được chấm riêng.

## 6. Tình huống thực tế: bảy phân vùng đơn hàng

Giả sử nguồn xác nhận số dòng theo từng ngày, và hợp đồng yêu cầu **receipt cho cả ngày có 0 đơn**. Kết quả quan sát tại **09:00 ngày 08/12/2026**:

| Ngày nghiệp vụ | Số dòng nguồn kỳ vọng | Có receipt? | Số dòng đã nạp | Thời gian đóng receipt | Kết luận |
|---|---:|---|---:|---|---|
| 01/12 | 12 | Có | 12 | 02/12 07:15 | COMPLETE |
| 02/12 | 10 | Có | 10 | 03/12 07:30 | COMPLETE |
| 03/12 | 8 | Không | — | — | MISSING_RECEIPT |
| 04/12 | 11 | Có | 11 | 05/12 07:25 | COMPLETE |
| 05/12 | 0 | Có | 0 | 06/12 07:20 | COMPLETE: ngày rỗng hợp lệ |
| 06/12 | 9 | Không | — | — | MISSING_RECEIPT |
| 07/12 | 10 | Có | 7 | 08/12 08:20 | COUNT_MISMATCH; receipt trễ |

Các kết luận từ dữ liệu mẫu:

- Có **7** phân vùng ngày trong lịch expected.
- Có **5/7 = 71,43%** phân vùng có receipt đã quan sát.
- Có **4/7 = 57,14%** phân vùng đạt kiểm soát số lượng theo hợp đồng.
- Nguồn kỳ vọng tổng cộng **60** dòng; receipt ghi nhận **40** dòng. Tỷ số kiểm soát số lượng là **40/60 = 66,67%**.
- **03/12 và 06/12** chưa có receipt; **07/12** có receipt nhưng số lượng chênh **3 dòng**.
- **05/12** là phân vùng hợp lệ có 0 dòng. Không được báo là thiếu vì bảng đếm dữ liệu trống.

Tỷ số 40/60 là **tỷ lệ đối chiếu số lượng**, không tự động chứng minh 66,67% dòng chính xác đã được nhận. Có thể tồn tại dòng trùng bù vào dòng mất. Khi cần kiểm soát mạnh hơn, đối chiếu **khóa giao dịch, tập ID, checksum hoặc số tổng nghiệp vụ**.

## 7. Thực hành PostgreSQL: tìm ngày thiếu bằng LEFT JOIN

Ví dụ sau dùng hai bảng mô phỏng ngay trong CTE:

- `expected`: lịch nguồn bắt buộc giao và số dòng dự kiến.
- `observed`: receipt có ngày, số dòng thực nhận và thời điểm hoàn tất.
- `params`: thời điểm đánh giá.

Kết quả là **một dòng cho mỗi phân vùng expected**, kể cả ngày không xuất hiện trong `observed`. PostgreSQL sử dụng `timestamptz` với offset rõ ràng để tránh lẫn thời điểm chốt.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-08 09:00:00+07' AS evaluated_at
),
expected (partition_date, expected_rows, due_at) AS (
    VALUES
        (DATE '2026-12-01', 12, TIMESTAMPTZ '2026-12-02 08:00:00+07'),
        (DATE '2026-12-02', 10, TIMESTAMPTZ '2026-12-03 08:00:00+07'),
        (DATE '2026-12-03',  8, TIMESTAMPTZ '2026-12-04 08:00:00+07'),
        (DATE '2026-12-04', 11, TIMESTAMPTZ '2026-12-05 08:00:00+07'),
        (DATE '2026-12-05',  0, TIMESTAMPTZ '2026-12-06 08:00:00+07'),
        (DATE '2026-12-06',  9, TIMESTAMPTZ '2026-12-07 08:00:00+07'),
        (DATE '2026-12-07', 10, TIMESTAMPTZ '2026-12-08 08:00:00+07')
),
observed (partition_date, loaded_rows, sealed_at) AS (
    VALUES
        (DATE '2026-12-01', 12, TIMESTAMPTZ '2026-12-02 07:15:00+07'),
        (DATE '2026-12-02', 10, TIMESTAMPTZ '2026-12-03 07:30:00+07'),
        (DATE '2026-12-04', 11, TIMESTAMPTZ '2026-12-05 07:25:00+07'),
        (DATE '2026-12-05',  0, TIMESTAMPTZ '2026-12-06 07:20:00+07'),
        (DATE '2026-12-07',  7, TIMESTAMPTZ '2026-12-08 08:20:00+07')
),
classified AS (
    SELECT
        e.partition_date, e.expected_rows, e.due_at,
        o.loaded_rows, o.sealed_at,
        CASE
            WHEN p.evaluated_at < e.due_at THEN 'NOT_DUE'
            WHEN o.partition_date IS NULL
                OR o.sealed_at IS NULL
                OR o.sealed_at > p.evaluated_at THEN 'MISSING_RECEIPT'
            WHEN o.loaded_rows IS NULL THEN 'UNKNOWN'
            WHEN o.loaded_rows <> e.expected_rows THEN 'COUNT_MISMATCH'
            ELSE 'COMPLETE'
        END AS dq_state
    FROM expected AS e
    LEFT JOIN observed AS o USING (partition_date)
    CROSS JOIN params AS p
)
SELECT
    partition_date,
    expected_rows,
    loaded_rows,
    dq_state,
    CASE
        WHEN sealed_at IS NOT NULL AND sealed_at > due_at
            THEN TRUE
        WHEN sealed_at IS NOT NULL
            THEN FALSE
        ELSE NULL
    END AS receipt_late
FROM classified
ORDER BY partition_date;
~~~

Kết quả chính: **03/12 và 06/12 → MISSING_RECEIPT**; **07/12 → COUNT_MISMATCH, receipt_late = true**; bốn ngày còn lại **COMPLETE**, bao gồm **05/12 có 0 dòng**.

**Giới hạn của kiểm tra SQL này:** nó phát hiện **thiếu receipt trong bảng kiểm soát**, không chứng minh object lưu trữ hay partition vật lý hoàn toàn không tồn tại. Để xác nhận mất phân vùng vật lý, đối chiếu danh sách partition trong metastore, hệ thống lưu trữ hoặc catalog PostgreSQL với **tên và phạm vi phân vùng dự kiến**. Trường hợp dữ liệu chưa đóng receipt, cần phân biệt **bản ghi đang nạp dở** với việc không có dữ liệu.

### 7.1. Tổng hợp chỉ số đúng mẫu số

Sau khi có CTE `classified` ở trên, có thể thay câu SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS expected_partitions,
    COUNT(*) FILTER (
        WHERE sealed_at IS NOT NULL
    ) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE dq_state = 'COMPLETE'
    ) AS complete_partitions,
    COUNT(*) FILTER (
        WHERE dq_state = 'MISSING_RECEIPT'
    ) AS missing_receipts,
    COUNT(*) FILTER (
        WHERE dq_state = 'COUNT_MISMATCH'
    ) AS count_mismatches,
    SUM(expected_rows) AS expected_total_rows,
    SUM(COALESCE(loaded_rows, 0)) AS reported_loaded_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE dq_state = 'COMPLETE'
        ) / NULLIF(
            COUNT(*) FILTER (WHERE dq_state <> 'NOT_DUE'), 0
        ), 2
    ) AS partition_complete_pct
FROM classified;
~~~

Với dữ liệu mẫu sau hạn, kết quả là: **expected_partitions = 7**, **observed_receipts = 5**, **complete_partitions = 4**, **missing_receipts = 2**, **count_mismatches = 1**, **expected_total_rows = 60**, **reported_loaded_rows = 40**, **partition_complete_pct = 57,14**.

Trong sản xuất, mẫu số tỷ lệ chỉ gồm **các phân vùng đã đến hạn và có bằng chứng để kết luận**. Nếu lịch expected chưa đáng tin cậy hoặc nguồn chưa công bố manifest, cần thêm trạng thái UNKNOWN thay vì coi mọi ngày không có dữ liệu là mất. Công thức tỷ lệ và chính sách xử lý NOT_DUE/UNKNOWN phải được ghi rõ trong *metric contract*.

**Chú ý về as-of:** truy vấn chi tiết còn hiển thị `loaded_rows` từ receipt đóng sau `evaluated_at` nếu nguồn bảng hiện tại có dữ liệu đến sau. Khi cần báo cáo lịch sử chính xác, phải lấy **snapshot/phiên bản receipt tại thời điểm đánh giá** và không cộng các receipt chưa nhìn thấy vào tử số hay tổng số dòng đã nạp. Truy vấn mẫu được đánh giá sau khi các receipt minh họa đã đến.

## 8. Phát hiện khoảng trống trong chuỗi thời gian

Không phải mọi hệ thống tạo partition theo ngày. Một thiết bị có thể phát heartbeat mỗi **giờ**, một hệ thống thanh toán có thể có file mỗi **15 phút**, hoặc một nguồn log có yêu cầu duy trì **tần suất sự kiện** tối thiểu. Muốn phát hiện khoảng trống, cần định nghĩa:

- **Đơn vị time slot:** mỗi phút, 5 phút, giờ, ngày, hoặc ca nghiệp vụ.
- **Tập slot expected:** tất cả slot hay chỉ giờ hoạt động.
- **Điều kiện một slot có dữ liệu:** ít nhất một sự kiện, có heartbeat, hay đủ số sự kiện kỳ vọng?
- **Thời điểm đánh giá/độ trễ cho phép:** khi nào kết luận slot thật sự không được nhận?
- **Đồng hồ áp dụng:** event time hay ingestion time; timezone và cách căn ranh giới.

Ví dụ, thiết bị được cam kết gửi **ít nhất một heartbeat mỗi giờ** trong khoảng **[00:00, 08:00)** ngày 07/12/2026 theo giờ Việt Nam.

| Slot được kỳ vọng | Có heartbeat trong slot? |
|---|---|
| [00:00, 01:00) | Có, lúc 00:12 |
| [01:00, 02:00) | Có, lúc 01:17 |
| [02:00, 03:00) | **Không** |
| [03:00, 04:00) | **Không** |
| [04:00, 05:00) | Có, lúc 04:05 |
| [05:00, 06:00) | Có, lúc 05:58 |
| [06:00, 07:00) | **Không** |
| [07:00, 08:00) | Có, lúc 07:03 |

Có **8** slot expected, **5** slot đã có heartbeat, **3** slot thiếu, nên **slot coverage = 5/8 = 62,5%**. Hai đoạn trống liên tục là **[02:00, 04:00)** dài hai giờ và **[06:00, 07:00)** dài một giờ.

Điều này chỉ phản ánh **độ phủ heartbeat theo giờ**. Nếu nguồn chỉ phát sự kiện khi có giao dịch, khoảng thời gian im lặng **không thể tự động gọi là thiếu**; cần cam kết có heartbeat hay lịch nguồn để kết luận.

## 9. Thực hành PostgreSQL: tìm các đoạn thời gian trống liên tiếp

Ví dụ sau sử dụng **PostgreSQL 14+** với `generate_series` tạo slot và `date_bin` ghép event vào slot. Các timestamp dùng offset +07 và chỉ lấy sự kiện đã nạp trước `evaluated_at`.

~~~sql
WITH limits AS (
    SELECT
        TIMESTAMPTZ '2026-12-07 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-07 08:00:00+07' AS end_at,
        TIMESTAMPTZ '2026-12-07 10:00:00+07' AS evaluated_at
),
heartbeats (event_at, ingested_at) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-07 00:12:00+07',
         TIMESTAMPTZ '2026-12-07 00:13:00+07'),
        (TIMESTAMPTZ '2026-12-07 01:17:00+07',
         TIMESTAMPTZ '2026-12-07 01:18:00+07'),
        (TIMESTAMPTZ '2026-12-07 04:05:00+07',
         TIMESTAMPTZ '2026-12-07 04:06:00+07'),
        (TIMESTAMPTZ '2026-12-07 05:58:00+07',
         TIMESTAMPTZ '2026-12-07 05:59:00+07'),
        (TIMESTAMPTZ '2026-12-07 07:03:00+07',
         TIMESTAMPTZ '2026-12-07 07:04:00+07')
),
expected AS (
    SELECT
        generate_series(
            p.start_at,
            p.end_at - INTERVAL '1 hour',
            INTERVAL '1 hour'
        ) AS slot_at
    FROM limits AS p
),
observed AS (
    SELECT DISTINCT
        date_bin(
            INTERVAL '1 hour', h.event_at, p.start_at
        ) AS slot_at
    FROM heartbeats AS h
    CROSS JOIN limits AS p
    WHERE h.event_at >= p.start_at
      AND h.event_at < p.end_at
      AND h.ingested_at <= p.evaluated_at
),
missing AS (
    SELECT e.slot_at
    FROM expected AS e
    LEFT JOIN observed AS o USING (slot_at)
    WHERE o.slot_at IS NULL
),
runs AS (
    SELECT
        slot_at,
        slot_at - (
            ROW_NUMBER() OVER (ORDER BY slot_at)::integer
            * INTERVAL '1 hour'
        ) AS run_key
    FROM missing
)
SELECT
    MIN(slot_at) AS gap_start,
    MAX(slot_at) + INTERVAL '1 hour' AS gap_end_exclusive,
    COUNT(*) AS missing_slots
FROM runs
GROUP BY run_key
ORDER BY gap_start;
~~~

Kết quả mong đợi khi hiển thị theo giờ Việt Nam:

| gap_start | gap_end_exclusive | missing_slots |
|---|---|---:|
| 2026-12-07 02:00 +07 | 2026-12-07 04:00 +07 | 2 |
| 2026-12-07 06:00 +07 | 2026-12-07 07:00 +07 | 1 |

**Cơ chế gom đoạn:** với các slot thiếu liên tiếp, biểu thức `slot_at - row_number * interval '1 hour'` có cùng giá trị. Khi nhảy qua một slot đã có dữ liệu, giá trị nhóm thay đổi; do đó `GROUP BY run_key` tạo từng đoạn liên tục.

Đối với cửa sổ dài và dữ liệu nhiều tháng, nên tạo **bảng lịch/expected slots** có chỉ mục thay vì phát sinh một chuỗi cực lớn cho mỗi dashboard. Với slot 15 phút, thay **cả bước tạo slot, bước gom nhóm và bước chia bucket** bằng cùng độ dài 15 phút; tránh nhầm đơn vị giữa các bước.

**Chú ý:** `date_bin` căn theo **mốc origin** và bước đều theo thời gian tuyệt đối. Nếu nghiệp vụ có lịch làm việc hoặc múi giờ với thay đổi giờ mùa hè, nên sinh expected slots từ **business calendar** hoặc mốc thời gian tuyệt đối đã chuẩn hóa. Không mặc định mọi ngày địa phương luôn có đúng 24 giờ.

### 9.1. Tìm khoảng cách giữa hai sự kiện chưa đủ

Có thể dùng `LAG(event_at)` để đo khoảng cách giữa hai heartbeat liên tiếp. Tuy nhiên:

- Hai sự kiện cách nhau 90 phút **không chứng minh mất một slot** nếu hợp đồng chỉ yêu cầu ít nhất một sự kiện mỗi hai giờ.
- Hai sự kiện cách nhau 59 phút vẫn có thể nằm ở hai đầu của hai slot và còn một slot khác không được quan sát trong đoạn đánh giá rộng hơn.
- Thiếu dữ liệu ở **đầu hoặc cuối cửa sổ** không thể được nhận biết chỉ qua khoảng cách giữa hai sự kiện hiện diện.
- Nếu một slot có 100 sự kiện còn slot kế tiếp không có sự kiện, **tổng số sự kiện cao** không bù được độ phủ slot bị thiếu.

Do đó, `LAG` hữu ích để phát hiện **ngắt quãng thực tế**, nhưng muốn xác nhận **slot thiếu** cần đối chiếu với lịch expected. Có thể bổ sung ngưỡng tối đa giữa hai heartbeat như một **quy tắc riêng**, không nhầm với độ phủ từng slot.

## 10. Thực hành Java 17: đối soát phân vùng ngày

Ví dụ Java sau thực hiện **cùng lịch và số dòng** như mục 6. Để tập trung vào đối soát, giả định đã lấy được receipt hoàn tất trước `evaluated_at` và toàn bộ bảy ngày đều đã qua hạn giao. Trong chương trình thật, cần lọc bằng `sealed_at`, `due_at` và chính sách đến muộn trước khi đưa vào cấu trúc này.

~~~java
import java.time.LocalDate;
import java.util.Map;
import java.util.Locale;

public final class PartitionCompletenessExample {
    enum State {
        COMPLETE, MISSING_RECEIPT, COUNT_MISMATCH
    }

    static State check(
            LocalDate day,
            Map<LocalDate, Integer> expectedRows,
            Map<LocalDate, Integer> receiptRows) {

        if (!expectedRows.containsKey(day)) {
            throw new IllegalArgumentException(
                "Day is outside expected schedule");
        }
        if (!receiptRows.containsKey(day)) {
            return State.MISSING_RECEIPT;
        }
        int actual = receiptRows.get(day);
        int expected = expectedRows.get(day);
        if (actual < 0 || expected < 0 || actual != expected) {
            return State.COUNT_MISMATCH;
        }
        return State.COMPLETE;
    }

    public static void main(String[] args) {
        Map<LocalDate, Integer> expected = Map.of(
            LocalDate.of(2026, 12, 1), 12,
            LocalDate.of(2026, 12, 2), 10,
            LocalDate.of(2026, 12, 3), 8,
            LocalDate.of(2026, 12, 4), 11,
            LocalDate.of(2026, 12, 5), 0,
            LocalDate.of(2026, 12, 6), 9,
            LocalDate.of(2026, 12, 7), 10
        );
        Map<LocalDate, Integer> observedReceipts = Map.of(
            LocalDate.of(2026, 12, 1), 12,
            LocalDate.of(2026, 12, 2), 10,
            LocalDate.of(2026, 12, 4), 11,
            LocalDate.of(2026, 12, 5), 0,
            LocalDate.of(2026, 12, 7), 7
        );

        int partitions = 0;
        int received = 0;
        int complete = 0;
        int expectedTotal = 0;
        int receivedTotal = 0;

        for (LocalDate day = LocalDate.of(2026, 12, 1);
             day.isBefore(LocalDate.of(2026, 12, 8));
             day = day.plusDays(1)) {

            State state = check(day, expected, observedReceipts);
            partitions++;
            expectedTotal += expected.get(day);

            // containsKey phân biệt receipt hợp lệ chứa 0 dòng
            // với ngày chưa có receipt trong Map.
            if (observedReceipts.containsKey(day)) {
                received++;
                receivedTotal += observedReceipts.get(day);
            }
            if (state == State.COMPLETE) {
                complete++;
            }
            System.out.println(day + " " + state);
        }

        System.out.printf(Locale.ROOT,
            "expected_partitions=%d receipts=%d complete=%d%n",
            partitions, received, complete);
        System.out.printf(Locale.ROOT,
            "receipt_coverage=%.2f%% complete_pct=%.2f%% " +
            "expected_rows=%d received_rows=%d%n",
            100.0 * received / partitions,
            100.0 * complete / partitions,
            expectedTotal, receivedTotal);
    }
}
~~~

Đầu ra tổng hợp mong đợi:

~~~text
expected_partitions=7 receipts=5 complete=4
receipt_coverage=71.43% complete_pct=57.14% expected_rows=60 received_rows=40
~~~

**Chú ý kỹ thuật:** `Map.containsKey(day)` được dùng để phân biệt **ngày có receipt với số dòng = 0** và **ngày không tồn tại receipt**. Nếu chỉ kiểm tra `getOrDefault(day, 0) == 0`, hai trường hợp sẽ bị gộp nhầm và gây cảnh báo giả.

Khi triển khai với nhiều nguồn, nên dùng đối tượng có đầy đủ `partition_date`, `expected_rows`, `observed_rows`, `sealed_at`, `source_version`, `snapshot_id`; thiết kế trạng thái `NOT_DUE`, `UNKNOWN` và lỗi dư dữ liệu riêng. Cần tránh cộng tổng `int` nếu số dòng có thể rất lớn; dùng `long` hoặc kiểu số an toàn.

## 11. Từ phát hiện đến xử lý lỗi trong pipeline

Một quy trình giám sát hợp lý gồm:

~~~mermaid
flowchart TD
    A["Lịch và manifest nguồn: expected partitions/slots"] --> C["Căn timezone, window, due_at, evaluated_at"]
    B["Receipt, catalog, file listing, sự kiện đã nạp"] --> C
    C --> D{"Đã đến hạn giao?"}
    D -- "Chưa" --> P["NOT_DUE / theo dõi tiến độ"]
    D -- "Rồi" --> E{"Có bằng chứng nhận và đóng kỳ?"}
    E -- "Không" --> M["MISSING_RECEIPT / kiểm tra nguồn và lưu trữ"]
    E -- "Có" --> F{"Khớp số dòng, ID, checksum bắt buộc?"}
    F -- "Không" --> I["COUNT_MISMATCH / đối soát và xử lý"]
    F -- "Có" --> G["COMPLETE theo hợp đồng"]
    M --> R["Ghi kết quả có mã nguyên nhân"]
    I --> R
    G --> R
    P --> R
    R --> H["Theo dõi xu hướng, cảnh báo, backfill có phiên bản"]
~~~

Các bước hành động cụ thể:

1. **Kiểm tra nguồn kỳ vọng:** ngày/giờ đó có thực sự bắt buộc bàn giao không? Có lịch nghỉ, bảo trì hoặc đóng ca?
2. **Kiểm tra tiến độ:** producer đã xuất manifest chưa, connector có lỗi không, dữ liệu đang ở staging hay đã commit?
3. **Đối soát nội dung:** kiểm tra số dòng, khóa nghiệp vụ, checksum, dải số thứ tự hoặc các marker kết thúc lô.
4. **Phân loại nguyên nhân:** không phát sinh dữ liệu hợp lệ, producer chưa gửi, lỗi mạng, lỗi parse, nhầm khóa phân vùng, giao muộn, mất dữ liệu hay tải trùng.
5. **Khắc phục:** yêu cầu gửi lại phân vùng, chạy backfill có kiểm soát, sửa ánh xạ ngày, hoặc đánh dấu ngày rỗng theo chứng cứ.
6. **Giám sát sau sửa:** tính lại cùng phạm vi và version; nếu đã có kết quả FINAL, phát hành phiên bản kết quả thay thế có lý do.

**Không tự động tạo một phân vùng “rỗng” để che lỗi thiếu**, trừ khi nguồn có bằng chứng xác thực rằng số sự kiện kỳ đó bằng 0 và chính sách cho phép. Việc tạo partition nhưng không đối soát số bản ghi có thể khiến dashboard báo sai là đã phục hồi.

### 11.1. Dữ liệu đến muộn và backfill

Nếu nguồn cho phép chậm 90 phút sau kết thúc kỳ, cần đặt mốc `finalize_at` và trạng thái tạm tính. Sự kiện đến sau mốc chốt có thể:

- Được cách ly và ghi nhận **late arrival**.
- Được gộp vào một phiên bản **RESTATED** mới sau khi đối soát.
- Kích hoạt đánh giá lại khoảng thời gian liên quan, giữ lịch sử các lần công bố.

Phải lưu **event time** và **ingestion time** riêng; ngày nạp 08/12 có thể chứa sự kiện ngày 07/12. Nếu chỉ kiểm tra phân vùng theo ingestion date, hệ thống có thể báo “đủ ngày 08/12” nhưng vẫn thiếu ngày nghiệp vụ 07/12.

## 12. Thiết kế chỉ số và cảnh báo có thể giải thích

| Chỉ số | Định nghĩa | Điều cần công bố |
|---|---|---|
| **Receipt coverage** | Số phân vùng đã có receipt / số phân vùng đến hạn | Receipt có đáng tin cậy không? Ngày rỗng có được gửi không? |
| **Partition complete rate** | Số phân vùng hoàn tất các kiểm tra bắt buộc / số phân vùng đến hạn đủ điều kiện | Bộ kiểm tra gồm count, ID, checksum hay chỉ metadata? |
| **Missing partition count** | Số phân vùng đến hạn thiếu receipt/bằng chứng lưu trữ | Phân biệt thiếu metadata với mất dữ liệu |
| **Missing slot rate** | Số slot expected không có dữ liệu bắt buộc / tổng slot expected đến hạn | Giờ không hoạt động phải loại đúng |
| **Longest gap** | Độ dài đoạn slot thiếu liên tiếp lớn nhất | Đơn vị giờ/phút và điều kiện expected |
| **Count reconciliation difference** | `observed_rows - expected_rows` theo kỳ | Âm có thể thiếu; dương có thể thừa hoặc trùng |
| **Late partition count** | Số receipt đến sau due_at | Đây chủ yếu là chỉ số **timeliness**, cần báo riêng |

Một cảnh báo thực tế có thể phân biệt:

- **CRITICAL:** mất phân vùng trong kỳ bắt buộc cung cấp dữ liệu phục vụ tài chính/đối soát.
- **HIGH:** nhiều phân vùng liên tiếp thiếu hoặc đối soát số dòng lệch lớn.
- **WARNING:** một slot heartbeat thiếu ngắn hạn, dữ liệu còn trong thời gian chờ.
- **UNKNOWN:** lịch expected hoặc bằng chứng nguồn chưa được xác minh.

Các mức nghiêm trọng trên là **ví dụ thiết kế**, cần chủ dữ liệu phê duyệt theo tác động nghiệp vụ, SLA và chi phí điều tra. Với chuỗi thời gian, nên giám sát cả **tổng số slot thiếu** và **đoạn thiếu dài nhất**: ba slot mất rải rác khác ba slot mất liên tiếp, dù tỷ lệ thiếu đều bằng nhau.

Khi dashboard so sánh theo ngày, chỉ đối chiếu các cửa sổ có **cùng định nghĩa expected, timezone, độ trễ, trạng thái chốt và phiên bản nguồn**. Trường hợp 0 phân vùng đến hạn, tỷ lệ là **N/A**, không tự gán 100%.

## 13. Các bẫy thường gặp

| Nhận định sai | Vì sao gây lỗi? | Cách xử lý |
|---|---|---|
| “Không có NULL nên đầy đủ 100%” | Không nhìn thấy các dòng/phân vùng chưa đến | Dùng expected set độc lập với dữ liệu đã nhận |
| “Không có thư mục nên sự kiện bị mất hết” | Dữ liệu có thể ở staging hoặc sai khóa phân vùng | Kiểm tra receipt, catalog, bản ghi nguồn |
| “Có partition là đủ dữ liệu” | Partition có thể rỗng hoặc nạp thiếu một phần | Đối soát count/ID/checksum |
| “Ngày có 0 dòng là lỗi” | Ngày không phát sinh giao dịch có thể hợp lệ | Xác nhận manifest và lịch hoạt động |
| “Hôm nay chưa có dữ liệu là thiếu” | Kỳ có thể chưa đến hạn | Dùng due_at, evaluated_at và trạng thái NOT_DUE |
| “Khoảng im lặng luôn là mất sự kiện” | Nguồn có thể không cam kết phát liên tục | Dùng heartbeat/lịch expected đã xác nhận |
| “Đếm row bằng expected là đã đủ” | Có thể trùng dòng và mất dòng khác | So khớp ID, phạm vi hoặc checksum |
| “Chạy lại ngày cũ thì kết quả phải giống” | Backfill/late arrival làm thay đổi dữ liệu nguồn | Snapshot, result_version và trạng thái RESTATED |
| “Gộp event date với ingestion date” | Chuyển sự kiện muộn sang ngày sai | Xác định time_basis của chỉ số |
| “Một cảnh báo cho mọi loại lỗi” | Không phân biệt chưa đến hạn, thiếu receipt và lỗi nội dung | Ghi trạng thái và reason_code rõ ràng |

## 14. Bài tập thực hành

Một pipeline thanh toán gửi một receipt mỗi giờ trong khoảng **[08:00, 14:00)** ngày 10/12/2026 tại Việt Nam. Cả sáu slot đều bắt buộc, kể cả khi không có thanh toán. Hạn receipt là **20 phút sau cuối mỗi slot**; đánh giá lúc **14:30**. Tình trạng:

| Slot | Receipt được nhận? | Số dòng dự kiến | Số dòng thực nhận | Giờ hoàn tất receipt |
|---|---|---:|---:|---|
| [08:00, 09:00) | Có | 5 | 5 | 09:12 |
| [09:00, 10:00) | Không | 7 | — | — |
| [10:00, 11:00) | Không | 4 | — | — |
| [11:00, 12:00) | Có | 0 | 0 | 12:05 |
| [12:00, 13:00) | Có | 8 | 6 | 13:08 |
| [13:00, 14:00) | Có | 5 | 5 | 14:25 |

**Yêu cầu**

1. Xác định hai slot thiếu receipt và độ dài đoạn trống liên tiếp dài nhất.
2. Tính **receipt coverage** và **complete partition/slot rate** trong số các slot đã đến hạn tại 14:30.
3. Có nên báo lỗi ở slot [11:00, 12:00) vì số dòng bằng 0 không?
4. Slot [13:00, 14:00) có dữ liệu đầy đủ nhưng điều gì chưa đạt SLA?
5. Nếu không có receipt [09:00, 10:00) lúc **10:10**, có thể báo MISSING_RECEIPT quá hạn ngay không?
6. Tổng dòng kỳ vọng là bao nhiêu và số dòng đã nhận là bao nhiêu? Vì sao không thể kết luận chỉ từ tổng hai số đó rằng mọi giao dịch đã được nạp đúng?
7. Đề xuất sáu metadata cần lưu cho mỗi lần chạy để tái lập đánh giá, kể cả sau khi backfill.

### Đáp án gợi ý

1. Thiếu receipt ở **[09:00, 10:00)** và **[10:00, 11:00)**. Đoạn liên tiếp dài nhất **[09:00, 11:00)**, dài **2 giờ**.
2. Có **4/6 = 66,67%** slot có receipt. Hoàn tất về nội dung theo số dòng: slot 08–09, 11–12 và 13–14 là **3/6 = 50%**. Slot 12–13 lệch count, hai slot khác thiếu receipt.
3. **Không**, nếu manifest xác nhận 0 giao dịch và receipt hoàn tất; đây là slot rỗng hợp lệ.
4. Receipt đóng lúc **14:25**, muộn **5 phút** so với hạn **14:20**; cần ghi nhận lỗi **timeliness** riêng.
5. **Không**; hạn của slot đó là **10:20**, nên tại 10:10 còn trạng thái **NOT_DUE**.
6. Kỳ vọng **5 + 7 + 4 + 0 + 8 + 5 = 29 dòng**; receipt đã nhận **5 + 0 + 6 + 5 = 16 dòng**. Cần so sánh **ID hoặc tổng kiểm soát** để biết chính xác dòng nào thiếu/trùng; phép đếm tổng không chứng minh đủ từng giao dịch.
7. Ví dụ: **dataset, partition_key, timezone, window_start/end, expected_source, expected_count, observed_count, due_at, sealed_at, evaluated_at, source_snapshot, rule_version, metric_version, result_version, status và reason_code**.

## 15. Ghi nhớ

- Phát hiện phân vùng hoặc chuỗi thời gian thiếu phải bắt đầu từ **expected set** có nguồn gốc đáng tin cậy.
- **Thiếu receipt**, **thiếu nội dung**, **ngày rỗng hợp lệ** và **dữ liệu chưa đến hạn** là những trạng thái khác nhau.
- Dùng **LEFT JOIN / anti-join** để tìm expected partition chưa được quan sát; dùng **generate_series + time bucketing + window function** để phát hiện các đoạn slot thiếu liên tiếp.
- Cùng một phân vùng có thể **đầy đủ nhưng đến muộn**. Đo **completeness** và **timeliness** riêng.
- Mỗi chỉ số cần **mẫu số, cửa sổ, timezone, mốc đánh giá, phương pháp đối soát và phiên bản dữ liệu** rõ ràng.

Trong DATA_QUALITY, kiểm tra tính đầy đủ ở cấp phân vùng và chuỗi thời gian giúp phát hiện **những dữ liệu chưa từng đến hệ thống**, điều mà kiểm tra NULL hoặc định dạng trên các dòng hiện hữu không thể làm được. Kết hợp lịch expected, receipt, dữ liệu nguồn và đối soát SQL/Java tạo ra cơ sở đáng tin cậy để cảnh báo, backfill và phục hồi pipeline có thể kiểm chứng.
