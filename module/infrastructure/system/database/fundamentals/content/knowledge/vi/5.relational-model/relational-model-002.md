# Miền giá trị và lược đồ quan hệ

Khi thiết kế cơ sở dữ liệu bán hàng, ta có thể biết một đơn hàng gồm **mã đơn**, **mã khách hàng**, **ngày tạo**, **tổng tiền** và **trạng thái**. Nhưng chỉ đặt tên cột là chưa đủ: mã đơn có được âm hay không? Tổng tiền có thể chứa chữ? Trạng thái được phép nhận những giá trị nào? Những cột này tạo thành cấu trúc chung cho các đơn hàng như thế nào?

Trong **mô hình quan hệ (relational model)**, hai khái niệm giải quyết phần nền tảng của các câu hỏi ấy là:

- **Miền giá trị (domain):** tập các giá trị hợp lệ mà một thuộc tính có thể nhận.
- **Lược đồ quan hệ (relation schema):** bản mô tả cấu trúc của một quan hệ, gồm tên quan hệ, các thuộc tính và miền giá trị tương ứng, kèm các ràng buộc được định nghĩa.

Bài học thuộc chương **Mô hình quan hệ** trong học phần **DATABASE_FUNDAMENTALS**. Đây là bước nền để học cách tổ chức bảng, đặt khóa và ràng buộc toàn vẹn, chuẩn hóa dữ liệu, viết SQL, sử dụng chỉ mục và đánh giá các phương án lưu trữ dữ liệu quan hệ hoặc phi quan hệ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích miền giá trị, thuộc tính, bộ, quan hệ và lược đồ quan hệ bằng ngôn ngữ và ký hiệu cơ bản.
2. Phân biệt miền giá trị với **kiểu dữ liệu**, tập giá trị **đang xuất hiện**, khóa chính và khóa ngoại.
3. Phân biệt lược đồ quan hệ với **thể hiện quan hệ** (dữ liệu tại một thời điểm) và với lược đồ cơ sở dữ liệu gồm nhiều quan hệ.
4. Xác định đúng loại ràng buộc: ràng buộc miền, ràng buộc trên một dòng, tính duy nhất của khóa hoặc tham chiếu giữa các bảng.
5. Chuyển một lược đồ khái niệm thành câu lệnh PostgreSQL có kiểu dữ liệu, miền tùy chỉnh và các ràng buộc phù hợp.

## 2. Ôn lại các thành phần của mô hình quan hệ

Trong mô hình quan hệ, dữ liệu được biểu diễn thành **quan hệ (relation)**. Khi triển khai bằng một hệ quản trị cơ sở dữ liệu quan hệ (RDBMS), quan hệ thường được trình bày dưới dạng **bảng (table)**.

| Khái niệm | Ý nghĩa | Minh họa |
|---|---|---|
| **Quan hệ** (relation) | Tập các bộ thỏa mãn một lược đồ. | Quan hệ `DON_HANG`. |
| **Thuộc tính** (attribute) | Tên một đặc trưng được lưu cho mỗi bộ. | `MaDon`, `TongTien`, `TrangThai`. |
| **Miền giá trị** (domain) | Tập giá trị hợp lệ của thuộc tính. | `TongTien` là số tiền không âm. |
| **Bộ** (tuple) | Một bản ghi logic gán giá trị cho các thuộc tính. | Một đơn hàng có mã `5001`. |
| **Lược đồ quan hệ** (relation schema) | Định nghĩa tên quan hệ, thuộc tính, miền và ràng buộc. | `DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)`. |
| **Thể hiện quan hệ** (relation instance) | Các bộ hiện có tại một thời điểm, tuân theo lược đồ. | Tập đơn hàng đang lưu trong ngày hôm nay. |

Hai từ dễ nhầm là **lược đồ** và **thể hiện**. Lược đồ trả lời *“mỗi bản ghi phải có dạng gì?”*; thể hiện trả lời *“hiện đang có những bản ghi nào?”*. Thêm một đơn hàng làm thay đổi thể hiện nhưng thường không làm thay đổi lược đồ.

Ở mức lý thuyết, một quan hệ là **tập hợp** nên không có hai bộ trùng hệt nhau, và thứ tự bộ hoặc thứ tự thuộc tính không mang ý nghĩa logic. SQL thực tế có một số khác biệt: bảng hoặc kết quả truy vấn có thể chứa dòng trùng nếu không đặt ràng buộc, và kết quả `SELECT` không có thứ tự được bảo đảm khi thiếu `ORDER BY`.

## 3. Miền giá trị (domain) là gì?

**Miền giá trị** của thuộc tính là tập các giá trị được xem là hợp lệ theo ý nghĩa và quy tắc của thuộc tính đó. Ký hiệu `D(A)` hoặc `Dom(A)` thường được dùng để chỉ miền của thuộc tính `A`.

Ví dụ với hệ thống đặt hàng:

| Thuộc tính | Miền giá trị dự kiến | Giá trị hợp lệ | Giá trị không hợp lệ |
|---|---|---|---|
| `MaDon` | Số nguyên dương trong phạm vi định danh cho phép. | `5001` | `-3`, `"don-moi"` |
| `MaKH` | Số nguyên dương định danh khách hàng. | `101` | `0` |
| `TongTien` | Số thập phân không âm, có quy ước về đơn vị và độ chính xác. | `349000.00` | `-100.00`, `"ba trăm"` |
| `TrangThai` | Một trong `MOI`, `DA_THANH_TOAN`, `HUY`. | `MOI` | `"BAT_KY"` |
| `NgayTao` | Giá trị thời điểm hợp lệ theo hệ thống thời gian đã chọn. | `2026-12-01 09:30:00+07` | `"ngày hôm qua"` khi trường yêu cầu timestamp |

Điều quan trọng là miền không chỉ mô tả **dạng biểu diễn** mà còn phản ánh **quy tắc nghiệp vụ**. Kiểu `INTEGER` cho phép số âm, nhưng miền của `MaKH` có thể chỉ cho phép số dương. Kiểu `VARCHAR` cho phép nhiều chuỗi ký tự, nhưng miền `TrangThai` chỉ gồm ba giá trị được công nhận.

### 3.1. Mô tả miền bằng ký hiệu tập hợp

Với tập số nguyên \(\mathbb{Z}\):

\[
D_{\text{MaKH}}=\{n\in\mathbb{Z}\mid n>0\}
\]

Miền tổng tiền có thể được quy định là các số tiền không âm biểu diễn được với tối đa hai chữ số thập phân và nằm trong một giới hạn lưu trữ:

\[
D_{\text{TongTien}}=\{x\mid x\geq 0,\ x\text{ có tối đa 2 chữ số phần thập phân và vừa kiểu đã chọn}\}
\]

Với trạng thái:

\[
D_{\text{TrangThai}}=
\{\text{MOI},\ \text{DA\_THANH\_TOAN},\ \text{HUY}\}
\]

Các miền này chỉ là **đặc tả khái niệm**. Khi triển khai cần chọn kiểu dữ liệu cụ thể, ví dụ `BIGINT`, `NUMERIC(14,2)` hoặc `VARCHAR(15)`, và bổ sung điều kiện kiểm tra. Việc dùng `NUMERIC(14,2)` biểu diễn số tiền với hai chữ số thập phân không thay thế quy tắc xác định **đơn vị tiền tệ**; một hệ thống đa tiền tệ cần trường mã tiền và quy tắc tính toán tương ứng.

### 3.2. Miền giá trị khác gì kiểu dữ liệu?

**Kiểu dữ liệu (data type)** xác định cách biểu diễn và các thao tác cơ bản mà DBMS hỗ trợ, chẳng hạn số nguyên, số thập phân, văn bản, ngày giờ hoặc Boolean. **Miền giá trị** là tập giá trị được phép sử dụng cho **vai trò của một thuộc tính**. Miền có thể lấy một kiểu dữ liệu làm nền và thu hẹp bằng ràng buộc.

Ví dụ:

- Kiểu `BIGINT` cho phép cả số âm, số không và số dương trong khoảng của kiểu; miền `MaKH` chỉ cho phép số dương.
- Kiểu `NUMERIC(14,2)` có thể lưu giá trị âm; miền `TongTien` bổ sung điều kiện `>= 0`.
- Kiểu `VARCHAR(15)` có thể lưu nhiều chuỗi; miền `TrangThai` giới hạn chúng vào tập trạng thái hợp lệ.

Hai thuộc tính có thể cùng kiểu dữ liệu nhưng **khác miền nghiệp vụ**. Ví dụ `MaKH` và `MaDon` đều là số nguyên dương nhưng biểu diễn hai loại định danh khác nhau; không nên tự động xem chúng là giá trị có thể hoán đổi. Ngược lại, hai thuộc tính thực sự cùng ý nghĩa, như `DON_HANG.MaKH` và `KHACH_HANG.MaKH`, cần định nghĩa tương thích để liên kết được.

### 3.3. Miền giá trị khác tập các giá trị đang có

Giả sử miền trạng thái hợp lệ là `{MOI, DA_THANH_TOAN, HUY}` nhưng hiện hệ thống chưa có đơn nào bị hủy. Khi đó:

- **Miền giá trị** của `TrangThai` vẫn chứa `HUY`.
- **Tập giá trị đang xuất hiện** trong dữ liệu có thể chỉ là `{MOI, DA_THANH_TOAN}`.

Không được suy ra miền hợp lệ chỉ bằng cách nhìn một vài dòng dữ liệu mẫu. Các giá trị hiếm gặp, chưa xảy ra hoặc được bổ sung trong tương lai có thể bị bỏ sót.

## 4. Lược đồ quan hệ (relation schema)

Một lược đồ quan hệ mô tả **tên quan hệ** và tập các **thuộc tính có tên, có miền giá trị**. Cách viết phổ biến:

\[
R(A_1, A_2, \ldots, A_n)
\]

Nếu muốn hiển thị miền, có thể chú thích:

\[
R(A_1:D_1,\ A_2:D_2,\ldots,A_n:D_n)
\]

Trong đó:

- `R` là tên quan hệ.
- `A_i` là tên thuộc tính thứ `i`; các tên thuộc tính trong cùng quan hệ cần phân biệt nhau.
- `D_i` là miền giá trị của `A_i`.
- `n` là **bậc (degree/arity)** của quan hệ, tức số thuộc tính.

Ví dụ một lược đồ quản lý đơn hàng:

~~~text
KHACH_HANG(
    MaKH:       D_MaKH,
    HoTen:      D_HoTen,
    Email:      D_Email
)

DON_HANG(
    MaDon:      D_MaDon,
    MaKH:       D_MaKH,
    NgayTao:    D_NgayTao,
    TongTien:   D_TongTien,
    TrangThai:  D_TrangThai
)
~~~

Lược đồ `KHACH_HANG` có **3 thuộc tính**; `DON_HANG` có **5 thuộc tính**. Ký hiệu trên là **mô hình logic**, chưa phải cú pháp SQL để tạo bảng.

Khi mô tả đầy đủ hơn, ta ghi thêm các **ràng buộc**: `KHACH_HANG.MaKH` là khóa chính; `DON_HANG.MaDon` là khóa chính; `DON_HANG.MaKH` là khóa ngoại tham chiếu `KHACH_HANG.MaKH`. Đây là những quy tắc trên quan hệ hoặc giữa các quan hệ, vượt ra ngoài việc chỉ định miền cho từng thuộc tính.

### 4.1. Thể hiện quan hệ (relation instance)

Ký hiệu `r(R)` biểu diễn một **thể hiện** của lược đồ `R`: tập các bộ đang tồn tại tại một thời điểm.

Ví dụ thể hiện của `KHACH_HANG`:

| MaKH | HoTen | Email |
|---:|---|---|
| 101 | Nguyễn An | an@example.test |
| 102 | Trần Bình | binh@example.test |

Ví dụ thể hiện của `DON_HANG`:

| MaDon | MaKH | NgayTao | TongTien | TrangThai |
|---:|---:|---|---:|---|
| 5001 | 101 | 2026-12-01 09:30:00+07 | 349000.00 | MOI |
| 5002 | 102 | 2026-12-01 11:15:00+07 | 120000.00 | DA_THANH_TOAN |
| 5003 | 101 | 2026-12-02 08:00:00+07 | 75000.00 | HUY |

Tại thời điểm minh họa, **lực lượng (cardinality)** của thể hiện `KHACH_HANG` là **2 bộ**, của `DON_HANG` là **3 bộ**. Bậc của từng quan hệ vẫn lần lượt là 3 và 5. Nếu thêm một đơn hàng hợp lệ thì lực lượng của `DON_HANG` tăng lên, còn **bậc và lược đồ không đổi**.

### 4.2. Định nghĩa hình thức của thể hiện quan hệ

Với lược đồ có các thuộc tính `A1, A2, ..., An` và miền tương ứng `D1, D2, ..., Dn`, mỗi bộ hợp lệ lấy một giá trị từ từng miền. Nếu cố định một thứ tự thuộc tính để viết các bộ, ta có:

\[
r(R)\ \subseteq\ D_1\times D_2\times\cdots\times D_n
\]

Ký hiệu `×` là **tích Descartes**: tập mọi tổ hợp giá trị có thể lấy từ các miền. Một thể hiện quan hệ chỉ chứa **một phần** trong những tổ hợp ấy, vì hầu hết tổ hợp không thực sự tồn tại hoặc không thỏa những ràng buộc bổ sung.

Ví dụ giản lược, với:

\[
D_{\text{TrangThai}}=\{\text{MOI},\text{HUY}\},\quad
D_{\text{UuTien}}=\{1,2\}
\]

Tích Descartes có bốn cặp:

\[
\{(\text{MOI},1),(\text{MOI},2),(\text{HUY},1),(\text{HUY},2)\}
\]

Một quan hệ tại thời điểm hiện tại có thể chỉ chứa `(MOI, 1)` và `(HUY, 2)`. Trong mô hình quan hệ, mỗi bộ được hiểu tốt nhất là **ánh xạ từ tên thuộc tính sang giá trị**; dạng cặp hoặc dãy theo thứ tự ở đây chỉ là quy ước biểu diễn.

Lưu ý: điều kiện `r(R) ⊆ D1 × ... × Dn` mới xét **tính hợp lệ theo miền**, chưa nói đến tính duy nhất của khóa hay mối liên hệ khóa ngoại. Những quy tắc ấy giới hạn thêm tập thể hiện được phép tồn tại.

### 4.3. Lược đồ quan hệ và lược đồ cơ sở dữ liệu

Một **lược đồ quan hệ** mô tả *một* quan hệ, ví dụ `DON_HANG(...)`. Một **lược đồ cơ sở dữ liệu quan hệ** tập hợp *nhiều* lược đồ quan hệ cùng các ràng buộc giữa chúng:

~~~text
SCHEMA_BAN_HANG = {
    KHACH_HANG(MaKH, HoTen, Email),
    DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)
}

Ràng buộc liên quan:
    KHACH_HANG.MaKH      là khóa chính
    DON_HANG.MaDon       là khóa chính
    DON_HANG.MaKH        tham chiếu KHACH_HANG.MaKH
~~~

Sơ đồ khái niệm:

~~~mermaid
erDiagram
    KHACH_HANG ||--o{ DON_HANG : "co don hang"
    KHACH_HANG {
        bigint MaKH PK
        varchar HoTen
        varchar Email
    }
    DON_HANG {
        bigint MaDon PK
        bigint MaKH FK
        timestamptz NgayTao
        numeric TongTien
        varchar TrangThai
    }
~~~

Phần tên bảng, cột và quan hệ tham chiếu là **cấu trúc logic**. Việc chọn tệp dữ liệu, trang lưu trữ, chỉ mục B-tree hoặc chiến lược phân vùng liên quan nhiều hơn đến **cấu trúc vật lý**; chúng không thay thế việc thiết kế miền và lược đồ logic.

## 5. Ràng buộc miền và các ràng buộc toàn vẹn khác

Một thiết kế đúng cần phân biệt giới hạn **trên một giá trị** với giới hạn **trên bản ghi, tập bản ghi hoặc nhiều quan hệ**.

| Loại ràng buộc | Ví dụ | Phạm vi cần kiểm tra |
|---|---|---|
| **Miền / kiểu** | `TongTien >= 0`; `TrangThai` chỉ nhận `MOI`, `DA_THANH_TOAN`, `HUY`. | Giá trị của một thuộc tính. |
| **Không rỗng** | `DON_HANG.MaKH` phải có giá trị. | Một thuộc tính của mỗi dòng; trong SQL dùng `NOT NULL`. |
| **Ràng buộc bản ghi** | `NgayThanhToan` phải có nếu trạng thái là đã thanh toán. | Liên hệ giữa nhiều thuộc tính trong một dòng. |
| **Khóa / tính duy nhất** | Không được có hai đơn hàng cùng `MaDon`. | Nhiều dòng của cùng quan hệ. |
| **Toàn vẹn tham chiếu** | Mỗi `DON_HANG.MaKH` phải chỉ đến khách hàng có thật. | Quan hệ giữa hai bảng qua khóa ngoại. |
| **Quy tắc nghiệp vụ liên bảng** | Tổng tiền đơn hàng phải khớp tổng các dòng chi tiết sau áp dụng quy tắc tính giá. | Nhiều bản ghi, có thể nhiều bảng và thời điểm. |

**Cùng miền không có nghĩa là có khóa ngoại.** Hai cột cùng kiểu `BIGINT` và đều dương vẫn có thể chứa các định danh không liên quan. Chỉ khai báo khóa ngoại hoặc cơ chế kiểm tra tương đương mới bảo đảm quy tắc tham chiếu ở tầng DBMS.

**Miền hợp lệ cũng không tự bảo đảm quy tắc thay đổi trạng thái.** Nếu `MOI` và `DA_THANH_TOAN` đều thuộc miền, việc chuyển trạng thái `DA_THANH_TOAN → MOI` vẫn có thể cần bị cấm bởi luật nghiệp vụ. Quy tắc về **chuyển đổi theo thời gian** đòi hỏi thêm logic và kiểm soát giao dịch phù hợp.

## 6. Triển khai miền và lược đồ bằng SQL

SQL là ngôn ngữ khai báo thường dùng để chuyển thiết kế quan hệ thành cấu trúc mà RDBMS quản lý. Một số DBMS có lệnh `CREATE DOMAIN` để định nghĩa miền tái sử dụng; các hệ khác có thể dùng kiểu dữ liệu kết hợp `CHECK` hoặc tính năng tương đương. Ví dụ dưới đây sử dụng **PostgreSQL**.

### 6.1. Tạo miền giá trị dùng lại ở nhiều thuộc tính

~~~sql
CREATE DOMAIN ma_khach_hop_le AS BIGINT
    CONSTRAINT ma_khach_duong CHECK (VALUE > 0);

CREATE DOMAIN so_tien_khong_am AS NUMERIC(14, 2)
    CONSTRAINT so_tien_hop_le CHECK (VALUE >= 0);

CREATE DOMAIN trang_thai_don AS VARCHAR(15)
    CONSTRAINT trang_thai_hop_le
    CHECK (VALUE IN ('MOI', 'DA_THANH_TOAN', 'HUY'));
~~~

Trong PostgreSQL, `VALUE` trong biểu thức `CREATE DOMAIN ... CHECK` đại diện cho giá trị đang được kiểm tra. Một miền có **kiểu dữ liệu nền** và **quy tắc hợp lệ**. Các định nghĩa trên chỉ minh họa, không tự động bao quát mọi yêu cầu nghiệp vụ như mã tiền, trạng thái chuyển tiếp hoặc kiểm tra email thật sự tồn tại.

### 6.2. Tạo bảng theo lược đồ quan hệ

~~~sql
CREATE TABLE khach_hang (
    ma_kh   ma_khach_hop_le PRIMARY KEY,
    ho_ten  VARCHAR(100) NOT NULL
            CHECK (BTRIM(ho_ten) <> ''),
    email   VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE don_hang (
    ma_don     BIGINT PRIMARY KEY CHECK (ma_don > 0),
    ma_kh      ma_khach_hop_le NOT NULL,
    ngay_tao   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tong_tien  so_tien_khong_am NOT NULL,
    trang_thai trang_thai_don NOT NULL DEFAULT 'MOI',
    CONSTRAINT fk_don_hang_khach
        FOREIGN KEY (ma_kh) REFERENCES khach_hang(ma_kh)
);
~~~

Cách đọc bảng `don_hang`:

- `ma_don`: số nguyên lớn, dương và **duy nhất** nhờ `PRIMARY KEY`.
- `ma_kh`: giá trị hợp lệ theo miền khách hàng, bắt buộc có và phải tham chiếu một khách hàng hiện hữu.
- `ngay_tao`: kiểu thời điểm có xử lý múi giờ trong PostgreSQL; có giá trị mặc định lúc ghi nếu không truyền, không cho phép `NULL`.
- `tong_tien`: số thập phân không âm trong độ chính xác và phạm vi kiểu đã chọn.
- `trang_thai`: một trong ba mã trạng thái; nếu bỏ qua khi chèn thì mặc định là `MOI`.

`CHECK (BTRIM(ho_ten) <> '')` chỉ minh họa việc loại bỏ chuỗi trống hoặc toàn dấu cách thông thường; `UNIQUE(email)` bảo đảm tính duy nhất của chuỗi email theo quy tắc so sánh của DBMS, **không** chứng minh địa chỉ email có thể nhận thư. Đó là hai loại quy tắc khác nhau.

> **Lưu ý về `NULL`:** các biểu thức `CHECK` trong SQL nhìn chung chấp nhận kết quả **TRUE hoặc UNKNOWN**, vì vậy điều kiện `VALUE > 0` tự nó chưa chặn `NULL`. Bài học dùng `PRIMARY KEY` hoặc `NOT NULL` ở các cột bắt buộc để thể hiện rõ yêu cầu. `NULL` trong SQL là dấu chỉ giá trị thiếu/không xác định hoặc không áp dụng tùy ngữ cảnh, không được hiểu như một giá trị thông thường của miền toán học.

### 6.3. Thêm dữ liệu hợp lệ

~~~sql
INSERT INTO khach_hang (ma_kh, ho_ten, email)
VALUES
    (101, 'Nguyen An', 'an@example.test'),
    (102, 'Tran Binh', 'binh@example.test');

INSERT INTO don_hang (ma_don, ma_kh, ngay_tao, tong_tien, trang_thai)
VALUES
    (5001, 101, '2026-12-01 09:30:00+07', 349000.00, 'MOI'),
    (5002, 102, '2026-12-01 11:15:00+07', 120000.00, 'DA_THANH_TOAN');
~~~

Hai dòng của `don_hang` tạo thành một thể hiện hợp lệ trong thời điểm này. Cơ sở dữ liệu có thể phát triển thành hàng triệu dòng mà vẫn dùng cùng lược đồ.

### 6.4. Dữ liệu vi phạm miền và ràng buộc

Các câu lệnh bên dưới là **ví dụ độc lập về lỗi**; nếu chạy thử, nên thực hiện từng câu riêng và quan sát thông báo. Không chạy chúng như một phần của bước nhập dữ liệu thành công.

**Ví dụ 1 – Vi phạm miền số tiền:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5003, 101, -50.00);
~~~

Giá trị `-50.00` thuộc kiểu số nền nhưng **không thuộc miền `so_tien_khong_am`**, vì thế bị từ chối bởi `CHECK (VALUE >= 0)`.

**Ví dụ 2 – Vi phạm miền trạng thái:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien, trang_thai)
VALUES (5004, 101, 20000.00, 'CHO_XU_LY');
~~~

Chuỗi `CHO_XU_LY` có kiểu văn bản phù hợp nhưng **không thuộc miền trạng thái** đã định nghĩa.

**Ví dụ 3 – Vi phạm toàn vẹn tham chiếu:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5005, 999, 20000.00);
~~~

Giá trị `999` là một số nguyên dương nên **hợp lệ theo miền** của `ma_kh`. Tuy nhiên, nếu khách hàng `999` không tồn tại, câu lệnh vi phạm **khóa ngoại**. Đây là ví dụ cho thấy kiểm tra miền và kiểm tra tham chiếu thực hiện hai nhiệm vụ khác nhau.

**Ví dụ 4 – Vi phạm khóa chính:**

~~~sql
INSERT INTO don_hang (ma_don, ma_kh, tong_tien)
VALUES (5001, 101, 10000.00);
~~~

Mã đơn `5001` hợp lệ theo kiểu và điều kiện số dương, nhưng đã tồn tại, nên bị từ chối vì **trùng khóa chính**.

### 6.5. Truy vấn theo cấu trúc đã định nghĩa

~~~sql
SELECT d.ma_don, k.ho_ten, d.tong_tien, d.trang_thai
FROM don_hang AS d
JOIN khach_hang AS k ON k.ma_kh = d.ma_kh
WHERE d.tong_tien >= 100000.00
  AND d.trang_thai = 'MOI'
ORDER BY d.ngay_tao DESC;
~~~

Truy vấn khai thác cả **tên thuộc tính**, **miền giá trị có thể so sánh** và **mối liên hệ khóa ngoại**. Việc dùng `ORDER BY` mới đặt ra thứ tự cho kết quả trả về; quan hệ logic không có thứ tự bản ghi cố hữu.

## 7. Những lưu ý khi thiết kế miền

### 7.1. Không chọn miền quá rộng hoặc quá hẹp

Nếu `TrangThai` là một chuỗi không giới hạn mà không kiểm tra, các giá trị như `MOI`, `moi`, `NEW` có thể bị dùng lẫn lộn và gây sai báo cáo. Ngược lại, nếu gắn cứng danh sách trạng thái khi nghiệp vụ thay đổi nhanh, mỗi lần bổ sung trạng thái có thể cần sửa schema hoặc mã ứng dụng.

Giải pháp tùy tình huống:

- Danh sách trạng thái **nhỏ và ổn định**: `CHECK` hoặc kiểu liệt kê có thể phù hợp.
- Danh sách giá trị được **quản trị thường xuyên**: bảng danh mục với khóa ngoại cho phép quản lý mã trạng thái và thông tin mô tả có cấu trúc hơn.
- Giá trị cần ngữ nghĩa **theo ngữ cảnh**: kết hợp kiểm tra miền với ràng buộc dòng, kiểm soát giao dịch hoặc logic ứng dụng.

### 7.2. Quy định đơn vị, độ chính xác và biểu diễn

Lược đồ có cột `TongTien NUMERIC(14,2)` vẫn chưa nói rõ đơn vị tiền tệ. Trong hệ thống hỗ trợ nhiều tiền tệ, cần thêm `MaTienTe` và quy tắc không cộng trực tiếp hai số tiền khác đơn vị.

Với thời gian, cần quy định rõ ngữ nghĩa là **thời điểm tuyệt đối** hay **ngày giờ địa phương**, cùng cách xử lý múi giờ. Với mã bưu chính hoặc số điện thoại, thường nên dùng **chuỗi** thay vì số nguyên, vì số 0 đứng đầu và ký tự như `+` có thể quan trọng.

Các kiểu số thập phân với độ chính xác cố định có thể làm tròn đầu vào vượt số chữ số phần thập phân. Nếu quy tắc nghiệp vụ yêu cầu **từ chối** dữ liệu có độ chính xác sai thay vì làm tròn, cần thiết kế bước xác thực đầu vào phù hợp trước khi ép kiểu.

### 7.3. Quyết định cách biểu diễn giá trị thiếu

Trong mô hình quan hệ cổ điển, các bộ được mô tả bằng giá trị thuộc các miền xác định. Trong SQL, `NULL` tạo ra các trường hợp đặc biệt: so sánh với `NULL` thường cho kết quả **UNKNOWN**, không phải TRUE hay FALSE. Ví dụ:

~~~sql
-- Chỉ là ví dụ giả định về cột email có thể NULL:
SELECT *
FROM khach_hang
WHERE email IS NULL;
~~~

Trong lược đồ ở mục 6, `email` là `NOT NULL` nên truy vấn minh họa trên sẽ không tìm thấy dòng nào. Nếu thiết kế cho phép dữ liệu thiếu, phải dùng `IS NULL` / `IS NOT NULL`, không dùng `= NULL`, đồng thời xác định rõ ý nghĩa của `NULL` đối với từng thuộc tính.

Không nên dùng giá trị giả như `-1`, `0` hoặc `"UNKNOWN"` chỉ để né `NULL` nếu các giá trị đó có thể gây nhầm với dữ liệu hợp lệ. Quyết định này cần nhất quán giữa DBMS, giao diện nhập liệu và báo cáo.

### 7.4. Thuộc tính đơn trị và tính nguyên tử

Trong mô hình quan hệ ở mức nhập môn, mỗi ô biểu diễn **một giá trị của thuộc tính theo miền đã định**. Ví dụ, đừng lưu nhiều mã sản phẩm dưới dạng chuỗi `"11,14,20"` trong một ô `MaSanPham` rồi giả định DBMS tự hiểu chúng là ba quan hệ tham chiếu khác nhau. Nếu một đơn hàng có nhiều sản phẩm, một bảng `CHI_TIET_DON_HANG(MaDon, MaSanPham, SoLuong)` thường giúp khai báo khóa, khóa ngoại và truy vấn tốt hơn.

Khái niệm “nguyên tử” phụ thuộc vào **ý nghĩa sử dụng**: một địa chỉ đầy đủ có thể là một giá trị văn bản cho mục đích in nhãn, nhưng nếu cần lọc theo tỉnh, quận hoặc mã bưu chính thì có thể phải tách thành các thuộc tính riêng. Đây là nền tảng để tiếp tục học chuẩn hóa và thiết kế lược đồ hợp lý.

## 8. Thay đổi lược đồ và ảnh hưởng đến dữ liệu

Lược đồ có thể thay đổi theo yêu cầu nghiệp vụ, ví dụ bổ sung thuộc tính mã tiền tệ, mở rộng tập trạng thái đơn hàng hoặc đổi miền của một thuộc tính. Khi thiết kế hoặc di trú (migration), cần phân biệt:

| Thay đổi | Có tác động tới lược đồ? | Điều cần kiểm tra |
|---|---|---|
| Thêm một đơn hàng hợp lệ | Không | Dữ liệu mới thỏa các miền, khóa và tham chiếu. |
| Thêm cột `MaTienTe` | Có | Kiểu, giá trị mặc định, `NULL` cho dữ liệu cũ và ứng dụng đang đọc/ghi. |
| Thêm trạng thái `HOAN_TIEN` vào tập cho phép | Có thể có | Các `CHECK`/domain hoặc bảng danh mục, logic nghiệp vụ và báo cáo. |
| Đổi kiểu `TongTien` từ văn bản sang số | Có | Dữ liệu cũ có chuyển đổi được, đơn vị, dấu thập phân, làm tròn và trường hợp lỗi. |
| Tạo chỉ mục cho cột `NgayTao` | Thường không đổi lược đồ quan hệ logic | Chi phí đọc/ghi, dung lượng, kế hoạch truy vấn và thời gian xây chỉ mục. |

Việc thay đổi miền hoặc kiểu có thể làm các bản ghi cũ trở nên không hợp lệ. Trước khi áp dụng, nên đo lượng bản ghi bị ảnh hưởng, xác định phương án xử lý, kiểm tra khả năng tương thích với ứng dụng và chuẩn bị cách khôi phục nếu quá trình chuyển đổi thất bại.

## 9. Các lỗi khái niệm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Hai cột đều là `INTEGER` nên chúng có cùng ý nghĩa.” | Kiểu dữ liệu giống nhau chưa chứng minh miền nghiệp vụ hoặc vai trò giống nhau. |
| “Một cột `MaKH` dương nên chắc chắn trỏ đến khách hàng tồn tại.” | Số dương mới kiểm tra miền; cần khóa ngoại để kiểm tra tham chiếu. |
| “`TrangThai` hiện chưa có `HUY` nên `HUY` không thuộc miền.” | Miền là tập được phép, độc lập với tập giá trị hiện đang xuất hiện. |
| “Quan hệ có 5 thuộc tính và 20 dòng thì bậc bằng 20.” | **Bậc = 5**, **lực lượng = 20** tại thời điểm đang xét. |
| “Chèn một dòng làm thay đổi lược đồ.” | Chèn dòng thay đổi **thể hiện**; đổi thuộc tính/kiểu/ràng buộc mới là đổi lược đồ. |
| “Lệnh `CHECK (x > 0)` tự động từ chối `NULL`.” | Trong SQL, `CHECK` chấp nhận UNKNOWN; cần `NOT NULL` nếu bắt buộc có giá trị. |
| “Kết quả SQL luôn giữ thứ tự như các dòng được chèn.” | Không có `ORDER BY` thì thứ tự kết quả không được bảo đảm. |

## 10. Luyện tập và tự đánh giá

### Bài 1. Xác định miền

Cho quan hệ:

~~~text
NHAN_VIEN(MaNV, HoTen, NgayVaoLam, LuongCoBan, TrangThai)
~~~

Hãy đề xuất miền cho `MaNV`, `LuongCoBan` và `TrangThai`. Phân biệt đâu là quy tắc miền và đâu là quy tắc yêu cầu `MaNV` không trùng.

**Gợi ý:** `MaNV` có thể là mã ký tự theo một quy ước hoặc số nguyên dương; `LuongCoBan` là số tiền không âm trong đơn vị đã thống nhất; `TrangThai` thuộc một tập mã trạng thái do nghiệp vụ định nghĩa. **Không trùng mã nhân viên** là ràng buộc khóa/tính duy nhất, không phải chỉ là ràng buộc miền.

### Bài 2. Bậc và lực lượng

Quan hệ `DON_HANG(MaDon, MaKH, NgayTao, TongTien, TrangThai)` hiện có 2.000 bản ghi. Sau khi thêm 50 dòng hợp lệ, lược đồ và bậc có thay đổi không? Lực lượng là bao nhiêu?

**Đáp án:** bậc vẫn **5**; lược đồ không đổi; nếu không có xóa hoặc thao tác đồng thời khác thì lực lượng là **2.050**.

### Bài 3. Phân biệt loại vi phạm

Với các ràng buộc ở mục 6, hãy xác định mỗi tình huống vi phạm điều gì:

1. Thêm đơn có `tong_tien = -100`.
2. Thêm đơn có `ma_kh = 999` dù không có khách 999.
3. Thêm đơn có `ma_don = 5001` trong khi mã này đã tồn tại.
4. Thêm đơn có `trang_thai = 'CHUA_RO'`.

**Đáp án:** lần lượt là **miền số tiền**, **khóa ngoại**, **khóa chính**, **miền trạng thái**.

### Bài 4. Phân biệt miền, lược đồ và thể hiện

Giả sử `KHACH_HANG.Email` đang chứa ba địa chỉ khác nhau. Sau đó một địa chỉ mới được chèn vào. Hãy chỉ ra:

- Miền giá trị của `Email` có nhất thiết thay đổi không?
- Lược đồ `KHACH_HANG` có đổi không?
- Điều gì chắc chắn thay đổi nếu chèn thành công?

**Đáp án:** miền không nhất thiết thay đổi, lược đồ không đổi; thể hiện quan hệ thay đổi do có thêm bộ mới. Tập giá trị đang xuất hiện cũng thay đổi nếu email đó thực sự chưa tồn tại.

### Bài 5. Thiết kế thực tế

Một ứng dụng lưu `MãĐơn`, `MãKhách`, `SốLượng` và `ĐơnGiá`. Hãy lập danh sách miền và ít nhất hai ràng buộc vượt quá phạm vi miền. Sau đó giải thích vì sao không nên chọn đơn giá kiểu `FLOAT` chỉ để tiện nhập tiền.

**Gợi ý:** mã đơn/mã khách có tập định danh hợp lệ, số lượng là số nguyên dương, đơn giá là số thập phân không âm với đơn vị rõ ràng; khóa chính và khóa ngoại là hai ràng buộc khác miền. Với tiền tệ, kiểu số thập phân chính xác như `NUMERIC(p,s)` thường phù hợp hơn số dấu phẩy động nhị phân vì các phép tính tài chính cần quy tắc làm tròn và biểu diễn nhất quán.

## 11. Ghi nhớ

1. **Miền giá trị** mô tả các giá trị hợp lệ cho thuộc tính; miền có thể hẹp hơn kiểu dữ liệu nền và khác tập giá trị hiện có.
2. **Lược đồ quan hệ** xác định tên quan hệ, các thuộc tính và miền tương ứng; **thể hiện quan hệ** là tập các bộ hiện đang tuân thủ lược đồ.
3. **Bậc** là số thuộc tính; **lực lượng** là số bộ tại một thời điểm.
4. **Ràng buộc miền, khóa, khóa ngoại và quy tắc nghiệp vụ liên thuộc tính** giải quyết các vấn đề khác nhau, cần kết hợp để bảo đảm tính toàn vẹn.
5. Khi đưa mô hình vào SQL, hãy chọn **kiểu dữ liệu**, **CHECK/domain**, **NOT NULL**, **PRIMARY KEY**, **UNIQUE** và **FOREIGN KEY** dựa trên quy tắc thực tế, đồng thời xác định rõ cách xử lý `NULL` và thay đổi lược đồ về sau.
