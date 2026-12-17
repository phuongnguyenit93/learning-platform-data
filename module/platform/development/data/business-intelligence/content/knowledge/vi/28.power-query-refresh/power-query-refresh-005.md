# Chẩn đoán truy vấn chậm bằng Query Diagnostics khi công cụ hỗ trợ

## 1. Vì sao cần đo thay vì đoán nguyên nhân truy vấn chậm?

Trong công việc **Business Intelligence (BI)**, Power Query thường phải đọc dữ liệu từ nhiều nguồn, lọc kỳ báo cáo, chuẩn hóa mã, ghép bảng và tổng hợp chỉ số trước khi nạp vào Excel hoặc Power BI. Khi refresh mất nhiều phút, người làm báo cáo thường thử xóa bước, thêm `Table.Buffer`, đổi thứ tự Merge hoặc viết lại M. Nếu chưa biết thời gian đang tiêu tốn ở đâu, các thay đổi đó có thể làm truy vấn chậm hơn, tăng lượng dữ liệu truyền về hoặc thay đổi kết quả.

**Query Diagnostics** là công cụ chẩn đoán hoạt động của Power Query trong những host và phiên bản có hỗ trợ. Công cụ ghi lại các sự kiện trong lúc Power Query đánh giá truy vấn, tương tác với nguồn và thực hiện một số thao tác trong Power Query Editor. Dữ liệu chẩn đoán giúp trả lời những câu hỏi như:

- Power Query dành thời gian cho thao tác nào?
- Bước nào kích hoạt hoạt động đọc dữ liệu từ nguồn?
- Có nhiều lần gọi nguồn dữ liệu hay không?
- Bộ lọc và phép chọn cột có được đẩy xuống nguồn qua query folding không?
- Thời gian nằm ở thao tác đọc nguồn, xử lý trong engine hay đánh giá lồng nhau?
- Kết quả giữa lần chạy đầu và lần chạy sau có khác nhau do cache hoặc tải nền không?

Query Diagnostics cung cấp **bằng chứng về hoạt động đã quan sát trong một lần chẩn đoán**. Nó không tự kết luận rằng một bước là lỗi, không đo mọi hoạt động của toàn bộ hệ thống BI và không thay thế việc kiểm tra logic nghiệp vụ.

Bài thuộc chương **Làm mới truy vấn Power Query** của mô-đun **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Sau bài học, người học có thể:

1. Xác định khi nào host Power Query có hỗ trợ Query Diagnostics.
2. Chuẩn bị một phép đo có thể lặp lại và so sánh.
3. Bắt đầu, kết thúc và đọc kết quả chẩn đoán.
4. Phân biệt Duration với Exclusive Duration và tránh cộng trùng thời gian.
5. Nhận biết sự khác nhau giữa truy vấn nguồn, xử lý trong Power Query và đánh giá do preview/cache.
6. Dùng bằng chứng để kiểm tra query folding và xác định bước cần tối ưu.
7. Thử thay đổi M theo từng bước và xác minh cả hiệu năng lẫn kết quả dữ liệu.
8. Ghi lại giới hạn của phép đo, bảo vệ thông tin nguồn và đưa ra kết luận có thể kiểm chứng.

## 2. Query Diagnostics đo điều gì?

Power Query dùng engine đánh giá biểu thức M, kết nối tới nguồn và có thể đẩy một phần phép biến đổi xuống hệ thống nguồn. Khi người dùng xem preview, chọn một Applied Step, refresh hoặc thực hiện thao tác trong Editor, engine có thể phát sinh nhiều hoạt động liên quan.

Query Diagnostics thu thập sự kiện trong phạm vi thao tác được chẩn đoán. Tùy host, connector và phiên bản, kết quả thường có dạng:

- **Detailed diagnostics:** các sự kiện chi tiết, thời điểm bắt đầu/kết thúc, loại hoạt động và thông tin bổ sung nếu có.
- **Aggregated diagnostics:** các sự kiện được nhóm để dễ xem tần suất và thời lượng theo operation hoặc nhóm hoạt động.

Tên query kết quả, cột và mức chi tiết có thể thay đổi theo host/build. Hãy đọc đúng schema được tạo ra trong phiên làm việc thay vì giả định mọi phiên bản đều có cùng tên cột.

### 2.1. Những gì có thể xuất hiện trong kết quả

Các trường thường gặp, nếu host/connector cung cấp:

| Trường | Ý nghĩa thực hành |
|---|---|
| Query / Query Name | Truy vấn hoặc đối tượng đang được đánh giá |
| Step | Bước Power Query liên quan, nếu xác định được |
| Operation / Category | Nhóm hoạt động mà engine ghi nhận |
| Start Time / End Time | Mốc bắt đầu và kết thúc sự kiện |
| Duration | Thời gian của sự kiện |
| Exclusive Duration | Thời gian thuộc riêng sự kiện, không tính phần thời gian của các hoạt động con được ghi nhận |
| Data Source Kind | Loại nguồn, ví dụ SQL, OData hoặc File |
| Data Source Path | Đường dẫn hoặc thông tin định danh nguồn |
| Data Source Query | Câu lệnh/biểu thức gửi tới nguồn nếu connector cung cấp |
| Resource / Additional Info | Thông tin kỹ thuật bổ sung tùy loại sự kiện |
| Count | Số lần xuất hiện trong kết quả tổng hợp |

Không phải mọi sự kiện đều có đủ các trường này. Một connector có thể không cung cấp câu lệnh nguồn, thời lượng riêng hoặc thông tin chi tiết về hoạt động nội bộ.

### 2.2. Query Diagnostics không phải bộ đo toàn bộ Power BI

Phạm vi chẩn đoán tập trung vào hoạt động Power Query được kích hoạt trong phiên chẩn đoán. Nó không trực tiếp thay thế các công cụ đo:

- Thời gian chạy DAX measure hoặc truy vấn DAX của visual.
- Thời gian vẽ visual, tương tác trang và render dashboard.
- Thời gian gateway, orchestration hoặc lịch refresh toàn bộ Power BI Service.
- Hiệu năng máy chủ cơ sở dữ liệu ở mọi session và mọi người dùng.
- Tốc độ mạng tổng thể ngoài các hoạt động mà connector/engine ghi nhận.
- Thời gian của một quy trình ETL khác không đi qua Power Query.

Nếu report mở chậm nhưng Power Query refresh nhanh, cần đo ở lớp DAX/visual hoặc dịch vụ tương ứng. Không dùng một phép đo Query Diagnostics để giải thích mọi loại chậm của báo cáo.

## 3. Kiểm tra host và khả năng hỗ trợ trước khi bắt đầu

Query Diagnostics không có giao diện và mức hỗ trợ giống nhau ở mọi sản phẩm mang tên Power Query. Trước khi hướng dẫn người khác chạy chẩn đoán, xác định chính xác host và phiên bản.

| Môi trường | Cách tiếp cận |
|---|---|
| Power BI Desktop | Kiểm tra trong Power Query Editor xem menu Tools có lệnh Start Diagnostics, Stop Diagnostics và/hoặc Diagnose Step hay không |
| Excel Power Query | Khả năng hiển thị phụ thuộc phiên bản/build và trải nghiệm Power Query hiện có; chỉ dùng khi lệnh chẩn đoán thực sự xuất hiện |
| Power Query trong môi trường dịch vụ/cloud | Không giả định có cùng giao diện Desktop; dùng công cụ monitoring/diagnostics mà môi trường đó cung cấp |
| Connector hoặc nguồn đặc thù | Có thể ghi nhận một phần hoạt động; thông tin Data Source Query có thể thiếu |

Nếu không thấy lệnh Query Diagnostics, không nên tự tạo một query M có tên giống công cụ rồi gọi đó là chẩn đoán. Ghi rõ host/build và dùng phương pháp đo thay thế phù hợp, chẳng hạn thời gian refresh có kiểm soát, query history ở nguồn, log connector hoặc công cụ giám sát được tổ chức phê duyệt.

### 3.1. Ghi thông tin môi trường

Trước phép đo, ghi lại:

- Tên host: Power BI Desktop hay Excel.
- Phiên bản/build và hệ điều hành.
- Connector và loại nguồn.
- Nguồn dữ liệu, môi trường test hay production.
- Query được đo và bước đang chọn.
- Tình trạng cache/preview và việc đã refresh trước đó hay chưa.
- Cấu hình privacy level, credential và gateway nếu có liên quan.
- Thời điểm đo và người thực hiện.

Một kết quả từ Power BI Desktop trên máy cá nhân không nhất thiết tái hiện đúng thời gian refresh trong Excel hoặc Power BI Service. Host, quyền, gateway, cache và cấu hình nguồn có thể khác nhau.

## 4. Chuẩn bị phép đo có kiểm soát

Trước khi nhấn Start Diagnostics, cần xác định rõ **một câu hỏi cần trả lời**. Ví dụ:

- Vì sao bước Merge mất lâu?
- Vì sao preview sau bước Changed Type chậm hơn trước?
- Bộ lọc ngày có được thực thi ở SQL Server không?
- Một query có gọi nguồn nhiều lần trong cùng thao tác hay không?

Không nên bắt đầu bằng việc refresh toàn bộ workbook, mở nhiều query, đổi filter, chuyển cửa sổ và nhấn nhiều bước liên tiếp. Khi có quá nhiều thao tác, khó xác định sự kiện nào thuộc hành động nào.

### 4.1. Chuẩn bị bản đo

1. Lưu workbook hoặc PBIX ở trạng thái có thể khôi phục.
2. Chọn một query và một thao tác cụ thể.
3. Xác nhận query trả kết quả đúng trước khi đo.
4. Đóng các preview hoặc thao tác không liên quan nếu chúng có thể gây nhiễu.
5. Ghi lại trạng thái cache: lần đầu sau khi mở file, lần chạy ấm sau preview, hay lần refresh lặp lại.
6. Nếu có thể, dùng cùng nguồn và cùng tập dữ liệu cho lần baseline và lần thử tối ưu.
7. Không thay đổi nhiều bước M giữa hai lần đo.

### 4.2. Cold run và warm run

Kết quả có thể khác nhau giữa lần chạy đầu và lần chạy sau:

- **Cold run:** engine/connector chưa có kết quả phù hợp trong cache hoặc cần khởi tạo kết nối.
- **Warm run:** một phần dữ liệu hoặc metadata có thể đã được cache từ lần trước.

Không trộn hai loại lần chạy trong cùng một so sánh. Ghi rõ phép đo là cold hay warm. Một lần warm nhanh hơn không chứng minh thay đổi M đã tối ưu; khác biệt có thể chỉ do cache.

### 4.3. Tách thời gian preview khỏi refresh toàn bộ

Preview thường chỉ cần một tập dữ liệu hoặc một phần đánh giá phục vụ Editor. Refresh query để nạp dữ liệu vào worksheet/Data Model có thể đánh giá lượng dữ liệu lớn hơn và kích hoạt các query phụ thuộc.

Hãy ghi chính xác thao tác được đo:

| Thao tác | Câu hỏi phù hợp |
|---|---|
| Preview một Applied Step | Bước này cần hoạt động gì để tạo preview? |
| Diagnose Step | Bước được chọn gây ra hoạt động nào? |
| Start/Stop quanh một thao tác Editor | Toàn bộ chuỗi thao tác vừa thực hiện tạo ra hoạt động gì? |
| Refresh query/table | Việc làm mới đối tượng đó tốn thời gian ở đâu? |
| Refresh All | Nhiều query và phụ thuộc được làm mới theo thứ tự nào? Cần lọc kỹ sự kiện theo query |

Không so thời gian preview của một bước với thời gian nạp toàn bộ bảng rồi kết luận bước đó nhanh/chậm hơn.

## 5. Bắt đầu và kết thúc Query Diagnostics

Khi host hỗ trợ, có thể thực hiện theo quy trình tổng quát sau. Tên menu có thể thay đổi theo build.

1. Mở Power Query Editor.
2. Chọn query hoặc bước cần điều tra.
3. Mở tab **Tools**.
4. Chọn **Start Diagnostics**.
5. Thực hiện đúng một thao tác đã định trước, ví dụ chọn một Applied Step hoặc refresh một query.
6. Chọn **Stop Diagnostics** ngay sau thao tác.
7. Chờ Power Query tạo các bảng kết quả diagnostics.
8. Mở Detailed và Aggregated để lọc theo query, step, operation và thời gian.
9. Lưu kết quả hoặc ghi lại các chỉ số cần thiết theo chính sách dữ liệu.

### 5.1. Diagnose Step

Nếu host có lệnh **Diagnose Step**, có thể dùng để tập trung vào một bước cụ thể:

1. Chọn query.
2. Chọn Applied Step cần phân tích.
3. Mở menu ngữ cảnh hoặc Tools theo giao diện host.
4. Chọn Diagnose Step.
5. Đợi thao tác đánh giá hoàn tất.
6. Đọc kết quả được tạo cho bước đó.

Đây là cách hữu ích khi nghi ngờ một bước cụ thể. Tuy nhiên, bước được chọn có thể cần đánh giá các bước upstream trước nó. Vì vậy kết quả không nhất thiết chỉ chứa chi phí của một biểu thức đơn lẻ.

### 5.2. Start/Stop Diagnostics

Start/Stop phù hợp khi cần đo một chuỗi thao tác:

- Start Diagnostics.
- Thực hiện đúng thao tác.
- Stop Diagnostics.
- Lọc các sự kiện thuộc khoảng thời gian đó.

Trong lúc diagnostics đang chạy, tránh thao tác không liên quan. Nếu vô tình đổi query, mở preview khác hoặc refresh nhiều đối tượng, hãy ghi nhận điều đó và chạy lại một phép đo sạch.

### 5.3. Diagnostics có thể tạo query kết quả

Một số host tạo các query/bảng kết quả như Detailed và Aggregated. Tên cụ thể có thể khác nhau. Những đối tượng này chứa dữ liệu chẩn đoán, không phải dữ liệu kinh doanh.

- Không đưa bảng diagnostics vào Data Model hoặc dashboard sản xuất nếu không có mục đích rõ.
- Không xóa trước khi đã trích xuất các bằng chứng cần thiết.
- Có thể lưu bản kết quả riêng để so sánh, theo quy định quản lý dữ liệu.
- Nếu kết quả chứa đường dẫn, tên máy chủ, câu lệnh hoặc metadata nhạy cảm, hạn chế chia sẻ.

## 6. Đọc Detailed diagnostics

Detailed diagnostics là nơi xem sự kiện chi tiết theo thời gian. Mỗi dòng thường đại diện cho một sự kiện được ghi nhận; một thao tác người dùng có thể tạo nhiều sự kiện con.

Khi đọc, nên lọc theo:

1. Query đang điều tra.
2. Khoảng thời gian bắt đầu/kết thúc phép đo.
3. Step hoặc Operation nếu có.
4. Data Source Kind/Path để xác định nguồn liên quan.
5. Data Source Query để xem câu lệnh gửi xuống nguồn, nếu có.
6. Duration và Exclusive Duration.

### 6.1. Không coi mỗi dòng là một bước M

Một bước M có thể kích hoạt nhiều sự kiện: lấy metadata, mở kết nối, đọc trang dữ liệu, thực thi truy vấn nguồn, chuyển kiểu hoặc đánh giá một biểu thức con. Ngược lại, một sự kiện có thể không ánh xạ trực tiếp tới một Applied Step dễ nhận diện.

Vì vậy, không đếm số dòng Detailed rồi gọi đó là số bước trong query. Hãy đọc Operation, Step và thông tin nguồn cùng nhau.

### 6.2. Duration

`Duration` cho biết khoảng thời gian của sự kiện theo cách host ghi nhận. Với các sự kiện lồng nhau, Duration của một sự kiện cha có thể bao gồm thời gian của các hoạt động con.

Ví dụ minh họa:

| Sự kiện | Duration |
|---|---:|
| Evaluate query | 12 giây |
| Execute source request | 8 giây |
| Read result | 3 giây |
| Transform result | 2 giây |

Không cộng máy móc bốn dòng trên thành 25 giây. Sự kiện con có thể diễn ra bên trong khoảng thời gian của sự kiện cha hoặc chồng lấn với nhau.

### 6.3. Exclusive Duration

`Exclusive Duration` là thời gian quy cho riêng sự kiện sau khi loại trừ phần thời gian của các sự kiện con được ghi nhận theo mô hình diagnostics.

Ví dụ minh họa:

| Sự kiện | Duration | Exclusive Duration |
|---|---:|---:|
| Evaluate query | 12 giây | 1 giây |
| Execute source request | 8 giây | 5 giây |
| Read result | 3 giây | 3 giây |
| Transform result | 2 giây | 2 giây |

Các số trên chỉ minh họa cách đọc. Chúng không phải bộ số bắt buộc phải xuất hiện trong mọi host.

Khi một sự kiện cha bao trùm nhiều sự kiện con, Exclusive Duration giúp nhận diện phần thời gian nằm ở chính sự kiện cha. Tuy nhiên:

- Không phải mọi connector đều phát ra cùng tập sự kiện con.
- Các hoạt động song song có thể khiến việc cộng thời gian khác với thời gian thực trên đồng hồ.
- Không cộng tất cả Duration và Exclusive Duration với nhau.
- Không mặc định tổng Exclusive Duration bằng thời gian wall-clock của thao tác.

### 6.4. Dùng thời gian để đặt giả thuyết

Một số mẫu quan sát có thể gợi ý hướng điều tra:

| Dấu hiệu | Giả thuyết cần kiểm chứng |
|---|---|
| Một sự kiện đọc nguồn có thời lượng lớn | Nguồn phản hồi chậm, truy vấn nặng, mạng hoặc lượng dữ liệu lớn |
| Nhiều sự kiện gọi nguồn tương tự | Preview, đánh giá lặp, query phụ thuộc hoặc connector phát nhiều request |
| Nhiều thời gian ở hoạt động chuyển đổi | Engine đang xử lý nhiều dòng/cột hoặc biểu thức tốn tài nguyên |
| Metadata được đọc nhiều lần | Có thể có đánh giá lặp hoặc connector cần nhiều lần lấy metadata |
| Một query chạy nhanh sau lần đầu | Có thể cache đã được làm nóng |
| Thời gian chủ yếu ở một query upstream | Query downstream đang buộc engine đánh giá chuỗi phụ thuộc |

Đây là giả thuyết, không phải kết luận tự động. Cần so với câu lệnh nguồn, số dòng, query folding và phép đo lặp.

## 7. Đọc Aggregated diagnostics

Aggregated diagnostics nhóm các sự kiện để nhìn nhanh hoạt động nào xuất hiện nhiều hoặc có thời lượng đáng chú ý. Tùy host, các trường tổng hợp có thể gồm Operation, Category, Count, Duration, Exclusive Duration hoặc thông tin nguồn.

### 7.1. Dùng Aggregated để tìm điểm nóng

Quy trình đọc:

1. Lọc đúng query và khoảng thời gian.
2. Sắp xếp theo Duration hoặc Exclusive Duration nếu cột có sẵn.
3. Xem Count để nhận diện hoạt động lặp.
4. Nhóm theo Operation/Category.
5. Đối chiếu các nhóm đáng chú ý với Detailed để hiểu sự kiện cụ thể.

Một operation có tổng Duration cao có thể xuất hiện nhiều lần. Điều đó khác với một operation duy nhất mất nhiều thời gian. Count giúp phân biệt hai tình huống.

### 7.2. Không dùng Aggregated để bỏ qua chi tiết

Aggregated trả lời câu hỏi **nhóm hoạt động nào nổi bật**. Detailed giúp trả lời **sự kiện nào, trong khoảng nào và gắn với nguồn/step nào**.

Không nên chỉ nhìn một dòng Aggregated rồi sửa M ngay. Hãy quay lại Detailed để xác định sự kiện cụ thể, kiểm tra Data Source Query nếu có và xem thao tác nào đã kích hoạt nó.

### 7.3. Không cộng các nhóm có thể bao hàm nhau

Một nhóm hoạt động cha và nhóm hoạt động con có thể mô tả cùng một khoảng thời gian ở hai cấp khác nhau. Nếu cộng tổng Duration của mọi nhóm, thời gian có thể bị đếm nhiều lần. Chỉ dùng phép tổng khi đã hiểu cách nhóm và quan hệ cha/con trong kết quả.

## 8. Query folding: kiểm tra xem phép biến đổi có được đẩy xuống nguồn

**Query folding** xảy ra khi Power Query chuyển một phần phép biến đổi M thành thao tác mà nguồn dữ liệu có thể thực thi, ví dụ SQL WHERE, SELECT, JOIN hoặc GROUP BY. Khi folding hoạt động, nguồn thường xử lý một phần công việc trước khi trả dữ liệu về Power Query.

Ví dụ một query lọc và chỉ lấy các cột cần thiết từ SQL Server:

```powerquery
let
    Source =
        Sql.Database("sql-bi-test", "SalesDW"),
    FactSales =
        Source{[Schema = "bi", Item = "FactSales"]}[Data],
    FilteredPeriod =
        Table.SelectRows(
            FactSales,
            each
                [BusinessDate] >= #date(2026, 11, 1)
                and [BusinessDate] < #date(2026, 12, 1)
        ),
    SelectedColumns =
        Table.SelectColumns(
            FilteredPeriod,
            {
                "SalesLineID",
                "BusinessDate",
                "ProductKey",
                "NetAmountVnd"
            }
        )
in
    SelectedColumns
```

Nếu connector và nguồn hỗ trợ folding cho các bước này, Power Query có thể gửi một truy vấn SQL chỉ lấy kỳ tháng 11 và bốn cột được yêu cầu. Hành vi thực tế phải được xác minh bằng công cụ host, Native Query nếu khả dụng và/hoặc diagnostics.

### 8.1. Dấu hiệu trong diagnostics

Khi thông tin nguồn được cung cấp, có thể thấy câu lệnh hoặc thao tác tương ứng với:

- Điều kiện lọc ngày.
- Danh sách cột được chọn.
- Join hoặc Group By ở nguồn.
- Truy vấn metadata.
- Nhiều request cho cùng nguồn.

Nếu Data Source Query hiển thị câu SQL có điều kiện ngày và chỉ các cột cần thiết, đó là bằng chứng phép lọc/chọn cột đã được gửi xuống nguồn trong lần đo đó.

Nếu không có Data Source Query, không kết luận ngay là folding bị tắt. Connector có thể không ghi trường đó, hoặc sự kiện được chọn không phải sự kiện chứa câu lệnh nguồn.

### 8.2. View Native Query

Một số connector/host cho phép nhấp phải vào Applied Step và chọn **View Native Query**. Nếu tùy chọn này khả dụng, nó giúp xem câu lệnh được đẩy xuống nguồn tại bước đang chọn.

Nếu View Native Query bị mờ:

- Bước hiện tại có thể đã ngắt folding.
- Connector có thể không hỗ trợ xem Native Query.
- Nguồn hoặc loại thao tác không cung cấp tính năng đó.
- Một bước upstream có thể khiến Power Query không thể biểu diễn truy vấn dưới dạng native.

View Native Query là một tín hiệu hữu ích, nhưng không phải công cụ duy nhất để đánh giá hiệu năng. Hãy kết hợp diagnostics và query history ở nguồn khi được phép.

## 9. Nhận diện các nguyên nhân thường làm truy vấn chậm

### 9.1. Đọc quá nhiều dòng hoặc cột

Nếu query lấy toàn bộ bảng rồi mới lọc ở local engine, lượng dữ liệu truyền về có thể lớn. Hãy kiểm tra xem lọc kỳ và chọn cột có được đẩy xuống nguồn không.

Thứ tự thường nên cân nhắc:

1. Kết nối tới nguồn.
2. Lọc phạm vi kỳ/trạng thái ở nguồn nếu có thể.
3. Chọn các cột cần thiết.
4. Chuẩn hóa kiểu dữ liệu.
5. Merge hoặc Group theo thiết kế.
6. Tạo cột tính toán còn lại.

Đây là hướng thiết kế phổ biến, không phải quy tắc tuyệt đối cho mọi connector. Đo lại để xác nhận việc đổi thứ tự có thực sự cải thiện.

### 9.2. Một bước làm mất query folding

Một số hàm tùy chỉnh, xử lý trên danh sách, thao tác không được connector hỗ trợ hoặc chuyển dữ liệu sang cấu trúc local có thể làm folding dừng lại. Khi đó các bước sau có thể chạy trong Power Query engine thay vì ở nguồn.

Đừng kết luận một hàm luôn ngắt folding chỉ vì nó là hàm tùy chỉnh. Hành vi phụ thuộc connector, kiểu dữ liệu và biểu thức M. Hãy kiểm tra tại bước trước/sau và xem câu lệnh nguồn có còn chứa các phép lọc/chọn cột hay không.

### 9.3. Merge làm tăng dữ liệu hoặc xử lý quá nhiều

Merge có thể tốn thời gian nếu:

- Hai nguồn không thể fold thành một phép join.
- Khóa không được chuẩn hóa.
- Bảng tra cứu lớn nhưng không lọc cột/kỳ trước.
- Khóa phía Dimension không duy nhất khiến số dòng tăng sau Expand.
- Nguồn phải truyền nhiều dữ liệu về local engine.

Ngoài thời gian, phải kiểm soát cardinality và tổng tiền. Một Merge nhanh nhưng nhân dòng vẫn là kết quả sai.

### 9.4. Tính toán lặp hoặc query phụ thuộc

Nhiều query có thể tham chiếu cùng một query nền. Điều đó không có nghĩa kết quả nguồn luôn được tải một lần rồi dùng chung trong mọi tình huống. Cơ chế đánh giá, cache, privacy và cách host làm mới có thể tạo nhiều hoạt động.

Nếu diagnostics cho thấy request lặp:

- Xác định query nào kích hoạt từng request.
- Kiểm tra query phụ thuộc và preview nền.
- Xem liệu cùng một nguồn có bị gọi với tham số khác nhau không.
- Kiểm tra cache và trạng thái refresh.
- Chỉ thiết kế lại query dùng chung sau khi đo tác động thực tế.

### 9.5. Chuyển đổi kiểu hoặc hàm trên từng dòng

Một phép biến đổi trên nhiều triệu dòng có thể tốn thời gian nếu phải xử lý local. Kiểm tra xem kiểu dữ liệu có thể được chuẩn hóa ở nguồn hay không; chỉ chuyển đổi những cột cần thiết; tránh gọi nhiều hàm lặp lại trên cùng giá trị nếu có thể tính một lần.

### 9.6. Chờ nguồn, mạng hoặc xác thực

Thời gian quan sát có thể bao gồm mở kết nối, xác thực, chờ nguồn trả lời hoặc truyền dữ liệu. Query Diagnostics có thể cung cấp một số dấu hiệu, nhưng không phải lúc nào cũng tách được toàn bộ độ trễ mạng, máy chủ và connector.

Đối chiếu với query history hoặc monitoring của hệ thống nguồn để phân biệt truy vấn nặng với vấn đề kết nối, quyền hoặc tài nguyên máy chủ.

## 10. Tối ưu M theo bằng chứng

Không nên thay đổi nhiều bước cùng lúc. Chọn một giả thuyết, tạo một bản sửa, đo lại trong cùng điều kiện và so kết quả.

### 10.1. Lọc kỳ sớm khi có thể

Trước:

```powerquery
let
    Source =
        Sql.Database("sql-bi-test", "SalesDW"),
    FactSales =
        Source{[Schema = "bi", Item = "FactSales"]}[Data],
    AddLabel =
        Table.AddColumn(
            FactSales,
            "ChannelLabel",
            each Text.Upper([ChannelCode]),
            type text
        ),
    Filtered =
        Table.SelectRows(
            AddLabel,
            each [BusinessDate] >= #date(2026, 11, 1)
                and [BusinessDate] < #date(2026, 12, 1)
        )
in
    Filtered
```

Sau, nếu logic và kiểu dữ liệu cho phép:

```powerquery
let
    Source =
        Sql.Database("sql-bi-test", "SalesDW"),
    FactSales =
        Source{[Schema = "bi", Item = "FactSales"]}[Data],
    Filtered =
        Table.SelectRows(
            FactSales,
            each [BusinessDate] >= #date(2026, 11, 1)
                and [BusinessDate] < #date(2026, 12, 1)
        ),
    AddLabel =
        Table.AddColumn(
            Filtered,
            "ChannelLabel",
            each Text.Upper([ChannelCode]),
            type text
        )
in
    AddLabel
```

Việc đưa filter lên trước có thể giúp engine chỉ xử lý phần dữ liệu của kỳ cần thiết. Nhưng nếu Text.Upper và filter đều fold được, optimizer/connector có thể đã tạo truy vấn tương đương ở cả hai cách. Chỉ diagnostics và phép đo mới cho biết khác biệt thực tế.

### 10.2. Chọn cột sớm

```powerquery
SelectedColumns =
    Table.SelectColumns(
        Filtered,
        {
            "SalesLineID",
            "BusinessDate",
            "ProductKey",
            "NetAmountVnd"
        }
    )
```

Không lấy các cột mô tả dài, payload JSON hoặc trường không dùng tới nếu chúng không cần cho báo cáo. Chọn cột sớm có thể giảm lượng dữ liệu truyền và xử lý, đặc biệt khi thao tác fold được.

### 10.3. Tránh thêm cột chỉ để lọc nếu có điều kiện đơn giản

Nếu cần lọc mã bắt đầu bằng WEB, cân nhắc biểu thức lọc trực tiếp:

```powerquery
FilteredWeb =
    Table.SelectRows(
        Source,
        each Text.StartsWith([ChannelCode], "WEB")
    )
```

Thay vì tạo cột cờ cho toàn bảng rồi lọc cột đó, nếu connector có thể fold Text.StartsWith. Tuy nhiên, folding phụ thuộc connector và collation; hãy xác nhận kết quả.

### 10.4. Dùng Table.Buffer có chủ đích

`Table.Buffer` có thể buộc một bảng được đọc vào bộ nhớ trong quá trình đánh giá. Nó không phải nút tăng tốc mặc định:

- Có thể làm tăng bộ nhớ.
- Có thể ngăn query folding ở các bước sau.
- Có thể khiến refresh chậm hơn vì phải tải toàn bộ bảng vào local engine.
- Có thể hữu ích trong một số tình huống khi cùng một bảng nhỏ được tham chiếu nhiều lần trong cùng một phép đánh giá, nhưng phải đo và hiểu ngữ cảnh.

Không thêm Buffer chỉ vì diagnostics có nhiều sự kiện hoặc vì query chậm. Trước tiên xác định dữ liệu nào bị đọc lặp và vì sao.

### 10.5. Không đổi logic chỉ để làm thời gian đẹp hơn

Một tối ưu chỉ được chấp nhận nếu:

- Kết quả theo grain không đổi ngoài khác biệt đã giải thích.
- Số dòng và khóa không bị mất hoặc nhân sai.
- Tổng các KPI và các chiều quan trọng khớp.
- Quy tắc null, lỗi, ngày, múi giờ và tiền tệ được giữ.
- Thời gian được cải thiện qua phép đo lặp lại.

Nếu thời gian giảm nhưng số dòng giảm do lọc nhầm, đó không phải tối ưu.

## 11. So sánh trước/sau bằng một tình huống BI

Giả sử FactSales có 8 triệu dòng, báo cáo chỉ cần tháng 11/2026 và bốn cột. Nhóm BI nghi ngờ query đang tải toàn bộ dữ liệu rồi mới lọc.

### 11.1. Giả thuyết ban đầu

- Query đọc bảng FactSales.
- Một số phép biến đổi local diễn ra trước filter.
- Data Source Query không chứa điều kiện ngày trong lần đo baseline.
- Nhiều dữ liệu có thể đang được chuyển về máy người dùng.

Đây là giả thuyết cần xác minh bằng diagnostics, không phải kết luận chỉ từ số dòng nguồn.

### 11.2. Ghi baseline

| Chỉ số | Baseline |
|---|---|
| Host/build | Ghi phiên bản Power BI Desktop hoặc Excel |
| Query | `FactSales_Monthly` |
| Nguồn | SQL Server, database `SalesDW` |
| Phạm vi | 01–30/11/2026 |
| Cold/warm | Cold run, ghi rõ trạng thái cache |
| Duration wall-clock | 95 giây |
| Source request | 1 request quan sát được |
| Data Source Query | Không thấy điều kiện kỳ trong kết quả mẫu giả định |
| Rows loaded | 8.000.000 dòng trước filter trong giả định |

Các con số trên chỉ là dữ liệu minh họa cho cách lập baseline.

### 11.3. Thử thay đổi

Đưa filter ngày lên sớm và chỉ chọn bốn cột cần dùng. Chạy lại cùng thao tác, cùng kỳ và cùng trạng thái cache.

| Chỉ số | Baseline | Sau thay đổi (ví dụ) |
|---|---:|---:|
| Duration wall-clock | 95 giây | 24 giây |
| Dòng được chuyển về Power Query | 8.000.000 | 620.000 |
| Cột được giữ | 38 | 4 |
| Data Source Query có filter kỳ | Không | Có |
| Tổng NetAmountVnd | 12.450.000.000 | 12.450.000.000 |
| Số SalesLineID duy nhất | 8.000.000 | 620.000 |

Kết luận hợp lý trong tình huống giả định: phép lọc và chọn cột được đẩy xuống nguồn trong lần đo sau; lượng dữ liệu chuyển về giảm; thời gian quan sát giảm; hai chỉ tiêu kiểm tra giữ nguyên. Kết quả này ủng hộ thay đổi, nhưng cần chạy lặp lại và kiểm tra các chiều nghiệp vụ trước khi đưa vào production.

### 11.4. Không so sánh nếu điều kiện đo khác nhau

Nếu baseline là cold run nhưng lần sau là warm run, hoặc nguồn đã được nạp thêm dữ liệu, so sánh 95 giây với 24 giây không đủ để quy toàn bộ chênh lệch cho thay đổi M. Ghi nhận điều kiện và chạy thêm nhiều lần phù hợp.

## 12. Đo lặp lại và báo cáo kết quả

Thời gian có thể dao động do tải máy, tải nguồn, mạng, cache, concurrency và trạng thái dịch vụ. Với mỗi phiên bản query:

1. Chạy một lần làm nóng nếu cần.
2. Thực hiện ít nhất ba lần đo trong cùng điều kiện cho warm run.
3. Ghi riêng cold run nếu đó là trải nghiệm người dùng cần tối ưu.
4. So sánh median và khoảng dao động thay vì chỉ chọn lần nhanh nhất.
5. Giữ nguyên kỳ, tham số, nguồn, host và thao tác.

Mẫu bảng theo dõi:

| Run | Query version | Cache state | Wall-clock (s) | Source calls | Rows returned | Total control |
|---|---|---|---:|---:|---:|---:|
| 1 | v1 | Cold |  |  |  |  |
| 2 | v1 | Warm |  |  |  |  |
| 3 | v1 | Warm |  |  |  |  |
| 4 | v1 | Warm |  |  |  |  |
| 5 | v2 | Cold |  |  |  |  |
| 6 | v2 | Warm |  |  |  |  |
| 7 | v2 | Warm |  |  |  |  |
| 8 | v2 | Warm |  |  |  |  |

Không lấy số Duration của một event làm wall-clock tổng nếu event đó không đại diện toàn thao tác. Wall-clock nên được đo riêng bằng đồng hồ hoặc mốc bắt đầu/kết thúc thao tác; diagnostics dùng để giải thích hoạt động bên trong.

## 13. Cache, preview nền và đánh giá lặp

Một query có thể được đánh giá vì nhiều lý do:

- Người dùng mở preview.
- Người dùng chọn Applied Step.
- Query khác tham chiếu query này.
- Editor cần metadata hoặc sample.
- Một thao tác làm mới kích hoạt query phụ thuộc.
- Connector hoặc engine thực hiện các request phụ trợ.

### 13.1. Preview nền

Một số host cho phép tải preview trong nền hoặc đánh giá nhiều query song song. Điều này có thể làm diagnostics xuất hiện sự kiện ngoài thao tác đang quan sát.

Để giảm nhiễu:

- Đóng các query preview không liên quan.
- Chọn một query và một thao tác cụ thể.
- Ghi nhận nếu host có background preview hoặc parallel loading.
- Không thay cài đặt nền giữa baseline và lần đo sau.
- Nếu cần thay cài đặt để cô lập phép đo, ghi lại thay đổi và khôi phục sau thử nghiệm theo quy trình.

### 13.2. Cache

Cache có thể làm lần chạy sau nhanh hơn, hoặc làm thay đổi số lần truy vấn nguồn. Không xóa cache tùy tiện trong production chỉ để có số đo cold run. Nếu host cung cấp thao tác xóa cache và được phép dùng, hãy chỉ thực hiện trên bản thử nghiệm hoặc theo quy trình đã duyệt.

### 13.3. Đánh giá một query dùng chung

Nếu nhiều query tham chiếu cùng một query nền, việc một query được preview không đồng nghĩa các query khác đã được materialize và dùng chung một kết quả cố định. Hãy xem tên query, hoạt động nguồn và thời điểm để hiểu request nào được kích hoạt bởi query nào.

## 14. Privacy, credential và gateway có thể ảnh hưởng phép đo

Power Query có thể áp dụng privacy level và cơ chế kiểm tra nguồn khi kết hợp dữ liệu. Credential hết hạn, quyền thiếu hoặc gateway không sẵn sàng cũng có thể làm refresh chậm hoặc thất bại.

Khi điều tra:

- Ghi nhận nguồn và privacy level đang dùng.
- Kiểm tra credential có hết hạn hoặc cần xác thực lại không.
- Xem thông báo lỗi và trạng thái gateway nếu môi trường sử dụng gateway.
- Không tắt privacy level hoặc bỏ qua kiểm soát chỉ để giảm thời gian.
- So sánh cùng danh tính thực thi và cùng quyền truy cập.

Nếu query gọi nhiều nguồn có privacy khác nhau, engine có thể phải thực hiện thêm kiểm tra hoặc thay đổi cách đánh giá. Cần phối hợp với quản trị dữ liệu/nguồn trước khi điều chỉnh chính sách.

## 15. Giới hạn và cách tránh kết luận sai

| Giới hạn | Hệ quả | Cách xử lý |
|---|---|---|
| Host không có Query Diagnostics | Không thể dùng đúng quy trình Start/Stop | Ghi rõ host/build và dùng công cụ đo khác |
| Connector không cung cấp Data Source Query | Không nhìn thấy SQL/native request | Kiểm tra query history ở nguồn hoặc công cụ connector |
| Sự kiện lồng nhau | Cộng Duration bị đếm trùng | Đọc quan hệ cha/con và Exclusive Duration |
| Hoạt động song song | Tổng duration không bằng wall-clock | Đo wall-clock riêng, phân tích theo event |
| Cache thay đổi | Lần sau nhanh hơn không do M | Tách cold/warm và đo lặp |
| Preview khác refresh | Phạm vi dữ liệu và công việc khác nhau | So sánh cùng loại thao tác |
| Query phụ thuộc | Có hoạt động ngoài query đang chọn | Lọc theo query và khoảng thời gian |
| Diagnostics chỉ quan sát một phiên | Không đại diện mọi lần refresh | Chạy lặp trong điều kiện có kiểm soát |
| Thông tin nguồn nhạy cảm | Có thể lộ server, path hoặc SQL | Giới hạn quyền, che dữ liệu trước khi chia sẻ |

Không nên khẳng định query folding bị mất chỉ vì không nhìn thấy SQL trong một dòng diagnostics. Cũng không nên khẳng định folding còn đầy đủ chỉ vì View Native Query hoạt động ở một bước; cần kiểm tra các bước downstream và phép đo thực tế.

## 16. Quy trình điều tra truy vấn chậm từ đầu đến cuối

```mermaid
flowchart TD
    A["Xác định triệu chứng và host"] --> B{"Host có Query Diagnostics?"}
    B -->|Không| C["Chọn công cụ đo thay thế"]
    B -->|Có| D["Chọn query, thao tác và điều kiện đo"]
    D --> E["Start / Diagnose Step"]
    E --> F["Thực hiện một thao tác"]
    F --> G["Stop Diagnostics"]
    G --> H["Đọc Aggregated để tìm nhóm nổi bật"]
    H --> I["Đọc Detailed để xác định event và nguồn"]
    I --> J["Kiểm tra folding, cache, số dòng và M"]
    J --> K["Đặt một giả thuyết tối ưu"]
    K --> L["Sửa một nhóm bước M"]
    L --> M["Đo lại cùng điều kiện"]
    M --> N{"Nhanh hơn và kết quả vẫn đúng?"}
    N -->|Không| O["Hoàn tác hoặc thử giả thuyết khác"]
    N -->|Có| P["Ghi bằng chứng và kiểm thử trước publish"]
```

### 16.1. Trình tự khuyến nghị

1. Xác định chậm ở preview, refresh query, refresh all hay mở report.
2. Xác định host và khả năng hỗ trợ diagnostics.
3. Chọn một query và một thao tác có thể lặp lại.
4. Ghi baseline cùng điều kiện cache.
5. Chạy diagnostics.
6. Dùng Aggregated tìm nhóm hoạt động đáng chú ý.
7. Dùng Detailed xác định sự kiện, step, nguồn và câu lệnh nếu có.
8. Kiểm tra folding, số dòng, số cột, query phụ thuộc và trạng thái nguồn.
9. Đặt một giả thuyết có thể kiểm chứng.
10. Sửa một nhóm bước M.
11. Đo lại, so sánh median và xác minh số liệu.
12. Ghi lại kết quả và giới hạn trước khi đưa thay đổi vào quy trình refresh.

## 17. Ghi nhận kết quả chẩn đoán

Một báo cáo điều tra ngắn nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Issue ID | Mã sự cố hoặc yêu cầu tối ưu |
| Host / Build | Power BI Desktop hoặc Excel, phiên bản |
| Query | Tên query |
| Operation | Preview, Diagnose Step, Refresh query hay Refresh All |
| Source | Loại nguồn và môi trường |
| Period / Parameters | Kỳ và tham số |
| Cache state | Cold hoặc warm |
| Baseline | Wall-clock, số request và chỉ số diagnostics quan trọng |
| Finding | Sự kiện/operation đáng chú ý và bằng chứng |
| Hypothesis | Nguyên nhân cần kiểm chứng |
| Change | Bước M đã thay đổi |
| Result | Thời gian sau thay đổi và các control totals |
| Limitation | Trường thiếu, connector không cung cấp hoặc điều kiện khác biệt |
| Decision | Chấp nhận, thử tiếp hoặc rollback |

Không lưu toàn bộ diagnostics vô thời hạn nếu không cần. Có thể lưu ảnh chụp chỉ số, trích các dòng cần thiết hoặc file kết quả đã loại bỏ thông tin nhạy cảm theo chính sách tổ chức.

## 18. Bài thực hành độc lập: điều tra query FactSales chậm

**Tình huống giả định riêng:** nhóm BI dùng Power BI Desktop trên một build có Query Diagnostics. Query `FactSales_Monthly` đọc bảng SQL Server `bi.FactSales` gồm 8 triệu dòng. Báo cáo chỉ cần tháng 11/2026, các cột `SalesLineID`, `BusinessDate`, `ProductKey`, `NetAmountVnd`. Tổng tiền và số SalesLineID distinct được kiểm soát độc lập từ nguồn.

### 18.1. Baseline được ghi nhận

| Chỉ số | Giá trị |
|---|---:|
| Host | Power BI Desktop, build đã ghi trong log |
| Operation | Refresh query `FactSales_Monthly` |
| Cache state | Cold run |
| Wall-clock | 95 giây |
| Số dòng đọc từ nguồn trước khi lọc local | 8.000.000 |
| Số dòng kết quả cuối | 620.000 |
| Số cột đọc từ nguồn | 38 |
| Data Source Query có filter tháng | Không thấy trong kết quả diagnostics |
| Tổng NetAmountVnd của tháng theo control độc lập | 12.450.000.000 VND |
| SalesLineID distinct trong kết quả | 620.000 |

### 18.2. Kết quả sau khi đưa filter và chọn cột lên sớm

| Chỉ số | Giá trị |
|---|---:|
| Cache state | Cold run, cùng điều kiện baseline |
| Wall-clock | 24 giây |
| Số dòng đọc từ nguồn | 620.000 |
| Số dòng kết quả cuối | 620.000 |
| Số cột đọc từ nguồn | 4 |
| Data Source Query có filter tháng | Có |
| Tổng NetAmountVnd của tháng theo control độc lập | 12.450.000.000 VND |
| SalesLineID distinct | 620.000 |

Giả định control độc lập cho tháng 11 xác nhận 620.000 dòng và tổng 12.450.000.000 VND.

### 18.3. Nhiệm vụ

1. Nêu giả thuyết hợp lý nhất từ baseline và kết quả sau thay đổi.
2. Giải thích vì sao Data Source Query có filter tháng là bằng chứng quan trọng.
3. Vì sao không được chỉ kết luận tối ưu dựa trên 95 giây giảm còn 24 giây?
4. Nêu ít nhất bốn điều kiện cần giữ giống nhau khi đo lại.
5. Giải thích sự khác nhau giữa Duration, Exclusive Duration và wall-clock.
6. Nếu connector không cung cấp Data Source Query, đề xuất cách xác minh folding khác.
7. Nếu lần chạy sau là warm run nhưng baseline là cold run, cần xử lý so sánh thế nào?
8. Liệt kê các control cần kiểm tra trước khi đưa query mới vào báo cáo chính thức.

### 18.4. Gợi ý tự đối chiếu

Kết quả gợi ý rằng query mới chỉ trả về phạm vi tháng 11 và bốn cột cần thiết; nguồn đã thực thi filter trong lần đo sau. Thời gian giảm từ 95 xuống 24 giây đồng thời số dòng chuyển về giảm từ 8 triệu xuống 620 nghìn. Tổng tiền khớp control, còn số khóa distinct phản ánh đúng số dòng của tập tháng trong tình huống giả định.

Kết luận chỉ hợp lý khi baseline và lần sau dùng cùng host, nguồn, kỳ, thao tác, danh tính và trạng thái cache. Cần đo lặp, so sánh cold với cold và warm với warm; không cộng Duration lồng nhau thành tổng wall-clock. Nếu connector không hiển thị câu lệnh nguồn, kiểm tra View Native Query khi có thể hoặc đối chiếu query history/monitoring phía SQL Server.

## 19. Sai lầm thường gặp khi dùng Query Diagnostics

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Cho rằng mọi host Power Query đều có Diagnostics | Tìm một menu không tồn tại hoặc dùng sai công cụ | Xác minh host/build trước |
| Bấm Start rồi thao tác nhiều việc | Không biết sự kiện nào thuộc hành động nào | Đo một thao tác mỗi lần |
| So preview với refresh toàn bộ | So hai khối lượng công việc khác nhau | Dùng cùng loại thao tác |
| Cộng tất cả Duration | Đếm trùng sự kiện cha/con | Xem Exclusive Duration và quan hệ sự kiện |
| Coi Exclusive Duration là wall-clock | Bỏ qua song song và sự kiện không ghi nhận | Đo wall-clock riêng |
| Không ghi trạng thái cache | Nhầm hiệu ứng cache với tối ưu M | Tách cold/warm |
| Không thấy Data Source Query thì kết luận không folding | Kết luận sai khi connector không ghi trường | Kiểm tra folding bằng phương pháp khác |
| Thêm Table.Buffer ngay khi query chậm | Tăng bộ nhớ hoặc ngắt folding | Chỉ dùng khi có giả thuyết và đo |
| Chỉ kiểm thời gian, bỏ kiểm dữ liệu | Query nhanh nhưng KPI sai | Đối chiếu row count, keys và totals |
| Dùng Diagnostics để giải thích DAX visual chậm | Điều tra sai lớp hệ thống | Đo riêng DAX, visual, gateway hoặc service |
| Chia sẻ nguyên file diagnostics | Có thể lộ path, server hoặc SQL | Che thông tin nhạy cảm và giới hạn quyền |

## 20. Checklist trước khi kết luận và tối ưu

- [ ] Đã xác định chính xác host, build và khả năng hỗ trợ Query Diagnostics.
- [ ] Đã phân biệt preview, Diagnose Step, refresh query và Refresh All.
- [ ] Câu hỏi điều tra và query mục tiêu được xác định rõ.
- [ ] Đã ghi nguồn, kỳ, tham số, privacy, credential và trạng thái cache.
- [ ] Mỗi lần diagnostics chỉ thực hiện một thao tác chính.
- [ ] Đã dừng diagnostics ngay sau thao tác và đọc đúng query kết quả.
- [ ] Aggregated được dùng để tìm nhóm hoạt động; Detailed được dùng để xác minh sự kiện.
- [ ] Duration và Exclusive Duration được hiểu đúng, không cộng trùng.
- [ ] Wall-clock được đo riêng và không thay bằng tổng Duration của các event.
- [ ] Đã kiểm tra Data Source Query/View Native Query khi connector hỗ trợ.
- [ ] Không kết luận mất folding chỉ vì trường câu lệnh nguồn không xuất hiện.
- [ ] Đã xem xét cache, preview nền, parallel evaluation và query phụ thuộc.
- [ ] Mỗi lần tối ưu chỉ thay một nhóm bước M có giả thuyết rõ.
- [ ] Đã đo lặp trong cùng điều kiện cold/warm và so sánh median.
- [ ] Row count, khóa duy nhất, tổng tiền và các chiều nghiệp vụ vẫn khớp.
- [ ] Đã kiểm tra giới hạn connector, nguồn, quyền và gateway nếu liên quan.
- [ ] Kết quả diagnostics được lưu/chia sẻ theo chính sách, không lộ thông tin nguồn.
- [ ] Kết luận ghi rõ bằng chứng, giả thuyết, thay đổi và giới hạn phép đo.

**Kết luận:** Query Diagnostics giúp người làm BI quan sát hoạt động của Power Query trong một thao tác có kiểm soát. Hãy xác minh host hỗ trợ, đo một hành động mỗi lần, dùng Aggregated để tìm nhóm đáng chú ý và Detailed để hiểu sự kiện, nguồn cùng thời lượng. Kết hợp Duration, Exclusive Duration, query folding, cache và phép đo wall-clock riêng sẽ giúp tìm nguyên nhân có cơ sở. Mọi tối ưu chỉ được chấp nhận khi refresh nhanh hơn qua các lần đo lặp và số dòng, khóa, tổng KPI vẫn đúng.
