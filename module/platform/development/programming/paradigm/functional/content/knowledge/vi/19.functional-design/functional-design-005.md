# Tách giải mã, kiểm tra hợp lệ, biến đổi và mã hóa dữ liệu

Một API nhận yêu cầu tính giá đơn hàng dưới dạng JSON. Sau khi nhận chuỗi JSON, chương trình cần trả lời bốn câu hỏi **khác nhau**:

1. **Giải mã (decode):** Chuỗi này có đúng cú pháp và hình dạng dữ liệu mong đợi không?
2. **Kiểm tra hợp lệ (validate):** Những giá trị đã đọc có đáp ứng quy tắc của nghiệp vụ không?
3. **Biến đổi (transform):** Từ dữ liệu đã hợp lệ, kết quả nghiệp vụ cần tính là gì?
4. **Mã hóa (encode):** Kết quả đó phải được biểu diễn ra định dạng truyền tải nào để trả cho hệ thống khác?

Nếu gộp cả bốn việc vào một hàm vừa đọc JSON, vừa tính tiền, vừa sửa database và vừa ghi phản hồi, mã có vẻ ngắn nhưng khó biết lỗi đến từ đâu, khó kiểm thử và khó thay đổi giao thức. Trong **Functional Programming**, ta ưu tiên **hàm nhỏ có kiểu đầu vào/đầu ra rõ ràng**, truyền dữ liệu qua các bước biến đổi, và giữ I/O ở ranh giới hệ thống.

~~~text
               DỮ LIỆU BÊN NGOÀI (không đáng tin cậy)
                                |
                                v
                     +-------------------+
            Chuỗi -->| 1. DECODE         |--> Dữ liệu có cấu trúc
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 2. VALIDATE       |--> Dữ liệu miền hợp lệ
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 3. TRANSFORM      |--> Kết quả nghiệp vụ
                     +-------------------+
                                |
                                v
                     +-------------------+
                     | 4. ENCODE         |--> JSON/bytes/sự kiện
                     +-------------------+
                                |
                                v
                       DỮ LIỆU ĐẦU RA

Các nhánh thất bại ở decode/validate phải được xử lý tường minh.
I/O nhận/gửi và lưu trữ nằm tại lớp biên ngoài pipeline thuần.
~~~

Bài thuộc chương **Thiết kế bằng hàm** của module **FUNCTIONAL_PROGRAMMING**. Đây là nơi các nguyên tắc **pure function**, **dữ liệu bất biến**, **hàm bậc cao**, **hợp thành**, **suy luận về tác dụng phụ** và **Functor/Monad** trở thành những lựa chọn thiết kế cụ thể.

Sau bài học, bạn có thể:

- Phân biệt **cú pháp/kiểu dữ liệu ở biên**, **bất biến miền nghiệp vụ**, **phép tính nghiệp vụ** và **hợp đồng dữ liệu đầu ra**.
- Thiết kế pipeline với kiểu trung gian và lỗi tách biệt, thay vì sử dụng `any`, `null` hoặc exception chung cho mọi trường hợp.
- Viết các bước thuần trong TypeScript và đọc được kiến trúc tương ứng trong Haskell.
- Chọn `map`, `flatMap`/`bind`, `Either`/`Result` hoặc Applicative validation phù hợp.
- Kiểm soát các vấn đề thực tế: phiên bản schema, số tiền, dữ liệu nhạy cảm, độ lớn payload, ghi database, kiểm thử và tương thích API.

## 1. Mỗi giai đoạn có một trách nhiệm

Sự khác nhau quan trọng không nằm ở tên hàm, mà nằm ở **điều kiện đầu vào mà hàm được phép giả định và điều hàm cam kết ở đầu ra**.

| Giai đoạn | Nhận vào | Trả ra | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Decode** | Bytes, text hoặc cấu trúc `unknown` | Kiểu dữ liệu đầu vào có cấu trúc; hoặc `DecodeError` | Có đọc được và có đúng hình dạng không? |
| **Validate** | Dữ liệu đã giải mã | Dữ liệu miền hợp lệ; hoặc `ValidationError` | Giá trị này có được nghiệp vụ chấp nhận không? |
| **Transform** | Giá trị miền đã hợp lệ | Kết quả nghiệp vụ hoặc quyết định miền | Cần tính toán và suy luận điều gì? |
| **Encode** | Kết quả miền | DTO/JSON/bytes theo giao thức | Công bố kết quả ra bên ngoài thế nào? |

Ví dụ yêu cầu:

~~~json
{
  "customerId": "C-41",
  "quantity": 2,
  "unitPriceDong": "125000",
  "currency": "VND"
}
~~~

- **Decode** xác nhận `customerId` là chuỗi, `quantity` là số, `unitPriceDong` là chuỗi và `currency` là chuỗi. JSON đúng cú pháp nhưng có `quantity: []` vẫn sai **hình dạng**.
- **Validate** xác nhận mã khách hàng theo quy ước, số lượng là số nguyên dương trong giới hạn, giá hợp lệ và đơn vị tiền được hỗ trợ.
- **Transform** tính thành tiền: `2 × 125000 = 250000` đồng, không đọc đồng hồ hay tự truy cập hệ thống thanh toán.
- **Encode** chuyển kết quả thành cấu trúc công khai và JSON, chẳng hạn dùng **chuỗi chữ số** cho tổng tiền lớn để tránh giới hạn của JSON number.

Đường phân chia giữa **decode hình dạng** và **validate giá trị** là một **quy ước thiết kế**; một thư viện schema có thể gộp cả hai. Điều quan trọng là giữ được **ý nghĩa lỗi và kiểu sau từng bước**, không nhất thiết ép mọi codebase phải có đúng bốn file riêng.

## 2. Decode: biến dữ liệu không đáng tin cậy thành cấu trúc có kiểu

### 2.1. JSON.parse chưa phải kiểm tra kiểu

Trong TypeScript:

~~~typescript
const value = JSON.parse('{"quantity":"hai"}');
~~~

`JSON.parse` đọc cú pháp JSON nhưng **không hiểu** schema nghiệp vụ. Nó có thể trả object, mảng, chuỗi, `null`, số hoặc boolean. Ghi chú `as Order` sau `JSON.parse` chỉ **nói với trình biên dịch hãy tin người lập trình**, không xác thực dữ liệu ở runtime.

~~~typescript
type IncomingOrder = {
  quantity: number;
};

// Không an toàn: assertion không kiểm tra runtime.
const order = JSON.parse('{"quantity":"hai"}') as IncomingOrder;
console.log(order.quantity + 1); // "hai1", không phải số học
~~~

Trong hệ thống có đầu vào từ HTTP, file, message queue hoặc tiện ích bên thứ ba, hãy coi giá trị vừa phân tích là **`unknown`** và kiểm tra trước khi chuyển sang kiểu nội bộ.

### 2.2. Tách lỗi cú pháp với lỗi cấu trúc

~~~text
'{"quantity":'          -- JSON sai cú pháp
'{"quantity":"hai"}'    -- JSON đúng cú pháp, sai kiểu trường
'{"quantity":-2}'       -- JSON đúng, kiểu number đúng, sai luật nghiệp vụ
~~~

Hai trường hợp đầu phù hợp với **lỗi decode** nếu decode chịu trách nhiệm kiểm tra cấu trúc. Trường hợp thứ ba là **lỗi validate**, miễn là quy ước cho phép `quantity` đi qua decode dưới kiểu `number` rồi mới kiểm tra khoảng giá trị.

Sự phân loại này giúp thông báo chính xác: `"Cơ thể JSON không hợp lệ"` khác với `"Trường quantity phải là số"` và khác với `"Số lượng phải lớn hơn 0"`.

### 2.3. Không đưa toàn bộ object chưa kiểm tra vào mô hình miền

Một nguyên tắc an toàn là **chỉ chiếu ra các trường đã khai báo**:

~~~typescript
type WireInput = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: string;
  currency: string;
}>;
~~~

Nếu object JSON chứa thêm những trường như `role`, `isAdmin` hoặc `discountOverride`, bước decode không được tự ý trải (*spread*) toàn bộ object đó vào đối tượng miền có quyền hạn cao hơn.

~~~typescript
// Dễ dẫn đến mass assignment nếu chưa có chính sách rõ:
// const domain = { ...untrustedJson, status: "approved" };

// An toàn hơn: chọn chính xác trường được nhận.
const selected = {
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
};
~~~

Việc **cho phép hay từ chối trường không biết** cũng cần là một chính sách schema rõ ràng. Từ chối giúp phát hiện sai hợp đồng sớm; bỏ qua có thể hỗ trợ tương thích tiến hóa. Dù chọn chính sách nào, không để trường không biết tự động thay đổi quyền hoặc dữ liệu miền.

## 3. Validate: biến kiểu dữ liệu thành bất biến nghiệp vụ

**Đúng kiểu không đồng nghĩa hợp lệ.** Một `quantity` có thể là `number` nhưng bằng `NaN`, `2.5`, `0` hoặc số rất lớn. Một mã khách hàng có thể là `string` nhưng sai định dạng. Một chuỗi giá tiền có thể chứa số âm, dấu phân cách hoặc giá trị quá giới hạn.

Quy ước minh họa của bài:

| Trường | Hình dạng sau decode | Điều kiện validate |
| --- | --- | --- |
| `customerId` | `string` | Dạng `C-` theo sau 1–8 chữ số, chữ số đầu 1–9 |
| `quantity` | `number` | Số nguyên an toàn từ 1 đến 100 |
| `unitPriceDong` | `string` | Dãy chữ số thập phân chuẩn, giá lớn hơn 0 và không quá 100 tỷ đồng |
| `currency` | `string` | Chính xác là `VND` |

Những điều kiện trên là **quy tắc ví dụ**, không phải quy chuẩn phổ quát. Một sản phẩm thật có thể cho số lượng bằng 0 trong giỏ nháp, có nhiều loại tiền tệ hoặc quy tắc mã khách hàng khác.

### 3.1. Dùng kiểu miền để biểu thị giả thiết đã được xác nhận

~~~typescript
type ValidOrder = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: bigint;
  currency: "VND";
}>;
~~~

Điểm khác `WireInput`:

- `unitPriceDong` đã được chuyển từ chuỗi thập phân sang **`bigint`**.
- `currency` được thu hẹp thành literal type **`"VND"`**.
- Một giá trị `ValidOrder` do **hàm validate đã kiểm tra** tạo ra có thể được các bước nghiệp vụ sử dụng theo các giả thiết đã thống nhất.

TypeScript dùng **structural typing**: một người viết code vẫn có thể tự dựng object có kiểu `ValidOrder` hoặc ép kiểu sai. Vì vậy, đây là **ranh giới theo kiến trúc và kỷ luật module**, chưa phải một chứng minh bất khả giả mạo ở runtime. Khi bất biến quan trọng, có thể dùng constructor/factory không xuất nội bộ, opaque/branded types hoặc module giới hạn quyền tạo giá trị.

### 3.2. Kiểm tra nhiều trường độc lập: gom lỗi hay dừng sớm?

Giả sử khách hàng vừa nhập sai mã vừa nhập số lượng âm.

- **Fail-fast:** trả lỗi đầu tiên, thường là lựa chọn tự nhiên của `Either`/`Result` khi nối bằng `bind`.
- **Error accumulation:** trả cả hai lỗi để người dùng sửa trong một lượt, thường phù hợp với `Validation` theo phong cách Applicative.

Các trường có thể kiểm tra **độc lập** có thể được gom lỗi. Trường phụ thuộc nhau, như `"mã vận chuyển chỉ hợp lệ với quốc gia đã chọn"`, cần xác định thứ tự kiểm tra và quan hệ phụ thuộc; không thể luôn dùng một phép gom hoàn toàn độc lập.

### 3.3. Kiểm tra phải dựa trên dữ liệu có sẵn

Hàm `validate` thuần không tự gọi database, không đọc thời gian và không lấy tỷ giá thời điểm hiện tại. Nếu luật cần thông tin ngoài, ví dụ `"khách hàng có được phép mua không"`, lớp I/O phải **cung cấp dữ liệu/snapshot cần thiết** để kiểm tra hoặc tách một bước kiểm tra có hiệu ứng có tên rõ ràng.

~~~text
Đọc khách hàng từ DB  -- hiệu ứng
       |
       v
validateWithCustomer(request, customerSnapshot) -- thuần
       |
       v
Quyết định nghiệp vụ
~~~

Nếu trạng thái khách hàng có thể thay đổi đồng thời, quyết định hợp lệ trên snapshot **không tự bảo đảm** rằng thao tác ghi tiếp theo vẫn hợp lệ. Cần transaction hoặc kiểm tra phiên bản ở ranh giới lưu trữ.

## 4. Transform: tính toán miền trên dữ liệu đã tin cậy

Sau khi nhận `ValidOrder`, hàm nghiệp vụ không cần kiểm tra lại `typeof quantity` hoặc phân tích chuỗi JSON. Nó làm việc trên **mô hình miền**:

~~~typescript
type Quote = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: bigint;
  currency: "VND";
}>;

function calculateQuote(order: ValidOrder): Quote {
  return {
    customerId: order.customerId,
    quantity: order.quantity,
    totalDong: BigInt(order.quantity) * order.unitPriceDong,
    currency: order.currency
  };
}
~~~

Hàm `calculateQuote` là **hàm thuần** trong giả thiết đầu vào thuộc miền đã validate: cùng `ValidOrder` cho cùng `Quote`; không thay đổi object đầu vào hay gọi hệ thống ngoài.

Dùng `bigint` giúp **phép cộng/nhân số nguyên chính xác** không gặp sai số binary64. Tuy vậy, `bigint` không có phần thập phân: nếu nghiệp vụ cần thuế, chiết khấu hoặc quy đổi tiền tệ, phải quy định **đơn vị, tỷ lệ, cách làm tròn và thời điểm làm tròn**. Chọn `bigint` không tự giải quyết toàn bộ số học tiền tệ.

### 4.1. Phân biệt transform với side effect

~~~typescript
// Biến đổi thuần: trả bản ghi mới.
function withStatus(quote: Quote) {
  return { ...quote, status: "quoted" as const };
}

// Không còn là phép biến đổi thuần:
// async function calculateAndSave(order: ValidOrder) {
//   const quote = calculateQuote(order);
//   await database.save(quote);
//   return quote;
// }
~~~

Phiên bản thứ hai thực hiện I/O và có thể thất bại do kết nối, giao dịch hoặc quyền truy cập. Nên đặt việc ghi tại một **application handler** hoặc adapter; phần tính giá vẫn là hàm độc lập, dễ kiểm thử.

### 4.2. Biến đổi không nhất thiết là một hàm

Với pipeline nghiệp vụ lớn, có thể ghép nhiều hàm nhỏ:

~~~text
ValidOrder
    |
 normalizeBusinessFields
    |
 calculateSubtotal
    |
 applyKnownRules
    |
 deriveQuote
    v
  Quote
~~~

Mỗi hàm nên có kiểu đầu vào/đầu ra nêu rõ điều kiện của nó. Tránh chia quá nhỏ tới mức người đọc phải nhảy qua hàng chục hàm không mang ý nghĩa nghiệp vụ, nhưng cũng tránh một hàm biết mọi chi tiết parse, kiểm tra, tính toán, lưu trữ và trình bày.

## 5. Encode: chuyển mô hình miền thành hợp đồng công khai

Kết quả `Quote` có trường `totalDong: bigint`. JSON chuẩn **không có cú pháp riêng cho BigInt**, và `JSON.stringify` trực tiếp một object chứa `bigint` sẽ ném `TypeError` trong JavaScript thông thường.

~~~typescript
// Sẽ thất bại khi stringify với BigInt:
// JSON.stringify({ totalDong: 250000n });
~~~

Thay vì đổi `bigint` sang `number` (có thể mất chính xác với số lớn), ta định nghĩa **DTO đầu ra** (*data transfer object*) với chuỗi số:

~~~typescript
type QuoteDto = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: string;
  currency: "VND";
}>;

function toQuoteDto(quote: Quote): QuoteDto {
  return {
    customerId: quote.customerId,
    quantity: quote.quantity,
    totalDong: quote.totalDong.toString(),
    currency: quote.currency
  };
}

function encodeQuote(quote: Quote): string {
  return JSON.stringify(toQuoteDto(quote));
}
~~~

Ví dụ phản hồi:

~~~json
{
  "customerId": "C-41",
  "quantity": 2,
  "totalDong": "250000",
  "currency": "VND"
}
~~~

**Encode không chỉ là `JSON.stringify`.** Nó còn là bước **chọn dữ liệu được phép công bố**, đặt tên trường, biểu diễn số/ngày/enum, xác định phiên bản schema và bỏ các chi tiết nội bộ.

### 5.1. Không vô tình lộ dữ liệu nội bộ

Nếu `Quote` hoặc đối tượng miền thực tế có trường nội bộ như mã định danh vận hành, thông tin kiểm toán, token hay dữ liệu cá nhân, không nên mặc định serialize toàn bộ bằng `{ ...domain }`.

~~~typescript
type PrivateAccount = Readonly<{
  id: string;
  name: string;
  internalRiskScore: number;
}>;

type PublicAccount = Readonly<{ id: string; name: string }>;

function toPublicAccount(input: PrivateAccount): PublicAccount {
  return { id: input.id, name: input.name };
}
~~~

Hàm encode chọn **chính xác các trường** phù hợp với hợp đồng công khai. Đây là nguyên tắc bảo vệ dữ liệu, không chỉ là vấn đề định dạng.

### 5.2. Phân biệt output DTO với domain model

Domain model phục vụ **bất biến và phép tính**. DTO phục vụ **giao thức truyền tải**. Một enum miền có thể được mã hóa thành chuỗi bên ngoài; một số nguyên chính xác có thể thành chuỗi chữ số; một thời điểm có thể thành chuỗi ISO 8601 theo múi giờ được thống nhất.

Không nên ép domain model chứa những lựa chọn chỉ phục vụ giao thức như tên khóa JSON, thông báo đa ngôn ngữ hoặc `null` dùng cho tương thích với ứng dụng cũ.

## 6. Ví dụ TypeScript xuyên suốt: bốn bước đầy đủ

Đây là một triển khai giáo dục **có thể dùng như một khối mã độc lập**. Nó nhận JSON yêu cầu, kiểm tra hình dạng, xác nhận luật nghiệp vụ, tính tổng tiền bằng `bigint`, rồi mã hóa kết quả thành JSON. Không có database hoặc request HTTP thật bên trong các hàm lõi.

~~~typescript
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DecodeIssue = Readonly<{
  kind: "syntax" | "shape";
  code: string;
  field?: string;
}>;

type ValidationIssue = Readonly<{
  field: "customerId" | "quantity" | "unitPriceDong" | "currency";
  code: string;
}>;

type WireInput = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: string;
  currency: string;
}>;

type ValidOrder = Readonly<{
  customerId: string;
  quantity: number;
  unitPriceDong: bigint;
  currency: "VND";
}>;

type Quote = Readonly<{
  customerId: string;
  quantity: number;
  totalDong: bigint;
  currency: "VND";
}>;

type ProcessIssue =
  | Readonly<{ stage: "decode"; issue: DecodeIssue }>
  | Readonly<{ stage: "validate"; issues: readonly ValidationIssue[] }>;

// (1) DECODE: chỉ xác nhận cú pháp và kiểu cấu trúc.
function decodeOrder(rawJson: string): Result<WireInput, DecodeIssue> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(rawJson) as unknown;
  } catch {
    return {
      ok: false,
      error: { kind: "syntax", code: "invalid-json" }
    };
  }

  if (
    typeof parsed !== "object" ||
    parsed === null ||
    Array.isArray(parsed)
  ) {
    return {
      ok: false,
      error: { kind: "shape", code: "expected-object" }
    };
  }

  const data = parsed as Record<string, unknown>;
  const expectedTypes: readonly [keyof WireInput, string][] = [
    ["customerId", "string"],
    ["quantity", "number"],
    ["unitPriceDong", "string"],
    ["currency", "string"]
  ];

  for (const [field, expected] of expectedTypes) {
    if (typeof data[field] !== expected) {
      return {
        ok: false,
        error: { kind: "shape", code: "wrong-type", field }
      };
    }
  }

  // Chỉ lấy các trường đã định nghĩa, bỏ qua trường khác
  // theo chính sách ví dụ; không spread object chưa tin cậy.
  return {
    ok: true,
    value: {
      customerId: data.customerId as string,
      quantity: data.quantity as number,
      unitPriceDong: data.unitPriceDong as string,
      currency: data.currency as string
    }
  };
}

// (2) VALIDATE: kiểm tra các luật nghiệp vụ và gom lỗi độc lập.
function validateOrder(
  input: WireInput
): Result<ValidOrder, readonly ValidationIssue[]> {
  const issues: ValidationIssue[] = [];

  if (!/^C-[1-9][0-9]{0,7}$/.test(input.customerId)) {
    issues.push({ field: "customerId", code: "invalid-id" });
  }
  if (
    !Number.isSafeInteger(input.quantity) ||
    input.quantity < 1 ||
    input.quantity > 100
  ) {
    issues.push({ field: "quantity", code: "out-of-range" });
  }
  if (input.currency !== "VND") {
    issues.push({ field: "currency", code: "unsupported" });
  }

  let price: bigint | undefined;
  // Giới hạn số chữ số trước khi gọi BigInt trên dữ liệu ngoài.
  if (
    /^(0|[1-9][0-9]*)$/.test(input.unitPriceDong) &&
    input.unitPriceDong.length <= 12
  ) {
    price = BigInt(input.unitPriceDong);
    if (price < 1n || price > 100_000_000_000n) {
      issues.push({ field: "unitPriceDong", code: "out-of-range" });
    }
  } else {
    issues.push({ field: "unitPriceDong", code: "invalid-money" });
  }

  if (issues.length > 0 || price === undefined) {
    return { ok: false, error: issues };
  }

  return {
    ok: true,
    value: {
      customerId: input.customerId,
      quantity: input.quantity,
      unitPriceDong: price,
      currency: "VND"
    }
  };
}

// (3) TRANSFORM: chỉ tính toán thuần trên dữ liệu hợp lệ.
function calculateQuote(order: ValidOrder): Quote {
  return {
    customerId: order.customerId,
    quantity: order.quantity,
    totalDong: BigInt(order.quantity) * order.unitPriceDong,
    currency: order.currency
  };
}

// (4) ENCODE: công bố DTO đúng schema, đổi BigInt sang string.
function encodeQuote(quote: Quote): string {
  const dto = {
    customerId: quote.customerId,
    quantity: quote.quantity,
    totalDong: quote.totalDong.toString(),
    currency: quote.currency
  };
  return JSON.stringify(dto);
}

// Hợp thành: phân biệt lỗi decode và lỗi validate.
function processQuote(rawJson: string): Result<string, ProcessIssue> {
  const decoded = decodeOrder(rawJson);
  if (!decoded.ok) {
    return {
      ok: false,
      error: { stage: "decode", issue: decoded.error }
    };
  }

  const validated = validateOrder(decoded.value);
  if (!validated.ok) {
    return {
      ok: false,
      error: { stage: "validate", issues: validated.error }
    };
  }

  return {
    ok: true,
    value: encodeQuote(calculateQuote(validated.value))
  };
}

const sample = JSON.stringify({
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
});
console.log(processQuote(sample));
// { ok: true, value:
//   '{"customerId":"C-41","quantity":2,"totalDong":"250000","currency":"VND"}'
// }

console.log(processQuote("{"));
// { ok: false, error: { stage: "decode",
//   issue: { kind: "syntax", code: "invalid-json" } } }

console.log(processQuote(JSON.stringify({
  customerId: "wrong",
  quantity: -3,
  unitPriceDong: "0",
  currency: "USD"
})));
// Nhánh validate với bốn lỗi theo thứ tự kiểm tra.
~~~

### 6.1. Những quyết định thiết kế cố ý trong ví dụ

**Decode không ép kiểu tùy tiện:** nếu `quantity` là `"2"`, hàm trả lỗi hình dạng thay vì tự chuyển chuỗi thành số. Nếu ứng dụng cho phép coercion, hãy định nghĩa một bước chuyển có tên và quy tắc cụ thể.

**Validate mới quyết định khoảng hợp lệ:** `quantity: -3` có kiểu `number` nhưng không thuộc miền chấp nhận. `Number.isSafeInteger` từ chối cả số thập phân, vô cực, `NaN` và số nguyên vượt phạm vi an toàn.

**Giá tiền qua chuỗi:** giữ số nguyên đồng chính xác khi truyền qua JSON, thay vì phụ thuộc độ chính xác của `number`. Bộ kiểm tra cũng giới hạn độ dài chuỗi trước khi tạo `bigint`.

**Giữ mã lỗi thay vì phát lại đầu vào:** cấu trúc `DecodeIssue` và `ValidationIssue` có mã ổn định, không đưa cả payload nhạy cảm vào thông báo. Ở sản phẩm thật, có thể bổ sung vị trí lỗi an toàn, yêu cầu tương thích và hỗ trợ quốc tế hóa.

**Bỏ qua trường dư là chính sách của ví dụ:** có thể chọn từ chối trường lạ, đặc biệt ở API nội bộ chặt chẽ. Điều cốt lõi là trường lạ **không được đưa sang domain model một cách tự động**.

**Đầu ra được thiết kế riêng:** `Quote` chứa `bigint` cho phép tính; JSON đầu ra dùng chuỗi. Đây là khác biệt hợp lệ giữa **mô hình miền** và **wire format**.

## 7. Giải mã và kiểm tra hợp lệ có thể hoán đổi không?

Thông thường, **không**. Validate cần dữ liệu đã có kiểu phù hợp để suy luận. Một hàm kỳ vọng `quantity: number` không được phép đọc ngay một chuỗi JSON tùy ý mà chưa có bước kiểm tra hình dạng.

~~~text
raw JSON text
   |
   v
decode syntax/shape
   |
   v
WireInput
   |
   v
validate business invariants
   |
   v
ValidOrder
~~~

Tuy vậy, **chuẩn hóa** đôi khi nằm giữa decode và validate:

~~~text
decode -> normalize -> validate -> transform -> encode
~~~

Ví dụ, một API có thể **cho phép bỏ khoảng trắng quanh mã khách hàng**. Nếu vậy, hãy viết `normalizeCustomerId` với quy tắc rõ ràng rồi validate giá trị đã chuẩn hóa. Không nên âm thầm cắt khoảng trắng, chuyển chữ thường, bỏ dấu hoặc đổi múi giờ khi hợp đồng không cho phép: việc chuẩn hóa tùy tiện có thể tạo hai định danh giống nhau một cách ngoài ý muốn.

### 7.1. Phân biệt lỗi parse, lỗi schema và lỗi miền

~~~text
'{"quantity":'             -> sai cú pháp JSON
'{"quantity":"2"}'         -> sai kiểu nếu schema đòi number
'{"quantity":-2}'          -> đúng kiểu, sai luật nghiệp vụ
'{"quantity":2}'           -> giá trị trường quantity hợp lệ
~~~

Để kết luận **toàn bộ yêu cầu** hợp lệ còn phải xét các trường bắt buộc khác. Đừng xem một trường đúng là đủ để nhận cả payload.

### 7.2. Giới hạn vai trò của thư viện schema

Một thư viện validator có thể cùng lúc parse JSON, xác thực kiểu, ép giá trị, biến đổi mặc định và chạy rule tùy chỉnh. Dùng thư viện đó không sai, nhưng hãy làm rõ:

- Lỗi nào là **không đọc được giao thức**?
- Lỗi nào là **không đúng hợp đồng cấu trúc**?
- Lỗi nào là **quy tắc nghiệp vụ không thỏa**?
- Giá trị mặc định hoặc phép coercion đã diễn ra ở đâu?
- Đầu ra sau validate có được **đảm bảo ở runtime**, hay chỉ là type assertion?

Tách trách nhiệm theo **mặt ý nghĩa** vẫn hữu ích ngay cả khi các bước được triển khai chung trong một hàm của thư viện.

## 8. Thiết kế lỗi theo giai đoạn và cách hợp thành

Một chuỗi xử lý có thể thất bại ở nhiều điểm:

~~~text
raw
 |--decode failure---> DecodeIssue
 |
 WireInput
 |--validation failure---> [ValidationIssue]
 |
 ValidOrder
 |--business failure---> DomainIssue (nếu nghiệp vụ có nhánh lỗi)
 |
 Quote
 |--encoding failure---> EncodeIssue (nếu encoder tổng quát có thể lỗi)
 |
 encoded output
~~~

Ở ví dụ ở phần 6, `calculateQuote` và `encodeQuote` được xây trên **đầu vào và định dạng hẹp đã kiểm soát**, nên mô hình đơn giản coi chúng là hàm tổng (*total*) trong miền cho phép. Với encoder tổng quát nhận object bất kỳ, `JSON.stringify` **có thể ném lỗi** (ví dụ vòng tham chiếu hoặc `bigint` chưa chuyển), nên kiểu `Result<Bytes, EncodeIssue>` hoặc bước bắt lỗi ở biên có thể cần thiết.

### 8.1. `Result/Either` giúp giữ lỗi là dữ liệu

Một hàm:

~~~text
decode   : Raw -> Result<WireInput, DecodeIssue>
validate : WireInput -> Result<ValidOrder, ValidationIssue[]>
compute  : ValidOrder -> Quote
encode   : Quote -> RawResponse
~~~

không cần ném exception cho mọi trường sai. Với lỗi có thể dự kiến, người gọi nhận **kiểu có nhánh thành công/thất bại**; điều này làm cho xử lý lỗi rõ trong chữ ký.

Các lỗi **runtime ngoài dự kiến** như lập trình sai, hỏng môi trường hoặc hết tài nguyên cần được xử lý theo chính sách khác, không nên giả làm `"quantity invalid"`.

### 8.2. `map`, `flatMap` và `Applicative` xuất hiện ở đâu?

Hình dung kiểu:

~~~text
map       : (A -> B) -> Result<A,E> -> Result<B,E>
flatMap   : Result<A,E> -> (A -> Result<B,E>) -> Result<B,E>
~~~

- **`map`** thích hợp khi bước tiếp theo là hàm thuần `A -> B`, như `calculateQuote`.
- **`flatMap`/`bind`** dùng khi bước tiếp theo cũng có thể lỗi, như validate, nếu kiểu lỗi đã được thống nhất hoặc được mở rộng bằng một cách có chủ đích.
- **Applicative validation** phù hợp khi muốn **tích lũy nhiều lỗi độc lập**, thay vì dừng ở lỗi đầu tiên.

Ví dụ đại số:

~~~haskell
fmap calculateQuote validatedOrder
-- Either ValidationError Quote
~~~

Nếu `calculateQuote :: ValidOrder -> Quote`, dùng `fmap` là đủ. Nếu hàm kiểm tra còn trả `Either Error ...`, có thể nối bằng `>>=`. Tuy nhiên, khi mỗi giai đoạn có **kiểu lỗi khác nhau**, ta phải ánh xạ lỗi về một sum type chung hoặc dùng cơ chế hợp thành tương thích; không thể nối hai `Either` khác kiểu lỗi rồi coi trình biên dịch tự biết phải chuyển đổi ra sao.

## 9. Haskell: thiết kế kiểu và chuỗi xử lý

Trong Haskell, một thiết kế tương ứng có thể được mô tả bằng **chữ ký kiến trúc**:

~~~haskell
-- Chữ ký minh họa; các kiểu cần được định nghĩa trong ứng dụng.

decodeOrder  :: ByteString -> Either DecodeError WireInput
validate    :: WireInput -> Either [ValidationIssue] ValidOrder
calculate   :: ValidOrder -> Quote
encodeQuote :: Quote -> ByteString

process :: ByteString -> Either ProcessError ByteString
~~~

Với các hàm đã có, chương trình có thể ánh xạ lỗi từng bước:

~~~haskell
process raw = do
  wire  <- mapLeft FromDecode (decodeOrder raw)
  order <- mapLeft FromValidation (validate wire)
  pure (encodeQuote (calculate order))
~~~

Trong đoạn trên, `mapLeft` và các constructor `FromDecode`/`FromValidation` chỉ là **ký hiệu minh họa** cho thao tác chuyển các kiểu lỗi sang `ProcessError`; chúng không phải API Haskell dựng sẵn với đúng tên ấy. Có thể triển khai bằng `either`, dùng `first` từ `Data.Bifunctor` hoặc một hàm helper phù hợp.

### 9.1. Cú pháp `do` không đồng nghĩa đã chạy I/O

Nếu `process` dùng `Either`, biểu thức `do` chỉ là cách viết chuỗi nối `>>=` cho các phép tính **thuần có thể thất bại**. Nó không tự mở file hay gọi API.

Nếu chương trình cần đọc dữ liệu thật:

~~~haskell
main :: IO ()
main = do
  raw <- readFile "order.json"
  -- Chuyển String sang biểu diễn phù hợp trước khi gọi parser.
  -- Xử lý Either của bước thuần, rồi quyết định ghi phản hồi.
  pure ()
~~~

Đoạn này chỉ minh họa **lớp biên `IO`**, không phải triển khai hoàn chỉnh của `process` với `ByteString`. Với file hoặc HTTP thật, ứng dụng phải xử lý mã hóa text, kích thước đầu vào và ngoại lệ I/O.

### 9.2. Lưu ý về thư viện thực tế

Thư viện JSON như **aeson** có thể kết hợp parse và xác thực shape bằng các bộ giải mã theo kiểu. Ví dụ khái niệm:

~~~haskell
-- Trong một ứng dụng dùng thư viện JSON:
-- eitherDecodeStrict' :: FromJSON a => ByteString -> Either String a
~~~

Kiểu `FromJSON a` quy định cách đọc dữ liệu đầu vào thành `a`. Cần xác định **những gì được coi là lỗi cấu trúc** trong parser và **những luật nghiệp vụ nào được kiểm tra riêng**. Không nên viết một instance giải mã vừa gọi database vừa gửi email chỉ để "xác thực" một đối tượng.

## 10. Functional core và imperative shell

Trong kiến trúc ứng dụng:

~~~text
                        IMPERATIVE SHELL
HTTP / File / Queue ---> read bytes
                              |
                              v
                        FUNCTIONAL CORE
                          decode
                            |
                          validate
                            |
                         transform
                            |
                          encode
                              |
                              v
                        IMPERATIVE SHELL
                      send response / save
~~~

**Lõi thuần** giúp:

- Tính toán **quyết định**: cùng đầu vào cho cùng đầu ra.
- Kiểm thử nhanh bằng ví dụ và property-based testing.
- Dễ thay HTTP bằng file hoặc message queue mà không sửa luật tính tiền.
- Dễ giải thích nơi phát sinh lỗi và nơi có tác dụng phụ.

**Lớp biên** chịu trách nhiệm:

- Đọc bytes, giải nén, chuyển bộ mã, xác thực danh tính và giới hạn tài nguyên.
- Gọi database, lấy snapshot, đồng hồ, tỷ giá hoặc config cần thiết.
- Lưu trạng thái trong transaction, gửi thông điệp, ghi log và trả HTTP.
- Quản lý timeout, retry, hủy, quan sát lỗi và tính đồng thời.

Đây là **định hướng**, không phải quy tắc rằng mọi thao tác decode/encode luôn thuần. Ví dụ, một decoder đọc trực tiếp từ socket hoặc một encoder ghi từng byte ra stream sẽ có phần I/O; có thể tiếp tục tách **quy tắc chuyển đổi** và **cơ chế đọc/ghi** nếu lợi ích đủ lớn.

### 10.1. Lỗi lưu dữ liệu không phải lỗi validate

Giả sử người dùng gửi một đơn hàng hợp lệ, hàm miền tạo ra `Quote`. Điều này **không có nghĩa** đơn hàng đã lưu thành công. Nếu database timeout, đó là **lỗi thực thi hoặc trạng thái giao dịch chưa được xác nhận**, không phải `InvalidQuantity`.

Một handler thực tế thường có dạng:

~~~text
decode -> validate -> đọc snapshot cần thiết -> transform
     -> kiểm tra và commit nguyên tử -> encode response -> gửi
~~~

Quyết định có thứ tự nào phụ thuộc yêu cầu. Ví dụ, có thể xác thực danh tính và giới hạn payload **trước cả decode**, hoặc đọc dữ liệu miền **sau khi** các kiểm tra đầu vào rẻ đã đạt. Điều quan trọng là mỗi bước có hợp đồng rõ và những thao tác I/O không bị trộn vào các hàm mà người khác tưởng là thuần.

## 11. Những điểm dễ nhầm khi thiết kế API JSON

### 11.1. `null`, thiếu trường và giá trị hợp lệ

~~~json
{}
~~~

~~~json
{"discountCode": null}
~~~

~~~json
{"discountCode": ""}
~~~

Ba payload có thể mang ý nghĩa khác nhau: **không gửi trường**, **gửi giá trị null**, hoặc **gửi chuỗi rỗng**. Với một API cập nhật từng phần, chúng có thể lần lượt là *không thay đổi*, *xóa giá trị*, *đặt chuỗi rỗng*; đây là **quy ước cần ghi rõ**, không phải ngữ nghĩa bắt buộc của JSON.

Đối với số lượng, `0` và `false` không tự đồng nghĩa với vắng mặt. Trong TypeScript, `value ?? fallback` chỉ mặc định khi `value` là `null` hoặc `undefined`, còn `value || fallback` còn thay thế cả giá trị falsy như `0`, `false`, `""`.

### 11.2. Tên trường không nhất thiết giống nhau ở ba mô hình

~~~text
Incoming DTO:  customer_id, unit_price_dong
Domain model:  customerId, unitPriceDong
Outgoing DTO:  customerId, totalDong
~~~

Đây có thể là một quyết định hữu ích:

- Tách ứng dụng khỏi lựa chọn đặt tên của một đối tác.
- Giữ domain model ổn định khi giao thức đầu vào thay đổi.
- Không vô tình công bố tất cả trường nội bộ.

Nhưng ánh xạ quá nhiều lớp không mang khác biệt thực chất có thể tạo chi phí phát triển. Hãy thiết kế đủ để mô hình được **diễn đạt đúng và dễ thay đổi**, không chỉ vì muốn đạt số lượng lớp tối đa.

### 11.3. Chuẩn hóa ngày, tiền tệ, định danh và văn bản

- **Ngày giờ:** xác định rõ UTC/múi giờ, định dạng, độ chính xác và xử lý thời điểm không tồn tại do đổi múi giờ.
- **Tiền:** định nghĩa đơn vị và quy tắc làm tròn, tránh đoán rằng số JSON `1.5` luôn là "1,5 đồng".
- **Định danh:** không tự bỏ các số 0 đầu nếu chúng là một phần của ID; không ép mọi ID về `number`.
- **Unicode:** cần chính sách về normalization, phân biệt chữ hoa/chữ thường và giới hạn độ dài; đừng sửa định danh tùy tiện.
- **Giá trị mặc định:** phân biệt việc trường bị thiếu với việc người dùng cố ý chọn giá trị hợp lệ như `false`.

Mọi phép chuẩn hóa nên được **định nghĩa và kiểm thử** tại giai đoạn thích hợp, thay vì xuất hiện bất chợt trong nhiều hàm khác nhau.

## 12. Schema evolution và khả năng tương thích

Một wire format thường sống lâu hơn phiên bản code đầu tiên. Ví dụ, API v1 chỉ có `customerId`, `quantity`, `unitPriceDong`, còn API v2 thêm `couponCode`.

Các lựa chọn:

| Thay đổi | Cần cân nhắc |
| --- | --- |
| Thêm trường tùy chọn | Có thể tương thích ngược nếu decoder cũ cho phép trường lạ |
| Thêm trường bắt buộc | Có thể phá vỡ client cũ; cần mặc định, version hoặc migration |
| Đổi kiểu `quantity` từ số sang chuỗi | Phá vỡ schema nếu chưa hỗ trợ có chủ đích |
| Đổi ý nghĩa `totalDong` | Thay đổi hợp đồng nghiệp vụ, cần version và kiểm thử |
| Đổi tên trường đầu ra | Có thể làm client cũ không đọc được |
| Thêm giá trị enum | Client xử lý exhaustive có thể cần cập nhật |

Một cách tổ chức:

~~~text
decodeV1 ----+
             +--> CanonicalOrder --> validate --> transform --> encodeV2
decodeV2 ----+
~~~

Tại ranh giới đầu vào, mỗi phiên bản được **nâng lên một mô hình miền chuẩn**. Nhờ vậy nghiệp vụ không phải nhân đôi theo số phiên bản giao thức. Ở ranh giới đầu ra, có thể xuất nhiều phiên bản DTO nếu chính sách tương thích yêu cầu.

**Giới hạn:** nếu hai phiên bản mang **ngữ nghĩa nghiệp vụ khác nhau thực sự**, không nên giả vờ chúng hoàn toàn giống nhau rồi ép vào một mô hình làm mất thông tin.

### 12.1. Round-trip không đồng nghĩa byte-for-byte

Đôi khi ta muốn luật:

~~~text
decode(encode(value)) == value
~~~

Nhưng luật này chỉ có nghĩa khi **kiểu của encode và decode tương thích** và `value` thuộc miền có thể biểu diễn. Trong bài này, `decodeOrder` nhận **yêu cầu** còn `encodeQuote` tạo **phản hồi**: lấy `encodeQuote` đưa thẳng vào `decodeOrder` **không phải** một vòng tròn hợp lệ.

Ngay cả với encoder/decoder cho **cùng một kiểu**, văn bản JSON trước và sau có thể khác về khoảng trắng, thứ tự trường, cách viết số hoặc chuẩn hóa. Tính chất hữu ích thường là **tương đương về ngữ nghĩa**, không phải từng byte giống nhau.

## 13. Xử lý luồng lớn và dữ liệu từng phần

Với file JSON rất lớn hoặc luồng sự kiện không kết thúc, việc giải mã toàn bộ thành một mảng trong RAM có thể tốn bộ nhớ. Ta có thể dùng parser và iterator/stream để xử lý từng bản ghi:

~~~text
đọc một bản ghi
    -> decode
    -> validate
    -> transform
    -> encode
    -> ghi kết quả
    -> đọc bản ghi tiếp theo
~~~

Đây là cách kết hợp ý tưởng **lazy evaluation / streaming** với pipeline chức năng. Nhưng cần phân biệt:

1. **Đơn vị nguyên tử:** mỗi bản ghi có thể được xử lý độc lập hay cần xác thực điều kiện toàn tệp?
2. **Chính sách lỗi:** gặp một bản ghi sai thì dừng toàn tệp, bỏ qua có ghi nhận, hay trả danh sách lỗi?
3. **Thứ tự:** các phép transform có thể chạy song song không? Đầu ra có bắt buộc giữ thứ tự bản ghi?
4. **Bộ nhớ:** producer và consumer có được điều tiết bằng backpressure không?
5. **Đồng nhất dữ liệu:** nếu một lỗi ở cuối file xảy ra sau khi đã ghi nhiều kết quả, có cần transaction hoặc cơ chế bù trừ?

Một chuỗi xử lý có hàm **thuần** dễ song song hóa hơn ở cấp phép tính, nhưng **không tự bảo đảm** thứ tự hiệu ứng ghi, tính chính xác của phép gộp số dấu phẩy động hoặc khả năng rollback. Những việc đó là trách nhiệm của chiến lược thực thi.

### 13.1. Cẩn thận với các phép tổng hợp toàn cục

Giả sử chỉ muốn tính tổng số tiền của các bản ghi hợp lệ. Có thể dùng `fold` hoặc bộ tích lũy có giới hạn, không cần giữ toàn bộ kết quả nếu không có yêu cầu truy xuất lại.

Tuy nhiên, nếu dữ liệu yêu cầu kiểm tra **không có ID trùng trong toàn file**, một bước validate từng bản ghi là chưa đủ; cần **trạng thái theo dõi** các ID đã gặp, hoặc một cơ chế lưu trữ/index phù hợp. Chuyển trạng thái đó thành hàm thuần `S -> Input -> Result<(Output,S), Error>` vẫn hữu ích, nhưng chi phí bộ nhớ và tính đồng thời vẫn phải được quản lý.

## 14. Bảo mật ở ranh giới dữ liệu

Tách decode/validate/encode cũng giúp đặt các yêu cầu bảo mật vào đúng nơi.

**Trước hoặc trong decode:**

- Giới hạn kích thước request/độ sâu cấu trúc; tránh payload cực lớn làm cạn bộ nhớ hoặc CPU.
- Kiểm tra content type, bộ mã, nén và quy tắc parse theo hợp đồng.
- Không giả định dữ liệu từ mạng hoặc file đã có kiểu chỉ vì client khai báo TypeScript.
- Không trải object chưa đáng tin cậy sang thực thể miền hoặc object quyền hạn.

**Trong validate và transform:**

- Kiểm tra các ràng buộc nghiệp vụ và quyền thao tác theo snapshot/identity đã xác thực.
- Không dùng kết quả decode để trực tiếp điều khiển câu truy vấn SQL hoặc đường dẫn tệp mà không có cơ chế ràng buộc và kiểm tra phù hợp.
- Không tin tổng tiền do client gửi nếu tổng tiền phải được tính lại theo dữ liệu tin cậy của server.

**Trong encode:**

- Chỉ xuất các trường được công khai; không đưa token, stack trace, SQL, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào DTO.
- Quy định rõ escaping/serialization và content type.
- Ánh xạ lỗi nội bộ sang phản hồi an toàn, không tiết lộ thông tin có thể bị lạm dụng.

**Tách giai đoạn không tự bảo vệ được khỏi tấn công**: nó tạo ra những điểm rõ ràng để áp dụng đúng biện pháp, giới hạn quyền và viết kiểm thử an toàn.

## 15. Kiểm thử riêng từng bước và kiểm thử toàn pipeline

Một lợi ích lớn của hàm thuần là kiểm thử các trường hợp nhanh, quyết định, không cần thiết lập database.

| Bước | Trường hợp cần kiểm thử | Điều cần khẳng định |
| --- | --- | --- |
| Decode | JSON sai cú pháp | Trả `DecodeIssue` kiểu syntax |
| Decode | Object sai shape, thiếu trường, trường sai kiểu | Trả `DecodeIssue` kiểu shape, không tạo `WireInput` giả |
| Validate | Quantity 0, số thập phân, vượt giới hạn | Trả lỗi quantity |
| Validate | ID sai, giá quá lớn, currency không hỗ trợ | Giữ lỗi theo trường; có thể tích lũy nhiều lỗi |
| Transform | Đầu vào đã hợp lệ | Tổng được tính đúng, không sửa giá trị đầu vào |
| Encode | `bigint` hợp lệ | JSON chứa tổng tiền **dạng chuỗi**, không ném lỗi |
| Pipeline | JSON hợp lệ và dữ liệu đạt mọi luật | Kết quả thành công với schema mong đợi |
| Pipeline | Sai decode/validate | Không chạy những bước phía sau khi chưa đủ tiền điều kiện |

### 15.1. Ví dụ kiểm thử TypeScript

Các ví dụ sau sử dụng những hàm **đã định nghĩa trong khối mã độc lập ở mục 6**:

~~~typescript
import assert from "node:assert/strict";

const malformed = processQuote("{");
assert.equal(malformed.ok, false);
if (!malformed.ok) {
  assert.equal(malformed.error.stage, "decode");
}

const invalid = processQuote(JSON.stringify({
  customerId: "bad",
  quantity: -2,
  unitPriceDong: "0",
  currency: "USD"
}));
assert.equal(invalid.ok, false);
if (!invalid.ok && invalid.error.stage === "validate") {
  assert.equal(invalid.error.issues.length, 4);
}

const valid = processQuote(JSON.stringify({
  customerId: "C-41",
  quantity: 2,
  unitPriceDong: "125000",
  currency: "VND"
}));
assert.equal(valid.ok, true);
if (valid.ok) {
  assert.deepEqual(JSON.parse(valid.value), {
    customerId: "C-41",
    quantity: 2,
    totalDong: "250000",
    currency: "VND"
  });
}
~~~

Nếu dùng Node.js với ESM và TypeScript, cú pháp import/khởi chạy test cần phù hợp cấu hình dự án. Đoạn kiểm thử minh họa **tiêu chí quan sát** của pipeline; không thay thế các bài kiểm thử tích hợp HTTP/database.

### 15.2. Thuộc tính nên kiểm tra

- Với mọi `ValidOrder` thuộc miền hợp lệ: `quote.totalDong === BigInt(quantity) * unitPriceDong`.
- Cùng `ValidOrder` đầu vào thì `calculateQuote` cho kết quả giống nhau.
- Đầu vào `ValidOrder` không bị sửa sau phép tính.
- Các giá trị JSON đầu ra không tiết lộ trường nội bộ ngoài schema cho phép.
- Nếu decode/validate thất bại, pipeline **không tạo kết quả nghiệp vụ thành công**.
- Giá trị tiền lớn không bị mất độ chính xác do chuyển qua `number`.

Với property-based testing, phải tạo dữ liệu trong **miền đầu vào hợp lệ** hoặc tạo dữ liệu sai có chủ đích để kiểm tra lỗi. Không dùng các bất biến chỉ đúng cho `ValidOrder` để kết luận mọi JSON tùy ý đều hợp lệ.

## 16. Những ngộ nhận hay gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “`JSON.parse` đã có nghĩa dữ liệu hợp lệ.” | Nó chủ yếu kiểm tra cú pháp JSON, không bảo đảm kiểu/luật miền. |
| “Ép `as Order` là đã validate.” | Type assertion không kiểm tra giá trị runtime. |
| “Decode và validate chỉ khác tên.” | Decode xác nhận biểu diễn/hình dạng; validate áp dụng bất biến miền, dù thư viện có thể gộp triển khai. |
| “`quantity` là `number` thì chắc chắn hợp lệ.” | Có thể là số âm, phân số, vô cực hoặc vượt phạm vi an toàn. |
| “Kết quả tính tiền là `number` luôn đủ chính xác.” | Binary64 có giới hạn; tiền rời rạc có thể cần số nguyên chính xác và chính sách làm tròn. |
| “Encode chỉ cần stringify nguyên object miền.” | Cần chọn DTO, chuyển các kiểu không có trong JSON và kiểm soát dữ liệu công khai. |
| “Mọi exception đều là validation error.” | Lỗi I/O, bug và lỗi serialize ngoài hợp đồng cần chính sách riêng. |
| “Dùng `Either` là tự động gom mọi lỗi.” | `Either` với bind thường fail-fast; tích lũy lỗi độc lập cần cấu trúc phù hợp. |
| “`decode(encode(x))` luôn trả x byte-for-byte.” | Chỉ có ý nghĩa với cặp schema tương thích; thường xét tương đương ngữ nghĩa, không từng byte. |
| “Hàm thuần thì không cần lo transaction.” | Logic thuần không thay thế nguyên tử lưu trữ và kiểm soát đồng thời. |
| “Chia thành bốn hàm sẽ tự động an toàn.” | Vẫn cần kiểm soát kích thước, quyền truy cập, dữ liệu nhạy cảm và lỗi runtime. |
| “Mọi trường không biết phải bỏ qua.” | Cho phép hay từ chối trường lạ là chính sách schema và tương thích, không phải chân lý chung. |

## 17. Bài tập thực hành có lời giải

### Bài 1 — Phân loại lỗi đúng giai đoạn

Cho ba payload:

~~~text
A. '{"quantity":'
B. '{"quantity":"hai"}'
C. '{"quantity":-5}'
~~~

Giả sử trường `quantity` cần là số nguyên dương và các trường còn lại đã hợp lệ. Hãy phân loại.

**Lời giải:** A là **lỗi cú pháp trong decode**. B là **lỗi hình dạng/kiểu trong decode** nếu schema đòi `number`. C có `number` đúng kiểu nhưng vi phạm miền số nguyên dương, nên là **lỗi validate**.

### Bài 2 — Vì sao `as` không đủ?

~~~typescript
type Request = { quantity: number };
const request = JSON.parse('{"quantity":"2"}') as Request;
~~~

Lời giải: TypeScript chỉ kiểm tra kiểu tĩnh, không chứng minh `request.quantity` là số thật ở runtime. Cần giải mã `unknown`, kiểm tra kiểu rồi mới tạo `Request`.

### Bài 3 — Tách bốn hàm từ hàm làm mọi việc

Giả sử hàm `handleOrder(rawJson)` hiện tại parse JSON, kiểm tra `quantity > 0`, tính tổng tiền và gửi email trong cùng hàm. Hãy đề xuất thiết kế.

**Gợi ý:**

~~~text
decodeOrder(raw)       -> Result<WireInput, DecodeIssue>
validateOrder(wire)    -> Result<ValidOrder, ValidationIssue[]>
calculateQuote(order)  -> Quote
encodeQuote(quote)     -> JSON string
sendEmail(quote)       -> Effect   (đặt tại lớp biên)
~~~

`sendEmail` **không thuộc transform thuần**. Nếu nghiệp vụ đòi chỉ gửi sau khi đã lưu thành công, cần đặt nó ở đúng giai đoạn sau commit hoặc dùng cơ chế phát sự kiện có đảm bảo phù hợp.

### Bài 4 — Số tiền lớn trong JSON

Một đơn hàng có `quantity = 2`, `unitPriceDong = "125000"`. Vì sao đầu ra có thể chọn `"totalDong":"250000"` thay vì `"totalDong":250000`?

**Lời giải:** ở số nhỏ, JSON number vẫn biểu diễn được, nhưng hợp đồng chuỗi cho **số nguyên tiền tệ** giúp giữ chính xác cả khi giá trị vượt phạm vi số nguyên an toàn của JavaScript. Hai bên phải thống nhất schema và không dùng `Number(...)` để xử lý những giá trị quá lớn.

### Bài 5 — Có nên gộp lỗi kiểm tra?

Khách hàng gửi `customerId` sai, `quantity = -3` và `currency = "USD"` trong API chỉ hỗ trợ VND. Vì sao đưa nhiều lỗi về cùng lúc có thể tốt hơn?

**Lời giải:** ba điều kiện độc lập có thể được đánh giá rồi **tích lũy thông báo** để người dùng sửa trong một lượt. Kiểu `ValidationIssue[]` cho phép điều này. Nếu điều kiện phụ thuộc nhau hoặc chứa I/O, cần bảo đảm thứ tự và không chạy hành động không hợp lệ chỉ để gom lỗi.

### Bài 6 — Phát hiện rủi ro khi spread dữ liệu

~~~typescript
const domain = {
  ...JSON.parse(rawJson),
  status: "quoted"
};
~~~

**Lời giải:** dữ liệu từ bên ngoài chưa có schema rõ có thể đưa những trường không mong muốn vào domain model, gây **mass assignment** hoặc làm nhiễu logic. Hãy parse vào `unknown`, decode/validate, rồi tạo domain object bằng danh sách trường cho phép.

### Bài 7 — Kiểm thử phép biến đổi

Cho `ValidOrder` với `quantity = 3` và `unitPriceDong = 7000n`. `calculateQuote` phải trả `totalDong` là bao nhiêu, và biến đầu vào có được sửa không?

**Đáp án:** `totalDong = 21000n`. Hàm thuần không sửa `ValidOrder`; nó trả object `Quote` mới có giá trị được suy ra.

### Bài 8 — Thay đổi schema theo phiên bản

API v2 thêm `couponCode`, còn v1 chưa có. Nên làm gì để không rải điều kiện `"nếu v2"` khắp hàm tính giá?

**Gợi ý:** viết `decodeV1` và `decodeV2` chuyển về mô hình đầu vào chuẩn có **ý nghĩa được thống nhất**, rồi dùng một bộ validate/transform. Nếu coupon làm thay đổi quy tắc nghiệp vụ đáng kể, cần cập nhật mô hình miền và version hóa có chủ đích, không cố gắng che giấu sự thay đổi.

## 18. Checklist trước khi triển khai pipeline

1. **Đã xác định boundary chưa?** Đầu vào là bytes/text/unknown hay đã là một giá trị có kiểu?
2. **Decode đảm bảo những gì?** Cú pháp, hình dạng, kiểu trường, trường dư, giới hạn kích thước?
3. **Validate kiểm tra quy tắc nào?** Đâu là luật miền, đâu là coercion hoặc chuẩn hóa được cho phép?
4. **Có kiểu trung gian rõ không?** `WireInput`, `ValidOrder`, `Quote`, `QuoteDto` khác nhau ở đâu?
5. **Các lỗi đã được phân loại đúng giai đoạn chưa?** Có đang biến lỗi database thành lỗi đầu vào?
6. **Transform có thuần không?** Có đọc thời gian, gửi HTTP, sửa biến toàn cục hoặc gọi kho dữ liệu ẩn không?
7. **Dữ liệu bất biến có thật không?** Có vô tình sửa object/mảng con được chia sẻ không?
8. **Encode có công bố đúng trường và định dạng không?** Đã xử lý `bigint`, ngày, enum, dữ liệu nhạy cảm và schema phiên bản?
9. **Có đủ kiểm thử chức năng và an toàn chưa?** Bao gồm lỗi cú pháp, shape, miền, kích thước lớn và đường thành công.
10. **Lớp biên có xử lý I/O đúng không?** Timeout, hủy, log, transaction, retry, bảo vệ dữ liệu và kiểm soát đồng thời.
11. **Các phép hợp thành có hợp đồng rõ không?** Dùng `map` cho hàm thuần, `bind` cho bước có thể lỗi, Applicative khi cần gom lỗi độc lập.
12. **Đánh đổi có tương xứng không?** Tránh cả hai cực đoan: một hàm khổng lồ giấu mọi hiệu ứng và quá nhiều lớp trung gian không tạo ý nghĩa.

**Tách giải mã, kiểm tra hợp lệ, biến đổi và mã hóa** giúp chương trình giữ một luồng dữ liệu dễ hiểu: **dữ liệu chưa đáng tin cậy được chuyển thành giá trị đã kiểm tra, giá trị miền được xử lý bằng hàm thuần, rồi kết quả được chuyển lại thành giao thức công khai**. Các kiểu trung gian, `Result`/`Either`, bất biến dữ liệu và các phép hợp thành FP làm rõ điều gì có thể xảy ra ở mỗi bước; phần hiệu ứng được đặt tại ranh giới để kiểm soát sự cố, giao dịch và các yêu cầu vận hành. Đây là một kỹ thuật thiết kế thực tế, không chỉ là cách chia nhỏ hàm cho đẹp mã.
