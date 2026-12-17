# Phân khúc khách hàng, sản phẩm và địa bàn theo tiêu chí nghiệp vụ

## 1. Phân khúc giúp đưa quyết định kinh doanh tốt hơn như thế nào?

Một báo cáo chỉ ghi “doanh thu tháng này đạt 5,3 triệu VND” trả lời **điều gì đã xảy ra** nhưng chưa chỉ ra **nên hành động ở đâu**. Nếu chia doanh thu thành các nhóm có ý nghĩa, doanh nghiệp có thể phát hiện một số khách hàng tạo phần lớn giá trị, nhóm sản phẩm đóng góp chính hoặc khu vực cần cải thiện hiệu suất. **Phân khúc (segmentation)** là cách tạo nhóm đối tượng dựa trên quy tắc có thể giải thích và kiểm tra, không chỉ là thao tác thêm bộ lọc vào biểu đồ.

Trong chương **Phân tích kinh doanh** của module **BUSINESS_INTELLIGENCE**, phân khúc là cầu nối giữa việc **chuẩn hóa chỉ số**, **mô hình dữ liệu** và **ra quyết định bằng dashboard**. Một phân khúc hữu ích cần xác định được đối tượng, tiêu chí xếp nhóm, kỳ đo, người sở hữu, chỉ số dùng để đánh giá và hành động tương ứng. Các tiêu chí đó phải được dùng nhất quán khi lập báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**.

Ba trục phổ biến:

| Trục phân khúc | Đối tượng được gán nhóm | Ví dụ tiêu chí | Quyết định có thể hỗ trợ |
|---|---|---|---|
| **Khách hàng** | Một khách hàng hoặc tài khoản hợp lệ | Giá trị mua, tần suất mua, thời gian từ lần mua gần nhất, kênh | Ưu tiên chăm sóc, đo giữ chân, thiết kế ưu đãi phù hợp. |
| **Sản phẩm** | SKU, nhóm sản phẩm hoặc danh mục | Doanh thu, số lượng bán, biên lợi nhuận, tốc độ luân chuyển | Tập trung nguồn lực, quản trị danh mục, tồn kho và biên lợi nhuận. |
| **Địa bàn** | Khu vực bán hàng, cửa hàng, địa bàn giao hàng hoặc nơi cư trú | Doanh thu, tăng trưởng, số cửa hàng hoạt động, khả năng phục vụ | Phân bổ nguồn lực địa phương, tìm điểm nghẽn mạng lưới. |

**Không có một kiểu phân khúc đúng cho mọi câu hỏi.** Phân khúc theo doanh thu khác phân khúc theo lợi nhuận; phân khúc theo địa bàn bán hàng khác địa bàn sinh sống của khách. Chọn sai đối tượng hoặc đơn vị đo có thể dẫn đến kết luận sai dù phép tính số học đúng.

Sau bài này, người học có thể: (1) viết quy tắc phân khúc bằng ngôn ngữ nghiệp vụ; (2) xây nhóm **loại trừ nhau** hoặc **nhãn chồng lặp** theo mục đích; (3) tính và đối soát các nhóm bằng SQL; (4) phân tích đồng thời khách hàng × sản phẩm × địa bàn; (5) đưa kết quả vào dashboard có trạng thái dữ liệu, quyền truy cập và lịch cập nhật rõ ràng.

## 2. Quy trình thiết kế phân khúc trước khi viết SQL

Đừng bắt đầu bằng việc tự đặt ngưỡng “khách VIP từ một triệu đồng”. Hãy đi từ câu hỏi quyết định và dữ liệu có thể đo.

1. **Nêu câu hỏi và hành động:** ví dụ, tìm khách cần chăm sóc lại, SKU đóng góp doanh thu chính, hay địa bàn đang có tỷ lệ hoàn cao. Nếu không có hành động, phân nhóm có thể chỉ làm báo cáo phức tạp hơn.
2. **Chọn đối tượng và grain:** một `customer_id`, một `product_id`, một `region_code`, hay một giao dịch? Quy tắc xếp nhóm phải gán đúng cấp đối tượng.
3. **Chốt KPI và phạm vi:** doanh thu gộp/thuần, đơn thanh toán, biên lợi nhuận, số sản phẩm bán; thời điểm ghi nhận, đơn vị tiền, tập trạng thái hợp lệ và xử lý hoàn tiền.
4. **Chốt kỳ và thời điểm quan sát:** “khách giá trị cao trong tháng 6” khác “khách giá trị cao trong 12 tháng kết thúc ngày 30/6”. Lưu cả kỳ quan sát và `as_of` để tái hiện kết quả.
5. **Định nghĩa ranh giới nhóm:** giá trị tại ngưỡng nằm nhóm nào; xử lý NULL, không có giao dịch, khách mới và giá trị âm ra sao; nhóm có phải bao phủ toàn bộ đối tượng hay không?
6. **Kiểm tra với nghiệp vụ:** thử vài trường hợp ở biên, xem nhóm có quy mô và hành động hợp lý không; ghi lại người duyệt và phiên bản tiêu chí.
7. **Đo hiệu quả:** theo dõi KPI trước/sau triển khai, khả năng ổn định của nhóm và rủi ro chệch mẫu. Chỉ thấy một nhóm có doanh thu cao **không chứng minh** một ưu đãi dành cho nhóm đó sẽ tạo thêm doanh thu.

### Loại trừ nhau hay chồng lặp?

- **Phân khúc loại trừ nhau (mutually exclusive):** mỗi khách thuộc đúng một nhóm giá trị tại một kỳ, ví dụ Cao/Trung bình/Thấp. Nếu còn nhóm chưa đủ thông tin, cũng phải quy định rõ. Cách này phù hợp chia doanh thu và đếm khách theo nhóm **không chồng lặp**.
- **Nhãn chồng lặp (multi-label):** một khách có thể đồng thời là “mua điện tử”, “mua phụ kiện”, “mua nhiều kênh”. Dùng để hiểu hành vi, nhưng **không được cộng số khách giữa các nhãn** như các nhóm loại trừ nhau.
- **Phân cấp:** ngành hàng → nhóm → SKU hoặc miền → khu vực → cửa hàng; đòi hỏi quan hệ cha–con hợp lệ. Không coi “khách hàng → SKU” là một cây cha–con vì một khách có thể mua nhiều SKU.

Một hợp đồng phân khúc nên có tên/ID ổn định, mô tả nghiệp vụ, tập đối tượng, công thức, khoảng hiệu lực, timezone, phiên bản, người sở hữu, lịch cập nhật và cách xử lý dữ liệu đến muộn.

## 3. Chuẩn bị dữ liệu và phép đo đúng grain

Giả sử hệ thống bán hàng có mô hình đơn giản:

| Bảng | Grain | Trường quan trọng |
|---|---|---|
| `FactSalesLine` | Một dòng sản phẩm trong đơn | `order_id`, `line_id`, `customer_id`, `product_id`, `store_key`, `business_date`, `net_amount_vnd`. |
| `DimCustomer` | Một khách hoặc một phiên bản thuộc tính khách | `customer_id`, trạng thái, ngày bắt đầu quan hệ và thuộc tính được phép phân tích. |
| `DimProduct` | Một phiên bản SKU hợp lệ theo thời gian | `product_key`, `product_id`, nhóm/ngành hàng, trạng thái. |
| `DimStore` | Một phiên bản cửa hàng hợp lệ theo thời gian | `store_key`, `store_id`, `region_code`, mốc hiệu lực. |
| `DimDate` | Một ngày kinh doanh | `date_key`, năm, tháng-năm, quý, lịch tài chính. |

Tại grain dòng hàng, `SUM(net_amount_vnd)` có thể cộng được theo sản phẩm/khu vực khi tiền đã được phân bổ đúng đến từng dòng và **không có dòng bị nhân đôi do JOIN**. Ngược lại, `COUNT(*)` là số dòng hàng, **không phải số đơn hay số khách**. Tùy câu hỏi cần dùng `COUNT(DISTINCT order_id)` hoặc `COUNT(DISTINCT customer_id)` trên tập dữ liệu đã xác nhận.

Ví dụ, một đơn mua hai sản phẩm sẽ có hai dòng. Nếu lấy `COUNT(*)` để tính tần suất mua của khách, đơn này bị tính thành hai lần. Nếu nối một bảng khách có nhiều phiên bản theo `customer_id` mà không xét hiệu lực, **doanh thu cũng bị nhân**. Những lỗi này sẽ lan vào tất cả nhóm phân khúc.

### Dữ liệu tối thiểu phải đáng tin

Trước khi xếp nhóm, kiểm tra: tính duy nhất `order_id + line_id`, khóa khách và sản phẩm, chính sách các đơn hợp lệ, ngày kinh doanh, đơn vị VND, điều chỉnh giảm giá/hoàn và tỷ lệ bản ghi thiếu dimension. **Dòng đơn không có `customer_id`** cần được quản lý riêng; không được tự tạo một “khách duy nhất” cho mọi dòng NULL rồi dùng để kết luận hành vi khách hàng. Nếu nguồn chưa đủ dữ liệu tại giờ chốt, nhãn phân khúc có thể là tạm tính.

## 4. Bộ dữ liệu xuyên suốt để đối chiếu ba trục phân khúc

Đây là **dữ liệu giả định phục vụ học tập**, không phải dữ liệu thực tế. Một doanh nghiệp có **8 đơn đã thanh toán**, gồm **10 dòng hàng** của **6 khách hàng** trong tháng **06/2026**. Ngày kinh doanh xác định theo **Asia/Ho_Chi_Minh** và đổi lúc 00:00. Mỗi đơn thuộc một cửa hàng/khu vực duy nhất, mỗi dòng thuộc đúng một SKU; số tiền VND là doanh thu thuần được phân bổ đến dòng hàng, đã thống nhất chính sách giảm giá và không có hoàn tiền, thuế/phí phải điều chỉnh thêm. Mọi bản ghi đều hợp lệ, không trùng và đã đối soát cho kỳ.

| Ngày | Đơn | Khách | Địa bàn bán | SKU | Nhóm sản phẩm | Doanh thu thuần (VND) |
|---|---|---|---|---|---|---:|
| 02/06 | O101 | C01 | Bắc | P_A | Điện tử | 800.000 |
| 02/06 | O101 | C01 | Bắc | P_B | Phụ kiện | 200.000 |
| 03/06 | O102 | C02 | Bắc | P_B | Phụ kiện | 300.000 |
| 05/06 | O103 | C03 | Trung | P_C | Gia dụng | 700.000 |
| 08/06 | O104 | C04 | Nam | P_A | Điện tử | 1.000.000 |
| 08/06 | O104 | C04 | Nam | P_B | Phụ kiện | 200.000 |
| 15/06 | O105 | C01 | Bắc | P_C | Gia dụng | 500.000 |
| 17/06 | O106 | C05 | Nam | P_D | Điện tử | 900.000 |
| 20/06 | O107 | C06 | Trung | P_B | Phụ kiện | 100.000 |
| 29/06 | O108 | C04 | Nam | P_C | Gia dụng | 600.000 |

**Các số chuẩn để đối soát:**

| Chỉ số | Kết quả | Phương pháp |
|---|---:|---|
| Tổng doanh thu thuần | **5.300.000 VND** | Cộng 10 dòng hợp lệ. |
| Số dòng hàng | **10** | Đếm `order_id + line_id`. |
| Số đơn | **8** | 8 `order_id` phân biệt. |
| Số khách có mua | **6** | 6 `customer_id` phân biệt. |
| Giá trị đơn bình quân (AOV) | **662.500 VND/đơn** | 5.300.000 / 8; không chia cho 10 dòng. |

Những kết quả tiếp theo phải cộng hoặc tổng hợp lại được về các số chuẩn này **khi các nhóm không chồng lặp**. Với phân khúc chồng lặp, cần đếm lại distinct ở cấp cao thay vì cộng các số distinct của nhóm con.

## 5. Phân khúc khách hàng theo giá trị mua trong kỳ

Đầu tiên chọn một quy tắc **loại trừ nhau** dựa trên **tổng doanh thu thuần mỗi khách trong tháng 6**. Giả định nhóm nghiệp vụ dùng các ngưỡng minh họa sau (không phải tiêu chuẩn chung):

| Nhóm | Điều kiện doanh thu thuần mỗi khách trong kỳ | Mục đích phân tích |
|---|---|---|
| **Giá trị cao** | `revenue_vnd >= 1.200.000` | Theo dõi đóng góp, mức tập trung và chất lượng phục vụ. |
| **Giá trị trung bình** | `500.000 <= revenue_vnd < 1.200.000` | Phân tích khả năng mua thêm và duy trì mua. |
| **Giá trị thấp** | `0 <= revenue_vnd < 500.000` | Đánh giá mức dùng thử và chi phí phục vụ. |
| **Cần xem xét** | Tổng âm, thiếu dữ liệu quan trọng hoặc không xác định theo quy tắc | Không ép vào nhóm “Thấp” khi ý nghĩa số chưa rõ. |

Đối với bảng minh họa, doanh thu khách đều dương; mỗi khách thuộc một trong ba nhóm đầu.

| Khách | Số đơn duy nhất | Doanh thu thuần (VND) | Nhóm |
|---|---:|---:|---|
| C01 | 2 | **1.500.000** | Cao |
| C02 | 1 | **300.000** | Thấp |
| C03 | 1 | **700.000** | Trung bình |
| C04 | 2 | **1.800.000** | Cao |
| C05 | 1 | **900.000** | Trung bình |
| C06 | 1 | **100.000** | Thấp |

### 5.1. So sánh quy mô và đóng góp

| Nhóm | Số khách | Doanh thu (VND) | Tỷ trọng doanh thu |
|---|---:|---:|---:|
| Cao | 2 | 3.300.000 | **62,26%** |
| Trung bình | 2 | 1.600.000 | **30,19%** |
| Thấp | 2 | 400.000 | **7,55%** |
| **Tổng** | **6** | **5.300.000** | **100,00%** |

Hai khách nhóm cao đóng góp 3.300.000 / 5.300.000 ≈ **62,26%** doanh thu kỳ. Đây là bằng chứng **mức độ tập trung của doanh thu trong mẫu**, không đủ để kết luận khách có giá trị vòng đời cao hay việc ưu đãi sẽ làm tăng lợi nhuận. Muốn đánh giá lợi nhuận cần dữ liệu biên lợi nhuận, chi phí phục vụ và tác động can thiệp.

**Ngưỡng cần có phiên bản:** nếu tháng tới đội nghiệp vụ đổi mức Cao từ 1,2 triệu lên 1,5 triệu, phải lưu hiệu lực quy tắc. Dashboard kỳ cũ có thể giữ nhóm theo quy tắc tại thời điểm công bố, hoặc phân loại lại theo quy tắc mới nếu mục đích là so sánh đồng nhất; hai phép nhìn này khác nhau và phải gắn nhãn.

### 5.2. SQL PostgreSQL tự chứa để tính nhóm khách

Truy vấn dưới đây tạo đủ **10 dòng hàng** của ví dụ bằng `VALUES`, tổng hợp về **một hàng mỗi khách**, sau đó xếp nhóm bằng `CASE`. Nó có thể chạy độc lập trên PostgreSQL để kiểm tra kết quả.

~~~sql
WITH sales_lines (
    order_id, customer_id, business_date, region_code,
    product_id, category_code, net_amount_vnd
) AS (
    VALUES
        ('O101','C01',DATE '2026-06-02','BAC',  'P_A','DIEN_TU',  800000::numeric),
        ('O101','C01',DATE '2026-06-02','BAC',  'P_B','PHU_KIEN', 200000::numeric),
        ('O102','C02',DATE '2026-06-03','BAC',  'P_B','PHU_KIEN', 300000::numeric),
        ('O103','C03',DATE '2026-06-05','TRUNG','P_C','GIA_DUNG', 700000::numeric),
        ('O104','C04',DATE '2026-06-08','NAM',  'P_A','DIEN_TU', 1000000::numeric),
        ('O104','C04',DATE '2026-06-08','NAM',  'P_B','PHU_KIEN', 200000::numeric),
        ('O105','C01',DATE '2026-06-15','BAC',  'P_C','GIA_DUNG', 500000::numeric),
        ('O106','C05',DATE '2026-06-17','NAM',  'P_D','DIEN_TU',  900000::numeric),
        ('O107','C06',DATE '2026-06-20','TRUNG','P_B','PHU_KIEN', 100000::numeric),
        ('O108','C04',DATE '2026-06-29','NAM',  'P_C','GIA_DUNG', 600000::numeric)
),
customer_metrics AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS paid_orders,
        SUM(net_amount_vnd) AS revenue_vnd,
        MAX(business_date) AS last_order_date
    FROM sales_lines
    WHERE business_date >= DATE '2026-06-01'
      AND business_date < DATE '2026-07-01'
    GROUP BY customer_id
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN revenue_vnd >= 1200000 THEN 'CAO'
            WHEN revenue_vnd >= 500000  THEN 'TRUNG_BINH'
            WHEN revenue_vnd >= 0       THEN 'THAP'
            ELSE 'CAN_XEM_XET'
        END AS segment_code
    FROM customer_metrics
)
SELECT
    segment_code,
    COUNT(*) AS customers,
    SUM(paid_orders) AS customer_order_counts,
    SUM(revenue_vnd) AS segment_revenue_vnd,
    ROUND(
        100 * SUM(revenue_vnd)
        / NULLIF(SUM(SUM(revenue_vnd)) OVER (), 0),
        2
    ) AS revenue_share_pct
FROM segmented
GROUP BY segment_code
ORDER BY
    CASE segment_code
        WHEN 'CAO' THEN 1
        WHEN 'TRUNG_BINH' THEN 2
        WHEN 'THAP' THEN 3
        ELSE 4
    END;
~~~

Kết quả mong đợi: `CAO = 2 khách, 3.300.000 VND`; `TRUNG_BINH = 2 khách, 1.600.000 VND`; `THAP = 2 khách, 400.000 VND`. `SUM(paid_orders)` ở ví dụ bằng **8** vì mỗi đơn thuộc một khách duy nhất và mỗi nhóm khách loại trừ nhau. Đối với hệ thực có nhiều chủ tài khoản trên một đơn hoặc quy tắc quy thuộc khác, không được tự cộng số đơn ở các nhóm khi chưa thống nhất khóa và phân bổ.

**Ranh giới truy vấn:** `sales_lines` chỉ gồm giao dịch hợp lệ để đơn giản hóa. Trên dữ liệu thật, phải lọc đúng trạng thái và thời điểm, khử gửi trùng, xử lý sửa/hoàn và kiểm tra việc một khách có thể đổi ID. Bảng nhóm khách được tính từ giao dịch **có mua trong kỳ**; khách không mua không xuất hiện. Nếu cần tìm khách rời bỏ hoặc ngủ quên, phải bắt đầu từ **tập khách đủ điều kiện** trong `DimCustomer` và `LEFT JOIN` hoạt động mua, thay vì tuyên bố toàn bộ khách đều đã được phân khúc.

## 6. Phân khúc khách hàng theo hành vi: RFM và vòng đời

Giá trị mua theo tháng có ích nhưng không phân biệt một khách vừa chi nhiều hôm qua với khách đã lâu không quay lại. Một bộ tiêu chí khác là **RFM**:

- **R — Recency:** số ngày từ lần mua đủ điều kiện gần nhất đến **ngày tham chiếu**, ví dụ 01/07/2026. Giá trị càng nhỏ nghĩa là vừa mua gần đây hơn.
- **F — Frequency:** số **đơn đủ điều kiện duy nhất** trong cửa sổ quan sát, ví dụ tháng 6, không phải số dòng sản phẩm.
- **M — Monetary:** tổng giá trị mua đủ điều kiện trong cùng cửa sổ quan sát và đơn vị tiền đã chốt.

Với đúng dữ liệu ví dụ, lấy **ngày tham chiếu 01/07/2026** và chỉ dùng giao dịch trong tháng 6:

| Khách | Lần mua gần nhất | R (ngày) | F (đơn) | M (VND) |
|---|---|---:|---:|---:|
| C01 | 15/06 | 16 | 2 | 1.500.000 |
| C02 | 03/06 | 28 | 1 | 300.000 |
| C03 | 05/06 | 26 | 1 | 700.000 |
| C04 | 29/06 | 2 | 2 | 1.800.000 |
| C05 | 17/06 | 14 | 1 | 900.000 |
| C06 | 20/06 | 11 | 1 | 100.000 |

Giá trị R được tính bằng **hiệu ngày lịch** giữa ngày tham chiếu 01/07 và ngày mua gần nhất, không phải số giờ thực trôi qua. Khi nghiệp vụ yêu cầu giờ, phải dùng timestamp chuẩn hóa và timezone rõ ràng.

Có thể chấm R/F/M theo **ngưỡng tuyệt đối** đã được duyệt hoặc chia phân vị từ một tập khách đủ lớn. Với chỉ **6 khách**, chia quintile có thể tạo nhiều nhóm ít quan sát và kết quả không ổn định; không nên tự gán nhãn “VIP/churn” chỉ từ phân vị của bảng mẫu.

**Giới hạn quan trọng:** cửa sổ tháng 6 không biết khách đã từng mua trước tháng 6 hay chưa. Vì vậy không thể suy ra “khách mới” chỉ vì khách xuất hiện lần đầu trong tập tháng 6. Phải tìm **lần mua đầu tiên trên toàn lịch sử được phép truy vấn**, định nghĩa cohort gia nhập, và xử lý khoảng thời gian không có lịch sử. Muốn tính RFM 12 tháng, cần nạp đủ 12 tháng; không thể tuyên bố 12 tháng dựa trên sáu tuần dữ liệu.

### Hành động theo nhu cầu và cách đánh giá

Ví dụ giả thuyết: khách mua thường xuyên nhưng gần đây ít hoạt động có thể cần khảo sát trải nghiệm, trong khi khách mới mua lần đầu cần nội dung hướng dẫn sản phẩm. Đây là **giả thuyết để kiểm tra**, không phải khuyến nghị tự động gửi ưu đãi. Nên đánh giá bằng chỉ số tiếp tục mua, biên lợi nhuận sau ưu đãi, tỷ lệ phản hồi và nhóm so sánh có thiết kế phù hợp; đồng thời tôn trọng quyền riêng tư và lựa chọn nhận liên lạc.

## 7. Phân khúc sản phẩm theo đóng góp, tốc độ và lợi nhuận

Đối với sản phẩm, có nhiều cách chia nhóm:

| Cách phân khúc | Chỉ số dùng | Phù hợp cho | Cảnh báo |
|---|---|---|---|
| **Theo doanh thu/ABC** | Tổng doanh thu của SKU trong kỳ, tỷ trọng lũy kế | Tập trung nhóm đóng góp chính | Doanh thu cao chưa chắc lợi nhuận cao. |
| **Theo số lượng/tốc độ bán** | Số đơn vị bán/ngày có hàng, số ngày có giao dịch | Kế hoạch tồn kho, phân phối | Cần dữ liệu tồn kho và ngày sản phẩm có bán. |
| **Theo biên lợi nhuận** | Doanh thu trừ chi phí liên quan theo định nghĩa | Phân tích hiệu quả danh mục | Thiếu giá vốn/chi phí thì không kết luận biên lợi nhuận. |
| **Theo vòng đời** | Mới mở bán, tăng trưởng, trưởng thành, sắp dừng | Quản lý danh mục và ra mắt sản phẩm | Cần ngày ra mắt và cửa sổ quan sát đồng nhất. |
| **Theo nhóm sản phẩm** | Ngành hàng/nhóm/SKU có hiệu lực tại giao dịch | Drill-down và so nhóm | SKU có nhiều nhãn có thể làm tổng bị nhân nếu join sai. |

### 7.1. Tính đóng góp theo SKU

Từ 10 dòng hàng:

| SKU | Nhóm | Doanh thu (VND) | Tỷ trọng toàn kỳ |
|---|---|---:|---:|
| P_A | Điện tử | **1.800.000** | **33,96%** |
| P_C | Gia dụng | **1.800.000** | **33,96%** |
| P_D | Điện tử | **900.000** | **16,98%** |
| P_B | Phụ kiện | **800.000** | **15,09%** |
| **Tổng** | | **5.300.000** | **100,00%** (trước làm tròn) |

Sắp xếp doanh thu **giảm dần**, nếu bằng nhau dùng `product_id` tăng dần để kết quả ổn định. Tỷ trọng lũy kế chính xác lần lượt là **33,96%; 67,92%; 84,91%; 100%** khi hiển thị hai chữ số sau dấu phẩy.

### 7.2. Phân nhóm ABC minh họa

Giả định doanh nghiệp thống nhất **đặt nhóm theo tỷ trọng lũy kế sau khi cộng SKU**:

- **A:** lũy kế **không vượt 80%**.
- **B:** lũy kế **trên 80% đến 95%**.
- **C:** lũy kế **trên 95%**.

Theo chính sách này, **P_A và P_C thuộc A**, **P_D thuộc B**, **P_B thuộc C**. Kết quả đáng chú ý: nhóm A trong bộ dữ liệu chỉ chiếm **67,92% doanh thu**, không phải đúng 80%; SKU tiếp theo khiến lũy kế vượt 80%. Một chính sách ABC khác có thể **đưa luôn SKU vượt ngưỡng vào nhóm A**, khi đó kết quả thay đổi. Bởi vậy cần ghi rõ cách xử lý **SKU cắt qua ngưỡng, đồng doanh thu và giá trị âm** trước khi công bố.

Các ngưỡng này chỉ phục vụ bài học, **không phải tiêu chuẩn bắt buộc**. Trong thực tế, SKU bị hoàn nhiều làm doanh thu thuần âm hoặc tổng danh mục gần 0 sẽ khiến tỷ trọng lũy kế khó diễn giải; khi đó cần định nghĩa lại nền đo (chẳng hạn doanh thu bán dương và khoản hoàn riêng), không áp dụng công thức ABC máy móc.

### SQL PostgreSQL: ABC từ mart chi tiết

~~~sql
WITH sku_sales AS (
    SELECT
        product_id,
        SUM(net_amount_vnd) AS revenue_vnd
    FROM mart_sales_line
    WHERE business_date >= DATE '2026-06-01'
      AND business_date < DATE '2026-07-01'
    GROUP BY product_id
),
ranked AS (
    SELECT
        product_id,
        revenue_vnd,
        SUM(revenue_vnd) OVER () AS overall_revenue_vnd,
        SUM(revenue_vnd) OVER (
            ORDER BY revenue_vnd DESC, product_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_revenue_vnd
    FROM sku_sales
)
SELECT
    product_id,
    revenue_vnd,
    ROUND(
        100 * revenue_vnd / NULLIF(overall_revenue_vnd, 0),
        2
    ) AS share_pct,
    ROUND(
        100 * cumulative_revenue_vnd
            / NULLIF(overall_revenue_vnd, 0),
        2
    ) AS cumulative_share_pct,
    CASE
        WHEN overall_revenue_vnd <= 0 THEN 'CAN_XEM_XET'
        WHEN cumulative_revenue_vnd <= overall_revenue_vnd * 0.80 THEN 'A'
        WHEN cumulative_revenue_vnd <= overall_revenue_vnd * 0.95 THEN 'B'
        ELSE 'C'
    END AS abc_segment
FROM ranked
ORDER BY revenue_vnd DESC, product_id ASC;
~~~

**Điều kiện áp dụng:** `mart_sales_line` trong ví dụ là bảng có một dòng mỗi `order_id + line_id`, doanh thu đã chuẩn hóa; không có các dòng điều chỉnh làm tổng SKU âm, và `product_id` không NULL. Đoạn SQL dùng `NULLIF` để tránh chia cho 0; khi nguồn có SKU tổng âm, đồng hạng gần ngưỡng hoặc tổng doanh thu không dương, hãy thiết kế chính sách riêng và kiểm thử trước khi sử dụng phân loại. Tính ABC theo **cả danh mục** khác tính ABC **trong từng ngành hàng**: nếu muốn ABC từng ngành, phải thêm `PARTITION BY category_code` cho các tổng cửa sổ, đồng thời nêu rõ tập đối chiếu.

## 8. Phân khúc địa bàn: chọn đúng “địa bàn” trước khi so sánh

Một đơn hàng có thể gắn với nhiều địa lý: **cửa hàng bán**, **địa chỉ giao hàng**, **nơi cư trú khách**, **vùng của đội bán hàng** hoặc **pháp nhân hạch toán**. Chúng không nhất thiết giống nhau. Trong ví dụ xuyên suốt, “địa bàn” là **khu vực của cửa hàng bán tại thời điểm ghi nhận đơn**, chứ không phải vùng cư trú của khách.

| Địa bàn bán | Doanh thu thuần (VND) | Đơn duy nhất | Khách duy nhất | AOV thuần |
|---|---:|---:|---:|---:|
| Bắc | **1.800.000** | 3 | 2 | **600.000 VND/đơn** |
| Trung | **800.000** | 2 | 2 | **400.000 VND/đơn** |
| Nam | **2.700.000** | 3 | 2 | **900.000 VND/đơn** |
| **Toàn doanh nghiệp** | **5.300.000** | **8** | **6** | **662.500 VND/đơn** |

Tỷ trọng doanh thu: **Bắc 33,96%**, **Trung 15,09%**, **Nam 50,94%**; các tỷ lệ hiển thị hai chữ số có thể chênh **0,01 điểm %** khi cộng do làm tròn.

**Không suy ra thị trường Nam có “hiệu quả tốt nhất” chỉ vì doanh thu 2,7 triệu cao hơn.** Để so hiệu suất, có thể cần số cửa hàng hoạt động, số nhân viên, số ngày mở cửa, lưu lượng khách, chi phí, biên lợi nhuận, địa bàn phục vụ và quy mô thị trường. Ví dụ, doanh thu **mỗi cửa hàng hoạt động** chỉ có nghĩa khi có mẫu số cửa hàng và định nghĩa cửa hàng đủ điều kiện rõ ràng.

### Quan hệ địa bàn thay đổi theo thời gian

Nếu một cửa hàng chuyển từ Bắc sang Nam trong tháng 7, báo cáo tháng 6 “theo khu vực tại thời điểm bán” vẫn phải gắn giao dịch tháng 6 với Bắc. Dữ liệu dimension có thể cần **SCD Type 2** hoặc quan hệ gán vùng theo ngày hiệu lực. Một phép nối chỉ bằng `store_id` tới tất cả phiên bản sẽ **nhân doanh thu**; nối theo khu vực hiện tại sẽ âm thầm thay đổi lịch sử. Cần quyết định báo cáo theo **cơ cấu tại thời điểm bán** hay **cơ cấu hiện hành** và hiển thị rõ.

Đối với giao hàng đa vùng, có thể cùng lúc cần hai phân tích: hiệu quả của **cửa hàng bán** và tỷ lệ giao thành công theo **địa bàn giao**. Chúng là hai chiều khác nhau; không tự trộn một đơn vào hai vùng trong cùng tổng doanh thu mà không nêu quy tắc phân bổ.

## 9. Phân khúc giao nhau: khách hàng × sản phẩm × địa bàn

Phân tích một trục giúp nhìn tổng thể, nhưng quyết định thực tế thường cần giao nhau của nhiều trục. Ví dụ: “Doanh thu nhóm khách Cao ở Nam là bao nhiêu?” phải bắt đầu từ **nhóm khách được xác định ở cấp khách hàng** rồi nối với **các giao dịch ở địa bàn bán**.

### 9.1. Ma trận địa bàn và nhóm giá trị khách hàng

Theo nhóm khách tại mục 5 và địa bàn bán tại mục 8:

| Địa bàn bán | Nhóm Cao (VND) | Nhóm Trung bình (VND) | Nhóm Thấp (VND) | Tổng địa bàn |
|---|---:|---:|---:|---:|
| Bắc | 1.500.000 | 0 | 300.000 | **1.800.000** |
| Trung | 0 | 700.000 | 100.000 | **800.000** |
| Nam | 1.800.000 | 900.000 | 0 | **2.700.000** |
| **Tổng** | **3.300.000** | **1.600.000** | **400.000** | **5.300.000** |

Trong ví dụ, mỗi khách chỉ mua trong **một vùng**, nên số khách theo vùng cộng về 6. Trong thực tế, một khách có thể mua ở cả Bắc và Nam: **doanh thu vẫn có thể cộng qua vùng** nếu mỗi dòng giao dịch được gán đúng một vùng, nhưng **số khách duy nhất theo vùng không cộng được** thành số khách toàn công ty. Phải dùng `COUNT(DISTINCT customer_id)` trong phạm vi tổng.

### 9.2. Phân bố sản phẩm trong từng vùng

| Địa bàn bán | P_A | P_B | P_C | P_D | Tổng (VND) |
|---|---:|---:|---:|---:|---:|
| Bắc | 800.000 | 500.000 | 500.000 | 0 | **1.800.000** |
| Trung | 0 | 100.000 | 700.000 | 0 | **800.000** |
| Nam | 1.000.000 | 200.000 | 600.000 | 900.000 | **2.700.000** |
| **Tổng SKU** | **1.800.000** | **800.000** | **1.800.000** | **900.000** | **5.300.000** |

Tỷ trọng P_A ở Bắc là 800.000 / 1.800.000 ≈ **44,44%**, khác với tỷ trọng P_A toàn công ty **33,96%**. Cần ghi rõ **mẫu số là vùng hay toàn doanh nghiệp**. Phân khúc ABC toàn công ty không tự tương đương ABC tính lại **riêng trong Bắc**; đây là hai cách xếp nhóm, có thể tạo nhãn SKU khác nhau.

### 9.3. Khách mua nhiều nhóm sản phẩm

Trong bảng mẫu, **Điện tử** có **3 khách khác nhau** (C01, C04, C05), **Phụ kiện** có **4 khách** (C01, C02, C04, C06), **Gia dụng** có **3 khách** (C01, C03, C04). Tổng **3 + 4 + 3 = 10 lượt “khách trong nhóm”**, nhưng toàn bộ chỉ có **6 khách duy nhất**, bởi cùng khách có thể mua nhiều loại hàng.

Điều này **không phải lỗi dữ liệu**: một khách có nhiều sở thích. Nếu muốn nhóm khách loại trừ nhau theo ngành hàng “chính”, phải định nghĩa tiêu chí chọn (doanh thu cao nhất, số đơn, ngành hàng mua gần nhất...) và cách xử lý hòa điểm. Nếu muốn phân tích hành vi đa ngành, giữ các nhãn chồng lặp và không cộng distinct counts.

## 10. SQL triển khai phân khúc trên mô hình dùng chung

Đối với dữ liệu sản xuất, các truy vấn nên đi từ **một mart thống nhất** đã lọc đơn hợp lệ, chuẩn hóa tiền, ngày và khóa. Ví dụ giả định `mart_sales_line` chứa ít nhất:

`order_id`, `line_id`, `customer_id`, `product_id`, `category_code`, `business_date`, `region_code`, `net_amount_vnd`.

### 10.1. Tổng hợp khách, rồi phân tích theo địa bàn

**Đúng grain:** xếp nhóm ở **cấp khách hàng** trước khi nối nhóm vào các dòng hàng; nếu `CASE` ngay trên từng đơn/dòng, một khách có thể bị phân vào nhiều nhóm theo giá trị từng đơn, trái với yêu cầu “tổng mua tháng”.

~~~sql
WITH sales AS (
    SELECT *
    FROM mart_sales_line
    WHERE business_date >= DATE '2026-06-01'
      AND business_date < DATE '2026-07-01'
      AND customer_id IS NOT NULL
),
customer_value AS (
    SELECT
        customer_id,
        SUM(net_amount_vnd) AS customer_revenue_vnd
    FROM sales
    GROUP BY customer_id
),
customer_segment AS (
    SELECT
        customer_id,
        CASE
            WHEN customer_revenue_vnd >= 1200000 THEN 'CAO'
            WHEN customer_revenue_vnd >= 500000 THEN 'TRUNG_BINH'
            WHEN customer_revenue_vnd >= 0 THEN 'THAP'
            ELSE 'CAN_XEM_XET'
        END AS segment_code
    FROM customer_value
)
SELECT
    s.region_code,
    cs.segment_code,
    SUM(s.net_amount_vnd) AS net_revenue_vnd,
    COUNT(DISTINCT s.order_id) AS unique_orders,
    COUNT(DISTINCT s.customer_id) AS unique_customers
FROM sales AS s
JOIN customer_segment AS cs
    ON cs.customer_id = s.customer_id
GROUP BY s.region_code, cs.segment_code
ORDER BY s.region_code, cs.segment_code;
~~~

Trong ví dụ, bảng này tạo các ô doanh thu khác 0 như ma trận mục 9. **Các tổ hợp không có giao dịch sẽ không có dòng**, nên công cụ BI có thể cần khung khu vực × nhóm rồi `LEFT JOIN` để hiển thị 0, **chỉ khi biết rõ không phát sinh giao dịch**, không phải thiếu nguồn dữ liệu.

Quan trọng: truy vấn trên **loại các dòng thiếu customer_id** để tính nhóm khách. Nếu có doanh thu khách vãng lai hoặc bị thiếu mã, tổng doanh thu ma trận **không còn bằng tổng doanh thu nguồn**. Phải công bố coverage, hoặc đưa một nhóm riêng “Khách chưa xác định” theo chính sách để bảo toàn phép đối soát; không tự giấu chênh lệch.

### 10.2. Đối soát theo vùng, đơn và khách

~~~sql
SELECT
    region_code,
    COUNT(*) AS order_lines,
    COUNT(DISTINCT order_id) AS unique_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(net_amount_vnd) AS revenue_vnd
FROM mart_sales_line
WHERE business_date >= DATE '2026-06-01'
  AND business_date < DATE '2026-07-01'
GROUP BY region_code
ORDER BY region_code;
~~~

Trong bảng mẫu, kết quả Bắc là **3 đơn, 2 khách, 1.800.000 VND**, Trung **2 đơn, 2 khách, 800.000 VND**, Nam **3 đơn, 2 khách, 2.700.000 VND**. Đếm đơn/khách distinct ở mỗi vùng đúng, nhưng tổng distinct toàn doanh nghiệp chỉ có thể suy bằng cách cộng khi **đã xác minh các tập khóa không giao nhau**.

### 10.3. Lưu phiên bản phân khúc để dùng lại

Nếu nhiều dashboard cần cùng nhãn phân khúc, nên lưu một bảng định kỳ kiểu:

| Trường | Ý nghĩa |
|---|---|
| `segment_snapshot_date` | Ngày gán nhóm hoặc ngày kết thúc kỳ đánh giá. |
| `customer_id` / `product_id` / `region_code` | Khóa đối tượng; mỗi bản ghi gán nhóm phải có grain rõ ràng. |
| `segment_type`, `segment_code` | Loại phân khúc và mã nhóm, ví dụ `CUSTOMER_VALUE` / `CAO`. |
| `observation_start`, `observation_end` | Cửa sổ dữ liệu dùng để tính nhóm. |
| `rule_version`, `data_as_of_utc` | Phiên bản tiêu chí và dữ liệu sử dụng lúc công bố. |
| `is_final`, `source_status` | Nhóm tạm tính hay đã chốt, trạng thái nguồn dữ liệu. |

Ví dụ grain của bảng `customer_segment_snapshot` có thể là **mỗi khách × kỳ gán nhóm × loại phân khúc × phiên bản**. Cần chọn rõ bản phiên bản nào đang có hiệu lực khi JOIN vào fact; nếu nối tất cả phiên bản của khách với cùng giao dịch, doanh thu sẽ bị nhân.

## 11. Dùng kết quả phân khúc để ra quyết định trong BI

Thay vì chỉ thêm ba bộ lọc, một báo cáo phân khúc hữu ích cần nêu **câu hỏi, chỉ số, phân khúc, ngữ cảnh và hành động**.

| Câu hỏi kinh doanh | Phân khúc và KPI | Hướng điều tra tiếp |
|---|---|---|
| Doanh thu có quá tập trung vào ít khách? | Nhóm giá trị khách và tỷ trọng doanh thu | Kiểm tra hành vi quay lại, biên lợi nhuận, mức phụ thuộc. |
| SKU nào đóng góp nhiều nhưng biên thấp? | ABC theo doanh thu kết hợp biên lợi nhuận SKU | Rà giá vốn, chi phí vận hành, điều kiện giảm giá. |
| Khu vực nào có AOV thấp? | Vùng bán, số đơn và AOV | Tách mix sản phẩm, kênh, cơ cấu đơn và cửa hàng hoạt động. |
| Khách mua nhiều ngành hàng có tăng giữ chân? | Nhãn đa ngành kết hợp cohort và tỷ lệ quay lại | So nhóm cùng thời điểm gia nhập; tránh kết luận nhân quả. |
| Có cần bổ sung nguồn lực cho địa bàn? | Doanh thu/margin trên cửa hàng đang hoạt động, tăng trưởng | Kiểm tra năng lực phục vụ, mùa vụ và phạm vi thị trường. |

Một dashboard có thể chia thành:

~~~mermaid
flowchart TD
    A["Tổng quan kinh doanh\nDoanh thu - Đơn - Khách - AOV"] --> B["Phân khúc khách hàng\nGiá trị / RFM / cohort"]
    A --> C["Phân khúc sản phẩm\nDanh mục / SKU / ABC"]
    A --> D["Phân khúc địa bàn\nKhu vực / cửa hàng"]
    B --> E["Giao nhau các phân khúc\nKhách × sản phẩm × vùng"]
    C --> E
    D --> E
    E --> F["Drill-through\nĐơn hàng và dòng hàng cần đối soát"]
~~~

Trên mọi trang, cần ghi rõ **kỳ**, **ngày nghiệp vụ**, **đơn vị tiền**, **thời điểm chốt dữ liệu**, **phiên bản quy tắc**, **phạm vi khách/đơn đủ điều kiện** và **đơn vị phân tích**. Một nhóm “Cao” ở biểu đồ khách có thể phản ánh tổng mua toàn tháng; nếu người dùng lọc một cửa hàng, cần quyết định nhãn Cao **giữ cố định theo toàn doanh nghiệp** hay **tính lại trong riêng cửa hàng**. Hai nhu cầu đều có thể đúng nhưng không được dùng cùng tên thiếu mô tả.

### Triển khai trên Excel, Power BI, Tableau và Looker

| Công cụ | Thực hiện | Kiểm tra |
|---|---|---|
| **Excel / Power Query** | Nạp bảng khách, SKU, vùng đã tổng hợp; dùng PivotTable và slicer để so tỷ trọng, phân nhóm và chi tiết. | Không đếm số hàng thành số đơn; tránh lấy trung bình phần trăm nhóm; không để tự động đổi mã SKU thành số. |
| **Power BI** | Dùng bảng fact/dimension chuẩn, measure doanh thu, distinct order/customer và các bảng snapshot phân khúc; thiết kế drill-through. | Phân biệt cột nhóm **tính sẵn** với measure phụ thuộc bộ lọc; kiểm soát filter context, relationship và RLS. |
| **Tableau** | Hiển thị biểu đồ phân khúc, phân bố giá trị, heatmap vùng × nhóm và truy vấn chi tiết. | Xác định cấp LOD/aggregate đúng; một FIXED LOD hoặc filter có thể giữ/bỏ ngữ cảnh theo cấu hình. |
| **Looker** | Khai báo measure và dimension phân khúc trong mô hình ngữ nghĩa, thiết lập join cardinality và drill fields. | Tránh fanout khi kết hợp fact với lịch sử phân khúc; kiểm tra nghĩa của tỷ lệ ở các cấp. |

Đối với nhóm khách, chỉ hiển thị thông tin nhận diện cá nhân nếu có cơ sở được phép và người dùng có quyền. Báo cáo tổng hợp nên hạn chế lộ nhóm có quá ít người, xuất dữ liệu hàng loạt hoặc tiết lộ thuộc tính nhạy cảm; các chính sách truy cập phải được thực thi ở nguồn hoặc semantic model, không chỉ ẩn nút trong dashboard.

## 12. Kiểm thử phân khúc và phát hiện thay đổi bất thường

| Kiểm thử | Kỳ vọng |
|---|---|
| **Tính đầy đủ và loại trừ nhau** | Với phân khúc giá trị khách, mỗi khách đủ điều kiện có đúng một nhãn; nhóm chưa xác định được đếm riêng. |
| **Đối soát doanh thu** | Tổng doanh thu các nhóm khách loại trừ nhau, nhóm SKU và địa bàn bán đều bằng tổng chuẩn khi phạm vi bao phủ đủ. |
| **Tính nhất quán grain** | 10 dòng, 8 đơn, 6 khách của ví dụ không bị nhầm thành một đại lượng. |
| **Không cộng distinct chồng lặp** | Số khách theo nhóm sản phẩm có thể vượt số khách toàn công ty khi cộng; tổng phải tính distinct lại. |
| **Ranh giới nhóm** | Doanh thu đúng 500.000 thuộc Trung bình; đúng 1.200.000 thuộc Cao; giá trị âm/NULL đi vào chính sách riêng. |
| **Kỳ và phiên bản** | Quy tắc gán nhóm tháng 6 không tự thay khi đổi ngưỡng tháng 7, trừ khi có phiên bản tính lại được ghi rõ. |
| **Lịch sử thuộc tính** | Đổi vùng bán hoặc nhóm sản phẩm không làm nhân fact; báo cáo lịch sử theo đúng phiên bản hiệu lực. |
| **Dữ liệu đến muộn** | Nạp bổ sung có thể thay đổi doanh thu và nhóm; bản đã chốt có lịch sử hoặc chính sách restatement. |
| **Tỷ lệ và mẫu số** | Tỷ trọng lấy trên cùng tập đủ điều kiện; AOV = tổng doanh thu / số đơn, không AVG các AOV vùng. |
| **Bảo mật và quyền** | Người dùng chỉ drill tới nhóm/đơn thuộc quyền, kể cả khi xuất Excel hoặc mở liên kết trực tiếp. |

Nên giám sát theo kỳ: số khách chuyển nhóm, tỷ lệ khách không gán được nhóm, độ biến động của từng nhóm, mức chênh lệch số tiền với nguồn chuẩn và độ trễ dữ liệu. **Nhóm thay đổi mạnh** có thể là chuyển biến thị trường hoặc lỗi dữ liệu; trước khi đưa ra quyết định cần xem ngày hiệu lực quy tắc, bản ghi đến muộn, chiến dịch và mùa vụ.

Với phân khúc dùng cho chiến dịch, cần đo **hiệu quả ngoài mẫu** hoặc có thiết kế so sánh phù hợp. Các nhóm có hiệu quả lịch sử khác nhau không đủ chứng minh giải pháp can thiệp nào sẽ hiệu quả hơn; tránh chọn phân khúc chỉ vì một biểu đồ đẹp mà không kiểm tra độ ổn định và khả năng vận hành.

## 13. Bài tập thực hành

Dùng đúng bảng **8 đơn, 10 dòng, 6 khách** tại mục 4, với toàn bộ giả định và đơn vị VND đã cho. Ngưỡng nhóm khách theo mục 5 và chính sách ABC theo mục 7; **không tự tạo thêm dữ liệu lịch sử**.

**Yêu cầu:**

1. Tính tổng doanh thu, số đơn duy nhất, số khách duy nhất và AOV toàn doanh nghiệp. Vì sao không dùng `COUNT(*)` để đếm đơn?
2. Xếp C01–C06 vào nhóm Cao/Trung bình/Thấp theo **doanh thu thuần của toàn bộ tháng**. Tính số khách và tỷ trọng doanh thu của nhóm Cao.
3. Tổng hợp doanh thu theo SKU, sắp giảm dần với `product_id` là khóa phụ, xác định nhóm ABC theo tỷ trọng lũy kế **sau khi cộng SKU**.
4. Tính doanh thu, số đơn, AOV theo Bắc/Trung/Nam; xác định địa bàn đóng góp doanh thu lớn nhất, nhưng nêu thêm **hai dữ kiện** cần có trước khi kết luận địa bàn đó kinh doanh hiệu quả nhất.
5. Lập ma trận **nhóm khách × khu vực bán**; kiểm tra tổng từng hàng, từng cột về **5.300.000 VND**.
6. Tính số **khách duy nhất** mua Điện tử, Phụ kiện, Gia dụng. Giải thích tại sao tổng ba số không bằng 6.
7. Một khách mua tại cả Bắc và Nam. Khi nào được cộng doanh thu hai vùng? Khi nào không được cộng số khách duy nhất hai vùng? Chỉ rõ cần gì để tránh làm sai số lịch sử khi cửa hàng đổi khu vực.

### Đáp án tự đối chiếu

| Câu | Kết quả |
|---|---|
| 1 | **5.300.000 VND**, **8 đơn**, **6 khách**, AOV **662.500 VND/đơn**; 10 dòng hàng không đồng nghĩa 10 đơn. |
| 2 | Cao: **C01, C04**; Trung bình: **C03, C05**; Thấp: **C02, C06**. Nhóm Cao có **2 khách**, **3.300.000 VND**, tỷ trọng **62,26%**. |
| 3 | P_A = **1.800.000**, P_C = **1.800.000**, P_D = **900.000**, P_B = **800.000 VND**. Theo chính sách ABC đã chốt: **A = P_A, P_C; B = P_D; C = P_B**. |
| 4 | Bắc **1.800.000 / 3 đơn / 600.000 VND/đơn**; Trung **800.000 / 2 / 400.000**; Nam **2.700.000 / 3 / 900.000**. Nam có doanh thu lớn nhất; cần thêm dữ liệu về **số cửa hàng đang hoạt động**, **biên lợi nhuận/chi phí**, hoặc năng lực thị trường để xét hiệu quả. |
| 5 | Bắc: Cao **1.500.000**, Trung bình 0, Thấp **300.000**; Trung: 0, **700.000**, **100.000**; Nam: **1.800.000**, **900.000**, 0. Tổng cột lần lượt **3.300.000; 1.600.000; 400.000**, tổng cuối **5.300.000 VND**. |
| 6 | Điện tử **3 khách**, Phụ kiện **4 khách**, Gia dụng **3 khách**. Tổng 10 **khách-nhóm**, không phải 10 khách duy nhất; C01/C04 thuộc nhiều nhóm. |
| 7 | Doanh thu được cộng khi mỗi dòng giao dịch được gán đúng một vùng và không bị nhân qua JOIN. Khách mua ở hai vùng được tính ở cả hai nhóm, nên tổng số khách theo vùng không bằng `COUNT(DISTINCT customer_id)` toàn doanh nghiệp. Lưu hiệu lực gán vùng và chính sách phân tích “vùng tại thời điểm bán” hoặc “vùng hiện tại”. |

## 14. Ghi nhớ khi triển khai

Một phân khúc tốt không chỉ có tên “Cao”, “A” hoặc “Nam”; nó cần **đúng đối tượng, grain, kỳ, KPI, ngưỡng, quyền truy cập và phiên bản quy tắc**. Phân khúc khách thường được gán ở cấp khách; phân khúc sản phẩm ở SKU/nhóm; phân khúc địa bàn theo một loại địa lý được định nghĩa rõ. Doanh thu có thể cộng qua các nhóm không chồng lặp, nhưng số khách/đơn distinct và tỷ lệ phải được tính lại trong ngữ cảnh phù hợp. Khi các quy tắc này được đưa vào lớp dữ liệu và semantic layer dùng chung, Excel, Power BI, Tableau và Looker có thể cung cấp góc nhìn nhất quán để doanh nghiệp đi từ phân tích đến hành động có thể kiểm chứng.
