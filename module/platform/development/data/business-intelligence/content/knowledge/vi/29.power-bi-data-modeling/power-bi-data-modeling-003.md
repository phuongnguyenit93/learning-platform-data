# Đánh giá mô hình kết hợp khi dữ liệu đến từ nhiều chế độ lưu trữ

> **Chương:** Mô hình dữ liệu Power BI  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mô hình kết hợp (composite model) và lý do một semantic model có thể dùng nhiều chế độ lưu trữ.
- Phân biệt Import, DirectQuery, Dual, Hybrid table và Direct Lake.
- Đánh giá tác động của từng chế độ đến độ mới dữ liệu, hiệu năng, dung lượng, khả năng mở rộng và chi phí vận hành.
- Nhận diện source group và limited relationship khi các bảng đến từ những nguồn hoặc nhóm lưu trữ khác nhau.
- Đánh giá quan hệ, chiều lọc, cardinality và tính đầy đủ của khóa trong mô hình kết hợp.
- Chọn bảng nào nên Import, DirectQuery hoặc Dual theo grain và cách truy vấn.
- Dùng bảng tổng hợp Import để giảm truy vấn xuống bảng chi tiết DirectQuery.
- Đọc Performance Analyzer và kiểm tra truy vấn nguồn để tìm điểm nghẽn.
- Đánh giá ảnh hưởng của refresh, cache, gateway, bảo mật và Row-Level Security.
- Xây dựng bộ kiểm thử đại diện trước khi phát hành mô hình cho báo cáo quản trị.

## 2. Mô hình kết hợp là gì?

Trong Power BI, mô hình kết hợp là semantic model có các bảng sử dụng những chế độ lưu trữ hoặc nguồn dữ liệu khác nhau trong cùng một mô hình. Cách làm này cho phép kết hợp dữ liệu đã nạp vào bộ nhớ của Power BI với dữ liệu được truy vấn từ hệ thống nguồn khi người dùng tương tác.

Ví dụ, doanh nghiệp có:

- Bảng giao dịch bán hàng nhiều trăm triệu dòng trong SQL Server, cần truy vấn trực tiếp để xem dữ liệu gần thời điểm phát sinh.
- Bảng ngân sách theo tháng trong Excel, chỉ có vài nghìn dòng và được cập nhật mỗi tháng.
- Danh mục cửa hàng và sản phẩm dùng chung cho báo cáo.
- Bảng tổng hợp doanh thu theo ngày, cửa hàng và sản phẩm để phục vụ phần lớn biểu đồ.

Nếu đưa toàn bộ giao dịch vào Import, mô hình có thể cần nhiều dung lượng và thời gian refresh. Nếu đặt mọi bảng ở DirectQuery, những bảng nhỏ, ít thay đổi cũng phải phụ thuộc vào truy vấn nguồn. Mô hình kết hợp cho phép chọn cách lưu trữ theo vai trò của từng bảng.

### 2.1. Ví dụ kiến trúc

~~~mermaid
flowchart TD
    A["SQL Server<br/>FactSales chi tiết"] --> B["DirectQuery"]
    C["Excel / SharePoint<br/>Budget theo tháng"] --> D["Import"]
    E["SQL Server<br/>DimDate, DimStore, DimProduct"] --> F["Dual"]
    G["SQL Server<br/>SalesAgg theo ngày"] --> H["Import"]
    B --> I["Power BI semantic model"]
    D --> I
    F --> I
    H --> I
    I --> J["Báo cáo quản trị"]
    I --> K["Dashboard vận hành"]
~~~

Trong ví dụ:

- FactSales giữ chi tiết ở nguồn và được truy vấn qua DirectQuery.
- Budget là bảng nhỏ, ổn định theo kỳ nên được Import.
- Các dimension từ cùng SQL Server với FactSales có thể được đặt Dual để dùng cache khi phù hợp, hoặc truy vấn nguồn trong truy vấn cần DirectQuery.
- SalesAgg là bảng tổng hợp Import để trả lời các truy vấn phổ biến mà không phải đọc toàn bộ fact chi tiết.

Đây là một phương án thiết kế minh họa, không phải cấu hình mặc định cho mọi dự án. Cần kiểm tra khả năng của nguồn, gateway, capacity, giấy phép và các tính năng được hỗ trợ trong môi trường triển khai.

## 3. Phân biệt các chế độ lưu trữ

### 3.1. Import

Import nạp dữ liệu vào mô hình dạng cột trong bộ nhớ VertiPaq.

**Đặc điểm:**

- Truy vấn báo cáo thường nhanh vì phần lớn phép lọc và tổng hợp chạy trong engine của Power BI.
- Dữ liệu phản ánh thời điểm refresh gần nhất, không tự cập nhật theo từng giao dịch.
- Có thể dùng nhiều tính năng DAX và mô hình hóa hơn so với DirectQuery.
- Dữ liệu được nén, nhưng vẫn tiêu thụ dung lượng model và tài nguyên refresh.
- Phù hợp với dimension, bảng tra cứu, dữ liệu lịch sử và fact có quy mô phù hợp với capacity.

Import không đồng nghĩa dữ liệu luôn cũ. Nếu refresh thường xuyên và nguồn có khả năng cung cấp snapshot nhanh, dữ liệu có thể đủ mới cho nhu cầu báo cáo. Độ mới phải được xác định bằng SLA refresh và thời gian hoàn tất thực tế.

### 3.2. DirectQuery

DirectQuery giữ dữ liệu ở nguồn và gửi truy vấn đến nguồn khi người dùng tương tác với báo cáo.

**Đặc điểm:**

- Không cần nạp toàn bộ bảng chi tiết vào VertiPaq.
- Độ mới phụ thuộc vào dữ liệu nguồn, cache, thời điểm truy vấn và cơ chế làm mới visual.
- Hiệu năng phụ thuộc hệ thống nguồn, mạng, gateway, mức đồng thời và độ phức tạp truy vấn.
- Có những giới hạn về biến đổi, DAX và mô hình hóa; một số phép tính có thể không được đẩy xuống nguồn.
- Mỗi visual hoặc thao tác lọc có thể phát sinh một hay nhiều truy vấn nguồn.

DirectQuery không tự bảo đảm thời gian thực. Cache của Power BI, cache ở nguồn, lịch refresh visual và thời gian xử lý có thể khiến người dùng không nhìn thấy thay đổi ngay lập tức. Cần mô tả rõ mức độ mới dữ liệu mà báo cáo cam kết.

### 3.3. Dual

Dual là chế độ lưu trữ kết hợp khả năng Import và DirectQuery cho một bảng. Power BI có thể dùng bản cache trong những truy vấn phù hợp với Import, hoặc truy vấn nguồn khi bảng tham gia vào truy vấn DirectQuery tương ứng.

Dual thường hữu ích cho dimension dùng chung giữa fact Import và fact DirectQuery. Ví dụ DimStore từ SQL Server được liên kết với FactSales_DQ ở cùng nguồn, đồng thời cũng lọc Budget_Import.

Khi dimension Dual được dùng cùng bảng Import, engine có thể xử lý theo đường Import. Khi dimension Dual được dùng cùng fact DirectQuery tương ứng, engine có thể truy vấn nguồn để giữ quan hệ và phép lọc ở phía nguồn.

Không đặt Dual chỉ vì một bảng là dimension. Cần xác minh bảng dimension và fact DirectQuery có nguồn tương thích, quan hệ phù hợp và truy vấn thực tế được tối ưu. Nếu dimension đến từ một nguồn khác, hoặc có quan hệ chéo source group, nó vẫn có thể tạo limited relationship.

### 3.4. Hybrid table

Hybrid table là một bảng được chia thành các partition dùng các chế độ truy vấn khác nhau, thường kết hợp dữ liệu lịch sử Import với partition gần nhất DirectQuery trong kịch bản incremental refresh có real-time data.

Ví dụ:

- Các tháng đã hoàn tất được lưu ở partition Import.
- Partition mới nhất truy vấn DirectQuery để phản ánh dữ liệu mới phát sinh.
- Người dùng có thể phân tích lịch sử nhanh trong VertiPaq và xem phần dữ liệu mới qua nguồn.

Hybrid table là thiết kế ở cấp partition của một bảng, không nên nhầm với việc tạo hai bảng riêng biệt Import và DirectQuery rồi nối chúng bằng relationship. Khả năng sử dụng phụ thuộc nguồn dữ liệu, capacity/giấy phép và cấu hình incremental refresh được hỗ trợ.

### 3.5. Direct Lake

Direct Lake là chế độ truy cập dữ liệu trong OneLake của Microsoft Fabric bằng cơ chế đọc dữ liệu dạng cột, tránh quy trình import truyền thống và không giống DirectQuery thông thường.

Direct Lake có thể tham gia vào các mô hình có nhiều bảng hoặc chế độ lưu trữ, nhưng khả năng kết hợp, fallback và giới hạn phụ thuộc loại semantic model, Fabric capacity, nguồn dữ liệu và tính năng hiện hành. Không nên mặc định mọi mô hình Import/DirectQuery đều có thể đổi sang Direct Lake mà không cần thiết kế lại.

Trong bài này, các ví dụ chính tập trung vào Import, DirectQuery và Dual vì đây là nền tảng phổ biến để đánh giá composite model. Khi triển khai Direct Lake, cần kiểm tra tài liệu và cấu hình Fabric đúng với môi trường cụ thể.

### 3.6. Bảng so sánh nhanh

| Tiêu chí | Import | DirectQuery | Dual |
|---|---|---|---|
| Vị trí dữ liệu phục vụ truy vấn | VertiPaq | Nguồn bên ngoài | Cache hoặc nguồn tùy truy vấn |
| Độ mới | Theo lần refresh | Theo nguồn và cache | Theo cache hoặc nguồn |
| Tốc độ báo cáo | Thường nhanh | Phụ thuộc nguồn/truy vấn | Có thể nhanh ở cả hai đường nếu thiết kế đúng |
| Phụ thuộc gateway/nguồn khi xem | Không nhất thiết cho dữ liệu đã nạp | Có, theo kết nối | Có khi truy vấn đi theo DirectQuery |
| Dung lượng model | Có dữ liệu nén trong model | Ít dữ liệu chi tiết trong VertiPaq | Có bản cache |
| Phù hợp | Dimension nhỏ, dữ liệu lịch sử, bảng tổng hợp | Fact lớn hoặc cần truy vấn dữ liệu nguồn | Dimension dùng chung trong composite model |

## 4. Xác định khi nào nên dùng mô hình kết hợp

Không chọn storage mode chỉ dựa trên số dòng. Cần đánh giá đồng thời độ mới, mẫu truy vấn, khả năng nguồn và yêu cầu vận hành.

### 4.1. Các câu hỏi đánh giá

| Câu hỏi | Import có lợi thế khi | DirectQuery có lợi thế khi |
|---|---|---|
| Dữ liệu cần mới đến mức nào? | Chấp nhận độ trễ theo lịch refresh | Cần đọc dữ liệu nguồn thường xuyên |
| Khối lượng dữ liệu? | Có thể nén và refresh trong capacity | Fact quá lớn hoặc không muốn sao chép toàn bộ |
| Mẫu truy vấn? | Nhiều slicer, drill-down, tổng hợp lặp lại | Truy vấn chọn lọc, nguồn tối ưu tốt |
| Nguồn có ổn định? | Nguồn có thể phục vụ batch refresh | Nguồn có SLA truy vấn và concurrency tốt |
| Biến đổi dữ liệu? | Cần nhiều bước biến đổi không hỗ trợ folding | Có thể đẩy phần lớn logic xuống nguồn |
| Năng lực vận hành? | Có quy trình refresh và kiểm soát snapshot | Có DBA, gateway, monitoring và tuning nguồn |

### 4.2. Ma trận chọn chế độ theo vai trò bảng

| Bảng | Vai trò | Phương án có thể cân nhắc |
|---|---|---|
| FactSales chi tiết | Giao dịch lớn, cần xem dữ liệu mới | DirectQuery hoặc Hybrid |
| SalesAgg theo ngày | Tổng hợp thường dùng | Import |
| DimDate | Lịch dùng chung | Import hoặc Dual tùy quan hệ |
| DimStore, DimProduct | Dimension từ cùng nguồn với fact DirectQuery và dùng chung với Import | Dual có thể phù hợp |
| Budget | Ngân sách nhỏ, cập nhật theo kỳ | Import |
| ExchangeRate | Tỷ giá có lịch hiệu lực, cần snapshot kiểm soát | Import hoặc DirectQuery theo SLA |
| Target | Mục tiêu theo kỳ/đơn vị | Import thường phù hợp nếu dữ liệu nhỏ và ổn định |

### 4.3. Những dấu hiệu không nên dùng DirectQuery

- Nguồn dữ liệu phản hồi chậm hoặc thường xuyên quá tải.
- Người dùng có nhiều visual và slicer gây hàng chục truy vấn cùng lúc.
- Mô hình cần nhiều biến đổi mà không thể query folding.
- Nguồn không có index hoặc partition phù hợp với điều kiện lọc phổ biến.
- Gateway không ổn định hoặc không có năng lực theo dõi.
- Người dùng cần phân tích tương tác phức tạp nhưng không chấp nhận độ trễ.

Trong những trường hợp này, hãy cân nhắc Import, bảng tổng hợp, incremental refresh, Hybrid table hoặc tối ưu nguồn trước khi chọn DirectQuery.

## 5. Source group và quan hệ giữa các bảng

Một khái niệm quan trọng trong composite model là **source group**. Các bảng có thể được nhóm theo nguồn dữ liệu hoặc nhóm lưu trữ mà engine có thể xử lý cùng nhau. Quan hệ giữa hai bảng trong cùng source group thường có thể được xử lý như quan hệ thông thường; quan hệ giữa các source group khác nhau có thể trở thành limited relationship.

### 5.1. Ví dụ cùng nguồn và khác nguồn

Giả sử:

- FactSales_DQ kết nối SQL Server `SalesDW`.
- DimStore_Dual cũng đến từ `SalesDW`.
- Budget_Import được nạp từ Excel trên SharePoint.

Quan hệ:

- DimStore_Dual ↔ FactSales_DQ có thể được xử lý trong cùng source group nếu nguồn và cấu hình tương thích.
- DimStore_Dual ↔ Budget_Import có thể dùng đường Import của bảng Dual khi truy vấn cùng bảng Import; đây là một trong các mục đích của Dual và không nên tự động kết luận relationship là limited.
- FactSales_DQ ↔ Budget_Import nếu nối trực tiếp là quan hệ giữa các source group khác nhau và có thể là limited relationship; thiết kế star schema thường dùng dimension chung thay vì nối hai fact trực tiếp.

Không chỉ dựa vào tên máy chủ. Cần kiểm tra connection, source group và storage mode thực tế trong model.

### 5.2. Limited relationship là gì?

Limited relationship là quan hệ mà engine không thể xử lý như quan hệ regular thông thường. Trường hợp thường gặp là hai bảng nằm ở source group khác nhau; quan hệ many-to-many cũng thuộc nhóm quan hệ giới hạn ngay cả khi không phải quan hệ chéo nguồn.

Các hệ quả cần lưu ý:

- Phép nối có thể được thực hiện ở thời điểm truy vấn thay vì được xử lý hoàn toàn trong một nguồn.
- Có thể phát sinh truyền dữ liệu hoặc xử lý trung gian, làm truy vấn chậm hơn.
- Ngữ nghĩa xử lý hàng không khớp khóa khác với regular relationship trong một số phép truy vấn.
- Table expansion không hoạt động qua limited relationship như với regular relationship.
- Một số biểu thức DAX và truy vấn nhóm có thể cho kết quả khác kỳ vọng nếu người thiết kế giả định quan hệ regular.

Với truy vấn nhóm qua limited relationship, cần chú ý hành vi inner join: các khóa không khớp có thể không xuất hiện như cách người dùng mong đợi từ một dimension có blank/unknown member. Hãy kiểm tra cả khóa thiếu ở fact, khóa thừa ở dimension và dòng không khớp sau khi lọc.

### 5.3. Kiểm tra quan hệ trong Model view

Với từng relationship, xác minh:

- Cột khóa ở hai đầu có cùng ý nghĩa, định dạng và kiểu dữ liệu.
- Phía one thực sự duy nhất.
- Cardinality là One-to-many hoặc Many-to-one theo grain.
- Cross-filter direction là Single trừ khi có lý do nghiệp vụ rõ ràng để dùng Both.
- Relationship đang Active hay Inactive.
- Quan hệ có đi qua source group khác nhau không.
- Có khóa null, blank, orphan hoặc nhiều dòng ở dimension không.

Không bật Both để sửa một lỗi lọc chưa hiểu rõ. Cross-filter hai chiều có thể tạo đường lọc mơ hồ, làm tăng chi phí tính toán và gây kết quả khó giải thích.

### 5.4. Khóa không khớp giữa các nguồn

Ví dụ Budget_Import lưu StoreCode là `HCM-01`, còn FactSales_DQ dùng `HCM01`. Hai mã có thể cùng chỉ một cửa hàng nhưng relationship không thể tự suy ra điều đó.

Hãy chuẩn hóa mã trước khi đưa vào model:

- Dùng mapping dimension có chủ sở hữu.
- Chuẩn hóa kiểu dữ liệu và khoảng trắng.
- Không loại bỏ ký tự chỉ để hai chuỗi trông giống nhau nếu ký tự đó mang ý nghĩa.
- Tạo query kiểm tra unmatched keys.
- Đối chiếu số dòng và tổng tiền của các dòng không khớp.

### 5.5. Bảng kiểm tra khóa không khớp

Ví dụ query M kiểm tra khóa cửa hàng từ bảng Budget không có trong dimension chuẩn:

~~~powerquery
let
    BudgetKeys = Table.Distinct(
        Table.SelectColumns(Budget, {"StoreCode"})
    ),

    DimensionKeys = Table.Distinct(
        Table.SelectColumns(DimStore, {"StoreCode"})
    ),

    Unmatched = Table.NestedJoin(
        BudgetKeys,
        {"StoreCode"},
        DimensionKeys,
        {"StoreCode"},
        "MatchedStore",
        JoinKind.LeftAnti
    )
in
    Unmatched
~~~

Nếu Budget là query Import và DimStore là Dual/DirectQuery, việc kiểm tra M này diễn ra ở Power Query trong quá trình refresh; nó không thay thế kiểm thử relationship trong semantic model. Query chỉ minh họa cách tìm khóa thiếu trước khi load.

### 5.6. Mở rộng Power BI semantic model hoặc Analysis Services model

Một trường hợp composite model khác là kết nối đến Power BI semantic model hoặc Analysis Services bằng DirectQuery, sau đó thêm bảng local từ Excel, SQL hoặc nguồn khác. Cách làm này cho phép tái sử dụng measure, dimension và logic đã được quản trị ở remote model, đồng thời bổ sung dữ liệu phục vụ một báo cáo riêng.

Phân biệt hai cách kết nối:

- **Live connection:** báo cáo dùng trực tiếp semantic model từ xa, không có local model để thêm bảng và relationship mới theo cách composite model.
- **DirectQuery to semantic model/Analysis Services với local model:** người phát triển tạo local model, có thể thêm local tables và measures, rồi kết hợp với các bảng remote được truy vấn từ model gốc.

Khi mở rộng remote model:

- Remote tables và measure vẫn phụ thuộc model gốc, quyền truy cập và trạng thái dịch vụ của model đó.
- Relationship giữa bảng remote và bảng local có thể là limited relationship; kiểm tra grain, khóa và ngữ nghĩa truy vấn.
- Query có thể đi qua nhiều lớp semantic model, làm tăng độ trễ và khó xác định điểm nghẽn.
- RLS và danh tính người dùng cần được kiểm tra ở cả local model lẫn remote model.
- Thay đổi tên cột, measure hoặc relationship ở remote model có thể ảnh hưởng local model; cần quy trình quản lý phiên bản và kiểm thử sau khi cập nhật.

Không sao chép lại toàn bộ measure của remote model chỉ để tránh hiểu cấu trúc. Hãy xác định rõ logic nào là chuẩn dùng chung, logic nào chỉ thuộc báo cáo local, và ai chịu trách nhiệm thay đổi từng phần.


## 6. Thiết kế ví dụ composite model cho báo cáo bán hàng và ngân sách

Một mô hình tốt bắt đầu từ grain và câu hỏi phân tích, sau đó mới chọn storage mode.

### 6.1. Grain và bảng

| Bảng | Grain | Nguồn | Chế độ đề xuất |
|---|---|---|---|
| FactSales_DQ | Một dòng mỗi order line | SQL Server SalesDW | DirectQuery |
| Budget_Import | Một dòng mỗi cửa hàng × tháng × phiên bản ngân sách | Excel/SharePoint | Import |
| DimStore | Một dòng mỗi cửa hàng | SQL Server SalesDW | Dual |
| DimMonth | Một dòng mỗi tháng | SQL Server SalesDW | Dual |
| DimProduct | Một dòng mỗi sản phẩm | SQL Server SalesDW | Dual |
| SalesAgg | Một dòng mỗi cửa hàng × sản phẩm × tháng | SQL Server SalesDW | Import |

Các khóa phải được thống nhất trước khi tạo relationship:

- StoreKey là khóa thay thế duy nhất của DimStore.
- MonthKey có dạng số nguyên YYYYMM, ví dụ 202611.
- ProductKey là khóa thay thế duy nhất của DimProduct.
- FactSales_DQ và SalesAgg dùng cùng định nghĩa doanh thu thuần và cùng đơn vị.
- Budget_Import có cùng phạm vi cửa hàng và tháng với báo cáo doanh thu.

### 6.2. Sơ đồ quan hệ mong muốn

~~~mermaid
flowchart TB
    DS["DimStore<br/>Dual"] --> FS["FactSales_DQ<br/>DirectQuery"]
    DM["DimMonth<br/>Dual"] --> FS
    DP["DimProduct<br/>Dual"] --> FS
    DS --> BU["Budget_Import<br/>Import"]
    DM --> BU
    DS --> AG["SalesAgg<br/>Import"]
    DM --> AG
    DP --> AG
~~~

Dùng quan hệ một chiều từ dimension xuống fact:

- DimStore[StoreKey] 1 → * FactSales_DQ[StoreKey]
- DimMonth[MonthKey] 1 → * FactSales_DQ[MonthKey]
- DimProduct[ProductKey] 1 → * FactSales_DQ[ProductKey]
- DimStore[StoreKey] 1 → * Budget_Import[StoreKey]
- DimMonth[MonthKey] 1 → * Budget_Import[MonthKey]
- Các dimension tương ứng lọc SalesAgg theo khóa.

Mô hình này giữ các bảng fact riêng biệt, dùng dimension chung để so sánh Sales và Budget. Không nối FactSales trực tiếp với Budget bằng relationship many-to-many chỉ để có thể đặt hai measure lên cùng biểu đồ.

### 6.3. Vì sao chọn Dual cho dimension?

DimStore và DimMonth nằm cùng nguồn SQL Server với FactSales_DQ. Đặt chúng ở Dual có thể giúp engine dùng bản cache khi truy vấn cùng các bảng Import như Budget_Import hoặc SalesAgg, đồng thời dùng đường DirectQuery khi truy vấn cùng fact DirectQuery tương ứng.

Điều kiện cần kiểm tra:

- Nguồn dimension và fact DirectQuery thực sự tương thích để thuộc cùng source group.
- Dimension có khóa duy nhất và quan hệ đúng cardinality.
- Bản cache của dimension được refresh khi danh mục thay đổi.
- Truy vấn đại diện cho cả Import và DirectQuery cho kết quả giống nhau.
- Không có biến đổi hoặc tính năng khiến storage mode Dual không phù hợp.

Nếu dimension chỉ được Import và liên kết với fact DirectQuery ở source group khác, quan hệ có thể là limited. Dual là một cách thiết kế để giảm trường hợp này khi bảng dimension đến từ cùng nguồn với fact DirectQuery; không phải cách chữa mọi quan hệ chéo nguồn.

## 7. Đánh giá Dual và limited relationship trong mô hình thực tế

### 7.1. Ba tình huống cần phân biệt

| Tình huống | Cách xử lý có thể xảy ra | Điểm cần đánh giá |
|---|---|---|
| Fact và dimension DirectQuery cùng nguồn | Quan hệ thường có thể được xử lý trong nguồn | Kiểm tra query folding và SQL phát sinh |
| Dimension Dual cùng nguồn với fact DirectQuery | Dimension có thể chuyển sang đường DirectQuery trong truy vấn phù hợp | Kiểm tra source group và hành vi thực tế |
| Dimension Import từ nguồn khác với fact DirectQuery | Có thể hình thành limited relationship | Kiểm tra hiệu năng, unmatched keys và ngữ nghĩa truy vấn |

Dual không biến hai nguồn dữ liệu độc lập thành một nguồn. Nếu FactSales đến từ SQL Server và một bảng dimension khác đến từ file Excel rồi được đặt Import, relationship giữa chúng vẫn có thể cần xử lý chéo source group.

### 7.2. Dấu hiệu limited relationship ảnh hưởng báo cáo

- Visual trả về ít nhóm hơn dự kiến khi khóa ở hai phía không khớp.
- Một số dòng dimension không xuất hiện trong truy vấn có nhóm.
- Measure tổng có vẻ đúng nhưng drill-down theo thuộc tính dimension bị thiếu nhóm.
- Truy vấn có nhiều bước xử lý trung gian và chậm khi số khóa lớn.
- Kết quả giữa truy vấn chỉ dùng Import và truy vấn kết hợp Import/DirectQuery khác nhau.

Không kết luận limited relationship là lỗi. Nó là một đặc tính của cách engine xử lý quan hệ trong một số mô hình kết hợp. Cần kiểm tra xem đặc tính đó có phù hợp với grain, số lượng khóa và ngữ nghĩa báo cáo hay không.

### 7.3. Kiểm tra orphan keys

Với mỗi fact, cần có kiểm tra khóa không tìm thấy dimension. Nếu nguồn là SQL, có thể kiểm tra ở nguồn bằng anti-join; nếu dữ liệu đã nạp vào Power Query, dùng Merge với Left Anti để tạo bảng ngoại lệ.

Ví dụ kiểm tra khóa cửa hàng ở fact:

~~~sql
SELECT DISTINCT f.StoreKey
FROM dbo.FactSales AS f
LEFT JOIN dbo.DimStore AS d
    ON f.StoreKey = d.StoreKey
WHERE d.StoreKey IS NULL;
~~~

Kết quả phải được phân loại:

- Khóa thật sự sai hoặc thiếu dimension.
- Cửa hàng mới chưa được đồng bộ dimension.
- Mã khóa khác kiểu dữ liệu hoặc khác quy tắc chuẩn hóa.
- Dòng giao dịch được phép không gắn cửa hàng theo quy tắc nghiệp vụ.

Không tự loại dòng orphan trước khi xác định tác động đến tổng KPI.

## 8. Dùng bảng tổng hợp Import để tăng tốc DirectQuery

Một kỹ thuật quan trọng trong composite model là tạo bảng tổng hợp Import cho các truy vấn phổ biến, trong khi vẫn giữ bảng chi tiết ở DirectQuery để drill-through.

### 8.1. Ví dụ SalesAgg

FactSales_DQ có hàng trăm triệu order line. Hầu hết người dùng xem doanh thu theo tháng, cửa hàng và sản phẩm; chỉ một số ít cần mở chi tiết đơn hàng.

Có thể tạo SalesAgg ở SQL hoặc Power Query với grain:

`StoreKey × MonthKey × ProductKey`

Các measure tổng hợp:

- NetTotal_kVND = tổng Net_kVND.
- QtyTotal = tổng Qty.
- LineCount = số dòng order line.

Ví dụ SQL tạo bảng tổng hợp ở nguồn:

~~~sql
SELECT
    StoreKey,
    MonthKey,
    ProductKey,
    SUM(Net_kVND) AS NetTotal_kVND,
    SUM(Qty) AS QtyTotal,
    COUNT_BIG(*) AS LineCount
FROM dbo.FactSales
GROUP BY
    StoreKey,
    MonthKey,
    ProductKey;
~~~

Đưa SalesAgg vào model ở chế độ Import. Khi cấu hình Manage Aggregations, ánh xạ:

| Bảng tổng hợp | Cột | Summarization | Bảng chi tiết |
|---|---|---|---|
| SalesAgg | StoreKey | GroupBy | FactSales_DQ[StoreKey] |
| SalesAgg | MonthKey | GroupBy | FactSales_DQ[MonthKey] |
| SalesAgg | ProductKey | GroupBy | FactSales_DQ[ProductKey] |
| SalesAgg | NetTotal_kVND | Sum | FactSales_DQ[Net_kVND] |
| SalesAgg | QtyTotal | Sum | FactSales_DQ[Qty] |
| SalesAgg | LineCount | Count table rows | FactSales_DQ |

Tên lựa chọn trong giao diện Manage Aggregations có thể khác đôi chút theo loại cột và phiên bản Desktop; phải đối chiếu đúng cột nguồn và loại tổng hợp được hỗ trợ.

### 8.2. Điều kiện để aggregation được sử dụng

- Bảng tổng hợp phải có grain bằng hoặc thô hơn truy vấn mà người dùng yêu cầu.
- Các cột GroupBy phải khớp khóa của bảng chi tiết.
- Measure phải có phép tổng hợp tương thích với mapping.
- Relationship từ dimension đến bảng tổng hợp phải đúng.
- Bảng tổng hợp phải được refresh đúng lịch và cùng phạm vi dữ liệu với fact chi tiết.
- Không để một measure lấy từ bảng tổng hợp và bảng chi tiết cộng chồng cùng một tập giao dịch.

Khi truy vấn cần cấp chi tiết thấp hơn grain của SalesAgg, Power BI phải dùng bảng chi tiết DirectQuery. Ví dụ SalesAgg theo tháng không thể trả lời chính xác một câu hỏi theo từng ngày nếu không có khóa ngày trong grain tổng hợp.

### 8.3. Đánh giá lợi ích bằng truy vấn đại diện

So sánh cùng một visual trước và sau khi cấu hình aggregation:

- Doanh thu theo tháng.
- Doanh thu theo cửa hàng và tháng.
- Doanh thu theo sản phẩm.
- Drill-through xuống OrderID.
- Bộ lọc theo một thuộc tính không có trong SalesAgg.

Nếu truy vấn theo tháng dùng SalesAgg, thời gian phản hồi và số truy vấn nguồn thường giảm. Khi drill-through theo OrderID, truy vấn vẫn cần FactSales_DQ. Đo cả hai đường để chắc chắn aggregation giúp truy vấn tổng hợp mà không làm hỏng chi tiết.

## 9. Viết measure và đánh giá kết quả giữa các chế độ

Measure DAX không cần đổi chỉ vì bảng dùng Import hay DirectQuery, nhưng cách engine thực thi truy vấn có thể khác. Hãy viết measure theo định nghĩa nghiệp vụ rồi đánh giá truy vấn phát sinh.

### 9.1. Measure doanh thu và ngân sách

~~~dax
Net Sales (kVND) =
SUM ( FactSales_DQ[Net_kVND] )
~~~

~~~dax
Budget (kVND) =
SUM ( Budget_Import[Budget_kVND] )
~~~

~~~dax
Sales vs Budget % =
DIVIDE (
    [Net Sales (kVND)] - [Budget (kVND)],
    [Budget (kVND)]
)
~~~

Giả sử một cửa hàng trong tháng có Net Sales 1.250 nghìn VND và Budget 1.000 nghìn VND:

- Chênh lệch = 250 nghìn VND.
- Tỷ lệ vượt ngân sách = 250 / 1.000 = 25%.

Phép so sánh chỉ có ý nghĩa khi Sales và Budget cùng phạm vi cửa hàng, tháng, phiên bản ngân sách, tiền tệ và quy tắc ghi nhận. Nếu Budget có nhiều phiên bản, phải lọc đúng PlanVersion trước khi so sánh.

### 9.2. Đếm số đơn hàng

Nếu FactSales ở grain order line, không dùng COUNTROWS để đại diện số đơn hàng khi một đơn có nhiều dòng sản phẩm.

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales_DQ[OrderID] )
~~~

Kiểm tra OrderID có null hoặc trùng không hợp lệ theo nguồn. Nếu đơn hàng được chia thành nhiều dòng, distinct count là lựa chọn phù hợp hơn số dòng; nếu nguồn có nhiều hệ thống dùng ID trùng nhau, cần khóa đơn toàn cục như SourceSystem + OrderID.

### 9.3. Tách measure để kiểm tra nguồn

Khi kết quả bất thường, tạo measure chẩn đoán:

~~~dax
Sales Rows =
COUNTROWS ( FactSales_DQ )
~~~

~~~dax
Sales Stores =
DISTINCTCOUNT ( FactSales_DQ[StoreKey] )
~~~

~~~dax
Budget Rows =
COUNTROWS ( Budget_Import )
~~~

~~~dax
Budget Stores =
DISTINCTCOUNT ( Budget_Import[StoreKey] )
~~~

Dùng bảng kiểm tra với MonthKey và StoreKey để so sánh số dòng, số cửa hàng, Sales, Budget và variance. Nếu một dimension lọc Sales nhưng không lọc Budget, kiểm tra relationship, storage mode, khóa và chiều lọc trước khi sửa measure.

### 9.4. Không dùng DAX để che lỗi quan hệ

Các hàm như TREATAS, CROSSFILTER hoặc USERELATIONSHIP có thể hữu ích trong trường hợp được thiết kế có chủ đích, nhưng không nên dùng để che khóa không khớp hoặc mô hình fact-to-fact thiếu dimension chung.

Trước khi viết measure đặc biệt, xác nhận:

- Grain của từng fact.
- Khóa dùng để truyền filter.
- Relationship đang active.
- Bộ lọc có đi qua limited relationship không.
- Có duplicate key hoặc orphan key không.
- Tổng measure khi không có slicer có khớp nguồn không.


## 10. Đo hiệu năng mô hình kết hợp

Không đánh giá mô hình chỉ bằng cảm giác visual tải nhanh hay chậm. Cần đo cùng một bộ lọc, cùng dữ liệu và cùng điều kiện cache.

### 10.1. Quy trình dùng Performance Analyzer

Trong Power BI Desktop:

1. Mở báo cáo và chọn **View → Performance Analyzer**.
2. Bấm **Start recording**.
3. Dùng **Refresh visuals** hoặc thao tác một visual cần đo.
4. Ghi thời gian từng visual.
5. Mở chi tiết để xem DAX query, DirectQuery query và thời gian hiển thị nếu có.
6. Copy DAX query để phân tích sâu khi cần.
7. Lặp lại với các bộ lọc đại diện và sau khi thay đổi model.

Các thành phần thời gian giúp xác định hướng điều tra:

- **DAX query:** thời gian engine xử lý truy vấn semantic model.
- **DirectQuery:** thời gian liên quan đến truy vấn nguồn.
- **Visual display:** thời gian dựng và hiển thị visual.
- **Other:** phần thời gian còn lại, có thể gồm công việc giao diện hoặc xử lý phụ.

Tên và cách phân tách thành phần có thể khác theo phiên bản Power BI Desktop. Hãy ghi nhận cả tổng thời gian và thành phần chi tiết, không chỉ nhìn một chỉ số.

### 10.2. Phân biệt điểm nghẽn

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| DirectQuery time cao | SQL chậm, gateway, mạng, nguồn quá tải | Xem SQL phát sinh, execution plan và tài nguyên nguồn |
| DAX query time cao | Measure phức tạp, relationship, cardinality lớn | DAX Studio, query plan, model design |
| Visual display cao | Visual quá nhiều điểm dữ liệu hoặc quá nhiều thành phần | Giảm số điểm, đổi loại visual, giảm visual trên trang |
| Mọi visual cùng chậm | Gateway, capacity, nguồn hoặc mô hình chung | Kiểm tra log, concurrency, capacity và refresh |
| Chỉ visual có dimension chéo nguồn chậm | Limited relationship hoặc truyền tập khóa lớn | Đo lại với dimension Dual/Import và thiết kế khác |

### 10.3. Kiểm tra truy vấn ở nguồn

Với DirectQuery, hãy làm việc cùng DBA hoặc chủ nguồn để kiểm tra:

- SQL được Power BI phát sinh có sử dụng index không?
- Điều kiện lọc có đẩy xuống nguồn (query folding/pushdown) được không?
- Có scan toàn bảng, join nhiều bảng hoặc sort lớn không?
- Thời gian chờ khóa, CPU, I/O và số truy vấn đồng thời ra sao?
- Một thao tác slicer có phát sinh nhiều truy vấn hơn dự kiến không?
- Truy vấn có truyền danh sách khóa lớn từ một source group khác không?

Nếu dùng SQL Server, có thể xem execution plan và Query Store theo quyền được cấp. Không thay đổi index hoặc cấu trúc production nếu chưa qua quy trình quản trị dữ liệu.

### 10.4. Đo trong điều kiện có thể so sánh

Khi so Import với DirectQuery hoặc Dual:

- Dùng cùng một trang báo cáo và cùng bộ lọc.
- Ghi rõ số dòng và thời điểm snapshot.
- Chạy nhiều lần để nhận diện lần đầu làm nóng cache.
- Ghi riêng thời gian cold/warm nếu có thể kiểm soát.
- Không so kết quả khi một bên đã cache còn bên kia vừa khởi tạo kết nối.
- Kiểm tra đồng thời ít nhất một truy vấn tổng hợp và một truy vấn chi tiết.

Đừng chỉ tối ưu cho một visual demo. Một mô hình quản trị cần chịu được cách người dùng lọc, drill, export và mở nhiều trang thực tế.

## 11. Kiểm soát refresh, cache và độ mới dữ liệu

Composite model có thể chứa bảng Import, Dual và DirectQuery; mỗi nhóm có cách cập nhật khác nhau.

### 11.1. Refresh theo storage mode

| Thành phần | Điều gì được cập nhật? | Cần theo dõi |
|---|---|---|
| Import | Dữ liệu trong partition/cache của model | Lịch refresh, thời gian, lỗi và watermark |
| DirectQuery | Dữ liệu được truy vấn từ nguồn khi cần | Tính sẵn sàng nguồn, gateway, cache và SLA |
| Dual | Bản cache được refresh; truy vấn có thể dùng cache hoặc nguồn | Đồng bộ dimension và đường truy vấn |
| Hybrid | Partition Import và partition DirectQuery theo cấu hình | Ranh giới partition, late-arriving data, refresh policy |
| Direct Lake | Metadata và trạng thái truy cập dữ liệu OneLake theo cơ chế Direct Lake | Fabric capacity, trạng thái delta/metadata và fallback nếu có |

Refresh semantic model không có nghĩa DirectQuery được sao chép vào Import. Tuy vậy, DirectQuery vẫn phụ thuộc vào kết nối và nguồn ở thời điểm truy vấn. Cache có thể làm người dùng thấy dữ liệu cũ hơn snapshot nguồn.

### 11.2. Định nghĩa SLA độ mới

Ví dụ SLA cho báo cáo bán hàng:

- Giao dịch ở FactSales_DQ: mục tiêu hiển thị trong vài phút sau khi ghi vào SQL, trong giới hạn cache và thời gian truy vấn.
- Budget_Import: refresh sau khi file ngân sách được phê duyệt, tối đa một lần mỗi ngày.
- DimStore_Dual: refresh cache sau khi có cửa hàng mới hoặc thay đổi thuộc tính.
- SalesAgg_Import: refresh sau khi pipeline tổng hợp hoàn tất và đối soát với fact.

Các mốc trên chỉ là ví dụ. Chủ nghiệp vụ cần phê duyệt SLA, định nghĩa thời điểm dữ liệu sẵn sàng và cách thông báo khi trễ.

### 11.3. Watermark và dấu thời gian cập nhật

Nên lưu thông tin vận hành để người xem biết dữ liệu được cập nhật đến đâu:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| SourceMaxOrderDate | 2026-12-14 | Ngày nghiệp vụ mới nhất ở nguồn |
| ImportRefreshAt | 2026-12-15 06:00 | Thời điểm refresh Import hoàn tất |
| BudgetVersion | FY2026-R2 | Phiên bản ngân sách |
| AggregationRefreshAt | 2026-12-15 06:10 | Thời điểm cập nhật SalesAgg |
| ModelBuildVersion | 1.8.0 | Phiên bản semantic model |

Không hiển thị một timestamp chung rồi gọi là Last Updated nếu các bảng được cập nhật theo lịch khác nhau. Một trang báo cáo có thể hiển thị thời điểm cập nhật theo nguồn hoặc theo tập dữ liệu quan trọng.

## 12. Bảo mật, gateway và Row-Level Security

Mô hình kết hợp tạo thêm đường đi của dữ liệu và danh tính người dùng. Cần đánh giá bảo mật ở cả semantic model lẫn nguồn bên ngoài.

### 12.1. Gateway và thông tin xác thực

Với nguồn on-premises:

- Cấu hình gateway cluster phù hợp và có người phụ trách.
- Gán đúng data source trong gateway cho semantic model.
- Kiểm tra credential, quyền đọc và trạng thái gateway.
- Xác định nguồn nào cần gateway khi refresh Import và nguồn nào cần gateway khi truy vấn DirectQuery.
- Theo dõi gateway CPU, bộ nhớ, hàng đợi và lỗi kết nối.
- Không lưu mật khẩu trong file Power BI hoặc tài liệu chia sẻ.

Với nguồn cloud, kiểm tra credential, OAuth consent, quyền truy cập và chính sách tenant. Một nguồn hoạt động trong Desktop chưa chắc đã được cấu hình đúng trong Power BI Service.

### 12.2. Row-Level Security

RLS phải được kiểm tra trên từng đường relationship và từng storage mode:

- Tạo role theo dimension bảo mật như DimStore hoặc DimRegion.
- Kiểm tra filter có truyền đến tất cả fact liên quan không.
- Kiểm tra cả Sales và Budget để tránh người dùng thấy doanh thu nhưng không được lọc ngân sách theo cùng phạm vi.
- Kiểm thử khóa orphan và blank để tránh dòng dữ liệu lọt ra ngoài phạm vi.
- Dùng **View as** trong Desktop và kiểm tra lại trong Service với tài khoản thử nghiệm.

Nếu mô hình sử dụng DirectQuery đến Power BI semantic model hoặc Analysis Services, cần kiểm tra danh tính, quyền ở model từ xa và cách RLS được thực thi qua chuỗi mô hình. Không giả định role ở local model tự thay thế toàn bộ chính sách của remote model.

### 12.3. Kiểm tra quyền ở nguồn

RLS trong Power BI không tự bảo vệ nguồn nếu người dùng hoặc ứng dụng có một đường truy cập khác. Cần xác định:

- DirectQuery dùng credential dùng chung hay SSO.
- Nguồn có áp dụng row-level security riêng không.
- Danh tính thực thi query là ai.
- Người dùng có thể truy cập trực tiếp database/file nguồn không.
- Gateway/service principal được cấp quyền tối thiểu nào.

Không đưa dữ liệu nhạy cảm vào Import chỉ vì DirectQuery đang khó cấu hình. Chọn phương án phù hợp với chính sách phân loại dữ liệu và quyền truy cập của tổ chức.

## 13. Quy trình đánh giá mô hình trước phát hành

Thực hiện đánh giá theo trình tự để không tối ưu một phần mà bỏ sót sai lệch nghiệp vụ.

### Bước 1 — Chốt câu hỏi và grain

- Viết câu hỏi báo cáo chính.
- Xác định grain của từng fact.
- Xác định dimension dùng chung.
- Định nghĩa KPI, đơn vị, kỳ, trạng thái và phiên bản dữ liệu.

### Bước 2 — Lập bản đồ storage mode

Tạo danh sách bảng, nguồn, storage mode, source group và lý do chọn. Với mỗi bảng, ghi rõ có cần độ mới gần thời gian thực hay không và có thể Import toàn bộ hay theo partition.

### Bước 3 — Kiểm tra relationship

- Kiểm tra khóa duy nhất phía one.
- Kiểm tra orphan keys ở fact.
- Kiểm tra cardinality và cross-filter direction.
- Xác định limited relationships.
- Kiểm tra Dual có cùng nguồn tương thích với fact DirectQuery hay không.

### Bước 4 — Đo truy vấn đại diện

Chọn ít nhất:

- Một visual tổng doanh thu theo tháng.
- Một visual phân tích cửa hàng và sản phẩm.
- Một truy vấn drill-through theo đơn hàng.
- Một trang so sánh Sales với Budget.
- Một trường hợp lọc qua dimension có quan hệ chéo source group.

Dùng Performance Analyzer và công cụ giám sát nguồn để ghi lại thời gian, số truy vấn và tải nguồn.

### Bước 5 — Kiểm tra aggregation và cache

- Xác nhận truy vấn tổng hợp có thể dùng SalesAgg.
- Xác nhận drill-through dùng fact chi tiết.
- So sánh kết quả measure giữa aggregation và truy vấn chi tiết.
- Kiểm tra sau refresh, không chỉ trước refresh.
- Kiểm tra cache lạnh và cache ấm nếu có thể.

### Bước 6 — Kiểm tra bảo mật và vận hành

- Kiểm tra RLS bằng từng role.
- Kiểm tra credential và gateway.
- Kiểm tra lịch refresh, cảnh báo lỗi và người sở hữu.
- Kiểm tra watermark và thông tin độ mới dữ liệu.
- Ghi lại giới hạn, capacity và SLA đã được phê duyệt.

### Bước 7 — Phê duyệt và triển khai

Chỉ phát hành khi chủ nghiệp vụ xác nhận KPI, chủ dữ liệu xác nhận nguồn và schema, người quản trị xác nhận quyền/capacity, và kết quả performance test đạt ngưỡng đã thống nhất.

## 14. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | FactSales_DQ truy vấn tổng theo tháng | Kết quả khớp SQL nguồn |
| **AC-02** | Budget_Import truy vấn theo tháng | Kết quả khớp file ngân sách đã duyệt |
| **AC-03** | Lọc DimStore | Cùng một StoreKey lọc đúng Sales và Budget |
| **AC-04** | Lọc DimMonth | Cùng một MonthKey lọc đúng hai fact |
| **AC-05** | Đổi dimension từ Import sang Dual | Kết quả nghiệp vụ không đổi |
| **AC-06** | Dimension và fact DirectQuery cùng nguồn | Quan hệ và truy vấn nguồn hoạt động đúng |
| **AC-07** | Dimension Import khác nguồn với fact DirectQuery | Limited relationship được nhận diện và kiểm thử |
| **AC-08** | Fact có StoreKey không tồn tại trong DimStore | Dòng orphan được phát hiện và phân loại |
| **AC-09** | StoreCode có khoảng trắng/khác định dạng | Mapping chuẩn hóa đúng, không gộp nhầm mã |
| **AC-10** | Visual dùng SalesAgg | Trả tổng đúng và truy vấn được aggregation |
| **AC-11** | Drill-through theo OrderID | Dùng fact chi tiết và trả đúng order line |
| **AC-12** | Query cần ngày trong khi SalesAgg chỉ có tháng | Engine dùng fact chi tiết hoặc kết quả được cảnh báo theo grain |
| **AC-13** | Refresh Import sau khi cập nhật Budget | Budget mới được phản ánh và version đúng |
| **AC-14** | Dữ liệu DirectQuery mới phát sinh | Thời điểm hiển thị nằm trong SLA đã duyệt, xét cache |
| **AC-15** | Gateway mất kết nối | Báo lỗi rõ, không hiển thị dữ liệu cũ như mới |
| **AC-16** | RLS theo Store | Người dùng chỉ thấy cửa hàng được cấp quyền |
| **AC-17** | RLS khi dùng Sales và Budget | Cả hai fact tuân thủ cùng phạm vi quyền |
| **AC-18** | Kiểm tra role trên Service | Quyền remote source và local model hoạt động đúng |
| **AC-19** | Nhiều visual cùng truy vấn DirectQuery | Nguồn chịu được tải đồng thời theo SLA |
| **AC-20** | So Performance Analyzer trước/sau aggregation | Truy vấn tổng hợp cải thiện, kết quả không đổi |
| **AC-21** | Cache lạnh và cache ấm | Thời gian và khác biệt cache được ghi nhận |
| **AC-22** | Refresh SalesAgg chậm hơn fact | Watermark cảnh báo trạng thái chưa đồng bộ |
| **AC-23** | Thêm dimension member mới | Cache Dual và relationship được cập nhật đúng |
| **AC-24** | Deploy model sang Service | Credential, gateway, RLS và refresh hoạt động như môi trường thử nghiệm |

Mỗi ca cần lưu model version, nguồn snapshot, bộ lọc, role người dùng, thời điểm chạy, kết quả kỳ vọng, kết quả thực tế và PASS/FAIL. Kiểm thử hiệu năng cần ghi rõ số lần chạy và trạng thái cache; không lấy một lần chạy duy nhất làm kết luận.

## 15. Bài tập thực hành độc lập

Một doanh nghiệp bán lẻ muốn xây dựng báo cáo so sánh doanh thu thực tế với ngân sách theo cửa hàng và tháng.

Nguồn dữ liệu:

- FactSales nằm trong SQL Server, có hàng trăm triệu order line và được cập nhật liên tục.
- Budget là Excel Table trên SharePoint, mỗi dòng là một StoreKey × MonthKey × PlanVersion.
- DimStore và DimMonth nằm trong cùng SQL Server với FactSales.
- SalesAgg là bảng tổng hợp theo StoreKey × MonthKey, cập nhật mỗi giờ.

Người dùng cần xem tổng doanh thu và ngân sách theo tháng, lọc cửa hàng, đồng thời drill-through đến đơn hàng khi cần. Ngân sách được phê duyệt theo phiên bản; người dùng chỉ được xem các cửa hàng thuộc phạm vi phân quyền.

### Yêu cầu

1. Xác định grain của FactSales, Budget và SalesAgg.
2. Chọn storage mode cho từng bảng và giải thích lý do.
3. Vẽ sơ đồ relationship theo mô hình star schema.
4. Giải thích vì sao DimStore và DimMonth có thể cân nhắc Dual.
5. Nêu trường hợp nào xuất hiện limited relationship và rủi ro khi dùng khóa không khớp.
6. Đề xuất mapping Manage Aggregations cho SalesAgg.
7. Viết measure Sales, Budget và Sales vs Budget %.
8. Xác định các truy vấn cần dùng SalesAgg và các truy vấn cần fact chi tiết.
9. Thiết kế kiểm thử RLS và gateway.
10. Đề xuất SLA cho refresh Budget, cache dimension và truy vấn DirectQuery.

### Dữ kiện tự đối chiếu

Một cửa hàng trong tháng có:

- Net Sales = 1.250 nghìn VND.
- Budget phiên bản đã duyệt = 1.000 nghìn VND.

Kết quả:

- Chênh lệch = 250 nghìn VND.
- Sales vs Budget = 25%.

Nếu measure trả về tỷ lệ khác, kiểm tra PlanVersion, phạm vi tháng/cửa hàng, khóa relationship và đơn vị trước khi sửa DAX.

## 16. Checklist trước khi phát hành và ghi nhớ

### 16.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Grain** | Grain từng fact và aggregation được mô tả rõ |
| **Storage mode** | Import/DirectQuery/Dual/Hybrid được chọn theo SLA và mẫu truy vấn |
| **Source group** | Nguồn và source group của từng bảng đã được xác định |
| **Relationships** | Cardinality, active state và filter direction đúng |
| **Limited relationships** | Được nhận diện và kiểm tra ngữ nghĩa/hiệu năng |
| **Keys** | Không còn orphan key chưa xử lý |
| **Dual** | Chỉ dùng khi nguồn và cách truy vấn tương thích |
| **Aggregations** | Mapping đúng grain, measure và khóa |
| **DAX** | KPI khớp nguồn và cùng phạm vi so sánh |
| **Performance** | Có số đo truy vấn tổng hợp, chi tiết và cross-source |
| **Refresh** | SLA, lịch, watermark và cảnh báo rõ ràng |
| **Gateway** | Credential, kết nối và người sở hữu được xác nhận |
| **RLS** | Role kiểm thử ở Desktop và Service |
| **Capacity** | Tài nguyên và giấy phép đáp ứng yêu cầu đã duyệt |
| **Approval** | Chủ nghiệp vụ, chủ dữ liệu và quản trị hệ thống phê duyệt |

### 16.2. Ghi nhớ

Composite model cho phép kết hợp Import, DirectQuery và Dual trong cùng semantic model để cân bằng hiệu năng, độ mới và khả năng mở rộng. Import thường phù hợp với dữ liệu nhỏ, ổn định và bảng tổng hợp; DirectQuery phù hợp với dữ liệu lớn hoặc cần truy vấn nguồn; Dual hữu ích cho dimension dùng chung giữa bảng Import và DirectQuery khi nguồn tương thích. Hybrid table kết hợp partition Import và DirectQuery; Direct Lake là cơ chế riêng trong Fabric cần đánh giá theo môi trường triển khai.

Điểm khó của composite model nằm ở source group, limited relationship, khóa không khớp, truy vấn chéo nguồn và vận hành cache/refresh. Hãy thiết kế theo star schema, tránh nối fact-to-fact, cân nhắc Dual cho dimension cùng nguồn, dùng aggregation table cho truy vấn phổ biến và giữ fact chi tiết cho drill-through.

**Chỉ phát hành khi kết quả nghiệp vụ, hiệu năng, độ mới, bảo mật và khả năng vận hành đều được kiểm thử.** Một visual tải được chưa chứng minh composite model đã đúng.
