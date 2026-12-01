# Tự escape SQL: anti-pattern nguy hiểm và cách thay bằng truy vấn tham số hóa

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao việc tự thay dấu nháy, thêm dấu gạch chéo ngược hoặc lọc từ khóa SQL bằng chuỗi **không phải** một biện pháp phòng chống SQL injection đáng tin cậy.
2. Phân biệt **escape chuỗi SQL**, **SQL literal quoting**, **identifier quoting**, **parameter binding**, **validation**, **authorization** và **output encoding**.
3. Nhận diện nơi dữ liệu không tin cậy vượt ranh giới từ **giá trị** sang **cú pháp câu truy vấn** trong SQL động, ORM raw APIs, stored procedures và jobs.
4. Phân tích ảnh hưởng của dialect, SQL mode, encoding, connection configuration, parsing nhiều lần và double escaping.
5. Thiết kế API truy vấn sử dụng **prepared statement/bound parameters** cho giá trị và **allowlist** cho identifiers, sort, projection, operators.
6. Xây dựng dữ liệu kiểm thử hợp lệ có dấu nháy/Unicode/wildcards mà không làm mất nhu cầu nghiệp vụ.
7. Kiểm thử **SQL query shape**, bound values, result IDs, authorization scope, DB role và các đường lỗi.
8. Lập kế hoạch loại bỏ helper escape thủ công, migration an toàn và điều kiện kiểm chứng trước triển khai.

> Phạm vi bài học: Anti-pattern **“Tự escape SQL”** trong bảo mật ứng dụng và phòng ngừa injection. Các chuỗi trông như SQL được dùng làm **dữ liệu kiểm thử trong hệ thống được phép**, không phải hướng dẫn khai thác dịch vụ ngoài quyền.

## 1. “Tự escape SQL” là gì?

**Tự escape SQL** là cách lập trình viên cố làm cho dữ liệu người dùng “an toàn” bằng cách thao tác trực tiếp trên chuỗi đầu vào, rồi **ghép nó trở lại câu SQL**. Ví dụ:

```javascript
function escapeSqlManually(value) {
  return String(value).replaceAll("'", "''");
}

function findCustomer(db, untrustedName) {
  const sql =
    "SELECT id FROM customers WHERE name = '" +
    escapeSqlManually(untrustedName) + "'";
  return db.query(sql);
}
```

Việc thay `'` thành `''` có ý nghĩa trong **một số** quy tắc viết SQL string literal. Nhưng một helper tự chế như trên **không thiết lập ranh giới an toàn phổ quát** giữa dữ liệu và cấu trúc SQL. Nó phụ thuộc vào SQL dialect, quoting context, driver, mode, encoding, đường ghép chuỗi và các nhánh code khác.

**Anti-pattern nằm ở chỗ ứng dụng tự biến dữ liệu thành SQL source text rồi hy vọng chuỗi escape luôn tương thích parser.**

Giải pháp ưu tiên: dùng **parameterized query** của driver/ORM; khi cấu trúc động thực sự cần thiết, chọn từ những fragments cố định do server kiểm soát.

## 2. Mô hình tư duy: data không được trở thành query code

Một truy vấn có hai loại thông tin:

- **SQL structure:** từ khóa `SELECT`, `WHERE`, tên bảng, tên cột, operators, sort direction, schema/procedure.
- **SQL values:** ID, tên, trạng thái, số tiền, timestamp, đoạn văn bản, search terms.

Khi ghép chuỗi:

```text
User input
   │
   ▼
string replace / blacklist / quote helper
   │
   ▼
SQL source text concatenation
   │
   ▼
Database SQL parser
   │
   └── dữ liệu có thể bị diễn giải thành cú pháp
```

Khi bind giá trị:

```text
Server-owned SQL statement   Client-provided data value
           │                           │
           └────────┬──────────────────┘
                    ▼
           Driver binding API
                    ▼
     Query structure + bound parameter
                    ▼
               Database
```

Trong mô hình thứ hai, **ứng dụng không tự lắp câu SQL bằng cách nhét nội dung value vào source**. Driver/protocol xử lý giá trị theo ngữ cảnh tham số mà nó hỗ trợ. Cần dùng API theo đúng contract của driver, không giả định mọi client library và emulated prepares hoạt động giống nhau.

## 3. Ví dụ: tên có apostrophe không phải dữ liệu độc hại

Một customer có tên `O'Reilly`. Đó là dữ liệu bình thường.

Code dễ lỗi:

```javascript
const sql =
  "SELECT id FROM customers WHERE name = '" +
  customerName + "'";
```

Khi chuỗi đầu vào chứa dấu nháy, SQL literal bị ảnh hưởng. Một người có thể sửa vội bằng `replaceAll("'", "''")`.

Nhưng vấn đề kiến trúc vẫn tồn tại:

- Mọi caller phải nhớ gọi đúng helper.
- Helper chỉ phục vụ một loại literal, không phục vụ identifiers.
- Các query có thể có quoting rules khác nhau.
- Một API raw SQL khác có thể bỏ qua helper.
- Tất cả business values đều trở thành text phải tự quản lý encoding.
- Nếu nối cả field names/operators từ client, helper escape string không giúp gì.
- Reviewer phải chứng minh mọi representation và mode đều khớp với parser.

**Nên giữ dữ liệu hợp lệ thay vì cấm dấu nháy.** Phòng ngừa injection phải cho phép tên `O'Reilly` được tìm kiếm/lưu đúng, còn SQL source không thay đổi.

## 4. Trường hợp an toàn hơn: placeholder là phần của câu SQL

Ví dụ PostgreSQL dùng Node.js `pg`:

```javascript
async function findCustomer(db, tenantId, customerName) {
  const text =
    "SELECT id, name FROM customers " +
    "WHERE tenant_id = $1 AND name = $2";
  const values = [tenantId, customerName];

  return db.query(text, values);
}
```

Ở đây:

1. `text` là cấu trúc câu truy vấn do application định nghĩa.
2. `tenantId` và `customerName` được truyền qua parameter list.
3. Giá trị chứa dấu nháy, chấm phẩy, comment-like text không tự đổi query structure.
4. Driver nhận typed values theo API hỗ trợ.
5. Query vẫn cần **tenant authorization**: `tenantId` phải lấy từ principal đã xác thực.
6. Result projection và DB permissions vẫn cần chính sách độc lập.

**Parameter binding bảo vệ data-to-SQL boundary**, nhưng không tự chứng minh truy vấn đúng quyền hoặc không quá tốn tài nguyên.

## 5. Vì sao một helper escape thủ công trông có vẻ hiệu quả?

Những bản vá đầu tiên thường vượt qua vài ví dụ đơn giản:

```javascript
const safeLooking =
  userText.replaceAll("'", "''");
```

Sau đó developer test:

- Input `Alice` → chạy.
- Input `O'Reilly` → chạy.
- Một chuỗi chứa dấu nháy → không làm hỏng syntax ở một cấu hình.

Điều này tạo cảm giác “SQL injection đã được xử lý”. Nhưng test thực chất chỉ đo **một biến thể escape trong một parser context**.

Những thứ chưa được kiểm:

- Query khác dùng identifier/sort.
- Một environment khác có SQL mode không giống.
- Encoding bytes giữa application và DB khác assumptions.
- Escape helper bị bỏ qua ở worker/stored procedure.
- Dữ liệu bị decode lần nữa trước SQL sink.
- Input object/number được ép sang string không nhất quán.
- Query logic sai tenant dù không có SQLi.
- SQL literal được bao bằng dấu nháy khác với helper thiết kế.

**Một phép escape có thể là chức năng hợp lệ của driver/dialect, nhưng không nên được tự dựng thành hệ thống phân cách SQL phổ dụng.**

## 6. Escape string, quoting identifier và parameterization khác nhau

| Kỹ thuật | Đối tượng | Mục đích | Giới hạn |
| --- | --- | --- | --- |
| **String literal escaping** | Nội dung chuỗi trong một SQL literal | Tạo cú pháp literal theo dialect | Phụ thuộc quoting/mode; không cho tên cột |
| **Identifier quoting** | Tên table/column/schema | Tạo identifier hợp lệ theo dialect | Không tự cho caller chọn mọi identifier |
| **Value parameter binding** | Values ở các vị trí driver hỗ trợ | Tách value khỏi SQL statement structure | Không thay identifier/operator/keyword |
| **Type/schema validation** | User/queue API inputs | Kiểm type, range, enum, length, semantics | Không là SQL source separation |
| **Authorization** | Principal, object, tenant, action | Quyết định quyền truy cập/thay đổi | Không là SQL escaping |
| **Output encoding** | HTML/CSV/log/email/JS output | Ngăn parser phía sau diễn giải data | Không chống SQLi ở DB input |

Có thể một function của DB driver hỗ trợ escape identifiers hoặc SQL literal theo đúng dialect; nó vẫn phải dùng **đúng mục đích, đúng connection configuration**. Với **user values**, chọn binding thay vì tự escape khi có thể.

## 7. Cú pháp SQL thay đổi theo vị trí dữ liệu

Ba vị trí khác nhau:

```sql
-- 1. VALUE: tham số hóa phù hợp.
SELECT id FROM orders WHERE status = $1;

-- 2. IDENTIFIER: placeholder không phải tên cột.
SELECT id FROM orders ORDER BY created_at;

-- 3. KEYWORD/DIRECTION: phải do server lựa chọn.
SELECT id FROM orders ORDER BY created_at DESC;
```

Một helper như `escapeSql(value)` không thể biết caller đang cần:

- Literal trong dấu nháy đơn.
- Identifier trong dấu nháy kép/backtick/syntax khác.
- Numeric expression.
- Operator.
- Table/schema selector.
- Raw JSONPath/SQL path expression.
- Dynamic fragment trong stored procedure.

**Không tồn tại một phép replace trên string có thể thay các quyết định về grammar và quyền**. Bắt đầu từ việc thiết kế **API không nhận raw SQL syntax** từ người dùng.

## 8. Escape apostrophe bằng cách nhân đôi: giới hạn ngữ cảnh

Trong nhiều SQL dialect, để viết literal chứa apostrophe ở **SQL source**, có quy tắc nhân đôi dấu nháy đơn. Đây là kiến thức cú pháp, không phải khuyến nghị dùng để lắp SQL từ untrusted input.

Ví dụ literal viết sẵn:

```sql
SELECT 'O''Reilly' AS display_name;
```

Vấn đề của code tự escape:

```javascript
const escaped = name.replaceAll("'", "''");
const sql = "SELECT id FROM users WHERE name='" + escaped + "'";
```

Cách đó chỉ nhằm đối phó ký tự trong **quoted string literal** của một grammar giả định. Nó **không** xử lý:

- Cột/tên bảng do client chọn.
- SQL code ngoài quoted literal.
- SQL modes có quy tắc xử lý backslash khác.
- Nhánh format numeric/datetime riêng.
- Những đoạn query từ dữ liệu thứ cấp đã bị transform.
- Những code paths không gọi helper.

Nếu DB driver hỗ trợ placeholder, **đừng biến SQL string literal syntax thành một API xử lý bảo mật tự chế**.

## 9. Dấu gạch chéo ngược: không phải quy tắc chung giữa database engines

Một cách sửa khác là thêm backslash:

```javascript
function manualEscape(value) {
  return String(value)
    .replaceAll("\\", "\\\\")
    .replaceAll("'", "\\'");
}
```

Nhưng semantics của backslash trong string literal **khác nhau giữa dialect, SQL mode và quoting contexts**. Chẳng hạn một hệ quản trị có mode tắt backslash escapes; một hệ khác mặc định coi backslash là ký tự thông thường trong standard SQL strings.

Một số rủi ro:

1. Escape được viết cho DBMS A nhưng app chuyển sang DBMS B.
2. Unit tests giả định parser rule khác production.
3. Connection pool có sessions với modes khác.
4. DB migration/script xử lý literal khác application SQL driver.
5. Handler gọi escape theo thứ tự khác.
6. Một string bị escape hai lần và lookup dữ liệu sai.

**Không copy cách escape backslash giữa PostgreSQL, MySQL, SQLite, SQL Server hay các driver.** Dùng binding API đúng backend.

## 10. SQL mode và connection state: cùng text có thể đổi nghĩa

Một SQL engine có thể thay đổi parsing/quoting rules dựa trên connection/session settings, ví dụ các chế độ xử lý backslash hoặc cách diễn giải dấu nháy.

Cần phân biệt:

- **Database version/dialect**: PostgreSQL, MySQL, SQL Server, SQLite, Oracle.
- **Session SQL mode/config**: cách xử lý string/identifier semantics.
- **Connection character set**: cách app bytes được diễn giải.
- **Driver prepared statement behavior**: server-side prepare hay client-side emulation.
- **Stored procedure execution context**: có thể khác ứng dụng.
- **Connection pool reuse**: state có thể bị leak/mismatch nếu ứng dụng tự thay session config.

Một helper `escapeSql(string)` chỉ nhận string nên không biết **session parser state**. Một API escape của thư viện cũng cần được gọi **đúng connection** nếu nó phụ thuộc vào encoding/config; còn giá trị thông thường vẫn nên bind.

**Khi viết regression tests, phải dùng DB engine/driver/mode thực tế**, không lấy một test với SQLite để tuyên bố an toàn cho cấu hình MySQL production.

## 11. Character set, multibyte và byte-level assumptions

Escaping tự chế thường hoạt động trên JavaScript/Python string hoặc bytes theo encoding của một layer. Nhưng database parser đọc SQL trong **character set thực tế của connection**.

Những vấn đề cần kiểm:

- Chênh lệch UTF-8, legacy encodings và client library conversions.
- Bytes multi-byte có thể chứa/biến đổi byte đặc biệt theo encoding.
- Cách library đếm bytes khác cách ứng dụng đếm code points.
- Invalid encoding được replace, reject hay normalize.
- Escape được thực hiện trước hay sau encoding conversion.
- Mã hóa bytes qua queue/export/import có thể thay representation.
- Driver và server có dùng cùng session encoding không.

Một số lịch sử SQLi liên quan đến **mismatch giữa escape routine và character-set interpretation**; vì vậy đây không phải vấn đề chỉ giải bằng regex tìm dấu nháy.

**Nguyên tắc:** đừng tự tạo SQL source bằng transformations trên byte/text khi driver đã cung cấp typed parameters. Đồng thời phải thiết lập connection encoding đúng và test thực tế.

## 12. Unicode normalization không phải SQL escaping

Các dạng Unicode khác nhau có thể hiển thị giống nhau; một số field còn có case folding/normalization policy.

Ví dụ:

```javascript
const normalized = displayName.normalize("NFC");
```

Normalization có ích cho các mục tiêu như **consistent storage/search**, nhưng không được xem là cơ chế chống SQL injection:

- Unicode NFC/NFKC không làm raw SQL concatenation trở thành safe.
- Normalize trước/sau escape có thể đổi representation.
- Chuỗi hợp lệ có thể chứa quotes hoặc SQL-looking text dù đã normalize.
- Passwords, tokens và signed bytes có thể không được normalize.
- Length cần kiểm theo UTF-8 bytes hoặc policy cụ thể.
- Collation và uniqueness của DB có thể khác cách app so sánh.

Một pipeline hợp lý:

```text
Input
  -> parse/normalize theo field-specific contract
  -> validate shape/range/length
  -> bind as query parameter
  -> DB/authorization/constraints
```

**Normalization và SQL parameterization là hai trách nhiệm riêng.**

## 13. Dấu chấm phẩy, comment markers, NUL và control characters

Một cách tiếp cận thường gặp là cấm một danh sách ký tự hoặc chuỗi:

```text
;  --  /*  */  #  '  "  \
```

Nhưng ý nghĩa của chúng phụ thuộc **ngữ cảnh parser**. Chấm phẩy trong một **bound string value** chỉ là data; một dấu `--` trong tên file hoặc ghi chú cũng có thể là văn bản hợp lệ. Ngược lại, nếu ứng dụng ghép untrusted text vào query structure, việc cấm một vài chuỗi không đảm bảo parser sẽ hiểu an toàn.

Các yếu tố cần xét:

- Driver có cho multiple statements hay không.
- Comment syntax khác theo dialect, khoảng trắng và config.
- NUL/control chars có thể bị library reject, truncate hoặc encode.
- Newline và whitespace có ý nghĩa trong SQL grammar.
- Data decoding có thể đổi byte sequence sau validation.
- Error handling có thể trả raw SQL, tăng rủi ro rò dữ liệu.

**Không dùng “tập ký tự xấu” làm ranh giới bảo mật.** Dùng bound parameters cho values; nếu field không cho phép control characters thì reject vì **hợp đồng dữ liệu**, không phải vì hy vọng chặn mọi SQL grammar.

## 14. Anti-pattern: blacklist từ khóa SQL

Một số hệ thống tự xóa các từ như `SELECT`, `UNION`, `DROP` hoặc `OR`:

```javascript
// KHÔNG NÊN: vừa phá dữ liệu, vừa không làm query an toàn.
function stripSqlKeywords(input) {
  return String(input).replace(
    /\b(SELECT|UNION|DROP|OR)\b/gi,
    ""
  );
}
```

Những vấn đề:

1. Tên hoặc bình luận hợp lệ có thể chứa những từ này.
2. SQL dialect có nhiều operators/expressions khác nhau.
3. Chữ hoa/thường, Unicode, comments và tokenization phức tạp.
4. Chỉ lọc text không bảo vệ identifier/operator positions.
5. Raw SQL fragments từ internal service có thể bypass.
6. Một parser hoặc query builder có thể transform input sau khi lọc.
7. Function có thể biến dữ liệu thành giá trị khác và gây lỗi nghiệp vụ.
8. Một code path không đi qua filter vẫn rủi ro.

**Keyword blacklisting không phải SQL parser, cũng không phải parameterization.** Nếu product muốn cấm một từ vì nội dung nghiệp vụ, hãy xác định policy rõ; đừng biến policy đó thành chứng minh chống SQL injection.

## 15. Anti-pattern: regex “chỉ cho ký tự an toàn”

Ví dụ:

```javascript
// Quá khắt khe với tên người và không thay SQL binding.
if (!/^[A-Za-z0-9_]+$/.test(customerName)) {
  throw new Error("Unsafe name");
}
```

Dù một trường ID có contract thật sự chỉ gồm ASCII alphanumerics, **cấm ký tự ngoài regex không biến raw SQL concatenation thành an toàn**:

- Một field khác có thể linh hoạt hơn (tên, địa chỉ, mô tả).
- Biến thể input khác như numbers, arrays, enums có thể được nối query.
- Dynamic identifiers/sort operators vẫn cần server-owned mapping.
- Query có thể sai authorization dù values chỉ chứa số chữ.
- Cấu hình regex có thể cho phép pattern không lường trước.
- Double decoding làm regex kiểm một representation nhưng sink nhìn một representation khác.

**Dùng regex cho domain validation khi hợp đồng yêu cầu; dùng parameter binding cho SQL safety.** Hai phép kiểm phục vụ hai thuộc tính khác nhau.

## 16. Anti-pattern: escape trước, nối sau, rồi escape thêm lần nữa

Một hệ thống legacy có thể có quy trình:

```text
HTTP input
  -> controller calls escapeSql()
  -> service stores escaped string
  -> job reads escaped string
  -> repository calls escapeSql() again
  -> concatenates SQL
```

Hậu quả:

- Dấu nháy được nhân đôi nhiều lần, dữ liệu không còn khớp.
- Một field đã escape được lưu dưới dạng “data” sai canonical representation.
- App không phân biệt raw text và SQL literal fragment.
- New writer bỏ một lớp và các readers phụ thuộc hai lớp escape cũ.
- Search query và insert có kết quả không nhất quán.
- Một downstream sink khác hiểu `''` theo semantics riêng, có thể gây output corruption hoặc injection khác.

**Không bao giờ dùng “SQL-escaped string” làm domain data type lâu dài.** Hãy lưu giá trị thật dưới dạng data; khi truy vấn, bind bằng driver API. Nếu DB đang có data đã bị biến dạng vì double escape, cần **migration có kiểm chứng**, không replace hàng loạt mù quáng.

## 17. String escaping không bảo vệ table/column identifiers

Một ví dụ sai:

```javascript
const column = escapeSqlManually(req.query.sortBy);
const sql =
  "SELECT id, name FROM customers ORDER BY " + column;
```

Column name là **SQL identifier**, không phải SQL string literal. Một helper dành cho dấu nháy trong string không thể biến mọi input thành tên cột hợp lệ hoặc được cấp quyền.

Thay bằng registry:

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "name",
  createdAt: "created_at",
  id: "id",
});

function getSortColumn(field) {
  if (typeof field !== "string" ||
      !Object.hasOwn(SORT_COLUMNS, field)) {
    throw new TypeError("Unsupported sort");
  }
  return SORT_COLUMNS[field];
}
```

**Chỉ giá trị từ map do server kiểm soát** được đưa vào SQL structure. Một identifier-quoting API chuyên dụng có thể cần với schema quản trị thực sự động, nhưng **quoting đúng không tự chứng minh caller được phép chọn object đó**.

## 18. Dynamic ORDER BY: allowlist field và direction tách riêng

Một query thường có cả column và direction:

```javascript
// KHÔNG AN TOÀN: field/direction trở thành syntax tùy ý.
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + sortField + " " + direction;
```

Thiết kế được phép:

```javascript
const SORT_FIELDS = Object.freeze({
  createdAt: "created_at",
  amount: "amount_cents",
  id: "id",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function makeOrderBy(field, direction) {
  if (!Object.hasOwn(SORT_FIELDS, field) ||
      !Object.hasOwn(SORT_DIRECTIONS, direction)) {
    throw new TypeError("Invalid sort");
  }
  return "ORDER BY " + SORT_FIELDS[field] + " " +
    SORT_DIRECTIONS[direction] + ", id ASC";
}
```

Khi gọi, query text lấy `makeOrderBy` cộng với static SQL, còn `tenantId`, `status`, `limit` đều bind.

Lưu ý:

- Field nằm trong allowlist vẫn cần **field visibility policy**.
- Sort theo dữ liệu nhạy cảm có thể tiết lộ thông tin qua thứ tự.
- Limit và deadline phải có.
- Ties có deterministic secondary ordering để hỗ trợ pagination.
- Unknown values phải reject, không fallback sang raw input.
- Unit test xác minh SQL text chỉ thuộc tập approved shapes.

## 19. Dynamic table/schema names: không dùng string escape như một giải pháp

Một số ứng dụng multi-tenant thử làm như sau:

```javascript
const sql = "SELECT * FROM tenant_" +
  escapeSqlManually(tenantId) + ".orders";
```

Đây là vấn đề **identifier + tenant authorization + schema routing**, không phải literal escaping.

Hướng thiết kế đáng ưu tiên:

1. Dùng **shared schema** với `tenant_id` predicate/RLS nếu kiến trúc cho phép.
2. Hoặc dùng **server-owned tenant-to-schema registry**, không để request tự chọn raw schema.
3. Chỉ map authenticated tenant identity đến approved schema identifier.
4. Nếu cần dynamic quoting, dùng đúng **driver/dialect identifier quoting**.
5. Runtime DB role chỉ được truy cập resources cần thiết.
6. Không cho arbitrary schema/table/partition name do model/client nhập.
7. Tất cả routes/jobs/cache cùng dùng authorized tenant context.
8. Test tenant A/B và missing/invalid mapping.
9. Không có admin-role fallback khi schema lookup lỗi.
10. Có migration/versioning và queries trên DB engine thật.

**Ngay cả một SQL identifier được quote đúng vẫn có thể chọn sai bảng** nếu authorization hoặc routing bị lỗi.

## 20. LIKE và wildcard: một ranh giới khác với SQL injection

Một query:

```sql
SELECT id FROM customers
WHERE tenant_id = $1 AND name LIKE $2;
```

đã bind được pattern value. Nhưng ký tự `%` và `_` trong **bound value** vẫn có **LIKE wildcard semantics**. Đây là vấn đề về **ý nghĩa bộ lọc**, không nhất thiết là SQL syntax injection.

Nếu nghiệp vụ cần tìm **literal substring**, dùng escape ký tự wildcard theo SQL dialect:

```javascript
function literalLikePattern(text) {
  if (typeof text !== "string" || text.length > 100) {
    throw new TypeError("Invalid text");
  }
  return "%" +
    text.replace(/[!%_]/g, char => "!" + char) +
    "%";
}

// PostgreSQL example:
// WHERE tenant_id = $1
//   AND name LIKE $2 ESCAPE '!'
```

Test với `100% ready`, `name_with_underscore` và các records gần giống nhau để kiểm **exact matching semantics**.

**LIKE pattern escaping có thể cần, ngay cả khi SQL đã parameterized**, nhưng không được nhầm nó với việc tự escape SQL statement source.

## 21. IN lists: không ghép CSV của values vào SQL

Anti-pattern:

```javascript
// KHÔNG AN TOÀN: tự tạo SQL value list từ client IDs.
const sql =
  "SELECT id FROM orders WHERE id IN (" +
  request.body.ids.join(",") + ")";
```

Một ví dụ PostgreSQL dùng array parameter:

```sql
SELECT id FROM orders
WHERE tenant_id = $1
  AND id = ANY($2::uuid[]);
```

Hợp đồng cần:

- Input là array, không phải raw CSV string.
- Giới hạn số lượng phần tử, ví dụ 1–100.
- Mỗi ID được parse thành định dạng/kiểu phù hợp.
- ID được truy vấn trong **authorized tenant scope**.
- Empty list có expected semantics, thường trả empty, **không bỏ WHERE**.
- Duplicate IDs được xử lý theo domain rule.
- Nếu DB không hỗ trợ array parameter tương đương, tạo **số placeholders có giới hạn** và bind từng value.
- Không biến một lỗi parse ID thành truy vấn không có filter.

**Escaping từng ID rồi `join(",")` không thay thế được parameter binding.**

## 22. Numeric values không nên được tin chỉ vì không có dấu nháy

Một số code bỏ escape vì tin user input là số:

```javascript
const sql =
  "SELECT id FROM orders LIMIT " + req.query.limit;
```

Đây vẫn là raw concatenation nếu `limit` là string chưa được parse đúng. Cách tốt hơn:

```javascript
function parsePageSize(input) {
  if (typeof input !== "number" ||
      !Number.isSafeInteger(input) ||
      input < 1 || input > 100) {
    throw new TypeError("Invalid page size");
  }
  return input;
}
```

Nếu HTTP query parameter là string, parse **ở transport boundary** theo grammar đã công bố, không ép kiểu ngầm. Dùng bound `LIMIT` nơi driver/DB hỗ trợ, ví dụ PostgreSQL `LIMIT $1`.

**Input validation cho số phục vụ kiểu/range/resource budget; value binding tiếp tục giữ ranh giới cú pháp**. Không ghép raw number strings chỉ vì chúng “trông giống số”.

## 23. LIMIT/OFFSET, query cost và availability

Một SQL query có thể an toàn về injection nhưng vẫn quá tốn kém:

```sql
SELECT id FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT $2 OFFSET $3;
```

Một public API nên:

- Validate `limit` là integer trong khoảng cho phép.
- Validate `offset` không âm và không quá lớn hoặc dùng cursor/keyset pagination.
- Bảo đảm sort fields có strategy/index hợp lý.
- Áp query deadline/connection timeout.
- Giới hạn số joins/filters hoặc query complexity.
- Có per-user/tenant rate và concurrency limits.
- Không fallback sang unbounded query nếu invalid `limit`.
- Theo dõi row count/latency/timeout metrics.

**Escaping không giải quyết chi phí truy vấn**. Prepared statements cũng không tự chống DoS qua legitimate expensive queries.

## 24. SQL strings nằm trong JSON, CSV, queue hoặc DB vẫn là data

Một payload được lưu có thể trông như SQL fragment:

```json
{
  "reportFilter": {
    "field": "status",
    "operator": "eq",
    "value": "paid"
  }
}
```

Hoặc legacy row có:

```json
{
  "whereClause": "status = 'paid'"
}
```

Việc JSON được parse hợp lệ không chứng minh `whereClause` là SQL đáng tin. Hãy thiết kế:

```text
API / stored JSON / queue
  -> strict typed filter schema
  -> allowlisted field & operator
  -> bound value
  -> scoped SQL query
```

Cần giới hạn depth, số filter nodes, value types, tenant scope và query cost. Không nhận arbitrary SQL/JSONPath fragments nếu nghiệp vụ chỉ cần một bộ lọc đơn giản.

**Một JSON string chứa dấu nháy đôi/đơn không cần “SQL sanitize” trước khi lưu**; nó cần được dùng làm value. Nếu được coi như executable filter DSL, cần parser/allowlist riêng.

## 25. ORM không phải giấy phép dùng raw SQL tùy ý

Các ORM phổ biến thường hỗ trợ value binding khi dùng query APIs có cấu trúc, nhưng vẫn tồn tại **escape hatches**:

- `rawQuery(sql)` và `execute(sql)` nhận SQL string.
- `text(...)`/`literal(...)`/`Raw(...)` tùy thư viện.
- Dynamic sort/select từ user mà không allowlist.
- String interpolation vào named query.
- Native SQL queries dùng trong migrations/reports.
- Query helper của framework hoặc extension bỏ qua ORM builder.
- Một số template query APIs phân biệt **unsafe raw** với **parameterized template**; phải dùng đúng API của version đang triển khai.

Anti-pattern:

```typescript
// PSEUDOCODE: tên API thay đổi theo ORM, pattern mới đáng chú ý.
const sql =
  "SELECT id FROM users WHERE name = '" +
  escapeSqlManually(name) + "'";
return orm.executeRaw(sql);
```

Hướng đúng:

```text
ORM typed predicate:
  user.name == boundName

Hoặc DB driver:
  SQL = "... WHERE name = ?"
  values = [boundName]
```

**ORM chỉ bảo vệ những đường xây query mà bạn dùng đúng**. Audit cả raw methods, query fragments, report helpers và stored procedures.

## 26. Java/JDBC: prepared statement thay string concatenation

Anti-pattern:

```java
// KHÔNG AN TOÀN: tự nhân đôi dấu nháy.
String escaped = name.replace("'", "''");
String sql =
    "SELECT id FROM users WHERE tenant_id = '" +
    tenantId + "' AND name = '" + escaped + "'";

// Statement.executeQuery(sql) thực thi SQL source được ghép.
```

Prepared JDBC:

```java
String sql =
    "SELECT id, name FROM users " +
    "WHERE tenant_id = ? AND name = ?";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, authorizedTenantId);
    stmt.setString(2, name);

    try (ResultSet rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Chỉ dùng các fields đã được authorize.
            String id = rs.getString("id");
            // Build approved response DTO here.
        }
    }
}
```

Lưu ý:

- `authorizedTenantId` do application xác thực và phân quyền.
- Type đúng với column, ví dụ UUID binding nếu driver/DB yêu cầu.
- `PreparedStatement` không cho phép bind table/column names như values.
- Với dynamic `ORDER BY`, dùng enum-to-column allowlist.
- Connection/schema/role/transaction vẫn có thể sai, cần integration tests.
- Không ghi raw SQL values/secrets vào logs khi exception.

**Không tạo một SQL string “đã escaped” trước rồi truyền nó làm một bound value**; đó là dữ liệu khác bản gốc và thường gây double escaping.

## 27. Python DB-API: placeholder do driver quyết định

Không an toàn:

```python
def find_user(conn, name):
    escaped = name.replace("'", "''")
    sql = "SELECT id FROM users WHERE name = '" + escaped + "'"
    return conn.execute(sql).fetchall()
```

Với Python `sqlite3`:

```python
import sqlite3

def find_user(conn: sqlite3.Connection, name: str):
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    return conn.execute(
        "SELECT id, name FROM users WHERE name = ?",
        (name,),
    ).fetchall()
```

Với driver PostgreSQL khác, placeholder syntax có thể là `%s` hoặc named placeholders. Không tự đổi `?` thành `%s` nếu API không hỗ trợ; **đọc hợp đồng của driver đang dùng**.

Một nhầm lẫn phổ biến: dùng string interpolation của Python `%`, f-string hoặc `.format()` để “truyền tham số”. Đó chỉ là thao tác chuỗi.

```python
# KHÔNG PHẢI parameter binding:
sql = "SELECT id FROM users WHERE name = '%s'" % name

# Đúng với driver hỗ trợ DB-API %s placeholders:
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,),
)
```

**Tham số phải được truyền như đối số riêng tới execute API**, không đặt value vào SQL source bằng formatter.

## 28. Node.js/PostgreSQL: values array khác JavaScript template string

Không an toàn:

```javascript
const sql =
  "SELECT id FROM users WHERE email='" +
  email + "'";
const result = await client.query(sql);
```

Đúng với `pg`:

```javascript
async function findUserByEmail(client, tenantId, email) {
  if (typeof email !== "string" || email.length > 320) {
    throw new TypeError("Invalid email value");
  }

  const text =
    "SELECT id, email FROM users " +
    "WHERE tenant_id = $1 AND email = $2";
  const values = [tenantId, email];

  const result = await client.query(text, values);
  return result.rows;
}
```

Chú ý:

- `320` chỉ minh họa một giới hạn ví dụ; email address policy thực tế cần được thiết kế riêng.
- Escaping SQL không thay email validation hoặc object access.
- Nếu có dynamic table name, `$1` không đại diện cho identifier.
- Không dùng JavaScript template interpolation để chèn untrusted value vào SQL source.
- Query code phải chịu trách nhiệm limit/tenant/column projection.
- Unit test kiểm SQL text ổn định khi input thay đổi, integration test kiểm actual DB semantics.

**String template của ngôn ngữ lập trình không tự là một SQL parameterization API.**

## 29. PHP/PDO: bind parameters và chế độ emulate prepares

Không an toàn:

```php
<?php
// KHÔNG NÊN ghép chuỗi, kể cả có helper escape tự viết.
$sql = "SELECT id FROM users WHERE email = '" .
       str_replace("'", "''", $email) .
       "'";
?>
```

Một mẫu PDO:

```php
<?php
$stmt = $pdo->prepare(
    'SELECT id, email FROM users WHERE tenant_id = :tenant AND email = :email'
);

$stmt->execute([
    ':tenant' => $authorizedTenantId,
    ':email' => $email,
]);

$rows = $stmt->fetchAll(PDO::FETCH_ASSOC);
?>
```

Với PDO, cần hiểu:

- `prepare()` và bound values là **API đúng hướng**.
- Hỗ trợ native prepared statements vs emulation phụ thuộc driver/config.
- **Emulated prepares** có thể thay thế/bind values phía client; không được suy rằng mọi driver/dialect/mode luôn có semantics giống native prepare.
- Cấu hình production cần được kiểm theo driver/version; khi khả thi và phù hợp, ưu tiên native prepares.
- Tên parameter và support repeated named placeholders có thể có khác biệt.
- Identifier/ORDER BY vẫn cần allowlist.
- Input type/permission không được bỏ qua.
- Kiểm các DB-specific behaviors với integration tests thực.

**Câu “PDO có prepare nên mọi thứ an toàn” sai nếu code vẫn xây SQL structure bằng raw input**.

## 30. Go `database/sql`: driver placeholder và parameter binding

Ví dụ PostgreSQL-style driver:

```go
package repository

import (
    "context"
    "database/sql"
)

func FindUser(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    email string,
) (*sql.Rows, error) {
    return db.QueryContext(
        ctx,
        "SELECT id, email FROM users "+
            "WHERE tenant_id = $1 AND email = $2",
        tenantID, email,
    )
}
```

Điểm cần nhớ:

- Placeholder syntax (`$1`, `?`...) phụ thuộc driver/dialect.
- `database/sql` nhận query + arguments riêng, không yêu cầu ứng dụng tự escape.
- Context/deadline và connection settings quan trọng.
- Code gọi phải `Close()` rows và xử lý errors theo contract.
- Một raw `fmt.Sprintf` ghép values vào SQL không phải binding.
- Tenant ID phải đến từ trusted context.
- SQL structure động phải từ allowlisted fragments.

Ví dụ này chỉ minh họa query call; production repository cần map rows thành typed DTO, cleanup và error policy thích hợp.

## 31. MySQL: SQL mode và “real escape” không là policy phổ dụng

Trong lịch sử, các API client SQL có hàm escape phù hợp connection, nhưng dùng hàm escape đúng connection/mode **không phải** lý do để quay lại tự dựng SQL bằng chuỗi.

Cần điều tra nếu hệ thống legacy dùng string escaping:

- Database server version và `sql_mode` thực tế.
- Connection character set được cấu hình bằng API chính thức.
- Escape routine có phụ thuộc connection state không.
- Có SQL modes ảnh hưởng backslash/quoting không.
- App và server có thống nhất encoding không.
- Có raw SQL structure ngoài literal không.
- Có code gọi escaping trước/không cùng transaction/connection không.
- Có đường stored procedure/trigger dùng dynamic SQL riêng không.
- Có tests trên exact driver/server configuration không.

**Hướng sửa:** chuyển values sang bound parameters qua driver. Nếu phải xử lý literal/identifier ở một tool migration đặc biệt, dùng đúng API được vendor hỗ trợ và hạn chế/trust source; không sao chép helper tự chế để dùng đại trà.

## 32. PostgreSQL: quote literal và identifier APIs cũng có giới hạn

PostgreSQL cung cấp các cách xây dynamic SQL ở database side, như `format()` với specifiers cho literals/identifiers hoặc PL/pgSQL `EXECUTE ... USING`.

Ví dụ minh họa bên trong một **PL/pgSQL function**:

```sql
-- Value binding trong dynamic SQL.
EXECUTE
  'SELECT id FROM orders WHERE tenant_id = $1 AND status = $2'
USING authorized_tenant_id, requested_status;
```

Nếu tên bảng hoặc cột thực sự phải động, cần một **server-owned allowlist** và quote identifier theo API dialect; không cho client tùy ý chọn schema chỉ vì identifier có thể được quote.

Nhiều trường hợp `quote_literal()` hoặc `format('%L', value)` có thể tạo literal đúng grammar, nhưng chúng **không thay đổi quyền của caller, không tự bảo vệ dynamic SQL fragments khác và không thay value binding khi có thể dùng `EXECUTE ... USING`**.

RCA/code review cần phân biệt:

- `%I`: identifier syntax.
- `%L`: literal syntax.
- `USING`: binding values.
- Raw `%s` trong dynamic query: cần đặc biệt kiểm nguồn và context.

**API xây SQL có ngữ nghĩa rõ vẫn cần use đúng cách; một function tên “quote” không chứng minh cả câu truy vấn an toàn.**

## 33. Stored procedures: client parameterized chưa chắc an toàn bên trong

Ứng dụng có thể gọi:

```sql
CALL app.search_orders($1, $2);
```

Và tưởng rằng không còn SQL injection. Nhưng body stored procedure có thể ghép `$2` vào dynamic statement.

Ví dụ anti-pattern về cấu trúc:

```text
Stored procedure:
  receives request_filter as string
  constructs "SELECT ... WHERE " + request_filter
  executes dynamic SQL
```

Biện pháp:

1. Procedure nhận **typed values** và operation-specific arguments, không raw filter text.
2. SQL dynamic dùng `EXECUTE ... USING` hoặc tương đương cho values.
3. Identifiers/operators phải từ approved server-controlled registry.
4. Procedure kiểm tenant/action/row-level authorization phù hợp.
5. Review owner/definer privileges và database grants.
6. Kiểm `search_path`/function resolution theo DB dialect khi cần.
7. Có query/output/time budgets.
8. Database integration tests dùng runtime role, không chỉ superuser.
9. API không log raw procedure arguments/secrets.
10. Procedures được versioned/test cùng schema migrations.

**Prepared call ở application boundary không chứng minh stored procedure body đã giữ data/syntax separation.**

## 34. Second-order SQL injection: dữ liệu đã lưu không tự trusted

Một input có thể lưu vào `saved_report.filter`, rồi background job đọc lại và ghép vào SQL source:

```text
T0: User configures report filter.
T1: DB stores config.
T2: Scheduled job reads config.
T3: Worker constructs dynamic SQL from stored filter text.
```

Ở T1 có thể chưa xảy ra lỗi; vấn đề nằm ở **T3**.

Cần kiểm:

- Origin/provenance của stored config.
- DB column type: data values hay legacy SQL snippet?
- Mọi writer (admin UI, API, ETL, migration) có cùng contract không?
- Worker revalidate schema/ownership/version không?
- Có raw SQL concatenation tại job/report builder không?
- Query chạy dưới role/tenant nào?
- Cache/queue có giữ filter không hợp lệ sau bản vá không?
- Có cần migration từ raw clause sang typed DSL không?
- Test end-to-end từ create→store→read→execute?
- Có output artifact/access policy sau query không?

**Đừng tin một chuỗi chỉ vì nó được đọc từ database**. Đó vẫn có thể là untrusted data được lưu từ trước.

## 35. Double decoding và canonicalization drift

Một hệ thống có thể:

```text
HTTP percent-encoded input
  -> URL decode
  -> validation
  -> database stores representation
  -> job reads + HTML decode
  -> SQL helper concatenates value
```

Một filter ở đầu đường truyền có thể kiểm representation A, trong khi SQL parser nhận representation B.

Phân tích:

1. Phân định chính xác bước nào decode theo transport protocol.
2. Không decode nhiều lần ngoài documented contract.
3. Normalize theo ngữ nghĩa field, không theo một sanitizer toàn cục.
4. Validate **sau** chuyển đổi representation có chủ đích.
5. Bind **final value** vào SQL.
6. Không escape thành SQL syntax rồi lưu DB làm business data.
7. Worker/queue/microservices phải thống nhất schema version.
8. Test Unicode, percent escapes, quotes và control chars trên synthetic fixtures.

**Dù canonicalization làm đúng, raw string concatenation vẫn là rủi ro.** Parameter binding không bị thay bởi một chuỗi transforms phức tạp.

## 36. Error handling và logs: đừng biến escape failure thành data exposure

Khi SQL builder bị lỗi, ứng dụng có thể:

- Trả SQL syntax error/statement text ra client.
- Log full parameter values chứa PII/secrets.
- Retry bằng raw query dễ dãi hơn.
- Bỏ `WHERE` filter nếu query fail.
- Fallback sang elevated DB role.
- Lưu query string lỗi vào shared logs có quyền truy cập rộng.
- Dùng error message như bằng chứng “tấn công” dù input chỉ là tên hợp lệ.

Thiết kế tốt:

- Map DB errors sang **controlled domain/public errors**.
- Log operation/query-shape ID, request ID và error category.
- Không log raw SQL params/secrets mặc định.
- Không làm fallback khiến query rộng hoặc quyền cao hơn.
- Metrics theo validation rejects, query latency, timeouts, constraint violations.
- Sử dụng structured logging và giới hạn độ dài labels.
- Triage sự cố dựa trên query behavior và side effects, không dựa riêng payload string.

**Fail closed khi binding/validation bị lỗi, nhưng không lầm lỗi hạ tầng với việc client “chắc chắn đang tấn công”.**

## 37. False positives: bảo mật bằng cách cấm hết dữ liệu lạ là sai mục tiêu

Một biểu thức lọc tự chế có thể gây:

- Không lưu được họ tên chứa apostrophe.
- Không tìm được sản phẩm có chấm phẩy trong tên.
- Cấm các từ trong nội dung học thuật như “SELECT”, “DROP” hoặc “UNION”.
- Mất thông tin Unicode/emoji ngoài ASCII.
- Chuyển text thành giá trị khác trước khi lưu.
- Không xử lý tốt tên địa chỉ, quote, markdown hoặc code samples hợp lệ.
- Tạo thông báo lỗi không nhất quán giữa API và worker.
- Developer tìm cách bypass “sanitizer” trong một code path quan trọng.

Một thiết kế đúng nên phân biệt:

**Data hợp lệ nhưng nhìn giống SQL:** chấp nhận, lưu/tìm như bound value.

**Data sai schema:** reject theo type, length, enum hoặc nghiệp vụ.

**Data cố điều khiển SQL grammar:** không được phép nhập vào query structure ngay từ thiết kế API.

**Authorized user làm tác vụ hợp lệ:** chạy với đúng tenant/fields/resource limits.

Để kiểm hiệu quả, suite phải có cả **positive tests**. Nếu mọi chuỗi chứa dấu nháy đều bị chặn, việc test “không có SQL injection” có thể đạt nhưng sản phẩm vẫn sai nghiệp vụ và gốc rễ raw SQL vẫn tồn tại.

## 38. SQL injection khác lỗi phân quyền và sai điều kiện

Một query có placeholders an toàn về SQL source:

```sql
SELECT id
FROM orders
WHERE tenant_id = $1 AND status = $2
   OR amount_cents > $3;
```

Tuy nhiên `AND`/`OR` precedence khiến nhánh `amount_cents > $3` có thể vượt tenant filter.

Cần test tách biệt:

1. **SQL injection prevention:** value có đổi query text hoặc SQL AST không?
2. **Authorization:** `tenant_id` lấy từ authenticated context và chi phối mọi branch không?
3. **Business semantics:** status/amount filters kết hợp đúng logic không?
4. **Data minimization:** query chọn đúng columns không?
5. **Cost:** result count/timeout có bị unbounded không?

Nếu nghiệp vụ muốn OR nằm trong phạm vi tenant, cần:

```sql
SELECT id
FROM orders
WHERE tenant_id = $1
  AND (status = $2 OR amount_cents > $3);
```

**Một prepared query vẫn có thể lộ dữ liệu sai quyền.** Không ghi RCA “SQL injection” nếu thực sự là lỗi authorization/query grouping và ngược lại.

## 39. Least privilege là phòng vệ bổ sung, không phải escape

Khi một query engine cho phép thực thi statement dưới role có nhiều quyền, impact tiềm ẩn lớn hơn.

Các controls:

- Runtime DB role chỉ có permissions theo bảng/operation cần thiết.
- Tách schema migration/admin role khỏi request-path role.
- RLS hoặc tenant-scoped views khi phù hợp kiến trúc.
- Stored procedures và functions được review definer/invoker permissions.
- Không fallback sang superuser khi permission denied.
- Query timeout/row limits và connection quotas.
- DB network access restricted.
- Secrets/credentials không vào logs hoặc prompt/tool responses.
- Auditing theo operation ID/query shape thay vì raw PII.
- Transaction isolation và constraints bảo vệ state.

Nhưng một role ít quyền **không sửa được query structure injection**, chỉ giới hạn những gì bị ảnh hưởng nếu lỗi tồn tại.

**Thiết kế cần vừa loại bỏ raw SQL interpolation, vừa hạn chế blast radius và bảo vệ data theo tenant/ACL.**

## 40. Sơ đồ kiến trúc: tách SQL grammar từ domain layer

```mermaid
flowchart TD
    A["HTTP / RPC / queue / import"] --> B["Strict typed input schema"]
    B --> C["Authenticate and authorize principal"]
    C --> D["Domain query intent"]
    D --> E["Repository approved filter AST"]
    E --> F["Fixed SQL statement + parameter values"]
    F --> G["Driver binding API"]
    G --> H["DB role / RLS / constraints"]
    H --> I["Scoped rows / minimal DTO"]
    I --> J["Output context encoding"]
    K["Raw escape helper"] -. "Do not use for untrusted values" .-> F
    L["Unit + integration + tenant security tests"] -.-> E
    L -.-> G
    L -.-> H
```

Điều quan trọng:

- User chỉ yêu cầu **ý định truy vấn** (field/value/operation được phép), không cung cấp SQL source.
- Domain/service xác thực quyền, target resources và query budget.
- Repository chọn cấu trúc từ code/registry đã được review.
- Values đi vào driver bằng parameter list.
- DB enforce constraints/privileges trong phạm vi phù hợp.
- Results được giảm thiểu fields và encode ở sink hiển thị, không trả raw entities.
- Các test quan sát đúng ranh giới SQL text/params, query results và authorization.

**Có thể dùng nhiều framework/ORM khác nhau, nhưng invariant “untrusted values không thành SQL grammar” không thay đổi.**

## 41. Audit codebase: tìm mọi helper tự escape SQL

Một chiến dịch loại bỏ anti-pattern nên inventory:

- Functions tên `escapeSql`, `sqlEscape`, `quoteSql`, `sanitizeSql`, `cleanQuery`.
- `replace("'", "''")` hoặc `replaceAll("\\", "\\\\")` gần SQL builder.
- `mysql_real_escape_string`/library string-escape API trong code legacy.
- `String.format`/`sprintf`/f-string/template literals chứa `SELECT`/`WHERE`/`UPDATE`.
- Raw ORM queries với string concatenation.
- Stored procedure `EXECUTE` dynamic SQL và format specifiers.
- SQL built trong batch exporters, analytics, migrations, importers, admin CLIs.
- Dynamic identifiers, sort, projection, schema-routing và JSONPath.
- Generic query helpers nhận `whereClause`/`orderClause` strings.
- Fallback branch khi validation/ORM fails.
- Helpers được lưu vào shared library rồi gọi bởi nhiều services.

Không đánh dấu mọi keyword `escapeSql` là bug ngay: có thể một migration internal-only dùng trusted literal quoting đúng API. Nhưng cần **xác minh source, sink và quyền**, không tự tin vì tên hàm.

**Tìm kiếm code chỉ là bước khám phá; xác nhận yêu cầu trace tới đường thực thi và parser thực tế.**

## 42. Migration plan: loại bỏ escape helper mà không hỏng hệ thống

Một kế hoạch theo giai đoạn:

### Giai đoạn 1 — Lập bản đồ đường đi

1. Xác định mọi caller và query sink của helper.
2. Phân loại value positions với structural positions.
3. Ghi DB driver/dialect/version/session mode/encoding.
4. Xác định các fields có thể đã bị lưu dưới dạng SQL-escaped text.
5. Lập baseline behavior với synthetic fixtures và tenant A/B.
6. Đánh giá DB role/grants và blast radius.
7. Tạo CI gate hoặc static check cho **new unsafe SQL concatenation**.

### Giai đoạn 2 — Thay bằng typed interfaces

1. Tạo statement cố định và parameter list.
2. Cho dynamic identifiers qua enum/registry, không raw strings.
3. Bind arrays/numbers/dates theo type.
4. Đưa authorization context vào query interface.
5. Đặt max filters/page size và output projection.
6. Xóa fallback raw query khi errors.
7. Tách storage data khỏi SQL literal representation.

### Giai đoạn 3 — Chuyển đổi từng endpoint/worker

1. Sửa theo nhóm operations dễ kiểm chứng.
2. Có unit tests fail-before/pass-after khi tạo được repro an toàn.
3. Có integration tests trên DB engine/driver tương thích.
4. So sánh authorized results và positive business behavior.
5. Đảm bảo jobs/cache/retries dùng new builder.
6. Canary/rollout với monitoring, không bật lại unsafe path khi lỗi.

### Giai đoạn 4 — Ngăn tái diễn

1. Deprecate/remove helper và raw query interfaces không cần.
2. Quản lý exceptions với owner/justification/expiry.
3. Bổ sung review patterns và automated checks.
4. Theo dõi orphaned stored escaped data/migration.
5. Chạy mutation/cross-tenant tests trong CI.
6. Tạo runbook nếu SQL mode/driver upgrade gây drift.

**Không dùng một global search-and-replace đổi mọi `escapeSql(value)` thành `value`**, vì như vậy có thể giữ nguyên raw SQL concatenation và tạo regression nghiêm trọng hơn.

## 43. Typed filter API: thay raw SQL fragments bằng ý định nghiệp vụ

Một public API có thể nhận:

```json
{
  "filters": [
    {"field":"status","op":"eq","value":"paid"},
    {"field":"total","op":"gte","value":5000}
  ],
  "sort":"createdAt",
  "direction":"desc",
  "limit":20
}
```

Thay vì:

```json
{
  "where":"status='paid' OR 1=1",
  "orderBy":"created_at DESC"
}
```

Thiết kế contract:

```typescript
type OrderFilter =
  | { field: "status"; op: "eq"; value: "draft" | "paid" | "cancelled" }
  | { field: "total"; op: "gte"; value: number };

type OrderQuery = {
  filters: OrderFilter[];
  sort: "createdAt" | "total";
  direction: "asc" | "desc";
  limit: number;
};
```

Đối với query builder:

- Validate runtime types, không tin cast TypeScript.
- Reject unknown fields/operators và unexpected nested objects.
- Giới hạn số filters/branches, values, array lengths.
- Khi cần OR, xây AST có precedence rõ.
- Tenant filter phải được gắn ngoài toàn bộ client filter tree.
- Chọn SQL fragments từ mapping do application quản lý.
- Mọi values được bind.
- Query cost/deadline và field-level access phải được enforce.
- Không fallback bỏ filters khi một field invalid.

**Thiết kế language nhỏ có giới hạn sẽ đơn giản hơn nhiều so với việc cố “sanitize” SQL language đầy đủ.**

## 44. Xây một query builder hẹp với SQL structure được kiểm soát

Ví dụ TypeScript + PostgreSQL (`pg`) chỉ hỗ trợ một số filters:

```typescript
type Status = "draft" | "paid" | "cancelled";
type SortKey = "createdAt" | "total";
type Direction = "asc" | "desc";

const STATUS_SET = new Set<Status>([
  "draft", "paid", "cancelled",
]);

const ORDER_COLUMNS: Readonly<Record<SortKey, string>> = {
  createdAt: "created_at",
  total: "total_cents",
};

const DIRECTIONS: Readonly<Record<Direction, string>> = {
  asc: "ASC",
  desc: "DESC",
};

type ListOrdersInput = {
  tenantId: string;
  status: Status;
  sort: SortKey;
  direction: Direction;
  limit: number;
};

function buildListOrders(input: ListOrdersInput) {
  if (typeof input.tenantId !== "string" ||
      input.tenantId.length === 0 ||
      !STATUS_SET.has(input.status)) {
    throw new TypeError("Invalid query scope/status");
  }

  if (!Object.hasOwn(ORDER_COLUMNS, input.sort) ||
      !Object.hasOwn(DIRECTIONS, input.direction)) {
    throw new TypeError("Invalid sort");
  }

  if (!Number.isInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new RangeError("Invalid limit");
  }

  const orderColumn = ORDER_COLUMNS[input.sort];
  const direction = DIRECTIONS[input.direction];

  const text =
    "SELECT id, status, total_cents, created_at " +
    "FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + orderColumn + " " + direction +
    ", id ASC LIMIT $3";

  return {
    text,
    values: [input.tenantId, input.status, input.limit],
  };
}
```

**Điều kiện tiên quyết:** `tenantId` phải do authenticated authorization context cấp; hàm trên chỉ kiểm “không rỗng” và **không tự chứng minh user được quyền**. Production cần runtime schema parsing, DB role/RLS, output DTO, query timeout và integration tests.

Trong ví dụ, strings tạo SQL source **chỉ đến từ constants/allowlists server-owned**; user values nằm trong `values` array. Đó là khác biệt căn bản với helper tự escape rồi nối raw input.

## 45. Validation trước binding: kiểm ngữ nghĩa, không “lọc SQL”

Input validation vẫn cần thiết ngay cả khi dùng prepared statements:

- `status` là enum đã được công bố.
- `limit` là integer và nằm trong budget.
- `email` có type/length/domain rules phù hợp.
- `createdBefore` được parse thành timestamp đúng timezone.
- `ids` là bounded list đúng ID type.
- `sortBy` chọn từ allowed fields.
- `tenantId` được giải quyết từ principal đã xác thực.
- `dateRange` có thứ tự hợp lệ và không quá rộng.
- `amountCents` là integer chính xác, không floating NaN/Infinity.
- Unknown keys và unexpected object/array types bị xử lý theo strict contract.

**Input validation không phải là quá trình “xóa SQL keywords”**. Nếu dữ liệu cần được chấp nhận, hãy chấp nhận dưới **data type đúng** rồi bind.

Một giá trị có dạng `"DROP TABLE"` trong trường mô tả có thể hoàn toàn hợp lệ. Một `tenantId` là UUID hợp lệ lại có thể **bị từ chối** vì caller không có quyền. Đó là ba trục khác nhau: type, query boundary và authorization.

## 46. Dữ liệu đã lưu dưới dạng escaped SQL: xử lý migration cẩn trọng

Một hệ thống cũ có thể đã lưu tên `O'Reilly` thành `O''Reilly` trong DB **như text**, do escape trước khi insert bằng prepared statement hoặc escape hai lần.

Điều tra trước migration:

1. Xác định raw input và stored representation từ fixtures/samples được phép.
2. Đọc implementation của tất cả writers tại các versions liên quan.
3. Phân loại data nào thực sự bị double escape, data nào vốn chứa dấu nháy đôi hợp lệ.
4. Chọn migration mapping với **provenance** thay vì regex chung.
5. Có backup/rollback và transaction constraints.
6. Viết test chứng minh idempotence của migration khi policy cần.
7. Đối chiếu uniqueness/collation và FK references sau chuyển đổi.
8. Kiểm read paths đã thay helper và không decode lần nữa.
9. Không log raw PII trong migration report.
10. Chạy canary trên sandbox dataset tổng hợp trước môi trường thật.

**Không được thay mọi `''` thành `'` trong toàn bộ DB một cách mù quáng.** Một số dữ liệu hợp lệ có thể chứa hai dấu nháy liền nhau.

Dữ liệu persisted phải được quản lý như **business data**, không như SQL source fragment.

## 47. Dynamic JSONPath, JSONB operators và SQL expressions

Một SQL query có thể cần chọn trường từ JSONB:

```sql
SELECT id
FROM notifications
WHERE tenant_id = $1
  AND payload ->> 'kind' = $2;
```

`$2` là bound value, nhưng nếu ứng dụng cho user nhập raw SQL JSON path expression rồi nối vào `payload ->> ...`, rủi ro vẫn tồn tại.

Thiết kế:

- Mapping approved public JSON fields sang **server-owned SQL fragments**.
- Reject arbitrary SQL/JSONPath/predicate input.
- Kiểm type của JSON value và cast errors.
- Giới hạn depth, filter count và query complexity.
- Không cho client chọn sensitive nested fields.
- Duy trì tenant/owner scope ở mọi branch.
- SQL value parameters được bind qua driver.
- Nếu JSONPath string là value cho một built-in function có hỗ trợ parameter binding, dùng API đó theo đúng dialect; vẫn kiểm **quyền và độ phức tạp của expression** nếu user có thể điều khiển ngôn ngữ truy vấn.

**Không tái sử dụng SQL literal escaping để “sanitize” một SQL expression language khác**. Quản lý grammar và capabilities theo đúng context.

## 48. Truy vấn đọc/ghi, transaction và side effects

Bất kỳ helper escape nào cũng không đảm bảo mutation an toàn về business:

```sql
UPDATE orders
SET status = $1
WHERE id = $2 AND tenant_id = $3
RETURNING id, status;
```

Ví dụ này đã parameterized. Nhưng vẫn cần:

- Caller có quyền đổi trạng thái?
- Transition `draft → paid` có hợp lệ với current state?
- Có version/optimistic locking chống concurrent overwrite?
- `tenantId` được lấy từ trusted identity?
- Row-level security/DB role có đúng?
- Update có giới hạn target rows?
- Zero-row result xử lý not-found/forbidden/conflict theo policy?
- Side effects trong queue/webhook/email có idempotency?
- Logs có giữ secrets?
- Có transaction để bảo toàn multi-row invariants?

**Chống SQL injection là một property của query construction**, không thay toàn bộ tính đúng đắn của command và authorization.

## 49. Unit test: SQL text giữ nguyên khi đổi data

Với `buildListOrders` mục 44:

```typescript
import test from "node:test";
import assert from "node:assert/strict";

test("Changing status data does not alter query grammar", () => {
  const shared = {
    tenantId: "tenant-a",
    sort: "createdAt" as const,
    direction: "desc" as const,
    limit: 20,
  };

  const a = buildListOrders({
    ...shared,
    status: "draft",
  });
  const b = buildListOrders({
    ...shared,
    status: "paid",
  });

  assert.equal(a.text, b.text);
  assert.deepEqual(a.values, ["tenant-a", "draft", 20]);
  assert.deepEqual(b.values, ["tenant-a", "paid", 20]);
  assert.match(a.text, /tenant_id = \$1/);
  assert.match(a.text, /status = \$2/);
});
```

Một test khác:

```typescript
test("Unsupported sort is not interpolated", () => {
  assert.throws(() => buildListOrders({
    tenantId: "tenant-a",
    status: "paid",
    sort: "some raw SQL fragment" as never,
    direction: "desc",
    limit: 20,
  }));
});
```

Các unit tests này chứng minh:

- Dữ liệu thay không làm thay SQL source trong cùng query shape.
- Bound values được giữ riêng.
- Unknown structural selection bị reject.

**Chưa chứng minh:** actual DB driver behavior, user có quyền tenant đó, kết quả đúng rows hay query cost có chấp nhận được.

## 50. Integration test: dữ liệu có dấu nháy vẫn tìm được

Ví dụ Python `sqlite3` dùng database test tạm trong bộ nhớ:

```python
import sqlite3

def make_db():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE customers (
          id INTEGER PRIMARY KEY,
          tenant_id TEXT NOT NULL,
          name TEXT NOT NULL
        );
        INSERT INTO customers(id, tenant_id, name)
        VALUES
          (1, 'tenant-a', 'Alice'),
          (2, 'tenant-a', 'O''Reilly'),
          (3, 'tenant-b', 'O''Reilly'),
          (4, 'tenant-a', 'unknown'' OR 1=1 --');
    """)
    return conn

def search(conn, tenant_id, name):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id=? AND name=?",
        (tenant_id, name),
    ).fetchall()

def test_names_are_data():
    conn = make_db()
    try:
        assert search(conn, "tenant-a", "O'Reilly") == [(2,)]
        assert search(
            conn, "tenant-a", "unknown' OR 1=1 --"
        ) == [(4,)]
        assert search(conn, "tenant-b", "O'Reilly") == [(3,)]
    finally:
        conn.close()
```

Lưu ý: các dấu `''` trong `INSERT` fixtures là **SQL literal syntax do test author viết sẵn**, không là cơ chế ứng dụng dùng để escape untrusted input. Nếu muốn tránh mọi nhầm lẫn, có thể dùng bind params để seed fixture nữa.

**SQLite test không chứng minh PostgreSQL/MySQL/SQL Server production config an toàn**. Cần một integration suite trên DB/driver/mode tương thích môi trường thực tế.

## 51. Property-based và metamorphic tests

Không nhất thiết biết exact rows cho mọi generated value; nhưng có thể kiểm các invariants:

- Với cùng allowed sort/direction, thay data value không đổi query structure.
- Bound value được giữ nguyên theo normalization policy.
- Không có dấu nháy/semicolon/keyword nào được chèn vào SQL source.
- Unknown sort/identifier luôn reject trước DB call.
- Tenant scope luôn có trong query.
- Empty/invalid filter không làm query rộng hơn.
- Bounded page size không vượt limit.
- Một Unicode value chuẩn hóa không bị escape thêm thành data khác.
- Driver call nhận đúng số lượng parameters và đúng types.
- Data hợp lệ như `O'Reilly` vẫn hoạt động.

Pseudocode:

```typescript
forAll(arbitraryValidCustomerName(), name => {
  const query = buildCustomerSearch(
    authorizedTenantId,
    name
  );
  assert.equal(query.text, APPROVED_CUSTOMER_SEARCH);
  assert.equal(query.values[1], name);
});
```

`forAll` và `arbitraryValidCustomerName` là abstractions trong ví dụ; khi dùng framework property-based thực, phải định nghĩa generators, bounds, shrink và reproducible seed.

**Chỉ dùng generator với dữ liệu tổng hợp, bounded cases và test environment cô lập**. Một property test không được tự tạo hàng triệu SQL requests lên production.

## 52. Mutation tests: kiểm suite có thực sự bắt lỗi

Để đánh giá chất lượng regression suite, trên **test-only branch** có thể giả lập:

| Mutation | Test phải thất bại |
| --- | --- |
| Thay `$2` bằng nối raw `name` | SQL query-shape test |
| Bỏ runtime sort allowlist | Invalid sort negative test |
| Dùng raw `WHERE` fragment từ JSON | Typed filter/schema test |
| Bỏ tenant predicate | Tenant A/B exact row IDs |
| Cho `OR` branch nằm ngoài tenant group | Scoped result set test |
| Bỏ `LIMIT` cap | Query budget test |
| Bỏ escaping wildcard ở literal `LIKE` search | Exact literal match test |
| Lưu escaped string thay raw domain text | Stored data fidelity test |
| Worker dùng legacy raw helper | Second-order job test |
| DB role nâng lên superuser | Runtime privilege test |
| Trả raw DB error/params | Error privacy test |
| Catch lỗi và query không filter | Fail-closed negative test |

Nếu mutation vẫn PASS, test chưa chứng minh invariant cần thiết hoặc không chạm đúng code path. Không nên “chữa” bằng cách assert một substring vô nghĩa; hãy đo actual query shape, parameters và rows/effects.

**Mutation testing không được thay production code, dữ liệu hoặc credentials**. Chạy trong sandbox/CI riêng với rollback.

## 53. CI/CD và review gates: ngăn helper tự escape quay lại

Một pipeline tham khảo:

```text
Pull request
  -> scan high-risk SQL string construction
  -> compile/typecheck/lint
  -> unit: bind values + structural allowlists
  -> property and negative schema tests
  -> integration: real driver/DB compatible schema
  -> tenant A/B authorization tests
  -> stored procedure + background job tests
  -> error/log redaction tests
  -> migration/ORM/database version compatibility
  -> security review gate + deployment canary
```

Các rule hữu ích:

1. Reject new raw `WHERE`/`ORDER BY` fragments từ user-controlled strings.
2. Require query interfaces có bound params và scoped resources.
3. Manual review những trường hợp dynamic identifiers/procedure names.
4. Static scan không tự kết luận an toàn chỉ vì code chứa `prepare`.
5. CI fixture có ít nhất hai tenants và data với apostrophes.
6. Library upgrades chạy lại integration tests dưới DB config thật.
7. DB service role trong test giống effective runtime permission model.
8. Worker, CLI, export/import scripts nằm trong scope.
9. Mọi exception phải có owner, deadline và written rationale.
10. Failed critical regression phải block release theo chính sách, không chỉ thành cảnh báo.

**Một linter tìm `replace("'", "''")` là tín hiệu review, không tự chứng minh vulnerability; xác nhận source→sink và thực tế driver behavior.**

## 54. Case study 1: hệ thống tìm khách hàng

### 54.1. Bối cảnh

Một SaaS lưu tên khách hàng có dấu nháy. Endpoint search tạo SQL bằng cách nhân đôi apostrophe rồi nối query. Team xem đây là defense SQLi duy nhất.

### 54.2. Hành vi cần đánh giá

- User có thể nhập tên hợp lệ `O'Reilly`.
- Một search text trông như SQL condition cũng được xem là **literal text**.
- Tenant A không thể đọc rows của tenant B.
- Dynamic sort phải thuộc approved fields.
- Query length/result count có budget.
- DB error không lộ raw SQL.
- Jobs/exports cũng dùng đúng query builder.

### 54.3. Root cause

Một statement API nhận **SQL literal fragment đã được tự escape**, không nhận typed value. Do đó:

1. Caller phải biết quoting context.
2. Service có thể dùng hai escape helpers khác nhau.
3. Report endpoint bypass helper.
4. Dynamic sorting vẫn nhận raw field.
5. Không có query-shape regression.
6. DBA/ORM upgrade có thể làm assumptions không còn đúng.

### 54.4. Remediation

Đổi query API thành:

```text
SearchCustomers(
  authorizedTenantId,
  validatedName: string,
  approvedSort: CustomerSort,
  boundedLimit: int
)
  -> fixed SQL + params
  -> scoped minimal rows
```

Thêm tests `O'Reilly`, SQL-looking literal, tenant A/B, unknown sort, driver compatibility. Không chỉ chặn một input string đã từng gây lỗi.

**Bài học:** raw query string là abstraction sai; thay bằng domain values + bound parameters.

## 55. Case study 2: batch export và stored filter

### 55.1. Bối cảnh

Người dùng có thể lưu báo cáo với `filterText` trong DB. Khi chạy định kỳ, worker lấy field này, gọi `escapeSql(filterText)` rồi ghép vào `WHERE`.

### 55.2. Những câu hỏi phải hỏi

- `filterText` là **literal value** hay **full predicate** theo business contract?
- Ai được quyền chỉnh sửa filter? Có admin/migration tools không?
- Worker chạy dưới DB role nào?
- Có thể dùng các schema/tables khác qua stored input không?
- Queue jobs cũ có giữ raw SQL fragment không?
- Khi chuyển sang DSL, dữ liệu legacy có chuyển đổi được chắc chắn không?
- Query results/exports có authorization và row budget không?
- Có tests cho dữ liệu đã lưu từ trước và job retry không?

### 55.3. Biện pháp

Không tiếp tục tự escape một **SQL predicate language** bất kỳ. Định nghĩa typed DSL:

```json
{
  "field": "status",
  "op": "eq",
  "value": "paid"
}
```

Server map field/operator thành approved SQL expression, bind `paid` như value và gắn tenant predicate bắt buộc.

Với legacy raw snippets, thực hiện **quarantine/controlled migration** sau review thay vì auto-parse thành arbitrary SQL. Một số filters có thể cần user/admin cấu hình lại có xác nhận.

**Bài học:** second-order injection cần sửa worker sink và schema representation, không chỉ create form.

## 56. Case study 3: động hóa sort và chuyển DB dialect

### 56.1. Bối cảnh

Một ứng dụng ban đầu chỉ dùng một SQL engine. Sau migration, helper string-escape cũ vẫn được tái sử dụng trong query builder; đồng thời một endpoint cho phép sort field động.

Một số dữ liệu vẫn được tìm thấy; những ca có quotes và Unicode hoạt động không nhất quán.

### 56.2. Phân tích nguyên nhân

- Escape helper phụ thuộc dialect/mode cũ.
- Driver mới có placeholder style khác.
- Dynamic `sortBy` là identifier, không phải string literal.
- Unit tests dùng mock DB nên không phát hiện parser/config khác.
- Legacy data có thể bị escape trước khi lưu.
- Feature flag giữ fallback query path.
- Unicode normalization/connection encoding policy chưa thống nhất.

### 56.3. Cách khắc phục

1. Gắn driver/dialect-specific binding API cho values.
2. Dùng sort allowlist từ approved server constants.
3. Audit mọi raw query/stored procedure.
4. Xác minh connection encoding và actual SQL mode.
5. Thêm positive fixtures cho tên Unicode/quotes.
6. Check data migration và tránh double escaping.
7. Chạy integration suite dưới DB engine mới.
8. Loại bỏ legacy raw fallback.
9. Monitor errors, result parity và tenant scope sau canary.
10. Thu hẹp runtime DB permissions.

**Bài học:** một helper tự escape không mang theo hợp đồng parser đầy đủ khi hệ thống thay đổi DB/driver/encoding.

## 57. Ma trận 60 ca hồi quy chống anti-pattern tự escape SQL

Ma trận dưới đây là **khung test theo bối cảnh**, không phải khuyến nghị đưa những chuỗi này vào một database ngoài quyền. Những giá trị SQL-looking được dùng như **literal test data trong fixture tổng hợp**.

| ID | Tình huống | Security oracle |
| --- | --- | --- |
| E01 | Tên bình thường `Alice` | Bound, exact row |
| E02 | Tên có apostrophe `O'Reilly` | Data được giữ nguyên |
| E03 | Tên có hai dấu nháy đơn | Không double escape |
| E04 | Text chứa dấu chấm phẩy | SQL source ổn định |
| E05 | Text giống `OR 1=1` | Không broaden query |
| E06 | Text giống SQL comment | Không đổi AST |
| E07 | Text chứa quotes kép | Giá trị không biến thành identifier |
| E08 | Text chứa backslash | Data fidelity theo dialect |
| E09 | Unicode NFC/NFD | Normalization policy đúng |
| E10 | Emoji/multibyte text | Encoding và length đúng |
| E11 | String rỗng | Theo domain contract |
| E12 | Null/absent | Không ép thành string SQL |
| E13 | Boolean ở field string | Strict schema reject |
| E14 | Array/object ở field string | Không stringify thành raw source |
| E15 | Very long value | Bounded bytes, no query nếu invalid |
| E16 | Invalid encoding | Controlled reject/decoder policy |
| E17 | SQL mode thay đổi | Binding integration vẫn đúng |
| E18 | Connection character set drift | Test actual driver/config |
| E19 | Native vs emulated prepare config | Semantic/driver compatibility |
| E20 | Raw ORM API | Không ghép client string |
| E21 | Dynamic sort hợp lệ | Fixed approved SQL fragment |
| E22 | Unknown sort field | Reject trước DB |
| E23 | Unknown sort direction | Reject |
| E24 | Prototype/inherited sort property | Own-key allowlist |
| E25 | Dynamic table name từ client | Server-owned registry |
| E26 | Identifier quoted nhưng sai quyền | Authorization deny |
| E27 | `LIKE` literal percent | Wildcard escaping đúng contract |
| E28 | `LIKE` underscore | Exact literal-match semantics |
| E29 | `IN` list hợp lệ | Bound element values |
| E30 | `IN` list rỗng | Không bỏ WHERE |
| E31 | `IN` list quá lớn | Reject/cap |
| E32 | `LIMIT` raw string | Parse+bind/cap |
| E33 | Large offset | Query budget |
| E34 | Raw JSON `whereClause` | Typed DSL, not SQL source |
| E35 | NoSQL operator object | Không map thẳng sang SQL |
| E36 | Dynamic JSONPath expression | Allowlist/binding theo dialect |
| E37 | Stored procedure dynamic SQL | `EXECUTE ... USING`/safe API |
| E38 | DB role quá quyền | Privilege checks |
| E39 | Tenant A tìm row tenant B | Zero unauthorized rows |
| E40 | `AND`/`OR` precedence | Tenant scope bao mọi filter |
| E41 | Projection field nhạy cảm | Field-level visibility |
| E42 | Mass assignment update | Allowed fields only |
| E43 | Data escape trước khi lưu | Stored representation fidelity |
| E44 | Escape hai lần | Dữ liệu tìm/lưu chính xác |
| E45 | Legacy escaped DB row | Controlled migration/read |
| E46 | Worker replay stored filter | No second-order SQL source |
| E47 | URL decode thêm sau validation | Stable canonical semantics |
| E48 | Queue old schema version | Reject/migrate safely |
| E49 | Query helper fallback khi lỗi | Không query rộng |
| E50 | Query error response | No raw SQL/secrets |
| E51 | Query logging | Sanitized shape ID, bounded values |
| E52 | Connection pool mode reuse | Correct session state |
| E53 | Transaction concurrency | No lost update/duplicate |
| E54 | Empty search list + tenant scope | No out-of-scope scan |
| E55 | Invalid enum/status | Reject before DB |
| E56 | ORM/driver upgrade | Regression integration |
| E57 | Migrate from manual escape | Fail-before/pass-after |
| E58 | Remove query allowlist mutation | Suite FAIL |
| E59 | Legitimate Unicode names after fix | No false positive |
| E60 | CI security gate | Unsafe raw path blocks release |

**Kết quả PASS cần dựa trên actual assertion**, chẳng hạn SQL text/values, database row IDs, permissions, logs hoặc side effects; không chỉ dựa vào số lượng test cases.

## 58. Những ngộ nhận phổ biến về tự escape SQL

| Ngộ nhận | Vì sao sai hoặc thiếu |
| --- | --- |
| “Chỉ cần thay `'` thành `''`” | Chỉ nói về một literal syntax context |
| “Cấm apostrophe là đủ” | Phá tên hợp lệ và không bảo vệ mọi SQL structure |
| “Escape backslash hoạt động trên mọi database” | SQL mode/dialect/charset khác |
| “Regex chặn `SELECT` và `DROP` là chống SQLi” | Không phân tích query grammar; dễ sai semantics |
| “Data chỉ gồm số/chữ nên ghép SQL là an toàn” | Parser/identifier/authorization paths khác vẫn tồn tại |
| “Input validation là parameterization” | Validation kiểm contract, không tách SQL source |
| “SQL escaped value có thể lưu nguyên vào DB” | Biến business data thành representation phụ thuộc SQL |
| “Dùng escape hai lần an toàn hơn” | Data corruption, contract drift |
| “Đã dùng ORM thì SQL injection là bất khả thi” | Raw query methods và dynamic fragments |
| “PreparedStatement bind luôn được tên cột” | Placeholders dành cho value positions |
| “Quote identifier đủ để user chọn mọi table” | Tên bảng đúng syntax không đồng nghĩa authorized |
| “LIKE với bound value luôn tìm literal text” | Wildcards vẫn có semantics |
| “Danh sách IDs có thể escape từng phần rồi join” | Nên bind collection/elements theo driver |
| “Numbers không cần bind” | Raw numeric strings và cost/error logic |
| “Function escape của DB có nghĩa mọi dynamic SQL an toàn” | Chỉ xử lý đúng một quoting context |
| “PDO prepare luôn là native prepare ở mọi config” | Tùy driver và emulate settings |
| “Có placeholder thì DB role không cần least privilege” | Defense-in-depth và blast radius độc lập |
| “SQL parameterization thay tenant authorization” | Query vẫn có thể trả row khác tenant |
| “Tên input từ DB thì không còn untrusted” | Second-order injection vẫn xảy ra |
| “Dữ liệu JSON không thể làm SQLi” | JSON field có thể trở thành raw query fragment |
| “Bắt HTTP 500 là chứng minh bị khai thác” | Có thể chỉ là lỗi syntax/validation |
| “HTTP 200 chứng minh SQLi đã hết” | Query có thể broaden/return unauthorized rows |
| “SQL mode chỉ là setting vận hành” | Có thể thay cách parse literal/escaping |
| “Một test SQLite đủ cho mọi database” | Dialect/driver semantics khác nhau |
| “WAF block keyword là bản vá root cause” | Chỉ là containment bổ sung |
| “Bỏ escape helper là xong” | Phải thay cả SQL concatenation path |
| “Không dùng raw SQL ở controller là đủ” | Worker, job, stored procedure, report vẫn có paths |
| “Chỉ cần test tên có dấu nháy là đủ” | Identifiers, encoding, LIKE, tenant, OR, secondary paths |
| “Tăng quyền database sửa được lỗi permission” | Có thể làm tăng impact |
| “Reject mọi input lạ là an toàn và đủ” | Mất legitimate functionality, hidden unsafe abstractions |
| “Một hàm `sanitizeSql()` dùng chung mọi sink” | SQL, HTML, LDAP, shell và LLM có grammar khác nhau |
| “Double decoding không ảnh hưởng SQL query” | Representation thay đổi sau validation |
| “Test SQL shape không cần test row scope” | Binding và authorization là independent properties |
| “Prepared query không cần timeout/budget” | Value hợp lệ có thể tạo query quá đắt |
| “Security fix có thể bỏ qua migration dữ liệu cũ” | Stored escaped values/worker paths có thể còn lỗi |

**Khi review một giải pháp, hỏi nó đảm bảo *bất biến nào* thay vì chỉ nhìn tên “escape/sanitize/safe”.**

## 59. Checklist code review cho anti-pattern “Tự escape SQL”

### 59.1. Source và sink

1. Đã xác định tất cả source không tin cậy: HTTP, GraphQL, queue, DB, import, logs, tool result?
2. Có path nào ghép raw user value vào SQL source không?
3. Có helper `escapeSql`/`sanitizeSql`/`quoteSql` tự viết không?
4. Helper được gọi ở controller, service, repository hay migration?
5. Có callers bỏ qua helper?
6. Có double escaping hoặc lưu escaped text trong database?
7. Có query fallback khi lỗi validation/driver?
8. Có stored procedure hoặc trigger tạo dynamic SQL?
9. Có batch/report/CLI/cron paths nằm ngoài controller không?
10. Có third-party library tự dựng SQL source không?

### 59.2. Values và structure

11. User values có được bind bằng driver parameter API?
12. Query SQL text có static/approved fragments, không phụ thuộc raw values?
13. Placeholders đúng dialect/driver và value types?
14. Có dynamic table/schema/column name từ client không?
15. Nếu identifiers động, có server-owned allowlist/registry?
16. Sort directions/fields có enum-to-SQL mapping?
17. Dynamic operators, GROUP BY và projections có allowlist?
18. `LIKE` wildcard semantics có đúng business?
19. `IN` arrays có bounded length và bound values?
20. `LIMIT`/`OFFSET` có type/range/binding/budget?
21. Có JSON/JSONPath/raw filter strings chưa trusted?
22. ORM raw APIs có được inventory/review?
23. Có lạm dụng string formatting như f-string/template literal/`sprintf`?
24. Cùng một query shape có thay source chỉ vì value thay không?
25. Có reject unknown schema/field/operator thay vì silently ignore?

### 59.3. Context/encoding/session

26. Đã xác nhận actual DB dialect/version?
27. Connection character set và encoding có được cấu hình đúng?
28. SQL modes/session settings có ảnh hưởng quoting assumptions?
29. Emulated prepares/native prepare mode có được hiểu/test theo driver?
30. Có rủi ro session config drift qua connection pool?
31. Normalization policy có field-specific?
32. Có bước decode thêm giữa validation và SQL sink?
33. Bytes/code points/length check có phù hợp representation?
34. NULL/absent/empty được xử lý đúng ngữ nghĩa?
35. Legacy escaped data cần migration hoặc compatibility handling?

### 59.4. Quyền, lỗi và kiểm thử

36. Tenant ID có đến từ authenticated authorization context?
37. Query object/action/field authorization được enforce đúng?
38. DB runtime role có least privilege/RLS khi phù hợp?
39. Query không bị lỗi `AND`/`OR` precedence vượt tenant scope?
40. Result projection không trả sensitive fields?
41. Query có row/time/cost limits?
42. Invalid input/driver errors có fail closed không?
43. API/errors/logs có tránh raw SQL/PII/secrets?
44. Unit test có assert statement text và bound params?
45. Integration test chạy trên DB engine/driver tương thích production?
46. Có positive tests với `O'Reilly`, Unicode và text chứa SQL-looking tokens?
47. Có negative tests cho unknown sort/raw filters/arrays/objects?
48. Có exact tenant A/B result-set assertions?
49. Có tests cho stored procedure/worker/queue/cache/second-order paths?
50. Có test data fidelity khi loại bỏ double escape?
51. Có mutation test tháo binding/allowlist/tenant filter làm suite FAIL?
52. Có CI gate ngăn raw SQL concatenation mới?
53. Có owner, migration/rollback/monitoring plan cho unsafe helper còn tồn tại?
54. Có đánh giá legitimate behavior sau fix?
55. Có tài liệu hóa mọi exception và thời hạn loại bỏ?

**Không cần “PASS” một mục không liên quan**. Ghi rõ not applicable kèm lý do; mục thiếu evidence phải là pending/unknown có owner.

## 60. Runbook loại bỏ tự escape SQL

**Bước 1 — Inventory.** Tìm mọi helper và raw SQL sink; ghi owner, query operation, DB version, driver và effective role.

**Bước 2 — Phân loại context.** Value literal hay identifier/operator/SQL fragment? Có second-order stored data hoặc worker path?

**Bước 3 — Ưu tiên đường reachable.** Public endpoints, privileged workers, cross-tenant operations và data nhạy cảm cần ưu tiên cao.

**Bước 4 — Giữ bằng chứng an toàn.** Query-shape IDs, code version, sanitized logs và synthetic fixtures; không đưa raw customer data vào test corpus.

**Bước 5 — Tạo failing tests.** Kiểm quote-containing legitimate value, SQL-looking literal, unknown sort và tenant A/B scope.

**Bước 6 — Thiết kế typed interface.** Repository nhận domain values/query DTO, không nhận raw clause string.

**Bước 7 — Thay value positions.** Dùng parameterized statements bằng đúng driver API.

**Bước 8 — Xử lý structure.** Tạo allowlist/registry cho identifiers, operators, sort và projection; không bind sai thành identifiers.

**Bước 9 — Bổ sung authorization.** Trusted tenant context, object/field/action ACL và DB role tối thiểu.

**Bước 10 — Sửa phụ thuộc legacy.** Data đang double-escaped, stored filter raw, queue jobs cũ và fallback routes.

**Bước 11 — Regression trên môi trường thật tương thích.** DB driver/dialect/sql_mode/charset, ORM versions, stored procedures, worker jobs.

**Bước 12 — Positive behavior.** Tên hợp lệ có dấu nháy/Unicode, LIKE semantics và đúng sorting vẫn hoạt động.

**Bước 13 — Rollout.** Feature flag/canary, error metrics, row-count anomalies, fallback disabled, rollback không đưa unsafe code trở lại.

**Bước 14 — Cleanup.** Xóa/deprecate helper, cấm raw query interfaces ngoài exceptions được duyệt, cập nhật docs/review rules.

**Bước 15 — Theo dõi.** Query-shape monitoring, validation rejects, cross-tenant negative tests, security incident-to-regression.

**Một migration chỉ hoàn tất khi unsafe path bị loại bỏ hoặc được giới hạn rõ ràng, tests có oracle đủ mạnh và hệ thống vẫn đáp ứng chức năng được phép.**

## 61. Bài thực hành tự đánh giá

Một endpoint tìm đơn hàng nhận:

```json
{
  "tenantId": "tenant-b",
  "status": "paid",
  "sortBy": "created_at DESC",
  "name": "O'Reilly"
}
```

Code legacy:

```javascript
function escapeSql(value) {
  return String(value).replaceAll("'", "''");
}

async function searchOrders(db, body) {
  const sql =
    "SELECT * FROM orders WHERE tenant_id = '" +
    escapeSql(body.tenantId) +
    "' AND status = '" + escapeSql(body.status) +
    "' AND name = '" + escapeSql(body.name) +
    "' ORDER BY " + escapeSql(body.sortBy);

  return db.query(sql);
}
```

### Câu hỏi

1. Có bao nhiêu loại SQL context trong đoạn code?
2. `escapeSql` có phải một prepared statement không? Vì sao?
3. Vì sao `ORDER BY` vẫn không an toàn dù name/status được escape?
4. Đâu là vấn đề authorization riêng với field `tenantId`?
5. Tại sao `SELECT *` có thể gây rủi ro field-level privacy?
6. Viết một query parameterized trên PostgreSQL cho `tenantId`, `status` và `name`.
7. Thiết kế enum-to-SQL mapping cho `sortBy`.
8. Nếu user muốn sort descending, client nên gửi contract như thế nào?
9. Vì sao regex chặn apostrophe trong `name` làm sai nghiệp vụ?
10. Nếu DB có stored `name` từng bị double escape, migration cần kiểm gì?
11. Viết unit test kiểm SQL text ổn định khi đổi `name`.
12. Viết integration fixture tenant A/B với customer name trùng nhau.
13. Nếu query có `OR` trong filters, kiểm permission scope thế nào?
14. Có nên log raw SQL cùng toàn bộ values khi xảy ra lỗi? Vì sao?
15. Những chặng ngoài HTTP controller nào cần kiểm hồi quy?
16. Nếu chuyển MySQL sang PostgreSQL, những assumptions nào cần đánh giá lại?
17. Vì sao bind `sortBy` như một value không tự tạo tên cột?
18. Một legitimate input chứa SQL-looking text nên được accept/reject thế nào?
19. Đặt resource budgets nào cho search API?
20. Các test nào cần chạy trước khi xóa `escapeSql` hoàn toàn?

### Hướng giải quyết tham khảo

Client nên gửi một contract có **sort field** và **direction** riêng, ví dụ:

```json
{
  "status": "paid",
  "sort": "createdAt",
  "direction": "desc",
  "name": "O'Reilly",
  "limit": 20
}
```

Server lấy `authorizedTenantId` từ authentication context, kiểm status/sort/direction/limit, rồi tạo:

```sql
SELECT id, status, name, created_at
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND name = $3
ORDER BY created_at DESC, id ASC
LIMIT $4;
```

`$1..$4` là bound values; `ORDER BY created_at DESC` là **approved fixed structure** từ enum mapping, không do raw request ghép vào. Query chỉ trả fields được phép.

Tests cần:

- `O'Reilly` giữ nguyên dữ liệu và trả đúng row.
- SQL-looking text không đổi statement grammar.
- Invalid sort/direction bị reject trước query.
- Tenant A không thể chọn `tenant-b` bằng raw field.
- Missing/invalid values không làm query rộng hơn.
- Worker/queued filter/stored procedure nếu có cùng anti-pattern phải được sửa.
- Driver/DB version integration và data migration được kiểm.

**Đáp án quan trọng nhất:** Không sửa bằng cách “escape tốt hơn”. Hãy **loại bỏ raw SQL concatenation cho values và cấu trúc không tin cậy**, dùng API có ranh giới rõ giữa code và data.

## 62. Ghi nhớ

**Tự escape SQL** là một anti-pattern vì nó cố xử lý bảo mật bằng **thao tác chuỗi** trong khi SQL là **ngôn ngữ có parser, grammar, dialect, state và các vị trí cú pháp khác nhau**. Một phương án replace dấu nháy có thể hoạt động trong một literal context, nhưng không thay thế được truy vấn tham số hóa, allowlist cấu trúc và kiểm soát quyền.

Pipeline nên hướng tới:

```text
Untrusted HTTP / queue / stored data
  -> strict schema and field-specific normalization
  -> trusted principal, tenant and object authorization
  -> typed domain query intent
  -> server-owned SQL structure / allowed AST
  -> bound values via correct driver API
  -> DB least privilege, RLS and constraints as needed
  -> scoped minimal rows
  -> context-specific output encoding and safe logging
  -> security regression tests and continuous monitoring
```

**Bảy nguyên tắc cốt lõi:**

1. **Giá trị là data.** Bind bằng prepared/parameterized APIs, không tự quote rồi nối SQL source.
2. **Cấu trúc là code.** Tên bảng/cột, operators, sorting và projection phải từ approved registry; không nhận raw fragments tùy ý.
3. **Validation không phải escape.** Kiểm type/range/length/enum vì domain contract, không vì blacklist SQL keywords.
4. **Dialect và context quan trọng.** Backslash, literal quoting, connection charset/mode và driver semantics không đồng nhất; không copy helper giữa DB engines.
5. **Authorization là lớp riêng.** Parameterized SQL không tự giới hạn tenant, object, field hoặc action.
6. **Dữ liệu persisted không tự an toàn.** Stored filters, legacy strings, workers, stored procedures và cache có thể tạo second-order injection.
7. **Bằng chứng từ tests.** Kiểm SQL text/params, exact rows, DB roles, positive legitimate cases và fail-closed behavior; không dựa vào một chuỗi payload bị chặn.

**Nếu hệ thống có hàm tên `escapeSql`, hãy hỏi nó đang thay thế parameter binding hay chỉ là utility có ngữ cảnh hạn chế.** Với đường nhận dữ liệu không tin cậy, giải pháp lâu dài thường là đổi interface và cách xây query, không phải viết thêm quy tắc escape.











