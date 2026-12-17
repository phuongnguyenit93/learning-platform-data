# Tính tỷ trọng trong từng khu vực và trên toàn bộ bảng

Khi xem doanh thu theo khu vực và nhóm sản phẩm, người quản lý thường cần trả lời hai câu hỏi:

- Trong mỗi khu vực, nhóm sản phẩm đóng góp bao nhiêu phần trăm doanh thu của khu vực đó?
- Mỗi ô khu vực × nhóm sản phẩm đóng góp bao nhiêu phần trăm vào tổng doanh thu của toàn bộ bảng?

Cả hai đều là Percent of Total, nhưng mẫu số khác nhau. Với tỷ trọng trong khu vực, mẫu số là tổng doanh thu của từng khu vực. Với tỷ trọng toàn bảng, mẫu số là tổng doanh thu của tất cả các ô đang tham gia phép tính.

Trong Tableau, Table Calculation có thể tính tỷ lệ trên các mark đang hiển thị trong view. Kết quả phụ thuộc vào **Compute Using**: dimension nào được dùng để tính dọc theo (addressing) và dimension nào làm điểm bắt đầu lại phép tính (partitioning). Nếu chọn sai hướng tính, tỷ lệ có thể bị chia theo một nhóm không đúng với câu hỏi.

Bài này dùng một crosstab có Region ở Rows và Category ở Columns. Ta tạo hai phép tính cùng công thức SUM([Sales]) / WINDOW_SUM(SUM([Sales])), sau đó thay đổi Compute Using để tính tỷ trọng trong từng Region và tỷ trọng trên toàn bảng. Phần cuối hướng dẫn kiểm tra filter, tổng, thứ tự hiển thị và trường hợp mẫu số bằng 0.

Trong module **BUSINESS_INTELLIGENCE**, tỷ trọng là một cách chuẩn hóa chỉ số để so sánh cơ cấu doanh thu giữa các khu vực có quy mô khác nhau. Người thiết kế báo cáo cần nêu rõ mẫu số và phạm vi tính để người xem không nhầm tỷ trọng nội bộ khu vực với đóng góp vào tổng công ty.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tỷ trọng trong từng khu vực và tỷ trọng trên toàn bộ bảng.
2. Giải thích Table Calculation và Quick Table Calculation Percent of Total.
3. Hiểu addressing, partitioning và Compute Using.
4. Tạo crosstab Region × Category trong Tableau.
5. Dùng WINDOW_SUM để tính tổng trong một partition.
6. Cấu hình Specific Dimensions cho tỷ trọng theo từng khu vực.
7. Cấu hình phép tính trên toàn bộ bảng mà không chia lại theo Region.
8. Kiểm tra kết quả bằng phép tính độc lập.
9. Hiểu tác động của filter, dimension bổ sung và tổng cộng.
10. Xử lý mẫu số bằng 0 và các mark không có dữ liệu.
11. Chọn cách hiển thị phù hợp với câu hỏi kinh doanh.

## 1. Hai câu hỏi về tỷ trọng

### 1.1. Tỷ trọng trong từng khu vực

Tỷ trọng trong khu vực trả lời: trong tổng doanh thu của một Region, mỗi Category đóng góp bao nhiêu?

Công thức:

**Regional Share = Sales của Category trong Region / Tổng Sales của Region**

Mỗi Region có mẫu số riêng. Tổng tỷ trọng các Category trong một Region bằng 100% nếu tất cả Category của khu vực đó đều được đưa vào phép tính và không có giá trị bị loại khỏi partition.

### 1.2. Tỷ trọng trên toàn bộ bảng

Tỷ trọng toàn bảng trả lời: một ô Region × Category đóng góp bao nhiêu vào tổng Sales của tất cả Region và Category?

Công thức:

**Overall Share = Sales của một ô Region × Category / Tổng Sales của toàn bộ bảng**

Mọi ô dùng chung một mẫu số. Tổng tỷ trọng của tất cả ô chi tiết bằng 100% nếu bảng chứa đầy đủ các mark thuộc phạm vi đang tính.

### 1.3. Ví dụ khác nhau về mẫu số

Giả sử một khu vực có doanh thu 250.000 VND và một Category trong khu vực đó đạt 120.000 VND:

- Tỷ trọng trong khu vực = 120.000 / 250.000 = 48%.
- Nếu tổng toàn bảng là 700.000 VND, tỷ trọng toàn bảng = 120.000 / 700.000 ≈ 17,14%.

Cùng tử số nhưng hai câu hỏi sử dụng hai mẫu số khác nhau. Vì vậy, cần đặt tên measure hoặc tiêu đề rõ như “% trong khu vực” và “% tổng công ty”.

## 2. Chuẩn bị dữ liệu và crosstab

### 2.1. Dữ liệu bán hàng mẫu

Tạo một nguồn dữ liệu có ba trường Region, Category và Sales:

| Region | Category | Sales |
|---|---|---:|
| Miền Bắc | Thiết bị | 120.000 |
| Miền Bắc | Phụ kiện | 80.000 |
| Miền Bắc | Văn phòng phẩm | 50.000 |
| Miền Nam | Thiết bị | 90.000 |
| Miền Nam | Phụ kiện | 110.000 |
| Miền Nam | Văn phòng phẩm | 50.000 |
| Miền Trung | Thiết bị | 60.000 |
| Miền Trung | Phụ kiện | 40.000 |
| Miền Trung | Văn phòng phẩm | 100.000 |

Tổng theo Region:

| Region | Tổng Sales |
|---|---:|
| Miền Bắc | 250.000 |
| Miền Nam | 250.000 |
| Miền Trung | 200.000 |
| **Tổng toàn bảng** | **700.000** |

Tổng theo Category:

| Category | Tổng Sales |
|---|---:|
| Thiết bị | 270.000 |
| Phụ kiện | 230.000 |
| Văn phòng phẩm | 200.000 |
| **Tổng toàn bảng** | **700.000** |

### 2.2. Tạo worksheet dạng crosstab

Trong Tableau:

1. Mở worksheet mới.
2. Kéo Region vào Rows.
3. Kéo Category vào Columns.
4. Kéo Sales vào Text trên Marks card.
5. Đảm bảo phép tổng hợp là SUM(Sales).
6. Chọn Show Me → Text Table nếu cần tạo bảng nhanh.
7. Định dạng Sales theo đơn vị tiền tệ phù hợp.

Cấu trúc view:

| Region \ Category | Thiết bị | Phụ kiện | Văn phòng phẩm |
|---|---:|---:|---:|
| Miền Bắc | 120.000 | 80.000 | 50.000 |
| Miền Nam | 90.000 | 110.000 | 50.000 |
| Miền Trung | 60.000 | 40.000 | 100.000 |

Đây là các mark chi tiết mà Table Calculation sẽ dùng. Mỗi ô đại diện cho một tổ hợp Region × Category trong filter context hiện tại.

### 2.3. Kiểm tra grain và dữ liệu

Nếu nguồn dữ liệu có nhiều dòng giao dịch cho cùng Region và Category, Tableau sẽ tổng hợp thành một mark theo SUM(Sales). Điều này phù hợp với bài thực hành.

Trước khi tính tỷ trọng, kiểm tra:
- Sales là kiểu số.
- Region và Category không bị NULL ngoài dự kiến.
- Không có bản ghi bị nhân do join.
- Tổng Sales trong crosstab bằng tổng đối soát từ nguồn.
- Mỗi tổ hợp Region × Category chỉ xuất hiện một mark trong view.

Table Calculation hoạt động trên các mark của view sau khi dữ liệu được tổng hợp, không trực tiếp chạy trên từng dòng nguồn theo cách người học có thể nhầm lẫn.

## 3. Table Calculation và Percent of Total

### 3.1. Table Calculation là gì?

Table Calculation là phép tính được Tableau thực hiện trên kết quả đã tổng hợp trong view. Nó có thể tính:
- Tỷ trọng trong tổng.
- Running total.
- Difference.
- Percent difference.
- Rank.
- Moving average.
- Các phép tính cửa sổ khác.

Khác với phép tổng hợp dữ liệu ở nguồn, Table Calculation phụ thuộc các mark và cấu trúc hàng/cột đang hiển thị.

### 3.2. Quick Table Calculation: Percent of Total

Tableau cung cấp Quick Table Calculation để áp dụng nhanh các mẫu tính phổ biến.

Để tạo:
1. Nhấp phải pill SUM(Sales) trên Marks card hoặc trong view.
2. Chọn Quick Table Calculation.
3. Chọn Percent of Total.
4. Kiểm tra kết quả và định dạng Percentage.

Tableau sẽ tạo một table calculation dựa trên cấu trúc view hiện tại. Kết quả ban đầu có thể không đúng câu hỏi nghiệp vụ nếu Compute Using đang theo hướng mặc định khác với mong muốn.

### 3.3. Edit Table Calculation

Sau khi chọn Percent of Total:

1. Mở menu của pill có table calculation.
2. Chọn Edit Table Calculation.
3. Xem mục Compute Using.
4. Chọn Table (Across), Table (Down), Pane hoặc Specific Dimensions tùy bố cục.
5. Kiểm tra lại partition và addressing.
6. Đối chiếu tổng tỷ trọng với mẫu số dự kiến.

Tên và vị trí các tùy chọn có thể khác đôi chút theo phiên bản Tableau. Luôn xác nhận các dimension được dùng để tính trong worksheet cụ thể.

### 3.4. Công thức tổng quát

Percent of Total có thể được hiểu bằng công thức:

**Giá trị hiện tại / Tổng các giá trị trong partition**

Với Sales:

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

WINDOW_SUM cộng các giá trị tổng hợp trong cửa sổ tính toán của partition. Partition và hướng tính được xác định bởi Compute Using.

Công thức giống nhau có thể tạo ra tỷ trọng theo Region hoặc tỷ trọng toàn bảng tùy cách cấu hình Compute Using.

## 4. Hiểu addressing và partitioning

### 4.1. Addressing — chiều tính

Addressing là dimension mà Table Calculation di chuyển qua để tính toán.

Trong crosstab:
- Region nằm trên Rows.
- Category nằm trên Columns.

Nếu chỉ chọn Category làm addressing, phép tính di chuyển qua các Category trong mỗi Region.

### 4.2. Partitioning — phạm vi khởi động lại

Partitioning là nhóm mà phép tính được bắt đầu lại. Những dimension không được chọn làm addressing thường tạo ranh giới partition.

Ví dụ:
- Category được chọn làm addressing.
- Region không được chọn.

Khi đó, mỗi Region là một partition riêng. WINDOW_SUM cộng Sales của các Category trong cùng Region rồi phép tính bắt đầu lại ở Region tiếp theo.

### 4.3. Specific Dimensions

Trong Edit Table Calculation → Specific Dimensions:
- Dimension được đánh dấu là addressing.
- Dimension không được đánh dấu là partitioning.

Với view Region trên Rows và Category trên Columns:

| Mục tiêu | Region | Category | Phạm vi tính |
|---|---|---|---|
| Tỷ trọng trong Region | Không chọn | Chọn | Mỗi Region là một partition |
| Tỷ trọng toàn bảng | Chọn | Chọn | Cả bảng là một partition |

Nếu view có thêm dimension trên Detail, Color, Shape hoặc Pages, dimension đó cũng có thể ảnh hưởng cấu trúc mark và partition. Kiểm tra toàn bộ dimensions đang tham gia view, không chỉ hai trường nhìn thấy trong header.

### 4.4. Table Across và Table Down

Với Region ở Rows và Category ở Columns:
- Table (Across) thường tính ngang qua Category trong từng hàng Region.
- Table (Down) thường tính dọc qua Region trong từng cột Category.
- Table (Across then Down) đi qua các ô theo chiều ngang rồi chiều dọc trong phạm vi bảng.
- Pane (Across/Down) tính trong từng pane được tạo bởi cấu trúc view.

Các lựa chọn này phụ thuộc vị trí trường trong Rows, Columns và pane. Nếu bố cục thay đổi, hướng tính cũng có thể thay đổi. Specific Dimensions thường dễ kiểm soát hơn khi cần xác định chính xác dimension nào là addressing và dimension nào là partitioning.

## 5. Tính tỷ trọng trong từng khu vực

### 5.1. Mục tiêu

Mỗi hàng Region phải cộng thành 100%:

- Miền Bắc: 48% + 32% + 20% = 100%.
- Miền Nam: 36% + 44% + 20% = 100%.
- Miền Trung: 30% + 20% + 50% = 100%.

### 5.2. Dùng Quick Table Calculation

Trên crosstab:
1. Nhấp phải SUM(Sales).
2. Chọn Quick Table Calculation → Percent of Total.
3. Mở Edit Table Calculation.
4. Chọn Specific Dimensions.
5. Đánh dấu Category.
6. Bỏ đánh dấu Region.
7. Xác nhận mỗi hàng Region là một partition riêng.

Nếu chỉ có hai dimensions Region và Category trong view, có thể chọn Table (Across) để tính ngang từng hàng. Tuy nhiên, Specific Dimensions giúp thể hiện rõ hơn ý định khi worksheet có thêm dimensions.

### 5.3. Dùng calculated field

Tạo calculated field tên Regional Share:

~~~tableau
IF WINDOW_SUM(SUM([Sales])) = 0 THEN
    NULL
ELSE
    SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
END
~~~

Đưa Regional Share vào Text thay cho SUM(Sales). Trong Edit Table Calculation:
- Compute Using: Specific Dimensions.
- Category: chọn.
- Region: bỏ chọn.

Đặt Number Format là Percentage với 1 hoặc 2 chữ số thập phân.

### 5.4. Kết quả mong đợi

| Region | Thiết bị | Phụ kiện | Văn phòng phẩm | Tổng hàng |
|---|---:|---:|---:|---:|
| Miền Bắc | 48,00% | 32,00% | 20,00% | 100,00% |
| Miền Nam | 36,00% | 44,00% | 20,00% | 100,00% |
| Miền Trung | 30,00% | 20,00% | 50,00% | 100,00% |

Mẫu số được tính riêng cho từng hàng. Ví dụ, Thiết bị tại Miền Bắc là 120.000 / 250.000 = 48%.

### 5.5. Diễn giải nghiệp vụ

Tỷ trọng trong khu vực giúp so sánh cơ cấu sản phẩm giữa các Region có tổng doanh thu khác nhau. Miền Bắc có tỷ trọng Thiết bị 48%, còn Miền Trung là 30%.

Không thể kết luận Miền Bắc có doanh thu Thiết bị lớn hơn chỉ từ tỷ trọng. Cần xem cả doanh thu tuyệt đối: Miền Bắc 120.000, Miền Trung 60.000. Tỷ trọng mô tả cơ cấu, không thay thế giá trị tuyệt đối.

## 6. Tính tỷ trọng trên toàn bộ bảng

### 6.1. Mục tiêu

Mỗi ô chia cho tổng Sales của tất cả Region và Category:

**Overall Share = Sales tại ô / 700.000**

Tổng tất cả chín ô chi tiết phải bằng 100%.

### 6.2. Cấu hình Compute Using

Có thể tạo một calculated field Overall Share với cùng biểu thức:

~~~tableau
IF WINDOW_SUM(SUM([Sales])) = 0 THEN
    NULL
ELSE
    SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
END
~~~

Trong Edit Table Calculation → Specific Dimensions:
- Đánh dấu Region.
- Đánh dấu Category.
- Không để một trong hai dimension này làm partitioning.
- Kiểm tra không có dimension phụ ngoài ý muốn chia bảng thành nhiều partition.

Với hai dimensions chính, cả Region và Category đều là addressing, nên WINDOW_SUM dùng tổng của toàn bộ các ô trong bảng.

Có thể dùng Table (Across then Down) cho crosstab đơn giản này, nhưng nên kiểm tra lại nếu có thêm dimension hoặc thay đổi bố cục. Specific Dimensions cho biết rõ cả hai chiều đều tham gia phép tính.

### 6.3. Kết quả mong đợi

| Region | Thiết bị | Phụ kiện | Văn phòng phẩm |
|---|---:|---:|---:|
| Miền Bắc | 17,14% | 11,43% | 7,14% |
| Miền Nam | 12,86% | 15,71% | 7,14% |
| Miền Trung | 8,57% | 5,71% | 14,29% |
| **Tổng các ô chi tiết** | | | **100,00%** |

Ví dụ:
- Miền Bắc × Thiết bị = 120.000 / 700.000 ≈ 17,14%.
- Miền Nam × Phụ kiện = 110.000 / 700.000 ≈ 15,71%.
- Miền Trung × Văn phòng phẩm = 100.000 / 700.000 ≈ 14,29%.

### 6.4. Tỷ trọng theo hàng và theo cột

Với tỷ trọng toàn bảng, có thể cộng các ô theo hàng để biết mỗi Region đóng góp bao nhiêu vào tổng công ty:

- Miền Bắc: 250.000 / 700.000 ≈ 35,71%.
- Miền Nam: 250.000 / 700.000 ≈ 35,71%.
- Miền Trung: 200.000 / 700.000 ≈ 28,57%.

Theo Category:
- Thiết bị: 270.000 / 700.000 ≈ 38,57%.
- Phụ kiện: 230.000 / 700.000 ≈ 32,86%.
- Văn phòng phẩm: 200.000 / 700.000 ≈ 28,57%.

Các tỷ lệ này là tổng những ô chi tiết theo hàng hoặc cột. Nếu Tableau hiển thị Grand Total cho table calculation, hãy kiểm tra cách total được tính trong phiên bản và cấu hình hiện tại; không mặc định total của table calculation luôn là phép cộng trực tiếp các tỷ lệ đã hiển thị.

## 7. So sánh hai cách tính

### 7.1. Bảng kết quả cạnh nhau

| Region | Category | Sales | % trong Region | % toàn bảng |
|---|---|---:|---:|---:|
| Miền Bắc | Thiết bị | 120.000 | 48,00% | 17,14% |
| Miền Bắc | Phụ kiện | 80.000 | 32,00% | 11,43% |
| Miền Bắc | Văn phòng phẩm | 50.000 | 20,00% | 7,14% |
| Miền Nam | Thiết bị | 90.000 | 36,00% | 12,86% |
| Miền Nam | Phụ kiện | 110.000 | 44,00% | 15,71% |
| Miền Nam | Văn phòng phẩm | 50.000 | 20,00% | 7,14% |
| Miền Trung | Thiết bị | 60.000 | 30,00% | 8,57% |
| Miền Trung | Phụ kiện | 40.000 | 20,00% | 5,71% |
| Miền Trung | Văn phòng phẩm | 100.000 | 50,00% | 14,29% |

### 7.2. Cùng một ô, hai mẫu số

Với Miền Bắc × Thiết bị:
- Regional Share = 120.000 / 250.000 = 48%.
- Overall Share = 120.000 / 700.000 ≈ 17,14%.

Tỷ trọng trong Region cho biết cơ cấu nội bộ Miền Bắc. Tỷ trọng toàn bảng cho biết đóng góp của ô đó vào tổng doanh thu chung.

### 7.3. Cách đặt tên và tiêu đề

Dùng tên rõ:
- % trong khu vực.
- % tổng doanh thu.
- Regional Share.
- Overall Share.

Không chỉ đặt tên chung là % of Total nếu dashboard trình bày cả hai phép tính cùng lúc. Người xem phải biết mẫu số đang là tổng của Region hay tổng toàn bảng.

## 8. Tác động của Filter và cấu trúc View

### 8.1. Filter thay đổi mẫu số

Table Calculation thường tính trên các mark còn lại trong view sau khi các dimension filter đã tác động.

Ví dụ, nếu lọc Category chỉ còn Thiết bị và Phụ kiện:
- Regional Share sẽ chia cho tổng hai Category còn lại trong từng Region.
- Overall Share sẽ chia cho tổng của tất cả ô còn lại trên toàn bảng.

Tỷ trọng có thể thay đổi dù Sales của một ô không đổi, vì mẫu số đã thay đổi.

### 8.2. Filter theo Region

Nếu lọc chỉ còn Miền Bắc và Miền Nam:
- Tỷ trọng trong từng Region vẫn dùng tổng riêng của mỗi Region.
- Tỷ trọng toàn bảng dùng tổng doanh thu của hai Region đang hiển thị, không còn bao gồm Miền Trung.

Nếu mục tiêu là giữ mẫu số toàn công ty bất kể filter Region, cần cân nhắc một cách tính khác như FIXED LOD hoặc một measure tổng được thiết kế riêng. Table Calculation Percent of Total trên các mark đang hiển thị không tự giữ lại các Region đã bị filter bỏ.

### 8.3. Dimension bổ sung có thể chia partition

Nếu thêm Channel vào Color hoặc Detail, Tableau có thể tạo thêm mark và làm thay đổi cấu trúc addressing/partitioning.

Ví dụ, nếu Channel không được chọn làm addressing, nó có thể tạo partition riêng. Khi đó tỷ trọng toàn bảng có thể trở thành tỷ trọng trong từng Channel thay vì tổng toàn bộ Region × Category × Channel.

Sau khi thêm dimension:
1. Mở Edit Table Calculation.
2. Xem Specific Dimensions.
3. Kiểm tra tất cả dimensions trên view.
4. Xác định dimension nào phải tham gia addressing.
5. Xác nhận partition đúng với mẫu số nghiệp vụ.

### 8.4. Sort không thay mẫu số nhưng có thể ảnh hưởng hướng tính

Với WINDOW_SUM trên toàn partition, thứ tự mark không thay đổi tổng. Tuy nhiên, sort và hướng tính có thể ảnh hưởng các table calculation khác như running total, difference hoặc rank.

Với Percent of Total, tập mark trong partition và ranh giới partition quan trọng hơn thứ tự cộng. Vẫn cần kiểm tra Compute Using sau khi đổi layout.

### 8.5. Table Calculation Filter và Dimension Filter

Dimension filter thường loại mark trước khi table calculation được thực hiện, vì vậy nó có thể làm thay đổi mẫu số.

Table calculation filter được áp dụng sau khi table calculation được tính. Nó có thể ẩn mark mà không nhất thiết làm thay đổi mẫu số đã dùng trong phép tính.

Nếu cần hiển thị Top N nhưng tỷ trọng vẫn dựa trên toàn bộ tập dữ liệu trước khi ẩn các mark còn lại, cần kiểm tra thứ tự xử lý và chọn đúng loại filter. Không giả định mọi filter có cùng tác động.

## 9. Tổng cộng, NULL và mẫu số bằng 0

### 9.1. Grand Total của table calculation

Grand Total của table calculation có thể được Tableau tính lại theo ngữ cảnh tổng thay vì cộng trực tiếp các tỷ lệ đang hiển thị.

Ví dụ:
- Tổng tỷ trọng toàn bảng của chín ô chi tiết phải là 100%.
- Tỷ trọng trong Region là 100% cho mỗi Region.
- Không cộng các hàng 100% của Regional Share rồi gọi kết quả đó là 300% tỷ trọng toàn công ty.

Nếu cần hiển thị tổng:
- Đối chiếu với tổng Sales gốc.
- Kiểm tra cách Tableau tính total cho table calculation.
- Tạo một view hoặc measure riêng nếu total cần một định nghĩa nghiệp vụ cụ thể.
- Không hiển thị total gây hiểu nhầm.

### 9.2. Mẫu số bằng 0

Nếu toàn bộ Sales trong một partition bằng 0, phép chia không xác định. Calculated field ở bài dùng:

~~~tableau
IF WINDOW_SUM(SUM([Sales])) = 0 THEN
    NULL
ELSE
    SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
END
~~~

Kết quả là NULL khi mẫu số bằng 0. Không thay bằng 0% nếu doanh nghiệp chưa định nghĩa trường hợp này là tỷ trọng bằng không.

### 9.3. NULL trong Sales

Nếu Sales là NULL:
- Mark có thể hiển thị NULL tùy aggregation và view.
- WINDOW_SUM có thể bỏ qua giá trị NULL trong phép cộng.
- Cần xác định NULL nghĩa là thiếu dữ liệu hay không phát sinh doanh thu.

Không tự chuyển NULL thành 0 trước khi hiểu nguồn. Nếu NULL đại diện dữ liệu chưa nạp, báo cáo tỷ trọng có thể sai vì mẫu số không đầy đủ.

### 9.4. Category không có mark

Nếu một Category không xuất hiện trong một Region, crosstab có thể không tạo mark cho tổ hợp đó. Nếu cần hiển thị đủ mọi tổ hợp, phải xem xét domain completion, scaffold hoặc dimension đầy đủ.

Việc hiển thị một ô trống không tự có nghĩa Sales = 0. Hãy phân biệt không có mark, NULL và giá trị 0.

## 10. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng Table (Across) khi Category không nằm trên Columns | Tính theo hướng sai | Dùng Specific Dimensions và kiểm tra layout |
| Để Region và Category đều là partition khi tính toàn bảng | Mỗi ô có thể thành partition riêng, tỷ lệ sai | Chọn cả hai làm addressing |
| Chọn cả Region và Category làm addressing khi cần tỷ trọng trong Region | Mẫu số trở thành toàn bảng | Chỉ chọn Category, để Region làm partition |
| Chọn chỉ Region khi cần tỷ trọng theo Category | Mẫu số theo cột, không theo hàng | Kiểm tra dimension addressing |
| Dùng chung tên % of Total cho hai kết quả | Người xem không biết mẫu số | Đặt tên Regional Share và Overall Share |
| Lọc Region nhưng kỳ vọng mẫu số toàn công ty | Mẫu số giảm theo các Region còn lại | Dùng logic giữ tổng riêng nếu yêu cầu nghiệp vụ cần |
| Thêm Channel nhưng không kiểm Compute Using | Partition bị chia ngoài ý muốn | Cập nhật Specific Dimensions |
| Nhầm NULL với 0 | Sai ý nghĩa tỷ trọng | Xác định quy tắc dữ liệu và mẫu số |
| Ép mẫu số 0 thành 0% | Che giấu phép chia không xác định | Trả NULL hoặc nhãn theo định nghĩa nghiệp vụ |
| Cộng các tỷ lệ của từng Region | Tổng vượt 100% | Phân biệt Regional Share và Overall Share |
| Tin Grand Total tự động luôn đúng | Total có thể được tính lại khác dự kiến | Đối soát và định nghĩa total riêng |
| Dùng Table Calculation như phép tổng hợp ở nguồn | Hiểu sai thứ tự xử lý | Nhớ phép tính chạy trên mark đã tổng hợp trong view |

## 11. Tình huống thực hành: dashboard cơ cấu doanh thu

Một giám đốc kinh doanh muốn xem hai trang:

**Trang A — Cơ cấu từng khu vực**
- Rows: Region.
- Columns: Category.
- Text: Regional Share.
- Mỗi hàng phải cộng thành 100%.

**Trang B — Đóng góp vào doanh thu chung**
- Rows: Region.
- Columns: Category.
- Text: Overall Share.
- Tổng chín ô chi tiết phải bằng 100%.

Khi người dùng lọc Category = Thiết bị và Phụ kiện:
- Trang A tính lại cơ cấu trong từng Region theo hai nhóm còn lại.
- Trang B tính lại tỷ trọng trên tổng của tất cả ô thuộc hai Category đang hiển thị.

Nếu người dùng lọc chỉ còn Miền Bắc:
- Trang A vẫn cho cơ cấu Category trong Miền Bắc.
- Trang B cho biết đóng góp của các Category Miền Bắc vào tổng doanh thu của phạm vi đang lọc, lúc này chỉ còn Miền Bắc.

Nếu nghiệp vụ yêu cầu Trang B vẫn dùng tổng toàn công ty kể cả khi lọc một Region, cần thiết kế một phép tính khác giữ mẫu số toàn công ty. Hãy ghi rõ hành vi filter trong hướng dẫn dashboard.

## 12. Bài tập thực hành

Dùng chín dòng dữ liệu ở mục 2. Tạo crosstab với Region trên Rows, Category trên Columns và SUM(Sales) trên Text.

**Câu 1.** Giải thích sự khác nhau giữa tỷ trọng trong từng khu vực và tỷ trọng trên toàn bộ bảng.

**Câu 2.** Tính tổng Sales của từng Region và tổng Sales toàn bảng.

**Câu 3.** Tính Regional Share của Miền Bắc × Thiết bị. Mẫu số là bao nhiêu?

**Câu 4.** Tính Overall Share của Miền Bắc × Thiết bị. Mẫu số là bao nhiêu?

**Câu 5.** Tạo Quick Table Calculation Percent of Total và mở Edit Table Calculation.

**Câu 6.** Với Region trên Rows và Category trên Columns, cấu hình Specific Dimensions thế nào để mỗi hàng Region cộng thành 100%?

**Câu 7.** Cấu hình Specific Dimensions thế nào để toàn bộ chín ô chi tiết cộng thành 100%?

**Câu 8.** Viết calculated field dùng WINDOW_SUM để tính tỷ trọng và trả NULL khi mẫu số bằng 0.

**Câu 9.** Nếu lọc bỏ Miền Trung, mẫu số của Overall Share thay đổi thế nào?

**Câu 10.** Nếu thêm Channel vào Detail nhưng không chọn Channel làm addressing, điều gì có thể xảy ra?

**Câu 11.** Vì sao tổng các Regional Share của ba khu vực không phải tỷ trọng toàn công ty?

**Câu 12.** Nêu cách kiểm tra Grand Total và xử lý trường hợp Sales bằng NULL hoặc tổng partition bằng 0.

### Gợi ý tự đối chiếu

1. Regional Share chia cho tổng trong từng Region; Overall Share chia cho tổng tất cả ô trong bảng.
2. Miền Bắc = 250.000; Miền Nam = 250.000; Miền Trung = 200.000; toàn bảng = 700.000 VND.
3. 120.000 / 250.000 = 48%.
4. 120.000 / 700.000 ≈ 17,14%.
5. Nhấp phải SUM(Sales) → Quick Table Calculation → Percent of Total → Edit Table Calculation.
6. Chọn Category làm addressing; để Region là partitioning. Có thể dùng Table (Across) với đúng bố cục này.
7. Chọn cả Region và Category làm addressing; không chia partition theo hai dimension này. Có thể dùng Table (Across then Down) trong crosstab đơn giản.
8. Dùng biểu thức IF WINDOW_SUM(SUM([Sales])) = 0 THEN NULL ELSE SUM([Sales]) / WINDOW_SUM(SUM([Sales])) END.
9. Tổng còn Miền Bắc + Miền Nam = 500.000 VND; mỗi ô chia cho 500.000 thay vì 700.000.
10. Channel có thể tạo thêm mark hoặc partition, làm mẫu số bị chia theo Channel. Cần xem lại Specific Dimensions.
11. Mỗi Region có mẫu số riêng và mỗi hàng cộng thành 100%; ba hàng cộng thành 300% không phải một tỷ trọng chung.
12. Đối chiếu với tổng Sales nguồn; kiểm tra total calculation; trả NULL khi mẫu số 0 và xác định riêng ý nghĩa NULL trong Sales.

### Checklist nghiệm thu Table Calculation Percent of Total

- [ ] Crosstab có Region trên Rows và Category trên Columns.
- [ ] SUM(Sales) khớp dữ liệu nguồn và tổng toàn bảng.
- [ ] Đã xác định rõ câu hỏi cần Regional Share hay Overall Share.
- [ ] Đã dùng Quick Table Calculation hoặc calculated field phù hợp.
- [ ] Đã kiểm tra Edit Table Calculation.
- [ ] Đã hiểu dimension addressing và partitioning.
- [ ] Regional Share chọn Category làm addressing và Region làm partition.
- [ ] Overall Share chọn Region và Category làm addressing trong phạm vi toàn bảng.
- [ ] Đã kiểm tra dimensions bổ sung trên Detail, Color, Shape và Pages.
- [ ] Đã kiểm tra hướng Table Across/Down theo bố cục thực tế.
- [ ] Mỗi hàng Regional Share cộng thành 100%.
- [ ] Tổng các ô Overall Share cộng thành 100%.
- [ ] Đã đối chiếu một số ô bằng phép chia độc lập.
- [ ] Đã kiểm tra tác động của filter Region và Category.
- [ ] Đã kiểm tra NULL, mẫu số 0 và tổ hợp không có mark.
- [ ] Đã xác minh Grand Total không gây hiểu nhầm.
- [ ] Tiêu đề và tên trường nêu rõ mẫu số của tỷ trọng.

**Ghi nhớ:** Percent of Total dùng cùng một công thức nhưng mẫu số phụ thuộc Compute Using. Để tính tỷ trọng trong từng Region, tính dọc theo Category và khởi động lại ở mỗi Region. Để tính tỷ trọng toàn bảng, tính qua cả Region và Category trong một partition. Luôn kiểm tra addressing, partitioning, filter và đối soát tổng trước khi đưa tỷ lệ lên dashboard.
