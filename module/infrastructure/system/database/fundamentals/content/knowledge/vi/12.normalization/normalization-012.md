# Thực hành chuẩn hóa bảng đơn hàng từng bước và kiểm tra dữ liệu sau phân rã

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Nhận diện **nhóm lặp**, **phụ thuộc hàm vào một phần khóa**, **phụ thuộc bắc cầu** và các bất thường trong một bảng đơn hàng ban đầu.
2. Phân tích **khóa ứng viên** và **phụ thuộc hàm (FD)**, rồi chuyển bảng từ cấu trúc chưa phù hợp sang **1NF → 2NF → 3NF** theo từng bước có lý do.
3. Thiết kế các bảng `KHACH_HANG`, `SAN_PHAM`, `DON_HANG`, `DONG_DON_HANG` cùng khóa chính, khóa ngoại và ràng buộc miền giá trị.
4. Viết SQL PostgreSQL để **nạp dữ liệu nguồn, chuyển dữ liệu, tái tạo góc nhìn đơn hàng** và phát hiện dữ liệu mâu thuẫn.
5. **Đối soát sau phân rã** bằng số bản ghi, tập khóa, phép so sánh dữ liệu và tổng tiền; hiểu giới hạn của từng cách kiểm tra.
6. Giải thích tại sao **giá bán đã chốt**, lịch sử giao dịch, tính toàn vẹn tham chiếu và giao dịch khi di trú phải được thiết kế riêng, dù lược đồ đã đạt dạng chuẩn.

Bài thuộc chương **Chuẩn hóa dữ liệu** của module `DATABASE_FUNDAMENTALS`. Đây là bài thực hành kết nối mô hình thực thể, mô hình quan hệ, SQL cơ bản, khóa, ràng buộc toàn vẹn và nguyên tắc vận hành dữ liệu. Toàn bộ ví dụ sử dụng **PostgreSQL**; các sản phẩm DBMS khác có thể dùng cú pháp hoặc cơ chế di trú khác.

## 1. Bối cảnh và phạm vi nghiệp vụ

Một cửa hàng đang lưu thông tin khách hàng, đơn hàng, sản phẩm và các dòng hàng trong một bảng tính. Hệ thống cần đáp ứng:

- Một **khách hàng** có thể đặt nhiều đơn; mỗi đơn thuộc **đúng một** khách.
- Mỗi **đơn hàng** chứa nhiều dòng; mỗi dòng có số thứ tự riêng trong đơn.
- Mỗi **dòng đơn** ghi một sản phẩm, số lượng và **đơn giá đã chốt lúc đặt**.
- Một **sản phẩm** có tên và giá niêm yết hiện hành. Giá niêm yết **không nhất thiết bằng** giá đã chốt ở từng dòng.
- Mã khách `ma_khach`, mã sản phẩm `ma_sp` và mã đơn `ma_don` được nghiệp vụ cấp **duy nhất**, không bị tái sử dụng cho đối tượng khác.
- Trong một đơn, `stt_dong` là duy nhất, nhưng hai đơn khác nhau đều có thể có dòng số `1`.

**Giả định đơn giản hóa để thực hành:** Mã khách xác định tên khách **hiện hành**; mã sản phẩm xác định tên và giá niêm yết **hiện hành**; một dòng đơn xác định số lượng, mã sản phẩm và giá bán chốt. Chưa xét phiên bản tên, nhiều mức thuế, nhiều tiền tệ, đổi trả, chiết khấu phức tạp hoặc đơn hàng bị tách giao vận. Những trường hợp đó sẽ được bàn riêng ở phần thiết kế mở rộng.

### 1.1. Dữ liệu chưa phù hợp: một đơn, nhiều cột lặp

Một bảng cũ có thể được tổ chức như sau:

```text
ma_don | ma_khach | ten_khach | ngay_dat
       | ma_sp_1 | ten_sp_1 | so_luong_1 | don_gia_1
       | ma_sp_2 | ten_sp_2 | so_luong_2 | don_gia_2
       | ma_sp_3 | ten_sp_3 | so_luong_3 | don_gia_3
```

Đây là một dạng **nhóm lặp**: các nhóm `*_1`, `*_2`, `*_3` cùng mô tả “dòng hàng”, chỉ khác vị trí.

Hệ quả:

- Đơn có bốn sản phẩm sẽ đòi thêm cột mới hoặc tạo phương án lưu đặc biệt.
- Các cột dòng thứ hai, thứ ba thường bị bỏ trống nếu đơn chỉ có một dòng.
- Truy vấn theo mã sản phẩm phải tìm trên nhiều cột.
- Ràng buộc số lượng dương, giá không âm và mã sản phẩm hợp lệ phải lặp theo từng nhóm cột.

Đối với mô hình quan hệ trong bài này, ta cần **một hàng cho mỗi lần xuất hiện của dòng hàng** thay vì một bộ cột mới cho mỗi lần xuất hiện. Đây là bước tổ chức dữ liệu để tiếp tục phân tích các dạng chuẩn.

## 2. Bước 1 — Đưa nhóm lặp về cấu trúc 1NF để phân tích

Thay vì cột `ma_sp_1`, `ma_sp_2`, mỗi dòng hàng trở thành một hàng dữ liệu có mã đơn và số thứ tự dòng:

```text
DON_HANG_PHANG(
    ma_don,
    stt_dong,
    ngay_dat,
    ma_khach,
    ten_khach,
    ma_sp,
    ten_sp,
    gia_niem_yet,
    so_luong,
    don_gia_chot
)
```

Từ “**phẳng**” nhấn mạnh một hàng đại diện cho một dòng đơn hàng. Trong cách tiếp cận quan hệ truyền thống, các thuộc tính được quản lý theo các miền giá trị riêng và không còn nhóm cột lặp cần xử lý như danh sách. Vì vậy đây là cấu trúc thích hợp để phân tích **dạng chuẩn thứ nhất (1NF)** và các phụ thuộc hàm tiếp theo.

| ma_don | stt_dong | ngay_dat | ma_khach | ten_khach | ma_sp | ten_sp | gia_niem_yet | so_luong | don_gia_chot |
| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | ---: |
| D1001 | 1 | 2026-12-01 | K01 | Nguyễn An | P01 | Bàn phím | 500000 | 2 | 450000 |
| D1001 | 2 | 2026-12-01 | K01 | Nguyễn An | P02 | Chuột | 300000 | 1 | 280000 |
| D1002 | 1 | 2026-12-02 | K02 | Trần Bình | P01 | Bàn phím | 500000 | 1 | 475000 |
| D1003 | 1 | 2026-12-03 | K01 | Nguyễn An | P02 | Chuột | 300000 | 3 | 270000 |
| D1003 | 2 | 2026-12-03 | K01 | Nguyễn An | P03 | Bàn di chuột | 100000 | 2 | 90000 |
| D1004 | 1 | 2026-12-04 | K03 | Lê Chi | P03 | Bàn di chuột | 100000 | 1 | 95000 |

**Kết quả kỳ vọng của bộ dữ liệu mẫu:** 6 dòng đơn, 4 đơn hàng, 3 khách hàng và 3 sản phẩm.

> Bảng trên không có nhóm cột `ma_sp_1`/`ma_sp_2` và mỗi ô được dùng như một giá trị theo miền đã định nghĩa. Nhưng thông tin tên khách, tên sản phẩm và giá niêm yết vẫn bị **lặp theo các dòng**. 1NF **không đồng nghĩa** mọi kiểu dư thừa đều biến mất.

### 2.1. Tạo bảng nguồn phục vụ bài thực hành

Để nhìn rõ việc di trú, bảng staging sau **chưa áp** khóa chính, khóa ngoại hoặc các ràng buộc chặt chẽ lên mọi cột. Nó đại diện cho dữ liệu nguồn cần được kiểm chứng trước khi chuyển vào lược đồ đích.

```sql
-- PostgreSQL. Chạy trên một database thử nghiệm, theo thứ tự trong bài.
CREATE TABLE don_hang_phang (
    ma_don VARCHAR(20),
    stt_dong INTEGER,
    ngay_dat DATE,
    ma_khach VARCHAR(20),
    ten_khach TEXT,
    ma_sp VARCHAR(20),
    ten_sp TEXT,
    gia_niem_yet NUMERIC(12, 2),
    so_luong INTEGER,
    don_gia_chot NUMERIC(12, 2)
);

INSERT INTO don_hang_phang (
    ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
    ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
)
VALUES
    ('D1001', 1, DATE '2026-12-01', 'K01', 'Nguyễn An',
     'P01', 'Bàn phím', 500000.00, 2, 450000.00),
    ('D1001', 2, DATE '2026-12-01', 'K01', 'Nguyễn An',
     'P02', 'Chuột', 300000.00, 1, 280000.00),
    ('D1002', 1, DATE '2026-12-02', 'K02', 'Trần Bình',
     'P01', 'Bàn phím', 500000.00, 1, 475000.00),
    ('D1003', 1, DATE '2026-12-03', 'K01', 'Nguyễn An',
     'P02', 'Chuột', 300000.00, 3, 270000.00),
    ('D1003', 2, DATE '2026-12-03', 'K01', 'Nguyễn An',
     'P03', 'Bàn di chuột', 100000.00, 2, 90000.00),
    ('D1004', 1, DATE '2026-12-04', 'K03', 'Lê Chi',
     'P03', 'Bàn di chuột', 100000.00, 1, 95000.00);
```

### 2.2. Đếm hàng và tính tổng tiền nguồn trước khi biến đổi

```sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT ma_don) AS so_don,
    COUNT(DISTINCT ma_khach) AS so_khach,
    COUNT(DISTINCT ma_sp) AS so_san_pham,
    SUM(so_luong * don_gia_chot) AS tong_tien_nguon
FROM don_hang_phang;
```

Với 6 dòng mẫu, kết quả kỳ vọng:

| so_dong | so_don | so_khach | so_san_pham | tong_tien_nguon |
| ---: | ---: | ---: | ---: | ---: |
| 6 | 4 | 3 | 3 | 2740000.00 |

Các tổng tiền theo từng đơn:

| Đơn | Công thức | Tổng tiền |
| --- | --- | ---: |
| D1001 | `2 × 450000 + 1 × 280000` | 1180000 |
| D1002 | `1 × 475000` | 475000 |
| D1003 | `3 × 270000 + 2 × 90000` | 990000 |
| D1004 | `1 × 95000` | 95000 |
| **Tổng** | | **2740000** |

**Ý nghĩa của đường cơ sở:** Khi phân rã, ta cần chứng minh dữ liệu nguồn được bảo toàn theo các quy tắc đã chọn. Nếu số dòng giảm hoặc tổng tiền đổi mà không có quyết định nghiệp vụ được ghi nhận, đó là tín hiệu có lỗi di trú.

## 3. Bước 2 — Xác định khóa ứng viên và phụ thuộc hàm

Ta chưa nên tách bảng theo cảm tính. Hãy bắt đầu bằng **ý nghĩa và ràng buộc của thuộc tính**.

### 3.1. Khóa của mỗi dòng

Trong mỗi đơn, `stt_dong` là duy nhất. Nhưng dòng số `1` xuất hiện ở nhiều đơn khác nhau; mã đơn cũng lặp nếu đơn có nhiều sản phẩm. Vì thế:

\[
K = \{\text{ma\_don},\ \text{stt\_dong}\}
\]

là **khóa ứng viên ghép** của `DON_HANG_PHANG` theo các giả định. Không thể bỏ `ma_don` hoặc `stt_dong` mà vẫn bảo đảm duy nhất.

**Lưu ý:** Đây là điều kiện **nghiệp vụ dự kiến** trước khi áp ràng buộc SQL. Bảng staging được tạo để kiểm tra dữ liệu nguồn, nên hiện tại nó chưa có `PRIMARY KEY` thực thi điều kiện đó.

### 3.2. Các phụ thuộc hàm (FD)

Ta xác định:

```text
(ma_don, stt_dong) -> ma_sp, so_luong, don_gia_chot
ma_don             -> ngay_dat, ma_khach
ma_khach           -> ten_khach
ma_sp              -> ten_sp, gia_niem_yet
```

Đọc theo nghiệp vụ:

- **Một mã đơn** có đúng một ngày đặt và một khách đặt: `ma_don → ngay_dat, ma_khach`.
- **Một mã khách** chỉ định thông tin tên khách hiện hành trong phạm vi ví dụ: `ma_khach → ten_khach`.
- **Một mã sản phẩm** xác định tên và giá niêm yết hiện hành: `ma_sp → ten_sp, gia_niem_yet`.
- **Một cặp (mã đơn, dòng số)** xác định sản phẩm, số lượng và **giá thực tế đã chốt cho chính dòng đó**.

```mermaid
flowchart LR
    K["(ma_don, stt_dong)<br/>khóa của dòng"] --> SP["ma_sp"]
    K --> SL["so_luong"]
    K --> GC["don_gia_chot"]
    MD["ma_don"] --> NGAY["ngay_dat"]
    MD --> KH["ma_khach"]
    KH --> TENKH["ten_khach"]
    SP --> TENSP["ten_sp"]
    SP --> GNY["gia_niem_yet"]
    MD -.-> K
```

**Điểm trọng yếu:** `don_gia_chot` **không phụ thuộc chỉ vào `ma_sp`**. Một sản phẩm P01 xuất hiện ở D1001 với giá chốt 450000 nhưng ở D1002 với giá chốt 475000. Nếu chuyển `don_gia_chot` sang bảng sản phẩm, ta sẽ làm mất lịch sử giá riêng của từng giao dịch.

### 3.3. Nhận diện thuộc tính không nguyên tố

Với giả định `(ma_don, stt_dong)` là **khóa ứng viên duy nhất**, `ma_don` và `stt_dong` là hai thuộc tính **nguyên tố (prime)**. Các trường còn lại là thuộc tính **không nguyên tố (non-prime)**.

Điều kiện 2NF phải được xét đối với **mọi khóa ứng viên thực sự**, không chỉ khóa chính được khai báo. Trong ví dụ này không tự suy thêm khóa ứng viên khác từ sự trùng/khác nhau tình cờ ở 6 hàng mẫu.

## 4. Bước 3 — Phân tích bất thường và đưa bảng về 2NF

**Dạng chuẩn thứ hai (2NF)** yêu cầu quan hệ đã ở 1NF và **mọi thuộc tính không nguyên tố phải phụ thuộc hàm đầy đủ vào mọi khóa ứng viên**.

Trong bảng phẳng:

- `ma_don → ngay_dat, ma_khach`: các thuộc tính này chỉ phụ thuộc **một phần** của khóa ghép `(ma_don, stt_dong)`.
- Do `ma_don → ma_khach → ten_khach`, tên khách cũng xác định được bằng riêng `ma_don`, nên không cần cả hai thành phần khóa.
- `so_luong` và `don_gia_chot` theo giả định cần đủ `(ma_don, stt_dong)`, nên chúng gắn đúng với cấp dòng đơn.

### 4.1. Bất thường cập nhật

Đơn D1001 có hai dòng. Nếu sửa ngày đặt mà chỉ sửa một dòng, một đơn sẽ có **hai ngày đặt** khác nhau. Đây là vi phạm `ma_don → ngay_dat`.

Tên khách K01 cũng xuất hiện nhiều lần. Nếu một nơi đổi tên, nơi khác không đổi, bảng sẽ chứa hai giá trị `ten_khach` khác nhau cho cùng `ma_khach`.

### 4.2. Bất thường khi thêm và xóa

Nếu đơn mới chưa có dòng hàng, bảng phẳng không có chỗ hợp lý để lưu đơn mà vẫn giữ khóa dòng `(ma_don, stt_dong)` đầy đủ. Xóa dòng cuối cùng của D1004 có thể xóa luôn thông tin ngày và khách của đơn đó.

**Bài học:** Ngày đặt và khách đặt thuộc cấp **đơn hàng**, không phải thuộc từng dòng hàng. Đó là phụ thuộc một phần cần tách.

### 4.3. Phân rã minh họa ở mức 2NF

Bước trung gian:

```text
DON_HANG_2NF(
    ma_don,       -- PK
    ngay_dat,
    ma_khach,
    ten_khach
)

DONG_DON_HANG_2NF(
    ma_don,       -- một phần PK, FK -> DON_HANG_2NF
    stt_dong,     -- một phần PK
    ma_sp,
    ten_sp,
    gia_niem_yet,
    so_luong,
    don_gia_chot
)
-- PK dòng: (ma_don, stt_dong)
```

Tại sao đây là **bước trung gian**?

- `DON_HANG_2NF` có khóa một cột `ma_don`, vì thế không còn phụ thuộc vào một phần **khóa ghép** trong bảng này.
- `DONG_DON_HANG_2NF` giữ các thuộc tính gắn với dòng, nhưng `ten_sp` và `gia_niem_yet` vẫn có phụ thuộc hàm `ma_sp → ...`.
- `DON_HANG_2NF` vẫn có `ma_khach → ten_khach`, nghĩa là tên khách phụ thuộc **bắc cầu** vào khóa `ma_don`.

Như vậy, tách phần phụ thuộc khóa ghép **chưa loại hết mọi dư thừa**. 2NF không đòi mọi vế trái của phụ thuộc hàm đều là siêu khóa; đó là chủ đề kiểm tra tiếp ở 3NF/BCNF.

## 5. Bước 4 — Loại các phụ thuộc bắc cầu để đạt 3NF

**Dạng chuẩn thứ ba (3NF)** yêu cầu, với mọi phụ thuộc hàm không tầm thường `X → A` (với `A` là một thuộc tính), **`X` là siêu khóa hoặc `A` là thuộc tính nguyên tố**.

Trong hai bảng trung gian:

- `ma_khach → ten_khach` vi phạm 3NF ở `DON_HANG_2NF`: `ma_khach` không phải siêu khóa, `ten_khach` không nguyên tố.
- `ma_sp → ten_sp, gia_niem_yet` vi phạm 3NF ở `DONG_DON_HANG_2NF`: `ma_sp` không phải siêu khóa, hai thuộc tính được xác định không nguyên tố.

Ta tạo **bốn bảng đích**:

```text
KHACH_HANG(
    ma_khach,        -- PK
    ten_khach
)

SAN_PHAM(
    ma_sp,           -- PK
    ten_sp,
    gia_niem_yet
)

DON_HANG(
    ma_don,          -- PK
    ma_khach,        -- FK -> KHACH_HANG
    ngay_dat
)

DONG_DON_HANG(
    ma_don,          -- một phần PK, FK -> DON_HANG
    stt_dong,        -- một phần PK
    ma_sp,           -- FK -> SAN_PHAM
    so_luong,
    don_gia_chot
)
-- PK của DONG_DON_HANG: (ma_don, stt_dong)
```

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "dat"
    DON_HANG ||--o{ DONG_DON_HANG : "gom"
    SAN_PHAM ||--o{ DONG_DON_HANG : "xuat_hien_trong"
    KHACH_HANG {
        varchar ma_khach PK
        text ten_khach
    }
    DON_HANG {
        varchar ma_don PK
        varchar ma_khach FK
        date ngay_dat
    }
    SAN_PHAM {
        varchar ma_sp PK
        text ten_sp
        numeric gia_niem_yet
    }
    DONG_DON_HANG {
        varchar ma_don PK,FK
        integer stt_dong PK
        varchar ma_sp FK
        integer so_luong
        numeric don_gia_chot
    }
```

### 5.1. Mỗi bảng quản lý một sự thật

| Bảng | Một hàng biểu diễn | Khóa chính | Thuộc tính mô tả phù hợp |
| --- | --- | --- | --- |
| `KHACH_HANG` | Một khách hàng | `ma_khach` | `ten_khach` hiện hành |
| `SAN_PHAM` | Một sản phẩm | `ma_sp` | `ten_sp`, `gia_niem_yet` hiện hành |
| `DON_HANG` | Một đơn hàng | `ma_don` | `ma_khach`, `ngay_dat` |
| `DONG_DON_HANG` | Một dòng của một đơn | `(ma_don, stt_dong)` | `ma_sp`, `so_luong`, `don_gia_chot` |

Không sao chép `ten_khach` vào từng đơn hay `ten_sp` vào từng dòng nếu các trường đó chỉ nhằm biểu diễn dữ liệu hiện hành của bảng gốc. Khi truy vấn cần hiển thị, `JOIN` sẽ cung cấp thông tin.

**Trường hợp ngoại lệ có chủ đích:** Nếu hóa đơn đã phát hành phải bảo toàn **tên người mua, địa chỉ xuất hóa đơn hoặc mô tả sản phẩm tại thời điểm giao dịch**, có thể cần bản chụp (*snapshot*) hoặc mô hình phiên bản. Đó là **sự thật lịch sử riêng**, không phải sao chép tùy tiện tên hiện hành. Phải đặt tên và quy tắc thay đổi của các thuộc tính lịch sử thật rõ.

### 5.2. Kiểm tra lại các FD trên bốn bảng

```text
KHACH_HANG:
  ma_khach -> ten_khach

SAN_PHAM:
  ma_sp -> ten_sp, gia_niem_yet

DON_HANG:
  ma_don -> ma_khach, ngay_dat

DONG_DON_HANG:
  (ma_don, stt_dong) -> ma_sp, so_luong, don_gia_chot
```

Với các FD đã nêu và giả định không có phụ thuộc nghiệp vụ ẩn khác, vế trái của mỗi phụ thuộc không tầm thường nằm ở **khóa của bảng tương ứng**. Vì vậy thiết kế này đạt **3NF**; theo đúng tập phụ thuộc giả định, các quan hệ trên cũng không biểu lộ vi phạm BCNF.

**Không suy ra dạng chuẩn chỉ từ tên bảng hoặc SQL DDL.** Nếu có thêm FD mới, chẳng hạn đơn giá phụ thuộc cả mã sản phẩm và phiên bản hợp đồng hoặc khách thuộc một hạng giá riêng, cần phân tích lại lược đồ theo những quy tắc thực sự.

## 6. Bước 5 — Khai báo bảng đích trong PostgreSQL

Đây là đoạn SQL có thể chạy sau khi đã tạo `don_hang_phang` ở mục 2 và trước khi nạp dữ liệu đích.

```sql
CREATE TABLE khach_hang (
    ma_khach VARCHAR(20) PRIMARY KEY,
    ten_khach TEXT NOT NULL
);

CREATE TABLE san_pham (
    ma_sp VARCHAR(20) PRIMARY KEY,
    ten_sp TEXT NOT NULL,
    gia_niem_yet NUMERIC(12, 2) NOT NULL
        CHECK (gia_niem_yet >= 0)
);

CREATE TABLE don_hang (
    ma_don VARCHAR(20) PRIMARY KEY,
    ma_khach VARCHAR(20) NOT NULL
        REFERENCES khach_hang(ma_khach) ON DELETE RESTRICT,
    ngay_dat DATE NOT NULL
);

CREATE TABLE dong_don_hang (
    ma_don VARCHAR(20) NOT NULL
        REFERENCES don_hang(ma_don) ON DELETE RESTRICT,
    stt_dong INTEGER NOT NULL CHECK (stt_dong > 0),
    ma_sp VARCHAR(20) NOT NULL
        REFERENCES san_pham(ma_sp) ON DELETE RESTRICT,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia_chot NUMERIC(12, 2) NOT NULL
        CHECK (don_gia_chot >= 0),
    PRIMARY KEY (ma_don, stt_dong)
);
```

### 6.1. Vai trò của các ràng buộc

- **`PRIMARY KEY`** bảo đảm mỗi khách, sản phẩm, đơn và cặp (đơn, số dòng) có định danh duy nhất.
- **`FOREIGN KEY`** ngăn đơn trỏ tới khách không tồn tại, dòng trỏ tới đơn không tồn tại hoặc dòng trỏ tới sản phẩm không tồn tại.
- **`NOT NULL`** làm quan hệ và dữ liệu bắt buộc không được bỏ trống.
- **`CHECK`** bảo đảm số lượng dương, đơn giá và giá niêm yết không âm trong phạm vi ví dụ.
- **`ON DELETE RESTRICT`** được chọn để tránh vô tình xóa lịch sử đơn/dòng khi bảng cha còn được tham chiếu; một hệ thống khác có thể chọn cách lưu trữ/xóa khác theo quy định của mình.

Ràng buộc `CHECK` **không thay thế** tất cả luật nghiệp vụ. Nó chưa biết kho có đủ hàng không, khách có quyền mua không hoặc giao dịch đã chốt có được sửa giá không. Những luật đó cần giao dịch, kiểm soát quyền hoặc quy trình nghiệp vụ riêng.

### 6.2. Vì sao không đưa tổng tiền đơn vào cột bắt buộc phải lưu?

Tổng tiền từ các dòng là:

\[
\text{tong\_tien\_don}
=\sum_{\text{dòng thuộc đơn}}
  \text{so\_luong}\times\text{don\_gia\_chot}.
\]

Đây là **phép tổng hợp nhiều hàng**, không phải biểu thức chỉ sử dụng cột của một hàng đơn. Ta có thể **tính khi truy vấn** hoặc thiết kế bảng tổng hợp/snapshot được duy trì nhất quán nếu có yêu cầu hiệu năng, chốt hóa đơn hay kiểm toán. Cột generated thông thường không tự giải quyết phép tổng nhiều hàng từ bảng khác.

## 7. Bước 6 — Kiểm tra dữ liệu nguồn trước khi di trú

Không nên lập tức `INSERT DISTINCT` các bảng đích. Trước hết phải xác minh **phụ thuộc hàm có đúng trong dữ liệu thực tế** và khóa dự kiến không bị trùng.

### 7.1. Kiểm tra khóa dòng bị trùng

```sql
SELECT ma_don, stt_dong, COUNT(*) AS so_lan
FROM don_hang_phang
GROUP BY ma_don, stt_dong
HAVING COUNT(*) > 1;
```

**Kỳ vọng với dữ liệu mẫu:** 0 hàng. Nếu có kết quả, cần quyết định đó là **lỗi nhập trùng** hay **hai dòng hợp lệ chưa có định danh riêng**. Không xóa bằng `DISTINCT` khi chưa xác định đúng nghiệp vụ.

### 7.2. Kiểm tra các giá trị thiếu hoặc ngoài miền hợp lệ

```sql
SELECT *
FROM don_hang_phang
WHERE ma_don IS NULL
   OR stt_dong IS NULL
   OR stt_dong <= 0
   OR ngay_dat IS NULL
   OR ma_khach IS NULL
   OR ten_khach IS NULL
   OR ma_sp IS NULL
   OR ten_sp IS NULL
   OR gia_niem_yet IS NULL
   OR gia_niem_yet < 0
   OR so_luong IS NULL
   OR so_luong <= 0
   OR don_gia_chot IS NULL
   OR don_gia_chot < 0;
```

**Kỳ vọng:** 0 hàng. Đây là kiểm tra theo các ràng buộc dự kiến của bài, **chưa** xác minh mã sản phẩm thực tế, định dạng mã, quy tắc thuế hay các giới hạn bên ngoài.

### 7.3. Kiểm tra `ma_don → (ma_khach, ngay_dat)`

Nếu cùng một mã đơn xuất hiện với **hai cặp khách–ngày khác nhau**, dữ liệu đang mâu thuẫn:

```sql
SELECT ma_don, COUNT(*) AS so_cau_hinh
FROM (
    SELECT DISTINCT ma_don, ma_khach, ngay_dat
    FROM don_hang_phang
) AS x
GROUP BY ma_don
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** 0 hàng. Ví dụ D1001 có hai dòng nhưng cả hai phải có cùng K01 và cùng ngày 2026-12-01.

### 7.4. Kiểm tra `ma_khach → ten_khach`

```sql
SELECT ma_khach, COUNT(*) AS so_ten_khac_nhau
FROM (
    SELECT DISTINCT ma_khach, ten_khach
    FROM don_hang_phang
) AS x
GROUP BY ma_khach
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** 0 hàng. Nếu K01 có cả “Nguyễn An” và “Nguyễn Minh An”, hãy xác định tên **hiện hành đúng** hoặc yêu cầu lịch sử thật sự trước khi nạp bảng khách. Một câu lệnh tự chọn `MIN(ten_khach)` không giải quyết nghiệp vụ và có thể âm thầm làm sai dữ liệu.

### 7.5. Kiểm tra `ma_sp → (ten_sp, gia_niem_yet)`

```sql
SELECT ma_sp, COUNT(*) AS so_bien_the
FROM (
    SELECT DISTINCT ma_sp, ten_sp, gia_niem_yet
    FROM don_hang_phang
) AS x
GROUP BY ma_sp
HAVING COUNT(*) > 1;
```

**Kỳ vọng:** 0 hàng. Nếu một sản phẩm có hai giá niêm yết trong dữ liệu nguồn, có thể dữ liệu đang chứa **giá niêm yết của nhiều thời điểm**, chứ không đơn thuần sai. Trong trường hợp đó phải sửa **giả định FD và mô hình phiên bản giá** trước khi di trú, không tùy tiện gộp.

**Lưu ý kiểm tra `NULL`:** Vì bước 7.2 yêu cầu các thuộc tính cần thiết khác `NULL`, các truy vấn `SELECT DISTINCT` ở trên có ngữ nghĩa rõ ràng cho dữ liệu hợp lệ. Nếu dữ liệu nguồn cho phép `NULL` như một giá trị có ý nghĩa nghiệp vụ, cần thiết kế quy tắc kiểm tra riêng.

## 8. Bước 7 — Chuyển dữ liệu từ bảng phẳng vào bốn bảng

Sau khi các kiểm tra ở mục 7 đều **không phát hiện vi phạm** và các giả định nghiệp vụ đã được xác nhận, nạp dữ liệu theo thứ tự **khách → sản phẩm → đơn → dòng**.

Ví dụ sau dành cho **database thử nghiệm ban đầu trống ở các bảng đích**, chạy **một lần**. Không nên thực thi nguyên văn trên bảng đích đang có dữ liệu sản xuất; cần thiết kế cơ chế nạp lại an toàn, xử lý xung đột và đối soát trước.

```sql
BEGIN;

-- 1. Một hàng khách cho mỗi cặp mã–tên đã được đối soát.
INSERT INTO khach_hang (ma_khach, ten_khach)
SELECT DISTINCT ma_khach, ten_khach
FROM don_hang_phang;

-- 2. Một hàng sản phẩm cho mỗi bộ mã–mô tả–giá niêm yết.
INSERT INTO san_pham (ma_sp, ten_sp, gia_niem_yet)
SELECT DISTINCT ma_sp, ten_sp, gia_niem_yet
FROM don_hang_phang;

-- 3. Một hàng cho mỗi đơn, không sao chép tên khách.
INSERT INTO don_hang (ma_don, ma_khach, ngay_dat)
SELECT DISTINCT ma_don, ma_khach, ngay_dat
FROM don_hang_phang;

-- 4. Một hàng cho mỗi dòng của mỗi đơn; giữ giá đã chốt.
INSERT INTO dong_don_hang (
    ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
)
SELECT
    ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang;

COMMIT;
```

**Tại sao `SELECT DISTINCT` ở ba bảng đầu là hợp lý với dữ liệu đã kiểm tra?** Theo các FD đã xác nhận, những hàng có cùng mã phải có **cùng thuộc tính mô tả**; vì thế việc gom về một bộ khách/sản phẩm/đơn là phù hợp. Nếu FD bị vi phạm, `DISTINCT` không làm phép màu: nó sẽ trả nhiều bộ cùng mã, khiến `PRIMARY KEY` ở bảng đích từ chối hoặc buộc người vận hành phải xử lý trước.

**Tại sao không dùng `DISTINCT` cho dòng đơn?** Mỗi lần xuất hiện của `(ma_don, stt_dong)` phải được bảo toàn. Nếu nguồn có trùng, cần điều tra; tự gộp sẽ làm mất dấu vết dữ liệu sai hoặc mất một lần phát sinh hợp lệ chưa được định danh đúng.

Trong PostgreSQL, nếu một lệnh trong giao dịch bị lỗi ràng buộc, trạng thái giao dịch sẽ lỗi cho đến khi `ROLLBACK` hoặc dùng savepoint. Nếu nạp không thành công, phải xử lý dữ liệu và **thực hiện lại giao dịch một cách có kiểm soát**, không xem `COMMIT` là chắc chắn đã lưu.

## 9. Bước 8 — Đối soát sau phân rã bằng nhiều lớp kiểm tra

Đây là phần **quan trọng nhất** của bài thực hành. “Lệnh `INSERT` không báo lỗi” mới cho biết dữ liệu đi qua các ràng buộc đã khai báo; nó **chưa chứng minh** mọi hàng và mọi giá trị đều được chuyển đúng.

### 9.1. So sánh số lượng bản ghi từng loại

```sql
SELECT
    (SELECT COUNT(*) FROM don_hang_phang) AS dong_nguon,
    (SELECT COUNT(*) FROM dong_don_hang) AS dong_dich,
    (SELECT COUNT(DISTINCT ma_don) FROM don_hang_phang) AS don_nguon,
    (SELECT COUNT(*) FROM don_hang) AS don_dich,
    (SELECT COUNT(DISTINCT ma_khach) FROM don_hang_phang) AS khach_nguon,
    (SELECT COUNT(*) FROM khach_hang) AS khach_dich,
    (SELECT COUNT(DISTINCT ma_sp) FROM don_hang_phang) AS sp_nguon,
    (SELECT COUNT(*) FROM san_pham) AS sp_dich;
```

**Kết quả kỳ vọng** khi chỉ có dữ liệu mẫu:

| dong_nguon | dong_dich | don_nguon | don_dich | khach_nguon | khach_dich | sp_nguon | sp_dich |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6 | 6 | 4 | 4 | 3 | 3 | 3 | 3 |

Nếu nguồn còn khách/sản phẩm **chưa từng xuất hiện trong đơn**, bảng phẳng không thể cung cấp đầy đủ danh mục đó. Lược đồ mới cho phép lưu thêm các khách và sản phẩm như vậy từ **nguồn dữ liệu chủ**; vì thế phép đối chiếu “3 khách” chỉ kiểm tra phạm vi dữ liệu đang được di trú, không có nghĩa toàn bộ danh mục khách hàng của doanh nghiệp chỉ gồm ba người.

### 9.2. Đối chiếu tổng tiền toàn bộ

```sql
SELECT
    (SELECT SUM(so_luong * don_gia_chot)
     FROM don_hang_phang) AS tong_nguon,
    (SELECT SUM(so_luong * don_gia_chot)
     FROM dong_don_hang) AS tong_dich;
```

**Kỳ vọng:** cả hai là `2740000.00`.

Đây là phép kiểm tra hữu ích nhưng **chưa đủ**. Hai dòng bị ghi sai số tiền theo hai hướng bù trừ có thể khiến tổng vẫn đúng; một dòng thiếu và một dòng thừa cùng giá trị cũng có thể làm tổng không đổi.

### 9.3. Đối chiếu số dòng và tổng tiền **từng đơn**

```sql
WITH nguon AS (
    SELECT ma_don,
           COUNT(*) AS so_dong,
           SUM(so_luong * don_gia_chot) AS tong_tien
    FROM don_hang_phang
    GROUP BY ma_don
),
dich AS (
    SELECT ma_don,
           COUNT(*) AS so_dong,
           SUM(so_luong * don_gia_chot) AS tong_tien
    FROM dong_don_hang
    GROUP BY ma_don
)
SELECT
    COALESCE(n.ma_don, d.ma_don) AS ma_don,
    n.so_dong AS so_dong_nguon,
    d.so_dong AS so_dong_dich,
    n.tong_tien AS tong_nguon,
    d.tong_tien AS tong_dich
FROM nguon AS n
FULL OUTER JOIN dich AS d ON d.ma_don = n.ma_don
WHERE n.so_dong IS DISTINCT FROM d.so_dong
   OR n.tong_tien IS DISTINCT FROM d.tong_tien
ORDER BY ma_don;
```

**Kỳ vọng:** 0 hàng. Truy vấn chỉ hiển thị **các đơn sai lệch**, kể cả trường hợp đơn chỉ xuất hiện ở một phía. `IS DISTINCT FROM` xử lý so sánh có thể gặp `NULL` theo cách xác định hơn so với phép `<>` thông thường.

| Đơn | Số dòng kỳ vọng | Tổng tiền kỳ vọng |
| --- | ---: | ---: |
| D1001 | 2 | 1180000 |
| D1002 | 1 | 475000 |
| D1003 | 2 | 990000 |
| D1004 | 1 | 95000 |

### 9.4. So sánh toàn bộ bộ dữ liệu **cấp dòng**

Đối soát theo khóa, mã sản phẩm, số lượng và đơn giá chốt giúp phát hiện sai khác mà việc tính tổng không phát hiện được.

```sql
-- Hàng có ở nguồn nhưng thiếu hoặc khác ở đích:
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang
EXCEPT ALL
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM dong_don_hang;

-- Hàng có ở đích nhưng thiếu hoặc khác ở nguồn:
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM dong_don_hang
EXCEPT ALL
SELECT ma_don, stt_dong, ma_sp, so_luong, don_gia_chot
FROM don_hang_phang;
```

**Kỳ vọng:** mỗi câu trả 0 hàng. `EXCEPT ALL` khác `EXCEPT` ở chỗ nó **không tự loại bản sao trùng**: số lần xuất hiện của một bộ cũng được xét. Với migration, điều này rất quan trọng vì mất hai dòng trùng không nên bị che khuất.

### 9.5. Tái tạo **toàn bộ** bảng phẳng bằng JOIN

Giờ kiểm tra khả năng tái tạo các thuộc tính mô tả từ các bảng đã chuẩn hóa:

```sql
SELECT
    dh.ma_don,
    ddh.stt_dong,
    dh.ngay_dat,
    kh.ma_khach,
    kh.ten_khach,
    sp.ma_sp,
    sp.ten_sp,
    sp.gia_niem_yet,
    ddh.so_luong,
    ddh.don_gia_chot
FROM dong_don_hang AS ddh
JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
ORDER BY dh.ma_don, ddh.stt_dong;
```

Ta có thể so sánh **kết quả tái dựng** với nguồn bằng `EXCEPT ALL`:

```sql
WITH phuc_dung AS (
    SELECT dh.ma_don, ddh.stt_dong, dh.ngay_dat,
           kh.ma_khach, kh.ten_khach,
           sp.ma_sp, sp.ten_sp, sp.gia_niem_yet,
           ddh.so_luong, ddh.don_gia_chot
    FROM dong_don_hang AS ddh
    JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
    JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
    JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
)
SELECT ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
       ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
FROM don_hang_phang
EXCEPT ALL
SELECT ma_don, stt_dong, ngay_dat, ma_khach, ten_khach,
       ma_sp, ten_sp, gia_niem_yet, so_luong, don_gia_chot
FROM phuc_dung;
```

**Kỳ vọng:** 0 hàng. Để kiểm tra hai chiều, đổi thứ tự hai tập ở hai phía của `EXCEPT ALL` và chạy lại. Với dữ liệu mẫu vừa di trú, cả hai chiều phải trả 0 hàng.

**Giới hạn thời điểm:** Kiểm chứng đối chiếu tên khách, tên sản phẩm và giá niêm yết nên thực hiện **ngay sau migration, trước khi các bảng danh mục được cập nhật**. Nếu ngày mai tên sản phẩm hiện hành đổi, phép JOIN từ bảng đã chuẩn hóa có thể trả tên mới trong khi bảng nguồn là ảnh chụp tên cũ; đó không nhất thiết là lỗi chuẩn hóa, mà có thể là **khác biệt giữa dữ liệu hiện hành và lịch sử**. Phải định nghĩa rõ điểm thời gian so sánh.

### 9.6. Kiểm tra tham chiếu mồ côi

FK đã khai báo thường ngăn dữ liệu mồ côi mới phát sinh; vẫn nên biết cách chẩn đoán khi di trú từ nguồn chưa có ràng buộc, hoặc khi nhập dữ liệu từ hệ khác:

```sql
-- Những dòng không tìm được đơn hàng:
SELECT ddh.ma_don, ddh.stt_dong
FROM dong_don_hang AS ddh
LEFT JOIN don_hang AS dh ON dh.ma_don = ddh.ma_don
WHERE dh.ma_don IS NULL;

-- Những dòng không tìm được sản phẩm:
SELECT ddh.ma_don, ddh.stt_dong, ddh.ma_sp
FROM dong_don_hang AS ddh
LEFT JOIN san_pham AS sp ON sp.ma_sp = ddh.ma_sp
WHERE sp.ma_sp IS NULL;

-- Những đơn không tìm được khách:
SELECT dh.ma_don, dh.ma_khach
FROM don_hang AS dh
LEFT JOIN khach_hang AS kh ON kh.ma_khach = dh.ma_khach
WHERE kh.ma_khach IS NULL;
```

**Kỳ vọng:** mỗi câu trả 0 hàng. Những truy vấn kiểm tra này **không thay thế** `FOREIGN KEY`: trong môi trường đồng thời, kiểm tra thủ công ở một thời điểm không bảo vệ mọi thao tác ghi sau đó.

### 9.7. Kiểm tra khóa duy nhất và giá trị thiếu

```sql
-- Phát hiện khóa dòng trùng; với PK đang thực thi, kỳ vọng 0 hàng.
SELECT ma_don, stt_dong, COUNT(*) AS so_lan
FROM dong_don_hang
GROUP BY ma_don, stt_dong
HAVING COUNT(*) > 1;

-- Kiểm tra một số điều kiện miền dữ liệu.
SELECT ma_don, stt_dong, so_luong, don_gia_chot
FROM dong_don_hang
WHERE so_luong <= 0
   OR don_gia_chot < 0
   OR ma_don IS NULL
   OR stt_dong IS NULL
   OR ma_sp IS NULL;
```

**Kỳ vọng:** 0 hàng. Trong DBMS hoạt động bình thường, `PRIMARY KEY`, `NOT NULL` và `CHECK` đã bảo vệ các điều kiện này. Truy vấn giúp đối chiếu dữ liệu từ nguồn đặc thù hoặc môi trường di trú, nhưng không làm tăng năng lực ràng buộc.

## 10. Kiểm thử lỗi có chủ đích sau khi phân rã

Các phép thử dưới đây **cố tình vi phạm ràng buộc**. Chạy riêng từng câu trong môi trường thử nghiệm. Trong một giao dịch PostgreSQL, một lỗi có thể khiến giao dịch chuyển sang trạng thái thất bại và yêu cầu `ROLLBACK`.

### 10.1. Từ chối dòng thuộc đơn không tồn tại

```sql
-- Giả sử không tồn tại đơn D9999.
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D9999', 1, 'P01', 1, 100000.00);
-- Kỳ vọng: lỗi FOREIGN KEY tới DON_HANG.
```

### 10.2. Từ chối dòng có sản phẩm không tồn tại

```sql
-- Giả sử không tồn tại sản phẩm P9999.
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 3, 'P9999', 1, 100000.00);
-- Kỳ vọng: lỗi FOREIGN KEY tới SAN_PHAM.
```

### 10.3. Từ chối trùng số thứ tự dòng trong cùng đơn

```sql
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 1, 'P03', 1, 90000.00);
-- Kỳ vọng: lỗi PRIMARY KEY (ma_don, stt_dong).
```

### 10.4. Từ chối số lượng không hợp lệ

```sql
INSERT INTO dong_don_hang
    (ma_don, stt_dong, ma_sp, so_luong, don_gia_chot)
VALUES ('D1001', 3, 'P03', 0, 90000.00);
-- Kỳ vọng: lỗi CHECK (so_luong > 0).
```

### 10.5. Cập nhật tên sản phẩm đúng một chỗ

```sql
UPDATE san_pham
SET ten_sp = 'Bàn phím cơ'
WHERE ma_sp = 'P01';

-- Mọi dòng đơn tham chiếu P01 đều hiển thị tên hiện hành mới khi JOIN.
-- Giá chốt của D1001/P01 vẫn là 450000.00, D1002/P01 là 475000.00.
```

Ví dụ thứ năm là **thao tác hợp lệ** dùng để kiểm chứng lợi ích chuẩn hóa. Nếu muốn so sánh toàn bộ nguồn và đích như mục 9.5, hãy chạy đối soát **trước** lệnh đổi tên này hoặc cập nhật đường cơ sở có kiểm soát.

## 11. Tính kết nối không mất mát và bảo toàn phụ thuộc

Một phân rã đúng không chỉ “trông gọn hơn”: nó phải cho phép khôi phục thông tin cần thiết mà không tạo bản ghi ghép sai.

### 11.1. Kết nối không mất mát (lossless join)

Trong lược đồ ban đầu:

- `ma_don` xác định một hàng thông tin đơn (ngày và mã khách).
- `ma_khach` xác định thông tin khách hiện hành.
- `ma_sp` xác định thông tin sản phẩm hiện hành.
- `(ma_don, stt_dong)` xác định một hàng dòng đơn.

Sau phân rã, những điểm nối là **các khóa duy nhất** của bảng phía đích. Ví dụ mỗi dòng có một `ma_don` khớp **đúng một** đơn, và một `ma_sp` khớp **đúng một** sản phẩm. Nhờ vậy, phép `JOIN` dựa trên FK/PK không tự làm một dòng biến thành hai dòng do trùng bản ghi cha.

Một điều kiện quan trọng là **FD nguồn phải đúng**. Nếu dữ liệu nguồn ghi cùng K01 với hai tên trái ngược, không thể mong một bảng `KHACH_HANG` có khóa `ma_khach` vừa lưu hai “tên hiện hành” khác nhau mà vẫn tái tạo nguyên vẹn bảng phẳng như cũ.

### 11.2. Bảo toàn phụ thuộc (dependency preservation)

| Phụ thuộc/ràng buộc | Sau phân rã được quản lý ở đâu? |
| --- | --- |
| `ma_khach → ten_khach` | Bảng `KHACH_HANG`, khóa chính `ma_khach`. |
| `ma_sp → ten_sp, gia_niem_yet` | Bảng `SAN_PHAM`, khóa chính `ma_sp`. |
| `ma_don → ngay_dat, ma_khach` | Bảng `DON_HANG`, khóa chính `ma_don`. |
| `(ma_don, stt_dong) → ma_sp, so_luong, don_gia_chot` | Bảng `DONG_DON_HANG`, khóa chính ghép. |
| Dòng phải tham chiếu đơn và sản phẩm có thật. | Hai FK ở `DONG_DON_HANG`. |
| Đơn phải tham chiếu khách có thật. | FK ở `DON_HANG`. |

Đây là lý do ta chọn các bảng theo **phụ thuộc hàm**, không chỉ tùy ý tách một bảng thành nhiều phần rồi nối bằng các cột giống tên.

### 11.3. Điều gì không được bảo toàn một cách tự động?

Việc phân rã theo 3NF **không tự tạo ràng buộc** cho mọi quy tắc kinh doanh:

- “Mỗi **đơn đã xác nhận** phải có ít nhất một dòng”: FK từ dòng → đơn không bảo đảm đơn có dòng.
- “Tồn kho phải đủ trước khi xác nhận”: liên quan số lượng ở kho và giao dịch đồng thời.
- “Không được sửa đơn giá chốt sau khi thanh toán”: cần trạng thái, quyền sửa và cơ chế nghiệp vụ.
- “Tổng tiền hóa đơn đã phát hành phải bất biến”: có thể cần lưu snapshot và quy tắc kế toán riêng.

Chuẩn hóa là một phần của **thiết kế toàn vẹn**, không thay thế giao dịch, truy cập đồng thời hay nghiệp vụ.

## 12. Các lỗi dễ gặp trong quy trình chuẩn hóa

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| **Chỉ tách dòng hàng, vẫn lặp ngày đặt và tên khách.** | Chưa xử lý phụ thuộc vào một phần khóa và phụ thuộc bắc cầu. | Xác định FD rồi tách đơn, khách và sản phẩm. |
| **Đưa `don_gia_chot` về bảng sản phẩm.** | Mất giá bán thực tế từng giao dịch; đơn cũ có thể đổi tiền khi giá sản phẩm đổi. | Giữ `don_gia_chot` ở cấp dòng đơn. |
| **Dùng `DISTINCT` cho mọi bảng.** | Có thể làm mất các lần xuất hiện hợp lệ hoặc che khuất dữ liệu sai. | Chỉ gộp theo FD đã được kiểm chứng; giữ khóa dòng. |
| **Chỉ so tổng doanh thu.** | Hai sai lệch bù trừ có thể cho tổng bằng nhau. | Đối soát số dòng, theo đơn và so từng bộ với `EXCEPT ALL`. |
| **Chỉ so số hàng.** | Có thể đủ 6 hàng nhưng mã sản phẩm hoặc giá từng dòng đã sai. | So giá trị trên từng khóa và tái tạo toàn hàng bằng JOIN. |
| **Dùng INNER JOIN để tìm đơn không có dòng.** | Đơn không có dòng biến mất khỏi kết quả. | Dùng `LEFT JOIN`/`NOT EXISTS` cho mục tiêu đó. |
| **Không xét phiên bản giá/tên.** | Di trú làm mất ý nghĩa lịch sử. | Phân biệt thông tin hiện hành với snapshot/phiên bản tại thời điểm giao dịch. |
| **Xóa bảng cũ ngay sau khi INSERT thành công.** | Không thể đối soát hoặc quay lui khi ứng dụng gặp lỗi. | Giữ dữ liệu nguồn trong phạm vi chính sách lưu trữ đến khi nghiệm thu. |
| **Đổi schema khi ứng dụng đang ghi mà không đồng bộ.** | Các thao tác mới có thể chỉ xuất hiện ở một phía. | Kế hoạch nạp theo lô, CDC/dual-write phù hợp, cutover và kiểm tra đối soát. |

## 13. Áp dụng trên hệ thống thực tế: những câu hỏi cần trả lời

### 13.1. Bảng nguồn có thật sự đại diện cho một thời điểm không?

Trong dữ liệu ví dụ, `ma_sp → gia_niem_yet` được giả định đúng vì `gia_niem_yet` là **giá hiện hành** nhất quán theo mã sản phẩm tại thời điểm xuất dữ liệu.

Nếu bản xuất gồm nhiều năm giao dịch và mỗi dòng giữ **giá niêm yết khi phát sinh**, cùng `ma_sp` có thể có nhiều mức giá đúng theo thời gian. Khi đó FD đúng có thể là:

```text
(ma_sp, phien_ban_gia) -> gia_niem_yet
```

hoặc một mô hình hiệu lực thời gian khác. **Không được cưỡng ép dữ liệu theo FD sai chỉ để đạt 3NF trên giấy.**

### 13.2. Khách đổi tên hoặc thay địa chỉ thì sao?

Bảng `KHACH_HANG` quản lý tên hiện hành. Hóa đơn pháp lý hoặc chứng từ đã phát hành có thể cần giữ **tên/địa chỉ người mua tại thời điểm lập chứng từ**. Khi đó, hãy tạo các thuộc tính snapshot có ngữ nghĩa rõ ràng (chẳng hạn `ten_xuat_hoa_don_luc_chot`) ở thực thể chứng từ hoặc lưu phiên bản thích hợp. Đây là dữ liệu nghiệp vụ lịch sử, không đơn thuần bản sao ngẫu nhiên của `ten_khach` hiện tại.

### 13.3. Sản phẩm cùng mã có thể xuất hiện nhiều lần trong một đơn không?

Trong ví dụ, một dòng được xác định bởi `(ma_don, stt_dong)`; cùng `ma_sp` có thể xuất hiện ở các dòng khác nhau do giá bán chốt, chương trình khuyến mại hay lô hàng. Không tự thêm `UNIQUE (ma_don, ma_sp)` nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm.

Nếu nghiệp vụ bắt buộc mỗi sản phẩm chỉ xuất hiện một lần trong đơn, có thể thêm ràng buộc duy nhất phù hợp và cân nhắc dùng `(ma_don, ma_sp)` làm khóa ứng viên; toàn bộ phân tích FD phải được kiểm tra lại theo quy tắc mới.

### 13.4. Đơn hàng mới có thể chưa có dòng không?

Nếu ứng dụng tạo **đơn nháp** trước rồi mới thêm dòng, quan hệ `DON_HANG → DONG_DON_HANG` là `0..N` ở thời điểm nháp. Chỉ khi đơn **xác nhận** mới cần ít nhất một dòng.

DBMS không tự suy điều kiện “đã xác nhận thì có dòng” từ FK. Có thể cần giao dịch kiểm tra khi chuyển trạng thái, ràng buộc liên quan nhiều hàng hoặc một cơ chế duy trì tổng hợp thích hợp. Phải kiểm soát cả việc **xóa dòng cuối của đơn đã xác nhận**.

### 13.5. Chuyển hệ thống đang chạy như thế nào?

Trên môi trường thật, quy trình thường gồm:

1. **Lập đường cơ sở:** snapshot/cutoff thời gian, tổng dòng, khóa, doanh thu, kiểm tra FD và tình trạng dữ liệu bẩn.
2. **Chuẩn bị schema đích:** tạo PK, FK, CHECK, chỉ mục và quyền truy cập phù hợp.
3. **Làm sạch rồi nạp dữ liệu:** xử lý mã mâu thuẫn, giá trị thiếu; ghi lại số hàng thành công/thất bại.
4. **Đồng bộ biến động:** nếu nguồn vẫn có ghi, cần cơ chế bắt thay đổi đáng tin cậy cho đến khi chuyển hẳn.
5. **Đối soát nhiều cấp:** số hàng, tập khóa, tổng theo đơn, chênh lệch dòng, tham chiếu và kết quả truy vấn nghiệp vụ.
6. **Chuyển ứng dụng (cutover):** kiểm thử các luồng tạo/sửa/xóa đơn, phân quyền, báo cáo, hiệu năng và khả năng quay lui.
7. **Nghiệm thu và giám sát:** theo dõi lỗi ràng buộc, sai lệch dữ liệu, chỉ mục và giao dịch; chỉ loại dữ liệu nguồn khi đáp ứng quy trình lưu trữ.

Việc thêm bảng thường làm truy vấn cần `JOIN` nhiều hơn. Khi cần tối ưu, hãy đo tải thực tế, tạo chỉ mục hợp lý trên khóa ngoại/cột lọc hoặc thiết kế view/materialized view cho mục tiêu đọc; **không nên phi chuẩn hóa tùy tiện** nếu chưa có kế hoạch duy trì nhất quán dữ liệu sao chép.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao bảng `DON_HANG_PHANG` có sáu hàng, mỗi hàng chỉ một sản phẩm, vẫn có thể chưa đạt 2NF?

*Gợi ý đáp án:* Vì khóa ứng viên ghép `(ma_don, stt_dong)`, trong khi `ngay_dat` và `ma_khach` phụ thuộc riêng `ma_don` — một phần khóa. Tách nhóm lặp mới giải quyết cấu trúc 1NF, chưa giải quyết phụ thuộc một phần.

**Câu 2.** Trong bước 2NF, vì sao `DON_HANG_2NF(ma_don, ngay_dat, ma_khach, ten_khach)` vẫn có thể chưa đạt 3NF?

*Gợi ý đáp án:* Do `ma_don → ma_khach → ten_khach`, với `ma_khach` không là siêu khóa của bảng và `ten_khach` không nguyên tố. Cần tách `KHACH_HANG`.

**Câu 3.** Sản phẩm P01 có giá niêm yết 500000; hai lần đặt có giá chốt 450000 và 475000. Giá nào phải nằm trong `DONG_DON_HANG`?

*Gợi ý đáp án:* Giá chốt của **từng dòng**. `gia_niem_yet` trong `SAN_PHAM` là thông tin hiện hành theo giả định ví dụ; không thể dùng nó thay giá giao dịch lịch sử.

**Câu 4.** Nếu `COUNT(*)` ở bảng nguồn và bảng đích đều là 6, có thể kết luận dữ liệu đã được bảo toàn không?

*Gợi ý đáp án:* Không. Số lượng bằng nhau chưa chứng minh khóa, mã sản phẩm, số lượng hay đơn giá của từng dòng khớp; dùng `EXCEPT ALL` hai chiều và các phép đối soát khác.

**Câu 5.** Nếu tổng tiền nguồn và đích đều bằng 2740000 nhưng hai đơn có tổng bị tráo nhau, truy vấn nào phát hiện?

*Gợi ý đáp án:* So sánh `COUNT` và `SUM` **theo `ma_don`** như mục 9.3, hoặc so chi tiết dòng với `EXCEPT ALL`.

**Câu 6.** Với nguồn có cùng `ma_khach='K01'` nhưng hai tên khác nhau, vì sao không thể coi `SELECT DISTINCT ma_khach, ten_khach` là bước sửa dữ liệu?

*Gợi ý đáp án:* `DISTINCT` trên cả hai cột vẫn giữ hai bộ có mã K01; bảng `KHACH_HANG` chỉ cho phép một hàng cho mỗi mã. Phải xác định quy tắc nghiệp vụ và giá trị đúng.

**Câu 7.** Một đơn chưa có dòng có bị `FOREIGN KEY` từ `DONG_DON_HANG` sang `DON_HANG` từ chối không?

*Gợi ý đáp án:* Không. FK bảo vệ **mỗi dòng phải có đơn**, không buộc mỗi đơn phải có dòng. Quy tắc tối thiểu ở phía đơn cần được kiểm soát riêng.

**Câu 8.** Sau migration, tên P01 đổi từ “Bàn phím” thành “Bàn phím cơ”. Vì sao một phép so sánh JOIN với bảng nguồn cũ có thể thấy khác biệt dù migration không mất dòng nào?

*Gợi ý đáp án:* JOIN hiển thị **tên sản phẩm hiện hành** từ `SAN_PHAM`, còn bảng nguồn cũ là snapshot thời điểm trước. Phải đối soát ở đúng thời điểm hoặc mô hình hóa tên lịch sử nếu cần.

**Câu 9.** Nếu thực sự có hai lần xuất hiện giống hệt nhau trong nguồn và cần bảo toàn cả hai, nên dùng `EXCEPT` hay `EXCEPT ALL` để đối chiếu số lần xuất hiện?

*Gợi ý đáp án:* `EXCEPT ALL`; nó xét cả số lần xuất hiện. Tuy nhiên dữ liệu nguồn phải có cách định danh chính xác các lần xuất hiện hoặc cần thay đổi mô hình khóa nếu cả hai là hợp lệ.

**Câu 10.** Khi nào có thể cân nhắc phi chuẩn hóa một số thuộc tính sau khi đã thiết kế 3NF?

*Gợi ý đáp án:* Khi có yêu cầu đo được về đọc, báo cáo, snapshot pháp lý hoặc hiệu năng, đồng thời có quy trình duy trì dữ liệu sao chép, ràng buộc và thời điểm cập nhật rõ ràng. Không phi chuẩn hóa chỉ vì muốn tránh JOIN.

## Tổng kết

Thực hành chuẩn hóa bảng đơn hàng là một **quy trình suy luận và kiểm chứng**:

1. **Nhận diện nhóm lặp**, đưa từng dòng hàng thành một hàng dữ liệu để có cấu trúc phù hợp phân tích 1NF.
2. **Tìm khóa ứng viên và các phụ thuộc hàm** thay vì chỉ nhìn tên cột hoặc mẫu dữ liệu.
3. **Tách thuộc tính phụ thuộc một phần khóa** để xử lý 2NF: dữ liệu cấp đơn tách khỏi dữ liệu cấp dòng.
4. **Tách phụ thuộc bắc cầu** để đạt 3NF: thông tin khách và sản phẩm có bảng riêng, liên kết bằng khóa ngoại.
5. **Kiểm tra dữ liệu trước và sau phân rã**: FD, khóa trùng, giá trị thiếu, số dòng, tổng tiền từng đơn, `EXCEPT ALL` hai chiều, tái dựng bằng JOIN và tham chiếu mồ côi.

**Đạt dạng chuẩn không đồng nghĩa di trú đúng.** Một thiết kế tốt cần vừa quản lý mỗi sự thật ở đúng bảng, vừa **bảo toàn dữ liệu nghiệp vụ, đặc biệt giá đã chốt**, kiểm tra tính không mất mát và duy trì ràng buộc khi có giao dịch đồng thời. Đó là nền tảng để xây dựng và vận hành cơ sở dữ liệu quan hệ nhất quán, có thể kiểm chứng.
