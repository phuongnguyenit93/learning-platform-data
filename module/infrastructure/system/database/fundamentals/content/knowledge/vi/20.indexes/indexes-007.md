# Chỉ mục duy nhất và mối liên hệ với ràng buộc duy nhất

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **ràng buộc duy nhất (UNIQUE constraint)** và **chỉ mục duy nhất (unique index)** dùng để ngăn các giá trị khóa bị trùng.
2. Phân biệt vai trò khai báo quy tắc toàn vẹn ở mức lược đồ với cấu trúc chỉ mục dùng để thực thi và tăng tốc tra cứu.
3. Hiểu mối liên hệ giữa `UNIQUE`, `PRIMARY KEY` và unique B-tree index trong PostgreSQL.
4. Phân tích quy tắc `NULL`, khóa ghép, biểu thức chuẩn hóa và chỉ mục duy nhất có điều kiện.
5. Chọn constraint hay unique index cho các quy tắc như email không phân biệt chữ hoa/thường hoặc chỉ cho phép một bản ghi đang hoạt động.
6. Xử lý dữ liệu trùng hiện có, ghi đồng thời, `ON CONFLICT` và triển khai chỉ mục duy nhất an toàn.

Bài thuộc chương **Chỉ mục** của module `DATABASE_FUNDAMENTALS`. Chỉ mục giúp DBMS tìm dữ liệu hiệu quả; chỉ mục duy nhất còn có vai trò bảo vệ tính duy nhất của dữ liệu. Nội dung sử dụng **PostgreSQL** làm hệ quản trị minh họa chính. Các hệ quản trị khác có thể khác về cách xử lý `NULL`, loại chỉ mục, cú pháp và khả năng trì hoãn kiểm tra ràng buộc.

## 1. Bài toán: dữ liệu nào được phép trùng?

Giả sử hệ thống quản lý tài khoản người dùng. Mỗi tài khoản có:

| ma_nguoi_dung | email | ten_hien_thi |
| ---: | --- | --- |
| 101 | an@example.com | Nguyễn An |
| 102 | binh@example.com | Trần Bình |
| 103 | chi@example.com | Lê Chi |

Email được dùng để đăng nhập. Nếu hai người dùng có cùng email, hệ thống có thể xác thực nhầm tài khoản, gửi thông báo sai người hoặc tạo dữ liệu không nhất quán giữa các bảng.

Kiểm tra trùng ở giao diện ứng dụng là chưa đủ. Hai yêu cầu đăng ký có thể đến gần như đồng thời:

1. Yêu cầu A kiểm tra email chưa tồn tại.
2. Yêu cầu B cũng kiểm tra và thấy email chưa tồn tại.
3. Cả hai cùng thêm tài khoản.

Nếu database không có cơ chế bảo vệ, cả hai bản ghi có thể được lưu. Quy tắc “email phải duy nhất” cần được bảo đảm **ngay tại database**, nơi các thao tác ghi được điều phối.

Hai công cụ thường gặp là:

- **UNIQUE constraint:** khai báo quy tắc toàn vẹn rằng giá trị hoặc tổ hợp giá trị của các cột phải duy nhất.
- **Unique index:** cấu trúc chỉ mục có kiểm tra tính duy nhất của các khóa khi thêm hoặc thay đổi dữ liệu.

Trong PostgreSQL, hai khái niệm này liên hệ rất chặt chẽ, nhưng không hoàn toàn thay thế nhau trong mọi trường hợp.

## 2. UNIQUE constraint là gì?

**UNIQUE constraint** là ràng buộc ở mức bảng, yêu cầu giá trị của một cột hoặc tổ hợp nhiều cột không bị lặp theo quy tắc so sánh của DBMS.

```sql
CREATE TABLE nguoi_dung (
    ma_nguoi_dung BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    ten_hien_thi TEXT NOT NULL,
    CONSTRAINT uq_nguoi_dung_email UNIQUE (email)
);
```

Ở đây:

- `PRIMARY KEY` bảo đảm `ma_nguoi_dung` duy nhất và không `NULL`.
- `UNIQUE (email)` bảo đảm không có hai hàng có cùng giá trị email theo quy tắc so sánh áp dụng.
- `NOT NULL` yêu cầu email phải có giá trị.
- Tên `uq_nguoi_dung_email` giúp nhận diện ràng buộc trong thông báo lỗi và khi bảo trì schema.

`UNIQUE` không tự động có nghĩa cột bắt buộc có dữ liệu. Nếu cột cho phép `NULL`, cách xử lý `NULL` cần được hiểu riêng ở mục 5.

### 2.1. UNIQUE trên một cột

```sql
CREATE TABLE ma_nhan_vien (
    ma_nhan_vien BIGINT PRIMARY KEY,
    ma_so_thue VARCHAR(30) UNIQUE
);
```

Không có hai hàng được phép có cùng `ma_so_thue` khác `NULL` theo mặc định của PostgreSQL. Tuy nhiên, nhiều hàng có `ma_so_thue IS NULL` vẫn có thể tồn tại.

### 2.2. UNIQUE trên nhiều cột

Một ràng buộc duy nhất có thể áp dụng cho **tổ hợp** nhiều cột:

```sql
CREATE TABLE dang_ky_hoc (
    ma_sinh_vien BIGINT NOT NULL,
    ma_hoc_phan VARCHAR(20) NOT NULL,
    hoc_ky VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    CONSTRAINT uq_sinh_vien_hoc_phan_ky
        UNIQUE (ma_sinh_vien, ma_hoc_phan, hoc_ky)
);
```

Ràng buộc này cho phép cùng sinh viên đăng ký nhiều học phần và cho phép nhiều sinh viên đăng ký cùng học phần. Nó chỉ cấm **trùng toàn bộ bộ ba** `(ma_sinh_vien, ma_hoc_phan, hoc_ky)`.

| ma_sinh_vien | ma_hoc_phan | hoc_ky | Hợp lệ? |
| ---: | --- | --- | --- |
| 101 | DB101 | 2026-1 | Có. |
| 101 | NET102 | 2026-1 | Có — khác học phần. |
| 102 | DB101 | 2026-1 | Có — khác sinh viên. |
| 101 | DB101 | 2026-2 | Có — khác học kỳ. |
| 101 | DB101 | 2026-1 | Không — trùng cả ba giá trị. |

Đừng nhầm `UNIQUE (a, b)` với `UNIQUE (a)` và `UNIQUE (b)`. Ràng buộc ghép chỉ đảm bảo **cặp** không lặp; từng cột riêng lẻ vẫn có thể lặp.

## 3. Unique index là gì?

**Unique index** là chỉ mục mà DBMS kiểm tra để bảo đảm khóa chỉ mục không bị trùng theo quy tắc của hệ quản trị. Với PostgreSQL, unique B-tree index có thể được tạo trực tiếp:

```sql
CREATE TABLE khach_hang (
    ma_khach BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    ten_khach TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_khach_hang_email
ON khach_hang (email);
```

Từ thời điểm chỉ mục được tạo thành công, PostgreSQL từ chối thao tác `INSERT` hoặc `UPDATE` tạo ra email trùng.

Một unique index vẫn có thể dùng cho tra cứu theo email. Ngoài vai trò bảo đảm tính duy nhất, nó còn là đường truy cập giúp DBMS tìm các hàng phù hợp.

### 3.1. UNIQUE constraint trong PostgreSQL được thực thi bằng unique index

Khi khai báo:

```sql
CREATE TABLE tai_khoan (
    ma_tk BIGINT PRIMARY KEY,
    so_dinh_danh VARCHAR(30),
    CONSTRAINT uq_tai_khoan_so_dinh_danh
        UNIQUE (so_dinh_danh)
);
```

PostgreSQL tự tạo một **unique B-tree index** để thực thi ràng buộc duy nhất. Vì thế không cần tạo thêm một unique index giống hệt trên cùng cột chỉ để “tăng tốc” hoặc “bảo vệ thêm”.

Có thể quan sát ràng buộc:

```sql
SELECT
    conname,
    contype,
    condeferrable,
    condeferred
FROM pg_constraint
WHERE conrelid = 'tai_khoan'::regclass
ORDER BY conname;
```

Và xem chỉ mục:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'tai_khoan'
ORDER BY indexname;
```

Kết quả có primary-key index và unique index phục vụ `uq_tai_khoan_so_dinh_danh`. Tên vật lý của index do PostgreSQL tạo có thể dựa trên tên constraint; không nên dựa vào một quy tắc đặt tên tự động trong ứng dụng.

### 3.2. Mối liên hệ nhưng không đồng nhất

| Tiêu chí | UNIQUE constraint | Unique index độc lập |
| --- | --- | --- |
| Mục đích khai báo | Nêu quy tắc toàn vẹn của bảng. | Tạo cấu trúc chỉ mục có tính duy nhất. |
| PostgreSQL thực thi | Tự tạo unique B-tree index. | Bản thân index thực thi tính duy nhất. |
| Tra cứu | Index nền có thể phục vụ truy vấn. | Có thể phục vụ truy vấn. |
| Khóa ghép | Có. | Có. |
| Biểu thức như `lower(email)` | Không khai báo trực tiếp bằng cú pháp constraint thông thường. | Có thể tạo unique expression index. |
| Chỉ duy nhất khi thỏa điều kiện | Không phải constraint thông thường. | Có thể tạo partial unique index. |
| Trì hoãn kiểm tra trong PostgreSQL | Có thể khai báo `DEFERRABLE`. | Unique index độc lập không có khả năng trì hoãn. |
| Metadata | Là constraint trong `pg_constraint`. | Là index trong metadata chỉ mục, không phải constraint độc lập. |

**Nguyên tắc chọn:** nếu quy tắc là duy nhất trên một hoặc nhiều cột thông thường cho mọi hàng, thường nên khai báo `UNIQUE` constraint để thể hiện rõ ý nghĩa dữ liệu. Nếu quy tắc cần biểu thức hoặc chỉ áp dụng cho một tập hàng, dùng unique index phù hợp.

## 4. PRIMARY KEY và UNIQUE khác nhau thế nào?

`PRIMARY KEY` và `UNIQUE` đều bảo đảm tính duy nhất, nhưng ý nghĩa khác:

| Thuộc tính | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Mục đích | Khóa định danh chính của hàng. | Quy tắc duy nhất bổ sung. |
| Số lượng trên một bảng | Tối đa một primary key. | Có thể có nhiều unique constraint. |
| `NULL` | Không cho phép `NULL`. | Mặc định PostgreSQL cho phép nhiều `NULL` theo quy tắc `NULLS DISTINCT`. |
| Có thể gồm nhiều cột | Có. | Có. |
| Có thể làm đích tham chiếu khóa ngoại | Có. | Có nếu đáp ứng điều kiện tham chiếu của DBMS. |

Ví dụ một người dùng có mã nội bộ là khóa chính, đồng thời email và số định danh là duy nhất:

```sql
CREATE TABLE tai_khoan_nguoi_dung (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    so_dinh_danh VARCHAR(30),
    CONSTRAINT uq_tk_email UNIQUE (email),
    CONSTRAINT uq_tk_so_dinh_danh UNIQUE (so_dinh_danh)
);
```

Một bảng chỉ có một primary key, nhưng có thể có nhiều unique constraint cho các thuộc tính nghiệp vụ khác nhau.

## 5. NULL trong UNIQUE: cần hiểu chính sách của DBMS

`NULL` biểu diễn giá trị chưa biết hoặc không có giá trị theo ngữ nghĩa SQL; nó không giống chuỗi rỗng `''` hay số 0.

Trong PostgreSQL, mặc định unique constraint và unique index dùng quy tắc **NULLS DISTINCT**: hai giá trị `NULL` được xem là khác nhau khi kiểm tra tính duy nhất. Vì vậy nhiều hàng có thể có `NULL` trong cột duy nhất.

### 5.1. Ví dụ: nhiều hàng NULL vẫn hợp lệ

```sql
CREATE TABLE nhan_vien_demo (
    ma_nv BIGINT PRIMARY KEY,
    ma_the VARCHAR(30) UNIQUE
);

INSERT INTO nhan_vien_demo (ma_nv, ma_the) VALUES
    (1, 'THE-001'),
    (2, NULL),
    (3, NULL);
```

Trong PostgreSQL mặc định, ba hàng trên hợp lệ:

- `THE-001` chỉ xuất hiện một lần.
- Hàng 2 và 3 đều chưa có mã thẻ.
- Hai `NULL` không bị xem là một giá trị trùng theo quy tắc mặc định.

Nhưng nếu chèn một hàng khác có `ma_the = 'THE-001'`, thao tác sẽ bị từ chối.

### 5.2. Muốn chỉ có một NULL: NULLS NOT DISTINCT

Từ PostgreSQL 15, có thể yêu cầu `NULL` được xem như cùng một giá trị khi kiểm tra tính duy nhất:

```sql
CREATE TABLE ho_so_demo (
    ma_ho_so BIGINT PRIMARY KEY,
    ma_thue VARCHAR(30),
    CONSTRAINT uq_ho_so_ma_thue
        UNIQUE NULLS NOT DISTINCT (ma_thue)
);
```

Với cấu trúc này:

- Một hàng có `ma_thue = NULL` được phép.
- Hàng thứ hai có `ma_thue = NULL` bị từ chối.
- Các giá trị `ma_thue` khác nhau vẫn hợp lệ.

Nếu dùng unique index độc lập, PostgreSQL cũng hỗ trợ cú pháp tương ứng:

```sql
CREATE UNIQUE INDEX ux_ho_so_ma_thue
ON ho_so_demo (ma_thue)
NULLS NOT DISTINCT;
```

Không chạy cả hai ví dụ tạo cấu trúc trên cùng một bảng đã có ràng buộc trùng mục đích. Đây là hai cách minh họa riêng.

### 5.3. UNIQUE ghép và NULL

```sql
CREATE TABLE lien_he_demo (
    ma_lien_he BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL,
    loai_lien_he VARCHAR(20),
    gia_tri VARCHAR(100),
    UNIQUE (ma_khach, loai_lien_he, gia_tri)
);
```

Theo quy tắc mặc định `NULLS DISTINCT`, những hàng có một hoặc nhiều thành phần `NULL` trong khóa ghép có thể cùng tồn tại dù các thành phần còn lại giống nhau. Nếu nghiệp vụ yêu cầu duy nhất cả khi thiếu một thành phần, cần xem xét `NULLS NOT DISTINCT`, `NOT NULL` hoặc mô hình hóa lại dữ liệu.

**Lưu ý về hệ quản trị:** Cách xử lý `NULL` trong unique constraint/index khác nhau giữa các DBMS. Khi chuyển schema, không được giả định mọi hệ quản trị đều dùng cùng một quy tắc.

## 6. Unique index trên biểu thức

Đôi khi quy tắc duy nhất không áp dụng trực tiếp lên giá trị thô của cột. Ví dụ, email cần được so sánh không phân biệt chữ hoa/thường theo quy tắc chuẩn hóa của ứng dụng.

Nếu chỉ tạo:

```sql
CREATE UNIQUE INDEX ux_email_raw
ON nguoi_dung (email);
```

thì `An@example.com` và `an@example.com` là hai chuỗi khác nhau theo phép so sánh mặc định của kiểu/collation tương ứng; chúng có thể cùng tồn tại.

Trong PostgreSQL, có thể tạo unique expression index:

```sql
CREATE TABLE nguoi_dung_email (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_nguoi_dung_email_lower
ON nguoi_dung_email (lower(email));
```

Khi đó, hai giá trị có cùng kết quả `lower(email)` không thể cùng tồn tại. Ví dụ `An@example.com` và `an@example.com` xung đột theo biểu thức chỉ mục.

### 6.1. Vì sao đây không phải UNIQUE constraint thông thường?

Cú pháp `UNIQUE (email)` áp dụng cho cột; PostgreSQL không cho viết một constraint thông thường trên biểu thức `lower(email)` theo cách tương tự. Unique expression index giải quyết trường hợp này trực tiếp.

Các biểu thức dùng trong index của PostgreSQL phải đáp ứng yêu cầu **IMMUTABLE**: kết quả phải ổn định với cùng đầu vào theo hợp đồng của hàm. Không thể dùng tùy ý hàm phụ thuộc thời gian hoặc trạng thái bên ngoài.

### 6.2. Chuẩn hóa dữ liệu là quyết định nghiệp vụ

`lower(email)` là ví dụ minh họa, không phải quy tắc chuẩn hóa email đầy đủ cho mọi ngôn ngữ và mọi hệ thống. Cần thống nhất:

- Có loại bỏ khoảng trắng đầu/cuối không?
- Có chuẩn hóa Unicode không?
- Có phân biệt chữ hoa/thường ở phần local-part theo yêu cầu hệ thống không?
- Quy tắc so sánh có phụ thuộc collation không?

Nếu ứng dụng dùng một quy tắc chuẩn hóa riêng, nên xác định rõ và bảo đảm cả lúc ghi lẫn lúc tìm kiếm đều dùng cùng quy tắc.

## 7. Partial unique index: chỉ duy nhất khi thỏa điều kiện

Một số quy tắc chỉ áp dụng cho **một tập con các hàng**. Ví dụ hệ thống cho phép lưu nhiều phiên bản địa chỉ email đã ngừng sử dụng, nhưng mỗi email chỉ có tối đa một tài khoản đang hoạt động.

```sql
CREATE TABLE tai_khoan_email (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    da_xoa BOOLEAN NOT NULL DEFAULT FALSE
);
```

Nếu tạo `UNIQUE (email)`, email đã xóa mềm vẫn chiếm giá trị và ngăn tài khoản mới dùng lại email. Nếu nghiệp vụ chỉ yêu cầu duy nhất với tài khoản đang hoạt động, PostgreSQL có thể dùng **partial unique index**:

```sql
CREATE UNIQUE INDEX ux_tai_khoan_email_dang_hoat_dong
ON tai_khoan_email (lower(email))
WHERE da_xoa = FALSE;
```

Ý nghĩa:

- Các hàng `da_xoa = FALSE` phải có email duy nhất sau khi áp dụng `lower`.
- Những hàng `da_xoa = TRUE` không thuộc chỉ mục này và không bị quy tắc trên kiểm tra.
- Khi một hàng bị chuyển từ đã xóa sang đang hoạt động, thao tác sẽ bị từ chối nếu email đó đang được một tài khoản hoạt động khác sử dụng.

Partial unique index là công cụ mạnh để biểu diễn quy tắc “mỗi nhóm đang hoạt động chỉ có một bản ghi theo khóa”.

### 7.1. Partial unique index khác UNIQUE constraint

Một `UNIQUE` constraint thông thường áp dụng cho mọi hàng của bảng. Nó không có mệnh đề `WHERE` để chỉ áp dụng cho một tập con. Partial unique index là **một unique index độc lập**, không phải một unique constraint thông thường.

Ví dụ khác: mỗi người dùng chỉ có một phiên đăng nhập hiện hành:

```sql
CREATE TABLE phien_dang_nhap (
    ma_phien BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_nguoi_dung BIGINT NOT NULL,
    thoi_diem_tao TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    da_ket_thuc BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX ux_mot_phien_hien_hanh_moi_nguoi
ON phien_dang_nhap (ma_nguoi_dung)
WHERE da_ket_thuc = FALSE;
```

Một người dùng có thể có nhiều phiên đã kết thúc, nhưng không thể có hai phiên chưa kết thúc cùng lúc.

## 8. Unique index và ghi đồng thời

Không nên kiểm tra tính duy nhất chỉ bằng một câu `SELECT` trong ứng dụng:

```sql
SELECT 1
FROM nguoi_dung_email
WHERE lower(email) = lower('an@example.com');
```

Nếu không có hàng, ứng dụng có thể cho rằng email còn trống. Nhưng một giao dịch khác có thể chèn email đó ngay sau câu kiểm tra.

Quy trình sau là không an toàn nếu không có ràng buộc/chỉ mục duy nhất:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT email chưa tồn tại?
    DB-->>A: Chưa có
    B->>DB: SELECT email chưa tồn tại?
    DB-->>B: Chưa có
    A->>DB: INSERT email
    B->>DB: INSERT cùng email
    Note over DB: Không có unique enforcement thì có thể lưu trùng
```

Unique index đặt quy tắc ở tầng database. Khi hai transaction đồng thời chèn cùng khóa:

- DBMS điều phối việc kiểm tra khóa chỉ mục.
- Một thao tác có thể phải chờ transaction còn lại hoàn tất.
- Nếu transaction kia commit giá trị trùng, thao tác sau bị từ chối với lỗi unique violation.
- Nếu transaction kia rollback, thao tác đang chờ có thể tiếp tục và thành công nếu không còn xung đột.

Vì vậy, unique index vừa là cấu trúc tìm kiếm vừa là **hàng rào toàn vẹn trước race condition**.

## 9. Xử lý xung đột bằng INSERT ... ON CONFLICT

PostgreSQL hỗ trợ `ON CONFLICT` để xử lý trường hợp thao tác chèn vi phạm unique constraint hoặc unique index phù hợp.

### 9.1. Bỏ qua bản ghi trùng

```sql
INSERT INTO nguoi_dung_email (email)
VALUES ('an@example.com')
ON CONFLICT DO NOTHING;
```

Nếu khóa xung đột với một unique constraint/index, PostgreSQL không chèn hàng mới và không phát sinh lỗi unique violation cho trường hợp được xử lý bởi `DO NOTHING`. Ứng dụng vẫn cần biết thao tác có thực sự tạo hàng mới hay không nếu nghiệp vụ phụ thuộc vào kết quả đó.

### 9.2. Cập nhật khi khóa đã tồn tại

```sql
CREATE TABLE danh_ba (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    ten_hien_thi TEXT NOT NULL,
    cap_nhat_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO danh_ba (email, ten_hien_thi)
VALUES ('an@example.com', 'Nguyễn An')
ON CONFLICT (email)
DO UPDATE SET
    ten_hien_thi = EXCLUDED.ten_hien_thi,
    cap_nhat_luc = CURRENT_TIMESTAMP;
```

`EXCLUDED` đại diện cho hàng đề xuất chèn. Đây là mô hình **upsert**: insert nếu chưa có, update nếu đã có khóa duy nhất tương ứng. Cần chọn đúng conflict target để tránh xử lý nhầm loại xung đột.

### 9.3. Conflict target với partial unique index

Với partial unique index, PostgreSQL có thể cần chỉ rõ predicate tương ứng khi suy luận index:

```sql
INSERT INTO tai_khoan_email (email, da_xoa)
VALUES ('an@example.com', FALSE)
ON CONFLICT (lower(email)) WHERE da_xoa = FALSE
DO NOTHING;
```

Biểu thức và predicate trong conflict target phải phù hợp với unique index cần sử dụng. Cú pháp này là đặc thù PostgreSQL; hãy kiểm thử trên đúng phiên bản triển khai.

## 10. Ràng buộc duy nhất có thể trì hoãn trong PostgreSQL

PostgreSQL cho phép một số unique constraint được khai báo `DEFERRABLE`, nghĩa là việc kiểm tra tính duy nhất có thể được trì hoãn tới cuối transaction hoặc tới thời điểm được yêu cầu.

Ví dụ hoán đổi hai số thứ tự:

```sql
CREATE TABLE muc_hien_thi (
    id BIGINT PRIMARY KEY,
    vi_tri INTEGER NOT NULL,
    CONSTRAINT uq_muc_hien_thi_vi_tri
        UNIQUE (vi_tri)
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO muc_hien_thi (id, vi_tri) VALUES
    (1, 1),
    (2, 2);
```

Nếu đổi trực tiếp vị trí 1 thành 2 trước khi đổi vị trí 2 thành 1, có thể vi phạm unique constraint ở bước trung gian. Có thể trì hoãn kiểm tra:

```sql
BEGIN;

SET CONSTRAINTS uq_muc_hien_thi_vi_tri DEFERRED;

UPDATE muc_hien_thi
SET vi_tri = 2
WHERE id = 1;

UPDATE muc_hien_thi
SET vi_tri = 1
WHERE id = 2;

COMMIT;
```

Ở cuối transaction, các giá trị cuối cùng là duy nhất nên có thể commit.

**Điểm khác biệt:** unique index độc lập không có thuộc tính `DEFERRABLE`; kiểm tra tính duy nhất của index được thực hiện trong quá trình thao tác. Khi cần trì hoãn, phải dùng constraint hỗ trợ trì hoãn và thiết kế thao tác phù hợp.

Không phải mọi loại constraint đều có thể trì hoãn trong PostgreSQL; ví dụ `CHECK` và `NOT NULL` không phải deferrable constraints. Hãy xem tài liệu của phiên bản PostgreSQL đang triển khai khi dùng tính năng này.

## 11. Khi nào nên dùng UNIQUE constraint, khi nào dùng unique index?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Mã định danh phụ duy nhất trên mọi hàng | `UNIQUE` constraint | Thể hiện trực tiếp quy tắc toàn vẹn của bảng. |
| Cặp `(ma_khach, ma_ngoai_he_thong)` phải duy nhất | `UNIQUE` constraint ghép | Quy tắc áp dụng cho mọi hàng và các cột thông thường. |
| Email duy nhất sau khi chuẩn hóa `lower(email)` | Unique expression index | Quy tắc áp dụng lên biểu thức, không chỉ giá trị thô. |
| Chỉ một bản ghi hoạt động cho mỗi người dùng | Partial unique index | Quy tắc chỉ áp dụng khi predicate đúng. |
| Cần trì hoãn kiểm tra tới cuối transaction | Deferrable `UNIQUE` constraint | Unique index độc lập không cung cấp khả năng trì hoãn. |
| Cần chỉ mục duy nhất để hỗ trợ tra cứu nhưng không cần tên constraint | Unique index độc lập | Vẫn bảo đảm duy nhất và phục vụ truy vấn. |

**Khuyến nghị:** ưu tiên constraint khi đang diễn đạt quy tắc dữ liệu chuẩn và toàn cục. Chọn unique index khi cần biểu thức, điều kiện một phần hoặc đặc tính vật lý cụ thể. Tránh tạo một constraint và một unique index trùng lặp trên cùng khóa nếu không có lý do rõ ràng.

## 12. Tạo UNIQUE constraint trên bảng đã có dữ liệu

Khi thêm quy tắc duy nhất vào bảng đang hoạt động, trước hết phải tìm và xử lý dữ liệu trùng. Nếu không, lệnh tạo constraint/index sẽ thất bại.

### 12.1. Tìm nhóm giá trị bị trùng

```sql
SELECT
    email,
    COUNT(*) AS so_hang
FROM nguoi_dung_email
GROUP BY email
HAVING COUNT(*) > 1
ORDER BY so_hang DESC, email;
```

Nếu quy tắc không phân biệt chữ hoa/thường, kiểm tra đúng biểu thức:

```sql
SELECT
    lower(email) AS email_chuan_hoa,
    COUNT(*) AS so_hang
FROM nguoi_dung_email
GROUP BY lower(email)
HAVING COUNT(*) > 1
ORDER BY so_hang DESC, email_chuan_hoa;
```

Đừng xóa dữ liệu trùng tự động khi chưa có quy tắc nghiệp vụ xác định bản ghi nào là chuẩn, bản ghi nào cần hợp nhất hoặc cần giữ lịch sử.

### 12.2. Tạo unique constraint

Sau khi xử lý dữ liệu trùng:

```sql
ALTER TABLE nguoi_dung_email
ADD CONSTRAINT uq_nguoi_dung_email
UNIQUE (email);
```

PostgreSQL sẽ xây dựng unique index cần thiết. Nếu dữ liệu trùng xuất hiện trong lúc triển khai, lệnh có thể thất bại; cần có kế hoạch khóa, thời gian triển khai và xử lý lỗi.

### 12.3. Tạo unique index concurrently

Với bảng lớn, PostgreSQL hỗ trợ:

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_nguoi_dung_email
ON nguoi_dung_email (email);
```

`CONCURRENTLY` giảm mức chặn ghi so với cách tạo index thông thường, nhưng quá trình xây dựng phức tạp hơn, cần nhiều lượt quét và có thể chờ transaction cũ. Lệnh này **không được chạy bên trong transaction block**.

Nếu có dữ liệu trùng hoặc phát sinh xung đột trong lúc tạo, lệnh có thể thất bại và để lại một index ở trạng thái không hợp lệ. Cần kiểm tra trạng thái index và xóa index lỗi trước khi thử lại.

### 12.4. Gắn một unique index đủ điều kiện thành constraint

PostgreSQL có thể gắn một unique index phù hợp vào bảng như một constraint bằng `USING INDEX`:

```sql
ALTER TABLE nguoi_dung_email
ADD CONSTRAINT uq_nguoi_dung_email
UNIQUE USING INDEX ux_nguoi_dung_email;
```

Chỉ mục phải đáp ứng các điều kiện PostgreSQL yêu cầu, chẳng hạn là unique B-tree index phù hợp trên các cột của constraint; partial index và expression index không thể được dùng như một unique constraint thông thường theo cách này.

Quy trình triển khai cụ thể cần được kiểm thử trên phiên bản PostgreSQL và schema thực tế, đặc biệt khi bảng lớn hoặc hệ thống đang có tải ghi.

## 13. Xóa và bảo trì

Nếu unique index được tạo độc lập:

```sql
DROP INDEX ux_khach_hang_email;
```

Nếu index được tạo tự động để hỗ trợ một unique constraint, hãy xóa **constraint**:

```sql
ALTER TABLE nguoi_dung
DROP CONSTRAINT uq_nguoi_dung_email;
```

PostgreSQL sẽ loại bỏ index hỗ trợ constraint đó. Không thể tùy ý `DROP INDEX` của constraint đang được ràng buộc sử dụng mà bỏ qua việc xóa constraint.

Trước khi xóa bất kỳ unique constraint/index nào, hãy xác định:

- Ứng dụng có dựa vào tính duy nhất đó không?
- `ON CONFLICT` có dùng constraint/index này làm conflict target không?
- Khóa ngoại hoặc đối tượng khác có phụ thuộc vào tính duy nhất đó không?
- Có quy trình thay thế bảo vệ dữ liệu trước khi bỏ index không?

Xóa unique enforcement có thể làm dữ liệu trùng xuất hiện ngay khi hệ thống tiếp tục nhận ghi.

## 14. Các giới hạn của UNIQUE và unique index

Unique constraint/index chỉ bảo đảm **quy tắc so sánh được mô tả bởi khóa chỉ mục**. Nó không tự hiểu mọi quy tắc nghiệp vụ.

Ví dụ:

- “Một người chỉ được có tối đa ba tài khoản” là quy tắc đếm nhiều hàng, không phải unique trên một giá trị.
- “Không có hai lịch hẹn của cùng bác sĩ chồng lấn thời gian” cần mô hình ràng buộc khoảng hoặc cơ chế phù hợp; unique trên thời điểm bắt đầu không đủ.
- “Email duy nhất trong một tenant” cần unique ghép `(tenant_id, email)` hoặc expression/partial index tương ứng.
- “Mã phải duy nhất sau chuẩn hóa Unicode đặc biệt” cần định nghĩa rõ phép chuẩn hóa và collation, không chỉ giả định `lower()` bao quát mọi quy tắc.

PostgreSQL có các công cụ khác như exclusion constraint cho một số quy tắc không chồng lấn. Quy tắc liên quan nhiều bảng hoặc điều kiện phức tạp có thể cần thiết kế transaction, khóa hoặc mức cô lập phù hợp.

## 15. Bài thực hành tổng hợp

Các ví dụ sau dùng PostgreSQL trong database/schema thử nghiệm. Không chạy `DROP TABLE` trên dữ liệu thật.

### Bước 1 — Tạo bảng và unique constraint

```sql
CREATE TABLE san_pham_demo (
    ma_sp BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_nha_cung_cap BIGINT NOT NULL,
    ma_ngoai_he_thong VARCHAR(40) NOT NULL,
    ten_sp TEXT NOT NULL,
    CONSTRAINT uq_sp_nha_cung_cap_ma_ngoai
        UNIQUE (ma_nha_cung_cap, ma_ngoai_he_thong)
);
```

### Bước 2 — Chèn dữ liệu hợp lệ

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (10, 'A-001', 'Bàn phím'),
    (10, 'A-002', 'Chuột'),
    (20, 'A-001', 'Màn hình');
```

Mã `A-001` được phép xuất hiện ở nhà cung cấp 10 và 20 vì **tổ hợp** `(ma_nha_cung_cap, ma_ngoai_he_thong)` khác nhau.

### Bước 3 — Thử chèn trùng tổ hợp

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (10, 'A-001', 'Bàn phím phiên bản khác');
```

PostgreSQL từ chối vì tổ hợp khóa đã tồn tại.

### Bước 4 — Thử chèn cùng mã ở nhà cung cấp khác

```sql
INSERT INTO san_pham_demo
    (ma_nha_cung_cap, ma_ngoai_he_thong, ten_sp)
VALUES
    (30, 'A-001', 'Ổ cứng');
```

Thao tác hợp lệ vì nhà cung cấp 30 chưa có mã `A-001`.

### Bước 5 — Kiểm tra constraint và index

```sql
SELECT conname, contype, pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'san_pham_demo'::regclass
ORDER BY conname;

SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'san_pham_demo'
ORDER BY indexname;
```

Đối chiếu:

- Primary key có một unique index hỗ trợ.
- Unique constraint ghép có một unique index hỗ trợ.
- Không cần tạo thêm một index giống hệt trên cùng tổ hợp khóa.

## 16. Những sai lầm thường gặp

**Sai lầm 1 — “UNIQUE constraint và unique index là hai cấu trúc hoàn toàn không liên quan.”**  
Không. Trong PostgreSQL, unique constraint được thực thi bằng unique B-tree index; khác biệt chính nằm ở ý nghĩa khai báo và những khả năng đặc biệt của index độc lập.

**Sai lầm 2 — “Tạo PRIMARY KEY rồi tạo thêm UNIQUE trên cùng cột sẽ an toàn hơn.”**  
Không cần thiết nếu cùng một quy tắc. Nó có thể tạo chỉ mục trùng lặp, tăng chi phí ghi và dung lượng.

**Sai lầm 3 — “UNIQUE luôn có nghĩa cột NOT NULL.”**  
Không. Trong PostgreSQL, unique constraint mặc định cho phép nhiều `NULL`; dùng `NOT NULL` riêng nếu giá trị bắt buộc phải có.

**Sai lầm 4 — “UNIQUE(a,b) cấm a hoặc b lặp riêng lẻ.”**  
Không. Nó chỉ cấm tổ hợp `(a,b)` trùng.

**Sai lầm 5 — “SELECT kiểm tra trước khi INSERT là đủ.”**  
Không. Hai transaction đồng thời có thể cùng thấy chưa tồn tại. Unique enforcement tại database mới là lớp bảo vệ cuối cùng.

**Sai lầm 6 — “Unique index chỉ phục vụ tốc độ.”**  
Không. Nó còn từ chối các khóa trùng khi ghi.

**Sai lầm 7 — “Partial unique index tương đương UNIQUE constraint cho mọi hàng.”**  
Không. Partial index chỉ áp dụng cho những hàng thỏa predicate.

**Sai lầm 8 — “Unique index trên email tự bỏ qua chữ hoa/thường.”**  
Không mặc định. Cần chọn collation, biểu thức hoặc quy tắc chuẩn hóa phù hợp.

**Sai lầm 9 — “Có thể trì hoãn mọi unique index đến COMMIT.”**  
Không. PostgreSQL hỗ trợ trì hoãn cho unique constraint được khai báo `DEFERRABLE`; unique index độc lập không có chế độ này.

**Sai lầm 10 — “CREATE UNIQUE INDEX CONCURRENTLY chạy được trong transaction.”**  
Không. PostgreSQL không cho chạy lệnh này trong transaction block.

**Sai lầm 11 — “Nếu tạo unique index thất bại thì chắc chắn không còn đối tượng nào.”**  
Không. Một index không hợp lệ có thể còn lại sau một số lỗi tạo concurrent index; cần kiểm tra và dọn dẹp trước khi thử lại.

**Sai lầm 12 — “Mọi DBMS đều xử lý NULL trong UNIQUE giống PostgreSQL.”**  
Không. Cần kiểm tra tài liệu và kiểm thử hành vi của hệ quản trị đích.

## 17. Bài tập tự kiểm tra

**Câu 1.** `UNIQUE (email)` khác `PRIMARY KEY (email)` ở điểm cốt lõi nào?

*Gợi ý đáp án:* Primary key vừa duy nhất vừa không `NULL` và là khóa chính duy nhất của bảng; unique constraint là quy tắc duy nhất bổ sung và mặc định PostgreSQL cho phép nhiều `NULL`.

**Câu 2.** Bảng đăng ký có `UNIQUE (ma_sv, ma_hp, hoc_ky)`. Hai sinh viên khác nhau có thể đăng ký cùng học phần trong cùng kỳ không?

*Gợi ý đáp án:* Có, vì tổ hợp khóa khác nhau ở `ma_sv`.

**Câu 3.** PostgreSQL mặc định có cho phép hai hàng cùng có `email = NULL` khi cột chỉ có `UNIQUE(email)` không?

*Gợi ý đáp án:* Có. Mặc định `NULLS DISTINCT` khiến các `NULL` không bị xem là trùng; nếu không muốn vậy, dùng `NOT NULL` hoặc `NULLS NOT DISTINCT` tùy yêu cầu.

**Câu 4.** Làm thế nào ngăn `An@example.com` và `an@example.com` cùng tồn tại trong PostgreSQL?

*Gợi ý đáp án:* Tạo unique expression index trên `lower(email)` nếu quy tắc chuẩn hóa của ứng dụng phù hợp.

**Câu 5.** Hệ thống xóa mềm cần mỗi email chỉ có một tài khoản đang hoạt động. Nên dùng công cụ nào?

*Gợi ý đáp án:* Partial unique index trên `lower(email)` với predicate `WHERE da_xoa = FALSE`.

**Câu 6.** Vì sao kiểm tra `SELECT` trước `INSERT` không đủ để bảo đảm duy nhất?

*Gợi ý đáp án:* Hai transaction đồng thời có thể cùng thấy chưa tồn tại rồi cùng chèn; unique index/constraint phải kiểm tra ở tầng database.

**Câu 7.** Khi nào chọn unique constraint thay vì unique index độc lập?

*Gợi ý đáp án:* Khi quy tắc duy nhất áp dụng cho mọi hàng trên một hoặc nhiều cột thông thường và cần biểu đạt rõ trong schema.

**Câu 8.** Khi nào cần unique index độc lập?

*Gợi ý đáp án:* Khi cần uniqueness trên biểu thức hoặc chỉ một tập con hàng, ví dụ `lower(email)` hoặc partial index.

**Câu 9.** Tại sao một unique constraint `DEFERRABLE` hữu ích khi đổi chỗ hai giá trị duy nhất?

*Gợi ý đáp án:* Có thể trì hoãn kiểm tra tới cuối transaction, cho phép trạng thái trung gian tạm thời trùng nhưng trạng thái cuối cùng phải duy nhất.

**Câu 10.** Trong PostgreSQL, có thể chạy `CREATE UNIQUE INDEX CONCURRENTLY` bên trong `BEGIN ... COMMIT` không?

*Gợi ý đáp án:* Không. Lệnh phải chạy ngoài transaction block.

**Câu 11.** Một unique index ghép `(tenant_id, email)` có bảo đảm email duy nhất trên toàn hệ thống không?

*Gợi ý đáp án:* Không. Nó chỉ bảo đảm email duy nhất trong từng tenant; hai tenant khác nhau có thể dùng cùng email.

**Câu 12.** Nếu `CREATE UNIQUE INDEX CONCURRENTLY` thất bại, cần làm gì trước khi chạy lại?

*Gợi ý đáp án:* Kiểm tra trạng thái index, xác định và xử lý dữ liệu trùng, xóa index không hợp lệ nếu còn tồn tại, rồi mới thử lại.

## Tổng kết

**UNIQUE constraint** diễn đạt quy tắc toàn vẹn rằng một cột hoặc tổ hợp cột không được trùng; trong PostgreSQL, constraint này được thực thi bằng một **unique B-tree index**. **Unique index độc lập** cũng ngăn khóa trùng và phục vụ truy vấn, đồng thời hỗ trợ những quy tắc linh hoạt hơn như uniqueness trên biểu thức hoặc chỉ một tập con hàng.

Khi thiết kế, hãy phân biệt `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, khóa ghép và quy tắc `NULL`; không dựa vào kiểm tra trùng ở ứng dụng để chống ghi đồng thời. Chọn constraint cho quy tắc dữ liệu thông thường, chọn partial hoặc expression unique index khi nghiệp vụ yêu cầu, và lập kế hoạch xử lý dữ liệu trùng trước khi triển khai trên bảng đang hoạt động. Một thiết kế duy nhất đúng giúp database bảo vệ tính toàn vẹn ngay cả khi nhiều ứng dụng và transaction cùng ghi dữ liệu.
