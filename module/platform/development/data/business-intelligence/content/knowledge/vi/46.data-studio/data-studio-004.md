# Đặt chiều, chỉ số và phép tổng hợp mặc định cho từng trường

> **Chương:** Data Studio (Looker Studio)  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt Dimension, Metric, kiểu dữ liệu và phép tổng hợp mặc định.
- Chọn vai trò Dimension hoặc Metric theo câu hỏi kinh doanh và grain của dữ liệu.
- Đặt kiểu dữ liệu và default aggregation cho từng field trong data source.
- Thay đổi phép tổng hợp ở cấp biểu đồ khi cần một cách tính riêng.
- Chọn đúng SUM, AVG, COUNT, COUNT_DISTINCT, MIN và MAX.
- Nhận diện trường số không nên cộng như mã đơn hàng, mã khách hàng và mã bưu chính.
- Tính tỷ lệ có trọng số bằng tổng tử số chia tổng mẫu số.
- Phân biệt trung bình theo dòng với trung bình theo đơn vị hoặc theo giao dịch.
- Kiểm tra tác động khi thêm Dimension vào biểu đồ.
- Đối soát chỉ số với dữ liệu nguồn trước khi phát hành báo cáo.

## 2. Dimension, Metric và Default Aggregation là gì?

Trong Looker Studio, một field có thể được dùng làm Dimension hoặc Metric tùy mục đích phân tích và kiểu dữ liệu.

- **Dimension (chiều):** mô tả hoặc phân nhóm dữ liệu, ví dụ cửa hàng, sản phẩm, ngày bán, khách hàng, khu vực.
- **Metric (chỉ số):** giá trị được đo lường và thường được tổng hợp, ví dụ doanh thu, số lượng bán, số đơn hàng, lợi nhuận.
- **Data type (kiểu dữ liệu):** cho biết field lưu trữ dữ liệu dạng văn bản, số, ngày, phần trăm, tiền tệ hoặc loại khác.
- **Default aggregation (phép tổng hợp mặc định):** cách Looker Studio tổng hợp field khi field được dùng như Metric, ví dụ Sum hoặc Average.

Bốn khái niệm này liên quan nhưng không thay thế nhau. Một field có kiểu Number chưa chắc phải dùng làm Metric. Mã đơn hàng có thể chứa chữ số nhưng vẫn là Dimension vì mục tiêu là nhận diện và phân nhóm đơn hàng, không phải cộng các mã.

### 2.1. Dimension dùng để trả lời “theo cái gì?”

Ví dụ:

- Doanh thu **theo cửa hàng**.
- Số đơn **theo tháng**.
- Lợi nhuận **theo sản phẩm**.
- Số khách hàng **theo khu vực**.

Dimension xác định các nhóm mà Metric được tính. Khi thêm một Dimension vào biểu đồ, dữ liệu thường được chia thành nhiều nhóm chi tiết hơn.

### 2.2. Metric dùng để trả lời “bao nhiêu?”

Ví dụ:

- Tổng doanh thu.
- Tổng số lượng bán.
- Số đơn hàng duy nhất.
- Tỷ lệ chuyển đổi.
- Giá trị đơn hàng trung bình.

Metric thường cần một phép tổng hợp. Cùng một field Sales có thể được tính bằng SUM để ra tổng doanh thu hoặc AVG để ra doanh thu trung bình trên mỗi dòng. Hai kết quả trả lời hai câu hỏi khác nhau.

### 2.3. Kiểu dữ liệu không tự quyết định vai trò nghiệp vụ

Một field Number có thể là:

- Metric: Quantity, Sales Amount, Profit.
- Dimension: mã chi nhánh dạng số, mã bưu chính, số năm, mã nhóm.

Một field Date thường được dùng làm Dimension để nhóm theo ngày, tuần, tháng hoặc năm. Một field Text thường dùng làm Dimension, nhưng có thể được dùng trong phép đếm như COUNT hoặc COUNT_DISTINCT.

Hãy quyết định vai trò theo ý nghĩa nghiệp vụ và grain, không chỉ dựa vào biểu tượng kiểu dữ liệu.

## 3. Bộ dữ liệu mẫu và grain

Dùng bộ dữ liệu bán hàng gồm một dòng cho mỗi dòng hàng trong đơn.

| order_item_id | order_id | customer_id | order_date | store | product | quantity | unit_price | discount_rate |
|---|---|---|---|---|---:|---:|---:|
| L01 | O100 | C01 | 2025-01-05 | A | P01 | 2 | 100 | 10% |
| L02 | O100 | C01 | 2025-01-05 | A | P02 | 1 | 50 | 0% |
| L03 | O101 | C02 | 2025-01-08 | B | P01 | 1 | 80 | 0% |
| L04 | O102 | C01 | 2025-01-12 | A | P02 | 2 | 100 | 0% |
| L05 | O103 | C01 | 2025-01-18 | B | P03 | 1 | 70 | 0% |
| L06 | O104 | C03 | 2025-01-22 | B | P01 | 1 | 50 | 0% |

Giả định:

- Mỗi dòng là một order item.
- order_item_id duy nhất cho từng dòng hàng.
- discount_rate được lưu dưới dạng tỷ lệ thập phân khi tính toán: 10% tương ứng 0,10.
- unit_price là giá trước chiết khấu.
- net_sales = quantity × unit_price × (1 − discount_rate).
- Bộ dữ liệu không có thuế, phí giao hàng hoặc hoàn tiền.

Tính Net Sales:

| Dòng | Gross Sales | Discount Amount | Net Sales |
|---|---:|---:|---:|
| L01 | 200 | 20 | 180 |
| L02 | 50 | 0 | 50 |
| L03 | 80 | 0 | 80 |
| L04 | 200 | 0 | 200 |
| L05 | 70 | 0 | 70 |
| L06 | 50 | 0 | 50 |
| **Tổng** | **650** | **20** | **630** |

Tổng Quantity = 8. Có 6 dòng hàng, 5 đơn hàng duy nhất và 3 khách hàng duy nhất nếu Customer ID trong dữ liệu nguồn tương ứng là C01, C02 và C03.

Grain rất quan trọng: một đơn O100 có hai dòng hàng. Vì vậy, COUNT(order_id) trên order_items đếm 6 lần xuất hiện của mã đơn, còn COUNT_DISTINCT(order_id) đếm 5 đơn.

## 4. Chọn Dimension và Metric cho từng field

Bảng sau là gợi ý khởi đầu cho data source bán hàng. Phép tổng hợp mặc định cần được xác nhận theo định nghĩa KPI và cách dùng thực tế.

| Field | Kiểu dữ liệu phù hợp | Vai trò thường dùng | Default aggregation gợi ý |
|---|---|---|---|
| order_item_id | Text | Dimension / khóa dòng | Không tổng hợp |
| order_id | Text | Dimension / khóa đơn | Không tổng hợp; dùng Count Distinct khi đếm đơn |
| customer_id | Text | Dimension / khóa khách | Không tổng hợp; dùng Count Distinct khi đếm khách |
| order_date | Date | Dimension | Không tổng hợp |
| store | Text | Dimension | Không tổng hợp |
| product | Text | Dimension | Không tổng hợp |
| customer_id | Text | Dimension / khóa khách | Không tổng hợp; dùng Count Distinct khi đếm khách |
| quantity | Number | Metric | Sum |
| unit_price | Currency hoặc Number | Metric khi phân tích giá | Average nếu cần trung bình theo dòng; cân nhắc metric có trọng số |
| gross_sales | Currency | Metric | Sum |
| discount_amount | Currency | Metric | Sum |
| net_sales | Currency | Metric | Sum |
| discount_rate | Percent | Dimension hoặc Metric | Average chỉ khi cần trung bình theo dòng; tỷ lệ tổng nên tính có trọng số |
| profit | Currency | Metric | Sum |
| postal_code | Text | Dimension | Không tổng hợp |

Các lựa chọn trong giao diện có thể khác theo connector và loại field. Nếu field không có phép tổng hợp mặc định hoặc không thể đổi aggregation, hãy kiểm tra loại field và khả năng của connector.

### 4.1. Trường số nhưng phải dùng làm Dimension

Ví dụ order_id có thể được lưu là số 10001, 10002, 10003. Nếu đặt field này là Number và dùng như Metric với Sum, kết quả 30006 không có ý nghĩa kinh doanh.

Mã bưu chính 700000 cũng không phải đại lượng để cộng. Nếu lưu dưới dạng Number, có thể mất số 0 ở đầu hoặc bị định dạng thành số. Hãy chuyển sang Text và dùng làm Dimension.

Các trường như năm tài chính hoặc mã phân nhóm cũng có thể là số nhưng cần phân nhóm, không cần cộng.

### 4.2. Trường số có thể dùng nhiều vai trò

Quantity thường là Metric và dùng Sum để trả lời tổng số lượng bán. Nhưng nếu người dùng cần xem từng mức Quantity như nhóm phân loại, có thể dùng field đó làm Dimension trong một biểu đồ phù hợp.

Không cần tạo bản sao field chỉ để đổi vai trò nếu Looker Studio cho phép dùng field theo vai trò phù hợp trong chart. Tuy nhiên, hãy đặt tên rõ ràng nếu có nhiều calculated field phục vụ mục đích khác nhau.

## 5. Các phép tổng hợp thường dùng

Default aggregation quyết định cách field được tính khi dùng làm Metric. Chọn theo ý nghĩa dữ liệu.

### 5.1. SUM — tổng

Dùng cho đại lượng có thể cộng ở grain phù hợp:

- Net Sales.
- Gross Sales.
- Discount Amount.
- Quantity.
- Profit.

Ví dụ:

`SUM(Net Sales)` = 180 + 50 + 80 + 200 + 70 + 50 = 630.

Không dùng SUM cho mã định danh, số thứ tự hoặc tỷ lệ phần trăm nếu tổng của chúng không có ý nghĩa.

### 5.2. AVG — trung bình

Dùng khi muốn trung bình các giá trị ở grain của field.

Ví dụ Unit Price theo từng dòng có các giá trị 100, 50, 80, 100, 70, 50. Trung bình theo dòng là:

`AVG(Unit Price)` = 450 / 6 = 75.

Đây là trung bình của sáu dòng hàng, không phải giá bán trung bình trên mỗi đơn vị sản phẩm. Dòng hàng có Quantity = 2 vẫn chỉ có trọng số bằng một dòng hàng như dòng Quantity = 1.

### 5.3. COUNT — đếm giá trị không null

COUNT thường đếm số giá trị không null của field trong tập dữ liệu được truy vấn. Nó không mặc định là số thực thể duy nhất.

Với order_id trên bảng order_items:

`COUNT(order_id)` = 6

vì có sáu dòng hàng và mỗi dòng có một order_id.

Nếu field có null, COUNT(field) không tính các giá trị null. Khi cần đếm số dòng, hãy dùng Record Count hoặc một khóa dòng luôn có giá trị và xác nhận cách connector xử lý.

### 5.4. COUNT_DISTINCT — đếm giá trị duy nhất

Dùng cho số đơn hàng hoặc số khách hàng duy nhất:

- COUNT_DISTINCT(order_id) = 5.
- COUNT_DISTINCT(customer_id) = 3.
- COUNT_DISTINCT(order_item_id) = 6.

Distinct count không cộng được qua các nhóm chồng lấn. Nếu C01 mua ở hai cửa hàng, số khách duy nhất của từng cửa hàng có thể cộng lớn hơn số khách duy nhất toàn bộ.

### 5.5. MIN và MAX — giá trị nhỏ nhất và lớn nhất

Dùng khi câu hỏi cần cực trị:

- Đơn hàng có giá trị thấp nhất.
- Giá bán cao nhất.
- Ngày giao dịch đầu tiên hoặc cuối cùng.
- Số lượng nhỏ nhất hoặc lớn nhất.

MIN và MAX không thay thế SUM hoặc AVG. Chọn theo đúng câu hỏi nghiệp vụ.

### 5.6. AUTO và NONE

Một số field hoặc connector có thể hiển thị Auto hoặc None trong phần aggregation:

- **Auto:** để Looker Studio xác định cách xử lý theo loại field, công thức hoặc connector. Không mặc định rằng Auto luôn tương đương SUM.
- **None:** không áp dụng phép tổng hợp cho field trong trường hợp tùy chọn này được hỗ trợ. Phù hợp hơn với field dùng như chiều hoặc giá trị cần giữ ở mức bản ghi.

Các tùy chọn thực tế phụ thuộc loại field và connector. Sau khi đổi, hãy chạy lại biểu đồ và kiểm tra kết quả, không suy luận chỉ từ tên tùy chọn.

## 6. Đặt kiểu dữ liệu và phép tổng hợp mặc định trong Data Source

Phép tổng hợp mặc định nên được cấu hình tại data source để các biểu đồ sử dụng field có hành vi nhất quán.

### 6.1. Mở chế độ chỉnh sửa data source

1. Mở báo cáo Looker Studio.
2. Mở **Resource → Manage added data sources** hoặc chọn data source đang dùng để chỉnh sửa, tùy giao diện.
3. Nhấn **Edit** trên data source cần cấu hình.
4. Tìm field trong danh sách.
5. Kiểm tra cột Type và Default aggregation/Aggregation.
6. Chọn kiểu dữ liệu phù hợp.
7. Chọn phép tổng hợp mặc định theo định nghĩa nghiệp vụ.
8. Lưu thay đổi và quay lại báo cáo.
9. Mở các biểu đồ quan trọng để xác nhận chúng vẫn hiển thị đúng.

Tên menu và vị trí nút có thể thay đổi theo phiên bản Looker Studio hoặc quyền truy cập.

### 6.2. Cấu hình field mẫu

| Field | Type | Default aggregation |
|---|---|---|
| order_id | Text | Không tổng hợp |
| order_item_id | Text | Không tổng hợp |
| order_date | Date | Không tổng hợp |
| store | Text | Không tổng hợp |
| product | Text | Không tổng hợp |
| quantity | Number | Sum |
| gross_sales | Currency | Sum |
| discount_amount | Currency | Sum |
| net_sales | Currency | Sum |
| unit_price | Currency | Average nếu trung bình theo dòng là mục tiêu |
| discount_rate | Percent | Average nếu muốn trung bình theo dòng; dùng công thức có trọng số cho tỷ lệ tổng |

### 6.3. Đổi kiểu dữ liệu trước khi chọn aggregation

Nếu order_id đang là Number, hãy cân nhắc đổi thành Text trước khi dùng làm Dimension. Nếu order_date đang là Text, cần chuyển đổi sang Date bằng định dạng phù hợp hoặc xử lý tại nguồn.

Kiểu dữ liệu sai có thể dẫn đến:

- Mã định danh bị cộng như số.
- Ngày không được nhóm theo lịch.
- Phần trăm hiển thị như số thập phân.
- Tiền tệ không có định dạng hoặc đơn vị nhất quán.
- Giá trị null hoặc chuỗi lỗi làm công thức không tính được.

Không đổi type chỉ để biểu đồ chạy được nếu chưa kiểm tra dữ liệu gốc.

## 7. Thay đổi aggregation ở cấp biểu đồ

Default aggregation ở data source là thiết lập dùng chung. Một biểu đồ cụ thể có thể cần cách tổng hợp khác với mặc định.

### 7.1. Override trong chart

1. Chọn biểu đồ cần chỉnh.
2. Mở tab **Setup** hoặc phần cấu hình dữ liệu của biểu đồ.
3. Tìm Metric trong danh sách field đang dùng.
4. Mở menu của metric.
5. Chọn phép tổng hợp phù hợp, nếu giao diện hỗ trợ.
6. Kiểm tra lại số liệu, nhãn và total của biểu đồ.

Ví dụ, Net Sales mặc định là Sum. Một biểu đồ cụ thể có thể dùng Average để trả lời câu hỏi doanh thu trung bình trên một dòng hàng. Việc override này không nên làm thay đổi default aggregation của toàn bộ data source.

### 7.2. Khi nào nên override?

- Một biểu đồ cần Average trong khi các biểu đồ khác dùng Sum.
- Một báo cáo cần Min hoặc Max thay vì tổng.
- Một field số dùng làm Metric trong chart này nhưng làm Dimension trong chart khác.
- Cần thử nghiệm một cách tổng hợp trước khi thay đổi chuẩn dùng chung.

Nếu nhiều biểu đồ cùng cần một cách tổng hợp mới, hãy xem xét cập nhật default ở data source và kiểm tra ảnh hưởng đến toàn báo cáo.

### 7.3. Ghi nhận chuẩn aggregation

Với KPI quan trọng, nên ghi lại:

- Tên field.
- Kiểu dữ liệu.
- Vai trò mặc định.
- Default aggregation.
- Aggregation override theo chart nếu có.
- Grain nguồn.
- Định nghĩa nghiệp vụ và đơn vị.

Điều này giúp người khác hiểu vì sao cùng một field có thể hiển thị số khác nhau ở hai biểu đồ.

## 8. Tỷ lệ và giá trị trung bình có trọng số

Một lỗi phổ biến là đặt AVG cho field tỷ lệ rồi coi kết quả là tỷ lệ chung. Tỷ lệ tổng thường phải được tính bằng tổng tử số chia tổng mẫu số.

### 8.1. Tỷ lệ chiết khấu

Gross Sales = Quantity × Unit Price.

Discount Amount = Gross Sales × Discount Rate.

Với dữ liệu mẫu:

- Gross Sales = 650.
- Discount Amount = 20.
- Net Sales = 630.

Tỷ lệ chiết khấu tổng có trọng số:

`SUM(Discount Amount) / SUM(Gross Sales)` = 20 / 650 = 3,08%.

Trong khi AVG(Discount Rate) theo sáu dòng là 10% / 6 = 1,67%.

Hai kết quả khác nhau vì AVG cho mỗi dòng trọng số bằng nhau, còn tỷ lệ tổng cho mỗi đồng doanh thu trước chiết khấu trọng số tương ứng với giá trị giao dịch.

### 8.2. Giá bán trung bình trên mỗi đơn vị

Không dùng AVG(Unit Price) nếu cần giá bán trung bình trên mỗi đơn vị sản phẩm.

Công thức phù hợp:

`SUM(Net Sales) / SUM(Quantity)` = 630 / 8 = 78,75.

Đây là giá bán thuần bình quân trên mỗi đơn vị. AVG(Unit Price) = 75 chỉ là trung bình đơn giản của giá trên sáu dòng hàng.

### 8.3. Biên lợi nhuận

Nếu Profit và Net Sales là hai đại lượng cộng được ở cùng grain:

`SUM(Profit) / SUM(Net Sales)`

Đây là biên lợi nhuận tổng. Không dùng AVG(Profit Margin) của từng dòng nếu muốn biên lợi nhuận toàn bộ, trừ khi định nghĩa nghiệp vụ yêu cầu trung bình không trọng số.

### 8.4. Tỷ lệ chuyển đổi

Tỷ lệ chuyển đổi tổng:

`SUM(Conversions) / SUM(Sessions)`

Không lấy AVG(Conversion Rate) theo từng ngày nếu lượng phiên truy cập giữa các ngày khác nhau và mục tiêu là tỷ lệ toàn kỳ.

Quy tắc chung: xác định tử số và mẫu số có cộng được không; sau đó tổng hợp từng phần rồi mới chia.

## 9. Tạo calculated field cho Metric đúng grain

Calculated field giúp chuẩn hóa chỉ số từ các field gốc.

### 9.1. Net Sales ở cấp dòng

Tạo calculated field:

~~~text
Quantity * Unit Price * (1 - Discount Rate)
~~~

Công thức này giả định Discount Rate lưu dưới dạng decimal, ví dụ 10% = 0,10. Nếu nguồn lưu 10 thay vì 0,10, cần chuẩn hóa dữ liệu hoặc chia cho 100.

Sau khi tạo field Net Sales, đặt kiểu Currency và default aggregation Sum.

### 9.2. Gross Sales và Discount Amount

~~~text
Gross Sales = Quantity * Unit Price
~~~

~~~text
Discount Amount = Gross Sales * Discount Rate
~~~

Nếu tạo calculated field riêng trong giao diện, mỗi field có thể cần được tạo và lưu riêng; cú pháp gán tên ở trên chỉ minh họa logic.

Đặt aggregation Sum cho Gross Sales và Discount Amount.

### 9.3. Metric tỷ lệ có trọng số

Tạo calculated field ở cấp biểu đồ hoặc data source phù hợp:

~~~text
SUM(Discount Amount) / SUM(Gross Sales)
~~~

Đặt kiểu Percent. Không đặt thêm AVG cho kết quả tỷ lệ đã được tính từ hai tổng.

Tương tự:

~~~text
SUM(Net Sales) / SUM(Quantity)
~~~

để tính giá bán thuần trung bình trên mỗi đơn vị.

### 9.4. Tránh trộn cấp dòng và cấp tổng hợp

Một công thức có thể không hợp lệ hoặc tạo kết quả không như mong đợi nếu trộn field chưa tổng hợp với hàm aggregate. Ví dụ:

~~~text
Quantity / SUM(Quantity)
~~~

Nếu Quantity là giá trị dòng nhưng SUM(Quantity) là tổng của nhóm, hai vế có cấp tính toán khác nhau. Hãy xác định rõ cần tính tỷ lệ ở cấp dòng hay tỷ lệ trên tổng, rồi dùng công thức nhất quán với cấp đó.

## 10. Dimension, Metric và cách biểu đồ tạo nhóm

### 10.1. Dimension làm thay đổi grain hiển thị

Nếu biểu đồ chỉ có Metric SUM(Net Sales), kết quả là tổng 630 cho phạm vi filter hiện tại.

Nếu thêm Store làm Dimension:

| Store | SUM(Net Sales) |
|---|---:|
| A | 430 |
| B | 200 |
| **Tổng** | **630** |

Nếu thêm Product:

| Product | SUM(Net Sales) |
|---|---:|
| P01 | 310 |
| P02 | 250 |
| P03 | 70 |
| **Tổng** | **630** |

Nếu thêm cả Store và Product, dữ liệu được chia thành các tổ hợp Store–Product. Tổng vẫn phải là 630 nếu các nhóm không chồng lấn và không có join làm nhân dòng.

### 10.2. Date Dimension và mức chi tiết thời gian

Một field Order Date có thể được dùng để nhóm theo:

- Ngày.
- Tuần.
- Tháng.
- Quý.
- Năm.

Chọn mức thời gian theo câu hỏi. Báo cáo vận hành có thể cần ngày; báo cáo xu hướng kinh doanh thường cần tuần hoặc tháng. Đảm bảo field là kiểu Date và kiểm tra timezone nếu nguồn lưu timestamp.

### 10.3. Dimension số và thứ tự sắp xếp

Nếu dùng Year hoặc Month Number làm Dimension, hãy bảo đảm thứ tự là thứ tự thời gian. Nhãn tháng dạng Text có thể sắp xếp alphabet thay vì Jan–Dec.

Dùng trường ngày chuẩn hoặc một khóa sắp xếp như YYYYMM để bảo đảm thứ tự đúng. Không cộng Month Number như Metric.

## 11. Filter, blend và các giới hạn cần kiểm tra

### 11.1. Filter thay đổi tập dữ liệu được tổng hợp

Nếu người dùng chọn Store A, SUM(Net Sales) phải tính trên các dòng Store A. Khi so sánh hai biểu đồ, xác nhận chúng có cùng filter, date range và phạm vi dữ liệu.

### 11.2. Blended data có thể làm thay đổi grain

Khi kết hợp hai data source, xác định rõ join key và grain của từng nguồn trước khi blend.

Ví dụ:

- Sales có nhiều dòng theo Order Item.
- Budget có một dòng theo Store–Month.

Nếu blend ở Store–Month, Sales cần được tổng hợp về Store–Month trước khi so sánh với Budget. Nếu nối trực tiếp Budget vào từng order item rồi cộng Budget, ngân sách có thể bị lặp theo số dòng hàng.

Kiểm tra khóa blend, số dòng sau blend và measure của từng nguồn. Không dùng blend để che giấu một mô hình dữ liệu có grain không tương thích.

### 11.3. Null, zero và dữ liệu thiếu

- Null có thể biểu thị chưa có dữ liệu, không xác định hoặc không áp dụng.
- Zero là giá trị đo được bằng 0.
- COUNT(field) thường bỏ qua null.
- COUNT_DISTINCT(field) chỉ đếm các giá trị khác nhau có mặt.
- SUM và AVG có thể cho kết quả khác khi có null hoặc nhóm không có dòng.

Không tự thay null bằng 0 nếu nghiệp vụ chưa xác định ý nghĩa. Trong báo cáo, phân biệt “không có giao dịch” với “có giao dịch nhưng doanh thu bằng 0”.

### 11.4. Connector và tính năng có thể khác nhau

Các connector có thể cung cấp kiểu dữ liệu, aggregation và calculated field khác nhau. Một số phép tính có thể được xử lý tại nguồn; một số được thực hiện trong Looker Studio. Kiểm tra khả năng của connector đang dùng và thử trên dữ liệu đại diện trước khi chuẩn hóa cho toàn báo cáo.

## 12. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mã đơn hàng bị cộng thành số lớn | order_id là Number và được dùng làm Metric | Chuyển thành Text và dùng Dimension |
| Doanh thu hiển thị trung bình thay vì tổng | Default aggregation là Average | Chọn Sum ở data source hoặc chart |
| Số đơn cao hơn thực tế | Dùng Count trên order_id ở bảng dòng hàng | Dùng Count Distinct |
| Số khách theo cửa hàng cộng lớn hơn tổng | Khách xuất hiện ở nhiều cửa hàng | Tính distinct ở cấp tổng, không cộng subtotal |
| Giá bán trung bình sai | AVG(Unit Price) thay vì trung bình có trọng số | Dùng SUM(Net Sales) / SUM(Quantity) |
| Tỷ lệ chiết khấu không khớp | AVG(Discount Rate) thay vì tỷ lệ tổng có trọng số | Dùng SUM(Discount Amount) / SUM(Gross Sales) |
| Tổng ngân sách tăng sau blend | Budget bị lặp theo dòng Sales | Tổng hợp cả hai nguồn về grain chung trước khi blend |
| Tháng sắp xếp sai | Month lưu dạng Text | Dùng Date hoặc khóa YYYYMM để sắp xếp |
| Phần trăm lớn gấp 100 lần | Giá trị lưu 10 nhưng công thức coi là 0,10 | Chuẩn hóa thang đo phần trăm |
| Tiền tệ không thống nhất | Khác currency hoặc format | Chuẩn hóa đơn vị tiền trước khi cộng |
| Metric bị null | Null ở nguồn hoặc công thức không xử lý | Kiểm tra dữ liệu và chính sách null |
| Thay default làm biểu đồ cũ đổi số | Default aggregation dùng chung nhiều chart | Kiểm tra ảnh hưởng; override ở chart khi cần |
| Tổng biểu đồ khác truy vấn nguồn | Khác filter, grain, join hoặc timezone | Đối soát cùng điều kiện và truy vấn |
| Count dòng khác số đơn | Một đơn có nhiều dòng hàng | Phân biệt row count với distinct order count |

## 13. Bài tập thực hành độc lập

Một nhóm BI cần cấu hình data source bán hàng trong Looker Studio để tạo báo cáo doanh thu theo cửa hàng, sản phẩm và tháng. Người dùng cần xem tổng doanh thu, số đơn, giá bán trung bình trên mỗi đơn vị và tỷ lệ chiết khấu.

### 13.1. Dữ liệu đầu vào

Sử dụng sáu dòng hàng ở mục 3. Các giả định:

- order_item_id là duy nhất.
- Một order có thể có nhiều order item.
- Discount Rate lưu dạng thập phân.
- Net Sales = Quantity × Unit Price × (1 − Discount Rate).

### 13.2. Yêu cầu thực hành

1. Xác định field nào là Dimension, field nào là Metric.
2. Đặt kiểu dữ liệu cho order_id, order_date, store, product, quantity, unit_price và discount_rate.
3. Đặt default aggregation cho quantity, gross_sales, discount_amount và net_sales.
4. Tạo calculated field Net Sales ở cấp dòng.
5. Tạo Metric số đơn bằng Count Distinct Order ID.
6. Tạo Metric giá bán thuần trung bình trên mỗi đơn vị.
7. Tạo Metric tỷ lệ chiết khấu tổng có trọng số.
8. Tạo biểu đồ doanh thu theo Store và Product.
9. Thêm Order Date và thử nhóm theo ngày/tháng.
10. Override aggregation của một biểu đồ để xem Average Net Sales theo dòng.
11. So sánh AVG(Unit Price) với giá bán trung bình có trọng số.
12. Đối soát tổng theo cửa hàng và toàn bộ với bảng nguồn.
13. Thử blend Sales với Budget ở grain Store–Month và kiểm tra nguy cơ lặp ngân sách.

### 13.3. Kết quả tự đối chiếu

| Chỉ số | Kết quả mong đợi |
|---|---:|
| Record Count | 6 |
| SUM(Quantity) | 8 |
| SUM(Gross Sales) | 650 |
| SUM(Discount Amount) | 20 |
| SUM(Net Sales) | 630 |
| COUNT_DISTINCT(Order ID) | 5 |
| AVG(Unit Price) theo dòng | 75 |
| Net Sales / Quantity | 78,75 |
| Discount Amount / Gross Sales | 3,08% |

Theo Store:

| Store | Net Sales | Quantity |
|---|---:|---:|
| A | 430 | 5 |
| B | 200 | 3 |
| **Tổng** | **630** | **8** |

Bài tập đạt yêu cầu khi người học giải thích được vì sao AVG(Unit Price) = 75 khác Net Sales / Quantity = 78,75 và vì sao tỷ lệ chiết khấu tổng là 3,08% chứ không phải AVG(Discount Rate) = 1,67%.

## 14. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | order_id có kiểu Text | Được dùng làm Dimension, không bị cộng |
| **AC-02** | order_item_id có kiểu Text | Nhận diện khóa dòng |
| **AC-03** | order_date có kiểu Date | Nhóm được theo ngày/tháng |
| **AC-04** | store và product là Dimension | Chia nhóm dữ liệu đúng |
| **AC-05** | quantity default Sum | Tổng Quantity = 8 |
| **AC-06** | gross_sales default Sum | Tổng Gross Sales = 650 |
| **AC-07** | discount_amount default Sum | Tổng Discount Amount = 20 |
| **AC-08** | net_sales default Sum | Tổng Net Sales = 630 |
| **AC-09** | order_id dùng Count | Phát hiện 6 lần xuất hiện, không phải 5 đơn |
| **AC-10** | order_id dùng Count Distinct | Số đơn = 5 |
| **AC-11** | customer_id dùng Count Distinct | Số khách duy nhất = 3 theo dữ liệu bài tập |
| **AC-12** | AVG(Unit Price) | Trung bình theo dòng = 75 |
| **AC-13** | SUM(Net Sales) / SUM(Quantity) | Giá bán thuần bình quân = 78,75 |
| **AC-14** | AVG(Discount Rate) | Trung bình không trọng số = 1,67% |
| **AC-15** | SUM(Discount Amount) / SUM(Gross Sales) | Tỷ lệ chiết khấu tổng = 3,08% |
| **AC-16** | Thêm Store vào biểu đồ | A = 430; B = 200 |
| **AC-17** | Thêm Product vào biểu đồ | P01 = 310; P02 = 250; P03 = 70 |
| **AC-18** | Thêm Store và Product | Tổng không đổi nếu nhóm không chồng lấn |
| **AC-19** | Override aggregation ở chart | Chỉ biểu đồ được chỉnh thay đổi cách tổng hợp |
| **AC-20** | Đổi default aggregation ở data source | Kiểm tra các biểu đồ đang dùng field |
| **AC-21** | Mã bưu chính lưu dạng Number | Phát hiện nguy cơ mất số 0 đầu và bị cộng |
| **AC-22** | Field phần trăm lưu theo thang 0–100 | Chuẩn hóa trước khi dùng công thức |
| **AC-23** | Field phần trăm lưu theo thang 0–1 | Công thức tỷ lệ cho kết quả đúng |
| **AC-24** | Blend Sales với Budget | Budget không bị nhân theo dòng order item |
| **AC-25** | Null trong field đếm | COUNT và COUNT_DISTINCT bỏ qua null theo định nghĩa |
| **AC-26** | Snapshot tồn kho nhiều ngày | Không cộng tồn kho qua thời gian |
| **AC-27** | Thay đổi date granularity | Tổng toàn kỳ được đối soát |
| **AC-28** | Filter Store A/B | Phạm vi và tổng đúng |
| **AC-29** | Thay đổi connector | Kiểm tra lại aggregation và calculated field |
| **AC-30** | Đối soát báo cáo với nguồn | Tất cả chỉ số khớp định nghĩa và grain |

Mỗi ca kiểm thử ghi data source, field type, vai trò Dimension/Metric, default aggregation, chart override, filter, kết quả mong đợi, kết quả thực tế và PASS/FAIL.

## 15. Checklist trước khi phát hành và ghi nhớ

### 15.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business meaning** | Field có ý nghĩa nghiệp vụ rõ |
| **Data type** | Text, Number, Date, Percent, Currency được đặt đúng |
| **Dimension/Metric** | Vai trò phù hợp với câu hỏi và grain |
| **Default aggregation** | Được đặt theo định nghĩa KPI |
| **Chart override** | Được ghi nhận và kiểm tra |
| **Identifiers** | Mã định danh không bị cộng như Metric |
| **Counts** | Phân biệt row count, COUNT và COUNT_DISTINCT |
| **Ratios** | Tỷ lệ tổng được tính từ tổng tử số/tổng mẫu số |
| **Averages** | Phân biệt trung bình theo dòng và trung bình có trọng số |
| **Date grain** | Ngày/tháng/quý/năm và timezone đúng |
| **Null/zero** | Có quy tắc xử lý rõ |
| **Currency/percent** | Đơn vị và thang đo nhất quán |
| **Blended data** | Grain và join key tương thích |
| **Reconciliation** | Tổng theo nhóm và toàn bộ được đối soát |
| **Documentation** | Có định nghĩa field, aggregation và owner |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 15.2. Ghi nhớ

Dimension xác định dữ liệu được nhóm theo cái gì; Metric xác định đại lượng cần đo. Kiểu dữ liệu cho biết cách diễn giải field, còn default aggregation quyết định phép tổng hợp mặc định khi field được dùng làm Metric.

Dùng SUM cho đại lượng cộng được như doanh thu, số lượng và lợi nhuận; COUNT_DISTINCT cho số đơn hoặc khách hàng duy nhất; AVG cho trung bình theo đúng grain; MIN/MAX cho cực trị. Với tỷ lệ và giá trị trung bình có trọng số, hãy tổng hợp tử số và mẫu số trước rồi mới chia.

Mã định danh không phải đại lượng để cộng. Distinct count không cộng được qua các nhóm chồng lấn; snapshot tồn kho không cộng qua nhiều ngày; ngân sách có thể bị lặp khi blend với bảng giao dịch chi tiết. Luôn kiểm tra grain, filter và tổng sau khi thêm Dimension hoặc đổi aggregation.

**Chỉ phát hành báo cáo khi mỗi field có kiểu dữ liệu, vai trò và phép tổng hợp phù hợp với ý nghĩa nghiệp vụ và grain của dữ liệu.**
