# Dùng bảng lịch để phân biệt ngày không bán hàng với ngày chưa nhận dữ liệu

## 1. Vì sao ngày không có dòng dữ liệu chưa chắc là ngày không bán hàng?

Trong **Data Analytics**, một truy vấn tổng doanh thu theo ngày thường bắt đầu từ bảng đơn hàng. Nếu một ngày không có bản ghi đơn, truy vấn có thể **không trả về dòng nào** cho ngày ấy. Nhưng có ít nhất ba khả năng khác nhau:

1. **Ngày có hoạt động kinh doanh, dữ liệu đã được xác nhận đầy đủ và không phát sinh đơn thành công:** doanh thu thực sự bằng **0** theo phạm vi KPI.
2. **Ngày có hoạt động kinh doanh nhưng dữ liệu chưa đến, đang nạp hoặc nạp lỗi:** doanh thu **chưa biết**, không được kết luận là 0.
3. **Ngày không được lên lịch kinh doanh** (đóng cửa, dừng hoạt động theo kế hoạch): không có kỳ vọng phát sinh đơn qua kênh đang đo; cần gắn trạng thái **không áp dụng/không kinh doanh** thay vì coi đó là ngày bán hàng có doanh thu 0.

Đây là khác biệt giữa **giá trị bằng 0** và **không có bằng chứng để xác định giá trị**. Việc tùy tiện thay ngày thiếu dữ liệu bằng 0 có thể tạo ra một đợt “sụt doanh thu” giả, làm sai trung bình/ngày, kiểm định giả thuyết, phát hiện bất thường, phân khúc và dự báo.

**Bảng lịch (calendar table/date dimension/date spine)** cung cấp một dòng cho **mỗi ngày cần xem xét**, kể cả ngày không có dòng đơn. Khi kết hợp bảng lịch với **thông tin xác nhận độ đầy đủ của dữ liệu** (load audit, manifest, watermark, đối soát nguồn), SQL mới có cơ sở phân biệt các trường hợp trên.

Sau bài này, bạn có thể thiết kế bảng lịch, xác lập hợp đồng KPI và thời hạn nhận dữ liệu, viết SQL PostgreSQL đầy đủ để nhận diện ngày bán hàng bằng 0 so với ngày chưa có dữ liệu, rồi kiểm tra tác động của các trạng thái đó lên báo cáo và quyết định kinh doanh.

## 2. Vì sao GROUP BY trên bảng đơn hàng có thể gây hiểu nhầm?

Giả sử bảng fact_orders lưu **một dòng cho mỗi đơn thành công**, với các trường sale_date, order_id và amount_vnd. Truy vấn thường gặp:

~~~sql
SELECT sale_date,
       COUNT(*) AS so_don,
       SUM(amount_vnd) AS doanh_thu_vnd
FROM fact_orders
WHERE sale_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-08'
GROUP BY sale_date
ORDER BY sale_date;
~~~

Truy vấn này chỉ tạo nhóm **cho những ngày có bản ghi trong fact_orders**. Ngày 02/12 có thể vắng mặt vì hoàn toàn không có đơn; ngày 05/12 có thể vắng mặt vì pipeline chưa nạp. **Kết quả GROUP BY không có khả năng tự phân biệt hai tình huống.**

Một cách xử lý phổ biến nhưng thiếu an toàn là tạo đủ ngày bằng bảng lịch rồi viết:

~~~sql
-- Chỉ minh họa lỗi thường gặp khi chưa có tín hiệu độ đầy đủ.
SELECT c.sale_date,
       COALESCE(f.doanh_thu_vnd, 0) AS doanh_thu_vnd
FROM dim_calendar AS c
LEFT JOIN (
    SELECT sale_date, SUM(amount_vnd) AS doanh_thu_vnd
    FROM fact_orders
    GROUP BY sale_date
) AS f ON f.sale_date = c.sale_date;
~~~

Lệnh COALESCE ở đây biến **mọi ngày không có tổng doanh thu** thành 0, kể cả ngày không nạp dữ liệu. Kỹ thuật LEFT JOIN là cần thiết để giữ đủ ngày, nhưng **không thể dùng riêng nó để kết luận ngày vắng đơn là ngày 0 doanh thu**.

Chú ý thêm: ngay cả khi bảng đơn có vài dòng, dữ liệu của ngày đó vẫn có thể **chưa đầy đủ**. Sự hiện diện của đơn hàng không chứng minh pipeline đã nhận hết tất cả đơn.

## 3. Ba thành phần dữ liệu cần kết nối

### 3.1. Bảng lịch: những ngày đáng lẽ phải được quan sát

Một bảng lịch hoặc dãy ngày được sinh từ SQL cần có ít nhất:

| Trường | Ý nghĩa |
| --- | --- |
| sale_date | Ngày báo cáo theo múi giờ nghiệp vụ |
| is_selling_day | Trong phạm vi kênh/thị trường đang xét, ngày đó có lịch hoạt động không? |
| expected_load_deadline | Hạn cuối kỳ vọng nhận đủ dữ liệu của ngày đó |
| market/channel, nếu cần | Lịch bán và hạn dữ liệu có thể khác nhau theo thị trường hoặc kênh |
| is_holiday/closure_reason, nếu cần | Giải thích ngày nghỉ, ngừng bán hoặc hoạt động đặc biệt |

**Lưu ý:** “Chủ nhật” không tự động là ngày nghỉ bán của mọi dịch vụ số. Định nghĩa is_selling_day phải đến từ **lịch vận hành đã được xác nhận**, không suy trực tiếp từ thứ trong tuần nếu điều đó không đúng nghiệp vụ.

### 3.2. Bảng xác nhận nạp dữ liệu: mức độ hoàn chỉnh có bằng chứng

Bảng load_audit ghi **một bản ghi cho mỗi ngày nguồn và mỗi nguồn/kênh bắt buộc**. Ví dụ đơn giản cho một nguồn:

| sale_date | load_state | completed_at | Diễn giải |
| --- | --- | --- | --- |
| 01/12 | COMPLETE | 02/12 07:10 | Dữ liệu ngày 01/12 đã được nhận và kiểm tra |
| 02/12 | COMPLETE | 03/12 07:05 | Đã xác nhận nhận đủ dữ liệu **dù số đơn bằng 0** |
| 04/12 | PARTIAL | — | Đã thấy một phần dữ liệu, chưa xác nhận đầy đủ |
| 05/12 | *Không có dòng* | — | Không có xác nhận nạp; cần đối chiếu với thời hạn |

**COMPLETE phải có ý nghĩa kỹ thuật cụ thể:** nguồn đã chốt hoặc cung cấp dấu hiệu hoàn tất, pipeline nhận đủ phần dữ liệu bắt buộc, các phép kiểm tra chất lượng/đối soát đạt và cập nhật thành công theo định nghĩa. Nếu chỉ ghi COMPLETE khi “job chạy xong” dù job không đọc được dữ liệu nguồn, dấu này **không chứng minh** ngày không có đơn là ngày doanh thu 0.

Nếu có nhiều hệ thống bắt buộc (đơn hàng, thanh toán, hoàn tiền...), cần lập trạng thái **theo từng nguồn**, rồi xác nhận đủ dữ liệu cho **KPI cụ thể**. Ví dụ, đếm booking confirmed có thể dùng nguồn booking; còn **doanh thu thuần** đòi hỏi đối soát thanh toán, hoàn tiền và điều chỉnh.

### 3.3. Bảng sự kiện/giao dịch: giá trị kinh doanh cần đo

Ví dụ fact_orders chứa một dòng trên **order_id thành công duy nhất** với sale_date và amount_vnd không âm, đã loại giao dịch thử. Đây là giả định **của bài học**. Trong hệ thống thật, phải kiểm tra grain, khóa duy nhất, hủy/hoàn, ghi nhận doanh thu và sự thay đổi trạng thái trước khi dùng SUM hay COUNT.

Khi tổng hợp theo ngày, chỉ số cần xác định rõ:

\[
\text{Số đơn}_d = \#\{\text{order_id thành công, hợp lệ thuộc ngày }d\},
\]

\[
\text{Giá trị đơn gộp}_d = \sum_{\text{đơn hợp lệ thuộc ngày }d}\text{amount\_vnd}.
\]

Trong bài, amount_vnd là **giá trị đơn hàng gộp**. Đây **không mặc nhiên là doanh thu thuần ghi nhận kế toán**; nếu phân tích doanh thu thuần, cần bổ sung các nguồn và quy tắc nghiệp vụ liên quan.

## 4. Mô hình trạng thái ngày: giá trị hay độ sẵn sàng?

Nên tách hai câu hỏi:

1. **Ngày đó có kỳ vọng phát sinh hoạt động kinh doanh không?** Dựa trên lịch vận hành.
2. **Đã có đủ bằng chứng để công bố chỉ số của ngày chưa?** Dựa trên trạng thái nạp, thời hạn, đối soát và kiểm tra dữ liệu.

Một tập trạng thái gợi ý:

| Trạng thái | Ý nghĩa | Giá trị công bố |
| --- | --- | --- |
| **CO_DON** | Ngày có lịch bán, nguồn đã xác nhận COMPLETE, có ít nhất một đơn | Giá trị đo được |
| **KHONG_PHAT_SINH** | Ngày có lịch bán, nguồn đã xác nhận COMPLETE, không có đơn | **0** |
| **DANG_THIEU_DU_LIEU** | Có dữ liệu một phần, chưa xác nhận COMPLETE | **NULL/chưa biết** |
| **QUA_HAN_KHONG_CO_XAC_NHAN** | Đã quá hạn nạp, không có xác nhận COMPLETE | **NULL/chưa biết** |
| **CHUA_DEN_HAN** | Chưa tới mốc bắt buộc nhận đủ dữ liệu | **NULL/chưa chốt** |
| **KHONG_KINH_DOANH** | Ngày không hoạt động theo lịch đã xác nhận | **NULL/không áp dụng** trong KPI ngày bán |

Trạng thái về **độ sẵn sàng** và **giá trị kinh doanh** được quyết định theo thứ tự. Chỉ sau khi kiểm tra ngày có lịch bán **và** dữ liệu đã hoàn tất, mới phân loại CO_DON hoặc KHONG_PHAT_SINH.

~~~mermaid
flowchart TD
    A["Một ngày từ bảng lịch"] --> B{"Theo lịch có bán không?"}
    B -->|"Không"| C["KHONG_KINH_DOANH"]
    B -->|"Có"| D{"Dữ liệu đã xác nhận COMPLETE?"}
    D -->|"Có"| E{"Số đơn hợp lệ > 0?"}
    E -->|"Có"| F["CO_DON: công bố số đo"]
    E -->|"Không"| G["KHONG_PHAT_SINH: công bố 0"]
    D -->|"Không"| H{"Đến hạn nhận đủ chưa?"}
    H -->|"Chưa"| I["CHUA_DEN_HAN: chưa chốt"]
    H -->|"Rồi"| J{"Có một phần dữ liệu?"}
    J -->|"Có"| K["DANG_THIEU_DU_LIEU"]
    J -->|"Không hoặc chưa rõ"| L["QUA_HAN_KHONG_CO_XAC_NHAN"]
~~~

**NULL khác 0:** 0 là một kết quả đo đã được xác minh. NULL ở đây biểu thị chưa có cơ sở công bố hoặc không áp dụng; cần giữ thêm trạng thái để phân biệt hai lý do khác nhau. Khi đưa lên dashboard, nhãn hiển thị nên là “Chưa nhận đủ dữ liệu”, “Chưa tới hạn” hoặc “Không kinh doanh”, thay vì biến tất cả thành ô trống không có chú giải.

## 5. Ví dụ xuyên suốt: tám ngày của nền tảng đặt thuê

Tình huống dưới đây dùng **số liệu giả định**, không phải dữ liệu thực của doanh nghiệp. Nhóm vận hành theo dõi số đơn đặt thuê thành công và giá trị đơn gộp trong **múi giờ Asia/Ho_Chi_Minh (UTC+07:00)**.

**Quy ước trong ví dụ:**

- Các ngày từ 01/12 đến 08/12/2026 đều theo lịch bán, **trừ ngày 06/12 tạm ngừng kênh được phân tích**.
- Mỗi ngày có lịch bán phải được nạp và xác nhận đầy đủ **trước 08:00 sáng ngày kế tiếp theo giờ Việt Nam (D+1 08:00)**.
- Báo cáo được xem tại thời điểm **08/12/2026 10:00 UTC+07:00**. Ngày 08/12 chưa hết và chưa tới hạn nạp cuối cùng.
- Ngày có xác nhận COMPLETE đã trải qua các kiểm tra chất lượng và đối soát cần thiết cho metric **đơn thành công** trong tình huống học tập.
- Ngày 04/12 chỉ có một phần bản ghi đã nhận; con số tạm này không được công bố như chỉ số cuối cùng.

### Đơn hàng thô đã chuẩn hóa

| Ngày phát sinh đơn | Order ID | Giá trị đơn gộp (VND) | Trạng thái nguồn |
| --- | --- | ---: | --- |
| 01/12 | O001 | 200.000 | Đơn hợp lệ |
| 01/12 | O002 | 150.000 | Đơn hợp lệ |
| 01/12 | O003 | 100.000 | Đơn hợp lệ |
| 03/12 | O004 | 200.000 | Đơn hợp lệ |
| 03/12 | O005 | 120.000 | Đơn hợp lệ |
| 04/12 | O006 | 90.000 | **Mới quan sát được một phần ngày** |
| 07/12 | O007 | 150.000 | Đơn hợp lệ |

Ngày 02/12 không có dòng đơn nhưng đã có xác nhận dữ liệu **COMPLETE**. Ngày 05/12 không có dòng đơn **và cũng không có xác nhận nạp**. Hai ngày cùng không có dòng trong fact_orders nhưng **không thể diễn giải giống nhau**.

### Kết quả đúng theo lịch và độ sẵn sàng

| Ngày | Lịch bán | Xác nhận dữ liệu | Trạng thái hiển thị | Số đơn công bố | Giá trị công bố (VND) |
| --- | --- | --- | --- | ---: | ---: |
| 01/12 | Có | COMPLETE | CO_DON | **3** | **450.000** |
| 02/12 | Có | COMPLETE | KHONG_PHAT_SINH | **0** | **0** |
| 03/12 | Có | COMPLETE | CO_DON | **2** | **320.000** |
| 04/12 | Có | PARTIAL | DANG_THIEU_DU_LIEU | *Chưa biết* | *Chưa biết* |
| 05/12 | Có | Không có | QUA_HAN_KHONG_CO_XAC_NHAN | *Chưa biết* | *Chưa biết* |
| 06/12 | Không | Không kỳ vọng | KHONG_KINH_DOANH | *Không áp dụng* | *Không áp dụng* |
| 07/12 | Có | COMPLETE | CO_DON | **1** | **150.000** |
| 08/12 | Có | Chưa tới hạn | CHUA_DEN_HAN | *Chưa chốt* | *Chưa chốt* |

**Điểm mấu chốt:** chỉ ngày **02/12** được ghi nhận là ngày có lịch kinh doanh nhưng không phát sinh đơn. Ngày 05/12 **chưa thể** ghi doanh thu 0, ngay cả khi chưa thấy order nào. Ngày 04/12 cũng không được xuất doanh thu 90.000 VND làm số cuối cùng, vì có thể còn đơn chưa tới.

Tổng đơn từ **bốn ngày đã xác minh** (01, 02, 03 và 07/12) là \(3+0+2+1=6\); tổng giá trị gộp tương ứng là **920.000 VND**. Đây là **tổng con của những ngày đã đủ dữ liệu**, **không phải** tổng đã được xác nhận cho cả giai đoạn 01–07/12 vì ngày 04 và 05 còn chưa biết.

## 6. SQL PostgreSQL tự chứa: tạo bảng lịch và phân loại từng ngày

Truy vấn dưới đây sử dụng CTE và dữ liệu giả định ngay trong mã, có thể chạy trên **PostgreSQL** mà không cần tạo bảng thật. Khi áp dụng vào hệ thống, thay ba CTE nguồn bằng bảng dim_calendar, load_audit và fact_orders có hợp đồng dữ liệu phù hợp.

~~~sql
WITH
params AS (
    SELECT TIMESTAMPTZ '2026-12-08 10:00:00+07' AS as_of_ts
),

-- Mỗi ngày trong phạm vi được xem xét đều có một dòng lịch.
calendar AS (
    SELECT
        gs.d::date AS sale_date,
        (gs.d::date <> DATE '2026-12-06') AS is_selling_day,
        (
            ((gs.d::date + 1)::timestamp + INTERVAL '8 hours')
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        ) AS expected_load_deadline
    FROM generate_series(
        DATE '2026-12-01',
        DATE '2026-12-08',
        INTERVAL '1 day'
    ) AS gs(d)
),

-- COMPLETE chỉ được ghi sau khi nhận và đối soát đủ dữ liệu.
-- Ngày 05/12 không có manifest; 06/12 là ngày ngừng bán.
load_audit(sale_date, load_state, completed_at) AS (
    VALUES
        (DATE '2026-12-01', 'COMPLETE',
         TIMESTAMPTZ '2026-12-02 07:10:00+07'),
        (DATE '2026-12-02', 'COMPLETE',
         TIMESTAMPTZ '2026-12-03 07:05:00+07'),
        (DATE '2026-12-03', 'COMPLETE',
         TIMESTAMPTZ '2026-12-04 07:15:00+07'),
        (DATE '2026-12-04', 'PARTIAL',
         NULL::timestamptz),
        (DATE '2026-12-07', 'COMPLETE',
         TIMESTAMPTZ '2026-12-08 07:20:00+07')
),

-- Ví dụ mỗi order_id đã duy nhất và đại diện một đơn hợp lệ.
orders(order_id, sale_date, amount_vnd) AS (
    VALUES
        ('O001', DATE '2026-12-01', 200000),
        ('O002', DATE '2026-12-01', 150000),
        ('O003', DATE '2026-12-01', 100000),
        ('O004', DATE '2026-12-03', 200000),
        ('O005', DATE '2026-12-03', 120000),
        ('O006', DATE '2026-12-04',  90000),
        ('O007', DATE '2026-12-07', 150000)
),

-- Chỉ tổng hợp giá trị quan sát, chưa khẳng định dữ liệu đã đủ.
orders_daily AS (
    SELECT
        sale_date,
        COUNT(*) AS observed_order_count,
        SUM(amount_vnd) AS observed_amount_vnd
    FROM orders
    GROUP BY sale_date
),

classified AS (
    SELECT
        c.sale_date,
        c.is_selling_day,
        a.load_state,
        COALESCE(o.observed_order_count, 0) AS observed_order_count,
        COALESCE(o.observed_amount_vnd, 0) AS observed_amount_vnd,
        CASE
            WHEN NOT c.is_selling_day
                THEN 'KHONG_KINH_DOANH'
            WHEN a.load_state = 'COMPLETE'
                 AND a.completed_at <= p.as_of_ts
                THEN CASE
                    WHEN COALESCE(o.observed_order_count, 0) > 0
                        THEN 'CO_DON'
                    ELSE 'KHONG_PHAT_SINH'
                END
            WHEN p.as_of_ts < c.expected_load_deadline
                THEN 'CHUA_DEN_HAN'
            WHEN a.load_state = 'PARTIAL'
                THEN 'DANG_THIEU_DU_LIEU'
            ELSE 'QUA_HAN_KHONG_CO_XAC_NHAN'
        END AS day_status
    FROM calendar AS c
    CROSS JOIN params AS p
    LEFT JOIN load_audit AS a
        ON a.sale_date = c.sale_date
    LEFT JOIN orders_daily AS o
        ON o.sale_date = c.sale_date
)

SELECT
    sale_date,
    day_status,
    CASE WHEN day_status IN ('CO_DON', 'KHONG_PHAT_SINH')
         THEN observed_order_count
         ELSE NULL
    END AS published_order_count,
    CASE WHEN day_status IN ('CO_DON', 'KHONG_PHAT_SINH')
         THEN observed_amount_vnd
         ELSE NULL
    END AS published_amount_vnd
FROM classified
ORDER BY sale_date;
~~~

### Đọc kết quả SQL

Kết quả gồm đủ **8 ngày**, kể cả những ngày không xuất hiện trong bảng orders. Hai trường published_order_count và published_amount_vnd nhận giá trị:

| sale_date | day_status | published_order_count | published_amount_vnd |
| --- | --- | ---: | ---: |
| 2026-12-01 | CO_DON | 3 | 450000 |
| 2026-12-02 | KHONG_PHAT_SINH | 0 | 0 |
| 2026-12-03 | CO_DON | 2 | 320000 |
| 2026-12-04 | DANG_THIEU_DU_LIEU | NULL | NULL |
| 2026-12-05 | QUA_HAN_KHONG_CO_XAC_NHAN | NULL | NULL |
| 2026-12-06 | KHONG_KINH_DOANH | NULL | NULL |
| 2026-12-07 | CO_DON | 1 | 150000 |
| 2026-12-08 | CHUA_DEN_HAN | NULL | NULL |

**Cách hoạt động:**

- **calendar là bảng đứng bên trái** của phép LEFT JOIN: ngày không có đơn hoặc không có audit vẫn xuất hiện.
- **orders_daily** tổng hợp theo ngày đúng grain, không nhân bản do JOIN vào các bảng có nhiều dòng/ngày.
- **load_audit** quyết định độ hoàn chỉnh; ngày 02/12 có COMPLETE nhưng không có đơn, nên COALESCE đưa số đơn và giá trị **về 0 một cách hợp lệ**.
- **CASE gắn trạng thái trước khi công bố**. Dù đã thấy O006 ngày 04/12, giá trị cuối cùng vẫn NULL vì PARTIAL.
- **expected_load_deadline** được tính bằng giờ địa phương qua AT TIME ZONE, tránh phụ thuộc vào múi giờ ngầm của session SQL.
- Ngày 06/12 được ghi nhận không bán theo bảng lịch trước khi xem tình trạng nạp.

**Giới hạn minh họa:** nếu hệ thống sai khi đánh dấu COMPLETE hoặc việc nạp dữ liệu có thể đến muộn sau khi đánh dấu, truy vấn vẫn có thể ghi sai ngày không đơn thành 0. Trạng thái COMPLETE chỉ đáng tin sau khi có **kiểm tra số lượng, độ đầy đủ, quy tắc khử trùng lặp, watermark, đối soát nguồn và chính sách backfill**.

## 7. Chọn “đã hoàn tất” bằng nguồn bằng chứng nào?

Không thể suy ra đủ dữ liệu chỉ từ COUNT(order_id) > 0, kích thước file lớn hơn 0 hoặc job ETL có trạng thái “success”.

Những bằng chứng thường dùng:

| Cơ chế | Cách xác nhận | Rủi ro cần xem |
| --- | --- | --- |
| **Manifest/chốt nguồn** | Hệ thống nguồn công bố partition ngày d đã hoàn tất | Bản chốt có bao gồm dữ liệu đến muộn và các kênh ngoại lệ không? |
| **Đối soát số lượng hoặc tổng tiền** | Số đơn/giá trị giữa nguồn chuẩn và mart khớp trong cùng phạm vi | Hai nguồn có cùng định nghĩa trạng thái, timezone và hoàn tiền không? |
| **Watermark sự kiện** | Nguồn cam kết đã xử lý event_time đến ít nhất mốc cần thiết | Watermark phản ánh thời gian sự kiện hay thời gian nhận? Có giới hạn late arrivals? |
| **Theo dõi pipeline** | Các bước ingestion, transform, quality check đều PASS | Job PASS không luôn có nghĩa nguồn gửi đủ bản ghi |
| **Chính sách sửa lịch sử** | Khi nguồn backfill, trạng thái và KPI được tính lại có phiên bản | Dashboard có thông báo về số liệu lịch sử thay đổi không? |

Trong thực tế, **nguồn đơn hàng không phát sinh** vẫn cần một manifest hoàn tất hoặc xác nhận số lượng bằng 0. Nếu nguồn chỉ gửi tệp khi có doanh số và không có cơ chế thông báo kết thúc ngày, việc vắng tệp **không đủ để kết luận** ngày có 0 đơn.

**Quy tắc hữu ích:** chỉ đánh dấu COMPLETE khi **tất cả nguồn bắt buộc cho metric** đạt điều kiện. Một nguồn hoàn tất không chứng minh toàn bộ dữ liệu của ngày đã đủ nếu KPI còn phụ thuộc các nguồn khác.

### Các loại độ trễ cần phân biệt

- **Độ trễ thu thập (ingestion latency):** từ lúc nghiệp vụ xảy ra đến lúc sự kiện vào kho.
- **Độ trễ xử lý:** từ lúc nhận tới lúc mart/KPI sẵn sàng.
- **Độ trễ kết quả nghiệp vụ:** checkout bắt đầu hôm nay nhưng đơn có thể xác nhận ngày mai.
- **Độ trễ đối soát:** nhà cung cấp thanh toán hoặc bộ phận vận hành gửi bản chốt sau giao dịch.

Với KPI “checkout xác nhận trong 24 giờ”, một cohort bắt đầu ngày d cần có **đủ 24 giờ theo dõi từ checkout cuối cùng**, cộng thời gian nạp có kiểm soát. Không thể áp dụng hạn D+1 08:00 trong ví dụ doanh số bán tức thời cho mọi KPI nếu chỉ số cần cửa sổ kết quả kéo dài qua ngày tiếp theo.

## 8. Tách trạng thái “chưa tới hạn” khỏi “quá hạn thiếu dữ liệu”

Ngay tại 08/12 10:00:

- Ngày **08/12** chưa tới hạn hoàn tất vì hạn là **09/12 08:00**. Không nên phát cảnh báo pipeline lỗi chỉ vì chưa có đủ dữ liệu ngày đang diễn ra.
- Ngày **05/12** đã quá hạn là **06/12 08:00** mà chưa có xác nhận. Đây là sự cố cần điều tra hoặc yêu cầu đối soát.
- Ngày **04/12** đã quá hạn và chỉ ở trạng thái PARTIAL: không được hiển thị “doanh thu chốt” dù có dòng order.

Khi thực hiện giám sát theo thời gian thực, ngày đang mở có thể có **giá trị sơ bộ (provisional)**. Hãy lưu nó trong trường **riêng** như observed_amount_vnd/provisional_amount_vnd, gắn nhãn “chưa chốt” và tránh cộng vào chuỗi đã hoàn tất. Không nên trộn hai loại giá trị trong cùng một cột không có cờ chất lượng.

Nếu phát hiện bản ghi đến muộn hoặc lịch nạp đổi do sự cố, cần **điều chỉnh độ sẵn sàng có dấu vết**, không âm thầm viết lại giá trị đã công bố. Dashboard và báo cáo cần ghi thời điểm làm mới, ngày đã chốt và phạm vi có thể bị tính lại.

## 9. Tác động của ngày chưa biết lên tổng, trung bình và dự báo

Sử dụng các kết quả từ ví dụ:

| Khái niệm | Giá trị | Cách diễn giải |
| --- | ---: | --- |
| Ngày có lịch bán và đã quá hạn trong 01–07/12 | 6 ngày | 01, 02, 03, 04, 05, 07/12 |
| Ngày đã xác nhận COMPLETE | 4 ngày | 01, 02, 03, 07/12 |
| Tỷ lệ phủ dữ liệu trong tập trên | 4/6 = **66,67%** | Chưa đủ để chốt tổng cho cả giai đoạn |
| Ngày bán đã hoàn tất nhưng không phát sinh đơn | 1 ngày | 02/12 |
| Tổng giá trị từ ngày COMPLETE | **920.000 VND** | Tổng con đã xác minh, thiếu ngày 04 và 05 |
| Giá trị trung bình trên **ngày COMPLETE** | **230.000 VND/ngày** | Không phải trung bình của cả sáu ngày có lịch bán |

Nếu sử dụng COALESCE để ép hai ngày 04 và 05 thành 0, báo cáo sẽ tính tổng **920.000 VND** cho cả kỳ như thể không có đơn ngày 04/05, dù đã thấy tối thiểu một đơn 90.000 VND trong ngày 04. Đây là **một kết luận sai** vì bỏ qua dấu hiệu dữ liệu chưa hoàn tất.

Ngược lại, nếu chỉ lấy ngày **có đơn** (01, 03, 07), tính bình quân sẽ thành \(920.000/3\approx306.667\) VND/ngày, bỏ qua ngày 02 đã hoàn tất nhưng không phát sinh. Việc **bỏ ngày 0 hợp lệ** cũng gây thiên lệch tăng.

Đối với phân tích xu hướng và dự báo:

- Giữ **ngày 0 thực sự** như một quan sát 0 nếu hoạt động kinh doanh mở và dữ liệu đã đầy đủ.
- Giữ **ngày thiếu dữ liệu** là missing/NULL cùng cờ tình trạng, cân nhắc sửa nguồn trước khi mô hình hóa; không biến thành 0 theo mặc định.
- Giữ **ngày không bán** với cờ đóng cửa hoặc loại khỏi bài toán chỉ số trên ngày bán; nếu dự báo cầu theo lịch, có thể dùng cờ ngày nghỉ làm biến giải thích.
- Trước khi kiểm định hoặc so sánh A/B, đảm bảo **mức thiếu dữ liệu tương đương và cách đo nhất quán** theo nhóm, thời gian và phiên bản sản phẩm.
- Nếu phải ước lượng giai đoạn thiếu, ghi rõ đó là **ước lượng có giả định và khoảng bất định**, không công bố như số đơn đã xác nhận.

Đừng tính **coverage** chỉ trên các ngày hoàn tất, vì như vậy lúc nào coverage cũng bằng 100%. Mẫu số phải là tập ngày **đáng lẽ đã được hoàn tất tại thời điểm xem**, trừ các ngày có lịch không bán.

## 10. Từ mô hình một nguồn sang nhiều nguồn và nhiều phân khúc

Trong doanh nghiệp, dữ liệu có thể đến từ nhiều kênh, thị trường hoặc pipeline. Chỉ có một load_audit theo ngày chung là chưa đủ khi các nguồn có SLA riêng.

Ví dụ:

| Ngày | Kênh | Kỳ vọng có dữ liệu? | Load state | Khả năng công bố |
| --- | --- | --- | --- | --- |
| 07/12 | Web | Có | COMPLETE | Có thể chốt số Web nếu đã đối soát |
| 07/12 | App | Có | PARTIAL | Số App chưa được chốt |
| 07/12 | Đối tác | Không, kênh nghỉ theo lịch | Không kỳ vọng | Không áp dụng |

Nếu KPI **toàn nền tảng** bao gồm Web và App, ngày 07/12 **chưa được công bố là hoàn chỉnh** khi App còn PARTIAL. Nếu chỉ phân tích **Web**, có thể dùng số Web đã xác minh, với tên chỉ số và phạm vi rõ ràng.

Khóa xác nhận phù hợp là **(sale_date, channel, market, source_name)** hoặc một tổ hợp khác đã xác định bởi kiến trúc nguồn. Khi gộp ở cấp toàn nền tảng, cần kiểm tra:

1. **Các nguồn bắt buộc** có đủ manifest/đối soát cho ngày và phạm vi đó không?
2. Phân khúc có **trùng đối tượng** hay không? Một đơn đặt thuê qua App rồi cập nhật trên Web không được đếm hai lần.
3. **Múi giờ** cho mỗi thị trường được quy định ra sao? Ngày địa phương có thể khác ngày UTC.
4. Nguồn có ghi nhận **đơn bị hủy/hoàn tiền** theo cùng quy tắc với metric không?
5. Các phiên bản dữ liệu có cùng **thời điểm chốt (as of)** để so sánh không?

Một bảng trạng thái ngày đáng tin cho dashboard nên gồm **ngày × phạm vi kinh doanh × loại metric**, trường is_expected, due_at, status, last_complete_at, source_version và lý do chưa hoàn tất. Trạng thái “không kinh doanh” của một thị trường không được dùng để xóa dữ liệu của thị trường vẫn hoạt động.

## 11. Những lỗi SQL phổ biến và cách phòng tránh

| Lỗi | Vì sao sai | Cách phòng tránh |
| --- | --- | --- |
| Chỉ GROUP BY bảng đơn | Ngày không có dòng sẽ biến mất | Tạo calendar spine rồi LEFT JOIN |
| COALESCE SUM(...) thành 0 cho mọi ngày | Biến cả ngày chưa nạp thành không bán | Chỉ COALESCE khi completeness đã được xác minh |
| Dựa vào có order để kết luận đủ dữ liệu | Một ngày PARTIAL vẫn có vài order | Dùng manifest, watermark, đối soát và quality gate |
| Dựa vào job SUCCESS mà không kiểm tra nguồn | Job có thể xử lý tệp rỗng hoặc thiếu partition | Định nghĩa COMPLETE gắn với nguồn và kiểm tra nội dung |
| Dùng INNER JOIN từ lịch sang audit | Ngày không audit bị loại khỏi báo cáo | LEFT JOIN để vẫn nhìn thấy ngày chậm/missing |
| Dùng WHERE a.load_state = 'COMPLETE' sau LEFT JOIN | Bộ lọc WHERE làm mất những ngày không audit | Phân loại trạng thái bằng CASE, giữ dòng lịch |
| Chỉ xem ngày có doanh số | Bỏ ngày 0 có thật, tăng bình quân giả | Giữ mọi ngày đã chốt, bao gồm ngày 0 |
| Xem mọi Chủ nhật là ngừng bán | Không đúng lịch thực tế của một số sản phẩm số | Dùng lịch vận hành có người sở hữu |
| Dùng ngày UTC thay ngày kinh doanh địa phương | Giao dịch gần nửa đêm bị gán sai ngày | Chuyển timestamp theo timezone trước khi lấy ngày |
| JOIN fact đơn với nhiều bản ghi audit/ngày | Nhân dòng, có thể làm phồng COUNT và SUM | Chuẩn hóa audit về một dòng mỗi ngày/phạm vi trước khi JOIN |
| Không kiểm tra retry hoặc order_id trùng | Đếm một đơn nhiều lần | Xác lập grain, khóa duy nhất và đối soát |
| Coi ngày đã chốt là bất biến vĩnh viễn | Backfill có thể sửa số liệu | Lưu snapshot, version và lịch sử điều chỉnh |

### Cách chuyển ngày từ timestamp sang ngày kinh doanh

Khi nguồn lưu thời điểm dưới dạng PostgreSQL TIMESTAMPTZ, ngày kinh doanh theo giờ Việt Nam có thể lấy bằng:

~~~sql
SELECT (ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS sale_date
FROM source_orders;
~~~

Áp dụng cùng quy tắc cho ngày trong lịch, đơn hàng và audit. Tránh giả định ngày được tính theo timezone mặc định của session SQL, đặc biệt khi pipeline có thể chạy trên máy chủ ở múi giờ khác.

## 12. Đối soát và kiểm thử pipeline trước khi công bố

Các điều kiện kiểm tra tối thiểu:

1. **Một ngày có đúng một dòng lịch trong mỗi phạm vi**; không có ngày thiếu hoặc trùng trong khoảng báo cáo.
2. **Mỗi manifest/audit được chuẩn hóa về một dòng cho mỗi partition bắt buộc**; trạng thái COMPLETE không được mâu thuẫn với kiểm tra nguồn.
3. **Ngày có lịch bán và COMPLETE có KPI hợp lệ**: nếu không có đơn thì 0; nếu có đơn thì số lượng và tổng giá trị phải khớp nguồn.
4. **Ngày có lịch bán chưa COMPLETE không được công bố 0** ngay cả khi chưa thấy bản ghi giao dịch.
5. **Ngày đã quá hạn nhưng chưa đủ** có cảnh báo và chủ sở hữu xử lý.
6. **Ngày không bán được tách riêng**; kiểm tra ngoại lệ nếu vẫn thấy giao dịch trong ngày đóng.
7. **Số liệu theo ngày, theo nguồn và KPI tổng** đối soát được, tránh nhân bản do JOIN hoặc đếm trùng order_id.
8. **Độ trễ và lịch sử điều chỉnh** được ghi lại; kết quả cũ có thể tái lập theo snapshot đã phát hành.

Một lỗi cần đặc biệt chú ý: nếu bảng lịch ghi ngày 06/12 **không bán** nhưng nguồn lại có đơn được xác nhận trong ngày, không nên tự động xóa giao dịch ấy. Đây có thể là giao dịch từ kênh khác, đơn thanh toán muộn, thay đổi lịch hoặc lỗi gán ngày. Cần **gắn cờ điều tra và rà soát lịch**, sau đó quyết định có sửa lịch/kỳ hay ghi nhận quy tắc ngoại lệ.

Nếu kiểm tra chất lượng không đạt, đầu ra nên mang trạng thái **CHUA_DU_DIEU_KIEN_CONG_BO** hoặc một mã tương đương trong hệ thống, giữ bằng chứng số lượng và cung cấp bản chẩn đoán cho nhóm phụ trách.

## 13. Bài tập thực hành

### Đề bài

Một dịch vụ số có bảng lịch và tình trạng nhập dữ liệu sau. Tất cả số liệu **giả định và độc lập với ví dụ chính**. Mốc xem báo cáo là **15/12/2026 10:00 UTC+07:00**; mọi ngày mở bán phải hoàn tất trước **08:00 sáng ngày kế tiếp**.

| Ngày | Có lịch bán? | Trạng thái nạp | Số đơn hiện quan sát | Giá trị hiện quan sát (VND) |
| --- | --- | --- | ---: | ---: |
| 10/12 | Có | COMPLETE | 0 | 0 |
| 11/12 | Có | Không có audit | 0 | 0 |
| 12/12 | Không | Không kỳ vọng | 0 | 0 |
| 13/12 | Có | PARTIAL | 2 | 120.000 |
| 14/12 | Có | COMPLETE | 1 | 80.000 |
| 15/12 | Có | Chưa đến hạn | 0 | 0 |

Hãy trả lời:

1. Ngày nào có thể xác nhận **không phát sinh đơn**? Ngày nào **không thể** công bố 0? Ngày nào không áp dụng theo lịch?
2. Tính **tổng giá trị đã xác minh** của các ngày COMPLETE trong bảng. Có thể coi đó là tổng doanh thu trọn kỳ 10–14/12 không?
3. Trong khoảng 10–14/12, tính **tỷ lệ phủ dữ liệu** trên các ngày mở bán đã quá hạn.
4. Nếu nhà quản lý yêu cầu “điền 0 cho các ngày chưa có số để vẽ biểu đồ đẹp”, hãy đề xuất cách trình bày đáng tin hơn.
5. Nêu một nguồn bằng chứng giúp xác nhận ngày 11/12 thực sự không phát sinh đơn, thay vì chỉ chưa nhận dữ liệu.

### Tự đối chiếu

- **10/12** có lịch bán, COMPLETE và không có đơn → **KHONG_PHAT_SINH**, chỉ số **0** đã được xác minh.
- **11/12** không có audit dù đã quá hạn → **QUA_HAN_KHONG_CO_XAC_NHAN**, giữ **NULL**. **13/12** có PARTIAL → **DANG_THIEU_DU_LIEU**, cũng giữ **NULL**; số tạm 120.000 VND không phải giá trị đã chốt.
- **12/12** không bán theo lịch → **KHONG_KINH_DOANH**, không đưa vào mẫu số ngày bán. **15/12** còn chưa tới hạn → **CHUA_DEN_HAN**, chưa thể kết luận 0.
- Chỉ hai ngày **10/12 và 14/12** đã COMPLETE. Tổng giá trị xác minh là \(0+80.000=\mathbf{80.000}\) VND, **chưa phải tổng trọn kỳ** vì 11/12 và 13/12 thiếu.
- Có bốn ngày mở bán đã quá hạn trong 10–14/12 (**10, 11, 13, 14**), hai ngày COMPLETE nên **coverage = 2/4 = 50%**.
- Dashboard nên hiển thị 0 có thật cho 10/12; khoảng trống/cờ “chưa đủ” cho 11/12 và 13/12; nhãn “không bán” cho 12/12; cờ “chưa chốt” cho 15/12. Nếu hiển thị số sơ bộ, phải gắn nhãn riêng.
- Bằng chứng thích hợp là **manifest/chốt nguồn xác nhận đã xuất đủ partition ngày 11/12 và đối soát số đơn hợp lệ bằng 0** theo metric đã thống nhất. Không được tự suy từ việc truy vấn fact_orders không có dòng.

## 14. Checklist trước khi phát hành báo cáo theo ngày

- [ ] Đã chốt **grain, đơn vị, loại đơn, ngày nghiệp vụ, timezone và trạng thái tính KPI**.
- [ ] Có **bảng lịch đủ mọi ngày** cần báo cáo, cùng trạng thái hoạt động theo đúng kênh/thị trường.
- [ ] Có **deadline/SLA** nhận dữ liệu, phù hợp với chu kỳ kinh doanh và cửa sổ ghi nhận kết quả.
- [ ] Có **dấu xác nhận độ đầy đủ** độc lập với số order quan sát được.
- [ ] Đã kiểm tra COMPLETE có nghĩa nguồn và các phép đối soát quan trọng đều đạt.
- [ ] Chỉ COALESCE thành **0** đối với ngày đã xác nhận COMPLETE và có lịch kinh doanh.
- [ ] Ngày PARTIAL, trễ hoặc không audit được đánh dấu **chưa biết**, không tự gán 0.
- [ ] Ngày chưa tới hạn và ngày không kinh doanh có trạng thái riêng.
- [ ] SQL dùng LEFT JOIN từ lịch, không lọc mất những ngày thiếu qua WHERE hoặc INNER JOIN.
- [ ] Đã kiểm tra khóa duy nhất, đơn trùng, số hàng sau JOIN và nguồn dữ liệu đến muộn.
- [ ] Khi có nhiều kênh/nguồn, đã xác minh **tất cả nguồn bắt buộc của KPI** theo phạm vi báo cáo.
- [ ] KPI tổng và trung bình có thông tin **coverage**, số ngày thiếu, ngày không bán và kỳ đã chốt.
- [ ] Dashboard cho thấy thời điểm cập nhật, cảnh báo và chủ sở hữu xử lý ngày thiếu dữ liệu.
- [ ] Kết quả phân tích hoặc dự báo không nhầm **0 thực sự** với **missing/unverified**.

**Ghi nhớ:** Bảng lịch giúp hiển thị đầy đủ những ngày cần xem, nhưng **chỉ có lịch là chưa đủ** để biến ngày không có dòng giao dịch thành ngày có doanh thu 0. Hãy kết hợp **lịch hoạt động + trạng thái nạp/đối soát + dữ liệu giao dịch**. Chỉ khi ngày có lịch bán và dữ liệu đã hoàn tất mới được khẳng định “không bán hàng”; trong mọi trường hợp còn lại, giữ đúng trạng thái chưa biết hoặc không áp dụng để các quyết định phân tích có căn cứ.
