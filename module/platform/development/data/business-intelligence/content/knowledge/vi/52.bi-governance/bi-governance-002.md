# Xây dựng tiêu chuẩn phát triển, đặt tên và công bố nội dung BI

Trong **Business Intelligence (BI)**, một tổ chức có thể có hàng trăm dashboard, báo cáo, semantic model và nguồn dữ liệu. Nếu mỗi nhóm tự đặt tên, tự định nghĩa chỉ số và tự công bố nội dung, người dùng khó biết báo cáo nào là bản chính thức, số liệu nào đáng tin cậy và ai chịu trách nhiệm khi có sai lệch. Nội dung trùng lặp cũng làm tăng chi phí vận hành và tạo ra nhiều phiên bản KPI không nhất quán.

**Quản trị BI (BI Governance)** thiết lập quy tắc chung để phát triển, kiểm tra, đặt tên, mô tả, công bố và duy trì nội dung BI. Tiêu chuẩn tốt giúp người dùng tìm đúng nội dung, hiểu định nghĩa chỉ số, biết chủ sở hữu và nhận ra trạng thái chính thức của báo cáo.

Bài học thuộc chương **Quản trị BI** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là xây dựng tiêu chuẩn phát triển, đặt tên và công bố nội dung BI, bao gồm quy ước tên kỹ thuật và tên hiển thị, metadata bắt buộc, vai trò phê duyệt, môi trường phát triển, vòng đời nội dung, quản lý phiên bản và quy trình ngừng sử dụng.

Sau bài học, bạn có thể:

- Giải thích vì sao cần tiêu chuẩn quản trị nội dung BI.
- Thiết kế quy ước đặt tên nhất quán cho model, dataset, report, dashboard, KPI và trường dữ liệu.
- Phân biệt tên kỹ thuật, tên hiển thị và mã định danh ổn định.
- Xác định metadata, chủ sở hữu, phân loại dữ liệu và lineage cần công bố.
- Thiết lập vòng đời Draft, In Review, Certified/Published, Deprecated và Archived.
- Tổ chức quy trình phát triển, review, UAT, phê duyệt và phát hành.
- Quản lý phiên bản định nghĩa KPI và thay đổi nội dung.
- Áp dụng nguyên tắc tương ứng trong Power BI, Tableau, Looker và Looker Studio.
- Xây dựng checklist để phát hành và duy trì nội dung BI.

## 1. Vì sao cần tiêu chuẩn phát triển và công bố BI?

Khi không có quy tắc chung, các vấn đề thường xuất hiện:

- Nhiều báo cáo cùng tên nhưng dùng công thức hoặc phạm vi khác nhau.
- Người dùng không biết dashboard nào là bản chính thức.
- Một KPI được tính trong nhiều workbook/model mà không có định nghĩa chuẩn.
- Báo cáo không ghi chủ sở hữu, nguồn dữ liệu hoặc thời điểm cập nhật.
- Nhóm phát triển sửa trực tiếp nội dung đang được người dùng sử dụng.
- Báo cáo cũ vẫn xuất hiện trong tìm kiếm và tiếp tục được chia sẻ.
- Quyền truy cập và phân loại dữ liệu không được rà soát trước khi công bố.

Tiêu chuẩn BI giúp giải quyết các vấn đề đó bằng cách thống nhất:

1. **Cách tạo:** kiến trúc, môi trường, mẫu thiết kế, kiểm tra và review.
2. **Cách nhận diện:** tên, mã định danh, thư mục và nhãn nội dung.
3. **Cách mô tả:** định nghĩa KPI, nguồn, chủ sở hữu, độ mới và giới hạn.
4. **Cách phê duyệt:** người kiểm tra kỹ thuật, nghiệp vụ và quyền công bố.
5. **Cách phát hành:** phiên bản, lịch refresh, quyền truy cập và thông báo.
6. **Cách duy trì:** theo dõi sử dụng, xử lý thay đổi, deprecation và lưu trữ.

Quản trị không nhằm tạo thêm thủ tục cho mọi thay đổi nhỏ. Mức kiểm soát nên tương xứng với ảnh hưởng của nội dung: một dashboard thử nghiệm nội bộ có thể cần quy trình nhẹ hơn semantic model dùng cho báo cáo tài chính toàn công ty.

## 2. Phân biệt các loại nội dung BI

Trước khi đặt tên và công bố, cần xác định đang quản lý loại tài sản nào.

| Loại nội dung | Vai trò | Ví dụ |
|---|---|---|
| **Data source** | Kết nối tới nguồn dữ liệu. | Kết nối warehouse bán hàng. |
| **Dataset/Semantic model** | Chuẩn hóa dimension, measure, quan hệ và định nghĩa dùng chung. | Sales Semantic Model. |
| **Explore/Model** | Lớp khám phá dữ liệu và định nghĩa truy vấn. | Explore Sales trong Looker. |
| **Report** | Tập hợp bảng, biểu đồ và bộ lọc phục vụ một nhiệm vụ. | Báo cáo hiệu quả bán hàng. |
| **Dashboard** | Màn hình tổng quan, thường gồm nhiều KPI và biểu đồ. | Daily Sales Performance. |
| **KPI/Metric** | Chỉ số có định nghĩa, công thức, phạm vi và chủ sở hữu. | Net Sales, Gross Margin. |
| **Data product** | Tập hợp dữ liệu, định nghĩa, hợp đồng và cam kết phục vụ một nhóm người dùng. | Sales Analytics Data Product. |
| **Alert/Subscription** | Cơ chế gửi định kỳ hoặc cảnh báo theo điều kiện. | Cancellation Rate Alert. |

Một dashboard có thể dùng nhiều model; nhiều dashboard có thể dùng chung một semantic model. Nên quản trị từng loại nội dung ở đúng cấp để tránh sao chép logic KPI vào từng báo cáo.

## 3. Xây dựng quy ước đặt tên

Quy ước đặt tên cần giúp người dùng nhận ra **miền nghiệp vụ**, **chủ đề**, **loại tài sản** và **mục đích**. Tên nên ngắn, ổn định, dễ tìm và không phụ thuộc tên cá nhân tạo nội dung.

### 3.1. Ba lớp tên cần phân biệt

| Lớp tên | Dùng ở đâu | Ví dụ |
|---|---|---|
| **Mã định danh** | Catalog, metadata, API hoặc hệ thống quản trị. | `BI-SALES-DASH-001` |
| **Tên kỹ thuật** | Model, bảng, field, file và đối tượng trong code. | `rpt_sales_daily` |
| **Tên hiển thị** | Người dùng nhìn thấy trên dashboard/catalog. | `Doanh thu bán hàng hằng ngày` |

Mã định danh nên ổn định trong suốt vòng đời. Nếu đổi tên hiển thị để dễ hiểu hơn, không cần tạo mã mới trừ khi nội dung thực sự được thay thế bằng một tài sản khác.

### 3.2. Mẫu tên kỹ thuật

Một quy ước có thể dùng:

```text
<domain>_<subject>_<asset_type>_<grain_or_purpose>
```

Ví dụ:

| Loại | Tên kỹ thuật mẫu | Ý nghĩa |
|---|---|---|
| Semantic model | `sales_semantic_model` | Mô hình ngữ nghĩa bán hàng dùng chung. |
| Dataset | `sales_certified_dataset` | Dataset đã được xác nhận cho mục đích bán hàng. |
| Dashboard | `rpt_sales_daily` | Dashboard doanh thu theo ngày. |
| Report | `rpt_sales_by_region` | Báo cáo doanh thu theo khu vực. |
| KPI | `kpi_net_sales` | Chỉ số doanh thu thuần. |
| Dimension | `dim_region` | Dimension khu vực. |
| Fact | `fct_sales_order` | Bảng fact đơn hàng. |
| Aggregate | `agg_sales_month_region` | Bảng tổng hợp doanh thu theo tháng và khu vực. |
| Data source | `src_erp_sales` | Nguồn bán hàng từ ERP. |

Các prefix là quy ước minh họa, không phải chuẩn bắt buộc của mọi nền tảng. Chọn một bộ quy tắc, ghi thành tài liệu và áp dụng nhất quán.

### 3.3. Quy tắc cho tên kỹ thuật

- Dùng chữ thường và `snake_case` cho tên bảng, field và đối tượng trong code nếu nền tảng hỗ trợ.
- Dùng từ nghiệp vụ đã thống nhất; tránh viết tắt chỉ một nhóm hiểu.
- Không đưa tên cá nhân, email hoặc tên máy cá nhân vào tên tài sản.
- Tránh nhúng ngày tạo hoặc số phiên bản vào tên đối tượng nếu nền tảng đã có metadata/version history.
- Không dùng các tên mơ hồ như `final`, `final_new`, `test2`, `copy_of_dashboard`.
- Dùng hậu tố grain khi cần phân biệt, ví dụ `sales_daily`, `sales_month_region`.
- Không thay đổi tên kỹ thuật công khai tùy tiện vì có thể làm hỏng tham chiếu, API hoặc lịch phân phối.

### 3.4. Quy tắc cho tên hiển thị

Tên hiển thị nên:

- Nêu rõ chủ đề và phạm vi.
- Dùng thuật ngữ mà người dùng nghiệp vụ hiểu.
- Nêu kỳ dữ liệu hoặc đơn vị khi cần để tránh hiểu sai.
- Tránh nhồi tên nhóm, tên người tạo và mã nội bộ vào tiêu đề.

Ví dụ:

| Tên chưa rõ | Tên hiển thị đề xuất |
|---|---|
| `Sales Final` | Doanh thu bán hàng theo ngày |
| `Margin v2 new` | Biên lợi nhuận gộp theo khu vực |
| `Report 03` | Tình hình đơn hàng và tỷ lệ hủy |
| `Dashboard for boss` | Tổng quan hiệu quả kinh doanh |

### 3.5. Đặt tên KPI nhất quán

Mỗi KPI nên có:

- Mã ổn định, ví dụ `KPI-SALES-NET`.
- Tên hiển thị chuẩn, ví dụ `Doanh thu thuần (Net Sales)`.
- Định nghĩa và công thức.
- Đơn vị và quy tắc làm tròn.
- Grain, kỳ thời gian và phạm vi.
- Chủ sở hữu và phiên bản.

Không dùng cùng một tên “Doanh thu” cho hai phép tính khác nhau mà không phân biệt. Nếu có Gross Sales và Net Sales, tên phải thể hiện rõ hai khái niệm.

## 4. Chuẩn hóa cấu trúc thư mục và không gian làm việc

Tên tốt sẽ khó phát huy tác dụng nếu nội dung được đặt tùy tiện. Cần có cấu trúc project/workspace/folder theo miền nghiệp vụ và vòng đời.

### 4.1. Cấu trúc gợi ý

```text
BI/
  Sales/
    01_Development/
    02_UAT/
    03_Published/
    04_Archive/
  Finance/
    01_Development/
    02_UAT/
    03_Published/
    04_Archive/
  Shared_Semantic_Models/
  Certified_Data_Products/
```

Đây là cấu trúc logic. Tên và số lượng workspace/project thực tế phụ thuộc nền tảng, quyền quản trị và cách tổ chức triển khai.

### 4.2. Tách môi trường

| Môi trường | Mục đích | Quy tắc |
|---|---|---|
| **Development** | Xây dựng và thử nghiệm. | Có thể thay đổi thường xuyên; không coi là nguồn chính thức. |
| **UAT/Test** | Người dùng kiểm tra nghiệp vụ và quyền. | Dùng dữ liệu/credential phù hợp; ghi kết quả kiểm thử. |
| **Production/Published** | Nội dung chính thức cho người dùng. | Chỉ phát hành phiên bản đã được duyệt. |
| **Archive** | Lưu nội dung đã ngừng sử dụng. | Hạn chế truy cập; ghi lý do và tài sản thay thế nếu có. |

Không để người dùng cuối dùng dashboard trong Development làm nguồn ra quyết định chính thức. Nếu một tổ chức nhỏ không có môi trường riêng, cần quy trình review và quyền sửa được kiểm soát chặt hơn.

### 4.3. Tránh tạo nhiều bản sao

Khi cần một biến thể theo khu vực hoặc phòng ban, ưu tiên dùng:

- Bộ lọc và RLS đã được kiểm thử.
- Tham số hoặc cấu hình có kiểm soát.
- Một semantic model dùng chung.
- Các trang/section theo vai trò nếu cùng định nghĩa và cùng quyền.

Chỉ tạo bản sao riêng khi có khác biệt nghiệp vụ, quyền hoặc vòng đời thực sự. Nếu tạo bản sao, phải ghi rõ quan hệ với tài sản gốc và chủ sở hữu của từng bản.

## 5. Metadata bắt buộc cho nội dung BI

Metadata giúp người dùng hiểu nội dung, giúp quản trị viên vận hành và giúp nhóm khác tái sử dụng đúng tài sản.

### 5.1. Trường metadata đề xuất

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Asset ID | Mã định danh ổn định. | `BI-SALES-DASH-001` |
| Display Name | Tên người dùng nhìn thấy. | Doanh thu bán hàng hằng ngày |
| Description | Câu hỏi nghiệp vụ mà nội dung trả lời. | Theo dõi doanh thu và đơn hàng theo ngày/khu vực. |
| Domain | Miền nghiệp vụ. | Sales |
| Asset Type | Loại tài sản. | Dashboard |
| Owner | Người/nhóm chịu trách nhiệm. | Sales BI Owner |
| Business Owner | Người xác nhận ý nghĩa nghiệp vụ. | Sales Director |
| Data Owner | Chủ sở hữu nguồn dữ liệu. | Data Platform Owner |
| Source | Nguồn dữ liệu chính. | ERP Sales Mart |
| Refresh Cadence | Tần suất cập nhật. | Hằng ngày |
| Data As Of | Thời điểm dữ liệu bao phủ đến. | 2026-12-14 23:59 ICT |
| Classification | Mức phân loại dữ liệu. | Internal/Confidential |
| Certification Status | Trạng thái xác nhận. | Certified |
| KPI Definition Version | Phiên bản định nghĩa KPI. | 1.2 |
| Support Contact | Đầu mối hỗ trợ. | BI Service Desk |
| Last Reviewed | Lần rà soát gần nhất. | 2026-12-01 |
| Replacement Asset | Tài sản thay thế khi ngừng dùng. | `BI-SALES-DASH-004` |

Không phải mọi nền tảng đều có trường metadata tương ứng. Nếu thiếu chỗ lưu, có thể dùng catalog, data dictionary hoặc trang tài liệu được quản lý; phải có liên kết từ nội dung tới metadata.

### 5.2. Ví dụ metadata dạng YAML

```yaml
asset_id: BI-SALES-DASH-001
technical_name: rpt_sales_daily
display_name: Doanh thu bán hàng hằng ngày
domain: Sales
asset_type: Dashboard
description: Theo dõi doanh thu thuần và số đơn theo ngày, khu vực.
owner: Sales BI Owner
business_owner: Sales Director
data_owner: Data Platform Owner
source: ERP Sales Mart
refresh_cadence: Daily
classification: Internal
certification_status: Certified
kpi_versions:
  - KPI-SALES-NET: "1.2"
support_contact: BI Service Desk
reviewed_at: "2026-12-01"
```

Ví dụ chỉ minh họa cấu trúc metadata. Giá trị owner, classification, source và certification phải phản ánh trạng thái thật, không điền Certified trước khi hoàn tất quy trình xác nhận.

### 5.3. Mô tả phải trả lời được câu hỏi của người dùng

Một mô tả tốt cho biết:

- Báo cáo dùng để ra quyết định nào.
- Đối tượng người dùng chính.
- KPI trọng yếu và định nghĩa liên quan.
- Phạm vi dữ liệu và kỳ thời gian.
- Những gì không nằm trong phạm vi.
- Tần suất cập nhật và giới hạn đã biết.

Không dùng mô tả kiểu “Dashboard bán hàng” nếu nội dung có nhiều chỉ số và quy tắc dễ nhầm.

## 6. Chuẩn hóa định nghĩa KPI và semantic model

Governance hiệu quả cần chuẩn hóa định nghĩa ở lớp có thể tái sử dụng. Nếu mỗi dashboard tự tính Net Sales, tổ chức sẽ khó bảo đảm nhất quán.

### 6.1. KPI nên có từ điển dùng chung

Ví dụ từ điển KPI:

| KPI ID | Tên chuẩn | Công thức rút gọn | Đơn vị | Owner |
|---|---|---|---|---|
| KPI-SALES-GROSS | Gross Sales | Tổng giá trị bán trước giảm trừ | VND | Sales + Finance |
| KPI-SALES-NET | Net Sales | Gross Sales − Discounts − Returns | VND | Finance |
| KPI-ORDERS-COUNT | Orders | Số Order ID hợp lệ, duy nhất | Đơn | Sales Operations |
| KPI-SALES-CANCEL | Cancellation Rate | Cancelled Orders / Confirmed Orders | % | Sales Operations |
| KPI-MARGIN-GROSS | Gross Margin | (Net Sales − COGS) / Net Sales | % | Finance |

Định nghĩa đầy đủ cần nêu ngày gán kỳ, trạng thái được tính, cách xử lý hủy/hoàn trả, tiền tệ và quy tắc dữ liệu đến muộn.

### 6.2. Semantic model là điểm dùng chung

Một semantic model được quản trị tốt có thể cung cấp:

- Dimension dùng chung như Date, Region, Product và Customer.
- Measure chuẩn hóa như Net Sales và Gross Margin.
- Quan hệ và grain đã được kiểm tra.
- Quy tắc bảo mật và quyền truy cập.
- Mô tả trường, đơn vị, format và lineage.

Dashboard nên tiêu thụ measure chuẩn thay vì tự định nghĩa lại cùng KPI ở từng trang. Nếu một báo cáo cần công thức riêng, hãy đặt tên riêng và ghi rõ lý do khác biệt.

### 6.3. Không nhầm tên giống nhau với định nghĩa giống nhau

Hai measure cùng tên chỉ được coi là tương đương nếu có cùng:

- Công thức và quy tắc bao gồm/loại trừ.
- Grain và cách xử lý quan hệ.
- Ngày nghiệp vụ và kỳ thời gian.
- Đơn vị, tiền tệ và quy tắc quy đổi.
- Quy tắc hoàn trả, điều chỉnh và dữ liệu muộn.

Nếu khác một trong các yếu tố trên, cần phân biệt phiên bản hoặc tên hiển thị để tránh so sánh sai.

## 7. Thiết lập vòng đời nội dung BI

Mỗi tài sản BI cần có trạng thái rõ ràng. Trạng thái giúp người dùng biết nội dung đang thử nghiệm, đã được xác nhận hay sắp ngừng sử dụng.

### 7.1. Các trạng thái gợi ý

| Trạng thái | Ý nghĩa | Ai có thể thay đổi |
|---|---|---|
| **Draft** | Đang được tạo, chưa review. | Creator/BI Developer |
| **In Review** | Đang được kiểm tra kỹ thuật, dữ liệu hoặc nghiệp vụ. | Reviewer/Owner |
| **UAT** | Người dùng đang nghiệm thu. | UAT Tester/Business Owner |
| **Approved** | Các phê duyệt cần thiết đã hoàn tất. | Metric Owner/Approver |
| **Published** | Phiên bản chính thức đã được công bố. | Release Owner/Admin |
| **Certified** | Nội dung/dataset được tổ chức xác nhận theo tiêu chí chứng nhận. | Governance/Data Owner |
| **Deprecated** | Không khuyến nghị dùng nữa; có thông báo và tài sản thay thế nếu có. | Asset Owner/Governance |
| **Archived** | Đã ngừng hoạt động và lưu để tra cứu/kiểm toán theo chính sách. | Owner/Admin |

Approved, Published và Certified không đồng nghĩa:

- Approved nghĩa là các bên có thẩm quyền đã chấp thuận.
- Published nghĩa là nội dung đã được phát hành cho người dùng.
- Certified nghĩa là tài sản đạt tiêu chí chứng nhận chính thức của tổ chức/nền tảng.

Một dashboard có thể Published nhưng chưa Certified. Không gắn nhãn Certified chỉ vì báo cáo đang được sử dụng rộng rãi.

### 7.2. Vòng đời chuẩn

```mermaid
flowchart TD
  A[Draft] --> B[In Review]
  B --> C[UAT]
  C --> D[Approved]
  D --> E[Published]
  E --> F[Certified]
  E --> G[Deprecated]
  F --> G
  G --> H[Archived]
  C -->|Fail| A
  B -->|Changes required| A
```

Không phải mọi tài sản đều cần trạng thái Certified. Chỉ áp dụng chứng nhận cho những model, dataset hoặc báo cáo có tiêu chí và quy trình cụ thể.

### 7.3. Tiêu chí chứng nhận

Một dataset hoặc dashboard có thể cần đạt:

- Có owner và business owner được xác định.
- Có mô tả, nguồn và lineage.
- KPI trọng yếu có định nghĩa được phê duyệt.
- Đã kiểm tra chất lượng và đối soát.
- Quyền truy cập và phân loại dữ liệu được xác nhận.
- Có lịch refresh và chỉ báo độ mới.
- Có tài liệu sử dụng, giới hạn và đầu mối hỗ trợ.
- Có lịch rà soát và quy trình xử lý sự cố.

Chứng nhận cần có phạm vi. Ví dụ Certified Dataset không tự động chứng minh mọi dashboard xây trên dataset đó đều đúng hoặc phù hợp với mọi mục đích.

## 8. Quy trình phát triển, review và công bố

Một quy trình phát hành nên tạo được bằng chứng ở từng cổng kiểm soát.

### 8.1. Các bước phát hành

1. **Đăng ký yêu cầu:** ghi mục đích, người dùng, quyết định cần hỗ trợ và KPI liên quan.
2. **Kiểm tra trùng lặp:** tìm nội dung/model đã tồn tại để tái sử dụng.
3. **Thiết kế:** xác định grain, nguồn, metric, dimension, bảo mật và cấu trúc báo cáo.
4. **Phát triển:** tạo model/report trong môi trường Development theo quy ước.
5. **Review kỹ thuật:** kiểm tra SQL/LookML/DAX, quan hệ, hiệu năng, naming và metadata.
6. **Kiểm tra dữ liệu:** đối soát, kiểm tra ngoại lệ, freshness và lineage.
7. **Kiểm tra bảo mật:** thử role, RLS, trường nhạy cảm, export và quyền đối tượng.
8. **UAT:** người dùng và Metric Owner kiểm tra kịch bản nghiệp vụ.
9. **Phê duyệt:** ghi sign-off, lỗi còn mở và giới hạn được chấp nhận.
10. **Phát hành:** triển khai sang Production, gán owner, quyền, lịch refresh và nhãn trạng thái.
11. **Thông báo:** công bố liên kết, định nghĩa, thời điểm dữ liệu và hướng dẫn sử dụng.
12. **Theo dõi:** giám sát lỗi refresh, mức sử dụng, phản hồi và nhu cầu thay đổi.

### 8.2. Cổng kiểm soát trước khi Published

| Cổng | Điều kiện đạt | Bằng chứng |
|---|---|---|
| Design Review | Phạm vi, grain, nguồn và KPI được thống nhất. | Đặc tả và từ điển KPI. |
| Technical Review | Tên, model, quan hệ, truy vấn và hiệu năng đạt. | Review log và kết quả validation. |
| Data Quality | Đối soát và kiểm tra dữ liệu trọng yếu PASS. | Query/test result. |
| Security Review | Quyền và phân loại dữ liệu đúng. | Ma trận quyền và test user. |
| UAT | Kịch bản nghiệp vụ quan trọng PASS. | UAT log và sign-off. |
| Release Approval | Có owner, phiên bản, kế hoạch triển khai/rollback. | Release record. |

Không bỏ qua một cổng chỉ vì deadline. Nếu tổ chức cho phép phát hành có điều kiện, phải ghi rõ rủi ro, người chấp thuận, thời hạn khắc phục và giới hạn sử dụng.

### 8.3. Phân biệt người phát triển và người phê duyệt

Với KPI hoặc báo cáo ảnh hưởng đến quyết định trọng yếu, nên có người review độc lập với người tạo nội dung. Metric Owner xác nhận ý nghĩa nghiệp vụ; Data Owner xác nhận nguồn; BI Owner xác nhận triển khai; Release Owner chịu trách nhiệm công bố.

## 9. Quản lý phiên bản và thay đổi

Nội dung BI thay đổi theo nguồn, định nghĩa và nhu cầu người dùng. Cần phân biệt thay đổi kỹ thuật nhỏ với thay đổi có thể làm số liệu lịch sử khác đi.

### 9.1. Quy tắc phiên bản gợi ý

Có thể dùng quy tắc:

- **Major (2.0):** thay đổi định nghĩa KPI, grain, logic bao gồm/loại trừ hoặc cấu trúc làm ảnh hưởng đáng kể tới kết quả/consumer.
- **Minor (1.1):** thêm dimension, measure hoặc chức năng mới nhưng giữ tương thích và định nghĩa cũ.
- **Patch (1.0.1):** sửa lỗi hiển thị, mô tả hoặc lỗi kỹ thuật không đổi ý nghĩa KPI.

Đây là quy ước nội bộ gợi ý, không phải quy tắc bắt buộc của mọi nền tảng. Tổ chức có thể dùng semantic versioning hoặc cơ chế release riêng, nhưng phải ghi rõ thay đổi và ảnh hưởng.

### 9.2. Ví dụ thay đổi KPI

Phiên bản Net Sales 1.0 dùng:

```text
Net Sales = Gross Sales - Discounts - Returns
Reporting Date = Posting Date
```

Phiên bản 2.0 thay đổi ngày gán kỳ từ Posting Date sang Order Date. Đây là thay đổi lớn vì doanh thu có thể dịch chuyển giữa các tháng.

Trước khi công bố:

1. Ghi yêu cầu và lý do.
2. Tính tác động trên dữ liệu lịch sử.
3. Metric Owner và Data Owner phê duyệt.
4. Cập nhật từ điển KPI và tài liệu.
5. Tạo test cho giao dịch lệch ngày.
6. Chạy UAT và hồi quy.
7. Ghi ngày hiệu lực và cách so sánh với phiên bản cũ.
8. Thông báo người dùng và lưu snapshot nếu cần kiểm toán.

### 9.3. Release note

Mỗi lần phát hành nên ghi:

- Asset ID và phiên bản mới.
- Ngày giờ triển khai.
- Người thực hiện và người phê duyệt.
- Thay đổi chính.
- KPI/dataset/report bị ảnh hưởng.
- Ảnh hưởng tới số liệu lịch sử.
- Vấn đề đã biết.
- Kế hoạch rollback hoặc khôi phục.

Không ghi đè tài liệu định nghĩa cũ nếu cần giữ khả năng giải thích báo cáo đã công bố trước đó.

## 10. Công bố và giúp người dùng tìm đúng nội dung

Published không chỉ là chuyển một file sang workspace Production. Người dùng cần tìm được nội dung, nhận ra bản chính thức và hiểu cách sử dụng.

### 10.1. Trang catalog hoặc danh mục BI

Một catalog có thể hiển thị:

| Trường | Ví dụ |
|---|---|
| Tên | Doanh thu bán hàng hằng ngày |
| Asset ID | `BI-SALES-DASH-001` |
| Domain | Sales |
| Loại | Dashboard |
| Trạng thái | Published/Certified |
| Owner | Sales BI Owner |
| KPI chính | Net Sales, Orders, Cancellation Rate |
| Data as of | 2026-12-14 23:59 ICT |
| Refresh | Hằng ngày trước 07:00 |
| Link | Liên kết nội dung đã công bố |
| Hỗ trợ | BI Service Desk |

### 10.2. Trang đầu dashboard

Dashboard chính thức nên có:

- Tên và mục đích.
- Kỳ dữ liệu và thời điểm cập nhật.
- Link tới định nghĩa KPI.
- Chủ sở hữu hoặc đầu mối hỗ trợ.
- Nhãn Published/Certified nếu đã được duyệt.
- Ghi chú về giới hạn, nguồn và dữ liệu sơ bộ nếu có.

Không đưa thông tin nhạy cảm hoặc chi tiết quyền vào phần mô tả công khai cho người dùng không được phép.

### 10.3. Tránh nhiều bản chính thức

Chỉ nên có một tài sản được chỉ định là nguồn chính thức cho cùng mục đích và cùng định nghĩa. Nếu có nhiều góc nhìn, đặt tên theo câu hỏi khác nhau và liên kết về semantic model/KPI chuẩn.

Ví dụ:

- `Doanh thu bán hàng hằng ngày` – theo dõi vận hành ngày.
- `Phân tích doanh thu theo khu vực` – so sánh địa lý.
- `Đối soát doanh thu tài chính` – theo quy tắc ghi nhận tài chính.

Ba báo cáo có thể khác nhau có chủ đích, nhưng cần giải thích định nghĩa và phạm vi thay vì tạo các bản “final” không phân biệt.

## 11. Áp dụng tiêu chuẩn trong các nền tảng BI

Tên menu và chức năng thay đổi theo phiên bản, license và cấu hình quản trị. Các bước dưới đây là cách ánh xạ nguyên tắc quản trị vào từng nền tảng; cần kiểm tra khả năng đang bật trong tổ chức.

### 11.1. Power BI

- Dùng workspace theo môi trường hoặc miền nghiệp vụ; hạn chế quyền sửa Production.
- Quản lý report và semantic model như các tài sản riêng, ghi owner và mô tả.
- Dùng endorsement như **Promoted** hoặc **Certified** khi tổ chức có quy trình chứng nhận phù hợp.
- Dùng deployment pipelines hoặc quy trình triển khai được quản lý để chuyển nội dung giữa Development, Test và Production khi license/cấu hình hỗ trợ.
- Lưu định nghĩa KPI trong semantic model và tài liệu/catalog; tránh sao chép measure trong từng report.
- Kiểm tra quyền workspace, app, report, semantic model, export và RLS trước khi công bố.

Endorsement Certified cần tiêu chí và người có thẩm quyền. Không dùng nhãn Certified như nhãn trang trí hoặc chỉ vì report được nhiều người xem.

### 11.2. Tableau

- Tổ chức project theo domain và môi trường; thiết lập quyền ở project/workbook/view/data source.
- Dùng tên workbook, view và published data source theo quy ước chung.
- Quản lý mô tả, owner và refresh/extract schedule.
- Có thể dùng nội dung chứng nhận (certification) cho data source hoặc nội dung phù hợp theo khả năng site.
- Dùng môi trường Development/Test/Production hoặc project tương ứng và quy trình promote có kiểm soát.
- Kiểm tra quyền download, full data, underlying data và credential của published data source.

Không coi việc ẩn field hoặc đặt tên workbook là Official như một cơ chế chứng nhận. Trạng thái phải dựa trên review và bằng chứng.

### 11.3. Looker

- Quản lý LookML trong Git và dùng nhánh/phê duyệt thay đổi theo quy trình nhóm.
- Dùng model, view, Explore và field name có quy ước; mô tả dimension/measure để người dùng hiểu.
- Quản lý folder và quyền nội dung theo nhóm; phân biệt model set, permission set và quyền xem/sửa.
- Dùng validation và review trước khi merge/deploy LookML.
- Ghi owner, KPI definition, nguồn và trạng thái trong tài liệu/catalog.
- Dùng nội dung hoặc data certification nếu instance/tính năng tổ chức hỗ trợ; không giả định mọi instance có cùng cơ chế.

Ví dụ tên LookML:

```lookml
view: sales_order {
  sql_table_name: analytics.fct_sales_order ;;

  dimension: order_id {
    primary_key: yes
    type: string
    sql: ${TABLE}.order_id ;;
  }

  measure: net_sales {
    type: sum
    sql: ${TABLE}.net_sales ;;
    value_format_name: decimal_2
  }
}
```

Tên field kỹ thuật dùng `snake_case`; label hiển thị có thể là tiếng Việt dễ hiểu. Không đổi tên field đã được dashboard hoặc query phụ thuộc mà chưa đánh giá tác động.

### 11.4. Looker Studio

- Dùng quy ước tên report và data source nhất quán.
- Ghi mô tả, owner, nguồn, thời điểm cập nhật và phạm vi.
- Tổ chức thư mục chia sẻ theo domain và nhóm người dùng.
- Kiểm tra quyền report, data source, credential mode và quyền nguồn trước khi chia sẻ.
- Dùng catalog hoặc tài liệu bên ngoài để ghi trạng thái chứng nhận, owner và định nghĩa KPI nếu sản phẩm không cung cấp metadata governance đủ sâu.
- Quản lý bản sao và quyền chia sẻ; tránh để report thử nghiệm xuất hiện như nội dung chính thức.

Looker Studio và Looker là hai sản phẩm khác nhau. Không giả định cơ chế LookML, Git deployment hoặc certification của Looker có sẵn trong Looker Studio.

## 12. Ngừng sử dụng, thay thế và lưu trữ nội dung

Nội dung BI cũ có thể gây quyết định sai nếu vẫn xuất hiện trong tìm kiếm hoặc tiếp tục được gửi theo lịch.

### 12.1. Khi nào cần deprecate?

- Có dashboard mới thay thế.
- KPI hoặc nguồn dữ liệu đã thay đổi.
- Báo cáo không còn người dùng hoặc owner.
- Nội dung có lỗi không thể khắc phục hợp lý.
- Nguồn dữ liệu hoặc credential không còn được hỗ trợ.
- Nội dung vi phạm tiêu chuẩn bảo mật hoặc governance.

### 12.2. Quy trình deprecation

1. Owner đề xuất ngừng dùng và nêu lý do.
2. Xác định người dùng, subscription, alert và nội dung phụ thuộc.
3. Chọn tài sản thay thế hoặc ghi rõ không có thay thế.
4. Thông báo trước ngày ngừng sử dụng.
5. Gắn nhãn Deprecated và hướng người dùng tới nội dung thay thế.
6. Tắt lịch gửi/alert cũ sau khi xác nhận không còn nhu cầu.
7. Lưu trữ theo chính sách retention và kiểm toán.
8. Thu hồi quyền hoặc xóa theo quy trình được duyệt.

### 12.3. Không xóa ngay khi có báo cáo thay thế

Một báo cáo cũ có thể cần được giữ để tái tạo số liệu đã công bố hoặc phục vụ kiểm toán. Cần xác định thời hạn lưu trữ, người có quyền truy cập và cách ngăn người dùng nhầm nó với phiên bản hiện hành.

## 13. Bài tập thực hành

Một nhóm BI chuẩn bị công bố nội dung bán hàng. Các tài sản giả định:

- Semantic model: dữ liệu đơn hàng, khu vực, sản phẩm và measure Net Sales.
- Dashboard: doanh thu bán hàng theo ngày.
- Report: phân tích doanh thu theo khu vực.
- KPI: Net Sales, Orders và Cancellation Rate.

Nhóm hiện có ba dashboard tên `Sales Final`, `Sales Final New` và `Sales v2`. Không có mô tả, owner hoặc thông tin kỳ cập nhật. Một measure Net Sales được tính khác nhau trong hai dashboard.

Tự giải trước khi xem đáp án:

1. Đề xuất tên kỹ thuật và tên hiển thị cho semantic model, dashboard và report.
2. Đề xuất mã Asset ID cho dashboard.
3. Nêu metadata tối thiểu cần bổ sung.
4. Xác định cách xử lý ba dashboard trùng/khó phân biệt.
5. Đề xuất quy trình từ Development đến Published.
6. Xác định ai cần xác nhận định nghĩa Net Sales.
7. Phân loại thay đổi nếu Net Sales chuyển ngày gán kỳ từ Posting Date sang Order Date.
8. Nêu điều kiện để dashboard được gắn nhãn Certified.
9. Đề xuất cách thông báo và ngừng sử dụng dashboard cũ.
10. Nêu cách áp dụng quy tắc tương ứng trong Power BI, Tableau hoặc Looker.

### Đáp án tự đối chiếu

1. Ví dụ: `sales_semantic_model` – Mô hình dữ liệu bán hàng; `rpt_sales_daily` – Doanh thu bán hàng hằng ngày; `rpt_sales_by_region` – Phân tích doanh thu theo khu vực.
2. Ví dụ: `BI-SALES-DASH-001`.
3. Có display name, description, domain, asset type, owner, business owner, data owner, source, refresh cadence, data as of, classification, KPI version và support contact.
4. Tìm owner và người dùng của từng bản; xác định bản chuẩn; hợp nhất nếu cùng mục đích, hoặc đổi tên/mô tả nếu phục vụ câu hỏi khác; đánh dấu bản thừa Deprecated rồi archive theo chính sách.
5. Đăng ký yêu cầu, kiểm tra trùng, thiết kế, phát triển, review kỹ thuật/dữ liệu/bảo mật, UAT, phê duyệt, triển khai Production, thông báo và theo dõi.
6. Metric Owner xác nhận công thức và kỳ; Data Owner xác nhận nguồn và quy tắc dữ liệu; BI Owner xác nhận triển khai.
7. Đây là thay đổi có thể ảnh hưởng số liệu giữa kỳ, nên tăng major version theo quy ước ví dụ, đánh giá lịch sử, phê duyệt và chạy UAT/hồi quy.
8. Có owner, định nghĩa và lineage, chất lượng/đối soát đạt, quyền đúng, lịch refresh, tài liệu và phê duyệt theo tiêu chí chứng nhận.
9. Thông báo trước, gắn nhãn Deprecated, dẫn tới tài sản thay thế, tắt subscription/alert cũ, lưu trữ theo retention.
10. Power BI dùng workspace/endorsement/deployment pipeline khi hỗ trợ; Tableau dùng project, published data source và certification; Looker dùng LookML/Git/review/validation; Looker Studio dùng report/data source, folder, quyền và catalog quản trị.

## 14. Checklist trước khi công bố nội dung BI

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Mục đích** | Nội dung trả lời một câu hỏi nghiệp vụ rõ ràng và có nhóm người dùng xác định. |
| **Tái sử dụng** | Đã tìm nội dung/model hiện có trước khi tạo mới. |
| **Naming** | Có Asset ID, tên kỹ thuật và tên hiển thị theo quy ước. |
| **Metadata** | Có mô tả, domain, loại tài sản, owner, source, refresh và support contact. |
| **KPI** | Có mã, định nghĩa, công thức, grain, đơn vị, kỳ và version. |
| **Semantic model** | Measure/dimension chuẩn được tái sử dụng, không sao chép logic tùy tiện. |
| **Môi trường** | Đã qua Development, review và UAT trước Production. |
| **Chất lượng** | Đối soát và kiểm tra dữ liệu trọng yếu PASS. |
| **Bảo mật** | Phân loại, quyền, export và chia sẻ được kiểm tra. |
| **Phê duyệt** | Metric Owner, Data Owner và Release Owner đã xác nhận phần việc của mình. |
| **Published** | Có phiên bản, thời điểm phát hành, link chính thức và hướng dẫn. |
| **Certification** | Chỉ gắn nhãn khi đạt tiêu chí và có người chứng nhận. |
| **Giám sát** | Có lịch refresh, data-as-of, owner và đầu mối xử lý sự cố. |
| **Thay đổi** | Có version, release note, đánh giá tác động và rollback. |
| **Vòng đời** | Có lịch review, deprecation, tài sản thay thế và retention. |

**Ghi nhớ:** Tiêu chuẩn BI cần thống nhất cách phát triển, đặt tên, mô tả, phê duyệt, công bố và duy trì tài sản. Dùng mã định danh ổn định, tên kỹ thuật dễ quản lý và tên hiển thị dễ hiểu; lưu metadata và chủ sở hữu; chuẩn hóa KPI trong semantic model; tách Development, UAT và Production; chỉ công bố sau review và sign-off. Published, Approved và Certified là các trạng thái khác nhau. Khi nội dung lỗi thời, deprecate có thông báo và giữ dấu vết thay vì để nhiều bản “final” tiếp tục được sử dụng.
