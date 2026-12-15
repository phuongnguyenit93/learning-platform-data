# Phép chia và bài toán tìm đối tượng thỏa mọi điều kiện

Một nền tảng thương mại muốn tìm **khách hàng đã mua tất cả sản phẩm trong một danh sách bắt buộc**. Một trường học muốn tìm **sinh viên đã hoàn thành tất cả học phần của chương trình**. Một doanh nghiệp muốn tìm **nhà cung cấp có thể cung ứng cho tất cả chi nhánh thuộc khu vực được chọn**.

Điểm giống nhau của ba câu hỏi là từ **“tất cả”**. Đây không phải phép lọc một điều kiện đơn lẻ: một đối tượng chỉ đủ điều kiện nếu **không bỏ sót bất kỳ yêu cầu nào**. Trong **đại số quan hệ (relational algebra)**, mẫu truy vấn này được mô hình hóa bằng **phép chia quan hệ (relational division)**, ký hiệu `÷`.

Bài học thuộc chương **Đại số quan hệ** của học phần **DATABASE_FUNDAMENTALS**. Phép chia cho thấy cách chuyển yêu cầu nghiệp vụ thành phép toán tập hợp, kết hợp với mô hình quan hệ, khóa và ràng buộc toàn vẹn, SQL cơ bản, chỉ mục và cách đánh giá truy vấn trên hệ quản trị cơ sở dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện mẫu yêu cầu **“đối tượng thỏa mọi điều kiện”** và phân biệt với “thỏa ít nhất một điều kiện”.
2. Giải thích ngữ nghĩa của `R(X,Y) ÷ S(Y)` bằng tập hợp và lượng từ phổ quát `∀`.
3. Tính kết quả phép chia trên dữ liệu mẫu, bao gồm trường hợp có quan hệ dư và trường hợp tập yêu cầu rỗng.
4. Biểu diễn phép chia bằng **chiếu (projection)**, **tích Descartes (Cartesian product)** và **hiệu (set difference)**.
5. Viết SQL tương đương bằng **hai lớp `NOT EXISTS`**, `EXCEPT` và `GROUP BY ... HAVING`.
6. Tránh các lỗi với `COUNT(*)`, `COUNT(DISTINCT)`, các bản ghi trùng, `NULL` và tập ứng viên không có quan hệ nào.
7. Phân biệt phạm vi đối tượng ứng viên, phạm vi tập yêu cầu và dữ liệu liên hệ theo thời gian.
8. Đánh giá cách đánh chỉ mục, thực thi và kiểm thử truy vấn chứa lượng từ “mọi”.

## 2. Từ “có một” đến “có đủ tất cả”

Giả sử danh sách bắt buộc có hai sản phẩm:

~~~text
S = {P1, P2}
~~~

Một số khách hàng đã mua:

| Khách | Các sản phẩm đã mua | Mua ít nhất một sản phẩm bắt buộc? | Mua **mọi** sản phẩm bắt buộc? |
|---|---|---|---|
| K1 | P1, P2, P3 | Có | **Có** |
| K2 | P1 | Có | Không, thiếu P2 |
| K3 | P1, P2 | Có | **Có** |
| K4 | P3, P4 | Không | Không, thiếu P1 và P2 |
| K5 | Không mua gì | Không | Không, thiếu P1 và P2 |

Kết quả của câu hỏi **“ai đã mua ít nhất một sản phẩm bắt buộc?”** là K1, K2, K3. Kết quả của câu hỏi **“ai đã mua tất cả?”** chỉ là K1 và K3.

Điều quan trọng:

- **“Tất cả” không có nghĩa “chỉ những sản phẩm bắt buộc”.** K1 vẫn đạt dù mua thêm P3.
- **Không xét số lượng giao dịch nếu câu hỏi chỉ yêu cầu sự hiện diện của từng sản phẩm.** Mua P1 mười lần không thay thế cho việc mua P2 một lần.
- **“Mọi” luôn xét trong một tập yêu cầu được xác định.** Nếu không nêu rõ các sản phẩm bắt buộc, truy vấn chưa có ý nghĩa đầy đủ.

### 2.1. Diễn đạt bằng lượng từ logic

Đặt:

- `C`: tập khách hàng được xét.
- `S`: tập sản phẩm bắt buộc.
- `Purchased(c, p)`: mệnh đề “khách `c` đã mua sản phẩm `p`” đúng.

Yêu cầu “khách đã mua **mọi** sản phẩm bắt buộc” là:

\[
\{c \in C\mid \forall p\in S,\ Purchased(c,p)\}.
\]

Lượng từ `∀` được đọc là **“với mọi”**. Đổi thứ tự lượng từ hoặc thay bằng `∃` có thể làm đổi hoàn toàn ý nghĩa:

- `∀p∈S, Purchased(c,p)`: khách `c` đã mua **tất cả** sản phẩm yêu cầu.
- `∃p∈S, Purchased(c,p)`: khách `c` đã mua **ít nhất một** sản phẩm yêu cầu.
- `∀c∈C, ∃p∈S, Purchased(c,p)`: **mọi khách** đã mua **ít nhất một** sản phẩm yêu cầu; đây là câu hỏi khác.

### 2.2. Biến “mọi” thành “không tồn tại thiếu sót”

Một đẳng thức logic đặc biệt hữu ích:

\[
\forall p\in S,\ Purchased(c,p)
\ \Longleftrightarrow\
\neg\exists p\in S:\neg Purchased(c,p).
\]

Đọc bằng tiếng Việt:

> Một khách đã mua đủ **tất cả** sản phẩm bắt buộc khi **không tồn tại** sản phẩm bắt buộc nào mà khách **chưa mua**.

Đây chính là tư duy đằng sau **hai lớp `NOT EXISTS`** trong SQL: không tồn tại một yêu cầu bị thiếu.

## 3. Định nghĩa phép chia trong đại số quan hệ

### 3.1. Hai quan hệ đầu vào

Xét hai quan hệ có lược đồ:

~~~text
R(X, Y)
S(Y)
~~~

Ở đây:

- `X` đại diện cho **một hoặc nhiều thuộc tính định danh đối tượng** cần tìm.
- `Y` đại diện cho **một hoặc nhiều thuộc tính mô tả điều kiện/yêu cầu**.
- `R` là quan hệ liệt kê các cặp `(x, y)` đã thỏa điều kiện.
- `S` là quan hệ chứa **tất cả các y bắt buộc**.

**Phép chia** `R ÷ S` trả về những `x` sao cho **với mọi** `y` thuộc `S`, cặp `(x, y)` có mặt trong `R`:

\[
R\div S
=\{x\in\pi_X(R)\mid \forall y\in S,\ (x,y)\in R\}.
\]

**Kết quả có lược đồ `X`**. Nó không chứa `Y` vì truy vấn đang trả lời câu hỏi **“đối tượng nào?”**, không phải liệt kê từng cặp đối tượng–yêu cầu.

### 3.2. Điều kiện lược đồ

Đối với dạng chia chuẩn nêu trên:

1. Các thuộc tính của `S` phải tương ứng với nhóm `Y` trong `R` (tương thích về tên/miền giá trị theo cách trình bày).
2. `R` cần có thêm nhóm thuộc tính `X` để kết quả không chỉ là một giá trị chân lý.
3. Nếu bảng đầu vào có thêm cột như ngày hoặc số lượng, cần **chiếu/chọn trước** để tạo quan hệ cặp `R(X,Y)` đúng ngữ nghĩa.
4. Trong đại số quan hệ cổ điển, dữ liệu là **tập hợp các bộ**, không chứa bản sao trùng nhau; khác với mặc định `bag semantics` của SQL.

Ví dụ:

~~~text
R = DA_MUA(customer_id, product_id)
S = BAT_BUOC(product_id)
R ÷ S = khách đã mua đủ mọi product_id trong BAT_BUOC
~~~

Nếu `Y` gồm nhiều thuộc tính, chẳng hạn `(chi_nhanh, loai_dich_vu)`, `S` cũng phải mang đúng tổ hợp đó; không thể chỉ đếm riêng từng chi nhánh và từng loại dịch vụ rồi kết luận mọi **cặp** đều được đáp ứng.

### 3.3. Cách nhìn qua tập con

Với mỗi đối tượng `x`, đặt:

\[
R_x=\{y\mid (x,y)\in R\}.
\]

Khi đó:

\[
x\in R\div S\quad\Longleftrightarrow\quad S\subseteq R_x
\]

với `x` thuộc tập ứng viên `π_X(R)` của phép chia chuẩn.

Nghĩa là **tập yêu cầu `S` phải là tập con của các điều kiện `x` đã thỏa**. Đối tượng được phép thỏa **nhiều hơn** `S`.

## 4. Tính phép chia thủ công trên một ví dụ

Giả sử:

**Quan hệ `R(KhachHang, SanPham)`**

| KhachHang | SanPham |
|---|---|
| K1 | P1 |
| K1 | P2 |
| K1 | P3 |
| K2 | P1 |
| K3 | P1 |
| K3 | P2 |
| K4 | P3 |
| K4 | P4 |

**Quan hệ `S(SanPham)`**

| SanPham |
|---|
| P1 |
| P2 |

Tính lần lượt:

1. `π_KhachHang(R) = {K1, K2, K3, K4}`. Đây là tập ứng viên **đã xuất hiện trong R**.
2. K1 có `R_K1 = {P1,P2,P3}`. Vì `{P1,P2} ⊆ R_K1`, K1 đạt.
3. K2 có `R_K2 = {P1}`. Thiếu P2 nên K2 không đạt.
4. K3 có `R_K3 = {P1,P2}`. K3 đạt.
5. K4 có `R_K4 = {P3,P4}`. Thiếu cả P1 và P2 nên K4 không đạt.

Kết quả:

~~~text
R ÷ S
-------
KhachHang
K1
K3
~~~

**Không có K5 trong kết quả của phép chia chuẩn**, vì K5 không xuất hiện ở quan hệ `R`. Ở mục 10 sẽ giải thích vì sao việc chọn **tập ứng viên** đặc biệt quan trọng khi `S` rỗng.

## 5. Xây dựng phép chia từ các phép toán cơ bản

Phép chia có thể được biểu diễn qua **chiếu `π`**, **tích Descartes `×`** và **hiệu `−`**.

Với `R(X,Y)` và `S(Y)`:

\[
R\div S
=\pi_X(R)
-\pi_X\big((\pi_X(R)\times S)-R\big).
\]

Trong biểu thức, phép hiệu `(π_X(R) × S) − R` đòi hỏi hai quan hệ có **cùng lược đồ `(X,Y)`** theo quy ước đặt tên và thứ tự thuộc tính của phép toán tập hợp.

### 5.1. Đọc biểu thức theo “cặp còn thiếu”

Chia làm bốn bước:

**Bước 1 – liệt kê ứng viên**

\[
C=\pi_X(R).
\]

Trong ví dụ, `C = {K1,K2,K3,K4}`.

**Bước 2 – tạo mọi cặp mà một ứng viên phải có**

\[
Expected=C\times S.
\]

Vì `S = {P1,P2}`, ta thu được:

| KhachHang | SanPham |
|---|---|
| K1 | P1 |
| K1 | P2 |
| K2 | P1 |
| K2 | P2 |
| K3 | P1 |
| K3 | P2 |
| K4 | P1 |
| K4 | P2 |

**Bước 3 – trừ đi các cặp đã thật sự có**

\[
Missing=Expected-R.
\]

Kết quả là:

| KhachHang | SanPham bị thiếu |
|---|---|
| K2 | P2 |
| K4 | P1 |
| K4 | P2 |

**Bước 4 – loại những ứng viên có ít nhất một cặp thiếu**

\[
Qualified=C-\pi_X(Missing).
\]

Ta có:

~~~text
C = {K1,K2,K3,K4}
π_X(Missing) = {K2,K4}
Qualified = {K1,K3}
~~~

Đây là cách diễn giải đại số của ý tưởng “**không thiếu bất kỳ yêu cầu nào**”.

### 5.2. Sơ đồ xử lý

~~~mermaid
flowchart TD
    R["Quan hệ R(X,Y): những cặp đã thỏa"] --> C["C = π_X(R): tập ứng viên"]
    C --> E["Expected = C × S"]
    S["S(Y): tập yêu cầu"] --> E
    E --> M["Missing = Expected − R"]
    R --> M
    M --> B["π_X(Missing): ứng viên còn thiếu yêu cầu"]
    C --> Q["Qualified = C − π_X(Missing)"]
    B --> Q
    Q --> Z["R ÷ S"]
~~~

Sơ đồ trình bày phép toán **về mặt logic**. Một DBMS có thể tối ưu truy vấn tương đương bằng phép chống nối (*anti join*) hoặc các chiến lược khác, **không nhất thiết tạo vật lý toàn bộ tích Descartes**.

### 5.3. Điều cần nhớ về phép chia

- Phép chia **không phải phép chia số học**; `R ÷ S` không có thương số.
- Nó loại ứng viên khi phát hiện **ít nhất một yêu cầu thiếu**.
- Các cặp `(x,y)` ngoài tập yêu cầu `S` **không làm ứng viên bị loại**.
- Phép chia chuẩn chỉ trả về các `x` trong `π_X(R)`, không tự biết danh sách đối tượng bên ngoài `R`.

## 6. Tạo dữ liệu thực hành với PostgreSQL

Trong SQL, không có toán tử tiêu chuẩn riêng mang tên `DIVIDE` để thực hiện phép chia quan hệ. Ta diễn đạt cùng ngữ nghĩa bằng `NOT EXISTS`, hiệu tập hợp hoặc tổng hợp.

Ví dụ dưới đây dùng PostgreSQL. Các câu lệnh từ mục 6 đến mục 10 giả định chạy trên **cùng một schema thử nghiệm sạch**, theo thứ tự tạo bảng rồi chèn dữ liệu; những khối ghi chú là **phương án truy vấn thay thế**, không cần chạy tất cả các lệnh làm thay đổi dữ liệu cùng lúc.

### 6.1. Bốn bảng và ràng buộc

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL
);

-- Quan hệ cặp "khách đã từng mua sản phẩm".
-- Đây là biểu diễn tập các cặp duy nhất, không phải log
-- mọi đơn hàng hoặc mọi lần giao dịch.
CREATE TABLE customer_products (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    PRIMARY KEY (customer_id, product_id)
);

-- Danh sách sản phẩm bắt buộc để xét điều kiện "mọi".
CREATE TABLE required_products (
    product_id BIGINT PRIMARY KEY REFERENCES products(product_id)
);
~~~

Trong lược đồ:

- `customers` là **tập ứng viên độc lập**. Một khách chưa mua gì vẫn có thể xuất hiện tại đây.
- `customer_products` tương ứng với quan hệ `R(X,Y)`: cặp `(customer_id,product_id)` đã thỏa.
- `required_products` tương ứng với `S(Y)`: các sản phẩm **cần phải có**.
- `PRIMARY KEY (customer_id,product_id)` bảo đảm quan hệ cặp không trùng; hai khóa ngoại bảo vệ sự tồn tại của khách và sản phẩm.
- `PRIMARY KEY(product_id)` trên `required_products` làm tập yêu cầu duy nhất và **không NULL**.

Nếu hệ thống thật lưu nhiều đơn hàng, cần tạo tập `customer_products` bằng cách **chiếu các giao dịch hợp lệ thành những cặp phân biệt**, ví dụ `SELECT DISTINCT customer_id, product_id` từ các dòng đơn đã hoàn thành. Không nên dùng bảng cặp này để lưu số lần mua hay giá giao dịch.

### 6.2. Chèn dữ liệu mẫu

~~~sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng'),
    (5, 'Giang');

INSERT INTO products (product_id, product_name)
VALUES
    (101, 'Bàn phím'),
    (102, 'Chuột'),
    (103, 'Tai nghe'),
    (104, 'Webcam');

INSERT INTO required_products (product_id)
VALUES (101), (102);

INSERT INTO customer_products (customer_id, product_id)
VALUES
    (1, 101), (1, 102), (1, 103),
    (2, 101),
    (3, 101), (3, 102),
    (4, 103), (4, 104);
~~~

Khách 5 (**Giang**) có mặt trong bảng `customers` nhưng không có bản ghi ở `customer_products`. Theo tập yêu cầu `{101,102}`, **An và Chi** là hai khách đủ điều kiện.

### 6.3. Xem từng tập dữ liệu

~~~sql
SELECT product_id
FROM required_products
ORDER BY product_id;

SELECT customer_id, product_id
FROM customer_products
ORDER BY customer_id, product_id;

SELECT customer_id, customer_name
FROM customers
ORDER BY customer_id;
~~~

Khi học phép chia, luôn kiểm tra rõ **tập điều kiện**, **tập quan hệ đã thỏa** và **tập ứng viên**. Không xác định các tập này trước là nguyên nhân phổ biến dẫn đến truy vấn trả thiếu hoặc thừa đối tượng.

## 7. SQL cách 1: hai lớp NOT EXISTS

### 7.1. Câu truy vấn chính

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
)
ORDER BY c.customer_id;
~~~

Kết quả:

| customer_id | customer_name |
|---:|---|
| 1 | An |
| 3 | Chi |

### 7.2. Đọc từng lớp từ trong ra ngoài

Đối với một khách `c` và một sản phẩm bắt buộc `rp`:

~~~sql
SELECT 1
FROM customer_products AS cp
WHERE cp.customer_id = c.customer_id
  AND cp.product_id = rp.product_id
~~~

Kiểm tra cặp `(c,rp)` **có tồn tại** trong quan hệ đã mua hay không.

Lớp giữa:

~~~sql
SELECT 1
FROM required_products AS rp
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_products AS cp
    WHERE cp.customer_id = c.customer_id
      AND cp.product_id = rp.product_id
)
~~~

Liệt kê các sản phẩm bắt buộc mà **khách đang thiếu**.

Lớp ngoài `NOT EXISTS (...)` giữ khách nếu **danh sách thiếu đó rỗng**. Tư duy logic:

~~~text
Giữ khách c
NẾU KHÔNG TỒN TẠI sản phẩm bắt buộc rp
   mà KHÔNG TỒN TẠI cặp (c, rp) đã mua.
~~~

### 7.3. Vì sao lấy ứng viên từ customers?

`FROM customers AS c` xác định **phạm vi trả lời**: toàn bộ khách đã đăng ký, kể cả người chưa mua lần nào.

Nếu thay bằng:

~~~sql
SELECT DISTINCT customer_id
FROM customer_products;
~~~

ta đang xét **chỉ các khách từng mua ít nhất một sản phẩm**. Khi tập yêu cầu **không rỗng**, hai phạm vi thường cho cùng kết quả đủ điều kiện, nhưng khi tập yêu cầu **rỗng**, chúng **khác nhau**. Đây không phải lỗi SQL: đó là sự khác nhau của **tập ứng viên** đã chọn.

### 7.4. Mọi điều kiện khác phải nằm đúng vị trí

Nếu doanh nghiệp muốn xét **chỉ sản phẩm bắt buộc còn hiệu lực**, quan hệ `S` cần được lọc trước. Nếu muốn xét **chỉ những giao dịch đã hoàn tất**, quan hệ `R` cũng phải được tạo từ các giao dịch hợp lệ trước khi áp dụng phép chia.

Không được âm thầm chuyển câu hỏi “mua mọi sản phẩm **trong năm 2026**” thành “đã từng mua mọi sản phẩm **từ trước tới nay**”. Cách viết đúng bắt đầu bằng xác định `R` và `S` theo nghiệp vụ, sau đó mới áp dụng lượng từ “mọi”.

## 8. SQL cách 2: GROUP BY, HAVING và COUNT(DISTINCT)

Một cách khác để kiểm tra “đã thỏa mọi yêu cầu” là **đếm số điều kiện khác nhau đã thỏa** và so sánh với **tổng số điều kiện bắt buộc**.

### 8.1. Câu truy vấn đúng cho bộ dữ liệu mẫu

~~~sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
LEFT JOIN customer_products AS cp
  ON cp.customer_id = c.customer_id
LEFT JOIN required_products AS rp
  ON rp.product_id = cp.product_id
GROUP BY c.customer_id, c.customer_name
HAVING COUNT(DISTINCT rp.product_id) = (
    SELECT COUNT(*)
    FROM required_products
)
ORDER BY c.customer_id;
~~~

Kết quả vẫn là **An và Chi**.

Điều đáng chú ý là ta đếm `rp.product_id`, **không phải `cp.product_id`**:

- `rp.product_id` chỉ có giá trị khi sản phẩm khách mua **thuộc tập bắt buộc**.
- Các sản phẩm khách mua thêm như P3 và P4 không làm tăng bộ đếm phù hợp.
- `COUNT(DISTINCT rp.product_id)` bỏ qua giá trị NULL do `LEFT JOIN` không khớp và loại bản sao trùng.
- `required_products.product_id` là khóa chính nên `COUNT(*)` của bảng yêu cầu đúng bằng số **sản phẩm bắt buộc phân biệt**.

Bảng kiểm tra:

| Khách | Số sản phẩm đã mua | Số sản phẩm **bắt buộc** đã mua | Số sản phẩm bắt buộc | Kết luận |
|---|---:|---:|---:|---|
| An | 3 | 2 | 2 | Đạt |
| Bình | 1 | 1 | 2 | Không đạt |
| Chi | 2 | 2 | 2 | Đạt |
| Dũng | 2 | 0 | 2 | Không đạt |
| Giang | 0 | 0 | 2 | Không đạt |

### 8.2. Vì sao COUNT(*) hoặc COUNT(cp.product_id) có thể sai?

Đây là cách viết **sai** nếu dùng để khẳng định đã mua tất cả sản phẩm:

~~~sql
-- SAI NGỮ NGHĨA: đếm mọi sản phẩm đã mua,
-- không bảo đảm từng sản phẩm bắt buộc được mua.
SELECT cp.customer_id
FROM customer_products AS cp
GROUP BY cp.customer_id
HAVING COUNT(*) = (
    SELECT COUNT(*) FROM required_products
);
~~~

Với dữ liệu mẫu, **Dũng** đã mua hai sản phẩm `103` và `104`, nên `COUNT(*) = 2` nhưng **không mua sản phẩm bắt buộc 101 và 102 nào**. Câu truy vấn sai này nhận Dũng và có thể bỏ qua An, người đã mua **nhiều hơn** số sản phẩm bắt buộc.

Đổi dấu `=` thành `>=` **không sửa được ý nghĩa**: có thể có nhiều sản phẩm không thuộc danh sách bắt buộc nhưng vẫn thiếu một sản phẩm quan trọng.

Nếu dữ liệu gốc là **các giao dịch** chứ không phải tập cặp duy nhất, `COUNT(*)` còn đếm **số lần mua**. Mua 101 hai mươi lần vẫn không chứng minh đã mua 102.

### 8.3. Lý do phải giữ ứng viên bằng LEFT JOIN

Nếu muốn xét **mọi khách đăng ký** như mục 7, dùng `FROM customers` và `LEFT JOIN` giúp giữ cả khách **chưa có lần mua nào** trong tập nhóm.

Ngược lại, truy vấn:

~~~sql
-- Có thể dùng khi S không rỗng và chỉ quan tâm
-- khách có cặp mua phù hợp; không đúng cho S rỗng.
SELECT cp.customer_id
FROM customer_products AS cp
JOIN required_products AS rp
  ON rp.product_id = cp.product_id
GROUP BY cp.customer_id
HAVING COUNT(DISTINCT cp.product_id) = (
    SELECT COUNT(*) FROM required_products
);
~~~

không tạo nhóm nào khi `required_products` rỗng. Theo logic “mọi phần tử của tập rỗng”, lẽ ra **mọi khách trong tập ứng viên** đều thỏa, nên kiểu JOIN này không phù hợp nếu cần hỗ trợ trường hợp đó.

### 8.4. Khi nào nên chọn cách đếm?

`GROUP BY ... HAVING` có thể dễ diễn giải cho truy vấn theo số lượng mục đã đạt. Tuy nhiên:

1. **Phải đếm phần giao** giữa những yêu cầu đã thỏa và tập yêu cầu.
2. Phải bảo đảm **mỗi yêu cầu được đếm đúng một lần**, hoặc dùng `DISTINCT`.
3. Phải xác định **dữ liệu gốc có thể chứa NULL, trùng lặp hoặc nhiều phiên bản không**.
4. Phải giữ **đúng tập ứng viên** để xử lý tập yêu cầu rỗng.
5. Cần so sánh kế hoạch thực thi thực tế; không khẳng định cách đếm luôn nhanh hơn hoặc chậm hơn `NOT EXISTS`.

## 9. SQL cách 3: hiệu tập hợp EXCEPT

Tư duy “không thiếu yêu cầu nào” còn có thể viết trực tiếp bằng **hiệu tập hợp**. Với một khách `c`:

\[
Missing(c)=S-R_c.
\]

Khách đạt khi `Missing(c)` rỗng.

### 9.1. EXCEPT đặt trong NOT EXISTS

PostgreSQL hỗ trợ toán tử tập hợp `EXCEPT`:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT rp.product_id
    FROM required_products AS rp

    EXCEPT

    SELECT cp.product_id
    FROM customer_products AS cp
    WHERE cp.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Với mỗi khách, truy vấn lấy `S − R_c`. Nếu hiệu **không có dòng nào**, khách đã mua đủ tất cả sản phẩm bắt buộc.

`EXCEPT` mặc định loại các bản sao trùng trong kết quả tập hợp; `EXCEPT ALL` có ngữ nghĩa **đa tập** khác và không cần thiết cho yêu cầu “mỗi sản phẩm đã được mua hay chưa”.

Trong PostgreSQL, hai vế `EXCEPT` phải có **cùng số cột và các kiểu tương thích**. Nếu tập yêu cầu gồm cặp `(branch_id,service_id)`, phải so sánh cả hai cột theo cùng thứ tự và ý nghĩa, không chỉ một cột.

### 9.2. Tái hiện công thức đại số từ tích Descartes và hiệu

Trong mục 5, phép chia chuẩn lấy ứng viên `π_X(R)`. Khi bài toán nghiệp vụ chọn **tất cả khách trong bảng customers**, ta có thể thay tập ứng viên bằng `C = customers(customer_id)`:

\[
Qualified
=C-\pi_{customer\_id}\big((C\times S)-R\big).
\]

SQL minh họa:

~~~sql
WITH expected_pairs AS (
    SELECT c.customer_id, rp.product_id
    FROM customers AS c
    CROSS JOIN required_products AS rp
),
missing_pairs AS (
    SELECT customer_id, product_id
    FROM expected_pairs

    EXCEPT

    SELECT customer_id, product_id
    FROM customer_products
)
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM missing_pairs AS m
    WHERE m.customer_id = c.customer_id
)
ORDER BY c.customer_id;
~~~

Với tập bắt buộc `{101,102}`, `missing_pairs` gồm:

| customer_id | product_id còn thiếu |
|---:|---:|
| 2 | 102 |
| 4 | 101 |
| 4 | 102 |
| 5 | 101 |
| 5 | 102 |

Loại các khách có ít nhất một cặp thiếu sẽ còn **1 và 3**.

Lưu ý: tích `C × S` trong ví dụ giúp hiểu định nghĩa nhưng có thể tạo **rất nhiều cặp trung gian** nếu số khách và yêu cầu lớn. Trong hệ thực tế, ưu tiên xem xét truy vấn `NOT EXISTS` hoặc cách SQL khác và kiểm tra kế hoạch thực thi thay vì mặc định tạo toàn bộ tích.

## 10. Những trường hợp biên quyết định tính đúng đắn

### 10.1. Tập yêu cầu S rỗng: “mọi” đúng một cách hiển nhiên

Nếu `S = ∅`, không tồn tại một yêu cầu nào mà đối tượng có thể bỏ sót. Theo logic, mệnh đề:

\[
\forall y\in\varnothing,\ P(x,y)
\]

là **đúng** với mọi `x` trong **tập ứng viên được xét**. Hiện tượng này thường gọi là **chân lý hiển nhiên trên tập rỗng** (*vacuous truth*).

Đối với phép chia chuẩn:

\[
R\div\varnothing=\pi_X(R).
\]

Nếu `R` chỉ chứa khách từng mua, kết quả trong ví dụ tập hợp mục 4 là **K1, K2, K3, K4**; K5 không thuộc `π_X(R)`.

Nhưng với truy vấn SQL mục 7:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
)
ORDER BY c.customer_id;
~~~

nếu `required_products` rỗng, cả **năm khách 1,2,3,4,5** đều được trả về, vì tập ứng viên ở đây là **toàn bộ customers**, không phải `π_X(customer_products)`.

Để tự thử trên schema mẫu và khôi phục dữ liệu sau khi thử:

~~~sql
BEGIN;

DELETE FROM required_products;

-- Chạy lại truy vấn NOT EXISTS ở trên tại đây.
-- Kết quả dự kiến: đủ cả 5 khách.

ROLLBACK;
~~~

**Nếu nghiệp vụ không muốn trường hợp “không có yêu cầu nào” trả về toàn bộ khách**, phải bổ sung chính sách rõ ràng, chẳng hạn yêu cầu tập bắt buộc không rỗng:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (SELECT 1 FROM required_products)
  AND NOT EXISTS (
      SELECT 1
      FROM required_products AS rp
      WHERE NOT EXISTS (
          SELECT 1
          FROM customer_products AS cp
          WHERE cp.customer_id = c.customer_id
            AND cp.product_id = rp.product_id
      )
  )
ORDER BY c.customer_id;
~~~

Khi S rỗng, biến thể này trả về **không có khách nào**. Đây là **quy tắc nghiệp vụ bổ sung**, không phải ngữ nghĩa mặc định của lượng từ phổ quát.

### 10.2. Tập quan hệ R rỗng

Nếu không có khách nào từng mua:

- Với `S` **không rỗng**, không khách nào thỏa.
- Với `S` **rỗng**, phép chia chuẩn `R÷S` trả về tập rỗng vì `π_X(R) = ∅`.
- Với SQL xét ứng viên từ bảng `customers`, `S` rỗng vẫn trả về **mọi khách hiện hữu**.

Sự khác nhau này phát sinh từ **phạm vi ứng viên**, không phải từ cấu trúc `NOT EXISTS`.

### 10.3. Một yêu cầu chưa từng được ai đáp ứng

Nếu bổ sung một sản phẩm bắt buộc mới mà **không khách nào mua**, kết quả sẽ là tập rỗng khi S không rỗng. Một ứng viên chỉ đạt nếu có **đủ tất cả**, nên thiếu cùng một yêu cầu ở mọi khách sẽ loại tất cả.

Với dữ liệu mục 6, nếu `103` được thêm vào tập bắt buộc, chỉ An có `101,102,103`:

~~~sql
-- Minh họa trong giao dịch thử nghiệm:
BEGIN;
INSERT INTO required_products (product_id) VALUES (103);

-- Chạy lại truy vấn mục 7: chỉ còn khách 1 (An).

ROLLBACK;
~~~

Nếu sau đó yêu cầu thêm cả `104`, **không khách nào** của ví dụ có đủ cả `101,102,103,104`. Đây là hành vi đúng, không phải lỗi truy vấn.

### 10.4. Mua thêm sản phẩm không bị loại

An mua `101,102,103` trong khi chỉ yêu cầu `101,102`. An **vẫn đạt** vì điều kiện là `S ⊆ R_An`, không phải `S = R_An`.

Muốn hỏi “khách **chỉ mua đúng** các sản phẩm bắt buộc, không hơn không kém”, cần kiểm tra **hai chiều**:

\[
S\subseteq R_c\quad\text{và}\quad R_c\subseteq S.
\]

Đây là bài toán **bằng nhau của hai tập hợp**, khác với phép chia quan hệ thông thường. Trong ví dụ, Chi mua đúng `101,102`, còn An mua thừa `103`.

### 10.5. Dữ liệu trùng và ngữ nghĩa tập hợp so với đa tập

Đại số quan hệ cổ điển không lưu hai bộ giống nhau. Nhưng một bảng nhật ký giao dịch SQL có thể có nhiều dòng cho cùng một cặp khách–sản phẩm.

Với câu hỏi “đã từng mua mỗi sản phẩm hay chưa”:

- `NOT EXISTS` kiểm tra **sự tồn tại** nên không bị tăng kết quả chỉ vì một cặp xuất hiện nhiều lần.
- `COUNT(DISTINCT product_id)` giảm tác động của các lần mua trùng khi viết truy vấn đếm.
- `COUNT(*)` hoặc `COUNT(product_id)` trên giao dịch có thể cho **kết luận sai**, vì đang đếm lần giao dịch chứ không phải sản phẩm phân biệt.
- Khóa `PRIMARY KEY(customer_id,product_id)` trong ví dụ dùng để biểu diễn **tập cặp**, không nên áp lên bảng giao dịch nếu nghiệp vụ cho phép mua lại cùng một mặt hàng.

### 10.6. NULL trong thuộc tính dùng để chia

Trong lý thuyết quan hệ, các phép toán tập hợp dựa vào giá trị có thể so sánh nhất quán. Trong SQL, `NULL` có ngữ nghĩa **không biết/thiếu**, và phép so sánh thông thường:

~~~sql
cp.product_id = rp.product_id
~~~

không cho TRUE nếu một trong hai là NULL. Do đó, một `product_id` NULL trong bảng yêu cầu có thể làm truy vấn `NOT EXISTS` hiểu rằng mọi khách đều thiếu một yêu cầu mà không ai có thể so khớp.

Trong ví dụ mục 6, các `product_id` tham gia chia đều là khóa và **NOT NULL**, nên tránh được sự mơ hồ ấy. Nếu nghiệp vụ thật muốn dùng NULL như một loại điều kiện đặc biệt, phải thiết kế lại **ý nghĩa và phép so sánh tương ứng**; không nên mặc nhiên coi NULL như mã sản phẩm bình thường.

### 10.7. Mọi “mục” hay mọi “tổ hợp mục”?

Giả sử một nhà cung cấp phải cung cấp được **mọi cặp** `(chi_nhanh, loai_dich_vu)` trong một bộ yêu cầu. Kiểm tra “có tất cả chi nhánh” và “có tất cả loại dịch vụ” **tách riêng** vẫn có thể sai.

Ví dụ nhà cung cấp có:

~~~text
(CN1, DICH_VU_A)
(CN2, DICH_VU_B)
~~~

Nhà cung cấp có mặt ở cả CN1/CN2 và cả A/B, nhưng **không** đáp ứng:

~~~text
(CN1, DICH_VU_B)
(CN2, DICH_VU_A)
~~~

Nếu tập yêu cầu `S` gồm các **cặp**, `Y` của phép chia cũng phải là **cặp**. Kết quả phụ thuộc sự hiện diện của **từng tổ hợp đúng**, không chỉ các thành phần riêng rẽ.

## 11. Mở rộng sang nhiều đối tượng và phạm vi nghiệp vụ

### 11.1. Sinh viên hoàn thành mọi học phần bắt buộc trong một chương trình

Giả sử có bốn quan hệ (lược đồ mang tính mô tả, chưa tạo bảng vật lý ở mục này):

~~~text
students(student_id)
student_programs(student_id, program_id)
program_requirements(program_id, course_id)
course_completions(student_id, course_id, passed)
~~~

Yêu cầu: tìm **cặp sinh viên–chương trình** mà sinh viên đó đã hoàn thành **mọi học phần bắt buộc của đúng chương trình ấy**.

~~~sql
-- Giả định các bảng bên trên đã tồn tại với khóa tương ứng.
SELECT sp.student_id, sp.program_id
FROM student_programs AS sp
WHERE NOT EXISTS (
    SELECT 1
    FROM program_requirements AS pr
    WHERE pr.program_id = sp.program_id
      AND NOT EXISTS (
          SELECT 1
          FROM course_completions AS cc
          WHERE cc.student_id = sp.student_id
            AND cc.course_id = pr.course_id
            AND cc.passed = TRUE
      )
)
ORDER BY sp.program_id, sp.student_id;
~~~

Điểm mới so với ví dụ khách hàng:

1. **Tập ứng viên `X` có hai thuộc tính**: `(student_id,program_id)`.
2. **Tập yêu cầu phụ thuộc ứng viên**: mỗi chương trình có tập `course_id` riêng.
3. `cc.passed = TRUE` là một phần của định nghĩa **“đã hoàn thành”**; đã đăng ký nhưng chưa đạt không đủ điều kiện.
4. Nếu chương trình chưa khai báo học phần bắt buộc nào, cách viết này coi **mọi sinh viên thuộc chương trình đó** đều thỏa; muốn loại trường hợp đó phải thêm quy tắc.

Đây là mẫu **phép chia có tham số** (*parameterized division*): với mỗi chương trình, ta dùng một tập yêu cầu khác nhau. Về mặt logic vẫn là “không tồn tại học phần bắt buộc mà sinh viên chưa hoàn thành”.

Nếu học phần được học lại nhiều lần, dữ liệu `course_completions` có thể có nhiều bản ghi. Cần xác định đạt yêu cầu khi **có ít nhất một lần thi đạt**, hay chỉ tính **kết quả gần nhất**. Thay đổi quy tắc này sẽ thay đổi mệnh đề điều kiện trong truy vấn con.

### 11.2. Một cặp nhà cung cấp–sản phẩm phục vụ mọi chi nhánh

Xét:

~~~text
SUPPLY(supplier_id, product_id, branch_id)
TARGET_BRANCHES(branch_id)
~~~

Yêu cầu: “Tìm những **cặp nhà cung cấp–sản phẩm** có mặt ở **mọi chi nhánh được chọn**”. Khi đó:

~~~text
X = (supplier_id, product_id)
Y = (branch_id)
S = TARGET_BRANCHES
R = SUPPLY
~~~

SQL khung:

~~~sql
-- Giả định hai bảng supply và target_branches đã có.
SELECT DISTINCT
    candidate.supplier_id,
    candidate.product_id
FROM supply AS candidate
WHERE NOT EXISTS (
    SELECT 1
    FROM target_branches AS b
    WHERE NOT EXISTS (
        SELECT 1
        FROM supply AS s
        WHERE s.supplier_id = candidate.supplier_id
          AND s.product_id = candidate.product_id
          AND s.branch_id = b.branch_id
    )
)
ORDER BY candidate.supplier_id, candidate.product_id;
~~~

`SELECT DISTINCT` bảo đảm kết quả liệt kê **cặp X duy nhất**. Ở đây tập ứng viên là các cặp `(supplier_id,product_id)` đã xuất hiện trong `supply`, đúng tinh thần `π_X(R)` của phép chia chuẩn. Nếu muốn xét cả những cặp chưa từng xuất hiện khi yêu cầu rỗng, phải cung cấp một quan hệ ứng viên khác.

### 11.3. Điều kiện theo thời gian và trạng thái

Trong nghiệp vụ thực tế, định nghĩa “đã mua” có thể là:

- Đã có **ít nhất một đơn thanh toán thành công** trước một thời điểm.
- Đã mua **trong một quý**, không phải trong mọi thời gian.
- Đã nhận đủ hàng, **không tính các dòng bị hoàn tiền/hủy**.
- Đã mua theo **một tenant hoặc một cửa hàng**, không tính dữ liệu từ tenant khác.

Khi đó `R` phải là **tập các cặp hợp lệ sau khi lọc**. Ví dụ logic:

~~~text
R =
  DISTINCT (customer_id, product_id)
  từ các dòng đơn
  WHERE status = 'PAID'
    AND paid_at thuộc kỳ báo cáo
    AND tenant_id = tenant được chọn

S =
  các product_id bắt buộc
  WHERE catalog_id = catalog đang xét
    AND is_required = TRUE
~~~

Sau đó áp dụng `R ÷ S` hoặc SQL tương đương. Không lọc nguồn dữ liệu đúng phạm vi có thể làm một khách “đạt” nhờ những giao dịch **không liên quan**.

Nếu danh sách yêu cầu thay đổi theo thời gian, câu “đã hoàn thành mọi điều kiện” có thể cần tham chiếu **phiên bản tập yêu cầu** tại thời điểm đăng ký hoặc chốt kết quả, thay vì danh sách hiện hành. Đó là vấn đề **định nghĩa nghiệp vụ và lịch sử**, không chỉ vấn đề cú pháp SQL.

## 12. Hiệu năng và tính đúng đắn khi triển khai SQL

### 12.1. Truy vấn logic không đồng nghĩa với thứ tự vật lý

Ba cách diễn đạt:

- `NOT EXISTS` kép;
- `EXCEPT` rồi kiểm tra tập thiếu;
- `GROUP BY ... HAVING COUNT(DISTINCT ...)`;

có thể cho kết quả **tương đương** khi cùng tập ứng viên, cùng tập yêu cầu, dữ liệu được xử lý đúng về NULL và trùng lặp. Nhưng DBMS có thể chọn những kế hoạch khác nhau: anti join, hash aggregate, nested loop, sắp xếp hay truy cập chỉ mục.

Không nên khẳng định “`NOT EXISTS` luôn nhanh nhất” hoặc “`GROUP BY` luôn chậm nhất”. Cần đánh giá **kích thước bảng, tỷ lệ đối tượng đủ điều kiện, số yêu cầu, chỉ mục và kế hoạch truy vấn thực tế**.

### 12.2. Chỉ mục phù hợp

Trong dữ liệu ví dụ:

~~~sql
PRIMARY KEY (customer_id, product_id)
~~~

trên `customer_products` tạo một chỉ mục duy nhất, hữu ích khi tìm xem **một khách có mua một sản phẩm cụ thể không**. Cả `customers(customer_id)` và `required_products(product_id)` đều đã có chỉ mục từ khóa chính tương ứng.

Nếu còn truy vấn nhiều theo hướng **từ sản phẩm đến danh sách khách**, có thể cân nhắc thêm:

~~~sql
-- Chỉ thêm nếu workload cho thấy có ích.
CREATE INDEX idx_customer_products_product_customer
    ON customer_products(product_id, customer_id);
~~~

Chỉ mục này có thể tăng chi phí ghi và lưu trữ, nên không nhất thiết cần trong mọi hệ thống. Việc tạo thêm một chỉ mục trùng thứ tự `(customer_id,product_id)` với khóa chính thường là dư thừa.

### 12.3. Đánh giá kế hoạch

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS rp
    WHERE NOT EXISTS (
        SELECT 1
        FROM customer_products AS cp
        WHERE cp.customer_id = c.customer_id
          AND cp.product_id = rp.product_id
    )
);
~~~

Trong PostgreSQL, `ANALYZE` làm truy vấn được **thực thi thật** để thu thập số liệu, còn `BUFFERS` cung cấp thông tin bộ đệm khi được hỗ trợ. Với `SELECT` trong ví dụ này, truy vấn không ghi dữ liệu, nhưng có thể tiêu tốn tài nguyên nếu bảng lớn. Nên thử với dữ liệu đại diện và theo quy trình vận hành an toàn.

Hãy quan sát **số dòng ước lượng/thực tế, kiểu JOIN, số lần lặp, thời gian thực thi, bộ nhớ và I/O**. Nếu S nhỏ nhưng C cực lớn, chiến lược phù hợp có thể khác trường hợp S lớn và R rất thưa.

### 12.4. Ràng buộc và giao dịch vẫn quan trọng

Kết quả “đã thỏa mọi điều kiện” dựa trên **ảnh chụp dữ liệu mà truy vấn đọc được** theo mức cô lập giao dịch. Nếu trong lúc truy vấn có giao dịch khác bổ sung yêu cầu hoặc thu hồi sự kiện “đã thỏa”, kết luận có thể thay đổi.

Với một quyết định nghiệp vụ quan trọng như **cấp chứng nhận hoàn thành** hoặc **chấp thuận thanh toán**, cần quy định rõ thời điểm chốt và bảo vệ quy trình đọc–ra quyết định–ghi kết quả bằng giao dịch, phiên bản yêu cầu, mức cô lập hoặc cơ chế phù hợp. Một truy vấn `NOT EXISTS` đúng về logic không tự bảo đảm quyết định vẫn đúng sau khi dữ liệu nguồn đã đổi.

## 13. Checklist chuyển câu “mọi điều kiện” thành truy vấn

Trước khi viết SQL, hãy trả lời:

1. **Đối tượng cần tìm là gì?** Một khách, một nhân viên, hay một cặp `(nhà cung cấp, sản phẩm)`?
2. **Tập ứng viên C lấy từ đâu?** Bảng thực thể độc lập hay chỉ `π_X(R)`?
3. **Tập yêu cầu S gồm gì?** Một cột hay nhiều cột, yêu cầu hiện hành hay phiên bản lịch sử?
4. **Quan hệ R nói rằng một yêu cầu đã được thỏa khi nào?** Mua rồi, thanh toán rồi, thi đạt, hay chỉ đăng ký?
5. **Có những cặp không liên quan cần lọc không?** Theo tenant, kỳ thời gian, khu vực, trạng thái, sản phẩm được kích hoạt?
6. **Có cho phép thỏa thêm yêu cầu ngoài S không?** Phép chia chuẩn là **có**.
7. **Nếu S rỗng, ứng dụng phải trả gì?** Mọi ứng viên hay không ai theo chính sách bổ sung?
8. **Dữ liệu có trùng hoặc NULL không?** Dùng khóa/`DISTINCT` và điều kiện so sánh hợp lệ.
9. **Có thể tìm “yêu cầu bị thiếu” để kiểm thử không?** Nếu không tìm thấy yêu cầu thiếu, ứng viên phải đạt.
10. **Kết quả có phụ thuộc thời điểm hoặc phiên bản điều kiện không?** Đặc biệt khi dùng để cấp quyền hoặc ghi nhận hoàn thành.
11. **Cần đo hiệu năng không?** Phân tích chỉ mục, số hàng và kế hoạch của dữ liệu thực.

Một nguyên tắc dễ nhớ là viết câu tiếng Việt:

> **“Không tồn tại một yêu cầu bắt buộc nào mà đối tượng này chưa thỏa.”**

Nếu không thể viết rõ câu này, thường là chưa xác định đủ **tập ứng viên**, **tập yêu cầu** hoặc **nghĩa của việc đã thỏa**.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng `EXISTS` một lần để kiểm tra “tất cả”. | `EXISTS` thường chỉ bảo đảm **ít nhất một** cặp khớp. | Viết **NOT EXISTS yêu cầu bị thiếu**. |
| Đếm tất cả dòng mua và so với số yêu cầu. | Mua nhiều sản phẩm khác hoặc lặp một sản phẩm có thể làm đủ số lượng nhưng không đủ **từng yêu cầu**. | Chỉ đếm phần giao với yêu cầu, dùng `DISTINCT` khi cần. |
| Dùng `INNER JOIN` và GROUP BY mà quên S rỗng. | Không tạo được nhóm khi danh sách yêu cầu rỗng. | Xác định tập ứng viên bằng bảng riêng và dùng mẫu giữ toàn bộ ứng viên. |
| Trả về mọi khách trong SQL nhưng gọi đó là `R ÷ S` chuẩn khi S rỗng. | Phép chia chuẩn chỉ xét `π_X(R)`. | Nói rõ phép chia đang dùng **tập ứng viên C** mở rộng. |
| Nghĩ rằng khách mua thêm sản phẩm khác thì không đạt. | “Tất cả S” là **bao hàm S**, không phải bằng đúng S. | Phân biệt `S ⊆ R_x` với `S = R_x`. |
| Chỉ kiểm tra đủ số chi nhánh và đủ số loại dịch vụ riêng rẽ. | Có thể thiếu các **cặp** chi nhánh–dịch vụ cụ thể. | Chia theo đúng nhóm thuộc tính `Y` gồm toàn bộ cặp. |
| Cho phép NULL ở thuộc tính so khớp mà không quy định ngữ nghĩa. | Phép `=` với NULL không cho TRUE. | Định nghĩa giá trị bắt buộc và dùng `NOT NULL` khi phù hợp. |
| Đếm mọi đơn hàng bất kể đã thanh toán/hủy. | Một yêu cầu có thể chưa thực sự được thỏa. | Tạo R từ dữ liệu theo đúng **trạng thái nghiệp vụ**. |
| S dùng yêu cầu hiện tại để đánh giá thành tích từ kỳ trước. | Danh sách thay đổi làm kết luận lịch sử sai. | Quản lý phiên bản S hoặc mốc hiệu lực. |
| Dựng vật lý mọi cặp `C × S` mà chưa cân nhắc kích thước. | Số cặp trung gian có thể rất lớn. | Dùng `NOT EXISTS`/`EXCEPT` phù hợp và kiểm tra kế hoạch. |
| Dùng truy vấn đúng nhưng cấp quyền trong giao dịch thiếu bảo vệ. | Điều kiện có thể đổi giữa lúc kiểm tra và cấp quyền. | Gắn kết quả với phiên bản và thiết kế giao dịch phù hợp. |

## 15. Tự kiểm tra và bài tập thực hành

### Bài 1. Tính phép chia bằng tay

Cho:

~~~text
R(A,B):
(x,1), (x,2), (x,3),
(y,1), (y,3),
(z,1), (z,2)

S(B): {1,2}
~~~

Hãy tìm `R ÷ S`.

**Đáp án:** `{x,z}`. `x` có cả 1,2 và thêm 3; `z` có 1,2; `y` thiếu 2.

### Bài 2. Biểu diễn bằng hiệu tập hợp

Từ dữ liệu bài 1, hãy tìm `(π_A(R) × S) − R` và suy ra phép chia.

**Đáp án:** tập cặp thiếu là `{(y,2)}`. Do đó:

~~~text
π_A(R) = {x,y,z}
π_A(Missing) = {y}
R ÷ S = {x,z}
~~~

### Bài 3. Phân biệt ∀ và ∃

Với yêu cầu `S = {P1,P2,P3}`, khách A mua `P1`, khách B mua `P1,P2`. Ai thỏa “mua ít nhất một” và ai thỏa “mua tất cả”?

**Đáp án:** cả A và B đều mua **ít nhất một** sản phẩm bắt buộc; **không ai** mua **tất cả** vì cả hai thiếu P3.

### Bài 4. Tập yêu cầu rỗng

Cho `R = {(a,1),(b,2)}` và `S = ∅`. Phép chia chuẩn trả gì? Nếu có bảng ứng viên `C = {a,b,c}` và SQL dùng mẫu `FROM C WHERE NOT EXISTS (...)` thì sao?

**Đáp án:** `R ÷ ∅ = π_A(R) = {a,b}`. Truy vấn xét `C` trả `{a,b,c}`. Cả hai hợp lý vì **phạm vi ứng viên khác nhau**.

### Bài 5. Vì sao COUNT(*) sai?

Danh sách bắt buộc gồm `{P1,P2}`. Khách A mua `P3,P4`, khách B mua `P1,P2,P3`. Truy vấn đếm tổng số sản phẩm và yêu cầu `COUNT(*) = 2` sẽ sai ra sao?

**Đáp án:** nó chọn A dù A **không mua P1,P2**, và có thể bỏ B vì B mua ba sản phẩm. Phải đếm **số yêu cầu khác nhau đã được đáp ứng**.

### Bài 6. Viết lại bằng SQL

Hãy viết truy vấn tìm sinh viên đã hoàn thành **mọi học phần bắt buộc** từ `students(student_id)`, `required_courses(course_id)` và `passed_courses(student_id, course_id)`.

**Gợi ý đáp án:**

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM required_courses AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM passed_courses AS p
        WHERE p.student_id = s.student_id
          AND p.course_id = r.course_id
    )
);
~~~

Nếu `required_courses` rỗng, câu truy vấn trả **mọi sinh viên** trong `students`.

### Bài 7. Tập yêu cầu phụ thuộc chương trình

Vì sao một truy vấn `WHERE NOT EXISTS (SELECT 1 FROM program_requirements ...)` có thể sai nếu không có điều kiện `program_id = sp.program_id`?

**Đáp án:** nó sẽ buộc sinh viên phải hoàn thành cả học phần của **các chương trình khác**, thay vì chỉ tập bắt buộc của chương trình đang xét. Phải ràng buộc S theo đúng ứng viên.

### Bài 8. Mọi cặp điều kiện

Một đơn vị cung cấp dịch vụ tại CN1 và CN2, có cả dịch vụ A và B, nhưng chỉ cung cấp A ở CN1 và B ở CN2. Đơn vị có đáp ứng yêu cầu “mỗi chi nhánh đều có cả hai dịch vụ A, B” không?

**Đáp án:** **không**. Cần bốn cặp `(CN1,A), (CN1,B), (CN2,A), (CN2,B)`; hiện thiếu hai cặp chéo.

### Bài 9. NULL và dữ liệu giao dịch trùng

Vì sao nên dùng cặp ID `NOT NULL` và `COUNT(DISTINCT)` khi áp dụng phép chia cho dữ liệu giao dịch SQL?

**Đáp án:** so sánh với NULL có thể không cho TRUE, dẫn đến yêu cầu không được nhận diện là đã thỏa; đồng thời nhiều giao dịch của một sản phẩm có thể làm **đếm thừa** nếu dùng `COUNT(*)`. Chọn dữ liệu phù hợp làm tập cặp hoặc sử dụng `DISTINCT`.

### Bài 10. Chọn một biến thể truy vấn

Một hệ thống có 5 triệu khách, vài chục sản phẩm bắt buộc và hàng trăm triệu sự kiện mua. Có thể khẳng định `GROUP BY` luôn nhanh hơn `NOT EXISTS` không? Cần đánh giá những gì?

**Đáp án:** không thể khẳng định chỉ từ cú pháp. Cần xác định tập ứng viên, độ chọn lọc, chỉ mục như `(customer_id, product_id)`, chi phí tạo tập cặp phân biệt, kế hoạch anti join/tổng hợp, I/O và thời gian truy vấn trên dữ liệu đại diện.

### Bài 11. Phân biệt “tất cả” và “chỉ”

Khách A mua `{P1,P2,P3}`; `S = {P1,P2}`. A có đạt phép chia không? A có thỏa yêu cầu “chỉ mua các sản phẩm trong S” không?

**Đáp án:** A **đạt phép chia** vì `S ⊆ R_A`; A **không thỏa “chỉ mua trong S”** vì còn P3 ngoài tập yêu cầu. Muốn khẳng định tập mua đúng bằng S, cần kiểm tra cả hai chiều.

### Bài 12. Kiểm tra phạm vi thời gian

Sinh viên hoàn thành tất cả học phần bắt buộc **của chương trình phiên bản 2025**, nhưng năm 2026 chương trình bổ sung một học phần mới. Có nên dùng danh sách năm 2026 để kết luận sinh viên chưa hoàn thành năm 2025 không?

**Đáp án:** không được mặc định như vậy. Cần xác định quy tắc công nhận theo phiên bản chương trình và thời điểm chốt; lượng từ “mọi” chỉ có ý nghĩa khi **tập S được xác định đúng theo thời gian**.

## 16. Ghi nhớ

1. **Phép chia quan hệ `R(X,Y) ÷ S(Y)`** trả về các `x` thỏa **tất cả** `y` bắt buộc, tức `S ⊆ R_x`.
2. Công thức cơ bản: `R ÷ S = π_X(R) − π_X((π_X(R) × S) − R)`. Tư tưởng cốt lõi là **loại những đối tượng có ít nhất một cặp yêu cầu còn thiếu**.
3. Trong SQL, cách diễn đạt trực tiếp thường là **hai lớp `NOT EXISTS`**, cũng có thể dùng `EXCEPT` hoặc **`COUNT(DISTINCT)` trên phần giao** giữa dữ liệu đã thỏa và tập yêu cầu.
4. **Đếm nhiều không có nghĩa đáp ứng đủ mọi mục**; khách mua nhiều lần cùng sản phẩm hoặc mua nhiều sản phẩm ngoài danh sách vẫn có thể thiếu một yêu cầu bắt buộc.
5. **Tập yêu cầu rỗng là trường hợp đặc biệt:** phép chia chuẩn trả `π_X(R)`, còn SQL xét ứng viên từ một bảng độc lập có thể trả **mọi ứng viên**, kể cả đối tượng chưa có quan hệ nào.
6. Cần định nghĩa rõ **tập ứng viên, tập yêu cầu, trạng thái đã thỏa, phạm vi thời gian, tenant, tính trùng lặp và NULL** trước khi viết truy vấn.
7. Một câu hỏi an toàn để tự kiểm tra logic là: **“Có tồn tại bất kỳ yêu cầu bắt buộc nào mà đối tượng này còn thiếu không?”** Nếu **không tồn tại**, đối tượng thỏa “mọi điều kiện”.
