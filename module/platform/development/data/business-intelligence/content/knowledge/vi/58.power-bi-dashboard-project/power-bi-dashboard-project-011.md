# Đo hiệu năng, công bố báo cáo và diễn tập khi cập nhật thất bại

## 1. Mục tiêu của dự án

Một dashboard Power BI chỉ hữu ích khi người dùng mở được nhanh, số liệu đủ mới, quyền truy cập đúng và quy trình cập nhật có thể phục hồi khi gặp lỗi. Một báo cáo đẹp nhưng mất nhiều thời gian tải, hiển thị dữ liệu cũ hoặc không có người chịu trách nhiệm khi refresh thất bại sẽ làm giảm niềm tin của người dùng.

Dự án này kết nối ba nhóm công việc:

- **Đo hiệu năng:** đo thời gian tải trang, thời gian truy vấn, thời gian refresh và độ trễ dữ liệu.
- **Công bố báo cáo:** đưa nội dung đã kiểm thử lên Power BI Service, cấu hình nguồn, quyền và app.
- **Diễn tập sự cố:** mô phỏng lỗi trong môi trường thử nghiệm, điều tra nguyên nhân, khôi phục và xác minh số liệu.

Trong **BUSINESS_INTELLIGENCE**, hệ thống báo cáo phục vụ quyết định kinh doanh bằng cách chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật. Bài học thuộc chương **Dự án dashboard Power BI**, tập trung đo hiệu năng, công bố báo cáo và diễn tập khi cập nhật thất bại.

Sau bài học, người học có thể:

1. Phân biệt thời gian tải báo cáo, thời gian refresh và độ mới dữ liệu.
2. Thiết lập KPI vận hành và ngưỡng dịch vụ cho dashboard.
3. Đo hiệu năng report và semantic model bằng công cụ phù hợp.
4. Tối ưu model, DAX, Power Query và bố cục trang dựa trên bằng chứng.
5. Công bố report qua workspace và Power BI app theo quy trình.
6. Cấu hình credentials, gateway và lịch refresh cho mô hình Import.
7. Theo dõi refresh history và phân loại nguyên nhân thất bại.
8. Diễn tập lỗi trong môi trường không ảnh hưởng production.
9. Khôi phục, đối soát dữ liệu và thông báo trạng thái sau sự cố.

## 2. Kiến trúc vận hành của dashboard

### 2.1. Luồng từ nguồn đến người dùng

```mermaid
flowchart TD
    A[Business data sources] --> B[Power Query / Data preparation]
    B --> C[Semantic model]
    C --> D[Power BI report]
    D --> E[DEV workspace]
    E --> F[TEST / UAT]
    F --> G[PROD workspace]
    G --> H[Power BI app]
    H --> I[Business users]
    C --> J[Refresh monitoring]
    D --> K[Performance monitoring]
    J --> L[Incident and recovery runbook]
    K --> L
```

Luồng này có các lớp riêng:

- Nguồn dữ liệu cung cấp giao dịch hoặc dữ liệu nghiệp vụ.
- Power Query làm sạch và biến đổi dữ liệu.
- Semantic model chứa quan hệ, measure và quy tắc bảo mật.
- Report trình bày kết quả và tương tác.
- Workspace quản lý nội dung theo môi trường.
- App phân phối nội dung đã duyệt.
- Monitoring theo dõi hiệu năng, refresh và độ mới.

Không nên xử lý mọi vấn đề bằng cách sửa trực tiếp report production. Thay đổi cần được kiểm thử và có thể quay lại phiên bản ổn định.

### 2.2. Phân biệt Import, DirectQuery và Live connection

| Storage mode / kết nối | Cách dữ liệu được cung cấp | Điều cần theo dõi |
| --- | --- | --- |
| Import | Dữ liệu được nạp vào semantic model và cần refresh để cập nhật | Refresh duration, success, freshness, model size |
| DirectQuery | Truy vấn được gửi tới nguồn khi người dùng tương tác, có thể chịu ảnh hưởng cache | Source query latency, concurrency, gateway/network |
| Live connection | Report truy cập semantic model hoặc Analysis Services ở nguồn | Hiệu năng model nguồn, quyền, kết nối và cache |
| Composite model | Kết hợp nhiều storage mode | Độ trễ từng nguồn, quan hệ, truy vấn kết hợp và bảo mật |

Không dùng trạng thái “Last refresh” của Import để kết luận độ mới của mọi nguồn DirectQuery hoặc Live connection. Cần hiểu nguồn nào cung cấp dữ liệu và thời điểm dữ liệu được cập nhật ở từng lớp.

### 2.3. Tách môi trường

- **DEV:** phát triển và thử nghiệm thay đổi.
- **TEST/UAT:** kiểm tra nghiệp vụ, dữ liệu, hiệu năng và quyền.
- **PROD:** nội dung đã phê duyệt, phục vụ người dùng thật.

Có thể dùng deployment pipelines nếu tenant, workspace và license/capacity hỗ trợ. Nếu không, vẫn cần quy trình phát hành có kiểm soát, version, người duyệt và checklist. Không giả định tính năng hoặc giới hạn giống nhau ở mọi tenant.

## 3. Xác định KPI hiệu năng và độ tin cậy

### 3.1. Nhóm chỉ số cần theo dõi

| Chỉ số | Định nghĩa | Mục đích |
| --- | --- | --- |
| Report load time | Thời gian từ khi mở trang đến khi các visual cần thiết hiển thị | Đo trải nghiệm người dùng |
| Visual query duration | Thời gian truy vấn/render từng visual | Tìm visual hoặc measure chậm |
| Refresh duration | Thời gian từ bắt đầu đến kết thúc refresh | Theo dõi chi phí cập nhật |
| Scheduled refresh success rate | Số scheduled run thành công / số scheduled run đến hạn | Đo độ tin cậy lịch cập nhật |
| On-time refresh rate | Số scheduled run hoàn tất trước deadline / số scheduled run đến hạn | Đo khả năng đáp ứng giờ phát hành |
| Data freshness lag | Thời điểm dữ liệu được công bố trừ source watermark | Đo dữ liệu cũ đến mức nào |
| Data quality pass rate | Số kiểm tra dữ liệu đạt / tổng kiểm tra đã chạy | Theo dõi chất lượng dữ liệu |
| User adoption | Người dùng mục tiêu thực sự sử dụng nội dung trong kỳ | Theo dõi mức sử dụng |

User adoption không phải là chỉ số hiệu năng. Usage metrics giúp hiểu mức độ sử dụng; chúng không thay thế phép đo thời gian tải trang hoặc truy vấn.

### 3.2. Công thức vận hành

Scheduled refresh success rate:

`Successful scheduled runs / Scheduled runs due × 100%`

On-time refresh rate:

`Scheduled runs completed by deadline / Scheduled runs due × 100%`

Refresh duration:

`Refresh completed timestamp − Refresh started timestamp`

Data freshness lag:

`Report data available timestamp − Latest source watermark`

Trong đó:

- Scheduled run due là một lần cập nhật theo lịch đã đến hạn.
- Manual retry được ghi riêng, không âm thầm thay đổi lịch sử của scheduled attempt.
- Source watermark là thời điểm mới nhất mà nguồn xác nhận dữ liệu đã sẵn sàng.
- Deadline phải được định nghĩa theo business timezone.

Nếu một lần refresh thất bại rồi manual retry thành công, cần ghi cả hai sự kiện. Không xóa lần thất bại khỏi lịch sử chỉ vì dữ liệu đã được khôi phục sau đó.

### 3.3. Đặt SLO phù hợp nghiệp vụ

Ví dụ một dashboard điều hành bán hàng:

| SLO | Mục tiêu minh họa | Lý do |
| --- | --- | --- |
| Report load time p95 | ≤ 5 giây trong môi trường kiểm thử chuẩn | Người dùng cần xem nhanh |
| Scheduled refresh success | ≥ 98% mỗi tháng | Hạn chế gián đoạn cập nhật |
| On-time refresh | ≥ 95% trước 06:30 | Đảm bảo báo cáo sẵn sàng trước họp |
| Data freshness lag | ≤ 30 phút sau source watermark | Dữ liệu đủ mới cho quyết định |
| Refresh duration p95 | ≤ 20 phút | Hoàn tất trước giờ công bố |
| Data quality checks | 100% kiểm tra bắt buộc đạt | Không phát hành số liệu sai |

Đây là ngưỡng ví dụ, không phải giới hạn mặc định của Power BI. Owner cần thống nhất SLO theo độ quan trọng của báo cáo, nguồn dữ liệu, capacity và lịch nghiệp vụ.

## 4. Đo hiệu năng report và semantic model

### 4.1. Xây dựng baseline

Trước khi tối ưu, ghi lại:

- Report/page được kiểm thử.
- Người dùng hoặc role được dùng.
- Thời điểm và môi trường.
- Bộ lọc, slicer và trạng thái ban đầu.
- Thời gian tải tổng thể.
- Thời gian từng visual nếu có.
- Số lượng visual và custom visual.
- Phiên bản report và semantic model.
- Kết quả cold/warm cache nếu phép thử có phân biệt.

Không so sánh hai lần đo nếu một lần có filter hẹp, một lần có filter rộng hoặc khác role RLS. Hãy lặp lại cùng kịch bản để kết quả có ý nghĩa.

### 4.2. Power BI Desktop Performance Analyzer

Performance Analyzer giúp ghi lại thời gian tải visual và một số thành phần xử lý trong report:

1. Mở report trong Power BI Desktop.
2. Chọn View → Performance Analyzer.
3. Chọn Start recording.
4. Chọn Refresh visuals hoặc thực hiện thao tác người dùng cần đo.
5. Xem thời gian theo từng visual.
6. Mở chi tiết để kiểm tra DAX query hoặc các bước xử lý được công cụ cung cấp.
7. Copy/export kết quả để so sánh trước và sau tối ưu.

Thời gian có thể bao gồm nhiều thành phần như DAX query, DirectQuery, visual display hoặc các hoạt động khác. Đọc đúng phần chi tiết trước khi kết luận nguyên nhân.

### 4.3. Đo trải nghiệm trên Service

Kiểm tra report đã publish trong môi trường và quyền gần với người dùng thật. Ghi thời gian tải trang, thao tác slicer, drill-through và chuyển trang. Nếu dùng log hoặc telemetry riêng, cần thống nhất cách ghi thời điểm bắt đầu/kết thúc và loại trừ các lần mở trang không hoàn tất.

Không lấy một lần mở nhanh trên máy phát triển làm bằng chứng rằng mọi người dùng đều có trải nghiệm tương tự. Mạng, trình duyệt, thiết bị, cache, capacity và mức độ đồng thời có thể làm kết quả khác nhau.

### 4.4. Theo dõi capacity khi phù hợp

Nếu tổ chức dùng Fabric/Premium capacity và có quyền quản trị, có thể sử dụng công cụ monitoring capacity được tenant hỗ trợ để xem tải, throttling hoặc hoạt động tiêu thụ tài nguyên. Đây là góc nhìn vận hành capacity, không thay thế việc đo report page và truy vấn cụ thể.

## 5. Tối ưu semantic model

### 5.1. Giảm dữ liệu không cần thiết

- Chỉ giữ cột được dùng cho measure, filter, relationship hoặc drill.
- Loại cột kỹ thuật và bản sao không cần thiết khỏi model.
- Dùng kiểu dữ liệu phù hợp, tránh lưu số dưới dạng text.
- Giảm cardinality của cột khi có thể mà không làm mất ý nghĩa.
- Dùng dimension chuẩn và fact table có grain rõ.
- Tránh quan hệ mơ hồ hoặc nhiều đường filter ngoài chủ đích.

Không xóa cột hoặc thay đổi grain chỉ để giảm kích thước nếu report hoặc kiểm soát dữ liệu đang phụ thuộc vào chúng. Ghi nhận tác động trước khi thay đổi.

### 5.2. Thiết kế star schema

Fact table lưu sự kiện ở grain xác định; dimension mô tả thời gian, khách hàng, sản phẩm, vùng hoặc kênh. Mô hình rõ ràng thường giúp measure và filter dễ hiểu, dễ kiểm tra.

### 5.3. Tối ưu DAX dựa trên đo lường

- Dùng measure cho phép tính cần phản ứng theo filter context.
- Dùng VAR để làm rõ biểu thức lặp lại và dễ đọc.
- Tránh iterator trên bảng có cardinality rất lớn nếu có cách tổng hợp tương đương.
- Dùng filter trên dimension/column phù hợp thay vì tạo biểu thức phức tạp không cần thiết.
- Kiểm tra quan hệ và filter context trước khi tối ưu công thức.
- Không thay measure chỉ vì một mẫu “best practice” nếu chưa đo tác động.

Ví dụ measure cơ bản:

```dax
Net Revenue =
SUM ( FactSales[NetRevenue] )

Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )

Average Order Value =
DIVIDE ( [Net Revenue], [Order Count] )
```

Nếu grain là một dòng mỗi đơn hàng, có thể dùng COUNTROWS trong một số mô hình. Nếu một đơn có nhiều dòng hàng, DISTINCTCOUNT hoặc một phép tính ở grain phù hợp sẽ cần thiết.

### 5.4. Incremental refresh

Với bảng lớn có dữ liệu theo thời gian, incremental refresh có thể giảm lượng dữ liệu cần xử lý mỗi lần cập nhật bằng cách duy trì các partition theo chính sách. Trước khi dùng, cần:

- Xác định cột ngày phù hợp.
- Tạo RangeStart và RangeEnd đúng kiểu dữ liệu.
- Kiểm tra query folding tới nguồn nếu nguồn hỗ trợ.
- Xác định khoảng lưu lịch sử và khoảng refresh lại.
- Kiểm tra dữ liệu đến trễ hoặc điều chỉnh hồi tố.
- Thử refresh ban đầu và các lần tiếp theo trong môi trường kiểm thử.

Incremental refresh không tự giải quyết dữ liệu đến muộn nếu chính sách refresh window không bao phủ phần lịch sử cần sửa.

## 6. Tối ưu bố cục và tương tác report

### 6.1. Giảm số visual không cần thiết

- Mỗi trang nên trả lời một nhóm câu hỏi rõ.
- Tránh lặp nhiều KPI card cùng ý nghĩa.
- Hạn chế visual custom nếu visual chuẩn đáp ứng được.
- Không tải bảng chi tiết hàng chục nghìn dòng nếu người dùng chỉ cần tổng hợp.
- Dùng drill-through hoặc trang chi tiết cho nhu cầu chuyên sâu.
- Xem lại interactions giữa visual nếu nhiều visual lọc lẫn nhau gây truy vấn dư thừa.

### 6.2. Kiểm soát slicer và filter

Slicer trên cột cardinality cao hoặc nhiều slicer đồng thời có thể tạo trải nghiệm chậm và khó hiểu. Dùng hierarchy hoặc nhóm lựa chọn hợp lý. Ghi rõ filter mặc định và cung cấp cách xóa filter.

### 6.3. Kiểm thử theo persona

Một report có thể nhanh với người xem toàn công ty nhưng chậm với manager có RLS hoặc bộ lọc chi tiết. Kiểm thử các role, filter và trang có tần suất sử dụng cao.

### 6.4. Khả năng sử dụng

Hiệu năng không chỉ là số giây. Trang đầu cần làm rõ:

- KPI chính và đơn vị.
- Kỳ dữ liệu và as-of time.
- Trạng thái refresh.
- Filter đang áp dụng.
- Cách mở rộng phân tích.

Người dùng không nên phải thử nhiều lần mới hiểu vì sao số liệu thay đổi.

## 7. Kiểm thử hiệu năng trước phát hành

### 7.1. Ma trận kiểm thử

| Kịch bản | Nội dung kiểm tra |
| --- | --- |
| Executive overview | Thời gian tải trang tổng quan và KPI cards |
| Department detail | Filter, drill-down và RLS |
| Date range dài | Truy vấn trên khoảng thời gian lớn |
| High-cardinality filter | Chọn khách hàng, đơn hàng hoặc sản phẩm |
| Concurrent usage | Nhiều người truy cập cùng thời điểm nếu có môi trường thử |
| Mobile layout | Trải nghiệm trên thiết bị di động nếu được hỗ trợ |
| Export | Thời gian và quyền xuất dữ liệu |

### 7.2. So sánh trước và sau

Mỗi lần tối ưu cần ghi:

- Thay đổi đã thực hiện.
- Baseline.
- Kết quả sau thay đổi.
- Kịch bản và role kiểm thử.
- Tác động tới tính đúng đắn của KPI.
- Tác động tới RLS, export và khả năng truy cập.

Không chấp nhận tối ưu làm dashboard nhanh hơn nhưng thay đổi kết quả measure hoặc bỏ qua bộ lọc bảo mật.

## 8. Chuẩn bị công bố lên Power BI Service

### 8.1. Kiểm tra trước publish

- Report và semantic model dùng đúng nguồn dữ liệu production.
- Tên workspace và môi trường chính xác.
- Measure, relationship và format đã được xác nhận.
- RLS/OLS đã kiểm thử.
- Gateway hoặc cloud connection đã xác định.
- Credentials có owner và phương thức quản lý phù hợp.
- Sensitivity label và chính sách export được áp dụng.
- Report có tiêu đề, mô tả, đơn vị, thời gian dữ liệu.
- App audience và nhóm người nhận đã được duyệt.
- Có kế hoạch rollback và người trực vận hành.

### 8.2. Quy trình phát hành

1. Hoàn thiện nội dung ở DEV.
2. Publish vào workspace DEV.
3. Cấu hình nguồn và kiểm tra refresh trong DEV.
4. Đưa phiên bản cần kiểm thử sang TEST/UAT theo quy trình tổ chức.
5. Business owner xác nhận KPI và trải nghiệm.
6. Kiểm thử quyền, RLS, performance và refresh.
7. Ghi version, release note và phê duyệt.
8. Đưa nội dung đã duyệt sang PROD bằng deployment pipeline hoặc quy trình publish có kiểm soát.
9. Cấu hình connection, credentials, gateway và lịch refresh tại môi trường đích.
10. Chạy refresh xác nhận và đối soát.
11. Publish hoặc update Power BI app khi nội dung app thay đổi.
12. Thông báo người dùng và theo dõi sau phát hành.

### 8.3. Phân biệt refresh dữ liệu và update app

Khi semantic model Import refresh thành công, dữ liệu mới được cung cấp cho các report đang sử dụng model. Nếu chỉ thay đổi dữ liệu và không thay đổi report, audience hoặc nội dung app, thường không cần publish lại app chỉ vì lần refresh dữ liệu.

Khi thay đổi report, trang, navigation, audience hoặc nội dung được phân phối, người phát hành cần kiểm tra và update app theo quy trình. Luôn xác nhận người dùng nhìn thấy phiên bản mong muốn sau phát hành.

### 8.4. Ghi nhận phiên bản

Release log nên có:

- Release ID và ngày phát hành.
- Report và semantic model version.
- Workspace đích.
- Thay đổi chính.
- Người phát triển, reviewer và approver.
- Kết quả kiểm thử.
- Connection/gateway liên quan.
- Kế hoạch rollback.
- Trạng thái app update.

## 9. Cấu hình refresh và kết nối nguồn

### 9.1. Credentials

Trong Power BI Service, semantic model cần có thông tin xác thực phù hợp với nguồn dữ liệu. Kiểm tra:

- Account/identity có quyền đọc đúng dữ liệu.
- Credentials còn hiệu lực.
- OAuth consent hoặc token không hết hạn.
- Password/secret được quản lý theo chính sách.
- Owner hoặc nhóm chịu trách nhiệm khi credentials cần gia hạn.

Không ghi password, token hoặc secret trong file hướng dẫn, report hoặc log công khai.

### 9.2. Gateway cho nguồn on-premises

Nếu nguồn dữ liệu nằm trong mạng nội bộ, Power BI Service có thể cần on-premises data gateway. Cần xác nhận:

- Gateway online và có phiên bản được hỗ trợ.
- Data source được cấu hình đúng server, database và authentication.
- Semantic model ánh xạ đúng tới data source trên gateway.
- Gateway identity có quyền đọc nguồn.
- Máy gateway có mạng, tài nguyên và khả năng kết nối ổn định.
- Có owner và quy trình theo dõi gateway.

Nếu dùng gateway cluster, kiểm tra trạng thái các node và cách failover theo cấu hình thực tế. Không giả định có cluster dự phòng nếu tổ chức chưa triển khai.

### 9.3. Lịch refresh

Lịch refresh cần căn cứ:

- Giờ dữ liệu nguồn hoàn tất.
- Thời gian xử lý dự kiến.
- Deadline người dùng cần báo cáo.
- Khoảng thời gian nguồn bảo trì.
- Capacity và giới hạn license hiện hành.
- Khả năng chạy đồng thời của các model khác.

Giới hạn refresh thay đổi theo loại license, workspace/capacity và chính sách dịch vụ. Hãy kiểm tra cấu hình hiện hành của tenant thay vì dùng một con số cố định trong tài liệu.

### 9.4. Import và DirectQuery khi cập nhật

Với Import, refresh nạp dữ liệu vào model. Với DirectQuery, truy vấn thường được gửi tới nguồn khi người dùng tương tác, chịu ảnh hưởng bởi source, gateway, cache và concurrency. Một lần refresh semantic model không đồng nghĩa toàn bộ dữ liệu DirectQuery đã được sao chép mới vào model.

Ghi rõ storage mode theo bảng hoặc model để người vận hành hiểu đúng khi kiểm tra freshness.

## 10. Theo dõi refresh và độ mới dữ liệu

### 10.1. Refresh history

Trong Power BI Service, mở semantic model settings hoặc refresh history theo giao diện tenant hiện hành để kiểm tra:

- Thời điểm bắt đầu và kết thúc.
- Trạng thái thành công/thất bại.
- Loại refresh.
- Thông tin lỗi được cung cấp.
- Lần refresh thành công gần nhất.

Kết hợp lịch sử này với log nguồn, gateway và hệ thống điều phối nếu cần điều tra sâu hơn.

### 10.2. Bảng log vận hành

Một bảng log có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| ModelID | Định danh semantic model |
| ScheduledCycleID | Mã lần chạy theo lịch |
| AttemptID | Mã từng lần thử |
| AttemptType | Scheduled, manual retry hoặc recovery |
| StartedAt / CompletedAt | Thời gian bắt đầu/kết thúc |
| Status | Success, Failed, Cancelled |
| SourceWatermark | Mốc dữ liệu mới nhất ở nguồn |
| RowsLoaded | Số dòng được nạp nếu có |
| ErrorCategory | Credential, gateway, source, schema, timeout, quality |
| ReleaseVersion | Phiên bản model/report liên quan |

ScheduledCycleID giúp nhóm các lần retry vào cùng một chu kỳ nghiệp vụ. Không đếm một retry thành một scheduled cycle mới.

### 10.3. Phân biệt lỗi refresh và lỗi dữ liệu

Refresh thành công chỉ chứng minh quy trình nạp hoàn tất theo trạng thái kỹ thuật. Nó không chứng minh doanh thu, số đơn hoặc KPI đúng. Sau refresh cần chạy kiểm tra:

- Row count và distinct key.
- Tổng tiền và số lượng giao dịch.
- Min/Max date và source watermark.
- Null, duplicate và giá trị ngoài miền.
- So sánh với nguồn chuẩn hoặc control total.
- Các KPI trọng yếu và thay đổi bất thường.

Không phát hành trạng thái “Data fresh” nếu refresh thành công nhưng data quality check thất bại.

## 11. Phân loại nguyên nhân cập nhật thất bại

| Nhóm lỗi | Dấu hiệu | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| Credentials/authentication | Token hết hạn, sai tài khoản hoặc không được phép | Kiểm tra identity, credential và consent |
| Gateway | Gateway offline, data source mapping sai | Kiểm tra trạng thái gateway, node và data source |
| Source/network | Máy chủ không truy cập, timeout hoặc service gián đoạn | Kiểm tra nguồn, mạng và thời gian phản hồi |
| Schema drift | Cột bị đổi tên, xóa hoặc thay kiểu | So schema mới với query/model contract |
| Query/resource | Query quá nặng, vượt timeout hoặc thiếu tài nguyên | Xem query duration, model size và capacity |
| Privacy/permissions | Privacy level hoặc quyền nguồn không phù hợp | Kiểm tra quyền, privacy setting và policy |
| Data quality | Dữ liệu lỗi, khóa trùng hoặc giá trị không hợp lệ | Chạy kiểm tra dữ liệu và truy nguồn |
| Configuration | Parameter, path hoặc connection trỏ sai môi trường | Kiểm tra environment parameter và release config |

Không nên bấm Refresh liên tục khi nguyên nhân chưa được hiểu. Lặp lại cùng lỗi có thể làm tăng tải nguồn và không cải thiện khả năng phục hồi.

## 12. Runbook xử lý refresh thất bại

### 12.1. Tiếp nhận và xác định ảnh hưởng

1. Xác định semantic model, report và audience bị ảnh hưởng.
2. Ghi thời điểm lỗi, scheduled cycle và error detail.
3. Xác định lần refresh thành công gần nhất.
4. Kiểm tra source watermark và mức độ dữ liệu đang stale.
5. Xác định có dashboard hoặc quy trình quyết định quan trọng phụ thuộc vào dữ liệu này không.
6. Thông báo trạng thái cho owner và người dùng theo mức độ ảnh hưởng.

### 12.2. Chẩn đoán theo thứ tự

- Credentials: identity có hết hạn hoặc bị thu hồi không?
- Gateway: service có online, data source có đúng và truy cập được không?
- Source: máy chủ hoặc file nguồn có sẵn sàng không?
- Schema: tên cột, kiểu dữ liệu hoặc cấu trúc có thay đổi không?
- Query: bước nào tốn thời gian hoặc trả lỗi?
- Quality: dữ liệu có vi phạm quy tắc bắt buộc không?
- Configuration: parameter có trỏ nhầm DEV/TEST/PROD không?

Ghi lại error message gốc và bằng chứng trước khi sửa để có thể xác định nguyên nhân.

### 12.3. Khôi phục

1. Sửa nguyên nhân trong môi trường phù hợp.
2. Chạy thử query hoặc refresh ở TEST nếu có thay đổi schema/model.
3. Kiểm tra row count, distinct key, tổng tiền và watermark.
4. Xác nhận RLS và KPI trọng yếu không thay đổi ngoài dự kiến.
5. Chạy manual retry hoặc khôi phục lịch theo quy trình vận hành.
6. Kiểm tra refresh history và trạng thái dữ liệu sau khi chạy.
7. Cập nhật freshness timestamp và thông báo phục hồi.
8. Ghi nguyên nhân gốc, hành động khắc phục và phòng ngừa.

Với Import model, dữ liệu của lần refresh thành công gần nhất thường vẫn có thể được người dùng xem khi lần refresh mới thất bại. Tuy nhiên, phải xác minh trạng thái thực tế và đánh dấu dữ liệu cũ; không khẳng định báo cáo là mới chỉ vì report vẫn mở được.

## 13. Diễn tập lỗi trong môi trường TEST

### 13.1. Nguyên tắc diễn tập

- Chỉ diễn tập trong workspace TEST và trên nguồn dữ liệu thử nghiệm.
- Dùng bản sao dữ liệu, không sửa file nguồn production.
- Thông báo trước cho người tham gia.
- Ghi lại trạng thái trước khi gây lỗi.
- Có cách khôi phục rõ ràng và người chịu trách nhiệm.
- Không dừng gateway production, thay credential thật hoặc làm hỏng nguồn dùng chung để tạo lỗi.

### 13.2. Kịch bản schema drift

Giả sử query TEST yêu cầu cột `NetRevenue` nhưng một file CSV thử nghiệm bị đổi tên thành `NetSales`.

Quy trình diễn tập:

1. Ghi baseline số file, số dòng, tổng doanh thu và thời điểm refresh thành công.
2. Tạo bản sao file trong thư mục TEST.
3. Đổi tên cột trong bản sao để mô phỏng schema drift.
4. Chạy refresh TEST.
5. Ghi error message, query/bước lỗi và ảnh hưởng.
6. Xác nhận quy trình không phát hành bảng kết quả thiếu file như dữ liệu hoàn chỉnh.
7. Khôi phục tên cột hoặc cập nhật schema contract có phê duyệt.
8. Refresh lại TEST.
9. Đối chiếu row count, distinct key, tổng doanh thu và watermark với baseline kỳ vọng.
10. Lưu biên bản diễn tập và bài học.

### 13.3. Kịch bản gateway unavailable

Nếu có gateway TEST riêng, có thể diễn tập tình huống gateway không truy cập được theo quy trình quản trị đã duyệt. Nếu không có môi trường gateway thử nghiệm, dùng kịch bản mô phỏng trên giấy hoặc log mẫu; không dừng gateway đang phục vụ production.

Người diễn tập cần chỉ ra:

- Cách xác định lỗi nằm ở gateway hay nguồn dữ liệu.
- Ai chịu trách nhiệm khôi phục gateway.
- Nguồn và semantic model nào bị ảnh hưởng.
- Khi nào cần chạy lại refresh.
- Cách xác minh dữ liệu sau khôi phục.

## 14. Hiển thị trạng thái và giao tiếp với người dùng

### 14.1. Trạng thái freshness trên dashboard

Nên hiển thị:

- Last successful refresh.
- Source data as-of time.
- Refresh status.
- Freshness lag hoặc ngưỡng freshness.
- Trạng thái kiểm tra dữ liệu.
- Link hoặc hướng dẫn liên hệ khi có incident.

Không chỉ hiển thị thời gian refresh nếu nguồn dữ liệu đã cũ trước thời điểm nạp. Source watermark giúp người dùng hiểu dữ liệu thực sự phản ánh đến lúc nào.

### 14.2. Mẫu thông báo sự cố

Thông báo cần có:

- Tên report/model bị ảnh hưởng.
- Thời điểm phát hiện.
- Kỳ hoặc phạm vi dữ liệu có thể cũ.
- Trạng thái hiện tại và lần dữ liệu tốt gần nhất.
- Hành động đang thực hiện.
- Thời điểm cập nhật tiếp theo dự kiến.
- Owner hoặc kênh hỗ trợ.

Không gửi chi tiết credentials, token, thông tin máy chủ nhạy cảm hoặc dữ liệu khách hàng trong thông báo rộng.

### 14.3. Khi nào được đánh dấu phục hồi?

Chỉ đánh dấu phục hồi khi:

- Refresh hoàn tất thành công.
- Data quality checks bắt buộc đạt.
- Các tổng kiểm soát khớp nguồn.
- Freshness đáp ứng SLO hoặc được owner chấp nhận ngoại lệ.
- Report/app hiển thị đúng dữ liệu cho người dùng.
- Incident log được cập nhật.

## 15. Quản trị vận hành và cải tiến liên tục

### 15.1. Phân công vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Business owner | Xác nhận KPI, mức ảnh hưởng và ưu tiên phục hồi |
| BI owner | Chịu trách nhiệm report, semantic model và release |
| Data/source owner | Xử lý chất lượng và khả năng sẵn sàng nguồn |
| Gateway/platform admin | Quản trị gateway, capacity và kết nối |
| Security/IAM owner | Quản lý identity, group và quyền |
| Support/on-call | Tiếp nhận cảnh báo, điều phối và cập nhật incident |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng cần ghi rõ người ra quyết định và người thực hiện.

### 15.2. Post-incident review

Sau sự cố, ghi:

- Timeline phát hiện, ảnh hưởng, khôi phục.
- Root cause và các yếu tố góp phần.
- Dữ liệu hoặc người dùng bị ảnh hưởng.
- Vì sao monitoring hoặc kiểm soát không phát hiện sớm.
- Hành động sửa lỗi và phòng ngừa.
- Owner và deadline.
- Cách xác minh hành động đã hiệu quả.

Tập trung vào cải thiện quy trình, dữ liệu và kiểm soát thay vì chỉ tìm người để quy trách nhiệm.

### 15.3. Theo dõi xu hướng

Rà soát định kỳ:

- Tỷ lệ refresh thành công và đúng hạn.
- P50/P95 refresh duration.
- P50/P95 report load time.
- Freshness lag.
- Số incident theo nguyên nhân.
- Thời gian phát hiện và khôi phục.
- Tỷ lệ kiểm tra dữ liệu đạt.
- Mức sử dụng và phản hồi của người dùng.

Nếu một KPI xấu đi liên tục, mở hành động cải tiến thay vì chỉ tăng số lần retry hoặc tăng capacity mà chưa hiểu nguyên nhân.

## 16. Quy trình hoàn chỉnh từ đo hiệu năng đến phục hồi

1. Xác định người dùng, mục tiêu báo cáo và SLO.
2. Chọn storage mode và hiểu đường đi của dữ liệu.
3. Đo baseline report, visual, model và refresh.
4. Tối ưu model, DAX, Power Query và bố cục dựa trên số đo.
5. Kiểm thử theo persona, filter và RLS.
6. Hoàn tất checklist phát hành ở DEV/TEST.
7. Publish nội dung đã duyệt lên PROD.
8. Cấu hình credentials, gateway, connection và lịch refresh.
9. Chạy refresh xác nhận, đối soát và kiểm tra freshness.
10. Publish/update app nếu nội dung app thay đổi.
11. Theo dõi refresh history, performance và data quality.
12. Khi lỗi xảy ra, phân loại, thông báo, chẩn đoán và phục hồi theo runbook.
13. Diễn tập lỗi định kỳ trong môi trường TEST.
14. Ghi post-incident review và cải tiến SLO/runbook.

## 17. Bài thực hành: vận hành dashboard doanh thu

**Tình huống:** dashboard Sales Executive dùng semantic model Import. Báo cáo cần sẵn sàng trước 06:30 mỗi ngày làm việc. Nguồn dữ liệu có watermark; báo cáo được phân phối qua Power BI app. Nhóm BI đã đo hiệu năng trong môi trường TEST và ghi nhận số liệu tháng gần nhất:

| Chỉ số | Kết quả | SLO minh họa |
| --- | ---: | ---: |
| Scheduled refresh runs due | 30 | — |
| Scheduled refresh runs succeeded | 29 | ≥ 98% |
| Scheduled runs completed by 06:30 | 27 | ≥ 95% |
| Scheduled refresh runs failed | 1 | Càng thấp càng tốt |
| Refresh duration p95 | 18 phút | ≤ 20 phút |
| Report load time p50 | 3,4 giây | Theo dõi |
| Report load time p95 | 6,8 giây | ≤ 5 giây |
| Source watermark | 05:55 | — |
| Latest successful refresh completed | 06:18 | — |
| Required data quality checks passed | 12/12 | 100% |

Một scheduled run trong tháng thất bại do gateway TEST bị offline trong diễn tập. Lần retry thủ công sau khi gateway được khôi phục thành công; scheduled attempt ban đầu vẫn được ghi là thất bại trong log. Trong 29 scheduled run thành công, có 27 run hoàn tất đúng hạn và 2 run hoàn tất trễ sau 06:30.

Trong diễn tập thứ hai, nhóm thay tên cột `NetRevenue` thành `NetSales` trong một file nguồn TEST. Refresh thất bại do schema mismatch. Nhóm khôi phục tên cột, chạy lại refresh và đối chiếu dữ liệu.

**Yêu cầu:**

1. Tính scheduled refresh success rate và on-time refresh rate.
2. Tính freshness lag tại lần refresh thành công mới nhất.
3. Xác định SLO nào đạt và chưa đạt.
4. Phân biệt refresh failure với report performance issue.
5. Đề xuất cách điều tra gateway offline.
6. Nêu các bước khôi phục sau lỗi schema mismatch.
7. Giải thích vì sao manual retry thành công không được xóa scheduled failure khỏi log.
8. Đề xuất tối thiểu ba biện pháp cải thiện p95 report load time.
9. Xác định khi nào cần update Power BI app và khi nào chỉ cần refresh semantic model.
10. Viết nội dung thông báo ngắn cho người dùng khi dữ liệu chưa đạt freshness SLO.

### 17.1. Phần tự đối chiếu

- Scheduled refresh success rate = 29/30 × 100% = **96,7%**, chưa đạt SLO 98%.
- On-time refresh rate = 27/30 × 100% = **90%**, chưa đạt SLO 95%.
- Freshness lag = 06:18 − 05:55 = **23 phút**, đạt SLO ≤ 30 phút.
- Refresh duration p95 = 18 phút, đạt SLO ≤ 20 phút.
- Report load time p95 = 6,8 giây, chưa đạt SLO ≤ 5 giây.
- Data quality checks = 12/12 = **100%**, đạt yêu cầu.
- Gateway offline là lỗi kết nối hạ tầng; schema mismatch là lỗi hợp đồng cấu trúc dữ liệu. Cần xử lý theo hai nhánh khác nhau.
- Retry thành công là một attempt phục hồi; scheduled attempt ban đầu vẫn là thất bại để đo đúng độ tin cậy lịch.
- Sau schema mismatch: xác định file/bước lỗi, khôi phục hoặc phê duyệt schema mới, refresh TEST, kiểm tra row count, key, tổng doanh thu, watermark và KPI trước khi phát hành.
- Cải thiện report p95: dùng Performance Analyzer tìm visual chậm; giảm visual và interactions không cần; tối ưu model/relationship; tối ưu DAX sau khi đo; kiểm tra custom visual và filter cardinality.
- Chỉ refresh semantic model nếu dữ liệu thay đổi mà nội dung app không đổi. Update app khi report, navigation, audience hoặc nội dung phân phối thay đổi.
- Thông báo cần nêu report bị ảnh hưởng, thời điểm dữ liệu tốt gần nhất, trạng thái refresh, hành động khắc phục và thời điểm cập nhật tiếp theo; không công bố chi tiết kỹ thuật nhạy cảm.

**Ghi nhớ:** Đo riêng tốc độ report, thời gian refresh và độ mới dữ liệu. Công bố nội dung qua quy trình có kiểm thử; theo dõi refresh history, gateway và data quality; diễn tập lỗi trong TEST; chỉ đánh dấu phục hồi sau khi refresh, đối soát và freshness đều được xác nhận.
