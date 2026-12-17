# Chuẩn hóa so sánh theo kỳ, cùng kỳ và mức hoàn thành mục tiêu

## 1. Vì sao phải chuẩn hóa cách so sánh chỉ số?

Trong hệ thống Business Intelligence (BI), việc tính đúng **doanh thu tháng này** mới trả lời được một phần câu hỏi kinh doanh. Người quản lý còn muốn biết doanh thu **tăng hay giảm so với tháng trước**, **khác gì so với cùng tháng năm trước** và **đã đạt bao nhiêu phần trăm kế hoạch**. Ba phép so sánh này có ba mốc tham chiếu khác nhau. Nếu chọn nhầm mốc, cộng tỷ lệ sai cách hoặc dùng dữ liệu chưa hoàn tất, dashboard có thể đưa ra tín hiệu trái với thực tế.

Ví dụ: doanh thu tháng 11 tăng 20% so với tháng 10 nhưng mới đạt 96% kế hoạch. Hai kết luận **đều có thể đúng**: doanh nghiệp đang tăng trưởng nhưng vẫn thiếu 4% so với mục tiêu. Người xem cần thấy rõ tên KPI, kỳ hiện tại, kỳ tham chiếu, công thức, đơn vị, độ mới của dữ liệu và phạm vi cửa hàng áp dụng.

Sau bài học thuộc chương **Chỉ số kinh doanh**, người học có thể:

- Phân biệt so sánh với **kỳ liền trước** (period-over-period), **cùng kỳ năm trước** (year-over-year) và **mục tiêu** (actual versus target).
- Xác định đúng các khoảng thời gian tương đương, kể cả dữ liệu tháng đang chạy (MTD), năm đang chạy (YTD) và các kỳ chưa chốt.
- Tính mức chênh lệch tuyệt đối, tỷ lệ tăng trưởng, tỷ lệ hoàn thành mục tiêu và phân biệt **phần trăm (%)** với **điểm phần trăm (percentage points)**.
- Tổng hợp chính xác KPI theo cửa hàng, vùng hoặc kênh, xử lý các trường hợp thiếu mốc tham chiếu, mốc bằng 0 và dữ liệu đến muộn.
- Triển khai quy tắc chung trong bảng tính Excel hoặc lớp chỉ số của Power BI, Tableau, Looker và kiểm thử trước khi phát hành báo cáo.

## 2. Chuẩn hóa từ điển so sánh và kỳ thời gian

Đặt `A` là **giá trị thực tế của kỳ đang xem** (actual), `P` là **giá trị thực tế kỳ liền trước**, `Y` là **giá trị thực tế cùng kỳ năm trước** và `T` là **mục tiêu của chính kỳ đang xem** (target). Mọi đại lượng phải cùng **định nghĩa KPI, đơn vị, phạm vi tổ chức, bộ lọc và quy tắc ghi nhận** thì mới có thể so sánh trực tiếp.

| Khái niệm | Ví dụ khi kỳ đang xem là tháng 11/2026 | Câu hỏi kinh doanh |
| --- | --- | --- |
| Kỳ hiện tại (`A`) | 01/11–30/11/2026 | Kết quả thực tế là bao nhiêu? |
| Kỳ liền trước (`P`) | 01/10–31/10/2026 | So với tháng vừa rồi biến động thế nào? |
| Cùng kỳ năm trước (`Y`) | 01/11–30/11/2025 | So với mùa vụ tương ứng năm ngoái thế nào? |
| Mục tiêu (`T`) | Kế hoạch đã duyệt cho tháng 11/2026 | Đạt được bao nhiêu so với cam kết? |

**So sánh theo kỳ** ở đây là so với **kỳ liền trước cùng độ hạt thời gian**: ngày với ngày trước, tuần với tuần trước, tháng với tháng trước, quý với quý trước. Khi một biểu đồ đang ở cấp tháng, so sánh tháng 11 với tháng 10 được gọi là *month-over-month* (MoM). Khi ở cấp quý, so sánh quý IV với quý III là *quarter-over-quarter* (QoQ). Đừng dùng tên “MoM” cho phép so sánh giữa hai khoảng 30 ngày tùy chọn nếu chưa quy định rõ đó là cửa sổ trượt.

**So sánh cùng kỳ** thường là cùng tuần/tháng/quý hoặc khoảng ngày tương ứng của **năm trước** (YoY). Cùng kỳ giúp nhận diện yếu tố mùa vụ nhưng không tự loại bỏ tác động của ngày nghỉ, số ngày làm việc, chương trình khuyến mại hay thay đổi số lượng cửa hàng.

**Hoàn thành mục tiêu** so sánh thực tế với một số kế hoạch có kỳ hiệu lực và phiên bản đã duyệt. Kế hoạch không phải số thực tế kỳ trước. Một KPI tăng trưởng tốt vẫn có thể dưới kế hoạch; ngược lại, vượt kế hoạch chưa chắc đồng nghĩa tăng so với năm trước.

### 2.1. Định nghĩa kỳ và lịch chuẩn

Trước khi tính toán, cần chốt:

1. **Múi giờ và ngày nghiệp vụ:** ví dụ `Asia/Ho_Chi_Minh`, ngày đặt đơn hay ngày thanh toán, và thời điểm doanh thu được ghi nhận.
2. **Lịch sử dụng:** tháng theo lịch dương, quý tài chính, tuần bắt đầu thứ Hai theo ISO, hoặc lịch bán lẻ 4–4–5; mỗi lựa chọn tạo ranh giới kỳ khác nhau.
3. **Cấp kỳ đang xem:** ngày, tuần, tháng, quý, năm, 7 ngày gần nhất hoặc 28 ngày gần nhất. Cửa sổ trượt cần ghi rõ điểm đầu/cuối và cách chọn khoảng trước tương ứng.
4. **Trạng thái kỳ:** đã chốt toàn kỳ hay mới có dữ liệu đến một thời điểm. Ghi cả ngày cuối được bao phủ và thời điểm tải thành công gần nhất.
5. **Phạm vi so sánh:** cùng tập cửa hàng, cùng kênh, cùng phân loại sản phẩm và cùng quy tắc chuyển đổi tiền tệ hay không.

Về mặt kỹ thuật, nên lưu khoảng thời gian dưới dạng **đầu kỳ bao gồm, cuối kỳ loại trừ**. Ví dụ tháng 11/2026 ở múi giờ đã chọn là `[2026-11-01 00:00, 2026-12-01 00:00)`. Cách này tránh bỏ sót giao dịch ở giây cuối tháng và tránh đếm trùng đúng thời điểm chuyển kỳ. Mô hình ngày chuẩn (`dim_date`) nên chứa ngày, tháng, quý, năm, ngày làm việc, tuần ISO và kỳ tài chính nếu cần.

### 2.2. Kỳ đã chốt, MTD và YTD không được đánh đồng

Giả sử báo cáo ngày **12/11/2026** chỉ có dữ liệu hoàn chỉnh tới hết **11/11/2026**. Khi đó:

| Phép xem | Kỳ hiện tại | Kỳ tham chiếu tương thích |
| --- | --- | --- |
| MTD so với tháng liền trước | 01–11/11/2026 | 01–11/10/2026 |
| MTD so với cùng kỳ năm trước | 01–11/11/2026 | 01–11/11/2025 |
| Tháng đầy đủ | Chỉ được dùng khi đã có dữ liệu cả tháng 11 | Cả tháng 10/2026 hoặc cả tháng 11/2025 |
| YTD so với cùng kỳ năm trước | 01/01–11/11/2026 | 01/01–11/11/2025 |

Lấy **11 ngày hiện tại** so với **30 hoặc 31 ngày của kỳ tham chiếu** làm tỷ lệ tăng trưởng có thể giảm giả tạo. Đôi khi doanh nghiệp cần so sánh theo **cùng số ngày làm việc** hoặc **cùng thứ trong tuần**, khi ấy phải ghi rõ quy tắc thay thế cho cách so sánh cùng ngày của tháng.

Ngày 29/02, tuần ISO thứ 53, năm tài chính lệch lịch dương và tháng 30/31 ngày cần quy tắc ghép kỳ riêng. Không tự giả định rằng “lùi đúng 365 ngày” luôn là cùng ngày năm trước. Khi thay đổi lịch so sánh, phải công bố trong định nghĩa KPI.

## 3. Các công thức chuẩn và cách đọc đúng

Với KPI mà **giá trị càng lớn càng tốt** (ví dụ doanh thu thuần, số khách hàng mua lại), các công thức thường dùng là:

| Chỉ số | Công thức | Ý nghĩa |
| --- | --- | --- |
| Chênh lệch với kỳ trước | `A - P` | Tăng/giảm bao nhiêu đơn vị so với kỳ liền trước |
| Tăng trưởng theo kỳ (MoM/QoQ/PoP) | `(A - P) / P × 100%`, với `P > 0` | Tỷ lệ biến động tương đối so với nền kỳ trước |
| Chênh lệch cùng kỳ | `A - Y` | Tăng/giảm bao nhiêu đơn vị so với cùng kỳ năm trước |
| Tăng trưởng cùng kỳ (YoY) | `(A - Y) / Y × 100%`, với `Y > 0` | Tỷ lệ biến động so với nền cùng kỳ năm trước |
| Tỷ lệ hoàn thành mục tiêu | `A / T × 100%`, với `T > 0` | Thực hiện được bao nhiêu phần trăm mục tiêu |
| Chênh lệch mục tiêu (*gap*) | `A - T` | Còn thiếu (âm) hoặc vượt (dương) bao nhiêu đơn vị |
| Chênh lệch mục tiêu theo % | `(A - T) / T × 100%`, với `T > 0` | Thiếu hoặc vượt mục tiêu bao nhiêu % so với mục tiêu |

**Đơn vị phải đi cùng công thức:** `A - P` có đơn vị VND, đơn hàng hoặc khách hàng; các tỷ lệ có đơn vị `%`. Không gắn ký hiệu `%` vào chênh lệch tuyệt đối. Tỷ lệ hoàn thành 96% tương ứng **thiếu 4% so với mục tiêu**, không phải “giảm 4 điểm phần trăm so với tháng trước” trừ khi đang so sánh *hai tỷ lệ hoàn thành* ở hai kỳ khác nhau.

### 3.1. Phần trăm thay đổi và điểm phần trăm là hai phép đo khác nhau

Giả sử tỷ lệ chuyển đổi tăng từ **20%** lên **25%**:

- Chênh lệch tuyệt đối giữa hai tỷ lệ là `25% - 20% = 5 điểm phần trăm` (*percentage points*, viết tắt `đpt`).
- Tăng trưởng tương đối là `(25% - 20%) / 20% = 25%`.

Hai con số **5 đpt** và **25%** diễn đạt những khía cạnh khác nhau của cùng một biến động. Trong dashboard nên dùng “Tăng 5 điểm phần trăm” khi nói chênh lệch tỷ lệ chuyển đổi, và “Tăng tương đối 25%” khi so trên nền tỷ lệ ban đầu.

### 3.2. Khi nào công thức cần điều chỉnh?

Các công thức trên **không mặc nhiên áp dụng y hệt cho mọi KPI**:

- **Mẫu số bằng 0:** nếu `P = 0`, `Y = 0` hoặc `T = 0`, phép chia tương ứng không xác định. Hiển thị `N/A`, “Không có nền so sánh” hoặc trạng thái nghiệp vụ đã thống nhất; không tự gán tăng trưởng `100%` hay hoàn thành `0%`.
- **Mẫu số âm:** doanh thu có thể bị âm do điều chỉnh, lợi nhuận có thể âm. Tỷ lệ tăng trưởng với nền âm thường khó diễn giải, cần hiển thị chênh lệch tuyệt đối hoặc áp dụng quy tắc riêng được phê duyệt. Không suy diễn tăng/giảm tốt xấu chỉ theo dấu của tỷ lệ.
- **Dữ liệu thiếu khác số 0 thực:** “chưa có số tháng trước” khác với “tháng trước không có doanh thu”. Cần lưu trạng thái dữ liệu, không dùng `COALESCE` biến mọi giá trị thiếu thành 0 trước khi xác định nguyên nhân.
- **KPI càng nhỏ càng tốt:** ví dụ chi phí, tỷ lệ lỗi, thời gian xử lý. Có thể dùng `T - A` làm **khoảng tiết kiệm so với trần**, hoặc tỷ lệ tiết kiệm `(T - A) / T` khi `T > 0`. Không tự xem `A/T > 100%` là kết quả tốt đối với chỉ số loại này.
- **KPI dạng tỷ lệ:** tỷ lệ chuyển đổi, tỷ lệ hoàn hàng, lợi nhuận gộp % phải được tính lại từ tử số và mẫu số của cùng phạm vi, không cộng hoặc lấy trung bình giản đơn tỷ lệ các nhóm.

## 4. Ví dụ tính tay: hai cửa hàng và ba mốc so sánh

Doanh nghiệp bán lẻ muốn đánh giá **doanh thu thuần** của tháng 11/2026 theo cửa hàng. Dữ liệu dưới đây là **giả định phục vụ học tập**, đơn vị **triệu VND**, kỳ đều đã chốt. Doanh thu thuần được định nghĩa nhất quán là tiền bán của đơn hoàn tất trừ hoàn/giảm trừ theo chính sách doanh nghiệp, không gồm VAT, quy về ngày bán gốc. Chỉ tiêu tháng 11/2026 là bản kế hoạch được duyệt cho cùng tập cửa hàng.

| Cửa hàng | Thực tế 10/2026 (`P`) | Thực tế 11/2025 (`Y`) | Thực tế 11/2026 (`A`) | Mục tiêu 11/2026 (`T`) |
| --- | ---: | ---: | ---: | ---: |
| A | 90 | 96 | 108 | 120 |
| B | 70 | 80 | 84 | 80 |
| **Tổng** | **160** | **176** | **192** | **200** |

Áp dụng công thức:

| Phạm vi | MoM | YoY | Hoàn thành mục tiêu | Chênh lệch mục tiêu (triệu VND) |
| --- | ---: | ---: | ---: | ---: |
| Cửa hàng A | `(108−90)/90 = 20%` | `(108−96)/96 = 12,5%` | `108/120 = 90%` | `108−120 = −12` |
| Cửa hàng B | `(84−70)/70 = 20%` | `(84−80)/80 = 5%` | `84/80 = 105%` | `84−80 = +4` |
| **Toàn hệ thống** | `(192−160)/160 = 20%` | `(192−176)/176 ≈ 9,09%` | `192/200 = 96%` | `192−200 = −8` |

**Diễn giải kinh doanh:** doanh thu của cả hệ thống tháng 11 tăng **20% so với tháng 10**, tăng khoảng **9,09% so với tháng 11 năm trước**, nhưng **mới đạt 96% kế hoạch tháng 11** và còn thiếu **8 triệu VND**. Cửa hàng A thiếu 12 triệu VND; cửa hàng B vượt 4 triệu VND. Việc B vượt kế hoạch không xóa bỏ nhu cầu tìm nguyên nhân A hụt chỉ tiêu.

### 4.1. Không lấy trung bình tỷ lệ hoàn thành của các cửa hàng

Lấy trung bình giản đơn `90%` và `105%` cho ra **97,5%**, nhưng đó **không phải** tỷ lệ hoàn thành của toàn hệ thống. Mục tiêu của A là 120 triệu, lớn hơn mục tiêu B là 80 triệu, nên các cửa hàng có trọng số khác nhau.

Phép tính đúng ở cấp tổng:

```text
Hoàn thành toàn hệ thống
  = Tổng doanh thu thực tế / Tổng mục tiêu
  = (108 + 84) / (120 + 80)
  = 192 / 200
  = 96%
```

Tương tự, YoY toàn hệ thống phải tính `(192−176)/176 ≈ 9,09%`, **không lấy trung bình** `12,5%` và `5%` để kết luận tăng trưởng của toàn bộ doanh thu. Với KPI tỷ lệ như biên lợi nhuận hoặc tỷ lệ chuyển đổi, cũng phải tổng hợp đúng tử số và mẫu số trước khi chia.

### 4.2. So sánh cùng tập cửa hàng để tránh hiểu nhầm tăng trưởng

Nếu tháng 11/2026 mở thêm cửa hàng C mà tháng 11/2025 chưa có C, doanh thu toàn hệ thống tăng có thể đến từ mở rộng mạng lưới, không chỉ từ hiệu quả của cửa hàng hiện hữu. Dashboard có thể cần **hai góc nhìn**:

- **Tổng doanh thu toàn mạng lưới:** gồm tất cả cửa hàng thuộc phạm vi của mỗi kỳ, thể hiện quy mô thực tế.
- **Tăng trưởng cửa hàng so sánh được (*like-for-like* / *same-store*):** chỉ gồm cửa hàng thỏa điều kiện hoạt động ở cả hai kỳ theo quy tắc đã duyệt (ví dụ hoạt động đủ 12 tháng, không đóng cửa kéo dài).

Không dùng cùng tên “YoY” cho hai cách tính mà không chỉ rõ tập so sánh. Với cửa hàng chuyển vùng, cần xác định báo cáo lịch sử theo **vùng tại thời điểm giao dịch** hay **vùng hiện tại**.

## 5. Chuẩn hóa dữ liệu nguồn và mô hình tính toán

Một mô hình tối thiểu để tính ba mốc so sánh gồm:

| Thành phần | Grain, khóa và ý nghĩa |
| --- | --- |
| `fact_sales_line` | Một dòng bán trong một đơn (`order_item_id`); có `order_date`, `store_id`, `net_sales_vnd`, `order_status`; số tiền hoàn đã phân về đúng dòng và kỳ theo quy tắc KPI |
| `dim_date` | Một ngày; ngày tháng, tuần ISO, quý, kỳ tài chính, ngày làm việc; xác định quan hệ thời gian chuẩn |
| `dim_store` | Một cửa hàng và thông tin vùng/kênh có kiểm soát lịch sử nếu cần |
| `fact_store_month_target` | **Một cửa hàng–một tháng–một phiên bản kế hoạch**; `store_id`, `month_start`, `target_vnd`, `plan_version`, `approved_at` |
| Lớp KPI chung | Định nghĩa doanh thu thuần, kỳ tham chiếu, tăng trưởng, mức hoàn thành, quy tắc mẫu số và quyền truy cập |

Giá trị mục tiêu **không được nối trực tiếp vào mọi dòng bán rồi cộng**. Ví dụ một cửa hàng có 800 dòng bán tháng 11 và mục tiêu 120 triệu VND, phép nối một–nhiều có thể biến thành `120 × 800 = 96.000` triệu VND nếu `SUM(target_vnd)` trên bảng sau nối. Cần tổng hợp doanh thu lên **cửa hàng–tháng**, rồi so với **một bản mục tiêu** cửa hàng–tháng, hoặc dùng hai fact được kết nối qua bảng chiều và công thức measure phù hợp.

Trước khi tổng hợp, cần thống nhất quy tắc hoàn tiền, trạng thái đơn, đơn vị tiền tệ, lịch và lịch sử tổ chức trên **mọi kỳ**. Không được thay đổi định nghĩa doanh thu giữa năm 2025 và 2026 mà vẫn gọi chênh lệch là tăng trưởng cùng một KPI; nếu thay đổi không tránh được, phải tính lại lịch sử hoặc ghi rõ tính không tương thích.

### 5.1. Luồng xử lý tính chỉ số

```mermaid
flowchart TD
    A["Yêu cầu quyết định và định nghĩa KPI"] --> B["Chốt lịch, múi giờ, phạm vi và kỳ so sánh"]
    B --> C["Làm sạch dữ liệu doanh thu theo ngày nghiệp vụ"]
    D["Mục tiêu theo cửa hàng-tháng, phiên bản được duyệt"] --> F["Ghép trên cùng khóa cửa hàng-tháng"]
    C --> E["Tổng hợp thực tế theo cửa hàng-tháng"]
    E --> F
    E --> G["Lấy kỳ liền trước và cùng kỳ năm trước"]
    F --> H["Tính % đạt mục tiêu và gap"]
    G --> I["Tính MoM/YoY với kiểm tra mẫu số"]
    H --> J["Kiểm thử, hiển thị dashboard, công bố thời điểm dữ liệu"]
    I --> J
```

### 5.2. Ví dụ SQL minh họa cho dữ liệu đã chuẩn hóa

Đoạn dưới sử dụng **GoogleSQL (BigQuery)** làm ví dụ cụ thể; hàm ngày có thể khác ở PostgreSQL, SQL Server hoặc nền tảng khác. Giả sử `order_date` có kiểu `DATE` tại múi giờ nghiệp vụ, `fact_sales_line` không trùng dòng bán và `net_sales_vnd` đã trừ phần hoàn hợp lệ; bảng `approved_store_month_targets` chỉ còn **một mục tiêu được duyệt** cho mỗi cửa hàng–tháng.

```sql
WITH monthly_actual AS (
  SELECT
    DATE_TRUNC(order_date, MONTH) AS month_start,
    store_id,
    SUM(net_sales_vnd) AS actual_vnd
  FROM fact_sales_line
  WHERE order_status = 'COMPLETED'
  GROUP BY month_start, store_id
),
monthly_compare AS (
  SELECT
    a.month_start,
    a.store_id,
    a.actual_vnd,
    p.actual_vnd AS prior_month_vnd,
    y.actual_vnd AS prior_year_vnd,
    t.target_vnd
  FROM monthly_actual AS a
  LEFT JOIN monthly_actual AS p
    ON p.store_id = a.store_id
   AND p.month_start = DATE_SUB(a.month_start, INTERVAL 1 MONTH)
  LEFT JOIN monthly_actual AS y
    ON y.store_id = a.store_id
   AND y.month_start = DATE_SUB(a.month_start, INTERVAL 1 YEAR)
  LEFT JOIN approved_store_month_targets AS t
    ON t.store_id = a.store_id
   AND t.month_start = a.month_start
)
SELECT
  month_start, store_id, actual_vnd,
  prior_month_vnd, prior_year_vnd, target_vnd,
  CASE WHEN prior_month_vnd > 0
    THEN SAFE_DIVIDE(actual_vnd - prior_month_vnd, prior_month_vnd)
  END AS mom_rate,
  CASE WHEN prior_year_vnd > 0
    THEN SAFE_DIVIDE(actual_vnd - prior_year_vnd, prior_year_vnd)
  END AS yoy_rate,
  CASE WHEN target_vnd > 0
    THEN SAFE_DIVIDE(actual_vnd, target_vnd)
  END AS attainment_rate,
  CASE WHEN target_vnd IS NOT NULL
    THEN actual_vnd - target_vnd
  END AS target_gap_vnd
FROM monthly_compare
WHERE month_start = DATE '2026-11-01'
ORDER BY store_id;
```

Các cột tỷ lệ trả về dạng số thập phân, ví dụ `0.20` tương ứng **20%** khi định dạng trong công cụ BI. `NULL` thể hiện không có tỷ lệ có thể diễn giải theo quy tắc mẫu số đang dùng; cần hiển thị nhãn rõ trên giao diện. Quan trọng: bộ lọc `2026-11-01` nằm **sau** khi tạo các kỳ tham chiếu, tránh làm mất dữ liệu tháng 10/2026 hoặc tháng 11/2025.

Để có cả cửa hàng **không phát sinh giao dịch**, cần tạo lưới cửa hàng–tháng từ bảng lịch và danh mục cửa hàng hợp lệ, sau đó nối dữ liệu thực tế. Chỉ chuyển doanh thu thiếu thành **0** khi đã xác nhận dữ liệu nguồn của tháng đó **đầy đủ**; trường hợp nguồn chưa nạp phải giữ trạng thái thiếu. Nếu so sánh MTD, SQL tháng đầy đủ ở trên chưa đủ: phải áp dụng các khoảng ngày tương ứng và thời điểm chốt cho từng năm.

### 5.3. Tính trong Excel, Power BI, Tableau hoặc Looker

Đối với bảng tính Excel, có thể sắp cột như sau: `B = P`, `C = Y`, `D = A`, `E = T`, dòng 2 là cửa hàng A, dòng 3 là cửa hàng B, dòng 4 là tổng. Các công thức bên dưới có thể nhập trực tiếp vào ô tương ứng:

| Ô | Ý nghĩa | Công thức Excel |
| --- | --- | --- |
| `F2` | MoM | `=IF(OR(B2="",B2<=0),"",D2/B2-1)` |
| `G2` | YoY | `=IF(OR(C2="",C2<=0),"",D2/C2-1)` |
| `H2` | Hoàn thành mục tiêu | `=IF(OR(E2="",E2<=0),"",D2/E2)` |
| `I2` | Chênh lệch mục tiêu | `=IF(E2="","",D2-E2)` |

Tùy thiết lập ngôn ngữ, Excel có thể yêu cầu dấu `;` thay cho `,`. Định dạng các cột F–H theo `%`, cột I theo tiền tệ. Ở dòng tổng, hãy cộng các giá trị B–E trước rồi **tính lại** F–I từ dòng tổng; không dùng `AVERAGE(F2:F3)` hoặc `AVERAGE(H2:H3)` làm tỷ lệ toàn hệ thống.

Trong **Power BI**, thiết lập bảng lịch liên tục và measure có `DIVIDE` để xử lý mẫu số; dùng ngữ cảnh ngày phù hợp cho kỳ trước/cùng kỳ. Trong **Tableau**, dùng phép tính theo ngày và ngữ cảnh phân vùng thích hợp; trong **Looker**, khai báo measure, time dimension và bộ lọc so sánh theo định nghĩa được kiểm soát. Với cả ba, kiểm tra rằng bộ lọc khu vực/cửa hàng được áp lên cả thực tế, kỳ tham chiếu và kế hoạch. Các phép tính theo bảng (table calculations) chỉ dựa trên các dòng đang hiển thị có thể cho ra kết quả khác khi người dùng ẩn tháng hoặc thay chiều phân tích, nên cần thử các tình huống này.

## 6. Những bẫy so sánh thường gặp

| Tình huống | Kết quả dễ sai | Cách chuẩn hóa |
| --- | --- | --- |
| Tháng đang chạy so với cả tháng trước | Tăng trưởng âm giả tạo | So sánh đến cùng ngày có dữ liệu hoặc kỳ đã chốt; hiển thị trạng thái MTD |
| Trộn mục tiêu theo tháng với thực tế theo dòng bán | Tổng mục tiêu bị nhân theo số dòng | Tổng hợp cùng grain cửa hàng–tháng và kiểm tra tính duy nhất của kế hoạch |
| Trung bình các tỷ lệ của nhiều cửa hàng | Tỷ lệ tổng không phản ánh quy mô | Chia tổng tử số cho tổng mẫu số |
| Kỳ trước bằng 0, không có dữ liệu hoặc âm | “Tăng vô hạn”, chia cho 0, đánh tráo missing thành zero | Quy định `N/A`, dùng chênh lệch tuyệt đối và kiểm tra tình trạng nguồn |
| Năm trước ít cửa hàng hơn | Tăng trưởng toàn chuỗi bị hiểu như tăng năng suất | Thêm so sánh cùng tập cửa hàng, công bố phạm vi |
| Hoàn tiền đến sau ngày bán | Doanh thu kỳ cũ thay đổi hoặc không đối soát | Chốt quy tắc gán hoàn, nạp lại kỳ ảnh hưởng và hiển thị mốc cập nhật |
| Kế hoạch bị sửa sau khi phát hành | Số % hoàn thành lịch sử thay đổi không giải thích được | Giữ `plan_version`, thời điểm phê duyệt và lịch sử kế hoạch |
| Chỉ tiêu “càng nhỏ càng tốt” | Tỷ lệ trên 100% bị khen thưởng nhầm | Phân loại chiều tốt/xấu của KPI và định nghĩa phép đánh giá riêng |
| Chênh lệch của tỷ lệ | Nhầm `%` với điểm phần trăm | Hiển thị cả chênh lệch đpt và tăng trưởng tương đối nếu cần |
| Chênh lịch/ngày làm việc | YoY lệch vì ngày nghỉ hoặc tuần 53 | Dùng lịch chuẩn, chú thích hiệu ứng lịch và quy tắc ghép kỳ |

### 6.1. Nhịp độ mục tiêu của kỳ chưa chốt

Khi mới hết 10 ngày trong tháng, `actual_MTD / target_month` cho biết **đã hoàn thành bao nhiêu % mục tiêu cả tháng đến hiện tại**, nhưng chưa cho biết doanh nghiệp đang “đạt tiến độ” hay chưa. Nếu mục tiêu phân bổ đều theo ngày, có thể tạo `target_MTD = target_month × số ngày đã qua / số ngày trong tháng`; nếu doanh thu có tính mùa vụ/ngày lễ, nên dùng **mục tiêu theo ngày hoặc trọng số lịch đã duyệt**. Không coi phép ngoại suy tuyến tính là dự báo chắc chắn.

Với báo cáo tuần hoặc ngày, hãy đánh dấu **ngày cuối thực sự có dữ liệu đã kiểm tra**. Nếu dữ liệu hoàn tiền hoặc chỉ tiêu mới được duyệt đến chậm, một chỉ số có thể đang ở trạng thái **tạm tính** dù các phép chia chạy thành công.

## 7. Checklist nghiệm thu chỉ số so sánh trước khi phát hành

| Kiểm tra | Tiêu chí có thể đối chiếu |
| --- | --- |
| Định nghĩa và phạm vi | `A`, `P`, `Y`, `T` cùng KPI, tiền tệ, trạng thái đơn, tập cửa hàng/kênh theo quy tắc |
| Thời gian | Ranh giới đầu/cuối, múi giờ, lịch tài chính/ISO, kỳ mở/chốt và cùng số ngày so sánh được ghi rõ |
| Lịch sử nguồn | Dữ liệu sửa/xóa/hoàn tiền được xử lý có thể truy lại; các kỳ cũ cập nhật theo chính sách |
| Phiên bản mục tiêu | Mỗi cửa hàng–tháng chỉ lấy bản mục tiêu được duyệt có hiệu lực; không nhân mục tiêu khi join |
| Tổng hợp | So sánh và % mục tiêu ở cấp tổng tính từ tổng tuyệt đối, không từ trung bình tỷ lệ |
| Trường hợp đặc biệt | Mốc 0, thiếu, âm; đơn vị sai; không đủ ngày; cửa hàng mới; thay đổi vùng đã được thử |
| Tính toán mẫu | Kết quả A/B/toàn hệ thống khớp ví dụ 20%, 9,09%, 96%, gap −8 triệu VND |
| Vận hành | Dữ liệu có `last_refresh`, `data_as_of`, chủ sở hữu và cảnh báo khi trễ lịch |
| Trình bày | Tên chỉ số phân biệt MoM/YoY/hoàn thành, đơn vị %, đpt, VND và tooltip chứa công thức |

Quy trình triển khai nên đi từ **phê duyệt định nghĩa KPI → thiết lập lịch và grain → đối soát dữ liệu kỳ gốc → xây các phép tính so sánh → kiểm thử trường hợp ranh giới → công bố dashboard và giám sát**. Việc bổ sung biểu đồ không thay thế bước xác nhận số liệu với người chịu trách nhiệm nghiệp vụ.

## 8. Bài thực hành tự kiểm tra

**Tình huống giả định:** Một công ty có hai cửa hàng X và Y, theo dõi **doanh thu thuần triệu VND** của tháng 12/2026, so với tháng 11/2026, cùng tháng 12/2025 và kế hoạch tháng 12/2026. Tất cả kỳ trong bài tập đã chốt, quy tắc doanh thu giống nhau, không có hoàn tiền đến muộn, không có thay đổi cửa hàng.

| Cửa hàng | 11/2026 (P) | 12/2025 (Y) | 12/2026 (A) | Mục tiêu 12/2026 (T) |
| --- | ---: | ---: | ---: | ---: |
| X | 50 | 60 | 66 | 75 |
| Y | 30 | 40 | 44 | 40 |

Hãy tự làm trước khi xem gợi ý:

1. Tính MoM, YoY, tỷ lệ hoàn thành mục tiêu và chênh lệch so với mục tiêu cho từng cửa hàng và toàn hệ thống; nêu đơn vị các kết quả.
2. Giải thích tại sao không được lấy trung bình giản đơn hai tỷ lệ hoàn thành để suy ra tỷ lệ của toàn công ty.
3. Nếu dữ liệu tháng 12/2026 mới chỉ có đến hết ngày 12/12, hãy nêu cách chọn các khoảng tham chiếu MoM và YoY phù hợp với kỳ MTD thay vì lấy tháng đầy đủ.
4. Nêu hai kiểm thử bắt buộc nếu bảng mục tiêu ở grain cửa hàng–tháng còn bảng bán hàng ở grain dòng hàng.

**Tự đối chiếu:**

- Cửa hàng X: MoM `(66−50)/50 = 32%`; YoY `(66−60)/60 = 10%`; hoàn thành `66/75 = 88%`; gap `66−75 = −9 triệu VND`.
- Cửa hàng Y: MoM `(44−30)/30 ≈ 46,67%`; YoY `(44−40)/40 = 10%`; hoàn thành `44/40 = 110%`; gap `44−40 = +4 triệu VND`.
- Toàn hệ thống: `P = 80`, `Y = 100`, `A = 110`, `T = 115` (triệu VND); MoM `(110−80)/80 = 37,5%`; YoY `(110−100)/100 = 10%`; hoàn thành `110/115 ≈ 95,65%`; gap `110−115 = −5 triệu VND`. Trung bình giản đơn `88%` và `110%` là **99%**, không phản ánh tỷ trọng mục tiêu 75/40.
- Với dữ liệu đến hết 12/12, so sánh MTD 01–12/12/2026 với 01–12/11/2026 hoặc 01–12/12/2025, nếu mỗi kỳ có đủ dữ liệu tương ứng. Khi có khác biệt lớn về ngày làm việc cần nêu thêm bối cảnh. Hai kiểm thử thiết yếu: khóa mục tiêu cửa hàng–tháng là duy nhất theo phiên bản duyệt và phép nối không nhân mục tiêu theo số dòng bán; tổng doanh thu và mục tiêu sau tổng hợp phải đối chiếu được với các nguồn.

**Ghi nhớ:** Một con số “tăng 20%”, “tăng 9%” hoặc “đạt 96%” chỉ có nghĩa khi biết **đang so với mốc nào, trên phạm vi và kỳ thời gian nào, theo công thức nào**. Chuẩn hóa các điều kiện đó giúp báo cáo Excel và dashboard BI đưa ra cùng cách hiểu, đồng thời giúp người ra quyết định phân biệt tăng trưởng với hoàn thành kế hoạch.
