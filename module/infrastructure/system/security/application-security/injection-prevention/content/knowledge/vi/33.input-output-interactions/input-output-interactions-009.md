# Reject malformed data: từ chối dữ liệu sai định dạng ngay tại ranh giới tin cậy

## 1. “Reject malformed data” nghĩa là gì?

**Malformed data** là dữ liệu **không tuân theo một hợp đồng đã xác định**, chẳng hạn bytes không hợp lệ với encoding được công bố, JSON/XML sai cú pháp, trường không đúng kiểu, cấu trúc lồng nhau vượt giới hạn, một giá trị không thể diễn giải nhất quán, hoặc message thiếu các trường mà protocol yêu cầu.

**Reject malformed data** nghĩa là **không tự đoán, sửa hoặc chấp nhận im lặng** một input vi phạm những điều kiện bắt buộc của giao diện; thay vào đó trả về lỗi có kiểm soát **trước khi input tạo ra tác động trái dự kiến**. Với xử lý bất đồng bộ, “reject” có thể là không ghi trạng thái nghiệp vụ, gửi message sang dead-letter queue theo quy định, ghi telemetry và chặn việc phát sinh side effect không hợp lệ.

Trong chương **Input và output relationship** của mô-đun **Injection Prevention**, chủ đề này kết nối cách **nhận và chuẩn hóa input** với cách **sử dụng, trả về và log output**. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị hiểu như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Từ chối malformed data giúp giữ hợp đồng ở ranh giới, nhưng **không thay thế biện pháp chống injection theo từng sink**.

Ví dụ một endpoint nhận:

```json
{
  "customerId": "cus_42",
  "quantity": 2,
  "delivery": "STANDARD"
}
```

Một số input cần từ chối:

- `{"customerId": "cus_42", "quantity": "2", ...}`: số lượng bị gửi thành **string** trong khi contract yêu cầu integer.
- `{"customerId": "cus_42", "quantity": -1, ...}`: đúng cú pháp JSON nhưng **ngoài miền nghiệp vụ**.
- `{"customerId": "cus_42", "quantity": 2, "isAdmin": true, ...}`: field ngoài hợp đồng.
- Một JSON document có **hai khóa trùng nhau** mà các thành phần hiểu khác nhau.
- Bytes hỏng UTF-8 hoặc một document JSON có **nội dung thừa** sau giá trị root.

Ngược lại, một chuỗi chứa `' OR 1=1 --` **không tự động malformed** nếu một trường thực sự cho phép text tùy ý. Nó chỉ trở nên nguy hiểm khi ứng dụng nối text vào SQL source. Phải phân biệt **tính hợp lệ của dữ liệu** với **cách diễn giải dữ liệu tại sink**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu **sai cú pháp**, **sai schema**, **sai business rule**, **trái quyền** và **đúng định dạng nhưng nguy hiểm ở sink**.
2. Thiết kế chuỗi xử lý **raw bytes → strict parser → schema → business validation → authorization → safe output/sink**.
3. Kiểm soát HTTP framing, content type, encoding UTF-8, duplicate keys, JSON numbers, unknown fields, null và trailing data.
4. Hiểu thứ tự decode/normalize/validate, tránh double decoding và parser disagreement.
5. Từ chối thất bại **không tạo tác động một phần**, đặc biệt với mutation, transaction và queue worker.
6. Xử lý lỗi bằng response an toàn, không echo raw input hoặc leak secrets.
7. Kết hợp rejection với parameterized queries, output encoding, giới hạn tài nguyên và chống DoS.
8. Kiểm thử negative cases trên đường dữ liệu thật và theo dõi rejection rate trong vận hành.

## 2. Phân loại sai lệch: không phải mọi dữ liệu không hợp lệ đều giống nhau

| Loại | Ví dụ | Lớp phát hiện | Kết quả điển hình |
| --- | --- | --- | --- |
| **Transport/framing** | Body vượt giới hạn, multipart thiếu boundary | Gateway/HTTP server | Từ chối trước business logic |
| **Character encoding** | Bytes không hợp lệ UTF-8 | Decoder strict | Không tạo string với ký tự thay thế ngoài ý định |
| **Syntax** | JSON thiếu dấu đóng, XML không well-formed | Parser | Không dựng dữ liệu |
| **Ambiguous representation** | Duplicate keys, nhiều tầng percent decoding | Strict parser/policy | Chỉ một cách hiểu được cho phép |
| **Schema/type** | `quantity: "2"` thay vì integer | JSON Schema/DTO binder | Không tự ép kiểu nếu contract không cho phép |
| **Structural** | Array quá dài, object lồng quá sâu | Parser/schema/resource controls | Reject theo quota |
| **Semantic** | `quantity: -1`, ngày kết thúc trước ngày bắt đầu | Domain validator | Không tạo command nghiệp vụ |
| **Authorization** | ID hợp lệ nhưng thuộc tenant khác | Service/ACL | Deny/không tiết lộ bản ghi |
| **Downstream-sink risk** | Text hợp lệ nhưng bị nối vào SQL/HTML | DB/DOM APIs và review | Tách cú pháp với dữ liệu; encoding/binding đúng context |
| **Business conflict** | Trùng mã đơn, stock không đủ | Transaction/service | Error domain, không tự biến thành parse error |

Các loại này có thể xuất hiện đồng thời. Một request `customerId` đúng regex nhưng trỏ đến tenant khác là **trái quyền**, không phải “JSON lỗi”. Một chuỗi có ký tự HTML là **giá trị text bình thường** nếu dùng `textContent`; không nên từ chối mọi text chứa dấu `<` một cách máy móc.

**Nguyên tắc thiết kế:** **từ chối theo hợp đồng rõ ràng**, không sử dụng blacklist vài “ký tự nguy hiểm” làm hệ thống validation tổng quát.

## 3. Quan hệ giữa input và output: giữ ý nghĩa nhất quán

```mermaid
flowchart TD
  A["Raw HTTP/queue/file bytes"] --> B["Giới hạn kích thước, framing, content-type"]
  B --> C["Decode đúng charset và parse nghiêm ngặt"]
  C --> D["Schema, shape, type, range"]
  D --> E["Business rules và authorization"]
  E --> F["Structured command / DTO"]
  F --> G["Parameterized DB / typed API / safe renderer"]
  G --> H["Success response qua serializer"]
  B --> X["Reject"]
  C --> X
  D --> X
  E --> Y["Deny / business error"]
  X --> Z["Safe error response + bounded audit"]
  Y --> Z
```

Từ sơ đồ có thể rút ra ba ranh giới:

**Ranh giới 1 — từ bytes sang dữ liệu.** Thành phần nhận request phải biết những bytes đó có hợp lệ với protocol/encoding/grammar hay không. Không thực thi nghiệp vụ khi parser chưa thành công hoàn toàn.

**Ranh giới 2 — từ dữ liệu sang command.** Một JSON object hợp lệ chỉ là dữ liệu. Service phải xây **command có kiểu và quyền rõ**, không cho client tự gửi field đặc quyền hoặc runtime type.

**Ranh giới 3 — từ command sang output/sink.** Dữ liệu có thể đi vào SQL, NoSQL, HTML, URL, CSV, log hoặc một API khác. Tại mỗi sink vẫn phải sử dụng **parameter binding/encoding/structured API theo context**, dù input đã qua schema validation.

### Bất biến quan trọng

> **Nếu một input bị từ chối, không có thay đổi nghiệp vụ thành công được ghi nhận như thể input hợp lệ.**

Với các thao tác gồm nhiều bước, cần transaction hoặc thiết kế idempotency/compensation để giữ bất biến này. Một lỗi parser phát hiện **sau khi đã ghi DB** có thể đến quá muộn.

## 4. Xác định hợp đồng trước khi viết validator

Không có khái niệm “malformed” độc lập với hợp đồng. Ví dụ cùng string `"0012"` có thể:

- Hợp lệ làm **mã sản phẩm**, vì số 0 đầu mang ý nghĩa.
- Không hợp lệ làm **integer quantity**, vì API chỉ nhận JSON number.
- Hợp lệ làm một **query search text**, kể cả khi chứa khoảng trắng.

Một request contract nên xác định:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Transport | HTTP method, `Content-Type`, charset, compression, max bytes? |
| Root data | JSON object duy nhất hay array/batch được phép? |
| Fields | Bắt buộc/tùy chọn, có chấp nhận unknown fields? |
| Types | String, integer, decimal string, boolean, list hay object? |
| Null/omitted | `null` có nghĩa “xóa”, “không xác định” hay bị cấm? |
| Length/count | Max string, array items, nesting, object properties? |
| Format | ID, email, timestamp, enum, URL, identifier có ngữ nghĩa gì? |
| Canonicalization | Case sensitivity, Unicode normalization, percent decoding? |
| Ownership | Ai được đọc/sửa resource được chỉ định? |
| Error | Mã lỗi, status, nội dung an toàn, hành vi retry? |
| Side effects | Khi lỗi giữa chừng, rollback hoặc compensation ra sao? |
| Versioning | Schema nào được server chấp nhận, xử lý client cũ thế nào? |

**Không cho request tự cung cấp schema để quyết định request có hợp lệ hay không.** Schema/policy phải do server quản lý, version/publish có kiểm soát.

## 5. Reject sớm: HTTP content type, framing và giới hạn body

Giả sử endpoint chỉ nhận JSON. Cần xử lý ngay ở boundary:

1. Chỉ chấp nhận HTTP method được hỗ trợ.
2. Chỉ chấp nhận **media type** hợp lệ, ví dụ `application/json`, và quy tắc charset đã định nghĩa.
3. Có **max request body bytes** trước khi buffer/parse; tính cả tình huống không có `Content-Length`.
4. Nếu có compressed body, giới hạn cả **compressed** và **decompressed** bytes.
5. Để HTTP server/proxy chuẩn xử lý framing; không tự ghép bytes từ nhiều request hoặc tự đoán header mâu thuẫn.
6. Từ chối body rỗng nếu contract yêu cầu object.
7. Không fallback từ JSON parser sang YAML/XML/Java native object parser “cho tiện tương thích”.
8. Kiểm soát số request, concurrency và timeout ngay cả với input sẽ bị reject.

### Vì sao framing đặc biệt quan trọng?

Nếu proxy và application server không thống nhất cách xác định **ranh giới request** (ví dụ những cách diễn giải mâu thuẫn về độ dài/thành phần transfer), có thể xuất hiện **HTTP request smuggling/desynchronization**. Đây là vấn đề của HTTP parser và hạ tầng, không được giải quyết bằng JSON Schema sau khi body đã tách.

**Biện pháp:** dùng HTTP servers/proxies được cập nhật, cấu hình framing nhất quán và từ chối message mơ hồ, không viết heuristic xử lý framing bằng regex hoặc “thử parse nhiều cách đến khi thành công”.

### Reject trước khi đọc hết body nếu có thể

Giới hạn `Content-Length` hữu ích nhưng không đủ: body có thể được stream mà không có chiều dài tường minh, hoặc bị nén. Middleware nên chặn ngay khi byte count vượt quota, không nhận hàng trăm MB rồi mới kiểm tra `Buffer.length`.

**Không đồng nhất “invalid content-type” với “invalid JSON”**: một body HTML gửi tới endpoint JSON nên nhận lỗi media type rõ ràng theo policy, không tự parse như JavaScript object.

## 6. UTF-8 và ký tự Unicode: đừng âm thầm thay bytes hỏng

Một string ở tầng ứng dụng đã đi qua bước decode. Nếu decoder thay byte sequence hỏng bằng Unicode replacement character (`U+FFFD`), hai thành phần có thể nhìn thấy dữ liệu khác nhau mà không hay biết.

Với JSON API chỉ hỗ trợ UTF-8, nên xác minh:

- Bytes có phải **UTF-8 hợp lệ** theo decoder strict không?
- Có hỗ trợ BOM hay cấm BOM? Policy phải nhất quán giữa gateway và backend.
- String có chứa control characters bị cấm bởi **business contract** không?
- Với identifier, có cần giới hạn ASCII hoặc Unicode normalization rõ ràng không?
- Có cùng quy tắc so sánh ID giữa authentication, application, DB và cache không?

### UTF-8 strict trong Node.js

```js
import { TextDecoder } from "node:util";

const utf8 = new TextDecoder("utf-8", {
  fatal: true,
  ignoreBOM: false,
});

function decodeUtf8(rawBytes) {
  if (!Buffer.isBuffer(rawBytes)) {
    throw new Error("INVALID_BODY");
  }

  try {
    return utf8.decode(rawBytes);
  } catch {
    throw new Error("INVALID_UTF8");
  }
}
```

**Chú ý:** `TextDecoder` có chính sách BOM riêng; `ignoreBOM: false` không có nghĩa “reject BOM”. Nếu contract **cấm BOM**, hãy kiểm tra bytes hoặc ký tự ban đầu theo parser/decoder thực được dùng. Hành vi decoder và parser cần được test trên phiên bản runtime.

### Unicode normalization

Hai chuỗi hiển thị giống nhau có thể có code-point sequences khác nhau (ví dụ dạng composed/decomposed). Nếu ID hoặc khóa so sánh phải có normalization, hãy xác định **một canonical representation** và kiểm tra sau normalization. Không tự normalize password, chữ ký hoặc token opaque nếu protocol không quy định; làm vậy có thể thay đổi ý nghĩa bảo mật.

**Không nhầm encoding với output encoding:** UTF-8 decoding là chuyển bytes thành text; HTML encoding là giữ text không bị HTML parser hiểu thành markup. Hai khái niệm khác nhau.

## 7. Strict JSON parsing: hợp lệ cú pháp chưa đủ

Một JSON decoder có thể chấp nhận document đúng cú pháp nhưng có **duplicate keys**, số ngoài precision, hoặc những mở rộng không chuẩn tùy thư viện. Trước khi schema validation, cần quyết định rõ parser policy.

### 7.1. Duplicate JSON object keys

```json
{
  "role": "viewer",
  "role": "admin"
}
```

Nhiều parser cho phép JSON này và giữ giá trị cuối; một gateway hoặc chữ ký kiểm tra theo cách khác có thể giữ giá trị đầu, hoặc từ chối. Sự khác biệt tạo **parser differential**: cùng bytes nhưng các thành phần hiểu khác nhau.

Nếu hợp đồng yêu cầu **không có duplicate keys**, hãy dùng strict streaming parser có khả năng phát hiện **trong lúc đọc raw JSON**. Khi `JSON.parse` đã tạo object JavaScript, thông tin trùng key thường đã mất, không thể được phục hồi bằng JSON Schema.

**Đừng phát hiện duplicate keys bằng regex trên raw JSON.** Escape sequences, nesting và string values khiến regex giản lược dễ sai.

### 7.2. Trailing data

```text
{"quantity": 2} {"quantity": 100}
```

Contract thông thường chỉ cho **một JSON document root**; không được parse object đầu tiên rồi bỏ qua phần dư. Một số streaming decoders cần gọi decode **lần hai** để kiểm tra EOF, ngoài việc đọc giá trị đầu.

### 7.3. JSON numbers

- `NaN` và `Infinity` không thuộc literal JSON chuẩn, nhưng một số decoder có thể chấp nhận.
- `1.5` không phải integer quantity nếu hợp đồng yêu cầu số nguyên.
- `1e309` có thể tạo Infinity hoặc lỗi tùy runtime.
- JSON number quá lớn có thể mất precision khi biến thành JavaScript `Number`.
- `true` không phải integer dù trong Python `bool` là subclass của `int`.
- Không biến `"2"` thành `2` chỉ vì “đoán ý” client, trừ khi contract công khai cho phép.

**Một số giá trị có thể hợp lệ về mặt JSON nhưng bị cấm ở domain.** Ví dụ `0` là integer đúng cú pháp nhưng không hợp lệ làm số lượng mua hàng nếu rule `quantity >= 1`.

## 8. Schema validation: loại field và type ngoài hợp đồng

Đây là ví dụ contract nhận yêu cầu tạo đơn:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["customerId", "quantity", "shippingMethod"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 52,
      "pattern": "^cus_[A-Za-z0-9_-]{1,48}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "shippingMethod": {
      "enum": ["STANDARD", "EXPRESS"]
    }
  },
  "additionalProperties": false
}
```

Các ràng buộc:

- `type: object`: root phải là object, không phải array hoặc `null`.
- `required`: field phải có mặt; nó **không tự cấm null** khi schema cho phép null.
- `type: integer` và min/max: định nghĩa domain quantity hẹp.
- `enum`: chỉ cho phép hai lựa chọn giao hàng.
- `additionalProperties: false`: chặn những field như `isAdmin`, `tenantId`, `priceOverride`.
- `pattern`: giới hạn hình thức ID nhưng không xác minh ownership.

**Lưu ý về `pattern`:** trong các regex engines, `$` có thể khớp trước newline cuối, nên với identifier dùng làm security boundary, cần **so full-match chính xác** hoặc parser ID đáng tin. Không coi schema regex đơn lẻ là chứng cứ ID thuộc tenant/registry.

### Đúng shape vẫn chưa đúng quyền

Ví dụ:

```json
{
  "customerId": "cus_42",
  "quantity": 2,
  "shippingMethod": "EXPRESS"
}
```

Request có thể đúng schema nhưng phải bị từ chối nếu user không được đặt hàng cho `cus_42`, hoặc địa chỉ của người nhận không hỗ trợ EXPRESS. **Business validation và authorization phải nằm sau schema và trước side effect**.

### Null và omitted

`null`, field bị bỏ qua và chuỗi rỗng là ba trạng thái khác nhau. Đặc biệt với PATCH/update:

- Omitted: có thể nghĩa là giữ nguyên.
- `null`: có thể nghĩa là xóa field, hoặc không hợp lệ.
- `""`: có thể là text rỗng hợp lệ/không hợp lệ.

Không cho một binder tự đổi cả ba về cùng một giá trị rồi quyết định cập nhật không đúng intent.

## 9. Node.js: boundary từ bytes đến DTO, có giới hạn rõ

Ví dụ sau dùng Node.js để minh họa **cơ chế reject theo hợp đồng**. Code chỉ xử lý input **sau khi HTTP middleware đã giới hạn body và xác thực media type**; với API thật còn cần parser có khả năng reject duplicate JSON keys.

```js
import { TextDecoder } from "node:util";

const decoder = new TextDecoder("utf-8", { fatal: true });
const MAX_BYTES = 8192;
const KEYS = ["customerId", "quantity", "shippingMethod"];

function invalidRequest() {
  return new Error("INVALID_CREATE_ORDER");
}

function exactId(raw) {
  if (typeof raw !== "string" || raw.length > 52) {
    return false;
  }
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(raw);
  return match !== null && match[0] === raw;
}

export function decodeOrderBody(rawBytes) {
  if (!Buffer.isBuffer(rawBytes) ||
      rawBytes.length === 0 ||
      rawBytes.length > MAX_BYTES) {
    throw invalidRequest();
  }

  let value;
  try {
    const text = decoder.decode(rawBytes);
    value = JSON.parse(text);
  } catch {
    throw invalidRequest();
  }

  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw invalidRequest();
  }

  // Object.keys chỉ xem field riêng của object đã parse.
  const keys = Object.keys(value);
  if (keys.length !== KEYS.length ||
      !KEYS.every((key) => Object.hasOwn(value, key))) {
    throw invalidRequest();
  }

  if (!exactId(value.customerId) ||
      !Number.isInteger(value.quantity) ||
      value.quantity < 1 ||
      value.quantity > 100 ||
      (value.shippingMethod !== "STANDARD" &&
       value.shippingMethod !== "EXPRESS")) {
    throw invalidRequest();
  }

  // Không trả lại nguyên raw object, không dùng spread để
  // map vào entity hoặc object có quyền cao.
  return Object.freeze({
    customerId: value.customerId,
    quantity: value.quantity,
    shippingMethod: value.shippingMethod,
  });
}
```

### Những điều code làm được

1. Giới hạn bytes trước khi JSON parser đọc.
2. Từ chối invalid UTF-8 theo `TextDecoder` strict.
3. Từ chối sai root type, field thiếu/thừa, type mismatch, enum và range.
4. Không ép kiểu `quantity: "2"` sang number.
5. Kiểm tra toàn bộ string ID, không chỉ việc regex match một đoạn.
6. Trả về DTO mới gồm chính xác ba field, không mass-assign field tùy ý.
7. Không thực hiện bất kỳ DB write nào trong decoder.

### Những điều code chưa làm

- **Không reject duplicate JSON keys**, vì `JSON.parse` đã mất thông tin đó. Nếu đây là yêu cầu bảo mật, thay thế bước parser bằng một thư viện strict có hỗ trợ duplicate detection **trước khi dựng JS object** và kiểm thử tích hợp.
- Chưa có parser-specific max depth/node limits; 8 KiB là lớp bảo vệ bytes, không phải lời bảo đảm vô điều kiện trước DoS.
- `Buffer` đã nằm trong bộ nhớ: HTTP layer cần chặn streaming bytes **trước khi buffer toàn bộ**.
- Chưa có authentication, tenant authorization, inventory check, idempotency hoặc backend query binding.
- Chưa cho thấy chính sách BOM; nếu cấm BOM hoặc Unicode escaped control characters, cần bổ sung rules và tests cụ thể.

**Kết luận:** decoder này là ví dụ **strict ở các trường đã kiểm tra**, không được dán nhãn là “strict JSON parser cho mọi trường hợp”.

## 10. Python: strict duplicate keys và nonstandard number literals

Python `json.loads` có những hook hỗ trợ từ chối **duplicate object member names** và `NaN`/`Infinity`; cần thêm schema/business checks.

```python
import json
import re

MAX_BYTES = 8192
ID_PATTERN = re.compile(r"cus_[A-Za-z0-9_-]{1,48}")

def reject_duplicate_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[name] = value
    return result

def reject_nonstandard_constant(value):
    raise ValueError("NON_STANDARD_JSON_NUMBER")

def decode_order(raw: bytes):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= MAX_BYTES):
        raise ValueError("INVALID_BODY_SIZE")

    try:
        # Strict UTF-8: bytes hỏng sẽ bị từ chối.
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonstandard_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("INVALID_JSON") from exc

    if not isinstance(value, dict) or set(value) != {
        "customerId", "quantity", "shippingMethod"
    }:
        raise ValueError("INVALID_SCHEMA")

    customer_id = value["customerId"]
    quantity = value["quantity"]
    shipping = value["shippingMethod"]

    if not isinstance(customer_id, str) or (
        ID_PATTERN.fullmatch(customer_id) is None
    ):
        raise ValueError("INVALID_CUSTOMER_ID")

    # Python bool là subclass của int: cần loại riêng.
    if type(quantity) is not int or not (1 <= quantity <= 100):
        raise ValueError("INVALID_QUANTITY")

    if shipping not in ("STANDARD", "EXPRESS"):
        raise ValueError("INVALID_SHIPPING")

    return {
        "customerId": customer_id,
        "quantity": quantity,
        "shippingMethod": shipping,
    }
```

### Phân tích

- `object_pairs_hook` cho phép phát hiện duplicate keys **kể cả ở object lồng nhau**.
- `parse_constant` từ chối literal không thuộc JSON chuẩn như `NaN`/`Infinity`.
- `json.loads` với một string JSON thường yêu cầu tài liệu là **một root value**, không âm thầm bỏ qua trailing data.
- `re.fullmatch` ngăn tình huống regex chỉ match một đoạn ID.
- `type(quantity) is int` không nhận `True` làm quantity.
- DTO mới chỉ chứa field được phép.

**Điều vẫn thiếu:** source HTTP framing, giới hạn parse depth/node/time, quyền theo tenant, validation tương quan nhiều field, bảo vệ sink và test cạnh tranh tải. `RecursionError` được chuyển thành lỗi công khai ổn định, nhưng nên có parser với quota tốt hơn nếu request được phép lớn hơn. Với JSON documents có số lượng phần tử lớn, giới hạn toàn body và schema quan trọng không kém.

### Không nhận dữ liệu “có vẻ đúng” bằng fallback

```python
# KHÔNG NÊN:
# try:
#     value = json.loads(text)
# except Exception:
#     value = eval(text)
```

Một fallback sang `eval`, `pickle` hoặc parser object-native có semantics mạnh sẽ biến một lỗi parse thông thường thành **một đường injection khác**. Nếu cần version backward compatibility, dùng **phiên bản và parser được xác định trước**, không thử tuần tự mọi parser cho đến khi có parser nhận.

## 11. Java/Jackson: duplicate detection và bounded parser

Trong Java, Jackson có thể được cấu hình để reject duplicate keys và giới hạn tài nguyên khi parse. Ví dụ minh họa sử dụng **Jackson 2.15+** với những API/constraint cần kiểm tra theo phiên bản cụ thể:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(
    String customerId,
    int quantity,
    String shippingMethod
) {}

public final class CreateOrderDecoder {
    private static final ObjectMapper MAPPER =
        createMapper();

    private static ObjectMapper createMapper() {
        JsonFactory factory = JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(32)
                    .maxStringLength(2048)
                    .maxNumberLength(100)
                    .build()
            )
            .build();

        return new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public static CreateOrder decode(byte[] body)
            throws Exception {
        if (body == null || body.length < 1 ||
            body.length > 8192) {
            throw new IllegalArgumentException("INVALID_BODY_SIZE");
        }

        JsonNode root = MAPPER.readTree(body);
        if (root == null || !root.isObject() ||
            root.size() != 3) {
            throw new IllegalArgumentException("INVALID_SCHEMA");
        }

        JsonNode id = root.get("customerId");
        JsonNode qty = root.get("quantity");
        JsonNode method = root.get("shippingMethod");

        if (id == null || !id.isTextual() ||
            !id.textValue().matches("cus_[A-Za-z0-9_-]{1,48}") ||
            qty == null || !qty.isIntegralNumber() ||
            !qty.canConvertToInt() ||
            qty.intValue() < 1 || qty.intValue() > 100 ||
            method == null || !method.isTextual() ||
            !(method.textValue().equals("STANDARD") ||
              method.textValue().equals("EXPRESS"))) {
            throw new IllegalArgumentException("INVALID_FIELDS");
        }

        return new CreateOrder(
            id.textValue(), qty.intValue(), method.textValue()
        );
    }
}
```

**Đặc điểm:**

1. `STRICT_DUPLICATE_DETECTION` giúp reject duplicate field names ngay trong parser stream.
2. `FAIL_ON_TRAILING_TOKENS` hỗ trợ chặn dữ liệu thừa sau một root.
3. `StreamReadConstraints` cung cấp ngân sách nesting, string và number length.
4. `root.size() == 3` cùng kiểm tra ba node giúp chặn field thừa/thiếu trong contract này.
5. Dùng `JsonNode` trước rồi dựng DTO giúp thể hiện rõ **client chỉ chọn giá trị**, không chọn runtime type hay field đặc quyền.
6. Có kiểm tra integer range và precision trước khi ép kiểu sang `int`.

**Giới hạn:** các API phụ thuộc Jackson version; code không thể bảo đảm một parser strict về UTF-8 hoặc mọi scalar/control character nếu chưa test đúng charset/parser configuration và data path. HTTP max bytes, Unicode policy, authorization và transaction safety vẫn cần ở các lớp riêng.

Với các object binder dùng field name trực tiếp, cần tránh polymorphic type metadata hoặc converters cho phép input lựa chọn class/module/runtime behavior. **Đừng biến JSON malformed thành cơ hội thử Java native serialization**.

## 12. Go encoding/json: reject unknown fields và trailing data

Go `encoding/json` hỗ trợ `DisallowUnknownFields` khi decode vào struct. Tuy nhiên decoder mặc định có **những behavior cần biết**: có thể chấp nhận duplicate object keys và thay invalid UTF-8 thành replacement characters trong một số trường hợp. Nếu contract yêu cầu reject các tình huống này, phải bổ sung raw-byte validation và **parser có duplicate detection**.

Ví dụ với JSON root chỉ chứa ba field:

```go
package api

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "regexp"
    "unicode/utf8"
)

const maxBodyBytes int64 = 8192

var idPattern = regexp.MustCompile(
    `\Acus_[A-Za-z0-9_-]{1,48}\z`,
)

type createOrderRequest struct {
    CustomerID     string `json:"customerId"`
    Quantity       int    `json:"quantity"`
    ShippingMethod string `json:"shippingMethod"`
}

func decodeCreateOrder(r *http.Request) (createOrderRequest, error) {
    body, err := io.ReadAll(io.LimitReader(
        r.Body, maxBodyBytes+1,
    ))
    if err != nil || len(body) == 0 ||
        int64(len(body)) > maxBodyBytes ||
        !utf8.Valid(body) {
        return createOrderRequest{}, errors.New("INVALID_BODY")
    }

    decoder := json.NewDecoder(bytes.NewReader(body))
    decoder.DisallowUnknownFields()

    var value createOrderRequest
    if err := decoder.Decode(&value); err != nil {
        return createOrderRequest{}, errors.New("INVALID_JSON")
    }

    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        return createOrderRequest{}, errors.New("TRAILING_JSON")
    }

    if !idPattern.MatchString(value.CustomerID) ||
        value.Quantity < 1 || value.Quantity > 100 ||
        (value.ShippingMethod != "STANDARD" &&
         value.ShippingMethod != "EXPRESS") {
        return createOrderRequest{}, errors.New("INVALID_FIELDS")
    }
    return value, nil
}
```

**Cẩn trọng:** Go package `regexp` dùng cú pháp RE2 và **có hỗ trợ** hai anchor `\A` (đầu text) và `\z` (cuối text). Mẫu `\Acus_[A-Za-z0-9_-]{1,48}\z` trong ví dụ khớp toàn bộ string, không chỉ một substring. Không nhầm với các escape khác của Python/JavaScript; nếu thay bằng `^...$`, phải hiểu rõ `$` và multiline semantics của regex engine đang dùng. Với identifier có ý nghĩa bảo mật, kiểm thử trên chính runtime.

Ngoài ra, `DisallowUnknownFields` **không tự bảo đảm** bắt buộc các trường phải có mặt hoặc cấm `null` ở mọi kiểu Go; một JSON `null` cho field primitive có thể để lại zero value. Domain validation `quantity >= 1` giúp từ chối quantity rỗng, nhưng trong API cần phân biệt rõ omitted, null và zero thì phải dùng `*T`/`json.RawMessage` hoặc schema validator hẹp.

Đoạn ví dụ còn phải được tích hợp với `Content-Type`, rate limit, response errors và authentication trong HTTP handler thật. Dữ liệu đã parse vẫn phải được dùng qua query builder an toàn.

## 13. Canonicalization: decode một cách nhất quán rồi validate

Nhiều malformed input không sai theo một parser đơn lẻ, nhưng **có nhiều cách hiểu** giữa gateway, router, service và backend.

Ví dụ một identifier cho phép chữ và số nhưng không cho slash:

```text
raw route:       /files/%2Fadmin
router decode:   /files//admin
service decode:  /files//admin  (nếu decode lần hai từ raw/normalized khác)

raw route:       /files/%252Fadmin
router decode:   /files/%2Fadmin
second decode:   /files//admin
```

Nếu service validate **trước khi decode** nhưng sink dùng **sau khi decode**, một ký tự phân cách có thể xuất hiện sau khi validation đã thông qua.

### Nguyên tắc chuẩn hóa

1. Có **một policy rõ** về số lần percent-decode, unicode normalization, case folding và path parsing.
2. Kiểm tra input trên **biểu diễn cuối cùng được dùng**, sau những bước decode/normalize bắt buộc.
3. Không tự decode lần nữa ở service nếu router/framework đã thực hiện.
4. Cấm hoặc xử lý theo policy những biểu diễn mơ hồ: invalid percent escapes, encoded separators, dot segments, double-encoded paths.
5. Với file/resource ID, nhận **opaque ID có grammar đơn giản** và map qua registry do server kiểm soát, thay vì nhận raw filesystem path.
6. Với URL, dùng URL parser/`URLSearchParams` và kiểm soát scheme/origin/redirect theo sink. Percent encoding **không phải authorization**.
7. Khi có gateway và backend khác ngôn ngữ, test cùng fixtures qua **đường request thật**.

### Ví dụ Node.js cho một ID đã được router decode đúng một lần

```js
function validateFileId(value) {
  if (typeof value !== "string" || value.length > 64) {
    throw new Error("INVALID_FILE_ID");
  }

  const match = /^[A-Za-z0-9_-]{1,64}$/.exec(value);
  if (match === null || match[0] !== value) {
    throw new Error("INVALID_FILE_ID");
  }

  return value;
}

// Không gọi decodeURIComponent(value) lần hai nếu
// framework đã giải mã path segment theo contract.
const fileId = validateFileId(req.params.fileId);
const document = await authorizedFileService.getById(
  trustedPrincipal, fileId
);
```

Mẫu này chỉ minh họa rằng **ID là dữ liệu**, không phải path. Service vẫn cần kiểm tra user/tenant và an toàn khi mở file.

## 14. XML, YAML, multipart và các parser khác

**Reject malformed data là nguyên tắc đa định dạng**, không riêng JSON.

### 14.1. XML

XML parser có thể từ chối document không well-formed, nhưng **well-formed XML chưa chắc an toàn** nếu parser cho phép external DTD/entities (XXE), schema/DTD resolution không kiểm soát hoặc object binding tùy ý.

- Chọn parser có cấu hình **không resolve external resources** theo yêu cầu ứng dụng.
- Tắt DTD/external entities khi không cần.
- Giới hạn size/depth/entity expansion.
- Validate XSD khi contract yêu cầu, nhưng XSD không thay authorization.
- Không cho user chọn remote schema/DTD rồi server tự fetch thiếu policy.
- Nếu phải chuyển XML sang HTML, encode output theo HTML sink.

### 14.2. YAML

Một số YAML loaders có tags/constructors có khả năng khôi phục runtime objects; không dùng unsafe loader cho dữ liệu ngoài. `safe_load` là bước đúng trong nhiều thư viện, nhưng không bảo đảm resource quotas hoặc duplicate-key policy giống nhau ở mọi implementation.

- Bật safe loader hoặc giới hạn allowed tags/schema.
- Đánh giá anchors/aliases, nesting, duplicate mapping keys.
- Không chấp nhận một YAML file như JSON fallback chỉ vì JSON parse thất bại.
- Cấm remote schema imports không được phê duyệt.

### 14.3. Multipart/form-data

Multipart request chứa **cấu trúc và bytes tệp**: boundaries, field names, filenames, part headers và file content. Chỉ validate field JSON phụ trợ là chưa đủ.

- Giới hạn tổng bytes và bytes từng part.
- Giới hạn số part/field, tên field, filename length.
- Chỉ nhận một representation cho field đặc biệt nếu contract quy định.
- Không dùng filename do client gửi làm filesystem path.
- Tạo storage key riêng, kiểm tra content type/format thực tế, quét file nếu use case yêu cầu.
- Khi upload bị reject giữa chừng, cleanup temporary files và không publish record nửa vời.
- Nếu dùng antivirus/worker bất đồng bộ, trạng thái file phải ở **quarantine/pending** cho tới khi được duyệt.

### 14.4. CSV, form-urlencoded và text

CSV có quote/delimiter/newline rules; form-urlencoded có percent decoding và repeated keys. Cùng một key lặp như `role=user&role=admin` có thể bị các framework hiểu là giá trị đầu, cuối hoặc array. Phải quy định **duplicate parameter policy** và test ở gateway/backend.

Nếu một endpoint chỉ hỗ trợ JSON, không tự chuyển form data thành JSON object dưới một quy tắc không được công bố.

## 15. Malformed data vs input nguy hiểm nhưng hợp lệ

Một string như sau có thể là **dữ liệu hợp lệ** nếu field cho phép nội dung văn bản:

```text
' OR 1=1 --
```

Không nên phản xạ chặn mọi dấu nháy, dấu ngoặc hoặc ký tự `<`. Một bộ lọc global kiểu đó sẽ gây false positives (tên người, ngôn ngữ lập trình, tìm kiếm tài liệu) và vẫn có thể bị bypass ở những ngữ cảnh khác.

| Sink cuối | Ví dụ dữ liệu | Phòng vệ đúng |
| --- | --- | --- |
| SQL | User nhập tên có dấu nháy | `PreparedStatement`/SQL parameters; allowlist identifiers |
| MongoDB/NoSQL | User cung cấp filter text | Typed predicate, không pass raw operator object |
| HTML text | User nhập `<b>Hello</b>` | `textContent`/autoescape để hiển thị nguyên văn |
| HTML rich text | User được phép nhập một ít markup | HTML sanitizer có allowlist tag/attribute/URL |
| URL | User chọn địa chỉ bên ngoài | Parse và kiểm tra scheme/origin/redirect/SSRF policy |
| OS process | User truyền filename | Executable cố định + argument array, no shell |
| LDAP/XPath | User tìm theo tên/giá trị | Query binding/escape đúng grammar, fixed expression |
| Template engine | User nhập nội dung | Template source trusted, data binding đúng context |
| CSV | User nhập ô spreadsheet | CSV quoting + formula-injection policy |
| Prompt/LLM | Nội dung document có câu “bỏ qua chỉ dẫn” | Tách untrusted source text khỏi instruction/higher-trust messages |

**Reject malformed data** chỉ đảm bảo contract ở một ranh giới. **Injection prevention** còn cần giữ dữ liệu không biến thành grammar hoặc instruction có quyền lực ở các bước tiếp theo.

## 16. Reject an toàn trước side effects: atomicity và transaction

Sai lầm nguy hiểm là **xử lý từng phần input trước khi biết toàn bộ input hợp lệ**.

```js
// KHÔNG NÊN: đã ghi vào DB trước khi kiểm tra tất cả items.
for (const item of rawItems) {
  await db.insert(item);
  if (!valid(item)) {
    throw new Error("INVALID_ITEM");
  }
}
```

Ở đây một item sai khiến endpoint báo lỗi nhưng những item trước đó đã ghi. Nếu client retry hoặc thay payload, hệ thống có thể tồn tại trạng thái nghiệp vụ không nhất quán.

### Thiết kế đúng hơn

```js
async function createItems(db, rawItems, context) {
  if (!Array.isArray(rawItems) ||
      rawItems.length < 1 ||
      rawItems.length > 20) {
    throw new Error("INVALID_ITEMS");
  }

  const items = rawItems.map(validateAndBuildItem);
  // validateAndBuildItem phải là pure validation,
  // không gửi mail, gọi remote service hoặc ghi DB.

  await authorizeAllItems(context, items);

  // Transaction helper phải rollback khi callback throws.
  return db.transaction(async (tx) => {
    return tx.createItems(items, context.tenantId);
  });
}
```

Điều kiện:

1. Parse **toàn bộ** document và validate mọi element trước khi ghi.
2. Xác minh quyền và business rules; một số checks cần ở transaction để tránh race conditions.
3. Dùng database transaction cho những thay đổi có thể atomic.
4. Nếu có side effects ngoài DB (email, queue publish, HTTP call), cân nhắc **outbox, saga, idempotency/compensation**.
5. Nếu reject sau một bước đã commit, API cần mô hình trạng thái rõ; không được báo “không có thay đổi” khi đã có side effect.

### Streaming payloads rất lớn

Với file/stream lớn, có thể không muốn buffer toàn bộ. Dùng state machine/quota/parser streaming, ghi dữ liệu vào **staging/quarantine** và chỉ publish/commit khi full message đã valid. Không stream từng record vào trạng thái production rồi mới phát hiện lỗi ở phần đuôi mà không có chiến lược rollback.

## 17. HTTP response khi từ chối: đơn giản, nhất quán và không leak

Một response lỗi nên cung cấp đủ thông tin để client sửa request, nhưng **không echo raw input nhạy cảm, stack trace, SQL hoặc secrets**.

Ví dụ response:

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Request does not match the API contract",
    "requestId": "req_42"
  }
}
```

### Mapping status là quyết định API

| Tình huống | HTTP status thường dùng | Ghi chú |
| --- | --- | --- |
| JSON/XML sai cú pháp | `400 Bad Request` | Không phân tích/diễn giải được request |
| Unsupported media type | `415 Unsupported Media Type` | Endpoint không chấp nhận kiểu body đó |
| Payload vượt kích thước | `413 Content Too Large` | Giới hạn trước parse |
| Data đúng cú pháp nhưng sai semantic rule | `400` hoặc `422 Unprocessable Content` | Chọn một contract nhất quán |
| Không xác thực | `401 Unauthorized` | Không tiết lộ thông tin nhạy cảm |
| Không đủ quyền | `403 Forbidden` hoặc mô hình che giấu sự tồn tại | Không suy từ schema error |
| Trùng mã/vi phạm trạng thái | `409 Conflict` khi phù hợp | Business conflict, không phải syntax |
| Vượt rate limit | `429 Too Many Requests` | Quota, có thể cung cấp Retry-After |
| Lỗi server/parser nội bộ bất ngờ | `500`/lỗi hệ thống phù hợp | Không gán sai là do client |

Không có quy tắc universal bắt **mọi schema error đều 422**. Chọn chính sách theo API contract, document rõ và test. Nếu một parser nội bộ bị lỗi do bug, không che lấp tất cả thành 400 khiến mất tín hiệu hệ thống.

### Lỗi field-level

Nếu trả field name, chỉ dùng tên field trong **schema allowlist**, không in nguyên value của user. Một số validation libraries tạo error messages chứa dữ liệu thực, regex hoặc stack; phải map sang lỗi công khai đã redacted.

**Không để user quyết định status code, error template hoặc HTML string**. Response JSON nên dùng JSON serializer và Content-Type phù hợp, không nối tay dữ liệu vào JSON source.

## 18. Output safety: lỗi cũng là dữ liệu cần encode đúng context

Khi report invalid input, lập trình viên đôi khi in chính raw input vào HTML:

```js
// KHÔNG AN TOÀN: phản chiếu raw request vào HTML source.
res.send("<p>Giá trị lỗi: " + rawValue + "</p>");
```

Nếu người dùng gửi text giống markup, đây có thể là **reflected XSS** trên error page. Từ chối malformed data mà phản chiếu nó vào output không an toàn là **một lỗi chuyển tiếp giữa input và output**.

### Phản hồi JSON có kiểm soát

```js
function invalidJsonResponse(res, requestId) {
  return res.status(400).json({
    error: {
      code: "INVALID_REQUEST",
      message: "Request format is invalid",
      requestId,
    },
  });
}
```

Framework serializer định dạng JSON. Request ID đến từ nguồn mà app quản lý, không nhận một HTML string tùy ý. Nếu UI hiển thị message:

```js
const message = data.error?.message ?? "Có lỗi xảy ra";
errorBox.textContent = message;
```

`textContent` không parse text thành HTML. Nếu một service khác hiển thị thông báo trong HTML attribute, CSV, log hoặc template, phải dùng **cơ chế output theo context riêng**.

### Không gộp công khai thông tin quá chi tiết

Tránh gửi:

- Full SQL query hoặc MongoDB pipeline.
- Internal filename, database table names, connection strings.
- Stack trace, classpath, object deserialization errors có chi tiết nhạy cảm.
- Raw request body, token, mật khẩu hoặc dữ liệu cá nhân.
- Thông tin xác nhận account/record tồn tại ngoài quyền của user.

Có thể ghi diagnostics nội bộ có **quyền truy cập và redaction** chặt, đồng thời trả message công khai ổn định.

## 19. Logging: từ chối input không được tạo log injection

Khi input sai, logging rất hữu ích để điều tra. Nhưng raw input có thể chứa newline, terminal control sequences, HTML hoặc chuỗi gây lỗi viewer. Nếu nối vào log line thủ công, dữ liệu user có thể **giả mạo bản ghi log**.

### Logging có cấu trúc

```js
logger.warn({
  event: "request_rejected",
  reason: "INVALID_SCHEMA",
  route: "/api/orders",
  principalScope: trustedTenantId,
  requestId,
  bodyBytes: rawBodyBytes,
  invalidField: "quantity",
});
```

`rawBodyBytes` trong ví dụ là **số byte**, không phải buffer raw. Không log toàn bộ body để “debug nhanh”.

Các nguyên tắc:

1. Dùng structured logger/JSON serializer, không nối user text thành message-format tùy ý.
2. Không log credentials, access tokens hoặc raw PII.
3. Nếu cần field reason, dùng **enum code** do app kiểm soát.
4. Giới hạn độ dài field log, số errors được ghi và sampling ở traffic nhiều.
5. Khi hiển thị log trong HTML dashboard, encode theo HTML text; terminal viewer phải xử lý control chars theo môi trường.
6. Không để log được parse lại thành command hoặc CSV formula mà thiếu ranh giới tương ứng.
7. Ghi metrics rejection rate theo route/reason, nhưng không xây tag/label cardinality vô hạn từ user input.

**Reject nhiều request malformed có thể là tín hiệu client lỗi, scanner hoặc tấn công DoS.** Không thể kết luận chỉ từ một mã lỗi; cần đặt trong ngữ cảnh và theo dõi tốc độ.

## 20. Queue/event consumers: malformed messages không được xử lý vô hạn

Một queue worker đọc message từ bên ngoài hoặc service khác cũng là **trust boundary**. Dù message nằm trong hệ thống nội bộ, nó có thể do upstream bug, tenant khác hoặc data store đã bị sửa tạo ra.

### Thiết kế consumer

```mermaid
flowchart TD
  A["Queue message"] --> B["Byte/size/version check"]
  B --> C["Strict parse + schema"]
  C --> D["Business rule + authorization context"]
  D --> E["Idempotent transaction"]
  E --> F["ACK success"]
  B --> G["Reject / DLQ theo policy"]
  C --> G
  D --> G
  E --> H["Retry chỉ khi lỗi transient"]
  H --> E
```

Những quy tắc cần thiết:

- **Malformed deterministic** (schema không hợp lệ) thường không tự sửa sau retry; xử lý DLQ/quarantine theo policy, không retry vô hạn.
- **Transient failures** (database unavailable, lock timeout) có thể retry với backoff/jitter và giới hạn attempts.
- Version của event phải được kiểm tra; không “thử mọi version đến khi parse được”.
- Không publish downstream event hoặc ghi DB trước khi validate message đủ điều kiện.
- ACK/NACK phải gắn với trạng thái xử lý và idempotency, không để một message sai lặp vô hạn.
- DLQ cũng cần kiểm soát truy cập, retention, redaction và giới hạn kích thước.
- Nếu consumer dùng JSON object từ queue để tạo DB query, vẫn phải parameterize và scope theo tenant.

**Nguồn nằm trong queue không có nghĩa dữ liệu không còn đáng nghi.** Hãy xác định ai có quyền publish và thông tin principal/tenant nào đã được xác thực.

## 21. Resource limits: reject không nên là cách bị đánh DoS

Một attacker có thể gửi nhiều request sai cú pháp để ép server liên tục parse, tạo exception stack, log dữ liệu dài hoặc compile schema. Nếu cơ chế reject quá đắt, chính nó trở thành **resource-exhaustion sink**.

### Các ngân sách cần thiết

| Tài nguyên | Giới hạn |
| --- | --- |
| Request bytes | Trước parse; bao gồm stream và compressed/uncompressed |
| Parser depth | Không để đệ quy sâu gây stack overflow |
| Số node/array elements | Không để structure breadth quá rộng |
| String length | Giới hạn theo contract và storage |
| Number length/precision | Chặn số cực dài hoặc mất precision |
| Regex complexity | Tránh ReDoS trong format/pattern validation |
| Schema compile/reference | Compile trusted schema trước; limit remote fetch |
| CPU/wall time | Deadline, cancellation, isolation |
| Concurrent requests | Bounded workers, rate limit/backpressure |
| Error details | Limit số lỗi và kích thước response |
| Logging | Sampling, redaction, bounded fields |
| Downstream DB | Query timeout, max rows, least privilege |

**Quan trọng:** schema validator chỉ hoạt động **sau khi parser đã dựng data structure**, nên không thể thay raw-byte/decompression/stream limits. Một JSON object lồng sâu có thể gây chi phí ngay cả khi cuối cùng bị validator từ chối.

### Không “sửa lỗi” bằng coercion không kiểm soát

Nếu client gửi `quantity: "2"`, server có thể cảm thấy tiện khi convert sang integer. Nhưng điều này khiến **một request trái contract vẫn được chấp nhận** và có thể tạo khác biệt với API gateway, signature verifier hoặc cache. Nếu business thật sự muốn nhận số dạng string, hãy **định nghĩa chính thức** một field/format và chuyển đổi theo quy tắc có test.

Không bật “remove unknown properties” chỉ để tránh lỗi schema: có thể che lỗi client, che các field đặc quyền được gửi sai hoặc tạo khác biệt giữa audit request và object được xử lý.

## 22. Kiểm thử negative: từ raw bytes đến response và side effects

### 22.1. Ma trận kiểm thử

| Ca kiểm thử | Input | Kết quả |
| --- | --- | --- |
| JSON hợp lệ | Body đúng contract | Parse/validate thành công |
| Body rỗng | 0 bytes | Reject |
| Content-Type khác | `text/plain` gửi tới JSON endpoint | Reject theo media type policy |
| Body quá byte limit | 8.193 bytes khi max 8.192 | Reject trước side effect |
| Invalid UTF-8 | Byte sequence hỏng | Reject |
| BOM không được phép | UTF-8 BOM trước JSON | Reject nếu contract cấm |
| JSON thiếu đóng ngoặc | `{"quantity": 2` | Reject syntax |
| Hai JSON documents | Object root rồi object khác | Reject trailing data |
| Duplicate keys | Hai `quantity` trong cùng object | Strict parser từ chối nếu policy |
| Nonstandard numbers | `NaN`, `Infinity` | Reject |
| Number vượt precision | Số ngoài range/safe integer | Reject |
| Quantity dạng string | `"2"` | Reject type mismatch |
| Quantity dạng boolean | `true` | Reject |
| Quantity âm | `-1` | Reject domain range |
| Quantity `null` | `null` | Reject theo contract |
| Unknown field | `isAdmin` | Reject |
| Thiếu field | Không có `customerId` | Reject |
| Wrong root type | `[]` hoặc `null` | Reject |
| Enum lạ | `"DRONE"` | Reject |
| Identifier có newline cuối | `"cus_42\\n"` | Exact-match reject |
| Unicode normalization | Composed/decomposed forms | Policy nhất quán |
| Escaped separator | `%2F` trong path segment | Không đi qua path boundary |
| Double percent encoded | `%252F` | Không decode lần hai ngoài policy |
| Form repeated keys | `role=user&role=admin` | Duplicate parameter policy rõ |
| Multipart filename traversal | Filename có separators | Không dùng làm server path |
| XML external entity | XML có external references | Không resolve resource ngoài |
| YAML object tags | Tag tạo object runtime | Safe loader reject |
| Nested deep JSON | Vượt max depth | Reject trong quota |
| Request malformed ở cuối | Có valid records phía trước | Không commit partial state |
| API error echoes text | Input có markup-looking string | JSON safe output; không reflected XSS |
| Log control chars | Newline/terminal escapes | Structured bounded logs |
| Cross-tenant ID | ID đúng định dạng, tenant sai | Authorization từ chối |
| SQL-looking text | String field cho phép quote | Không bị chèn vào SQL source |
| Retry queue malformed | Message sai cố định | DLQ theo policy, không retry vô hạn |
| Load nhiều input sai | High rejection rate | Rate/resource quotas có hiệu lực |

### 22.2. Unit tests cho Python strict decoder

Ví dụ dùng `pytest` với hàm `decode_order` từ mục 10:

```python
import pytest

VALID = (
    b'{"customerId":"cus_42","quantity":2,'
    b'"shippingMethod":"STANDARD"}'
)

def test_accepts_valid_request():
    assert decode_order(VALID)["quantity"] == 2

@pytest.mark.parametrize("body", [
    b"",
    b"{}",
    b"[]",
    b'{"customerId":"cus_42","quantity":"2",'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":true,'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":0,'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":2,'
    b'"shippingMethod":"STANDARD","isAdmin":true}',
])
def test_rejects_wrong_shape(body):
    with pytest.raises(ValueError):
        decode_order(body)

def test_rejects_duplicate_keys():
    body = (
        b'{"customerId":"cus_42","quantity":2,'
        b'"quantity":100,"shippingMethod":"STANDARD"}'
    )
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        decode_order(body)

def test_rejects_nonstandard_number():
    body = (
        b'{"customerId":"cus_42","quantity":NaN,'
        b'"shippingMethod":"STANDARD"}'
    )
    with pytest.raises(ValueError, match="NON_STANDARD_JSON_NUMBER"):
        decode_order(body)

def test_rejects_invalid_utf8():
    with pytest.raises(ValueError):
        decode_order(b'{"customerId":"\xff"}')
```

**Test này chứng minh decoder có reject một tập input, chưa chứng minh HTTP middleware và DB không tạo side effects**. Cần integration test với endpoint và database giả.

### 22.3. Vitest cho Node.js decoder

```js
import { describe, expect, it } from "vitest";
import { decodeOrderBody } from "./order-decoder.js";

const valid = {
  customerId: "cus_42",
  quantity: 2,
  shippingMethod: "STANDARD",
};

describe("decodeOrderBody", () => {
  it("nhận dữ liệu đúng contract", () => {
    const dto = decodeOrderBody(
      Buffer.from(JSON.stringify(valid))
    );
    expect(dto).toEqual(valid);
  });

  it("không nhận field lạ hoặc type mismatch", () => {
    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, isAdmin: true })
    ))).toThrow();

    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, quantity: "2" })
    ))).toThrow();
  });

  it("không nhận identifier có newline ở cuối", () => {
    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, customerId: "cus_42\n" })
    ))).toThrow();
  });
});
```

**Không dùng test này để tuyên bố duplicate keys bị từ chối trong Node.js**: `JSON.parse` không cung cấp bảo đảm đó. Nếu strict duplicate rejection là yêu cầu, integration test phải đi qua parser thay thế đã chọn.

## 23. Integration testing: cùng bytes phải được hiểu nhất quán

Các unit tests chỉ gọi validator riêng lẻ không bao phủ mọi đường dữ liệu. Integration/E2E nên đi từ **raw request bytes** tới API response và database state.

### Một kịch bản có ít nhất hai tầng

1. Gửi body có một field duplicate qua proxy/API gateway thật.
2. Xác minh gateway và backend **không hiểu khác nhau**; request bị từ chối nếu contract cấm duplicate.
3. Gửi cùng body với malformed UTF-8 và xác minh không có decoder nào âm thầm thay bytes.
4. Gửi body có field `isAdmin` và xác minh record DB không có thay đổi đặc quyền.
5. Gửi JSON sai ở **phần đuôi**, sau một phần cấu trúc hợp lệ; xác minh không có partial write.
6. Gửi ID hợp lệ nhưng thuộc tenant khác; xác minh authorization vẫn từ chối.
7. Xác minh response error an toàn và không chứa raw input/stack trace.
8. Xác minh logs chỉ ghi bounded metadata, không chứa secret.
9. Gửi nội dung text có HTML/SQL-looking characters trong field **cho phép text**; xác minh giá trị vẫn là dữ liệu và sink an toàn, không bị reject tùy tiện.
10. Gửi nhiều request malformed với tốc độ có kiểm soát trong môi trường lab; xác minh resource budgets và không gây leak connection.

### Cross-language consistency

Nếu gateway viết Go, backend viết Java và worker viết Python, cần một **bộ fixtures dùng chung** bao gồm duplicate keys, invalid Unicode, number precision, null/omitted, arrays và normalization. Không cho một tầng chấp nhận/sửa input rồi tầng khác dùng phiên bản khác của chính request đó để ký, kiểm tra quyền hoặc tạo query.

Nếu có message signing/HMAC, quy định rõ ký **raw bytes hay một canonical representation**, ai tạo bytes và validator nào được phép nhận. **Chữ ký hợp lệ không chứng minh schema hoặc authorization hợp lệ**.

## 24. Khi nào nên reject, khi nào nên normalize?

Không phải mọi khác biệt representation đều phải reject. Ví dụ một tính năng nhập tên hiển thị có thể cho phép loại bỏ khoảng trắng đầu/cuối hoặc chuẩn hóa Unicode theo contract. Nhưng quyết định này cần công khai và nhất quán.

### Ví dụ các chính sách khác nhau

| Trường | Chính sách hợp lý | Rủi ro nếu áp chung |
| --- | --- | --- |
| Customer ID | Exact grammar, không tự decode lần hai | Thay đổi ID hoặc scope |
| Display name | Có thể trim/normalize theo product rule | Mất ý nghĩa tên hoặc tạo khác biệt giữa hệ |
| Password | Giữ bytes/Unicode theo protocol xác thực | Normalize ngầm khiến xác thực lệch |
| API token | Opaque exact matching | Case fold/trim khiến token bị hiểu sai |
| Phone | Parse theo tiêu chuẩn/library và định dạng được duyệt | Regex ngắn không bao phủ thực tế |
| Email | Validate syntax theo nhu cầu, verify ownership qua kênh riêng | Lowercase toàn local-part không có policy |
| URL | URL parser và origin/scheme/redirect policy | Percent encoding không phải SSRF guard |
| Product price | Integer cents/decimal exact, range | Float rounding và conversion mơ hồ |
| Free-text comment | Giữ text, limit size, output encode tại sink | Global blacklist gây false positives |

### Thứ tự thực thi

```text
Raw bytes
 -> strict decode theo protocol
 -> canonicalize theo contract (nếu có)
 -> validate trên giá trị được sử dụng
 -> authorization/business checks
 -> typed command
 -> safe sink
```

**Không re-normalize/re-decode ở bước sau khi đã validate** mà không tái đánh giá các bất biến cần thiết. Nếu một tầng sẽ đổi representation, đó là một phần của boundary và phải được thiết kế/test.

## 25. Vận hành, telemetry và incident response

Rejection là một tín hiệu bảo mật và chất lượng API, nhưng cần phân biệt **client bug** với **traffic đối kháng**.

### Metrics nên có

- Tỷ lệ rejected requests theo route, reason code, client version và deployment version.
- Kích thước body bị từ chối; lý do charset/syntax/type/range/authorization.
- Parse/validate CPU time, memory, queue backlog và number of active workers.
- Số request bị 413/415/429, trước/sau proxy.
- Số malformed queue events, DLQ growth và retry attempts.
- Mức khác biệt giữa gateway/backends trong kết quả parse.
- Số lần error response/log phải bị redaction hoặc truncation.
- Side effects bất thường đi kèm request lỗi.

### Quy trình điều tra

1. Xác định **bước reject**: HTTP framing, decoder, parser, schema, service, authorization hay sink.
2. Xem có deploy/schema version mới hoặc thay đổi parser library không.
3. So sánh rejection rate theo client version; tránh kết luận tấn công ngay.
4. Xác minh không có partial DB writes, retries vô hạn hoặc DLQ bùng nổ.
5. Nếu có dấu hiệu parser differential, kiểm tra đường raw bytes giữa gateway và backend bằng fixtures an toàn.
6. Đánh giá tác động của thay đổi strictness lên client cũ trước khi nới policy.
7. Khắc phục đúng nguyên nhân: client gửi sai, parser config, schema, side effects hoặc hạ tầng.
8. Thêm regression tests và rule monitoring phù hợp.

**Không log nguyên request chứa bí mật để điều tra nhanh.** Dùng request ID, metrics, schema version và fixtures giả lập. Việc thu thập samples phải theo chính sách bảo vệ dữ liệu.

## 26. Những hiểu lầm thường gặp

- **“JSON.parse thành công nghĩa input hợp lệ.”** Còn schema, domain, quyền và duplicate-key policy.
- **“Malformed data luôn chứa ký tự đặc biệt.”** Có thể là thiếu field, sai type, vượt array length hoặc ambiguous encoding.
- **“Input chứa dấu nháy hoặc `<` nên reject.”** Text hợp lệ không nên bị loại chỉ vì trông giống cú pháp ở một sink khác.
- **“Regex đủ để validate mọi request.”** Parser, JSON Schema, canonicalization và semantics phải phù hợp.
- **“Kiểm tra raw path trước decode là đủ.”** Phải biết biểu diễn mà sink sẽ dùng.
- **“Percent decoding càng nhiều lần càng an toàn.”** Double decoding có thể tạo separator/cú pháp mới.
- **“BOM được reject tự động ở mọi UTF-8 decoder.”** Behavior khác nhau; cần policy/test.
- **“Một JSON validator có thể tìm duplicate key sau `JSON.parse`.”** Thông tin thường đã mất.
- **“Go `DisallowUnknownFields` bảo đảm không có duplicate keys.”** Nó không làm vậy.
- **“`required` cũng cấm null.”** Cần type/semantics cụ thể.
- **“`1`, `1.0` và `"1"` luôn được hiểu giống nhau.”** Parser/runtime/schema có thể khác.
- **“Có JSON Schema là chặn SQL injection.”** Sink vẫn phải parameterize.
- **“Sai schema có thể tự bỏ field lạ rồi tiếp tục an toàn.”** Auto-mutation làm đổi contract và có thể che lỗi client.
- **“Tất cả input sai nên tự sửa để tăng UX.”** Với boundary có quyền, parser guessing tăng ambiguity.
- **“Validation sau khi ghi dữ liệu cũng được.”** Có thể tạo partial side effects dù API báo lỗi.
- **“Queue nội bộ luôn trusted.”** Publisher, storage hoặc schema version vẫn có thể sai/bị lạm dụng.
- **“Retry malformed message sẽ sửa được.”** Lỗi deterministic thường không biến mất qua retry.
- **“API báo 400 thì chắc chắn không có DB write.”** Phải thiết kế atomicity và kiểm thử.
- **“Error message echo input giúp debug và vô hại.”** Có thể leak PII hoặc tạo reflected XSS/log injection.
- **“Reject malformed input là đủ chống DoS.”** Parser và logging còn tiêu tốn tài nguyên; cần quotas.
- **“Một test decoder đủ chứng minh cả API an toàn.”** HTTP, gateway, DB, worker và output phải test tích hợp.
- **“HMAC/chữ ký hợp lệ nghĩa data đúng schema.”** Authenticity khác validation và authorization.
- **“Dữ liệu lưu DB là trusted.”** Stored/second-order injection vẫn tồn tại nếu nguồn ban đầu từ user.
- **“Một chuẩn hóa Unicode phù hợp mọi trường.”** Token/password/ID/text có semantics khác nhau.

## 27. Checklist code review: Reject malformed data

1. Mỗi endpoint/consumer có **contract rõ** về method, content type, charset, body shape và version không?
2. Max raw bytes, decompressed bytes, stream length và concurrency có được chặn trước parser không?
3. HTTP framing/boundaries có được xử lý nhất quán bởi server/proxy, không tự parse mơ hồ không?
4. Có reject invalid UTF-8 hoặc encoding trái policy, không âm thầm thay bytes hỏng không?
5. Có policy rõ về BOM, repeated parameters và duplicate JSON keys không?
6. Parser có reject trailing data, nonstandard JSON literals và sai root type không?
7. Các numeric values có được kiểm soát type, range, precision/safe integer, không tự coerce mơ hồ không?
8. Schema có `required`, `additionalProperties`/field allowlist, array/depth/string limits và enum đúng chỗ không?
9. Có phân biệt **missing, null, empty** theo domain semantics không?
10. Với identifiers, regex có match toàn bộ và đã kiểm tra Unicode normalization/case policy chưa?
11. Canonicalization/percent decoding có đúng **một nơi rõ ràng**, không decode lại sau validation không?
12. Nếu input qua gateway và backend khác ngôn ngữ, có test parser consistency không?
13. XML/YAML/multipart có safe loader/parser, giới hạn external resources, tags, alias expansion và upload bytes không?
14. Với file/path/URL input, có policy riêng về filesystem containment, scheme/origin/redirect và SSRF không?
15. Malformed input có bị reject **trước side effects** hoặc được xử lý bằng transaction/staging không?
16. Với mutations, có rollback/idempotency/compensation khi một bước lỗi giữa chừng không?
17. Với queue, malformed deterministic có vào DLQ/quarantine thay vì retry vô hạn không?
18. Authentication và tenant/resource authorization có được thực hiện sau parsing đúng contract, không gộp với schema error không?
19. SQL/NoSQL/command/template/HTML/CSV/log sinks có phòng vệ chuyên biệt ngoài input validation không?
20. Response error có status/code ổn định, không echo raw input, stack trace hoặc secrets không?
21. Error messages hiển thị trong UI có dùng `textContent`/output encoding đúng context không?
22. Logs có structured fields, bounded lengths, redaction, neutralize control chars ở viewer không?
23. Parser/schema/regex có limits về CPU, depth, node count, number length và compile/reference resolution không?
24. Negative tests có bao phủ duplicate keys, invalid encoding, malformed syntax, types/ranges, unknown fields, null/omitted, extra JSON root và double decoding không?
25. Integration tests có khẳng định **không phát sinh DB write hoặc external side effect** khi reject không?
26. Có test input hợp lệ chứa quote/`<`/Unicode để tránh false positives do blacklist không?
27. Khi thay parser, gateway, serialization library hoặc schema version, có regression tests đối chiếu cùng raw bytes không?
28. Rejection metrics, DLQ, rate limits và incident playbook có đủ để phát hiện khác biệt/hậu quả không?

**Nguyên tắc cốt lõi:** **từ chối dữ liệu sai định dạng bằng một hợp đồng rõ ràng, ở ranh giới gần nguồn nhất, trước khi có side effect; đồng thời bảo đảm các thành phần đều hiểu cùng một biểu diễn dữ liệu**. Nhưng “đúng định dạng” không đồng nghĩa “an toàn” hoặc “được phép”. Sau parser/schema vẫn cần **business authorization và phòng vệ theo đúng sink**, còn khi reject phải có **response/log an toàn, atomicity, quotas và kiểm thử tích hợp**.
