# GROUP BY, hàm tổng hợp và HAVING

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tại sao `GROUP BY` chuyển các hàng chi tiết thành **những nhóm dữ liệu**, và mỗi hàng kết quả tổng hợp đại diện cho điều gì.
2. Sử dụng chính xác `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, kể cả `DISTINCT`, `NULL` và các tập dữ liệu không có hàng.
3. Phân biệt điều kiện **lọc hàng trước khi gom nhóm** bằng `WHERE` với điều kiện **lọc nhóm sau khi tổng hợp** bằng `HAVING`.
4. Viết câu lệnh tổng hợp trên một hoặc nhiều cột, kết hợp `JOIN`, `LEFT JOIN`, tổng hợp có điều kiện và nhóm theo thời gian.
5. Nhận diện những lỗi thường gặp: chọn cột không có trong nhóm, đếm sai sau `LEFT JOIN`, tổng tiền bị nhân khi `JOIN` nhiều hàng con, dùng `ORDER BY` thay vì điều kiện lọc.
6. Kiểm chứng kết quả tổng hợp bằng dữ liệu mẫu, đối soát số lượng và giải thích tác động của các ràng buộc mô hình quan hệ.

Bài nằm trong chương **Nền tảng SQL** thuộc module `DATABASE_FUNDAMENTALS`. `GROUP BY` và `HAVING` là cầu nối giữa việc đọc từng hàng của một bảng với việc tạo **báo cáo, chỉ số, truy vấn phân tích và kiểm tra dữ liệu**. Nội dung sử dụng PostgreSQL làm hệ quản trị minh họa; những ý tưởng cốt lõi cũng áp dụng cho nhiều RDBMS khác, dù có thể có khác biệt cú pháp.

## 1. Từ dữ liệu giao dịch đến câu hỏi tổng hợp

Giả sử cửa hàng lưu từng đơn hàng:

| ma_don | ma_khach | ngay_dat | trang_thai | tong_tien |
| ---: | ---: | --- | --- | ---: |
| 1001 | 1 | 2026-01-05 | hoan_tat | 150000 |
| 1002 | 1 | 2026-01-10 | hoan_tat | 300000 |
| 1003 | 2 | 2026-01-12 | hoan_tat | 120000 |
| 1004 | 2 | 2026-02-02 | da_huy | 50000 |
| 1005 | 3 | 2026-02-05 | hoan_tat | 450000 |
| 1006 | 1 | 2026-02-07 | cho_xu_ly | 80000 |
| 1007 | 2 | 2026-02-15 | hoan_tat | 180000 |
| 1008 | 5 | 2026-02-20 | da_huy | 90000 |

Mỗi hàng trả lời câu hỏi **“đơn này là gì?”**. Nhưng người quản lý thường hỏi:

- Có **bao nhiêu đơn hoàn tất**?
- **Mỗi khách** có bao nhiêu đơn hoàn tất và tổng số tiền là bao nhiêu?
- Những khách nào có **ít nhất hai đơn**?
- Doanh thu hoàn tất **theo từng tháng** là bao nhiêu?
- Khách nào **chưa có đơn hoàn tất**, kể cả khách chỉ có đơn bị hủy?

Một truy vấn chi tiết `SELECT` không tự trả lời những câu hỏi đó. Ta cần hai thao tác:

1. **Gom các hàng có cùng giá trị tiêu chí** thành nhóm: `GROUP BY`.
2. **Tính giá trị đại diện cho cả nhóm**: hàm tổng hợp `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.

Nếu chỉ muốn một con số trên **toàn bộ** các hàng đáp ứng `WHERE`, ta vẫn dùng hàm tổng hợp nhưng **không bắt buộc viết `GROUP BY`**.

## 2. Chuẩn bị bộ dữ liệu thực hành

Để các ví dụ chạy độc lập, tạo hai bảng `khach_hang` và `don_hang` trong một schema/database thử nghiệm chưa có bảng trùng tên.

### 2.1. Tạo bảng và ràng buộc

```sql
-- PostgreSQL: chạy trong môi trường thực hành, không ghi đè bảng sản xuất.
CREATE TABLE khach_hang (
    ma_khach BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    ma_don BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL REFERENCES khach_hang(ma_khach),
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('hoan_tat', 'cho_xu_ly', 'da_huy')),
    tong_tien NUMERIC(14, 2) NOT NULL
        CHECK (tong_tien >= 0)
);
```

`ma_don` là khóa chính, nên một đơn xuất hiện **tối đa một hàng** trong bảng `don_hang`; `ma_khach` là khóa ngoại, nên nhiều đơn được phép thuộc cùng một khách. Kiểu `NUMERIC(14,2)` được dùng để tránh sai số số thực nhị phân trong các phép tính tiền cơ bản của ví dụ.

### 2.2. Nạp dữ liệu

```sql
INSERT INTO khach_hang (ma_khach, ho_ten) VALUES
    (1, 'Nguyễn An'),
    (2, 'Trần Bình'),
    (3, 'Lê Chi'),
    (4, 'Phạm Dung'),
    (5, 'Đỗ Em');

INSERT INTO don_hang
    (ma_don, ma_khach, ngay_dat, trang_thai, tong_tien)
VALUES
    (1001, 1, DATE '2026-01-05', 'hoan_tat',   150000.00),
    (1002, 1, DATE '2026-01-10', 'hoan_tat',   300000.00),
    (1003, 2, DATE '2026-01-12', 'hoan_tat',   120000.00),
    (1004, 2, DATE '2026-02-02', 'da_huy',      50000.00),
    (1005, 3, DATE '2026-02-05', 'hoan_tat',   450000.00),
    (1006, 1, DATE '2026-02-07', 'cho_xu_ly',  80000.00),
    (1007, 2, DATE '2026-02-15', 'hoan_tat',   180000.00),
    (1008, 5, DATE '2026-02-20', 'da_huy',      90000.00);
```

Trong bộ dữ liệu này:

- **Khách 1, 2, 3** có ít nhất một đơn hoàn tất.
- **Khách 4** chưa có đơn hàng nào.
- **Khách 5** chỉ có đơn bị hủy, **chưa có đơn hoàn tất**.
- Có **8 đơn** tất cả, trong đó **5 hoàn tất**, **2 bị hủy** và **1 chờ xử lý**.
- Tổng `tong_tien` của **5 đơn hoàn tất** là **1.200.000**, không cộng đơn bị hủy/chờ xử lý.

> **Phạm vi chỉ số:** Trong bài này, “doanh thu hoàn tất” là **tổng trường `tong_tien` của đơn có `trang_thai='hoan_tat'`** theo giả định thực hành. Trong hệ thống thật, doanh thu kế toán có thể phụ thuộc hoàn trả, thuế, phí, chiết khấu, thời điểm ghi nhận và nhiều quy tắc khác. `SUM` không tự định nghĩa những quy tắc đó.

## 3. Các hàm tổng hợp cơ bản

Một **hàm tổng hợp** (*aggregate function*) nhận nhiều giá trị/hàng và trả về **một kết quả cho tập đang xét**.

| Hàm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `COUNT(*)` | Đếm **số hàng**. | Tổng số đơn hàng. |
| `COUNT(cot)` | Đếm số hàng có `cot` **khác `NULL`**. | Số đơn đã có ngày giao, nếu ngày giao cho phép `NULL`. |
| `COUNT(DISTINCT cot)` | Đếm **giá trị khác nhau và khác `NULL`** của cột. | Số khách khác nhau đã đặt đơn. |
| `SUM(cot)` | Tính tổng các giá trị khác `NULL`. | Tổng tiền đơn hoàn tất. |
| `AVG(cot)` | Tính trung bình các giá trị khác `NULL`. | Giá trị trung bình mỗi đơn hoàn tất. |
| `MIN(cot)` | Giá trị nhỏ nhất trong tập các giá trị khác `NULL`. | Ngày đặt sớm nhất. |
| `MAX(cot)` | Giá trị lớn nhất trong tập các giá trị khác `NULL`. | Ngày đặt muộn nhất. |

### 3.1. Tính một bộ chỉ số cho toàn bộ đơn hoàn tất

```sql
SELECT
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat,
    AVG(tong_tien) AS trung_binh_moi_don,
    MIN(tong_tien) AS don_nho_nhat,
    MAX(tong_tien) AS don_lon_nhat
FROM don_hang
WHERE trang_thai = 'hoan_tat';
```

Kết quả dự kiến:

| so_don_hoan_tat | tong_tien_hoan_tat | trung_binh_moi_don | don_nho_nhat | don_lon_nhat |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 1200000.00 | 240000.00 | 120000.00 | 450000.00 |

Giải thích:

- `COUNT(*) = 5` vì có năm hàng đơn hoàn tất.
- `SUM(tong_tien) = 150000 + 300000 + 120000 + 450000 + 180000 = 1200000`.
- `AVG(tong_tien) = 1200000 / 5 = 240000`.
- `MIN` và `MAX` nhìn vào **giá trị `tong_tien`**, không phải mã đơn nhỏ/lớn nhất.

Ở đây không có `GROUP BY`, nên các hàng còn lại sau `WHERE` được tổng hợp thành **một nhóm toàn cục**.

### 3.2. Đếm các giá trị không trùng

```sql
SELECT
    COUNT(*) AS tong_so_don,
    COUNT(ma_khach) AS so_don_co_ma_khach,
    COUNT(DISTINCT ma_khach) AS so_khach_da_dat
FROM don_hang;
```

Kết quả lần lượt là **8**, **8** và **4**. Có năm khách trong bảng `khach_hang`, nhưng **khách 4 chưa có đơn**, nên `COUNT(DISTINCT ma_khach)` trên **bảng đơn** chỉ ra bốn mã khách.

`COUNT(DISTINCT ma_khach)` không trả về số hàng của bảng khách; nó trả về số **mã khách khác nhau được quan sát trong tập các đơn đang xét**.

## 4. `GROUP BY` hoạt động thế nào?

Cú pháp cơ bản:

```sql
SELECT cot_nhom,
       HAM_TONG_HOP(bieu_thuc) AS ten_chi_so
FROM ten_bang
WHERE dieu_kien_tren_tung_hang
GROUP BY cot_nhom;
```

Khi dùng `GROUP BY cot_nhom`, DBMS xem các hàng có cùng giá trị ở `cot_nhom` là **một nhóm** rồi chạy hàm tổng hợp trong từng nhóm.

### 4.1. Ví dụ: đếm đơn theo trạng thái

```sql
SELECT
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_ghi_trong_don
FROM don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
```

Kết quả (trình bày theo thứ tự tên trạng thái):

| trang_thai | so_don | tong_tien_ghi_trong_don |
| --- | ---: | ---: |
| cho_xu_ly | 1 | 80000.00 |
| da_huy | 2 | 140000.00 |
| hoan_tat | 5 | 1200000.00 |

**Một hàng kết quả biểu diễn một trạng thái**, không phải một đơn. `SUM(tong_tien)` ở dòng `da_huy` chỉ là tổng tiền ghi trên các đơn bị hủy, **không nên tự gọi là doanh thu thực nhận**.

Tổng số đơn của ba nhóm là \(1+2+5=8\), bằng số hàng nguồn. Đó là một phép **đối soát nhanh** vì mỗi đơn có chính xác một trạng thái.

### 4.2. Đếm đơn và tổng tiền của **mỗi khách**

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_cac_don
FROM don_hang
GROUP BY ma_khach
ORDER BY ma_khach;
```

Kết quả:

| ma_khach | so_don | tong_tien_cac_don |
| ---: | ---: | ---: |
| 1 | 3 | 530000.00 |
| 2 | 3 | 350000.00 |
| 3 | 1 | 450000.00 |
| 5 | 1 | 90000.00 |

**Khách 4 không xuất hiện** vì truy vấn bắt đầu từ `don_hang`, nơi không có hàng nào của khách này. `GROUP BY` không tự tạo nhóm cho các giá trị **không tồn tại trong nguồn**.

Ở bảng trên, tổng tiền cộng cả đơn hoàn tất, chờ xử lý và bị hủy. Đây là một chỉ số khác với **doanh thu đơn hoàn tất**. Việc đặt tên cột và chọn điều kiện lọc quyết định ý nghĩa báo cáo.

### 4.3. Chọn cột nào được phép xuất hiện trong `SELECT`?

Với một truy vấn có `GROUP BY`, danh sách `SELECT` thông thường chứa:

- **Biểu thức nhóm** đã nêu trong `GROUP BY`, ví dụ `ma_khach`, `trang_thai`.
- **Hàm tổng hợp** trên các hàng của nhóm, ví dụ `COUNT(*)`, `SUM(tong_tien)`.
- Biểu thức tạo từ các thành phần hợp lệ ở trên.

Ví dụ **không hợp lệ trong PostgreSQL**:

```sql
-- Sai: một ma_khach có thể có nhiều ma_don khác nhau.
SELECT ma_khach, ma_don, SUM(tong_tien)
FROM don_hang
GROUP BY ma_khach;
```

Vì `ma_don` không phải biểu thức nhóm hoặc nằm trong hàm tổng hợp, DBMS **không biết phải hiển thị mã đơn nào** cho cả nhóm khách. PostgreSQL sẽ báo lỗi.

Sửa theo mục đích:

```sql
-- Nếu cần một mã đơn đại diện về mặt số học, phải định nghĩa rõ:
SELECT ma_khach,
       MIN(ma_don) AS ma_don_nho_nhat,
       SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ma_khach;
```

Nếu muốn **mỗi đơn một hàng**, hãy bỏ `GROUP BY ma_khach` và truy vấn chi tiết; nếu muốn toàn bộ mã đơn trong nhóm, có thể dùng hàm tổng hợp danh sách chuyên biệt như `ARRAY_AGG` của PostgreSQL, với thứ tự và giới hạn kích thước phù hợp.

Một số DBMS có ngoại lệ cho **phụ thuộc hàm** (ví dụ trong PostgreSQL, cột của cùng một bảng được xác định bởi khóa chính đã nhóm ở một số ngữ cảnh). Nhưng khi học nền tảng và cần SQL dễ chuyển giữa DBMS, cách an toàn là **ghi đủ các cột không tổng hợp vào `GROUP BY`** hoặc thiết kế lại biểu thức.

## 5. `GROUP BY` trên nhiều cột

Các nhóm được xác định bởi **tổ hợp đầy đủ** các biểu thức trong `GROUP BY`. Ví dụ:

```sql
SELECT
    ma_khach,
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ma_khach, trang_thai
ORDER BY ma_khach, trang_thai;
```

Kết quả:

| ma_khach | trang_thai | so_don | tong_tien |
| ---: | --- | ---: | ---: |
| 1 | cho_xu_ly | 1 | 80000.00 |
| 1 | hoan_tat | 2 | 450000.00 |
| 2 | da_huy | 1 | 50000.00 |
| 2 | hoan_tat | 2 | 300000.00 |
| 3 | hoan_tat | 1 | 450000.00 |
| 5 | da_huy | 1 | 90000.00 |

Nhóm `(ma_khach=1, trang_thai='hoan_tat')` khác nhóm `(ma_khach=1, trang_thai='cho_xu_ly')`, vì tuy cùng khách nhưng trạng thái khác.

Trong SQL, `GROUP BY ma_khach, trang_thai` **không** có nghĩa “nhóm theo khách rồi xuất thêm một dòng tổng riêng cho trạng thái”. Nó tạo **một nhóm cho mỗi cặp giá trị** thực sự xuất hiện. Các mức tổng cha/con cần thêm thao tác như `ROLLUP`/`GROUPING SETS` hoặc các truy vấn tổng hợp riêng.

### 5.1. Khác biệt giữa `GROUP BY` và `DISTINCT`

Nếu chỉ muốn danh sách các trạng thái xuất hiện:

```sql
SELECT DISTINCT trang_thai
FROM don_hang;
```

Trong ví dụ đơn giản này, truy vấn cũng có thể viết:

```sql
SELECT trang_thai
FROM don_hang
GROUP BY trang_thai;
```

Hai câu có cùng tập trạng thái. Nhưng mục tiêu của `DISTINCT` là **loại dòng trùng khỏi kết quả**, còn `GROUP BY` chủ yếu tạo **các nhóm để tính tổng hợp**. Tránh dùng `GROUP BY` như một mẹo “chữa” truy vấn `JOIN` có dòng trùng mà không hiểu nguyên nhân.

## 6. Thứ tự xử lý logic của một truy vấn tổng hợp

Câu lệnh SQL được viết theo một thứ tự, nhưng để hiểu kết quả cần phân biệt **thứ tự logic**:

```text
FROM / JOIN    -> tạo tập hàng nguồn
WHERE          -> lọc từng hàng trước khi nhóm
GROUP BY       -> phân các hàng thành nhóm
Hàm tổng hợp   -> tính COUNT, SUM, AVG,... cho từng nhóm
HAVING         -> chọn hoặc loại các nhóm dựa trên điều kiện
SELECT         -> tạo các cột kết quả
DISTINCT       -> loại trùng kết quả nếu có
ORDER BY       -> sắp xếp để hiển thị
LIMIT/OFFSET   -> lấy phần kết quả theo yêu cầu (nếu dùng)
```

Đây là **mô hình logic để suy luận**, không phải khẳng định DBMS thực thi vật lý đúng từng bước như vậy. Bộ tối ưu truy vấn có thể đổi kế hoạch miễn giữ kết quả đúng theo ngữ nghĩa SQL.

Sự phân biệt quan trọng:

- **`WHERE`** xét điều kiện trên **từng hàng nguồn** trước khi các hàng được gom.
- **`HAVING`** xét điều kiện trên **cả nhóm**, thường dùng kết quả `COUNT`, `SUM`, `AVG` hoặc biểu thức nhóm.
- **`ORDER BY`** chỉ quyết định thứ tự kết quả; không phải cách chọn nhóm đủ điều kiện.

```mermaid
flowchart TD
    A["FROM / JOIN<br/>Hàng chi tiết"] --> B["WHERE<br/>Giữ các hàng phù hợp"]
    B --> C["GROUP BY<br/>Tạo nhóm theo khóa nhóm"]
    C --> D["COUNT / SUM / AVG / MIN / MAX<br/>Tính chỉ số mỗi nhóm"]
    D --> E["HAVING<br/>Giữ những nhóm phù hợp"]
    E --> F["SELECT / ORDER BY<br/>Trình bày kết quả"]
```

## 7. `WHERE` và `HAVING`: phân biệt bằng câu hỏi

Giả sử câu hỏi là:

> “Trong **những đơn đã hoàn tất**, khách nào có **ít nhất hai đơn**?”

Có **hai tầng điều kiện**:

1. `trang_thai = 'hoan_tat'` quyết định **đơn nào được đưa vào tính toán** → `WHERE`.
2. `COUNT(*) >= 2` quyết định **nhóm khách nào được giữ sau khi đếm** → `HAVING`.

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
ORDER BY ma_khach;
```

Kết quả:

| ma_khach | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | ---: | ---: |
| 1 | 2 | 450000.00 |
| 2 | 2 | 300000.00 |

Khách 3 có tổng 450000 nhưng chỉ **một đơn**; không thỏa điều kiện `COUNT(*) >= 2`. Khách 5 có đơn nhưng đơn đó bị hủy nên không nằm trong tập đã lọc bằng `WHERE`.

### 7.1. `HAVING` với `SUM`

Đổi câu hỏi:

> “Khách nào có **tổng tiền đơn hoàn tất ít nhất 400000**?”

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING SUM(tong_tien) >= 400000
ORDER BY ma_khach;
```

Kết quả: **khách 1** và **khách 3**, mỗi khách đạt 450000. **Khách 2** có hai đơn nhưng tổng chỉ 300000, nên bị loại.

Nếu cần **cả hai điều kiện**:

```sql
SELECT ma_khach,
       COUNT(*) AS so_don,
       SUM(tong_tien) AS tong_tien
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
   AND SUM(tong_tien) >= 400000;
-- Kết quả: chỉ ma_khach = 1.
```

### 7.2. Đừng đặt hàm tổng hợp trực tiếp trong `WHERE`

```sql
-- Sai: WHERE không thể trực tiếp dùng SUM như một điều kiện nhóm.
SELECT ma_khach, SUM(tong_tien)
FROM don_hang
WHERE SUM(tong_tien) >= 400000
GROUP BY ma_khach;
```

Sửa bằng `HAVING SUM(tong_tien) >= 400000`, có thể kèm `WHERE trang_thai=...` nếu mục tiêu chỉ tính đơn hoàn tất.

**Vì sao?** Tại thời điểm logic `WHERE` đánh giá từng hàng, **chưa có nhóm nào** để gọi `SUM`. `HAVING` được định nghĩa cho giai đoạn đã gom nhóm.

### 7.3. `HAVING` có thể không có `GROUP BY`

Nếu không khai báo `GROUP BY` nhưng truy vấn dùng hàm tổng hợp, SQL xem toàn bộ các hàng sau `WHERE` như **một nhóm tổng hợp**. Có thể kiểm tra điều kiện bằng `HAVING`:

```sql
SELECT COUNT(*) AS so_don_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
HAVING COUNT(*) >= 5;
-- Trả một hàng: 5.
```

Nếu đổi ngưỡng thành `HAVING COUNT(*) > 5`, truy vấn **không trả hàng nào**, chứ không trả một hàng có giá trị `FALSE`. Sự khác biệt giữa **không có hàng kết quả** và **một hàng có COUNT = 0** rất quan trọng khi ứng dụng đọc kết quả.

### 7.4. Có nên dùng `HAVING` để thay `WHERE` khi không có hàm tổng hợp?

Một số DBMS cho phép điều kiện `HAVING` dựa trên các biểu thức đã nhóm. Nhưng nếu tiêu chí **chỉ kiểm tra giá trị của từng hàng**, đặt nó trong `WHERE` thường rõ nghĩa hơn và có thể cho phép giảm dữ liệu cần tổng hợp sớm hơn.

**Nguyên tắc thực hành:** Lọc **hàng** bằng `WHERE`; lọc **chỉ số của nhóm** bằng `HAVING`.

## 8. `COUNT`, `SUM`, `AVG` và `NULL`

Không hiểu `NULL` là một nguyên nhân phổ biến làm báo cáo sai.

### 8.1. `COUNT(*)` khác `COUNT(cot)`

`COUNT(*)` đếm số hàng dù cột bất kỳ của hàng đó là `NULL`. `COUNT(cot)` chỉ đếm các hàng có `cot` **không `NULL`**.

Minh họa trực tiếp bằng `VALUES`:

```sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(x) AS so_gia_tri_co_du_lieu,
    COUNT(DISTINCT x) AS so_gia_tri_khac_nhau,
    SUM(x) AS tong,
    AVG(x) AS trung_binh
FROM (VALUES (10::numeric), (NULL::numeric), (20::numeric)) AS t(x);
```

Kết quả:

| so_hang | so_gia_tri_co_du_lieu | so_gia_tri_khac_nhau | tong | trung_binh |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 2 | 2 | 30 | 15 |

**`AVG` bỏ qua `NULL` trong mẫu số**, chứ không tự coi giá trị thiếu là 0. Nếu yêu cầu nghiệp vụ thật sự coi giá trị thiếu là 0, phải diễn đạt có chủ đích, ví dụ `AVG(COALESCE(x,0))`, nhưng đây là **một phép tính có ý nghĩa khác**.

### 8.2. Tập đầu vào không có hàng

```sql
SELECT
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien,
    AVG(tong_tien) AS trung_binh
FROM don_hang
WHERE ngay_dat < DATE '2000-01-01';
```

Do không có đơn nào thỏa `WHERE`:

- `COUNT(*)` là **0**.
- `SUM(tong_tien)` và `AVG(tong_tien)` là **`NULL`**, không phải 0.
- `MIN` và `MAX` cũng trả `NULL` khi không có giá trị đầu vào.

Đối với chỉ số muốn hiển thị tổng bằng 0:

```sql
SELECT COALESCE(SUM(tong_tien), 0::numeric) AS tong_tien
FROM don_hang
WHERE ngay_dat < DATE '2000-01-01';
-- Kết quả: 0.
```

**Không tùy tiện `COALESCE` mọi `AVG` thành 0**: một nhóm không có đơn không hề có mức chi tiêu trung bình quan sát được. `0` có thể bị hiểu là khách thật sự có các đơn với giá trị trung bình bằng 0.

### 8.3. Nhóm theo một cột chứa `NULL`

Trong SQL, các hàng có giá trị `NULL` ở **cùng biểu thức nhóm** được gom thành **một nhóm `NULL`**:

```sql
SELECT loai, COUNT(*) AS so_lan
FROM (
    VALUES ('A'::text), (NULL::text), (NULL::text)
) AS t(loai)
GROUP BY loai
ORDER BY loai NULLS FIRST;
```

Kết quả có **hai nhóm**: nhóm `loai=NULL` có số lần **2**, và nhóm `loai='A'` có số lần **1**. Điều này không mâu thuẫn với việc biểu thức `NULL = NULL` không trả `TRUE` trong điều kiện `WHERE`; **quy tắc lập nhóm** không giống phép so sánh bằng thông thường.

## 9. Kết hợp `GROUP BY` với `JOIN`

Để hiển thị **tên khách** thay vì chỉ mã khách:

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(*) AS so_don_hoan_tat,
    SUM(d.tong_tien) AS tong_tien_hoan_tat
FROM khach_hang AS k
JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Kết quả:

| ma_khach | ho_ten | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | --- | ---: | ---: |
| 1 | Nguyễn An | 2 | 450000.00 |
| 2 | Trần Bình | 2 | 300000.00 |
| 3 | Lê Chi | 1 | 450000.00 |

Do đây là **`INNER JOIN`**, khách 4 và 5 không xuất hiện vì không có đơn hoàn tất khớp điều kiện lọc. Nếu báo cáo phải bao gồm **mọi khách**, kể cả những người chưa có đơn hoàn tất, cần dùng `LEFT JOIN` đúng cách.

### 9.1. Giữ cả khách không có đơn bằng `LEFT JOIN`

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS so_don_hoan_tat,
    COALESCE(SUM(d.tong_tien), 0::numeric) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Kết quả:

| ma_khach | ho_ten | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | --- | ---: | ---: |
| 1 | Nguyễn An | 2 | 450000.00 |
| 2 | Trần Bình | 2 | 300000.00 |
| 3 | Lê Chi | 1 | 450000.00 |
| 4 | Phạm Dung | 0 | 0.00 |
| 5 | Đỗ Em | 0 | 0.00 |

Hai điểm đáng nhớ:

1. Điều kiện trạng thái nằm trong phần **`ON` của `LEFT JOIN`**. Nhờ vậy **hàng khách vẫn còn** dù không khớp đơn hoàn tất.
2. Dùng **`COUNT(d.ma_don)`** để chỉ đếm những **hàng đơn thực sự khớp**. Nếu dùng `COUNT(*)`, khách không có đơn vẫn có thể bị đếm thành **1** do `LEFT JOIN` tạo ra một hàng kết quả có các cột bên phải là `NULL`.

`COALESCE(SUM(...), 0)` được dùng ở đây vì yêu cầu hiển thị “khách chưa có đơn hoàn tất có tổng tiền hoàn tất bằng 0”. Về mặt dữ liệu thuần, `SUM` trên nhóm không có giá trị đầu vào cho ra `NULL`.

### 9.2. Lỗi: đặt điều kiện bảng phải vào `WHERE` sau `LEFT JOIN`

```sql
-- Không phù hợp nếu cần giữ mọi khách, kể cả khách chưa có đơn hoàn tất.
SELECT
    k.ma_khach,
    COUNT(d.ma_don) AS so_don
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach;
```

Điều kiện `WHERE d.trang_thai = 'hoan_tat'` loại các hàng có `d.trang_thai=NULL`. Vì vậy khách **4** và **5** bị loại khỏi kết quả. Trong trường hợp này, `LEFT JOIN` trên thực tế không còn giúp giữ các khách thiếu đơn hoàn tất.

Lưu ý: Việc chuyển một điều kiện từ `WHERE` vào `ON` **không phải mẹo thay thế mọi `WHERE`**. Cần hiểu điều kiện thuộc **lọc hàng nguồn** hay **xác định hàng bên phải được ghép** và yêu cầu bảo toàn hàng bên trái.

### 9.3. `HAVING` để tìm khách chưa có đơn hoàn tất

Từ truy vấn `LEFT JOIN` đúng ở trên, thêm điều kiện nhóm:

```sql
SELECT k.ma_khach, k.ho_ten
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
HAVING COUNT(d.ma_don) = 0
ORDER BY k.ma_khach;
```

Kết quả **khách 4** và **khách 5**. Khách 4 không có đơn; khách 5 có đơn nhưng **chỉ có đơn bị hủy**. Cả hai đều có số đơn hoàn tất bằng 0, minh họa sự cần thiết của việc định nghĩa **chính xác loại đơn cần đếm**.

## 10. Tổng hợp có điều kiện: nhiều chỉ số trong một lượt nhóm

Đôi khi ta muốn mỗi khách chỉ có **một hàng** nhưng chứa đồng thời số đơn hoàn tất, số đơn bị hủy và tổng tiền hoàn tất.

### 10.1. Dùng `CASE WHEN`

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS tat_ca_don,
    SUM(CASE
        WHEN d.trang_thai = 'hoan_tat' THEN 1
        ELSE 0
    END) AS so_don_hoan_tat,
    SUM(CASE
        WHEN d.trang_thai = 'da_huy' THEN 1
        ELSE 0
    END) AS so_don_huy,
    SUM(CASE
        WHEN d.trang_thai = 'hoan_tat' THEN d.tong_tien
        ELSE 0::numeric
    END) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Kết quả:

| Khách | tat_ca_don | so_don_hoan_tat | so_don_huy | tong_tien_hoan_tat |
| --- | ---: | ---: | ---: | ---: |
| Nguyễn An | 3 | 2 | 0 | 450000.00 |
| Trần Bình | 3 | 2 | 1 | 300000.00 |
| Lê Chi | 1 | 1 | 0 | 450000.00 |
| Phạm Dung | 0 | 0 | 0 | 0.00 |
| Đỗ Em | 1 | 0 | 1 | 0.00 |

Trong nhóm khách 4, `LEFT JOIN` tạo một hàng có các cột đơn là `NULL`; điều kiện `CASE WHEN d.trang_thai=...` không đúng nên trả **0**. Vì có một hàng sau ghép, các biểu thức `SUM(CASE ... ELSE 0 END)` cho 0. Nếu dùng `SUM(CASE WHEN ... THEN gia_tri END)` **không có `ELSE`**, kết quả của nhóm không có lần nào khớp có thể là `NULL`; cân nhắc `COALESCE` theo ý nghĩa chỉ số.

### 10.2. Cú pháp `FILTER` của PostgreSQL

PostgreSQL hỗ trợ điều kiện đặt **trực tiếp trên từng hàm tổng hợp**:

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) FILTER (
        WHERE d.trang_thai = 'hoan_tat'
    ) AS so_don_hoan_tat,
    COUNT(d.ma_don) FILTER (
        WHERE d.trang_thai = 'da_huy'
    ) AS so_don_huy,
    COALESCE(
        SUM(d.tong_tien) FILTER (
            WHERE d.trang_thai = 'hoan_tat'
        ),
        0::numeric
    ) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

`FILTER` giúp biểu thức gọn hơn khi cùng một nhóm có nhiều chỉ số cần **điều kiện khác nhau**. Các DBMS không đồng nhất về mức hỗ trợ `FILTER`; `CASE WHEN` thường có tính di động tốt hơn, nhưng cũng phải kiểm tra kiểu dữ liệu và quy tắc `NULL`.

**Phân biệt:** `WHERE trang_thai='hoan_tat'` ở cấp truy vấn loại luôn những đơn bị hủy/chờ xử lý **trước khi tính mọi chỉ số**. `FILTER (WHERE ...)` chỉ lọc các giá trị **cho chính hàm tổng hợp được gắn điều kiện**, nên vẫn có thể tính nhiều trạng thái trong một hàng kết quả.

## 11. Gom nhóm theo thời gian

Một câu hỏi quen thuộc là “Doanh thu hoàn tất theo tháng”. Nếu cột ngày được lưu đúng kiểu `DATE`, có thể nhóm theo **tháng bắt đầu**.

### 11.1. Dùng `date_trunc` của PostgreSQL

```sql
SELECT
    date_trunc('month', ngay_dat::timestamp)::date AS thang,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY date_trunc('month', ngay_dat::timestamp)::date
ORDER BY thang;
```

Kết quả:

| thang | so_don_hoan_tat | tong_tien_hoan_tat |
| --- | ---: | ---: |
| 2026-01-01 | 3 | 570000.00 |
| 2026-02-01 | 2 | 630000.00 |

`date_trunc('month', ...)` đưa mọi ngày trong cùng tháng về **đầu tháng**, giúp nhóm không lẫn ngày. Tổng hai tháng là 5 đơn và 1.200.000, khớp kết quả tổng thể.

### 11.2. Vì sao không chỉ nhóm theo số tháng?

`EXTRACT(MONTH FROM ngay_dat)` cho `1` đối với **tháng 1 của mọi năm**. Nếu dữ liệu có nhiều năm, `GROUP BY EXTRACT(MONTH ...)` sẽ vô tình gộp tháng 1 năm 2025 với tháng 1 năm 2026.

Hãy nhóm theo **năm và tháng** hoặc một giá trị ngày đầu tháng đã chuẩn hóa:

```sql
SELECT
    EXTRACT(YEAR FROM ngay_dat) AS nam,
    EXTRACT(MONTH FROM ngay_dat) AS thang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY EXTRACT(YEAR FROM ngay_dat),
         EXTRACT(MONTH FROM ngay_dat)
ORDER BY nam, thang;
```

Truy vấn thứ hai tính **mọi trạng thái**, vì không có `WHERE trang_thai='hoan_tat'`. So sánh hai kết quả mà không xem điều kiện sẽ dễ gây hiểu nhầm về doanh thu.

### 11.3. Tháng không có đơn sẽ không tự xuất hiện

Nếu không có đơn hoàn tất trong tháng 3, `GROUP BY` trên bảng đơn **không tự tạo hàng `2026-03-01` với doanh thu 0**. Muốn báo cáo hiển thị liên tục mọi tháng, cần một **bảng lịch** hoặc chuỗi tháng, sau đó `LEFT JOIN` với kết quả đã tổng hợp.

Ví dụ PostgreSQL với `generate_series`:

```sql
WITH cac_thang AS (
    SELECT thang::date
    FROM generate_series(
        TIMESTAMP '2026-01-01 00:00:00',
        TIMESTAMP '2026-03-01 00:00:00',
        INTERVAL '1 month'
    ) AS t(thang)
),
theo_thang AS (
    SELECT date_trunc('month', ngay_dat::timestamp)::date AS thang,
           COUNT(*) AS so_don,
           SUM(tong_tien) AS tong_tien
    FROM don_hang
    WHERE trang_thai = 'hoan_tat'
    GROUP BY date_trunc('month', ngay_dat::timestamp)::date
)
SELECT
    c.thang,
    COALESCE(t.so_don, 0) AS so_don,
    COALESCE(t.tong_tien, 0::numeric) AS tong_tien
FROM cac_thang AS c
LEFT JOIN theo_thang AS t ON t.thang = c.thang
ORDER BY c.thang;
```

Kết quả gồm tháng 1, tháng 2 như trên và **tháng 3 có `so_don=0`, `tong_tien=0`**. `generate_series` là khả năng cụ thể của PostgreSQL; DBMS khác có thể sử dụng bảng lịch hoặc cú pháp sinh dãy khác.

## 12. Các lỗi tính toán khi `JOIN` làm nhân số hàng

Một lỗi rất nguy hiểm là **tính tổng cấp đơn sau khi nối bảng đơn với các dòng chi tiết**.

Giả sử đơn 1001 có hai dòng sản phẩm. Câu truy vấn sau chỉ dùng CTE để **mô phỏng bảng chi tiết**, không tạo bảng mới:

```sql
WITH dong_don_hang(ma_don, stt_dong) AS (
    VALUES (1001::bigint, 1),
           (1001::bigint, 2),
           (1002::bigint, 1)
)
SELECT
    d.ma_don,
    COUNT(*) AS so_hang_sau_join,
    SUM(d.tong_tien) AS tong_tien_bi_nhan
FROM don_hang AS d
JOIN dong_don_hang AS ct ON ct.ma_don = d.ma_don
WHERE d.ma_don = 1001
GROUP BY d.ma_don;
```

Kết quả:

| ma_don | so_hang_sau_join | tong_tien_bi_nhan |
| ---: | ---: | ---: |
| 1001 | 2 | 300000.00 |

Nhưng **giá trị đơn 1001 thật sự là 150000.00**. Vì `JOIN` tạo **hai hàng cho cùng đơn**, `SUM(d.tong_tien)` cộng giá trị 150000 **hai lần**.

### 12.1. Tại sao `SUM(DISTINCT d.tong_tien)` không phải cách sửa tổng quát?

`SUM(DISTINCT d.tong_tien)` chỉ loại các **giá trị tiền bằng nhau**, không loại các **đơn trùng theo mã đơn**. Nếu hai đơn khác nhau cùng có tổng 150000, `SUM(DISTINCT ...)` có thể chỉ cộng 150000 một lần, làm thiếu tiền.

Muốn tính **tổng tiền đơn**, hãy lấy nguồn ở đúng **cấp đơn** hoặc tổng hợp chi tiết về **mỗi đơn một hàng** rồi mới ghép:

```sql
WITH dong_don_hang(ma_don, stt_dong) AS (
    VALUES (1001::bigint, 1),
           (1001::bigint, 2),
           (1002::bigint, 1)
),
dem_dong AS (
    SELECT ma_don, COUNT(*) AS so_dong
    FROM dong_don_hang
    GROUP BY ma_don
)
SELECT
    d.ma_don,
    d.tong_tien,
    ct.so_dong
FROM don_hang AS d
JOIN dem_dong AS ct ON ct.ma_don = d.ma_don
WHERE d.ma_don = 1001;
-- Kết quả: ma_don=1001, tong_tien=150000, so_dong=2.
```

**Nguyên tắc về độ hạt (*grain*):** Trước mỗi phép `SUM`, hãy hỏi “**mỗi hàng hiện tại đại diện cho một đơn, một dòng đơn hay một tổ hợp nhân lên do JOIN?**” Phép tổng hợp chỉ đúng nếu độ hạt của tập hàng phù hợp với định nghĩa chỉ số.

### 12.2. `COUNT(DISTINCT ma_don)` có thể hữu ích nhưng không sửa mọi chỉ số

Nếu một đơn có nhiều dòng, `COUNT(DISTINCT d.ma_don)` có thể đếm số **đơn khác nhau** sau `JOIN`. Tuy nhiên, điều đó **không tự sửa** `SUM(d.tong_tien)` đã bị nhân theo dòng chi tiết. Mỗi chỉ số cần có **đơn vị đếm/tổng hợp** rõ ràng.

## 13. `HAVING`, `ORDER BY` và giới hạn kết quả

Giả sử muốn hiển thị **ba khách có tổng tiền đơn hoàn tất lớn nhất** và chỉ lấy khách có **ít nhất một** đơn hoàn tất:

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 1
ORDER BY tong_tien_hoan_tat DESC, ma_khach ASC
LIMIT 3;
```

Với dữ liệu mẫu, có ba khách đạt điều kiện. Hai khách có tổng 450000 (khách 1 và 3), khách 2 có tổng 300000; thứ tự phụ ở `ma_khach ASC` giúp kết quả hiển thị ổn định giữa hai nhóm bằng tiền.

**Không nhầm `LIMIT 3` với điều kiện “có ít nhất ba đơn”.** `LIMIT` giới hạn số **hàng kết quả cuối**, trong khi `HAVING COUNT(*) >= 3` lọc theo **số đơn trong một nhóm**.

### 13.1. Dùng bí danh hàm tổng hợp

Bí danh `AS tong_tien_hoan_tat` giúp đặt tên cột kết quả. PostgreSQL cho phép tham chiếu bí danh này trong `ORDER BY`, như ví dụ trên. Nhưng không nên viết `HAVING tong_tien_hoan_tat >= 400000` trong cùng cấp truy vấn PostgreSQL; hãy viết lại **`HAVING SUM(tong_tien) >= 400000`**.

Nếu muốn dùng tên bí danh trong điều kiện của **truy vấn bên ngoài**, có thể đóng gói kết quả nhóm trong CTE:

```sql
WITH theo_khach AS (
    SELECT ma_khach,
           COUNT(*) AS so_don,
           SUM(tong_tien) AS tong_tien_hoan_tat
    FROM don_hang
    WHERE trang_thai = 'hoan_tat'
    GROUP BY ma_khach
)
SELECT ma_khach, so_don, tong_tien_hoan_tat
FROM theo_khach
WHERE tong_tien_hoan_tat >= 400000
ORDER BY ma_khach;
-- Kết quả: ma_khach 1 và 3.
```

Lúc này `WHERE` của truy vấn ngoài lọc **các hàng đã tổng hợp do CTE cung cấp**, nên hoàn toàn hợp lệ.

## 14. `GROUP BY` và hàm cửa sổ (*window functions*) không giống nhau

`GROUP BY` **rút gọn nhiều hàng trong mỗi nhóm thành một hàng tổng hợp**, trừ những mức nhóm khác do truy vấn quy định.

Ngược lại, **hàm cửa sổ** như `SUM(...) OVER (PARTITION BY ...)` có thể giữ **mỗi đơn vẫn là một hàng** nhưng gắn thêm tổng của toàn bộ đơn cùng khách.

```sql
SELECT
    ma_don,
    ma_khach,
    tong_tien,
    SUM(tong_tien) OVER (
        PARTITION BY ma_khach
    ) AS tong_tien_cua_khach
FROM don_hang
WHERE trang_thai = 'hoan_tat'
ORDER BY ma_khach, ma_don;
```

Với khách 1, các đơn 1001 và 1002 **đều còn trong kết quả**, mỗi dòng cùng hiển thị tổng tiền của khách là 450000. Còn:

```sql
SELECT ma_khach, SUM(tong_tien) AS tong_tien_cua_khach
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach;
```

chỉ trả **một hàng cho khách 1**.

Hàm cửa sổ là chủ đề chuyên sâu hơn; điểm cần nhớ ở đây là **xác định đầu ra cần một hàng trên mỗi đối tượng hay một hàng trên mỗi nhóm**, rồi chọn công cụ phù hợp.

## 15. Kiểm tra tính đúng và hiệu năng của truy vấn tổng hợp

### 15.1. Đối soát cơ bản

Khi các nhóm là **phân hoạch không chồng lấn** của tập đầu vào, tổng số hàng giữa các nhóm phải bằng số hàng nguồn đã lọc:

```sql
WITH theo_trang_thai AS (
    SELECT trang_thai, COUNT(*) AS so_don
    FROM don_hang
    GROUP BY trang_thai
)
SELECT SUM(so_don) AS tong_don_sau_nhom
FROM theo_trang_thai;
-- Kết quả: 8.
```

So sánh với:

```sql
SELECT COUNT(*) AS tong_don_nguon
FROM don_hang;
-- Kết quả: 8.
```

Tương tự, tổng `SUM(tong_tien)` theo các nhóm trạng thái bằng tổng `tong_tien` toàn bảng nếu không có hàng bị loại, không làm nhân hàng qua `JOIN` và các điều kiện `NULL` được xử lý như mong muốn.

### 15.2. Các yếu tố tác động hiệu năng

- **Số hàng sau `WHERE`:** lọc đúng điều kiện nghiệp vụ sớm có thể giảm dữ liệu cần nhóm.
- **Số nhóm:** `GROUP BY ma_khach` có thể tạo rất nhiều nhóm nếu có hàng triệu khách; `GROUP BY trang_thai` thường ít nhóm hơn.
- **Chỉ mục:** có thể hữu ích cho `WHERE`, `JOIN` và đôi khi cho việc lấy dữ liệu theo khóa nhóm; nhưng không có quy tắc “cứ `GROUP BY` thì phải tạo chỉ mục cho mọi cột”.
- **Dung lượng và bộ nhớ:** DBMS có thể dùng chiến lược tổng hợp kiểu băm (*hash aggregation*) hoặc sắp xếp (*sort/group aggregation*) tùy kế hoạch.
- **`COUNT(DISTINCT ...)`:** có thể đòi xử lý loại trùng, tốn tài nguyên hơn đếm đơn giản.
- **`JOIN` nhiều bảng:** kiểm tra độ hạt của hàng sau ghép trước khi tổng hợp.

Trên PostgreSQL, dùng `EXPLAIN` hoặc `EXPLAIN (ANALYZE, BUFFERS)` để hiểu kế hoạch trên dữ liệu và môi trường thử nghiệm. `EXPLAIN ANALYZE` thực sự **chạy truy vấn**, nên cần thận trọng khi câu lệnh chứa thao tác ghi; các ví dụ trong bài đều chủ yếu là truy vấn `SELECT`.

## 16. Những sai lầm thường gặp

**Sai lầm 1: “`COUNT(cot)` luôn bằng `COUNT(*)`.”**  
Không. `COUNT(cot)` bỏ qua `NULL`, và `LEFT JOIN` có thể tạo hàng không khớp phía phải.

**Sai lầm 2: “`HAVING` chỉ là một tên khác của `WHERE`.”**  
Không. `WHERE` lọc hàng trước tổng hợp; `HAVING` lọc nhóm sau khi tính hàm tổng hợp.

**Sai lầm 3: “Có thể dùng `SUM(tong_tien)` trong `WHERE` trực tiếp.”**  
Không ở cùng cấp truy vấn tổng hợp. Hãy dùng `HAVING` hoặc lọc kết quả tổng hợp trong truy vấn ngoài.

**Sai lầm 4: “Đã `GROUP BY ma_khach` thì có thể chọn bất kỳ `ma_don` nào.”**  
Không. Một khách có nhiều mã đơn, không tồn tại một giá trị `ma_don` duy nhất cho cả nhóm.

**Sai lầm 5: “`GROUP BY` tự hiển thị khách có 0 đơn.”**  
Không. Nếu bắt đầu từ bảng đơn, khách chưa có đơn không có hàng nguồn. Dùng bảng khách làm phía trái của `LEFT JOIN` để giữ họ.

**Sai lầm 6: “`COUNT(*)` sau `LEFT JOIN` là số hàng con.”**  
Không trong trường hợp không khớp. `COUNT(*)` có thể đếm cả hàng có các cột con `NULL`; dùng `COUNT(khoa_chinh_con)` khi đếm hàng con.

**Sai lầm 7: “`SUM` trên một bảng đã `JOIN` vẫn luôn đúng.”**  
Không. Một đơn có hai dòng có thể làm tổng tiền đơn bị tính hai lần.

**Sai lầm 8: “`AVG` coi mọi `NULL` là 0.”**  
Không. `AVG` bỏ qua giá trị `NULL`; `SUM` trên đầu vào rỗng cũng có thể là `NULL`.

**Sai lầm 9: “`GROUP BY EXTRACT(MONTH ...)` đã phân biệt mọi năm.”**  
Không. Tháng 1 của nhiều năm có cùng số tháng. Cần năm+tháng hoặc ngày đầu tháng.

**Sai lầm 10: “`ORDER BY SUM(...) DESC LIMIT 3` có nghĩa chỉ tính tổng trên ba hàng nguồn.”**  
Không. Truy vấn tổng hợp trên các hàng đáp ứng điều kiện, sau đó sắp xếp **nhóm** và lấy ba nhóm đầu.

**Sai lầm 11: “Bí danh `AS tong` luôn dùng được ngay trong `HAVING tong > ...`.”**  
Không đảm bảo, và trong PostgreSQL ví dụ nên dùng biểu thức tổng hợp đầy đủ `HAVING SUM(...) > ...` hoặc CTE bên ngoài.

**Sai lầm 12: “Cùng mã khách xuất hiện ở nhiều đơn là trùng dữ liệu sai.”**  
Không. Đó là quan hệ một–nhiều hợp lệ. `GROUP BY` tổng hợp theo khóa khách, không thay thế việc hiểu khóa chính/khóa ngoại và ý nghĩa từng hàng.

## 17. Bài tập thực hành có gợi ý đáp án

Các câu hỏi sau sử dụng dữ liệu `khach_hang` và `don_hang` đã tạo tại mục 2, trước khi có thay đổi khác.

### Bài 1 — Tổng số đơn theo trạng thái

Viết SQL cho biết số đơn ở mỗi trạng thái. Có bao nhiêu đơn hoàn tất?

*Gợi ý đáp án:*

```sql
SELECT trang_thai, COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
```

Kết quả: `hoan_tat=5`, `da_huy=2`, `cho_xu_ly=1`.

### Bài 2 — Khách có ít nhất hai đơn hoàn tất

Hãy trả về mã khách, số đơn và tổng tiền của **các đơn hoàn tất**, chỉ giữ những khách có từ hai đơn trở lên.

*Gợi ý đáp án:*

```sql
SELECT ma_khach,
       COUNT(*) AS so_don,
       SUM(tong_tien) AS tong_tien
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
ORDER BY ma_khach;
```

Kết quả khách **1** và **2**.

### Bài 3 — Khách có tổng tiền hoàn tất trên 400000

Trong bộ dữ liệu mẫu, khách nào có tổng tiền hoàn tất **lớn hơn 400000**?

*Gợi ý đáp án:* Dùng `WHERE trang_thai='hoan_tat' GROUP BY ma_khach HAVING SUM(tong_tien)>400000`. Kết quả khách **1** và **3**.

### Bài 4 — Đưa cả khách chưa có đơn vào báo cáo

Hãy viết SQL trả về **đủ năm khách**, với số đơn hoàn tất của mỗi người, kể cả giá trị 0.

*Gợi ý đáp án:*

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS so_don_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Kết quả số đơn theo khách 1→5 là **2, 2, 1, 0, 0**.

### Bài 5 — Chọn đúng `COUNT`

Trong truy vấn `LEFT JOIN` ở bài 4, thay `COUNT(d.ma_don)` bằng `COUNT(*)` có thể làm khách **4** và **5** hiển thị bao nhiêu đơn? Vì sao?

*Gợi ý đáp án:* Mỗi khách có thể hiển thị **1**, do `LEFT JOIN` vẫn tạo một hàng khách với phía đơn có giá trị `NULL`. `COUNT(*)` đếm hàng sau ghép; `COUNT(d.ma_don)` chỉ đếm khóa đơn có dữ liệu.

### Bài 6 — Tổng tiền hoàn tất theo tháng

Hãy nhóm đơn hoàn tất theo đầu tháng; kết quả nào đúng cho tháng 1 và tháng 2 năm 2026?

*Gợi ý đáp án:* Dùng `date_trunc('month', ngay_dat::timestamp)::date` trong `SELECT` và `GROUP BY`, cùng điều kiện `WHERE trang_thai='hoan_tat'`. Tháng 1: **3 đơn, 570000**. Tháng 2: **2 đơn, 630000**.

### Bài 7 — Tìm khách chỉ có đơn hủy hoặc chưa có đơn

Viết truy vấn trả về khách **không có đơn hoàn tất**. Phân biệt người không có đơn nào với người chỉ có đơn bị hủy.

*Gợi ý đáp án:* `LEFT JOIN` lọc `hoan_tat` ở `ON`, `GROUP BY` khách, `HAVING COUNT(d.ma_don)=0` trả khách **4** và **5**. Để phân biệt, tính thêm tổng số đơn của từng khách bằng một tập tổng hợp riêng hoặc `COUNT` có điều kiện trên toàn bộ đơn.

### Bài 8 — Đếm và tổng hợp có điều kiện

Một truy vấn cần cùng lúc số đơn hoàn tất và số đơn bị hủy của mỗi khách. Nên dùng `WHERE trang_thai='hoan_tat'` ở ngoài cùng hay dùng `FILTER`/`CASE`?

*Gợi ý đáp án:* Dùng **`FILTER` hoặc `CASE`** cho từng chỉ số; `WHERE` ngoài cùng lọc mất đơn bị hủy trước khi tính.

### Bài 9 — Lỗi `SUM` sau `JOIN`

Đơn 1001 có tổng 150000, và bảng dòng có **hai hàng** trỏ tới đơn này. Vì sao `SUM(don_hang.tong_tien)` sau `JOIN` có thể thành 300000?

*Gợi ý đáp án:* Hai hàng dòng lặp lại giá trị cấp đơn qua `JOIN`; cần tổng hợp ở **độ hạt một hàng/đơn** hoặc nhóm bảng dòng trước khi ghép, không dùng `SUM(DISTINCT tong_tien)` như giải pháp chung.

### Bài 10 — `HAVING` có thể đứng một mình?

Không có `GROUP BY`, viết một câu SQL chỉ trả số đơn hoàn tất nếu có **ít nhất năm** đơn. Nếu chỉ có bốn đơn, kết quả thế nào?

*Gợi ý đáp án:*

```sql
SELECT COUNT(*) AS so_don
FROM don_hang
WHERE trang_thai = 'hoan_tat'
HAVING COUNT(*) >= 5;
```

Nếu chỉ bốn đơn, truy vấn trả **không có hàng**, chứ không phải một hàng ghi `4`.

## Tổng kết

`GROUP BY` tạo **những nhóm hàng cùng giá trị khóa nhóm**; `COUNT`, `SUM`, `AVG`, `MIN` và `MAX` tính chỉ số cho từng nhóm hoặc cho toàn bộ tập hàng nếu không có nhóm tường minh. `WHERE` xác định **hàng nào được tham gia tính toán**, còn `HAVING` xác định **nhóm nào đủ điều kiện xuất hiện trong kết quả**.

Để truy vấn tổng hợp đúng, luôn tự hỏi: **Một hàng nguồn đang biểu diễn điều gì? Nhóm theo những chiều nào? Chỉ tính những trạng thái và khoảng thời gian nào? `NULL` và hàng không khớp `JOIN` được xử lý ra sao? Kết quả tổng hợp có thể đối soát với số hàng nguồn không?**

Khi kết hợp `GROUP BY`, `HAVING`, khóa, `JOIN`, điều kiện lọc và kiểu dữ liệu tiền đúng cách, SQL trở thành công cụ không chỉ đọc dữ liệu mà còn **tạo báo cáo đáng tin cậy và kiểm tra tính nhất quán** — nền tảng thiết yếu cho các bài học về chỉ mục, giao dịch, phân tích và vận hành cơ sở dữ liệu.
