# Thứ tự cột, tiền tố và điều kiện lọc trong chỉ mục ghép

## 1. Vì sao thứ tự cột trong index quan trọng?

Một hệ thống bán hàng có bảng `shop.orders` với hàng triệu đơn. Trang quản trị thường chạy truy vấn:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Nhóm phát triển tạo chỉ mục ghép:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON shop.orders (tenant_id, status, created_at DESC);
```

Truy vấn có điều kiện lọc và sắp xếp, nhưng index chưa có `order_id` ở cuối để phân định các đơn cùng thời điểm. Một truy vấn khác có thể lọc theo khách hàng, truy vấn khác chỉ lọc trạng thái; không phải một index ghép duy nhất sẽ phục vụ tốt mọi mẫu truy vấn.

Với chỉ mục ghép (*composite index* hoặc *multicolumn index*), **thứ tự các cột trong định nghĩa index tạo ra thứ tự khóa của cấu trúc chỉ mục**. Thứ tự đó ảnh hưởng:

- Những điều kiện lọc nào có thể thu hẹp vùng index cần quét.
- Những tiền tố cột nào có thể tái sử dụng cho nhiều truy vấn.
- Index có thể cung cấp thứ tự kết quả theo `ORDER BY` hay không.
- Truy vấn có cần sort bổ sung, đọc heap hoặc quét nhiều entry không.
- Chi phí ghi và dung lượng của index.

Bài này thuộc chương **Chỉ mục** của **DATABASE_FUNDAMENTALS**. Chương trình cung cấp nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu. Vì vậy, nội dung tập trung vào cách thiết kế index dựa trên truy vấn và dữ liệu thực tế.

Sau bài học, người học có thể:

1. Giải thích index ghép lưu khóa theo thứ tự từ điển.
2. Hiểu quy tắc tiền tố trái (*leftmost prefix*) của B-tree.
3. Phân biệt điều kiện bằng, điều kiện khoảng và điều kiện trên cột đứng sau khoảng.
4. Chọn thứ tự cột dựa trên điều kiện lọc, sắp xếp, join và các truy vấn cần hỗ trợ.
5. Phân biệt cột khóa index với cột `INCLUDE`.
6. Đọc `Index Cond`, `Filter`, `Sort` và các loại scan trong kế hoạch PostgreSQL.
7. Nhận biết giới hạn của index ghép, partial index, expression index và skip scan.
8. Đánh giá trade-off giữa tốc độ đọc, chi phí ghi, dung lượng và khả năng bảo trì.

Các ví dụ SQL dùng **PostgreSQL**, chủ yếu với **B-tree index**. Quy tắc về thứ tự cột của B-tree có tính phổ biến, nhưng tối ưu hóa, toán tử được hỗ trợ và cách hiển thị kế hoạch có thể khác giữa DBMS và phiên bản.

---

## 2. Index ghép là gì?

### 2.1. Một index chứa nhiều cột khóa

Index đơn:

```sql
CREATE INDEX idx_orders_customer
ON shop.orders(customer_id);
```

Index ghép:

```sql
CREATE INDEX idx_orders_tenant_status
ON shop.orders(tenant_id, status);
```

Index thứ hai có hai cột khóa theo thứ tự `tenant_id` rồi `status`. Nó không phải hai index đơn độc lập được gộp lại. Nó là **một cấu trúc chỉ mục có thứ tự trên bộ giá trị** `(tenant_id, status)`.

Ví dụ khóa được sắp theo dạng:

| tenant_id | status |
| ---: | --- |
| 10 | CANCELLED |
| 10 | PAID |
| 10 | PENDING |
| 20 | PAID |
| 20 | PENDING |

Giá trị được sắp **theo cột thứ nhất trước**. Khi cột thứ nhất bằng nhau, mới so cột thứ hai. Đây là thứ tự từ điển (*lexicographic order*), tương tự sắp danh sách theo họ rồi tên.

### 2.2. Thứ tự cột không phải thứ tự câu WHERE

Hai câu sau có cùng điều kiện logic:

```sql
SELECT *
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID';

SELECT *
FROM shop.orders
WHERE status = 'PAID'
  AND tenant_id = 42;
```

Thứ tự viết điều kiện trong `WHERE` không làm thay đổi ngữ nghĩa. Optimizer có thể tổ chức thực thi theo cách riêng.

Ngược lại, hai index sau có cấu trúc thứ tự khác nhau:

```sql
CREATE INDEX idx_a
ON shop.orders(tenant_id, status);

CREATE INDEX idx_b
ON shop.orders(status, tenant_id);
```

Cả hai có cùng tập cột nhưng **không tương đương về mọi mẫu truy vấn**. `idx_a` có tiền tố `tenant_id`; `idx_b` có tiền tố `status`.

### 2.3. Index ghép và index đơn

Index `(tenant_id, status)` thường có thể hỗ trợ truy vấn lọc theo `tenant_id` hoặc theo cả `tenant_id` và `status`. Truy vấn chỉ lọc `status` không có điều kiện `tenant_id` thường không khai thác hiệu quả tiền tố của index này.

Một index ghép có thể thay thế một index đơn ở một số workload, nhưng không phải lúc nào cũng vậy. Index `(tenant_id, status)` có thể hỗ trợ tìm theo tenant, nhưng index đơn `(status)` có thể cần thiết cho báo cáo toàn hệ thống lọc trạng thái mà không biết tenant.

---

## 3. Quy tắc tiền tố trái (leftmost prefix)

### 3.1. Ý nghĩa của tiền tố

Giả sử có B-tree index:

```sql
CREATE INDEX idx_orders_abc
ON shop.orders(a, b, c);
```

Các tiền tố liên tục từ bên trái là:

- `(a)`
- `(a, b)`
- `(a, b, c)`

Có thể hình dung:

```text
Index keys: (a, b, c)

Tiền tố 1: (a)
Tiền tố 2: (a, b)
Tiền tố 3: (a, b, c)

Không phải tiền tố:
(b)
(c)
(a, c)
(b, c)
```

Với B-tree, điều kiện trên **các cột dẫn đầu** thường giúp xác định một đoạn liên tục trong index. Vì index được sắp theo `a` trước, không thể mặc nhiên tìm tất cả giá trị `b = ...` bằng cách nhảy thẳng tới một vị trí duy nhất nếu chưa xác định `a`.

### 3.2. Bảng khả năng sử dụng tiền tố

Với index `(a, b, c)`:

| Điều kiện truy vấn | Khả năng khai thác tiền tố |
| --- | --- |
| `WHERE a = 10` | Tốt: dùng cột dẫn đầu |
| `WHERE a = 10 AND b = 20` | Tốt: dùng hai cột dẫn đầu |
| `WHERE a = 10 AND b = 20 AND c = 30` | Tốt: dùng đủ ba cột |
| `WHERE a = 10 AND c = 30` | Dùng `a` để giới hạn vùng; `c` là điều kiện phía sau `b` |
| `WHERE b = 20` | Không có tiền tố `a`; thường không phải cách dùng hiệu quả |
| `WHERE c = 30` | Không có tiền tố `a`, `b`; thường không phải cách dùng hiệu quả |
| `WHERE b = 20 AND c = 30` | Thiếu `a`; thường không tận dụng tốt thứ tự index |
| `WHERE a = 10 ORDER BY b` | Có thể dùng thứ tự index theo `b` trong nhóm `a=10` |
| `WHERE a = 10 ORDER BY c` | Không bảo đảm thứ tự toàn cục theo `c` vì `b` đứng giữa |

Từ “có thể” rất quan trọng: index phù hợp không buộc optimizer phải chọn index. Chi phí dự kiến, số hàng, thống kê, cache và các đường truy cập khác vẫn ảnh hưởng quyết định.

### 3.3. Vì sao thiếu cột dẫn đầu lại khó?

Index `(a,b,c)` có thể được tưởng tượng như các nhóm được xếp:

```text
a = 1
  b = 10
    c = ...
  b = 20
    c = ...
a = 2
  b = 10
    c = ...
  b = 30
    c = ...
a = 3
  b = 10
    c = ...
```

Nếu chỉ cần `a=2`, B-tree có thể định vị nhóm `a=2` và đi qua vùng tương ứng. Nếu chỉ cần `b=10`, các giá trị `b=10` nằm trong nhiều nhóm `a` khác nhau, không tạo thành một đoạn liên tục duy nhất trong thứ tự `(a,b,c)`.

Đó là trực giác của **leftmost prefix**.

### 3.4. Tiền tố trái không phải quy tắc “cột sau hoàn toàn vô dụng”

Với `WHERE a=10 AND c=30`, cột `a` vẫn giúp định vị vùng index. Cột `c` có thể được kiểm tra từ entry index để loại bớt kết quả mà không cần đọc heap cho mọi hàng, tùy kế hoạch. Nhưng vì `b` chưa được xác định, điều kiện `c` thường không thu hẹp đoạn B-tree cần duyệt hiệu quả như điều kiện trên cột tiếp theo.

Trong kế hoạch, điều kiện cột sau có thể vẫn xuất hiện trong `Index Cond`; điều đó **không tự chứng minh** nó làm giảm vùng index phải quét. Cần xem `EXPLAIN (ANALYZE, BUFFERS)`, số hàng thực tế và hành vi của scan.

### 3.5. Skip scan là ngoại lệ có điều kiện

Một số phiên bản/DBMS có thể dùng kỹ thuật **skip scan**: lặp qua một số giá trị khác nhau của cột dẫn đầu để khai thác điều kiện trên cột sau. PostgreSQL có tối ưu hóa B-tree liên quan trong các phiên bản mới.

Tuy nhiên, skip scan phụ thuộc số giá trị phân biệt, thống kê, selectivity và chi phí ước lượng. Nếu cột dẫn đầu có quá nhiều giá trị, việc lặp qua từng nhóm có thể đắt hơn scan khác. Vì vậy:

- Không thiết kế index với giả định mọi truy vấn thiếu tiền tố sẽ được skip scan cứu.
- Kiểm tra phiên bản PostgreSQL đang chạy.
- Xem kế hoạch thực thi và dữ liệu đại diện.
- Nếu một truy vấn thường xuyên lọc `b` độc lập, cân nhắc index có `b` làm cột dẫn đầu hoặc cấu trúc khác phù hợp.

---

## 4. Ví dụ xuyên suốt: bảng đơn hàng

### 4.1. Tạo bảng

Các ví dụ dưới đây dùng bảng đơn hàng thuộc nhiều tenant:

```sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    total_vnd NUMERIC(18, 0) NOT NULL
        CHECK (total_vnd >= 0),
    deleted_at TIMESTAMPTZ
);
```

Ý nghĩa:

- `tenant_id`: phạm vi khách hàng/tổ chức sử dụng hệ thống.
- `customer_id`: khách hàng trong tenant.
- `status`: trạng thái đơn.
- `created_at`: thời điểm tạo.
- `total_vnd`: tổng tiền đơn.
- `deleted_at`: thời điểm xóa mềm nếu có.

Trong hệ thống đa tenant, điều kiện tenant thường có ý nghĩa cả về hiệu năng lẫn phân tách dữ liệu. Mọi truy vấn và index phải phù hợp với cách ứng dụng xác định tenant và quyền truy cập.

### 4.2. Dữ liệu minh họa

```sql
INSERT INTO shop.orders
    (tenant_id, customer_id, status, created_at, total_vnd)
VALUES
    (42, 1001, 'PAID',      '2026-12-01 09:00+07', 500000),
    (42, 1001, 'PENDING',   '2026-12-02 09:00+07', 250000),
    (42, 1002, 'PAID',      '2026-12-03 10:00+07', 750000),
    (42, 1002, 'CANCELLED', '2026-12-04 10:00+07', 100000),
    (42, 1003, 'PAID',      '2026-12-05 11:00+07', 900000),
    (77, 2001, 'PAID',      '2026-12-01 08:00+07', 350000),
    (77, 2002, 'PENDING',   '2026-12-03 08:00+07', 450000),
    (77, 2001, 'PAID',      '2026-12-06 08:00+07', 600000);
```

Dữ liệu ít để dễ đọc. Khi đánh giá index thực tế, cần dữ liệu đủ lớn và phân bố gần với production; vài hàng trong bảng thử nghiệm thường khiến optimizer chọn sequential scan.

### 4.3. Truy vấn mục tiêu

Ứng dụng cần 50 đơn đã thanh toán mới nhất của tenant 42:

```sql
SELECT order_id, customer_id, created_at, total_vnd
+FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Mẫu truy vấn có hai điều kiện bằng, một thứ tự thời gian giảm dần, khóa phá hòa duy nhất `order_id` và giới hạn `LIMIT 50`.

Một index phù hợp với chuỗi này:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON shop.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

Hai cột đầu giúp xác định nhóm đơn của tenant và trạng thái. Hai cột sau cung cấp thứ tự mới nhất trong nhóm đó, kể cả khi nhiều đơn có cùng thời điểm.

---

## 5. Equality, range và điều kiện lọc phía sau

Đối với B-tree nhiều cột, quy tắc thực hành quan trọng là:

- Điều kiện bằng trên các cột dẫn đầu giúp thu hẹp vùng index.
- Điều kiện bất đẳng thức/range trên cột đầu tiên không được ràng buộc bằng có thể xác định phạm vi tiếp tục quét.
- Điều kiện trên cột nằm sau cột range có thể được kiểm tra từ index hoặc sau khi lấy tuple, nhưng thường không thu hẹp đoạn index phải quét thêm.

### 5.1. Equality trước, range sau

Index:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON shop.orders(tenant_id, status, created_at);
```

Truy vấn:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00+07';
```

Các điều kiện `tenant_id` và `status` cố định một nhóm tiền tố. Điều kiện khoảng trên `created_at` giới hạn phần index trong nhóm đó.

Đây là mẫu thường phù hợp cho index `(tenant_id, status, created_at)`.

### 5.2. Range ở cột giữa làm giảm khả năng dùng cột sau để thu hẹp scan

Index:

```sql
CREATE INDEX idx_orders_tenant_created_status
ON shop.orders(tenant_id, created_at, status);
```

Truy vấn:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
  AND status = 'PAID';
```

`tenant_id` là equality ở đầu. `created_at` là range ở cột thứ hai. `status` nằm sau range. DBMS có thể kiểm tra status từ entry index hoặc heap tuple, nhưng cột status thường không giúp giới hạn khoảng B-tree như hai điều kiện đầu.

Nếu truy vấn này rất phổ biến và status chọn lọc cao, cần đo các phương án index khác; không thể chỉ nhìn số cột được liệt kê trong `WHERE`.

### 5.3. Bỏ qua một cột ở giữa

Index:

```sql
CREATE INDEX idx_orders_tenant_status_time
ON shop.orders(tenant_id, status, created_at);
```

Truy vấn:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07';
```

`tenant_id` có thể thu hẹp vùng index. Nhưng không có điều kiện `status`, nên `created_at` không tạo một khoảng liên tục duy nhất trong nhóm tenant: các giá trị thời gian bị chia theo từng nhóm status.

Đừng đọc quy tắc tiền tố thành “cột thứ ba vô dụng hoàn toàn”; nó có thể được kiểm tra trong index, nhưng không có lợi thế thu hẹp vùng scan giống như khi các cột đứng trước được ràng buộc.

### 5.4. Chỉ lọc cột thứ hai

```sql
SELECT order_id
FROM shop.orders
WHERE status = 'PAID';
```

Index `(tenant_id, status, created_at)` không có tiền tố `tenant_id` trong truy vấn này. Thông thường, index không phải lựa chọn hiệu quả vì `PAID` nằm rải rác trong các nhóm tenant.

Nếu truy vấn báo cáo toàn hệ thống theo status thường xuyên, có thể cân nhắc index riêng bắt đầu bằng `status`, nhưng cần xét tần suất, selectivity, chi phí ghi và các truy vấn khác.

### 5.5. Nhiều điều kiện equality

Nếu truy vấn luôn có cả `tenant_id` và `status` bằng một giá trị, cả hai đều là equality. Trong trường hợp chỉ xét truy vấn đó, thứ tự giữa hai cột equality có thể ít quan trọng hơn việc đặt chúng trước cột range/sort.

Nhưng thứ tự vẫn quan trọng cho **các truy vấn khác dùng tiền tố**:

- `(tenant_id, status, created_at)` hỗ trợ tốt các truy vấn chỉ lọc tenant.
- `(status, tenant_id, created_at)` hỗ trợ tốt các truy vấn chỉ lọc status.

Vì vậy, đừng áp dụng máy móc “cột có selectivity cao nhất luôn phải đứng đầu”. Hãy chọn thứ tự để hỗ trợ tập truy vấn thực tế và các tiền tố được tái sử dụng.

---

## 6. Thứ tự cột và ORDER BY

### 6.1. Equality trên tiền tố, ORDER BY trên phần còn lại

Index:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON shop.orders(
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

Truy vấn:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Do hai cột đầu được cố định bằng equality, phần còn lại của index đã được sắp theo `created_at DESC, order_id DESC`. PostgreSQL có thể đọc index theo thứ tự và dừng khi đủ 50 hàng, nếu optimizer đánh giá đó là kế hoạch tốt.

Đây là lý do thứ tự cột index thường được thiết kế theo mẫu:

**cột equality của truy vấn → cột range/sort → khóa phá hòa nếu cần.**

Đây là quy tắc khởi đầu, không phải công thức bắt buộc cho mọi workload.

### 6.2. Index không thể cung cấp thứ tự mong muốn nếu cột dẫn đầu chưa được cố định

Với cùng index `(tenant_id, status, created_at DESC)`, truy vấn:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
ORDER BY created_at DESC;
```

Không có điều kiện cố định `status`. Thứ tự index trong tenant 42 là theo status trước, rồi mới theo thời gian. Nó không phải thứ tự toàn cục theo thời gian cho mọi status.

PostgreSQL có thể phải sort kết quả hoặc chọn index khác. Việc cột `created_at` xuất hiện trong index không đủ để đáp ứng mọi `ORDER BY created_at`.

### 6.3. Thứ tự hỗn hợp ASC và DESC

PostgreSQL B-tree có thể được quét xuôi hoặc ngược. Một index `(a ASC, b ASC)` có thể phục vụ thứ tự `(a ASC, b ASC)` khi quét xuôi và `(a DESC, b DESC)` khi quét ngược.

Nhưng thứ tự hỗn hợp `(a ASC, b DESC)` khác với việc đảo toàn bộ index. Có thể khai báo hướng từng cột:

```sql
CREATE INDEX idx_orders_tenant_time_mixed
ON shop.orders(tenant_id ASC, created_at DESC, order_id ASC);
```

Để truy vấn:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id ASC;
```

Index có hướng phù hợp cho phần sau tiền tố tenant. Nếu cần `order_id DESC` thay vì ASC, cần xác định index có thể quét ngược toàn bộ hay cần hướng hỗn hợp khác.

### 6.4. NULLS FIRST và NULLS LAST

PostgreSQL mặc định:

- `ASC` thường đặt NULL cuối (`NULLS LAST`).
- `DESC` thường đặt NULL đầu (`NULLS FIRST`).

Nếu truy vấn yêu cầu vị trí NULL cụ thể, ghi rõ:

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

Index B-tree có hướng và null ordering. Một index có thể đáp ứng thứ tự khi cách sắp xếp tương thích với hướng quét; nếu không, DBMS có thể cần sort bổ sung.

Với cột nullable dùng trong cursor hoặc thứ tự quan trọng, cần định nghĩa rõ NULL semantics thay vì giả định.

### 6.5. LIMIT làm index theo thứ tự hữu ích hơn

Khi truy vấn cần 20 hàng đầu theo một thứ tự và index có thể cung cấp thứ tự đó, DBMS có thể dừng sớm sau khi lấy đủ hàng. Nếu không có index phù hợp, DBMS có thể phải đọc nhiều hàng rồi sort để xác định top 20.

Tuy vậy, nếu bộ lọc rất chọn lọc hoặc bảng nhỏ, sequential scan kết hợp sort có thể rẻ hơn. Không có quy tắc “ORDER BY + LIMIT luôn phải dùng index”.

---

## 7. IN, OR và nhiều giá trị equality

### 7.1. IN trên cột dẫn đầu

Với index `(tenant_id, status, created_at)`:

```sql
SELECT order_id, status, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status IN ('PAID', 'PENDING');
```

`IN` tương đương nhiều lựa chọn equality về mặt logic. PostgreSQL có thể thực hiện nhiều lần dò hoặc một kế hoạch khác phù hợp.

Tuy nhiên, nếu truy vấn yêu cầu một thứ tự thời gian chung trên cả hai status:

```sql
SELECT order_id, status, created_at
FROM shop.orders
WHERE tenant_id = 42
  AND status IN ('PAID', 'PENDING')
ORDER BY created_at DESC, order_id DESC;
```

Index sắp status trước rồi thời gian. Các hàng PAID và PENDING nằm trong những nhóm khác nhau, nên index không tự cung cấp một thứ tự thời gian toàn cục giữa hai nhóm. Có thể cần sort, hoặc một index khác bắt đầu bằng `(tenant_id, created_at DESC, order_id DESC)` tùy workload.

### 7.2. OR có thể dùng BitmapOr

Truy vấn:

```sql
SELECT order_id
FROM shop.orders
WHERE tenant_id = 42
   OR status = 'PENDING';
```

Optimizer có thể kết hợp nhiều index qua bitmap operations nếu có index phù hợp; cũng có thể chọn sequential scan. Đây không phải truy vấn tiền tố đơn giản. Đọc kế hoạch thực thi thay vì giả định một index ghép sẽ giải quyết mọi nhánh OR.

### 7.3. IN không giống tiền tố chuỗi

Cần phân biệt hai ý:

- **Tiền tố trái của index ghép:** các cột đầu liên tiếp như `(tenant_id, status)`.
- **Tiền tố văn bản:** tìm chuỗi bắt đầu bằng một đoạn, ví dụ `email LIKE 'an%'`.

Đây là hai khái niệm khác nhau. B-tree có thể hỗ trợ một số truy vấn prefix text tùy collation, operator class và biểu thức, nhưng điều đó không thay đổi quy tắc thứ tự cột của index ghép.

---

## 8. Cột khóa và INCLUDE

### 8.1. INCLUDE không phải cột khóa sắp xếp

PostgreSQL hỗ trợ lưu thêm cột trong leaf entry của một số index bằng `INCLUDE`:

```sql
CREATE INDEX idx_orders_tenant_status_created_cover
ON shop.orders(
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_vnd);
```

Bốn cột đầu là **key columns**: tham gia thứ tự index và có thể dùng làm điều kiện dò theo quy tắc B-tree.

`customer_id` và `total_vnd` là **included columns**: lưu thêm để một số truy vấn lấy dữ liệu mà không phải đọc heap, nhưng chúng không tham gia thứ tự khóa và không giúp thu hẹp vùng tìm kiếm như key column.

### 8.2. Khi nào INCLUDE hữu ích?

Ví dụ truy vấn:

```sql
SELECT order_id, created_at, customer_id, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Nếu index lưu tất cả các cột cần trả, PostgreSQL có thể cân nhắc index-only scan. Tuy nhiên, visibility map phải cho phép xác nhận tuple visibility mà không đọc heap; nếu page chưa đủ điều kiện, vẫn có thể có heap fetch.

### 8.3. INCLUDE làm index lớn hơn

Included columns vẫn chiếm không gian trong index và làm tăng chi phí duy trì khi các giá trị đó thay đổi. Với cột JSON lớn hoặc text dài, thêm vào INCLUDE có thể làm index phình to đáng kể.

Không thêm mọi cột SELECT vào index. Chỉ cân nhắc cột có lợi ích đọc đo được, kích thước phù hợp và workload ổn định.

### 8.4. Không dùng INCLUDE để thay cột lọc hoặc sắp xếp

Nếu truy vấn lọc `customer_id = 1001` nhưng index có:

```sql
CREATE INDEX idx_orders_tenant_status_include_customer
ON shop.orders(tenant_id, status)
INCLUDE (customer_id);
```

`customer_id` chỉ là dữ liệu kèm, không phải key để B-tree định vị theo customer. Nếu muốn dùng customer làm điều kiện khóa, nó phải nằm trong danh sách key columns:

```sql
CREATE INDEX idx_orders_tenant_customer_status
ON shop.orders(tenant_id, customer_id, status);
```

---

## 9. Chọn thứ tự cột: quy trình thực tế

### 9.1. Bắt đầu từ workload, không bắt đầu từ danh sách cột

Trước khi tạo index, thu thập các truy vấn quan trọng:

- Truy vấn nào chạy nhiều lần?
- Truy vấn nào chiếm nhiều thời gian hoặc I/O?
- Điều kiện equality là gì?
- Điều kiện range là gì?
- Có `ORDER BY`, `GROUP BY`, `DISTINCT`, `LIMIT` không?
- Join theo khóa nào?
- Có mẫu truy vấn chỉ lọc một cột không?
- Dữ liệu phân bố và selectivity ra sao?
- Có yêu cầu phân trang hoặc multi-tenant không?

Một index tốt được thiết kế để phục vụ **một nhóm truy vấn có liên quan**, không phải chỉ để bao phủ mọi cột của bảng.

### 9.2. Xác định các tiền tố cần hỗ trợ

Ví dụ workload:

| Truy vấn | Điều kiện/sắp xếp |
| --- | --- |
| A | `tenant_id = ? AND status = ? ORDER BY created_at DESC` |
| B | `tenant_id = ? AND customer_id = ? ORDER BY created_at DESC` |
| C | `status = ? AND created_at >= ?` |
| D | `tenant_id = ? ORDER BY created_at DESC` |

Truy vấn A gợi ý index bắt đầu bằng `(tenant_id, status, created_at)`. Truy vấn B gợi ý `(tenant_id, customer_id, created_at)`. Truy vấn C không thể tự động dùng tốt hai index trên nếu thiếu các tiền tố tương ứng. Truy vấn D có thể cần index riêng `(tenant_id, created_at)`.

Không nhất thiết phải tạo cả bốn index. Đánh giá tần suất, chi phí, độ chọn lọc và khả năng một index phục vụ nhiều truy vấn.

### 9.3. Equality trước range là điểm khởi đầu

Với truy vấn:

```sql
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= $1
```

index khởi đầu thường là:

```sql
(tenant_id, status, created_at)
```

Hai cột equality tạo tiền tố, cột range đứng sau. Nhưng nếu một workload thường truy vấn tenant và created_at mà không có status, thứ tự này có thể không đáp ứng tốt truy vấn đó.

Vì vậy, hãy cân bằng:

- Điều kiện lọc được cố định.
- Tiền tố cần tái sử dụng.
- Range và thứ tự kết quả.
- Các truy vấn khác trên cùng bảng.
- Chi phí duy trì thêm index.

### 9.4. Selectivity không phải quy tắc duy nhất để đặt cột đầu

Selectivity là mức độ điều kiện lọc làm giảm số hàng. Cột có giá trị phân biệt cao có thể lọc rất tốt, nhưng không có nghĩa luôn phải đặt đầu.

Nếu mọi truy vấn mục tiêu đều equality trên cả `tenant_id` và `status`, cả hai đều được cố định; việc đặt cột nào đầu cần xét các truy vấn khác chỉ lọc một trong hai và thứ tự sort sau đó.

Một cột có selectivity thấp như `status` vẫn có thể phù hợp làm cột thứ hai sau `tenant_id` trong hệ thống tenant, vì nó giúp tạo nhóm `(tenant_id,status)` và hỗ trợ thứ tự thời gian trong từng nhóm.

### 9.5. Không tạo index trùng lặp vô ích

Nếu đã có index `(tenant_id, status, created_at)`, index `(tenant_id)` có thể dư thừa cho nhiều truy vấn chỉ lọc tenant, nhưng vẫn có thể hữu ích nếu nó nhỏ hơn đáng kể, được dùng cho constraint/maintenance hoặc có đặc điểm khác. Không kết luận chỉ từ prefix.

Kiểm tra:

- Các index có cùng key columns và thứ tự không?
- Có khác partial predicate, collation, operator class, sort direction hoặc INCLUDE không?
- Có constraint cần index riêng không?
- Query nào thực sự dùng từng index?
- Chi phí ghi và dung lượng là bao nhiêu?

### 9.6. Tạo index ghép có chọn lọc

Một bảng có 20 cột không có nghĩa cần index 20 cột. Index quá rộng:

- Tốn dung lượng.
- Làm cache chứa được ít entry hơn.
- Tăng chi phí INSERT/UPDATE/DELETE.
- Tăng thời gian build, backup và maintenance.
- Có thể làm cập nhật cột index mất cơ hội HOT update.
- Tạo nhiều lựa chọn khiến optimizer khó ước lượng nếu thống kê không đủ.

Chọn số cột vừa đủ cho các mẫu truy vấn quan trọng và đo hiệu quả.

---

## 10. Đọc kế hoạch thực thi để kiểm tra index

### 10.1. EXPLAIN

Dùng:

```sql
EXPLAIN
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`EXPLAIN` cho kế hoạch dự kiến. Các dạng node có thể gặp:
+- `Seq Scan`: quét tuần tự bảng.
- `Index Scan`: dùng index rồi có thể đọc heap.
- `Index Only Scan`: có thể lấy dữ liệu từ index nếu điều kiện visibility cho phép.
- `Bitmap Index Scan` và `Bitmap Heap Scan`: xây bitmap vị trí rồi đọc heap theo page.
- `Sort`: sắp xếp kết quả.
- `Limit`: giới hạn số hàng trả về.

Không có một node luôn tốt hơn node khác. Sequential scan có thể đúng và nhanh hơn index khi truy vấn cần phần lớn bảng hoặc bảng nhỏ.

### 10.2. EXPLAIN ANALYZE và BUFFERS

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00+07'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`ANALYZE` thực thi câu SELECT để đo thời gian và số hàng thực tế. `BUFFERS` cho biết hoạt động buffer, ví dụ hit/read. Trên production, truy vấn nặng vẫn tạo tải đọc; cần chọn thời điểm và phạm vi phù hợp.

### 10.3. Index Cond và Filter

Ví dụ kế hoạch có thể hiển thị:

```text
Index Cond: (tenant_id = 42)
Filter: (status = 'PAID')
```

`Index Cond` là điều kiện được dùng trong bước truy cập index. `Filter` là điều kiện được kiểm tra trên hàng sau khi node lấy được candidate row.

Với index ghép, điều kiện cột sau có thể được kiểm tra ngay trong index mà không nhất thiết xuất hiện như một filter heap; cách hiển thị cụ thể phụ thuộc kế hoạch. Cần đọc toàn bộ plan và số hàng bị loại, không chỉ một dòng.

### 10.4. So sánh estimated rows với actual rows

Nếu optimizer ước lượng 100 hàng nhưng thực tế có 100.000 hàng, lựa chọn index có thể không phù hợp. Cần kiểm tra thống kê:

```sql
ANALYZE shop.orders;
```

`ANALYZE` thu thập thống kê cho optimizer. Với các cột có tương quan hoặc phân bố lệch, có thể cần tăng statistics target hoặc cấu hình extended statistics phù hợp. Đừng vội tạo index mới khi nguyên nhân là thống kê sai hoặc dữ liệu có skew.

### 10.5. Kiểm tra index có được sử dụng

Có thể xem thống kê index:

```sql
SELECT
    schemaname,
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'shop'
ORDER BY idx_scan DESC;
```

Các thống kê là số liệu tích lũy theo thời gian và có thể reset; chúng không tự chứng minh index có ích hay vô ích. Một index ít scan có thể vẫn cần cho truy vấn hiếm nhưng quan trọng hoặc để bảo vệ constraint.

---

## 11. Partial index và điều kiện lọc cố định

### 11.1. Partial index chỉ chứa một phần hàng

Nếu hệ thống thường truy vấn đơn chưa bị xóa mềm:

```sql
CREATE INDEX idx_orders_active_tenant_created
ON shop.orders(tenant_id, created_at DESC, order_id DESC)
WHERE deleted_at IS NULL;
```

Index chỉ chứa các hàng thỏa `deleted_at IS NULL`. Truy vấn có predicate tương thích:

```sql
SELECT order_id, created_at
FROM shop.orders
WHERE deleted_at IS NULL
  AND tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Partial index có thể nhỏ hơn index toàn bảng và giảm chi phí duy trì cho những hàng ngoài predicate.

### 11.2. Predicate truy vấn phải chứng minh được điều kiện partial

PostgreSQL chỉ dùng partial index khi optimizer có thể chứng minh điều kiện truy vấn phù hợp với predicate của index. Viết điều kiện rõ ràng và tương thích giúp optimizer nhận ra.

Nếu index có predicate `deleted_at IS NULL` nhưng truy vấn không giới hạn deleted_at, index không thể đại diện đầy đủ kết quả.

### 11.3. Partial index theo trạng thái

Ví dụ chỉ mục cho đơn đã thanh toán:

```sql
CREATE INDEX idx_orders_paid_tenant_created
ON shop.orders(tenant_id, created_at DESC, order_id DESC)
WHERE status = 'PAID';
```

Truy vấn:

```sql
SELECT order_id, created_at, total_vnd
FROM shop.orders
WHERE status = 'PAID'
  AND tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Đây có thể là lựa chọn tốt nếu PAID là workload quan trọng và tỷ lệ hàng PAID không chiếm gần như toàn bộ bảng. Nếu truy vấn thay đổi status linh hoạt, index ghép tổng quát có thể phù hợp hơn.

### 11.4. Partial index không thay thế quyền truy cập

Predicate `tenant_id = 42` trong index không phải cơ chế bảo mật tenant. Không dùng index để thay kiểm tra quyền. Ứng dụng phải lọc theo tenant và quyền được xác thực; nếu phù hợp có thể dùng Row-Level Security (RLS) trong PostgreSQL.

---

## 12. Expression index và collation

### 12.1. Index trên biểu thức

Truy vấn:

```sql
SELECT customer_id
FROM shop.customers
WHERE lower(email) = lower('An@example.com');
```

Index thông thường trên `email` có thể không trực tiếp đáp ứng biểu thức `lower(email)`. Có thể tạo expression index:

```sql
CREATE INDEX idx_customers_lower_email
ON shop.customers(lower(email));
```

Index này lưu kết quả biểu thức để phục vụ truy vấn tương ứng. Cần đảm bảo biểu thức truy vấn tương thích với biểu thức index.

### 12.2. Biểu thức và thứ tự cột ghép

Có thể ghép biểu thức với cột khác:

```sql
CREATE INDEX idx_customers_tenant_lower_email
ON shop.customers(tenant_id, lower(email));
```

Index có tiền tố `tenant_id`, sau đó là giá trị `lower(email)`. Truy vấn chỉ lọc `lower(email)` mà không có tenant có thể không dùng tiền tố hiệu quả.

### 12.3. Collation và operator class

Cách so sánh và sắp xếp chuỗi phụ thuộc collation và operator class. Một index tạo dưới quy tắc so sánh này không nhất thiết đáp ứng truy vấn dùng quy tắc khác.

Khi làm việc với tên, email hoặc mã văn bản, cần kiểm tra collation, kiểu dữ liệu, toán tử và biểu thức truy vấn. Không giả định mọi so sánh chuỗi đều giống nhau trên mọi môi trường.

### 12.4. Prefix search dạng chuỗi

Truy vấn:

```sql
SELECT customer_id
FROM shop.customers
WHERE email LIKE 'an%';
```

Đây là tìm chuỗi bắt đầu bằng `an`, khác với tiền tố trái của index ghép. Khả năng B-tree hỗ trợ `LIKE 'prefix%'` phụ thuộc collation, operator class và cấu hình; PostgreSQL có thể cần pattern operator class như `text_pattern_ops` trong một số môi trường.

Không dùng quy tắc `(a,b,c)` để suy ra mọi truy vấn LIKE prefix tự động chạy nhanh.

---

## 13. Index ghép cho JOIN và GROUP BY

### 13.1. JOIN theo khóa

Giả sử truy vấn tìm đơn theo khách:

```sql
SELECT o.order_id, o.created_at, o.total_vnd
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id = 1001
ORDER BY o.created_at DESC, o.order_id DESC;
```

Index:

```sql
CREATE INDEX idx_orders_customer_created_id
ON shop.orders(customer_id, created_at DESC, order_id DESC);
```

có thể hỗ trợ tìm các đơn theo customer và cung cấp thứ tự trong nhóm khách đó.

### 13.2. Tenant và customer

Trong môi trường đa tenant, nếu `customer_id` chỉ duy nhất trong tenant, index và điều kiện join nên phản ánh khóa ghép:

```sql
CREATE INDEX idx_orders_tenant_customer_created
ON shop.orders(
    tenant_id,
    customer_id,
    created_at DESC,
    order_id DESC
);
```

Truy vấn cần lọc cả tenant và customer để khai thác hai cột đầu. Nếu chỉ có customer_id mà không có tenant_id, index này có thể không phù hợp với mẫu truy vấn đó.

### 13.3. GROUP BY

Index có thứ tự theo các cột nhóm đôi khi hỗ trợ chiến lược aggregation hoặc giảm chi phí sắp xếp, nhưng không bảo đảm optimizer sẽ dùng. Ví dụ:

```sql
SELECT tenant_id, status, COUNT(*)
FROM shop.orders
GROUP BY tenant_id, status;
```

Index `(tenant_id, status)` có thứ tự tương ứng, nhưng hash aggregate có thể rẻ hơn. Cần xem kế hoạch thực tế và quy mô dữ liệu.

---

## 14. Các index ghép có thể cùng tồn tại nhưng không miễn phí

Giả sử hệ thống cần ba workload:

1. Đơn theo tenant và trạng thái, mới nhất trước.
2. Đơn theo tenant và khách hàng, mới nhất trước.
3. Báo cáo toàn hệ thống theo trạng thái.

Các index ứng viên:

```sql
CREATE INDEX idx_orders_tenant_status_created
ON shop.orders(tenant_id, status, created_at DESC, order_id DESC);

CREATE INDEX idx_orders_tenant_customer_created
ON shop.orders(tenant_id, customer_id, created_at DESC, order_id DESC);

CREATE INDEX idx_orders_status_created
ON shop.orders(status, created_at DESC, order_id DESC);
```

Mỗi index hỗ trợ một nhóm truy vấn. Nhưng cả ba cùng phải duy trì khi chèn/sửa/xóa đơn. Với bảng ghi nhiều, chi phí tổng có thể lớn.

Cần theo dõi:

- Kích thước từng index.
- Số lần scan và số tuple đọc/fetch.
- Tỷ lệ truy vấn được hưởng lợi.
- Thời gian ghi và WAL sinh ra.
- Cache hit và dung lượng bộ nhớ.
- Index trùng lặp hoặc ít được dùng.
- Constraint và yêu cầu uniqueness liên quan.

Không xóa index chỉ vì `idx_scan` thấp trong một khoảng ngắn; cần quan sát đủ chu kỳ nghiệp vụ và kiểm tra constraint trước.

---

## 15. Bảo trì và thay đổi index

### 15.1. Tạo index thường

```sql
CREATE INDEX idx_orders_tenant_status
ON shop.orders(tenant_id, status);
```

Tạo index có thể tiêu tốn I/O, CPU, dung lượng tạm và khóa có ảnh hưởng tới thao tác ghi. Với bảng lớn, cần lập kế hoạch triển khai.

### 15.2. CREATE INDEX CONCURRENTLY

PostgreSQL hỗ trợ:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created
ON shop.orders(tenant_id, created_at DESC);
```

Lệnh này giảm một số dạng khóa cản trở ghi trong quá trình tạo index, nhưng tốn thêm công việc và có thể chạy lâu hơn. Nó không được chạy trong transaction block thông thường. Nếu thất bại, có thể để lại index invalid cần kiểm tra và xử lý.

### 15.3. Đổi thứ tự cột không phải ALTER đơn giản

Không có thao tác đổi vị trí các key columns của một B-tree index hiện hữu theo kiểu sửa một thuộc tính metadata đơn giản. Thông thường cần tạo index mới với định nghĩa mong muốn, kiểm tra sử dụng, rồi loại bỏ index cũ sau khi xác nhận an toàn.

Ví dụ:

```sql
CREATE INDEX CONCURRENTLY idx_orders_status_tenant_created_v2
ON shop.orders(status, tenant_id, created_at DESC);

-- Sau khi xác minh truy vấn, constraint và consumer:
-- DROP INDEX CONCURRENTLY shop.idx_orders_tenant_status_created;
```

Đoạn `DROP INDEX CONCURRENTLY` cần thực hiện riêng ngoài transaction block. Không xóa index cũ ngay sau khi tạo index mới nếu chưa kiểm tra workload và ràng buộc phụ thuộc.

### 15.4. REINDEX
+`REINDEX` xây dựng lại index hiện tại để xử lý một số tình huống hỏng, bloat hoặc bảo trì. Nó **không tự thay đổi thứ tự cột trong định nghĩa index**.

Nếu muốn đổi `(a,b)` thành `(b,a)`, cần index mới có định nghĩa khác; REINDEX chỉ tái tạo cấu trúc từ định nghĩa đã có.

---

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ nhìn tập cột, bỏ qua thứ tự | Index không phục vụ tiền tố truy vấn | Xét leftmost prefix và workload |
| Đặt cột range trước cột equality một cách máy móc | Điều kiện phía sau khó thu hẹp scan | Phân tích equality, range và ORDER BY |
| Tin cột thứ ba luôn giúp scan dù thiếu cột thứ hai | Index có thể phải duyệt nhiều entry trong nhóm lớn | Kiểm tra Index Cond, số hàng và plan |
| Tạo index `(tenant,status,time)` rồi truy vấn chỉ status | Thiếu tiền tố tenant | Index riêng hoặc thiết kế lại theo workload |
| Nghĩ WHERE viết cột nào trước thì index cũng phải theo thứ tự đó | Thứ tự cú pháp WHERE không quyết định thứ tự index | Thiết kế từ tập predicate và prefix |
| Luôn đặt cột selectivity cao nhất đầu | Bỏ qua tiền tố cần tái sử dụng và sort | Cân bằng workload, prefix, range, sort |
| Dùng index `(a,b,c)` cho ORDER BY c khi không lọc a,b | Index không có thứ tự toàn cục theo c | Tạo index phù hợp hoặc chấp nhận sort |
| Thêm khóa phá hòa sau cột không đúng | Index không đáp ứng đúng thứ tự đầu ra | So khớp ORDER BY và mức hạt |
| Dùng INCLUDE cho cột cần lọc | INCLUDE không tham gia thứ tự key | Đưa cột vào key columns |
| Thêm mọi cột SELECT vào index | Index lớn, ghi chậm | INCLUDE có chọn lọc và đo index-only scan |
| Tạo index cho bảng rất nhỏ mà không đo | Seq scan có thể rẻ hơn | So sánh plan trên dữ liệu đại diện |
| Tạo quá nhiều index gần giống nhau | Tăng write amplification và storage | Rà soát overlap, usage và constraints |
| Bỏ qua NULL ordering/collation | Index order có thể không đáp ứng ORDER BY | Khai báo và kiểm thử quy tắc so sánh |
| Nghĩ partial index áp dụng cho mọi truy vấn | Query không chứng minh predicate thì không dùng được | Viết predicate tương thích |
| Tin index ghép thay thế mọi index đơn | Truy vấn không có leading column vẫn có thể kém | Xem các truy vấn chỉ lọc cột sau |
| Xóa index chỉ vì ít scan | Có thể làm hỏng constraint hoặc workload hiếm quan trọng | Kiểm tra dependency và chu kỳ sử dụng |
| Dùng EXPLAIN không có dữ liệu thực để kết luận | Kế hoạch thay đổi khi phân bố dữ liệu khác | Dùng thống kê và dữ liệu đại diện |

---

## 17. Bài tập vận dụng

Các bài dùng PostgreSQL và bảng `shop.orders` ở mục 4, trừ khi có dữ liệu riêng.

### Bài 1 — Liệt kê tiền tố

Cho index:

```sql
CREATE INDEX idx_example ON shop.orders(tenant_id, status, created_at);
```

**Yêu cầu:** Liệt kê các tiền tố liên tục và các tổ hợp không phải tiền tố.

**Gợi ý:** Tiền tố: `(tenant_id)`, `(tenant_id,status)`, `(tenant_id,status,created_at)`. Không phải tiền tố: `(status)`, `(created_at)`, `(tenant_id,created_at)`.

### Bài 2 — Truy vấn thiếu cột dẫn đầu

Với index `(tenant_id,status,created_at)`, truy vấn chỉ có `WHERE status='PAID'`.

**Câu hỏi:** Vì sao index này thường không phù hợp? Đề xuất một index ứng viên.

**Gợi ý:** Thiếu `tenant_id`, nên không có tiền tố dẫn đầu. Nếu workload status toàn hệ thống phổ biến, có thể thử `(status, created_at)` và đo.

### Bài 3 — Equality và range

Truy vấn lọc `tenant_id = 42`, `status = 'PAID'`, `created_at >= ...`.

**Yêu cầu:** Đề xuất thứ tự cột index và giải thích.

**Gợi ý:** `(tenant_id,status,created_at)` là ứng viên khởi đầu: equality trên tiền tố rồi range.

### Bài 4 — Cột ở sau range

Index `(tenant_id,created_at,status)`, truy vấn lọc tenant equality, created_at range và status equality.

**Câu hỏi:** Điều kiện status có vai trò gì? Có thu hẹp vùng B-tree như cột created_at không?

**Gợi ý:** Status có thể được kiểm tra từ index hoặc tuple, nhưng thường không thu hẹp đoạn index cần quét thêm sau cột range.

### Bài 5 — ORDER BY

Index `(tenant_id,status,created_at DESC,order_id DESC)`. Truy vấn lọc tenant và status bằng equality rồi order by thời gian và ID giảm dần.

**Câu hỏi:** Vì sao index có thể cung cấp thứ tự mong muốn?

**Gợi ý:** Hai cột đầu được cố định; phần còn lại đã có thứ tự theo created_at và order_id trong nhóm đó.

### Bài 6 — IN và thứ tự toàn cục

Index `(tenant_id,status,created_at DESC)`. Truy vấn tenant bằng một giá trị, status IN hai trạng thái, ORDER BY created_at DESC.

**Câu hỏi:** Vì sao thứ tự index chưa chắc đáp ứng thứ tự thời gian toàn cục?

**Gợi ý:** Index nhóm theo status trước thời gian; các thời điểm giữa hai status không được xen kẽ theo một thứ tự thời gian chung.

### Bài 7 — Chọn giữa hai thứ tự

Hai workload: một truy vấn chỉ tenant, một truy vấn chỉ status; truy vấn quan trọng nhất lọc cả tenant và status.

**Yêu cầu:** So sánh `(tenant_id,status,created_at)` và `(status,tenant_id,created_at)`.

**Gợi ý:** Cả hai hỗ trợ truy vấn có equality trên cả hai cột, nhưng tiền tố một cột khác nhau. Chọn theo tần suất, chi phí, sort và selectivity của các workload còn lại.

### Bài 8 — Key columns và INCLUDE

Index `(tenant_id,status,created_at) INCLUDE (total_vnd)`.

**Câu hỏi:** `total_vnd` có thể giúp định vị B-tree theo điều kiện `total_vnd > 100000` không? Vì sao?

**Gợi ý:** Không theo vai trò key; INCLUDE chỉ lưu dữ liệu kèm, không tham gia thứ tự khóa để dò khoảng.

### Bài 9 — Partial index

Chỉ 15% đơn là PAID, truy vấn chủ yếu lấy đơn PAID theo tenant và thời gian.

**Yêu cầu:** Đề xuất partial index và điều kiện truy vấn tương thích.

**Gợi ý:** `(tenant_id,created_at DESC,order_id DESC) WHERE status='PAID'`. Query phải có predicate chứng minh status PAID.

### Bài 10 — Đọc kế hoạch

Một plan cho thấy `Index Scan`, `Index Cond: tenant_id=42`, `Filter: status='PAID'`, số hàng đọc nhiều nhưng trả ít.

**Câu hỏi:** Có thể index chưa đặt status ở vị trí phù hợp không? Đề xuất thử nghiệm.

**Gợi ý:** Có thể cần index `(tenant_id,status,...)`; so sánh actual rows, rows removed by filter, buffers và latency trước/sau.

### Bài 11 — JOIN theo tenant và customer

Khóa khách hàng chỉ duy nhất trong một tenant. Truy vấn lọc theo tenant và customer, lấy đơn mới nhất.

**Yêu cầu:** Đề xuất index và giải thích vì sao customer đứng sau tenant.

**Gợi ý:** `(tenant_id,customer_id,created_at DESC,order_id DESC)` phù hợp khi query cung cấp cả tenant và customer; phản ánh khóa ghép của mô hình.

### Bài 12 — Prefix index và LIKE

So sánh `WHERE status='PAID'` với `WHERE email LIKE 'an%'`.

**Câu hỏi:** Hai trường hợp có cùng nghĩa “prefix” không?

**Gợi ý:** Không. Một bên là leading columns trong index ghép; bên kia là prefix của giá trị chuỗi. B-tree LIKE phụ thuộc collation/operator class.

### Bài 13 — Index có hướng hỗn hợp

Truy vấn cần `ORDER BY created_at DESC, order_id ASC`.

**Yêu cầu:** Đề xuất index sau cột equality tenant.

**Gợi ý:** `(tenant_id, created_at DESC, order_id ASC)`.

### Bài 14 — Quyết định có nên xóa index

Một index ghép ít được scan trong thống kê 7 ngày, nhưng được dùng cho một báo cáo đối soát cuối tháng.

**Câu hỏi:** Có nên drop ngay không?

**Gợi ý:** Không. Kiểm tra chu kỳ workload, dependency/constraint, lịch chạy báo cáo, plan và khả năng thay thế.

## 18. Bảng kiểm thiết kế index ghép

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Truy vấn thực tế nào cần hỗ trợ? | Danh sách workload ưu tiên |
| Các cột equality là gì? | Tiền tố ứng viên |
| Cột range đầu tiên là gì? | Vị trí range được cân nhắc |
| Có ORDER BY và LIMIT không? | Thứ tự key khớp yêu cầu |
| Khóa phá hòa có cần thiết không? | Thứ tự đầy đủ ở đúng mức hạt |
| Có truy vấn chỉ lọc một cột sau? | Xác định index riêng hay phương án khác |
| Có cột bị bỏ qua giữa các điều kiện? | Đánh giá ảnh hưởng tới vùng scan |
| Có cột chỉ cần trả ra? | Cân nhắc INCLUDE thay key |
| Có predicate cố định? | Xem xét partial index |
| Có biểu thức/collation? | Expression index/operator class tương thích |
| Index có trùng với index hiện tại? | Rà soát overlap và dependency |
| Kích thước và chi phí ghi ra sao? | Đo storage, WAL và latency ghi |
| Optimizer có chọn index? | EXPLAIN trên dữ liệu đại diện |
| Estimated rows có gần actual rows? | Thống kê đủ và phù hợp |
| Có cần tạo concurrent? | Đánh giá lock và quy trình migration |
| Có kiểm tra sau khi triển khai? | Theo dõi plan, usage, buffers và lỗi |

## 19. Ghi nhớ

- **Index ghép là một thứ tự khóa trên nhiều cột**, không phải một tập index đơn được gộp lại.
- **Thứ tự cột tạo ra tiền tố trái.** Với B-tree `(a,b,c)`, các tiền tố tự nhiên là `(a)`, `(a,b)` và `(a,b,c)`.
- **Điều kiện equality trên cột dẫn đầu thường thu hẹp vùng tìm kiếm; range ở cột đầu tiên không được cố định bằng equality giới hạn phạm vi tiếp tục.** Cột phía sau range vẫn có thể được kiểm tra nhưng thường không giảm đoạn scan theo cách tương tự.
- **Equality → range/sort** là điểm bắt đầu hữu ích, nhưng thứ tự cuối cùng phải phản ánh workload, các tiền tố cần tái sử dụng và thứ tự kết quả.
- **ORDER BY phải khớp thứ tự index sau khi các cột tiền tố được cố định.** Có index chứa cột sort chưa đủ để cung cấp thứ tự toàn cục.
- **INCLUDE lưu cột kèm, không tham gia thứ tự khóa.** Partial index và expression index giải quyết những mẫu truy vấn chuyên biệt.
- **EXPLAIN và số liệu thực tế mới xác nhận lợi ích.** Không tạo quá nhiều index vì mỗi index tăng dung lượng và chi phí ghi.

Thiết kế đúng thứ tự cột, tiền tố và điều kiện lọc giúp B-tree index phục vụ hiệu quả các truy vấn SQL, join, sắp xếp và phân trang. Đây là kỹ năng quan trọng để kết nối mô hình dữ liệu, khóa, giao dịch, truy cập đồng thời và vận hành cơ sở dữ liệu đáng tin cậy trong **DATABASE_FUNDAMENTALS**.










