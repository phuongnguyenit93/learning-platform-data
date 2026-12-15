# DEFAULT khác với ràng buộc kiểm tra như thế nào

Giả sử một hệ thống bán hàng có cột `status` trong bảng đơn hàng. Khi khách tạo đơn mới, ứng dụng thường muốn trạng thái ban đầu là `NEW`. Tuy nhiên, ứng dụng không được phép ghi một trạng thái tùy tiện như `ARCHIVED`. Hai yêu cầu trông gần nhau nhưng thực chất khác nhau:

- **`DEFAULT`** trả lời: *“Nếu câu lệnh ghi không chỉ định giá trị cho cột, cơ sở dữ liệu nên điền giá trị gì?”*
- **`CHECK`** trả lời: *“Một giá trị hoặc tổ hợp giá trị đã được ghi vào dòng có thỏa quy tắc hợp lệ hay không?”*

`DEFAULT` là **quy tắc cung cấp giá trị mặc định**, còn `CHECK` là **ràng buộc toàn vẹn**. Chúng có thể được khai báo trên cùng một cột nhưng không thay thế chức năng của nhau. Trong nhiều thiết kế, cần thêm `NOT NULL` để bảo đảm cột thực sự có giá trị.

Bài học thuộc chương **Ràng buộc toàn vẹn** của học phần **DATABASE_FUNDAMENTALS**. Hiểu rõ sự khác biệt này giúp thiết kế cấu trúc bảng và khóa, chọn kiểu dữ liệu, viết SQL đúng, giữ dữ liệu nhất quán trong giao dịch và vận hành hệ quản trị cơ sở dữ liệu đáng tin cậy.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ý nghĩa của `DEFAULT`, `CHECK` và `NOT NULL` bằng tình huống thực tế.
2. Dự đoán hành vi khi `INSERT` bỏ qua cột, chỉ định `DEFAULT`, truyền giá trị hợp lệ hoặc truyền `NULL` tường minh.
3. Hiểu cách `CHECK` xác thực `INSERT` và `UPDATE`, bao gồm trường hợp biểu thức trả về **UNKNOWN** do `NULL`.
4. Phân biệt giá trị mặc định với ràng buộc miền, ràng buộc giữa nhiều cột, khóa chính, khóa ngoại và tính duy nhất.
5. Thiết kế bảng PostgreSQL kết hợp giá trị mặc định và nhiều ràng buộc cho trạng thái, số tiền và thời gian.
6. Nhận diện các lỗi thường gặp khi thay đổi schema, truyền dữ liệu qua API và dựa vào `DEFAULT` để che giấu dữ liệu thiếu.

## 2. Hai chức năng khác nhau trong một lược đồ

Xét cột số lần thử lại một tác vụ:

~~~sql
retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0)
~~~

Trong đó:

- `INTEGER` xác định **kiểu dữ liệu**, tức loại giá trị có thể biểu diễn.
- `DEFAULT 0` đề xuất **giá trị khởi tạo** nếu lệnh ghi bỏ qua cột hoặc yêu cầu dùng mặc định.
- `CHECK (retry_count >= 0)` từ chối **giá trị âm**.
- `NOT NULL` từ chối trường hợp cột **không có giá trị SQL**.

Không có điều khoản nào tự thay thế đầy đủ cho các điều khoản còn lại. Nếu bỏ `DEFAULT`, ứng dụng phải cung cấp giá trị khởi tạo; nếu bỏ `CHECK`, ứng dụng có thể ghi `-5`; nếu bỏ `NOT NULL`, câu lệnh có thể ghi `NULL` tường minh.

| Tiêu chí | `DEFAULT` | `CHECK` |
|---|---|---|
| Mục đích | Cung cấp giá trị khi chưa có giá trị được chỉ định trong thao tác ghi. | Kiểm tra điều kiện hợp lệ của dòng dữ liệu. |
| Có tự sinh giá trị? | **Có**, khi điều kiện áp dụng mặc định được thỏa. | **Không**; chỉ chấp nhận hoặc từ chối. |
| Chạy khi `INSERT` bỏ qua cột? | Có; giá trị mặc định được sử dụng nếu đã khai báo. | Có; dòng sau khi hình thành phải qua kiểm tra. |
| Chạy khi `INSERT` có giá trị tường minh? | Thông thường **không** thay thế giá trị được truyền. | Kiểm tra giá trị/dòng được đề nghị ghi. |
| Chạy khi `UPDATE`? | Không tự áp dụng lại, trừ khi lệnh yêu cầu `SET cột = DEFAULT`. | Kiểm tra trạng thái dòng sau cập nhật. |
| Có ngăn `NULL`? | **Không**. | Không nhất thiết: biểu thức UNKNOWN thường được chấp nhận. |
| Có bảo đảm tính duy nhất? | Không. | Không thay thế `UNIQUE`/`PRIMARY KEY`. |
| Vai trò trong thiết kế | Chính sách khởi tạo và tiện lợi khi ghi. | Quy tắc toàn vẹn dữ liệu được DBMS thực thi. |

**Điểm mấu chốt:** `DEFAULT` trả lời câu hỏi *“Điền gì?”*; `CHECK` trả lời *“Có được phép lưu không?”*. Một giá trị mặc định cũng phải đáp ứng những ràng buộc áp dụng cho cột và dòng.

## 3. DEFAULT hoạt động như thế nào?

### 3.1. Đặt mặc định khi tạo bảng

Ví dụ **PostgreSQL**:

~~~sql
CREATE TABLE job_queue (
    job_id      BIGINT PRIMARY KEY,
    status      VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    retry_count INTEGER NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note        TEXT
);
~~~

Khi không chỉ định `status`, `retry_count` hoặc `created_at`, DBMS sử dụng các biểu thức mặc định tương ứng. Với `note` không có mặc định và được phép thiếu, giá trị mới thường là `NULL`.

~~~sql
INSERT INTO job_queue (job_id)
VALUES (1)
RETURNING job_id, status, retry_count, created_at, note;
~~~

Kết quả có `status = 'PENDING'`, `retry_count = 0`, `created_at` lấy từ thời điểm do DBMS xác định và `note = NULL`. Đây là giá trị khởi tạo, **không phải ràng buộc kiểm tra**.

### 3.2. Khi nào DEFAULT được sử dụng?

Trong PostgreSQL và nhiều DBMS quan hệ, có hai cách thông dụng:

**Cách 1 – bỏ qua cột trong danh sách `INSERT`:**

~~~sql
INSERT INTO job_queue (job_id, note)
VALUES (2, 'Chờ xử lý');
~~~

**Cách 2 – sử dụng từ khóa `DEFAULT` tường minh:**

~~~sql
INSERT INTO job_queue (job_id, status, retry_count)
VALUES (3, DEFAULT, DEFAULT);
~~~

Cả hai ví dụ đều dùng các giá trị mặc định cho `status` và `retry_count`. Không nên nhầm từ khóa SQL `DEFAULT` với chuỗi văn bản `'DEFAULT'`: chuỗi đó là một giá trị người dùng truyền vào và không kích hoạt cơ chế mặc định.

### 3.3. Truyền NULL tường minh không giống bỏ qua cột

Đây là khác biệt rất quan trọng. Với bảng có `status VARCHAR(16) NOT NULL DEFAULT 'PENDING'`:

~~~sql
-- Hợp lệ: dùng DEFAULT để nhận 'PENDING'.
INSERT INTO job_queue (job_id, status)
VALUES (4, DEFAULT);

-- Thất bại: đã truyền NULL tường minh, vi phạm NOT NULL.
INSERT INTO job_queue (job_id, status)
VALUES (5, NULL);
~~~

Ở câu thứ hai, `DEFAULT` **không tự thay `NULL` thành `'PENDING'`**. Nếu cột có thể NULL, câu lệnh tương tự có thể ghi NULL thành công dù đã khai báo DEFAULT.

Điều này ảnh hưởng tới ứng dụng gửi JSON hoặc dùng ORM: trường **bị bỏ qua** và trường **được gửi với giá trị null** có thể dẫn đến hành vi khác nhau. Cần thiết kế hợp đồng API, mã ánh xạ và câu lệnh SQL thống nhất.

### 3.4. Giá trị mặc định có thể là biểu thức

Ngoài hằng số, DBMS có thể hỗ trợ các hàm/biểu thức được phép trong khai báo mặc định:

~~~sql
CREATE TABLE events (
    event_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event_type  TEXT NOT NULL DEFAULT 'CREATED'
);
~~~

`CURRENT_TIMESTAMP` được DBMS đánh giá theo quy tắc thời gian của hệ quản trị. Trong PostgreSQL, nó biểu diễn thời điểm bắt đầu giao dịch, nên nhiều dòng thêm trong cùng giao dịch có thể nhận cùng timestamp. Cú pháp `GENERATED ... AS IDENTITY` là một **cơ chế sinh định danh chuyên dụng**, không chỉ đơn thuần là hằng số mặc định.

Trong PostgreSQL, biểu thức mặc định của một cột **không được tham chiếu trực tiếp một cột khác của cùng dòng**. Nếu cần cột có giá trị tính toán từ các cột khác, cần nghiên cứu **generated column**, phép tính trong truy vấn hoặc cơ chế khác mà DBMS hỗ trợ. Không nên viết `DEFAULT (quantity * unit_price)` rồi giả định hệ quản trị sẽ chấp nhận.

### 3.5. DEFAULT có tự chạy lại khi UPDATE không?

**Không.** Giá trị mặc định thông thường được áp dụng khi chèn dòng và cần cung cấp giá trị cho cột. Cập nhật một thuộc tính khác không khiến `created_at` tự thay đổi hoặc `retry_count` tự trở về 0:

~~~sql
UPDATE job_queue
SET note = 'Đang phân tích'
WHERE job_id = 1;
~~~

Nếu có chủ đích đặt lại một cột về mặc định, PostgreSQL hỗ trợ:

~~~sql
UPDATE job_queue
SET retry_count = DEFAULT
WHERE job_id = 1;
~~~

Để theo dõi **thời điểm cập nhật gần nhất**, nên có thuộc tính `updated_at` và cập nhật bằng logic ứng dụng, trigger hoặc tính năng chuyên biệt của DBMS. Khai báo `updated_at DEFAULT CURRENT_TIMESTAMP` **chỉ giúp đặt giá trị ban đầu**, không tự cập nhật ở mọi thao tác `UPDATE`.

## 4. CHECK hoạt động như thế nào?

### 4.1. CHECK diễn đạt một điều kiện hợp lệ

`CHECK (biểu_thức)` yêu cầu biểu thức phù hợp khi dòng được thêm hoặc sửa. Ví dụ:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

`CHECK (quantity >= 0)` **không gán** số lượng 0 nếu ứng dụng quên gửi số lượng. Nó chỉ từ chối số âm:

~~~sql
-- Hợp lệ: quantity không âm.
INSERT INTO inventory (product_id, quantity, unit_price)
VALUES (101, 0, 199000.00);

-- Thất bại: quantity âm.
INSERT INTO inventory (product_id, quantity, unit_price)
VALUES (102, -3, 199000.00);

-- Thất bại: quantity thiếu, vi phạm NOT NULL.
INSERT INTO inventory (product_id, unit_price)
VALUES (103, 199000.00);
~~~

Mỗi lệnh lỗi nên được chạy riêng khi thử nghiệm. Nếu chạy chúng bên trong cùng một transaction PostgreSQL, sau một lỗi giao dịch có thể ở trạng thái bị hủy và cần `ROLLBACK` trước khi thực hiện các câu lệnh tiếp theo.

### 4.2. CHECK không chỉ kiểm tra một cột

Một ràng buộc `CHECK` có thể kiểm tra **mối liên hệ giữa nhiều cột của cùng dòng**:

~~~sql
CREATE TABLE discount_rules (
    rule_id         BIGINT PRIMARY KEY,
    minimum_spend   NUMERIC(12, 2) NOT NULL CHECK (minimum_spend >= 0),
    maximum_spend   NUMERIC(12, 2) NOT NULL CHECK (maximum_spend >= 0),
    discount_rate   NUMERIC(5, 4) NOT NULL
                    CHECK (discount_rate BETWEEN 0 AND 1),
    CONSTRAINT spend_range_valid
        CHECK (maximum_spend >= minimum_spend)
);
~~~

Ở đây, `CHECK (maximum_spend >= minimum_spend)` không thể được thay bằng `DEFAULT`. Một giá trị mặc định không giải quyết được việc **hai số khác nhau phải có quan hệ hợp lệ**.

Các phép kiểm tra cần so sánh **giữa nhiều dòng** hoặc **giữa hai bảng** (ví dụ mã khách có tồn tại, mã đơn không trùng) thường thuộc về `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` hoặc cơ chế giao dịch/thực thi phù hợp. Trong PostgreSQL, không nên dùng `CHECK` với truy vấn phụ tới bảng khác để mô phỏng khóa ngoại.

### 4.3. CHECK áp dụng với cả INSERT và UPDATE

Giả sử tồn kho sản phẩm 101 là 0, lệnh sau bị từ chối vì tạo giá trị âm:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101;
~~~

Ràng buộc `CHECK` bảo vệ dữ liệu khi nhiều đường ghi cùng sử dụng bảng, thay vì chỉ dựa vào giao diện nhập liệu. Tuy nhiên, **một CHECK cho dòng không tự giải quyết tất cả bài toán cạnh tranh giao dịch**. Nếu nhiều giao dịch cùng thay đổi số lượng, còn phải xét khóa, mức cô lập và điều kiện cập nhật.

### 4.4. CHECK và logic ba giá trị của NULL

Trong SQL, biểu thức điều kiện có thể trả **TRUE**, **FALSE** hoặc **UNKNOWN**. Theo ngữ nghĩa `CHECK` phổ biến:

| Kết quả biểu thức CHECK | Dòng có được chấp nhận không? |
|---|---|
| **TRUE** | Có, nếu không vi phạm ràng buộc nào khác. |
| **FALSE** | Không; vi phạm CHECK. |
| **UNKNOWN** (thường do NULL) | Có, nếu không vi phạm ràng buộc khác. |

Ví dụ:

~~~sql
CREATE TABLE samples (
    sample_id BIGINT PRIMARY KEY,
    score     INTEGER CHECK (score BETWEEN 0 AND 100)
);

-- Được chấp nhận: điều kiện CHECK cho UNKNOWN do score = NULL.
INSERT INTO samples (sample_id, score)
VALUES (1, NULL);

-- Bị từ chối: điều kiện CHECK cho FALSE.
INSERT INTO samples (sample_id, score)
VALUES (2, -10);
~~~

Nếu `score` **bắt buộc phải được cung cấp**, phải kết hợp:

~~~sql
score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)
~~~

Đừng hiểu `CHECK (score >= 0)` là một cách viết khác của `NOT NULL`. Hai ràng buộc giải quyết hai yêu cầu khác nhau.

## 5. DEFAULT và CHECK phối hợp trong một bảng thực tế

Hãy xây dựng bảng `sales_orders`. Một đơn mới được mặc định trạng thái `NEW` và chưa có giảm giá; mọi số tiền đều không âm, giảm giá không vượt tiền hàng; đơn ở trạng thái đã thanh toán phải có thời điểm thanh toán.

### 5.1. Lược đồ PostgreSQL

~~~sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    subtotal NUMERIC(12, 2) NOT NULL
             CHECK (subtotal >= 0),

    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0
                    CHECK (discount_amount >= 0),

    status VARCHAR(12) NOT NULL DEFAULT 'NEW'
           CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),

    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,

    CONSTRAINT discount_not_exceed_subtotal
        CHECK (discount_amount <= subtotal),

    CONSTRAINT paid_requires_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);
~~~

Giải thích từng quy tắc:

| Thành phần | Vai trò | Điều gì xảy ra nếu vi phạm? |
|---|---|---|
| `discount_amount DEFAULT 0` | Khi không chỉ định giảm giá, khởi tạo 0. | Không tự từ chối giá trị ngoài phạm vi. |
| `status DEFAULT 'NEW'` | Khi không chỉ định trạng thái, khởi tạo đơn mới. | Không tự chặn trạng thái khác. |
| `created_at DEFAULT CURRENT_TIMESTAMP` | Khởi tạo thời điểm tạo bản ghi. | Không tự bảo đảm thời gian do ứng dụng gửi là hợp lệ về nghiệp vụ. |
| `CHECK (subtotal >= 0)` | Không chấp nhận tiền hàng âm. | Giá trị âm bị từ chối. |
| `CHECK (discount_amount >= 0)` | Không chấp nhận giảm giá âm. | Giá trị âm bị từ chối. |
| `CHECK (discount_amount <= subtotal)` | Ràng buộc hai cột cùng dòng. | Giảm giá lớn hơn tiền hàng bị từ chối. |
| `CHECK (status IN (...))` | Giới hạn trạng thái đã định nghĩa. | Mã trạng thái khác bị từ chối. |
| `CHECK (status <> 'PAID' OR paid_at IS NOT NULL)` | Đơn đã thanh toán phải có thời gian thanh toán. | `PAID` với `paid_at = NULL` bị từ chối. |
| `NOT NULL` trên các cột cốt lõi | Bắt buộc phải có giá trị. | Gửi `NULL` tường minh bị từ chối. |

Ràng buộc cuối về thời gian chỉ kiểm tra **một chiều**: nếu `status = 'PAID'` thì `paid_at` phải tồn tại. Nó chưa cấm trường hợp trạng thái `NEW` có `paid_at`. Nếu nghiệp vụ yêu cầu trạng thái và thời gian phải tương ứng **hai chiều**, cần bổ sung điều kiện phù hợp.

### 5.2. Chèn một đơn hợp lệ và nhận DEFAULT

~~~sql
INSERT INTO sales_orders (subtotal)
VALUES (150000.00)
RETURNING order_id, subtotal, discount_amount,
          status, created_at, paid_at;
~~~

Dòng mới có `subtotal = 150000.00`, `discount_amount = 0`, `status = 'NEW'`, `created_at` do DBMS tạo và `paid_at = NULL`. Nó được chấp nhận vì mọi ràng buộc đều thỏa.

Ứng dụng có thể sử dụng mặc định một phần và cung cấp các cột khác:

~~~sql
INSERT INTO sales_orders
    (subtotal, discount_amount, status, paid_at)
VALUES
    (200000.00, DEFAULT, 'PAID', CURRENT_TIMESTAMP)
RETURNING order_id, subtotal, discount_amount, status, paid_at;
~~~

Ở đây `discount_amount` nhận 0 do `DEFAULT`, còn `status` và `paid_at` do câu lệnh xác định. Ràng buộc `paid_requires_time` được thỏa.

### 5.3. Các tình huống bị từ chối

Các câu lệnh sau **minh họa lỗi**, nên thực hiện độc lập:

**Trạng thái không hợp lệ — CHECK từ chối:**

~~~sql
INSERT INTO sales_orders (subtotal, status)
VALUES (150000.00, 'ARCHIVED');
~~~

Giá trị `'ARCHIVED'` đã được chỉ định tường minh. `DEFAULT 'NEW'` không sửa nó; `CHECK (status IN (...))` từ chối.

**NULL tường minh — NOT NULL từ chối:**

~~~sql
INSERT INTO sales_orders (subtotal, discount_amount)
VALUES (150000.00, NULL);
~~~

Mặc dù có `DEFAULT 0`, giá trị `NULL` được truyền tường minh và vi phạm `NOT NULL`.

**Giảm giá vượt số tiền hàng — CHECK nhiều cột từ chối:**

~~~sql
INSERT INTO sales_orders (subtotal, discount_amount)
VALUES (150000.00, 160000.00);
~~~

Giảm giá và tiền hàng riêng lẻ đều không âm, nhưng điều kiện `discount_amount <= subtotal` là FALSE.

**Đã thanh toán nhưng thiếu thời gian — CHECK từ chối:**

~~~sql
INSERT INTO sales_orders (subtotal, status)
VALUES (150000.00, 'PAID');
~~~

Ở đây `paid_at` bị bỏ qua nên là NULL. Không có DEFAULT phù hợp cho `paid_at`, còn trạng thái `PAID` khiến `paid_requires_time` không thỏa.

### 5.4. UPDATE vẫn phải thỏa CHECK

Giả sử đơn `order_id = 1` vừa được thêm bằng câu `INSERT` đầu tiên vào một bảng mới. Chuyển sang trạng thái đã thanh toán cần cập nhật cả thông tin thời gian:

~~~sql
UPDATE sales_orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP
WHERE order_id = 1
  AND status = 'NEW';
~~~

`CHECK` đánh giá **dòng sau khi cập nhật**. Lệnh chỉ ghi được khi các điều kiện hợp lệ. Cần kiểm tra số dòng bị ảnh hưởng; nếu không có đơn 1, hoặc trạng thái đã thay đổi, không có dòng nào được cập nhật.

Nếu muốn đặt lại mức giảm giá theo mặc định:

~~~sql
UPDATE sales_orders
SET discount_amount = DEFAULT
WHERE order_id = 1;
~~~

`DEFAULT` ở đây được gọi **tường minh**; giá trị 0 vẫn phải thỏa `CHECK`. Còn một lệnh chỉ cập nhật `status` sẽ **không tự đặt lại** `discount_amount`.

## 6. Lược đồ quyết định: khi nào dùng DEFAULT, CHECK hay NOT NULL?

~~~mermaid
flowchart TD
    A["Có một thuộc tính cần lưu"] --> B{"Khi tạo dòng mà không gửi giá trị,<br/>có giá trị khởi tạo hợp lý?"}
    B -->|Có| C["Xem xét DEFAULT"]
    B -->|Không| D["Không tự đặt DEFAULT"]
    C --> E{"Dữ liệu có bắt buộc<br/>phải hiện diện?"}
    D --> E
    E -->|Có| F["Thêm NOT NULL"]
    E -->|Không| G["Có thể cho phép NULL"]
    F --> H{"Có quy tắc giá trị<br/>hoặc quan hệ giữa các cột?"}
    G --> H
    H -->|Có| I["Thêm CHECK phù hợp"]
    H -->|Không| J["Không cần CHECK cho quy tắc đó"]
    I --> K["Kiểm tra thêm UNIQUE, FK,<br/>giao dịch và logic nghiệp vụ"]
    J --> K
~~~

Ví dụ lựa chọn cho các trường thường gặp:

| Thuộc tính | DEFAULT có hợp lý? | CHECK/NOT NULL cần gì? | Nhận xét |
|---|---|---|---|
| `retry_count` | Thường có: `0` khi tạo tác vụ. | `NOT NULL CHECK (retry_count >= 0)`. | Chưa retry là một trạng thái đã biết. |
| `created_at` | Thường có: `CURRENT_TIMESTAMP`. | `NOT NULL`; có thể có quy tắc thời gian riêng. | DBMS tự khởi tạo thời điểm, nhưng không tự giữ `updated_at`. |
| `order_status` | Có nếu mọi đơn mới thật sự ở cùng trạng thái `NEW`. | `NOT NULL CHECK (status IN (...))`. | Không nên dùng trạng thái mặc định để che giấu sự kiện chưa xác định. |
| `discount_amount` | Có thể `0` nếu “không nhập” thật sự là “không giảm giá”. | `NOT NULL` và kiểm tra phạm vi. | Nếu giảm giá đang chờ tính, 0 có thể gây sai. |
| `unit_price` | Thường **không**: chưa biết giá khác giá bằng 0. | `NOT NULL CHECK (unit_price >= 0)` khi giá bắt buộc. | Không tự coi mọi hàng chưa có giá là hàng miễn phí. |
| `delivered_at` | Thường không. | Có thể NULL; kết hợp điều kiện trạng thái. | Khi chưa giao, không có thời điểm giao. |
| `phone` | Thường không. | Nullable nếu số điện thoại tùy chọn; kiểm tra định dạng nếu được cung cấp. | Chuỗi rỗng không luôn đồng nghĩa với thiếu giá trị. |
| `quantity` | Chỉ có khi nghiệp vụ thực sự mặc định mua một đơn vị. | `NOT NULL CHECK (quantity > 0)`. | `DEFAULT 1` sai nếu người dùng phải chủ động chọn số lượng. |
| `customer_id` | Không nên tạo giá trị giả như 0. | `NOT NULL` và `FOREIGN KEY` khi bắt buộc gắn khách. | CHECK số dương không bảo đảm khách thực sự tồn tại. |

Một cách kiểm tra thiết kế hữu ích là đặt câu hỏi: **“Nếu không ai cung cấp trường này, hệ thống có thật sự *biết* giá trị đúng hay chỉ đang *đoán*?”** Chỉ nên chọn DEFAULT theo trường hợp đầu tiên.

## 7. Các hiểu lầm về DEFAULT và CHECK

### 7.1. “Có DEFAULT thì không thể có NULL”

Sai. `DEFAULT` chỉ cung cấp giá trị khi được áp dụng. Nếu cột cho phép NULL, một lệnh chỉ định `NULL` có thể lưu NULL thành công:

~~~sql
CREATE TABLE task_notes (
    id BIGINT PRIMARY KEY,
    category TEXT DEFAULT 'GENERAL'
);

INSERT INTO task_notes (id, category)
VALUES (1, NULL);
~~~

Sau lệnh này, dòng 1 có `category = NULL`, không phải `'GENERAL'`. Nếu bắt buộc phải có loại, dùng `NOT NULL`. Nếu loại chỉ được thuộc một danh sách, dùng thêm `CHECK` hoặc mô hình danh mục thích hợp.

### 7.2. “Có CHECK thì khỏi cần NOT NULL”

Sai trong nhiều trường hợp. Vì `CHECK` chấp nhận UNKNOWN, `CHECK (amount >= 0)` không tự từ chối `NULL`. Nếu `amount` phải có giá trị, thêm `NOT NULL`. Một biểu thức `CHECK` có thể được viết sao cho trực tiếp cấm NULL, nhưng `NOT NULL` là cách khai báo rõ ràng, được DBMS nhận diện và tối ưu theo ngữ nghĩa riêng.

### 7.3. “CHECK tự sửa giá trị sai thành giá trị hợp lệ”

Sai. `CHECK` không tự làm tròn, chuẩn hóa hoặc đổi `'paid'` thành `'PAID'`. Nó kiểm tra điều kiện sau khi các biểu thức/ép kiểu liên quan đã được DBMS xử lý và từ chối nếu FALSE. Nếu cần chuẩn hóa trước khi lưu, hãy xác định bước xử lý ở ứng dụng, câu lệnh SQL, generated column hoặc trigger phù hợp.

### 7.4. “DEFAULT luôn là giá trị hợp lệ”

Không chắc. Nhà phát triển vẫn có thể khai báo một giá trị mặc định **mâu thuẫn** với ràng buộc:

~~~sql
CREATE TABLE bad_configuration (
    id BIGINT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'UNKNOWN'
        CHECK (state IN ('NEW', 'DONE'))
);

-- Bị từ chối khi dùng DEFAULT 'UNKNOWN'.
INSERT INTO bad_configuration (id)
VALUES (1);
~~~

Đừng hiểu việc lệnh tạo bảng có thể được chấp nhận là bằng chứng mọi lần chèn tương lai đều hợp lệ. **Giá trị tạo ra từ DEFAULT phải đi qua CHECK và các ràng buộc khác**.

### 7.5. “DEFAULT CURRENT_TIMESTAMP sẽ luôn cập nhật thời gian”

Không đúng với `updated_at` khi chỉ đặt DEFAULT. Nó thường được khởi tạo lúc chèn dòng. Cần chủ động cập nhật khi sửa dữ liệu hoặc dùng cơ chế hỗ trợ tự cập nhật của DBMS. `created_at` và `updated_at` có **ý nghĩa vòng đời khác nhau**.

### 7.6. “Dùng CHECK là đủ bảo vệ mọi quy tắc dữ liệu”

Sai. `CHECK` thường thích hợp với điều kiện trên **một dòng**. Các quy tắc như không trùng email, mã sản phẩm phải tồn tại và không được bán vượt tồn kho khi nhiều giao dịch chạy đồng thời còn liên quan đến `UNIQUE`, `FOREIGN KEY`, điều khiển giao dịch và các cơ chế khác.

## 8. Thay đổi DEFAULT hoặc CHECK khi bảng đã có dữ liệu

### 8.1. Đổi DEFAULT có cập nhật các dòng cũ không?

Trong PostgreSQL, **đổi biểu thức DEFAULT của một cột hiện hữu không tự ghi lại giá trị ở những dòng đã lưu**. Ví dụ:

~~~sql
CREATE TABLE example_settings (
    id BIGINT PRIMARY KEY,
    category TEXT
);

INSERT INTO example_settings (id, category)
VALUES (1, NULL);

ALTER TABLE example_settings
ALTER COLUMN category SET DEFAULT 'GENERAL';

INSERT INTO example_settings (id)
VALUES (2);

SELECT id, category
FROM example_settings
ORDER BY id;
~~~

Kết quả là dòng 1 vẫn `NULL`, dòng 2 nhận `'GENERAL'`. Nếu cần cập nhật dữ liệu cũ, phải thiết kế thao tác `UPDATE`/di trú phù hợp và chỉ thay NULL bằng giá trị mới khi **đúng ngữ nghĩa nghiệp vụ**.

Đây là trường hợp **đổi DEFAULT của cột đã tồn tại**. Hành vi khi **thêm hẳn một cột mới có DEFAULT** có thể khác tùy DBMS và phiên bản, nên không được suy ra từ ví dụ này.

### 8.2. Bổ sung CHECK có thể thất bại vì dữ liệu cũ

Giả sử bảng `inventory` đã chứa các dòng có `quantity < 0`, thêm ràng buộc:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT quantity_nonnegative
CHECK (quantity >= 0);
~~~

Trong PostgreSQL mặc định, việc thêm CHECK được xác thực với các dòng hiện có; thao tác có thể thất bại nếu dữ liệu cũ vi phạm. Cần kiểm tra, sửa dữ liệu theo quy trình đáng tin cậy rồi mới áp dụng. Một số DBMS có cơ chế trì hoãn kiểm tra/kiểm chứng ràng buộc, nhưng không nên coi đó là cách chấp nhận dữ liệu sai lâu dài.

Nếu bảng đã có `CHECK (quantity >= 0)` trong định nghĩa, không cần thêm lại cùng ràng buộc; ví dụ trên chỉ minh họa **tình huống di trú** trên bảng chưa có quy tắc ấy.

### 8.3. Quy trình di trú an toàn

1. **Xác định quy tắc mong muốn:** giá trị mặc định mới có hợp lệ ở mọi trường hợp nhập dữ liệu không?
2. **Đo dữ liệu hiện có:** kiểm tra NULL, giá trị sai miền, các trạng thái không hợp lệ và tổng số dòng bị ảnh hưởng.
3. **Xác định cách sửa:** bổ sung giá trị thật, chuyển đổi có kiểm chứng hoặc cách ly dữ liệu lỗi; không đổ giá trị giả hàng loạt để vượt qua CHECK.
4. **Kiểm thử tương thích:** mọi lệnh INSERT/UPDATE, API và chương trình nhập liệu có đáp ứng quy tắc mới không?
5. **Áp dụng thay đổi và theo dõi:** đo tác động đến khóa, thời gian xử lý, lỗi ứng dụng; chuẩn bị phương án khôi phục nếu di trú không thành công.

## 9. DEFAULT, CHECK và dữ liệu từ API hoặc ORM

Giả sử API tiếp nhận đơn hàng ở dạng JSON. Ba cách gửi `discount_amount` có thể dẫn đến ba kết quả khác nhau:

~~~json
{"subtotal": 100000}
~~~

~~~json
{"subtotal": 100000, "discount_amount": null}
~~~

~~~json
{"subtotal": 100000, "discount_amount": 0}
~~~

Nếu ứng dụng dịch chính xác thành các câu `INSERT`:

- **Trường vắng mặt:** có thể bỏ cột trong câu lệnh, cho DBMS sử dụng `DEFAULT 0`.
- **Trường có JSON null:** nếu được chuyển thành **SQL NULL tường minh**, nó vi phạm `NOT NULL`.
- **Trường có số 0:** lưu 0 tường minh; kết quả giống giá trị mặc định nhưng **không kích hoạt DEFAULT**.

Việc ứng dụng/ORM dịch JSON như thế nào **phụ thuộc vào cách lập trình và cấu hình**. Một ORM có thể gửi NULL dù API không có trường, khiến DEFAULT ở DBMS không chạy. Khi cần dựa vào DEFAULT, hãy kiểm tra câu SQL thực tế được phát sinh.

Với cập nhật từng phần (**PATCH**), “không gửi trường” thường có nghĩa **giữ nguyên** giá trị hiện có, trong khi “gửi null” có thể được quy định là **xóa giá trị**. Đây là hợp đồng API do hệ thống thiết kế, không phải quy tắc tự động của SQL.

Ngoài ra, `DEFAULT 0` có thể làm mất tín hiệu **dữ liệu đầu vào bị thiếu**. Trong một hệ thống thanh toán, việc không có `amount` là lỗi nghiêm trọng và không nên bị đổi thành số tiền 0. Nên đặt `NOT NULL`, `CHECK` và **không khai báo DEFAULT** cho trường bắt buộc phải do nguồn cung cấp.

## 10. Bài thực hành ngắn: dự đoán và kiểm tra kết quả

Xét bảng PostgreSQL độc lập:

~~~sql
CREATE TABLE tickets (
    ticket_id  BIGINT PRIMARY KEY,
    priority   INTEGER NOT NULL DEFAULT 3
               CHECK (priority BETWEEN 1 AND 5),
    state      TEXT NOT NULL DEFAULT 'OPEN'
               CHECK (state IN ('OPEN', 'RESOLVED')),
    resolved_at TIMESTAMPTZ,
    CHECK (state <> 'RESOLVED' OR resolved_at IS NOT NULL)
);
~~~

Đọc bảng kết quả dự kiến sau. Những câu lệnh bị lỗi phải chạy riêng nếu thực hành trong PostgreSQL.

| Câu lệnh | Kết quả | Nguyên nhân |
|---|---|---|
| `INSERT INTO tickets(ticket_id) VALUES (1)` | Thành công | `priority = 3`, `state = 'OPEN'` do DEFAULT; `resolved_at = NULL` hợp lệ. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (2, DEFAULT)` | Thành công | Yêu cầu dùng DEFAULT, sau đó qua CHECK. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (3, 9)` | Thất bại | `9` không thuộc khoảng 1–5. |
| `INSERT INTO tickets(ticket_id, priority) VALUES (4, NULL)` | Thất bại | `NOT NULL` từ chối NULL tường minh. |
| `INSERT INTO tickets(ticket_id, state) VALUES (5, 'ARCHIVED')` | Thất bại | Trạng thái không thuộc tập cho phép. |
| `INSERT INTO tickets(ticket_id, state) VALUES (6, 'RESOLVED')` | Thất bại | Trạng thái đã xử lý nhưng thiếu `resolved_at`. |
| `INSERT INTO tickets(ticket_id, state, resolved_at) VALUES (7, 'RESOLVED', CURRENT_TIMESTAMP)` | Thành công | Đủ thời gian giải quyết và các giá trị hợp lệ. |

Với ticket 1, câu lệnh:

~~~sql
UPDATE tickets
SET priority = 4
WHERE ticket_id = 1;
~~~

chấp nhận thay đổi vì `priority = 4` thỏa CHECK. `state` vẫn là `OPEN` và không bị đặt lại theo DEFAULT.

Nếu muốn chuyển ticket 1 sang đã xử lý:

~~~sql
UPDATE tickets
SET state = 'RESOLVED',
    resolved_at = CURRENT_TIMESTAMP
WHERE ticket_id = 1 AND state = 'OPEN';
~~~

Lệnh này cập nhật hai thuộc tính liên quan để thỏa CHECK trên cùng dòng. Ứng dụng vẫn cần kiểm tra số dòng cập nhật và xử lý các tình huống cạnh tranh trạng thái nếu nhiều người cùng sửa ticket.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Bảng có `status TEXT NOT NULL DEFAULT 'NEW' CHECK (status IN ('NEW','DONE'))`. Điều gì xảy ra nếu `INSERT` bỏ qua status, truyền `'BAD'` hoặc truyền `NULL`?

*Đáp án:* bỏ qua thì nhận `NEW`; `BAD` bị CHECK từ chối; NULL bị `NOT NULL` từ chối. DEFAULT không tự sửa hai giá trị được truyền.

**Câu 2.** `CHECK (score >= 0)` có ngăn `score = NULL` không? Vì sao?

*Đáp án:* không. So sánh `NULL >= 0` cho UNKNOWN, và CHECK chấp nhận UNKNOWN. Cần `NOT NULL` nếu score bắt buộc có.

**Câu 3.** Nếu muốn mọi đơn hàng mới ở trạng thái `NEW` nhưng vẫn cho phép chuyển sang `PAID`, có cần cả DEFAULT và CHECK không?

*Gợi ý:* DEFAULT đặt trạng thái ban đầu; CHECK giới hạn các trạng thái hợp lệ; NOT NULL bảo đảm trạng thái không thiếu.

**Câu 4.** `DEFAULT CURRENT_TIMESTAMP` trên `updated_at` có tự cập nhật thời điểm khi chỉ sửa `status` không?

*Đáp án:* không; cần cập nhật cột rõ ràng, trigger hoặc cơ chế chuyên biệt.

**Câu 5.** Vì sao không nên khai báo `amount NUMERIC(12,2) NOT NULL DEFAULT 0` cho dữ liệu thanh toán khi số tiền nhất thiết phải được bên gửi cung cấp?

*Đáp án:* giá trị thiếu có thể bị ghi thành số tiền 0, che giấu lỗi nhập liệu. Nên để ứng dụng cung cấp amount và dùng NOT NULL/CHECK để kiểm tra.

**Câu 6.** Một bảng có `discount_amount DEFAULT 0 CHECK (discount_amount >= 0)`, không có `NOT NULL`. Chèn `discount_amount = NULL` có thể thành công không?

*Đáp án:* có, vì DEFAULT không áp dụng khi truyền NULL tường minh; biểu thức CHECK cho UNKNOWN nên được chấp nhận.

**Câu 7.** Ràng buộc nào nên dùng để ngăn hai người dùng có cùng `username`? `DEFAULT` hay `CHECK` có đủ không?

*Đáp án:* cần `UNIQUE` cho quy tắc không trùng, kết hợp `NOT NULL` và kiểm tra giá trị hợp lệ; DEFAULT/CHECK không thay thế kiểm tra tính duy nhất giữa nhiều dòng.

**Câu 8.** Tại sao bổ sung `CHECK (quantity >= 0)` cho bảng đã có dữ liệu cần kiểm tra trước các dòng hiện hữu?

*Đáp án:* các dòng có quantity âm sẽ không thỏa ràng buộc mới; thao tác thêm constraint có thể thất bại hoặc cần giai đoạn kiểm chứng. Phải xử lý dữ liệu cũ đúng nghiệp vụ.

## 12. Ghi nhớ

1. **`DEFAULT` cung cấp giá trị khởi tạo**, còn **`CHECK` kiểm tra tính hợp lệ**; một cái không thay thế cái kia.
2. **`NULL` tường minh không tự được thay bằng DEFAULT**. Nếu bắt buộc cột có giá trị, thêm **`NOT NULL`**.
3. **CHECK từ chối FALSE nhưng thường chấp nhận UNKNOWN**; khi kiểm tra cột nullable, cần hiểu logic ba giá trị.
4. DEFAULT **không tự chạy lại ở mọi UPDATE**. Khi muốn sử dụng mặc định trong cập nhật, phải yêu cầu rõ hoặc dùng cơ chế riêng.
5. Trong mô hình quan hệ, **DEFAULT, CHECK, PRIMARY KEY, UNIQUE, FOREIGN KEY và giao dịch** giải quyết các yêu cầu khác nhau. Thiết kế đáng tin cậy là lựa chọn đúng tổ hợp quy tắc theo ý nghĩa dữ liệu và quy trình nghiệp vụ.
