# Chuỗi độ dài cố định và biến đổi

> **Chương:** Kiểu dữ liệu  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục cùng nguyên tắc chọn, kết nối và vận hành dữ liệu.

## 1. Một ứng dụng có nhiều loại chuỗi khác nhau

Giả sử một hệ thống bán hàng có ba trường:

| Trường | Ví dụ | Đặc điểm nghiệp vụ |
|---|---|---|
| Mã quốc gia | `VN`, `US` | Theo quy ước ISO 3166-1 alpha-2, có đúng hai chữ cái |
| Tên khách hàng | `Nguyễn Minh An`, `Lê` | Độ dài thay đổi giữa các bản ghi |
| Ghi chú giao hàng | `Gọi trước khi giao` | Độ dài khó dự đoán và có thể khá lớn |

Cả ba đều là dữ liệu dạng văn bản, nhưng không nhất thiết nên khai báo cùng một kiểu. Hệ quản trị cơ sở dữ liệu quan hệ thường cung cấp **chuỗi độ dài cố định** (*fixed-length character string*) và **chuỗi độ dài biến đổi** (*variable-length character string*). Các tên kiểu quen thuộc là `CHAR(n)` và `VARCHAR(n)`; một số DBMS còn có `TEXT` hoặc các kiểu chuỗi riêng.

Sự khác biệt không chỉ là tiết kiệm bao nhiêu byte. Nó ảnh hưởng đến **giới hạn đầu vào, cách đệm khoảng trắng, hành vi so sánh, dữ liệu Unicode, tính tương thích SQL và lựa chọn thiết kế bảng**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `CHAR(n)`, `VARCHAR(n)` và `TEXT` theo ý nghĩa logic và hành vi thường gặp.
2. Giải thích sự khác biệt giữa độ dài tính bằng ký tự, byte và đơn vị mã hóa Unicode.
3. Nhận diện khoảng trắng đệm, khoảng trắng cuối chuỗi, chuỗi rỗng và `NULL`.
4. Chọn kiểu phù hợp cho mã cố định, tên, số điện thoại, nội dung tự do và các trường khác.
5. Viết ví dụ DDL, `INSERT`, `SELECT` và `CHECK` để giới hạn dữ liệu, đồng thời nhận biết khác biệt giữa PostgreSQL, MySQL, SQL Server và SQLite.

## 2. Độ dài cố định và biến đổi nghĩa là gì?

**Chuỗi độ dài cố định** được khai báo với số vị trí ký tự theo định nghĩa của hệ. Ví dụ `CHAR(5)` thể hiện kiểu ký tự có độ dài khai báo là 5. Trong nhiều DBMS, một giá trị ngắn hơn sẽ được **đệm khoảng trắng bên phải** để đạt độ dài cố định theo ngữ nghĩa của kiểu đó.

**Chuỗi độ dài biến đổi** được khai báo với **giới hạn tối đa**. Ví dụ `VARCHAR(5)` có thể chứa `'A'`, `'AB'` hoặc `'ABCDE'` (nếu các giá trị hợp lệ theo kiểu và bộ mã), mà thông thường không tự đệm thành 5 ký tự.

Hình dung ở mức ý nghĩa:

```text
Giá trị nhập:               'AB'             (2 ký tự)

CHAR(5) — biểu diễn logic:  'AB···'          (3 ô đệm bằng dấu cách)
VARCHAR(5) — giá trị:       'AB'             (không thêm dấu cách)

Dấu · chỉ dùng để hiển thị khoảng trắng; không phải ký tự được lưu.
```

**Lưu ý:** Hình trên minh họa quy tắc đệm theo nghĩa SQL. Số byte thật sự trên ổ đĩa, cách DBMS trả kết quả, thời điểm loại khoảng trắng đệm và cách so sánh có thể khác nhau theo sản phẩm, kiểu và cấu hình. Không nên suy từ hình ra quy tắc lưu trữ vật lý của mọi hệ.

| Tiêu chí | `CHAR(n)` | `VARCHAR(n)` |
|---|---|---|
| Ý nghĩa khai báo | Chuỗi có độ dài cố định theo kiểu | Chuỗi biến đổi, giới hạn độ dài tối đa |
| Đầu vào ngắn hơn `n` | Thường đệm khoảng trắng bên phải | Thường giữ nguyên độ dài đầu vào |
| Đầu vào vượt `n` | Thường lỗi hoặc xử lý theo quy tắc chuyển kiểu của DBMS | Thường lỗi hoặc xử lý theo quy tắc DBMS/cấu hình |
| Dùng cho | Một số mã ngắn có độ dài thật sự cố định | Tên, địa chỉ, tiêu đề, mã độ dài không cố định |
| So sánh khoảng trắng cuối | Có ngữ nghĩa đặc thù theo sản phẩm | Cũng chịu ảnh hưởng của DBMS và collation |
| Chi phí lưu trữ | Phụ thuộc cách triển khai; không nhất thiết luôn tốn đúng `n` byte | Phụ thuộc số byte nội dung và metadata lưu trữ |

Tên chuẩn SQL thường viết là `CHARACTER(n)` và `CHARACTER VARYING(n)`, còn `CHAR(n)` và `VARCHAR(n)` là các dạng quen thuộc. Khả năng khai báo `TEXT`, `NVARCHAR`, `NCHAR` hoặc chuỗi không giới hạn theo độ dài là phần mở rộng/khác biệt của từng DBMS.

## 3. Hiểu đúng tham số `n`: ký tự hay byte?

Một câu hỏi quan trọng khi thiết kế bảng là: **`VARCHAR(20)` nghĩa là tối đa 20 cái gì?**

Không có một câu trả lời áp dụng cho tất cả DBMS:

- **PostgreSQL:** `CHAR(n)` và `VARCHAR(n)` dùng giới hạn theo **số ký tự**; `TEXT` không yêu cầu khai báo giới hạn `n`.
- **MySQL:** tham số `M` của `CHAR(M)` và `VARCHAR(M)` biểu diễn số **ký tự**, nhưng dung lượng byte cần thiết phụ thuộc character set; còn giới hạn hàng và giới hạn byte của hệ.
- **SQL Server:** tham số `n` của `CHAR(n)`/`VARCHAR(n)` tính theo **byte**; `NCHAR(n)`/`NVARCHAR(n)` tính theo **byte-pair (đơn vị hai byte của UTF-16)**, không nhất thiết bằng số ký tự mà người dùng nhìn thấy.
- **SQLite:** khai báo kiểu có tên `VARCHAR(20)` thường **không tự cưỡng chế** giới hạn 20 ký tự; SQLite sử dụng hệ kiểu linh hoạt và phải thêm ràng buộc khi cần.

Vì vậy, một migration dùng `VARCHAR(20)` trên DBMS này không chắc giữ nguyên tất cả quy tắc khi chuyển sang hệ khác.

### 3.1. Ký tự Unicode không nhất thiết chiếm một byte

UTF-8 dùng số byte biến đổi cho các mã Unicode. Chẳng hạn:

| Giá trị | Số ký tự Unicode dạng mã điểm trong ví dụ | Số byte UTF-8 |
|---|---:|---:|
| `AB` | 2 | 2 |
| `Hà` (chữ `à` được viết ở dạng dựng sẵn) | 2 | 3 |
| `Việt` (dạng dựng sẵn) | 4 | 6 |

Các giá trị trên giả định văn bản được mã hóa UTF-8, với những chữ có dấu ở dạng Unicode dựng sẵn. Dữ liệu có thể có cách biểu diễn khác: chữ `é` có thể được biểu diễn bằng một mã điểm dựng sẵn hoặc bằng `e` và dấu kết hợp. Hai biểu diễn có thể trông giống nhau trên giao diện nhưng số mã điểm và số byte khác nhau.

Trong PostgreSQL dùng UTF-8, có thể kiểm tra:

```sql
SELECT
    char_length('Hà')  AS number_of_characters,
    octet_length('Hà') AS number_of_bytes;
```

Kết quả với chuỗi đã nêu:

| number_of_characters | number_of_bytes |
|---:|---:|
| 2 | 3 |

`char_length` (tên khác là `character_length`) đếm ký tự theo ngữ nghĩa của PostgreSQL; `octet_length` đếm byte. Việc đếm bằng hai hàm này **không đồng nghĩa với đếm số ký tự hiển thị (grapheme cluster)**: một emoji ghép, chữ kèm dấu kết hợp hoặc chuỗi có ký tự nối có thể được người dùng nhìn thành một đơn vị nhưng gồm nhiều mã điểm.

### 3.2. Không lấy số ký tự hiển thị để suy trực tiếp kích thước lưu trữ

Một cột cho phép `VARCHAR(100)` không bảo đảm mỗi giá trị chỉ chiếm tối đa 100 byte. Còn có metadata độ dài, cách biểu diễn nội bộ, mã hóa, nén, alignment và cấu trúc hàng/chỉ mục của DBMS. Ngược lại, không nên coi `CHAR(20)` chắc chắn chiếm đúng 20 byte trên mọi hệ.

Hãy phân biệt ba câu hỏi:

1. **Giới hạn nghiệp vụ:** người dùng được nhập tối đa bao nhiêu ký tự hoặc grapheme?
2. **Giới hạn kiểu dữ liệu:** DBMS kiểm tra theo ký tự, byte hay đơn vị mã hóa nào?
3. **Dung lượng vật lý:** giá trị thực tế chiếm bao nhiêu byte trong hàng, chỉ mục và bản sao lưu?

Chúng liên quan với nhau nhưng không thể thay thế cho nhau.

## 4. `CHAR(n)`: phù hợp khi cấu trúc thực sự cố định

Trong một số miền dữ liệu, độ dài là một phần của quy ước: mã quốc gia hai chữ cái, mã trạng thái đúng một ký tự, một mã định danh có định dạng cố định. Khi đó `CHAR(n)` có thể biểu đạt ý định thiết kế, miễn là hiểu quy tắc đệm và so sánh của DBMS đang dùng.

Ví dụ với PostgreSQL:

```sql
CREATE TABLE shipping_regions (
    region_id INTEGER PRIMARY KEY,
    country_code CHAR(2) NOT NULL
);

INSERT INTO shipping_regions (region_id, country_code)
VALUES (1, 'VN'), (2, 'US');
```

Ở đây `country_code` có kích thước khai báo 2 ký tự. Nếu một ứng dụng gửi `'V'`, kiểu `CHAR(2)` không tự hiểu quy tắc “mã quốc gia phải là hai chữ cái hợp lệ”: nó có thể đệm khoảng trắng theo quy tắc của PostgreSQL. **Khai báo đúng độ dài không thay thế việc kiểm tra nội dung.**

Một ràng buộc xác thực cấu trúc minh họa cho PostgreSQL:

```sql
CREATE TABLE country_codes (
    code CHAR(2) PRIMARY KEY,
    CONSTRAINT country_code_format
        CHECK (code ~ '^[A-Z]{2}$')
);
```

Biểu thức chính quy yêu cầu hai chữ cái viết hoa từ A đến Z. Nó kiểm tra **hình thức**, chưa chứng minh mã đó thực sự nằm trong danh sách ISO hiện hành. Nếu nghiệp vụ yêu cầu chỉ chấp nhận các mã được công nhận, nên duy trì bảng danh mục và ràng buộc khóa ngoại hoặc kiểm tra tham chiếu phù hợp.

### 4.1. Vì sao khoảng trắng ở cuối đáng quan tâm?

Chuỗi `'AB'` có hai ký tự. Chuỗi `'AB  '` có bốn ký tự, trong đó có hai dấu cách ở cuối. Với kiểu cố định, DBMS có thể thêm khoảng trắng đệm và coi chúng không mang ý nghĩa khi so sánh giá trị `CHAR`.

PostgreSQL là một ví dụ có ngữ nghĩa bỏ qua khoảng trắng cuối khi so sánh hai giá trị kiểu `CHAR(n)`:

```sql
SELECT
    CAST('AB' AS CHAR(4)) =
    CAST('AB  ' AS CHAR(4)) AS same_char_value;
```

Kết quả là `TRUE` trong PostgreSQL. Đây là một hành vi của **giá trị kiểu `CHAR`**; đừng suy ra tất cả phép so sánh trên `VARCHAR`/`TEXT` ở mọi DBMS đều y hệt. Quy tắc collation còn có thể ảnh hưởng so sánh chữ hoa/thường, dấu và thứ tự.

Hệ quả khi thiết kế:

- Không nên dùng các dấu cách cuối chuỗi làm thông tin phân biệt giữa hai mã kiểu `CHAR`.
- Khi xuất dữ liệu, chuyển kiểu hoặc truyền qua API, cần hiểu lớp nào giữ hay bỏ dấu cách đệm.
- Khóa duy nhất và điều kiện tìm kiếm có thể phản ánh ngữ nghĩa so sánh của kiểu/collation, thay vì so byte một cách đơn giản.
- `TRIM` có thể hữu ích khi chuẩn hóa đầu vào, nhưng **không nên tự động trim mọi loại dữ liệu**: đôi khi khoảng trắng có ý nghĩa nghiệp vụ, đặc biệt trong nội dung tự do.

### 4.2. `CHAR` không tự làm dữ liệu “đúng định dạng”

Ví dụ, nếu mã vận đơn được quy định đúng 10 ký tự ASCII chữ hoa/chữ số, chỉ dùng `CHAR(10)` không bảo đảm mọi ký tự đều hợp lệ. Có thể cần thêm `CHECK` hoặc logic ứng dụng:

```sql
-- Ví dụ PostgreSQL.
CREATE TABLE parcels (
    parcel_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tracking_code VARCHAR(10) NOT NULL UNIQUE,
    CHECK (tracking_code ~ '^[A-Z0-9]{10}$')
);
```

Ở đây `VARCHAR(10)` kết hợp `CHECK` còn giúp thể hiện rõ yêu cầu **nhập đúng mười ký tự không có padding**. Việc chọn `VARCHAR` cho mã cố định là hợp lý nếu muốn tránh một số rắc rối do khoảng trắng đệm của `CHAR`. “Dữ liệu có độ dài cố định” **không bắt buộc** phải dùng kiểu `CHAR`.

## 5. `VARCHAR(n)`: độ dài thực tế thay đổi

`VARCHAR(n)` phù hợp khi một trường có độ dài biến đổi nhưng nghiệp vụ đặt một giới hạn hợp lý:

- Tên hiển thị, tiêu đề, tên sản phẩm.
- Mã khách hàng có tiền tố và số chữ số biến đổi.
- Email, đường dẫn ngắn, nhãn, mã đơn.
- Số điện thoại theo cách biểu diễn thống nhất.

Ví dụ PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    phone_e164 VARCHAR(16),
    country_code CHAR(2)
);

INSERT INTO customers (full_name, phone_e164, country_code)
VALUES
    ('An', '+84901234567', 'VN'),
    ('Nguyễn Minh An', NULL, 'VN');
```

Giá trị `'An'` dài hai ký tự, còn `'Nguyễn Minh An'` dài hơn. `VARCHAR(120)` không tự thêm khoảng trắng đến 120 ký tự theo ngữ nghĩa `CHAR(120)`.

**Số điện thoại nên lưu dưới dạng chuỗi**, không phải số nguyên: nó có thể có ký tự `+`, số 0 đầu và không phải đại lượng dùng để tính toán. Nếu dùng định dạng E.164, cần chuẩn hóa và kiểm tra nội dung riêng; `VARCHAR(16)` chỉ cho phép đủ ký tự cho dấu cộng và tối đa 15 chữ số ASCII, chưa bảo đảm số điện thoại tồn tại hay sử dụng được.

### 5.1. Giới hạn tối đa không phải độ dài bắt buộc

Trong PostgreSQL, `VARCHAR(120)` thường cho phép giá trị ngắn như `'An'`. Muốn tên không rỗng và không chỉ là khoảng trắng, hãy đặt ràng buộc:

```sql
CREATE TABLE customer_profiles (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT display_name_nonblank
        CHECK (char_length(btrim(display_name)) > 0)
);
```

`NOT NULL` chỉ cấm `NULL`; nó không tự cấm `''` (chuỗi rỗng) hoặc `'   '` (chỉ có dấu cách) trong PostgreSQL. Ràng buộc `CHECK` trên kiểm tra cả hai trường hợp sau khi loại dấu cách đầu/cuối để kiểm tra. Hành vi các hàm trim và tập ký tự coi là khoảng trắng có thể khác nhau giữa DBMS; nếu muốn cấm mọi loại khoảng trắng Unicode, cần định nghĩa rõ ở tầng ứng dụng hoặc quy tắc DBMS phù hợp.

### 5.2. Vì sao không đặt `VARCHAR(10000)` cho tất cả cột?

Giới hạn độ dài nên có **ý nghĩa đối với dữ liệu**. Nếu tên sản phẩm được quy định tối đa 200 ký tự, khai báo `VARCHAR(200)` có thể giúp phát hiện đầu vào sai. Nhưng việc đặt số quá rộng không mang lại cơ chế bảo vệ rõ ràng, còn giới hạn quá ngắn có thể làm mất khả năng lưu tên người hoặc nội dung hợp lệ.

Không phải lúc nào giới hạn trực tiếp ở kiểu cũng là lựa chọn tối ưu: trong PostgreSQL, `TEXT` với `CHECK` cũng có thể biểu diễn giới hạn nghiệp vụ. Cần chọn một cách thống nhất, dễ bảo trì và kiểm thử.

## 6. `TEXT` và chuỗi dài: quan hệ với `VARCHAR`

Nhiều DBMS cung cấp kiểu hoặc họ kiểu chuỗi cho nội dung dài:

- **PostgreSQL:** `TEXT` là chuỗi biến đổi không yêu cầu khai báo giới hạn `n`; `VARCHAR` không có độ dài khai báo cũng được hỗ trợ. Vẫn có giới hạn kích thước thực tế của hệ thống.
- **MySQL:** có họ `TINYTEXT`, `TEXT`, `MEDIUMTEXT`, `LONGTEXT` với giới hạn byte khác nhau; `TEXT` không đồng nghĩa với “vô hạn”.
- **SQL Server:** thường chọn `VARCHAR(MAX)` hoặc `NVARCHAR(MAX)` cho nội dung dài; kiểu `TEXT`/`NTEXT` cũ đã bị khuyến nghị không dùng cho phát triển mới.
- **SQLite:** `TEXT` là một lớp lưu trữ dữ liệu văn bản; giới hạn chủ yếu chịu tác động của cấu hình/hạn mức hệ thống và ràng buộc tự thêm.

Ví dụ PostgreSQL:

```sql
CREATE TABLE support_tickets (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    subject VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    CONSTRAINT description_nonempty
        CHECK (char_length(description) > 0)
);
```

Một mô tả lỗi có thể dài hơn nhiều so với tiêu đề. `TEXT` phù hợp với trường không có giới hạn ngắn cố định, nhưng **không có nghĩa** ứng dụng nên chấp nhận mọi kích thước. Cần cân nhắc giới hạn kích thước yêu cầu qua API, lưu trữ, tìm kiếm, backup, kiểm soát nội dung và trải nghiệm người dùng.

### 6.1. Có phải `VARCHAR(n)` nhanh hơn `TEXT`?

Không có quy tắc phổ quát. Đối với PostgreSQL, `VARCHAR` và `TEXT` có đặc điểm lưu trữ và hiệu năng nhìn chung tương tự khi dữ liệu thực tế giống nhau; giới hạn `VARCHAR(n)` chủ yếu thêm kiểm tra độ dài. `CHAR(n)` còn có thể gây chi phí do đệm khoảng trắng.

Đối với DBMS khác, `TEXT` có thể sử dụng cấu trúc lưu trữ riêng hoặc có quy tắc lập chỉ mục, sắp xếp, so sánh và độ dài khác `VARCHAR`. Khi chọn kiểu, cần căn cứ tài liệu sản phẩm và đo workload thay vì suy rằng “độ dài cố định luôn nhanh nhất”.

## 7. Khác biệt quan trọng giữa các DBMS

Kiểu chuỗi là một trong những nơi dễ gặp lỗi khi chuyển cơ sở dữ liệu hoặc sao chép cú pháp SQL giữa sản phẩm.

| Hệ quản trị | Kiểu thường gặp | Ý nghĩa độ dài khai báo | Điểm cần thận trọng |
|---|---|---|---|
| PostgreSQL | `CHAR(n)`, `VARCHAR(n)`, `TEXT` | `n` theo số ký tự | `CHAR` có khoảng trắng đệm và hành vi so sánh riêng; `TEXT` không cần `n` |
| MySQL | `CHAR(M)`, `VARCHAR(M)`, họ `TEXT` | `M` theo ký tự | Character set quyết định số byte; giới hạn hàng và hành vi collation/PAD SPACE/NO PAD cần xét |
| SQL Server | `CHAR(n)`, `VARCHAR(n)`, `NCHAR(n)`, `NVARCHAR(n)` | `CHAR`/`VARCHAR`: byte; `NCHAR`/`NVARCHAR`: đơn vị hai byte | Dùng kiểu Unicode/UTF-8 phù hợp; `n` không mặc nhiên là số ký tự hiển thị |
| SQLite | `TEXT`; khai báo như `VARCHAR(20)` | Số trong tên khai báo thường không cưỡng chế giới hạn | Cần `CHECK` hoặc validate riêng nếu muốn giới hạn chiều dài |

### 7.1. PostgreSQL: phân biệt giá trị và kiểu rõ ràng

```sql
CREATE TABLE pg_example (
    fixed_code CHAR(4),
    short_title VARCHAR(80),
    long_description TEXT
);
```

PostgreSQL hỗ trợ `CHARACTER(n)`, `CHARACTER VARYING(n)` và `TEXT`. Các giá trị `CHAR(n)` thường được đệm khoảng trắng, và khoảng trắng cuối được bỏ qua khi so sánh giữa các giá trị kiểu `CHAR(n)`. `VARCHAR` và `TEXT` không mặc nhiên được đệm thành độ dài khai báo.

Khi giá trị vượt giới hạn `n`, cần kiểm tra đúng ngữ nghĩa lệnh và ngữ cảnh **chuyển kiểu tường minh**: PostgreSQL có một số ngoại lệ xử lý cắt ngắn khi ép kiểu hoặc khi phần dư chỉ là dấu cách. Vì vậy, nếu yêu cầu nhập đúng định dạng nghiêm ngặt, hãy viết ràng buộc riêng và thử các đầu vào biên.

### 7.2. MySQL: character set, collation và khoảng trắng

```sql
CREATE TABLE mysql_example (
    country_code CHAR(2),
    full_name VARCHAR(120),
    notes TEXT
) CHARACTER SET utf8mb4;
```

`utf8mb4` cho phép lưu các ký tự Unicode cần tối đa bốn byte UTF-8. `VARCHAR(120)` đặt giới hạn theo ký tự, nhưng số byte cần thiết có thể lớn hơn 120 và chịu ảnh hưởng giới hạn hàng của MySQL.

Với `CHAR`, MySQL thường đệm dấu cách ở cuối; khi đọc giá trị, các dấu cách đệm thường bị loại theo quy tắc của kiểu và cấu hình. Với `VARCHAR`, khoảng trắng cuối có thể được lưu lại. Tuy nhiên, **so sánh bằng nhau** có thể coi dấu cách cuối là có hoặc không có ý nghĩa tùy **collation** và thuộc tính padding (chẳng hạn `PAD SPACE` so với `NO PAD`). Không nên dựa vào việc nhìn thấy `VARCHAR` là kết luận phép so sánh luôn phân biệt mọi khoảng trắng cuối.

### 7.3. SQL Server: `n` không phải lúc nào là số ký tự

```sql
CREATE TABLE dbo.customer_names (
    customer_id INT NOT NULL PRIMARY KEY,
    display_name NVARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL
);
```

Trong SQL Server:

- `CHAR(n)`/`VARCHAR(n)`: `n` là **số byte**; với collation UTF-8, số ký tự có thể lưu có thể nhỏ hơn `n` nếu chứa ký tự nhiều byte.
- `NCHAR(n)`/`NVARCHAR(n)`: `n` là **số byte-pair** (đơn vị hai byte của UTF-16); ký tự ngoài Basic Multilingual Plane cần cặp surrogate, nên có thể tiêu thụ hai đơn vị.
- `VARCHAR(MAX)`/`NVARCHAR(MAX)`: dùng cho chuỗi lớn theo giới hạn và quy tắc lưu trữ của sản phẩm.

Khi gửi chuỗi Unicode trực tiếp trong câu lệnh T-SQL, tiền tố `N` thường cần thiết cho literal Unicode:

```sql
INSERT INTO dbo.customer_names
    (customer_id, display_name, country_code)
VALUES
    (1, N'Nguyễn Minh An', 'VN');
```

Không nên giả định `NVARCHAR(120)` lưu được **120 grapheme** bất kể ký tự. Việc giới hạn độ dài hiển thị cần được xử lý phù hợp với Unicode và quy tắc ứng dụng. Ngoài ra, `CHAR`/`VARCHAR` trên SQL Server có giới hạn `n` tính theo byte, khác PostgreSQL và MySQL.

### 7.4. SQLite: khai báo `VARCHAR(20)` không tự chặn chuỗi dài

Trong SQLite, kiểu khai báo có tên `VARCHAR(20)` thường thuộc **TEXT affinity**. Con số 20 trong tên kiểu không tự động bị SQLite dùng để từ chối chuỗi có 21 ký tự.

Ví dụ:

```sql
-- SQLite: nếu cần giới hạn thực sự, khai báo CHECK.
CREATE TABLE labels (
    label_id INTEGER PRIMARY KEY,
    label_text TEXT NOT NULL
        CHECK (length(label_text) BETWEEN 1 AND 20)
);
```

`length(label_text)` đếm số mã điểm Unicode đối với giá trị TEXT trong SQLite, không nhất thiết là số grapheme mà người dùng nhìn thấy. Nếu ứng dụng cần giới hạn theo chuẩn hiển thị riêng, cần thêm xử lý phù hợp. Khi chuyển migration từ PostgreSQL hoặc MySQL sang SQLite, luôn kiểm tra lại các ràng buộc độ dài.

## 8. Chuỗi rỗng, chuỗi chỉ có khoảng trắng và `NULL`

Ba trường hợp sau **không tương đương** trong phần lớn hệ SQL:

| Giá trị | Ý nghĩa trực quan | Độ dài ký tự thường thấy |
|---|---|---:|
| `NULL` | Chưa có giá trị hoặc không biết giá trị | Không có giá trị độ dài |
| `''` | Chuỗi rỗng | 0 |
| `'   '` | Chuỗi gồm ba dấu cách | 3 |

Ở PostgreSQL:

```sql
SELECT
    char_length('')    AS empty_length,
    char_length('   ') AS spaces_length,
    char_length(NULL::TEXT) AS missing_length;
```

Kết quả lần lượt là `0`, `3` và `NULL`. Câu `WHERE value IS NULL` tìm giá trị thiếu, còn `WHERE value = ''` tìm chuỗi rỗng. `WHERE value = NULL` không phải cách đúng để kiểm tra thiếu vì phép so sánh với `NULL` tuân theo logic ba giá trị của SQL.

**Ngoại lệ cần nhớ:** Oracle Database trong nhiều ngữ cảnh xử lý chuỗi rỗng như `NULL`. Bài này không mặc định hành vi đó cho PostgreSQL, MySQL, SQL Server hoặc SQLite. Nếu ứng dụng chạy trên Oracle, cần kiểm tra quy tắc tương ứng.

### 8.1. `NOT NULL` chưa đủ để yêu cầu có nội dung

Một cột `VARCHAR(100) NOT NULL` có thể vẫn chứa chuỗi rỗng hoặc chỉ chứa khoảng trắng, tùy DBMS và ràng buộc. Nếu tên phải có ít nhất một ký tự có nội dung:

```sql
-- Ví dụ PostgreSQL.
CREATE TABLE categories (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    CHECK (char_length(btrim(category_name)) > 0)
);
```

Cần thỏa thuận với đội sản phẩm về cách xử lý khoảng trắng đầu/cuối: tự trim trước khi lưu, báo lỗi để người dùng sửa hay bảo toàn nguyên văn. Đối với ghi chú, văn bản thơ hoặc định dạng, khoảng trắng có thể có ý nghĩa; không nên áp dụng quy tắc của tên gọi cho mọi cột văn bản.

## 9. So sánh, sắp xếp và tính duy nhất không chỉ phụ thuộc kiểu chuỗi

Độ dài là một chiều của kiểu dữ liệu; **collation** quy định cách so sánh và sắp xếp văn bản là chiều khác. Cùng một kiểu `VARCHAR(50)`, hai cơ sở dữ liệu có thể có kết quả khác nhau với:

- `'An'` và `'an'` — có coi hoa/thường là khác nhau không?
- `'e'` và `'é'` — có coi dấu là khác nhau không?
- `'AB'` và `'AB '` — dấu cách cuối có ý nghĩa khi so sánh không?
- Hai biểu diễn Unicode của ký tự có dấu — có được coi tương đương không?

Tùy DBMS, collation có thể được cấu hình ở database, cột hoặc biểu thức. Ràng buộc `UNIQUE` sử dụng ngữ nghĩa so sánh phù hợp với hệ/collation và có thể từ chối hoặc cho phép những giá trị người dùng cho là “giống nhau”.

Ví dụ nghiệp vụ: nếu tên đăng nhập phải không phân biệt chữ hoa/chữ thường, chỉ khai báo `VARCHAR(60) UNIQUE` có thể **chưa đáp ứng yêu cầu** khi collation phân biệt hoa/thường. Có thể cần một khóa chuẩn hóa, collation phù hợp hoặc chỉ mục biểu thức theo khả năng DBMS.

```sql
-- PostgreSQL: ví dụ chỉ mục duy nhất trên dạng chữ thường.
CREATE TABLE user_accounts (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login_name VARCHAR(60) NOT NULL
);

CREATE UNIQUE INDEX uq_login_name_lower
    ON user_accounts (lower(login_name));
```

Chỉ mục trên `lower(login_name)` là một cách thực thi quy tắc phân biệt hoa/thường ở mức cơ bản, **không phải giải pháp hoàn chỉnh cho mọi ngôn ngữ Unicode**. Việc chuyển chữ hoa/thường và so sánh theo ngôn ngữ có thể tinh tế hơn; cần thống nhất quy ước với sản phẩm và kiểm thử những giá trị biên.

### 9.1. Không dùng `TRIM` như phép “sửa” vô điều kiện

```sql
-- PostgreSQL: ví dụ quan sát khoảng trắng, không tự sửa dữ liệu.
SELECT
    full_name,
    char_length(full_name) AS original_length,
    char_length(btrim(full_name)) AS trimmed_length
FROM customers;
```

Nếu hai độ dài khác nhau, dữ liệu có khoảng trắng đầu hoặc cuối thuộc tập ký tự mà `btrim` loại bỏ. Trước khi quyết định cập nhật hàng loạt, cần hiểu có phải khoảng trắng đó do nhập sai hay là nội dung được phép.

## 10. Chọn kiểu chuỗi theo bản chất dữ liệu

Có thể dùng các câu hỏi sau khi thiết kế một cột:

1. **Đây có phải văn bản không?** Nếu là số điện thoại, mã vận đơn, mã bưu chính hay SKU, dù chứa chữ số cũng thường là chuỗi. Nếu là tiền, số lượng hoặc phép tính số học thì cần kiểu số tương ứng, không nên lấy `VARCHAR` thay thế.
2. **Có quy tắc độ dài cố định thật sự không?** Ví dụ mã quốc gia hai chữ cái; có cần thêm `CHECK`/bảng danh mục?
3. **Độ dài thay đổi nhưng có giới hạn nghiệp vụ rõ không?** Chọn `VARCHAR(n)` hoặc `TEXT` với `CHECK` tùy DBMS.
4. **Có thể rất dài không?** Xem xét `TEXT`/biến thể chuỗi dài, giới hạn API, tìm kiếm và lưu trữ.
5. **Cần Unicode và quy tắc so sánh nào?** Chọn bộ mã, kiểu/biến thể Unicode và collation phù hợp.
6. **Có phải dữ liệu cần bảo mật hoặc có cấu trúc chuyên biệt không?** Mật khẩu phải được băm bằng thuật toán thích hợp ở tầng ứng dụng; dữ liệu nhị phân dùng kiểu binary; ngày tháng, UUID và JSON có thể có kiểu chuyên dụng.

| Trường nghiệp vụ | Lựa chọn tham khảo | Lý do và điều kiện |
|---|---|---|
| Quốc gia ISO alpha-2 | `CHAR(2)` hoặc `VARCHAR(2)` + kiểm tra | Hai chữ cái; cần kiểm tra hình thức và danh mục hợp lệ |
| Tên khách hàng | `VARCHAR(120)` hoặc `TEXT` + `CHECK` | Độ dài thay đổi, phải hỗ trợ Unicode; giới hạn do sản phẩm quyết định |
| Tiêu đề sản phẩm | `VARCHAR(200)` | Độ dài có giới hạn hợp lý, dùng trong danh sách và tìm kiếm |
| Số điện thoại E.164 | `VARCHAR(16)` và kiểm tra định dạng | Ký tự `+`, số 0 có thể quan trọng; không phải số để tính toán |
| Mã nhân viên như `EMP-000042` | `VARCHAR(10)` + quy tắc định dạng | Độ dài logic cố định nhưng muốn từ chối padding/định dạng sai |
| Nội dung bình luận | `TEXT` hoặc chuỗi dài phù hợp DBMS | Độ dài không cố định; cần hạn mức an toàn ở API |
| Mã hash/byte ngẫu nhiên | Kiểu nhị phân hoặc chuỗi theo định dạng đã chọn | Phân biệt dữ liệu byte với văn bản; không lưu mật khẩu gốc |
| Dữ liệu JSON có cấu trúc | `JSON`/`JSONB` khi DBMS hỗ trợ | Có thể cần xác thực cấu trúc và truy vấn theo trường |

Không có con số `120`, `200` hay `16` nào là tiêu chuẩn chung cho mọi ứng dụng. Các con số chỉ minh họa cách suy luận; trước khi triển khai cần xác nhận từ đặc tả nghiệp vụ và kiểm tra hành vi DBMS được sử dụng.

## 11. Ví dụ thiết kế bảng có thể thực hành trong PostgreSQL

Ta xây dựng bảng đơn hàng đơn giản, trong đó mỗi trường chuỗi mang một quy tắc riêng.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(12) NOT NULL UNIQUE,
    country_code CHAR(2) NOT NULL,
    recipient_name VARCHAR(120) NOT NULL,
    recipient_phone VARCHAR(16),
    delivery_note TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'NEW',

    CONSTRAINT order_code_format
        CHECK (order_code ~ '^ORD-[0-9]{8}$'),
    CONSTRAINT country_code_format
        CHECK (country_code ~ '^[A-Z]{2}$'),
    CONSTRAINT recipient_name_nonblank
        CHECK (char_length(btrim(recipient_name)) > 0),
    CONSTRAINT status_valid
        CHECK (status IN ('NEW', 'PAID', 'SHIPPED', 'CANCELED'))
);
```

Một số điểm thiết kế:

- `order_code` có định dạng thực tế `ORD-` và tám chữ số, tổng cộng 12 ký tự. Ta dùng `VARCHAR(12)` và `CHECK` để từ chối mã sai dạng.
- `country_code` dùng kiểu ngắn cố định, nhưng vẫn kiểm tra định dạng.
- `recipient_name` cần hỗ trợ độ dài biến đổi và Unicode.
- `delivery_note` dùng `TEXT` vì nội dung không có độ dài tự nhiên bằng nhau.
- `status` là một danh sách giá trị ngắn hợp lệ. Với hệ thống lớn, trạng thái và chuyển trạng thái có thể còn cần bảng tham chiếu hoặc logic nghiệp vụ; `CHECK` chỉ giới hạn tập giá trị hiện tại.

Dữ liệu hợp lệ:

```sql
INSERT INTO orders (
    order_code, country_code, recipient_name,
    recipient_phone, delivery_note, status
) VALUES (
    'ORD-00000001',
    'VN',
    'Nguyễn Minh An',
    '+84901234567',
    'Gọi trước khi giao hàng',
    'NEW'
);
```

Một số trường hợp không hợp lệ:

```sql
-- Sai định dạng: thiếu một chữ số trong mã.
INSERT INTO orders (order_code, country_code, recipient_name)
VALUES ('ORD-0000001', 'VN', 'An');

-- Không được nhận tên chỉ toàn khoảng trắng.
INSERT INTO orders (order_code, country_code, recipient_name)
VALUES ('ORD-00000002', 'VN', '   ');

-- Trạng thái nằm ngoài tập giá trị được khai báo.
INSERT INTO orders (order_code, country_code, recipient_name, status)
VALUES ('ORD-00000003', 'VN', 'Bình', 'UNKNOWN');
```

Các lệnh trong khối cuối dùng để **minh họa lỗi kiểm tra**, không nên chạy cùng một giao dịch chưa có xử lý lỗi rồi mong các lệnh tiếp theo tự tiếp tục. Với PostgreSQL, lỗi câu lệnh trong một transaction có thể khiến transaction chuyển sang trạng thái cần `ROLLBACK`.

### 11.1. Truy vấn quan sát độ dài ký tự và byte

```sql
SELECT
    order_code,
    char_length(order_code) AS code_characters,
    octet_length(order_code) AS code_bytes,
    recipient_name,
    char_length(recipient_name) AS name_characters,
    octet_length(recipient_name) AS name_bytes
FROM orders;
```

Đây là phép quan sát ở **mức giá trị**, không phải phép đo toàn bộ dung lượng hàng hoặc chỉ mục. Với PostgreSQL UTF-8, một tên tiếng Việt có thể có số byte lớn hơn số ký tự do các chữ có dấu cần nhiều byte.

## 12. Tác động đến khóa, chỉ mục và hiệu năng

Chọn kiểu và chiều dài dữ liệu ảnh hưởng đến khóa, chỉ mục và kế hoạch truy vấn, nhưng không có công thức “`CHAR` luôn nhanh, `VARCHAR` luôn chậm” áp dụng cho mọi DBMS.

### 12.1. Độ rộng khóa và chỉ mục

Khóa chính hay chỉ mục trên chuỗi dài có thể tốn dung lượng hơn khóa số nguyên nhỏ hoặc chuỗi ngắn. Chi phí còn phụ thuộc encoding, collation, cấu trúc chỉ mục, độ chọn lọc của giá trị và cách DBMS nén/lưu chỉ mục.

Ví dụ, nếu `order_code` là mã nghiệp vụ hiển thị cho khách, có thể tạo khóa nội bộ `BIGINT` và ràng buộc `UNIQUE` trên `VARCHAR(12)` như ví dụ trên. Cách này tách định danh kỹ thuật ổn định khỏi một mã nghiệp vụ có thể đổi quy tắc trong tương lai.

### 12.2. Độ dài khai báo rất lớn không đồng nghĩa đã chiếm hết chỗ

Một hàng chứa `'An'` trong cột `VARCHAR(500)` không tự động có giá trị văn bản dài 500 ký tự. Nhưng giới hạn lớn vẫn có thể ảnh hưởng một số phép lập kế hoạch, kiểm tra độ rộng tối đa, giới hạn chỉ mục hoặc thiết kế giao diện ở các DBMS nhất định. Đừng chỉ dựa vào khai báo để kết luận kích thước thực tế.

### 12.3. Nội dung dài cần chiến lược truy vấn thích hợp

Tìm kiếm theo từ trong `TEXT` rất khác với tra cứu một mã `VARCHAR(12)` duy nhất. Với nội dung tự do dài, ứng dụng có thể cần:

- Chỉ mục full-text hoặc công cụ tìm kiếm thích hợp.
- Giới hạn kích thước nhập và trả về của API.
- Phân trang hoặc chỉ tải tóm tắt khi hiển thị danh sách.
- Định nghĩa cách chuẩn hóa dấu, chữ hoa/thường và ngôn ngữ khi tìm kiếm.

Chỉ mục B-tree trên chuỗi không tự thay thế khả năng tìm kiếm toàn văn. Các tính năng và chi phí phụ thuộc DBMS.

## 13. Thay đổi độ dài sau khi triển khai

Một nhóm có thể khai báo `recipient_name VARCHAR(50)`, rồi phát hiện một số tên hợp lệ dài hơn 50 ký tự. Việc tăng giới hạn là một **thay đổi lược đồ (schema migration)** cần được đánh giá.

Ví dụ cú pháp PostgreSQL:

```sql
ALTER TABLE orders
ALTER COLUMN recipient_name TYPE VARCHAR(200);
```

Trước khi migration, cần:

1. Xác nhận giới hạn mới phù hợp với yêu cầu nghiệp vụ và dữ liệu Unicode.
2. Kiểm tra ứng dụng, API, ORM, biểu mẫu và những nơi khác vẫn đang giới hạn ở 50.
3. Xem xét ràng buộc `CHECK`, chỉ mục, hàm, view và các hệ thống tích hợp có liên quan.
4. Thử migration trên môi trường tương tự production và đánh giá khóa/bảo trì theo DBMS.
5. Chuẩn bị backup, kế hoạch kiểm tra sau migration và phương án phục hồi nếu xảy ra lỗi.

Giảm `VARCHAR(200)` xuống `VARCHAR(50)` còn nguy hiểm hơn: dữ liệu hiện tại có thể vượt giới hạn mới. Trước khi giảm, hãy tìm các giá trị dài:

```sql
SELECT order_id, char_length(recipient_name) AS name_length
FROM orders
WHERE char_length(recipient_name) > 50
ORDER BY name_length DESC;
```

Không nên tự động cắt tên người để “vừa cột” nếu chưa có quy tắc xử lý được chấp thuận; điều đó có thể làm mất dữ liệu có ý nghĩa.

## 14. Những hiểu lầm thường gặp

**“`CHAR(20)` chắc chắn chiếm 20 byte trên ổ đĩa.”** Không thể kết luận như vậy nếu chưa biết DBMS, bộ mã và cách lưu trữ. `CHAR` có ngữ nghĩa độ dài cố định và padding, còn byte vật lý là vấn đề triển khai.

**“`VARCHAR(20)` luôn cho tối đa 20 ký tự Unicode.”** Không đúng với mọi DBMS. SQL Server tính `VARCHAR(n)` theo byte; `NVARCHAR(n)` theo đơn vị hai byte; SQLite không tự ép giới hạn `n` trong kiểu khai báo `VARCHAR(n)`.

**“`VARCHAR` có nghĩa là không có giới hạn.”** `VARCHAR(n)` thường có giới hạn được khai báo và còn chịu giới hạn hệ thống. `TEXT` cũng không đồng nghĩa với dung lượng vô hạn.

**“`CHAR` tốt hơn cho mọi mã và khóa.”** Mã có độ dài cố định vẫn có thể chọn `VARCHAR(n)` cộng `CHECK` để kiểm soát định dạng và tránh padding.

**“`NOT NULL` bảo đảm người dùng đã nhập chữ.”** Trong nhiều hệ, chuỗi rỗng và chuỗi chỉ có khoảng trắng vẫn khác `NULL`. Cần kiểm tra nội dung riêng.

**“Hai chuỗi trông giống nhau thì database luôn so bằng nhau.”** Unicode có nhiều cách biểu diễn, còn collation quyết định quy tắc so sánh của DBMS. Cần xác định cách chuẩn hóa và phép so sánh mong muốn.

**“Đổi `CHAR` thành `VARCHAR` là xong việc làm sạch dữ liệu.”** Đổi kiểu không tự chuẩn hóa mã sai, loại bỏ giá trị trùng hoặc sửa các quy tắc nhập liệu đã không thống nhất.

**“Số điện thoại là số nguyên vì toàn chữ số.”** Số điện thoại là mã định danh, có thể có dấu `+` và số 0 đầu; không dùng cho phép cộng/trừ.

## 15. Tự luyện tập

### Bài 1: Chọn kiểu

Một ứng dụng cần lưu:

1. Mã quốc gia gồm hai chữ cái viết hoa.
2. Tên sinh viên có độ dài biến đổi.
3. Bài nhận xét dài vài đoạn.
4. Số điện thoại có dấu `+`.

**Hỏi:** Bạn sẽ chọn kiểu nào, và cần những ràng buộc bổ sung gì?

*Gợi ý đáp án:* `CHAR(2)` hoặc `VARCHAR(2)` cùng kiểm tra mã; `VARCHAR(n)` hoặc `TEXT` có giới hạn hợp lý cho tên; `TEXT`/chuỗi dài cho nhận xét; `VARCHAR(16)` hoặc kiểu chuỗi phù hợp cho điện thoại chuẩn E.164. Các lựa chọn phải được điều chỉnh theo DBMS và chính sách sản phẩm.

### Bài 2: Độ dài ký tự và byte

Trong PostgreSQL dùng UTF-8, chuỗi dựng sẵn `'Hà'` có `char_length` và `octet_length` bao nhiêu?

*Đáp án:* Lần lượt **2** ký tự và **3** byte. Không thể dùng số ký tự để suy ra số byte nếu có Unicode ngoài ASCII.

### Bài 3: Kiểm tra chuỗi rỗng

Trong PostgreSQL, cột `full_name VARCHAR(120) NOT NULL` có thể nhận `''` hay `'   '` không? Cần gì nếu tên phải có nội dung?

*Đáp án:* Cả hai có thể được nhận nếu không có ràng buộc bổ sung. Có thể dùng `CHECK (char_length(btrim(full_name)) > 0)`, đồng thời quy định rõ cách xử lý khoảng trắng trong ứng dụng.

### Bài 4: Di chuyển SQL giữa các DBMS

Bạn mang lược đồ `VARCHAR(20)` từ PostgreSQL sang SQL Server rồi sang SQLite. Có thể tin rằng cả ba cùng cưỡng chế tối đa 20 ký tự Unicode không?

*Đáp án:* **Không.** PostgreSQL tính theo ký tự; SQL Server `VARCHAR(n)` tính theo byte; SQLite không tự dùng con số trong khai báo `VARCHAR(n)` để chặn chuỗi dài. Cần kiểm thử và bổ sung kiểu/ràng buộc tương ứng.

### Bài 5: Khoảng trắng cuối

Ứng dụng cho phép mã `'AB'` và `'AB '` như hai mã khác nhau. Có nên khai báo `CHAR(4)` mà không kiểm tra gì thêm?

*Đáp án:* **Không nên.** Padding và so sánh của `CHAR` có thể làm khoảng trắng cuối không được phân biệt theo kỳ vọng. Tốt hơn là định nghĩa quy tắc nhập liệu (ví dụ cấm dấu cách đầu/cuối), chọn kiểu phù hợp và kiểm thử collation/`UNIQUE`.

### Bài 6: Khi nào dùng `TEXT`?

Một hệ thống ghi nhận mô tả sự cố nhiều trang. Nhóm đặt `VARCHAR(50)` vì nghĩ chuỗi ngắn sẽ “truy vấn nhanh”. Quyết định này có hợp lý không?

*Gợi ý đáp án:* Không phù hợp với bản chất dữ liệu. Nên xem xét `TEXT` hoặc biến thể chuỗi dài của DBMS, kết hợp giới hạn API, tìm kiếm, chỉ mục chuyên dụng và chính sách lưu trữ. Hiệu năng phải được đo theo truy vấn thực tế, không suy từ tên kiểu.

## 16. Ghi nhớ

- **`CHAR(n)`** biểu diễn chuỗi độ dài cố định và thường có **padding bằng khoảng trắng**.
- **`VARCHAR(n)`** biểu diễn chuỗi độ dài biến đổi với **giới hạn khai báo**, không tự đệm thành `n` ký tự theo ngữ nghĩa thông thường.
- **`TEXT`** hoặc các kiểu chuỗi dài thích hợp khi nội dung khó dự đoán độ dài; phạm vi và giới hạn phụ thuộc DBMS.
- **`n` không có ý nghĩa đơn vị giống nhau trên mọi hệ:** có hệ đếm ký tự, có hệ đếm byte hoặc đơn vị mã hóa, có hệ không cưỡng chế số trong khai báo.
- **`NULL`, `''` và chuỗi chỉ có khoảng trắng** là những trường hợp cần phân biệt khi kiểm tra dữ liệu.
- **Character set và collation** ảnh hưởng cách lưu mã Unicode, đếm, so sánh, sắp xếp và áp dụng tính duy nhất.
- Chọn kiểu từ **quy tắc nghiệp vụ**, thêm khóa và ràng buộc phù hợp, rồi kiểm thử dữ liệu biên trên DBMS thực tế.

Hiểu đúng chuỗi cố định và chuỗi biến đổi giúp thiết kế bảng có nghĩa rõ ràng, tránh cắt mất dữ liệu, bảo vệ toàn vẹn bản ghi và giảm rủi ro khi chuyển đổi hoặc vận hành cơ sở dữ liệu.
