# Tạo truy vấn đối chứng độc lập cho tổng doanh thu và số đơn theo tháng

## 1. Vì sao dashboard cần một phép tính đối chứng độc lập?

Trong **Business Intelligence (BI)**, một dashboard có thể hiển thị “doanh thu tháng 11: 1,67 tỷ đồng” và “số đơn: 8.120” mà vẫn sai. Nguyên nhân có thể nằm ở định nghĩa chỉ số, JOIN nhân dòng, bộ lọc trạng thái đơn, sự kiện hoàn tiền đến muộn hoặc cách chuyển ngày UTC sang ngày kinh doanh. Việc chạy lại **cùng một measure** trong Power BI hoặc cùng một view SQL không đủ chứng minh kết quả đúng: cả hai có thể dùng chung logic sai.

**Truy vấn đối chứng độc lập** (*independent reconciliation query*) là phép tính được xây dựng từ **nguồn dữ liệu tham chiếu đã xác nhận**, tách khỏi logic bảng tổng hợp, semantic model và dashboard cần kiểm tra. Nó tính lại cùng chỉ số theo cùng phạm vi nghiệp vụ, rồi so sánh **thành phần, kết quả, số đơn, thời điểm và mức đầy đủ**.

Trong chương **SQL phân tích** của học phần **BUSINESS_INTELLIGENCE**, kỹ năng này là một bước kiểm soát chất lượng khi chuẩn hóa KPI, lập mô hình dữ liệu, xây bảng tính và dashboard bằng **Excel, Power BI, Tableau hoặc Looker**, cũng như khi cập nhật báo cáo định kỳ.

Sau bài học, người học có thể:

1. Chốt định nghĩa **doanh thu, số đơn và tháng báo cáo** để hai kết quả thực sự so sánh được.
2. Tạo SQL đối chứng từ dữ liệu kiểm tra độc lập với bảng tổng hợp BI.
3. Tránh đếm **dòng hàng** thành **đơn hàng**, va chạm mã giữa nguồn và nhân tiền hoàn khi JOIN.
4. Tính đúng tháng có **chỉ hoàn tiền, không có đơn bán mới**.
5. Dùng `FULL OUTER JOIN` để phát hiện tháng thiếu ở một bên và chênh lệch từng thành phần.
6. Điều tra nguyên nhân sai lệch, quản lý phép đối soát khi dữ liệu đến muộn và lưu bằng chứng nghiệm thu.

## 2. Chốt hợp đồng KPI trước khi viết SQL

Không có “truy vấn đúng” nếu hai bên đang tính **hai chỉ số khác nhau nhưng cùng tên**. Cần xác nhận với chủ KPI nghiệp vụ về những quy tắc sau.

| Thành phần | Quy tắc dùng trong ví dụ của bài | Phải làm rõ nếu áp dụng thực tế |
|---|---|---|
| **Đơn hàng hợp lệ** | Đơn có trạng thái `completed`; mỗi đơn thuộc đúng một nguồn, một thời điểm hoàn tất | Hoàn tất theo thanh toán, giao hàng hay xác nhận? Đơn bị hủy muộn xử lý thế nào? |
| **Số đơn theo tháng** | Đếm **đơn hoàn tất duy nhất** theo **tháng hoàn tất**, độc lập với số dòng sản phẩm | Đếm đơn đặt, đơn giao, hóa đơn hay giao dịch? |
| **Doanh thu gộp** | Tổng giá trị dòng sản phẩm của các đơn hoàn tất, **chưa VAT** | Có bao gồm phí vận chuyển, phụ thu, tiền bo, thuế không? |
| **Giảm giá** | Tổng mức giảm của các dòng đã được công nhận | Giảm giá ở đơn và ở dòng có thể bị đếm hai lần không? |
| **Hoàn tiền** | Khoản hoàn **được phê duyệt**, trừ vào **tháng phê duyệt hoàn** | Có muốn gán hoàn về tháng bán gốc? Xử lý hoàn bị hủy duyệt ra sao? |
| **Doanh thu thuần minh họa** | `gross_sales_vnd - discount_vnd - approved_refunds_vnd` | Công thức chính thức có thể khác theo chính sách kế toán |
| **Đơn vị** | VND chưa VAT, số tiền dùng kiểu thập phân chính xác | Có nhiều tiền tệ và tỷ giá không? |
| **Tháng báo cáo** | Ngày/tháng kinh doanh theo múi giờ `Asia/Ho_Chi_Minh` | Múi giờ, lịch tài chính và mốc chốt có thể khác |
| **Phiên dữ liệu** | Cùng phạm vi nguồn, cùng mốc `as_of` và cùng tập bản ghi đã duyệt | Dữ liệu nguồn có thể sửa/hoàn muộn sau lần chốt |

**Quy tắc quan trọng:** “Tổng doanh thu” có thể là **doanh thu gộp**, **doanh thu sau giảm giá**, **doanh thu thuần sau hoàn**, **doanh thu đã thu tiền**, hoặc **doanh thu ghi nhận kế toán**. Không dùng chung tên nếu công thức/kỳ ghi nhận khác. Bài này chỉ sử dụng **doanh thu thuần minh họa theo ngày sự kiện** đã định nghĩa ở bảng trên.

Số đơn hoàn tất **không tự giảm** khi có khoản hoàn tiền một phần trong ví dụ. Nếu doanh nghiệp định nghĩa “số đơn ròng sau hoàn/hủy”, phải thiết kế KPI khác và xây lại phép đối chứng theo hợp đồng đó.

## 3. “Độc lập” có nghĩa gì trong kiểm thử BI?

Độc lập ở đây là **độc lập về logic và đường tính toán**, không nhất thiết là một hệ quản trị cơ sở dữ liệu khác. Người kiểm tra phải tránh lấy lại chính kết quả đã bị nghi vấn làm “đáp án”.

| Mức đối chứng | Ví dụ | Giá trị kiểm tra | Giới hạn |
|---|---|---|---|
| **Không độc lập** | Đọc cùng measure DAX hai lần hoặc xuất cùng ô trên dashboard | Chỉ kiểm tra truyền tải/hiển thị | Không phát hiện công thức sai |
| **Ít độc lập** | Hai view dựa trên cùng một view tổng hợp trung gian | Có thể bắt một số lỗi trình bày | Logic chung vẫn có thể sai |
| **Độc lập về tính toán** | SQL mới đọc bảng chi tiết đã xác nhận, không gọi mart/measure cần kiểm tra | Bắt JOIN/grouping/filter/KPI ở lớp BI | Có thể cùng chịu lỗi ở pipeline dữ liệu đầu nguồn |
| **Độc lập hơn về đường dữ liệu** | SQL từ bản trích xuất kiểm toán/nguồn nghiệp vụ có control totals, do nhóm kiểm tra nắm giữ | Có thể phát hiện cả mất dữ liệu hoặc sửa sai khi xây mart | Phải đối chiếu cùng thời điểm, phạm vi và quy tắc |

Trong bài, giả sử nhóm kiểm tra nhận **ba bảng kiểm toán được trích xuất độc lập từ nguồn**, đã đối chiếu số dòng và phiên bản. Truy vấn đối chứng **không đọc** `mart_monthly_sales`, không gọi semantic model, không tái sử dụng SQL xây báo cáo và không coi số dashboard là giá trị gốc.

```mermaid
flowchart TB
    A[POS / WEB / nguồn hoàn tiền] --> B[Trích xuất vận hành và kiểm tra control]
    A --> C[ETL / ELT sản xuất]
    B --> D[Audit order header / line / refund]
    C --> E[Fact / Mart / Semantic]
    D --> F[SQL đối chứng độc lập]
    E --> G[Dashboard và bảng xuất KPI tháng]
    F --> H{Đối chiếu theo tháng và thành phần}
    G --> H
    H -->|Khớp và dữ liệu đủ| I[PASS + lưu bằng chứng]
    H -->|Lệch / thiếu| J[Điều tra theo nguồn, ngày, khóa, trạng thái]
```

Nếu chỉ có bảng curated làm nguồn cho đối chứng, vẫn có thể kiểm tra logic **từ curated đến dashboard**, nhưng phải ghi rõ **không chứng minh được tính đầy đủ so với nguồn nghiệp vụ**. Muốn xác nhận khâu thu thập, phải đối chiếu file/API/batch và số kiểm soát (*control totals*) ở nguồn.

## 4. Thiết kế bộ dữ liệu kiểm tra và grain

Ví dụ sử dụng **PostgreSQL** để minh họa cú pháp. Các hệ SQL khác có hàm xử lý thời gian, kiểu dữ liệu và câu lệnh tạo bảng tạm khác nhau; người học cần điều chỉnh cho hệ đích, nhưng **nghĩa nghiệp vụ phải giữ nguyên**.

### 4.1. Ba bảng nguồn kiểm toán

| Bảng | Grain | Khóa duy nhất mong đợi | Trường liên quan |
|---|---|---|---|
| `audit_order_header` | Một đơn hiện hành đã đối chiếu ở nguồn | (`source_system`, `source_order_id`) | `order_status`, `completed_at_utc` |
| `audit_order_line` | Một dòng hàng của một đơn | (`source_system`, `source_order_id`, `source_line_id`) | `gross_amount_vnd`, `discount_amount_vnd` |
| `audit_refund_event` | Một giao dịch hoàn được nguồn cấp ID | (`source_system`, `source_refund_id`) | `refund_status`, `approved_at_utc`, `refund_amount_vnd`, mã đơn tham chiếu |

Quy ước các cột thời gian là **`TIMESTAMPTZ` thể hiện một thời điểm tuyệt đối** (tên có hậu tố `_utc` nêu hợp đồng nhận dữ liệu đã quy về UTC). Tiền là `NUMERIC(18,0)` trong tình huống VND nguyên; số 0 đầu của mã đơn được lưu `TEXT`. Bản trích xuất kiểm toán phải có **mốc dữ liệu `as_of`, `batch_id`, phiên bản nguồn và bằng chứng đối soát**.

**Không nối theo `source_order_id` đơn lẻ.** `POS/000175` và `WEB/000175` là hai đơn khác nhau. Nối header–line bằng **cả `source_system` và `source_order_id`**. Một header có thể có nhiều line, vì thế số đơn phải lấy từ **header đã xác minh duy nhất**, không lấy `COUNT(*)` sau khi nối line.

### 4.2. Những điều kiện cần xác minh ở nguồn

- Mỗi header `completed` thuộc một kỳ hoàn tất rõ ràng và có các dòng hàng tương ứng. Không có header bị bỏ sót vì lọc nguồn.
- Line được trích xuất đầy đủ, gồm các điều chỉnh đã được nguồn cho phép, không có bản ghi lặp do phân trang hoặc retry.
- Mỗi refund đã duyệt có ID sự kiện duy nhất; dữ liệu hoàn bị đảo/hủy duyệt được cập nhật về trạng thái phù hợp trước mốc đối soát.
- Các khoản tiền nằm trên cùng cơ sở **chưa VAT, cùng VND, cùng quy tắc giảm giá**.
- Nguồn đơn và nguồn hoàn có **kỳ chốt và mốc as-of tương thích**; không so dashboard chốt đến sáng thứ Ba với file kiểm toán mới nhận thay đổi chiều thứ Ba mà không phân biệt phiên bản.

Trạng thái đơn ở bảng header ví dụ là trạng thái hiện hành **đủ điều kiện công nhận đơn hoàn tất theo hợp đồng**. Nếu đơn có thể chuyển từ completed sang cancelled hoặc bị sửa hồi tố, phải đối chứng bằng snapshot/trạng thái **có hiệu lực tại đúng mốc `as_of`** hoặc lịch sử sự kiện; một bảng trạng thái hiện tại đơn thuần có thể không tái dựng chính xác báo cáo kỳ đã chốt trước đó.

## 5. Bộ số liệu mẫu để kiểm chứng bằng tay

Đây là **dữ liệu giả định riêng của bài học**, không liên quan ví dụ bài khác. Các khoản tiền là **VND nguyên, chưa VAT**, chỉ có đơn `completed`, không có giao dịch phí vận chuyển. Mốc thời gian trong bảng nguồn trình bày theo **giờ Việt Nam (UTC+07:00)** cho dễ đọc; trong hệ kiểm toán, các thời điểm được lưu dưới dạng `TIMESTAMPTZ`.

### 5.1. Bảng header: ba đơn hoàn tất

| Nguồn | Mã đơn | Thời điểm hoàn tất (Việt Nam) | Trạng thái |
|---|---|---|---|
| POS | `P-101` | `2026-11-30 23:30+07:00` | `completed` |
| WEB | `W-201` | `2026-11-12 10:00+07:00` | `completed` |
| POS | `P-102` | `2026-12-01 00:15+07:00` | `completed` |

Chú ý `P-102` có thời điểm UTC là **2026-11-30 17:15Z**, nhưng **ngày kinh doanh tại Việt Nam là 01/12**. Nhóm theo ngày/tháng UTC sẽ gán sai đơn này vào tháng 11.

### 5.2. Bảng line: bốn dòng hàng

| Nguồn | Mã đơn | Mã dòng | Gộp | Giảm giá |
|---|---|---|---:|---:|
| POS | `P-101` | `1` | 600.000 | 50.000 |
| POS | `P-101` | `2` | 400.000 | 0 |
| WEB | `W-201` | `1` | 800.000 | 80.000 |
| POS | `P-102` | `1` | 300.000 | 0 |
| **Tổng** | | | **2.100.000** | **130.000** |

Có **4 dòng hàng nhưng chỉ 3 đơn**. `P-101` có hai dòng và chỉ được tính là **một** đơn hoàn tất.

### 5.3. Bảng sự kiện hoàn tiền

| Nguồn | Mã hoàn | Tham chiếu đơn gốc | Ngày phê duyệt hoàn (Việt Nam) | Trạng thái | Tiền hoàn |
|---|---|---|---|---|---:|
| POS | `R-001` | `POS/P-101` | 2026-12-03 | `approved` | 100.000 |
| WEB | `R-002` | `WEB/W-201` | 2026-11-20 | `approved` | 50.000 |
| POS | `R-003` | `POS/P-102` | 2027-01-02 | `approved` | 200.000 |
| **Tổng** | | | | | **350.000** |

Doanh thu thuần trong bài ghi **hoàn theo tháng phê duyệt hoàn**, không dịch khoản hoàn của tháng 12 hoặc tháng 1 về tháng bán. Vì thế **tháng 01/2027 chỉ có hoàn tiền, không có đơn bán mới** và có thể có doanh thu thuần âm.

### 5.4. Kết quả đối chứng phải tính được trước khi chạy SQL

| Tháng (VN) | Gộp | Giảm giá | Hoàn được duyệt | Doanh thu thuần | Số đơn hoàn tất |
|---|---:|---:|---:|---:|---:|
| **11/2026** | 1.800.000 | 130.000 | 50.000 | **1.620.000** | **2** |
| **12/2026** | 300.000 | 0 | 100.000 | **200.000** | **1** |
| **01/2027** | 0 | 0 | 200.000 | **−200.000** | **0** |
| **Toàn bộ 3 tháng** | **2.100.000** | **130.000** | **350.000** | **1.620.000** | **3** |

Tự kiểm:

```text
11/2026: (600.000 + 400.000 + 800.000)
       - (50.000 + 0 + 80.000) - 50.000
       = 1.620.000 VND; 2 đơn

12/2026: 300.000 - 0 - 100.000
       = 200.000 VND; 1 đơn

01/2027: 0 - 0 - 200.000
       = -200.000 VND; 0 đơn

Toàn kỳ: 2.100.000 - 130.000 - 350.000
        = 1.620.000 VND; 3 đơn
```

Tổng cuối bằng tổng ba tháng, nhưng đó **không thay thế kiểm tra từng tháng**: sai số của hai tháng có thể bù trừ khiến tổng cả kỳ vẫn khớp.

## 6. Kiểm tra tiền đề trước khi tính tổng

Nếu trích xuất kiểm toán bị trùng hoặc thiếu, một SQL đối chứng viết rất đẹp vẫn có thể trả kết quả sai. Phải kiểm tra **tính duy nhất theo grain** và sự toàn vẹn tham chiếu.

### 6.1. Tìm header trùng khóa nguồn

```sql
-- PostgreSQL. Kỳ vọng: không trả dòng nào.
SELECT
    source_system,
    source_order_id,
    COUNT(*) AS row_count
FROM audit_order_header
GROUP BY source_system, source_order_id
HAVING COUNT(*) <> 1;
```

Trong một bảng trích xuất **snapshot header hiện hành**, khóa nguồn trùng là lỗi. Nhưng bảng **lịch sử sự kiện đơn** có thể có nhiều hàng cho một đơn theo các phiên bản; khi đó phải chọn đúng snapshot/phiên bản theo mốc đối chiếu, không áp dụng máy móc phép kiểm này.

### 6.2. Kiểm tra dòng hàng và sự kiện hoàn bị lặp

```sql
SELECT source_system, source_order_id, source_line_id,
       COUNT(*) AS row_count
FROM audit_order_line
GROUP BY source_system, source_order_id, source_line_id
HAVING COUNT(*) > 1;

SELECT source_system, source_refund_id,
       COUNT(*) AS row_count
FROM audit_refund_event
GROUP BY source_system, source_refund_id
HAVING COUNT(*) > 1;
```

Đừng xóa mọi dòng trùng mã đơn: **hai dòng hàng cùng đơn nhưng khác `source_line_id` là hợp lệ**. Nếu refund được gửi lại, phải xác minh phiên bản trạng thái và quy tắc lựa chọn bản hiện hành thay vì xóa ngẫu nhiên.

### 6.3. Kiểm tra đơn thiếu dòng và dòng mồ côi

```sql
-- Đơn completed nhưng không có một dòng hàng nào.
SELECT h.source_system, h.source_order_id
FROM audit_order_header AS h
LEFT JOIN audit_order_line AS l
  ON l.source_system = h.source_system
 AND l.source_order_id = h.source_order_id
WHERE h.order_status = 'completed'
GROUP BY h.source_system, h.source_order_id
HAVING COUNT(l.source_line_id) = 0;

-- Dòng hàng không tìm thấy header tương ứng.
SELECT l.source_system, l.source_order_id, l.source_line_id
FROM audit_order_line AS l
LEFT JOIN audit_order_header AS h
  ON h.source_system = l.source_system
 AND h.source_order_id = l.source_order_id
WHERE h.source_order_id IS NULL;
```

Ngoài ra, phải kiểm tra `completed_at_utc` hoặc `approved_at_utc` không NULL cho bản ghi đủ điều kiện, số tiền parse được, mã tiền tệ và dấu số theo quy tắc, trạng thái thuộc miền hợp lệ, phạm vi nguồn không mất cửa hàng/kênh, và **các bảng đã được chốt cùng mốc as-of**. Kết quả các phép kiểm được lưu với `batch_id` và giá trị tiền bị ảnh hưởng.

Nếu bất kỳ lỗi trọng yếu nào còn tồn tại, báo **không đủ điều kiện đối chứng**; không tự điền 0 hoặc bỏ dòng lỗi để tạo một kết quả tưởng như khớp.

## 7. SQL đối chứng độc lập theo tháng

Câu truy vấn dưới đây **không tham chiếu bất cứ bảng tổng hợp hay semantic measure BI nào**. Nó đọc header, line và refund từ bộ kiểm toán, xác định tháng **theo giờ Việt Nam**, tính tiền và số đơn **ở các nhánh tách biệt**, rồi nối từng thành phần với lịch tháng.

**Giả định chạy:** PostgreSQL; các cột thời gian có kiểu `TIMESTAMPTZ`; dữ liệu kiểm toán đã đạt các kiểm tra phần 6; bảng refund đã phản ánh trạng thái cuối theo mốc as-of; mỗi đơn có đầy đủ các dòng. Mã nguồn là `TEXT`, tiền có kiểu số thập phân chính xác.

```sql
WITH
months(month_start) AS (
    VALUES (DATE '2026-11-01'),
           (DATE '2026-12-01'),
           (DATE '2027-01-01')
),
completed_headers AS (
    SELECT
        h.source_system,
        h.source_order_id,
        (h.completed_at_utc
           AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS completion_date_vn
    FROM audit_order_header AS h
    WHERE h.order_status = 'completed'
      AND (h.completed_at_utc
           AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          >= DATE '2026-11-01'
      AND (h.completed_at_utc
           AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          < DATE '2027-02-01'
),
orders_by_month AS (
    -- Header đã duy nhất: một header completed = một đơn.
    SELECT
        DATE_TRUNC('month', completion_date_vn)::date AS month_start,
        COUNT(*) AS completed_orders
    FROM completed_headers
    GROUP BY 1
),
sales_by_month AS (
    -- Một đơn có thể có nhiều line; SUM tiền theo line là hợp lệ.
    -- Không COUNT đơn từ số dòng của kết quả JOIN này.
    SELECT
        DATE_TRUNC('month', h.completion_date_vn)::date AS month_start,
        SUM(l.gross_amount_vnd) AS gross_sales_vnd,
        SUM(l.discount_amount_vnd) AS discount_vnd
    FROM completed_headers AS h
    JOIN audit_order_line AS l
      ON l.source_system = h.source_system
     AND l.source_order_id = h.source_order_id
    GROUP BY 1
),
refunds_by_month AS (
    SELECT
        DATE_TRUNC(
            'month',
            (r.approved_at_utc
               AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        )::date AS month_start,
        SUM(r.refund_amount_vnd) AS approved_refunds_vnd
    FROM audit_refund_event AS r
    WHERE r.refund_status = 'approved'
      AND (r.approved_at_utc
           AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          >= DATE '2026-11-01'
      AND (r.approved_at_utc
           AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
          < DATE '2027-02-01'
    GROUP BY 1
)
SELECT
    m.month_start,
    COALESCE(s.gross_sales_vnd, 0) AS gross_sales_vnd,
    COALESCE(s.discount_vnd, 0) AS discount_vnd,
    COALESCE(r.approved_refunds_vnd, 0) AS refund_vnd,
    COALESCE(s.gross_sales_vnd, 0)
      - COALESCE(s.discount_vnd, 0)
      - COALESCE(r.approved_refunds_vnd, 0) AS net_sales_vnd,
    COALESCE(o.completed_orders, 0) AS completed_orders
FROM months AS m
LEFT JOIN sales_by_month AS s
  ON s.month_start = m.month_start
LEFT JOIN refunds_by_month AS r
  ON r.month_start = m.month_start
LEFT JOIN orders_by_month AS o
  ON o.month_start = m.month_start
ORDER BY m.month_start;
```

### Vì sao thiết kế này đáng tin cậy hơn truy vấn ngắn một bảng?

1. **Đếm đơn từ header:** `orders_by_month` không JOIN với line, nên đơn `P-101` có hai sản phẩm vẫn chỉ đếm **một**.
2. **Tổng tiền từ line:** `sales_by_month` cộng tiền đúng grain dòng hàng và chỉ gắn với header đủ điều kiện `completed`.
3. **Hoàn tiền tính riêng:** `refunds_by_month` nhóm theo ngày **phê duyệt hoàn**, không JOIN từng sự kiện hoàn với từng dòng sản phẩm; tránh nhân tiền.
4. **Tháng độc lập với dữ liệu bán:** `months` bảo đảm **01/2027 xuất hiện** dù không có đơn bán mới; khoản hoàn khiến doanh thu tháng âm.
5. **Timezone tường minh:** không cắt phần ngày của timestamp UTC trước khi chuyển sang `Asia/Ho_Chi_Minh`.
6. **Khóa có namespace:** `source_system` là một phần phép nối, nên mã đơn giống nhau ở POS/WEB không bị gộp nhầm.

**Giới hạn của `COALESCE(...,0)`:** chỉ dùng trong kết quả trên khi **bộ nguồn đã được xác minh đầy đủ cho cả ba tháng** và khi không có giao dịch thuộc một loại thì số 0 là đúng. Nếu nguồn refund của tháng 01 chưa gửi, `COALESCE` sẽ làm tháng đó thành 0 và che mất lỗi. Phải kiểm soát **độ đầy đủ nguồn, batch và phạm vi** bên ngoài câu SQL trước khi công bố PASS.

Hàm `AT TIME ZONE` và `DATE_TRUNC` có cú pháp/semantics khác giữa PostgreSQL, SQL Server, BigQuery, Snowflake... Cần xác nhận kiểu đầu vào và đầu ra trong nền tảng thực tế; không sao chép công thức ngày giờ mà không thử các giao dịch gần 00:00 địa phương.

## 8. Sai lầm SQL phổ biến cần cố ý thử để nhận diện

### 8.1. Đếm dòng hàng thay vì đơn hàng

```sql
-- SAI nếu bảng có nhiều dòng trên mỗi đơn:
SELECT COUNT(*) AS wrong_order_count
FROM audit_order_line;
-- Dữ liệu mẫu: trả 4, trong khi thực tế có 3 đơn.
```

`COUNT(DISTINCT source_order_id)` cũng có thể sai khi hai nguồn dùng chung mã. Nếu muốn đếm distinct, cần sử dụng **cặp khóa thực sự** hoặc tạo tập khóa duy nhất trước khi đếm:

```sql
SELECT COUNT(*) AS completed_orders
FROM (
    SELECT source_system, source_order_id
    FROM audit_order_header
    WHERE order_status = 'completed'
    GROUP BY source_system, source_order_id
) AS unique_completed_orders;
```

Trong thực tế, query này cần lọc đúng tháng theo ngày hoàn tất và không được dùng `GROUP BY` để **che header duplicate chưa được điều tra**. Trong bài, header đã được kiểm tra duy nhất, nên có thể dùng `COUNT(*)` trực tiếp.

### 8.2. JOIN sự kiện hoàn vào dòng bán

Đơn `P-101` có **hai line** nhưng chỉ có một sự kiện hoàn `R-001` = 100.000 VND. Nếu nối refund theo mã đơn vào từng line rồi `SUM(refund_amount_vnd)`, có thể thành **200.000 VND hoàn** cho cùng giao dịch. Nguy cơ còn lớn hơn khi một đơn có nhiều dòng, nhiều lần hoàn, nhiều lần thanh toán.

**Khắc phục:** tổng hợp các fact theo grain phù hợp **trước khi JOIN**, hoặc dùng hai nhánh độc lập rồi kết hợp kết quả theo tháng. Nếu cần hoàn theo sản phẩm, phải có ánh xạ hoàn tới dòng hàng hoặc quy tắc phân bổ được nghiệp vụ duyệt.

### 8.3. Chỉ lấy tháng có giao dịch bán

Nếu dùng danh sách tháng từ `audit_order_header` rồi `LEFT JOIN` refund, **01/2027 bị mất** vì chỉ có refund. Hãy tạo lịch tháng độc lập (hoặc hợp nhất tập tháng từ cả sales/refund) và kiểm tra những tháng có tiền hoàn nhưng 0 đơn mới.

### 8.4. Nhóm theo tháng UTC

`P-102` hoàn tất lúc `2026-12-01 00:15+07:00` = `2026-11-30 17:15Z`. Nhóm theo UTC sẽ chuyển một đơn và **300.000 VND** từ tháng 12 sang tháng 11. Khi kiểm tra, cần có test cố định cho ngày 01 và cuối tháng.

### 8.5. Trộn trạng thái và mốc ghi nhận

Lọc refund bằng `created_at` nhưng dashboard dùng `approved_at`, hoặc đếm đơn `placed` trong khi dashboard đếm `completed`, sẽ tạo sai lệch ngay cả khi mọi dòng đều hợp lệ. Cần so khớp **ngữ nghĩa và kỳ** trước khi xem đây là lỗi kỹ thuật.

### 8.6. SUM qua nhiều loại tiền tệ và NULL

Không cộng VND với USD nếu chưa có hợp đồng quy đổi; không dùng số thực dấu phẩy động cho đối soát tiền khi có kiểu decimal chính xác. `SUM` trong SQL bỏ qua NULL; nếu một dòng tiền chưa xác minh bị NULL, tổng có thể nhìn “đẹp” nhưng thiếu giá trị. Phải chặn hoặc thống kê các lỗi trước khi tổng hợp.

## 9. So sánh kết quả đối chứng với báo cáo chính thức

Giả sử kết quả SQL phần 7 đã được lưu dưới tên **`audit_monthly_independent`** (bảng tạm hoặc bảng kiểm toán có `run_id`/`as_of`), còn bảng **`bi_monthly_export`** là bản xuất số liệu chính thức **từ dashboard/mart đang kiểm tra**, không phải từ truy vấn đối chứng.

Cả hai phải có các cột `month_start`, `gross_sales_vnd`, `discount_vnd`, `refund_vnd`, `net_sales_vnd`, `completed_orders` và cùng phạm vi thời gian. Cần lưu **tính toàn vẹn của bản xuất**, nguồn và thời điểm. Không sửa tay bảng một bên để “cho khớp”.

Truy vấn so sánh dưới đây là SQL PostgreSQL; `FULL OUTER JOIN` phát hiện **tháng bị thiếu ở một phía** thay vì chỉ kiểm tra các tháng cùng tồn tại.

```sql
SELECT
    COALESCE(a.month_start, b.month_start) AS month_start,
    a.net_sales_vnd AS audit_net_vnd,
    b.net_sales_vnd AS bi_net_vnd,
    b.net_sales_vnd - a.net_sales_vnd AS net_diff_vnd,
    a.completed_orders AS audit_orders,
    b.completed_orders AS bi_orders,
    b.completed_orders - a.completed_orders AS order_diff,
    CASE
        WHEN a.month_start IS NULL OR b.month_start IS NULL
            THEN 'MISSING_MONTH'
        WHEN a.net_sales_vnd IS NULL OR b.net_sales_vnd IS NULL
          OR a.completed_orders IS NULL OR b.completed_orders IS NULL
            THEN 'INVALID_NULL'
        WHEN a.gross_sales_vnd IS DISTINCT FROM b.gross_sales_vnd
          OR a.discount_vnd IS DISTINCT FROM b.discount_vnd
          OR a.refund_vnd IS DISTINCT FROM b.refund_vnd
          OR a.net_sales_vnd IS DISTINCT FROM b.net_sales_vnd
          OR a.completed_orders IS DISTINCT FROM b.completed_orders
            THEN 'FAIL'
        ELSE 'PASS'
    END AS reconciliation_status
FROM audit_monthly_independent AS a
FULL OUTER JOIN bi_monthly_export AS b
  ON b.month_start = a.month_start
ORDER BY COALESCE(a.month_start, b.month_start);
```

Để chạy, có thể lưu `SELECT` của phần 7 vào **bảng tạm `audit_monthly_independent`** theo khả năng hệ quản trị, rồi nhập bản xuất KPI vào `bi_monthly_export`. Bảng đối chứng nên có **khóa (`run_id`, `month_start`)** nếu lưu nhiều lần chạy; khi so sánh, lọc đúng một `run_id` để tránh nhân tháng.

**Đừng chỉ so kết quả thuần.** Ví dụ gross của BI cao hơn 50.000 nhưng refund cũng cao hơn 50.000 sẽ làm net trùng ngẫu nhiên. Vì thế cần so **gross, giảm giá, hoàn, net, số đơn** và nếu cần cả **số dòng/số refund, số nguồn và trạng thái đầy đủ**.

### Phân tích chênh lệch tuyệt đối và tương đối

```sql
SELECT
    a.month_start,
    b.net_sales_vnd - a.net_sales_vnd AS signed_diff_vnd,
    ABS(b.net_sales_vnd - a.net_sales_vnd) AS abs_diff_vnd,
    ROUND(
        100.0 * ABS(b.net_sales_vnd - a.net_sales_vnd)
        / NULLIF(ABS(a.net_sales_vnd), 0),
        4
    ) AS diff_percent
FROM audit_monthly_independent AS a
JOIN bi_monthly_export AS b
  ON b.month_start = a.month_start;
```

Nếu **mẫu số đối chứng bằng 0**, `diff_percent` là NULL, **không tự xem là chênh lệch 0%**. Khi kết quả âm, dùng trị tuyệt đối ở mẫu số nếu KPI/kiểm tra quy định như vậy; đồng thời giữ `signed_diff_vnd` để biết chiều lệch. Đơn vị tiền nguyên VND có thể yêu cầu **khớp tuyệt đối**; nếu chính sách cho ngưỡng sai số do làm tròn/quy đổi, phải ghi **ngưỡng tuyệt đối và tương đối, trường hợp mẫu số 0, người phê duyệt và phạm vi**.

## 10. Từ bảng chênh lệch tìm nguyên nhân gốc

Giả sử bảng BI sai theo cách minh họa:

| Tháng | Đối chứng thuần | Dashboard thuần | Chênh BI − đối chứng | Đối chứng số đơn | Dashboard số đơn |
|---|---:|---:|---:|---:|---:|
| 11/2026 | **1.620.000** | 1.670.000 | **+50.000** | 2 | 3 |
| 12/2026 | **200.000** | 300.000 | **+100.000** | 1 | 1 |
| 01/2027 | **−200.000** | 0 | **+200.000** | 0 | 0 |

Các chênh lệch này không phải ngẫu nhiên:

- **11/2026:** BI bỏ sót refund 50.000 của `R-002`, đồng thời dùng `COUNT(*)` trên **dòng hàng** nên đếm `P-101` hai lần.
- **12/2026:** BI không trừ refund 100.000 của `R-001`, mặc dù nó được duyệt tháng 12.
- **01/2027:** BI lấy tháng từ bảng đơn bán và bỏ mất **tháng chỉ có hoàn** `R-003` = 200.000.

Đây là **các nguyên nhân giả định phù hợp với số mẫu**, không phải bằng chứng để kết luận lỗi ở hệ thống thực. Trong dự án thật, cần truy lại **ID sự kiện, ngày, trạng thái, control và phép biến đổi** trước khi xác định nguyên nhân.

### Quy trình khoanh vùng sai lệch

1. **Khóa cùng phiên:** kiểm tra nguồn, lịch chốt, `as_of`, timezone, đơn vị, trạng thái và định nghĩa KPI giữa hai bên.
2. **So các thành phần:** gross, discount, refund, order count; không chỉ net.
3. **Chia theo tháng → ngày:** tìm ngày đầu tiên có chênh lệch, đặc biệt quanh ranh giới tháng và thời điểm nhận hoàn tiền.
4. **Chia theo nguồn:** POS/WEB, loại đơn, kênh, cửa hàng; xem nguồn nào bị mất hoặc cộng hai lần.
5. **Kiểm tra khóa:** đối chiếu header–line, ID refund duy nhất, JOIN dimension, bản gửi lại.
6. **Tìm sự kiện lệch:** dùng `anti join` hoặc so tập ID, bao gồm các khoản chỉ xuất hiện ở một bên.
7. **Sửa đúng lớp:** sửa nguồn/ETL/semantic tùy nguyên nhân; chạy lại kỳ bị ảnh hưởng, không vá con số trên dashboard bằng một hằng số.
8. **Nghiệm thu lại:** chạy độc lập cả ba thành phần, xác nhận PASS và ghi phiên bản đã sửa.

### Một số hướng tra cứu chi tiết

Nếu nghi **thiếu hoàn tháng 12**, trích danh sách refund approved theo tháng từ bảng kiểm toán, rồi so từng `(source_system, source_refund_id)` với log sự kiện refund đã vào mô hình BI. Nếu nghi **đếm đơn sai**, lấy danh sách `(source_system, source_order_id)` của tháng và kiểm tra số dòng hàng mỗi đơn.

```sql
-- Phát hiện các đơn có nhiều dòng hàng: không được COUNT dòng làm đơn.
SELECT
    source_system,
    source_order_id,
    COUNT(*) AS line_count,
    SUM(gross_amount_vnd - discount_amount_vnd)
        AS after_discount_vnd
FROM audit_order_line
GROUP BY source_system, source_order_id
HAVING COUNT(*) > 1;
```

Câu SQL trên chỉ là **bước chẩn đoán**; để xét đúng một tháng phải nối thêm header và lọc `completed_at_utc` theo múi giờ VN như phần 7. Không lấy `line_count > 1` là bằng chứng dữ liệu bị trùng: một đơn có nhiều sản phẩm là chuyện bình thường.

## 11. Sai lệch do dữ liệu đến muộn và điều chỉnh lịch sử

Một khoản hoàn tiền được duyệt ngày 03/12 nhưng file chuyển tới BI ngày 05/12. Dashboard chốt ngày 04/12 có thể chưa có khoản này; truy vấn kiểm toán chạy ngày 06/12 lại đã có. Hai bên khác `as_of` sẽ lệch, dù cả hai đúng với **những gì hệ thống biết tại thời điểm**.

Muốn đối chứng công bằng, cần ghi:

| Metadata | Ý nghĩa |
|---|---|
| `report_period` | Các tháng được so sánh |
| `as_of_utc` | Mốc đến đó dữ liệu nguồn/biến đổi được chốt |
| `source_batch_id` / snapshot | Lô, phiên nguồn và control đã dùng |
| `query_version` | Phiên bản SQL độc lập, định nghĩa KPI và quy tắc timezone |
| `bi_release_id` | Bản semantic/dashboard/bảng xuất được đối chiếu |
| `audit_run_id` / `checked_at_utc` | Lần đối chứng và thời gian chạy |
| `completeness_status` | Đã đủ nguồn/chưa đủ, phạm vi bị ảnh hưởng |
| `reviewer` | Người kiểm tra, người duyệt chênh lệch hoặc ngoại lệ |

**Chính sách kỳ chốt:** nếu doanh nghiệp cho phép hoàn tiền muộn làm thay đổi KPI tháng trước, phải tái tính đúng kỳ theo quy tắc và phát hành lại có chú thích. Nếu kỳ đã khóa kế toán hoặc có quy tắc điều chỉnh riêng, phải xây đối chứng theo **chính sách kỳ đã chốt**, không tự viết lại lịch sử từ trạng thái nguồn hiện tại.

Chạy đối chứng **trước và sau** tái tính là một bằng chứng hữu ích: trước chỉ ra tháng/ID lệch; sau xác nhận mart, measure và bản xuất đã khớp. Không xóa log kiểm tra cũ để “lịch sử luôn PASS”.

## 12. Tổ chức kiểm tra thành quy trình vận hành định kỳ

Kiểm tra độc lập không chỉ chạy một lần trong giai đoạn nghiệm thu. Có thể đưa thành một phần của **pipeline chất lượng**:

```mermaid
flowchart TD
    A[Chốt kỳ và mốc as_of] --> B[Kiểm tra đủ nguồn và control totals]
    B --> C{Nguồn đủ và khóa hợp lệ?}
    C -->|Không| D[BLOCKED / chờ dữ liệu, ghi ngoại lệ]
    C -->|Có| E[Chạy SQL đối chứng độc lập]
    E --> F[Xuất KPI tháng từ hệ thống BI]
    F --> G[So gross, discount, refund, net, đơn]
    G --> H{Khớp theo chính sách?}
    H -->|Không| I[FAIL / truy vết tới tháng-ngày-nguồn-ID]
    H -->|Có| J[PASS / lưu bằng chứng và công bố]
    I --> K[Sửa, tái tính kỳ bị ảnh hưởng]
    K --> E
```

Một lịch minh họa:

- **Hằng ngày:** kiểm tra độ mới, đầy đủ nguồn, khóa duy nhất, đối soát những ngày/những tháng bị dữ liệu mới tác động.
- **Sau chốt tháng:** tạo snapshot đối chứng độc lập, kiểm tra đủ mọi ngày/cửa hàng/kênh và tổng KPI, lưu `as_of` cùng bản phát hành.
- **Sau thay đổi công thức KPI hoặc pipeline:** chạy hồi quy nhiều tháng, đặc biệt giao dịch sát ranh giới tháng, hoàn muộn, đơn nhiều line và kỳ có âm/không có đơn mới.
- **Sau sự cố:** khôi phục dữ liệu nguồn, tái chạy theo phạm vi kiểm soát, so sánh các khoản trước/sau và thông báo những kỳ đã thay đổi.

### Mức xử lý khi đối chứng không đạt

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| `PASS` | Nguồn đầy đủ, metadata trùng, các chỉ số khớp ngưỡng đã duyệt | Ghi bằng chứng, cho phép bước công bố |
| `FAIL` | Nguồn đầy đủ nhưng có chênh lệch số tiền/đơn/thành phần | Chặn hoặc gắn cờ theo mức trọng yếu; mở điều tra |
| `MISSING_MONTH` | Một bên không có tháng bắt buộc | Điều tra lịch, bộ lọc, tháng chỉ có hoàn |
| `BLOCKED_SOURCE` | Thiếu file/control, chưa chốt, khóa trùng hoặc ngoại lệ quan trọng | Không gọi số BI là đúng chỉ vì hai query tình cờ khớp |
| `NOT_COMPARABLE` | Khác as-of, định nghĩa, múi giờ hoặc phiên KPI | Đồng bộ hợp đồng và chạy lại; không ghi FAIL kỹ thuật giả |

Điều kiện công bố nên do **chủ KPI, chủ dữ liệu và người vận hành** thống nhất. Bảng điều khiển cho người ra quyết định cần hiển thị **kỳ dữ liệu, thời gian làm mới, phiên KPI và trạng thái kiểm tra** khi dữ liệu còn thiếu/chưa chốt.

## 13. Hiệu năng và kiểm thử trên dữ liệu lớn

Truy vấn kiểm toán có thể phải quét lượng dữ liệu chi tiết lớn. Vì đây là **đối chứng độc lập**, tối ưu hiệu năng không được biến truy vấn trở thành lời gọi tới chính mart cần kiểm tra.

Một số kỹ thuật thực tế:

- Giới hạn **tháng cần kiểm**, dùng phạm vi ngày nửa mở `[start_date, end_date)` thay vì so tháng bằng chuỗi.
- Nếu cột nguồn có chỉ mục/partition trên `TIMESTAMPTZ`, đổi **ranh giới ngày giờ địa phương sang UTC một lần** rồi lọc trực tiếp timestamp để tận dụng truy vấn hiệu quả, vẫn dùng ngày VN khi `GROUP BY`.
- Chỉ đọc cột cần đối chiếu; tránh `SELECT *` cho bảng lớn.
- Tạo tập header đủ điều kiện trước khi nối line; kiểm tra unique và tính toàn vẹn trước, không đẩy các lỗi này vào dashboard.
- Lưu tạm kết quả đối chứng theo `run_id` khi phải so với nhiều bản xuất BI; không ghi đè chứng cứ của kỳ trước.
- Có thể đối soát toàn bộ tháng và **đào sâu theo ngày/nguồn** khi FAIL. Với KPI trọng yếu, không thay kiểm tra tổng đầy đủ bằng lấy mẫu ngẫu nhiên rồi tuyên bố đạt.
- Chạy ở môi trường được phép, bảo vệ hệ thống giao dịch khỏi truy vấn nặng; ưu tiên bản sao/đầu ra kiểm toán có control và quyền phù hợp.

**Không giới hạn kết quả bằng `LIMIT` rồi tính SUM** nếu chưa có thiết kế lấy mẫu hợp lệ: số liệu sẽ chỉ phản ánh một phần dữ liệu. Khi truy vấn độc lập chạy chậm, hãy tối ưu đường đọc/partition hoặc lịch chạy; không dùng lại pre-aggregate chưa được xác minh để đạt tốc độ nhưng mất tính độc lập.

## 14. Đưa phép đối chứng vào Excel, Power BI, Tableau và Looker

| Công cụ | Cách áp dụng | Lưu ý |
|---|---|---|
| **Excel / Power Query** | Nhập hai bảng KPI tháng từ hai đường độc lập, ghép theo tháng, tính chênh VND và số đơn, đặt trạng thái | Tháng là Date, không phải chuỗi “11/26” dễ hiểu nhầm; mã nguồn là Text; không sửa bằng tay số để khớp |
| **Power BI** | Xuất measure theo tháng từ semantic model đang thử, so với bảng đối chứng SQL; hiển thị từng thành phần và trạng thái | Kiểm tra cùng múi giờ/kỳ, filter/RLS và `BLANK` so với 0; measure dashboard không được dùng làm cả hai phía |
| **Tableau** | Xuất aggregate KPI theo tháng và so với kết quả SQL độc lập; có thể dựng dashboard kiểm soát sai lệch | Kiểm tra mức chi tiết của calculation, join và bộ lọc của báo cáo |
| **Looker** | Lấy kết quả theo tháng từ Explore/dashboard, so với bảng kiểm toán; lưu điều kiện query và phiên LookML | Không lấy measure của Explore làm “đáp án độc lập”; kiểm tra join, quyền và cache |

Để việc kiểm tra thật sự độc lập, **kết quả SQL đối chứng được tính trước và lưu theo run**, còn kết quả công cụ BI được xuất riêng tại cùng mốc dữ liệu. Một dashboard kiểm tra sai lệch có thể trực quan hóa hai bảng kết quả nhưng không nên bí mật lấy chung một công thức tạo cả hai.

Trong Power BI, đôi khi `BLANK()` được thay bằng 0 để nhìn đẹp; trong Excel, ô rỗng có thể khác số 0; trong Tableau/Looker, NULL có thể bị loại khi tổng hợp. **Tháng không có đơn mới nhưng có refund phải là −200.000**, không phải mất tháng hoặc 0. Cần thử riêng trường hợp này ở cả lớp SQL và giao diện.

## 15. Bài thực hành: xây phép đối chứng và tìm lỗi hai tháng

**Bối cảnh độc lập với bộ mẫu ở phần 5.** Một nhóm BI chuẩn bị báo cáo tháng **11–12/2026**. Quy tắc KPI:

- Đơn `completed` được đếm **một lần theo tháng hoàn tất** (giờ Việt Nam), dù đơn có nhiều dòng hàng.
- Doanh thu gộp và giảm giá từ **các dòng** của đơn hoàn tất.
- Hoàn tiền `approved` được trừ theo **tháng phê duyệt hoàn**, không chuyển về tháng bán.
- Giá trị **VND chưa VAT**; đã có bằng chứng hai nguồn đơn và nguồn hoàn đều chốt đủ tới hết 31/12/2026.
- Dữ liệu giả định là bản trích xuất độc lập, mỗi khóa nguồn/line/refund đều duy nhất và hợp lệ.

### Dữ liệu đơn

| Nguồn | Đơn | Thời điểm hoàn tất (VN) | Trạng thái |
|---|---|---|---|
| POS | `N-01` | `2026-11-30 23:50+07:00` | completed |
| WEB | `N-02` | `2026-11-15 15:00+07:00` | completed |
| POS | `D-01` | `2026-12-01 00:10+07:00` | completed |
| WEB | `D-02` | `2026-12-12 12:00+07:00` | completed |

### Dòng hàng

| Nguồn/đơn | line_id | Gộp | Giảm giá |
|---|---|---:|---:|
| POS / N-01 | 1 | 500.000 | 50.000 |
| POS / N-01 | 2 | 250.000 | 0 |
| WEB / N-02 | 1 | 400.000 | 40.000 |
| POS / D-01 | 1 | 300.000 | 0 |
| WEB / D-02 | 1 | 900.000 | 100.000 |

### Giao dịch hoàn tiền

| refund_id | Ngày được duyệt (VN) | Đơn gốc | Tiền hoàn |
|---|---|---|---:|
| `RF-N` | 2026-11-18 | WEB / N-02 | 80.000 |
| `RF-D1` | 2026-12-03 | POS / N-01 | 100.000 |
| `RF-D2` | 2026-12-15 | WEB / D-02 | 50.000 |

Nhóm BI đã xuất số **đang cần kiểm tra**:

| Tháng | Doanh thu thuần BI | Số đơn BI |
|---|---:|---:|
| 11/2026 | **1.060.000 VND** | **3** |
| 12/2026 | **1.050.000 VND** | **2** |

**Yêu cầu thực hành:**

1. Viết SQL tính lại các cột `gross_sales_vnd`, `discount_vnd`, `refund_vnd`, `net_sales_vnd` và `completed_orders` cho hai tháng **không sử dụng mart/measure BI**.
2. Tính tay chỉ số đối chứng và **chênh lệch BI − đối chứng** theo từng tháng.
3. Nêu ít nhất **hai lỗi SQL** có thể giải thích kết quả BI và một cách kiểm tra bằng ID/sự kiện để xác minh giả thuyết.
4. Giải thích vì sao đơn `D-01` thuộc tháng 12 theo giờ Việt Nam dù có thể thuộc ngày 30/11 UTC.
5. Thiết kế kiểm tra `FULL OUTER JOIN` để bắt tháng thiếu, và quy tắc xử lý `NULL`/0 trong dữ liệu đủ và dữ liệu thiếu nguồn.
6. Nếu nguồn ngày 05/01/2027 mới báo thêm khoản hoàn 30.000 VND với **ngày phê duyệt thực là 30/12/2026**, mô tả cách tái tính kết quả tháng 12 và lưu bằng chứng as-of/release.

### Gợi ý tự đối chiếu

| Tháng | Gộp | Giảm giá | Hoàn | **Thuần đối chứng** | **Số đơn** | **Chênh thuần BI − đối chứng** |
|---|---:|---:|---:|---:|---:|---:|
| **11/2026** | 1.150.000 | 90.000 | 80.000 | **980.000** | **2** | **+80.000** |
| **12/2026** | 1.200.000 | 100.000 | 150.000 | **950.000** | **2** | **+100.000** |
| **Tổng hai tháng** | **2.350.000** | **190.000** | **230.000** | **1.930.000** | **4** | **+180.000** |

- Tháng 11 có **hai đơn**, dù `N-01` có hai dòng; BI đếm 3 là dấu hiệu có thể đã dùng `COUNT(*)` trên bảng line. Chênh +80.000 có thể do thiếu refund `RF-N`.
- Tháng 12 có hai đơn và 150.000 VND hoàn; chênh +100.000 có thể do bỏ sót refund `RF-D1` của đơn bán ở **tháng trước**. Chỉ lọc refund theo tháng của đơn gốc sẽ tạo sai lệch nếu KPI dùng ngày hoàn.
- `D-01` lúc 00:10 ngày 01/12 giờ Việt Nam tương đương **17:10 ngày 30/11 UTC**. Phải chuyển timezone trước khi nhóm tháng.
- Khi nhận hoàn muộn 30.000 VND ngày phê duyệt **30/12**, kết quả đối chứng **tháng 12 mới = 950.000 − 30.000 = 920.000 VND**. Số đơn tháng 12 **vẫn là 2**. Lần đối soát mới chỉ công bằng khi BI và audit đều dùng **cùng mốc dữ liệu mới**, với `run_id` và thông báo kỳ đã tái tính.
- Để xác nhận các giả thuyết, so ID refund có mặt hai bên, kiểm tra số dòng/đơn theo (`source_system`, `source_order_id`) và đối chiếu chi tiết ngày 01/12. Không kết luận chỉ dựa trên giá trị chênh trùng với một refund.

## 16. Checklist trước khi ký xác nhận đối chứng tháng

- [ ] Có **định nghĩa KPI** được duyệt: doanh thu loại nào, trạng thái đơn/hoàn, VAT, tiền tệ, ngày nghiệp vụ và cách tính số đơn.
- [ ] Đã chốt **khoảng tháng, timezone, phạm vi nguồn, `as_of` và phiên dashboard** trước khi so sánh.
- [ ] Truy vấn đối chứng **không gọi lại mart, view hoặc measure đang được kiểm tra**; nêu giới hạn độc lập nếu dùng chung curated.
- [ ] Nguồn kiểm toán có **control totals, batch, snapshot và bằng chứng đầy đủ**; không coi file thiếu là doanh thu 0.
- [ ] Header, line và refund được kiểm tra **khóa duy nhất theo grain**, ngoại lệ không bị xóa âm thầm.
- [ ] Số đơn được tính từ **đơn duy nhất**, không từ số dòng hàng hay JOIN với sự kiện hoàn.
- [ ] Mã nguồn có **namespace**; `JOIN` dùng cả nguồn và ID, không gộp hai đơn trùng mã ở hệ khác.
- [ ] Trạng thái hoàn và **tháng phê duyệt hoàn** được áp dụng đúng, có kiểm thử trường hợp chỉ có hoàn và doanh thu âm.
- [ ] Trước `GROUP BY` đã chuyển timestamp sang **múi giờ nghiệp vụ**; đã thử giao dịch gần 00:00 đầu tháng.
- [ ] So **gross, discount, refund, net, số đơn** theo tháng, không chỉ so một tổng cuối kỳ.
- [ ] Có `FULL OUTER JOIN` hoặc cơ chế tương đương để phát hiện **tháng mất ở một bên**, NULL bất thường và sai khác từng thành phần.
- [ ] Ngưỡng chênh lệch **tuyệt đối/tương đối** và trường hợp mẫu số 0 được quy định, không tự bỏ qua chênh do “nhỏ”.
- [ ] Khi FAIL, đã khoanh vùng **tháng → ngày → nguồn → ID**, ghi nguyên nhân và chạy lại sau sửa; không chỉnh tay dashboard.
- [ ] Kết quả PASS/FAIL/BLOCKED lưu **`run_id`, `as_of`, phiên SQL, phiên BI, reviewer và bằng chứng**.
- [ ] Các kỳ bị hoàn/sửa dữ liệu muộn có **kế hoạch backfill, tái đối soát, thay đổi phiên bản và thông báo cho người dùng**.

**Một truy vấn đối chứng độc lập tốt không chỉ trả ra một con số giống dashboard.** Nó phải chứng minh hai hệ tính **cùng một chỉ số từ cùng phạm vi nghiệp vụ**, chỉ ra thành phần nào lệch và hỗ trợ lần theo đến chứng từ nguồn. Khi duy trì kiểm tra này mỗi kỳ, doanh nghiệp có thể sử dụng kết quả trên Excel, Power BI, Tableau hay Looker để ra quyết định với khả năng giải thích và đối soát rõ ràng.
