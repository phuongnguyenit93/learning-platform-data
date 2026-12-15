# Tính bắt buộc và tùy chọn ở mỗi phía của mối quan hệ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tham gia bắt buộc** (*mandatory participation*) và **tham gia tùy chọn** (*optional participation*) trong mô hình thực thể–liên kết (ER).
2. Xác định **số lượng tối thiểu** và **số lượng tối đa** ở **từng phía** của mối quan hệ, thay vì chỉ gắn nhãn chung “một–nhiều”.
3. Đọc các ký hiệu `0..1`, `1..1`, `0..N`, `1..N` và ký pháp Crow's Foot trên sơ đồ ER.
4. Chuyển những ràng buộc mô hình hóa thành `NOT NULL`, `FOREIGN KEY`, `UNIQUE` và bảng trung gian khi phù hợp; nhận ra giới hạn của các ràng buộc SQL thông thường.
5. Phân tích ví dụ nghiệp vụ, phát hiện một mối quan hệ được thiết kế quá chặt hoặc quá lỏng và đề xuất cách kiểm soát tính toàn vẹn.

Bài thuộc chương **Mô hình thực thể** của module `DATABASE_FUNDAMENTALS`. Việc xác định tính bắt buộc và tùy chọn giúp thiết kế mô hình quan hệ và phi quan hệ có chủ đích, đặt khóa và ràng buộc toàn vẹn đúng nghĩa, đồng thời tránh lúng túng khi hiện thực hóa bằng SQL và giao dịch.

## 1. Vì sao phải hỏi “có bắt buộc tham gia không”?

Giả sử một cửa hàng có hai thực thể:

- **Khách hàng** (`KHACH_HANG`).
- **Đơn hàng** (`DON_HANG`).

Ta biết một khách hàng **có thể đặt nhiều đơn**, và mỗi đơn **thuộc về một khách hàng**. Nhưng thông tin “một–nhiều” vẫn chưa trả lời:

- Một khách mới đăng ký **chưa từng mua hàng** có hợp lệ không?
- Có cho phép tạo một đơn hàng **không có khách hàng** không?

Với quy tắc thông thường của ví dụ này, câu trả lời là **có** cho câu thứ nhất và **không** cho câu thứ hai:

| Câu hỏi | Quy tắc nghiệp vụ | Ý nghĩa mô hình |
| --- | --- | --- |
| Mỗi **khách hàng** phải có bao nhiêu **đơn hàng**? | Có thể chưa có, về sau có nhiều. | **0..N** đơn hàng trên một khách hàng. |
| Mỗi **đơn hàng** phải gắn với bao nhiêu **khách hàng**? | Đúng một. | **1..1** khách hàng trên một đơn hàng. |

Mối quan hệ này **tùy chọn ở chiều khách hàng → đơn hàng**, nhưng **bắt buộc ở chiều đơn hàng → khách hàng**. Không có gì mâu thuẫn: đây là **hai ràng buộc độc lập**.

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "dat"
```

Đọc sơ đồ: mỗi `DON_HANG` thuộc **đúng một** `KHACH_HANG`; mỗi `KHACH_HANG` có **không hoặc nhiều** `DON_HANG`.

> Quy tắc quan trọng nhất: **Không hỏi “quan hệ này bắt buộc hay tùy chọn?” như thể chỉ có một câu trả lời chung. Hãy hỏi riêng cho mỗi phía: một đối tượng ở phía này cần liên kết với tối thiểu bao nhiêu đối tượng ở phía kia?**

## 2. Hai con số của mỗi phía: tối thiểu và tối đa

Với hai loại thực thể `A` và `B`, đối với **mỗi** thực thể `A`, ta hỏi:

1. Nó có thể liên kết với **ít nhất bao nhiêu** thực thể `B`?
2. Nó có thể liên kết với **nhiều nhất bao nhiêu** thực thể `B`?

Ta ký hiệu phạm vi dưới dạng **`min..max`**. Tương tự, đặt lại đúng hai câu hỏi cho **mỗi thực thể `B`** ở chiều ngược lại.

### 2.1. Giá trị tối thiểu

- **`min = 0` — tùy chọn:** một thực thể được phép tồn tại mà **chưa liên kết** với thực thể phía bên kia.
- **`min = 1` — bắt buộc:** mọi thực thể thuộc phạm vi quy tắc phải có **ít nhất một liên kết hợp lệ**.

Trong ERD ở mức nhập môn, số tối thiểu thường là `0` hoặc `1`. Một nghiệp vụ đặc biệt có thể yêu cầu tối thiểu `2` hay `3` liên kết; khi đó cần ghi rõ bằng quy tắc hoặc ký pháp hỗ trợ, thay vì ép mọi trường hợp vào hai nhãn “tùy chọn/bắt buộc”.

### 2.2. Giá trị tối đa

- **`max = 1`:** một thực thể được liên kết với nhiều nhất **một** thực thể phía kia.
- **`max = N` hoặc `*`:** một thực thể được liên kết với **nhiều** thực thể phía kia, không nhất thiết vô hạn mà là không giới hạn ở mức mô hình cơ bản.

Số tối đa có thể có giới hạn nghiệp vụ cụ thể (ví dụ tối đa 5 tài khoản phụ), nhưng `N` trong ERD thường chỉ có nghĩa **nhiều**, không hứa hẹn một con số giới hạn cố định.

| Ký hiệu | Cách đọc | Tính tham gia | Số liên kết tối đa |
| --- | --- | --- | --- |
| `0..1` | Không hoặc một. | Tùy chọn. | Một. |
| `1..1` | Đúng một. | Bắt buộc. | Một. |
| `0..N` | Không hoặc nhiều. | Tùy chọn. | Nhiều. |
| `1..N` | Một hoặc nhiều. | Bắt buộc. | Nhiều. |

**Đừng nhầm tính bắt buộc với lực lượng tối đa.** Hai quan hệ cùng loại `1:N` theo phân loại tổng quát có thể khác hẳn nhau ở đầu **0** hay **1**.

## 3. Đọc đúng hai đầu trên sơ đồ Crow's Foot

Ký pháp *Crow's Foot* thường biểu diễn số tối thiểu và tối đa bằng ký hiệu đặt **sát đầu liên kết**:

| Ký hiệu tại một đầu | Ý nghĩa | Cách diễn đạt |
| --- | --- | --- |
| `o|` | `0..1` | Tùy chọn, tối đa một. |
| `||` | `1..1` | Bắt buộc, đúng một. |
| `o{` hoặc dạng đối xứng `}o` | `0..N` | Tùy chọn, nhiều. |
| `|{` hoặc dạng đối xứng `}|` | `1..N` | Bắt buộc, một hoặc nhiều. |

Trong bảng, `o` là dấu vòng tròn chỉ mức tối thiểu **0**; `|` là vạch chỉ mức **1**; dấu “chân quạ” chỉ **nhiều**. Hình thể ký hiệu có thể khác đôi chút giữa công cụ vẽ; hãy đối chiếu chú giải của công cụ.

**Quy tắc đọc đầu mút:** Ký hiệu nằm **gần thực thể `B`** cho biết **một thực thể `A` liên kết với bao nhiêu `B`**; ký hiệu gần `A` cho biết **một `B` liên kết với bao nhiêu `A`**.

Ví dụ:

```mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "dat"
    NGUOI ||--o| HO_CHIEU_HIEN_HANH : "so_huu"
```

Đọc từng phía:

- `KHACH_HANG ||--o{ DON_HANG`: mỗi khách có **0..N đơn**, mỗi đơn có **1..1 khách**.
- `NGUOI ||--o| HO_CHIEU_HIEN_HANH`: mỗi người có **0..1 hộ chiếu hiện hành** và mỗi hộ chiếu trong mô hình có **1..1 chủ sở hữu**. Đây là **giả định nghiệp vụ của ví dụ**, không phải phát biểu pháp lý đúng ở mọi quốc gia hay cho hộ chiếu lịch sử.

### 3.1. Vì sao thường đọc nhầm?

Người mới học dễ nhìn dấu chân quạ gần `DON_HANG` rồi kết luận “đơn hàng có nhiều khách”. Thực tế dấu đó cho biết **một khách hàng có bao nhiêu đơn hàng**, không phải **một đơn có bao nhiêu khách**.

Mẹo đọc: bắt đầu ở một hộp, nói câu **“mỗi [hộp đang đứng] có ... [hộp còn lại]”**, rồi đọc ký hiệu **gần hộp còn lại**. Tiếp theo đi ngược chiều và làm lại.

## 4. Tính bắt buộc là quy tắc của nghiệp vụ, không phải số dòng hiện tại

Một bảng khách hàng có 1.000 khách, hiện tại cả 1.000 đều có đơn hàng. Điều đó **không chứng minh** tham gia của khách vào đơn hàng là bắt buộc. Ngày mai, khách mới tạo tài khoản có thể chưa có đơn.

Ngược lại, một quy tắc `1..N` có thể chưa được dữ liệu mẫu thể hiện đúng do dữ liệu cũ thiếu nhất quán; nhiệm vụ thiết kế là phát hiện và ngăn trạng thái không hợp lệ.

Phải hỏi **các trạng thái được phép** trong toàn bộ vòng đời thực thể:

1. Một thực thể có được tạo **trước khi** liên kết không?
2. Có được **tạm thời chưa có** liên kết trong trạng thái nháp/đang xử lý không?
3. Có cho phép **xóa liên kết cuối cùng** không?
4. Khi thực thể bên kia bị xóa hoặc ngừng hoạt động, liên kết còn được tính là hợp lệ không?
5. Quy tắc áp dụng cho **mọi bản ghi** hay chỉ bản ghi có trạng thái cụ thể, như `da_kich_hoat`?

Ví dụ “một lớp học phải có ít nhất một học viên” có thể chỉ đúng khi lớp đã **khai giảng**. Lớp đang tuyển sinh chưa có học viên vẫn là trạng thái hợp lệ. Nếu bỏ qua vòng đời, mô hình `1..N` áp dụng cho **mọi lớp** sẽ quá chặt và gây khó cho bước tạo lớp.

## 5. Một–nhiều: bắt buộc ở con, tùy chọn ở cha

Đây là tình huống thường gặp nhất khi chuyển ERD sang cơ sở dữ liệu quan hệ.

**Quy tắc:**

- Mỗi **đơn hàng** phải thuộc đúng **một khách hàng**: `1..1`.
- Một **khách hàng** được phép có **không hoặc nhiều đơn hàng**: `0..N`.

Trong PostgreSQL:

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL UNIQUE,
    ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    ngay_dat DATE NOT NULL DEFAULT CURRENT_DATE,
    tong_tien NUMERIC(14, 2) NOT NULL CHECK (tong_tien >= 0),
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE RESTRICT
);
```

Giải thích từng ràng buộc:

- `FOREIGN KEY` bảo đảm giá trị `don_hang.khach_hang_id` **khớp với khách đang tồn tại**.
- `NOT NULL` bảo đảm **mỗi đơn phải chỉ định khách**, không bỏ trống.
- Không đặt `UNIQUE` trên `don_hang.khach_hang_id`, vì **một khách được có nhiều đơn**.
- Không có điều kiện nào bắt buộc một khách phải xuất hiện trong `don_hang`; như vậy phía khách → đơn là **tùy chọn**.
- `ON DELETE RESTRICT` không cho xóa khách còn đơn, bảo vệ lịch sử tham chiếu theo lựa chọn của ví dụ.

Thử tạo khách chưa có đơn:

```sql
INSERT INTO khach_hang (ma_khach, ten)
VALUES ('KH-01', 'Nguyễn An');

-- Khách KH-01 tồn tại dù chưa có hàng nào trong don_hang: hợp lệ.
SELECT k.ma_khach, COUNT(d.id) AS so_don
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.khach_hang_id = k.id
WHERE k.ma_khach = 'KH-01'
GROUP BY k.id, k.ma_khach;
-- so_don = 0
```

Thử tạo đơn có khách:

```sql
INSERT INTO don_hang (khach_hang_id, tong_tien)
SELECT id, 250000.00
FROM khach_hang
WHERE ma_khach = 'KH-01';
```

Nếu `ma_khach` không tồn tại, `INSERT ... SELECT` có thể thêm **0 hàng** chứ không báo lỗi khóa ngoại; ứng dụng phải kiểm tra số hàng thêm khi cần bảo đảm tạo đơn. Với `INSERT ... VALUES (999999, ...)` và không có khách `id=999999`, FK sẽ từ chối bản ghi.

### 5.1. Nếu mối liên hệ của đơn tới khách là tùy chọn?

Một số hệ thống có thể chấp nhận đơn đặt tại quầy **chưa xác định khách**, khi đó quy tắc là mỗi đơn liên kết `0..1` khách:

```sql
-- Minh họa thiết kế cột FK tùy chọn; không phải lệnh ALTER bảng trên.
khach_hang_id BIGINT NULL REFERENCES khach_hang(id)
```

`NULL` cho phép “không có liên kết” theo nghĩa dữ liệu; **giá trị khác `NULL` vẫn phải tham chiếu khách tồn tại**. Tính tùy chọn không có nghĩa được lưu một ID bất kỳ không tồn tại.

## 6. Một–một: kiểm tra tính tùy chọn ở cả hai phía

Giả sử hệ thống quản lý **người** và **hộ chiếu đang có hiệu lực** theo một quy tắc đơn giản hóa:

- Mỗi người được có **0 hoặc 1** hộ chiếu hiện hành.
- Mỗi hộ chiếu hiện hành phải thuộc **đúng 1** người.

Vì vậy đây là quan hệ `0..1` theo chiều người → hộ chiếu, và `1..1` theo chiều hộ chiếu → người.

```mermaid
erDiagram
    NGUOI ||--o| HO_CHIEU_HIEN_HANH : "so_huu"
```

Cách hiện thực hóa trên PostgreSQL:

```sql
CREATE TABLE nguoi (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE ho_chieu_hien_hanh (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nguoi_id BIGINT NOT NULL UNIQUE,
    so_ho_chieu VARCHAR(30) NOT NULL UNIQUE,
    ngay_het_han DATE NOT NULL,
    FOREIGN KEY (nguoi_id)
        REFERENCES nguoi(id)
        ON DELETE RESTRICT
);
```

Ở đây:

- `ho_chieu_hien_hanh.nguoi_id NOT NULL` + FK: mỗi hộ chiếu **phải có một người đang tồn tại**.
- `UNIQUE (nguoi_id)`: một người **không thể được gán hai hộ chiếu hiện hành** trong bảng.
- Không có ràng buộc bảo đảm mọi người **phải có** hộ chiếu; người chưa có hộ chiếu vẫn hợp lệ.

### 6.1. Hai phía cùng tùy chọn (`0..1` ↔ `0..1`)

Ví dụ nghiệp vụ cho phép hai loại hồ sơ độc lập, mỗi loại tồn tại trước khi được ghép đôi, mỗi hồ sơ ghép với tối đa một hồ sơ phía kia. Khi đó cả hai phía đều **có thể không liên kết**.

Có nhiều cách triển khai: bảng liên kết với hai khóa ngoại `NOT NULL UNIQUE`, hoặc một cột FK `NULL UNIQUE` ở một phía, tùy vòng đời và nhu cầu liên kết. Nếu dùng bảng liên kết, mỗi **hàng liên kết** vẫn cần hai khóa ngoại hợp lệ; điều này không làm hai loại hồ sơ tự nhiên trở thành bắt buộc phải có liên kết.

### 6.2. Hai phía cùng bắt buộc (`1..1` ↔ `1..1`)

Nếu **mọi `A` phải có đúng một `B`** và **mọi `B` phải có đúng một `A`**, thêm `NOT NULL UNIQUE REFERENCES` ở bảng `B` **mới bảo đảm B phải có A, A có tối đa một B**; nó **chưa bảo đảm A phải có B**.

Các phương án cần cân nhắc:

- Nếu hai thực thể luôn được tạo/xóa cùng nhau, có cùng vòng đời và không có lý do tách biệt, **gộp thành một bảng** có thể đơn giản hơn.
- Nếu phải tách, cần thiết kế cơ chế bảo đảm tồn tại ở **cả hai chiều**, có thể gồm các ràng buộc thích hợp, giao dịch, quy trình tạo cặp nguyên tử và kiểm soát tính toàn vẹn bổ sung. FK một chiều thông thường không tự giải quyết yêu cầu này.
- Nếu có trạng thái **nháp**, có thể chỉ bắt buộc đủ cặp khi chuyển sang **kích hoạt**, thay vì ép ở thời điểm tạo hàng đầu tiên.

Không nên thiết kế hai khóa ngoại vòng tròn chỉ vì muốn “hai bên đều bắt buộc” mà chưa xác định thứ tự tạo, xử lý xóa và khả năng trì hoãn kiểm tra.

## 7. Một–nhiều: yêu cầu cha phải có ít nhất một con

Đổi ví dụ thành:

- Mỗi **thành viên** phải thuộc đúng một **nhóm**: `1..1`.
- Mỗi **nhóm đang hoạt động** phải có ít nhất một **thành viên**: `1..N`.

Về mặt mô hình ER cho nhóm đang hoạt động:

```mermaid
erDiagram
    NHOM ||--|{ THANH_VIEN : "gom"
```

Điểm tinh tế: `THANH_VIEN.nhom_id NOT NULL REFERENCES NHOM(id)` chỉ bảo đảm **thành viên có nhóm**. Nó **không bảo đảm nhóm có thành viên**.

```sql
CREATE TABLE nhom (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'nhap'
        CHECK (trang_thai IN ('nhap', 'hoat_dong'))
);

CREATE TABLE thanh_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nhom_id BIGINT NOT NULL REFERENCES nhom(id) ON DELETE RESTRICT,
    ten TEXT NOT NULL
);
```

Với lược đồ này, câu lệnh sau **hợp lệ**:

```sql
INSERT INTO nhom (ten, trang_thai)
VALUES ('Nhóm dự án A', 'hoat_dong');
-- Lúc này nhóm vẫn có thể có 0 thành viên.
```

`NOT NULL`, `FOREIGN KEY` và `CHECK` **chưa kiểm soát được** quy tắc “nhóm đang hoạt động phải có ít nhất một thành viên”. Quy tắc này đòi hỏi kiểm tra **sự tồn tại của hàng phía con**.

### 7.1. Quy tắc toàn vẹn đa hàng phải được thiết kế riêng

Cách tiếp cận tùy quy mô và DBMS:

1. Cho phép tạo nhóm ở trạng thái **`nhap`** khi chưa có thành viên.
2. Khi **kích hoạt nhóm**, kiểm tra nhóm có ít nhất một thành viên trong một giao dịch; nếu không, từ chối chuyển trạng thái.
3. Khi **xóa hoặc chuyển thành viên cuối** ra khỏi nhóm đang hoạt động, ngăn thao tác hoặc chuyển nhóm về trạng thái phù hợp.
4. Thiết kế khóa và đồng thời để các giao dịch cạnh tranh không cùng vượt qua kiểm tra bằng các lần `SELECT` đơn lẻ; có thể cần khóa, mức cô lập hoặc trigger/constraint trigger tùy DBMS.

Một truy vấn phát hiện nhóm hoạt động nhưng không có thành viên:

```sql
SELECT n.id, n.ten
FROM nhom AS n
WHERE n.trang_thai = 'hoat_dong'
  AND NOT EXISTS (
      SELECT 1
      FROM thanh_vien AS tv
      WHERE tv.nhom_id = n.id
  );
```

Đây là **truy vấn phát hiện vi phạm**, chưa phải ràng buộc tự động. Chỉ chạy truy vấn khi kích hoạt nhóm nhưng không kiểm soát thao tác xóa/chuyển thành viên **vẫn có thể bỏ lọt vi phạm** về sau.

> **Giới hạn cần nhớ:** `FOREIGN KEY` thông thường kiểm tra từ **bản ghi tham chiếu** đến **bản ghi được tham chiếu**. Nó không tự yêu cầu mỗi bản ghi được tham chiếu phải có ít nhất một bản ghi tham chiếu.

## 8. Nhiều–nhiều: tùy chọn và bắt buộc vẫn là hai câu hỏi riêng

Ví dụ:

- Một **sinh viên** có thể **chưa đăng ký học phần nào**, hoặc đăng ký nhiều học phần: `0..N`.
- Một **học phần** có thể **chưa có sinh viên**, hoặc được nhiều sinh viên đăng ký: `0..N`.

Ở mức khái niệm, đây là quan hệ nhiều–nhiều **tùy chọn ở cả hai phía**.

```mermaid
erDiagram
    SINH_VIEN }o--o{ HOC_PHAN : "dang_ky"
```

Trong thiết kế quan hệ, ta thường chuyển liên kết nhiều–nhiều thành **bảng trung gian/associative entity**:

```sql
CREATE TABLE sinh_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE hoc_phan (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE dang_ky (
    sinh_vien_id BIGINT NOT NULL REFERENCES sinh_vien(id),
    hoc_phan_id BIGINT NOT NULL REFERENCES hoc_phan(id),
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE,
    PRIMARY KEY (sinh_vien_id, hoc_phan_id)
);
```

Mỗi hàng `dang_ky` bắt buộc trỏ tới **một sinh viên có thật** và **một học phần có thật**, vì hai cột FK đều `NOT NULL`. Nhưng:

- Một sinh viên **không có hàng `dang_ky` nào** vẫn hợp lệ.
- Một học phần **không có hàng `dang_ky` nào** vẫn hợp lệ.
- `PRIMARY KEY (sinh_vien_id, hoc_phan_id)` chỉ bảo đảm **mỗi cặp xuất hiện tối đa một lần**, theo giả định nghiệp vụ của ví dụ.

Nếu sinh viên được học lại cùng học phần ở nhiều học kỳ, khóa chính phải bao gồm học kỳ/lần học hoặc thiết kế một định danh phù hợp. Nếu học phần chỉ được mở khi có tối thiểu một sinh viên, cần quy tắc vận hành ngoài hai FK như phần 7.

### 8.1. Nhiều–nhiều với tối thiểu một ở một hoặc hai phía

Xét các quy tắc có thể có:

| Chiều sinh viên → học phần | Chiều học phần → sinh viên | Ý nghĩa |
| --- | --- | --- |
| `0..N` | `0..N` | Hai phía đều cho phép chưa liên kết. |
| `1..N` | `0..N` | Mỗi sinh viên trong phạm vi phải học ít nhất một học phần; học phần có thể chưa có ai. |
| `0..N` | `1..N` | Sinh viên có thể chưa học; mỗi học phần thuộc phạm vi phải có ít nhất một sinh viên. |
| `1..N` | `1..N` | Mọi thực thể ở cả hai phía đều cần ít nhất một liên kết. |

Việc bảng trung gian có hai FK `NOT NULL` **không biến** cả hai phía thành `1..N`. Nó chỉ bảo đảm rằng **một hàng liên kết đã tồn tại** không được trỏ tới sinh viên/học phần bị thiếu.

## 9. Ranh giới giữa mô hình ER và ràng buộc SQL

Một mối quan hệ trên ERD là **phát biểu về nghiệp vụ**. Cơ sở dữ liệu cần chọn một cấu trúc và ràng buộc để bảo vệ phát biểu đó. Không phải mọi điều kiện trong ERD đều chuyển thành một ràng buộc SQL đơn giản.

| Yêu cầu nghiệp vụ | Cách hiện thực hóa thường gặp | Điều kiện/giới hạn |
| --- | --- | --- |
| Mỗi đơn phải thuộc một khách có thật. | `don_hang.khach_hang_id NOT NULL REFERENCES khach_hang(id)`. | Chặn thiếu và tham chiếu không tồn tại. |
| Mỗi đơn có thể không gắn khách. | FK cho phép `NULL`. | Giá trị không `NULL` vẫn phải khớp khách có thật. |
| Mỗi người có tối đa một hồ chiếu hiện hành. | `ho_chieu.nguoi_id UNIQUE`. | Quy tắc “hiện hành” phải được mô hình hóa đúng; NULL có ngữ nghĩa riêng theo DBMS. |
| Mỗi hộ chiếu phải thuộc một người. | `ho_chieu.nguoi_id NOT NULL REFERENCES nguoi(id)`. | Khác với bắt buộc mỗi người có hộ chiếu. |
| Mỗi nhóm đang hoạt động có ít nhất một thành viên. | Kiểm tra `EXISTS` cùng cơ chế giao dịch/trigger phù hợp. | FK từ thành viên đến nhóm **không đủ**. |
| Mỗi học viên đăng ký tối đa một lần mỗi học phần. | `PRIMARY KEY`/`UNIQUE` trên cặp khóa trong bảng liên kết. | Cần xem trường hợp học lại theo kỳ. |
| Mỗi sinh viên phải đăng ký ít nhất một môn. | Quy tắc đa hàng, có thể theo trạng thái hoặc thời điểm chốt. | Không được bảo đảm bởi FK từ bảng đăng ký. |

### 9.1. `NOT NULL` không phải luôn là “tham gia bắt buộc” của toàn bộ quan hệ

Một `NOT NULL` trên cột `khach_hang_id` biểu diễn việc **mỗi hàng đơn hàng phải có một giá trị khóa khách**. Nhưng câu “mỗi khách phải có đơn” là điều kiện **trên tập hàng đơn hàng liên quan**, không thể suy ra từ `NOT NULL` đó.

Ở bảng liên kết, các cột FK `NOT NULL` biểu diễn **một hàng liên kết có đầy đủ hai đầu**, chứ không nói mỗi thực thể trong từng bảng cha phải xuất hiện trong bảng liên kết.

### 9.2. `UNIQUE` kiểm soát tối đa, không kiểm soát tối thiểu

`UNIQUE (nguoi_id)` trong bảng hộ chiếu bảo đảm một người có **nhiều nhất một** hộ chiếu hiện hành; nó không bảo đảm mỗi người có **ít nhất một**. Trái lại, nếu bỏ `UNIQUE`, một người có thể có nhiều hàng hộ chiếu, trừ khi quy tắc khác giới hạn.

Ở PostgreSQL, cột `UNIQUE` cho phép `NULL` theo ngữ nghĩa mặc định; vì vậy với quan hệ bắt buộc phía hộ chiếu → người, vẫn cần `NOT NULL`. Những DBMS khác có quy tắc riêng về `NULL` và `UNIQUE`.

### 9.3. `ON DELETE` phản ánh vòng đời liên kết

Khi bảng con tham chiếu bảng cha:

- `ON DELETE RESTRICT` hoặc `NO ACTION` thường **ngăn xóa cha** nếu còn con tham chiếu hợp lệ, với khác biệt thời điểm kiểm tra tùy DBMS.
- `ON DELETE CASCADE` xóa các hàng con tương ứng khi xóa cha; chỉ phù hợp nếu việc xóa theo dây chuyền đúng nghiệp vụ.
- `ON DELETE SET NULL` bỏ liên kết bằng cách chuyển FK sang `NULL`; cơ chế này **không phù hợp với FK `NOT NULL`** khi có hàng cần cập nhật.

`SET NULL` thể hiện rằng **bản ghi con có thể tiếp tục sống khi không còn liên kết**; nếu mô hình nói một bản ghi con luôn phải có cha, `SET NULL` và `NOT NULL` sẽ xung đột về ý nghĩa.

Việc xóa mềm, ví dụ `deleted_at` được đặt giá trị, **không phải xóa bản ghi**. Hàng cha vẫn tồn tại nên FK có thể vẫn hợp lệ, dù nghiệp vụ coi nó là “không còn hoạt động”. Cần xác định quy tắc tham gia đang nói về **tồn tại vật lý** hay **đang hoạt động**.

## 10. Bốn bước phân tích mối quan hệ trước khi vẽ ERD

Áp dụng phương pháp sau cho bất kỳ cặp thực thể `A` và `B`:

### Bước 1: Viết một câu cho mỗi chiều

Ví dụ:

1. “Một **khách hàng** có thể có **bao nhiêu đơn hàng**?”
2. “Một **đơn hàng** có thể thuộc **bao nhiêu khách hàng**?”

Không dùng một câu mơ hồ như “khách và đơn là một–nhiều” rồi bỏ qua chiều ngược lại.

### Bước 2: Xác định số tối thiểu

Hỏi “được phép là **0** không?” Nếu có thì là **tùy chọn**; nếu không, tối thiểu thường là **1**. Kiểm tra trạng thái mới tạo, chưa kích hoạt, đã hủy và dữ liệu lịch sử.

### Bước 3: Xác định số tối đa

Hỏi “được phép là **2** hoặc nhiều hơn không?” Nếu không, số tối đa là **1**; nếu có, thường ghi **N**. Nếu có giới hạn cụ thể theo hợp đồng nghiệp vụ, ghi rõ trong tài liệu thay vì giả định dấu chân quạ có thể diễn tả giới hạn số đó.

### Bước 4: Đối chiếu cách lưu và ràng buộc

Làm rõ:

- Quan hệ sẽ dùng **FK trong bảng con** hay **bảng liên kết**?
- Cột FK có được `NULL` không? Có `UNIQUE` không?
- FK chỉ bảo đảm **hàng con có cha** hay còn cần kiểm tra **cha có con**?
- Các thay đổi `INSERT`, `UPDATE`, `DELETE` và trạng thái nghiệp vụ nào có thể làm vi phạm giới hạn?
- Cần transaction, kiểm tra đa hàng, trigger hoặc quy trình kích hoạt không?

## 11. Phân tích tình huống: quản lý dự án

Một nền tảng quản lý công việc có ba thực thể:

- `DU_AN`: dự án có thể được tạo trước khi có công việc.
- `CONG_VIEC`: mỗi công việc luôn thuộc một dự án, có thể chưa được giao cho ai.
- `NHAN_VIEN`: nhân viên có thể chưa nhận công việc; một nhân viên có thể được giao nhiều công việc.

### 11.1. Mô hình ER

```mermaid
erDiagram
    DU_AN ||--o{ CONG_VIEC : "co"
    NHAN_VIEN o|--o{ CONG_VIEC : "duoc_giao"
```

Đọc thành **bốn câu**:

1. Mỗi **dự án** có `0..N` **công việc**.
2. Mỗi **công việc** thuộc `1..1` **dự án**.
3. Mỗi **nhân viên** được giao `0..N` **công việc**.
4. Mỗi **công việc** được giao cho `0..1` **nhân viên**.

Đây là hai quan hệ `1:N` theo mức tối đa, nhưng khác nhau ở **tính bắt buộc của công việc → phía còn lại**.

### 11.2. Chuyển thành cấu trúc bảng

```sql
-- PostgreSQL: ví dụ độc lập
CREATE TABLE du_an (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE nhan_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE cong_viec (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    du_an_id BIGINT NOT NULL
        REFERENCES du_an(id) ON DELETE RESTRICT,
    nguoi_phu_trach_id BIGINT
        REFERENCES nhan_vien(id) ON DELETE SET NULL,
    ten TEXT NOT NULL
);
```

- `du_an_id NOT NULL`: công việc không được thiếu dự án.
- `nguoi_phu_trach_id` **cho phép `NULL`**: công việc chưa giao cho ai vẫn hợp lệ.
- Không đặt `UNIQUE` lên `du_an_id` hoặc `nguoi_phu_trach_id`: một dự án/nhân viên có thể liên quan nhiều công việc.
- Dự án và nhân viên đều được tạo khi chưa có công việc, nên phía dự án → công việc và nhân viên → công việc đều **tùy chọn**.
- `ON DELETE SET NULL` cho người phụ trách phù hợp với yêu cầu công việc vẫn tồn tại khi nhân viên bị xóa khỏi bảng. Với dự án, `RESTRICT` ngăn xóa khi còn công việc.

### 11.3. Kiểm thử tư duy với các thao tác

| Thao tác | Hợp lệ theo thiết kế? | Vì sao? |
| --- | --- | --- |
| Tạo dự án chưa có công việc. | Có. | Dự án có `0..N` công việc. |
| Tạo công việc `du_an_id = NULL`. | Không. | Vi phạm `NOT NULL`. |
| Tạo công việc trỏ tới dự án không tồn tại. | Không. | Vi phạm `FOREIGN KEY`. |
| Tạo công việc `nguoi_phu_trach_id = NULL`. | Có. | Liên kết phân công tùy chọn. |
| Giao mười công việc cho cùng một nhân viên. | Có. | Không có `UNIQUE` hạn chế phía người phụ trách. |
| Xóa nhân viên đang có công việc. | Có thể. | Theo `SET NULL`, công việc được giữ và bỏ liên kết nếu không có ràng buộc khác cản trở. |
| Xóa dự án vẫn còn công việc. | Không. | `ON DELETE RESTRICT` ngăn mất đích tham chiếu. |

**Giả định cần ghi rõ:** Nếu một công việc có thể do **nhiều nhân viên cùng phụ trách**, mô hình `0..1` người phụ trách trên công việc đã sai. Khi đó cần quan hệ nhiều–nhiều và một bảng phân công riêng.

## 12. Lỗi mô hình hóa thường gặp

**Lỗi 1 — Coi `1:N` tự động có nghĩa “phía một bắt buộc có phía nhiều”.**  
Không đúng. `1:N` chỉ mô tả phần số tối đa. Một khách có `0..N` đơn và một nhóm có `1..N` thành viên đang hoạt động là hai ràng buộc khác nhau.

**Lỗi 2 — Đọc nhầm ký hiệu ở đầu mút.**  
Dấu chân quạ gần bảng đơn hàng nói về số đơn trên **mỗi khách**, không nói về số khách trên mỗi đơn.

**Lỗi 3 — Cho FK nullable nhưng mô hình yêu cầu con phải có cha.**  
`FOREIGN KEY` một cột thường chấp nhận `NULL`. Muốn bắt buộc cần `NOT NULL` phối hợp với FK.

**Lỗi 4 — Cho rằng `NOT NULL REFERENCES` bảo đảm cha có ít nhất một con.**  
Ràng buộc này chỉ bắt buộc **mỗi con có cha**, không cấm tạo cha chưa có con.

**Lỗi 5 — Dùng `UNIQUE` để giải quyết yêu cầu “ít nhất một”.**  
`UNIQUE` bảo vệ **nhiều nhất một**, không bảo vệ **ít nhất một**.

**Lỗi 6 — Đặt cả hai phía bắt buộc mà không xét vòng đời tạo dữ liệu.**  
Cần giải thích lúc tạo cặp liên kết, trạng thái nháp, thời điểm kiểm tra và cách xóa/chuyển liên kết cuối cùng.

**Lỗi 7 — Đồng nhất thực thể đang tồn tại với thực thể đang hoạt động.**  
FK thông thường vẫn thấy hàng đã xóa mềm. Một quy tắc “chỉ được gắn với khách hoạt động” cần kiểm tra nghiệp vụ bổ sung.

**Lỗi 8 — Nhìn dữ liệu hiện tại để quyết định tối thiểu.**  
Việc mọi nhóm hiện có ít nhất một thành viên chưa chứng minh nhóm mới không được phép chưa có thành viên.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Mỗi đơn hàng có đúng một khách; khách được tồn tại mà chưa đặt đơn. Hãy xác định `min..max` ở cả hai chiều.

*Gợi ý đáp án:* Khách → đơn: `0..N`; đơn → khách: `1..1`.

**Câu 2.** `HO_CHIEU.nguoi_id BIGINT NOT NULL UNIQUE REFERENCES NGUOI(id)` bảo vệ được những gì? Có bảo đảm mọi người đều có hộ chiếu không?

*Gợi ý đáp án:* Mỗi hộ chiếu phải trỏ tới người tồn tại; mỗi người tối đa một hộ chiếu trong bảng. Không bảo đảm mọi người đều có hộ chiếu.

**Câu 3.** Một lớp học trạng thái nháp được phép có 0 học viên, nhưng sau khi khai giảng phải có ít nhất 1. Nên vẽ một ràng buộc `1..N` áp dụng cho toàn bộ lớp hay mô tả theo trạng thái?

*Gợi ý đáp án:* Phải ghi rõ phạm vi/vòng đời: lớp nháp có thể `0..N`; lớp đã khai giảng cần `1..N`, hoặc thiết kế quy tắc chuyển trạng thái và duy trì ràng buộc phù hợp.

**Câu 4.** Bảng `DANG_KY(sinh_vien_id NOT NULL REFERENCES ..., hoc_phan_id NOT NULL REFERENCES ...)` đã đủ để bảo đảm mỗi sinh viên học ít nhất một học phần chưa?

*Gợi ý đáp án:* Chưa. Mỗi **hàng đăng ký** phải có sinh viên/học phần hợp lệ; sinh viên hoàn toàn có thể chưa xuất hiện trong `DANG_KY`.

**Câu 5.** Khi một công việc được phép không có người phụ trách, nên dùng `nguoi_phu_trach_id BIGINT NULL REFERENCES nhan_vien(id)` hay `NOT NULL`?

*Gợi ý đáp án:* Dùng cột cho phép `NULL` để biểu diễn `0..1` người phụ trách, nếu quy tắc nghiệp vụ như đã nêu.

**Câu 6.** Nếu muốn một nhân viên phụ trách tối đa một công việc tại một thời điểm, thay đổi nào có thể cần thiết?

*Gợi ý đáp án:* Một ràng buộc duy nhất phù hợp trên người phụ trách **trong phạm vi công việc đang hoạt động**. Không nhất thiết là `UNIQUE` đơn giản nếu hệ thống lưu lịch sử phân công; có thể cần chỉ mục duy nhất có điều kiện hoặc mô hình lịch sử khác.

**Câu 7.** Vì sao một trigger kiểm tra nhóm có thành viên ngay lúc `INSERT nhom` có thể gây khó cho việc tạo nhóm mới cùng thành viên?

*Gợi ý đáp án:* Ngay sau khi tạo nhóm, thành viên chưa được thêm. Có thể cần trạng thái nháp, quy trình tạo nguyên tử, hoặc thời điểm kiểm tra phù hợp; đồng thời kiểm soát việc xóa thành viên cuối cùng.

## Tổng kết

**Tính bắt buộc hay tùy chọn là thuộc tính của từng chiều tham gia vào mối quan hệ**, được biểu diễn bằng **số lượng tối thiểu**: `0` nghĩa là tùy chọn; `1` nghĩa là bắt buộc. **Số lượng tối đa** (`1` hay `N`) là chiều thông tin độc lập. Vì vậy phải xác định riêng `min..max` cho **mỗi phía**, không chỉ gọi quan hệ là một–một, một–nhiều hay nhiều–nhiều.

Khi chuyển ERD sang cơ sở dữ liệu, `NOT NULL` kết hợp `FOREIGN KEY` thường bảo vệ việc **mỗi hàng con phải có hàng cha**; `UNIQUE` có thể bảo vệ giới hạn **tối đa một**; bảng liên kết biểu diễn nhiều–nhiều. Ngược lại, yêu cầu **mỗi hàng cha phải có ít nhất một hàng con** thường cần cơ chế kiểm tra đa hàng hoặc quy trình nghiệp vụ bổ sung. Đó là mối nối giữa mô hình thực thể, ràng buộc toàn vẹn, SQL và vận hành dữ liệu nhất quán.
