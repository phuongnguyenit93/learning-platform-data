# JSON và dữ liệu bán cấu trúc trong hệ quản trị quan hệ

Trong ứng dụng thực tế, không phải mọi bản ghi đều có cùng một tập thuộc tính. Một cuốn sách cần tên tác giả, số trang và ngôn ngữ; một điện thoại cần RAM, dung lượng lưu trữ và thời hạn bảo hành. Nếu cố đưa tất cả thuộc tính vào cùng một bảng với hàng chục cột, phần lớn ô có thể không có giá trị. Nếu mỗi kiểu sản phẩm có bảng riêng, ứng dụng phải quản lý nhiều lược đồ. **JSON** là một lựa chọn để lưu phần dữ liệu có cấu trúc linh hoạt trong **hệ quản trị cơ sở dữ liệu quan hệ (RDBMS)**, bên cạnh các cột quan hệ thông thường.

Bài này thuộc chương **Kiểu dữ liệu** của **DATABASE_FUNDAMENTALS**. Trọng tâm là hiểu JSON và dữ liệu bán cấu trúc; lựa chọn khi nào dùng cột JSON, khi nào dùng bảng/cột có kiểu; cách truy vấn, kiểm tra tính hợp lệ, cập nhật, đánh chỉ mục và vận hành. Các quyết định này liên quan trực tiếp đến khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời và cả việc chuẩn bị dữ liệu cho kho phân tích.

**Phạm vi ví dụ:** phần SQL chạy theo cú pháp **PostgreSQL**, chủ yếu sử dụng kiểu `jsonb`. Những cú pháp như `->`, `->>`, `@>`, `jsonb_set` và chỉ mục GIN **không phải cú pháp SQL chung cho mọi RDBMS**. Khi sử dụng MySQL, SQL Server, SQLite hoặc sản phẩm khác, phải đối chiếu chức năng ở đúng phiên bản.

## 1. Dữ liệu có cấu trúc và dữ liệu bán cấu trúc là gì?

**Dữ liệu có cấu trúc (structured data)** thường có các trường và kiểu được khai báo rõ trong một lược đồ, như bảng `customers(customer_id, email, created_at)`. RDBMS có thể áp dụng `NOT NULL`, `UNIQUE`, `CHECK` và `FOREIGN KEY` để giới hạn giá trị và liên kết.

**Dữ liệu bán cấu trúc (semi-structured data)** vẫn có cách tổ chức có thể đọc bằng máy, chẳng hạn các đối tượng lồng nhau, khóa–giá trị và mảng; nhưng mỗi bản ghi không nhất thiết có cùng một tập trường. JSON, XML và một số dạng tài liệu sự kiện là ví dụ phổ biến. “Bán cấu trúc” **không có nghĩa không có quy tắc**: ứng dụng vẫn cần định nghĩa những trường quan trọng, kiểu dữ liệu kỳ vọng và cách xử lý trường thiếu.

Một sản phẩm sách và một sản phẩm thiết bị có thể biểu diễn bằng JSON như sau:

```json
{
  "author": "Nguyễn Hà",
  "pages": 320,
  "languages": ["vi", "en"],
  "dimensions": {
    "width_cm": 14,
    "height_cm": 21
  },
  "available": true,
  "isbn": null
}
```

```json
{
  "brand": "MinhTech",
  "warranty_months": 24,
  "colors": ["black", "silver"],
  "specs": {
    "ram_gb": 8,
    "storage_gb": 256
  },
  "available": true
}
```

Hai đối tượng có một vài khóa chung như `available` nhưng các thuộc tính khác nhau. JSON phù hợp để giữ các nhóm thuộc tính này **khi chúng không phải toàn bộ nền tảng định danh và liên kết dữ liệu nghiệp vụ**.

### 1.1. JSON có những loại giá trị nào?

| Loại JSON | Ví dụ | Lưu ý khi đưa vào RDBMS |
| --- | --- | --- |
| Object | `{"author":"Nguyễn Hà"}` | Tập các cặp khóa–giá trị, khóa là chuỗi |
| Array | `["vi","en"]` | Có thứ tự phần tử; mỗi phần tử có thể có kiểu khác nhau |
| String | `"24"` | Khác số `24`, dù giao diện có thể hiển thị giống |
| Number | `24`, `12.5` | Không tự mang đơn vị đo/đơn vị tiền tệ |
| Boolean | `true`, `false` | Khác chuỗi `"true"` hoặc số `1` |
| Null | `null` | Là giá trị trong JSON, khác với khái niệm SQL `NULL` |

JSON không có các kiểu SQL riêng như `DATE`, `TIMESTAMP WITH TIME ZONE`, `DECIMAL(12,2)` hay `UUID`. Những giá trị này thường được mã hóa bằng chuỗi/số theo **quy ước ứng dụng**, rồi phải kiểm tra khi đọc hoặc chuyển sang cột có kiểu phù hợp.

Ví dụ:

```json
{
  "sold_at": "2026-12-15T09:30:00Z",
  "price_vnd": 150000,
  "discount_rate": 0.15
}
```

Chuỗi `sold_at` có vẻ là thời gian ISO 8601, nhưng một bộ đọc JSON thông thường vẫn nhìn nó như **string**. RDBMS chỉ áp dụng kiểm tra thời gian nếu ứng dụng chuyển kiểu hoặc có cơ chế xác thực tương ứng.

## 2. Kết hợp bảng quan hệ với cột JSON

Một RDBMS không bắt buộc phải chọn **hoặc** bảng có cột cố định **hoặc** tài liệu JSON. Thiết kế kết hợp thường có ích:

- **Cột quan hệ** cho định danh, khóa liên kết, thuộc tính cần truy vấn thường xuyên, phân loại, giá trị cần kiểm tra kiểu/ràng buộc mạnh.
- **Cột JSON** cho thông số tùy từng nhóm, dữ liệu lồng nhau, thuộc tính thêm bớt với tốc độ cao nhưng ít dùng làm khóa liên kết.
- **Bảng riêng** cho các thực thể có vòng đời độc lập, nhiều bản ghi liên quan và cần khóa ngoại, giao dịch, thống kê hay ràng buộc phức tạp.

Ví dụ sơ đồ:

```mermaid
flowchart TD
    A["products: bảng cơ sở quan hệ"] --> K["product_id, sku<br/>khóa và định danh"]
    A --> C["category, price_vnd<br/>cột có kiểu và ràng buộc"]
    A --> J["attributes JSONB<br/>thuộc tính biến đổi theo sản phẩm"]
    J --> B["Sách: author, pages, languages"]
    J --> D["Thiết bị: brand, specs, warranty_months"]
    A --> O["order_items (bảng riêng)<br/>FK tới product_id"]
```

**Không nên nhét `order_items` thành một mảng JSON trong mỗi sản phẩm** nếu ứng dụng cần đếm đơn hàng, tính doanh thu, tham chiếu sản phẩm, xử lý nhiều thao tác đồng thời và ràng buộc khóa ngoại. Ngược lại, `dimensions.width_cm` hay `colors` có thể là phần JSON hợp lý khi yêu cầu truy vấn và kiểm soát kiểu đơn giản.

### 2.1. Lược đồ quan hệ mẫu với JSONB

Trong PostgreSQL:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku        TEXT NOT NULL UNIQUE,
    category   TEXT NOT NULL
               CHECK (category IN ('book', 'device')),
    price_vnd  NUMERIC(12, 0) NOT NULL
               CHECK (price_vnd >= 0),
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- Cột JSON phải chứa object ở cấp cao nhất.
    CONSTRAINT chk_attributes_object
        CHECK (jsonb_typeof(attributes) = 'object'),

    -- Sách phải có tác giả là chuỗi.
    CONSTRAINT chk_book_author
        CHECK (
            category <> 'book'
            OR (
                attributes ? 'author'
                AND jsonb_typeof(attributes -> 'author') = 'string'
            )
        )
);
```

Bảng này có một **khóa chính** và một **khóa duy nhất** độc lập với nội dung JSON. `price_vnd` nằm ở cột `NUMERIC` vì giá tiền cần định dạng, kiểm tra và tính toán đáng tin cậy. `category` ở cột quan hệ vì ứng dụng thường dùng nó để phân loại, lọc và áp dụng quy tắc khác nhau.

Điều kiện `jsonb_typeof(attributes) = 'object'` ngăn việc lưu `[]`, `"abc"` hay `null` làm toàn bộ thuộc tính sản phẩm. PostgreSQL hỗ trợ JSON hợp lệ ở cấp cao nhất là mảng, chuỗi, số, boolean hoặc null; ứng dụng ở đây chủ động yêu cầu **object**. Ràng buộc tác giả chỉ minh họa **kiểm tra một phần schema**; các khóa khác như `pages` và `warranty_months` vẫn cần quy tắc riêng nếu chúng quan trọng.

### 2.2. Dữ liệu mẫu chạy được

```sql
INSERT INTO products (
    product_id, sku, category, price_vnd, attributes
) VALUES
(
    101, 'BOOK-101', 'book', 150000,
    '{
       "author": "Nguyễn Hà",
       "pages": 320,
       "languages": ["vi", "en"],
       "dimensions": {"width_cm": 14, "height_cm": 21},
       "available": true,
       "isbn": null
     }'::jsonb
),
(
    102, 'BOOK-102', 'book', 90000,
    '{
       "author": "Trần Minh",
       "pages": 180,
       "languages": ["vi"],
       "available": false
     }'::jsonb
),
(
    201, 'DEVICE-201', 'device', 2900000,
    '{
       "brand": "MinhTech",
       "warranty_months": 24,
       "colors": ["black", "silver"],
       "specs": {"ram_gb": 8, "storage_gb": 256},
       "available": true
     }'::jsonb
);
```

Có ba hàng **trong cùng một bảng cơ sở**. Không cần bổ sung các cột `author`, `ram_gb` hay `colors` cho toàn bộ sản phẩm, nhưng vẫn giữ được các quy tắc quan hệ chung.

Trong ứng dụng thật, nên dùng **truy vấn có tham số** và bộ mã hóa JSON chuẩn của driver. Chuỗi JSON literal ở ví dụ chỉ để người học dễ chạy độc lập.

## 3. `json` và `jsonb` trong PostgreSQL khác nhau thế nào?

PostgreSQL có cả hai kiểu. Cả `json` và `jsonb` đều kiểm tra đầu vào là JSON hợp lệ, nhưng cách lưu và xử lý khác nhau.

| Đặc tính | `json` | `jsonb` |
| --- | --- | --- |
| Dạng lưu | Văn bản JSON đầu vào đã được xác thực | Biểu diễn nhị phân đã phân rã để xử lý JSON |
| Giữ khoảng trắng/thứ tự khóa nguyên gốc | Thường giữ nguyên văn bản đầu vào | Không giữ thứ tự khóa hay khoảng trắng như văn bản gốc |
| Khóa trùng trong cùng object | Giữ những khóa trùng trong văn bản gốc | Chỉ giữ giá trị cuối cho khóa trùng |
| Truy vấn và chỉ mục | Có chức năng đọc/xử lý nhưng lựa chọn toán tử/chỉ mục khác | Hỗ trợ nhiều toán tử và chỉ mục JSONB, thường thuận tiện để tìm kiếm |
| Trường hợp cân nhắc | Cần giữ biểu diễn JSON gốc theo yêu cầu cụ thể | Phổ biến khi muốn truy vấn, lọc và đánh chỉ mục nội dung JSON |

Ví dụ:

```sql
SELECT
    '{"x": 1, "x": 2}'::json  AS json_text,
    '{"x": 1, "x": 2}'::jsonb AS jsonb_value;
```

Với `jsonb`, khóa `x` chỉ còn giá trị cuối là `2`. Thứ tự các khóa trong object **không nên được coi là thông tin nghiệp vụ**, kể cả nếu một công cụ hiển thị theo thứ tự cố định. Nếu cần kiểm chứng chữ ký trên nội dung JSON nguyên văn hoặc giữ nguyên byte đầu vào, phải có chiến lược lưu nội dung gốc và chuẩn hóa chữ ký riêng; `jsonb` không giữ nguyên biểu diễn ký tự.

**Lưu ý:** đây là khác biệt riêng của PostgreSQL. Ở MySQL có kiểu `JSON` với cách lưu và hàm riêng; SQLite cung cấp các hàm JSON với cơ chế lưu trữ phụ thuộc phiên bản/cách dùng; SQL Server có các hàm và khả năng JSON thay đổi theo phiên bản. Các sản phẩm cùng hỗ trợ JSON nhưng **không đồng nhất về cú pháp, chỉ mục và hành vi cập nhật**.

## 4. Đọc thuộc tính JSON bằng SQL

Những toán tử quan trọng của PostgreSQL:

| Toán tử / hàm | Tác dụng | Ví dụ |
| --- | --- | --- |
| `->` | Lấy trường/phần tử dưới dạng JSON/JSONB | `attributes -> 'author'` |
| `->>` | Lấy trường/phần tử dưới dạng **text SQL** | `attributes ->> 'author'` |
| `#>` | Lấy giá trị ở đường dẫn lồng nhau dưới dạng JSONB | `attributes #> '{specs,ram_gb}'` |
| `#>>` | Lấy giá trị ở đường dẫn lồng nhau dưới dạng text | `attributes #>> '{specs,ram_gb}'` |
| `?` | Kiểm tra sự tồn tại của **khóa object cấp cao nhất** với toán tử này | `attributes ? 'author'` |
| `@>` | Kiểm tra JSONB bên trái chứa cấu trúc/giá trị bên phải | `attributes @> '{"available":true}'::jsonb` |
| `jsonb_array_elements_text` | Mở rộng một mảng JSONB thành nhiều hàng văn bản | Xem ví dụ `LATERAL` bên dưới |

### 4.1. Chọn trường động như cột trong kết quả

```sql
SELECT
    sku,
    attributes ->> 'author' AS author,
    attributes ->> 'pages' AS pages_text
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Kết quả từ dữ liệu mẫu:

| sku | author | pages_text |
| --- | --- | --- |
| BOOK-101 | Nguyễn Hà | 320 |
| BOOK-102 | Trần Minh | 180 |

Dù giá trị `pages` trong JSON là **number**, `->>` trả về **text**. Nếu cần so sánh số học, phải chuyển kiểu an toàn theo schema dữ liệu:

```sql
SELECT sku, (attributes ->> 'pages')::INTEGER AS pages
FROM products
WHERE category = 'book'
  AND (attributes ->> 'pages')::INTEGER >= 300;
```

Kết quả là `BOOK-101` với 320 trang. **Giả định quan trọng:** dữ liệu sách ở bảng hiện tại đã được kiểm tra `pages` là số nguyên hợp lệ. Nếu có JSON như `{"pages":"ba trăm"}` hoặc số không chuyển được sang `INTEGER`, phép ép kiểu có thể báo lỗi. Không được coi một cột `JSONB` là đã tự kiểm tra kiểu của mọi thuộc tính bên trong.

### 4.2. Lọc bằng cấu trúc JSONB

```sql
SELECT sku
FROM products
WHERE attributes @> '{"available": true}'::jsonb
ORDER BY sku;
```

Kết quả: `BOOK-101` và `DEVICE-201`. Toán tử `@>` kiểm tra đối tượng JSONB có cặp khóa–giá trị `available: true` phù hợp. Nó **khác** với việc chỉ kiểm tra khóa `available` tồn tại: `BOOK-102` có khóa đó nhưng giá trị là `false`.

Khi lọc thuộc tính mảng của sách:

```sql
SELECT sku
FROM products
WHERE category = 'book'
  AND attributes @> '{"languages": ["en"]}'::jsonb;
```

Kết quả: `BOOK-101`. Với JSONB, việc kiểm tra mảng chứa phần tử theo toán tử `@>` có các quy tắc containment riêng; đừng tự suy rằng mọi thứ tự hay mọi phần tử của mảng phải trùng tuyệt đối. Hãy đối chiếu theo mục đích truy vấn.

### 4.3. Đọc đường dẫn lồng nhau

```sql
SELECT
    sku,
    attributes #>> '{specs,ram_gb}' AS ram_gb_text
FROM products
WHERE category = 'device';
```

Kết quả: `DEVICE-201` và `ram_gb_text = '8'`. Vì `#>>` trả về text, muốn dùng giá trị này như số thì phải chuyển kiểu theo quy tắc đã xác thực.

Một cú pháp khác để đọc lồng nhau:

```sql
SELECT
    sku,
    attributes -> 'specs' ->> 'storage_gb' AS storage_gb_text
FROM products
WHERE category = 'device';
```

Câu này trả `256` dưới dạng văn bản.

### 4.4. Mở rộng mảng thành nhiều hàng

Nếu giao diện cần tìm kiếm/tổng hợp ngôn ngữ hỗ trợ trên từng sách, có thể trải mảng thành kết quả hàng–cột:

```sql
SELECT p.sku, lang.language
FROM products AS p
CROSS JOIN LATERAL
     jsonb_array_elements_text(p.attributes -> 'languages')
     AS lang(language)
WHERE p.category = 'book'
ORDER BY p.sku, lang.language;
```

Kết quả:

| sku | language |
| --- | --- |
| BOOK-101 | en |
| BOOK-101 | vi |
| BOOK-102 | vi |

`LATERAL` cho phép hàm bên phải dùng giá trị từ hàng `p` bên trái. Hàm `jsonb_array_elements_text` chỉ phù hợp khi giá trị đầu vào thực sự là mảng; nếu thuộc tính có kiểu khác, câu truy vấn có thể lỗi. Với dữ liệu không kiểm soát được, cần kiểm tra kiểu/cấu trúc và có đường xử lý thay thế. Khi mảng lớn hoặc cần quan hệ phức tạp giữa các phần tử, **bảng con có hàng riêng** có thể phù hợp hơn.

## 5. Khóa thiếu, JSON `null` và SQL `NULL`

Đây là khác biệt quan trọng nhất khi xử lý dữ liệu bán cấu trúc trong SQL.

Xét hai object:

```json
{"isbn": null}
```

```json
{}
```

Trong object thứ nhất, khóa `isbn` **có tồn tại** nhưng giá trị là **JSON null**. Trong object thứ hai, khóa `isbn` **không tồn tại**. Khi truy vấn, SQL còn có giá trị `NULL` biểu thị dữ liệu chưa biết/không có, nên cần phân biệt ba trạng thái.

### 5.1. Minh họa với các toán tử PostgreSQL

```sql
WITH examples(label, doc) AS (
    VALUES
        ('json_null', '{"isbn": null}'::jsonb),
        ('missing',   '{}'::jsonb),
        ('string',    '{"isbn": "9780000000001"}'::jsonb)
)
SELECT
    label,
    doc ? 'isbn' AS has_isbn,
    jsonb_typeof(doc -> 'isbn') AS json_value_type,
    doc ->> 'isbn' AS isbn_as_text
FROM examples
ORDER BY label;
```

Diễn giải kết quả:

| label | has_isbn | json_value_type | isbn_as_text |
| --- | --- | --- | --- |
| json_null | true | `null` (văn bản tên kiểu JSON) | SQL `NULL` |
| missing | false | SQL `NULL` | SQL `NULL` |
| string | true | `string` | `9780000000001` |

`doc -> 'isbn'` trả về **JSONB null** khi khóa có mặt với giá trị JSON `null`, còn nếu khóa không có thì trả về **SQL NULL**. Cả hai có thể trông giống “null” trong một công cụ hiển thị, nhưng hành vi toán tử kiểm tra khóa/kiểu khác nhau.

Có thể kiểm tra trực tiếp:

```sql
SELECT
    ('{"isbn":null}'::jsonb -> 'isbn') IS NULL AS json_null_is_sql_null,
    ('{}'::jsonb -> 'isbn') IS NULL AS missing_is_sql_null;
```

Kết quả: `false` rồi `true`. Khi dùng `->>`, cả trường JSON null lẫn trường thiếu thường trở thành SQL `NULL`, nên việc phân biệt cần toán tử `?` hoặc kiểm tra kiểu trước đó.

### 5.2. `NULL` làm thay đổi kết quả biểu thức điều kiện

Trong SQL, `NULL = 'x'` hay `NULL <> 'x'` không cho kết quả `TRUE` thông thường, mà là `UNKNOWN`. Việc lấy trường JSON bằng `->>` rồi so sánh có thể bỏ qua những hàng có giá trị thiếu. Tùy nghiệp vụ, đó có thể đúng hoặc tạo lỗi âm thầm.

Nếu cần ba nhóm “có ISBN thật”, “khóa tồn tại nhưng null”, “khóa thiếu”, hãy kiểm tra sự tồn tại và kiểu thay vì chỉ dùng `COALESCE` để gộp các trạng thái thành một chuỗi rỗng.

### 5.3. Chuẩn hóa kiểu và giá trị mặc định

Dữ liệu `{"pages":320}` và `{"pages":"320"}` có kiểu JSON khác nhau. Khi một nguồn bên ngoài gửi giá trị hỗn hợp, phép so sánh số trong SQL có thể cần làm sạch và chuyển kiểu. Cách tốt hơn cho dữ liệu quan trọng là **xác thực ngay khi ghi**:

- Chỉ nhận `pages` là số nguyên dương trong ứng dụng/API hoặc constraint phù hợp.
- Ghi thống nhất boolean `true/false`, không trộn `"true"`/`"false"` và `1/0`.
- Dùng chuẩn thời gian và múi giờ rõ ràng nếu thời gian phải nằm trong JSON.
- Phân biệt **không gửi trường**, **gửi null để xóa giá trị**, và **gửi giá trị mặc định** trong API cập nhật.

Không có quy tắc chung rằng mọi khóa thiếu đều nên trở thành JSON null. Đó là quyết định nghiệp vụ và phải được mô tả.

## 6. Cập nhật một phần dữ liệu JSONB

Lưu JSON không làm SQL mất khả năng giao dịch. PostgreSQL có thể thay đổi giá trị `jsonb` thông qua `UPDATE` trong cùng transaction với cột quan hệ khác.

### 6.1. Sửa một đường dẫn bằng `jsonb_set`

Ví dụ tạm thời đánh dấu sách `BOOK-101` là không có sẵn:

```sql
BEGIN;

UPDATE products
SET attributes = jsonb_set(
    attributes,
    '{available}',
    'false'::jsonb,
    true
)
WHERE sku = 'BOOK-101';

SELECT sku, attributes -> 'available' AS available_json
FROM products
WHERE sku = 'BOOK-101';

ROLLBACK;
```

Trong transaction, kết quả đọc thấy JSON boolean `false`. `ROLLBACK` hoàn tác cập nhật, giữ nguyên dữ liệu mẫu để có thể tiếp tục bài tập. Đối số thứ tư `true` yêu cầu tạo khóa đích khi có thể; nếu đường dẫn đi qua một object trung gian không tồn tại, hành vi tạo đường dẫn cần được kiểm tra theo quy tắc hàm, không nên suy rằng toàn bộ cây lồng nhau luôn được tạo tự động.

Cập nhật thuộc tính lồng nhau đã tồn tại:

```sql
BEGIN;

UPDATE products
SET attributes = jsonb_set(
    attributes,
    '{specs,ram_gb}',
    '16'::jsonb,
    false
)
WHERE sku = 'DEVICE-201';

SELECT sku, attributes #>> '{specs,ram_gb}' AS ram_gb_text
FROM products
WHERE sku = 'DEVICE-201';

ROLLBACK;
```

Ở đây, `false` ở đối số cuối không tạo khóa đích mới. Vì đường dẫn `specs.ram_gb` tồn tại trong dữ liệu mẫu, lệnh đổi giá trị logic từ 8 sang 16 trong transaction.

### 6.2. Thêm và bỏ thuộc tính

```sql
BEGIN;

-- Thêm một thuộc tính cấp cao nhất.
UPDATE products
SET attributes = attributes || '{"edition": 2}'::jsonb
WHERE sku = 'BOOK-101';

-- Xóa thuộc tính cấp cao nhất theo tên khóa.
UPDATE products
SET attributes = attributes - 'edition'
WHERE sku = 'BOOK-101';

ROLLBACK;
```

Toán tử `||` với hai object ở ví dụ thực hiện kết hợp **ở cấp cao nhất**, không phải phép gộp đệ quy mọi object lồng nhau. Nếu cả hai object có cùng khóa, quy tắc hợp nhất của JSONB có thể thay giá trị cũ bằng giá trị mới. Không nên dùng nó thay cho quy trình merge sâu mà không kiểm tra cấu trúc.

### 6.3. Tác động khi có hai giao dịch đồng thời

Giả sử hai người đồng thời chỉnh hai thuộc tính của cùng sản phẩm. Nếu cả hai client **đọc JSON về bộ nhớ, tự sửa rồi gửi một giá trị JSON toàn bộ** theo dữ liệu cũ, cập nhật đến sau có thể làm mất thay đổi của người trước (*lost update* ở tầng ứng dụng).

Phép `UPDATE ... SET attributes = jsonb_set(attributes, ...)` được thực thi tại DBMS dựa trên giá trị cột đang được cập nhật và cơ chế khóa/đồng thời của DBMS, có thể giảm loại lỗi ghi đè do client tự ghép lại toàn bộ JSON. Tuy nhiên, **không nên suy rằng mọi quy tắc nghiệp vụ liên quan nhiều bước đều tự an toàn**: cần chọn transaction isolation, khóa, điều kiện phiên bản hoặc cơ chế thử lại phù hợp.

Với dữ liệu **tồn kho, số dư, trạng thái thanh toán** hoặc bất biến đòi hỏi đồng thời chính xác, nên cân nhắc đưa giá trị ra cột có kiểu và thao tác có điều kiện:

```sql
-- Minh họa một bảng tồn kho quan hệ riêng.
-- Chỉ giảm tồn khi còn đủ và kiểm tra số hàng RETURNING.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101 AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

Khung này giả định bảng `inventory` đã tồn tại trong hệ thống nghiệp vụ; nó **không phải lệnh chạy độc lập trên bảng `products` của ví dụ**. Điểm cần học là giới hạn và bất biến của dữ liệu nghiệp vụ quan trọng nên được diễn đạt bằng kiểu, ràng buộc và transaction rõ ràng, thay vì “để mọi thứ trong JSON cho linh hoạt”.

## 7. Ràng buộc và tính toàn vẹn với JSON

Lưu JSON vào một cột quan hệ **không tự động vô hiệu hóa kiểm tra kiểu hay constraint của DBMS**, nhưng phạm vi kiểm tra mặc định thường chỉ xác định được cột chứa JSON hợp lệ. Những quy tắc bên trong vẫn phải được thiết kế.

### 7.1. Kiểm tra hình dạng object

Ta đã dùng:

```sql
CHECK (jsonb_typeof(attributes) = 'object')
```

Nó ngăn lưu JSON array/scalar ở cấp cao nhất. Nhưng object `{"pages": "không rõ"}` vẫn là object hợp lệ. Cần thêm những kiểm tra tương ứng với nghiệp vụ.

### 7.2. Ràng buộc theo loại sản phẩm

Ví dụ chỉ chấp nhận sách có tác giả dạng chuỗi, đã nằm trong bảng `products`:

```sql
CONSTRAINT chk_book_author
CHECK (
    category <> 'book'
    OR (
        attributes ? 'author'
        AND jsonb_typeof(attributes -> 'author') = 'string'
    )
)
```

Trên PostgreSQL, một `CHECK` có biểu thức ra `TRUE` hoặc `NULL` có thể được coi là thỏa; muốn buộc khóa tồn tại, nên kết hợp kiểm tra `attributes ? 'author'` để trường thiếu không lọt qua. Với bài toán số nguyên dương hoặc định dạng ISBN, việc kiểm tra toàn diện còn khó hơn; cần xác định bộ quy tắc cụ thể.

### 7.3. Khi nào nên tách một thuộc tính khỏi JSON?

Nếu `sku` cần duy nhất, nó phù hợp làm cột `UNIQUE`. Nếu `supplier_id` tham chiếu bảng nhà cung cấp, nên cân nhắc cột `supplier_id` có **FOREIGN KEY**. Nếu `price_vnd` cần so sánh, làm tròn, tổng hợp và ràng buộc giá không âm, cột `NUMERIC` là cách rõ ràng.

Một chỉ mục biểu thức hoặc cột sinh (*generated column*) có thể đưa một giá trị JSON ra bề mặt quan hệ, nhưng **không có nghĩa mọi ràng buộc khóa ngoại và duy nhất trở nên tự động**. Muốn toàn vẹn tham chiếu và schema chặt chẽ, hãy đánh giá một cột/bảng quan hệ thực sự.

| Câu hỏi | Nghiêng về cột/bảng quan hệ | Nghiêng về JSON |
| --- | --- | --- |
| Trường xuất hiện ở hầu hết hàng? | Có, và là thuộc tính cốt lõi | Có thể nếu cấu trúc vẫn biến thiên nhiều |
| Cần `NOT NULL`, `UNIQUE`, FK, kiểm tra số học? | Thường thuận lợi hơn | Cần constraint/validation tùy chỉnh |
| Cần JOIN và tổng hợp thường xuyên? | Thường phù hợp hơn | Truy vấn đường dẫn và ép kiểu có thể phức tạp |
| Thuộc tính chỉ có ở vài loại bản ghi? | Có thể tạo bảng chuyên biệt | JSON giúp giảm độ cồng kềnh ban đầu |
| Có nested object hoặc array nhỏ đọc cùng thực thể? | Có thể tách bảng nếu cần truy vấn từng phần tử | JSON thường tiện |
| Phần tử có vòng đời và giao dịch độc lập? | Nên cân nhắc bảng con | Tránh nhúng danh sách lớn khó cập nhật |

**Chuẩn hóa** trong mô hình quan hệ giúp tránh bất thường cập nhật. JSON có thể dẫn đến **phi chuẩn hóa có chủ đích**; cần nhớ những bản sao thông tin trong JSON cũng phải có chính sách đồng bộ. Không nên tự động sao chép thông tin khách hàng vào hàng nghìn JSON đơn hàng nếu ứng dụng yêu cầu dữ liệu hiện hành nhất quán.

## 8. Chỉ mục và hiệu năng truy vấn JSONB

Một cột JSON có thể chứa nhiều thông tin, nhưng không có nghĩa mọi phép tìm trong đó có hiệu năng như tra khóa chính. Trong PostgreSQL, có hai hướng chỉ mục phổ biến để học: **GIN trên JSONB** và **chỉ mục biểu thức trên một đường dẫn cụ thể**.

### 8.1. Chỉ mục GIN cho truy vấn containment

```sql
CREATE INDEX idx_products_attributes_gin
ON products USING GIN (attributes);

EXPLAIN
SELECT sku
FROM products
WHERE attributes @> '{"available": true}'::jsonb;
```

GIN có thể hỗ trợ các toán tử JSONB phù hợp, trong đó có `@>` với cấu hình/operator class thích hợp. Chỉ mục GIN mặc định của JSONB và `jsonb_path_ops` khác nhau về kích thước cũng như những toán tử được hỗ trợ; ví dụ một số truy vấn kiểm tra tồn tại khóa `?` không được hỗ trợ giống nhau bởi mọi operator class.

**Không được kết luận rằng truy vấn chắc chắn dùng GIN**: với ba hàng trong dữ liệu mẫu, bộ tối ưu có thể chọn quét bảng vì rẻ hơn. `EXPLAIN` cho biết kế hoạch dự kiến; `EXPLAIN (ANALYZE, BUFFERS)` giúp quan sát thực thi khi chạy trong môi trường thử nghiệm phù hợp.

### 8.2. Chỉ mục biểu thức cho trường được dùng nhiều

Nếu hệ thống liên tục lọc sách theo số trang, có thể tạo chỉ mục trên **biểu thức** chuyển giá trị JSON thành số:

```sql
CREATE INDEX idx_products_book_pages
ON products (((attributes ->> 'pages')::INTEGER))
WHERE category = 'book';

EXPLAIN
SELECT sku
FROM products
WHERE category = 'book'
  AND (attributes ->> 'pages')::INTEGER >= 300;
```

Ví dụ này giả định **mọi hàng `category='book'` đều có `pages` là số nguyên chuyển kiểu hợp lệ**. Nếu có chuỗi không phải số hoặc số vượt khoảng `INTEGER`, thao tác tạo chỉ mục, cập nhật hoặc truy vấn có thể lỗi. Vì thế, nếu trường được truy vấn nhiều đến mức phải xây chỉ mục biểu thức, cũng nên cân nhắc **đưa trường ra cột `INTEGER` và ràng buộc rõ ràng**.

### 8.3. Chi phí của chỉ mục và JSON lớn

| Vấn đề | Tác động | Cách xử lý |
| --- | --- | --- |
| JSONB chứa nhiều thuộc tính | Đọc/gửi cả object lớn tốn I/O, RAM và mạng | Chọn đúng cột/đường dẫn cần trả, giới hạn kết quả |
| GIN trên document lớn | Tốn dung lượng và tăng công việc khi ghi/cập nhật | Chọn toán tử và operator class theo truy vấn thực |
| Cập nhật nhiều thuộc tính cùng hàng | Có thể tạo bản ghi mới theo cơ chế MVCC và tăng tranh chấp | Đo lượng ghi, cân nhắc tách bảng/thuộc tính thường thay đổi |
| Ép kiểu trong điều kiện | Có thể lỗi nếu schema không đồng nhất; thiếu index dễ tốn CPU | Kiểm tra schema, dùng index biểu thức hoặc cột có kiểu |
| Lọc nội dung nested array tùy ý | Có thể phải mở rộng và quét nhiều phần tử | Thiết kế cấu trúc truy cập, bảng con hoặc hệ tìm kiếm thích hợp |
| Truy vấn JSON trên dữ liệu nhỏ | Thường nhanh dù chưa có index | Kiểm tra khi dữ liệu lớn, dùng thống kê và kế hoạch thực |

Một ứng dụng có hàng triệu hàng JSON nên xác định **mẫu truy cập và độ chọn lọc** trước khi quyết định index. Chỉ mục không thể bù đắp mọi hạn chế của một lược đồ lưu dữ liệu chưa phù hợp.

## 9. JSON không đồng nghĩa hệ cơ sở dữ liệu tài liệu

RDBMS lưu JSON vẫn giữ nguyên các khả năng nền tảng của hệ quan hệ: **bảng, khóa, JOIN, transaction, SQL, quản lý người dùng và backup/restore** theo sản phẩm. Không vì có cột JSON mà toàn hệ tự biến thành document database.

So sánh ở mức nguyên tắc:

| Chủ đề | RDBMS + JSON | Document database |
| --- | --- | --- |
| Mô hình tổ chức chính | Bảng quan hệ; JSON là một kiểu cột | Tài liệu/document là đối tượng lưu trữ chính |
| Mối liên kết dữ liệu | JOIN, khóa ngoại trên cột quan hệ, transaction theo khả năng DBMS | Cách tham chiếu/gộp và transaction phụ thuộc sản phẩm |
| Linh hoạt thuộc tính | Nằm trong cột JSON; phần cốt lõi có thể có schema chặt | Tài liệu thường có trường biến đổi; vẫn có thể hỗ trợ schema validation |
| Truy vấn | SQL và các toán tử/hàm JSON riêng | API/ngôn ngữ truy vấn tùy DBMS |
| Chỉ mục | B-tree/GIN/expression và những loại DBMS hỗ trợ | Chỉ mục trường/tài liệu theo khả năng sản phẩm |
| Đánh đổi | Kết hợp quan hệ mạnh và thuộc tính linh hoạt | Mô hình tài liệu có thể khớp với thao tác đọc/ghi nguyên tài liệu |

Không có quy tắc “JSON luôn nhanh hơn JOIN”, cũng không có quy tắc “document DB không có transaction”. Lựa chọn công nghệ phải xét **mẫu dữ liệu, mẫu truy cập, bảo đảm nhất quán và chi phí vận hành cụ thể**.

## 10. Chọn lưu JSON hay chuẩn hóa: ba tình huống thực tế

### 10.1. Thông số sản phẩm biến đổi theo loại

`products.attributes` có thể phù hợp cho trường `dimensions`, `colors`, `languages` khi giao diện đọc cả phần thông số và không cần giao dịch độc lập trên từng mục.

Nếu `warranty_months` trở thành điều kiện lọc phổ biến cho toàn bộ thiết bị và cần kiểm tra trong nhiều quy trình, có thể đưa nó thành **cột typed** trong bảng thiết bị hoặc một bảng chuyên biệt `device_details` có khóa ngoại đến `products`. Quyết định dựa trên số hàng, query plan, tần suất cập nhật, constraint và mức độ phức tạp mong muốn.

### 10.2. Payload sự kiện thay đổi theo phiên bản

Một hệ thống ghi sự kiện có thể dùng:

```sql
CREATE TABLE business_events (
    event_id     BIGINT PRIMARY KEY,
    event_type   TEXT NOT NULL,
    occurred_at  TIMESTAMPTZ NOT NULL,
    schema_ver   INTEGER NOT NULL CHECK (schema_ver > 0),
    payload      JSONB NOT NULL
                 CHECK (jsonb_typeof(payload) = 'object')
);
```

`event_id`, `event_type`, `occurred_at` và `schema_ver` ở cột quan hệ để định danh, định tuyến, lọc và quản lý vòng đời. `payload` có thể khác giữa `order_created` và `product_updated`. Cột `schema_ver` cho biết ứng dụng hoặc pipeline phải giải mã sự kiện theo **phiên bản schema nào**; chính cột này không tự kiểm chứng nội dung JSON.

Nếu sự kiện được chuyển vào kho dữ liệu, pipeline cần xác định quy tắc đọc từng phiên bản, chuẩn hóa kiểu, xử lý trường thiếu, trùng lặp và dữ liệu đến trễ. JSON thuận tiện cho việc nhận dữ liệu nhưng **không thay thế quản trị schema khi phân tích**.

### 10.3. Dòng đơn hàng và tồn kho

Một đơn mua nhiều sản phẩm cần quản lý số lượng, đơn giá tại thời điểm mua, khóa tham chiếu sản phẩm và tổng tiền. Nếu dùng một mảng JSON duy nhất để lưu mọi dòng đơn, ứng dụng có thể khó kiểm soát ràng buộc tham chiếu và cập nhật từng dòng.

Đối với hệ bán hàng đòi hỏi tính đúng đắn cao, bảng `orders` và `order_items` với `FOREIGN KEY`, `CHECK (quantity > 0)` và transaction thường là lựa chọn rõ ràng. Tuy nhiên, một **snapshot địa chỉ giao hàng** hoặc **thông tin mở rộng ít biến đổi** trong `orders.metadata` có thể lưu JSON nếu có quy tắc phiên bản và bảo vệ dữ liệu cá nhân thích hợp.

Đây là một ví dụ của **mô hình lai (hybrid modeling)**: quan hệ dùng cho sự thật nghiệp vụ cốt lõi; JSON dùng cho phần biến thiên cần lưu cùng thực thể.

## 11. Thay đổi schema và quản lý chất lượng dữ liệu JSON

Một cột JSON làm việc thêm thuộc tính mới dễ hơn vì có thể không phải `ALTER TABLE` ngay lập tức. Đổi lại, lược đồ của JSON thường tồn tại trong tài liệu API, mã ứng dụng, quy tắc validation và dữ liệu lịch sử.

Giả sử phiên bản 1 lưu `{"warranty_months":24}`, phiên bản 2 đổi thành `{"warranty":{"months":24,"provider":"A"}}`. Nếu không có kế hoạch migration, những truy vấn đọc theo khóa cũ có thể trả SQL `NULL` mà không báo lỗi.

### 11.1. Quy trình thay đổi an toàn

1. **Định nghĩa schema và quy tắc phiên bản:** thuộc tính nào bắt buộc, kiểu và đơn vị nào được chấp nhận, ý nghĩa của khóa thiếu/null.
2. **Thêm đường đọc tương thích:** khi chuyển đổi, ứng dụng biết xử lý cả dữ liệu cũ và mới nếu cần.
3. **Backfill có kiểm soát:** cập nhật dữ liệu cũ theo từng lô, theo dõi số hàng và lỗi; bảo đảm có cơ chế dừng/tiếp tục.
4. **Chuyển luồng ghi:** ứng dụng ghi đúng cấu trúc mới; nếu có giai đoạn ghi hai dạng, cần giới hạn thời gian và tránh hai nguồn sự thật mâu thuẫn.
5. **Giám sát và thu hồi dạng cũ:** đo tỷ lệ object thiếu trường, sai kiểu, lỗi query; chỉ xóa hỗ trợ cũ khi dữ liệu và client đã chuyển đổi.
6. **Kiểm tra kết quả:** so sánh số lượng, tổng giá trị và vài mẫu dữ liệu trước/sau để phát hiện sai lệch.

### 11.2. Nguồn kiểm tra schema

- **Tầng API/ứng dụng:** JSON Schema hoặc bộ validator tương ứng để kiểm tra thuộc tính, kiểu, khoảng giá trị, trường bắt buộc và cấu trúc mảng. Đây là lựa chọn thiết kế, không phải tính năng mặc định bắt buộc của mọi RDBMS.
- **DBMS:** kiểu `jsonb` kiểm tra JSON hợp lệ, `CHECK` có thể kiểm tra một số điều kiện, cột quan hệ giữ khóa/ràng buộc quan trọng.
- **Tầng dữ liệu/ETL:** kiểm tra kiểu, thống kê khóa lạ, xử lý phiên bản và đối soát để phục vụ kho dữ liệu.

**Schema validation phải có chủ sở hữu**: nếu ứng dụng A kiểm tra một cách và ứng dụng B ghi trực tiếp DB theo cách khác, dữ liệu có thể bị lệch. Quy tắc quan trọng nên được bảo vệ ở ranh giới ghi và, khi phù hợp, bởi ràng buộc của DBMS.

## 12. Bảo mật, giao dịch và vận hành cột JSON

### 12.1. Truy vấn có tham số

Không xây câu SQL bằng nối chuỗi JSON từ người dùng:

```text
KHÔNG NÊN:
sql = "INSERT ... VALUES ('" + user_json + "')"
```

Hãy dùng prepared statement/binding của driver. Ví dụ hình thức placeholder của PostgreSQL ở mức khái niệm:

```sql
INSERT INTO business_events (
    event_id, event_type, occurred_at, schema_ver, payload
)
VALUES ($1, $2, $3, $4, $5::jsonb);
```

Ở đây `$1` đến `$5` là placeholder được driver gán giá trị, không phải câu SQL cần tự thay bằng chuỗi concatenation. Dùng bộ mã hóa JSON phù hợp và xử lý lỗi parse/validation. Truy vấn có tham số bảo vệ khỏi SQL injection nhưng **không tự đảm bảo nội dung JSON đúng nghiệp vụ**.

### 12.2. Phân quyền và dữ liệu nhạy cảm

Nếu toàn bộ JSON chứa địa chỉ, email, token bí mật và thông tin người dùng, một thao tác `SELECT attributes` hoặc ghi log payload có thể vô tình tiết lộ nhiều thông tin. Cần phân quyền phù hợp, tránh log dữ liệu nhạy cảm, mã hóa khi cần, kiểm soát thời gian lưu giữ và nêu rõ trường nào được trả về API.

Một cột JSON lớn làm **phân quyền từng trường** khó thiết kế hơn tùy DBMS và kiến trúc ứng dụng. Với dữ liệu nhạy cảm có chính sách truy cập khác nhau, cân nhắc tách cột/bảng, view hoặc lớp truy cập kiểm soát chặt hơn.

### 12.3. Sao lưu, replication và giám sát

JSON là dữ liệu của DBMS nên chịu tác động bởi backup, replication, transaction log, vacuum/compaction và cơ chế khôi phục của hệ tương ứng. Các thao tác update `jsonb` lớn có thể tăng lượng dữ liệu ghi, log và kích thước chỉ mục. Cần đo theo workload thực, không giả định chỉ đổi một khóa JSON là luôn ghi đúng vài byte xuống ổ đĩa.

Các tín hiệu cần theo dõi gồm: kích thước bản ghi JSON, thời gian truy vấn, số hàng quét, kích thước và chi phí cập nhật GIN, tốc độ tăng log/backup, lỗi chuyển kiểu và tỷ lệ payload sai schema. Có thể dùng `EXPLAIN` và công cụ quan sát DBMS để kiểm tra đường thực thi thay vì dựa vào cảm giác.

## 13. Những lỗi hiểu sai hay gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Có cột JSON nghĩa là DBMS không còn schema.” | Bảng vẫn có schema và constraint; cấu trúc JSON cần quy tắc/schema ở những tầng thích hợp. |
| “JSON number và JSON string chứa chữ số là như nhau.” | `320` khác `"320"`; `->>` trả text, muốn so sánh số phải kiểm tra/chuyển kiểu. |
| “Trường JSON thiếu giống trường có JSON null trong mọi truy vấn.” | Với `->` và `?` có thể phân biệt; `->>` có thể làm cả hai thành SQL `NULL`. |
| “Chỉ cần JSON hợp lệ thì dữ liệu nghiệp vụ hợp lệ.” | JSON hợp lệ chỉ bảo đảm cú pháp; không bảo đảm giá tiền, đơn vị, tham chiếu, thuộc tính bắt buộc. |
| “`jsonb` giữ đúng thứ tự khóa và định dạng đầu vào.” | PostgreSQL `jsonb` lưu biểu diễn phân rã; không giữ nguyên thứ tự, khoảng trắng và các khóa trùng. |
| “`->>` luôn trả đúng kiểu JSON ban đầu.” | `->>` trả về text SQL; cần kiểm tra/ép kiểu khi tính toán. |
| “JSONB có thể dùng GIN nên không cần thiết kế lược đồ.” | GIN có chi phí và giới hạn; cột có kiểu vẫn tốt hơn cho nhiều khóa/ràng buộc lõi. |
| “`UPDATE jsonb_set` chỉ sửa vài byte nên luôn rẻ.” | Chi phí vật lý phụ thuộc MVCC, lưu trữ, chỉ mục và kích thước tài liệu. |
| “Gộp toàn bộ dữ liệu thành một JSON sẽ giúp tránh JOIN và luôn nhanh.” | Có thể gây cập nhật khó, tăng tranh chấp, mất ràng buộc và tốn chi phí truy vấn. |
| “RDBMS + JSON giống hệt document DB.” | RDBMS vẫn tổ chức quanh bảng, khóa và transaction; document DB có mô hình và khả năng riêng. |
| “Đổi cấu trúc JSON không cần migration.” | Có thể không cần `ALTER TABLE`, nhưng code đọc/ghi, dữ liệu cũ, validation và phân tích vẫn phải thay đổi. |
| “View/báo cáo từ JSON luôn dùng được để kiểm tra trạng thái thời gian thực.” | Phụ thuộc nguồn dữ liệu, snapshot, transaction isolation, replication và độ trễ làm mới. |

## 14. Thực hành: thiết kế và truy vấn danh mục sản phẩm

Hãy chạy mục 2 để tạo ba bản ghi trong PostgreSQL, rồi thử các bài sau.

### Bài 1 – Nhận diện loại dữ liệu

Với object:

```json
{
  "weight_kg": 1.25,
  "weight_text": "1.25",
  "tags": ["fragile", "new"],
  "on_sale": false,
  "discount": null
}
```

Hãy phân loại từng giá trị theo JSON type và trả lời: tại sao phép tính `weight_text * 2` không nên thực hiện khi chưa xác thực/chuyển kiểu? `discount` có khác trường không tồn tại không?

### Bài 2 – Truy vấn hai cuốn sách

Viết SQL trả `sku`, tác giả và số trang dạng số nguyên cho tất cả sách, sắp theo `sku`.

Gợi ý:

```sql
SELECT
    sku,
    attributes ->> 'author' AS author,
    (attributes ->> 'pages')::INTEGER AS pages
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Kết quả mong đợi:

| sku | author | pages |
| --- | --- | ---: |
| BOOK-101 | Nguyễn Hà | 320 |
| BOOK-102 | Trần Minh | 180 |

### Bài 3 – Lọc JSONB theo điều kiện

Viết câu tìm tất cả sản phẩm có `available` là JSON boolean `true`, sau đó câu tìm sách có `languages` chứa `"en"`. Dự đoán tập kết quả trước khi chạy.

Gợi ý: dùng `@>` với object JSONB thích hợp. Kết quả mong đợi lần lượt là `BOOK-101`, `DEVICE-201` và `BOOK-101`.

### Bài 4 – Phân biệt thiếu và null

Thử:

```sql
SELECT
    sku,
    attributes ? 'isbn' AS has_isbn,
    jsonb_typeof(attributes -> 'isbn') AS isbn_type
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Dự đoán: `BOOK-101` có khóa `isbn`, kiểu JSON `null`; `BOOK-102` không có khóa, `isbn_type` là SQL `NULL`.

### Bài 5 – Cập nhật trong transaction

Thay `warranty_months` của `DEVICE-201` từ 24 thành 36 bằng `jsonb_set`. Đọc lại để kiểm tra rồi `ROLLBACK`, sau đó đọc lần nữa để xác nhận giá trị quay về 24. Hãy giải thích vì sao thao tác này không giống việc ứng dụng tự gửi lại toàn bộ JSON được đọc từ trước.

### Bài 6 – Đánh chỉ mục theo một truy vấn thực

Tạo GIN trên `attributes`, chạy `EXPLAIN` cho điều kiện `@>`. So sánh với chưa có GIN. Nếu PostgreSQL vẫn chọn quét bảng, giải thích vì sao dữ liệu ba hàng quá nhỏ để kết luận về lợi ích của chỉ mục.

Sau đó giả định hệ có 2 triệu sách và liên tục lọc `pages >= 300`. Đề xuất **hai hướng**: chỉ mục biểu thức trên JSONB và đưa `pages` thành cột `INTEGER` có ràng buộc; nêu chi phí kiểm tra schema của từng hướng.

### Bài 7 – Thiết kế mô hình lai

Hệ thống cần lưu đơn hàng, dòng đơn, tồn kho và metadata khác nhau theo sản phẩm. Hãy đề xuất:

1. Những thuộc tính nào đặt thành cột quan hệ có kiểu? Thuộc tính nào để trong JSON?
2. Những bảng nào cần khóa chính và khóa ngoại?
3. Trường hợp nào bắt buộc giữ transaction để không bán vượt tồn kho?
4. Những thuộc tính JSON nào có thể đưa ra bảng/cột riêng sau khi thấy mẫu truy vấn thường xuyên?
5. Nếu thêm sản phẩm loại mới có schema JSON khác, cần cập nhật validation và tài liệu ở những đâu?

### Gợi ý đánh giá

Một thiết kế tốt phải **chỉ rõ các bất biến nghiệp vụ**, **giữ khóa và liên kết quan trọng ở nơi DBMS có thể kiểm soát**, **dùng JSON cho thuộc tính thực sự biến thiên**, **mô tả quy tắc trường thiếu/null/kiểu dữ liệu**, và **đặt chỉ mục theo truy vấn đo được**. Tất cả các lựa chọn đều cần lý do và cách kiểm chứng, không có đáp án rằng “JSON tốt hơn” hoặc “bảng quan hệ tốt hơn” trong mọi trường hợp.

## 15. Tổng kết

JSON là một dạng **dữ liệu bán cấu trúc**: có đối tượng, mảng và kiểu giá trị rõ ràng nhưng không bắt buộc mọi bản ghi mang cùng một tập trường. Trong RDBMS, một cột `jsonb` cho phép lưu thông tin linh hoạt **bên trong bảng quan hệ**; bảng vẫn cung cấp khóa, cột có kiểu, transaction và ràng buộc cốt lõi.

Người học cần nhớ năm nguyên tắc:

1. **Phân biệt JSON type và SQL type**; đặc biệt là JSON null, SQL `NULL` và khóa thiếu.
2. **Dùng cột có kiểu cho sự thật nghiệp vụ quan trọng** cần kiểm tra, JOIN, UNIQUE/FK, tính toán và truy cập thường xuyên.
3. **Truy vấn JSON có chủ đích** bằng các toán tử/hàm của DBMS cụ thể, biết rằng `->>` trả text và ép kiểu đòi hỏi dữ liệu hợp lệ.
4. **Đánh chỉ mục theo mẫu truy cập và phép đo**, hiểu chi phí khi ghi, cập nhật, quản lý schema và dữ liệu lớn.
5. **Quản trị phiên bản, validation, transaction và bảo mật** ngay cả khi cấu trúc JSON linh hoạt.

Câu hỏi thiết kế cốt lõi là: **thuộc tính này cần tính linh hoạt tới đâu, phải bảo đảm tính đúng đắn nào và ứng dụng sẽ truy cập nó như thế nào?** Trả lời rõ giúp kết hợp hiệu quả mô hình quan hệ với JSON, thay vì đánh đổi vô thức sự toàn vẹn dữ liệu để lấy tiện lợi ban đầu.
