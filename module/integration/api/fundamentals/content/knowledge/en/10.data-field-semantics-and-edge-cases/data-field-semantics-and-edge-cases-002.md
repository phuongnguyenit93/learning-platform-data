# Biểu diễn số nguyên lớn và giới hạn chính xác giữa các nền tảng

## 1. Vì sao số nguyên lớn là vấn đề của hợp đồng API?

Khi thiết kế API tích hợp, ta thường ghi một trường là **integer** rồi cho rằng mọi hệ thống sẽ nhận được cùng một số. Nhưng JSON, ngôn ngữ lập trình, thư viện phân tích cú pháp, cơ sở dữ liệu và công cụ sinh SDK có thể dùng **các mô hình số khác nhau**. Một giá trị nguyên hoàn toàn hợp lệ ở hệ thống gửi có thể bị làm tròn, tràn phạm vi hoặc đổi định dạng ở hệ thống nhận.

Xét hai mã giao dịch chỉ khác nhau một đơn vị:

~~~json
{
  "transactionId": 9007199254740993,
  "sequence": 9007199254740992
}
~~~

Một backend dùng số nguyên 64 bit hoặc số nguyên tùy ý có thể phân biệt chính xác hai giá trị này. Nhưng một client JavaScript thông thường phân tích cả hai JSON number thành kiểu **Number** có thể nhận được **cùng một giá trị 9007199254740992**. Khi dùng chúng làm khóa tra cứu, liên kết bản ghi, phân quyền hoặc phát lệnh cập nhật, lỗi có thể gây va chạm định danh hoặc tham chiếu nhầm giao dịch.

Đây không chỉ là vấn đề hiển thị. **API là hợp đồng giao tiếp giữa các hệ thống**, nên hợp đồng phải chỉ rõ:

- Trường mang ý nghĩa **định danh**, **đại lượng**, **số đếm**, **phiên bản**, **tiền** hay **thời gian**?
- Phạm vi giá trị tối đa/tối thiểu là bao nhiêu?
- Biểu diễn trên đường truyền là **JSON number** hay **JSON string**?
- Mỗi client/server phải parse, lưu trữ, so sánh và serialize bằng kiểu gì để **không mất độ chính xác**?
- Khi mở rộng phạm vi số hoặc đổi kiểu trường, phiên bản client cũ còn tương thích không?

**Mục tiêu bài học:** hiểu chính xác ngưỡng an toàn của các nền tảng, chọn biểu diễn dữ liệu phù hợp cho API dùng chung, triển khai chuyển đổi không mất dữ liệu và lập bộ kiểm thử cho các số ở ranh giới.

## 2. Có ít nhất ba lớp biểu diễn khác nhau

Cần phân biệt **văn bản JSON trên đường truyền**, **giá trị đã parse trong ứng dụng** và **kiểu dữ liệu lưu trữ**.

~~~text
Dịch vụ A                      JSON/HTTP                         Dịch vụ B
+----------------+          +------------------+             +-----------------+
| int64/BigInteger| --serialize--> | 9007199254740993 | --parse--> | Number / int64 / |
| trong bộ nhớ    |          | hoặc "900..."    |             | BigInt / string  |
+----------------+          +------------------+             +-----------------+
       |                                                               |
       v                                                               v
 CSDL BIGINT/NUMERIC                                            CSDL, cache, log,
                                                                SDK, hệ thống C...
~~~

**Lớp 1 — JSON.** JSON có một loại giá trị **number**, không phân biệt riêng **int32**, **int64**, **uint64** hay **float64**. Cú pháp JSON cho phép số nguyên dài hơn 16 chữ số, nhưng không buộc mọi trình xử lý phải giữ nguyên mọi chữ số của số đó. Số được đặt trong dấu ngoặc kép là **string**, một kiểu JSON khác.

**Lớp 2 — Runtime và parser.** JavaScript **Number** thường dùng biểu diễn IEEE 754 binary64; Java có **int**, **long**, **BigInteger**; Python có **int** độ chính xác tùy ý; Go có **int64**, **uint64**, **math/big.Int** và một số nhánh parse JSON mặc định thành **float64**. Cùng nội dung JSON có thể tạo ra giá trị nội bộ khác nhau.

**Lớp 3 — Lưu trữ và tích hợp tiếp.** Một cột SQL **BIGINT** thường là số nguyên 64 bit có dấu; **NUMERIC/DECIMAL** có thể biểu diễn phạm vi lớn hơn tùy cấu hình. Cache, công cụ log, hệ thống phân tích, trình duyệt và thư viện SDK có thể lại chuyển kiểu khác. Đúng ở backend đầu tiên **chưa đủ** để bảo đảm đúng ở cuối chuỗi.

Vì vậy, mọi phép chuyển kiểu đều là một điểm cần xác nhận: **serialize → parse → validate → transform → persist → read → serialize**.

## 3. Ngưỡng quan trọng nhất: JavaScript Number và 2^53 − 1

### 3.1. “An toàn” khác “có thể biểu diễn”

JavaScript **Number** là dạng số dấu phẩy động nhị phân 64 bit (*binary64*). Kiểu này có 53 bit độ chính xác phần trị hiệu dụng. Nó có thể biểu diễn chính xác mọi số nguyên trong khoảng:

**−(2^53 − 1) đến +(2^53 − 1)**

Hay cụ thể:

~~~text
Number.MIN_SAFE_INTEGER = -9007199254740991
Number.MAX_SAFE_INTEGER =  9007199254740991
~~~

Đây là **khoảng số nguyên an toàn**: mọi số nguyên trong khoảng có thể biểu diễn chính xác và phân biệt với số nguyên kề bên. Không nên hiểu sai rằng mọi số nguyên ngoài khoảng đều không biểu diễn được: chẳng hạn **2^53 = 9007199254740992** vẫn biểu diễn chính xác. Vấn đề là **số liền sau 9007199254740993 không còn phân biệt được** bằng Number thông thường.

~~~javascript
console.log(Number.MAX_SAFE_INTEGER);
// 9007199254740991

console.log(9007199254740992 === 9007199254740993);
// true: literal thứ hai bị làm tròn khi tạo Number

const fromJson = JSON.parse('{"id":9007199254740993}');
console.log(fromJson.id);
// 9007199254740992

console.log(Number.isSafeInteger(fromJson.id));
// false
~~~

Điều cần nhớ: **Number.isSafeInteger** chỉ phát hiện rằng giá trị đang nằm ngoài phạm vi an toàn. Hàm này **không khôi phục số ban đầu** sau khi parse đã làm tròn.

Nếu cần biểu diễn chính xác số trên, JavaScript có thể dùng **BigInt**:

~~~javascript
const exact = 9007199254740993n;
console.log(exact.toString());    // "9007199254740993"
console.log(exact + 1n);          // 9007199254740994n
~~~

Nhưng **BigInt không tự tuần tự hóa được bằng JSON.stringify** nếu không có chính sách chuyển đổi:

~~~javascript
JSON.stringify({ id: 9007199254740993n });
// TypeError: Do not know how to serialize a BigInt
~~~

Nếu hợp đồng quy định ID là chuỗi thập phân, hãy chuyển **BigInt sang string trước khi tạo JSON**, rồi parse ngược từ string.

### 3.2. So sánh các miền số thường gặp

| Kiểu / giới hạn | Miền giá trị liên quan | Đặc điểm khi tích hợp |
| --- | --- | --- |
| Số nguyên 32 bit có dấu | −2,147,483,648 đến 2,147,483,647 | Phổ biến trong SDK và hệ thống cũ; dễ tràn khi ID lớn |
| JavaScript Number (số nguyên an toàn) | −9,007,199,254,740,991 đến +9,007,199,254,740,991 | An toàn cho mọi số nguyên trong khoảng; ngoài khoảng cần xét cách biểu diễn |
| Số nguyên 64 bit có dấu (*int64*) | −9,223,372,036,854,775,808 đến +9,223,372,036,854,775,807 | Chứa nhiều ID, bộ đếm và số nguyên lớn hơn ngưỡng Number an toàn |
| Số nguyên 64 bit không dấu (*uint64*) | 0 đến 18,446,744,073,709,551,615 | Lớn hơn cả miền dương của int64 |
| BigInt / BigInteger | Độ chính xác tùy ý, bị giới hạn bởi tài nguyên và chính sách ứng dụng | Giữ số nguyên rất lớn, cần quy ước rõ khi trao đổi JSON |
| SQL DECIMAL/NUMERIC | Phụ thuộc hệ quản trị và khai báo precision/scale | Thích hợp khi cần số thập phân chính xác hoặc số nguyên vượt BIGINT |

Một **int64 hợp lệ** có thể vượt xa miền **Number an toàn**. Ngay cả khi mã nguồn server, schema API hoặc database đều ghi **int64**, điều đó **không tự bảo đảm** client trình duyệt nhận được số nguyên chính xác.

### 3.3. “Số nguyên” không đồng nghĩa với “số thực chính xác”

Đây là hai bài toán có liên quan nhưng không giống nhau:

- **Số nguyên lớn:** vấn đề nằm ở giới hạn chữ số chính xác hoặc phạm vi của kiểu biểu diễn, ví dụ ID **9007199254740993**.
- **Số thập phân:** phần lớn phân số thập phân như **0.1** không có biểu diễn hữu hạn trong binary64; phép tính có thể xuất hiện sai số dù số rất nhỏ.

~~~javascript
console.log(0.1 + 0.2 === 0.3);
// false
~~~

Với tiền, tỷ giá và đại lượng cần tính toán chính xác, phải chọn **đơn vị nhỏ nhất** dạng số nguyên được bảo toàn hoặc **kiểu thập phân chính xác**. Đổi mọi số thành BigInt không tự giải quyết phép tính với phần thập phân; BigInt **không biểu diễn phân số**.

## 4. Ví dụ tích hợp: định danh, tiền, bộ đếm và thời gian

Giả sử hệ thống thanh toán A phát sự kiện sang cổng API, ứng dụng web, dịch vụ đối soát B và kho dữ liệu.

~~~json
{
  "eventId": "9007199254740993",
  "accountId": "18446744073709551615",
  "amountMinorUnits": "12500000000000001",
  "currency": "VND",
  "revision": "9223372036854775807",
  "occurredAt": "2026-11-27T09:30:00Z"
}
~~~

Trong hợp đồng ví dụ này, các trường số nguyên lớn được mã hóa thành **chuỗi thập phân** để truyền an toàn qua cả client JavaScript.

| Trường | Ý nghĩa | Cách xử lý khuyến nghị |
| --- | --- | --- |
| **eventId** | Định danh sự kiện, có thể rất dài | Coi là chuỗi/ID opaque; không thực hiện phép cộng, trừ |
| **accountId** | Mã tài khoản trong miền uint64 | Truyền nguyên vẹn dưới dạng string; validate theo miền được công bố |
| **amountMinorUnits** | Số lượng đơn vị tiền nhỏ nhất | Parse bằng BigInt/BigInteger hoặc Decimal phù hợp; định nghĩa đơn vị theo currency |
| **revision** | Bộ đếm phiên bản tăng dần | Parse số nguyên chính xác để so sánh/thực hiện kiểm tra đồng thời |
| **occurredAt** | Thời điểm xảy ra sự kiện | Dùng chuỗi thời gian có múi giờ rõ ràng theo RFC 3339/ISO 8601 thay cho số nanosecond không an toàn |

**Lưu ý:** đây là một **hợp đồng ví dụ**, không phải quy tắc toàn cầu cho mọi API. Một dịch vụ chỉ có các client hỗ trợ int64 chính xác có thể chọn JSON number. Nhưng một hợp đồng dùng chung cho web, backend và nhiều ngôn ngữ nên thiết kế theo **nền tảng có nguy cơ mất dữ liệu**.

Cũng không nên mặc định mọi mã định danh là số nguyên. ID có thể có tiền tố, số 0 ở đầu, dấu gạch nối hoặc thay đổi định dạng về sau. Nếu không cần phép tính số học, **kiểu string là biểu diễn tự nhiên và bền vững hơn cho ID**.

## 5. Quyết định: JSON number hay chuỗi thập phân?

### 5.1. JSON number khi nào phù hợp?

Ví dụ:

~~~json
{
  "pageSize": 50,
  "retryCount": 3,
  "activeItemCount": 1200
}
~~~

Các giá trị này có miền nhỏ, được ràng buộc cụ thể và có thể được xử lý chính xác trên những nền tảng thông dụng. JSON number đơn giản, thuận tiện cho validation và phép tính trực tiếp.

**Chỉ chọn JSON number cho số nguyên lớn khi** đã xác nhận mọi bên trong chuỗi tích hợp, bao gồm parser, SDK, middleware, database và công cụ vận hành, giữ chính xác toàn bộ miền giá trị. Không nên suy ra điều đó chỉ từ nhãn **format: int64** trong tài liệu.

### 5.2. Chuỗi thập phân cho số nguyên lớn

Ví dụ:

~~~json
{
  "orderId": "9007199254740993",
  "version": "9223372036854775807"
}
~~~

Khi dùng chuỗi thập phân có quy tắc nhất quán, client nhận đúng từng ký tự và có thể tự chọn kiểu số nguyên chính xác nếu cần tính toán. Đổi lại, phải có **validation về cú pháp và phạm vi**, đồng thời không được so sánh thứ tự số bằng phép so sánh chuỗi thông thường.

**Đề xuất quy ước chuỗi số nguyên có dấu ở hệ thập phân:**

- Chỉ sử dụng chữ số ASCII **0–9** và có thể có một dấu **-** đứng đầu.
- Cho phép **"0"** nhưng không cho phép **"-0"**, **"+0"**, **"00"**, **"01"** hay **"-01"** trong dạng chuẩn.
- Không dùng dấu phân cách hàng nghìn, khoảng trắng, dấu phẩy thập phân hoặc ký hiệu mũ.
- Xác định rõ giá trị min/max và số chữ số tối đa.
- Parse bằng kiểu nguyên chính xác; định dạng đầu ra trở lại dạng chuẩn.
- Với ID opaque, áp dụng quy ước ID riêng: **"00123"** có thể là ID hợp lệ khác **"123"**, nên không tự chuẩn hóa nếu hợp đồng không yêu cầu.

Bảng minh họa:

| Giá trị trên wire | Nếu trường là chuỗi số nguyên chuẩn | Nếu trường là ID opaque |
| --- | --- | --- |
| **"0"** | Hợp lệ nếu miền cho phép 0 | Hợp lệ nếu quy tắc ID cho phép |
| **"-12"** | Hợp lệ nếu miền có số âm | Tùy quy ước ID |
| **"00012"** | Không hợp lệ do số 0 ở đầu | Có thể hợp lệ và phải giữ nguyên |
| **"1e6"** | Không hợp lệ theo quy ước chuỗi thập phân này | Có thể là mã ký tự bình thường |
| **"9223372036854775808"** | Sai nếu trường giới hạn ở int64 có dấu | Có thể hợp lệ nếu miền ID cho phép |

### 5.3. Bảng lựa chọn ngắn

| Nhu cầu | Biểu diễn wire thường phù hợp | Điều phải định nghĩa thêm |
| --- | --- | --- |
| Số đếm nhỏ, chắc chắn trong miền an toàn | JSON number | min/max, integer, giới hạn nghiệp vụ |
| Số nguyên lớn xuyên nền tảng | JSON string thập phân | signed/unsigned, phạm vi, cú pháp chuẩn |
| ID phân tán, mã đơn, token định danh | JSON string | Độ dài, ký tự hợp lệ, tính opaque, phân biệt chữ hoa/thường |
| Tiền theo đơn vị nhỏ nhất | JSON string thập phân nếu có thể vượt miền an toàn | currency, đơn vị, chiều âm/dương, quy tắc làm tròn khi chuyển đổi |
| Tiền/thước đo có phần thập phân chính xác | JSON string thập phân với quy tắc scale hoặc cấu trúc amount/scale | precision, scale, rounding, giới hạn |
| Mốc thời gian cần múi giờ và độ chính xác cao | Chuỗi RFC 3339 với độ chính xác được thống nhất | UTC/offset, số chữ số phần giây, múi giờ, quy tắc chuẩn hóa |
| Phiên bản dùng cho optimistic locking | ETag opaque hoặc chuỗi số nguyên chính xác | Cách so sánh, tính đơn điệu, xung đột cập nhật |

Quyết định về biểu diễn wire cần đứng trong **hợp đồng API**, không chỉ trong chú thích kiểu dữ liệu của backend.

## 6. Ví dụ mất chính xác qua một vòng JSON

### 6.1. Lỗi bắt đầu trước khi kiểm tra nghiệp vụ

~~~javascript
const source = '{"id":9007199254740993}';
const parsed = JSON.parse(source);

console.log(parsed.id);
// 9007199254740992

console.log(JSON.stringify(parsed));
// {"id":9007199254740992}
~~~

Dù nguồn phát đã viết đúng số, một lần parse bằng **Number** rồi serialize có thể làm giá trị đổi. Nếu dịch vụ chuyển tiếp nhận JSON rồi gửi lại JSON, lỗi này có thể xuất hiện mà không có phép toán nào trong nghiệp vụ.

Không thể sửa bằng cách gọi **BigInt(parsed.id)** sau đó: giá trị đã bị làm tròn ở **parsed.id**. Khi đó BigInt chỉ chuyển **giá trị sai** sang kiểu có độ chính xác cao hơn.

~~~javascript
const damaged = JSON.parse('{"id":9007199254740993}').id;
console.log(BigInt(damaged).toString());
// "9007199254740992" — dữ liệu gốc không thể khôi phục
~~~

### 6.2. Đúng: nhận chuỗi, xác thực, parse bằng BigInt

~~~json
{
  "id": "9007199254740993"
}
~~~

~~~javascript
const payload = JSON.parse('{"id":"9007199254740993"}');
const id = BigInt(payload.id);

console.log(id === 9007199254740993n);
// true

const wire = JSON.stringify({ id: id.toString() });
console.log(wire);
// {"id":"9007199254740993"}
~~~

Luồng này bảo toàn chữ số. Tuy nhiên, **BigInt(...)** có thể chấp nhận một số dạng chuỗi khác ngoài quy ước hợp đồng. Vì vậy trong API thực tế nên **kiểm tra cú pháp bằng quy tắc đã công bố trước khi parse**, rồi **kiểm tra miền giá trị**.

### 6.3. Sai lầm khi so sánh chuỗi số

~~~javascript
console.log("20" > "100");
// true: so sánh từ điển, không phải giá trị số

console.log(BigInt("20") > BigInt("100"));
// false
~~~

Nếu số cần **sắp xếp theo giá trị**, so sánh bằng số nguyên chính xác ở backend hoặc client. Nếu chỉ dùng làm **ID**, không nên suy ra thứ tự hay tính liên tục từ các chữ số trong ID.

## 7. Kiểm tra cú pháp và phạm vi bằng JavaScript/TypeScript

Ví dụ dưới đây nhận một **chuỗi số nguyên có dấu theo dạng chuẩn**, trong miền **int64**. Giá trị đầu ra là **BigInt**, giúp giữ nguyên số mà không phụ thuộc miền an toàn của Number.

~~~typescript
const MIN_INT64 = -(1n << 63n);
const MAX_INT64 = (1n << 63n) - 1n;

// "0" hoặc số nguyên khác 0, tùy chọn dấu âm.
// Loại bỏ -0, +1, 01, -01, số mũ, khoảng trắng...
const CANONICAL_INTEGER = /^(0|-?[1-9][0-9]*)$/;

function parseInt64String(input: unknown): bigint {
  if (typeof input !== "string") {
    throw new Error("expected_decimal_string");
  }

  // int64 có dấu dài tối đa 20 ký tự, kể cả dấu âm.
  if (input.length === 0 || input.length > 20 ||
      !CANONICAL_INTEGER.test(input)) {
    throw new Error("invalid_integer_syntax");
  }

  const value = BigInt(input);
  if (value < MIN_INT64 || value > MAX_INT64) {
    throw new Error("integer_out_of_range");
  }

  return value;
}

const largest = parseInt64String("9223372036854775807");
console.log(largest.toString());
// "9223372036854775807"

// Các trường hợp sai:
// parseInt64String("9223372036854775808");  // vượt max int64
// parseInt64String("-9223372036854775809"); // dưới min int64
// parseInt64String("0005");                 // không chuẩn
// parseInt64String(9223372036854775807);    // không phải string
~~~

Lưu ý: hàm này dành cho **một kiểu trường cụ thể**. Không dùng cùng quy tắc cho ID opaque nếu ID cho phép số 0 ở đầu hoặc ký tự khác chữ số.

Nếu hợp đồng là **uint64**, miền cần kiểm tra là:

~~~text
MIN_UINT64 = 0
MAX_UINT64 = 18446744073709551615
~~~

Khi chuyển đổi **BigInt → Number**, chỉ làm nếu đã kiểm tra **giá trị nằm trong miền số nguyên an toàn**, nếu không hãy giữ BigInt hoặc string:

~~~javascript
function toSafeNumber(value) {
  if (value < BigInt(Number.MIN_SAFE_INTEGER) ||
      value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("unsafe_number_conversion");
  }
  return Number(value);
}
~~~

**Không sử dụng** **parseInt(...)** hoặc **Number(...)** để chuyển chuỗi số nguyên lớn sang Number rồi mới kiểm tra, vì thông tin có thể đã mất ở bước chuyển đầu tiên.

## 8. Khác biệt giữa các ngôn ngữ và thư viện

| Nền tảng | Kiểu/đường parse thường gặp | Nguy cơ chính | Cách xử lý |
| --- | --- | --- | --- |
| JavaScript/TypeScript | JSON number → **Number** | Mất chính xác ở ngoài miền safe integer | Truyền string và dùng **BigInt**/thư viện số nguyên chính xác |
| Java | **int**, **long**, **BigInteger** | Tràn int/long, chọn DTO quá hẹp | Chọn **BigInteger** nếu vượt long; kiểm tra miền rồi mới ép kiểu |
| Python | **int** tùy ý khi json parser đọc token nguyên | Bản thân Python đọc đúng nhưng có thể gửi JSON number cho client không an toàn | Phân biệt JSON wire và kiểu Python; xuất string nếu hợp đồng yêu cầu |
| Go | **int64**, **uint64**, **math/big.Int** | Decode JSON vào **map[string]any** có thể cho number dạng float64 | Dùng struct với kiểu phù hợp, **json.Number/UseNumber**, hoặc string theo hợp đồng |
| C#/.NET | **int**, **long**, **BigInteger**, **decimal** | Giới hạn kiểu và chuyển đổi qua JavaScript/DTO | Khai báo kiểu chính xác, kiểm tra miền, cấu hình serialize tương thích |
| SQL | **INTEGER**, **BIGINT**, **DECIMAL/NUMERIC** | Giới hạn cột, lỗi chèn dữ liệu, ép kiểu ngầm | Khớp schema dữ liệu với miền API và kiểm thử giá trị ranh giới |

### 8.1. Backend có kiểu lớn vẫn có thể phát dữ liệu không an toàn

Một API Java có trường **long transactionId** có thể serialize thành:

~~~json
{
  "transactionId": 9223372036854775807
}
~~~

Đây là JSON hợp lệ. Java có thể giữ đúng giá trị, nhưng client JavaScript dùng **JSON.parse** thông thường có thể làm tròn. Nhãn **long** trong code Java không tự bảo vệ client khác. Nếu hợp đồng dùng chung đã chọn string, response nên là:

~~~json
{
  "transactionId": "9223372036854775807"
}
~~~

### 8.2. Python không đảm bảo an toàn cho client JavaScript

Python thường đọc token JSON số nguyên thành **int** chính xác:

~~~python
import json

data = json.loads('{"id":9007199254740993}')
assert data["id"] == 9007199254740993

# Vẫn phát JSON number nếu không có quy tắc wire riêng:
print(json.dumps(data))
# {"id": 9007199254740993}

# Theo hợp đồng string:
data["id"] = str(data["id"])
print(json.dumps(data))
# {"id": "9007199254740993"}
~~~

Tính chính xác trong bộ nhớ Python là cần thiết nhưng **không đủ** cho tính tương thích toàn chuỗi.

### 8.3. Go và map dữ liệu động

Trong Go, khi decode JSON number vào một giá trị **interface{} / any** mặc định qua **encoding/json**, số thường trở thành **float64**. Đây là rủi ro đáng kể nếu proxy hoặc dịch vụ xử lý JSON qua map động. Có thể dùng **Decoder.UseNumber** để giữ chữ số dạng **json.Number**, rồi parse có kiểm tra bằng **strconv** hoặc **math/big**; hoặc dùng DTO có trường string/int64 cụ thể theo hợp đồng.

Bất kể ngôn ngữ nào, hãy tránh kiểu trung gian có độ chính xác thấp hơn miền giá trị của dữ liệu.

## 9. Mô tả bằng OpenAPI và JSON Schema

### 9.1. JSON number với giới hạn an toàn đã công bố

Nếu một trường số đếm luôn nằm trong miền an toàn, có thể khai báo là integer với giới hạn:

~~~yaml
type: integer
minimum: 0
maximum: 9007199254740991
description: Số đếm không âm, nằm trong miền an toàn của JavaScript Number.
example: 1000
~~~

Bộ kiểm tra schema vẫn cần hoạt động trên giá trị chưa bị biến đổi sai. Nếu luồng dữ liệu có thể bị làm tròn **trước khi validate**, chỉ kiểm tra min/max không giúp khôi phục số ban đầu.

### 9.2. Chuỗi số nguyên lớn trong OpenAPI 3.1

Ví dụ một hợp đồng response/sự kiện cho phép ID dạng chuỗi, phiên bản int64 và số đơn vị tiền lớn. Hợp đồng bên dưới dùng **string** trên wire, không dùng **type: integer** cho các trường này:

~~~yaml
openapi: 3.1.0
info:
  title: Integration Ledger API
  version: 1.0.0
components:
  schemas:
    LedgerEvent:
      type: object
      additionalProperties: false
      required:
        - eventId
        - revision
        - amountMinorUnits
        - currency
      properties:
        eventId:
          type: string
          minLength: 1
          maxLength: 64
          description: ID opaque; không parse sang number.
          examples:
            - "9007199254740993"
        revision:
          type: string
          pattern: '^(0|[1-9][0-9]*)$'
          maxLength: 19
          description: Chuỗi số nguyên không âm, giới hạn trong signed int64.
          examples:
            - "9223372036854775807"
        amountMinorUnits:
          type: string
          pattern: '^(0|-?[1-9][0-9]*)$'
          maxLength: 40
          description: Số đơn vị tiền nhỏ nhất; miền giá trị do nghiệp vụ quy định.
          examples:
            - "12500000000000001"
        currency:
          type: string
          pattern: '^[A-Z]{3}$'
          examples:
            - VND
~~~

**Giới hạn của schema trên:** pattern và **maxLength** chỉ chặn cú pháp/độ dài, **không chứng minh** một chuỗi số nằm trong miền int64. Chuỗi **"9999999999999999999"** có 19 chữ số và khớp pattern nhưng lớn hơn **9223372036854775807**. Dịch vụ phải parse chính xác và kiểm tra **min/max** ở tầng nghiệp vụ hoặc sử dụng validator tùy biến phù hợp. Tương tự, **currency** đúng ba chữ cái chưa đồng nghĩa mã tiền hợp lệ; cần kiểm tra danh mục mã tiền được hỗ trợ.

**format: int64** khi đi cùng **type: integer** trong OpenAPI là thông tin định dạng cho công cụ sinh client. Nó **không thay đổi** kiểu JSON number thành chuỗi và **không bắt buộc** mọi client dùng BigInt. Với chuỗi số nguyên lớn, hãy khai báo **type: string** và ràng buộc rõ, rồi kiểm tra SDK sinh ra có giữ kiểu string hay không.

### 9.3. Hợp đồng phải nói cả về giá trị, không chỉ kiểu

Mô tả tốt cho một trường lớn nên nêu:

- Kiểu wire: JSON string, cơ số 10, không ký hiệu mũ hoặc dấu phân tách.
- Signed/unsigned, ranh giới chính xác, có cho phép 0 và số âm hay không.
- Đơn vị nghiệp vụ, chẳng hạn **minor units**, số phần tử hoặc số nanosecond.
- Có phải **ID opaque** không; nếu đúng, client không suy ra thứ tự số.
- Biểu diễn sai sẽ trả mã lỗi nào, phản hồi có chứa path/mã lỗi ổn định không.
- Cách cập nhật phiên bản và chính sách tương thích với client cũ.

Không ghi mơ hồ “64-bit ID” trong tài liệu rồi trông chờ mỗi nhóm tự chọn kiểu tương thích.

## 10. Tiền, thời gian, ID và số phiên bản: bốn vấn đề khác nhau

### 10.1. Tiền và các đơn vị nhỏ nhất

Khi biểu diễn số tiền bằng **amountMinorUnits**, cần xác định đơn vị nhỏ nhất theo **currency** và quy tắc của hệ thống thanh toán. Chẳng hạn với một hợp đồng quy định 1 đơn vị là 1 đồng VND, giá trị **"125000"** có nghĩa **125.000 VND**. Với đồng tiền khác, số chữ số thập phân và đơn vị có thể khác. Không tự suy ra một hệ số nhân chung cho mọi loại tiền.

Ví dụ:

~~~json
{
  "currency": "VND",
  "amountMinorUnits": "125000"
}
~~~

Nếu tổng tiền có thể vượt miền Number an toàn, parse **amountMinorUnits** bằng BigInt hoặc kiểu decimal chính xác. Khi tính tiền có phép chia, thuế hay tỷ giá, phải quy định **precision/scale và làm tròn**, không chỉ đổi các số nguyên sang BigInt. Một kết quả tiền không thể làm tròn tùy tiện ở từng dịch vụ.

### 10.2. Thời gian: mili giây có thể an toàn, nano giây có thể không

Giá trị Unix timestamp tính bằng **mili giây** trong thời đại hiện tại thường ở bậc **10^12**, vẫn nhỏ hơn **2^53 − 1**. Nhưng timestamp tính bằng **nano giây** thường ở bậc **10^18**, vượt miền Number an toàn.

~~~json
{
  "occurredAt": "2026-11-27T09:30:00.123456789Z"
}
~~~

Một chuỗi RFC 3339 thể hiện rõ thời điểm và độ chính xác được gửi. Tuy nhiên, **nhiều thư viện thời gian mặc định chỉ giữ mili giây hoặc micro giây**; parse một chuỗi có chín chữ số phần giây không có nghĩa backend mặc nhiên lưu đủ chín chữ số. Hợp đồng cần định nghĩa độ phân giải chấp nhận được và kiểm tra thư viện thật sự bảo toàn.

Nếu API dùng **epochNanoseconds** làm số nguyên, nên truyền dưới dạng chuỗi thập phân và xác định quy tắc tính epoch, múi giờ, phạm vi và kiểu parse.

### 10.3. ID: thường không phải số để làm toán

Giả sử hai định danh:

~~~json
{
  "customerId": "000123",
  "relatedCustomerId": "123"
}
~~~

Nếu ID là opaque, đây có thể là **hai giá trị khác nhau**. Chuyển cả hai sang số 123 sẽ mất thông tin và có thể làm sai ánh xạ đối tượng. Cũng không nên dùng ID để tính khoảng cách, dự đoán ID tiếp theo hoặc xếp thứ tự nghiệp vụ trừ khi hợp đồng tuyên bố rõ.

ID lớn còn liên quan trực tiếp đến **an toàn truy cập**: làm tròn ID trước khi so sánh quyền hoặc khi tạo đường dẫn tài nguyên có thể dẫn đến truy vấn nhầm đối tượng. Nên dùng chuỗi nguyên vẹn tại tất cả lớp phân quyền, cache key và truy xuất dữ liệu.

### 10.4. Version, sequence và optimistic concurrency

Trường phiên bản tăng dần như **revision** là số có ý nghĩa thứ tự. Nếu bị làm tròn, hai phiên bản khác nhau có thể bị xem là giống nhau; kiểm tra thay đổi đồng thời có thể thất bại.

Trong HTTP, có thể dùng **ETag** như một giá trị opaque và gửi điều kiện qua **If-Match**:

~~~http
GET /v1/accounts/acc_42 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "rev-9223372036854775807"
Content-Type: application/json

{
  "accountId": "acc_42",
  "revision": "9223372036854775807"
}
~~~

~~~http
PATCH /v1/accounts/acc_42 HTTP/1.1
If-Match: "rev-9223372036854775807"
Content-Type: application/json

{
  "displayName": "Khách hàng An"
}
~~~

Ví dụ ETag trên chỉ minh họa. **ETag không bắt buộc chứa version** và client nên xem nó như token opaque, không tự parse hay tăng phiên bản. Khi tiền điều kiện không khớp, máy chủ có thể trả **412 Precondition Failed** theo semantics HTTP.

## 11. Những đường chuyển đổi âm thầm gây sai dữ liệu

### 11.1. Đi qua gateway, SDK hoặc hệ thống log

Một gateway có thể đọc body thành map động, chèn thêm trường rồi serialize lại. Nếu bước đầu dùng binary64, số lớn đã thay đổi. Tương tự, bảng tính, hệ thống phân tích, message consumer hoặc công cụ ETL có thể tự suy kiểu số và làm mất chữ số.

Cần kiểm thử **vòng lặp qua các thành phần trung gian**, không chỉ gọi trực tiếp server.

### 11.2. Ép kiểu số hẹp và tràn

Một giá trị nằm trong uint64 nhưng vượt int64 như **18446744073709551615** không thể biểu diễn bằng **signed int64**. Tùy ngôn ngữ hoặc framework, ép kiểu có thể trả lỗi, tràn hoặc cho kết quả không mong muốn.

Chỉ ép kiểu sau khi đã kiểm tra miền. Đừng cắt bớt chữ số, làm tròn hoặc áp dụng modulo để “cho vừa” phạm vi nếu hợp đồng không định nghĩa cách xử lý.

### 11.3. Chuỗi số nguyên không chuẩn

Các giá trị sau cần quyết định rõ có được chấp nhận:

~~~json
{
  "a": "+12",
  "b": "0012",
  "c": "12.0",
  "d": "1.2e1",
  "e": " 12 ",
  "f": "-0"
}
~~~

Trong **quy ước chuỗi số nguyên chuẩn** ở phần 5, tất cả đều **bị từ chối**. Điều này giảm nhiều cách viết tương đương cho cùng giá trị, giúp kiểm tra chữ ký, so sánh chuỗi sau khi chuẩn hóa và log nhất quán.

Nếu sử dụng **JSON number** trực tiếp, cú pháp JSON có thể cho phép dạng số mũ như **1e3**, nhưng **"1e3"** vẫn chỉ là chuỗi, không tự được phép trong một trường string thập phân chuẩn.

### 11.4. Thứ tự so sánh và phân trang

Sắp xếp chuỗi số theo thứ tự chữ cái sẽ cho kết quả khác sắp xếp số. Nếu các khóa phân trang có ý nghĩa thứ tự số, hãy so sánh bằng số nguyên chính xác hoặc dùng dạng khóa có quy tắc thứ tự đã thiết kế từ trước.

Trong API phân trang, đừng dùng so sánh chuỗi ID làm thay thế cho so sánh số chỉ vì ID chứa toàn chữ số. Với ID opaque, hãy dùng cursor do server tạo và định nghĩa rõ thứ tự phân trang.

### 11.5. Dữ liệu quá dài hoặc cực lớn

Dùng chuỗi không có nghĩa là cho phép mọi độ dài. Một request chứa hàng triệu chữ số có thể tiêu tốn CPU/bộ nhớ khi parse thành BigInt. Nên:

- Giới hạn độ dài **trước khi parse**.
- Giới hạn phạm vi theo kiểu nghiệp vụ, ví dụ signed int64 hoặc uint64.
- Giới hạn dung lượng request chung, kích thước message và tốc độ xử lý theo chính sách hệ thống.
- Trả lỗi rõ ràng khi chuỗi không đúng cú pháp hoặc vượt phạm vi.

Đây vừa là kiểm tra dữ liệu vừa là quyết định về **độ tin cậy và hiệu năng** của API tích hợp.

## 12. Chuyển từ trường số cũ sang chuỗi mới mà vẫn tương thích

Giả sử API phiên bản đầu trả:

~~~json
{
  "orderId": 12345
}
~~~

Các ứng dụng cũ mặc định **orderId** là JSON number. Khi hệ thống chuyển sang ID 64 bit lớn, sửa âm thầm thành **"orderId": "9007199254740993"** trong cùng hợp đồng có thể làm client cũ lỗi vì **đã đổi kiểu JSON**. Ngược lại, giữ kiểu number nhưng tăng miền giá trị có thể khiến client JavaScript **chạy tiếp mà sai dữ liệu**. Cả hai đều là thay đổi ảnh hưởng tương thích.

Một lộ trình có thể là:

1. **Kiểm kê client và luồng dữ liệu:** xác định SDK, gateway, ứng dụng web, ETL, lưu trữ và các bộ parser có hỗ trợ int64/BigInt hay không.
2. **Định nghĩa hợp đồng mới:** công bố **orderId** dạng chuỗi thập phân, miền giá trị và quy ước ID trong phiên bản API mới hoặc trường mới có tên rõ ràng.
3. **Hỗ trợ giai đoạn chuyển tiếp nếu cần:** ví dụ thêm **orderIdText** dạng string trong response cũ để client di chuyển dần, trong khi không phát giá trị mất chính xác vào trường số cũ. Phải quy định rõ trường nào là nguồn chuẩn và chính sách giới hạn giá trị cũ.
4. **Chuyển đổi client:** sửa DTO, so sánh ID, cache key, URL, log, schema và kiểm thử. Thay đổi một trường JSON mà không sửa các đường dùng dữ liệu có thể chưa giải quyết được lỗi.
5. **Giám sát và loại bỏ nhánh cũ theo chính sách phiên bản:** đo việc dùng phiên bản cũ, công bố thời hạn chuyển đổi và chỉ ngừng hỗ trợ theo cam kết tương thích.

Nếu dữ liệu hiện tại đã bị làm tròn, **chuyển kiểu sang string không tự phục hồi ID gốc**. Phải đối chiếu với nguồn dữ liệu chính xác đáng tin cậy để phát hiện và sửa sai.

### 12.1. Kiểu số trong đường dẫn và query parameter

Giá trị trên URL vốn ở dạng **văn bản**, ví dụ:

~~~http
GET /v1/transactions/9007199254740993 HTTP/1.1
~~~

Server nên kiểm tra path ID như chuỗi theo quy tắc định danh. Client **không cần và không nên** chuyển ID path thành Number trước khi ghép URL. Tương tự, query parameter dùng biểu diễn văn bản và phải được parse theo hợp đồng, không suy ra từ cách framework gắn kiểu mặc định.

## 13. Phản hồi lỗi và kiểm soát độ chính xác

Khi client gửi sai biểu diễn hoặc vượt phạm vi, API nên trả mã lỗi có thể xử lý bằng máy. Ví dụ endpoint yêu cầu **revision** dạng chuỗi số nguyên trong miền int64 nhưng nhận:

~~~json
{
  "revision": "9223372036854775808"
}
~~~

Một phản hồi mẫu:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-integer",
  "title": "Giá trị số nguyên không hợp lệ",
  "status": 422,
  "errors": [
    {
      "path": "/revision",
      "code": "integer_out_of_range",
      "message": "revision phải nằm trong khoảng 0..9223372036854775807."
    }
  ]
}
~~~

Trường **errors** là phần mở rộng của API ví dụ, không phải trường bắt buộc trong chuẩn Problem Details. HTTP **400** hoặc **422** là lựa chọn tùy quy ước lỗi của dịch vụ; quan trọng là **nhất quán và được tài liệu hóa**.

Nên tách rõ các lỗi:

- **expected_decimal_string:** truyền JSON number thay vì string.
- **invalid_integer_syntax:** có dấu cộng, số 0 đầu, khoảng trắng, số mũ hoặc ký tự khác quy tắc.
- **integer_out_of_range:** chuỗi đúng cú pháp nhưng vượt miền đã công bố.
- **unsafe_number_conversion:** một thành phần nội bộ cố chuyển số ngoài miền an toàn sang Number.
- **unsupported_currency_or_unit:** số nguyên đúng nhưng thiếu hoặc sai quy tắc đơn vị nghiệp vụ.

Trong nhật ký và telemetry, nếu cần ghi giá trị phục vụ truy vết thì **giữ dạng string chính xác**; tránh cho hệ thống log tự ép thành float. Với thông tin định danh hoặc tài chính nhạy cảm, áp dụng giới hạn ghi log/redaction và quyền truy cập phù hợp.

## 14. Ma trận kiểm thử liên nền tảng

Một API nhận chuỗi **revision** không âm, tối đa **int64 signed**, nên có tối thiểu các trường hợp sau. Với từng trường hợp, kiểm tra **body JSON thô**, đối tượng sau parse, dữ liệu lưu trữ và JSON trả về sau một vòng ghi/đọc.

| # | Đầu vào của **revision** | Kỳ vọng |
| --- | --- | --- |
| 1 | **"0"** | Hợp lệ, giá trị 0 |
| 2 | **"1"** | Hợp lệ |
| 3 | **"2147483647"** | Hợp lệ; ranh giới max int32 |
| 4 | **"2147483648"** | Hợp lệ; lớn hơn int32 nhưng vẫn trong int64 |
| 5 | **"9007199254740991"** | Hợp lệ; đúng ngưỡng Number safe |
| 6 | **"9007199254740992"** | Hợp lệ dưới dạng string; ngoài miền Number safe |
| 7 | **"9007199254740993"** | Hợp lệ dưới dạng string; phải phân biệt với dòng 6 |
| 8 | **"9223372036854775807"** | Hợp lệ; max int64 |
| 9 | **"9223372036854775808"** | Từ chối: vượt max int64 |
| 10 | **"-1"** | Từ chối: revision chỉ cho phép không âm |
| 11 | **"01"** | Từ chối: không chuẩn vì số 0 đầu |
| 12 | **"-0"** | Từ chối: không chuẩn |
| 13 | **"1e3"** | Từ chối: chuỗi số mũ |
| 14 | **"1.0"** | Từ chối: có dấu thập phân |
| 15 | **" 12 "** | Từ chối: có khoảng trắng |
| 16 | **""** hoặc **null** | Từ chối: rỗng/không đúng kiểu |
| 17 | JSON number **9007199254740993** | Từ chối: sai kiểu wire trước khi chạm tới Number |
| 18 | JSON Boolean **true** | Từ chối: sai kiểu |
| 19 | **"9999999999999999999999999999"** | Từ chối: vượt phạm vi hoặc độ dài |
| 20 | Hai lần truyền qua gateway với giá trị **"9007199254740993"** | Phải giữ nguyên chuỗi sau parse/serialize, không biến thành **"9007199254740992"** |

Bổ sung các bộ kiểm thử tương tự cho **uint64**, số tiền có dấu, ID opaque và timestamp độ chính xác nano. Đừng dùng chính Number của JavaScript để tạo **giá trị kỳ vọng** cho test số nguyên lớn, vì test oracle cũng có thể đã bị làm tròn. Nên dùng **chuỗi literal** hoặc BigInt.

### 14.1. Ba bài kiểm thử đối chiếu

**A. Va chạm ID:** tạo hai đối tượng có ID **"9007199254740992"** và **"9007199254740993"**. Sau khi đi qua API và cache, chúng phải vẫn là **hai khóa khác nhau**.

**B. Sắp xếp phiên bản:** xác nhận **"100"** lớn hơn **"20"** bằng so sánh số nguyên chính xác; không so sánh chuỗi từ điển.

**C. Chuyển tiếp qua SDK và gateway:** đưa **"9223372036854775807"** qua JS SDK → HTTP gateway → Java/Go service → message queue → Python consumer → API response. Ở mọi chặng, chuỗi và ý nghĩa số phải được giữ nguyên. Nếu một chặng chuyển thành JSON number, phải xác minh miền an toàn hoặc coi là lỗi hợp đồng.

## 15. Câu hỏi quyết định khi thiết kế API

Trước khi công bố một trường có kiểu số, nhóm tích hợp nên trả lời:

1. **Giá trị này dùng làm phép tính hay chỉ để định danh?** Nếu là ID, ưu tiên chuỗi opaque.
2. **Miền giá trị hiện tại và tương lai lớn nhất là bao nhiêu?** Xét 32 bit, 53 bit an toàn, 64 bit có dấu/không dấu và mở rộng tương lai.
3. **Có client JavaScript hoặc lớp trung gian dùng Number không?** Nếu có, số nguyên lớn nên dùng string trên wire.
4. **Dữ liệu có phần thập phân hoặc đơn vị tiền/thời gian không?** Xác định scale, precision, rounding và múi giờ.
5. **Schema có mô tả đúng kiểu JSON trên đường truyền không?** Phân biệt **type: integer** và **type: string**; không dựa vào mỗi **format: int64**.
6. **Có kiểm tra cú pháp, miền và độ dài trước khi parse không?** Không để tràn kiểu hoặc tiêu tốn tài nguyên không giới hạn.
7. **Có chuyển đổi nào qua Number/float64 hoặc ép kiểu ngầm không?** Kiểm tra cả gateway, log, ETL, SDK và database.
8. **Nếu đổi wire type hoặc mở rộng miền số, client cũ xử lý thế nào?** Lập kế hoạch phiên bản và migration.
9. **Đã có test sát ranh giới và test round-trip chưa?** Đặc biệt kiểm tra các số liền nhau quanh **2^53** và hai đầu **int64/uint64**.

## 16. Ghi nhớ

- JSON **number** không cam kết mọi runtime sẽ giữ đúng số nguyên 64 bit; mỗi runtime và parser có miền hỗ trợ riêng.
- JavaScript **Number.MAX_SAFE_INTEGER = 9007199254740991**. Số **9007199254740993** có thể bị đọc thành **9007199254740992**, và dữ liệu mất ở bước parse không thể phục hồi bằng cách ép sang BigInt.
- **BigInt/BigInteger** hỗ trợ số nguyên lớn trong bộ nhớ, nhưng hợp đồng JSON vẫn phải chọn kiểu biểu diễn. Dùng **chuỗi thập phân** là một cách phổ biến, rõ ràng và dễ kiểm soát khi tích hợp đa nền tảng.
- **ID, số tiền, version và timestamp** có ngữ nghĩa khác nhau. Không dùng một lựa chọn kiểu chỉ vì chúng đều chứa chữ số.
- **OpenAPI, validation, SDK và database** phải cùng tuân theo hợp đồng về kiểu wire, phạm vi và đơn vị. Với số nguyên lớn, hãy kiểm thử đường đi đầy đủ qua các nền tảng để bảo đảm không mất chữ số.

Một hợp đồng API tốt không dừng ở chữ **integer**: nó định nghĩa **một giá trị nguyên được biểu diễn, kiểm tra, truyền đi và diễn giải thế nào mà mọi bên vẫn nhận đúng cùng một giá trị**.
