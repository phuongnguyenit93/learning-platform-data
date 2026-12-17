# Chọn Import, DirectQuery, Direct Lake hoặc kết nối trực tiếp theo yêu cầu báo cáo

Khi xây dựng mô hình dữ liệu Power BI, lựa chọn cách kết nối quyết định dữ liệu được lưu ở đâu, truy vấn được thực hiện tại đâu, độ mới của số liệu, tốc độ tương tác và mức độ tự chủ khi thiết kế mô hình. Một báo cáo quản trị doanh thu cập nhật mỗi sáng có thể phù hợp với Import. Bảng điều hành tồn kho cần phản ánh thay đổi thường xuyên từ SQL Server có thể cần DirectQuery. Kho dữ liệu lớn đặt trên Microsoft Fabric OneLake có thể phù hợp với Direct Lake. Nếu doanh nghiệp đã có semantic model được chứng nhận và muốn nhiều báo cáo dùng chung chỉ số, Live connection có thể là lựa chọn phù hợp.

Không có chế độ kết nối tốt nhất cho mọi báo cáo. Chọn theo **yêu cầu nghiệp vụ và kiến trúc nguồn dữ liệu**, không chỉ theo số dòng hoặc mong muốn “real-time”. Import có thể nhanh và dễ tối ưu nhưng dữ liệu phụ thuộc lịch refresh. DirectQuery truy vấn nguồn khi người dùng tương tác nhưng phụ thuộc độ trễ, tải và khả năng của nguồn. Direct Lake đọc dữ liệu dạng Delta trong OneLake qua mô hình ngữ nghĩa Fabric, nhưng chỉ phù hợp khi nền tảng và năng lực đáp ứng điều kiện. Live connection tái sử dụng mô hình ngữ nghĩa có sẵn, đổi lại quyền chỉnh sửa mô hình thuộc về chủ sở hữu mô hình đó.

Trong module **BUSINESS_INTELLIGENCE**, lựa chọn kết nối cần hỗ trợ hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, mô hình dữ liệu, dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài thuộc chương **Mô hình dữ liệu Power BI** và giúp người học chuyển yêu cầu báo cáo thành quyết định kiến trúc có thể giải thích, đo lường và vận hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Import, DirectQuery, Direct Lake và Live connection.
2. Xác định chế độ phù hợp theo SLA độ mới dữ liệu, quy mô, độ trễ, tải đồng thời và nguồn dữ liệu.
3. Đánh giá tác động đến DAX, Power Query, quan hệ, bảo mật, refresh và khả năng quản trị.
4. Giải thích vì sao DirectQuery không đồng nghĩa với dữ liệu tức thời và Import không đồng nghĩa với dữ liệu lỗi thời.
5. Hiểu Direct Lake gắn với dữ liệu trong OneLake và năng lực Microsoft Fabric.
6. Phân biệt Live connection tới semantic model/Analysis Services với DirectQuery tới cơ sở dữ liệu.
7. Nhận diện khi nào cần composite model hoặc kết hợp nhiều storage mode.
8. Lập bảng quyết định, thử nghiệm và nghiệm thu lựa chọn kết nối trước khi phát hành báo cáo.

## 1. Bắt đầu từ yêu cầu báo cáo

### 1.1. Hỏi độ mới dữ liệu trước khi hỏi số dòng

Độ mới dữ liệu là khoảng thời gian tối đa mà người dùng chấp nhận giữa lúc dữ liệu thay đổi ở nguồn và lúc thay đổi đó xuất hiện trong báo cáo.

Ví dụ:

- Báo cáo tài chính quản trị được cập nhật lúc 06:00 mỗi ngày: dữ liệu trễ một ngày có thể chấp nhận.
- Dashboard bán hàng cập nhật mỗi 15 phút: cần đánh giá refresh, gateway, tải nguồn và cache.
- Màn hình điều phối giao hàng cần trạng thái mới trong vài giây: Import refresh theo lịch có thể không đáp ứng.
- Báo cáo phân tích lịch sử nhiều năm: độ mới từng phút có thể không tạo thêm giá trị.

Hãy ghi yêu cầu dưới dạng SLA cụ thể, ví dụ: “Số liệu phải phản ánh giao dịch đã ghi nhận trong vòng tối đa 10 phút”, thay vì chỉ ghi “cần real-time”.

### 1.2. Phân biệt bốn loại thời gian

Khi đánh giá độ mới, cần tách:

- **Source commit time:** lúc giao dịch được ghi nhận ở nguồn.
- **Data availability time:** lúc dữ liệu sẵn sàng cho Power BI đọc, ví dụ sau ETL hoặc cập nhật Delta table.
- **Model refresh/framing time:** lúc Import được refresh hoặc Direct Lake cập nhật framing/metadata cần thiết.
- **Report query time:** lúc người dùng mở trang hoặc tương tác với visual.

Một DirectQuery không thể đọc dữ liệu chưa được nguồn commit hoặc chưa được pipeline đưa vào bảng. Một mô hình Import vừa refresh xong vẫn có thể hiển thị dữ liệu cũ nếu ETL nguồn chưa hoàn thành.

### 1.3. Các câu hỏi kiến trúc cần trả lời

| Nhóm yêu cầu | Câu hỏi cần xác định |
|---|---|
| Độ mới | Dữ liệu cần cập nhật theo giây, phút, giờ hay ngày? |
| Quy mô | Số dòng, số cột, kích thước model và tốc độ tăng trưởng? |
| Tương tác | Người dùng lọc, drill, cross-highlight và truy vấn phức tạp đến mức nào? |
| Đồng thời | Bao nhiêu người dùng hoặc visual có thể truy vấn cùng lúc? |
| Nguồn | SQL, warehouse, lakehouse, file, API hay semantic model có sẵn? |
| Mô hình | Có cần thêm bảng, quan hệ, cột tính toán, measures hoặc Power Query không? |
| Quản trị | Chỉ số có cần được chứng nhận và tái sử dụng trên nhiều báo cáo? |
| Bảo mật | RLS, OLS, SSO, quyền nguồn và phân vùng dữ liệu được thực hiện ở đâu? |
| Vận hành | Ai quản lý gateway, refresh, capacity, quyền và giám sát? |
| Chi phí | Năng lực nguồn, Fabric capacity, Power BI capacity và chi phí vận hành? |

### 1.4. Sơ đồ chọn hướng ban đầu

~~~mermaid
flowchart TD
    A["Xác định SLA, nguồn và yêu cầu mô hình"] --> B{"Đã có semantic model/Analysis Services được quản trị?"}
    B -->|Có, chỉ cần tạo report| C["Live connection"]
    B -->|Không hoặc cần mô hình riêng| D{"Dữ liệu nằm trong OneLake và có Fabric hỗ trợ Direct Lake?"}
    D -->|Có| E["Đánh giá Direct Lake"]
    D -->|Không| F{"Nguồn hỗ trợ DirectQuery và cần độ mới cao?"}
    F -->|Có| G["Đánh giá DirectQuery"]
    F -->|Không| H["Đánh giá Import"]
    E --> I["Kiểm tra tính năng, capacity, fallback và bảo mật"]
    G --> J["Kiểm tra latency, concurrency, folding và tải nguồn"]
    H --> K["Kiểm tra refresh, kích thước model và incremental refresh"]
    C --> L["Kiểm tra quyền và khả năng tái sử dụng"]
    I --> M["Benchmark và nghiệm thu"]
    J --> M
    K --> M
    L --> M
~~~

Sơ đồ là điểm khởi đầu. Có thể cần composite model nếu báo cáo vừa dùng semantic model chung vừa bổ sung dữ liệu riêng, hoặc kết hợp Import và DirectQuery trong một mô hình.

## 2. Bốn cách kết nối giải quyết bốn bài toán khác nhau

### 2.1. Import

Import sao chép dữ liệu từ nguồn vào semantic model Power BI. Khi refresh, Power BI đọc dữ liệu mới, xử lý và nạp vào mô hình dạng cột được tối ưu cho phân tích.

Đặc điểm:

- Visual thường truy vấn mô hình trong bộ nhớ, nên phản hồi nhanh khi model được thiết kế tốt.
- Có đầy đủ khả năng mô hình hóa và DAX phong phú trong phạm vi tính năng được hỗ trợ.
- Dữ liệu hiển thị phụ thuộc lần refresh thành công gần nhất.
- Model chiếm dung lượng trong giới hạn của workspace/capacity và cấu hình sản phẩm.
- Có thể dùng scheduled refresh, refresh thủ công hoặc incremental refresh khi phù hợp.

Import phù hợp khi người dùng cần tương tác nhanh, độ mới theo giờ/ngày là đủ và dữ liệu có thể nạp vào model theo chiến lược refresh.

### 2.2. DirectQuery

DirectQuery giữ dữ liệu ở nguồn được hỗ trợ. Khi người dùng tương tác với báo cáo, Power BI tạo truy vấn gửi đến nguồn để lấy kết quả cần thiết.

Đặc điểm:

- Không nhập toàn bộ fact data vào model theo cách Import truyền thống.
- Có thể phản ánh dữ liệu mới hơn giữa các lần tương tác, tùy nguồn, cache và pipeline.
- Hiệu năng phụ thuộc nguồn, mạng, gateway, truy vấn được sinh ra và tải đồng thời.
- Có giới hạn hoặc khác biệt về Power Query, DAX, quan hệ và một số tính năng so với Import.
- Nhiều visual hoặc slicer có thể tạo nhiều truy vấn đến nguồn.

DirectQuery phù hợp khi độ mới dữ liệu là yêu cầu quan trọng, nguồn đủ năng lực xử lý truy vấn tương tác và nhóm BI có thể tối ưu cả semantic model lẫn hệ thống nguồn.

### 2.3. Direct Lake

Direct Lake là chế độ lưu trữ của semantic model trong Microsoft Fabric, cho phép truy cập dữ liệu dạng Delta được lưu trong OneLake mà không phải thực hiện quy trình Import toàn bộ dữ liệu vào model theo cách truyền thống.

Đặc điểm:

- Dữ liệu nằm trong OneLake, thường được cung cấp từ Fabric Lakehouse hoặc Warehouse.
- Engine có thể nạp các cột cần thiết từ dữ liệu OneLake khi truy vấn, kết hợp lợi thế của mô hình dạng cột với dữ liệu lake.
- Không cần thiết lập lịch Import toàn bộ fact table theo cùng cách Import truyền thống, nhưng vẫn cần quản lý framing/metadata, cập nhật nguồn và cache.
- Phụ thuộc Fabric capacity, quyền truy cập, cấu trúc Delta table và các giới hạn tính năng của loại triển khai.
- Một số đường triển khai Direct Lake có thể có hành vi fallback sang DirectQuery trong những tình huống nhất định; phải kiểm tra loại Direct Lake và cấu hình thực tế.

Direct Lake phù hợp khi dữ liệu đã nằm trong OneLake, tổ chức sử dụng Fabric và cần mô hình phân tích trên tập dữ liệu lớn với độ trễ cập nhật phù hợp kiến trúc lakehouse/warehouse.

### 2.4. Live connection

Live connection kết nối báo cáo tới một semantic model Power BI hoặc mô hình Analysis Services đã tồn tại. Report sử dụng mô hình, measures, quan hệ và bảo mật được định nghĩa ở nơi đó.

Đặc điểm:

- Tái sử dụng định nghĩa chỉ số và mô hình chung.
- Tránh tạo nhiều bản sao logic doanh thu, lợi nhuận hoặc khách hàng giữa các báo cáo.
- Người làm report chủ yếu xây visual, trang, bộ lọc và trải nghiệm.
- Trong pure live connection, người làm report không tự do thêm bảng, quan hệ và Power Query vào mô hình kết nối.
- Một số trường hợp được hỗ trợ cho phép chuyển sang composite model hoặc thêm local model; khi đó kiến trúc không còn là pure live connection đơn giản và cần đánh giá dependency, quyền, bảo mật.

Live connection phù hợp khi doanh nghiệp đã có semantic model được quản trị, định nghĩa KPI ổn định và muốn nhiều báo cáo dùng chung một nguồn logic.

## 3. So sánh Import, DirectQuery, Direct Lake và Live connection

### 3.1. Bảng so sánh tổng quan

| Tiêu chí | Import | DirectQuery | Direct Lake | Live connection |
|---|---|---|---|---|
| Nơi giữ dữ liệu chính | Bản sao trong semantic model | Nguồn dữ liệu | OneLake Delta tables | Semantic model/Analysis Services hiện hữu |
| Cách lấy dữ liệu | Nạp khi refresh | Truy vấn nguồn khi cần | Đọc cột từ OneLake qua engine | Truy vấn mô hình được kết nối |
| Độ mới | Theo lần refresh | Gần nguồn hơn, tùy cache/pipeline | Theo dữ liệu OneLake và framing/cache | Theo chế độ lưu trữ của model đích |
| Hiệu năng visual | Thường nhanh nếu model tốt | Phụ thuộc nguồn và truy vấn | Có thể rất tốt với dữ liệu OneLake phù hợp | Phụ thuộc semantic model đích |
| Dung lượng model | Lưu dữ liệu nén trong model | Không nhập toàn bộ fact theo kiểu Import | Không phải Import toàn bộ dữ liệu theo cách truyền thống | Report không sở hữu bản sao model riêng |
| DAX/modeling | Linh hoạt nhất trong các lựa chọn phổ biến | Có giới hạn/khác biệt | Có giới hạn riêng theo tính năng Direct Lake | Chủ yếu dùng model đích |
| Power Query | Nhiều khả năng biến đổi | Giới hạn folding và bước không hỗ trợ | Chủ yếu chuẩn bị dữ liệu ở Fabric/nguồn | Không dùng để biến đổi mô hình đích trong pure live |
| Tải nguồn khi xem report | Chủ yếu khi refresh | Có thể tăng theo tương tác | Tải trên Fabric/OneLake và capacity | Tải trên semantic model/AS đích |
| Nguồn phù hợp | Nhiều loại nguồn được hỗ trợ | Nguồn có connector DirectQuery | OneLake/Fabric | Power BI semantic model hoặc Analysis Services |
| Quản trị | Model và refresh theo từng dataset | Model cùng hiệu năng nguồn | Fabric + semantic model | Tập trung ở model chủ |
| Tình huống điển hình | Báo cáo quản trị cập nhật hàng ngày | Vận hành cần dữ liệu mới từ SQL | Phân tích dữ liệu lớn trên Fabric | Nhiều báo cáo dùng chung KPI |

Bảng này là định hướng. Tính năng cụ thể còn phụ thuộc connector, phiên bản Power BI, loại semantic model, capacity, tenant settings và chính sách tổ chức.

### 3.2. Phân biệt DirectQuery với Live connection

Hai thuật ngữ thường bị gọi chung là “kết nối trực tiếp”, nhưng khác nhau:

- **DirectQuery** là storage mode trong semantic model, thường gửi truy vấn đến cơ sở dữ liệu hoặc nguồn được hỗ trợ.
- **Live connection** là kiểu kết nối báo cáo tới một semantic model hoặc Analysis Services đã được xây dựng.

Khi dùng DirectQuery tới SQL Server, nhóm BI vẫn đang thiết kế một semantic model Power BI có bảng, quan hệ và measures của mình trong giới hạn DirectQuery.

Khi dùng pure Live connection tới một semantic model Power BI khác, nhóm report dùng mô hình có sẵn và quyền quản lý mô hình thuộc về chủ sở hữu model. Không nên coi hai cách này là tương đương chỉ vì cả hai đều không Import toàn bộ dữ liệu vào file report.

### 3.3. Phân biệt Direct Lake với DirectQuery

Direct Lake đọc dữ liệu dạng Delta trong OneLake qua kiến trúc Fabric. DirectQuery gửi truy vấn đến nguồn dữ liệu theo cơ chế DirectQuery.

Một bảng Direct Lake không phải một bảng DirectQuery chỉ vì cả hai đều không Import dữ liệu theo cách truyền thống. Đường đọc, engine, giới hạn và cách xử lý tính năng không hỗ trợ khác nhau.

Khi thiết kế, cần xác định rõ semantic model dùng Direct Lake trên loại endpoint nào, hành vi fallback được cấu hình ra sao và có bước nào khiến truy vấn chuyển sang đường DirectQuery hay không. Không suy luận hiệu năng chỉ từ nhãn storage mode.

## 4. Chọn Import khi nào?

### 4.1. Điều kiện phù hợp

Import thường là lựa chọn tốt khi:

- Báo cáo chấp nhận dữ liệu trễ theo lịch refresh.
- Visual cần phản hồi nhanh và tương tác nhiều.
- Mô hình cần nhiều phép biến đổi, quan hệ và DAX.
- Dữ liệu có thể nạp vào model trong giới hạn capacity.
- Nguồn không hỗ trợ DirectQuery hoặc không đủ năng lực phục vụ tải tương tác.
- Nhóm BI muốn kiểm soát dữ liệu sau refresh và giảm truy vấn trực tiếp đến hệ thống giao dịch.

### 4.2. Ví dụ: báo cáo tài chính quản trị

Một công ty tổng hợp doanh thu, chi phí và lợi nhuận theo ngày. Ban giám đốc xem báo cáo lúc 08:00, chấp nhận dữ liệu chốt đến 23:59 ngày hôm trước.

Yêu cầu:

- Cập nhật một lần mỗi ngày sau khi ETL hoàn thành.
- Phân tích nhiều năm theo tháng, vùng và nhóm sản phẩm.
- Có nhiều measures DAX và drill-through.
- Người dùng không cần nhìn giao dịch mới phát sinh trong vài giây.

Import phù hợp vì lịch refresh đáp ứng SLA, mô hình có thể tối ưu cho truy vấn tương tác và không tạo tải truy vấn liên tục lên hệ thống giao dịch.

### 4.3. Lưu ý về refresh

Import chỉ phản ánh dữ liệu đã được nạp ở lần refresh thành công. Thiết kế lịch cần tính đến:

- Thời điểm ETL nguồn hoàn tất.
- Thời gian refresh và thời gian nạp model.
- Gateway và thông tin xác thực nếu nguồn on-premises.
- Quota hoặc giới hạn refresh theo capacity/licensing.
- Thời gian xử lý khi refresh lỗi.
- Quy trình thông báo dữ liệu chưa cập nhật.

Với fact table lớn, có thể đánh giá incremental refresh để chỉ làm mới các phân vùng cần thiết. Cần thiết kế cột ngày, RangeStart/RangeEnd và chính sách lưu trữ phù hợp; không giả định incremental refresh tự động cải thiện mọi query.

### 4.4. Khi Import không phù hợp

Import có thể không phù hợp nếu:

- SLA yêu cầu dữ liệu mới hơn chu kỳ refresh có thể đáp ứng.
- Model vượt giới hạn dung lượng hoặc refresh window.
- Nguồn thay đổi liên tục và chi phí refresh quá cao.
- Dữ liệu không được phép sao chép khỏi nguồn theo chính sách.
- Cần dùng mô hình ngữ nghĩa chung đã được chứng nhận thay vì tạo model riêng.

Trước khi loại Import, kiểm tra incremental refresh, aggregation, giảm cột, lọc sớm và tối ưu model. Một mô hình Import được thiết kế tốt có thể đáp ứng nhiều yêu cầu tưởng như cần DirectQuery.

## 5. Chọn DirectQuery khi nào?

### 5.1. Điều kiện phù hợp

DirectQuery đáng đánh giá khi:

- Người dùng cần dữ liệu mới giữa các lần refresh Import.
- Nguồn có khả năng xử lý truy vấn đồng thời.
- Connector hỗ trợ DirectQuery và các biểu thức cần dùng.
- Nhóm dữ liệu có thể tối ưu SQL, view, index và phân vùng.
- Mô hình có thể đáp ứng giới hạn DAX/Power Query của DirectQuery.
- Tổ chức chấp nhận vận hành phụ thuộc nguồn và mạng trong lúc xem report.

### 5.2. Ví dụ: dashboard tồn kho vận hành

Nhóm vận hành cần xem lượng tồn kho hiện tại và đơn hàng chờ xử lý. Số liệu thay đổi trong ngày; người dùng cần thấy cập nhật trong vài phút sau khi giao dịch được ghi nhận.

Nguồn là SQL Server được tối ưu cho workload đọc báo cáo, có view đã chuẩn hóa, index phù hợp và năng lực xử lý truy vấn đồng thời.

DirectQuery có thể phù hợp nếu benchmark cho thấy:

- Visual phản hồi trong SLA.
- Truy vấn được sinh ra có thể chạy ổn định.
- Nguồn không bị quá tải trong giờ cao điểm.
- Gateway và mạng đáp ứng.
- RLS/SSO hoạt động đúng.

Nếu dashboard có hàng chục visual, nhiều slicer và người dùng đồng thời cao, cần kiểm tra số truy vấn và tải nguồn trước khi phát hành.

### 5.3. DirectQuery không đảm bảo real-time tuyệt đối

Dữ liệu có thể vẫn bị trễ do:

- Giao dịch chưa commit.
- ETL hoặc CDC chưa đưa dữ liệu vào bảng báo cáo.
- Cache ở nguồn, gateway hoặc Power BI.
- Automatic page refresh không được bật hoặc không phù hợp capacity.
- Visual chỉ gửi truy vấn khi người dùng tương tác.
- Nguồn bị giới hạn concurrency hoặc query timeout.

Nếu cần trang tự cập nhật định kỳ, phải thiết kế và kiểm tra automatic page refresh cùng điều kiện capacity/licensing. DirectQuery tự nó không khiến trang tự refresh liên tục.

### 5.4. Tối ưu nguồn trước khi chọn DirectQuery

Nên chuẩn bị:

- View hoặc bảng báo cáo có grain rõ.
- Index trên khóa lọc và khóa Join phù hợp workload.
- Cột ngày, trạng thái và phân vùng có kiểu dữ liệu đúng.
- Tránh truy vấn quét toàn bảng không cần thiết.
- Aggregation hoặc summary table cho mức tổng hợp phổ biến.
- Giám sát query duration, blocking, CPU, IO và concurrency.

Không tạo index hoặc thay đổi database production chỉ từ một phỏng đoán trong Power BI. Phối hợp DBA để xem execution plan và workload thực tế.

### 5.5. Khi DirectQuery không phù hợp

Không chọn DirectQuery chỉ vì dữ liệu lớn. Nếu nguồn chậm, không có index, bị chia sẻ với hệ thống giao dịch hoặc không đáp ứng tải đồng thời, DirectQuery có thể khiến dashboard chậm và làm ảnh hưởng hệ thống nguồn.

Nếu độ mới vài giờ là đủ, Import hoặc composite model có thể ổn định và kinh tế hơn.

## 6. Chọn Direct Lake khi nào?

### 6.1. Điều kiện nền tảng

Direct Lake cần dữ liệu nằm trong **Microsoft Fabric OneLake** ở cấu trúc được hỗ trợ, thường là Delta tables được tạo từ Lakehouse hoặc Warehouse.

Trước khi chọn, xác minh:

- Workspace và dữ liệu nằm trên Fabric capacity phù hợp.
- Tenant/capacity có hỗ trợ tính năng Direct Lake cần dùng.
- Người dùng và semantic model có quyền truy cập OneLake.
- Bảng nguồn đáp ứng yêu cầu về định dạng, metadata và tính năng.
- Nhóm vận hành hiểu framing, refresh metadata, cache và fallback của loại Direct Lake được triển khai.
- Các tính năng mô hình cần dùng được hỗ trợ trong cấu hình đó.

Yêu cầu capacity, SKU và tính năng có thể thay đổi theo sản phẩm. Kiểm tra tài liệu Microsoft và cấu hình tenant/capacity hiện hành trước khi chốt thiết kế; không dùng một ngưỡng dung lượng cố định cho mọi môi trường.

### 6.2. Ví dụ: phân tích dữ liệu bán hàng quy mô lớn trên Fabric

Doanh nghiệp đã xây dựng Lakehouse trên OneLake. FactSales chứa dữ liệu giao dịch nhiều năm ở định dạng Delta, dimension sản phẩm và khách hàng được quản lý trong cùng nền tảng.

Người dùng cần:

- Phân tích dữ liệu lớn theo ngày, sản phẩm và khu vực.
- Dùng semantic model chung cho nhiều báo cáo.
- Giảm nhu cầu tạo bản sao Import toàn bộ fact.
- Có độ mới theo chu kỳ pipeline đưa dữ liệu vào OneLake.
- Dùng Fabric capacity đã được cấp và giám sát.

Direct Lake là ứng viên phù hợp để thử nghiệm. Cần benchmark với kích thước thật, kiểm số cột được truy cập, framing, cache, truy vấn DAX, concurrency và các tính năng có thể khiến một số truy vấn đi theo đường fallback.

### 6.3. Direct Lake không phải kết nối đến mọi nguồn

Direct Lake không phải một connector thay thế chung cho SQL Server, CSV, Excel hoặc API. Nếu dữ liệu còn ở hệ thống ngoài OneLake, tổ chức cần đưa dữ liệu vào nền tảng Fabric theo pipeline phù hợp trước khi semantic model dùng Direct Lake.

Điều này kéo theo trách nhiệm quản lý:

- Ingestion và orchestration.
- Chất lượng dữ liệu và schema.
- Delta table maintenance.
- Quyền OneLake.
- Capacity và workload.
- Monitoring pipeline và semantic model.

### 6.4. Framing, cập nhật và fallback

Direct Lake không nên được mô tả là “không cần refresh”. Mô hình vẫn có metadata/framing cần quản lý để nhận biết trạng thái dữ liệu và cấu trúc bảng. Dữ liệu mới trong OneLake chỉ hiển thị theo cơ chế cập nhật và cache của loại Direct Lake đang dùng.

Một số triển khai Direct Lake trên SQL endpoint có thể fallback sang DirectQuery khi truy vấn hoặc tính năng không đáp ứng đường Direct Lake. Hành vi này phụ thuộc loại Direct Lake và cấu hình fallback. Phải kiểm tra trong môi trường thực tế:

- Loại Direct Lake đang sử dụng.
- Các tính năng được hỗ trợ.
- Chính sách fallback.
- Dấu hiệu fallback trong giám sát.
- Hiệu năng khi truy vấn chạy theo đường thay thế.

Không mặc định rằng mọi truy vấn đều chạy Direct Lake chỉ vì model hiển thị storage mode Direct Lake.

### 6.5. Khi Direct Lake không phù hợp

Direct Lake có thể không phù hợp nếu:

- Dữ liệu chưa nằm trong OneLake.
- Tổ chức chưa có Fabric capacity hoặc quyền cần thiết.
- Nguồn chưa được tổ chức hóa thành Delta tables phù hợp.
- Mô hình phụ thuộc tính năng không được hỗ trợ trong cấu hình Direct Lake.
- Đội vận hành chưa sẵn sàng quản lý Fabric và OneLake.
- Import hoặc DirectQuery hiện tại đáp ứng SLA với chi phí thấp hơn.

Không xây thêm một nền tảng Fabric chỉ để dùng Direct Lake cho một báo cáo nhỏ nếu lợi ích tổng thể chưa được chứng minh.

## 7. Chọn Live connection khi nào?

### 7.1. Điều kiện phù hợp

Live connection thường phù hợp khi:

- Tổ chức đã có semantic model Power BI hoặc Analysis Services được quản trị.
- KPI, measures, quan hệ và bảo mật đã được chuẩn hóa.
- Nhiều nhóm cần tạo các báo cáo khác nhau từ cùng một mô hình.
- Nhóm report không cần tự thay đổi schema hoặc tạo bảng dữ liệu riêng.
- Có chủ sở hữu semantic model chịu trách nhiệm cập nhật và phát hành.

### 7.2. Ví dụ: dùng semantic model doanh thu đã chứng nhận

Phòng BI đã có semantic model Sales Certified chứa FactSales, DimDate, DimProduct, DimRegion, measures Revenue, Gross Margin và Active Customers cùng RLS theo vùng.

Các nhóm cần tạo:

- Báo cáo doanh thu theo vùng.
- Dashboard hiệu suất sản phẩm.
- Báo cáo khách hàng và kênh bán.
- Báo cáo quản trị cho lãnh đạo.

Dùng Live connection giúp các báo cáo cùng dùng một định nghĩa Revenue và Gross Margin. Nếu mỗi nhóm tự Import dữ liệu và viết lại measures, có thể xuất hiện nhiều phiên bản KPI không khớp.

### 7.3. Giới hạn của pure Live connection

Với pure Live connection:

- Mô hình dữ liệu nằm ở semantic model hoặc Analysis Services đích.
- Report không sở hữu bản sao mô hình để tự thay quan hệ.
- Không dùng Power Query trong file report để biến đổi các bảng của model đích.
- Việc thêm bảng, sửa measure dùng chung hoặc thay RLS cần chủ sở hữu model xử lý.
- Nếu model đích đổi tên hoặc xóa measure, các report phụ thuộc có thể bị ảnh hưởng.

Một số phiên bản và loại kết nối cho phép dùng tính năng Make changes to this model hoặc tạo composite model/local model. Khi đó report có thể bổ sung dữ liệu hoặc logic cục bộ trong phạm vi được hỗ trợ. Cần đánh giá dependency và quyền trước khi chuyển; không xem đây là hành vi mặc định của pure Live connection.

### 7.4. Khi Live connection không phù hợp

Không nên dùng pure Live connection nếu report cần:

- Thêm nhiều bảng nguồn riêng.
- Tự xây quan hệ hoặc schema riêng.
- Biến đổi dữ liệu trong Power Query.
- Tạo một semantic model độc lập có vòng đời phát hành riêng.

Có thể đề nghị chủ sở hữu mở rộng semantic model chung, hoặc thiết kế composite model nếu trường hợp và chính sách cho phép.

## 8. Composite model và kết hợp nhiều storage mode

### 8.1. Composite model là gì?

Composite model cho phép kết hợp các bảng với storage mode khác nhau trong cùng một semantic model, trong giới hạn được Power BI hỗ trợ. Ví dụ có thể kết hợp bảng Import với bảng DirectQuery, hoặc dùng bảng Dual trong kiến trúc phù hợp.

Mục tiêu là cân bằng:

- Dữ liệu lịch sử có thể Import để truy vấn nhanh.
- Dữ liệu hiện tại cần DirectQuery.
- Dimension nhỏ có thể dùng Dual để hỗ trợ các đường truy vấn.
- Aggregation có thể trả lời truy vấn tổng hợp mà không cần truy cập fact chi tiết trong mọi trường hợp.

Không phải mọi kết hợp nguồn và storage mode đều được hỗ trợ. Kiểm tra cross-source limitations, relationship behavior, privacy và tính năng mô hình trước khi áp dụng.

### 8.2. Ví dụ: lịch sử Import, giao dịch mới DirectQuery

Một dashboard bán hàng có:

- FactSalesHistory: dữ liệu đã đóng kỳ, lưu Import.
- FactSalesCurrent: dữ liệu gần hiện tại, DirectQuery đến SQL.
- DimDate và DimProduct: dimension được thiết kế để dùng phù hợp với các bảng fact.
- Measures tổng hợp doanh thu lịch sử và hiện tại.

Kiến trúc này có thể giảm tải truy vấn lịch sử và vẫn đáp ứng nhu cầu xem dữ liệu mới. Tuy nhiên, phải xử lý ranh giới kỳ để không đếm trùng hoặc bỏ sót giao dịch khi chuyển từ Current sang History.

### 8.3. Dual storage mode

Dual là chế độ có thể cho phép bảng dimension được xử lý như Import hoặc DirectQuery tùy ngữ cảnh truy vấn trong mô hình composite phù hợp.

Ví dụ dimension Product có thể được dùng với fact Import hoặc fact DirectQuery. Việc chọn đường thực thi phụ thuộc query plan và kiến trúc model; không tự đặt mọi dimension thành Dual mà không kiểm thử.

### 8.4. Khi nào composite model làm tăng độ phức tạp?

Composite model có thể làm khó:

- Hiểu đường truy vấn và nơi dữ liệu được xử lý.
- Thiết kế quan hệ và filter propagation.
- Đảm bảo nhất quán bảo mật giữa các nguồn.
- Theo dõi query folding và hiệu năng.
- Xử lý cache và độ mới khác nhau giữa các bảng.
- Phát hành và thay đổi mô hình có nhiều dependency.

Chỉ dùng khi lợi ích đáp ứng SLA hoặc governance rõ ràng hơn chi phí vận hành tăng thêm.

## 9. Chọn chế độ theo tình huống báo cáo

### 9.1. Bảng quyết định tình huống

| Tình huống | Yêu cầu chính | Ứng viên ban đầu | Điều kiện cần xác minh |
|---|---|---|---|
| Báo cáo tài chính hàng ngày | Tương tác nhanh, dữ liệu chốt mỗi sáng | **Import** | Refresh window, kích thước model |
| Dashboard tồn kho theo phút | Dữ liệu mới, nguồn SQL mạnh | **DirectQuery** | Query latency, concurrency, cache |
| Phân tích nhiều năm trên Fabric | Dữ liệu lớn ở OneLake | **Direct Lake** | Capacity, Delta tables, feature support |
| Nhiều báo cáo dùng KPI chuẩn | Một semantic model đã chứng nhận | **Live connection** | Quyền, owner, vòng đời model |
| Lịch sử Import + hiện tại SQL | Kết hợp tốc độ và độ mới | **Composite model** | Ranh giới dữ liệu, quan hệ, bảo mật |
| File Excel nhỏ cập nhật hàng tuần | Nguồn đơn giản, SLA thấp | **Import** | Refresh và chất lượng file |

Ứng viên ban đầu không phải quyết định cuối. Cần benchmark và kiểm thử với dữ liệu, tải, người dùng và capacity thực tế.

### 9.2. Ví dụ tính điểm có trọng số

Giả sử nhóm BI đánh giá bốn phương án cho dashboard tồn kho. Các trọng số là giả định để minh họa quy trình quyết định, không phải thang điểm chuẩn của Microsoft.

| Tiêu chí | Trọng số |
|---|---:|
| Độ mới dữ liệu | 30% |
| Tốc độ tương tác | 20% |
| Khả năng mô hình hóa | 15% |
| Tương thích nguồn và nền tảng | 15% |
| Quản trị/bảo mật | 10% |
| Chi phí vận hành | 10% |

Chấm từng phương án từ 1 đến 5, trong đó 5 là đáp ứng tốt nhất theo yêu cầu của trường hợp cụ thể. Tổng điểm có trọng số bằng tổng điểm từng tiêu chí nhân trọng số.

Không chấm theo cảm tính chung. Ví dụ, nếu tổ chức chưa có Fabric capacity, Direct Lake có thể nhận điểm thấp ở tính tương thích và chi phí dù năng lực kỹ thuật hấp dẫn. Nếu đã có semantic model được chứng nhận, Live connection có thể có điểm governance cao nhưng điểm tự chủ mô hình thấp.

### 9.3. Cách đọc điểm

- Loại bỏ phương án không đáp ứng điều kiện bắt buộc, dù tổng điểm cao.
- Kiểm tra điểm thấp nhất ở tiêu chí có trọng số lớn.
- Ghi rõ giả định và bằng chứng cho từng điểm.
- Thử nghiệm hai phương án tốt nhất nếu chi phí thử nghiệm hợp lý.
- Ghi người phê duyệt và thời điểm xem xét lại.

Một phương án không đáp ứng SLA bắt buộc không thể được chọn chỉ vì chi phí thấp hoặc dễ triển khai.

## 10. Bảo mật và quản trị theo chế độ kết nối

### 10.1. Row-level security và quyền nguồn

RLS có thể được định nghĩa ở semantic model Power BI hoặc ở nguồn, tùy kiến trúc. Khi dùng DirectQuery, có thể sử dụng SSO hoặc thông tin xác thực được cấu hình để truy vấn nguồn theo danh tính phù hợp, nếu connector và nguồn hỗ trợ.

Cần kiểm:

- Ai xác thực tới nguồn?
- Truy vấn dùng stored credentials hay SSO?
- RLS áp dụng ở semantic model, nguồn hay cả hai?
- Người dùng có thể truy cập trực tiếp nguồn ngoài Power BI không?
- Có nguy cơ quyền nguồn rộng hơn quyền report không?

Không mặc định RLS của Power BI thay thế mọi kiểm soát bảo mật ở database. Không mặc định RLS của semantic model đích tự động chuyển thành cùng cơ chế ở một nguồn khác khi tạo composite model.

### 10.2. Live connection và bảo mật tập trung

Với Live connection, report phụ thuộc mô hình đích và quyền người dùng đối với semantic model. Điều này hỗ trợ quản trị tập trung nhưng cũng khiến thay đổi ở model đích có phạm vi ảnh hưởng rộng.

Nên có:

- Chủ sở hữu semantic model.
- Quy trình yêu cầu thêm measure hoặc dimension.
- Kiểm thử RLS/OLS trước khi phát hành.
- Quy ước đặt tên và mô tả measure.
- Phân loại model certified/promoted nếu tổ chức dùng quy trình này.

### 10.3. Direct Lake và quyền OneLake

Direct Lake phụ thuộc quyền truy cập dữ liệu OneLake và cấu hình Fabric. Kiểm tra quyền ở workspace, lakehouse/warehouse, semantic model và các chính sách bảo mật liên quan.

Nếu dữ liệu nhạy cảm, xác định nơi áp dụng RLS/OLS và cách quyền được thực thi trong đường truy vấn thực tế. Kiểm tra theo từng loại Direct Lake và cách truy cập được cấu hình, không suy luận chỉ từ quyền xem report.

### 10.4. Import và dữ liệu được sao chép

Import tạo bản sao dữ liệu trong semantic model. Điều này có thể phù hợp với kiến trúc phân tích nhưng phải được đánh giá theo chính sách dữ liệu:

- Có được phép sao chép dữ liệu vào Power BI capacity không?
- Ai có quyền Build, Reshare hoặc Export?
- Chính sách sensitivity label và endorsement được áp dụng ra sao?
- RLS/OLS có được kiểm thử theo vai trò người dùng?
- Refresh và backup có làm phát sinh bản sao ở nơi khác không?

Tốc độ tốt không thể thay thế yêu cầu tuân thủ và kiểm soát truy cập.

## 11. Vận hành, chi phí và khả năng mở rộng

### 11.1. Import

Vận hành tập trung vào:

- Lịch refresh và thời gian hoàn thành.
- Gateway và credential.
- Model size và memory.
- Incremental refresh/partition.
- Refresh failure và retry.
- Thời điểm dữ liệu hoàn tất so với SLA.

Chi phí thường gắn với dung lượng model, capacity, thời gian refresh và công sức quản trị.

### 11.2. DirectQuery

Vận hành tập trung vào:

- Database CPU, memory, IO và concurrency.
- Gateway/network latency.
- Query timeout và lỗi nguồn.
- Query folding, execution plan và index.
- Cache và automatic page refresh.
- Người dùng/visual tạo tải truy vấn.

Chi phí có thể dịch từ việc lưu model sang việc tăng năng lực phục vụ truy vấn nguồn. Không xem DirectQuery là miễn phí chỉ vì không Import fact table.

### 11.3. Direct Lake

Vận hành tập trung vào:

- Fabric capacity và workload.
- Pipeline đưa dữ liệu vào OneLake.
- Delta table health và metadata.
- Framing/refresh metadata.
- Cache, fallback và tính năng không hỗ trợ.
- Quyền OneLake và giám sát semantic model.

Chi phí cần tính cả ingestion, storage, capacity và vận hành Fabric, không chỉ thời gian query.

### 11.4. Live connection

Vận hành tập trung vào:

- Availability và refresh của semantic model đích.
- Quyền Build và truy cập.
- Quản lý thay đổi measures, columns, relationships.
- Dependency giữa nhiều report.
- Hiệu năng và capacity của model chủ.
- Quy trình kiểm thử ảnh hưởng trước khi phát hành thay đổi.

Một semantic model dùng chung giảm trùng lặp nhưng trở thành thành phần quan trọng cần quản trị như sản phẩm dữ liệu.

### 11.5. Không dùng số dòng làm tiêu chí duy nhất

Một bảng 100 triệu dòng có thể chạy tốt với Import nếu nén hiệu quả, chỉ giữ cột cần thiết và incremental refresh phù hợp. Một bảng vài trăm nghìn dòng có thể chậm với DirectQuery nếu nguồn thiếu index hoặc truy vấn join phức tạp.

Cần xem:

- Số dòng và độ rộng từng dòng.
- Cardinality và tỷ lệ lặp của cột.
- Kiểu dữ liệu và dung lượng nén.
- Số quan hệ và hướng lọc.
- Độ phức tạp DAX.
- Số visual và số người dùng đồng thời.
- Khả năng của nguồn và capacity.

## 12. Quy trình thử nghiệm và nghiệm thu lựa chọn

### 12.1. Lập yêu cầu trước khi tạo model

Ghi rõ:

- Người dùng và quyết định cần hỗ trợ.
- KPI và định nghĩa measure.
- SLA độ mới.
- Thời gian phản hồi mục tiêu cho các thao tác phổ biến.
- Số người dùng đồng thời dự kiến.
- Dữ liệu nhạy cảm và yêu cầu bảo mật.
- Nguồn, capacity và gateway.
- Cách cập nhật, owner và hỗ trợ khi lỗi.

### 12.2. Tạo proof of concept

Nếu chưa chắc giữa Import và DirectQuery, có thể dựng hai phiên bản thử nghiệm trên cùng tập dữ liệu. Với Fabric, có thể đánh giá Direct Lake nếu điều kiện nền tảng đáp ứng. Nếu đã có semantic model chuẩn, thử Live connection để kiểm mức độ đáp ứng mà không tạo lại logic.

PoC cần dùng dữ liệu đủ đại diện về:

- Kích thước và phân bố dữ liệu.
- Cardinality của khóa.
- Các kỳ có dữ liệu lớn nhất.
- Số lượng measures và visuals thực tế.
- Các vai trò RLS.
- Tải đồng thời gần với giờ cao điểm.

Không kết luận từ một bảng nhỏ hoặc một visual đơn giản.

### 12.3. Ma trận kiểm thử

| Nhóm kiểm thử | Kiểm tra | Kết quả cần có |
|---|---|---|
| Độ đúng | Tổng doanh thu, số giao dịch, KPI theo nhóm | Khớp nguồn đối soát |
| Độ mới | Thêm giao dịch thử và đo thời điểm xuất hiện | Đạt SLA |
| Hiệu năng | Mở trang, lọc, drill, cross-filter | Đạt ngưỡng đã thống nhất |
| Tải đồng thời | Nhiều người dùng/visual | Không quá tải nguồn/capacity |
| Bảo mật | RLS, OLS, SSO, quyền Build/Export | Người dùng chỉ thấy dữ liệu được phép |
| Refresh | Refresh lỗi, gateway, retry, lịch | Có cảnh báo và phục hồi |
| Khả năng mô hình | DAX, relationship, composite, tính năng cần dùng | Đáp ứng nghiệp vụ |
| Vận hành | Owner, monitor, support, tài liệu | Có người chịu trách nhiệm |

### 12.4. Ghi nhận kết quả benchmark

Không điền số liệu hiệu năng giả định. Dùng mẫu:

| Chỉ tiêu | Import | DirectQuery | Direct Lake | Live connection |
|---|---|---|---|---|
| Thời gian mở trang p50/p95 | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Thời gian slicer/filter | Đo thực tế | Đo thực tế | Đo thực tế | Đo thực tế |
| Độ trễ dữ liệu | Đo thực tế | Đo thực tế | Đo thực tế | Theo model đích |
| Tải nguồn/capacity | Đo thực tế | Đo thực tế | Đo thực tế | Đo ở model đích |
| Refresh/framing | Đo thực tế | Cấu hình/cache | Đo thực tế | Theo model đích |
| Bảo mật | Kiểm thử | Kiểm thử | Kiểm thử | Kiểm thử |
| Giới hạn tính năng | Ghi nhận | Ghi nhận | Ghi nhận | Ghi nhận |

Dùng cùng tập dữ liệu, cùng thiết bị, cùng network, cùng visuals và cùng vai trò bảo mật khi so sánh. Ghi p50 và p95 nếu có công cụ đo; p95 phản ánh trải nghiệm ở phần chậm hơn của các lần tương tác.

### 12.5. Quyết định và xem xét lại

Quyết định kiến trúc nên ghi:

- Chế độ được chọn.
- Các phương án đã cân nhắc.
- Yêu cầu bắt buộc và bằng chứng đạt.
- Benchmark và ngày đo.
- Giới hạn đã chấp nhận.
- Owner và người phê duyệt.
- Điều kiện cần xem xét lại, ví dụ dữ liệu tăng gấp đôi, SLA thay đổi hoặc nguồn chuyển nền tảng.

Không coi lựa chọn hiện tại là vĩnh viễn. Khi nguồn, volume, số người dùng hoặc SLA thay đổi, cần đánh giá lại.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn DirectQuery chỉ vì dữ liệu lớn | Nguồn có thể quá tải, visual chậm | Đo Import, incremental refresh và DirectQuery |
| Coi DirectQuery là real-time tuyệt đối | Bỏ qua cache, ETL và transaction commit | Định nghĩa SLA và đo độ trễ end-to-end |
| Coi Direct Lake là connector cho mọi nguồn | Chọn sai kiến trúc nền tảng | Đưa dữ liệu vào OneLake theo pipeline được quản trị |
| Coi Direct Lake là không cần refresh | Bỏ qua framing/metadata và cache | Thiết kế quy trình cập nhật và giám sát |
| Coi Live connection giống DirectQuery SQL | Nhầm quyền sở hữu semantic model | Phân biệt report connection với table storage mode |
| Dùng Live connection nhưng muốn tự tạo bảng/quan hệ | Gặp giới hạn authoring | Mở rộng model chủ hoặc đánh giá composite model |
| Import không đạt SLA nhưng chỉ tăng lịch refresh | Có thể chạm quota hoặc refresh chồng lấn | Đo pipeline, incremental refresh và cân nhắc chế độ khác |
| DirectQuery trên nguồn giao dịch không tối ưu | Dashboard ảnh hưởng OLTP | Tạo reporting view/replica và phối hợp DBA |
| Không kiểm RLS/SSO theo đường truy vấn | Rò rỉ hoặc thiếu dữ liệu theo vai trò | Kiểm quyền ở model và nguồn |
| Dùng composite model không kiểm dependency | Khó hiểu đường truy vấn, bảo mật và hiệu năng | Lập sơ đồ storage mode và kiểm thử từng quan hệ |
| Chọn Direct Lake mà chưa có capacity phù hợp | Không triển khai hoặc hiệu năng không đạt | Xác minh Fabric capacity, tenant và feature support |
| So benchmark bằng dữ liệu khác nhau | Kết luận sai | Dùng cùng snapshot, visuals, role và môi trường |
| Chỉ đo thời gian mở trang | Bỏ qua p95, slicer và tải đồng thời | Đo các thao tác và concurrency đại diện |
| Không quản trị semantic model dùng chung | Thay đổi ảnh hưởng nhiều report | Có owner, versioning, endorsement và quy trình change |
| Chọn theo số dòng duy nhất | Bỏ qua cardinality, độ rộng và DAX | Đánh giá toàn bộ workload và model |

## 14. Bài tập thực hành

Một tổ chức có bốn yêu cầu báo cáo độc lập. Hãy chọn hướng kết nối ban đầu và giải thích các điều kiện cần xác minh.

**Tình huống A — Báo cáo tài chính:** dữ liệu được chốt sau ETL mỗi đêm; lãnh đạo xem lúc 08:00; cần phân tích ba năm, nhiều measures DAX và phản hồi nhanh.

**Tình huống B — Tồn kho vận hành:** dữ liệu nằm trong SQL Server; số lượng thay đổi trong ngày; người dùng cần cập nhật trong tối đa 5 phút; DBA có thể tối ưu view và index.

**Tình huống C — Phân tích dữ liệu lớn:** FactSales đã nằm trong Delta tables trên OneLake; doanh nghiệp có Fabric capacity và muốn semantic model dùng chung cho nhiều báo cáo.

**Tình huống D — Báo cáo theo KPI chuẩn:** doanh nghiệp đã có semantic model Power BI được chứng nhận với measures, relationships và RLS; nhóm chỉ cần tạo report theo vùng và sản phẩm, không cần thêm bảng riêng.

**Câu 1.** Chọn Import, DirectQuery, Direct Lake hoặc Live connection cho từng tình huống. Nêu ít nhất hai lý do cho mỗi lựa chọn.

**Câu 2.** Vì sao DirectQuery không bảo đảm dữ liệu hiển thị ngay sau khi giao dịch được ghi nhận ở hệ thống?

**Câu 3.** Tình huống A có cần DirectQuery chỉ vì fact table có nhiều năm dữ liệu không? Nêu các biện pháp cần đánh giá trước.

**Câu 4.** Trong tình huống B, hãy liệt kê những chỉ số kỹ thuật cần DBA và nhóm BI cùng theo dõi.

**Câu 5.** Tình huống C cần xác minh những điều kiện nào về OneLake, Delta tables, Fabric capacity và Direct Lake behavior?

**Câu 6.** Vì sao Live connection phù hợp với tình huống D? Pure Live connection giới hạn nhóm report ở những điểm nào?

**Câu 7.** Phân biệt DirectQuery storage mode và Live connection tới semantic model Power BI.

**Câu 8.** Một dashboard có lịch sử đã đóng kỳ và giao dịch mới cần cập nhật liên tục. Hãy mô tả một composite model có thể dùng và các rủi ro phải kiểm tra.

**Câu 9.** Giải thích vai trò của Dual storage mode trong một số composite model. Vì sao không nên đặt tất cả dimension thành Dual theo mặc định?

**Câu 10.** Thiết kế ma trận PoC để so sánh hai chế độ kết nối cho một dashboard. Nêu dữ liệu, thao tác, vai trò bảo mật và cách ghi p50/p95.

**Câu 11.** Nêu cách kiểm RLS và SSO khi một mô hình kết hợp dữ liệu Import và DirectQuery.

**Câu 12.** Đề xuất các điều kiện khiến doanh nghiệp phải xem xét lại lựa chọn kết nối sau khi báo cáo đã vận hành.

### Gợi ý tự đối chiếu

1. A: Import vì dữ liệu chốt theo ngày, cần DAX và tương tác nhanh. B: DirectQuery là ứng viên vì SLA 5 phút và SQL có thể tối ưu, nhưng phải benchmark. C: Direct Lake vì dữ liệu đã ở OneLake và có Fabric capacity, cần kiểm feature support và framing. D: Live connection vì semantic model đã chứng nhận và nhóm chỉ tạo report.
2. Giao dịch có thể chưa commit, ETL chưa cập nhật bảng, cache chưa hết hạn, hoặc report chưa gửi truy vấn mới.
3. Không. Kiểm kích thước model, nén, incremental refresh, phân vùng, giảm cột, aggregation và refresh window trước.
4. Query duration, execution plan, index usage, CPU, memory, IO, blocking, concurrency, gateway latency, timeout và số truy vấn do visuals tạo.
5. Quyền OneLake, workspace/capacity, loại Delta tables, metadata/framing, tính năng model được hỗ trợ, cache và fallback behavior của loại Direct Lake triển khai.
6. Dùng chung KPI, quan hệ và RLS, giảm logic trùng lặp. Pure Live connection không cho tự do sửa schema, thêm bảng/quan hệ hoặc dùng Power Query cho model đích; composite/local model chỉ khi được hỗ trợ và chủ quản trị cho phép.
7. DirectQuery là storage mode truy vấn nguồn cho bảng trong semantic model; Live connection là report kết nối tới semantic model/Analysis Services đã có.
8. Import FactSalesHistory và DirectQuery FactSalesCurrent, với ranh giới ngày không chồng lấn; kiểm duplicate/missing transactions, measures cộng gộp, relationships, RLS và tải nguồn.
9. Dual có thể phục vụ dimension với fact Import hoặc DirectQuery tùy query context. Chỉ dùng khi kiến trúc và query plan chứng minh lợi ích; nếu không sẽ tăng độ phức tạp và khó kiểm soát.
10. Cùng snapshot, model, visuals, slicers, người dùng, RLS và môi trường; đo mở trang, filter, drill, concurrency; ghi nhiều lần, p50/p95 và tải nguồn/capacity.
11. Kiểm từng role, identity mapping, credential/SSO, quyền nguồn, quyền semantic model, RLS/OLS và export; thử bằng tài khoản đại diện thực tế.
12. SLA đổi, dữ liệu tăng nhanh, số người dùng tăng, nguồn/capacity thay đổi, chi phí vượt ngưỡng, tính năng model mới cần dùng hoặc governance thay đổi.

### Checklist nghiệm thu lựa chọn chế độ kết nối

- [ ] SLA độ mới được định nghĩa bằng thời gian cụ thể.
- [ ] Đã phân biệt source commit, data availability, refresh/framing và report query time.
- [ ] Nguồn dữ liệu và connector được xác nhận hỗ trợ chế độ đã chọn.
- [ ] Quy mô, độ rộng, cardinality và tăng trưởng model đã được đánh giá.
- [ ] DAX, Power Query, relationships và tính năng cần dùng đã được kiểm.
- [ ] Import có lịch refresh, gateway, incremental refresh và xử lý lỗi phù hợp.
- [ ] DirectQuery đã benchmark latency, concurrency, query plan và tải nguồn.
- [ ] Direct Lake đã xác minh OneLake, Delta tables, Fabric capacity, quyền và fallback.
- [ ] Live connection đã xác minh semantic model owner, Build permission và dependency.
- [ ] Composite model có sơ đồ storage mode, quan hệ và ranh giới dữ liệu rõ ràng.
- [ ] RLS, OLS, SSO và quyền nguồn đã được kiểm thử bằng tài khoản đại diện.
- [ ] Benchmark dùng cùng dữ liệu, visuals, vai trò và môi trường.
- [ ] Có số đo p50/p95, độ mới, tải nguồn/capacity và kết quả đối soát.
- [ ] Chi phí license/capacity, gateway và vận hành được đánh giá.
- [ ] Có owner, người phê duyệt, quy trình thay đổi và điều kiện xem xét lại.

**Ghi nhớ:** Import tối ưu cho mô hình được nạp theo lịch và tương tác nhanh; DirectQuery truy vấn nguồn khi cần và phụ thuộc năng lực nguồn; Direct Lake khai thác dữ liệu Delta trong OneLake trên nền Fabric; Live connection tái sử dụng semantic model đã được quản trị. Chọn theo SLA, nguồn, tính năng mô hình, bảo mật, năng lực vận hành và benchmark thực tế. Không quyết định chỉ dựa trên số dòng hoặc nhãn “real-time”.
