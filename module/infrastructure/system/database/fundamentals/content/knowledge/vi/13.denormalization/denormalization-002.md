# Phân biệt phi chuẩn hóa có chủ đích với thiết kế sai

Một hệ thống bán hàng lưu khách hàng trong bảng `customers`, đơn hàng trong `sales_orders` và các dòng mua hàng trong `sales_order_items`. Ban đầu, mỗi lần hiển thị danh sách đơn hàng, ứng dụng phải nối nhiều bảng và tính tổng từ các dòng. Khi lượng dữ liệu lớn, đội phát triển cân nhắc lưu sẵn `order_total_amount`, tên khách hoặc số lượng dòng đơn để giảm số phép JOIN và tổng hợp.

Việc **lưu lặp một phần thông tin** có thể là lựa chọn kỹ thuật hợp lý. Nhưng cũng có thể là dấu hiệu thiết kế sai: cùng một sự kiện nghiệp vụ tồn tại ở nhiều nơi mà không rõ nơi nào đúng, không có cơ chế đồng bộ và không thể biết dữ liệu đã cũ hay chưa.

Đó là ranh giới giữa:

- **Phi chuẩn hóa có chủ đích (intentional denormalization):** thêm dư thừa dữ liệu **có kiểm soát**, phục vụ mục tiêu cụ thể đã đo lường, với nguồn sự thật, quy tắc cập nhật và cách phát hiện sai lệch rõ ràng.
- **Thiết kế chưa chuẩn hóa hoặc thiết kế sai (poorly normalized design):** dư thừa phát sinh do mô hình thực thể sai, thiếu khóa/ràng buộc, lẫn lộn ngữ nghĩa hoặc không nhận diện các phụ thuộc dữ liệu.

Bài thuộc chương **Phi chuẩn hóa** trong học phần **DATABASE_FUNDAMENTALS**. Nội dung kết nối việc chuẩn hóa mô hình quan hệ với lựa chọn chỉ mục, SQL, giao dịch, truy cập đồng thời, mô hình đọc/ghi và vận hành kho dữ liệu. Mục tiêu không phải luôn chuẩn hóa hay luôn phi chuẩn hóa, mà là **biết chứng minh một sự đánh đổi bằng nhu cầu và dữ liệu thực tế**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chuẩn hóa**, **phi chuẩn hóa có chủ đích** và **dư thừa do thiết kế sai**.
2. Nhận diện các bất thường **thêm, sửa, xóa** khi cùng một sự kiện được lưu ở nhiều nơi.
3. Giải thích vai trò của **phụ thuộc hàm, khóa chính, khóa ngoại, UNIQUE** và nguồn dữ liệu chuẩn (*source of truth*).
4. Đánh giá lợi ích của phi chuẩn hóa đối với truy vấn đọc, báo cáo và dữ liệu phân tích cùng chi phí ghi, lưu trữ, đồng bộ.
5. Chọn giữa **JOIN/chỉ mục**, **bảng tổng hợp**, **materialized view**, **cache**, **mô hình đọc riêng** và **bản chụp dữ kiện nghiệp vụ**.
6. Thiết kế phương án cập nhật dữ liệu lặp với **giao dịch**, chính sách nhất quán, tính lặp an toàn (*idempotency*) và đối soát.
7. Phân tích ví dụ PostgreSQL: đo truy vấn, tạo tổng hợp và phát hiện độ lệch giữa giá trị gốc với dữ liệu được lưu sẵn.
8. Xây dựng bộ tiêu chí quyết định phi chuẩn hóa và kế hoạch vận hành/khôi phục khi dữ liệu không đồng bộ.

## 2. Nhắc lại: chuẩn hóa nhằm giải quyết vấn đề gì?

### 2.1. Phụ thuộc hàm và việc lưu một sự kiện ở nhiều chỗ

Giả sử một bảng gộp:

~~~text
ORDER_EXPORT(
    order_id,
    line_no,
    customer_id,
    customer_name,
    product_id,
    product_name,
    quantity
)
~~~

Quy tắc nghiệp vụ giả định:

~~~text
order_id                   → customer_id
customer_id                → customer_name
product_id                 → product_name
(order_id, line_no)         → product_id, quantity
~~~

Mỗi đơn hàng có nhiều dòng. Nếu bảng `ORDER_EXPORT` lưu `customer_name` lặp trên mọi dòng của đơn, việc đổi tên khách có thể phải sửa hàng trăm dòng. Nếu hệ thống chỉ sửa một số dòng, cùng một khách sẽ xuất hiện với nhiều tên khác nhau.

Với một lược đồ quan hệ đúng phạm vi nghiệp vụ, ta có thể tách:

~~~text
CUSTOMERS(customer_id, customer_name)
SALES_ORDERS(order_id, customer_id)
PRODUCTS(product_id, product_name)
SALES_ORDER_ITEMS(order_id, line_no, product_id, quantity)
~~~

Tên khách phụ thuộc vào `customer_id`; tên sản phẩm phụ thuộc vào `product_id`; số lượng mua phụ thuộc vào đúng dòng đơn. Các bảng tách biệt giúp một sự kiện có **vị trí quản lý chính** rõ ràng.

### 2.2. Những bất thường thường gặp

| Bất thường | Trong bảng gộp | Nguy cơ |
|---|---|---|
| **Update anomaly** | Đổi tên khách nhưng chỉ sửa một phần dòng đơn. | Cùng khách có nhiều tên hiện tại mâu thuẫn. |
| **Insert anomaly** | Chưa có đơn, không biết lưu khách mới ở đâu trong bảng gộp chỉ có dòng đơn. | Phải tạo dòng giả hoặc không thể lưu thực thể hợp lệ. |
| **Delete anomaly** | Xóa dòng đơn cuối cùng làm mất thông tin về một sản phẩm. | Xóa một quan hệ ngoài ý muốn xóa luôn dữ kiện thuộc thực thể khác. |

Chuẩn hóa (ví dụ phân tích đến 3NF hoặc BCNF phù hợp) giúp giảm những bất thường do **phụ thuộc hàm và cách bố trí thuộc tính**. Nó không tự giải quyết mọi vấn đề như kiểm tra dữ liệu đầu vào, phân quyền, đồng thời, dữ liệu lịch sử hay các ràng buộc nghiệp vụ vượt qua nhiều bảng.

### 2.3. Dữ liệu gốc khác giá trị tính được

Trong một dòng đơn, `quantity` và `unit_price_at_order` là dữ kiện nghiệp vụ đã xác định. Biểu thức:

\[
\text{line\_amount}=\text{quantity}\times\text{unit\_price\_at\_order}
\]

là **giá trị có thể suy ra** nếu công thức tính tiền thực sự chỉ gồm hai yếu tố ấy. Lưu thêm `line_amount` tạo ra một **bản sao dẫn xuất** phải tuân theo công thức. Với thuế, giảm giá, nhiều đơn vị tiền tệ hoặc cách làm tròn, công thức thực tế có thể khác. Không nên áp một công thức giản lược vào chứng từ thật mà chưa có hợp đồng tính toán.

**Nhận xét:** “có thể tính lại” là một dấu hiệu cần cân nhắc phi chuẩn hóa; nó **không tự động chứng minh** cột đang lưu là sai. Vấn đề là giá trị đó có thực sự là **bản sao cùng ngữ nghĩa**, hay là **một dữ kiện được chốt tại một thời điểm khác**.

## 3. Phi chuẩn hóa là gì và mục tiêu hợp lệ là gì?

**Phi chuẩn hóa** là chủ động tổ chức dữ liệu theo cách bổ sung hoặc duy trì thông tin mà một thiết kế chuẩn hóa hơn có thể suy ra qua các bảng hoặc phép tính. Nó thường được dùng để phục vụ một mô hình truy cập cụ thể.

Các mục tiêu thường gặp:

- Giảm số JOIN hoặc phép tổng hợp cho truy vấn đọc lặp lại thường xuyên.
- Giảm thời gian phản hồi của màn hình có lượng truy cập lớn.
- Đọc nhanh dữ liệu được tổng hợp từ nhiều bảng hoặc nhiều sự kiện.
- Cấp dữ liệu sẵn theo hình dạng báo cáo, dashboard hoặc kho phân tích.
- Giảm phụ thuộc vào những phép tính nặng tại thời điểm người dùng yêu cầu.
- Tạo **mô hình đọc** riêng khi mô hình ghi cần bảo toàn đầy đủ quan hệ và ràng buộc.

Nhưng phi chuẩn hóa **không làm dữ liệu tự trở nên đúng hơn**. Một cột tổng tiền lưu sẵn có thể đọc nhanh, nhưng nếu không cập nhật khi đổi số lượng hoặc hủy dòng, nó sẽ sai.

### 3.1. Bảng so sánh ba tình huống

| Tiêu chí | Mô hình chuẩn hóa | Phi chuẩn hóa có chủ đích | Dư thừa do thiết kế sai |
|---|---|---|---|
| **Nguồn sự thật** | Dữ kiện chủ yếu được quản lý tại đúng thực thể/quan hệ. | Nêu rõ dữ liệu gốc và bản sao dẫn xuất. | Không rõ dòng/bảng nào là bản chính. |
| **Lý do tổ chức** | Giữ phụ thuộc và ràng buộc rõ ràng. | Có truy vấn hoặc yêu cầu hiệu năng đã được xác nhận. | Theo thói quen, tiện chèn, hoặc bỏ qua mô hình nghiệp vụ. |
| **Đồng bộ** | Không cần đồng bộ nhiều bản sao cho cùng dữ kiện. | Có cơ chế cập nhật/refresh và quản lý lỗi. | Cập nhật bằng tay, bỏ sót nhiều đường ghi. |
| **Độ mới dữ liệu** | Thường phản ánh dữ liệu đã commit tại thời điểm đọc và mức cô lập tương ứng. | Có chính sách nhất quán và độ trễ chấp nhận được. | Không thể biết bản nào mới hoặc đúng. |
| **Đối soát** | Có các ràng buộc cơ bản. | Có truy vấn đo lệch, cảnh báo và cách tái tạo. | Không có kiểm tra lệch. |
| **Thay đổi schema** | Tập trung vào mô hình gốc. | Quản lý thêm phiên bản, backfill và tác động đến read model. | Thay một nơi dễ làm hỏng nơi khác. |
| **Đánh giá hiệu quả** | Đo theo truy vấn thực tế. | Chứng minh lợi ích vượt chi phí viết/lưu trữ. | Không có số liệu so sánh. |

**Phân biệt cốt lõi:** phi chuẩn hóa có chủ đích là một **quyết định kiến trúc được quản trị**, không phải một lời giải thích sau khi đã lưu dữ liệu trùng lặp.

### 3.2. Câu hỏi kiểm tra nhanh

Nếu phát hiện hai nơi cùng lưu tên sản phẩm, hãy hỏi:

1. Hai cột này có cùng nghĩa và cùng thời điểm hiệu lực không?
2. Cột nào là **bản ghi chuẩn**, cột nào là **bản sao**?
3. Nếu tên sản phẩm thay đổi, cột còn lại **có bắt buộc đổi theo không**?
4. Nếu có, ai chịu trách nhiệm và bằng cơ chế nào?
5. Nếu không, có phải cột thứ hai lưu **tên tại lúc giao dịch** (snapshot) không?
6. Có thể phát hiện và phục hồi khi hai cột sai lệch không?

Nếu không trả lời được, cần xem lại mô hình trước khi gọi đó là “phi chuẩn hóa tối ưu”.

## 4. Nhận diện thiết kế sai trước khi tối ưu hiệu năng

### 4.1. Lặp thông tin nhưng thiếu ràng buộc đồng bộ

Ví dụ không nên dùng làm mô hình gốc:

~~~text
ORDERS_BAD(
    order_id,
    customer_id,
    customer_name,  -- "tên hiện tại" bị sao chép từ CUSTOMERS
    customer_phone, -- cũng được sao chép tùy tiện
    ...
)
~~~

Nếu `customer_name` ở `ORDERS_BAD` luôn phải bằng `CUSTOMERS.customer_name` hiện tại, người ghi đơn phải cập nhật cả hai nơi khi đổi tên. Nếu mỗi đơn có hàng chục dòng mà còn lặp thông tin ở bảng chi tiết, rủi ro càng tăng.

**Đây thường là thiết kế sai** khi không có mục tiêu đọc cụ thể, không có bảo đảm đồng bộ và không cần giữ bản chụp lịch sử. Hướng đơn giản hơn:

~~~text
CUSTOMERS(customer_id, customer_name, phone)
SALES_ORDERS(order_id, customer_id)
~~~

Muốn hiển thị tên khách hiện tại, JOIN theo `customer_id`. Chỉ tạo bản sao tên khi đã xác định **mục đích và chính sách cập nhật**.

### 4.2. Tên cột khác nhau che giấu cùng một khái niệm

Ví dụ cùng một mã khách được lưu thành `customer_id`, `cust_no` và `customer_code` ở các bảng khác nhau nhưng không có tài liệu phân biệt **ID kỹ thuật** với **mã nghiệp vụ**. Người lập trình có thể JOIN một mã chuỗi với một ID số hoặc nhầm phạm vi duy nhất.

Đây trước hết là vấn đề **mô hình hóa và đặt tên**, không phải nhu cầu phi chuẩn hóa. Cần xác định khóa ứng viên, khóa chính, khóa ngoại, phạm vi của mã nghiệp vụ và chuẩn hóa cách dùng.

### 4.3. Một cột chứa danh sách nhiều giá trị

~~~text
products
---------------------------------------
product_id | tag_ids
101        | "1,7,12"
~~~

Nếu `tag_ids` là danh sách ID được tách bằng dấu phẩy và mỗi tag là một thực thể có khóa riêng, việc tìm tag, kiểm tra tồn tại, xóa và thêm liên kết trở nên khó kiểm soát. Đây **không mặc nhiên là phi chuẩn hóa hợp lý**; nó thường che giấu một quan hệ M:N cần bảng `product_tags(product_id, tag_id)`.

Tuy nhiên, một cột JSON/array có thể hoàn toàn hợp lý nếu nó biểu diễn **một tài liệu, cấu hình hoặc giá trị tổng hợp thuộc một thực thể** với cách truy vấn và kiểm soát khác. Không kết luận sai chỉ dựa vào kiểu lưu trữ; phải xét ngữ nghĩa và yêu cầu truy vấn.

### 4.4. Dùng giá trị giả để tránh NULL

Lưu `0` cho giá chưa xác định, `1970-01-01` cho ngày chưa xảy ra hoặc `'N/A'` trong cột mã tham chiếu không phải “phi chuẩn hóa có chủ đích”. Các giá trị ấy tạo ra **khẳng định dữ liệu sai** và làm thống kê hoặc ràng buộc khó chính xác. Cần phân biệt giá trị không tồn tại, chưa biết, không áp dụng và giá trị đã biết bằng 0.

### 4.5. Thiếu phụ thuộc hàm và khóa ứng viên

Nếu cùng `product_id` được phép xuất hiện ở nhiều dòng “thông tin sản phẩm” mà các thuộc tính phụ thuộc vào ID lại khác nhau, trước tiên phải hỏi liệu bảng đang lưu **sản phẩm**, **phiên bản sản phẩm** hay **báo giá theo từng kênh**.

Một bảng có vẻ “trùng lặp” có thể thực ra chứa những bản ghi với **độ hạt (grain)** khác nhau. Chọn sai grain là lỗi mô hình; thêm cột cache hoặc tạo chỉ mục không giải quyết được.

## 5. Khi nào phi chuẩn hóa thực sự có ích?

### 5.1. Lưu trước giá trị tổng hợp hoặc dẫn xuất

Ví dụ màn hình danh sách đơn cần hiển thị **tổng tiền, số dòng và số món**. Nếu mỗi lần tải phải tổng hợp hàng triệu dòng chi tiết, có thể lưu sẵn giá trị:

~~~text
order_summary_cache(
    order_id,
    total_amount,
    item_count,
    calculated_at
)
~~~

**Lợi ích:** truy vấn đọc theo `order_id` nhanh và gọn. **Đánh đổi:** khi thêm, sửa hoặc xóa dòng đơn, giá trị tổng hợp phải được cập nhật hoặc đánh dấu cũ để tái tính.

### 5.2. Materialized view hoặc bảng tổng hợp cho báo cáo

Trong báo cáo doanh thu theo ngày, truy vấn có thể phải quét rất nhiều bản ghi giao dịch. Một **materialized view** hoặc bảng tổng hợp theo ngày giúp dashboard đọc nhanh nhưng thường không cập nhật tức thì. Cần quy định chu kỳ refresh, dữ liệu đến muộn, vùng thời gian, giao dịch hoàn tiền và cách đối soát.

### 5.3. Mô hình đọc tách khỏi mô hình ghi

Một hệ thống có thể giữ mô hình ghi chuẩn hóa để bảo vệ quan hệ và tính toàn vẹn, rồi xây dựng **read model** chứa tên khách, trạng thái giao hàng, tổng tiền và các chỉ số đã tổng hợp cho một màn hình.

Đây là tư duy phổ biến trong **CQRS** ở mức khái niệm: mô hình đọc và mô hình ghi có thể có cấu trúc khác nhau. Không nhất thiết phải triển khai CQRS đầy đủ hoặc hệ thống sự kiện mới được tạo một read model; điều quan trọng là có **nguồn dữ liệu chuẩn, chính sách đồng bộ và giới hạn độ trễ**.

### 5.4. Kho dữ liệu và mô hình phân tích

Trong kho phân tích, bảng fact có thể lưu khóa tới các bảng dimension và nhiều **giá trị đã chốt tại thời điểm phát sinh**. Mô hình sao (*star schema*) thường ưu tiên những phép JOIN dự đoán được và truy vấn tổng hợp hiệu quả.

Một dimension có thể chứa cả thành phố, vùng và quốc gia để phục vụ phân tích, dù mô hình giao dịch tách các danh mục đó thành nhiều bảng. Đây có thể là **phi chuẩn hóa phù hợp mục tiêu phân tích**, nhưng cần quản lý thay đổi dimension, lịch sử hiệu lực và quy tắc nạp dữ liệu.

### 5.5. Khi có bằng chứng về điểm nghẽn đọc

Chỉ nên trả giá cho dữ liệu lặp sau khi đã thử các hướng ít rủi ro hơn:

- Viết đúng JOIN, điều kiện lọc và phân trang.
- Tạo chỉ mục thích hợp theo truy vấn và khóa ngoại.
- Kiểm tra `EXPLAIN (ANALYZE, BUFFERS)` khi phù hợp và an toàn với môi trường thử nghiệm.
- Tránh truy vấn **N+1** từ ORM khi có thể gom dữ liệu.
- Giảm lượng cột trả về, dùng cache ứng dụng phù hợp hoặc phân tích nhu cầu tiền tính.

Một truy vấn JOIN chưa được tối ưu **không phải bằng chứng** rằng mô hình quan hệ cần bị phi chuẩn hóa.

## 6. Ví dụ thực hành: mô hình ghi chuẩn hóa trong PostgreSQL

Phần này dùng **PostgreSQL** và một ví dụ đơn hàng nhỏ, được đơn giản hóa để tập trung vào cách tổ chức dữ liệu. Mọi lệnh tạo bảng ở mục 6 đến mục 9 dựa trên **cùng bộ bảng thử nghiệm**. Nếu chạy lại từ đầu, hãy dùng một schema thử nghiệm sạch để tránh trùng tên.

### 6.1. Lược đồ gốc

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    current_list_price NUMERIC(14, 2) NOT NULL
        CHECK (current_list_price >= 0)
);

CREATE TABLE sales_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE sales_order_items (
    order_id BIGINT NOT NULL REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(14, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Các ràng buộc chính:

- `customers.customer_id` và `products.product_id` nhận diện thực thể.
- `sales_orders.customer_id` là khóa ngoại tới khách.
- `sales_order_items(order_id, line_no)` xác định một dòng trong đơn.
- `quantity` và `unit_price_at_order` là dữ liệu của **giao dịch**, không phải thuộc tính thay đổi theo giá niêm yết hiện tại.

### 6.2. Chèn dữ liệu mẫu

~~~sql
INSERT INTO customers(customer_id, customer_name)
VALUES (101, 'Nguyễn An'),
       (102, 'Trần Bình');

INSERT INTO products(product_id, product_name, current_list_price)
VALUES (201, 'Bàn phím', 150000.00),
       (202, 'Chuột', 85000.00);

INSERT INTO sales_orders(order_id, customer_id, status)
VALUES (1001, 101, 'DRAFT'),
       (1002, 102, 'DRAFT');

INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES
    (1001, 1, 201, 2, 150000.00),
    (1001, 2, 202, 1, 85000.00);
~~~

Tổng tiền đơn 1001 trong **công thức minh họa không có thuế/giảm giá**:

\[
2\times150000+1\times85000=385000
\]

Đơn 1002 chưa có dòng; tổng phép tính theo chính sách báo cáo ở ví dụ có thể hiển thị bằng 0, nhưng ứng dụng không được tự coi đây là **đơn đã chốt giá trị 0** nếu chưa hoàn thành nhập hàng.

### 6.3. Truy vấn từ dữ liệu gốc

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    COUNT(i.line_no) AS line_count,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS calculated_total_amount
FROM sales_orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id, c.customer_id, c.customer_name
ORDER BY o.order_id;
~~~

Kết quả minh họa:

| order_id | customer_name | line_count | calculated_total_amount |
|---:|---|---:|---:|
| 1001 | Nguyễn An | 2 | 385000.00 |
| 1002 | Trần Bình | 0 | 0 |

**Nguồn sự thật** của phép tính trong ví dụ là các dòng `sales_order_items`. Nếu phát sinh nhu cầu đọc tổng tiền thường xuyên và truy vấn này thực sự chậm ở quy mô sản xuất, ta mới cân nhắc cách lưu sẵn.

### 6.4. Đánh giá trước khi bổ sung bản sao

~~~sql
-- Minh họa cách phân tích kế hoạch truy vấn.
-- ANALYZE thực thi truy vấn; cân nhắc chi phí ở môi trường thật.
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC)
        AS calculated_total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

Với dữ liệu mẫu rất nhỏ, chưa thể kết luận phi chuẩn hóa có lợi. Ở quy mô lớn, cần đánh giá **thời gian truy vấn, số dòng quét, kiểu JOIN, dung lượng bộ nhớ, số trang I/O, tần suất đọc và tải ghi**.

Nếu phần lớn truy vấn là tìm dòng theo đơn, chỉ mục hỗ trợ quan hệ `sales_order_items(order_id, line_no)` đã được tạo bởi khóa chính ghép trong PostgreSQL. Tạo thêm chỉ mục `order_id` đơn lẻ **chưa chắc cần thiết**.

## 7. Phương án có chủ đích 1: materialized view cho tổng tiền

**Materialized view** lưu kết quả vật lý của một truy vấn, giúp các lần đọc tiếp theo không phải tính lại mọi dòng từ đầu. Nhưng trong PostgreSQL, materialized view **không tự cập nhật theo mỗi INSERT/UPDATE/DELETE** của bảng gốc.

### 7.1. Tạo và đọc materialized view

~~~sql
CREATE MATERIALIZED VIEW order_totals_mv AS
SELECT
    o.order_id,
    COUNT(i.line_no) AS line_count,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
WITH DATA;

CREATE UNIQUE INDEX ux_order_totals_mv_order_id
    ON order_totals_mv(order_id);

SELECT order_id, line_count, total_amount
FROM order_totals_mv
ORDER BY order_id;
~~~

Kết quả được lưu ở thời điểm tạo materialized view. Ví dụ có tổng `385000` cho đơn 1001 và `0` cho đơn 1002.

### 7.2. Thay đổi dữ liệu gốc không tự đổi kết quả đã lưu

~~~sql
INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES (1001, 3, 202, 2, 85000.00);
~~~

Sau khi thêm dòng này, tổng thực tế theo dữ liệu gốc trở thành:

\[
385000+2\times85000=555000
\]

Nhưng `order_totals_mv` vẫn có thể hiển thị `385000` cho đến khi được làm mới:

~~~sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_totals_mv;

SELECT order_id, total_amount
FROM order_totals_mv
WHERE order_id = 1001;
~~~

Sau khi refresh thành công, kết quả minh họa là `555000`.

Trong PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` có các điều kiện hỗ trợ, trong đó cần materialized view đã có dữ liệu và **một chỉ mục UNIQUE phù hợp trên các cột thông thường, bao phủ tất cả dòng**; ví dụ đã tạo chỉ mục `ux_order_totals_mv_order_id`. Tùy phiên bản và bối cảnh, thao tác refresh có các yêu cầu vận hành riêng. Nếu không đủ điều kiện, phải dùng cách refresh khác hoặc thiết kế lại.

### 7.3. Khi nào phương án này hợp lý?

- Báo cáo được đọc **nhiều hơn ghi**, cho phép dữ liệu chậm hơn dữ liệu giao dịch một khoảng xác định.
- Truy vấn tổng hợp gốc có chi phí đáng kể và được nhiều người dùng lặp lại.
- Có lịch refresh, chỉ số độ trễ và công cụ phát hiện lần refresh thất bại.
- Có khả năng tái tạo materialized view từ các bảng gốc khi cần.

Không nên dùng materialized view đã chậm cập nhật để **ra quyết định tài chính yêu cầu giá trị chính xác tức thời** mà không quy định rõ tính nhất quán.

## 8. Phương án có chủ đích 2: bảng cache được cập nhật trong giao dịch

Nếu ứng dụng cần tổng tiền gần như tức thời cho từng đơn và có tần suất đọc rất cao, một phương án khác là giữ một **bảng dẫn xuất** được cập nhật cùng giao dịch thay đổi dòng đơn.

### 8.1. Khai báo bảng cache

~~~sql
CREATE TABLE order_total_cache (
    order_id BIGINT PRIMARY KEY REFERENCES sales_orders(order_id),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    recalculated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Trong mô hình này:

- `sales_order_items` là **nguồn dữ liệu gốc** của phép tổng.
- `order_total_cache` là **bản sao được tính ra**, không phải một số tiền độc lập do người dùng nhập.
- `PRIMARY KEY(order_id)` bảo đảm mỗi đơn có tối đa một dòng cache.
- `CHECK(total_amount >= 0)` chặn tổng âm theo công thức đơn giản đang dùng; nếu chính sách thật hỗ trợ hoàn tiền hoặc điều chỉnh âm, cần định nghĩa khác.

Để khởi tạo cache từ dữ liệu gốc:

~~~sql
INSERT INTO order_total_cache
    (order_id, total_amount, recalculated_at)
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC),
    CURRENT_TIMESTAMP
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

Tới thời điểm này, tổng tiền được sao chép từ dữ liệu gốc. Nhưng việc tạo bảng cache **chưa tự thiết lập cơ chế đồng bộ cho những lần ghi tiếp theo**.

### 8.2. Ví dụ cập nhật nguyên tử khi thêm một dòng mới

Giả sử sau bước khởi tạo ở mục 8.1, ta thêm một dòng khác cho đơn 1002. Lệnh sau minh họa hai thao tác trong cùng một giao dịch:

~~~sql
BEGIN;

INSERT INTO sales_order_items
    (order_id, line_no, product_id, quantity, unit_price_at_order)
VALUES (1002, 1, 201, 1, 150000.00);

INSERT INTO order_total_cache
    (order_id, total_amount, recalculated_at)
VALUES (1002, 150000.00, CURRENT_TIMESTAMP)
ON CONFLICT (order_id)
DO UPDATE SET
    total_amount =
        order_total_cache.total_amount + EXCLUDED.total_amount,
    recalculated_at = CURRENT_TIMESTAMP;

COMMIT;
~~~

Nếu cả hai lệnh thành công thì chúng cùng được commit; nếu có lỗi và giao dịch được rollback, thay đổi dữ liệu gốc và cache đều không được lưu. `ON CONFLICT ... DO UPDATE` trong PostgreSQL thực hiện cập nhật xung đột trên dòng tương ứng, giúp tránh một số kiểu ghi đè khi nhiều giao dịch cùng cộng lượng phát sinh.

**Đây chỉ là ví dụ minh họa thêm dòng.** Để duy trì bất biến trong sản phẩm thật, hệ thống còn phải:

1. Cập nhật cache bằng **đúng độ chênh lệch** khi sửa `quantity` hoặc `unit_price_at_order`.
2. **Trừ** đóng góp khi xóa hoặc hủy dòng có ảnh hưởng đến tổng.
3. Chặn việc xử lý cùng một yêu cầu hai lần do retry (idempotency), nếu không tổng tiền có thể bị cộng hai lần.
4. Bảo đảm **mọi đường ghi**, bao gồm job nhập liệu và công cụ quản trị, đều đi qua cơ chế đồng bộ.
5. Kiểm soát tình huống ghi đồng thời, thứ tự khóa, mức cô lập và tính hợp lệ của trạng thái đơn.
6. Có công cụ tính lại cache từ nguồn gốc khi phát hiện lệch.

Một transaction **không tự bảo đảm hai giá trị nhất quán** nếu logic cập nhật sai hoặc có đường ghi chỉ sửa một bảng. Trong hệ thống yêu cầu toàn vẹn mạnh, có thể cân nhắc **stored procedure/trigger, phân quyền ghi qua một đường kiểm soát, giao dịch và kiểm tra đối soát**, tùy thiết kế.

### 8.3. Cảnh báo khi dùng tính lại rồi ghi đè

Một cách làm tưởng đơn giản là:

~~~text
1. INSERT dòng đơn.
2. SELECT SUM(...) từ tất cả dòng đơn.
3. UPDATE cache SET total_amount = tổng vừa tính.
~~~

Nếu hai giao dịch đồng thời chạy theo cách này, mỗi giao dịch có thể tính tổng khi **chưa nhìn thấy dòng chưa commit của giao dịch kia**, rồi ghi đè bằng một kết quả thiếu. Dưới các mức cô lập và thứ tự thao tác khác nhau, cần có **thiết kế đồng bộ phù hợp**; chỉ “đặt các lệnh trong BEGIN/COMMIT” không phải một lời giải tổng quát.

Với dữ liệu quan trọng, hãy chứng minh tính đúng đắn dưới tải đồng thời, không chỉ kiểm tra từng câu lệnh khi chạy tuần tự.

## 9. Kiểm tra độ lệch và tái tạo dữ liệu dẫn xuất

Một bản sao dẫn xuất chỉ đáng tin khi có thể **đo độ lệch** với nguồn chuẩn.

### 9.1. Truy vấn tìm cache sai hoặc thiếu

Trên bộ bảng mục 6 và bảng cache mục 8:

~~~sql
SELECT
    o.order_id,
    COALESCE(
        SUM(i.quantity * i.unit_price_at_order),
        0::NUMERIC
    ) AS calculated_total_amount,
    c.total_amount AS cached_total_amount
FROM sales_orders AS o
LEFT JOIN sales_order_items AS i
  ON i.order_id = o.order_id
LEFT JOIN order_total_cache AS c
  ON c.order_id = o.order_id
GROUP BY o.order_id, c.total_amount
HAVING c.total_amount IS DISTINCT FROM
       COALESCE(SUM(i.quantity * i.unit_price_at_order), 0::NUMERIC)
ORDER BY o.order_id;
~~~

`IS DISTINCT FROM` trong PostgreSQL so sánh có xử lý `NULL`: nếu cache **không có dòng**, `c.total_amount` là NULL và được nhận diện là khác tổng tính ra (kể cả tổng 0). Truy vấn kiểm tra được **cả sai số lẫn dòng cache bị thiếu**.

Nếu hệ thống cho phép cache chậm cập nhật, cần phân biệt **độ lệch tạm thời nằm trong SLA** với **độ lệch quá hạn**. Có thể theo dõi `recalculated_at`, thời điểm ghi nguồn và phiên bản dữ liệu; không đánh dấu tất cả sai lệch tức thời là lỗi nếu thiết kế chấp nhận nhất quán cuối cùng.

### 9.2. Quy trình phục hồi khi cache lệch

1. Xác định **nguồn sự thật** và định nghĩa công thức tính tổng cùng các quy tắc làm tròn.
2. Khoanh vùng bản ghi lệch, mức độ ảnh hưởng và thời điểm bắt đầu lệch.
3. Chặn hoặc bảo vệ các đường ghi có thể làm lệch thêm; xử lý đúng trường hợp có thay đổi đồng thời.
4. **Tính lại từ nguồn gốc** trong một quy trình cập nhật an toàn, không coi cache hiện có là số liệu chuẩn.
5. Đối soát lại và ghi nhận số dòng đã sửa, sai số trước/sau, lý do và thời điểm.
6. Khắc phục nguyên nhân: thao tác sửa dòng chưa cập nhật cache, job retry hai lần, refresh thất bại, dữ liệu đến muộn, v.v.

Trên hệ thống sản xuất, cách backfill phải xét đến khóa, mức cô lập, phiên bản và khả năng dữ liệu thay đổi trong lúc tính lại. Một lệnh `UPDATE cache = SUM(...)` chạy trực tiếp dưới tải cao có thể **tái tạo lệch** nếu không thiết kế cơ chế đồng bộ.

### 9.3. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa | Gợi ý kiểm soát |
|---|---|---|
| **Tỷ lệ dòng cache lệch** | Bao nhiêu đơn có tổng dẫn xuất khác nguồn gốc. | Đối soát định kỳ hoặc theo mẫu. |
| **Độ lệch tuyệt đối** | Tổng chênh lệch tiền, số lượng hoặc số bản ghi. | Cảnh báo theo mức độ nghiêm trọng của dữ liệu. |
| **Độ trễ cập nhật** | Cache/mart chậm bao lâu so với nguồn. | Gắn với SLA đọc và mục đích sử dụng. |
| **Tỷ lệ refresh thất bại** | Số lần materialized view/read model không làm mới được. | Cảnh báo, retry có kiểm soát, xử lý tồn đọng. |
| **Thời gian tái tạo** | Mất bao nhiêu tài nguyên để khôi phục từ nguồn chuẩn. | Kiểm thử định kỳ trên dữ liệu đủ lớn. |
| **Thời gian truy vấn p95/p99** | Người dùng có thật sự được cải thiện sau phi chuẩn hóa? | So sánh trước/sau trên tải tương tự. |
| **Chi phí ghi và lưu trữ** | Dữ liệu lặp tạo thêm bao nhiêu I/O, WAL, index và dung lượng. | Đo mức tăng khi bật cơ chế đồng bộ. |

Nếu chỉ đo truy vấn đọc nhanh hơn mà bỏ qua tỷ lệ lệch và chi phí ghi, đánh giá hiệu quả phi chuẩn hóa là chưa đầy đủ.

## 10. Bản chụp nghiệp vụ không nhất thiết là thiết kế sai

### 10.1. Giá tại thời điểm bán và giá hiện tại khác nhau

Giả sử sản phẩm `product_id = 201` từng bán với giá `150000`. Hôm nay cửa hàng đổi `products.current_list_price` thành `170000`.

Trong `sales_order_items`, cột `unit_price_at_order` vẫn giữ `150000`. Đây **không phải bản sao cần đồng bộ** với giá hiện tại; nó là **giá đã chốt của một giao dịch lịch sử**.

~~~sql
UPDATE products
SET current_list_price = 170000.00
WHERE product_id = 201;

-- Giá của các dòng đơn cũ không bị cập nhật:
SELECT order_id, line_no, unit_price_at_order
FROM sales_order_items
WHERE product_id = 201
ORDER BY order_id, line_no;
~~~

Không được “sửa cho đồng bộ” toàn bộ giá đơn cũ về giá niêm yết mới. Làm vậy có thể làm sai chứng từ và đối soát.

### 10.2. Tên/địa chỉ được chụp tại thời điểm xuất hóa đơn

Một hóa đơn có thể cần lưu `bill_to_name` và `bill_to_address` tại thời điểm lập. Khách hàng có thể đổi tên hiển thị hoặc địa chỉ sau đó, nhưng thông tin trên hóa đơn đã phát hành **không nhất thiết được thay đổi**.

Trong trường hợp này:

- `customers.current_address` mô tả địa chỉ hiện tại.
- `invoices.bill_to_address` mô tả **địa chỉ sử dụng trên chứng từ cụ thể**.

Hai cột có thể chứa cùng chuỗi ở thời điểm tạo nhưng **không cùng phụ thuộc thời gian và không có yêu cầu luôn bằng nhau**. Đây là **hai dữ kiện nghiệp vụ khác nhau**, dù nhìn giống dữ liệu lặp.

### 10.3. Đừng dùng snapshot để che giấu nguồn dữ liệu sai

Snapshot cần có:

1. **Thời điểm hoặc sự kiện chốt dữ liệu** rõ ràng.
2. **Ý nghĩa riêng** được đặt tên, ví dụ `shipping_address_at_checkout` hoặc `unit_price_at_order`.
3. **Quy tắc bất biến hoặc sửa chứng từ** được định nghĩa, không thay đổi tùy tiện.
4. **Nguồn và lịch sử** đủ để giải thích vì sao khác dữ liệu hiện tại.

Nếu `orders.customer_name` được gọi là snapshot nhưng ứng dụng lúc thì cập nhật theo khách, lúc thì giữ nguyên, đó là **hợp đồng dữ liệu mâu thuẫn**, không phải phi chuẩn hóa lành mạnh.

## 11. Các mức nhất quán cần nêu rõ

Không phải bản sao nào cũng cần cập nhật trong cùng một giao dịch. Nhưng **chính sách nhất quán** phải phù hợp quyết định mà người dùng hoặc hệ thống thực hiện.

| Chính sách | Cách hiểu | Ví dụ phù hợp | Rủi ro cần quản trị |
|---|---|---|---|
| **Cùng giao dịch** | Dữ liệu gốc và dẫn xuất được cập nhật nguyên tử theo quy tắc. | Tổng đơn cần dùng ngay trong luồng chốt thanh toán. | Nhiều đường ghi, cạnh tranh, sai delta, tăng độ trễ ghi. |
| **Sau commit bằng sự kiện/job** | Bản sao được cập nhật bất đồng bộ; có khoảng trễ. | Trang tìm kiếm, danh sách đề xuất, read model. | Mất sự kiện, xử lý trùng, sai thứ tự, tồn đọng. |
| **Refresh theo lịch** | Bản sao phản ánh dữ liệu tại một thời điểm gần nhất. | Dashboard ngày, báo cáo nội bộ. | Dữ liệu chậm và refresh thất bại. |
| **Bản chụp nghiệp vụ** | Giá trị được giữ như sự kiện của thời điểm chốt. | Giá dòng đơn, địa chỉ hóa đơn. | Không được vô tình đồng bộ với giá trị hiện tại. |

### 11.1. Nhất quán cuối cùng không có nghĩa “muốn chậm bao lâu cũng được”

Nếu thiết kế cho phép độ trễ, cần ghi rõ:

- **Độ trễ kỳ vọng và giới hạn chấp nhận**, ví dụ dashboard cập nhật theo chu kỳ được công bố.
- **Hành vi khi bản sao chưa sẵn sàng**: ẩn số liệu, hiển thị thời điểm cập nhật, đọc lại từ nguồn chuẩn hay chấp nhận dữ liệu cũ.
- **Cách xử lý sự kiện trùng hoặc sai thứ tự**: mã sự kiện/phiên bản, thao tác idempotent, đối soát.
- **Cách phục hồi** khi hàng đợi gặp sự cố và read model cần nạp lại.

Đừng hứa “thời gian thực” nếu luồng đồng bộ thực tế có thể chậm hoặc thất bại mà không được quan sát.

### 11.2. Quy tắc nguồn sự thật

Mỗi thuộc tính dẫn xuất cần một tài liệu ngắn:

~~~text
Tên dữ liệu dẫn xuất: order_total_cache.total_amount
Nguồn sự thật: sales_order_items.quantity,
               sales_order_items.unit_price_at_order
Công thức: SUM(quantity × unit_price_at_order)
Phạm vi: một sales_orders.order_id
Thời điểm cập nhật: trong giao dịch chỉnh sửa dòng đơn
Khi sửa/xóa: cộng/trừ delta tương ứng, có kiểm soát đồng thời
Khi lệch: đối soát và tính lại từ sales_order_items
Người/nhóm chịu trách nhiệm: chủ sở hữu miền đơn hàng
~~~

Với hệ thực tế, tài liệu phải bổ sung thuế, ưu đãi, vận chuyển, ngoại tệ và quy tắc làm tròn. Đừng dùng phép tổng giản lược của bài như công thức thanh toán sản xuất.

## 12. Phi chuẩn hóa trong kho dữ liệu và hệ phi quan hệ

### 12.1. OLTP và OLAP có mục tiêu khác nhau

| Bối cảnh | Ưu tiên thường gặp | Hướng mô hình hóa |
|---|---|---|
| **OLTP** – ghi đơn, cập nhật tồn kho, thanh toán | Giao dịch chính xác, thay đổi nhất quán, ràng buộc rõ. | Thường bắt đầu từ mô hình quan hệ hợp lý và chuẩn hóa các thực thể. |
| **OLAP** – báo cáo doanh thu, phân tích xu hướng | Quét/tổng hợp khối dữ liệu lớn, lọc theo chiều phân tích. | Mô hình sao, bảng fact/dimension, bảng tổng hợp theo kỳ hoặc các hình thức phi chuẩn hóa thích hợp. |
| **Read model** – màn hình sản phẩm/đơn hàng | Đọc nhanh theo cách hiển thị cố định. | Có thể gom các trường dẫn xuất, cần cơ chế nạp và làm mới. |

Không nên đánh giá sơ đồ kho dữ liệu bằng **duy nhất** tiêu chí “mỗi thông tin phải ở đúng một bảng” vốn phù hợp với hệ thống giao dịch. Ngược lại, cũng không vì kho phân tích cho phép lặp mà bỏ qua các định nghĩa về grain, nguồn và tính đúng đắn của số liệu.

### 12.2. Dữ liệu lồng trong document store

Một document có thể chứa đơn hàng cùng danh sách dòng đơn:

~~~json
{
  "order_id": 1001,
  "customer_id": 101,
  "items": [
    {"product_id": 201, "quantity": 2, "unit_price_at_order": 150000},
    {"product_id": 202, "quantity": 1, "unit_price_at_order": 85000}
  ]
}
~~~

Đây có thể là mô hình phù hợp nếu **đơn và các dòng thường được đọc/ghi cùng nhau**, kích thước tài liệu nằm trong giới hạn hệ quản trị và các quy tắc giao dịch được đáp ứng.

Nhưng nếu sao chép **thông tin sản phẩm hiện tại** vào hàng triệu document đơn mà không có cơ chế quản trị thay đổi, lại xuất hiện vấn đề đồng bộ tương tự mô hình quan hệ. Việc chọn SQL hay NoSQL không xóa bỏ câu hỏi: **dữ liệu nào là gốc, bản sao nào được cập nhật như thế nào?**

### 12.3. Phân biệt cache, replica và phi chuẩn hóa

- **Cache** giữ bản sao kết quả hoặc dữ liệu cho mục đích truy cập nhanh. Cache có thể nằm trong DBMS, ứng dụng hoặc dịch vụ riêng.
- **Replica** thường là bản sao dữ liệu phục vụ sẵn sàng hoặc mở rộng đọc, không nhất thiết đổi cấu trúc dữ liệu.
- **Phi chuẩn hóa** là thay đổi cách biểu diễn để lưu thêm dữ liệu dẫn xuất hoặc gộp thông tin cho một mục đích.

Ba khái niệm có thể liên quan, nhưng **không đồng nghĩa**. Ví dụ đọc từ replica của một lược đồ 3NF không biến lược đồ ấy thành phi chuẩn hóa.

## 13. Quy trình quyết định phi chuẩn hóa có chủ đích

### 13.1. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Truy vấn hoặc báo cáo đang chậm"] --> B{"Đã đo trên workload<br/>và dữ liệu đại diện?"}
    B -->|Chưa| M["Đo thời gian, I/O,<br/>kế hoạch và tần suất"]
    M --> B
    B -->|Rồi| C{"Đã thử tối ưu JOIN,<br/>chỉ mục, truy vấn, N+1?"}
    C -->|Chưa| O["Tối ưu mô hình truy cập trước"]
    O --> C
    C -->|Rồi| D{"Có lợi ích rõ khi<br/>lưu sẵn dữ liệu?"}
    D -->|Không| K["Giữ mô hình chuẩn hóa"]
    D -->|Có| E{"Xác định nguồn chuẩn,<br/>cách cập nhật và SLA?"}
    E -->|Không| P["Chưa đủ điều kiện:<br/>thiết kế cơ chế đồng bộ"]
    E -->|Có| F{"Có kiểm tra lệch,<br/>backfill và rollback?"}
    F -->|Không| P
    F -->|Có| G["Thử nghiệm phi chuẩn hóa<br/>trên tải đại diện"]
    G --> H{"Lợi ích đọc vượt<br/>chi phí ghi và rủi ro?"}
    H -->|Không| K
    H -->|Có| I["Triển khai có giám sát<br/>và sở hữu dữ liệu rõ"]
~~~

Sơ đồ là **khung suy nghĩ**, không phải quy trình tự động. Có những hệ thống phân tích được thiết kế phi chuẩn hóa ngay từ đầu vì biết rõ kiểu truy vấn. Tuy nhiên, ngay cả trong trường hợp ấy vẫn cần định nghĩa dữ liệu, nguồn và quy tắc cập nhật.

### 13.2. Checklist bắt buộc trước khi triển khai

1. **Vấn đề cụ thể là gì?** Truy vấn nào, ở màn hình/báo cáo nào, với bao nhiêu lượt đọc và bao nhiêu dòng?
2. **Số đo ban đầu?** p50/p95/p99 latency, I/O, CPU, thời gian báo cáo, thời gian chờ.
3. **Đã thử giải pháp ít rủi ro hơn chưa?** Chỉ mục, JOIN đúng, phân trang, tránh N+1, tối ưu truy vấn.
4. **Dữ liệu thêm là gì?** Bản sao cùng ngữ nghĩa, tổng hợp tính được hay snapshot nghiệp vụ độc lập?
5. **Nguồn sự thật ở đâu?** Bảng nào, sự kiện nào, phiên bản nào?
6. **Độ mới yêu cầu?** Cùng transaction, sau vài giây, theo lịch hay bất biến sau chốt?
7. **Ai cập nhật và theo đường nào?** Đường ghi thông thường, import, job, retry, sửa/xóa, backfill.
8. **Có an toàn khi đồng thời không?** Xử lý va chạm, thứ tự sự kiện, idempotency, mức cô lập.
9. **Có công cụ đối soát không?** Truy vấn phát hiện lệch, dashboard, cảnh báo và người chịu trách nhiệm.
10. **Có thể tái tạo từ nguồn không?** Nếu không, thông tin đó có thật sự chỉ là bản sao?
11. **Chi phí tăng là bao nhiêu?** Lưu trữ, WAL/log, chỉ mục, thời gian ghi, số đường code, kiểm thử.
12. **Điều kiện dừng hoặc quay lại?** Khi sai lệch vượt ngưỡng, truy vấn không cải thiện hoặc chi phí vận hành quá lớn.

Nếu không có **nguồn sự thật**, **cơ chế đồng bộ** và **cách kiểm chứng**, đó là dấu hiệu mạnh cho thấy thiết kế đang tạo một khoản nợ dữ liệu thay vì tối ưu có kiểm soát.

## 14. Những sai lầm và cách xử lý

| Ngộ nhận hoặc lỗi | Hệ quả | Cách tiếp cận đúng |
|---|---|---|
| “JOIN là chậm, nên cứ chép hết vào một bảng.” | Dữ liệu lặp quá mức; sửa đổi phức tạp. | Đo truy vấn, chỉ mục và JOIN trước; chọn bản sao theo nhu cầu cụ thể. |
| “Phi chuẩn hóa nghĩa là không cần khóa ngoại.” | Có thể phát sinh bản ghi mồ côi và mất kiểm soát nguồn. | Giữ ràng buộc ở mô hình ghi và quản trị liên kết trong read model. |
| “Có cache thì tổng tiền luôn đúng.” | Cache có thể chưa cập nhật, retry hai lần hoặc cập nhật thiếu khi xóa. | Thiết kế đồng bộ, idempotency, đối soát, backfill. |
| “BEGIN/COMMIT tự đảm bảo cache nhất quán.” | Cùng commit nhưng logic sai vẫn sinh dữ liệu sai. | Bảo vệ mọi đường ghi, kiểm soát đồng thời và ràng buộc nghiệp vụ. |
| “Giá tại lúc bán phải đồng bộ với giá hiện tại.” | Làm sai lịch sử giao dịch. | Phân biệt snapshot đã chốt với giá hiện tại. |
| “Materialized view tự cập nhật khi bảng nguồn đổi.” | Báo cáo có thể lỗi thời. | Thiết lập refresh và SLA rõ ràng. |
| “Cột trùng ở hai nơi chắc chắn là thiết kế sai.” | Có thể xóa mất snapshot hoặc giá trị lịch sử có ý nghĩa. | Kiểm tra thời điểm hiệu lực và ngữ nghĩa từng dữ kiện. |
| “Chỉ cần thêm index vào cache là xong.” | Không giải quyết dữ liệu lệch và chi phí ghi. | Đánh giá toàn bộ vòng đời dữ liệu. |
| “Dữ liệu mẫu đúng nghĩa là FD luôn đúng.” | Hiểu sai phụ thuộc hàm, phân rã sai. | Xác nhận quy tắc nghiệp vụ trong mọi trạng thái hợp lệ. |
| “Dùng NoSQL thì không có vấn đề dư thừa.” | Các bản sao trong document vẫn có thể sai lệch. | Thiết kế nguồn chuẩn, cập nhật và đối soát. |
| “Tất cả dashboard phải chính xác tức thời.” | Chi phí đồng bộ cao ngoài nhu cầu. | Phân loại chỉ số theo yêu cầu về độ mới và rủi ro. |
| “Dữ liệu phi chuẩn hóa chỉ cần tạo một lần.” | Dữ liệu đến muộn, sửa ngược lịch sử và lỗi pipeline làm báo cáo cũ. | Có quy trình refresh, sửa sai và tái tạo. |

## 15. Câu hỏi tự kiểm tra và bài tập tình huống

### Câu 1. Bản sao vô tình hay có chủ đích?

Bảng `orders` lưu `customer_name` luôn được kỳ vọng giống `customers.customer_name`. Không có đường cập nhật khi khách đổi tên, không có số liệu chứng minh cần tối ưu. Đây là phi chuẩn hóa có chủ đích hay thiết kế có vấn đề?

**Đáp án:** đây là **dư thừa không được quản trị**, nhiều khả năng là thiết kế có vấn đề. Trước tiên nên JOIN từ bảng khách; nếu cần bản sao để tối ưu đọc, phải xác định nguồn chuẩn, quy tắc đồng bộ và cách đo hiệu quả.

### Câu 2. Snapshot khác bản sao như thế nào?

Một đơn được tạo tháng trước có `unit_price_at_order = 150000`. Hôm nay sản phẩm được niêm yết với `current_list_price = 170000`. Có nên cập nhật đơn cũ thành 170000 để “không lệch dữ liệu” không?

**Đáp án:** không. Hai cột có **ý nghĩa và thời điểm khác nhau**; giá tại lúc mua cần giữ đúng lịch sử theo quy tắc chứng từ.

### Câu 3. Kiểm tra tổng dẫn xuất

Đơn có hai dòng: `2 × 100000` và `1 × 50000`. Cache ghi `total_amount = 240000`. Tổng đúng theo công thức đơn giản là bao nhiêu và nên làm gì?

**Đáp án:** tổng đúng là **250000**. Xác minh công thức, tìm nguyên nhân chênh 10000, đối soát và tính lại từ dữ liệu gốc theo quy trình an toàn. Không sửa tay cache rồi bỏ qua lỗi cập nhật.

### Câu 4. Thiết kế độ trễ

Một dashboard nội bộ có thể cập nhật theo chu kỳ 15 phút, nhưng một chức năng thanh toán phải chốt số tiền chính xác trước khi trừ tiền. Có nên dùng cùng một bảng tổng hợp được refresh mỗi 15 phút cho cả hai?

**Đáp án:** không nên mặc định. Dashboard có thể dùng số liệu chậm theo SLA; luồng thanh toán cần nguồn/giao dịch và tính đúng đắn phù hợp yêu cầu, không được dùng tổng cũ làm giá trị chốt.

### Câu 5. Tối ưu trước khi phi chuẩn hóa

Truy vấn liệt kê đơn của một khách đang chậm, và bảng `sales_orders.customer_id` chưa có chỉ mục phù hợp. Bước nào nên thử trước?

**Đáp án:** kiểm tra kế hoạch `EXPLAIN`, số dòng, phép lọc và cân nhắc chỉ mục trên `customer_id`, cùng kỹ thuật phân trang. Không cần lập tức chép toàn bộ thông tin khách vào đơn.

### Câu 6. Materialized view có nhất quán tức thời không?

Sau khi thêm một dòng đơn, `order_totals_mv` vẫn hiển thị tổng cũ. Đây luôn là lỗi dữ liệu nghiêm trọng hay có thể là hành vi đúng của thiết kế?

**Đáp án:** có thể đúng nếu materialized view được quy định là **được refresh theo lịch** và người dùng hiểu độ trễ. Nếu màn hình cam kết số liệu tức thời mà không refresh, thiết kế không đáp ứng yêu cầu.

### Câu 7. Có transaction thì đã an toàn?

Hai giao dịch cùng thêm dòng đơn, mỗi giao dịch tính `SUM` trên những dòng mình nhìn thấy rồi ghi đè tổng cache. Dù mỗi giao dịch dùng `BEGIN/COMMIT`, có thể lệch không?

**Đáp án:** có. Tùy mức cô lập và thứ tự thực thi, các giao dịch có thể không thấy dữ liệu chưa commit của nhau, dẫn đến ghi đè tổng thiếu. Phải thiết kế cách khóa, cập nhật delta nguyên tử hoặc cơ chế phối hợp thích hợp.

### Câu 8. Tại sao phải định nghĩa nguồn sự thật?

Hai bảng cùng lưu `current_stock` nhưng nhân viên kho sửa bảng A, website bán hàng sửa bảng B. Vấn đề chính là gì?

**Đáp án:** không rõ dữ liệu nào là nguồn chuẩn, có nguy cơ bán quá số lượng hoặc đưa quyết định sai. Cần mô hình nguồn dữ liệu, các giao dịch nhập/xuất kho, chính sách cập nhật và cơ chế dẫn xuất số tồn trước khi cân nhắc cache tồn kho.

### Câu 9. Dữ liệu phân tích

Một kho dữ liệu lưu thành phố, vùng và quốc gia trong cùng một dimension để báo cáo phân tích nhanh. Có thể coi đó là thiết kế sai chỉ vì thông tin địa lý được lặp không?

**Đáp án:** không. Trong OLAP, mô hình dimension có thể ưu tiên truy vấn phân tích; vẫn phải xác định nguồn, grain, lịch sử thay đổi, ETL và khả năng đối soát.

### Câu 10. Thiết kế kế hoạch tối ưu

Hãy đề xuất ít nhất năm đầu việc trước khi thêm `order_total_cache` vào một hệ thống đơn hàng đang vận hành.

**Gợi ý đáp án:** đo độ trễ truy vấn; tối ưu SQL/chỉ mục; xác định công thức và nguồn sự thật; chọn mức nhất quán; thiết kế cập nhật cho thêm/sửa/xóa; kiểm tra đồng thời và retry; tạo truy vấn đối soát; quy trình backfill; đánh giá chi phí ghi/lưu trữ; định nghĩa điều kiện rollback.

## 16. Ghi nhớ

1. **Phi chuẩn hóa có chủ đích** là lưu thêm dữ liệu để giải quyết một **mục tiêu truy cập đo được**, chứ không phải giữ nhiều bản sao vì tiện thiết kế.
2. Phải xác định **nguồn sự thật, ngữ nghĩa và thời điểm hiệu lực** trước khi kết luận hai cột đang lặp thông tin. **Snapshot lịch sử** có thể là dữ kiện độc lập với giá trị hiện tại.
3. Dữ liệu dẫn xuất như **tổng tiền, số lượng dòng, chỉ số báo cáo** phải có cơ chế **cập nhật/refresh, phát hiện lệch và tái tạo**.
4. Trước khi phi chuẩn hóa OLTP, nên kiểm tra **JOIN, chỉ mục, kế hoạch thực thi, truy vấn N+1 và workload** để tránh đổi tính toàn vẹn lấy lợi ích không có thật.
5. **Cùng transaction không đủ nếu logic hoặc đồng thời sai**; dữ liệu đúng đòi hỏi kiểm soát mọi đường ghi, idempotency, khóa/mức cô lập khi cần và đối soát.
6. Chọn mô hình theo mục đích: **OLTP** thường ưu tiên cập nhật nhất quán, còn **OLAP/read model** có thể ưu tiên tổng hợp nhanh với SLA độ mới rõ ràng.
7. Tiêu chí cuối cùng không phải “ít bảng” hay “nhiều bảng”, mà là **đáp ứng đúng nghiệp vụ với chi phí đọc, ghi và vận hành có thể chứng minh và kiểm soát**.
