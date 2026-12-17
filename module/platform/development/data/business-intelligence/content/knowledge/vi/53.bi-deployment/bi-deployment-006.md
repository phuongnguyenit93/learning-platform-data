# Kiểm tra kết nối, quyền, lịch cập nhật và dữ liệu sau triển khai

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Lập kế hoạch kiểm tra sau khi đưa báo cáo BI từ môi trường phát triển sang môi trường sử dụng.
2. Xác minh kết nối nguồn, gateway/bridge, network, driver và credentials.
3. Kiểm tra quyền của người xem, người chỉnh sửa, service account và phạm vi RLS/CLS.
4. Xác nhận lịch refresh, múi giờ, thứ tự phụ thuộc, retry và cảnh báo.
5. Đối soát dữ liệu sau triển khai bằng row count, khóa, tổng chỉ số, kỳ dữ liệu và các trường hợp biên.
6. Phân biệt refresh thành công với dữ liệu đầy đủ, mới và đúng nghiệp vụ.
7. Thực hiện smoke test và regression test bằng tài khoản đại diện.
8. Theo dõi hiệu năng, refresh history và lỗi sau phát hành.
9. Ghi nhận bằng chứng nghiệm thu, xử lý sai lệch và rollback khi cần.
10. Xây dựng checklist bàn giao vận hành cho Power BI, Tableau, Looker và Excel.

## 1. Vì sao phải kiểm tra sau triển khai?

Một báo cáo chạy đúng trên máy của người phát triển chưa chắc hoạt động đúng sau khi publish. Môi trường production có thể dùng nguồn dữ liệu, credentials, gateway, quyền truy cập, tham số, lịch refresh và dữ liệu khác với môi trường phát triển.

Các lỗi thường chỉ xuất hiện sau triển khai:

- Server không phân giải được hostname hoặc không truy cập được database.
- Gateway/Bridge đang offline, dùng driver khác hoặc không có quyền tới nguồn.
- Credentials hết hạn hoặc được cấu hình bằng tài khoản cá nhân đã chuyển bộ phận.
- Người xem mở được dashboard nhưng visual lỗi vì không có quyền model/dataset.
- RLS lọc sai vì UPN, email hoặc user attribute trong production khác môi trường test.
- Lịch refresh chạy sai múi giờ, chạy trước pipeline upstream hoặc không đủ thời gian hoàn tất.
- Incremental refresh không nhận thay đổi lịch sử hoặc refresh chỉ thành công một phần.
- Tổng doanh thu, số đơn hoặc ngày báo cáo khác môi trường phát triển do timezone, filter hoặc dữ liệu production.
- Dashboard tải chậm do volume thật lớn hơn dữ liệu mẫu.

Vì vậy, nghiệm thu sau triển khai cần kiểm tra đồng thời bốn nhóm: **kết nối, quyền, lịch cập nhật và tính đúng của dữ liệu**. Cần thêm theo dõi vận hành và phương án khôi phục để phát hiện lỗi sau khi người dùng bắt đầu sử dụng.

Phạm vi của module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Việc kiểm tra sau triển khai bảo đảm các chỉ số đã chuẩn hóa vẫn đúng khi chạy trong môi trường và quyền truy cập thực tế.

## 2. Xác định phạm vi nghiệm thu

Trước khi kiểm tra, lập danh sách thành phần đã triển khai:

| Thành phần | Nội dung cần ghi |
|---|---|
| Report/dashboard | Tên, URL, workspace/project/folder, phiên bản |
| Semantic model/dataset | Tên, version, nguồn, owner |
| Data source | Server, database, schema, view/table, connector |
| Connection runtime | Gateway, Bridge, cloud connection hoặc direct connection |
| Credentials | Loại danh tính, owner, ngày hết hạn/rotate nếu có |
| Permissions | Group, role, viewer/editor, RLS/CLS |
| Refresh | Kiểu full/incremental/live, lịch, timezone, owner |
| Upstream dependencies | Pipeline, warehouse table, extract hoặc PDT |
| Data contract | Grain, khóa, KPI, freshness SLA và quy tắc đối soát |
| Support | Người trực, kênh báo lỗi, escalation và thời gian hỗ trợ |

### 2.1. Xác định môi trường và phiên bản

Ghi rõ:

- Development, Test/UAT hay Production.
- Release ID hoặc commit/build number.
- Thời điểm triển khai và người thực hiện.
- Phiên bản report, model, query và data contract.
- Các tham số môi trường đã thay đổi.
- Các thay đổi được phê duyệt trong release.

Không dùng một URL hoặc tên workspace để suy ra môi trường. Hãy xác minh endpoint, project, database và dataset thực tế mà report đang truy cập.

### 2.2. Chốt tiêu chí nghiệm thu trước khi test

Ví dụ:

- Tất cả nguồn dữ liệu chính kết nối được.
- Refresh thử nghiệm hoàn tất và không có lỗi dependency.
- Người dùng đúng vai trò mở được report.
- Người dùng ngoài phạm vi bị từ chối hoặc không nhận được dữ liệu.
- Các KPI trọng yếu khớp nguồn tham chiếu trong tolerance đã phê duyệt.
- Freshness đạt SLA.
- Dashboard đáp ứng ngưỡng phản hồi đã thống nhất.
- Có owner, lịch giám sát và rollback plan.

Ngưỡng phải lấy từ yêu cầu nghiệp vụ hoặc SLA đã được duyệt. Không tự đặt một mức dung sai tiền tệ, số dòng hoặc thời gian refresh chung cho mọi báo cáo.

## 3. Kiểm tra kết nối nguồn dữ liệu

Kết nối BI thường gồm nhiều lớp. Test một kết nối từ máy phát triển không chứng minh service production có thể kết nối.

### 3.1. Kiểm tra endpoint và network

Xác nhận:

1. Hostname, port, database, project và schema đúng môi trường.
2. DNS phân giải được từ runtime thực thi query.
3. Firewall, allowlist, VPN, private endpoint hoặc VPC route cho phép kết nối.
4. TLS/certificate còn hiệu lực và hostname khớp chứng thư.
5. Proxy hoặc network policy không chặn request.
6. Nguồn dữ liệu không bị giới hạn IP chỉ cho máy cá nhân.
7. Connection timeout và query timeout phù hợp với workload.

Khi kết nối thất bại, ghi lại nơi lỗi xảy ra: từ BI service tới gateway, từ gateway tới database hay từ database tới schema/table. Không chia sẻ mật khẩu, token hoặc connection string có secret trong ticket/evidence.

### 3.2. Kiểm tra driver và connector

Driver trên máy gateway/Bridge phải tương thích với connector, hệ điều hành và phiên bản nền tảng. Sau nâng cấp driver, kiểm tra lại:

- Driver version và architecture.
- Authentication mode.
- SSL/TLS options.
- Encoding và locale.
- Query folding hoặc khả năng pushdown nếu công cụ phụ thuộc.
- Kiểu dữ liệu date/time, decimal và timezone.
- Khả năng thực hiện query bằng đúng service identity.

Một kết nối có thể Test Connection thành công nhưng query thực tế vẫn lỗi do thiếu quyền schema, view, stored procedure hoặc function. Hãy chạy một truy vấn đọc nhỏ trên đúng bảng được report sử dụng.

### 3.3. Gateway, Bridge và cloud connection

| Thành phần | Vai trò | Kiểm tra sau triển khai |
|---|---|---|
| Power BI Gateway | Cầu nối giữa Power BI Service và nguồn trong mạng riêng | Trạng thái online, cluster, datasource mapping, credentials, driver, quyền máy chủ |
| Tableau Bridge | Cho Tableau Cloud truy cập nguồn nằm trong mạng riêng | Client online, pool/connection mapping, credentials, schedule và log |
| Cloud connection | Kết nối trực tiếp từ dịch vụ tới nguồn cloud | Endpoint, region, authentication, network policy và quyền |
| Direct connection | Nền tảng truy vấn nguồn theo yêu cầu | Network, concurrency, timeout, credentials và query permissions |

Gateway hoặc Bridge online không có nghĩa mọi datasource đều hoạt động. Kiểm tra đúng connection được gắn với từng published data source/model và chạy query thử.

### 3.4. Kiểm tra credentials

Phân biệt các loại danh tính:

- Người xem report.
- Người sở hữu report hoặc workbook.
- Tài khoản kết nối nguồn dữ liệu.
- Service account chạy refresh/pipeline.
- Tài khoản quản trị gateway hoặc nền tảng.

Ghi lại loại authentication và owner của credential, không ghi secret:

- OAuth/SSO.
- Database username/password được quản lý.
- Service principal hoặc workload identity.
- Key/secret được lưu trong secret manager.
- Windows/domain credential nếu hệ thống yêu cầu.

Kiểm tra credential còn hiệu lực, có quyền tối thiểu, có quy trình rotate và không phụ thuộc tài khoản cá nhân dễ bị vô hiệu hóa. Nếu dùng owner credentials, xác định rõ report đang query bằng quyền của ai và người xem có thể nhận dữ liệu rộng hơn quyền nguồn cá nhân hay không.

### 3.5. Test query bằng đúng identity

Thực hiện truy vấn nhỏ nhưng có ý nghĩa:

~~~sql
SELECT
  COUNT(*) AS row_count,
  MIN(order_date) AS min_order_date,
  MAX(order_date) AS max_order_date
FROM bi_prod.reporting.sales_fact;
~~~

Chạy từ đúng runtime/connection của môi trường đích. Ghi query ID, thời gian, kết quả và identity thực thi. Không dùng tài khoản Admin để thay thế test của service account hoặc viewer.

## 4. Kiểm tra quyền sau triển khai

Quyền trong Development có thể khác Production vì group, UPN, workspace role, folder ACL, model permission và user attribute có thể chưa được đồng bộ.

### 4.1. Kiểm tra theo persona

Chọn ít nhất các tài khoản đại diện:

- Viewer chỉ xem dashboard.
- Analyst được Explore/query trong phạm vi được giao.
- Report Author được sửa nội dung trong folder được giao.
- Data/Model Developer chỉ phát triển ở môi trường được phép.
- Executive chỉ xem KPI tổng hợp được duyệt.
- User bị giới hạn theo Region/Department.
- Service account refresh.

Với mỗi persona, kiểm tra:

1. Đăng nhập đúng tenant/site.
2. Mở đúng report URL.
3. Xem các visual chính.
4. Thay filter và drill-through.
5. Mở model/Explore trực tiếp nếu role cho phép.
6. Thử export/download.
7. Xác minh user không thấy row/column ngoài scope.
8. Kiểm tra quyền edit/share/publish không vượt nhiệm vụ.

### 4.2. Kiểm tra RLS và CLS

RLS phải được thực thi ở warehouse, semantic model hoặc policy server-side. Filter trên dashboard không phải biện pháp bảo mật.

Ví dụ test:

| Persona | Hành động | Expected |
|---|---|---|
| Sales North | Mở dashboard Sales | Chỉ thấy North |
| Sales North | Chọn Region South | Không có dữ liệu South |
| Sales South | Mở dashboard Sales | Chỉ thấy South |
| Finance Analyst | Xem Margin | Được phép theo role |
| Executive | Truy vấn Salary | Bị từ chối |
| Viewer | Export underlying data nhạy cảm | Bị từ chối nếu policy không cho |

Kiểm tra user thuộc nhiều group để phát hiện quyền cộng dồn. Xác minh UPN/email thực tế khớp bảng mapping và session đã nhận user attributes mới.

### 4.3. Quyền hiệu lực ở từng nền tảng

**Power BI**

- Workspace role và app audience.
- Semantic model Read/Build và quyền chia sẻ.
- RLS role membership.
- OLS nếu bảo vệ bảng/cột.
- Quyền export và download.
- Người có quyền Admin/Member/Contributor trong workspace có thể không bị RLS giới hạn như Viewer; cần kiểm thử bằng Viewer thực tế.

**Tableau**

- Site role.
- Project, workbook và published data source permissions.
- User filter/data policy.
- Quyền Download Full Data, Download Workbook, Web Edit và Share.
- Group membership và permission rules kế thừa.

**Looker**

- Group, role, permission set và model set.
- Content access ở folder.
- User attributes, access_filter và access_grant.
- Quyền Explore, xem Look/dashboard, schedule và download.

**Excel**

- Quyền file ở SharePoint/OneDrive hoặc vị trí lưu trữ.
- Viewer/Editor và quyền folder kế thừa.
- Quyền truy cập nguồn dữ liệu ngoài workbook.
- File copy/export được lưu ngoài vùng quản lý.
- Protect Sheet không thay thế quyền truy cập file hoặc RLS ở nguồn.

### 4.4. Kiểm tra đường truy cập phụ

Ngoài mở dashboard, cần kiểm tra:

- Link trực tiếp tới report, workbook hoặc Look.
- Explore/model hoặc semantic model trực tiếp.
- Export PDF, CSV, Excel và underlying data.
- Subscription/schedule email.
- API và embedded analytics.
- File đã download hoặc copy.
- Service account hoặc owner credentials.

Một dashboard hiển thị đúng nhưng API hoặc export trả dữ liệu ngoài phạm vi vẫn là lỗi nghiệm thu.

## 5. Kiểm tra lịch cập nhật và phụ thuộc

Lịch refresh chỉ hoạt động đúng khi nguồn sẵn sàng, pipeline upstream hoàn tất và danh tính chạy refresh có quyền.

### 5.1. Xác định loại cập nhật

| Kiểu | Đặc điểm | Điểm cần kiểm tra |
|---|---|---|
| Full refresh | Đọc/tính lại toàn bộ phạm vi | Thời gian, volume, timeout và khả năng hoàn tất |
| Incremental refresh | Chỉ xử lý partition/window được cấu hình | Watermark, overlap, late-arriving, update/delete |
| Live/direct query | Query nguồn khi người dùng truy cập | Availability, concurrency, timeout, query cost |
| Extract/PDT | Tạo bản dữ liệu lưu hoặc bảng dẫn xuất | Build schedule, freshness và cache |
| Spreadsheet refresh | Làm mới query/connection trong workbook | Credentials, refresh mode và người sở hữu |

Không nhầm refresh dữ liệu với refresh cache hoặc tải lại trang. Một report có thể tải lại giao diện mà dữ liệu vẫn cũ.

### 5.2. Vẽ thứ tự phụ thuộc

Ví dụ:

~~~mermaid
flowchart TD
    A[Hệ thống nguồn] --> B[Ingestion / CDC]
    B --> C[Warehouse staging]
    C --> D[Transform và data quality]
    D --> E[Sales mart / semantic model]
    E --> F[Refresh extract hoặc dataset]
    F --> G[Dashboard và subscription]
    D --> H[Reconciliation]
    E --> H
    H --> I[Release freshness status]
~~~

Refresh downstream trước khi upstream hoàn tất có thể tạo báo cáo thiếu dữ liệu dù job downstream báo Success. Nên dùng dependency orchestration hoặc kiểm tra readiness trước khi refresh report.

### 5.3. Chốt múi giờ và thời điểm

Với mỗi lịch, ghi:

- Timezone của lịch.
- Timezone của timestamp trong nguồn.
- Ngày nghiệp vụ và cutoff.
- Thời điểm upstream hoàn tất.
- Thời gian dự phòng cho retry.
- Thời điểm người dùng cần báo cáo.

Ví dụ, báo cáo vận hành cần sẵn sàng lúc 07:00 Asia/Ho_Chi_Minh. Pipeline nguồn dự kiến xong 05:30; transform xong 06:00; semantic refresh bắt đầu sau đó; kiểm tra dữ liệu và publish status trước 06:45. Đây chỉ là ví dụ lịch, phải thay theo SLA thực tế.

Tránh giả định timezone của trình duyệt, workspace, gateway và database luôn giống nhau. Với lịch có daylight saving time, kiểm tra cách nền tảng diễn giải giờ mùa hè/mùa đông.

### 5.4. Kiểm tra incremental policy

Với incremental refresh, xác minh:

- Partition key đúng trường ngày.
- RangeStart/RangeEnd hoặc watermark đúng kiểu dữ liệu.
- Query folding còn hoạt động nếu yêu cầu.
- Refresh window đủ bao phủ độ trễ và sửa đổi thường gặp.
- Có cơ chế xử lý thay đổi ngoài lookback.
- Delete event/tombstone được xử lý.
- Retry không tạo duplicate.
- Checkpoint chỉ được cập nhật sau khi batch thành công.

Một lần refresh thành công không chứng minh dữ liệu lịch sử đã được cập nhật. Hãy kiểm tra một bản ghi đến muộn và một bản ghi sửa trong kỳ cũ bằng dữ liệu test.

### 5.5. Thiết lập retry và cảnh báo

Quy định:

- Số lần retry và khoảng chờ.
- Lỗi nào có thể retry: network timeout, transient service error.
- Lỗi nào cần xử lý cấu hình: credential hết hạn, permission denied, schema mismatch.
- Ai nhận cảnh báo.
- Khi nào dừng refresh để tránh lặp vô hạn.
- Cách chạy lại có kiểm soát.
- Cách đánh dấu report stale khi refresh thất bại.

Không gửi dashboard với dữ liệu cũ mà vẫn hiển thị như đã cập nhật. Nếu refresh lỗi, cần hiển thị trạng thái, thời điểm dữ liệu gần nhất và hướng liên hệ.

## 6. Kiểm tra dữ liệu sau triển khai

Không dừng ở trạng thái job Success. Cần xác minh dữ liệu trong môi trường đích đúng với nguồn và đúng định nghĩa metric.

### 6.1. Kiểm tra phạm vi dữ liệu

Ghi nhận:

- Min/max business date.
- Ngày dữ liệu mới nhất.
- Kỳ đã hoàn tất và kỳ còn mở.
- Số dòng theo ngày/tháng.
- Số dòng theo status.
- Số dòng bị loại theo quy tắc nghiệp vụ.
- Số bản ghi đến muộn hoặc được điều chỉnh.

### 6.2. Kiểm tra khóa, null và miền giá trị

~~~sql
-- Kiểm tra khóa null
SELECT COUNT(*) AS null_key_count
FROM bi_prod.reporting.sales_fact
WHERE order_line_id IS NULL;

-- Kiểm tra khóa trùng
SELECT order_line_id, COUNT(*) AS duplicate_count
FROM bi_prod.reporting.sales_fact
GROUP BY order_line_id
HAVING COUNT(*) > 1;

-- Kiểm tra trường bắt buộc
SELECT
  COUNTIF(order_date IS NULL) AS null_order_date,
  COUNTIF(region IS NULL) AS null_region,
  COUNTIF(revenue IS NULL) AS null_revenue
FROM bi_prod.reporting.sales_fact;
~~~

Expected result cần lấy từ data contract. Ví dụ order_line_id unique và not null là gate Critical; một thuộc tính mô tả có thể cho phép null theo ngưỡng được duyệt.

### 6.3. Đối soát tổng chỉ số

Chọn KPI trọng yếu và tính lại ở nguồn hoặc query tham chiếu độc lập:

~~~sql
SELECT
  DATE_TRUNC(order_date, MONTH) AS reporting_month,
  region,
  SUM(revenue) AS revenue,
  SUM(cost) AS cost,
  SUM(revenue - cost) AS profit,
  COUNT(DISTINCT order_id) AS order_count
FROM bi_prod.reporting.sales_fact
WHERE order_status = 'complete'
GROUP BY reporting_month, region
ORDER BY reporting_month, region;
~~~

So sánh cùng:

- Grain.
- Date field và timezone.
- Filter/status.
- Currency và quy tắc quy đổi.
- Return, discount, tax và adjustment.
- Phạm vi dữ liệu và thời điểm snapshot.

Không so sánh tổng theo Order Date với báo cáo kế toán theo Recognition Date. Nếu số khác, trước tiên xác nhận hai hệ thống đang đo cùng khái niệm.

### 6.4. Dùng tolerance được phê duyệt

Với chỉ số tiền, có thể so sánh chênh lệch tuyệt đối hoặc tỷ lệ:

~~~text
absolute_difference = abs(bi_value - source_value)
relative_difference = absolute_difference / abs(source_value)
~~~

Khi source_value bằng 0, không dùng phép chia trên mà cần quy tắc riêng. Với số lượng giao dịch hoặc khóa duy nhất, thường yêu cầu khớp chính xác. Với nguồn cập nhật bất đồng bộ, tolerance và cutoff phải được Metric Owner phê duyệt.

Không tự chọn tolerance chỉ để test PASS. Nếu vượt ngưỡng, ghi nhận sai lệch, phạm vi, nguyên nhân và người quyết định.

### 6.5. Kiểm tra logic hiển thị

Sau khi query dữ liệu đúng, kiểm tra dashboard:

- KPI card khớp query tham chiếu.
- Tổng và chi tiết khớp nhau theo cùng filter.
- Grand Total không bị cộng sai đối với distinct count hoặc tỷ lệ.
- Filter mặc định đúng.
- Drill-down giữ đúng filter context.
- Date hierarchy và timezone đúng.
- Currency/decimal/negative format đúng.
- Không có visual lỗi, blank bất thường hoặc nhãn cũ.
- Tooltip và mô tả chỉ số khớp metric contract.

## 7. Kiểm tra theo từng công cụ

### 7.1. Power BI

Sau khi publish:

1. Mở semantic model settings trong Power BI Service.
2. Xác minh data source credentials.
3. Kiểm tra gateway connection và datasource mapping nếu nguồn nằm trong mạng riêng.
4. Kiểm tra gateway cluster online và driver phù hợp.
5. Kiểm tra owner/service principal và quyền refresh.
6. Chạy refresh thử và xem refresh history.
7. Kiểm tra incremental partitions và policy nếu sử dụng.
8. Gán user test vào RLS roles.
9. Đăng nhập bằng Viewer thật, mở app/report và kiểm tra RLS.
10. Kiểm tra export và quyền Build/Read trên semantic model.

Lưu ý:

- Workspace Admin/Member/Contributor có quyền chỉnh sửa có thể không bị RLS giới hạn như Viewer.
- Gateway online không chứng minh datasource mapping và credentials của model đã đúng.
- Refresh history Success không thay thế đối soát KPI.
- Với incremental refresh, lần refresh đầu có thể xử lý toàn bộ archive range; cần tính thời gian và tài nguyên.
- Nếu dùng DirectQuery hoặc composite model, kiểm tra cả quyền và hiệu năng của nguồn khi người dùng tương tác.

### 7.2. Tableau

Sau khi publish workbook/data source:

1. Mở trang Connections và xác minh server/database/schema.
2. Xác minh embedded credentials hoặc prompt user credentials theo thiết kế.
3. Nếu Tableau Cloud truy cập nguồn private, kiểm tra Tableau Bridge client/pool.
4. Kiểm tra published data source và workbook cùng trỏ đúng môi trường.
5. Xác minh extract refresh schedule hoặc live connection.
6. Chạy refresh thử và kiểm tra Extract Refresh History.
7. Kiểm tra user/group, site role, project/workbook/data source permissions.
8. Đăng nhập bằng user test, kiểm tra filter/data policy, download và share.
9. Kiểm tra dashboard performance và lỗi worksheet.

Không dùng một user Creator để kết luận quyền Viewer đúng. Với extract, kiểm tra thời điểm snapshot và subrange refresh nếu nguồn có sửa dữ liệu lịch sử.

### 7.3. Looker

Sau khi triển khai LookML/content:

1. Kiểm tra connection trong Admin/Connections.
2. Dùng Test để xác minh database connection.
3. Kiểm tra database credentials, network và quyền schema.
4. Xác minh model set và permission set của role.
5. Chạy Content Validator hoặc quy trình validation tương ứng cho thay đổi LookML.
6. Kiểm tra PDT/datgroup trigger và trạng thái build.
7. Kiểm tra schedules, recipients và credentials thực thi.
8. Đăng nhập bằng user test, mở Explore/dashboard và kiểm tra user attributes/access filters.
9. Kiểm tra query history, lỗi và thời gian phản hồi.

LookML validation thành công không chứng minh dữ liệu trong database đã đầy đủ. PDT build thành công cũng cần kiểm tra freshness và đối soát.

### 7.4. Excel và Power Query

Sau khi phân phối workbook:

1. Mở file bằng tài khoản người dùng đích.
2. Kiểm tra link tới file nguồn, database, SharePoint hoặc thư mục dùng chung.
3. Xác minh credentials và privacy level của các nguồn Power Query.
4. Refresh từng query/connection quan trọng.
5. Kiểm tra query load vào worksheet hay Data Model đúng vị trí.
6. Refresh PivotTable/PivotChart và kiểm tra slicer.
7. Kiểm tra công thức, named range và external links.
8. Đảm bảo workbook không giữ kết quả cache cũ như thể là dữ liệu mới.
9. Kiểm tra quyền file, quyền folder và bản copy được tải xuống.

Excel Desktop và Excel trên web có khả năng refresh khác nhau tùy connector và cấu hình. Không giả định mọi query hoặc connection sẽ tự refresh khi người dùng mở file. Hãy ghi rõ thao tác và môi trường được hỗ trợ.

## 8. Smoke test và regression test

Smoke test xác nhận các chức năng trọng yếu hoạt động sau release. Regression test kiểm tra các chức năng đã hoạt động trước đó không bị hỏng do thay đổi.

### 8.1. Smoke test tối thiểu

1. Report URL mở được.
2. Trang chính tải xong.
3. KPI chính hiển thị số liệu.
4. Filter mặc định và filter chính hoạt động.
5. Một thao tác drill-down quan trọng hoạt động.
6. Viewer đúng quyền xem được report.
7. RLS/CLS giữ đúng phạm vi.
8. Data source query thành công.
9. Refresh thử thành công.
10. Data timestamp/freshness đúng kỳ vọng.

### 8.2. Regression test

Chạy lại test liên quan tới:

- KPI formula và metric contract.
- Relationship, join và grain.
- Filter, date hierarchy và timezone.
- Export và subscription.
- RLS/CLS.
- Incremental refresh và late-arriving records.
- Performance của trang và visual trọng yếu.
- Các report downstream phụ thuộc model vừa thay đổi.

Không cần chạy toàn bộ test suite cho mọi thay đổi nhỏ nếu đã có impact analysis đáng tin cậy. Tuy nhiên, thay đổi nguồn, grain, security hoặc metric trọng yếu cần phạm vi regression rộng hơn.

## 9. Theo dõi sau triển khai

Nghiệm thu không kết thúc ngay khi smoke test PASS. Cần theo dõi một khoảng thời gian đủ bao phủ ít nhất một chu kỳ refresh thực tế và các tác vụ người dùng quan trọng.

### 9.1. Chỉ số vận hành

| Chỉ số | Theo dõi điều gì? |
|---|---|
| Connection success rate | Kết nối nguồn có ổn định không |
| Refresh success rate | Các lần cập nhật có hoàn tất không |
| Refresh duration | Có vượt cửa sổ vận hành không |
| Freshness lag | Dữ liệu trễ bao lâu so với nguồn |
| Row count variance | Khối lượng dữ liệu có thay đổi bất thường không |
| Reconciliation variance | KPI có lệch nguồn tham chiếu không |
| Query/report latency | Người dùng chờ bao lâu |
| Error rate | Visual, query hoặc schedule có lỗi không |
| Access denied events | Quyền có cấu hình sai hoặc có truy cập bất thường không |

### 9.2. Trạng thái dữ liệu trên dashboard

Nên hiển thị hoặc cung cấp nơi tra cứu:

- Last successful refresh.
- Data as-of timestamp.
- Business period đã hoàn tất.
- Trạng thái freshness: On time, Delayed hoặc Stale.
- Người liên hệ khi số liệu có vấn đề.

Không hiển thị “Last refreshed” như thể đó là “Data as of” nếu nguồn có độ trễ. Ví dụ refresh hoàn tất lúc 07:00 nhưng dữ liệu nguồn chỉ đến 06:00 thì phải phân biệt hai thời điểm.

### 9.3. Cảnh báo và escalation

Quy định:

- Ai nhận cảnh báo kết nối lỗi?
- Ai nhận cảnh báo refresh thất bại?
- Ai điều tra sai lệch KPI?
- Ai quyết định suspend dashboard?
- Ai thông báo người dùng?
- Khi nào cần rollback?

Mỗi alert cần owner, severity, thời hạn phản hồi và bước xử lý. Cảnh báo không có người nhận sẽ không giúp vận hành.

## 10. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Test Connection thất bại | DNS, firewall, TLS, endpoint hoặc credentials | Kiểm tra từ đúng runtime và log ở từng lớp |
| Gateway offline | Service dừng, máy host mất mạng hoặc cluster lỗi | Khôi phục service/host, kiểm tra log và failover |
| Query permission denied | Credential thiếu quyền schema/table/view | Xác định identity thực thi và cấp quyền tối thiểu |
| Report mở nhưng visual lỗi | Model permission, nguồn hoặc query error | Kiểm tra từng visual, model và query history |
| Viewer thấy dữ liệu sai vùng | RLS mapping, UPN hoặc quyền cộng dồn | Kiểm tra user thực, group và policy ở lớp server |
| Refresh chạy trước upstream | Dependency chưa hoàn tất | Dùng orchestration/readiness check và sắp lịch lại |
| Refresh Success nhưng thiếu dữ liệu | Source chưa hoàn tất, filter sai hoặc incremental window quá ngắn | Kiểm tra watermark, source cutoff, row count và late-arriving |
| KPI khác môi trường Dev | Snapshot, timezone, currency, filter hoặc metric version | So sánh cùng dữ liệu, cùng định nghĩa và cùng thời điểm |
| Dashboard tải chậm | Volume, query plan, visual hoặc concurrency | Đo query/report latency và tối ưu đúng lớp |
| Schedule email gửi sai người | Recipient list hoặc owner credentials | Tạm dừng schedule, xác minh recipients và quyền |
| Excel hiển thị dữ liệu cũ | Cache hoặc query không refresh | Kiểm tra refresh state, connection và timestamp |

## 11. Rollback và khôi phục

Rollback cần được chuẩn bị trước release. Không chờ đến khi production lỗi mới tìm bản cũ.

### 11.1. Khi nào rollback?

Ví dụ:

- Dữ liệu nhạy cảm bị lộ do quyền sai.
- KPI trọng yếu sai vượt tolerance.
- Refresh làm hỏng bảng đích hoặc mất dữ liệu.
- Report không truy cập được trong thời gian vượt SLA.
- Schema change làm nhiều dashboard downstream lỗi.

Lỗi bảo mật nghiêm trọng cần chặn truy cập ngay theo incident process; rollback report một mình có thể không thu hồi được file đã export hoặc token đã phát hành.

### 11.2. Thành phần cần lưu

- Phiên bản report/workbook/LookML.
- Phiên bản semantic model và data contract.
- Cấu hình kết nối không chứa secret.
- Lịch refresh trước release.
- Quyền và group mapping trước release.
- SQL/transform version.
- Snapshot hoặc chiến lược khôi phục dữ liệu.
- Release notes và owner phê duyệt.

### 11.3. Quy trình rollback

1. Xác định phạm vi ảnh hưởng và quyết định rollback.
2. Tạm dừng lịch refresh hoặc phát hành tiếp nếu có nguy cơ làm sai dữ liệu.
3. Khôi phục phiên bản report/model đã được chấp thuận.
4. Khôi phục cấu hình connection/permission từ bản kiểm soát.
5. Nếu dữ liệu đích bị thay đổi sai, khôi phục snapshot hoặc chạy backfill đã kiểm thử.
6. Chạy smoke test và reconciliation.
7. Xác nhận quyền và freshness.
8. Thông báo trạng thái cho người dùng và ghi incident.

Không rollback một bảng dữ liệu bằng cách chỉ đưa report về phiên bản cũ nếu report cũ vẫn đọc bảng đã bị ghi sai. Phải kiểm tra cả code, model, dữ liệu và cấu hình.

## 12. Hồ sơ nghiệm thu sau triển khai

Một release record nên có:

| Trường | Nội dung |
|---|---|
| Release ID | Mã phát hành |
| Environment | Production/Test |
| Report/model | Tên và version |
| Deployment time | Thời điểm và timezone |
| Connection test | PASS/FAIL, query ID và identity |
| Permission test | Persona, RLS/CLS và export |
| Refresh test | Lịch, timezone, duration và history |
| Data validation | Row count, KPI, reconciliation và tolerance |
| Smoke/regression | Test ID và kết quả |
| Open issues | Mức độ, owner và hạn xử lý |
| Rollback plan | Phiên bản và bước khôi phục |
| Approval | Report Owner, Data Owner và người nghiệm thu |

### 12.1. Mẫu bảng kết quả

| Test ID | Nhóm | Expected | Actual | Status | Evidence |
|---|---|---|---|---|---|
| DEP-001 | Connection | Query nguồn thành công | Query thành công | PASS | Query ID |
| DEP-002 | Permission | Sales North chỉ thấy North | Chỉ thấy North | PASS | Test user |
| DEP-003 | Refresh | Hoàn tất trước SLA | Hoàn tất 06:42 | PASS | Refresh history |
| DEP-004 | Data | Revenue khớp nguồn trong tolerance | Chưa có đối soát | BLOCKED | Chờ Finance |
| DEP-005 | Smoke | Dashboard chính tải được | Tải được | PASS | Screenshot |

BLOCKED không phải PASS. Nếu thiếu đối soát nghiệp vụ, không ký nghiệm thu dữ liệu chỉ vì kết nối và refresh đã thành công.

## 13. Bài thực hành: nghiệm thu dashboard doanh thu

Một nhóm BI triển khai Sales Overview từ môi trường Test lên Production. Dashboard sử dụng bảng sales_fact, semantic model Sales và có ba nhóm người dùng Sales North, Sales South và Executive.

Thông tin triển khai:

- Nguồn dữ liệu: warehouse nội bộ qua gateway.
- Fact table có Order Date, Region, Order Status, Order ID, Revenue và Cost.
- Lịch refresh dự kiến hằng ngày trước 07:00 Asia/Ho_Chi_Minh.
- Incremental refresh đọc lại 14 ngày gần nhất.
- Executive chỉ được xem KPI tổng hợp.
- Sales North và Sales South được giới hạn theo Region.

Dữ liệu tổng hợp kiểm thử cho cùng snapshot:

| Region | Complete Orders | Revenue | Cost |
|---|---:|---:|---:|
| North | 100 | 500.000 | 320.000 |
| South | 80 | 400.000 | 250.000 |
| **Total** | **180** | **900.000** | **570.000** |

Đơn vị Revenue và Cost là nghìn VND. Các số liệu là dữ liệu giả lập phục vụ nghiệm thu.

Sau triển khai, nhóm phát hiện:

- Gateway đang online.
- Refresh history báo Success lúc 06:35.
- Sales North chỉ thấy North khi mở dashboard.
- Khi đổi filter Region sang South, một bảng chi tiết vẫn trả dữ liệu South.
- Query tham chiếu ở warehouse cho tổng Revenue là 900.000.
- KPI card trong dashboard hiển thị 910.000.
- Last refreshed là 06:35 nhưng source watermark mới nhất là 06:10.

Yêu cầu:

1. Phân biệt các kiểm tra đã PASS và các kiểm tra còn FAIL/BLOCKED.
2. Giải thích vì sao gateway online và refresh Success chưa đủ nghiệm thu.
3. Xác định rủi ro trong RLS và đề xuất cách kiểm tra bằng user đại diện.
4. Liệt kê các nguyên nhân có thể làm KPI card cao hơn query tham chiếu 10.000.
5. Xác định ý nghĩa của Last refreshed và source watermark.
6. Đề xuất kiểm tra lịch refresh, upstream dependency và freshness SLA.
7. Viết release record với expected, actual, status và evidence.
8. Nêu điều kiện cần đạt trước khi mở dashboard cho người dùng.
9. Đề xuất rollback nếu RLS hoặc KPI sai không thể sửa trong cửa sổ phát hành.

### Gợi ý tự đối chiếu

- Gateway online chỉ xác nhận dịch vụ gateway đang hoạt động, chưa chứng minh mọi datasource mapping/credentials/query đều đúng.
- Refresh Success chỉ xác nhận job hoàn tất theo cơ chế nền tảng, không chứng minh dữ liệu đầy đủ hoặc KPI đúng.
- Sales North thấy South sau khi đổi filter là dấu hiệu RLS có thể chỉ được áp dụng ở một visual hoặc filter giao diện; phải test trực tiếp model/source.
- KPI card lệch 10.000 có thể do filter status, date field, duplicate join, return/discount, currency hoặc khác snapshot.
- Last refreshed 06:35 là thời điểm job hoàn tất; source watermark 06:10 là mốc dữ liệu nguồn, cần hiển thị freshness tương ứng.
- Chưa nghiệm thu cho đến khi negative RLS test và reconciliation KPI PASS.

## 14. Checklist trước khi bàn giao vận hành

### Kết nối và credentials

- [ ] Endpoint, database, schema và environment đúng.
- [ ] Network, DNS, firewall và TLS được kiểm tra từ runtime thực tế.
- [ ] Gateway/Bridge/cloud connection online và mapping đúng.
- [ ] Driver/connector tương thích.
- [ ] Credentials còn hiệu lực, có owner và scope tối thiểu.
- [ ] Query thử thành công bằng đúng identity.

### Quyền truy cập

- [ ] Viewer, Analyst, Author và service account đã được test.
- [ ] Workspace/folder/model/dataset permissions đúng.
- [ ] RLS/CLS được kiểm tra bằng user thực.
- [ ] Group membership và quyền cộng dồn đã được rà soát.
- [ ] Export, download, API, embedded và subscription đúng policy.
- [ ] Không có tài khoản test/Admin thay thế sai persona.

### Lịch cập nhật

- [ ] Upstream dependency hoàn tất trước downstream refresh.
- [ ] Timezone và cutoff nghiệp vụ được xác nhận.
- [ ] Refresh policy/window/watermark đúng.
- [ ] Late-arriving, update và delete được xử lý.
- [ ] Retry, alert và owner được thiết lập.
- [ ] Refresh history và source watermark được theo dõi riêng.

### Dữ liệu và nghiệm thu

- [ ] Row count, date range, khóa và null được kiểm tra.
- [ ] KPI trọng yếu đối soát với nguồn cùng grain/filter/timezone.
- [ ] Tolerance được Metric Owner phê duyệt.
- [ ] Visual, filter, drill-through và total được kiểm tra.
- [ ] Smoke test và regression test PASS.
- [ ] Freshness status phản ánh đúng dữ liệu thực.
- [ ] Release record, open issues và approval được lưu.
- [ ] Rollback plan đã được xác định và có người chịu trách nhiệm.

## Ghi nhớ

**Triển khai thành công không đồng nghĩa báo cáo đã sẵn sàng cho người dùng.** Hãy kiểm tra kết nối bằng đúng runtime và identity, quyền bằng tài khoản đại diện, lịch refresh theo dependency/timezone, rồi đối soát dữ liệu theo cùng định nghĩa nghiệp vụ. Theo dõi freshness riêng với thời điểm refresh, lưu bằng chứng nghiệm thu và chuẩn bị rollback. Chỉ bàn giao khi các gate quan trọng đều PASS hoặc ngoại lệ đã được người có thẩm quyền chấp thuận.

## Tài liệu tham khảo

- [Microsoft Learn — Configure scheduled refresh](https://learn.microsoft.com/power-bi/connect-data/refresh-scheduled-refresh)
- [Microsoft Learn — On-premises data gateway](https://learn.microsoft.com/data-integration/gateway/service-gateway-onprem)
- [Microsoft Learn — Incremental refresh overview](https://learn.microsoft.com/power-bi/connect-data/incremental-refresh-overview)
- [Tableau Help — Keep Data Fresh](https://help.tableau.com/current/pro/desktop/en-us/refreshing_data.htm)
- [Tableau Help — Tableau Bridge](https://help.tableau.com/current/online/en-us/to_bridge.htm)
- [Google Cloud — Looker database connections](https://cloud.google.com/looker/docs/connecting-to-your-db)
- [Google Cloud — Looker content validation](https://cloud.google.com/looker/docs/content-validation)
- [Microsoft Support — Refresh an external data connection in Excel](https://support.microsoft.com/office/refresh-an-external-data-connection-in-excel-1524175f-777a-48fc-8fc7-c8514b984440)
