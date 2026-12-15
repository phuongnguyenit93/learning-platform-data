# Ánh xạ kiểu dữ liệu, NULL, ngày giờ và độ chính xác giữa ứng dụng với cơ sở dữ liệu

> **Chương:** Kết nối ứng dụng  
> **Phạm vi:** DATABASE_FUNDAMENTALS — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao ánh xạ kiểu dữ liệu quan trọng?

Một ứng dụng đặt hàng nhận số tiền từ giao diện, chuyển thành kiểu dữ liệu trong ngôn ngữ lập trình, gửi qua driver database, lưu vào cột SQL rồi đọc lại để hiển thị. Nếu mỗi tầng hiểu giá trị theo cách khác nhau, dữ liệu có thể sai dù câu SQL chạy thành công.

Một số lỗi thường gặp:

- Số tiền 19.99 được lưu bằng kiểu dấu phẩy động và khi tính toán xuất hiện sai số nhị phân.
- Mã định danh 9007199254740993 bị làm tròn khi đi qua kiểu JavaScript Number.
- Ngày sinh 2001-04-03 bị chuyển thành một thời điểm UTC rồi hiển thị thành ngày hôm trước ở múi giờ khác.
- Một trường không được gửi từ API bị biến thành SQL NULL, dù nghiệp vụ muốn giữ nguyên giá trị cũ.
- Giá trị NULL được so sánh bằng dấu bằng, khiến truy vấn không trả kết quả như mong đợi.
- Timestamp có độ chính xác microsecond bị làm tròn hoặc cắt xuống millisecond ở một tầng ứng dụng.
- Driver tự chuyển kiểu ngày giờ theo timezone mặc định của máy chạy, khiến dữ liệu thay đổi khi deploy sang môi trường khác.

Những vấn đề này xuất hiện tại ranh giới giữa bốn lớp:

1. **Mô hình nghiệp vụ:** giá trị có ý nghĩa gì? Ví dụ ngày sinh, số tiền, mã định danh hay thời điểm một sự kiện xảy ra.
2. **Kiểu dữ liệu ứng dụng:** int, long, BigDecimal, Date, DateTime, Decimal, string, null hoặc kiểu tùy ngôn ngữ.
3. **Driver/protocol:** cách tham số được mã hóa, truyền và giải mã giữa ứng dụng với DBMS.
4. **Kiểu dữ liệu SQL:** INTEGER, BIGINT, NUMERIC, DATE, TIMESTAMP, TIMESTAMP WITH TIME ZONE, UUID, JSONB, ...

**Ánh xạ đúng bắt đầu từ ý nghĩa dữ liệu, sau đó mới chọn kiểu tương thích ở cả ứng dụng, driver và database.** Không nên chỉ chọn kiểu vì hai tên có vẻ giống nhau.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kiểu dữ liệu nghiệp vụ, kiểu trong ứng dụng, kiểu driver và kiểu SQL.
2. Chọn kiểu số nguyên, số thập phân, dấu phẩy động, chuỗi, boolean, UUID và JSON phù hợp.
3. Phân biệt NULL, trường bị bỏ qua, chuỗi rỗng và giá trị mặc định.
4. Giải thích logic ba giá trị của SQL và cách dùng IS NULL, COALESCE, COUNT.
5. Phân biệt DATE, TIME, TIMESTAMP và timestamp có múi giờ.
6. Xử lý timezone, UTC và thời điểm địa phương có thay đổi giờ mùa hè.
7. Hiểu precision và scale của số thập phân, độ chính xác timestamp và hành vi rounding.
8. Dùng parameter binding thay cho ghép chuỗi SQL.
9. Nhận diện giới hạn kiểu dữ liệu ở các ngôn ngữ như Java, JavaScript, Python và .NET.
10. Thiết kế kiểm thử round-trip để bảo đảm dữ liệu không đổi nghĩa khi ghi và đọc.

## 2. Bốn lớp kiểu dữ liệu cần được thống nhất

Giả sử API nhận một đơn hàng có dữ liệu:

```json
{
  "orderId": "9223372036854775000",
  "amount": "125000.50",
  "createdAt": "2026-12-15T08:30:45.123456+07:00",
  "deliveryDate": "2026-12-20",
  "note": null
}
```

Một hợp đồng dữ liệu cần xác định:

- orderId là định danh 64-bit hay chuỗi opaque? Có được phép tính toán trên nó không?
- amount là tiền cần tính toán chính xác hay số đo gần đúng?
- createdAt là một thời điểm toàn cầu hay giờ trên đồng hồ địa phương?
- deliveryDate là ngày lịch, không có giờ và múi giờ?
- note: null nghĩa là người dùng chủ động xóa ghi chú, hay API chỉ không có dữ liệu?

Sau đó ánh xạ:

| Ý nghĩa | Kiểu ứng dụng có thể dùng | Kiểu SQL thường cân nhắc |
|---|---|---|
| Số đếm nhỏ | short / int16 | SMALLINT |
| Số nguyên thông thường | int / int32 | INTEGER |
| ID 64-bit | long / int64 hoặc chuỗi theo hợp đồng | BIGINT |
| Tiền/số thập phân chính xác | BigDecimal, Decimal, decimal library | NUMERIC(p,s) / DECIMAL(p,s) |
| Số đo khoa học gần đúng | float, double | REAL, DOUBLE PRECISION |
| Cờ đúng/sai | boolean / bool | BOOLEAN |
| Văn bản Unicode | String, string, str | TEXT, VARCHAR(n) |
| Ngày lịch | LocalDate, DateOnly, date | DATE |
| Giờ trong ngày | LocalTime, TimeOnly | TIME |
| Thời điểm không gắn timezone | LocalDateTime, DateTime không timezone | TIMESTAMP WITHOUT TIME ZONE |
| Thời điểm tuyệt đối | Instant, OffsetDateTime, DateTimeOffset, aware datetime | TIMESTAMP WITH TIME ZONE |
| Định danh UUID | UUID, Guid | UUID hoặc kiểu tương đương |
| Dữ liệu JSON | object/struct có schema rõ hoặc JSON value | JSON, JSONB hoặc kiểu tương đương |
| Dữ liệu nhị phân | byte array/buffer | BYTEA, BLOB, VARBINARY |

Bảng là gợi ý ở mức khái niệm. Mapping thực tế còn phụ thuộc DBMS, phiên bản driver, framework ORM và cấu hình kết nối.

### 2.1. Không đồng nhất tên kiểu giữa các hệ thống

Ví dụ long trong Java là số nguyên có dấu 64-bit, còn BIGINT trong PostgreSQL cũng là số nguyên có dấu 64-bit. Hai kiểu này phù hợp để ánh xạ.

Nhưng Number trong JavaScript là IEEE-754 double và chỉ biểu diễn chính xác mọi số nguyên đến 2^53 - 1. Nó không thể chứa chính xác toàn bộ miền của SQL BIGINT.

Tương tự, Date trong JavaScript lưu thời điểm với độ phân giải millisecond; nó không giữ đủ sáu chữ số phần lẻ giây của timestamp PostgreSQL có microsecond.

### 2.2. Kiểu SQL là một phần của hợp đồng

Kiểu cột không chỉ quyết định dung lượng. Nó còn quy định:
- Miền giá trị.
- Quy tắc so sánh.
- Cách xử lý NULL.
- Precision/scale.
- Cách index hoạt động.
- Quy tắc cast và phép toán.
- Cách driver mã hóa/giải mã.

Thay đổi kiểu cột có thể là thay đổi hợp đồng API, không chỉ là một migration kỹ thuật.

## 3. Số nguyên: SMALLINT, INTEGER và BIGINT

Số nguyên phù hợp với số lượng, bộ đếm, khóa định danh và những giá trị không có phần thập phân.

Trong PostgreSQL:

| Kiểu | Kích thước | Miền giá trị có dấu |
|---|---:|---:|
| SMALLINT | 2 byte | -32.768 đến 32.767 |
| INTEGER | 4 byte | -2.147.483.648 đến 2.147.483.647 |
| BIGINT | 8 byte | -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 |

Ví dụ:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0),
    reorder_level SMALLINT NOT NULL CHECK (reorder_level >= 0)
);
```

### 3.1. Chọn kiểu theo miền nghiệp vụ

Không chọn SMALLINT chỉ vì dữ liệu hiện tại nhỏ. Hãy xác định giá trị tối đa có thể xuất hiện trong vòng đời hệ thống.

Ví dụ:
- Số sao đánh giá từ 1 đến 5 có thể dùng SMALLINT hoặc INTEGER với CHECK.
- Số lượng tồn kho có thể cần INTEGER hoặc BIGINT tùy quy mô.
- Tổng số sự kiện tích lũy có thể vượt giới hạn INTEGER.
- ID sinh tự động cần tính đến tốc độ tăng và thời gian vận hành.

### 3.2. Tràn số (overflow)

Nếu giá trị vượt miền kiểu, DBMS hoặc ngôn ngữ ứng dụng có thể báo lỗi, wrap-around trong một số phép toán của ngôn ngữ, hoặc chuyển kiểu theo quy tắc riêng. Không giả định hành vi giống nhau.

Ví dụ trong PostgreSQL:

```sql
SELECT 2147483647::INTEGER + 1;
```

Phép toán này báo lỗi vì kết quả vượt miền INTEGER. Trong ứng dụng, nên kiểm tra giới hạn trước khi tính hoặc chọn kiểu đủ rộng.

### 3.3. BIGINT qua JavaScript

JavaScript Number chỉ bảo đảm số nguyên chính xác trong phạm vi:

```js
Number.MAX_SAFE_INTEGER
// 9007199254740991
```

Nếu database trả về một BIGINT lớn hơn phạm vi này, driver có thể:
- Trả chuỗi.
- Trả BigInt.
- Trả Number và làm mất độ chính xác.
- Báo lỗi tùy cấu hình.

Hãy đọc tài liệu driver và chọn hợp đồng nhất quán. BigInt không được JSON.stringify trực tiếp theo mặc định trong JavaScript; API thường cần chuyển thành chuỗi decimal để truyền JSON mà không mất chữ số.

## 4. Số thập phân chính xác và số dấu phẩy động

Đây là một trong những lựa chọn quan trọng nhất khi lưu tiền, tỷ giá, thuế, số lượng có phần lẻ và kết quả đo.

### 4.1. NUMERIC/DECIMAL

NUMERIC(p,s) hoặc DECIMAL(p,s) biểu diễn số thập phân với precision/scale xác định:
- p: tổng số chữ số có nghĩa được lưu.
- s: số chữ số sau dấu thập phân.

Ví dụ:

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    subtotal NUMERIC(18, 2) NOT NULL,
    tax_rate NUMERIC(7, 5) NOT NULL,
    exchange_rate NUMERIC(18, 8)
);
```

NUMERIC(18,2) cho phép tối đa 18 chữ số, trong đó 2 chữ số ở phần thập phân. Miền giá trị cụ thể còn phụ thuộc dấu và cách DBMS định nghĩa precision.

### 4.2. REAL và DOUBLE PRECISION

Số dấu phẩy động nhị phân lưu giá trị gần đúng. Nhiều phân số thập phân không có biểu diễn nhị phân hữu hạn.

Ví dụ:

```js
0.1 + 0.2 === 0.3
// false trong JavaScript
```

Điều này không phải lỗi riêng của JavaScript. Nó xuất phát từ cách IEEE-754 biểu diễn số dấu phẩy động.

REAL và DOUBLE PRECISION phù hợp với:
- Tính toán khoa học.
- Đo lường chấp nhận sai số.
- Mô phỏng.
- Thuật toán số học gần đúng.

Chúng thường không phù hợp làm kiểu lưu tiền cần đối soát chính xác từng đơn vị nhỏ nhất.

### 4.3. Tiền không nên dùng float/double

Ví dụ không nên:

```sql
CREATE TABLE payments (
    amount DOUBLE PRECISION NOT NULL
);
```

Một lựa chọn thường phù hợp hơn:

```sql
CREATE TABLE payments (
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL
);
```

Số chữ số và scale phải theo loại tiền, quy tắc thuế và chính sách làm tròn. Không phải mọi đồng tiền đều có hai chữ số thập phân; có đơn vị không có phần lẻ hoặc có quy tắc khác.

### 4.4. Kiểu ứng dụng cho số thập phân

| Ngôn ngữ | Kiểu thường cân nhắc | Lưu ý |
|---|---|---|
| Java | BigDecimal | Không khởi tạo từ double nếu cần giữ decimal chính xác; ưu tiên chuỗi hoặc constructor phù hợp |
| C#/.NET | decimal | Miền và scale hữu hạn; không giống double |
| Python | decimal.Decimal | Dùng context/rounding rõ ràng; không tạo từ float nếu cần giá trị decimal ban đầu |
| JavaScript | Decimal library hoặc chuỗi | Number là binary floating point; không dùng cho tiền chính xác |

### 4.5. Java BigDecimal

Ví dụ:

```java
BigDecimal amount = new BigDecimal("19.99");
BigDecimal tax = amount.multiply(new BigDecimal("0.08"));
```

Không nên:

```java
BigDecimal amount = new BigDecimal(19.99);
```

Vì giá trị double đã gần đúng trước khi được chuyển vào BigDecimal. Dùng chuỗi decimal hoặc API phù hợp để giữ giá trị thập phân dự định.

## 5. Precision, scale và làm tròn

Precision và scale là một phần của hợp đồng dữ liệu. Ứng dụng cần biết database sẽ làm gì khi giá trị đầu vào có nhiều chữ số hơn cột đích.

Ví dụ:

```sql
CREATE TABLE product_prices (
    price NUMERIC(10, 2) NOT NULL
);
```

Nếu ứng dụng gửi 12.3456, DBMS có thể làm tròn về scale 2 theo quy tắc của kiểu NUMERIC; một số DBMS/kiểu khác có thể báo lỗi hoặc có hành vi khác. Cần xác minh đúng sản phẩm và phiên bản.

### 5.1. Phải xác định nơi làm tròn

Một quy trình có thể làm tròn ở:
- Giao diện.
- Backend.
- Thư viện decimal.
- Driver.
- DBMS.
- Hệ thống thanh toán bên ngoài.

Nếu mỗi tầng làm tròn một lần, kết quả có thể khác nhau. Ví dụ giá trị được làm tròn trước khi tính thuế và sau khi tính thuế có thể tạo số tiền cuối khác nhau.

Hợp đồng nghiệp vụ cần quy định:
- Scale đầu vào.
- Scale trung gian.
- Scale kết quả.
- Quy tắc rounding (half-up, half-even, floor, ceiling...).
- Thời điểm làm tròn.
- Cách xử lý giá trị vượt precision.

### 5.2. Ví dụ làm tròn trong PostgreSQL

```sql
SELECT
    round(12.345::NUMERIC, 2) AS rounded_value,
    trunc(12.345::NUMERIC, 2) AS truncated_value;
```

round và trunc có mục đích khác nhau. Không dùng trunc khi nghiệp vụ yêu cầu làm tròn; không giả định rounding mặc định của mọi ngôn ngữ giống PostgreSQL.

### 5.3. Scale không đồng nghĩa đơn vị

NUMERIC(18,2) không tự biết đơn vị là VND, USD hay EUR. Cần lưu currency code hoặc đơn vị đo phù hợp, và quy định scale theo nghiệp vụ. Đừng suy ra tiền tệ từ tên cột amount.

### 5.4. Tránh double rounding

Giả sử mỗi dòng hóa đơn được làm tròn hai chữ số rồi cộng, kết quả có thể khác với việc cộng các giá trị đầy đủ rồi chỉ làm tròn tổng. Hợp đồng nghiệp vụ cần nói rõ làm tròn theo từng dòng hay ở cấp tổng.

## 6. Boolean, chuỗi và dữ liệu nhị phân

### 6.1. BOOLEAN

PostgreSQL có kiểu BOOLEAN với ba trạng thái logic khi cột nullable:
- TRUE
- FALSE
- NULL (chưa biết/không được cung cấp)

Ví dụ:

```sql
CREATE TABLE user_preferences (
    user_id BIGINT PRIMARY KEY,
    email_notifications BOOLEAN NOT NULL DEFAULT TRUE
);
```

Nếu nghiệp vụ chỉ có bật/tắt, NOT NULL giúp tránh trạng thái thứ ba ngoài dự kiến. Nếu NULL có ý nghĩa riêng như “chưa chọn”, hãy mô hình hóa và giải thích rõ.

### 6.2. TEXT, VARCHAR và CHAR

- TEXT: chuỗi có độ dài thay đổi, không đặt giới hạn theo cú pháp kiểu cột trong PostgreSQL.
- VARCHAR(n): chuỗi có độ dài tối đa n ký tự trong PostgreSQL.
- CHAR(n): kiểu độ dài cố định, có semantics đệm khoảng trắng.

Chọn giới hạn theo nghiệp vụ, ví dụ mã quốc gia, mã tiền tệ, email, tên hiển thị. Đừng dùng CHAR(n) chỉ vì muốn “cột có độ dài cố định” nếu padding/trailing spaces gây bất tiện.

Các DBMS có thể khác nhau về cách đo độ dài ký tự/byte, collation và so sánh chuỗi. Unicode có thể có nhiều cách biểu diễn cùng một ký tự hiển thị; cần kiểm tra chuẩn hóa văn bản khi so sánh định danh.

### 6.3. Dữ liệu nhị phân

PostgreSQL dùng BYTEA; SQL Server có VARBINARY; MySQL có các kiểu BLOB. Ứng dụng thường ánh xạ sang byte array hoặc buffer.

Dùng kiểu nhị phân cho:
- Hash.
- Chữ ký.
- Nội dung mã hóa.
- Payload nhỏ cần lưu trực tiếp.

Tệp lớn thường nên được quản lý bằng object storage và database lưu metadata/reference, tùy yêu cầu giao dịch và bảo mật.

### 6.4. UUID

PostgreSQL có kiểu UUID:

```sql
CREATE TABLE api_requests (
    request_id UUID PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Ứng dụng có thể ánh xạ sang UUID trong Java, Guid trong .NET hoặc thư viện UUID phù hợp ở ngôn ngữ khác. Nếu truyền qua JSON, UUID thường được biểu diễn dưới dạng chuỗi chuẩn.

## 7. JSON và kiểu dữ liệu có cấu trúc

PostgreSQL cung cấp JSON và JSONB:
- JSON lưu biểu diễn văn bản JSON và kiểm tra cú pháp.
- JSONB lưu dạng nhị phân đã phân tích, phù hợp cho nhiều thao tác truy vấn/index JSON.

Ví dụ:

```sql
CREATE TABLE event_log (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

### 7.1. JSON không thay thế mô hình quan hệ

Dùng JSON khi dữ liệu có cấu trúc biến đổi hoặc là payload tích hợp. Các trường cần:
- Ràng buộc mạnh.
- Join thường xuyên.
- Index và truy vấn có kiểm soát.
- Tính duy nhất.
- Quan hệ FK.

thường nên được cân nhắc thành cột quan hệ rõ ràng.

### 7.2. JSON null và SQL NULL

Có hai khái niệm khác nhau:
- SQL NULL: toàn bộ giá trị cột không có giá trị SQL.
- JSON null: một giá trị JSON nằm bên trong tài liệu JSON.

Ví dụ:

```sql
INSERT INTO event_log (event_id, event_type, payload, occurred_at)
VALUES
(
    '11111111-1111-4111-8111-111111111111',
    'Example',
    '{"note": null}'::JSONB,
    CURRENT_TIMESTAMP
);
```

Ở đây payload không phải SQL NULL; nó là JSON object có key note với giá trị JSON null.

Khi truy vấn JSON, cần phân biệt key không tồn tại, key tồn tại với JSON null và cả cột SQL NULL. Toán tử và hàm JSON của từng DBMS có semantics riêng.

## 8. NULL, missing và empty: ba khái niệm khác nhau

Một API có thể nhận object:

```json
{
  "displayName": "",
  "phone": null
}
```

Ý nghĩa:
- displayName có mặt và là chuỗi rỗng.
- phone có mặt và có giá trị null.
- Nếu key address không xuất hiện, trường đó bị bỏ qua.

Ba trạng thái này không nên tự động gộp thành một.

### 8.1. SQL NULL

NULL biểu thị giá trị không có/không biết/không áp dụng theo semantics của mô hình. Nó không phải:
- Số 0.
- Chuỗi rỗng.
- Boolean false.
- Chuỗi "NULL".
- Giá trị mặc định của cột.

### 8.2. Missing field trong API

Trường không xuất hiện trong request thường có nghĩa:
- Client không cung cấp trường.
- Không muốn thay đổi trường trong PATCH.
- Dùng default theo hợp đồng.
- Client đang dùng phiên bản schema cũ.

Nó không nhất thiết có nghĩa ghi SQL NULL.

### 8.3. Empty value

Các giá trị rỗng vẫn là giá trị:
- Chuỗi rỗng.
- Số 0.
- Boolean false.
- Danh sách rỗng.
- Object rỗng.

Nếu nghiệp vụ coi chuỗi rỗng tương đương “không có”, hãy chuẩn hóa rõ ở tầng validation/application hoặc bằng constraint thích hợp. Không dựa vào giả định của người viết SQL.

### 8.4. Bảng ánh xạ ví dụ cho PATCH

| Trạng thái JSON | Ý nghĩa API thường gặp | Hành vi database có thể chọn |
|---|---|---|
| Key không có | Không yêu cầu thay đổi | Giữ giá trị hiện tại |
| Key có null | Xóa/đặt trống theo hợp đồng | Ghi SQL NULL nếu cột nullable |
| Key có chuỗi rỗng | Chuỗi rỗng | Ghi chuỗi rỗng nếu hợp lệ |
| Key có giá trị | Cập nhật thành giá trị đó | Ghi giá trị đã validate |
| Key có 0 hoặc false | Giá trị hợp lệ | Không được nhầm với missing |

Với thao tác INSERT, key bị bỏ qua có thể làm DBMS áp dụng DEFAULT; nếu truyền explicit NULL, DEFAULT thường không tự áp dụng. Với UPDATE/PATCH, key bị bỏ qua thường phải giữ giá trị cũ.

## 9. Logic ba giá trị của SQL

SQL dùng logic ba giá trị trong điều kiện: TRUE, FALSE và UNKNOWN. So sánh với NULL thường cho UNKNOWN.

Ví dụ:

```sql
SELECT NULL = NULL;
-- Kết quả: NULL/UNKNOWN, không phải TRUE.

SELECT NULL <> 5;
-- Kết quả: NULL/UNKNOWN.
```

### 9.1. Dùng IS NULL và IS NOT NULL

Sai:

```sql
SELECT *
FROM customers
WHERE phone = NULL;
```

Đúng:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

Tương tự, dùng IS NOT NULL để tìm hàng có giá trị.

### 9.2. NOT và UNKNOWN

Nếu biểu thức là UNKNOWN, NOT UNKNOWN vẫn là UNKNOWN. Mệnh đề WHERE chỉ giữ các hàng có điều kiện TRUE; hàng FALSE hoặc UNKNOWN đều bị loại.

Vì vậy, điều kiện:

```sql
WHERE NOT (discount_rate > 0)
```

không chọn các hàng discount_rate IS NULL. Nếu muốn bao gồm NULL, phải viết điều kiện rõ ràng.

### 9.3. NULL trong IN và NOT IN

IN/NOT IN có thể tạo kết quả UNKNOWN khi danh sách hoặc tập con có NULL. Đặc biệt, NOT IN (subquery) có thể không trả hàng nào như mong đợi nếu subquery trả về ít nhất một NULL.

Ví dụ:

```sql
SELECT 10 NOT IN (20, NULL);
```

Kết quả là UNKNOWN, không phải TRUE.

Nếu cần kiểm tra “không tồn tại hàng tương ứng”, NOT EXISTS thường tránh được bẫy NULL của NOT IN:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

### 9.4. COUNT và aggregate

- COUNT(*) đếm số hàng.
- COUNT(column) đếm số giá trị không NULL trong cột.
- SUM, AVG, MIN, MAX thường bỏ qua NULL trong tập đầu vào.
- Nếu không có giá trị không NULL phù hợp, nhiều aggregate trả NULL.

Ví dụ:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(phone) AS known_phone_count
FROM customers;
```

Nếu muốn hiển thị 0 thay cho NULL khi không có dữ liệu, dùng COALESCE theo đúng ý nghĩa:

```sql
SELECT COALESCE(SUM(total_amount), 0)
FROM sales_orders
WHERE status = 'PAID';
```

### 9.5. UNIQUE và NULL

Semantics unique với NULL khác nhau theo DBMS và cấu hình. Trong PostgreSQL mặc định, unique index/constraint cho phép nhiều NULL vì NULL không được xem bằng NULL theo quy tắc mặc định. PostgreSQL 15+ hỗ trợ NULLS NOT DISTINCT để coi các NULL là không phân biệt trong kiểm tra uniqueness.

Không giả định mọi DBMS xử lý unique nullable giống nhau.

## 10. DEFAULT, NOT NULL và CHECK

Ba cơ chế thường dùng để mô tả quy tắc dữ liệu.

### 10.1. DEFAULT không thay thế NOT NULL

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- Nếu INSERT bỏ qua marketing_opt_in, DBMS dùng DEFAULT FALSE.
- Nếu INSERT truyền explicit NULL, cột NOT NULL sẽ từ chối.
- Nếu cột nullable và INSERT truyền NULL, DEFAULT thường không được dùng.

### 10.2. CHECK với NULL

Trong SQL, CHECK thường từ chối biểu thức FALSE; biểu thức UNKNOWN do NULL có thể được xem là không vi phạm constraint. Do đó:

```sql
CREATE TABLE products (
    price NUMERIC(12, 2) CHECK (price >= 0)
);
```

không tự cấm price là NULL. Nếu giá bắt buộc, phải khai báo thêm NOT NULL.

```sql
CREATE TABLE products (
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);
```

### 10.3. Không lạm dụng sentinel value

Không thay NULL bằng:
- 0 cho giá chưa biết.
- 1900-01-01 cho ngày không có.
- -1 cho ID thiếu.
- Chuỗi N/A trong cột ngày/số.

Sentinel làm lẫn dữ liệu hợp lệ với trạng thái thiếu và gây sai aggregate, lọc, constraint. Nếu cần phân biệt “chưa biết”, “không áp dụng”, “đã xóa”, hãy mô hình hóa bằng NULL, trạng thái hoặc bảng quan hệ theo quy tắc nghiệp vụ.

## 11. DATE, TIME và TIMESTAMP

Ngày và giờ là nhóm kiểu rất dễ bị ánh xạ sai.

| Ý nghĩa | PostgreSQL type | Ví dụ |
|---|---|---|
| Ngày lịch | DATE | 2026-12-20 |
| Giờ trong ngày | TIME | 09:30:00 |
| Ngày giờ không gắn timezone | TIMESTAMP WITHOUT TIME ZONE | 2026-12-20 09:30:00 |
| Thời điểm có ý nghĩa toàn cầu | TIMESTAMP WITH TIME ZONE / TIMESTAMPTZ | 2026-12-20T02:30:00Z |

### 11.1. DATE là ngày lịch, không phải instant

Ngày sinh, ngày nghỉ lễ, ngày giao hàng dự kiến hoặc ngày hiệu lực hợp đồng thường là ngày lịch. Chúng không nhất thiết tương ứng với một thời điểm toàn cầu.

Lưu ngày sinh bằng DATE:

```sql
CREATE TABLE people (
    person_id BIGINT PRIMARY KEY,
    birth_date DATE NOT NULL
);
```

Không nên chuyển ngày sinh thành midnight UTC rồi đổi sang timezone người dùng; việc đó có thể làm ngày lịch thay đổi.

### 11.2. TIME là giờ trong ngày

TIME có thể biểu diễn 09:30 mà không có ngày. Ví dụ giờ mở cửa hằng ngày.

Giờ địa phương lặp theo lịch có thể cần lưu thêm timezone vùng (IANA zone) và quy tắc lịch. Chỉ lưu TIME không đủ để xác định một instant nếu không biết ngày và timezone.

### 11.3. TIMESTAMP WITHOUT TIME ZONE

Đây là ngày giờ tường trên đồng hồ, không gắn thông tin múi giờ. Nó phù hợp khi ý nghĩa thực sự là “09:00 theo lịch địa phương” và timezone được quản lý riêng hoặc không cần chuyển thành instant.

Không nên dùng kiểu này cho sự kiện toàn cầu như thanh toán hoàn tất, request đến server hay log phân tán nếu cần so sánh thời điểm giữa nhiều timezone.

### 11.4. TIMESTAMP WITH TIME ZONE (TIMESTAMPTZ)

Trong PostgreSQL, TIMESTAMPTZ biểu diễn một instant. Khi nhập giá trị có offset/timezone, DBMS quy đổi về instant; khi hiển thị, nó trình bày theo timezone của session. PostgreSQL không lưu lại tên timezone gốc mà client đã gửi.

Ví dụ hai giá trị sau biểu diễn cùng một instant:

```sql
SELECT
    TIMESTAMPTZ '2026-12-15 08:00:00+07'
    =
    TIMESTAMPTZ '2026-12-15 01:00:00+00' AS same_instant;
```

Kết quả là TRUE.

Nếu cần biết người dùng đã chọn timezone vùng nào, ví dụ Asia/Ho_Chi_Minh hoặc America/New_York, hãy lưu thông tin timezone riêng bên cạnh instant khi nghiệp vụ cần giữ lại lựa chọn vùng đó.

## 12. Timezone, UTC và giờ mùa hè (DST)

### 12.1. Offset và timezone vùng khác nhau

Offset như +07:00 là độ lệch so với UTC tại một thời điểm. Timezone vùng như Asia/Ho_Chi_Minh là tập quy tắc lịch sử/chính sách theo địa lý.

Một vùng có thể thay đổi offset theo thời gian. Vì vậy, không nên thay tên timezone vùng bằng một offset cố định trong mọi nghiệp vụ lịch.

### 12.2. Lưu instant và hiển thị local time

Với thời điểm sự kiện:
1. Nhận timestamp có offset hoặc chuyển đổi từ timezone đã biết.
2. Lưu instant bằng kiểu phù hợp như TIMESTAMPTZ.
3. Khi hiển thị, chuyển instant sang timezone của người xem.
4. Không xóa offset trước khi lưu nếu offset cần để xác định instant.

PostgreSQL ví dụ:

```sql
SET TIME ZONE 'UTC';

SELECT CURRENT_TIMESTAMP;

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT CURRENT_TIMESTAMP;
```

Cùng một instant có thể được hiển thị khác nhau theo timezone session.

### 12.3. DST tạo giờ không tồn tại hoặc xuất hiện hai lần

Ở một số vùng, đồng hồ được chỉnh tiến/lùi theo mùa:
- Khi chuyển sang giờ mùa hè, một khoảng giờ địa phương có thể không tồn tại.
- Khi quay lại giờ chuẩn, một khoảng giờ địa phương có thể xuất hiện hai lần.

Ví dụ một lịch hẹn “01:30 ngày chuyển DST” có thể mơ hồ nếu không có offset hoặc quy tắc chọn lần xuất hiện. Ứng dụng phải xác định chính sách:
- Từ chối giờ không tồn tại.
- Dịch sang giờ hợp lệ kế tiếp.
- Chọn offset sớm/muộn khi giờ bị lặp.
- Yêu cầu người dùng chọn rõ.

### 12.4. Sự kiện một lần và lịch lặp

Phân biệt:
- **Sự kiện một lần:** cuộc họp bắt đầu tại một instant cụ thể; lưu instant.
- **Lịch lặp theo giờ địa phương:** cửa hàng mở 09:00 mỗi ngày tại một vùng; lưu local time + timezone vùng + quy tắc lặp.
- **Ngày lịch:** ngày nghỉ hoặc ngày sinh; lưu DATE.

Nếu chỉ lưu UTC cho một lịch lặp địa phương, khi quy tắc DST thay đổi, giờ hiển thị theo địa phương có thể không còn đúng ý định nghiệp vụ.

## 13. Ánh xạ ngày giờ sang kiểu ứng dụng

Các kiểu ngày giờ trong ngôn ngữ lập trình không tương đương hoàn toàn.

| Ngôn ngữ | Ngày lịch | Local date-time | Instant/offset-aware |
|---|---|---|---|
| Java | LocalDate | LocalDateTime | Instant, OffsetDateTime, ZonedDateTime |
| JavaScript | Date-only string hoặc thư viện date | Không có kiểu native riêng đầy đủ | Date biểu diễn epoch milliseconds; thư viện hỗ trợ zone |
| Python | datetime.date | datetime.datetime naive | datetime.datetime aware với tzinfo |
| C#/.NET | DateOnly | DateTime với Kind/semantics được xác định rõ | DateTimeOffset |

### 13.1. Java

Với JDBC hiện đại, mapping thường gặp:
- SQL DATE ↔ LocalDate.
- SQL TIME ↔ LocalTime.
- SQL TIMESTAMP không timezone ↔ LocalDateTime.
- PostgreSQL TIMESTAMPTZ ↔ OffsetDateTime theo hỗ trợ của PgJDBC.

Instant phù hợp biểu diễn một thời điểm UTC trong logic ứng dụng; việc bind/đọc qua driver cần theo API và phiên bản driver.

### 13.2. JavaScript

Date đại diện một instant theo epoch milliseconds. Nó không giữ timezone vùng gốc và không giữ precision microsecond/nanosecond.

Đối với date-only, tránh parse/format tùy tiện thành Date rồi hiển thị theo local timezone. Có thể giữ chuỗi ISO date YYYY-MM-DD hoặc dùng thư viện/kiểu date-only chuyên dụng.

Đối với timestamp microsecond, Date có thể làm mất phần lẻ dưới millisecond. Nếu cần giữ chính xác, dùng chuỗi timestamp, thư viện hỗ trợ precision cao hoặc cấu trúc tách epoch/phần lẻ theo hợp đồng.

### 13.3. Python

Python phân biệt:
- date: ngày lịch.
- datetime naive: không gắn timezone.
- datetime aware: có thông tin timezone/offset.

Không nên trộn naive và aware datetime trong phép so sánh hoặc serialize. Driver PostgreSQL có mapping riêng cho timestamp và timestamptz; cần kiểm tra timezone của object và cấu hình driver.

### 13.4. .NET

DateOnly biểu diễn ngày lịch; TimeOnly biểu diễn giờ trong ngày. DateTimeOffset phù hợp với thời điểm có offset. DateTime có thuộc tính Kind, nhưng giá trị Unspecified không tự nói rõ đó là UTC hay giờ địa phương.

Đặt quy ước rõ ở tầng domain và kiểm tra mapping của provider database.

## 14. Precision của ngày giờ

Precision thời gian có thể khác nhau giữa database, driver, ngôn ngữ và định dạng truyền.

Ví dụ:
- PostgreSQL timestamp hỗ trợ precision tới microsecond.
- Java Instant có nanosecond.
- JavaScript Date có millisecond.
- Một số driver/DBMS có độ chính xác hoặc scale khác.

### 14.1. Ví dụ mất precision

Database lưu:

```text
2026-12-15 08:30:45.123456+00
```

JavaScript Date có thể chỉ giữ:

```text
2026-12-15T08:30:45.123Z
```

Phần .000456 giây đã mất khi chuyển về millisecond. Nếu ghi ngược lại, giá trị database không còn giống ban đầu.

### 14.2. Chọn precision theo nghiệp vụ

- Nhật ký sự kiện thông thường có thể không cần nanosecond.
- Giao dịch cần thứ tự và audit có thể cần precision cao hơn, nhưng timestamp không tự thay thế sequence/version.
- Hệ thống đo lường có thể cần microsecond hoặc nanosecond theo thiết bị.
- Thời gian hiển thị cho người dùng có thể chỉ cần giây hoặc phút, nhưng không nên làm tròn dữ liệu nguồn nếu còn cần đối soát.

### 14.3. Timestamp không đảm bảo thứ tự tuyệt đối

Hai sự kiện có thể cùng timestamp do precision hữu hạn; đồng hồ máy chủ có thể lệch nhau; hệ phân tán có thể nhận sự kiện sai thứ tự. Nếu cần thứ tự duy nhất, dùng sequence, event offset, version hoặc ID có semantics phù hợp bên cạnh timestamp.

## 15. Parameter binding và chuyển kiểu qua driver

Không ghép giá trị người dùng trực tiếp vào chuỗi SQL. Dùng prepared statement/parameterized query để driver truyền giá trị và kiểu phù hợp.

### 15.1. JDBC

```java
String sql = "INSERT INTO invoices (invoice_id, amount, due_date) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, invoiceId);
    ps.setBigDecimal(2, amount);
    ps.setObject(3, dueDate); // LocalDate
    ps.executeUpdate();
}
```

setBigDecimal giữ kiểu decimal; setObject cho kiểu date/time hiện đại tùy driver. Tránh chuyển amount sang double trước khi bind.

### 15.2. JavaScript với driver PostgreSQL

```js
const result = await client.query(
  "INSERT INTO payments (payment_id, amount, paid_at) VALUES ($1, $2, $3) RETURNING payment_id",
  [paymentId, amountDecimalString, paidAtIso]
);
```

Ví dụ dùng parameter placeholders $1, $2, $3. Cách driver xử lý BIGINT, NUMERIC, TIMESTAMPTZ và kiểu trả về cần được cấu hình/kiểm tra; không giả định mọi giá trị sẽ thành JavaScript Number hoặc Date mà không mất dữ liệu.

### 15.3. Python với DB-API

```python
cursor.execute(
    "INSERT INTO invoices (invoice_id, amount, due_date) VALUES (%s, %s, %s)",
    (invoice_id, amount_decimal, due_date)
)
```

Placeholder chính xác phụ thuộc driver DB-API. Không thay %s bằng cách nối chuỗi; truyền tuple tham số riêng để driver encode giá trị an toàn.

### 15.4. Parameter không thể thay tên bảng/cột tùy ý

Parameter binding dành cho giá trị, không phải identifier SQL. Nếu cần chọn cột/sort direction động, dùng allowlist và identifier quoting theo driver/DBMS. Không ghép trực tiếp tên cột từ input không tin cậy.

## 16. ORM và mapping entity

ORM ánh xạ cột SQL sang thuộc tính object. Nó giúp giảm mã lặp nhưng không loại bỏ khác biệt kiểu dữ liệu.

Cần kiểm tra:
- Kiểu SQL thật trong schema.
- Kiểu property trong entity.
- Nullable/reference type và optional.
- Precision/scale.
- Converter/custom type.
- Timezone behavior.
- Lazy/eager loading không làm thay đổi semantics.
- Schema migration do ORM tạo có đúng kiểu mong muốn không.

### 16.1. Nullable property

Nếu cột phone nullable, entity cần biểu diễn được trạng thái không có giá trị. Một property non-nullable có thể khiến ORM:
- Gán default value.
- Báo lỗi materialization.
- Chuyển NULL không đúng ý.
- Bỏ qua giá trị trong update.

Không dùng 0, false hoặc chuỗi rỗng làm giá trị thay thế NULL nếu nghiệp vụ cần phân biệt.

### 16.2. Date-time converters

Một converter có thể tự chuyển local time sang UTC hoặc ngược lại. Nếu database đã dùng TIMESTAMPTZ và driver đã chuyển đúng instant, converter bổ sung có thể chuyển hai lần.

Hãy xác định rõ mỗi tầng chịu trách nhiệm:
- Nhận timezone.
- Chuẩn hóa instant.
- Bind SQL.
- Đọc kết quả.
- Chuyển sang timezone hiển thị.

Không có một quy tắc converter đúng cho mọi kiểu timestamp.

### 16.3. Schema migration

Khi đổi INTEGER sang BIGINT, NUMERIC(12,2) sang NUMERIC(18,4), hoặc TIMESTAMP sang TIMESTAMPTZ, cần đánh giá:
- Dữ liệu hiện tại có chuyển đổi không mất mát không?
- ORM model và API contract có tương thích không?
- Index, constraint, default và view có bị ảnh hưởng không?
- Có cần dual-read/dual-write hoặc rollout nhiều bước không?
- Các service phiên bản cũ có đọc kiểu mới được không?

## 17. Thiết kế schema để bảo toàn ý nghĩa dữ liệu

Ví dụ bảng đơn hàng:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL,
    order_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    customer_note TEXT,
    is_gift BOOLEAN NOT NULL DEFAULT FALSE
);
```

Giải thích:
- order_id: số nguyên 64-bit, dùng làm ID.
- amount: decimal chính xác, không dùng float.
- currency_code: đơn vị tiền tệ được lưu tường minh.
- order_date: ngày nghiệp vụ, không phải instant.
- created_at: thời điểm tạo đơn.
- customer_note: nullable nếu ghi chú có thể không tồn tại.
- is_gift: boolean bắt buộc, default false.

### 17.1. Đừng dùng một cột cho hai ý nghĩa

Tránh cột event_time lúc thì lưu ngày lịch, lúc thì lưu timestamp; hoặc cột price có lúc chứa giá tiền, lúc chứa phần trăm. Mỗi cột cần một ý nghĩa và kiểu nhất quán.

### 17.2. Phân biệt thời điểm tạo và ngày nghiệp vụ

Một đơn có thể được tạo lúc 23:30 ngày 15/12 tại Việt Nam nhưng ngày nghiệp vụ theo cửa hàng là 16/12 do quy tắc chốt ngày. Lưu created_at và order_date riêng nếu chúng biểu diễn hai khái niệm khác nhau.

### 17.3. Nullable phải có ý nghĩa

Cột nullable không chỉ là cách cho phép thiếu dữ liệu. Hãy xác định:
- NULL có nghĩa chưa biết?
- Không áp dụng?
- Chưa nhập?
- Đã xóa?
- Chưa được tính?

Nếu nhiều trạng thái cần phân biệt, có thể dùng thêm status/reason hoặc bảng liên quan thay vì ép tất cả vào một NULL.

## 18. Kiểm thử round-trip và biên giá trị

**Round-trip** là kiểm tra giá trị đi từ ứng dụng vào database rồi đọc trở lại vẫn giữ nguyên ý nghĩa và độ chính xác theo hợp đồng.

### 18.1. Kiểm thử số

- Giá trị nhỏ nhất/lớn nhất của kiểu integer.
- Giá trị ngay dưới và trên ngưỡng 2^53 trong JavaScript.
- Decimal có nhiều chữ số trước/sau dấu thập phân.
- Giá trị âm nếu nghiệp vụ cho phép.
- Giá trị vượt precision/scale.
- Rounding đúng quy tắc.
- Cộng nhiều dòng có kết quả đúng.

### 18.2. Kiểm thử NULL và missing

- Key bị bỏ qua.
- Key có null.
- Chuỗi rỗng.
- Số 0.
- Boolean false.
- INSERT bỏ cột để dùng default.
- INSERT explicit NULL.
- UPDATE giữ nguyên khi key missing.
- UPDATE xóa giá trị khi key null theo hợp đồng.

### 18.3. Kiểm thử ngày giờ

- Ngày cuối tháng và năm nhuận.
- Timestamp có offset +07:00, +00:00, -05:00.
- Instant tương đương với hai offset khác nhau.
- Ngày lịch không bị lệch khi đổi timezone.
- Giờ địa phương ở vùng có DST.
- Thời điểm mơ hồ hoặc không tồn tại khi chuyển DST.
- Precision microsecond qua driver.
- Đọc/ghi từ máy có timezone hệ điều hành khác nhau.

### 18.4. Kiểm thử nhiều tầng

Chạy test qua:
1. API serializer/deserializer.
2. Validation/domain model.
3. Driver và prepared statement.
4. DBMS thực tế.
5. ORM mapping nếu có.
6. JSON response sau khi đọc.

Unit test riêng hàm chuyển đổi không đủ nếu driver hoặc DBMS thực hiện cast/rounding khác.

### 18.5. Ví dụ kiểm tra trong PostgreSQL

```sql
CREATE TEMP TABLE mapping_test (
    exact_amount NUMERIC(18, 6),
    event_at TIMESTAMPTZ,
    local_date DATE,
    optional_note TEXT
);

INSERT INTO mapping_test
VALUES (
    123456789.123456,
    TIMESTAMPTZ '2026-12-15 08:30:45.123456+07',
    DATE '2026-12-20',
    NULL
);

SELECT
    exact_amount,
    event_at,
    local_date,
    optional_note IS NULL AS note_is_null
FROM mapping_test;
```

Test này xác minh DBMS giữ được giá trị theo kiểu đã khai báo. Cần thêm test qua đúng driver và kiểu ứng dụng để kiểm tra round-trip toàn tuyến.

## 19. Các lỗi thường gặp

**“INTEGER trong mọi ngôn ngữ đều có cùng kích thước.”** Không. int có kích thước/miền tùy ngôn ngữ; cần đối chiếu kiểu cụ thể như int32/int64 và miền SQL.

**“JavaScript Number có thể giữ mọi BIGINT.”** Không. Số nguyên lớn hơn Number.MAX_SAFE_INTEGER có thể mất chính xác. Dùng BigInt/chuỗi và cấu hình driver rõ ràng.

**“Tiền có thể lưu bằng DOUBLE vì sai số rất nhỏ.”** Sai số có thể tích lũy và gây lệch đối soát. Dùng decimal chính xác và quy tắc rounding được thống nhất.

**“NUMERIC(18,2) tự biết đây là VND.”** Không. Kiểu chỉ quy định số chữ số; currency/unit cần được lưu hoặc xác định bằng hợp đồng khác.

**“NULL bằng chuỗi rỗng.”** Không. SQL NULL là trạng thái thiếu/không biết theo semantics SQL; chuỗi rỗng là giá trị văn bản.

**“Không gửi field trong PATCH nghĩa là xóa nó.”** Không nhất thiết. Missing thường nghĩa không thay đổi; null có thể nghĩa xóa nếu hợp đồng quy định.

**“DEFAULT sẽ thay mọi NULL.”** Không. DEFAULT thường áp dụng khi bỏ cột hoặc dùng từ khóa DEFAULT; explicit NULL vẫn là NULL và có thể vi phạm NOT NULL.

**“NULL = NULL là TRUE.”** Không. So sánh cho UNKNOWN; dùng IS NULL hoặc IS NOT NULL.

**“COUNT(column) và COUNT(*) giống nhau.”** Không. COUNT(column) bỏ qua NULL; COUNT(*) đếm hàng.

**“DATE là timestamp lúc 00:00 UTC.”** Không. DATE là ngày lịch không có thời điểm hay timezone.

**“TIMESTAMP WITHOUT TIME ZONE tự biết timezone của server.”** Không. Nó lưu giá trị ngày giờ tường không gắn timezone; quy ước chuyển đổi phải do ứng dụng/hợp đồng định nghĩa.

**“TIMESTAMPTZ lưu lại timezone gốc.”** Trong PostgreSQL, nó lưu instant; hiển thị theo timezone session và không giữ tên timezone vùng gốc đã nhập.

**“Offset +07 và timezone Asia/Ho_Chi_Minh là một khái niệm.”** Không. Offset là độ lệch tại một thời điểm; timezone vùng là bộ quy tắc theo địa lý và lịch sử.

**“Timestamp càng nhiều chữ số càng xác định thứ tự tuyệt đối.”** Không. Precision hữu hạn, đồng hồ lệch và sự kiện đồng thời vẫn có thể trùng timestamp. Dùng sequence/version khi cần thứ tự.

**“Driver chỉ truyền dữ liệu, không ảnh hưởng kiểu.”** Không. Driver quyết định cách encode/decode và có thể chuyển kiểu, mất precision hoặc trả kiểu khác theo cấu hình.

**“ORM tự giải quyết mọi khác biệt kiểu.”** Không. Mapping nullable, decimal, timezone và precision vẫn cần được thiết kế và kiểm thử.

**“Prepared statement chỉ giúp chống SQL injection.”** Nó còn giúp driver truyền giá trị có kiểu và tách dữ liệu khỏi cú pháp SQL; tuy nhiên identifier động vẫn cần allowlist/quoting riêng.

## 20. Quy trình chọn và ánh xạ kiểu dữ liệu

Khi thêm một trường mới, hãy làm theo các bước:

1. **Định nghĩa ý nghĩa:** đây là số đếm, tiền, tỷ lệ, ngày lịch, instant, giờ địa phương hay văn bản?
2. **Xác định miền giá trị:** min/max, số chữ số, scale, độ dài, có thể âm hay không.
3. **Xác định khả năng thiếu:** field có thể missing, NULL, empty hay luôn bắt buộc?
4. **Chọn kiểu SQL:** chọn kiểu có semantics phù hợp và constraint bảo vệ miền.
5. **Chọn kiểu ứng dụng:** bảo đảm miền/precision đủ rộng, nullable biểu diễn đúng.
6. **Kiểm tra driver:** xác minh kiểu trả về, parameter binding, timezone và precision.
7. **Định nghĩa serialization:** JSON/API biểu diễn số lớn, decimal, date và timestamp ra sao?
8. **Quy định rounding/timezone:** chỉ rõ điểm chuẩn hóa và quy tắc chuyển đổi.
9. **Viết round-trip tests:** kiểm tra biên, NULL, missing, offset và precision.
10. **Triển khai migration tương thích:** kiểm tra service phiên bản cũ, backfill, constraint và rollout.
11. **Quan sát production:** theo dõi lỗi cast, overflow, invalid datetime, truncation và dữ liệu bất thường.

### 20.1. Ví dụ quyết định kiểu

| Trường | Câu hỏi nghiệp vụ | Lựa chọn thường phù hợp |
|---|---|---|
| birth_date | Chỉ là ngày sinh? | SQL DATE + LocalDate/DateOnly |
| created_at | Thời điểm sự kiện? | TIMESTAMPTZ + Instant/aware datetime |
| opening_time | Giờ mở cửa địa phương? | TIME + timezone vùng ở cấu trúc riêng |
| amount | Tiền cần đối soát? | NUMERIC + BigDecimal/Decimal |
| temperature | Chấp nhận sai số đo? | REAL/DOUBLE + float/double |
| external_id | ID có thể vượt 2^53? | BIGINT với BigInt/string-safe mapping hoặc UUID |
| optional_note | Có thể không có? | TEXT nullable + optional/null semantics rõ |
| payload | Payload biến đổi theo event? | JSONB/JSON với schema/version phù hợp |

## 21. Checklist trước khi phát hành mapping

- [ ] Ý nghĩa nghiệp vụ của từng cột đã rõ.
- [ ] Kiểu SQL có miền giá trị đủ rộng.
- [ ] Kiểu ứng dụng không làm tràn hoặc mất precision.
- [ ] Tiền/tỷ lệ chính xác dùng decimal thay vì float khi cần.
- [ ] Precision và scale được quy định ở một nơi có thẩm quyền.
- [ ] Quy tắc rounding và thời điểm làm tròn đã được thống nhất.
- [ ] NULL, missing, empty, default và zero được phân biệt.
- [ ] NOT NULL, DEFAULT và CHECK phản ánh đúng quy tắc nghiệp vụ.
- [ ] DATE, local datetime và instant không bị dùng lẫn.
- [ ] Timezone/UTC và DST được xử lý theo hợp đồng rõ.
- [ ] Precision timestamp qua driver không bị mất ngoài ý muốn.
- [ ] BIGINT qua JavaScript không bị chuyển thành Number mất chính xác.
- [ ] Parameter binding được dùng cho mọi giá trị đầu vào.
- [ ] ORM converter không chuyển đổi timezone/decimal hai lần.
- [ ] JSON null được phân biệt với SQL NULL và key không tồn tại.
- [ ] Có round-trip tests qua driver và DBMS thật.
- [ ] Migration tương thích với các phiên bản ứng dụng đang chạy.
- [ ] Log/metric có thể phát hiện overflow, cast error và invalid date.

## 22. Bài tập thực hành

### Bài 1. Chọn kiểu số nguyên

Một bảng lưu tổng số lượt xem tích lũy có thể vượt 3 tỷ. Nên cân nhắc kiểu nào trong PostgreSQL?

*Đáp án:* BIGINT, vì INTEGER có giới hạn khoảng 2,147 tỷ ở phía dương.

### Bài 2. JavaScript và BIGINT

Database trả về ID 9007199254740993. Vì sao không nên mặc định chuyển sang Number?

*Đáp án:* Giá trị lớn hơn Number.MAX_SAFE_INTEGER; JavaScript Number không biểu diễn chính xác mọi số nguyên trong miền BIGINT. Dùng BigInt hoặc chuỗi theo hợp đồng driver/API.

### Bài 3. Tiền và floating point

Một hóa đơn có nhiều dòng giá trị 0.1. Vì sao DOUBLE PRECISION có thể gây lệch khi cộng?

*Đáp án:* 0.1 không có biểu diễn nhị phân hữu hạn; phép toán dấu phẩy động là gần đúng. Dùng NUMERIC/DECIMAL và quy tắc rounding rõ ràng cho tiền.

### Bài 4. Precision và scale

Giải thích NUMERIC(12, 2).

*Đáp án:* Tối đa 12 chữ số tổng cộng, trong đó 2 chữ số ở phần thập phân; miền cụ thể còn tùy dấu và semantics DBMS.

### Bài 5. Rounding hay truncation

Giá trị 12.349 cần làm tròn 2 chữ số. Phân biệt round và trunc.

*Đáp án:* Rounding áp dụng quy tắc làm tròn để được 12.35 theo ví dụ; trunc cắt phần dư để được 12.34. Quy tắc rounding phải theo nghiệp vụ.

### Bài 6. Missing và NULL

PATCH không có key phone. Có nên ghi SQL NULL không?

*Đáp án:* Không mặc định. Missing thường có nghĩa giữ nguyên; explicit null mới có thể có nghĩa xóa nếu API contract quy định.

### Bài 7. NULL comparison

Vì sao WHERE phone = NULL không tìm được hàng có phone NULL?

*Đáp án:* So sánh với NULL trả UNKNOWN; dùng WHERE phone IS NULL.

### Bài 8. COUNT

Bảng có 100 hàng, 30 hàng có phone NULL. Kết quả COUNT(*) và COUNT(phone) là bao nhiêu?

*Đáp án:* COUNT(*) = 100; COUNT(phone) = 70.

### Bài 9. DEFAULT

Cột marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE. So sánh INSERT bỏ cột và INSERT explicit NULL.

*Đáp án:* Bỏ cột dùng default FALSE; explicit NULL vi phạm NOT NULL.

### Bài 10. DATE hay TIMESTAMPTZ

Ngày sinh của khách hàng nên lưu bằng kiểu nào?

*Đáp án:* DATE, vì ngày sinh là ngày lịch, không phải instant toàn cầu.

### Bài 11. Instant hay local time

Thời điểm thanh toán hoàn tất cần so sánh giữa các vùng địa lý. Nên dùng kiểu nào?

*Đáp án:* Lưu instant bằng TIMESTAMPTZ hoặc kiểu tương đương, chuẩn hóa theo UTC ở biên ứng dụng và hiển thị theo timezone người dùng.

### Bài 12. Timezone gốc

PostgreSQL nhận 2026-12-15 08:00+07 vào TIMESTAMPTZ. Nó có lưu tên timezone gốc không?

*Đáp án:* Không. Nó lưu instant; output phụ thuộc timezone session. Nếu cần giữ zone gốc, lưu riêng tên zone như Asia/Ho_Chi_Minh.

### Bài 13. DST

Một lịch họp lặp vào 01:30 mỗi ngày ở vùng có DST. Vì sao chỉ lưu UTC không đủ để giữ ý định “01:30 địa phương”?

*Đáp án:* Offset vùng có thể thay đổi theo mùa; cần lưu local time, timezone vùng và quy tắc lặp để tính instant cho từng ngày.

### Bài 14. Precision timestamp

PostgreSQL lưu timestamp microsecond nhưng JavaScript Date chỉ có millisecond. Hậu quả gì khi đọc rồi ghi lại?

*Đáp án:* Phần microsecond dưới millisecond có thể bị mất; cần chuỗi hoặc kiểu hỗ trợ precision cao và round-trip test.

### Bài 15. JSON null và SQL NULL

payload chứa {"note": null} có phải cột payload SQL NULL không?

*Đáp án:* Không. Đây là JSON object có key note mang JSON null; cột payload vẫn chứa một JSON document.

### Bài 16. Parameter binding

Vì sao nên bind amount bằng BigDecimal/Decimal thay vì ghép chuỗi SQL?

*Đáp án:* Driver truyền giá trị có kiểu, tránh lỗi format/locale và giảm nguy cơ SQL injection; decimal giữ độ chính xác tốt hơn float.

### Bài 17. ORM converter

Database đã lưu instant trong TIMESTAMPTZ và driver trả kiểu aware. ORM converter lại tự giả định giá trị là local rồi chuyển sang UTC. Rủi ro gì?

*Đáp án:* Có thể chuyển timezone hai lần, làm instant lệch. Cần quy định một tầng chịu trách nhiệm chuẩn hóa và kiểm thử qua provider thật.

### Bài 18. Thiết kế schema

Một đơn hàng cần amount, currency, order_date, created_at, note. Hãy đề xuất kiểu PostgreSQL.

*Đáp án tham khảo:* amount NUMERIC(p,s) NOT NULL, currency_code CHAR(3) NOT NULL, order_date DATE NOT NULL, created_at TIMESTAMPTZ NOT NULL, note TEXT NULL; chọn p/s và constraint theo nghiệp vụ thực tế.

### Bài 19. Unique và NULL

Một unique constraint trên cột nullable PostgreSQL mặc định có cho phép nhiều hàng NULL không?

*Đáp án:* Có, theo semantics mặc định. PostgreSQL 15+ có NULLS NOT DISTINCT nếu muốn NULL được xem là không phân biệt trong uniqueness.

### Bài 20. Round-trip test

Nêu ít nhất năm trường hợp cần kiểm thử cho mapping ngày giờ và số.

*Đáp án gợi ý:* Decimal nhiều chữ số, integer sát biên, BIGINT lớn hơn 2^53, timestamp microsecond, cùng instant với nhiều offset, date-only qua timezone, DST ambiguous/nonexistent, NULL/missing/default và JSON null.

## 23. Ghi nhớ

- **Chọn kiểu theo ý nghĩa nghiệp vụ**, không chỉ theo tên kiểu giống nhau giữa ngôn ngữ và DBMS.
- **SMALLINT/INTEGER/BIGINT** có miền giá trị khác nhau; kiểm tra overflow và mapping 64-bit qua JavaScript.
- **NUMERIC/DECIMAL** phù hợp dữ liệu thập phân cần chính xác; **REAL/DOUBLE** là gần đúng và thường không phù hợp tiền cần đối soát.
- **Precision, scale và rounding** phải được thống nhất giữa ứng dụng, driver và DBMS; tránh double rounding và truncation ngoài ý muốn.
- **NULL khác missing, empty, zero và false**. SQL dùng logic ba giá trị; dùng IS NULL, không dùng = NULL.
- **DEFAULT chỉ áp dụng khi cột bị bỏ qua hoặc chỉ định DEFAULT**; explicit NULL không tự biến thành default.
- **DATE là ngày lịch; TIME là giờ trong ngày; TIMESTAMP WITHOUT TIME ZONE là ngày giờ tường; TIMESTAMPTZ là instant** theo semantics PostgreSQL.
- **Timezone vùng khác offset cố định**; lưu timezone vùng riêng khi cần bảo toàn lịch địa phương/DST.
- **Driver và ORM có thể làm mất precision hoặc chuyển timezone**; phải kiểm tra mapping thực tế, không dựa vào tên property.
- **Parameter binding** tách giá trị khỏi SQL syntax, giúp truyền kiểu an toàn; identifier động cần allowlist riêng.
- **Round-trip tests** phải đi qua serializer, application type, driver và DBMS, với các giá trị biên, NULL, timezone và precision.

Ánh xạ kiểu dữ liệu tốt bảo đảm một giá trị giữ nguyên ý nghĩa từ API đến database rồi quay lại ứng dụng. Hãy xác định rõ miền giá trị, trạng thái thiếu, timezone và độ chính xác trước khi chọn kiểu; sau đó kiểm thử toàn tuyến bằng đúng driver và DBMS sẽ chạy trong môi trường thật.
