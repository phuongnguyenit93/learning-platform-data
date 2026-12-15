# Độc lập dữ liệu: tách cách sử dụng khỏi cách tổ chức và lưu trữ

> **Chương:** Hệ quản trị dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một cửa hàng có thể đang lưu tên khách hàng trực tiếp trong từng đơn hàng. Sau một thời gian, nhóm phát triển muốn tách khách hàng thành bảng riêng để giảm trùng lặp. Ở một thời điểm khác, quản trị viên muốn thêm chỉ mục nhằm tăng tốc tìm đơn đã thanh toán. Cả hai thay đổi đều tác động đến cách dữ liệu được tổ chức, nhưng liệu màn hình tra cứu đơn hàng có cần được viết lại?

**Độc lập dữ liệu (data independence)** là khả năng thay đổi cách tổ chức hoặc lưu trữ dữ liệu ở một mức mà hạn chế ảnh hưởng đến các mức sử dụng dữ liệu phía trên. Đây là một lợi ích quan trọng của **hệ quản trị cơ sở dữ liệu (DBMS)**: ứng dụng có thể làm việc với một giao diện dữ liệu tương đối ổn định trong khi DBMS và người thiết kế cơ sở dữ liệu điều chỉnh phần bên dưới.

Bài học này đặt khái niệm độc lập dữ liệu vào bức tranh nền tảng của cơ sở dữ liệu quan hệ và phi quan hệ, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành. Trọng tâm là **ranh giới giữa điều ứng dụng cần biết và điều hệ thống có thể thay đổi**.

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Giải thích vì sao việc gắn ứng dụng trực tiếp với chi tiết lưu trữ làm thay đổi hệ thống trở nên tốn kém.
2. Mô tả **ba mức lược đồ**: ngoài, khái niệm và trong.
3. Phân biệt **độc lập dữ liệu vật lý** với **độc lập dữ liệu logic**, kèm ví dụ cụ thể.
4. Dùng bảng, khóa, truy vấn và **view** để minh họa cách giữ giao diện dữ liệu ổn định khi thay đổi thiết kế bên dưới.
5. Nhận biết giới hạn của tính độc lập dữ liệu và các bước bảo vệ ứng dụng khi thay đổi lược đồ.

## 1. Vì sao cần tách cách sử dụng khỏi cách lưu trữ?

Giả sử một ứng dụng có chức năng “Hiển thị đơn đã thanh toán tháng 12”. Về nghiệp vụ, chức năng này chỉ cần biết:

- Mỗi đơn có một mã định danh.
- Đơn thuộc về một khách hàng.
- Đơn có thời điểm đặt, trạng thái thanh toán và tổng giá trị.
- Có thể lọc các đơn có trạng thái `PAID` trong khoảng thời gian yêu cầu.

Ứng dụng không nhất thiết cần biết dữ liệu nằm trên tệp nào, trang đĩa nào, dùng cây chỉ mục gì hoặc được chia thành bao nhiêu phân vùng vật lý. Tương tự, nếu giao diện chỉ cần **tên khách hàng**, ứng dụng không nhất thiết phải biết tên được lưu ngay trong bảng đơn hay được lấy qua quan hệ với bảng khách hàng.

Khi chương trình dựa vào quá nhiều chi tiết bên dưới, mỗi thay đổi ở cơ sở dữ liệu sẽ kéo theo thay đổi mã nguồn, kiểm thử và triển khai ở nhiều nơi. Độc lập dữ liệu giảm sự phụ thuộc đó bằng cách tạo ra các **mức trừu tượng** và những **giao diện có hợp đồng rõ ràng**.

Độc lập dữ liệu **không** có nghĩa là mọi thay đổi đều tự động tương thích. Khả năng giữ nguyên ứng dụng phụ thuộc vào loại thay đổi, đặc tính DBMS và việc các bên có duy trì được hợp đồng về tên trường, kiểu dữ liệu, ý nghĩa và hành vi hay không.

### Trước hết, “lược đồ” là gì?

**Lược đồ (schema)** mô tả cách dữ liệu được tổ chức tại một mức nhìn: có những đối tượng nào, trường nào, kiểu dữ liệu và quan hệ hoặc ràng buộc nào. Ví dụ, `orders(order_id, customer_id, ordered_at, total_amount_vnd)` là mô tả cấu trúc logic một bảng. Những dòng đơn hàng cụ thể như `DH101`, `DH102` là **dữ liệu hiện có** (instance), có thể thay đổi liên tục mà không làm thay đổi lược đồ.

Thêm một đơn hàng mới là thay đổi **nội dung dữ liệu**. Thêm cột mới, tách bảng hoặc thay đổi quan hệ giữa bảng là thay đổi **lược đồ logic**. Thêm chỉ mục hoặc điều chỉnh cách bố trí trang lưu trữ thường thuộc về **mức vật lý**. Phân biệt ba tình huống này là bước đầu để hiểu độc lập dữ liệu.

## 2. Mô hình ba mức lược đồ

Mô hình ba mức (thường gọi là kiến trúc **ANSI/SPARC**) giải thích cách một DBMS có thể tách nhu cầu sử dụng dữ liệu khỏi tổ chức logic và tổ chức vật lý. Đây là **mô hình khái niệm**: mỗi DBMS hiện đại có cách triển khai riêng, không nhất thiết cung cấp đúng ba cấu phần phần mềm tách biệt.

```mermaid
flowchart TB
    subgraph EXT["Mức ngoài: các cách nhìn của người sử dụng"]
        E1["Màn hình bán hàng"]
        E2["Báo cáo tài chính"]
        E3["API tra cứu đơn"]
    end
    E1 --> M1["Ánh xạ ngoài ↔ khái niệm"]
    E2 --> M1
    E3 --> M1
    M1 --> C["Mức khái niệm: thực thể, bảng, thuộc tính, quan hệ, ràng buộc"]
    C --> M2["Ánh xạ khái niệm ↔ trong"]
    M2 --> I["Mức trong: tệp/trang lưu trữ, chỉ mục, bố trí dữ liệu và đường truy cập"]
```

| Mức | Câu hỏi cần trả lời | Ví dụ trong hệ thống bán hàng |
|---|---|---|
| **Ngoài (external)** | Người dùng hoặc ứng dụng được thấy và sử dụng dữ liệu nào? | Giao diện truy vấn trả `order_id`, `customer_name` và `total_amount_vnd`. |
| **Khái niệm (conceptual)** | Toàn bộ dữ liệu được mô hình hóa logic ra sao? | Các bảng `customers`, `orders`, khóa chính, khóa ngoại và ràng buộc. |
| **Trong (internal)** | DBMS bố trí và truy cập dữ liệu trên phương tiện lưu trữ như thế nào? | Cấu trúc trang, chỉ mục B-tree, đường truy cập, phân vùng lưu trữ. |

**Ánh xạ** là cách xác định dữ liệu ở một mức tương ứng với mức bên dưới. Chẳng hạn, một trường `customer_name` ở giao diện ngoài có thể được suy ra từ trường `full_name` của bảng `customers` bằng một phép nối với `orders`.

Trong thực tế, mức ngoài có thể được thể hiện bằng **SQL view**, API, lớp truy cập dữ liệu hoặc giao diện báo cáo; không nhất thiết mỗi cách nhìn phải là một `VIEW` được tạo trong DBMS. Ngược lại, một chương trình truy vấn trực tiếp các bảng cũng có thể xem các bảng đó là giao diện mà chương trình phụ thuộc vào. Mức khái niệm mô tả cấu trúc logic tổng thể; mức trong chứa những chi tiết mà DBMS và bộ quản trị lưu trữ sử dụng.

Hai loại độc lập dữ liệu được xác định theo ranh giới giữa các mức này.

## 3. Độc lập dữ liệu vật lý (physical data independence)

**Độc lập dữ liệu vật lý** là khả năng thay đổi **lược đồ trong** mà vẫn giữ nguyên lược đồ khái niệm và các giao diện ngoài liên quan. Người sử dụng tiếp tục hỏi cùng một câu hỏi và nhận được kết quả có cùng ý nghĩa dù hệ thống thay đổi cách truy cập hay bố trí bản ghi.

### Ví dụ: thêm chỉ mục cho đơn hàng

Giả sử cơ sở dữ liệu có bảng logic:

```sql
CREATE TABLE orders (
    order_id          VARCHAR(20) PRIMARY KEY,
    customer_id       BIGINT NOT NULL,
    total_amount_vnd  BIGINT NOT NULL,
    payment_status    VARCHAR(20) NOT NULL,
    ordered_at        TIMESTAMP NOT NULL
);
```

Ứng dụng chạy truy vấn:

```sql
SELECT order_id, total_amount_vnd
FROM orders
WHERE payment_status = 'PAID'
  AND ordered_at >= TIMESTAMP '2026-12-01 00:00:00'
  AND ordered_at <  TIMESTAMP '2027-01-01 00:00:00';
```

Nếu số đơn hàng tăng mạnh, quản trị viên có thể thử tạo chỉ mục phù hợp với điều kiện lọc:

```sql
CREATE INDEX idx_orders_status_ordered_at
ON orders (payment_status, ordered_at);
```

Sau khi tạo chỉ mục, **câu SQL của ứng dụng không cần thay đổi**. Cột, kiểu dữ liệu, điều kiện lọc và ý nghĩa kết quả vẫn như trước. DBMS có thêm một phương án thực thi: sử dụng chỉ mục nếu bộ tối ưu hóa cho rằng phương án đó có lợi.

Lưu ý: **có chỉ mục không bảo đảm mọi truy vấn nhanh hơn**. Hiệu quả phụ thuộc độ chọn lọc, khối lượng dữ liệu, thống kê, cách tối ưu truy vấn và chi phí duy trì chỉ mục khi ghi dữ liệu. Độc lập dữ liệu vật lý nói về **tính ổn định của giao diện và ý nghĩa dữ liệu**, không cam kết hiệu năng hay chi phí vận hành không đổi.

### Những thay đổi vật lý thường gặp

| Thay đổi ở mức trong | Điều có thể giữ ổn định ở mức logic/ngoài | Điều cần kiểm tra |
|---|---|---|
| Thêm, xóa hoặc điều chỉnh chỉ mục | Tên bảng, cột, truy vấn và ý nghĩa kết quả | Kế hoạch truy vấn, tốc độ đọc/ghi, dung lượng |
| Thay đổi bố trí tệp, trang hoặc vùng lưu trữ | Mô hình bảng và quan hệ | Thời gian bảo trì, sao lưu, khôi phục |
| Nén hoặc tổ chức lại dữ liệu | Dữ liệu nhìn thấy qua truy vấn | Tài nguyên CPU, I/O, hỗ trợ của DBMS |
| Chia phân vùng vật lý nhưng giữ bảng logic ổn định | Ứng dụng vẫn truy vấn một bảng logic | Ràng buộc, chiến lược phân vùng, đường truy cập |
| Di chuyển dữ liệu sang thiết bị lưu trữ khác | Câu truy vấn và cấu trúc logic | Kết nối, độ sẵn sàng, độ trễ và thủ tục vận hành |

Không phải DBMS nào cũng hỗ trợ toàn bộ các thay đổi trên, và một số thao tác có thể yêu cầu khóa, thời gian bảo trì hoặc thay đổi cấu hình. Sự tách biệt về logic không loại bỏ các ràng buộc vận hành thực tế.

### Điều gì *không* phải là độc lập dữ liệu vật lý?

Nếu đổi tên `payment_status` thành `status` và buộc ứng dụng sửa SQL, đó là một thay đổi **logic**, không phải thay đổi thuần túy ở cách lưu bản ghi. Tương tự, chuyển từ một DBMS sang DBMS khác có thể yêu cầu thay cú pháp SQL, kiểu dữ liệu, driver, thủ tục hoặc cấu hình. Độc lập dữ liệu vật lý không đồng nghĩa với **khả năng thay DBMS hoàn toàn không cần sửa ứng dụng**.

## 4. Độc lập dữ liệu logic (logical data independence)

**Độc lập dữ liệu logic** là khả năng thay đổi **lược đồ khái niệm** trong khi vẫn duy trì các giao diện ngoài mà ứng dụng hoặc người dùng đang dựa vào. Đây thường là bài toán khó hơn độc lập vật lý, vì thêm, tách, gộp hoặc đổi nghĩa của bảng và cột có thể liên quan trực tiếp đến chức năng nghiệp vụ.

Ví dụ: ban đầu hệ thống lưu tên khách hàng lặp lại trong mỗi đơn hàng. Sau đó nhóm thiết kế muốn **chuẩn hóa** dữ liệu bằng cách quản lý khách hàng ở bảng riêng. Màn hình tra cứu cũ vẫn cần các trường:

```text
order_id | customer_name | total_amount_vnd | payment_status | ordered_at
```

Ta có thể tạo một giao diện ngoài ổn định và đổi cách tính các trường phía sau khi lược đồ phát triển.

### Giai đoạn A: cấu trúc ban đầu

Ví dụ sau sử dụng cú pháp tương thích PostgreSQL; trọng tâm là cơ chế bảo toàn giao diện dữ liệu.

```sql
CREATE TABLE orders_raw (
    order_id          VARCHAR(20) PRIMARY KEY,
    customer_name     VARCHAR(150) NOT NULL,
    total_amount_vnd  BIGINT NOT NULL CHECK (total_amount_vnd >= 0),
    payment_status    VARCHAR(20) NOT NULL,
    ordered_at        TIMESTAMP NOT NULL
);

CREATE VIEW order_summary_v1 AS
SELECT
    order_id,
    customer_name,
    total_amount_vnd,
    payment_status,
    ordered_at
FROM orders_raw;
```

Ứng dụng chỉ truy vấn giao diện `order_summary_v1`, ví dụ:

```sql
SELECT order_id, customer_name, total_amount_vnd
FROM order_summary_v1
WHERE payment_status = 'PAID'
  AND ordered_at >= TIMESTAMP '2026-12-01 00:00:00'
  AND ordered_at <  TIMESTAMP '2027-01-01 00:00:00';
```

Đây là **hợp đồng dữ liệu** của màn hình: tên cột, kiểu dữ liệu, ngữ nghĩa và quy tắc lọc phải được duy trì. Việc đặt tên `_v1` cũng giúp nhóm thiết kế nhận diện phiên bản giao diện khi cần thay đổi tương thích về sau.

### Giai đoạn B: chuẩn hóa mô hình logic

Nhóm phát triển quyết định tách khách hàng và đơn hàng:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   VARCHAR(150) NOT NULL
);

CREATE TABLE orders (
    order_id          VARCHAR(20) PRIMARY KEY,
    customer_id       BIGINT NOT NULL REFERENCES customers(customer_id),
    total_amount_vnd  BIGINT NOT NULL CHECK (total_amount_vnd >= 0),
    payment_status    VARCHAR(20) NOT NULL,
    ordered_at        TIMESTAMP NOT NULL
);
```

Khi dữ liệu đã được chuyển đầy đủ và xác minh quan hệ đúng, có thể đổi định nghĩa view để trả về **cùng các cột** cho ứng dụng:

```sql
CREATE OR REPLACE VIEW order_summary_v1 AS
SELECT
    o.order_id,
    c.full_name AS customer_name,
    o.total_amount_vnd,
    o.payment_status,
    o.ordered_at
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id;
```

Lúc này, ứng dụng tiếp tục sử dụng nguyên truy vấn `SELECT ... FROM order_summary_v1` ở giai đoạn A. Nhưng DBMS đã lấy `customer_name` từ bảng `customers` thông qua `JOIN`. Giao diện ngoài vẫn ổn định mặc dù lược đồ khái niệm phía dưới đã đổi.

```mermaid
flowchart LR
    A["Ứng dụng: SELECT từ order_summary_v1"] --> V["Giao diện ngoài: order_summary_v1"]
    V -->|Trước chuyển đổi| OLD["orders_raw có customer_name"]
    V -->|Sau chuyển đổi| JOIN["JOIN orders và customers"]
    JOIN --> O["orders: customer_id"]
    JOIN --> C["customers: full_name"]
```

Đây là một minh họa của **độc lập dữ liệu logic**: thay cách mô hình hóa nhưng giữ hình dạng và ý nghĩa dữ liệu mà bên sử dụng nhìn thấy.

**Điều kiện quan trọng:** không thể chỉ tạo bảng mới rồi đổi view mà bỏ qua **di chuyển dữ liệu** và **đảm bảo tính đúng đắn**. Ví dụ, không được suy `customer_id` chỉ bằng cách coi hai người trùng tên là cùng một khách hàng. Cần nguồn định danh đáng tin cậy, quá trình ánh xạ và đối soát. Phải xét cả cách ứng dụng **ghi và sửa** đơn hàng, vì ví dụ `VIEW` ở đây minh họa giao diện **đọc**; một view có `JOIN` không mặc nhiên cho phép mọi thao tác `INSERT`, `UPDATE` và `DELETE` như trên bảng cũ.

### Vì sao độc lập logic khó hơn?

- **Ngữ nghĩa có thể đổi:** tách “họ tên” thành “họ” và “tên” không bảo đảm có thể ghép lại đúng cách cho mọi ngôn ngữ và mọi trường hợp.
- **Quan hệ có thể đổi:** chuyển từ “một khách hàng có một địa chỉ” sang “một khách hàng có nhiều địa chỉ” khiến việc trả về “địa chỉ” duy nhất trở nên mơ hồ.
- **Ràng buộc có thể khác:** khóa, quan hệ và quy tắc hợp lệ mới có thể làm thay đổi trường hợp được chấp nhận.
- **Cách ghi dữ liệu có thể đổi:** ứng dụng cần cập nhật nhiều bảng trong một giao dịch, thay vì một bảng như trước.
- **Chi phí truy vấn có thể đổi:** một view tương thích đôi khi đòi hỏi phép nối hoặc tính toán, ảnh hưởng hiệu năng.

Vì vậy, độc lập logic là **mục tiêu thiết kế có điều kiện**, không phải thuộc tính tuyệt đối của mọi cơ sở dữ liệu.

## 5. So sánh hai loại độc lập dữ liệu

| Tiêu chí | Độc lập vật lý | Độc lập logic |
|---|---|---|
| **Mức thay đổi chủ yếu** | Lược đồ trong: cách lưu trữ, bố trí và truy cập | Lược đồ khái niệm: bảng, trường, quan hệ, ràng buộc |
| **Mức cần bảo vệ** | Cấu trúc logic và giao diện bên ngoài | Các giao diện ngoài mà ứng dụng sử dụng |
| **Ví dụ** | Thêm chỉ mục cho `orders` | Tách `orders_raw` thành `orders` và `customers` |
| **Cơ chế hỗ trợ** | DBMS trừu tượng hóa lưu trữ và tối ưu truy vấn | View, hợp đồng API, ánh xạ lược đồ, chiến lược tương thích |
| **Mức độ thường gặp** | Thường dễ đạt hơn nhờ DBMS quản lý lưu trữ | Thường khó hơn do liên quan ý nghĩa và quy tắc nghiệp vụ |
| **Điều không được bảo đảm** | Hiệu năng, thời gian bảo trì hay đặc tính vận hành không đổi | Mọi trường hợp sử dụng và thao tác ghi đều tương thích |

Hai loại này có thể xảy ra cùng lúc: một hệ thống vừa chuẩn hóa bảng, vừa tạo thêm chỉ mục cho các truy vấn mới. Ta vẫn phân loại chúng theo **mức thay đổi** và **mức giao diện cần được giữ ổn định**.

## 6. Cách thiết kế để khai thác tính độc lập dữ liệu

### 6.1. Xác định hợp đồng mà ứng dụng thực sự cần

Thay vì cho mọi màn hình truy cập trực tiếp mọi bảng, hãy xác định các trường, kiểu, ngữ nghĩa, quy tắc lọc và thao tác mà mỗi chức năng cần. Chẳng hạn, một giao diện tra cứu đơn có thể chỉ cần:

| Thành phần hợp đồng | Ví dụ |
|---|---|
| Đầu ra | `order_id`, `customer_name`, `total_amount_vnd` |
| Kiểu dữ liệu | Chuỗi mã đơn; chuỗi tên; số nguyên VND |
| Ngữ nghĩa | Giá trị đơn theo quy tắc nghiệp vụ được công bố |
| Điều kiện | Đơn đã thanh toán trong khoảng ngày yêu cầu |
| Quyền truy cập | Người dùng chỉ thấy những đơn được phép xem |
| Khả năng cập nhật | Chỉ đọc, nếu giao diện này không hỗ trợ ghi |

SQL view có thể thể hiện một phần hợp đồng đọc. Nếu nhiều dịch vụ hoặc khách hàng bên ngoài sử dụng dữ liệu, **API có phiên bản** có thể là một ranh giới phù hợp hơn. View và API không tự thay thế việc quản lý phân quyền, phiên bản hay kiểm thử ngữ nghĩa.

### 6.2. Hạn chế phụ thuộc không cần thiết vào lược đồ nội bộ

Ví dụ, truy vấn `SELECT *` thường khiến bên gọi vô tình phụ thuộc vào danh sách hoặc thứ tự cột. Lựa chọn trường cần thiết giúp hợp đồng rõ ràng hơn:

```sql
-- Chỉ lấy các trường ứng dụng đã cam kết sử dụng.
SELECT order_id, customer_name, total_amount_vnd
FROM order_summary_v1;
```

Các phụ thuộc khó thấy còn gồm: giả định một bảng chỉ có một dòng cho mỗi khách hàng; giả định cột luôn không `NULL`; phụ thuộc vào thứ tự bản ghi khi thiếu `ORDER BY`; ghép chuỗi SQL theo cú pháp riêng của một DBMS; hoặc lấy chi tiết kế hoạch truy vấn làm quy tắc nghiệp vụ.

### 6.3. Thay đổi lược đồ theo từng bước có thể kiểm chứng

Một quy trình thường dùng cho thay đổi logic đang có người sử dụng là **mở rộng → di chuyển → chuyển sử dụng → thu gọn**:

1. **Mở rộng:** bổ sung bảng, cột, khóa hoặc view cần thiết; giữ giao diện cũ hoạt động.
2. **Di chuyển dữ liệu:** ánh xạ dữ liệu cũ sang cấu trúc mới và đối soát số lượng bản ghi, khóa, tổng giá trị; xử lý dữ liệu lỗi và trùng.
3. **Đồng bộ khi chuyển tiếp:** nếu vẫn có ghi dữ liệu trong lúc chuyển, cần cơ chế giữ dữ liệu hai phía nhất quán phù hợp với hệ thống, ví dụ kiểm soát ghi, giao dịch, chuyển đổi theo đợt hoặc cơ chế đồng bộ có giám sát.
4. **Chuyển sử dụng:** cập nhật định nghĩa view hoặc thành phần truy cập dữ liệu; xác minh các truy vấn cũ vẫn trả kết quả và ngữ nghĩa đúng.
5. **Thu gọn:** chỉ xóa cấu trúc cũ khi không còn phụ thuộc, đã có sao lưu/khả năng khôi phục và các phép kiểm tra đáp ứng yêu cầu vận hành.

Đối với thay đổi vật lý, quy trình thường tập trung vào đo lường **trước và sau**: kế hoạch thực thi, độ trễ, tài nguyên, tác động đến giao dịch ghi, thời gian bảo trì và khả năng hoàn tác.

### 6.4. Kiểm thử theo hành vi bên sử dụng

Khi thay đổi bảng nhưng giữ view, cần kiểm tra ít nhất:

- **Cấu trúc:** các trường, kiểu, khả năng `NULL` và tên mà ứng dụng nhìn thấy vẫn tương thích.
- **Dữ liệu:** cùng tập tình huống nghiệp vụ cho ra kết quả tương đương; đặc biệt chú ý dòng trùng, dòng thiếu quan hệ, múi giờ và cách làm tròn.
- **Ghi dữ liệu:** các chức năng tạo, sửa, xóa vẫn đúng nếu ứng dụng có những chức năng đó.
- **Bảo mật:** quyền trên view, bảng và các chính sách giới hạn dòng vẫn thực sự có hiệu lực.
- **Vận hành:** độ trễ truy vấn, thời gian khóa, tải ghi và phương án khôi phục ở mức chấp nhận được.

Đừng chỉ kiểm tra rằng câu SQL “chạy thành công”. Một truy vấn chạy được nhưng đếm trùng dòng sau `JOIN` vẫn có thể tạo thông tin sai.

## 7. Độc lập dữ liệu liên quan thế nào đến các chủ đề DBMS khác?

| Chủ đề | Mối liên hệ |
|---|---|
| **Mô hình quan hệ/phi quan hệ** | Cả hai đều có thể tạo các mức trừu tượng, nhưng giao diện truy vấn và khả năng thay đổi lược đồ khác nhau theo sản phẩm. |
| **Bảng, khóa, ràng buộc** | Xác định lược đồ logic và bảo vệ tính toàn vẹn khi thay đổi quan hệ. |
| **Chuẩn hóa** | Có thể thay đổi lược đồ khái niệm để giảm trùng lặp; cần ánh xạ nhằm giữ các giao diện cũ khi phù hợp. |
| **SQL và view** | Cung cấp cách biểu đạt truy vấn và giao diện đọc ổn định trong nhiều hệ quan hệ. |
| **Giao dịch, truy cập đồng thời** | Giúp các thao tác ghi và quá trình chuyển đổi dữ liệu tránh trạng thái cập nhật dở dang hoặc xung đột; chi tiết đảm bảo tùy DBMS. |
| **Chỉ mục và tối ưu truy vấn** | Là ví dụ tiêu biểu về thay đổi cách truy cập ở mức vật lý mà truy vấn logic có thể giữ nguyên. |
| **Kết nối và vận hành** | Dù giao diện dữ liệu ổn định, đổi DBMS, cấu hình, hạ tầng hay driver vẫn có thể ảnh hưởng hệ thống và cần kiểm thử. |
| **Kho dữ liệu** | Các lớp mô hình dữ liệu hoặc giao diện báo cáo có thể che giấu thay đổi ở nguồn, nhưng phải bảo toàn định nghĩa chỉ số và lịch sử dữ liệu. |

Vì vậy, độc lập dữ liệu là một **nguyên tắc kiến trúc**, gắn với việc thiết kế và vận hành cơ sở dữ liệu một cách có kiểm soát, chứ không chỉ là một tính năng bật/tắt trong DBMS.

## 8. Những nhầm lẫn thường gặp

**“Chỉ cần có DBMS thì ứng dụng tự động độc lập với mọi thay đổi.”**  
DBMS giúp trừu tượng hóa mức lưu trữ. Tuy vậy, nếu ứng dụng truy cập trực tiếp các cột bị đổi tên hoặc giả định một quan hệ không còn đúng, ứng dụng vẫn có thể hỏng.

**“Độc lập vật lý nghĩa là tốc độ không bao giờ đổi.”**  
Không đúng. Thêm chỉ mục thường không đổi kết quả truy vấn nhưng có thể thay đổi rất lớn hiệu năng đọc, ghi và dung lượng.

**“View giúp thay đổi bất kỳ thiết kế bảng nào mà không ai nhận ra.”**  
View chỉ che giấu được các thay đổi vẫn ánh xạ thành **kết quả có cùng ý nghĩa**. Việc thiếu dữ liệu, mất quan hệ, đổi ý nghĩa cột hoặc hành vi ghi không tương thích không thể được giải quyết chỉ bằng một câu lệnh `CREATE VIEW`.

**“Độc lập logic và độc lập vật lý chỉ khác nhau về quy mô thay đổi.”**  
Khác biệt nằm ở **mức lược đồ được thay đổi**. Tạo chỉ mục trên bảng cực lớn vẫn là thay đổi vật lý; đổi ý nghĩa một cột nhỏ vẫn là thay đổi logic.

**“Độc lập dữ liệu đồng nghĩa với không phụ thuộc nhà cung cấp.”**  
Không nhất thiết. Chuyển PostgreSQL sang một DBMS khác có thể đòi hỏi thay cú pháp, driver, kiểu dữ liệu và cách vận hành, dù cùng dùng SQL.

## 9. Bài tập tự kiểm tra

**Câu 1.** Một DBA thêm chỉ mục vào bảng đơn hàng. Câu SQL và ý nghĩa kết quả của ứng dụng không đổi. Đây là độc lập dữ liệu loại nào? Điều gì vẫn cần kiểm tra?

**Câu 2.** Nhóm phát triển chuyển `customer_name` từ bảng đơn sang bảng khách hàng, nhưng view cung cấp `customer_name` như trước. Đây minh họa loại độc lập dữ liệu nào?

**Câu 3.** Vì sao thêm cột vào bảng có thể làm hỏng chương trình dùng `SELECT *` hoặc dựa vào thứ tự cột, dù bảng chưa bị xóa?

**Câu 4.** Hệ thống thay “mỗi đơn có một khách hàng” thành “mỗi đơn có nhiều người cùng mua”. Có chắc giữ nguyên một trường `customer_name` mà vẫn bảo toàn ý nghĩa không? Vì sao?

**Câu 5.** Trong giai đoạn chuyển dữ liệu từ `orders_raw` sang `orders` và `customers`, hãy nêu ít nhất ba điều cần xác minh trước khi gỡ bỏ cấu trúc cũ.

### Đáp án gợi ý

1. **Độc lập vật lý**: giữ giao diện logic khi đổi đường truy cập. Vẫn phải kiểm tra tốc độ, kế hoạch thực thi, chi phí ghi, dung lượng, thời gian bảo trì.
2. **Độc lập logic**: thiết kế quan hệ đã đổi trong khi giao diện đọc của ứng dụng vẫn giữ tên, kiểu và ý nghĩa trường.
3. Vì bên gọi có thể vô tình phụ thuộc vào số lượng/thứ tự cột hoặc ánh xạ theo vị trí; thêm cột làm hợp đồng ngầm đó thay đổi.
4. **Không chắc.** Cần xác định người mua đại diện, danh sách người mua hoặc quy tắc tổng hợp mới. Nếu nghiệp vụ mới khác nghĩa cũ, không thể giả vờ rằng một trường cũ vẫn mô tả đầy đủ cùng một khái niệm.
5. Ví dụ: mọi đơn có khách hàng hợp lệ; không mất hoặc nhân đôi đơn; giá trị tiền không đổi; khóa và ràng buộc đúng; chức năng ghi/đọc vận hành đúng; đồng bộ phát sinh mới; phân quyền; phương án khôi phục.

## Ghi nhớ

- **Ba mức lược đồ:** ngoài (cách nhìn của bên sử dụng) → khái niệm (cấu trúc logic) → trong (cách tổ chức và truy cập vật lý).
- **Độc lập vật lý:** thay đổi lưu trữ hoặc đường truy cập mà không cần thay đổi cấu trúc logic và giao diện ứng dụng.
- **Độc lập logic:** thay đổi mô hình logic trong khi bảo vệ được giao diện ngoài đã cam kết.
- **View, API, hợp đồng dữ liệu và kiểm thử tương thích** là các công cụ hỗ trợ; không có công cụ nào tự bảo đảm mọi thay đổi đều an toàn.
- Mục tiêu thực tế là **giảm mức độ phụ thuộc giữa các lớp** để có thể cải tiến thiết kế và vận hành dữ liệu trong khi ứng dụng vẫn hoạt động đúng.
