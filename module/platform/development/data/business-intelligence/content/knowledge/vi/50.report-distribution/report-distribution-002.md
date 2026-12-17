# Thiết lập thư mục, workspace và danh mục nội dung có thể tìm kiếm

Một tổ chức có thể có hàng trăm báo cáo nhưng người dùng vẫn không tìm được báo cáo đúng. Tên file không rõ nghĩa, dashboard trùng lặp, workspace dùng chung quá rộng, quyền truy cập cấp tùy tiện và thiếu mô tả khiến người dùng phải hỏi đồng nghiệp hoặc tự tạo lại nội dung. Khi đó, vấn đề không chỉ nằm ở công cụ BI mà còn ở cách tổ chức và phân phối nội dung.

Một hệ thống phân phối báo cáo tốt cần ba lớp phối hợp: **workspace** xác định nơi cộng tác và phạm vi quản trị; **thư mục** giúp sắp xếp nội dung để người dùng điều hướng; **danh mục nội dung (content catalog)** lưu metadata để tìm kiếm, đánh giá và tái sử dụng tài sản dữ liệu. Ba lớp này có liên quan nhưng không thay thế nhau. Một báo cáo nằm trong thư mục đúng vẫn khó tìm nếu thiếu metadata; một catalog tốt cũng không tự cấp quyền truy cập dữ liệu.

Bài học thuộc chương **Phân phối báo cáo** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn thiết kế cấu trúc workspace và thư mục, quy ước đặt tên, quản lý quyền, xây dựng catalog có thể tìm kiếm và vận hành vòng đời nội dung trên Power BI, Tableau, Looker, Looker Studio, Excel hoặc Google Sheets.

Sau khi hoàn thành, người học có thể:

1. Phân biệt workspace, thư mục và content catalog.
2. Chọn cấu trúc tổ chức nội dung theo domain, nhóm người dùng và vòng đời.
3. Thiết kế quyền truy cập theo vai trò và nhóm, tuân thủ nguyên tắc least privilege.
4. Đặt tên report, dashboard, semantic model và data source nhất quán.
5. Xây dựng metadata đủ để người dùng tìm và đánh giá nội dung.
6. Thiết kế từ khóa, synonym, tag và bộ lọc catalog.
7. Phân biệt nơi lưu nội dung với nơi lưu dữ liệu nguồn.
8. Thiết lập quy trình tạo, duyệt, phát hành, rà soát và lưu trữ báo cáo.

## 1. Ba lớp tổ chức nội dung

### 1.1. Workspace: nơi cộng tác và quản trị

Workspace là không gian làm việc chứa hoặc quản lý các tài sản BI, người tham gia và quyền truy cập. Tùy nền tảng, workspace có thể là ranh giới cộng tác, triển khai, quản trị hoặc chia sẻ ứng dụng.

Ví dụ:

- Nhóm BI phát triển báo cáo trong workspace phát triển.
- Nhóm nghiệp vụ kiểm thử trong workspace UAT.
- Nội dung đã duyệt được phát hành trong workspace sản xuất.
- Nhóm Finance có workspace hoặc project riêng với thành viên được kiểm soát.

Workspace trả lời câu hỏi: **Ai được cộng tác, quản lý hoặc phát hành nội dung trong không gian này?**

### 1.2. Thư mục: cách sắp xếp để điều hướng

Thư mục (folder) là cấu trúc phân cấp hoặc nhóm nội dung để người dùng tìm theo chủ đề, đơn vị, dự án hoặc mục đích.

Ví dụ:

- Doanh thu.
- Biên lợi nhuận.
- Khách hàng.
- Vận hành.
- Chất lượng dữ liệu.

Thư mục trả lời câu hỏi: **Người dùng nên đi đâu để tìm nội dung liên quan?**

Không tạo quá nhiều tầng thư mục. Nếu người dùng phải mở qua sáu hoặc bảy tầng mới tới dashboard, cấu trúc đã quá sâu. Dùng tên thư mục ngắn, có nghĩa nghiệp vụ và ổn định theo thời gian.

### 1.3. Content catalog: chỉ mục metadata để tìm kiếm

Content catalog là danh mục mô tả các tài sản BI, có thể bao gồm:

- Report và dashboard.
- Semantic model, dataset hoặc Explore.
- Data source và bảng dữ liệu được công bố.
- Workbook Excel hoặc Google Sheets.
- KPI, metric và định nghĩa nghiệp vụ.
- Tài liệu hướng dẫn, chủ sở hữu và lịch cập nhật.

Catalog trả lời câu hỏi: **Nội dung này là gì, dùng để làm gì, ai chịu trách nhiệm, lấy dữ liệu từ đâu và có đáng tin cậy không?**

Catalog có thể là tính năng sẵn có của nền tảng, một danh mục nội bộ trong wiki, một bảng metadata có kiểm soát hoặc một hệ thống data catalog chuyên dụng. Không cần một sản phẩm riêng mới có thể bắt đầu; điều quan trọng là metadata có cấu trúc, có người quản lý và được cập nhật.

### 1.4. Mối quan hệ giữa ba lớp

~~~mermaid
flowchart TD
    W["Workspace<br/>Cộng tác và quản trị"] --> F["Thư mục / Project / Space<br/>Điều hướng nội dung"]
    F --> A["Tài sản BI<br/>Report, dashboard, model, workbook"]
    A --> C["Content catalog<br/>Metadata, owner, mô tả, tag, trạng thái"]
    C --> S["Tìm kiếm và khám phá<br/>Từ khóa, bộ lọc, đề xuất"]
    W --> P["Quyền truy cập<br/>Nhóm, vai trò, chính sách"]
    P --> A
~~~

Workspace, folder và catalog cùng hỗ trợ phân phối nhưng mỗi lớp có trách nhiệm riêng. Không dùng tên thư mục làm metadata duy nhất, cũng không coi một dòng catalog là quyền truy cập tài sản.

## 2. Xác định loại tài sản cần quản lý

### 2.1. Phân biệt nội dung với dữ liệu

| Loại tài sản | Ví dụ | Vai trò |
|---|---|---|
| Report/dashboard | Doanh thu theo tháng | Trình bày và tương tác với kết quả |
| Semantic model/dataset | Sales Model | Định nghĩa quan hệ, measure và business logic |
| Data source | BigQuery view, published data source | Kết nối tới dữ liệu |
| Workbook | Excel, Google Sheets | Phân tích hoặc báo cáo dạng bảng tính |
| Metric/KPI | Net Sales, Churn Rate | Định nghĩa chỉ số dùng chung |
| Tài liệu | Data dictionary, hướng dẫn sử dụng | Giải thích cách hiểu và sử dụng |
| Data product | Bộ dữ liệu doanh thu được quản trị | Tài sản dữ liệu có owner, SLA và hợp đồng sử dụng |

Một dashboard có thể phụ thuộc vào nhiều semantic model và data source. Catalog nên ghi nhận quan hệ phụ thuộc quan trọng để khi một nguồn thay đổi, người quản trị biết nội dung nào có thể bị ảnh hưởng.

### 2.2. Chọn tài sản nào cần đưa vào catalog

Nên ưu tiên nội dung:

- Được nhiều người hoặc nhiều phòng ban sử dụng.
- Có KPI quan trọng cho quyết định kinh doanh.
- Được chứng nhận hoặc công bố chính thức.
- Có dữ liệu nhạy cảm hoặc yêu cầu phân quyền.
- Là nguồn dùng chung cho nhiều báo cáo.
- Có lịch refresh hoặc SLA cần theo dõi.

Không nhất thiết lập hồ sơ chi tiết cho mọi file cá nhân hoặc bản nháp thử nghiệm. Tuy nhiên, nội dung được phát hành chính thức phải có metadata tối thiểu.

### 2.3. Xác định tài sản chuẩn và bản sao

Nếu có năm dashboard cùng báo cáo doanh thu, người dùng không biết dashboard nào là chuẩn. Hãy chỉ định một tài sản chính thức, mô tả các biến thể và liên kết tới tài sản chuẩn.

Ví dụ:

- Sales Executive Dashboard: bản chuẩn toàn công ty.
- Sales North Detail: báo cáo chi tiết dành cho khu vực North.
- Sales Sandbox: bản thử nghiệm, không dùng làm số liệu chính thức.

Đặt trạng thái rõ ràng để tránh người dùng lấy nhầm bản thử nghiệm làm báo cáo điều hành.

## 3. Thiết kế workspace theo phạm vi quản trị

### 3.1. Tách môi trường phát triển, kiểm thử và sản xuất

Một mẫu tổ chức phổ biến:

~~~text
BI - Development
  Finance
  Sales
  Operations
  Customer

BI - UAT
  Finance
  Sales
  Operations
  Customer

BI - Production
  Finance
  Sales
  Operations
  Customer
~~~

- Development: nơi BI developer tạo và thử nghiệm.
- UAT: nơi người dùng nghiệp vụ xác nhận số liệu, filter và trải nghiệm.
- Production: nơi phát hành nội dung đã được duyệt.

Tên workspace thực tế phụ thuộc nền tảng. Một số công cụ dùng project, site, environment hoặc deployment pipeline thay cho workspace riêng. Điều quan trọng là phân biệt nội dung đang phát triển với nội dung người dùng được phép dùng để ra quyết định.

### 3.2. Khi nào tách workspace theo domain?

Có thể tách Finance, Sales và Operations thành workspace riêng khi:

- Chủ sở hữu nội dung khác nhau.
- Quyền truy cập và mức độ nhạy cảm khác nhau.
- Lịch phát hành hoặc quản trị khác nhau.
- Nhóm có trách nhiệm vận hành độc lập.

Không tách workspace chỉ vì mỗi phòng ban muốn một tên riêng nếu việc đó làm tăng gánh nặng quản trị, sao chép model và phân tán nội dung dùng chung.

### 3.3. Không dùng workspace làm ranh giới duy nhất cho dữ liệu

Quyền thành viên workspace thường quyết định ai được tạo, sửa hoặc xem nội dung trong không gian đó. Quyền này không nhất thiết thay thế quyền đọc database, quyền truy cập semantic model hoặc row-level security.

Một người có quyền xem dashboard có thể không có quyền mở trực tiếp nguồn dữ liệu; ngược lại, người có quyền database không tự động được quyền chỉnh sửa dashboard.

Cần xác định rõ các lớp quyền:

1. Quyền vào workspace/project/site.
2. Quyền xem hoặc sửa folder và tài sản.
3. Quyền sử dụng semantic model hoặc data source.
4. Quyền truy cập dữ liệu ở nguồn.
5. Row-level hoặc column-level security nếu có.

### 3.4. Vai trò workspace

Có thể định nghĩa vai trò vận hành như sau:

| Vai trò | Trách nhiệm | Quyền thường cần |
|---|---|---|
| Workspace Admin | Cấu hình, thành viên, chính sách và vận hành | Quản trị workspace |
| Content Owner | Chịu trách nhiệm nội dung và định nghĩa KPI | Sửa hoặc quản lý tài sản được giao |
| BI Developer | Phát triển model, report và dashboard | Tạo/sửa trong Development |
| Reviewer/Approver | Kiểm tra nội dung trước phát hành | Xem và phê duyệt theo quy trình |
| Consumer | Sử dụng báo cáo | Chỉ xem nội dung được cấp |
| Data Steward | Quản lý metadata, glossary và chất lượng | Sửa metadata/catalog |

Tên role và quyền cụ thể phải ánh xạ theo khả năng thực tế của từng nền tảng. Tránh cấp quyền Admin cho tất cả BI developer hoặc toàn bộ nhân viên.

## 4. Thiết kế cấu trúc thư mục

### 4.1. Cấu trúc theo domain và chủ đề

Ví dụ thư mục ở môi trường Production:

~~~text
BI - Production
  00 - Governance
    KPI Dictionary
    Certified Data Sources
    Usage Guide
  10 - Finance
    Revenue
    Margin
    Budget vs Actual
  20 - Sales
    Pipeline
    Orders
    Customer Performance
  30 - Operations
    Inventory
    Fulfillment
    Service Level
  40 - Customer
    Acquisition
    Retention
    Support
  90 - Archive
~~~

Các tiền tố số giúp sắp xếp ổn định ở những nền tảng hiển thị tên theo thứ tự chữ cái. Có thể bỏ tiền tố nếu nền tảng hỗ trợ thứ tự tùy chỉnh.

### 4.2. Chọn một trục phân cấp chính

Có ba cách phổ biến:

- Theo domain: Finance, Sales, Operations.
- Theo đối tượng sử dụng: Executive, Manager, Analyst.
- Theo chủ đề hoặc quy trình: Revenue, Inventory, Customer Retention.

Chọn một trục chính để người dùng dự đoán được vị trí. Dùng tag và metadata cho các chiều còn lại. Nếu cùng một dashboard được sao chép vào ba thư mục chỉ để phục vụ ba nhóm người dùng, việc cập nhật sẽ khó kiểm soát. Hãy ưu tiên một tài sản chuẩn và cấp quyền/audience phù hợp nếu nền tảng hỗ trợ.

### 4.3. Hạn chế thư mục theo dự án ngắn hạn

Thư mục theo tên dự án có thể hữu ích trong thời gian triển khai. Sau khi dự án kết thúc, nội dung cần được chuyển về domain sở hữu lâu dài hoặc lưu trữ theo chính sách.

Không để các thư mục như New, Final, Final2, Old, Misc hoặc Temp trở thành cấu trúc chính. Những tên này không cho biết nội dung thuộc nghiệp vụ nào hay ai chịu trách nhiệm.

### 4.4. Quy tắc đặt tên thư mục

Tên thư mục nên:

- Dùng từ ngữ nghiệp vụ phổ biến.
- Ngắn và dễ hiểu.
- Không phụ thuộc tên cá nhân.
- Có cùng quy tắc viết hoa và ngôn ngữ.
- Tránh viết tắt chỉ một nhóm nhỏ hiểu.
- Ổn định khi tổ chức thay đổi nhân sự.

Ví dụ tốt: Doanh thu, Biên lợi nhuận, Hiệu quả bán hàng.

Ví dụ khó tìm: Team A, Report mới, Bản của Minh, Other.

## 5. Quy ước đặt tên tài sản BI

### 5.1. Mẫu tên report/dashboard

Một quy ước có thể dùng:

~~~text
[Domain] - [Chủ đề] - [Mục đích hoặc KPI]
~~~

Ví dụ:

- Sales - Doanh thu - Tổng quan điều hành.
- Finance - Ngân sách - Thực tế so với kế hoạch.
- Operations - Giao hàng - Đúng hạn và trễ hạn.
- Customer - Giữ chân - Cohort theo tháng.

Nếu cần phân biệt phạm vi, thêm hậu tố có ý nghĩa như Toàn công ty, Khu vực hoặc Nội bộ. Không thêm ngày tạo vào tên dashboard lâu dài nếu thời gian đã được thể hiện trong filter hoặc dữ liệu.

### 5.2. Tên semantic model và data source

Tên model nên thể hiện domain và grain:

- Sales Model - Order Line.
- Finance Model - General Ledger Entry.
- Inventory Model - Daily Snapshot.
- Customer Model - Customer Profile.

Tên data source nên cho biết nguồn hoặc mục đích:

- BigQuery - Sales Curated.
- Sheets - Monthly Targets.
- CRM - Opportunity Export.

Tránh tên chung như Data1, New Dataset hoặc Copy of Report.

### 5.3. Phiên bản và trạng thái

Không tạo phiên bản bằng cách nối liên tục V2, V3, V4 vào tên dashboard đang được sử dụng. Dùng version control hoặc lịch sử thay đổi nếu nền tảng hỗ trợ.

Chỉ đưa version vào tên khi người dùng cần phân biệt hợp đồng dữ liệu hoặc phiên bản sản phẩm có ý nghĩa, ví dụ Sales Semantic Model v2.

Trạng thái như Draft, In Review, Certified, Deprecated nên được quản lý bằng metadata hoặc nhãn rõ ràng, không dựa hoàn toàn vào tên file.

## 6. Thiết kế metadata cho content catalog

### 6.1. Trường metadata tối thiểu

Một bản ghi catalog nên có:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| Asset ID | Định danh ổn định | BI-SALES-001 |
| Title | Tên dễ hiểu | Sales - Doanh thu - Tổng quan điều hành |
| Description | Nội dung và mục đích | Theo dõi Net Sales theo tháng và khu vực |
| Asset Type | Loại tài sản | Dashboard |
| Domain | Lĩnh vực nghiệp vụ | Sales |
| Owner | Người chịu trách nhiệm | Sales Analytics Lead |
| Steward | Người quản lý metadata/chất lượng | BI Data Steward |
| Workspace | Nơi lưu nội dung | BI - Production |
| Folder/Project | Vị trí điều hướng | Sales / Revenue |
| Status | Trạng thái sử dụng | Certified |
| Audience | Nhóm người dùng | Executive, Sales Manager |
| Source | Nguồn dữ liệu chính | Curated Sales View |
| Grain | Cấp dữ liệu | Một dòng mỗi order line |
| Refresh | Tần suất cập nhật | Hằng ngày lúc 06:00 |
| Last Successful Refresh | Lần cập nhật thành công gần nhất | 2026-12-14 06:05 |
| Sensitivity | Phân loại dữ liệu | Internal |
| Tags | Chủ đề tìm kiếm | revenue, sales, monthly |
| Keywords/Synonyms | Từ khóa đồng nghĩa | doanh thu, sales, net sales |
| Certification | Mức độ xác nhận | Certified by BI |
| Last Reviewed | Ngày rà soát metadata | 2026-12-01 |
| Canonical Link | Đường dẫn chính thức | URL của dashboard |

Các trường ngày giờ ở đây chỉ minh họa định dạng. Catalog thật cần lấy timestamp từ hệ thống vận hành và quy định timezone thống nhất.

### 6.2. Metadata bắt buộc và metadata tùy chọn

Đối với tài sản Production, tối thiểu nên có:

- Asset ID hoặc đường dẫn ổn định.
- Title và Description.
- Owner.
- Domain và Asset Type.
- Workspace/Folder.
- Status.
- Audience và Sensitivity.
- Source hoặc model phụ thuộc.
- Refresh cadence nếu nội dung dùng dữ liệu cập nhật định kỳ.
- Canonical Link.

Các trường nâng cao như lineage, certification evidence, query owner, SLA, usage statistics và data quality score có thể bổ sung theo mức độ quan trọng.

### 6.3. Ví dụ bản ghi catalog

~~~yaml
asset_id: BI-SALES-001
title: "Sales - Doanh thu - Tổng quan điều hành"
description: "Theo dõi Net Sales theo tháng, khu vực và nhóm sản phẩm."
asset_type: dashboard
domain: sales
owner: "Sales Analytics Lead"
steward: "BI Data Steward"
workspace: "BI - Production"
folder: "Sales/Revenue"
status: certified
audience:
  - executive
  - sales_manager
source:
  - "Curated Sales View"
grain: "Một dòng cho mỗi order line"
refresh:
  cadence: daily
  expected_time: "06:00"
sensitivity: internal
tags:
  - revenue
  - sales
  - monthly
keywords:
  - doanh thu
  - net sales
  - bán hàng
certification: "BI reviewed"
last_reviewed: "2026-12-01"
canonical_link: "https://bi.example.com/reports/sales-overview"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của một sản phẩm catalog cụ thể. Không dùng URL giả trong catalog thật; thay bằng đường dẫn đã được xác minh.

### 6.4. Metadata phải có người sở hữu

Catalog nhanh chóng lỗi thời nếu owner, refresh hoặc đường dẫn không được cập nhật. Mỗi tài sản quan trọng cần:

- Content Owner chịu trách nhiệm nội dung và mục đích sử dụng.
- Data Steward hoặc Catalog Steward chịu trách nhiệm metadata và phân loại.
- Platform Admin chịu trách nhiệm vận hành, quyền và tính sẵn sàng nền tảng.

Một người có thể kiêm nhiều vai trò ở nhóm nhỏ, nhưng trách nhiệm phải được ghi rõ.

## 7. Làm cho nội dung có thể tìm kiếm

### 7.1. Dùng từ khóa theo ngôn ngữ người dùng

Người dùng có thể tìm một chỉ số bằng nhiều cách gọi:

- Doanh thu.
- Net Sales.
- Sales Revenue.
- Giá trị bán hàng.
- Doanh số thuần.

Catalog nên lưu từ khóa chính và từ đồng nghĩa (synonyms) để một truy vấn tìm kiếm có thể trả về tài sản phù hợp.

Đừng chỉ dùng từ viết tắt của nhóm BI. Nếu người dùng nghiệp vụ tìm “đơn giao trễ”, tài sản được gắn tag “OTIF” nhưng không có mô tả hoặc synonym tương ứng có thể không xuất hiện trong kết quả họ mong đợi.

### 7.2. Tag có kiểm soát

Tag nên lấy từ một bộ từ vựng được quản lý:

- Domain: sales, finance, operations, customer.
- Subject: revenue, margin, pipeline, retention.
- Audience: executive, manager, analyst.
- Status: certified, draft, deprecated.
- Sensitivity: public, internal, confidential, restricted.
- Cadence: daily, weekly, monthly, real-time.

Tránh để mỗi người tự tạo tag theo ý thích, ví dụ Sales, sales-data, Sale, sale_report và salesreport cùng biểu thị một chủ đề. Dùng danh sách chuẩn và có người duyệt tag mới.

### 7.3. Bộ lọc tìm kiếm hữu ích

Một catalog có thể hỗ trợ lọc theo:

- Domain hoặc phòng ban.
- Asset Type.
- Owner.
- Status/certification.
- Audience.
- Sensitivity.
- Refresh cadence.
- Source system.
- Last reviewed hoặc ngày cập nhật.

Không hiển thị tài sản mà người tìm không có quyền mở nếu catalog có thể kiểm tra quyền. Nếu catalog không tích hợp quyền nền tảng, phải ghi rõ quyền xem nội dung được kiểm tra ở bước mở link.

### 7.4. Ví dụ hành trình tìm kiếm

Người quản lý cần xem doanh thu thuần theo tháng:

1. Nhập từ khóa “doanh thu” hoặc “net sales”.
2. Lọc Domain = Sales.
3. Lọc Asset Type = Dashboard.
4. Chọn Status = Certified.
5. Xem Description, Owner, Refresh và Grain.
6. Mở canonical link.
7. Nếu cần giải thích KPI, mở liên kết tới metric definition.

Người dùng không nên phải mở nhiều dashboard mới biết dashboard nào là chuẩn.

## 8. Trạng thái, chứng nhận và vòng đời nội dung

### 8.1. Các trạng thái gợi ý

| Trạng thái | Ý nghĩa | Đối tượng nên dùng |
|---|---|---|
| Draft | Đang phát triển, chưa duyệt | Developer và nhóm dự án |
| In Review | Đang chờ nghiệp vụ hoặc BI kiểm tra | Reviewer/Approver |
| Certified | Đã qua kiểm tra và được công bố là nguồn tin cậy | Người dùng được cấp quyền |
| Published | Đã phát hành cho audience xác định | Nhóm người dùng mục tiêu |
| Deprecated | Đang được thay thế, không khuyến khích dùng mới | Người đang dùng nội dung cũ |
| Archived | Đã ngừng sử dụng, giữ để tra cứu theo chính sách | Người có quyền lưu trữ |

Certified và Published không nhất thiết là một trạng thái. Certified nói về mức độ tin cậy/chất lượng; Published nói về việc nội dung đã được phân phối cho người dùng.

### 8.2. Vòng đời chuẩn

~~~mermaid
flowchart LR
    A["Yêu cầu / bản nháp"] --> B["Development"]
    B --> C["Review"]
    C -->|Đạt| D["Certified"]
    C -->|Cần sửa| B
    D --> E["Published"]
    E --> F["Review định kỳ"]
    F -->|Còn sử dụng| E
    F -->|Có bản thay thế| G["Deprecated"]
    G --> H["Archived"]
~~~

Không đưa bản Draft lên vị trí người dùng thường tìm thấy báo cáo chính thức. Nếu cần chia sẻ bản thử nghiệm cho UAT, hãy giới hạn audience và ghi rõ trạng thái.

### 8.3. Tiêu chí chứng nhận

Một dashboard có thể được đánh dấu Certified khi:

- Owner và mục đích sử dụng rõ ràng.
- Định nghĩa KPI được thống nhất.
- Nguồn và grain được ghi nhận.
- Đã đối soát các tổng quan trọng.
- Filter, timezone và quyền được kiểm tra.
- Refresh hoạt động theo yêu cầu.
- Metadata và canonical link đầy đủ.
- Reviewer có thẩm quyền xác nhận.

Không gắn Certified chỉ vì dashboard mở được hoặc có giao diện hoàn chỉnh.

### 8.4. Rà soát và lưu trữ

Định kỳ xem xét:

- Tài sản không có lượt sử dụng trong thời gian dài.
- Owner đã rời tổ chức hoặc đổi vai trò.
- Data source không còn refresh.
- Dashboard có phiên bản thay thế.
- Nội dung không còn phù hợp chính sách bảo mật.
- Link bị hỏng hoặc metadata lỗi thời.

Trước khi archive, kiểm tra phụ thuộc và thông báo cho người dùng đang sử dụng. Giữ lại nội dung theo chính sách lưu trữ và kiểm toán của tổ chức.

## 9. Quyền truy cập và chia sẻ an toàn

### 9.1. Nguyên tắc least privilege

Cấp quyền tối thiểu cần thiết để hoàn thành công việc:

- Consumer chỉ cần xem thì cấp Viewer.
- Developer cần chỉnh sửa thì cấp quyền chỉnh sửa trong môi trường phát triển.
- Admin chỉ dành cho người chịu trách nhiệm quản trị.
- Nhóm quyền nên được quản lý qua group thay vì cấp từng cá nhân nếu nền tảng hỗ trợ.

Rà soát thành viên khi nhân sự chuyển nhóm hoặc rời tổ chức. Không để quyền chia sẻ công khai hoặc liên kết bất kỳ ai có thể xem trở thành mặc định.

### 9.2. Quyền thư mục và quyền tài sản

Một số nền tảng kế thừa quyền từ workspace hoặc project; một số cho phép đặt quyền riêng ở folder hoặc từng report. Hãy xác định hành vi kế thừa trước khi tạo cấu trúc.

Nếu một folder chứa cả báo cáo tổng hợp và dữ liệu nhạy cảm, không giả định mọi nội dung bên trong có thể dùng chung một mức quyền. Tách folder hoặc tài sản theo ranh giới bảo mật thực tế.

### 9.3. Quyền report khác quyền dữ liệu

Việc cấp Viewer cho dashboard không tự động chứng minh người dùng chỉ xem được những dòng dữ liệu phù hợp. Nếu cần giới hạn theo khu vực hoặc khách hàng, thực thi row-level security hoặc view giới hạn ở semantic model/data source/database.

Tương tự, ẩn cột trên dashboard không phải biện pháp bảo vệ cột nhạy cảm nếu người dùng vẫn có thể truy cập model hoặc export dữ liệu.

### 9.4. Chia sẻ ra ngoài tổ chức

Trước khi chia sẻ với đối tác:

1. Xác định dữ liệu được phép công bố.
2. Chọn danh tính truy cập và credentials mode phù hợp.
3. Giới hạn nguồn ở mức cần thiết.
4. Kiểm tra export, download và chia sẻ link.
5. Thử bằng tài khoản bên ngoài có quyền tương đương.
6. Ghi nhận thời hạn chia sẻ và người chịu trách nhiệm.

## 10. Áp dụng theo nền tảng

Tên tính năng và khả năng cụ thể phụ thuộc phiên bản, license và cấu hình tenant. Hãy dùng ánh xạ dưới đây như hướng tổ chức; kiểm tra quyền và tính năng thực tế trước khi triển khai.

### 10.1. Power BI

- **Workspace:** tổ chức nhóm nội dung và vai trò cộng tác.
- **App:** phân phối nội dung đã chọn cho người tiêu dùng.
- **Semantic model:** quản lý định nghĩa measure, relationship và logic dùng chung.
- **Report/Dashboard:** nội dung trình bày cho người dùng.
- **Folder:** dùng nếu tenant/phiên bản hỗ trợ và phù hợp với cách quản trị workspace.

Nên tách workspace phát triển và sản xuất khi quy trình yêu cầu kiểm soát triển khai. Dùng App hoặc cơ chế phân phối tương ứng để cung cấp nội dung đã duyệt cho người dùng cuối. Catalog nên liên kết report với semantic model và owner.

### 10.2. Tableau

- **Site:** phạm vi quản trị nội dung và người dùng.
- **Project/Nested Project:** cấu trúc tổ chức workbook, view và published data source.
- **Workbook/View:** nội dung phân tích và trình bày.
- **Published Data Source:** nguồn dùng chung đã được quản lý.
- **Collection:** cách tuyển chọn và giới thiệu nội dung theo chủ đề nếu tính năng được bật.

Quản lý quyền theo project và kiểm tra quyền hiệu lực ở từng tài sản. Không tạo quá nhiều nested project nếu cấu trúc làm người dùng khó điều hướng.

### 10.3. Looker

- **Folder/Space:** tổ chức Looks và dashboards theo nhóm hoặc chủ đề.
- **Model/Explore:** cung cấp lớp ngữ nghĩa và điểm truy cập dữ liệu.
- **Look/Dashboard:** nội dung đã lưu để phân tích và chia sẻ.
- **Group/Role/Permission:** quản lý quyền truy cập theo nhóm và khả năng sử dụng.

Dùng Shared Spaces hoặc cấu trúc tương đương cho nội dung chung; Personal Space phù hợp nội dung cá nhân. Kiểm tra quyền folder và quyền dữ liệu/model riêng biệt.

### 10.4. Looker Studio

- **Report:** nội dung trình bày.
- **Data Source:** kết nối và cấu hình credentials.
- **Google Drive folder:** cách tổ chức file report và tài sản liên quan.
- **Team Workspace:** có thể dùng trong cấu hình Looker Studio Pro nếu tổ chức có quyền sử dụng.

Quyền Drive/report và quyền truy vấn data source là các lớp riêng. Catalog nên ghi credentials mode và owner của nguồn nếu điều đó ảnh hưởng tới cách chia sẻ.

### 10.5. Excel và Google Sheets

Dùng SharePoint/OneDrive hoặc Google Drive làm nơi lưu trữ nhóm có quản trị quyền. Tránh để bản báo cáo chính thức chỉ tồn tại trong thư mục cá nhân trên máy người tạo.

Cấu trúc có thể gồm:

- Published Reports.
- Working Files.
- Source Data.
- Templates.
- Archive.

Đặt tên workbook theo domain và mục đích. Ghi owner, nguồn, kỳ dữ liệu, trạng thái và link trong catalog. Kiểm tra quyền chia sẻ file, thư mục cha và liên kết tải xuống.

## 11. Mẫu catalog và quy trình vận hành

### 11.1. Mẫu bảng catalog tối giản

| Asset ID | Title | Domain | Type | Owner | Status | Refresh | Sensitivity | Link |
|---|---|---|---|---|---|---|---|---|
| BI-SALES-001 | Sales - Doanh thu - Tổng quan điều hành | Sales | Dashboard | Sales Analytics Lead | Certified | Daily | Internal | Canonical URL |
| BI-FIN-004 | Finance - Ngân sách - Thực tế so với kế hoạch | Finance | Report | Finance Controller | Published | Monthly | Confidential | Canonical URL |
| BI-OPS-007 | Operations - Giao hàng - Đúng hạn | Operations | Dashboard | Operations BI Lead | In Review | Daily | Internal | Review URL |

Đường dẫn ở bảng chỉ là nhãn minh họa. Catalog thực tế phải lưu URL đã kiểm tra và metadata phù hợp với chính sách.

### 11.2. Quy trình tiếp nhận nội dung mới

1. Người yêu cầu mô tả quyết định hoặc câu hỏi nghiệp vụ cần hỗ trợ.
2. Content Owner xác định audience, KPI và mức độ nhạy cảm.
3. BI Developer chọn workspace và folder đúng domain.
4. Phát triển trong Development, liên kết semantic model/data source chuẩn.
5. Bổ sung title, description, owner, source, grain, refresh và tags.
6. Reviewer kiểm tra số liệu, filter, quyền và trải nghiệm.
7. Chuyển sang Production theo quy trình phát hành.
8. Cập nhật trạng thái Published/Certified và canonical link trong catalog.
9. Thông báo tới audience qua kênh phân phối đã được tổ chức phê duyệt.
10. Đặt lịch rà soát owner, refresh và metadata.

### 11.3. Quy trình cập nhật nội dung hiện có

Khi thay đổi KPI, source hoặc quyền:

- Ghi lại change request.
- Xác định dashboard, model và data source phụ thuộc.
- Cập nhật trong Development.
- Chạy kiểm tra chất lượng và regression.
- Rà soát Content Catalog để sửa mô tả, owner, source hoặc refresh.
- Phát hành phiên bản đã duyệt.
- Cập nhật ngày review và lịch sử thay đổi.

Không chỉ sửa dashboard mà bỏ quên metadata. Một mô tả cũ có thể khiến người dùng tiếp tục ra quyết định dựa trên định nghĩa KPI trước đây.

### 11.4. Chỉ số đánh giá catalog

Có thể theo dõi:

- Tỷ lệ tài sản Production có owner.
- Tỷ lệ tài sản có description và source.
- Tỷ lệ dashboard Certified.
- Tỷ lệ nội dung được rà soát đúng hạn.
- Số tài sản trùng lặp.
- Số link hỏng.
- Tỷ lệ yêu cầu tìm báo cáo được giải quyết qua catalog.
- Số nội dung không còn được sử dụng nhưng chưa archive.

Đo cả mức độ tìm thấy và mức độ sử dụng. Một catalog có nhiều metadata nhưng người dùng không tìm được tài sản đúng vẫn chưa đạt mục tiêu.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Người dùng không tìm thấy dashboard chuẩn | Tên chung chung, thiếu description/tag hoặc có nhiều bản sao | Chuẩn hóa tên, synonym và canonical asset |
| Workspace có quá nhiều người chỉnh sửa | Cấp quyền theo cá nhân và quá rộng | Dùng group, role và tách quyền consumer/developer |
| Nội dung Production vẫn là bản nháp | Thiếu trạng thái hoặc quy trình publish | Thiết lập review và trạng thái Draft/Certified/Published |
| Thư mục quá sâu | Phân cấp theo nhiều chiều cùng lúc | Chọn một trục chính, dùng tag cho chiều còn lại |
| Có nhiều bản Final/Final2 | Không có canonical asset và version control | Chỉ định bản chuẩn, archive bản cũ |
| Người xem mở được report nhưng không có dữ liệu | Quyền report khác quyền data source/credentials | Kiểm tra từng lớp quyền và danh tính truy vấn |
| Người dùng thấy dữ liệu ngoài phạm vi | Dùng folder/filter thay cho row-level security | Giới hạn ở nguồn hoặc semantic model |
| Catalog có owner đã nghỉ việc | Metadata không được rà soát | Chuyển owner và đặt lịch review |
| Link catalog bị hỏng | Nội dung di chuyển hoặc đổi tên | Dùng URL ổn định và cập nhật canonical link |
| Report cũ vẫn xuất hiện trong tìm kiếm | Chưa đánh dấu deprecated/archive | Cập nhật trạng thái và liên kết bản thay thế |
| Tag không nhất quán | Không có từ vựng chuẩn | Quản lý danh sách tag và synonym |
| Catalog không phản ánh refresh thực tế | Metadata refresh nhập tay không được duy trì | Đồng bộ trạng thái từ nền tảng hoặc ghi thời điểm kiểm tra |

## 13. Checklist nghiệm thu

### 13.1. Workspace và thư mục

- [ ] Workspace có mục đích và owner rõ ràng.
- [ ] Development, UAT và Production được phân biệt theo quy trình.
- [ ] Cấu trúc thư mục có một trục phân cấp chính.
- [ ] Không có thư mục tạm hoặc tên khó hiểu trở thành nơi lưu chính.
- [ ] Tài sản chuẩn không bị sao chép thành nhiều bản không kiểm soát.

### 13.2. Quyền truy cập

- [ ] Vai trò Admin, Developer, Reviewer và Consumer được xác định.
- [ ] Quyền được cấp qua nhóm khi phù hợp.
- [ ] Quyền workspace/folder/report/data source được kiểm tra riêng.
- [ ] Row-level và column-level security được thực thi ở đúng tầng.
- [ ] Chia sẻ bên ngoài và export được kiểm tra.
- [ ] Có quy trình thu hồi quyền và chuyển owner.

### 13.3. Content catalog

- [ ] Tài sản Production có Asset ID hoặc đường dẫn ổn định.
- [ ] Title, Description, Domain và Asset Type rõ nghĩa.
- [ ] Owner và Steward được ghi nhận.
- [ ] Source, Grain và Refresh được mô tả.
- [ ] Status, Audience và Sensitivity có giá trị chuẩn.
- [ ] Tags và Synonyms theo từ vựng được quản lý.
- [ ] Canonical Link mở được.
- [ ] Last Reviewed và quy trình archive được xác định.

### 13.4. Phát hành và vận hành

- [ ] Nội dung đã qua review nghiệp vụ và kỹ thuật.
- [ ] KPI và nguồn dữ liệu được xác nhận.
- [ ] Người dùng mục tiêu đã được thử truy cập.
- [ ] Catalog đã được cập nhật sau khi publish.
- [ ] Có owner chịu trách nhiệm khi dữ liệu hoặc credentials lỗi.
- [ ] Có lịch rà soát nội dung, quyền và metadata.

## 14. Bài tập thực hành

Một công ty có ba domain chính: Finance, Sales và Operations. Họ đang có 120 dashboard, 25 semantic model và nhiều workbook Excel. Hiện trạng:

- Các báo cáo nằm trong workspace dùng chung.
- Tên tài sản gồm Report1, Final, Final2 và tên người tạo.
- Người dùng không biết dashboard nào là số liệu chính thức.
- Một số dashboard chứa dữ liệu lương và doanh thu khách hàng.
- Nhiều báo cáo không có owner hoặc lịch refresh.
- Nhân viên tìm báo cáo bằng cách hỏi đồng nghiệp.

### Bài 1 — Phân biệt ba lớp

Giải thích workspace, folder và content catalog giải quyết ba vấn đề nào. Nêu ví dụ cho một dashboard doanh thu.

### Bài 2 — Thiết kế workspace

Đề xuất cách tách Development, UAT và Production. Nêu khi nào cần workspace riêng theo domain và khi nào có thể dùng chung.

### Bài 3 — Thiết kế folder

Tạo cấu trúc thư mục tối đa ba tầng cho Finance, Sales và Operations. Giải thích vì sao chọn trục phân cấp đó.

### Bài 4 — Quy ước đặt tên

Đổi các tên Report1, Final2 và SalesNew thành tên thể hiện domain, chủ đề và mục đích. Nêu quy tắc đặt tên cho semantic model.

### Bài 5 — Thiết kế catalog

Chọn ít nhất 12 trường metadata cần có cho dashboard doanh thu chính thức. Nêu trường nào bắt buộc và trường nào có thể bổ sung sau.

### Bài 6 — Tổ chức tìm kiếm

Người dùng tìm “doanh thu thuần theo tháng” nhưng dashboard có tên “Sales Executive Overview”. Đề xuất title, description, keywords, synonyms và tag để người dùng tìm được.

### Bài 7 — Phân quyền

Một dashboard doanh thu được chia sẻ cho toàn công ty nhưng có dữ liệu lương ở một tile. Nêu cách phân tách tài sản và quyền. Vì sao ẩn tile hoặc filter không đủ để bảo vệ dữ liệu?

### Bài 8 — Vòng đời và nghiệm thu

Lập quy trình từ yêu cầu tạo dashboard tới Certified, Published và Archived. Nêu bằng chứng cần lưu ở mỗi giai đoạn và cách xử lý dashboard không còn owner.

## 15. Gợi ý tự đối chiếu

### Bài 1

- Workspace: nơi cộng tác, quản trị thành viên và phạm vi phát hành.
- Folder: cấu trúc điều hướng theo domain/chủ đề.
- Catalog: metadata để tìm, đánh giá và tái sử dụng tài sản.

Với dashboard doanh thu, workspace có thể là BI - Production; folder là Sales/Revenue; catalog lưu title, owner, KPI, source, grain, refresh, status và link.

### Bài 2

Tách Development, UAT và Production để kiểm soát vòng đời. Tách workspace theo domain khi owner, quyền hoặc lịch phát hành khác nhau đáng kể. Nếu nhóm nhỏ và nội dung ít nhạy cảm, có thể dùng workspace chung nhưng phải tổ chức folder, group và quyền rõ ràng.

### Bài 3

Ví dụ cấu trúc tối đa ba tầng:

~~~text
BI - Production
  Finance
    Revenue / Budget / Payroll
  Sales
    Pipeline / Orders / Revenue
  Operations
    Inventory / Fulfillment / Service Level
~~~

Domain là trục chính; chủ đề là tầng thứ hai. Trạng thái, audience và sensitivity quản lý bằng metadata hoặc quyền, không tạo thêm nhiều tầng folder.

### Bài 4

Ví dụ:

- Report1 → Finance - Ngân sách - Thực tế so với kế hoạch.
- Final2 → Sales - Doanh thu - Tổng quan điều hành.
- SalesNew → Sales - Pipeline - Cơ hội theo giai đoạn.

Semantic model nên có domain và grain, ví dụ Sales Model - Order Line hoặc Finance Model - Ledger Entry.

### Bài 5

Các trường tối thiểu có thể gồm Asset ID, Title, Description, Asset Type, Domain, Owner, Workspace, Folder, Status, Audience, Source, Grain, Refresh, Sensitivity, Tags và Canonical Link. Bắt buộc với Production: Title, Description, Owner, Domain, Type, Status, Audience, Sensitivity, Source/Model, Refresh khi có yêu cầu và Canonical Link. Steward, lineage chi tiết, usage statistics và certification evidence có thể bổ sung theo mức quan trọng.

### Bài 6

Ví dụ:

- Title: Sales - Doanh thu - Tổng quan điều hành.
- Description: Theo dõi Net Sales theo tháng, khu vực và nhóm sản phẩm.
- Keywords: doanh thu thuần, net sales, sales revenue, doanh số.
- Synonyms: giá trị bán hàng, doanh số thuần.
- Tags: sales, revenue, monthly, executive, certified.

Catalog cần index cả title, description và synonyms để người dùng không cần biết tên kỹ thuật của dashboard.

### Bài 7

Tách dashboard lương thành tài sản riêng với audience và quyền hạn chế. Dashboard doanh thu chung chỉ dùng model/view không chứa trường lương. Nếu cần một dashboard tổng hợp cho lãnh đạo, dùng semantic model hoặc view đã giới hạn cột và row-level access đúng chính sách. Ẩn tile/filter là điều khiển giao diện, không phải kiểm soát truy cập dữ liệu.

### Bài 8

Quy trình:

1. Request: ghi câu hỏi nghiệp vụ, audience, KPI và sensitivity.
2. Development: tạo nội dung ở workspace phát triển, liên kết model chuẩn.
3. Review: kiểm tra định nghĩa, nguồn, số liệu, quyền và trải nghiệm.
4. Certified: ghi bằng chứng kiểm tra và người phê duyệt.
5. Published: phát hành tới audience, cập nhật canonical link và catalog.
6. Review định kỳ: xác nhận owner, refresh, usage và metadata.
7. Deprecated: thông báo bản thay thế và ngừng khuyến khích dùng.
8. Archived: lưu theo chính sách; thu hồi quyền không còn cần.

Nếu dashboard không còn owner, chỉ định owner mới trước khi tiếp tục công bố là tài sản chính thức. Nếu chưa xác định được người chịu trách nhiệm, đánh dấu cần rà soát và hạn chế sử dụng cho quyết định quan trọng.

**Ghi nhớ:** Workspace tổ chức cộng tác và quản trị; thư mục giúp điều hướng; content catalog giúp tìm kiếm và đánh giá tài sản. Hãy chọn một cấu trúc dễ dự đoán, cấp quyền theo vai trò, ghi metadata có owner, chuẩn hóa từ khóa và duy trì trạng thái trong suốt vòng đời. Một báo cáo chỉ thực sự dễ phân phối khi người dùng tìm đúng tài sản, hiểu nó, có quyền phù hợp và biết ai chịu trách nhiệm.

