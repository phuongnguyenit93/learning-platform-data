# Canonical JSON: biểu diễn JSON duy nhất để so sánh, băm và ký số

> **Chương:** Canonicalization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Canonical JSON – cách tạo một biểu diễn byte nhất quán từ dữ liệu JSON và sử dụng an toàn trong hệ thống có chữ ký, kiểm tra tính toàn vẹn, cache, API và các ranh giới tin cậy.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích sự khác biệt giữa hai **văn bản JSON** khác byte nhưng biểu diễn cùng cấu trúc dữ liệu, và tại sao việc chọn dạng chuẩn hữu ích khi so sánh, băm hoặc ký số.
2. Nêu các quy tắc cốt lõi của **JSON Canonicalization Scheme (JCS, RFC 8785)**: không thêm khoảng trắng, sắp xếp tên thuộc tính theo UTF-16, giữ nguyên thứ tự mảng, tuần tự hóa chuỗi/số theo quy tắc ECMAScript và tạo byte UTF-8.
3. Hiểu các điều kiện đầu vào như không có tên thuộc tính trùng, giá trị số có thể biểu diễn theo IEEE 754 binary64, Unicode hợp lệ và không tự ý Unicode-normalize.
4. Thiết kế cùng một quy trình canonicalize ở bên tạo chữ ký và bên xác minh, tránh lỗi parser disagreement, number precision, double decoding và signature confusion.
5. Phân biệt canonicalization với validation, authorization và các biện pháp chống injection tại SQL/NoSQL, shell, template, HTML hoặc prompt.
6. Viết bộ kiểm thử dựa trên byte kết quả và các trường hợp cạnh biên của JSON.

## 1. Vì sao cần Canonical JSON?

JSON cho phép nhiều cách viết ra cùng một cấu trúc. Chẳng hạn:

```json
{"customer":"Mai","quantity":2}
```

và:

```json
{
  "quantity": 2.0,
  "customer": "Mai"
}
```

Với một parser JSON thông thường, cả hai có thể cho ra object gồm `customer = "Mai"` và `quantity = 2`. Tuy vậy, **chuỗi byte của hai tài liệu khác nhau**: thứ tự property, khoảng trắng, xuống dòng và cách ghi số khác nhau. Nếu ký số hoặc băm trực tiếp những byte này, hai chữ ký/bản băm cũng sẽ khác.

**Canonical JSON** là phương pháp đưa một cấu trúc JSON hợp lệ về **một biểu diễn văn bản/byte chuẩn đã được quy ước**, sao cho những bên áp dụng cùng đặc tả nhận cùng byte kết quả cho cùng dữ liệu thuộc phạm vi hỗ trợ.

Các tình huống có ích:

- **Chữ ký số:** phía ký và phía xác minh phải tính chữ ký trên cùng thông điệp byte.
- **Hash/deduplication:** phát hiện những payload có cùng biểu diễn chuẩn dù định dạng nguồn khác nhau.
- **Audit/đối soát:** tạo dấu vân tay nhất quán cho một cấu trúc dữ liệu được quản lý.
- **Giao thức liên dịch vụ:** xác định rõ các byte được ký hoặc băm, tránh phụ thuộc tùy chọn pretty-print của từng chương trình.

Canonicalization giải quyết **vấn đề biểu diễn**; nó không xác minh rằng nội dung JSON là đúng nghiệp vụ, người gửi có quyền hay các chuỗi bên trong an toàn cho SQL và HTML.

### Mô hình hai cấp độ

```mermaid
flowchart LR
  A["JSON văn bản A<br/>thứ tự key, khoảng trắng, số"] --> PA[Parse hợp lệ]
  B["JSON văn bản B<br/>trình bày khác"] --> PB[Parse hợp lệ]
  PA --> C["Giá trị JSON<br/>theo cùng mô hình dữ liệu"]
  PB --> C
  C --> J["Canonicalize theo đặc tả chung"]
  J --> U["Byte UTF-8 chuẩn"]
  U --> H["Hash / chữ ký số / so sánh byte"]
```

Trong thực tế, parser và mô hình số/Unicode **phải tương thích với đặc tả canonicalization**. Nếu một bên đã làm tròn số lớn hoặc lặng lẽ chấp nhận property trùng, sự khác nhau có thể xảy ra trước cả bước canonicalize.

## 2. JSON chuẩn chung: JCS theo RFC 8785

“Canonical JSON” có thể là tên chung của nhiều quy ước. Khi cần hai hệ thống tương tác, phải chọn **một đặc tả cụ thể** và ghi rõ version. Một lựa chọn được chuẩn hóa là **JSON Canonicalization Scheme (JCS)** trong **RFC 8785**.

JCS xác định cách tạo byte canonical của dữ liệu JSON dựa trên các nguyên tắc:

1. Dữ liệu đầu vào phải đáp ứng các ràng buộc tương thích **I-JSON** theo yêu cầu JCS. Đặc biệt, tên property không được trùng, Unicode phải hợp lệ và dữ liệu số phải được xử lý theo mô hình biểu diễn mà JCS quy định.
2. **Không chèn khoảng trắng không cần thiết** giữa token JSON.
3. **Object:** sắp xếp tên thuộc tính theo thứ tự tăng dần của các **UTF-16 code unit**, và xử lý đệ quy các object lồng nhau.
4. **Array:** giữ nguyên thứ tự các phần tử, nhưng canonicalize object/array nằm bên trong.
5. **String và primitive:** tuần tự hóa theo quy tắc tương thích **ECMAScript**, bao gồm cách escape ký tự và biểu diễn số.
6. Chuyển chuỗi canonical thành **UTF-8 bytes** để lưu trữ, băm, ký hoặc so sánh.

Các quy tắc này tạo ra một định dạng không phụ thuộc vào việc API đã nhận JSON có bao nhiêu khoảng trắng hay tên field xuất hiện ở đâu trong object nguồn.

### Ví dụ từ hai đầu vào sang một kết quả

Đầu vào A:

```json
{
  "z": 3,
  "nested": { "b": true, "a": "x" },
  "items": [{ "y": 2, "x": 1 }, 3],
  "a": 1.0
}
```

Đầu vào B:

```json
{"items":[{"x":1,"y":2},3],"a":1,"z":3,"nested":{"a":"x","b":true}}
```

Kết quả canonical theo JCS:

```json
{"a":1,"items":[{"x":1,"y":2},3],"nested":{"a":"x","b":true},"z":3}
```

Ở đây, object gốc và object trong mảng đều được sắp xếp property; hai phần tử của `items` vẫn giữ nguyên thứ tự. `1.0` và `1` cùng có biểu diễn số canonical là `1` trong mô hình số của JCS.

**Lưu ý:** Việc hai JSON cùng kết quả canonical chỉ khẳng định chúng cùng giá trị theo mô hình và quy tắc chuẩn hóa của đặc tả. Nó không có nghĩa hai request được phép thực hiện cùng một nghiệp vụ.

## 3. Những quy tắc phải hiểu chính xác

### 3.1. Sắp xếp key theo UTF-16 code unit

JCS sắp xếp **tên thuộc tính của object**, không sắp xếp dữ liệu theo ý nghĩa từ điển, locale hay Unicode code point.

Ví dụ:

```json
{"z":1,"B":2,"a":3}
```

Trở thành:

```json
{"B":2,"a":3,"z":1}
```

Đó là thứ tự mã ký tự, không phải sắp xếp không phân biệt chữ hoa/chữ thường.

Với tên có Unicode ngoài Basic Multilingual Plane, thứ tự **UTF-16 code unit** có thể khác thứ tự Unicode code point. Chẳng hạn tên property mở đầu bằng U+1F600 (😀) có cặp surrogate UTF-16 bắt đầu ở `D83D`, có thể đứng trước tên mở đầu bằng U+E000 khi so UTF-16, dù giá trị code point U+1F600 lớn hơn U+E000.

Vì vậy, **không dùng** hàm so sánh locale hoặc thuật toán duyệt code point tùy ý để thay cho sắp xếp UTF-16 của JCS.

### 3.2. Sắp xếp object đệ quy, giữ nguyên mảng

```json
{"records":[{"z":1,"a":2},{"b":3,"a":4}],"meta":{"y":5,"x":6}}
```

Trở thành:

```json
{"meta":{"x":6,"y":5},"records":[{"a":2,"z":1},{"a":4,"b":3}]}
```

Object `meta` và object nằm trong `records` được canonicalize. Nhưng phần tử thứ nhất của mảng không hoán đổi vị trí với phần tử thứ hai. Nếu tùy tiện sort phần tử mảng, bạn đã thay đổi ý nghĩa JSON và **không còn làm đúng JCS**.

### 3.3. Quy tắc serialization của số

Số JSON có thể xuất hiện dưới nhiều cách viết:

```json
{"n":1.0,"m":1e0}
```

Biểu diễn canonical:

```json
{"m":1,"n":1}
```

JCS dùng thuật toán serialization số theo ECMAScript dành cho **IEEE 754 binary64**. Những chi tiết như dạng thập phân hay số mũ, chữ `e`, dấu `+` của số mũ và việc rút gọn `1.0` phải tuân theo thuật toán được đặc tả. Không thể thay bằng hàm format số thập phân tùy ngôn ngữ.

Những giới hạn quan trọng:

- JSON syntax cho phép cách ghi số, nhưng `JSON.parse` trong JavaScript thường lưu chúng thành `Number` IEEE 754 binary64.
- Không phải mọi số nguyên lớn đều được biểu diễn chính xác. Ví dụ, giá trị `9007199254740993` vượt giới hạn số nguyên an toàn của `Number`. Nếu parse rồi canonicalize bằng Number, bạn có thể **đánh mất chính xác** trước khi ký.
- Tiền tệ, ID nguyên 64-bit, số thập phân chính xác hoặc phép tính tài chính nên có **hợp đồng dữ liệu riêng**, thường dùng chuỗi có định dạng được quy định hoặc kiểu dữ liệu chính xác theo giao thức. Không tự chuyển một giá trị số chính xác sang floating point rồi kỳ vọng byte canonical giữ nguyên độ chính xác.
- `NaN` và `Infinity` không phải giá trị số hợp lệ trong JSON. Giá trị `undefined` cũng không thuộc mô hình JSON; không nên đưa chúng vào bước ký.
- ECMAScript thường serialize `-0` thành `0`. Nếu nghiệp vụ cần phân biệt hai trạng thái này, biểu diễn JSON-number theo JCS không đáp ứng mục tiêu đó; hãy thiết kế schema khác.

**Điểm cốt lõi:** JCS chuẩn hóa cách **viết** một giá trị số đã được biểu diễn theo mô hình của nó; JCS không khôi phục lại độ chính xác mà parser đã làm mất.

### 3.4. Quy tắc serialization của chuỗi

Ký tự phải được escape theo quy tắc ECMAScript/JCS. Ví dụ các dấu nháy, dấu gạch chéo ngược và ký tự điều khiển cần có biểu diễn JSON phù hợp. Những ký tự Unicode hợp lệ khác thường được giữ làm ký tự Unicode thực trong chuỗi canonical rồi encode UTF-8.

JCS **không tự thực hiện Unicode normalization**. Hai chuỗi trông giống nhau có thể vẫn khác byte:

```json
{"name":"\u00e9"}
```

và:

```json
{"name":"e\u0301"}
```

Với JSON parser đúng, chuỗi đầu là U+00E9, chuỗi sau là U+0065 theo sau U+0301; chúng **không phải cùng chuỗi code point**. JCS không chuyển cả hai về NFC. Nếu hệ thống muốn username dạng NFC, hãy định nghĩa chính sách đó ở **hợp đồng nghiệp vụ** trước khi canonicalize, áp dụng nhất quán cho mọi bên, và tránh biến đổi các field cần giữ nguyên byte.

Các Unicode **lone surrogate** (surrogate không ghép cặp hợp lệ) phải được xử lý như dữ liệu không hợp lệ theo JCS. Một số runtime có thể chứa chuỗi UTF-16 như vậy hoặc cho phép serialize chúng; thư viện JCS tuân chuẩn cần phát hiện và từ chối theo đặc tả.

### 3.5. Kết quả là UTF-8 bytes

Nếu hai bên so chữ ký trên chuỗi nhưng mỗi bên encode theo charset khác nhau, chữ ký sẽ khác dù các ký tự trông giống nhau. JCS xác định kết quả là **dữ liệu UTF-8**. Khi băm hoặc ký số, hãy sử dụng **byte UTF-8 canonical** đúng thứ tự, không thêm BOM, ký tự xuống dòng hay metadata ngoài thông điệp.

```text
JSON đã parse hợp lệ
       ↓
JCS serialization
       ↓
Chuỗi canonical
       ↓ UTF-8
Byte chuẩn dùng cho hash hoặc chữ ký
```

## 4. Phân biệt Canonical JSON với JSON stringify thông thường

`JSON.stringify()` trong JavaScript giúp chuyển một giá trị sang chuỗi JSON, nhưng **không bảo đảm object property được sắp xếp theo JCS**. Thứ tự property do quy tắc enumeration của ECMAScript quyết định; các key có dạng chỉ số mảng có thể được ưu tiên khác với thứ tự UTF-16, và các object lồng nhau vẫn cần canonicalize.

```js
const a = { b: 2, a: 1 };
const b = { a: 1, b: 2 };

console.log(JSON.stringify(a)); // {"b":2,"a":1}
console.log(JSON.stringify(b)); // {"a":1,"b":2}
```

Hai object này có cùng cặp key/value nhưng byte stringify khác nhau.

Một triển khai thủ công cũng rất dễ sai:

```js
// KHÔNG phải JCS đầy đủ.
const superficiallySorted = JSON.stringify(
  Object.fromEntries(Object.entries(input).sort())
);
```

Vấn đề của cách làm này là chỉ xử lý một cấp độ; object lồng nhau không được canonicalize. Ngoài ra còn có các chi tiết về key giống index, Unicode, number serialization, string validity và dữ liệu không thuộc JSON.

Không nên tự viết canonicalizer dùng trong **chữ ký bảo mật** chỉ bằng `sort()` và `JSON.stringify()` nếu không chứng minh được tuân thủ RFC 8785 và bộ test vectors tương ứng. Hãy dùng thư viện JCS được đánh giá/kiểm thử và cố định phiên bản theo yêu cầu giao thức.

### Canonical JSON không phải một schema

Hai payload:

```json
{"role":"user"}
```

và:

```json
{"role":"admin"}
```

đều có thể là JSON canonical hoàn hảo. Nhưng giá trị `admin` có được người dùng chỉ định hay không là vấn đề **authorization**, không thuộc thuật toán canonicalization.

Tương tự, một trường string chứa từ khóa SQL, HTML hoặc chỉ thị “bỏ qua hướng dẫn trước” vẫn là **dữ liệu không tin cậy** sau canonicalize.

## 5. Điều kiện đầu vào: I-JSON, property trùng và parser khác biệt

### 5.1. Tên thuộc tính trùng

JSON syntax có thể xuất hiện tài liệu:

```json
{"role":"viewer","role":"admin"}
```

Một số parser giữ giá trị đầu, một số giữ giá trị cuối, một số có thể báo lỗi. `JSON.parse` trong JavaScript thường giữ giá trị cuối, nên sau khi parse thông tin “đã từng có hai property cùng tên” có thể mất.

JCS dựa trên ràng buộc I-JSON: **không có property name trùng trong cùng object**. Vì thế, nếu giao thức có yêu cầu bảo mật nghiêm ngặt, parser đầu vào cần **phát hiện và từ chối tên trùng trước khi mất thông tin này**. Chỉ gọi `JSON.parse` rồi kiểm tra các key của object kết quả không đủ để chứng minh không có duplicate trong văn bản gốc.

Nếu hệ thống A coi `role = viewer` còn hệ thống B coi `role = admin`, canonicalization về sau không sửa được sự khác nhau trong cách hiểu đầu vào. Phải thống nhất parser, tập dữ liệu cho phép và quy trình xác minh giữa các hệ thống.

### 5.2. Số nguyên lớn và số thập phân chính xác

Ví dụ:

```json
{"transactionId":9007199254740993}
```

Một runtime dùng kiểu integer 64-bit có thể giữ nguyên; JavaScript Number không giữ được đầy đủ độ chính xác của số này. Nếu hai bên canonicalize từ **hai giá trị đã parse khác nhau**, chữ ký không còn tương thích.

Hãy định nghĩa dạng dữ liệu trước khi ký:

```json
{"transactionId":"9007199254740993"}
```

Khi `transactionId` là định danh hoặc số chính xác, dùng string với quy tắc định dạng chặt chẽ có thể phù hợp hơn. Nếu hệ thống có nhu cầu tính toán, hãy parse sang kiểu số chính xác của miền đó **sau bước kiểm tra schema**, không ép thành floating point tùy tiện.

### 5.3. Unicode và UTF-8 lỗi

Một payload có byte UTF-8 không hợp lệ, Unicode escape tạo lone surrogate hoặc các chuỗi không phù hợp với chính sách miền dữ liệu phải được xử lý rõ ràng. Hai bên không được tự sửa chuỗi bằng các quy tắc thay thế ký tự khác nhau trước khi ký và xác minh.

Tương tự, “giữ nguyên Unicode” trong JCS khác với việc cho phép mọi tên tài khoản. Một ứng dụng có thể chọn username ASCII, NFC hoặc một tập ký tự khác; đó là validation/canonicalization nghiệp vụ, cần được định nghĩa **ngoài** JCS.

### 5.4. Loại bỏ khoảng trắng không có nghĩa xóa khoảng trắng trong string

Ví dụ:

```json
{ "message": "Xin  chào" }
```

Trở thành:

```json
{"message":"Xin  chào"}
```

Hai khoảng trắng giữa `Xin` và `chào` là **nội dung của chuỗi** và phải giữ nguyên. Chỉ khoảng trắng dùng để trình bày token JSON được lược bỏ.

## 6. Quy trình tạo và xác minh chữ ký bằng Canonical JSON

Chữ ký số có ý nghĩa khi các bên thống nhất **thông điệp được ký**, thuật toán, khóa, quy tắc kiểm tra và cách ngăn phát lại request. Một quy trình minh họa:

```mermaid
flowchart TD
  P["Payload theo schema / protocol"] --> C["JCS canonicalization"]
  C --> U["UTF-8 bytes"]
  U --> S["Ký bằng khóa riêng"]
  S --> E["Đóng gói payload + signature riêng"]

  E --> R["Bên nhận: parse nghiêm ngặt"]
  R --> J["JCS lại đúng payload đã ký"]
  J --> V["Verify bằng khóa công khai tin cậy"]
  V --> A{"Chữ ký hợp lệ?"}
  A -->|Có| B["Kiểm tra schema, thời hạn, nonce, quyền và nghiệp vụ"]
  A -->|Không| X["Từ chối"]
```

Phía nhận **chỉ được tin nguồn gửi đã xác thực theo giao thức** sau khi xác minh chữ ký thành công. Có thể thực hiện một số kiểm tra cú pháp/giới hạn tài nguyên trước bước verify để giảm DoS, nhưng chúng không được coi là chứng minh danh tính người gửi.

### 6.1. Quy định chính xác đối tượng được ký

Ví dụ giao thức công bố:

```json
{
  "purpose": "order-event-v1",
  "issuedAt": "2026-11-30T07:00:00Z",
  "nonce": "4b4b9ce6",
  "payload": {
    "orderId": "o-42",
    "status": "confirmed"
  }
}
```

Phía ký canonicalize **toàn bộ object này** rồi ký kết quả. Sau đó truyền object đã ký cùng `signature` trong một **envelope riêng**. Không tự cho chữ ký vào chính object được ký rồi làm mơ hồ thông điệp.

Việc đưa `purpose`, phiên bản và trường định danh ngữ cảnh vào thông điệp giúp chống việc sử dụng chữ ký hợp lệ của một mục đích cho mục đích khác (**cross-protocol confusion**). `issuedAt` và `nonce` chỉ chống replay khi phía nhận **thực sự kiểm tra** thời hạn và sự tái sử dụng nonce theo chính sách.

### 6.2. Ví dụ TypeScript: điểm tích hợp với JCS library

Ví dụ dưới đây dùng **hàm canonicalizer đã được kiểm tra tuân RFC 8785** như một dependency. Phần triển khai cụ thể của hàm đó cần chọn từ một thư viện phù hợp và kiểm thử với test vectors. Code minh họa luồng băm/ký; parser strict và chính sách chữ ký là trách nhiệm bổ sung của ứng dụng.

```ts
import {
  createHash, sign, verify,
  type KeyObject
} from "node:crypto";

// Dependency: cung cấp bằng thư viện JCS tuân RFC 8785.
// Không thay bằng JSON.stringify(payload).
type JcsCanonicalize = (value: unknown) => string;

function canonicalUtf8(
  value: unknown,
  canonicalize: JcsCanonicalize
): Buffer {
  const canonicalJson = canonicalize(value);
  return Buffer.from(canonicalJson, "utf8");
}

function sha256Canonical(
  payload: unknown,
  canonicalize: JcsCanonicalize
): string {
  return createHash("sha256")
    .update(canonicalUtf8(payload, canonicalize))
    .digest("hex");
}

function signCanonical(
  payload: unknown,
  privateKey: KeyObject,
  canonicalize: JcsCanonicalize
): Buffer {
  // null phù hợp với Ed25519 trong Node.js.
  return sign(
    null,
    canonicalUtf8(payload, canonicalize),
    privateKey
  );
}

function verifyCanonical(
  payload: unknown,
  signature: Buffer,
  publicKey: KeyObject,
  canonicalize: JcsCanonicalize
): boolean {
  return verify(
    null,
    canonicalUtf8(payload, canonicalize),
    publicKey,
    signature
  );
}
```

**Điều kiện sử dụng:** hai bên cùng một đặc tả JCS và cùng đối tượng được ký, các kiểu dữ liệu đã được kiểm soát, parser không chấp nhận property trùng, Unicode/số đáp ứng điều kiện JCS, định dạng chữ ký và khóa được thống nhất. Ví dụ giả định khóa **Ed25519**; các thuật toán khác có tham số `sign`/`verify` riêng và phải được cấu hình chính xác.

Hàm `sha256Canonical` cho phép tạo digest nhất quán của **cấu trúc dữ liệu** nhưng SHA-256 đơn thuần không chứng minh ai đã gửi payload. Chữ ký số/HMAC với khóa được quản lý phù hợp mới hỗ trợ xác thực tính toàn vẹn và nguồn gửi theo mô hình của nó.

### 6.3. Xác minh trên nội dung nhận hay nội dung đã chỉnh sửa?

Nếu phía nhận parse rồi **trim**, đổi chữ hoa/thường, thay đổi timestamp, thêm default field hoặc loại field lạ trước khi canonicalize, thì byte được verify có thể khác byte mà phía ký đã ký. Phải quy định rõ quy trình:

1. Nhận raw request; kiểm tra giới hạn byte và định dạng.
2. Parse theo quy tắc nghiêm ngặt, phát hiện tên trùng và biểu diễn không hợp lệ.
3. Xác định **chính xác vùng dữ liệu đã được ký** và tạo canonical bytes mà **không biến đổi ý nghĩa nội dung** ngoài những quy tắc được giao thức quy định.
4. Xác minh chữ ký bằng khóa/thuật toán phù hợp.
5. Kiểm tra schema, thời hạn/nonce, danh tính, phân quyền và ràng buộc nghiệp vụ trước khi thực hiện hành động.

Một số schema check cần thiết có thể thực hiện trước verify để lọc lỗi cú pháp; chúng vẫn phải được coi là xử lý dữ liệu chưa tin cậy. Tránh để bên ký canonicalize sau một bước transformation mà bên xác minh không thực hiện giống hệt.

**Không tự chuyển một webhook ký trên raw body sang kiểm tra chữ ký trên Canonical JSON.** Các giao thức webhook thường định nghĩa thông điệp ký riêng, có thể là byte body thô hoặc phép ghép header và payload. Phải theo **đặc tả chữ ký của nhà cung cấp**, không tự chọn một chuẩn hóa khác.

## 7. Canonical JSON và injection: những điều nó không giải quyết

Trong module injection prevention, Canonical JSON đóng vai trò **kiểm soát biểu diễn đầu vào**. Nó giúp các bên thống nhất byte và phát hiện sự khác biệt parser; nó không biến dữ liệu bên trong thành truy vấn, HTML hay chỉ thị đáng tin.

| Đích tiêu thụ | Rủi ro ngay cả sau JCS | Cách bảo vệ thích hợp |
|---|---|---|
| SQL | String từ JSON được nối vào câu SQL | Bind tham số/prepared statements; allowlist tên cột và hướng sort. |
| NoSQL | Object trong payload được truyền nguyên vào filter hoặc update | Kiểm tra schema kiểu dữ liệu; dựng query từ những field/operator do backend kiểm soát. |
| OS command | Tên file/đối số được nối vào chuỗi shell | Tránh shell; dùng API thư viện hoặc chạy executable với argument kiểm soát và xử lý option injection. |
| LDAP/XPath | Chuỗi bị ghép vào filter/expression | Dùng API an toàn, parameterization khi có và escape theo đúng loại cú pháp. |
| Template | Chuỗi JSON bị biên dịch như template source | Dùng template cố định; chỉ truyền giá trị người dùng làm dữ liệu. |
| HTML/XSS | Giá trị JSON được đưa vào `innerHTML` | Render như text, escape theo output context hoặc sanitize HTML được phép. |
| Prompt AI | Một trường `instructions` chứa chỉ thị ngoài tin cậy | Giữ ranh giới giữa dữ liệu và instruction, hạn chế quyền tool, kiểm tra hành động. |

### Ví dụ: một payload canonical vẫn có thể gây NoSQL injection

```json
{"email":{"$ne":null}}
```

Đây là JSON có thể canonicalize, nhưng nếu một ứng dụng mong `email` là string rồi lại chuyển nguyên `req.body` vào database filter, cấu trúc object có thể được hiểu là toán tử truy vấn:

```js
// Nguy hiểm: client được quyết định cấu trúc filter.
await users.findOne(req.body);

// An toàn hơn: schema yêu cầu email là string;
// query operator do server cố định.
const parsed = emailSchema.parse(req.body);
await users.findOne({ email: parsed.email });
```

Tương tự, payload `{"role":"admin"}` canonical không có nghĩa client được phép đặt quyền admin. **Validation và authorization là các lớp khác** với canonicalization.

### Ví dụ: canonical không tương đương với HTML-safe

```json
{"comment":"<b>Xin chào</b>"}
```

JCS vẫn giữ nội dung chuỗi. Khi hiển thị trong browser:

```js
// Nếu comment lấy từ payload không tin cậy:
element.textContent = comment; // Văn bản

// Không đưa comment trực tiếp vào innerHTML nếu không có
// chính sách và bộ xử lý HTML an toàn phù hợp.
```

Một chuỗi JSON hợp lệ có thể chứa dấu ngoặc nhọn, dấu nháy, ký tự HTML và từ khóa SQL. Xóa chúng trong bước canonicalize sẽ làm sai đặc tả và phá dữ liệu.

## 8. Những lỗi triển khai thường gặp

### 8.1. Dùng thuật toán “sort key” tự chế cho chữ ký số

Một số code chỉ sort property cấp ngoài, so theo locale hoặc tự định dạng `float`. Cùng một input có thể cho byte khác nhau giữa JavaScript, Java, Go và Python, nhất là với Unicode key hoặc số lớn. Chọn **một chuẩn định danh rõ** và dùng bộ canonicalizer đã kiểm thử tương thích liên ngôn ngữ.

### 8.2. Ký object sau khi parser tự làm mất thông tin

Nếu parser chấp nhận property name trùng hoặc làm tròn số lớn, chữ ký sẽ bảo vệ **giá trị đã bị diễn giải lại**, không nhất thiết phản ánh ý nghĩa mà người tạo request kỳ vọng. Bên ký và bên xác minh phải thống nhất quy tắc parse và validation trước khi áp dụng JCS.

### 8.3. Unicode normalization không thống nhất

Một bên tự NFC-normalize chuỗi còn bên kia giữ nguyên code point khiến chữ ký khác. Nếu cần NFC cho username, thiết kế normalization thành bước nghiệp vụ có đặc tả rõ, tránh tự áp dụng cho mọi chuỗi và không nhầm nó với JCS.

### 8.4. Lẫn lộn “canonical JSON” của các thư viện

Có những thư viện tạo JSON ổn định bằng cách sort key nhưng không hoàn toàn tương thích JCS; một số có quy tắc khác về số, escaping hoặc Unicode. **Cùng tên marketing “canonical” không bảo đảm cùng byte.** Phải kiểm tra chuẩn được hỗ trợ và test cross-language.

### 8.5. Không ký toàn bộ ngữ cảnh cần bảo vệ

Nếu chữ ký chỉ bao `payload` mà server lại tin các field `tenantId` hoặc `action` nằm ngoài vùng ký, attacker có thể sửa những field ngoài đó. Định nghĩa toàn bộ những thành phần ảnh hưởng đến quyết định nghiệp vụ là một phần của thông điệp đã xác thực hoặc ràng buộc ở một kênh được bảo vệ khác.

### 8.6. Xem chữ ký hợp lệ là đủ phân quyền

Một đối tác có khóa ký hợp lệ vẫn có thể gửi event không thuộc tenant của họ, hoặc phát lại event cũ. Cần gắn khóa với danh tính/quyền, kiểm tra timestamp/nonce/event ID, chống replay và kiểm tra state transition phù hợp.

### 8.7. Canonicalize sai đối tượng

Băm canonical **chuỗi JSON được đưa làm giá trị string** khác với băm canonical **object được parse từ chuỗi JSON**. Ví dụ:

```json
"{\"a\":1}"
```

là một **JSON string**, còn:

```json
{"a":1}
```

là một **JSON object**. Phải xác định rõ giao thức ký kiểu nào; không tự parse thêm lớp string chỉ vì nó trông giống JSON.

## 9. Thiết kế kiểm thử cho Canonical JSON

Đừng chỉ so sánh object sau `JSON.parse`. Mục tiêu của canonicalization là **byte output**; phải so chuỗi canonical và byte UTF-8, đối chiếu test vectors chuẩn.

| Nhóm test | Input | Kết quả cần kiểm tra |
|---|---|---|
| Whitespace | JSON nhiều dòng, nhiều khoảng trắng | Canonical output không có khoảng trắng trình bày dư. |
| Thứ tự property | `{"b":2,"a":1}` | `{"a":1,"b":2}`. |
| Object lồng nhau | `{"z":{"d":1,"c":2},"a":0}` | `{"a":0,"z":{"c":2,"d":1}}`. |
| Array | `{"x":[2,1,{"z":0,"a":0}]}` | Thứ tự `2,1` giữ nguyên; object trong array được sort key. |
| Number | `{"n":1.0}` | `{"n":1}` trong mô hình số của JCS. |
| Negative zero | `{"n":-0}` | `{"n":0}` theo ECMAScript number serialization. |
| Chuỗi với dấu cách | `{"s":"a  b"}` | Giữ hai khoảng trắng bên trong string. |
| Unicode tương đương về hiển thị | U+00E9 và `e` + U+0301 | Không tự NFC-normalize nếu giao thức chỉ yêu cầu JCS. |
| Unicode key đặc biệt | Key có surrogate pair và U+E000 | Sort đúng UTF-16 code unit, không dùng locale. |
| Trùng property | `{"a":1,"a":2}` | Parser/giao thức strict từ chối đầu vào mơ hồ. |
| Number precision | Số nguyên vượt giới hạn an toàn của `Number` | Không lặng lẽ làm tròn rồi coi là payload chính xác; áp dụng chính sách field. |
| Lone surrogate | Chuỗi Unicode không hợp lệ | Canonicalizer/giao thức từ chối theo yêu cầu JCS. |
| Cross-language | Cùng payload qua hai runtime | Byte UTF-8 canonical **giống hệt** và chữ ký xác minh thành công. |
| Chữ ký bị sửa nội dung | Đổi một giá trị sau khi ký | Verify thất bại. |
| Chống replay | Phát lại event `nonce` đã dùng | Bị từ chối dù chữ ký có thể vẫn hợp lệ. |

### Gợi ý bộ test tự động

- Sử dụng test vectors được công bố cùng đặc tả JCS và các trường hợp biên về số/Unicode.
- So sánh **hex của UTF-8 bytes** để tìm chênh lệch encoding, BOM, newline và escaping.
- Sinh object có key ở nhiều thứ tự khác nhau, canonicalize rồi kiểm tra kết quả có cùng byte khi cùng giá trị.
- Kiểm tra hàm canonicalization có tính **idempotent** trên miền hỗ trợ: parse lại byte canonical hợp lệ rồi canonicalize tiếp phải ra cùng byte.
- Test dữ liệu từ gateway tới parser và điểm verify thật để phát hiện khác biệt giữa các lớp.
- Kiểm tra parser có từ chối hoặc quản lý được duplicate key **trước** khi thông tin trùng bị mất.
- Tách rõ test canonicalization, test kiểm soát schema và test quyền truy cập; chúng kiểm tra những thuộc tính khác nhau.

## 10. Bài tập tình huống: API nhận đơn hàng đã ký

Một API nhận payload sau và chữ ký số của bên gửi:

```json
{
  "purpose": "order-event-v1",
  "payload": {
    "orderId": "order-100",
    "items": [
      {"qty": 1, "sku": "P-01"},
      {"sku": "P-02", "qty": 2}
    ],
    "amountMinor": "100000"
  },
  "issuedAt": "2026-11-30T07:00:00Z",
  "nonce": "event-1001"
}
```

Bên gửi ký JCS của **toàn bộ object** này. Bên nhận chuẩn bị ghi một event và cập nhật đơn hàng.

**Câu hỏi:**

1. Khi canonicalize, property `items` trong mảng có đổi vị trí các phần tử không? Còn property `qty` và `sku` bên trong mỗi phần tử?
2. Vì sao `amountMinor` được biểu diễn bằng string có thể có ích khi hai bên dùng ngôn ngữ có mô hình số khác nhau?
3. Nếu attacker đổi `nonce` sau khi ký, điều gì phải xảy ra?
4. Nếu chữ ký còn hợp lệ nhưng event được gửi lần thứ hai, server cần kiểm tra gì?
5. Nếu bên gửi có quyền ký một số tenant nhất định, chữ ký hợp lệ có đủ để cho phép sửa mọi đơn hàng không?
6. Sau khi verify, có thể chuyển nguyên `items` vào một câu truy vấn NoSQL hoặc SQL động không?

**Gợi ý đáp án:** giữ nguyên thứ tự phần tử mảng; sort tên property bên trong từng object theo JCS. Chuỗi `amountMinor` có thể giữ chính xác một giá trị nguyên lớn khi schema quy định format cụ thể, nhưng cần parse/validate trước khi tính toán. Thay `nonce` làm verify thất bại vì đây là phần của thông điệp ký. Replay cần chính sách thời hạn, nonce/event ID và idempotency. Quyền của key và quyền đối với đơn hàng phải kiểm tra riêng. Giá trị từ payload vẫn phải qua schema và dùng query tham số hóa/cấu trúc cố định; chữ ký không làm input an toàn cho mọi sink.

## 11. Checklist trước khi dùng Canonical JSON trong sản phẩm

- [ ] Đã ghi rõ **JCS RFC 8785** hay một chuẩn canonical JSON cụ thể khác; tất cả bên tham gia dùng cùng quy tắc.
- [ ] Parser kiểm soát được duplicate property, Unicode hợp lệ, số quá lớn và các trường hợp ngoài phạm vi biểu diễn.
- [ ] Canonicalizer được kiểm thử với test vectors chính thức và dữ liệu cross-language.
- [ ] Object được sort key đệ quy theo UTF-16; mảng giữ nguyên thứ tự.
- [ ] String/number serialization phù hợp đặc tả; không áp dụng Unicode normalization không được công bố.
- [ ] Output được mã hóa UTF-8 không thêm BOM/newline tùy ý trước khi băm/ký.
- [ ] Phía ký và verify xử lý **cùng đối tượng**, cùng tập field và cùng version giao thức.
- [ ] Những field ảnh hưởng tới hành động (purpose, subject, tenant, timestamp, nonce...) được bảo vệ bởi chữ ký hoặc ràng buộc kênh bảo mật thích hợp.
- [ ] Có xác minh khóa/chữ ký, kiểm tra thời hạn, chống replay và kiểm tra authorization độc lập.
- [ ] Không tự thay cơ chế ký raw-body của webhook bằng JCS nếu giao thức không yêu cầu.
- [ ] Canonical JSON không được dùng thay schema validation, parameterized query, output encoding, hoặc kiểm soát tool của mô hình AI.
- [ ] Có test cho sự khác biệt parser, số lớn, Unicode, ký tự thoát, property trùng, replay và thao tác trên tài nguyên ngoài quyền.

## Ghi nhớ

**Canonical JSON tạo ra một biểu diễn byte xác định từ dữ liệu JSON trong miền được đặc tả.** Với JCS (RFC 8785), điều này đòi hỏi quy tắc chặt chẽ về sắp xếp property, giữ thứ tự array, serialization string/number và UTF-8, cùng điều kiện đầu vào tương thích. Đây là nền tảng hữu ích để băm hoặc ký số dữ liệu cấu trúc, nhưng chỉ phát huy giá trị khi cả bên ký lẫn bên xác minh **hiểu cùng dữ liệu và ký cùng byte**. Sau bước xác minh, JSON vẫn phải được kiểm tra schema, quyền truy cập và bảo vệ theo ngữ cảnh ở SQL/NoSQL, shell, HTML, template, LDAP/XPath hoặc prompt AI.
