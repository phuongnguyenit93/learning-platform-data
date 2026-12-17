# Tính tỷ trọng doanh thu từng kênh khi người xem chỉ chọn một số sản phẩm

## Mục tiêu học tập

Trong chương **Bài toán kinh doanh với SQL** của module **DATA_ANALYTICS**, người phân tích cần biến yêu cầu từ người xem báo cáo thành một phép tính có **tử số, mẫu số và phạm vi bộ lọc rõ ràng**. Đây là nền tảng để khám phá dữ liệu bằng Python/R, kiểm định các khác biệt giữa kênh, phân khúc, dự báo và đưa ra khuyến nghị có căn cứ.

Sau bài học, bạn có thể:

1. Diễn đạt chính xác **tỷ trọng doanh thu theo kênh trong nhóm sản phẩm được chọn**, phân biệt với tỷ trọng trên toàn bộ sản phẩm hoặc tỷ lệ sản phẩm được chọn trong chính kênh đó.
2. Thiết kế truy vấn SQL giữ **bộ lọc sản phẩm, thời gian và điều kiện giao dịch giống nhau** ở cả tử số lẫn mẫu số, trong khi mẫu số cộng **tất cả kênh phù hợp**.
3. Dùng **CTE**, **GROUP BY**, **SUM** và **SUM(...) OVER ()** để tính tỷ trọng và sắp xếp kết quả.
4. Xử lý các trường hợp danh sách sản phẩm rỗng, doanh thu bằng 0, kênh không phát sinh doanh thu, hoàn tiền, kênh chưa xác định và khả năng đếm trùng sau JOIN.
5. Đối chiếu kết quả SQL với dữ liệu mẫu, giải thích ý nghĩa KPI và bàn giao quy tắc bộ lọc cho dashboard hoặc bước phân tích sâu.

## 1. Câu hỏi kinh doanh tưởng đơn giản nhưng có nhiều mẫu số

Người quản lý bán hàng hỏi:

> “Khi tôi chọn sản phẩm **P01** và **P02** trên báo cáo, mỗi kênh **Web, App, Partner** đóng góp bao nhiêu phần trăm doanh thu của **hai sản phẩm được chọn**?”

Từ “tỷ trọng” chỉ có ý nghĩa khi nói rõ **tỷ trọng trên tổng nào**. Ít nhất ba phép đo thường bị nhầm:

| Câu hỏi | Tử số | Mẫu số | Ý nghĩa |
| --- | --- | --- | --- |
| **A. Tỷ trọng kênh trong các sản phẩm đã chọn** | Doanh thu kênh \(c\) từ sản phẩm được chọn | Doanh thu **tất cả kênh** từ **chính các sản phẩm được chọn** | Cơ cấu đóng góp Web/App/Partner trong tập sản phẩm đang xem |
| **B. Tỷ trọng kênh trên toàn bộ sản phẩm** | Doanh thu kênh \(c\) từ sản phẩm được chọn | Doanh thu tất cả kênh từ **mọi sản phẩm** | Mức đóng góp của từng phần giao nhau vào toàn doanh nghiệp; các tỷ trọng không bắt buộc cộng thành 100% |
| **C. Phần doanh thu từ sản phẩm đã chọn trong từng kênh** | Doanh thu kênh \(c\) từ sản phẩm được chọn | Doanh thu **mọi sản phẩm trong cùng kênh** \(c\) | Mức phụ thuộc của mỗi kênh vào nhóm sản phẩm được chọn |

**Bài này giải quyết trường hợp A.** Đó là cách diễn giải phù hợp khi báo cáo muốn hiển thị cơ cấu doanh thu **của bộ sản phẩm người xem đang chọn**. Nếu người dùng cần B hoặc C, phải sửa tên chỉ số và công thức, không thể chỉ đổi nhãn biểu đồ.

### Định nghĩa đại lượng đích

Ký hiệu:

- \(S\): tập **mã sản phẩm duy nhất** được người xem chọn, chẳng hạn \(\{P01,P02\}\).
- \(C\): tập các kênh kinh doanh thuộc phạm vi báo cáo.
- \(E\): tập dòng giao dịch đủ điều kiện theo chính sách doanh thu, kỳ báo cáo, múi giờ và chất lượng dữ liệu.
- \(r_i\): doanh thu của dòng giao dịch \(i\), tính theo VND, **đã được xác định theo quy tắc doanh thu của bài**.
- \(c_i,p_i\): kênh và sản phẩm của dòng \(i\).

Doanh thu của một kênh trong tập sản phẩm được chọn:

\[
R_{c,S}=\sum_{i\in E}r_i\,
\mathbf{1}(c_i=c)\,
\mathbf{1}(p_i\in S).
\]

Tổng doanh thu của tập sản phẩm đã chọn trên mọi kênh:

\[
R_{S}=\sum_{c\in C}R_{c,S}.
\]

**Tỷ trọng cần báo cáo:**

\[
\boxed{
\mathrm{Share}_{c\mid S} =
\frac{R_{c,S}}{R_{S}}\times100\%
}
\quad\text{khi }R_S\ne0.
\]

Tử số chịu bộ lọc **kênh** và **sản phẩm**; mẫu số vẫn chịu bộ lọc **sản phẩm**, **kỳ báo cáo**, **điều kiện giao dịch**, nhưng phải cộng **tất cả kênh nằm trong định nghĩa báo cáo**.

Với doanh thu không âm và phân loại kênh đầy đủ, tổng các tỷ trọng kênh bằng **100% trước khi làm tròn**. Nếu số âm do điều chỉnh/hoàn tiền được đưa vào phép tính, một tỷ trọng có thể âm hoặc lớn hơn 100%; khi đó cần giải thích quy tắc doanh thu thuần thay vì ép biểu đồ về 0–100%.

## 2. Tình huống dữ liệu giả lập có thể kiểm tra bằng tay

Giả sử hệ thống có bảng **fact_order_lines** ở **cấp một dòng hàng của đơn** (*order line*). Mỗi dòng có **line_id duy nhất**, một **product_id**, một **sales_channel**, một thời điểm nghiệp vụ, trạng thái, cờ thử nghiệm và số **net_revenue_vnd**.

Trong bài, **“doanh thu”** là trường **net_revenue_vnd đã được nguồn phân tích xác nhận** sau xử lý theo chính sách nghiệp vụ. Không tự đồng nhất nó với GMV, số tiền thu hộ hoặc doanh thu kế toán khi chưa có quy tắc tương ứng.

Quy tắc đủ điều kiện giả lập:

- Chỉ lấy dòng có **status = 'completed'** và **is_test = FALSE**.
- Chỉ lấy dòng có **sold_at** trong tháng **10/2026 theo Asia/Ho_Chi_Minh**, từ đầu 01/10 đến trước đầu 01/11.
- **net_revenue_vnd** không NULL. Bộ dữ liệu mẫu hợp lệ có các giá trị dương; trong dữ liệu thật cần quy định rõ cách tính hoàn tiền, điều chỉnh hoặc số âm.
- Một **line_id** là một quan sát duy nhất; không nhân doanh thu do JOIN sang bảng chi tiết khác.
- Kênh đã được phân loại nhất quán; không có dòng nào nằm đồng thời trong hai kênh.

### 2.1. Các dòng được ghi nhận trong kỳ

Các dòng dưới đây đều **completed**, **không phải test**, phát sinh giữa tháng 10/2026 tại Việt Nam. Đây là **dữ liệu giảng dạy, không phải số liệu thực**.

| line_id | product_id | sales_channel | net_revenue_vnd |
| --- | --- | --- | ---: |
| L01 | P01 | Web | 120.000 |
| L02 | P02 | Web | 80.000 |
| L03 | P03 | Web | 300.000 |
| L04 | P01 | App | 180.000 |
| L05 | P02 | App | 120.000 |
| L06 | P03 | App | 200.000 |
| L07 | P01 | Partner | 50.000 |
| L08 | P02 | Partner | 50.000 |
| L09 | P03 | Partner | 100.000 |

Ba dòng bổ sung **không đủ điều kiện**:

| line_id | product_id | sales_channel | net_revenue_vnd | Lý do không tính |
| --- | --- | --- | ---: | --- |
| L10 | P01 | Web | 999.000 | **cancelled** |
| L11 | P02 | App | 777.000 | **is_test = TRUE** |
| L12 | P01 | App | 888.000 | **sold_at = 01/11/2026 00:00:00** tại Việt Nam, nằm ngoài kỳ |

Đừng cộng L10–L12 vào doanh thu để tính tỷ trọng tháng 10. Nếu doanh nghiệp áp dụng định nghĩa ghi nhận khác, tập dòng đủ điều kiện phải thay đổi theo định nghĩa đó.

### 2.2. Tính bằng tay trước khi viết SQL

Người xem chọn **P01 và P02**. Các dòng P03 bị loại **khỏi cả tử số và mẫu số**.

| Kênh | P01 (VND) | P02 (VND) | Doanh thu sản phẩm chọn \(R_{c,S}\) | Tỷ trọng |
| --- | ---: | ---: | ---: | ---: |
| Web | 120.000 | 80.000 | **200.000** | **33,33%** |
| App | 180.000 | 120.000 | **300.000** | **50,00%** |
| Partner | 50.000 | 50.000 | **100.000** | **16,67%** |
| **Tổng** | **350.000** | **250.000** | **600.000** | **100,00%** |

Phép tính:

\[
\begin{aligned}
\mathrm{Share}_{Web\mid\{P01,P02\}} &= 200.000/600.000 \approx 33{,}33\%,\\
\mathrm{Share}_{App\mid\{P01,P02\}} &= 300.000/600.000 = 50\%,\\
\mathrm{Share}_{Partner\mid\{P01,P02\}} &= 100.000/600.000 \approx 16{,}67\%.
\end{aligned}
\]

Kết luận mô tả hợp lệ: **Trong doanh thu từ P01 và P02 đủ điều kiện ghi nhận tháng 10/2026, App đóng góp 50%, Web 33,33% và Partner 16,67%.**

Không được từ kết quả này kết luận App *gây ra* doanh thu cao hơn hoặc hoạt động hiệu quả hơn: quy mô khách, giá, mức tiếp thị và cơ cấu bán có thể khác nhau. Muốn đánh giá hiệu quả phải bổ sung mẫu số thích hợp và, nếu hỏi quan hệ nhân quả, một thiết kế phân tích phù hợp.

## 3. Viết truy vấn PostgreSQL tính đúng tỷ trọng theo lựa chọn sản phẩm

Trình tự tư duy:

1. Xác định **tập sản phẩm S** từ lựa chọn của người xem; loại mã chọn trùng.
2. Lọc **giao dịch hợp lệ** và kỳ thời gian.
3. Chỉ giữ các dòng có **product_id thuộc S**.
4. **GROUP BY sales_channel** để tính doanh thu theo kênh.
5. Tính **SUM doanh thu các kênh** bằng hàm cửa sổ trên bảng đã nhóm, tạo cùng một mẫu số cho mọi kênh.
6. Chia để ra tỷ trọng, xử lý mẫu số bằng 0 và sắp xếp kết quả.

### 3.1. Truy vấn chạy được với dữ liệu giả lập

Đoạn SQL sau tự tạo 12 dòng dữ liệu bằng **VALUES**, vì vậy có thể chạy thử trong PostgreSQL mà không cần bảng sản xuất. Mỗi dòng trong dữ liệu mẫu đã có múi giờ.

~~~sql
WITH fact_order_lines (
    line_id, product_id, sales_channel,
    sold_at, status, is_test, net_revenue_vnd
) AS (
    VALUES
        ('L01', 'P01', 'Web', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 120000::numeric),
        ('L02', 'P02', 'Web', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE,  80000::numeric),
        ('L03', 'P03', 'Web', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 300000::numeric),
        ('L04', 'P01', 'App', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 180000::numeric),
        ('L05', 'P02', 'App', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 120000::numeric),
        ('L06', 'P03', 'App', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 200000::numeric),
        ('L07', 'P01', 'Partner', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE,  50000::numeric),
        ('L08', 'P02', 'Partner', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE,  50000::numeric),
        ('L09', 'P03', 'Partner', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', FALSE, 100000::numeric),
        ('L10', 'P01', 'Web', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'cancelled', FALSE, 999000::numeric),
        ('L11', 'P02', 'App', TIMESTAMPTZ '2026-10-15 12:00:00+07',
         'completed', TRUE, 777000::numeric),
        ('L12', 'P01', 'App', TIMESTAMPTZ '2026-11-01 00:00:00+07',
         'completed', FALSE, 888000::numeric)
),
selected_products AS (
    -- Minh họa đa chọn sản phẩm: loại phần tử bị chọn lặp.
    SELECT DISTINCT product_id
    FROM (VALUES ('P01'), ('P02')) AS picked(product_id)
),
eligible_lines AS (
    SELECT
        line_id,
        product_id,
        sales_channel,
        net_revenue_vnd
    FROM fact_order_lines
    WHERE status = 'completed'
      AND is_test IS FALSE
      AND net_revenue_vnd IS NOT NULL
      AND sold_at >= (
          TIMESTAMP '2026-10-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND sold_at < (
          TIMESTAMP '2026-11-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
),
selected_lines AS (
    SELECT e.*
    FROM eligible_lines e
    JOIN selected_products s
      ON e.product_id = s.product_id
),
revenue_by_channel AS (
    SELECT
        sales_channel,
        SUM(net_revenue_vnd) AS channel_revenue_vnd
    FROM selected_lines
    GROUP BY sales_channel
),
revenue_with_total AS (
    SELECT
        sales_channel,
        channel_revenue_vnd,
        SUM(channel_revenue_vnd) OVER () AS selected_total_vnd
    FROM revenue_by_channel
)
SELECT
    sales_channel,
    channel_revenue_vnd,
    selected_total_vnd,
    ROUND(
        100.0 * channel_revenue_vnd
        / NULLIF(selected_total_vnd, 0),
        2
    ) AS channel_share_pct
FROM revenue_with_total
ORDER BY channel_revenue_vnd DESC, sales_channel;
~~~

**Đầu ra mong đợi:**

| sales_channel | channel_revenue_vnd | selected_total_vnd | channel_share_pct |
| --- | ---: | ---: | ---: |
| App | 300.000 | 600.000 | 50,00 |
| Web | 200.000 | 600.000 | 33,33 |
| Partner | 100.000 | 600.000 | 16,67 |

**channel_share_pct = 50,00** trong truy vấn này có nghĩa **50%**, do công thức **đã nhân 100**. Nếu chuyển sang bảng tính với định dạng Percentage, nên xuất dạng tỷ lệ **0,5** thay vì nhân 100 thêm lần nữa.

### 3.2. Giải thích từng lớp CTE

| CTE | Chức năng | Điều kiện không được mất |
| --- | --- | --- |
| **fact_order_lines** | Tạo dữ liệu mẫu, thay bằng bảng giao dịch đã được xác nhận khi triển khai | Một dòng có **line_id** duy nhất |
| **selected_products** | Tập mã người dùng chọn | **DISTINCT** để chọn trùng không nhân doanh thu |
| **eligible_lines** | Lọc giao dịch đủ điều kiện và kỳ báo cáo | Điều kiện trạng thái, test, NULL, ranh giới thời gian |
| **selected_lines** | Giữ đúng sản phẩm đã chọn | **product_id IN S** được áp dụng trước khi tính doanh thu |
| **revenue_by_channel** | Tổng doanh thu từng kênh của chính tập sản phẩm chọn | **GROUP BY sales_channel** |
| **revenue_with_total** | Tạo mẫu số bằng tổng doanh thu của **mọi kênh** trong các dòng đã chọn | **SUM(channel_revenue_vnd) OVER ()** không nhóm theo kênh |
| **SELECT cuối** | Tính tỷ trọng và sắp xếp | **NULLIF(total, 0)** tránh chia cho 0 |

Điểm then chốt nằm ở **SUM(...) OVER ()**: sau khi các dòng đã được lọc theo sản phẩm và nhóm theo kênh, tổng cửa sổ không có **PARTITION BY** sẽ cộng các dòng kênh để lấy **mẫu số chung**. Nếu dùng **PARTITION BY sales_channel**, mỗi kênh trở thành một phân vùng riêng và dễ dẫn đến kết quả 100% cho từng dòng.

**GROUP BY** tạo một dòng trên mỗi kênh; **hàm cửa sổ** tính tổng trên chính những dòng đã nhóm mà vẫn giữ từng dòng để biểu diễn. Cách này giúp tránh lặp lại nguyên bộ điều kiện lọc cho tử số và mẫu số trong hai truy vấn độc lập.

## 4. Đổi truy vấn minh họa sang dữ liệu thật và bộ lọc động

Trong môi trường thật, thay CTE dữ liệu giả lập **fact_order_lines** bằng bảng hoặc view đã được phê duyệt, chẳng hạn **analytics.fact_order_lines**. Các trường và định nghĩa phải được đối chiếu với nguồn thực; tên bảng chỉ là ví dụ.

### 4.1. Truyền danh sách sản phẩm an toàn

Một ứng dụng báo cáo thường gửi danh sách mã sản phẩm đã chọn dưới dạng **tham số có kiểu**, bảng tạm hoặc bảng giá trị. Tránh nối trực tiếp một chuỗi người dùng nhập vào câu SQL vì có rủi ro cú pháp và SQL injection.

Ví dụ PostgreSQL giả sử ứng dụng ràng buộc tham số **:selected_product_ids** có kiểu **text[]** thông qua driver hoặc framework phù hợp:

~~~sql
WITH selected_products AS (
    SELECT DISTINCT product_id
    FROM unnest(:selected_product_ids::text[]) AS u(product_id)
),
eligible_lines AS (
    SELECT
        line_id,
        product_id,
        sales_channel,
        net_revenue_vnd
    FROM analytics.fact_order_lines
    WHERE status = 'completed'
      AND is_test IS FALSE
      AND net_revenue_vnd IS NOT NULL
      AND sold_at >= (
          TIMESTAMP '2026-10-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND sold_at < (
          TIMESTAMP '2026-11-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
),
selected_lines AS (
    SELECT e.*
    FROM eligible_lines e
    JOIN selected_products s
      ON e.product_id = s.product_id
),
by_channel AS (
    SELECT
        sales_channel,
        SUM(net_revenue_vnd) AS revenue_vnd
    FROM selected_lines
    GROUP BY sales_channel
),
shares AS (
    SELECT
        sales_channel,
        revenue_vnd,
        SUM(revenue_vnd) OVER () AS total_vnd
    FROM by_channel
)
SELECT
    sales_channel,
    revenue_vnd,
    total_vnd,
    revenue_vnd / NULLIF(total_vnd, 0) AS share_fraction
FROM shares
ORDER BY revenue_vnd DESC, sales_channel;
~~~

**Lưu ý:** Cú pháp **:selected_product_ids** là **ký hiệu tham số của thư viện gọi truy vấn**, không phải biến SQL thuần có sẵn trong cửa sổ psql. Khi chạy trực tiếp trong PostgreSQL cần dùng giá trị mảng hợp lệ hoặc cơ chế tham số tương ứng. Ví dụ này cũng giả định bảng nguồn có đúng tên cột, kiểu dữ liệu và quy tắc đủ điều kiện đã nêu.

**share_fraction = 0,5** nghĩa là **50%**. Đây là định dạng thường thuận tiện cho dashboard áp dụng hiển thị phần trăm.

Nếu người xem đổi lựa chọn từ **P01, P02** sang chỉ **P01**, bước selected_products đổi theo nhưng logic tổng doanh thu và tỷ trọng vẫn giữ nguyên.

### 4.2. Tập sản phẩm chọn trùng và sản phẩm không bán được

- **Người dùng chọn P01 hai lần:** cần **DISTINCT** trong selected_products, nếu không **JOIN** trên danh sách lặp có thể nhân đôi doanh thu P01.
- **Người dùng chọn P04 nhưng P04 không có giao dịch hợp lệ:** kết quả cho P04 không góp doanh thu. Nếu chỉ chọn P04 và không có dòng nào được chọn, truy vấn nhóm theo kênh sẽ trả **0 dòng**; giao diện cần thể hiện **“không có dữ liệu”**, không tùy tiện hiển thị ba kênh cùng 0% hoặc 100%.
- **Người dùng bỏ hết lựa chọn:** phải có quy ước giao diện: “không chọn gì” nghĩa là **tất cả sản phẩm** hay **không sản phẩm nào**? Hai cách hiểu dẫn đến tập \(S\) khác nhau. Không cho SQL tự quyết định thay người dùng.
- **Không có doanh thu nhưng vẫn muốn hiển thị mọi kênh:** có thể bắt đầu từ bảng danh mục kênh và **LEFT JOIN** kết quả doanh thu. Khi mẫu số bằng 0, tỷ trọng phải là **NULL/N/A**, trong khi doanh thu của kênh không phát sinh có thể hiển thị 0. Không được biến một tỷ trọng chưa xác định thành kết luận “kênh chiếm 0%”.
- **Doanh thu sau điều chỉnh có tổng bằng 0:** dù có dòng giao dịch, tỷ trọng trên tổng bằng 0 vẫn **không xác định**. Dùng **NULLIF** và cảnh báo dữ liệu.

### 4.3. Giữ cùng phạm vi thời gian và điều kiện kinh doanh

Tử số và mẫu số phải thống nhất về:

- Kỳ báo cáo và múi giờ.
- Điều kiện giao dịch đủ điều kiện (hoàn tất, thử nghiệm, xóa logic nếu có).
- Loại tiền và cách đổi ngoại tệ (nếu nhiều đơn vị tiền).
- Cách ghi nhận hoàn tiền, chiết khấu và điều chỉnh.
- Cấp hạt dữ liệu (*grain*): dòng hàng, đơn hàng hay sự kiện sổ cái.
- Phiên bản dữ liệu hoặc ngày chốt.

Ví dụ, lấy tử số từ **doanh thu tháng 10** nhưng mẫu số từ **doanh thu cả năm**, hoặc lấy tử số sau hoàn tiền và mẫu số trước hoàn tiền, sẽ tạo một tỷ trọng **sai ý nghĩa** dù phép chia SQL chạy thành công.

## 5. Ba mẫu số cho ra ba câu chuyện khác nhau

Dữ liệu của ba sản phẩm P01, P02, P03 trong ví dụ có tổng doanh thu hợp lệ:

| Kênh | P01 + P02 | P03 | Mọi sản phẩm |
| --- | ---: | ---: | ---: |
| Web | 200.000 | 300.000 | **500.000** |
| App | 300.000 | 200.000 | **500.000** |
| Partner | 100.000 | 100.000 | **200.000** |
| **Tổng** | **600.000** | **600.000** | **1.200.000** |

### 5.1. A — Tỷ trọng kênh trong nhóm sản phẩm chọn

\[
\frac{\text{Doanh thu kênh từ P01, P02}}
{\text{Doanh thu mọi kênh từ P01, P02}}.
\]

- Web: \(200.000/600.000=33{,}33\%\).
- App: \(300.000/600.000=50\%\).
- Partner: \(100.000/600.000=16{,}67\%\).
- **Tổng: 100%**.

Đây là KPI mục tiêu của bài.

### 5.2. B — Tỷ trọng phần được chọn trên doanh thu của mọi sản phẩm

\[
\frac{\text{Doanh thu kênh từ P01, P02}}
{\text{Doanh thu mọi kênh từ P01, P02, P03}}.
\]

- Web: \(200.000/1.200.000=16{,}67\%\).
- App: \(300.000/1.200.000=25\%\).
- Partner: \(100.000/1.200.000=8{,}33\%\).
- **Tổng ba phần: 50%**, vì P01 và P02 chỉ tạo ra 50% tổng doanh thu mọi sản phẩm.

Các giá trị này có thể hữu ích để đo mức đóng góp vào toàn công ty, nhưng **không phải cơ cấu kênh bên trong tập sản phẩm đã chọn**.

### 5.3. C — Phần doanh thu được chọn trong tổng doanh thu từng kênh

\[
\frac{\text{Doanh thu kênh từ P01, P02}}
{\text{Doanh thu chính kênh đó từ mọi sản phẩm}}.
\]

- Web: \(200.000/500.000=40\%\).
- App: \(300.000/500.000=60\%\).
- Partner: \(100.000/200.000=50\%\).

Ba tỷ lệ cộng thành **150%**. Điều này **không sai** nếu câu hỏi là “Bao nhiêu phần trăm doanh thu của **chính kênh đó** đến từ P01 và P02?”, bởi mỗi kênh có một mẫu số riêng. Nhưng không được đưa ba con số vào biểu đồ cơ cấu kênh và kỳ vọng chúng cộng thành 100%.

### 5.4. Trường hợp người xem chọn cả ba sản phẩm

Khi \(S=\{P01,P02,P03\}\), KPI A cho:

- Web: \(500.000/1.200.000\approx41{,}67\%\).
- App: \(500.000/1.200.000\approx41{,}67\%\).
- Partner: \(200.000/1.200.000\approx16{,}67\%\).

Hai kênh Web và App lúc này bằng nhau, **khác kết luận App dẫn đầu khi chỉ chọn P01 và P02**. Vì vậy mọi ảnh chụp kết quả cần kèm **danh sách sản phẩm đang chọn**. Không nên xem sự thay đổi tỷ trọng dưới hai bộ lọc khác nhau là tăng/giảm hiệu quả của kênh.

## 6. Bộ lọc kênh có thể làm mẫu số thay đổi ngoài ý muốn

Người xem có thể bấm vào **App** trong biểu đồ hoặc bật bộ lọc kênh sau khi đã chọn P01 và P02. Khi ấy có **hai cách diễn giải hợp lệ**, cần thống nhất trước:

1. **Xem riêng dòng App nhưng giữ cơ cấu trên tất cả kênh:** vẫn báo App **50%** trên **600.000 VND**. Bộ lọc kênh chỉ làm **ẩn các dòng khác khi hiển thị**.
2. **Tính lại tỷ trọng trong những kênh đang được chọn:** nếu chỉ còn App, App thành **100%** trên **300.000 VND**. Đây là KPI khác: cơ cấu **trong tập kênh được chọn**.

Với yêu cầu chính “tỷ trọng doanh thu từng kênh của nhóm sản phẩm người xem chọn”, bài học lấy **cách 1**: **chọn sản phẩm làm thay đổi tập giao dịch của cả tử số và mẫu số; chọn kênh để xem một dòng không làm thay đổi mẫu số tất cả kênh**.

### Thứ tự thao tác SQL rất quan trọng

- **Đúng:** lọc tập sản phẩm và điều kiện nghiệp vụ → tính tổng doanh thu của **mọi kênh** → tính tỷ trọng → **sau cùng** mới giới hạn dòng hiển thị thành App.
- **Sai nếu mục tiêu là cách 1:** lọc nguồn dữ liệu **WHERE sales_channel = 'App'** ngay từ đầu rồi mới **SUM(...) OVER ()**. Khi đó mẫu số chỉ còn App, nên App nhận **100%**.

Trong truy vấn sản xuất ở mục 4, nếu cần trả về **chỉ kênh App nhưng vẫn giữ mẫu số toàn bộ**, có thể bọc SELECT cuối thành một CTE **all_channel_shares** và đặt **WHERE sales_channel = 'App'** ở truy vấn **ngoài cùng** sau khi đã tính **total_vnd**.

Với công cụ BI, cùng vấn đề xuất hiện khi bộ lọc từ biểu đồ hoặc slicer vô tình tác động cả tử và mẫu. Nguyên tắc độc lập công cụ: **mẫu số của KPI A bỏ ngữ cảnh dòng kênh, vẫn giữ ngữ cảnh sản phẩm và các bộ lọc kinh doanh còn lại**. Không xóa toàn bộ bộ lọc chỉ để “lấy tổng”.

## 7. Đối soát kết quả và bẫy JOIN làm sai doanh thu

Trước khi dùng tỷ trọng cho báo cáo, cần đối soát ít nhất bốn điều:

1. **Tổng doanh thu của các kênh bằng doanh thu tập sản phẩm đã chọn:** trong ví dụ \(200.000+300.000+100.000=600.000\) VND.
2. **Số dòng hợp lệ khớp phạm vi:** với P01 và P02, có **6 dòng bán hợp lệ** (L01, L02, L04, L05, L07, L08); L10–L12 không được tính.
3. **Tỷ trọng trước làm tròn có tổng bằng 1 hoặc 100%** khi tổng dương, các kênh là các nhóm loại trừ nhau và không có doanh thu thất lạc.
4. **Đổi lựa chọn sản phẩm có kết quả đúng:** P01 riêng có tổng 350.000 VND; P02 riêng có tổng 250.000 VND; cả ba sản phẩm có tổng 1.200.000 VND.

### 7.1. Không nhân bản dòng doanh thu khi nối bảng

Giả sử có bảng gắn thẻ sản phẩm (*product_tags*) chứa **nhiều thẻ cho mỗi sản phẩm**. Nếu JOIN trực tiếp fact_order_lines với product_tags rồi SUM doanh thu, một dòng bán P01 có thể được đếm hai lần vì P01 có hai thẻ.

Cách xử lý:

- Nếu chỉ cần biết sản phẩm có thuộc lựa chọn không, dùng **JOIN với tập product_id duy nhất** hoặc **WHERE EXISTS** thay vì JOIN bảng nhiều dòng/sản phẩm.
- Nếu phân tích theo nhiều thẻ, phải thiết kế quy tắc **phân bổ doanh thu** hoặc chấp nhận rằng tổng theo thẻ không cộng được thành tổng đơn hàng.
- Kiểm tra khóa **line_id** trước và sau JOIN; khi kỳ vọng một dòng trên một line_id, số dòng tăng là cảnh báo.

Ví dụ **WHERE EXISTS** cho tình huống người xem đã gửi danh sách mã, thay cho JOIN một bảng lựa chọn có thể trùng:

~~~sql
-- Đoạn WHERE bổ sung trong truy vấn từ fact_order_lines.
WHERE EXISTS (
    SELECT 1
    FROM selected_products s
    WHERE s.product_id = fact_order_lines.product_id
)
~~~

Đây là **mẫu điều kiện trong một truy vấn**, không phải câu SQL hoàn chỉnh đứng riêng. Điều kiện EXISTS không nhân dòng giao dịch dù selected_products có nhiều bản ghi cùng mã; đối với phân tích thực tế vẫn nên làm sạch danh sách sản phẩm chọn.

### 7.2. Phân loại kênh chưa xác định

Nếu có dòng **sales_channel = NULL**, **GROUP BY sales_channel** trong PostgreSQL vẫn tạo nhóm NULL. Không nên xóa nhóm này khỏi doanh thu tổng chỉ vì muốn biểu đồ có tên kênh đẹp: điều đó có thể làm mất phần doanh thu của tập đã chọn và khiến cơ cấu thiếu minh bạch.

Có thể đặt tên hiển thị **Unknown** bằng **COALESCE(sales_channel, 'Unknown')** trước khi nhóm, đồng thời theo dõi **doanh thu chưa phân loại**. Nếu chính sách loại kênh Unknown khỏi KPI, phải loại nhất quán ở cả tử và mẫu và ghi rõ phạm vi kết quả.

### 7.3. Doanh thu âm, hoàn tiền và số làm tròn

- Nếu dữ liệu có **hoàn tiền âm**, tổng doanh thu có thể thấp hơn tổng các bán hàng dương. Khi tổng bằng 0, tỷ trọng **không xác định**; khi kênh có doanh thu âm, tỷ trọng của kênh có thể âm. Hãy kiểm tra **định nghĩa doanh thu thuần** thay vì tự đổi âm thành 0.
- Nếu chỉ tính **doanh thu đã hoàn tất trong kỳ** nhưng hoàn tiền phát sinh ở kỳ sau, cần xác định chính sách báo cáo có tính lại kỳ cũ không và nguồn dữ liệu là **snapshot tại ngày chốt** hay trạng thái hiện tại.
- **Làm tròn ở bước cuối**: những tỷ trọng chính xác cộng thành 100%, nhưng các tỷ trọng đã làm tròn hai chữ số có thể cộng thành 99,99% hoặc 100,01%. Không dùng sai lệch làm tròn nhỏ để kết luận mất doanh thu.

## 8. Kiểm tra chéo nhanh bằng Python hoặc R

Đây không phải thay thế SQL: mục tiêu là **kiểm chứng đại lượng đích** và tạo bước kiểm tra độc lập trước khi đưa tỷ trọng sang báo cáo sâu.

### Python

~~~python
from collections import defaultdict

# Chỉ các dòng đã đủ điều kiện của tháng 10/2026.
rows = [
    ("Web", "P01", 120_000),
    ("Web", "P02", 80_000),
    ("Web", "P03", 300_000),
    ("App", "P01", 180_000),
    ("App", "P02", 120_000),
    ("App", "P03", 200_000),
    ("Partner", "P01", 50_000),
    ("Partner", "P02", 50_000),
    ("Partner", "P03", 100_000),
]

selected_products = {"P01", "P02"}
revenue_by_channel = defaultdict(int)

for channel, product_id, revenue_vnd in rows:
    if product_id in selected_products:
        revenue_by_channel[channel] += revenue_vnd

selected_total = sum(revenue_by_channel.values())

assert selected_total == 600_000
assert dict(revenue_by_channel) == {
    "Web": 200_000,
    "App": 300_000,
    "Partner": 100_000,
}

if selected_total == 0:
    print("Tỷ trọng không xác định: mẫu số bằng 0")
else:
    for channel, revenue_vnd in sorted(
        revenue_by_channel.items(), key=lambda item: (-item[1], item[0])
    ):
        print(f"{channel}: {100 * revenue_vnd / selected_total:.2f}%")
~~~

Kết quả:

~~~text
App: 50.00%
Web: 33.33%
Partner: 16.67%
~~~

### R

~~~r
sales <- data.frame(
  channel = c("Web", "Web", "Web", "App", "App", "App",
              "Partner", "Partner", "Partner"),
  product_id = rep(c("P01", "P02", "P03"), times = 3),
  revenue_vnd = c(120000, 80000, 300000,
                  180000, 120000, 200000,
                  50000, 50000, 100000)
)

selected_products <- c("P01", "P02")
selected <- sales[sales$product_id %in% selected_products, ]

by_channel <- aggregate(
  revenue_vnd ~ channel, data = selected, FUN = sum
)
selected_total <- sum(by_channel$revenue_vnd)

stopifnot(selected_total == 600000)

if (selected_total == 0) {
  print("Tỷ trọng không xác định: mẫu số bằng 0")
} else {
  by_channel$share_pct <- 100 * by_channel$revenue_vnd / selected_total
  by_channel <- by_channel[
    order(-by_channel$revenue_vnd, by_channel$channel), ]
  print(by_channel)
}
~~~

Khi dùng dữ liệu thật, hãy kiểm tra SQL, Python và R dùng **cùng ảnh chụp dữ liệu, cùng bộ mã sản phẩm, cùng kỳ báo cáo và cùng quy tắc hoàn tiền**. Khác biệt kết quả thường đến từ sai khác về bộ lọc, đơn vị dữ liệu hoặc kiểu JOIN, không đơn thuần do ngôn ngữ tính toán.

## 9. Từ biểu đồ tỷ trọng đến khuyến nghị kinh doanh

Tỷ trọng là **chỉ số cơ cấu**, không mặc nhiên là chỉ số hiệu quả.

Ví dụ, App chiếm **50% doanh thu của P01 và P02**. Từ đó có thể đặt câu hỏi tiếp:

- App có **nhiều khách đủ điều kiện hơn** nên doanh thu cao, hay có **tỷ lệ chuyển đổi** tốt hơn?
- Giá trị đơn hàng trung bình của hai sản phẩm trên App có khác Web không?
- Chi phí thu hút khách, chiết khấu, phí nền tảng và tỷ lệ hoàn tiền có khác nhau giữa các kênh không?
- Nếu nhóm sản phẩm được chọn thay đổi, thứ hạng kênh có ổn định không?
- Sự thay đổi tỷ trọng theo thời gian có do **thay đổi cơ cấu sản phẩm** hay thay đổi hành vi người dùng?

Một kế hoạch phân tích có căn cứ có thể kết hợp:

| Mục tiêu | Phép đo bổ sung | Cảnh báo diễn giải |
| --- | --- | --- |
| Xem quy mô | Doanh thu tuyệt đối của mỗi kênh trong tập sản phẩm | Tổng cao có thể chỉ vì lượng khách lớn |
| So sánh hiệu quả | Doanh thu trên người dùng đủ điều kiện, tỷ lệ chuyển đổi hoặc doanh thu trên đơn hàng | Mẫu số phải cùng định nghĩa và thời gian |
| Đánh giá chất lượng | Hoàn tiền/đơn hàng, khiếu nại/1.000 đơn, biên lợi nhuận nếu có | Doanh thu cao không đồng nghĩa lợi nhuận cao |
| Phân tích xu hướng | Tỷ trọng kênh theo tuần/tháng với cùng tập sản phẩm hoặc cơ chế tách hiệu ứng mix | Nếu lựa chọn sản phẩm thay đổi giữa kỳ, so sánh trực tiếp dễ sai |
| Kiểm định tác động | Thử nghiệm hoặc phương pháp nhân quả phù hợp với đơn vị phân nhóm | Tỷ trọng quan sát không chứng minh kênh gây thay đổi |
| Dự báo | Dự báo doanh thu theo kênh và tập sản phẩm, có sai số ngoài mẫu | Kết quả dự báo phụ thuộc vào lựa chọn sản phẩm tại thời điểm dự báo |

Khi phân tích bằng Python/R, nên giữ cả **doanh thu từng kênh**, **tổng doanh thu sản phẩm đã chọn**, **tỷ trọng** và **quy mô mẫu**. Chỉ lưu tỷ trọng phần trăm sẽ khiến khó phát hiện một kênh “tăng tỷ trọng” vì kênh khác giảm doanh thu tuyệt đối.

## 10. Bảng kiểm trước khi bàn giao dashboard

| Kiểm tra | Câu hỏi kiểm toán |
| --- | --- |
| **Định nghĩa KPI** | Đây là tỷ trọng kênh trong **sản phẩm đã chọn** hay tỷ trọng trên tất cả sản phẩm? |
| **Tập chọn sản phẩm** | Chọn trùng có nhân bản dữ liệu không? Không chọn gì có nghĩa “tất cả” hay “không có”? |
| **Bộ lọc nghiệp vụ** | Tử và mẫu có cùng trạng thái, kỳ, múi giờ, đơn vị tiền, xử lý test và hoàn tiền? |
| **Bộ lọc kênh** | Chọn App để xem dòng App có vô tình làm mẫu số chỉ còn App? |
| **Cấp độ dữ liệu** | Bảng ở cấp dòng bán, đơn hay bút toán? JOIN có nhân bản doanh thu? |
| **Kênh bị thiếu** | Doanh thu kênh Unknown có được xử lý theo cùng một quy tắc? |
| **Tổng bằng 0** | Báo cáo có hiển thị N/A và giải thích khi tỷ trọng không xác định? |
| **Đối soát** | Tổng doanh thu các kênh bằng doanh thu của tập sản phẩm chọn? |
| **Làm tròn** | Số tiền và tỷ trọng chỉ được làm tròn lúc hiển thị? |
| **Truy xuất lại** | Có lưu tập sản phẩm chọn, khoảng thời gian, ngày chốt và phiên bản truy vấn? |

Để báo cáo có thể tái lập, mỗi lần xuất dữ liệu nên kèm ít nhất **bộ product_id được chọn**, **thời điểm bắt đầu/kết thúc**, **múi giờ**, **định nghĩa doanh thu**, **ngày chốt dữ liệu** và **mã phiên bản truy vấn**.

## 11. Bài tập thực hành

Các bài dưới đây chỉ dùng **dữ liệu giả lập L01–L12** ở mục 2, không ghép với tình huống khác.

### Bài 1 — Tính đúng mẫu số

Người xem chọn **P01 và P02**. Hãy tính doanh thu và tỷ trọng của Web, App, Partner. Nếu người phân tích dùng mẫu số doanh thu của **P01, P02, P03** thì ba tỷ trọng sẽ thay đổi thế nào, và chúng có còn là KPI người xem yêu cầu không?

### Bài 2 — Thay đổi bộ lọc sản phẩm

Người xem chỉ chọn **P01**. Tính tổng doanh thu và tỷ trọng mỗi kênh. Sau đó chọn **P01, P02, P03**; tính lại tỷ trọng và nêu một lý do không thể kết luận App giảm hiệu quả chỉ vì tỷ trọng thay đổi.

### Bài 3 — Giải thích ba công thức

Từ cùng bảng dữ liệu, giải thích ý nghĩa và tính giá trị cho App khi:

- (a) mẫu số là doanh thu P01 và P02 của mọi kênh;
- (b) mẫu số là doanh thu P01, P02, P03 của mọi kênh;
- (c) mẫu số là tổng doanh thu **của App** từ mọi sản phẩm.

Công thức nào phù hợp để tạo **biểu đồ tròn cơ cấu kênh** khi chỉ chọn P01 và P02?

### Bài 4 — Tìm lỗi trong SQL và bộ lọc

Một truy vấn tính doanh thu theo kênh sau khi đã chọn P01, P02, nhưng **lọc chỉ App trước khi tính SUM(...) OVER ()**, nên App luôn hiện 100%. Hãy nêu nguyên nhân, mô tả vị trí đúng của bộ lọc kênh nếu chỉ muốn hiển thị App mà vẫn giữ tỷ trọng trên mọi kênh.

### Bài 5 — Dữ liệu thiếu và JOIN nhân bản

Sản phẩm P01 có **hai dòng thẻ** trong bảng product_tags. Một người JOIN fact_order_lines với product_tags rồi tính SUM doanh thu, không kiểm tra quan hệ nối. Điều gì có thể xảy ra? Nêu hai cách ngăn lỗi và hai phép kiểm tra sau JOIN.

### Gợi ý tự đối chiếu

1. **Bài 1:** Tổng P01+P02 bằng **600.000 VND**; Web **200.000 (33,33%)**, App **300.000 (50%)**, Partner **100.000 (16,67%)**. Nếu dùng mẫu số **1.200.000**, ba tỷ trọng lần lượt **16,67%, 25%, 8,33%**, cộng thành **50%**. Đó là mức đóng góp vào **mọi sản phẩm**, không phải cơ cấu trong sản phẩm đã chọn.
2. **Bài 2:** Chỉ P01: tổng **350.000 VND**; Web **120.000/350.000 ≈ 34,29%**, App **180.000/350.000 ≈ 51,43%**, Partner **50.000/350.000 ≈ 14,29%**. Chọn cả ba sản phẩm: Web **41,67%**, App **41,67%**, Partner **16,67%**. Tập sản phẩm và cơ cấu doanh thu đã thay đổi; tỷ trọng không đủ chứng minh thay đổi hiệu quả.
3. **Bài 3:** App (a) **300.000/600.000 = 50%**; (b) **300.000/1.200.000 = 25%**; (c) **300.000/500.000 = 60%**. **(a)** phù hợp biểu đồ tròn cơ cấu kênh cho P01, P02.
4. **Bài 4:** Lọc App trước cửa sổ chỉ để lại **một kênh** nên mẫu số bằng tử số. Phải tính doanh thu các kênh và **mẫu số 600.000** trước, sau đó lọc dòng hiển thị **sales_channel = 'App'** ở lớp SELECT ngoài cùng; App vẫn là **50%**.
5. **Bài 5:** Doanh thu P01 có thể bị **đếm hai lần** do JOIN một-nhiều. Có thể JOIN danh sách product_id đã DISTINCT hoặc dùng **EXISTS**, hoặc tổng hợp bảng nhiều dòng theo sản phẩm trước khi JOIN. So sánh **số line_id duy nhất / số dòng trước-sau JOIN** và **tổng doanh thu trước-sau JOIN** để phát hiện sai lệch.

## Kết luận

Khi người xem chỉ chọn một số sản phẩm, tỷ trọng doanh thu từng kênh phải được tính từ **doanh thu kênh của những sản phẩm đã chọn chia cho tổng doanh thu của chính những sản phẩm đó trên tất cả kênh**. Với SQL, hãy **lọc sản phẩm và điều kiện nghiệp vụ trước**, **GROUP BY kênh**, dùng **SUM(...) OVER ()** để tạo một mẫu số chung, sau đó mới tính phần trăm và điều chỉnh dòng hiển thị. Kiểm tra tổng doanh thu, đơn vị dữ liệu, bộ lọc kênh và trường hợp mẫu số bằng 0 giúp báo cáo phản ánh đúng cơ cấu kinh doanh, tạo nền tảng tin cậy cho phân tích sâu và khuyến nghị bằng Python hoặc R.
