# Tính nguyên tử (Atomicity) qua ví dụ chuyển tiền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tính nguyên tử (Atomicity)** trong giao dịch cơ sở dữ liệu và nguyên tắc **tất cả hoặc không có gì** (*all or nothing*).
2. Phân tích rủi ro khi một nghiệp vụ gồm nhiều câu lệnh nhưng bị thực thi và xác nhận riêng lẻ.
3. Dùng `BEGIN`, `COMMIT` và `ROLLBACK` để nhóm nhiều thay đổi thành một giao dịch.
4. Thiết kế ví dụ chuyển tiền có kiểm tra tài khoản, số dư, số tiền hợp lệ và lịch sử giao dịch; hiểu vì sao lỗi ở bất kỳ bước nào phải hủy toàn bộ thay đổi.
5. Phân biệt Atomicity với Consistency, Isolation và Durability trong mô hình ACID.
6. Nhận diện giới hạn của giao dịch cơ sở dữ liệu đối với truy cập đồng thời và tác động bên ngoài như gửi email, gọi API hoặc chuyển tiền qua nhà cung cấp thanh toán.

Bài thuộc chương **Giao dịch** trong module `DATABASE_FUNDAMENTALS`. Giao dịch là nền tảng để thực hiện các thao tác nhiều bước trên dữ liệu có liên hệ với nhau. Tính nguyên tử giúp hệ thống tránh trạng thái dở dang, chẳng hạn tài khoản nguồn đã bị trừ tiền nhưng tài khoản nhận chưa được cộng.

Các ví dụ SQL trong bài dùng **PostgreSQL**. Khái niệm giao dịch có mặt trong nhiều hệ quản trị quan hệ, nhưng cú pháp xử lý lỗi, khóa và thủ tục có thể khác nhau giữa các DBMS.

## 1. Một nghiệp vụ có thể gồm nhiều thay đổi

Giả sử tài khoản A có 1.000.000 đồng và tài khoản B có 500.000 đồng. Khách hàng muốn chuyển 100.000 đồng từ A sang B.

Nghiệp vụ này ít nhất phải thực hiện:

1. Kiểm tra tài khoản nguồn và tài khoản nhận tồn tại.
2. Kiểm tra số tiền chuyển hợp lệ và tài khoản nguồn đủ số dư.
3. Trừ 100.000 đồng khỏi A.
4. Cộng 100.000 đồng vào B.
5. Ghi nhận lịch sử chuyển tiền.

Nếu tất cả bước thành công, số dư cuối là:

| Tài khoản | Trước giao dịch | Thay đổi | Sau giao dịch |
| --- | ---: | ---: | ---: |
| A | 1.000.000,00 | -100.000,00 | 900.000,00 |
| B | 500.000,00 | +100.000,00 | 600.000,00 |
| **Tổng** | **1.500.000,00** | **0,00** | **1.500.000,00** |

Nếu hệ thống chỉ trừ A rồi gặp lỗi trước khi cộng B, tiền sẽ biến mất khỏi tổng số dư. Nếu cộng B nhưng không trừ A, hệ thống lại tự tạo ra tiền. Cả hai đều là trạng thái sai đối với nghiệp vụ chuyển tiền.

**Tính nguyên tử** giải quyết vấn đề này: các thay đổi thuộc cùng một giao dịch được xem là **một đơn vị công việc**. Hoặc tất cả thay đổi được xác nhận, hoặc toàn bộ thay đổi của giao dịch bị hủy.

## 2. Định nghĩa Atomicity

**Atomicity (tính nguyên tử)** là thuộc tính yêu cầu một giao dịch được thực hiện theo nguyên tắc:

> **Tất cả các thao tác của giao dịch cùng thành công và được xác nhận, hoặc không thao tác nào của giao dịch được giữ lại như một phần kết quả đã cam kết.**

Với chuyển tiền:

- Nếu trừ A, cộng B và ghi lịch sử đều thành công, giao dịch có thể `COMMIT`.
- Nếu một bước thất bại trước khi giao dịch được xác nhận, hệ quản trị hủy các thay đổi thuộc giao dịch bằng `ROLLBACK`.

```mermaid
flowchart TD
    A["Bắt đầu giao dịch"] --> B["Trừ tiền tài khoản A"]
    B --> C{"Bước trừ tiền hợp lệ?"}
    C -->|Không| R["ROLLBACK<br/>Hủy mọi thay đổi"]
    C -->|Có| D["Cộng tiền tài khoản B"]
    D --> E{"Cộng tiền thành công?"}
    E -->|Không| R
    E -->|Có| F["Ghi lịch sử chuyển tiền"]
    F --> G{"Ghi lịch sử thành công?"}
    G -->|Không| R
    G -->|Có| H["COMMIT<br/>Xác nhận toàn bộ"]
```

Tính nguyên tử không có nghĩa mỗi câu lệnh riêng lẻ là một giao dịch nghiệp vụ hoàn chỉnh. Nó có nghĩa **ranh giới giao dịch** gom những câu lệnh cần đi cùng nhau thành một đơn vị.

### 2.1. Atomicity không phải là “mọi câu lệnh luôn thành công”

Giao dịch có thể thất bại vì:

- Tài khoản nguồn không tồn tại.
- Tài khoản nhận không tồn tại.
- Số dư không đủ.
- Số tiền bằng 0 hoặc âm.
- Vi phạm khóa ngoại, khóa chính hoặc ràng buộc `CHECK`.
- Mất kết nối, lỗi hệ thống hoặc giao dịch bị hủy.

Atomicity không bắt DBMS biến một giao dịch sai thành giao dịch đúng. Nó bảo đảm **những thay đổi dở dang không được lưu như một kết quả đã cam kết**.

## 3. Đặt Atomicity trong mô hình ACID

Một giao dịch quan hệ thường được mô tả qua bốn thuộc tính **ACID**:

| Thuộc tính | Ý nghĩa | Câu hỏi kiểm tra trong chuyển tiền |
| --- | --- | --- |
| **Atomicity** — Nguyên tử | Tất cả hoặc không có gì. | Nếu không cộng được cho B, khoản trừ A có bị hủy không? |
| **Consistency** — Nhất quán | Giao dịch hợp lệ đưa dữ liệu từ trạng thái thỏa ràng buộc sang trạng thái cũng thỏa ràng buộc. | Số dư có âm? Tài khoản có tồn tại? Số tiền có hợp lệ? |
| **Isolation** — Cô lập | Các giao dịch đồng thời không quan sát hoặc tạo ra những trạng thái trung gian trái với mức cô lập được bảo đảm. | Hai giao dịch cùng rút tiền có thể cùng tiêu vượt số dư không? |
| **Durability** — Bền vững | Sau khi giao dịch được xác nhận thành công, kết quả được lưu bền vững theo cam kết của DBMS. | Sau khi nhận xác nhận `COMMIT`, dữ liệu có được phục hồi sau sự cố theo cấu hình bảo đảm không? |

Bốn thuộc tính liên quan nhưng **không thay thế nhau**. Bài này tập trung vào Atomicity; các vấn đề về lịch thực thi đồng thời và mức cô lập cần được phân tích thêm.

## 4. Chuẩn bị bảng tài khoản và lịch sử chuyển tiền

Ta tạo hai bảng:

- `tai_khoan`: lưu số dư hiện tại của mỗi tài khoản.
- `chuyen_tien`: lưu từng giao dịch chuyển tiền đã ghi nhận.

### 4.1. Tạo cấu trúc và ràng buộc

```sql
-- PostgreSQL: chạy trong database/schema thực hành riêng.
CREATE TABLE tai_khoan (
    ma_tk VARCHAR(20) PRIMARY KEY,
    chu_tai_khoan TEXT NOT NULL,
    so_du NUMERIC(18, 2) NOT NULL
        CHECK (so_du >= 0)
);

CREATE TABLE chuyen_tien (
    ma_giao_dich BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_tk_nguon VARCHAR(20) NOT NULL
        REFERENCES tai_khoan(ma_tk),
    ma_tk_dich VARCHAR(20) NOT NULL
        REFERENCES tai_khoan(ma_tk),
    so_tien NUMERIC(18, 2) NOT NULL
        CHECK (so_tien > 0),
    thoi_diem TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ma_tk_nguon <> ma_tk_dich)
);
```

Giải thích:

- `PRIMARY KEY (ma_tk)` bảo đảm mã tài khoản định danh duy nhất.
- `so_du NOT NULL CHECK (so_du >= 0)` ngăn lưu số dư âm trong bảng.
- Hai `FOREIGN KEY` bảo đảm lịch sử chỉ tham chiếu tài khoản tồn tại.
- `CHECK (so_tien > 0)` cấm ghi giao dịch có số tiền bằng 0 hoặc âm.
- `CHECK (ma_tk_nguon <> ma_tk_dich)` ngăn chuyển tiền từ tài khoản sang chính nó trong ví dụ.

Những ràng buộc này bổ sung cho kiểm tra trong giao dịch. `CHECK (so_du >= 0)` không tự kiểm tra số dư có đủ để chuyển một khoản cụ thể; câu lệnh cập nhật vẫn phải có điều kiện nghiệp vụ.

### 4.2. Nạp dữ liệu ban đầu

```sql
INSERT INTO tai_khoan (ma_tk, chu_tai_khoan, so_du) VALUES
    ('TK01', 'Nguyễn An', 1000000.00),
    ('TK02', 'Trần Bình',  500000.00);

SELECT ma_tk, chu_tai_khoan, so_du
FROM tai_khoan
ORDER BY ma_tk;
```

Kết quả ban đầu:

| ma_tk | chu_tai_khoan | so_du |
| --- | --- | ---: |
| TK01 | Nguyễn An | 1.000.000,00 |
| TK02 | Trần Bình | 500.000,00 |

## 5. Điều gì xảy ra nếu không dùng một giao dịch?

Giả sử ứng dụng gửi hai câu lệnh độc lập:

```sql
-- Minh họa nguy cơ khi mỗi câu lệnh được tự động COMMIT riêng.
UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE ma_tk = 'TK01';

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE ma_tk = 'TK02';
```

Nếu chế độ **autocommit** đang bật, mỗi câu lệnh độc lập có thể được xác nhận ngay khi chạy thành công:

1. Câu lệnh đầu trừ tiền TK01 và được xác nhận.
2. Nếu TK02 không tồn tại, câu `UPDATE` thứ hai thường chỉ trả `UPDATE 0` — không tự phát sinh lỗi SQL. Nó cũng có thể gặp một lỗi thực thi/ràng buộc khác.
3. Nếu ứng dụng không kiểm tra số hàng bị ảnh hưởng hoặc không xử lý lỗi đúng cách, khoản trừ ở câu lệnh đầu vẫn đã được xác nhận riêng; không còn một giao dịch chung để tự động hủy nó.

Kết quả có thể là tiền đã bị trừ khỏi nguồn nhưng chưa đến tài khoản nhận. Đây là **lỗi thiết kế ranh giới giao dịch**.

Autocommit là chế độ tiện dụng cho câu lệnh đơn. Nó không tự biết rằng hai câu `UPDATE` thuộc cùng một nghiệp vụ chuyển tiền.

## 6. Dùng BEGIN, COMMIT và ROLLBACK

Các lệnh điều khiển cơ bản:

| Lệnh | Ý nghĩa |
| --- | --- |
| `BEGIN` hoặc `START TRANSACTION` | Bắt đầu một giao dịch tường minh. |
| `COMMIT` | Xác nhận tất cả thay đổi của giao dịch. |
| `ROLLBACK` | Hủy tất cả thay đổi chưa được xác nhận của giao dịch. |
| `SAVEPOINT ten_diem` | Đánh dấu một điểm trong giao dịch để có thể quay lui một phần. |
| `ROLLBACK TO SAVEPOINT ten_diem` | Hủy những thay đổi sau điểm lưu, giữ các thay đổi trước đó trong giao dịch. |

### 6.1. Minh họa chuyển tiền trong một giao dịch

```sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 100000.00
WHERE ma_tk = 'TK01'
  AND so_du >= 100000.00;

-- Kiểm tra câu lệnh trên cập nhật đúng 1 hàng.
-- Nếu không phải 1 hàng, phải ROLLBACK và dừng nghiệp vụ.

UPDATE tai_khoan
SET so_du = so_du + 100000.00
WHERE ma_tk = 'TK02';

-- Kiểm tra câu lệnh trên cũng cập nhật đúng 1 hàng.
-- Nếu không phải 1 hàng, phải ROLLBACK và dừng nghiệp vụ.

INSERT INTO chuyen_tien (ma_tk_nguon, ma_tk_dich, so_tien)
VALUES ('TK01', 'TK02', 100000.00);

COMMIT;
```

**Đây là khung minh họa quy trình**, trong đó ứng dụng hoặc người chạy SQL phải kiểm tra số hàng bị ảnh hưởng sau mỗi `UPDATE`. Không được bỏ qua hai bước kiểm tra rồi luôn chạy `COMMIT`:

- Nếu cập nhật TK01 là `UPDATE 0`, tài khoản không tồn tại hoặc số dư không đủ; không được tiếp tục cộng cho TK02.
- Nếu cập nhật TK02 là `UPDATE 0`, không được giữ khoản trừ TK01.
- Nếu lệnh ghi lịch sử vi phạm khóa ngoại hoặc ràng buộc khác, giao dịch cũng không được xác nhận một phần.

Trong PostgreSQL, khi một câu lệnh trong giao dịch tường minh gặp lỗi, giao dịch chuyển sang trạng thái lỗi; các câu lệnh tiếp theo thường không thể tiếp tục cho tới khi `ROLLBACK` hoặc quay lui về savepoint hợp lệ.

### 6.2. Kết quả sau COMMIT thành công

Nếu mọi bước đã thực hiện đúng một hàng và `COMMIT` thành công:

| Tài khoản | Số dư trước | Số dư sau |
| --- | ---: | ---: |
| TK01 | 1.000.000,00 | 900.000,00 |
| TK02 | 500.000,00 | 600.000,00 |

Bảng `chuyen_tien` có thêm một bản ghi:

| ma_tk_nguon | ma_tk_dich | so_tien |
| --- | --- | ---: |
| TK01 | TK02 | 100.000,00 |

Ba thay đổi — trừ nguồn, cộng đích và ghi lịch sử — được xác nhận như **một đơn vị**.

### 6.3. Nếu có lỗi thì ROLLBACK

Giả sử giao dịch đã trừ TK01 nhưng không thể cập nhật TK02. Nếu lỗi được phát hiện trước `COMMIT`, hãy hủy giao dịch:

```sql
ROLLBACK;

SELECT ma_tk, so_du
FROM tai_khoan
ORDER BY ma_tk;
```

Các thay đổi chưa xác nhận trong giao dịch bị hủy; số dư trở về trạng thái trước khi `BEGIN`. Không được hiểu `ROLLBACK` là một lệnh cộng lại số tiền theo công thức thủ công. DBMS dùng cơ chế quản lý giao dịch và phục hồi để khôi phục trạng thái dữ liệu của giao dịch.

**Chú ý:** Không chạy `ROLLBACK` sau một `COMMIT` đã thành công với kỳ vọng hoàn tác giao dịch cũ. Khi đã xác nhận, muốn điều chỉnh phải tạo **một giao dịch bù trừ mới** theo quy tắc nghiệp vụ và lưu vết đầy đủ.

## 7. Viết thao tác chuyển tiền có kiểm tra tự động

Ở phần trước, việc kiểm tra `UPDATE 1` được giao cho ứng dụng. Nếu quên kiểm tra, chương trình có thể thực hiện bước tiếp theo dù câu lệnh trước không cập nhật hàng nào.

PostgreSQL cho phép dùng **hàm PL/pgSQL** để gom các bước và chủ động phát sinh lỗi khi điều kiện không thỏa. Khi lời gọi hàm thất bại, các thay đổi mà câu lệnh gọi hàm đã thực hiện được hoàn tác cùng câu lệnh đó.

### 7.1. Tạo hàm chuyển tiền

```sql
CREATE OR REPLACE FUNCTION chuyen_tien(
    p_tk_nguon VARCHAR(20),
    p_tk_dich  VARCHAR(20),
    p_so_tien  NUMERIC(18, 2)
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    v_so_hang_khoa INTEGER;
    v_so_hang_cap_nhat INTEGER;
BEGIN
    -- 1. Kiểm tra đầu vào.
    IF p_tk_nguon IS NULL OR p_tk_dich IS NULL THEN
        RAISE EXCEPTION 'Tài khoản nguồn và tài khoản đích là bắt buộc';
    END IF;

    IF p_tk_nguon = p_tk_dich THEN
        RAISE EXCEPTION 'Không thể chuyển tiền cho chính tài khoản nguồn';
    END IF;

    IF p_so_tien IS NULL OR p_so_tien <= 0 THEN
        RAISE EXCEPTION 'Số tiền chuyển phải lớn hơn 0';
    END IF;

    -- 2. Khóa cả hai tài khoản theo cùng thứ tự mã để giảm
    --    nguy cơ deadlock khi hai giao dịch chuyển ngược chiều.
    PERFORM ma_tk
    FROM tai_khoan
    WHERE ma_tk IN (p_tk_nguon, p_tk_dich)
    ORDER BY ma_tk
    FOR UPDATE;

    GET DIAGNOSTICS v_so_hang_khoa = ROW_COUNT;

    IF v_so_hang_khoa <> 2 THEN
        RAISE EXCEPTION 'Không tìm thấy đủ hai tài khoản nguồn và đích';
    END IF;

    -- 3. Chỉ trừ nếu số dư hiện tại đủ.
    UPDATE tai_khoan
    SET so_du = so_du - p_so_tien
    WHERE ma_tk = p_tk_nguon
      AND so_du >= p_so_tien;

    GET DIAGNOSTICS v_so_hang_cap_nhat = ROW_COUNT;

    IF v_so_hang_cap_nhat <> 1 THEN
        RAISE EXCEPTION 'Số dư không đủ hoặc không thể ghi nợ tài khoản nguồn';
    END IF;

    -- 4. Cộng tiền vào tài khoản đích.
    UPDATE tai_khoan
    SET so_du = so_du + p_so_tien
    WHERE ma_tk = p_tk_dich;

    GET DIAGNOSTICS v_so_hang_cap_nhat = ROW_COUNT;

    IF v_so_hang_cap_nhat <> 1 THEN
        RAISE EXCEPTION 'Không thể ghi có tài khoản đích';
    END IF;

    -- 5. Ghi lịch sử. Nếu bước này lỗi, cả lời gọi hàm bị hủy.
    INSERT INTO chuyen_tien (ma_tk_nguon, ma_tk_dich, so_tien)
    VALUES (p_tk_nguon, p_tk_dich, p_so_tien);
END;
$$;
```

Điểm quan trọng:

- Hàm kiểm tra số tiền dương và hai mã tài khoản khác nhau.
- `SELECT ... FOR UPDATE` khóa các hàng tài khoản liên quan trong thời gian giao dịch, tránh hai giao dịch cùng sửa các hàng đó mà không được điều phối.
- `ORDER BY ma_tk` yêu cầu lấy khóa theo thứ tự thống nhất để **giảm khả năng deadlock** khi có giao dịch chuyển ngược chiều. DBMS vẫn có thể phát hiện deadlock trong những tương tác phức tạp khác; ứng dụng cần có chiến lược thử lại giao dịch bị hủy do deadlock.
- Câu `UPDATE` ghi nợ vẫn kiểm tra `so_du >= p_so_tien`; điều kiện này là lớp bảo vệ bổ sung.
- `GET DIAGNOSTICS ... ROW_COUNT` kiểm tra đúng số hàng được khóa/cập nhật. Nếu không đúng một hàng cho mỗi thao tác, hàm phát sinh lỗi.
- Bản ghi lịch sử nằm trong cùng lời gọi hàm. Nếu lệnh `INSERT` thất bại, thay đổi số dư cũng không được giữ lại như kết quả đã cam kết.

### 7.2. Gọi hàm trong một giao dịch

```sql
BEGIN;

SELECT chuyen_tien('TK01', 'TK02', 100000.00);

COMMIT;
```

Nếu lời gọi thành công, kiểm tra:

```sql
SELECT ma_tk, so_du
FROM tai_khoan
ORDER BY ma_tk;

SELECT ma_giao_dich, ma_tk_nguon, ma_tk_dich, so_tien, thoi_diem
FROM chuyen_tien
ORDER BY ma_giao_dich;
```

Trong PostgreSQL, nếu chạy `SELECT chuyen_tien(...)` **không nằm trong một giao dịch tường minh**, bản thân câu lệnh gọi hàm vẫn được thực hiện trong giao dịch ngầm của câu lệnh khi autocommit bật. Vì thế các thay đổi bên trong một lần gọi hàm cũng được xác nhận hoặc hủy cùng câu lệnh đó. Dùng `BEGIN` tường minh khi cần gom thêm những thao tác nghiệp vụ khác vào cùng đơn vị giao dịch.

### 7.3. Thử trường hợp không đủ số dư

Với TK01 ban đầu có 1.000.000 đồng, thử chuyển 2.000.000 đồng:

```sql
BEGIN;

SELECT chuyen_tien('TK01', 'TK02', 2000000.00);

-- Lời gọi hàm phát sinh lỗi do số dư không đủ.
-- Giao dịch hiện tại ở trạng thái lỗi trong PostgreSQL.
ROLLBACK;
```

Kết quả kỳ vọng:

- Hàm từ chối giao dịch trước khi ghi có tài khoản nhận.
- Giao dịch được `ROLLBACK`.
- Số dư TK01, TK02 và lịch sử chuyển tiền không thay đổi bởi lần gọi thất bại.

Nếu lỗi xuất hiện trong câu lệnh gọi hàm, PostgreSQL đánh dấu giao dịch tường minh là thất bại. Cần `ROLLBACK`; không được bỏ qua lỗi rồi cố `COMMIT` những thay đổi trước đó.

## 8. SAVEPOINT: quay lui một phần khi nghiệp vụ cho phép

Atomicity thường được trình bày theo toàn bộ giao dịch: `COMMIT` hoặc `ROLLBACK`. SQL còn có **savepoint** để đánh dấu điểm có thể quay lui bên trong một giao dịch.

Ví dụ:

```sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 10000
WHERE ma_tk = 'TK01';

SAVEPOINT sau_khi_ghi_no;

-- Một thao tác tùy chọn tiếp theo có thể thất bại.
UPDATE tai_khoan
SET so_du = so_du + 10000
WHERE ma_tk = 'TK02';

-- Nếu cần hủy các thay đổi sau savepoint:
ROLLBACK TO SAVEPOINT sau_khi_ghi_no;

-- Có thể tiếp tục một luồng xử lý khác nếu nghiệp vụ cho phép.
ROLLBACK;
```

Ví dụ này chỉ minh họa cú pháp. **Không dùng savepoint để biến một lần chuyển tiền thất bại thành một giao dịch thành công** bằng cách giữ lại khoản ghi nợ. Với chuyển tiền, nếu không thể ghi có cho tài khoản nhận, yêu cầu nghiệp vụ là hủy cả khoản ghi nợ; vì vậy phải `ROLLBACK` toàn bộ giao dịch.

Savepoint phù hợp khi một nghiệp vụ có những bước tùy chọn mà việc thất bại của chúng **không làm mất tính đúng đắn của phần công việc chính**, và điều đó đã được định nghĩa rõ. Nó không thay thế việc thiết kế ranh giới giao dịch.

## 9. Atomicity bảo vệ gì và không tự bảo vệ điều gì?

### 9.1. Bảo vệ khỏi trạng thái cập nhật dở dang

Trong chuyển tiền, Atomicity bảo đảm:

- Không giữ riêng khoản trừ TK01 nếu giao dịch chưa hoàn tất.
- Không giữ riêng khoản cộng TK02 nếu phần còn lại của giao dịch thất bại.
- Không ghi một bản ghi lịch sử như kết quả hoàn tất nếu thay đổi số dư liên quan bị hủy.
- Không giữ một phần những thay đổi thuộc giao dịch đã bị `ROLLBACK`.

Đây là tính chất cốt lõi để nhiều thao tác trên nhiều hàng/bảng có thể được xử lý như **một đơn vị nghiệp vụ**.

### 9.2. Atomicity không thay thế Consistency

Nếu một giao dịch nguyên tử ghi số tiền âm vào một cột mà không có ràng buộc, DBMS vẫn có thể xác nhận **một kết quả sai về nghiệp vụ** nếu câu lệnh được phép thực hiện.

Ví dụ, `CHECK (so_du >= 0)` và `CHECK (so_tien > 0)` giúp duy trì một số bất biến. Ứng dụng còn cần kiểm tra tài khoản hợp lệ, giới hạn chuyển tiền, trạng thái phong tỏa, phí và quy định nghiệp vụ.

**Nguyên tử không đồng nghĩa hợp lệ.** Nó chỉ bảo đảm tất cả thay đổi của đơn vị giao dịch cùng được giữ hoặc cùng bị hủy.

### 9.3. Atomicity không thay thế Isolation

Giả sử TK01 có 1.000.000 đồng. Hai giao dịch đồng thời đều muốn chuyển 800.000 đồng:

- Nếu cả hai cùng đọc số dư 1.000.000 trước khi ghi và không khóa/kiểm tra đúng cách, ứng dụng có thể tính toán dựa trên một trạng thái đã cũ.
- Atomicity riêng lẻ không bảo đảm hai giao dịch cùng nhau không vi phạm quy tắc số dư.

Trong ví dụ hàm ở mục 7, `FOR UPDATE` khóa hai hàng tài khoản trong lúc xử lý và `UPDATE ... WHERE so_du >= p_so_tien` kiểm tra điều kiện trên dữ liệu được cập nhật. Đây là các biện pháp liên quan đến **đồng thời và cô lập**, bổ sung cho Atomicity.

Nếu nhiều giao dịch khóa tài khoản theo thứ tự khác nhau, có thể xảy ra **deadlock**. PostgreSQL phát hiện và hủy một giao dịch để phá vòng chờ; ứng dụng nên xử lý lỗi phù hợp và thử lại toàn bộ đơn vị công việc khi an toàn.

### 9.4. Atomicity không thay thế Durability

`COMMIT` thành công có nghĩa DBMS xác nhận giao dịch theo mức bảo đảm bền vững của cấu hình. **Durability** tập trung vào việc kết quả đã xác nhận còn được giữ qua sự cố và phục hồi.

Atomicity tập trung vào **tính trọn vẹn của một giao dịch**; Durability tập trung vào **sự tồn tại bền vững của kết quả đã cam kết**. Hai thuộc tính liên quan nhưng khác câu hỏi.

## 10. Giao dịch cơ sở dữ liệu không tự hoàn tác tác động bên ngoài

Giả sử sau khi trừ tiền và cộng tiền, ứng dụng gọi dịch vụ gửi SMS. Nếu SMS đã được gửi nhưng giao dịch cơ sở dữ liệu sau đó `ROLLBACK`, DBMS **không thể thu hồi tin nhắn đã gửi**.

Tương tự, giao dịch SQL thông thường không thể tự hoàn tác:

- Email đã gửi.
- Yêu cầu HTTP đã được dịch vụ bên ngoài xử lý.
- Lệnh chuyển tiền đã được nhà cung cấp thanh toán xác nhận.
- Tệp đã được ghi lên một hệ thống lưu trữ độc lập.

Vì thế, hệ thống thường cần **thứ tự xử lý và cơ chế phối hợp**:

1. Ghi thay đổi dữ liệu và một sự kiện cần gửi vào **bảng outbox** trong cùng giao dịch.
2. `COMMIT` giao dịch.
3. Một tiến trình khác đọc sự kiện đã cam kết và gửi thông báo/dữ liệu ra ngoài.
4. Ghi nhận kết quả gửi, có cơ chế thử lại và chống xử lý trùng phù hợp.

Đây là ý tưởng **transactional outbox** ở mức khái quát. Nó giúp đồng bộ việc ghi dữ liệu và ghi nhận ý định phát sự kiện trong cùng ranh giới giao dịch; việc giao nhận ngoài hệ thống vẫn cần xử lý lặp, lỗi và tính idempotent.

**Không gửi SMS/email trước rồi giả định `ROLLBACK` SQL có thể thu hồi tác động đó.**

## 11. Tính nguyên tử khi gặp lỗi và sự cố

### 11.1. Lỗi câu lệnh trước COMMIT

Nếu một câu lệnh vi phạm `CHECK`, `FOREIGN KEY`, `PRIMARY KEY` hoặc lỗi thực thi khác trong giao dịch PostgreSQL, giao dịch có thể chuyển sang trạng thái lỗi. Người gọi phải hủy giao dịch hoặc quay lui về savepoint phù hợp; không thể tiếp tục như thể câu lệnh thất bại chưa từng xảy ra.

### 11.2. Ứng dụng mất kết nối khi COMMIT

Một tình huống khó hơn: ứng dụng gửi `COMMIT` nhưng kết nối bị mất trước khi nhận phản hồi. Ứng dụng có thể **không biết chắc** máy chủ đã xác nhận hay chưa. Không nên lập tức gửi lại lệnh chuyển tiền như một giao dịch mới, vì có nguy cơ chuyển hai lần nếu lần đầu đã thành công.

Hệ thống tài chính thường cần **mã yêu cầu duy nhất/idempotency key**, bảng yêu cầu giao dịch và cách truy vấn trạng thái để một yêu cầu được gửi lại không tạo giao dịch trùng. Đây là một lớp thiết kế ứng dụng bổ sung cho Atomicity.

### 11.3. Phục hồi sau sự cố máy chủ

DBMS dùng nhật ký giao dịch và cơ chế phục hồi (chẳng hạn write-ahead logging trong PostgreSQL) để khôi phục trạng thái phù hợp sau sự cố:

- Các giao dịch chưa được xác nhận không được giữ như giao dịch hoàn tất.
- Các giao dịch đã xác nhận được phục hồi theo cam kết bền vững và cấu hình hệ thống.

Chi tiết phục hồi phụ thuộc DBMS, cấu hình lưu trữ và kiến trúc sao lưu/nhân bản. Không nên đồng nhất việc **có transaction** với việc đã có đầy đủ chiến lược backup, disaster recovery và tính sẵn sàng cao.

## 12. Các lỗi thường gặp khi sử dụng giao dịch

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Thực hiện từng `UPDATE` với autocommit riêng. | Một nửa nghiệp vụ có thể được xác nhận. | Đặt các bước liên quan trong cùng giao dịch. |
| Luôn chạy `COMMIT` dù `UPDATE` không tác động hàng nào. | Có thể ghi có cho bên nhận dù bên gửi chưa bị trừ. | Kiểm tra số hàng cập nhật; lỗi thì hủy toàn bộ. |
| Kiểm tra số dư bằng `SELECT` rồi cập nhật mà không có kiểm soát đồng thời. | Giá trị có thể thay đổi giữa lúc kiểm tra và ghi. | Dùng khóa, điều kiện cập nhật và mức cô lập phù hợp. |
| Nghĩ `ROLLBACK` có thể đảo ngược một `COMMIT` đã thành công. | Gây hiểu sai về trạng thái giao dịch. | Tạo giao dịch bù trừ mới có lưu vết. |
| Gửi email/SMS trước khi dữ liệu được xác nhận. | Thông báo có thể nói giao dịch thành công dù DB đã rollback. | Phát sự kiện sau commit, dùng outbox khi cần phối hợp đáng tin cậy. |
| Bỏ qua lỗi deadlock/serialization. | Giao dịch bị hủy nhưng ứng dụng có thể mất nghiệp vụ. | Bắt lỗi và thử lại toàn bộ giao dịch khi phù hợp. |
| Chỉ ghi số dư mới, không có lịch sử nghiệp vụ. | Khó đối soát và kiểm toán. | Ghi sổ giao dịch trong cùng ranh giới nguyên tử. |
| Chia một nghiệp vụ thành nhiều transaction không có thiết kế bù trừ. | Hệ thống có thể dừng ở trạng thái trung gian giữa các transaction. | Xác định ranh giới nghiệp vụ hoặc thiết kế saga/compensation khi bắt buộc chia nhỏ. |

## 13. Quy trình thiết kế một giao dịch nguyên tử

Khi gặp nghiệp vụ nhiều bước, có thể dùng trình tự sau:

### Bước 1 — Xác định đơn vị nghiệp vụ

Viết rõ kết quả nào phải cùng tồn tại. Với chuyển tiền, đó là **ghi nợ nguồn + ghi có đích + ghi lịch sử**.

### Bước 2 — Xác định điều kiện đầu vào

Kiểm tra:

- Tài khoản nguồn và đích tồn tại.
- Hai tài khoản không trùng nhau.
- Số tiền lớn hơn 0.
- Số dư đủ và tài khoản được phép giao dịch.

### Bước 3 — Xác định các bất biến dữ liệu

Ví dụ:

- Số dư không âm.
- Mỗi mã tài khoản duy nhất.
- Lịch sử chỉ tham chiếu tài khoản hợp lệ.
- Số tiền giao dịch phải dương.

Biểu diễn bất biến bằng `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `CHECK` khi phù hợp; các quy tắc phức tạp hơn cần kiểm soát ở transaction hoặc tầng nghiệp vụ.

### Bước 4 — Chọn thứ tự cập nhật và kiểm soát đồng thời

Xác định tài nguyên cần khóa, thứ tự lấy khóa và điều kiện cập nhật. Cân nhắc deadlock, retry và mức cô lập phù hợp.

### Bước 5 — Đặt BEGIN và COMMIT đúng ranh giới

Nhóm các thao tác phải cùng thành công. Nếu bất kỳ bước bắt buộc nào lỗi, `ROLLBACK` toàn bộ giao dịch.

### Bước 6 — Ghi lịch sử và xử lý tác động ngoài hệ thống

Ghi sổ giao dịch trong cùng ranh giới nguyên tử. Thông báo hoặc tích hợp bên ngoài chỉ nên thực hiện theo quy trình có thể phục hồi, chẳng hạn outbox.

### Bước 7 — Kiểm tra kết quả sau commit

Đối soát số dư nguồn/đích, bản ghi lịch sử, số tiền và mã yêu cầu. Với thao tác có thể được gửi lại, cần cơ chế chống xử lý trùng.

## 14. Bài tập tự kiểm tra

**Câu 1.** Một giao dịch chuyển tiền gồm trừ A, cộng B và ghi lịch sử. Nếu bước ghi lịch sử thất bại trước `COMMIT`, kết quả đúng theo Atomicity là gì?

*Gợi ý đáp án:* Toàn bộ giao dịch bị hủy, gồm cả khoản trừ A và khoản cộng B. Không được giữ số dư đã thay đổi mà thiếu lịch sử theo yêu cầu nghiệp vụ.

**Câu 2.** Vì sao hai câu `UPDATE` chạy độc lập trong autocommit không bảo đảm tính nguyên tử của chuyển tiền?

*Gợi ý đáp án:* Mỗi câu có thể được xác nhận riêng. Nếu câu thứ hai thất bại, câu thứ nhất đã commit và không tự bị hủy.

**Câu 3.** `BEGIN` và `COMMIT` có vai trò gì?

*Gợi ý đáp án:* `BEGIN` mở ranh giới giao dịch tường minh; `COMMIT` xác nhận các thay đổi của giao dịch thành một kết quả.

**Câu 4.** `ROLLBACK` có thể hoàn tác một giao dịch đã `COMMIT` trước đó không?

*Gợi ý đáp án:* Không. Muốn điều chỉnh kết quả đã cam kết phải tạo giao dịch bù trừ mới.

**Câu 5.** `CHECK (so_du >= 0)` có tự bảo đảm tài khoản có đủ tiền cho mọi lần chuyển không?

*Gợi ý đáp án:* Nó ngăn lưu số dư âm, nhưng thao tác chuyển vẫn cần điều kiện ghi nợ và kiểm soát đồng thời để kiểm tra số dư đủ.

**Câu 6.** Atomicity có đồng nghĩa với Isolation không?

*Gợi ý đáp án:* Không. Atomicity bảo đảm tất cả hoặc không có gì cho một giao dịch; Isolation điều phối ảnh hưởng giữa các giao dịch chạy đồng thời.

**Câu 7.** Vì sao gửi SMS thành công rồi `ROLLBACK` cơ sở dữ liệu không thể thu hồi SMS?

*Gợi ý đáp án:* SMS là tác động ngoài giao dịch DBMS; `ROLLBACK` chỉ hoàn tác thay đổi nằm trong phạm vi giao dịch cơ sở dữ liệu.

**Câu 8.** Nếu ứng dụng mất kết nối ngay sau khi gửi `COMMIT`, vì sao không nên gửi lại yêu cầu chuyển tiền như một giao dịch mới?

*Gợi ý đáp án:* Không biết chắc máy chủ đã commit hay chưa; gửi lại có thể tạo chuyển tiền hai lần. Cần mã yêu cầu duy nhất và cơ chế kiểm tra trạng thái/idempotency.

**Câu 9.** Hai giao dịch chuyển tiền ngược chiều cùng khóa hai tài khoản có thể gặp vấn đề gì?

*Gợi ý đáp án:* Có thể deadlock nếu mỗi giao dịch giữ một khóa và chờ khóa còn lại. Khóa theo thứ tự thống nhất giúp giảm nguy cơ; vẫn cần xử lý retry khi DBMS hủy giao dịch do deadlock.

**Câu 10.** Vì sao bản ghi lịch sử chuyển tiền nên được ghi trong cùng giao dịch với thay đổi số dư?

*Gợi ý đáp án:* Để không có số dư đã đổi mà thiếu lịch sử, hoặc có lịch sử ghi nhận giao dịch mà số dư chưa thay đổi. Cả hai phần cần được xác nhận/hủy cùng nhau.

## Tổng kết

**Atomicity** bảo đảm một giao dịch được thực hiện theo nguyên tắc **tất cả hoặc không có gì**. Với chuyển tiền, khoản ghi nợ, khoản ghi có và bản ghi lịch sử phải cùng được xác nhận; nếu một bước bắt buộc thất bại, toàn bộ thay đổi chưa commit phải được hủy.

Để triển khai, cần xác định đúng ranh giới nghiệp vụ, dùng `BEGIN`/`COMMIT`/`ROLLBACK`, kiểm tra số hàng cập nhật và khai báo ràng buộc phù hợp. Tính nguyên tử không tự thay thế kiểm tra nghiệp vụ, cô lập giao dịch đồng thời, độ bền sau commit hoặc cơ chế phối hợp với dịch vụ bên ngoài. Khi hiểu rõ phạm vi này, người phát triển có thể xây dựng các thao tác nhiều bước đáng tin cậy và tránh lưu trạng thái dở dang trong cơ sở dữ liệu.
