# Tạo bảng tổng hợp và phân biệt truy vấn trực tiếp với bản trích xuất trong Sheets

## 1. Bảng tổng hợp chỉ đáng tin khi biết dữ liệu đến từ đâu

Trong công việc **Business Intelligence (BI)**, Google Sheets thường được dùng để tạo bảng tổng hợp theo tháng, kênh bán, cửa hàng hoặc nhóm sản phẩm. Dữ liệu có thể nằm trong một bảng tính khác, được nhập từ CSV, hoặc lưu trong kho dữ liệu như BigQuery. Người làm báo cáo cần chọn cách kết nối phù hợp để vừa phân tích nhanh, vừa biết rõ số liệu đang phản ánh **trạng thái hiện tại của nguồn hay một ảnh chụp dữ liệu ở thời điểm trước**.

Hai cách làm dễ bị nhầm lẫn là:

- **Truy vấn qua kết nối dữ liệu (query-backed / Connected Sheets):** Google Sheets kết nối tới nguồn được hỗ trợ, ví dụ BigQuery, để chạy truy vấn hoặc yêu cầu dữ liệu tổng hợp. Kết quả được trình bày trong bảng tổng hợp, biểu đồ hoặc vùng phân tích. Người dùng có thể làm mới để lấy dữ liệu theo trạng thái nguồn và quyền truy cập hiện hành.
- **Bản trích xuất (extract):** một tập dữ liệu được lấy ra và lưu thành các ô trong bảng tính. Người dùng có thể dùng công thức, bộ lọc, PivotTable và chia sẻ bản dữ liệu đó như nội dung của Sheets. Nó phản ánh **thời điểm trích xuất**, cho tới khi được làm mới hoặc tạo lại.

Một kết nối truy vấn **không đồng nghĩa dữ liệu phát trực tiếp từng giây**. Kết quả có thể được lưu trong cache và chỉ thay đổi khi làm mới hoặc chạy lại truy vấn. Ngược lại, một bản extract vẫn có thể được làm mới từ nguồn nếu được thiết kế như quy trình định kỳ; nhưng trước khi làm mới, nó là một **snapshot**.

Bài học thuộc chương **Kết nối và cộng tác Sheets** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Phân biệt kết nối truy vấn với bản extract và hiểu giới hạn về độ mới dữ liệu của từng cách.
2. Kết nối Google Sheets với nguồn dữ liệu được hỗ trợ, ví dụ BigQuery qua Connected Sheets.
3. Tạo PivotTable hoặc bảng tổng hợp theo tháng, kênh và cửa hàng.
4. Hiểu vai trò của `QUERY`, `IMPORTRANGE` và truy vấn SQL, tránh gọi nhầm chúng là truy vấn trực tiếp tới kho dữ liệu.
5. Ghi lại thời điểm dữ liệu, phiên truy vấn, bộ lọc, định nghĩa KPI và quyền truy cập.
6. Đối soát bảng tổng hợp với nguồn, phát hiện thiếu batch, bản ghi trùng và sai grain.
7. Chọn cách kết nối phù hợp với quy mô, tần suất cập nhật, chi phí và nhu cầu cộng tác.

## 2. Phân biệt ba khái niệm: kết nối, truy vấn và extract

| Khái niệm | Ý nghĩa | Dữ liệu được lưu ở đâu? | Khi nguồn thay đổi |
|---|---|---|---|
| **Kết nối dữ liệu** | Thiết lập đường truy cập tới một nguồn như BigQuery | Nguồn vẫn là nơi lưu dữ liệu chính; Sheets giữ cấu hình kết nối và kết quả hiển thị/cached | Cần truy vấn hoặc refresh theo cơ chế của connector |
| **Truy vấn trực tiếp qua kết nối** | Gửi yêu cầu đọc/tổng hợp tới nguồn kết nối | Phép tính có thể được thực hiện ở nguồn; kết quả được trả về Sheets | Có thể đọc trạng thái nguồn mới hơn khi chạy lại, tùy cache và thời điểm refresh |
| **Extract** | Lấy một tập dữ liệu cụ thể từ nguồn và ghi thành vùng ô trong Sheets | Một bản sao dữ liệu nằm trong bảng tính | Không tự thay đổi theo từng thay đổi nguồn; cần refresh/tạo lại |

Trong bài này, **truy vấn trực tiếp** được dùng theo nghĩa thực hành: *truy vấn có kết nối tới nguồn*, thường là BigQuery/Connected Sheets. Không nên hiểu nó là truy cập không có độ trễ hoặc không có cache.

### 2.1. Truy vấn trực tiếp không phải bản sao thời gian thực

Khi người dùng mở một bảng Pivot được kết nối tới BigQuery, thay đổi bộ lọc hoặc làm mới dữ liệu có thể khiến connector gửi truy vấn mới. Nhưng:

- Kết quả trước đó có thể đang được cache.
- Người dùng có thể chưa bấm Refresh sau khi nguồn vừa thay đổi.
- Dữ liệu nguồn có thể chưa được nạp xong hoặc chưa qua kiểm soát chất lượng.
- Truy vấn có thể bị giới hạn bởi quyền, quota, dung lượng hoặc chính sách của tổ chức.
- Một truy vấn mới có thể đọc một phiên dữ liệu khác với snapshot mà báo cáo khác đang dùng.

Vì vậy, hãy ghi rõ **`data_as_of`** (dữ liệu có hiệu lực đến thời điểm nào) và **`refreshed_at`** (lần làm mới gần nhất). Hai mốc này không nhất thiết giống nhau.

### 2.2. Extract là snapshot có thể quản lý

Một extract thường hữu ích khi cần:

- Gửi một bộ dữ liệu đã chốt để người khác phân tích offline.
- Tạo một PivotTable cục bộ mà không truy vấn nguồn liên tục.
- Giữ một snapshot phục vụ so sánh trước/sau.
- Giảm số lần chạy truy vấn cho một nhóm người chỉ cần cùng một phiên dữ liệu.
- Lưu kết quả của một truy vấn đã được lọc hoặc tổng hợp.

Nhưng extract cần ghi **thời điểm, bộ lọc, phiên nguồn và người tạo**. Nếu người dùng sửa tay một giá trị trong vùng extract, nó không còn là bản trích xuất nguyên trạng; nên bảo vệ vùng dữ liệu gốc hoặc lưu bản kiểm toán trước khi chỉnh sửa.

## 3. Không nhầm QUERY và IMPORTRANGE với Connected Sheets

Google Sheets có nhiều hàm và cơ chế liên kết, nhưng chúng không giống nhau:

| Cơ chế | Đọc dữ liệu từ đâu? | Có truy vấn trực tiếp BigQuery không? | Lưu dữ liệu trong bảng tính? |
|---|---|---|---|
| Connected Sheets | Nguồn được hỗ trợ như BigQuery | Có thể gửi truy vấn tới nguồn kết nối | Kết quả và các vùng trích xuất được trình bày trong Sheets; không nhất thiết tải toàn bộ bảng nguồn |
| `QUERY(range, ...)` | Một vùng dữ liệu đã có trong Sheets | **Không** | Dữ liệu đầu vào đã nằm trong bảng tính |
| `IMPORTRANGE(...)` | Một bảng tính Google Sheets khác | **Không** | Nhập các giá trị được tham chiếu vào bảng tính đích |
| CSV upload / paste | Tệp hoặc clipboard | Không | Có bản sao cục bộ |
| Apps Script / API | Nguồn được script gọi tới | Tùy script và dịch vụ được gọi | Phụ thuộc cách script ghi kết quả |

Ví dụ:

```excel
=QUERY(A1:K,
  "select E, sum(K) group by E label sum(K) 'Actual net VND'",
  1
)
```

`QUERY` ở đây xử lý **vùng A1:K đang có trong Sheets**. Nó không tự gửi câu lệnh SQL tới BigQuery chỉ vì chuỗi truy vấn có dạng gần giống SQL.

Tương tự:

```excel
=QUERY(IMPORTRANGE("spreadsheet_url","Sales!A:K"),
  "select Col5, sum(Col11) group by Col5",
  1
)
```

`IMPORTRANGE` lấy dữ liệu từ một spreadsheet khác; `QUERY` tiếp tục phân tích tập dữ liệu được nhập vào. Cơ chế này có thể cập nhật bất đồng bộ và có giới hạn/quyền riêng, nhưng **không phải Connected Sheets truy vấn trực tiếp BigQuery**.

## 4. Xác định câu hỏi BI và grain trước khi kết nối

Trước khi tạo PivotTable, phải biết một dòng trong nguồn đại diện cho điều gì. Nếu không, tổng tiền có thể bị nhân hoặc số đơn bị đếm sai dù truy vấn chạy thành công.

Ví dụ xuyên suốt: báo cáo **Actual thuần theo tháng và kênh bán** trong tháng 11/2026, dùng VND, ngày nghiệp vụ theo giờ Việt Nam.

Hợp đồng dữ liệu của bộ mẫu:

| Thuộc tính | Quy tắc |
|---|---|
| Grain | Một dòng là một sự kiện bán hoặc hoàn đã được ghi nhận |
| `event_id` | Duy nhất cho từng sự kiện trong nguồn chuẩn |
| `order_id` | Một đơn có thể có nhiều dòng bán và một sự kiện hoàn |
| `event_type` | `SALE` hoặc `REFUND` |
| `business_date` | Ngày nghiệp vụ theo múi giờ `Asia/Ho_Chi_Minh` |
| `channel_id` | `POS` hoặc `WEB` |
| `store_code` | Mã cửa hàng Text, giữ số 0 đầu |
| `gross_vnd` | Giá trị bán gộp, chỉ có ý nghĩa trên SALE |
| `discount_vnd` | Giảm giá của dòng SALE |
| `refund_vnd` | Giá trị hoàn đã duyệt, chỉ có ý nghĩa trên REFUND |
| `net_effect_vnd` | SALE: gross − discount; REFUND đã duyệt: giá trị âm |
| Trạng thái | Chỉ dùng dòng đã qua kiểm tra và hoàn đã duyệt |

Định nghĩa KPI:

```text
SALE:   net_effect_vnd = gross_vnd - discount_vnd
REFUND: net_effect_vnd = -refund_vnd

Actual thuần = SUM(net_effect_vnd)
               trên tập sự kiện hợp lệ của kỳ và phạm vi.
```

Trong ví dụ, hoàn được ghi nhận theo **ngày phê duyệt hoàn**. Nếu doanh nghiệp phân bổ hoàn về ngày bán gốc, phải thay hợp đồng KPI và truy vấn theo cùng quy tắc. Không thay đổi ngày ghi nhận chỉ để làm hai báo cáo khớp nhau.

**Không đếm số đơn bằng số dòng sự kiện.** Một đơn có thể có nhiều dòng SALE; REFUND là sự kiện điều chỉnh chứ không phải đơn bán mới. Muốn đếm đơn cần distinct theo khóa đơn và trạng thái đơn phù hợp.

## 5. Dữ liệu mẫu để tạo bảng tổng hợp

Bảng nguồn giả định `fact_sales_events`:

| event_id | business_date | channel_id | store_code | order_id | event_type | gross_vnd | discount_vnd | refund_vnd | net_effect_vnd |
|---|---|---|---|---|---|---:|---:|---:|---:|
| S-001 | 03/11/2026 | POS | `000123` | O-001 | SALE | 1.200.000 | 100.000 | 0 | **1.100.000** |
| S-002 | 04/11/2026 | POS | `000124` | O-002 | SALE | 800.000 | 50.000 | 0 | **750.000** |
| S-003 | 10/11/2026 | WEB | `000123` | O-003 | SALE | 900.000 | 90.000 | 0 | **810.000** |
| S-004 | 15/11/2026 | WEB | `000125` | O-004 | SALE | 600.000 | 0 | 0 | **600.000** |
| R-005 | 20/11/2026 | WEB | `000123` | O-003 | REFUND | 0 | 0 | 150.000 | **−150.000** |
| S-006 | 22/11/2026 | POS | `000123` | O-005 | SALE | 500.000 | 0 | 0 | **500.000** |
| S-007 | 25/11/2026 | WEB | `000124` | O-006 | SALE | 400.000 | 40.000 | 0 | **360.000** |
| S-008 | 28/11/2026 | POS | `000125` | O-007 | SALE | 700.000 | 70.000 | 0 | **630.000** |

Giả định bộ dữ liệu này đã qua kiểm tra kiểu, không trùng `event_id`, và mọi refund đều được duyệt. Nếu dữ liệu thật chưa có các điều kiện đó, cần tạo bảng ngoại lệ trước khi tổng hợp.

### 5.1. Kết quả mong đợi để kiểm chứng

| Kênh | SALE sau giảm | REFUND | Actual thuần |
|---|---:|---:|---:|
| POS | 2.980.000 | 0 | **2.980.000** |
| WEB | 1.770.000 | −150.000 | **1.620.000** |
| **Tổng** | **4.750.000** | **−150.000** | **4.600.000** |

Kiểm tra thành phần:

```text
Gross = 1.200.000 + 800.000 + 900.000 + 600.000
        + 500.000 + 400.000 + 700.000
      = 5.100.000 VND

Discount = 100.000 + 50.000 + 90.000 + 40.000 + 70.000
         = 350.000 VND

Refund approved = 150.000 VND
Actual thuần = 5.100.000 - 350.000 - 150.000
             = 4.600.000 VND.
```

Theo cửa hàng:

| Store code | Actual thuần |
|---|---:|
| `000123` | **2.260.000** |
| `000124` | **1.110.000** |
| `000125` | **1.230.000** |
| **Tổng** | **4.600.000** |

Nếu PivotTable hoặc truy vấn trả khác các tổng này, cần kiểm tra phạm vi ngày, refund, mã cửa hàng, kiểu tiền, bản ghi trùng và bộ lọc.

## 6. Kết nối Google Sheets với BigQuery bằng Connected Sheets

**Connected Sheets** cho phép người dùng phân tích dữ liệu BigQuery trong giao diện Google Sheets thông qua kết nối được hỗ trợ. Đây là lựa chọn phù hợp khi bảng dữ liệu nguồn lớn hơn phạm vi nên sao chép toàn bộ vào một spreadsheet, hoặc khi muốn giữ dữ liệu chính và tính toán nặng ở kho dữ liệu.

### 6.1. Điều kiện trước khi kết nối

- Người dùng có tài khoản Google được tổ chức cho phép truy cập.
- Có quyền xem dữ liệu trong project/dataset/table hoặc view BigQuery cần dùng.
- Tổ chức cho phép sử dụng Connected Sheets và dịch vụ liên quan.
- Đã biết nguồn chuẩn, bảng/view, định nghĩa cột và kỳ dữ liệu.
- Có người chịu trách nhiệm về chi phí truy vấn, quyền chia sẻ và lịch làm mới.

Quyền truy cập BigQuery và quyền chia sẻ Google Sheets là **hai lớp cần xem xét riêng**. Không mặc định mọi người được chia sẻ spreadsheet đều có quyền truy vấn nguồn, hoặc mọi người có quyền truy vấn nguồn đều được phép xem tất cả cột trong bảng tính. Kiểm tra danh tính thực thi truy vấn và chính sách của tổ chức.

### 6.2. Các bước kết nối

1. Mở Google Sheets và chọn một spreadsheet dành cho báo cáo.
2. Mở **Data → Data connectors → Connect to BigQuery** (tên hoặc vị trí mục có thể thay đổi theo giao diện và tài khoản).
3. Chọn Google Cloud project và dataset có nguồn dữ liệu được duyệt.
4. Chọn bảng/view hoặc dùng truy vấn tùy chỉnh nếu quy trình của tổ chức cho phép.
5. Xác nhận phạm vi, trường dữ liệu, điều kiện lọc và quyền truy cập.
6. Kết nối dữ liệu để sử dụng các công cụ phân tích được hỗ trợ trong Sheets.
7. Ghi lại tên nguồn, thời điểm kết nối, người sở hữu và cách làm mới.

Không chọn bảng production lớn rồi đưa tất cả cột vào Sheets chỉ vì có thể kết nối. Nên ưu tiên **view phục vụ báo cáo** với tên cột rõ, kiểu dữ liệu chuẩn, quy tắc bảo mật và grain đã xác nhận.

### 6.3. Chọn bảng hay view?

| Nguồn | Phù hợp khi | Lưu ý |
|---|---|---|
| Bảng fact gốc | Cần phân tích chi tiết và nguồn đã được chuẩn hóa | Cần hiểu grain, khóa và quyền ở cấp cột/dòng |
| View đã chuẩn hóa | Muốn tái sử dụng định nghĩa KPI và logic làm sạch | Kiểm tra owner, SQL của view, ngày hiệu lực và logic lọc |
| Truy vấn tùy chỉnh | Báo cáo có phạm vi rõ và chỉ cần tập trường cần thiết | Lưu phiên bản truy vấn; tránh viết lại logic khác nhau ở nhiều sheet |
| Bảng tổng hợp sẵn | Chỉ cần phân tích theo chiều đã định | Không thể drill tới chi tiết đã bị loại khỏi bảng tổng hợp |

**Khuyến nghị:** nếu nhiều báo cáo cần cùng định nghĩa Actual thuần, tạo một view chuẩn ở BigQuery để tính `net_effect_vnd`, xử lý trạng thái và khóa sự kiện. Sheets nên tập trung vào phân tích, lọc, trình bày và cộng tác.

## 7. Tạo truy vấn nguồn có kiểm soát

Nếu trường ngày nguồn là TIMESTAMP, có thể dùng SQL BigQuery để xác định ngày nghiệp vụ theo múi giờ Việt Nam. Ví dụ dưới đây giả định view `vw_sales_events_bi` đã loại bản gửi trùng theo quy tắc được duyệt và chỉ giữ các dòng hợp lệ:

```sql
SELECT
  event_id,
  order_id,
  DATE(event_timestamp, 'Asia/Ho_Chi_Minh') AS business_date,
  DATE_TRUNC(
    DATE(event_timestamp, 'Asia/Ho_Chi_Minh'),
    MONTH
  ) AS month_start,
  channel_id,
  store_code,
  event_type,
  gross_vnd,
  discount_vnd,
  refund_vnd,
  CASE
    WHEN event_type = 'SALE'
      THEN gross_vnd - discount_vnd
    WHEN event_type = 'REFUND'
      AND refund_status = 'APPROVED'
      THEN -refund_vnd
    ELSE NULL
  END AS net_effect_vnd
FROM project_id.dataset_id.vw_sales_events_bi
WHERE DATE(event_timestamp, 'Asia/Ho_Chi_Minh') >= DATE '2026-11-01'
  AND DATE(event_timestamp, 'Asia/Ho_Chi_Minh') < DATE '2026-12-01'
  AND quality_status = 'VALID'
  AND (
    event_type = 'SALE'
    OR (
      event_type = 'REFUND'
      AND refund_status = 'APPROVED'
    )
  )
```

Đây là ví dụ theo schema giả định. Nếu nguồn đã có `business_date` kiểu DATE, dùng trực tiếp cột đó thay vì chuyển từ TIMESTAMP. Nếu view chưa bảo đảm tính duy nhất của `event_id`, cần thêm kiểm tra/dedupe upstream; tên view hoặc điều kiện `quality_status='VALID'` **không tự chứng minh không trùng**.

Các điểm cần xác minh:

- Mốc ngày dùng khoảng từ `2026-11-01` đến trước `2026-12-01` để tránh lỗi biên cuối tháng.
- Ngày được xác định theo `Asia/Ho_Chi_Minh`, không phụ thuộc múi giờ hiển thị trên máy người xem.
- Refund chỉ được tính khi trạng thái `APPROVED`.
- Dòng không thuộc SALE/REFUND hợp lệ không được tự chuyển thành 0 mà không có trạng thái.
- Truy vấn không lấy Plan xuống từng dòng giao dịch.
- Các cột mã vẫn giữ kiểu Text trong nguồn, không ép thành số.

### 7.1. Vì sao nên lọc ở nguồn?

Khi nguồn có hàng triệu dòng, lọc kỳ và chỉ lấy trường cần thiết ngay tại BigQuery giúp:

- Giảm lượng dữ liệu phải đưa về Sheets.
- Tập trung quy tắc KPI để nhiều báo cáo dùng chung.
- Giảm khả năng mỗi người lọc khác nhau.
- Dễ kiểm soát quyền và chi phí hơn so với tải toàn bộ rồi xử lý cục bộ.

Nhưng truy vấn lọc quá sớm có thể **loại mất dữ liệu cần điều tra**. Nên duy trì một luồng ngoại lệ riêng cho dòng INVALID, UNMAPPED, PENDING hoặc refund chưa duyệt; không làm chúng biến mất khỏi kiểm soát tổng nguồn.

## 8. Tạo PivotTable từ dữ liệu kết nối

Sau khi kết nối nguồn được duyệt, tạo PivotTable từ dữ liệu Connected Sheets theo các lệnh trong giao diện. Tùy phiên bản/tài khoản, đường dẫn tạo Pivot có thể nằm trong menu Data connectors hoặc thao tác Insert/Pivot table trên đối tượng kết nối. Chọn **đối tượng kết nối** làm nguồn, không vô tình chọn một vùng trích xuất cũ.

### 8.1. Bố trí trường

| Khu vực Pivot | Trường | Mục đích |
|---|---|---|
| Rows | `channel_id` | So sánh POS và WEB |
| Columns | `event_type` | Tách SALE và REFUND |
| Values | `SUM(net_effect_vnd)` | Actual thuần có dấu |
| Filters | `month_start` hoặc `business_date` | Chọn tháng 11/2026 |
| Filters (nếu có) | `quality_status` | Chỉ xem tập hợp lệ đã được duyệt |
| Optional Rows | `store_code` | Mở rộng theo cửa hàng |

**Chọn SUM cho tiền.** Nếu cột tiền bị nhận dạng là Text, Pivot có thể dùng COUNT hoặc không tổng hợp như mong muốn. Kiểm kiểu tại nguồn trước khi sửa cách tổng hợp.

### 8.2. Kết quả Pivot mong đợi

| channel_id | SALE | REFUND | Grand Total |
|---|---:|---:|---:|
| POS | 2.980.000 | 0 | **2.980.000** |
| WEB | 1.770.000 | −150.000 | **1.620.000** |
| **Grand Total** | **4.750.000** | **−150.000** | **4.600.000** |

Nếu Pivot ẩn cột REFUND hoặc đặt filter `event_type=SALE`, tổng sẽ là **4.750.000 VND**. Đây là tổng bán sau giảm giá **trước hoàn**, không phải Actual thuần theo định nghĩa bài học. Hãy đặt tên chỉ số đủ rõ để người xem không nhầm.

### 8.3. Thêm bảng so sánh Plan

Giả sử Plan được duyệt cho cùng kỳ:

| month_start | channel_id | plan_version | plan_net_vnd |
|---|---|---|---:|
| 01/11/2026 | POS | APPROVED_V1 | 3.000.000 |
| 01/11/2026 | WEB | APPROVED_V1 | 1.700.000 |

Actual và Plan có grain khác nhau:

- Actual: một dòng mỗi sự kiện.
- Plan: một dòng mỗi tháng × kênh × phiên kế hoạch.

Không join Plan vào từng sự kiện rồi SUM cột Plan; một Plan có thể bị lặp theo số giao dịch. Hãy tổng hợp Actual theo tháng/kênh và Plan theo cùng tháng/kênh/phiên trước khi ghép:

| Kênh | Actual thuần | Plan | Actual − Plan |
|---|---:|---:|---:|
| POS | 2.980.000 | 3.000.000 | −20.000 |
| WEB | 1.620.000 | 1.700.000 | −80.000 |
| **Tổng** | **4.600.000** | **4.700.000** | **−100.000** |

Nếu Plan bằng 0 hoặc chưa có phiên được duyệt, tỷ lệ chênh không nên tự hiển thị 0%; dùng trạng thái `N/A`, `PLAN_MISSING` hoặc quy tắc đã thống nhất.

## 9. Phân biệt Connected Sheets query với extract bằng một tình huống

Giả sử nhóm BI đã tạo PivotTable WEB cho tháng 11/2026:

- Lần đầu, dữ liệu nguồn có ba SALE của WEB, tổng **1.770.000 VND**.
- Ngày 20/11, nguồn ghi nhận thêm một REFUND đã duyệt **150.000 VND**.
- Actual thuần đúng sau hoàn là **1.620.000 VND**.

Hai cách làm có thể cho kết quả khác nhau:

| Trạng thái | Kết quả | Giải thích |
|---|---:|---|
| Connected Sheets đã refresh sau khi refund vào nguồn | **1.620.000** | Truy vấn đọc trạng thái nguồn có sự kiện hoàn |
| Extract được tạo trước khi refund vào nguồn, chưa refresh | **1.770.000** | Snapshot cũ không có R-005 |
| Extract được tạo lại sau khi refund đã vào nguồn | **1.620.000** | Snapshot mới đã chứa sự kiện hoàn |

Sự khác biệt 150.000 VND **không nhất thiết là lỗi phép cộng**. Có thể chỉ là hai báo cáo đang dùng hai mốc dữ liệu khác nhau. Người phân tích phải kiểm `data_as_of`, `refreshed_at` và sự kiện bị thiếu trước khi gọi một bên sai.

### 9.1. Bảng kiểm mốc dữ liệu

| Trường | Query-backed | Extract |
|---|---|---|
| Nguồn | Bảng/view BigQuery được kết nối | Nguồn và truy vấn đã dùng để tạo snapshot |
| Thời điểm truy vấn/trích xuất | Lần query/refresh gần nhất | Thời điểm snapshot được tạo |
| Mốc dữ liệu nghiệp vụ | `data_as_of` từ nguồn | `data_as_of` được ghi trong snapshot |
| Bộ lọc | Ngữ cảnh hiện tại của kết nối/Pivot | Bộ lọc tại thời điểm trích xuất |
| Làm mới | Chạy lại/refresh theo connector | Tạo lại hoặc refresh extract |
| Rủi ro chính | Cache, quyền, query không chạy, dữ liệu nguồn chưa chốt | Dữ liệu cũ, bị sửa tay, thiếu batch sau snapshot |

Không kết luận query-backed mới hơn chỉ vì người dùng vừa mở file; cần xác nhận truy vấn thực sự được làm mới và dữ liệu nguồn đã đến đủ.

## 10. Tạo bản extract có thể kiểm toán

Extract phù hợp khi nhóm cần một bộ dữ liệu cụ thể để làm việc trong Sheets hoặc gửi cho người khác cùng phân tích.

### 10.1. Quy trình trích xuất

1. Bắt đầu từ kết nối hoặc truy vấn đã được phê duyệt.
2. Chọn đúng kỳ, kênh, cửa hàng và trạng thái cần phân tích.
3. Chỉ lấy các cột cần thiết; tránh xuất thông tin nhạy cảm không phục vụ mục tiêu.
4. Dùng chức năng **Extract data / Trích xuất dữ liệu** của Connected Sheets hoặc quy trình được tổ chức phê duyệt.
5. Chọn vị trí sheet đích và xác nhận dữ liệu được ghi thành các ô.
6. Đặt tên vùng/sheet theo nguồn và mốc, ví dụ `Extract_Sales_202611_20261201T0800`.
7. Ghi metadata ở đầu sheet hoặc trong vùng điều khiển riêng.
8. Đối soát số dòng, tổng tiền và một số `event_id` với nguồn kết nối.

Tên và vị trí lệnh có thể khác theo giao diện. Hãy kiểm tra mô tả của connector trước khi xác nhận vì extract có thể chịu giới hạn số dòng, số ô, kích thước hoặc quyền truy cập.

### 10.2. Metadata tối thiểu của extract

| Trường | Ví dụ |
|---|---|
| `extract_id` | `EXT_SALES_202611_001` |
| `source_system` | BigQuery |
| `source_object` | `project.dataset.vw_sales_events_bi` |
| `query_version` | `sales_net_v3` |
| `business_period` | 01–30/11/2026 |
| `data_as_of` | Mốc dữ liệu nghiệp vụ đã xác nhận |
| `extracted_at` | 01/12/2026 08:00, Asia/Ho_Chi_Minh |
| `filters` | `quality_status=VALID`, SALE và REFUND approved |
| `row_count` | Số dòng đã trích |
| `control_net_vnd` | 4.600.000 VND trong bộ mẫu |
| `owner` | Người tạo và chịu trách nhiệm |
| `status` | `RECONCILED`, `PENDING` hoặc `STALE` |

Không chỉ ghi ngày tạo file. **Thời điểm tạo snapshot và mốc dữ liệu nguồn** có thể khác nhau, đặc biệt khi nguồn đến muộn hoặc pipeline chưa chạy xong.

### 10.3. Bảo vệ vùng raw extract

- Đặt dữ liệu trích xuất ở sheet riêng.
- Hạn chế chỉnh sửa vùng raw; dùng sheet phân tích riêng cho công thức và Pivot.
- Nếu phải chuẩn hóa, tạo cột mới và ghi rõ phép biến đổi.
- Không ghi đè raw bằng kết quả đã làm sạch.
- Khi refresh, kiểm tra dữ liệu có bị thay thế, thêm vào hoặc giữ lại dòng cũ ngoài ý muốn.
- Lưu bản snapshot đã chốt nếu quy trình kiểm toán yêu cầu tái hiện báo cáo cũ.

## 11. Tạo bảng tổng hợp cục bộ từ extract

Sau khi extract dữ liệu về sheet `Extract`, có thể dùng PivotTable, `QUERY` hoặc `SUMIFS` để tổng hợp. Những phép tính này chạy trên **dữ liệu đã có trong spreadsheet**.

Giả sử vùng `Extract!A:K` có cấu trúc:

| Cột | Trường |
|---|---|
| A | `event_id` |
| B | `order_id` |
| C | `business_date` |
| D | `month_start` |
| E | `channel_id` |
| F | `store_code` |
| G | `event_type` |
| H | `gross_vnd` |
| I | `discount_vnd` |
| J | `refund_vnd` |
| K | `net_effect_vnd` |

### 11.1. Tổng hợp bằng QUERY

```excel
=QUERY(
  Extract!A1:K,
  "select E, sum(K)
   where D = date '2026-11-01'
   group by E
   label sum(K) 'Actual net VND'",
  1
)
```

Kết quả:

| channel_id | Actual net VND |
|---|---:|
| POS | 2.980.000 |
| WEB | 1.620.000 |

Đây là truy vấn trên vùng extract. Nếu nguồn BigQuery thay đổi nhưng extract chưa được refresh, công thức QUERY vẫn tính trên snapshot cũ.

### 11.2. Tổng hợp bằng SUMIFS

```excel
=SUMIFS(
  Extract!$K$2:$K,
  Extract!$E$2:$E,"WEB",
  Extract!$D$2:$D,DATE(2026,11,1)
)
```

Kết quả **1.620.000 VND** nếu extract chứa đủ các sự kiện đã duyệt. Nếu ngày ở cột D đang là Text, điều kiện Date có thể không khớp; kiểm kiểu dữ liệu trước khi sửa công thức.

### 11.3. Tổng hợp bằng PivotTable cục bộ

1. Chọn vùng dữ liệu extract có tiêu đề.
2. Chọn **Insert → Pivot table**.
3. Rows: `channel_id`.
4. Columns: `event_type`.
5. Values: SUM của `net_effect_vnd`.
6. Filters: `month_start`, `quality_status` hoặc các trường phạm vi cần thiết.
7. Đối chiếu Grand Total với control value của extract.

Pivot cục bộ có thể tiếp tục hoạt động khi người dùng offline với snapshot, nhưng **không tự biết nguồn đã có dữ liệu mới**.

## 12. Chọn query hay extract theo mục tiêu công việc

| Nhu cầu | Nên ưu tiên | Lý do |
|---|---|---|
| Theo dõi chỉ số lớn từ BigQuery, cần truy vấn theo bộ lọc | Connected Sheets / query-backed | Giữ dữ liệu chính ở kho, chỉ truy vấn phần cần |
| Phân tích ad hoc trên snapshot đã chốt | Extract | Người dùng thao tác cục bộ, dễ tái hiện |
| Gửi bộ dữ liệu cố định cho người duyệt | Extract có metadata | Người nhận biết chính xác phạm vi và thời điểm |
| Làm báo cáo cập nhật nhiều lần trong ngày | Query-backed với lịch/refresh được quản lý | Có thể lấy dữ liệu mới hơn khi refresh và nguồn đã sẵn sàng |
| Làm việc với bảng nhỏ do người dùng nhập | Bảng dữ liệu trong Sheets + QUERY/Pivot | Không cần kết nối kho dữ liệu |
| Chia sẻ một danh sách từ spreadsheet khác | IMPORTRANGE, nếu phù hợp quyền | Đây là liên kết import giữa các spreadsheet |
| Xử lý hàng trăm triệu dòng hoặc logic phức tạp | BigQuery SQL/ETL trước, Sheets làm lớp phân tích | Tránh tải dữ liệu chi tiết quá lớn vào spreadsheet |
| Lưu bằng chứng báo cáo lịch sử | Extract/snapshot có kiểm soát phiên bản | Có thể tái hiện kết quả tại thời điểm chốt |

Không có lựa chọn tốt nhất cho mọi trường hợp. Quyết định dựa trên **quy mô dữ liệu, độ mới cần thiết, chi phí truy vấn, quyền, cách cộng tác và yêu cầu kiểm toán**.

## 13. Freshness, cache và lịch làm mới

Một dashboard có thể ghi “Updated today” nhưng chưa chắc chứa dữ liệu đến cuối ngày. Cần tách các mốc:

| Mốc | Ý nghĩa |
|---|---|
| `event_time` | Khi sự kiện xảy ra theo nguồn |
| `business_date` | Ngày nghiệp vụ theo quy tắc/múi giờ |
| `ingested_at` | Khi dữ liệu vào kho |
| `data_as_of` | Mốc dữ liệu đã được nguồn xác nhận đầy đủ |
| `query_run_at` | Khi truy vấn chạy |
| `refreshed_at` | Khi Connected Sheets làm mới kết quả |
| `extracted_at` | Khi snapshot được tạo |

Ví dụ: sự kiện hoàn được duyệt ngày 28/11 nhưng file chỉ vào kho sáng 01/12. Hai báo cáo có cùng nhãn “Tháng 11” nhưng trích ở hai mốc khác nhau có thể chênh **150.000 VND**. Muốn xác định lỗi, phải so mốc dữ liệu, không chỉ so ngày tạo file.

### 13.1. Thiết kế trạng thái freshness

| Trạng thái | Điều kiện | Cách trình bày |
|---|---|---|
| `FRESH` | Đã refresh và nguồn xác nhận đủ đến mốc yêu cầu | Có thể dùng theo quy trình công bố |
| `STALE` | Snapshot/connector cũ hơn SLA | Hiển thị mốc dữ liệu và cảnh báo |
| `PENDING_SOURCE` | Một hoặc nhiều batch chưa đến | Chưa công bố như tổng đầy đủ |
| `REFRESH_FAILED` | Lần làm mới thất bại | Giữ kết quả cũ nhưng gắn cảnh báo |
| `RECONCILIATION_FAILED` | Tổng hoặc số dòng không khớp control | Tạm dừng phát hành |
| `RECONCILED` | Đủ nguồn và đối soát đạt | Được phép phát hành theo quyền |

Không gắn FRESH chỉ vì thao tác Refresh hoàn tất. Phải xác nhận **nguồn đã đến đủ**, không có lỗi ingest và số liệu đạt kiểm soát.

### 13.2. Lịch làm mới phải theo nhu cầu, không theo thói quen

- Báo cáo điều hành theo ngày có thể cần refresh sau khi batch đêm hoàn tất.
- Báo cáo chốt tháng cần đợi hoàn, điều chỉnh và các nguồn đến muộn theo chính sách.
- Một extract phục vụ phê duyệt có thể cần snapshot cố định thay vì tự thay đổi giữa lúc người duyệt đang xem.
- Không refresh liên tục nếu mỗi lần đều kích hoạt truy vấn tốn tài nguyên và không cải thiện quyết định.

## 14. Quyền truy cập và cộng tác trên bảng kết nối

Kết nối dữ liệu có thể liên quan tới **quyền ở nhiều lớp**:

1. Quyền xem/sử dụng Google Sheets.
2. Quyền truy cập project, dataset, table hoặc view trong BigQuery.
3. Quyền chạy truy vấn và chính sách tổ chức về dịch vụ/connector.
4. Quyền xem cột hoặc dòng được bảo vệ bằng policy, nếu nguồn có áp dụng.
5. Quyền tải, trích xuất, sao chép hoặc chia sẻ kết quả.

Trước khi chia sẻ:

- Kiểm tra người nhận có quyền phù hợp với dữ liệu nguồn.
- Kiểm tra truy vấn chạy dưới danh tính nào và ai có thể refresh.
- Hạn chế trường nhạy cảm như email, số điện thoại, địa chỉ hoặc định danh khách hàng.
- Không xem việc bảo vệ một sheet là thay thế cho kiểm soát quyền ở nguồn.
- Xác nhận extract không chứa dữ liệu vượt phạm vi mà người nhận được phép xem.
- Ghi người sở hữu nguồn, người sở hữu spreadsheet và người chịu trách nhiệm KPI.

**Extract có thể làm tăng phạm vi phát tán dữ liệu**, vì các ô có thể được sao chép sang file khác, tải xuống hoặc gửi đi. Truy vấn kết nối cũng có thể đưa dữ liệu nhạy cảm vào kết quả hiển thị. Chọn đúng cột và đúng quyền ngay từ truy vấn.

## 15. Chi phí, giới hạn và hiệu năng

Truy vấn qua BigQuery có thể sử dụng tài nguyên tính toán và chịu chính sách chi phí/quota của project. Extract có thể chịu giới hạn số dòng, số ô, kích thước spreadsheet hoặc thời gian làm mới. Những giới hạn cụ thể phụ thuộc sản phẩm, tài khoản và cấu hình hiện hành; kiểm tra trong giao diện/tài liệu của tổ chức trước khi thiết kế pipeline.

### 15.1. Giảm khối lượng truy vấn

- Lọc kỳ và phạm vi ngay trong SQL.
- Chỉ chọn các cột cần thiết, tránh `SELECT *` khi không cần.
- Dùng view đã chuẩn hóa thay vì lặp lại logic phức tạp trong từng spreadsheet.
- Tổng hợp ở BigQuery khi người dùng chỉ cần tháng × kênh × cửa hàng.
- Tránh làm mới nhiều lần cùng một truy vấn trong thời gian ngắn.
- Theo dõi query history/cost theo chính sách của project.

### 15.2. Giảm kích thước extract

- Chỉ trích các cột cần phân tích.
- Giới hạn kỳ và bộ lọc.
- Tách snapshot theo tháng hoặc batch nếu cần kiểm toán.
- Tổng hợp trước khi trích nếu không cần chi tiết giao dịch.
- Không giữ nhiều bản copy giống nhau trong một spreadsheet lớn.

Nếu cần drill tới giao dịch, hãy duy trì đường truy cập chi tiết riêng và quyền tương ứng; không nhất thiết phải trích toàn bộ lịch sử vào cùng một sheet tổng hợp.

## 16. Đối soát bảng tổng hợp với nguồn

Một bảng tổng hợp cần ít nhất ba loại kiểm soát:

1. **Kiểm soát phạm vi:** kỳ, kênh, cửa hàng, trạng thái, múi giờ, phiên Plan.
2. **Kiểm soát số dòng/khóa:** số sự kiện, tính duy nhất của `event_id`, batch đã nhận, bản retry.
3. **Kiểm soát tiền:** gross, discount, refund, net effect và tổng theo từng chiều.

### 16.1. Các công thức kiểm tra trên extract

Giả sử cột E là kênh, G là loại sự kiện, K là `net_effect_vnd`:

```excel
=COUNTIF(Extract!E2:E,"WEB")
// Số dòng sự kiện WEB trong extract.

=COUNTIFS(Extract!E2:E,"WEB",Extract!G2:G,"REFUND")
// Số sự kiện refund WEB.

=SUMIFS(Extract!K2:K,Extract!E2:E,"WEB")
// Actual thuần WEB nếu extract đầy đủ và đã lọc hợp lệ.

=SUM(Extract!K2:K)
// Tổng net effect của snapshot.
```

Đây là kiểm tra nội bộ trên extract. Muốn chứng minh extract đủ, so `row_count`, `event_id` và control totals với nguồn/manifest độc lập.

### 16.2. Kiểm tra tập sự kiện bị thiếu hoặc dư

Khi có danh sách `event_id` từ nguồn và extract:

- Kiểm trùng `event_id` trong từng tập.
- Tìm ID có ở nguồn nhưng không có ở extract.
- Tìm ID có ở extract nhưng không còn thuộc phạm vi nguồn/phiên hiện hành.
- Xác minh trạng thái, ngày và giá trị của từng ID chênh.
- Phân loại `LATE_ARRIVAL`, `FILTERED_BY_DESIGN`, `DUPLICATE`, `INVALID` hoặc `UNEXPECTED`.

Không chỉ so Grand Total. Hai dòng bị thiếu và dư có thể bù trừ, làm tổng vẫn bằng nhau nhưng danh sách giao dịch sai.

### 16.3. Kiểm tra bảng tổng hợp có cộng đúng

Từ bộ mẫu:

```text
POS = 2.980.000
WEB = 1.620.000
POS + WEB = 4.600.000

Theo store:
000123 + 000124 + 000125
= 2.260.000 + 1.110.000 + 1.230.000
= 4.600.000 VND.
```

Tổng theo kênh và tổng theo cửa hàng cùng lấy từ một tập sự kiện hợp lệ phải khớp. Nếu một chiều thiếu cửa hàng hoặc có dòng UNMAPPED, phải giải thích phần chênh thay vì tự ép tổng.

## 17. Các lỗi thường gặp khi kết nối và tạo bảng tổng hợp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Không thấy project/dataset | Thiếu quyền hoặc chọn sai tài khoản/project | Kiểm tra danh tính, IAM và project được cấp |
| Kết nối được nhưng không refresh | Quyền query, connector, quota hoặc nguồn lỗi | Xem thông báo lỗi, quyền và trạng thái BigQuery |
| Số liệu cũ dù vừa refresh | Cache, nguồn chưa nạp, batch đến muộn | So `data_as_of`, `ingested_at`, query time |
| Pivot chỉ có SALE | Bộ lọc `event_type` đang loại REFUND | Kiểm filter và hợp đồng KPI |
| Tiền hiển thị Count thay vì Sum | Cột tiền là Text hoặc kiểu nguồn không đúng | Kiểm schema/kiểu và định nghĩa Values |
| Grand Total tăng sau khi join Plan | Plan bị nhân theo dòng giao dịch | So grain và số dòng trước/sau JOIN |
| Extract thiếu dòng cuối | Giới hạn phạm vi hoặc giới hạn connector | Kiểm row count, filter, giới hạn extract |
| `QUERY` không tìm thấy ngày | Cột ngày là Text hoặc điều kiện ngày sai | Kiểm kiểu Date và cú pháp ngày |
| `IMPORTRANGE` yêu cầu cấp quyền | Spreadsheet đích chưa được cho phép truy cập | Kiểm chủ sở hữu và quyền chia sẻ |
| Người nhận không refresh được | Quyền spreadsheet và quyền nguồn khác nhau | Kiểm danh tính thực thi và quyền BigQuery |
| Extract và query khác tổng | Khác thời điểm, bộ lọc hoặc bản ghi trùng | So metadata, ID, trạng thái và `as_of` |
| Công thức QUERY chậm | Dữ liệu cục bộ quá lớn hoặc truy vấn nhiều cột | Tổng hợp ở nguồn hoặc giới hạn vùng |

### 17.1. Khi nào không nên cố sửa bằng công thức?

Nếu dữ liệu hàng triệu dòng, có quy tắc dedupe phức tạp, nhiều nguồn và lịch sử hiệu lực, không nên đẩy tất cả logic vào `QUERY`, `FILTER` hay `ARRAYFORMULA` trên một spreadsheet. Đưa xử lý vào **BigQuery SQL/ETL** với kiểm thử và log; Sheets là lớp phân tích/cộng tác phù hợp cho tập dữ liệu cần thiết.

## 18. Quy trình vận hành: từ kết nối đến báo cáo được duyệt

```mermaid
flowchart TD
    A["Xác định KPI, grain và quyền"] --> B["Chọn nguồn/view đã chuẩn hóa"]
    B --> C["Kết nối qua Connected Sheets"]
    C --> D["Chạy truy vấn theo kỳ và phạm vi"]
    D --> E["Tạo PivotTable / bảng tổng hợp"]
    E --> F["Kiểm số dòng, khóa, gross, discount, refund, net"]
    F --> G{"Đối soát đạt và nguồn đủ?"}
    G -->|Không| H["Điều tra batch, filter, cache, schema"]
    H --> D
    G -->|Có| I["Công bố query-backed hoặc tạo extract"]
    I --> J["Ghi data_as_of, refreshed_at hoặc extracted_at"]
    J --> K["Phân quyền và chia sẻ báo cáo"]
    K --> L["Theo dõi refresh và xử lý ngoại lệ"]
```

### 18.1. Trước khi kết nối

- Chốt KPI và grain.
- Chọn bảng/view nguồn có owner.
- Xác nhận timezone, tiền tệ và trạng thái.
- Kiểm tra quyền, chính sách dữ liệu và người nhận.
- Xác định nhu cầu query hay snapshot.

### 18.2. Sau khi kết nối

- Lưu phiên bản truy vấn và nguồn.
- Tạo Pivot theo các chiều cần thiết.
- Kiểm số dòng, tổng thành phần và Grand Total.
- Đối chiếu với manifest/control độc lập.
- Xác nhận refresh thành công và dữ liệu đủ.

### 18.3. Trước khi chia sẻ

- Đặt tên KPI rõ ràng.
- Hiển thị kỳ, `data_as_of`, `refreshed_at` hoặc `extracted_at`.
- Ghi trạng thái `FRESH`, `STALE`, `PENDING_SOURCE` hoặc `RECONCILED`.
- Kiểm quyền xem và quyền refresh.
- Nếu là extract, bảo vệ vùng raw và giữ bản snapshot theo quy trình.

## 19. Bài thực hành độc lập: chọn truy vấn hay extract cho báo cáo kênh bán

**Tình huống giả định riêng:** nhóm BI cần báo cáo tháng 12/2026 từ nguồn BigQuery qua Google Sheets. Mỗi dòng là một sự kiện bán hoặc hoàn; `event_id` xác định sự kiện, `order_id` có thể lặp trên nhiều dòng. Mã cửa hàng là Text. Ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`. Refund chỉ tính khi đã duyệt. Dữ liệu dưới đây đã được cung cấp để học tập; chưa có xác nhận control totals toàn doanh nghiệp.

### 19.1. Dữ liệu nguồn

| event_id | business_date | channel_id | store_code | event_type | gross_vnd | discount_vnd | refund_vnd | net_effect_vnd | source_status |
|---|---|---|---|---|---:|---:|---:|---:|---|
| E-001 | 02/12/2026 | POS | `000301` | SALE | 700.000 | 70.000 | 0 | **630.000** | VALID |
| E-002 | 04/12/2026 | POS | `000302` | SALE | 400.000 | 0 | 0 | **400.000** | VALID |
| E-003 | 06/12/2026 | WEB | `000301` | SALE | 900.000 | 90.000 | 0 | **810.000** | VALID |
| E-004 | 10/12/2026 | WEB | `000302` | SALE | 500.000 | 50.000 | 0 | **450.000** | VALID |
| E-005 | 15/12/2026 | WEB | `000301` | REFUND | 0 | 0 | 100.000 | **−100.000** | APPROVED |
| E-006 | 20/12/2026 | POS | `000301` | SALE | 300.000 | 0 | 0 | **300.000** | VALID |
| E-007 | 23/12/2026 | WEB | `000302` | SALE | 200.000 | 20.000 | 0 | **180.000** | VALID |
| E-008 | 26/12/2026 | WEB | `000399` | SALE | 150.000 | 0 | 0 | **150.000** | UNMAPPED_STORE |

Nguồn kiểm toán xác nhận E-008 chưa có mã cửa hàng trong master; giữ ở bảng ngoại lệ, không đưa vào Actual đã chấp nhận. Các event_id khác là duy nhất. Refund E-005 đã được duyệt và phải nằm trong KPI tháng 12 theo ngày duyệt hoàn.

### 19.2. Yêu cầu thực hành

1. Viết truy vấn nguồn (SQL hoặc mô tả logic truy vấn) lấy dữ liệu tháng 12, giữ SALE hợp lệ và REFUND đã duyệt, loại E-008 khỏi tập Actual được chấp nhận nhưng vẫn ghi nhận nó trong bảng ngoại lệ.
2. Tạo PivotTable theo `channel_id`, cột `event_type`, giá trị SUM `net_effect_vnd`.
3. Tính Actual POS, WEB và Grand Total. Giải thích vì sao E-008 không nằm trong KPI đã chấp nhận.
4. Giả sử extract được tạo ngày 15/12 lúc 08:00, trước khi E-005 được nạp vào nguồn; tính tổng WEB của snapshot đó và so với kết quả sau khi refresh.
5. Nêu các metadata cần ghi để người đọc biết extract đã cũ.
6. Giải thích vì sao `QUERY(Extract!A:J, ...)` không tự truy vấn BigQuery.
7. Đề xuất khi nào dùng Connected Sheets query-backed, khi nào tạo extract cho người duyệt.
8. Liệt kê ít nhất sáu kiểm tra trước khi chia sẻ spreadsheet.

### 19.3. Gợi ý tự đối chiếu

Tập Actual được chấp nhận gồm E-001 đến E-007, trong đó E-005 là refund âm. E-008 được giữ riêng trong bảng ngoại lệ.

```text
POS = 630.000 + 400.000 + 300.000
    = 1.330.000 VND

WEB sau hoàn = 810.000 + 450.000 - 100.000 + 180.000
             = 1.340.000 VND

Grand Actual accepted = 1.330.000 + 1.340.000
                      = 2.670.000 VND

E-008 unmapped = 150.000 VND, chưa đưa vào KPI.
```

Pivot chi tiết theo kênh và loại sự kiện:

| Kênh | SALE | REFUND | Actual thuần |
|---|---:|---:|---:|
| POS | 1.330.000 | 0 | **1.330.000** |
| WEB | 1.440.000 | −100.000 | **1.340.000** |
| **Tổng** | **2.770.000** | **−100.000** | **2.670.000** |

Nếu extract tạo trước khi E-005 được nạp, snapshot WEB là **1.440.000 VND** (chỉ gồm SALE). Sau khi query/refresh đọc đủ nguồn, WEB còn **1.340.000 VND**. Chênh **100.000 VND** do refund đến sau thời điểm snapshot, không phải phép cộng của QUERY sai.

Tổng nguồn raw nếu cộng cả E-008 là **2.820.000 VND**. Tổng Actual được chấp nhận là **2.670.000 VND**, phần unmapped **150.000 VND**:

```text
2.670.000 + 150.000 = 2.820.000 VND.
```

Đối soát này chỉ phân loại dữ liệu mẫu. Trước khi công bố thực tế vẫn cần xác nhận batch đủ, master cửa hàng đúng kỳ, event_id không trùng, refund được duyệt, quyền xem và mốc dữ liệu.

## 20. Sai lầm thường gặp khi dùng query và extract

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Gọi mọi QUERY là truy vấn trực tiếp BigQuery | Hiểu sai nơi phép tính đang chạy | Phân biệt QUERY trên range với Connected Sheets |
| Gọi extract là dữ liệu hiện tại | Báo cáo có thể thiếu giao dịch đến muộn | Gắn `extracted_at` và `data_as_of` |
| Nghĩ Connected Sheets luôn realtime | Tin vào cache hoặc kết quả chưa refresh | Xác nhận lần query/refresh và mốc nguồn |
| Chỉ so Grand Total | Dòng thiếu và dư có thể bù trừ | Đối chiếu event_id, row count và từng nhóm |
| Bỏ refund khỏi Pivot | Actual thuần bị cao hơn | Giữ event_type và dấu refund đúng hợp đồng |
| Join Plan xuống từng event | Plan bị nhân theo số dòng | Tổng hợp Plan và Actual cùng grain trước khi ghép |
| Trích toàn bộ bảng nguồn | Tăng kích thước, chi phí và rủi ro lộ dữ liệu | Lọc kỳ, chọn cột, aggregate tại nguồn |
| Chia sẻ extract mà không có metadata | Người nhận không biết thời điểm và bộ lọc | Ghi source, query version, as_of, extracted_at |
| Cho rằng quyền Sheet tự cấp quyền BigQuery | Refresh thất bại hoặc lộ dữ liệu | Kiểm tra quyền nguồn và danh tính thực thi |
| Sửa tay vùng extract | Mất tính nguyên trạng của snapshot | Giữ raw riêng, phân tích trên sheet khác |
| Refresh liên tục không có lịch | Tăng query cost và gây nhiễu | Refresh theo SLA và nhu cầu quyết định |
| Chỉ lọc dữ liệu hợp lệ rồi xóa ngoại lệ | Mất khả năng đối soát tổng nguồn | Lưu bảng ngoại lệ và tổng tiền bị ảnh hưởng |

## 21. Checklist trước khi phát hành bảng tổng hợp từ Sheets

- [ ] Đã xác định KPI, grain, khóa sự kiện, kỳ, timezone, tiền tệ và trạng thái được tính.
- [ ] Nguồn BigQuery/view hoặc spreadsheet đã có owner và quyền truy cập phù hợp.
- [ ] Đã phân biệt Connected Sheets query-backed với extract snapshot.
- [ ] Không nhầm hàm QUERY trên range hoặc IMPORTRANGE với truy vấn trực tiếp BigQuery.
- [ ] Truy vấn chỉ lấy trường cần thiết, lọc đúng kỳ và có phiên bản/định nghĩa.
- [ ] Đã kiểm tra event_id duy nhất, bản gửi trùng, mã master và trạng thái ngoại lệ.
- [ ] Refund và điều chỉnh được tính đúng dấu, đúng thời điểm ghi nhận.
- [ ] Pivot dùng SUM cho tiền, đúng bộ lọc và không bỏ sót loại sự kiện cần tính.
- [ ] Plan được tổng hợp ở grain tháng/kênh/phiên, không bị nhân theo giao dịch.
- [ ] Đã đối soát theo kênh, cửa hàng, số dòng, event_id và tổng thành phần.
- [ ] Có data_as_of, query_run_at, refreshed_at hoặc extracted_at phù hợp.
- [ ] Extract có extract_id, nguồn, truy vấn/phiên bản, filter, row count và owner.
- [ ] Trạng thái freshness/đối soát được hiển thị rõ; không gọi snapshot cũ là dữ liệu hiện tại.
- [ ] Đã kiểm chi phí/quota truy vấn, giới hạn extract và hiệu năng spreadsheet.
- [ ] Đã kiểm quyền BigQuery, quyền Sheets, quyền refresh, quyền export và trường nhạy cảm.
- [ ] Raw extract được bảo vệ; chỉnh sửa/phép chuẩn hóa nằm ở vùng riêng có ghi chú.
- [ ] Nếu nguồn chưa đủ hoặc còn ngoại lệ, báo cáo được gắn PENDING_SOURCE/RECONCILIATION_FAILED và chưa phát hành như tổng đầy đủ.
- [ ] Người sở hữu KPI và người duyệt đã xác nhận kết quả, thời điểm và phạm vi báo cáo.

**Kết luận:** Google Sheets có thể phân tích dữ liệu lớn qua kết nối như Connected Sheets hoặc làm việc trên một bản extract cục bộ. Khác biệt quan trọng là **nơi dữ liệu được truy vấn, thời điểm kết quả phản ánh và cách làm mới**. Hãy tạo bảng tổng hợp theo đúng grain, giữ refund và các trạng thái cần thiết, ghi metadata của lần truy vấn/trích xuất và đối soát cả số dòng lẫn giá trị. Khi người đọc biết rõ báo cáo đang dùng dữ liệu kết nối hay snapshot, họ có thể đánh giá độ mới, phạm vi và mức độ tin cậy trước khi ra quyết định.
