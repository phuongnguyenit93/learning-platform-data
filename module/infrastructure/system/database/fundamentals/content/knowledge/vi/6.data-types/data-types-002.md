# Số nguyên: phạm vi biểu diễn và nguy cơ tràn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **số nguyên** trong cơ sở dữ liệu, khái niệm **số bit**, **có dấu/không dấu** và cách tính giới hạn biểu diễn.
2. Nhận biết phạm vi của các kiểu số nguyên 8, 16, 32, 64 bit và phân biệt tên kiểu giữa những hệ quản trị cơ sở dữ liệu (DBMS).
3. Phân biệt **tràn khi lưu dữ liệu** với **tràn khi tính toán**, kể cả trường hợp kết quả toán học đúng nhưng vượt phạm vi kiểu đang dùng.
4. Áp dụng ép kiểu đúng thời điểm, ràng buộc toàn vẹn, lựa chọn kiểu và kiểm tra giá trị biên để phòng ngừa sự cố.
5. Đánh giá ảnh hưởng của kiểu số nguyên đến khóa chính, bộ đếm, ứng dụng và kế hoạch vận hành kho dữ liệu.

Trong module `DATABASE_FUNDAMENTALS`, số nguyên là một phần nền tảng của chương **Kiểu dữ liệu**. Chọn kiểu đúng liên quan trực tiếp đến cấu trúc bảng, khóa, ràng buộc `CHECK`, SQL, hiệu năng và khả năng mở rộng của một hệ thống dữ liệu.

## 1. Số nguyên là gì và vì sao có giới hạn?

**Số nguyên (integer)** là giá trị không có phần thập phân: `-10`, `0`, `25`, `1000000`... Trong cơ sở dữ liệu quan hệ, kiểu số nguyên thường dùng cho:

- **Định danh**: mã khách hàng, mã đơn hàng, khóa chính, khóa ngoại.
- **Số lượng**: tồn kho, số lượt truy cập, số ghế, tổng bản ghi đã xử lý.
- **Giá trị đếm được**: phiên bản dữ liệu, thứ tự, trạng thái được mã hóa bằng số.
- **Giá trị thời gian mã hóa**: Unix timestamp dạng số giây/mili giây, nếu thiết kế thực sự cần (thường nên ưu tiên kiểu thời gian chuyên dụng).

Về mặt toán học, tập số nguyên không bị giới hạn trên hay dưới. Nhưng một kiểu số nguyên lưu trữ trên **một số bit hữu hạn** chỉ biểu diễn được hữu hạn giá trị. Ví dụ, kiểu `INTEGER` 32 bit **có dấu** phổ biến không thể chứa mọi số nguyên, dù các giá trị đều “không có phần thập phân”.

Ví dụ hệ thống bán hàng có mã đơn tự tăng:

```text
1, 2, 3, ..., 2147483646, 2147483647, ?
```

Nếu cột ID dùng số nguyên 32 bit có dấu, giá trị tiếp theo `2147483648` vượt giới hạn. Ứng dụng có thể vẫn đang hoạt động, nhưng lệnh tạo đơn tiếp theo sẽ gặp lỗi khi DBMS không thể lưu giá trị. Đây là rủi ro **vòng đời dữ liệu**, không chỉ là vấn đề trong một phép toán riêng lẻ.

## 2. Bit, dấu và công thức tính phạm vi

**Bit** chỉ nhận một trong hai giá trị `0` hoặc `1`. Với `n` bit, có tổng cộng:

\[
2^n
\]

tổ hợp bit khác nhau.

### 2.1. Kiểu không dấu (unsigned)

Nếu tất cả tổ hợp được dùng để biểu diễn số không âm, miền giá trị là:

\[
0 \le x \le 2^n-1
\]

Ví dụ, 8 bit không dấu có `2^8 = 256` giá trị, từ `0` đến `255`.

### 2.2. Kiểu có dấu (signed)

Các hệ thống hiện đại thường biểu diễn số nguyên có dấu bằng **bù hai (two's complement)**. Với `n` bit, miền giá trị là:

\[
-2^{n-1} \le x \le 2^{n-1}-1
\]

Ví dụ, 8 bit có dấu có phạm vi từ `-128` đến `127`. Số dương lớn nhất là `127`, **không phải `128`**, vì miền số âm có thêm một giá trị.

| Số bit | Có dấu: nhỏ nhất | Có dấu: lớn nhất | Không dấu: nhỏ nhất | Không dấu: lớn nhất |
| ---: | ---: | ---: | ---: | ---: |
| 8 | -128 | 127 | 0 | 255 |
| 16 | -32.768 | 32.767 | 0 | 65.535 |
| 32 | -2.147.483.648 | 2.147.483.647 | 0 | 4.294.967.295 |
| 64 | -9.223.372.036.854.775.808 | 9.223.372.036.854.775.807 | 0 | 18.446.744.073.709.551.615 |

**Lưu ý cách đọc bảng:** Dấu chấm trong các số ở đây dùng để **phân nhóm hàng nghìn**, không phải dấu thập phân. Cột “không dấu” mô tả giới hạn lý thuyết của số nguyên không dấu với số bit tương ứng; **không phải DBMS nào cũng có kiểu `UNSIGNED` cho mọi độ rộng**.

Ví dụ với 8 bit:

```text
Không dấu:
  00000000 =   0
  01111111 = 127
  11111111 = 255

Có dấu, bù hai:
  00000000 =    0
  01111111 =  127
  10000000 = -128
  11111111 =   -1
```

Hai chuỗi bit có thể được diễn giải thành những giá trị khác nhau tùy cách mã hóa. Đây là lý do phải biết **kiểu dữ liệu của cột hoặc biểu thức**, chứ không chỉ nhìn dãy chữ số người dùng nhập.

### 2.3. Vùng giá trị không thay đổi chỉ vì dữ liệu “có vẻ nhỏ”

Giả sử cột có kiểu 16 bit có dấu. Hôm nay `so_luong` chỉ từ `0` đến `500`, nhưng số lần cộng dồn có thể làm nó tăng đến `40.000`. Giá trị `40.000` là số nguyên hợp lệ về mặt toán học, song **không thể lưu trong kiểu có dấu 16 bit**.

Ngược lại, dùng kiểu quá rộng cho mọi cột cũng có chi phí: lưu trữ, chỉ mục, bộ nhớ và lưu lượng trao đổi dữ liệu có thể tăng. Lựa chọn phải xét **phạm vi nghiệp vụ** và **tăng trưởng tương lai**.

## 3. Tên kiểu số nguyên trong các DBMS

Cách đặt tên, phạm vi và việc hỗ trợ không dấu phụ thuộc hệ quản trị. Không nên mặc định một tên kiểu SQL có cùng tính chất trên mọi sản phẩm.

| Hệ quản trị | Một số kiểu phổ biến | Điểm cần nhớ |
| --- | --- | --- |
| **PostgreSQL** | `SMALLINT` (16 bit), `INTEGER`/`INT` (32 bit), `BIGINT` (64 bit). | Các kiểu này là **có dấu**; không có biến thể `UNSIGNED` nguyên thủy tương ứng. |
| **MySQL** | `TINYINT` (8 bit), `SMALLINT` (16), `MEDIUMINT` (24), `INT` (32), `BIGINT` (64). | Có hỗ trợ `UNSIGNED` cho các kiểu số nguyên. |
| **SQL Server** | `TINYINT` (0–255), `SMALLINT` (16 bit có dấu), `INT` (32 bit có dấu), `BIGINT` (64 bit có dấu). | `TINYINT` của SQL Server là **không dấu**, khác tên tương tự ở một số DBMS khác. |
| **SQLite** | `INTEGER` cùng cơ chế kiểu động/affinity của SQLite. | Giá trị integer lưu được đến **64 bit có dấu**; cách dùng bộ nhớ đĩa có thể linh hoạt theo độ lớn giá trị. |

Với PostgreSQL, cách nhìn thông dụng là:

| Kiểu | Kích thước phần giá trị | Phạm vi |
| --- | ---: | --- |
| `SMALLINT` | 2 byte | -32.768 đến 32.767 |
| `INTEGER` | 4 byte | -2.147.483.648 đến 2.147.483.647 |
| `BIGINT` | 8 byte | -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 |

Kích thước trên nói về **phần biểu diễn kiểu dữ liệu** trong PostgreSQL; tổng dung lượng một hàng còn phụ thuộc metadata, căn chỉnh, `NULL`, bố cục bảng, chỉ mục và các thành phần khác.

> **Ghi nhớ:** PostgreSQL không cung cấp `INTEGER UNSIGNED` như MySQL. Nếu chỉ muốn cấm số âm trong PostgreSQL, có thể dùng `CHECK (gia_tri >= 0)`; ràng buộc này **không tăng** giới hạn dương của `INTEGER` từ `2.147.483.647` lên `4.294.967.295`.

## 4. Tràn số nguyên (integer overflow) là gì?

**Tràn số nguyên** xảy ra khi một giá trị hoặc kết quả phép tính vượt khỏi miền biểu diễn của kiểu đang dùng.

Với số nguyên 32 bit có dấu:

\[
2\,147\,483\,647 + 1 = 2\,147\,483\,648
\]

Vế phải là số nguyên toán học hợp lệ, nhưng lớn hơn giá trị lớn nhất kiểu 32 bit có dấu. Tương tự:

\[
-2\,147\,483\,648 - 1 = -2\,147\,483\,649
\]

vượt giới hạn dưới.

Có thể hình dung:

```text
INT32 có dấu:
  -2,147,483,648  ...  -1, 0, 1  ...  2,147,483,647
        ^                                  ^
      giới hạn dưới                    giới hạn trên

  2,147,483,647 + 1 = 2,147,483,648  -> ngoài phạm vi
  -2,147,483,648 - 1 = -2,147,483,649 -> ngoài phạm vi
```

Hệ thống phần mềm có nhiều cách xử lý việc vượt giới hạn: **báo lỗi**, **cảnh báo và chuyển đổi theo chính sách**, hoặc **quay vòng bit (wraparound)** trong một số ngôn ngữ/môi trường. **Không được giả định SQL sẽ tự động quay vòng về số âm**. Kết quả cụ thể phụ thuộc DBMS, kiểu dữ liệu, phiên bản và chế độ vận hành.

### 4.1. Tràn khi gán/ghi giá trị vào cột

Một cột `SMALLINT` có dấu không thể chứa `32768`:

```sql
-- Ví dụ PostgreSQL
CREATE TABLE thong_ke (
    ma_thong_ke BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_thiet_bi SMALLINT NOT NULL CHECK (so_thiet_bi >= 0),
    tong_su_kien BIGINT NOT NULL CHECK (tong_su_kien >= 0)
);

-- Hợp lệ về phạm vi kiểu và ràng buộc:
INSERT INTO thong_ke (so_thiet_bi, tong_su_kien)
VALUES (30000, 1000000);

-- Thất bại: 32768 vượt giới hạn SMALLINT có dấu.
-- Chạy riêng câu lệnh này để quan sát lỗi:
INSERT INTO thong_ke (so_thiet_bi, tong_su_kien)
VALUES (32768, 1000000);
```

Ở ví dụ này có **hai tầng kiểm soát**: `SMALLINT` giới hạn khoảng biểu diễn, còn `CHECK (so_thiet_bi >= 0)` áp dụng điều kiện nghiệp vụ không âm. Một giá trị như `-1` nằm trong phạm vi `SMALLINT` nhưng vẫn bị từ chối vì vi phạm `CHECK`.

### 4.2. Tràn khi tính toán, dù cột đích đủ rộng

Đây là bẫy khó thấy hơn. Giả sử phép nhân diễn ra bằng `INTEGER` 32 bit:

```sql
-- PostgreSQL: lỗi vì kết quả 2.500.000.000 vượt INTEGER.
SELECT 50000::integer * 50000::integer;

-- An toàn cho phép tính cụ thể này: mở rộng kiểu trước khi nhân.
SELECT 50000::bigint * 50000::bigint;
-- Kết quả: 2500000000
```

Một cột nhận kết quả kiểu `BIGINT` không nhất thiết cứu được biểu thức nếu **phép toán trung gian đã tràn ở kiểu hẹp**. Điều quan trọng là kiểu của **toán hạng và biểu thức tại thời điểm tính toán**.

Ví dụ dễ nhớ khác:

```sql
-- PostgreSQL: phép cộng INTEGER tràn trước khi CAST ngoài cùng.
SELECT (2147483647::integer + 1::integer)::bigint;

-- PostgreSQL: mở rộng trước rồi mới cộng.
SELECT 2147483647::bigint + 1::bigint;
-- Kết quả: 2147483648
```

Trong các ví dụ PostgreSQL này, `::integer` và `::bigint` là cú pháp ép kiểu. Cú pháp SQL chuẩn tương đương trong nhiều trường hợp là `CAST(gia_tri AS BIGINT)`. Quy tắc chung: **ép kiểu trước phép toán có nguy cơ tràn**, không phải sau khi phép toán đã diễn ra.

### 4.3. Tràn khi cộng dồn hoặc nhân với đơn giá

Giả sử có 100.000 đơn, mỗi đơn gồm 50.000 đơn vị hàng; tổng số đơn vị là:

\[
100\,000 \times 50\,000 = 5\,000\,000\,000
\]

Kết quả vượt giới hạn `INTEGER` 32 bit. Những biến như `tong_so_luong`, `luot_xem`, `tong_su_kien` có thể cần `BIGINT` ngay cả khi **giá trị từng dòng** chỉ cần `SMALLINT` hoặc `INTEGER`.

Với PostgreSQL, kiểu trả về của hàm tổng hợp cũng cần được hiểu đúng:

- `SUM(smallint)` và `SUM(integer)` trả về `bigint`.
- `SUM(bigint)` trả về `numeric`.
- `COUNT(*)` trả về `bigint`.

Đây là đặc tính **PostgreSQL**, không phải cam kết mọi DBMS trả về cùng kiểu. Ngoài ra, một truy vấn tính toán trước khi gọi `SUM` vẫn có thể tràn ở từng dòng:

```sql
-- Rủi ro: phép nhân INTEGER có thể tràn trước khi SUM cộng các kết quả.
SELECT SUM(so_luong * don_gia_nguyen)
FROM chi_tiet_don;

-- Trong PostgreSQL, nếu các cột là INTEGER, có thể mở rộng trước phép nhân:
SELECT SUM(so_luong::bigint * don_gia_nguyen::bigint)
FROM chi_tiet_don;
```

Đây là **minh họa mẫu truy vấn** với bảng `chi_tiet_don` giả định. Cách mở rộng lên `BIGINT` chỉ an toàn khi **từng tích** cũng nằm trong phạm vi `BIGINT`. Khi tổng hoặc tích có thể vượt 64 bit, cần tính bằng kiểu số chính xác rộng hơn như `NUMERIC` trong PostgreSQL.

> Nếu `don_gia` là tiền có phần lẻ, đừng tùy tiện chuyển qua kiểu số thực dấu phẩy động để “giải quyết tràn”. Hãy chọn kiểu chính xác như `NUMERIC(p, s)`/`DECIMAL(p, s)` hoặc quy ước đơn vị nhỏ nhất với phạm vi đủ rộng, đồng thời tính đến quy tắc làm tròn của nghiệp vụ.

## 5. `BIGINT` cũng có giới hạn

`BIGINT` có dấu 64 bit có giá trị lớn nhất `9.223.372.036.854.775.807`. Số này rất lớn nhưng **không phải vô hạn**.

```sql
-- PostgreSQL: phép cộng BIGINT vượt giới hạn.
SELECT 9223372036854775807::bigint + 1::bigint;

-- PostgreSQL: mở rộng hai toán hạng lên NUMERIC trước khi cộng.
SELECT 9223372036854775807::numeric + 1::numeric;
-- Kết quả: 9223372036854775808
```

PostgreSQL có kiểu `NUMERIC` hỗ trợ số thập phân **chính xác** với độ chính xác có thể cấu hình hoặc không khai báo cụ thể; tuy nhiên vẫn có các giới hạn triển khai và chi phí tính toán/lưu trữ. Không nên gọi `NUMERIC` là “số nguyên vô hạn” trong mọi trường hợp.

Trường hợp chỉ có số nguyên không âm nhưng vượt 64 bit có dấu, **MySQL `BIGINT UNSIGNED`** có dải rộng hơn theo phía dương. Tuy nhiên, chọn kiểu không dấu chỉ phù hợp khi hệ quản trị hỗ trợ và nghiệp vụ thực sự không cần số âm. Không thể chuyển đơn giản một schema PostgreSQL sang kiểu `UNSIGNED` vì PostgreSQL không có kiểu nguyên thủy tương ứng.

## 6. Tràn số xuất hiện trong các tình huống nào?

| Tình huống | Nguy cơ | Cách xử lý thiết kế |
| --- | --- | --- |
| **ID tự tăng** kiểu `INTEGER` | Vượt giá trị tối đa sau nhiều lần cấp ID. | Ước lượng lượng ID phát sinh; cân nhắc `BIGINT` và giám sát sequence. |
| **Bộ đếm sự kiện** | Cộng dồn vượt 32 bit hoặc 64 bit. | Chọn kiểu theo tốc độ tăng và thời gian lưu dữ liệu. |
| **Số lượng × hệ số/đơn giá** | Tích trung gian tràn dù kết quả lưu ở cột rộng. | Mở rộng toán hạng trước phép nhân; kiểm soát quy mô kết quả. |
| **Tổng hợp hàng triệu bản ghi** | Tổng vượt kiểu của từng hàng; biểu thức trước `SUM` tràn. | Kiểm tra kiểu trả về `SUM`/`COUNT` và các toán hạng trung gian. |
| **Timestamp Unix số mili giây** | Giá trị hiện đại vượt 32 bit. | Ưu tiên kiểu thời gian của DBMS, hoặc `BIGINT` nếu cần lưu thời gian dưới dạng số. |
| **Nhập liệu / ETL** | Dữ liệu nguồn nằm ngoài miền kiểu đích. | Kiểm tra phạm vi trước chuyển kiểu; log và xử lý bản ghi không hợp lệ. |
| **Chuyển giữa DBMS và ứng dụng** | Giá trị nguyên lớn bị làm tròn/đổi kiểu trong driver hoặc JSON. | Kiểm tra kiểu ánh xạ xuyên suốt và truyền giá trị lớn bằng cách không mất độ chính xác. |

### 6.1. Ước lượng tuổi thọ một khóa `INTEGER`

Giả sử ID tăng từ `1` và tăng trung bình **1.000 ID mỗi giây**:

\[
\frac{2\,147\,483\,647\ \text{ID}}{1\,000\ \text{ID/giây}}
\approx 2\,147\,484\ \text{giây}
\approx 24{,}9\ \text{ngày}
\]

Trong kịch bản giả định này, kho ID 32 bit có dấu có thể cạn sau **khoảng 25 ngày**. Đó là phép tính minh họa từ mức cấp ID không đổi; thực tế phụ thuộc giá trị khởi đầu, số ID đã cấp, tốc độ tăng và cơ chế sinh khóa.

**Quan trọng:** Sequence/identity có thể tạo ra **khoảng trống** vì rollback, cache hoặc các nguyên nhân khác. Không thể chỉ nhìn `COUNT(*)` và kết luận còn bao nhiêu ID chưa dùng; cần kiểm tra **giá trị cấp ID/sequence thực tế**.

### 6.2. Rủi ro từ ứng dụng và giao thức

Cột `BIGINT` trong DBMS vẫn có thể bị sai khi đưa sang ứng dụng nếu ngôn ngữ hoặc định dạng trung gian không biểu diễn chính xác giá trị.

Ví dụ **JavaScript `Number`** chỉ biểu diễn chính xác mọi số nguyên trong khoảng:

\[
-(2^{53}-1) \le x \le 2^{53}-1
\]

Giới hạn dương chính xác là `9.007.199.254.740.991`, **nhỏ hơn nhiều** so với `BIGINT` có dấu 64 bit. Giá trị `9.007.199.254.740.993` nằm trong `BIGINT` của PostgreSQL nhưng không thể biểu diễn chính xác bằng JavaScript `Number` thông thường.

```javascript
// Minh họa trong JavaScript
const id = 9007199254740993n; // BigInt: chính xác
const saiSo = Number(id);      // 9007199254740992: mất độ chính xác

console.log(id.toString());    // "9007199254740993"
console.log(saiSo);           // 9007199254740992
```

Với JSON, `BigInt` không được `JSON.stringify` trực tiếp theo cách mặc định; một phương án là truyền ID lớn dưới dạng **chuỗi thập phân** và parse bằng cơ chế hỗ trợ số nguyên đủ rộng ở phía nhận. Cần thống nhất hợp đồng API, driver và ORM; không chỉ đổi kiểu cột trong cơ sở dữ liệu.

## 7. Thiết kế bảng và thao tác SQL an toàn

### 7.1. Chọn kiểu phù hợp với ngữ nghĩa

Giả sử hệ thống ghi nhận số thiết bị và sự kiện:

```sql
-- PostgreSQL
CREATE TABLE thong_ke_ngay (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ngay DATE NOT NULL,
    so_thiet_bi INTEGER NOT NULL CHECK (so_thiet_bi >= 0),
    tong_su_kien BIGINT NOT NULL CHECK (tong_su_kien >= 0),
    UNIQUE (ngay)
);
```

Ở đây:

- `id` được chọn là `BIGINT` vì định danh có thể tiếp tục tăng theo tuổi thọ hệ thống.
- `so_thiet_bi` dùng `INTEGER` nếu miền dự kiến không vượt 2,1 tỷ; nếu giới hạn nghiệp vụ hẹp hơn, thêm `CHECK` phù hợp.
- `tong_su_kien` dùng `BIGINT` do giá trị tổng hợp có thể lớn hơn số lượng thiết bị.
- `CHECK (gia_tri >= 0)` kiểm tra tính không âm, **không mở rộng** miền kiểu.
- `NOT NULL` đặt riêng để cấm giá trị vắng mặt; chỉ `CHECK` có thể không chặn `NULL` vì logic ba giá trị của SQL.

Ngược lại, nếu một cột dùng để lưu mã bưu chính hoặc số điện thoại, chọn kiểu số nguyên có thể không phù hợp: giá trị đó có thể có số 0 đầu, dấu `+`, độ dài và quy tắc trình bày riêng, và thường không dùng để làm phép cộng trừ. **Mọi chuỗi gồm chữ số không nhất thiết là số nguyên theo nghĩa dữ liệu.**

### 7.2. Kiểm tra ranh giới và xử lý lỗi

Ví dụ PostgreSQL, chạy các câu lệnh kiểm tra **độc lập**:

```sql
-- Sát biên hợp lệ của SMALLINT:
SELECT 32767::smallint;
SELECT (-32768)::smallint;

-- Vượt biên: sẽ báo lỗi khi ép sang SMALLINT:
SELECT 32768::smallint;

-- Vượt biên khi cộng INTEGER: sẽ báo lỗi:
SELECT 2147483647::integer + 1::integer;

-- Có chủ đích nâng kiểu trước khi cộng:
SELECT 2147483647::bigint + 1::bigint;
```

Nếu chạy trong một giao dịch PostgreSQL, một lỗi SQL sẽ khiến giao dịch bị đánh dấu thất bại cho đến khi `ROLLBACK` hoặc xử lý bằng savepoint. Vì thế nên thử từng câu hoặc cô lập các kiểm thử lỗi.

### 7.3. Đảm bảo kiểu trung gian đủ rộng

Một số câu lệnh an toàn hơn nhờ nâng kiểu sớm:

```sql
-- PostgreSQL: tránh tràn INTEGER ở phép nhân:
SELECT CAST(50000 AS BIGINT) * CAST(50000 AS BIGINT);

-- Khi bản thân tích có nguy cơ vượt BIGINT, dùng NUMERIC:
SELECT CAST(9223372036854775807 AS NUMERIC) * 2;
```

Tuy nhiên, một biểu thức có nhiều bước, nhiều cột và nhiều quy tắc làm tròn không thể được sửa chỉ bằng một `CAST` ngẫu nhiên. Cần xác định **giới hạn lớn nhất của từng toán hạng**, **kiểu trung gian**, **kiểu kết quả** và **cách ứng dụng xử lý kết quả**.

## 8. Chiến lược phòng ngừa tràn từ thiết kế đến vận hành

### Bước 1. Xác định miền nghiệp vụ và chiều tăng trưởng

Với mỗi cột số nguyên, trả lời:

- Giá trị nhỏ nhất, lớn nhất hiện tại và dự kiến là gì?
- Có cần số âm không? Ví dụ `thay_doi_ton_kho` cần số âm, còn `ton_kho_hien_tai` thường không.
- Giá trị là **mức hiện tại**, **mã định danh** hay **bộ đếm tăng mãi**?
- Tần suất ghi, thời gian lưu dữ liệu và tốc độ tăng trong vài năm ra sao?

Một cột `so_luong_mua` có thể chỉ cần miền `1..10000`, nhưng `tong_so_luong_da_ban` có thể lên đến hàng tỷ. Không nên chọn cùng kiểu chỉ vì tên cột đều liên quan “số lượng”.

### Bước 2. Chọn kiểu và ràng buộc tương ứng

Chọn kiểu dựa trên **biên lớn nhất có căn cứ**, cộng biên dự phòng thích hợp. Áp dụng `NOT NULL`, `CHECK`, `PRIMARY KEY` và các ràng buộc khác để bảo vệ dữ liệu. Nếu giá trị vượt dải 64 bit, cân nhắc `NUMERIC` hoặc giải pháp lưu dữ liệu chuyên biệt phù hợp nhu cầu.

### Bước 3. Kiểm tra biểu thức và truy vấn tổng hợp

Rà soát phép cộng, nhân, chuyển đổi đơn vị, tích lũy, `SUM`, `COUNT` và các phép tính ở ứng dụng. Đừng cho rằng kiểu kết quả hoặc kiểu cột đích đủ rộng đồng nghĩa mọi phép toán trung gian đều an toàn.

### Bước 4. Kiểm tra điểm giao tiếp giữa các hệ thống

Xác minh mapping của driver, ORM, hệ thống ETL, API JSON và ngôn ngữ lập trình. Một giá trị chính xác trong `BIGINT` có thể bị chuyển thành số thực hoặc số nguyên hẹp hơn khi ra khỏi DBMS.

### Bước 5. Kiểm thử biên, giám sát và lên kế hoạch thay đổi

Thử các giá trị **min**, **max**, **min − 1**, **max + 1**, các phép cộng/nhân tạo kết quả vượt giới hạn và giá trị lớn đi qua API. Đặt giám sát cho bộ đếm, sequence và tỷ lệ sử dụng phạm vi ID.

Khi cần nâng `INTEGER` lên `BIGINT` trong hệ thống đã vận hành, phải xem xét khóa ngoại, chỉ mục, giá trị sequence, ứng dụng, API, thời gian khóa bảng và khả năng DBMS cần tái cấu trúc dữ liệu. Với bảng rất lớn, thay đổi kiểu có thể cần kế hoạch di trú và triển khai từng bước để giảm gián đoạn.

## 9. Những hiểu lầm thường gặp

| Nhận định | Vì sao chưa đúng? |
| --- | --- |
| “Số nguyên thì muốn lớn bao nhiêu cũng lưu được.” | Kiểu số nguyên hữu hạn bit có giới hạn biểu diễn. |
| “`BIGINT` đủ lớn nên không bao giờ tràn.” | 64 bit có dấu vẫn có giới hạn khoảng ±9,22 × 10¹⁸. |
| “Cột đích `BIGINT` thì phép nhân `INTEGER` không tràn.” | Phép nhân có thể xảy ra bằng `INTEGER` **trước khi** gán sang cột đích. |
| “`CHECK (x >= 0)` biến `INTEGER` thành 32 bit không dấu.” | `CHECK` chỉ thu hẹp giá trị hợp lệ, không tăng giới hạn lưu trữ. |
| “Chỉ cần xem `COUNT(*)` để biết sequence còn bao nhiêu ID.” | Sequence có thể tạo khoảng trống; phải xem mức đã cấp và cấu hình sequence. |
| “DBMS chứa được `BIGINT` thì API JavaScript luôn nhận đúng.” | `Number` có giới hạn chính xác 53 bit đối với số nguyên; có thể mất chữ số khi chuyển đổi. |
| “Dùng `FLOAT`/`DOUBLE` sẽ tránh mọi vấn đề.” | Số thực dấu phẩy động có vấn đề độ chính xác; tiền tệ và ID thường cần số nguyên hoặc số thập phân chính xác. |

## 10. Tự kiểm tra

**Câu 1.** Phạm vi của số nguyên 16 bit có dấu là gì? Số `40.000` có lưu được không?

*Gợi ý:* Từ `-32.768` đến `32.767`. `40.000` vượt giới hạn trên, dù bản thân nó là số nguyên hợp lệ về mặt toán học.

**Câu 2.** Vì sao giá trị tối đa của kiểu 8 bit không dấu là `255`, còn 8 bit có dấu là `127`?

*Gợi ý:* Cả hai có `256` tổ hợp bit. Kiểu không dấu dùng chúng cho `0..255`; kiểu có dấu bù hai phân bố cho `-128..127`.

**Câu 3.** Trong PostgreSQL, câu lệnh `SELECT (2147483647::integer + 1::integer)::bigint` có an toàn không? Sửa thế nào?

*Gợi ý:* Không; phép cộng tràn trước khi ép kiểu bên ngoài. Ép ít nhất một toán hạng sang `BIGINT` trước phép cộng, ví dụ `2147483647::bigint + 1::bigint`.

**Câu 4.** Một cột `SMALLINT CHECK (gia_tri >= 0)` có thể chứa `40000` không? Có thể chứa `NULL` không nếu không có `NOT NULL`?

*Gợi ý:* `40000` không thể lưu vì vượt kiểu 16 bit có dấu. `NULL` có thể được phép nếu không có ràng buộc cấm riêng, do `CHECK` không coi kết quả `UNKNOWN` là vi phạm.

**Câu 5.** Vì sao mã `9007199254740993` có thể lưu được trong PostgreSQL `BIGINT` nhưng gặp rủi ro khi gửi dưới dạng JavaScript `Number`?

*Gợi ý:* Nó vượt `Number.MAX_SAFE_INTEGER` là `9007199254740991`. Nên sử dụng kiểu/định dạng trao đổi dữ liệu bảo toàn số nguyên lớn, chẳng hạn chuỗi ID và parse thích hợp.

## Tổng kết

**Giới hạn của số nguyên đến từ độ rộng bit và cách biểu diễn dấu**, không phải từ tên gọi “số nguyên” hay số chữ số hiện có trong dữ liệu. Với `n` bit, kiểu không dấu biểu diễn `0..2^n−1`, còn kiểu có dấu bù hai biểu diễn `−2^(n−1)..2^(n−1)−1`.

Tràn có thể xảy ra **khi gán vào cột, trong phép toán trung gian, khi tổng hợp hoặc lúc chuyển dữ liệu sang ứng dụng**. Người thiết kế cơ sở dữ liệu cần xác định miền nghiệp vụ, chọn kiểu đủ rộng, dùng ràng buộc hợp lý, nâng kiểu **trước** phép tính nguy hiểm, kiểm thử các giá trị biên và giám sát những bộ đếm tăng dài hạn. Đó là cách kết nối kiến thức về kiểu dữ liệu với SQL, khóa, tính toàn vẹn và vận hành hệ quản trị cơ sở dữ liệu đáng tin cậy.
