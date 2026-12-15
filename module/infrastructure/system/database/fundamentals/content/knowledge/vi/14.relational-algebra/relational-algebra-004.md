# Hợp, giao, hiệu và điều kiện tương thích lược đồ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ba phép toán tập hợp trong **đại số quan hệ**: **hợp** (`UNION`, ký hiệu \(\cup\)), **giao** (`INTERSECTION`, ký hiệu \(\cap\)) và **hiệu** (`DIFFERENCE`, ký hiệu \(-\)).
2. Tính chính xác kết quả của từng phép toán từ hai quan hệ có dữ liệu cụ thể, đặc biệt nhận ra **hiệu có hướng**: \(R-S\) thường khác \(S-R\).
3. Xác định **điều kiện tương thích lược đồ để thực hiện phép toán tập hợp** (*union compatibility*): cùng số thuộc tính, các thuộc tính tương ứng có miền giá trị/kiểu phù hợp và cách căn chỉnh tên thuộc tính theo ký pháp đang dùng.
4. Dùng **phép chiếu** (\(\pi\)) và **đổi tên** (\(\rho\)) để chuẩn bị các quan hệ cho phép hợp, giao, hiệu.
5. Viết SQL tương ứng bằng `UNION`, `INTERSECT` và `EXCEPT`; phân biệt ngữ nghĩa **tập hợp** với `UNION ALL`, `INTERSECT ALL`, `EXCEPT ALL` của SQL.
6. Nhận biết các bẫy khi dùng `SELECT *`, thứ tự cột, `NULL`, bản ghi trùng và so sánh `EXCEPT` với truy vấn `NOT EXISTS`.

Bài nằm trong chương **Đại số quan hệ** của module `DATABASE_FUNDAMENTALS`. Các phép toán này là nền tảng để hiểu SQL, thiết kế truy vấn trên nhiều nguồn dữ liệu có cấu trúc tương thích, kiểm tra tập định danh và đối soát dữ liệu trong quá trình kết nối, chuẩn hóa, vận hành cơ sở dữ liệu.

## 1. Đại số quan hệ làm việc với những gì?

**Đại số quan hệ** là hệ các phép toán trên **quan hệ**: nhận một hoặc nhiều quan hệ làm đầu vào và tạo một quan hệ kết quả. Một quan hệ được mô tả bởi:

- **Lược đồ**: tên quan hệ, các thuộc tính và miền giá trị của chúng, ví dụ `HOC_VIEN(ma_sv, ho_ten)`.
- **Các bộ (tuple)**: những dòng dữ liệu phù hợp với lược đồ.

Trong mô hình quan hệ cổ điển, quan hệ là **tập hợp các bộ**. Vì vậy:

- **Không có hai bộ trùng hệt nhau** trong cùng một quan hệ.
- **Không có thứ tự hàng cố định**; việc bảng hiển thị hàng nào trước không mang ý nghĩa tập hợp.
- Phép hợp, giao, hiệu trả về **một tập bộ**, không tự cộng số lượng lần xuất hiện.

SQL thực tế có khác biệt quan trọng: kết quả `SELECT` mặc định có thể chứa nhiều dòng giống nhau (*bag/multiset semantics*) và SQL sử dụng `NULL`. Khi học đại số quan hệ, hãy nắm **ngữ nghĩa tập hợp chuẩn** trước, rồi mới đối chiếu các biến thể SQL.

### 1.1. Ba phép toán qua câu hỏi nghiệp vụ

Giả sử trường học muốn biết:

- **Hợp:** Sinh viên đăng ký **ít nhất một trong hai** học phần.
- **Giao:** Sinh viên đăng ký **cả hai** học phần.
- **Hiệu:** Sinh viên đăng ký học phần thứ nhất **nhưng không** đăng ký học phần thứ hai.

Đây là các câu hỏi về **tập định danh sinh viên**. Điều quan trọng là trước hết phải tạo ra **hai quan hệ có cùng cấu trúc**, rồi mới dùng phép toán tập hợp.

## 2. Dữ liệu mẫu và hai quan hệ đầu vào

Giả sử quan hệ đăng ký:

```text
DANG_KY(ma_sv, ma_hp, hoc_ky)
```

| ma_sv | ma_hp | hoc_ky |
| --- | --- | --- |
| SV01 | DB101 | 2026-1 |
| SV01 | NET102 | 2026-1 |
| SV02 | DB101 | 2026-1 |
| SV03 | NET102 | 2026-1 |
| SV04 | DB101 | 2026-1 |
| SV04 | NET102 | 2026-1 |
| SV05 | DB101 | 2026-2 |
| SV05 | NET102 | 2026-2 |

Ta quan tâm **học kỳ 2026-1**. Định nghĩa:

- `A`: tập mã sinh viên học `DB101` trong học kỳ này.
- `B`: tập mã sinh viên học `NET102` trong cùng học kỳ.

Trong đại số quan hệ:

\[
A=\pi_{\text{ma\_sv}}
\bigl(\sigma_{\text{ma\_hp}='DB101'\ \land\ \text{hoc\_ky}='2026-1'}
(\text{DANG\_KY})\bigr)
\]

\[
B=\pi_{\text{ma\_sv}}
\bigl(\sigma_{\text{ma\_hp}='NET102'\ \land\ \text{hoc\_ky}='2026-1'}
(\text{DANG\_KY})\bigr).
\]

Ở đây:

- \(\sigma\) (**selection/phép chọn**) lọc các bộ theo điều kiện.
- \(\pi\) (**projection/phép chiếu**) chỉ lấy thuộc tính `ma_sv`. Trong đại số quan hệ tập hợp, phép chiếu loại các bộ trùng nhau.

Hai quan hệ đầu vào:

**Quan hệ A(ma_sv)**

| ma_sv |
| --- |
| SV01 |
| SV02 |
| SV04 |

**Quan hệ B(ma_sv)**

| ma_sv |
| --- |
| SV01 |
| SV03 |
| SV04 |

Ta có thể viết ngắn:

\[
A=\{\mathrm{SV01},\mathrm{SV02},\mathrm{SV04}\},
\qquad
B=\{\mathrm{SV01},\mathrm{SV03},\mathrm{SV04}\}.
\]

**Quan sát quan trọng:** `SV05` đăng ký cả hai môn ở **học kỳ 2026-2** nhưng không xuất hiện trong `A` hay `B`. Phải giữ nhất quán điều kiện lọc và tập thuộc tính so sánh; phép toán tập hợp không thể tự đoán ý định về thời gian.

## 3. Phép hợp: \(A\cup B\)

### 3.1. Định nghĩa

**Phép hợp** lấy **tất cả bộ thuộc `A` hoặc thuộc `B`, kể cả trường hợp thuộc cả hai**:

\[
A\cup B=\{t\mid t\in A\ \lor\ t\in B\}.
\]

Với dữ liệu ví dụ:

\[
A\cup B=
\{\mathrm{SV01},\mathrm{SV02},\mathrm{SV03},\mathrm{SV04}\}.
\]

| ma_sv | Có ở A? | Có ở B? | Thuộc hợp? |
| --- | --- | --- | --- |
| SV01 | Có | Có | Có — xuất hiện **một lần**. |
| SV02 | Có | Không | Có. |
| SV03 | Không | Có | Có. |
| SV04 | Có | Có | Có — xuất hiện **một lần**. |
| SV05 | Không | Không | Không. |

`SV01` và `SV04` có trong cả hai nguồn, nhưng quan hệ kết quả của phép hợp tập hợp **không giữ hai bản sao**.

### 3.2. Cách đọc nghiệp vụ

`A ∪ B` trả lời:

> Những sinh viên đăng ký **DB101 hoặc NET102 hoặc cả hai** trong học kỳ 2026-1 là ai?

Từ “hoặc” ở đây là **hoặc bao hàm** (*inclusive OR*): không loại người học cả hai môn.

Phép hợp phù hợp với việc:

- Gộp tập khách hàng đáp ứng **ít nhất một** trong các tiêu chí.
- Gộp các mã sản phẩm đang xuất hiện ở **ít nhất một** kho.
- Gộp danh sách định danh từ hai nguồn dữ liệu có **lược đồ tương thích**.

### 3.3. SQL tương ứng

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

UNION

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

`UNION` mặc định **loại các dòng trùng** trên toàn bộ cột được trả về. `ORDER BY` chỉ được thêm để **hiển thị** có thứ tự; bản thân quan hệ và phép hợp không có thứ tự tự nhiên.

## 4. Phép giao: \(A\cap B\)

### 4.1. Định nghĩa

**Phép giao** chỉ lấy những bộ **đồng thời thuộc cả `A` và `B`**:

\[
A\cap B=\{t\mid t\in A\ \land\ t\in B\}.
\]

Với dữ liệu ví dụ:

\[
A\cap B=\{\mathrm{SV01},\mathrm{SV04}\}.
\]

| ma_sv | Có ở A? | Có ở B? | Thuộc giao? |
| --- | --- | --- | --- |
| SV01 | Có | Có | Có. |
| SV02 | Có | Không | Không. |
| SV03 | Không | Có | Không. |
| SV04 | Có | Có | Có. |

### 4.2. Cách đọc nghiệp vụ

`A ∩ B` trả lời:

> Những sinh viên đăng ký **đồng thời DB101 và NET102** trong học kỳ 2026-1 là ai?

Giao hữu ích khi cần tìm:

- Người dùng có mặt trong **cả hai** danh sách đủ điều kiện.
- Sản phẩm được cung cấp bởi **cả hai** nhà cung cấp.
- Định danh tồn tại trong **cả nguồn A và nguồn B** khi đối soát.

**Giao rỗng** không có nghĩa hai bảng nguồn đều rỗng. Nó chỉ nói **không có bộ nào chung** trong phạm vi hai quan hệ đang so.

### 4.3. SQL tương ứng

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

INTERSECT

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

Với `INTERSECT` mặc định, kết quả có **mỗi dòng chung nhiều nhất một lần**. Kết quả kỳ vọng là hai hàng `SV01` và `SV04`.

## 5. Phép hiệu: \(A-B\)

### 5.1. Định nghĩa

**Phép hiệu** lấy các bộ thuộc **`A` nhưng không thuộc `B`**:

\[
A-B=\{t\mid t\in A\ \land\ t\notin B\}.
\]

Với dữ liệu ví dụ:

\[
A-B=\{\mathrm{SV02}\}.
\]

Đọc theo nghiệp vụ:

> Sinh viên đã đăng ký **DB101 nhưng chưa đăng ký NET102** trong học kỳ 2026-1.

Đổi chiều sẽ được kết quả khác:

\[
B-A=\{\mathrm{SV03}\}.
\]

Đọc:

> Sinh viên đã đăng ký **NET102 nhưng chưa đăng ký DB101** trong học kỳ 2026-1.

| Phép toán | Điều kiện | Kết quả |
| --- | --- | --- |
| `A − B` | Có trong A, không có trong B. | `{SV02}` |
| `B − A` | Có trong B, không có trong A. | `{SV03}` |
| `A ∩ B` | Có trong cả hai. | `{SV01, SV04}` |

**Khác với hợp và giao, hiệu không có tính giao hoán.** Thứ tự toán hạng là một phần ý nghĩa của truy vấn.

### 5.2. SQL tương ứng

```sql
-- Có DB101 nhưng không có NET102 ở học kỳ 2026-1.
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'

EXCEPT

SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
ORDER BY ma_sv;
```

Trong SQL tiêu chuẩn và PostgreSQL, từ khóa dùng cho **hiệu** là `EXCEPT`. Một số hệ quản trị hoặc tài liệu dùng tên `MINUS` cho phép toán tương ứng; **không dùng `MINUS` như cú pháp PostgreSQL trong ví dụ này**.

### 5.3. Hiệu khác phủ định toàn bộ tập như thế nào?

`A − B` **không** phải “tất cả sinh viên **không** học NET102”. Nó chỉ tìm trong **phạm vi A**, tức những sinh viên học DB101. Một sinh viên chưa học cả hai môn **không thuộc kết quả**.

Để tính phần bù của `B` trong **toàn bộ sinh viên** cần xác định một tập vũ trụ `U` (ví dụ `π_ma_sv(SINH_VIEN)`), rồi mới dùng `U − B`.

Nếu không xác định tập vũ trụ, phát biểu “tất cả người không thuộc B” thường không đủ rõ ràng về phạm vi.

## 6. Điều kiện tương thích lược đồ (*union compatibility*)

**Không thể dùng hợp, giao, hiệu giữa hai quan hệ tùy ý.** Ba phép toán là các phép toán tập hợp trên **cùng loại bộ**. Muốn so sánh bộ “đã bằng nhau hay chưa”, hai quan hệ phải được căn chỉnh về **một cấu trúc kết quả tương thích**.

### 6.1. Hai yêu cầu cốt lõi

Trong cách trình bày đại số quan hệ thông dụng:

1. **Cùng bậc (arity/degree):** Hai quan hệ phải có **cùng số thuộc tính**.
2. **Miền giá trị tương ứng phù hợp:** Các thuộc tính ở những vị trí/cặp tương ứng phải có **miền giá trị hoặc kiểu tương thích** để so sánh các bộ.

Với **đại số quan hệ có thuộc tính được đặt tên**, cần thêm một thao tác mô hình hóa:

3. **Căn chỉnh tên và ý nghĩa thuộc tính:** Hai toán hạng cần cùng tập tên thuộc tính tương ứng, hoặc được **đổi tên** (`ρ`) để thành một lược đồ chung trước khi thực hiện phép toán.

Trong tài liệu dùng mô hình **thuộc tính theo vị trí**, điều kiện thường được nói ngắn là “cùng số cột và miền tương ứng”. Trong mô hình **thuộc tính theo tên**, việc so khớp/đổi tên làm rõ cách nhận diện từng trường. Hai cách diễn đạt có chung mục đích: **không hợp hoặc trừ các bộ không cùng cấu trúc được xác định rõ**.

### 6.2. Các ví dụ về tương thích

| Lược đồ R | Lược đồ S | Có thể dùng trực tiếp? | Giải thích |
| --- | --- | --- | --- |
| `R(ma_sv)` | `S(ma_sv)` | Có, nếu cùng miền mã sinh viên. | Cùng một thuộc tính và ý nghĩa. |
| `R(ma_sv, hoc_ky)` | `S(ma_sv, hoc_ky)` | Có, nếu kiểu/miền phù hợp. | Hai bộ thuộc tính tương ứng. |
| `R(ma_sv, hoc_ky)` | `S(ma_sv)` | **Không.** | Khác số thuộc tính (2 so với 1). |
| `R(ma_sv)` | `S(ma_hoc_vien)` | Cần căn chỉnh tên trong đại số quan hệ có tên. | Có thể dùng đổi tên `ρ` nếu là cùng miền định danh. |
| `R(ma_sv, hoc_ky)` | `S(hoc_ky, ma_sv)` | Cần căn chỉnh thứ tự khi chuyển sang SQL. | Các tên có thể là cùng tập, nhưng thứ tự cột `SELECT` phải khớp ý định. |
| `R(ma_sv)` | `S(ma_sp)` | Có thể tương thích về kiểu chuỗi nhưng **sai ngữ nghĩa** nếu đang so mã sinh viên với mã sản phẩm. | Cần bảo đảm miền nghiệp vụ có ý nghĩa tương ứng, không chỉ cùng kiểu SQL. |

**Tương thích về kiểu kỹ thuật chưa chắc tương thích về ý nghĩa.** Hai cột đều là `VARCHAR(20)` không có nghĩa có thể so “mã nhân viên” với “mã đơn hàng” mà kết quả có giá trị nghiệp vụ.

### 6.3. Sai số lượng thuộc tính

Giả sử:

```text
R(ma_sv, hoc_ky)
S(ma_sv)
```

Phép `R ∪ S` **không hợp lệ** vì một bộ của `R` có hai thành phần còn một bộ của `S` có một thành phần.

Nếu câu hỏi chỉ quan tâm **mã sinh viên**, hãy chiếu `R`:

\[
\pi_{\text{ma\_sv}}(R)\cup S.
\]

Nếu câu hỏi quan tâm **cặp (sinh viên, học kỳ)**, phải tìm một nguồn khác cũng có cả hai thuộc tính; không nên tự đặt một giá trị học kỳ tùy tiện chỉ để làm cho số cột bằng nhau.

### 6.4. Đổi tên thuộc tính khi bản chất dữ liệu giống nhau

Ví dụ:

```text
R(ma_sv)
S(ma_hoc_vien)
```

Giả sử `ma_sv` và `ma_hoc_vien` **thật sự cùng miền định danh sinh viên**. Ta có thể đổi tên thuộc tính của `S` để lược đồ khớp với `R`.

\[
R\cup \rho_{\text{ma\_sv}\leftarrow\text{ma\_hoc\_vien}}(S).
\]

Ký hiệu \(\rho\) thể hiện **đổi tên**: kết quả của `S` sau đổi tên có thuộc tính `ma_sv`. Một số giáo trình dùng thứ tự tham số/ký hiệu `ρ` khác nhau; hãy đọc theo ý nghĩa “đổi `ma_hoc_vien` thành `ma_sv`”.

Trong SQL, ta dùng bí danh cột để diễn đạt ý định:

```sql
-- Ví dụ cú pháp; giả định hai bảng nguon_a và nguon_b tồn tại.
SELECT ma_sv AS ma_hoc_vien_chung
FROM nguon_a
UNION
SELECT ma_hoc_vien AS ma_hoc_vien_chung
FROM nguon_b;
```

Hai nguồn `nguon_a` và `nguon_b` chỉ minh họa cách căn chỉnh tên; chúng **không thuộc bộ dữ liệu `dang_ky` được tạo ở phần thực hành bên dưới**.

### 6.5. Thứ tự cột trong SQL khác nguyên tắc đặt tên của mô hình quan hệ

SQL ghép cột của hai nhánh tập hợp **theo vị trí trong danh sách `SELECT`**, không tự dò theo tên hoặc alias giống nhau.

Ví dụ:

```sql
-- Ý định: hai nhánh đều trả (ma_sv, hoc_ky).
SELECT ma_sv, hoc_ky FROM nguon_a
UNION
SELECT ma_sv, hoc_ky FROM nguon_c;
```

Nếu nhánh thứ hai vô tình viết `SELECT hoc_ky, ma_sv`, hệ quản trị:

- Có thể báo lỗi vì các kiểu không tương thích; **hoặc**
- Có thể chấp nhận nếu các kiểu tương thích, nhưng dữ liệu **bị xếp sai cột**.

Điều này đặc biệt nguy hiểm khi cả hai cột đều là chuỗi. Vì vậy, với phép tập hợp hãy **liệt kê cột rõ ràng, căn chỉnh thứ tự và kiểm tra ý nghĩa**, hạn chế `SELECT *`.

## 7. Một ví dụ có hai thuộc tính: so sánh cả bộ chứ không so một cột

Giả sử có hai quan hệ:

```text
R(ma_sv, hoc_ky)
S(ma_sv, hoc_ky)
```

Trong đó:

```text
R = {
  (SV01, 2026-1),
  (SV02, 2026-1),
  (SV01, 2026-2)
}

S = {
  (SV01, 2026-1),
  (SV02, 2026-2),
  (SV01, 2026-2)
}
```

Kết quả:

| Phép toán | Các bộ kết quả |
| --- | --- |
| `R ∪ S` | `(SV01, 2026-1)`, `(SV01, 2026-2)`, `(SV02, 2026-1)`, `(SV02, 2026-2)` |
| `R ∩ S` | `(SV01, 2026-1)`, `(SV01, 2026-2)` |
| `R − S` | `(SV02, 2026-1)` |
| `S − R` | `(SV02, 2026-2)` |

**Hai bộ bằng nhau khi các thành phần tương ứng bằng nhau.** Một sinh viên `SV02` xuất hiện trong cả hai quan hệ nhưng **khác học kỳ**, nên hai bộ `(SV02, 2026-1)` và `(SV02, 2026-2)` **không phải bộ chung**.

Nếu muốn so sánh **chỉ sinh viên**, phải chiếu trước:

\[
\pi_{\text{ma\_sv}}(R)\cap \pi_{\text{ma\_sv}}(S)
=\{\mathrm{SV01},\mathrm{SV02}\}.
\]

Kết quả này khác với \(\pi_{\text{ma\_sv}}(R\cap S)=\{\mathrm{SV01}\}\). Thứ tự áp dụng phép chiếu và phép giao **có thể làm thay đổi câu hỏi**. Không được bỏ cột học kỳ mà chưa cân nhắc ý nghĩa.

## 8. Thực hành PostgreSQL từ dữ liệu đến ba kết quả

Các câu SQL sau tạo một **bộ dữ liệu độc lập**, có thể chạy trong database thử nghiệm. Nếu đã có bảng `dang_ky` cùng tên trong schema hiện hành, hãy sử dụng schema thử nghiệm riêng hoặc điều chỉnh tên bảng; không chạy DDL ghi đè bảng đang vận hành.

### 8.1. Tạo bảng và thêm dữ liệu

```sql
CREATE TABLE dang_ky (
    ma_sv VARCHAR(20) NOT NULL,
    ma_hp VARCHAR(20) NOT NULL,
    hoc_ky VARCHAR(20) NOT NULL,
    PRIMARY KEY (ma_sv, ma_hp, hoc_ky)
);

INSERT INTO dang_ky (ma_sv, ma_hp, hoc_ky) VALUES
    ('SV01', 'DB101',  '2026-1'),
    ('SV01', 'NET102', '2026-1'),
    ('SV02', 'DB101',  '2026-1'),
    ('SV03', 'NET102', '2026-1'),
    ('SV04', 'DB101',  '2026-1'),
    ('SV04', 'NET102', '2026-1'),
    ('SV05', 'DB101',  '2026-2'),
    ('SV05', 'NET102', '2026-2');
```

`PRIMARY KEY (ma_sv, ma_hp, hoc_ky)` bảo đảm không trùng cùng một lần đăng ký theo bộ ba thuộc tính. Đây là một **giả định nghiệp vụ** để bộ dữ liệu mẫu đơn giản: nếu sinh viên được đăng ký lại một học phần nhiều lần trong cùng học kỳ, thiết kế khóa phải được xem lại.

### 8.2. Dùng CTE để nhìn rõ hai quan hệ A và B

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT 'A' AS nguon, ma_sv FROM a
UNION ALL
SELECT 'B' AS nguon, ma_sv FROM b
ORDER BY nguon, ma_sv;
```

Truy vấn này trả các mã trong A và B kèm nhãn nguồn để quan sát, nên dùng `UNION ALL` có chủ đích: cùng `SV01` xuất hiện **hai hàng khác nhau theo cột nhãn `nguon`**. Đó là **bảng trình bày nguồn**, không phải kết quả `A ∪ B`.

### 8.3. Tính hợp từ hai CTE

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
UNION
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Kỳ vọng bốn hàng:

```text
SV01
SV02
SV03
SV04
```

### 8.4. Tính giao

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
INTERSECT
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Kỳ vọng hai hàng `SV01` và `SV04`.

### 8.5. Tính hiệu A − B

```sql
WITH
a AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
),
b AS (
    SELECT DISTINCT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
)
SELECT ma_sv FROM a
EXCEPT
SELECT ma_sv FROM b
ORDER BY ma_sv;
```

Kỳ vọng một hàng `SV02`. Nếu đổi thứ tự hai nhánh, kết quả là `SV03`.

### 8.6. Vì sao không thể dùng JOIN thay phép hợp một cách máy móc?

`JOIN` kết hợp các bộ theo điều kiện ghép, thường nhằm **mở rộng thông tin** từ hai quan hệ. `UNION` ghép các bộ **theo chiều dọc** trên cùng cấu trúc lược đồ; `INTERSECT` tìm bộ chung; `EXCEPT` tìm bộ chỉ có ở một phía.

Ví dụ:

```sql
SELECT DISTINCT a.ma_sv
FROM (
    SELECT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1'
) AS a
JOIN (
    SELECT ma_sv
    FROM dang_ky
    WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
) AS b ON b.ma_sv = a.ma_sv;
```

Truy vấn `JOIN` này có thể trả tập sinh viên giống **giao**, vì ta chỉ chiếu mã sinh viên và ghép theo mã đó. Nhưng đây là **một cách viết cụ thể**, không phải `JOIN` và `INTERSECT` đồng nghĩa trong mọi trường hợp. Khi quan hệ có nhiều cột, dòng trùng hoặc `NULL`, phải xem kỹ **cột so sánh** và **ngữ nghĩa kết quả**.

## 9. Khác biệt lớn: đại số quan hệ tập hợp và SQL có dòng trùng

### 9.1. `UNION` và `UNION ALL`

Trong SQL:

- `UNION`: trả về những dòng thuộc ít nhất một nhánh, **loại các dòng trùng**.
- `UNION ALL`: **giữ tất cả lần xuất hiện** của dòng từ các nhánh; thường không cần bước loại trùng.

Nếu `A` chứa `SV01` một lần và `B` cũng chứa `SV01` một lần:

| Cách ghép | Số lần `SV01` xuất hiện |
| --- | ---: |
| `A UNION B` | 1 |
| `A UNION ALL B` | 2 |

Vì `UNION ALL` có thể chứa bản sao trùng, nó **không tương đương** phép hợp tập hợp thuần túy.

### 9.2. `INTERSECT ALL` và `EXCEPT ALL` ở PostgreSQL

PostgreSQL hỗ trợ các biến thể `ALL` để giữ ngữ nghĩa **đa tập (multiset)**:

| Toán tử | Số lần xuất hiện của một bộ `t` trong kết quả |
| --- | --- |
| `R UNION ALL S` | `count_R(t) + count_S(t)` |
| `R INTERSECT ALL S` | `min(count_R(t), count_S(t))` |
| `R EXCEPT ALL S` | `max(count_R(t) − count_S(t), 0)` |

Trong đó `count_R(t)` là số lần xuất hiện của bộ `t` trong dữ liệu nguồn `R`. Những công thức này là về **số lần xuất hiện của cả bộ**, không phải về `COUNT` trên một cột bất kỳ.

### 9.3. Ví dụ có bản ghi trùng

Giả sử hai đầu vào SQL:

```text
R = [A, A, B, C]
S = [A, B, B, D]
```

| Phép toán | Kết quả tính theo bản sao |
| --- | --- |
| `R UNION S` | `A, B, C, D` |
| `R UNION ALL S` | `A×3, B×3, C×1, D×1` |
| `R INTERSECT S` | `A, B` |
| `R INTERSECT ALL S` | `A×1, B×1` |
| `R EXCEPT S` | `C` |
| `R EXCEPT ALL S` | `A×1, C×1` |
| `S EXCEPT ALL R` | `B×1, D×1` |

Ở ví dụ này, `R EXCEPT ALL S` **vẫn còn một bản sao A** vì R có hai A còn S chỉ có một A. Trong hiệu tập hợp `R − S`, **không còn A nào**, vì A đã xuất hiện ở S.

SQL có thể chạy để quan sát:

```sql
WITH
r(k) AS (
    VALUES ('A'), ('A'), ('B'), ('C')
),
s(k) AS (
    VALUES ('A'), ('B'), ('B'), ('D')
)
SELECT k FROM r
EXCEPT ALL
SELECT k FROM s
ORDER BY k;
-- Kết quả: A, C (mỗi giá trị một dòng).
```

Muốn quan sát `INTERSECT ALL` hoặc `UNION ALL`, thay từ khóa trong chính truy vấn mẫu. Không phải mọi hệ quản trị và mọi phiên bản đều hỗ trợ đầy đủ `INTERSECT ALL`/`EXCEPT ALL`; cần đối chiếu cú pháp nơi triển khai.

### 9.4. Bảng SQL không phải tự động là tập hợp theo nghĩa đại số quan hệ

SQL cho phép hai hàng giống nhau nếu không có khóa/ràng buộc duy nhất phù hợp. Câu lệnh `SELECT ma_sv FROM dang_ky` cũng có thể trả cùng mã nhiều lần vì sinh viên có nhiều học phần.

Trong đại số quan hệ:

\[
\pi_{\text{ma\_sv}}(\text{DANG\_KY})
\]

là một **tập mã sinh viên**. Muốn nhìn đúng tập đó trong SQL, thường viết:

```sql
SELECT DISTINCT ma_sv
FROM dang_ky;
```

Các phép `UNION`, `INTERSECT`, `EXCEPT` mặc định đã loại trùng ở kết quả, nhưng khi ghép những biểu thức khác (JOIN, COUNT, tổng hợp), việc phân biệt **tập** với **đa tập** vẫn rất quan trọng.

## 10. `NULL`: một khác biệt cần biết khi đối chiếu với SQL

Trong đại số quan hệ cổ điển, các tập bộ được so sánh theo giá trị thuộc miền; khái niệm `NULL` cùng logic ba giá trị của SQL **không phải bộ phận của mô hình tập hợp thuần túy**.

Trong SQL, `NULL = NULL` **không trả TRUE** mà trả `UNKNOWN`. Tuy nhiên, với các phép toán tập hợp loại trùng như `UNION`, `INTERSECT` và `EXCEPT`, PostgreSQL xét các giá trị `NULL` ở vị trí tương ứng là **không phân biệt nhau** khi xác định dòng trùng hoặc dòng chung.

Ví dụ PostgreSQL:

```sql
-- Quan sát giao có NULL (chỉ một dòng NULL sau loại trùng).
SELECT x
FROM (VALUES (NULL::integer), (1)) AS r(x)
INTERSECT
SELECT x
FROM (VALUES (NULL::integer), (2)) AS s(x);
-- Kết quả: một hàng với x = NULL.
```

Và:

```sql
SELECT x
FROM (VALUES (NULL::integer), (1)) AS r(x)
EXCEPT
SELECT x
FROM (VALUES (NULL::integer), (2)) AS s(x);
-- Kết quả: một hàng với x = 1.
```

Đừng suy rằng `NULL` sẽ **không thể giao nhau** chỉ vì biểu thức `NULL = NULL` không đúng theo nghĩa TRUE.

### 10.1. Vì sao `NOT IN` có thể khác `EXCEPT`?

`NOT IN` chịu ảnh hưởng của `NULL` và logic ba giá trị trong SQL. Nếu danh sách/tập con có `NULL`, nhiều phép kiểm tra `x NOT IN (...)` có thể cho `UNKNOWN` thay vì `TRUE`, khiến dòng bị lọc ngoài dự kiến.

Ví dụ:

```sql
SELECT 1 AS x
WHERE 1 NOT IN (SELECT y FROM (VALUES (2), (NULL)) AS s(y));
-- Không trả hàng vì kết quả điều kiện là UNKNOWN.
```

Trong khi:

```sql
SELECT 1 AS x
EXCEPT
SELECT y FROM (VALUES (2), (NULL)) AS s(y);
-- Trả về 1.
```

Để diễn đạt hiệu tập hợp bằng `NOT EXISTS`, phải xác định **cách so sánh các cột**. Với khóa `NOT NULL`:

```sql
SELECT DISTINCT a.ma_sv
FROM dang_ky AS a
WHERE a.ma_hp = 'DB101'
  AND a.hoc_ky = '2026-1'
  AND NOT EXISTS (
      SELECT 1
      FROM dang_ky AS b
      WHERE b.ma_sv = a.ma_sv
        AND b.ma_hp = 'NET102'
        AND b.hoc_ky = '2026-1'
  );
```

Truy vấn này trả `SV02` và tương đương `A − B` trong bộ dữ liệu mẫu nhờ `ma_sv` không `NULL` và phạm vi lọc thống nhất. Nếu so sánh các cột có thể `NULL` và muốn mô phỏng ngữ nghĩa loại trùng của phép tập hợp, cần dùng phép so sánh `NULL` phù hợp, ví dụ `IS NOT DISTINCT FROM` trong PostgreSQL, và kiểm tra cả số cột liên quan.

## 11. Một số tính chất đại số cần ghi nhớ

Khi `R` và `S` là **hai quan hệ tương thích lược đồ**, các tính chất sau đúng theo **ngữ nghĩa tập hợp**:

| Tính chất | Biểu thức | Giải thích |
| --- | --- | --- |
| Giao hoán của hợp | \(R\cup S=S\cup R\) | Đổi hai đầu vào không đổi tập kết quả. |
| Giao hoán của giao | \(R\cap S=S\cap R\) | Bộ chung không phụ thuộc thứ tự nguồn. |
| Không giao hoán của hiệu | \(R-S\ne S-R\) trong nhiều trường hợp | Hiệu trả bộ chỉ thuộc phía bên trái. |
| Lũy đẳng của hợp | \(R\cup R=R\) | Một tập hợp với chính nó không tạo bản sao trùng. |
| Lũy đẳng của giao | \(R\cap R=R\) | Mọi bộ của R đều chung với R. |
| Hiệu với chính nó | \(R-R=\varnothing\) | Không còn bộ nào. |
| Hợp với tập rỗng | \(R\cup\varnothing=R\) | Không thêm bộ. |
| Giao với tập rỗng | \(R\cap\varnothing=\varnothing\) | Không có bộ chung. |
| Hiệu với tập rỗng | \(R-\varnothing=R\) | Không loại bộ nào. |
| Giao từ hiệu | \(R\cap S=R-(R-S)\) | Lấy R rồi bỏ những phần tử của R không thuộc S. |
| Hiệu với giao | \(R-S=R-(R\cap S)\) | Loại những phần tử chung khỏi R. |

Các tính chất này hữu ích để **biến đổi biểu thức truy vấn** và tự kiểm tra kết quả.

### 11.1. Ví dụ: biểu diễn giao chỉ với phép hiệu

\[
A\cap B=A-(A-B).
\]

Trong ví dụ:

```text
A       = {SV01, SV02, SV04}
A - B   = {SV02}
A-(A-B) = {SV01, SV04} = A ∩ B
```

Đây là đồng nhất thức **trên tập hợp**. Nếu dùng biến thể `ALL` với số lần xuất hiện, phải xét lại các phép biến đổi theo **ngữ nghĩa đa tập**, không tự thay thế từ khóa rồi cho rằng mọi quy tắc tập hợp giữ nguyên.

### 11.2. Hợp, giao và hiệu liên quan thế nào đến tập vũ trụ?

Nếu `R` và `S` đều là tập con của một tập vũ trụ `U` đã xác định, phần bù của `R` trong `U` là `U − R`. Khi đó có thể áp dụng các quy tắc De Morgan:

\[
U-(R\cup S)=(U-R)\cap(U-S),
\]

\[
U-(R\cap S)=(U-R)\cup(U-S).
\]

**Cảnh báo phạm vi:** `U` phải là một **quan hệ tương thích lược đồ** và có ý nghĩa nghiệp vụ rõ ràng, ví dụ toàn bộ mã sinh viên đang hoạt động. Không có một “tập mọi bộ của mọi bảng” mặc định trong cơ sở dữ liệu.

## 12. Kết hợp nhiều phép toán: phải xác định thứ tự đánh giá

Biểu thức:

\[
(A\cup B)-C
\]

nghĩa là **thuộc A hoặc B nhưng không thuộc C**.

Trong khi:

\[
A\cup(B-C)
\]

nghĩa là **thuộc A, hoặc thuộc B mà không thuộc C**. Hai biểu thức này **có thể khác nhau** nếu A chứa bộ cũng nằm trong C.

Ví dụ:

```text
A = {1, 2}
B = {2, 3}
C = {1}

(A ∪ B) − C = {2, 3}
A ∪ (B − C) = {1, 2, 3}
```

**Trong PostgreSQL**, `INTERSECT` có mức ưu tiên cao hơn `UNION` và `EXCEPT`; `UNION` và `EXCEPT` được xét từ trái sang phải ở cùng mức ưu tiên. Những hệ quản trị khác có thể có khác biệt hoặc hạn chế cú pháp.

Để bảo đảm đúng nghĩa và dễ đọc, hãy dùng **ngoặc** khi phối hợp nhiều toán tử. Ví dụ:

```sql
-- PostgreSQL: kết hợp ba tập xác định trong các CTE.
WITH
a(x) AS (VALUES (1), (2)),
b(x) AS (VALUES (2), (3)),
c(x) AS (VALUES (1))
SELECT x
FROM (
    (SELECT x FROM a
     UNION
     SELECT x FROM b)
    EXCEPT
    SELECT x FROM c
) AS ket_qua
ORDER BY x;
-- Kết quả: 2, 3.
```

Không đặt `ORDER BY` tùy tiện trong từng nhánh nếu điều quan tâm là **tập kết quả cuối**. Với truy vấn kết hợp tập hợp, một `ORDER BY` cuối cùng thường đủ để kiểm soát thứ tự hiển thị.

## 13. Những nhầm lẫn thường gặp

**Nhầm lẫn 1 — “Hai bảng bất kỳ đều hợp được.”**  
Không. Các quan hệ cần cùng số thuộc tính, miền/kiểu tương ứng phù hợp và các thuộc tính được căn chỉnh đúng ý nghĩa. Nhiều ví dụ phải dùng `π` hoặc `ρ` trước.

**Nhầm lẫn 2 — “Cùng hai cột là đủ, không cần quan tâm vị trí.”**  
Không trong SQL. `UNION`, `INTERSECT`, `EXCEPT` ghép cột **theo vị trí** của hai `SELECT`, không tự khớp theo tên.

**Nhầm lẫn 3 — “Dùng `SELECT *` cho tiện.”**  
Không nên khi kết hợp các nguồn. Thay đổi schema hoặc thứ tự cột có thể làm phép tập hợp lỗi hoặc so nhầm dữ liệu. Hãy liệt kê danh sách cột.

**Nhầm lẫn 4 — “`UNION` có nghĩa hoặc A hoặc B, nhưng không được cả hai.”**  
Không. Hợp là **hoặc bao hàm**, nên bộ chung vẫn xuất hiện, chỉ **một lần** trong kết quả tập hợp.

**Nhầm lẫn 5 — “`A − B` giống `B − A`.”**  
Không. Hiệu có hướng; cần đọc lại phía nào là tập bị loại, phía nào là tập dùng để loại.

**Nhầm lẫn 6 — “`UNION ALL` luôn tương đương phép hợp của đại số quan hệ.”**  
Không. `UNION ALL` giữ các bản sao trùng, còn phép hợp quan hệ thuần túy không.

**Nhầm lẫn 7 — “Một sinh viên có trong hai bảng nghĩa là cả bộ giống nhau.”**  
Không khi quan hệ có nhiều thuộc tính: cặp `(SV02, 2026-1)` khác `(SV02, 2026-2)`.

**Nhầm lẫn 8 — “`NOT IN` với `NULL` luôn an toàn để thay `EXCEPT`.”**  
Không. `NOT IN` có thể lọc sai do `UNKNOWN`. Với bài toán đối soát tập khóa, `EXCEPT` hoặc `NOT EXISTS` được viết đúng thường rõ ràng hơn.

**Nhầm lẫn 9 — “`INTERSECT` giống JOIN trong mọi trường hợp.”**  
Không. JOIN ghép các thuộc tính/hàng dựa trên điều kiện, có thể tạo nhiều kết quả; INTERSECT trả **bộ hoàn chỉnh chung** của hai quan hệ cùng cấu trúc.

**Nhầm lẫn 10 — “Kết quả phép toán tập hợp có thứ tự tự nhiên.”**  
Không. Dùng `ORDER BY` cuối cùng nếu cần thứ tự trình bày ổn định.

## 14. Bài tập tự kiểm tra

### Câu 1 — Tính tay ba phép toán

Cho:

```text
R(ma_hv) = {H01, H02, H04, H05}
S(ma_hv) = {H02, H03, H05}
```

Tính `R ∪ S`, `R ∩ S`, `R − S`, `S − R`.

*Gợi ý đáp án:*

```text
R ∪ S = {H01, H02, H03, H04, H05}
R ∩ S = {H02, H05}
R − S = {H01, H04}
S − R = {H03}
```

### Câu 2 — Kiểm tra lược đồ

Có thể dùng `R(ma_sv, hoc_ky) UNION S(ma_sv)` trực tiếp không? Nếu chỉ muốn tập mã sinh viên, nên làm gì?

*Gợi ý đáp án:* Không vì khác số thuộc tính. Dùng phép chiếu `π_ma_sv(R)` để có cấu trúc một cột, rồi hợp với `S` nếu miền mã sinh viên tương thích.

### Câu 3 — Đổi tên

`DANG_KY_MOI(ma_hoc_vien)` và `DANG_KY_CU(ma_sv)` đều chứa **cùng hệ mã học viên**. Viết ý tưởng đại số quan hệ để tìm những học viên có trong cả hai nguồn.

*Gợi ý đáp án:* Đổi tên `ma_hoc_vien` thành `ma_sv` trong nguồn mới rồi lấy **giao** với nguồn cũ, ví dụ:

\[
\rho_{\text{ma\_sv}\leftarrow\text{ma\_hoc\_vien}}
(\text{DANG\_KY\_MOI})
\cap \text{DANG\_KY\_CU}.
\]

### Câu 4 — Hiệu hai cột

Giả sử:

```text
R(ma_sv, hoc_ky) = {(SV01, 2026-1), (SV01, 2026-2)}
S(ma_sv, hoc_ky) = {(SV01, 2026-2)}
```

Kết quả `R − S` là gì?

*Gợi ý đáp án:* Chỉ có `(SV01, 2026-1)`. Hai bộ giống mã sinh viên nhưng khác học kỳ vẫn khác nhau.

### Câu 5 — Trùng lặp

Đầu vào SQL có `R=[A,A,B]` và `S=[A,B,B]`. Hãy tính:

- `R UNION S`.
- `R UNION ALL S`.
- `R INTERSECT ALL S`.
- `R EXCEPT ALL S`.

*Gợi ý đáp án:*

```text
UNION:          A, B
UNION ALL:      A×3, B×3
INTERSECT ALL:  A×1, B×1
EXCEPT ALL:     A×1
```

### Câu 6 — Câu hỏi về `NULL`

Trong PostgreSQL, hai đầu vào của phép `INTERSECT` đều chứa một dòng có giá trị `NULL` tại cùng một cột. Dòng đó có thể xuất hiện trong kết quả không?

*Gợi ý đáp án:* Có. Trong so sánh bộ cho phép toán tập hợp, PostgreSQL xem các giá trị `NULL` tương ứng là không phân biệt nhau để xác định dòng chung, mặc dù `NULL = NULL` không trả `TRUE` trong biểu thức điều kiện thông thường.

### Câu 7 — Chọn phép toán phù hợp

Hệ thống bán hàng có hai quan hệ một cột cùng miền mã sản phẩm:

```text
SP_CO_TON(ma_sp)
SP_DANG_BAN(ma_sp)
```

Hãy chọn phép toán cho ba câu hỏi:

1. Sản phẩm có tồn kho **và** đang được bán.
2. Sản phẩm đang bán **nhưng** không có trong tập còn tồn kho.
3. Sản phẩm xuất hiện trong **ít nhất một** tập.

*Gợi ý đáp án:* Lần lượt là **giao**, **`SP_DANG_BAN − SP_CO_TON`**, **hợp**.

### Câu 8 — Truy vấn thực hành

Dựa vào bảng `dang_ky` ở mục 8, hãy viết SQL tìm sinh viên học `NET102` nhưng **không** học `DB101` trong học kỳ 2026-1.

*Gợi ý đáp án:*

```sql
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'NET102' AND hoc_ky = '2026-1'
EXCEPT
SELECT ma_sv
FROM dang_ky
WHERE ma_hp = 'DB101' AND hoc_ky = '2026-1';
-- Kết quả: SV03.
```

### Câu 9 — Tại sao chiếu trước có thể đổi ý nghĩa?

Với các quan hệ `R(ma_sv, hoc_ky)` và `S(ma_sv, hoc_ky)` ở mục 7, tại sao:

\[
\pi_{\text{ma\_sv}}(R\cap S)
\]

khác:

\[
\pi_{\text{ma\_sv}}(R)\cap
\pi_{\text{ma\_sv}}(S)?
\]

*Gợi ý đáp án:* Giao **trước khi chiếu** đòi **cả mã sinh viên và học kỳ** cùng khớp; chiếu trước bỏ yêu cầu trùng học kỳ rồi mới tìm mã sinh viên chung. Ví dụ `SV02` thuộc giao sau chiếu nhưng không thuộc giao đầy đủ.

## Tổng kết

Trong đại số quan hệ, **hợp** \(R\cup S\) giữ những bộ có mặt ở **ít nhất một** đầu vào; **giao** \(R\cap S\) giữ các bộ có mặt ở **cả hai**; **hiệu** \(R-S\) giữ những bộ thuộc `R` **nhưng không thuộc `S`**. Hiệu có hướng, còn hợp và giao có tính giao hoán.

Cả ba phép toán yêu cầu **hai quan hệ tương thích lược đồ**: cùng số thuộc tính, miền giá trị tương ứng phù hợp và được căn chỉnh tên/ý nghĩa thuộc tính theo mô hình đang dùng. Phép chiếu và đổi tên giúp chuẩn bị hai toán hạng hợp lệ; trong SQL phải đặc biệt để ý **thứ tự các cột**.

Trong PostgreSQL, `UNION`, `INTERSECT` và `EXCEPT` diễn đạt các phép tập hợp với kết quả mặc định **không trùng dòng**. Các biến thể `ALL` dùng ngữ nghĩa **đa tập**, còn `NULL`, `ORDER BY`, `JOIN` và `NOT IN` có những quy tắc riêng cần hiểu khi chuyển từ lý thuyết sang câu lệnh thực tế. Nắm chắc ba phép toán này giúp viết truy vấn rõ ý nghĩa và đối soát tập khóa, kết nối dữ liệu đáng tin cậy.
