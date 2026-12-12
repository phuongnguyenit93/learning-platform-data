# Đồng nhất kiểu dữ liệu trước khi truy vấn

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Output cho database**. Nội dung giải thích cách chuyển dữ liệu không tin cậy từ HTTP, JSON, message hoặc storage thành kiểu dữ liệu chuẩn trước khi truy vấn database. Mục tiêu là giữ nhất quán kiểu, định dạng và ngữ nghĩa giữa ranh giới ứng dụng, driver, ORM và cột database; tránh lỗi coercion, so sánh sai, truy vấn không dùng index, sai quyền truy cập hoặc ghi/đọc dữ liệu không như dự kiến.

Parameterized query là điều kiện cần để tách giá trị khỏi câu SQL, nhưng không tự động đảm bảo giá trị có kiểu và ý nghĩa đúng. Ứng dụng vẫn cần parse nghiêm ngặt, canonicalize theo schema, kiểm tra miền giá trị và bind bằng kiểu tham số phù hợp. Cùng một chuỗi có thể được hiểu thành số, ngày, boolean hoặc identifier theo những cách khác nhau ở các runtime và database khác nhau. Nếu không thống nhất trước khi truy vấn, logic nghiệp vụ và điều kiện lọc có thể cho kết quả không nhất quán.

## 1. Vì sao phải đồng nhất kiểu trước khi truy vấn?

Dữ liệu đi qua nhiều lớp:

1. Client gửi bytes và header qua HTTP.
2. Framework parse query, form, JSON hoặc multipart thành kiểu dữ liệu của runtime.
3. Validation layer kiểm tra schema và quy tắc nghiệp vụ.
4. Repository/ORM chuyển giá trị thành bind parameter.
5. Database driver mã hóa parameter theo protocol.
6. Database chuyển đổi hoặc so sánh parameter với kiểu cột.
7. Ứng dụng đọc kết quả và ánh xạ về kiểu runtime.

Mỗi lớp có thể có quy tắc chuyển đổi riêng. Nếu một lớp coi giá trị là chuỗi, lớp khác tự ép thành số, và database lại cast theo kiểu cột, cùng một input có thể có nhiều cách hiểu.

Ví dụ một API nhận `accountId` dưới dạng JSON:

~~~json
{
  "accountId": "0042"
}
~~~

Nếu database lưu `account_id` là integer, ứng dụng phải quyết định rõ `0042` có tương đương `42` hay không. Nếu đây là mã định danh có ý nghĩa giữ số 0 ở đầu, kiểu integer là sai với mô hình dữ liệu. Nếu nó là số lượng hoặc khóa số, có thể parse thành integer theo quy tắc cụ thể. Không để driver hoặc database tự quyết định ngữ nghĩa thay cho nghiệp vụ.

Kiểu dữ liệu không chỉ là chi tiết kỹ thuật. Nó ảnh hưởng tới:

- Kết quả so sánh và lọc.
- Authorization khi truy vấn theo user, tenant hoặc resource ID.
- Tính duy nhất và tính toàn vẹn dữ liệu.
- Ranh giới số, overflow và precision.
- Ngày giờ, múi giờ và khoảng thời gian.
- Hiệu năng và khả năng sử dụng index.
- Cách serialize kết quả ra JSON, HTML, log hoặc API response.

## 2. Phân biệt parse, normalize, validate và bind

Bốn bước này có mục đích khác nhau và nên được thực hiện rõ ràng.

| Bước | Mục đích | Ví dụ |
|---|---|---|
| Parse | Chuyển biểu diễn đầu vào thành kiểu dữ liệu có cấu trúc. | Chuỗi query thành integer, chuỗi ISO thành date/time, JSON text thành object. |
| Normalize/canonicalize | Đưa các biểu diễn tương đương về một dạng chuẩn theo schema. | Chuẩn hóa UUID chữ thường, quy định timezone UTC, chuẩn hóa enum. |
| Validate | Kiểm tra kiểu, miền giá trị, độ dài và quy tắc nghiệp vụ. | ID dương, page size tối đa 100, trạng thái thuộc enum cho phép. |
| Bind | Truyền giá trị vào query bằng parameter có kiểu phù hợp. | Bind integer vào cột integer, timestamp vào timestamptz, decimal vào numeric. |

Không dùng validation thay cho parse. Kiểm tra chuỗi có chứa chữ số không có nghĩa giá trị đã là integer hợp lệ. Cũng không dùng bind thay cho validation. Parameter binding ngăn dữ liệu trở thành cú pháp SQL, nhưng một giá trị sai kiểu vẫn có thể gây lỗi, bị cast không mong muốn hoặc làm sai điều kiện nghiệp vụ.

Quy trình nên có một representation chuẩn nội bộ. Sau khi parse và validate, repository nhận một object có kiểu rõ ràng thay vì nhận raw request hoặc chuỗi tùy ý.

## 3. Tránh implicit coercion và loose comparison

Các ngôn ngữ lập trình và database không có cùng quy tắc ép kiểu. Một số runtime chuyển chuỗi rỗng thành số 0 trong một phép chuyển đổi; một số hàm parse chấp nhận phần đầu của chuỗi rồi bỏ phần còn lại; một số phép so sánh lỏng coi chuỗi số và số là tương đương.

Ví dụ JavaScript:

~~~js
Number("")       // 0
Number("  ")     // 0
parseInt("42xyz", 10) // 42
Number("42xyz")  // NaN
~~~

Các kết quả này khác nhau. Nếu API dùng `parseInt` để kiểm tra ID, chuỗi `42xyz` có thể bị chấp nhận như `42`. Nếu dùng `Number` mà không kiểm tra chuỗi rỗng, input rỗng có thể biến thành `0`.

Hãy kiểm tra định dạng đầy đủ trước hoặc trong quá trình parse:

~~~js
function parsePositiveInteger(raw, maxValue) {
  if (typeof raw !== "string") return null;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) return null;

  const value = Number(raw);

  if (!Number.isSafeInteger(value)) return null;
  if (value < 1 || value > maxValue) return null;

  return value;
}
~~~

Ví dụ trên yêu cầu chuỗi số nguyên không có dấu, không có khoảng trắng và không có số 0 thừa ở đầu, sau đó kiểm tra miền giá trị và giới hạn an toàn của JavaScript Number. Nếu nghiệp vụ cần chấp nhận `0042`, hãy định nghĩa rõ quy tắc normalize thay vì vô tình chấp nhận.

Không dùng phép so sánh lỏng như `==` để kiểm tra ID, role, trạng thái hoặc giá trị bảo mật. Dùng kiểu rõ ràng và so sánh strict sau parse. Với runtime có coercion phức tạp, tránh dựa vào phép chuyển đổi ngầm ở boundary.

## 4. Parse theo schema của từng trường

Không có một quy tắc parse chung cho mọi trường. Hãy định nghĩa type contract cho từng field.

| Trường | Kiểu chuẩn trong ứng dụng | Quy tắc parse/validate |
|---|---|---|
| ID số | Integer hoặc bigint | Chỉ chấp nhận biểu diễn số nguyên đầy đủ; kiểm tra dấu, giới hạn và overflow. |
| UUID | Kiểu UUID hoặc chuỗi canonical | Parse theo định dạng UUID; chuẩn hóa cách viết; từ chối giá trị sai. |
| Boolean | Boolean | Chỉ nhận tập biểu diễn đã quy định; không coi mọi chuỗi không rỗng là true. |
| Enum/status | Enum nội bộ | So sánh với allowlist giá trị; từ chối giá trị lạ. |
| Date | Ngày lịch không kèm giờ | Dùng định dạng ngày rõ ràng, ví dụ `YYYY-MM-DD`; kiểm tra ngày tồn tại. |
| Timestamp | Instant có timezone | Yêu cầu offset hoặc quy ước UTC; parse thành instant chuẩn. |
| Decimal/money | Decimal chính xác | Không dùng binary floating point cho số tiền; kiểm tra scale và range. |
| Text/code | String | Quy định Unicode normalization, độ dài, encoding và collation nếu liên quan. |
| Array/list | Mảng có kiểu phần tử | Kiểm tra số lượng, kiểu từng phần tử và loại phần tử trùng nếu cần. |
| JSON object | Object theo schema | Kiểm tra cấu trúc, field được phép, độ sâu và kích thước. |

Schema cần được dùng nhất quán ở API boundary, service và repository. Tránh để một controller coi `id` là string, service coi là number, còn repository tự cast tùy ý.

Một DTO hoặc command object có kiểu rõ ràng giúp làm rõ contract:

~~~ts
type SearchOrders = {
  accountId: string;       // UUID đã parse và canonicalize
  page: number;            // integer trong miền cho phép
  pageSize: number;        // 1..100
  status: "open" | "paid" | "cancelled";
  from: Date | null;       // instant đã chuẩn hóa
};
~~~

Đối tượng này chỉ được tạo sau khi validation thành công. Không truyền trực tiếp `req.query` hoặc `req.body` xuống repository.

## 5. Integer, bigint và overflow

Integer có giới hạn theo kiểu dữ liệu. Ví dụ JavaScript `Number` chỉ biểu diễn chính xác mọi integer trong một miền hữu hạn; database có thể hỗ trợ bigint lớn hơn. Nếu ID hoặc counter vượt miền an toàn của runtime, parse thành Number có thể làm tròn và truy vấn nhầm bản ghi.

Cần xác định:

- Kiểu cột trong database.
- Kiểu parameter mà driver hỗ trợ.
- Miền giá trị tối đa/tối thiểu.
- Kiểu biểu diễn trong runtime.
- Cách serialize sang JSON nếu giá trị vượt safe integer.

Nếu database dùng BIGINT, có thể giữ giá trị dưới dạng decimal string canonical hoặc dùng kiểu bigint của runtime/driver. Không chuyển sang Number nếu có thể mất precision. Khi serialize JavaScript BigInt sang JSON, cần chuyển đổi có chủ đích theo API contract vì `JSON.stringify` mặc định không serialize BigInt.

Ví dụ kiểm tra bigint bằng chuỗi:

~~~js
function parseUnsignedBigInt(raw) {
  if (typeof raw !== "string") return null;
  if (!/^(0|[1-9][0-9]*)$/.test(raw)) return null;

  try {
    return BigInt(raw);
  } catch {
    return null;
  }
}
~~~

Cần kiểm tra thêm giới hạn nghiệp vụ và giới hạn cột trước khi bind. Việc BigInt parse thành công không có nghĩa nó nằm trong miền của database hoặc user có quyền truy cập record đó.

## 6. Decimal, tiền tệ và precision

Binary floating point không biểu diễn chính xác nhiều số thập phân. Ví dụ các phép tính với `0.1` và `0.2` có thể cho kết quả gần đúng thay vì đúng tuyệt đối. Nếu dùng số thực cho tiền hoặc giá trị cần scale cố định, phép so sánh và điều kiện truy vấn có thể sai ở ranh giới.

Các nguyên tắc:

- Dùng `DECIMAL`/`NUMERIC` trong database cho giá trị thập phân chính xác.
- Dùng decimal library hoặc biểu diễn chuỗi canonical ở tầng ứng dụng.
- Quy định số chữ số sau dấu thập phân (scale).
- Kiểm tra range và rounding mode theo nghiệp vụ.
- Không parse số tiền bằng `parseFloat` rồi bind nếu precision quan trọng.
- Không tự thêm dấu phân cách hàng nghìn hoặc đổi dấu thập phân theo locale trước khi parse.

Ví dụ input hiển thị theo locale `1.234,56` có thể có nghĩa một nghìn hai trăm ba mươi tư phẩy năm sáu, nhưng ở locale khác lại có cách hiểu khác. API nên dùng một định dạng máy thống nhất, ví dụ decimal string `1234.56`, rồi validate scale và range.

Với tiền có đơn vị tiền tệ, lưu cả amount và currency code. Không so sánh hai amount khác currency như thể cùng đơn vị. Khi query, bind amount vào kiểu NUMERIC/DECIMAL và currency vào cột mã tiền tệ đã validate.

## 7. Boolean, enum và trạng thái

Boolean có nhiều biểu diễn ở các giao thức: `true`/`false`, `1`/`0`, `"true"`/`"false"`, checkbox có thể không gửi field khi bỏ chọn. Không dùng truthiness của chuỗi để suy ra boolean: chuỗi `"false"` trong JavaScript là truthy.

Hãy quy định biểu diễn được chấp nhận:

~~~js
function parseBoolean(raw) {
  if (raw === true || raw === "true") return true;
  if (raw === false || raw === "false") return false;
  return null;
}
~~~

Nếu API chỉ chấp nhận JSON boolean, từ chối chuỗi `"true"` và `"false"` thay vì tự ép kiểu. Việc chấp nhận nhiều biểu diễn chỉ phù hợp khi có contract rõ ràng và tương thích ngược.

Với enum như trạng thái đơn hàng, role hoặc loại giao dịch, dùng allowlist và mapping sang enum nội bộ. Không truyền raw string vào câu SQL nếu giá trị cần thuộc tập cố định. Nếu enum thay đổi theo database, đồng bộ migration và validation schema; khi nhận giá trị mới chưa được hỗ trợ, trả lỗi rõ ràng thay vì fallback sang trạng thái mặc định nguy hiểm.

## 8. Date, timestamp và timezone

Ngày và thời điểm là hai khái niệm khác nhau:

- **Date:** một ngày lịch như sinh nhật hoặc ngày hóa đơn; không có timezone.
- **Instant/timestamp:** một thời điểm cụ thể trên dòng thời gian; cần offset/timezone khi chuyển đổi.
- **Local datetime:** giờ địa phương chưa gắn với timezone; không đủ để xác định instant nếu thiếu vùng thời gian.

Không parse ngày bằng cách dựa vào locale của server hoặc browser. Chuỗi `03/04/2026` có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy locale. API nên dùng định dạng chuẩn như `YYYY-MM-DD` cho date và ISO 8601 có offset cho instant.

Ví dụ:

~~~text
date:      2026-12-12
timestamp: 2026-12-12T09:30:00+07:00
UTC:       2026-12-12T02:30:00Z
~~~

Chuẩn hóa instant về UTC hoặc kiểu instant trong runtime trước khi bind. Database có kiểu timestamp with time zone và without time zone với semantics khác nhau; chọn kiểu theo nghiệp vụ. Không tự thêm timezone của server vào một giá trị thiếu offset nếu contract không quy định.

Khi query theo khoảng thời gian, ưu tiên khoảng nửa mở `[start, end)` để tránh lỗi tại ranh giới độ chính xác và tránh phải tạo "giây cuối cùng của ngày". Chuyển ngày nghiệp vụ sang instant theo timezone được xác định, rồi bind start/end rõ ràng.

## 9. NULL, missing, empty và default

Các trạng thái này không tương đương:

- Field không xuất hiện trong request (missing).
- Field xuất hiện với JSON `null`.
- Chuỗi rỗng `""`.
- Chuỗi chỉ có whitespace.
- Số `0` hoặc boolean `false`.
- Giá trị mặc định do ứng dụng gán.

Nếu gộp chúng, truy vấn có thể thay đổi ý nghĩa. Ví dụ API update có thể cần phân biệt "không gửi field" (giữ nguyên), `null` (xóa giá trị) và chuỗi rỗng (đặt thành rỗng nếu cho phép). Trong SQL, `NULL` không so sánh bằng `= NULL`; cần `IS NULL` hoặc điều kiện được thiết kế phù hợp.

Tạo contract cho từng endpoint:

| Input state | Ý nghĩa có thể chọn | Hành vi |
|---|---|---|
| Missing | Không yêu cầu thay đổi field | Bỏ qua update field. |
| `null` | Xóa/không có giá trị | Chỉ chấp nhận nếu field nullable và nghiệp vụ cho phép. |
| Empty string | Giá trị text rỗng | Chấp nhận hoặc từ chối theo schema. |
| Whitespace | Chuỗi chỉ có khoảng trắng | Trim hoặc từ chối theo policy; không tự suy ra null. |
| Zero/false | Giá trị hợp lệ có thể là 0/false | Giữ nguyên, không dùng truthy fallback. |

Không viết code như `value || default` nếu 0, false hoặc chuỗi rỗng là giá trị hợp lệ. Dùng kiểm tra presence/null tường minh. Ở SQL, dùng `IS NULL`, `COALESCE` hoặc điều kiện optional filter theo semantics được xác định; không dùng `COALESCE` một cách máy móc nếu nó làm mất phân biệt giữa missing và null.

## 10. UUID, identifier và chuỗi có số 0 đầu

Không phải mọi chuỗi chỉ gồm chữ số đều là số. Mã tài khoản, mã bưu chính, số điện thoại, mã nhân viên hoặc mã sản phẩm có thể có số 0 ở đầu và không mang ngữ nghĩa toán học. Chuyển chúng thành integer sẽ làm mất biểu diễn và có thể tạo va chạm.

Phân biệt:

- **Quantity/counter:** dữ liệu số, có thể thực hiện phép toán.
- **Database numeric key:** khóa số theo schema.
- **Business identifier:** mã định danh, nên giữ kiểu string hoặc UUID ngay cả khi chỉ chứa chữ số.
- **Opaque token:** chuỗi không có phép toán số học; không parse thành số.

UUID nên được parse theo grammar UUID, canonicalize về dạng chuẩn và bind vào kiểu UUID nếu database hỗ trợ. Không tự cắt bỏ dấu gạch hoặc sửa chuỗi sai định dạng để "cố làm cho hợp lệ". Nếu một ID không parse được, từ chối request thay vì query bằng giá trị gần đúng.

## 11. Unicode, collation và so sánh chuỗi

Chuỗi có thể có nhiều biểu diễn Unicode tương đương về mặt hiển thị. Ví dụ một ký tự có thể được biểu diễn bằng code point dựng sẵn hoặc base character kết hợp combining mark. Database collation cũng có thể so sánh không phân biệt hoa thường, dấu hoặc một số khác biệt ký tự.

Đối với username, mã định danh hoặc khóa tra cứu:

- Quy định normalization form (thường là NFC nếu phù hợp với sản phẩm).
- Quy định case sensitivity và collation.
- Không tự lowercase mọi chuỗi nếu nghiệp vụ phân biệt hoa thường.
- Không dùng hiển thị trực quan làm bằng chứng hai identifier giống nhau.
- Dùng cùng quy tắc ở lúc ghi, lúc query và lúc kiểm tra uniqueness.
- Giữ bản gốc nếu cần hiển thị/audit, nhưng query bằng canonical key đã định nghĩa.

Không áp dụng Unicode normalization một cách tùy tiện cho password hoặc opaque secret; quy tắc cần phụ thuộc loại trường và giao thức. Nếu DB collation không khớp với quy tắc ứng dụng, có thể xảy ra duplicate, lookup không nhất quán hoặc bypass uniqueness. Hãy thiết kế collation/index phù hợp và test với các trường hợp Unicode.

## 12. Bind parameter đúng kiểu database

Parameterized query tách SQL structure khỏi data value, ngăn giá trị bị diễn giải thành cú pháp SQL. Nhưng ứng dụng vẫn cần truyền đúng kiểu parameter. Driver có thể suy luận kiểu dựa trên runtime object, query context hoặc protocol. Nếu không rõ, dùng API typed parameter hoặc cast parameter rõ ràng theo database.

Ví dụ PostgreSQL với UUID, timestamp và decimal:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE account_id = $1::uuid
  AND created_at >= $2::timestamptz
  AND total >= $3::numeric
ORDER BY created_at DESC;
~~~

Giá trị `$1`, `$2`, `$3` vẫn được bind riêng. Cast ở đây xác định kiểu mong đợi của parameter; nó không phải nối chuỗi vào SQL. Hãy validate trước khi bind để lỗi định dạng được xử lý ở API boundary thay vì phụ thuộc lỗi cast từ database.

Ví dụ với Java JDBC:

~~~java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE account_id = ?
      AND created_at >= ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setObject(1, accountUuid);
    statement.setObject(2, fromInstant);
    statement.setBigDecimal(3, minimumAmount);

    try (ResultSet result = statement.executeQuery()) {
        // Map kết quả theo schema đã biết.
    }
}
~~~

Chọn setter tương ứng kiểu driver/database hỗ trợ. Với UUID, Instant, BigDecimal hoặc enum, xác minh mapping của driver đang dùng. Không chuyển tất cả giá trị thành String rồi hy vọng database cast đúng. Nếu driver không hỗ trợ type cụ thể, dùng representation được tài liệu hóa và cast parameter một cách rõ ràng.

## 13. Ví dụ ở tầng ứng dụng: validate trước repository

Một service nên chuyển raw request thành query object đã chuẩn hóa trước khi gọi repository:

~~~ts
type OrderQuery = {
  accountId: string;
  page: number;
  pageSize: number;
  from: Date | null;
};

function buildOrderQuery(input: unknown): OrderQuery {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_QUERY");
  }

  const value = input as Record<string, unknown>;

  if (typeof value.accountId !== "string") {
    throw new Error("INVALID_ACCOUNT_ID");
  }

  const accountId = parseUuid(value.accountId);
  if (!accountId) throw new Error("INVALID_ACCOUNT_ID");

  const page = parsePositiveInteger(String(value.page ?? "1"), 100000);
  const pageSize = parsePositiveInteger(String(value.pageSize ?? "25"), 100);

  if (page === null || pageSize === null) {
    throw new Error("INVALID_PAGINATION");
  }

  const from = value.from === undefined || value.from === null
    ? null
    : parseIsoInstant(value.from);

  if (value.from !== undefined && value.from !== null && from === null) {
    throw new Error("INVALID_FROM_DATE");
  }

  return { accountId, page, pageSize, from };
}
~~~

`parseUuid` và `parseIsoInstant` ở đây là hàm parse theo thư viện đã chọn, có test cho format, timezone và canonical form. Không viết parser UUID/date bằng regex đơn giản nếu nó bỏ qua quy tắc của định dạng.

Repository nhận object có kiểu rõ ràng:

~~~ts
async function findOrders(query: OrderQuery) {
  const sql = [
    "SELECT order_id, created_at, total",
    "FROM orders",
    "WHERE account_id = $1::uuid",
    "AND ($2::timestamptz IS NULL OR created_at >= $2::timestamptz)",
    "ORDER BY created_at DESC",
    "LIMIT $3 OFFSET $4"
  ].join("\n");

  return db.query(sql, [
    query.accountId,
    query.from?.toISOString() ?? null,
    query.pageSize,
    (query.page - 1) * query.pageSize
  ]);
}
~~~

Ví dụ minh họa kiểu query parameter; trong triển khai thực tế, kiểm tra driver có bind Date/Instant theo cách mong đợi hay không. Với query optional filter, có thể tạo hai query template cố định (có/không có điều kiện) để tránh biểu thức `OR parameter IS NULL` ảnh hưởng kế hoạch truy vấn. Không nội suy raw input vào SQL.

Cần kiểm tra phép tính offset không overflow và nằm trong giới hạn. `page` và `pageSize` phải được giới hạn trước khi nhân. Authorization theo account/tenant phải được xác minh ở server, không dựa vào việc UUID parse thành công.

## 14. Không dùng CAST để che dữ liệu sai kiểu

Ép kiểu trong SQL có thể hữu ích khi cần xác định rõ kiểu parameter, nhưng không nên dùng để che input sai định dạng hoặc chuyển đổi cột trong mọi điều kiện.

Ví dụ:

~~~sql
-- Thường tốt hơn: parameter có kiểu rõ ràng, cột giữ nguyên kiểu
SELECT *
FROM customers
WHERE customer_id = $1::bigint;

-- Có thể làm giảm khả năng dùng index tùy database/index
SELECT *
FROM customers
WHERE customer_id::text = $1;
~~~

Cast cột trong điều kiện có thể khiến database không dùng index thông thường hoặc phải tính toán trên nhiều dòng. Hành vi phụ thuộc optimizer và index expression; cần kiểm tra execution plan thay vì giả định. Ưu tiên parse input thành kiểu cột rồi bind parameter đúng kiểu.

Không cast chuỗi tùy ý thành kiểu số/date rồi coi mọi lỗi là "không tìm thấy". Lỗi parse có thể chỉ ra request sai hoặc tấn công dò input. Xử lý lỗi định dạng tại boundary và ghi mã lỗi an toàn.

## 15. Dynamic query: value và identifier là hai loại khác nhau

Parameter placeholder thường chỉ bind được value, không thay thế tên bảng, tên cột, keyword hoặc hướng sắp xếp. Không nối raw input vào identifier chỉ vì value parameter đã được dùng.

Ví dụ sort field phải được chọn từ allowlist:

~~~ts
const sortColumns = {
  newest: "created_at",
  amount: "total",
  status: "status"
} as const;

const sortColumn = sortColumns[requestedSort as keyof typeof sortColumns]
  ?? sortColumns.newest;

const direction = requestedDirection === "asc" ? "ASC" : "DESC";

const sql = [
  "SELECT order_id, created_at, total, status",
  "FROM orders",
  "ORDER BY " + sortColumn + " " + direction,
  "LIMIT $1"
].join("\n");
~~~

Trong ví dụ, identifier và keyword đến từ các hằng số allowlist, còn limit là parameter. Không lấy tên cột hoặc hướng sort trực tiếp từ request. Với schema/table/column động, dùng mapping nội bộ từ key nghiệp vụ sang identifier đã được quản trị; không dựa vào việc quote identifier để biến input tùy ý thành an toàn.

## 16. Array, IN clause và JSON field

Một array đầu vào cần được validate cả kiểu phần tử và số lượng. Không ghép các phần tử thành chuỗi SQL `IN (...)`.

Một số driver hỗ trợ bind array thành một parameter; một số cần tạo số placeholder tương ứng với số phần tử. Nếu tạo placeholder động, chỉ sinh phần cú pháp từ số lượng đã giới hạn, còn từng giá trị vẫn bind riêng. Từ chối mảng quá lớn và quy định rõ hành vi với mảng rỗng.

Với JSON/JSONB column, parse JSON thành object có schema trước khi lưu hoặc query. Nếu query theo JSON field, xác định kiểu mong đợi của giá trị và dùng operator/cast phù hợp. Không so sánh số trong JSON như text nếu nghiệp vụ yêu cầu numeric semantics. Đặt giới hạn depth, field count và kích thước JSON để tránh parser/query tiêu tốn tài nguyên.

Không merge JSON object không tin cậy trực tiếp vào query options hoặc ORM filter object. Một số ORM diễn giải key đặc biệt thành operator. Hãy map field được phép vào query object mới, từ chối operator lạ và chỉ cho phép filter/sort đã định nghĩa.

## 17. ORM không loại bỏ nhu cầu đồng nhất kiểu

ORM có thể cung cấp model type, parameter binding và query builder, nhưng không tự động đảm bảo request data đã được parse đúng. Một DTO nhận string có thể được gán thẳng vào field numeric; ORM có thể cast hoặc driver có thể serialize theo quy tắc riêng.

Các thực hành cần có:

- Dùng DTO/input schema riêng cho API và model persistence.
- Parse trước khi gán vào entity.
- Không bind toàn bộ request body vào model (mass assignment).
- Xác định type mapping của ORM và database driver.
- Dùng query builder parameterized cho value.
- Allowlist field được phép lọc/sắp xếp.
- Không nhận raw ORM operator hoặc where object từ client.
- Kiểm tra generated SQL và parameter types khi có lỗi hoặc query quan trọng.

TypeScript type chỉ tồn tại lúc compile; JSON từ network vẫn là runtime input. Type assertion như `input as number` không chuyển đổi hoặc validate giá trị. Cần runtime validation trước khi repository nhận dữ liệu.

## 18. Database output cũng cần được đọc theo kiểu rõ ràng

Đồng nhất kiểu không dừng ở lúc gửi query. Driver có thể trả dữ liệu theo kiểu khác với ứng dụng mong đợi. Ví dụ một số driver trả BIGINT hoặc NUMERIC dưới dạng string để tránh mất precision; timestamp có thể thành Date object hoặc string tùy cấu hình; JSON column có thể được parse tự động.

Hãy xác định mapping kết quả:

| Database type | Cách map cần quyết định |
|---|---|
| BIGINT | BigInt hoặc decimal string; tránh Number nếu vượt safe integer. |
| NUMERIC/DECIMAL | Decimal object hoặc string chính xác; tránh binary float cho tiền. |
| DATE | Date-only type/string; tránh tự thêm timezone. |
| TIMESTAMP/TIMESTAMPTZ | Instant/Date có quy ước timezone rõ ràng. |
| UUID | UUID canonical string hoặc UUID type. |
| JSON/JSONB | Parse theo schema, giới hạn depth/size và validate lại. |
| NULL | Giữ null rõ ràng; không tự thay bằng chuỗi rỗng hoặc 0 nếu không có policy. |

Không giả định dữ liệu từ database là an toàn để render. Record có thể được nhập từ nguồn cũ, batch job, admin tool hoặc hệ thống khác. Khi xuất ra HTML, JSON, CSV, log hoặc URL, vẫn cần encoding/serialization theo ngữ cảnh và kiểm soát dữ liệu nhạy cảm.

## 19. Xử lý lỗi kiểu dữ liệu và observability

Lỗi parse/validation nên được phát hiện trước khi chạy query. Trả lỗi client ổn định như `INVALID_ACCOUNT_ID`, `INVALID_DATE_RANGE` hoặc `INVALID_AMOUNT`; không trả raw database error, SQL text, schema name hoặc stack trace.

Log có thể ghi:

- Endpoint và field gây lỗi.
- Mã validation và kiểu mong đợi.
- Request/correlation ID.
- Database driver/runtime version khi cần điều tra.
- Query duration và số dòng trả về ở dạng tổng hợp.

Không log raw secret, token, toàn bộ query value hoặc dữ liệu cá nhân không cần thiết. Nếu cần debug kiểu, ghi type và length đã giảm nhạy cảm, không ghi payload đầy đủ.

Theo dõi các lỗi cast, conversion failure, overflow, query plan regression và tỷ lệ query trả 0 dòng bất thường. Sự gia tăng có thể chỉ ra thay đổi contract, driver upgrade, dữ liệu cũ hoặc input bất thường.

## 20. Kiểm thử tính nhất quán kiểu dữ liệu

Test cần bao phủ cả parse layer, repository binding và database thật hoặc test instance có cùng kiểu schema.

### Kiểm thử parse và validation

- Giá trị đúng kiểu, đúng miền và tại hai biên.
- Chuỗi rỗng, whitespace, dấu cộng/trừ, số 0 đầu và chuỗi có hậu tố.
- Integer vượt giới hạn runtime hoặc cột DB.
- UUID đúng/sai định dạng, chữ hoa/thường và dấu phân cách.
- Boolean JSON và chuỗi `"true"`/`"false"`.
- Date không hợp lệ, leap day, timezone thiếu và offset khác nhau.
- Decimal scale quá lớn, giá trị vượt range và biểu diễn locale.
- Missing, null, empty, zero và false.
- Unicode NFC/NFD, case và collation.

### Kiểm thử query/driver/database

- Xác minh parameter được bind, không nội suy vào SQL.
- Xác minh parameter type khớp cột mong đợi.
- Giá trị BIGINT/NUMERIC không mất precision qua round trip.
- Timestamp được lưu/truy vấn đúng instant ở nhiều timezone.
- NULL filter và optional filter có semantics đúng.
- Array rỗng, mảng lớn và phần tử sai kiểu được xử lý theo policy.
- Dynamic sort/filter chỉ chọn identifier allowlist.
- Execution plan vẫn dùng index ở query quan trọng.
- Database output được map về kiểu ứng dụng như contract.

### Property và regression tests

Với parser quan trọng, dùng property-based test hoặc fuzzing có giới hạn để tạo chuỗi bất thường, Unicode, số lớn và ngày biên. Test canonicalization phải đảm bảo cùng một giá trị hợp lệ có một biểu diễn chuẩn và input sai không được âm thầm chuyển thành giá trị khác.

Sau khi nâng phiên bản ORM, driver, runtime hoặc database, chạy lại test type mapping và query plan. Không chỉ test unit parser; cần integration test qua toàn bộ boundary.

## 21. Checklist triển khai

- [ ] Có schema/type contract rõ ràng cho từng query field.
- [ ] Raw request không được truyền trực tiếp xuống repository.
- [ ] Parse và canonicalize trước validation nghiệp vụ.
- [ ] Không dùng implicit coercion, loose comparison hoặc parse một phần chuỗi.
- [ ] Phân biệt identifier dạng chuỗi với quantity dạng số.
- [ ] Integer/bigint được kiểm tra overflow và safe range.
- [ ] Money dùng NUMERIC/DECIMAL và decimal representation chính xác.
- [ ] Date, timestamp và timezone có semantics rõ ràng.
- [ ] Missing, null, empty, zero và false được xử lý riêng.
- [ ] UUID, enum, Unicode và collation có quy tắc nhất quán.
- [ ] Dùng parameterized query và bind parameter theo kiểu driver/database.
- [ ] Dynamic identifier/sort/filter chỉ lấy từ allowlist.
- [ ] Array, JSON và ORM filter có schema, size/depth limits.
- [ ] Không dùng CAST trên cột để che input sai kiểu nếu làm sai semantics/index.
- [ ] Database output được map về kiểu runtime rõ ràng và encode khi xuất theo ngữ cảnh.
- [ ] Lỗi client không làm lộ SQL, schema, stack trace hoặc dữ liệu nhạy cảm.
- [ ] Có integration/property tests cho boundary, precision, timezone, NULL và driver mapping.

## 22. Kết luận

Đồng nhất kiểu dữ liệu trước khi truy vấn giúp ứng dụng và database hiểu một giá trị theo cùng một ngữ nghĩa. Parse theo schema, canonicalize một lần, validate miền giá trị và bind parameter bằng kiểu phù hợp với cột. Không dựa vào implicit coercion, chuỗi parse một phần, floating point cho tiền hoặc timezone ngầm định. Parameterized query vẫn là bắt buộc để bảo vệ cấu trúc SQL, nhưng cần kết hợp type contract, allowlist cho identifier động và kiểm thử mapping của driver/database. Khi đọc kết quả, giữ precision và kiểu rõ ràng rồi serialize/encode theo ngữ cảnh đầu ra.
