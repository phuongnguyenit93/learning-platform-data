# Vì sao thứ tự hàng không được bảo đảm khi chưa yêu cầu sắp xếp

Giả sử ứng dụng lưu sáu đơn hàng. Hôm nay, câu lệnh `SELECT * FROM orders` trả về các đơn theo thứ tự mã tăng dần; ngày mai, sau khi thêm chỉ mục hoặc nâng cấp cơ sở dữ liệu, cùng câu lệnh lại trả về thứ tự khác. **Cả hai kết quả có thể đều đúng**: vì câu truy vấn chưa yêu cầu sắp xếp.

Đây là một nguyên tắc quan trọng của **mô hình quan hệ**: **thứ tự hàng không phải thuộc tính của một quan hệ**. Trong SQL, nếu muốn kết quả hiển thị theo ngày, số tiền hay mã định danh, người viết truy vấn phải chỉ định `ORDER BY` một cách rõ ràng.

Bài học thuộc chương **Mô hình quan hệ** trong mô-đun **DATABASE_FUNDAMENTALS**. Hiểu quy tắc này giúp tránh lỗi khi viết SQL cơ bản, xây dựng trang danh sách và phân trang, giải thích tác động của chỉ mục, cũng như phân biệt **kết quả truy vấn** với **cách DBMS lưu trữ hoặc thực thi truy vấn**.

## 1. “Thứ tự hàng” có thể chỉ ba việc khác nhau

Trong thảo luận về cơ sở dữ liệu, từ “thứ tự” thường gây nhầm lẫn vì nó có ít nhất ba nghĩa:

| Khía cạnh | Câu hỏi | Ví dụ | Có bảo đảm từ `SELECT` không sắp xếp? |
| --- | --- | --- | --- |
| **Thứ tự logic của quan hệ** | Bản thân quan hệ có hàng thứ nhất, hàng thứ hai không? | Tập các đơn hàng của một cửa hàng. | **Không**; mô hình quan hệ không định nghĩa vị trí hàng. |
| **Thứ tự lưu trữ hoặc truy cập vật lý** | DBMS đặt và đọc bản ghi thế nào? | Trang dữ liệu, cấu trúc chỉ mục, thứ tự quét, các luồng song song. | **Không**; đó là chi tiết triển khai có thể thay đổi. |
| **Thứ tự kết quả được yêu cầu** | Ứng dụng muốn hiển thị hàng nào trước? | Đơn mới nhất trước, rồi mã đơn giảm dần khi trùng ngày. | **Có**, khi `ORDER BY` mô tả đầy đủ thứ tự mong muốn. |

Ví dụ, không cần biết đơn 101 được lưu trong trang đĩa nào để hiểu câu “đơn 101 thuộc khách hàng 7”. Vị trí vật lý có thể thay đổi, còn ý nghĩa của hàng vẫn vậy.

**Điểm cần nhớ:** “hàng được thêm đầu tiên”, “hàng được tìm thấy đầu tiên” và “hàng được hiển thị đầu tiên” là ba khái niệm riêng. Muốn xác định thứ tự hiển thị phải diễn đạt thành **điều kiện sắp xếp trong truy vấn**.

## 2. Vì sao quan hệ không có hàng đầu tiên hoặc cuối cùng?

Trong lý thuyết mô hình quan hệ, một **quan hệ (relation)** được biểu diễn bằng **tập hợp các bộ (tuples)** trên những thuộc tính xác định. Theo cách hiểu tập hợp, các bộ không có vị trí thứ nhất, thứ hai hoặc thứ ba.

Chẳng hạn, hai cách trình bày sau mô tả **cùng một quan hệ** nếu các bộ và giá trị thuộc tính không đổi:

| order_id | status |
| ---: | --- |
| 101 | paid |
| 102 | pending |
| 103 | paid |

| order_id | status |
| ---: | --- |
| 103 | paid |
| 101 | paid |
| 102 | pending |

Không có bản nào “đúng hơn” về mặt nội dung quan hệ. Việc bảng trong tài liệu hoặc trên giao diện có thể vẽ các hàng từ trên xuống dưới **không biến vị trí hiển thị thành một thuộc tính của dữ liệu**.

### 2.1. Mô hình quan hệ và SQL có hoàn toàn giống nhau không?

Không hoàn toàn. Mô hình quan hệ lý thuyết dùng **tập hợp** các bộ nên không có các bộ giống hệt nhau trong cùng một quan hệ. SQL thường xử lý kết quả truy vấn theo **đa tập (bag/multiset)**: nhiều hàng kết quả có thể giống nhau nếu không dùng `DISTINCT` hoặc ràng buộc thích hợp.

Ví dụ:

```sql
SELECT status
FROM orders;
```

Nếu nhiều đơn đều có `status = 'paid'`, kết quả có thể chứa nhiều dòng `paid`. Nhưng **có trùng dòng** không đồng nghĩa với **có thứ tự dòng**. SQL có thể giữ các giá trị lặp lại mà vẫn không cam kết trình tự trả về khi thiếu `ORDER BY`.

### 2.2. Muốn lưu thứ tự nghiệp vụ thì phải lưu dữ liệu biểu thị thứ tự

Giả sử một bài học gồm các bước bắt buộc theo trình tự. Thứ tự này phải được ghi thành thuộc tính, ví dụ:

```text
lesson_steps
-----------
lesson_id | step_no | description
55        | 1       | Mở tài liệu
55        | 2       | Thực hiện bài tập
55        | 3       | Nộp kết quả
```

Ứng dụng truy vấn bằng `ORDER BY step_no ASC`. Bản thân việc chèn bước 1 trước bước 2 **không phải cơ chế đáng tin cậy** để giữ thứ tự.

Nếu nhiều bước có thể cùng số thứ tự, cần quyết định rõ liệu điều đó hợp lệ, có cần một ràng buộc `UNIQUE (lesson_id, step_no)`, hay phải thêm tiêu chí phân xử khi hiển thị.

## 3. Ví dụ xuyên suốt: bảng đơn hàng

Để phân tích cụ thể, giả sử có bảng `orders` sau. Cú pháp SQL minh họa phù hợp với nhiều DBMS quan hệ phổ biến; các chi tiết như kiểu ngày, cú pháp phân trang và sắp xếp `NULL` có thể khác giữa sản phẩm.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO orders (order_id, customer_id, placed_at, amount, status)
VALUES
    (103, 7, '2026-12-01 09:00:00', 250000.00, 'paid'),
    (101, 3, '2026-12-01 09:00:00', 120000.00, 'paid'),
    (106, 7, '2026-12-02 10:15:00',      0.00, 'cancelled'),
    (105, 5, '2026-12-02 10:15:00', 300000.00, 'paid'),
    (104, 4, '2026-12-02 10:15:00', 180000.00, 'paid'),
    (102, 3, '2026-12-01 09:45:00',  90000.00, 'pending');
```

Lưu ý:

- `order_id` là khóa chính, **duy nhất** trong bảng, nhưng không có quy tắc SQL chung rằng `SELECT` mặc định sắp theo khóa chính.
- `placed_at` là thời điểm đặt hàng, có thể **trùng nhau** giữa các đơn.
- Thứ tự viết các hàng trong lệnh `INSERT` chỉ phục vụ ví dụ, **không xác lập thứ tự hiển thị vĩnh viễn**.
- `status` có nhiều đơn trùng giá trị `paid`.

Xét truy vấn:

```sql
SELECT order_id, placed_at, amount
FROM orders;
```

Ta biết **những hàng nào** đủ điều kiện để được trả về: cả sáu đơn trong bảng. Nhưng **không được suy ra** hàng đầu tiên là `101`, `103` hay `106`. DBMS có thể trả về thứ tự nào đó và lặp lại thứ tự ấy nhiều lần; đó vẫn chỉ là **kết quả quan sát được**, không phải **cam kết ngôn ngữ SQL**.

## 4. Vì sao cùng một truy vấn có thể trả về thứ tự khác?

DBMS không nhất thiết đọc dữ liệu bằng một cách duy nhất. Nó có thể thay đổi **kế hoạch thực thi (execution plan)** theo kích thước bảng, thống kê dữ liệu, bộ nhớ, chỉ mục hoặc tải hệ thống.

Ví dụ, cùng một truy vấn có thể được thực hiện bằng:

- **Quét bảng (table/heap scan):** đọc các trang dữ liệu theo cơ chế của hệ quản trị.
- **Quét chỉ mục (index scan):** truy xuất theo cấu trúc chỉ mục rồi lấy hàng tương ứng.
- **Thực thi song song (parallel execution):** nhiều tác vụ trả kết quả rồi DBMS kết hợp các luồng; thời điểm các luồng hoàn thành có thể khác.
- **Phép nối hoặc tổng hợp:** DBMS có thể dùng hash join, merge join, hash aggregation, sort aggregation và những phương án khác.

```mermaid
flowchart TD
    Q["SELECT từ orders, không ORDER BY"] --> P{"Kế hoạch thực thi được chọn"}
    P --> A["Quét bảng"]
    P --> B["Quét chỉ mục"]
    P --> C["Đọc hoặc kết hợp luồng song song"]
    A --> R["Các hàng đủ điều kiện"]
    B --> R
    C --> R
    R --> U["Kết quả: không có cam kết thứ tự"]
    S["SELECT ... ORDER BY placed_at DESC, order_id DESC"] --> O["DBMS tạo thứ tự theo khóa yêu cầu"]
    O --> T["Kết quả có thứ tự xác định theo tiêu chí"]
```

Vì vậy những thay đổi sau **đều có thể** ảnh hưởng đến thứ tự quan sát được khi chưa `ORDER BY`:

1. Thêm, xóa hoặc cập nhật bản ghi.
2. Tạo hay xóa chỉ mục, thay đổi thống kê và tối ưu truy vấn.
3. Tổ chức lại dữ liệu vật lý, phân vùng, bảo trì bảng hoặc chuyển sang máy chủ khác.
4. Bật/tắt cơ chế song song, thay đổi cấu hình và lượng dữ liệu.
5. Chuyển phiên bản DBMS hoặc thay đổi cách bộ tối ưu chọn kế hoạch.

Thực tế, với một bảng nhỏ và một kế hoạch ổn định, kết quả **thường trông như đã sắp xếp**. Hiện tượng ấy dễ khiến lập trình viên dựa vào một quy luật mà DBMS không hề hứa sẽ giữ.

### Chỉ mục không phải cam kết thứ tự kết quả

Ngay cả khi `order_id` là `PRIMARY KEY` và DBMS lưu dữ liệu theo một cấu trúc có thứ tự theo khóa, câu:

```sql
SELECT order_id
FROM orders;
```

vẫn **không diễn đạt yêu cầu hiển thị mã đơn tăng dần**. Nếu cần điều đó, phải viết:

```sql
SELECT order_id
FROM orders
ORDER BY order_id ASC;
```

Chỉ mục có thể giúp DBMS **thực hiện `ORDER BY` hiệu quả hơn**, nhưng không thay thế điều kiện `ORDER BY`. Không nên suy diễn rằng chỉ mục hoặc cách lưu vật lý sẽ khiến kết quả mặc định luôn được sắp.

## 5. Dùng ORDER BY để định nghĩa thứ tự kết quả

`ORDER BY` nêu rõ các **biểu thức sắp xếp** và hướng sắp:

- `ASC`: tăng dần, thường là mặc định nếu không viết hướng.
- `DESC`: giảm dần.
- Nhiều biểu thức: sắp theo biểu thức thứ nhất; khi bằng nhau thì xét biểu thức tiếp theo.

Ví dụ, hiển thị đơn có **thời điểm đặt mới hơn trước**:

```sql
SELECT order_id, placed_at, amount, status
FROM orders
ORDER BY placed_at DESC;
```

Câu lệnh bảo đảm hàng có `placed_at` mới hơn đứng trước hàng có `placed_at` cũ hơn. **Nhưng ba đơn 104, 105 và 106 có cùng thời điểm** `2026-12-02 10:15:00`, nên thứ tự tương đối giữa ba đơn này **chưa được xác định**.

Muốn có thứ tự đầy đủ, bổ sung khóa phân xử duy nhất:

```sql
SELECT order_id, placed_at, amount, status
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

Với dữ liệu ví dụ, thứ tự kết quả là:

| Vị trí | order_id | placed_at |
| ---: | ---: | --- |
| 1 | 106 | 2026-12-02 10:15:00 |
| 2 | 105 | 2026-12-02 10:15:00 |
| 3 | 104 | 2026-12-02 10:15:00 |
| 4 | 102 | 2026-12-01 09:45:00 |
| 5 | 103 | 2026-12-01 09:00:00 |
| 6 | 101 | 2026-12-01 09:00:00 |

Các hàng có thời điểm bằng nhau được phân xử theo `order_id DESC`. Vì `order_id` là khóa chính nên không có hai đơn trong bảng dùng cùng cặp giá trị `(placed_at, order_id)`. Với **cùng trạng thái dữ liệu và cùng quy tắc so sánh**, thứ tự được xác định hoàn toàn.

**`ORDER BY` không di chuyển hoặc viết lại các bản ghi để “sắp xếp lại bảng”**. Nó đặt điều kiện lên **thứ tự đầu ra của truy vấn**. DBMS có thể dùng thao tác sắp xếp riêng hoặc khai thác chỉ mục đã có để tạo kết quả.

### 5.1. Sắp xếp nhiều cột không có nghĩa mỗi cột được sắp độc lập

```sql
SELECT order_id, status, amount
FROM orders
ORDER BY status ASC, amount DESC, order_id ASC;
```

DBMS trước hết nhóm thứ tự theo `status` (dựa trên quy tắc so sánh văn bản), sau đó với những hàng cùng `status` mới xét `amount` giảm dần; nếu vẫn bằng nhau thì xét `order_id` tăng dần. Không phải toàn bộ bảng cùng lúc vừa được sắp theo `status` vừa được sắp toàn cục theo `amount`.

Nếu mục tiêu là “ưu tiên trạng thái `paid` đứng đầu”, có thể diễn đạt rõ quy tắc nghiệp vụ:

```sql
SELECT order_id, status, placed_at
FROM orders
ORDER BY
    CASE WHEN status = 'paid' THEN 0 ELSE 1 END ASC,
    placed_at DESC,
    order_id DESC;
```

Với quy tắc này, các đơn `paid` đứng trước những trạng thái khác, bất kể giá trị chữ cái của trạng thái.

## 6. Sắp theo ngày, chữ, số và NULL cần lưu ý gì?

Thứ tự được quyết định không chỉ bởi hướng `ASC`/`DESC` mà còn bởi **kiểu dữ liệu và quy tắc so sánh**.

### 6.1. Ngày giờ và múi giờ

Nếu cần “đơn mới nhất”, hãy dùng cột biểu thị **thời điểm nghiệp vụ thật sự**, ví dụ `placed_at`. Không nên suy ra mã lớn hơn đồng nghĩa với đơn đặt muộn hơn; mã có thể được phân bổ trước, nhập từ nguồn khác hoặc tạo qua nhiều hệ thống.

Với dữ liệu thời gian, cần hiểu cột lưu **thời điểm tuyệt đối**, **ngày giờ địa phương** hay chỉ là **chuỗi văn bản**, và ứng dụng chuẩn hóa múi giờ ra sao. Ví dụ trên dùng `TIMESTAMP` để minh họa; cách xử lý múi giờ cụ thể khác nhau giữa các DBMS và kiểu cột.

### 6.2. Sắp văn bản và collation

`ORDER BY full_name ASC` không nhất thiết giống thứ tự từ điển mà người dùng mong đợi trong mọi ngôn ngữ. Thứ tự chữ hoa/chữ thường, dấu tiếng Việt và ký tự đặc biệt phụ thuộc **collation/quy tắc đối chiếu** và cấu hình DBMS.

Nếu nghiệp vụ cần thứ tự tên nhất quán, hãy xác định rõ collation cần dùng, chuẩn hóa dữ liệu nếu phù hợp và kiểm tra trên hệ quản trị đích. Để phân xử khi nhiều tên so sánh bằng nhau, thêm một khóa định danh:

```sql
SELECT customer_id, full_name
FROM customers
ORDER BY full_name ASC, customer_id ASC;
```

Đây là **ví dụ truy vấn giả định** nếu hệ thống có bảng `customers` với hai cột ấy; bảng `customers` không được tạo trong dữ liệu mẫu ở phần 3.

### 6.3. NULL không được sắp giống nhau ở mọi DBMS

Với cột cho phép `NULL`, vị trí các giá trị `NULL` trong `ASC`/`DESC` **khác nhau tùy DBMS**. Một số sản phẩm hỗ trợ cú pháp `NULLS FIRST` hoặc `NULLS LAST`; không nên mặc định cú pháp đó dùng được ở tất cả các hệ.

Nếu cần đưa đơn **chưa có ngày giao** xuống cuối danh sách, có thể dùng biểu thức `CASE` theo cú pháp SQL thông dụng:

```sql
SELECT order_id, delivered_at
FROM deliveries
ORDER BY
    CASE WHEN delivered_at IS NULL THEN 1 ELSE 0 END ASC,
    delivered_at ASC,
    order_id ASC;
```

`deliveries` ở đây là **bảng giả định** gồm `order_id` và `delivered_at`; ví dụ nhằm thể hiện quy tắc đưa `NULL` xuống cuối. Những hàng có ngày giao bằng nhau được phân xử tiếp bằng `order_id`. Hãy xác định điều kiện `NULL` mang ý nghĩa gì với nghiệp vụ: “chưa giao”, “chưa ghi nhận” và “không áp dụng” có thể cần phân biệt rõ trong lược đồ.

## 7. Những thao tác dễ bị hiểu nhầm là tự sắp xếp

Không có yêu cầu `ORDER BY` ở truy vấn ngoài cùng, các thao tác sau **không bảo đảm thứ tự đầu ra**:

| Thành phần | Nó thực sự làm gì? | Suy luận sai cần tránh |
| --- | --- | --- |
| `WHERE` | Lọc hàng theo điều kiện. | “Lọc xong sẽ giữ thứ tự đã thấy ở bảng.” |
| `JOIN` | Kết hợp hàng từ các nguồn theo điều kiện. | “Hàng được trả theo thứ tự bảng bên trái.” |
| `GROUP BY` | Gom nhóm để tính toán hoặc chọn biểu thức theo nhóm. | “Các nhóm sẽ được sắp theo cột `GROUP BY`.” |
| `DISTINCT` | Loại bỏ các hàng kết quả trùng theo biểu thức được chọn. | “Vì loại trùng nên kết quả tự tăng dần.” |
| `UNION` | Kết hợp và loại bản ghi trùng theo quy tắc tập hợp. | “Kết quả giữ thứ tự của từng truy vấn thành phần.” |
| `UNION ALL` | Kết hợp các kết quả và giữ những hàng trùng. | “Nhánh đầu luôn đứng trước nhánh sau.” |
| `PRIMARY KEY` / chỉ mục | Giúp định danh và/hoặc truy xuất dữ liệu. | “Khi đọc không sắp sẽ mặc định theo khóa.” |
| View hoặc CTE | Đóng gói một biểu thức truy vấn hoặc một phần truy vấn. | “Bên trong có sắp là bên ngoài luôn có sắp.” |

### 7.1. GROUP BY không đồng nghĩa với ORDER BY

Truy vấn:

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

đếm số đơn của mỗi khách, nhưng không yêu cầu danh sách khách tăng hay giảm theo `customer_id`. Muốn hiển thị người có nhiều đơn nhất:

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id
ORDER BY total_orders DESC, customer_id ASC;
```

Với dữ liệu mẫu, khách 3 và 7 đều có hai đơn; `customer_id ASC` xác định thứ tự giữa họ.

### 7.2. DISTINCT cũng không phải phép sắp xếp

```sql
SELECT DISTINCT status
FROM orders;
```

trả về các trạng thái khác nhau như `paid`, `pending`, `cancelled`, nhưng thứ tự các trạng thái không được cam kết.

```sql
SELECT DISTINCT status
FROM orders
ORDER BY status ASC;
```

mới thêm yêu cầu sắp trạng thái theo quy tắc so sánh văn bản của hệ quản trị.

### 7.3. ORDER BY bên trong truy vấn con không thay thế ORDER BY bên ngoài

Giả sử muốn **chọn ba đơn mới nhất** nhưng **hiển thị ba đơn ấy từ cũ tới mới**:

```sql
SELECT order_id, placed_at
FROM (
    SELECT order_id, placed_at
    FROM orders
    ORDER BY placed_at DESC, order_id DESC
    LIMIT 3
) AS newest
ORDER BY placed_at ASC, order_id ASC;
```

`ORDER BY` trong truy vấn con kết hợp với `LIMIT 3` giúp xác định **ba đơn được chọn**: 106, 105, 104. `ORDER BY` ngoài cùng quyết định **thứ tự hiển thị**: 104, 105, 106.

Cú pháp `LIMIT` ở đây dùng trong một số DBMS như PostgreSQL, MySQL và SQLite; hệ khác có thể dùng `FETCH FIRST`, `OFFSET … FETCH` hoặc `TOP`. Không nên dựa vào một `ORDER BY` nằm trong subquery, view hay CTE như lời cam kết thứ tự của **truy vấn ngoài cùng**.

### 7.4. ORDER BY trong hàm cửa sổ không sắp toàn bộ kết quả

Truy vấn:

```sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY placed_at DESC, order_id DESC
    ) AS row_num
FROM orders;
```

`ORDER BY` trong `OVER (...)` quyết định cách đánh số hàng **bên trong từng nhóm khách hàng**, nhưng không yêu cầu thứ tự trả về của **toàn bộ kết quả**. Nếu cần trình bày theo khách và số thứ tự:

```sql
SELECT
    order_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY placed_at DESC, order_id DESC
    ) AS row_num
FROM orders
ORDER BY customer_id ASC, row_num ASC;
```

## 8. LIMIT, OFFSET và lỗi “lấy N hàng đầu”

Khi viết:

```sql
SELECT order_id, placed_at
FROM orders
LIMIT 3;
```

ứng dụng chỉ yêu cầu **tối đa ba hàng**, chưa nói **ba hàng nào**. Nếu DBMS thay kế hoạch quét, tập ba hàng đầu ra có thể khác. Đây là lỗi nghiêm trọng nếu màn hình gắn nhãn “ba đơn mới nhất”.

Cách viết rõ yêu cầu:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

Với dữ liệu mẫu, truy vấn trả về `106`, `105`, `104` theo thứ tự đó.

### 8.1. ORDER BY chưa phân xử đồng hạng vẫn có thể làm LIMIT thiếu ổn định

Giả sử ứng dụng viết:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC
LIMIT 2;
```

Cả ba đơn 104, 105, 106 đều có cùng `placed_at`. Do đó, DBMS có quyền trả về **bất kỳ hai trong ba đơn đồng hạng**, miễn chúng thuộc nhóm có thời điểm mới nhất.

Nếu việc hiển thị ổn định quan trọng, dùng `ORDER BY placed_at DESC, order_id DESC` để có một khóa phân xử duy nhất. Như vậy `LIMIT 2` chọn 106 và 105 trong ví dụ.

### 8.2. OFFSET cần thứ tự rõ ràng

Ví dụ trang đầu có hai đơn:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 2 OFFSET 0;
```

Trang hai:

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC
LIMIT 2 OFFSET 2;
```

Nếu dữ liệu **không thay đổi giữa hai truy vấn**, trang một là 106, 105; trang hai là 104, 102. Bỏ `ORDER BY` khiến hai trang không có trật tự chia hàng được định nghĩa, nên dễ bị lặp hoặc thiếu bản ghi khi truy vấn.

**Có `ORDER BY` đầy đủ vẫn chưa bảo đảm phân trang luôn giống nhau qua nhiều thời điểm.** Nếu đơn mới được thêm vào giữa hai lần lấy trang, các vị trí theo `OFFSET` có thể dịch chuyển. Vì vậy, còn phải xét **dữ liệu thay đổi giữa hai lần đọc**, không chỉ việc sắp xếp.

## 9. Phân trang bằng con trỏ: dùng khóa sắp xếp làm điểm tiếp tục

Với một danh sách lớn được sắp theo `placed_at DESC, order_id DESC`, ứng dụng có thể ghi nhớ **cặp giá trị cuối của trang trước** và lấy các bản ghi đứng sau cặp đó. Cách này thường gọi là **keyset pagination** hoặc **cursor pagination**.

Ví dụ, sau trang đầu của danh sách đơn `paid`, ứng dụng lưu:

```text
last_placed_at = '2026-12-02 10:15:00'
last_order_id  = 104
```

Trang tiếp theo:

```sql
SELECT order_id, placed_at, amount
FROM orders
WHERE status = 'paid'
  AND (
      placed_at < :last_placed_at
      OR (
          placed_at = :last_placed_at
          AND order_id < :last_order_id
      )
  )
ORDER BY placed_at DESC, order_id DESC
LIMIT 2;
```

Trong ví dụ, `:last_placed_at` và `:last_order_id` là **tham số giả định** do ứng dụng truyền an toàn vào truy vấn; cú pháp tham số thực tế phụ thuộc thư viện và DBMS. Với các đơn `paid`, trang đầu lấy 105, 104; trang sau sẽ lấy 103, 101.

Điều kiện dùng dấu `<` vì **cả hai khóa đang sắp giảm dần**. Nếu đổi hướng sắp, có `NULL` hoặc biểu thức sắp xếp khác, phải thiết kế lại điều kiện tương ứng.

| Cách phân trang | Ưu điểm thường gặp | Điểm cần lưu ý |
| --- | --- | --- |
| `LIMIT … OFFSET` với `ORDER BY` đầy đủ | Dễ yêu cầu trang số N, cú pháp quen thuộc. | Offset lớn có thể tốn chi phí; bản ghi chèn/xóa làm dịch vị trí. |
| Keyset theo bộ khóa sắp xếp duy nhất | Tiếp tục từ vị trí trước; thường hiệu quả khi có chỉ mục phù hợp. | Khó “nhảy ngay đến trang N”; cần giữ cursor và thiết kế điều kiện đúng. |

Keyset giúp tránh nhiều lỗi **dịch vị trí do chèn/xóa trước con trỏ**, nhưng **không tự bảo đảm ảnh chụp dữ liệu bất biến**: nếu bản ghi bị đổi `placed_at`, đổi `status` hoặc xóa giữa các lần đọc, kết quả có thể khác. Muốn danh sách chính xác theo **cùng một thời điểm**, cần xem xét snapshot, giao dịch với mức cô lập phù hợp hoặc một cơ chế chốt tập dữ liệu theo nghiệp vụ.

## 10. Hiệu năng: ORDER BY có thể đòi hỏi tài nguyên, nhưng bỏ nó không phải giải pháp đúng

Sắp xếp một tập lớn có thể yêu cầu CPU, bộ nhớ và cả vùng lưu tạm. Khi chỉ cần vài hàng đầu, DBMS có thể dùng chiến lược **top-N** hoặc tận dụng chỉ mục tương ứng thay vì sắp toàn bộ dữ liệu; lựa chọn cụ thể do bộ tối ưu quyết định.

Ví dụ truy vấn lặp lại:

```sql
SELECT order_id, placed_at, amount
FROM orders
WHERE status = 'paid'
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Về nguyên tắc, chỉ mục hỗ trợ lọc và sắp theo `status`, `placed_at`, `order_id` có thể giúp truy vấn này:

```sql
CREATE INDEX idx_orders_status_placed_id
ON orders (status, placed_at DESC, order_id DESC);
```

Nhưng cần **đo bằng kế hoạch thực thi và dữ liệu thực tế** trước khi kết luận chỉ mục đem lại lợi ích: các DBMS khác nhau về hỗ trợ hướng chỉ mục, cách tối ưu sắp xếp và khả năng tận dụng chỉ mục. Chỉ mục cũng chiếm dung lượng và làm tăng chi phí ghi/cập nhật.

Nếu truy vấn chậm, nên xem:

1. Có thể lọc đúng những hàng cần dùng trước khi sắp không?
2. Có thật sự cần trả hàng nghìn bản ghi một lúc hay có thể phân trang?
3. Biểu thức sắp xếp và các điều kiện lọc có khớp chỉ mục sẵn có không?
4. Có nhiều hàng đồng hạng cần khóa phân xử duy nhất không?
5. Kế hoạch thực thi có sắp trên vùng dữ liệu quá lớn hoặc phải dùng dung lượng tạm không?

**Không nên xóa `ORDER BY` chỉ vì kết quả “trông vẫn đúng”.** Khi giao diện hoặc thuật toán cần thứ tự, `ORDER BY` là một phần của **tính đúng đắn**, không chỉ là chi tiết hiển thị.

## 11. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chèn trước thì khi `SELECT` sẽ đọc trước.” | Thứ tự chèn không phải cam kết thứ tự kết quả. |
| “Có `PRIMARY KEY` nên bảng mặc định sắp theo khóa chính.” | Khóa chính định danh và bảo đảm tính duy nhất; muốn sắp phải viết `ORDER BY`. |
| “DBMS luôn trả hàng ngẫu nhiên nếu thiếu `ORDER BY`.” | Không nhất thiết ngẫu nhiên; thứ tự chỉ **không được cam kết** và có thể trông ổn định trong thời gian dài. |
| “`GROUP BY` hoặc `DISTINCT` sẽ tự sắp.” | Hai thao tác này quyết định nhóm/giá trị trùng, không quy định thứ tự trình bày. |
| “`ORDER BY placed_at` đủ để mọi hàng luôn giữ nguyên vị trí.” | Hàng trùng `placed_at` có thể đổi chỗ; thêm khóa phân xử duy nhất. |
| “`LIMIT 10` nghĩa là mười bản ghi đầu tiên được chèn.” | Không có “đầu tiên” theo nghĩa nghiệp vụ nếu không có khóa thứ tự rõ ràng. |
| “View hoặc CTE đã `ORDER BY` thì câu truy vấn ngoài không cần sắp.” | Thứ tự kết quả cuối cùng cần được yêu cầu ở truy vấn ngoài cùng. |
| “`ROW_NUMBER() OVER (ORDER BY ...)` tự sắp hàng đầu ra.” | Nó xác định thứ tự đánh số trong cửa sổ; đầu ra vẫn cần `ORDER BY` ngoài. |
| “Có `ORDER BY` rồi thì trang 2 không thể bị lặp bản ghi.” | Thứ tự phải phân xử đồng hạng; dữ liệu thay đổi giữa các lần lấy trang vẫn có thể gây lặp/thiếu. |
| “Chỉ mục sắp xếp giúp bỏ `ORDER BY` an toàn.” | Chỉ mục là công cụ thực thi, không thay thế hợp đồng sắp xếp của SQL. |

## 12. Bài tập vận dụng có lời giải

### Bài 1 — Nhận diện bảo đảm

Với bảng `orders` ở phần 3, hãy đánh giá:

```sql
SELECT order_id
FROM orders
WHERE status = 'paid';
```

Hỏi: nếu kết quả hiện là `101, 103, 104, 105` thì có thể nói DBMS **luôn** trả `order_id` tăng dần không?

**Đáp án:** Không. Truy vấn chỉ chọn các đơn `paid`, chưa yêu cầu sắp xếp. Muốn bảo đảm tăng dần, phải thêm `ORDER BY order_id ASC`.

### Bài 2 — Tìm khóa phân xử

Yêu cầu: **Hiển thị đơn mới nhất trước; khi hai đơn có cùng thời điểm thì đơn có mã lớn hơn đứng trước.**

**Đáp án:**

```sql
SELECT order_id, placed_at
FROM orders
ORDER BY placed_at DESC, order_id DESC;
```

Cặp `(placed_at, order_id)` phân xử đầy đủ vì `order_id` duy nhất trong bảng.

### Bài 3 — LIMIT không xác định hàng nào

Hãy chỉ ra vấn đề của:

```sql
SELECT order_id, amount
FROM orders
LIMIT 2;
```

**Đáp án:** Không xác định được hai hàng nào sẽ được chọn. Nếu mục tiêu là hai đơn có tiền lớn nhất, dùng:

```sql
SELECT order_id, amount
FROM orders
ORDER BY amount DESC, order_id DESC
LIMIT 2;
```

Trong dữ liệu mẫu, trả `105` (300.000) và `103` (250.000). Nếu yêu cầu chỉ tính đơn `paid`, cần thêm `WHERE status = 'paid'`.

### Bài 4 — GROUP BY có tự xếp theo mã khách hàng không?

```sql
SELECT customer_id, COUNT(*) AS total_orders
FROM orders
GROUP BY customer_id;
```

**Đáp án:** Không. Muốn nhóm có nhiều đơn nhất đứng trước và phân xử khách có cùng số đơn theo ID tăng dần, thêm:

```sql
ORDER BY total_orders DESC, customer_id ASC;
```

### Bài 5 — Giải thích kết quả đổi sau khi thêm chỉ mục

Một báo cáo đang dùng `SELECT * FROM orders`. Sau khi đội vận hành thêm chỉ mục, các dòng xuất hiện theo thứ tự khác. Đây có nhất thiết là lỗi DBMS không?

**Đáp án:** Không. Khi chưa có `ORDER BY`, thứ tự đầu ra không được bảo đảm. Chỉ mục có thể làm bộ tối ưu thay đổi đường truy cập. Giải pháp là xác định thứ tự nghiệp vụ cần thiết và diễn đạt rõ trong truy vấn.

### Bài 6 — Chọn cách phân trang

Ứng dụng hiển thị lịch sử đơn hàng rất dài theo thứ tự `placed_at DESC, order_id DESC`. Mỗi lần chỉ cần trang tiếp theo, không cần nhảy thẳng tới trang 1000. Chọn `OFFSET` lớn hay keyset?

**Gợi ý đáp án:** Keyset là lựa chọn đáng cân nhắc khi có chỉ mục phù hợp: lưu cặp `(placed_at, order_id)` cuối trang trước rồi truy vấn các hàng đứng sau cặp đó. Cần xử lý trường hợp dữ liệu và khóa sắp xếp thay đổi giữa các lần đọc.

### Bài 7 — Thứ tự do cửa sổ và thứ tự hiển thị

Truy vấn dùng `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY placed_at DESC)`. Hỏi: đầu ra có tự sắp theo `customer_id` tăng dần không?

**Đáp án:** Không. `ORDER BY` trong hàm cửa sổ chỉ ảnh hưởng cách đánh số trong từng phân vùng; phải có `ORDER BY customer_id ASC, ...` ở cuối câu truy vấn để sắp đầu ra. Nên thêm `order_id` làm khóa phân xử trong cửa sổ nếu thời điểm có thể trùng.

## Ghi nhớ

**Mô hình quan hệ không coi thứ tự hàng là dữ liệu.** SQL không có `ORDER BY` có thể trả **đúng tập hoặc đa tập hàng** mà vẫn trả chúng theo bất kỳ thứ tự nào phù hợp với kế hoạch thực thi. Vì thế, một lần chạy có vẻ đúng không tạo thành bảo đảm cho lần chạy sau.

Khi thứ tự quan trọng, hãy **viết `ORDER BY` ở truy vấn cuối**, chọn đúng thuộc tính nghiệp vụ, xác định quy tắc cho giá trị trùng nhau (thường bằng khóa duy nhất), rồi áp dụng `LIMIT` hoặc phân trang trên thứ tự đó. Nếu dữ liệu thay đổi giữa các lần truy vấn, hãy xem xét thêm tính nhất quán và cơ chế snapshot, vì **thứ tự xác định và trạng thái dữ liệu ổn định là hai yêu cầu khác nhau**.
