# Theo dõi dữ liệu từ Power BI Desktop tới mô hình ngữ nghĩa trong Power BI Service

## 1. Theo dõi dữ liệu xuyên suốt vòng đời báo cáo

Một báo cáo doanh thu có thể bắt đầu từ bảng giao dịch trong SQL Server, được làm sạch bằng Power Query, đưa vào mô hình dữ liệu trong Power BI Desktop, rồi phát hành lên Power BI Service để nhiều phòng ban sử dụng. Khi người xem thấy doanh thu tháng 11 khác với file nguồn, người làm BI cần trả lời được: dữ liệu lấy từ nguồn nào, query nào biến đổi, bảng nào lưu dữ liệu, measure nào tính KPI, báo cáo nào sử dụng mô hình và lần refresh gần nhất có thành công không.

Việc theo dõi này là **truy xuất nguồn gốc dữ liệu (data lineage)**. Nó kết nối các lớp từ nguồn dữ liệu, truy vấn, bảng và quan hệ trong mô hình đến semantic model, report và người tiêu thụ báo cáo. Nếu chỉ biết report nằm ở workspace nào mà không biết semantic model nào cấp dữ liệu, việc điều tra sai lệch và quản lý thay đổi sẽ khó khăn.

Trong **BUSINESS_INTELLIGENCE**, Power BI được dùng để chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo. Bài học thuộc chương **Mô hình dữ liệu Power BI**, tập trung theo dõi dữ liệu từ file dự án Power BI Desktop tới semantic model được triển khai trong Power BI Service.

Sau bài học, người học có thể:

1. Phân biệt PBIX, report, semantic model, workspace và app trong hệ sinh thái Power BI.
2. Lần theo nguồn dữ liệu, Power Query query, bảng, quan hệ và measure trong Power BI Desktop.
3. Giải thích điều gì được tạo hoặc cập nhật khi publish một PBIX có mô hình dữ liệu.
4. Dùng Lineage view và trang chi tiết semantic model trong Power BI Service để xác định quan hệ giữa các artifact.
5. Đối chiếu trạng thái dữ liệu, refresh history, credential và gateway giữa Desktop và Service.
6. Kiểm tra quyền truy cập, Build permission và Row-Level Security (RLS) trước khi chia sẻ.
7. Lập bảng truy xuất nguồn gốc để điều tra chênh lệch và quản lý thay đổi có kiểm soát.

## 2. Hiểu đúng các thành phần trong Power BI

Các thuật ngữ này liên quan với nhau nhưng không đại diện cho cùng một đối tượng:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Nguồn dữ liệu (data source)** | Nơi dữ liệu gốc được lưu hoặc cung cấp | SQL Server, Excel, CSV, SharePoint, API |
| **Power Query** | Kết nối và biến đổi dữ liệu trước khi load | Query Sales, lọc kỳ, đổi kiểu, merge danh mục |
| **PBIX** | File dự án Power BI Desktop, có thể chứa model, report và các truy vấn | BI_Sales.pbix |
| **Semantic model** | Mô hình dữ liệu dùng để truy vấn và phân tích; gồm bảng, quan hệ, measure, metadata và các cấu hình liên quan | Sales Model |
| **Report** | Tập trang và visual trình bày dữ liệu từ một semantic model | Sales Overview |
| **Workspace** | Không gian cộng tác và quản lý artifact trong Power BI Service | BI - Sales |
| **App** | Gói nội dung được phát hành cho người dùng cuối từ workspace | Sales Analytics App |
| **Gateway** | Cầu nối để Power BI Service truy cập một số nguồn nằm trong mạng riêng/on-premises | On-premises data gateway |

Microsoft đã dùng thuật ngữ **semantic model** thay cho **dataset** trong giao diện và tài liệu sản phẩm mới. Một số API, log hoặc tài liệu cũ vẫn có thể dùng từ dataset. Khi đọc giao diện, hãy hiểu đây thường là cùng loại artifact mô hình dữ liệu trong ngữ cảnh Power BI Service.

### 2.1. Mô hình tổng quát

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Power Query trong PBIX"]
    B --> C["Model trong Power BI Desktop"]
    C --> D["Publish"]
    D --> E["Semantic model trong Service"]
    D --> F["Report trong Service"]
    E --> F
    E --> G["Refresh / DirectQuery"]
    G --> A
    F --> H["App / Người xem"]
```

Với một PBIX có model riêng, thao tác publish thường đưa semantic model và report tương ứng vào workspace đã chọn. Nếu PBIX là thin report kết nối tới một semantic model có sẵn, nội dung được publish chủ yếu là report sử dụng model đó; không nên mặc định rằng mọi lần publish đều tạo một semantic model mới.

## 3. Theo dõi nguồn và Power Query trong Power BI Desktop

Desktop là nơi kiểm tra định nghĩa kết nối và các bước biến đổi được lưu trong PBIX.

### 3.1. Xác định nguồn của từng query

1. Mở PBIX bằng Power BI Desktop.
2. Chọn **Home → Transform data** để mở Power Query Editor.
3. Xem danh sách query ở khung Queries.
4. Chọn từng query và xem bước **Source** trong Applied Steps.
5. Mở **Advanced Editor** khi cần kiểm tra M code, parameter hoặc navigation.
6. Ghi lại connector, server/database, file/site/endpoint và đối tượng nguồn được chọn.

Tên query nên mô tả rõ vai trò, ví dụ:

| Query | Nguồn/đối tượng | Mục đích |
| --- | --- | --- |
| Source_Sales | SQL Server / dbo.FactSales | Đọc giao dịch |
| Stg_Sales | Tham chiếu Source_Sales | Chuẩn hóa kiểu, lọc kỳ và tên cột |
| DimRegion | SQL Server / dbo.DimRegion | Danh mục vùng |
| DimChannel | SharePoint / bảng danh mục kênh | Danh mục kênh |
| FactSales | Tham chiếu Stg_Sales | Bảng fact cuối cùng đưa vào model |

Tên query là nhãn do nhóm thiết kế, không thay thế thông tin nguồn. Một query có thể tham chiếu query khác; hãy lần từ query cuối ngược về query staging và Source để biết nguồn thực.

### 3.2. Kiểm tra các bước biến đổi

Trong Power Query Editor:

- Đọc Applied Steps từ Source/Navigation đến bước cuối.
- Kiểm tra filter, merge, append, expand, đổi kiểu và cột tùy chỉnh.
- Xem các bước có làm mất dòng hoặc tạo thêm dòng không.
- Xác nhận các cột khóa như OrderID, RegionCode, ChannelCode giữ đúng kiểu.
- Kiểm tra query nào được bật **Enable Load** và query nào chỉ dùng làm staging.

Nếu query cuối lấy dữ liệu từ nhiều query nguồn, ghi rõ từng nhánh đầu vào. Không suy ra nguồn của FactSales chỉ từ tên query hoặc tên bảng trong model.

### 3.3. Kiểm tra thời điểm dữ liệu trong Desktop

Với chế độ Import, Desktop giữ bản dữ liệu được nạp tại lần refresh gần nhất. Một file PBIX có thể mở được nhưng dữ liệu trong model đã cũ so với nguồn. Hãy kiểm tra:

- Thời điểm refresh gần nhất trong phiên Desktop hoặc thông tin refresh được nhóm ghi nhận.
- Số dòng, khoảng ngày và tổng kiểm soát so với nguồn.
- Parameter đang dùng, ví dụ kỳ báo cáo hoặc đường dẫn môi trường.
- Cảnh báo và lỗi trong Power Query Editor.

Không coi thời gian sửa file PBIX là thời điểm dữ liệu được cập nhật. Sửa measure hoặc màu visual không nhất thiết làm dữ liệu nguồn mới hơn.

## 4. Theo dõi bảng, quan hệ và measure trong model Desktop

Sau khi query load vào model, mở **Model view** và **Data view** để kiểm tra cấu trúc phân tích.

### 4.1. Bảng và grain

Mỗi bảng cần có vai trò và grain rõ ràng. Ví dụ:

| Bảng | Grain | Khóa/thuộc tính tiêu biểu |
| --- | --- | --- |
| FactSales | Một dòng mỗi đơn hàng | OrderID, OrderDate, RegionKey, ChannelKey, NetRevenueVND |
| DimDate | Một dòng mỗi ngày | DateKey, Date, Month, Year |
| DimRegion | Một dòng mỗi vùng | RegionKey, RegionCode, RegionName |
| DimChannel | Một dòng mỗi kênh | ChannelKey, ChannelCode, ChannelName |

Grain giúp phát hiện lỗi nhân bản khi join hoặc khi measure cộng dữ liệu. Nếu một đơn hàng bị lặp do merge với dimension có khóa không duy nhất, tổng doanh thu trong model sẽ sai dù refresh thành công.

### 4.2. Quan hệ

Trong Model view, kiểm tra:

- Cột nối ở hai phía có cùng ý nghĩa và kiểu dữ liệu.
- Khóa phía dimension có duy nhất.
- Cardinality đúng với grain, thường là one-to-many từ dimension sang fact.
- Cross-filter direction có chủ đích; tránh bật Both tùy tiện.
- Quan hệ cần thiết đang active; quan hệ inactive được dùng có chủ đích trong measure nếu cần.
- Bảng ngày được cấu hình phù hợp nếu dùng time intelligence.

Ví dụ:

```mermaid
erDiagram
    DimDate ||--o{ FactSales : "DateKey"
    DimRegion ||--o{ FactSales : "RegionKey"
    DimChannel ||--o{ FactSales : "ChannelKey"
```

Sơ đồ chỉ minh họa mô hình sao đơn giản. Trong model thật, kiểm tra các khóa và cardinality thực tế; không tạo quan hệ chỉ vì hai cột có tên giống nhau.

### 4.3. Measure và visual sử dụng measure

Measure thường được định nghĩa bằng DAX và tính theo filter context của report. Ví dụ:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )

Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Revenue], [Order Count] )
```

Để truy vết một KPI trên report:

1. Chọn visual trong Report view.
2. Xem các field, measure, filter và slicer đang được dùng.
3. Tìm measure trong Model/Data pane.
4. Đọc công thức DAX và bảng/cột mà measure tham chiếu.
5. Lần tiếp về bảng fact/dimension và query đã load bảng đó.

Tên visual hoặc tiêu đề KPI có thể khác tên measure. Luôn xác nhận field thực tế của visual; đừng chỉ dựa vào tiêu đề hiển thị.

## 5. Publish PBIX lên Power BI Service

Publish là bước triển khai nội dung từ môi trường Desktop lên workspace trong Service. Trước khi publish, xác nhận đang mở đúng PBIX và chọn đúng workspace đích.

### 5.1. Quy trình publish cơ bản

1. Lưu PBIX sau khi kiểm tra model và report.
2. Đăng nhập Power BI Desktop bằng tài khoản tổ chức được cấp quyền.
3. Chọn **Home → Publish**.
4. Chọn workspace đích; kiểm tra kỹ tên workspace.
5. Chờ quá trình upload hoàn tất.
6. Mở thông báo kết quả hoặc workspace trong Power BI Service.
7. Xác nhận report và semantic model xuất hiện đúng workspace.
8. Mở report trên Service và kiểm tra một số KPI, filter, visual và quyền truy cập.

Tên nút hoặc màn hình có thể thay đổi theo phiên bản Desktop và tenant. Một số chính sách tổ chức cũng giới hạn workspace mà người dùng có thể publish.

### 5.2. Publish lần đầu và publish cập nhật

| Trường hợp | Điều cần hiểu |
| --- | --- |
| Publish PBIX mới vào workspace | Tạo artifact report và semantic model nếu PBIX chứa model riêng |
| Publish PBIX có cùng tên vào nơi đã có nội dung | Có thể cập nhật/ghi đè artifact tương ứng; xác nhận workspace và cảnh báo trước khi tiếp tục |
| Publish thin report kết nối semantic model có sẵn | Report được triển khai để sử dụng model hiện có; không nhất thiết tạo model mới |
| Đổi tên file PBIX | Không nên dựa vào tên file để kết luận artifact nào sẽ bị thay thế; kiểm tra tên và đích publish |

Nếu cập nhật một model đang được nhiều report hoặc người dùng phụ thuộc, thay đổi schema, tên cột, measure hoặc quan hệ có thể ảnh hưởng downstream. Kiểm tra impact trước khi publish thay đổi phá vỡ tương thích.

### 5.3. Desktop và Service là hai trạng thái triển khai

Sau khi publish, Service lưu artifact đã được triển khai. Những thay đổi tiếp theo trong PBIX local không tự động xuất hiện trên Service. Muốn đưa thay đổi lên cloud, cần publish lại hoặc dùng quy trình triển khai được tổ chức cấu hình.

Ngược lại, refresh semantic model trong Service cập nhật dữ liệu theo định nghĩa truy vấn đã publish; thao tác này không tự cập nhật file PBIX local trên máy người tạo.

Vì vậy cần theo dõi riêng:

- Phiên bản PBIX đã lưu ở môi trường phát triển.
- Phiên bản model/report đã publish lên workspace.
- Lần refresh dữ liệu gần nhất của semantic model trong Service.

## 6. Theo dõi semantic model trong Power BI Service

Trong workspace, tìm artifact loại **Semantic model** (một số giao diện cũ có thể ghi Dataset). Mở trang chi tiết hoặc menu của artifact để kiểm tra các thiết lập được cung cấp trong tenant.

### 6.1. Xác định đúng semantic model

Đối chiếu các thông tin:

- Workspace chứa model.
- Tên semantic model.
- Report nào đang sử dụng model.
- Owner/contact hoặc người chịu trách nhiệm.
- Kiểu kết nối và nguồn dữ liệu được cấu hình.
- Trạng thái refresh và lịch refresh.

Không dùng tên report để suy ra tên model; một workspace có thể có nhiều report dùng chung một semantic model, và tên report/model có thể khác nhau.

### 6.2. Lineage view

**Lineage view** trong Power BI Service hiển thị quan hệ phụ thuộc giữa các artifact trong workspace và các nguồn/đối tượng liên quan mà Service có thể nhận diện. Đây là điểm bắt đầu tốt khi cần biết một report đang phụ thuộc semantic model nào hoặc model nhận dữ liệu từ dataflow/artifact nào.

Quy trình tổng quát:

1. Mở workspace trong Power BI Service.
2. Chuyển sang **Lineage view** từ thanh điều hướng hoặc tùy chọn workspace nếu có.
3. Tìm semantic model đang điều tra.
4. Theo các mũi tên upstream để xem artifact/nguồn đứng trước.
5. Theo các mũi tên downstream để xem report, dashboard hoặc artifact phụ thuộc.
6. Mở từng artifact để kiểm tra chi tiết và quyền truy cập.

Lineage view thể hiện quan hệ ở **cấp artifact**. Nó không thay thế việc đọc từng Applied Step trong Power Query, xem công thức DAX, quan hệ model hoặc truy xuất lineage ở cấp cột. Ví dụ, nếu một report lấy measure Net Revenue từ FactSales, Lineage view có thể cho thấy report phụ thuộc semantic model; để biết measure dùng cột nào, cần mở model hoặc PBIX.

Không phải mọi nguồn ngoài workspace đều hiện thành một node chi tiết. Với kết nối trực tiếp tới database hoặc API, thông tin có thể chỉ hiển thị ở mức nguồn dữ liệu hoặc cần đối chiếu thêm với query trong PBIX.

### 6.3. Impact analysis

Khi có thay đổi semantic model, kiểm tra artifact phụ thuộc trước khi sửa:

1. Mở semantic model trong workspace.
2. Dùng **Impact analysis** nếu tùy chọn có sẵn.
3. Xem report và artifact phụ thuộc được liệt kê.
4. Xác định owner hoặc nhóm chịu ảnh hưởng.
5. Ghi nhận thay đổi dự kiến và kiểm tra report quan trọng sau khi publish.

Impact analysis hỗ trợ đánh giá ảnh hưởng ở cấp artifact. Nó không đảm bảo phát hiện mọi phụ thuộc bên ngoài tenant/workspace hoặc logic được viết thủ công trong tài liệu khác. Cần kết hợp danh mục report, owner và quy trình change management của tổ chức.

## 7. Kiểm tra refresh và trạng thái dữ liệu trong Service

Một semantic model tồn tại trong workspace không có nghĩa dữ liệu luôn mới. Với Import mode, dữ liệu được lưu trong model và cập nhật khi refresh thành công.

### 7.1. Xem refresh history

1. Mở workspace và tìm semantic model.
2. Mở **Refresh history** hoặc mục lịch sử refresh trong phần Settings/chi tiết model tùy giao diện.
3. Kiểm tra thời điểm bắt đầu, kết thúc và trạng thái từng lần refresh.
4. Mở chi tiết lỗi nếu refresh thất bại.
5. So sánh thời điểm refresh thành công với SLA cập nhật dữ liệu của báo cáo.

Không chỉ xem lần chạy gần nhất. Một lần refresh mới nhất thất bại có thể đứng sau một lần thành công cũ hơn; người xem vẫn đang đọc dữ liệu từ lần thành công trước.

### 7.2. Credentials và gateway

Trong phần cài đặt semantic model, kiểm tra:

- **Data source credentials:** tài khoản và phương thức xác thực được cấu hình cho nguồn.
- **Gateway and cloud connections:** nguồn on-premises có được ánh xạ tới gateway/connection phù hợp không.
- **Gateway status:** gateway online và phiên bản được tổ chức hỗ trợ.
- **Permission:** tài khoản/identity chạy refresh có quyền đọc file, database, site hoặc API.
- **Privacy/combination settings:** cấu hình nguồn kết hợp phù hợp với chính sách dữ liệu.

Refresh trong Desktop dùng môi trường và credential của máy người tạo. Refresh trong Service chạy trong môi trường cloud/gateway với credential đã cấu hình riêng. Do đó Desktop refresh thành công không đảm bảo Service refresh sẽ thành công.

### 7.3. Khác biệt theo chế độ kết nối

| Chế độ | Dữ liệu được truy cập thế nào? | Điều cần theo dõi |
| --- | --- | --- |
| **Import** | Dữ liệu được nạp vào semantic model; refresh cập nhật bản lưu | Refresh history, lịch refresh, dung lượng và thời điểm dữ liệu |
| **DirectQuery** | Truy vấn được gửi tới nguồn khi visual cần dữ liệu | Kết nối nguồn, gateway nếu cần, hiệu năng truy vấn và quyền |
| **Direct Lake** | Semantic model truy cập dữ liệu trong OneLake theo khả năng nền tảng | Trạng thái nguồn Fabric/OneLake, quyền và chế độ fallback theo cấu hình |
| **Composite model** | Kết hợp nhiều storage mode hoặc semantic model | Từng nguồn, quan hệ, quyền và các giới hạn kết hợp |

Không áp dụng quy tắc refresh của Import cho mọi chế độ. DirectQuery không nạp lại toàn bộ dữ liệu vào model theo cùng cách Import; Direct Lake có điều kiện nền tảng riêng. Hãy xác định storage mode của từng bảng/model trước khi điều tra dữ liệu cũ.

## 8. Quyền truy cập, Build và Row-Level Security

Theo dõi dữ liệu cũng cần theo dõi ai có thể xem hoặc xây dựng nội dung từ semantic model.

### 8.1. Workspace roles

Các vai trò workspace phổ biến:

| Vai trò | Khả năng khái quát |
| --- | --- |
| Admin | Quản lý workspace và quyền |
| Member | Tạo, chỉnh sửa và phát hành nội dung theo quyền vai trò |
| Contributor | Tạo và chỉnh sửa nội dung trong workspace theo quyền được cấp |
| Viewer | Xem nội dung workspace; quyền dữ liệu còn phụ thuộc cấu hình model/RLS |

Quyền cụ thể còn phụ thuộc tenant settings, license/capacity, app audience và các quyền được cấp riêng cho semantic model. Không cấp Admin/Member chỉ để người dùng xem báo cáo.

### 8.2. Semantic model permissions

- **Read:** cho phép truy vấn/xem dữ liệu theo quyền được cấp và các giới hạn bảo mật.
- **Build:** cho phép tạo report hoặc nội dung mới dựa trên semantic model.
- **Reshare:** cho phép chia sẻ quyền tiếp theo nếu chính sách và quyền hiện tại cho phép.

Người dùng xem report có thể không cần Build permission. Người tạo report mới dựa trên model dùng chung thường cần Build. Cấp quyền theo nhu cầu thực tế và chính sách tổ chức.

### 8.3. Row-Level Security

RLS giới hạn các dòng dữ liệu mà người dùng được phép xem dựa trên role và identity. Khi kiểm tra:

1. Xem các role được định nghĩa trong model.
2. Đọc biểu thức filter và bảng áp dụng.
3. Kiểm tra cách gán người dùng/nhóm vào role trong Service.
4. Dùng chức năng test role hoặc tài khoản kiểm thử phù hợp.
5. Xác nhận người dùng cuối chỉ thấy vùng/đơn vị được phép.

Người có quyền chỉnh sửa cao trong workspace có thể có quyền rộng hơn người xem thông thường; không giả định RLS áp dụng giống nhau cho mọi vai trò. Kiểm tra bằng tài khoản và quyền thực tế của người dùng cuối.

Trong Power BI, RLS được áp dụng cho người dùng chỉ có quyền đọc model (chẳng hạn Viewer); các vai trò workspace có quyền chỉnh sửa như Admin, Member hoặc Contributor không bị RLS giới hạn theo cách của người xem. Vì vậy, không dùng RLS thay cho phân quyền workspace và không cấp vai trò chỉnh sửa cho người chỉ cần xem dữ liệu.

## 9. Bảng truy xuất nguồn gốc cho một KPI

Để điều tra một chỉ số, lập bảng theo đường đi từ nguồn đến visual. Ví dụ KPI Net Revenue:

| Lớp | Đối tượng | Cần ghi nhận |
| --- | --- | --- |
| Nguồn | SQL Server / dbo.FactSales | Server, database, bảng, owner, thời điểm nguồn |
| Query | Source_Sales → Stg_Sales → FactSales | M code, filter, merge, kiểu dữ liệu, Enable Load |
| Model table | FactSales | Grain, khóa, cột NetRevenueVND |
| Relationship | DimDate/DimRegion/DimChannel → FactSales | Cột khóa, cardinality, active state, filter direction |
| Measure | [Net Revenue] | Công thức DAX và định nghĩa KPI |
| Report | Sales Overview / visual Revenue by Region | Visual, filter, slicer, page/report filter |
| Service artifact | Workspace BI - Sales / Sales Model | Tên model, owner, lineage và refresh history |
| Consumer | App audience hoặc người dùng | Quyền xem, Build, RLS và SLA |

Mỗi dòng nên có owner và cách xác minh. Với các nguồn có thể thay đổi, ghi cả môi trường development/test/production và tên connection để tránh nhầm endpoint.

### 9.1. Định danh artifact

Khi workspace có nhiều nội dung cùng tên, ghi lại:

- Workspace name và workspace ID nếu quy trình nội bộ cho phép lưu.
- Semantic model name và report name.
- URL artifact trong Service hoặc định danh artifact do quản trị cung cấp.
- PBIX/version hoặc commit/release ID của bản đã publish.
- Ngày giờ publish và lần refresh thành công gần nhất.

Không dùng riêng tên file PBIX làm định danh duy nhất. File có thể được đổi tên, copy hoặc publish vào workspace khác.

## 10. Tình huống điều tra: Desktop đúng nhưng Service sai

**Tình huống:** nhóm BI thấy Net Revenue trong Power BI Desktop là 2.590.000 VND, nhưng report trên Service vẫn hiển thị 2.420.000 VND. Cần xác định sai lệch xuất hiện ở đâu.

Điều tra theo thứ tự:

1. **Xác định đúng artifact:** report đang mở thuộc workspace nào và đang kết nối semantic model nào? Kiểm tra Lineage view.
2. **Xác nhận phiên bản:** PBIX chứa measure và query mới nhất đã được publish vào đúng workspace chưa?
3. **Kiểm tra refresh:** semantic model đã refresh thành công sau khi publish chưa? Xem lịch sử và lỗi.
4. **Kiểm tra nguồn:** credential Service có truy cập cùng server/database/file như Desktop không? Gateway mapping có trỏ đúng môi trường không?
5. **Kiểm tra chế độ:** model là Import, DirectQuery, Direct Lake hay composite? Xác định đúng cách cập nhật.
6. **Kiểm tra filter/security:** report filter, page filter, slicer, RLS hoặc quyền người xem có giới hạn dòng không?
7. **Đối soát model:** kiểm tra số dòng FactSales, khoảng ngày, tổng NetRevenueVND và measure trong model Service.
8. **Kiểm tra downstream:** nếu nhiều report dùng chung model, xác định report nào chịu ảnh hưởng từ thay đổi.

Không kết luận lỗi do refresh chỉ vì số trên Service cũ hơn Desktop. Chênh lệch cũng có thể đến từ report kết nối model khác, filter khác, RLS hoặc thay đổi chưa publish.

## 11. Bài thực hành: truy vết một mô hình bán hàng từ Desktop tới Service

**Tình huống:** nhóm BI xây dựng báo cáo doanh thu cho ba vùng Bắc, Nam và Miền Trung. PBIX có tên `BI_Sales.pbix`, chứa một model Import và report `Sales Overview`. Nguồn giao dịch là SQL Server; danh mục vùng và kênh cũng được lấy từ các bảng dimension trong database.

Model có:

| Bảng | Grain | Trường chính |
| --- | --- | --- |
| FactSales | Một dòng mỗi đơn hàng | OrderID, OrderDate, RegionKey, ChannelKey, NetRevenueVND |
| DimDate | Một dòng mỗi ngày | DateKey, Date, Month, Year |
| DimRegion | Một dòng mỗi vùng | RegionKey, RegionCode, RegionName |
| DimChannel | Một dòng mỗi kênh | ChannelKey, ChannelCode, ChannelName |

Ví dụ dữ liệu FactSales:

| OrderID | OrderDate | RegionKey | ChannelKey | NetRevenueVND |
| --- | --- | ---: | ---: | ---: |
| BI-001 | 2026-11-01 | 1 | 10 | 450.000 |
| BI-002 | 2026-11-02 | 2 | 20 | 700.000 |
| BI-003 | 2026-11-02 | 1 | 10 | 0 |
| BI-004 | 2026-11-03 | 3 | 10 | 520.000 |
| BI-005 | 2026-11-04 | 1 | 30 | 300.000 |
| BI-006 | 2026-11-05 | 2 | 10 | 620.000 |

Danh mục vùng ánh xạ RegionKey 1/2/3 lần lượt tới BAC/NAM/TRUNG; danh mục kênh ánh xạ ChannelKey 10/20/30 lần lượt tới WEB/STORE/MOBILE. Tổng doanh thu nguồn của sáu đơn là **2.590.000 VND**. Con số này là tổng kiểm soát để đối chiếu trước khi publish và sau khi refresh.

Measure:

```dax
Net Revenue =
SUM ( FactSales[NetRevenueVND] )

Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
```

Report `Sales Overview` có visual doanh thu theo vùng, doanh thu theo tháng và số đơn hàng. Nhóm publish PBIX vào workspace `BI - Sales`; semantic model có tên `Sales Model`.

**Yêu cầu:**

1. Trong Desktop, lần từ `FactSales` về query nguồn và ghi lại connector, database, bảng, filter và các bước biến đổi.
2. Trong Model view, kiểm tra grain, khóa, cardinality và trạng thái active của các quan hệ DimDate, DimRegion, DimChannel với FactSales.
3. Chọn visual doanh thu theo vùng, xác định measure, bảng/cột được measure sử dụng và filter đang tác động.
4. Publish PBIX vào workspace được chỉ định; xác nhận report và semantic model đúng tên.
5. Trong Service, mở Lineage view và mô tả quan hệ report → semantic model → nguồn/artifact upstream có thể quan sát.
6. Mở refresh history, ghi thời điểm và trạng thái lần refresh thành công gần nhất; nếu cần, kiểm tra credentials và gateway.
7. Lập bảng truy xuất nguồn gốc cho KPI Net Revenue từ SQL Server tới visual.
8. Nêu các bước điều tra nếu Desktop hiển thị 2.590.000 VND nhưng Service hiển thị 2.420.000 VND.

### 11.1. Phần tự đối chiếu

- `FactSales` là bảng fact ở grain đơn hàng; các bảng DimDate, DimRegion và DimChannel là dimension ở grain tương ứng.
- Measure Net Revenue cộng cột `FactSales[NetRevenueVND]`; cần kiểm tra quan hệ và filter context khi phân tích theo ngày/vùng/kênh.
- Lineage view ở Service giúp xác nhận report phụ thuộc `Sales Model`; việc truy tới query, cột và DAX vẫn cần kiểm tra PBIX/model.
- Publish tạo/cập nhật artifact theo loại PBIX và đích workspace; không mặc định thin report luôn tạo model riêng.
- Refresh history cho biết trạng thái lần refresh, còn credentials/gateway giải thích khả năng truy cập nguồn từ Service.
- Chênh lệch giữa Desktop và Service cần kiểm tra cả phiên bản publish, refresh, nguồn, storage mode, filter và RLS trước khi kết luận nguyên nhân.

**Ghi nhớ:** Theo dõi dữ liệu từ Desktop tới Service cần nối ba góc nhìn: query và model trong PBIX, quan hệ artifact trong Lineage view, và trạng thái vận hành của semantic model trong Service. Lineage view giúp tìm report/model phụ thuộc nhau; Power Query, Model view, DAX và refresh history giúp đi sâu tới nguồn, phép biến đổi, KPI và thời điểm dữ liệu. Ghi lại định danh, owner, phiên bản, quyền và lần refresh để mỗi KPI có thể truy vết và kiểm chứng.
