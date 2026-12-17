# Chọn chiều tính và nhóm bắt đầu lại bằng Compute Using

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cách Tableau thực hiện table calculation trên các mark hiện có trong view.
2. Phân biệt addressing (chiều tính) và partitioning (nhóm tính độc lập).
3. Chọn đúng Compute Using: Table, Pane, Cell hoặc Specific Dimensions.
4. Thiết lập Restarting every để đặt lại running calculation tại một dimension như năm hoặc quý.
5. Sắp xếp dimension đúng thứ tự để phép tính chạy theo thời gian hoặc thứ tự nghiệp vụ.
6. Dự đoán kết quả khi thay đổi addressing, partitioning và Restarting every.
7. Kiểm thử running total và các phép tính bảng trước khi phát hành báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Compute Using quyết định điều gì?

Table calculation là phép biến đổi được Tableau thực hiện trên các giá trị đã xuất hiện trong visualization. Ví dụ:

- Running total: cộng dồn theo tháng.
- Difference From: chênh lệch so với tháng trước.
- Percent of Total: tỷ trọng của một nhóm trong tổng.
- Rank: xếp hạng các nhóm theo measure.
- Moving Average: trung bình trượt qua một số mark.

Các phép tính này không chỉ phụ thuộc công thức. Cùng một công thức có thể cho kết quả khác nhau nếu đổi chiều tính hoặc nhóm dữ liệu.

Ví dụ công thức:

~~~tableau
RUNNING_SUM(SUM([Sales]))
~~~

Tableau cần biết:

- Đi qua các mark theo chiều nào và theo thứ tự nào?
- Tính liên tục qua toàn bộ bảng hay bắt đầu lại trong từng nhóm?
- Nhóm nào được tính riêng, nhóm nào là chiều mà phép tính chạy qua?

Các câu trả lời được cấu hình bằng **Compute Using** trong Table Calculation dialog.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Chọn đúng Compute Using giúp các KPI như doanh thu lũy kế, tỷ trọng, chênh lệch và xếp hạng phản ánh đúng phạm vi phân tích.

## 2. Virtual table, addressing và partitioning

Table calculation làm việc trên một bảng logic được hình thành từ các dimension trong view. Bảng logic này thường được gọi là virtual table; nó không phải bảng vật lý trong nguồn dữ liệu.

Mọi dimension thuộc level of detail của view phải tham gia vào một trong hai vai trò:

- **Addressing field (chiều tính):** dimension mà phép tính đi qua. Nó xác định hướng và thứ tự tính.
- **Partitioning field (nhóm tính):** dimension chia view thành các nhóm độc lập. Table calculation được thực hiện riêng trong từng nhóm và tự bắt đầu lại khi sang nhóm mới.

Ví dụ view có:

- Rows: Region.
- Columns: Month.
- Text: SUM(Sales).

Nếu Month là addressing và Region là partitioning, running total chạy qua các tháng riêng trong từng Region. North có một dãy lũy kế; South có một dãy lũy kế khác.

### 2.1. Hình dung addressing và partitioning

~~~mermaid
flowchart TD
    V[Virtual table trong view] --> P[Partitioning fields]
    V --> A[Addressing fields]
    P --> G[Chia thành các nhóm độc lập]
    G --> C[Table calculation chạy trong từng nhóm]
    A --> D[Xác định chiều và thứ tự qua các mark]
    D --> C
~~~

### 2.2. Ví dụ một chiều tính và một chiều nhóm

| Region | Jan | Feb | Mar |
|---|---:|---:|---:|
| North | 100 | 120 | 80 |
| South | 90 | 110 | 100 |

Nếu Addressing = Month và Partitioning = Region, RUNNING_SUM trả:

| Region | Jan | Feb | Mar |
|---|---:|---:|---:|
| North | 100 | 220 | 300 |
| South | 90 | 200 | 300 |

Mỗi hàng là một partition riêng. Phép tính chạy ngang qua tháng và tự bắt đầu lại khi chuyển từ North sang South.

## 3. Dữ liệu mẫu cho bài học

Giả sử nguồn dữ liệu bán hàng có mức hạt một dòng tổng hợp theo Region, Year và Month:

| Region | Year | Month | Sales |
|---|---:|---|---:|
| North | 2025 | Jan | 100 |
| North | 2025 | Feb | 120 |
| North | 2025 | Mar | 80 |
| North | 2026 | Jan | 150 |
| North | 2026 | Feb | 130 |
| North | 2026 | Mar | 170 |
| South | 2025 | Jan | 90 |
| South | 2025 | Feb | 110 |
| South | 2025 | Mar | 100 |
| South | 2026 | Jan | 120 |
| South | 2026 | Feb | 140 |
| South | 2026 | Mar | 160 |

Tổng theo từng nhóm:

| Region | Year | Sales total |
|---|---:|---:|
| North | 2025 | 300 |
| North | 2026 | 450 |
| South | 2025 | 300 |
| South | 2026 | 420 |

Tổng toàn bộ = **1.470** (đơn vị tiền tệ giả định). Dữ liệu được cố ý giữ nhỏ để có thể tự tính và kiểm tra từng mark.

## 4. Các lựa chọn Compute Using có sẵn

Table Calculation dialog có các lựa chọn định hướng nhanh. Tableau tự xác định dimension nào là addressing và dimension nào là partitioning theo cấu trúc view.

| Compute Using | Cách tính | Trường hợp thường dùng |
|---|---|---|
| **Table (Across)** | Đi ngang toàn bộ chiều rộng bảng, rồi bắt đầu lại theo partition | Cộng dồn theo các cột trong từng hàng/nhóm |
| **Table (Down)** | Đi dọc toàn bộ chiều cao bảng, rồi bắt đầu lại theo partition | Cộng dồn theo các hàng trong từng cột/nhóm |
| **Table (Across then Down)** | Đi ngang trước, sau đó đi xuống và tiếp tục theo cấu trúc bảng | Bảng hai chiều cần quét theo hàng rồi theo cột |
| **Table (Down then Across)** | Đi xuống trước, sau đó đi ngang và tiếp tục theo cấu trúc bảng | Bảng hai chiều cần quét theo cột rồi theo hàng |
| **Pane (Down)** | Tính dọc trong từng pane | Từng pane có một dãy tính theo hàng |
| **Pane (Across then Down)** | Quét ngang rồi dọc trong từng pane | Bảng nhiều pane cần tính trong phạm vi pane |
| **Pane (Down then Across)** | Quét dọc rồi ngang trong từng pane | Bảng nhiều pane theo chiều dọc trước |
| **Cell** | Tính trong một cell | Phép tính không đi qua các cell khác |
| **Specific Dimensions** | Chỉ rõ dimension nào là addressing, dimension nào là partitioning | Khi cần kiểm soát chính xác chiều tính và nhóm bắt đầu lại |

### 4.1. Table và Pane khác nhau

- **Table** tính trên phạm vi toàn bộ bảng theo hướng được chọn và bắt đầu lại tại các partition.
- **Pane** giới hạn phép tính trong từng pane của view. Một pane là một vùng con được tạo bởi cách sắp xếp dimension trên Rows và Columns.
- **Cell** chỉ xử lý trong một ô, không đi qua các ô khác.

Table (Across) và Pane (Across) có thể trông giống nhau trong view đơn giản chỉ có một pane. Khi view có nhiều pane, kết quả mới thể hiện rõ sự khác biệt.

### 4.2. Không chọn theo tên mà không kiểm tra view

Across không luôn có nghĩa là “theo tháng”; Down không luôn có nghĩa là “theo năm”. Hướng thực tế phụ thuộc dimension nào đang nằm trên Rows, Columns và level of detail. Sau khi chọn Compute Using, quan sát chỉ báo đánh số/highlight của Tableau để xác nhận thứ tự mark.

## 5. Specific Dimensions: tự chỉ định chiều tính và nhóm

Specific Dimensions là lựa chọn rõ ràng nhất khi view có nhiều dimension hoặc khi cần thiết lập Restarting every.

Trong danh sách dimension:

- Dimension được **đánh dấu (checked)** trở thành addressing field.
- Dimension **không đánh dấu (unchecked)** trở thành partitioning field.
- Thứ tự các addressing field từ trên xuống quyết định thứ tự phép tính đi qua các dimension.

Ví dụ muốn tính running total theo tháng trong từng Region:

| Dimension trong view | Trạng thái | Vai trò |
|---|---|---|
| Region | Không đánh dấu | Partitioning |
| Month | Đánh dấu | Addressing |

Kết quả là mỗi Region có một dãy cộng dồn riêng theo Month.

### 5.1. Các bước cấu hình Specific Dimensions

1. Tạo view có các dimension và measure cần thiết.
2. Thêm table calculation, ví dụ Running Total.
3. Nhấp phải pill measure có table calculation và chọn **Edit Table Calculation**.
4. Trong Compute Using, chọn **Specific Dimensions**.
5. Đánh dấu dimension cần tính xuyên qua (addressing).
6. Bỏ đánh dấu dimension dùng để chia nhóm (partitioning).
7. Sắp xếp các addressing field theo thứ tự tính mong muốn.
8. Nếu có từ hai addressing field trở lên, kiểm tra tùy chọn At the level hoặc Restarting every khi cần.
9. Đóng dialog và đối chiếu kết quả với phép tính thủ công.

## 6. Restarting every: bắt đầu lại tại một dimension

Restarting every đặt một điểm ngắt trong chiều tính. Khi phép tính đi đến giá trị mới của dimension được chọn, table calculation bắt đầu lại.

**Điều kiện giao diện:** Restarting every chỉ xuất hiện khi Compute Using = Specific Dimensions và có ít nhất hai dimension addressing được đánh dấu. Nó không xuất hiện với Table, Pane hoặc Cell.

### 6.1. Ví dụ: cộng dồn theo tháng và bắt đầu lại mỗi năm

Ta muốn:

- Cộng dồn Sales theo tháng.
- Mỗi Region có phép tính riêng.
- Khi chuyển từ năm 2025 sang 2026, running total bắt đầu lại từ tháng Jan.

Tạo view:

- Rows: Region.
- Columns: YEAR(OrderDate), sau đó MONTH(OrderDate).
- Text: SUM(Sales).

Trong Edit Table Calculation → Specific Dimensions:

| Dimension | Checked? | Vai trò |
|---|---|---|
| Region | Không | Partitioning |
| YEAR(OrderDate) | Có | Addressing |
| MONTH(OrderDate) | Có | Addressing |

Đặt thứ tự addressing là Year trước, Month sau. Sau đó chọn **Restarting every = YEAR(OrderDate)**.

Kết quả:

| Region | Year | Jan | Feb | Mar |
|---|---:|---:|---:|---:|
| North | 2025 | 100 | 220 | 300 |
| North | 2026 | 150 | 280 | 450 |
| South | 2025 | 90 | 200 | 300 |
| South | 2026 | 120 | 260 | 420 |

Tại North, running total của tháng Jan 2026 là 150, không phải 450. Phép tính đã bắt đầu lại ở ranh giới năm.

### 6.2. Nếu không Restarting every

Giữ cùng addressing Year và Month, nhưng chọn Restarting every = None:

| Region | Year | Jan | Feb | Mar |
|---|---:|---:|---:|---:|
| North | 2025 | 100 | 220 | 300 |
| North | 2026 | 450 | 580 | 750 |
| South | 2025 | 90 | 200 | 300 |
| South | 2026 | 420 | 560 | 720 |

Phép tính tiếp tục từ năm trước sang năm sau trong từng Region. Đây là running total liên tục qua hai năm, không phải YTD reset theo năm.

### 6.3. Cách khác: dùng Year làm partitioning

Nếu mục tiêu chỉ là cộng dồn Month trong từng Region và Year, có thể cấu hình:

- Month: checked (addressing).
- Region: unchecked (partitioning).
- Year: unchecked (partitioning).

Khi đó Tableau tự tạo partition riêng cho mỗi cặp Region × Year. Running total tự bắt đầu lại ở từng năm mà không cần Restarting every.

Hai cách có thể tạo kết quả giống nhau trong view đơn giản:

- Cách A: Year và Month đều addressing, Restarting every = Year.
- Cách B: chỉ Month addressing; Region và Year partitioning.

Cách A hữu ích khi muốn đưa Year vào thứ tự addressing hoặc điều khiển điểm bắt đầu lại theo hierarchy. Cách B thường đơn giản hơn nếu Year chỉ có vai trò chia nhóm.

## 7. Restarting every khác Partitioning và At the level

Ba khái niệm có liên quan nhưng không đồng nhất:

| Cấu hình | Cách chia nhóm | Khi dùng |
|---|---|---|
| Partitioning field | Dimension không được đánh dấu; chia theo giá trị dimension | Tính riêng theo Region hoặc Year |
| Restarting every | Đặt lại phép tính tại một dimension nằm trong addressing | Tính theo Month nhưng reset mỗi Year |
| At the level | Điều chỉnh điểm ngắt theo cấp độ/position của hierarchy trong Specific Dimensions | Tinh chỉnh table calculation trên hierarchy nhiều cấp |

Restarting every không thay thế addressing hoặc partitioning. Dimension được chọn để restart vẫn là addressing field; Tableau chỉ đặt lại phép tính tại ranh giới dimension đó.

At the level cũng chỉ có trong Specific Dimensions khi có nhiều addressing fields. Nó xác định cấp độ mà phép tính được thực hiện trong hierarchy. Không nhầm At the level với Restarting every: cả hai có thể tạo điểm ngắt, nhưng cách xác định điểm ngắt và mục đích điều khiển khác nhau.

## 8. Thứ tự dimension và sắp xếp dữ liệu

Table calculation đi qua mark theo thứ tự xác định bởi addressing và sort order.

Với ví dụ Year → Month:

1. Year đứng trước Month trong danh sách addressing.
2. Month được sắp xếp theo thứ tự thời gian tăng dần.
3. Restarting every = Year.
4. Region là partitioning.

Nếu Month được sắp xếp alphabet, hoặc Year/Month bị đảo thứ tự, running total có thể không còn phản ánh trình tự thời gian mong muốn.

Trước khi kiểm tra công thức:

- Sắp xếp năm tăng dần.
- Sắp xếp tháng theo Month Number hoặc ngày thực, không theo tên tháng alphabet.
- Kiểm tra các tháng bị thiếu trong view.
- Kiểm tra filter có loại một số mark khỏi virtual table hay không.
- Quan sát highlight/đánh số khi mở Edit Table Calculation.

Table calculation làm việc trên các mark hiện diện trong view. Nếu một dimension hoặc giá trị bị lọc khỏi view, phép tính có thể không còn thấy mark đó. Khi cần giữ giá trị làm mốc so sánh, cân nhắc ẩn header thay vì lọc bỏ mark, rồi kiểm thử kết quả.

## 9. Các phép table calculation thường cần Compute Using

### 9.1. Running total

~~~tableau
RUNNING_SUM(SUM([Sales]))
~~~

Cộng dồn giá trị theo addressing. Dùng Restarting every để bắt đầu lại theo năm/quý nếu dimension đó cũng là addressing.

### 9.2. Difference from previous

~~~tableau
SUM([Sales]) - LOOKUP(SUM([Sales]), -1)
~~~

Tính chênh lệch với mark liền trước trong partition. Compute Using quyết định mark nào là “trước đó”.

### 9.3. Percent of total

~~~tableau
SUM([Sales]) / WINDOW_SUM(SUM([Sales]))
~~~

WINDOW_SUM cộng các giá trị trong window của partition. Nếu partition là Region và addressing là Month, tỷ lệ có thể biểu diễn tỷ trọng mỗi tháng trong tổng của Region đó. Nếu partition/địa chỉ khác, mẫu số cũng thay đổi.

### 9.4. Rank

~~~tableau
RANK(SUM([Sales]), 'desc')
~~~

Xếp hạng mark theo Sales trong partition. Nếu muốn xếp hạng sản phẩm riêng trong từng Region, Product là addressing và Region là partitioning. Cần kiểm tra sort order và cách xử lý giá trị đồng hạng.

## 10. Nested table calculations

Một calculated field có thể chứa nhiều table calculation lồng nhau. Mỗi table calculation trong biểu thức lồng có thể có Compute Using riêng.

Ví dụ, trước tiên tính running total theo tháng trong từng năm, sau đó tính phần trăm thay đổi của running total so với cùng tháng năm trước. Cấu hình của phép tính thứ nhất và phép tính thứ hai có thể khác nhau.

Khi kiểm tra nested calculation:

1. Mở Edit Table Calculation.
2. Xem Calculation Type và Compute Using của phép tính chính.
3. Nếu có secondary calculation, mở phần cấu hình của phép tính thứ cấp.
4. Xác nhận mỗi phép tính dùng đúng addressing và partitioning.
5. Kiểm tra kết quả tại năm đầu tiên, nơi không có kỳ trước để so sánh.

Không giả định Compute Using của phép tính ngoài tự động là đúng cho mọi phép tính bên trong.

## 11. Quy trình kiểm tra Compute Using

1. Viết câu hỏi nghiệp vụ, ví dụ “Doanh thu lũy kế theo tháng, bắt đầu lại mỗi năm và mỗi Region”.
2. Xác định mức hạt và các dimension đang có trong view.
3. Xác định dimension nào là addressing.
4. Xác định dimension nào là partitioning.
5. Nếu cần Restarting every, đưa dimension restart vào addressing và bảo đảm có ít nhất hai addressing field.
6. Sắp xếp addressing field và giá trị dimension theo đúng thứ tự nghiệp vụ.
7. Chọn Compute Using hoặc Specific Dimensions.
8. Quan sát highlight để xác nhận Tableau đi qua đúng các mark.
9. Tính thủ công một partition nhỏ và so sánh.
10. Thử thay đổi view, filter và sort để xác định các tình huống có thể làm thay đổi phạm vi tính.
11. Ghi lại cấu hình Compute Using trong tài liệu bàn giao worksheet.

## 12. Bài thực hành: running total theo tháng và reset theo năm

Một báo cáo có dữ liệu doanh thu tổng hợp:

| Region | Year | Month | Sales |
|---|---:|---|---:|
| North | 2025 | Jan | 100 |
| North | 2025 | Feb | 120 |
| North | 2025 | Mar | 80 |
| North | 2026 | Jan | 150 |
| North | 2026 | Feb | 130 |
| North | 2026 | Mar | 170 |
| South | 2025 | Jan | 90 |
| South | 2025 | Feb | 110 |
| South | 2025 | Mar | 100 |
| South | 2026 | Jan | 120 |
| South | 2026 | Feb | 140 |
| South | 2026 | Mar | 160 |

Mục tiêu là tạo view có Region trên Rows, Year và Month trên Columns, SUM(Sales) trên Text. Người dùng muốn running total theo tháng, bắt đầu lại ở mỗi năm và mỗi Region.

**Yêu cầu:**

1. Tạo table calculation RUNNING_SUM(SUM([Sales])).
2. Chọn Specific Dimensions và xác định addressing/partitioning.
3. Thiết lập Restarting every = Year.
4. Tính kết quả cho North 2025 và North 2026.
5. Đổi Restarting every thành None và giải thích khác biệt.
6. Tạo cấu hình thay thế dùng Year và Region làm partitioning, chỉ Month làm addressing.
7. Giải thích khi nào Table (Across) có thể cho kết quả không mong muốn trong view này.
8. Thử sắp xếp Month alphabet và sửa lại theo thứ tự thời gian.

### Gợi ý tự đối chiếu

- North 2025: **100, 220, 300**.
- North 2026 khi reset theo năm: **150, 280, 450**.
- South 2025: **90, 200, 300**.
- South 2026 khi reset theo năm: **120, 260, 420**.
- Nếu không reset theo năm, North 2026 tiếp tục từ 300: **450, 580, 750**.
- Nếu chỉ Month là addressing, Year và Region partitioning, kết quả sẽ tự reset cho mỗi cặp Region × Year.
- Table (Across) có thể chạy qua cả Year và Month theo chiều ngang trong từng partition, không tự hiểu yêu cầu reset tại Year nếu Year không được đặt thành điểm ngắt phù hợp.

## 13. Checklist trước khi phát hành

### Phạm vi tính

- [ ] Đã xác định virtual table và level of detail của view.
- [ ] Mọi dimension trong view được phân vai addressing hoặc partitioning.
- [ ] Addressing field phản ánh đúng chiều tính.
- [ ] Partitioning field phản ánh đúng nhóm tính độc lập.
- [ ] Đã xác nhận Table, Pane hay Cell phù hợp với bố cục view.

### Restarting every và thứ tự

- [ ] Dùng Specific Dimensions khi cần kiểm soát rõ addressing/partitioning.
- [ ] Restarting every chỉ được dùng khi có ít nhất hai addressing fields.
- [ ] Dimension cần reset vẫn được đánh dấu là addressing.
- [ ] Restarting every đặt đúng Year/Quarter/Month theo yêu cầu.
- [ ] Thứ tự addressing và sort order đúng với thời gian/nghiệp vụ.

### Kết quả

- [ ] Đã kiểm tra highlight/đánh số của Tableau.
- [ ] Đã đối chiếu thủ công ít nhất một partition.
- [ ] Đã kiểm tra năm đầu tiên và năm tiếp theo.
- [ ] Đã thử filter, sort và dimension bị ẩn/loại khỏi view.
- [ ] Nested/secondary table calculation có cấu hình Compute Using riêng được kiểm tra.
- [ ] Định nghĩa phép tính và điểm restart được ghi lại cho người bảo trì.

## Ghi nhớ

**Compute Using xác định table calculation đi qua mark nào và tính riêng trong nhóm nào.** Addressing là chiều tính; partitioning là nhóm độc lập; Restarting every đặt lại phép tính tại một dimension addressing. Muốn reset theo năm trong khi tính theo tháng, có thể đưa Year và Month vào addressing rồi chọn Restarting every = Year, hoặc đơn giản hơn dùng Year và Region làm partitioning, Month làm addressing. Luôn kiểm tra thứ tự dimension, sort order và kết quả từng partition trước khi phát hành báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Tableau Help — Transform Values with Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations.htm)
- [Tableau Help — Table Calculation Types: Running Total and Restarting Every](https://help.tableau.com/current/pro/desktop/en-gb/calculations_tablecalculations_definebasic_runningtotal.htm)
- [Tableau Help — Customize Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_custom.htm)
- [Tableau Help — Quick Table Calculations](https://help.tableau.com/current/pro/desktop/en-us/calculations_tablecalculations_quick.htm)
