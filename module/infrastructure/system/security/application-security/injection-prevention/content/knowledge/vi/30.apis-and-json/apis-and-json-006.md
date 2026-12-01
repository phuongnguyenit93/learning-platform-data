# JSON number limits: giới hạn giá trị, độ chính xác và chi phí xử lý số trong API

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **cú pháp số JSON**, giá trị toán học và kiểu số thực tế mà parser/runtime tạo ra.
2. Giải thích vì sao `9007199254740993`, `1e400`, `0.1`, `-0` và một numeric token rất dài có thể gây những vấn đề **khác nhau** dù đều liên quan đến JSON numbers.
3. Đặt **JSON number limits** theo từng chiều: kích thước token, chữ số có nghĩa, số chữ số phần thập phân, độ lớn exponent, miền giá trị, dấu và ngân sách cho toàn request.
4. Áp dụng **kiểm kiểu nghiêm ngặt**, ranh giới `min/max`, `safe integer`, decimal chính xác, cùng quy tắc không âm, không bằng 0 hoặc số trang tối đa theo nghiệp vụ.
5. Phân biệt hành vi của JavaScript/Node.js, Python, Go và Java đối với overflow, underflow, precision, `NaN`/`Infinity` và số nguyên lớn.
6. Biết khi nào phải thiết kế API dùng **chuỗi decimal có schema** cho tiền, định danh hoặc giá trị lớn thay vì JSON number.
7. Hiểu giới hạn số là một lớp phòng vệ chống **resource exhaustion, business logic abuse và lỗi chuyển đổi kiểu**, nhưng không thay authorization, SQL parameterization hoặc kiểm quyền khi dùng số như tham số của parser khác.
8. Viết unit/integration tests bao phủ boundary values, numeric representation, pagination, số tiền, số lượng, parser behavior và dữ liệu đã lưu từ hệ thống khác.

Bài thuộc chương **API và JSON** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm trực tiếp ở đây là **JSON number limits**: kiểm soát giá trị số khi chuyển qua ranh giới parser, kiểu dữ liệu, nghiệp vụ và tài nguyên; không biến các giả định về kiểu số thành cơ hội lạm dụng API.

## 1. Vì sao một số JSON có thể là vấn đề bảo mật?

Một API nhận request:

~~~http
POST /api/reports/export HTTP/1.1
Content-Type: application/json

{"reportId":"report-42","pageSize":20,"copies":1}
~~~

Mục đích hợp lệ: chỉ xuất dữ liệu mà người dùng có quyền, với kích thước trang và số bản sao giới hạn. Nếu backend không ràng buộc `pageSize` hay `copies`, một input có thể tạo hàng triệu truy vấn/bản sao, làm quá tải DB, CPU, disk hoặc queue.

Một loại lỗi khác: người dùng gửi số có magnitude/precision vượt khả năng biểu diễn của runtime, backend làm tròn hoặc đổi kiểu rồi dùng nó như ID, đơn giá hoặc số dư. Khi đó vấn đề không nhất thiết là **injection vào cú pháp**: nó có thể là **integer precision loss, overflow, authorization mismatch hoặc business logic abuse**.

### Ranh giới tổng quát

~~~mermaid
flowchart TD
    A["HTTP/JSON bytes"] --> B["Giới hạn body bytes/depth"]
    B --> C["JSON lexical parsing"]
    C --> D["Runtime numbers / decimal representation"]
    D --> E["Schema: type + precision + range"]
    E --> F["Business invariants + authz"]
    F --> G["DB/queue/CLI/search/financial calculations"]
    G --> H["Bounded execution + safe serialization"]
~~~

Mỗi tầng có câu hỏi riêng. Một chuỗi là **JSON hợp lệ** không đồng nghĩa giá trị đã **được biểu diễn chính xác**, không đồng nghĩa nằm trong **miền nghiệp vụ cho phép**, cũng không đồng nghĩa user được cấp quyền thực hiện thao tác tương ứng.

## 2. JSON number là một dạng token trong ngữ pháp

JSON mô tả một `number` với một phần integer, optional fractional part và optional exponent. Dạng khái niệm:

~~~text
number = [ "-" ] int [ frac ] [ exp ]
int    = "0" | (digit1to9 *digit)
frac   = "." 1*digit
exp    = ("e" | "E") ["+" | "-"] 1*digit
~~~

Ví dụ:

| Numeric token | JSON lexical syntax | Ghi chú |
|---|---|---|
| `0` | Hợp lệ | Số 0 |
| `-0` | Hợp lệ | Có dấu âm ở dạng text; hậu quả runtime tùy parser |
| `17` | Hợp lệ | Số nguyên |
| `-17` | Hợp lệ | Số âm |
| `0.125` | Hợp lệ | Thập phân |
| `2e3` | Hợp lệ | Dạng exponent, giá trị toán học 2000 |
| `1E-6` | Hợp lệ | Exponent âm |
| `1e400` | Hợp lệ về cú pháp | Có thể vượt floating-point range runtime |
| `01` | Không hợp lệ | Leading zero |
| `+1` | Không hợp lệ | Dấu `+` đầu token không thuộc JSON number grammar |
| `.5` | Không hợp lệ | Thiếu phần nguyên trước dấu chấm |
| `1.` | Không hợp lệ | Thiếu chữ số sau dấu chấm |
| `1e` | Không hợp lệ | Exponent thiếu chữ số |
| `NaN` | Không hợp lệ | Không phải literal JSON number |
| `Infinity` | Không hợp lệ | Không thuộc JSON |
| `0x10` | Không hợp lệ | JSON không dùng hexadecimal literal |

**Phân biệt định dạng trước parse và giá trị sau parse:** `1`, `1.0`, `1e0` có cùng giá trị toán học nhưng biểu diễn text khác nhau. Sau khi parser đã tạo một kiểu số, dạng text ban đầu có thể **không được giữ lại**.

## 3. JSON không có kiểu `BigInt`, `Decimal` hay `int64` trong cú pháp gốc

JSON chuẩn có một **number syntax**, nhưng không bắt mọi implementation phải dùng cùng kiểu số máy. Các runtimes có thể chọn:

- IEEE-754 binary64 floating point;
- signed/unsigned integers trong giới hạn máy;
- arbitrary-precision integers;
- decimal/big-decimal với precision do thư viện quản lý;
- một raw numeric token được giữ dạng text rồi parse theo schema.

Ví dụ:

~~~json
{
  "count": 12,
  "unitPrice": 19.99,
  "referenceId": 9007199254740993
}
~~~

Ở một số runtimes, `referenceId` có thể bị làm tròn **trước** khi validation business chạy. `unitPrice` có thể không biểu diễn chính xác bằng nhị phân. `count` có thể ổn nếu schema chỉ cho một khoảng nhỏ.

**Hợp đồng API phải định nghĩa hơn một chữ `number`:** miền giá trị, đơn vị, precision, scale, nguyên hay thập phân, có âm/0 hay không, rounding rule và cách truyền/serialize. Không nên coi khả năng parse được của một thư viện là đặc tả nghiệp vụ.

## 4. JavaScript Number và ranh giới số nguyên an toàn

JavaScript `Number` là IEEE-754 binary64. Với số nguyên, miền bảo đảm biểu diễn và so sánh chính xác mọi số nguyên liên tiếp là:

~~~text
Number.MIN_SAFE_INTEGER = -9007199254740991
Number.MAX_SAFE_INTEGER =  9007199254740991
                     = ±(2^53 - 1)
~~~

Ví dụ minh họa trong Node.js/browser:

~~~javascript
console.log(Number.MAX_SAFE_INTEGER);           // 9007199254740991
console.log(Number.isSafeInteger(42));           // true
console.log(Number.isSafeInteger(9007199254740992)); // false

const parsed = JSON.parse('{"id":9007199254740993}');
console.log(parsed.id);                         // có thể là 9007199254740992
console.log(Number.isSafeInteger(parsed.id));    // false
~~~

`9007199254740993` không phải “JSON sai cú pháp”. Vấn đề là **JavaScript JSON.parse tạo Number và precision đã mất**. Một khi parser làm tròn, không thể khôi phục con số gốc chỉ bằng `Number.isSafeInteger(parsed.id)`.

### Nguy cơ với ID và authorization

Một ID lớn nhận dạng object A nhưng bị làm tròn thành ID của object B có thể tạo sai lệch khi tra cứu, ghi audit, ký/checksum hoặc so sánh quyền. Thậm chí nếu backend từ chối giá trị không safe sau parse, **phải tránh truyền numeric IDs lớn như JSON numbers ngay từ đầu**.

Thiết kế tốt hơn:

~~~json
{
  "invoiceId": "9007199254740993"
}
~~~

Client/Server coi `invoiceId` là **opaque string**, kiểm định dạng, chiều dài và quyền. Nếu ID cần phép toán integer64, có thể dùng thư viện BigInt/BigInteger ở tầng service sau khi kiểm string decimal — nhưng không đưa nó qua JSON Number với giả định mọi bên đều giữ chính xác.

## 5. Decimal không đồng nghĩa chính xác nếu dùng binary float

Nhiều số thập phân như `0.1` và `0.2` không biểu diễn chính xác bằng binary64. Trong JavaScript:

~~~javascript
console.log(0.1 + 0.2 === 0.3); // false
console.log(0.1 + 0.2);         // thường hiển thị 0.30000000000000004
~~~

Đây là **sai số biểu diễn floating point**, không phải injection và cũng không phải lỗi JSON parser về mặt cú pháp. Nhưng khi dùng số cho thanh toán, quota, lãi suất hoặc giá, rounding sai có thể dẫn đến sai số nghiệp vụ hoặc tranh chấp.

### Hai mô hình thường dùng

1. **Đơn vị nhỏ nhất ở dạng integer có giới hạn**: ví dụ số xu, millicents hoặc số units rời rạc; kiểm miền integer an toàn của mỗi runtime. Cần xác định currency/exponent và giới hạn tổng phép toán.
2. **Chuỗi decimal + thư viện decimal chính xác**: API nhận `"19.99"`, validate precision/scale/miền giá trị rồi chuyển sang kiểu Decimal ở service/DB.

Ví dụ hợp đồng cho một giá trị tiền:

~~~json
{
  "amount": "19.99",
  "currency": "USD"
}
~~~

Một JSON string không còn là numeric token, nhưng **đó là lựa chọn schema có chủ đích** để tránh parser làm tròn số trước khi validate. Không có nghĩa mọi string bất kỳ đều được chấp nhận: phải ràng buộc regex lexical format, số chữ số, tối đa decimal places, range, currency và authorization.

## 6. Các dạng số dễ tạo nhầm lẫn: `-0`, exponent, underflow và overflow

| Đầu vào | Có thể xảy ra sau parse | Rủi ro |
|---|---|---|
| `-0` | Một số runtime phân biệt âm zero; nơi khác không giữ dấu | Logic so sánh/serialize khác kỳ vọng |
| `-0.0` | IEEE-754 negative zero | Hành vi đặc biệt khi chia hoặc stringify |
| `1e400` | Runtime binary64 có thể tạo `Infinity` | Giá trị không hữu hạn vào business logic |
| `-1e400` | Có thể thành `-Infinity` | Range calculation, downstream serialization |
| `1e-9999` | Có thể underflow thành `0` | Input dương cực nhỏ bị hiểu thành zero |
| `9.999999999999999e17` | Có thể mất chữ số thấp | Precision loss |
| `999999999999999999999` | Parse thành float hoặc big integer tùy runtime | Mismatch giữa services |

Một ví dụ JavaScript:

~~~javascript
const tooLarge = JSON.parse("1e400");
console.log(tooLarge === Infinity); // true ở JS Number
console.log(Number.isFinite(tooLarge)); // false

console.log(JSON.stringify({ value: Infinity })); // {"value":null}
console.log(JSON.stringify({ value: NaN }));      // {"value":null}
~~~

Với JavaScript, `NaN` và `Infinity` **không phải tokens JSON hợp lệ**, nhưng **có thể xuất hiện bên trong runtime** do parse overflow hoặc phép tính. Khi stringify trong object, các giá trị không hữu hạn trở thành `null` theo semantics của JSON.stringify; đây có thể là sự biến đổi dữ liệu nguy hiểm nếu ứng dụng coi `null` là một trạng thái nghiệp vụ khác.

**Không được nhận `Number.isInteger(value)` là đủ**: `Number.isInteger(9007199254740992)` có thể là `true` mặc dù không còn safe integer. Cần `Number.isSafeInteger` khi hợp đồng là integer nhỏ/được biểu diễn chính xác.

## 7. JSON number length khác value range và khác precision

Một validation policy thường cần nhiều ngưỡng độc lập:

| Giới hạn | Ví dụ | Mục tiêu |
|---|---|---|
| **Raw numeric token bytes** | Tối đa 32 hoặc 64 ký tự ASCII | Giảm parser/CPU/memory cost |
| **Significant digits** | Không quá 18 chữ số | Tránh integer/decimal precision quá lớn |
| **Fraction digits/scale** | 2 decimal places cho một currency cụ thể | Đúng precision nghiệp vụ |
| **Exponent magnitude** | Không cho scientific notation hoặc giới hạn \|exp\| | Tránh overflow/underflow và xử lý quá lớn |
| **Min/max value** | `1 <= pageSize <= 100` | Chặn business abuse |
| **Finite only** | Không nhận `NaN`/`Infinity` sau parse | Ngăn invalid arithmetic/serialization |
| **Integer only** | `Number.isSafeInteger` | Không nhận 1.5 / int không safe |
| **Total request bytes** | 8 KiB cho endpoint tương ứng | Chặn nhiều tokens nhỏ cộng dồn |
| **Array/object element count** | Tối đa N items/batch | Chặn fan-out |
| **Work budget** | Tối đa N rows/queries/jobs | Chặn quá tải downstream |

Các ngưỡng ở bảng là **ví dụ** chứ không phải chuẩn chung. Một API ngân hàng, báo cáo, IoT hay khoa học sẽ có các miền/độ chính xác khác nhau.

### Vì sao chỉ kiểm `min`/`max` sau parse chưa đủ?

Nếu numeric token rất dài hoặc exponent khổng lồ, parser đã phải xử lý nó **trước** khi application validate. Nếu parser làm tròn giá trị tới `0` hoặc `Infinity`, validation chỉ thấy kết quả bị biến đổi chứ không thấy biểu diễn gốc. Do đó cần kết hợp **giới hạn HTTP body / parser numeric token** và **schema nghiệp vụ trên giá trị đúng**.

## 8. Độ dài numeric token có thể là vấn đề denial-of-service

Một request có thể chứa một numeric token gồm rất nhiều chữ số:

~~~text
{"value": [một dãy chữ số rất dài]}
~~~

Mục đích của ví dụ là phân tích **chi phí parser**, không cung cấp payload làm nghẽn hệ thống. Nếu parser tạo arbitrary-precision integer hoặc decimal, chi phí chuyển đổi/nhân/chia/serialize có thể tăng theo độ dài. Nếu parser chỉ tạo binary64, vẫn có chi phí đọc token, kiểm cú pháp và xử lý body.

### Biện pháp theo thứ tự

1. **Giới hạn HTTP body bytes trước khi parse**: là lớp thô giúp ngăn request khổng lồ.
2. Khi framework/parser hỗ trợ, **giới hạn numeric token length** hoặc các **stream parser constraints**.
3. Validate schema và numeric values trước khi gọi DB, calculation, report generation hoặc queue.
4. Không cho phép hàng chục nghìn số nhỏ trong một array chỉ vì từng token nằm dưới max.
5. Giới hạn concurrency, rate, total work và memory ở worker.

Không viết một regex dài trên raw request text và gọi đó là JSON parser: dấu `1e400` có thể xuất hiện **bên trong một JSON string** hoặc trong escaping/whitespace. Nếu cần ràng buộc lexical number thật, dùng một **parser hỗ trợ token-level limits** hoặc nhận decimal dưới dạng string có schema, không tự dò bằng regex trên toàn body.

## 9. Một số hợp lệ về cú pháp chưa chắc hợp lệ về miền nghiệp vụ

Ví dụ API phân trang, đặt hàng và điều chỉnh hạn mức:

~~~json
{
  "pageSize": 25,
  "quantity": 2,
  "retryAfterSeconds": 10
}
~~~

Các quy tắc phù hợp có thể là:

- `pageSize`: **integer, 1–100**, không cho 0 hoặc số âm.
- `quantity`: **integer, 1–999** và không vượt inventory.
- `retryAfterSeconds`: **integer, 0–300** hoặc do server tự quyết định.
- `year`: dải năm phục vụ nghiệp vụ, không tùy ý 1e9.
- `latitude`: hữu hạn, -90 đến 90; `longitude`: hữu hạn, -180 đến 180.
- `percentage`: miền theo contract, ví dụ 0–100, precision nếu cần.
- `money`: tránh binary float nếu cần decimal chính xác; dùng schema decimal string hoặc integer minor units.
- `resourceId`: thường nên là **string ID**, không phải số cần tính toán.

Một JSON numeric token như `0` hợp lệ cú pháp nhưng không phù hợp `quantity` tối thiểu 1. Ngược lại, `0` có thể hợp lệ cho `retryAfterSeconds`. **Không dùng một validator “số dương chung” cho mọi business fields**.

### Rule phải gắn với thao tác thực tế

Nếu `pageSize=100` hợp lệ, backend vẫn phải query có `LIMIT 100` (hoặc API tương ứng) **ngay ở data access**, không tải một triệu rows rồi cắt array sau đó. Nếu `quantity=999` hợp lệ về schema nhưng tồn kho chỉ 50, transaction phải kiểm inventory/capability tại thời điểm ghi.

## 10. JavaScript: kiểm số nguyên nhỏ bằng kiểu và miền chặt chẽ

Một hàm dùng cho `pageSize`:

~~~javascript
function requirePageSize(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 100) {
    throw new TypeError("pageSize must be an integer from 1 to 100");
  }
  return raw;
}

console.log(requirePageSize(20)); // 20
~~~

Hàm này từ chối:

- `"20"`: JSON **string**, không phải number theo contract.
- `null`, `true`, arrays, objects.
- `1.5`, `0`, `-1`, `101`.
- `Infinity`, `NaN`, các giá trị integer không safe.

Đây là một **validation cho giá trị sau parse**. Nó **không** phân biệt text `20`, `20.0` hay `2e1` nếu parser đều tạo cùng `Number(20)`. Nếu product thực sự yêu cầu **cấm scientific notation ở lexical layer**, dùng decimal string có grammar riêng hoặc parser hỗ trợ raw number tokens.

### Không viết `parseInt` để “sanitization”

~~~javascript
// SAI: parseInt chấp nhận prefix và có thể bỏ qua phần không mong muốn.
const pageSize = parseInt(raw, 10);

console.log(parseInt("20garbage", 10)); // 20
console.log(parseInt("1e2", 10));       // 1
console.log(Number(""));               // 0
console.log(Number(true));             // 1
~~~

Nếu schema yêu cầu JSON number, **đừng ép string/object/bool thành number để qua kiểm tra**. Nếu client được phép gửi numeric string, thiết kế một parser string có kiểm tra toàn bộ biểu diễn trước chuyển đổi.

## 11. Node.js/Express: phân trang đúng với JSON input

Ví dụ endpoint nhận JSON body và lấy danh sách reports:

~~~javascript
import express from "express";

const app = express();

app.use(express.json({
  limit: "8kb",
  strict: true
}));

app.post("/api/reports/search", async (req, res, next) => {
  let pageSize;
  try {
    // Hợp đồng: không thiếu pageSize; phải là number.
    pageSize = requirePageSize(req.body?.pageSize);
  } catch {
    return res.status(400).json({
      error: "INVALID_PAGE_SIZE"
    });
  }

  try {
    // Context authentication/authorization do middleware xác thực.
    const reports = await listVisibleReports({
      principal: req.auth,
      limit: pageSize
    });
    return res.json({ reports });
  } catch (error) {
    return next(error);
  }
});
~~~

`listVisibleReports` là service giả định, phải thực sự **scope theo principal/tenant** và áp dụng `LIMIT`/pagination trong database query. `req.auth` phải đến từ authentication middleware, không lấy `tenantId` từ JSON.

### Giới hạn của `express.json`

`limit: "8kb"` áp dụng cho **HTTP request body**; không chứng minh từng numeric token có tối đa 32 ký tự hoặc parser sẽ giữ precision khi đọc số lớn. Mặc định `JSON.parse`/Node number representation có thể làm tròn integer lớn **trước** khi `requirePageSize` chạy.

Với `pageSize` chỉ 1–100, validator loại các giá trị quá lớn. Với các field cần chính xác như `invoiceId` hoặc `amount`, đừng dựa vào việc parse qua binary64 rồi mới mong khôi phục text ban đầu.

## 12. Decimal amount: dùng chuỗi có format chặt và BigInt minor units

Giả sử API thanh toán chỉ hỗ trợ một currency có **2 chữ số thập phân** và amount không âm, lớn hơn 0. Chọn contract:

~~~json
{
  "amount": "1234.50",
  "currency": "USD"
}
~~~

Điều kiện minh họa:

1. `amount` phải là string, không chấp nhận JSON number.
2. Chỉ digit ASCII `0–9` và optional dấu chấm, tối đa 2 chữ số sau dấu chấm.
3. Không có dấu `+`, `-`, exponent, dấu phẩy hoặc whitespace.
4. Không leading zeros trừ số `0`.
5. Tối đa 7 chữ số phần nguyên, tối đa 100.000.000 minor units theo business policy của ví dụ.
6. Phải lớn hơn zero.
7. Không dựa vào binary64 để chuyển giá sang cents.

~~~javascript
// Chỉ là policy ví dụ cho currency 2 decimal places.
const MONEY_LITERAL =
  /^(0|[1-9][0-9]{0,6})(?:\.([0-9]{1,2}))?$/;

function parseAmountToMinorUnits(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 10) {
    throw new TypeError("Invalid amount type or length");
  }

  const match = MONEY_LITERAL.exec(raw);
  if (!match) {
    throw new TypeError("Invalid money decimal format");
  }

  const integerPart = BigInt(match[1]);
  const fractionalPart = BigInt(
    (match[2] ?? "").padEnd(2, "0")
  );
  const cents = integerPart * 100n + fractionalPart;

  if (cents < 1n || cents > 100_000_000n) {
    throw new RangeError("Amount outside approved range");
  }
  return cents;
}

console.log(parseAmountToMinorUnits("1234.50")); // 123450n
console.log(parseAmountToMinorUnits("0.01"));    // 1n
~~~

**Lưu ý:** `"1000000.00"` bằng đúng maximum và được chấp nhận; `"1000000.01"` có format hợp lệ nhưng vượt max minor units nên bị từ chối. Giới hạn chữ số khiến `BigInt` chỉ được tạo sau khi parser đã kiểm kích thước và grammar. Nếu phải hỗ trợ nhiều currencies, xác định **scale, min/max và rounding policy riêng**; không giả định mọi currency có hai decimal places.

### Truyền kết quả qua JSON

~~~javascript
const amountMinor = parseAmountToMinorUnits("1234.50");

// JSON không tự có BigInt literal.
// JSON.stringify({ amountMinor }) sẽ ném TypeError trong JS chuẩn.

const response = JSON.stringify({
  amountMinor: amountMinor.toString()
});
console.log(response); // {"amountMinor":"123450"}
~~~

Không để một service tự serialize BigInt thành JSON number nếu client là JavaScript và cần giữ toàn bộ độ chính xác. Hợp đồng về **chuỗi decimal** cần được ghi rõ ở API docs và nhất quán giữa services.

## 13. Số lượng và phép toán: kiểm cả phép nhân trước khi dùng

Giả sử `quantity` và `unitPriceMinor` đã được validate:

~~~javascript
function parseQuantity(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 999) {
    throw new TypeError("Invalid quantity");
  }
  return raw;
}

function calculateTotalMinorUnits(rawQuantity, unitPriceMinor) {
  const quantity = parseQuantity(rawQuantity);
  if (typeof unitPriceMinor !== "bigint" ||
      unitPriceMinor < 0n) {
    throw new TypeError("Invalid unit price");
  }

  const total = BigInt(quantity) * unitPriceMinor;
  const MAX_ORDER_MINOR = 100_000_000n;
  if (total > MAX_ORDER_MINOR) {
    throw new RangeError("Order total exceeds business limit");
  }
  return total;
}
~~~

Nếu dùng các kiểu integer cố định như Java `long` hoặc Go `int64`, **kiểm overflow trước hoặc dùng checked arithmetic**. Với JavaScript BigInt, phép nhân không mất precision theo fixed-width integer overflow, nhưng giá trị có thể tăng rất lớn, nên vẫn cần giới hạn operands và tổng.

### Validation không thay transaction

Một request có `quantity: 2` đúng schema không chứng minh user có đủ số dư hoặc inventory. Số lượng, giá, discount và currency phải được **kiểm trong transaction/dịch vụ được ủy quyền**, đặc biệt khi client có thể sửa giá hoặc gửi lại request. Không lấy `totalPrice` client tính sẵn làm sự thật nếu backend phải tự tính.

## 14. Decimal string khác raw numeric string tùy tiện

Các biểu diễn sau không nên tự động được chấp nhận cho một trường tiền:

~~~text
"01.20"
"1.200"
"1e3"
"+12.00"
"-0.00"
" 1.50 "
"1,50"
"Infinity"
"NaN"
""
~~~

Một số biểu diễn có thể có nghĩa trong **những quốc gia, hệ đo hoặc ứng dụng khác**, nhưng nếu hợp đồng API quy định **ASCII decimal với dấu chấm và scale 2**, chúng phải bị từ chối hoặc đi qua một bước **chuyển đổi có hợp đồng** ở UI, trước khi gửi.

Nếu UI nhận số theo locale (ví dụ dấu phẩy thập phân), chuyển sang representation chuẩn ở **client display layer** và backend vẫn validate input đã chuẩn hóa theo API schema. Không để backend đoán locale từ một string vừa có dấu chấm vừa có dấu phẩy.

### Giới hạn digits trước khi gọi numeric library

Điểm quan trọng là không gọi `BigInt(raw)`, `Decimal(raw)` hoặc `BigDecimal(raw)` với một string cực dài rồi **sau đó** mới kiểm length. Phải giới hạn chiều dài và grammar **trước** khi cấp tài nguyên cho numeric parser.

## 15. Numeric field dùng làm index, offset hoặc array size

Một API có thể nhận:

~~~json
{
  "offset": 100,
  "limit": 20
}
~~~

Nếu `offset` hoặc `limit` không bị giới hạn, hệ thống có thể quét/sắp xếp nhiều records rồi bỏ đi, tạo mảng hoặc buffer quá lớn, gọi chương trình ngoài với quá nhiều threads/pages hoặc yêu cầu nhiều background jobs hơn quota.

### Kiểm cả hai fields và tổng

~~~javascript
function parseWindow(rawOffset, rawLimit) {
  if (typeof rawOffset !== "number" ||
      !Number.isSafeInteger(rawOffset) ||
      rawOffset < 0 ||
      rawOffset > 10_000) {
    throw new TypeError("Invalid offset");
  }
  if (typeof rawLimit !== "number" ||
      !Number.isSafeInteger(rawLimit) ||
      rawLimit < 1 ||
      rawLimit > 100) {
    throw new TypeError("Invalid limit");
  }
  if (rawOffset + rawLimit > 10_100) {
    throw new RangeError("Window too large");
  }
  return { offset: rawOffset, limit: rawLimit };
}
~~~

Với cả hai operands đều có maximum nhỏ, phép cộng vẫn nằm trong `Number` safe range. Nếu domain có integers lớn, phải kiểm overflow/precision theo kiểu runtime. Với database lớn, **cursor-based pagination** thường tránh một số chi phí của offset rất lớn, nhưng cursor vẫn cần xác thực, độ dài và quyền scope.

## 16. JSON Schema: `minimum`, `maximum`, `multipleOf` và `integer`

JSON Schema có các keywords mô tả numeric constraints:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "discountRate": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "multipleOf": 0.01
    }
  },
  "required": ["pageSize"],
  "additionalProperties": false
}
~~~

Theo ngữ nghĩa JSON Schema, một instance như `1.0` hoặc `1e0` có **giá trị toán học nguyên** và có thể đáp ứng `type: "integer"` theo validator phù hợp spec, dù token có dấu chấm hoặc exponent. Một số implementation/runtime có khác biệt do biểu diễn số và thư viện.

### Điều cần chú ý với `multipleOf`

Với **binary floating point**, kiểm `multipleOf: 0.01` có thể gặp vấn đề rounding trong một vài thư viện nếu implementation dùng phép chia floating-point và so sánh thiếu tolerance. Với tiền có yêu cầu chính xác cao, **decimal string + decimal/arbitrary-precision library** hoặc integer minor units thường dễ chứng minh hơn.

**JSON Schema validator không tự giới hạn raw numeric token trước parse JSON.** Nếu parser đã mất integer precision, validator nhận được giá trị đã thay đổi. Hãy kiểm cấu hình validator thực tế: type coercion, defaulting, removeAdditional, mode strict, custom formats và version; không đánh đồng schema declaration với enforcement.

## 17. Kiểm `NaN`, `Infinity` và numeric coercion ở JavaScript

Một số cách kiểm có hành vi bất ngờ:

~~~javascript
console.log(typeof NaN);                  // "number"
console.log(Number.isInteger(Infinity));  // false
console.log(Number.isSafeInteger(NaN));   // false
console.log(isNaN("not-a-number"));       // true do coercion
console.log(Number.isNaN("not-a-number"));// false
console.log(Number.isFinite("10"));       // false
~~~

Nên dùng `Number.isFinite`/`Number.isSafeInteger` sau kiểm `typeof raw === "number"`, không dùng global `isFinite`/`isNaN` cho dữ liệu kiểu bất kỳ nếu contract yêu cầu strict type.

~~~javascript
function requireFinitePercentage(raw) {
  if (typeof raw !== "number" ||
      !Number.isFinite(raw) ||
      raw < 0 ||
      raw > 100) {
    throw new TypeError("Percentage outside contract");
  }
  return raw;
}
~~~

Với field yêu cầu không có negative zero, thêm điều kiện `Object.is(raw, -0)` để **từ chối đúng giá trị -0**. Nhưng không áp đặt tùy ý: đối với nhiều phép đo, `-0` có thể có nghĩa; với business fields thông thường `0` và `-0` có thể được xử lý như nhau theo contract.

## 18. `parseFloat`, `Number` và toán tử `+` không phải schema validator

Một số conversion routines:

~~~javascript
parseFloat("12.5garbage"); // 12.5, bỏ qua hậu tố
Number("  ");             // 0
Number(null);             // 0
Number(true);             // 1
"4" + 1;                 // "41"
4 + 1;                   // 5
~~~

Hàm chuyển đổi số có thể hữu ích trong **code nội bộ** khi input format đã được xác minh. Nhưng không dùng trực tiếp trên dữ liệu JSON chưa kiểm kiểu chỉ để “được một số”.

### Nguyên tắc kiểm JSON body

1. Kiểm `typeof` hoặc schema type **trước**.
2. Kiểm finite và integer/precision/range theo field.
3. Nếu field được thiết kế là string decimal, **kiểm full string grammar** rồi parse bằng thư viện phù hợp.
4. Không coi `null`, `false`, `""` hay `"10x"` là số hợp lệ chỉ vì conversion tạo được một con số.
5. Giữ semantics nhất quán giữa frontend, API, DB, worker và response serialization.

## 19. Cảnh giác với số dưới dạng JSON object/array và type coercion

Không nên dùng:

~~~javascript
// SAI: có thể biến string, boolean, null thành Number.
const quantity = Number(req.body.quantity);
if (quantity > 0) {
  // xử lý...
}
~~~

Một số công cụ schema validation hỗ trợ **coercion mode** để biến `"20"` thành `20`, hoặc điền default nếu thiếu field. Đây có thể là tính năng hữu ích cho UI forms, nhưng nếu API contract dùng JSON types nghiêm ngặt thì phải **tắt hoặc cấu hình thật rõ**. Đặc biệt không được:

- Xem JSON array `[20]` như số 20 chỉ vì một hàm chuyển đổi của runtime.
- Xem boolean `true` như số 1.
- Biến `null` thành số 0.
- Chuyển `"1e400"` thành `Infinity` rồi xử lý như một số thông thường.
- Chấp nhận object có field `value` tùy ý rồi cho thư viện toán học hoặc database tự cast.

### Một trường hợp giao tiếp giữa services

Service A viết JavaScript, Service B viết Python. A chuyển `9007199254740993` thành Number không chính xác; B có arbitrary-precision `int` nhưng **chỉ nhận được con số đã bị A làm tròn**. Kiểu đích mạnh hơn **không sửa được** lỗi precision ở nguồn. Hợp đồng dùng decimal string hoặc integer minor units qua định dạng bảo toàn chính xác phải được thống nhất từ đầu.

## 20. Python: `json.loads`, arbitrary-precision integer và float overflow

Python 3 có kiểu `int` hỗ trợ giá trị rất lớn (trong giới hạn tài nguyên và các ràng buộc implementation), còn `float` thường dựa trên binary64.

~~~python
import json
import math

large = json.loads("9007199254740993")
assert isinstance(large, int)
assert large == 9007199254740993

large_float = json.loads("1e400")
assert isinstance(large_float, float)
assert math.isinf(large_float)
~~~

**Khác biệt quan trọng với JavaScript:** Python có thể giữ chính xác số nguyên lớn trong `int`, nhưng `1e400` được parse thành `float` không hữu hạn theo implementation phổ biến. Ngoài ra, Python `json` mặc định **cho phép các non-standard constants** `NaN`, `Infinity`, `-Infinity` dù chúng không thuộc JSON grammar chuẩn.

~~~python
assert math.isnan(json.loads("NaN"))   # Mặc định Python json chấp nhận.
assert math.isinf(json.loads("Infinity"))

print(json.dumps({"value": math.inf}))
# Mặc định có thể sinh {"value": Infinity}, không chuẩn JSON.
~~~

Để serialize JSON đúng chuẩn hơn:

~~~python
json.dumps({"value": math.inf}, allow_nan=False)
# Raise ValueError, thay vì phát ra token Infinity.
~~~

**Không đánh đồng “Python parse được” với “JSON hợp lệ theo RFC”.** Với một API nghiêm ngặt, cần loại non-standard constants và kiểm số hữu hạn sau parsing.

## 21. Python: `parse_int`, `parse_float` và `parse_constant` để kiểm token

Python `json.loads` cho phép callback nhận **chuỗi numeric token trước khi tạo số**:

~~~python
import json
import re
from decimal import Decimal

MAX_NUM_TOKEN_CHARS = 32
MAX_INT_DIGITS = 18
MAX_EXPONENT_ABS = 18

INT_TOKEN = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")
EXP_SUFFIX = re.compile(r"[eE]([+-]?)([0-9]+)\Z")


def checked_integer_token(source: str) -> int:
    if len(source) > MAX_NUM_TOKEN_CHARS:
        raise ValueError("Numeric token too long")
    if not INT_TOKEN.fullmatch(source):
        raise ValueError("Invalid integer token")
    digits = source.lstrip("-")
    if len(digits) > MAX_INT_DIGITS:
        raise ValueError("Too many integer digits")
    return int(source)


def checked_decimal_token(source: str) -> Decimal:
    if len(source) > MAX_NUM_TOKEN_CHARS:
        raise ValueError("Numeric token too long")
    suffix = EXP_SUFFIX.search(source)
    if suffix:
        exp_digits = suffix.group(2)
        # Chặn exponent trước khi chuyển sang số nguyên.
        if len(exp_digits) > 2:
            raise ValueError("Exponent outside policy")
        exponent = int(exp_digits)
        if suffix.group(1) == "-":
            exponent = -exponent
        if abs(exponent) > MAX_EXPONENT_ABS:
            raise ValueError("Exponent outside policy")
    # json parser đã xác nhận lexical JSON number trước hook này.
    return Decimal(source)


def reject_non_json_constant(source: str):
    raise ValueError("Non-standard numeric constant: rejected")


def strict_json_loads(raw_text: str):
    if not isinstance(raw_text, str):
        raise TypeError("JSON text must be a string")
    if len(raw_text.encode("utf-8")) > 8192:
        raise ValueError("JSON body too large")
    return json.loads(
        raw_text,
        parse_int=checked_integer_token,
        parse_float=checked_decimal_token,
        parse_constant=reject_non_json_constant,
    )
~~~

Hàm trên là một **cấu hình parser minh họa**, chưa là toàn bộ giới hạn API: giới hạn body bytes, nesting depth, object member count, array count, concurrent requests và business ranges vẫn cần thêm ở ingress/schema. Nếu dữ liệu nhập thẳng từ HTTP bytes, cần giới hạn **raw bytes trước khi decode UTF-8** để tránh tốn bộ nhớ giải mã một body quá lớn.

### Hành vi các hooks

- `parse_int` nhận token thuộc dạng integer của JSON parser.
- `parse_float` nhận token có fractional part hoặc exponent.
- `parse_constant` được gọi cho `NaN`, `Infinity`, `-Infinity` trong implementation Python JSON; callback từ chối chúng.
- `Decimal(source)` giữ giá trị thập phân theo base 10 mà không tự làm tròn sang float.

Trong Python một số phiên bản có **giới hạn chữ số khi chuyển `int`** ở cấu hình mặc định; không nên dựa duy nhất vào limit runtime đó. `MAX_INT_DIGITS` và body-size policy là hợp đồng ứng dụng có thể kiểm thử và triển khai nhất quán.

### Chống exponent abuse tiếp theo

Giới hạn exponent ở mức parser không tự giới hạn tổng chi phí **mọi phép tính Decimal**. Nếu sau đó code thực hiện `quantize`, `10 ** exponent` hoặc xuất ra hàng triệu chữ số, phải kiểm **precision/scale, range và operation budget** trước. Một `Decimal` hợp lệ không phải giấy phép tính toán không giới hạn.

## 22. Python: phân biệt bool với int và không dùng `float` cho tiền

Trong Python, `bool` là subclass của `int`:

~~~python
assert isinstance(True, int) is True
assert isinstance(True, bool) is True
~~~

Do đó:

~~~python
def parse_page_size(raw):
    # type(...) is int từ chối True/False.
    if type(raw) is not int or not 1 <= raw <= 100:
        raise ValueError("page_size must be an integer from 1 to 100")
    return raw
~~~

Nếu hợp đồng thực sự cho phép `Decimal("20")` sau khi dùng `parse_float=Decimal`, phải định nghĩa logic riêng (ví dụ decimal integral value) thay vì âm thầm cast `int(raw)` rồi mất phần thập phân. Với `strict_json_loads` ở mục 21, token `20.0` tạo `Decimal` chứ không phải `int`, vì vậy hàm trên chủ ý **chỉ nhận integer token** theo representation trong Python.

### Decimal string cho amount

~~~python
import re
from decimal import Decimal

AMOUNT_LITERAL = re.compile(
    r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,2})?\Z"
)


def parse_amount(raw: str) -> Decimal:
    if not isinstance(raw, str) or len(raw) > 10:
        raise ValueError("Invalid amount type or size")
    if not AMOUNT_LITERAL.fullmatch(raw):
        raise ValueError("Invalid amount format")

    amount = Decimal(raw)
    if amount <= Decimal("0") or amount > Decimal("1000000.00"):
        raise ValueError("Amount outside approved range")
    return amount
~~~

`Decimal("0.1")` lưu decimal representation chính xác; `Decimal(0.1)` tạo decimal từ **binary floating-point value vốn đã sai khác**, vì thế với dữ liệu tiền nên nhận **string** và khởi tạo `Decimal` trực tiếp từ string đã validate. Ngưỡng của ví dụ tương ứng 1.000.000 đơn vị tiền, nhưng phải điều chỉnh theo nghiệp vụ/currency.

## 23. Go: `encoding/json` với float64, int64 và `UseNumber`

Trong Go, khi unmarshal JSON vào `interface{}`/map có values không định kiểu và không dùng `UseNumber`, JSON numeric values thường thành `float64`. Điều này có cùng rủi ro precision với JavaScript khi số nguyên lớn.

~~~go
package main

import (
    "encoding/json"
    "fmt"
)

func demonstrateNumber() error {
    var data map[string]any
    if err := json.Unmarshal(
        []byte(`{"id":9007199254740993}`),
        &data,
    ); err != nil {
        return err
    }

    value := data["id"]
    fmt.Printf("%T\n", value) // float64
    return nil
}
~~~

Ngược lại, nếu biết schema có trường integer trong miền `int64`, decode thẳng vào **typed struct** thay vì map tùy ý. Nếu cần giữ raw numeric representation hoặc chọn big integer/decimal về sau, dùng `Decoder.UseNumber()` để nhận `json.Number`.

### Một ví dụ `UseNumber`

~~~go
import (
    "encoding/json"
    "strings"
)

func parseUntypedWithoutFloatLoss() error {
    decoder := json.NewDecoder(strings.NewReader(
        `{"id":9007199254740993}`,
    ))
    decoder.UseNumber()

    var data map[string]any
    if err := decoder.Decode(&data); err != nil {
        return err
    }

    rawNumber := data["id"].(json.Number)
    _ = rawNumber.String() // "9007199254740993"
    // Sau đó mới parse theo contract, ví dụ big.Int và range.
    return nil
}
~~~

`json.Number` giữ **chuỗi số trong JSON token** ở đường decode này; không có nghĩa nó đã được kiểm quyền, giới hạn length, range hoặc precision. Đừng gọi `Float64()` nếu mục tiêu là giữ integer ID lớn chính xác. Với ID trong API mới, **string type** thường đơn giản và dễ liên thông hơn.

## 24. Go: body-size limit, typed struct và exact range

Ví dụ Go HTTP handler chỉ nhận JSON object có `pageSize` là number integer:

~~~go
package main

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type PageRequest struct {
    PageSize int64 `json:"pageSize"`
}

func decodePageRequest(r *http.Request) (PageRequest, error) {
    const maxBodyBytes = 8192
    var req PageRequest

    // Đọc max+1 byte để phát hiện body vượt giới hạn.
    raw, err := io.ReadAll(
        io.LimitReader(r.Body, maxBodyBytes+1),
    )
    if err != nil {
        return req, err
    }
    if len(raw) > maxBodyBytes {
        return req, errors.New("request body too large")
    }

    decoder := json.NewDecoder(bytes.NewReader(raw))
    decoder.DisallowUnknownFields()
    if err := decoder.Decode(&req); err != nil {
        return req, err
    }
    // Từ chối JSON thứ hai hoặc ký tự ngoài JSON document.
    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        return req, errors.New("trailing JSON content")
    }

    if req.PageSize < 1 || req.PageSize > 100 {
        return req, errors.New("pageSize outside policy")
    }
    return req, nil
}
~~~

Typed field `int64` từ chối nhiều trường hợp sai kiểu hoặc overflow khi decode. `DisallowUnknownFields` chặn fields ngoài struct. **Nó không tự chặn duplicate JSON object keys**: khi dự án cần cấm duplicate keys để tránh parser inconsistency giữa services, dùng một parser/token layer hoặc validation có khả năng phát hiện duplicates.

### Điểm cần cải thiện cho production

- Kiểm `Content-Type` và authentication trước nghiệp vụ.
- Có thể dùng `http.MaxBytesReader` ở HTTP layer để chống oversized request trước hoặc ngay khi stream; phải xử lý lỗi đúng.
- Đặt rate/concurrency limits bên cạnh body max.
- Xác định bắt buộc field presence: struct có zero value `0`, ví dụ range 1–100 đã gián tiếp từ chối missing field; với field cho phép zero cần dùng pointer hoặc custom presence validation.
- Không chỉ trả status: bảo đảm DB query thực thi `LIMIT` được kiểm quyền.

## 25. Java/Jackson: giới hạn numeric token trước khi mapping

Java có nhiều kiểu số: `int`, `long`, `double`, `BigInteger`, `BigDecimal`. Những kiểu này **không có cùng range/precision**. Một JSON parser có thể chuyển number vào các kiểu khác nhau tùy target DTO, configuration và format token.

Với Jackson versions hỗ trợ `StreamReadConstraints`, có thể đặt giới hạn **numeric token length** ở streaming parser:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;

public final class SafeJsonNumbers {
    private static final ObjectMapper MAPPER =
        new ObjectMapper(
            JsonFactory.builder()
                .streamReadConstraints(
                    StreamReadConstraints.builder()
                        .maxNumberLength(64)
                        .maxNestingDepth(32)
                        .build()
                )
                .build()
        );

    static {
        MAPPER.enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
    }

    public static int readPageSize(byte[] jsonBody)
            throws Exception {
        if (jsonBody == null || jsonBody.length > 8192) {
            throw new IllegalArgumentException("Body too large");
        }

        JsonNode root = MAPPER.readTree(jsonBody);
        if (root == null || !root.isObject() ||
                root.size() != 1) {
            throw new IllegalArgumentException("Invalid object");
        }

        JsonNode pageNode = root.get("pageSize");
        if (pageNode == null ||
                !pageNode.isIntegralNumber() ||
                !pageNode.canConvertToInt()) {
            throw new IllegalArgumentException(
                "Expected integral pageSize"
            );
        }

        int size = pageNode.intValue();
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "pageSize outside approved range"
            );
        }
        return size;
    }
}
~~~

**Phạm vi ví dụ:** các APIs này có ở những phiên bản Jackson hiện đại, nhưng version, default constraints và chi tiết coercion thay đổi. Cần đối chiếu version hiện được cài trong dự án và thử nghiệm trên parser thật. `readPageSize` minh họa **integer token** cho pagination; nếu API muốn chấp nhận giá trị toán học 1.0, phải thiết kế conversion/contract riêng thay vì tin `intValue()` sẽ tự xử lý an toàn.

### Khác biệt các lớp giới hạn

- `jsonBody.length` kiểm **body bytes** sau khi dữ liệu được nạp: HTTP ingress vẫn phải có giới hạn trước khi cấp bộ nhớ.
- `maxNumberLength` là ràng buộc của **Jackson streaming parser**, không phải business range.
- `isIntegralNumber()` từ chối các giá trị node không thuộc kiểu số nguyên của Jackson.
- `canConvertToInt()` ngăn trường hợp integer node vượt miền `int`.
- `1–100` là rule cuối cùng của nghiệp vụ.

Một hàm `get("pageSize").asInt()` không nên là nguồn xác thực kiểu số duy nhất: các convenience methods có thể cho ra default/coercion theo API, che lỗi type mismatch.

## 26. Java BigDecimal: giữ precision nhưng vẫn ràng buộc scale/range

Khi một endpoint tiền tệ nhận `amount` dưới dạng JSON string, có thể dùng `BigDecimal` sau khi kiểm **toàn bộ biểu diễn và độ dài**.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.regex.Pattern;

public final class MoneyPolicy {
    private static final Pattern AMOUNT =
        Pattern.compile(
            "(?:0|[1-9][0-9]{0,6})(?:\\.[0-9]{1,2})?"
        );
    private static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000000.00");

    private MoneyPolicy() {}

    public static BigInteger toMinorUnits(String raw) {
        if (raw == null || raw.length() == 0 ||
                raw.length() > 10 ||
                !AMOUNT.matcher(raw).matches()) {
            throw new IllegalArgumentException(
                "Invalid decimal amount"
            );
        }

        BigDecimal value = new BigDecimal(raw);
        if (value.signum() <= 0 ||
                value.compareTo(MAX_AMOUNT) > 0) {
            throw new IllegalArgumentException(
                "Amount outside policy"
            );
        }

        return value.movePointRight(2).toBigIntegerExact();
    }
}
~~~

Ví dụ `"12.5"` trở thành `1250` minor units, `"0.01"` thành `1`. Với `"1.234"`, regex từ chối trước BigDecimal vì contract chỉ cho tối đa hai decimal places. Không có rounding ngầm; khi business **cho phép rounding**, phải định nghĩa rõ rounding mode, scale và thời điểm thực hiện.

Java `BigDecimal` không đồng nghĩa một phép tính lớn bất kỳ sẽ rẻ. Cần giới hạn digits, exponent (nếu cho scientific notation), range và chi phí của aggregation/serialization.

## 27. `1e400` hợp lệ về JSON syntax, nhưng JSON interoperability có giới hạn

Đặc tả JSON cho phép các numeric tokens có exponent. Tuy vậy, các implementation không nhất thiết chấp nhận hoặc biểu diễn chính xác mọi magnitude/precision, và thực tế interoperable thường giả định một miền số đủ gần với binary64.

Khi thiết kế API:

~~~text
JSON number token
 -> parser theo runtime
 -> representation (int/float/decimal/number token)
 -> schema / business operation
~~~

Cần quyết định:

- Có cho **scientific notation** không?
- Max exponent magnitude là bao nhiêu?
- Có cho số **subnormal** hoặc giá trị cực nhỏ không?
- `-0` có được xem là 0 hay phải từ chối?
- Nếu parser tạo `Infinity` hoặc `0` do overflow/underflow, ứng dụng sẽ làm gì?
- Có cần giữ đúng **representation gốc** hay chỉ mathematical value?
- Có cần định dạng decimal fixed-scale cho money/tax?

### Ví dụ mất thông tin do underflow

~~~javascript
const nearZero = JSON.parse("1e-9999");
console.log(nearZero);            // 0 trong binary64 thông thường
console.log(nearZero > 0);        // false
~~~

Nếu một field là **lãi suất thực sự khác 0**, việc underflow thành zero có thể làm thay đổi logic. Kiểm magnitude/representation theo policy, không âm thầm coi `0` là giá trị gốc chính xác.

## 28. Duplicate keys, parser mismatch và numeric fields

JSON object có thể chứa cùng một member name nhiều lần. Ví dụ:

~~~json
{
  "pageSize": 20,
  "pageSize": 1000000
}
~~~

Trong thực tế, nhiều parser nhận input như vậy nhưng chọn **giá trị cuối**, trong khi một parser hoặc chữ ký/validation layer khác có thể chọn **giá trị đầu** hoặc xử lý khác. Tình huống parser disagreement đặc biệt nguy hiểm khi:

- Gateway/WAF validate một representation.
- Backend parser nhận representation khác.
- Một chữ ký được tính trên một bản chuẩn hóa, còn service thực thi bản khác.
- Authentication/authorization dựa trên một bản của field, nhưng job dùng bản kia.

### Chính sách khuyến nghị

1. **Từ chối duplicate JSON object keys** ở lớp nhập nếu các service có khả năng hiểu khác nhau.
2. Chỉ sau bước này mới chuyển thành DTO/typed object.
3. Không xem việc overwrite “last wins” là một cách hợp lệ để xử lý input không rõ.
4. Không tự tạo JSON bằng string concatenation (kể cả khi giá trị là số).
5. Chuẩn hóa/canonicalization cho chữ ký nếu sản phẩm ký JSON; dùng chuẩn và thư viện được chọn rõ, không tự sort keys theo cảm giác.

Việc cấm duplicate keys là **policy bổ sung**, không phải tính năng được bảo đảm tự động bởi mọi parser. Cần kiểm framework/version hoặc một parser có chế độ strict tương ứng.

## 29. Number values trong SQL/NoSQL: validation không thay parameterization

Một API có thể viết:

~~~javascript
// SAI: raw JSON text được ghép vào SQL source.
const sql = "SELECT * FROM reports LIMIT " + rawLimit;
~~~

Nếu `rawLimit` thực sự là một string chưa kiểm, dữ liệu có cơ hội tham gia **SQL grammar**. Nếu `rawLimit` đã được parse thành safe integer 1–100 và backend tạo SQL phù hợp, bề mặt syntax injection nhỏ hơn nhiều; tuy nhiên vẫn nên dùng **bind params / query builder** khi driver hỗ trợ.

~~~javascript
async function listVisibleReports(ctx, rawLimit) {
  const limit = requirePageSize(rawLimit);
  // PostgreSQL-style parameter binding.
  const result = await ctx.db.query(
    "SELECT id, title FROM reports " +
    "WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2",
    [ctx.auth.tenantId, limit]
  );
  return result.rows;
}
~~~

**Hai chính sách độc lập:** parameterization bảo vệ SQL grammar; `1–100` giảm resource abuse. Còn `tenant_id` phải được lấy từ principal đã xác thực để bảo vệ quyền, không tin client gửi raw tenant ID.

### NoSQL operators

GraphQL/REST JSON input `{"limit": {"$gt": 0}}` là **object**, không phải JSON number. Nếu backend truyền nguyên field object vào NoSQL filter/operator, có thể tạo **NoSQL operator injection**. Validator số nghiêm ngặt từ chối object, sau đó service tạo query structure từ code. Không phải mọi NoSQL client/driver dùng cùng operator syntax; áp dụng theo API thực tế.

## 30. Numeric values đưa tới OS commands hoặc config files

Một API quản trị có thể cho phép chạy một converter với `workerCount`:

~~~javascript
// SAI: raw value được nối vào command string.
exec("converter --threads " + rawWorkerCount + " input.bin");
~~~

Thiết kế đúng:

~~~javascript
import { execFile } from "node:child_process";

function requireWorkerCount(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 4) {
    throw new TypeError("Invalid worker count");
  }
  return raw;
}

function startAuthorizedConversion(rawWorkerCount, safeInputPath) {
  const count = requireWorkerCount(rawWorkerCount);
  // safeInputPath phải từ server-owned storage sau authorization.
  return execFile("/usr/local/bin/converter", [
    "--threads",
    String(count),
    "--input",
    safeInputPath
  ], {
    shell: false,
    timeout: 3000
  });
}
~~~

Đây là ví dụ **cấu trúc arguments**; binary và flags chỉ minh họa, không phải một tool/version được kiểm chứng trong môi trường cụ thể. Phải kiểm CLI grammar và OS process isolation riêng. Số nguyên hợp lệ không cho người dùng quyền chọn executable, output path hoặc số process con vô hạn.

## 31. Number limits và tính nhất quán đơn vị đo

Một field cùng tên `timeout` có thể mang nhiều đơn vị:

~~~json
{
  "timeoutSeconds": 5,
  "retryDelayMilliseconds": 500
}
~~~

Nếu backend hiểu nhầm 500 milliseconds thành 500 seconds, có thể giữ job quá lâu. Nếu database lưu milliseconds trong `int32` nhưng frontend gửi một số lớn, có thể overflow/đổi dấu khi cast.

### Quy tắc

1. Ghi **đơn vị trong tên/schema** (`timeoutMs`, `durationSeconds`, `amountMinor`).
2. Kiểm type/range **trước chuyển đơn vị**.
3. Tính toán với kiểu có đủ precision hoặc checked arithmetic.
4. Kiểm giá trị **sau khi chuyển** vẫn nằm trong miền đích.
5. Không tự suy độ lớn `1700000000000` là timestamp milliseconds hay seconds: contract phải nói rõ.
6. Với timestamps, cân nhắc dùng ISO 8601 string theo chuẩn được xác định, hoặc integer đơn vị thời gian trong miền an toàn phù hợp.

### Ví dụ overflow tại ranh giới kiểu

Một số có giá trị hợp lệ trong JSON và `long` có thể vượt miền `int32`. Nếu downstream library dùng `int`, phải reject hoặc áp dụng conversion có kiểm soát; không cast im lặng. Các test phải đi qua **tầng nhận và tầng thực thi**, không dừng ở parser.

## 32. Resource budgets: giới hạn số không thay quota tổng

Một endpoint cho phép `copies` 1–10, `itemsPerBatch` 1–100, và mỗi job tốn 5 giây. Một user có thể gửi nhiều requests hợp lệ cùng lúc:

~~~text
10 copies/request
 × 100 items/request
 × N concurrent requests
 -> tổng công việc tăng theo N
~~~

Vì vậy cần:

- Giới hạn **per-field** (`copies`, `pageSize`, `threads`).
- Giới hạn **per-request** (tổng phần tử, numeric tokens, body bytes).
- **Rate limit** theo user/API key/tenant.
- **Concurrency limit** cho DB jobs/workers.
- **Total work budget** theo tenant hoặc job.
- Quotas cho CPU, RAM, output bytes và thời gian.
- Chống race/counter overflow khi nhiều requests cùng cập nhật hạn mức.

Một giá trị nhỏ không tự an toàn nếu bị lặp hàng triệu lần. **Value limits** và **total-work limits** cần được thiết kế cùng nhau.

## 33. Vùng nguy hiểm khi dùng số để phân quyền hoặc tính hạn mức

Các trường hợp có thể gây sai logic dù không có ký tự injection:

| Trường hợp | Nguy cơ |
|---|---|
| ID lớn bị làm tròn | Truy xuất/ghi sai bản ghi, audit mismatch |
| `quantity=-1` | Trừ hoặc hoàn tiền ngoài ý định nếu logic cộng/trừ sai |
| `discountPercent=1000` | Chiết khấu vượt policy, số âm |
| `amount=0.0000001` bị làm tròn 0 | Bỏ qua giao dịch/limit không mong muốn |
| `retryCount=2147483648` cast sang int32 | Overflow/logic phân nhánh sai |
| `timeout=1e400` | Infinity/deadline bất thường |
| `pageSize=0` | Có thể đi vào default fallback, không đúng ý định |
| `limit=null` bị ép thành 0 | Thay đổi điều kiện tìm kiếm |
| `balance=-0` | Có thể khác behavior khi chia/serialize |
| `arraySize` rất lớn | Cạn bộ nhớ |

### Phòng vệ theo quyền

`accountId`, `resourceId`, `tenantId` nên là **opaque identifiers** với validation định dạng và **authorization**; không phải chỉ là các numbers trong một khoảng. Một account có ID hợp lệ nhưng không thuộc principal vẫn phải bị từ chối trước khi thao tác.

Số dùng cho quota hoặc lãi suất cần được **xác thực bởi service có thẩm quyền**, không lấy toàn bộ hạn mức hay đơn giá từ client rồi tin vì chúng nằm trong `min/max`.

## 34. Giữ hợp đồng số nhất quán giữa các services và database

Một luồng có thể đi qua:

~~~text
Browser JavaScript
 -> REST/BFF Node.js
 -> queue JSON
 -> Python worker
 -> Java billing service
 -> SQL DECIMAL / BIGINT
 -> dashboard
~~~

Nếu API dùng JSON number cho một ID 64-bit, một hop JavaScript có thể làm tròn trước khi chuyển cho worker. Nếu dùng number cho tiền, một service có thể làm tròn binary64, service khác dùng Decimal, DB lưu DECIMAL với scale riêng và UI dùng fixed decimal string. Dữ liệu có thể không còn nhất quán dù **mọi service đều parse JSON thành công**.

### Contract đề xuất

| Dữ liệu | Dạng JSON | Quy tắc |
|---|---|---|
| `pageSize` | Number | Integer, 1–100 |
| `quantity` | Number | Integer, 1–999 |
| `invoiceId` | String | Opaque ID, schema, authz |
| `amount` | String | Decimal canonical format + currency scale |
| `amountMinor` rất lớn | String | Base-10 integer, bounded digits/range |
| `timeoutMs` | Number | Safe integer, 0–specified max |
| `percentage` | Number hoặc decimal string | Quy định precision/rounding cụ thể |
| `timestamp` | ISO string hoặc bounded epoch | Rõ timezone/đơn vị, không tùy tiện cast |

Với những APIs công khai, cần mô tả **JSON type** của từng field, không chỉ ghi “integer 64-bit” rồi phát numeric literals khiến JavaScript clients mất precision.

### Database phải đồng bộ kiểu

- Dùng `DECIMAL(p, s)`/numeric type phù hợp cho tiền chính xác thay vì binary floating point khi cần.
- Nếu DB cột là signed `BIGINT`, kiểm miền giá trị ở API **trước** khi bind, không đợi DB overflow exception.
- Nếu số nhỏ theo API nhưng DB schema nhận giá trị lớn, enforce giới hạn **business** ở service, không coi DB type là policy.
- Khi migrate dữ liệu/serializer, kiểm các giá trị vượt `2^53 - 1`, negative zero, decimal scale và exponent.

## 35. JSON Schema và OpenAPI: hợp đồng tài liệu phải phù hợp runtime

Một tài liệu API có thể khai báo:

~~~yaml
pageSize:
  type: integer
  minimum: 1
  maximum: 100

invoiceId:
  type: string
  pattern: '^[A-Za-z0-9_-]{1,64}$'

amount:
  type: string
  description: 'Decimal amount with at most two fractional digits'
  pattern: '^(0|[1-9][0-9]{0,6})(\.[0-9]{1,2})?$'
~~~

Đây là **trích đoạn mô tả schema**, không phải toàn bộ OpenAPI document. Các tool generators/validators có thể khác nhau về `format: int64`, decimal handling, `multipleOf` và type coercion. Nếu một OpenAPI generator sinh JavaScript `number` cho ID 64-bit, **mô tả schema đúng trên giấy chưa ngăn precision loss** trong client.

### Thiết kế tương thích

1. Chọn representation phù hợp với **client yếu nhất** trong hệ thống (ví dụ JS Number).
2. Quy định khi nào một giá trị có thể nhận **scientific notation**.
3. Định nghĩa max integer digits/decimal scale và canonical text form.
4. Test encode/decode across languages.
5. Không thay đổi numeric representation của API đã dùng mà thiếu migration/versioning.
6. Với `amount`, mô tả đơn vị/currency/rounding rules; validation ở service phải bám đúng.

## 36. Không giải quyết vấn đề precision bằng JSON.parse reviver thông thường

Trong JavaScript:

~~~javascript
const value = JSON.parse(
  '{"invoiceId":9007199254740993}',
  (key, parsedValue) => parsedValue
);
~~~

Callback `reviver` thông thường nhận **giá trị đã được parser biến thành `Number`**. Nếu precision đã mất, chỉ kiểm `parsedValue` hoặc chuyển thành BigInt ở callback không khôi phục được token gốc. Một số phiên bản/runtime hiện đại có mở rộng callback hoặc raw-number facilities, nhưng không được **mặc định** mọi JS engine/framework đều hỗ trợ hay tất cả middleware đều giữ token source.

Phương án ổn định cho API liên thông:

~~~json
{
  "invoiceId": "9007199254740993"
}
~~~

Hoặc chọn một **JSON parser chuyên dụng** có khả năng giữ raw numeric lexemes cùng byte/token limits, được thẩm định trên các clients/servers trong hệ thống. Không tự viết regex global thay `JSON.parse` để chuyển mọi number thành string, vì nó có thể vô tình thay đổi nội dung string, escaped characters hoặc JSON structure.

## 37. Numeric parsing là một tài nguyên cần quản lý ở cả đầu vào và đầu ra

Ứng dụng thường chỉ kiểm inbound JSON nhưng quên outbound:

~~~text
Incoming numeric token
 -> validate
 -> aggregate thousands of values
 -> huge result/Decimal/string formatting
 -> JSON serializer
 -> client parser
~~~

Những điểm cần ngân sách:

- Input body bytes, numeric token length, array length.
- Big integer arithmetic bit/digit length.
- Decimal precision, scale, exponent, số phép tính.
- Số records trong phép tổng hợp và concurrency.
- Output numeric string length/response bytes.
- Khả năng parse của client đích (đặc biệt JS).

Một API không nên tạo chuỗi decimal hàng trăm MB chỉ vì đầu vào là một số hợp lệ về cú pháp. Nếu cho phép scientific computation với giá trị thực sự lớn, thực thi trong **quota/process isolation** riêng và trả representation/file output theo hợp đồng, không đẩy toàn bộ vào JSON response thường.

## 38. Unit tests Node.js: boundary, type và safe integer

Các hàm `requirePageSize`, `parseQuantity`, `parseWindow`, `parseAmountToMinorUnits` được định nghĩa ở các mục trước; khi dùng thực tế hãy import từ module ứng dụng.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("page size accepts only safe integers in range", () => {
  assert.equal(requirePageSize(1), 1);
  assert.equal(requirePageSize(100), 100);

  for (const bad of [
    0, -1, 101, 1.5, NaN, Infinity,
    -Infinity, Number.MAX_SAFE_INTEGER + 1,
    "20", true, null, [], {}
  ]) {
    assert.throws(() => requirePageSize(bad));
  }
});

test("a JSON integer beyond safe range is not an ID", () => {
  const parsed = JSON.parse('{"id":9007199254740993}');
  assert.equal(Number.isSafeInteger(parsed.id), false);

  const safeRepresentation =
    JSON.parse('{"id":"9007199254740993"}');
  assert.equal(safeRepresentation.id, "9007199254740993");
});

test("overflow to Infinity must not pass finite validation", () => {
  const value = JSON.parse("1e400");
  assert.equal(Number.isFinite(value), false);
  assert.throws(() => requirePageSize(value));
  assert.throws(() => requireFinitePercentage(value));
});

test("scientific notation may be erased by parsing", () => {
  assert.equal(JSON.parse("1e2"), 100);
  assert.equal(requirePageSize(JSON.parse("1e2")), 100);
  // Muốn reject notation e/E phải kiểm raw numeric token hoặc string schema.
});

test("window offsets and limits are separately bounded", () => {
  assert.deepEqual(parseWindow(100, 50), {
    offset: 100,
    limit: 50
  });
  assert.throws(() => parseWindow(-1, 50));
  assert.throws(() => parseWindow(100, 101));
  assert.throws(() => parseWindow(10001, 1));
});

test("quantity is strictly typed", () => {
  assert.equal(parseQuantity(999), 999);
  for (const input of [0, -1, 1000, 1.5, "2", true]) {
    assert.throws(() => parseQuantity(input));
  }
});
~~~

Các test này xác minh **hợp đồng ở tầng application**. Chúng không đo raw token byte count trước `JSON.parse` và không chứng minh query DB đã đặt `LIMIT` đúng; hai lớp đó cần integration/parser tests riêng.

## 39. Unit tests Node.js: decimal format, scale và BigInt

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("converts canonical decimal text to exact minor units", () => {
  assert.equal(parseAmountToMinorUnits("0.01"), 1n);
  assert.equal(parseAmountToMinorUnits("1"), 100n);
  assert.equal(parseAmountToMinorUnits("1.2"), 120n);
  assert.equal(parseAmountToMinorUnits("19.99"), 1999n);
  assert.equal(parseAmountToMinorUnits("1000000"), 100_000_000n);
});

test("rejects invalid decimal syntax", () => {
  for (const bad of [
    "", "01.20", "1.234", "1e3", "+12.00", "-0.00",
    " 1.50 ", "1,50", "Infinity", "NaN", ".5", "1.",
    "1000000.01", "10000000", "0", "0.00",
    1.5, 12, null, {}, []
  ]) {
    assert.throws(() => parseAmountToMinorUnits(bad));
  }
});

test("no binary float or BigInt JSON serialization surprises", () => {
  assert.equal(0.1 + 0.2 === 0.3, false);
  const minorUnits = parseAmountToMinorUnits("0.30");
  assert.equal(minorUnits, 30n);

  assert.throws(() => JSON.stringify({ minorUnits }), TypeError);
  assert.equal(
    JSON.stringify({ amountMinor: minorUnits.toString() }),
    '{"amountMinor":"30"}'
  );
});

test("total is bounded after multiplication", () => {
  assert.equal(
    calculateTotalMinorUnits(2, 100n),
    200n
  );
  assert.throws(
    () => calculateTotalMinorUnits(999, 1_000_000n),
    /exceeds/
  );
});
~~~

Một con số ngoài giới hạn có thể bị từ chối do **format** trước khi tới range; test không nên phụ thuộc vào việc luôn ném đúng loại exception nếu contract chỉ yêu cầu reject. Với tiền, có thể bổ sung tests đa currency, rounding và DB DECIMAL để chứng minh end-to-end precision.

## 40. Unit tests Python: parser token policy và Decimal

Giả định các hàm `strict_json_loads`, `parse_page_size`, `parse_amount` đã được import từ module ở mục 21–22:

~~~python
import unittest
from decimal import Decimal


class JsonNumberPolicyTests(unittest.TestCase):
    def test_small_page_size(self):
        result = strict_json_loads('{"pageSize":20}')
        self.assertEqual(parse_page_size(result["pageSize"]), 20)

    def test_rejects_bool_as_integer(self):
        with self.assertRaises(ValueError):
            parse_page_size(True)

    def test_rejects_non_standard_constants(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                with self.assertRaises(ValueError):
                    strict_json_loads('{"n":' + token + '}')

    def test_rejects_long_integer_token(self):
        with self.assertRaises(ValueError):
            strict_json_loads('{"n":' + "9" * 33 + '}')

    def test_rejects_huge_exponent(self):
        with self.assertRaises(ValueError):
            strict_json_loads('{"n":1e400}')

    def test_exact_decimal_from_json_float_token(self):
        parsed = strict_json_loads('{"n":0.1}')
        self.assertIsInstance(parsed["n"], Decimal)
        self.assertEqual(parsed["n"], Decimal("0.1"))

    def test_decimal_amount_string(self):
        self.assertEqual(parse_amount("19.99"), Decimal("19.99"))
        with self.assertRaises(ValueError):
            parse_amount("1.234")

    def test_invalid_json_number_grammar(self):
        for token in ("01", "+1", ".5", "1e", "1."):
            with self.subTest(token=token):
                with self.assertRaises(ValueError):
                    strict_json_loads('{"n":' + token + '}')


if __name__ == "__main__":
    unittest.main()
~~~

Test `strict_json_loads('{"n":0.1}')` xác minh `parse_float=Decimal` chứ không thay đổi behavior của mọi JSON parsers. Nếu ứng dụng dùng framework tự parse request body từ trước, các hooks ở ví dụ phải được kết nối vào **parser thực sự nhận HTTP data**, không chỉ một hàm chạy trong unit test.

## 41. Go tests: typed JSON number, overflow và body limit

Với `decodePageRequest` ở mục 24, dùng `net/http/httptest` để kiểm hành vi thực tế của `encoding/json`.

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func decodeFixture(body string) (PageRequest, error) {
    req := httptest.NewRequest(
        http.MethodPost,
        "/api/reports/search",
        strings.NewReader(body),
    )
    return decodePageRequest(req)
}

func TestPageRequestBoundary(t *testing.T) {
    for _, raw := range []string{
        `{"pageSize":1}`,
        `{"pageSize":20}`,
        `{"pageSize":100}`,
    } {
        if _, err := decodeFixture(raw); err != nil {
            t.Fatalf("expected valid: %s; %v", raw, err)
        }
    }
}

func TestRejectWrongNumericValues(t *testing.T) {
    invalid := []string{
        `{"pageSize":0}`,
        `{"pageSize":-1}`,
        `{"pageSize":101}`,
        `{"pageSize":"20"}`,
        `{"pageSize":1.5}`,
        `{"pageSize":true}`,
        `{"pageSize":null}`,
        `{"pageSize":9223372036854775808}`,
        `{"pageSize":1e400}`,
        `{"pageSize":20,"unexpected":1}`,
        `{"pageSize":20} {"pageSize":20}`,
    }
    for _, raw := range invalid {
        if _, err := decodeFixture(raw); err == nil {
            t.Errorf("accepted invalid body: %s", raw)
        }
    }
}

func TestRejectTooLargeBody(t *testing.T) {
    large := `{"pageSize":20,"padding":"` +
        strings.Repeat("x", 9000) + `"}`
    if _, err := decodeFixture(large); err == nil {
        t.Fatal("accepted oversized body")
    }
}
~~~

Các tests trên cần đặt cùng package với `PageRequest` và `decodePageRequest`. Chúng không giả định `encoding/json` tự cấm duplicate keys; với yêu cầu chống duplicate keys, bổ sung parser-level enforcement/test riêng.

## 42. Java JUnit: Jackson stream constraints và BigDecimal

Ví dụ JUnit 5 cho các hàm `SafeJsonNumbers.readPageSize` và `MoneyPolicy.toMinorUnits`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class NumericBoundaryTest {
    private byte[] json(String body) {
        return body.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsPageSizeBoundaries() throws Exception {
        assertEquals(
            1,
            SafeJsonNumbers.readPageSize(
                json("{\"pageSize\":1}")
            )
        );
        assertEquals(
            100,
            SafeJsonNumbers.readPageSize(
                json("{\"pageSize\":100}")
            )
        );
    }

    @Test
    void rejectsNumbersOutsidePolicy() {
        for (String raw : new String[] {
                "{\"pageSize\":0}",
                "{\"pageSize\":101}",
                "{\"pageSize\":1.5}",
                "{\"pageSize\":\"20\"}",
                "{\"pageSize\":999999999999999999999}"
        }) {
            assertThrows(
                Exception.class,
                () -> SafeJsonNumbers.readPageSize(json(raw))
            );
        }
    }

    @Test
    void rejectsExcessiveNumericToken() {
        String raw = "{\"pageSize\":" + "9".repeat(65) + "}";
        assertThrows(
            Exception.class,
            () -> SafeJsonNumbers.readPageSize(json(raw))
        );
    }

    @Test
    void exactMoneyMinorUnits() {
        assertEquals(
            new BigInteger("1250"),
            MoneyPolicy.toMinorUnits("12.50")
        );
        assertEquals(
            new BigInteger("100000000"),
            MoneyPolicy.toMinorUnits("1000000.00")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> MoneyPolicy.toMinorUnits("1000000.01")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> MoneyPolicy.toMinorUnits("12.345")
        );
    }
}
~~~

Test Jackson token length nên chạy trên version thực tế có `StreamReadConstraints` support. Đối với những fields có `BigDecimal`, xác minh cả cách serializer/DB driver xử lý scale/precision, không chỉ một helper.

## 43. Integration tests: reject trước DB, worker và side effects

Một API `POST /api/reports/search` nên được test theo pipeline:

~~~text
Raw HTTP/JSON request
 -> Body-size/JSON parsing
 -> Typed validation
 -> Authentication/tenant authorization
 -> DB query có LIMIT/tenant scope
 -> Bounded JSON response
~~~

Ví dụ với `supertest` và Express app mô phỏng, test **service có được gọi hay không**:

~~~javascript
import express from "express";
import request from "supertest";
import test from "node:test";
import assert from "node:assert/strict";

test("invalid numbers are rejected before DB query", async () => {
  const app = express();
  app.use(express.json({ limit: "8kb" }));

  const called = [];
  app.post("/api/reports/search", async (req, res) => {
    let pageSize;
    try {
      pageSize = requirePageSize(req.body?.pageSize);
    } catch {
      return res.status(400).json({ error: "INVALID_PAGE_SIZE" });
    }

    // Test service stub: trả về dữ liệu rỗng và ghi đúng LIMIT.
    called.push(pageSize);
    return res.json({ reports: [] });
  });

  const bad = [
    '{"pageSize":0}',
    '{"pageSize":101}',
    '{"pageSize":1.5}',
    '{"pageSize":"20"}',
    '{"pageSize":1e400}',
    '{"pageSize":9007199254740993}'
  ];

  for (const json of bad) {
    const response = await request(app)
      .post("/api/reports/search")
      .set("Content-Type", "application/json")
      .send(json);

    assert.equal(response.status, 400);
  }
  assert.deepEqual(called, []);

  const ok = await request(app)
    .post("/api/reports/search")
    .send({ pageSize: 100 });

  assert.equal(ok.status, 200);
  assert.deepEqual(called, [100]);
});
~~~

`supertest` là một dependency test được cài riêng; không nằm trong Node.js built-in. Test này kiểm đúng **input range và không gọi service stub khi sai**. Một integration test đầy đủ còn phải có authenticated user/tenant, test DB query thực sự có limit, test parser response với body quá lớn, duplicate keys, token length limits (nếu parser hỗ trợ), worker quotas và output serialization.

### Test “numeric precision chưa mất trước khi vào API”

Một integration test nên gửi raw JSON token `9007199254740993` qua HTTP và assert hợp đồng **không nhận nó như một ID kiểu Number**. Nếu API đã chuyển ID sang string thì gửi `"9007199254740993"` và xác minh DB lookup dùng đúng chuỗi; không suy từ kết quả `Number(rawId)`.

### Không kiểm bằng tải gây hại trên production

Khi kiểm numeric token length, chỉ cần `max-1`, `max`, `max+1` với một fixture có kích thước nhỏ. Không cần gửi chuỗi hàng triệu chữ số vào production để chứng minh parser cần token limit. Load/timeout tests nên chạy với tài nguyên giới hạn trong môi trường được phép.

## 44. Ma trận kiểm thử JSON number limits

Giả sử API có ba fields: `pageSize` là JSON number integer 1–100; `quantity` là JSON number integer 1–999; `amount` là string decimal dương tối đa 1.000.000, với tối đa hai chữ số phần thập phân. Parser có body-size cap 8 KiB và numeric token length cap khi runtime hỗ trợ. Các ngưỡng chỉ dùng để minh họa bài học.

| ID | Input/điều kiện | Kỳ vọng |
|---|---|---|
| JN-01 | `pageSize: 1` | Chấp nhận |
| JN-02 | `pageSize: 100` | Chấp nhận |
| JN-03 | `pageSize: 0` | Từ chối |
| JN-04 | `pageSize: -1` | Từ chối |
| JN-05 | `pageSize: 101` | Từ chối |
| JN-06 | `pageSize: 1.5` | Từ chối vì không phải integer |
| JN-07 | `pageSize: "20"` | Từ chối kiểu string |
| JN-08 | `pageSize: true` | Từ chối boolean/coercion |
| JN-09 | `pageSize: null` | Từ chối nếu required |
| JN-10 | `pageSize: []` hoặc `{}` | Từ chối type mismatch |
| JN-11 | Không có `pageSize` | Từ chối hoặc dùng default được **định nghĩa công khai** |
| JN-12 | `pageSize: 1e2` | Có thể tương đương 100 sau parse; nếu cấm exponent, cần token policy |
| JN-13 | `pageSize: 100.0` | Theo representation contract; tránh giả định parser giữ raw lexeme |
| JN-14 | `pageSize: -0` | Từ chối vì ngoài min |
| JN-15 | `pageSize: NaN` | Từ chối: không phải JSON syntax chuẩn |
| JN-16 | `pageSize: Infinity` | Từ chối: không phải JSON syntax chuẩn |
| JN-17 | `pageSize: 1e400` | Từ chối dù lexical JSON hợp lệ |
| JN-18 | `pageSize: 1e-9999` | Từ chối nếu underflow thành 0; cần contract exponent |
| JN-19 | `pageSize: 9007199254740993` | Từ chối giá trị không safe/out of range |
| JN-20 | `invoiceId: 9007199254740993` | Không dùng như exact JS numeric ID |
| JN-21 | `invoiceId: "9007199254740993"` | Kiểm format và authz, không cast sang Number |
| JN-22 | JSON numeric token dài hơn parser limit | Từ chối **trước mapping** |
| JN-23 | Numeric token đúng limit | Qua lexical guard, sau đó schema/range |
| JN-24 | Một request body lớn hơn max bytes | HTTP layer từ chối |
| JN-25 | Hàng nghìn numeric array items nhỏ | Bị chặn bởi array/body/work budget |
| JN-26 | Duplicate key `pageSize` với hai giá trị | Từ chối nếu strict duplicate-key policy |
| JN-27 | `+1` | JSON syntax invalid |
| JN-28 | `01` | JSON syntax invalid |
| JN-29 | `1.` hoặc `1e` | JSON syntax invalid |
| JN-30 | `0x10` | JSON syntax invalid |
| JN-31 | `amount: "0.01"` | 1 minor unit |
| JN-32 | `amount: "1.2"` | 120 minor units |
| JN-33 | `amount: "1000000.00"` | 100.000.000 minor units, đúng max |
| JN-34 | `amount: "1000000.01"` | Từ chối vì vượt max |
| JN-35 | `amount: "01.20"` | Từ chối leading zero theo contract |
| JN-36 | `amount: "1.234"` | Từ chối vượt scale 2 |
| JN-37 | `amount: "1e3"` | Từ chối scientific text theo contract |
| JN-38 | `amount: "-0.00"` | Từ chối dấu âm theo contract |
| JN-39 | `amount: 1.23` (number) | Từ chối type, cần string |
| JN-40 | `amount: "1,23"` | Từ chối locale formatting ở API |
| JN-41 | `amount: " 1.23 "` | Từ chối whitespace nếu không có normalize contract |
| JN-42 | `amount: "Infinity"` | Từ chối decimal grammar |
| JN-43 | BigInt trực tiếp trong JS `JSON.stringify` | Ném lỗi; serialize theo string contract |
| JN-44 | Python `json.loads("NaN")` mặc định | Custom strict parser từ chối |
| JN-45 | Python `json.dumps(math.inf)` mặc định | `allow_nan=False` phải từ chối non-standard |
| JN-46 | Go `map[string]any` không `UseNumber` | Có nguy cơ float64 precision loss |
| JN-47 | Go typed `int64` overflow | Decoder/business schema từ chối |
| JN-48 | Java Jackson numeric token > cap | Streaming constraint từ chối |
| JN-49 | DB cột signed int32 nhận số trong int64 nhưng vượt int32 | Từ chối trước cast/DB write |
| JN-50 | `quantity=999` nhưng inventory còn 2 | Transaction/business logic từ chối |
| JN-51 | `pageSize=100` mà backend vẫn quét mọi record | Integration test phải phát hiện limit chưa thực thi |
| JN-52 | Worker count đúng kiểu nhưng ngoài 1–4 | Từ chối trước process creation |
| JN-53 | `retryDelayMs` bị hiểu là giây | Test đơn vị và chuyển đổi rõ |
| JN-54 | User đoán đúng numeric account ID của tenant khác | Authorization từ chối |
| JN-55 | N requests hợp lệ đồng thời vượt quota | Per-tenant rate/concurrency budget giới hạn |
| JN-56 | Service A làm tròn ID rồi gửi service B | Cross-language compatibility test bắt lỗi |
| JN-57 | JSON body nhiều fields không mong muốn | Schema unknown-field policy |
| JN-58 | Trường `discountRate` với `NaN` phát sinh nội bộ | Reject trước tính tiền/serialize |
| JN-59 | Numeric `-0.0` từ parser | Xử lý theo hợp đồng negative-zero cụ thể |
| JN-60 | Job tạo output số rất dài | Giới hạn result representation/response bytes |

### Những assertions không nên bỏ qua

1. **Không có DB/worker/process calls** khi type, token, range hoặc authz không hợp lệ.
2. Một số được chấp nhận phải giữ đúng **giá trị mong muốn qua mọi service**, không bị làm tròn trước khi sử dụng.
3. Nếu amount dùng decimal string, response/DB phải giữ đúng **minor units, scale và currency**.
4. `LIMIT`, tenant scope và quota phải được thực thi **tại nơi truy cập tài nguyên**.
5. Dữ liệu JSON malformed/non-standard phải bị parser hoặc strict policy từ chối, không sửa tự động.
6. Error response không phản chiếu raw input dài hoặc dữ liệu bí mật; logging phải bounded và structured.

## 45. Checklist code review cho JSON number limits

1. Field là JSON `number` hay `string` chứa decimal? Hợp đồng có ghi rõ không?
2. Có phân biệt JSON lexical validity và runtime numeric representation không?
3. Client/runtime nào có thể mất precision với integer vượt `2^53-1`?
4. ID 64-bit/opaque IDs có được truyền như string khi cần không mất precision không?
5. Amount/currency có dùng decimal string/minor units thay vì binary floating point nếu cần chính xác không?
6. Có giới hạn raw HTTP body bytes **trước JSON parsing** không?
7. Parser có cơ chế giới hạn **numeric token length** không?
8. Có cần giới hạn exponent magnitude/fraction digits/significant digits không?
9. Nếu parser không giữ raw token, có field nào yêu cầu cấm exponent lexical syntax không?
10. Có tránh coi JSON Schema `minimum`/`maximum` là token-length guard không?
11. Có kiểm integer bằng `Number.isSafeInteger` hoặc typed integer thích hợp không?
12. Có phân biệt `Number.isInteger` với safe integer không?
13. Có từ chối `NaN` và `Infinity` cả ở parser và giá trị phát sinh nội bộ không?
14. Có xử lý `-0`/negative zero theo business semantics không?
15. Có xác định cách xử lý underflow rất nhỏ thành zero không?
16. Có tránh `parseInt`, `parseFloat`, `Number` coercion như validation không?
17. Có từ chối boolean, null, string, array và object khi schema yêu cầu number không?
18. Có khai báo min/max và inclusive/exclusive bounds theo từng field không?
19. Có bảo đảm `pageSize`/offset/limit thực thi ngay trong DB query không?
20. Có ngăn huge array/buffer allocation bằng numeric field không?
21. Có kiểm bounds của operands **trước** cộng/nhân/chuyển đơn vị không?
22. Có checked arithmetic/BigInt/BigDecimal cho phép tính lớn/quan trọng không?
23. Có giới hạn phép toán BigInt/Decimal và output digits không?
24. Có validate decimal string đầy đủ trước khi khởi tạo numeric library không?
25. Regex decimal format có reject exponent, leading zeros và invalid scale đúng contract không?
26. Có currency-specific scale, min/max và rounding rules không?
27. Có kiểm full amount do server tính thay vì tin client total không?
28. Có xác định thời điểm inventory/balance validation trong transaction không?
29. Có kiểm database type range (int32/int64/decimal) trước cast/bind không?
30. Có dùng SQL bind parameters/query builder bên cạnh number range validation không?
31. NoSQL filter có được xây từ validated scalar thay vì raw operator object không?
32. CLI args numeric có được tạo từ bounded integer và argv thay vì shell string không?
33. Timestamp/duration có ghi rõ units và timezone không?
34. Có xử lý JSON duplicate keys theo policy phù hợp giữa gateway/backend không?
35. `JSON.stringify`/serializer có thể đổi `Infinity` thành `null` hoặc phát non-standard token không?
36. Có kiểm Go `UseNumber`/typed DTO, Python `parse_float`/Decimal và Java Jackson constraints thực tế không?
37. Có đảm bảo library/framework không **coerce type âm thầm** không?
38. Có cross-language round-trip tests cho amount, ID và extrema không?
39. Dữ liệu cũ từ DB/queue/webhook có được **revalidate lúc dùng** không?
40. Có per-request, per-user, per-tenant rate, work và concurrency quotas không?
41. Có timeout/CPU/memory/result byte budgets cho reports/worker không?
42. Unit tests có `min-1/min/max/max+1`, fractional, overflow và exponent không?
43. Tests có kiểm value bị từ chối **trước side effects** không?
44. Logs có tránh raw huge numeric tokens, PII và metric labels cardinality cao không?
45. Khi một validation thất bại, có fail closed thay vì auto-truncate/clamp để thực hiện action không?

### Anti-patterns cần nhận diện nhanh

| Phản mẫu | Vì sao sai | Cách đúng hơn |
|---|---|---|
| `if (value)` để xác thực số | 0 và NaN có truthiness khác các giá trị khác; không kiểm miền | Strict type + finite + range |
| `parseInt(raw, 10)` cho JSON field | Chấp nhận prefix, mất phần sau | Validate JSON number type hoặc strict numeric string |
| `Number(raw)` trước validation | Ép bool/null/string sang number | Reject type mismatch |
| `JSON.parse` rồi đổi số lớn thành BigInt | Precision có thể đã mất | String ID/number-token-preserving parser |
| `Number.isInteger` cho ID lớn | Không chứng minh safe integer | `Number.isSafeInteger` hoặc string ID |
| `amount = 0.1 + 0.2` cho tiền | Decimal precision không chắc | Decimal/minor units |
| `JSON.stringify({amount: Infinity})` | Có thể tạo `null` | Finite-only trước serialize |
| `maxLength` trên frontend | HTTP client khác bỏ qua | Server parser/schema limits |
| Regex trên toàn raw JSON để chặn exponent | Có thể match string, bỏ qua escape/context | Parser token limits hoặc decimal string |
| Cho `pageSize` tự chọn mọi số dương | DoS/DB scan | Giới hạn 1–100 + DB LIMIT |
| Chỉ kiểm `limit` nhưng không kiểm `offset` | DB scan vẫn đắt | Window bounds/cursor budget |
| SQL string concat `"LIMIT " + raw` | Trộn value với SQL grammar | Bind/ORM + range |
| Cast integer64 sang int32 tự động | Overflow/sign change | Check target type range |
| `parse_float=float` cho tiền chính xác | Sai số nhị phân | Decimal từ string hợp lệ |
| Dùng Python `json.loads` mặc định và tin strict | Cho non-standard NaN/Infinity | `parse_constant` reject và serializer strict |
| Dùng Go untyped map cho ID lớn | Mất precision `float64` | Typed ID string/`UseNumber` |
| Tin object key đầu trong gateway, cuối trong backend | Parser disagreement | Strict duplicate-key policy |
| Số hợp lệ thì bỏ qua tenant authorization | Value không phải quyền | Resource authz ở data layer |

## 46. Bài tập tình huống: export hóa đơn và thanh toán trong SaaS đa tenant

Một nền tảng SaaS hỗ trợ nhiều tenants. Người dùng có thể tìm kiếm hóa đơn, tạo báo cáo, xuất file và mua thêm lượt export. Browser dùng JavaScript; BFF dùng Node.js; worker dùng Python; billing service dùng Java và database dùng `BIGINT` cho IDs, `DECIMAL` cho tiền.

### Thiết kế cũ

API nhận:

~~~json
{
  "tenantId": "tenant-B",
  "invoiceId": 9007199254740993,
  "pageSize": 1000000,
  "copies": -1,
  "price": 0.1
}
~~~

Backend từng thực hiện:

~~~javascript
// SAI: minh họa nhiều lỗi cùng lúc.
async function handleExport(body, db, worker) {
  const id = Number(body.invoiceId);
  const limit = parseInt(body.pageSize, 10);
  const total = body.price * body.copies;

  const records = await db.query(
    "SELECT * FROM invoices WHERE tenant_id = '" +
    body.tenantId + "' LIMIT " + limit
  );

  return worker.enqueue({
    invoiceId: id,
    copies: body.copies,
    total
  });
}
~~~

Ở đây có nhiều lỗi khác nhau:

1. `invoiceId` có thể mất precision trong JavaScript trước khi truy vấn.
2. `tenantId` từ request có thể chọn tenant không thuộc quyền.
3. `pageSize` không giới hạn làm DB quét hoặc trả nhiều records.
4. `copies=-1` có thể làm sai quota hoặc logic hoàn tiền.
5. `price: 0.1` không bảo đảm decimal precision và còn được tin trực tiếp từ client.
6. Raw SQL string concatenation biến client data thành SQL grammar.
7. Worker có thể chạy nhiều jobs hoặc xuất output ngoài quota.
8. Nếu Python worker nhận lại JSON number đã bị Node làm tròn, arbitrary-precision Python `int` không thể phục hồi ID gốc.

### Thiết kế lại hợp đồng API

Request được phép:

~~~json
{
  "invoiceId": "9007199254740993",
  "pageSize": 20,
  "copies": 2
}
~~~

**Không** nhận `tenantId` hay `price` từ client cho thao tác này. Principal/tenant đến từ authentication; đơn giá và hạn mức được lấy từ billing service/trusted configuration.

Định nghĩa:

| Field | JSON representation | Quy tắc |
|---|---|---|
| `invoiceId` | String | 1–64 ký tự theo ID format, kiểm quyền tenant |
| `pageSize` | Number | Safe integer 1–100 |
| `copies` | Number | Safe integer 1–4 |
| `tenantId` | Không có trong body | Lấy từ authenticated context |
| `unitPriceMinor` | Không có trong body | Server-side pricing, exact integer/decimal |
| `jobId` response | String | Server-generated, không phải numeric count |

### Validator riêng cho DTO

~~~javascript
const ALLOWED_EXPORT_KEYS = new Set([
  "invoiceId",
  "pageSize",
  "copies"
]);

function parseExportRequest(rawBody) {
  if (rawBody === null ||
      typeof rawBody !== "object" ||
      Array.isArray(rawBody)) {
    throw new TypeError("Expected JSON object");
  }

  const keys = Object.keys(rawBody);
  if (keys.length !== ALLOWED_EXPORT_KEYS.size ||
      keys.some((k) => !ALLOWED_EXPORT_KEYS.has(k))) {
    throw new TypeError("Invalid export request fields");
  }

  const invoiceId = rawBody.invoiceId;
  if (typeof invoiceId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(invoiceId)) {
    throw new TypeError("Invalid invoice ID");
  }

  const pageSize = requirePageSize(rawBody.pageSize);
  const copies = rawBody.copies;
  if (typeof copies !== "number" ||
      !Number.isSafeInteger(copies) ||
      copies < 1 || copies > 4) {
    throw new TypeError("Invalid copies");
  }

  return { invoiceId, pageSize, copies };
}
~~~

Đoạn code kiểm exact keys trong object **sau `JSON.parse`**. Nếu raw JSON chứa duplicate keys cùng tên, lúc vào function parser có thể đã collapse chúng; phải có **strict duplicate-key enforcement ở parser** nếu contract cần bảo vệ trường hợp này.

### Service execution theo quyền và quota

~~~javascript
async function createExportJob(req, res, next) {
  let command;
  try {
    command = parseExportRequest(req.body);
  } catch {
    return res.status(400).json({
      error: "INVALID_EXPORT_REQUEST"
    });
  }

  const principal = req.auth;
  if (!principal) {
    return res.status(401).json({
      error: "UNAUTHENTICATED"
    });
  }

  try {
    // Các service dưới đây là abstractions cần triển khai thật.
    const invoice = await invoiceRepo.findVisible({
      principal,
      invoiceId: command.invoiceId
    });
    if (!invoice) {
      return res.status(404).json({ error: "NOT_FOUND" });
    }

    // Reserve quota phải atomic/concurrency-safe theo tenant.
    const quotaReservation = await quota.reserve({
      tenantId: principal.tenantId,
      copies: command.copies,
      maxPages: command.pageSize
    });

    const job = await jobs.enqueue({
      principalId: principal.userId,
      tenantId: principal.tenantId,
      invoiceId: invoice.id,
      pageSize: command.pageSize,
      copies: command.copies,
      quotaReservationId: quotaReservation.id
    });

    return res.status(202).json({
      jobId: String(job.id),
      status: "queued"
    });
  } catch (error) {
    return next(error);
  }
}
~~~

Đây là **kiến trúc minh họa, không phải endpoint hoàn chỉnh**. Một hệ thống production cần xử lý transaction/outbox/idempotency khi quota đã reserve nhưng enqueue thất bại, release reservation nếu cần, không dùng quyền rộng hơn của worker để bỏ qua resource authorization lúc chạy. Billing amount phải được lấy và tính ở service được ủy quyền, không từ một `price` trong request.

### Worker Python phải revalidate

~~~text
Queue nhận jobId/invoiceId dạng string + bounded pageSize/copies
 -> xác minh job owner/tenant và trạng thái quota
 -> kiểm pageSize/copies theo policy hiện hành
 -> lấy invoice theo tenant scope
 -> thực thi DB query có LIMIT + bounded output
 -> publish outputFileId đã cấp quyền
~~~

Đừng mặc định dữ liệu queue là trusted chỉ vì worker nhận từ BFF. Job có thể tồn tại lâu, bị retry, tạo từ phiên bản cũ hoặc được tái phát qua hệ thống khác. **Giữ ID là string** khi chuyển giữa Node.js, Python và Java; không ép sang `float`/binary64 ở một hop trung gian.

### Kịch bản kiểm thử cho bài tập

1. `invoiceId` là số JSON lớn: reject type; không chuyển sang Number.
2. `invoiceId` là chuỗi đúng format nhưng thuộc tenant khác: fail authorization.
3. `pageSize=1`, `100` hợp lệ; `0`, `101`, `1.5` sai.
4. `pageSize=1e400` sai; không gọi DB trước khi reject.
5. `copies=1`, `4` hợp lệ; `0`, `-1`, `5`, `"2"` sai.
6. Body có `tenantId` hoặc `price` bất ngờ: reject unknown-field policy.
7. Request chứa duplicate `pageSize`: parser strict từ chối trước DTO validation.
8. Quota của tenant còn 3 copies, hai requests đồng thời mỗi request 2 copies: tối đa một reservation thành công.
9. Worker retry dùng đúng string ID và đúng tenant; không truy cập tenant B.
10. Billing service tính tiền qua decimal/minor units, không lấy binary float hoặc client total.
11. DB query thật sự có limit được bind và tenant scope, không scan toàn bộ dữ liệu.
12. Khi quota reservation/enqueue thất bại, hệ thống có cleanup/recovery và không phát sinh job trùng.
13. Output PDF/CSV có giới hạn số pages, bytes, thời gian và đúng authorization.
14. Client JavaScript đọc `jobId`/invoiceId như string và không làm tròn.
15. Metrics ghi `INVALID_EXPORT_REQUEST`/quota-denied theo category, không log raw body/ID nhạy cảm.

### Tiêu chí đánh giá

Một lời giải đạt yêu cầu phải phân biệt rõ **tính đúng của JSON number**, **độ chính xác representation**, **min/max theo nghiệp vụ** và **quyền tài nguyên**. Chỉ sửa SQL parameterization hoặc chỉ thêm `if (pageSize < 100)` là chưa đủ; phải giữ exact IDs, kiểm copies/total-work quotas và duy trì contract qua mọi runtime.

## 47. Câu hỏi tự kiểm tra

1. JSON number syntax có hỗ trợ dấu `+` ở đầu không?
2. Vì sao `01` không hợp lệ nhưng `0` và `-0` có thể hợp lệ?
3. `1`, `1.0`, `1e0` có những khác biệt gì trước và sau parse?
4. `NaN` và `Infinity` có thuộc JSON number grammar chuẩn không?
5. Vì sao `1e400` có thể hợp lệ cú pháp JSON nhưng gây lỗi runtime?
6. Trong JS, `JSON.parse("1e400")` thường tạo giá trị gì?
7. Binary64 giữ số nguyên liên tiếp chính xác tới giới hạn nào?
8. Vì sao `Number.isInteger` chưa đủ cho một ID lớn?
9. Tại sao `JSON.parse` reviver thông thường không khôi phục một integer đã bị làm tròn?
10. Khi nào nên dùng string ID thay JSON number?
11. Vì sao `0.1+0.2` có thể khác `0.3` trong binary64?
12. Vì sao tiền thường cần integer minor units hoặc decimal string?
13. `BigInt` có tự được `JSON.stringify` serialize như number không?
14. Cần validate những gì trước khi gọi `BigInt(raw)`?
15. `Decimal("0.1")` khác `Decimal(0.1)` ở đâu trong Python?
16. `maxTokenLength` khác `maximum` của business schema như thế nào?
17. Giới hạn body-size có thay thế numeric token limit không?
18. Vì sao numeric exponent khổng lồ có thể dẫn đến overflow/underflow?
19. Nếu parser đã biến `1e-9999` thành `0`, điều gì bị mất?
20. `-0` có luôn tương đương `0` trong tất cả nghiệp vụ/runtime không?
21. Tại sao một `pageSize: 100` vẫn có thể gây quá tải DB?
22. Vì sao `parseInt("20garbage")` là một cách kiểm input nguy hiểm?
23. Vì sao `Number(true)` không phù hợp để xác thực JSON numeric field?
24. Python `json.loads` có mặc định chấp nhận `NaN`/`Infinity` không?
25. `parse_int`, `parse_float`, `parse_constant` của Python giúp kiểm bước nào?
26. Python `bool` có phải subclass của `int` không? Validation cần chú ý gì?
27. Go decode JSON vào `map[string]any` có thể biến number thành kiểu gì?
28. `UseNumber` trong Go giúp điều gì, và chưa giải quyết điều gì?
29. Java Jackson `maxNumberLength` bảo vệ ranh giới nào?
30. `BigDecimal` có thay cho scale/range/quota policy không?
31. JSON Schema `multipleOf` có thể gặp precision concerns thế nào?
32. Vì sao một API gateway và backend dùng quy tắc duplicate-key khác nhau có thể nguy hiểm?
33. SQL parameterization và number range validation giải quyết hai vấn đề độc lập nào?
34. Vì sao số hợp lệ vẫn phải kiểm resource/tenant authorization?
35. Tại sao output paths/worker counts lấy từ JSON numbers cần bounds riêng?
36. Các trường `timeoutMs` và `timeoutSeconds` giúp tránh lỗi gì?
37. Làm thế nào tránh overflow khi chuyển từ `long` sang `int32`?
38. Những tests nào chứng minh invalid numbers bị chặn trước DB/worker side effects?
39. Vì sao API body nhiều values nhỏ vẫn cần tổng quota và concurrency limits?
40. Cần thử những trường hợp nào trước khi thay đổi số tiền hoặc numeric IDs giữa các services?

## Kết luận

**JSON number limits** không phải một điều kiện “số lớn hơn 0” duy nhất. Một số JSON cần đi qua nhiều ranh giới: **ngữ pháp token, parser/runtime representation, precision, business schema, authorization và tài nguyên thực thi**. Những giá trị như `9007199254740993`, `1e400`, `0.1` và `-0` cho thấy một number có thể **hợp lệ về cú pháp nhưng bị làm tròn, overflow/underflow hoặc có semantics khác** trong runtime. Do đó, hãy giới hạn **body bytes, numeric token length, exponent/digits, giá trị min/max, tổng số phần tử và khối lượng công việc**; kiểm kiểu nghiêm ngặt, không ép số tùy tiện bằng `parseInt`/`Number`, và dùng **string IDs/decimal strings hoặc minor units** khi cần bảo toàn chính xác. Việc một number đáp ứng schema **không thay thế SQL/NoSQL parameterization, authorization theo tenant hay quota** tại downstream. Kiểm thử từ raw JSON qua từng service đến DB/worker/output là cách chứng minh hệ thống giữ được **giá trị chính xác, quyền phù hợp và chi phí được kiểm soát**, thay vì chỉ xác nhận JSON parse thành công.
