# Tổ chức kho dự án gồm dữ liệu mẫu, truy vấn, notebook và báo cáo

Một hồ sơ năng lực Data Analyst có giá trị khi người khác có thể hiểu câu hỏi kinh doanh, tìm được dữ liệu và truy vấn đã dùng, chạy lại phần phân tích, rồi đối chiếu kết quả với báo cáo. Một thư mục chứa nhiều notebook rời rạc hoặc một file báo cáo không có nguồn dữ liệu sẽ khó được review và khó tái sử dụng.

Kho dự án (project repository) là nơi tổ chức dữ liệu được phép chia sẻ, SQL, notebook, mã nguồn, tài liệu và đầu ra phân tích theo một cấu trúc thống nhất. Mỗi dự án cần có phạm vi, nguồn dữ liệu, định nghĩa metric, môi trường chạy, quy trình tái lập và kết luận rõ ràng. Khi có nhiều dự án, một cấu trúc portfolio chung giúp người xem tìm nhanh, so sánh chất lượng và nhận ra năng lực phân tích qua nhiều bài toán.

Bài này hướng dẫn thiết kế một kho portfolio gồm nhiều dự án, chuẩn hóa cấu trúc từng dự án, quản lý dữ liệu mẫu và truy vấn, tổ chức notebook và báo cáo, bảo vệ dữ liệu, kiểm tra khả năng tái lập và bàn giao cho người khác.

Bài **“Tổ chức kho dự án gồm dữ liệu mẫu, truy vấn, notebook và báo cáo”** thuộc chương **Hồ sơ năng lực Data Analyst**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Người học dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> Các tên dự án, bảng dữ liệu, đường dẫn và số liệu trong ví dụ là minh họa. Chỉ đưa vào portfolio dữ liệu giả lập, dữ liệu công khai có giấy phép phù hợp hoặc dữ liệu đã được chủ sở hữu cho phép chia sẻ. Không đưa dữ liệu khách hàng, bí mật kinh doanh, credential hoặc bản trích xuất nội bộ chưa được phê duyệt lên repository công khai.

## 1. Mục tiêu của kho dự án

Sau khi hoàn thành, người học có thể:

1. Thiết kế cấu trúc portfolio cho nhiều dự án phân tích.
2. Chuẩn hóa cấu trúc thư mục của một dự án để người khác dễ tìm và chạy lại.
3. Phân biệt dữ liệu nguồn, dữ liệu trung gian và dữ liệu phân tích đã xử lý.
4. Lưu truy vấn SQL theo mục đích, tham số, grain và định nghĩa metric.
5. Tổ chức notebook theo trình tự có thể đọc và tái lập.
6. Đưa logic dùng lại vào mã nguồn thay vì sao chép giữa notebook.
7. Tạo README, data dictionary và manifest mô tả dữ liệu.
8. Quản lý dependency, phiên bản và cấu hình môi trường.
9. Dùng Git để theo dõi thay đổi mà không commit dữ liệu hoặc bí mật không được phép.
10. Kiểm tra chất lượng đầu vào, kết quả trung gian và đầu ra báo cáo.
11. Tạo báo cáo có thể truy vết về query, code, snapshot và thời điểm chạy.
12. Bàn giao dự án với hướng dẫn chạy, giới hạn và kết luận rõ ràng.

## 2. Bắt đầu từ người sẽ đọc và chạy dự án

Cấu trúc thư mục nên phục vụ ba nhóm người đọc:

| Người đọc | Họ cần tìm gì? |
| --- | --- |
| Hiring manager hoặc reviewer | Bài toán, phát hiện, tác động và vai trò của người phân tích |
| Data Analyst khác | Dữ liệu, metric definition, SQL, notebook và cách tái lập |
| Engineer hoặc data platform owner | Schema, dependency, đường dẫn, cấu hình và kiểm tra |

Một repository tốt giúp người đọc trả lời nhanh:

- Dự án giải quyết câu hỏi nào?
- Dữ liệu đến từ đâu và được phép sử dụng ở phạm vi nào?
- Một dòng dữ liệu đại diện cho điều gì?
- Metric được tính theo định nghĩa nào?
- Truy vấn nào tạo ra bảng phân tích?
- Notebook nào tạo ra biểu đồ và kết quả?
- Báo cáo nào là bản cuối, được sinh từ lần chạy nào?
- Cần cài gì và chạy lệnh nào để tái lập?
- Những giới hạn nào khiến kết luận không thể áp dụng rộng hơn?

Không nên bắt đầu bằng việc tạo thật nhiều thư mục. Hãy xác định sản phẩm bàn giao và hành trình của dữ liệu trước, sau đó mới tạo cấu trúc phù hợp.

## 3. Cấu trúc portfolio nhiều dự án

Có thể tổ chức nhiều dự án trong một repository nếu chúng có cùng chủ sở hữu, chính sách chia sẻ và công cụ tương tự. Nếu dự án có dữ liệu, quyền truy cập hoặc dependency rất khác nhau, tách repository giúp giới hạn phạm vi và quyền tốt hơn.

Cấu trúc tham khảo:

~~~text
data-analyst-portfolio/
├── README.md
├── CONTRIBUTING.md
├── LICENSE
├── .gitignore
├── projects/
│   ├── 01-sales-performance/
│   │   ├── README.md
│   │   ├── DATA_DICTIONARY.md
│   │   ├── data/
│   │   ├── sql/
│   │   ├── notebooks/
│   │   ├── src/
│   │   ├── reports/
│   │   ├── figures/
│   │   ├── tests/
│   │   └── environment/
│   ├── 02-customer-retention/
│   │   └── ...
│   └── 03-ab-test-analysis/
│       └── ...
└── templates/
    ├── project-README-template.md
    ├── data-dictionary-template.md
    └── project-manifest-template.yml
~~~

Portfolio README là trang mục lục. Mỗi project README là trang giới thiệu độc lập. Thư mục templates chứa mẫu dùng chung, không chứa kết quả của một dự án cụ thể.

### 3.1. Đặt tên thư mục và file

Dùng tên ngắn, mô tả được nội dung và nhất quán:

- Thư mục dự án: số thứ tự tùy chọn cộng với slug chữ thường, ví dụ 01-sales-performance.
- SQL: số thứ tự và mục đích, ví dụ 01-source-audit.sql, 02-monthly-revenue.sql.
- Notebook: số thứ tự và mục đích, ví dụ 01-data-quality.ipynb, 02-exploratory-analysis.ipynb.
- Báo cáo: tên nội dung và kỳ, ví dụ sales-performance-2026-q4.md.
- Hình: mô tả metric và kỳ, ví dụ monthly-revenue-2026.png.

Tránh tên như final, final-new, final-v2 hoặc notebook1. Nếu có nhiều phiên bản báo cáo, dùng Git history hoặc release/tag; không để người đọc phải đoán file nào mới nhất.

### 3.2. Một repository hay nhiều repository?

| Tình huống | Cách tổ chức |
| --- | --- |
| Nhiều bài tập nhỏ, cùng công cụ, dữ liệu công khai | Một portfolio repository với thư mục projects |
| Dự án độc lập, có README và môi trường riêng | Mỗi dự án một repository, thêm portfolio index |
| Có dữ liệu bị giới hạn quyền truy cập | Repository riêng tư theo quyền tối thiểu; không sao chép dữ liệu vào portfolio công khai |
| Dự án dùng stack hoặc dependency xung đột | Tách môi trường hoặc repository |
| Dự án cần bàn giao cho team khác | Repository riêng với owner, issue và quy trình release |

Không có một cấu trúc duy nhất đúng cho mọi trường hợp. Ưu tiên cách giúp kiểm soát quyền truy cập, tái lập và review dễ dàng.

## 4. Cấu trúc chuẩn bên trong một dự án

Một project có thể dùng cấu trúc sau:

~~~text
01-sales-performance/
├── README.md
├── DATA_DICTIONARY.md
├── manifest.yml
├── .gitignore
├── data/
│   ├── raw/
│   │   └── README.md
│   ├── interim/
│   │   └── README.md
│   ├── processed/
│   │   └── README.md
│   └── sample/
│       └── orders_sample.csv
├── sql/
│   ├── 01-source-audit.sql
│   ├── 02-order-level-model.sql
│   └── 03-monthly-kpis.sql
├── notebooks/
│   ├── 01-data-quality.ipynb
│   ├── 02-exploratory-analysis.ipynb
│   └── 03-business-findings.ipynb
├── src/
│   └── sales_analysis/
│       ├── __init__.py
│       ├── config.py
│       ├── extract.py
│       ├── metrics.py
│       └── validation.py
├── reports/
│   ├── sales-performance.md
│   └── appendix-methodology.md
├── figures/
│   └── monthly-revenue.png
├── tests/
│   ├── test_metrics.py
│   └── test_validation.py
└── environment/
    ├── requirements.in
    └── requirements.txt
~~~

Cấu trúc này là điểm khởi đầu, không phải yêu cầu phải có đủ mọi thư mục. Nếu dự án không dùng Python, không cần tạo src Python. Nếu không lưu dữ liệu đầu ra, có thể bỏ processed. Nếu không có dữ liệu được phép chia sẻ, thư mục sample có thể chỉ chứa một file README giải thích cách lấy dữ liệu giả lập.

### 4.1. Vai trò từng thư mục

| Thành phần | Chứa gì? | Không nên chứa gì? |
| --- | --- | --- |
| data/raw | Bản sao đầu vào bất biến được phép lưu | Dữ liệu cá nhân hoặc dữ liệu nguồn chưa được phép commit |
| data/interim | Kết quả biến đổi trung gian | File không rõ nguồn và không có quy tắc tạo |
| data/processed | Bảng phân tích đã chuẩn hóa | Kết quả không thể tái lập |
| data/sample | Dữ liệu mẫu nhỏ, giả lập hoặc công khai hợp lệ | Bản trích xuất production |
| sql | Truy vấn nguồn, kiểm tra, mô hình và KPI | Credential hoặc query chứa thông tin bí mật |
| notebooks | Khám phá, phân tích và diễn giải | Logic dùng lại bị sao chép nhiều lần |
| src | Hàm, pipeline và logic dùng lại | Kết quả phân tích viết cứng vào code |
| reports | Memo, báo cáo, phương pháp và kết luận | Notebook dump không được biên tập |
| figures | Biểu đồ được báo cáo tham chiếu | Hình không có metric, kỳ hoặc nguồn |
| tests | Kiểm tra quy tắc, metric và bất biến | Test chỉ lặp lại đúng dòng code mà không xác minh hành vi |
| environment | Dependency và cách tạo môi trường | Secret, token hoặc file cấu hình cá nhân |

## 5. Quản lý dữ liệu: raw, interim, processed và sample

Dữ liệu là phần nhạy cảm nhất của một portfolio. Cấu trúc thư mục không tự cấp quyền chia sẻ. Trước khi lưu hoặc commit, phải xác định nguồn, giấy phép, chủ sở hữu, mục đích sử dụng và mức độ nhạy cảm.

### 5.1. Raw — dữ liệu đầu vào

Raw là dữ liệu gần với nguồn nhất, được giữ nguyên để có thể truy vết. Không chỉnh sửa trực tiếp raw trong quá trình khám phá. Nếu cần làm sạch, tạo dữ liệu mới ở interim hoặc processed và lưu logic tạo ra nó.

Với dự án portfolio công khai, có thể không commit raw. Thay vào đó:

- Ghi nguồn và cách tải trong README.
- Ghi phiên bản hoặc ngày snapshot.
- Ghi checksum nếu cần xác nhận file không thay đổi.
- Cung cấp script tải dữ liệu công khai nếu điều khoản cho phép.
- Dùng dữ liệu tổng hợp nếu dữ liệu thật không được phép chia sẻ.

### 5.2. Interim — dữ liệu trung gian

Interim chứa kết quả của các bước làm sạch hoặc biến đổi chưa phải đầu ra phân tích cuối. Ví dụ: bảng order-level được tạo từ dòng order item, bảng đã chuẩn hóa timezone hoặc bảng loại giao dịch test.

Mỗi bảng interim cần có quy tắc tạo và grain. Không lưu nhiều file tạm có tên không rõ ý nghĩa. Có thể tái tạo interim từ raw và code; nếu file lớn, thường không cần commit.

### 5.3. Processed — dữ liệu phân tích

Processed chứa bảng đã sẵn sàng cho phân tích hoặc báo cáo. Ví dụ: monthly_kpis, customer_rfm_snapshot hoặc experiment_user_outcomes. Mỗi bảng phải có:

- Grain và khóa.
- Định nghĩa cột/metric.
- Cửa sổ thời gian và as-of date.
- Logic tạo (SQL/Python/R).
- Kiểm tra chất lượng và reconciliation.
- Quy tắc xử lý missing, duplicate và outlier.

### 5.4. Sample — dữ liệu mẫu chia sẻ được

Dữ liệu sample giúp reviewer chạy thử mà không cần quyền truy cập nguồn thật. Có thể dùng:

- Dữ liệu tổng hợp tạo bằng seed cố định.
- Dataset công khai có giấy phép tương thích.
- Mẫu đã được ẩn danh và phê duyệt theo quy trình.
- Fixture nhỏ chỉ chứa các trường cần cho ví dụ.

Ẩn tên hoặc thay customer_id bằng mã khác chưa chắc đã ẩn danh. Ngày giao dịch, địa điểm, giá trị hiếm hoặc tổ hợp thuộc tính có thể tái nhận diện cá nhân. Khi không chắc, dùng dữ liệu tổng hợp thay vì tự nhận dữ liệu đã ẩn danh.

## 6. Manifest và data dictionary

README giới thiệu dự án, còn manifest và data dictionary mô tả nguồn dữ liệu một cách có cấu trúc.

### 6.1. Manifest dự án

Manifest ghi nhận nguồn, phiên bản và quy tắc dữ liệu:

~~~yaml
project_id: sales-performance
project_version: 1.0.0
language: vi
analysis_as_of: 2026-12-15
data:
  - name: orders_sample
    path: data/sample/orders_sample.csv
    source_type: synthetic
    grain: one row per order
    license: original-synthetic
    contains_personal_data: false
    currency: VND
    time_zone: Asia/Ho_Chi_Minh
    schema_version: 1
    checksum: sha256-to-be-generated
metrics:
  - name: net_revenue
    definition: completed order value after approved discounts and refunds
    grain: month
    owner: analyst
reproducibility:
  random_seed: 42
  python: "3.12"
  dependency_file: environment/requirements.txt
~~~

Các trường là ví dụ. Không để placeholder checksum hoặc ngày giả định như thể đã xác minh trong dự án thật. Nếu nguồn có giấy phép, ghi tên và đường dẫn giấy phép chính xác. Nếu dữ liệu nội bộ, manifest không được tiết lộ tên hệ thống hoặc metadata nhạy cảm ngoài phạm vi chia sẻ.

### 6.2. Data dictionary

Data dictionary mô tả từng trường:

| Tên cột | Kiểu | Grain/ý nghĩa | Quy tắc |
| --- | --- | --- | --- |
| order_id | string | Khóa đơn hàng | Không null; duy nhất ở order-level |
| customer_id | string | Mã khách hàng | Pseudonymous nếu được phép chia sẻ |
| order_date | date/timestamp | Thời điểm đặt đơn | Ghi timezone |
| order_status | string | Trạng thái canonical | Chỉ trạng thái hợp lệ được tính |
| net_revenue | decimal | Doanh thu thuần | Currency và quy tắc refund rõ |
| quantity | integer/decimal | Số lượng bán | Đơn vị đo được định nghĩa |

Không dùng tên cột để thay cho định nghĩa. Ví dụ cột revenue có thể là GMV, gross sales hoặc net revenue; dictionary phải nói rõ.

## 7. README là trang vào của dự án

Một README tốt nên đủ để người đọc quyết định có nên xem sâu hơn và biết cách chạy phần phân tích.

Mẫu nội dung:

~~~markdown
# Sales Performance Analysis

## Business question
Doanh thu thay đổi theo tháng và nhóm sản phẩm như thế nào?

## Recommendation
Nêu khuyến nghị ngắn gọn, có điều kiện và bằng chứng.

## Key findings
- Finding 1: metric, baseline, current, effect size.
- Finding 2: phân khúc hoặc nhóm đóng góp.
- Finding 3: giới hạn quan trọng.

## Data
- Source:
- License/permission:
- Snapshot/as-of:
- Grain:
- Sample file:
- Limitations:

## Methods
- SQL aggregation:
- Python analysis:
- Metric definitions:
- Quality checks:

## Reproduce
1. Create the environment.
2. Verify the sample data.
3. Run SQL or prepare the local database.
4. Execute notebooks in order.
5. Read the report.

## Repository map
Giải thích các thư mục chính.

## Limitations
Nêu điều chưa thể kết luận và phạm vi áp dụng.

## Ownership
- Analyst:
- Reviewer:
- Last updated:
~~~

README không cần chép lại toàn bộ báo cáo. Hãy để các phát hiện chính ở đầu, còn phương pháp và chi tiết kỹ thuật có liên kết đến file tương ứng.

### 7.1. Viết kết quả có thể kiểm tra

Một finding nên có metric, population, thời gian, baseline, mẫu số và mức bất định khi phù hợp. Tránh viết “doanh thu tăng tốt” mà không nói tăng bao nhiêu, so với kỳ nào và từ nguồn nào.

Nếu kết quả chỉ là mô tả, không dùng từ “gây ra” hoặc “tác động” như kết luận nhân quả. Nếu dữ liệu giả lập, ghi rõ đây là kết quả minh họa, không phải phát hiện từ doanh nghiệp thật.

## 8. Tổ chức truy vấn SQL

SQL nên được lưu thành file riêng để reviewer đọc, chạy lại và so sánh thay đổi. Một file query cần có:

- Mục tiêu và câu hỏi mà query trả lời.
- Nguồn bảng và grain đầu vào.
- Tham số ngày, timezone và filter trạng thái.
- Grain đầu ra và khóa.
- Metric definition.
- Kiểm tra đối soát hoặc kỳ vọng kết quả.
- Dialect SQL được sử dụng.

Ví dụ cấu trúc file:

~~~sql
-- Purpose: monthly net revenue by product category
-- Dialect: PostgreSQL
-- Output grain: one row per month and category
-- Parameters: :start_date, :end_date
-- Metric: net revenue from completed orders after approved adjustments

WITH eligible_orders AS (
    SELECT
        order_id,
        customer_id,
        order_date,
        product_category,
        net_revenue
    FROM canonical_orders
    WHERE order_date >= :start_date
      AND order_date < :end_date
      AND order_status = 'completed'
),
monthly_category AS (
    SELECT
        DATE_TRUNC('month', order_date)::date AS month_start,
        product_category,
        COUNT(DISTINCT order_id) AS order_count,
        SUM(net_revenue) AS net_revenue
    FROM eligible_orders
    GROUP BY 1, 2
)
SELECT
    month_start,
    product_category,
    order_count,
    net_revenue
FROM monthly_category
ORDER BY month_start, product_category;
~~~

Tên bảng canonical_orders chỉ là ví dụ. Khi dữ liệu nguồn ở grain order item, cần tổng hợp đúng cấp đơn trước khi tính số đơn hoặc join sang bảng có nhiều dòng. Nếu join nhiều bảng fact, kiểm tra fanout để tránh nhân bản doanh thu.

### 8.1. Tách query theo mục đích

Có thể dùng quy ước:

- 01-source-audit.sql: kiểm tra schema, null, duplicate và khoảng ngày.
- 02-canonical-model.sql: chuẩn hóa dữ liệu và tạo grain phân tích.
- 03-metrics.sql: tính KPI.
- 04-reconciliation.sql: đối chiếu tổng với nguồn.
- 05-segment-breakdown.sql: phân tích theo nhóm.

Không cần tạo file rỗng cho mọi bước. Chỉ tạo query thực sự được dùng và mô tả output của nó.

## 9. Tổ chức notebook theo hành trình phân tích

Notebook phù hợp cho khám phá, trực quan hóa và kể lại quá trình phân tích. Nhưng notebook dễ trở nên khó tái lập nếu cell phụ thuộc vào trạng thái chạy trước đó, dữ liệu ngoài không rõ nguồn hoặc có nhiều logic bị sao chép.

Một trình tự tham khảo:

| Notebook | Nội dung | Đầu ra |
| --- | --- | --- |
| 01-data-quality.ipynb | Schema, missing, duplicate, range, reconciliation | Data quality summary |
| 02-exploratory-analysis.ipynb | Phân phối, trend, segment, outlier | EDA figures |
| 03-model-or-experiment.ipynb | Mô hình, kiểm định hoặc phân tích thử nghiệm | Model/test result |
| 04-business-findings.ipynb | Diễn giải, giới hạn, khuyến nghị | Bảng kết quả cho report |

Tên notebook nên thể hiện mục tiêu. Không đặt tên theo thứ tự mở file tùy hứng như Untitled1 hoặc analysis-final.

### 9.1. Mỗi notebook nên có cấu trúc

1. Tiêu đề, tác giả/owner và ngày snapshot.
2. Câu hỏi kinh doanh và mục tiêu.
3. Nguồn dữ liệu, grain và metric.
4. Thiết lập môi trường và seed.
5. Kiểm tra dữ liệu.
6. Phân tích theo trình tự có thể đọc.
7. Biểu đồ có tiêu đề, đơn vị và khoảng thời gian.
8. Phát hiện và giới hạn.
9. Liên kết đến report hoặc bảng đầu ra.

### 9.2. Giữ notebook sạch và chạy từ đầu đến cuối

- Restart kernel và Run All trước khi commit.
- Xóa output chứa dữ liệu nhạy cảm.
- Không dựa vào biến được tạo thủ công trong một session cũ.
- Dùng đường dẫn tương đối từ project root.
- Đặt logic dùng lại trong src.
- Giữ cell ngắn, mỗi cell làm một việc.
- Ghi rõ cell tạo file nào và file đó được lưu ở đâu.
- Không để notebook chứa token, connection string hoặc thông tin đăng nhập.

Notebook có thể lưu output để người đọc xem nhanh nếu dữ liệu được phép chia sẻ và output không nhạy cảm. Nếu output lớn hoặc chứa thông tin riêng tư, xóa trước khi commit và hướng dẫn cách tái tạo.

## 10. Đưa logic dùng lại vào mã nguồn

Khi một phép biến đổi hoặc metric được dùng ở nhiều notebook, đưa nó vào module trong src. Điều này giảm copy/paste và giúp kiểm tra bằng unit test.

Ví dụ một hàm tính tỷ lệ:

~~~python
import pandas as pd

def conversion_rate(
    converted_users: int,
    eligible_users: int,
) -> float:
    if eligible_users <= 0:
        raise ValueError("eligible_users must be positive")
    if converted_users < 0 or converted_users > eligible_users:
        raise ValueError("converted_users must be between 0 and eligible_users")
    return converted_users / eligible_users


def monthly_net_revenue(
    orders: pd.DataFrame,
) -> pd.DataFrame:
    required = {
        "order_id",
        "order_date",
        "order_status",
        "net_revenue",
    }
    missing = required - set(orders.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    completed = orders.loc[
        orders["order_status"].eq("completed")
    ].copy()

    completed["order_month"] = (
        pd.to_datetime(completed["order_date"])
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    return (
        completed.groupby("order_month", as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            net_revenue=("net_revenue", "sum"),
        )
        .sort_values("order_month")
    )
~~~

Hàm chỉ là ví dụ. Trước khi dùng với dữ liệu thật, xác nhận order_id có thể xuất hiện nhiều dòng hay không; nếu đầu vào là order lines, cần tổng hợp order-level và bảo đảm net_revenue không bị cộng lặp sau join.

### 10.1. Kiểm tra logic bằng test

~~~python
import pandas as pd
import pytest

from sales_analysis.metrics import conversion_rate, monthly_net_revenue


def test_conversion_rate():
    assert conversion_rate(25, 100) == 0.25


def test_conversion_rate_rejects_invalid_denominator():
    with pytest.raises(ValueError):
        conversion_rate(1, 0)


def test_monthly_revenue_groups_completed_orders():
    orders = pd.DataFrame(
        {
            "order_id": ["A", "B", "C"],
            "order_date": [
                "2026-01-03",
                "2026-01-18",
                "2026-02-02",
            ],
            "order_status": ["completed", "cancelled", "completed"],
            "net_revenue": [100, 50, 80],
        }
    )

    result = monthly_net_revenue(orders)

    assert result["order_count"].tolist() == [1, 1]
    assert result["net_revenue"].tolist() == [100, 80]
~~~

Test giúp bảo vệ quy tắc metric khi code thay đổi. Với metric quan trọng, thêm test cho duplicate, missing, timezone, refund, số âm và trường hợp biên phù hợp. Không cần viết test hình thức cho mọi dòng; ưu tiên bất biến nghiệp vụ và lỗi có thể làm thay đổi kết luận.

## 11. Quản lý môi trường và dependency

Một notebook chạy được trên máy tác giả chưa chắc chạy được trên máy reviewer. Hãy ghi phiên bản Python/R, thư viện và cách tạo môi trường.

Ví dụ dùng requirements.in và requirements.txt đã khóa phiên bản:

~~~text
pandas==2.2.3
numpy==2.1.3
matplotlib==3.9.2
scikit-learn==1.5.2
jupyterlab==4.2.5
pytest==8.3.3
~~~

Đây là phiên bản minh họa, không phải khuyến nghị dùng mãi. Khi bắt đầu dự án, chọn phiên bản tương thích với môi trường và lưu lockfile đã được tạo/kiểm tra. Nếu dùng R, lưu renv.lock cùng hướng dẫn khôi phục package.

Các bước mẫu:

~~~bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r environment/requirements.txt
python -m pip check
~~~

Không commit thư mục .venv. Nếu cần đảm bảo tái lập chặt hơn, dùng lockfile có hash và lưu phiên bản runtime. Dependency cần được cập nhật định kỳ; không giữ package lỗi thời chỉ để notebook cũ tiếp tục chạy mà không đánh giá rủi ro.

## 12. Cấu hình, secret và kết nối dữ liệu

Không hard-code password, API token, private key hoặc connection string có credential trong notebook, SQL, README hay Git history.

Có thể dùng biến môi trường và file mẫu:

~~~text
# .env.example
DB_HOST=localhost
DB_PORT=5432
DB_NAME=analytics_sample
DB_USER=read_only_user
DB_PASSWORD=replace_me
DATA_DIR=data/sample
~~~

File thật chứa credential phải nằm ngoài Git và được cấp quyền phù hợp. .env.example chỉ ghi tên biến và giá trị giả. Nếu secret từng bị commit, xóa dòng khỏi file hiện tại là chưa đủ vì secret vẫn nằm trong Git history; cần thu hồi/rotate credential và xử lý lịch sử theo quy trình bảo mật.

Trong portfolio công khai, ưu tiên dữ liệu sample cục bộ và không yêu cầu người xem cung cấp credential để chạy phần minh họa. Nếu cần kết nối hệ thống nội bộ, mô tả interface và cách cấp quyền trong tài liệu nội bộ riêng, không đưa hướng dẫn truy cập nhạy cảm vào repo công khai.

## 13. Git và quy tắc không commit dữ liệu không phù hợp

Git phù hợp để quản lý code, SQL, tài liệu và file nhỏ được phép chia sẻ. Git không phải kho lưu trữ dữ liệu production hay nơi lưu secret.

Ví dụ .gitignore:

~~~gitignore
# Python
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.ipynb_checkpoints/

# Secrets and local config
.env
.env.*
!.env.example
*.pem
*.key

# Local data and temporary outputs
data/raw/*
data/interim/*
data/processed/*
!data/raw/README.md
!data/interim/README.md
!data/processed/README.md
logs/
tmp/

# OS/editor
.DS_Store
Thumbs.db
.vscode/
.idea/
~~~

Nếu muốn commit một file sample cụ thể, thêm nó một cách có chủ đích và kiểm tra quyền chia sẻ. Đừng bỏ qua .gitignore chỉ vì dữ liệu có vẻ không nhận diện được cá nhân.

### 13.1. Kiểm tra trước khi commit

~~~bash
git status --short
git diff --check
git diff --stat
git ls-files
~~~

Ngoài các lệnh này, dùng secret scanner và kiểm tra file có dữ liệu cá nhân hoặc dữ liệu nội bộ. Trước khi push, xem cả file mới chưa được track; git diff thông thường không hiển thị đầy đủ nội dung file untracked.

### 13.2. File dữ liệu lớn

Không commit file dữ liệu lớn vào lịch sử Git thông thường nếu có thể tái tạo hoặc tải lại. Có thể dùng storage phù hợp hoặc Git LFS nếu chính sách dự án cho phép. Git LFS vẫn không thay thế quyền sử dụng dữ liệu và không làm dữ liệu nhạy cảm trở nên an toàn.

Với file cần tải lại, ghi nguồn, phiên bản, license, checksum và lệnh lấy dữ liệu. Nếu nguồn yêu cầu đăng nhập, không nhúng token; cung cấp hướng dẫn truy cập nội bộ an toàn hoặc sample tổng hợp.

## 14. Tạo báo cáo và hình ảnh đầu ra

Báo cáo là sản phẩm dành cho người ra quyết định. Notebook cho biết quá trình phân tích; report phải trình bày câu hỏi, kết luận, bằng chứng, giới hạn và khuyến nghị.

Cấu trúc report gợi ý:

1. Executive summary.
2. Business question and decision.
3. Data scope and metric definitions.
4. Method and validation.
5. Key findings.
6. Recommendation and next steps.
7. Limitations and risks.
8. Appendix: SQL, code version, additional tables and charts.

### 14.1. Quy tắc đặt tên hình

Tên hình cần cho biết metric và thời gian, ví dụ:

- monthly-net-revenue-2026.png
- retention-by-cohort-2026-q3.png
- experiment-conversion-ci-2026-12.png

Mỗi hình nên có tiêu đề, trục, đơn vị, kỳ, denominator nếu có và nguồn. Không dùng hình chỉ để trang trí. Nếu hình chỉ là bản nháp khám phá, không đặt trong report cuối.

### 14.2. Báo cáo phải liên kết với lần chạy

Lưu metadata của lần tạo báo cáo:

- Git commit hoặc project version.
- Snapshot/as-of timestamp.
- Phiên bản metric và query.
- Thời điểm chạy.
- Môi trường và dependency lock.
- Trạng thái kiểm tra dữ liệu.
- Người review.

Không sửa số trong báo cáo bằng tay mà không cập nhật nguồn hoặc ghi rõ điều chỉnh. Nếu báo cáo cần biên tập thủ công, tách rõ kết quả được sinh tự động và phần diễn giải của analyst.

## 15. Tái lập từ đầu đến cuối

Một reviewer cần có thể tạo môi trường, tải hoặc chuẩn bị sample, chạy query, chạy notebook và tạo báo cáo theo hướng dẫn.

Quy trình điển hình:

1. Clone repository.
2. Đọc README và kiểm tra license/điều kiện dữ liệu.
3. Tạo môi trường theo lockfile.
4. Chuẩn bị dữ liệu sample hoặc tải nguồn công khai theo hướng dẫn.
5. Kiểm tra schema, row count, null, duplicate và checksum.
6. Chạy SQL theo thứ tự.
7. Chạy script hoặc notebook từ đầu đến cuối.
8. Chạy test.
9. So sánh output với kết quả kỳ vọng hoặc snapshot đã ghi.
10. Đọc report và xác nhận giới hạn.

Không yêu cầu reviewer truy cập dữ liệu nội bộ để chạy một portfolio công khai. Nếu dự án không thể tái lập hoàn toàn vì dữ liệu bị giới hạn, hãy cung cấp fixture tổng hợp, mô tả chính xác phần nào có thể chạy và phần nào chỉ có thể review tài liệu.

### 15.1. Seed và tính tất định

Với quy trình có ngẫu nhiên như lấy mẫu hoặc clustering, đặt seed và ghi lại tham số. Seed giúp tái lập một số bước trong cùng môi trường nhưng không bảo đảm mọi thư viện, hệ điều hành hoặc phần cứng cho kết quả giống tuyệt đối. Ghi phiên bản thư viện và kiểm tra mức sai lệch chấp nhận được.

## 16. Kiểm tra chất lượng trước khi bàn giao

| Lớp kiểm tra | Ví dụ | Điều kiện đạt |
| --- | --- | --- |
| File/schema | Cột bắt buộc tồn tại, kiểu đúng | Không thiếu trường bắt buộc |
| Grain/key | Khóa duy nhất ở đúng bảng | Không duplicate ngoài quy tắc |
| Completeness | Null, missing date, kỳ thiếu | Tỷ lệ trong ngưỡng hoặc được giải thích |
| Validity | Giá trị âm, trạng thái lạ, ngày ngoài phạm vi | Được phân loại và xử lý |
| Reconciliation | Tổng chi tiết khớp tổng nguồn | Chênh lệch trong tolerance đã định |
| Metric | Numerator/denominator, timezone, window | Khớp metric contract |
| Reproducibility | Chạy lại SQL/notebook/tests | Thành công từ môi trường sạch |
| Report | Hình và số liệu khớp output | Không có số liệu cũ hoặc sai kỳ |
| Privacy | File, output, log và history | Không chứa dữ liệu/secret không được phép |

### 16.1. Reconciliation phải có ngưỡng

Không phải mọi bảng đều phải khớp tuyệt đối nếu có làm tròn, quy đổi hoặc độ trễ ingest. Nhưng phải có tolerance được xác định trước, giải thích nguyên nhân và người phê duyệt. Không bỏ qua chênh lệch chỉ vì nó nhỏ hoặc làm kết luận thuận lợi.

## 17. Mẫu quy trình chạy dự án

Có thể cung cấp một Makefile để chuẩn hóa các lệnh phổ biến:

~~~makefile
.PHONY: install test quality notebook

install:
	python -m pip install -r environment/requirements.txt

test:
	python -m pytest tests

quality:
	python -m compileall src

notebook:
	jupyter nbconvert --execute --to notebook notebooks/01-data-quality.ipynb --output /tmp/data-quality-executed.ipynb
~~~

Makefile chỉ là ví dụ; đường dẫn output và lệnh chạy notebook cần phù hợp với hệ điều hành. Nếu không dùng Make, ghi lệnh tương đương trong README. Không ghi nhận “đã chạy thành công” nếu chưa thực sự chạy trong môi trường sạch.

### 17.1. Tách bước tạo dữ liệu và bước trình bày

Nếu notebook vừa truy vấn dữ liệu, vừa làm sạch, vừa tính metric, vừa vẽ biểu đồ, việc tìm lỗi sẽ khó. Hãy tách:

- SQL hoặc extract script: tạo bảng đầu vào.
- Validation: kiểm tra chất lượng và grain.
- src: tính metric/feature dùng lại.
- Notebook: khám phá, kiểm tra giả thuyết và diễn giải.
- Report: trình bày kết quả và khuyến nghị.

Không cần xây pipeline phức tạp cho một bài tập nhỏ. Tách theo trách nhiệm để người đọc tìm đúng phần cần review.

## 18. Portfolio index: giúp reviewer chọn dự án

README cấp portfolio nên có bảng mục lục ngắn:

| Dự án | Câu hỏi | Kỹ năng thể hiện | Đầu ra |
| --- | --- | --- | --- |
| Sales performance | Doanh thu thay đổi theo tháng và nhóm sản phẩm ra sao? | SQL, pandas, KPI, visualization | Report và dashboard |
| Customer retention | Nhóm khách nào quay lại và khi nào? | Cohort, retention, segmentation | Notebook và retention report |
| A/B test analysis | Thay đổi sản phẩm có cải thiện conversion không? | Experiment design, CI, guardrail | Experiment readout |
| Forecasting | Nhu cầu kỳ tới có thể ở mức nào? | Time series, backtesting, uncertainty | Forecast report |

Chỉ liệt kê dự án thực sự có trong repository. Không mô tả kỹ năng hoặc kết quả chưa được thể hiện trong code/report. Nếu dự án là bài tập giả lập, ghi rõ để reviewer hiểu đúng phạm vi.

### 18.1. Chọn dự án đại diện

Một portfolio nhỏ nhưng có chiều sâu thường tốt hơn danh sách dài các notebook gần giống nhau. Có thể chọn một số dự án thể hiện các năng lực khác nhau:

- SQL và data modeling.
- EDA và thống kê mô tả.
- Experiment/A-B testing.
- Segmentation hoặc cohort.
- Forecasting hoặc causal analysis.
- Data storytelling và recommendation.

Mỗi dự án nên có câu hỏi và quyết định khác nhau, không chỉ đổi tên dataset rồi lặp lại cùng một phân tích.

## 19. Bàn giao và bảo trì

Kho dự án cần owner và quy tắc cập nhật. Khi bàn giao, người nhận phải biết:

- Ai sở hữu project và ai review.
- Nguồn dữ liệu nào được phép dùng.
- Metric nào là chuẩn và ai phê duyệt thay đổi.
- Cách chạy từ đầu đến cuối.
- Những file nào được tạo tự động.
- Cách cập nhật dependency và schema.
- Cách báo lỗi hoặc đề xuất thay đổi.
- Thời hạn lưu trữ và cách loại bỏ dữ liệu.

Khi nguồn dữ liệu hoặc metric definition thay đổi, cập nhật data dictionary, query, test và report cùng nhau. Nếu không thể chạy lại kết quả lịch sử vì nguồn đã thay đổi, lưu snapshot được phép chia sẻ hoặc manifest/hash để giải thích khác biệt.

Không sửa trực tiếp báo cáo cũ để che đi thay đổi. Tạo phiên bản mới, ghi ngày, commit và lý do thay đổi.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tất cả nội dung nằm trong một notebook | Khó review, tái sử dụng và kiểm thử | Tách SQL, src, notebook, report |
| Không ghi grain | Dễ đếm trùng và tính sai metric | Ghi grain và key trong dictionary |
| Raw bị sửa trực tiếp | Không thể truy vết nguồn | Giữ raw bất biến, tạo interim |
| Commit dữ liệu nội bộ | Rò rỉ dữ liệu hoặc vi phạm quyền | Dùng sample giả lập/công khai được phép |
| Chỉ có file CSV, không có nguồn | Không thể tái lập | Ghi nguồn, license, snapshot và checksum |
| SQL nằm trong notebook | Khó quản lý thay đổi và review | Lưu query trong sql/ và gọi có kiểm soát |
| Notebook chạy phụ thuộc state cũ | Reviewer chạy lại gặp lỗi | Restart kernel và Run All |
| Logic metric bị copy/paste | Các notebook cho kết quả khác nhau | Đưa logic dùng lại vào src |
| Không khóa dependency | Môi trường khác cho kết quả khác | Lock phiên bản và ghi runtime |
| Commit .env hoặc token | Lộ credential | .gitignore, secret scan, rotate nếu lộ |
| Báo cáo không có nguồn | Không thể kiểm tra số liệu | Liên kết report với query, code và snapshot |
| Tên file final-v3 | Không biết bản chuẩn | Dùng Git history và version |
| Không chạy test/reconciliation | Lỗi dữ liệu đi vào kết luận | Kiểm tra grain, tổng và metric |
| Dùng dữ liệu giả lập nhưng không ghi rõ | Reviewer hiểu nhầm kết quả thật | Ghi rõ synthetic trong README/report |

## 21. Bài tập thực hành

**Bài 1 — Thiết kế portfolio.** Tạo cấu trúc cho ba dự án: sales performance, customer retention và A/B test. Chỉ ra phần nào dùng chung và phần nào phải độc lập.

**Bài 2 — Chọn repository.** Một dự án dùng dữ liệu công khai, một dự án dùng dữ liệu nội bộ bị hạn chế và một dự án dùng R. Đề xuất cách tách repository và môi trường.

**Bài 3 — Phân loại dữ liệu.** Cho các file raw_orders.csv, cleaned_orders.parquet, monthly_kpis.csv và orders_sample.csv. Xác định vị trí phù hợp và giải thích điều kiện được commit.

**Bài 4 — Data dictionary.** Viết dictionary cho order_id, customer_id, order_date, order_status và net_revenue; ghi grain, kiểu và quy tắc chất lượng.

**Bài 5 — SQL organization.** Chia một truy vấn dài thành các file source audit, canonical model, KPI và reconciliation. Nêu output grain của từng file.

**Bài 6 — Notebook design.** Lập trình tự bốn notebook cho dự án retention. Mỗi notebook phải có mục tiêu và đầu ra riêng.

**Bài 7 — Reusable code.** Chọn một metric được dùng ở nhiều notebook và viết hàm Python có kiểm tra input.

**Bài 8 — Reproducibility.** Viết hướng dẫn để một reviewer mới có thể clone, tạo môi trường, chuẩn bị sample và chạy notebook.

**Bài 9 — Git safety.** Giải thích vì sao .gitignore không xóa secret đã commit trong lịch sử. Nêu cách xử lý khi token bị lộ.

**Bài 10 — Data license.** Một dataset tải miễn phí nhưng giấy phép không cho phép phân phối lại. Có thể commit bản sao vào portfolio không? Đề xuất cách thay thế.

**Bài 11 — Report traceability.** Thiết kế metadata tối thiểu để liên kết một con số trong report với query, notebook, snapshot và Git commit.

**Bài 12 — Review repository.** Tạo checklist review trước khi bàn giao, gồm schema, grain, metric, test, privacy và hướng dẫn chạy.

## 22. Đáp án tự đối chiếu

1. **Bài 1:** Portfolio có README index và ba project folder độc lập. Có thể dùng chung templates và quy tắc đặt tên; mỗi dự án giữ data dictionary, dependency, SQL, notebook và report riêng. Không chia sẻ raw giữa dự án nếu không có lý do/quyền.

2. **Bài 2:** Dữ liệu công khai có thể nằm trong repository nếu license cho phép. Dữ liệu nội bộ ở repository riêng tư với quyền tối thiểu hoặc không đưa vào portfolio; cung cấp synthetic fixture. Dự án R có thể có renv.lock và môi trường riêng; tách repo nếu dependency hoặc quyền khác biệt đáng kể.

3. **Bài 3:** raw_orders.csv thuộc raw nhưng chỉ commit nếu được phép và có lý do; cleaned_orders.parquet thuộc interim hoặc processed tùy vai trò và có thể tái tạo; monthly_kpis.csv thuộc processed nếu được phép chia sẻ; orders_sample.csv thuộc sample nếu synthetic/public/licensed. Không file nào được commit chỉ vì đã đặt đúng thư mục.

4. **Bài 4:** order_id là khóa đơn, duy nhất ở order-level; customer_id là mã khách, có thể null chỉ theo quy tắc rõ và cần bảo vệ; order_date là timestamp có timezone; order_status là trạng thái canonical; net_revenue là decimal có currency, discount/refund policy và grain. Dictionary cần nói rõ mỗi trường.

5. **Bài 5:** Source audit kiểm tra đầu vào; canonical model chuẩn hóa grain và trạng thái; KPI tổng hợp theo kỳ/nhóm; reconciliation đối chiếu tổng chi tiết với nguồn. Mỗi query ghi input/output grain và metric.

6. **Bài 6:** Ví dụ: 01-data-quality tạo quality summary; 02-cohort-retention tạo cohort table; 03-retention-analysis tạo curve/segment comparison; 04-business-findings tổng hợp insight và action. Tất cả notebook ghi snapshot và chạy theo thứ tự.

7. **Bài 7:** Hàm metric cần xác nhận cột bắt buộc, kiểu, denominator >0, giá trị hợp lệ và trả về một kết quả có định nghĩa rõ. Ví dụ conversion_rate trong bài. Có thể thêm test cho biên và dữ liệu thiếu.

8. **Bài 8:** README nêu prerequisites, phiên bản runtime, lệnh tạo environment, dữ liệu sample và license, thứ tự SQL/notebook, test, output mong đợi và report. Reviewer không cần credential nội bộ để chạy ví dụ công khai.

9. **Bài 9:** .gitignore chỉ ngăn file chưa được track; nó không xóa commit cũ. Khi lộ token, thu hồi/rotate ngay, xác định phạm vi truy cập, báo theo quy trình, sau đó xử lý Git history nếu cần. Không chỉ xóa dòng trong commit mới.

10. **Bài 10:** Không commit bản sao nếu license không cho phép phân phối lại. Ghi nguồn/license, cung cấp hướng dẫn tải hợp lệ nếu điều khoản cho phép, hoặc tạo dữ liệu tổng hợp để minh họa.

11. **Bài 11:** Lưu report version, metric ID/definition, query path và commit, notebook/script version, dataset snapshot/as-of, thời điểm chạy, dependency lock, owner và reviewer. Mỗi finding nên có ID hoặc link đến evidence.

12. **Bài 12:** Checklist gồm quyền sử dụng dữ liệu, schema/grain/key, null/duplicate, metric contract, SQL review, notebook Run All, test/reconciliation, dependency, secret scan, report-source traceability, README, owner và giới hạn.

## 23. Checklist bàn giao kho dự án

### Cấu trúc và tài liệu
- [ ] Portfolio README liệt kê đúng các dự án hiện có.
- [ ] Mỗi dự án có README riêng nêu câu hỏi, phát hiện, dữ liệu và cách chạy.
- [ ] Thư mục có tên rõ và vai trò không chồng lấn.
- [ ] Data dictionary mô tả grain, key, kiểu và metric.
- [ ] Manifest ghi nguồn, license, snapshot, timezone và phiên bản.

### Dữ liệu và truy vấn
- [ ] Raw được giữ bất biến hoặc không được commit nếu không phù hợp.
- [ ] Interim/processed có logic tạo và có thể tái lập.
- [ ] Sample là dữ liệu được phép chia sẻ, không chứa thông tin nhận diện.
- [ ] SQL ghi dialect, tham số, input/output grain và metric.
- [ ] Có kiểm tra duplicate, join fanout và reconciliation.

### Notebook, code và môi trường
- [ ] Notebook chạy từ kernel sạch theo đúng thứ tự.
- [ ] Logic dùng lại nằm trong src hoặc package tương ứng.
- [ ] Có test cho metric và quy tắc quan trọng.
- [ ] Dependency được khóa và runtime được ghi.
- [ ] Seed, timezone và snapshot được lưu khi cần.
- [ ] Không có credential trong code, output hoặc Git history.

### Báo cáo và bàn giao
- [ ] Report có phát hiện, bằng chứng, giới hạn và khuyến nghị.
- [ ] Mỗi hình có tiêu đề, đơn vị, kỳ và nguồn.
- [ ] Số liệu report truy vết được tới query/code/snapshot.
- [ ] Có hướng dẫn tái lập từ đầu đến cuối.
- [ ] Có owner, reviewer, version và ngày cập nhật.
- [ ] Quyền truy cập và chính sách lưu trữ được xác định.

## 24. Ghi nhớ

- Portfolio là mục lục các dự án; mỗi project cần một cấu trúc tự chứa và dễ tái lập.
- Cấu trúc thư mục phải phản ánh hành trình dữ liệu từ nguồn đến kết quả.
- Raw, interim, processed và sample có vai trò khác nhau; không phải file nào cũng nên commit.
- SQL lưu riêng giúp review và truy vết logic dữ liệu.
- Notebook trình bày quá trình khám phá; logic dùng lại nên được đưa vào mã nguồn.
- README, data dictionary và manifest giúp người khác hiểu dữ liệu và metric.
- Lock dependency, ghi runtime, seed, timezone và snapshot để tăng khả năng tái lập.
- Git quản lý code và tài liệu; không dùng để phát tán dữ liệu nhạy cảm hoặc secret.
- Báo cáo cần liên kết với query, notebook, snapshot và phiên bản code.
- Một dự án tốt có thể được người khác chạy, kiểm tra, hiểu giới hạn và tiếp tục phát triển.

Quy trình **“chốt câu hỏi → thiết kế cấu trúc → kiểm tra quyền dữ liệu → ghi manifest/dictionary → lưu SQL → tổ chức notebook → tách logic dùng lại → khóa môi trường → tạo report → chạy kiểm tra → bàn giao”** giúp DATA_ANALYTICS xây dựng kho dự án chuyên nghiệp, an toàn và có thể tái lập.

