# FOREIGN KEY và điều kiện tồn tại của bản ghi được tham chiếu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **khóa ngoại (FOREIGN KEY)** bảo vệ **tính toàn vẹn tham chiếu (referential integrity)** như thế nào.
2. Phát biểu chính xác điều kiện tồn tại của bản ghi được tham chiếu, phân biệt **bảng con/bảng tham chiếu** và **bảng cha/bảng được tham chiếu**.
3. Dự đoán hành vi khi **thêm, sửa, xóa** dữ liệu, bao gồm các chính sách `NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL` và `SET DEFAULT`.
4. Hiểu ảnh hưởng của `NULL`, khóa ngoại ghép, ràng buộc duy nhất phía được tham chiếu và thời điểm kiểm tra ràng buộc.
5. Viết SQL minh họa, nhận diện bản ghi mồ côi và thiết kế quy tắc xóa/cập nhật phù hợp với nghiệp vụ.

Đây là bài thuộc chương **Ràng buộc toàn vẹn** trong module `DATABASE_FUNDAMENTALS`. Khóa ngoại kết nối kiến thức về bảng, khóa chính/khóa ứng viên, SQL, giao dịch và truy cập đồng thời: một ứng dụng đáng tin cậy phải giữ được quan hệ hợp lệ giữa các bản ghi dù nhiều người dùng cùng cập nhật dữ liệu.

## 1. Vấn đề: đơn hàng tham chiếu đến khách không tồn tại

Xét hai bảng trong hệ thống bán hàng:

**`khach_hang`**

| id | ten |
| ---: | --- |
| 10 | Nguyễn An |
| 20 | Trần Bình |

**`don_hang`**

| id | khach_hang_id | tong_tien |
| ---: | ---: | ---: |
| 1001 | 10 | 250000 |
| 1002 | 20 | 380000 |
| 1003 | 99 | 150000 |

Đơn hàng `1003` ghi `khach_hang_id = 99`, nhưng **không có** khách hàng mang `id = 99`. Nếu nghiệp vụ yêu cầu mọi đơn hàng phải thuộc một khách hợp lệ, bản ghi này là **tham chiếu mồ côi (orphan reference)**.

Chỉ kiểm tra ở giao diện ứng dụng là chưa đủ. Một chương trình nhập dữ liệu, một API khác hoặc lệnh SQL thủ công vẫn có thể tạo ra lỗi nếu thiếu biện pháp kiểm soát chung ở cơ sở dữ liệu.

**FOREIGN KEY** là ràng buộc khai báo cho DBMS biết rằng giá trị một hay nhiều cột trong bảng tham chiếu phải **khớp với giá trị khóa hợp lệ của một hàng bên bảng được tham chiếu**, trừ những trường hợp `NULL` được phép theo quy tắc của ràng buộc.

```mermaid
flowchart LR
    P["khach_hang (bảng cha)<br/>id: PRIMARY KEY<br/>10, 20"]
    C["don_hang (bảng con)<br/>khach_hang_id: FOREIGN KEY<br/>10, 20"]
    C -->|"phải tham chiếu đến<br/>khóa đã tồn tại"| P
```

Tên gọi “cha/con” giúp ghi nhớ **hướng tham chiếu**, không đồng nghĩa quan hệ kế thừa đối tượng hoặc thứ bậc tổ chức. Một hàng khách hàng có thể có **0, 1 hoặc nhiều** đơn hàng; khóa ngoại tự nó không bắt buộc mỗi khách phải có đơn.

## 2. Định nghĩa hình thức của điều kiện tham chiếu

Giả sử quan hệ `CHA` có khóa được tham chiếu `K` và quan hệ `CON` có tập thuộc tính khóa ngoại `F` tương ứng. Với khóa ngoại bắt buộc có giá trị, mỗi bộ `c` trong `CON` phải thỏa:

\[
\forall c \in CON,\ \exists p \in CHA:\ c[F]=p[K].
\]

Nghĩa là: **với từng hàng con, phải tìm được hàng cha có giá trị khóa khớp**.

Trong SQL, nếu các cột khóa ngoại được phép `NULL`, quy tắc có thêm ngoại lệ tùy kiểu đối sánh `MATCH`, thường gặp nhất là `MATCH SIMPLE`. Do đó phát biểu “mọi hàng con đều phải có cha” chỉ hoàn toàn đúng khi khóa ngoại được khai báo **`NOT NULL` trên tất cả thành phần** và không có ngoại lệ khác.

### 2.1. Vai trò hai phía

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Bảng được tham chiếu (*referenced/parent*) | `khach_hang` | Chứa những hàng được phép làm đích tham chiếu. |
| Khóa đích được tham chiếu | `khach_hang.id` | Có tính duy nhất phù hợp, ví dụ khóa chính. |
| Bảng tham chiếu (*referencing/child*) | `don_hang` | Chứa các hàng có giá trị cần kiểm tra tham chiếu. |
| Cột khóa ngoại | `don_hang.khach_hang_id` | Giá trị phải khớp khóa đích, trừ trường hợp `NULL` hợp lệ. |

**Khóa ngoại không tự tạo ra khóa chính ở bảng con.** Một khách có nhiều đơn, vì thế `don_hang.khach_hang_id` có thể xuất hiện nhiều lần. Nếu nghiệp vụ yêu cầu quan hệ một–một, cần bổ sung `UNIQUE` thích hợp trên cột khóa ngoại.

### 2.2. Phía được tham chiếu phải có khóa phù hợp

Một khóa ngoại cần tham chiếu đến tập cột có khả năng xác định một hàng đích. Trong PostgreSQL, đích có thể là **khóa chính**, các cột thuộc **ràng buộc `UNIQUE` hợp lệ**, hoặc một **unique index không partial** phù hợp (theo quy tắc của hệ).

Ví dụ một bảng khách có `id` là khóa chính và `ma_khach` là mã nghiệp vụ duy nhất: bảng con có thể tham chiếu một trong hai, nếu đích đáp ứng quy tắc của DBMS. Không thể tùy ý tham chiếu cột `ten` có thể trùng rồi hy vọng DBMS tự đoán đó là khách nào.

## 3. Khai báo khóa ngoại bằng SQL

Các ví dụ dưới đây dùng **PostgreSQL**. Một số câu lệnh thử lỗi được ghi chú để chạy độc lập; cú pháp, cách kiểm tra ràng buộc và thông báo lỗi có thể khác ở MySQL, SQL Server hoặc SQLite.

```sql
CREATE TABLE khach_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL UNIQUE,
    ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL,
    tong_tien NUMERIC(14, 2) NOT NULL CHECK (tong_tien >= 0),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_don_hang_khach_hang
        FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);
```

Ý nghĩa các thành phần:

- `FOREIGN KEY (khach_hang_id)` khai báo **cột phía con** được kiểm tra.
- `REFERENCES khach_hang(id)` chỉ định **bảng và khóa đích**.
- `NOT NULL` biến việc có khách hàng thành **bắt buộc** cho mọi đơn hàng.
- `ON DELETE RESTRICT` ngăn xóa khách hàng đang có đơn tham chiếu.
- `ON UPDATE CASCADE` cho phép DBMS cập nhật giá trị khóa ngoại khi giá trị khóa đích được đổi hợp lệ; việc thay khóa chính được thiết kế hiếm khi cần trong ví dụ dùng identity.

Ràng buộc có tên `fk_don_hang_khach_hang` giúp nhận diện dễ hơn trong thông báo lỗi và thao tác thay đổi schema.

### 3.1. Thêm dữ liệu theo đúng thứ tự

Ta tạo khách hàng trước, sau đó tạo đơn hàng sử dụng mã nội bộ thực tế của khách:

```sql
INSERT INTO khach_hang (ma_khach, ten)
VALUES ('KH-001', 'Nguyễn An');

-- Lấy ID thông qua mã nghiệp vụ, không giả định ID luôn bằng 1.
INSERT INTO don_hang (khach_hang_id, tong_tien)
SELECT id, 250000.00
FROM khach_hang
WHERE ma_khach = 'KH-001';
```

Vì `ma_khach` là duy nhất, truy vấn chọn tối đa một khách. Trong mã ứng dụng cần kiểm tra số hàng đã thêm: nếu mã khách không tồn tại, `INSERT ... SELECT` có thể **không chèn hàng nào** mà không tự báo lỗi khóa ngoại. Nếu yêu cầu phải tạo đơn, ứng dụng phải xử lý tình huống này.

### 3.2. Tham chiếu đến khóa không tồn tại

```sql
-- Ví dụ lỗi có chủ đích: giả sử không có khách id = 999999.
INSERT INTO don_hang (khach_hang_id, tong_tien)
VALUES (999999, 150000.00);
```

Với ràng buộc đang được kiểm tra, PostgreSQL từ chối thao tác vì không có hàng cha khớp. Dữ liệu không được lưu như một đơn hàng có khóa ngoại mồ côi.

Nếu câu lệnh chạy bên trong giao dịch PostgreSQL và gây lỗi, giao dịch sẽ ở trạng thái lỗi cho đến khi `ROLLBACK` hoặc xử lý bằng savepoint; đừng chạy liên tiếp các câu lệnh minh họa lỗi trong cùng một giao dịch mà bỏ qua điều này.

### 3.3. Tham chiếu đến khóa ứng viên khác khóa chính

Một mã khách hàng duy nhất cũng có thể làm đích tham chiếu:

```sql
CREATE TABLE dia_chi_giao_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL,
    dia_chi TEXT NOT NULL,
    CONSTRAINT fk_dia_chi_ma_khach
        FOREIGN KEY (ma_khach)
        REFERENCES khach_hang(ma_khach)
);
```

Điều kiện tồn tại dựa trên `khach_hang.ma_khach`, vốn có `UNIQUE` và `NOT NULL`. Khóa ngoại **không bắt buộc** phải nhắm vào `PRIMARY KEY` nếu hệ quản trị cho phép tham chiếu một khóa duy nhất khác.

Tuy nhiên, mã nghiệp vụ có thể đổi theo thời gian. Chọn khóa chính nội bộ ổn định làm đích thường giúp giảm công việc khi đổi mã, nhất là với nhiều bảng con; quyết định cuối cùng vẫn dựa vào yêu cầu nghiệp vụ.

## 4. DBMS kiểm tra điều gì khi INSERT, UPDATE và DELETE?

Khóa ngoại là ràng buộc **hai chiều tác động**: thay đổi bảng con có thể tạo tham chiếu không hợp lệ, nhưng thay đổi bảng cha cũng có thể khiến những tham chiếu đang hợp lệ trở thành mồ côi.

| Thao tác | Rủi ro | Hành vi khi có FK bắt buộc và chính sách phù hợp |
| --- | --- | --- |
| **INSERT vào bảng con** | Giá trị khóa ngoại không khớp hàng cha. | Từ chối nếu không có hàng cha hợp lệ. |
| **UPDATE khóa ngoại ở bảng con** | Chuyển sang khóa cha không tồn tại. | Kiểm tra giá trị mới, từ chối nếu không hợp lệ. |
| **DELETE hàng con** | Chấm dứt một tham chiếu. | Thường không làm mất tính toàn vẹn tham chiếu; có thể bị ảnh hưởng bởi ràng buộc khác. |
| **INSERT hàng cha** | Tạo đích tham chiếu mới. | Không cần đã có hàng con; không bị FK bảng con bắt buộc cản trở. |
| **UPDATE khóa được tham chiếu ở bảng cha** | Các hàng con giữ giá trị cũ không còn khớp. | Tùy chính sách `ON UPDATE`: chặn hoặc cập nhật/xử lý hàng con. |
| **DELETE hàng cha** | Những hàng con còn lại mất đích tham chiếu. | Tùy chính sách `ON DELETE`: chặn hoặc thực hiện hành động tương ứng trên hàng con. |

### 4.1. Vì sao xóa khách hàng có đơn thường bị từ chối?

Với bảng `don_hang` đã khai báo `ON DELETE RESTRICT`:

```sql
-- PostgreSQL: bị từ chối nếu khách KH-001 đang được đơn hàng tham chiếu.
DELETE FROM khach_hang
WHERE ma_khach = 'KH-001';
```

Nếu cho phép xóa khách nhưng giữ nguyên `don_hang.khach_hang_id`, những đơn đó sẽ trở thành mồ côi, trái với cam kết của khóa ngoại. `RESTRICT` bảo vệ bằng cách từ chối xóa hàng cha đang được tham chiếu.

### 4.2. Sửa thông tin không phải khóa có ảnh hưởng gì?

```sql
UPDATE khach_hang
SET ten = 'Nguyễn Văn An'
WHERE ma_khach = 'KH-001';
```

Đổi `ten` không ảnh hưởng khóa `id` đang được `don_hang` tham chiếu, nên không tạo ra lỗi khóa ngoại này. Chỉ thay đổi các **giá trị khóa liên quan** hoặc xóa hàng cha mới kích hoạt vấn đề tồn tại tham chiếu.

## 5. `ON DELETE`: xử lý hàng con khi xóa hàng cha

SQL cho phép khai báo những **hành động tham chiếu**. Tên và phạm vi hỗ trợ cụ thể tùy DBMS:

| Chính sách | Ý nghĩa khi xóa hàng cha | Tình huống thường cân nhắc |
| --- | --- | --- |
| `NO ACTION` | Yêu cầu trạng thái cuối khi kiểm tra FK không vi phạm; thao tác bị từ chối nếu tham chiếu không được xử lý hợp lệ. | Mặc định phổ biến; ứng dụng quyết định xử lý con trước. |
| `RESTRICT` | Ngăn xóa hàng cha đang được tham chiếu; trong PostgreSQL không thể trì hoãn chính hành động RESTRICT như NO ACTION. | Lưu lịch sử đơn hàng, hóa đơn, giao dịch quan trọng. |
| `CASCADE` | Tự xóa các hàng con tham chiếu khi xóa cha. | Hàng con chỉ có ý nghĩa sống cùng cha, ví dụ mục cấu hình phụ thuộc. |
| `SET NULL` | Đặt cột khóa ngoại của hàng con thành `NULL`. | Cho phép giữ hàng con sau khi bỏ liên kết, nếu nghiệp vụ chấp nhận giá trị thiếu. |
| `SET DEFAULT` | Đặt cột khóa ngoại của hàng con về `DEFAULT`. | Dùng khi có giá trị mặc định hợp lệ về nghiệp vụ **và** vẫn đáp ứng FK. |

**Không có chính sách nào đúng cho mọi quan hệ.** Việc tự động xóa đơn hàng theo khách có thể làm mất lịch sử kế toán; trong khi xóa những mục cấu hình con cùng cấu hình cha lại có thể hoàn toàn hợp lý.

### 5.1. Ví dụ `ON DELETE CASCADE`

Một bảng cấu hình phụ có thể phụ thuộc hoàn toàn vào khách hàng:

```sql
CREATE TABLE tuy_chon_hien_thi (
    khach_hang_id BIGINT PRIMARY KEY
        REFERENCES khach_hang(id) ON DELETE CASCADE,
    giao_dien TEXT NOT NULL DEFAULT 'sang'
);
```

Khi **xóa thành công** khách hàng, bản ghi `tuy_chon_hien_thi` liên quan được xóa theo. Nhưng nếu khách hàng đồng thời đang có đơn hàng với `ON DELETE RESTRICT`, **toàn bộ lệnh xóa khách bị từ chối**; không nên suy rằng bản ghi tùy chọn vẫn bị xóa một phần. Việc kiểm tra và thay đổi trong một câu lệnh diễn ra theo tính nguyên tử của DBMS.

Lạm dụng nhiều tầng `CASCADE` có thể xóa một lượng lớn dữ liệu, vì vậy phải xác định đường lan truyền và số hàng bị ảnh hưởng trước khi dùng trên dữ liệu quan trọng.

### 5.2. Ví dụ `ON DELETE SET NULL`

Giả sử vé hỗ trợ có thể tồn tại khi khách hàng liên quan đã bị xóa:

```sql
CREATE TABLE ve_ho_tro (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT
        REFERENCES khach_hang(id) ON DELETE SET NULL,
    noi_dung TEXT NOT NULL
);
```

Khi xóa khách, `khach_hang_id` có thể được đặt `NULL` để vẫn giữ vé. Cơ chế này hợp lý **chỉ khi** nghiệp vụ cho phép vé không có khách liên kết. Nếu cột `khach_hang_id` là `NOT NULL` thì cố `SET NULL` sẽ dẫn tới vi phạm ràng buộc khi hành động đó cần thực hiện.

### 5.3. `SET DEFAULT` không bảo đảm khóa mặc định tồn tại

```sql
-- Minh họa ý tưởng; phải tồn tại khách có id = 0 nếu dùng mặc định này.
CREATE TABLE lich_su_tuong_tac (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khach_hang_id BIGINT NOT NULL DEFAULT 0,
    noi_dung TEXT NOT NULL,
    FOREIGN KEY (khach_hang_id)
        REFERENCES khach_hang(id) ON DELETE SET DEFAULT
);
```

Nếu `khach_hang.id = 0` **không tồn tại**, việc đổi tham chiếu về `0` vẫn vi phạm FK và lệnh xóa có thể bị từ chối. Bản ghi “khách ẩn danh” dùng làm đích mặc định, nếu thiết kế, phải được quản lý như dữ liệu nghiệp vụ thực sự chứ không xem `DEFAULT` là cách bỏ qua kiểm tra tham chiếu.

## 6. `ON UPDATE`: khi khóa cha thay đổi

Các hành động `NO ACTION`, `RESTRICT`, `CASCADE`, `SET NULL`, `SET DEFAULT` cũng có thể áp dụng cho thay đổi khóa đích, tùy DBMS.

Ví dụ mã khách hàng `ma_khach` là khóa nghiệp vụ có thể sửa:

```sql
CREATE TABLE dat_cho (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_khach VARCHAR(30) NOT NULL,
    ngay_dat DATE NOT NULL,
    FOREIGN KEY (ma_khach)
        REFERENCES khach_hang(ma_khach)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);
```

Nếu đổi mã `'KH-001'` thành `'KH-NEW'` thành công, DBMS sẽ cập nhật những giá trị `dat_cho.ma_khach` đang tham chiếu mã cũ theo `ON UPDATE CASCADE`. Cơ chế này không có nghĩa mọi thay đổi dữ liệu của khách đều làm cập nhật hàng con; nó chỉ liên quan đến **giá trị khóa đích được tham chiếu**.

### 6.1. `NO ACTION` và `RESTRICT` có giống hệt nhau?

Về mục đích thường gặp, cả hai đều ngăn trạng thái tham chiếu không hợp lệ. Tuy nhiên, trong **PostgreSQL**:

- `NO ACTION` là hành vi mặc định nếu không ghi chính sách; việc kiểm tra ràng buộc có thể được **trì hoãn tới cuối giao dịch** nếu khai báo `DEFERRABLE` và chuyển sang deferred.
- `RESTRICT` kiểm tra theo cách **không cho trì hoãn hành động RESTRICT**.

Sự khác nhau quan trọng trong những giao dịch cần tạm thời đi qua trạng thái chưa hợp lệ rồi khôi phục mọi tham chiếu trước thời điểm kiểm tra cuối cùng. Vì vậy không nên xem hai từ khóa là đồng nghĩa hoàn toàn trong mọi hệ quản trị.

## 7. `NULL` và điều kiện “bản ghi cha phải tồn tại”

Trong SQL, `NULL` không phải một khóa định danh bình thường; nó biểu thị giá trị chưa có/không biết/không áp dụng theo ngữ cảnh.

Với **khóa ngoại một cột** ở PostgreSQL:

| Định nghĩa cột con | Giá trị khóa ngoại | Kết quả về phía FK |
| --- | --- | --- |
| `khach_hang_id BIGINT REFERENCES khach_hang(id)` | `10`, có cha `id=10` | Hợp lệ. |
| Như trên | `99`, không có cha `id=99` | Vi phạm FK. |
| Như trên, cho phép NULL | `NULL` | Hợp lệ về phía FK, không cần có cha để khớp. |
| `khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id)` | `NULL` | Vi phạm `NOT NULL`. |

Do đó, khi nghiệp vụ nói “mỗi đơn phải có một khách hàng”, cần phối hợp:

```sql
khach_hang_id BIGINT NOT NULL REFERENCES khach_hang(id)
```

**Chỉ `REFERENCES` không đủ** nếu cột vẫn cho phép `NULL`.

### 7.1. Khóa ngoại ghép và `MATCH SIMPLE`

Giả sử một cửa hàng định danh sản phẩm bằng **mã chi nhánh + mã sản phẩm nội bộ**, và cặp đó là duy nhất:

```sql
CREATE TABLE san_pham_chi_nhanh (
    ma_chi_nhanh VARCHAR(10) NOT NULL,
    ma_san_pham VARCHAR(20) NOT NULL,
    ten TEXT NOT NULL,
    PRIMARY KEY (ma_chi_nhanh, ma_san_pham)
);

CREATE TABLE yeu_cau_bo_sung (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_chi_nhanh VARCHAR(10),
    ma_san_pham VARCHAR(20),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    FOREIGN KEY (ma_chi_nhanh, ma_san_pham)
        REFERENCES san_pham_chi_nhanh(ma_chi_nhanh, ma_san_pham)
        MATCH SIMPLE
);
```

Với `MATCH SIMPLE` (mặc định trong PostgreSQL), **nếu ít nhất một thành phần của khóa ngoại ghép là `NULL` thì hàng đó không bắt buộc khớp hàng cha**.

| `ma_chi_nhanh` | `ma_san_pham` | FK có cần tìm bản ghi cha không? |
| --- | --- | --- |
| `'CN01'` | `'SP01'` | Có, phải tìm đúng cặp `('CN01','SP01')`. |
| `'CN01'` | `NULL` | Không, do có thành phần NULL. |
| `NULL` | `'SP01'` | Không, do có thành phần NULL. |
| `NULL` | `NULL` | Không. |

Đây là lý do cần kiểm soát cẩn thận **khóa ghép có phần thiếu**. Nếu yêu cầu mọi yêu cầu bổ sung phải liên kết sản phẩm cụ thể, hãy thêm `NOT NULL` trên **từng cột** trong khóa ngoại ghép.

### 7.2. `MATCH FULL`: hoặc thiếu cả bộ, hoặc có đủ cả bộ

Với ràng buộc:

```sql
FOREIGN KEY (ma_chi_nhanh, ma_san_pham)
    REFERENCES san_pham_chi_nhanh(ma_chi_nhanh, ma_san_pham)
    MATCH FULL
```

`MATCH FULL` yêu cầu hoặc **tất cả thành phần khóa ngoại đều `NULL`**, hoặc **không thành phần nào `NULL` và cả bộ phải khớp bản ghi cha**. Trường hợp một cột có giá trị còn cột kia là `NULL` bị từ chối.

`MATCH FULL` phù hợp khi có thể **chưa chỉ định liên kết**, nhưng nếu đã chỉ định thì phải đưa đủ bộ khóa. Nó vẫn **không biến liên kết thành bắt buộc**, vì toàn bộ `NULL` có thể hợp lệ; muốn bắt buộc phải dùng `NOT NULL`.

## 8. Khóa ngoại có bảo vệ dữ liệu khi nhiều người thao tác đồng thời?

Giả sử giao dịch A đang tạo đơn tham chiếu khách 10, còn giao dịch B đồng thời xóa khách 10. Nếu mỗi ứng dụng chỉ thực hiện:

```text
SELECT kiểm tra khách 10 có tồn tại
... thời gian trôi qua ...
INSERT đơn hàng của khách 10
```

thì một kết quả kiểm tra ở thời điểm trước **không đủ bảo đảm** khách vẫn tồn tại lúc ghi. Đây là ví dụ về **race condition / time-of-check to time-of-use (TOCTOU)**.

Khi FK đang được thực thi, DBMS điều phối các thao tác liên quan trong giao dịch, dùng cơ chế đồng thời phù hợp để **không cho phép hai giao dịch cam kết một trạng thái tham chiếu vi phạm ràng buộc**. Tùy lịch thực thi, một thao tác có thể chờ, bị từ chối hoặc một giao dịch cần thử lại.

```mermaid
sequenceDiagram
    participant A as Giao dịch A
    participant DB as DBMS
    participant B as Giao dịch B
    A->>DB: INSERT đơn tham chiếu khách 10
    B->>DB: DELETE khách 10
    DB-->>A: Kiểm tra/điều phối FK
    DB-->>B: Kiểm tra/điều phối FK
    Note over A,B: Không được cam kết trạng thái<br/>đơn tồn tại nhưng khách đã mất
```

Khóa ngoại **không thay thế** lựa chọn mức cô lập, xử lý deadlock, retry và các giao dịch nghiệp vụ nhiều bảng. Nó cũng không tự bảo đảm dữ liệu trong một dịch vụ bên ngoài DBMS còn tồn tại.

## 9. Kiểm tra ngay hay trì hoãn tới cuối giao dịch?

Một số DBMS, trong đó có PostgreSQL, cho phép khai báo ràng buộc `DEFERRABLE` để trì hoãn thời điểm kiểm tra đối với các hành vi được hỗ trợ.

Ví dụ hai bảng dữ liệu có thể thay đổi khóa tham chiếu trong một giao dịch; tạm thời một lệnh ở giữa chưa khớp cha, nhưng cuối giao dịch cần trở lại hợp lệ. PostgreSQL cho phép kiểu khai báo sau:

```sql
CREATE TABLE danh_muc (
    ma VARCHAR(20) PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_danh_muc VARCHAR(20) NOT NULL,
    FOREIGN KEY (ma_danh_muc)
        REFERENCES danh_muc(ma)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY IMMEDIATE
);
```

Trong trường hợp cần thiết:

```sql
BEGIN;
SET CONSTRAINTS ALL DEFERRED;

-- Ví dụ minh họa, yêu cầu ở cuối giao dịch vẫn phải có danh mục 'DM-NEW'.
INSERT INTO san_pham (ma_danh_muc) VALUES ('DM-NEW');
INSERT INTO danh_muc (ma, ten) VALUES ('DM-NEW', 'Danh mục mới');

COMMIT;
```

Khi kiểm tra được trì hoãn, trạng thái giữa các câu lệnh có thể tạm thời không hợp lệ, nhưng **`COMMIT` chỉ thành công khi ràng buộc đáp ứng điều kiện ở thời điểm kiểm tra**. Trong ví dụ, nếu không tạo `'DM-NEW'`, giao dịch bị từ chối tại bước kiểm tra cuối.

Đặc điểm này không có nghĩa **mọi** ràng buộc hoặc mọi hành động tham chiếu đều có thể trì hoãn; cú pháp, phạm vi và mặc định giữa các DBMS khác nhau. Việc cho phép hoãn kiểm tra cần có lý do rõ ràng và được kiểm thử.

## 10. Thêm FOREIGN KEY vào bảng đã có dữ liệu

Khi dữ liệu cũ chưa được bảo vệ bằng FK, có thể đã tồn tại các bản ghi mồ côi. Cách kiểm tra phổ biến là **LEFT JOIN** từ bảng con sang bảng cha:

```sql
SELECT d.id, d.khach_hang_id
FROM don_hang AS d
LEFT JOIN khach_hang AS k ON k.id = d.khach_hang_id
WHERE d.khach_hang_id IS NOT NULL
  AND k.id IS NULL;
```

Đây là truy vấn **chẩn đoán**, không thay thế ràng buộc. Nó tìm các hàng có giá trị tham chiếu nhưng không có cha. Khi DBMS đã bảo vệ FK và dữ liệu hợp lệ, truy vấn thường không trả hàng nào, trừ khi có ràng buộc chưa được kiểm tra dữ liệu cũ, dữ liệu bị can thiệp trái quy trình, hoặc các điều kiện triển khai khác.

### 10.1. Quy trình bổ sung ràng buộc

1. Kiểm kê các bảng con, kiểu dữ liệu, khóa đích và quan hệ nghiệp vụ.
2. Tìm những hàng mồ côi, giá trị `NULL` ngoài mong muốn và khóa đích trùng.
3. Chọn cách xử lý dữ liệu cũ: sửa khóa ngoại, khôi phục bản ghi cha, loại bản ghi sai hoặc quyết định cho phép `NULL`, tùy yêu cầu; không “chữa” bằng cách ngẫu nhiên đưa mọi tham chiếu về cùng một ID.
4. Thêm FK và kiểm tra dữ liệu theo cơ chế DBMS.
5. Kiểm thử INSERT/UPDATE/DELETE, luồng ứng dụng, thay đổi khóa và hành động `ON DELETE`.

### 10.2. Ví dụ PostgreSQL: `NOT VALID` và `VALIDATE CONSTRAINT`

Trong PostgreSQL, có thể thêm FK dưới dạng chưa xác thực dữ liệu cũ:

```sql
-- Minh họa cho một bảng giả định chưa có ràng buộc này:
ALTER TABLE don_hang
ADD CONSTRAINT fk_don_hang_khach_hang_moi
FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)
NOT VALID;

-- Sau khi xử lý dữ liệu cũ:
ALTER TABLE don_hang
VALIDATE CONSTRAINT fk_don_hang_khach_hang_moi;
```

**Không chạy nguyên đoạn này trên bảng mẫu ở mục 3 mà không cân nhắc**, vì `don_hang` đã có một FK khác cho cùng quan hệ. Đoạn trên minh họa quy trình trên bảng thực tế **chưa có FK cần bổ sung**.

Trong PostgreSQL, `NOT VALID` giúp bỏ qua bước quét **xác thực dữ liệu đang có** khi thêm ràng buộc, nhưng **các thao tác ghi mới hoặc cập nhật liên quan vẫn phải tuân theo ràng buộc**. Sau khi làm sạch dữ liệu cũ, `VALIDATE CONSTRAINT` kiểm tra và xác nhận trạng thái hợp lệ. Cách này có thể phù hợp trong kế hoạch thay đổi schema trên bảng lớn, nhưng vẫn cần đánh giá khóa và tác động tới vận hành ở phiên bản cụ thể.

### 10.3. Chỉ mục phía khóa ngoại

Ở PostgreSQL, `PRIMARY KEY`/`UNIQUE` của bảng cha thường có chỉ mục cần thiết để tìm bản ghi đích. **Tạo FK không tự tạo chỉ mục cho cột phía con**. Khi xóa hoặc sửa khóa cha, DBMS có thể phải tìm các hàng con đang tham chiếu; nếu bảng con lớn, chỉ mục có thể giúp giảm chi phí.

```sql
-- PostgreSQL: chỉ mục bổ sung, cân nhắc theo truy vấn và tải ghi thực tế.
CREATE INDEX idx_don_hang_khach_hang_id
ON don_hang (khach_hang_id);
```

Chỉ mục tiêu thụ dung lượng và tăng chi phí ghi, vì vậy cần đo workload thực tế và kiểm tra kế hoạch truy vấn; không phải bất kỳ FK nào cũng bắt buộc phải có một chỉ mục riêng.

## 11. Những điều FOREIGN KEY không tự bảo đảm

Khóa ngoại rất hữu ích nhưng phạm vi bảo vệ **cụ thể**:

| Yêu cầu | FK có tự đáp ứng? | Cần làm thêm |
| --- | --- | --- |
| Đơn hàng trỏ tới ID khách hàng có tồn tại. | **Có**, nếu khai báo FK đúng và mọi thành phần cần thiết là `NOT NULL`. | Bảo đảm ràng buộc được bật/kiểm tra phù hợp. |
| Khách hàng phải có ít nhất một đơn. | **Không**. | Quy tắc nghiệp vụ bổ sung nếu thật sự bắt buộc. |
| Đơn hàng chỉ thuộc khách còn **đang hoạt động**. | **Không**; hàng cha có thể tồn tại nhưng `trang_thai='da_khoa'`. | Giao dịch, kiểm tra nghiệp vụ hoặc thiết kế quan hệ/ràng buộc thích hợp. |
| Một khách chỉ có tối đa một đơn. | **Không**. | `UNIQUE` trên cột tham chiếu nếu đúng nhu cầu. |
| Tổng tiền đơn bằng tổng tiền các dòng hàng. | **Không**. | Tính tổng, ràng buộc nghiệp vụ và cơ chế đồng bộ phù hợp. |
| Dữ liệu ở **một DBMS khác** hoặc API ngoài hệ thống luôn còn tồn tại. | **Không**, FK thông thường hoạt động trong phạm vi mà DBMS hỗ trợ. | Thiết kế tích hợp và bảo đảm nhất quán phân tán riêng. |
| Không có vòng tham chiếu giữa các hàng. | **Không**, self-FK vẫn có thể cho phép chu trình tùy thiết kế. | Kiểm tra logic cây/đồ thị bằng quy tắc bổ sung nếu cần. |
| Một hàng cha “xóa mềm” không còn được tham chiếu. | **Không**, hàng có `deleted_at` vẫn tồn tại trong bảng. | Quy tắc nghiệp vụ và thiết kế dữ liệu xóa mềm rõ ràng. |

### 11.1. Xóa mềm không giống xóa hàng

```sql
-- Giả sử khach_hang có cột deleted_at được bổ sung trong một thiết kế khác.
UPDATE khach_hang
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = 10;
```

Lệnh trên chỉ đổi giá trị trạng thái/cột dữ liệu, **không xóa hàng khỏi bảng**. Nếu khóa `id=10` vẫn tồn tại thì các đơn hàng tham chiếu `10` vẫn thỏa FK. Muốn cấm tạo đơn mới cho khách đã xóa mềm cần cơ chế nghiệp vụ phù hợp; FK thông thường chỉ kiểm tra **sự tồn tại của khóa đích**, không tự hiểu ý nghĩa trạng thái xóa mềm.

## 12. Tình huống thiết kế: hệ thống học tập

Một nền tảng học tập có `hoc_vien`, `khoa_hoc` và `dang_ky`. Mỗi đăng ký phải thuộc **một học viên đang tồn tại** và **một khóa học đang tồn tại**.

```sql
-- PostgreSQL: ví dụ độc lập
CREATE TABLE hoc_vien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE khoa_hoc (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten TEXT NOT NULL
);

CREATE TABLE dang_ky (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hoc_vien_id BIGINT NOT NULL,
    khoa_hoc_id BIGINT NOT NULL,
    ngay_dang_ky DATE NOT NULL DEFAULT CURRENT_DATE,
    CONSTRAINT fk_dk_hoc_vien
        FOREIGN KEY (hoc_vien_id) REFERENCES hoc_vien(id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_dk_khoa_hoc
        FOREIGN KEY (khoa_hoc_id) REFERENCES khoa_hoc(id)
        ON DELETE RESTRICT,
    CONSTRAINT uq_dk_hoc_vien_khoa_hoc UNIQUE (hoc_vien_id, khoa_hoc_id)
);
```

Đọc các quy tắc:

1. `NOT NULL` + `FOREIGN KEY` bắt buộc **cả học viên và khóa học phải tồn tại** khi đăng ký được chấp nhận.
2. `ON DELETE RESTRICT` không cho xóa học viên/khóa học nếu còn đăng ký tham chiếu. Điều này giữ dữ liệu học tập không mồ côi; nếu nghiệp vụ cho phép hủy đăng ký và xóa dữ liệu, phải thiết kế quy trình riêng.
3. `UNIQUE (hoc_vien_id, khoa_hoc_id)` ngăn cùng học viên đăng ký **trùng một khóa học** theo giả định mỗi cặp chỉ có một đăng ký. Nếu học viên được học lại nhiều đợt, khóa duy nhất cần bổ sung `dot_hoc` hoặc thay đổi mô hình.
4. `DEFAULT CURRENT_DATE` cấp ngày khi không cung cấp; bản thân nó **không bảo đảm** ngày đúng với lịch đăng ký của khóa học.

Nhiều ràng buộc bổ sung cùng nhau mới bảo vệ được đầy đủ ý nghĩa nghiệp vụ: FK bảo vệ **sự tồn tại của đích tham chiếu**, `UNIQUE` bảo vệ **không trùng bộ khóa đăng ký**, `CHECK` có thể bảo vệ **miền giá trị**, và giao dịch xử lý việc ghi nhiều bảng đồng thời.

## 13. Những nhầm lẫn thường gặp

**“Đã có khóa ngoại nên mọi hàng con chắc chắn có cha.”**  
Chưa đủ nếu cột FK được phép `NULL`. Hãy kiểm tra `NOT NULL` hoặc các quy tắc `MATCH` với khóa ghép.

**“Bảng cha phải có ít nhất một hàng con.”**  
Không. Ràng buộc FK có hướng từ con sang cha; một khách có thể chưa đặt đơn nào.

**“Bảng con không được có hai hàng cùng khóa ngoại.”**  
Không. Nhiều đơn có thể thuộc cùng một khách. Cần `UNIQUE` riêng nếu muốn một–một.

**“Xóa cha thì luôn xóa các hàng con.”**  
Không. Tùy `ON DELETE`: chặn, cascade, đặt NULL hoặc mặc định.

**“`NO ACTION` và `RESTRICT` giống nhau trong mọi DBMS.”**  
Không. Với PostgreSQL, `NO ACTION` có thể được trì hoãn khi FK khai báo deferrable; `RESTRICT` không trì hoãn hành động theo cách đó.

**“Có index phía con thì đã bảo đảm tồn tại cha.”**  
Không. Chỉ mục thường giúp truy vấn và kiểm tra nhanh hơn; **chỉ FK** mới khai báo ràng buộc tồn tại tham chiếu tương ứng.

**“`ON DELETE SET DEFAULT` chắc chắn giải quyết được xóa cha.”**  
Không. Giá trị mặc định được gán vẫn phải hợp lệ với FK và những ràng buộc khác.

**“FK sẽ cấm tham chiếu khách hàng đã khóa tài khoản/xóa mềm.”**  
Không. FK thông thường chỉ kiểm tra khóa đích có tồn tại, không kiểm tra quy tắc trạng thái hoạt động.

## 14. Tự kiểm tra

**Câu 1.** Một đơn hàng có `khach_hang_id=50` nhưng bảng `khach_hang` không có `id=50`. Nếu cột đơn hàng là `NOT NULL REFERENCES khach_hang(id)`, điều gì xảy ra khi chèn?

*Đáp án định hướng:* DBMS từ chối vì giá trị tham chiếu không có hàng cha hợp lệ.

**Câu 2.** Nếu khai báo `khach_hang_id BIGINT REFERENCES khach_hang(id)` mà không có `NOT NULL`, có thể chèn `NULL` không?

*Đáp án định hướng:* Có thể theo FK một cột thông thường, nếu không bị ràng buộc khác cấm. `NULL` không phải khóa cần tìm trong bảng cha.

**Câu 3.** Bảng `don_hang` có `ON DELETE CASCADE`. Xóa một khách có 100 đơn thành công thì số đơn đó ra sao?

*Đáp án định hướng:* Các hàng con tham chiếu khách bị xóa theo. Cần kiểm tra còn ràng buộc nào khác cản trở toàn bộ thao tác và cân nhắc giữ lịch sử nghiệp vụ.

**Câu 4.** Vì sao `ON DELETE SET NULL` không phù hợp nếu cột khóa ngoại được khai báo `NOT NULL`?

*Đáp án định hướng:* Hành động muốn ghi `NULL` sẽ vi phạm `NOT NULL` khi được kích hoạt, khiến thao tác thất bại.

**Câu 5.** Với khóa ngoại ghép `(ma_chi_nhanh, ma_san_pham)` dùng `MATCH SIMPLE`, bộ `('CN01', NULL)` có bắt buộc tìm hàng cha không? Thay `MATCH FULL` thì sao?

*Đáp án định hướng:* `MATCH SIMPLE` cho phép bỏ kiểm tra khớp cha nếu có thành phần `NULL`. `MATCH FULL` từ chối bộ thiếu một phần, chỉ cho phép tất cả `NULL` hoặc đầy đủ các thành phần khớp cha.

**Câu 6.** Khóa ngoại bảo đảm khách hàng tồn tại. Có thể dùng riêng nó để bảo đảm khách chưa bị đánh dấu `deleted_at` không?

*Đáp án định hướng:* Không. Hàng cha xóa mềm vẫn tồn tại; cần quy tắc nghiệp vụ hoặc thiết kế kiểm tra trạng thái riêng.

**Câu 7.** Tại sao truy vấn `SELECT` kiểm tra khách tồn tại trước khi `INSERT` đơn hàng không thay thế hoàn toàn FK khi có nhiều giao dịch đồng thời?

*Đáp án định hướng:* Dữ liệu có thể thay đổi giữa hai lệnh kiểm tra và chèn. DBMS thực thi FK trong quá trình cập nhật/giao dịch để bảo vệ tính toàn vẹn tham chiếu.

## Tổng kết

**FOREIGN KEY** bảo vệ **sự tồn tại của hàng được tham chiếu**: mỗi giá trị khóa ngoại cần khớp khóa hợp lệ của một hàng cha, trừ trường hợp `NULL` được phép theo định nghĩa ràng buộc. Khóa ngoại còn quy định cách DBMS xử lý khi **sửa khóa hoặc xóa hàng cha** thông qua `ON UPDATE` và `ON DELETE`.

Để thiết kế ràng buộc đúng, phải xác định **liên kết có bắt buộc hay không**, **khóa đích có duy nhất không**, **có cho phép `NULL` không**, **xóa/sửa cha phải dẫn tới hành động nào**, và **giao dịch đồng thời sẽ giữ tính nhất quán ra sao**. Khóa ngoại là nền tảng vững chắc của mô hình quan hệ, nhưng vẫn cần phối hợp `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, giao dịch và logic nghiệp vụ để vận hành kho dữ liệu an toàn.
