# Tách thuộc tính đa trị và nhóm lặp thành bảng phụ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **thuộc tính đa trị** (*multivalued attribute*) và **nhóm lặp** (*repeating group*) trong một thiết kế bảng.
2. Giải thích vì sao việc nhét nhiều giá trị độc lập vào một ô hoặc tạo các cột `phone_1`, `phone_2`, `phone_3` làm khó kiểm tra ràng buộc, truy vấn và cập nhật.
3. Thiết kế lại thành **bảng cha – bảng con** hoặc **bảng liên kết**, xác định đúng khóa chính, khóa ngoại, ràng buộc duy nhất và số lượng liên kết.
4. Viết SQL minh họa trên PostgreSQL để thêm, truy vấn, cập nhật, xóa và chuyển đổi dữ liệu từ cấu trúc cũ.
5. Phân biệt yêu cầu của mô hình quan hệ với các lựa chọn thực tế như mảng/JSON, đồng thời nhận biết những tình huống cần giữ thứ tự, giữ bản ghi trùng hoặc bảo toàn dữ liệu lịch sử.

Bài thuộc chương **Thiết kế quan hệ** trong module `DATABASE_FUNDAMENTALS`. Kiến thức này nối mô hình thực thể với **bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa và SQL**; đặc biệt hữu ích khi chuyển dữ liệu từ bảng tính, biểu mẫu hoặc một lược đồ ban đầu chưa được chuẩn hóa sang RDBMS.

## 1. Nhận diện vấn đề từ một bảng thực tế

Giả sử hệ thống chăm sóc khách hàng cần lưu một khách có thể có nhiều số điện thoại. Thiết kế ban đầu:

| ma_khach | ho_ten | dien_thoai_1 | dien_thoai_2 | dien_thoai_3 |
| --- | --- | --- | --- | --- |
| 101 | Nguyễn An | 0900000001 | 0283000001 | `NULL` |
| 102 | Trần Bình | 0900000002 | `NULL` | `NULL` |
| 103 | Lê Chi | 0900000003 | 0900000004 | 0900000005 |

Thoạt nhìn bảng có vẻ đơn giản. Nhưng hãy thử trả lời:

- Nếu khách `103` có **số điện thoại thứ tư**, thêm vào đâu?
- Muốn tìm **mọi khách có số 0900000004**, phải kiểm tra bao nhiêu cột?
- Muốn đếm số điện thoại của mỗi khách, phải xử lý bao nhiêu giá trị `NULL`?
- Nếu mỗi số còn có **loại** (di động/bàn), **mức ưu tiên** và **ngày xác minh**, cần tạo thêm bao nhiêu nhóm cột?

Các cột `dien_thoai_1`, `dien_thoai_2`, `dien_thoai_3` là một **nhóm lặp**: chúng mang cùng một loại thông tin và chỉ khác vị trí được đánh số.

Một cách khác cũng dễ gặp:

| ma_khach | ho_ten | ds_dien_thoai |
| --- | --- | --- |
| 101 | Nguyễn An | `0900000001,0283000001` |
| 102 | Trần Bình | `0900000002` |
| 103 | Lê Chi | `0900000003,0900000004,0900000005` |

Trong bảng thứ hai, danh sách số được nhét vào **một chuỗi có dấu phân cách**. Mọi thao tác tìm kiếm, thay đổi hoặc kiểm tra từng số đều phải tách và diễn giải chuỗi; dữ liệu từng số **không có cấu trúc cột độc lập** để áp ràng buộc.

**Giải pháp quan hệ thường phù hợp:** chuyển từ “một hàng khách chứa nhiều vị trí số điện thoại” sang **mỗi số điện thoại là một hàng trong bảng phụ**, liên kết với khách.

## 2. Thuộc tính đa trị và nhóm lặp khác nhau thế nào?

### 2.1. Thuộc tính đa trị

**Thuộc tính đa trị** mô tả một đặc trưng mà **một thực thể có thể có nhiều giá trị**. Ví dụ:

- Một khách hàng có nhiều số điện thoại.
- Một nhân viên biết nhiều kỹ năng.
- Một sản phẩm có nhiều hình ảnh.
- Một đơn hàng chứa nhiều dòng hàng, mỗi dòng có số lượng và đơn giá riêng.

Trong mô hình thực thể–liên kết (ER), số điện thoại có thể được xem là thuộc tính đa trị của khách; khi chuyển sang mô hình quan hệ, ta thường tạo thực thể/bảng phụ để lưu từng giá trị và những thuộc tính đi kèm.

**Lưu ý:** “Đa trị” nói về **quy tắc nghiệp vụ**, không có nghĩa mọi giá trị đa trị đều nên cắt thành các ký tự hay từng thành phần nhỏ nhất. Chẳng hạn một số điện thoại là một giá trị logic; ta không tạo một hàng riêng cho mỗi chữ số.

### 2.2. Nhóm lặp

**Nhóm lặp** là cách hiện thực hóa nhiều lần xuất hiện của cùng một cấu trúc trong **một hàng**:

```text
email_1, email_2, email_3

san_pham_1, so_luong_1, don_gia_1,
san_pham_2, so_luong_2, don_gia_2,
san_pham_3, so_luong_3, don_gia_3
```

Nhóm lặp có thể chỉ gồm **một trường lặp** (nhiều điện thoại), hoặc **một bộ trường lặp** (mỗi dòng đơn hàng có sản phẩm, số lượng, đơn giá).

Hai cách biểu diễn khác nhau nhưng cùng hé lộ một mô hình chưa phù hợp: **số lượng phần tử thay đổi theo từng thực thể, trong khi số cột của bảng lại cố định**.

### 2.3. Quan hệ với dạng chuẩn thứ nhất (1NF)

Trong cách tiếp cận **mô hình quan hệ truyền thống**, các thuộc tính của một bộ phải có giá trị thuộc miền đã định nghĩa và không chứa những *nhóm lặp cần thao tác như nhiều thực thể con*. Vì thế, tách danh sách giá trị độc lập thành những bộ riêng là một bước căn bản khi thiết kế theo **dạng chuẩn thứ nhất (First Normal Form, 1NF)**.

Tuy nhiên, cần tránh cách diễn giải quá cứng rằng **mọi kiểu mảng, JSON hoặc giá trị phức hợp đều tự động “sai 1NF”**. SQL hiện đại và các DBMS hỗ trợ kiểu giá trị phong phú; tính “nguyên tử” còn phụ thuộc cách định nghĩa miền và các phép toán mong muốn. Trong bài này, quyết định tách được thúc đẩy bởi nhu cầu **định danh, kiểm tra, tìm kiếm, liên kết và cập nhật từng phần tử như một bản ghi độc lập**.

> Quy tắc thực hành: **Nếu các phần tử trong một danh sách có thể được tìm riêng, sửa riêng, đánh dấu riêng hoặc tham chiếu riêng, hãy cân nhắc mô hình hóa mỗi phần tử thành một hàng liên quan.**

## 3. Chuyển thuộc tính đa trị thành bảng cha – bảng con

Với bài toán số điện thoại, thiết kế lại:

```mermaid
erDiagram
    KHACH_HANG ||--o{ SO_DIEN_THOAI_KHACH : "co"
    KHACH_HANG {
      bigint id PK
      text ho_ten
    }
    SO_DIEN_THOAI_KHACH {
      bigint id PK
      bigint khach_hang_id FK
      text so_dien_thoai
      text loai
      boolean la_mac_dinh
    }
```

Trong sơ đồ:

- `KHACH_HANG` lưu **một hàng cho mỗi khách**.
- `SO_DIEN_THOAI_KHACH` lưu **một hàng cho mỗi lần gắn một số điện thoại với khách**.
- `khach_hang_id` là khóa ngoại: mỗi bản ghi số điện thoại thuộc về một khách có thật.
- Một khách có **0..N** số điện thoại nếu nghiệp vụ cho phép tạo khách mà chưa có số.
- Mỗi bản ghi số điện thoại có **1..1** khách nếu `khach_hang_id` bắt buộc và có FK.

### 3.1. Cài đặt bằng PostgreSQL

```sql
CREATE TABLE khach_hang (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE so_dien_thoai_khach (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    so_dien_thoai VARCHAR(30) NOT NULL,
    loai VARCHAR(20) NOT NULL DEFAULT 'khac'
        CHECK (loai IN ('di_dong', 'co_dinh', 'khac')),
    la_mac_dinh BOOLEAN NOT NULL DEFAULT FALSE,
    FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE CASCADE,
    CONSTRAINT ck_so_dien_thoai_khong_rong
        CHECK (length(btrim(so_dien_thoai)) > 0),
    CONSTRAINT uq_khach_so_dien_thoai
        UNIQUE (khach_hang_id, so_dien_thoai)
);

-- Ví dụ PostgreSQL: nhiều nhất một số mặc định cho mỗi khách.
CREATE UNIQUE INDEX uq_mot_sdt_mac_dinh_moi_khach
ON so_dien_thoai_khach (khach_hang_id)
WHERE la_mac_dinh;
```

Giải thích:

- `PRIMARY KEY (id)` giúp mỗi **hàng số điện thoại** có định danh riêng, hữu ích nếu muốn lưu lịch sử xác minh hoặc thay đổi loại số.
- `FOREIGN KEY` + `NOT NULL` bảo vệ việc một hàng số có khách tồn tại.
- `UNIQUE (khach_hang_id, so_dien_thoai)` ngăn lưu **cùng một chuỗi số hai lần cho một khách** trong phạm vi giả định; **không** cấm hai khách dùng cùng số.
- Chỉ mục duy nhất có điều kiện `WHERE la_mac_dinh` bảo đảm mỗi khách có **nhiều nhất một** số được đánh dấu mặc định; **không bảo đảm khách có ít nhất một số mặc định**.
- `ON DELETE CASCADE` là lựa chọn minh họa: xóa khách kéo theo xóa các số liên quan. Với yêu cầu lưu lịch sử hoặc pháp lý, phải cân nhắc `RESTRICT`, xóa mềm hoặc chính sách khác.

**Quan trọng:** Ràng buộc duy nhất kiểm tra giá trị chuỗi theo quy tắc so sánh của DBMS. Các cách viết `0900000001`, `+84900000001` hay có dấu cách có thể được coi là **khác nhau**, dù là cùng số ngoài thực tế. Nếu nghiệp vụ cần duy nhất theo số chuẩn hóa, hãy xác định quy tắc chuẩn hóa (ví dụ E.164 phù hợp ngữ cảnh), vị trí thực thi và cách kiểm thử trước khi khai báo `UNIQUE`.

### 3.2. Thêm dữ liệu sau khi tách

```sql
INSERT INTO khach_hang (id, ho_ten) VALUES
    (101, 'Nguyễn An'),
    (102, 'Trần Bình'),
    (103, 'Lê Chi');

INSERT INTO so_dien_thoai_khach
    (khach_hang_id, so_dien_thoai, loai, la_mac_dinh)
VALUES
    (101, '0900000001', 'di_dong', TRUE),
    (101, '0283000001', 'co_dinh', FALSE),
    (102, '0900000002', 'di_dong', TRUE),
    (103, '0900000003', 'di_dong', TRUE),
    (103, '0900000004', 'di_dong', FALSE),
    (103, '0900000005', 'di_dong', FALSE);
```

Một khách có thêm số mới chỉ cần **chèn hàng con**, không cần `ALTER TABLE`:

```sql
INSERT INTO so_dien_thoai_khach
    (khach_hang_id, so_dien_thoai, loai)
VALUES
    (103, '0900000006', 'di_dong');
```

Nếu cần đổi số mặc định, phải xử lý ràng buộc duy nhất:

```sql
-- Chạy trong một giao dịch để không xuất hiện trạng thái nửa chừng.
BEGIN;

UPDATE so_dien_thoai_khach
SET la_mac_dinh = FALSE
WHERE khach_hang_id = 103
  AND la_mac_dinh = TRUE;

UPDATE so_dien_thoai_khach
SET la_mac_dinh = TRUE
WHERE khach_hang_id = 103
  AND so_dien_thoai = '0900000004';

COMMIT;
```

Đoạn trên minh họa trình tự cập nhật **trong một giao dịch**. Với nhiều giao dịch đồng thời đổi số mặc định, cần điều phối phù hợp, ví dụ khóa hàng khách, xử lý xung đột `UNIQUE` và thử lại giao dịch; chỉ đặt `BEGIN/COMMIT` không loại bỏ mọi cuộc đua thao tác. Ứng dụng cũng phải kiểm tra rằng `UPDATE` thứ hai thực sự tìm thấy số cần chọn.

## 4. Tách nhóm lặp có nhiều thuộc tính: các dòng đơn hàng

Một nhóm lặp có thể chứa một **bộ trường**. Ví dụ bảng đơn hàng thiết kế theo kiểu:

| don_id | ngay_dat | san_pham_1 | so_luong_1 | don_gia_1 | san_pham_2 | so_luong_2 | don_gia_2 |
| ---: | --- | --- | ---: | ---: | --- | ---: | ---: |
| 5001 | 2026-12-01 | SP01 | 2 | 120000 | SP02 | 1 | 75000 |

Nếu đơn có 3, 10 hay 100 sản phẩm, thiết kế này không mở rộng một cách tự nhiên. Nguy cơ còn nằm ở việc **trộn dữ liệu cấp đơn** (ngày đặt) với **dữ liệu cấp dòng hàng** (sản phẩm, số lượng, đơn giá).

Thiết kế quan hệ phù hợp hơn:

```mermaid
erDiagram
    DON_HANG ||--o{ DONG_DON_HANG : "gom"
    DON_HANG {
      bigint id PK
      date ngay_dat
      text trang_thai
    }
    DONG_DON_HANG {
      bigint don_hang_id PK,FK
      integer stt_dong PK
      text ma_san_pham
      integer so_luong
      numeric don_gia_da_chot
    }
```

```sql
CREATE TABLE don_hang (
    id BIGINT PRIMARY KEY,
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'nhap'
        CHECK (trang_thai IN ('nhap', 'xac_nhan', 'huy'))
);

CREATE TABLE dong_don_hang (
    don_hang_id BIGINT NOT NULL
        REFERENCES don_hang(id) ON DELETE CASCADE,
    stt_dong INTEGER NOT NULL CHECK (stt_dong > 0),
    ma_san_pham VARCHAR(30) NOT NULL,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_da_chot NUMERIC(14, 2) NOT NULL
        CHECK (don_gia_da_chot >= 0),
    PRIMARY KEY (don_hang_id, stt_dong)
);
```

Mỗi dòng chứa **đủ các thuộc tính đi cùng nhau của một lần xuất hiện**: sản phẩm, số lượng, đơn giá chốt. Không cần bổ sung cột `san_pham_4` hay `so_luong_4` khi đơn tăng số dòng.

### 4.1. Định danh dòng hàng: vì sao dùng khóa ghép?

Trong ví dụ, `(don_hang_id, stt_dong)` là một khóa ghép:

- `don_hang_id` xác định đơn hàng.
- `stt_dong` phân biệt các dòng **bên trong cùng một đơn**.
- Hai đơn khác nhau có thể cùng có dòng số `1`.

Ví dụ:

```sql
INSERT INTO don_hang (id, ngay_dat)
VALUES (5001, DATE '2026-12-01');

INSERT INTO dong_don_hang
    (don_hang_id, stt_dong, ma_san_pham, so_luong, don_gia_da_chot)
VALUES
    (5001, 1, 'SP01', 2, 120000.00),
    (5001, 2, 'SP02', 1,  75000.00);
```

Một thiết kế khác có thể dùng `dong_id BIGINT` tự sinh làm khóa chính và thêm `UNIQUE (don_hang_id, stt_dong)` để bảo vệ số thứ tự. Cả hai hợp lệ nếu khớp nhu cầu định danh và tham chiếu.

**Không mặc định `UNIQUE (don_hang_id, ma_san_pham)`:** có nghiệp vụ cho phép cùng sản phẩm xuất hiện ở nhiều dòng do khuyến mại, lô hàng, giá chốt hoặc thuế khác nhau. Nếu nghiệp vụ bắt buộc gộp thành một dòng thì mới ràng buộc duy nhất theo cặp đó.

### 4.2. Cần bảo toàn giá trị lịch sử

Giá niêm yết hiện tại của sản phẩm có thể đổi. Nếu dòng đơn phải thể hiện giao dịch **tại thời điểm đặt**, cần giữ `don_gia_da_chot` của dòng, không truy vấn giá mới nhất rồi tính lại lịch sử. Sau này có thể thêm bảng `san_pham` và FK từ `ma_san_pham` đến mã hợp lệ, nhưng FK chỉ kiểm tra sản phẩm có tồn tại; nó không tự chốt giá bán.

**Thành tiền đơn** có thể được tính từ tổng các dòng:

```sql
SELECT dh.id,
       COALESCE(
           SUM(ddh.so_luong * ddh.don_gia_da_chot),
           0::numeric
       ) AS tong_tien
FROM don_hang AS dh
LEFT JOIN dong_don_hang AS ddh ON ddh.don_hang_id = dh.id
WHERE dh.id = 5001
GROUP BY dh.id;
-- 2*120000 + 1*75000 = 315000
```

`LEFT JOIN` cho phép vẫn trả về đơn chưa có dòng; `SUM` trên tập không có giá trị đóng góp trả `NULL` nên `COALESCE` chuyển thành `0`. Việc làm tròn và cách tính thuế/khuyến mại cần được định nghĩa riêng nếu nghiệp vụ có yêu cầu.

**Một lưu ý về tính bắt buộc:** Với FK từ dòng → đơn, mỗi dòng buộc có một đơn; nhưng một đơn **vẫn có thể có 0 dòng**. Nếu chỉ đơn ở trạng thái `xac_nhan` mới bắt buộc có ít nhất một dòng, phải bổ sung quy tắc theo vòng đời và kiểm soát giao dịch; FK thông thường không tự bảo đảm “mỗi đơn phải có dòng”.

## 5. Từ thuộc tính đa trị đến quan hệ nhiều–nhiều

Không phải mọi “danh sách nhiều giá trị” đều chỉ cần bảng phụ chứa một chuỗi. Ví dụ **nhân viên có nhiều kỹ năng**, đồng thời **một kỹ năng thuộc nhiều nhân viên**.

Nếu kỹ năng có mã, tên, mô tả và được dùng để thống kê tuyển dụng, nên xem `KY_NANG` là **một thực thể riêng**, liên kết với nhân viên qua bảng trung gian:

```mermaid
erDiagram
    NHAN_VIEN ||--o{ NHAN_VIEN_KY_NANG : "so_huu"
    KY_NANG ||--o{ NHAN_VIEN_KY_NANG : "duoc_gan"
```

```sql
CREATE TABLE nhan_vien (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE ky_nang (
    id BIGINT PRIMARY KEY,
    ten TEXT NOT NULL UNIQUE
);

CREATE TABLE nhan_vien_ky_nang (
    nhan_vien_id BIGINT NOT NULL
        REFERENCES nhan_vien(id) ON DELETE CASCADE,
    ky_nang_id BIGINT NOT NULL
        REFERENCES ky_nang(id) ON DELETE RESTRICT,
    cap_do INTEGER NOT NULL CHECK (cap_do BETWEEN 1 AND 5),
    ngay_danh_gia DATE,
    PRIMARY KEY (nhan_vien_id, ky_nang_id)
);
```

Lợi ích:

- Tên kỹ năng chỉ cần quản lý một lần trong `ky_nang`; sửa tên không phải cập nhật nhiều chuỗi trong hồ sơ nhân viên.
- Bảng `nhan_vien_ky_nang` diễn đạt **liên kết** và các thuộc tính của liên kết như `cap_do`, `ngay_danh_gia`.
- Khóa chính ghép ngăn **một nhân viên có hai liên kết cùng kỹ năng** trong mô hình hiện tại.
- Hai FK bảo đảm nhân viên và kỹ năng đang được tham chiếu thực sự tồn tại.

Nếu nghiệp vụ yêu cầu lưu **nhiều lần đánh giá cùng kỹ năng theo thời gian**, cặp `(nhan_vien_id, ky_nang_id)` không còn đủ định danh cho mọi lần đánh giá. Khi đó có thể tách bảng lịch sử đánh giá hoặc thêm khóa thời điểm/lần đánh giá phù hợp; không nên xóa lịch sử chỉ để giữ được khóa cũ.

## 6. Chọn khóa và ràng buộc sau khi tách

Khi tạo bảng phụ, không chỉ chuyển dữ liệu về hàng mới rồi coi là xong. Cần quyết định **một hàng con là một đối tượng gì**, **có thể lặp không** và **ai là chủ sở hữu**.

| Trường hợp | Khóa thường cân nhắc | Ràng buộc liên quan |
| --- | --- | --- |
| Các số điện thoại gắn với khách | `id` tự sinh; hoặc `(khach_hang_id, so_dien_thoai)` nếu phù hợp | FK tới khách; `UNIQUE` theo phạm vi trùng được phép; có thể có `loai`, `la_mac_dinh`. |
| Dòng đơn hàng có thứ tự | `(don_hang_id, stt_dong)` hoặc `dong_id` tự sinh | FK tới đơn, `CHECK` số lượng và giá, duy nhất thứ tự trong đơn. |
| Nhân viên – kỹ năng | `(nhan_vien_id, ky_nang_id)` | Hai FK; `CHECK` cấp độ; đổi khóa nếu lưu lịch sử nhiều lần. |
| Hình ảnh sản phẩm | `hinh_anh_id` hoặc `(san_pham_id, stt_hien_thi)` | FK tới sản phẩm; thứ tự hiển thị, URL, loại ảnh, ảnh đại diện. |

### 6.1. Giữ số phần tử trùng nhau có hợp lệ không?

Cần phân biệt:

- Hai lần nhập **trùng do lỗi** (chẳng hạn cùng số điện thoại, cùng loại cho cùng khách): thường nên cấm bằng `UNIQUE` phù hợp.
- Hai lần xuất hiện **hợp lệ và độc lập** (chẳng hạn hai dòng cùng sản phẩm nhưng giá khuyến mại khác): cần giữ cả hai với định danh dòng riêng.

Không dùng `DISTINCT` hoặc `UNIQUE` một cách máy móc trước khi hiểu quy tắc nghiệp vụ; xóa trùng sai có thể làm **mất số lượng, lần xuất hiện hoặc lịch sử**.

### 6.2. Giữ thứ tự khi thứ tự có ý nghĩa

Các quan hệ SQL **không có thứ tự hàng cố định**. Nếu danh sách ảnh phải hiển thị theo vị trí, hoặc dòng đơn cần số thứ tự do người dùng quy định, hãy lưu thuộc tính:

```text
san_pham_id | hinh_anh_id | stt_hien_thi
------------+-------------+--------------
200         | 8001        | 1
200         | 8002        | 2
200         | 8003        | 3
```

Khi đọc, luôn `ORDER BY stt_hien_thi` (thêm khóa phân biệt nếu có khả năng trùng thứ tự). Có thể dùng `UNIQUE (san_pham_id, stt_hien_thi)` nếu hai ảnh của cùng sản phẩm không được có cùng vị trí.

Nếu thứ tự **không có ý nghĩa nghiệp vụ**, đừng tạo số thứ tự chỉ để mô phỏng vị trí trong chuỗi đầu vào.

### 6.3. Các giới hạn về số lượng liên kết

`FOREIGN KEY` và `NOT NULL` bảo đảm **mỗi hàng con có cha**, không bảo đảm **mỗi cha có ít nhất một con**. `UNIQUE` bảo đảm giới hạn **tối đa một** trong phạm vi chỉ định; nó không bảo đảm **tối thiểu một**.

Ví dụ “mỗi khách đang hoạt động phải có ít nhất một số điện thoại đã xác minh” cần quy tắc bổ sung theo trạng thái khách, kiểm tra khi kích hoạt và khi xóa số cuối, xử lý đồng thời bằng giao dịch hoặc cơ chế ràng buộc phù hợp. Cấm hoàn toàn tạo khách chưa có số có thể gây khó cho bước nhập hồ sơ nháp.

## 7. Truy vấn sau khi tách bảng

Tách bảng không có nghĩa dữ liệu trở nên khó sử dụng. SQL cung cấp `JOIN`, `EXISTS` và các phép tổng hợp để tái tạo những góc nhìn mong muốn mà vẫn giữ dữ liệu gốc có cấu trúc.

### 7.1. Tìm khách theo một số điện thoại

```sql
SELECT k.id, k.ho_ten
FROM khach_hang AS k
JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
WHERE s.so_dien_thoai = '0900000004';
```

Truy vấn xác định **một cột số điện thoại** thay vì phải viết điều kiện `dien_thoai_1 = ... OR dien_thoai_2 = ...`. Nếu bảng lớn, cân nhắc chỉ mục trên `so_dien_thoai` khi cần tìm theo số trên toàn bộ khách hàng; ràng buộc `UNIQUE (khach_hang_id, so_dien_thoai)` với thứ tự cột này không nhất thiết tối ưu cho truy vấn chỉ lọc số điện thoại.

### 7.2. Tìm khách chưa có số điện thoại

```sql
SELECT k.id, k.ho_ten
FROM khach_hang AS k
WHERE NOT EXISTS (
    SELECT 1
    FROM so_dien_thoai_khach AS s
    WHERE s.khach_hang_id = k.id
);
```

`NOT EXISTS` diễn đạt trực tiếp “không tồn tại hàng con”, khác với kiểm tra cột chuỗi rỗng hoặc cả ba cột số `NULL` trong cấu trúc cũ.

### 7.3. Đếm số điện thoại mỗi khách

```sql
SELECT k.id,
       k.ho_ten,
       COUNT(s.id) AS so_luong_sdt
FROM khach_hang AS k
LEFT JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
GROUP BY k.id, k.ho_ten
ORDER BY k.id;
```

`LEFT JOIN` giữ cả khách **chưa có số**. Dùng `COUNT(s.id)` để không đếm hàng `NULL` giả do `LEFT JOIN` tạo ra. Ngược lại, `COUNT(*)` trong truy vấn này có thể cho `1` ngay cả khi khách không có số điện thoại.

### 7.4. Khi cần trả lại một danh sách để hiển thị

Tại tầng giao diện hoặc API, có thể tổng hợp các hàng con thành một mảng/danh sách sau khi truy vấn:

```sql
-- PostgreSQL: danh sách số theo thứ tự ID hàng số, NULL khi khách không có số.
SELECT k.id,
       k.ho_ten,
       ARRAY_AGG(s.so_dien_thoai ORDER BY s.id)
           FILTER (WHERE s.id IS NOT NULL) AS cac_so
FROM khach_hang AS k
LEFT JOIN so_dien_thoai_khach AS s
  ON s.khach_hang_id = k.id
GROUP BY k.id, k.ho_ten
ORDER BY k.id;
```

**Tách khi lưu, tổng hợp khi đọc** là một lựa chọn hợp lý khi các phần tử cần quản lý độc lập nhưng giao diện muốn hiển thị danh sách. `ORDER BY s.id` trong ví dụ chỉ tạo thứ tự ổn định theo ID; nếu cần thứ tự ưu tiên nghiệp vụ, phải có trường thứ tự tương ứng.

### 7.5. Tránh nhân số hàng ngoài ý muốn khi JOIN nhiều bảng con

Giả sử một khách có **2 số điện thoại** và **3 địa chỉ**. Nếu `JOIN` trực tiếp cả hai bảng con vào một truy vấn:

```text
khach_hang (1 hàng)
  × so_dien_thoai (2 hàng)
  × dia_chi (3 hàng)
  = 6 hàng kết quả ghép
```

Những phép đếm/tổng hợp thiếu kiểm soát có thể bị nhân số lần. Muốn tính số điện thoại và số địa chỉ, cách rõ ràng là **tổng hợp riêng từng bảng con rồi kết hợp kết quả**. Ví dụ minh họa trên sơ đồ giả định có `dia_chi(khach_hang_id, id)`:

```sql
WITH dem_sdt AS (
    SELECT khach_hang_id, COUNT(*) AS so_sdt
    FROM so_dien_thoai_khach
    GROUP BY khach_hang_id
),
dem_dia_chi AS (
    SELECT khach_hang_id, COUNT(*) AS so_dia_chi
    FROM dia_chi
    GROUP BY khach_hang_id
)
SELECT k.id,
       COALESCE(s.so_sdt, 0) AS so_sdt,
       COALESCE(d.so_dia_chi, 0) AS so_dia_chi
FROM khach_hang AS k
LEFT JOIN dem_sdt AS s ON s.khach_hang_id = k.id
LEFT JOIN dem_dia_chi AS d ON d.khach_hang_id = k.id;
```

Đoạn này là ví dụ **mẫu truy vấn**: bảng `dia_chi` không được tạo trong các lệnh DDL phía trên. Bài học ở đây là hiểu **lực lượng hàng** khi kết hợp nhiều quan hệ một–nhiều.

## 8. Chuyển dữ liệu cũ sang bảng phụ an toàn

Tách bảng trong hệ thống đã có dữ liệu cần một kế hoạch **di trú (migration)**, không chỉ tạo bảng mới. Phải bảo toàn quan hệ cha–con, xử lý giá trị thiếu/trùng và kiểm tra lại số lượng dữ liệu.

### 8.1. Ví dụ từ chuỗi điện thoại phân tách bằng dấu phẩy

Giả sử bảng cũ có cấu trúc:

```sql
-- Dữ liệu nguồn giả định, chỉ để minh họa cách chuyển đổi.
CREATE TABLE khach_hang_legacy (
    id BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL,
    ds_dien_thoai TEXT
);

INSERT INTO khach_hang_legacy (id, ho_ten, ds_dien_thoai)
VALUES
    (201, 'Nguyễn An',  '0900000001, 0283000001'),
    (202, 'Trần Bình', '0900000002'),
    (203, 'Lê Chi',    NULL);
```

Ví dụ sau giả định các bảng đích `khach_hang` và `so_dien_thoai_khach` **đã được tạo ở mục 3**, và các ID `201..203` chưa tồn tại ở đích:

```sql
BEGIN;

INSERT INTO khach_hang (id, ho_ten)
SELECT id, ho_ten
FROM khach_hang_legacy;

WITH tach_so AS (
    SELECT c.id AS khach_hang_id,
           btrim(x.so) AS so_dien_thoai
    FROM khach_hang_legacy AS c
    CROSS JOIN LATERAL
        regexp_split_to_table(COALESCE(c.ds_dien_thoai, ''), ',')
        AS x(so)
)
INSERT INTO so_dien_thoai_khach (khach_hang_id, so_dien_thoai)
SELECT DISTINCT khach_hang_id, so_dien_thoai
FROM tach_so
WHERE so_dien_thoai <> '';

COMMIT;
```

Ý nghĩa:

- Di chuyển **khách trước, số điện thoại sau** để FK có thể kiểm tra đích tham chiếu.
- `regexp_split_to_table` của PostgreSQL tách chuỗi nguồn theo **dấu phẩy**; `btrim` bỏ khoảng trắng đầu/cuối; `COALESCE` xử lý giá trị `NULL`.
- `SELECT DISTINCT` ở đây **chủ động loại chuỗi số trùng hệt nhau trên cùng một khách**, dựa trên giả định nghiệp vụ rằng một khách không cần lưu cùng số hai lần. Nếu dữ liệu lịch sử cần giữ từng lần xuất hiện, **không được dùng `DISTINCT`** và phải thay mô hình khóa/định danh phù hợp.
- Ràng buộc khóa ngoại, `CHECK` và `UNIQUE` của bảng đích giúp phát hiện một số vấn đề khi chuyển.

**Giới hạn quan trọng:** Cách tách bằng dấu phẩy chỉ phù hợp nếu đã biết dữ liệu nguồn có **quy ước phân cách đơn giản** và dấu phẩy không thuộc giá trị cần lưu. Nó không phải bộ đọc CSV tổng quát có hỗ trợ dấu nháy/escape; cũng chưa xử lý định dạng số khác nhau, mã vùng, số máy lẻ và xác minh số. Với dữ liệu lộn xộn, cần làm sạch có quy tắc và ghi log bản ghi lỗi trước khi nạp.

### 8.2. Kiểm chứng và đối soát

Sau khi di trú, hãy kiểm tra:

1. **Tính đầy đủ của bảng cha:** số khách được chuyển so với nguồn, phân biệt khách mới cũ nếu chạy nhiều lần.
2. **Tính đầy đủ của các hàng con:** kiểm tra số điện thoại kỳ vọng sau khi loại trùng theo đúng chính sách.
3. **Khóa ngoại:** không có hàng con mồ côi.
4. **Chuẩn hóa:** các giá trị được lưu có dạng số hợp lệ theo quy tắc doanh nghiệp.
5. **Truy vấn ứng dụng:** giao diện đọc từ bảng mới, không vô tình chỉ lấy một số hoặc nhân đôi khách.

Ví dụ tìm khách nguồn có danh sách số khác rỗng nhưng chưa có hàng con:

```sql
SELECT c.id, c.ds_dien_thoai
FROM khach_hang_legacy AS c
WHERE NULLIF(btrim(COALESCE(c.ds_dien_thoai, '')), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM so_dien_thoai_khach AS s
      WHERE s.khach_hang_id = c.id
  );
```

Truy vấn này chỉ phát hiện **một lớp bất thường**, không chứng minh đủ số lượng điện thoại cho từng khách; có thể còn những giá trị bị bỏ qua, chuẩn hóa sai hoặc bị gộp. Đối soát tổng số và theo từng khách vẫn cần thiết.

### 8.3. Chuyển hệ thống đang hoạt động

Với dữ liệu nhỏ và có thể tạm dừng ghi, một giao dịch di trú có thể đủ. Với bảng lớn và ứng dụng hoạt động liên tục, thường cần kế hoạch từng bước:

1. Tạo bảng mới và các ràng buộc/index thích hợp.
2. Nạp dữ liệu cũ theo lô, có khả năng chạy lại an toàn.
3. Đồng bộ **những thay đổi phát sinh trong thời gian nạp** bằng quy trình hai chiều/dual-write, CDC hoặc cơ chế được thiết kế và thử nghiệm.
4. Đối soát theo số lượng, giá trị và truy vấn nghiệp vụ.
5. Chuyển ứng dụng sang đọc/ghi schema mới, giám sát lỗi, giữ phương án quay lui.
6. Chỉ loại bỏ cột cũ khi đã xác nhận không còn thành phần phụ thuộc và đáp ứng yêu cầu lưu trữ dữ liệu.

Nếu cập nhật hai bảng trong cùng một thao tác nghiệp vụ, dùng **giao dịch** để tránh trạng thái chỉ cập nhật cha hoặc chỉ cập nhật con. Khi có nhiều dịch vụ cùng ghi, phải định nghĩa rõ nguồn dữ liệu chuẩn và cách xử lý xung đột; chỉ dựa vào `FOREIGN KEY` không giải quyết mọi bài toán đồng bộ.

## 9. Ưu điểm và đánh đổi sau khi tách

| Khía cạnh | Cột lặp/chuỗi danh sách | Bảng phụ với hàng riêng |
| --- | --- | --- |
| **Số lượng phần tử** | Bị giới hạn bởi số cột, hoặc phải parse chuỗi. | Thêm hàng mà không đổi schema. |
| **Tìm một phần tử** | Nhiều điều kiện trên cột hoặc tìm chuỗi dễ sai. | Dùng `WHERE` và chỉ mục trên trường phần tử. |
| **Ràng buộc từng phần tử** | Khó áp `UNIQUE`/`CHECK`/FK riêng. | Dễ định nghĩa khóa và ràng buộc trên các hàng con. |
| **Thuộc tính của từng phần tử** | Phải tạo nhiều nhóm cột lặp. | Thêm cột thuộc tính vào bảng con. |
| **Tránh dữ liệu trùng** | Phức tạp khi so sánh giữa các vị trí. | `UNIQUE` theo đúng phạm vi nghiệp vụ. |
| **Cập nhật một phần tử** | Có thể phải sửa lại toàn chuỗi hoặc chọn đúng vị trí cột. | `UPDATE`/`DELETE` theo khóa của hàng con. |
| **Số bảng và JOIN** | Ít bảng hơn ở biểu mẫu đơn giản. | Nhiều bảng hơn, cần `JOIN` và quản lý vòng đời. |
| **Kết quả danh sách cho API** | Có thể đang có sẵn một chuỗi. | Cần gom các hàng khi trả về danh sách. |
| **Vận hành dữ liệu** | Khó thay đổi mô hình, dễ lệch ràng buộc. | Rõ quyền sở hữu và toàn vẹn hơn; cần chỉ mục và transaction hợp lý. |

**Không phải cứ tách là truy vấn nhanh hơn.** JOIN, số lượng hàng, chỉ mục và thống kê DBMS ảnh hưởng chi phí thực thi. Nhưng bảng phụ cho phép mô hình hóa dữ liệu nhất quán, tạo nền cho bộ tối ưu và ràng buộc làm việc hiệu quả theo các truy vấn cần thiết.

### 9.1. Chỉ mục và hiệu năng

Ở PostgreSQL, khai báo FK **không tự tạo chỉ mục ở phía bảng con**. Các truy vấn thường thấy là lấy danh sách số theo khách hoặc tìm khách theo một số:

```sql
-- UNIQUE (khach_hang_id, so_dien_thoai) ở mục 3 đã tạo
-- chỉ mục phù hợp với tìm kiếm theo khach_hang_id.

-- Nếu tra cứu toàn hệ thống theo số là thao tác phổ biến:
CREATE INDEX idx_so_dien_thoai_tim_kiem
ON so_dien_thoai_khach (so_dien_thoai);
```

Chỉ mục tăng chi phí lưu trữ và ghi; không thêm mọi chỉ mục có thể nghĩ ra. Hãy dựa vào truy vấn thực tế, độ chọn lọc và kế hoạch thực thi. Với bảng trung gian có khóa ghép, thứ tự cột trong chỉ mục cũng ảnh hưởng việc tận dụng cho chiều truy vấn ngược.

## 10. Khi nào không nhất thiết tách thành bảng phụ?

Việc tách chủ yếu cần thiết khi từng phần tử **có ý nghĩa như đơn vị dữ liệu riêng**. Trong những tình huống khác, các kiểu mảng hoặc JSON vẫn có thể là lựa chọn hợp lý nếu DBMS hỗ trợ:

- Dữ liệu mô tả linh hoạt, ít khi lọc hay cập nhật riêng từng phần tử.
- Một giá trị có cấu trúc được ứng dụng đọc/ghi như **một khối**, và không có yêu cầu khóa ngoại tới từng phần tử.
- Bản ghi sự kiện/nhật ký bất biến, cần giữ nguyên payload nguồn để phục vụ tra cứu hoặc phân tích sau này.
- Các cấu trúc nhỏ không cần truy vấn quan hệ phong phú và đã có cách kiểm tra schema, độ lớn và định dạng thích hợp.

Ví dụ, một trường JSON chứa cấu hình giao diện có thể hợp lý nếu toàn bộ cấu hình được cập nhật theo phiên bản, không cần tham chiếu chéo từng khóa con. Nhưng với `ds_ma_khoa_hoc` lưu mã các khóa học người dùng đăng ký, việc lưu mảng ID có thể làm khó **FK, chống trùng, thuộc tính của lần đăng ký, tìm kiếm và phân quyền**; bảng `dang_ky` sẽ có lợi thế rõ ràng.

| Câu hỏi quyết định | Nghiêng về bảng phụ | Có thể cân nhắc mảng/JSON |
| --- | --- | --- |
| Cần định danh, sửa/xóa từng phần tử? | Có. | Hiếm khi. |
| Cần FK đến bảng khác cho từng phần tử? | Có. | Không. |
| Cần kiểm tra duy nhất từng phần tử? | Có. | Không hoặc tự kiểm tra được có căn cứ. |
| Có thuộc tính riêng như trạng thái, ngày tạo? | Có. | Thường không. |
| Thường lọc, JOIN, tổng hợp theo phần tử? | Có. | Ít khi; chủ yếu đọc cả khối. |
| Dữ liệu mang tính payload sự kiện độc lập? | Có thể nhưng không bắt buộc. | Có thể phù hợp. |

**Không đồng nhất “có JSON” với “không chuẩn hóa” trong mọi hoàn cảnh.** Quyết định đúng dựa trên ngữ nghĩa miền, mẫu truy vấn, yêu cầu tính toàn vẹn và các khả năng thực tế của hệ quản trị.

## 11. Những sai lầm thường gặp

**Sai lầm 1: “Có tối đa ba điện thoại nên cứ tạo ba cột.”**  
Nếu giới hạn ba số là quy tắc chắc chắn và mỗi vị trí mang vai trò riêng, ba cột có thể phù hợp với một mô hình chuyên biệt. Nhưng nếu ba vị trí chỉ là “số thứ nhất/thứ hai/thứ ba” của cùng một tập thay đổi, đó thường là nhóm lặp và bảng phụ dễ mở rộng hơn.

**Sai lầm 2: “Tách ra rồi, không cần ràng buộc.”**  
Không đúng. FK, `NOT NULL`, `UNIQUE`, `CHECK`, khóa chính và quy tắc xóa/cập nhật cần được xác định theo nghiệp vụ. Nếu không, bảng phụ vẫn có thể chứa dữ liệu mồ côi hoặc trùng sai.

**Sai lầm 3: “Tất cả hàng trùng đều phải xóa.”**  
Không đúng. Lặp số điện thoại do nhập sai khác với hai dòng giao dịch độc lập cùng sản phẩm. Cần biết đơn vị dữ liệu và tiêu chí duy nhất trước khi loại trùng.

**Sai lầm 4: “Có FK con → cha nghĩa là cha phải có ít nhất một con.”**  
Không. FK bảo đảm mỗi hàng con trỏ về cha hợp lệ; cha có thể chưa có hàng con. Điều kiện tối thiểu phía cha cần logic riêng.

**Sai lầm 5: “Sau khi chuyển sang hàng con, kết quả tự giữ thứ tự ban đầu.”**  
Không. SQL không bảo đảm thứ tự nếu thiếu `ORDER BY`. Nếu cần vị trí, hãy lưu cột vị trí có ý nghĩa.

**Sai lầm 6: “Cứ JOIN nhiều bảng con rồi COUNT là đúng.”**  
Không. JOIN hai quan hệ một–nhiều có thể nhân số hàng kết quả. Tổng hợp riêng từng bảng hoặc kiểm soát mức độ ghép.

**Sai lầm 7: “Bảng phụ luôn nhanh hơn JSON hoặc mảng.”**  
Không. Mô hình quan hệ tốt giúp toàn vẹn và truy vấn đa chiều, nhưng hiệu năng phụ thuộc workload, dung lượng, chỉ mục, cách thực thi và chi phí cập nhật.

**Sai lầm 8: “Chỉ cần chạy một lệnh chuyển dữ liệu là xong.”**  
Không. Phải xác minh số lượng, tính nhất quán, cách xử lý giá trị bẩn, cập nhật trong lúc chuyển, truy vấn ứng dụng và phương án quay lui.

## 12. Bài tập áp dụng

**Bài 1 — Nhận diện nhóm lặp.** Một bảng `NHAN_VIEN(id, ten, ky_nang_1, ky_nang_2, ky_nang_3)` có vấn đề gì nếu mỗi người có số kỹ năng không giới hạn?

*Gợi ý:* Cột thay đổi theo số kỹ năng; khó truy vấn, cập nhật và bảo đảm không trùng. Tạo `KY_NANG` và `NHAN_VIEN_KY_NANG` nếu kỹ năng là một danh mục dùng chung.

**Bài 2 — Chọn khóa.** Bảng `DONG_DON_HANG(don_id, stt_dong, ma_sp, so_luong)` cho phép một mã sản phẩm xuất hiện hai lần trong đơn. Nên dùng `(don_id, ma_sp)` làm khóa chính không?

*Gợi ý:* Không, vì hai dòng hợp lệ có thể trùng cặp đó. `(don_id, stt_dong)` hoặc ID dòng riêng là phương án phù hợp hơn.

**Bài 3 — Quy tắc tối thiểu.** Mỗi đơn đã xác nhận phải có ít nhất một dòng. `dong_don_hang.don_id NOT NULL REFERENCES don_hang(id)` có đủ không?

*Gợi ý:* Chưa. Cần kiểm tra khi xác nhận và khi xóa/chuyển dòng cuối bằng cơ chế giao dịch/ràng buộc nghiệp vụ phù hợp.

**Bài 4 — Bản ghi thiếu.** Một khách có thể không cung cấp điện thoại. Trong thiết kế bảng phụ, nên lưu một hàng `so_dien_thoai = NULL` hay không tạo hàng số điện thoại?

*Gợi ý:* Thường **không tạo hàng con** để biểu diễn chưa có số. Chỉ tạo hàng khi có một giá trị số hợp lệ; điều này đơn giản hóa `NOT NULL` và `UNIQUE`.

**Bài 5 — Thứ tự.** Một sản phẩm có năm ảnh và người dùng có thể kéo thả sắp xếp. Cần bổ sung gì ở bảng ảnh?

*Gợi ý:* Cột thứ tự hiển thị theo phạm vi sản phẩm, ràng buộc duy nhất/kiểm soát xung đột thích hợp và truy vấn `ORDER BY`.

**Bài 6 — JOIN bị nhân hàng.** Một khách có 2 điện thoại và 4 địa chỉ; `JOIN` cả hai bảng con theo khách có thể tạo bao nhiêu hàng cho khách đó?

*Gợi ý:* Có thể tạo `2 × 4 = 8` hàng. Cần tổng hợp riêng nếu muốn đếm hai tập con hoặc tránh nhân giá trị khi tính tổng.

**Bài 7 — Di trú.** Dữ liệu số điện thoại cũ chứa `0900 000 001` và `+84900000001`, đều chỉ cùng một số theo quy tắc nghiệp vụ. `SELECT DISTINCT` trên chuỗi gốc có loại được trùng không?

*Gợi ý:* Không. Cần chuẩn hóa có quy tắc và kiểm tra dữ liệu trước khi quyết định tính duy nhất.

## Tổng kết

**Thuộc tính đa trị** là đặc trưng có nhiều giá trị trên một thực thể; **nhóm lặp** là cách đặt nhiều lần xuất hiện của cùng trường hoặc bộ trường vào một hàng. Khi từng phần tử cần được định danh, kiểm tra, truy vấn hay thay đổi độc lập, mô hình **bảng cha – bảng con** hoặc **bảng liên kết** giúp dữ liệu có cấu trúc rõ ràng và mở rộng bằng **hàng thay vì cột**.

Thiết kế tốt cần đi xa hơn thao tác tách dữ liệu: xác định **khóa của hàng con, khóa ngoại, ràng buộc duy nhất, số lượng liên kết, thứ tự có ý nghĩa, chính sách xóa và giá trị lịch sử**. Sau đó mới viết SQL, kiểm thử truy vấn, xử lý giao dịch và lập kế hoạch di trú. Mục tiêu không chỉ là đạt một dạng chuẩn trên giấy, mà là tạo ra cơ sở dữ liệu **dễ hiểu, toàn vẹn, truy vấn được và vận hành bền vững**.
