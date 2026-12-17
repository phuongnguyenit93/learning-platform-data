# Thiết kế mô hình sao và lựa chọn mô hình bông tuyết khi phù hợp

Trong **Business Intelligence (BI)**, một báo cáo đáng tin cậy cần nhiều hơn công thức và biểu đồ: dữ liệu phải được tổ chức sao cho người dùng có thể lọc theo thời gian, sản phẩm, khách hàng, kênh bán và vẫn thu được cùng một kết quả. **Mô hình sao (star schema)** là cách tổ chức dữ liệu phổ biến cho tầng phân tích: bảng sự kiện chứa số liệu ở trung tâm, các bảng chiều chứa bối cảnh xung quanh. **Mô hình bông tuyết (snowflake schema)** là biến thể trong đó một hoặc nhiều bảng chiều được chuẩn hóa thành các bảng liên quan. Việc lựa chọn phải phục vụ câu hỏi kinh doanh, tính đúng đắn của chỉ số, khả năng bảo trì và cách công cụ như Excel, Power BI, Tableau hay Looker truy vấn dữ liệu.

Sau bài học, người học có thể:

- Xác định **grain** (đơn vị của một dòng) trước khi thiết kế bảng sự kiện.
- Phân biệt **fact**, **dimension**, khóa nghiệp vụ, khóa thay thế và quan hệ một-nhiều.
- Thiết kế mô hình sao để tính doanh thu, số đơn, số lượng theo nhiều chiều mà không đếm trùng.
- Nhận biết trường hợp nên chuẩn hóa chiều theo mô hình bông tuyết và chi phí đi kèm.
- Kiểm tra mô hình và các measure trong SQL, Excel, Power BI hoặc các công cụ BI khác.

## 1. Bắt đầu từ câu hỏi kinh doanh, chưa bắt đầu từ bảng nguồn

Giả sử doanh nghiệp bán lẻ cần dashboard trả lời các câu hỏi: **Doanh thu sau chiết khấu theo ngày là bao nhiêu?** Kênh `web` và `store` đóng góp thế nào? Nhóm sản phẩm nào tăng trưởng? Mỗi khách có bao nhiêu đơn?

Hệ thống vận hành có thể chứa các bảng `orders`, `order_lines`, `products`, `customers`, `payments`, `shipments`, `product_categories` với nhiều quan hệ và trạng thái. Nếu đưa nguyên các bảng này vào dashboard rồi nối theo mọi khóa có sẵn, số liệu có thể bị nhân đôi, bộ lọc hoạt động khó hiểu và các phép tính chậm. Một mô hình phân tích tốt tạo **giao diện dữ liệu đơn giản, có định nghĩa rõ** cho người lập báo cáo.

Quy trình thiết kế thường đi theo thứ tự:

1. **Chọn quy trình nghiệp vụ** cần đo: bán hàng, giao hàng, tồn kho, thanh toán, hỗ trợ khách hàng...
2. **Tuyên bố grain:** chính xác một dòng bảng fact đại diện cho điều gì?
3. **Liệt kê các chiều phân tích** cần gắn với từng dòng fact: ngày, sản phẩm, khách, kênh, cửa hàng...
4. **Chọn các số đo** có nghĩa tại grain đó: số lượng, giá trị dòng, chiết khấu...
5. **Xác định khóa, quy tắc lịch sử, thời điểm chốt và chất lượng dữ liệu** để truy vấn lại ra cùng kết quả.
6. **Chọn hình dạng star hay snowflake** trên cơ sở cách dùng thực tế và kiểm tra kết quả.

Không quyết định hình dạng chỉ vì có sẵn sơ đồ quan hệ nguồn. Mô hình phân tích giải quyết nhu cầu **tổng hợp và lọc số liệu**; mô hình vận hành thường ưu tiên ghi giao dịch chính xác và tránh bất nhất cập nhật.

## 2. Mô hình sao gồm những gì?

Một **bảng sự kiện (fact table)** lưu các sự kiện đo lường cùng khóa tham chiếu đến **bảng chiều (dimension table)**. Mỗi chiều mô tả một góc nhìn về sự kiện. Cấu trúc minh họa:

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : "date_key"
    DIM_PRODUCT ||--o{ FACT_SALES : "product_key"
    DIM_CUSTOMER ||--o{ FACT_SALES : "customer_key"
    DIM_CHANNEL ||--o{ FACT_SALES : "channel_key"
    FACT_SALES {
        bigint sales_line_key PK
        string order_id
        int line_no
        int date_key FK
        bigint product_key FK
        bigint customer_key FK
        int channel_key FK
        int quantity
        decimal gross_amount
        decimal discount_amount
        decimal net_amount
    }
    DIM_DATE {
        int date_key PK
        date calendar_date
        int month_number
        int calendar_year
    }
    DIM_PRODUCT {
        bigint product_key PK
        string product_id
        string product_name
        string category_name
        string department_name
    }
    DIM_CUSTOMER {
        bigint customer_key PK
        string customer_id
        string customer_segment
    }
    DIM_CHANNEL {
        int channel_key PK
        string channel_code
        string channel_name
    }
```

Trong sơ đồ, một dòng dimension có thể liên kết với **nhiều dòng fact**, còn mỗi dòng fact tham chiếu đến **một dòng** ở mỗi chiều liên quan. Đây là quan hệ `1:N` từ dimension sang fact. Các chiều **không cần nối lẫn nhau** để người dùng lọc trực tiếp mô hình sao.

### 2.1. Fact chứa gì?

Bảng `fact_sales` có thể lưu **một dòng cho mỗi dòng hàng đã ghi nhận bán** (`order_id`, `line_no`). Các cột thường có ba nhóm:

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Khóa liên kết chiều | `date_key`, `product_key`, `customer_key`, `channel_key` | Giúp lọc và nhóm theo thuộc tính. |
| Khóa nhận diện sự kiện | `sales_line_key`, `order_id`, `line_no` | Truy vết dòng giao dịch và chống nhân bản. |
| Số đo | `quantity`, `gross_amount`, `discount_amount`, `net_amount` | Dùng tổng hợp theo chiều phù hợp. |

`order_id` trong ví dụ là **dimension suy biến (degenerate dimension)**: mã đơn nằm ngay trong fact để đếm đơn và đối soát, không nhất thiết phải có riêng bảng `dim_order` nếu không có nhiều thuộc tính cấp đơn cần phân tích. Một đơn gồm nhiều dòng hàng sẽ xuất hiện nhiều lần ở fact; **đếm số đơn phải dùng `COUNT(DISTINCT order_id)`**, không dùng số dòng fact.

Các số đo cần được phân loại trước khi cộng:

- **Cộng được theo các chiều thông thường (additive):** số lượng bán, giá trị dòng đã phân bổ chính xác; tổng theo ngày/sản phẩm/kênh.
- **Cộng được có điều kiện (semi-additive):** số dư, lượng tồn snapshot có thể cộng theo cửa hàng/sản phẩm ở *cùng thời điểm*, nhưng cộng qua nhiều ngày thường vô nghĩa.
- **Không cộng trực tiếp (non-additive):** tỷ lệ hoàn thành, phần trăm chiết khấu, giá bán bình quân; phải tính lại từ tử số và mẫu số sau khi gộp nhóm.

### 2.2. Dimension chứa gì?

Một dimension cung cấp tên và thuộc tính để lọc/nhóm dữ liệu: `dim_product` có thể gồm mã sản phẩm, tên sản phẩm, nhóm hàng, ngành hàng, nhãn hiệu; `dim_date` gồm ngày lịch, tháng, quý, năm; `dim_customer` gồm phân khúc; `dim_channel` gồm web, cửa hàng và các kênh hợp lệ.

**Khóa nghiệp vụ (business/natural key)** như `product_id='P01'` đến từ hệ thống nguồn và giúp đối soát. **Khóa thay thế (surrogate key)** như `product_key=101` do tầng phân tích quản lý, đặc biệt hữu ích khi cần lưu **nhiều phiên bản lịch sử** của một mã sản phẩm. Fact tham chiếu khóa thay thế đúng với phiên bản có hiệu lực tại thời điểm sự kiện.

Bảng chiều phải có **một dòng duy nhất cho mỗi giá trị khóa mà fact tham chiếu**. Nếu một khóa của fact khớp hai dòng chiều, phép nối có thể nhân đôi doanh thu. Cần xác định giá trị `Unknown`/`Not assigned` có kiểm soát cho trường hợp thiếu khóa, kèm đo chất lượng; không lặng lẽ loại sự kiện có khóa sai khi tính KPI.

## 3. Khóa grain trước khi chọn chiều và số đo

Grain là lời cam kết về **độ chi tiết** của một dòng fact. Ví dụ:

| Quy trình | Grain phù hợp | Ví dụ số đo | Lưu ý |
|---|---|---|---|
| Bán hàng | Một dòng hàng trên đơn bán đã ghi nhận | Số lượng, doanh thu sau chiết khấu dòng | Đơn có nhiều sản phẩm sẽ có nhiều dòng. |
| Thanh toán | Một giao dịch thanh toán | Số tiền thu, hoàn tiền | Một đơn có thể thanh toán nhiều đợt. |
| Giao vận | Một lượt giao hoặc một sự kiện giao, tùy KPI | Thời gian giao, chi phí chuyến | Nhiều lượt giao có thể thuộc một đơn. |
| Tồn kho | Một SKU/cửa hàng/ngày chốt snapshot | Số lượng tồn cuối ngày | Không cộng lượng tồn qua các ngày. |
| Marketing | Một chiến dịch/kênh/ngày (nếu nguồn ở cấp này) | Chi phí, lượt hiển thị | Không thể chi tiết hóa đến khách nếu nguồn không có dữ liệu cấp khách. |

Không trộn số đo cấp **đơn hàng** vào fact cấp **dòng hàng** mà chưa quy định cách phân bổ. Chẳng hạn phí vận chuyển 30 nghìn đồng của đơn hai dòng: nếu đặt `shipping_fee=30` lên **cả hai** dòng, tổng phí sẽ thành 60. Có thể lưu phí ở fact cấp đơn riêng hoặc phân bổ theo quy tắc rõ ràng (theo giá trị, số lượng...), lưu dấu vết và kiểm tra tổng phân bổ bằng phí gốc.

## 4. Ví dụ thực hành: star schema cho doanh thu bán hàng

Toàn bộ số liệu sau đây là **giả định phục vụ học tập**. Dữ liệu đã được chuẩn hóa thành snapshot bán hàng cuối ngày; đơn bị hủy trước ghi nhận không có trong bảng. Các giá trị tiền đều tính bằng **nghìn đồng Việt Nam**, chưa bao gồm vận chuyển, thuế và hoàn trả. Trong ví dụ, `net_amount = gross_amount - discount_amount` trên từng dòng; đừng hiểu đây là doanh thu kế toán hoàn chỉnh nếu doanh nghiệp còn các khoản điều chỉnh khác.

### 4.1. Tập chiều và bảng fact

`dim_product` trong **mô hình sao** mang các thuộc tính nhóm hàng ngay trên mỗi dòng sản phẩm:

| `product_key` | `product_id` | Tên sản phẩm | `category_name` | `department_name` |
|---:|---|---|---|---|
| 101 | P01 | Gạo đóng túi | Thực phẩm | Hàng tiêu dùng |
| 102 | P02 | Tai nghe | Thiết bị | Điện tử |
| 103 | P03 | Bánh đóng hộp | Thực phẩm | Hàng tiêu dùng |

`dim_channel`: `1 = web`, `2 = store`. `dim_customer`: `201 = C01`, `202 = C02`, `203 = C03`. `dim_date`: `20260701 = 01/07/2026`, `20260702 = 02/07/2026`. Mỗi bảng chiều có khóa duy nhất tương ứng.

`fact_sales` có đúng **5 dòng**, mỗi dòng đại diện một dòng hàng trong đơn:

| `order_id` | `line_no` | `date_key` | `product_key` | `customer_key` | `channel_key` | `quantity` | `gross_amount` | `discount_amount` | `net_amount` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S101 | 1 | 20260701 | 101 | 201 | 1 | 2 | 200 | 20 | 180 |
| S101 | 2 | 20260701 | 102 | 201 | 1 | 1 | 300 | 0 | 300 |
| S102 | 1 | 20260702 | 101 | 202 | 2 | 1 | 100 | 0 | 100 |
| S103 | 1 | 20260702 | 103 | 202 | 1 | 3 | 150 | 15 | 135 |
| S104 | 1 | 20260702 | 102 | 203 | 2 | 2 | 600 | 60 | 540 |

Các kết quả cơ sở phải đối soát được:

- **Số dòng bán:** 5; **số đơn:** 4 (`S101`, `S102`, `S103`, `S104`).
- **Số lượng bán:** `2 + 1 + 1 + 3 + 2 = 9` đơn vị.
- **Doanh thu gộp:** `200 + 300 + 100 + 150 + 600 = 1.350` nghìn đồng.
- **Chiết khấu:** `20 + 0 + 0 + 15 + 60 = 95` nghìn đồng.
- **Doanh thu sau chiết khấu:** `1.350 - 95 = 1.255` nghìn đồng.

Khi nhóm theo **nhóm hàng**, mô hình sao cho phép lọc `dim_product.category_name` rồi tổng hợp `fact_sales.net_amount`:

| Nhóm hàng | Các dòng fact | Doanh thu sau chiết khấu (nghìn đồng) |
|---|---|---:|
| Thực phẩm | S101-1, S102-1, S103-1 | 415 |
| Thiết bị | S101-2, S104-1 | 840 |
| **Tổng** | **5 dòng** | **1.255** |

Theo kênh: `web = 180 + 300 + 135 = 615`; `store = 100 + 540 = 640`; tổng vẫn là **1.255**. Nếu tính **số đơn phân theo nhóm hàng**, mỗi nhóm có thể đếm đơn `S101`; do đó tổng số đơn của các nhóm *không nhất thiết bằng* số đơn toàn hệ thống. Đó là tính chất của `DISTINCTCOUNT`, không phải lỗi dữ liệu.

### 4.2. SQL truy vấn trên mô hình sao

Giả sử `dim_product.product_key` là khóa chính duy nhất, `fact_sales.product_key` là khóa ngoại hợp lệ; mỗi dòng fact có một `sales_line_key` duy nhất và bộ (`order_id`, `line_no`) không lặp. Truy vấn SQL thông dụng:

```sql
SELECT
    p.category_name,
    SUM(f.quantity) AS units_sold,
    SUM(f.net_amount) AS net_sales_thousand_vnd,
    COUNT(*) AS sales_lines,
    COUNT(DISTINCT f.order_id) AS distinct_orders
FROM fact_sales AS f
JOIN dim_product AS p
    ON f.product_key = p.product_key
GROUP BY p.category_name
ORDER BY p.category_name;
```

Kỳ vọng `net_sales_thousand_vnd`: **Thực phẩm 415**, **Thiết bị 840**. Số đơn phân nhóm lần lượt là **3** và **2**; số đơn toàn hệ thống là **4** (vì `S101` xuất hiện trong cả hai nhóm).

Để chọn kỳ, ưu tiên dùng `dim_date` với một ranh giới rõ ràng:

```sql
SELECT SUM(f.net_amount) AS net_sales_thousand_vnd
FROM fact_sales AS f
JOIN dim_date AS d
  ON f.date_key = d.date_key
WHERE d.calendar_date >= DATE '2026-07-01'
  AND d.calendar_date <  DATE '2026-08-01';
```

Với dữ liệu mẫu, kết quả là **1.255**. Cần xác nhận `date_key` đại diện cho **ngày ghi nhận bán** đã quy đổi về múi giờ nghiệp vụ, không phải tình cờ là ngày tải vào kho dữ liệu.

## 5. Vì sao mô hình sao thường là điểm khởi đầu tốt?

Mô hình sao thường phù hợp khi đội BI cần dashboard dùng chung cho các phòng ban, nhiều người tự phục vụ bằng PivotTable hoặc kéo thả trường trong công cụ trực quan.

- **Dễ hiểu:** `fact_sales` chứa số tiền và số lượng; `dim_product` chứa tên và nhóm hàng; quan hệ có thể đọc được.
- **Ít đường nối hơn:** người dùng lọc theo thuộc tính chiều mà không phải tự nối nhiều bảng phân cấp.
- **Thuận với công cụ BI:** một chiều lọc nhiều dòng fact qua quan hệ một-nhiều, giảm nhu cầu tạo quan hệ mơ hồ hoặc dùng lọc hai chiều tùy tiện.
- **Định nghĩa KPI nhất quán:** các measure tổng hợp từ bảng fact tập trung, tái sử dụng giữa bảng tính, báo cáo và dashboard.
- **Dễ kiểm tra:** đối soát theo từng chiều và phát hiện khóa không khớp, mất dòng hoặc nhân đôi.

Đánh đổi chính là **lặp lại thuộc tính mô tả**: nếu có 100.000 sản phẩm trong 20 nhóm hàng, tên nhóm hàng lặp trên nhiều dòng `dim_product`. Sự lặp này thường chấp nhận được trong mô hình phân tích, đặc biệt khi công cụ nén dữ liệu cột hiệu quả. Nó khác với việc lặp **fact** làm nhân đôi doanh thu: thuộc tính nhóm hàng lặp trong dimension là chủ đích thiết kế.

## 6. Mô hình bông tuyết là gì?

Với **snowflake schema**, một dimension được tách thành các bảng theo quan hệ phân cấp. Thay vì lặp `category_name` và `department_name` trên mọi sản phẩm, có thể tách thành `dim_category` và `dim_department`:

```mermaid
erDiagram
    DIM_DEPARTMENT ||--o{ DIM_CATEGORY : "department_key"
    DIM_CATEGORY ||--o{ DIM_PRODUCT : "category_key"
    DIM_PRODUCT ||--o{ FACT_SALES : "product_key"
    DIM_DATE ||--o{ FACT_SALES : "date_key"
    DIM_CUSTOMER ||--o{ FACT_SALES : "customer_key"
    DIM_CHANNEL ||--o{ FACT_SALES : "channel_key"
    DIM_DEPARTMENT {
        int department_key PK
        string department_name
    }
    DIM_CATEGORY {
        int category_key PK
        int department_key FK
        string category_name
    }
    DIM_PRODUCT {
        bigint product_key PK
        string product_id
        string product_name
        int category_key FK
    }
    FACT_SALES {
        bigint sales_line_key PK
        bigint product_key FK
        decimal net_amount
    }
```

Trong ví dụ, dữ liệu chiều có thể trở thành:

| Bảng | Khóa | Thuộc tính |
|---|---|---|
| `dim_department` | `department_key=10` | `department_name='Hàng tiêu dùng'` |
| `dim_department` | `department_key=20` | `department_name='Điện tử'` |
| `dim_category` | `category_key=1001` | `category_name='Thực phẩm'`, `department_key=10` |
| `dim_category` | `category_key=1002` | `category_name='Thiết bị'`, `department_key=20` |
| `dim_product` | `product_key=101` | `product_id='P01'`, `category_key=1001` |
| `dim_product` | `product_key=102` | `product_id='P02'`, `category_key=1002` |
| `dim_product` | `product_key=103` | `product_id='P03'`, `category_key=1001` |

**Fact không đổi grain và số tiền khi chuyển từ star sang snowflake.** Chỉ thay cách lưu thuộc tính chiều. Đây không phải một loại chỉ số mới và cũng không tự sửa được lỗi nhân bản fact.

Truy vấn snowflake cần thêm các phép nối:

```sql
SELECT
    c.category_name,
    d.department_name,
    SUM(f.net_amount) AS net_sales_thousand_vnd
FROM fact_sales AS f
JOIN dim_product AS p
    ON f.product_key = p.product_key
JOIN dim_category AS c
    ON p.category_key = c.category_key
JOIN dim_department AS d
    ON c.department_key = d.department_key
GROUP BY c.category_name, d.department_name;
```

Kết quả vẫn phải là **Thực phẩm 415**, **Thiết bị 840**, tổng **1.255**. Nếu `dim_category` có hai bản ghi cùng `category_key`, phép nối sẽ nhân dữ liệu; cần ràng buộc khóa duy nhất và kiểm tra các khóa tham chiếu, nhất là với phiên bản phân cấp theo thời gian.

### 6.1. Điểm mạnh và chi phí của snowflake

Chuẩn hóa chiều có thể hữu ích khi danh mục phân cấp **lớn, được quản trị tập trung, tái sử dụng nhiều nơi** và cập nhật độc lập. Ví dụ, một bảng đơn vị hành chính chuẩn có quan hệ tỉnh → vùng, hoặc một hệ phân cấp sản phẩm đa tầng được nhiều hệ thống dùng chung. Việc chuẩn hóa giảm lặp thông tin và giúp quản lý quyền sửa dữ liệu mô tả tại một đầu mối.

Đổi lại, truy vấn cần thêm join, sơ đồ khó dùng hơn cho người không chuyên và bộ lọc có thể cần đi qua nhiều quan hệ. Chi phí truy vấn thực tế tùy hệ quản trị, số dòng, chỉ mục, tối ưu hóa và chế độ Import/DirectQuery; **không thể khẳng định snowflake luôn chậm hoặc luôn tiết kiệm dung lượng hơn**. Một dimension star có thuộc tính chuỗi được nén tốt đôi khi tiết kiệm và dễ dùng hơn nhiều bảng chiều nhỏ.

## 7. Khi nào nên chọn star, khi nào chọn snowflake?

| Tiêu chí | Star schema | Snowflake schema |
|---|---|---|
| Tổ chức chiều | Thuộc tính mô tả được gom trong một bảng chiều rộng. | Thuộc tính phân cấp nằm trong các bảng chiều liên quan. |
| Số phép nối | Thường ít và dễ lần theo. | Thường nhiều hơn từ fact đến cấp phân cấp. |
| Trải nghiệm tự phục vụ | Dễ chọn trường, dễ hiểu quan hệ. | Cần tài liệu/semantic model để người dùng không chọn nhầm khóa. |
| Lặp thuộc tính | Có lặp tên/thuộc tính mô tả theo sản phẩm. | Giảm lặp thông tin tại các bảng cấp trên. |
| Quản trị phân cấp | Tối giản khi phân cấp ổn định, cập nhật không quá phức tạp. | Có lợi khi phân cấp là thực thể chung, lớn, nhiều nhóm cùng duy trì. |
| Xử lý lịch sử | Có thể dùng SCD2 ở bảng chiều đã làm phẳng. | Cần đồng bộ hiệu lực lịch sử giữa nhiều bảng cấp nếu thay đổi phân cấp. |
| Rủi ro chính | Bảng chiều rộng, quản lý giá trị mô tả lặp. | Join phức tạp, đường lọc dài, nguy cơ mất/nhân dòng nếu khóa không chuẩn. |
| Lựa chọn ban đầu | **Mặc định phù hợp** với nhiều báo cáo và dashboard BI. | **Cân nhắc có chủ đích** nếu lợi ích quản trị/vận hành vượt chi phí phức tạp. |

### Các trường hợp thường hợp với mô hình sao

- Dashboard KPI hoạt động theo ngày/kênh/sản phẩm, cần người dùng Power BI, Excel hoặc Tableau kéo thả dễ dàng.
- Dimension sản phẩm/khách hàng đủ gọn để chứa trực tiếp nhóm hàng, phân khúc, vùng trong một bảng.
- Nhóm phân tích muốn tập trung vào tính đúng của fact, quan hệ và measure trước khi tối ưu chi tiết.
- Các phân cấp ít cấp hoặc cập nhật theo lô, có thể được xử lý tại bước ETL/Power Query rồi lưu thành chiều đã làm phẳng.

### Các trường hợp có cơ sở để dùng snowflake

- Hệ thống có **phân cấp nhiều cấp** và được quản trị như một danh mục chung, ví dụ `sản phẩm → nhóm → ngành → khối`, với khóa và quyền sở hữu rõ ràng.
- Một bảng cấp cao được **tái sử dụng thực sự** bởi nhiều chiều hoặc nhiều mô hình và việc cập nhật riêng mang lại lợi ích vận hành rõ.
- Dữ liệu mô tả quá lớn hoặc thay đổi thường xuyên đến mức chi phí bảo trì dimension làm phẳng đáng kể; đã đo trên tải thực tế để chứng minh.
- Nền tảng truy vấn hoặc tầng semantic model xử lý tốt quan hệ phân cấp, có đội ngũ chịu trách nhiệm ẩn bớt độ phức tạp khỏi người lập báo cáo.

Không chọn snowflake chỉ vì “chuẩn hóa luôn tốt hơn”. Nếu người dùng phải tạo thêm hàng chục quan hệ, chọn sai chiều hay bật lọc hai hướng để sửa lỗi hiển thị, hãy cân nhắc **giữ snowflake ở kho dữ liệu gốc nhưng xuất bản một dimension phẳng cho tầng BI**. Hai tầng có thể tổ chức khác nhau trong cùng kiến trúc.

## 8. Quy tắc lịch sử và quan hệ có thể làm sai cả hai mô hình

### 8.1. Thuộc tính thay đổi theo thời gian: SCD Type 2

Giả sử `P01` được chuyển từ nhóm **Thực phẩm** sang nhóm **Quà tặng** từ ngày 01/08/2026. Nếu ghi đè trực tiếp `category_name` trên một dòng `dim_product`, báo cáo tháng 7 chạy lại có thể bất ngờ đổi doanh thu từ nhóm Thực phẩm sang Quà tặng.

Nếu doanh nghiệp yêu cầu **báo cáo theo phân loại tại lúc bán**, có thể dùng Slowly Changing Dimension Type 2 (SCD2):

| `product_key` | `product_id` | Nhóm | `valid_from` | `valid_to` (không bao gồm) |
|---:|---|---|---|---|
| 101 | P01 | Thực phẩm | 01/01/2026 | 01/08/2026 |
| 104 | P01 | Quà tặng | 01/08/2026 | `NULL` (đang hiệu lực) |

Các giao dịch tháng 7 trỏ đến `product_key=101`; giao dịch sau ngày 01/08 trỏ đến `104`, giả định ngày bán đúng vùng giờ và quy tắc hiệu lực đã chốt. **Không nối fact với dimension SCD2 chỉ bằng `product_id`**, vì mỗi mã có thể có nhiều dòng lịch sử dẫn đến nhân doanh thu. Việc gán `product_key` thích hợp phải diễn ra trong ETL dựa vào khóa nghiệp vụ và khoảng hiệu lực.

Nếu doanh nghiệp muốn xem **lịch sử theo phân loại hiện tại**, đó là một yêu cầu khác: cần xác định rõ logic hồi tố, bảng ánh xạ phân loại hiện tại hoặc một lớp measure/semantic riêng. Mô hình sao hay bông tuyết đều cần chính sách này; snowflake còn cần giải quyết phiên bản lịch sử của các bảng phân cấp.

### 8.2. Nhiều-nghiều và nhiều bảng fact

Một đơn có thể thuộc **nhiều chiến dịch**, một khách có thể thuộc **nhiều phân khúc**, một sản phẩm có thể nằm trong **nhiều nhóm marketing**. Nếu nối trực tiếp bảng nhiều-nhiều vào fact rồi `SUM(net_amount)`, mỗi dòng bán có thể bị nhân theo số nhãn. Có thể dùng **bridge table** với quy tắc gán trọng số (khi cần phân bổ), hoặc tách rõ KPI **có thể đếm lặp theo từng nhãn** với KPI **không được đếm lặp toàn hệ thống**.

Khi có cả `fact_sales` (dòng bán) và `fact_inventory_daily` (SKU/cửa hàng/ngày), hai fact có **grain khác nhau**. Không nối hai fact trực tiếp theo ngày/sản phẩm để tổng hợp, vì một SKU trong một ngày có thể bán nhiều dòng nhưng chỉ có một bản ghi tồn, dẫn đến nhân tồn kho. Hãy dùng **các chiều chung đã chuẩn hóa (conformed dimensions)** như `dim_date`, `dim_product` và `dim_store` để tạo các measure riêng, sau đó hiển thị trong cùng báo cáo. Tồn kho cuối kỳ cần lấy snapshot cuối kỳ theo chính sách, không dùng `SUM` tồn kho mọi ngày.

### 8.3. Nhiều vai trò thời gian

Đơn có thể có `order_date`, `paid_date`, `shipped_date`, `delivered_date`. Cần nêu ngày nào đo chỉ số. Trong Power BI có thể có một quan hệ ngày **active** và các quan hệ **inactive** dùng khi tính measure phù hợp, hoặc tạo các dimension ngày theo vai trò (role-playing dimensions) nếu cần lọc độc lập và trực quan. Không dựa vào một bộ lọc ngày mơ hồ rồi gọi đó là “doanh thu tháng”.

## 9. Triển khai với Excel, Power BI, Tableau và Looker

### Power BI

Với ví dụ star, tạo quan hệ `DimDate[date_key]` → `FactSales[date_key]`, `DimProduct[product_key]` → `FactSales[product_key]`, tương tự cho khách và kênh. Đầu dimension có khóa **duy nhất**, phía fact là **nhiều**; thường dùng **lọc một chiều từ dimension đến fact**. Không mặc định bật quan hệ hai chiều để sửa một visual không đúng; cần tìm nguyên nhân khóa, grain hoặc measure.

Tạo measure DAX:

```dax
Net Sales = SUM('FactSales'[net_amount])
Units Sold = SUM('FactSales'[quantity])
Orders = DISTINCTCOUNT('FactSales'[order_id])
Average Order Value = DIVIDE([Net Sales], [Orders])
```

Với toàn bộ ví dụ: `Net Sales = 1.255` nghìn đồng, `Units Sold = 9`, `Orders = 4`, `Average Order Value = 313,75` nghìn đồng/đơn. Nếu muốn đo **tỷ lệ chiết khấu** trên tổng doanh thu gộp, dùng `DIVIDE(SUM(discount_amount), SUM(gross_amount))`, không lấy trung bình các phần trăm từng dòng.

Khi kho dữ liệu được tổ chức snowflake, một phương án là làm phẳng bảng sản phẩm trong Power Query trước khi nạp vào mô hình; phương án khác là giữ các chiều phân cấp và thiết lập đường lọc rõ ràng. Chọn phương án qua kiểm tra chức năng, dung lượng và hiệu năng thật, thay vì giả định một cấu hình luôn tối ưu.

### Excel, Tableau và Looker

- **Excel Data Model/Power Pivot:** nạp bảng fact và các bảng dimension, tạo quan hệ theo khóa, dùng PivotTable và measure. Nếu chỉ dùng `VLOOKUP`/`XLOOKUP` để làm bảng phẳng, cần kiểm tra chiều không có khóa trùng và các dòng fact không bị mất.
- **Tableau:** khai báo quan hệ dựa trên grain và khóa; phân biệt relationship ở logical layer với physical join, vì physical join sai cardinality có thể nhân số dòng. Xác minh tổng bằng đối soát mẫu.
- **Looker:** khai báo view của fact và dimension, join với `relationship`/khóa thích hợp trong Explore; kiểm thử số đo và xử lý fanout. Tầng semantic model nên cung cấp tên chỉ số và đường drill-down rõ ràng.

Với mọi công cụ, phân cấp như `ngành → nhóm → sản phẩm` cần khớp dữ liệu thực và không làm mất số bán khi cấp trên trống. Các measure phải được thiết kế trên **grain và tập dữ liệu đã được xác nhận**; thay đổi định nghĩa phân loại phải được quản lý phiên bản.

## 10. Checklist kiểm thử trước khi công bố mô hình

| Kiểm tra | Cách làm | Kỳ vọng trong ví dụ |
|---|---|---|
| **Grain fact** | Kiểm tra `sales_line_key` hoặc (`order_id`, `line_no`) duy nhất. | 5 dòng, không trùng. |
| **Khóa dimension** | `product_key`, `date_key`, `customer_key`, `channel_key` duy nhất ở từng chiều. | Mỗi dòng fact khớp đúng một bản ghi chiều. |
| **Bảo toàn dòng fact** | So sánh `COUNT` và tổng số tiền trước/sau join. | Không mất hoặc nhân dòng; doanh thu vẫn 1.255. |
| **Tổng theo nhóm** | Tính doanh thu theo sản phẩm/nhóm/kênh. | Nhóm hàng: 415 + 840 = 1.255; kênh: 615 + 640 = 1.255. |
| **Đếm đơn** | Dùng distinct order ID và kiểm tra đơn nhiều dòng. | 4 đơn trên 5 dòng; S101 không bị đếm 2 lần ở tổng. |
| **Nhân bản do snowflake** | Kiểm tra quan hệ `dim_product` → `dim_category` → `dim_department` là nhiều-một. | Không trùng khóa phân cấp; tổng sau join không đổi. |
| **Dữ liệu thiếu** | Báo cáo khóa dimension rỗng/không khớp, xử lý Unknown có chủ đích. | Không âm thầm mất doanh thu vì `INNER JOIN` loại dòng lỗi. |
| **Lịch sử** | Thử sản phẩm đổi nhóm qua ngày hiệu lực; kiểm tra fact gắn đúng phiên bản. | Tháng 7 vẫn là nhóm cũ nếu KPI dùng phân loại tại lúc bán. |
| **Kỳ báo cáo** | Đối soát ranh giới ngày/múi giờ, lịch tải và thời điểm chốt. | Tổng cho tháng 7 trên ngày ghi nhận bán là 1.255. |
| **Phục vụ BI** | Kiểm tra slicer, measure, thời gian tải và độ ổn định ở dữ liệu thực. | Các công cụ cho cùng kết quả với một định nghĩa. |

Các phép kiểm tra này nên chạy lại sau thay đổi ETL, khóa dimension, cập nhật phân cấp hoặc điều chỉnh chính sách lịch sử. Nếu dữ liệu đến muộn, cần chính sách cập nhật fact/dimension và cách công bố lại kỳ cũ. Thêm cột nguồn và phiên bản mô hình nếu cần đối soát từ dashboard trở lại giao dịch.

## 11. Bài tập tự thực hành

Sử dụng **đúng dữ liệu giả định ở mục 4**, không thay đổi số liệu và đơn vị.

1. Chỉ ra grain của `fact_sales` và giải thích tại sao `COUNT(*)` không phải số đơn. Tính số dòng, số đơn, số lượng và doanh thu sau chiết khấu.
2. Tính doanh thu sau chiết khấu của nhóm **Thực phẩm** và của kênh **store**. Chứng minh rằng cả hai cách phân tổ vẫn đối soát được về tổng 1.255.
3. Nếu đội dữ liệu tách `dim_product` thành `dim_product → dim_category → dim_department` mà không thay `fact_sales`, hình dạng mô hình mới gọi là gì? Những khóa nào phải duy nhất?
4. Nếu một phép nối sai làm `product_key=101` khớp với **hai** dòng dimension, các dòng S101-1 và S102-1 bị nhân đôi. Tổng doanh thu sẽ bị tăng thêm bao nhiêu?
5. Ngày 01/08/2026, P01 được đổi sang nhóm Quà tặng. Muốn giữ báo cáo lịch sử tháng 7 theo nhóm cũ, hãy chỉ ra trường/khoá phải dùng và lỗi khi nối lịch sử bằng `product_id`.
6. Một người tạo dashboard cộng `stock_qty` của bảng snapshot tồn kho ngày 01/07 và 02/07 để gọi là “tồn kho tháng 7”. Tại sao kết quả không hợp lý? Hãy nêu phương pháp thay thế.

### Đáp án tự đối chiếu

1. Grain là **dòng hàng trong đơn**. `COUNT(*) = 5`, `COUNT(DISTINCT order_id) = 4`, tổng số lượng **9**, tổng doanh thu sau chiết khấu **1.255 nghìn đồng**.
2. Thực phẩm: `180 + 100 + 135 = 415`; Thiết bị: `300 + 540 = 840`. Kênh store: `100 + 540 = 640`; web: `180 + 300 + 135 = 615`. Cả hai kiểu phân nhóm đều cộng về **1.255**.
3. Đó là **snowflake schema**. Các khóa `product_key`, `category_key`, `department_key` phải duy nhất trong bảng sở hữu; mỗi khóa ngoại tham chiếu đúng một bản ghi chiều có hiệu lực.
4. Hai dòng liên quan P01 có doanh thu `180 + 100 = 280`, nên kết quả bị tăng thêm **280**, từ 1.255 lên **1.535 nghìn đồng**, nếu mỗi dòng bị lặp đúng một lần.
5. Lưu phiên bản SCD2 với **khóa thay thế** `product_key=101` cho lịch sử đến hết 31/07 và `104` từ 01/08; fact phải được gán khóa theo thời điểm bán. Nối qua `product_id='P01'` sẽ khớp cả hai phiên bản và có thể nhân số tiền.
6. Tồn kho là **snapshot**, không cộng được qua các ngày; cần chọn tồn kho cuối kỳ (hoặc trung bình tồn kho theo định nghĩa rõ ràng) tại cùng cấp SKU/cửa hàng, sau đó mới tổng hợp các SKU/cửa hàng hợp lệ.

## 12. Mẫu quyết định thiết kế có thể dùng lại

Trước khi thông qua mô hình, ghi lại ngắn gọn:

| Nội dung | Câu hỏi cần có câu trả lời |
|---|---|
| Nhu cầu | KPI và quyết định nào cần mô hình này? Ai sử dụng báo cáo? |
| Grain | Một dòng fact tương ứng với một sự kiện/ảnh chụp nào? |
| Khóa | Khóa nhận diện fact, khóa nghiệp vụ và khóa thay thế của dimension là gì? |
| Measure | Số đo nào cộng được, số đo nào cần tỷ lệ hoặc lấy snapshot cuối kỳ? |
| Dimension | Phân tích theo ngày, sản phẩm, khách hàng, kênh, vùng nào? |
| Lịch sử | Thuộc tính thay đổi theo thời gian được giữ lịch sử hay ghi đè? |
| Lý do chọn star/snowflake | Lợi ích về sử dụng, quản trị, dung lượng và truy vấn nào đã được kiểm tra? |
| Chất lượng | Quy tắc khóa duy nhất, khóa không khớp, bản ghi đến muộn và đối soát tổng là gì? |
| Công cụ BI | Quan hệ, đường lọc và measure đã chạy đúng trong Excel/Power BI/Tableau/Looker chưa? |

**Nguyên tắc áp dụng:** hãy bắt đầu bằng **grain và định nghĩa KPI**, thường xuất bản **star schema** dễ dùng cho tầng báo cáo. Chỉ chuẩn hóa thành **snowflake schema** khi có lợi ích cụ thể từ việc quản trị phân cấp hay bảo trì dimension, rồi kiểm tra rằng phép nối bổ sung không thay đổi số đơn, số lượng hoặc doanh thu. Chất lượng của mô hình được chứng minh bằng **kết quả đối soát và khả năng trả lời đúng câu hỏi kinh doanh**, không phải số lượng bảng hay độ phức tạp của sơ đồ.
