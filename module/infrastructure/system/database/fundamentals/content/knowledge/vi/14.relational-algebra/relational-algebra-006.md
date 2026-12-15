# Phép nối theo điều kiện và nối bằng

> **Chương:** Đại số quan hệ  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục cùng các nguyên tắc chọn, kết nối và vận hành kho dữ liệu.

## 1. Tại sao cần phép nối?

Trong một cơ sở dữ liệu bán hàng, tên khách hàng được lưu ở bảng `customers`, còn thông tin từng đơn nằm ở bảng `sales_orders`. Tổ chức như vậy giúp tránh phải chép lại tên và thông tin khách hàng vào mọi đơn hàng. Tuy nhiên, khi hiển thị danh sách đơn hàng kèm tên người đặt, ta cần **ghép các bộ từ hai quan hệ dựa trên một điều kiện**.

Câu hỏi đặt ra không chỉ là “lấy hai bảng đặt cạnh nhau”. Ta phải xác định:

- Những cặp hàng nào thực sự liên quan?
- Điều kiện ghép có nhất thiết là **bằng nhau** không?
- Một hàng bên trái có thể khớp với nhiều hàng bên phải không?
- Nếu không có hàng khớp thì kết quả thế nào?
- Với giá trị `NULL`, điều kiện so sánh được đánh giá ra sao?
- Kết quả đại số quan hệ và truy vấn SQL có cùng ngữ nghĩa về bản ghi trùng hay không?

Hai phép nối quan trọng trong chương này là:

1. **Phép nối theo điều kiện**, thường gọi là **theta join** hay **θ-join**, ký hiệu \(R\bowtie_{\theta}S\): chỉ giữ các cặp bộ của hai quan hệ thỏa điều kiện \(\theta\).
2. **Phép nối bằng**, thường gọi là **equijoin**: trường hợp đặc biệt của phép nối theo điều kiện, khi điều kiện ghép là **phép bằng**, hoặc kết hợp nhiều phép bằng giữa các thuộc tính.

Trong SQL, hai kiểu nối thường được viết bằng `INNER JOIN ... ON ...`; điều quyết định chúng thuộc trường hợp nào là **biểu thức trong `ON`**.

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phát biểu đúng định nghĩa của theta join và equijoin trong đại số quan hệ.
2. Biến biểu thức phép nối thành **tích Descartes cộng phép chọn** và suy luận số bộ kết quả.
3. Đọc, viết ký hiệu \(R\bowtie_{\theta}S\), giải thích điều kiện dùng `=`, `<`, `>` và các phép so sánh khác.
4. Viết `INNER JOIN ... ON ...` để nối bằng, nối không bằng và nối theo điều kiện kết hợp.
5. Phân biệt equijoin, natural join, `JOIN ... USING`, tích Descartes và outer join.
6. Dự đoán kết quả khi có nhiều bộ khớp, không có bộ khớp hoặc chứa `NULL`.
7. Hiểu quan hệ giữa khóa chính, khóa ngoại, điều kiện nối, cardinality và hiệu năng truy vấn.
8. Nhận diện những lỗi phổ biến, kiểm tra truy vấn và hoàn thành bài tập bằng dữ liệu có thể tự chạy trên PostgreSQL.

## 2. Nhắc lại quan hệ, bộ và các phép toán nền tảng

Trong mô hình quan hệ:

- **Quan hệ (relation)** là một tập các bộ (*tuple*) có cùng cấu trúc thuộc tính.
- **Bộ** tương ứng gần đúng với một hàng trong cách nhìn bảng.
- **Thuộc tính (attribute)** tương ứng gần đúng với một cột.
- **Lược đồ quan hệ** quy định tên và miền của các thuộc tính.
- **Bậc (degree/arity)** là số thuộc tính của một quan hệ.
- **Cardinality của quan hệ** là số bộ trong quan hệ.

Đại số quan hệ dùng các phép toán trên quan hệ để tạo ra quan hệ kết quả. Ba phép toán đặc biệt hữu ích để hiểu JOIN:

| Phép toán | Ký hiệu | Tác dụng |
|---|---|---|
| Tích Descartes | \(R\times S\) | Ghép **mọi** bộ của \(R\) với **mọi** bộ của \(S\) |
| Phép chọn | \(\sigma_{\theta}(R)\) | Giữ các bộ của \(R\) thỏa điều kiện \(\theta\) |
| Phép chiếu | \(\pi_{A,B}(R)\) | Chỉ lấy những thuộc tính cần thiết; theo đại số tập hợp, loại bộ trùng |

Ví dụ có \(3\) khách hàng và \(4\) đơn hàng thì \(R\times S\) có \(3\times4=12\) cặp bộ trước khi lọc. Hầu hết các cặp **không có quan hệ nghiệp vụ** vì đơn hàng không thuộc khách hàng tương ứng.

Phép nối theo điều kiện giúp **kết hợp** bước ghép và bước lọc thành một biểu thức:

\[
R\bowtie_{\theta}S
\;=\;\sigma_{\theta}(R\times S).
\]

Đẳng thức này là định nghĩa khái niệm của theta join trong đại số quan hệ cổ điển. **Không có nghĩa** hệ quản trị SQL buộc phải tạo vật lý toàn bộ \(R\times S\) rồi mới lọc. Bộ tối ưu truy vấn thường chọn thuật toán thực hiện hiệu quả hơn.

### 2.1. Tên thuộc tính trùng nhau cần phân biệt rõ

Nếu hai quan hệ đều có thuộc tính `customer_id`, khi ghép phải chỉ rõ thuộc tính của phía nào đang được dùng. Trong đại số quan hệ có thể dùng phép đổi tên \(\rho\); trong SQL thường đặt **bí danh bảng** như `c` và `o`:

```sql
SELECT c.customer_id, o.customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o;
```

Hai cột đó cùng tên logic nhưng thuộc **hai nguồn khác nhau**. Khi viết biểu thức nối, ta sẽ dùng \(\text{c.customer\_id}=\text{o.customer\_id}\), không viết một dấu bằng mơ hồ giữa các cột chưa được phân biệt.

## 3. Bộ dữ liệu mẫu xuyên suốt

Các lệnh trong bài sử dụng **PostgreSQL**. Cú pháp JOIN cơ bản có trên nhiều DBMS, nhưng cú pháp tạo bảng, kiểu, `RETURNING`, hàm và cách tối ưu có thể khác.

### 3.1. Bảng khách hàng

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL
);

INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi');
```

Dữ liệu:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

### 3.2. Bảng đơn hàng

```sql
CREATE TABLE sales_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELED'))
);

INSERT INTO sales_orders
    (order_id, customer_id, total_amount, status)
VALUES
    (101, 1, 120000.00, 'PAID'),
    (102, 1, 220000.00, 'DRAFT'),
    (103, 2,  60000.00, 'PAID'),
    (104, 2, 150000.00, 'PAID');
```

Dữ liệu:

| order_id | customer_id | total_amount | status |
|---:|---:|---:|---|
| 101 | 1 | 120.000 | PAID |
| 102 | 1 | 220.000 | DRAFT |
| 103 | 2 | 60.000 | PAID |
| 104 | 2 | 150.000 | PAID |

Ở đây **An có hai đơn**, **Bình có hai đơn**, **Chi chưa có đơn**. Cột `sales_orders.customer_id` là khóa ngoại trỏ về `customers.customer_id` và có `NOT NULL`, nên mỗi đơn hàng hiện có phải thuộc một khách hàng hợp lệ.

### 3.3. Bảng các mức chiết khấu

Ta thêm một quan hệ dùng để minh họa điều kiện nối **không bằng**. Mỗi mức áp dụng cho khoảng tiền nửa mở \([\text{min\_amount},\text{max\_amount})\):

```sql
CREATE TABLE discount_tiers (
    tier_id INTEGER PRIMARY KEY,
    min_amount NUMERIC(12, 2) NOT NULL,
    max_amount NUMERIC(12, 2) NOT NULL,
    discount_pct NUMERIC(5, 2) NOT NULL,
    CHECK (min_amount >= 0),
    CHECK (max_amount > min_amount),
    CHECK (discount_pct BETWEEN 0 AND 100)
);

INSERT INTO discount_tiers
    (tier_id, min_amount, max_amount, discount_pct)
VALUES
    (1,      0.00, 100000.00,  0.00),
    (2, 100000.00, 200000.00,  5.00),
    (3, 200000.00, 500000.00, 10.00);
```

| tier_id | min_amount | max_amount (không tính cận trên) | discount_pct |
|---:|---:|---:|---:|
| 1 | 0 | 100.000 | 0 |
| 2 | 100.000 | 200.000 | 5 |
| 3 | 200.000 | 500.000 | 10 |

**Giả định:** ba khoảng trên không chồng lấn. `CHECK (max_amount > min_amount)` chỉ kiểm tra **một hàng**, chưa bảo vệ các khoảng của **hai hàng khác nhau** không bị chồng lấn hoặc không bị hở. Bài này chỉ dùng dữ liệu mẫu hợp lệ; phần sau sẽ nói rõ rủi ro khi điều kiện nối khớp nhiều mức.

## 4. Phép nối theo điều kiện (theta join) là gì?

Cho hai quan hệ \(R\) và \(S\) cùng một điều kiện \(\theta\) được xác định trên các thuộc tính của chúng, **phép nối theo điều kiện** là:

\[
R\bowtie_{\theta}S
=\{\,r\mathbin{\|}s\mid r\in R,\;s\in S,\;\theta(r,s)\text{ đúng}\,\}.
\]

Ở đây \(r\mathbin{\|}s\) biểu diễn phép ghép các thành phần thuộc tính của hai bộ, có đổi tên khi cần để không nhầm cột. Điều kiện \(\theta\) có thể là:

- Một phép bằng: \(R.a=S.b\).
- Một phép bất đẳng thức: \(R.a<S.b\), \(R.a>S.b\), \(R.a\ne S.b\).
- Một điều kiện kết hợp bằng `AND`/`OR` trong cách biểu diễn mở rộng.
- Một điều kiện nhiều thuộc tính, ví dụ \(R.a=S.b\land R.c<S.d\).

Trong định nghĩa theta join cơ bản, người ta thường dùng \(\theta\) làm **toán tử so sánh** thuộc tập \(\{=,\ne,<,\le,>,\ge\}\). Trong thực hành SQL, điều kiện trong `ON` có thể là một **biểu thức logic phức hợp**, miễn được DBMS hỗ trợ.

### 4.1. Tên gọi “theta” không có nghĩa luôn dùng dấu khác

“Phép nối theo điều kiện” là **họ phép nối rộng**. **Nối bằng là một trường hợp riêng của nối theo điều kiện**, không phải phép toán đứng tách biệt hoàn toàn.

Phân loại:

```text
Phép nối theo điều kiện (theta join)
├── Nối bằng (equijoin): c.customer_id = o.customer_id
├── Nối không bằng (non-equi join): o.amount >= t.min_amount ...
└── Nối hỗn hợp: a.id = b.id AND a.time < b.time
```

Không nên diễn giải “theta join chỉ là nối dùng `<` hoặc `>`”. Nếu biểu thức dùng `=` thì nó vẫn thuộc theta join, đồng thời được gọi cụ thể hơn là **equijoin**.

### 4.2. Kết quả là các cặp thỏa điều kiện

Với dữ liệu mẫu, xét:

\[
\text{CUSTOMERS}
\bowtie_{\text{c.customer\_id}=\text{o.customer\_id}}
\text{SALES\_ORDERS}.
\]

Ta có 12 cặp bộ có thể tạo ra từ tích Descartes, nhưng chỉ bốn cặp thỏa dấu bằng:

| customer_id ở customers | customer_name | order_id | customer_id ở sales_orders |
|---:|---|---:|---:|
| 1 | An | 101 | 1 |
| 1 | An | 102 | 1 |
| 2 | Bình | 103 | 2 |
| 2 | Bình | 104 | 2 |

Không có cặp chứa Chi vì hiện không có đơn nào mang `customer_id = 3`.

### 4.3. Một theta join có thể có 0, 1 hoặc nhiều kết quả cho một bộ

Với một bộ \(r\in R\), điều kiện \(\theta\) có thể khớp:

- Không bộ nào của \(S\).
- Đúng một bộ của \(S\).
- Nhiều bộ của \(S\).

Nhìn vào bảng dữ liệu, An khớp hai đơn; Bình khớp hai đơn; Chi không khớp. Quy tắc nối **không tự ép mọi khách hàng chỉ xuất hiện một lần**.

## 5. Phép nối bằng (equijoin)

**Equijoin** là theta join mà điều kiện khớp các thuộc tính của hai quan hệ thông qua **dấu bằng**:

\[
R\bowtie_{R.a=S.b}S.
\]

Nó cũng có thể dùng một phép hội nhiều điều kiện bằng:

\[
R\bowtie_{R.a=S.b\;\land\;R.c=S.d}S.
\]

Nối bằng rất phổ biến vì hệ cơ sở dữ liệu quan hệ thường mô hình hóa liên kết bằng **khóa chính/khóa ngoại** hoặc các thuộc tính có cùng miền nghiệp vụ.

### 5.1. Viết equijoin bằng SQL

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.total_amount
FROM customers AS c
INNER JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_id | customer_name | order_id | total_amount |
|---:|---|---:|---:|
| 1 | An | 101 | 120.000 |
| 1 | An | 102 | 220.000 |
| 2 | Bình | 103 | 60.000 |
| 2 | Bình | 104 | 150.000 |

**Chú ý:** `INNER JOIN` chỉ giữ những cặp mà điều kiện `ON` **đúng**. Chi không có đơn khớp nên không xuất hiện. Muốn giữ cả những khách hàng chưa đặt hàng, phải xem xét `LEFT JOIN` — một cơ chế nối ngoài, không phải equijoin thuần túy theo kết quả nội nối.

### 5.2. Equijoin không tự loại bỏ cột khóa trùng

Trong kết quả logic của \(R\bowtie_{R.a=S.b}S\), ta có thể giữ **cả thuộc tính \(R.a\) và \(S.b\)**, dù các giá trị bằng nhau ở mỗi cặp được chọn.

SQL minh họa:

```sql
SELECT
    c.customer_id AS customer_id_from_customers,
    o.customer_id AS customer_id_from_orders,
    o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Kết quả có **hai cột mã khách hàng**, cùng giá trị ở mỗi hàng nhưng thuộc hai bảng nguồn. **Không nhầm equijoin với natural join**: natural join có ngữ nghĩa tự xác định các cột trùng tên và đưa ra biểu diễn khác của cột nối trong kết quả.

Trong thực hành, nên chọn rõ các cột cần trả về bằng `SELECT ...` thay vì mặc định `SELECT *` trên nhiều bảng có tên cột trùng.

### 5.3. Điều kiện bằng không nhất thiết dùng PK/FK

Ví dụ nối hai bảng theo `country_code`, `department_code` hay một mã phiên bản cũng là equijoin nếu dùng `=`. Nhưng **dấu bằng không bảo đảm tính một–một**: nếu mỗi bên đều có nhiều hàng cùng mã, một hàng bên trái có thể khớp nhiều hàng bên phải.

Ràng buộc `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` và cách phân bố dữ liệu mới cho phép suy luận chắc chắn về số hàng khớp.

## 6. Từ tích Descartes và phép chọn đến phép nối bằng

Biểu thức equijoin:

\[
C\bowtie_{\text{C.customer\_id}=\text{O.customer\_id}}O
\]

có thể viết thành:

\[
\sigma_{\text{C.customer\_id}=\text{O.customer\_id}}(C\times O),
\]

với \(C\) và \(O\) là hai quan hệ đã được đặt tên/đổi tên thuộc tính cho rõ ràng.

### 6.1. Tích Descartes tạo 12 cặp

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o
ORDER BY c.customer_id, o.order_id;
```

Ba khách hàng nhân với bốn đơn hàng tạo **12 hàng**, không phân biệt đơn thuộc khách hàng nào. Đó là kết quả của tích Descartes.

### 6.2. Phép chọn chỉ giữ cặp hợp lệ

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
CROSS JOIN sales_orders AS o
WHERE c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả có **4 hàng**, giống equijoin ở mục 5. Viết bằng `JOIN ... ON ...` trực tiếp thường **rõ ý định hơn**:

```sql
SELECT
    c.customer_id AS c_id,
    o.order_id,
    o.customer_id AS o_customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

Với **INNER JOIN**, điều kiện `ON` và một điều kiện lọc `WHERE` tương ứng thường có thể được biến đổi tương đương về ngữ nghĩa. Nhưng **đừng áp dụng vô điều kiện cho OUTER JOIN**, nơi vị trí đặt điều kiện có thể thay đổi những hàng được giữ lại.

### 6.3. Phép chiếu giúp chọn thuộc tính cần dùng

Nếu chỉ cần tên khách hàng và số đơn:

\[
\pi_{\text{customer\_name},\text{order\_id}}
\left(
C\bowtie_{\text{C.customer\_id}=\text{O.customer\_id}}O
\right).
\]

SQL:

```sql
SELECT c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

Kết quả là `(An,101)`, `(An,102)`, `(Bình,103)`, `(Bình,104)`. Ta đã tách ba chức năng: **ghép nguồn, lọc cặp khớp, chọn thuộc tính đầu ra**.

## 7. Theta join không bằng: ghép đơn hàng với khoảng chiết khấu

Không phải mọi quan hệ đều nối bằng một khóa. Ta muốn gán **mức chiết khấu** theo tổng tiền đơn hàng.

Mỗi mức được định nghĩa bằng đoạn nửa mở:

\[
\text{min\_amount}\le\text{total\_amount}<\text{max\_amount}.
\]

Ta thực hiện theta join với **hai điều kiện bất đẳng thức**:

```sql
SELECT
    o.order_id,
    o.total_amount,
    t.tier_id,
    t.discount_pct
FROM sales_orders AS o
JOIN discount_tiers AS t
    ON o.total_amount >= t.min_amount
   AND o.total_amount <  t.max_amount
ORDER BY o.order_id;
```

Kết quả:

| order_id | total_amount | tier_id | discount_pct |
|---:|---:|---:|---:|
| 101 | 120.000 | 2 | 5 |
| 102 | 220.000 | 3 | 10 |
| 103 | 60.000 | 1 | 0 |
| 104 | 150.000 | 2 | 5 |

Đây là phép nối theo điều kiện vì mỗi đơn được ghép với dòng trong `discount_tiers` khi **giá trị nằm trong khoảng**. Không tồn tại một cặp khóa cần bằng nhau giữa hai bảng trong điều kiện nối này.

### 7.1. Vì sao dùng khoảng nửa mở?

Giả sử hai mức gặp nhau ở 100.000:

- Mức 1 áp dụng \(0\le x<100000\).
- Mức 2 áp dụng \(100000\le x<200000\).

Khi đơn có số tiền **đúng 100.000**, nó khớp **chỉ mức 2**.

Nếu viết:

```sql
ON o.total_amount BETWEEN t.min_amount AND t.max_amount
```

thì `BETWEEN` bao gồm **cả hai đầu** trong SQL. Với các đoạn liên tiếp `[0,100000]` và `[100000,200000]`, đơn 100.000 sẽ khớp **hai mức**. Đây là lỗi ở **điều kiện biên**, không phải lỗi trình tối ưu SQL.

### 7.2. Kiểm soát khoảng chồng lấn và khoảng hở

Nếu bảng `discount_tiers` có hai khoảng giao nhau, **một đơn hàng có thể khớp nhiều mức**. Nếu có khoảng không được bao phủ, một đơn có thể **không khớp mức nào** và biến mất khỏi `INNER JOIN`.

Một quy tắc dữ liệu như “mỗi số tiền hợp lệ phải khớp đúng một mức” cần được bảo vệ qua thiết kế cấu trúc khoảng, ràng buộc/phương án quản trị phù hợp và kiểm thử. `CHECK (max_amount > min_amount)` chỉ bảo vệ thứ tự hai cận **trong một hàng**, không loại được giao nhau giữa các hàng.

Đây là ví dụ thực tế cho thấy **theta join có thể ghép dựa trên miền giá trị**, chứ không chỉ khóa.

### 7.3. Cần phân biệt tra mức với áp dụng chính sách giá

Một chương trình chiết khấu thực tế còn có thể phụ thuộc mã khách hàng, trạng thái đơn, thời gian, loại sản phẩm hoặc ưu tiên giữa các chương trình. Theta join đơn thuần chỉ tìm **những hàng thỏa điều kiện**, không tự giải quyết chính sách “nếu có hai chương trình thì chọn mức ưu tiên cao nhất”. Quy tắc ưu tiên cần được ghi và thực hiện rõ ràng.

## 8. Theta join với điều kiện nhỏ hơn, lớn hơn và khác

Ta có thể nối một quan hệ với **chính nó** khi cần so sánh các bộ trong cùng tập dữ liệu. Phải dùng hai bí danh để biểu diễn hai vai trò.

### 8.1. Tìm các cặp đơn hàng theo thứ tự tổng tiền

```sql
SELECT
    a.order_id AS lower_order_id,
    a.total_amount AS lower_amount,
    b.order_id AS higher_order_id,
    b.total_amount AS higher_amount
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.total_amount < b.total_amount
ORDER BY a.total_amount, b.total_amount;
```

Vì bốn đơn hàng có bốn giá trị tiền khác nhau (60.000, 120.000, 150.000, 220.000), mỗi cặp hai đơn khác nhau sẽ xuất hiện **một lần theo chiều thấp → cao**. Có \(4\times 3/2=6\) cặp:

| lower_order_id | higher_order_id |
|---:|---:|
| 103 | 101 |
| 103 | 104 |
| 103 | 102 |
| 101 | 104 |
| 101 | 102 |
| 104 | 102 |

Không có cặp `(101,101)` vì một giá trị không nhỏ hơn chính nó; cũng không có cặp đảo ngược như `(101,103)` nếu số tiền 101 lớn hơn 103.

Đây là **self theta join** với điều kiện `<`.

### 8.2. Ghép thêm điều kiện bằng

Nếu chỉ muốn so sánh **hai đơn của cùng một khách hàng**, thêm điều kiện bằng mã khách:

```sql
SELECT
    a.customer_id,
    a.order_id AS cheaper_order_id,
    b.order_id AS more_expensive_order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.customer_id = b.customer_id
   AND a.total_amount < b.total_amount
ORDER BY a.customer_id, a.order_id;
```

Kết quả:

| customer_id | cheaper_order_id | more_expensive_order_id |
|---:|---:|---:|
| 1 | 101 | 102 |
| 2 | 103 | 104 |

Điều kiện chứa **một phép bằng** và **một phép nhỏ hơn**; có thể gọi là **theta join với điều kiện kết hợp**, thay vì dùng tên equijoin thuần túy.

### 8.3. Dấu khác `<>` có thể tạo rất nhiều cặp

```sql
SELECT a.order_id, b.order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.order_id <> b.order_id;
```

Với bốn ID phân biệt, truy vấn tạo \(4\times3=12\) cặp **có thứ tự**: cặp A–B và B–A đều xuất hiện, chỉ loại A–A. Khi mục tiêu là lấy mỗi cặp **không có thứ tự**, có thể dùng `a.order_id < b.order_id` nếu ID có thứ tự phù hợp.

Trong các phép nối không bằng, phải chủ động suy luận **số cặp có thể bùng nổ**. Một điều kiện đúng về cú pháp vẫn có thể tạo quá nhiều hàng so với mục đích ban đầu.

## 9. Phép nối bằng trên nhiều thuộc tính

Không phải liên kết nào cũng dựa trên **một cột**. Với một khóa hợp thành, phải nối bằng **đầy đủ các thành phần có ý nghĩa**.

Giả sử bảng `course_offerings` định danh mỗi đợt lớp bằng `(course_code, semester_code)` và bảng `registrations` ghi học viên đăng ký đúng đợt. Điều kiện nối cần:

\[
O\bowtie_{
    O.course\_code=R.course\_code\;\land\;
    O.semester\_code=R.semester\_code
}R.
\]

Ví dụ SQL minh họa độc lập với dữ liệu bán hàng:

```sql
-- Giả sử đã có hai bảng:
-- course_offerings(course_code, semester_code, title)
-- registrations(learner_id, course_code, semester_code)

SELECT
    r.learner_id,
    o.title,
    o.semester_code
FROM registrations AS r
JOIN course_offerings AS o
    ON r.course_code = o.course_code
   AND r.semester_code = o.semester_code;
```

Cả hai điều kiện đều là dấu bằng, nên đây là **equijoin nhiều thuộc tính**.

Nếu chỉ nối theo `course_code` mà bỏ `semester_code`, một đăng ký của học kỳ A có thể khớp luôn lớp học kỳ B và tạo kết quả sai. **Khóa nghiệp vụ cần được hiểu đầy đủ** trước khi viết điều kiện JOIN.

### 9.1. Quy tắc nhận diện các cột cần nối

Hãy tìm trong ERD, schema hoặc từ điển dữ liệu:

- Khóa chính/khóa ứng viên của bảng được tham chiếu.
- Khóa ngoại ở bảng con, kể cả FK hợp thành.
- Phạm vi định danh: toàn hệ thống, một tổ chức, một kỳ, một đợt.
- Có mã nào chỉ là nhãn hiển thị, có thể bị thay đổi hoặc tái sử dụng?

**Đừng nối chỉ vì hai cột có tên giống nhau.** Hai cột `code` có thể mang hai miền và ý nghĩa hoàn toàn khác. Ngược lại, hai cột tên khác nhau vẫn có thể tham gia cùng một equijoin nếu chúng đại diện cùng khóa logic.

## 10. Equijoin, natural join và `JOIN ... USING`

Ba cách viết có thể cho các hàng khớp giống nhau trong một tình huống cụ thể, nhưng **quy tắc chọn cột và cấu trúc kết quả không đồng nhất**.

### 10.1. Equijoin tường minh bằng `ON`

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
  ON c.customer_id = o.customer_id;
```

Người viết SQL **chủ động chọn** điều kiện bằng và các cột đầu ra. Nếu dùng `SELECT *`, hai cột `customer_id` của hai bảng có thể cùng xuất hiện.

### 10.2. `JOIN ... USING`

Khi hai bảng có cột nối **cùng tên**, SQL hỗ trợ:

```sql
SELECT customer_id, customer_name, order_id
FROM customers
JOIN sales_orders USING (customer_id);
```

`USING (customer_id)` tương ứng nối bằng hai cột `customer_id`. Trong danh sách cột của `SELECT *`, cột nối dùng `USING` xuất hiện **một lần**, khác với `SELECT *` của `JOIN ... ON` tường minh.

`USING` hữu ích khi tên cột thống nhất, nhưng không dùng được để viết điều kiện như `o.total_amount >= t.min_amount` chỉ từ một tên cột.

### 10.3. `NATURAL JOIN` tự chọn các cột trùng tên

```sql
SELECT customer_id, customer_name, order_id
FROM customers
NATURAL JOIN sales_orders;
```

Với schema mẫu, `customer_id` là tên cột chung giữa hai bảng, nên kết quả khớp tương tự `JOIN ... USING (customer_id)`.

Nhưng nếu sau này thêm cột `status` cùng tên vào **cả hai bảng**, natural join có thể tự nối thêm theo `status`, làm thay đổi kết quả mà người viết truy vấn không chủ ý. Nếu không có cột chung, natural join có thể trở thành dạng ghép không có điều kiện bằng tương ứng, có khả năng tạo tích Descartes theo ngữ nghĩa của sản phẩm.

**Khuyến nghị cho bài thực hành và ứng dụng quan trọng:** dùng `JOIN ... ON ...` với điều kiện rõ ràng khi muốn kiểm soát đầy đủ, đặc biệt khi lược đồ còn thay đổi. `NATURAL JOIN` là một khái niệm cần hiểu nhưng không nên dùng chỉ vì SQL ngắn hơn.

### 10.4. Bảng so sánh

| Phép nối/cú pháp | Chọn điều kiện ghép | Xử lý cột trùng |
|---|---|---|
| Theta join \(R\bowtie_\theta S\) | Điều kiện \(\theta\) bất kỳ trong phạm vi cho phép | Có thể giữ cả hai tập thuộc tính |
| Equijoin \(R\bowtie_{R.a=S.b}S\) | Điều kiện bằng tường minh | Không mặc nhiên bỏ thuộc tính nối lặp |
| `INNER JOIN ... ON ...` | Do lập trình viên chỉ rõ, có thể là bằng/không bằng | Theo danh sách `SELECT` |
| `JOIN ... USING (col)` | Bằng trên các cột được đặt tên chung | Cột `USING` xuất hiện một lần trong `SELECT *` |
| `NATURAL JOIN` | Bằng trên **tất cả cột trùng tên** | Mỗi cột chung xuất hiện một lần trong kết quả `SELECT *` |

## 11. Phân biệt INNER JOIN và OUTER JOIN

**Theta join/equijoin cổ điển** như các mục trước chỉ tạo cặp bộ thỏa điều kiện — tương ứng với ý tưởng **inner join**.

SQL còn có **outer join** để giữ những hàng không tìm được cặp khớp:

- `LEFT JOIN`: giữ mọi hàng phía trái.
- `RIGHT JOIN`: giữ mọi hàng phía phải.
- `FULL OUTER JOIN`: giữ hàng không khớp ở cả hai phía (DBMS phải hỗ trợ).

Các hàng không khớp được bổ sung cột `NULL` ở phía còn lại theo quy tắc của outer join.

### 11.1. INNER JOIN: Chi biến mất

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
INNER JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id;
```

Kết quả có **4 dòng của An và Bình**, không có Chi.

### 11.2. LEFT JOIN: Chi vẫn xuất hiện

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id, o.order_id NULLS LAST;
```

Kết quả:

| customer_id | customer_name | order_id |
|---:|---|---:|
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Bình | 103 |
| 2 | Bình | 104 |
| 3 | Chi | `NULL` |

Dòng của Chi được giữ dù điều kiện không khớp đơn nào. `NULL` ở `order_id` là giá trị **đệm do outer join**, không có nghĩa tồn tại một đơn hàng thật mang ID NULL.

### 11.3. Cùng điều kiện bằng nhưng loại JOIN khác nhau

`INNER JOIN ... ON c.customer_id = o.customer_id` và `LEFT JOIN ... ON c.customer_id = o.customer_id` đều dùng **phép so sánh bằng** khi xác định cặp khớp, nhưng **ngữ nghĩa kết quả khác nhau**. Khi học equijoin, cần phân biệt:

1. **Biểu thức ghép** — bằng hay không bằng.
2. **Loại nối** — chỉ giữ cặp khớp (inner) hay còn bảo toàn hàng không khớp (outer).

## 12. Vị trí `ON` và `WHERE` ảnh hưởng kết quả OUTER JOIN

Đây là một trong những lỗi SQL phổ biến nhất khi chuyển từ điều kiện đại số quan hệ sang truy vấn thực tế.

### 12.1. Lọc đơn đã thanh toán trong `WHERE`

```sql
SELECT c.customer_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Kết quả:

| customer_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Bình | 103 | PAID |
| Bình | 104 | PAID |

Chi có một hàng được tạo bởi LEFT JOIN với `o.status = NULL`, nhưng `WHERE o.status = 'PAID'` trả **UNKNOWN** và loại hàng đó. Đơn 102 (DRAFT) cũng bị loại vì điều kiện sai.

### 12.2. Đặt điều kiện trạng thái trong `ON`

```sql
SELECT c.customer_name, o.order_id, o.status
FROM customers AS c
LEFT JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
   AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id NULLS LAST;
```

Kết quả:

| customer_name | order_id | status |
|---|---:|---|
| An | 101 | PAID |
| Bình | 103 | PAID |
| Bình | 104 | PAID |
| Chi | `NULL` | `NULL` |

Ở đây `ON` quyết định những đơn nào có thể ghép, còn `LEFT JOIN` **vẫn bảo toàn khách hàng chưa ghép**. Nếu có một khách hàng chỉ có đơn DRAFT, người đó cũng sẽ xuất hiện một hàng với cột đơn hàng NULL.

**Quy tắc cần nhớ:** với `INNER JOIN`, chuyển một điều kiện thích hợp giữa `ON` và `WHERE` thường giữ nguyên các bộ kết quả; với `OUTER JOIN`, nó có thể thay đổi đáng kể số hàng và ý nghĩa truy vấn.

## 13. `NULL` và logic ba giá trị trong điều kiện nối

Trong SQL, phép so sánh thông thường với `NULL` không tạo kết quả TRUE hoặc FALSE rõ ràng mà thường tạo **UNKNOWN**:

| Biểu thức | Giá trị logic |
|---|---|
| `1 = 1` | TRUE |
| `1 = 2` | FALSE |
| `NULL = 1` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 1` | UNKNOWN |
| `NULL < 100` | UNKNOWN |

Với `INNER JOIN ... ON ...`, chỉ những cặp có biểu thức `ON` là **TRUE** mới khớp. `FALSE` và `UNKNOWN` đều không khớp.

### 13.1. Hai giá trị thiếu không tự ghép bằng nhau

Giả sử hai quan hệ có một cột mã nhóm nullable. Với điều kiện:

```sql
ON a.group_code = b.group_code
```

hai hàng đều có `group_code = NULL` **không được xem là khớp bằng nhau**. `NULL = NULL` cho UNKNOWN, không phải TRUE.

Đừng sửa bằng cách tự biến mọi `NULL` thành cùng một mã giả như `'UNKNOWN'` nếu điều đó khiến các hàng thiếu giá trị bị ghép sai về nghiệp vụ.

### 13.2. So sánh nhận biết NULL khi nghiệp vụ thật sự yêu cầu

PostgreSQL hỗ trợ:

```sql
SELECT
    (NULL::INTEGER = NULL::INTEGER) AS ordinary_equality,
    (NULL::INTEGER IS NOT DISTINCT FROM NULL::INTEGER)
        AS null_safe_equality;
```

Kết quả logic là `NULL/UNKNOWN` cho biểu thức thứ nhất và `TRUE` cho biểu thức thứ hai.

Trong truy vấn nối có thể viết:

```sql
-- Chỉ minh họa khi nghiệp vụ muốn coi hai giá trị NULL là tương đương.
SELECT a.id, b.id
FROM sample_a AS a
JOIN sample_b AS b
    ON a.optional_code IS NOT DISTINCT FROM b.optional_code;
```

Đây là ví dụ **giả định** hai bảng `sample_a`, `sample_b` đã tồn tại, không phải lệnh chạy trên dataset khách hàng–đơn hàng. Điều kiện nhận biết NULL có thể khiến **mọi hàng thiếu mã của phía này ghép với mọi hàng thiếu mã của phía kia**. Chỉ dùng khi đó là ngữ nghĩa thật sự mong muốn.

Hỗ trợ cú pháp so sánh nhận biết NULL khác nhau giữa DBMS (chẳng hạn MySQL có toán tử `<=>`); cần đối chiếu phiên bản đang dùng.

### 13.3. Không dùng `= NULL` để tìm giá trị thiếu

```sql
-- Sai ý nghĩa nếu mục đích là tìm đơn không có khách:
WHERE customer_id = NULL

-- Đúng để kiểm tra thiếu giá trị:
WHERE customer_id IS NULL
```

Trong bảng `sales_orders` mẫu, `customer_id` còn được khai báo `NOT NULL` nên không có hàng thiếu mã khách hàng qua đường ghi hợp lệ. Nhưng trong các quan hệ khác có khóa ngoại nullable, nguyên tắc này cực kỳ quan trọng.

## 14. Khóa, quan hệ 1:N và số bộ sau JOIN

Phép nối không tự bảo đảm một–một hay một–nhiều. Ta phải dựa vào **khóa và các ràng buộc** của dữ liệu.

Với mẫu:

- `customers.customer_id` là `PRIMARY KEY`: mỗi mã khách chỉ xuất hiện một lần ở khách hàng.
- `sales_orders.customer_id` là `FOREIGN KEY NOT NULL`: mỗi đơn tham chiếu một khách hàng có thật.
- Một khách hàng có thể được nhiều đơn tham chiếu: đây là quan hệ **1:N**.

Khi nối:

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id;
```

mỗi đơn sẽ khớp **đúng một khách hàng** vì FK hợp lệ tham chiếu PK duy nhất, và cột FK không NULL. Không có điều kiện lọc khác, kết quả có **4 bộ**, bằng số đơn hàng hiện có.

Tuy nhiên, chiều ngược lại không có bảo đảm “mỗi khách hàng có một đơn”: Chi có 0, An có 2, Bình có 2.

### 14.1. Cận trên thô của theta join

Với hai quan hệ hữu hạn có \(m\) và \(n\) bộ:

\[
0\le\left|R\bowtie_{\theta}S\right|\le m\cdot n
\]

với ngữ nghĩa tập hợp và phép ghép phân biệt đầy đủ các thuộc tính nguồn. Nếu \(\theta\) là điều kiện không bao giờ đúng, kết quả 0; nếu mọi cặp đều thỏa, kết quả có thể là \(m\cdot n\).

Trong ví dụ, \(m=3\), \(n=4\), cận trên là 12, và equijoin theo khóa khách cho kết quả 4.

### 14.2. Điều kiện không đảm bảo duy nhất có thể làm nổ số hàng

Giả sử một bảng chiến dịch khuyến mãi có nhiều bản ghi cùng `country_code`, còn khách hàng cũng nhiều người cùng quốc gia. Nếu JOIN chỉ dựa vào mã quốc gia, một khách hàng có thể khớp nhiều chiến dịch.

Nếu bảng A có 100 người với mã `VN`, bảng B có 10 chiến dịch mã `VN`, thì riêng nhóm `VN` có thể tạo **100 × 10 = 1.000 cặp**. Đó không phải lỗi SQL mà là hệ quả điều kiện nối.

Cần kiểm tra liệu nghiệp vụ mong muốn **tất cả chiến dịch phù hợp**, hay **một chiến dịch theo thời điểm/ưu tiên**, rồi viết đủ điều kiện.

### 14.3. Phép nối nhiều bảng có thể khuếch đại phép đếm

Giả sử:

- Một khách hàng có 2 đơn.
- Mỗi đơn có 3 dòng hàng.
- Mỗi đơn còn có 2 bản ghi thanh toán/nhật ký.

Nếu nối đồng thời `customers` → `sales_orders` → `order_items` → `payment_events`, mỗi dòng hàng có thể bị nhân bởi số sự kiện thanh toán. Phép `SUM(order_items.amount)` khi đó có nguy cơ **đếm lặp**.

Nếu mục tiêu là tổng tiền theo khách, nên tổng hợp ở đúng grain **mỗi đơn** hoặc **mỗi khách** trước khi nối thêm một quan hệ 1:N khác.

## 15. Đại số tập hợp và SQL với các hàng trùng

Đại số quan hệ cổ điển thường dùng **tập hợp**: một bộ không xuất hiện hai lần trong cùng quan hệ. SQL thực tế thường vận hành theo **đa tập (*bag/multiset*)** trừ khi yêu cầu loại trùng bằng `DISTINCT` hoặc có ràng buộc phù hợp.

### 15.1. Một khách hàng có thể xuất hiện nhiều lần sau JOIN

```sql
SELECT c.customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id;
```

Kết quả SQL:

```text
customer_id
-----------
1
1
2
2
```

Vì An và Bình mỗi người có hai đơn, chọn chỉ cột `customer_id` không tự loại những hàng có giá trị giống nhau.

### 15.2. Muốn mỗi khách hàng xuất hiện một lần thì dùng DISTINCT

```sql
SELECT DISTINCT c.customer_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
ORDER BY c.customer_id;
```

Kết quả:

```text
customer_id
-----------
1
2
```

Phép chiếu \(\pi_{\text{customer\_id}}\) của đại số quan hệ theo ngữ nghĩa tập hợp gần với `SELECT DISTINCT` hơn là `SELECT` thông thường.

Nhưng **đừng vội thêm DISTINCT để che giấu lỗi JOIN**. Nếu truy vấn đáng lẽ chỉ trả một hàng cho mỗi đơn mà tạo nhiều hàng vì thiếu điều kiện nối, DISTINCT có thể che khuất nguyên nhân trong khi vẫn tính sai số tiền và làm tốn tài nguyên.

### 15.3. Đếm số khách đã đặt hàng

Có thể dùng `COUNT(DISTINCT c.customer_id)` sau JOIN hoặc chọn những khách hàng tồn tại ít nhất một đơn bằng `EXISTS`:

```sql
SELECT COUNT(*) AS customers_with_orders
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Kết quả là **2**. `EXISTS` diễn đạt câu hỏi “có ít nhất một hàng khớp” và không tạo nhiều hàng khách hàng cho một người có nhiều đơn. Đây là **semi-join về mặt ý tưởng**; bản thân EXISTS không phải equijoin tạo ra cột của bảng bên phải.

## 16. Những dạng JOIN dễ nhầm với theta join

### 16.1. CROSS JOIN

`CROSS JOIN` tạo tích Descartes **không có điều kiện nối**. Với dữ liệu 3 × 4, nó trả 12 hàng. Nó khác một inner theta join có điều kiện lọc, dù có thể là bước khái niệm dùng để định nghĩa theta join.

### 16.2. SELF JOIN

Self join chỉ việc nối **một bảng với chính nó**, bằng hai bí danh khác nhau. Điều kiện vẫn có thể là equijoin, theta join dùng bất đẳng thức, hoặc loại nối ngoài.

```sql
SELECT a.order_id, b.order_id
FROM sales_orders AS a
JOIN sales_orders AS b
    ON a.total_amount < b.total_amount;
```

Đây vừa là **self join** vừa là **theta join không bằng**. Hai cách gọi mô tả **hai chiều phân loại khác nhau**.

### 16.3. SEMI-JOIN và ANTI-JOIN

Khi chỉ cần xác định sự tồn tại, có thể dùng `EXISTS`:

```sql
-- Khách hàng có ít nhất một đơn.
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Khi muốn khách **không có** đơn, dùng `NOT EXISTS`:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Kết quả của truy vấn thứ hai chỉ có **Chi (ID 3)**. Mẫu này thường được gọi là anti-join về ý tưởng. Nó khác inner join vì mục tiêu là lấy các bộ **không có cặp thỏa điều kiện**.

### 16.4. Phép chia quan hệ

Khi yêu cầu là “khách hàng đã mua **tất cả** các sản phẩm trong một tập yêu cầu”, đó không còn là câu hỏi nối đơn thuần. Đại số quan hệ có **phép chia** cho dạng câu hỏi “với mọi”, còn SQL thường sử dụng `NOT EXISTS` lồng nhau hoặc tổng hợp nhóm với quy tắc thích hợp.

Nhìn thấy hai bảng liên quan nhau không có nghĩa bất kỳ bài toán nào cũng giải quyết bằng một equijoin.

## 17. Hiệu năng và chiến lược thực thi JOIN

Khi viết \(R\bowtie_\theta S=\sigma_\theta(R\times S)\), đây là **công thức ngữ nghĩa**, không phải kế hoạch thực thi bắt buộc. DBMS có thể:

- Đọc tập nhỏ hơn trước.
- Đẩy bộ lọc `WHERE` xuống gần bảng nguồn.
- Dùng chỉ mục để tìm hàng khớp.
- Chọn thứ tự nối giữa nhiều bảng.
- Dùng các thuật toán join khác nhau.
- Không bao giờ vật lý hóa toàn bộ tích Descartes.

### 17.1. Ba họ thuật toán thường gặp

| Họ thuật toán | Ý tưởng | Tình huống phù hợp thường gặp |
|---|---|---|
| **Nested-loop join** | Với mỗi bộ đầu vào, tìm bộ phù hợp ở phía kia | Tập nhỏ, tra cứu qua chỉ mục, hoặc điều kiện không bằng |
| **Hash join** | Xây bảng băm trên một phía, dò giá trị khóa từ phía còn lại | Nối bằng trên dữ liệu đủ lớn khi có điều kiện/kiểu phù hợp |
| **Merge join** | Duyệt hai luồng đã được sắp xếp theo khóa nối | Nối bằng trên dữ liệu được sắp xếp, đôi khi có lợi cho quan hệ lớn |

Các thuật toán là mô tả khái quát. Một DBMS có thể hỗ trợ nhiều biến thể, ràng buộc loại so sánh hoặc khai thác điều kiện thêm. **Không nên khẳng định “equijoin luôn hash join” hoặc “theta join luôn nested-loop”.** Bộ tối ưu dựa trên thống kê, điều kiện, phân bố dữ liệu, chỉ mục, cấu hình và chi phí.

### 17.2. Chỉ mục cho equijoin bằng khóa ngoại

Ví dụ:

```sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders (customer_id);
```

Trong PostgreSQL, khóa chính `customers.customer_id` thường được hỗ trợ bằng chỉ mục duy nhất; nhưng **khai báo FK không tự động tạo chỉ mục ở phía bảng con**. Một chỉ mục trên `sales_orders.customer_id` có thể có ích cho việc tìm đơn theo khách và một số kiểu join, đặc biệt khi bảng đơn lớn. Không có nghĩa DBMS luôn dùng chỉ mục đó ở mọi truy vấn.

### 17.3. Điều kiện nối khoảng có đặc điểm khác nối bằng

Theta join theo khoảng:

```sql
ON o.total_amount >= t.min_amount
AND o.total_amount < t.max_amount
```

không có một khóa bằng đơn giản để tra bảng băm như equijoin theo `customer_id`. Nếu bảng mức chiết khấu rất nhỏ, DBMS có thể duyệt các mức rất rẻ; nếu có hàng triệu đoạn thời gian/miền giá trị, cần thiết kế kiểu dữ liệu khoảng, chỉ mục đặc thù, chiến lược truy vấn và ràng buộc không chồng lấn thích hợp.

**Bài học chính:** tối ưu dựa trên kích thước, phân bố dữ liệu và loại điều kiện, không chỉ đổi `JOIN` thành một cú pháp khác cho ngắn.

### 17.4. Dùng EXPLAIN để quan sát kế hoạch

```sql
EXPLAIN
SELECT
    c.customer_name,
    o.order_id
FROM customers AS c
JOIN sales_orders AS o
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
```

`EXPLAIN` cho biết kế hoạch mà PostgreSQL ước tính, có thể thấy các node đọc bảng, lọc và join; kế hoạch cụ thể thay đổi theo dữ liệu, thống kê và cấu hình.

Khi cần đo thực thi thực tế, PostgreSQL có `EXPLAIN ANALYZE` nhưng **nó chạy truy vấn**. Với `SELECT` mẫu thường an toàn trên môi trường kiểm thử; với câu DML có tác động ghi, phải cực kỳ thận trọng và dùng quy trình phù hợp.

### 17.5. Các dấu hiệu JOIN có vấn đề

- Số hàng sau JOIN **tăng gấp nhiều lần** ngoài dự kiến.
- Tập kết quả chứa cặp bản ghi không liên quan.
- Phép `SUM` bị phóng đại sau khi thêm một JOIN mới.
- Một điều kiện nối dùng chuyển kiểu hoặc hàm trên cột theo cách khó tận dụng chỉ mục.
- Thống kê về số giá trị phân biệt/NULL đã cũ.
- Truy vấn dùng `CROSS JOIN` hoặc thiếu `ON` do nhầm lẫn.
- Có nhiều điều kiện `OR` làm khó ước tính và thực thi.

Khắc phục bằng cách xem lại **ngữ nghĩa JOIN, khóa, cardinality, lựa chọn chỉ mục và kế hoạch thực tế**, không chỉ cố ép một thuật toán.

## 18. Quy trình viết JOIN đúng từ yêu cầu nghiệp vụ

Khi nhận yêu cầu “liệt kê đơn hàng cùng tên khách và mức chiết khấu”, có thể tiến hành:

### Bước 1. Xác định **đơn vị kết quả**

Mỗi hàng cần tương ứng với **một đơn hàng** hay một khách hàng? Ở đây ta muốn mỗi hàng tương ứng một đơn hàng.

### Bước 2. Xác định bảng gốc và các quan hệ cần tham gia

- `sales_orders` chứa đơn hàng.
- `customers` chứa tên khách.
- `discount_tiers` chứa chính sách khoảng tiền.

### Bước 3. Viết điều kiện nối từ quy tắc dữ liệu

- Nối bằng: `o.customer_id = c.customer_id`.
- Nối theo khoảng: `o.total_amount >= t.min_amount AND o.total_amount < t.max_amount`.

### Bước 4. Kiểm tra mỗi đơn khớp bao nhiêu hàng

- `customers.customer_id` là PK, nên mỗi đơn có **đúng một** khách hợp lệ.
- `discount_tiers` cần bảo đảm các đoạn không chồng lấn và bao phủ đúng phạm vi, nếu không một đơn có thể khớp **0 hoặc nhiều mức**.

### Bước 5. Chọn loại nối theo yêu cầu bảo toàn hàng

Nếu đơn ngoài khoảng vẫn phải hiển thị, dùng `LEFT JOIN discount_tiers` thay vì `INNER JOIN`; sau đó quyết định xử lý mức không tìm thấy. Nếu mọi đơn phải có mức hợp lệ theo chính sách, phải xem lỗi dữ liệu hoặc quy tắc nhập chứ không tự bỏ qua.

### Bước 6. Viết SQL và kiểm tra kết quả

```sql
SELECT
    o.order_id,
    c.customer_name,
    o.total_amount,
    t.tier_id,
    t.discount_pct
FROM sales_orders AS o
JOIN customers AS c
    ON o.customer_id = c.customer_id
JOIN discount_tiers AS t
    ON o.total_amount >= t.min_amount
   AND o.total_amount <  t.max_amount
ORDER BY o.order_id;
```

Kết quả với dataset mẫu:

| order_id | customer_name | total_amount | tier_id | discount_pct |
|---:|---|---:|---:|---:|
| 101 | An | 120.000 | 2 | 5 |
| 102 | An | 220.000 | 3 | 10 |
| 103 | Bình | 60.000 | 1 | 0 |
| 104 | Bình | 150.000 | 2 | 5 |

### Bước 7. Thử dữ liệu biên và sai

Hãy thử số tiền đúng `100000`, `200000`, số tiền ngoài mọi khoảng, hai mức chồng nhau, khách hàng chưa có đơn và các giá trị nullable nếu mô hình cho phép.

Nếu truy vấn được kỳ vọng **một hàng trên một đơn** mà trả hai hàng cho một đơn, phải kiểm tra **tính duy nhất của các cặp ghép** trước khi dùng `DISTINCT`.

## 19. Những sai lầm thường gặp

**“Theta join và equijoin là hai loại hoàn toàn không liên quan.”** Không. Equijoin là **trường hợp riêng của theta join** khi điều kiện dùng dấu bằng.

**“Phép nối theo điều kiện nghĩa là nhất thiết dùng `<` hoặc `>`.”** Không. Dấu bằng cũng là điều kiện theta; ngoài ra `ON` có thể dùng nhiều điều kiện kết hợp.

**“JOIN nghĩa là ghép tất cả hàng rồi trả hết.”** Không. `CROSS JOIN` làm tích Descartes; `INNER JOIN ... ON` chỉ giữ cặp thỏa điều kiện.

**“Thấy chân quạ 1:N thì sau JOIN sẽ có đúng N hàng cố định.”** Không. N là “có thể nhiều”, không phải một số lượng cố định; số hàng thực tế tùy dữ liệu.

**“Hai bảng cùng có cột tên `code` thì cứ nối theo code.”** Tên giống không bảo đảm ý nghĩa giống. Phải kiểm tra miền, khóa và quan hệ nghiệp vụ.

**“Equijoin tự gộp hai cột khóa bằng nhau.”** Equijoin tường minh có thể giữ cả hai cột; natural join/`USING` mới có ngữ nghĩa kết quả cột nối khác.

**“`NATURAL JOIN` luôn an toàn vì tự tìm khóa.”** Nó chọn **tất cả tên cột trùng**, không tự hiểu khóa nghiệp vụ; khi schema thay đổi, kết quả có thể đổi âm thầm.

**“Mọi INNER JOIN đều chỉ trả tối đa bằng số hàng bên trái.”** Sai. Một hàng trái có thể khớp nhiều hàng phải, hoặc ngược lại. Cardinality phụ thuộc điều kiện và ràng buộc.

**“`NULL = NULL` là TRUE nên hai hàng chưa biết mã vẫn khớp.”** Sai. So sánh thông thường tạo UNKNOWN; inner join không giữ cặp đó.

**“Dời điều kiện `WHERE` vào `ON` không bao giờ đổi kết quả.”** Điều này sai với outer join. Vị trí lọc quyết định hàng không khớp có còn được giữ hay không.

**“Dùng `BETWEEN` cho mọi khoảng tiền.”** `BETWEEN` lấy cả cận trên và dưới, có thể tạo hai mức khớp ở biên các đoạn liên tiếp.

**“Thêm `DISTINCT` là sửa được JOIN sinh trùng.”** Không. DISTINCT có thể che sai điều kiện JOIN, làm mất thông tin và không sửa phép tổng hợp đã bị nhân.

**“Hash join luôn nhanh hơn nested loop.”** Không. Bộ tối ưu chọn kế hoạch dựa trên dữ liệu, chỉ mục, điều kiện và chi phí; cần `EXPLAIN`/đo đạc thực tế.

## 20. Bài tập thực hành

Dùng ba bảng mẫu ở mục 3 và không chỉnh dữ liệu trừ khi đề bài yêu cầu. Hãy dự đoán kết quả **trước** khi chạy SQL.

### Bài 1. Phân loại phép nối

Điều kiện nào là equijoin, theta join không bằng hay theta join hỗn hợp?

1. `a.customer_id = b.customer_id`.
2. `a.score >= b.threshold`.
3. `a.customer_id = b.customer_id AND a.created_at < b.deadline`.
4. `a.term = b.term AND a.course_id = b.course_id`.

*Đáp án:* (1) equijoin; (2) theta join không bằng; (3) theta join điều kiện hỗn hợp; (4) equijoin nhiều thuộc tính. Tất cả đều nằm trong khái niệm rộng về nối theo điều kiện.

### Bài 2. Tích Descartes có bao nhiêu cặp?

Có 3 khách hàng và 4 đơn hàng. `CROSS JOIN` trả bao nhiêu hàng trước khi lọc?

*Đáp án:* \(3\times4=12\) hàng.

### Bài 3. Equijoin theo customer_id trả bao nhiêu hàng?

Với `customers` nối `sales_orders` theo `customer_id`, liệt kê các cặp `(customer_name, order_id)`.

*Đáp án:* **4 cặp**: `(An,101)`, `(An,102)`, `(Bình,103)`, `(Bình,104)`. Chi không có đơn khớp.

### Bài 4. Chi có xuất hiện trong INNER JOIN không?

Một khách hàng có `customer_id = 3` nhưng không có đơn. Có nên mong họ xuất hiện trong truy vấn `INNER JOIN` không?

*Đáp án:* Không. Muốn giữ hàng khách hàng chưa có đơn, dùng `LEFT JOIN` với `customers` ở phía trái, hoặc truy vấn riêng theo mục tiêu.

### Bài 5. Tại sao điều kiện khoảng dùng cận trên loại trừ?

Với các mức `[0,100000)` và `[100000,200000)`, đơn có `total_amount = 100000` khớp mức nào?

*Đáp án:* Chỉ mức thứ hai nếu điều kiện là `amount >= min_amount AND amount < max_amount`. Nếu dùng `BETWEEN` trên hai cột min/max liên tiếp, có thể khớp hai mức.

### Bài 6. Self join nhỏ hơn

Có bốn đơn với tổng tiền lần lượt 60, 120, 150 và 220 nghìn, không trùng nhau. Truy vấn tự nối với `a.total_amount < b.total_amount` tạo bao nhiêu cặp?

*Đáp án:* \(\binom{4}{2}=6\) cặp theo chiều giá thấp → giá cao.

### Bài 7. Thêm điều kiện cùng khách

Truy vấn tự nối với `a.customer_id = b.customer_id AND a.total_amount < b.total_amount` có những cặp order_id nào?

*Đáp án:* `(101,102)` của khách 1 và `(103,104)` của khách 2.

### Bài 8. Lọc PAID trong LEFT JOIN

Dự đoán khác nhau giữa:

```sql
-- Truy vấn A:
SELECT c.customer_name, o.order_id
FROM customers c
LEFT JOIN sales_orders o
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';

-- Truy vấn B:
SELECT c.customer_name, o.order_id
FROM customers c
LEFT JOIN sales_orders o
  ON c.customer_id = o.customer_id AND o.status = 'PAID';
```

*Đáp án:* A trả 3 hàng của An (101) và Bình (103,104), không có Chi. B trả các hàng PAID ấy **cộng một hàng của Chi với order_id NULL**, vì LEFT JOIN giữ khách hàng không có đơn PAID khớp.

### Bài 9. Nối bằng có gộp cột khóa không?

Truy vấn `SELECT * FROM customers c JOIN sales_orders o ON c.customer_id = o.customer_id` có thể chứa bao nhiêu cột `customer_id` ở kết quả?

*Đáp án:* Cả hai cột từ hai bảng đều có thể xuất hiện. Dùng danh sách `SELECT` tường minh, hoặc `JOIN ... USING (customer_id)` khi phù hợp để cột nối xuất hiện một lần trong `SELECT *`.

### Bài 10. Hai bảng cùng có `status`

Nếu thêm cột `status` vào `customers` rồi vẫn dùng `NATURAL JOIN sales_orders`, rủi ro gì?

*Đáp án:* Natural join tự thêm điều kiện bằng trên cột `status` trùng tên; có thể loại những cặp khách–đơn hợp lệ mà không ai dự định. Nên dùng `JOIN ... ON c.customer_id = o.customer_id` rõ ràng.

### Bài 11. NULL trong điều kiện bằng

Cho `a.ref_code = NULL` và `b.ref_code = NULL`. Điều kiện `a.ref_code = b.ref_code` có giúp hai hàng ghép trong INNER JOIN không?

*Đáp án:* Không. Kết quả là UNKNOWN, không phải TRUE.

### Bài 12. Nối trên khóa hợp thành

`enrollments` có cặp `(course_code, semester_code)` tham chiếu `course_offerings`. Vì sao JOIN chỉ trên `course_code` có thể sai?

*Đáp án:* Một môn có thể mở nhiều học kỳ. Bỏ `semester_code` khiến một lượt đăng ký khớp nhiều đợt lớp không liên quan, sinh nhân hàng và sai dữ liệu.

### Bài 13. Đếm khách có đơn

`SELECT c.customer_id FROM customers c JOIN sales_orders o ...` trả 4 dòng với `1,1,2,2`. Có bao nhiêu khách hàng **phân biệt** đã đặt đơn?

*Đáp án:* **2**. Có thể dùng `DISTINCT`, `COUNT(DISTINCT c.customer_id)` hoặc `EXISTS` tùy dạng kết quả cần lấy.

### Bài 14. Chọn loại nối để xem khách chưa đặt

Viết SQL lấy tên khách hàng **chưa có đơn nào** trên dataset mẫu.

*Đáp án tham khảo:*

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM sales_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Kết quả: **Chi (ID 3)**. Có thể dùng `LEFT JOIN` rồi `WHERE o.order_id IS NULL`, với `order_id` là PK không NULL.

### Bài 15. Khi join tạo nhiều mức chiết khấu

Một đơn có tổng 150.000. Bảng mức A là `[100000,200000)`, mức B là `[140000,250000)`. Theta join theo điều kiện nằm trong khoảng trả bao nhiêu hàng cho đơn đó?

*Đáp án:* **2 hàng**, vì 150.000 nằm trong cả hai khoảng. Phải xử lý ràng buộc không chồng lấn hoặc chính sách chọn mức, không chỉ thêm `DISTINCT`.

### Bài 16. Đọc kế hoạch và chỉ mục

Trên một bảng `sales_orders` lớn, có nhiều truy vấn nối từ khách hàng sang đơn hàng bằng `customer_id`. Chỉ mục nào có thể hữu ích và có bắt buộc DBMS luôn sử dụng không?

*Đáp án:* Chỉ mục `sales_orders(customer_id)` có thể giúp truy vấn tìm đơn theo khách, nhưng không buộc DBMS dùng trong mọi kế hoạch. Cần xem `EXPLAIN`, thống kê và workload; khóa chính `customers.customer_id` được bảo vệ bằng chỉ mục phù hợp theo triển khai PostgreSQL.

## 21. Checklist khi đọc hoặc viết một phép nối

- [ ] Đã xác định **một hàng kết quả đại diện cho gì** (khách, đơn, dòng hàng, cặp đối tượng).
- [ ] Đã xác định **hai quan hệ và vai trò** của từng phía.
- [ ] Điều kiện nối có ý nghĩa nghiệp vụ rõ ràng, không chỉ dựa vào tên cột giống nhau.
- [ ] Đã phân loại điều kiện dùng **bằng**, **không bằng** hay hỗn hợp.
- [ ] Nếu khóa hợp thành, đã dùng **đầy đủ các thành phần** cần thiết.
- [ ] Đã quyết định **INNER** hay **OUTER** theo yêu cầu giữ hàng không khớp.
- [ ] Đã xem xét `NULL` và UNKNOWN ở các cột tham gia điều kiện.
- [ ] Với đoạn giá trị, đã quy định cận đóng/mở và tránh đoạn chồng lấn.
- [ ] Đã dự đoán **mỗi hàng trái khớp 0, 1 hay nhiều hàng phải**.
- [ ] Đã dự đoán số hàng kết quả và kiểm thử khi có giá trị trùng.
- [ ] Không dùng `DISTINCT` để che giấu điều kiện JOIN bị thiếu.
- [ ] Các phép `COUNT`, `SUM` sau JOIN không bị nhân bản bởi quan hệ một–nhiều khác.
- [ ] Danh sách cột `SELECT` tường minh và đã phân biệt các tên cột trùng.
- [ ] Đã phân biệt `ON` với `WHERE`, nhất là trên `LEFT JOIN`.
- [ ] Đã đánh giá chỉ mục, kế hoạch, tài nguyên và hiệu năng nếu tập dữ liệu lớn.

## 22. Ghi nhớ

- **Theta join (phép nối theo điều kiện)** được định nghĩa bởi \(R\bowtie_{\theta}S=\sigma_{\theta}(R\times S)\): ghép các cặp bộ thỏa \(\theta\).
- **Equijoin (phép nối bằng)** là trường hợp riêng của theta join khi điều kiện là một hoặc nhiều phép **bằng**.
- **Nối không bằng** dùng `<`, `<=`, `>`, `>=`, `<>` hoặc điều kiện miền giá trị; có thể kết hợp với điều kiện bằng.
- **Equijoin không tự xóa các thuộc tính nối trùng**; `JOIN ... USING` và `NATURAL JOIN` có ngữ nghĩa khác về chọn cột chung.
- **INNER JOIN** chỉ giữ cặp mà `ON` là TRUE; **OUTER JOIN** còn giữ các hàng không khớp ở phía được bảo toàn.
- **NULL không so bằng NULL** qua toán tử `=` thông thường trong SQL; cần hiểu logic ba giá trị và dùng phép so sánh nhận biết NULL nếu nghiệp vụ thực sự yêu cầu.
- **Số hàng sau JOIN** phụ thuộc điều kiện, khóa, tính duy nhất và dữ liệu; nó có thể bằng 0, ít hơn, bằng hoặc nhiều hơn số hàng đầu vào.
- **Đại số quan hệ cổ điển dùng tập hợp**, còn SQL thường là đa tập; `SELECT DISTINCT` mới loại hàng trùng khi thích hợp.
- **JOIN đúng về cú pháp chưa chắc đúng nghiệp vụ**: phải kiểm tra grain, phạm vi khóa, giá trị biên, thứ tự thời gian và những điều kiện bổ sung.
- **Bộ tối ưu không nhất thiết tạo tích Descartes vật lý**; thuật toán và chỉ mục cần được đánh giá bằng dữ liệu, thống kê và kế hoạch thực thi thực tế.

Hiểu phép nối theo điều kiện và nối bằng giúp bạn biến quy tắc liên kết giữa các quan hệ thành biểu thức đại số rõ ràng, viết SQL chính xác và dự đoán được những trường hợp một hàng khớp nhiều hàng, không khớp hàng nào hoặc bị ảnh hưởng bởi `NULL`. Đây là nền tảng quan trọng để học các phép nối khác, truy vấn nhiều bảng, tối ưu SQL và bảo vệ ý nghĩa dữ liệu trong hệ quản trị cơ sở dữ liệu.
