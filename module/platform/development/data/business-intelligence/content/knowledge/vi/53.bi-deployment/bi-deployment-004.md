# Thiết lập bước kiểm tra tự động trước khi triển khai

Trong **Business Intelligence (BI)**, một thay đổi nhỏ ở mô hình dữ liệu, measure hoặc quyền truy cập có thể làm sai nhiều dashboard đang sử dụng. Nếu chỉ kiểm tra thủ công sau khi triển khai, lỗi có thể đến với người dùng trước khi nhóm BI phát hiện. Các bước kiểm tra tự động trước triển khai giúp phát hiện lỗi sớm, tạo bằng chứng nhất quán và ngăn thay đổi chưa đạt điều kiện đi vào môi trường chính thức.

**Kiểm tra tự động trước triển khai** là tập hợp các phép kiểm tra được chạy khi có thay đổi trong mã nguồn, mô hình, cấu hình hoặc nội dung BI. Pipeline so sánh kết quả với các quy tắc đã định nghĩa và quyết định cho phép tiếp tục, yêu cầu review hoặc dừng phát hành.

Bài học thuộc chương **Triển khai** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là thiết lập bước kiểm tra tự động trước khi triển khai, bao gồm kiểm tra mã và cấu trúc, chất lượng dữ liệu, định nghĩa KPI, quyền truy cập, hiệu năng, tính tương thích của artifact, cổng phê duyệt và kiểm tra nhanh sau triển khai.

Sau bài học, bạn có thể:

- Giải thích vai trò của CI/CD trong triển khai nội dung BI.
- Thiết kế pipeline kiểm tra từ pull request đến môi trường production.
- Tự động kiểm tra cú pháp, cấu trúc và quy ước mã.
- Kiểm tra chất lượng dữ liệu, khóa, quan hệ, giá trị hợp lệ và đối soát KPI.
- Xác minh thay đổi semantic model và measure không làm sai kết quả.
- Kiểm tra quyền RLS, trường nhạy cảm và quyền đối tượng.
- Thiết lập kiểm tra hiệu năng, freshness và tính tương thích.
- Phân loại lỗi chặn phát hành, cảnh báo và yêu cầu phê duyệt.
- Lưu log, bằng chứng, artifact và khả năng rollback.

## 1. Vì sao cần kiểm tra tự động trước triển khai?

Một thay đổi BI có thể tác động tới nhiều thành phần:

- SQL model hoặc bảng mart được nhiều dashboard sử dụng.
- Measure Net Sales được tham chiếu bởi nhiều báo cáo.
- Quan hệ giữa fact và dimension làm thay đổi grain.
- Quy tắc RLS có thể mở rộng hoặc thu hẹp phạm vi dữ liệu.
- Thay đổi tên field có thể làm hỏng workbook hoặc truy vấn phụ thuộc.
- Lịch refresh hoặc credential có thể khiến báo cáo không cập nhật.

Nếu mỗi lần triển khai đều dựa vào việc một người mở vài dashboard và nhìn số liệu, nhóm khó bảo đảm các trường hợp quan trọng đã được kiểm tra. Kiểm tra tự động giúp:

1. Chạy lại cùng một bộ quy tắc trên mọi thay đổi.
2. Phát hiện lỗi trước khi hợp nhất hoặc triển khai.
3. Cung cấp kết quả PASS/FAIL có thể truy vết.
4. Giảm thao tác lặp lại và phụ thuộc vào trí nhớ cá nhân.
5. Ngăn thay đổi có rủi ro cao đi tiếp khi chưa được xử lý.

Tự động hóa không thay thế nghiệm thu nghiệp vụ. Pipeline có thể xác nhận phép tính đúng theo đặc tả và dữ liệu kiểm thử; Metric Owner vẫn cần xác nhận đặc tả có phản ánh đúng nghiệp vụ hay không.

## 2. Phân biệt CI, CD và các loại kiểm tra

**Continuous Integration (CI)** là quá trình kiểm tra thay đổi thường xuyên khi mã hoặc cấu hình được đưa vào nhánh dùng chung. **Continuous Delivery/Deployment (CD)** là quá trình đóng gói và đưa thay đổi qua các môi trường theo điều kiện đã thiết lập.

| Thành phần | Mục đích | Ví dụ trong BI |
|---|---|---|
| CI | Kiểm tra thay đổi trước khi hợp nhất. | Lint SQL, kiểm tra LookML, chạy unit/data tests. |
| Continuous Delivery | Chuẩn bị artifact có thể phát hành sau khi đạt cổng. | Đóng gói semantic model, report và cấu hình. |
| Continuous Deployment | Tự động triển khai khi tất cả điều kiện được đáp ứng. | Promote bản đã duyệt sang production. |
| Data tests | Kiểm tra dữ liệu và quy tắc mô hình. | Unique key, not null, accepted values. |
| Semantic tests | Kiểm tra measure, dimension và quan hệ. | Net Sales khớp bộ dữ liệu đối chứng. |
| Security tests | Kiểm tra quyền truy cập. | North Manager chỉ xem North. |
| Smoke tests | Kiểm tra chức năng cơ bản sau triển khai. | Dashboard mở được, measure trả kết quả. |

Không phải nhóm BI nào cũng nên tự động triển khai thẳng vào production. Với báo cáo trọng yếu, có thể tự động kiểm tra và chuẩn bị artifact nhưng vẫn yêu cầu người có thẩm quyền phê duyệt trước bước phát hành.

## 3. Thiết kế pipeline kiểm tra trước triển khai

Pipeline nên chia thành các giai đoạn có đầu vào, điều kiện đạt và bằng chứng rõ ràng.

### 3.1. Luồng tổng quát

```mermaid
flowchart TD
  A[Pull request hoặc thay đổi] --> B[Kiểm tra cấu trúc và lint]
  B --> C[Kiểm tra cú pháp và compile]
  C --> D[Build mô hình trong môi trường test]
  D --> E[Data quality và reconciliation]
  E --> F[Semantic/KPI regression tests]
  F --> G[Security tests]
  G --> H[Performance và freshness checks]
  H --> I[Đóng gói artifact]
  I --> J[Approval gate]
  J --> K[Deploy staging/production]
  K --> L[Post-deploy smoke tests]
  L --> M[Release hoàn tất]
  E -->|Fail| N[Chặn pipeline và tạo báo lỗi]
  F -->|Fail| N
  G -->|Fail| N
  H -->|Fail| N
  L -->|Fail| O[Rollback hoặc khôi phục]
```

### 3.2. Các giai đoạn đề xuất

| Giai đoạn | Nội dung | Điều kiện tiếp tục |
|---|---|---|
| 1. Source validation | Kiểm tra file, naming, metadata, secret và cấu trúc thư mục. | Không có lỗi cấu trúc hoặc secret bị lộ. |
| 2. Static checks | Lint, format, cú pháp SQL/DAX/LookML hoặc cấu hình. | Không có lỗi cú pháp/lint mức chặn. |
| 3. Build/test environment | Build model và artifact trong môi trường test. | Build hoàn tất. |
| 4. Data validation | Kiểm tra khóa, null, miền giá trị, quan hệ và đối soát. | Các test trọng yếu PASS. |
| 5. Semantic regression | Kiểm tra KPI, measure, dimension và filter. | Kết quả trong tolerance được duyệt. |
| 6. Security validation | Kiểm tra RLS, field security, OLS và quyền export. | Không có truy cập vượt quyền. |
| 7. Operational checks | Kiểm tra thời gian chạy, freshness và phụ thuộc. | Không vượt ngưỡng chặn. |
| 8. Package and approval | Gắn version, lưu artifact và yêu cầu sign-off nếu cần. | Có artifact và approval hợp lệ. |
| 9. Deploy and smoke test | Triển khai rồi kiểm tra truy cập và kết quả cơ bản. | Smoke tests PASS. |

Chạy các kiểm tra độc lập song song có thể rút ngắn thời gian, nhưng chỉ đóng cổng khi tất cả kiểm tra bắt buộc đã có kết quả.

## 4. Kiểm tra cấu trúc, cú pháp và chất lượng mã

Các kiểm tra tĩnh thường nhanh và có thể chạy trên mọi pull request.

### 4.1. Kiểm tra cấu trúc và naming

Ví dụ các quy tắc:

- Tên bảng, model, field tuân thủ quy ước `snake_case`.
- Tài sản có owner, description và domain.
- Không chứa file thử nghiệm hoặc artifact ngoài phạm vi.
- Không có credential, token hoặc mật khẩu ghi trực tiếp trong mã.
- Các measure quan trọng có tên và mô tả rõ.
- Thay đổi tên field công khai phải khai báo breaking change.

Các quy tắc có thể được kiểm tra bằng script, schema validation hoặc công cụ lint phù hợp với repository.

### 4.2. Kiểm tra cú pháp SQL và model

Với SQL, có thể dùng parser/linter để phát hiện:

- Câu lệnh không hợp lệ.
- Cột hoặc bảng không tồn tại trong manifest.
- Alias trùng hoặc tên không nhất quán.
- Tham chiếu sai schema.
- Kiểu dữ liệu không tương thích.
- Query có cấu trúc nguy hiểm hoặc không được phép.

Với dbt, các lệnh thường dùng gồm:

```bash
dbt deps
dbt parse
dbt compile
dbt build --select state:modified+ --state ./artifacts/previous
```

`dbt parse` và `dbt compile` kiểm tra project/biểu thức ở mức tương ứng; `dbt build` thực hiện build và test các node được chọn. Thư mục truyền cho `--state` phải chứa manifest của lần chạy tham chiếu trước đó để selector `state:modified+` xác định thay đổi. Cần cấu hình profile, target và quyền truy cập môi trường test trước khi chạy.

### 4.3. Kiểm tra LookML hoặc cấu hình semantic model

Đối với Looker, chạy validation của model và content validation theo quy trình được hỗ trợ trong instance. Với Power BI hoặc Tableau, kiểm tra cấu trúc model/workbook bằng công cụ quản lý mã hoặc API phù hợp; không giả định một lệnh chung có thể kiểm tra mọi artifact nhị phân.

Nếu công cụ không hỗ trợ lint tự động cho một loại artifact:

- Kiểm tra file cấu hình có thể đọc được.
- Kiểm tra metadata và tham chiếu.
- Mở artifact trong môi trường test.
- Chạy truy vấn kiểm chứng qua API hoặc giao diện được hỗ trợ.
- Bổ sung review thủ công cho phần không thể tự động hóa.

## 5. Kiểm tra chất lượng dữ liệu

Một model build thành công vẫn có thể chứa dữ liệu sai. Data tests cần được gắn với grain và quy tắc nghiệp vụ của từng bảng.

### 5.1. Nhóm kiểm tra phổ biến

| Loại kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Not null | Trường bắt buộc có bị thiếu không? | order_id, order_date. |
| Unique | Khóa có duy nhất theo grain không? | Một dòng hiện hành cho mỗi order_id. |
| Accepted values | Giá trị có thuộc danh mục hợp lệ? | status thuộc Posted, Cancelled, Returned. |
| Relationship | Khóa ngoại có khớp dimension? | region_id tồn tại trong dim_region. |
| Range | Giá trị có nằm trong miền hợp lệ? | Discount không âm theo quy tắc dữ liệu. |
| Freshness | Dữ liệu có được cập nhật theo SLA? | Watermark đạt cutoff. |
| Reconciliation | Tổng có khớp nguồn/đối chứng? | Net Sales khớp báo cáo tài chính đã chọn. |
| Volume anomaly | Số dòng có biến động bất thường? | Batch hôm nay giảm 80% so với mức thường. |

Không áp dụng một quy tắc cứng cho mọi bảng. Ví dụ số âm có thể hợp lệ ở bảng hoàn trả, nhưng không hợp lệ ở bảng đơn hàng đã xác nhận nếu định nghĩa không cho phép.

### 5.2. Ví dụ khai báo test trong dbt

Ví dụ schema YAML:

```yaml
version: 2

models:
  - name: fct_sales_order
    description: Một dòng cho mỗi đơn hàng hiện hành.
    columns:
      - name: order_id
        tests:
          - not_null
          - unique

      - name: region
        tests:
          - not_null
          - accepted_values:
              values: ['North', 'South', 'East']

      - name: status
        tests:
          - accepted_values:
              values: ['Posted', 'Cancelled', 'Returned']
```

Đây là ví dụ cấu hình; cú pháp và vị trí khai báo có thể thay đổi theo phiên bản dbt và cách tổ chức project. Nếu region có thể là Unknown theo nghiệp vụ, danh sách giá trị cần phản ánh điều đó.

### 5.3. SQL kiểm tra khóa trùng và trường bắt buộc

```sql
-- Kiểm tra Order ID bị thiếu
SELECT COUNT(*) AS missing_order_id
FROM analytics.fct_sales_order
WHERE order_id IS NULL OR TRIM(order_id) = '';

-- Kiểm tra Order ID trùng
SELECT order_id, COUNT(*) AS row_count
FROM analytics.fct_sales_order
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Kết quả mong đợi cho cả hai truy vấn là không có lỗi theo grain đã xác định. Nếu bảng ở cấp order line, order_id có thể lặp hợp lệ; khi đó phải kiểm tra khóa ghép như order_id + line_id.

### 5.4. Kiểm tra quan hệ dimension

```sql
SELECT f.region_id
FROM analytics.fct_sales_order AS f
LEFT JOIN analytics.dim_region AS d
  ON f.region_id = d.region_id
WHERE d.region_id IS NULL
GROUP BY f.region_id;
```

Nếu truy vấn trả về mã, cần xác định đó là Unknown được cho phép hay lỗi mapping. Không tự động xóa các dòng không khớp dimension vì có thể làm thiếu doanh thu.

## 6. Kiểm tra KPI và semantic regression

Khi thay đổi model hoặc measure, cần kiểm tra kết quả của KPI trọng yếu trước và sau thay đổi. Đây là regression test: bảo đảm thay đổi mới không làm hỏng hành vi đã được xác nhận.

### 6.1. Xác định tập KPI quan trọng

Chọn các KPI theo mức độ ảnh hưởng:

- Net Sales.
- Orders.
- Cancellation Rate.
- Gross Margin.
- Inventory Value.
- On-time Delivery Rate.

Với mỗi KPI, lưu định nghĩa chuẩn, bộ lọc, kỳ, đơn vị, bộ dữ liệu đối chứng và tolerance đã được phê duyệt.

### 6.2. Bộ dữ liệu đối chứng

Dữ liệu thực hành dưới đây là **giả định**, đơn vị Net Sales là triệu VND:

| Order ID | Region | Status | Net Sales |
|---|---|---|---:|
| S-001 | North | Posted | 100 |
| S-002 | South | Posted | 80 |
| S-003 | North | Cancelled | 50 |
| S-004 | East | Posted | 120 |

Theo định nghĩa chỉ tính đơn Posted:

- North = 100.
- South = 80.
- East = 120.
- Tổng Net Sales = **300 triệu VND**.
- Số đơn Posted = **3**.
- S-003 bị loại khỏi KPI Net Sales.

### 6.3. SQL đối chiếu tổng KPI

```sql
SELECT
  SUM(net_sales) AS net_sales,
  COUNT(DISTINCT order_id) AS posted_orders
FROM analytics.fct_sales_order
WHERE status = 'Posted';
```

Kết quả mong đợi trên bộ dữ liệu mẫu là Net Sales = 300 và Posted Orders = 3.

### 6.4. Kiểm tra theo nhóm để tránh lỗi bù trừ

Tổng công ty có thể đúng dù một khu vực bị tính thừa và khu vực khác bị tính thiếu. Vì vậy, kiểm tra thêm:

```sql
SELECT
  region,
  SUM(net_sales) AS net_sales,
  COUNT(DISTINCT order_id) AS posted_orders
FROM analytics.fct_sales_order
WHERE status = 'Posted'
GROUP BY region
ORDER BY region;
```

Kết quả mong đợi:

| Region | Net Sales | Posted Orders |
|---|---:|---:|
| East | 120 | 1 |
| North | 100 | 1 |
| South | 80 | 1 |

### 6.5. Định nghĩa tolerance

Không dùng một tolerance tùy ý cho mọi KPI:

- KPI tiền tệ trên cùng dữ liệu và cùng công thức: thường yêu cầu khớp chính xác trước làm tròn.
- Giá trị hiển thị đã làm tròn: cho phép sai lệch đúng bằng quy tắc làm tròn đã duyệt.
- Tỷ lệ phần trăm: có thể so sánh theo điểm phần trăm với ngưỡng được phê duyệt.
- Số dòng hoặc số đơn: không nên cho phép sai lệch nếu không có lý do nghiệp vụ.

Nếu kết quả vượt tolerance, pipeline cần dừng hoặc yêu cầu phê duyệt ngoại lệ. Không nới tolerance sau khi test thất bại mà không ghi lý do và người chấp thuận.

## 7. Kiểm tra bảo mật tự động

Thay đổi trong model hoặc quyền có thể làm dữ liệu nhạy cảm bị lộ. Security tests cần xác minh cả người được phép và người bị từ chối.

### 7.1. Kiểm tra RLS

Với từng vai trò kiểm thử, chuẩn bị kết quả mong đợi:

| Danh tính thử nghiệm | Phạm vi mong đợi |
|---|---|
| north.manager@example.test | North |
| south.manager@example.test | South |
| director@example.test | North, South, East |
| unknown.user@example.test | Không có hàng được bảo vệ |

Pipeline có thể chạy truy vấn bằng tài khoản/role kiểm thử hoặc gọi API xác minh trong môi trường an toàn. Không giả định test bằng tài khoản service admin chứng minh RLS hoạt động cho người xem.

### 7.2. Kiểm tra trường nhạy cảm

Kiểm tra rằng người dùng không có quyền:

- Không truy vấn được Cost hoặc Customer Email.
- Không tải được underlying data chứa trường bị hạn chế.
- Không mở được Finance Report hoặc semantic model riêng.
- Không lấy được trường qua API hoặc workbook khác dùng cùng nguồn.

Chỉ kiểm tra cột bị ẩn trên dashboard là chưa đủ.

### 7.3. Không để secret trong pipeline

Credential dùng kết nối warehouse, API hoặc nền tảng BI phải được lấy từ secret manager/secure variable của hệ thống CI/CD. Không ghi mật khẩu, access token hoặc khóa riêng vào repository, file YAML công khai hay log.

Quyền của runner nên giới hạn theo môi trường. Runner kiểm tra pull request chưa tin cậy không nên nhận credential production.

## 8. Kiểm tra hiệu năng, freshness và phụ thuộc

Một thay đổi có thể đúng kết quả nhưng khiến báo cáo chạy quá chậm hoặc không hoàn tất đúng giờ.

### 8.1. Performance checks

Theo dõi các chỉ số:

- Thời gian build model.
- Thời gian query KPI trọng yếu.
- Số dòng và dung lượng artifact.
- Số lần quét dữ liệu hoặc chi phí query nếu nền tảng cung cấp.
- Thời gian refresh semantic model/extract.
- Thời gian mở dashboard và tải visual chính.

Có thể đặt ngưỡng cảnh báo, ví dụ query quan trọng không được chậm hơn baseline quá 30% trong cùng điều kiện. Ngưỡng phải được đo và phê duyệt; tránh so sánh các môi trường có tài nguyên khác nhau như thể tương đương.

### 8.2. Freshness checks

Kiểm tra:

- Watermark nguồn đạt cutoff cần thiết.
- Batch bắt buộc đã hoàn tất.
- Không có pipeline phụ thuộc đang chạy hoặc thất bại.
- Timestamp cập nhật được truyền đúng tới semantic model/report.

Không dùng riêng MAX(event_date) để xác nhận freshness nếu nguồn có thể không phát sinh giao dịch mỗi ngày. Ưu tiên watermark hoặc batch completion marker.

### 8.3. Kiểm tra phụ thuộc

Trước khi thay đổi một model dùng chung, xác định các consumer:

- Dashboard và report đang truy vấn model.
- Measure và dimension phụ thuộc field thay đổi.
- Subscription và alert liên quan.
- API hoặc export dùng schema.
- Job downstream hoặc data product.

Nếu một field bị xóa hoặc đổi kiểu, pipeline nên phát hiện breaking change hoặc yêu cầu phê duyệt thay vì để consumer lỗi sau khi triển khai.

## 9. Kiểm tra artifact và tính tương thích

Artifact BI có thể là file, model, workbook, report definition, package hoặc cấu hình được triển khai lên nền tảng.

### 9.1. Kiểm tra trước khi đóng gói

- Đúng tên, Asset ID và phiên bản.
- Có owner, mô tả và metadata bắt buộc.
- Không chứa dữ liệu thử nghiệm hoặc kết nối trỏ nhầm production.
- Không có credential hoặc secret.
- Các tham chiếu tới model/data source tồn tại.
- RLS, field security và quyền nội dung được cấu hình.
- Các tham số môi trường được tách khỏi artifact.
- Các trang, visual và measure trọng yếu tồn tại.

### 9.2. Kiểm tra tương thích

Trước khi promote:

- Kiểm tra phiên bản schema của nguồn và model.
- Xác nhận connector/driver được hỗ trợ.
- Kiểm tra tên field và kiểu dữ liệu mà consumer đang dùng.
- Xác nhận tham số môi trường và gateway/connection mapping.
- Kiểm tra định dạng số, ngày, múi giờ và locale.
- Đảm bảo artifact có thể khôi phục hoặc triển khai lại.

Không chỉnh sửa trực tiếp artifact đã được ký/đóng gói sau khi kiểm tra. Nếu cần thay đổi, tạo artifact mới và chạy lại pipeline để bằng chứng khớp đúng phiên bản phát hành.

## 10. Phân loại lỗi và thiết kế cổng phát hành

Không phải mọi kiểm tra đều cần chặn triển khai. Cần định nghĩa trước mức độ và hành động.

| Mức độ | Ví dụ | Hành động |
|---|---|---|
| **Blocker/Critical** | Sai KPI chính, RLS mở dữ liệu, secret bị lộ, khóa trùng làm nhân doanh thu. | Dừng pipeline; không triển khai. |
| **High** | Thiếu nguồn bắt buộc, breaking schema, freshness không đạt SLA. | Dừng hoặc yêu cầu phê duyệt ngoại lệ rõ ràng. |
| **Warning** | Query chậm hơn baseline nhưng chưa vượt ngưỡng chặn; metadata thiếu trường không trọng yếu. | Cho phép tiếp tục theo chính sách, tạo việc khắc phục. |
| **Informational** | Thay đổi mô tả hoặc định dạng không ảnh hưởng kết quả. | Ghi log, không chặn. |

### 10.1. Fail fast và fail closed

- **Fail fast:** chạy kiểm tra rẻ và dễ phát hiện trước, ví dụ secret scan, lint và parse.
- **Fail closed:** nếu không xác định được quyền hoặc kiểm tra bảo mật thất bại, không cho phép triển khai nội dung nhạy cảm.
- **Explicit approval:** ngoại lệ chỉ được tiếp tục khi có người đúng thẩm quyền, lý do, phạm vi và thời hạn.

Không cho phép pipeline tự bỏ qua security test chỉ vì test service account gặp lỗi kết nối. Trạng thái “không thể kiểm tra” không tương đương PASS.

### 10.2. Ví dụ điều kiện phát hành

Một thay đổi có thể được phép triển khai khi:

- Static checks: PASS.
- Build: PASS.
- Data quality tests trọng yếu: PASS.
- KPI regression tests: PASS trong tolerance.
- Security tests: PASS.
- Freshness và performance: đạt ngưỡng đã duyệt hoặc có ngoại lệ được ký.
- Artifact version và checksum được ghi nhận.
- Approval gate hoàn tất nếu nội dung thuộc nhóm trọng yếu.

## 11. Ví dụ pipeline CI đơn giản

Ví dụ dưới đây minh họa ý tưởng với GitHub Actions và dbt. Đây không phải cấu hình dùng ngay cho mọi dự án; cần điều chỉnh phiên bản runtime, profile, target, secret và selector theo repository.

```yaml
name: BI model checks

on:
  pull_request:
    paths:
      - "models/**"
      - "tests/**"
      - "macros/**"
      - "dbt_project.yml"

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dbt adapter
        run: pip install dbt-bigquery

      - name: Install packages
        run: dbt deps

      - name: Parse project
        run: dbt parse

      - name: Build and test changed models
        run: dbt build --select state:modified+
```

Trong môi trường thật:

- Cấu hình authentication bằng secret hoặc workload identity.
- Không đưa credential production vào job chạy trên pull request chưa tin cậy.
- Lưu manifest của lần chạy tham chiếu vào đúng thư mục được truyền cho `--state`.
- Chạy test trên warehouse riêng hoặc schema tạm.
- Lưu log và kết quả test làm bằng chứng.
- Thêm bước KPI, security, performance và approval tùy rủi ro.

Pipeline chỉ nên triển khai production từ nhánh/release đã được bảo vệ và qua cổng phê duyệt tương ứng.

## 12. Smoke test sau triển khai và rollback

Kiểm tra trước triển khai không bảo đảm môi trường production sẽ hoạt động hoàn toàn giống môi trường test. Sau khi triển khai, cần smoke test để xác nhận artifact thực sự sẵn sàng.

### 12.1. Smoke test tối thiểu

- Nội dung mở được bằng tài khoản người dùng mục tiêu.
- Kết nối tới semantic model/data source thành công.
- KPI chính trả về giá trị không rỗng hoặc trạng thái hợp lệ.
- Bộ lọc ngày/khu vực hoạt động.
- RLS giới hạn đúng dữ liệu.
- Trường nhạy cảm không xuất hiện với người không có quyền.
- Trang/dashboard chính tải trong ngưỡng chấp nhận.
- Timestamp data-as-of phản ánh đúng batch.
- Subscription/alert quan trọng vẫn hoạt động nếu bị ảnh hưởng bởi thay đổi.

### 12.2. Rollback khi smoke test thất bại

1. Dừng thông báo phát hành rộng nếu có thể.
2. Ghi nhận lỗi, artifact version và thời điểm.
3. Khôi phục phiên bản trước hoặc chuyển traffic về bản ổn định.
4. Kiểm tra quyền và dữ liệu sau rollback.
5. Thông báo người dùng bị ảnh hưởng.
6. Phân tích nguyên nhân và bổ sung test để ngăn lỗi lặp.

Rollback không nhất thiết là xóa dữ liệu mới. Nếu migration đã thay đổi schema hoặc dữ liệu, cần có kế hoạch tương thích ngược hoặc phục hồi riêng được kiểm thử trước.

## 13. Bài tập thực hành

Một nhóm BI quản lý model fct_sales_order và dashboard Daily Sales. Dữ liệu đối chứng giả định:

| Order ID | Region | Status | Net Sales |
|---|---|---|---:|
| S-001 | North | Posted | 100 |
| S-002 | South | Posted | 80 |
| S-003 | North | Cancelled | 50 |
| S-004 | East | Posted | 120 |

Định nghĩa KPI: chỉ tính đơn Posted. Kết quả mong đợi là Net Sales 300 triệu VND, 3 đơn Posted; North 100, South 80, East 120.

Một pull request thay đổi quan hệ Region và measure Net Sales. Nhóm muốn triển khai sau khi pipeline tự động kiểm tra.

Tự giải trước khi xem đáp án:

1. Đề xuất thứ tự các kiểm tra nhanh và kiểm tra tốn thời gian.
2. Nêu test kiểm tra khóa và trường bắt buộc.
3. Viết truy vấn đối chiếu Net Sales và số đơn Posted.
4. Nêu vì sao cần kiểm tra theo Region ngoài tổng công ty.
5. Đề xuất test RLS cho North Manager và người không có entitlement.
6. Nêu điều kiện nào phải chặn pipeline ngay.
7. Nếu KPI regression PASS nhưng performance chậm hơn 40%, cần làm gì?
8. Nêu smoke tests cần chạy sau khi triển khai.
9. Giải thích vì sao secret scan phải chạy trước khi đóng gói artifact.
10. Nêu bằng chứng cần lưu cho một lần phát hành.

### Đáp án tự đối chiếu

1. Chạy source/secret validation và lint trước; sau đó parse/compile, build, data tests, KPI regression, security, performance/freshness; cuối cùng package và approval.
2. order_id không NULL và duy nhất ở grain order; region thuộc danh mục được duyệt; status thuộc tập giá trị hợp lệ.
3. Tổng Net Sales = 300 và số đơn Posted = 3 khi lọc status = Posted.
4. Sai lệch giữa khu vực có thể bù trừ và làm tổng chung vẫn đúng; kiểm tra theo Region phát hiện lỗi phân bổ.
5. North Manager chỉ thấy North; người không có entitlement không thấy hàng bảo vệ. Test phải chạy dưới danh tính/role người xem thực tế.
6. Sai KPI trọng yếu, RLS mở dữ liệu, secret bị lộ, build/test trọng yếu thất bại hoặc schema breaking chưa được duyệt.
7. So sánh baseline trong cùng điều kiện, xác định query/model gây chậm; nếu vượt ngưỡng đã phê duyệt thì chặn hoặc yêu cầu ngoại lệ có owner và thời hạn.
8. Mở dashboard, kiểm tra model connection, KPI, filter, RLS, field security, thời gian tải và data-as-of.
9. Secret bị commit có thể bị lộ trong repository, artifact hoặc log; phát hiện sớm giúp dừng trước khi chia sẻ/triển khai.
10. Commit/revision, người review, test log, kết quả đối soát, security test, artifact version/checksum, approval, thời điểm deploy và smoke test.

## 14. Checklist trước khi triển khai BI

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Source validation** | Cấu trúc, naming, metadata và secret scan đạt. |
| **Static checks** | SQL/LookML/DAX/config được parse hoặc validate theo công cụ phù hợp. |
| **Build** | Model và artifact build thành công trong môi trường test. |
| **Data quality** | Not null, unique, accepted values, relationship, range và freshness đạt. |
| **Reconciliation** | Tổng KPI và phân nhóm khớp bộ dữ liệu đối chứng. |
| **Semantic regression** | Measure, filter, grain và quan hệ không tạo sai lệch ngoài tolerance. |
| **Security** | RLS, field security, OLS, export và quyền người xem được kiểm tra. |
| **Performance** | Thời gian query/refresh và dung lượng trong ngưỡng. |
| **Dependencies** | Consumer và breaking changes đã được xác định. |
| **Artifact** | Đúng version, tham chiếu, môi trường, checksum và khả năng khôi phục. |
| **Approval** | Có phê duyệt phù hợp với mức độ trọng yếu. |
| **Deploy** | Chỉ triển khai artifact đã qua cổng kiểm soát. |
| **Smoke test** | Dashboard, KPI, filter, quyền và freshness đạt sau triển khai. |
| **Rollback** | Có phiên bản ổn định và phương án phục hồi được xác định. |
| **Audit trail** | Lưu commit, log, test result, approval và thời điểm triển khai. |

**Ghi nhớ:** Pipeline BI cần kiểm tra mã, dữ liệu, KPI, bảo mật, hiệu năng và artifact trước khi triển khai. Chạy các kiểm tra nhanh trước, kiểm tra phụ thuộc và hồi quy sau; chặn phát hành khi lỗi trọng yếu hoặc trạng thái kiểm tra không xác định. Sau khi triển khai, chạy smoke test và giữ phương án rollback. Mỗi lần phát hành cần có phiên bản, log và bằng chứng để truy vết.
