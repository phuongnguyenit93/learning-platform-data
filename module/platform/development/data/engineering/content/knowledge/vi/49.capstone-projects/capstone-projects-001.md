# Thiết kế kho dữ liệu từ mô hình nghiệp vụ đến fact và dimension

## 1. Mục tiêu của bài thực hành tổng hợp

Một sơ đồ có nhiều bảng hình sao chưa chắc đã là kho dữ liệu đúng. Nếu chưa thống nhất “một dòng dữ liệu đại diện cho điều gì”, phép cộng doanh số có thể đúng ở một báo cáo và sai ở báo cáo khác.

Bài capstone này đi từ quy trình bán hàng, hợp đồng chỉ số và dữ liệu nguồn đến mô hình chiều, quy tắc nạp dữ liệu, kiểm thử và đối soát. Phạm vi thuộc Data Engineering: thiết kế warehouse có thể triển khai trên cơ sở dữ liệu phân tích hoặc lớp Gold của lakehouse; xây dựng luồng batch/CDC; điều phối, quản lý chất lượng và ghi nhận nguồn gốc dữ liệu.

Sau bài học, bạn cần có khả năng:

- Chuyển một câu hỏi nghiệp vụ thành quy trình, grain và chỉ số có thể kiểm chứng.
- Phân biệt entity trong hệ thống giao dịch với dimension, fact và định danh suy biến trong kho dữ liệu.
- Thiết kế fact giao dịch, dimension dùng chung và lịch sử SCD Type 2.
- Xử lý quan hệ một-nhiều giữa đơn hàng, hóa đơn, thanh toán và trả hàng mà không nhân bản số liệu.
- Xây dựng kế hoạch nạp lại an toàn, kiểm thử và đối soát đủ để bàn giao một sản phẩm dữ liệu.

Các giá trị trong bài là dữ liệu giả lập phục vụ học tập. Không cần kết nối dịch vụ đám mây hay vận hành hệ thống thật.

## 2. Đề bài: kho phân tích cho một cửa hàng thương mại điện tử

### 2.1. Quy trình nghiệp vụ

Cửa hàng nhận đơn hàng, xuất hóa đơn cho hàng bán, nhận tiền theo một hoặc nhiều lần và có thể chấp nhận trả lại một phần hàng đã bán.

Quy trình tổng quát:

```mermaid
flowchart LR
    A[Đơn hàng] --> B[Dòng đơn hàng]
    B --> C[Dòng hóa đơn]
    C --> D[Dòng trả hàng được duyệt]
    E[Hóa đơn] --> F[Các lần nhận tiền]
    C --> E
    D --> G[Hoàn tiền thực tế]
```

Sơ đồ mô tả quan hệ nghiệp vụ, không khẳng định tất cả các sự kiện xảy ra cùng ngày.

Các quan hệ cần giữ rõ:

- Một đơn hàng có nhiều dòng.
- Một dòng đơn hàng có thể được xuất thành nhiều dòng hóa đơn, chẳng hạn khi giao từng phần.
- Một hóa đơn có nhiều dòng hàng và nhiều lần nhận tiền.
- Một dòng hóa đơn có thể có nhiều lần trả hàng một phần.
- Duyệt trả hàng và thực sự hoàn tiền là hai sự kiện khác nhau.

Do đó, khóa `order_id + order_line_no` **không đủ** để định danh một giao dịch bán ở cấp dòng hóa đơn.

### 2.2. Câu hỏi cần trả lời

1. Doanh số hàng hóa trước thuế trong tháng là bao nhiêu?
2. Sau các khoản trả hàng được duyệt trong tháng, doanh số thuần là bao nhiêu?
3. Số lượng bán, số lượng trả và số lượng thuần theo sản phẩm là bao nhiêu?
4. Doanh số theo tỉnh của khách hàng **tại thời điểm bán** thay đổi thế nào?
5. Có bao nhiêu hóa đơn, đơn hàng và khách hàng phát sinh mua?
6. Tiền nhận thực tế khác doanh số ở điểm nào?
7. Tổng trên dashboard có đối soát được với từng dòng hóa đơn nguồn không?

Không đánh đồng “doanh số” trong bài với doanh thu kế toán đã được ghi nhận theo một chuẩn mực cụ thể. Không dùng thời điểm nhận tiền để thay thế thời điểm xuất hóa đơn.

### 2.3. Phạm vi và giả định

| Nội dung | Quy ước của capstone |
|---|---|
| Hệ thống nguồn | Một ERP, mã nguồn `ERP` |
| Tiền tệ | Chỉ VND; không có quy đổi ngoại tệ |
| Thời gian | Timestamp nguồn, khoảng hiệu lực SCD và ngày báo cáo đều theo UTC |
| Hóa đơn | Chỉ hóa đơn đã phát hành hợp lệ; hủy và bút toán đảo nằm ngoài bộ dữ liệu mẫu |
| Chiết khấu | Số tiền chiết khấu cuối cùng đã được phân bổ về từng dòng |
| Thuế | Lấy từ hóa đơn nguồn; các số tiền thuế giả lập không phải hướng dẫn áp dụng thuế |
| Trả hàng | Ghi nhận khi được duyệt, theo phần giá trị hàng hóa của giao dịch gốc |
| Gán địa lý cho trả hàng | Dùng tỉnh của khách tại giao dịch bán gốc |
| Trạng thái khách hàng | Thay đổi tỉnh phải giữ lịch sử |
| Sản phẩm | Giữ lịch sử tên/nhóm sản phẩm nếu thay đổi có ý nghĩa phân tích |

Trong hệ thống thực tế, cần thỏa thuận múi giờ báo cáo với nghiệp vụ trước khi tạo khóa ngày. UTC chỉ là quy ước cố định của bài này.

### 2.4. Dữ liệu đầu vào đủ để tự thực hành

#### Lịch sử khách hàng

Khoảng hiệu lực dùng quy tắc nửa mở `[valid_from, valid_to)`: bao gồm đầu khoảng, không bao gồm cuối khoảng.

| customer_id | province | valid_from UTC | valid_to UTC |
|---|---|---|---|
| C001 | Đà Nẵng | 2026-01-01 00:00:00 | 2026-02-15 00:00:00 |
| C001 | Hà Nội | 2026-02-15 00:00:00 | 9999-12-31 00:00:00 |
| C002 | TP.HCM | 2026-01-01 00:00:00 | 9999-12-31 00:00:00 |

C002 chưa mua hàng trong kỳ, nhưng vẫn là khách hàng hợp lệ trong dimension.

#### Sản phẩm và kênh

| product_id | product_name | category | valid_from UTC | valid_to UTC |
|---|---|---|---|---|
| P10 | Bàn phím | Phụ kiện | 2026-01-01 00:00:00 | 9999-12-31 00:00:00 |
| P20 | Màn hình | Hiển thị | 2026-01-01 00:00:00 | 9999-12-31 00:00:00 |

Mọi giao dịch trong dữ liệu mẫu đều thuộc kênh `WEB`, tên hiển thị “Website”.

#### Dòng hóa đơn

Đơn giá, chiết khấu và tiền thuế đều tính bằng VND. Timestamp cũng là thời điểm nghiệp vụ dùng để tra phiên bản khách hàng và sản phẩm.

| invoice_id | line_no | order_id | order_line_no | invoice_ts UTC | customer_id | product_id | qty | unit_price | discount_amount | tax_amount |
|---|---:|---|---:|---|---|---|---:|---:|---:|---:|
| I1001 | 1 | O9001 | 1 | 2026-02-10 09:00:00 | C001 | P10 | 2 | 500000 | 100000 | 90000 |
| I1001 | 2 | O9001 | 2 | 2026-02-10 09:00:00 | C001 | P20 | 1 | 3000000 | 300000 | 270000 |
| I1002 | 1 | O9002 | 1 | 2026-02-20 10:00:00 | C001 | P10 | 1 | 500000 | 0 | 50000 |

Các dòng này đều có `source_system = ERP`, `channel_code = WEB`. Trong lần nạp đầu, có thể dùng `source_updated_at = invoice_ts` cho bộ mẫu.

#### Trả hàng được duyệt

| return_id | return_line_no | approved_ts UTC | invoice_id | invoice_line_no | returned_qty | net_return_amount | tax_return_amount |
|---|---:|---|---|---:|---:|---:|---:|
| R2001 | 1 | 2026-02-25 08:00:00 | I1001 | 1 | 1 | 450000 | 45000 |

Một chiếc bàn phím trong dòng I1001/1 có giá trị hàng hóa sau chiết khấu là `900000 / 2 = 450000`. Đây là cơ sở cho khoản trả hàng trong ví dụ.

#### Dòng tiền để đối chiếu

| event_id | event_ts UTC | invoice_id | Loại sự kiện | cash_amount |
|---|---|---|---|---:|
| PAY01 | 2026-02-11 08:00:00 | I1001 | Nhận tiền | 2000000 |
| PAY02 | 2026-02-12 08:00:00 | I1001 | Nhận tiền | 1960000 |
| PAY03 | 2026-02-20 11:00:00 | I1002 | Nhận tiền | 550000 |
| REF01 | 2026-03-01 08:00:00 | I1001 | Hoàn tiền | 495000 |

Đây là bốn sự kiện độc lập. Khoản hoàn tiền tháng 3 không chuyển ngày duyệt trả hàng từ tháng 2 sang tháng 3.

## 3. Viết hợp đồng chỉ số trước khi thiết kế bảng

Hợp đồng chỉ số phải trả lời: tính gì, từ sự kiện nào, ở cấp nào, dùng ngày nào, đơn vị gì và xử lý ngoại lệ ra sao.

| Chỉ số | Công thức/quy tắc | Ngày dùng để báo cáo |
|---|---|---|
| Giá trị hàng hóa trước chiết khấu | `gross_amount = qty × unit_price`, làm tròn về VND theo hợp đồng nguồn | Ngày hóa đơn |
| Chiết khấu | Chiết khấu của chính dòng đó sau phân bổ | Ngày hóa đơn |
| Doanh số hàng hóa | `net_amount = gross_amount - discount_amount` | Ngày hóa đơn |
| Tiền thuế | Giá trị thuế tại dòng nguồn | Ngày hóa đơn |
| Tổng tiền hóa đơn | `net_amount + tax_amount` | Ngày hóa đơn |
| Giá trị hàng trả | Giá trị hàng hóa đã được duyệt trả, chưa gồm thuế | Ngày duyệt trả |
| Doanh số thuần theo sự kiện trong kỳ | Doanh số hóa đơn trong kỳ trừ giá trị hàng trả được duyệt trong kỳ | Ngày của từng loại sự kiện |
| Số lượng thuần trong kỳ | Số lượng xuất hóa đơn trừ số lượng trả được duyệt | Ngày của từng loại sự kiện |
| Tiền nhận thực tế | Tổng sự kiện nhận tiền, gồm phần thuế nếu nguồn thu như vậy | Ngày nhận tiền |
| Dòng tiền thuần | Tiền nhận trừ tiền hoàn thực tế | Ngày của sự kiện tiền |
| Số hóa đơn | Đếm phân biệt mã hóa đơn trong từng hệ thống nguồn | Ngày hóa đơn |

Một khoản trả của hóa đơn tháng trước vẫn giảm doanh số thuần của **tháng duyệt trả** theo hợp đồng này. Nếu muốn báo cáo “doanh số của lứa hóa đơn sau toàn bộ trả hàng”, đó là một chỉ số khác, gom theo ngày hóa đơn gốc. Không dùng cùng một tên cho hai cách tính.

### 3.1. Khả năng cộng dồn

- `qty`, `gross_amount`, `discount_amount`, `net_amount` là các đại lượng cộng dồn được trong phạm vi cùng đơn vị, tiền tệ và grain.
- `unit_price` không cộng dồn được. Đơn giá bình quân gia quyền phải tính từ tổng tiền và tổng số lượng đúng định nghĩa, không lấy trung bình các trung bình.
- Số khách hàng mua và số hóa đơn phân biệt không cộng được một cách máy móc qua các nhóm. Một hóa đơn có thể xuất hiện ở nhiều nhóm sản phẩm.
- Tỷ lệ trả hàng nên tính từ tử số và mẫu số tổng hợp, không lấy trung bình tỷ lệ của từng dòng.
- Tỷ lệ hàng trả theo sự kiện tháng có thể chứa hàng bán ở tháng trước. Muốn đo tỷ lệ trả của một lứa hàng bán, cần định nghĩa cohort và thời gian quan sát.

### 3.2. Không nhân bản chiết khấu đầu hóa đơn

Nếu nguồn chỉ có chiết khấu đầu hóa đơn, phải phân bổ về dòng trước khi đưa vào fact dòng hàng. Ví dụ chính sách phân bổ có thể theo tỷ trọng giá trị trước chiết khấu, làm tròn VND và dồn phần dư theo quy tắc ổn định.

Các bất biến cần giữ:

```text
Tổng chiết khấu đã phân bổ ở các dòng = Chiết khấu đầu hóa đơn
Tổng tiền các dòng sau phân bổ = Tổng tiền hàng của hóa đơn
Chạy lại cùng đầu vào phải cho cùng kết quả phân bổ
```

Không sao chép toàn bộ chiết khấu đầu hóa đơn vào từng dòng. Bộ mẫu đã có số tiền phân bổ, nên không thực hiện phân bổ lần nữa.

## 4. Từ mô hình nghiệp vụ đến mô hình chiều

### 4.1. Mô hình giao dịch không phải bản thiết kế cuối cùng của warehouse

Một hệ thống OLTP có thể có các bảng:

```text
customers
products
orders
order_lines
invoices
invoice_lines
payments
returns
return_lines
refunds
```

Cấu trúc này phục vụ cập nhật trạng thái và tính nhất quán giao dịch. Warehouse phục vụ tổng hợp theo các góc nhìn ổn định. Không phải bảng nguồn nào cũng trở thành một dimension.

Một quy trình thiết kế có thứ tự:

1. Chọn quy trình nghiệp vụ cần đo.
2. Chốt grain của mỗi fact bằng một câu chính xác.
3. Xác định dimension mô tả sự kiện tại grain đó.
4. Chọn các số đo thực sự tồn tại tại grain.
5. Kiểm tra quan hệ, tính cộng dồn và đối soát trước khi tối ưu vật lý.

### 4.2. Khai báo grain

| Fact | Một dòng đại diện cho | Khóa nghiệp vụ duy nhất |
|---|---|---|
| `fact_sales` | Một dòng của một hóa đơn hợp lệ | `source_system, invoice_id, invoice_line_no` |
| `fact_returns` | Một dòng trả hàng đã được duyệt | `source_system, return_id, return_line_no` |
| `fact_cash_events` | Một sự kiện nhận tiền hoặc hoàn tiền | `source_system, cash_event_id` |

Hạt dữ liệu của `fact_sales` không phải “một khách hàng mỗi ngày”, cũng không phải “một sản phẩm mỗi hóa đơn”: cùng sản phẩm có thể xuất hiện ở hai dòng riêng với đơn giá hoặc khuyến mại khác nhau.

Không đưa tiền thanh toán ở cấp hóa đơn vào `fact_sales`, vì chưa có quy tắc phân bổ tiền theo dòng sản phẩm.

### 4.3. Ma trận quy trình và dimension dùng chung

| Quy trình | Ngày | Khách hàng | Sản phẩm | Kênh | Định danh giao dịch |
|---|---|---|---|---|---|
| Bán theo dòng hóa đơn | Ngày hóa đơn | Phiên bản tại lúc bán | Phiên bản tại lúc bán | Kênh bán | invoice_id, order_id |
| Trả hàng | Ngày duyệt trả | Phiên bản của giao dịch bán gốc | Phiên bản của giao dịch bán gốc | Kênh bán gốc | return_id, invoice_id |
| Dòng tiền | Ngày thu/hoàn tiền | Theo hợp đồng của sự kiện tiền | Không có mặc định | Kênh thu tiền nếu có | cash_event_id, invoice_id |

Dimension dùng chung, hay conformed dimension, cần thống nhất khóa, ý nghĩa và quy tắc ánh xạ giữa các fact. Tên cột giống nhau không đủ để bảo đảm ý nghĩa giống nhau.

Trong bài này, `dim_date`, `dim_customer`, `dim_product` và `dim_channel` là các dimension chính. `invoice_id`, `order_id`, `return_id` có thể nằm trực tiếp trong fact như **degenerate dimension**: định danh dùng để lọc, truy vết hoặc đếm mà không cần một bảng dimension chỉ có một cột mã.

### 4.4. Hình sao mục tiêu

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : invoice_date
    DIM_CUSTOMER ||--o{ FACT_SALES : customer_at_sale
    DIM_PRODUCT ||--o{ FACT_SALES : product_at_sale
    DIM_CHANNEL ||--o{ FACT_SALES : sale_channel
    DIM_DATE ||--o{ FACT_RETURNS : approved_date
    DIM_CUSTOMER ||--o{ FACT_RETURNS : original_customer_version
    DIM_PRODUCT ||--o{ FACT_RETURNS : original_product_version
    DIM_CHANNEL ||--o{ FACT_RETURNS : original_sale_channel
    FACT_SALES ||--o{ FACT_RETURNS : original_sales_line
```

Liên kết từ một dòng trả hàng đến đúng một dòng bán gốc phục vụ truy vết và kiểm tra giới hạn trả. Dashboard không cần nối hai fact thô để cộng đồng thời doanh số và trả hàng; có thể tổng hợp độc lập hoặc chuẩn hóa dấu rồi `UNION ALL`.

## 5. Thiết kế dimension và lịch sử

### 5.1. Khóa nghiệp vụ và khóa thay thế

- `customer_id = C001` là khóa nghiệp vụ của khách trong ERP.
- `customer_sk` là khóa thay thế của một **phiên bản** khách hàng trong warehouse.
- C001 có hai phiên bản thì có hai `customer_sk`, nhưng vẫn chỉ là một khách hàng nghiệp vụ.
- Fact lưu `customer_sk` đã được xác định tại thời điểm sự kiện; không tra lại phiên bản “hiện tại” mỗi lần chạy báo cáo.

Ví dụ minh họa khóa sau khi nạp:

| customer_sk | customer_id | province | valid_from | valid_to | is_current |
|---:|---|---|---|---|---|
| 101 | C001 | Đà Nẵng | 2026-01-01 | 2026-02-15 | false |
| 102 | C001 | Hà Nội | 2026-02-15 | 9999-12-31 | true |
| 103 | C002 | TP.HCM | 2026-01-01 | 9999-12-31 | true |

Các số 101–103 chỉ là ví dụ. Không hard-code chúng vào quy tắc nghiệp vụ.

### 5.2. Tra SCD Type 2 theo thời điểm nghiệp vụ

```sql
SELECT
    l.invoice_id,
    l.invoice_line_no,
    c.customer_sk
FROM stg_invoice_line AS l
JOIN dim_customer AS c
  ON c.customer_id = l.customer_id
 AND l.invoice_ts >= c.valid_from
 AND l.invoice_ts <  c.valid_to;
```

I1001 xảy ra trước ngày chuyển tỉnh nên tham chiếu phiên bản Đà Nẵng; I1002 xảy ra sau đó nên tham chiếu phiên bản Hà Nội.

Dùng `BETWEEN valid_from AND valid_to` có thể khớp cả hai phiên bản tại đúng điểm chuyển tiếp vì `BETWEEN` bao gồm cả hai đầu. Dùng `is_current = true` sẽ làm sai lịch sử của I1001.

### 5.3. Type 1 hay Type 2?

| Loại thay đổi | Xử lý phù hợp trong hợp đồng này |
|---|---|
| Sửa lỗi chính tả tên hiển thị, không muốn giữ tên sai | Type 1, cập nhật thuộc tính |
| Khách chuyển tỉnh, cần báo cáo theo tỉnh lúc bán | Type 2, tạo phiên bản mới |
| Sản phẩm chuyển nhóm, cần giữ cách phân nhóm tại lúc bán | Type 2 |
| Giá bán của một giao dịch | Lưu trong fact, không suy từ giá hiện tại của sản phẩm |

Không tạo phiên bản dimension mới chỉ vì timestamp đồng bộ hoặc một thuộc tính kỹ thuật thay đổi. So sánh đúng tập thuộc tính nghiệp vụ cần giữ lịch sử.

### 5.4. Dữ liệu đến trễ và điều chỉnh quá khứ

Phân biệt ba trường hợp:

1. **Fact đến trễ:** sự kiện ngày 10 được nạp ngày 20. Vẫn tra dimension theo ngày 10, không theo ngày nạp.
2. **Dimension đến trễ:** fact đến trước bản ghi khách hàng. Có thể cách ly để chờ, hoặc dùng thành viên chưa xác định có theo dõi và sửa lại khóa sau đó.
3. **Lịch sử bị sửa hồi tố:** ngày chuyển tỉnh thực ra là ngày 12, không phải ngày 15. Cần sửa khoảng hiệu lực, xác định những fact bị ảnh hưởng và ánh xạ lại có kiểm soát.

Bản mẫu dùng `customer_sk = -1` và `product_sk = -1` cho trường hợp chưa xác định. Đó là biện pháp duy trì quan hệ khóa, không phải cách che lỗi chất lượng. Phải đếm, cảnh báo và có cơ chế giải quyết các dòng này.

Nếu một fact khớp **hơn một** phiên bản dimension, đó là lỗi chồng lấn lịch sử: chặn việc công bố dữ liệu. Không lấy ngẫu nhiên một bản ghi hoặc thêm `DISTINCT` để giấu lỗi.

### 5.5. Ngày và vai trò ngày

Dùng một `dim_date` có các vai trò như ngày hóa đơn, ngày duyệt trả và ngày thu tiền. Khóa thường dùng dạng số `YYYYMMDD`, nhưng bản thân con số không thay thế lịch và thuộc tính năm, quý, tuần, ngày làm việc.

Không lưu một cột “ngày giao dịch” chung rồi để người đọc tự đoán nó là ngày nào. Với fact quy trình có nhiều mốc, đặt tên rõ từng khóa ngày.

## 6. Lược đồ SQL tham khảo

Các đoạn SQL minh họa dùng cú pháp PostgreSQL, không phải script triển khai tự động. Timestamp kiểu `TIMESTAMP` trong ví dụ được quy ước là UTC; quy tắc này cần được kiểm tra ở lớp staging. Có thể ánh xạ mô hình sang warehouse hoặc lakehouse khác mà không đổi grain.

### 6.1. Các dimension

```sql
CREATE TABLE dim_date (
    date_key    INTEGER PRIMARY KEY,
    full_date   DATE NOT NULL UNIQUE,
    year_num    INTEGER NOT NULL,
    month_num   INTEGER NOT NULL CHECK (month_num BETWEEN 1 AND 12)
);

CREATE TABLE dim_customer (
    customer_sk BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id TEXT NOT NULL,
    province    TEXT NOT NULL,
    valid_from  TIMESTAMP NOT NULL,
    valid_to    TIMESTAMP NOT NULL,
    is_current  BOOLEAN NOT NULL,
    CHECK (valid_from < valid_to),
    UNIQUE (customer_id, valid_from)
);

CREATE UNIQUE INDEX uq_customer_current
    ON dim_customer (customer_id)
    WHERE is_current;

CREATE TABLE dim_product (
    product_sk   BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id   TEXT NOT NULL,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    valid_from   TIMESTAMP NOT NULL,
    valid_to     TIMESTAMP NOT NULL,
    is_current   BOOLEAN NOT NULL,
    CHECK (valid_from < valid_to),
    UNIQUE (product_id, valid_from)
);

CREATE UNIQUE INDEX uq_product_current
    ON dim_product (product_id)
    WHERE is_current;

CREATE TABLE dim_channel (
    channel_sk   BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    channel_code TEXT NOT NULL UNIQUE,
    channel_name TEXT NOT NULL
);
```

Hai unique index trên chỉ ngăn nhiều bản ghi đang hiện hành cho cùng khóa nghiệp vụ. Chúng **không tự ngăn mọi khoảng lịch sử chồng lấn**; cần thêm kiểm thử khoảng hiệu lực.

Phạm vi chỉ có một ERP nên khóa tự nhiên ở dimension chưa cần thêm hệ thống nguồn. Khi mở rộng nhiều nguồn, cần namespace khóa hoặc ánh xạ định danh hợp nhất, không giả định C001 ở mọi hệ thống là cùng một người.

Trước khi nạp fact, tạo lịch ngày bao phủ dữ liệu; tạo kênh WEB; tạo lịch sử khách hàng và sản phẩm. Nếu chọn chính sách unknown, thêm các bản ghi dimension khóa -1 với mã kỹ thuật riêng, chẳng hạn `__UNKNOWN__`. Không dùng mã kỹ thuật này cho khách hoặc sản phẩm thật.

### 6.2. Fact bán hàng

```sql
CREATE TABLE fact_sales (
    sales_line_sk      BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_system      TEXT NOT NULL,
    invoice_id         TEXT NOT NULL,
    invoice_line_no    INTEGER NOT NULL,
    order_id           TEXT NOT NULL,
    order_line_no      INTEGER NOT NULL,
    invoice_ts         TIMESTAMP NOT NULL,
    invoice_date_key   INTEGER NOT NULL REFERENCES dim_date(date_key),
    customer_sk        BIGINT NOT NULL REFERENCES dim_customer(customer_sk),
    product_sk         BIGINT NOT NULL REFERENCES dim_product(product_sk),
    channel_sk         BIGINT NOT NULL REFERENCES dim_channel(channel_sk),
    qty                NUMERIC(18,3) NOT NULL CHECK (qty > 0),
    unit_price         NUMERIC(18,0) NOT NULL CHECK (unit_price >= 0),
    gross_amount       NUMERIC(18,0) NOT NULL,
    discount_amount    NUMERIC(18,0) NOT NULL,
    net_amount         NUMERIC(18,0) NOT NULL,
    tax_amount         NUMERIC(18,0) NOT NULL,
    source_updated_at  TIMESTAMP NOT NULL,
    loaded_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_system, invoice_id, invoice_line_no),
    CHECK (gross_amount >= 0),
    CHECK (discount_amount >= 0 AND discount_amount <= gross_amount),
    CHECK (net_amount = gross_amount - discount_amount),
    CHECK (tax_amount >= 0)
);
```

VND trong bài được lưu bằng số nguyên chính xác; không dùng kiểu số dấu phẩy động cho số tiền. `qty` có phần thập phân để hỗ trợ mở rộng hàng cân đo, nhưng bộ mẫu chỉ dùng số lượng nguyên.

Chọn độ chính xác dựa trên giới hạn giao dịch thực tế. Nếu nguồn có tiền tệ hoặc quy tắc làm tròn khác, phải đổi hợp đồng và kiểu dữ liệu tương ứng.

### 6.3. Fact trả hàng

```sql
CREATE TABLE fact_returns (
    return_line_sk       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_system        TEXT NOT NULL,
    return_id            TEXT NOT NULL,
    return_line_no       INTEGER NOT NULL,
    sales_line_sk        BIGINT NOT NULL REFERENCES fact_sales(sales_line_sk),
    approved_ts          TIMESTAMP NOT NULL,
    approved_date_key    INTEGER NOT NULL REFERENCES dim_date(date_key),
    customer_sk          BIGINT NOT NULL REFERENCES dim_customer(customer_sk),
    product_sk           BIGINT NOT NULL REFERENCES dim_product(product_sk),
    channel_sk           BIGINT NOT NULL REFERENCES dim_channel(channel_sk),
    returned_qty         NUMERIC(18,3) NOT NULL CHECK (returned_qty > 0),
    net_return_amount    NUMERIC(18,0) NOT NULL CHECK (net_return_amount >= 0),
    tax_return_amount    NUMERIC(18,0) NOT NULL CHECK (tax_return_amount >= 0),
    source_updated_at    TIMESTAMP NOT NULL,
    loaded_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_system, return_id, return_line_no)
);
```

Các khóa khách hàng, sản phẩm và kênh trong bảng này được sao chép từ **dòng bán gốc**, theo hợp đồng đã chốt. Chúng không được tra lại theo ngày duyệt trả.

Nếu chưa tìm thấy dòng bán gốc, đưa dòng trả hàng vào hàng chờ xử lý, không gán đại một `sales_line_sk`. Tổng số lượng trả qua nhiều lần phải được kiểm tra trên toàn bộ vòng đời dòng bán, không chỉ trong một batch.

### 6.4. Dòng tiền là fact riêng

Thiết kế logic tối thiểu cho `fact_cash_events`:

| Cột | Ý nghĩa |
|---|---|
| cash_event_sk | Khóa thay thế của sự kiện |
| source_system, cash_event_id | Khóa nghiệp vụ duy nhất |
| event_date_key, event_ts | Ngày và timestamp nhận/hoàn tiền |
| invoice_id | Mã hóa đơn tham chiếu |
| event_type | RECEIVE hoặc REFUND |
| cash_amount | Số tiền không âm |
| loaded_at, source_updated_at | Dấu vết nạp và thay đổi |

Trong phạm vi này, một sự kiện tiền tham chiếu một hóa đơn. Nếu một lần thanh toán chia cho nhiều hóa đơn, cần bảng phân bổ tiền theo hóa đơn với grain và tổng phân bổ được kiểm thử riêng.

Không tự thêm `product_sk` vào fact tiền nếu chưa có quy tắc phân bổ được phê duyệt. Tiền nhận có thể gồm thuế, trong khi `net_amount` không gồm thuế; hai tổng khác nhau không tự động chứng minh có lỗi.

## 7. Luồng dữ liệu từ nguồn đến mô hình phân tích

### 7.1. Phân lớp và sản phẩm của từng bước

```mermaid
flowchart LR
    A[ERP: bảng và sự kiện nguồn] --> B[Raw/Bronze: lưu dữ liệu và offset]
    B --> C[Staging/Silver: chuẩn hóa và khử trùng]
    C --> D[Dimension có lịch sử]
    C --> E[Fact bán hàng]
    D --> E
    E --> F[Fact trả hàng gắn bán gốc]
    C --> F
    E --> G[Mart chỉ số và đối soát]
    F --> G
    C --> H[Fact dòng tiền]
    H --> G
```

Raw giữ payload và dấu vết nguồn như batch ID, thời điểm trích xuất hoặc vị trí CDC. Staging chuẩn hóa kiểu, tiền tệ, thời gian và khóa nghiệp vụ. Gold cung cấp fact, dimension và lớp chỉ số.

Đây là phân lớp trách nhiệm, không bắt buộc phải có một công cụ riêng cho từng lớp. Spark có thể phù hợp khi dữ liệu lớn; SQL/dbt có thể biểu diễn biến đổi và kiểm thử; bộ điều phối quản lý thứ tự tác vụ, retry và cảnh báo.

### 7.2. Thứ tự tác vụ

1. Ghi nhận đầu vào đã nhận đủ và checkpoint nguồn.
2. Khử trùng khách hàng, sản phẩm và dòng giao dịch ở staging.
3. Nạp lịch ngày, kênh và lịch sử dimension.
4. Nạp `fact_sales` bằng tra cứu dimension theo thời điểm nghiệp vụ.
5. Nạp `fact_returns` sau khi đã tìm được dòng bán gốc.
6. Nạp sự kiện tiền độc lập, không ép nó thành một dòng bán hàng.
7. Chạy kiểm thử khóa, grain, công thức và đối soát.
8. Chỉ công bố phiên dữ liệu khi các kiểm tra bắt buộc đạt.

Nếu có nhiều người hoặc job cùng nạp một dimension SCD2, cần cơ chế tuần tự hóa hoặc giao dịch phù hợp để tránh hai phiên bản cùng mở. Không dựa vào thứ tự chạy “thường là đúng”.

### 7.3. Quy tắc staging

- Một khóa nghiệp vụ chỉ còn một phiên bản hiệu lực cho lần nạp hiện tại.
- Với CDC, dùng thứ tự thay đổi có ý nghĩa của nguồn, chẳng hạn log sequence hoặc version. Không chỉ dựa vào thời điểm dữ liệu đến.
- Nếu hai payload khác nhau có cùng version mà không có quy tắc phân giải, cách ly xung đột thay vì chọn ngẫu nhiên.
- Giữ `invoice_ts` tách khỏi `source_updated_at` và `loaded_at`.
- Kiểm tra các trường mã, số lượng, tiền tệ và thời gian trước khi tra dimension.
- Nếu nguồn có xóa, hủy, sửa hóa đơn hay đảo giao dịch, cần hợp đồng xử lý riêng. Không bỏ qua thông điệp xóa trong một pipeline CDC tổng quát.

Một cửa sổ nạp chồng lấn giúp bắt thay đổi đến trễ nhưng không thay thế đối soát. Chốt watermark theo cơ chế nguồn và chỉ xác nhận checkpoint sau khi dữ liệu đích đã commit an toàn.

### 7.4. Ánh xạ dòng bán

Staging trong ví dụ cung cấp các trường nguồn ở mục 2.4, cộng `invoice_date_key`, `gross_amount`, `net_amount`, `channel_code` và `source_updated_at` đã chuẩn hóa.

```sql
SELECT
    l.source_system,
    l.invoice_id,
    l.invoice_line_no,
    l.invoice_date_key,
    COALESCE(c.customer_sk, -1) AS customer_sk,
    COALESCE(p.product_sk, -1) AS product_sk,
    ch.channel_sk,
    l.qty,
    l.unit_price,
    l.gross_amount,
    l.discount_amount,
    l.net_amount,
    l.tax_amount
FROM stg_invoice_line AS l
LEFT JOIN dim_customer AS c
  ON c.customer_id = l.customer_id
 AND l.invoice_ts >= c.valid_from
 AND l.invoice_ts <  c.valid_to
LEFT JOIN dim_product AS p
  ON p.product_id = l.product_id
 AND l.invoice_ts >= p.valid_from
 AND l.invoice_ts <  p.valid_to
LEFT JOIN dim_channel AS ch
  ON ch.channel_code = l.channel_code;
```

Trước khi ghi, phải kiểm tra:

- Mỗi dòng staging khớp không quá một phiên bản khách và một phiên bản sản phẩm.
- Số dòng sau join bằng số dòng staging.
- Khóa ngày tồn tại trong lịch.
- Kênh thiếu bị chặn hoặc xử lý theo chính sách unknown riêng; không để một `INNER JOIN` âm thầm làm mất giao dịch.
- Mọi khóa -1 được đếm và đưa vào báo cáo chất lượng.

Đoạn `SELECT` chỉ minh họa ánh xạ. Không tự coi `COALESCE` là bằng chứng dữ liệu đã đạt chất lượng.

### 7.5. Nạp lại an toàn

Một lần chạy lại không được tạo thêm cùng giao dịch. Đây là thuộc tính **idempotent**.

Khóa để nạp `fact_sales` là bộ `source_system, invoice_id, invoice_line_no`, không phải `sales_line_sk` mới sinh. Có thể dùng `MERGE`, upsert hoặc ghi thay thế một phạm vi đã xác định, tùy nền tảng.

Quy tắc xử lý khuyến nghị cho bài thực hành:

```text
Chưa có khóa nghiệp vụ:
    INSERT sau khi kiểm tra dimension và công thức.

Đã có khóa, cùng version và cùng payload:
    Không thay số liệu.

Đã có khóa, version nguồn mới hơn:
    Cập nhật theo chính sách sửa dữ liệu đã thống nhất.
    Ghi dấu vết trước/sau và đối soát lại phạm vi bị ảnh hưởng.

Cùng version nhưng payload khác, hoặc không xác định được thứ tự:
    Cách ly xung đột; không tự ghi đè.
```

Nếu khóa thay thế trong fact đã được `fact_returns` tham chiếu, không xóa rồi tạo lại dòng bán với khóa thay thế mới. Cần giữ ổn định định danh hoặc có một bước tái ánh xạ có kiểm soát.

Với SCD2, chạy lại cùng thay đổi cũng không được sinh thêm phiên bản. Việc đóng khoảng cũ và mở khoảng mới phải là một đơn vị xử lý nhất quán.

### 7.6. Lineage và vận hành

Tối thiểu cần truy được:

```text
Chỉ số trên báo cáo
  -> model tổng hợp và phiên bản mã biến đổi
  -> fact, dimension và batch công bố
  -> dòng hóa đơn/return/event_id nguồn
  -> batch hoặc vị trí CDC đã trích xuất
```

Trong môi trường dbt, có thể tách staging, intermediate, dimension, fact và mart thành các model; khai báo quan hệ và kiểm thử khóa. Trong Spark/lakehouse, vẫn phải bảo đảm các bất biến tương tự, kể cả khi hệ lưu trữ không thực thi khóa ngoại.

Theo dõi số dòng nhận/nạp/từ chối, số khóa unknown, độ trễ nguồn đến kho, tổng tiền đối soát, phiên dữ liệu đã công bố và thời gian hoàn tất từng tác vụ. Retry chỉ được chạy an toàn khi các bước ghi đã có tính idempotent.

## 8. Truy vấn chỉ số mà không gây fan-out

### 8.1. Sai lầm: nối trực tiếp dòng bán với nhiều lần nhận tiền

I1001 có hai dòng hàng và hai lần nhận tiền. Nối chúng chỉ bằng `invoice_id` tạo ra bốn dòng.

```sql
-- Không dùng kết quả join này để cộng đồng thời doanh số và tiền nhận.
SELECT s.invoice_id, s.net_amount, p.cash_amount
FROM fact_sales AS s
JOIN fact_cash_events AS p
  ON p.source_system = s.source_system
 AND p.invoice_id = s.invoice_id
WHERE p.event_type = 'RECEIVE';
```

Riêng I1001, tổng doanh số sau join sẽ thành 7.200.000 thay vì 3.600.000; tổng tiền nhận sẽ thành 7.920.000 thay vì 3.960.000.

Cách tránh:

- Báo cáo tiền theo grain sự kiện tiền, không cần join vào dòng hàng.
- Nếu cần so sánh theo hóa đơn, tổng hợp từng fact về **một dòng mỗi hóa đơn** rồi mới join.
- Nếu cần so sánh theo ngày hoặc khách hàng, tổng hợp độc lập ở đúng bộ khóa dùng chung, sau đó drill-across.
- Nếu cần tiền nhận theo sản phẩm, phải có chính sách phân bổ rõ ràng; không thể suy ra chỉ từ phép join.

Không dùng `SUM(DISTINCT net_amount)` để chữa fan-out. Hai giao dịch khác nhau có cùng số tiền vẫn phải được cộng hai lần.

### 8.2. Doanh số thuần theo tháng và tỉnh tại giao dịch gốc

Chuẩn hóa hàng trả thành giá trị âm rồi hợp các dòng chỉ số. Đây là `UNION ALL`, không phải `UNION`, vì các giao dịch khác nhau có số tiền giống nhau vẫn là những đóng góp riêng.

```sql
WITH metric_rows AS (
    SELECT
        s.invoice_date_key AS date_key,
        s.customer_sk,
        s.product_sk,
        s.net_amount AS amount_delta,
        s.qty AS qty_delta
    FROM fact_sales AS s

    UNION ALL

    SELECT
        r.approved_date_key AS date_key,
        r.customer_sk,
        r.product_sk,
        -r.net_return_amount AS amount_delta,
        -r.returned_qty AS qty_delta
    FROM fact_returns AS r
)
SELECT
    DATE_TRUNC('month', d.full_date)::DATE AS report_month,
    c.province,
    SUM(m.amount_delta) AS net_sales_ex_tax,
    SUM(m.qty_delta) AS net_units
FROM metric_rows AS m
JOIN dim_date AS d ON d.date_key = m.date_key
JOIN dim_customer AS c ON c.customer_sk = m.customer_sk
GROUP BY 1, 2
ORDER BY 1, 2;
```

Dòng trả R2001 mang phiên bản Đà Nẵng của C001 ở giao dịch gốc, dù lúc trả khách đã chuyển tới Hà Nội.

### 8.3. Đếm hóa đơn và khách mua đúng danh tính

```sql
SELECT
    COUNT(DISTINCT (s.source_system, s.invoice_id)) AS invoice_count,
    COUNT(DISTINCT (s.source_system, s.order_id)) AS order_count,
    COUNT(DISTINCT c.customer_id) AS buying_customer_count
FROM fact_sales AS s
JOIN dim_date AS d ON d.date_key = s.invoice_date_key
JOIN dim_customer AS c ON c.customer_sk = s.customer_sk
WHERE d.full_date >= DATE '2026-02-01'
  AND d.full_date <  DATE '2026-03-01'
  AND c.customer_sk <> -1;
```

Không đếm `DISTINCT customer_sk` để tính số người mua: C001 có hai phiên bản nhưng chỉ là một khách. Kết quả đếm ở đây giả định một ERP và khóa khách đã chuẩn hóa. Các dòng unknown phải được báo riêng, không được âm thầm tính là một người thật.

## 9. Kiểm thử và đối soát

Kiểm thử là phần của sản phẩm dữ liệu, không phải việc làm sau khi đã dựng dashboard.

### 9.1. Danh mục kiểm thử bắt buộc

| Nhóm | Điều kiện cần đạt |
|---|---|
| Grain | Mỗi khóa nghiệp vụ fact duy nhất |
| Khóa ngoại | Mọi khóa ngày và dimension của fact tồn tại |
| SCD2 | Không chồng lấn; không có hai phiên bản hiện hành; khoảng đầu nhỏ hơn khoảng cuối |
| Tra theo thời điểm | Mỗi giao dịch phải khớp đúng một phiên bản khi dữ liệu dimension đã đủ |
| Công thức | gross, discount, net phù hợp hợp đồng làm tròn và nguồn |
| Trả hàng | Tổng lượng trả không vượt lượng bán; giá trị trả khớp chính sách của giao dịch gốc |
| Ánh xạ trả | Khách, sản phẩm, kênh trùng với dòng bán gốc |
| Đối soát | Tổng tiền và số dòng theo hóa đơn khớp nguồn |
| Chạy lại | Nạp lại cùng đầu vào không đổi số dòng hoặc tổng tiền |
| Độ mới | Độ trễ và phiên công bố đáp ứng cam kết vận hành đã thống nhất |

Không đặt ngưỡng chất lượng tùy ý rồi coi đó là yêu cầu nghiệp vụ. Với bộ mẫu đã biết đầy đủ, số dòng unknown, dòng trùng và lệch tiền phải bằng 0.

### 9.2. Ví dụ kiểm tra grain

```sql
SELECT source_system, invoice_id, invoice_line_no, COUNT(*) AS n
FROM fact_sales
GROUP BY 1, 2, 3
HAVING COUNT(*) > 1;
```

Kết quả mong đợi: không có dòng nào. Dù bảng đích có unique constraint, vẫn nên kiểm tra staging trước khi nạp để có thông báo lỗi dễ truy vết.

### 9.3. Ví dụ kiểm tra khoảng lịch sử chồng lấn

```sql
SELECT
    a.customer_id,
    a.customer_sk AS version_a,
    b.customer_sk AS version_b
FROM dim_customer AS a
JOIN dim_customer AS b
  ON a.customer_id = b.customer_id
 AND a.customer_sk < b.customer_sk
 AND a.valid_from < b.valid_to
 AND b.valid_from < a.valid_to;
```

Lặp lại kiểm tra tương tự cho sản phẩm. Hai khoảng liền nhau tại một điểm biên không bị xem là chồng lấn.

### 9.4. Ví dụ kiểm tra tổng lượng và giá trị hàng trả

```sql
SELECT
    s.sales_line_sk,
    s.qty,
    s.net_amount,
    SUM(r.returned_qty) AS total_returned_qty,
    SUM(r.net_return_amount) AS total_returned_amount
FROM fact_sales AS s
JOIN fact_returns AS r ON r.sales_line_sk = s.sales_line_sk
GROUP BY s.sales_line_sk, s.qty, s.net_amount
HAVING SUM(r.returned_qty) > s.qty
    OR SUM(r.net_return_amount) > s.net_amount;
```

Phép join này dùng mỗi dòng trả tham chiếu đúng một dòng bán và chỉ cộng các số đo ở phía trả. Nó không cộng lại `s.net_amount` sau join, nên không tạo lỗi nhân doanh số như ví dụ nối thanh toán.

Giới hạn tiền ở đây phù hợp phạm vi chỉ trả lại giá trị hàng đã bán. Phí bồi thường, quà tặng hoặc điều chỉnh khác phải có hợp đồng và loại sự kiện riêng.

### 9.5. Ví dụ kiểm tra khóa ngữ cảnh của hàng trả

```sql
SELECT r.return_line_sk
FROM fact_returns AS r
JOIN fact_sales AS s ON s.sales_line_sk = r.sales_line_sk
WHERE r.customer_sk <> s.customer_sk
   OR r.product_sk <> s.product_sk
   OR r.channel_sk <> s.channel_sk;
```

Kết quả mong đợi: không có dòng nào. Nếu sửa hồi tố khóa dimension của dòng bán, phải đánh giá cả các dòng trả liên quan.

### 9.6. Đối soát ở nhiều cấp

1. **Theo dòng:** đối chiếu khóa nghiệp vụ và số tiền nguồn.
2. **Theo hóa đơn:** cộng net, tax, tổng thanh toán phải khớp đầu hóa đơn nguồn.
3. **Theo ngày/batch:** kiểm tra số dòng, tổng lượng, tổng tiền và bản ghi bị từ chối.
4. **Theo chỉ số:** đối chiếu số liệu sau khi hợp hàng bán và hàng trả.
5. **Theo lần chạy:** so sánh trước/sau retry, backfill và thay đổi lịch sử.

Chỉ so sánh tổng toàn tháng có thể bỏ sót hai lỗi bù trừ nhau. Cần lưu chênh lệch theo từng khóa để truy được nguyên nhân.

## 10. Yêu cầu thực hành và sản phẩm bàn giao

Hãy tự thiết kế trước khi xem phần tự đối chiếu ở cuối bài.

### 10.1. Nhiệm vụ

1. Viết tài liệu hợp đồng chỉ số, gồm ngày báo cáo, đơn vị và cách xử lý trả hàng.
2. Vẽ quan hệ OLTP, khai báo cardinality và giải thích vì sao không dùng trực tiếp cho mọi dashboard.
3. Chốt grain, khóa duy nhất và số đo của ba fact.
4. Lập ma trận dimension dùng chung.
5. Thiết kế dim_customer và dim_product có SCD2, kèm quy tắc khóa unknown.
6. Ánh xạ ba dòng hóa đơn và một dòng trả hàng sang khóa warehouse.
7. Viết truy vấn doanh số theo tháng, sản phẩm và tỉnh.
8. Thiết kế luồng nạp idempotent, quản lý dữ liệu đến trễ và kiểm thử công bố.
9. Đối soát với bộ dữ liệu đầu vào và giải thích chênh lệch giữa doanh số với dòng tiền.

### 10.2. Bộ hồ sơ tối thiểu

- Sơ đồ nghiệp vụ và sơ đồ chiều.
- Từ điển bảng/cột: ý nghĩa, đơn vị, grain, khóa và null policy.
- Hợp đồng chỉ số, bao gồm các định nghĩa không được đánh đồng.
- DDL hoặc model tương đương cho các dimension và fact cốt lõi.
- Mô tả staging, quy tắc SCD2 và thứ tự nạp.
- Bộ kiểm thử và bảng kết quả đối soát.
- Một trang vận hành: cách retry, cách backfill, điều kiện chặn công bố và cách truy vết lỗi.

### 10.3. Kịch bản kiểm chứng bổ sung

Các tình huống sau là bài kiểm tra độc lập, không cộng dồn vào đáp án số liệu của bộ mẫu:

- Nạp lại nguyên batch: không phát sinh giao dịch mới.
- Một dòng hóa đơn đến trễ sau khi khách đã chuyển tỉnh: vẫn gắn đúng phiên bản quá khứ.
- Một fact có timestamp đúng 2026-02-15 00:00:00: chỉ khớp phiên bản Hà Nội.
- Chèn một khoảng khách hàng chồng lấn: bộ kiểm thử phải phát hiện và chặn.
- Cho một dòng trả hàng tham chiếu hóa đơn chưa có trong kho: dòng đó phải chờ, không biến mất.
- Hai phiên bản payload khác nhau cùng version nguồn: phải tạo lỗi xung đột rõ ràng.
- Thêm lần trả khiến tổng số lượng vượt lượng bán: không được công bố như dữ liệu hợp lệ.
- Tách một dòng đơn hàng thành hai dòng hóa đơn: cả hai vẫn được giữ, không bị khử trùng theo khóa đơn hàng.

Nếu triển khai bằng công cụ không có khóa ngoại hay unique constraint vật lý, bạn vẫn cần chứng minh những bất biến này bằng kiểm thử và cơ chế ghi nhất quán.

## 11. Tự đối chiếu với bộ dữ liệu mẫu

### 11.1. Ánh xạ lịch sử

| Dòng hóa đơn | Tỉnh phải gắn | Lý do |
|---|---|---|
| I1001/1 | Đà Nẵng | Hóa đơn ngày 10/02, trước khi chuyển tỉnh |
| I1001/2 | Đà Nẵng | Cùng thời điểm hóa đơn I1001 |
| I1002/1 | Hà Nội | Hóa đơn ngày 20/02, sau khi chuyển tỉnh |
| R2001/1 | Đà Nẵng | Dùng ngữ cảnh giao dịch bán I1001/1 |

Không gắn R2001 với Hà Nội chỉ vì ngày duyệt trả là 25/02.

### 11.2. Tổng hợp bán hàng tháng 02/2026

| Chỉ tiêu | Kết quả |
|---|---:|
| Số dòng bán | 3 |
| Số hóa đơn phân biệt | 2 |
| Số đơn hàng phân biệt | 2 |
| Số khách hàng đã mua | 1 |
| Số lượng bán | 4 |
| Giá trị hàng trước chiết khấu | 4.500.000 VND |
| Chiết khấu | 400.000 VND |
| Doanh số hàng hóa chưa gồm thuế | 4.100.000 VND |
| Thuế trên hóa đơn | 410.000 VND |
| Tổng tiền hóa đơn | 4.510.000 VND |
| Số lượng trả được duyệt | 1 |
| Giá trị hàng trả chưa gồm thuế | 450.000 VND |
| Thuế tương ứng hàng trả | 45.000 VND |
| Doanh số thuần theo sự kiện tháng | 3.650.000 VND |
| Số lượng thuần | 3 |

Phép tính chính:

```text
I1001/1: 2 × 500000 - 100000 = 900000
I1001/2: 1 × 3000000 - 300000 = 2700000
I1002/1: 1 × 500000 - 0 = 500000

Doanh số hàng hóa = 900000 + 2700000 + 500000 = 4100000
Doanh số thuần = 4100000 - 450000 = 3650000
```

### 11.3. Theo sản phẩm và tỉnh

| Sản phẩm | Doanh số hàng hóa | Hàng trả | Doanh số thuần |
|---|---:|---:|---:|
| P10 | 1.400.000 | 450.000 | 950.000 |
| P20 | 2.700.000 | 0 | 2.700.000 |
| Tổng | 4.100.000 | 450.000 | 3.650.000 |

| Tỉnh tại giao dịch bán gốc | Doanh số hàng hóa | Hàng trả | Doanh số thuần |
|---|---:|---:|---:|
| Đà Nẵng | 3.600.000 | 450.000 | 3.150.000 |
| Hà Nội | 500.000 | 0 | 500.000 |
| Tổng | 4.100.000 | 450.000 | 3.650.000 |

Bảng khách hàng có C002 nhưng C002 không xuất hiện trong kết quả bán hàng vì chưa có fact. Nếu cần báo cáo cả khách chưa mua, phải xuất phát từ dimension với phép nối thích hợp, không suy rằng fact thiếu dữ liệu.

### 11.4. Đối chiếu với dòng tiền

- Tháng 2 nhận 4.510.000 VND và chưa hoàn tiền.
- Tháng 3 hoàn 495.000 VND; trong bộ mẫu không có khoản nhận tiền mới.
- Tổng dòng tiền thuần qua hai tháng là 4.015.000 VND.
- `3.650.000 + (410.000 - 45.000) = 4.015.000 VND`.

Sự khớp cuối cùng xảy ra vì bộ mẫu đã thu đủ hóa đơn và hoàn đủ khoản trả gồm thuế. Không suy rộng rằng dòng tiền và doanh số luôn khớp ở mọi kỳ.

## 12. Tiêu chí hoàn thành và hướng mở rộng

Bài capstone đạt yêu cầu khi:

- Mỗi fact có grain và khóa duy nhất được nêu rõ.
- Ba dòng bán, một dòng trả và các sự kiện tiền không bị nhân bản hoặc mất đi.
- Lịch sử khách hàng gắn đúng thời điểm; không dùng phiên bản hiện tại để viết lại quá khứ.
- Mọi tổng tiền và số lượng trong phần tự đối chiếu được giải thích từ dòng nguồn.
- Truy vấn tránh fan-out, đếm khách theo danh tính nghiệp vụ và không cộng trung bình sai cách.
- Chạy lại, dữ liệu đến trễ và xung đột đều có chính sách kiểm chứng.
- Có lineage, điều kiện chặn công bố và hướng dẫn vận hành.

Sau khi hoàn thành phần cốt lõi, có thể mở rộng bằng:

- **Fact trạng thái định kỳ:** tồn kho theo sản phẩm, vị trí và ngày; số dư tồn kho không được cộng qua thời gian như doanh số.
- **Accumulating snapshot:** một dòng cho một đơn vị quy trình đã chốt grain, có các mốc đặt hàng, đóng gói, giao và hoàn tất. Nếu một đơn tách nhiều lô giao, phải cân nhắc grain theo lô hoặc dòng thực hiện, không ép mọi mốc vào một đơn duy nhất.
- **Đa tiền tệ:** giữ nguyên tiền tệ giao dịch, tỷ giá theo chính sách và giá trị quy đổi; không cộng lẫn các đơn vị.
- **Lakehouse quy mô lớn:** chọn partition, clustering và chiến lược ghi dựa trên truy vấn, khối lượng và đặc tính cập nhật, sau khi mô hình logic đã đúng.

Điểm quyết định không nằm ở số lượng công cụ. Một warehouse đáng tin là nơi người đọc biết mỗi con số đo sự kiện gì, tại thời điểm nào, có thể truy ngược về nguồn và vẫn cho cùng kết quả khi pipeline phải chạy lại.
