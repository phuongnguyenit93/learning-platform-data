# Kiểm tra bước nào còn được thực thi tại nguồn bằng query folding

## 1. Vì sao cần biết bước nào được thực thi tại nguồn?

Một báo cáo doanh thu lấy dữ liệu từ bảng SQL Server có vài triệu dòng. Truy vấn chỉ cần dữ liệu tháng 11 và năm cột phục vụ KPI, nhưng nếu Power Query phải đọc toàn bộ bảng về máy rồi mới lọc, thời gian refresh và lượng dữ liệu truyền qua mạng có thể tăng mạnh. Nếu bộ lọc và chọn cột được chuyển thành câu lệnh SQL để database thực hiện, nguồn chỉ cần trả phần dữ liệu cần thiết.

Khả năng chuyển các phép biến đổi của Power Query về hệ thống nguồn được gọi là **query folding**. Biết bước nào còn fold giúp người làm BI phát hiện truy vấn đang xử lý ở đâu, giảm dữ liệu truyền về, cải thiện refresh và kiểm tra điều kiện cho incremental refresh.

Trong **BUSINESS_INTELLIGENCE**, Power Query được dùng để kết nối, chuẩn hóa, lập mô hình dữ liệu và tổ chức cập nhật báo cáo. Một truy vấn chạy đúng chưa chắc chạy hiệu quả. Người làm báo cáo cần biết bộ lọc, chọn cột, ghép bảng hoặc chuyển kiểu nào được nguồn thực thi và bước nào được Power Query xử lý ở máy khách.

Sau bài học, người học có thể:

1. Giải thích query folding và phân biệt full, partial, no folding.
2. Nhận biết query folding phụ thuộc connector, nguồn, phép biến đổi và thứ tự truy vấn.
3. Kiểm tra trạng thái folding bằng folding indicators, View Native Query và query plan khi được hỗ trợ.
4. Dùng Query Diagnostics và bằng chứng ở hệ thống nguồn để điều tra hiệu năng.
5. Viết truy vấn M có bộ lọc và chọn cột phù hợp để tăng khả năng fold.
6. Nhận biết các bước có thể làm dừng folding, như Table.Buffer hoặc thao tác không được connector hỗ trợ.
7. Kiểm tra bộ lọc ngày cho incremental refresh và xác nhận dữ liệu vẫn đúng sau tối ưu.

## 2. Query folding là gì?

Query folding là quá trình Power Query phân tích các bước trong truy vấn rồi chuyển những phép biến đổi có thể hỗ trợ thành ngôn ngữ hoặc yêu cầu tương ứng của nguồn dữ liệu. Với SQL Server, các thao tác như lọc dòng, chọn cột, một số phép đổi kiểu, sắp xếp và ghép bảng có thể được chuyển thành SQL.

Thay vì tải toàn bộ bảng rồi mới lọc, Power Query có thể yêu cầu database thực hiện bộ lọc và chỉ trả về các dòng phù hợp. Phần xử lý được đẩy xuống nguồn có thể giảm:

- Số dòng và số cột phải truyền qua mạng.
- Bộ nhớ và CPU cần dùng ở máy chạy refresh.
- Thời gian xử lý tại Power Query.
- Tải phát sinh do truy vấn lấy quá nhiều dữ liệu từ hệ thống nguồn.

### 2.1. Ba trạng thái thường gặp

| Trạng thái | Ý nghĩa | Hình dung |
| --- | --- | --- |
| **Full folding** | Các phép biến đổi có thể được thực thi tại nguồn; nguồn trả kết quả đã qua các phép đó | Database lọc, chọn cột và ghép dữ liệu trước khi trả về |
| **Partial folding** | Một phần phép biến đổi được chuyển về nguồn; các bước còn lại chạy trong Power Query | Database lọc tháng, Power Query xử lý một phép biến đổi chưa hỗ trợ |
| **No folding** | Không có phép biến đổi liên quan nào được chuyển về nguồn; Power Query xử lý sau khi đọc dữ liệu | Nguồn file được đọc, sau đó các bước chạy trong Power Query |

Đây là cách mô tả khái quát. Một connector có thể thực hiện một số tối ưu riêng ngay cả khi không hiển thị native query. Với nguồn file như CSV, thường không có database engine để thực hiện truy vấn quan hệ; Power Query đọc file rồi xử lý các bước. Một số connector dịch vụ/API có thể hỗ trợ đẩy bộ lọc hoặc tham số xuống endpoint, nên cần đánh giá theo connector thực tế.

### 2.2. Luồng xử lý khi folding hoạt động

```mermaid
flowchart TD
    A["Nguồn dữ liệu"] --> B["Connector và Navigation"]
    B --> C["Các bước Applied Steps"]
    C --> D{"Bước có được connector hỗ trợ fold?"}
    D -->|Có| E["Chuyển phép biến đổi về nguồn"]
    E --> F["Nguồn thực thi và trả dữ liệu đã xử lý"]
    D -->|Không| G["Power Query xử lý tại máy khách"]
    F --> H["Các bước còn lại nếu có"]
    G --> H
    H --> I["Load vào Excel / Power BI"]
```

Power Query có thể tối ưu và sắp xếp lại các phép biến đổi. Vì vậy, Applied Steps là lịch sử thao tác logic, không phải lúc nào cũng là danh sách một-một các lệnh được thực thi tuần tự tại database.

## 3. Folding phụ thuộc vào connector và từng phép biến đổi

Không có danh sách cố định rằng một hàm M luôn fold hoặc luôn không fold trong mọi nguồn. Khả năng folding phụ thuộc:

- Connector và phiên bản connector.
- Hệ quản trị nguồn, kiểu cột và schema.
- Cách viết biểu thức M và kiểu dữ liệu.
- Các bước trước đó trong truy vấn.
- Cách kết hợp nhiều nguồn và privacy levels.
- Chế độ kết nối và giới hạn của sản phẩm đang dùng.

### 3.1. Các thao tác thường có cơ hội folding với database

| Thao tác Power Query | Ví dụ | Nhận xét |
| --- | --- | --- |
| Lọc dòng | Table.SelectRows với điều kiện đơn giản | Thường có thể chuyển thành WHERE nếu connector hỗ trợ biểu thức |
| Chọn cột | Table.SelectColumns | Thường có thể chuyển thành danh sách cột trong SELECT |
| Đổi kiểu dữ liệu | Table.TransformColumnTypes | Có thể fold khi kiểu đích và phép chuyển đổi được nguồn hỗ trợ |
| Sắp xếp | Table.Sort | Có thể chuyển thành ORDER BY |
| Lấy một phần dữ liệu | Table.FirstN | Khả năng fold phụ thuộc nguồn và thứ tự bước |
| Nhóm/tổng hợp | Table.Group | Có thể chuyển thành GROUP BY nếu phép tổng hợp được hỗ trợ |
| Ghép bảng | Table.NestedJoin | Có thể fold khi hai phía và phép join phù hợp cùng nguồn/connector |

Các nhận xét trên là khả năng phổ biến, không phải bảo đảm. Ví dụ, Table.Group có thể fold với phép tổng hợp đơn giản trên SQL Server nhưng không fold với hàm tùy chỉnh phức tạp.

### 3.2. Các thao tác thường cần kiểm tra kỹ

| Thao tác | Vì sao cần kiểm tra |
| --- | --- |
| Cột tùy chỉnh dùng hàm M phức tạp | Không phải mọi hàm M đều có phép tương đương ở nguồn |
| Hàm tùy chỉnh gọi nhiều bước | Connector có thể không chuyển được logic của function |
| Chuyển dữ liệu thành list/record rồi xử lý | Có thể rời khỏi mô hình bảng mà connector hỗ trợ |
| Thêm index | Thường hạn chế khả năng folding, tùy connector |
| Đọc file rồi ghép với database | Kết hợp nguồn có thể khiến một phần xử lý chạy tại máy khách |
| Table.Buffer | Vật chất hóa bảng trong bộ nhớ và ngăn folding qua bước đó |
| Table.StopFolding | Chủ động ngăn các thao tác sau được fold về nguồn |

Đừng kết luận một bước chắc chắn không fold chỉ dựa vào tên hàm. Hãy kiểm tra truy vấn thực tế bằng công cụ phù hợp.

## 4. Kiểm tra folding trong Power Query Editor

Power Query cung cấp một số cách kiểm tra. Tên menu và khả năng hiển thị có thể khác giữa Excel, Power BI Desktop, Power Query Online và phiên bản connector.

### 4.1. Folding indicators

Trong các phiên bản Power Query Editor hỗ trợ folding indicators:

1. Mở query trong Power Query Editor.
2. Bật chỉ báo folding trong menu **View** nếu chưa hiển thị.
3. Quan sát chỉ báo bên cạnh từng Applied Step.
4. Chọn một bước để xem trạng thái mà editor nhận diện.

Chỉ báo có thể cho biết bước được fold, không được fold hoặc trạng thái chưa xác định/không có đủ thông tin. Nếu connector không cung cấp metadata folding, trạng thái có thể không xuất hiện hoặc không xác định; điều đó không tự động chứng minh mọi thao tác đều chạy cục bộ.

### 4.2. View Native Query

Với connector hỗ trợ hiển thị truy vấn nguồn:

1. Chọn một bước trong **Applied Steps**.
2. Nhấp chuột phải vào bước đó.
3. Chọn **View Native Query** nếu tùy chọn khả dụng.
4. Đọc câu lệnh mà Power Query dự kiến gửi tới nguồn.
5. Chọn các bước trước và sau để xem bộ lọc, cột hoặc phép ghép có được đưa vào truy vấn hay không.

Ví dụ, nếu native query có điều kiện ngày và chỉ liệt kê các cột cần dùng, bộ lọc và chọn cột đó đã được chuyển về SQL Server.

**View Native Query bị mờ không đủ để kết luận ngay rằng toàn truy vấn không folding.** Có thể connector không hỗ trợ hiển thị native query, nguồn không có dạng truy vấn SQL, bước đang chọn không có native representation, hoặc một bước trước đó đã làm mất khả năng folding. Hãy kiểm tra folding indicator, query plan hoặc bằng chứng ở nguồn nếu có.

### 4.3. Kiểm tra từng bước thay vì chỉ nhìn bước cuối

Khi cần tìm bước làm gián đoạn folding:

1. Bắt đầu ở bước Source/Navigation.
2. Chọn lần lượt từng Applied Step từ trên xuống.
3. Ghi lại bước cuối cùng còn có native query hoặc trạng thái fold.
4. Chọn bước ngay sau đó để xác định nơi trạng thái thay đổi.
5. Thử tạm thời bỏ hoặc viết lại bước nghi vấn trong bản sao query.
6. Kiểm tra lại native query/indicator sau khi thay đổi.

Không xóa bước trong truy vấn sản xuất chỉ để thử nghiệm. Có thể duplicate query hoặc tạo query thử nghiệm để so sánh.

## 5. Kiểm tra query plan và Query Diagnostics

### 5.1. View Query Plan

Với các phiên bản Power Query/Power BI Desktop hỗ trợ query plan:

1. Chọn query trong Power Query Editor.
2. Mở menu ngữ cảnh của query hoặc khu vực xem trước.
3. Chọn **View Query Plan** nếu có.
4. Xem các node của kế hoạch và xác định phần nào được gửi tới nguồn, phần nào xử lý trong Power Query.
5. Mở chi tiết node để đọc biểu thức hoặc thông tin nguồn khi công cụ cung cấp.

Query plan giúp hiểu kế hoạch thực thi của truy vấn và vị trí các phép biến đổi. Cách hiển thị và mức chi tiết phụ thuộc phiên bản và connector; không phải mọi nguồn đều có cùng khả năng hiển thị.

### 5.2. Query Diagnostics

Query Diagnostics giúp thu thập hoạt động và thời gian trong quá trình đánh giá truy vấn. Có thể dùng khi:

- Refresh chậm nhưng chưa rõ bước nào tốn thời gian.
- Cần phân biệt thời gian chờ nguồn với thời gian xử lý ở Power Query.
- Cần quan sát số lần truy cập nguồn hoặc các hoạt động phát sinh.

Quy trình tổng quát:

1. Mở Power Query Editor.
2. Chọn **Tools → Start Diagnostics** nếu phiên bản hỗ trợ.
3. Chạy preview hoặc refresh query cần điều tra.
4. Chọn **Stop Diagnostics**.
5. Đọc các bảng diagnostics được tạo và lọc hoạt động liên quan đến query.
6. So sánh trước/sau khi thay đổi truy vấn trong cùng điều kiện thử nghiệm.

Diagnostics có thể tạo thêm truy vấn và dữ liệu phụ trợ. Chỉ giữ chúng khi cần phân tích; xóa các truy vấn thử nghiệm sau khi hoàn tất theo quy trình quản lý workbook/model.

### 5.3. Đối chiếu với log của hệ thống nguồn

Khi có quyền và cần bằng chứng sâu hơn, đối chiếu với công cụ giám sát của database:

- SQL Server Query Store hoặc Extended Events.
- Nhật ký truy vấn/monitoring của hệ quản trị dữ liệu khác.
- Lịch sử truy vấn và audit log của nền tảng dữ liệu.

Kiểm tra câu lệnh thực tế, thời điểm chạy, tham số lọc và lượng dòng trả về. Đây là bằng chứng hữu ích để xác nhận database nhận được truy vấn đã lọc, thay vì chỉ suy luận từ thời gian refresh.

## 6. Ví dụ thực tế: lọc bảng FactSales từ SQL Server

### 6.1. Nguồn và yêu cầu

Giả sử SQL Server có bảng dbo.FactSales với các cột:

| Cột | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| OrderID | varchar | Mã đơn |
| OrderDateTime | datetime2 | Thời điểm đơn hàng |
| RegionCode | varchar | Mã vùng |
| ChannelCode | varchar | Mã kênh |
| NetRevenueVND | bigint | Doanh thu thuần VND |
| InternalNote | nvarchar(max) | Ghi chú nội bộ |
| PayloadJson | nvarchar(max) | Nội dung JSON nguồn |

Báo cáo tháng 11 chỉ cần OrderID, OrderDateTime, RegionCode, ChannelCode và NetRevenueVND. Không cần tải hai cột ghi chú lớn.

Tạo hai Power Query parameters:

- RangeStart: kiểu Date/Time, giá trị 2026-11-01 00:00:00.
- RangeEnd: kiểu Date/Time, giá trị 2026-12-01 00:00:00.

Khoảng ngày sử dụng quy tắc nửa mở: **lớn hơn hoặc bằng RangeStart và nhỏ hơn RangeEnd**. Cách này tránh lấy trùng bản ghi đúng tại ranh giới giữa hai kỳ liên tiếp.

### 6.2. Truy vấn M

```powerquery
let
    Source = Sql.Database(ServerName, DatabaseName),
    FactSales = Source{
        [Schema = "dbo", Item = "FactSales"]
    }[Data],
    FilterPeriod = Table.SelectRows(
        FactSales,
        each [OrderDateTime] >= RangeStart
            and [OrderDateTime] < RangeEnd
    ),
    SelectNeededColumns = Table.SelectColumns(
        FilterPeriod,
        {
            "OrderID",
            "OrderDateTime",
            "RegionCode",
            "ChannelCode",
            "NetRevenueVND"
        }
    )
in
    SelectNeededColumns
```

Nếu connector SQL Server và các kiểu dữ liệu/parameters tương thích, bộ lọc thời gian và chọn cột đơn giản thường có thể fold. Hãy xác nhận trong View Native Query hoặc query plan thay vì mặc định rằng ví dụ nào cũng fold giống nhau.

Native query minh họa có thể tương đương:

```sql
SELECT
    [OrderID],
    [OrderDateTime],
    [RegionCode],
    [ChannelCode],
    [NetRevenueVND]
FROM [dbo].[FactSales]
WHERE [OrderDateTime] >= @RangeStart
  AND [OrderDateTime] < @RangeEnd;
```

Đây là dạng SQL minh họa để giải thích ý nghĩa; câu lệnh thực tế do connector sinh có thể khác về alias, tham số, dấu ngoặc hoặc cách lồng truy vấn.

### 6.3. Vì sao chọn cột sớm?

InternalNote và PayloadJson có thể rất lớn nhưng không dùng trong báo cáo. Nếu folding hoạt động, Table.SelectColumns cho phép database chỉ trả các cột cần thiết. Nếu không fold, Power Query có thể phải đọc nhiều dữ liệu hơn rồi mới loại cột.

Chọn cột sớm còn giúp:

- Giảm bộ nhớ và kích thước dữ liệu trung gian.
- Làm rõ hợp đồng dữ liệu của query.
- Giảm nguy cơ vô tình đưa thông tin không cần thiết vào model.
- Dễ kiểm tra thay đổi schema của nguồn.

## 7. Phát hiện bước làm gián đoạn folding

### 7.1. Ví dụ thêm index

Các đoạn M trong phần này là **step fragment**, tức một bước rời để chèn vào biểu thức let hiện có sau bước SelectNeededColumns; thêm dấu phẩy sau bước trước và bảo đảm tên bước được tham chiếu đúng. Không dán riêng fragment như một query hoàn chỉnh.

Sau bước lọc và chọn cột, thử thêm:

```powerquery
AddIndex = Table.AddIndexColumn(
    SelectNeededColumns,
    "RowNumber",
    1,
    1,
    Int64.Type
)
```

Thêm index thường làm giảm khả năng folding với nhiều connector database. Chọn bước AddIndex và kiểm tra View Native Query/indicator. Nếu folding dừng ở đây, hãy tự hỏi index có thật sự cần trong mô hình hay có thể tạo khóa ổn định từ nguồn.

Không dùng số thứ tự dòng làm khóa nghiệp vụ. Thứ tự dòng có thể thay đổi giữa các lần refresh, khiến index không ổn định.

### 7.2. Ví dụ dùng Table.Buffer

```powerquery
Buffered = Table.Buffer(SelectNeededColumns),
FilteredAfterBuffer = Table.SelectRows(
    Buffered,
    each [RegionCode] = "BAC"
)
```

Table.Buffer đọc và giữ bảng trong bộ nhớ trong quá trình đánh giá; các phép biến đổi sau bước buffer không được fold xuyên qua bước đó. Với bảng lớn, buffer có thể làm tăng bộ nhớ và thời gian refresh. Không thêm Table.Buffer chỉ vì nghĩ rằng buffer luôn làm truy vấn nhanh hơn.

Nếu mục tiêu chỉ là ngăn các bước sau fold về nguồn, Table.StopFolding là hàm có chủ đích cho việc đó; nó không có cùng ý nghĩa vật chất hóa dữ liệu như Table.Buffer. Cả hai chỉ nên dùng khi có lý do và đã đo hiệu năng.

### 7.3. Ví dụ biến đổi tùy chỉnh

Một phép tạo cột bằng hàm M phức tạp có thể không có phép chuyển tương đương ở database:

```powerquery
AddCustomLabel = Table.AddColumn(
    SelectNeededColumns,
    "AuditLabel",
    each Text.Combine(
        {
            Text.Upper([RegionCode]),
            Text.Start([ChannelCode], 2),
            Text.From(Date.Year(DateTime.Date([OrderDateTime])))
        },
        "-"
    ),
    type text
)
```

Đây là ví dụ để kiểm tra, không phải khẳng định chắc chắn bước này luôn phá folding. Connector có thể chuyển một số biểu thức text/date sang hàm SQL tương ứng; biểu thức khác có thể không được hỗ trợ. Hãy xem native query hoặc query plan để xác định thực tế.

## 8. Cách cải thiện khả năng folding

1. **Chọn nguồn có connector phù hợp:** dùng connector database chính thức khi có thể; kiểm tra tài liệu và khả năng folding của connector.
2. **Lọc sớm:** áp dụng bộ lọc kỳ, trạng thái hoặc phạm vi ngay sau navigation nếu điều kiện có thể fold.
3. **Chỉ chọn cột cần dùng:** tránh tải các cột lớn hoặc nhạy cảm không phục vụ báo cáo.
4. **Giữ kiểu dữ liệu rõ:** đảm bảo kiểu cột và parameter tương thích; tránh chuyển cột thành text rồi mới so sánh ngày/số.
5. **Ưu tiên phép biến đổi đơn giản:** filter, select, sort và aggregate được connector hỗ trợ thường dễ fold hơn function tùy chỉnh.
6. **Hạn chế đổi qua list/record sớm:** giữ dữ liệu ở dạng table trong phần lớn luồng xử lý quan hệ.
7. **Không buffer sớm:** chỉ dùng Table.Buffer khi có vấn đề cụ thể như đánh giá lặp hoặc cần snapshot trong bộ nhớ và đã đo hiệu quả.
8. **Tách truy vấn staging:** tạo query nguồn và query tham chiếu có vai trò rõ; kiểm tra folding của từng query.
9. **Tránh kết hợp nguồn không cần thiết:** join database với file hoặc API có thể làm một phần xử lý chạy tại máy khách.
10. **Kiểm tra lại sau mỗi thay đổi:** một bước mới có thể thay đổi kế hoạch folding của toàn query.

Không phải lúc nào full folding cũng là mục tiêu duy nhất. Một phép biến đổi cục bộ có thể cần thiết cho chất lượng dữ liệu hoặc nghiệp vụ. Mục tiêu là hiểu chi phí và vị trí thực thi, sau đó chọn cách thiết kế phù hợp.

## 9. Query folding và incremental refresh

Trong Power BI, incremental refresh dùng các parameters RangeStart và RangeEnd để chia dữ liệu theo khoảng thời gian. Với nguồn database lớn, bộ lọc ngày cần được chuyển về nguồn để database chỉ trả về phần dữ liệu của partition đang refresh.

### 9.1. Các điều kiện cần kiểm tra

- Tạo đúng hai parameters tên RangeStart và RangeEnd, kiểu Date/Time.
- Dùng bộ lọc nửa mở: OrderDateTime >= RangeStart và OrderDateTime < RangeEnd.
- Đảm bảo kiểu của cột thời gian và parameters tương thích.
- Xác nhận bộ lọc vẫn fold đến nguồn ở query cuối.
- Kiểm tra dữ liệu tại ranh giới để tránh thiếu hoặc trùng bản ghi.
- Xác nhận nguồn và connector hỗ trợ yêu cầu incremental refresh của mô hình.

Nếu bộ lọc không fold, Power Query có thể phải đọc nhiều dữ liệu hơn dự kiến rồi mới lọc cục bộ. Điều này có thể làm refresh chậm đáng kể và làm mất lợi ích khi bảng nguồn lớn.

### 9.2. Kiểm tra ranh giới kỳ

Với RangeStart = 2026-11-01 00:00:00 và RangeEnd = 2026-12-01 00:00:00:

| OrderDateTime | Có thuộc partition tháng 11? | Lý do |
| --- | --- | --- |
| 2026-10-31 23:59:59 | Không | Nhỏ hơn RangeStart |
| 2026-11-01 00:00:00 | Có | Bằng RangeStart |
| 2026-11-30 23:59:59 | Có | Nhỏ hơn RangeEnd |
| 2026-12-01 00:00:00 | Không | Bằng RangeEnd |

Partition kế tiếp bắt đầu tại 2026-12-01 00:00:00, vì vậy bản ghi đúng ranh giới chỉ thuộc một partition.

## 10. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| View Native Query bị mờ nghĩa là không có folding | Có thể connector không hỗ trợ hiển thị native query hoặc bước được chọn không có biểu diễn native; cần kiểm tra thêm |
| Thấy một native query nghĩa là mọi bước đều fold | Cần xem nội dung query và các bước sau; có thể chỉ một phần được chuyển về nguồn |
| Mọi hàm M đều được SQL Server thực thi | Chỉ các phép biến đổi có thể ánh xạ và được connector hỗ trợ mới fold |
| Folding chỉ có trong DirectQuery | Import cũng có thể dùng folding trong lúc refresh |
| Đổi thứ tự Applied Steps luôn làm query nhanh hơn | Optimizer có thể sắp xếp lại; phải đo và kiểm tra kế hoạch thực tế |
| Table.Buffer luôn tăng tốc | Buffer có thể tăng bộ nhớ, ngăn folding và làm chậm refresh |
| Full folding luôn bắt buộc | Có thể cần bước cục bộ; quan trọng là biết vị trí thực thi và đánh giá chi phí |
| Refresh thành công chứng minh dữ liệu đã lọc tại nguồn | Chỉ query plan hoặc bằng chứng nguồn mới xác nhận vị trí thực thi |

## 11. Bài thực hành: tìm bước làm dừng folding

**Tình huống:** nhóm BI xây dựng truy vấn doanh thu từ SQL Server cho tháng 11/2026. Bảng dbo.FactSales có 5 triệu dòng. Báo cáo cần các cột OrderID, OrderDateTime, RegionCode, ChannelCode, NetRevenueVND; các cột InternalNote và PayloadJson không cần dùng. Hai parameters RangeStart và RangeEnd có kiểu Date/Time và giá trị lần lượt là đầu tháng 11 và đầu tháng 12.

Nhóm tạo các bước:

1. Kết nối Sql.Database(ServerName, DatabaseName).
2. Navigation đến dbo.FactSales.
3. Lọc OrderDateTime >= RangeStart và OrderDateTime < RangeEnd.
4. Chọn năm cột cần thiết.
5. Thêm RowNumber bằng Table.AddIndexColumn.
6. Thêm AuditLabel bằng một biểu thức text/date tùy chỉnh.

**Yêu cầu:**

1. Dự đoán các bước 3 và 4 có khả năng fold cao hơn những bước nào; giải thích vì sao dự đoán vẫn phải được xác minh.
2. Kiểm tra folding indicator và View Native Query ở từng bước nếu connector hỗ trợ.
3. Ghi lại bước cuối còn thể hiện native query hoặc trạng thái folded.
4. Thử bỏ RowNumber, sau đó kiểm tra lại bước AuditLabel để xem trạng thái có thay đổi không.
5. Giải thích tác động nếu thêm Table.Buffer trước bộ lọc vùng.
6. Nêu bằng chứng cần lấy từ Query Diagnostics hoặc SQL Server Query Store/Extended Events để xác nhận nguồn chỉ trả dữ liệu đã lọc.
7. Đề xuất cách kiểm tra ranh giới tháng và xác nhận không trùng bản ghi giữa hai partition.

### 11.1. Phần tự đối chiếu

- Bộ lọc tháng và chọn cột đơn giản thường có cơ hội fold với SQL Server; xác minh bằng native query hoặc query plan của connector đang dùng.
- Table.AddIndexColumn và biểu thức tùy chỉnh cần kiểm tra; không kết luận chắc chắn chỉ dựa trên tên hàm.
- Nếu Table.Buffer được đặt trước bộ lọc vùng, bộ lọc sau buffer không được fold xuyên qua buffer và có thể chạy ở Power Query.
- Bằng chứng tốt gồm câu lệnh SQL/parameters ghi nhận ở nguồn có điều kiện OrderDateTime >= RangeStart và < RangeEnd, cùng danh sách cột chỉ gồm năm trường cần thiết.
- Với khoảng tháng 11, bản ghi tại 2026-11-01 00:00:00 được lấy; bản ghi tại 2026-12-01 00:00:00 không được lấy. Partition tháng 12 bắt đầu đúng tại thời điểm đó.
- Kết quả cần được đối soát số dòng và tổng NetRevenueVND với truy vấn SQL được phê duyệt trước khi dùng làm KPI.

**Ghi nhớ:** Query folding giúp Power Query chuyển các phép biến đổi được hỗ trợ về nguồn. Kiểm tra bằng folding indicators, View Native Query, query plan và log nguồn; đừng suy luận chỉ từ việc refresh thành công hoặc một menu bị mờ. Lọc kỳ và chọn cột sớm, hạn chế bước làm mất folding, kiểm tra lại sau mỗi thay đổi và đối soát kết quả trước khi phát hành báo cáo.
