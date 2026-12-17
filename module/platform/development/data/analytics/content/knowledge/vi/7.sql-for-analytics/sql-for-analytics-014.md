# Tính trung bình trượt 7 ngày trên lịch đủ ngày và kiểm tra biên cửa sổ

Trong **Data Analytics**, người quản lý có thể hỏi: “Số đơn thanh toán thành công trong bảy ngày gần nhất có đang giảm không?”. Một cách trả lời là tính **trung bình trượt 7 ngày** (*7-day moving average*) để làm dịu dao động theo từng ngày. Tuy nhiên, truy vấn SQL đúng cú pháp vẫn có thể cho kết quả sai nếu bảng dữ liệu **thiếu ngày**, có **nhiều dòng trong một ngày**, hoặc chưa đủ dữ liệu ở **đầu và cuối khoảng thời gian**.

Ví dụ: hệ thống không ghi nhận đơn nào vào ngày 04/06. Ngày đó có thể thực sự có **0 đơn**, cũng có thể **chưa lấy xong dữ liệu**. Việc tự thay tất cả ngày trống bằng 0 sẽ tạo xu hướng giảm giả; bỏ qua ngày trống khi dùng **ROWS BETWEEN 6 PRECEDING AND CURRENT ROW** lại biến “7 ngày” thành “7 dòng gần nhất”, đôi khi kéo cả dữ liệu của tám hoặc nhiều ngày lịch vào phép tính.

Bài thuộc chương **SQL cho phân tích** này hướng dẫn thiết kế lịch đủ ngày (*date spine*), xác nhận tình trạng dữ liệu, tính cửa sổ trượt và kiểm tra biên trước khi dùng kết quả cho KPI, kiểm định, phân khúc, dự báo hoặc khuyến nghị kinh doanh. Ví dụ dùng **PostgreSQL**; các hệ quản trị SQL khác có thể khác cú pháp tạo lịch và kiểu dữ liệu.

> **Phạm vi số liệu:** mọi ngày, số đơn và trạng thái đồng bộ trong bài là **dữ liệu giả định để học tập**, không đại diện cho doanh nghiệp cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa rõ trung bình trượt 7 ngày dạng **nhìn về quá khứ và bao gồm ngày hiện tại**.
2. Phân biệt **ngày không có giao dịch nhưng đã chốt dữ liệu** với **ngày chưa đủ dữ liệu**.
3. Tạo dãy lịch đủ ngày, kết hợp dữ liệu thực tế theo đúng hạt **một dòng/ngày** và sử dụng cửa sổ SQL.
4. Kiểm tra **sáu ngày đầu thiếu lịch sử**, ngày khuyết ở giữa, dữ liệu đến trễ ở cuối và giới hạn phạm vi truy vấn.
5. Diễn giải kết quả số học, trạng thái đủ điều kiện và tác động đến phân tích kinh doanh.
6. Tự viết kiểm tra để phát hiện cửa sổ không đủ bảy ngày, bản ghi trùng ngày và quy tắc điền giá trị không phù hợp.

## 2. Định nghĩa chính xác “trung bình trượt 7 ngày”

Giả sử **x(d)** là số đơn hợp lệ trong **ngày lịch d** theo một múi giờ và một quy tắc đo thống nhất. Trung bình trượt 7 ngày **trailing, inclusive** tại ngày d là:

\[
\operatorname{MA}_7(d)
=\frac{x(d-6)+x(d-5)+\cdots+x(d-1)+x(d)}{7}.
\]

Cửa sổ gồm **đúng bảy ngày lịch liên tiếp**, từ **d − 6** đến **d**, tính cả hai đầu. Chẳng hạn, kết quả tại **08/06/2026** dùng dữ liệu từ **02/06 đến 08/06/2026**. Ngày 01/06 **không** thuộc cửa sổ đó.

Ở đây cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Tác động đến phép tính |
| --- | --- | --- |
| **Ngày đã chốt, không có đơn** | Nguồn xác nhận ngày đó đã được xử lý đầy đủ, số đơn bằng 0. | Đưa **0 vào tử số**, vẫn tính ngày đó trong **mẫu số 7**. |
| **Ngày chưa chốt hoặc thiếu dữ liệu** | Chưa biết số đơn thực tế của ngày đó. | Để **NULL/chưa xác định**; không tự thay bằng 0 và không phát hành MA7 đầy đủ nếu cửa sổ chứa ngày này. |
| **Ngày ngoài phạm vi lịch sử có sẵn** | Chưa có sáu ngày trước để tạo đủ cửa sổ tại đầu chuỗi. | Gắn cờ **chưa đủ bảy ngày** hoặc bổ sung lịch sử, không gán nhãn MA7 đầy đủ cho trung bình 1–6 ngày. |

Các giá trị **NULL** và **0** khác nhau: 0 là một số đo có nghĩa, còn NULL ở đây được dùng để biểu thị **chưa biết số đo**. Với chính sách này, một giá trị trung bình 7 ngày chỉ được công bố khi **cả bảy ngày được xác nhận hợp lệ**.

### 2.1. Cửa sổ theo dòng khác cửa sổ theo ngày

SQL thường viết:

~~~sql
AVG(daily_orders) OVER (
    ORDER BY day
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
)
~~~

**ROWS** là số **dòng**, không phải số **ngày lịch**. Công thức chỉ tương đương trung bình 7 ngày khi tập đầu vào có **đúng một dòng cho mỗi ngày, không bỏ sót ngày nào**, và thứ tự sắp xếp ngày không nhập nhằng.

Ngược lại, nếu dữ liệu chỉ xuất hiện vào những ngày có giao dịch, “bảy dòng gần nhất” có thể kéo dài qua tám, chín ngày hoặc hơn. Nếu có hai dòng cùng ngày do JOIN nhân dữ liệu, cửa sổ bảy dòng thậm chí có thể bao gồm **ít hơn bảy ngày thực tế**.

Vì vậy, thứ tự đúng là **xác định grain → tổng hợp về ngày → tạo lịch đủ ngày → đối chiếu trạng thái đầy đủ → tính cửa sổ**.

## 3. Tình huống minh họa: một ngày 0 đơn và một ngày thiếu dữ liệu

Nhóm kinh doanh muốn theo dõi số **đơn thanh toán thành công** từ **01/06 đến 16/06/2026**. Bảng tổng hợp đơn theo ngày đã được thiết kế ở hạt **một dòng cho một ngày có bản ghi**, nhưng có hai ngày không có dòng:

- **04/06:** hệ thống đã đồng bộ và đối soát xong, thực sự có **0 đơn**.
- **09/06:** quá trình lấy dữ liệu bị lỗi; số đơn của ngày này **chưa biết**, chưa được chốt.

Các ngày khác đã được kiểm tra đầy đủ. Đây là dữ kiện học tập đã xác định sẵn; trong thực tế phải có bằng chứng từ hệ thống ghi nhận, trạng thái pipeline hoặc dữ liệu đối soát mới được kết luận ngày nào hoàn chỉnh.

| Ngày (06/2026) | Số đơn có trong bảng nguồn | Trạng thái ngày | Giá trị dùng để tính |
| --- | ---: | --- | ---: |
| 01 | 10 | Đã chốt | 10 |
| 02 | 20 | Đã chốt | 20 |
| 03 | 30 | Đã chốt | 30 |
| 04 | *Không có dòng* | **Đã chốt, 0 đơn** | **0** |
| 05 | 50 | Đã chốt | 50 |
| 06 | 60 | Đã chốt | 60 |
| 07 | 70 | Đã chốt | 70 |
| 08 | 80 | Đã chốt | 80 |
| 09 | *Không có dòng* | **Chưa chốt** | **NULL (chưa biết)** |
| 10 | 100 | Đã chốt | 100 |
| 11 | 110 | Đã chốt | 110 |
| 12 | 120 | Đã chốt | 120 |
| 13 | 130 | Đã chốt | 130 |
| 14 | 140 | Đã chốt | 140 |
| 15 | 150 | Đã chốt | 150 |
| 16 | 160 | Đã chốt | 160 |

### 3.1. Tính thủ công để có kết quả đối chiếu

Tại **07/06**, cửa sổ là 01–07/06:

\[
\operatorname{MA}_7(07/06)
=\frac{10+20+30+0+50+60+70}{7}
=\frac{240}{7}
\approx \mathbf{34{,}29}\text{ đơn/ngày}.
\]

Tại **08/06**, cửa sổ phải là **02–08/06**, không lấy ngày 01:

\[
\operatorname{MA}_7(08/06)
=\frac{20+30+0+50+60+70+80}{7}
=\frac{310}{7}
\approx \mathbf{44{,}29}\text{ đơn/ngày}.
\]

Tại **09/06**, cửa sổ 03–09/06 có ngày 09 chưa biết số đơn nên **không có MA7 đủ dữ liệu**. Cũng vì cửa sổ được tính từ ngày d − 6 đến d, các ngày **10–15/06** vẫn chứa 09/06 và đều chưa đủ dữ liệu.

Tới **16/06**, cửa sổ là **10–16/06**, không còn chứa ngày 09:

\[
\operatorname{MA}_7(16/06)
=\frac{100+110+120+130+140+150+160}{7}
=\frac{910}{7}
=\mathbf{130{,}00}\text{ đơn/ngày}.
\]

Về mặt số học, kết quả có thể trở lại trạng thái đủ điều kiện vào 16/06 **dù ngày 09 vẫn chưa sửa xong**. Điều đó chỉ đúng vì cửa sổ tại ngày 16 không phụ thuộc ngày 09; báo cáo toàn kỳ vẫn cần ghi rõ lịch sử có một ngày thiếu.

## 4. Bước 1 — Tạo lịch đủ ngày (*date spine*)

Date spine là bảng/dãy chứa **mỗi ngày lịch đúng một dòng** cho toàn bộ khoảng dữ liệu cần tính. Với PostgreSQL, có thể dùng **generate_series**:

~~~sql
SELECT g.day_value::date AS day
FROM generate_series(
    DATE '2026-06-01',
    DATE '2026-06-16',
    INTERVAL '1 day'
) AS g(day_value)
ORDER BY day;
~~~

Kết quả có **16 dòng**, từ 01/06 tới 16/06, không phụ thuộc hôm đó có đơn hay không. Trong cơ sở dữ liệu phân tích lớn, một bảng lịch quản trị tập trung cũng phù hợp, đặc biệt nếu cần gắn ngày lễ, tuần kinh doanh và các kỳ tài chính.

**Kiểm tra tối thiểu của date spine:**

1. Có đủ **16 ngày duy nhất** cho giai đoạn ví dụ; không thừa hoặc thiếu ngày.
2. Mỗi ngày xuất hiện **đúng một lần** sau khi đã nối các bảng khác.
3. Dùng **DATE** theo múi giờ nghiệp vụ, không trộn ngày UTC với ngày địa phương.
4. Cửa sổ báo cáo có đủ **sáu ngày lịch sử trước ngày đầu cần xuất MA7**; nếu không, chủ động hiển thị trạng thái chưa đủ.

Lưu ý: bảng lịch đảm bảo có **một hàng đại diện cho ngày**, nhưng **không tự chứng minh dữ liệu nguồn của ngày đó đã đầy đủ**. Phải có bước kiểm tra riêng.

## 5. Bước 2 — Kết hợp số đo và trạng thái hoàn chỉnh

Trên mỗi ngày lịch, cần ghép hai thông tin độc lập:

1. **daily_count:** số đơn từ bảng nguồn, đã được tổng hợp về đúng một dòng/ngày.
2. **is_complete:** bằng chứng ngày đó đã chốt dữ liệu và đủ điều kiện đo hay chưa.

Chính sách minh họa:

| Trạng thái | Có dòng đếm đơn? | Giá trị phân tích |
| --- | --- | --- |
| **is_complete = TRUE** | Có, chẳng hạn 50 | Dùng **50**. |
| **is_complete = TRUE** | Không có dòng nào | Dùng **0**, vì ngày đã đối soát đầy đủ. |
| **is_complete = FALSE** | Không có dòng | Dùng **NULL**, vì chưa rõ là 0 hay bị thiếu. |
| **is_complete = FALSE** | Có số đếm tạm, chẳng hạn 12 | Vẫn dùng **NULL cho KPI đã chốt**, giữ số 12 ở bảng tạm để kiểm tra nếu cần. |
| Không có thông tin trạng thái | Có hoặc không có dòng | Coi là **chưa xác minh**, không ngầm xem là hoàn chỉnh. |

Ở môi trường thực tế, **is_complete** có thể đến từ nhật ký đồng bộ API, manifest đối soát, trạng thái đóng sổ hoặc kiểm tra chất lượng dữ liệu. Không được tạo cột trạng thái bằng cách nhìn thấy một con số rồi tự tuyên bố **TRUE**.

Điểm quan trọng của JOIN:

~~~sql
SELECT
    c.day,
    CASE
        WHEN COALESCE(q.is_complete, FALSE) = FALSE
            THEN NULL
        ELSE COALESCE(o.order_count, 0)
    END AS orders_for_analysis
FROM calendar AS c
LEFT JOIN daily_orders AS o
    ON o.day = c.day
LEFT JOIN daily_quality AS q
    ON q.day = c.day;
~~~

Đây là **mẫu thiết kế** cho bảng thực tế, với giả định **daily_orders** đã có một dòng/ngày và **daily_quality** tối đa một dòng/ngày. Tên bảng chỉ có tính minh họa. Nếu JOIN với bảng trạng thái chứa nhiều dòng/ngày, kết quả sẽ bị **nhân dòng**, khiến ROWS không còn tương ứng ngày lịch. Hãy tổng hợp hoặc chọn đúng phiên bản trạng thái trước khi JOIN.

## 6. Bước 3 — Viết SQL hoàn chỉnh và xác minh từng cửa sổ

Truy vấn sau **tự chứa dữ liệu ví dụ** và có thể chạy trên **PostgreSQL** mà không cần các bảng nghiệp vụ bên ngoài. CTE **daily_source** mô phỏng bảng chỉ có dòng vào những ngày có số đơn; CTE **day_quality** mô phỏng kết quả đối soát, với riêng **09/06** chưa chốt.

~~~sql
WITH
daily_source(day, order_count) AS (
    VALUES
        (DATE '2026-06-01',  10),
        (DATE '2026-06-02',  20),
        (DATE '2026-06-03',  30),
        -- 04/06 không có dòng: đã chốt, thực sự 0 đơn.
        (DATE '2026-06-05',  50),
        (DATE '2026-06-06',  60),
        (DATE '2026-06-07',  70),
        (DATE '2026-06-08',  80),
        -- 09/06 không có dòng: chưa chốt, không được coi là 0.
        (DATE '2026-06-10', 100),
        (DATE '2026-06-11', 110),
        (DATE '2026-06-12', 120),
        (DATE '2026-06-13', 130),
        (DATE '2026-06-14', 140),
        (DATE '2026-06-15', 150),
        (DATE '2026-06-16', 160)
),
calendar AS (
    SELECT g.day_value::date AS day
    FROM generate_series(
        DATE '2026-06-01',
        DATE '2026-06-16',
        INTERVAL '1 day'
    ) AS g(day_value)
),
day_quality AS (
    SELECT
        day,
        (day <> DATE '2026-06-09') AS is_complete
    FROM calendar
),
daily_dense AS (
    SELECT
        c.day,
        q.is_complete,
        CASE
            WHEN NOT q.is_complete THEN NULL::numeric
            ELSE COALESCE(s.order_count, 0)::numeric
        END AS orders
    FROM calendar AS c
    LEFT JOIN daily_source AS s
        ON s.day = c.day
    LEFT JOIN day_quality AS q
        ON q.day = c.day
),
rolling AS (
    SELECT
        day,
        orders,
        is_complete,
        COUNT(*) OVER w AS days_in_window,
        COUNT(orders) OVER w AS valid_days_in_window,
        SUM(orders) OVER w AS sum_7d
    FROM daily_dense
    WINDOW w AS (
        ORDER BY day
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    )
)
SELECT
    day,
    orders,
    days_in_window,
    valid_days_in_window,
    CASE
        WHEN days_in_window = 7
         AND valid_days_in_window = 7
        THEN ROUND(sum_7d / 7, 2)
        ELSE NULL
    END AS moving_avg_7d,
    CASE
        WHEN days_in_window < 7 THEN 'CHUA_DU_7_NGAY'
        WHEN valid_days_in_window < 7 THEN 'THIEU_DU_LIEU'
        ELSE 'OK'
    END AS window_status
FROM rolling
ORDER BY day;
~~~

### 6.1. Vì sao phải kiểm tra cả hai bộ đếm?

Trong CTE **rolling**:

- **COUNT(*) OVER w** là số dòng lịch nằm trong cửa sổ. Nếu lịch thật sự đủ ngày và duy nhất, số này tăng từ **1 đến 6** ở sáu ngày đầu, rồi bằng **7**.
- **COUNT(orders) OVER w** chỉ đếm ngày có giá trị số **khác NULL**. Một ngày đủ dữ liệu với **0 đơn** vẫn được đếm; ngày chưa chốt có **NULL** không được đếm.
- **SUM(orders) OVER w** là tổng các giá trị đã biết; nó **bỏ qua NULL**, nên chỉ được chia cho 7 khi **cả bảy giá trị đã biết**.
- **CASE** chỉ phát hành MA7 khi có **7 ngày lịch và 7 ngày hợp lệ**; nếu không, trả **NULL** kèm trạng thái rõ ràng.

Chính sách này là **trung bình đầy đủ 7 ngày**. Một số ứng dụng chọn trung bình “từng phần” ở đầu chuỗi; nếu vậy phải đặt tên khác, công bố số ngày thực tế và tránh so sánh trực tiếp kết quả 1–6 ngày với MA7 đủ bảy ngày.

### 6.2. Kết quả chính cần đối chiếu

Không cần trình bày tất cả 16 dòng để hiểu hành vi; một số mốc quyết định là:

| Ngày | orders | days_in_window | valid_days_in_window | moving_avg_7d | window_status |
| --- | ---: | ---: | ---: | ---: | --- |
| 01/06 | 10 | 1 | 1 | NULL | CHUA_DU_7_NGAY |
| 06/06 | 60 | 6 | 6 | NULL | CHUA_DU_7_NGAY |
| **07/06** | 70 | 7 | 7 | **34,29** | **OK** |
| **08/06** | 80 | 7 | 7 | **44,29** | **OK** |
| 09/06 | NULL | 7 | 6 | NULL | THIEU_DU_LIEU |
| 10/06 | 100 | 7 | 6 | NULL | THIEU_DU_LIEU |
| 15/06 | 150 | 7 | 6 | NULL | THIEU_DU_LIEU |
| **16/06** | 160 | 7 | 7 | **130,00** | **OK** |

Ở ngày 04/06, cột **orders = 0** chứ không phải NULL, nên cửa sổ của ngày 07 và 08 vẫn đủ bảy ngày. Ngày 09 chưa chốt tạo **một lỗ hổng** làm các cửa sổ 09–15 không đủ điều kiện. Ngày 16 không còn chứa 09/06 nên có thể tính lại.

### 6.3. Sai số nếu tính trực tiếp trên ngày có bản ghi

Giả sử bỏ CTE lịch và trạng thái, chỉ chạy:

~~~sql
SELECT
    day,
    ROUND(
        AVG(order_count::numeric) OVER (
            ORDER BY day
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS naive_avg
FROM daily_source
ORDER BY day;
~~~

Tại **08/06**, bảy dòng gần nhất trong **daily_source** là ngày **01, 02, 03, 05, 06, 07, 08**. SQL tính:

\[
\frac{10+20+30+50+60+70+80}{7}
=\frac{320}{7}
\approx\mathbf{45{,}71}.
\]

Giá trị này **khác 44,29** của trung bình trên đúng ngày **02–08/06** do không có dòng ngày **04/06 = 0**. Khi sang 09/06, không có dòng nên còn **không xuất hiện kết quả riêng cho ngày 09**. Một đường biểu đồ như vậy che lấp cả ngày 0 đơn lẫn ngày thiếu dữ liệu.

Thay **ROWS** bằng **RANGE** không tự giải quyết toàn bộ vấn đề: cách diễn đạt khoảng thời gian phụ thuộc SQL dialect; ngày khuyết và bản ghi trùng vẫn phải được hiểu, và phép AVG thường bỏ qua NULL. Với yêu cầu **một kết quả cho mỗi ngày lịch**, date spine cùng quy tắc dữ liệu đầy đủ là cơ sở dễ kiểm tra hơn.

## 7. Kiểm tra hai biên của cửa sổ

### 7.1. Biên trái: ngày đầu báo cáo chưa chắc là ngày đầu cần lấy dữ liệu

Nếu dashboard chỉ muốn xuất trung bình trượt từ **07/06 đến 16/06**, truy vấn vẫn phải có dữ liệu từ **01/06** để tính đủ cửa sổ 7 ngày tại 07/06.

Tổng quát, với **report_start** là ngày đầu được hiển thị và cửa sổ trailing dài 7 ngày:

\[
\text{extract_start}=\text{report_start}-6\text{ ngày}.
\]

Nếu chỉ tạo lịch **07/06–16/06** và dùng WINDOW ngay, giá trị ngày 07/06 sẽ có **1 dòng**, ngày 08/06 có **2 dòng**; kết quả dù chạy được không phải MA7 đầy đủ. Cần **tính cửa sổ trên lịch bắt đầu trước ngày xuất báo cáo sáu ngày**, sau đó mới lọc ngày hiển thị ở truy vấn bên ngoài.

Mẫu đặt bộ lọc đúng thứ tự:

~~~sql
WITH rolling_result AS (
    -- Truy vấn tính cửa sổ trên lịch đã có ít nhất 6 ngày trước report_start.
    SELECT
        day,
        AVG(orders) OVER (
            ORDER BY day
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS avg_candidate
    FROM daily_dense
)
SELECT day, avg_candidate
FROM rolling_result
WHERE day BETWEEN DATE '2026-06-07' AND DATE '2026-06-16';
~~~

Đây là **mẫu thứ tự thao tác**, giả định **daily_dense** đã được tạo, có đúng một dòng/ngày và mọi cửa sổ được kiểm tra tính đầy đủ theo quy trình chính. Không dùng riêng **avg_candidate** để xuất bản nếu có ngày NULL/chưa chốt; hãy áp dụng cùng điều kiện **7 ngày và 7 giá trị hợp lệ** như truy vấn hoàn chỉnh ở mục 6.

**Sai lầm cần tránh:** đặt **WHERE day >= report_start** bên trong dữ liệu được đưa vào WINDOW, khiến sáu ngày lịch sử cần thiết biến mất trước khi SQL tính cửa sổ.

### 7.2. Biên phải: ngày cuối chưa chốt dữ liệu

Với trung bình trailing, ngày cuối **không cần dữ liệu tương lai**. Tuy nhiên, nó cần bản thân ngày đó và sáu ngày trước **đã hoàn tất ghi nhận**. Nếu quá trình thanh toán, hủy hoặc đồng bộ dữ liệu có độ trễ, giá trị cuối ngày có thể tiếp tục thay đổi.

Ví dụ, một giao dịch phát sinh ngày 16/06 nhưng sự kiện thành công được đẩy sang kho phân tích ngày 17/06. Nếu chạy dashboard quá sớm và mặc định dữ liệu ngày 16 đã đầy đủ, số đơn của ngày cuối bị thấp giả. Để tránh điều này, cần quy tắc **data freshness/watermark**, ví dụ chỉ công bố các ngày đã qua bước đối soát và đạt trạng thái chốt.

Khi **ngày 16/06 chưa chốt**, cột **orders** của ngày 16 phải là **NULL theo chính sách bài học** và MA7 tại 16/06 cũng **NULL**, dù dữ liệu ngày 10–15 đều có số. Có thể cung cấp chỉ số sơ bộ ở kênh riêng với nhãn **provisional**, không nhầm với chỉ số chính thức.

### 7.3. Biên lịch, múi giờ và ngày không có giao dịch

- **Cửa sổ theo ngày** phải sử dụng ngày nghiệp vụ thống nhất, ví dụ **Asia/Ho_Chi_Minh**. Đơn phát sinh lúc 00:15 giờ Việt Nam có thể thuộc ngày UTC trước đó.
- Với dữ liệu thời điểm, nên dùng cửa sổ **[đầu ngày, đầu ngày kế tiếp)** để tránh tính trùng tại mốc 00:00.
- Không cộng bù ngày thiếu lịch bằng cách kéo ngày gần nhất thay thế. Cách **forward fill** có thể hữu ích cho vài loại chỉ số trạng thái, nhưng thường không đúng với **số đơn theo ngày**.
- Trung bình trượt **centered** gồm cả ngày trước và ngày sau, nên cách xử lý biên phải khác. Bài này dùng **trailing inclusive** và phải ghi rõ để tránh hai nhóm phân tích tính khác nhau.

## 8. Lấy số đơn theo đúng ngày nghiệp vụ từ bảng giao dịch

Trong hệ thống thực tế, dữ liệu ban đầu thường là bảng giao dịch chứ không phải bảng đếm ngày. Đoạn SQL PostgreSQL minh họa chuyển **paid_at** (kiểu **timestamptz**) sang ngày Việt Nam và tổng hợp về **một dòng/ngày**:

~~~sql
SELECT
    (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS day,
    COUNT(DISTINCT order_id) AS paid_orders
FROM orders
WHERE paid_at >= (
        TIMESTAMP '2026-06-01 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
  AND paid_at < (
        TIMESTAMP '2026-06-17 00:00:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )
  AND status = 'PAID'
GROUP BY 1
ORDER BY 1;
~~~

**Giả định của truy vấn:** bảng orders có **order_id**, **paid_at** và **status**, một đơn được tính tối đa một lần trong ngày thanh toán đã xác định; **status = PAID** đúng định nghĩa nghiệp vụ cần đo. Với hệ thống có hoàn/hủy, nhiều lần thanh toán hoặc lịch sử trạng thái, phải thay cách lọc và khử trùng cho phù hợp, không dùng COUNT(DISTINCT) để che một phép JOIN hoặc lỗi nguồn không được hiểu rõ.

Truy vấn trên **không tạo ngày có 0 đơn**. Cần đưa kết quả vào **date spine**, đồng thời nối bảng tình trạng chốt ngày như ở mục 5–6. Cũng cần lấy dữ liệu bắt đầu **sớm hơn sáu ngày** nếu ngày đầu báo cáo phải có MA7 đầy đủ.

## 9. Các biến thể nghiệp vụ cần chọn đúng công thức

### 9.1. Trung bình số đơn, tổng đơn và doanh thu

Với số đơn theo ngày, nếu đã đủ dữ liệu, có thể lấy **SUM(orders)/7** hoặc **AVG(orders)** trên bảy dòng lịch. Tuy nhiên, với **doanh thu theo ngày**, cần xác định doanh thu gộp hay thuần, loại tiền, thời điểm công nhận doanh thu và cách ghi nhận hoàn tiền; ngày hoàn tiền âm có thể là dữ liệu hợp lệ chứ không phải lỗi cần thay bằng 0.

Nếu mục tiêu là **tổng số đơn của bảy ngày**, sử dụng **SUM(orders)** thay vì trung bình. Dù dùng tổng hay trung bình, vẫn phải áp dụng điều kiện cửa sổ đầy đủ nếu báo cáo chỉ chấp nhận dữ liệu đã chốt.

### 9.2. Trung bình trượt của tỷ lệ không giống tỷ lệ gộp trong bảy ngày

Giả sử có hai ngày minh họa độc lập:

| Ngày | Lượt truy cập | Lượt chuyển đổi | Tỷ lệ ngày |
| --- | ---: | ---: | ---: |
| A | 10 | 1 | 10% |
| B | 90 | 45 | 50% |

Trung bình đơn giản của hai tỷ lệ ngày là **(10% + 50%)/2 = 30%**. Nhưng tỷ lệ gộp là **(1 + 45)/(10 + 90) = 46%**. Hai chỉ số trả lời **hai câu hỏi khác nhau**: trung bình tỷ lệ mỗi ngày cho trọng số các ngày bằng nhau, còn tỷ lệ gộp cho trọng số theo lượt truy cập.

Nếu câu hỏi kinh doanh là **tỷ lệ chuyển đổi chung của các lượt trong bảy ngày**, phải dùng:

\[
\text{Conversion Rate}_{7d}
=\frac{\sum_{\text{7 ngày}}\text{conversions}}
{\sum_{\text{7 ngày}}\text{eligible sessions}}.
\]

Trong SQL, tính **hai tổng trượt** trên cùng date spine, rồi chia khi **đủ bảy ngày** và **mẫu số lớn hơn 0**. Không mặc định dùng AVG(daily_conversion_rate) nếu mục tiêu là tỷ lệ gộp.

### 9.3. Nhiều kênh, nhiều vùng hoặc nhiều nhóm thử nghiệm

Nếu muốn MA7 theo **channel**, cần lịch đủ ngày **cho từng channel**. Tạo tổ hợp **ngày × kênh hợp lệ**, gắn số đơn và trạng thái dữ liệu riêng của kênh rồi dùng:

~~~sql
AVG(orders) OVER (
    PARTITION BY channel
    ORDER BY day
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
)
~~~

**PARTITION BY** ngăn dữ liệu kênh khác lọt vào cùng cửa sổ. Tuy vậy, chỉ cần một kênh có hai dòng/ngày hoặc khuyết ngày là **ROWS** lại sai ý nghĩa; vẫn phải kiểm tra grain **(channel, day)** duy nhất và độ bao phủ.

Nếu phân tích thử nghiệm A/B, chia theo **experiment_arm** hoặc đúng đơn vị phân bổ, đồng thời bảo đảm cùng quy tắc đo và dữ liệu hoàn chỉnh giữa hai nhánh. Dùng đường MA7 để **mô tả xu hướng** không thay thế được thiết kế kiểm định hoặc suy luận nhân quả.

## 10. Kiểm tra kỹ thuật và nghiệp vụ trước khi công bố

Không nên chỉ nhìn biểu đồ đã mượt. Hãy xác minh những bất biến có thể kiểm tra được:

| Kiểm tra | Điều kiện đạt | Nếu không đạt |
| --- | --- | --- |
| **Đủ lịch** | Một dòng cho từng ngày từ extract_start tới report_end. | Cửa sổ 7 ROWS có thể kéo qua nhiều ngày hơn dự kiến. |
| **Không trùng ngày** | Grain ngày duy nhất (hoặc ngày × phân khúc). | JOIN có thể nhân dòng, làm sai cả SUM lẫn AVG. |
| **Đã chốt ngày** | Mỗi ngày có trạng thái hoàn chỉnh độc lập; thiếu trạng thái không được mặc định TRUE. | Không phân biệt được ngày 0 đơn và ngày chưa lấy đủ dữ liệu. |
| **Mẫu số đúng** | Đủ **7 dòng lịch** và **7 giá trị hợp lệ** cho MA7 chính thức. | Đầu chuỗi bị tính với 1–6 ngày hoặc NULL bị AVG bỏ qua. |
| **Cửa sổ đúng** | Tại d chỉ lấy **d − 6 ... d**, gồm cả hai biên. | Có thể lấy sai ngày đầu/cuối do bộ lọc hoặc biến thể centered. |
| **Thời gian nhất quán** | Ngày nghiệp vụ, múi giờ, timestamp và độ trễ được định nghĩa. | Đơn bị chuyển sang ngày khác hoặc ngày cuối bị thấp giả. |
| **Kiểu số phù hợp** | Tổng và phép chia dùng kiểu đủ chính xác; quy tắc làm tròn chỉ áp dụng khi hiển thị. | Phép chia số nguyên hoặc làm tròn sớm gây sai khác. |
| **Khớp tính thủ công** | Các mốc 07/06 = 34,29; 08/06 = 44,29; 16/06 = 130,00. | Cần kiểm tra dữ liệu nguồn, lịch, JOIN, cửa sổ và lọc kỳ. |

Nếu đã tạo bảng **daily_dense** với một dòng/ngày, có thể rà soát nhanh việc trùng ngày bằng:

~~~sql
SELECT
    day,
    COUNT(*) AS row_count
FROM daily_dense
GROUP BY day
HAVING COUNT(*) <> 1;
~~~

Truy vấn này phải trả **0 dòng**. Nó chỉ xác minh **không có ngày lặp trong những ngày hiện diện**; **không tự phát hiện ngày bị mất hoàn toàn**. Vì thế còn cần kiểm tra lịch dự kiến, ví dụ số ngày bằng số ngày lịch giữa hai biên **cộng một** (trong phạm vi có hai đầu bao gồm) và đối chiếu từng ngày của date spine.

Một kiểm tra nghiệp vụ quan trọng khác: đếm lại số đơn từ **nguồn thanh toán có thẩm quyền** cho một vài ngày, xem dữ liệu đến muộn có thay đổi kết quả ngày đã chốt hay không. Nếu một bản cập nhật làm ngày 09/06 đầy đủ, phải **tính lại các cửa sổ 09–15/06**; việc chốt bổ sung có thể khiến đường xu hướng lịch sử thay đổi một cách hợp lệ.

## 11. Những sai lầm thường gặp

1. **Dùng 7 ROWS trên bảng chỉ chứa ngày có giao dịch.** Bảy dòng không chắc là bảy ngày liên tiếp; ngày 04 có 0 đơn sẽ bị bỏ qua.
2. **COALESCE mọi ngày mất thành 0.** Khi nguồn chưa chốt, 0 là một khẳng định không có bằng chứng, dễ tạo tín hiệu giảm giả.
3. **Để AVG tự bỏ qua NULL nhưng vẫn gọi là MA7.** Khi chỉ có sáu ngày hợp lệ, AVG trả trung bình của sáu ngày, không phải cửa sổ đủ bảy ngày theo định nghĩa bài học.
4. **Lọc ngày báo cáo trước khi tính WINDOW.** Sáu ngày lịch sử của ngày đầu báo cáo bị cắt mất.
5. **Không kiểm tra ngày cuối đã đủ dữ liệu.** Chuyển đổi phát sinh trễ có thể khiến MA7 vừa tính thay đổi sau lần chạy tiếp theo.
6. **JOIN chi tiết nhiều dòng/ngày rồi tính ROWS.** Một ngày có thể chiếm nhiều vị trí trong cửa sổ và gây nhân tổng.
7. **Nhầm trung bình tỷ lệ ngày với tỷ lệ gộp.** Tỷ lệ cần được tổng hợp theo đúng tử số và mẫu số để phản ánh KPI mong muốn.
8. **Chỉ so sánh đầu ra với mục tiêu kinh doanh.** Đường trung bình trượt mô tả mức độ, chưa tự chứng minh nguyên nhân; thay đổi mùa vụ, sản phẩm hoặc chiến dịch vẫn cần được điều tra.

## 12. Bài tập vận dụng

Sử dụng **đúng bảng dữ liệu giả định ở mục 3**, không cần truy cập hệ thống bên ngoài. Hãy tự giải trước khi xem phần tự đối chiếu.

1. Định nghĩa cửa sổ tại **08/06/2026**: gồm các ngày nào, có gồm ngày 01/06 không? Tính MA7 khi 04/06 đã chốt có 0 đơn.
2. Nếu áp dụng **AVG ... ROWS BETWEEN 6 PRECEDING AND CURRENT ROW** trực tiếp trên bảng chỉ có ngày có giao dịch, giá trị tại 08/06 sẽ là bao nhiêu? Vì sao khác kết quả câu 1?
3. Tại **07/06**, có bao nhiêu ngày trong cửa sổ và MA7 bằng bao nhiêu? Tại **06/06**, vì sao không nên xuất số đó như MA7 chính thức?
4. Vì sao ngày **09/06** phải là NULL thay vì 0? Liệt kê các ngày MA7 bị ảnh hưởng bởi lỗ hổng 09/06.
5. Tính MA7 tại **16/06**. Vì sao ngày này có thể đạt trạng thái OK dù 09/06 vẫn thiếu?
6. Dashboard chỉ xuất từ **07/06 đến 16/06**. Phải trích xuất dữ liệu bắt đầu ngày nào? Nếu lấy dữ liệu từ 07/06, điều gì xảy ra với kết quả ngày đầu?
7. Giả sử dữ liệu **16/06 chưa chốt** tại thời điểm chạy báo cáo. MA7 ngày 16/06 nên hiển thị thế nào theo chính sách của bài?
8. Một chỉ số chuyển đổi có hai ngày A và B: **1/10** và **45/90**. Tính trung bình hai tỷ lệ ngày và tỷ lệ chuyển đổi gộp; chỉ số nào đúng khi hỏi “tỷ lệ của tất cả lượt trong hai ngày”?
9. Nêu ít nhất ba kiểm tra cần thực hiện trước khi dùng MA7 của từng kênh cho quyết định điều chỉnh chiến dịch.

### Tự đối chiếu

1. Cửa sổ **02–08/06**, không chứa 01/06. MA7 = \((20+30+0+50+60+70+80)/7=310/7\approx\mathbf{44{,}29}\) đơn/ngày.
2. Bảng thưa có bảy dòng cuối tính tới 08/06 là 01, 02, 03, 05, 06, 07, 08. Giá trị sai = \((10+20+30+50+60+70+80)/7=320/7\approx\mathbf{45{,}71}\), do bỏ ngày 04 thực sự có 0 đơn và kéo ngày 01 vào.
3. Tại 07/06 có **7 ngày hợp lệ**, tổng **240**, MA7 ≈ **34,29**. Ngày 06/06 chỉ có **6 ngày trong phạm vi dữ liệu**, nên thiếu ngày lịch sử thứ bảy để tính MA7 đầy đủ.
4. **09/06 chưa đồng bộ đủ** nên chưa biết có bao nhiêu đơn; đặt 0 sẽ ngụ ý đã xác minh không có đơn. Các cửa sổ **09, 10, 11, 12, 13, 14, 15/06** đều chứa ngày 09 và phải có trạng thái **THIEU_DU_LIEU**.
5. Cửa sổ **10–16/06** có tổng \(100+110+120+130+140+150+160=910\); MA7 = **130,00**. Ngày 09 đã nằm ngoài cửa sổ.
6. Cần lấy ít nhất từ **01/06**, tức sáu ngày trước report_start. Nếu chỉ có từ 07/06, ngày đầu mới có một dòng và những ngày tiếp theo bị tính thiếu lịch sử.
7. Để **NULL** cùng trạng thái **THIEU_DU_LIEU** vì cửa sổ chứa một ngày chưa chốt. Có thể hiển thị số sơ bộ riêng nếu ghi nhãn và chính sách cho phép.
8. Trung bình hai tỷ lệ ngày = \((10\%+50\%)/2=\mathbf{30\%}\). Tỷ lệ gộp = \((1+45)/(10+90)=\mathbf{46\%}\). Với câu hỏi về **tất cả lượt**, dùng **46%**.
9. Ví dụ: một dòng cho mỗi **(channel, day)**, đủ lịch từng kênh, trạng thái dữ liệu độc lập từng kênh, cùng múi giờ, định nghĩa đơn nhất quán, kiểm tra thay đổi lưu lượng và thành phần khách, so sánh với mùa vụ/chiến dịch và đối chiếu mẫu số các tỷ lệ.

## Ghi nhớ

**Trung bình trượt 7 ngày đúng nghĩa bắt đầu từ một lịch đủ ngày, không bắt đầu từ bảy dòng dữ liệu gần nhất.** Trước khi dùng **ROWS BETWEEN 6 PRECEDING AND CURRENT ROW**, phải bảo đảm **mỗi ngày đúng một dòng**, phân biệt **ngày đã chốt bằng 0** với **ngày thiếu dữ liệu** và giữ đủ **sáu ngày lịch sử trước ngày hiển thị đầu tiên**. Chỉ công bố MA7 khi cả bảy ngày hợp lệ; kiểm tra cả **biên trái, biên phải, múi giờ, dữ liệu đến trễ và grain khi JOIN**. Đó là nền tảng để biến một đường xu hướng SQL thành chỉ số đáng tin cho phân tích và quyết định kinh doanh.
