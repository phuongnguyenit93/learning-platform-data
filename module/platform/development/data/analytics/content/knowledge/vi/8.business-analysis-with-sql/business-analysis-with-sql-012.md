# Bàn giao báo cáo SQL theo tháng kèm tham số kỳ chốt và tổng đối chứng

Một báo cáo SQL theo tháng chỉ thực sự sẵn sàng sử dụng khi người nhận có thể trả lời: **báo cáo tính cho tháng nào, chốt tại thời điểm nào, dùng phiên bản dữ liệu nào, và số liệu đã được đối chiếu với nguồn độc lập chưa?** Cùng một truy vấn doanh thu có thể trả các con số khác nhau nếu hệ thống ghi nhận giao dịch muộn, hoàn tiền sau kỳ, đồng bộ lặp hoặc thay đổi quy tắc nghiệp vụ.

Trong **Data Analytics**, SQL là công cụ trích xuất và tổng hợp dữ liệu để trả lời câu hỏi kinh doanh; Python hoặc R có thể tiếp tục khám phá, kiểm định giả thuyết, phân khúc và dự báo. Nhưng các bước tiếp theo sẽ thiếu căn cứ nếu **báo cáo đầu vào không tái lập được kỳ chốt** hoặc không có **tổng đối chứng** nhằm phát hiện sai lệch. Vì thế, bàn giao một báo cáo không dừng ở câu lệnh SELECT mà bao gồm **định nghĩa chỉ số, tham số, điều kiện chốt, phép đối chiếu, kết quả kỳ mẫu, quy tắc xử lý lỗi và trách nhiệm vận hành**.

> **Phạm vi:** Bài thuộc chương **Bài toán kinh doanh với SQL**. Số liệu, mã thanh toán và nguồn kiểm soát trong ví dụ đều là **giả định học tập**. Ngôn ngữ SQL minh họa sử dụng **PostgreSQL**. Các chi tiết về doanh thu kế toán, hoàn/hủy và đối soát thanh toán phải được xác nhận với người sở hữu nghiệp vụ trong từng hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tháng nghiệp vụ**, **thời điểm sự kiện**, **thời điểm dữ liệu được nạp** và **thời điểm chốt báo cáo**.
2. Định nghĩa tham số kỳ chốt, phạm vi thời gian **bao gồm đầu — loại trừ cuối**, múi giờ, đơn vị đo và hạt dữ liệu.
3. Viết truy vấn SQL theo tháng có thể chạy lại với **cùng tập dữ liệu ở cùng thời điểm chốt**, trong phạm vi khả năng lưu lịch sử của nguồn.
4. Kiểm tra bản ghi trùng, khóa xung đột, giao dịch đến muộn, ngày biên và dữ liệu thiếu.
5. Đối chiếu **số lượng** và **tổng giá trị** với một nguồn kiểm soát độc lập, xử lý khi không có tổng đối chứng hoặc khi có chênh lệch.
6. Bàn giao báo cáo kèm truy vấn, tham số, kết quả kiểm tra, quy tắc xuất bản và hướng dẫn tái chạy.

## 2. “Bàn giao báo cáo tháng” phải có những gì?

Giả sử phòng kinh doanh yêu cầu **“Số lượt thanh toán thành công và tổng giá trị thanh toán trong tháng 11/2026 là bao nhiêu?”** Báo cáo cần trả lời được câu hỏi đó mà không tự diễn giải thành **doanh thu thuần** hoặc **số đơn hàng đã giao**.

### 2.1. Phân biệt kết quả phân tích với hợp đồng dữ liệu

| Thành phần | Nội dung bắt buộc | Nếu bỏ qua |
| --- | --- | --- |
| **Câu hỏi kinh doanh** | Tổng hợp giao dịch thanh toán thành công của tháng 11/2026. | Các nhóm có thể tính nhầm số đơn, số khách hoặc doanh thu kế toán. |
| **Hạt dữ liệu** | Một sự kiện thanh toán thành công duy nhất theo **payment_id**. | Retry và JOIN có thể nhân đôi dòng hoặc đếm sai. |
| **Chỉ số** | **payment_count** = số payment_id duy nhất đủ điều kiện; **paid_amount_vnd** = tổng amount_vnd của các payment_id đó. | Không biết cách đếm hay đơn vị tiền. |
| **Kỳ nghiệp vụ** | Từ **00:00 ngày 01/11** đến **trước 00:00 ngày 01/12**, giờ Việt Nam. | Giao dịch đúng nửa đêm có thể bị tính hai kỳ hoặc bỏ sót. |
| **Mốc chốt dữ liệu** | Chỉ nhận bản ghi đã nạp đến **09:00 ngày 02/12/2026 (+07:00)**. | Lần chạy sau có thể tự tăng vì giao dịch nạp muộn. |
| **Quy tắc trạng thái** | Trong ví dụ chỉ tính sự kiện thanh toán có trạng thái **SUCCESS**. | Có thể cộng cả thanh toán thất bại. |
| **Tổng đối chứng** | Số thanh toán và tổng tiền của **cùng kỳ, cùng định nghĩa, cùng mốc chốt**, từ nguồn đối soát độc lập. | Truy vấn tự kiểm tra chính nó mà không phát hiện mất dòng. |
| **Kiểm tra và phê duyệt** | Trùng/xung đột khóa, trạng thái dữ liệu nguồn, chênh lệch với đối chứng, người duyệt. | Số nhìn hợp lý nhưng chưa đáng tin có thể được công bố. |
| **Dấu vết tái lập** | Phiên bản SQL, run_id, snapshot hoặc lịch sử nguồn, cutoff, thời gian chạy và bản kết quả đã phát hành. | Không thể giải thích vì sao báo cáo tháng cũ khác lần tái chạy. |

**Tổng đối chứng** (*control total*) trong bài là giá trị kiểm soát độc lập để **đối soát dữ liệu**, **không phải nhóm đối chứng** trong một thử nghiệm A/B.

### 2.2. Đừng gọi nhầm tổng thanh toán là doanh thu

Trong ví dụ, một payment_id có thể thuộc một đơn hàng, nhưng thực tế một đơn có thể được thanh toán nhiều lần hoặc nhiều phần. Bài học chọn hạt **thanh toán thành công**: đếm payment_id, không tự nhận đó là số đơn hàng duy nhất.

Tổng tiền **đã thanh toán thành công** cũng chưa chắc là:

- **Doanh thu thuần:** có thể còn hoàn tiền, chiết khấu, thuế, phí, hủy hoặc quy tắc ghi nhận doanh thu khác.
- **Dòng tiền đã quyết toán:** cổng thanh toán có thể ghi thành công trước khi chuyển tiền.
- **Lợi nhuận:** không bao gồm chi phí.

Nếu quyết định kinh doanh cần **doanh thu thuần**, hãy tạo định nghĩa khác và mô hình thêm sự kiện hoàn tiền/điều chỉnh, với chính sách phân bổ kỳ rõ ràng; **không tự đổi tên chỉ số hiện tại**.

## 3. Chốt kỳ bằng ba trục thời gian khác nhau

Một giao dịch thường có nhiều mốc thời gian:

| Trục thời gian | Ví dụ | Vai trò trong báo cáo |
| --- | --- | --- |
| **paid_at** — lúc thanh toán thành công | 23:59 ngày 30/11/2026, giờ Việt Nam | Xác định giao dịch thuộc **tháng nghiệp vụ** nào. |
| **ingested_at** — lúc dữ liệu xuất hiện trong kho | 01:00 ngày 01/12/2026, giờ Việt Nam | Xác định giao dịch đã **sẵn có tại mốc chốt** chưa. |
| **cutoff_at** — mốc chốt phiên báo cáo | 09:00 ngày 02/12/2026, giờ Việt Nam | Giới hạn **phiên dữ liệu được phép dùng**. |

Một giao dịch thanh toán lúc 30/11 nhưng nạp vào kho ngày 01/12 vẫn thuộc **tháng 11**, và **được tính** nếu bản ghi có mặt trước hoặc tại cutoff. Ngược lại, giao dịch phát sinh ngày 28/11 nhưng chỉ được nạp ngày 03/12 là **giao dịch đến muộn** so với lần chốt 02/12; theo chính sách của ví dụ, nó **chưa nằm trong báo cáo đã chốt**.

### 3.1. Tham số kỳ và quy ước biên

Sử dụng các tham số:

| Tham số | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| **period_start** | 2026-11-01 | Ngày đầu tháng theo giờ nghiệp vụ. |
| **period_end_exclusive** | 2026-12-01 | Ngày đầu tháng tiếp theo; **không** thuộc kỳ báo cáo. |
| **business_timezone** | Asia/Ho_Chi_Minh | Múi giờ xác định ranh giới ngày/tháng. |
| **cutoff_at** | 2026-12-02 09:00:00+07 | Mốc chốt tuyệt đối, có offset thời gian. |
| **report_definition_version** | monthly_paid_v1 | Phiên bản hợp đồng chỉ số và bộ lọc. |

Điều kiện thời gian đúng là:

\[
\text{paid\_at}\ \geq\ \text{đầu 01/11 (+07)}
\quad\text{và}\quad
\text{paid\_at}\ <\ \text{đầu 01/12 (+07)}.
\]

Không dùng **BETWEEN ngày đầu AND ngày cuối** cho timestamp khi ý định là lấy cả ngày cuối: BETWEEN bao gồm cả hai biên và ngày cuối ở 00:00 có thể loại phần lớn giao dịch cuối ngày hoặc tính nhầm sang tháng kế tiếp. Khoảng **[đầu tháng, đầu tháng sau)** là cách biểu diễn ít nhập nhằng hơn.

Trong PostgreSQL, có thể chuyển một ngày nghiệp vụ thành timestamp tuyệt đối bằng:

~~~sql
SELECT
    DATE '2026-11-01'::timestamp
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS from_instant,
    DATE '2026-12-01'::timestamp
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS until_instant;
~~~

Giả định các cột sự kiện là **timestamptz**. Đây là hai **thời điểm tuyệt đối**, dù cách hiển thị có thể khác nhau theo múi giờ kết nối cơ sở dữ liệu.

### 3.2. Điều kiện để chạy lại thực sự tái lập

Giữ nguyên cutoff và lọc **ingested_at <= cutoff_at** là cần thiết nhưng **chưa đủ** nếu dữ liệu nguồn bị **ghi đè tại chỗ** hoặc xóa mà không có lịch sử. Ví dụ, nếu bản ghi tháng 11 bị sửa số tiền ngày 05/12, lần chạy lại ngày 06/12 có thể trả con số khác dù cutoff vẫn là 02/12.

Để tái lập báo cáo đã chốt, cần một trong những cơ chế phù hợp:

- Bảng sự kiện **append-only** hoặc lịch sử thay đổi có thời điểm/phiên bản và quy tắc dựng trạng thái “as of”.
- **Snapshot bất biến** hoặc bảng dữ liệu đã đóng băng theo **close_run_id / snapshot_id**.
- Bản trích xuất đã được lưu có checksum, phiên bản truy vấn và nhật ký kiểm tra.

Nếu nguồn chỉ lưu **trạng thái hiện tại** không có lịch sử, phải nói rõ **không thể tái dựng chính xác mọi kỳ chốt trong quá khứ**, thay vì hứa rằng một tham số cutoff sẽ giải quyết được.

## 4. Tình huống minh họa và tổng đối chứng

Giả sử nguồn nạp sự kiện thanh toán có các trường **source_row_id, payment_id, order_id, paid_at, ingested_at, amount_vnd, payment_status**. Trong tình huống này:

1. **payment_id** định danh duy nhất **một sự kiện thanh toán**.
2. Một lần API retry có thể nạp lại cùng payment_id với cùng nội dung nghiệp vụ nhưng **ingested_at** khác. Đó là bản sao cần khử theo quy tắc.
3. Sự kiện **SUCCESS** là một ghi nhận thành công **bất biến** trong dữ liệu minh họa; FAILED là sự kiện không đủ điều kiện. Đây không phải bảng trạng thái thay đổi từng phút.
4. Các giá trị **amount_vnd** là số nguyên VND không âm, và với thanh toán thành công phải **lớn hơn 0** theo hợp đồng giả định.
5. **cutoff_at** lấy cả bản ghi có ingested_at đúng bằng cutoff; bản ghi sau cutoff không được tính.

### 4.1. Tám bản ghi nguồn giả định

Mọi thời điểm trong bảng được viết theo **giờ Việt Nam (+07:00)**.

| source_row_id | payment_id | paid_at | ingested_at | amount_vnd | Trạng thái | Ghi chú |
| ---: | --- | --- | --- | ---: | --- | --- |
| 1 | P101 | 01/11 00:00 | 01/11 00:05 | 100.000 | SUCCESS | Đúng biên đầu kỳ. |
| 2 | P102 | 15/11 12:00 | 15/11 12:02 | 250.000 | SUCCESS | Thanh toán hợp lệ. |
| 3 | P102 | 15/11 12:00 | 16/11 08:00 | 250.000 | SUCCESS | Bản nạp lặp P102, không phải giao dịch mới. |
| 4 | P103 | 30/11 23:59 | 01/12 01:00 | 150.000 | SUCCESS | Thuộc tháng 11, nạp trước cutoff. |
| 5 | P104 | 01/12 00:00 | 01/12 00:03 | 400.000 | SUCCESS | **Ngoài tháng 11**; thuộc tháng 12. |
| 6 | P105 | 28/11 10:00 | 03/12 10:00 | 300.000 | SUCCESS | Đến **sau cutoff**, không thuộc lần chốt 02/12. |
| 7 | P106 | 20/11 08:00 | 20/11 08:02 | 99.000 | FAILED | Không được tính là thanh toán thành công. |
| 8 | P100 | 31/10 23:59 | 01/11 00:05 | 70.000 | SUCCESS | **Ngoài tháng 11**; thuộc tháng 10. |

Tổng đối chứng được **giả định là kết quả đã được phê duyệt từ hệ thống đối soát thanh toán độc lập**, với **cùng kỳ, cutoff và quy tắc đếm**:

| Kỳ | Cutoff | Số thanh toán đối chứng | Tổng tiền đối chứng | Trạng thái nguồn đối chứng |
| --- | --- | ---: | ---: | --- |
| 11/2026 | 02/12/2026 09:00 (+07) | **3** | **500.000 VND** | APPROVED |

Trong bài thực hành, giá trị đối chứng được **nhập sẵn dưới dạng dữ kiện giả định**; nó **không được tính lại từ cùng tám dòng nguồn**. Trong hệ thống thật, cần lấy từ **ledger/đối soát có thẩm quyền hoặc một nguồn kiểm soát độc lập** với lịch chốt được quản lý rõ ràng. Một truy vấn dùng cùng bảng, cùng phép lọc và cùng lỗi để “kiểm tra” chính nó không phải kiểm soát độc lập.

### 4.2. Kết quả mong đợi trước khi viết SQL

Sau khi lọc đúng **kỳ, mốc chốt và SUCCESS**, có **4 dòng nguồn đủ điều kiện sơ bộ**: P101, P102, bản nạp lặp P102 và P103. Khử bản sao P102 còn **3 payment_id**:

\[
\text{payment\_count}=3,
\qquad
\text{paid\_amount\_vnd}
=100.000+250.000+150.000
=\boxed{500.000\ \text{VND}}.
\]

Nếu **chưa** khử bản sao P102, tổng thô bằng **750.000 VND**, tức bị cộng dư 250.000 VND. Nếu đổi cutoff sang sau 03/12 10:00 mà không cố định phiên báo cáo, P105 có thể được bổ sung: tháng 11 sẽ thành **4 thanh toán, 800.000 VND**. Hai bộ số liệu tương ứng **hai mốc chốt khác nhau**, không tự động là “SQL trước đó sai”.

## 5. SQL hoàn chỉnh có tham số kỳ chốt và phép đối chiếu

Đoạn SQL dưới đây **tự chứa dữ liệu giả định**, không cần kết nối đến bảng nghiệp vụ bên ngoài. Trong sản xuất, thay CTE **raw_events** bằng nguồn đã được quản lý lịch sử và thay CTE **independent_control** bằng bảng tổng đối soát độc lập đã phê duyệt; các tham số phải được **bind** qua ứng dụng hoặc một bảng tham số chạy báo cáo, không ghép chuỗi SQL từ đầu vào tùy ý.

~~~sql
WITH
params AS (
    SELECT
        DATE '2026-11-01' AS period_start,
        (DATE '2026-11-01' + INTERVAL '1 month')::date
            AS period_end_exclusive,
        TIMESTAMPTZ '2026-12-02 09:00:00+07'
            AS cutoff_at
),
raw_events (
    source_row_id, payment_id, order_id, paid_at,
    ingested_at, amount_vnd, payment_status
) AS (
    VALUES
        (1, 'P101', 'O101',
         TIMESTAMPTZ '2026-11-01 00:00:00+07',
         TIMESTAMPTZ '2026-11-01 00:05:00+07',
         100000, 'SUCCESS'),
        (2, 'P102', 'O102',
         TIMESTAMPTZ '2026-11-15 12:00:00+07',
         TIMESTAMPTZ '2026-11-15 12:02:00+07',
         250000, 'SUCCESS'),
        (3, 'P102', 'O102',
         TIMESTAMPTZ '2026-11-15 12:00:00+07',
         TIMESTAMPTZ '2026-11-16 08:00:00+07',
         250000, 'SUCCESS'),
        (4, 'P103', 'O103',
         TIMESTAMPTZ '2026-11-30 23:59:00+07',
         TIMESTAMPTZ '2026-12-01 01:00:00+07',
         150000, 'SUCCESS'),
        (5, 'P104', 'O104',
         TIMESTAMPTZ '2026-12-01 00:00:00+07',
         TIMESTAMPTZ '2026-12-01 00:03:00+07',
         400000, 'SUCCESS'),
        (6, 'P105', 'O105',
         TIMESTAMPTZ '2026-11-28 10:00:00+07',
         TIMESTAMPTZ '2026-12-03 10:00:00+07',
         300000, 'SUCCESS'),
        (7, 'P106', 'O106',
         TIMESTAMPTZ '2026-11-20 08:00:00+07',
         TIMESTAMPTZ '2026-11-20 08:02:00+07',
         99000, 'FAILED'),
        (8, 'P100', 'O100',
         TIMESTAMPTZ '2026-10-31 23:59:00+07',
         TIMESTAMPTZ '2026-11-01 00:05:00+07',
         70000, 'SUCCESS')
),
scoped AS (
    SELECT r.*
    FROM raw_events AS r
    CROSS JOIN params AS p
    WHERE r.paid_at >= (
        p.period_start::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
      AND r.paid_at < (
        p.period_end_exclusive::timestamp
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
      AND r.ingested_at <= p.cutoff_at
      AND r.payment_status = 'SUCCESS'
),
key_audit AS (
    SELECT
        payment_id,
        COUNT(*) AS copies,
        COUNT(
            DISTINCT (order_id, paid_at, amount_vnd, payment_status)
        ) AS business_variants
    FROM scoped
    GROUP BY payment_id
),
ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY payment_id
            ORDER BY ingested_at, source_row_id
        ) AS rn
    FROM scoped AS s
),
monthly_metric AS (
    SELECT
        COUNT(*) AS payment_count,
        COALESCE(SUM(amount_vnd), 0)::bigint AS paid_amount_vnd
    FROM ranked
    WHERE rn = 1
),
quality AS (
    SELECT
        (SELECT COUNT(*) FROM scoped)
            AS raw_eligible_rows,
        (SELECT COALESCE(SUM(copies - 1), 0) FROM key_audit)
            AS repeated_rows,
        (SELECT COUNT(*) FROM key_audit
         WHERE business_variants > 1)
            AS conflicting_payment_ids,
        (SELECT COUNT(*) FROM scoped
         WHERE payment_id IS NULL
            OR amount_vnd IS NULL
            OR amount_vnd <= 0)
            AS invalid_eligible_rows
),
independent_control AS (
    -- Dữ kiện giả định do nguồn đối soát độc lập cung cấp.
    -- Khi triển khai: đọc từ control ledger đã phê duyệt.
    SELECT
        DATE '2026-11-01' AS period_start,
        TIMESTAMPTZ '2026-12-02 09:00:00+07' AS cutoff_at,
        3::bigint AS control_count,
        500000::bigint AS control_amount_vnd,
        'APPROVED'::text AS control_status
)
SELECT
    p.period_start,
    p.period_end_exclusive,
    p.cutoff_at,
    q.raw_eligible_rows,
    q.repeated_rows,
    q.conflicting_payment_ids,
    q.invalid_eligible_rows,
    m.payment_count,
    m.paid_amount_vnd,
    c.control_count,
    c.control_amount_vnd,
    m.payment_count - c.control_count AS count_diff,
    m.paid_amount_vnd - c.control_amount_vnd AS amount_diff,
    CASE
        WHEN p.period_start =
                 DATE_TRUNC('month', p.period_start)::date
         AND p.cutoff_at > (
                 p.period_end_exclusive::timestamp
                     AT TIME ZONE 'Asia/Ho_Chi_Minh'
             )
         AND q.conflicting_payment_ids = 0
         AND q.invalid_eligible_rows = 0
         AND c.control_status = 'APPROVED'
         AND m.payment_count = c.control_count
         AND m.paid_amount_vnd = c.control_amount_vnd
        THEN 'PASS'
        ELSE 'BLOCK'
    END AS release_status
FROM params AS p
CROSS JOIN monthly_metric AS m
CROSS JOIN quality AS q
LEFT JOIN independent_control AS c
    ON c.period_start = p.period_start
   AND c.cutoff_at = p.cutoff_at;
~~~

**Các lựa chọn có chủ đích trong ví dụ:**

- **Tháng** được xác định bằng **paid_at** tại múi giờ Asia/Ho_Chi_Minh. **ingested_at** chỉ quyết định bản ghi có mặt trước mốc chốt hay chưa.
- **ROW_NUMBER()** chỉ khử một bản gửi lặp theo **payment_id** sau khi đã kiểm tra các trường nghiệp vụ. Việc chọn dòng có **ingested_at sớm nhất** và **source_row_id nhỏ nhất** giúp ổn định lựa chọn khi nội dung nghiệp vụ giống nhau.
- **business_variants > 1** làm chặn xuất bản nếu cùng payment_id có các trường nghiệp vụ mâu thuẫn. **Không được tự chọn dòng đầu hoặc dòng cuối** trong trường hợp này.
- **invalid_eligible_rows** phát hiện khóa rỗng và số tiền không hợp lệ theo hợp đồng ví dụ. Trong nguồn thật cần thêm kiểm tra schema, loại tiền, trạng thái và tính toàn vẹn.
- **independent_control** có giá trị đối chứng nhập riêng, không suy ra từ CTE **scoped** hay **ranked**. Nếu không có dòng đối chứng phù hợp, LEFT JOIN tạo cột đối chứng **NULL**, khiến **release_status = BLOCK**.
- **PASS** chỉ là kết quả các phép kiểm tra **được triển khai trong ví dụ**, không tự chứng minh dữ liệu nguồn đã được chốt đầy đủ, quyền truy cập đúng hoặc chuẩn doanh thu kế toán.

### 5.1. Kết quả kỳ mẫu phải thu được

| Trường kết quả | Giá trị dự kiến |
| --- | --- |
| period_start | 2026-11-01 |
| period_end_exclusive | 2026-12-01 |
| cutoff_at | 2026-12-02 09:00:00+07 |
| raw_eligible_rows | **4** |
| repeated_rows | **1** |
| conflicting_payment_ids | **0** |
| invalid_eligible_rows | **0** |
| payment_count | **3** |
| paid_amount_vnd | **500.000** |
| control_count | **3** |
| control_amount_vnd | **500.000** |
| count_diff | **0** |
| amount_diff | **0** |
| release_status | **PASS** |

**Kiểm tra thủ công:** có đúng P101, P102, P103. Nếu kết quả là **4 thanh toán/750.000 VND**, khả năng chưa khử bản sao P102. Nếu có P104, bộ lọc tháng đã sai. Nếu có P105, mốc chốt hoặc điều kiện **ingested_at** đã bị thay đổi. Nếu có P106, bộ lọc trạng thái chưa đúng.

## 6. Phải đối chứng theo hai chiều, không chỉ kiểm tra một tổng

Một tổng tiền trùng khớp **không chứng minh** mọi giao dịch đều chính xác: một giao dịch bị thiếu 100.000 VND và một giao dịch khác bị nhân đôi đúng 100.000 VND có thể triệt tiêu nhau. Vì vậy, ít nhất phải đối chiếu:

\[
\Delta_N=N_{\text{SQL}}-N_{\text{control}},
\qquad
\Delta_V=V_{\text{SQL}}-V_{\text{control}}.
\]

Trong ví dụ:

\[
\Delta_N=3-3=0,\qquad
\Delta_V=500.000-500.000=0\text{ VND}.
\]

Với số tiền nguyên VND theo cùng hợp đồng, có thể yêu cầu **khớp tuyệt đối**. Nếu nguồn dùng đơn vị nhỏ hơn, tỷ giá, làm tròn hoặc thời điểm ghi nhận khác, **ngưỡng dung sai phải được phê duyệt trước**, kèm cách giải thích từng khoản chênh; không tự sửa tổng đối chứng để tạo PASS.

### 6.1. Một tầng kiểm tra sâu hơn

Ngoài hai tổng toàn tháng, nên đối chiếu thêm khi hệ thống hỗ trợ:

- **Số giao dịch và số tiền theo ngày thanh toán**; chênh lệch ngày có thể bù trừ nhau ở cấp tháng.
- **Theo cổng thanh toán, loại tiền, kênh hoặc sản phẩm**, khi hai nguồn có cùng cách phân loại.
- **Danh sách payment_id** từ nguồn đối soát để tìm ID thiếu hoặc dư; đây là phép đối chiếu mạnh hơn chỉ so tổng.
- **Tổng số bản ghi nguồn, số khóa trùng, số khóa xung đột, ngày/giờ cuối có dữ liệu và trạng thái đồng bộ**.
- **Khoản điều chỉnh sau chốt**, để biết kỳ đã công bố cần một bản điều chỉnh hay chỉ ghi nhận trong sổ bổ sung.

Nếu nguồn đối chứng chưa xuất đủ hoặc có cách tính khác (ví dụ đối chứng tính **giao dịch đã quyết toán**, còn SQL tính **SUCCESS lúc thanh toán**), trạng thái phải là **CHƯA ĐỐI CHIẾU**, không được khẳng định số SQL đúng hay sai cho đến khi **định nghĩa hai bên tương thích**.

### 6.2. Điều gì xảy ra khi chưa có tổng đối chứng?

Nếu thiếu control_count hoặc control_amount_vnd, cần chặn **phê duyệt tự động**; ghi **reason = CONTROL_MISSING**, người chịu trách nhiệm và bước lấy lại dữ liệu. Có thể tạo **bản nháp nội bộ** với nhãn chưa đối soát nếu quy trình cho phép, nhưng không phát hành như báo cáo tháng đã nghiệm thu.

Ngược lại, nếu số đối chứng có nhưng **chưa được APPROVED**, kết quả so khớp về mặt số học vẫn không đủ điều kiện xuất bản. Nguồn kiểm soát cũng phải có **kỳ, cutoff, phiên bản, trạng thái và chủ sở hữu**.

### 6.3. Cần phân biệt dữ liệu chưa chốt với số 0

Một tháng không có giao dịch hợp lệ có thể đúng là **payment_count = 0**, **paid_amount_vnd = 0**. Nhưng phép **COALESCE(SUM(...),0)** chỉ là xử lý số học khi không có dòng; nó **không chứng minh pipeline đã thu đủ dữ liệu**.

Trước khi chấp nhận một tháng có số 0, phải xác minh **trạng thái hoàn tất kỳ**, có đủ trang API/tập sự kiện, các nguồn đã chốt và đối chứng khớp với 0. Nếu nguồn bị lỗi và trả bảng rỗng, không được coi đó là tháng có 0 thanh toán.

## 7. Thiết kế quy trình khóa kỳ và công bố báo cáo

### Bước 1 — Chuẩn bị và khóa tham số

Xác nhận ngày bắt đầu đúng **ngày đầu tháng**, ngày cuối theo công thức tháng kế tiếp và cutoff ở **sau khi kết thúc kỳ nghiệp vụ**. Mọi thành phần — truy vấn, kiểm soát, xuất file, dashboard — phải dùng cùng **period_start, period_end_exclusive, cutoff_at** và **business_timezone**.

Tham số không nên được nhập bằng chuỗi ngày tự ghép vào SQL. Ứng dụng nên dùng **bind variables** có kiểu DATE/TIMESTAMPTZ, hoặc một bản ghi tham số phiên chạy đã được xác thực. Những tên placeholder như **:period_start** chỉ có ý nghĩa khi thư viện/ứng dụng thay thế đúng; chúng **không phải cú pháp bind chung được PostgreSQL trực tiếp hỗ trợ trong mọi giao diện**.

### Bước 2 — Kiểm tra nguồn trước khi tính

Kiểm tra các điều kiện bắt buộc:

1. **Đủ dữ liệu theo phạm vi:** các phân vùng/ngày/nguồn thanh toán liên quan đã hoàn tất và đối soát; không có lỗ hổng chưa giải thích.
2. **Schema và grain ổn định:** không đổi đơn vị, khóa hoặc quy tắc SUCCESS giữa kỳ; một sự kiện có ID truy vết.
3. **Lịch sử có thể tái lập:** snapshot hoặc log bất biến đã lưu; nếu không, đánh dấu hạn chế tái chạy.
4. **Không có xung đột nguồn nghiêm trọng:** payment_id dùng lại cho hai số tiền khác nhau cần cách ly.
5. **Control ledger đúng mốc:** có bản đối chứng tương ứng kỳ và cutoff, đã được người có thẩm quyền phê duyệt.

**Không để việc kiểm tra tổng số che lấp lỗi chất lượng nguồn.** Hai nguồn có thể cùng thiếu một cổng thanh toán nếu chúng dựa vào cùng upstream; khi đó tổng bằng nhau nhưng vẫn không đầy đủ. Cần bằng chứng độc lập về trạng thái hoàn tất.

### Bước 3 — Tính báo cáo và lưu kết quả kiểm tra

Sau khi truy vấn thành công, lưu:

- Các tham số chạy và **run_id** duy nhất.
- **SQL version**, nguồn dữ liệu, snapshot/manifest và thời điểm lấy.
- Số dòng nguồn đủ điều kiện, số bản sao, số khóa xung đột, số bản ghi không hợp lệ.
- Kết quả payment_count, paid_amount_vnd, control_count, control_amount_vnd, hai chênh lệch.
- Trạng thái chất lượng nguồn, trạng thái đối chứng và quyết định **PASS/BLOCK**.

Nên lưu kết quả như một **bản nháp theo run_id** trước khi công bố. Nếu kết quả FAIL/BLOCK, giữ bản đã phát hành trước đó, hiển thị trạng thái dữ liệu chưa sẵn sàng và mở yêu cầu điều tra. Không im lặng cập nhật dashboard bằng số chưa đối soát.

### Bước 4 — Phê duyệt và công bố có phiên bản

Người sở hữu nghiệp vụ xác nhận định nghĩa KPI; nhóm dữ liệu xác nhận chất lượng nguồn và tính đúng của truy vấn; bên đối soát xác nhận control totals. Sau khi mọi điều kiện đạt, hệ thống có thể chuyển bản nháp thành phiên bản **đã chốt** một cách có kiểm soát (ví dụ ghi nhận **report_month, close_run_id, version, published_at, approved_by**).

Nếu tháng đã phát hành nhưng xuất hiện dữ liệu đến muộn hoặc phát hiện lỗi, cần chính sách **restatement**: tạo phiên bản điều chỉnh được duyệt, ghi rõ chênh lệch so với bản trước, lý do, cutoff mới và người duyệt. **Không ghi đè âm thầm kết quả tháng đã công bố**.

### Bước 5 — Bàn giao cho người sử dụng

Một bản bàn giao hoàn chỉnh phải nói rõ **điều có thể kết luận** và **điều chưa thể kết luận**. Ví dụ: “Có 3 sự kiện thanh toán thành công được ghi nhận trước cutoff, tổng 500.000 VND; hai tổng đã khớp nguồn kiểm soát giả định cùng kỳ.” Không nên viết “tháng 11 doanh thu đạt 500.000 VND do chiến dịch mới” khi chưa có định nghĩa doanh thu và thiết kế đánh giá tác động.

## 8. Mẫu gói bàn giao báo cáo SQL theo tháng

Để người nhận không phải suy đoán từ mã nguồn, nên kèm một trang **hợp đồng bàn giao** với các trường sau:

| Trường bàn giao | Giá trị minh họa hoặc yêu cầu |
| --- | --- |
| **Tên báo cáo** | monthly_successful_payments |
| **Phiên bản định nghĩa** | monthly_paid_v1 |
| **Mục đích** | Theo dõi số thanh toán thành công và tổng giá trị theo tháng, làm đầu vào phân tích kinh doanh. |
| **Phạm vi** | Tháng 11/2026, theo giờ Asia/Ho_Chi_Minh, [01/11, 01/12). |
| **Cutoff** | 02/12/2026 09:00:00+07, điều kiện ingested_at <= cutoff_at. |
| **Nguồn sự kiện** | Log thanh toán có payment_id bất biến và lịch sử hoặc snapshot. |
| **Grain** | Một payment_id thành công; bản nạp lặp không tạo giao dịch mới. |
| **Bộ lọc** | paid_at nằm trong kỳ; status SUCCESS; ingested_at không vượt cutoff. |
| **Chỉ số** | payment_count (lần thanh toán); paid_amount_vnd (VND nguyên). |
| **Không bao gồm** | Thanh toán FAILED, sự kiện ngoài kỳ, dữ liệu sau cutoff; hoàn tiền/chi phí không nằm trong KPI. |
| **Tổng đối chứng** | control_count=3; control_amount_vnd=500.000 VND; APPROVED cùng kỳ/cutoff. |
| **Chênh lệch** | count_diff=0; amount_diff=0. |
| **Độ bao phủ/chất lượng** | Không có lỗ hổng nguồn, không có xung đột khóa; bản sao P102 đã được nhận diện và khử. |
| **Kết quả nghiệm thu** | PASS với điều kiện toàn bộ kiểm tra nguồn và thủ tục phê duyệt đều đạt. |
| **Tái chạy** | Sử dụng cùng params, SQL version và snapshot; ghi run_id/version kết quả mới. |
| **Chủ sở hữu** | Người duyệt nghiệp vụ, người vận hành dữ liệu và người quản lý tổng đối chứng phải được chỉ định rõ. |

Đầu ra thường có thể gồm **bảng tổng hợp một dòng mỗi tháng**, **bảng chi tiết đối soát theo ngày/kênh**, và **nhật ký chất lượng**. Khi xây dựng bảng chi tiết, phải đảm bảo **tổng các dòng chi tiết bằng số tổng tháng** với cùng bộ lọc và cùng grain. Nếu JOIN thêm danh mục sản phẩm mà một thanh toán liên quan nhiều sản phẩm, cần chính sách phân bổ số tiền trước khi cộng, tránh nhân số thanh toán hoặc doanh thu.

### 8.1. Mẫu phản hồi ngắn khi bàn giao

> Báo cáo **monthly_successful_payments**, kỳ **11/2026**, đã khóa dữ liệu ở **09:00 ngày 02/12/2026 (+07)**. Trong dữ liệu minh họa, có **3 sự kiện thanh toán thành công duy nhất**, tổng **500.000 VND**; số đếm và tổng tiền đều chênh lệch **0** so với tổng đối chứng cùng kỳ/cutoff. Kết quả này phản ánh **giá trị thanh toán thành công đã ghi nhận ở phiên chốt**, không phải doanh thu thuần hoặc ước lượng tác động nhân quả.

Với một nguồn thực, thông báo còn cần **run_id, phiên bản báo cáo, người duyệt, thời điểm xuất bản và đường dẫn lưu tài liệu/truy vấn theo quy trình nội bộ**. Không ghi “đã đối soát” nếu thiếu bằng chứng về trạng thái của ledger kiểm soát.

## 9. Các tình huống sai lệch phải kiểm tra trước nghiệm thu

| Tình huống | Dấu hiệu | Quyết định đúng |
| --- | --- | --- |
| **Sai biên tháng** | P104 lúc đúng 00:00 ngày 01/12 lọt vào tháng 11. | Sửa điều kiện đầu bao gồm, cuối loại trừ; kiểm tra múi giờ. |
| **Thiếu giao dịch đến trước cutoff** | P103 nạp 01/12 nhưng bị loại vì lọc tháng theo ingested_at. | Dùng paid_at xác định tháng; ingested_at chỉ làm điều kiện as-of. |
| **Giao dịch đến muộn sau cutoff** | P105 bị đưa vào lần chốt 02/12 khi tái chạy. | Giữ nguyên cutoff trong bản đã chốt; nếu điều chỉnh, tạo phiên bản restatement. |
| **Bản nạp lặp** | P102 xuất hiện hai lần, tổng tăng thêm 250.000 VND. | Kiểm tra trùng payment_id và các thuộc tính nghiệp vụ trước khi khử. |
| **Cùng khóa nhưng dữ liệu mâu thuẫn** | P102 có hai số tiền hoặc hai order_id khác nhau. | Đánh dấu xung đột và chặn công bố; không tự lấy dòng đầu. |
| **Sai grain khi JOIN** | Một payment_id nhân thành nhiều dòng khi nối nhiều item. | Tổng hợp theo payment_id trước hoặc sau JOIN theo nguyên tắc hạt đích; kiểm tra khóa và tổng. |
| **Control tính từ cùng nguồn** | Truy vấn tự cộng lại bảng vừa báo cáo và gọi là đối chứng. | Lấy control từ nguồn/đường kiểm soát độc lập, cùng định nghĩa và cutoff. |
| **Khác định nghĩa giữa hai hệ thống** | SQL tính SUCCESS, control tính SETTLED; phát sinh chênh lệch. | Làm rõ và chuẩn hóa hợp đồng, không chỉnh số để “khớp”. |
| **Tháng không có dòng** | Kết quả 0 nhưng pipeline nạp lỗi. | Kiểm tra trạng thái hoàn tất nguồn; không đồng nhất rỗng với 0. |
| **Source bị cập nhật tại chỗ** | Tái chạy cutoff cũ nhưng ra số khác. | Dùng snapshot/history bất biến hoặc công bố hạn chế tái lập và điều chỉnh phiên bản. |

### 9.1. Nguyên tắc phân tích khi tổng chênh

Nếu **payment_count** không khớp nhưng **paid_amount_vnd** khớp, cần tìm chênh lệch khóa hoặc giao dịch có số tiền bù trừ. Nếu **số thanh toán khớp** nhưng **tổng tiền lệch**, kiểm tra sai đơn vị, giá trị cập nhật, hoàn tiền, loại tiền, tiền âm và chính sách làm tròn. Nếu **cả hai đều lệch**, bắt đầu từ kiểm tra mốc thời gian, trạng thái nguồn, khóa và độ bao phủ.

Không nên chỉ thay đổi WHERE cho đến khi hai tổng khớp. Cần phân biệt **lỗi nguồn, lỗi định nghĩa, lỗi thời điểm và lỗi truy vấn**, ghi lại giả thuyết, kiểm tra và kết luận dựa trên bằng chứng.

## 10. Kiểm tra hồi quy cho các kỳ đặc biệt

Một truy vấn chạy đúng trên tháng 11 chưa chắc đúng cho mọi tháng. Trước khi vận hành định kỳ, nên thiết kế các ca thử:

1. **Tháng ngắn và năm nhuận:** tháng 02/2028 có 29 ngày, không hardcode 30/31 ngày.
2. **Chuyển năm:** kỳ 12/2026 có biên cuối 01/01/2027.
3. **Giao dịch đúng biên:** tại 00:00 ngày đầu kỳ được tính; đúng 00:00 tháng sau không được tính.
4. **Nạp trễ:** paid_at trong kỳ nhưng ingested_at sau cutoff không xuất hiện trong báo cáo cũ.
5. **Retry hoàn toàn giống nhau:** hai nguồn dòng cùng payment_id không tạo hai thanh toán.
6. **Xung đột khóa:** cùng payment_id có thông tin nghiệp vụ khác nhau phải chặn.
7. **Không có giao dịch:** chỉ công bố số 0 khi nguồn kỳ và đối chứng đều hoàn tất.
8. **Thiếu hoặc chưa duyệt đối chứng:** dù tổng tiền có số, release_status phải BLOCK.
9. **Báo cáo theo kênh/thiết bị:** tổng phân khúc cộng lại bằng tổng tháng và không nhân đôi thanh toán do quan hệ nhiều–nhiều.
10. **Rerun cutoff cũ:** cho cùng SQL version và snapshot bất biến, kết quả phải giống bản đã chốt.

Trong môi trường có nhiều nguồn tiền tệ, nên thêm ca thử **đổi đơn vị, tỷ giá và quy tắc làm tròn**. Với chỉ số doanh thu thuần, còn phải bổ sung ca **hoàn tiền phát sinh sau kỳ** và chính sách hồi tố cụ thể.

## 11. Bài tập vận dụng

Dựa vào đúng **tám dòng giả định và tổng đối chứng ở mục 4**, hãy tự giải trước khi xem phần tự đối chiếu.

1. Xác định bộ ba **period_start, period_end_exclusive, cutoff_at** của báo cáo tháng 11/2026 và giải thích vì sao không được dùng ngày 30/11 00:00 làm biên cuối.
2. Liệt kê những dòng **SUCCESS trong kỳ** đã được nạp **trước hoặc đúng cutoff**. Số dòng thô là bao nhiêu? Có bao nhiêu payment_id duy nhất?
3. Tính **tổng tiền thô** chưa khử trùng và **tổng tiền sau khi khử bản nạp lặp**. Bản nào gây chênh lệch?
4. P103 phát sinh cuối tháng 11 nhưng nạp lúc 01:00 ngày 01/12. Theo quy tắc này, có được đưa vào báo cáo tháng 11 chốt ngày 02/12 không? Vì sao?
5. P105 phát sinh tháng 11 nhưng nạp ngày 03/12. Điều gì xảy ra nếu lần tái chạy dùng cutoff 04/12 thay vì 02/12, trong khi control vẫn là bản chốt 02/12?
6. Nếu dữ liệu nguồn có **cùng payment_id P102 với amount_vnd = 260.000** thay vì 250.000 ở một bản sao, nên chọn bản đầu, bản cuối hay dừng phê duyệt?
7. Nếu SQL cho ra **3 thanh toán, 500.000 VND** nhưng bản đối chứng vẫn ở trạng thái **DRAFT**, có được coi là báo cáo đã nghiệm thu không?
8. Nêu ít nhất **năm thành phần** phải bàn giao để nhóm khác chạy lại một kỳ và kiểm tra số liệu, không chỉ nhận một ảnh chụp dashboard.
9. Phân biệt **tổng tiền thanh toán thành công** với **doanh thu thuần** và lý do báo cáo này chưa chứng minh một chương trình marketing đã tạo ra kết quả.

### Tự đối chiếu

1. **period_start = 2026-11-01**, **period_end_exclusive = 2026-12-01**, **cutoff_at = 2026-12-02 09:00:00+07**. Ngày 30/11 00:00 chỉ là **đầu ngày 30**, không bao trọn ngày cuối tháng.
2. Các dòng nguồn **1, 2, 3, 4** là SUCCESS, thuộc tháng 11 và đã nạp trước cutoff. Có **4 dòng thô** nhưng chỉ **3 payment_id**: P101, P102, P103.
3. Tổng thô = **100.000 + 250.000 + 250.000 + 150.000 = 750.000 VND**. Sau khử bản nạp lặp P102 ở dòng 3 còn **500.000 VND**, khớp đối chứng.
4. **Có.** Kỳ được xác định theo **paid_at**, còn **ingested_at 01/12 01:00** vẫn trước cutoff ngày 02/12 09:00.
5. Nếu cutoff cho phép nhận P105 và nguồn đã được nạp, chỉ số trở thành **4 thanh toán, 800.000 VND**. Với đối chứng cũ **3 và 500.000**, chênh lệch là **+1 thanh toán, +300.000 VND**; cần đối chứng lại ở cutoff mới và tạo bản điều chỉnh được phê duyệt thay vì ghi đè kỳ chốt cũ.
6. **Dừng phê duyệt và điều tra xung đột cùng payment_id**, đối chiếu hệ thống có thẩm quyền và phiên bản sự kiện; không chọn bản đầu/cuối theo cảm tính.
7. **Không.** Dù hai tổng tình cờ trùng, nguồn đối chứng chưa **APPROVED** thì báo cáo phải **BLOCK/chờ phê duyệt** theo quy tắc.
8. Ví dụ: **định nghĩa KPI**, **SQL version**, **kỳ và cutoff**, **múi giờ**, **snapshot/run_id**, **nguồn/khóa**, **đối chứng cùng kỳ**, **kết quả chênh lệch**, **quy tắc PASS/BLOCK**, **người phê duyệt** và **hướng dẫn tái chạy**.
9. Tổng tiền thanh toán **SUCCESS** chưa xét hoàn tiền, chi phí, chính sách ghi nhận và quyết toán nên **không tự đồng nghĩa doanh thu thuần**. Báo cáo mô tả giá trị theo kỳ; muốn khẳng định marketing tạo tác động phải thiết kế so sánh phù hợp, kiểm soát biến gây nhiễu và xem thêm các chỉ số bảo vệ.

## Ghi nhớ

Một báo cáo SQL theo tháng đáng tin phải **định nghĩa đúng chỉ số và grain**, **khóa kỳ bằng tham số thời gian có múi giờ**, **tái lập được trạng thái dữ liệu tại mốc chốt** và **đối chiếu được với tổng kiểm soát độc lập**. Kiểm tra không chỉ là thấy tổng số “hợp lý”: cần đối soát cả số lượng lẫn số tiền, phát hiện bản sao, khóa xung đột, giao dịch đến muộn và trạng thái hoàn tất nguồn. Bàn giao đầy đủ **tham số, phiên bản SQL, kết quả kiểm tra, tổng đối chứng, quyết định phát hành và trách nhiệm tái chạy** giúp người khác sử dụng số liệu như một đầu vào phân tích kinh doanh có căn cứ, thay vì một con số khó kiểm chứng.
