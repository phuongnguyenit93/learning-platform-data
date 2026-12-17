# Xác định mức chi tiết của nguồn, biểu đồ và biểu thức LOD

## 1. Ba mức chi tiết cần phân biệt

Khi tạo worksheet trong Tableau, một chỉ số có thể thay đổi chỉ vì người dùng thêm hoặc bỏ một dimension trên Rows, Columns, Color, Detail hoặc một shelf khác. Nguyên nhân là phép tổng hợp phụ thuộc vào mức chi tiết (grain) của dữ liệu nguồn và mức chi tiết của view. Biểu thức LOD (Level of Detail) cho phép khai báo một mức chi tiết riêng cho phép tính.

Để đọc đúng một worksheet, cần trả lời ba câu hỏi:

1. **Source grain:** Một dòng trong bảng nguồn đại diện cho sự kiện nào?
2. **View grain:** Một mark trong worksheet đại diện cho nhóm dữ liệu nào sau khi các dimension trong view được áp dụng?
3. **LOD grain:** Biểu thức LOD tính toán ở mức dimension nào, độc lập hay có bổ sung/bớt dimension so với view?

Nếu không phân biệt ba mức này, người phân tích dễ cộng lặp doanh thu, đếm sai khách hàng hoặc hiểu nhầm một tổng lặp lại trên nhiều mark là tổng riêng của từng mark.

Trong **BUSINESS_INTELLIGENCE**, mô hình dữ liệu và chỉ số phải có định nghĩa rõ ràng để báo cáo hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Tableau LOD và thứ tự lọc**, tập trung xác định mức chi tiết của nguồn, biểu đồ và biểu thức LOD; đồng thời giải thích cách thứ tự lọc ảnh hưởng tới kết quả.

Sau bài học, người học có thể:

1. Xác định grain và khóa của bảng dữ liệu nguồn.
2. Giải thích cách dimension trong view quyết định mức chi tiết của mark.
3. Phân biệt FIXED, INCLUDE và EXCLUDE.
4. Chọn đúng LOD grain cho một câu hỏi nghiệp vụ.
5. Dự đoán khi nào LOD bị lặp trên nhiều mark và cách tổng hợp an toàn.
6. Giải thích tác động của context filter, dimension filter và filter order.
7. Đối chiếu kết quả LOD với tổng nguồn và phép tính độc lập.

## 2. Dữ liệu mẫu và source grain

Tình huống: nhóm BI phân tích doanh thu theo vùng, ngành hàng và khách hàng. Mỗi dòng của bảng mẫu là **một đơn hàng**; một khách hàng có thể tạo nhiều đơn hàng. OrderID là khóa duy nhất của bảng.

```csv
OrderID,OrderDate,Region,Category,Customer,Sales
O-001,2026-01-03,North,Furniture,C-01,100
O-002,2026-01-05,North,Furniture,C-01,150
O-003,2026-01-08,North,Technology,C-02,200
O-004,2026-01-12,South,Furniture,C-03,300
O-005,2026-01-15,South,Technology,C-03,100
O-006,2026-01-18,South,Technology,C-04,400
O-007,2026-01-21,North,Furniture,C-05,50
O-008,2026-01-25,South,Furniture,C-04,150
```

### 2.1. Kiểm tra source grain

| Trường | Ý nghĩa | Kiểu dữ liệu |
| --- | --- | --- |
| OrderID | Mã đơn hàng duy nhất | String |
| OrderDate | Ngày đặt hàng | Date |
| Region | Vùng bán hàng | String |
| Category | Ngành hàng | String |
| Customer | Mã khách hàng | String |
| Sales | Doanh thu của đơn hàng | Number |

Với dữ liệu này:

- 8 dòng nguồn tương ứng 8 đơn hàng.
- Có 5 khách hàng duy nhất.
- Một khách hàng có thể xuất hiện trên nhiều dòng.
- Đơn vị Sales là đơn vị tiền quy ước trong ví dụ; không gán VND để tránh nhầm đây là số liệu thực tế.

Tổng doanh thu nguồn:

`100 + 150 + 200 + 300 + 100 + 400 + 50 + 150 = 1.450`.

### 2.2. Số kiểm soát độc lập

| Chiều | Nhóm | Doanh thu |
| --- | --- | ---: |
| Region | North | 500 |
| Region | South | 950 |
| Category | Furniture | 750 |
| Category | Technology | 700 |
| Customer | C-01 | 250 |
| Customer | C-02 | 200 |
| Customer | C-03 | 400 |
| Customer | C-04 | 550 |
| Customer | C-05 | 50 |
| **Toàn bộ** | **8 đơn hàng** | **1.450** |

Các tổng theo Region, Category và Customer đều phải đối chiếu được về 1.450.

## 3. View grain: dimension quyết định mark

Trong Tableau, dimension được đưa vào Rows, Columns, Color, Detail, Label hoặc một phần cấu trúc view sẽ tham gia xác định mức chi tiết của mark. Measure được tổng hợp ở mức đó.

### 3.1. View chỉ có Region

Đưa Region vào Rows và SUM(Sales) vào Text:

| Mark | SUM(Sales) |
| --- | ---: |
| North | 500 |
| South | 950 |
| **Grand Total** | **1.450** |

Mỗi mark đại diện cho một vùng. Bốn đơn hàng North được cộng thành một mark; bốn đơn hàng South thành một mark.

### 3.2. Thêm Category vào view

Đưa Category vào Columns:

| Region | Furniture | Technology | Tổng vùng |
| --- | ---: | ---: | ---: |
| North | 300 | 200 | 500 |
| South | 450 | 500 | 950 |
| **Tổng** | **750** | **700** | **1.450** |

View grain lúc này là một mark cho mỗi cặp Region + Category. Thêm dimension làm số mark tăng và chia nhỏ tổng trước đó thành các nhóm nhỏ hơn.

### 3.3. Thêm Customer vào Detail

Nếu thêm Customer vào Detail, Tableau tạo mark ở mức Region + Category + Customer, dù Customer không nhất thiết được hiển thị thành nhãn. Vì vậy, thay đổi Detail cũng có thể làm thay đổi số mark và kết quả của các phép tính phụ thuộc vào mức view.

Hãy nhớ: **view grain được xác định bởi các dimension tham gia view**, không chỉ bởi những trường nhìn thấy trên nhãn. Kiểm tra cả Rows, Columns, Color, Detail và các shelf khác khi một tổng thay đổi bất ngờ.

## 4. LOD là gì và ba dạng chính

LOD expression khai báo mức dimension mà Tableau dùng để tính một giá trị. Cấu trúc tổng quát:

```tableau
{ FIXED [Dimension A] : AGG([Measure]) }
{ INCLUDE [Dimension B] : AGG([Measure]) }
{ EXCLUDE [Dimension C] : AGG([Measure]) }
```

Ba dạng có mục đích khác nhau:

| Dạng | Cách xác định grain | Câu hỏi điển hình |
| --- | --- | --- |
| FIXED | Cố định theo dimension được nêu, không phụ thuộc dimension còn lại trong view | Tổng doanh thu theo vùng, bất kể view đang chia theo ngành hàng hay khách hàng |
| INCLUDE | Bổ sung dimension vào grain của view khi tính | Doanh thu trung bình trên mỗi khách hàng trong từng vùng |
| EXCLUDE | Bỏ dimension khỏi grain của view khi tính | Tổng doanh thu ngành hàng, lặp lại trên các mark vùng |

LOD không thay thế việc hiểu source grain. Nếu dữ liệu nguồn đã bị nhân dòng do join sai, LOD có thể tính trên dữ liệu sai và cho kết quả sai một cách nhất quán.

## 5. FIXED: tính ở grain được chỉ định

### 5.1. FIXED theo Region

Tạo calculated field **Sales by Region (FIXED)**:

```tableau
{ FIXED [Region] : SUM([Sales]) }
```

Biểu thức luôn tính tổng Sales theo Region. Nếu view chỉ có Region, kết quả là North = 500 và South = 950. Nếu view có cả Region và Category, giá trị theo Region được lặp trên các mark Category:

| Region | Category | SUM(Sales) ở view | Sales by Region (FIXED) |
| --- | --- | ---: | ---: |
| North | Furniture | 300 | 500 |
| North | Technology | 200 | 500 |
| South | Furniture | 450 | 950 |
| South | Technology | 500 | 950 |

Đây là hành vi đúng: LOD đang ở grain Region, trong khi view ở grain Region + Category. Không cộng cột FIXED lặp lại qua các Category để tính tổng toàn vùng. Nếu cần hiển thị giá trị ở mỗi mark, dùng cách tổng hợp phù hợp như MIN hoặc ATTR sau khi xác nhận trong mỗi mark chỉ có một giá trị FIXED tương ứng.

### 5.2. FIXED không ghi dimension

Tạo **Overall Sales (FIXED)**:

```tableau
{ FIXED : SUM([Sales]) }
```

Biểu thức không khai báo dimension nên tính tổng toàn bộ nguồn trong phạm vi filter order áp dụng cho FIXED. Giá trị là 1.450 và có thể lặp trên mọi mark Region hoặc Region + Category.

### 5.3. Khi nào dùng FIXED?

- Cần tính tổng theo một grain ổn định bất kể view được chia nhỏ ra sao.
- Cần số khách hàng duy nhất theo vùng trước khi thêm các dimension khác.
- Cần một tổng nền để so sánh với từng nhóm trong view.
- Cần một phép tính không bị ảnh hưởng bởi dimension filter thông thường, nhưng phải hiểu rõ thứ tự lọc.

## 6. INCLUDE: bổ sung dimension vào grain của view

### 6.1. Tính doanh thu theo khách hàng trong mỗi vùng

Tạo calculated field **Sales per Customer (INCLUDE)**:

```tableau
{ INCLUDE [Customer] : SUM([Sales]) }
```

Nếu view có Region, INCLUDE Customer khiến phép tính được thực hiện ở grain Region + Customer. Sau đó, Tableau tổng hợp kết quả ở mức view. Chọn aggregation AVG để trả lời câu hỏi: doanh thu trung bình mỗi khách hàng trong vùng là bao nhiêu?

Có thể tạo calculated field **Average Sales per Customer**:

```tableau
AVG(
    { INCLUDE [Customer] : SUM([Sales]) }
)
```

Kết quả khi view có Region:

| Region | Doanh thu theo khách hàng | Số khách hàng | Average Sales per Customer |
| --- | --- | ---: | ---: |
| North | C-01: 250; C-02: 200; C-05: 50 | 3 | 166,67 |
| South | C-03: 400; C-04: 550 | 2 | 475,00 |

Để thấy vì sao INCLUDE có ích, so sánh với AVG(Sales) trực tiếp ở grain đơn hàng:

| Region | AVG(Sales) theo đơn | AVG doanh thu theo khách hàng |
| --- | ---: | ---: |
| North | 125,00 | 166,67 |
| South | 237,50 | 475,00 |

Hai chỉ số trả lời hai câu hỏi khác nhau: trung bình một đơn hàng và trung bình doanh thu của một khách hàng.

### 6.2. Khi nào dùng INCLUDE?

- View hiện tại đang ở grain vùng, nhưng cần tính ở grain khách hàng trước.
- Cần trung bình theo thực thể nhỏ hơn grain đang hiển thị.
- Cần đếm hoặc tổng hợp ở cấp chi tiết hơn mà không buộc phải đưa dimension đó ra view.

INCLUDE thường chịu ảnh hưởng của dimension filter vì nó được đánh giá sau dimension filters trong thứ tự lọc. Điều này hữu ích khi muốn tính lại trung bình khách hàng trên phần dữ liệu còn lại sau filter.

## 7. EXCLUDE: bỏ dimension khỏi grain của view

### 7.1. Tính doanh thu Category bất kể Region

Tạo calculated field **Sales by Category (EXCLUDE Region)**:

```tableau
{ EXCLUDE [Region] : SUM([Sales]) }
```

Đưa Region và Category vào view. LOD bỏ Region khỏi grain khi tính, vì vậy kết quả là tổng theo Category:

| Region | Category | SUM(Sales) ở mark | Sales by Category (EXCLUDE Region) |
| --- | --- | ---: | ---: |
| North | Furniture | 300 | 750 |
| North | Technology | 200 | 700 |
| South | Furniture | 450 | 750 |
| South | Technology | 500 | 700 |

Giá trị Category được lặp trên mỗi Region thuộc Category đó. Dùng MIN hoặc ATTR để hiển thị một giá trị ở từng mark sau khi xác nhận tính nhất quán; không SUM các giá trị lặp để suy ra tổng ngành hàng.

### 7.2. Khi nào dùng EXCLUDE?

- Muốn hiển thị tổng của nhóm lớn hơn ngay cạnh các mark chi tiết.
- Muốn tính tỷ trọng từng vùng trong tổng ngành hàng.
- Muốn bỏ một dimension đang có trong view khỏi grain của phép tính.

EXCLUDE hữu ích khi view đã chứa nhiều dimension nhưng phép tính cần bỏ qua một dimension cụ thể. Nó không tự động bỏ qua filter trên dimension đó; filter order vẫn quyết định tập dòng nào được đưa vào LOD.

## 8. Thứ tự lọc của Tableau và tác động tới LOD

Thứ tự lọc giúp giải thích vì sao cùng một calculated field có thể thay đổi hoặc giữ nguyên khi người dùng lọc view. Một thứ tự khái quát thường dùng để phân tích:

1. Extract filters.
2. Data source filters.
3. Context filters.
4. FIXED LOD expressions.
5. Dimension filters.
6. INCLUDE và EXCLUDE LOD expressions.
7. Measure filters.
8. Table calculation filters.

Thứ tự này đặc biệt quan trọng khi phân tích FIXED so với INCLUDE/EXCLUDE. Một số loại lọc hoặc tính năng có quy tắc riêng; khi điều tra workbook phức tạp, kiểm tra đúng loại filter trong Tableau thay vì chỉ dựa vào tên trường.

### 8.1. Dimension filter thông thường

Giả sử thêm filter Category = Furniture nhưng không Add to Context:

- Filter dimension được áp dụng sau FIXED.
- FIXED theo Region vẫn nhìn thấy cả Furniture và Technology.
- INCLUDE/EXCLUDE được tính sau dimension filter nên chỉ nhìn thấy Furniture.

Kết quả:

| Region | Sales trong view sau filter | Sales by Region (FIXED) | Average Sales per Customer (INCLUDE) |
| --- | ---: | ---: | ---: |
| North | 300 | 500 | 150 |
| South | 450 | 950 | 225 |

FIXED giữ tổng vùng trước filter ngành hàng; INCLUDE tính lại doanh thu trung bình khách hàng trên phần Furniture còn lại.

### 8.2. Đưa dimension filter vào context

Nhấp phải filter Category và chọn **Add to Context**. Tableau chuyển filter thành context filter, được áp dụng trước FIXED:

| Region | Sales sau context filter | Sales by Region (FIXED) |
| --- | ---: | ---: |
| North | 300 | 300 |
| South | 450 | 450 |
| **Tổng** | **750** | **750** |

Khi Category = Furniture là context filter, FIXED chỉ tính trên Furniture. Đây là cách thường dùng khi muốn một FIXED LOD chịu tác động của một filter dimension cụ thể.

### 8.3. Vì sao filter order quan trọng?

Nếu người xem muốn FIXED luôn giữ tổng vùng trước khi lọc Category, hãy để Category là dimension filter thông thường. Nếu nghiệp vụ muốn FIXED tính lại trong tập Furniture, đưa Category vào context. Hai lựa chọn tạo ra hai ý nghĩa KPI khác nhau; cần mô tả rõ trên dashboard.

## 9. Chọn LOD và tránh lỗi tổng hợp

| Câu hỏi | LOD phù hợp | Lý do |
| --- | --- | --- |
| Tổng doanh thu theo vùng dù view có thêm Category | FIXED Region | Grain tính được cố định theo vùng |
| Doanh thu trung bình mỗi khách hàng trong vùng | INCLUDE Customer, sau đó AVG | Bổ sung grain khách hàng rồi lấy trung bình |
| Tổng doanh thu ngành hàng lặp trên từng vùng | EXCLUDE Region | Bỏ Region khỏi grain của view |
| Tổng toàn bộ nguồn lặp trên mọi mark | FIXED không dimension | Tính ở grain toàn bộ nguồn |

### 9.1. Đừng nhầm giá trị lặp với dữ liệu trùng

Một giá trị FIXED hoặc EXCLUDE có thể xuất hiện trên nhiều mark vì grain của LOD rộng hơn grain của view. Điều đó không có nghĩa dữ liệu nguồn bị trùng. Nhưng nếu cộng các giá trị lặp, kết quả tổng hợp có thể bị nhân lên.

Trước khi dùng SUM, hãy tự hỏi:

- LOD đang trả một giá trị cho mỗi Region, Category hay Customer?
- Một mark có chứa một hay nhiều giá trị LOD?
- Khi LOD được lặp trên nhiều mark, phép tổng hợp nào giữ đúng ý nghĩa: MIN, MAX, ATTR hay một phép tính khác?
- Có thể kiểm tra kết quả với một bảng tổng hợp độc lập không?

### 9.2. Kiểm tra COUNT và COUNTD

Ở grain đơn hàng, COUNT(OrderID) và COUNTD(OrderID) đều bằng 8. Nếu đưa Customer vào view, COUNT(OrderID) vẫn đếm đơn ở các mark tương ứng, còn COUNTD(Customer) đếm khách hàng duy nhất. Nếu dữ liệu nguồn có nhiều dòng cho một OrderID, COUNT(OrderID) có thể lớn hơn số đơn; dùng COUNTD chỉ sửa số đếm, không tự sửa các measure tiền đã bị nhân dòng do join sai.

## 10. Quy trình kiểm tra worksheet có LOD

Trước khi phát hành:

1. Ghi rõ grain của mỗi bảng nguồn và khóa duy nhất.
2. Tính tổng doanh thu từ nguồn độc lập.
3. Tạo view chỉ với một dimension, ví dụ Region.
4. Thêm từng dimension một và quan sát số mark cùng measure thay đổi.
5. Tạo FIXED, INCLUDE và EXCLUDE riêng biệt; ghi rõ grain mỗi biểu thức.
6. Kiểm tra giá trị LOD có bị lặp trên nhiều mark không.
7. Thử dimension filter thông thường và context filter để xác nhận filter order.
8. Kiểm tra các phép tổng hợp MIN, MAX, ATTR, AVG hoặc SUM có đúng ngữ nghĩa.
9. Đối chiếu tổng theo vùng, ngành hàng và khách hàng về tổng nguồn.
10. Ghi định nghĩa KPI và filter mặc định để người xem hiểu số liệu.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Tổng FIXED lớn hơn tổng trong view | Giá trị FIXED ở grain rộng hơn được lặp trên nhiều mark | Kiểm tra dimension trong view và dùng MIN/ATTR khi phù hợp |
| FIXED không đổi khi chọn Category | Dimension filter chạy sau FIXED | Thử Add to Context nếu nghiệp vụ yêu cầu filter tác động tới FIXED |
| INCLUDE thay đổi sau khi lọc Category | INCLUDE chạy sau dimension filter | Kiểm tra filter state và grain sau lọc |
| EXCLUDE vẫn bị giới hạn bởi Region filter | Dimension filter được áp dụng trước EXCLUDE | Kiểm tra thứ tự lọc và xác định có cần context khác hay không |
| AVG(Sales) khác AVG doanh thu theo khách hàng | Hai phép tính có grain khác nhau: đơn hàng và khách hàng | So sánh số đơn với số khách hàng trong từng vùng |
| Số mark tăng khi thêm Detail | Dimension bổ sung làm view grain chi tiết hơn | Kiểm tra Detail, Color, Rows và Columns |
| Tổng theo vùng không khớp tổng nguồn | Join làm nhân dòng hoặc filter loại bản ghi | Kiểm tra grain, khóa và số dòng trước/sau join |
| COUNT lớn hơn số thực thể | Đếm dòng thay vì thực thể duy nhất | Dùng COUNTD cho thực thể, đồng thời kiểm tra grain nguồn |

## 12. Bài thực hành: xác định grain và chọn LOD

**Tình huống:** nhóm BI nhận bảng 8 đơn hàng ở phần 2. Quản lý muốn xem tổng doanh thu theo vùng, doanh thu trung bình mỗi khách hàng trong vùng và tổng doanh thu ngành hàng bất kể vùng. Người xem có thể lọc Category = Furniture.

**Yêu cầu:**

1. Nạp dữ liệu và xác nhận source grain là một dòng/đơn hàng, OrderID duy nhất.
2. Tạo view Region với SUM(Sales), ghi lại hai mark North và South.
3. Thêm Category vào Columns, xác nhận view grain là Region + Category.
4. Tạo Sales by Region (FIXED) và quan sát giá trị lặp trên từng Category.
5. Tạo Average Sales per Customer bằng INCLUDE Customer và AVG.
6. Tạo Sales by Category bằng EXCLUDE Region; xác nhận Furniture = 750 và Technology = 700.
7. Lọc Category = Furniture bằng dimension filter thông thường; ghi kết quả của FIXED và INCLUDE.
8. Chuyển Category thành context filter; ghi lại kết quả FIXED.
9. Giải thích vì sao không nên SUM các giá trị FIXED/EXCLUDE bị lặp trên nhiều mark.
10. Đối chiếu mọi tổng với số kiểm soát nguồn.

### 12.1. Phần tự đối chiếu

- Source grain: 8 đơn hàng; tổng Sales = **1.450**.
- View Region: North **500**, South **950**.
- View Region + Category: North/Furniture **300**, North/Technology **200**, South/Furniture **450**, South/Technology **500**.
- FIXED Region: North **500**, South **950**, lặp theo Category.
- INCLUDE Customer, AVG theo Region: North **166,67**, South **475,00**.
- EXCLUDE Region: Furniture **750**, Technology **700**, lặp theo Region.
- Filter Category = Furniture thông thường: Sales North **300**, South **450**; FIXED Region vẫn **500** và **950**; INCLUDE trung bình khách hàng là **150** và **225**.
- Category = Furniture trong context: FIXED Region đổi thành North **300**, South **450**.

**Ghi nhớ:** Source grain mô tả một dòng dữ liệu đại diện cho điều gì; view grain mô tả một mark đại diện cho nhóm nào; LOD grain mô tả mức dimension mà biểu thức tính toán. FIXED khóa grain theo dimension được nêu, INCLUDE bổ sung dimension vào grain của view, còn EXCLUDE bỏ dimension khỏi grain của view. Đọc thứ tự lọc trước khi kết luận vì dimension filter thông thường chạy sau FIXED nhưng trước INCLUDE/EXCLUDE; context filter chạy trước FIXED.
