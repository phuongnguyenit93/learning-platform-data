# Quan hệ, bộ và thuộc tính: nền tảng lý thuyết của bảng, hàng và cột

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích được **quan hệ (relation)**, **bộ (tuple)**, **thuộc tính (attribute)** và **miền giá trị (domain)** trong mô hình dữ liệu quan hệ.
2. Đọc và viết ký hiệu lược đồ quan hệ; phân biệt **lược đồ** với **trạng thái dữ liệu** của quan hệ tại một thời điểm.
3. Phân biệt chính xác quan hệ toán học với cách một hệ quản trị cơ sở dữ liệu quan hệ (RDBMS) thể hiện bằng **bảng, hàng, cột** trong SQL.
4. Hiểu vai trò của khóa, ràng buộc miền, ràng buộc thực thể và khóa ngoại đối với tính toàn vẹn.
5. Sử dụng những phép toán quan hệ cơ bản để giải thích cách SQL truy xuất và kết hợp dữ liệu.

Đây là bài nền tảng của chương **Mô hình quan hệ** thuộc `DATABASE_FUNDAMENTALS`. Nắm vững ba khái niệm quan hệ–bộ–thuộc tính giúp tiếp cận có hệ thống các chủ đề tiếp theo: cấu trúc bảng, khóa và ràng buộc, chuẩn hóa, SQL, giao dịch và lựa chọn cơ sở dữ liệu.

## 1. Từ dữ liệu thực tế đến mô hình quan hệ

Giả sử một trường học cần quản lý sinh viên, học phần và những lần sinh viên đăng ký học. Ta có ba nhóm thông tin:

- Sinh viên có mã sinh viên, họ tên và năm sinh.
- Học phần có mã học phần và tên học phần.
- Đăng ký học xác định sinh viên nào tham gia học phần nào, vào ngày nào.

Thay vì đặt mọi thông tin vào một danh sách dài, ta mô tả chúng bằng các **quan hệ** và mối liên hệ được xác định bởi giá trị của các thuộc tính:

```mermaid
flowchart LR
    S["SINH_VIEN<br/>ma_sv · ho_ten · nam_sinh"] 
    D["DANG_KY<br/>ma_sv · ma_hp · ngay_dang_ky"]
    H["HOC_PHAN<br/>ma_hp · ten_hp"]
    S -->|"Một sinh viên có thể có nhiều đăng ký"| D
    H -->|"Một học phần có thể có nhiều đăng ký"| D
```

Lược đồ trên giúp người học hình dung cách chia thông tin thành các nhóm có ý nghĩa. Sau đây ta xác định chính xác các thuật ngữ, bắt đầu từ tầng lý thuyết thay vì chỉ nhìn bảng SQL.

## 2. Quan hệ (relation): tập hợp các bộ dữ liệu

Trong mô hình quan hệ, **quan hệ** có thể được hiểu là một **tập hợp các bộ** có cùng cấu trúc thuộc tính. Các thuộc tính mang tên và có miền giá trị xác định.

Ví dụ, quan hệ `SINH_VIEN` tại một thời điểm:

| ma_sv | ho_ten | nam_sinh |
| ---: | --- | ---: |
| 101 | Nguyễn An | 2004 |
| 102 | Trần Bình | 2003 |
| 103 | Lê Chi | 2004 |

**Quan hệ không đồng nghĩa với “mối liên hệ giữa hai bảng”** trong cách nói thường ngày. Trong lý thuyết, chính toàn bộ bảng logic `SINH_VIEN` trên biểu diễn một *relation*; quan hệ tham chiếu giữa `DANG_KY` và `SINH_VIEN` là một ý nghĩa khác, thường được thể hiện bằng **khóa ngoại**.

### 2.1. Định nghĩa toán học

Giả sử một quan hệ `R` có các thuộc tính `A₁, A₂, …, Aₙ`, với miền giá trị tương ứng `D₁, D₂, …, Dₙ`. Khi biểu diễn theo một thứ tự thuộc tính đã chọn, quan hệ là tập con của tích Descartes:

\[
R \subseteq D_1 \times D_2 \times \cdots \times D_n
\]

Mỗi phần tử của `R` là một **bộ** gồm một giá trị hợp lệ cho từng thuộc tính. Ký hiệu tích Descartes là cách mô tả toán học; khi làm việc với thuộc tính có **tên**, ta xác định giá trị theo tên thuộc tính chứ không phụ thuộc vị trí hiển thị của cột.

Ví dụ:

```text
Lược đồ:
  SINH_VIEN(ma_sv: INTEGER, ho_ten: TEXT, nam_sinh: INTEGER)

Một trạng thái của quan hệ:
  {
    (ma_sv=101, ho_ten="Nguyễn An",  nam_sinh=2004),
    (ma_sv=102, ho_ten="Trần Bình", nam_sinh=2003),
    (ma_sv=103, ho_ten="Lê Chi",   nam_sinh=2004)
  }
```

Trong một quan hệ theo mô hình toán học cổ điển, có các đặc điểm quan trọng:

1. **Không có hai bộ trùng nhau hoàn toàn.** Quan hệ là một *tập hợp*, không phải một danh sách cho phép phần tử lặp.
2. **Không có thứ tự hàng về mặt logic.** Đổi chỗ các bộ không tạo ra quan hệ mới.
3. **Thứ tự cột khi hiển thị không tạo ra ý nghĩa nghiệp vụ mới.** Giá trị được nhận diện bằng thuộc tính; đổi thứ tự trình bày không thay đổi quan hệ nếu tên và các giá trị tương ứng vẫn giữ nguyên.
4. **Mỗi bộ có giá trị cho từng thuộc tính trong miền của nó**, theo cách mô hình cổ điển được định nghĩa.

Những đặc điểm này sẽ cần phân biệt với SQL thực tế, vốn sử dụng một số cơ chế bổ sung như `NULL` và có thể trả về hàng trùng lặp.

## 3. Thuộc tính (attribute) và miền giá trị (domain)

**Thuộc tính** mô tả một đặc trưng của đối tượng trong quan hệ. Trên bảng hiển thị, thuộc tính thường tương ứng với một **cột**, chẳng hạn `ma_sv`, `ho_ten` hoặc `nam_sinh`.

**Miền giá trị** là tập các giá trị được phép gán cho thuộc tính. Ví dụ:

| Thuộc tính | Miền/ý nghĩa dự kiến | Ví dụ hợp lệ | Ví dụ không hợp lệ |
| --- | --- | --- | --- |
| `ma_sv` | Mã số nguyên dương của sinh viên. | `101` | `-5` |
| `ho_ten` | Chuỗi họ tên không rỗng theo quy tắc trường học. | `"Nguyễn An"` | Chuỗi rỗng, nếu bị cấm. |
| `nam_sinh` | Năm sinh trong khoảng chấp nhận được. | `2004` | `-100` |
| `ngay_dang_ky` | Ngày hợp lệ theo lịch. | `2026-09-01` | `2026-02-30` |

Cần phân biệt:

- **Kiểu dữ liệu (data type)** như `INTEGER`, `VARCHAR`, `DATE` quy định kiểu biểu diễn và các phép toán thích hợp.
- **Miền dữ liệu theo nghiệp vụ** có thể hẹp hơn kiểu dữ liệu. Chẳng hạn `INTEGER` cho phép số âm, nhưng mã sinh viên có thể phải lớn hơn 0; `DATE` lưu ngày hợp lệ, nhưng quy tắc đăng ký chỉ cho phép ngày trong kỳ học.
- **Ràng buộc** như `NOT NULL`, `CHECK`, `UNIQUE` giúp RDBMS kiểm tra một phần các quy tắc đã khai báo. Một số quy tắc còn cần thiết kế ở tầng ứng dụng, giao dịch hoặc cơ chế đặc thù của DBMS.

Trong mô hình quan hệ truyền thống, một thuộc tính của một bộ chứa một giá trị thuộc miền của nó. Nguyên tắc **giá trị nguyên tử theo cách sử dụng của hệ thống** thường được liên hệ với dạng chuẩn thứ nhất (1NF). Ví dụ không nên nhét danh sách nhiều mã học phần vào một ô văn bản rồi phải tự tách chuỗi khi truy vấn; thay vào đó có thể tạo quan hệ `DANG_KY` với một bộ cho mỗi cặp sinh viên–học phần. Khái niệm “nguyên tử” phụ thuộc miền và nhu cầu thao tác; không nên đồng nhất máy móc với “không thể chia nhỏ về mặt vật lý”.

## 4. Bộ (tuple): một lần xuất hiện của dữ liệu trong quan hệ

**Bộ** là một phần tử của quan hệ. Trong bảng SQL, bộ được biểu diễn gần tương ứng với một **hàng (row)**.

Ví dụ, ta chọn bộ:

```text
(ma_sv=102, ho_ten="Trần Bình", nam_sinh=2003)
```

Đọc theo nghĩa: có một sinh viên mang mã `102`, tên `Trần Bình`, sinh năm `2003`. Bộ này không tự xác định tất cả thông tin của sinh viên; nó chỉ chứa các thuộc tính được định nghĩa trong quan hệ `SINH_VIEN`.

### 4.1. Số chiều (degree) và lực lượng (cardinality)

Hai phép đếm thường gặp:

| Thuật ngữ | Ý nghĩa | Ví dụ `SINH_VIEN` ở mục 2 |
| --- | --- | ---: |
| **Bậc/arity/degree của quan hệ** | Số thuộc tính trong lược đồ quan hệ. | `3` thuộc tính. |
| **Lực lượng/cardinality của quan hệ** | Số bộ trong một trạng thái cụ thể của quan hệ. | `3` bộ. |

Số thuộc tính thường ổn định khi lược đồ chưa thay đổi, trong khi số bộ có thể tăng/giảm khi thêm hoặc xóa dữ liệu. Cẩn thận với thuật ngữ **cardinality**: trong thiết kế mô hình thực thể–liên kết (ER), nó cũng được dùng để mô tả số lượng thực thể tham gia một liên kết (ví dụ 1–nhiều); ngữ cảnh ở đây là **số bộ trong một quan hệ**.

### 4.2. Bộ khác gì so với một đối tượng trong ứng dụng?

Một hàng `SINH_VIEN` không mặc nhiên chứa các đăng ký học phần của sinh viên đó. Dữ liệu liên quan được lưu ở `DANG_KY` và tra cứu bằng giá trị `ma_sv`. Đây là nền tảng để tổ chức dữ liệu theo các quan hệ và thao tác kết hợp (join).

Trong chương trình hướng đối tượng, một đối tượng `Student` có thể có trường `enrollments` chứa cả danh sách đăng ký; ánh xạ từ cấu trúc đối tượng sang các quan hệ là quyết định thiết kế, không phải yêu cầu mỗi đối tượng phải ứng với đúng một bộ.

## 5. Lược đồ quan hệ và trạng thái quan hệ

Hai khái niệm cần phân biệt:

**Lược đồ quan hệ (relation schema)** mô tả tên quan hệ, tập thuộc tính và các quy tắc áp dụng. Có thể viết:

```text
SINH_VIEN(ma_sv: INTEGER, ho_ten: TEXT, nam_sinh: INTEGER)
HOC_PHAN(ma_hp: TEXT, ten_hp: TEXT)
DANG_KY(ma_sv: INTEGER, ma_hp: TEXT, ngay_dang_ky: DATE)
```

**Trạng thái quan hệ (relation instance/state)** là tập các bộ đang có tại một thời điểm:

```text
DANG_KY tại thời điểm T:
  {(101, "DB101", 2026-09-01),
   (101, "NET102", 2026-09-02),
   (102, "DB101", 2026-09-01)}
```

Ngày hôm sau, sinh viên khác đăng ký hoặc một đăng ký bị hủy thì **trạng thái** thay đổi; lược đồ có thể giữ nguyên. Đây là lý do khi phát biểu “quan hệ có 3 bộ”, ta đang nói về **một trạng thái** chứ không nói về cấu trúc bất biến của nó.

Lược đồ cơ sở dữ liệu quan hệ gồm nhiều lược đồ quan hệ cùng các ràng buộc giữa chúng. Trong thiết kế, cần tránh gọi mọi lược đồ bằng tên “bảng vật lý”; bảng chỉ là một cách hiện thực hóa trong hệ quản trị cụ thể.

## 6. Khóa và ràng buộc: điều gì làm dữ liệu đáng tin cậy?

Vì quan hệ chứa các bộ, hệ thống cần biết **cách phân biệt bộ**, **giá trị nào hợp lệ** và **những bộ thuộc quan hệ khác liên kết với nhau ra sao**.

### 6.1. Khóa của quan hệ

- **Siêu khóa (superkey):** tập thuộc tính có giá trị phân biệt duy nhất mỗi bộ trong mọi trạng thái hợp lệ của quan hệ.
- **Khóa ứng viên (candidate key):** siêu khóa *tối thiểu*: bỏ đi bất kỳ thuộc tính nào thì tập còn lại không còn bảo đảm duy nhất.
- **Khóa chính (primary key):** một khóa ứng viên được chọn làm định danh chính trong thiết kế cơ sở dữ liệu.
- **Khóa ghép (composite key):** khóa gồm từ hai thuộc tính trở lên.
- **Khóa ngoại (foreign key):** một hay nhiều thuộc tính tham chiếu đến khóa được phép tham chiếu của quan hệ khác (hoặc cùng quan hệ), theo ràng buộc mà DBMS hỗ trợ.

Giả sử `SINH_VIEN.ma_sv` là khóa chính. Khi đó hai bộ không thể cùng có `ma_sv=101`. Trong `DANG_KY`, cặp `(ma_sv, ma_hp)` có thể là khóa chính **nếu mỗi sinh viên chỉ được đăng ký một lần cho mỗi học phần trong phạm vi đang mô hình hóa**.

> Khóa phụ thuộc **quy tắc nghiệp vụ**, không đơn thuần phụ thuộc việc các giá trị đang khác nhau trong bộ dữ liệu mẫu. Nếu sinh viên được học lại cùng học phần ở nhiều học kỳ, `(ma_sv, ma_hp)` không đủ làm định danh; cần đưa học kỳ/lần học vào khóa hoặc dùng định danh khác kết hợp ràng buộc phù hợp.

### 6.2. Ràng buộc miền, thực thể và tham chiếu

| Nhóm | Quy tắc ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Miền giá trị** | `nam_sinh` trong khoảng hợp lý. | Ngăn dữ liệu sai loại hoặc sai phạm vi. |
| **Thực thể/định danh** | `ma_sv` là khóa chính, không trùng và không `NULL`. | Mỗi sinh viên có định danh rõ ràng. |
| **Tham chiếu** | `DANG_KY.ma_sv` phải tương ứng một `SINH_VIEN.ma_sv` đang tồn tại. | Ngăn đăng ký “mồ côi”. |
| **Nghiệp vụ liên quan nhiều bộ** | Sinh viên không được đăng ký quá số tín chỉ cho phép. | Có thể cần giao dịch, truy vấn kiểm tra hoặc cơ chế chuyên biệt khác. |

Lưu ý: trong SQL, khóa ngoại thông thường có thể cho phép `NULL` nếu cột không bị ràng buộc `NOT NULL`, và một số DBMS cho phép trì hoãn kiểm tra ràng buộc. Vì vậy cần đọc cả **lược đồ SQL thực tế**, không suy diễn rằng hễ có `FOREIGN KEY` thì mọi giá trị đều phải có tham chiếu.

## 7. Hiện thực hóa trong SQL: ba bảng tương ứng ba quan hệ

Ví dụ sau dùng cú pháp SQL phổ biến, có thể chạy trên PostgreSQL (các hệ khác có thể khác cú pháp đôi chút):

```sql
CREATE TABLE sinh_vien (
    ma_sv INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    nam_sinh INTEGER NOT NULL CHECK (nam_sinh BETWEEN 1900 AND 2100)
);

CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp VARCHAR(120) NOT NULL
);

CREATE TABLE dang_ky (
    ma_sv INTEGER NOT NULL,
    ma_hp VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    PRIMARY KEY (ma_sv, ma_hp),
    FOREIGN KEY (ma_sv) REFERENCES sinh_vien(ma_sv),
    FOREIGN KEY (ma_hp) REFERENCES hoc_phan(ma_hp)
);
```

Một số bộ dữ liệu mẫu:

```sql
INSERT INTO sinh_vien (ma_sv, ho_ten, nam_sinh) VALUES
    (101, 'Nguyễn An', 2004),
    (102, 'Trần Bình', 2003),
    (103, 'Lê Chi', 2004);

INSERT INTO hoc_phan (ma_hp, ten_hp) VALUES
    ('DB101',  'Cơ sở dữ liệu cơ bản'),
    ('NET102', 'Mạng máy tính');

INSERT INTO dang_ky (ma_sv, ma_hp, ngay_dang_ky) VALUES
    (101, 'DB101',  DATE '2026-09-01'),
    (101, 'NET102', DATE '2026-09-02'),
    (102, 'DB101',  DATE '2026-09-01');
```

Trong đoạn này:

- Mỗi `CREATE TABLE` mô tả một phần của **lược đồ**; `INSERT` thay đổi **trạng thái** dữ liệu.
- Các cột `ma_sv`, `ma_hp`, `ngay_dang_ky` đóng vai trò **thuộc tính**.
- Mỗi dòng `VALUES` tạo một **hàng** tương ứng với một **bộ** logic trong bảng.
- `PRIMARY KEY`, `FOREIGN KEY` và `CHECK` cụ thể hóa các quy tắc toàn vẹn quan trọng.
- Bảng `dang_ky` biểu diễn mối quan hệ nhiều–nhiều giữa sinh viên và học phần thông qua các bộ liên kết, với một ngày đăng ký cho mỗi cặp khóa.

Ví dụ về vi phạm ràng buộc:

```sql
-- Bị từ chối nếu chưa có sinh viên mã 999:
INSERT INTO dang_ky (ma_sv, ma_hp, ngay_dang_ky)
VALUES (999, 'DB101', DATE '2026-09-03');

-- Bị từ chối vì khóa chính ma_sv=101 đã tồn tại:
INSERT INTO sinh_vien (ma_sv, ho_ten, nam_sinh)
VALUES (101, 'Người khác', 2005);
```

Các ví dụ trên giả định các bảng và dữ liệu mẫu đã tạo như trước, và các ràng buộc đang được bật. Chúng minh họa cách RDBMS **thực thi quy tắc đã khai báo**; việc thiết kế đúng lược đồ vẫn do người phát triển chịu trách nhiệm.

## 8. Phép toán quan hệ: thao tác trên các tập bộ

**Đại số quan hệ (relational algebra)** là nền tảng hình thức giúp diễn đạt các thao tác lấy và kết hợp dữ liệu. Điểm quan trọng: kết quả của các phép toán quan hệ lại có thể được xem là một quan hệ.

| Phép toán | Ký hiệu thường dùng | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Chọn (selection)** | `σ` | Giữ các bộ thỏa điều kiện. | Chọn sinh viên sinh năm 2004. |
| **Chiếu (projection)** | `π` | Giữ những thuộc tính cần quan tâm; kết quả tập hợp loại bộ trùng. | Lấy tập những năm sinh xuất hiện. |
| **Tích Descartes (Cartesian product)** | `×` | Ghép mọi bộ của hai quan hệ. | Tạo mọi cặp sinh viên–học phần. |
| **Kết (join)** | `⋈` | Ghép các bộ khớp điều kiện liên kết. | Ghép `SINH_VIEN` với `DANG_KY` theo `ma_sv`. |
| **Hợp (union)** | `∪` | Lấy các bộ thuộc ít nhất một trong hai quan hệ tương thích. | Gộp hai tập mã sinh viên. |
| **Hiệu (difference)** | `−` | Lấy bộ thuộc quan hệ thứ nhất nhưng không thuộc quan hệ thứ hai tương thích. | Sinh viên chưa đăng ký một học phần. |

Ví dụ dạng đại số quan hệ:

\[
\sigma_{\text{nam\_sinh}=2004}(\text{SINH\_VIEN})
\]

Nghĩa là “lấy các bộ sinh viên có `nam_sinh=2004`”. Truy vấn SQL gần tương ứng:

```sql
SELECT ma_sv, ho_ten, nam_sinh
FROM sinh_vien
WHERE nam_sinh = 2004;
```

Một phép kết nối giữa đăng ký và sinh viên:

\[
\pi_{\text{SINH\_VIEN.ma\_sv},\ \text{ho\_ten},\ \text{ma\_hp}}
(\text{SINH\_VIEN}\ \bowtie_{\text{SINH\_VIEN.ma\_sv}=\text{DANG\_KY.ma\_sv}}\ \text{DANG\_KY})
\]

Trong SQL:

```sql
SELECT sv.ma_sv, sv.ho_ten, dk.ma_hp
FROM sinh_vien AS sv
JOIN dang_ky AS dk ON dk.ma_sv = sv.ma_sv
ORDER BY sv.ma_sv, dk.ma_hp;
```

Kết quả của bộ dữ liệu mẫu:

| ma_sv | ho_ten | ma_hp |
| ---: | --- | --- |
| 101 | Nguyễn An | DB101 |
| 101 | Nguyễn An | NET102 |
| 102 | Trần Bình | DB101 |

Phép `JOIN` kết hợp thông tin của những bộ thuộc hai quan hệ dựa trên **giá trị khóa**; không yêu cầu một hàng phải chứa sẵn toàn bộ dữ liệu liên quan.

## 9. Quan hệ toán học khác bảng SQL ở những điểm nào?

Bảng SQL là cách hiện thực hóa rất quen thuộc nhưng **không hoàn toàn trùng với quan hệ theo lý thuyết tập hợp**.

| Đặc điểm | Quan hệ trong mô hình toán học cổ điển | Bảng và kết quả truy vấn SQL |
| --- | --- | --- |
| **Bộ trùng nhau** | Không tồn tại trong cùng quan hệ vì các bộ tạo thành một tập hợp. | Bảng không khai báo khóa/duy nhất có thể chứa hàng trùng; kết quả `SELECT` thường giữ các dòng trùng. |
| **Thứ tự các bộ** | Không có thứ tự logic. | `SELECT` không có `ORDER BY` không bảo đảm thứ tự kết quả; `ORDER BY` yêu cầu thứ tự hiển thị. |
| **Giá trị chưa biết/thiếu** | Mô hình tập hợp giản lược không sử dụng `NULL` kiểu SQL. | SQL có `NULL` và logic ba giá trị cho các điều kiện liên quan. |
| **Định danh thuộc tính** | Thuộc tính có tên, có miền giá trị. | Cột có tên, kiểu dữ liệu và các quy tắc ràng buộc được DBMS kiểm tra. |
| **Tính duy nhất** | Mọi bộ khác nhau ít nhất ở một thuộc tính. | `PRIMARY KEY`/`UNIQUE` hỗ trợ quy tắc duy nhất; ý nghĩa `NULL` trong `UNIQUE` phụ thuộc sản phẩm. |
| **Phép toán** | Làm việc với tập các bộ; phép chiếu loại trùng. | SQL nhiều khi dùng **bag semantics** (đa tập); phải dùng `DISTINCT` để loại hàng trùng. |

### 9.1. Khác biệt quan trọng: `SELECT` và `SELECT DISTINCT`

Với dữ liệu sinh viên ở trên, hai sinh viên sinh năm 2004. Chạy:

```sql
SELECT nam_sinh FROM sinh_vien;
```

Kết quả có thể chứa các giá trị `2004`, `2003`, `2004` (thứ tự chưa được bảo đảm). Đây là **ba hàng kết quả**, trong đó `2004` lặp lại.

Trong đại số quan hệ tập hợp, phép chiếu xuống một thuộc tính chỉ giữ mỗi bộ kết quả khác nhau một lần. SQL tương ứng:

```sql
SELECT DISTINCT nam_sinh
FROM sinh_vien
ORDER BY nam_sinh;
```

Kết quả là `2003` và `2004`, mỗi giá trị một lần. Không nên suy từ định nghĩa “quan hệ không có bộ trùng” rằng mọi lệnh `SELECT` của SQL đều tự động loại trùng.

### 9.2. Khác biệt quan trọng: `NULL` không phải số 0 hay chuỗi rỗng

`NULL` trong SQL thường biểu diễn giá trị vắng mặt, không biết hoặc không áp dụng, tùy ngữ cảnh. Phép so sánh thông thường với `NULL` không trả về `TRUE` hay `FALSE` mà trả về `UNKNOWN`.

```sql
-- Cách kiểm tra NULL trong SQL:
SELECT *
FROM sinh_vien
WHERE ho_ten IS NULL;

-- Không dùng: WHERE ho_ten = NULL
```

Trong bảng mẫu, `ho_ten` có `NOT NULL` nên truy vấn `IS NULL` không tìm được hàng nào. SQL dùng cơ chế `NULL` trong khi mô hình quan hệ hình thức mà ta đang xét giả định các thuộc tính nhận giá trị từ miền được định nghĩa. Vì vậy khi suy luận về điều kiện SQL, phải chú ý đến logic ba giá trị và các ràng buộc thực tế.

### 9.3. Khác biệt quan trọng: vị trí vật lý không phải thứ tự logic

Hệ quản trị có thể dùng heap, trang dữ liệu, chỉ mục B-tree, phân vùng hoặc kỹ thuật lưu trữ khác. Việc một hàng được ghi trước hoặc “đang nằm ở đầu bảng” không có ý nghĩa thứ tự nghiệp vụ. Nếu cần danh sách sinh viên tăng dần theo mã, hãy nêu rõ:

```sql
SELECT ma_sv, ho_ten
FROM sinh_vien
ORDER BY ma_sv ASC;
```

Khi nhiều hàng có cùng giá trị sắp xếp, thêm thuộc tính phụ vào `ORDER BY` để có thứ tự xác định nếu tình huống yêu cầu, chẳng hạn khi phân trang kết quả.

## 10. Từ khái niệm quan hệ đến thiết kế dữ liệu tốt

Khi thiết kế một mô hình quan hệ, hãy đi qua các câu hỏi theo thứ tự:

1. **Mỗi quan hệ biểu diễn điều gì?** `SINH_VIEN` biểu diễn sinh viên; `HOC_PHAN` biểu diễn học phần; `DANG_KY` biểu diễn một lần đăng ký theo định nghĩa nghiệp vụ.
2. **Một bộ tương ứng với một sự kiện/đối tượng nào?** Ví dụ một bộ `DANG_KY` đang được định nghĩa là một cặp sinh viên–học phần duy nhất.
3. **Thuộc tính nào mô tả đúng bộ đó?** `ngay_dang_ky` thuộc về lần đăng ký; `ten_hp` thuộc về học phần, không nên lặp lại tùy tiện trên từng đăng ký.
4. **Miền và các ràng buộc là gì?** Ngày đăng ký hợp lệ, mã học phần phải tồn tại, tên sinh viên bắt buộc.
5. **Khóa ứng viên và khóa chính là gì?** Có phân biệt được hai bộ trong mọi tình huống hợp lệ không, kể cả đăng ký lại vào học kỳ sau?
6. **Những bảng nào liên hệ qua khóa ngoại?** Cần bảo vệ điều kiện nào khi cập nhật hoặc xóa bản ghi?
7. **Những truy vấn phổ biến là gì?** Cần tìm sinh viên theo mã, tìm danh sách học phần của sinh viên hay tổng hợp sĩ số theo học phần? Từ đây mới quyết định chỉ mục và cách thực thi phù hợp.

Việc chia dữ liệu thành các quan hệ giúp tránh một số dạng trùng lặp và tạo điều kiện cho chuẩn hóa, nhưng **không có nghĩa cứ chia càng nhiều bảng càng tốt**. Thiết kế còn phải cân nhắc phụ thuộc dữ liệu, ràng buộc nghiệp vụ, truy vấn thường gặp và chi phí kết hợp dữ liệu.

### Sơ đồ ghi nhớ nhanh

```mermaid
flowchart TB
    M["Mô hình quan hệ"]
    M --> S["Lược đồ: tên quan hệ, thuộc tính, miền, ràng buộc"]
    M --> I["Trạng thái: tập các bộ hiện có"]
    S --> A["Thuộc tính ≈ cột logic"]
    I --> T["Bộ ≈ hàng logic"]
    S --> K["Khóa, khóa ngoại, CHECK, ..."]
    M --> Q["Đại số quan hệ → nền tảng truy vấn"]
    Q --> SQL["SQL là ngôn ngữ hiện thực hóa phổ biến<br/>với các khác biệt như NULL và hàng trùng"]
```

## 11. Tự kiểm tra

**Câu 1.** Trong `SINH_VIEN(ma_sv, ho_ten, nam_sinh)` có 15.000 bộ. Bậc của quan hệ và lực lượng của trạng thái đó là bao nhiêu?

*Đáp án định hướng:* Bậc là **3**, lực lượng là **15.000**.

**Câu 2.** Nếu bảng `sinh_vien` có hai người cùng tên, quan hệ có vi phạm tính duy nhất của bộ không?

*Đáp án định hướng:* Không nhất thiết. Hai bộ vẫn khác nhau nếu mã sinh viên hoặc một thuộc tính khác khác nhau. Tính duy nhất phải xem **toàn bộ bộ** hoặc khóa phù hợp, không chỉ một thuộc tính như tên.

**Câu 3.** Tại sao `(ma_sv, ma_hp)` không phải lúc nào cũng là khóa tốt cho quan hệ đăng ký học?

*Đáp án định hướng:* Nếu sinh viên được học lại cùng học phần ở học kỳ khác, một cặp mã sẽ có nhiều lần đăng ký hợp lệ. Cần bổ sung yếu tố phân biệt lần đăng ký/học kỳ hoặc thay đổi mô hình.

**Câu 4.** Trong SQL, vì sao kết quả `SELECT nam_sinh FROM sinh_vien` có thể có nhiều hàng giá trị `2004`?

*Đáp án định hướng:* SQL `SELECT` mặc định giữ hàng trùng (bag semantics), còn phép chiếu trong đại số quan hệ tập hợp loại bộ trùng. Dùng `DISTINCT` nếu cần tập giá trị khác nhau.

**Câu 5.** Vì sao không được dựa vào thứ tự dữ liệu nhìn thấy trong một lần truy vấn để xây dựng chức năng phân trang?

*Đáp án định hướng:* Các bộ trong quan hệ không có thứ tự logic và SQL không bảo đảm thứ tự khi thiếu `ORDER BY`. Cần sắp xếp rõ ràng, thường với khóa phụ đủ để phân biệt các hàng.

## Tổng kết

**Quan hệ** là một tập các **bộ** có chung tập **thuộc tính** và các miền giá trị tương ứng. Trong cách trình bày bằng bảng, ta thường liên hệ **quan hệ ↔ bảng**, **bộ ↔ hàng**, **thuộc tính ↔ cột**, nhưng cần nhớ rằng **bảng và kết quả SQL có những đặc điểm riêng** như `NULL`, khả năng xuất hiện hàng trùng và thứ tự chỉ được bảo đảm khi yêu cầu tường minh.

Nền tảng lý thuyết này giải thích vì sao cơ sở dữ liệu quan hệ cần **lược đồ, khóa, ràng buộc toàn vẹn và các phép toán truy vấn**. Khi thiết kế bất kỳ bảng nào, hãy xác định rõ: *mỗi bộ biểu diễn điều gì, các thuộc tính thuộc miền nào, và điều gì khiến bộ đó duy nhất và hợp lệ?*
