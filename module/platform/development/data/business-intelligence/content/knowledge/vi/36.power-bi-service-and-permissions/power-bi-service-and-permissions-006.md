# Thiết kế làm mới tăng dần và xử lý giao dịch điều chỉnh hồi tố

Một doanh nghiệp bán lẻ có hàng chục triệu dòng bán hàng. Mỗi ngày, hệ thống chỉ nhận thêm một lượng giao dịch mới, nhưng đôi khi cửa hàng gửi hóa đơn trễ hoặc kế toán điều chỉnh một giao dịch của tháng trước. Nếu mỗi lần làm mới semantic model đều nạp lại toàn bộ lịch sử, thời gian refresh và tải nguồn tăng cao. Nếu chỉ nạp dữ liệu mới nhất, giao dịch đến trễ hoặc điều chỉnh hồi tố có thể không xuất hiện trong báo cáo.

Trong chương **Power BI Service và phân quyền** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn thiết kế **Incremental Refresh** và quy trình xử lý giao dịch đến trễ hoặc thay đổi trong kỳ lịch sử. Người học sẽ cấu hình tham số RangeStart/RangeEnd trong Power Query, bảo đảm query folding, thiết lập thời gian lưu trữ và thời gian làm mới, dùng cột LastModifiedAt để phát hiện thay đổi khi phù hợp, và chọn cách nạp bù các partition lịch sử. Bài học cũng đề cập quyền truy cập nguồn dữ liệu, gateway, lịch refresh, đối soát sau refresh và các trường hợp xóa hoặc sửa dữ liệu mà chính sách thông thường có thể bỏ sót.

> **Nguyên tắc:** Partition dữ liệu theo ngày nghiệp vụ dùng để phân tích; phát hiện thay đổi theo thời điểm bản ghi được sửa. Hai loại ngày này phục vụ hai mục đích khác nhau. Chính sách refresh phải dựa trên độ trễ và thời hạn điều chỉnh thực tế của nghiệp vụ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích lý do dùng Incremental Refresh cho fact table lớn.
2. Phân biệt ngày nghiệp vụ với thời điểm nạp hoặc cập nhật bản ghi.
3. Tạo tham số Power Query RangeStart và RangeEnd đúng kiểu dữ liệu.
4. Viết bộ lọc khoảng ngày không chồng lấn và giữ query folding.
5. Cấu hình thời gian lưu trữ và thời gian làm mới trong Power BI Desktop.
6. Hiểu vai trò của partition và lần refresh đầu tiên trên Power BI Service.
7. Chọn cột phát hiện thay đổi khi dữ liệu lịch sử có thể được sửa.
8. Thiết kế cách xử lý giao dịch đến trễ, điều chỉnh hồi tố và xóa bản ghi.
9. Chọn giữa mở rộng refresh window, detect data changes và nạp bù partition.
10. Kiểm tra quyền, gateway, lịch refresh và đối soát kết quả sau khi triển khai.

## 2. Incremental Refresh giải quyết vấn đề gì?

Với Import mode, dữ liệu được nạp vào semantic model. Khi refresh toàn bộ, Power BI đọc lại phạm vi dữ liệu theo truy vấn và cập nhật mô hình. Với fact table lớn, thao tác này có thể mất nhiều thời gian, tiêu tốn tài nguyên nguồn và làm tăng thời gian chờ của người dùng.

Incremental Refresh chia dữ liệu theo các khoảng thời gian (partition) và chỉ làm mới những khoảng được chính sách yêu cầu. Các khoảng lịch sử cũ có thể được giữ nguyên, trong khi khoảng gần đây được nạp lại thường xuyên.

Ví dụ:

- Lưu trữ dữ liệu bán hàng trong 5 năm.
- Mỗi lần refresh chỉ nạp lại 30 ngày gần nhất.
- Các partition cũ hơn được giữ lại, trừ khi chính sách phát hiện thay đổi hoặc quy trình nạp bù yêu cầu làm mới chúng.

### 2.1. Refresh toàn bộ và refresh tăng dần

| Tiêu chí | Full refresh | Incremental Refresh |
|---|---|---|
| Phạm vi đọc | Toàn bộ phạm vi dữ liệu của bảng | Các partition thuộc phạm vi cần refresh |
| Thời gian xử lý | Có thể tăng theo toàn bộ lịch sử | Thường giảm khi chỉ có ít dữ liệu mới |
| Giao dịch mới | Được nạp nếu nằm trong truy vấn | Được nạp khi thuộc partition được refresh |
| Điều chỉnh hồi tố | Thường được đọc lại | Có thể bị bỏ sót nếu partition cũ không được refresh |
| Phù hợp | Bảng nhỏ hoặc cần tính lại toàn bộ | Fact table lớn, dữ liệu tăng theo thời gian |

Incremental Refresh không tự động bảo đảm mọi thay đổi lịch sử đều được phát hiện. Muốn dữ liệu hồi tố chính xác, cần thiết kế refresh window hoặc change detection phù hợp với cách nguồn dữ liệu ghi nhận cập nhật.

### 2.2. Các thành phần chính

1. **RangeStart:** mốc đầu của khoảng dữ liệu được truy vấn.
2. **RangeEnd:** mốc cuối của khoảng dữ liệu được truy vấn.
3. **Partition date:** cột ngày nghiệp vụ dùng để chia dữ liệu thành các khoảng.
4. **Store rows:** thời gian lịch sử được giữ trong mô hình.
5. **Refresh rows:** khoảng gần đây được nạp lại ở mỗi lần refresh.
6. **Detect data changes:** tùy chọn dùng cột ngày cập nhật để xác định partition lịch sử có thay đổi.

~~~mermaid
flowchart TD
    Source["Nguồn FactSales"] --> Filter["Power Query lọc<br/>RangeStart <= EventDate < RangeEnd"]
    Filter --> Policy["Incremental Refresh policy"]
    Policy --> Archive["Partition lịch sử<br/>giữ nguyên"]
    Policy --> Recent["Partition gần đây<br/>refresh định kỳ"]
    Policy --> Detect["Detect data changes<br/>kiểm tra LastModifiedAt"]
    Detect --> Backfill["Partition lịch sử thay đổi<br/>được xử lý lại"]
~~~

## 3. Phân biệt ngày nghiệp vụ và ngày cập nhật

Đây là quyết định thiết kế quan trọng nhất khi xử lý dữ liệu hồi tố.

### 3.1. Hai loại thời gian

| Cột | Ý nghĩa | Vai trò |
|---|---|---|
| OrderDateTime | Thời điểm giao dịch thực sự phát sinh | Phân tích doanh thu theo ngày/tháng; thường dùng làm cột partition |
| LastModifiedAt | Thời điểm bản ghi được tạo hoặc sửa gần nhất ở nguồn | Phát hiện thay đổi; có thể dùng cho detect data changes |
| IngestedAt | Thời điểm dữ liệu được nạp vào kho | Theo dõi độ trễ pipeline và kiểm toán nạp dữ liệu |

Không nên dùng LastModifiedAt làm cột phân tích doanh thu theo tháng nếu nghiệp vụ yêu cầu ghi nhận doanh thu theo ngày giao dịch. Một giao dịch phát sinh tháng 1 nhưng được sửa tháng 3 vẫn thuộc tháng 1; ngày cập nhật chỉ cho biết bản ghi cần được kiểm tra lại.

### 3.2. Ví dụ giao dịch đến trễ và điều chỉnh hồi tố

Giả sử FactSales có các trường:

| TransactionID | OrderDateTime | LastModifiedAt | NetSalesVND |
|---|---|---|---:|
| T1001 | 15/01/2025 | 15/01/2025 | 1.000.000 |
| T1002 | 20/01/2025 | 20/01/2025 | 2.000.000 |
| T1003 | 25/01/2025 | 25/01/2025 | 500.000 |

Tổng tháng 1 ban đầu là **3.500.000 VND**.

Ngày 10/02/2025, nguồn mới nhận giao dịch T1004 thực tế phát sinh ngày 28/01/2025:

| TransactionID | OrderDateTime | LastModifiedAt | NetSalesVND |
|---|---|---|---:|
| T1004 | 28/01/2025 | 10/02/2025 | 800.000 |

Đây là giao dịch đến trễ. Doanh thu tháng 1 phải tăng lên **4.300.000 VND**.

Ngày 05/03/2025, kế toán điều chỉnh T1002 từ 2.000.000 xuống 1.800.000 VND:

| TransactionID | OrderDateTime | LastModifiedAt | NetSalesVND |
|---|---|---|---:|
| T1002 | 20/01/2025 | 05/03/2025 | 1.800.000 |

Đây là điều chỉnh hồi tố. Doanh thu tháng 1 sau điều chỉnh là:

\[
1.000.000 + 1.800.000 + 500.000 + 800.000
= 4.100.000\ \text{VND}
\]

Nếu partition tháng 1 đã cũ và không được refresh lại, semantic model vẫn có thể hiển thị 3.500.000 VND dù nguồn đã đúng 4.100.000 VND.

## 4. Chuẩn bị Power Query cho Incremental Refresh

Incremental Refresh sử dụng hai tham số có tên chính xác RangeStart và RangeEnd. Tên có phân biệt chữ hoa/chữ thường và kiểu dữ liệu phải là Date/Time (DateTime).

### 4.1. Tạo tham số RangeStart

Trong Power Query Editor:

1. Chọn Manage Parameters → New Parameter.
2. Name: RangeStart.
3. Type: Date/Time.
4. Suggested Values: Any value.
5. Current Value: một mốc ngày bắt đầu dùng để xem trước dữ liệu, ví dụ 01/01/2025 00:00:00.

### 4.2. Tạo tham số RangeEnd

Tạo tham số thứ hai:

1. Name: RangeEnd.
2. Type: Date/Time.
3. Suggested Values: Any value.
4. Current Value: 01/02/2025 00:00:00.

Hai giá trị hiện tại chỉ phục vụ thiết kế và xem trước truy vấn trong Desktop. Khi publish và áp dụng policy, Power BI Service dùng các khoảng ngày để tạo partition theo chính sách.

### 4.3. Viết bộ lọc khoảng nửa mở

Giả sử cột nguồn là OrderDateTime kiểu DateTime. Trong Power Query, lọc:

~~~powerquery
let
    Source = Sql.Database("sql-prod", "SalesDW"),
    FactSales = Source{[Schema = "dbo", Item = "FactSales"]}[Data],
    FilteredRows =
        Table.SelectRows(
            FactSales,
            each [OrderDateTime] >= RangeStart
                and [OrderDateTime] < RangeEnd
        )
in
    FilteredRows
~~~

Quy tắc là:

- Lấy dòng có OrderDateTime lớn hơn hoặc bằng RangeStart.
- Loại dòng có OrderDateTime bằng hoặc lớn hơn RangeEnd.

Đây là khoảng nửa mở [RangeStart, RangeEnd). Ví dụ partition tháng 1:

- RangeStart = 01/01/2025 00:00:00.
- RangeEnd = 01/02/2025 00:00:00.

Partition tháng 1 chứa mọi thời điểm trong tháng 1 và không chứa đúng 01/02/2025 00:00:00. Partition tháng 2 bắt đầu tại chính mốc đó. Nhờ vậy, hai partition không trùng dòng ở ranh giới và không bỏ sót giao dịch.

Không dùng <= RangeEnd cho partition liền kề vì bản ghi đúng tại ranh giới có thể xuất hiện trong cả hai khoảng.

### 4.4. Giữ query folding

Query folding cho phép Power Query đẩy bộ lọc và các phép biến đổi tương thích về nguồn dữ liệu. Với fact table lớn, điều này rất quan trọng vì nguồn chỉ trả phần dữ liệu thuộc khoảng đang xử lý.

Kiểm tra:

1. Đặt bước lọc RangeStart/RangeEnd càng sớm càng tốt sau bước lấy bảng nguồn.
2. Hạn chế biến đổi không folding trước bước lọc.
3. Nếu connector hỗ trợ, chọn bước FilteredRows và kiểm tra View Native Query.
4. Quan sát chỉ báo query folding hoặc dùng công cụ chẩn đoán truy vấn phù hợp.
5. Kiểm tra truy vấn nguồn thực sự có điều kiện ngày tương ứng.

Nếu query folding bị mất, Power Query có thể phải đọc lượng dữ liệu lớn rồi mới lọc ở phía mashup engine. Khi đó policy có thể không mang lại hiệu quả mong đợi hoặc không được hỗ trợ như thiết kế.

### 4.5. Tránh chuyển đổi cột ngày làm mất folding

Nếu nguồn đã có cột DateTime đúng kiểu, ưu tiên lọc trực tiếp cột đó. Ví dụ, áp Date.From([OrderDateTime]) lên từng dòng trước khi so sánh có thể khiến bộ lọc khó folding tùy connector.

Nếu nguồn lưu thời gian ở UTC và nghiệp vụ báo cáo theo giờ Việt Nam, cần thống nhất quy tắc chuyển múi giờ ở tầng nguồn hoặc trong bước có thể folding. Không để RangeStart/RangeEnd theo UTC nhưng cột phân vùng theo giờ địa phương mà không xác định rõ biên.

## 5. Cấu hình chính sách Incremental Refresh

Sau khi Power Query có bộ lọc RangeStart/RangeEnd:

1. Chọn bảng fact cần làm mới tăng dần trong Power BI Desktop.
2. Mở Incremental refresh and real-time data.
3. Bật cấu hình lưu trữ dữ liệu và refresh dữ liệu trong khoảng thời gian xác định.
4. Nhập thời gian lưu trữ lịch sử.
5. Nhập khoảng thời gian cần refresh lại ở mỗi lần refresh.
6. Nếu có cột LastModifiedAt đáng tin cậy và nguồn hỗ trợ, cân nhắc bật Detect data changes.
7. Xác nhận policy và lưu PBIX.

### 5.1. Ví dụ chính sách

Giả sử doanh nghiệp cần:

- Giữ dữ liệu bán hàng trong 5 năm.
- Refresh lại 30 ngày gần nhất.
- Phát hiện thay đổi ở partition cũ bằng LastModifiedAt.

| Thiết lập | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Store rows | Last 5 Years | Giữ dữ liệu trong phạm vi 5 năm |
| Refresh rows | Last 30 Days | Mỗi lần refresh xử lý lại các partition gần đây trong 30 ngày |
| Detect data changes | LastModifiedAt | Kiểm tra partition có dấu hiệu thay đổi theo cột cập nhật |

Các giá trị này chỉ là ví dụ. Chọn 30 ngày hay 90 ngày phải dựa trên SLA giao dịch đến trễ, thời hạn kế toán cho phép điều chỉnh và năng lực nguồn.

### 5.2. Store period và refresh period khác nhau

- **Store period** quyết định dữ liệu cũ đến đâu còn được giữ trong mô hình.
- **Refresh period** quyết định những partition gần đây nào được nạp lại thường xuyên.

Ví dụ lưu 5 năm và refresh 30 ngày không có nghĩa chỉ giữ 30 ngày. Dữ liệu từ tháng trước trở về trước vẫn nằm trong mô hình; chúng chỉ không được nạp lại ở mọi lần refresh theo cửa sổ cơ bản.

Store period cũng là giới hạn lưu trữ trong semantic model: dữ liệu cũ hơn phạm vi này có thể bị loại khỏi mô hình khi policy được áp dụng. Nếu doanh nghiệp phải lưu hồ sơ lâu hơn vì yêu cầu kế toán hoặc pháp lý, hãy bảo đảm bản lưu ở kho dữ liệu/ hệ thống lưu trữ nguồn vẫn đáp ứng thời hạn đó; không xem semantic model là bản lưu trữ gốc.

### 5.3. Điều gì xảy ra khi publish?

Quy trình điển hình:

1. Tạo và kiểm tra policy trong Power BI Desktop.
2. Publish semantic model lên workspace trên Power BI Service.
3. Cấu hình credentials và gateway nếu nguồn dữ liệu cần gateway.
4. Chạy lần refresh đầu tiên để nạp lịch sử và tạo các partition theo policy.
5. Kiểm tra trạng thái refresh và số liệu trong Service.
6. Bật lịch refresh phù hợp với tần suất cập nhật nguồn.
7. Theo dõi các lần refresh sau; Service chỉ xử lý các partition cần thiết theo policy và điều kiện phát hiện thay đổi.

Lần refresh đầu tiên có thể mất nhiều thời gian vì phải nạp toàn bộ phạm vi lưu trữ. Không nên đánh giá hiệu quả incremental refresh chỉ dựa trên lần chạy đầu.

## 6. Xử lý giao dịch đến trễ bằng refresh window

Refresh window là cách đơn giản nhất để xử lý giao dịch đến trễ nếu độ trễ có giới hạn và có thể dự đoán.

### 6.1. Chọn cửa sổ theo SLA dữ liệu

Ví dụ:

- 95% giao dịch được gửi trong vòng 2 ngày.
- Một số cửa hàng có thể gửi trễ tối đa 14 ngày.
- Kế toán có thể điều chỉnh giao dịch trong 60 ngày.

Nếu chỉ refresh 7 ngày, các giao dịch đến sau ngày thứ 7 có thể bị bỏ sót. Cửa sổ cần bao phủ thời gian trễ tối đa được chấp nhận, có thêm khoảng đệm phù hợp.

| Độ trễ hoặc điều chỉnh | Thiết kế tham khảo |
|---|---|
| Giao dịch thường đến trong 1–2 ngày | Refresh window 7 ngày có thể đủ nếu có khoảng đệm |
| Có thể đến trễ 14 ngày | Cân nhắc 30 ngày |
| Điều chỉnh hồi tố trong 60 ngày | Cân nhắc 90 ngày hoặc kết hợp detect data changes |
| Có thể sửa dữ liệu bất kỳ lúc nào trong 5 năm | Cần change detection đáng tin cậy và/hoặc quy trình nạp bù partition lịch sử |

Không chọn cửa sổ chỉ dựa trên số lượng dữ liệu mới. Cửa sổ quá ngắn làm sai số liệu; cửa sổ quá dài làm tăng chi phí refresh.

### 6.2. Khi refresh window bao phủ giao dịch đến trễ

Nếu T1004 có OrderDateTime thuộc tháng 1 nhưng được nạp vào nguồn trong tháng 2:

- Nếu partition tháng 1 vẫn nằm trong refresh window khi chạy refresh, partition đó được nạp lại và T1004 xuất hiện.
- Nếu partition tháng 1 đã ra khỏi refresh window, policy cơ bản không tự quay lại nạp partition đó.

Điều này cho thấy refresh window phải dựa trên ngày nghiệp vụ của bản ghi đến trễ, không chỉ dựa vào ngày ingestion.

## 7. Dùng Detect data changes cho điều chỉnh hồi tố

Khi nguồn có cột LastModifiedAt được cập nhật tin cậy mỗi lần bản ghi thay đổi, có thể dùng Detect data changes để phát hiện partition cũ cần xử lý lại.

### 7.1. Cấu hình cột phát hiện thay đổi

Trong phần Incremental refresh policy:

1. Bật Detect data changes.
2. Chọn cột DateTime LastModifiedAt.
3. Xác nhận cột này phản ánh thời điểm thay đổi thực sự ở nguồn.
4. Kiểm tra nguồn có hỗ trợ query folding cho phép kiểm tra giá trị lớn nhất theo từng partition.

Power BI sử dụng giá trị ngày cập nhật lớn nhất trong mỗi khoảng để xác định partition có dấu hiệu thay đổi. Nếu giá trị lớn nhất thay đổi so với lần kiểm tra trước, partition tương ứng có thể được refresh.

### 7.2. Phân biệt cột partition và cột detect changes

| Cột | Ví dụ | Dùng cho |
|---|---|---|
| OrderDateTime | 28/01/2025 | Xác định giao dịch thuộc partition tháng 1 |
| LastModifiedAt | 10/02/2025 | Phát hiện partition tháng 1 có bản ghi được thêm/sửa |

T1004 thuộc partition tháng 1 vì OrderDateTime là 28/01/2025. Nhưng LastModifiedAt là 10/02/2025, giúp hệ thống nhận biết dữ liệu trong partition lịch sử có thay đổi.

Nếu dùng LastModifiedAt làm cột partition, giao dịch T1004 sẽ nằm trong partition tháng 2. Báo cáo doanh thu theo OrderDateTime có thể không được tính lại đúng theo thiết kế phân vùng mong muốn.

### 7.3. Điều kiện để change detection đáng tin cậy

- LastModifiedAt phải được cập nhật khi thêm hoặc sửa bản ghi.
- Giá trị phải phản ánh thay đổi mới hơn so với lần kiểm tra trước của partition.
- Kiểu dữ liệu phải là DateTime phù hợp.
- Truy vấn kiểm tra thay đổi phải folding và được nguồn hỗ trợ.
- Nguồn không được âm thầm sửa dữ liệu mà không cập nhật LastModifiedAt.

Nếu nhiều bản ghi có cùng timestamp hoặc pipeline ghi lại timestamp cũ, thay đổi mới có thể không làm giá trị lớn nhất của partition tăng lên. Khi đó change detection có thể không phát hiện được cập nhật.

### 7.4. Giới hạn với xóa dữ liệu

Nếu nguồn xóa cứng một dòng cũ, giá trị MAX(LastModifiedAt) của partition có thể không thay đổi. Change detection dựa trên giá trị lớn nhất có thể không nhận ra việc xóa đó.

Các cách xử lý:

- Dùng soft delete: giữ dòng và cập nhật IsDeleted/LastModifiedAt.
- Dùng change log hoặc CDC để ghi nhận sự kiện xóa.
- Mở rộng refresh window nếu thời hạn xóa được giới hạn.
- Chủ động refresh lại partition bị ảnh hưởng.
- Lên lịch kiểm tra hoặc tái xử lý lịch sử theo quy trình dữ liệu.

Không giả định Detect data changes tự phát hiện mọi loại xóa hoặc mọi thay đổi lịch sử.

## 8. Chọn chiến lược cho giao dịch hồi tố

Không có một chính sách duy nhất phù hợp với mọi nguồn. Chọn chiến lược theo độ trễ và khả năng truy vết thay đổi.

### 8.1. Chiến lược A — Mở rộng refresh window

Phù hợp khi:

- Giao dịch đến trễ hoặc điều chỉnh chỉ xảy ra trong một khoảng thời gian xác định.
- Nguồn không có LastModifiedAt đáng tin cậy.
- Khối lượng dữ liệu trong cửa sổ vẫn chấp nhận được.

Ví dụ, thời hạn điều chỉnh kế toán là 60 ngày; refresh 90 ngày giúp có khoảng đệm. Các partition cũ hơn 90 ngày không tự được cập nhật nếu có sửa đổi bất thường.

### 8.2. Chiến lược B — Detect data changes

Phù hợp khi:

- Giao dịch lịch sử có thể được sửa ngoài refresh window.
- Nguồn lưu LastModifiedAt chính xác.
- Query folding và nguồn dữ liệu hỗ trợ kiểm tra thay đổi.

Chiến lược này giúp xác định partition lịch sử cần refresh mà không phải nạp lại toàn bộ lịch sử mỗi lần.

### 8.3. Chiến lược C — Nạp bù partition lịch sử

Phù hợp khi:

- Có một đợt điều chỉnh lớn hoặc backfill có phạm vi đã biết.
- Có thể xác định chính xác tháng/quý bị ảnh hưởng.
- Nền tảng và capacity hỗ trợ thao tác partition qua XMLA endpoint hoặc enhanced refresh API.

Quy trình khái quát:

1. Xác định khoảng OrderDateTime bị ảnh hưởng.
2. Xác định partition tương ứng.
3. Ghi nhận trạng thái và thời điểm dữ liệu trước khi xử lý.
4. Yêu cầu refresh/reprocess đúng partition qua công cụ được hỗ trợ.
5. Kiểm tra trạng thái thao tác và đối soát số liệu sau refresh.

Khả năng thao tác partition cụ thể phụ thuộc loại workspace, capacity, quyền và công cụ quản trị. Nếu không có quyền hoặc khả năng xử lý partition, có thể tạm mở rộng refresh window để bao phủ giai đoạn cần nạp bù, sau đó đưa policy về cấu hình chuẩn.

### 8.4. Ma trận chọn chiến lược

| Tình huống | Refresh window | Detect data changes | Nạp bù partition |
|---|---|---|---|
| Dữ liệu đến trễ tối đa 7 ngày | Phù hợp | Không bắt buộc | Không cần |
| Điều chỉnh trong 60 ngày | Có thể mở rộng | Nên cân nhắc | Khi có đợt sửa lớn |
| Sửa lịch sử không giới hạn thời gian | Không đủ nếu chỉ dùng cửa sổ ngắn | Phù hợp nếu cột cập nhật đáng tin cậy | Cần cho đợt backfill cụ thể |
| Xóa cứng bản ghi lịch sử | Chỉ hiệu quả nếu cửa sổ bao phủ | Có thể bỏ sót | Có thể cần refresh partition |
| Nguồn không có LastModifiedAt | Là lựa chọn chính nếu độ trễ hữu hạn | Không phù hợp | Dùng khi xác định được partition |

## 9. Tính toán lại ví dụ hồi tố

Quay lại dữ liệu tháng 1:

| TransactionID | OrderDateTime | LastModifiedAt | NetSalesVND |
|---|---|---|---:|
| T1001 | 15/01/2025 | 15/01/2025 | 1.000.000 |
| T1002 | 20/01/2025 | 05/03/2025 | 1.800.000 |
| T1003 | 25/01/2025 | 25/01/2025 | 500.000 |
| T1004 | 28/01/2025 | 10/02/2025 | 800.000 |

Kết quả sau khi dữ liệu nguồn đã được điều chỉnh:

| Trạng thái | Tổng doanh thu tháng 1 |
|---|---:|
| Trước giao dịch đến trễ | 3.500.000 VND |
| Sau khi nhận T1004 | 4.300.000 VND |
| Sau khi điều chỉnh T1002 | **4.100.000 VND** |

Nếu policy chỉ refresh 30 ngày gần nhất và hiện tại là tháng 3, partition tháng 1 có thể nằm ngoài cửa sổ. Khi đó:

- Refresh window đơn thuần có thể giữ nguyên kết quả cũ 3.500.000 VND.
- Detect data changes có thể nhận ra partition tháng 1 thay đổi vì LastModifiedAt mới tăng lên trong partition đó.
- Nếu change detection không đáng tin cậy hoặc có xóa cứng, cần nạp bù partition tháng 1 hoặc refresh một khoảng lịch sử đủ rộng.

Sau khi xử lý, doanh thu tháng 1 trong semantic model phải là **4.100.000 VND**.

## 10. Cấu hình và vận hành trên Power BI Service

Incremental refresh policy được định nghĩa trong model và được thực thi khi semantic model refresh trên Service. Vận hành thành công còn phụ thuộc credentials, gateway, quyền workspace và khả năng truy cập nguồn.

### 10.1. Kiểm tra credentials và gateway

Trước khi bật lịch refresh:

1. Mở workspace chứa semantic model.
2. Vào phần Settings của semantic model.
3. Kiểm tra Data source credentials còn hợp lệ.
4. Nếu nguồn on-premises cần gateway, xác nhận gateway đang online và mapping đúng data source.
5. Kiểm tra tài khoản kết nối có quyền đọc các bảng/cột cần thiết.
6. Chạy thử refresh thủ công và xem chi tiết lỗi nếu có.

### 10.2. Phân quyền vận hành

| Vai trò hoặc quyền | Trách nhiệm liên quan |
|---|---|
| Workspace Admin/Member phù hợp | Quản trị workspace và cấu hình vận hành semantic model theo quyền được cấp |
| Semantic model owner hoặc người có quyền quản lý model | Cập nhật credentials, cấu hình refresh và kiểm tra trạng thái theo quyền thực tế |
| Gateway admin | Quản lý gateway, data source mapping và quyền sử dụng gateway |
| Data source owner | Cấp quyền đọc dữ liệu và bảo đảm LastModifiedAt/CDC đúng |
| BI developer | Thiết kế policy, kiểm tra query folding và đối soát kết quả |

Không cấp quyền quản trị workspace hoặc gateway rộng hơn nhu cầu. Tài khoản dùng cho refresh nên có quyền tối thiểu đủ đọc dữ liệu và thực hiện các thao tác được giao.

### 10.3. Thiết lập lịch refresh và giám sát

- Chọn thời điểm refresh sau khi pipeline nguồn hoàn tất.
- Tránh chạy refresh đồng thời với tác vụ ETL nặng nếu có thể.
- Theo dõi thời gian chạy, trạng thái thành công/thất bại và thông báo lỗi.
- Ghi lại số dòng hoặc tổng doanh thu của các kỳ gần nhất.
- Theo dõi thời điểm refresh thành công gần nhất và độ trễ dữ liệu.
- Có cảnh báo khi refresh thất bại liên tiếp hoặc dữ liệu mới nhất quá cũ.

Tần suất và số lần refresh được phép phụ thuộc license/capacity và cấu hình tenant. Hãy xác nhận giới hạn đang áp dụng trong môi trường triển khai thay vì giả định mọi workspace có cùng hạn mức.

## 11. Kiểm tra sau refresh

Không chỉ kiểm tra trạng thái Refresh succeeded. Cần xác nhận cả dữ liệu mới và dữ liệu lịch sử bị điều chỉnh.

### 11.1. Kiểm tra phạm vi partition

- Partition mới nhất có bao phủ ngày dữ liệu cần thiết không?
- Partition nằm ngoài refresh window có thay đổi hồi tố không?
- Change detection có nhận ra partition cần xử lý không?
- Có partition nào bị thiếu hoặc bị xử lý hai lần không?

Nếu môi trường hỗ trợ công cụ quản trị partition, kiểm tra phạm vi ngày và trạng thái từng partition. Nếu không, có thể kiểm tra bằng truy vấn tổng hợp theo tháng và đối chiếu với nguồn.

### 11.2. Đối soát theo tháng nghiệp vụ

Tạo measure cơ bản:

~~~dax
Sales Revenue =
SUM ( FactSales[NetSalesVND] )
~~~

Đặt DimDate[YearMonth] và Sales Revenue vào Table. Đối chiếu các tháng:

- Tháng gần nhất có giao dịch mới.
- Tháng có giao dịch đến trễ.
- Tháng có điều chỉnh hồi tố.
- Một tháng cũ không thay đổi làm nhóm đối chứng.

Đối với ví dụ, tháng 1/2025 phải trả 4.100.000 VND sau khi nạp bù thành công.

### 11.3. Kiểm tra khóa và tính duy nhất

Nếu nguồn sử dụng TransactionID làm khóa giao dịch:

- Kiểm tra không có hai bản ghi hiện hành cùng TransactionID nếu mô hình yêu cầu một dòng hiện hành.
- Nếu nguồn lưu lịch sử phiên bản, xác định rõ bản ghi nào có hiệu lực.
- Đối chiếu số giao dịch phân biệt và tổng tiền.
- Kiểm tra giao dịch bị xóa, hủy hoặc đảo bút toán theo quy tắc nghiệp vụ.

Không dùng COUNTROWS để kiểm tra số giao dịch nếu bảng có nhiều phiên bản cho cùng khóa.

## 12. Rủi ro và lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng RangeEnd với dấu <= | Dòng đúng ranh giới có thể xuất hiện ở hai partition liền kề. | Dùng RangeStart <= cột ngày và cột ngày < RangeEnd. |
| Sai kiểu hoặc sai tên tham số | Policy không nhận diện đúng tham số. | Dùng đúng tên RangeStart/RangeEnd và kiểu DateTime. |
| Mất query folding | Nguồn phải đọc nhiều dữ liệu hoặc incremental refresh không hoạt động như mong đợi. | Đưa bộ lọc sớm và kiểm tra native query/folding. |
| Chọn cột LastModifiedAt làm partition date dù báo cáo theo OrderDateTime | Giao dịch hồi tố rơi vào kỳ phân vùng theo ngày sửa, sai mục tiêu phân tích. | Partition theo ngày nghiệp vụ; dùng LastModifiedAt để phát hiện thay đổi. |
| Refresh window ngắn hơn độ trễ thực tế | Giao dịch đến trễ bị bỏ sót. | Đo SLA và mở rộng cửa sổ có khoảng đệm. |
| Không có LastModifiedAt đáng tin cậy | Change detection không phát hiện cập nhật. | Sửa pipeline nguồn, dùng CDC/change log hoặc refresh/nạp bù lịch sử. |
| Xóa cứng không làm thay đổi giá trị MAX(LastModifiedAt) | Partition chứa dòng bị xóa có thể không được refresh. | Soft delete, change log hoặc chủ động xử lý partition. |
| DateTime lệch múi giờ | Giao dịch bị gán sang partition hoặc tháng khác. | Chuẩn hóa UTC/local và biên thời gian. |
| Refresh lần đầu quá lớn | Thời gian triển khai dài hoặc vượt tài nguyên. | Ước lượng dung lượng, kiểm tra folding và chọn phạm vi lưu trữ phù hợp. |
| Credentials/gateway hết hạn | Refresh Service thất bại dù Desktop chạy được. | Kiểm tra credentials, gateway và quyền nguồn. |
| Chỉ xem trạng thái refresh | Dữ liệu có thể refresh thành công nhưng vẫn thiếu giao dịch hồi tố. | Đối soát số liệu theo kỳ và TransactionID. |
| Nạp bù partition nhưng không lưu bằng chứng | Khó truy nguyên thời điểm và phạm vi thay đổi. | Ghi lại partition, lý do, người thực hiện và kết quả đối soát. |

## 13. Bài thực hành có đáp án

Một hệ thống bán hàng dùng Incremental Refresh cho FactSales:

- Partition theo OrderDateTime.
- Giữ dữ liệu 5 năm.
- Refresh 30 ngày gần nhất.
- Có cột LastModifiedAt cập nhật khi bản ghi được thêm hoặc sửa.

Dữ liệu tháng 1/2025 ban đầu:

| TransactionID | OrderDateTime | LastModifiedAt | NetSalesVND |
|---|---|---|---:|
| T1001 | 15/01/2025 | 15/01/2025 | 1.000.000 |
| T1002 | 20/01/2025 | 20/01/2025 | 2.000.000 |
| T1003 | 25/01/2025 | 25/01/2025 | 500.000 |

Sau đó:

- Ngày 10/02/2025, T1004 được nạp với OrderDateTime = 28/01/2025, LastModifiedAt = 10/02/2025, NetSalesVND = 800.000.
- Ngày 05/03/2025, T1002 được điều chỉnh NetSalesVND còn 1.800.000 và LastModifiedAt = 05/03/2025.

### Yêu cầu

1. Viết bộ lọc Power Query dùng RangeStart và RangeEnd cho OrderDateTime.
2. Giải thích vì sao phải dùng khoảng nửa mở.
3. Tính doanh thu tháng 1 ban đầu, sau T1004 và sau khi T1002 được điều chỉnh.
4. Nếu ngày hiện tại là tháng 3 và refresh window chỉ 30 ngày, partition tháng 1 có chắc được refresh không?
5. Detect data changes nên dùng OrderDateTime hay LastModifiedAt? Vì sao?
6. Nếu nguồn xóa cứng T1001 nhưng MAX(LastModifiedAt) của partition không đổi, có thể xảy ra điều gì?
7. Nêu một phương án xử lý nếu nguồn không có LastModifiedAt đáng tin cậy.

### Đáp án tự đối chiếu

**1. Bộ lọc Power Query:**

~~~powerquery
FilteredRows =
    Table.SelectRows(
        FactSales,
        each [OrderDateTime] >= RangeStart
            and [OrderDateTime] < RangeEnd
    )
~~~

**2. Khoảng nửa mở:** Dùng >= ở đầu và < ở cuối để hai partition liền kề không cùng chứa một dòng tại đúng ranh giới và không bỏ sót thời điểm nào.

**3. Doanh thu tháng 1:**

- Ban đầu: 1.000.000 + 2.000.000 + 500.000 = **3.500.000 VND**.
- Sau T1004: 3.500.000 + 800.000 = **4.300.000 VND**.
- Sau điều chỉnh T1002: 4.300.000 - 200.000 = **4.100.000 VND**.

**4. Refresh window 30 ngày:** Không chắc partition tháng 1 được refresh nếu nó đã nằm ngoài cửa sổ. Cần detect data changes hoặc nạp bù partition lịch sử.

**5. Cột detect changes:** Dùng LastModifiedAt vì nó thay đổi khi bản ghi được thêm/sửa. OrderDateTime xác định partition theo ngày nghiệp vụ và không phản ánh thời điểm sửa.

**6. Xóa cứng:** Giá trị MAX(LastModifiedAt) có thể không đổi nên change detection dựa trên MAX có thể không nhận ra việc xóa. Partition cũ có thể tiếp tục chứa bản ghi đã bị xóa cho đến khi được refresh lại.

**7. Không có LastModifiedAt:** Đo độ trễ tối đa và mở rộng refresh window; nếu có thể xác định kỳ bị ảnh hưởng, chủ động nạp bù partition hoặc dùng change log/CDC từ nguồn.

## 14. Checklist triển khai Incremental Refresh

- [ ] Xác định fact table đủ lớn để cần refresh tăng dần.
- [ ] Phân biệt cột ngày nghiệp vụ với cột ngày cập nhật.
- [ ] RangeStart và RangeEnd có đúng tên, kiểu DateTime và giá trị thử hợp lệ.
- [ ] Bộ lọc dùng RangeStart <= EventDate và EventDate < RangeEnd.
- [ ] Query folding được xác nhận ở bước lọc.
- [ ] Store period bao phủ toàn bộ lịch sử cần báo cáo.
- [ ] Refresh period dựa trên SLA giao dịch đến trễ và thời hạn điều chỉnh.
- [ ] LastModifiedAt đáng tin cậy nếu bật Detect data changes.
- [ ] Có phương án cho hard delete và cập nhật không làm đổi MAX(LastModifiedAt).
- [ ] Đã thử dữ liệu tại đúng biên partition.
- [ ] Đã publish và kiểm tra lần refresh đầu tiên.
- [ ] Credentials, gateway và quyền truy cập nguồn hoạt động.
- [ ] Lịch refresh chạy sau khi pipeline nguồn hoàn tất.
- [ ] Có giám sát lỗi, thời gian chạy và độ mới dữ liệu.
- [ ] Đã đối soát tháng có giao dịch đến trễ và điều chỉnh hồi tố.
- [ ] Có quy trình nạp bù partition và lưu bằng chứng.

**Kết luận:** Incremental Refresh giảm lượng dữ liệu phải nạp lại bằng cách chia fact table thành các partition theo ngày nghiệp vụ. Để xử lý giao dịch hồi tố, hãy chọn refresh window theo SLA, dùng LastModifiedAt đáng tin cậy cho Detect data changes khi nguồn hỗ trợ, và có quy trình nạp bù partition cho những thay đổi đặc biệt. Sau mỗi lần refresh, đối soát cả dữ liệu mới lẫn các kỳ lịch sử bị điều chỉnh; trạng thái refresh thành công tự nó chưa chứng minh số liệu đã đầy đủ.
