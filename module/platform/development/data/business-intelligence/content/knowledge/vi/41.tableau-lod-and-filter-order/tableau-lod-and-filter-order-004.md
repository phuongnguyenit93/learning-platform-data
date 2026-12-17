# So sánh từng nhóm với tổng khu vực bằng EXCLUDE

Trong **Business Intelligence (BI)**, người quản lý thường muốn biết một nhóm sản phẩm đóng góp bao nhiêu vào doanh thu của khu vực. Chỉ nhìn doanh thu của nhóm chưa đủ: 300 triệu VND có thể là phần lớn doanh thu của một khu vực nhỏ, nhưng chỉ là một phần của khu vực lớn hơn. Muốn so sánh đúng, báo cáo cần đặt doanh thu nhóm cạnh tổng doanh thu của khu vực tương ứng.

Trong Tableau, biểu thức **Level of Detail (LOD) EXCLUDE** cho phép tính một chỉ số ở mức chi tiết thấp hơn mức đang hiển thị trong worksheet. Khi view có cả **Region** và **Category**, biểu thức `{ EXCLUDE [Category] : SUM([Net Sales]) }` bỏ Category khỏi mức chi tiết, giữ Region và tính tổng doanh thu của từng khu vực. Giá trị tổng khu vực được lặp lại bên cạnh từng nhóm trong khu vực đó.

Bài học thuộc chương **Tableau LOD và thứ tự lọc** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là so sánh doanh thu từng nhóm với tổng khu vực bằng EXCLUDE, tính tỷ trọng đóng góp và hiểu cách thứ tự lọc ảnh hưởng đến mẫu số.

Sau bài học, bạn có thể:

- Giải thích EXCLUDE LOD và cách nó thay đổi mức chi tiết của view.
- Tạo LOD tính tổng doanh thu khu vực bằng cách loại Category.
- So sánh doanh thu từng Category với tổng khu vực và tính tỷ trọng.
- Xác định vì sao một giá trị LOD được lặp lại ở nhiều mark và nên tổng hợp bằng MIN hoặc AVG.
- Đọc thứ tự thực thi bộ lọc Tableau và biết dimension filter tác động đến EXCLUDE như thế nào.
- Phân biệt EXCLUDE với FIXED khi cần giữ tổng khu vực qua một bộ lọc nhóm.
- Đối soát kết quả theo khu vực, nhóm và tổng toàn bộ trước khi chia sẻ.

## 1. EXCLUDE LOD dùng để làm gì?

LOD là viết tắt của **Level of Detail**, tức mức chi tiết mà Tableau dùng để tính một biểu thức. Ba dạng LOD thường gặp:

- **FIXED:** tính ở mức dimension được chỉ định, không phụ thuộc các dimension khác đang có trong view.
- **INCLUDE:** thêm dimension vào mức chi tiết của view để tính ở mức chi tiết hơn.
- **EXCLUDE:** bỏ một hoặc nhiều dimension khỏi mức chi tiết của view để tính ở mức tổng quát hơn.

EXCLUDE phù hợp khi bạn muốn hiển thị một chỉ số chi tiết và một chỉ số tổng hợp cạnh nhau. Ví dụ, view đang hiển thị doanh thu theo khu vực và nhóm sản phẩm; EXCLUDE Category sẽ tính tổng doanh thu ở mức khu vực.

### 1.1. Cấu trúc biểu thức

```tableau
{ EXCLUDE [Dimension cần bỏ] : AGGREGATE([Measure]) }
```

Trong biểu thức:

- `EXCLUDE` chỉ định loại LOD.
- `[Dimension cần bỏ]` là dimension được loại khỏi mức chi tiết của view.
- Phần sau dấu hai chấm là phép tổng hợp, ví dụ `SUM([Net Sales])`.

Ví dụ:

```tableau
{ EXCLUDE [Category] : SUM([Net Sales]) }
```

Nếu view có `Region` và `Category`, biểu thức bỏ `Category` và tính doanh thu ở mức `Region`. Nếu view còn có một dimension khác như `Product`, dimension đó vẫn tham gia mức chi tiết. EXCLUDE chỉ bỏ đúng dimension được chỉ định; hãy kiểm tra các trường đang nằm trên Rows, Columns, Marks và Detail.

### 1.2. EXCLUDE không phải là xóa dữ liệu

EXCLUDE không xóa Category khỏi nguồn dữ liệu và cũng không loại các dòng sản phẩm khỏi phép tính theo cách lọc dữ liệu. Nó thay đổi mức chi tiết dùng để tính biểu thức LOD. Các dòng giao dịch vẫn tồn tại trong nguồn; doanh thu của chúng được tổng hợp ở mức khu vực.

Đó là lý do cùng một tổng khu vực có thể xuất hiện trên nhiều dòng Category trong worksheet.

## 2. Tình huống thực hành: tỷ trọng nhóm sản phẩm trong khu vực

Toàn bộ tên sản phẩm, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị `Net Sales` là **triệu VND**. Mỗi dòng là một dòng giao dịch sản phẩm.

### 2.1. Dữ liệu mẫu

| Line ID | Region | Category | Product | Net Sales |
|---|---|---|---|---:|
| N-01 | North | Furniture | Chair | 200 |
| N-02 | North | Furniture | Desk | 100 |
| N-03 | North | Accessories | Lamp | 80 |
| N-04 | North | Accessories | Mouse | 20 |
| S-01 | South | Furniture | Table | 200 |
| S-02 | South | Furniture | Chair | 100 |
| S-03 | South | Accessories | Lamp | 150 |
| S-04 | South | Accessories | Organizer | 150 |

### 2.2. Tính tổng theo nhóm và khu vực

| Region | Category | Category Sales |
|---|---|---:|
| North | Furniture | 300 |
| North | Accessories | 100 |
| South | Furniture | 300 |
| South | Accessories | 300 |

Tổng khu vực:

| Region | Regional Sales |
|---|---:|
| North | 400 |
| South | 600 |
| **Tổng toàn bộ** | **1.000** |

Tỷ trọng từng nhóm:

| Region | Category | Category Sales | Regional Sales | Category Share |
|---|---|---:|---:|---:|
| North | Furniture | 300 | 400 | 75% |
| North | Accessories | 100 | 400 | 25% |
| South | Furniture | 300 | 600 | 50% |
| South | Accessories | 300 | 600 | 50% |

North có tổng doanh thu 400 triệu VND; Furniture đóng góp 75%. South có tổng doanh thu 600 triệu VND; hai nhóm đóng góp ngang nhau, mỗi nhóm 50%.

Các số liệu này là kết quả chuẩn để kiểm tra biểu thức EXCLUDE.

## 3. Kết nối và chuẩn bị dữ liệu trong Tableau

1. Mở Tableau Desktop và kết nối tới file hoặc nguồn dữ liệu có các trường `Line ID`, `Region`, `Category`, `Product`, `Net Sales`.
2. Trên trang **Data Source**, kiểm tra preview có đủ tám dòng.
3. Đặt `Region`, `Category`, `Product`, `Line ID` thành Dimension.
4. Đặt `Net Sales` thành Number (Decimal) hoặc Number (Whole) tùy dữ liệu nguồn.
5. Xác nhận `Net Sales` không bị đọc thành String và không có giá trị Null ngoài dự kiến.
6. Mở một worksheet mới để xây bảng kiểm tra.

Trong ví dụ này, nguồn là một bảng phẳng nên chưa cần tạo Relationship. Với mô hình nhiều bảng, hãy bảo đảm Region và Category lọc đúng các dòng giao dịch trước khi đánh giá LOD.

## 4. Tạo EXCLUDE để tính tổng doanh thu khu vực

### 4.1. Tạo calculated field

Trong Tableau:

1. Chọn **Analysis → Create Calculated Field**.
2. Đặt tên **Regional Sales (Exclude Category)**.
3. Nhập biểu thức:

```tableau
{ EXCLUDE [Category] : SUM([Net Sales]) }
```

4. Nhấn **OK**.

Biểu thức này bỏ Category khỏi mức chi tiết và giữ các dimension còn lại trong view. Khi view có Region và Category, kết quả là tổng doanh thu của từng Region.

### 4.2. Tạo worksheet để quan sát LOD

Đặt các trường:

- **Rows:** `Region`, sau đó `Category`.
- **Text** trên Marks: `SUM(Net Sales)`.
- Kéo **Regional Sales (Exclude Category)** vào Text.

Tableau có thể tự gán phép tổng hợp cho trường LOD khi đưa vào view. Chọn **Measure → Minimum (MIN)** để mỗi mark hiển thị một tổng khu vực ổn định.

Kết quả mong đợi:

| Region | Category | SUM(Net Sales) | MIN(Regional Sales - EXCLUDE) |
|---|---|---:|---:|
| North | Furniture | 300 | 400 |
| North | Accessories | 100 | 400 |
| South | Furniture | 300 | 600 |
| South | Accessories | 300 | 600 |

Giá trị 400 được lặp lại ở hai nhóm của North; giá trị 600 được lặp lại ở hai nhóm của South. Đây là hành vi đúng: mỗi nhóm đang được so sánh với tổng khu vực chứa nó.

### 4.3. Vì sao dùng MIN thay vì SUM?

LOD khu vực có cùng giá trị trên các dòng chi tiết thuộc khu vực đó. Khi Tableau tổng hợp trường LOD trong mark Category, dùng `MIN` hoặc `AVG` sẽ lấy lại giá trị tổng khu vực. Dùng `SUM` có thể cộng lặp tổng khu vực theo số dòng giao dịch bên dưới mark và làm mẫu số lớn hơn thực tế.

Trong mô hình ví dụ:

- North có tổng 400; MIN của các giá trị LOD lặp trong nhóm là 400.
- South có tổng 600; MIN của các giá trị LOD lặp trong nhóm là 600.

`MIN` là lựa chọn dễ đọc cho mẫu này. `AVG` cũng có thể trả cùng kết quả nếu tất cả các dòng trong mark đều mang cùng giá trị LOD. Không dùng `SUM` chỉ vì trường có biểu tượng số.

## 5. Tính tỷ trọng từng nhóm trong tổng khu vực

Tạo calculated field mới tên **Category Share of Region**:

```tableau
SUM([Net Sales]) /
MIN([Regional Sales (Exclude Category)])
```

Đặt định dạng số của field thành **Percentage** với hai chữ số thập phân.

Kéo `Category Share of Region` vào Text hoặc Columns. Kết quả:

| Region | Category | Category Sales | Regional Sales | Category Share |
|---|---|---:|---:|---:|
| North | Furniture | 300 | 400 | 75,00% |
| North | Accessories | 100 | 400 | 25,00% |
| South | Furniture | 300 | 600 | 50,00% |
| South | Accessories | 300 | 600 | 50,00% |

### 5.1. Tính phần doanh thu còn lại trong khu vực

Nếu muốn biết các nhóm còn lại tạo ra bao nhiêu doanh thu, tạo field **Other Category Sales in Region**:

```tableau
MIN([Regional Sales (Exclude Category)]) -
SUM([Net Sales])
```

Ví dụ:

- Với North/Furniture, nhóm khác đóng góp 400 − 300 = 100.
- Với North/Accessories, nhóm khác đóng góp 400 − 100 = 300.
- Với South/Furniture, nhóm khác đóng góp 600 − 300 = 300.
- Với South/Accessories, nhóm khác đóng góp 600 − 300 = 300.

Tên field là “Other Category Sales” vì nó biểu thị phần còn lại ngoài Category đang hiển thị trong khu vực. Không nhầm nó với doanh thu bị thiếu hoặc giao dịch chưa phân loại.

### 5.2. Xử lý mẫu số bằng 0

Nếu có khu vực không phát sinh doanh thu, tỷ trọng không xác định. Có thể tạo công thức an toàn:

```tableau
IF MIN([Regional Sales (Exclude Category)]) = 0 THEN
    NULL
ELSE
    SUM([Net Sales]) /
    MIN([Regional Sales (Exclude Category)])
END
```

Không thay tỷ trọng chưa xác định bằng 0 nếu điều đó có thể khiến người xem hiểu rằng nhóm có doanh thu bằng 0%.

## 6. Đọc thứ tự lọc của Tableau

LOD cần được hiểu cùng **order of operations** (thứ tự thực thi bộ lọc) của Tableau. Thứ tự chính thường được trình bày như sau:

1. Extract filters.
2. Data source filters.
3. Context filters.
4. FIXED LOD expressions.
5. Dimension filters.
6. INCLUDE và EXCLUDE LOD expressions.
7. Measure filters.
8. Table calculation filters.

Thứ tự này giải thích vì sao một bộ lọc có thể thay đổi kết quả EXCLUDE hoặc chỉ ẩn mark sau khi EXCLUDE đã tính xong.

### 6.1. EXCLUDE được tính sau dimension filters

EXCLUDE được đánh giá sau các dimension filters. Do đó, dimension filter có thể loại một phần dữ liệu trước khi EXCLUDE tính tổng.

Ví dụ, view đang có Region và Category. Nếu thêm dimension filter `Category = Furniture`, các dòng Accessories bị loại trước khi EXCLUDE chạy. Kết quả:

| Region | Category hiển thị | Category Sales | Regional Sales (EXCLUDE) | Share |
|---|---|---:|---:|---:|
| North | Furniture | 300 | 300 | 100% |
| South | Furniture | 300 | 300 | 100% |

Mẫu số giờ chỉ là doanh thu Furniture còn lại sau lọc, không còn là tổng khu vực ban đầu. Đây không phải lỗi tính toán; nó phản ánh thứ tự lọc của EXCLUDE.

### 6.2. Context filter cũng ảnh hưởng EXCLUDE

Context filters được áp dụng trước INCLUDE/EXCLUDE. Nếu đặt Category thành context filter và chỉ giữ Furniture, EXCLUDE cũng chỉ nhìn thấy dữ liệu Furniture. Vì vậy, chuyển một filter thành context **không** giúp giữ mẫu số toàn bộ Category khi dùng EXCLUDE.

Một filter Region được áp dụng trước EXCLUDE sẽ giới hạn dữ liệu trong khu vực đã chọn. Đây thường là hành vi mong muốn: khi chọn North, tổng khu vực cần là 400 chứ không phải tổng cả hai khu vực.

### 6.3. Measure filter và table calculation filter

Measure filters và table calculation filters được áp dụng sau EXCLUDE trong thứ tự thông thường. Chúng có thể lọc các mark đang hiển thị sau khi giá trị LOD đã được tính.

Khi mục tiêu là ẩn một số mark Category nhưng vẫn giữ tổng khu vực tính từ toàn bộ Category, cần chọn cơ chế lọc phù hợp và kiểm tra thứ tự thực thi. Không giả định mọi loại filter đều có cùng tác động lên LOD.

## 7. Khi nào nên dùng FIXED thay cho EXCLUDE?

EXCLUDE phù hợp khi mẫu số cần phản ánh các dimension filters đang tác động lên view. Nhưng có tình huống người phân tích muốn lọc để chỉ hiển thị một Category mà vẫn so sánh Category đó với **tổng doanh thu ban đầu của toàn khu vực**, bao gồm cả các nhóm đang bị ẩn.

Khi đó, có thể dùng FIXED ở mức Region:

```tableau
{ FIXED [Region] : SUM([Net Sales]) }
```

Đặt tên field là **Regional Sales (Fixed)**. Tạo tỷ trọng:

```tableau
SUM([Net Sales]) /
MIN([Regional Sales (Fixed)])
```

Với dimension filter `Category = Furniture`:

| Region | Category hiển thị | Category Sales | EXCLUDE Regional Sales | FIXED Regional Sales | Share với FIXED |
|---|---|---:|---:|---:|---:|
| North | Furniture | 300 | 300 | 400 | 75% |
| South | Furniture | 300 | 300 | 600 | 50% |

FIXED được tính trước dimension filters thông thường, nên mẫu số vẫn giữ doanh thu khu vực từ cả hai nhóm. Tuy nhiên, **context filters được áp dụng trước FIXED**; nếu Category được chuyển thành context filter, FIXED cũng sẽ chỉ tính trên các dòng còn lại.

Chọn theo câu hỏi nghiệp vụ:

- Muốn tổng khu vực phản ánh phạm vi dữ liệu sau dimension filters: dùng **EXCLUDE**.
- Muốn tổng khu vực không đổi khi dùng dimension filter thông thường để giới hạn Category đang hiển thị: cân nhắc **FIXED [Region]**.
- Muốn lọc mark sau khi LOD đã tính: cân nhắc table calculation filter nếu phù hợp với thiết kế view.

Không thay EXCLUDE bằng FIXED chỉ vì một công thức cho ra kết quả mong muốn ở một worksheet. Hãy xác định rõ bộ lọc nào cần ảnh hưởng đến mẫu số.

## 8. Xây worksheet so sánh doanh thu và tỷ trọng

Sau khi tạo các calculated fields, có thể xây hai worksheet.

### 8.1. Bảng đối chiếu

Tạo worksheet **Category vs Region Total**:

- Rows: `Region`, `Category`.
- Columns hoặc Text: `SUM([Net Sales])`.
- Text hoặc Tooltip: `MIN([Regional Sales (Exclude Category)])`.
- Tooltip: `Category Share of Region`.

Bảng cho người xem thấy doanh thu nhóm và tổng khu vực cạnh nhau. Dùng định dạng tiền tệ cùng đơn vị triệu VND cho cả hai trường.

### 8.2. Biểu đồ tỷ trọng

Tạo worksheet **Category Share within Region**:

- Rows: `Region`, `Category`.
- Columns: `Category Share of Region`.
- Marks: Bar.
- Label: `Category Share of Region`.
- Tooltip: `SUM([Net Sales])` và `MIN([Regional Sales (Exclude Category)])`.

Trục phần trăm nên có cùng thang đo từ 0% đến 100% để so sánh các nhóm giữa khu vực. Có thể sắp xếp Category theo tỷ trọng giảm dần trong từng Region.

### 8.3. Bộ lọc khu vực

Kéo `Region` vào Filters và chọn **Show Filter**. Khi chọn North, view chỉ còn các nhóm của North và mẫu số EXCLUDE tương ứng là 400. Khi chọn South, mẫu số là 600.

Nếu dashboard có nhiều worksheet, dùng **Apply to Worksheets** để thống nhất phạm vi lọc. Kiểm tra từng sheet có dùng cùng nguồn và cùng định nghĩa Region hay không.

## 9. Xử lý tổng phụ và tổng toàn bộ

Tỷ trọng Category trong Region là một chỉ số **không cộng trực tiếp** giữa các dòng. Trong ví dụ:

- North: 75% + 25% = 100%.
- South: 50% + 50% = 100%.
- Không cộng 100% của North với 100% của South thành một tỷ lệ tổng 200%.

Một Grand Total cho công thức `SUM([Net Sales]) / MIN([Regional Sales (Exclude Category)])` có thể không có ý nghĩa vì tại dòng tổng, MIN có thể lấy mẫu số nhỏ nhất giữa các khu vực thay vì tổng doanh thu của tất cả khu vực. Ví dụ này sẽ không cho tỷ lệ tổng đúng.

Vì vậy:

- Có thể giữ subtotal ở cấp Region nếu Tableau tính đúng tỷ lệ 100% cho mỗi khu vực.
- Ẩn Grand Total cho cột tỷ trọng nếu không có định nghĩa tổng riêng.
- Nếu cần tỷ trọng toàn công ty, tạo một phép tính ở cấp toàn công ty với mẫu số được định nghĩa riêng, không tái sử dụng máy móc mẫu số Region.

Luôn kiểm tra cách Tableau tính subtotal và grand total trong worksheet thực tế; không mặc định tỷ lệ phần trăm có thể cộng như doanh thu.

## 10. Lỗi thường gặp khi dùng EXCLUDE

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tổng khu vực bằng doanh thu Category | Category filter đã loại các nhóm khác trước khi EXCLUDE chạy. | Kiểm tra thứ tự lọc; nếu cần mẫu số không đổi, cân nhắc FIXED hoặc table calc filter. |
| Tổng khu vực bị nhân lên nhiều lần | Dùng SUM cho LOD lặp lại trên các dòng chi tiết. | Dùng MIN hoặc AVG ở mức mark phù hợp. |
| Kết quả thay đổi khi thêm Product vào Detail | Product vẫn nằm trong mức chi tiết sau khi chỉ EXCLUDE Category. | Bỏ Product khỏi view hoặc loại thêm dimension cần bỏ trong biểu thức. |
| EXCLUDE trả kết quả giống SUM(Net Sales) | Category không nằm trong view hoặc không tạo mức chi tiết cần thiết. | Đưa Category vào Rows/Columns và kiểm tra dimension trong LOD. |
| Bộ lọc Region làm thay đổi tổng khu vực | Region filter được áp dụng trước EXCLUDE. | Đây thường là kết quả đúng; xác định phạm vi so sánh mong muốn. |
| Context filter không giữ được tổng đầy đủ | Context filter chạy trước EXCLUDE. | Không chuyển Category filter thành context nếu muốn giữ mọi Category trong mẫu số EXCLUDE. |
| Grand Total của tỷ trọng không hợp lý | Tỷ trọng theo khu vực bị tổng hợp ở cấp toàn bộ view. | Ẩn Grand Total hoặc tạo phép tính tổng riêng. |
| Tỷ trọng lớn hơn 100% | Tử số và mẫu số đang ở hai phạm vi lọc khác nhau hoặc có dữ liệu bị nhân bản. | Kiểm tra filter context, quan hệ dữ liệu và mức chi tiết LOD. |

## 11. Bài tập thực hành

Dùng tám dòng dữ liệu mẫu ở mục 2. Đơn vị Net Sales là triệu VND. Hãy tạo worksheet có Region và Category, sau đó tạo EXCLUDE LOD để so sánh doanh thu nhóm với tổng khu vực.

Tự thực hiện trước khi xem đáp án:

1. Tạo calculated field `Regional Sales (Exclude Category)` bằng `{ EXCLUDE [Category] : SUM([Net Sales]) }`.
2. Đặt Region và Category trên Rows. Đưa SUM(Net Sales) và MIN(Regional Sales - EXCLUDE) vào view.
3. Tính Category Share of Region.
4. Tính tỷ trọng Furniture và Accessories ở North.
5. Tính tỷ trọng Furniture và Accessories ở South.
6. Thêm dimension filter Category chỉ giữ Furniture. Giải thích vì sao EXCLUDE Regional Sales thay đổi.
7. Tạo FIXED Regional Sales ở mức Region và lặp lại phép lọc Furniture. So sánh mẫu số.
8. Giải thích vì sao MIN phù hợp hơn SUM cho trường Regional Sales - EXCLUDE trong từng mark.
9. Nêu vì sao Grand Total của tỷ trọng không nên được cộng trực tiếp.
10. Nếu Product được thêm vào Detail, giải thích vì sao EXCLUDE Category có thể không còn trả tổng toàn khu vực.

### Đáp án tự đối chiếu

1. `{ EXCLUDE [Category] : SUM([Net Sales]) }`.
2. North/Furniture: 300 và 400; North/Accessories: 100 và 400; South/Furniture: 300 và 600; South/Accessories: 300 và 600.
3. `SUM([Net Sales]) / MIN([Regional Sales (Exclude Category)])`.
4. North/Furniture = 300 / 400 = **75%**; North/Accessories = 100 / 400 = **25%**.
5. South/Furniture = 300 / 600 = **50%**; South/Accessories = 300 / 600 = **50%**.
6. Dimension filter chạy trước EXCLUDE, nên chỉ Furniture còn lại; tổng khu vực của North và South lần lượt trở thành 300 và 300.
7. FIXED Regional Sales vẫn là 400 ở North và 600 ở South khi Category là dimension filter thông thường; tỷ trọng Furniture lần lượt là 75% và 50%.
8. LOD khu vực được lặp trên các dòng chi tiết của mark; MIN lấy lại một giá trị khu vực, còn SUM có thể cộng lặp giá trị đó.
9. Tỷ trọng theo từng khu vực có mẫu số khác nhau và không phải số liệu cộng được; Grand Total cần một mẫu số tổng riêng.
10. EXCLUDE chỉ bỏ Category; Product vẫn là dimension còn lại trong mức chi tiết nên kết quả có thể là doanh thu theo Region và Product, không phải tổng Region thuần.

## 12. Checklist trước khi chia sẻ phân tích LOD

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Câu hỏi nghiệp vụ** | Xác định rõ đang so sánh Category với tổng Region nào. |
| **View** | Region và Category nằm trong view; các dimension bổ sung đã được kiểm tra. |
| **LOD** | EXCLUDE chỉ bỏ đúng dimension cần bỏ. |
| **Tổng hợp LOD** | Dùng MIN/AVG phù hợp; không cộng lặp bằng SUM. |
| **Tỷ trọng** | Tử số và mẫu số cùng đơn vị, cùng phạm vi lọc dự kiến. |
| **Filter order** | Biết dimension/context filters tác động đến EXCLUDE trước khi tính. |
| **FIXED** | Chỉ dùng khi cần bỏ qua dimension filters thông thường và hiểu ảnh hưởng của context filters. |
| **Tổng phụ** | Kiểm tra subtotal theo Region; không cộng tỷ trọng giữa các khu vực. |
| **Đối soát** | North = 400; South = 600; tổng toàn bộ = 1.000 triệu VND. |
| **Bàn giao** | Ghi rõ định nghĩa mẫu số và các filter đang ảnh hưởng đến chỉ số. |

**Ghi nhớ:** Khi view có Region và Category, `{ EXCLUDE [Category] : SUM([Net Sales]) }` tính doanh thu ở mức Region và lặp tổng khu vực bên cạnh từng Category. Dùng MIN hoặc AVG để lấy lại giá trị LOD ở từng mark, rồi chia doanh thu nhóm cho tổng khu vực để có tỷ trọng. EXCLUDE được tính sau dimension filters và context filters; nếu lọc Category, mẫu số cũng thay đổi. Hãy chọn EXCLUDE hay FIXED theo đúng phạm vi so sánh, kiểm tra subtotal và không cộng trực tiếp các tỷ trọng ở Grand Total.
