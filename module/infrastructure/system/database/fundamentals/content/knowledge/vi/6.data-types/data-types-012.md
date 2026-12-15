# Giá trị mặc định và cột được tính toán: vai trò và giới hạn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **giá trị mặc định (DEFAULT)** và **cột được tính toán (computed/generated column)** trong lược đồ cơ sở dữ liệu.
2. Phân biệt thời điểm xác định giá trị, khả năng ghi đè, việc tự cập nhật và giới hạn biểu thức của hai cơ chế.
3. Viết và giải thích các lệnh SQL minh họa trên PostgreSQL, từ `CREATE TABLE`, `INSERT`, `UPDATE` đến `ALTER TABLE`.
4. Nhận biết sự khác nhau giữa cột tính toán **lưu sẵn (STORED/PERSISTED)** và **tính khi đọc (VIRTUAL)**, cùng các đánh đổi về lưu trữ, ghi và truy vấn.
5. Chọn đúng cơ chế cho giá trị khởi tạo, dữ liệu suy ra từ cùng hàng và quy tắc nghiệp vụ phức tạp; tránh nhầm `DEFAULT` với ràng buộc toàn vẹn hoặc tác vụ tự động khi cập nhật.

Đây là bài thuộc chương **Kiểu dữ liệu** của module `DATABASE_FUNDAMENTALS`. Việc chọn kiểu, đặt ràng buộc, thiết kế khóa và định nghĩa cách một cột nhận giá trị là những phần liên kết chặt chẽ trong mô hình quan hệ. Một lược đồ tốt cần diễn đạt rõ **giá trị được cấp khi nào**, **ai được phép thay đổi** và **DBMS bảo đảm điều gì**.

## 1. Bài toán thực tế: người dùng không gửi đủ mọi trường

Giả sử một ứng dụng bán hàng lưu chi tiết đơn hàng với các thông tin:

| Trường | Ý nghĩa | Nguồn dữ liệu mong muốn |
| --- | --- | --- |
| `so_luong` | Số đơn vị khách mua. | Người dùng hoặc quy trình đặt hàng cung cấp. |
| `don_gia` | Giá cho một đơn vị hàng tại thời điểm đặt. | Quy trình định giá chốt khi tạo đơn. |
| `trang_thai` | Trạng thái ban đầu của bản ghi. | Nếu không chỉ định, đặt `moi`. |
| `tao_luc` | Thời điểm tạo bản ghi. | DBMS điền khi thêm hàng. |
| `thanh_tien` | Thành tiền của dòng hàng. | Suy ra từ `so_luong × don_gia`. |

Ta thấy có **hai nhu cầu khác nhau**:

- Với `trang_thai` và `tao_luc`: cần một **giá trị khởi tạo** khi ứng dụng không cung cấp.
- Với `thanh_tien`: cần một **giá trị phụ thuộc vào dữ liệu khác trong chính hàng đó**; khi số lượng hoặc đơn giá đổi, thành tiền phải phù hợp với giá trị mới.

SQL cung cấp những cơ chế khác nhau để diễn đạt hai nhu cầu:

```mermaid
flowchart TD
    A["Một hàng sắp được thêm hoặc cập nhật"] --> B{"Cột có vai trò gì?"}
    B -->|"Giá trị khởi tạo khi thiếu"| C["DEFAULT"]
    B -->|"Giá trị suy ra từ cột khác<br/>trong cùng hàng"| D["Generated / Computed column"]
    B -->|"Quy tắc liên quan nhiều hàng,<br/>bảng khác hoặc tác vụ phụ"| E["Ứng dụng, giao dịch, trigger<br/>hoặc giải pháp phù hợp"]
    C --> F["Ràng buộc NOT NULL, CHECK,<br/>UNIQUE... kiểm tra tính hợp lệ"]
    D --> F
    E --> F
```

## 2. `DEFAULT`: giá trị được cấp khi chưa chỉ định

**Giá trị mặc định** là giá trị hoặc biểu thức mà DBMS sử dụng cho một cột **khi thao tác thêm hàng không cung cấp giá trị cho cột đó**, theo cú pháp và quy tắc của hệ quản trị.

Ví dụ PostgreSQL:

```sql
CREATE TABLE phieu_yeu_cau (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    noi_dung TEXT NOT NULL,
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'dang_xu_ly', 'da_dong')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Hai cột có DEFAULT được bỏ qua khi INSERT.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Kiểm tra đơn hàng mới')
RETURNING id, noi_dung, trang_thai, tao_luc;
```

DBMS tạo hàng với `noi_dung` do ứng dụng cung cấp, `trang_thai = 'moi'` và `tao_luc` do biểu thức mặc định quyết định.

### 2.1. Hai cách yêu cầu sử dụng mặc định

Với PostgreSQL, có thể **bỏ cột khỏi danh sách thêm** hoặc dùng từ khóa `DEFAULT` tường minh:

```sql
-- Bỏ cột trạng thái: dùng mặc định.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Yêu cầu A');

-- Ghi DEFAULT tường minh: cũng dùng mặc định.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu B', DEFAULT);

-- Cung cấp giá trị hợp lệ: không dùng mặc định.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu C', 'dang_xu_ly');
```

**DEFAULT không có nghĩa là một giá trị bắt buộc.** Nó là một phương án *điền giá trị khi thiếu*; câu lệnh có thể chỉ định giá trị khác nếu không vi phạm các quy tắc và kiểu dữ liệu của cột.

### 2.2. Bỏ cột khác với ghi `NULL`

Đây là khác biệt quan trọng nhất khi học `DEFAULT`:

| Cách INSERT | Ý định | Hành vi với cột có `DEFAULT 'moi'` và `NOT NULL` |
| --- | --- | --- |
| Không liệt kê cột `trang_thai`. | Không cung cấp giá trị. | DBMS dùng `'moi'`. |
| Ghi `trang_thai = DEFAULT`. | Yêu cầu giá trị mặc định. | DBMS dùng `'moi'`. |
| Ghi `trang_thai = 'dang_xu_ly'`. | Cung cấp giá trị cụ thể. | DBMS lưu `'dang_xu_ly'` nếu hợp lệ. |
| Ghi `trang_thai = NULL`. | Cung cấp giá trị `NULL` một cách tường minh. | PostgreSQL từ chối vì `NOT NULL`; **không tự thay bằng `'moi'`**. |

Ví dụ lỗi khi truyền `NULL`:

```sql
-- PostgreSQL: thất bại vì NOT NULL.
INSERT INTO phieu_yeu_cau (noi_dung, trang_thai)
VALUES ('Yêu cầu D', NULL);
```

Khi một cột **không có `DEFAULT` tường minh**, việc bỏ qua nó thường dẫn đến giá trị mặc định là `NULL` nếu không có cơ chế khác; nếu cột mang `NOT NULL` thì câu lệnh thêm có thể thất bại. Chi tiết ngoại lệ như cột identity, generated hay cơ chế riêng của sản phẩm phải xem theo DBMS.

### 2.3. Mặc định hằng số và mặc định biểu thức

Giá trị mặc định có thể là:

- **Hằng số**, ví dụ `DEFAULT 0`, `DEFAULT 'moi'`.
- **Biểu thức của DBMS**, ví dụ `DEFAULT CURRENT_TIMESTAMP`, sinh UUID qua hàm phù hợp hoặc lấy giá trị tiếp theo từ sequence.

```sql
-- PostgreSQL: ba kiểu giá trị khởi tạo có ý nghĩa khác nhau.
CREATE TABLE tac_vu (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL,
    uu_tien INTEGER NOT NULL DEFAULT 3 CHECK (uu_tien BETWEEN 1 AND 5),
    da_hoan_thanh BOOLEAN NOT NULL DEFAULT FALSE,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Biểu thức mặc định được đánh giá theo quy tắc của DBMS khi cần tạo giá trị. Đặc biệt trong PostgreSQL, `CURRENT_TIMESTAMP` phản ánh **thời điểm bắt đầu giao dịch**; nhiều lệnh trong cùng giao dịch có thể nhận cùng giá trị. Nếu muốn đo thời điểm thực thi tuyệt đối của từng thao tác, phải chọn cơ chế thời gian phù hợp với mục đích và DBMS.

**Giới hạn đáng chú ý:** Trong PostgreSQL, biểu thức `DEFAULT` không thể tham chiếu trực tiếp tới **cột khác của chính hàng**; vì vậy không thể định nghĩa `thanh_tien DEFAULT (so_luong * don_gia)`. Đó là tình huống dành cho **cột được tính toán** hoặc một giải pháp khác.

### 2.4. `DEFAULT` có tự chạy lại khi cập nhật không?

**Không theo mặc định.** Nếu hàng đã có `trang_thai = 'moi'`, một lệnh `UPDATE` chỉ thay đổi `noi_dung` sẽ không tự cấp lại trạng thái và thời điểm tạo:

```sql
-- Giả sử hàng id = 1 tồn tại.
UPDATE phieu_yeu_cau
SET noi_dung = 'Đã bổ sung mô tả'
WHERE id = 1;

-- Đặt lại trạng thái bằng DEFAULT là hành động chủ động:
UPDATE phieu_yeu_cau
SET trang_thai = DEFAULT
WHERE id = 1;
```

Muốn tự ghi thời điểm **cập nhật cuối cùng**, cần logic cập nhật từ ứng dụng, trigger hoặc khả năng đặc thù như cú pháp `ON UPDATE` của một số DBMS. Không được xem `DEFAULT CURRENT_TIMESTAMP` như một cơ chế tự động cập nhật `updated_at` ở mỗi lần sửa hàng.

## 3. Cột được tính toán: giá trị được suy ra từ biểu thức

**Cột được tính toán** (*computed column* hoặc *generated column*) chứa hoặc biểu diễn giá trị được tính từ một biểu thức do lược đồ định nghĩa. Đối với nhiều DBMS, biểu thức có thể tham chiếu **các cột khác trong cùng hàng**.

Ví dụ với chi tiết đơn hàng:

\[
\text{thanh\_tien} = \text{so\_luong} \times \text{don\_gia}
\]

Đây là một quan hệ phụ thuộc về dữ liệu: thành tiền không cần được nhập lại từ giao diện nếu nó luôn bằng tích của số lượng và đơn giá đã chốt.

### 3.1. Ví dụ PostgreSQL với cột generated lưu sẵn

```sql
CREATE TABLE chi_tiet_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12, 2) NOT NULL CHECK (don_gia >= 0),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'xac_nhan', 'da_huy')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    thanh_tien NUMERIC(20, 2)
        GENERATED ALWAYS AS (so_luong * don_gia) STORED
);

INSERT INTO chi_tiet_don (so_luong, don_gia)
VALUES (3, 125000.00)
RETURNING id, so_luong, don_gia, thanh_tien, trang_thai;
```

Giá trị suy ra:

| `so_luong` | `don_gia` | `thanh_tien` | `trang_thai` |
| ---: | ---: | ---: | --- |
| 3 | 125.000,00 | 375.000,00 | moi |

`thanh_tien` được DBMS tính từ hai cột nguồn. Ta dùng `NUMERIC` để biểu diễn giá trị tiền theo số thập phân chính xác, với độ rộng đủ cho phạm vi giả định. Cần chọn độ chính xác và quy tắc làm tròn thực tế theo nghiệp vụ; kiểu số không tự giải quyết cách tính thuế hay khuyến mại.

Lệnh thay đổi số lượng:

```sql
-- Giả sử hàng vừa tạo có id = 1.
UPDATE chi_tiet_don
SET so_luong = 4
WHERE id = 1
RETURNING so_luong, don_gia, thanh_tien;

-- Với đơn giá không đổi 125000.00:
-- thanh_tien = 4 * 125000.00 = 500000.00
```

Đối với dạng `STORED`, DBMS tính lại cột generated khi dữ liệu phụ thuộc thay đổi theo quy tắc của hệ quản trị và lưu kết quả vào bảng. Nếu ứng dụng tự lưu thêm một cột thường `thanh_tien`, người phát triển sẽ phải bảo đảm mọi đường cập nhật đều tính đúng, điều này dễ gây sai lệch khi có nhiều dịch vụ cùng ghi.

### 3.2. Có được tự ghi giá trị vào cột generated không?

Với cú pháp `GENERATED ALWAYS AS ... STORED` của PostgreSQL, cột generated không phải cột ứng dụng có thể tùy ý gán giá trị:

```sql
-- PostgreSQL: không được tự cung cấp giá trị cụ thể cho generated column.
INSERT INTO chi_tiet_don (so_luong, don_gia, thanh_tien)
VALUES (3, 125000.00, 1);

-- Thay đổi giá trị nguồn để DBMS tính lại:
UPDATE chi_tiet_don
SET don_gia = 130000.00
WHERE id = 1;
```

Lệnh `INSERT` đầu tiên là **ví dụ lỗi có chủ đích**; nên chạy riêng để quan sát thông báo. Không thể dùng generated column như một cột nhập liệu tùy ý. Khả năng dùng từ khóa `DEFAULT` khi gán vào cột generated và các giới hạn chi tiết phụ thuộc sản phẩm.

### 3.3. Generated column khác gì `DEFAULT`?

| Tiêu chí | `DEFAULT` | Cột generated/computed |
| --- | --- | --- |
| **Mục đích chính** | Cấp giá trị ban đầu khi không cung cấp. | Biểu diễn giá trị được suy ra từ biểu thức. |
| **Thời điểm áp dụng** | Khi thêm hàng (hoặc khi yêu cầu `DEFAULT` tường minh). | Khi ghi/cập nhật dữ liệu phụ thuộc hoặc khi đọc, tùy kiểu cột. |
| **Tham chiếu cột cùng hàng** | PostgreSQL không cho phép trong biểu thức mặc định. | Thường hỗ trợ trong biểu thức generated, với giới hạn. |
| **Có tự đổi khi cột nguồn đổi?** | Không, nếu không chủ động áp dụng lại mặc định. | Có theo định nghĩa biểu thức và cách thực thi của DBMS. |
| **Ứng dụng có gán giá trị tùy ý được không?** | Có thể gán giá trị cụ thể nếu hợp lệ. | Thông thường không thể gán trực tiếp khi cột được khai báo luôn tính. |
| **Có thể dùng hàm thời gian không ổn định?** | Nhiều DBMS cho phép, ví dụ thời điểm tạo. | Thường hạn chế biểu thức không xác định hoặc thay đổi theo thời gian. |
| **Có bảo đảm mọi giá trị đều hợp lệ?** | Không; cần kiểu và ràng buộc thích hợp. | Chỉ bảo đảm quan hệ với biểu thức; vẫn cần quy tắc kiểm tra nghiệp vụ. |

## 4. Hai cách tổ chức generated column: STORED và VIRTUAL

Tùy DBMS, cột được tính toán có thể được lưu vật lý hoặc chỉ tính khi cần:

**STORED / PERSISTED:** Giá trị biểu thức được lưu cùng dữ liệu bảng; hệ thống cập nhật lại giá trị khi các cột nguồn thay đổi. Tên tính năng và quy tắc kiểm soát phụ thuộc sản phẩm.

**VIRTUAL / không lưu sẵn:** Giá trị biểu thức được xác định khi truy cập hoặc xử lý truy vấn; không dành dung lượng lưu như một cột dữ liệu độc lập theo cùng cách với STORED.

```mermaid
flowchart TD
    A["Dữ liệu nguồn trong một hàng<br/>so_luong, don_gia"] --> B{"Cách triển khai"}
    B --> C["STORED / PERSISTED"]
    B --> D["VIRTUAL"]
    C --> E["Tính trong quá trình ghi<br/>và lưu kết quả"]
    D --> F["Tính khi đọc hoặc<br/>khi xử lý biểu thức"]
    E --> G["SELECT nhận giá trị<br/>đã được duy trì"]
    F --> G
```

| Tiêu chí | STORED/PERSISTED | VIRTUAL/không lưu sẵn |
| --- | --- | --- |
| Dung lượng bảng | Cần lưu thêm giá trị tính toán. | Thường giảm dung lượng dữ liệu tính toán. |
| Chi phí ghi | Có thể tăng vì phải tính và duy trì giá trị. | Có thể giảm phần ghi của giá trị suy ra. |
| Chi phí đọc | Có thể đọc giá trị đã được tính sẵn. | Có thể tốn CPU để tính khi truy vấn. |
| Chỉ mục trên cột | Khả năng hỗ trợ tùy sản phẩm. | Cũng tùy sản phẩm, biểu thức và loại chỉ mục. |
| Khả năng sử dụng | Phụ thuộc cú pháp, phiên bản, quy tắc hàm và kiểu dữ liệu. | Phụ thuộc cú pháp, phiên bản, quy tắc hàm và kiểu dữ liệu. |

Không nên khẳng định tuyệt đối rằng `VIRTUAL` luôn đọc chậm hoặc `STORED` luôn tốt hơn: bộ tối ưu, cache, chỉ mục, số lần đọc/ghi và độ phức tạp biểu thức ảnh hưởng kết quả. Một số hệ còn có cơ chế cột tính toán hoặc chỉ mục biểu thức với cách tối ưu khác hai nhãn này.

## 5. Giới hạn biểu thức: không phải công thức nào cũng thành generated column

### 5.1. Biểu thức cần tuân theo quy tắc của DBMS

Ví dụ với **PostgreSQL**, biểu thức cột generated phải dùng các thao tác và hàm **immutable** theo định nghĩa hệ quản trị; không được tham chiếu tùy ý các hàng khác, bảng khác hoặc truy vấn con, và có những hạn chế khác về tham chiếu cột generated.

Như vậy phép tính này phù hợp về bản chất:

```text
thanh_tien = so_luong * don_gia
```

Nhưng công thức kiểu:

```text
tuoi_hien_tai = nam_hien_tai - nam_sinh
```

không phù hợp để lưu dưới dạng cột generated cố định nếu `nam_hien_tai` phụ thuộc ngày hiện tại. Tuổi thay đổi theo thời gian **ngay cả khi bản ghi không được cập nhật**, trong khi một cột STORED phụ thuộc giá trị nguồn chỉ được tính lại theo cơ chế cập nhật của DBMS. Với PostgreSQL, biểu thức phụ thuộc `CURRENT_DATE` cũng không thỏa điều kiện `immutable`.

Để hiển thị tuổi hiện tại, có thể tính trong truy vấn khi cần:

```sql
-- PostgreSQL: tính tuổi từ ngày sinh khi đọc, không lưu như generated column.
SELECT id,
       ngay_sinh,
       EXTRACT(YEAR FROM age(CURRENT_DATE, ngay_sinh)) AS tuoi
FROM khach_hang;
```

Ví dụ giả định tồn tại bảng `khach_hang(id, ngay_sinh)` với `ngay_sinh` kiểu `DATE`. Kết quả có thể biến đổi theo ngày mà không yêu cầu ghi lại từng bản ghi.

### 5.2. Không dùng generated column thay cho truy vấn tổng hợp toàn bảng

Một công thức như “tổng tiền của **mọi dòng hàng thuộc đơn số 10**” phụ thuộc nhiều hàng. Phép tính:

\[
\operatorname{SUM}_{\text{dòng thuộc đơn}}(\text{so\_luong}\times\text{don\_gia})
\]

khác với `thanh_tien` của **một dòng hàng**. Không nên thử dùng một cột generated tham chiếu tùy ý sang các dòng khác để tính tổng đơn. Tùy nhu cầu, có thể:

- Tính trực tiếp bằng `SUM` và `GROUP BY` trong truy vấn.
- Sử dụng view hoặc materialized view theo đặc tính DBMS.
- Lưu tổng đã tính trong bảng riêng và duy trì nhất quán bằng giao dịch, trigger hoặc quy trình xử lý được thiết kế, nếu cần hiệu năng đọc hoặc lưu dấu nghiệp vụ.

### 5.3. Cột được tính toán vẫn cần kiểu và giới hạn biểu diễn

`thanh_tien` có thể vượt phạm vi nếu số lượng hoặc đơn giá quá lớn. Việc dùng generated column **không loại bỏ nguy cơ tràn, cắt phần thập phân hoặc lỗi làm tròn**. Cần kiểm tra:

- Kiểu và phạm vi của **các cột nguồn**.
- Kiểu của **biểu thức trung gian**.
- Kiểu và độ chính xác của **cột kết quả**.
- Quy tắc làm tròn, thuế, chiết khấu và đơn vị tiền.

Ví dụ `NUMERIC(12,2)` cho phép phần số nguyên tối đa 10 chữ số; nếu số lượng lớn, tích của hai giá trị có thể đòi `NUMERIC` với độ chính xác lớn hơn. Bài toán đơn giá và tiền cũng phải xác định rõ loại giá: trước thuế, sau thuế, có chiết khấu hay đã chốt tại thời điểm đơn hàng.

### 5.4. Cột generated không thay thế ràng buộc toàn vẹn

DBMS có thể tính đúng `so_luong × don_gia` nhưng **không tự biết** đơn giá có hợp lệ không, có được phép bán âm tồn kho không hoặc khách có thuộc chương trình giảm giá không. Vì thế vẫn cần:

- `NOT NULL` để bảo đảm giá trị bắt buộc ở các cột nguồn.
- `CHECK` để giới hạn miền giá trị, ví dụ `so_luong > 0`, `don_gia >= 0`.
- `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` để bảo vệ định danh và tham chiếu.
- Giao dịch và kiểm tra nghiệp vụ cho các quy tắc liên quan nhiều bản ghi hay quy trình.

## 6. Khi thay đổi lược đồ, dữ liệu cũ có được điền lại không?

Với **một cột đã tồn tại**, việc đổi biểu thức mặc định cho các lần ghi tiếp theo không tự động sửa tất cả giá trị trước đó:

```sql
-- PostgreSQL, áp dụng cho bảng phieu_yeu_cau đã tạo.
ALTER TABLE phieu_yeu_cau
ALTER COLUMN trang_thai SET DEFAULT 'dang_xu_ly';

-- Những hàng mới bỏ qua trang_thai sẽ dùng 'dang_xu_ly'.
INSERT INTO phieu_yeu_cau (noi_dung)
VALUES ('Yêu cầu sau khi đổi mặc định');

-- Những hàng cũ có trang_thai='moi' vẫn giữ nguyên
-- nếu không được UPDATE riêng.
```

Đối với `ALTER TABLE ... ADD COLUMN ... DEFAULT ...`, cách các hàng cũ được hiển thị hoặc điền giá trị và chi phí thay đổi cấu trúc **phụ thuộc DBMS, phiên bản, biểu thức và chiến lược triển khai**; không nên áp dụng máy móc quy tắc “chỉ hàng mới” của `SET DEFAULT` cho mọi trường hợp thêm cột.

Nếu nghiệp vụ muốn **thay đổi giá trị hiện có**, phải thực hiện một thao tác dữ liệu riêng, ví dụ:

```sql
-- Cẩn thận: đây là thao tác thay đổi dữ liệu.
-- Chỉ thực hiện khi yêu cầu nghiệp vụ thật sự muốn chuyển trạng thái.
UPDATE phieu_yeu_cau
SET trang_thai = 'dang_xu_ly'
WHERE trang_thai = 'moi';
```

Một cập nhật như vậy có thể ảnh hưởng logic vận hành, audit và số lượng lớn bản ghi; cần chọn điều kiện lọc đúng và kiểm tra hậu quả. Với cột generated, việc sửa biểu thức hoặc chuyển giữa STORED và VIRTUAL cũng có các giới hạn riêng; một số thay đổi có thể cần tính lại dữ liệu, xây lại chỉ mục hoặc tái cấu trúc bảng.

## 7. Phân biệt DEFAULT, generated column, trigger và view

Trong thiết kế cơ sở dữ liệu, **không có một cơ chế duy nhất phù hợp mọi yêu cầu**.

| Cơ chế | Phù hợp cho | Giới hạn cần nhớ |
| --- | --- | --- |
| **DEFAULT** | Trạng thái khởi tạo, cờ boolean, thời điểm thêm, giá trị sinh mặc định. | Thường chỉ áp dụng khi không chỉ định lúc thêm; không tự tính lại khi cột khác đổi. |
| **Generated/computed column** | Diện tích = dài × rộng, thành tiền dòng = số lượng × đơn giá, chuẩn hóa biểu thức theo cùng hàng khi hợp lệ. | Giới hạn biểu thức; thường không truy vấn tùy ý bảng/hàng khác hoặc thời gian hiện tại. |
| **Trigger** | Phản ứng khi INSERT/UPDATE/DELETE, ghi log hoặc thực hiện quy tắc phức tạp ở DBMS. | Tăng chi phí và độ phức tạp, có thể gây tác dụng phụ khó thấy nếu thiết kế không rõ. |
| **View** | Biểu diễn giá trị tính khi truy vấn; kết hợp bảng và tính toán logic. | View thông thường không tự lưu kết quả; chi phí truy vấn phụ thuộc định nghĩa và bộ tối ưu. |
| **Materialized view/bảng tổng hợp** | Tổng hợp nhiều hàng phục vụ báo cáo đọc thường xuyên. | Cần cơ chế làm mới/duy trì nhất quán; mức độ cập nhật tức thời phụ thuộc hệ. |
| **Ứng dụng + giao dịch** | Quy trình nghiệp vụ, quyền truy cập, cập nhật nhiều bảng và giao tiếp hệ khác. | Nhiều đường ghi phải tuân theo cùng quy tắc; cần dùng đúng giao dịch và ràng buộc DBMS. |

### 7.1. Ví dụ: giá đơn hàng phải được chốt tại thời điểm mua

Nếu bảng `san_pham` chứa **giá niêm yết hiện tại**, ta không nên định nghĩa thành tiền dòng đơn hàng luôn tính từ giá niêm yết **đang thay đổi** trong bảng sản phẩm. Một đơn hàng lịch sử cần lưu `don_gia` **đã chốt khi đặt**:

```text
san_pham:
  id=101, gia_niem_yet_hien_tai=135000

chi_tiet_don:
  san_pham_id=101, so_luong=3, don_gia_da_chot=125000
  thanh_tien=3 * 125000=375000
```

Giá niêm yết tăng sau khi đặt không được tự đổi lịch sử giao dịch. Một **cột generated** có thể tính `thanh_tien` từ `don_gia_da_chot` và `so_luong` của cùng hàng; còn việc **chọn và lưu đơn giá chốt** phải do quy trình nghiệp vụ bảo đảm.

### 7.2. Ví dụ: `created_at` và `updated_at` không giống nhau

`tao_luc TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` thích hợp làm thời điểm khởi tạo khi DBMS tạo hàng. Nhưng một cột `cap_nhat_luc` thể hiện *lần sửa cuối* đòi hỏi quy tắc cập nhật rõ ràng: ứng dụng gán giá trị khi sửa, trigger ở DBMS hoặc hỗ trợ tự cập nhật riêng của sản phẩm.

Việc chuyển `cap_nhat_luc` thành cột generated dựa trên `CURRENT_TIMESTAMP` không giải quyết được vấn đề, vì thời gian hiện tại thay đổi mà không phụ thuộc một thao tác ghi của hàng. Không có quy tắc thống nhất “mọi loại timestamp đều là generated column”.

## 8. Cú pháp và hỗ trợ không hoàn toàn giống nhau giữa các DBMS

### 8.1. PostgreSQL

PostgreSQL hỗ trợ `DEFAULT` và cú pháp `GENERATED ALWAYS AS (expression) STORED` như các ví dụ trên. Phạm vi hỗ trợ dạng VIRTUAL và quy tắc biểu thức cần xem theo phiên bản PostgreSQL cụ thể. `GENERATED ... AS IDENTITY` là **cơ chế tạo giá trị định danh bằng sequence**, không phải một phép tính cột cùng hàng như `so_luong * don_gia`.

### 8.2. MySQL

MySQL có cột generated với dạng `VIRTUAL` và `STORED`, cùng các quy tắc riêng về hàm và biểu thức được phép. Một số phiên bản/chế độ có cú pháp mặc định biểu thức và quy tắc kiểm tra dữ liệu khác PostgreSQL.

### 8.3. SQL Server

SQL Server thường dùng cú pháp `AS (expression)` cho **computed column** và có thể dùng `PERSISTED` khi thỏa điều kiện. Giá trị mặc định thường được khai báo bằng **DEFAULT constraint**. Giới hạn tính xác định, độ chính xác và khả năng đánh chỉ mục cần đối chiếu tài liệu của phiên bản triển khai.

### 8.4. SQLite

SQLite có hỗ trợ generated column `VIRTUAL` và `STORED` ở các phiên bản tương ứng, đồng thời có quy tắc đặc thù về biểu thức và việc thay đổi lược đồ. Cơ chế kiểu dữ liệu của SQLite linh hoạt hơn một số RDBMS khác, vì vậy cần kiểm tra hành vi ép kiểu và ràng buộc trong trường hợp thực tế.

Điểm chung là **khái niệm giống nhau không bảo đảm cú pháp, thời điểm tính toán, giới hạn hàm hoặc khả năng tạo chỉ mục giống nhau**. Khi di trú hệ thống, cần kiểm tra từng cột và chạy thử các tình huống INSERT, UPDATE, lỗi ràng buộc và đổi schema.

## 9. Những lỗi thiết kế và cách khắc phục

| Cách làm dễ sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| Gán `DEFAULT 'moi'` và cho rằng mọi trạng thái chỉ có thể là `moi`. | Giá trị khác vẫn có thể được ghi. | Thêm `NOT NULL` và `CHECK`/ràng buộc phù hợp. |
| Gửi `NULL` và hy vọng DBMS thay bằng `DEFAULT`. | `NULL` tường minh không kích hoạt mặc định thông thường. | Bỏ cột khỏi INSERT hoặc dùng `DEFAULT`; quy định rõ cách xử lý đầu vào. |
| Dùng `DEFAULT CURRENT_TIMESTAMP` cho `updated_at`. | Không tự cập nhật khi sửa bản ghi. | Dùng logic cập nhật/trigger hoặc tính năng hỗ trợ riêng. |
| Lưu `thanh_tien` như cột thường, tính lại ở nhiều dịch vụ. | Dễ tạo sai lệch khi quên cập nhật. | Dùng generated column nếu công thức cùng hàng và được DBMS hỗ trợ. |
| Dùng generated column cho tuổi hiện tại từ ngày sinh. | Tuổi thay đổi theo thời gian; biểu thức có thể không hợp lệ với generated column. | Tính khi SELECT hoặc định nghĩa view thích hợp. |
| Dùng generated column để tính tổng từ bảng khác. | Vượt giới hạn biểu thức hàng trong nhiều DBMS. | Dùng truy vấn tổng hợp, view hoặc cơ chế duy trì tổng phù hợp. |
| Chọn `STORED` cho mọi biểu thức. | Tăng dung lượng và chi phí cập nhật, chưa chắc cải thiện tải thực tế. | Đo mẫu truy vấn; cân nhắc VIRTUAL, biểu thức truy vấn và chỉ mục. |
| Đổi `DEFAULT` rồi kỳ vọng hàng cũ đổi theo. | `SET DEFAULT` trên cột có sẵn không sửa giá trị hiện có. | Nếu thật sự cần, thực hiện backfill/UPDATE có kiểm soát. |

## 10. Tình huống thực hành

Một hệ thống quản lý yêu cầu hỗ trợ cần lưu:

- `muc_do`: số từ 1 đến 5, mặc định 3.
- `trang_thai`: mặc định `'moi'`, chỉ chấp nhận `'moi'`, `'dang_xu_ly'`, `'dong'`.
- `tao_luc`: thời điểm tạo yêu cầu.
- `gio_xu_ly`: tổng số giờ làm việc.
- `chi_phi_uoc_tinh`: bằng `gio_xu_ly × don_gia_phut`; cả hai trường nguồn thuộc cùng hàng và có giá trị không âm.

Một phương án PostgreSQL:

```sql
CREATE TABLE yeu_cau_ho_tro (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mo_ta TEXT NOT NULL,
    muc_do INTEGER NOT NULL DEFAULT 3
        CHECK (muc_do BETWEEN 1 AND 5),
    trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'
        CHECK (trang_thai IN ('moi', 'dang_xu_ly', 'dong')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    gio_xu_ly NUMERIC(8, 2) NOT NULL DEFAULT 0
        CHECK (gio_xu_ly >= 0),
    don_gia_gio NUMERIC(12, 2) NOT NULL CHECK (don_gia_gio >= 0),
    chi_phi_uoc_tinh NUMERIC(20, 2)
        GENERATED ALWAYS AS (gio_xu_ly * don_gia_gio) STORED
);

INSERT INTO yeu_cau_ho_tro (mo_ta, don_gia_gio)
VALUES ('Khôi phục dữ liệu sao lưu', 150000.00)
RETURNING id, muc_do, trang_thai, gio_xu_ly, chi_phi_uoc_tinh;
```

Giá trị vừa tạo có `muc_do=3`, `trang_thai='moi'`, `gio_xu_ly=0` và `chi_phi_uoc_tinh=0`. `don_gia_gio` không có mặc định, nên ứng dụng buộc phải cung cấp giá trị hợp lệ.

Giả sử yêu cầu vừa thêm có `id=1`:

```sql
UPDATE yeu_cau_ho_tro
SET gio_xu_ly = 2.5,
    trang_thai = 'dang_xu_ly'
WHERE id = 1
RETURNING gio_xu_ly, don_gia_gio, chi_phi_uoc_tinh, trang_thai;

-- chi_phi_uoc_tinh = 2.5 * 150000.00 = 375000.00
```

**Điểm cần cân nhắc:** Cột `gio_xu_ly` được hiểu là *số giờ xử lý*, phù hợp với `don_gia_gio`. Nếu nghiệp vụ lưu **phút xử lý** thì phải thay công thức cho nhất quán với đơn vị, chẳng hạn chuyển phút sang giờ trước khi tính. Tên cột và công thức là một phần quan trọng của thiết kế dữ liệu đúng nghĩa.

## 11. Tự kiểm tra

**Câu 1.** Với `trang_thai VARCHAR(20) NOT NULL DEFAULT 'moi'`, điều gì xảy ra khi INSERT bỏ cột, ghi `DEFAULT` và ghi `NULL`?

*Gợi ý:* Hai trường hợp đầu lấy `'moi'`; ghi `NULL` tường minh vi phạm `NOT NULL` trong PostgreSQL.

**Câu 2.** Nếu `thanh_tien` là cột generated từ `so_luong * don_gia`, tại sao người dùng không nên gửi `thanh_tien` riêng khi tạo đơn?

*Gợi ý:* Giá trị phải được DBMS tính từ cột nguồn theo định nghĩa lược đồ; tự gán có thể bị từ chối và tạo ra hai nguồn sự thật mâu thuẫn.

**Câu 3.** Vì sao `DEFAULT CURRENT_TIMESTAMP` không tự làm `updated_at` luôn đúng khi hàng bị UPDATE?

*Gợi ý:* Mặc định áp dụng trong quá trình cấp giá trị khi thêm hàng hoặc được yêu cầu tường minh; nó không mặc nhiên là một cơ chế chạy mỗi lần UPDATE.

**Câu 4.** Trường hợp nào cần tính khi truy vấn thay vì generated STORED: `so_luong * don_gia` hay `tuoi_hien_tai`?

*Gợi ý:* Tuổi hiện tại phụ thuộc thời gian đang trôi và không tự đổi khi dữ liệu hàng giữ nguyên. Tích số lượng với đơn giá ổn định theo các cột nguồn cùng hàng nên phù hợp hơn.

**Câu 5.** Sau khi chạy `ALTER TABLE ... ALTER COLUMN trang_thai SET DEFAULT 'dang_xu_ly'`, những hàng cũ đã có `trang_thai='moi'` có tự đổi không?

*Gợi ý:* Không. `SET DEFAULT` thay cách cấp giá trị mặc định về sau, không thay đổi hàng cũ đã có giá trị.

**Câu 6.** Khi nào cần xem xét `STORED` thay vì `VIRTUAL`?

*Gợi ý:* Cân nhắc khối lượng đọc/ghi, chi phí tính toán, dung lượng và khả năng đánh chỉ mục của DBMS cụ thể; không có lựa chọn tối ưu tuyệt đối.

## Tổng kết

**DEFAULT** là cơ chế **cung cấp giá trị khởi tạo khi không chỉ định**, không tự biến cột thành bất biến và không thay thế `NOT NULL`, `CHECK` hay các ràng buộc khác. **Generated/computed column** là cơ chế **duy trì hoặc biểu diễn giá trị suy ra từ biểu thức**, thường dựa trên các cột nguồn của cùng hàng. Tùy DBMS, giá trị được lưu sẵn hoặc tính lúc đọc với đánh đổi về lưu trữ, chi phí cập nhật và thực thi truy vấn.

Khi thiết kế kiểu dữ liệu trong hệ quan hệ, hãy đặt ba câu hỏi: **Cột này cần giá trị ban đầu hay công thức phụ thuộc? Giá trị phải thay đổi khi nào? Các quy tắc toàn vẹn và giới hạn của DBMS có bảo vệ đúng dữ liệu nghiệp vụ không?** Trả lời rõ những câu hỏi đó giúp chọn đúng `DEFAULT`, generated column, ràng buộc, view, trigger hoặc logic ứng dụng.
