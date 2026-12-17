# Dùng FIXED để tìm ngày mua đầu tiên của mỗi khách hàng

Một doanh nghiệp muốn phân tích khách hàng mới, đo thời gian từ lần mua đầu tiên đến lần mua tiếp theo và so sánh doanh thu theo cohort. Bảng giao dịch có nhiều dòng cho mỗi khách hàng. Nếu đặt Customer ID và Order Date vào một worksheet rồi lấy MIN(Order Date), kết quả có thể thay đổi theo các dimension đang hiển thị hoặc bộ lọc ngày mà người dùng chọn. Nhóm BI cần một phép tính luôn tìm ngày mua đầu tiên ở cấp khách hàng, kể cả khi view đang hiển thị theo tháng, chi nhánh hoặc sản phẩm.

Trong chương **Tableau LOD và thứ tự lọc** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn dùng biểu thức **FIXED Level of Detail (LOD)** để tìm ngày mua đầu tiên của mỗi khách hàng. Người học sẽ xác định đúng độ hạt, viết biểu thức FIXED với MIN, hiểu vị trí của FIXED trong thứ tự áp dụng bộ lọc và phân biệt dimension filter với context filter. Bài học cũng trình bày cách xây cohort tháng đầu tiên, đếm khách hàng mới, xử lý giao dịch hủy và tránh để bộ lọc ngày hoặc sản phẩm vô tình thay đổi định nghĩa “lần mua đầu tiên”.

> **Nguyên tắc:** FIXED tính kết quả ở cấp dimension được chỉ định, độc lập với các dimension đang có trong view. Theo thứ tự xử lý của Tableau, FIXED được tính sau extract, data source và context filters, nhưng trước các dimension filters thông thường. Vì vậy, bộ lọc ngày trên worksheet có thể ẩn giao dịch cũ mà không làm thay đổi ngày mua đầu tiên đã tính.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích LOD và lý do cần cố định độ hạt khi phân tích khách hàng.
2. Viết FIXED LOD theo Customer ID để tìm ngày mua đầu tiên.
3. Chỉ tính các giao dịch hợp lệ theo định nghĩa mua hàng.
4. Phân biệt FIXED với INCLUDE và EXCLUDE ở mức khái niệm.
5. Giải thích vị trí của FIXED trong thứ tự áp dụng bộ lọc của Tableau.
6. Phân biệt dimension filter và context filter khi tính ngày mua đầu tiên.
7. Tạo cohort tháng đầu tiên và đánh dấu giao dịch đầu tiên.
8. Hiểu ảnh hưởng của extract/data source filter và bộ lọc sản phẩm.
9. Tránh đếm trùng hoặc cộng lặp giá trị LOD khi đưa vào worksheet.
10. Kiểm tra kết quả bằng dữ liệu mẫu và các tình huống biên.

## 2. Tình huống và dữ liệu mẫu

Một cửa hàng trực tuyến có bảng Orders, mỗi dòng là một đơn hàng. Các đơn đã hoàn tất mới được xem là giao dịch mua hợp lệ.

| Order ID | Customer ID | Order Date | Category | Order Status | Sales (VND) |
|---|---|---|---|---|---:|
| T001 | C001 | 05/01/2025 | A | Completed | 100.000 |
| T002 | C001 | 20/01/2025 | B | Completed | 150.000 |
| T003 | C001 | 03/02/2025 | A | Completed | 200.000 |
| T004 | C002 | 12/01/2025 | A | Completed | 120.000 |
| T005 | C002 | 05/02/2025 | B | Completed | 180.000 |
| T006 | C003 | 25/02/2025 | A | Completed | 90.000 |
| T007 | C003 | 26/02/2025 | B | Cancelled | 70.000 |
| T008 | C004 | 28/12/2024 | A | Completed | 80.000 |

Định nghĩa nghiệp vụ:

- Một khách hàng được nhận diện bằng Customer ID.
- Ngày mua đầu tiên là ngày sớm nhất có ít nhất một đơn Completed.
- Đơn Cancelled không được tính là mua hàng.
- Order Date có kiểu Date; mỗi dòng trong bảng đại diện một đơn hàng.
- Dữ liệu lịch sử hiện có từ tháng 12/2024.

Kết quả cần tìm:

| Customer ID | Ngày mua đầu tiên hợp lệ |
|---|---|
| C001 | 05/01/2025 |
| C002 | 12/01/2025 |
| C003 | 25/02/2025 |
| C004 | 28/12/2024 |

Nếu doanh nghiệp định nghĩa giao dịch mua hợp lệ theo trạng thái khác, ví dụ Paid hoặc Shipped, hãy thay điều kiện Completed trong công thức bằng định nghĩa KPI đã được thống nhất.

## 3. LOD là gì và khi nào cần FIXED?

LOD là viết tắt của Level of Detail, tức mức độ chi tiết mà Tableau dùng để tính một biểu thức. Độ hạt có thể khác với những dimension đang được đặt trên Rows, Columns, Color hoặc Detail của worksheet.

Ví dụ:

- Dữ liệu nguồn: một dòng cho mỗi đơn hàng.
- Độ hạt cần tính: một kết quả cho mỗi khách hàng.
- Độ hạt của worksheet: khách hàng theo tháng, hoặc doanh thu theo category.

Nếu muốn tính ngày mua đầu tiên ở cấp khách hàng, cần yêu cầu Tableau cố định phép tính tại Customer ID.

### 3.1. Cú pháp FIXED

~~~tableau
{ FIXED [Dimension 1], [Dimension 2] : AGGREGATE([Measure]) }
~~~

Trong đó:

- FIXED chỉ định dimension xác định độ hạt.
- Có thể dùng một hoặc nhiều dimension.
- Phần sau dấu hai chấm là biểu thức cần tính, thường là MIN, MAX, SUM, AVG hoặc COUNTD.
- Nếu không chỉ định dimension sau FIXED, phép tính được thực hiện ở cấp tổng thể của tập dữ liệu còn lại sau các bộ lọc được áp dụng trước FIXED.

Ví dụ tính doanh thu theo khách hàng:

~~~tableau
{ FIXED [Customer ID] : SUM([Sales]) }
~~~

Kết quả là doanh thu tổng của từng khách hàng, dù worksheet đang hiển thị theo tháng hoặc category.

### 3.2. FIXED khác độ hạt của view

Giả sử worksheet đặt:

- Rows: Category.
- Columns: MONTH(Order Date).
- Text: SUM(Sales).

Mỗi mark trong view đại diện một tổ hợp Category–Month. Nhưng FIXED Customer ID vẫn tính một giá trị ở cấp khách hàng. Khi đưa kết quả FIXED vào view, Tableau có thể hiển thị cùng một giá trị ở nhiều mark nếu các mark chứa giao dịch của cùng khách hàng.

Vì vậy, phải xác định rõ:

1. Độ hạt của bảng nguồn.
2. Độ hạt của phép tính LOD.
3. Độ hạt của worksheet.
4. Cách tổng hợp kết quả LOD khi đưa vào view.

## 4. Viết FIXED để tìm ngày mua đầu tiên

### 4.1. Công thức cơ bản

Nếu mọi dòng trong nguồn đều là giao dịch mua hợp lệ:

~~~tableau
{ FIXED [Customer ID] : MIN([Order Date]) }
~~~

Đặt tên calculated field là **First Purchase Date**.

MIN tìm ngày nhỏ nhất trong các dòng của từng Customer ID. Kết quả không phụ thuộc worksheet đang nhóm theo Category, Branch hay Month.

### 4.2. Loại đơn không hợp lệ ngay trong biểu thức

Trong dữ liệu thực tế có thể có đơn hủy, đơn nháp hoặc đơn chưa thanh toán. Vì vậy nên đưa điều kiện nghiệp vụ vào biểu thức:

~~~tableau
{ FIXED [Customer ID] :
    MIN(
        IF [Order Status] = "Completed"
        THEN [Order Date]
        END
    )
}
~~~

Đặt tên **First Completed Purchase Date**.

Giải thích:

1. IF chỉ trả Order Date cho đơn Completed.
2. Đơn Cancelled trả NULL và không tham gia phép MIN.
3. FIXED nhóm theo Customer ID.
4. MIN chọn ngày sớm nhất trong các giao dịch hợp lệ của từng khách hàng.

Với dữ liệu mẫu, đơn T007 của C003 bị hủy nên không làm thay đổi ngày mua đầu tiên là 25/02/2025.

### 4.3. Nếu nguồn lưu DateTime

Nếu Order Date lưu cả ngày và giờ, cần quyết định KPI muốn trả về ngày hay timestamp mua đầu tiên.

Nếu cần ngày lịch:

~~~tableau
{ FIXED [Customer ID] :
    MIN(
        IF [Order Status] = "Completed"
        THEN DATE([Order DateTime])
        END
    )
}
~~~

Nếu cần chính xác thời điểm giao dịch đầu tiên, bỏ DATE() và dùng trực tiếp Order DateTime. Không chuyển sang Date nếu báo cáo cần phân biệt hai đơn cùng ngày nhưng khác giờ.

## 5. Kết quả và cách kiểm tra

Sau khi tạo calculated field First Completed Purchase Date, có thể tạo worksheet kiểm tra:

1. Kéo Customer ID vào Rows.
2. Kéo First Completed Purchase Date vào Text.
3. Dùng MIN hoặc ATTR cho trường LOD nếu Tableau yêu cầu phép tổng hợp khi đưa vào view.
4. Thêm COUNTD(Order ID) vào Tooltip để xem số đơn của từng khách hàng.
5. Kiểm tra C001 đến C004 với bảng dữ liệu mẫu.

Kết quả mong đợi:

| Customer ID | First Completed Purchase Date |
|---|---|
| C001 | 05/01/2025 |
| C002 | 12/01/2025 |
| C003 | 25/02/2025 |
| C004 | 28/12/2024 |

### 5.1. Đánh dấu dòng thuộc ngày mua đầu tiên

Nếu worksheet có một mark cho mỗi Order ID, tạo calculated field **Is First Purchase Date** với các biểu thức được tổng hợp nhất quán:

~~~tableau
NOT ISNULL(ATTR([First Completed Purchase Date]))
AND ATTR([Order Status]) = "Completed"
AND MIN([Order Date]) = ATTR([First Completed Purchase Date])
~~~

MIN([Order Date]) lấy ngày của mark; ATTR trả về giá trị LOD/trạng thái khi các dòng trong mark có cùng giá trị. Đưa Order ID vào Detail hoặc Rows để mỗi mark đại diện một đơn. Nếu mark chứa nhiều đơn hoặc nhiều trạng thái, hãy điều chỉnh độ hạt trước khi dùng cờ này.

Kết quả:

| Order ID | Customer ID | Order Date | Status | Is First Purchase Date |
|---|---|---|---|---|
| T001 | C001 | 05/01/2025 | Completed | TRUE |
| T002 | C001 | 20/01/2025 | Completed | FALSE |
| T003 | C001 | 03/02/2025 | Completed | FALSE |
| T004 | C002 | 12/01/2025 | Completed | TRUE |
| T005 | C002 | 05/02/2025 | Completed | FALSE |
| T006 | C003 | 25/02/2025 | Completed | TRUE |
| T007 | C003 | 26/02/2025 | Cancelled | FALSE |
| T008 | C004 | 28/12/2024 | Completed | TRUE |

Nếu một khách hàng có nhiều đơn hợp lệ cùng ngày đầu tiên, tất cả dòng trong ngày đó sẽ được đánh dấu TRUE. Đây là hành vi đúng khi KPI cần ngày mua đầu tiên. Nếu cần xác định duy nhất một Order ID đầu tiên, phải có timestamp đủ chi tiết và quy tắc xử lý trường hợp trùng timestamp.

### 5.2. Tạo tháng cohort đầu tiên

Tạo calculated field **First Purchase Month**:

~~~tableau
DATETRUNC('month', [First Completed Purchase Date])
~~~

Kết quả:

| Customer ID | First Completed Purchase Date | First Purchase Month |
|---|---|---|
| C001 | 05/01/2025 | 01/01/2025 |
| C002 | 12/01/2025 | 01/01/2025 |
| C003 | 25/02/2025 | 01/02/2025 |
| C004 | 28/12/2024 | 01/12/2024 |

Đặt First Purchase Month trên Columns và COUNTD(Customer ID) trên Rows để xem số khách hàng mới theo tháng cohort. Dùng ngày đầu tháng thay vì số tháng đơn lẻ để không gộp tháng 1 của nhiều năm.

## 6. Thứ tự áp dụng bộ lọc trong Tableau

Thứ tự xử lý giải thích vì sao FIXED thường không thay đổi khi người dùng lọc dimension trên worksheet.

Một cách tóm tắt thứ tự quan trọng:

1. Extract filters.
2. Data source filters.
3. Context filters.
4. FIXED LOD expressions.
5. Dimension filters thông thường.
6. INCLUDE và EXCLUDE LOD expressions.
7. Measure filters.
8. Table calculation filters.

Thứ tự chi tiết có thể có thêm các bước như kết hợp dữ liệu, user filters, conditional filters hoặc Top N tùy cấu hình. Khi cần chẩn đoán một workbook cụ thể, hãy kiểm tra đúng loại filter và cách Tableau phân loại nó.

### 6.1. FIXED được tính trước dimension filter

Giả sử worksheet có filter Order Date chỉ hiển thị tháng 02/2025. Đây là dimension filter thông thường, không phải context filter.

FIXED được tính trước filter này. Do đó:

- C001 vẫn có First Completed Purchase Date = 05/01/2025.
- C002 vẫn có First Completed Purchase Date = 12/01/2025.
- C003 có First Completed Purchase Date = 25/02/2025.

Filter tháng 2 chỉ ẩn các dòng tháng 1 khỏi view; nó không viết lại lịch sử mua hàng của khách hàng.

Các dòng còn hiển thị:

| Order ID | Customer ID | Order Date | First Completed Purchase Date |
|---|---|---|---|
| T003 | C001 | 03/02/2025 | 05/01/2025 |
| T005 | C002 | 05/02/2025 | 12/01/2025 |
| T006 | C003 | 25/02/2025 | 25/02/2025 |
| T007 | C003 | 26/02/2025 | 25/02/2025 |

Đây là kết quả phù hợp nếu câu hỏi là: “Trong các đơn tháng 2, khách hàng nào là khách hàng mới trong toàn bộ lịch sử?”

### 6.2. Context filter làm thay đổi tập dữ liệu của FIXED

Nếu chuyển filter Order Date sang Add to Context, filter đó được áp dụng trước FIXED. Khi đó FIXED chỉ nhìn thấy các dòng trong tháng 2.

Ngày mua đầu tiên trong phạm vi tháng 2:

| Customer ID | Ngày đầu trong toàn bộ lịch sử | Ngày đầu trong context tháng 2 |
|---|---|---|
| C001 | 05/01/2025 | 03/02/2025 |
| C002 | 12/01/2025 | 05/02/2025 |
| C003 | 25/02/2025 | 25/02/2025 |

Lúc này phép tính không còn trả lời “ngày mua đầu tiên trong đời khách hàng”, mà trả lời “ngày mua đầu tiên trong khoảng thời gian được chọn”.

Context filter hữu ích khi đó chính là định nghĩa nghiệp vụ. Không nên thêm context chỉ để làm filter nhanh hơn nếu không muốn thay đổi tập dữ liệu mà FIXED được phép nhìn thấy.

### 6.3. Data source filter và extract filter cũng tác động tới FIXED

Extract filters và data source filters được áp dụng trước FIXED. Nếu nguồn hoặc extract chỉ giữ dữ liệu từ 01/01/2025, giao dịch T008 của C004 ngày 28/12/2024 sẽ không còn trong tập dữ liệu.

Khi đó First Completed Purchase Date của C004 có thể trở thành NULL nếu không có giao dịch nào khác trong phạm vi được giữ lại, hoặc trở thành một ngày muộn hơn nếu khách hàng có giao dịch mới hơn.

Vì vậy, nếu KPI là ngày mua đầu tiên trong toàn bộ lịch sử, phải bảo đảm nguồn/extract có đủ lịch sử cần thiết. FIXED không thể khôi phục các dòng đã bị loại khỏi dữ liệu trước khi phép tính chạy.

## 7. Bộ lọc sản phẩm và định nghĩa “lần mua đầu tiên”

Bộ lọc Category là ví dụ dễ gây hiểu nhầm. C001 mua Category A lần đầu vào ngày 05/01, rồi mua Category B vào ngày 20/01.

### 7.1. Category là dimension filter thông thường

Nếu người dùng lọc Category = B bằng dimension filter:

- Dòng Category A bị ẩn khỏi view.
- FIXED vẫn tính First Completed Purchase Date trên toàn bộ category.
- C001 vẫn có ngày mua đầu tiên là 05/01/2025.
- Đơn Category B ngày 20/01 không trở thành lần mua đầu tiên của khách hàng.

Đây là hành vi đúng nếu câu hỏi là: “Trong các đơn mua Category B, khách hàng này đã là khách hàng của doanh nghiệp từ khi nào?”

### 7.2. Category là context filter

Nếu đưa Category = B vào context:

- FIXED chỉ nhìn các dòng thuộc Category B.
- C001 có ngày mua đầu tiên của Category B là 20/01/2025.
- C002 có ngày mua đầu tiên của Category B là 05/02/2025.
- C003 không có đơn Completed thuộc B trong dữ liệu mẫu nên kết quả là NULL.

Khi đó câu hỏi đổi thành: “Khách hàng mua Category B lần đầu vào ngày nào?”

### 7.3. Cố định nhiều dimension khi KPI cần một phạm vi khác

Nếu định nghĩa là lần mua đầu tiên theo từng khách hàng và từng category, có thể viết:

~~~tableau
{ FIXED [Customer ID], [Category] :
    MIN(
        IF [Order Status] = "Completed"
        THEN [Order Date]
        END
    )
}
~~~

Đặt tên **First Purchase Date by Customer and Category**. Công thức này tạo một kết quả cho mỗi tổ hợp Customer ID–Category, không cần dựa vào việc Category filter có được thêm vào context hay không.

Chọn giữa FIXED Customer ID và FIXED Customer ID + Category theo định nghĩa KPI. Không thêm dimension vào FIXED chỉ để làm kết quả thay đổi theo filter nếu điều đó không phản ánh câu hỏi nghiệp vụ.

## 8. Phân biệt FIXED với INCLUDE và EXCLUDE

Ba loại LOD đều kiểm soát độ hạt, nhưng cách liên hệ với view và filter order khác nhau.

| Loại LOD | Cách xác định độ hạt | Đặc điểm chính |
|---|---|---|
| FIXED | Chỉ định dimension trực tiếp trong biểu thức | Độc lập với dimension trong view; được tính trước dimension filters |
| INCLUDE | Bổ sung dimension chi tiết hơn view vào phép tính | Tính ở mức chi tiết bổ sung rồi có thể tổng hợp lại; nằm sau dimension filters |
| EXCLUDE | Loại dimension khỏi mức chi tiết của view | Tính ở mức ít chi tiết hơn view; nằm sau dimension filters |

Ví dụ:

~~~tableau
{ FIXED [Customer ID] : MIN([Order Date]) }
~~~

Luôn tính ngày đầu tiên theo khách hàng.

~~~tableau
{ INCLUDE [Customer ID] : SUM([Sales]) }
~~~

Tính doanh thu ở mức có Customer ID bổ sung, sau đó kết quả có thể được tổng hợp ở cấp view.

~~~tableau
{ EXCLUDE [Customer ID] : SUM([Sales]) }
~~~

Loại Customer ID khỏi mức chi tiết view khi tính biểu thức, phù hợp với một số phép so sánh tổng thể.

Với yêu cầu ngày mua đầu tiên của khách hàng trong toàn bộ lịch sử, FIXED là lựa chọn trực tiếp vì độ hạt đích được chỉ định rõ là Customer ID.

## 9. Dùng FIXED trong phân tích cohort và khách hàng mới

### 9.1. Đếm khách hàng mới theo tháng mua đầu tiên

Tạo First Purchase Month như phần trước. Trong worksheet:

1. Đặt First Purchase Month vào Columns.
2. Đặt COUNTD(Customer ID) vào Rows.
3. Lọc khoảng cohort cần xem nếu cần.
4. Thêm Sales hoặc số đơn vào Tooltip để bổ sung ngữ cảnh.

Kết quả theo dữ liệu mẫu:

| First Purchase Month | Số khách hàng mới |
|---|---:|
| 12/2024 | 1 |
| 01/2025 | 2 |
| 02/2025 | 1 |

### 9.2. Đánh dấu đơn đầu tiên để tính doanh thu khách hàng mới

Để tính doanh thu ở các mark cấp đơn:

~~~tableau
IF MIN([Order Date]) = ATTR([First Completed Purchase Date])
    AND ATTR([Order Status]) = "Completed"
THEN
    SUM([Sales])
END
~~~

Biểu thức trả doanh thu của đơn khi mark ở cấp Order ID. Đặt Customer ID và Order ID vào Detail hoặc Rows, rồi tổng hợp kết quả theo cohort hoặc category. Nếu khách hàng có nhiều đơn cùng ngày đầu tiên, công thức sẽ cộng doanh thu của tất cả các đơn Completed trong ngày đó.

Nếu KPI yêu cầu doanh thu của đúng một đơn đầu tiên, cần xác định first Order ID bằng timestamp và quy tắc tie-breaker ổn định. Ngày đầu tiên đơn thuần không đủ để chọn một đơn duy nhất khi có nhiều đơn cùng ngày.

### 9.3. Tính số ngày từ lần mua đầu tiên tới lần mua hiện tại

Nếu muốn đo số ngày kể từ lần mua đầu tiên:

~~~tableau
DATEDIFF(
    'day',
    [First Completed Purchase Date],
    [Order Date]
)
~~~

Chỉ số này đếm ranh giới ngày lịch, không phải thời lượng 24 giờ chính xác. Nếu cần thời lượng theo giờ, dùng date part nhỏ hơn và chuẩn hóa DateTime.

## 10. Tổng hợp LOD đúng cách trong worksheet

Giá trị FIXED theo Customer ID được gắn với các dòng giao dịch của khách hàng đó. Khi khách hàng có nhiều đơn, ngày đầu tiên sẽ lặp lại trên mỗi dòng đơn.

### 10.1. Tránh SUM trên ngày mua đầu tiên

Không dùng SUM(First Completed Purchase Date) để tổng hợp ngày. Ngày không phải chỉ số cộng được, và giá trị lặp ở nhiều dòng không có ý nghĩa khi cộng.

Khi view cần một ngày đại diện:

- Dùng MIN(First Completed Purchase Date) nếu mark chỉ đại diện một khách hàng hoặc nhóm khách hàng có cùng giá trị phù hợp.
- Dùng ATTR(First Completed Purchase Date) nếu muốn Tableau hiển thị giá trị khi các dòng trong mark có cùng ngày; nếu nhiều giá trị khác nhau, ATTR có thể hiển thị dấu sao.
- Dùng First Purchase Month hoặc Customer ID làm dimension phù hợp với câu hỏi.

### 10.2. Tránh cộng lặp doanh thu FIXED

Ví dụ:

~~~tableau
{ FIXED [Customer ID] : SUM([Sales]) }
~~~

Giá trị doanh thu khách hàng được lặp trên mọi dòng giao dịch của khách hàng. Nếu đưa trực tiếp vào view ở cấp Order ID rồi SUM giá trị LOD, doanh thu khách hàng có thể bị cộng lặp theo số đơn.

Khi cần tổng doanh thu toàn bộ khách hàng từ trường LOD này, phải chọn phép tổng hợp và độ hạt phù hợp, chẳng hạn một mark cho mỗi Customer ID rồi mới cộng. Cách an toàn hơn cho nhiều KPI tổng doanh thu là dùng SUM([Sales]) ở đúng độ hạt giao dịch, không thay bằng tổng của customer-level LOD nếu chưa kiểm soát việc lặp.

## 11. Những tình huống cần quyết định trước

### 11.1. Khách hàng có nhiều đơn cùng ngày

FIXED MIN(Order Date) trả về ngày đầu tiên. Nếu nhiều đơn Completed cùng ngày, Is First Purchase Date đánh dấu tất cả đơn đó. Để chọn một đơn duy nhất, cần timestamp chi tiết và một khóa phụ để xử lý trường hợp timestamp bằng nhau.

### 11.2. Customer ID bị NULL

Nếu Customer ID là NULL, các dòng NULL có thể được nhóm chung vào một nhóm FIXED. Điều này có thể tạo ra một “khách hàng” giả với ngày mua đầu tiên của tất cả dòng không có mã khách hàng.

Có thể loại các dòng không có Customer ID ngay trong biểu thức:

~~~tableau
{ FIXED [Customer ID] :
    MIN(
        IF NOT ISNULL([Customer ID])
            AND [Order Status] = "Completed"
        THEN [Order Date]
        END
    )
}
~~~

Tuy nhiên, cần theo dõi số giao dịch thiếu Customer ID như một lỗi chất lượng dữ liệu riêng thay vì âm thầm bỏ qua.

### 11.3. Khách hàng đổi mã hoặc hợp nhất hồ sơ

FIXED theo Customer ID chỉ đúng nếu mã khách hàng ổn định. Nếu hệ thống hợp nhất hai hồ sơ hoặc thay mã, lịch sử có thể bị chia thành nhiều khách hàng. Hãy dùng khóa khách hàng chuẩn (surrogate/canonical customer key) đã được xử lý ở tầng dữ liệu.

### 11.4. Lịch sử không đầy đủ

Nếu nguồn chỉ giữ 12 tháng giao dịch, FIXED chỉ tìm được ngày đầu tiên trong 12 tháng đó. Không nên đặt tên kết quả là “ngày mua đầu tiên trọn đời” nếu lịch sử bị cắt.

Ghi rõ phạm vi dữ liệu, ví dụ **First Purchase Date in Available History**, hoặc bổ sung lịch sử đầy đủ trước khi công bố cohort lifetime.

### 11.5. Bộ lọc người dùng và bảo mật hàng

Không dùng dimension filter trên worksheet như ranh giới bảo mật. FIXED được tính trước dimension filters, nên một phép tính có thể phản ánh dữ liệu rộng hơn phần dòng mà người xem đang nhìn thấy.

Nếu workbook dùng user filter hoặc filter theo người dùng để giới hạn dữ liệu:

- Xác định chính xác lớp bảo mật đang áp dụng và vị trí của nó trong thứ tự xử lý.
- Ưu tiên kiểm soát truy cập ở nguồn dữ liệu hoặc data source policy được quản trị.
- Không giả định một filter hiển thị trên worksheet tự động giới hạn mọi FIXED LOD.
- Kiểm thử bằng tài khoản/role thực tế để xác nhận cả chi tiết và giá trị LOD không tiết lộ dữ liệu ngoài phạm vi được phép.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng MIN(Order Date) theo view hiện tại | Kết quả thay đổi theo dimension đang hiển thị. | Dùng FIXED Customer ID. |
| Quên loại đơn Cancelled | Ngày hủy sớm có thể bị coi là lần mua đầu tiên. | Đặt điều kiện trạng thái trong biểu thức FIXED. |
| Nghĩ dimension filter tự động tác động FIXED | Ngày đầu tiên không đổi dù dòng cũ bị ẩn. | Kiểm tra thứ tự filter; dùng context khi đúng ý nghĩa. |
| Đưa mọi filter vào context | Tập dữ liệu của FIXED thay đổi ngoài dự kiến. | Chỉ dùng context cho bộ lọc cần giới hạn universe của phép tính. |
| Extract/data source filter loại lịch sử | Ngày đầu tiên bị muộn hoặc NULL. | Bảo đảm nguồn có đủ lịch sử. |
| FIXED chỉ theo Customer ID trong KPI theo category | Ngày đầu tiên của toàn doanh nghiệp được dùng cho từng category. | Dùng FIXED Customer ID, Category nếu KPI là first purchase theo category. |
| SUM ngày mua đầu tiên | Phép tổng hợp ngày không có ý nghĩa. | Dùng MIN/ATTR hoặc dimension ngày. |
| SUM customer-level LOD trên từng đơn | Doanh thu khách hàng bị cộng lặp. | Kiểm soát độ hạt mark và phép tổng hợp. |
| Đếm dòng thay vì khách hàng | Khách hàng có nhiều đơn bị đếm nhiều lần. | Dùng COUNTD(Customer ID). |
| Dùng ngày thay cho timestamp để tìm đúng đơn đầu tiên | Nhiều đơn cùng ngày cùng được đánh dấu. | Dùng timestamp và khóa phụ nếu cần chọn duy nhất một đơn. |
| Customer ID không ổn định hoặc NULL | Lịch sử khách hàng bị chia hoặc gộp sai. | Chuẩn hóa khóa khách hàng ở nguồn và kiểm tra NULL. |

## 13. Bài thực hành có đáp án

Một cửa hàng có các giao dịch:

| Order ID | Customer ID | Order Date | Category | Order Status | Sales |
|---|---|---|---|---|---:|
| A01 | C10 | 02/01/2025 | A | Completed | 100.000 |
| A02 | C10 | 15/01/2025 | B | Completed | 150.000 |
| A03 | C10 | 03/02/2025 | A | Completed | 200.000 |
| A04 | C20 | 10/01/2025 | A | Completed | 120.000 |
| A05 | C20 | 05/02/2025 | B | Completed | 180.000 |
| A06 | C30 | 20/02/2025 | B | Cancelled | 50.000 |
| A07 | C30 | 25/02/2025 | A | Completed | 90.000 |

Định nghĩa ngày mua đầu tiên là ngày sớm nhất có đơn Completed. Order Date có kiểu Date và Customer ID là khóa khách hàng ổn định.

### Yêu cầu

1. Viết FIXED LOD để tìm ngày mua đầu tiên hợp lệ theo Customer ID.
2. Tính kết quả cho C10, C20 và C30.
3. Tạo First Purchase Month.
4. Nếu đặt dimension filter Order Date chỉ hiển thị tháng 2, ngày mua đầu tiên của C10 có thay đổi không?
5. Nếu chuyển filter tháng 2 thành context filter, kết quả của C10 và C20 thay đổi thế nào?
6. Nếu lọc Category = B bằng dimension filter, C10 có được xem là khách hàng mới của Category B không?
7. Viết FIXED để tính ngày mua đầu tiên theo từng Customer ID và Category.
8. Vì sao không nên SUM một customer-level LOD khi view đang ở cấp Order ID?

### Đáp án tự đối chiếu

**1. FIXED LOD:**

~~~tableau
{ FIXED [Customer ID] :
    MIN(
        IF [Order Status] = "Completed"
        THEN [Order Date]
        END
    )
}
~~~

**2. Ngày mua đầu tiên:**

| Customer ID | First Completed Purchase Date |
|---|---|
| C10 | 02/01/2025 |
| C20 | 10/01/2025 |
| C30 | 25/02/2025 |

Đơn A06 bị hủy nên không được tính.

**3. First Purchase Month:**

~~~tableau
DATETRUNC('month', [First Completed Purchase Date])
~~~

**4. Dimension filter tháng 2:** Không thay đổi ngày mua đầu tiên. C10 vẫn là 02/01/2025 và C20 vẫn là 10/01/2025; filter chỉ ẩn các dòng tháng 1 khỏi view.

**5. Context filter tháng 2:** FIXED chỉ tính trong các dòng tháng 2. C10 có ngày đầu trong phạm vi là 03/02/2025; C20 là 05/02/2025; C30 là 25/02/2025.

**6. Category B dimension filter:** C10 không phải khách hàng mới của doanh nghiệp trong Category B vì ngày mua đầu tiên toàn doanh nghiệp vẫn là 02/01/2025. Nếu câu hỏi là lần mua Category B đầu tiên, phải đổi định nghĩa KPI.

**7. FIXED theo khách hàng và category:**

~~~tableau
{ FIXED [Customer ID], [Category] :
    MIN(
        IF [Order Status] = "Completed"
        THEN [Order Date]
        END
    )
}
~~~

**8. Không SUM customer-level LOD:** Giá trị doanh thu ở cấp khách hàng được lặp trên từng dòng đơn. SUM tại cấp Order ID sẽ cộng lại cùng một giá trị nhiều lần. Cần tổng hợp ở đúng cấp khách hàng hoặc dùng phép tính doanh thu ở độ hạt giao dịch.

## 14. Checklist trước khi công bố ngày mua đầu tiên

- [ ] Customer ID là khóa khách hàng ổn định và không bị NULL ngoài dự kiến.
- [ ] Định nghĩa giao dịch mua hợp lệ đã thống nhất.
- [ ] Công thức FIXED dùng đúng dimension xác định độ hạt.
- [ ] MIN được áp dụng trên ngày hoặc timestamp phù hợp với KPI.
- [ ] Đơn hủy, nháp hoặc chưa thanh toán được xử lý đúng.
- [ ] Đã xác nhận lịch sử nguồn đủ dài cho khái niệm lifetime first purchase.
- [ ] Đã kiểm tra thứ tự filter và phân biệt dimension với context filter.
- [ ] Đã xác nhận extract/data source filters không loại mất lịch sử cần thiết.
- [ ] Đã kiểm tra tác động của Category hoặc các dimension filter khác.
- [ ] First Purchase Month được tạo từ ngày đầu tiên đã xác minh.
- [ ] Dùng COUNTD để đếm khách hàng, không đếm số dòng giao dịch.
- [ ] Không SUM trường ngày hoặc customer-level LOD bị lặp theo đơn.
- [ ] Đã kiểm tra khách hàng có nhiều đơn cùng ngày đầu tiên.
- [ ] Đã đối soát một số Customer ID với dữ liệu nguồn.
- [ ] Đã thử worksheet với các filter đại diện cho hành vi người dùng.

**Kết luận:** FIXED cho phép tìm ngày mua đầu tiên ở cấp khách hàng, độc lập với dimension đang hiển thị trong worksheet. Tuy nhiên, kết quả chịu ảnh hưởng của extract, data source và context filters vì chúng được áp dụng trước FIXED; dimension filters thông thường được áp dụng sau nên chỉ ẩn dòng khỏi view mà không viết lại ngày đầu tiên. Hãy chọn loại filter theo đúng câu hỏi nghiệp vụ, xác định giao dịch hợp lệ và kiểm tra độ hạt trước khi dùng kết quả cho cohort hoặc KPI khách hàng mới.
