# Dùng bộ lọc, pivot và table calculation để kiểm tra tỷ trọng theo nhóm

Trong **Business Intelligence (BI)**, báo cáo tỷ trọng giúp người quản lý biết mỗi nhóm sản phẩm đóng góp bao nhiêu vào doanh thu của khu vực, tháng hoặc toàn doanh nghiệp. Một tỷ lệ chỉ có ý nghĩa khi tử số và mẫu số dùng cùng phạm vi dữ liệu. Nếu bộ lọc làm thay đổi phạm vi mà người lập báo cáo không nhận ra, tỷ trọng có thể trông hợp lý nhưng trả lời sai câu hỏi.

Trong Looker Explore, người phân tích có thể chọn trường, đặt bộ lọc, pivot một dimension thành cột và tạo **table calculation** để tính tỷ trọng ngay trên kết quả truy vấn. Pivot thay đổi cách trình bày bảng; table calculation tính trên tập kết quả đã được Looker trả về. Vì vậy, cần hiểu bộ lọc nào tác động trước khi tính và cách phép tính nhìn thấy các cột pivot.

Bài học thuộc chương **Khám phá dữ liệu trong Looker** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là dùng bộ lọc, pivot và table calculation để kiểm tra tỷ trọng theo nhóm, đối chiếu kết quả theo khu vực và tháng, đồng thời nhận biết khi nào mẫu số đã thay đổi.

Sau bài học, bạn có thể:

- Chọn dimension và measure phù hợp trong Looker Explore.
- Dùng bộ lọc thời gian, khu vực và nhóm để giới hạn phạm vi phân tích.
- Pivot một dimension để so sánh các nhóm theo từng cột.
- Dùng hàm **percent_of_total** để tính tỷ trọng trên toàn bộ kết quả.
- Dùng hàm pivot-aware như **pivot_column** để tính tỷ trọng trong từng cột pivot.
- Phân biệt bộ lọc truy vấn với bộ lọc table calculation.
- Đối soát tổng hàng, tổng cột, tỷ trọng và mẫu số trước khi chia sẻ kết quả.

## 1. Tình huống thực hành: tỷ trọng doanh thu theo nhóm và khu vực

Toàn bộ tên khu vực, nhóm sản phẩm, giao dịch và số liệu dưới đây là **giả định để học**. Đơn vị doanh thu là **triệu VND**. Mỗi dòng đại diện cho tổng doanh thu của một nhóm sản phẩm trong một khu vực ở một tháng.

Nhóm kinh doanh muốn trả lời:

1. Mỗi nhóm sản phẩm đóng góp bao nhiêu phần trăm doanh thu của từng khu vực?
2. Tỷ trọng có thay đổi giữa tháng 01 và tháng 02 không?
3. Nếu chỉ lọc một nhóm sản phẩm, mẫu số của tỷ trọng có còn là tổng khu vực ban đầu không?

### 1.1. Dữ liệu mẫu

| Month | Region | Category | Net Sales |
|---|---|---|---:|
| 2026-01 | North | Furniture | 100 |
| 2026-01 | North | Accessories | 50 |
| 2026-01 | North | Supplies | 50 |
| 2026-01 | South | Furniture | 100 |
| 2026-01 | South | Accessories | 50 |
| 2026-01 | South | Supplies | 50 |
| 2026-02 | North | Furniture | 200 |
| 2026-02 | North | Accessories | 50 |
| 2026-02 | North | Supplies | 50 |
| 2026-02 | South | Furniture | 200 |
| 2026-02 | South | Accessories | 100 |
| 2026-02 | South | Supplies | 100 |

### 1.2. Tổng doanh thu theo khu vực

| Region | Furniture | Accessories | Supplies | Regional Total |
|---|---:|---:|---:|---:|
| North | 300 | 100 | 100 | **500** |
| South | 300 | 150 | 150 | **600** |
| **Tổng** | **600** | **250** | **250** | **1.100** |

Tỷ trọng theo từng khu vực:

| Region | Furniture | Accessories | Supplies | Tổng tỷ trọng |
|---|---:|---:|---:|---:|
| North | 60% | 20% | 20% | **100%** |
| South | 50% | 25% | 25% | **100%** |

North có doanh thu 500 triệu VND; Furniture chiếm 60%. South có doanh thu 600 triệu VND; Furniture chiếm 50%.

### 1.3. Tổng theo tháng

| Month | Furniture | Accessories | Supplies | Total |
|---|---:|---:|---:|---:|
| 2026-01 | 200 | 100 | 100 | **400** |
| 2026-02 | 400 | 150 | 150 | **700** |
| **Tổng** | **600** | **250** | **250** | **1.100** |

Tỷ trọng Furniture tăng từ 50% trong tháng 01 lên khoảng 57,14% trong tháng 02. Đây là số kiểm soát để đối chiếu Explore và table calculation.

## 2. Chọn trường trong Looker Explore

Mở Explore được xây dựng trên dữ liệu bán hàng. Tên trường thực tế phụ thuộc LookML model của tổ chức; trong ví dụ, giả sử Explore có:

| Trường trong Explore | Loại | Vai trò |
|---|---|---|
| orders.order_date_month | Dimension group timeframe | Lọc tháng |
| orders.region | Dimension | Phân nhóm khu vực |
| orders.category | Dimension | Phân nhóm sản phẩm |
| orders.total_sales | Measure | Tổng doanh thu |

Nếu Explore của bạn đặt tên khác, chọn trường tương đương đã được chủ sở hữu mô hình định nghĩa. Không chọn một dimension có tên gần giống nhưng khác grain hoặc khác định nghĩa doanh thu.

### 2.1. Chạy truy vấn nền

Trong field picker:

1. Mở nhóm trường Orders.
2. Chọn **Order Date Month**.
3. Chọn **Region**.
4. Chọn **Category**.
5. Chọn measure **Total Sales**.
6. Nhấn **Run**.

Kết quả cần có 12 tổ hợp tháng, khu vực và nhóm trong dữ liệu mẫu. Nếu kết quả thiếu tổ hợp hoặc doanh thu không khớp, kiểm tra filter mặc định, quan hệ trong Explore và cách định nghĩa measure trước khi tạo tỷ trọng.

### 2.2. Kiểm tra grain của kết quả

Trong ví dụ, mỗi tổ hợp Month + Region + Category có một giá trị doanh thu. Nếu nguồn giao dịch có nhiều dòng cho cùng tổ hợp, measure Total Sales phải tổng hợp chúng về một giá trị. Không đếm số dòng kết quả rồi coi đó là số đơn hoặc số sản phẩm.

Hãy ghi rõ:

- Dimension đang nhóm dữ liệu.
- Measure đang được cộng.
- Kỳ dữ liệu đang chọn.
- Bộ lọc mặc định của Explore hoặc dashboard.

## 3. Dùng bộ lọc để giới hạn phạm vi

Bộ lọc trong Explore giới hạn dữ liệu truy vấn trước khi table calculation được tính. Vì vậy, bộ lọc có thể thay đổi cả tử số và mẫu số của tỷ trọng.

### 3.1. Lọc khoảng thời gian

Thêm filter **Order Date Month** và chọn khoảng từ **2026-01** đến **2026-02**. Với dữ liệu mẫu, đây là toàn bộ hai tháng trong tập dữ liệu.

Kiểm tra:

- Tháng 01: 400 triệu VND.
- Tháng 02: 700 triệu VND.
- Tổng hai tháng: 1.100 triệu VND.

Nếu chọn riêng tháng 01, kết quả phải có tổng 400 triệu VND. Nếu chọn riêng tháng 02, tổng phải là 700 triệu VND.

### 3.2. Lọc khu vực

Thêm filter **Region**:

- Chọn North: tổng doanh thu còn 500 triệu VND.
- Chọn South: tổng doanh thu còn 600 triệu VND.
- Chọn cả hai: tổng doanh thu là 1.100 triệu VND.

Filter Region giới hạn những khu vực được đưa vào kết quả. Nếu chỉ chọn North, không được dùng doanh thu South trong mẫu số của tỷ trọng North.

### 3.3. Lọc Category và tác động đến mẫu số

Nếu thêm filter **Category = Furniture**, kết quả truy vấn chỉ còn doanh thu Furniture:

| Region | Furniture Sales sau lọc |
|---|---:|
| North | 300 |
| South | 300 |

Nếu sau đó tính percent_of_total trên kết quả đã lọc, tỷ trọng Furniture sẽ là **100%** trong tập dữ liệu còn lại. Đây là tỷ trọng của Furniture trong dữ liệu đã lọc, không phải tỷ trọng Furniture trong tổng khu vực ban đầu.

Đây là lỗi diễn giải thường gặp: bộ lọc Category đã loại Accessories và Supplies trước khi table calculation chạy, nên mẫu số không còn bao gồm hai nhóm đó.

## 4. Pivot Region để so sánh các nhóm cạnh nhau

Pivot chuyển các giá trị của một dimension thành các cột. Nó thay đổi bố cục kết quả để người dùng so sánh thuận tiện hơn; pivot không thay đổi dữ liệu gốc hoặc tự tính tỷ trọng.

### 4.1. Thao tác pivot

1. Trong bảng kết quả Explore, tìm dimension **Region**.
2. Mở menu trường hoặc biểu tượng bánh răng bên cạnh trường.
3. Chọn **Pivot**.
4. Giữ **Category** làm hàng và **Total Sales** làm measure.
5. Nhấn **Run** nếu Looker yêu cầu chạy lại truy vấn.

Tên menu có thể thay đổi theo phiên bản Looker hoặc giao diện. Kết quả mong muốn là mỗi Region trở thành một cột; Category vẫn là các hàng.

### 4.2. Kết quả sau pivot

| Category | North Total Sales | South Total Sales |
|---|---:|---:|
| Furniture | 300 | 300 |
| Accessories | 100 | 150 |
| Supplies | 100 | 150 |
| **Tổng cột** | **500** | **600** |

Bảng pivot giúp nhìn thấy Furniture có doanh thu bằng nhau ở hai khu vực, trong khi tổng doanh thu khu vực khác nhau. Muốn so sánh tỷ trọng, cần thêm table calculation theo từng cột pivot.

### 4.3. Pivot không phải là Group

Pivot chỉ xoay chiều hiển thị của dimension. Nó không gom nhiều giá trị Category thành một nhóm mới, không loại dòng trùng và không thay đổi grain của dữ liệu nguồn. Nếu cần gộp nhiều giá trị nghiệp vụ, phải xử lý ở mô hình hoặc dùng trường phân loại phù hợp.

## 5. Tính tỷ trọng trên toàn bộ kết quả bằng percent_of_total

Nếu chỉ cần tỷ trọng của mỗi Category trong tổng doanh thu của toàn bộ kết quả, tạo table calculation:

```text
percent_of_total(${orders.total_sales})
```

Để bảng kết quả đúng grain cho phép tính này, giữ **Category** và **Total Sales** trong các trường kết quả; bỏ **Month** và **Region** khỏi dimension đang hiển thị. Nếu cần giới hạn kỳ hoặc khu vực, đặt Month và Region ở khu vực Filters. Như vậy mỗi Category có một dòng doanh thu tổng trong phạm vi lọc đã chọn.

Trong đó FIELD là measure Total Sales của Explore. Với tên trường minh họa, Looker sẽ chèn tham chiếu orders.total_sales vào biểu thức.

Đặt tên calculation là **Share of Overall Sales** và định dạng thành Percentage.

Với dữ liệu mẫu không lọc khu vực:

| Category | Total Sales | Share of Overall Sales |
|---|---:|---:|
| Furniture | 600 | 54,55% |
| Accessories | 250 | 22,73% |
| Supplies | 250 | 22,73% |
| **Tổng** | **1.100** | **100%** |

Phép tính này dùng tổng toàn bộ kết quả đang được trả về làm mẫu số. Nếu filter Region hoặc Month thay đổi, tổng kết quả thay đổi và tỷ trọng được tính lại trong phạm vi mới.

**Lưu ý:** percent_of_total trả lời câu hỏi tỷ trọng trên tổng kết quả hiện tại. Khi cần tỷ trọng trong từng cột Region sau pivot, hãy dùng phép tính có nhận biết cột pivot như phần tiếp theo.

## 6. Tính tỷ trọng trong từng cột pivot

Với bảng đã pivot Region thành các cột, mục tiêu là tính doanh thu Category chia cho tổng doanh thu của chính Region đó. Không dùng một mẫu số chung cho cả North và South.

Đối với tỷ trọng theo Region trong một giai đoạn, giữ **Category** làm hàng, **Region** làm pivot và đặt **Month** ở Filters. Không giữ Month như một dimension hàng/cột nếu mục tiêu là một tỷ trọng tổng cho toàn bộ giai đoạn được chọn.

### 6.1. Tạo table calculation theo cột

Thêm table calculation tùy chỉnh với công thức:

```text
if(
  sum(pivot_column(${orders.total_sales})) = 0,
  null,
  ${orders.total_sales} / sum(pivot_column(${orders.total_sales}))
)
```

Đặt tên **Category Share within Region** và định dạng kết quả thành Percentage.

Trong công thức:

- FIELD là measure Total Sales.
- pivot_column(FIELD) lấy các giá trị của measure theo các hàng trong cột pivot hiện tại.
- sum(...) cộng các giá trị đó để tạo tổng của Region đang xét.
- Giá trị tại ô hiện tại được chia cho tổng cột tương ứng.
- Điều kiện mẫu số bằng 0 trả về null để tránh phép chia không xác định.

Tên trường minh họa là orders.total_sales. Trong giao diện Table Calculation, chọn measure từ danh sách trường để Looker chèn tham chiếu chính xác.

### 6.2. Kết quả cần đạt

| Category | North Sales | North Share | South Sales | South Share |
|---|---:|---:|---:|---:|
| Furniture | 300 | **60%** | 300 | **50%** |
| Accessories | 100 | **20%** | 150 | **25%** |
| Supplies | 100 | **20%** | 150 | **25%** |
| **Tổng** | **500** | **100%** | **600** | **100%** |

Kiểm tra:

- Tổng North Share = 100%.
- Tổng South Share = 100%.
- North/Furniture = 300 / 500 = 60%.
- South/Furniture = 300 / 600 = 50%.

Nếu cả hai khu vực đều hiển thị Furniture là 50% hoặc cùng một tỷ lệ, hãy kiểm tra mẫu số có đang dùng tổng toàn bảng thay vì tổng cột pivot hay không.

### 6.3. Vì sao phải dùng hàm pivot-aware?

Sau pivot, mỗi cột là một lát cắt riêng của dữ liệu. Hàm pivot_column cho table calculation biết cần xem các giá trị theo chiều dọc trong cột hiện tại. Điều này giúp tạo mẫu số theo từng khu vực.

Nếu dùng percent_of_total trong trường hợp cần tỷ trọng riêng từng Region, kết quả có thể biểu diễn tỷ trọng trên tổng kết quả thay vì mẫu số riêng của cột. Hãy kiểm tra kết quả bằng phép chia tay trên ít nhất một khu vực trước khi sử dụng.

## 7. Bộ lọc và table calculation có thứ tự khác nhau

Để đọc tỷ trọng đúng, phân biệt hai loại thao tác:

- **Explore filter:** giới hạn dữ liệu truy vấn; các dòng bị loại không tham gia table calculation.
- **Table calculation:** tính trên tập kết quả mà Looker đã trả về; không chạy lại phép tổng hợp ở cơ sở dữ liệu cho từng ô.

### 7.1. Khi lọc Region

Nếu chỉ chọn North, truy vấn chỉ trả về dữ liệu North. Công thức tỷ trọng trong cột pivot lúc này có một cột North và kết quả vẫn là 60%, 20%, 20%.

Nếu chỉ chọn South, kết quả là 50%, 25%, 25%.

Đây là hành vi mong muốn vì mẫu số cần theo khu vực được chọn.

### 7.2. Khi lọc Category trước table calculation

Nếu dùng Explore filter để chỉ giữ Furniture, dữ liệu Accessories và Supplies không được trả về. Table calculation chỉ còn Furniture:

| Region | Furniture Sales | Share sau Explore filter |
|---|---:|---:|
| North | 300 | 100% |
| South | 300 | 100% |

Tỷ trọng 100% không có nghĩa Furniture chiếm toàn bộ doanh thu khu vực ban đầu. Nó chỉ chiếm toàn bộ tập dữ liệu còn lại sau filter.

### 7.3. Khi chỉ muốn ẩn hàng sau khi tính

Nếu mục tiêu là tính tỷ trọng trên tất cả Category nhưng chỉ hiển thị một số hàng, hãy phân biệt filter truy vấn với table calculation filter hoặc thao tác ẩn hàng ở lớp kết quả/hiển thị nếu giao diện hỗ trợ. Bộ lọc table calculation được áp dụng sau khi phép tính trên kết quả đã chạy, nên có thể giữ mẫu số ban đầu trong khi ẩn một số hàng.

Trước khi bàn giao, thử một trường hợp có số kiểm soát rõ ràng: Furniture ở North phải là 60% nếu mẫu số còn bao gồm Accessories và Supplies. Nếu kết quả thành 100%, phạm vi dữ liệu đã bị giới hạn trước khi tính.

## 8. Kiểm tra tỷ trọng theo tháng

Bỏ pivot Region hoặc giữ Region làm một dimension phân nhóm, sau đó thêm Month để xem tỷ trọng theo từng tháng.

Tổng theo tháng:

| Month | Furniture | Accessories | Supplies | Total |
|---|---:|---:|---:|---:|
| 2026-01 | 200 | 100 | 100 | 400 |
| 2026-02 | 400 | 150 | 150 | 700 |

Tỷ trọng toàn bộ khu vực trong mỗi tháng:

| Month | Furniture Share | Accessories Share | Supplies Share |
|---|---:|---:|---:|
| 2026-01 | 50,00% | 25,00% | 25,00% |
| 2026-02 | 57,14% | 21,43% | 21,43% |

Nếu cần tỷ trọng theo từng khu vực **và** từng tháng, giữ Month và Region trong kết quả rồi thiết kế phép tính sao cho mẫu số là tổng Category trong đúng cặp Month + Region. Có thể dùng Region làm pivot, lọc một tháng tại một thời điểm, hoặc tạo phép tính/Explore riêng theo grain mong muốn. Đừng dùng một table calculation có mẫu số toàn bảng nếu câu hỏi yêu cầu mẫu số theo từng tháng và khu vực.

## 9. Đối soát trước khi chia sẻ

Table calculation chạy trên kết quả truy vấn, vì vậy giới hạn dòng, pivot và thứ tự sắp xếp có thể ảnh hưởng cách đọc kết quả. Trước khi chia sẻ:

1. Kiểm tra tổng doanh thu chưa pivot là **1.100 triệu VND**.
2. Kiểm tra North = **500 triệu VND**, South = **600 triệu VND**.
3. Kiểm tra Furniture = **600**, Accessories = **250**, Supplies = **250 triệu VND**.
4. Kiểm tra mỗi cột Region có tỷ trọng cộng lại thành **100%**.
5. Kiểm tra filter Month và Region đang chọn đúng phạm vi mong muốn.
6. Kiểm tra Category filter có làm mẫu số thay đổi hay không.
7. Kiểm tra kết quả không bị cắt do row limit hoặc giới hạn số cột pivot.
8. Kiểm tra sort order và các hàng null/Other nếu có.

Nếu truy vấn bị giới hạn số dòng, table calculation có thể chỉ nhìn thấy phần kết quả được trả về. Một tổng tỷ trọng 100% trên tập kết quả bị cắt không chứng minh rằng toàn bộ dữ liệu nguồn đã được tính. Tăng giới hạn phù hợp, giảm mức chi tiết hoặc chuyển phép tính quan trọng xuống tầng dữ liệu khi cần độ tin cậy ở quy mô lớn.

## 10. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tỷ trọng Category thành 100% sau khi lọc | Explore filter đã loại các nhóm khác trước table calculation. | Bỏ filter Category nếu cần mẫu số toàn nhóm; hoặc diễn giải rõ phạm vi đã lọc. |
| Tỷ trọng North và South giống nhau bất thường | Dùng tổng toàn bảng làm mẫu số thay vì tổng cột pivot. | Dùng phép tính pivot-aware với pivot_column. |
| Tỷ trọng cộng không bằng 100% | Kết quả bị giới hạn dòng, thiếu Category hoặc mẫu số không cùng phạm vi. | Kiểm tra row limit, filter, null và tổng cột. |
| Pivot không hiển thị thành cột | Chưa bật Pivot cho dimension hoặc truy vấn chưa chạy lại. | Mở menu trường, chọn Pivot và Run. |
| Table calculation báo lỗi | Tham chiếu sai measure hoặc biểu thức không hợp lệ. | Chọn trường từ field picker và kiểm tra cú pháp. |
| Mẫu số bằng 0 | Khu vực/kỳ không có doanh thu hoặc dữ liệu bị lọc hết. | Trả null hoặc thông báo không có dữ liệu; không tự gán tỷ trọng 0%. |
| Tỷ trọng thay đổi khi đổi tháng | Bộ lọc thời gian thay đổi phạm vi dữ liệu. | Đây thường là hành vi đúng; xác nhận câu hỏi cần tỷ trọng theo kỳ nào. |
| Tổng doanh thu thay đổi khi thêm dimension | Grain, join relationship hoặc measure chưa phù hợp. | Kiểm tra mô hình LookML và đối soát measure trước khi tính tỷ trọng. |
| Tỷ trọng toàn công ty bị hiểu là tỷ trọng khu vực | Dùng percent_of_total cho câu hỏi cần mẫu số từng pivot column. | Dùng công thức theo cột pivot và kiểm tra từng khu vực. |

## 11. Bài tập thực hành

Dùng 12 dòng dữ liệu mẫu ở mục 1. Đơn vị doanh thu là triệu VND. Tạo một Explore result có Month, Region, Category và Total Sales.

Tự thực hiện trước khi xem đáp án:

1. Lọc thời gian từ 2026-01 đến 2026-02.
2. Kiểm tra tổng doanh thu theo tháng và tổng toàn bộ.
3. Pivot Region thành các cột, giữ Category ở hàng.
4. Tạo table calculation để tính tỷ trọng Category trong từng Region.
5. Lọc riêng North và kiểm tra tỷ trọng Furniture, Accessories, Supplies.
6. Lọc riêng South và kiểm tra lại ba tỷ trọng.
7. Thêm Explore filter chỉ giữ Furniture và giải thích vì sao tỷ trọng thành 100%.
8. Tính tỷ trọng toàn bộ theo Category bằng percent_of_total.
9. Nêu cách ẩn một Category sau khi tính mà vẫn giữ mẫu số đầy đủ nếu giao diện hỗ trợ table calculation filter.
10. Liệt kê các kiểm tra cần làm khi kết quả bị giới hạn dòng.

### Đáp án tự đối chiếu

1. Filter Month gồm tháng 01 và tháng 02 năm 2026.
2. Tháng 01 = **400**, tháng 02 = **700**, tổng = **1.100 triệu VND**.
3. Pivot Region: cột North và South; hàng Furniture, Accessories, Supplies.
4. Dùng mẫu số tổng theo cột pivot: sum(pivot_column(FIELD)); chia measure tại ô hiện tại cho tổng này.
5. North: Furniture **60%**, Accessories **20%**, Supplies **20%**.
6. South: Furniture **50%**, Accessories **25%**, Supplies **25%**.
7. Explore filter loại Accessories và Supplies trước table calculation, nên Furniture là 100% của tập còn lại.
8. Furniture = 600/1.100 = **54,55%**; Accessories = 250/1.100 = **22,73%**; Supplies = 250/1.100 = **22,73%**.
9. Dùng table calculation filter hoặc cơ chế ẩn hàng sau khi phép tính đã chạy, nếu phiên bản/giao diện hỗ trợ; kiểm tra Furniture North vẫn là 60%, không phải 100%.
10. Kiểm tra row limit, số cột pivot, filter đang áp dụng, hàng bị null/ẩn và tổng nguồn độc lập.

## 12. Checklist trước khi chia sẻ tỷ trọng trong Looker

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Dimension** | Chọn đúng Month, Region và Category theo grain của Explore. |
| **Measure** | Dùng measure doanh thu đã được định nghĩa và kiểm tra. |
| **Filter** | Ghi rõ kỳ, khu vực và nhóm đang được chọn. |
| **Pivot** | Pivot đúng dimension; người xem hiểu hàng và cột đại diện cho gì. |
| **Table calculation** | Dùng percent_of_total cho tổng kết quả hoặc công thức pivot-aware cho tổng từng cột. |
| **Mẫu số** | Tử số và mẫu số cùng phạm vi dữ liệu theo câu hỏi nghiệp vụ. |
| **Null/Other** | Không bỏ qua nhóm null, Other hoặc giá trị không phân loại nếu chúng ảnh hưởng tổng. |
| **Giới hạn kết quả** | Row limit và số cột pivot đủ để phép tính bao phủ dữ liệu cần báo cáo. |
| **Đối soát** | Tổng doanh thu 1.100; North 500; South 600; tỷ trọng mỗi khu vực là 100%. |
| **Bàn giao** | Ghi chú công thức, filter mặc định, mẫu số và phạm vi kỳ. |

**Ghi nhớ:** Explore filters giới hạn dữ liệu trước khi table calculation chạy; pivot đổi cách trình bày dimension thành cột; table calculation tính trên kết quả Looker trả về. Dùng percent_of_total khi cần tỷ trọng trên toàn bộ kết quả và dùng hàm pivot-aware như pivot_column khi cần mẫu số riêng cho từng cột. Luôn kiểm tra filter, giới hạn dòng, tổng hàng/cột và xác nhận tỷ trọng cộng đúng 100% trong phạm vi đang báo cáo.
