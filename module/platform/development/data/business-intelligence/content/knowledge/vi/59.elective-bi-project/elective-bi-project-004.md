# Tableau · Bàn giao dashboard điều tra trễ hạn kèm kiểm thử bộ lọc và extract

Nhóm vận hành cần theo dõi các case điều tra giao hàng trễ. Quản lý muốn biết hiện có bao nhiêu case đang mở, bao nhiêu case đã quá hạn xử lý, khu vực hoặc hãng vận chuyển nào có nhiều case trễ và ai đang phụ trách. Khi chọn một case, người xử lý cần xem thời điểm mở, hạn SLA, thời gian quá hạn, lịch sử sự kiện và bằng chứng nguồn. Dashboard chỉ hữu ích khi bộ lọc tác động đúng các worksheet và extract phản ánh đủ cả case mới lẫn các cập nhật trạng thái đã xảy ra.

Trong chương **Dự án BI tự chọn** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn xây dựng và bàn giao một dashboard Tableau theo dõi case điều tra trễ hạn. Người học sẽ xác định SLA và snapshot, chuẩn bị dữ liệu case cùng lịch sử sự kiện, tạo calculated fields, thiết kế dashboard tổng quan và trang chi tiết, cấu hình filter scope và dashboard actions, kiểm thử extract refresh, phân quyền, lập gói bàn giao và xác nhận nghiệm thu.

> **Nguyên tắc:** Một case được xem là quá hạn khi còn hoạt động và thời điểm đến hạn nhỏ hơn thời điểm snapshot. Case đã đóng được đánh giá SLA bằng Closed At so với Due At. Không trộn case đang quá hạn với case đã đóng trễ vào cùng một chỉ số nếu không ghi rõ ý nghĩa.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu vận hành thành KPI theo dõi case điều tra và SLA.
2. Xác định grain của bảng case và bảng sự kiện điều tra.
3. Tạo calculated fields trong Tableau cho case đang mở, case quá hạn và case đóng trễ.
4. Thiết kế dashboard tổng quan theo vùng, hãng vận chuyển, mức ưu tiên và trạng thái.
5. Thiết kế trang chi tiết để bàn giao điều tra một case.
6. Cấu hình filter, filter scope và dashboard filter actions.
7. Kiểm thử tương tác khi áp dụng, xóa hoặc kết hợp nhiều bộ lọc.
8. Phân biệt extract filter, data source filter và quick filter.
9. Kiểm thử full refresh, incremental refresh, cập nhật case cũ và dữ liệu đến trễ.
10. Bàn giao workbook, published data source, lịch refresh, quyền truy cập và bằng chứng kiểm thử.

## 2. Phạm vi dự án và định nghĩa nghiệp vụ

### 2.1. Tình huống

Doanh nghiệp giao hàng có một case điều tra cho mỗi đơn giao hàng trễ cần được vận hành xử lý. Case có người phụ trách, mức ưu tiên và hạn xử lý theo SLA. Dashboard phục vụ ba nhóm:

- Trưởng vận hành: theo dõi backlog, tỷ lệ case quá hạn và điểm nóng theo vùng.
- Điều phối vùng: lọc các case thuộc vùng/hãng vận chuyển mình phụ trách.
- Nhân viên điều tra: mở case cụ thể, xem thông tin và cập nhật tiến độ trong hệ thống nghiệp vụ.

Tableau là lớp phân tích và bàn giao thông tin. Việc cập nhật trạng thái case và ghi chú điều tra được thực hiện trong hệ thống nguồn hoặc ứng dụng quản lý case, không nhập trực tiếp vào extract chỉ đọc.

### 2.2. Định nghĩa SLA

Trong bài thực hành, snapshot được chốt tại **09:00 ngày 03/04/2025 theo giờ Việt Nam (ICT)**.

- Case hoạt động: Status là Open hoặc In Progress.
- Case đang mở: case hoạt động, chưa có Closed At.
- Case quá hạn: case hoạt động và Due At nhỏ hơn Snapshot At.
- Số giờ quá hạn: số giờ từ Due At đến Snapshot At, chỉ tính cho case đang quá hạn.
- Case đóng trễ: Status = Closed, có Closed At và Closed At lớn hơn Due At.
- Case đóng đúng hạn: Status = Closed và Closed At nhỏ hơn hoặc bằng Due At.
- Open Case Overdue Rate: số case quá hạn chia cho tổng case hoạt động.
- Closed SLA Breach Rate: số case đóng trễ chia cho tổng case đã đóng.

Sử dụng phép so sánh nghiêm ngặt Due At < Snapshot At. Case đến đúng thời điểm Due At chưa được đánh dấu quá hạn; chính sách thực tế có thể quy định khác và phải được chủ sở hữu SLA phê duyệt.

### 2.3. Phân biệt hai trạng thái

| Trường hợp | Cách đánh giá |
|---|---|
| Case còn mở, Due At đã qua | Đang quá hạn; cần ưu tiên xử lý |
| Case còn mở, Due At chưa tới | Đang trong SLA |
| Case đã đóng sau Due At | Đã hoàn tất nhưng vi phạm SLA |
| Case đã đóng trước hoặc đúng Due At | Hoàn tất đúng hạn |

Không đưa case đã đóng trễ vào số case đang quá hạn. Có thể hiển thị riêng Closed SLA Breach để theo dõi chất lượng xử lý đã hoàn tất.

## 3. Dữ liệu mẫu và baseline

Bảng Case có một dòng cho mỗi Case ID và phản ánh trạng thái hiện tại tại snapshot.

| Case ID | Created At | Due At | Closed At | Status | Region | Carrier | Priority |
|---|---|---|---|---|---|---|---|
| C001 | 01/04 08:00 | 02/04 08:00 | — | Open | HCM | Carrier A | High |
| C002 | 02/04 09:00 | 04/04 09:00 | — | Open | Hanoi | Carrier B | Medium |
| C003 | 31/03 12:00 | 01/04 12:00 | — | In Progress | Danang | Carrier A | High |
| C004 | 01/04 14:00 | 03/04 14:00 | — | Open | HCM | Carrier C | Low |
| C005 | 30/03 08:00 | 31/03 08:00 | 31/03 16:00 | Closed | Hanoi | Carrier B | High |
| C006 | 02/04 08:00 | 03/04 08:00 | 02/04 20:00 | Closed | HCM | Carrier A | Medium |

Tất cả thời gian trong bảng dùng năm 2025 và múi giờ ICT. Dấu — biểu thị Closed At chưa có giá trị. Snapshot At của cả sáu dòng là 03/04/2025 09:00 ICT.

### 3.1. Tính tuổi case đang mở

| Case ID | Status | Open Age | Due At | Kết quả tại snapshot |
|---|---|---:|---|---|
| C001 | Open | 49 giờ | 02/04 08:00 | Quá hạn 25 giờ |
| C002 | Open | 24 giờ | 04/04 09:00 | Trong SLA |
| C003 | In Progress | 69 giờ | 01/04 12:00 | Quá hạn 45 giờ |
| C004 | Open | 43 giờ | 03/04 14:00 | Trong SLA |

Case C005 đóng lúc 31/03 16:00, trễ 8 giờ so với Due At. Case C006 đóng trước hạn 12 giờ.

### 3.2. Baseline toàn bộ

| Chỉ số | Kết quả |
|---|---:|
| Tổng case | 6 |
| Case hoạt động | 4 |
| Case đang quá hạn | 2 |
| Open Case Overdue Rate | 50% |
| Tuổi trung bình của case đang mở | 46,25 giờ |
| Case đã đóng | 2 |
| Case đóng trễ SLA | 1 |
| Closed SLA Breach Rate | 50% |
| Số giờ quá hạn của các case đang mở | 70 giờ |

Tuổi trung bình case đang mở:

\[
(49 + 24 + 69 + 43) / 4 = 46,25\ \text{giờ}
\]

Tổng giờ quá hạn:

\[
25 + 45 = 70\ \text{giờ}
\]

### 3.3. Baseline theo vùng

| Region | Case hoạt động | Quá hạn | Overdue Rate | Đã đóng trễ |
|---|---:|---:|---:|---:|
| HCM | 2 | 1 | 50% | 0 |
| Hanoi | 1 | 0 | 0% | 1 |
| Danang | 1 | 1 | 100% | 0 |
| **Tổng** | **4** | **2** | **50%** | **1** |

Các kết quả này là baseline để kiểm thử filter và extract sau khi xây dựng workbook.

## 4. Thiết kế mô hình dữ liệu Tableau

### 4.1. Xác định grain

Đề xuất hai bảng chính:

**FactCase — một dòng cho mỗi Case ID**

- Case ID.
- Transaction/Shipment ID.
- Created At, Due At, Closed At.
- Status, Priority, Region, Store, Carrier.
- Assigned Owner.
- Snapshot At.
- Source Reference.

**FactCaseEvent — một dòng cho mỗi sự kiện**

- Event ID.
- Case ID.
- Event At.
- Event Type.
- Actor.
- Note hoặc Reference ID.

FactCase lưu trạng thái hiện tại để tính backlog và SLA. FactCaseEvent lưu lịch sử mở case, phân công, thêm bằng chứng, thay đổi trạng thái và đóng case.

Không join vật lý FactCase với FactCaseEvent rồi đếm case hoặc cộng các chỉ số ở grain case. Một case có nhiều sự kiện sẽ xuất hiện nhiều dòng và làm sai số đếm. Trong Tableau, ưu tiên logical relationship theo Case ID giữa hai logical tables hoặc tổng hợp event về một dòng/case trước khi join.

### 4.2. Dimension dùng chung

Nếu dự án mở rộng, có thể tách:

- DimDate: ngày, tuần, tháng, quý.
- DimRegion: vùng và quản lý vùng.
- DimCarrier: hãng vận chuyển.
- DimPriority: mức ưu tiên.
- DimOwner: người hoặc nhóm phụ trách.

Chọn đúng vai trò ngày. Created At dùng cho số case được mở theo thời gian; Due At dùng cho khối lượng đến hạn; Closed At dùng cho số case hoàn tất. Không thay thế lẫn nhau chỉ vì đều là trường ngày.

### 4.3. Data quality trước khi đưa vào Tableau

- Case ID không NULL và duy nhất trong FactCase.
- Event ID không NULL và duy nhất trong FactCaseEvent.
- Due At không thiếu với các case cần SLA.
- Closed At chỉ có giá trị khi case đã đóng, trừ trường hợp nguồn có quy tắc đặc biệt.
- Status chỉ nhận Open, In Progress hoặc Closed trong ví dụ.
- Snapshot At thống nhất giữa các dòng.
- Timestamp đã chuẩn hóa cùng múi giờ.
- Region, Carrier và Priority thuộc danh mục hợp lệ.

Đưa các dòng không hợp lệ vào bảng kiểm tra chất lượng; không xóa âm thầm để làm số liệu dashboard trông sạch hơn.

### 4.4. Metadata lần refresh

Nên có một bảng metadata nhỏ với một dòng cho mỗi lần nạp, gồm Batch ID, Snapshot At, Extract Refreshed At, Refresh Status và Source Watermark. Kết nối metadata này vào dashboard để hiển thị thời điểm dữ liệu được chốt và lần refresh gần nhất. Không giả định Tableau luôn cung cấp thời điểm refresh như một field dữ liệu sẵn có trong mọi loại kết nối.

## 5. Kết nối dữ liệu và tạo Extract

### 5.1. Chọn Live hay Extract

| Kiểu kết nối | Khi phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Live | Cần dữ liệu gần thời gian thực và nguồn chịu được truy vấn | Hiệu năng phụ thuộc nguồn, gateway và tải truy vấn |
| Extract | Cần hiệu năng ổn định, snapshot theo lịch hoặc nguồn không cần truy vấn trực tiếp liên tục | Dữ liệu chỉ mới tới lần refresh thành công gần nhất |

Bài thực hành dùng Extract để bàn giao một snapshot điều tra theo lịch. Dashboard phải hiển thị thời điểm refresh thành công để người dùng biết dữ liệu mới đến đâu.

### 5.2. Tạo Extract

Trong Tableau Desktop:

1. Kết nối tới nguồn FactCase và FactCaseEvent.
2. Xác nhận kiểu dữ liệu và grain của từng bảng.
3. Tạo logical relationship theo Case ID.
4. Kiểm tra số case và số event trước khi extract.
5. Chọn Extract thay vì Live trong Data Source.
6. Cấu hình extract filters chỉ khi thật sự muốn giới hạn dữ liệu được lưu.
7. Tạo extract và kiểm tra số dòng, số Case ID duy nhất.
8. Lưu workbook và ghi nhận snapshot/watermark.

Nếu extract filter loại bỏ case cũ, trang điều hành có thể mất các case vẫn đang mở từ tháng trước. Phạm vi Created At không nên bị giới hạn chỉ vì người dùng đang muốn xem case mới mở gần đây.

### 5.3. Full refresh và incremental refresh

**Full refresh** đọc lại toàn bộ tập dữ liệu theo truy vấn và bộ lọc đã cấu hình. Phù hợp khi:

- Bảng case có ít hoặc vừa phải dòng.
- Trạng thái, Due At và Closed At của case cũ có thể thay đổi.
- Cần đảm bảo các cập nhật và xóa từ nguồn phản ánh vào extract.

**Incremental refresh** chỉ nạp phần dữ liệu mới theo trường incremental đã chọn và khả năng của connector/nền tảng. Phù hợp khi:

- Có khóa hoặc watermark tăng ổn định.
- Dữ liệu cũ ít khi bị cập nhật.
- Nhóm BI đã kiểm thử cách xử lý bản ghi đến trễ và bản ghi bị sửa.

Với bảng điều tra, Status, Due At và Closed At có thể thay đổi sau ngày tạo case. Nếu incremental refresh chỉ dựa trên Created At, một case cũ vừa được đóng hoặc đổi hạn có thể không được cập nhật. Trong tình huống đó, ưu tiên full refresh hoặc thiết kế cơ chế cập nhật lại các bản ghi đã thay đổi và kiểm chứng rõ ràng theo khả năng của nguồn/connector.

### 5.4. Lịch refresh

Đặt extract refresh sau khi hệ thống case hoàn tất đồng bộ. Ghi rõ:

- Tần suất refresh.
- Múi giờ lịch.
- Owner và credentials.
- Thời gian hoàn tất gần nhất.
- Trạng thái lần refresh cuối.
- Hành động khi refresh thất bại.

Không thông báo dashboard mới nếu extract refresh thất bại và dữ liệu vẫn là snapshot cũ, trừ khi người nhận được thông báo rõ trạng thái stale.

## 6. Tạo calculated fields trong Tableau

Giả sử tên field trong Data Source giống các tên dùng trong ví dụ: Case ID, Status, Created At, Due At, Closed At và Snapshot At.

### 6.1. Case đang hoạt động

~~~tableau
// Open Flag
IIF(
    [Status] = "Open" OR [Status] = "In Progress",
    IIF(ISNULL([Closed At]), 1, 0),
    0
)
~~~

Trong hệ thống thực tế, nên kiểm tra riêng các status không hợp lệ hoặc NULL thay vì mặc định coi tất cả giá trị khác Closed là case đang mở.

### 6.2. Case quá hạn đang mở

~~~tableau
// Overdue Open Flag
IIF(
    ([Status] = "Open" OR [Status] = "In Progress")
    AND ISNULL([Closed At])
    AND [Due At] < [Snapshot At],
    1,
    0
)
~~~

### 6.3. Case đóng trễ

~~~tableau
// Closed SLA Breach Flag
IIF(
    [Status] = "Closed"
    AND NOT ISNULL([Closed At])
    AND [Closed At] > [Due At],
    1,
    0
)
~~~

### 6.4. Tuổi case đang mở

~~~tableau
// Open Age Hours
IF ([Status] = "Open" OR [Status] = "In Progress")
   AND ISNULL([Closed At]) THEN
    DATEDIFF('hour', [Created At], [Snapshot At])
END
~~~

### 6.5. Số giờ quá hạn

~~~tableau
// Overdue Hours
IF ([Status] = "Open" OR [Status] = "In Progress")
   AND ISNULL([Closed At])
   AND [Due At] < [Snapshot At] THEN
    DATEDIFF('hour', [Due At], [Snapshot At])
END
~~~

### 6.6. KPI tổng hợp

Tạo các measure:

~~~tableau
// Open Cases
SUM([Open Flag])
~~~

~~~tableau
// Overdue Open Cases
SUM([Overdue Open Flag])
~~~

~~~tableau
// Open Case Overdue Rate
IF SUM([Open Flag]) = 0 THEN
    NULL
ELSE
    SUM([Overdue Open Flag]) / SUM([Open Flag])
END
~~~

~~~tableau
// Closed SLA Breaches
SUM([Closed SLA Breach Flag])
~~~

~~~tableau
// Closed Flag
IIF([Status] = "Closed", 1, 0)
~~~

~~~tableau
// Closed SLA Breach Rate
IF SUM([Closed Flag]) = 0 THEN
    NULL
ELSE
    SUM([Closed SLA Breach Flag]) / SUM([Closed Flag])
END
~~~

~~~tableau
// Average Open Age Hours
AVG([Open Age Hours])
~~~

Định dạng các rate theo Percentage và các chỉ số giờ theo số thập phân phù hợp. Nếu có dữ liệu NULL hoặc status lạ, cần có KPI Data Quality Issues riêng.

## 7. Thiết kế dashboard tổng quan

Tên dashboard gợi ý: **Investigation SLA Overview**.

### 7.1. Mục tiêu trang

Trang tổng quan giúp trưởng vận hành trả lời:

- Bao nhiêu case đang hoạt động?
- Bao nhiêu case đã quá hạn và tỷ lệ là bao nhiêu?
- Case quá hạn tập trung ở vùng, carrier hay mức ưu tiên nào?
- Case nào quá hạn lâu nhất?
- Dữ liệu được refresh lần cuối khi nào?

### 7.2. Wireframe

~~~text
+-------------------------------------------------------------------+
| INVESTIGATION SLA OVERVIEW       Snapshot | Extract refreshed at  |
+-------------------------------------------------------------------+
| Created Date [range] Region [All] Carrier [All] Priority [All]    |
| Status [All]                                                       |
+--------------+--------------+--------------+---------------------+
| Open Cases   | Overdue      | Overdue Rate | Avg Open Age        |
| 4            | 2            | 50%          | 46.25 hours         |
+--------------+--------------+--------------+---------------------+
| Overdue by Region              | Open Cases by Priority          |
| [Bar chart]                    | [Stacked bar]                   |
+--------------------------------+----------------------------------+
| Oldest overdue cases                                              |
| Case ID | Region | Carrier | Due At | Overdue Hours | Owner       |
+-------------------------------------------------------------------+
| Closed SLA Breaches: 1          | Refresh status: Success         |
+-------------------------------------------------------------------+
~~~

### 7.3. KPI cards

Đặt các KPI ở đầu dashboard:

1. Open Cases.
2. Overdue Open Cases.
3. Open Case Overdue Rate.
4. Average Open Age Hours.
5. Closed SLA Breaches.

Không gộp Closed SLA Breaches vào Overdue Open Cases. Một chỉ số phản ánh backlog hiện tại; chỉ số còn lại phản ánh vi phạm SLA đã hoàn tất.

### 7.4. Biểu đồ theo vùng và mức ưu tiên

- Bar chart: Overdue Open Cases theo Region.
- Stacked bar: Open Cases theo Priority và Status.
- Tooltip: Open Cases, Overdue Cases, Overdue Rate, Average Open Age.
- Sắp xếp giảm dần theo số case quá hạn.

Nếu cần theo Carrier, dùng một biểu đồ riêng hoặc filter. Không đặt quá nhiều chiều trong một visual khiến người xem khó nhận biết điểm nóng.

### 7.5. Danh sách case cần xử lý

Tạo bảng gồm:

- Case ID.
- Region.
- Carrier.
- Priority.
- Created At.
- Due At.
- Overdue Hours.
- Assigned Owner.
- Status.

Lọc danh sách theo Overdue Open Flag = 1 và sắp xếp Overdue Hours giảm dần. Người dùng có thể chọn một case để mở trang chi tiết.

### 7.6. Hiển thị độ mới của dữ liệu

Thêm text hoặc worksheet hiển thị:

- Snapshot At.
- Extract Refreshed At.
- Refresh Status.
- Data Source hoặc batch ID nếu cần truy vết.

Nếu refresh lỗi, hiển thị trạng thái rõ ràng và ngày giờ của lần refresh thành công gần nhất. Không để người dùng tưởng dữ liệu đang cập nhật theo thời gian thực.

## 8. Thiết kế trang chi tiết case

Tên worksheet/dashboard gợi ý: **Investigation Case Detail**.

### 8.1. Nội dung

- Case ID và Transaction/Shipment ID.
- Status, Priority, Region, Carrier và Assigned Owner.
- Created At, Due At, Closed At.
- Open Age Hours hoặc Overdue Hours.
- Lý do giao hàng trễ và mã nguyên nhân điều tra.
- Source Reference và liên kết tới hệ thống nguồn theo quyền.
- Lịch sử sự kiện từ FactCaseEvent.

### 8.2. Bố cục

~~~text
+-------------------------------------------------------------------+
| INVESTIGATION CASE DETAIL                 [Back to Overview]     |
+-------------------------------------------------------------------+
| Case C001 | Open | High | Region HCM | Carrier A                  |
+-------------------------------+-----------------------------------+
| Created At: 01/04 08:00       | Due At: 02/04 08:00               |
| Snapshot: 03/04 09:00         | Overdue: 25 hours                |
+-------------------------------+-----------------------------------+
| Shipment / Source Reference                                       |
| Delay Reason | Assigned Owner | Last Updated                     |
+-------------------------------------------------------------------+
| CASE EVENT TIMELINE                                                |
| Time          | Event             | Actor        | Note            |
+-------------------------------------------------------------------+
~~~

Không đưa ghi chú cá nhân, số điện thoại hoặc dữ liệu khách hàng vào dashboard nếu người nhận không cần và chưa được cấp quyền.

### 8.3. Lịch sử sự kiện

Nếu một case có nhiều event, hiển thị event theo Event At tăng dần hoặc giảm dần và ghi rõ timezone. Không tính Open Cases bằng COUNT(Event ID); KPI backlog phải đếm Case ID ở bảng case hiện tại.

## 9. Thiết lập bộ lọc trong Tableau

### 9.1. Bộ lọc chính

| Filter | Field | Kiểu hiển thị | Mục đích |
|---|---|---|---|
| Created Date | Created At | Range of dates | Lọc case được mở trong kỳ |
| Region | Region | Single/Multiple values | Chọn vùng |
| Carrier | Carrier | Multiple values | Chọn hãng vận chuyển |
| Priority | Priority | Multiple values | Chọn mức ưu tiên |
| Status | Status | Multiple values | Chọn trạng thái |
| Overdue Only | Overdue Only | Single value (Yes/No) | Chỉ xem case đang quá hạn |

Tên filter phải nói rõ trường ngày. Created Date không có nghĩa là Due Date. Nếu người dùng cần xem case đến hạn trong một kỳ, tạo filter Due At riêng hoặc một worksheet riêng.

### 9.2. Áp dụng filter cho worksheet

Trong Tableau Desktop:

1. Mở worksheet cần lọc.
2. Kéo field tương ứng vào Filters.
3. Chọn giá trị mặc định hoặc phạm vi cho phép.
4. Hiển thị filter card nếu người dùng cần tương tác.
5. Chọn menu filter và dùng Apply to Worksheets.
6. Chọn All Using This Data Source khi các worksheet cùng dùng một data source và cùng ý nghĩa field.
7. Nếu chỉ một số worksheet cần filter, chọn Selected Worksheets và đánh dấu rõ từng worksheet.
8. Kiểm tra lại tất cả worksheet sau khi thay đổi phạm vi.

Không áp dụng một filter cho tất cả worksheet chỉ vì chúng có field trùng tên. Xác minh chúng cùng ngữ nghĩa và cùng data source hoặc quan hệ dữ liệu tương ứng.

### 9.3. Filter scope trên dashboard

Ví dụ:

- Created Date, Region, Carrier và Priority tác động đến KPI cards, biểu đồ và danh sách case.
- Status tác động đến backlog và bảng case.
- Overdue Only chỉ lọc các worksheet cần hiển thị case quá hạn; không nhất thiết phải ẩn KPI Closed SLA Breaches. Tạo calculated field để đổi cờ 1/0 thành nhãn dễ hiểu:

~~~tableau
// Overdue Only
IF [Overdue Open Flag] = 1 THEN
    "Yes"
ELSE
    "No"
END
~~~
- Event Timeline trên trang chi tiết chỉ lọc theo Case ID đã chọn.

Ghi rõ filter nào ảnh hưởng worksheet nào trong tài liệu bàn giao.

### 9.4. Dashboard filter action

Có thể cấu hình click vào bar Region để lọc các worksheet còn lại:

1. Mở Dashboard → Actions.
2. Add Action → Filter.
3. Chọn worksheet nguồn, ví dụ Overdue by Region.
4. Chọn worksheet đích, ví dụ Oldest Overdue Cases và KPI breakdown cần lọc.
5. Chọn Run action on: Select.
6. Khi bỏ chọn, chọn Clear selection để hiển thị All Values hoặc giữ trạng thái phù hợp yêu cầu.
7. Thử click từng vùng và xóa lựa chọn.

Nếu dùng Use as Filter trên sheet, vẫn cần kiểm tra sheet nào nhận filter và hành vi khi bỏ chọn. Đừng giả định tất cả dashboard sheets đều tự động được lọc theo cùng cách.

### 9.5. Thứ tự và tương tác filter

Phân biệt:

- Extract Filter: giới hạn dữ liệu được đưa vào extract.
- Data Source Filter: giới hạn dữ liệu ở cấp nguồn dữ liệu.
- Context Filter: tạo tập dữ liệu ngữ cảnh cho các filter phụ thuộc.
- Dimension/Measure Filter: lọc giá trị hiển thị trong worksheet.
- Dashboard Action Filter: truyền lựa chọn từ một worksheet sang worksheet khác.

Context filter có thể thay đổi cách các filter khác được tính toán và ảnh hưởng hiệu năng. Chỉ dùng khi có mục đích cụ thể; không thêm context filter để sửa số liệu sai do model.

## 10. Kiểm thử bộ lọc

Kiểm thử phải xác nhận cả giá trị hiển thị và phạm vi worksheet bị tác động.

### 10.1. Ma trận test

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| F01 | Không chọn filter | Open 4, Overdue 2, Overdue Rate 50% |
| F02 | Region = HCM | Open 2, Overdue 1, Rate 50% |
| F03 | Region = Hanoi | Open 1, Overdue 0, Closed Breach 1 |
| F04 | Region = Danang | Open 1, Overdue 1, Rate 100% |
| F05 | Carrier = Carrier B | Open 1, Overdue 0, Closed Breach 1 |
| F06 | Priority = High | Open 2, Overdue 2, Closed Breach 1 |
| F07 | Created Date 01/04–03/04 | Có C001, C002, C004, C006; Open 3, Overdue 1 |
| F08 | Status = Closed | Open 0; Closed Breach 1 trong hai case đã đóng |
| F09 | Overdue Only = Yes | Chỉ còn C001 và C003 trong danh sách case |
| F10 | Click Region HCM trên bar chart | Các worksheet đích chỉ còn dữ liệu HCM |
| F11 | Clear selection | Dashboard trở về phạm vi filter card hiện tại |
| F12 | Chọn HCM và Carrier A | Chỉ C001 trong danh sách case quá hạn |
| F13 | Chọn filter không có kết quả | Hiển thị trạng thái No data rõ ràng, không báo KPI sai |
| F14 | Mở Case C003 | Trang chi tiết hiển thị overdue 45 giờ |

### 10.2. Kiểm tra filter scope

Với mỗi filter:

1. Ghi worksheet nguồn và worksheet đích.
2. Chọn một giá trị duy nhất.
3. Xác nhận KPI card có được lọc hay không theo thiết kế.
4. Xác nhận bảng case và chart cùng phản ánh lựa chọn.
5. Xác nhận worksheet không thuộc phạm vi vẫn giữ giá trị.
6. Clear filter và kiểm tra giá trị trở lại baseline.
7. Kết hợp hai hoặc nhiều filter để phát hiện tương tác ngoài ý muốn.

### 10.3. Các lỗi filter thường gặp

| Lỗi | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Filter chỉ tác động một worksheet | KPI và bảng chi tiết khác nhau | Kiểm tra Apply to Worksheets |
| Chọn sai trường ngày | Case đến hạn không xuất hiện trong kỳ mong đợi | Kiểm tra Created At hay Due At |
| Action filter không clear | Dashboard giữ một vùng sau khi bỏ chọn | Kiểm tra Clearing the selection |
| Filter từ data source loại case cũ | Case đang mở biến mất | Kiểm tra Extract/Data Source Filter |
| Filter qua relationship sai | Số case tăng hoặc giảm bất thường | Kiểm tra grain và relationship |
| Context filter không đúng | Kết quả thay đổi khi thêm filter khác | Kiểm tra thứ tự filter và context |
| Parameter không lọc dữ liệu | Thay tham số nhưng bảng không đổi | Dùng parameter trong calculated field/filter |

## 11. Kiểm thử Extract và refresh

### 11.1. Kiểm tra lần extract đầu tiên

Với dữ liệu mẫu, extract ban đầu phải có:

- 6 dòng FactCase.
- 6 Case ID duy nhất.
- 4 case hoạt động.
- 2 case đang quá hạn.
- 2 case đã đóng.
- 1 case đóng trễ SLA.

Đối chiếu số dòng nguồn với số dòng extract sau khi áp dụng đúng filter. Nếu có extract filter, ghi lại số dòng trước và sau filter để người nhận hiểu phạm vi.

### 11.2. Kiểm tra cập nhật case hiện có

Tạo tình huống thử trong môi trường Test:

- Ban đầu C002 là Open, Due At = 04/04 09:00.
- Sau đó nguồn đổi C002 thành Closed, Closed At = 03/04 08:00.
- Lần refresh tiếp theo phải phản ánh C002 đã đóng và không còn nằm trong Open Cases.
- C007 có Created At = 01/04/2025 10:00, Due At = 02/04/2025 10:00, Status = In Progress, Region = HCM, Carrier = Carrier B, Priority = High và Closed At rỗng; nguồn chỉ đồng bộ C007 sau lần extract trước.

Nếu incremental refresh chỉ nạp dòng mới dựa trên Created At, bản ghi C002 được tạo ngày 02/04 có thể không được đọc lại. Test này giúp xác nhận chiến lược extract có xử lý update của bản ghi cũ hay không.

### 11.3. Kiểm tra dữ liệu đến trễ

Thêm một case C007 có Created At cũ hơn watermark nhưng chỉ được đồng bộ vào nguồn sau lần extract trước. Xác nhận case có xuất hiện sau refresh theo chiến lược đã chọn. Nếu không, phải điều chỉnh watermark, cửa sổ nạp lại hoặc dùng full refresh.

### 11.4. Kiểm tra xóa và sửa bản ghi

Nếu nguồn cho phép xóa, hủy hoặc hợp nhất case:

- Tạo một bản ghi thử và xóa/đánh dấu hủy theo quy trình test.
- Xác nhận extract phản ánh trạng thái mới hoặc chính sách giữ lịch sử.
- Kiểm tra không giữ bản ghi cũ như một case đang mở.

Không giả định incremental refresh tự xử lý mọi update/delete. Khả năng phụ thuộc connector, trường incremental, cấu hình và cách nguồn ghi nhận thay đổi.

### 11.5. Đối chiếu sau refresh

Sau mỗi lần refresh kiểm thử:

- Row count nguồn và extract.
- COUNTD(Case ID).
- Số case Open/In Progress/Closed.
- Số case quá hạn và đóng trễ.
- Min/Max Created At, Due At, Closed At.
- Snapshot At và Extract Refreshed At.
- Số dòng lỗi, NULL hoặc unmatched.
- Refresh status, thời lượng và lỗi credentials/gateway.

### 11.6. Chọn full hay incremental cho dự án

Vì bảng case có cập nhật trạng thái, hạn SLA và thời điểm đóng trên các dòng đã tồn tại, full refresh thường là lựa chọn đơn giản và an toàn cho quy mô nhỏ/vừa. Nếu dữ liệu lớn, có thể thiết kế pipeline change capture hoặc cửa sổ cập nhật lại bản ghi thay đổi; phải kiểm thử update, delete và late-arriving rows trước khi dùng trong Production.

## 12. Phân quyền và bảo vệ dữ liệu

### 12.1. Phân phối qua Tableau Server/Cloud

- Publish workbook và published data source vào project được quản lý.
- Tạo group theo vai trò: Operations Leadership, Regional Coordinator, Investigator.
- Cấp quyền View cho người xem dashboard.
- Chỉ cấp Web Edit/Save hoặc Download Workbook cho tác giả được ủy quyền.
- Kiểm soát quyền Download Summary Data và Full Data theo chính sách.
- Chọn owner ổn định cho workbook và extract refresh.

### 12.2. Giới hạn theo vùng

Nếu quản lý vùng chỉ được xem dữ liệu vùng mình:

- Dùng entitlement table hoặc user filter/row-level security theo thiết kế của tổ chức.
- Ánh xạ user/group tới Region.
- Kiểm thử bằng tài khoản vùng thật hoặc tài khoản test có cùng quyền.
- Thử filter, dashboard action, URL trực tiếp và export.

Filter card chỉ là tương tác giao diện, không phải biện pháp bảo mật. Không cấp quyền rộng rồi trông chờ người dùng không chọn vùng khác.

### 12.3. Dữ liệu nhạy cảm

Chỉ hiển thị Source Reference hoặc thông tin khách hàng khi người nhận có nhu cầu và quyền. Nếu ghi chú điều tra chứa dữ liệu cá nhân hoặc nội dung nội bộ, tạo quyền riêng hoặc chỉ hiển thị trạng thái/metadata cần thiết.

## 13. Gói bàn giao Tableau

### 13.1. Thành phần bàn giao

| Thành phần | Nội dung |
|---|---|
| Workbook | File .twb hoặc .twbx theo cách đóng gói đã chọn |
| Published Data Source | Tên project, connection và owner |
| Extract | Kiểu refresh, thời điểm snapshot và lịch refresh |
| Dashboard guide | Ý nghĩa KPI, filter, action và cách mở chi tiết |
| Data dictionary | Field, kiểu dữ liệu, grain và nguồn |
| SLA definition | Due rule, snapshot, timezone và ngưỡng |
| Permission matrix | Group, quyền nội dung và phạm vi dữ liệu |
| Test evidence | Kết quả filter, extract, KPI và quyền |
| Release notes | Version, ngày phát hành và thay đổi |
| Support | Owner, người xử lý lỗi và kênh yêu cầu |

TWBX có thể đóng gói workbook cùng các file dữ liệu cục bộ được tham chiếu; TWB thường lưu định nghĩa workbook và tham chiếu kết nối. Chọn định dạng theo cách triển khai. Không nhúng hoặc gửi mật khẩu, token hay secret trong gói bàn giao.

### 13.2. Hướng dẫn sử dụng

Người nhận cần biết:

1. Dashboard đo case và SLA theo định nghĩa nào.
2. Snapshot và extract refresh gần nhất.
3. Cách lọc Created Date, Region, Carrier, Priority và Status.
4. Cách chọn một vùng trên chart để lọc bảng case.
5. Cách clear selection và reset filter.
6. Cách mở trang chi tiết case.
7. Cách phân biệt Overdue Open với Closed SLA Breach.
8. Liên hệ ai khi số liệu hoặc refresh bất thường.

### 13.3. Bàn giao vận hành

- Chuyển ownership theo nhóm hoặc tài khoản dịch vụ được quản trị.
- Xác nhận credentials/gateway hoạt động sau khi chuyển owner.
- Xác nhận extract schedule và thông báo lỗi.
- Kiểm tra group membership và permissions.
- Lưu workbook/source trong project đúng môi trường.
- Chốt ngày rà soát quyền và lịch refresh tiếp theo.

## 14. Quy trình triển khai và nghiệm thu

1. Chốt người dùng, câu hỏi nghiệp vụ và định nghĩa SLA.
2. Chốt snapshot, timezone và trường ngày.
3. Xác định grain FactCase và FactCaseEvent.
4. Kiểm tra khóa, status, timestamp và dữ liệu thiếu.
5. Tạo data source và relationship trong Tableau.
6. Chọn Live/Extract và lập chiến lược refresh.
7. Tạo calculated fields và KPI.
8. Thiết kế dashboard tổng quan và trang chi tiết.
9. Cấu hình filter scope, dashboard actions và clear behavior.
10. Chạy filter tests và extract tests trong Test.
11. Kiểm thử quyền bằng tài khoản đại diện.
12. Publish vào Tableau project được quản lý.
13. Xác nhận extract refresh, permissions, subscriptions và URL.
14. Bàn giao workbook, tài liệu, test evidence và owner.
15. Người nhận xác nhận nghiệm thu và lịch hỗ trợ.

### 14.1. Tiêu chí nghiệm thu

- KPI khớp baseline ở snapshot đã chốt.
- Filter đơn và filter kết hợp cho kết quả đúng.
- Filter scope đúng worksheet theo thiết kế.
- Dashboard action hoạt động và clear đúng.
- Case cũ được cập nhật sau refresh.
- Case đến trễ không bị bỏ sót theo chính sách.
- Extract không có duplicate Case ID ngoài dự kiến.
- Người dùng chỉ xem được dữ liệu trong phạm vi quyền.
- Owner và lịch refresh đã xác nhận.
- Tài liệu bàn giao đầy đủ và người nhận biết cách sử dụng.

## 15. Bài thực hành có đáp án

Bạn được giao bàn giao dashboard điều tra trễ hạn cho nhóm vận hành. Snapshot là 03/04/2025 09:00 ICT. Dữ liệu ban đầu gồm sáu case C001–C006 ở phần 3. Extract được tạo vào ngày 03/04. Người dùng yêu cầu lọc theo Created Date, Region, Carrier, Priority và Status; nhấp vào Region phải lọc bảng case; nhấp Case ID phải mở trang chi tiết.

Sau lần extract đầu:

- C002 được đổi từ Open sang Closed, Closed At = 03/04/2025 08:00.
- Một case C007 có Created At = 01/04/2025 10:00 chỉ được đồng bộ vào nguồn sau lần refresh trước.

### Yêu cầu

1. Tính Open Cases, Overdue Open Cases và Overdue Rate ở snapshot ban đầu.
2. Tính số case đóng trễ SLA và Closed SLA Breach Rate.
3. Xác định case quá hạn lâu nhất và số giờ quá hạn.
4. Khi lọc Region = HCM, dashboard phải trả về KPI nào?
5. Vì sao filter Created Date không thay thế được filter Due At?
6. Sau refresh, C002 phải thay đổi như thế nào?
7. Vì sao incremental refresh dựa trên Created At có thể bỏ sót C002 và C007?
8. Sau khi refresh có cả hai thay đổi trên, Open Cases, Overdue Open Cases và Overdue Rate là bao nhiêu?
9. Nêu các bằng chứng cần có trước khi bàn giao.

### Đáp án tự đối chiếu

**1. Backlog ban đầu:** Open Cases = 4; Overdue Open Cases = 2 (C001, C003); Overdue Rate = 2/4 = **50%**.

**2. Case đóng:** Có 2 case đã đóng; C005 đóng trễ 8 giờ, C006 đóng trước hạn 12 giờ. Closed SLA Breach Rate = 1/2 = **50%**.

**3. Quá hạn lâu nhất:** C003 có Due At 01/04 12:00 và Snapshot At 03/04 09:00, quá hạn **45 giờ**. C001 quá hạn 25 giờ.

**4. Region HCM:** C001, C004, C006 thuộc HCM. Có 2 case hoạt động, 1 quá hạn, Overdue Rate = **50%**, không có case đóng trễ.

**5. Ngày tạo và ngày đến hạn:** Created Date lọc thời điểm case được mở; Due At lọc thời điểm case phải hoàn tất. Case có thể được mở từ tháng trước nhưng đến hạn trong kỳ hiện tại.

**6. C002 sau refresh:** C002 chuyển sang Closed, Closed At = 03/04 08:00. Open Cases giảm từ 4 xuống 3; C002 không còn nằm trong backlog. Vì đóng trước Due At 04/04 09:00, đây là case đóng đúng hạn.

**7. Incremental theo Created At:** C002 là bản ghi cũ được cập nhật trạng thái, còn C007 có Created At cũ hơn watermark nhưng đến nguồn muộn. Cả hai có thể không được nạp lại nếu chỉ lấy Created At lớn hơn watermark. Cần full refresh hoặc chiến lược change capture/cửa sổ nạp lại đã kiểm thử.

**8. Kết quả sau refresh:** C002 đã đóng nên không còn thuộc backlog. C007 là case hoạt động và quá hạn 23 giờ. Backlog gồm C001, C003, C004 và C007: Open Cases = 4; Overdue Open Cases = 3 (C001, C003, C007); Overdue Rate = 3/4 = **75%**. Tổng case là 7 và có 3 case đã đóng.

**9. Bằng chứng bàn giao:** Baseline KPI; ma trận filter scope; kết quả filter/action tests; row count và distinct Case ID; kiểm thử update/late-arriving extract; refresh status và timestamp; quyền theo group; workbook/source; release notes; hướng dẫn và owner.

## 16. Checklist bàn giao

- [ ] Định nghĩa SLA, snapshot và timezone được phê duyệt.
- [ ] FactCase có một dòng cho mỗi Case ID.
- [ ] FactCaseEvent giữ grain một dòng/sự kiện.
- [ ] Relationship không làm nhân số case.
- [ ] Calculated fields đã được kiểm tra với baseline.
- [ ] KPI backlog và SLA breach được tách riêng.
- [ ] Dashboard tổng quan có filter và KPI rõ ràng.
- [ ] Trang chi tiết hiển thị thông tin case và timeline.
- [ ] Filter scope được ghi rõ cho từng worksheet.
- [ ] Dashboard action và clear behavior đã kiểm thử.
- [ ] Test filter đơn và filter kết hợp đã pass.
- [ ] Extract refresh phản ánh update case cũ.
- [ ] Late-arriving rows và delete/update đã được thử.
- [ ] Row count, distinct Case ID và trạng thái refresh được đối chiếu.
- [ ] Người dùng chỉ xem được dữ liệu theo quyền.
- [ ] Owner, credentials và schedule không phụ thuộc tài khoản cá nhân.
- [ ] Workbook, data source, tài liệu và test evidence đã bàn giao.
- [ ] Người nhận xác nhận nghiệm thu.

**Kết luận:** Bàn giao dashboard Tableau điều tra trễ hạn cần chứng minh ba điều: KPI SLA được tính đúng tại snapshot đã chốt; bộ lọc và dashboard actions tác động đúng các worksheet; extract phản ánh cả case mới lẫn cập nhật của case cũ. Gói bàn giao phải có workbook, published data source, lịch refresh, quyền truy cập, hướng dẫn và bằng chứng kiểm thử để nhóm vận hành có thể sử dụng và duy trì báo cáo sau khi nhóm BI chuyển giao.
