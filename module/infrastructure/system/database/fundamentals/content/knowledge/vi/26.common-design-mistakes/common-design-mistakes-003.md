# Lặp dữ liệu nghiệp vụ mà không có nguồn chuẩn

## 1. Khi cùng một sự thật xuất hiện ở nhiều nơi

Một hệ thống bán hàng lưu thông tin khách hàng trong bảng `customers`. Khi khách đặt đơn, ứng dụng lại sao chép tên, email, số điện thoại và địa chỉ của khách sang bảng `orders`. Sau một thời gian, khách đổi email. Bảng khách hàng được cập nhật, nhưng hàng nghìn đơn cũ vẫn giữ email trước đây. Một màn hình hiển thị thông tin từ `customers`, màn hình khác đọc từ `orders`; cùng một khách hàng có thể xuất hiện với hai email khác nhau mà không ai biết giá trị nào là chuẩn.

Đây là một lỗi thiết kế phổ biến: **lặp dữ liệu nghiệp vụ mà không xác định nguồn chuẩn (source of truth)**. Dữ liệu được lưu nhiều lần, nhưng hệ thống không có quy tắc rõ ràng về nơi sở hữu giá trị, cách đồng bộ, cách xử lý xung đột và thời điểm một bản sao được phép cũ đi.

Lặp dữ liệu không phải lúc nào cũng sai. Một đơn hàng có thể cần lưu địa chỉ giao hàng tại thời điểm đặt; một dòng chi tiết đơn cần lưu đơn giá đã bán; một kho dữ liệu có thể lưu bản chụp dữ liệu nguồn để phân tích lịch sử. Vấn đề xuất hiện khi các bản sao được coi như dữ liệu hiện hành ngang hàng nhưng không có chủ sở hữu và quy trình duy trì nhất quán.

Bài này thuộc chương **Lỗi thiết kế thường gặp** của **DATABASE_FUNDAMENTALS**. Chương trình xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu. Vì vậy, nội dung tập trung vào cách xác định nơi lưu dữ liệu chuẩn, phân biệt dữ liệu tham chiếu với snapshot lịch sử, nhận diện bất thường cập nhật và lựa chọn cách sao chép có kiểm soát.

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của nguồn chuẩn đối với từng thuộc tính nghiệp vụ.
2. Phân biệt dữ liệu trùng lặp ngoài ý muốn với snapshot có mục đích.
3. Nhận diện bất thường chèn, cập nhật và xóa do lặp dữ liệu.
4. Thiết kế quan hệ bằng khóa chính, khóa ngoại và bảng tham chiếu.
5. Chọn giữa JOIN, VIEW, materialized view, cache và bản sao phân tích.
6. Giải thích vì sao dual write và đồng bộ không có quy tắc dễ tạo sai lệch.
7. Lập kế hoạch phát hiện, đối soát và di chuyển dữ liệu trùng lặp.
8. Định nghĩa chủ sở hữu, nguồn gốc, thời điểm cập nhật và mức trễ chấp nhận được cho mỗi bản sao.

Các ví dụ SQL dùng **PostgreSQL**. Một số nguyên tắc áp dụng cho DBMS khác, nhưng cú pháp, cơ chế ràng buộc và khả năng đồng bộ phụ thuộc hệ quản trị và kiến trúc ứng dụng.

---

## 2. Thế nào là lặp dữ liệu nghiệp vụ?

### 2.1. Một thuộc tính, nhiều bản lưu

Giả sử hệ thống có:

- `customers.email`: email hiện tại của khách hàng.
- `orders.customer_email`: email được sao chép sang từng đơn.
- `support_tickets.customer_email`: email được sao chép sang từng phiếu hỗ trợ.
- `analytics_customer.email`: email được sao chép sang bảng phục vụ báo cáo.

Nếu cả bốn trường đều được dùng để trả lời câu hỏi “email hiện tại của khách hàng là gì?”, hệ thống đang có nhiều nơi lưu cùng một sự thật hiện hành.

Khi khách thay đổi email, phải cập nhật mọi bản lưu. Nếu một tiến trình bỏ sót hoặc thất bại, các bản sao khác nhau. Không có ràng buộc khóa ngoại thông thường nào tự đảm bảo các cột text này bằng nhau.

### 2.2. Trùng dữ liệu khác với trùng định danh

Có hai trường hợp cần phân biệt:

- **Trùng định danh:** cùng một khách hàng bị tạo thành nhiều hàng trong `customers`, chẳng hạn cùng một người có hai customer_id.
- **Trùng thuộc tính:** một khách hàng chỉ có một hàng chuẩn, nhưng email/tên/địa chỉ được sao chép vào nhiều bảng.

Hai vấn đề có thể cùng xuất hiện nhưng cách xử lý khác nhau. Trùng định danh cần quy trình nhận diện thực thể, hợp nhất và xử lý các khóa ngoại. Trùng thuộc tính cần xác định nơi sở hữu giá trị, loại bản sao và quy tắc cập nhật.

### 2.3. Không phải mọi giá trị giống nhau đều là lặp sai

Ví dụ hai khách hàng khác nhau có cùng tên hiển thị. Điều đó không chứng minh hai hàng là cùng một người. Ngược lại, một khách hàng đổi email thì email cũ và email mới có thể đều xuất hiện hợp lệ trong lịch sử.

Cần phân biệt:

- Hai hàng cùng giá trị do hai thực thể khác nhau.
- Hai bản lưu cùng đại diện cho một thuộc tính hiện hành.
- Hai giá trị thuộc hai thời điểm khác nhau.
- Một giá trị được sao chép có chủ đích để giữ snapshot hoặc phục vụ truy vấn.

Không xóa hoặc hợp nhất dữ liệu chỉ vì các chuỗi văn bản trùng nhau.

---

## 3. Nguồn chuẩn (source of truth) là gì?

### 3.1. Nguồn chuẩn là nơi có quyền quyết định giá trị

Nguồn chuẩn của một thuộc tính là nơi hệ thống xác định giá trị có thẩm quyền khi có khác biệt. Ví dụ:

| Thuộc tính | Nguồn chuẩn thường gặp | Bản sao có thể tồn tại ở đâu? |
| --- | --- | --- |
| Email hiện tại của khách | `customers.email` hoặc hệ thống quản lý khách hàng được chỉ định | Cache, search index, báo cáo |
| Đơn giá sản phẩm đang bán | `products.current_price` | Cache catalog, search index |
| Đơn giá đã bán trong một đơn | `order_items.unit_price` của đơn đó | Hóa đơn, báo cáo tài chính |
| Trạng thái hiện tại của đơn | Bảng `orders` hoặc luồng trạng thái được chỉ định | Cache, dashboard |
| Số dư tài khoản | Ledger/giao dịch tài chính theo mô hình đã chọn | Bảng số dư tổng hợp, cache |
| Địa chỉ giao hàng đã xác nhận | Snapshot địa chỉ trên đơn | Hóa đơn, hệ thống giao vận |

Nguồn chuẩn được xác định theo **ngữ nghĩa nghiệp vụ**, không chỉ theo nơi có nhiều bản ghi nhất hoặc nơi truy vấn nhanh nhất.

### 3.2. Một thuộc tính có thể có nguồn chuẩn khác nhau theo thời điểm

`customers.email` có thể là nguồn chuẩn cho email hiện tại. Nhưng email được ghi trên hóa đơn phát hành tháng trước có thể là snapshot lịch sử theo quy định hoặc chính sách nghiệp vụ.

Hai trường có tên gần giống nhau nhưng trả lời hai câu hỏi khác nhau:

- “Khách hiện dùng email nào?” → email hiện tại.
- “Hóa đơn lúc phát hành ghi email nào?” → email tại thời điểm phát hành.

Không nên đồng bộ email hiện tại vào mọi snapshot lịch sử, vì như vậy có thể làm thay đổi bằng chứng của giao dịch cũ.

### 3.3. Chỉ định chủ sở hữu cho từng miền dữ liệu

Trong hệ thống lớn, nguồn chuẩn có thể nằm ở dịch vụ hoặc database khác nhau. Ví dụ:

- Dịch vụ khách hàng sở hữu hồ sơ khách.
- Dịch vụ catalog sở hữu tên và giá hiện hành của sản phẩm.
- Dịch vụ đơn hàng sở hữu trạng thái đơn và snapshot giao dịch.
- Dịch vụ thanh toán sở hữu trạng thái thanh toán.

Một dịch vụ khác có thể lưu bản sao để đọc nhanh, nhưng phải biết bản sao đó đến từ đâu, cập nhật bằng cơ chế nào và được phép trễ bao lâu.

Không nên dùng câu “database này là source of truth cho tất cả” nếu trong thực tế nhiều miền nghiệp vụ có chủ sở hữu riêng.

### 3.4. Tạo bảng từ điển dữ liệu

Một cách thực tế để tránh tranh cãi là ghi lại quyền sở hữu thuộc tính:

| Thuộc tính | Chủ sở hữu | Bản sao | Mục đích | Mức trễ chấp nhận |
| --- | --- | --- | --- | --- |
| Email hiện tại | Customer service | Cache hồ sơ | Hiển thị nhanh | Tối đa 1 phút |
| Tên sản phẩm hiện tại | Catalog service | Search index | Tìm kiếm | Theo SLA index |
| Giá tại thời điểm đặt | Order service | Không đồng bộ ngược | Lịch sử giao dịch | Không áp dụng |
| Số đơn đã mua | Order service | Dashboard tổng hợp | Báo cáo | 5 phút |

Các mức trễ trong bảng chỉ là ví dụ. Mỗi hệ thống cần xác định theo yêu cầu nghiệp vụ và khả năng kỹ thuật.

### 3.5. Liên hệ với phụ thuộc hàm và chuẩn hóa

Giả sử mỗi `customer_id` xác định một email hiện tại và một tên hiện tại. Ta có phụ thuộc hàm:

~~~text
customer_id -> email, full_name
order_id -> customer_id
~~~

Nếu bảng đơn hàng có khóa chính `order_id` nhưng đồng thời lưu `customer_email` như email hiện tại, giá trị này phụ thuộc gián tiếp vào `order_id` thông qua `customer_id`. Đây là một phụ thuộc bắc cầu và có thể tạo bất thường cập nhật khi email khách thay đổi. Tách thuộc tính khách sang bảng customers giúp mỗi sự thật hiện hành được lưu tại nơi phù hợp.

Phân tích chuẩn hóa không có nghĩa mọi giá trị lặp đều phải xóa. Nếu cột trong đơn hàng biểu diễn `email_at_order_time`, giá trị đó phụ thuộc vào chính giao dịch và thời điểm tạo đơn; nó là snapshot có ngữ nghĩa riêng, không phải bản sao của email hiện tại.

---

## 4. Vì sao lặp dữ liệu không có nguồn chuẩn gây lỗi?

### 4.1. Bất thường cập nhật (update anomaly)

Giả sử email khách được lưu ở 500 đơn hàng. Khách thay email mới nhưng ứng dụng chỉ cập nhật bảng `customers`. Các đơn cũ còn email cũ. Một màn hình lấy từ customers, màn hình khác lấy từ orders, tạo ra hai kết quả khác nhau.

Nếu cố cập nhật 500 hàng bằng một lệnh riêng, vẫn có rủi ro:

- Tiến trình cập nhật bị dừng giữa chừng.
- Một dịch vụ ghi email cũ sau khi job đồng bộ chạy xong.
- Hai thao tác đồng thời ghi hai giá trị khác nhau.
- Một bảng mới được thêm nhưng không nằm trong danh sách cập nhật.
- Một job retry gây ghi đè giá trị mới bằng dữ liệu cũ.

### 4.2. Bất thường chèn (insert anomaly)

Nếu bảng đơn hàng yêu cầu lưu email khách dù khách chưa có đơn, hệ thống không thể lưu hồ sơ khách độc lập mà không tạo đơn giả.

Ngược lại, nếu một bảng lưu thông tin khách và đơn trong cùng một hàng, thêm khách mới có thể buộc phải điền các cột đơn hàng chưa tồn tại. Đây là dấu hiệu hai thực thể có vòng đời khác nhau đang bị gộp.

### 4.3. Bất thường xóa (delete anomaly)

Nếu tên và địa chỉ khách chỉ được lưu trong bảng đơn hàng, xóa đơn cuối cùng có thể làm mất luôn thông tin khách. Thông tin khách và giao dịch có vòng đời khác nhau; xóa một giao dịch không nên vô tình xóa hồ sơ khách.

### 4.4. Không nhất quán giữa báo cáo và vận hành

Bảng giao dịch có thể lưu tên khách là “Nguyen Van A”, bảng báo cáo lại lưu “Nguyễn Văn A”, cache còn “Nguyen A”. Khi tính số khách theo tên, đối soát hoặc tìm kiếm, kết quả phụ thuộc bảng nào được dùng.

Sai lệch không chỉ là vấn đề hiển thị. Nó có thể ảnh hưởng phân tích, chăm sóc khách hàng, kiểm toán và các quyết định nghiệp vụ.

### 4.5. Chi phí ghi tăng và khó kiểm soát lỗi

Mỗi bản sao thêm một điểm cần cập nhật, kiểm thử, backup, phục hồi và theo dõi. Khi một thuộc tính thay đổi, hệ thống phải duy trì nhiều bản sao đồng bộ. Chi phí ghi và xử lý sự cố có thể tăng nhanh hơn lợi ích đọc.

---

## 5. Mô hình quan hệ làm rõ dữ liệu chuẩn

### 5.1. Thiết kế dễ phát sinh lặp dữ liệu

Một bảng gộp thông tin khách và đơn:

~~~sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.order_export_bad (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    order_status TEXT NOT NULL,
    order_total NUMERIC(14, 2) NOT NULL
);
~~~

Nếu một khách có 100 đơn, tên và email của khách được lưu 100 lần. Thay đổi email đòi hỏi cập nhật nhiều hàng. Nếu chỉ cập nhật một phần, dữ liệu không còn nhất quán.

Bảng gộp có thể phù hợp cho một bản export hoặc staging tạm thời, nhưng không nên tự động trở thành nguồn chuẩn cho hồ sơ khách hàng.

### 5.2. Tách thực thể và tham chiếu bằng khóa ngoại

Mô hình cơ bản:

~~~sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Thông tin hiện tại của khách được lưu một lần trong `customers`. Đơn hàng tham chiếu khách bằng `customer_id`. Khóa ngoại đảm bảo đơn chỉ tham chiếu tới một khách hàng tồn tại.

Để hiển thị email hiện tại cùng đơn hàng, JOIN hai bảng:

~~~sql
SELECT
    o.order_id,
    o.status,
    o.ordered_at,
    c.customer_id,
    c.full_name,
    c.email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_id = 1001;
~~~

Khi email khách được cập nhật trong `customers`, truy vấn này trả về email mới mà không phải sửa mọi đơn hàng.

### 5.3. Khóa ngoại không tự đồng bộ các bản sao

Nếu vẫn thêm `orders.customer_email`, khóa ngoại `orders.customer_id` chỉ đảm bảo khách tồn tại. Nó không đảm bảo `orders.customer_email = customers.email`.

Ràng buộc CHECK trong PostgreSQL không được dùng để tham chiếu tùy ý sang bảng khác. Muốn duy trì một giá trị sao chép qua nhiều bảng, cần một thiết kế đồng bộ riêng, chẳng hạn trigger, transaction ứng dụng hoặc quy trình bất đồng bộ; mỗi lựa chọn có giới hạn và chi phí riêng.

Cách đơn giản nhất khi cần giá trị hiện hành là truy vấn qua quan hệ chuẩn thay vì lưu thêm một bản sao không cần thiết.

### 5.4. Dùng VIEW cho cách nhìn thuận tiện

Nếu nhiều màn hình cần cùng một phép JOIN, có thể tạo view:

~~~sql
CREATE VIEW shop.order_customer_current AS
SELECT
    o.order_id,
    o.status,
    o.ordered_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
~~~

Ứng dụng có thể đọc:

~~~sql
SELECT order_id, status, customer_name, customer_email
FROM shop.order_customer_current
WHERE order_id = 1001;
~~~

View thông thường lưu định nghĩa truy vấn, không lưu bản sao kết quả như một bảng vật lý. Mỗi lần truy vấn, DBMS thực thi logic view trên dữ liệu hiện tại theo cơ chế của nó.

View giúp tái sử dụng logic và giảm nguy cơ mỗi màn hình JOIN khác nhau. Tuy nhiên, view không tự giải quyết mọi vấn đề về quyền, hiệu năng hoặc chất lượng dữ liệu.

---

## 6. Phân biệt dữ liệu chuẩn, snapshot và dữ liệu dẫn xuất

### 6.1. Dữ liệu chuẩn (canonical/current data)

Đây là giá trị hiện hành được hệ thống chỉ định có thẩm quyền. Ví dụ:

- Email hiện tại của khách.
- Địa chỉ hiện tại trong hồ sơ khách.
- Tên sản phẩm hiện tại trong catalog.
- Trạng thái hiện tại của đơn.

Mỗi thuộc tính cần có nơi sở hữu rõ ràng. Nếu một thuộc tính có nhiều nguồn ghi độc lập mà không có quy tắc phân xử, hệ thống khó đảm bảo nhất quán.

### 6.2. Snapshot lịch sử (historical snapshot)

Snapshot lưu giá trị tại một thời điểm để bảo toàn ngữ cảnh giao dịch. Ví dụ:

~~~sql
CREATE TABLE shop.order_shipping_snapshots (
    order_id BIGINT PRIMARY KEY
        REFERENCES shop.orders(order_id),
    recipient_name TEXT NOT NULL,
    shipping_address TEXT NOT NULL,
    recipient_phone TEXT NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Nếu khách đổi địa chỉ sau khi đặt hàng, địa chỉ giao hàng của đơn đã xác nhận có thể vẫn phải giữ nguyên. Snapshot trả lời “đơn này đã được yêu cầu giao tới đâu tại thời điểm xác nhận?”, còn `customers.current_address` trả lời “địa chỉ hiện tại trong hồ sơ là gì?”.

Đây là hai sự thật khác nhau theo thời điểm. Không tự động cập nhật snapshot lịch sử chỉ để làm nó giống hồ sơ hiện tại.

### 6.3. Giá bán tại thời điểm giao dịch

Tên và giá hiện hành của sản phẩm thuộc catalog. Nhưng chi tiết đơn thường cần giữ giá đã bán:

~~~sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name TEXT NOT NULL,
    current_price NUMERIC(14, 2) NOT NULL CHECK (current_price >= 0)
);

CREATE TABLE shop.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES shop.orders(order_id),
    product_id BIGINT NOT NULL REFERENCES shop.products(product_id),
    product_name_snapshot TEXT NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

`product_id` liên kết tới sản phẩm chuẩn. `product_name_snapshot` và `unit_price` ghi lại nội dung giao dịch tại thời điểm bán theo chính sách nghiệp vụ.

Nếu sản phẩm đổi tên hoặc tăng giá vào ngày mai, hóa đơn cũ vẫn phải hiển thị thông tin tại thời điểm giao dịch. Snapshot này là bản sao có chủ đích, có thời điểm và mục tiêu rõ ràng.

### 6.4. Dữ liệu dẫn xuất (derived data)

Một số giá trị được tính từ dữ liệu khác, ví dụ:

- Tổng tiền đơn từ các dòng chi tiết.
- Số đơn của một khách.
- Số lượng sản phẩm còn lại từ nhập/xuất kho.
- Tổng doanh thu theo ngày.

Nếu có thể tính trực tiếp với chi phí hợp lý, không cần lưu thêm giá trị dẫn xuất. Ví dụ:

~~~sql
SELECT
    order_id,
    SUM(quantity * unit_price) AS calculated_total
FROM shop.order_items
GROUP BY order_id;
~~~

Nếu lưu `orders.total_amount` để đọc nhanh, đây là dữ liệu dẫn xuất được vật hóa. Hệ thống phải định nghĩa cách cập nhật khi thêm/sửa/xóa item, xử lý rollback và đối soát định kỳ.

### 6.5. Bảng phân biệt

| Loại dữ liệu | Câu hỏi trả lời | Có cập nhật theo nguồn hiện tại không? |
| --- | --- | --- |
| Canonical/current | Giá trị hiện hành là gì? | Có, tại nguồn sở hữu |
| Snapshot | Giá trị tại thời điểm giao dịch là gì? | Không cập nhật theo giá trị hiện tại |
| Derived | Giá trị tính ra từ dữ liệu gốc là bao nhiêu? | Có, theo quy tắc tính và lịch cập nhật |
| Cache/replica | Bản sao gần nhất của nguồn là gì? | Có, theo cơ chế đồng bộ và mức trễ |
| Audit/history | Ai thay đổi điều gì, khi nào? | Thêm sự kiện mới, không ghi đè |

Tên cột giống nhau không có nghĩa hai trường có cùng ngữ nghĩa. Hãy đặt tên và mô tả để thể hiện rõ `current`, `snapshot`, `calculated`, `cached` hoặc thời điểm áp dụng.

---

## 7. Khi nào nên sao chép dữ liệu có chủ đích?

### 7.1. Đọc nhanh hoặc giảm tải nguồn

Một ứng dụng có thể cần hiển thị tên khách cùng danh sách đơn với độ trễ thấp. Nếu JOIN tới nguồn chuẩn quá tốn kém trong một workload cụ thể, có thể dùng cache, search index, bảng tổng hợp hoặc bản sao đọc.

Quyết định sao chép nên dựa trên số liệu:

- Truy vấn hiện tại tốn bao nhiêu thời gian và I/O?
- Có thể cải thiện bằng index hoặc query plan không?
- Bản sao sẽ giảm tải ở đâu?
- Có chấp nhận dữ liệu cũ vài giây/phút không?
- Cần xử lý mất message, retry và thứ tự cập nhật như thế nào?
- Làm sao tái tạo bản sao khi bị hỏng?

Đừng denormalize chỉ vì JOIN “trông có vẻ chậm”. Đo trên dữ liệu đại diện và kiểm tra index trước.

### 7.2. Cache

Cache lưu bản sao để truy cập nhanh. Ví dụ cache hồ sơ khách theo `customer_id`.

Cần định nghĩa:

- Key cache và phạm vi tenant.
- TTL hoặc chính sách invalidation.
- Thời điểm cập nhật cache khi nguồn đổi.
- Hành vi khi cache miss hoặc cache unavailable.
- Cách tránh một giá trị cũ ghi đè giá trị mới.
- Cách xóa hoặc làm mới cache khi deploy.

Cache thường không phải nguồn chuẩn. Nếu cache mất, ứng dụng phải có cách lấy lại từ nguồn sở hữu.

### 7.3. Read replica

Read replica phục vụ truy vấn đọc hoặc dự phòng tùy kiến trúc. Replica có thể trễ so với primary. Một giao dịch vừa ghi xong có thể chưa xuất hiện ngay trên replica.

Vì vậy, các luồng cần read-after-write có thể phải đọc từ primary hoặc dùng cơ chế chờ/định tuyến phù hợp. Không giả định replica luôn đồng bộ tức thời.

### 7.4. Materialized view

PostgreSQL materialized view lưu kết quả truy vấn tại thời điểm refresh:

~~~sql
CREATE MATERIALIZED VIEW shop.customer_order_totals AS
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM shop.customers AS c
LEFT JOIN shop.orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name;
~~~

Refresh khi cần:

~~~sql
REFRESH MATERIALIZED VIEW shop.customer_order_totals;
~~~

Materialized view hữu ích cho báo cáo nặng nhưng kết quả chỉ phản ánh dữ liệu tại lần refresh gần nhất. Nếu yêu cầu truy vấn mới nhất theo thời gian thực, cần đánh giá một cách duy trì khác.

PostgreSQL hỗ trợ `REFRESH MATERIALIZED VIEW CONCURRENTLY` khi thỏa điều kiện, bao gồm có unique index phù hợp trên materialized view. Cách refresh này có các giới hạn và chi phí riêng; kiểm tra tài liệu phiên bản đang dùng.

Với view trên, có thể tạo unique index theo customer để đáp ứng điều kiện này:

~~~sql
CREATE UNIQUE INDEX uq_customer_order_totals_customer
ON shop.customer_order_totals(customer_id);

REFRESH MATERIALIZED VIEW CONCURRENTLY shop.customer_order_totals;
~~~

### 7.5. Bảng tổng hợp được duy trì

Một bảng `customer_stats` lưu số đơn và tổng chi tiêu có thể giúp đọc nhanh. Nhưng mỗi khi đơn thay đổi trạng thái, bị hủy, hoàn tiền hoặc điều chỉnh, số liệu tổng hợp phải được cập nhật đúng.

Nếu chọn lưu:

- Ghi rõ công thức và định nghĩa nghiệp vụ.
- Xác định transaction hoặc pipeline cập nhật.
- Có khóa chống xử lý trùng.
- Có cách rebuild từ dữ liệu gốc.
- Có job đối soát chênh lệch.
- Không cho nhiều dịch vụ tự ghi cùng một con số mà không có chủ sở hữu.

### 7.6. Kho dữ liệu và bản sao phân tích

Kho dữ liệu thường nhận dữ liệu từ nhiều hệ thống qua ETL/ELT. Việc lưu bản sao là có chủ đích để phân tích lịch sử, tích hợp và truy vấn khối lượng lớn.

Nhưng pipeline cần giữ lineage:

- Bảng nguồn và cột nguồn.
- Thời điểm trích xuất.
- Quy tắc biến đổi.
- Khóa nghiệp vụ và quy tắc hợp nhất.
- Thời điểm dữ liệu được làm mới.
- Cách xử lý dữ liệu đến muộn và sửa lịch sử.

Bảng trong kho dữ liệu không tự động trở thành nguồn chuẩn cho giao dịch chỉ vì nó có bản sao đầy đủ hơn.

---

## 8. Vì sao dual write dễ tạo sai lệch?

### 8.1. Ghi hai nơi không nguyên tử

Một ứng dụng cập nhật email trong database rồi gửi message cập nhật cache hoặc search index:

~~~text
1. UPDATE customers SET email = ...
2. Publish event to message broker
3. Update search index/cache
~~~

Nếu bước 1 thành công nhưng bước 2 thất bại, nguồn chuẩn đã đổi nhưng bản sao không nhận được cập nhật.

Nếu gửi event trước rồi database rollback, consumer có thể cập nhật bản sao với giá trị chưa từng commit.

Nếu retry không có idempotency, cùng một event có thể được xử lý nhiều lần. Nếu event cũ đến sau event mới, giá trị cũ có thể ghi đè giá trị mới.

### 8.2. Transactional outbox

Một cách phổ biến là ghi thay đổi nghiệp vụ và event outbox trong cùng transaction database:

~~~sql
CREATE TABLE shop.outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ
);
~~~

Trong một transaction, dùng `UPDATE ... RETURNING` để chỉ tạo event nếu hàng khách hàng thực sự được cập nhật:

~~~sql
WITH changed AS (
    UPDATE shop.customers
    SET email = 'lan.new@example.test',
        version = version + 1,
        updated_at = NOW()
    WHERE customer_id = 1001
    RETURNING customer_id, email, version, updated_at
)
INSERT INTO shop.outbox_events
    (aggregate_type, aggregate_id, event_type, payload)
SELECT
    'customer',
    changed.customer_id,
    'CustomerEmailChanged',
    jsonb_build_object(
        'customer_id', changed.customer_id,
            'email', changed.email,
            'version', changed.version,
            'updated_at', changed.updated_at
    )
FROM changed;
~~~

Một publisher đọc outbox và gửi event sau khi transaction commit. Nếu publisher tạm dừng, event vẫn nằm trong database để gửi lại.

Outbox không tự bảo đảm consumer chỉ nhận đúng một lần. Consumer cần idempotency, lưu event đã xử lý hoặc dùng version để loại sự kiện cũ. Cũng cần chính sách retry, dead-letter và theo dõi backlog.

### 8.3. Consumer phải xử lý lặp và sai thứ tự

Ví dụ mỗi customer có một version tăng dần. Consumer chỉ áp dụng event mới hơn version đã lưu:

~~~sql
CREATE TABLE shop.customer_search_projection (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL,
    source_version BIGINT NOT NULL DEFAULT 0
);

UPDATE shop.customer_search_projection
SET email = 'lan.new@example.test',
    source_version = 12
WHERE customer_id = 1001
  AND source_version < 12;
~~~

Điều kiện version giúp event cũ không ghi đè event mới. Đây là ví dụ đơn giản; version phải được tạo và quản lý ở nguồn sở hữu, và cập nhật projection phải nguyên tử.

Lệnh UPDATE trên giả định projection đã có hàng cho customer đó; sự kiện tạo mới cần INSERT/UPSERT trước hoặc dùng một câu lệnh UPSERT có điều kiện version. Consumer cũng cần ghi nhận event đã xử lý trong cùng transaction với thay đổi projection nếu muốn retry an toàn.

### 8.4. Không có một cách đồng bộ đúng cho mọi hệ thống

Một số lựa chọn:

| Cơ chế | Đặc điểm | Điều cần quản lý |
| --- | --- | --- |
| Một transaction trong cùng database | Các thay đổi có thể commit/rollback cùng nhau | Lock, thứ tự cập nhật, phạm vi transaction |
| Trigger | Đồng bộ tại database khi thao tác nguồn xảy ra | Tác động ẩn, logic phức tạp, hiệu năng và debug |
| Application transaction | Ứng dụng điều phối thay đổi | Không được quên một đường ghi nào |
| Transactional outbox + consumer | Event được ghi nguyên tử cùng thay đổi nguồn | Retry, idempotency, thứ tự, độ trễ |
| CDC | Đọc thay đổi từ log database | Schema evolution, offset, duplicate, retention |
| Scheduled reconciliation | Đối soát định kỳ | Có khoảng sai lệch trước lần sửa tiếp theo |

Nếu dữ liệu cần nhất quán tức thời trong một giao dịch, ưu tiên giữ một nguồn trong cùng transaction và truy vấn quan hệ. Nếu bản sao chấp nhận trễ, pipeline bất đồng bộ có thể phù hợp nhưng phải công bố rõ mức trễ và cách khắc phục.

## 9. Các ràng buộc giúp giảm nguy cơ lặp sai

### 9.1. PRIMARY KEY và UNIQUE

Khóa chính định danh hàng trong bảng. Unique constraint bảo vệ tính duy nhất của khóa nghiệp vụ khi mô hình cho phép:

~~~sql
ALTER TABLE shop.customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
~~~

Ví dụ này chỉ áp dụng nếu bảng chưa có unique constraint hoặc unique index tương đương; không tạo constraint trùng lặp trên cùng một cột.

Email không phải lúc nào cũng là định danh vĩnh viễn của con người. Nếu nghiệp vụ cho phép thay đổi email hoặc nhiều người dùng chung email, cần chọn khóa nghiệp vụ khác và định nghĩa chính sách uniqueness phù hợp.

### 9.2. FOREIGN KEY

Khóa ngoại biểu diễn quan hệ thay vì sao chép toàn bộ thuộc tính của hàng cha:

~~~sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES shop.customers(customer_id);
~~~

Chỉ thêm constraint nếu bảng chưa có foreign key tương đương và dữ liệu hiện tại đã hợp lệ; ví dụ mô hình ở phần 5 đã khai báo khóa ngoại ngay khi tạo bảng.

Foreign key đảm bảo tham chiếu hợp lệ, nhưng không tự đồng bộ các bản sao tên/email nếu ứng dụng vẫn lưu chúng ở bảng con.

### 9.3. CHECK chỉ kiểm tra hàng hiện tại

Ví dụ:

~~~sql
ALTER TABLE shop.order_items
ADD CONSTRAINT ck_order_items_quantity_positive
CHECK (quantity > 0);
~~~

Nếu CHECK tương đương đã được khai báo khi tạo bảng, không cần thêm lần nữa.

CHECK phù hợp để bảo vệ quy tắc trong cùng hàng. Không dùng CHECK với giả định nó có thể kiểm tra một hàng ở bảng khác hoặc duy trì đồng bộ nhiều bảng.

### 9.4. Composite key cho dữ liệu đa tenant

Nếu customer_id chỉ duy nhất trong từng tenant, mô hình cần phản ánh điều đó:

Đây là mô hình thay thế cho ví dụ customer_id toàn cục ở phần 5; dùng khi khóa chỉ duy nhất trong phạm vi tenant, không tạo thêm bảng customers trùng tên trong cùng schema.

~~~sql
CREATE TABLE shop.customers (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    email TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES shop.customers(tenant_id, customer_id)
);
~~~

Khóa ngoại ghép ngăn một đơn của tenant A vô tình tham chiếu khách hàng có cùng customer_id ở tenant B. Chỉ sao chép tenant_id hoặc customer_id thành các trường rời rạc mà không có constraint phù hợp có thể tạo lỗi liên kết chéo tenant.

---

## 10. Phát hiện dữ liệu bị lặp và sai lệch

### 10.1. Tìm các bản sao khác nguồn chuẩn

Giả sử bảng cũ có `orders.customer_email` và bảng chuẩn có `customers.email`. Tìm hàng không khớp:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.customer_email AS copied_email,
    c.email AS canonical_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_email IS DISTINCT FROM c.email
ORDER BY o.order_id;
~~~

`IS DISTINCT FROM` so sánh an toàn với NULL. Nó trả TRUE khi hai giá trị khác nhau, kể cả một bên NULL và bên kia không NULL.

### 10.2. Đếm mức độ sai lệch

~~~sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE o.customer_email IS DISTINCT FROM c.email
    ) AS mismatched_orders
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
~~~

Tỷ lệ sai lệch giúp đánh giá phạm vi migration. Nhưng số lượng không tự cho biết giá trị nào đúng. Cần xem nguồn lịch sử, thời điểm thay đổi và ý nghĩa nghiệp vụ trước khi sửa.

### 10.3. Phát hiện nhiều hồ sơ có cùng email

~~~sql
SELECT
    lower(trim(email)) AS normalized_email,
    COUNT(*) AS customer_count,
    ARRAY_AGG(customer_id ORDER BY customer_id) AS customer_ids
FROM shop.customers
GROUP BY lower(trim(email))
HAVING COUNT(*) > 1
ORDER BY customer_count DESC;
~~~

Đây là truy vấn phát hiện ứng viên trùng, không phải lệnh hợp nhất tự động. Hai người có thể dùng chung email gia đình hoặc tổ chức. Việc chuẩn hóa email cũng phải theo chính sách nghiệp vụ; không nên tự ý loại dấu chấm hoặc phần sau dấu cộng vì quy tắc phụ thuộc nhà cung cấp email.

### 10.4. Kiểm tra các bản sao có cùng thời điểm cập nhật không

Nếu bảng bản sao có `source_updated_at`, so sánh với thời điểm nguồn:

~~~sql
SELECT
    p.customer_id,
    p.source_updated_at,
    c.updated_at AS canonical_updated_at,
    p.source_version,
    c.version AS canonical_version
FROM shop.customer_projection AS p
JOIN shop.customers AS c
  ON c.customer_id = p.customer_id
WHERE p.source_version < c.version;
~~~

Bản sao có version nhỏ hơn nguồn có thể đang trễ. Version thường đáng tin cậy hơn so sánh timestamp giữa các hệ thống có đồng hồ hoặc múi giờ khác nhau, nhưng phải được quản lý nhất quán.

### 10.5. Đối soát phải có phạm vi và lịch chạy

Đối soát định kỳ cần xác định:

- Bảng và thuộc tính nào được so sánh.
- Khóa ghép để tìm cùng một thực thể.
- Quy tắc bỏ qua snapshot lịch sử.
- Cách xử lý NULL và khác biệt định dạng.
- Ngưỡng sai lệch cần cảnh báo.
- Ai được phép sửa bản sao hoặc nguồn chuẩn.
- Cách lưu kết quả và audit việc khắc phục.

Không chạy một câu UPDATE hàng loạt để ép mọi giá trị bằng nhau khi chưa xác định bản sao nào là dữ liệu lịch sử hợp lệ.

---

## 11. Khắc phục một thiết kế đã lặp dữ liệu

### 11.1. Bước 1: lập danh sách thuộc tính và nơi lưu

Ví dụ:

| Thuộc tính | Nơi đang lưu | Ý nghĩa hiện tại | Nguồn dự kiến |
| --- | --- | --- | --- |
| customer_email | customers | Email hiện tại | customers |
| customer_email | orders | Chưa rõ: email hiện tại hay snapshot? | Cần xác định |
| customer_name | support_tickets | Có thể là tên tại lúc tạo ticket | Cần xác định |
| product_price | products | Giá hiện tại | products |
| unit_price | order_items | Giá tại thời điểm bán | order_items |

Không xóa cột trước khi hiểu tại sao nó tồn tại và có consumer nào đang đọc.

### 11.2. Bước 2: phân loại bản sao

Mỗi trường được xếp vào một trong các loại:

1. Bản sao thừa của dữ liệu hiện hành.
2. Snapshot có chủ đích.
3. Dữ liệu dẫn xuất.
4. Cache/projection cần đồng bộ.
5. Bản ghi audit hoặc lịch sử.

Chỉ nhóm thứ nhất mới thường cần loại bỏ khỏi mô hình giao dịch sau khi chuyển consumer. Các nhóm khác cần giữ hoặc thiết kế lại cơ chế cập nhật phù hợp.

### 11.3. Bước 3: xác định giá trị đúng trước khi hợp nhất

Nếu `orders.customer_email` khác `customers.email`, không thể mặc định email trong customers luôn đúng cho mọi đơn. Đơn cũ có thể cần email tại thời điểm đặt.

Có thể dùng lịch sử thay đổi hoặc timestamp để xác định snapshot. Nếu không có dữ liệu đủ để phân biệt, cần quy tắc nghiệp vụ hoặc quy trình xử lý ngoại lệ. Ghi lại số hàng không thể tự động phân loại.

### 11.4. Bước 4: tạo quan hệ chuẩn và backfill khóa

Nếu bảng cũ chỉ có email, cần xác định khách tương ứng bằng quy tắc đáng tin cậy, tạo/đối chiếu customer và điền customer_id. Không join theo email hiện tại nếu email có thể đổi mà không có lịch sử.

Trước tiên, thêm cột khóa ngoại ở trạng thái nullable để có thể backfill theo từng bước:

~~~sql
ALTER TABLE shop.orders
ADD COLUMN customer_id BIGINT;
~~~

Trước backfill, có thể tìm email khớp nhiều hồ sơ:

~~~sql
SELECT
    lower(trim(email)) AS normalized_email,
    COUNT(*) AS matches
FROM shop.customers
GROUP BY lower(trim(email))
HAVING COUNT(*) > 1;
~~~

Tiếp theo, kiểm tra mỗi đơn khớp với đúng một hồ sơ khách:

~~~sql
SELECT
    o.order_id,
    o.customer_email,
    COUNT(c.customer_id) AS match_count
FROM shop.orders AS o
LEFT JOIN shop.customers AS c
  ON lower(trim(o.customer_email)) = lower(trim(c.email))
WHERE o.customer_id IS NULL
GROUP BY o.order_id, o.customer_email
HAVING COUNT(c.customer_id) <> 1;
~~~

Kết quả phải được xử lý trước khi backfill: `match_count = 0` là không tìm thấy khách, còn lớn hơn 1 là mơ hồ. Không chạy bước cập nhật cho đến khi từng hàng có một ánh xạ duy nhất được xác nhận.

Khi các trường hợp không khớp hoặc mơ hồ đã được giải quyết, chạy backfill:

~~~sql
UPDATE shop.orders AS o
SET customer_id = c.customer_id
FROM shop.customers AS c
WHERE o.customer_id IS NULL
  AND lower(trim(o.customer_email)) = lower(trim(c.email));
~~~

Chỉ sau khi xử lý hết các trường hợp mơ hồ và hàng không khớp, mới cân nhắc đặt `customer_id` thành NOT NULL và thêm foreign key. Nếu đơn hàng có thể tồn tại mà chưa gắn khách, giữ nullable theo đúng nghiệp vụ.

### 11.5. Bước 5: chuyển consumer và ngừng ghi bản sao thừa

Một lộ trình an toàn có thể là:

1. Thêm quan hệ chuẩn và constraint cần thiết.
2. Backfill, đối soát và xử lý ngoại lệ.
3. Triển khai ứng dụng đọc từ nguồn chuẩn qua JOIN/view.
4. Theo dõi consumer cũ và các truy vấn còn đọc cột sao chép.
5. Ngừng ghi cột thừa.
6. Sau khi xác nhận không còn consumer, loại bỏ cột hoặc chuyển nó thành snapshot có tên rõ ràng nếu nghiệp vụ cần.

Với hệ thống nhiều phiên bản ứng dụng chạy đồng thời, dùng expand-and-contract để tránh instance cũ lỗi trong lúc chuyển đổi.

### 11.6. Bước 6: thêm kiểm tra để ngăn tái diễn

- Unique constraint cho khóa nghiệp vụ phù hợp.
- Foreign key cho quan hệ.
- Check constraint cho quy tắc trong hàng.
- Kiểm thử migration và seed.
- Kiểm tra quyền ghi theo chủ sở hữu dữ liệu.
- Audit thay đổi quan trọng.
- Đối soát định kỳ cho cache/projection.
- Theo dõi lag, lỗi consumer và outbox backlog.

Constraint không thay thế việc xác định owner của thuộc tính, nhưng giúp bảo vệ các invariant mà database có thể biểu diễn.

---

## 12. Những nguyên tắc thiết kế thực tế

### 12.1. Một thuộc tính hiện hành, một nơi sở hữu rõ ràng

Nếu hai dịch vụ đều được phép tự sửa `customer.email`, cần quy định ai có quyền quyết định. Có thể có nhiều bản sao đọc, nhưng phải có một luồng ghi có thẩm quyền hoặc quy tắc hợp nhất được định nghĩa.

### 12.2. Bản sao phải có mục đích và thời hạn

Với mỗi bản sao, trả lời:

- Sao chép để làm gì?
- Ai sở hữu dữ liệu nguồn?
- Từ đâu và bằng cách nào nhận cập nhật?
- Mức trễ chấp nhận được?
- Làm gì khi event mất hoặc consumer lỗi?
- Có thể rebuild từ nguồn không?
- Khi nào xóa bản sao?

Nếu không trả lời được, bản sao có thể không cần thiết.

### 12.3. Phân biệt đồng bộ tức thời và nhất quán cuối cùng

**Strong consistency** trong phạm vi transaction có thể cần khi các giá trị phải được nhìn thấy đồng thời theo quy tắc nghiệp vụ.

**Eventual consistency** chấp nhận bản sao trễ trong một khoảng thời gian, miễn là hệ thống có cơ chế hội tụ và xử lý lỗi.

Không nói “dữ liệu đồng bộ” mà không chỉ rõ đồng bộ khi nào, trong bao lâu và điều gì xảy ra khi thất bại.

### 12.4. Tránh dual write không có cơ chế phục hồi

Nếu một thao tác phải ghi database và message broker, ghi hai nơi độc lập có thể thành công một nửa. Dùng outbox/CDC hoặc cơ chế giao dịch phù hợp; consumer cần idempotency và quan sát lỗi.

### 12.5. Tính toán trước khi vật hóa dữ liệu dẫn xuất

Nếu giá trị có thể tính nhanh bằng query, hãy bắt đầu từ tính toán trực tiếp. Khi có bằng chứng hiệu năng cần vật hóa, định nghĩa công thức, cập nhật và đối soát.

Đừng lưu `customer_order_count` rồi để mỗi endpoint tự tăng/giảm theo suy đoán. Một lần hủy đơn, hoàn tiền, import dữ liệu hoặc retry có thể làm bộ đếm lệch.

### 12.6. Dữ liệu lịch sử cần bất biến theo đúng ngữ nghĩa

Snapshot giao dịch, audit log và ledger thường cần giữ nguyên giá trị tại thời điểm ghi nhận. Cập nhật hàng loạt để làm chúng giống hồ sơ hiện tại có thể phá hủy lịch sử.

Nếu cần sửa sai lịch sử, dùng quy trình điều chỉnh có audit và lưu dấu thay đổi theo chính sách, thay vì âm thầm ghi đè.

### 12.7. Không tối ưu bằng cách nhân bản mù quáng

Denormalization có thể cải thiện đọc, nhưng tăng chi phí ghi, storage, logic đồng bộ và vận hành. Đánh giá tổng thể workload đọc/ghi, độ trễ, khả năng phục hồi và chi phí rebuild.

---

## 13. Ví dụ đối chiếu: thiết kế sai và thiết kế có nguồn chuẩn

| Tình huống | Thiết kế dễ lỗi | Thiết kế có chủ đích |
| --- | --- | --- |
| Email khách hiện tại | Sao chép vào mọi đơn và mọi ticket rồi coi là hiện hành | Lưu ở hồ sơ khách; JOIN khi cần |
| Địa chỉ giao hàng của đơn | Đọc địa chỉ hiện tại của khách cho mọi đơn cũ | Snapshot địa chỉ đã xác nhận trên từng đơn |
| Giá sản phẩm | Cập nhật giá trong mọi dòng đơn khi catalog đổi | Giá hiện tại ở catalog; giá bán snapshot ở order item |
| Số đơn của khách | Mỗi dịch vụ tự tăng một counter | Tính từ orders hoặc projection có owner, rebuild và đối soát |
| Search index | Cho người dùng sửa trực tiếp bản sao search | Catalog/customer service sở hữu; index nhận event/CDC |
| Kho dữ liệu | Dùng bảng ETL để ghi ngược hồ sơ giao dịch | Kho dữ liệu phục vụ phân tích; hệ thống nguồn giữ quyền ghi |
| Số dư tài khoản | Nhiều bảng tự cập nhật số dư | Chọn ledger làm nguồn chuẩn; số dư tổng hợp là projection có kiểm soát |

---

## 14. Bài tập vận dụng

### Bài 1 — Xác định nguồn chuẩn

Một ứng dụng lưu email ở `customers`, `orders`, `support_tickets` và Redis.

**Yêu cầu:** Xác định nguồn chuẩn cho email hiện tại. Phân loại các bản lưu còn lại và nêu mục đích có thể có.

**Gợi ý:** Hồ sơ khách hàng hoặc dịch vụ customer được chỉ định là nguồn chuẩn. Redis là cache; orders/tickets cần xác định có phải snapshot lịch sử hay chỉ là bản sao thừa.

### Bài 2 — Phân biệt snapshot

Một khách đổi địa chỉ sau khi đặt hàng. Đơn cũ vẫn cần giao theo địa chỉ đã xác nhận.

**Câu hỏi:** Có nên cập nhật địa chỉ trong mọi đơn cũ không? Nên lưu trường nào ở đâu?

**Gợi ý:** Giữ địa chỉ hiện tại ở hồ sơ khách và snapshot địa chỉ giao hàng ở đơn. Hai trường có ngữ nghĩa thời gian khác nhau.

### Bài 3 — Nhận diện bất thường cập nhật

Một khách có 200 đơn. Nhóm phát triển cập nhật email trong bảng customers nhưng không cập nhật orders.

**Yêu cầu:** Giải thích sai lệch và viết truy vấn tìm các đơn có email sao chép khác email chuẩn.

**Gợi ý:** Dùng JOIN theo customer_id và `IS DISTINCT FROM` để tìm khác biệt, nhưng trước khi sửa phải xác định orders có phải snapshot lịch sử không.

### Bài 4 — Chọn giữa JOIN và cache

Trang hồ sơ cần dữ liệu hiện tại chính xác; dashboard chấp nhận trễ 2 phút.

**Yêu cầu:** Đề xuất cách đọc cho hai màn hình.

**Gợi ý:** Trang hồ sơ có thể đọc nguồn chuẩn/JOIN. Dashboard có thể dùng projection/cache hoặc materialized view với refresh và SLA trễ rõ ràng.

### Bài 5 — Dual write thất bại một phần

Ứng dụng cập nhật customers thành công nhưng gửi event sang broker thất bại.

**Câu hỏi:** Bản sao search index sẽ ra sao? Cơ chế nào giúp tránh mất event?

**Gợi ý:** Index bị cũ. Transactional outbox ghi event cùng transaction cập nhật customer; publisher retry và consumer xử lý idempotent.

### Bài 6 — Xử lý event sai thứ tự

Consumer nhận event version 12 rồi mới nhận event version 11.

**Yêu cầu:** Nêu cách ngăn version cũ ghi đè bản sao mới.

**Gợi ý:** Lưu source_version và chỉ áp dụng event có version lớn hơn version hiện tại.

### Bài 7 — Phân biệt derived và canonical

Bảng customers lưu `order_count`. Bảng orders là nơi lưu từng đơn.

**Câu hỏi:** `order_count` là dữ liệu gì? Cần làm gì nếu lưu để đọc nhanh?

**Gợi ý:** Đây là dữ liệu dẫn xuất. Phải định nghĩa công thức, cách cập nhật, xử lý retry/hủy đơn và job rebuild/đối soát.

### Bài 8 — Tìm hồ sơ trùng ứng viên

Viết truy vấn tìm email trùng sau khi chuẩn hóa chữ hoa/thường và khoảng trắng.

**Gợi ý:** Nhóm theo `lower(trim(email))` và lọc `HAVING COUNT(*) > 1`. Kết quả chỉ là ứng viên cần xác minh, không tự động hợp nhất.

### Bài 9 — Di chuyển từ bản sao sang quan hệ chuẩn

Bảng orders hiện chỉ lưu customer_email, chưa có customer_id. Có khách đã đổi email.

**Yêu cầu:** Vì sao backfill theo email hiện tại có thể gán sai? Cần dữ liệu hoặc quy trình nào?

**Gợi ý:** Cần lịch sử email, định danh ngoài, thời điểm giao dịch hoặc quy trình đối soát. Email hiện tại không nhất thiết là email tại thời điểm đặt.

### Bài 10 — Đánh giá denormalization

Một truy vấn JOIN mất 300 ms trên bảng lớn.

**Yêu cầu:** Lập các bước trước khi quyết định sao chép dữ liệu sang bảng khác.

**Gợi ý:** Đọc EXPLAIN ANALYZE, kiểm tra index/thống kê, đo tần suất và I/O, tối ưu query trước, xác định SLA trễ và chi phí đồng bộ/rebuild nếu vật hóa.

---

## 15. Bảng kiểm trước khi lưu lặp dữ liệu

| Câu hỏi | Điều cần xác định |
| --- | --- |
| Thuộc tính này mô tả sự thật nghiệp vụ nào? | Ngữ nghĩa và phạm vi thời gian |
| Nguồn chuẩn nằm ở đâu? | Bảng/dịch vụ có quyền quyết định |
| Ai được phép ghi giá trị? | Chủ sở hữu và quyền ghi |
| Bản sao có thật sự cần thiết không? | Lợi ích đo được so với JOIN/query |
| Bản sao là snapshot, derived, cache hay projection? | Loại dữ liệu và cách sử dụng |
| Bản sao cần chính xác đến thời điểm nào? | SLA nhất quán và mức trễ |
| Cập nhật đi theo cơ chế nào? | Transaction, trigger, outbox, CDC hoặc refresh |
| Xử lý retry và duplicate event ra sao? | Idempotency và khóa xử lý |
| Event sai thứ tự được xử lý thế nào? | Version hoặc quy tắc ordering |
| Bản sao có thể rebuild không? | Nguồn dữ liệu và quy trình tái tạo |
| Có kiểm tra sai lệch định kỳ không? | Đối soát và cảnh báo |
| Snapshot lịch sử có bị cập nhật nhầm không? | Chính sách bất biến và audit |
| Constraint nào bảo vệ quan hệ? | PK, UNIQUE, FK, CHECK |
| Khi nguồn thay đổi schema thì sao? | Versioning và tương thích consumer |
| Khi xóa hoặc ẩn danh nguồn thì sao? | Retention, cascade, privacy và quy định |
| Có kế hoạch di chuyển khỏi bản sao thừa không? | Backfill, chuyển consumer, dừng ghi và contract |

## 16. Ghi nhớ

- Lặp dữ liệu nghiệp vụ không có nguồn chuẩn tạo bất thường chèn, cập nhật, xóa và khiến các màn hình hoặc báo cáo trả về sự thật khác nhau.
- Mỗi thuộc tính hiện hành cần có nơi sở hữu rõ ràng. Khóa ngoại bảo vệ quan hệ nhưng không tự đồng bộ các cột sao chép.
- Dữ liệu hiện hành, snapshot lịch sử, dữ liệu dẫn xuất, cache và bản sao phân tích có ngữ nghĩa khác nhau. Không ép chúng bằng nhau nếu chúng trả lời các câu hỏi khác nhau.
- Bắt đầu từ mô hình quan hệ và JOIN/view. Chỉ vật hóa hoặc sao chép khi có lý do hiệu năng/kiến trúc được đo lường.
- Bản sao cần mục đích, chủ sở hữu, nguồn gốc, chính sách cập nhật, mức trễ, idempotency, khả năng rebuild và đối soát.
- Dual write độc lập dễ thất bại một phần. Outbox/CDC giúp chuyển thay đổi có thể phục hồi, nhưng consumer vẫn cần xử lý lặp và sai thứ tự.
- Khi khắc phục dữ liệu đã lặp, phải phân loại snapshot và bản sao thừa, xác định giá trị đúng, backfill, chuyển consumer và chỉ xóa cột sau khi xác minh.
- Denormalization là quyết định có đánh đổi. Tốc độ đọc cần được cân bằng với chi phí ghi, lưu trữ, đồng bộ và vận hành.

Thiết kế được nguồn chuẩn và ranh giới giữa dữ liệu hiện hành, snapshot và bản sao giúp hệ thống duy trì tính toàn vẹn, hỗ trợ giao dịch đáng tin cậy và phục vụ báo cáo mà không tạo ra nhiều phiên bản không rõ thẩm quyền của cùng một sự thật trong **DATABASE_FUNDAMENTALS**.


