# Thiết kế star schema, snowflake schema và data mart

Một kho dữ liệu có thể chứa nhiều bảng đúng cấu trúc nhưng vẫn khó dùng nếu người phân tích phải tự tìm hàng chục quan hệ, chọn phiên bản và diễn giải chỉ số. Mô hình chiều tổ chức dữ liệu quanh các quá trình nghiệp vụ và những góc nhìn phân tích, giúp người dùng đặt câu hỏi rõ hơn và giảm việc lặp logic trong từng báo cáo.

Star schema và snowflake schema là hai cách tổ chức các bảng trong mô hình chiều. Data mart là phạm vi dữ liệu được thiết kế để phục vụ một nhóm nhu cầu; nó có thể dùng star, snowflake hoặc nhiều mô hình liên quan. Trong Data Engineering, các thiết kế này cần gắn với luồng thu thập và biến đổi theo lô hoặc thời gian thực, kiểm tra chất lượng, lineage và vận hành. dbt, Spark cùng thực hành DataOps giúp triển khai chúng trong kho dữ liệu hoặc trên các lớp bảng của lakehouse.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt fact, dimension và grain trong một mô hình chiều.
- Thiết kế star schema từ một quá trình nghiệp vụ cụ thể.
- Nhận diện khi nào chuẩn hóa dimension thành snowflake có lý do.
- Xác định phạm vi data mart và cách chia sẻ dimension giữa các mart.
- Viết truy vấn giữ đúng mức chi tiết và khả năng cộng của chỉ số.
- Thiết kế luồng xây dựng, kiểm tra và công bố mô hình phục vụ.

## 2. Ba thuật ngữ trả lời những câu hỏi khác nhau

| Thuật ngữ | Câu hỏi trả lời | Đặc điểm chính |
|---|---|---|
| Star schema — lược đồ hình sao | Fact và các góc nhìn phân tích được nối thế nào? | Fact ở trung tâm, dimension thường chứa các thuộc tính mô tả cần dùng trực tiếp |
| Snowflake schema — lược đồ bông tuyết | Những cấu trúc mô tả hoặc phân cấp của dimension có được tách thành bảng không? | Dimension có các quan hệ tới những bảng mô tả được chuẩn hóa hơn |
| Data mart | Phạm vi dữ liệu nào được cung cấp cho nhóm người dùng hoặc chủ đề nào? | Tập mô hình, chỉ số, tài liệu và mức phục vụ cho một nhu cầu nghiệp vụ |

Không nên so sánh “chọn star hay chọn data mart” như hai phương án cùng loại. Một data mart bán hàng có thể gồm nhiều star. Một star cũng có thể phục vụ nhiều nhóm nếu định nghĩa và quyền phù hợp.

Tên schema trong hệ quản trị cũng chưa đủ để tạo data mart. Một thư mục hoặc namespace `sales_mart` không tự có grain, chỉ số, chủ sở hữu và cam kết phục vụ.

## 3. Nền tảng: quá trình nghiệp vụ, grain, dimension và fact

### 3.1. Chọn một quá trình nghiệp vụ

Ví dụ gồm đặt hàng, bán theo dòng, thanh toán, giao hàng và tồn kho. Các quá trình liên quan nhưng không nhất thiết dùng cùng fact hoặc cùng thời gian.

Một đơn có thể có nhiều dòng hàng, nhiều lần thanh toán và nhiều đợt giao. Nhét tất cả vào một bảng chi tiết rồi join theo mã đơn có thể tạo quan hệ nhiều-nhiều và nhân chỉ số.

### 3.2. Công bố grain trước

Trong ví dụ xuyên suốt, fact chính có grain:

> Một dòng cho mỗi dòng bán hàng hợp lệ trong một đơn thuộc một hệ thống nguồn, theo phiên bản dữ liệu đã công bố.

Khóa nghiệp vụ tương ứng có thể là `(source_system, order_id, line_no)` trong mô hình trạng thái hiện tại. Nếu giữ mọi lần sửa hoặc phiên bản, grain và khóa cần thay đổi tương ứng.

### 3.3. Dimension mô tả cách phân tích

Dimension trả lời những câu hỏi như khi nào, sản phẩm gì, khách hàng nào, cửa hàng nào. Các thuộc tính nên có tên và nghĩa người dùng hiểu được: ngày lịch, nhóm sản phẩm, vùng, phân khúc.

Một dimension có thể giữ hiện tại hoặc nhiều phiên bản lịch sử. Nếu giữ nhiều phiên bản, fact cần chọn đúng khóa phiên bản theo quy tắc thời gian. Một cột `customer_id` duy nhất về thực thể không nhất thiết đủ để join với mọi dòng lịch sử của dimension.

### 3.4. Fact giữ những đo lường ở grain đã chọn

Ví dụ fact dòng bán có số lượng, giá trị gộp, giảm giá và giá trị sau giảm. Không đặt giá trị đầu đơn lặp trên từng dòng như một số đo được phép cộng mà không có quy tắc sử dụng rõ.

Một mã đơn có thể được giữ trực tiếp trong fact để tra cứu hoặc đếm đơn; dạng thuộc tính định danh này thường được gọi là degenerate dimension khi không cần bảng dimension riêng với các thuộc tính bổ sung. Sự hiện diện của mã đơn không làm grain fact trở thành một dòng/đơn.

## 4. Thiết kế star schema cho bán hàng

### 4.1. Sơ đồ khái quát

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES_LINE : sales_date
    DIM_PRODUCT ||--o{ FACT_SALES_LINE : product
    DIM_CUSTOMER ||--o{ FACT_SALES_LINE : customer
    DIM_STORE ||--o{ FACT_SALES_LINE : store
```

Mỗi dòng fact tham chiếu đúng một thành viên của từng dimension theo hợp đồng. Trường hợp chưa xác định có thể dùng một thành viên được thiết kế hoặc một cơ chế tạm khác; không âm thầm loại fact bằng inner join vì dimension chưa đến.

### 4.2. Các dimension mẫu

| Dimension | Grain | Thuộc tính điển hình |
|---|---|---|
| `dim_date` | Một ngày trong lịch đã chọn | Ngày, tháng, năm, tuần, thuộc tính lịch nghiệp vụ |
| `dim_product` | Một sản phẩm hoặc một phiên bản sản phẩm theo hợp đồng | Mã nguồn, tên, nhóm, thương hiệu |
| `dim_customer` | Một khách hàng hoặc một phiên bản khách hàng | Mã chuẩn, phân khúc, vùng được phép sử dụng |
| `dim_store` | Một cửa hàng/điểm bán hoặc một phiên bản tương ứng | Mã, tên, kênh, vùng |

Phân cấp thời gian thường nằm trong `dim_date` nếu phù hợp nhu cầu. Tuần ISO, kỳ tài chính và ngày làm việc cần được định nghĩa rõ, không suy từ số ngày một cách tùy ý.

Một fact có nhiều vai trò ngày có thể tham chiếu cùng dimension ngày bằng các khóa như ngày đặt và ngày giao. Mỗi vai trò cần tên rõ; không dùng một khóa `date_key` chung trong tài liệu khi người dùng không biết nó là ngày nào.

### 4.3. Fact mẫu

| Cột | Ý nghĩa |
|---|---|
| `source_system`, `order_id`, `line_no` | Định danh dòng nghiệp vụ trong phạm vi nguồn |
| `sales_date_key` | Ngày nghiệp vụ theo thời điểm bán được định nghĩa |
| `product_key` | Khóa thành viên hoặc phiên bản sản phẩm được chọn |
| `customer_key` | Khóa thành viên hoặc phiên bản khách hàng |
| `store_key` | Khóa cửa hàng/điểm bán |
| `quantity` | Số lượng ở dòng, theo đơn vị đã quy định |
| `gross_amount_vnd` | Giá trị trước giảm của dòng trong ví dụ |
| `discount_amount_vnd` | Giảm giá được phân bổ cho dòng |
| `net_amount_vnd` | Giá trị sau giảm, bằng gross trừ discount theo quy tắc bài |

Ví dụ chỉ dùng VND và chưa xét thuế, phí giao hàng, hoàn trả hoặc ghi nhận doanh thu kế toán. Nếu thêm những nội dung đó, cần cập nhật grain, chỉ số và quy tắc phù hợp, không chỉ thêm cột có cùng tên tiền.

### 4.4. Dữ liệu nhỏ để kiểm chứng

`dim_product` trong star:

| `product_key` | Sản phẩm | Nhóm |
|---:|---|---|
| 501 | Coffee | Beverage |
| 502 | Bread | Bakery |

`fact_sales_line`, lược bớt các khóa dimension không cần cho phép tính:

| Đơn | Dòng | Sản phẩm | Cửa hàng | Số lượng | Gross VND | Giảm VND | Net VND |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 101 | 1 | 501 | 10 | 2 | 60.000 | 5.000 | 55.000 |
| 101 | 2 | 502 | 10 | 1 | 40.000 | 0 | 40.000 |
| 102 | 1 | 501 | 20 | 2 | 200.000 | 10.000 | 190.000 |

Cả ba dòng thuộc ngày nghiệp vụ 01/05/2025, cùng một nguồn và đã đạt điều kiện hợp lệ của bộ dữ kiện. Giá giao dịch của cùng sản phẩm có thể khác; ví dụ không dùng giá hiện tại của dimension để tính lại.

Các kết quả đối chiếu:

```text
Số dòng = 3
Số đơn = 2
Số lượng = 5
Gross = 300.000 VND
Giảm = 15.000 VND
Net = 285.000 VND
```

### 4.5. Truy vấn theo nhóm sản phẩm

SQL dưới đây dùng cú pháp phổ biến; điều chỉnh tên và kiểu theo nền tảng triển khai:

```sql
SELECT
    d.calendar_date,
    p.category_name,
    SUM(f.quantity) AS quantity,
    SUM(f.net_amount_vnd) AS net_amount_vnd
FROM fact_sales_line AS f
JOIN dim_date AS d
    ON d.date_key = f.sales_date_key
JOIN dim_product AS p
    ON p.product_key = f.product_key
WHERE d.calendar_date = DATE '2025-05-01'
GROUP BY d.calendar_date, p.category_name;
```

Kết quả theo dữ kiện là Beverage 245.000 VND và Bakery 40.000 VND. Join dimension phải giữ mỗi fact khớp đúng một thành viên theo khóa. Nếu `product_key` không duy nhất, chỉ số có thể bị nhân.

## 5. Snowflake schema: chuẩn hóa các cấu trúc mô tả

### 5.1. Tách phân cấp sản phẩm

Trong snowflake, có thể tách nhóm sản phẩm:

```mermaid
erDiagram
    DIM_CATEGORY ||--o{ DIM_PRODUCT : groups
    DIM_PRODUCT ||--o{ FACT_SALES_LINE : product
    DIM_DATE ||--o{ FACT_SALES_LINE : sales_date
    DIM_CUSTOMER ||--o{ FACT_SALES_LINE : customer
    DIM_STORE ||--o{ FACT_SALES_LINE : store
```

`dim_product` giữ `category_key`, còn `dim_category` giữ tên và các thuộc tính nhóm. Các thuộc tính được lặp ở nhiều sản phẩm trong star nay được quản lý tập trung hơn.

Fact vẫn có grain dòng bán. Việc tách category không tự thay grain fact, nhưng thêm quan hệ và yêu cầu join.

### 5.2. Truy vấn tương ứng

```sql
SELECT
    d.calendar_date,
    c.category_name,
    SUM(f.net_amount_vnd) AS net_amount_vnd
FROM fact_sales_line AS f
JOIN dim_date AS d
    ON d.date_key = f.sales_date_key
JOIN dim_product AS p
    ON p.product_key = f.product_key
JOIN dim_category AS c
    ON c.category_key = p.category_key
WHERE d.calendar_date = DATE '2025-05-01'
GROUP BY d.calendar_date, c.category_name;
```

Nếu dữ liệu và quy tắc lịch sử tương đương, kết quả vẫn là Beverage 245.000 và Bakery 40.000 VND. Khác biệt là cấu trúc và đường truy cập, không phải tự nhiên thay đổi định nghĩa chỉ số.

### 5.3. Khi nào snowflake có lý do?

- Phân cấp có nhiều thuộc tính và vòng đời được quản lý riêng.
- Nhiều dimension cùng tham chiếu một tập mô tả dùng chung.
- Cần giảm lặp và quản lý tính nhất quán ở một cấp.
- Đã có công cụ hoặc lớp ngữ nghĩa che được quan hệ phức tạp với người dùng.

Cần cân đối thêm join, khả năng hiểu, kiểm tra khóa và ngữ nghĩa lịch sử. Không phải mọi chuỗi thuộc tính đều cần tách thành bảng riêng.

### 5.4. Phân cấp không phải lúc nào cũng là một cây đơn giản

Nếu một sản phẩm thuộc nhiều nhóm cùng lúc, quan hệ Product–Category không còn nhiều-một như sơ đồ. Cần mô hình nhiều giá trị hoặc bridge và quy tắc phân bổ nếu muốn cộng giá trị theo nhóm.

Một sản phẩm có hai nhóm khiến mỗi dòng bán xuất hiện hai lần khi join. Có thể đây là chỉ số “giá trị liên quan từng nhóm”, nhưng tổng các nhóm không tự bằng tổng duy nhất. Nếu cần phân bổ, trọng số phải được nghiệp vụ chấp nhận; không tự chia đều để làm tổng khớp.

### 5.5. Lịch sử của phân cấp phải được định nghĩa

Người dùng có thể muốn nhóm sản phẩm hiện tại hoặc nhóm có hiệu lực tại lúc bán. Hai nhu cầu cho kết quả khác khi sản phẩm chuyển nhóm.

Trong star, tên nhóm được lặp trong phiên bản sản phẩm cần được cập nhật hoặc giữ lịch sử đúng. Trong snowflake, phiên bản Product và Category phải liên kết theo cách bảo toàn semantics tương ứng. Chỉ tách nhóm thành bảng không tự giải quyết lịch sử.

## 6. So sánh star và snowflake theo nhu cầu

| Tiêu chí | Star schema | Snowflake schema |
|---|---|---|
| Cách dùng | Đường join thường trực tiếp từ fact tới dimension | Người dùng hoặc lớp ngữ nghĩa đi qua thêm cấp mô tả |
| Lặp thuộc tính | Có thể lặp thuộc tính phân cấp trong dimension | Giảm một số lặp nhờ tách bảng |
| Quản lý phân cấp | Tập trung trong một dimension | Có thể tách chủ sở hữu và vòng đời theo cấp |
| Kiểm tra | Duy nhất dimension, tham chiếu fact và lịch sử | Thêm kiểm tra giữa các cấp và hiệu lực |
| Hiệu năng | Phụ thuộc engine, dữ liệu và truy vấn | Thêm join nhưng có thể được engine tối ưu; cần đo |
| Mức phức tạp | Thường thuận tiện cho BI và phân tích trực tiếp | Cần quản lý đường join và ngữ nghĩa nhiều lớp |
| Phù hợp | Giao diện phân tích rõ và nhu cầu mô tả vừa phải | Phân cấp hoặc dữ liệu tham chiếu có lý do quản lý riêng |

Không có quy luật “star luôn nhanh hơn” hoặc “snowflake luôn tiết kiệm nhiều dung lượng hơn”. Engine dạng cột có thể nén thuộc tính lặp tốt; cache, kế hoạch join, số lượng cột và mức đồng thời ảnh hưởng kết quả.

Một data mart có thể dùng star cho phần lớn dimension và snowflake ở một phân cấp thực sự cần thiết. Không cần áp một kiểu cực đoan cho mọi bảng chỉ để sơ đồ trông đồng nhất.

## 7. Data mart là sản phẩm phục vụ một phạm vi nhu cầu

### 7.1. Xác định phạm vi bằng câu hỏi và trách nhiệm

Một data mart bán hàng có thể cung cấp giá trị dòng bán, số đơn và số lượng theo sản phẩm, thời gian, cửa hàng và khách hàng. Nó cần:

- Người dùng và câu hỏi được phục vụ.
- Fact, grain, dimension và các chỉ số đã định nghĩa.
- Phạm vi nguồn, thời gian và lịch sử.
- Điều kiện chất lượng, độ mới và thời điểm công bố.
- Quyền truy cập, tài liệu và người chịu trách nhiệm.
- Cách xử lý dữ liệu đến muộn, sửa hồi tố và thay đổi mô hình.

Data mart không chỉ là bản sao tất cả bảng của phòng ban. Nó phải có giao diện đủ ổn định để người dùng không phải tái triển khai quy tắc nghiệp vụ ở mọi dashboard.

### 7.2. Các cách hình thành mart

| Cách tổ chức | Ý nghĩa | Rủi ro cần xem xét |
|---|---|---|
| Phụ thuộc lớp tích hợp chung | Mart được xây từ dữ liệu đã chuẩn hóa hoặc mô hình dùng chung | Lớp chung chậm hoặc thiếu ngữ nghĩa có thể hạn chế mart |
| Độc lập từ nguồn | Nhóm xây mart trực tiếp từ hệ thống nguồn | Lặp thu thập, khác định nghĩa và tăng tải nguồn |
| Kết hợp | Dùng lớp chung và một số nguồn chuyên biệt | Cần rõ đâu là tham chiếu và cách đối soát |

Không có một cấu trúc tổ chức bắt buộc cho mọi doanh nghiệp. Điều quan trọng là trách nhiệm và định nghĩa được quản lý, đặc biệt khi nhiều mart dùng cùng khách hàng, sản phẩm hoặc chỉ số.

### 7.3. Conformed dimensions nối các quá trình

Dimension dùng chung cần có định danh, thuộc tính và quy tắc phù hợp giữa các fact hoặc mart liên quan. Cùng tên `customer_id` chưa đủ nếu phạm vi khóa hoặc ý nghĩa khác nhau.

Ví dụ, mart bán hàng và mart thanh toán có thể dùng dimension ngày và khách hàng đã được chuẩn hóa. Điều đó hỗ trợ so sánh chỉ số ở mức chung, nhưng không cho phép join mọi dòng fact bán với mọi dòng fact thanh toán trực tiếp.

Có thể lập một ma trận:

| Quá trình/fact | Ngày | Khách hàng | Sản phẩm | Cửa hàng |
|---|---|---|---|---|
| Dòng bán hàng | Có, ngày bán | Có | Có | Có |
| Lần thử thanh toán | Có, ngày thử | Có theo quy tắc nguồn | Không nhất thiết | Có nếu giao diện cung cấp đúng nghĩa |
| Tồn cuối ngày | Có, mốc snapshot | Không | Có | Kho hoặc điểm tồn, cần dimension phù hợp |

Ma trận giúp nhìn khả năng dùng chung và những chỗ không thể gán một chiều một cách tự nhiên. Không ép sản phẩm vào fact thanh toán chỉ vì muốn các fact có cột giống nhau.

## 8. Nhiều fact: so sánh mà không nhân chỉ số

Một fact dòng bán và một fact lần thử thanh toán có grain khác nhau. Một đơn hai dòng và ba lần thử có thể tạo sáu cặp nếu join theo đơn.

Muốn so giá trị bán và thanh toán theo ngày, trước hết phải thống nhất ngày bán hay ngày thanh toán, các trạng thái được tính và quy tắc phân bổ. Sau đó tổng hợp mỗi fact độc lập về cùng mức phù hợp rồi kết hợp kết quả qua các chiều chung.

Nếu cần đối soát theo đơn, tổng hợp từng fact về nguồn/đơn rồi join. Một khoản thanh toán phân bổ cho nhiều đơn cần mô hình phân bổ rõ; không giả định quan hệ một đơn cho mọi nguồn.

`COUNT(DISTINCT order_id)` có thể đếm số đơn đúng trong một phạm vi, nhưng không sửa số tiền đã bị nhân trên các cặp join. Khóa đơn cũng cần bao gồm namespace nếu mã có thể trùng giữa nguồn.

## 9. Xây dựng mô hình qua pipeline

### 9.1. Một luồng triển khai điển hình

```mermaid
flowchart LR
    A[Nguồn vận hành và sự kiện] --> B[Thu thập có tiến độ]
    B --> C[Chuẩn hóa và chọn phiên bản]
    C --> D[Dimension và ánh xạ khóa]
    C --> E[Chuẩn bị fact]
    D --> F[Liên kết fact với dimension]
    E --> F
    F --> G[Kiểm tra và đối soát]
    G --> H[Data mart được công bố]
    H --> I[BI và phân tích]
```

Một số bước có thể chạy song song hoặc theo luồng, nhưng quan hệ phụ thuộc và điều kiện công bố phải rõ. Nếu dimension chưa đến, có thể dùng đường xử lý chưa xác định theo hợp đồng; không nhất thiết dừng toàn bộ mọi dữ liệu.

### 9.2. Dimension và fact đến muộn

Cần chính sách cho khách hàng hoặc sản phẩm chưa tìm được, phiên bản có hiệu lực được nhận muộn và thay đổi nhóm trong quá khứ. Có thể phải cập nhật khóa phiên bản trên fact hoặc tính lại tổng hợp liên quan.

Bảng tổng hợp ngày không tự cập nhật khi fact cũ đổi. Lineage và quy tắc phạm vi giúp xác định những kỳ cần làm mới. Một mart đáng tin cần khả năng sửa dữ liệu mà vẫn giải thích được các lần công bố.

### 9.3. Vai trò của dbt, Spark và DataOps

dbt có thể quản lý mô hình SQL, phụ thuộc, tài liệu và kiểm tra. Spark có thể xử lý nạp, biến đổi hoặc hợp nhất khối lượng lớn. Việc dùng công cụ nào không thay grain hoặc cho phép bỏ qua kiểm tra cardinality.

DataOps kết nối quản lý phiên bản, triển khai, điều phối, quan sát và phản hồi. Mỗi lần đổi grain, khóa hoặc định nghĩa chỉ số cần đánh giá người dùng và mô hình downstream. Một thay đổi tên giữ nguyên nghĩa và một thay đổi nghĩa giữ nguyên tên có rủi ro khác nhau; cả hai đều cần được quản lý.

### 9.4. Cách tổ chức vật lý phải được đo

Mô hình chiều không chỉ định bắt buộc loại chỉ mục, khóa phân vùng hoặc số cụm. Trong warehouse và lakehouse, cần thử tải đọc/ghi, truy vấn đồng thời, bộ lọc ngày và các phép tổng hợp thực tế.

Tổng hợp sẵn có thể giúp truy vấn nhanh hơn nhưng tăng chi phí làm mới và độ trễ. Nếu tạo bảng ngày/kênh, phải công bố grain mới, phạm vi chỉ số và những chiều không còn phân tích được từ bảng đó.

## 10. Các kiểm tra bắt buộc cần cân nhắc

| Đối tượng | Kiểm tra điển hình |
|---|---|
| Grain fact | Khóa dòng nghiệp vụ không rỗng và duy nhất theo phạm vi công bố |
| Khóa dimension | Mỗi khóa tham chiếu nhận diện đúng một thành viên hoặc phiên bản |
| Tham chiếu | Fact liên kết được hoặc có trạng thái chưa xác định được quản lý |
| Cardinality | Join dimension không nhân hoặc làm mất fact ngoài chính sách |
| Chỉ số | Gross trừ discount bằng net theo quy tắc và độ chính xác đã định nghĩa |
| Lịch sử | Chọn phiên bản hiệu lực đúng; khoảng thời gian không chồng lấn ngoài thiết kế |
| Đầy đủ | Đối soát với nguồn cùng phạm vi và mốc chốt |
| Nhiều giá trị | Trọng số và phép cộng đúng nếu có bridge/phân bổ |
| Thử lại | Chạy lại cùng phạm vi không tạo fact hoặc dimension trùng |
| Phục vụ | Độ mới, thời gian truy vấn và quyền đáp ứng nhu cầu của mart |

Khóa khai báo chưa chắc được mọi nền tảng cưỡng chế. Cần biết kiểm soát nào ở engine, kiểm soát nào trong pipeline và cổng nào chặn công bố khi vi phạm.

Một truy vấn kiểm tra số dòng đơn giản không phát hiện mọi lỗi: mất một dòng và nhân một dòng khác có thể giữ nguyên tổng đếm. Nên đối chiếu khóa, phiên bản và giá trị quan trọng trên dữ kiện đại diện.

## 11. Bài tập thiết kế

### 11.1. Đề bài

Dùng dữ kiện bán hàng ở phần 4.4. Xét yêu cầu:

- Người dùng muốn phân tích số lượng và giá trị sau giảm theo ngày, nhóm sản phẩm và cửa hàng.
- Nhóm sản phẩm có 5 thuộc tính mô tả được một nhóm nghiệp vụ quản lý riêng; mỗi sản phẩm chỉ thuộc một nhóm tại một thời điểm theo quy tắc đã chọn.
- Sau này cần một mart thanh toán, có nhiều lần thử cho một đơn.
- Người dùng muốn giữ cách nhìn nhóm sản phẩm tại lúc bán, không mặc định dùng nhóm hiện tại.

Hãy:

1. Viết grain fact bán hàng và khóa nghiệp vụ đầy đủ.
2. Vẽ hoặc mô tả star schema tối thiểu.
3. Đề xuất một phiên bản snowflake và nêu lợi ích cùng phần phải quản lý thêm.
4. Tính tổng net và net theo hai nhóm sản phẩm trong dữ kiện.
5. Giải thích vì sao data mart không phải lựa chọn thay thế star hoặc snowflake.
6. Nêu cách tổ chức mart thanh toán để so với bán hàng mà không nhân chỉ số.
7. Liệt kê ba kiểm tra lịch sử hoặc chất lượng quan trọng trước công bố.

### 11.2. Phần tự đối chiếu

**Câu 1:** Một dòng cho mỗi dòng bán hợp lệ trong một đơn thuộc nguồn, theo phiên bản công bố. Khóa trạng thái hiện tại có thể là `(source_system, order_id, line_no)` nếu nguồn bảo đảm phạm vi đó. Nếu giữ nhiều phiên bản, cần bổ sung grain và khóa tương ứng.

**Câu 2:** Fact dòng bán nối tới Date, Product và Store; Customer có thể thêm khi nhu cầu hoặc nền tảng dùng chung yêu cầu. Trong star, Product có tên nhóm và các thuộc tính nhóm cần phân tích. Không nhất thiết thêm mọi dimension có thể tưởng tượng.

**Câu 3:** Tách `dim_category` với khóa và các thuộc tính nhóm, để `dim_product` tham chiếu. Có thể thuận tiện cho quản lý riêng và giảm lặp, nhưng cần thêm quan hệ, kiểm tra khóa và ngữ nghĩa hiệu lực. Để giữ nhóm tại lúc bán, phải thiết kế phiên bản và cách chọn chúng; tách bảng không tự tạo lịch sử đúng.

**Câu 4:** Net toàn bộ là 285.000 VND. Beverage từ sản phẩm 501 là `55.000 + 190.000 = 245.000`; Bakery từ sản phẩm 502 là 40.000. Tổng hai nhóm khớp tổng fact trong dữ kiện có quan hệ một nhóm/sản phẩm.

**Câu 5:** Data mart xác định phạm vi phục vụ; star và snowflake xác định cách tổ chức mô hình chiều. Mart có thể dùng một hoặc nhiều schema này, cùng chỉ số, tài liệu và mức phục vụ.

**Câu 6:** Giữ fact lần thử thanh toán riêng, có grain và trạng thái tính tiền rõ. Dùng dimension conformed phù hợp. Khi đối soát theo đơn, tổng hợp hai fact riêng về nguồn/đơn rồi join; khi theo ngày, phải thống nhất vai trò ngày và quy tắc so sánh trước. Không nối trực tiếp mọi dòng bán với mọi lần thử.

**Câu 7:** Kiểm tra khóa fact và dimension; chọn phiên bản nhóm tại lúc bán; không có chồng lấn hiệu lực gây nhiều khớp; join không làm tăng dòng; đối soát gross/discount/net và tổng nguồn; theo dõi dimension chưa đến. Chọn kiểm tra gắn với cơ chế thực tế và hậu quả lỗi.

## 12. Câu hỏi tự kiểm tra

- Một mã đơn nằm trong fact dòng bán có làm grain thành mức đơn không?
- Vì sao hai schema cho cùng kết quả trên mẫu chưa đủ chứng minh ngữ nghĩa lịch sử tương đương?
- Khi nào quan hệ sản phẩm–nhóm cần bridge thay vì snowflake nhiều-một?
- Một dimension conformed cần thống nhất những điều gì ngoài tên cột?
- Tại sao một bảng tổng hợp được làm mới mỗi ngày có thể không phản ánh điều chỉnh của tháng trước?
- Những metric nào giúp biết mart đang đáp ứng nhu cầu, ngoài trạng thái pipeline thành công?

Thiết kế star, snowflake và data mart bắt đầu từ quá trình nghiệp vụ, grain và cách người dùng cần phân tích. Khi fact, dimension, lịch sử và mức phục vụ được công bố rõ, nhóm có thể chọn cấu trúc dễ dùng, kiểm chứng và vận hành theo khả năng của nền tảng.