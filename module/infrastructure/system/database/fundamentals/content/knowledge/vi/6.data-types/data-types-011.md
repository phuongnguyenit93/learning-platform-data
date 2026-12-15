# Chuyển đổi kiểu tường minh, chuyển đổi ngầm và mất thông tin

> **Chương:** Kiểu dữ liệu · **Module:** `DATABASE_FUNDAMENTALS`  
> **Bối cảnh:** Học cách chuyển đổi dữ liệu an toàn trong hệ quản trị cơ sở dữ liệu, từ nhập liệu, truy vấn SQL đến tích hợp API, giao dịch và kho dữ liệu. Ví dụ SQL sử dụng **PostgreSQL**; quy tắc chuyển đổi giữa các hệ quản trị có thể khác nhau.

Một cột `quantity` được khai báo là `INTEGER` nhưng ứng dụng gửi lên chuỗi `"2"`. Một hệ thống nhận mã đơn `"000123"` rồi chuyển thành số `123`. Một màn hình lưu `12,50` thành số thực nhị phân và sau nhiều phép tính xuất hiện sai lệch nhỏ. Một thời gian `09:00` bị hiểu sai múi giờ và thành `02:00`. Cả bốn đều liên quan đến **chuyển đổi kiểu dữ liệu (type conversion)**, nhưng có rủi ro và cách xử lý khác nhau.

Trong thiết kế cơ sở dữ liệu, vấn đề không dừng ở câu hỏi *“hệ quản trị có chuyển được không?”*. Cần hỏi *“sau khi chuyển, giá trị có còn giữ đúng ý nghĩa nghiệp vụ, độ chính xác, thông tin gốc và các ràng buộc không?”*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuyển đổi tường minh** (explicit conversion/cast), **chuyển đổi ngầm** (implicit conversion/coercion) và **chuyển đổi khi gán vào cột** (assignment cast).
2. Sử dụng `CAST(... AS ...)` và cú pháp `::` trong PostgreSQL, nhận biết các phép chuyển không hợp lệ.
3. Giải thích vì sao chuyển đổi có thể **làm tròn, cắt ngắn, tràn miền, đổi cách biểu diễn, mất múi giờ hoặc mất độ chính xác**.
4. Nhận ra hậu quả của chuyển kiểu đối với phép cộng, chia, so sánh, `JOIN`, chỉ mục, `NULL` và logic ba giá trị.
5. Thiết kế quy trình kiểm tra dữ liệu trước khi ép kiểu từ API, tệp CSV và hệ thống khác.
6. Áp dụng nguyên tắc chuyển đổi an toàn khi thay đổi schema và kết nối dữ liệu với kho phân tích.
7. Lựa chọn cách biểu diễn phù hợp cho mã định danh, tiền, số lượng và thời điểm, thay vì để hệ thống tự suy đoán.

## 2. Kiểu nguồn, kiểu đích và ý nghĩa nghiệp vụ

Một phép chuyển kiểu có ít nhất ba yếu tố:

- **Giá trị nguồn:** ví dụ `"000123"`.
- **Kiểu nguồn và kiểu đích:** từ `TEXT` sang `INTEGER`.
- **Ngữ nghĩa cần giữ:** `"000123"` là mã khách hàng hay số lượng?

Nếu nguồn là **mã khách hàng**, `CAST('000123' AS INTEGER)` có thể chạy được, nhưng phép chuyển làm mất số 0 đầu. Nếu nguồn là **số lượng sáu chữ số**, chuyển sang số nguyên có thể hợp lý. Vì vậy, **chạy được về cú pháp không đồng nghĩa đúng về nghiệp vụ**.

| Trường | Dữ liệu ban đầu | Kiểu thích hợp | Lý do |
|---|---|---|---|
| `customer_code` | `"000123"` | `TEXT` | Mã cần giữ cách viết và số 0 đầu. |
| `quantity` | `"2"` từ form | `INTEGER` sau kiểm tra | Số đếm dùng để nhân/cộng và phải lớn hơn 0. |
| `unit_price_vnd` | `"250000"` | `NUMERIC(14,0)` hoặc số nguyên VND | Tiền cần biểu diễn chính xác và có quy tắc làm tròn. |
| `discount_rate` | `"0.1250"` | `NUMERIC(5,4)` | Tỷ lệ cần độ chính xác định trước, miền từ 0 đến 1. |
| `placed_at` | `"2026-12-15T09:30:00+07:00"` | `TIMESTAMPTZ` | Mốc thời gian tuyệt đối, đầu vào có offset. |
| `birth_date` | `"1997-06-15"` | `DATE` | Ngày lịch, không cần thời điểm và múi giờ. |
| `phone` | `"+84901234567"` | `TEXT` | Định danh liên lạc, không dùng cho số học. |

Một kiểu dữ liệu mô tả **khả năng biểu diễn**, còn quy tắc nghiệp vụ quyết định **giá trị được phép nhận**. Ví dụ `INTEGER` cho phép số âm, nhưng `quantity` của dòng đơn hàng lại cần `CHECK (quantity > 0)`. Khi chuyển kiểu, cả hai lớp kiểm tra đều quan trọng.

## 3. Ba cơ chế chuyển đổi cần phân biệt

### 3.1. Chuyển đổi tường minh: lập trình viên yêu cầu

Chuyển đổi tường minh diễn ra khi câu lệnh nêu rõ kiểu đích. Trong PostgreSQL, hai cách phổ biến là `CAST` (cú pháp SQL chuẩn) và `::` (cú pháp PostgreSQL):

```sql
SELECT CAST('42' AS INTEGER) AS quantity_a,
       '42'::INTEGER AS quantity_b;

SELECT CAST('12.50' AS NUMERIC(8,2)) AS exact_amount;

SELECT CAST('2026-12-15' AS DATE) AS order_date;

SELECT 'false'::BOOLEAN AS enabled;
```

Hai biểu thức `CAST('42' AS INTEGER)` và `'42'::INTEGER` tương đương trong ví dụ. Cách `CAST` thuận tiện hơn khi viết SQL muốn tương thích nhiều hệ quản trị; `::` gọn, nhưng đặc trưng của PostgreSQL.

**Chuyển kiểu tường minh không luôn an toàn**. Nó chỉ nói rằng người viết đã chỉ định phép chuyển. Ví dụ:

```sql
SELECT '000123'::INTEGER AS customer_code_as_integer;
-- Kết quả: 123; mất ba chữ số 0 ở đầu.
```

Cột mã khách hàng nên giữ `TEXT` dù phép chuyển trên không báo lỗi.

### 3.2. Chuyển đổi ngầm: hệ quản trị tự suy ra kiểu

Hệ quản trị phải xác định kiểu khi thực hiện toán tử, so sánh hay lời gọi hàm. Nó có thể **tự chọn phép chuyển được cho phép trong ngữ cảnh đó**, chẳng hạn khi kết hợp hai kiểu số tương thích.

```sql
SELECT 10 + 2.5 AS total;
-- Kết quả: 12.5 (biểu thức số nguyên kết hợp literal thập phân).

SELECT pg_typeof(10 + 2.5) AS resolved_type;
-- Trong PostgreSQL: numeric.

SELECT 1 + '2' AS total_from_unknown_literal;
-- Trong PostgreSQL: 3; literal '2' chưa được gắn kiểu TEXT,
-- nên có thể được suy ra thành kiểu phù hợp với toán tử cộng.
```

Điểm dễ nhầm: **literal SQL chưa định kiểu** như `'2'` khác với **một cột được khai báo `TEXT`** hoặc tham số ứng dụng đã được ràng buộc kiểu `TEXT`:

```sql
SELECT 1 + '2'::TEXT;
-- LỖI CÓ CHỦ ĐÍCH: PostgreSQL không có toán tử cộng INTEGER + TEXT.
```

Vì vậy, không thể kết luận “PostgreSQL tự chuyển mọi chuỗi sang số” từ ví dụ `1 + '2'`. Quy tắc chọn toán tử, chọn hàm và các phép chuyển ngầm phụ thuộc **DBMS, kiểu đối số và ngữ cảnh**.

### 3.3. Chuyển đổi khi gán (assignment coercion)

Một phép chuyển khác diễn ra khi hệ quản trị nhận giá trị đưa vào cột có kiểu đích đã khai báo:

```sql
CREATE TEMP TABLE demo_assignment (
    quantity INTEGER NOT NULL
);

INSERT INTO demo_assignment(quantity) VALUES (1.6);

SELECT quantity FROM demo_assignment;
-- PostgreSQL lưu INTEGER 2 (giá trị NUMERIC được làm tròn khi chuyển).
```

Nếu nghiệp vụ cấm số lượng phân số, việc lưu thành `2` **không phải xử lý đúng**. Ứng dụng phải phát hiện và từ chối `1.6` **trước khi** hệ quản trị chuyển sang `INTEGER`.

Trong bài học này, ba khái niệm cần nhớ là:

| Cơ chế | Ai chọn kiểu đích? | Ví dụ | Điểm cần kiểm soát |
|---|---|---|---|
| **Explicit cast** | Người viết SQL | `CAST(raw_value AS INTEGER)` | Mất dữ liệu dù cú pháp hợp lệ. |
| **Implicit cast** | Hệ quản trị, theo toán tử/biểu thức | `10 + 2.5` | Quy tắc suy luận kiểu có thể khác DBMS. |
| **Assignment cast** | Kiểu của cột/đích gán | Đưa `1.6` vào cột `INTEGER` | Hệ quản trị có thể làm tròn hoặc báo lỗi. |

**Lưu ý:** không phải mọi cặp kiểu đều có phép chuyển ngầm hay phép chuyển khi gán; một số chỉ có thể chuyển tường minh, một số không thể chuyển trực tiếp.

## 4. Nhìn luồng chuyển kiểu từ API tới database

Trong ứng dụng bán hàng, một giá trị đi qua nhiều ranh giới:

```mermaid
flowchart LR
    A["HTTP/CSV<br/>chuỗi đầu vào"] --> B["Kiểm tra định dạng và ngữ nghĩa"]
    B -->|Hợp lệ| C["Chuyển kiểu tường minh<br/>trong ứng dụng/SQL"]
    B -->|Sai miền| X["Trả lỗi kèm lý do"]
    C --> D[("Database<br/>cột có kiểu + ràng buộc")]
    D --> E["Kết quả SQL / API"]
    E --> F["Ứng dụng hoặc kho dữ liệu<br/>có kiểu đích riêng"]
```

Ví dụ một API nhận:

```json
{
  "customerCode": "000123",
  "quantity": "2",
  "unitPriceVnd": "250000",
  "orderedAt": "2026-12-15T09:30:00+07:00"
}
```

Một quá trình xử lý hợp lý là:

1. Giữ `customerCode` dưới dạng **chuỗi**; kiểm tra độ dài và quy tắc định danh.
2. Kiểm tra `quantity` có đúng định dạng **số nguyên dương**; chuyển sang kiểu nguyên có phạm vi phù hợp.
3. Kiểm tra `unitPriceVnd` là một **số tiền VND nguyên không âm** theo hợp đồng dữ liệu; dùng biểu diễn chính xác.
4. Phân tích `orderedAt` là thời điểm có offset hợp lệ; không tự đoán múi giờ.
5. Gửi các giá trị đã kiểm tra thành **tham số truy vấn có kiểu phù hợp**, đồng thời giữ ràng buộc ở database như lớp bảo vệ cuối.

Thao tác chuyển kiểu và thao tác **xác thực miền giá trị** là hai bước logic riêng. Phép `'0'::INTEGER` thành công, nhưng `quantity = 0` vẫn có thể là giá trị bị cấm.

## 5. Mất thông tin loại 1: thay đổi độ chính xác và làm tròn

### 5.1. Chuyển thập phân thành số nguyên

```sql
SELECT
    CAST(12.7 AS INTEGER) AS rounded_positive,
    CAST(-12.7 AS INTEGER) AS rounded_negative;
-- PostgreSQL: 13 và -13 khi chuyển từ NUMERIC sang INTEGER.
```

PostgreSQL làm tròn khi chuyển các giá trị thập phân kiểu `NUMERIC` sang kiểu nguyên trong ví dụ này. Không nên viết logic kinh doanh với giả định rằng “ép số thực sang số nguyên luôn bỏ phần thập phân”; nhiều ngôn ngữ hoặc DBMS có quy tắc khác.

Nếu mục tiêu thật sự là **bỏ phần phân số về phía 0**, hãy dùng một phép toán có tên và ý nghĩa rõ ràng:

```sql
SELECT trunc(12.7::NUMERIC)  AS truncated_positive,
       trunc(-12.7::NUMERIC) AS truncated_negative;
-- Kết quả: 12 và -12.
```

Nếu mục tiêu là làm tròn xuống hoặc lên, hãy xem `floor` và `ceil`. Khi liên quan đến tiền và thuế, chính sách làm tròn phải được xác định bởi nghiệp vụ, không để mặc quy tắc chuyển kiểu.

### 5.2. Đổi precision/scale của số thập phân

`NUMERIC(p,s)` có `p` là tổng số chữ số có nghĩa và `s` là số chữ số sau dấu thập phân trong phạm vi khai báo.

```sql
SELECT
    CAST(123.456 AS NUMERIC(6,2)) AS price_rounded,
    CAST(123.456 AS NUMERIC(6,3)) AS price_preserved;
-- Kết quả lần lượt: 123.46 và 123.456.
```

Khi giảm scale từ 3 xuống 2, dữ liệu bị **làm tròn**. Đổi lại scale từ 2 lên 3 không khôi phục được chữ số ban đầu: `123.46` không cho biết nguồn từng là `123.455`, `123.456` hay giá trị nào khác đã bị làm tròn về cùng kết quả.

Phạm vi phần nguyên cũng quan trọng:

```sql
SELECT CAST(1234.56 AS NUMERIC(5,2));
-- LỖI CÓ CHỦ ĐÍCH: NUMERIC(5,2) chỉ có tối đa ba
-- chữ số phần nguyên, không chứa được 1234.56.
```

**Lỗi khi tràn precision** khác với **mất độ chính xác do làm tròn scale**. Hãy viết bài kiểm thử cho cả hai.

### 5.3. Số thực dấu phẩy động và tiền tệ

`REAL` / `DOUBLE PRECISION` là các kiểu số thực nhị phân **gần đúng**. Nhiều giá trị thập phân như 0,1 không thể biểu diễn chính xác bằng một số hữu hạn bit nhị phân.

```sql
SELECT
    (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
        = 0.3::DOUBLE PRECISION AS float_equal,
    (0.1::NUMERIC + 0.2::NUMERIC)
        = 0.3::NUMERIC AS numeric_equal;
-- PostgreSQL thông thường: float_equal = false, numeric_equal = true.
```

Các phép tính trên kiểu số thực gần đúng có thể cho kết quả khác một giá trị thập phân lý tưởng sau nhiều thao tác hoặc khi so sánh bằng chính xác. Đối với giá tiền, tỷ giá hoặc số thuế cần đối soát, cân nhắc **`NUMERIC`/`DECIMAL`** hoặc số nguyên ở đơn vị tiền nhỏ nhất, kèm quy tắc làm tròn rõ ràng.

Không có nghĩa `DOUBLE PRECISION` là “sai” trong mọi tình huống: đây là lựa chọn tự nhiên cho đo đạc hoặc tính toán cho phép sai số đã định.

### 5.4. Số nguyên lớn chuyển sang số thực

Một số nguyên 64-bit có thể vượt phạm vi mà `DOUBLE PRECISION` biểu diễn **chính xác mọi số nguyên liên tiếp**. Ví dụ:

```sql
SELECT
    9007199254740993::BIGINT AS original_id,
    (9007199254740993::BIGINT)
        ::DOUBLE PRECISION::BIGINT AS id_after_round_trip;
-- original_id = 9007199254740993
-- id_after_round_trip = 9007199254740992
```

Đây là chuyển đổi **có thể chạy nhưng không đảo ngược đúng**. Với ID, số liệu tài chính rất lớn hoặc bộ đếm cần chính xác tuyệt đối, tránh đường đi qua kiểu số thực không đủ chính xác.

Một rủi ro tương tự xảy ra khi gửi `BIGINT` qua JSON để trình duyệt JavaScript đọc thành `Number`: số nguyên lớn hơn `2^53 - 1` có thể mất độ chính xác. Khi cần, hợp đồng API nên biểu diễn ID lớn thành **chuỗi**.

## 6. Mất thông tin loại 2: cắt ngắn văn bản và mã định danh

### 6.1. Mã chữ số khác số lượng

```sql
SELECT
    '000123'::INTEGER AS numeric_value,
    ('000123'::INTEGER)::TEXT AS round_trip_text;
-- Kết quả: 123 và '123'.
```

Nhìn từ toán học, 000123 và 123 có cùng giá trị số. Nhưng trong hệ thống bán hàng, mã khách `000123` và `123` có thể là hai quy tắc định danh khác nhau. Khi chuyển sang số, **độ dài và số 0 đầu không còn phục hồi được**.

Số điện thoại, mã bưu chính, SKU, số tài khoản, mã vận đơn và mã giao dịch bên ngoài thường nên lưu bằng **kiểu chuỗi**. Đừng chọn kiểu số chỉ vì giá trị chỉ chứa các chữ số.

### 6.2. Chuyển chuỗi sang kiểu có giới hạn độ dài

Trong PostgreSQL, một **phép cast tường minh** sang `VARCHAR(n)` có thể **cắt ngắn** phần vượt quá giới hạn:

```sql
SELECT CAST('ABCDEFG' AS VARCHAR(4)) AS truncated_code;
-- Kết quả: 'ABCD' (mất 'EFG').
```

Ngược lại, việc ghi chuỗi vượt giới hạn vào một cột `VARCHAR(4)` thông thường sẽ **báo lỗi** (trừ các ngoại lệ theo quy tắc của kiểu chuỗi, chẳng hạn phần vượt chỉ gồm khoảng trắng). Hai hành vi này có thể khác nhau vì **ngữ cảnh chuyển đổi khác nhau**.

```sql
CREATE TEMP TABLE demo_codes (code VARCHAR(4));

INSERT INTO demo_codes(code) VALUES ('ABCDEFG');
-- LỖI CÓ CHỦ ĐÍCH: vượt độ dài cột.

INSERT INTO demo_codes(code)
VALUES (CAST('ABCDEFG' AS VARCHAR(4)));
-- Có thể lưu 'ABCD' vì cắt ngắn đã xảy ra trước khi gán.
```

Ví dụ thứ hai cho thấy không nên cho phép ứng dụng “khắc phục” mã quá dài bằng một lệnh cast tùy tiện. Hãy xác định **giới hạn nghiệp vụ** và từ chối đầu vào không hợp lệ trước khi mất thông tin.

### 6.3. Văn bản có dấu và chuẩn hóa

Một biến đổi không nhất thiết là `CAST` để gây mất dữ liệu. Ví dụ **xóa dấu tiếng Việt**, chuyển mọi ký tự thành chữ thường, cắt khoảng trắng hoặc chuẩn hóa Unicode có thể làm thay đổi biểu diễn và đôi khi nhập nhằng định danh.

- Với tên hiển thị: cần giữ bản gốc đúng chính tả, có thể tạo thêm trường tìm kiếm được chuẩn hóa.
- Với email hoặc mã do đối tác cấp: cần quy tắc rõ về chữ hoa–thường, khoảng trắng và ký tự Unicode.
- Với dữ liệu liên quan pháp lý: lưu dạng gốc nếu có yêu cầu truy vết.

**Chuyển `TEXT` sang `VARCHAR`, đổi collation hay chuẩn hóa chuỗi** phải dựa trên miền dữ liệu và yêu cầu, không vì mong muốn “đồng nhất hóa” mọi giá trị.

## 7. Mất thông tin loại 3: thời điểm, ngày lịch và múi giờ

Có ba khái niệm thường bị nhập làm một:

- **`DATE`:** ngày lịch, ví dụ sinh nhật `1997-06-15`.
- **`TIMESTAMP WITHOUT TIME ZONE`:** giờ địa phương chưa chỉ rõ múi giờ, ví dụ cuộc họp lúc 09:00.
- **`TIMESTAMPTZ`:** một thời điểm tuyệt đối, được diễn giải/hiển thị theo múi giờ.

### 7.1. Chuyển thời điểm sang ngày có thể mất giờ

```sql
SELECT
    TIMESTAMP '2026-12-15 09:30:45'::DATE AS only_date;
-- Kết quả: 2026-12-15; giờ, phút, giây không còn trong giá trị mới.
```

Đó là phép chuyển hợp lý khi muốn báo cáo “đơn được tạo vào ngày nào”, nhưng **không hợp lý khi thay thế hẳn cột thời điểm gốc** nếu cần truy vết chính xác.

### 7.2. Chuyển `TIMESTAMP` sang `TIMESTAMPTZ` cần ngữ cảnh

Một giá trị `TIMESTAMP '2026-12-15 09:30:00'` tự nó không chỉ rõ 09:30 ở Hà Nội, Tokyo hay London. Khi cast sang `TIMESTAMPTZ`, PostgreSQL dùng **múi giờ của phiên** để diễn giải nếu chưa có múi giờ xác định.

Khi biết ý nghĩa nghiệp vụ là “09:30 tại Việt Nam”, nên biểu diễn rõ múi giờ:

```sql
SELECT
    (TIMESTAMP '2026-12-15 09:30:00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AT TIME ZONE 'UTC' AS utc_clock_time;
-- Kết quả: 2026-12-15 02:30:00 (kiểu TIMESTAMP không kèm múi giờ).
```

Mốc thời gian là một; cách hiển thị khác nhau. `TIMESTAMPTZ` trong PostgreSQL **không lưu nguyên tên múi giờ ban đầu**. Nếu cần biết lịch hẹn thuộc vùng nào, lưu thêm tên múi giờ IANA thích hợp.

### 7.3. Từ một instant sang ngày phụ thuộc múi giờ

Giả sử đơn được tạo lúc `2026-12-15 00:15:00+07:00`. Ở giờ Việt Nam, đơn thuộc ngày 15/12. Ở UTC, nó là `2026-12-14 17:15:00`, thuộc ngày 14/12.

```sql
SELECT
    (TIMESTAMPTZ '2026-12-15 00:15:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE AS date_in_vietnam,
    (TIMESTAMPTZ '2026-12-15 00:15:00+07'
        AT TIME ZONE 'UTC')::DATE AS date_in_utc;
-- Lần lượt: 2026-12-15 và 2026-12-14.
```

Không được tính doanh thu “theo ngày” mà không xác định **ngày theo múi giờ nào**. Đổi thời điểm sang ngày quá sớm trong pipeline có thể khiến các báo cáo ở nhiều múi giờ không thể tái lập từ dữ liệu đã mất phần giờ.

### 7.4. Ép chuỗi thành ngày phải xác định định dạng

```sql
SELECT DATE '2026-12-15' AS unambiguous_date;
-- Ngày lịch rõ ràng trong cú pháp ISO.
```

Chuỗi `'15/12/2026'` có thể được diễn giải hoặc từ chối khác nhau tùy `DateStyle` và DBMS. Những dữ liệu không hợp lệ như ngày 30/02 phải bị phát hiện, không nên tự sửa bằng suy đoán. Trong API và luồng ETL, quy định định dạng ISO 8601 cùng quy tắc offset/múi giờ; kiểm tra lịch thật trước khi ghi.

## 8. Mất thông tin loại 4: chuỗi số và quy ước vùng miền

Một chuỗi số không phải lúc nào cũng có ý nghĩa giống nhau giữa các hệ thống:

| Chuỗi đầu vào | Có thể được hiểu là | Rủi ro |
|---|---|---|
| `"1,234"` | 1.234 hoặc 1234, tùy locale | Nhầm dấu thập phân và phân tách hàng nghìn. |
| `"300.000"` | 300.000 hoặc 300.000 VND trong cách viết phổ biến tại Việt Nam (300 nghìn) | Parser số của SQL có thể đọc là 300, chênh 1.000 lần. |
| `"12,5%"` | 12,5 phần trăm | Không thể cast thẳng thành `NUMERIC` nếu còn ký tự `%` và quy ước địa phương. |
| `" 42 "` | Có khoảng trắng quanh số | Cần chính sách trim rõ ràng. |
| `"N/A"` | Không áp dụng/không có dữ liệu | Không phải một số; không tự biến thành 0. |

Ví dụ PostgreSQL:

```sql
SELECT
    '300.000'::NUMERIC AS sql_interpretation,
    '300000'::NUMERIC AS intended_vnd;
-- sql_interpretation = 300.000 (giá trị toán học 300)
-- intended_vnd = 300000.
```

Người Việt thường dùng dấu chấm để nhóm hàng nghìn khi trình bày tiền, nhưng chuỗi `'300.000'` theo cú pháp số thập phân PostgreSQL là **ba trăm**. Đây là ví dụ kinh điển của **lỗi dữ liệu đúng cú pháp nhưng sai ngữ nghĩa**.

Giải pháp: quy định **hợp đồng định dạng máy đọc** cho API/CSV (ví dụ `300000` VND hoặc `300000.00` khi nghiệp vụ cần phần lẻ), chỉ định locale cho dữ liệu giao diện, và tách thao tác **format để hiển thị** khỏi thao tác **parse để lưu**.

## 9. Chuyển kiểu và toán tử: khác biệt ngay cả khi không dùng `CAST`

### 9.1. Chia hai số nguyên

```sql
SELECT
    10 / 4 AS integer_division,
    10::NUMERIC / 4 AS decimal_division;
-- Trong PostgreSQL: 2 và 2.500000...
```

Hai toán hạng nguyên dẫn tới phép chia nguyên, nên mất phần thập phân trước khi giá trị được gán nơi khác. Việc **đổi kiểu đích của cột nhận kết quả sau phép chia** có thể đã quá muộn.

```sql
SELECT (10 / 4)::NUMERIC(10,2) AS too_late,
       10::NUMERIC(10,2) / 4 AS correct_ratio;
-- too_late = 2.00; correct_ratio = 2.500000...
```

Muốn tỷ lệ có phần lẻ, chuyển ít nhất một toán hạng sang kiểu có phép chia thập phân **trước phép toán**.

### 9.2. So sánh chuỗi và so sánh số

```sql
SELECT
    '10'::TEXT < '2'::TEXT AS text_order,
    10::INTEGER < 2::INTEGER AS number_order;
-- Có thể nhận text_order = true theo thứ tự từ điển,
-- number_order = false.
```

Kết quả so sánh văn bản phụ thuộc quy tắc collation của database, nên không dùng thứ tự chuỗi làm quy tắc sắp xếp số học. Để đảm bảo đúng miền và sort, lưu số đếm dưới dạng số, lưu mã dưới dạng chuỗi.

### 9.3. Chuyển kiểu trên cột có thể làm truy vấn đắt hơn

Giả sử `orders.order_id` có kiểu `BIGINT` với chỉ mục khóa chính:

```sql
-- Không nên ép cột chỉ để so với input dạng chuỗi:
SELECT *
FROM orders
WHERE order_id::TEXT = '1001';

-- Chuyển input sang kiểu đúng, giữ cột nguyên bản:
SELECT *
FROM orders
WHERE order_id = 1001::BIGINT;
```

Biểu thức ép kiểu trên cột có thể khiến hệ quản trị không dùng được **chỉ mục B-tree thông thường** như mong muốn, trừ khi có chiến lược chỉ mục biểu thức phù hợp. Ngoài ra, nếu mỗi truy vấn đều cần ép cột, có thể đã chọn sai kiểu từ đầu hoặc chưa thống nhất hợp đồng API.

Tương tự, thay vì `WHERE ordered_at::DATE = ...` trên cột thời điểm có chỉ mục, thường nên dùng khoảng **[đầu ngày, đầu ngày kế tiếp)** theo múi giờ nghiệp vụ:

```sql
SELECT *
FROM orders
WHERE ordered_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND ordered_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07';
```

### 9.4. `JOIN` và khóa ngoại cần thống nhất kiểu

Nếu `customers.customer_id` là `BIGINT` còn dữ liệu nhập đơn từ đối tác chứa `customer_id` dưới dạng `TEXT`, hãy **chuẩn hóa và kiểm tra ở vùng nhập liệu** rồi chuyển sang kiểu khóa phù hợp. Tránh giải quyết bằng `customers.customer_id::TEXT = staging.customer_id` trong mọi truy vấn.

Cơ sở dữ liệu quan hệ còn cần `FOREIGN KEY` bảo đảm tham chiếu. Một phép chuyển tự động sai có thể nối dữ liệu đến khách hàng khác hoặc không nối được, đặc biệt với mã có số 0 đầu và mã chữ–số.

## 10. Chuyển kiểu và `NULL`, `CASE`, `COALESCE`

### 10.1. `NULL` không phải số 0 hay chuỗi rỗng

```sql
SELECT
    NULL::INTEGER + 1 AS unknown_sum,
    NULL::INTEGER IS NULL AS is_missing;
-- unknown_sum = NULL; is_missing = true.
```

`NULL` là dấu hiệu thiếu hoặc không biết dữ liệu. Không được tự chuyển mọi `NULL` thành 0 chỉ để tính tổng, vì “chưa biết số tiền” và “số tiền bằng 0” có thể dẫn đến quyết định khác nhau.

Một số hàm có thể dùng `COALESCE` để trình bày:

```sql
SELECT COALESCE(phone_e164, '(chưa có)') AS phone_display
FROM customers;
```

Đây là **giá trị hiển thị**, không nên ghi ngược `'(chưa có)'` vào cột chứa số điện thoại nếu nghiệp vụ muốn dùng `NULL` cho tình huống thiếu dữ liệu.

### 10.2. Biểu thức nhiều nhánh phải thống nhất kiểu đầu ra

`CASE` và `COALESCE` cần xác định một kiểu kết quả phù hợp giữa các nhánh. Nếu một nhánh trả `INTEGER`, nhánh còn lại trả văn bản không phải số, truy vấn có thể thất bại do cố chuyển giá trị văn bản sang số.

```sql
SELECT CASE
           WHEN 2 > 1 THEN 200
           ELSE 'N/A'
       END;
-- LỖI CÓ CHỦ ĐÍCH trong PostgreSQL:
-- giá trị chữ 'N/A' không thể chuyển sang kiểu số mà biểu thức suy ra.
```

Nếu mục tiêu là **trình bày văn bản**, hãy yêu cầu kiểu `TEXT` rõ ràng:

```sql
SELECT CASE
           WHEN 2 > 1 THEN 200::TEXT
           ELSE 'N/A'
       END AS display_value;
-- '200'
```

**Quy tắc:** giá trị dùng để tính toán nên giữ đúng kiểu số/ngày; chỉ chuyển sang chuỗi ở **ranh giới hiển thị**. Không lưu hỗn hợp `'N/A'` và số trong cùng cột tiền hay số lượng.

## 11. Đặt ràng buộc để phát hiện sai ngay ở nguồn

Có thể dùng kiểu phù hợp và ràng buộc để chặn dữ liệu sai, nhưng cần hiểu **thứ tự**: hệ quản trị phải chuyển giá trị sang kiểu cột, **sau đó** mới đánh giá nhiều ràng buộc trên giá trị đã chuyển.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL CHECK (unit_price_vnd >= 0),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);
```

Phần nào được bảo vệ?

- `quantity INTEGER NOT NULL CHECK(quantity > 0)`: số nguyên không rỗng, phải dương **sau khi chuyển**.
- `unit_price_vnd NUMERIC(14,0)`: số chính xác trong phạm vi precision/scale; **không bảo đảm đầu vào không có phần lẻ trước khi được làm tròn**.
- `ordered_at TIMESTAMPTZ`: lưu thời điểm; nhưng **múi giờ giả định của một chuỗi thiếu offset** vẫn là trách nhiệm của pipeline.
- `status CHECK`: chỉ cho một số trạng thái hợp lệ.
- `customer_code TEXT`: giữ mã định danh như văn bản; có thể bổ sung `UNIQUE`, `CHECK`, `FOREIGN KEY` tùy mô hình thực tế.

Giả sử dịch vụ gửi `quantity = 1.6`: ở PostgreSQL, giá trị có thể được chuyển thành `2` và **vẫn vượt qua `CHECK(quantity > 0)`**. Muốn từ chối số lượng phân số, cần kiểm tra giá trị **trước cast**, ở tầng nhận dữ liệu hoặc qua đường ingest có điều kiện.

**Tương tự:** nếu API nhận giá `249999.9` VND nhưng chính sách chỉ nhận VND nguyên, đừng trông chờ `NUMERIC(14,0)` tự báo lỗi. Lớp nghiệp vụ phải kiểm tra tính nguyên trước khi gán.

## 12. Nhập CSV và dữ liệu ngoài: dùng staging kiểu thô

Khi nhập dữ liệu từ CSV hoặc nhà cung cấp, định dạng có thể không đồng nhất. Ghi thẳng mọi chuỗi vào bảng nghiệp vụ bằng `CAST` trong một câu lệnh lớn dễ khiến **cả giao dịch thất bại** khi gặp dữ liệu bẩn.

Thay vào đó, dùng **staging table** để giữ bản gốc và đánh giá lỗi trước khi chuyển:

```sql
CREATE TEMP TABLE raw_order_import (
    row_no INTEGER PRIMARY KEY,
    external_order_code TEXT,
    quantity_raw TEXT,
    unit_price_raw TEXT,
    ordered_at_raw TEXT
);

INSERT INTO raw_order_import
    (row_no, external_order_code, quantity_raw, unit_price_raw,
     ordered_at_raw)
VALUES
    (1, '000123', '2', '300000', '2026-12-15T09:30:00+07:00'),
    (2, '000124', '1.5', '300000', '2026-12-15T09:31:00+07:00'),
    (3, '000125', '1', '300.000', '2026-12-15T09:32:00+07:00'),
    (4, '000126', 'N/A', '250000', '2026-12-15T09:33:00+07:00');
```

**Bước đầu: xác thực chuỗi số theo hợp đồng dữ liệu máy đọc.** Trong ví dụ, số lượng phải là số nguyên dương tối đa 9 chữ số, giá VND phải là số nguyên không âm tối đa 12 chữ số:

```sql
SELECT row_no, quantity_raw, unit_price_raw
FROM raw_order_import
WHERE quantity_raw IS NULL
   OR quantity_raw !~ '^[1-9][0-9]{0,8}$'
   OR unit_price_raw IS NULL
   OR unit_price_raw !~ '^(0|[1-9][0-9]{0,11})$'
ORDER BY row_no;
```

Truy vấn trả về các dòng **2, 3, 4**: số lượng phân số, giá có dấu chấm ngăn hàng nghìn theo thói quen hiển thị, và chuỗi `N/A` không phải số nguyên. Các miền cụ thể này là **giả định phục vụ bài học**, không phải quy tắc cho mọi cửa hàng.

**Bước tiếp theo: chuyển các dòng có giá trị số đã xác minh.**

```sql
SELECT
    row_no,
    external_order_code,  -- vẫn TEXT, giữ số 0 đầu
    quantity_raw::INTEGER AS quantity,
    unit_price_raw::NUMERIC(14,0) AS unit_price_vnd
FROM raw_order_import
WHERE quantity_raw ~ '^[1-9][0-9]{0,8}$'
  AND unit_price_raw ~ '^(0|[1-9][0-9]{0,11})$'
ORDER BY row_no;
```

Kết quả chỉ gồm dòng 1 với mã `000123`, số lượng `2` và giá `300000` VND. Với định dạng ngày giờ, còn phải **xác thực lịch thật, offset và khoảng chấp nhận được**; một regex đơn giản không chứng minh ngày hợp lệ. Phần thời gian cần parser có kiểm soát, kiểm tra lỗi rồi mới cast vào `TIMESTAMPTZ`.

### Vì sao cần giữ raw và báo cáo lỗi?

Dữ liệu thô giúp điều tra các trường hợp đã mất thông tin: nếu từng tự chuyển `"300.000"` thành 300 thì không có cách chắc chắn phục hồi giá gốc nếu raw đã bị xóa. Nên lưu **mã dòng, nguồn, thời điểm nhập, giá trị nguyên bản, lỗi cụ thể** theo chính sách lưu giữ và bảo mật.

Trong quy trình chuẩn, các bước là **raw → validate → normalize → cast → load → reconcile**. Đối soát số dòng, tổng tiền và giá trị biên trước/sau nạp giúp phát hiện mất thông tin dù thao tác SQL thành công.

## 13. Chuyển kiểu khi migration và thay đổi schema

Một hệ thống đã vận hành có thể phải đổi cột `unit_price_text TEXT` sang `NUMERIC(14,0)` hoặc `quantity SMALLINT` sang `INTEGER`. Đổi kiểu không chỉ là thay một dòng DDL.

### 13.1. Thứ tự an toàn của migration

1. **Khảo sát:** kiểm tra số bản ghi, giá trị `NULL`, chuỗi rỗng, sai định dạng, ngoại lệ và giá trị lớn nhất/nhỏ nhất.
2. **Định nghĩa chính sách chuyển:** dấu thập phân, quy tắc làm tròn, bản ghi bị từ chối, tiêu chí bảo toàn số 0 đầu và múi giờ.
3. **Thử chuyển trên bản dữ liệu kiểm thử:** lưu lại các trường hợp lỗi, tính tổng/đếm để đối soát.
4. **Chọn chiến lược thay đổi:** đổi cột trực tiếp nếu dữ liệu nhỏ và được phép khóa; hoặc thêm cột mới, backfill, đọc/ghi chuyển tiếp và chuyển ứng dụng có kiểm soát.
5. **Kiểm tra ràng buộc và chỉ mục:** không chỉ bảo đảm cast thành công mà còn duy trì `PK`, `FK`, `CHECK`, độ chọn lọc và hiệu năng truy vấn.
6. **Theo dõi sau triển khai:** số dòng thất bại, độ trễ, khóa, lỗi cast, kết quả báo cáo và khả năng rollback.

### 13.2. Ví dụ `ALTER ... TYPE ... USING`

```sql
-- Ví dụ cú pháp chuyển cột nếu dữ liệu đã được kiểm tra kỹ:
ALTER TABLE demo_prices
ALTER COLUMN price_text TYPE NUMERIC(14,0)
USING price_text::NUMERIC(14,0);
```

Đây là **cú pháp minh họa**, giả định bảng `demo_prices` có sẵn. Không nên chạy trực tiếp trước khi xem dữ liệu thực: một chuỗi `'N/A'` sẽ gây lỗi; `'300.000'` có thể được hiểu thành 300; giá có phần lẻ có thể bị làm tròn. Tùy DBMS, đổi kiểu trên bảng lớn có thể cần ghi lại dữ liệu và giữ khóa đáng kể.

Khi đổi kiểu làm thay đổi cách định dạng giá trị hoặc domain, ứng dụng cũ, API, worker, job ETL và kho dữ liệu có thể vẫn chờ kiểu ban đầu. Cần thiết kế **thời gian tương thích chuyển tiếp** chứ không chỉ sửa DDL.

### 13.3. Tránh ép kiểu qua đường vòng nguy hiểm

Không dùng một bước “chuyển mọi thứ sang `TEXT` rồi sang kiểu đích” như một quy tắc tổng quát. Cách đó có thể mất thông tin về thời gian, độ chính xác và cách biểu diễn (ví dụ số đã được làm tròn ở bước đầu).

Không đồng nhất **thông tin nghiệp vụ** và **định dạng hiển thị**: giá `300000` VND có thể hiển thị là “300.000 ₫”, nhưng chuỗi hiển thị không nên được coi là dữ liệu chuẩn để nhập lại.

## 14. Chuyển kiểu giữa ứng dụng, JSON và kho dữ liệu

Dữ liệu thường đi theo chuỗi:

**Database → API/JSON → ứng dụng web hoặc mobile → message queue → ETL/ELT → data warehouse.**

Mỗi lớp có hệ kiểu, giới hạn chính xác và cách biểu diễn ngày giờ riêng:

| Ranh giới | Rủi ro | Biện pháp |
|---|---|---|
| `BIGINT` trong DB → JSON number → JavaScript `Number` | ID lớn vượt số nguyên an toàn, bị làm tròn | Biểu diễn ID lớn dưới dạng chuỗi theo hợp đồng API hoặc dùng kiểu số nguyên lớn phù hợp. |
| `NUMERIC(14,2)` → kiểu `FLOAT` của SDK | Sai số khi tính tiền | Truyền số thập phân dưới dạng chuỗi có quy tắc hoặc số nguyên đơn vị tiền nhỏ nhất; dùng thư viện decimal khi tính. |
| `TIMESTAMPTZ` → chuỗi giờ địa phương không offset | Mất thông tin múi giờ, sai ngày báo cáo | Dùng ISO 8601 có offset/UTC và lưu zone khi cần. |
| Mã `'000123'` → số trong CSV/Excel → text | Mất số 0 đầu, có thể biến mã dài thành ký pháp khoa học | Cố định cột mã dưới dạng chuỗi, kiểm tra sau xuất/nhập. |
| `NULL` → `0` ở ETL | Biến “chưa biết” thành “bằng 0” | Lưu chính sách xử lý thiếu dữ liệu và gắn cờ chất lượng. |
| `TEXT` → chuỗi đã chuẩn hóa/không dấu | Có thể không khôi phục được tên gốc | Giữ nguyên bản và trường tìm kiếm riêng nếu cần. |

Ví dụ JavaScript minh họa rủi ro ID lớn:

```javascript
const unsafe = JSON.parse('{"orderId":9007199254740993}');
console.log(unsafe.orderId); // 9007199254740992 ở JavaScript Number

const safe = JSON.parse('{"orderId":"9007199254740993"}');
console.log(safe.orderId);   // "9007199254740993": giữ nguyên định danh
```

**Kho dữ liệu** cũng cần định nghĩa số tiền, múi giờ, dữ liệu trễ và kiểu đo lường. Dữ liệu đã mất độ chính xác ở API hoặc ETL sẽ không tự được phục hồi khi nạp vào một kiểu `DECIMAL` trong kho dữ liệu.

## 15. Những lỗi phổ biến và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chuyển mã `'000123'` sang `INTEGER` | Mất số 0 đầu | Giữ mã là `TEXT`, kiểm tra đúng định dạng. |
| Coi `CAST` luôn an toàn vì không báo lỗi | Làm tròn, cắt ngắn hoặc đổi nghĩa | Kiểm tra tính không mất mát và đối soát dữ liệu. |
| Đặt tiền vào `DOUBLE PRECISION` rồi so sánh bằng tuyệt đối | Sai số nhị phân | Dùng `NUMERIC`/`DECIMAL` hoặc số nguyên tiền nhỏ nhất. |
| Đưa `1.6` vào cột `INTEGER` rồi chỉ dùng `CHECK(quantity > 0)` | Có thể lưu `2` thay vì từ chối | Kiểm tra tính nguyên trước cast. |
| Chuyển `TIMESTAMPTZ` thành `DATE` trước khi chốt múi giờ | Lệch ngày tổng hợp | Tính ngày trong múi giờ nghiệp vụ, giữ timestamp gốc. |
| Dùng `WHERE numeric_col::TEXT = ...` | Không dùng chỉ mục hiện có như mong đợi | Chuyển tham số sang kiểu cột, đánh giá kế hoạch truy vấn. |
| Giấu thiếu dữ liệu bằng `COALESCE(x, 0)` ở nguồn | “Chưa biết” thành số 0 | Giữ `NULL` nếu có nghĩa; chỉ thay ở lớp hiển thị/tổng hợp được định nghĩa. |
| Chuyển chuỗi `'300.000'` thành số rồi cho là 300.000 đồng | Sai đơn vị/locale | Quy định định dạng máy đọc và parser theo locale. |
| Dùng `FLOAT` trung gian cho `BIGINT` ID | Mất độ chính xác | Truyền số nguyên lớn an toàn hoặc chuỗi. |
| Thay kiểu cột trên production mà chưa khảo sát | Lỗi hàng loạt, khóa, kết quả sai | Profiling, migration kiểm soát, backfill và đối soát. |

Một lỗi ép kiểu có thể tạo **dữ liệu sai nhưng hợp lệ theo ràng buộc**, đây thường là trường hợp nguy hiểm nhất vì DBMS không tự biết ý nghĩa ban đầu. Cần kiểm thử từ trường hợp thông thường đến **giá trị biên, định dạng lạ và dữ liệu sai**.

## 16. Bài tập thực hành có đáp án

### Bài 1 — Nhận diện tường minh và ngầm

Xét:

```sql
SELECT CAST('25' AS INTEGER) + 5 AS a;
SELECT 25 + 5.5 AS b;
```

Phép nào có cast tường minh? Phép nào cần hệ quản trị suy ra kiểu kết quả?

**Đáp án:** `CAST('25' AS INTEGER)` là tường minh. Biểu thức `25 + 5.5` cần PostgreSQL giải quyết kiểu toán hạng và kết quả; literal thập phân và số nguyên được kết hợp theo quy tắc toán tử, thông thường ra `NUMERIC`.

### Bài 2 — Số lượng phân số

Một request gửi `quantity = '1.8'` và ứng dụng chuyển giá trị thành `INTEGER` trước khi lưu. Vì sao việc thấy `2` trong database vẫn là lỗi?

**Đáp án:** Nghiệp vụ yêu cầu số lượng chiếc là **số nguyên do người dùng nhập**, nhưng `1.8` không hợp lệ. Làm tròn thành `2` biến yêu cầu của người dùng thành ý định khác. Phải từ chối tại bước kiểm tra đầu vào.

### Bài 3 — Chia số nguyên

Kết quả của hai biểu thức sau trong PostgreSQL là gì?

```sql
SELECT 7 / 2 AS a,
       7::NUMERIC / 2 AS b;
```

**Đáp án:** `a = 3` (chia nguyên); `b = 3.5` (chia thập phân). Đổi `a` thành `NUMERIC` sau khi chia không lấy lại được phần 0.5.

### Bài 4 — Mã có số 0 đầu

Bạn nhận `external_payment_id = '000045'`. Vì sao không nên ép về `BIGINT` dù cú pháp cho phép?

**Đáp án:** Đây là mã đối tác, không phải đại lượng. Chuyển số làm mất số 0 đầu và có thể khiến không đối chiếu được mã trả về từ cổng thanh toán. Dùng `TEXT` và giữ nguyên biểu diễn theo hợp đồng.

### Bài 5 — Phân biệt ngày theo múi giờ

Một đơn được tạo lúc `2026-12-15T00:15:00+07:00`. Báo cáo theo ngày UTC và báo cáo theo ngày tại Việt Nam gán đơn vào ngày nào?

**Đáp án:** Ngày UTC là **14/12/2026**, còn theo giờ Việt Nam là **15/12/2026**. Không có một “ngày của đơn” duy nhất nếu chưa chốt múi giờ nghiệp vụ.

### Bài 6 — Ép tiền theo locale

Một hệ thống nhận chuỗi `'300.000'` là giá ba trăm nghìn đồng. Nếu trực tiếp `'300.000'::NUMERIC` trong PostgreSQL, có chuyện gì?

**Đáp án:** Giá trị toán học nhận được là **300**, sai 1.000 lần so với ý định 300.000 VND. Phải xác định và chuẩn hóa format theo nguồn trước khi cast.

### Bài 7 — `NULL` và dữ liệu thiếu

Tại sao thay mọi `NULL` của `refund_amount_vnd` bằng 0 trong giai đoạn nạp dữ liệu có thể nguy hiểm?

**Đáp án:** `NULL` có thể nghĩa là **chưa xử lý hoặc chưa biết kết quả hoàn tiền**; `0` nghĩa là **biết rõ số tiền hoàn bằng 0**. Thay không điều kiện sẽ che giấu trạng thái thiếu dữ liệu và làm sai báo cáo.

### Bài 8 — Cast và chỉ mục

Bảng `orders` có khóa chính `order_id BIGINT`. Viết truy vấn so khớp ID `1001` sao cho không phải ép cột sang `TEXT`.

**Đáp án:**

```sql
SELECT *
FROM orders
WHERE order_id = 1001::BIGINT;
```

Truy vấn để cột giữ kiểu `BIGINT` và thuận lợi cho chỉ mục đã tạo trên khóa chính.

### Bài 9 — Migration từ chuỗi

Cột `price_text` có `'120000'`, `'120.000'`, `'N/A'`. Có nên chạy ngay `ALTER COLUMN price_text TYPE NUMERIC USING price_text::NUMERIC` không?

**Đáp án:** Không. `'120.000'` sẽ được hiểu là 120 theo số thập phân, `'N/A'` gây lỗi và `'120000'` mới hợp lệ. Cần khảo sát nguồn, xác định locale, xử lý trường hợp không có dữ liệu, chuẩn hóa và đối soát trước khi đổi kiểu.

### Bài 10 — JSON và ID lớn

Tại sao JSON chứa `{"id":9007199254740993}` có thể nguy hiểm khi tiêu thụ bằng JavaScript dù PostgreSQL lưu ID gốc bằng `BIGINT`?

**Đáp án:** JavaScript `Number` chỉ bảo đảm số nguyên chính xác liên tiếp đến `2^53 - 1`; ID lớn có thể bị làm tròn khi parse JSON. Quy ước truyền ID dưới dạng chuỗi hoặc dùng cơ chế biểu diễn số nguyên lớn phù hợp từ đầu đến cuối.

## 17. Checklist trước khi ép kiểu trong hệ thống thật

Trước mỗi phép chuyển đổi, hãy trả lời:

1. **Ngữ nghĩa:** giá trị là số học, mã, tiền, thời điểm hay văn bản?
2. **Kiểu nguồn và đích:** có khác về phạm vi, precision, scale, byte/ký tự hay múi giờ không?
3. **Quy tắc chuyển:** làm tròn, cắt ngắn, giới hạn miền, xử lý chuỗi lỗi, trim và `NULL` thế nào?
4. **Khả năng mất mát:** phép chuyển có bảo toàn thông tin gốc không; có cần lưu bản raw để kiểm tra/đối soát?
5. **Thứ tự thao tác:** chuyển trước hay sau tính toán? Cast sau phép chia nguyên có thể đã quá muộn.
6. **Ràng buộc:** dữ liệu sau cast có thể hợp lệ về kiểu nhưng sai nghiệp vụ không?
7. **Hiệu năng:** cast có được thực hiện trên cột trong `WHERE`/`JOIN`, ảnh hưởng đến chỉ mục không?
8. **Tích hợp:** API, JSON, queue, report, kho dữ liệu có cùng miền, đơn vị tiền và múi giờ không?
9. **Giá trị biên:** đã thử 0, âm, số lớn, số lẻ, Unicode, ngày không hợp lệ, offset, chuỗi rỗng và `NULL` chưa?
10. **Khôi phục:** nếu phát hiện sai, còn giá trị gốc, log chuyển đổi và phương án sửa không?

## 18. Ghi nhớ cốt lõi

**Chuyển đổi tường minh** yêu cầu kiểu đích rõ ràng qua `CAST` hoặc `::`; **chuyển đổi ngầm** do hệ quản trị lựa chọn trong một số biểu thức; **chuyển đổi khi gán** diễn ra khi giá trị được đưa vào cột có kiểu xác định. Cả ba đều có thể làm thay đổi dữ liệu hoặc báo lỗi, và quy tắc chi tiết phụ thuộc DBMS.

Điều nguy hiểm nhất là **mất thông tin mà không báo lỗi**: giá tiền bị làm tròn, `BIGINT` thành số thực gần đúng, mã mất số 0 đầu, văn bản bị cắt, ngày giờ bị bỏ mất múi giờ hoặc chuỗi tiền theo locale bị hiểu sai. Khi các giá trị này đã được dùng để tính tổng, cập nhật đơn hàng, chốt thanh toán hoặc nạp sang kho dữ liệu, hậu quả có thể lan rộng.

Trong **DATABASE_FUNDAMENTALS**, hãy xem chuyển đổi kiểu là một **bước có hợp đồng dữ liệu, xác thực miền, kiểm thử giá trị biên và đối soát**. Chỉ chấp nhận phép chuyển khi đã chứng minh nó giữ đúng ý nghĩa cần thiết, có chính sách rõ ràng cho trường hợp mất mát và phù hợp với khóa, ràng buộc, SQL, giao dịch, chỉ mục và quy trình vận hành hệ thống.
