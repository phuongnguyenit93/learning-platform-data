# Phân biệt mô hình trong bộ nhớ và định dạng trao đổi

> **Chương:** Tuần tự hóa  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Phân biệt cấu trúc dữ liệu tối ưu cho một tiến trình đang chạy với hợp đồng dữ liệu được trao đổi giữa tiến trình, hệ thống, ngôn ngữ và các phiên bản phần mềm.

Một hệ thống đặt hàng có thể dùng `Map` để tra cứu sản phẩm, `BigInt` để tính tiền chính xác, các trường dẫn xuất để tránh tính lại, và những buffer dữ liệu liên tiếp để xử lý theo lô. Đó là **mô hình trong bộ nhớ** (*in-memory model*): nó phục vụ thuật toán, chỉ mục, quyền sở hữu, cache locality và vòng đời bên trong một ứng dụng.

Khi gửi đơn hàng qua HTTP, đặt message lên hàng đợi hoặc lưu snapshot bền vững, ta cần một **định dạng trao đổi** (*wire/exchange format*): người nhận không được phụ thuộc vào địa chỉ con trỏ, cách bố trí object Java, độ rộng pointer của JVM, hay thứ tự các bucket của một `Map`. Nó cần biết chính xác phiên bản hợp đồng, tên trường, kiểu dữ liệu, đơn vị, giới hạn, cách diễn giải trường vắng mặt và quy tắc tương thích.

Hai biểu diễn **liên quan nhưng không đồng nhất**:

```text
      API / file / message chưa tin cậy
                   |
             [parse + validate]
                   v
            Hợp đồng trao đổi (DTO)
                   |
          [chuyển đổi có chủ đích]
                   v
          Mô hình dữ liệu trong RAM
       Map / ID index / objects / SoA
                   |
       [tính toán thuần hoặc batch]
                   v
           Kết quả theo miền nghiệp vụ
                   |
        [project + validate + encode]
                   v
         JSON / binary / event / storage
```

Việc tách này là một chủ đề trung tâm của **Data-Oriented Programming (DOP)**: biểu diễn hợp đồng rõ ràng, giới hạn trạng thái mutable, tách xử lý khỏi mô hình, và chỉ tối ưu vùng nhớ/cách quét nơi thực sự có lợi. Bài học dùng TypeScript và Java để minh họa từ giá trị nghiệp vụ đến chuỗi byte, cùng các rủi ro về phiên bản, số học, thời gian, bảo mật, ownership và hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao **object layout, runtime type, con trỏ, index hoặc cache** không phải hợp đồng trao đổi giữa các hệ thống.
2. Phân biệt **domain model, storage/working model, DTO/schema, serialization format và serialized bytes**.
3. Nhận diện thông tin có thể **mất hoặc đổi nghĩa** khi chuyển JavaScript/TypeScript, Java hay một object graph sang JSON.
4. Thiết kế DTO có phiên bản với ID, tiền, thời điểm, mảng phần tử và những bất biến được xác thực.
5. Xây pipeline `parse → validate → map → process → project → serialize` không trộn input chưa tin cậy với trạng thái trong RAM.
6. Phân biệt snapshot của **giá trị**, snapshot của **identity/object graph** và việc vô tình sao chép/mất alias.
7. Xử lý tiền nguyên đơn vị nhỏ bằng số nguyên hoặc chuỗi thập phân, không buộc `BigInt` vào JSON number.
8. Giải thích cách schema evolution, unknown fields, default, optional và null ảnh hưởng backward/forward compatibility.
9. Xác định trách nhiệm của **binary framing, endianness, alignment, compression và giới hạn kích thước**.
10. Đánh giá JSON, schema-based binary và columnar exchange theo workload thay vì theo tuyên bố “định dạng X luôn nhanh nhất”.
11. Bảo toàn tính nhất quán khi serialize đồng thời với mutation, ECS migration hoặc xử lý batch.
12. Kiểm thử round-trip, tương thích phiên bản, tính xác định và các điều kiện lỗi tại biên.

## 2. Hai câu hỏi khác nhau: “chương trình xử lý ra sao?” và “người nhận hiểu ra sao?”

Một mô hình trong bộ nhớ thường trả lời:

- Tra cứu một đơn hàng theo ID mất bao nhiêu công?
- Các thực thể cùng archetype được đặt ở chunk nào?
- Field nào phải nằm gần nhau để system quét nhanh?
- Ai được sửa `Map` hoặc `Float32Array`?
- Có cache tổng giá tiền, bitmap trạng thái hoặc index phụ không?
- Có thể tái sử dụng buffer qua nhiều frame không?

Một hợp đồng trao đổi trả lời:

- Trường `orderId` có ý nghĩa gì, có duy nhất trong phạm vi nào?
- `unitPriceMinor` dùng **đơn vị tiền** gì, được biểu diễn bằng số hay chuỗi?
- Thời điểm có múi giờ, độ chính xác và quy tắc định dạng nào?
- Phiên bản cũ phải xử lý trường mới như thế nào?
- `null` khác trường vắng mặt ra sao?
- Chuỗi byte có charset, byte order, length prefix, checksum hay signature không?
- Người nhận không tin cậy phải từ chối dữ liệu nào?

Một thiết kế đúng cần trả lời **cả hai nhóm câu hỏi**, không dùng cùng một cấu trúc dữ liệu tùy tiện để thay cho cả hai.

### 2.1. In-memory model không đồng nghĩa một kiểu class cụ thể

Mô hình trong bộ nhớ có thể là:

- Object graph / class instances.
- `Map`, `Set`, hash table, index và cache.
- Immutable records/values.
- Mutable arrays thuộc quyền sở hữu của một pha.
- SoA (các mảng theo cột), sparse set, ECS archetype/chunk.
- Off-heap buffer với lifetime riêng.

Mô hình trao đổi cũng không giới hạn ở JSON: có thể là CSV, schema-based binary, row messages, columnar batch, event log hoặc định dạng nhị phân tự thiết kế.

## 3. Bốn tầng biểu diễn cần gọi đúng tên

| Tầng | Ví dụ | Mục đích chính | Phụ thuộc runtime? |
| --- | --- | --- | --- |
| **Domain value** | Đơn hàng có ID, danh sách dòng, tiền, thời điểm | Ràng buộc nghiệp vụ | Có thể độc lập nhưng cần mã hóa cụ thể |
| **In-memory layout** | `Map<sku,Line>`, object graph, SoA, typed arrays | Tra cứu/tính toán/locality | Thường có |
| **DTO/schema** | `OrderWireV1{schemaVersion,orderId,...}` | Ý nghĩa và cấu trúc dữ liệu được công bố | Không nên phụ thuộc bố trí heap |
| **Encoded representation** | UTF-8 JSON, binary frame, file columnar | Byte truyền/lưu | Phải định nghĩa rõ |

Ví dụ hai chương trình có cùng DTO nhưng nội bộ hoàn toàn khác:

```text
Producer (Java):
  HashMap<String, Line>
  BigInteger
  Instant
        |
        | explicit DTO mapping
        v
JSON UTF-8: {"schemaVersion":1, ...}
        |
        | validate + decode
        v
Consumer (TypeScript):
  Map<string, Line>
  bigint
  epochMilliseconds
```

Người tiêu thụ không cần biết bên Java dùng HotSpot object header 8, 12 hay 16 byte, hoặc bên TypeScript đặt `Map` ở đâu.

## 4. “Serialize object” không đồng nghĩa chép raw memory

Một object trong RAM có thể chứa:

```text
Order object:
  id: reference → String
  items: reference → Map implementation
  cacheTotal: bigint / wrapper / derived state
  dbConnection: resource handle
  listener: function/callback
  parent: reference → another object
```

Một vùng byte copy thô từ heap **không phải một định dạng trao đổi an toàn** vì có thể chứa:

- Địa chỉ/con trỏ chỉ hợp lệ trong tiến trình hiện tại.
- Metadata của runtime, class layout và GC.
- Khoảng đệm hoặc giá trị chưa có ý nghĩa public.
- Các resource handle không có giá trị trên máy nhận.
- Các tham chiếu vòng, object identity và sharing khó mô tả chỉ bằng bản ghi phẳng.
- Dữ liệu nội bộ/nhạy cảm không được phép rời tiến trình.

Một định dạng trao đổi phải **quy định giá trị nào được đưa ra** và cách dựng lại **ngữ nghĩa** ở đầu nhận. Điều này đúng ngay cả khi hai ứng dụng đều viết bằng Java.

### 4.1. Zero-copy không có nghĩa gửi con trỏ của object cho máy khác

“Zero-copy” thường nói đến việc tránh một hoặc nhiều lần sao chép buffer trong một đường dữ liệu được kiểm soát. Nó có thể áp dụng cho cùng một host/tiến trình, memory mapping, packet handling hoặc vùng dữ liệu nhị phân có hợp đồng rõ.

Không nên suy ra một reference Java, địa chỉ `Float32Array` hoặc con trỏ C++ có thể được serialize rồi dùng như pointer ở máy khác. Cross-process, endianness, alignment, lifetime và authorization vẫn phải được xác định.

## 5. JSON là định dạng dữ liệu, không phải bản sao toàn bộ JavaScript

Xét:

```typescript
const object = {
  id: "ORD-A104",
  quantity: 3,
  totalMinor: 12500n,
  placedAt: new Date("2026-12-13T08:00:00.000Z"),
  index: new Map([["SKU-01", 0]]),
};
```

Không thể coi `JSON.stringify(object)` là cách lưu trữ trọn vẹn những runtime types ấy:

- `bigint` không được `JSON.stringify` hỗ trợ trực tiếp; mặc định nó ném lỗi khi gặp giá trị BigInt cần serialize.
- `Date` có cơ chế `toJSON`/`toISOString` nên thường biến thành **chuỗi thời gian**, không còn instance `Date`.
- `Map` không tự trở thành danh sách cặp khóa/giá trị theo ý nghĩa của `Map`; một `Map` thông thường có thể stringify thành `{}`.
- Hàm, `undefined`, symbol, vòng tham chiếu và một số giá trị số có xử lý đặc biệt.

### 5.1. Một số phép chuyển đổi dễ gây hiểu nhầm

```typescript
JSON.stringify({ a: undefined }); // "{}"
JSON.stringify([undefined]);       // "[null]"
JSON.stringify({ n: NaN });        // '{"n":null}'
JSON.stringify({ n: Infinity });   // '{"n":null}'
JSON.stringify({ n: -0 });         // '{"n":0}'
JSON.stringify(new Map([["x", 1]])); // "{}"

JSON.stringify({ n: 1n });
// TypeError theo xử lý BigInt thông thường.
```

**Hệ quả:** Một wire schema cần định nghĩa rõ tập giá trị có thể biểu diễn và cách chuyển đổi. Đừng cố “serialize domain object nguyên xi”, rồi cho rằng bên nhận có thể khôi phục mọi thuộc tính nội bộ.

### 5.2. JSON number và giới hạn chính xác của JavaScript

JSON syntax cho phép số thập phân lớn. Nhưng sau `JSON.parse`, JavaScript sử dụng `Number` cho JSON number, nên các số nguyên lớn hơn phạm vi chính xác của `Number.MAX_SAFE_INTEGER` có thể bị làm tròn.

```typescript
const obj = JSON.parse('{"id":9007199254740993}');
console.log(obj.id === 9007199254740992); // true
```

Khi một ID hoặc số tiền phải giữ giá trị nguyên lớn **không mất bit**, hãy dùng chuỗi thập phân theo hợp đồng, hoặc binary integer encoding được hỗ trợ đầy đủ ở cả hai đầu. Không đợi `JSON.parse` xong mới cố khôi phục chữ số đã mất.

## 6. Chọn một ví dụ xuyên suốt: đơn hàng với ID và tiền chính xác

Ta cần truyền một đơn hàng có:

- ID ổn định theo miền nghiệp vụ.
- Thời điểm đặt hàng ở UTC.
- Mã tiền tệ thuộc tập cho phép.
- Các dòng sản phẩm, mỗi SKU xuất hiện đúng một lần trong mô hình minh họa.
- Số lượng nguyên dương.
- Đơn giá nguyên theo **minor units** của đơn vị tiền được hợp đồng định nghĩa.
- Tổng tiền là **dữ liệu dẫn xuất**, có thể tính lại từ các dòng.

Trong RAM, phục vụ tra cứu nhanh:

```typescript
type Currency = "VND" | "USD";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type DomainOrder = Readonly<{
  id: string;
  placedAtEpochMs: number;
  currency: Currency;
  lines: ReadonlyMap<string, OrderLine>;
  totalMinor: bigint;
}>;
```

`ReadonlyMap` giúp caller dùng API đọc ở mức TypeScript. Nhưng **không làm Map runtime bất biến sâu**: nếu còn alias tới Map thật, nơi khác có thể sửa. Module phải giữ quyền sở hữu, không công bố tham chiếu mutable tùy tiện và chỉ công bố snapshot đã hoàn tất ở biên.

### 6.1. Tại sao lại dùng `Map` ở RAM?

`Map<sku,Line>` giúp:

- Tra cứu theo SKU.
- Bảo đảm một khóa SKU chỉ có một bản ghi authoritative.
- Cập nhật/kiểm tra theo ID với cấu trúc phù hợp.
- Dễ xây index phụ hoặc cache tổng.

Nhưng **thứ tự duyệt Map và cách hash buckets không phải hợp đồng wire** của đơn hàng này. Bên nhận không nhất thiết dùng Map; có thể dùng array, database rows hoặc ECS-like table.

### 6.2. Tại sao dùng `bigint` cho tiền?

Một tổng tiền có thể vượt độ chính xác số nguyên của `Number`. `bigint` giúp giữ toán học nguyên chính xác trong phạm vi bộ nhớ được cấp. Tuy nhiên:

- `bigint` không được JSON number hỗ trợ an toàn ở mọi consumer.
- Đơn vị tiền phải rõ: **minor units** không tự nghĩa là “cents” cho mọi currency.
- Giới hạn miền và quy tắc làm tròn vẫn là hợp đồng riêng.
- Không dùng phép tính float để suy tiền rồi tự tin chuyển sang bigint khi đã mất chữ số.

## 7. DTO trao đổi phiên bản 1

Ta chọn **một wire model riêng**:

```typescript
type OrderLineWireV1 = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: string;
}>;

type OrderWireV1 = Readonly<{
  schemaVersion: 1;
  orderId: string;
  placedAt: string;
  currency: "VND" | "USD";
  items: readonly OrderLineWireV1[];
}>;
```

Ví dụ một message JSON:

```json
{
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "placedAt": "2026-12-13T08:00:00.000Z",
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": 2,
      "unitPriceMinor": "120000"
    },
    {
      "sku": "PEN-02",
      "quantity": 3,
      "unitPriceMinor": "7500"
    }
  ]
}
```

Trường `unitPriceMinor` là chuỗi, ví dụ `"120000"`, để người nhận có thể parse sang integer có độ rộng phù hợp mà không mất chính xác vì JSON number.

### 7.1. Tập trường và ý nghĩa được quyết định ở biên

| Wire field | Ý nghĩa/đơn vị | Trong RAM | Tại sao tách? |
| --- | --- | --- | --- |
| `schemaVersion` | Phiên bản schema = 1 | Không cần ở từng domain object | Routing/migration |
| `orderId` | Khóa nghiệp vụ | `id: string` | Không lộ memory address/row |
| `placedAt` | Chuỗi thời gian UTC chuẩn hóa | `placedAtEpochMs: number` | Chuẩn hóa biểu diễn |
| `currency` | Mã tiền thuộc tập domain | Enum/union | Kiểm tra contract |
| `items[]` | Danh sách dòng | `Map<sku,Line>` | Array trao đổi độc lập cách index |
| `quantity` | Số nguyên dương | `number` an toàn | Bắt lỗi thập phân |
| `unitPriceMinor` | Chuỗi thập phân nguyên dương | `bigint` | Tránh mất chính xác |

**Tổng tiền** chưa nằm trong wire model V1 để giảm rủi ro hai nguồn sự thật. Người nhận có thể tính `sum(quantity * unitPriceMinor)` sau khi validate. Nếu API cần tổng do server cam kết, nên bổ sung field với quy tắc so khớp và version/compatibility rõ, không xem một cache trong RAM là dữ liệu authoritative tự nhiên.

### 7.2. Đừng ngầm gán một thang đo chung cho mọi tiền tệ

Ví dụ VND và USD chỉ biểu thị mã tiền; bảng nhỏ ở đây **không tự định nghĩa phép đổi đơn vị**. Các hệ thống tiền thật phải định nghĩa currency metadata, minor-unit exponent, rounding, maximum amount và version của quy tắc tương ứng. Có thể chọn hợp đồng lưu integer theo đơn vị cơ sở đã được domain quy định, rồi bảo đảm không trộn những đơn vị khác nhau.

## 8. Parser không phải validator

Một đầu vào HTTP có thể là chuỗi JSON hợp lệ:

```json
{
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "placedAt": "2026-12-13T08:00:00.000Z",
  "currency": "VND",
  "items": [
    {
      "sku": "BOOK-01",
      "quantity": -3,
      "unitPriceMinor": "free"
    }
  ]
}
```

`JSON.parse` có thể tạo được JavaScript object, nhưng `quantity=-3` và `unitPriceMinor="free"` **vi phạm contract nghiệp vụ**.

Tách ít nhất ba bước:

1. **Decode cú pháp:** input bytes/chuỗi có đúng JSON syntax không?
2. **Validate cấu trúc và miền:** đủ trường, đúng kiểu, đúng giới hạn, không trùng SKU, time hợp lệ?
3. **Map sang domain:** chuyển decimal string thành `bigint`, ISO timestamp thành epoch, array thành Map, tính tổng.

Không dùng `as OrderWireV1` như một phép kiểm tra runtime:

```typescript
const unsafe = JSON.parse(text) as OrderWireV1;
// "as" chỉ ép nhận định với compiler, không xác thực input.
```

### 8.1. Lỗi nên chỉ ra đường dẫn trường

Thay vì `"Invalid order"`, nên báo:

```text
items[0].quantity: phải là số nguyên dương an toàn
items[0].unitPriceMinor: phải là chuỗi thập phân nguyên dương
```

Một service có thể trả tổng hợp nhiều lỗi hoặc fail-fast tùy hợp đồng, nhưng cần **giới hạn thông tin lộ ra** và số lỗi để không biến dữ liệu chưa tin cậy thành payload phản hồi quá lớn.

## 9. Triển khai validator có hợp đồng bằng TypeScript

Các đoạn mã từ phần 9 đến phần 12 là **một ví dụ thống nhất**. Chúng dùng lại các kiểu `Currency`, `OrderLine`, `DomainOrder`, `OrderWireV1` đã định nghĩa.

### 9.1. Các hàm kiểm tra nguyên thủy

```typescript
function fail(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function onlyKeys(
  obj: Record<string, unknown>,
  allowed: readonly string[],
  path: string
): void {
  const known = new Set(allowed);

  for (const key of Object.keys(obj)) {
    if (!known.has(key)) {
      fail(path + "." + key, "trường không được hỗ trợ");
    }
  }
}

function requireString(
  value: unknown,
  path: string
): string {
  if (typeof value !== "string") {
    fail(path, "phải là chuỗi");
  }
  return value;
}

function requireQuantity(
  value: unknown,
  path: string
): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 1_000_000
  ) {
    fail(path, "phải là số nguyên trong [1,1000000]");
  }
  return value;
}

const ORDER_ID = /^ORD-[A-Z0-9]{6,24}$/;
const SKU = /^[A-Z0-9][A-Z0-9_-]{1,31}$/;
const POSITIVE_DECIMAL = /^[1-9][0-9]*$/;

function requirePositiveMinor(
  value: unknown,
  path: string
): bigint {
  const text = requireString(value, path);

  if (
    text.length > 30 ||
    !POSITIVE_DECIMAL.test(text)
  ) {
    fail(
      path,
      "phải là chuỗi số nguyên dương, không có số 0 đầu"
    );
  }

  const amount = BigInt(text);
  const MAX_UNIT_PRICE = 1_000_000_000_000_000_000n;

  if (amount > MAX_UNIT_PRICE) {
    fail(path, "đơn giá vượt giới hạn hợp đồng");
  }

  return amount;
}

function requireEpochMs(
  value: unknown,
  path: string
): number {
  const text = requireString(value, path);

  // Ví dụ nhận chính xác ISO UTC với 3 chữ số milli.
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(text)) {
    fail(path, "phải theo YYYY-MM-DDTHH:mm:ss.sssZ");
  }

  const ms = Date.parse(text);
  if (
    !Number.isFinite(ms) ||
    new Date(ms).toISOString() !== text
  ) {
    fail(path, "ngày/giờ không hợp lệ hoặc không chuẩn hóa");
  }
  return ms;
}
```

Đây là bộ quy tắc **minh họa** cho schema của bài. Trong sản phẩm thật, miền ID, kích thước payload, tiền tệ, thời gian và mức độ chấp nhận unknown fields phải xuất phát từ đặc tả nghiệp vụ.

### 9.2. Những giới hạn mà validator cần chịu trách nhiệm

- Regex ngày giờ không đủ để bắt ngày “tháng 2 ngày 30”; bước parse + so chuẩn hóa mới bắt các biểu diễn không hợp lệ mà runtime trả về.
- `Date.parse`/`toISOString` trong ví dụ dùng hợp đồng **UTC chuẩn hóa ba chữ số milli**, không đồng nghĩa hỗ trợ mọi biến thể ISO 8601 hay leap second.
- Giới hạn chiều dài của chuỗi thập phân phải kiểm tra **trước `BigInt(...)`** để giảm rủi ro tính toán trên đầu vào khổng lồ.
- `Number.isSafeInteger` phù hợp khi `quantity` được truyền là JSON number; tiền giữ dưới dạng chuỗi.
- `Object.keys` và `Set` ở đây kiểm tra trường; ứng dụng cần có giới hạn kích thước request **trước khi `JSON.parse`** để chặn payload quá lớn.
- Các helper không tự xác thực quyền truy cập/authorization của order ID. Đó là biên trách nhiệm khác.

## 10. Decode DTO thành model trong RAM

### 10.1. Xác thực, chuẩn hóa và tạo index

```typescript
function decodeOrderWire(value: unknown): DomainOrder {
  if (!isRecord(value)) {
    fail("$", "phải là object");
  }

  onlyKeys(
    value,
    ["schemaVersion", "orderId", "placedAt", "currency", "items"],
    "$"
  );

  if (value.schemaVersion !== 1) {
    fail("$.schemaVersion", "chỉ hỗ trợ schemaVersion=1");
  }

  const id = requireString(value.orderId, "$.orderId");
  if (!ORDER_ID.test(id)) {
    fail("$.orderId", "mã đơn không đúng định dạng");
  }

  const placedAtEpochMs = requireEpochMs(
    value.placedAt,
    "$.placedAt"
  );

  if (
    value.currency !== "VND" &&
    value.currency !== "USD"
  ) {
    fail("$.currency", "mã tiền không được hỗ trợ");
  }

  if (
    !Array.isArray(value.items) ||
    value.items.length < 1 ||
    value.items.length > 10_000
  ) {
    fail("$.items", "phải là mảng 1..10000 dòng");
  }

  const lines = new Map<string, OrderLine>();
  const MAX_TOTAL = 1_000_000_000_000_000_000_000n;
  let totalMinor = 0n;

  for (let i = 0; i < value.items.length; i++) {
    const path = "$.items[" + i + "]";
    const item: unknown = value.items[i];

    if (!isRecord(item)) {
      fail(path, "phải là object");
    }

    onlyKeys(
      item,
      ["sku", "quantity", "unitPriceMinor"],
      path
    );

    const sku = requireString(item.sku, path + ".sku");
    if (!SKU.test(sku)) {
      fail(path + ".sku", "SKU không hợp lệ");
    }

    if (lines.has(sku)) {
      fail(path + ".sku", "SKU bị lặp");
    }

    const quantity = requireQuantity(
      item.quantity,
      path + ".quantity"
    );

    const unitPriceMinor = requirePositiveMinor(
      item.unitPriceMinor,
      path + ".unitPriceMinor"
    );

    totalMinor += BigInt(quantity) * unitPriceMinor;
    if (totalMinor > MAX_TOTAL) {
      fail(path, "tổng đơn vượt giới hạn");
    }

    lines.set(
      sku,
      Object.freeze({ sku, quantity, unitPriceMinor })
    );
  }

  return Object.freeze({
    id,
    placedAtEpochMs,
    currency: value.currency,
    lines,
    totalMinor,
  });
}
```

Đầu ra là một **domain model phục vụ tính toán**:

- `lines` là `Map` để tra cứu SKU.
- `totalMinor` là giá trị dẫn xuất có thể dùng trong pha tiếp theo.
- `placedAtEpochMs` là số nguyên millisecond UTC đã kiểm tra.
- Các line là object dữ liệu được đóng băng cấp nông.

**Giới hạn quan trọng:** `Object.freeze(order)` không đóng băng nội dung của `Map`. Nếu một thành phần bên ngoài lấy được backing Map và gọi `set`, `totalMinor` có thể trở nên stale. Ở sản phẩm cần giấu Map trong module, dùng API read-only không cấp alias mutable, clone ở boundary hoặc tái tính tổng/đảm bảo owner độc quyền. Tính nhất quán domain không thể chỉ dựa vào một annotation.

### 10.2. Xử lý chuỗi JSON chưa tin cậy

```typescript
function parseOrderJson(
  text: string
): DomainOrder {
  // Limit ký tự minh họa; byte limit cần kiểm tra trước decode UTF-8.
  if (text.length > 2_000_000) {
    fail("$", "payload vượt giới hạn");
  }

  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    fail("$", "JSON syntax không hợp lệ");
  }

  return decodeOrderWire(value);
}
```

`JSON.parse` có thể chấp nhận object có các khóa trùng tên và chỉ giữ một giá trị tùy xử lý parser. Nếu giao thức ký số/hash hoặc cần từ chối **duplicate JSON property names**, một parser/validation layer hỗ trợ chính sách đó là cần thiết; object đã parse thường không cho biết khóa nào đã xuất hiện nhiều lần.

**Không được coi việc parse thành công là authorization.** Người gọi còn phải được phép đọc/ghi đơn hàng tương ứng và mọi metadata cần được kiểm tra theo tenant/account.

## 11. Encode domain thành DTO, không serialize Map trực tiếp

Đường ngược lại là **projection có chủ đích**. Ta xác định trường được xuất, chuẩn hóa thứ tự các dòng, chuyển `bigint` thành decimal string, time thành ISO UTC, và kiểm tra domain state trước khi công bố.

```typescript
function projectOrderWire(order: DomainOrder): OrderWireV1 {
  const items: OrderLineWireV1[] = [];

  // Thứ tự Map không được dùng như hợp đồng trao đổi.
  const sorted = [...order.lines.entries()].sort(
    ([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)
  );

  for (const [key, line] of sorted) {
    if (key !== line.sku) {
      fail("$.items", "index và dữ liệu SKU không khớp");
    }

    items.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceMinor: line.unitPriceMinor.toString(10),
    });
  }

  const dto: OrderWireV1 = {
    schemaVersion: 1,
    orderId: order.id,
    placedAt: new Date(order.placedAtEpochMs).toISOString(),
    currency: order.currency,
    items,
  };

  // Validate lại khi nhận DomainOrder từ caller/nguồn có thể mutable.
  const checked = decodeOrderWire(dto);
  if (checked.totalMinor !== order.totalMinor) {
    fail("$", "totalMinor cache không khớp dữ liệu dòng");
  }

  return dto;
}

function encodeOrderJson(order: DomainOrder): string {
  return JSON.stringify(projectOrderWire(order));
}
```

Đây là một **định dạng JSON nhất quán với schema V1 và thứ tự dòng theo SKU**, nhưng **chưa được xem là canonical JSON chuẩn liên ngôn ngữ để ký số**. Nếu dùng chữ ký số/content hash, cần đặc tả canonicalization chính thức gồm biểu diễn number/string, Unicode normalization, key order, duplicate keys, whitespace và encoding.

### 11.1. Tại sao cần sắp thứ tự dòng?

Trong ví dụ này, `items` là một tập dòng theo SKU, **thứ tự không có ý nghĩa nghiệp vụ**. Sort giúp hai Map chứa cùng dữ liệu nhưng chèn theo thứ tự khác tạo cùng thứ tự `items`.

Nếu domain cần **giữ thứ tự dòng xuất hiện trên hóa đơn**, không được sort tùy tiện. Khi ấy wire schema phải mang `position`/`lineId` hoặc lưu array có thứ tự và làm rõ duplicate SKU có được phép không.

### 11.2. Output nên là một projection được kiểm soát

Không thêm vào DTO:

- Cache nội bộ, bảng index hoặc path đến vùng nhớ.
- Token, connection handle, địa chỉ service nội bộ.
- Giá trị tổng chưa được kiểm chứng.
- Field debug hoặc secret không thuộc public contract.

Một API nên dùng **allowlist field được công bố**, không dùng cách sao chép toàn bộ object rồi xóa bớt một vài secret.

## 12. Round-trip và kiểm thử các bất biến

Đối với miền đã hợp lệ, ta muốn:

\[
\operatorname{decode}(
  \operatorname{encode}(D)
)
\approx D,
\]

trong đó dấu \(\approx\) là **tương đương giá trị và hợp đồng nghiệp vụ**, không nhất thiết cùng object identity, cùng reference, cùng Map internal order hoặc cùng byte representation.

### 12.1. Kiểm thử đơn hàng

```typescript
import { strict as assert } from "node:assert";

const input = JSON.stringify({
  schemaVersion: 1,
  orderId: "ORD-A10456",
  placedAt: "2026-12-13T08:00:00.000Z",
  currency: "VND",
  items: [
    { sku: "PEN-02", quantity: 3, unitPriceMinor: "7500" },
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: "120000" },
  ],
});

const domain = parseOrderJson(input);

assert.equal(domain.id, "ORD-A10456");
assert.equal(domain.totalMinor, 262500n);
assert.equal(domain.lines.get("BOOK-01")?.quantity, 2);

const wireJson = encodeOrderJson(domain);
const wireObject = JSON.parse(wireJson) as unknown;
const reconstructed = decodeOrderWire(wireObject);

assert.equal(reconstructed.id, domain.id);
assert.equal(
  reconstructed.placedAtEpochMs,
  domain.placedAtEpochMs
);
assert.equal(reconstructed.totalMinor, 262500n);
assert.equal(reconstructed.lines.size, 2);

const dto = projectOrderWire(domain);
assert.deepEqual(
  dto.items.map(item => item.sku),
  ["BOOK-01", "PEN-02"]
);
```

Tổng là \(2\times120000 + 3\times7500=262500\) đơn vị nhỏ theo hợp đồng.

### 12.2. Kiểm thử đầu vào lỗi

```typescript
const base = {
  schemaVersion: 1,
  orderId: "ORD-A10456",
  placedAt: "2026-12-13T08:00:00.000Z",
  currency: "VND",
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "100" },
  ],
};

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "100" },
    { sku: "BOOK-01", quantity: 2, unitPriceMinor: "200" },
  ],
}), /SKU bị lặp/);

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1.5, unitPriceMinor: "100" },
  ],
}), /quantity/);

assert.throws(() => decodeOrderWire({
  ...base,
  items: [
    { sku: "BOOK-01", quantity: 1, unitPriceMinor: "01" },
  ],
}), /unitPriceMinor/);

assert.throws(() => decodeOrderWire({
  ...base,
  placedAt: "2026-02-30T08:00:00.000Z",
}), /placedAt/);

assert.throws(() => decodeOrderWire({
  ...base,
  schemaVersion: 2,
}), /schemaVersion/);
```

Các test dùng cùng helper ở phần 9–11. Chúng xác minh cả cú pháp số, định dạng thời điểm, schema version và uniqueness, thay vì chỉ assert `JSON.parse` không throw.

### 12.3. Tương đương không có nghĩa giữ cùng identity

`domain.lines !== reconstructed.lines` theo identity object trong RAM là bình thường: decoder đã dựng một Map mới. Nếu cần giữ liên kết tới một object đang sống, phải dùng **ID và cơ chế resolve** theo domain — không kỳ vọng deserialization làm reference tự trỏ về instance trước đó.

## 13. Identity, sharing và chu trình tham chiếu

Trong bộ nhớ:

```text
Customer C
  ├── orderA.customer ──→ C
  └── orderB.customer ──→ C

Order A.parent ──→ Order B
Order B.parent ──→ Order A
```

Đây là đồ thị object có **sharing** và có thể có **cycle**. Một JSON tree thông thường không biểu diễn trực tiếp reference identity. `JSON.stringify` trên object graph có cycle thường ném lỗi; nếu tự lặp để inline dữ liệu, có thể lặp vô hạn hoặc nhân đôi object chung.

### 13.1. Dùng entity tables và ID references

Thay vì copy nguyên Customer vào mỗi Order:

```json
{
  "schemaVersion": 1,
  "customers": [
    { "customerId": "CUS-42", "displayName": "Lan" }
  ],
  "orders": [
    { "orderId": "ORD-A10456", "customerId": "CUS-42" },
    { "orderId": "ORD-B10457", "customerId": "CUS-42" }
  ]
}
```

Người nhận:

1. Validate ID duy nhất.
2. Tạo bảng entity theo ID.
3. Validate foreign keys/reference targets.
4. Dựng graph nếu thật sự cần; hoặc giữ nguyên ID để tránh lặp object.
5. Xác định chính sách khi một reference trỏ tới entity không tồn tại.

**ID có lifetime và phạm vi**: business ID bền vững khác `chunk,row` của ECS hoặc một con trỏ process-local. DOP thường tách identity khỏi vị trí lưu để tự do compact, swap-and-pop và thay đổi layout.

### 13.2. Đừng vô tình nhân đôi identity khi snapshot

Nếu hai field trỏ cùng object mutable trong RAM, việc serialize cả hai như hai object JSON độc lập rồi decode có thể tạo hai bản, khiến cập nhật qua một bên không còn được thấy ở bên kia. Có thể chấp nhận nếu hợp đồng chỉ cần giá trị, nhưng **sai nếu hợp đồng yêu cầu identity sharing**. Khi cần, mã hóa graph identity qua ID thay vì dựa vào reference alias.

## 14. Optional, null và missing là những trạng thái khác nhau

Xét ba JSON object:

```json
{}
```

```json
{"nickname": null}
```

```json
{"nickname": ""}
```

Ba trường hợp có thể mang ba ý nghĩa:

- **Missing:** người gửi không cung cấp giá trị hoặc phiên bản cũ chưa có field.
- **Explicit null:** người gửi chủ động biểu diễn “không có giá trị” hoặc “xóa” tùy API.
- **Empty string:** người gửi cung cấp chuỗi rỗng.

### 14.1. Patch khác snapshot

Trong một **snapshot**, missing có thể nghĩa “trường không có trong schema/đặt default”, trong khi null là giá trị có nghĩa.

Trong một **partial update/PATCH**, thường cần làm rõ:

```text
Field absent → giữ nguyên giá trị hiện tại
Field null   → yêu cầu xóa giá trị (nếu được phép)
Field ""     → đặt giá trị rỗng (nếu hợp lệ)
```

Đây là một contract **do API quy định**, không phải quy tắc JSON áp đặt. Không thể tự biến null thành delete trong mọi endpoint.

### 14.2. TypeScript optional không kiểm tra input runtime

```typescript
type ProfilePatch = {
  nickname?: string | null;
};
```

Type này biểu thị ý định tại compile time; JSON nhận từ network vẫn phải validate và dùng `Object.hasOwn(...)` hoặc cách kiểm tra sự hiện diện phù hợp khi cần phân biệt missing với một property có giá trị `undefined`.

Tránh kiểm tra kiểu `if (input.nickname)` khi cần phân biệt `""`, `null` và missing, vì cả ba có thể bị gộp theo truthiness.

## 15. Schema evolution: tương thích là thuộc tính của cặp producer/consumer

Giả sử V1 có:

```json
{"schemaVersion":1,"orderId":"ORD-A10456","items":[]}
```

Sau đó producer V2 thêm trường `salesChannel`. Không thể chỉ nói “thêm field luôn backward compatible”. Nó phụ thuộc consumer V1:

- Consumer V1 **bỏ qua unknown fields** sẽ có thể tiếp tục parse một số message V2, nếu ý nghĩa những trường cũ không đổi.
- Consumer V1 **từ chối unknown fields** sẽ báo lỗi với V2.
- Nếu field mới làm thay đổi ngữ nghĩa tiền/đơn vị hoặc field cũ, bỏ qua field có thể **sai nghiệp vụ** ngay cả khi parse thành công.

### 15.1. Một ma trận kiểm tra phiên bản

| Producer | Consumer | Khả năng tương thích | Điều kiện |
| --- | --- | --- | --- |
| V1 | V1 | Có thể | Hợp đồng V1 đúng |
| V2 thêm optional field | V1 tolerant | Có thể | V1 không cần hiểu field mới để giữ nghĩa |
| V2 thêm optional field | V1 strict | Có thể không | V1 từ chối unknown field |
| V1 | V2 | Có thể | V2 có default hợp lệ cho field mới |
| V2 đổi kiểu/đơn vị field cũ | V1 | Nguy hiểm | Cần version hoặc migration rõ |
| V2 bỏ required field | V1 | Thường không | V1 cần field đó để validate |

### 15.2. Strict hay tolerant?

Ví dụ `decodeOrderWire` cố ý **strict** cho schema V1: từ chối unknown keys. Ưu điểm là phát hiện dữ liệu không được dự kiến, ngăn silently dropping trường quan trọng và hỗ trợ hợp đồng cố định. Đổi lại, producer nâng version không thể tự tiện thêm field rồi kỳ vọng V1 đọc được.

Một hệ thống dùng schema registry/format binary có quy tắc bảo tồn unknown fields có thể chọn chính sách khác. **Không có chính sách đúng cho mọi API**; phải xác định ngay từ hợp đồng, và test các cặp version thực sự được hỗ trợ.

## 16. Phân biệt đổi schema với đổi implementation

Ví dụ:

- Consumer đổi `Map<sku,Line>` thành array sorted theo SKU để quét nhanh.
- Producer chuyển từ Java class instances sang SoA để xử lý theo batch.
- Engine ECS chuyển entity qua archetype/chunk.
- JIT JVM thay object header/field layout.
- Database đổi index hoặc cache strategy.

Các thay đổi đó có thể **không cần đổi wire schema** nếu các giá trị và semantics được công bố vẫn giữ nguyên.

Ngược lại, đổi:

- `unitPriceMinor` từ nguyên đơn vị nhỏ sang chuỗi tiền dạng `"120.00"`;
- `placedAt` từ UTC sang thời gian địa phương không có offset;
- `quantity` từ số item sang số kiện;
- `orderId` từ business ID sang dense row nội bộ;

là thay đổi ý nghĩa dữ liệu, cần schema evolution và migration phù hợp **dù lớp Java hoặc DTO type vẫn có tên cũ**.

### 16.1. Không dùng cấu hình JVM làm version của dữ liệu công bố

Compressed oops, HotSpot object alignment hoặc AoS/SoA là chi tiết runtime/implementation. Người nhận JSON không cần biết và không nên phụ thuộc các thông tin đó.

Nếu dùng một định dạng nhị phân gắn chặt với layout trong bộ nhớ, chính format ấy phải có schema/version, endian/alignment và quy tắc tương thích riêng; không chỉ ghi “dùng cùng JDK” là đủ.

## 17. Versioning thực tế: envelope, compatibility và migration

Một envelope có thể biểu diễn:

```json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "EVT-A001",
  "occurredAt": "2026-12-13T08:00:01.000Z",
  "payload": {
    "orderId": "ORD-A10456",
    "currency": "VND",
    "items": [
      {"sku": "BOOK-01", "quantity": 2, "unitPriceMinor": "120000"}
    ]
  }
}
```

Đây là một **sự kiện** với thời điểm phát sinh riêng, không nhất thiết đồng nghĩa snapshot hiện trạng. Hai order payload giống nhau trong hai event khác ID không tự đồng nghĩa cùng event.

Một pipeline versioned có thể:

```mermaid
flowchart TD
    A["Bytes nhận từ network/log"] --> B["Framing + decode cú pháp"]
    B --> C["Giới hạn kích thước và kiểm tra envelope"]
    C --> D{"eventType + schemaVersion?"}
    D -->|V1| E["Validate schema V1"]
    D -->|V2| F["Validate schema V2"]
    D -->|Unsupported| X["Reject/quarantine, không suy đoán"]
    E --> G["Upcast/migrate sang domain contract hiện hành"]
    F --> G
    G --> H["Áp dụng bất biến, authorization, idempotency"]
    H --> I["Domain operation / event projection"]
```

### 17.1. Upcasting không được tự bịa dữ liệu lịch sử

Nếu schema V2 thêm một trường **bắt buộc để tính nghiệp vụ**, dữ liệu lịch sử V1 không tự có giá trị đó. Cần:

- Một default **được domain chấp nhận và chứng minh an toàn**.
- Lookup ở nguồn lịch sử đáng tin cậy, có quy tắc tái lập.
- Đánh dấu `unknown`/không thể xử lý, hoặc quy trình migration.
- Phiên bản operation riêng nếu thay nghĩa dữ liệu.

Không nên gán mặc định `0`, `false` hoặc `""` chỉ để làm parser V2 hết báo lỗi.

### 17.2. Event ordering và idempotency

Khi replay event, **thứ tự** có thể quan trọng:

```text
OrderPlaced
OrderPaid
OrderCancelled
```

Sắp mọi event theo loại để xử lý batch có thể làm đảo nghĩa trạng thái. Một event ID/idempotency key giúp phát hiện xử lý lặp theo hợp đồng nhưng không giải quyết mọi vấn đề **thứ tự** hay transaction giữa nhiều aggregate.

DOP tách rõ: **wire message là dữ liệu**, còn **logic replay/permission/ordering** là transformation và policy theo miền.

## 18. Định dạng trao đổi có hai tầng: schema và byte encoding

Ngay cả khi hai hệ thống đồng ý về các trường `orderId`, `placedAt` và `unitPriceMinor`, chúng vẫn cần đồng ý **cách mã hóa chúng thành bytes**.

Ví dụ một JSON document có thể được mã hóa thành UTF-8; một giao thức nhị phân có thể ghi số nguyên theo thứ tự byte xác định; một message trên TCP có thể còn cần length prefix hoặc framing.

Phân biệt:

1. **Logical schema:** tên/ID trường, kiểu logic, đơn vị, default, nullable, uniqueness, quan hệ giữa các trường.
2. **Encoding:** JSON UTF-8, nhị phân tagged fields, fixed-layout records, columnar pages...
3. **Framing:** làm sao người nhận biết một message kết thúc ở đâu.
4. **Transport/storage:** HTTP, queue, socket stream, file, database.
5. **Protocol semantics:** retry, message ordering, idempotency, authorization và thời điểm commit.

### 18.1. JSON không xóa mọi câu hỏi về byte

Dù dữ liệu là JSON, vẫn phải làm rõ:

- Encoding là UTF-8 hay một charset khác?
- Có giới hạn kích thước và độ sâu không?
- Chuỗi Unicode được phép có dạng chuẩn hóa nào, nếu hệ thống so sánh khóa theo byte?
- JSON object có duplicate property names thì nhận hay từ chối?
- Number được parse sang decimal, integer64 hay IEEE-754 double?
- Chuỗi timestamp có yêu cầu offset/UTC không?
- Có cho phép unknown fields không?
- Message có được nén/ký/đóng gói trong envelope không?

**JSON syntax hợp lệ không đồng nghĩa schema, domain và an toàn vận hành đều hợp lệ.**

### 18.2. Chuỗi text khác chuỗi byte

```text
Giá trị logic:  "đơn hàng"
        |
    Unicode string
        |
   UTF-8 encoding
        v
   Một dãy byte có độ dài
   không nhất thiết bằng số ký tự
```

Một ký tự có thể được biểu diễn bởi nhiều byte UTF-8, và trong nhiều ngôn ngữ kích thước `string.length` cũng không đồng nghĩa số Unicode code points.

Nếu giao thức giới hạn **1 MB UTF-8**, không thể chỉ so `text.length <= 1_000_000` trong JavaScript rồi cho rằng đã giới hạn đúng số byte. Cần kiểm tra kích thước byte của payload tại biên nhận.

## 19. Định dạng nhị phân do ứng dụng định nghĩa: layout phải thành hợp đồng

Dữ liệu trong RAM:

```java
record Position(int entityId, float x, float y) {}
```

không cho phép suy ra **record ở wire có đúng 12 byte**. Java record vẫn là một Java object thông thường về mô hình class/identity ở các JDK phổ biến, với layout runtime riêng khi materialized.

Nếu ứng dụng muốn gửi từng dòng `id, x, y` dưới dạng 12 byte, nó phải **định nghĩa format nhị phân**:

```text
Frame header — đúng 12 byte trong format minh họa:
Offset   Độ dài   Ý nghĩa
0        4        Magic ASCII "DOP1"
4        2        Version = 1 (uint16 little-endian)
6        2        Flags = 0 (uint16 little-endian)
8        4        Count (uint32 little-endian)

Rows — đúng 12 byte mỗi phần tử:
Offset   Độ dài   Ý nghĩa
0        4        Entity ID (int32 little-endian)
4        4        X (IEEE-754 float32 little-endian)
8        4        Y (IEEE-754 float32 little-endian)

Total frame bytes = 12 + 12 * Count
```

Đây là ví dụ cho **snapshot vị trí không có quan hệ phức tạp**. Một format thực tế còn cần domain version, units, quantization, ID lifetime, optional fields, bounds và integrity/authentication theo threat model.

### 19.1. Cần xác định rõ những chi tiết thường bị bỏ sót

- **Endianness:** little-endian hay big-endian?
- **Signedness:** int32 hay uint32, số âm có ý nghĩa không?
- **Float:** float32, float64, hoặc fixed-point; NaN/Infinity có được phép không?
- **Row size/stride:** bao nhiêu byte, có padding không?
- **Count/length:** lấy từ đâu, giới hạn trên là gì?
- **Schema version:** field mới thêm làm thay đổi size thế nào?
- **Unknown flags:** từ chối, bỏ qua hay giữ lại?
- **Integrity:** kiểm tra frame bị lỗi byte bằng gì?
- **Trust boundary:** frame đến từ client không tin cậy hay từ subsystem cùng tiến trình?

**Không được gửi `sizeof(JavaObject)` hoặc `sizeof(CppStruct)` như giao thức** nếu chưa có layout contract độc lập và không được kiểm chứng cross-platform.

## 20. Ví dụ Java: mã hóa/giải mã nhị phân có kiểm tra ranh giới

Đoạn code sau có thể đặt trong một file `PositionFrameCodec.java`, dùng Java hỗ trợ `record`.

Nó định nghĩa **một định dạng wire riêng**. Nó không đọc trực tiếp memory layout của Java object. `ByteBuffer` được cấu hình `LITTLE_ENDIAN` tường minh.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;

public final class PositionFrameCodec {
    private PositionFrameCodec() {}

    public record PositionRow(int entityId, float x, float y) {}

    private static final int MAGIC = 0x31504F44; // bytes: D O P 1
    private static final int HEADER_BYTES = 12;
    private static final int ROW_BYTES = 12;
    private static final int MAX_ROWS = 100_000;

    public static byte[] encode(List<PositionRow> rows) {
        if (rows == null || rows.size() > MAX_ROWS) {
            throw new IllegalArgumentException("Số rows không hợp lệ");
        }

        int bytes = Math.addExact(
            HEADER_BYTES,
            Math.multiplyExact(rows.size(), ROW_BYTES)
        );

        ByteBuffer buffer = ByteBuffer
            .allocate(bytes)
            .order(ByteOrder.LITTLE_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.putShort((short) 1);  // Version.
        buffer.putShort((short) 0);  // Flags.
        buffer.putInt(rows.size());

        for (PositionRow row : rows) {
            if (row == null ||
                !Float.isFinite(row.x()) ||
                !Float.isFinite(row.y())) {
                throw new IllegalArgumentException(
                    "PositionRow chứa dữ liệu không hợp lệ"
                );
            }

            buffer.putInt(row.entityId());
            buffer.putFloat(row.x());
            buffer.putFloat(row.y());
        }

        return buffer.array();
    }

    public static List<PositionRow> decode(byte[] bytes) {
        if (bytes == null || bytes.length < HEADER_BYTES ||
            bytes.length > HEADER_BYTES + MAX_ROWS * ROW_BYTES) {
            throw new IllegalArgumentException("Frame length không hợp lệ");
        }

        ByteBuffer buffer = ByteBuffer
            .wrap(bytes)
            .order(ByteOrder.LITTLE_ENDIAN);

        if (buffer.getInt() != MAGIC) {
            throw new IllegalArgumentException("Magic sai");
        }

        int version = Short.toUnsignedInt(buffer.getShort());
        int flags = Short.toUnsignedInt(buffer.getShort());
        long count = Integer.toUnsignedLong(buffer.getInt());

        if (version != 1 || flags != 0 ||
            count > MAX_ROWS ||
            HEADER_BYTES + count * ROW_BYTES != bytes.length) {
            throw new IllegalArgumentException(
                "Version/flags/count/frame size sai"
            );
        }

        List<PositionRow> rows = new ArrayList<>((int) count);

        for (int i = 0; i < (int) count; i++) {
            int id = buffer.getInt();
            float x = buffer.getFloat();
            float y = buffer.getFloat();

            if (!Float.isFinite(x) || !Float.isFinite(y)) {
                throw new IllegalArgumentException(
                    "Float không hữu hạn ở row " + i
                );
            }

            rows.add(new PositionRow(id, x, y));
        }

        return rows;
    }

    public static void main(String[] args) {
        List<PositionRow> source = List.of(
            new PositionRow(42, 1.25f, -0.5f),
            new PositionRow(99, 3.0f, 4.75f)
        );

        byte[] wire = encode(source);
        List<PositionRow> restored = decode(wire);

        if (!source.equals(restored)) {
            throw new AssertionError("Round-trip khác nhau");
        }

        System.out.println("PASS " + wire.length + " bytes");
        // Header 12 + hai rows * 12 = 36 bytes.
    }
}
```

### 20.1. Vì sao dùng `long` khi tính expected size?

Trường Count có 32 bit **không dấu**. Java `int` là số nguyên 32-bit có dấu, nên decoder dùng `Integer.toUnsignedLong` để không diễn giải những giá trị count cao thành số âm rồi bỏ qua validation.

Khi nhân `count * ROW_BYTES` bằng `long`, phép tính không bị tràn `int` ở bước tính kích thước kỳ vọng. Đồng thời `MAX_ROWS` giới hạn vùng cấp phát trước khi tạo `ArrayList`.

### 20.2. Kiểm tra schema trước khi cấp phát

Decoder kiểm tra:

1. Frame có tối thiểu header không?
2. Kích thước tổng dưới ngưỡng cho phép không?
3. Magic và version có phù hợp không?
4. Flags có những bit đã biết không?
5. Count có vượt ngưỡng không?
6. Length có đúng `12+12*count` không?
7. Giá trị float có phù hợp domain không?

Đây là tầng **wire validation**. Một hệ thống nghiệp vụ còn phải xác định ID có được phép âm/trùng hay không, tọa độ nằm trong miền nào, snapshot ứng với frame nào và source có được quyền gửi entity ID đó không.

### 20.3. Không có CRC vẫn có thể parse được, nhưng chưa phải giao thức có integrity

Ví dụ không có checksum. Dữ liệu byte bị thay đổi vẫn có thể có magic/version/count hợp lệ và cho ra một số float khác. Trong môi trường cần phát hiện lỗi hoặc chống sửa đổi, cần bổ sung cơ chế integrity/authentication thích hợp và versioned framing.

**CRC chỉ hỗ trợ phát hiện lỗi ngẫu nhiên**, không tạo bằng chứng xác thực/chống giả mạo. HMAC hoặc chữ ký số thuộc mô hình bảo mật riêng và cần canonicalization/key management.

## 21. Byte order, padding và alignment phải được thỏa thuận rõ

Hai máy có thể khác byte order; một compiler C/C++ có thể thêm padding giữa các trường; một JVM có thể đổi kích thước object header.

Giả sử người gửi muốn mã hóa số nguyên 32-bit `0x01020304`:

```text
Big-endian bytes:    01 02 03 04
Little-endian bytes: 04 03 02 01
```

Cùng bốn byte nếu đọc sai byte order có thể tạo giá trị khác.

### 21.1. Alignment trong RAM không được áp vào wire một cách vô thức

C struct:

```cpp
struct Header {
    char kind;
    int count;
};
```

Một compiler có thể đặt padding giữa `kind` và `count` theo ABI/alignment. Việc serialize trực tiếp các byte của struct còn có thể mang theo padding không xác định về mặt hợp đồng, endianness và ABI phụ thuộc platform.

Giao thức wire nên quy định byte offsets độc lập:

```text
offset 0: kind (uint8)
offset 1: count (uint32 little-endian)
total = 5 bytes
```

Hoặc chọn một schema-based format có quy tắc encoding tương ứng. Đừng đồng nhất **memory alignment** với **wire record size**.

### 21.2. Float cần chú ý bit pattern và đơn vị

Nếu contract là `float32 IEEE-754`, hai đầu cần cùng quy tắc về:

- Độ chính xác/làm tròn.
- Tính hợp lệ của NaN/Infinity.
- Âm zero và so sánh theo bit hay theo giá trị.
- Thứ tự byte trong encoding.
- Đơn vị tọa độ, trục, origin và coordinate system.

Một format nhị phân có thể bảo tồn bit pattern float mà JSON không làm giống hệt trong mọi trường hợp, nhưng **bit pattern đúng không đảm bảo ý nghĩa miền đúng**.

## 22. Chọn row-oriented hay columnar exchange?

Trong RAM, `Position[]` có thể được biểu diễn bằng array of objects hoặc SoA. Ở wire cũng có những lựa chọn tương ứng.

### 22.1. Row-oriented messages

```text
Row 0: [id0][x0][y0]
Row 1: [id1][x1][y1]
Row 2: [id2][x2][y2]
```

Phù hợp khi:

- Mỗi request/message quan tâm từng entity/record.
- Người nhận cần phần lớn field của mỗi record.
- Cần append/stream từng record đơn giản.
- Dữ liệu cần giữ trật tự record theo key/time.

### 22.2. Columnar batches

```text
IDs: [id0][id1][id2]...
X:   [x0] [x1] [x2] ...
Y:   [y0] [y1] [y2] ...
```

Có thể phù hợp khi:

- Người nhận xử lý batch lớn theo một số cột.
- Cần lọc/tổng hợp/vectorization.
- Tỷ lệ nén có lợi khi giá trị cùng cột tương tự nhau.
- Chi phí xây metadata/schema cho batch được bù bởi khối lượng dữ liệu.

Những hệ sinh thái columnar như **Apache Arrow** minh họa việc có một mô hình bộ nhớ/buffer có schema rõ ràng, nhưng **không được xem mọi memory buffer Arrow là một network framing protocol tự hoàn chỉnh**. Nếu truyền giữa tiến trình hoặc lưu file, cần đúng định dạng IPC/file và hợp đồng compatibility, lifetime, endianness, validity bitmap và metadata tương ứng.

### 22.3. Row/column không thay thế định nghĩa schema

Một batch SoA cần biết:

- Mọi cột có cùng số hàng không?
- Hàng thứ `i` ở hai cột thuộc cùng entity không?
- Field optional/nullable được đánh dấu thế nào?
- ID có thể trùng không?
- Mảng được sắp theo ID hay theo thứ tự xuất hiện?
- Có version hay dictionary encoding không?

Một buffer có nhiều cột rất nhanh nhưng **không có các bất biến này** là dữ liệu không an toàn để trao đổi.

## 23. Schema-based binary formats: điều gì được định nghĩa ngoài payload?

Các hệ định dạng dựa trên schema như Protocol Buffers, Avro hoặc các giải pháp tương tự có thể cung cấp cơ chế mã hóa và evolution theo rules cụ thể. Nhưng chúng **không tự hiểu nghiệp vụ**: “số tiền là VND minor units” hay “SKU duy nhất” vẫn phải được đặc tả và xác thực.

### 23.1. Một so sánh ở mức ý tưởng

| Phương án | Điểm mạnh có thể có | Cần thận trọng |
| --- | --- | --- |
| **JSON DTO** | Dễ debug, phổ biến, phù hợp API | Số lớn, canonicalization, overhead parse/byte, validation |
| **Tagged binary schema** | Compact, field IDs, có rules versioning | Field numbering, type changes, unknown fields, build/schema lifecycle |
| **Row binary tự định nghĩa** | Có thể rất gọn, predictable | Endianness, framing, version, limits, tooling tự làm |
| **Columnar batch** | Scan/nén cột, vectorized analytics | Batch overhead, sparse updates, ownership, alignment/nulls |
| **CSV** | Dễ trao đổi bảng đơn giản | Thiếu kiểu mạnh, delimiter/quote/newline, null/empty ambiguity |
| **Runtime-native serialization** | Có thể tiện trong một môi trường kín | Khó portable, coupling runtime, security và compatibility |

### 23.2. Chuyển field ID không giống đổi tên trường JSON

Ở các tagged binary format dùng field number, **số ID của field** có thể là phần quan trọng của tương thích, không chỉ tên source code. Việc tái sử dụng field ID cho ý nghĩa khác có thể khiến consumer đọc dữ liệu cũ thành giá trị không đúng.

Cần tuân theo quy tắc chính thức của **định dạng và schema version đang dùng**, ví dụ reserved/deprecated fields, type compatibility và xử lý unknown fields. Không coi mọi schema-based format có cùng quy tắc.

### 23.3. CSV cũng có hợp đồng cần nói rõ

Một file CSV có thể là:

```csv
orderId,sku,quantity,unitPriceMinor
ORD-A10456,BOOK-01,2,120000
ORD-A10456,PEN-02,3,7500
```

Nhưng phải quy định:

- Encoding và dấu phân cách.
- Header có bắt buộc không?
- Giá trị có thể chứa dấu phẩy, dấu nháy, newline không?
- Phân biệt null với empty string bằng cách nào?
- Quantity là integer, không phải văn bản tùy ý.
- ID dạng `00123` phải giữ số 0 đầu.
- Nếu xuất cho spreadsheet, giá trị từ nguồn chưa tin cậy có thể bị diễn giải thành **formula** khi mở bằng ứng dụng bảng tính.

**CSV không tự có schema type**; tệp phẳng không đồng nghĩa biên validation được bỏ qua.

## 24. Zero-copy và ownership: lợi ích chỉ có trong một ranh giới được kiểm soát

Một hệ thống dùng SoA/typed arrays có thể muốn không tạo object DTO cho từng phần tử khi gửi một batch lớn. Có thể dùng buffer có schema rõ và tránh một số lần copy. Nhưng phải phân biệt:

- **Không copy payload** vào object trung gian.
- **Không encode lại representation**.
- **Không clone giữa threads**.
- **Không copy khi truyền qua socket/kernel**.

Đó là những mục tiêu khác nhau, không phải một thuộc tính zero-copy chung duy nhất.

### 24.1. Khi nào chia sẻ buffer được?

Trong cùng tiến trình hay giữa worker dùng shared memory, consumer có thể đọc một buffer nếu:

- Nó hiểu đúng schema/stride/endianness.
- Buffer còn sống và chưa bị free/detach.
- Không có writer sửa dữ liệu ngoài cơ chế đồng bộ.
- Có version/snapshot barrier đảm bảo các cột thuộc cùng thời điểm.
- Không consumer nào được phép sửa vùng mà producer vẫn sở hữu.
- Dữ liệu không lộ thông tin nội bộ ngoài phạm vi ủy quyền.

### 24.2. View không phải bản sao

```typescript
const buffer = new ArrayBuffer(16);
const full = new Uint8Array(buffer);
const view = full.subarray(4, 8);

view[0] = 99;
console.log(full[4]); // 99
```

`subarray` tạo **view chia sẻ backing buffer**. Một code dùng `Readonly<Uint8Array>` ở TypeScript cũng không tự ngăn mutation qua view khác.

Nếu cần snapshot độc lập, phải copy hoặc chuyển quyền sở hữu theo giao thức. Một lần copy ở biên có thể **đáng giá để giữ đúng hợp đồng**.

### 24.3. Dữ liệu nhị phân đi qua mạng vẫn có framing và security

Ngay cả một chunk SoA có layout phù hợp giữa hai dịch vụ, người gửi vẫn cần chuyển số byte tới người nhận; frame phải có version, length, giới hạn, xác thực và xử lý payload lỗi. Không thể lấy địa chỉ của một mảng trong process A rồi giả định process B có thể dereference nó.

## 25. Serialize khi dữ liệu đang thay đổi: snapshot phải nhất quán

Đây là vấn đề xuất hiện rõ trong ECS hoặc hệ thống xử lý đồng thời.

Giả sử worker 0 cập nhật `Position`, worker 1 thêm/bỏ component `Velocity` và một API thread đang serialize state:

```text
Frame N:
  Position.x đã cập nhật
  Velocity signature vẫn ở frame N-1
  entity location vừa bị swap
        |
        v
API serialize ngay lúc này?
```

Nếu không có hợp đồng snapshot, API có thể tạo payload pha trộn hai thời điểm, hoặc gán nhầm cột cho entity khác sau swap-and-pop.

### 25.1. Một mô hình an toàn theo pha

```mermaid
flowchart TD
    A["State đã commit ở version N"] --> B["Systems xử lý vùng có owner rõ"]
    B --> C["Thu structural commands / writes"]
    C --> D["Barrier: mọi iterator/worker hoàn tất"]
    D --> E["Commit changes, cập nhật mapping ID"]
    E --> F["Kiểm tra invariant: cột/ID/version khớp"]
    F --> G["Tạo immutable snapshot/projection"]
    G --> H["Encode rồi publish wire message"]
```

Một cách khác là double buffering hoặc MVCC snapshot với reader/version lifecycle phù hợp. **Không phải hệ nào cũng phải dừng toàn bộ chương trình để serialize**, nhưng cần biết snapshot đại diện state/version nào.

### 25.2. Một batch DTO không tự nguyên tử

Giả sử API đang dựng response gồm 10.000 entity. Nếu nó đọc những chunk khác nhau ở các thời điểm khác nhau, có thể lấy 5.000 entity trước khi structural change và 5.000 entity sau. Response có thể sai invariant toàn batch dù **mỗi record riêng lẻ đều hợp lệ**.

Có thể:

- Chỉ serialize từ **snapshot cố định**.
- Dùng MVCC/versioned read nhất quán.
- Tạo projection sau structural barrier.
- Trả kèm snapshot version và kiểm tra không thay giữa chừng, có cơ chế retry có giới hạn.

### 25.3. Không lộ internal row như public identity

Một entity có thể từ `chunk=3,row=17` chuyển sang `chunk=5,row=2` sau khi thêm component. Wire DTO cần business ID hoặc stable handle có scope/lifetime rõ, không dùng row/chunk như định danh ổn định.

## 26. Streaming và framing: một message không phải một lần `read()`

Trên một byte stream như TCP, ranh giới gọi `read()` **không phải** ranh giới message. Một message có thể tới thành nhiều phần; nhiều message có thể dồn trong một lần đọc.

### 26.1. Length-prefixed frames

Một format đơn giản:

```text
[uint32 length][length bytes payload]
[uint32 length][length bytes payload]
...
```

Decoder phải:

1. Gom đủ 4 byte length.
2. Parse length theo endian đã quy định.
3. Kiểm tra `0 <= length <= MAX_FRAME_BYTES` trước cấp phát.
4. Gom đủ payload.
5. Decode payload theo version/schema.
6. Khi hết frame, giữ lại byte dư cho frame tiếp theo.

Đừng giả định dữ liệu đến đủ trong một lần đọc hoặc toàn bộ payload luôn nhỏ và lành tính.

### 26.2. Backpressure và giới hạn buffer

Nếu producer gửi nhanh hơn consumer xử lý, bộ đệm sẽ tăng. Streaming an toàn cần:

- Giới hạn số frame/byte đang chờ.
- Dừng hoặc giảm tốc độ nhận khi downstream không theo kịp.
- Timeout và hủy có quy tắc.
- Không buffer toàn bộ tệp lớn nếu có thể xử lý từng chunk.
- Validation theo chunk và invariant cấp toàn message/batch.

**Streaming không đồng nghĩa không có trạng thái:** parser phải giữ offset, length còn thiếu, version, checksum hoặc object đang xây dở. DOP khuyến khích giữ trạng thái đó **cục bộ, rõ quyền sở hữu và có giới hạn**.

### 26.3. Nén và decompression bomb

Một frame nén 1 MB có thể giải nén thành kích thước lớn hơn rất nhiều. Giới hạn chỉ trên compressed bytes **không đủ** nếu downstream cấp RAM theo độ dài giải nén do sender khai báo.

Cần giới hạn decompressed bytes, nesting, record count và thời gian xử lý; cân nhắc streaming decompression với budget rõ.

## 27. Dữ liệu ngoài biên luôn cần mô hình đe dọa

Định dạng trao đổi là **ranh giới tin cậy**, ngay cả khi dùng định dạng nhị phân có schema. Một parser phải chịu được input lỗi/cố ý gây hại.

### 27.1. Những giới hạn thường cần

| Rủi ro | Biện pháp |
| --- | --- |
| Payload quá lớn | Giới hạn byte trước parse, dùng bounded buffers |
| Array/count khổng lồ | Kiểm tra count/length và phép nhân không tràn trước cấp phát |
| Object nesting sâu | Giới hạn độ sâu hoặc parser hỗ trợ budget |
| Decimal string cực dài | Giới hạn chiều dài trước `BigInt`/decimal conversion |
| Unknown version | Reject/quarantine hoặc migration được định nghĩa |
| Duplicate IDs/SKUs | Kiểm tra uniqueness theo miền |
| Field trùng trong JSON | Parser có policy xử lý duplicate keys nếu cần |
| NaN/Infinity/null bất hợp lệ | Validate miền giá trị |
| Số tiền bị làm tròn | Parse từ integer string/binary integer chính xác |
| Chèn dữ liệu ngoài schema | Allowlist, policy unknown fields rõ |
| Truy cập sai tenant | Authorization sau khi parse/validate |
| Malicious compressed content | Budget cả compressed/decompressed |
| Bị sửa trên đường truyền | Integrity/authentication theo threat model |

### 27.2. Java native object deserialization không phải mặc định an toàn

Java có cơ chế object serialization với `Serializable`/`ObjectInputStream`, nhưng **không nên deserialize object stream không tin cậy một cách tùy tiện**. Một object graph từ dữ liệu bên ngoài có thể kích hoạt đường xử lý tạo object/callback và phụ thuộc mạnh vào classpath/runtime.

Đối với API công khai, thường nên ưu tiên **schema DTO cụ thể, allowlist kiểu và validation riêng** thay vì chấp nhận arbitrary object graph do bên gửi chọn. Nếu hệ thống buộc dùng Java object serialization, cần các chính sách lọc, giới hạn, kiểm thử và bảo vệ theo hướng dẫn an toàn của runtime đang dùng.

### 27.3. Schema validation không đồng nghĩa authorization

Một event có `orderId="ORD-A10456"` hợp lệ về cú pháp chưa có nghĩa user/request ấy được phép sửa đơn hàng đó. Authorization cần dựa trên identity và policy của hệ thống nhận, không chỉ tin field `userId` hay `tenantId` do sender tự điền.

### 27.4. Dữ liệu giao thức có thể là bí mật

Heap dump, wire logs, dead-letter queue và trace có thể chứa PII hoặc tokens. Cần redaction/retention/encryption theo chính sách sản phẩm. Không log nguyên payload chứa dữ liệu nhạy cảm chỉ để debug parser.

## 28. Determinism và canonical serialization

Hai JSON document có thể có **cùng ý nghĩa object** nhưng khác bytes:

```json
{"a":1,"b":2}
```

```json
{"b":2,"a":1}
```

Nếu hợp đồng không quy định thứ tự key, cả hai có thể biểu diễn cùng cặp field. Nhưng hash của dãy byte sẽ khác.

### 28.1. Khi nào cần canonicalization?

- Ký số hoặc HMAC trên representation được chuẩn hóa.
- Content-addressed storage.
- Cache key dùng nội dung.
- Snapshot diff hoặc reproducible builds.
- So sánh golden test giữa hai ngôn ngữ.

Cần một đặc tả canonicalization được cả hai đầu áp dụng đúng, không chỉ “sort các property bằng mắt”.

### 28.2. Những bẫy trong canonicalization

- Thứ tự key và Unicode normalization.
- Escape sequence tương đương cho cùng chuỗi.
- Biểu diễn number `1`, `1.0`, exponent.
- `-0`, NaN, Infinity nếu format cho phép.
- Decimal lớn và số nguyên mất chính xác.
- Duplicate field names.
- Thời gian cùng instant nhưng format offset khác.
- Thứ tự phần tử trong array (thường **có ý nghĩa**).
- Không thể tái tạo Map insertion order khi dữ liệu nhập đã không lưu thứ tự đó.

Hàm `projectOrderWire` sắp dòng SKU và tạo field theo thứ tự nhất định, giúp output **ổn định trong ví dụ**. Nó **không tạo một chuẩn canonical JSON cross-platform cho chữ ký số**.

### 28.3. Hash và integrity khác identity nghiệp vụ

Hash nội dung có thể dùng xác định một representation được chuẩn hóa, nhưng không thay **business ID** của một đơn hàng. Hai snapshot đơn hàng cùng ID nhưng khác thời điểm có hash khác; hai đơn hàng khác ID nhưng có những field giống nhau không thể mặc nhiên coi là cùng thực thể.

## 29. Cross-language interoperability: cùng từ nhưng có thể khác kiểu

Cùng một logical field có thể được triển khai khác nhau:

| Khái niệm | Java | TypeScript | Lưu ý wire |
| --- | --- | --- | --- |
| Integer 64-bit | `long` | `bigint` hoặc number hạn chế | JSON number không giữ mọi int64 chính xác |
| Decimal money | `BigDecimal` / `BigInteger` | `bigint` / decimal library | Contract về scale/rounding |
| Timestamp | `Instant` | `Date` / epoch millis | UTC, độ chính xác, precision loss |
| Optional | `Optional<T>` hoặc null | optional/undefined/null | Missing/null/default khác nhau |
| Map | `Map<K,V>` | `Map<K,V>` | Wire map key rules/ordering |
| Byte array | `byte[]` | `Uint8Array` | Encoding, signedness, lifetime |
| Set | `Set<T>` | `Set<T>` | Wire uniqueness, ordering |
| Float | `float`/`double` | `number` | Có thể cần float32/float64 rõ |

### 29.1. JavaScript `Date` chỉ có độ chính xác millisecond

Một hệ Java có thể biểu diễn thời điểm với nanosecond precision trong `Instant`, trong khi `Date` của JavaScript gắn với millisecond precision. Nếu schema cần microsecond/nanosecond chính xác, **đừng âm thầm cắt xuống milli** khi chuyển qua JavaScript.

Một hợp đồng khác có thể dùng seconds + nanoseconds hoặc chuỗi ISO với precision đã quy định, và decoder phải dùng type/library đủ khả năng giữ precision.

### 29.2. Boolean và enum cũng cần hợp đồng

Không dựa vào `0/1/2` làm enum mà bỏ danh sách nhãn hoặc semantics. Khi thêm một giá trị enum mới, consumer cũ phải biết reject, treat-as-unknown hay chuyển sang fallback phù hợp. Không được tự chọn default “UNKNOWN = false” nếu làm sai quyết định nghiệp vụ.

### 29.3. Unicode và IDs

Một bên có thể so sánh chuỗi bằng code points, một bên dùng locale-aware collation, trong khi database dùng collation khác. Với ID cần bất biến xuyên hệ thống, thường phải định nghĩa tập ký tự/normalization và so sánh rõ. Ví dụ schema SKU trong bài giới hạn ASCII uppercase để đơn giản hóa những khác biệt ấy.

## 30. Snapshot, command và event: ba kiểu message khác nhau

Dù cùng JSON, ý nghĩa của message khác nhau đáng kể.

### 30.1. Snapshot

```json
{
  "kind": "OrderSnapshot",
  "schemaVersion": 1,
  "orderId": "ORD-A10456",
  "status": "PAID",
  "revision": 17
}
```

Nó mô tả **state tại revision 17**, không nhất thiết chứa toàn bộ lịch sử đạt tới state ấy.

### 30.2. Command

```json
{
  "kind": "PayOrder",
  "schemaVersion": 1,
  "commandId": "CMD-X100",
  "orderId": "ORD-A10456"
}
```

Nó là **yêu cầu thực hiện hành động**, cần authorization, preconditions và cơ chế xử lý kết quả. Command hợp lệ về schema có thể bị từ chối do trạng thái nghiệp vụ.

### 30.3. Event

```json
{
  "kind": "OrderPaid",
  "schemaVersion": 1,
  "eventId": "EVT-Z100",
  "orderId": "ORD-A10456",
  "revision": 17,
  "occurredAt": "2026-12-13T08:30:00.000Z"
}
```

Nó biểu diễn **một sự kiện đã xảy ra** theo hợp đồng của producer, thường tham gia replay/projection. Cần idempotency và ordering phù hợp để không xử lý trùng hoặc đảo thứ tự cùng aggregate.

### 30.4. Không dùng một object domain làm cả ba thứ

Một `Order` internal có thể giữ caches/index/locks/state tạm. Snapshot DTO, command DTO và event DTO có các trường, trust level, versioning và lifetime khác nhau. Việc có nhiều DTO rõ nghĩa không phải “code thừa” khi nó bảo vệ hợp đồng của hệ thống.

## 31. Chi phí biểu diễn: encode/decode là phần của pipeline

Chọn một định dạng không chỉ dựa trên số byte payload hoặc thời gian serialize một object nhỏ.

Một mô hình tổng chi phí:

\[
T_{\mathrm{end\text{-}to\text{-}end}} =
T_{\mathrm{validate\ input}}+
T_{\mathrm{decode}}+
T_{\mathrm{map\ to\ memory}}+
T_{\mathrm{process}}+
T_{\mathrm{project}}+
T_{\mathrm{encode}}+
T_{\mathrm{transfer}}.
\]

Có thể cộng thêm persistence, retry và scheduling, tùy đường dữ liệu.

### 31.1. Khi dùng chung biểu diễn chưa chắc nhanh hơn

Giữ một object graph dùng cho cả API và algorithm có thể giảm bước mapping, nhưng:

- Có thể phải giữ nhiều field lạnh trong kernel nóng.
- Runtime references và GC tăng.
- Gây coupling giữa internal state và public schema.
- Khó version/authorization.
- Dễ công bố trạng thái mutable dở dang.

Ngược lại, chuyển sang SoA mỗi request chỉ để chạy một kernel cực ngắn có thể tạo nhiều copy hơn lợi ích cache.

### 31.2. Công thức hoàn vốn cho một representation tối ưu

Đặt:

- \(C\): chi phí chuyển từ DTO/domain sang SoA.
- \(F\): số lượt quét trên cùng SoA.
- \(T_o\): thời gian một lượt xử lý object graph.
- \(T_s\): thời gian một lượt xử lý SoA.
- \(P\): chi phí project kết quả ra wire model.

Ta cân nhắc:

\[
C+F\,T_s+P < F\,T_o
\]

hay:

\[
C+P < F(T_o-T_s).
\]

Nếu \(F=1\) và \(C+P\) rất lớn, giữ object model có thể tốt hơn. Nếu \(F\) rất lớn và xử lý chỉ cần vài cột, SoA có cơ hội đáng kể.

**Công thức là mô hình sơ bộ**, chưa bao gồm cache warming, GC, memory pressure và concurrency; cần đo thực tế.

## 32. Benchmark những gì, ở đúng tầng nào?

Một benchmark serialization đúng cần trả lời **câu hỏi rõ ràng**.

| Bài đo | Đầu vào/đầu ra | Cần tính thời gian nào? |
| --- | --- | --- |
| JSON encode | Validated DTO → UTF-8 bytes | Projection, stringify, UTF-8 nếu production làm vậy |
| JSON decode | UTF-8 bytes → DomainOrder | Decode charset, parse, validate, BigInt, Map |
| Binary encode | Rows → byte[] | Validation, allocation, write |
| Binary decode | byte[] → rows/SoA | Frame validation, allocation, mapping |
| Graph ↔ SoA | Domain object graph ↔ columns | ID/index, copy, GC |
| Full HTTP/API | Request bytes → response bytes | Parse, auth, domain op, serialize và transport |
| Event replay | Log events → state/projection | Version migration, ordering, duplicate events |
| Columnar scan | Batch buffers → result | Kernel + filter, không nhầm với load cost |

### 32.1. Kiểm soát các biến gây sai lệch

- Dữ liệu test giống nhau về giá trị/độ phức tạp, không chỉ cùng số record.
- Ghi rõ số byte encoded, object count, heap allocation và memory peak.
- Cùng điều kiện warm-up/JIT, GC, thread count và phần cứng.
- Nhiều lượt/fork; đo median/độ phân tán thay vì một lần chạy.
- Không cho phép compiler loại bỏ kết quả tính toán.
- Giữ giới hạn kích thước, validation và error semantics tương đương.
- Thử nhiều tỷ lệ dữ liệu optional và chuỗi dài/ngắn.
- Đo nén riêng nếu hệ thống thật có compression.
- Có golden tests chứng minh cùng ý nghĩa data sau decode.

### 32.2. Chọn representation theo workload

| Workload | Hướng cân nhắc |
| --- | --- |
| API public với khách hàng đa nền tảng, debug quan trọng | JSON DTO/schema minh bạch |
| Message throughput lớn, schema tương đối ổn | Schema-based binary, có compatibility policy |
| Phân tích cột lớn, nhiều scan | Columnar buffers/batch |
| Giao thức nội bộ nhị phân cực gọn | Custom binary chỉ khi chịu được chi phí đặc tả/tooling |
| Dữ liệu graph nhiều identity | ID/reference tables hoặc graph-aware format |
| Dữ liệu cần lưu lâu năm | Versioning/migration/khả năng đọc lịch sử |
| Pha ECS/physics nóng | SoA/chunks nội bộ, wire projection tại barrier |

Không có kết luận “binary luôn nhanh hơn JSON” hoặc “columnar luôn tiết kiệm băng thông nhất” cho mọi dữ liệu, CPU và pattern truy cập.

## 33. Kiểm thử tương thích, round-trip và golden vectors

Round-trip trong cùng ngôn ngữ là cần, nhưng chưa đủ.

### 33.1. Kiểm thử chính xác loại

Một bộ test nên chứa:

1. Dữ liệu nhỏ/hợp lệ và dữ liệu lớn ở ngưỡng.
2. ID có chữ số 0 đầu, ký tự Unicode nếu contract cho phép.
3. Giá trị số gần giới hạn an toàn của `Number` và decimal integer lớn.
4. Thời điểm UTC, ngày nhuận, precision, offset không được phép.
5. Field missing, null, empty string và unknown field.
6. Duplicate SKU, ID không tồn tại và foreign-key lỗi.
7. JSON malformed, duplicate keys nếu parser hỗ trợ phát hiện.
8. Binary magic/version/flags/count sai.
9. Binary frame thiếu một byte hoặc dư byte.
10. NaN/Infinity và float round-trip theo hợp đồng.
11. Dữ liệu chứa reference sharing/cycles nếu giao thức hỗ trợ graph.
12. Kiểm tra snapshot trong lúc có worker/structural changes.
13. Các phiên bản producer/consumer được hỗ trợ.
14. Retry cùng event ID và replay đúng thứ tự.
15. Kết quả buffer sau lỗi decode không được công bố như state đã commit.

### 33.2. Golden vectors cross-language

Tạo một số **wire payload chuẩn đã được kiểm duyệt** (golden vectors) và chạy qua producer/consumer ở từng ngôn ngữ:

```text
Java encode  ──────→ golden bytes ─────→ TS decode
TS encode    ──────→ golden bytes ─────→ Java decode
Old reader   ←───── persisted V1 bytes
New reader   ←───── persisted V1/V2 bytes
```

Kiểm tra:

- Byte-level equality nếu có **canonical encoding**.
- Semantic equality nếu format cho phép nhiều biểu diễn cùng nghĩa.
- Numeric/time precision.
- Domain invariants sau mapping.
- Schema compatibility và error policy.

### 33.3. Property-based testing

Sinh ngẫu nhiên những domain order hợp lệ, thực hiện `encode→decode`, rồi so **giá trị**:

- ID, currency, timestamp.
- Tập SKU và giá trị mỗi line.
- Tổng tiền dẫn xuất.
- Độ lớn payload không vượt giới hạn.
- Không lộ object identity như một điều kiện phải giữ nếu contract chỉ yêu cầu giá trị.

Thêm fuzz các payload sai để kiểm tra parser không crash, không cấp phát vô hạn, không công bố trạng thái partial và luôn báo lỗi hợp đồng có kiểm soát.

## 34. Những ngộ nhận thường gặp

**“Object Java/TypeScript chính là định dạng truyền dữ liệu.”** Không. Heap layout, reference, Map internals và runtime metadata không phải schema cross-process.

**“`JSON.stringify` có thể round-trip mọi kiểu JavaScript.”** Không. BigInt, Map, Date, undefined, NaN, Infinity, functions, cycles và object identity có semantics khác nhau.

**“JSON number có thể giữ mọi số nguyên 64-bit trong JavaScript.”** Không. `Number` chỉ biểu diễn chính xác các số nguyên an toàn trong miền tương ứng.

**“Parse JSON thành công thì dữ liệu hợp lệ.”** Không. Parsing chỉ kiểm tra cú pháp; còn schema, domain, authorization và constraints.

**“TypeScript `as OrderWireV1` là validation runtime.”** Không. Cast không chạy validation.

**“Một DTO chứa đầy đủ cache/internal state thì giảm copy và tốt hơn.”** Không chắc; nó có thể leak thông tin và gắn schema public vào implementation nội bộ.

**“Array of objects và SoA chỉ khác tên biến.”** Không. Chúng có pattern truy cập, footprint, quyền sở hữu, thao tác mutation và chi phí mapping khác nhau.

**“Gửi byte thô của struct là portable.”** Không. Padding, pointer width, endian, alignment, ABI và runtime object header có thể khác.

**“Binary frame không cần giới hạn vì count đã có trong header.”** Sai. Count chưa tin cậy phải được kiểm tra trước cấp phát và trước mọi phép nhân có nguy cơ overflow.

**“CRC là bằng chứng người gửi được xác thực.”** Không. CRC phát hiện nhiều lỗi ngẫu nhiên, không bảo vệ chống giả mạo có chủ đích.

**“Zero-copy nghĩa là không có boundary validation.”** Không. Chính vùng byte được chia sẻ vẫn cần schema, lifetime, ownership và trust controls.

**“Hai message cùng schemaVersion thì chắc chắn có cùng ý nghĩa.”** Không nếu semantics/units bị đổi ngoài hợp đồng.

**“Thêm optional field luôn backward compatible.”** Không nếu consumer strict, field mới làm đổi nghĩa hoặc default không an toàn.

**“Unknown field luôn phải bỏ qua.”** Tùy giao thức. Có hệ cần reject để không bỏ sót một điều kiện nghiệp vụ quan trọng.

**“`null` và missing có nghĩa giống nhau.”** Không nhất thiết; snapshot, PATCH và event thường có contract khác.

**“Snapshot và event có thể dùng cùng object vì field giống nhau.”** Không mặc định. Snapshot là state tại version, event mô tả thay đổi đã xảy ra, command là yêu cầu hành động.

**“Sắp lại mọi array khi serialize để tạo canonical JSON.”** Sai nếu thứ tự array mang nghĩa nghiệp vụ.

**“Nếu đã chạy nhanh với SoA thì trả SoA thẳng ra API luôn tốt.”** Không. Người nhận cần contract, version, mapping ID và có thể cần row-centric DTO.

**“Serialize có thể đọc ECS bất kỳ lúc nào.”** Không nếu dữ liệu đang bị di chuyển/đổi cột và chưa có snapshot nhất quán.

**“Đo riêng tốc độ stringify đủ để chọn format.”** Không. Cần tính parse, validate, mapping, copy, GC, transfer, replay, lifecycle và dữ liệu thực.

## 35. Checklist thiết kế ranh giới tuần tự hóa

| Nhóm | Câu hỏi cần xác minh |
| --- | --- |
| **Semantics** | Message là snapshot, command hay event? |
| **Identity** | ID có nghĩa/bền vững ở phạm vi nào, có dùng row/chunk sai không? |
| **Schema** | Trường/kiểu/đơn vị/nullable/optional/required được mô tả rõ? |
| **Version** | Producer–consumer nào tương thích; unknown fields xử lý thế nào? |
| **Number** | Có mất chính xác int64/decimal, overflow, float NaN/-0 không? |
| **Time** | UTC/offset, precision, timezone, leap-day đã được quy định? |
| **Graph** | Sharing/cycle có cần bảo tồn bằng IDs không? |
| **Encoding** | Charset, endian, signedness, padding, alignment, compression? |
| **Framing** | Length prefix/count/record size đúng, overflow check đủ? |
| **Security** | Byte/depth/count limits, auth, integrity, PII/logging? |
| **Validation** | Parse khác domain validation và authorization? |
| **Mapping** | Domain ↔ DTO có kiểm tra field và invariant? |
| **Ownership** | Có alias/buffer mutable, lifetime và snapshot barrier? |
| **Ordering** | Array order, event order và canonicalization có rõ? |
| **Failure** | Partial decode/encode/batch có thể bị công bố không? |
| **Performance** | Đã đo projection, parse/encode, GC, bandwidth, full pipeline? |
| **Testing** | Có round-trip, golden cross-language, compatibility và fuzz? |

Không phải mọi API nhỏ đều cần một custom binary codec. **Một DTO JSON rõ ràng, có version và validator tốt** thường đáng tin cậy hơn một phép chép bộ nhớ “nhanh” nhưng không định nghĩa hợp đồng.

## 36. Bài tập thực hành

### Bài tập 1: Phân biệt hai representation

Một Java service dùng `HashMap<Long,Order>` và truyền JSON object chứa `orderId`, `status`, `items`.

**Yêu cầu:** Xác định phần nào thuộc in-memory model và phần nào thuộc wire contract. Vì sao không đưa hash bucket hoặc object address vào response?

**Gợi ý:** Hash buckets và pointer phục vụ runtime, không có ý nghĩa lâu dài ở receiver. Dùng business ID và field semantics.

### Bài tập 2: JSON mất giá trị

Cho object có `Date`, `Map`, `BigInt` và `undefined`.

**Yêu cầu:** Dự đoán hành vi `JSON.stringify` của từng kiểu và thiết kế DTO không mất ý nghĩa.

**Gợi ý:** Date thường thành ISO string, Map không thành entries, BigInt mặc định throw, undefined bị bỏ ở object hoặc thành null trong array.

### Bài tập 3: Số nguyên lớn

Một ID là `9007199254740993` và `JSON.parse` trên JavaScript consumer nhận nó là JSON number.

**Yêu cầu:** Giải thích rủi ro, đề xuất cách truyền ID an toàn.

**Gợi ý:** Dùng opaque string hoặc integer encoding có parser giữ đủ độ rộng; không coi ID là số để tính toán.

### Bài tập 4: Tiền và đơn vị

Đơn hàng có hai dòng: 2 × 120000 và 3 × 7500 minor units.

**Yêu cầu:** Tính tổng; nêu vì sao không dùng float để truyền giá trị lớn, và hợp đồng cần định nghĩa thêm những gì về currency.

**Gợi ý:** Tổng 262500; cần unit/scale/rounding và maximum, không trộn các đơn vị.

### Bài tập 5: Domain khác wire

Domain dùng `Map<sku,Line>`, wire dùng `items[]`.

**Yêu cầu:** Viết quy tắc map hai chiều và cách xử lý SKU lặp.

**Gợi ý:** Decode phải validate uniqueness; encode cần xác định thứ tự dòng, không dùng Map hash layout làm contract.

### Bài tập 6: Mô hình lỗi

Một request chứa `quantity=-5` và `unitPriceMinor="free"` nhưng JSON syntax hợp lệ.

**Yêu cầu:** Phân biệt lỗi cú pháp, schema và domain; đề xuất thông điệp lỗi theo đường dẫn trường.

**Gợi ý:** `$.items[0].quantity` và `$.items[0].unitPriceMinor`; không trả toàn bộ payload bí mật.

### Bài tập 7: Missing vs null

PATCH profile có ba payload: `{}`, `{"nickname":null}` và `{"nickname":""}`.

**Yêu cầu:** Định nghĩa contract cho từng trường hợp, giải thích vì sao `if (nickname)` không đủ.

**Gợi ý:** Có thể lần lượt là giữ nguyên, xóa, đặt chuỗi rỗng; cần kiểm tra sự hiện diện property.

### Bài tập 8: Chuỗi tham chiếu vòng

Order A trỏ B, B trỏ A; cả hai trỏ chung Customer C.

**Yêu cầu:** Vẽ schema dạng bảng IDs để không phải inline object graph lặp vô hạn và vẫn giữ identity sharing.

**Gợi ý:** Entity tables + foreign keys, validation ID uniqueness/referential integrity.

### Bài tập 9: Đọc binary frame

Frame có header 12 byte và \(N\) rows, mỗi row 12 byte.

**Yêu cầu:** Với \(N=500\), tính tổng length; nêu các bước kiểm tra trước khi cấp phát decoder.

**Gợi ý:** \(12+500\times12=6012\) byte; kiểm magic/version/count/length và upper bound.

### Bài tập 10: Endianness

Sender ghi uint32 `0x01020304` dưới little-endian nhưng consumer đọc big-endian.

**Yêu cầu:** Viết byte sequence và kết quả đọc sai; nêu cách phòng tránh.

**Gợi ý:** Bytes `04 03 02 01`; nếu đọc big-endian, giá trị thành `0x04030201`.

### Bài tập 11: Cấu hình JVM và wire schema

JVM producer đổi từ compressed oops sang uncompressed oops sau nâng cấp, còn DTO JSON vẫn giữ nguyên.

**Yêu cầu:** Wire consumer có cần đổi không? Vì sao?

**Gợi ý:** Không nếu producer chỉ xuất logical schema; cần đổi khi byte protocol bị ràng buộc sai vào memory layout.

### Bài tập 12: Schema evolution

V2 thêm `salesChannel`, consumer V1 dùng strict decoder từ bài.

**Yêu cầu:** Dự đoán kết quả; đề xuất hai chính sách versioning hợp lệ.

**Gợi ý:** Strict V1 reject; có thể triển khai V2 reader, hoặc đổi contract cho phép unknown fields theo quy tắc tương thích đã kiểm chứng.

### Bài tập 13: Canonicalization

Hai JSON document có cùng cặp `a=1,b=2` nhưng khác key order.

**Yêu cầu:** Khi nào có thể coi cùng nghĩa; khi nào khác bytes gây lỗi? Thiết kế yêu cầu cho chữ ký số.

**Gợi ý:** Phải có chuẩn canonicalization cụ thể cho toàn format, không chỉ sort top-level keys.

### Bài tập 14: Chia sẻ buffer

Hai view `Uint8Array` trỏ vào cùng buffer, một worker sửa view A trong lúc consumer serialize view B.

**Yêu cầu:** Khi nào payload có thể pha trộn state, đề xuất ownership/snapshot barrier.

**Gợi ý:** View không phải copy; có thể dùng snapshot, double buffering hoặc chuyển quyền sở hữu.

### Bài tập 15: Streaming length prefix

Một TCP stream trả 2 byte length, rồi 2 byte còn lại, rồi nửa payload.

**Yêu cầu:** Thiết kế state machine ngắn để decode đúng một frame, không đọc thiếu hoặc ăn sang frame sau.

**Gợi ý:** WAIT_LENGTH → WAIT_PAYLOAD → VALIDATE → EMIT → WAIT_LENGTH, với max bytes và backpressure.

### Bài tập 16: Giới hạn payload nén

Một message 100 KB sau nén có thể giải nén thành 1 GB.

**Yêu cầu:** Vì sao max compressed bytes không đủ? Cần giới hạn nào trước/during decompression?

**Gợi ý:** Giới hạn output decompressed, count, nesting, CPU/time budget và buffer capacity.

### Bài tập 17: So sánh row và column

System cần tính trung bình `x` trên một triệu entity, nhưng API client cần đọc từng entity đầy đủ.

**Yêu cầu:** Đề xuất in-memory model và wire format phù hợp cho hai nhu cầu; nêu chi phí projection.

**Gợi ý:** SoA cho kernel, row DTO cho API hoặc columnar batch cho analytics; đo số lần quét trước khi quyết định copy.

### Bài tập 18: Tính hoàn vốn

Chi phí DTO→SoA = 15 ms, projection ngược = 5 ms, một lượt object scan = 6 ms, một lượt SoA scan = 4 ms.

**Yêu cầu:** Tính số lượt nguyên ít nhất để SoA nhanh hơn theo mô hình chi phí.

**Gợi ý:** \(20+4F<6F\Rightarrow F>10\); cần ít nhất 11 lượt.

## 37. Ghi nhớ

**Mô hình trong bộ nhớ và định dạng trao đổi giải quyết hai bài toán khác nhau.** Một bên tối ưu cách xử lý của một tiến trình; bên kia định nghĩa cách các hệ thống độc lập cùng hiểu dữ liệu. Không nên lấy object graph, Map internals, pointer, SoA row hoặc JVM header làm hợp đồng wire, cũng không nên buộc mọi kernel nóng dùng nguyên một DTO chỉ vì DTO dễ serialize.

Các nguyên tắc chính:

- **Tách bốn tầng:** domain values, in-memory layout, DTO/schema và encoded bytes.
- **Chuyển biểu diễn có kiểm soát:** parse/validate ở biên; map sang domain có bất biến; project trường được phép trước encode.
- **Giữ đơn vị và độ chính xác:** ID không phải pointer; tiền lớn dùng integer/decimal chính xác; timestamp có timezone/precision rõ.
- **Bảo toàn identity theo nhu cầu:** snapshot giá trị khác graph sharing; cần reference thì dùng IDs và kiểm tra khóa tham chiếu.
- **Version là hợp đồng:** optional/nullable/default, unknown fields và schema evolution phải được test với những cặp producer–consumer được hỗ trợ.
- **Bytes có quy tắc riêng:** UTF-8, endian, framing, signedness, count/length và security budgets không tự suy từ kiểu trong RAM.
- **Không bỏ qua ownership:** serialize phải thấy snapshot nhất quán; shared views, ECS migration và các worker đồng thời cần barrier hoặc giao thức version.
- **Đo hiệu năng end-to-end:** copy để validate/serialize đôi khi là chi phí đáng trả để giữ đúng nghĩa, an toàn và khả năng nâng cấp.

Đó là tinh thần của **DATA_ORIENTED_PROGRAMMING**: mô hình dữ liệu và hợp đồng phải đủ rõ để code có thể tự do thay đổi bố trí bộ nhớ — object graph, SoA, ECS, chunk, batch hay SIMD — **mà không vô tình thay đổi cách người nhận hiểu dữ liệu**. Tính đúng đắn ở ranh giới trao đổi tạo nền tảng để tối ưu bên trong bằng số liệu thực, thay vì dùng mẹo serialize nhanh nhưng mất thông tin và khó duy trì.


