# Siêu khóa, khóa ứng viên, khóa chính và khóa thay thế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **siêu khóa (superkey)**, **khóa ứng viên (candidate key)**, **khóa chính (primary key)** và **khóa thay thế (alternate key)** trong mô hình quan hệ.
2. Kiểm tra hai điều kiện **duy nhất** và **tối thiểu** để xác định khóa ứng viên; nhận biết khóa ghép và các tập thuộc tính chỉ là siêu khóa.
3. Phân biệt **alternate key** với **surrogate key (khóa đại diện/khóa nhân tạo)**, hai thuật ngữ đôi khi bị dịch lẫn trong tiếng Việt.
4. Diễn đạt các khóa bằng SQL với `PRIMARY KEY`, `UNIQUE` và `NOT NULL`; hiểu các giới hạn liên quan đến `NULL` và khóa ngoại.
5. Chọn khóa phù hợp với quy tắc nghiệp vụ, khả năng thay đổi dữ liệu, tính toàn vẹn và chi phí vận hành lâu dài.

Bài thuộc chương **Khóa và định danh** trong module `DATABASE_FUNDAMENTALS`. Khái niệm khóa là nền tảng để thiết kế bảng, kiểm soát trùng lặp, liên kết dữ liệu qua khóa ngoại, chuẩn hóa và truy vấn SQL đáng tin cậy.

## 1. Tại sao một hàng cần được định danh?

Giả sử hệ thống học trực tuyến lưu thông tin học viên:

| ma_hv | ma_ho_so | email_dang_nhap | ho_ten |
| --- | --- | --- | --- |
| HV001 | HS1001 | an@example.org | Nguyễn An |
| HV002 | HS1002 | binh@example.org | Trần Bình |
| HV003 | HS1003 | chi@example.org | Lê Chi |

Nếu một nhân viên yêu cầu “cập nhật hồ sơ của **Nguyễn An**”, hệ thống không nên chỉ tìm bằng `ho_ten`: nhiều người có thể trùng tên. Ta cần những thuộc tính có khả năng **phân biệt chính xác một bộ dữ liệu** trong mọi trạng thái hợp lệ của quan hệ.

Giả định quy tắc nghiệp vụ của ví dụ:

- `ma_hv` được cấp riêng cho từng học viên, không rỗng và không trùng.
- `ma_ho_so` cũng được cấp riêng cho từng học viên, không rỗng và không trùng.
- `email_dang_nhap` được chuẩn hóa theo chính sách hệ thống, bắt buộc có và không trùng trong toàn bộ học viên.
- `ho_ten` có thể trùng; không có ràng buộc nào bảo đảm `ho_ten` xác định duy nhất học viên.

Với những giả định này, hệ thống có **nhiều cách định danh hợp lệ** cho một học viên. Mô hình quan hệ đặt tên chính xác cho các cách định danh đó.

> **Nguyên tắc đầu tiên:** Không thể kết luận một cột là khóa chỉ vì **hiện tại** dữ liệu mẫu không trùng. Khóa là một **ràng buộc phải đúng với mọi trạng thái dữ liệu được phép**, dựa vào ý nghĩa nghiệp vụ và lược đồ.

## 2. Khung khái niệm: tập thuộc tính và tính duy nhất

Gọi `R(A_1, A_2, \ldots, A_n)` là lược đồ quan hệ, có tập thuộc tính `U = \{A_1, A_2, \ldots, A_n\}`. Một tập thuộc tính `K \subseteq U` được dùng để định danh các bộ nếu hai bộ khác nhau không thể cùng giá trị trên toàn bộ các thuộc tính của `K` trong bất kỳ trạng thái hợp lệ nào.

Theo ngôn ngữ **phụ thuộc hàm**, có thể diễn đạt:

\[
K \rightarrow U
\]

nghĩa là các giá trị của `K` xác định giá trị mọi thuộc tính của quan hệ. Đây là cách nói về **ràng buộc logic**; không đồng nghĩa một truy vấn `SELECT` nào đó đang trả về các giá trị khác nhau.

Ví dụ, lược đồ:

```text
HOC_VIEN(
  ma_hv,
  ma_ho_so,
  email_dang_nhap,
  ho_ten
)
```

Giả định cả `ma_hv`, `ma_ho_so` và `email_dang_nhap` đều duy nhất và bắt buộc. Khi đó, các tập sau đều định danh được một học viên:

```text
{ma_hv}
{ma_ho_so}
{email_dang_nhap}
{ma_hv, ho_ten}
{ma_hv, ma_ho_so}
{ma_hv, ma_ho_so, email_dang_nhap, ho_ten}
```

Tuy nhiên, các tập thuộc tính trên **không có cùng vai trò**: một số chứa phần dư thừa, một số là các định danh tối thiểu.

## 3. Siêu khóa (superkey): đủ để phân biệt các bộ

**Siêu khóa** là một tập gồm một hoặc nhiều thuộc tính có khả năng **xác định duy nhất mỗi bộ** trong tất cả trạng thái hợp lệ của quan hệ.

Trong ví dụ `HOC_VIEN`:

- `{ma_hv}` là siêu khóa vì `ma_hv` duy nhất.
- `{ma_hv, ho_ten}` cũng là siêu khóa: có thêm tên vẫn không mất khả năng phân biệt.
- `{ma_ho_so, email_dang_nhap}` cũng là siêu khóa.
- `{ho_ten}` **không** là siêu khóa, vì hai học viên có thể trùng họ tên.

### 3.1. Tính chất “thêm thuộc tính vẫn là siêu khóa”

Nếu `K` là siêu khóa và `K \subseteq S \subseteq U`, thì `S` cũng là siêu khóa. Tập lớn hơn đã chứa đủ thông tin định danh, nên thêm thuộc tính không làm hai bộ vốn khác nhau theo `K` trở nên trùng nhau theo `S`.

Ví dụ:

```text
Siêu khóa cơ sở:       {ma_hv}
Thêm thuộc tính:       {ma_hv, ho_ten}
Thêm nhiều thuộc tính: {ma_hv, email_dang_nhap, ho_ten}
```

Tất cả đều là siêu khóa, nhưng `ho_ten` hay `email_dang_nhap` trong các tập lớn hơn có thể **không cần thiết** để duy trì tính duy nhất.

### 3.2. Siêu khóa không nhất thiết là khóa nên dùng

Về mặt lý thuyết, toàn bộ các thuộc tính của một quan hệ không có hai bộ trùng hoàn toàn là một siêu khóa. Tuy nhiên, định danh bằng tất cả các trường sẽ bất tiện: tên, địa chỉ hoặc mô tả có thể thay đổi và làm phức tạp liên kết từ bảng khác.

Vì vậy, ta cần khái niệm chặt hơn để loại những thuộc tính dư thừa.

## 4. Khóa ứng viên (candidate key): siêu khóa tối thiểu

**Khóa ứng viên** là một **siêu khóa tối thiểu theo quan hệ bao hàm tập hợp**:

1. **Duy nhất:** Tập thuộc tính `K` xác định duy nhất một bộ.
2. **Tối thiểu:** Nếu bỏ đi **bất kỳ một thuộc tính** nào khỏi `K`, tập còn lại sẽ **không còn** bảo đảm tính duy nhất.

Viết gọn:

\[
\begin{aligned}
&K \rightarrow U,\\
&\forall K' \subsetneq K,\quad K' \not\rightarrow U.
\end{aligned}
\]

Với `HOC_VIEN` ở ví dụ, những tập dưới đây đều là **khóa ứng viên**:

```text
{ma_hv}
{ma_ho_so}
{email_dang_nhap}
```

Mỗi tập chỉ có một thuộc tính và thuộc tính đó được quy tắc nghiệp vụ bảo đảm duy nhất. Trái lại, `{ma_hv, ho_ten}` **không** là khóa ứng viên vì bỏ `ho_ten` đi vẫn còn `{ma_hv}` là siêu khóa.

| Tập thuộc tính | Duy nhất? | Tối thiểu? | Kết luận |
| --- | --- | --- | --- |
| `{ma_hv}` | Có | Có | Khóa ứng viên và siêu khóa. |
| `{email_dang_nhap}` | Có | Có | Khóa ứng viên và siêu khóa. |
| `{ma_hv, ho_ten}` | Có | Không | Chỉ là siêu khóa. |
| `{ma_hv, ma_ho_so}` | Có | Không | Chỉ là siêu khóa. |
| `{ho_ten}` | Không được bảo đảm | Không áp dụng | Không là siêu khóa. |

### 4.1. “Tối thiểu” không có nghĩa “ít cột nhất trong tất cả khóa”

Điều kiện tối thiểu của khóa ứng viên là **không thể bỏ bớt một thuộc tính của chính nó mà vẫn duy nhất**, chứ không phải “mọi khóa ứng viên đều có cùng số cột” hoặc “chỉ chọn khóa có ít cột nhất trên toàn bảng”.

Một quan hệ có thể đồng thời có:

- Khóa ứng viên một cột, ví dụ `{ma_ban_ghi}`.
- Khóa ứng viên hai hoặc ba cột, ví dụ `{ma_hv, ma_hp, hoc_ky}`, nếu **không tập con thực sự nào** trong ba thuộc tính này định danh được bộ.

Cả hai đều là khóa ứng viên khi các ràng buộc tương ứng được bảo đảm. Bỏ bớt một thuộc tính khỏi khóa ghép không còn duy nhất, dù tồn tại **một khóa khác** ngắn hơn ở bên ngoài tập ấy.

### 4.2. Một quan hệ có thể có nhiều khóa ứng viên

Mỗi khóa ứng viên là một phương án định danh hợp lệ. Việc có nhiều phương án giúp chọn khóa thuận tiện cho truy vấn, bảo trì và tham chiếu, nhưng cũng đặt ra yêu cầu bảo vệ tất cả các điều kiện duy nhất theo nghiệp vụ.

Một khóa chỉ trở thành ứng viên khi **quy tắc đảm bảo** tồn tại. Nếu công ty cho phép hai người dùng chia sẻ một địa chỉ email, thì `email_dang_nhap` không còn là khóa ứng viên dù dữ liệu hiện tại chưa trùng.

## 5. Khóa chính (primary key): khóa ứng viên được chọn làm định danh chính

**Khóa chính** là **một khóa ứng viên** được nhà thiết kế chọn làm định danh chính thức cho một quan hệ/bảng.

Với `HOC_VIEN`, có thể chọn `ma_hv` làm khóa chính:

```text
Khóa ứng viên:
  {ma_hv}
  {ma_ho_so}
  {email_dang_nhap}

Khóa chính được chọn:
  {ma_hv}
```

Trong SQL, `PRIMARY KEY` thực thi các quy tắc quan trọng:

- **Duy nhất**: hai hàng không được có cùng giá trị khóa chính (hoặc cùng bộ giá trị với khóa chính ghép).
- **Không `NULL`**: mọi thành phần của khóa chính phải có giá trị khác `NULL`.
- **Một khai báo khóa chính trên một bảng**: khóa đó có thể gồm một cột hoặc nhiều cột.
- Ở những RDBMS phổ biến như PostgreSQL, khai báo khóa chính cũng tạo cơ chế chỉ mục thích hợp để thực thi tính duy nhất.

**Khóa chính không phải thuộc tính vốn “đặc biệt nhất” về mặt tự nhiên.** Nó là **lựa chọn thiết kế** trong số những khóa ứng viên. Nhiều hệ thống chọn khóa có tính ổn định cao, kích thước hợp lý và ít phụ thuộc vào chính sách nghiệp vụ.

### 5.1. Có khóa chính thì có phải dữ liệu tự động sắp xếp theo khóa?

Không. Trong mô hình quan hệ, các bộ **không có thứ tự logic**. Chỉ mục phục vụ tìm kiếm không làm cho kết quả truy vấn SQL có thứ tự cố định.

```sql
SELECT ma_hv, ho_ten
FROM hoc_vien
ORDER BY ma_hv;
```

Nếu cần hiển thị dữ liệu theo mã tăng dần, phải yêu cầu `ORDER BY` tường minh. Không nên dựa vào thứ tự ngẫu nhiên mà một lần `SELECT` không có `ORDER BY` trả về.

## 6. Khóa thay thế (alternate key): khóa ứng viên không được chọn làm khóa chính

Trong ngữ cảnh **siêu khóa – khóa ứng viên – khóa chính – khóa thay thế**, thuật ngữ **khóa thay thế** ở đây chỉ **alternate key**: một **khóa ứng viên còn lại sau khi chọn khóa chính**.

Với `HOC_VIEN`:

| Thuộc tính/tập thuộc tính | Vai trò |
| --- | --- |
| `{ma_hv}` | Khóa ứng viên **được chọn làm khóa chính**. |
| `{ma_ho_so}` | Khóa ứng viên **không được chọn**; là alternate key. |
| `{email_dang_nhap}` | Khóa ứng viên **không được chọn**; là alternate key. |

Điều này **không có nghĩa** hai alternate key được phép trùng. Chúng vẫn phải duy nhất và có khả năng định danh một bộ, vì trước hết chúng là khóa ứng viên.

### 6.1. Alternate key khác surrogate key

Một điểm dễ nhầm trong tài liệu tiếng Việt là từ “khóa thay thế” đôi khi còn được dùng để dịch **surrogate key**. Hai khái niệm này khác nhau:

| Thuật ngữ tiếng Anh | Cách gọi nên dùng | Ý nghĩa |
| --- | --- | --- |
| **Alternate key** | **Khóa thay thế** (trong bài này), có thể gọi *khóa ứng viên không được chọn*. | Một khóa ứng viên hợp lệ nhưng **không** là khóa chính. |
| **Surrogate key** | **Khóa đại diện/khóa nhân tạo** để tránh nhầm. | Giá trị định danh do hệ thống tạo, không mang ý nghĩa nghiệp vụ trực tiếp, ví dụ ID tự tăng hoặc UUID. |
| **Natural key** | **Khóa tự nhiên**. | Tập thuộc tính có ý nghĩa trong nghiệp vụ và đáp ứng tính duy nhất/tối thiểu, ví dụ mã hồ sơ do nghiệp vụ cấp. |

Ví dụ:

```text
ma_hv            = 10001              # Có thể là surrogate PK nếu hệ thống tự sinh
ma_ho_so         = "HS2026-001"       # Natural candidate key, alternate nếu không chọn PK
email_dang_nhap  = "an@example.org"   # Candidate/alternate chỉ khi quy tắc duy nhất được bảo đảm
```

**Surrogate key có thể chính là khóa chính** (rất phổ biến); nó không mặc nhiên là alternate key. Ngược lại, **alternate key** có thể là một khóa tự nhiên hoặc khóa nhân tạo tùy mô hình, bởi từ “alternate” mô tả **vai trò khi lựa chọn khóa chính**.

### 6.2. Alternate key có thể dùng để truy vấn hoặc được tham chiếu

Nếu `ma_ho_so` duy nhất và không rỗng, ứng dụng vẫn có thể tìm hồ sơ bằng mã này dù khóa chính là `ma_hv`. Trong nhiều RDBMS, khóa ngoại có thể tham chiếu đến các cột được ràng buộc `UNIQUE` phù hợp, chứ không nhất thiết chỉ tham chiếu `PRIMARY KEY`.

Tuy nhiên, việc dùng thuộc tính nghiệp vụ dễ đổi làm mục tiêu khóa ngoại có thể gây thêm việc cập nhật tham chiếu. Đây là một lý do nhiều hệ thống dùng định danh ổn định làm khóa chính và giữ quy tắc duy nhất nghiệp vụ bằng alternate key.

## 7. Quan hệ giữa bốn loại khóa

```mermaid
flowchart TD
    S["Siêu khóa<br/>Định danh duy nhất bộ"] --> C["Khóa ứng viên<br/>Siêu khóa tối thiểu"]
    C --> P["Khóa chính<br/>Một khóa ứng viên được chọn"]
    C --> A["Khóa thay thế (alternate key)<br/>Những khóa ứng viên còn lại"]
    S --> E["Các siêu khóa không tối thiểu<br/>Chứa thuộc tính dư"]
```

Lược đồ trên diễn tả **quan hệ về vai trò**, không phải sơ đồ kế thừa đối tượng:

1. **Mọi khóa ứng viên đều là siêu khóa.**
2. **Không phải mọi siêu khóa đều là khóa ứng viên**, vì có siêu khóa chứa thuộc tính thừa.
3. **Khóa chính là một khóa ứng viên được chọn** trong các phương án có thể.
4. **Các khóa ứng viên còn lại là alternate key** nếu không được chọn làm khóa chính.
5. Một bảng SQL có thể **không khai báo `PRIMARY KEY`**, dù về nghiệp vụ vẫn có những tập thuộc tính định danh được các hàng. Đó thường là thiếu sót thiết kế đối với bảng thực thể cần định danh, không phải bằng chứng dữ liệu không có khóa ứng viên về mặt logic.

## 8. Khóa ghép: khi một thuộc tính riêng lẻ không đủ

Xét quan hệ đăng ký học phần:

```text
DANG_KY(ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
```

Giả định nghiệp vụ: **mỗi học viên được đăng ký một học phần tối đa một lần trong mỗi học kỳ**, nhưng có thể đăng ký học lại ở học kỳ khác.

| ma_hv | ma_hp | hoc_ky | ngay_dang_ky |
| --- | --- | --- | --- |
| HV001 | DB101 | 2026-1 | 2026-01-15 |
| HV001 | NET102 | 2026-1 | 2026-01-16 |
| HV001 | DB101 | 2026-2 | 2026-08-20 |
| HV002 | DB101 | 2026-1 | 2026-01-17 |

Xem xét:

- `{ma_hv}` không duy nhất vì HV001 có nhiều đăng ký.
- `{ma_hv, ma_hp}` không duy nhất vì HV001 học DB101 ở hai học kỳ.
- `{ma_hp, hoc_ky}` không duy nhất vì nhiều học viên đăng ký cùng học phần trong cùng kỳ.
- `{ma_hv, ma_hp, hoc_ky}` **được quy tắc nghiệp vụ bảo đảm duy nhất**. Theo các giả định ở trên, bỏ bất kỳ một thành phần nào cũng không còn bảo đảm duy nhất.

Vì vậy, `{ma_hv, ma_hp, hoc_ky}` là một **khóa ứng viên ghép**. Nếu chọn nó làm khóa chính, đó là **khóa chính ghép**.

### 8.1. Thêm ID tự sinh không làm mất khóa nghiệp vụ

Giả sử thiết kế thêm `id` tự sinh để dễ tham chiếu:

```text
DANG_KY(id, ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
```

Khi đó có thể có hai khóa ứng viên:

```text
{id}                         # Khóa chính được chọn; surrogate key
{ma_hv, ma_hp, hoc_ky}        # Khóa ứng viên khác; alternate key ghép
```

Định danh tự sinh chỉ ngăn trùng `id`; nó **không tự ngăn** hai hàng có cùng bộ `(ma_hv, ma_hp, hoc_ky)`. Phải khai báo thêm `UNIQUE` cho bộ cột này khi nghiệp vụ đòi hỏi.

## 9. Thực thi bằng SQL: khóa chính và alternate key

Các ví dụ sau dùng **PostgreSQL**. Cú pháp có thể khác giữa các DBMS, nhưng ý nghĩa của khóa và ràng buộc là nền tảng chung của mô hình quan hệ.

### 9.1. Bảng học viên có ba khóa ứng viên

```sql
CREATE TABLE hoc_vien (
    ma_hv BIGINT GENERATED ALWAYS AS IDENTITY,
    ma_ho_so VARCHAR(30) NOT NULL,
    email_dang_nhap VARCHAR(254) NOT NULL,
    ho_ten TEXT NOT NULL,
    PRIMARY KEY (ma_hv),
    CONSTRAINT uq_hoc_vien_ho_so UNIQUE (ma_ho_so),
    CONSTRAINT uq_hoc_vien_email UNIQUE (email_dang_nhap)
);

INSERT INTO hoc_vien (ma_ho_so, email_dang_nhap, ho_ten)
VALUES
    ('HS1001', 'an@example.org',   'Nguyễn An'),
    ('HS1002', 'binh@example.org', 'Trần Bình'),
    ('HS1003', 'chi@example.org',  'Lê Chi');
```

Ở thiết kế này:

- `ma_hv` là **khóa chính** và được sinh tự động bằng identity; theo ý nghĩa nghiệp vụ, đó là **surrogate key**.
- `ma_ho_so` và `email_dang_nhap` là các **alternate key** khi giả định tất cả hồ sơ/email tương ứng một học viên duy nhất, không rỗng và có ràng buộc đúng.
- `PRIMARY KEY` đồng thời kiểm soát `NOT NULL` cho `ma_hv`.
- Hai alternate key được bảo vệ bằng **`UNIQUE` kết hợp `NOT NULL`**, vì `UNIQUE` đơn lẻ chưa đủ để biểu diễn đầy đủ định danh bắt buộc trong PostgreSQL.

Ví dụ tìm bằng alternate key:

```sql
SELECT ma_hv, ma_ho_so, ho_ten
FROM hoc_vien
WHERE email_dang_nhap = 'an@example.org';
```

Ví dụ lỗi ràng buộc:

```sql
-- PostgreSQL: lỗi do trùng ma_ho_so của học viên có sẵn.
-- Chạy riêng để quan sát lỗi.
INSERT INTO hoc_vien (ma_ho_so, email_dang_nhap, ho_ten)
VALUES ('HS1001', 'moi@example.org', 'Người mới');
```

Nếu email phải duy nhất **không phân biệt chữ hoa/chữ thường**, cần thiết kế quy tắc chuẩn hóa/collation hoặc cơ chế chỉ mục/ràng buộc tương ứng. `UNIQUE(email_dang_nhap)` trên cột văn bản thông thường không được mặc định hiểu là quy tắc duy nhất theo chính sách tài khoản của mọi tổ chức và mọi DBMS.

### 9.2. Khóa chính tự sinh và alternate key ghép ở bảng đăng ký

```sql
CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp TEXT NOT NULL
);

CREATE TABLE dang_ky (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_hv BIGINT NOT NULL REFERENCES hoc_vien(ma_hv),
    ma_hp VARCHAR(20) NOT NULL REFERENCES hoc_phan(ma_hp),
    hoc_ky VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    CONSTRAINT uq_dang_ky_nghiep_vu UNIQUE (ma_hv, ma_hp, hoc_ky)
);
```

Hai mức bảo vệ khác nhau:

1. `PRIMARY KEY (id)` bảo đảm **mỗi hàng có ID riêng**.
2. `UNIQUE (ma_hv, ma_hp, hoc_ky)` cùng `NOT NULL` bảo đảm **không đăng ký trùng cùng học phần trong cùng học kỳ**.

Thử thao tác:

```sql
INSERT INTO hoc_phan (ma_hp, ten_hp)
VALUES ('DB101', 'Cơ sở dữ liệu cơ bản');

-- Giả sử học viên HS1001 có ma_hv = 1.
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-1', DATE '2026-01-15');

-- Cùng học viên, học phần và học kỳ: bị từ chối dù id tự sinh khác.
-- Chạy riêng câu lệnh để quan sát lỗi:
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-1', DATE '2026-01-16');

-- Học kỳ khác: hợp lệ theo quy tắc ví dụ.
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-2', DATE '2026-08-20');
```

Giả định `ma_hv=1` phụ thuộc sequence bắt đầu từ mặc định và chưa có dữ liệu trước đó. Trong ứng dụng thực, cần lấy ID thật bằng `RETURNING` hoặc truy vấn theo mã hồ sơ, không gắn cứng ID mà chưa kiểm tra. PostgreSQL cũng sẽ báo lỗi giao dịch sau một câu lệnh thất bại nếu đang chạy trong một transaction; cần tách các lệnh thử lỗi hoặc `ROLLBACK`/savepoint trước khi chạy tiếp.

### 9.3. Khóa ngoại có thể tham chiếu alternate key

Nếu `hoc_vien.ma_ho_so` có `UNIQUE` phù hợp, bảng khác có thể tham chiếu bằng mã hồ sơ:

```sql
-- PostgreSQL: tham chiếu cột UNIQUE được phép làm đích khóa ngoại.
CREATE TABLE yeu_cau_ho_so (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_ho_so VARCHAR(30) NOT NULL REFERENCES hoc_vien(ma_ho_so),
    noi_dung TEXT NOT NULL
);
```

Điều này minh họa alternate key vẫn là **định danh hợp lệ**. Tuy nhiên, khi `ma_ho_so` có thể được sửa theo nghiệp vụ, các tham chiếu liên quan cần được cập nhật hoặc áp dụng chính sách `ON UPDATE` thích hợp. Lựa chọn tham chiếu khóa chính hay alternate key nên dựa trên yêu cầu ổn định và khả năng tích hợp, không chỉ dựa vào việc cột có `UNIQUE`.

## 10. `UNIQUE`, `NULL` và khác biệt giữa lý thuyết với SQL

Trong mô hình quan hệ cổ điển, một khóa ứng viên cung cấp giá trị để định danh mỗi bộ; không xem `NULL` theo logic ba giá trị của SQL là một giá trị định danh bình thường.

Trong **PostgreSQL**, `UNIQUE` thông thường **cho phép nhiều giá trị `NULL`**, trừ khi có ràng buộc/cơ chế khác. Vì vậy một cột `UNIQUE` nhưng cho phép `NULL` **không đủ để khẳng định nó là khóa ứng viên bắt buộc cho mọi hàng**.

Ví dụ:

```sql
CREATE TABLE khach_hang_lien_he (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_dien_thoai TEXT UNIQUE
);

-- PostgreSQL: cả hai hàng đều hợp lệ vì so_dien_thoai được phép NULL.
INSERT INTO khach_hang_lien_he (so_dien_thoai)
VALUES (NULL), (NULL);
```

Nếu bắt buộc có số điện thoại và mỗi số chỉ gắn một khách hàng:

```sql
-- Với bảng đã tồn tại, chỉ thực hiện sau khi làm sạch các NULL hiện có.
ALTER TABLE khach_hang_lien_he
ALTER COLUMN so_dien_thoai SET NOT NULL;
```

Cần xử lý hoặc xóa các hàng `NULL` trước khi áp dụng `NOT NULL`, nếu không câu lệnh sẽ bị từ chối. PostgreSQL 15+ còn hỗ trợ `UNIQUE NULLS NOT DISTINCT` cho nhu cầu xem `NULL` là không phân biệt nhau khi kiểm tra duy nhất; **điều đó vẫn không làm cột `NULL` thành một định danh bắt buộc**.

Các DBMS có quy tắc khác nhau về `NULL` trong `UNIQUE`, kiểu dữ liệu, collation và chỉ mục. Khi di chuyển lược đồ, phải kiểm tra chi tiết sản phẩm thay vì suy luận rằng tất cả xử lý giá trị thiếu giống PostgreSQL.

### 10.1. `UNIQUE` và `PRIMARY KEY` giống nhau ở đâu, khác nhau ở đâu?

| Tiêu chí | `PRIMARY KEY` | `UNIQUE` |
| --- | --- | --- |
| Bảo đảm duy nhất | Có. | Có theo ngữ nghĩa `NULL`/collation của DBMS. |
| Không cho `NULL` | Có, ở mọi cột thành phần. | Không mặc định ở PostgreSQL; kết hợp `NOT NULL` nếu cần. |
| Số khai báo trên một bảng | Tối đa một khóa chính. | Có thể khai báo nhiều ràng buộc `UNIQUE`. |
| Có thể dùng nhiều cột | Có. | Có. |
| Vai trò logic | Định danh chính được chọn. | Có thể bảo vệ alternate key hoặc một quy tắc duy nhất khác. |
| Được khóa ngoại tham chiếu | Có theo cơ chế DBMS. | Có thể, nếu đáp ứng các điều kiện của DBMS. |

Với một khóa ghép, các thành phần **không cần từng cột riêng lẻ duy nhất**. `UNIQUE (ma_hv, ma_hp, hoc_ky)` kiểm tra bộ giá trị kết hợp; `ma_hv` vẫn có thể lặp ở nhiều đăng ký.

## 11. Cách lựa chọn khóa chính giữa nhiều khóa ứng viên

Tất cả khóa ứng viên đều đáp ứng tính duy nhất và tối thiểu, nhưng không nhất thiết **đều thuận tiện như nhau khi vận hành**.

| Tiêu chí | Câu hỏi cần kiểm tra | Hệ quả thiết kế |
| --- | --- | --- |
| **Ổn định** | Giá trị có thể đổi do sửa email, đổi mã hồ sơ, sáp nhập tổ chức? | Khóa hay đổi làm khó cập nhật khóa ngoại và tích hợp. |
| **Kích thước** | Khóa là `BIGINT`, chuỗi dài hay bộ 3–5 trường? | Khóa ghép/rộng có thể tăng chi phí chỉ mục, join và tham chiếu. |
| **Bắt buộc có giá trị** | Có bao giờ dữ liệu chưa có email hay giấy tờ? | Nếu có, không nên xem trường đó là khóa ứng viên bắt buộc khi chưa đổi mô hình. |
| **Duy nhất lâu dài** | Chính sách cho phép tái sử dụng mã sau khi tài khoản bị xóa? | Điều kiện duy nhất phải được xác định rõ theo toàn bộ dữ liệu và vòng đời. |
| **Ngữ nghĩa** | Khóa mang thông tin nhạy cảm hay có thể lộ qua API? | Cân nhắc ID nội bộ, quyền truy cập và định danh công khai. |
| **Sinh khóa phân tán** | Có nhiều dịch vụ tạo bản ghi đồng thời, cần tránh xung đột? | Chọn cơ chế cấp ID phù hợp; tính duy nhất vẫn cần được kiểm soát. |
| **Thay đổi lược đồ** | Các bảng đang tham chiếu khóa hiện tại? | Đổi khóa chính trên dữ liệu lớn có thể cần di trú nhiều bước. |

### 11.1. Khi nên chọn khóa tự nhiên

Khóa tự nhiên có thể rất phù hợp nếu quy tắc nghiệp vụ cam kết **duy nhất, không thiếu và ổn định**. Ví dụ mã quốc gia theo một danh mục chuẩn phù hợp với phạm vi ứng dụng có thể làm khóa chính; không nhất thiết phải thêm một cột ID tự tăng cho mọi bảng.

### 11.2. Khi nên chọn khóa đại diện

Nếu mã nghiệp vụ có thể thay đổi hoặc một bản ghi có nhiều định danh hợp lệ, ID nội bộ đơn giản có thể thuận tiện:

```text
PK:           id                 (surrogate, ổn định)
Alternate 1:  ma_ho_so           (unique + not null)
Alternate 2:  email_dang_nhap    (unique + not null theo quy tắc nghiệp vụ)
```

Nhưng khóa đại diện **không tự giải quyết trùng dữ liệu nghiệp vụ**. Hai hàng cùng email mà `id` khác nhau vẫn vượt qua `PRIMARY KEY (id)` nếu không có ràng buộc hoặc quy trình chống trùng tương ứng.

### 11.3. ID tự tăng không phải giải pháp duy nhất

Có thể dùng sequence/identity, UUID hoặc cơ chế phân phối ID phù hợp. Mỗi cơ chế có ưu/nhược: kích thước khóa, mức độ dự đoán ID, khả năng cấp tại nhiều nơi và đặc điểm chèn vào chỉ mục. Chọn kiểu phải xét phạm vi tăng trưởng và hệ thống xung quanh; một `INTEGER` tự tăng có thể hết dải trước tuổi thọ dự án nếu tốc độ sinh ID lớn.

## 12. Những lỗi tư duy phổ biến

**Lỗi 1: “Cứ có `UNIQUE` là khóa chính.”**  
`UNIQUE` bảo vệ duy nhất theo quy tắc DBMS nhưng không tự làm cột thành **khóa chính đã chọn**; và ở PostgreSQL, `UNIQUE` không kèm `NOT NULL` có thể cho phép nhiều hàng không có giá trị.

**Lỗi 2: “Siêu khóa và khóa ứng viên là một.”**  
Siêu khóa có thể chứa thuộc tính dư. Khóa ứng viên phải là siêu khóa **tối thiểu**.

**Lỗi 3: “Khóa ứng viên nhất thiết chỉ gồm một cột.”**  
Một khóa ứng viên có thể là **khóa ghép** nếu toàn bộ tập là cần thiết để bảo đảm duy nhất.

**Lỗi 4: “Khóa chính phải là số tự tăng.”**  
Khóa chính có thể là chuỗi, UUID hoặc nhiều cột; lựa chọn phải dựa trên ràng buộc và tải công việc.

**Lỗi 5: “Thêm surrogate `id` thì không cần `UNIQUE` cho mã nghiệp vụ nữa.”**  
ID riêng chỉ phân biệt bản ghi ở mức kỹ thuật; cần ràng buộc riêng nếu hệ thống không cho phép trùng email, mã hồ sơ hoặc một bộ ba đăng ký.

**Lỗi 6: “Alternate key chính là surrogate key.”**  
Alternate key là khóa ứng viên **không được chọn làm khóa chính**. Surrogate key là khóa **do hệ thống tạo và không mang ý nghĩa nghiệp vụ trực tiếp**; hai tiêu chí độc lập.

**Lỗi 7: “Dữ liệu mẫu chưa trùng nên tên là khóa.”**  
Không thể suy ra khóa từ một ảnh chụp dữ liệu; phải dựa vào tất cả trạng thái được phép và quy tắc nghiệp vụ.

## 13. Tự kiểm tra

**Câu 1.** Với lược đồ `HOC_VIEN(ma_hv, email, ho_ten)`, giả sử `ma_hv` và `email` đều duy nhất, bắt buộc có. Hãy nêu hai khóa ứng viên và một siêu khóa **không tối thiểu**.

*Gợi ý đáp án:* Khóa ứng viên `{ma_hv}` và `{email}`; siêu khóa không tối thiểu `{ma_hv, ho_ten}`.

**Câu 2.** Nếu `ma_hv` được chọn làm khóa chính, `email` thuộc loại khóa nào?

*Gợi ý đáp án:* `email` là **alternate key**, với điều kiện ràng buộc duy nhất và bắt buộc có vẫn được duy trì.

**Câu 3.** Trong `DANG_KY(ma_hv, ma_hp, hoc_ky)`, một sinh viên có thể đăng ký lại học phần ở học kỳ sau. Vì sao `{ma_hv, ma_hp}` không đủ làm khóa?

*Gợi ý đáp án:* Hai bộ có thể trùng cặp học viên–học phần nhưng khác học kỳ. Cần thêm `hoc_ky` hoặc thay đổi mô hình định danh theo đúng quy tắc nghiệp vụ.

**Câu 4.** Một bảng có `id BIGINT PRIMARY KEY` và `email TEXT` không ràng buộc. Hai hàng có cùng email nhưng ID khác nhau có vi phạm khóa chính không?

*Gợi ý đáp án:* Không vi phạm `PRIMARY KEY (id)`. Nếu email phải duy nhất theo nghiệp vụ, thêm ràng buộc `UNIQUE` cùng các quy tắc `NOT NULL`/chuẩn hóa thích hợp.

**Câu 5.** Trong PostgreSQL, `so_dien_thoai TEXT UNIQUE` có được xem là khóa ứng viên bắt buộc khi cột cho phép `NULL` không?

*Gợi ý đáp án:* Không, vì có thể tồn tại nhiều hàng với `NULL`; khóa ứng viên cần định danh mỗi bộ. Nếu nghiệp vụ yêu cầu có số điện thoại, cần áp dụng `NOT NULL` và ràng buộc duy nhất phù hợp.

**Câu 6.** Khóa ứng viên ghép ba thuộc tính có còn là khóa ứng viên nếu bảng đồng thời tồn tại một khóa ứng viên một thuộc tính?

*Gợi ý đáp án:* Có thể. Khóa ghép vẫn là khóa ứng viên nếu **không thể bỏ bớt thành phần nào** mà giữ tính duy nhất; “tối thiểu” không yêu cầu có ít thuộc tính nhất trong tất cả khóa ứng viên.

## Tổng kết

**Siêu khóa** là bất kỳ tập thuộc tính nào đủ để định danh duy nhất một bộ; **khóa ứng viên** là siêu khóa **không chứa thuộc tính dư để định danh**. Trong các khóa ứng viên, nhà thiết kế chọn **một khóa chính**, còn những khóa ứng viên chưa được chọn là **khóa thay thế (alternate key)**. **Khóa đại diện/khóa nhân tạo (surrogate key)** là một khái niệm khác, phân loại khóa theo nguồn gốc và ý nghĩa dữ liệu.

Khi thiết kế lược đồ, hãy bắt đầu từ quy tắc nghiệp vụ và hỏi: **Tập thuộc tính nào thực sự định danh được mỗi bộ trong mọi trạng thái hợp lệ? Có bỏ bớt thuộc tính được không? Khóa nào ổn định để làm khóa chính, và những alternate key nào vẫn cần được bảo vệ bằng ràng buộc?** Trả lời được những câu hỏi này sẽ giúp thiết kế quan hệ, khóa ngoại, SQL và quy trình vận hành dữ liệu chính xác, nhất quán.
