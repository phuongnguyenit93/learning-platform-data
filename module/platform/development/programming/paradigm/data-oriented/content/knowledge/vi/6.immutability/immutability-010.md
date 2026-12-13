# Kết hợp bất biến ở biên với vùng dữ liệu khả biến có quyền sở hữu rõ

> **Chương:** Bất biến  
> **Module:** DATA_ORIENTED_PROGRAMMING

Trong **Data-Oriented Programming (DOP)**, dữ liệu nên có hợp đồng dễ hiểu, các phép biến đổi nên được biểu diễn tường minh và trạng thái có thể thay đổi cần nằm trong phạm vi kiểm soát. Nhưng nếu một tác vụ phải cập nhật hàng triệu phần tử, tạo một bản sao đầy đủ sau mỗi thay đổi nhỏ có thể gây cấp phát bộ nhớ lớn và làm giảm hiệu năng.

Cách giải quyết thực dụng là **giữ dữ liệu bất biến tại những ranh giới chia sẻ** và **cho phép biến đổi tại chỗ trong vùng dữ liệu chỉ có một chủ sở hữu rõ ràng**. Khi đó, các thành phần bên ngoài nhìn thấy những giá trị ổn định; bên trong mỗi phép tính, chương trình vẫn tận dụng mảng liên tiếp, vòng lặp theo lô và các kỹ thuật tối ưu bộ nhớ.

Bài học giải thích khi nào cần bất biến, ai có quyền ghi vào dữ liệu, cách chuyển quyền sở hữu, cách công bố kết quả an toàn và cách kết hợp thiết kế dễ suy luận với hiệu năng của Data-Oriented Design (DOD). Khái niệm này không đòi hỏi cấm toàn bộ thao tác gán biến hay thay đổi nội dung bộ nhớ.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **bất biến của hợp đồng** với khả năng thay đổi vật lý của một vùng nhớ.
2. Xác định “biên” giữa API, module, tác vụ, luồng, tiến trình và kho lưu trữ; chọn nơi cần snapshot ổn định.
3. Nhận diện lỗi **aliasing**: nhiều tham chiếu cùng có quyền sửa một dữ liệu.
4. Thiết kế quy trình **kiểm tra đầu vào → nhận quyền sở hữu dữ liệu làm việc → cập nhật cục bộ → kiểm tra kết quả → công bố snapshot mới**.
5. Viết một phép cập nhật nhiều bản ghi có giao diện bất biến, nhưng sử dụng `Map` hoặc `TypedArray` có thể thay đổi bên trong.
6. Phân biệt bất biến với an toàn đồng thời, tính nguyên tử của giao dịch và kiểm soát tranh chấp cập nhật.
7. Giải thích các đánh đổi về sao chép, chia sẻ cấu trúc (*structural sharing*), cache, SoA, ECS, xử lý theo lô và SIMD.

## 2. Một bài toán minh họa: cập nhật tồn kho theo lô

Giả sử một dịch vụ lưu snapshot tồn kho:

```json
{
  "version": 7,
  "rows": [
    { "sku": "BOOK-1", "available": 10 },
    { "sku": "PEN-2", "available": 4 }
  ]
}
```

Một lệnh nghiệp vụ yêu cầu xuất ba quyển sách và nhập thêm hai chiếc bút. Kết quả dự kiến là:

```json
{
  "version": 8,
  "rows": [
    { "sku": "BOOK-1", "available": 7 },
    { "sku": "PEN-2", "available": 6 }
  ]
}
```

Hệ thống muốn đồng thời thỏa các nhu cầu:

- Người đọc snapshot phiên bản 7 **không bất ngờ thấy số lượng biến đổi** trong lúc chạy báo cáo.
- Nếu lệnh thứ hai trong một batch thất bại, không để lại **một nửa batch đã cập nhật** trong đối tượng chia sẻ.
- Phần thực thi batch có thể dùng bảng ánh xạ hoặc mảng số để cập nhật hiệu quả, không tạo snapshot sau từng dòng.
- Khi kết quả được công bố, thành phần nhận không thể tùy tiện sửa dữ liệu mà làm thay đổi những nơi khác.
- Nếu có hai yêu cầu cập nhật đồng thời trên cùng bản ghi trong database, cần phát hiện xung đột phiên bản.

Mấu chốt là phân biệt **trạng thái đã công bố** với **vùng làm việc chưa công bố**.

```mermaid
flowchart LR
    A["Snapshot V7 (đọc, chia sẻ)"] --> B["Tạo vùng làm việc riêng"]
    B --> C["Cập nhật tại chỗ trong vùng làm việc"]
    C --> D{"Mọi bất biến đạt?"}
    D -->|Không| E["Bỏ vùng làm việc; báo lỗi"]
    D -->|Có| F["Đóng gói snapshot V8"]
    F --> G["Ghi có kiểm tra version / công bố"]
    G --> H["Snapshot V8 (đọc, chia sẻ)"]
```

Sơ đồ này đặt *mutation* vào bước giữa, nơi dữ liệu thuộc quyền sở hữu của đúng một tác vụ. Các bước đầu và cuối trao đổi dữ liệu qua hợp đồng ổn định.

## 3. Bất biến ở biên có nghĩa chính xác là gì?

**Biên (boundary)** là nơi một thành phần giao dữ liệu cho thành phần khác. Một số biên điển hình:

| Biên | Ví dụ | Lý do cần hợp đồng ổn định |
| --- | --- | --- |
| Hàm / module | Hàm tính giá trả một `PriceQuote` | Nơi gọi không được sửa kết quả khiến module khác quan sát thay đổi ngoài ý muốn. |
| HTTP / RPC | Server trả JSON đơn hàng | Client và server không cùng tham chiếu object trong bộ nhớ; cần cấu trúc và ngữ nghĩa ổn định. |
| Hàng đợi sự kiện | `OrderPaid` được phát tới nhiều consumer | Sự kiện đã công bố nên diễn tả một sự thật đã xảy ra và có phiên bản hợp đồng. |
| Giữa các tác vụ | Một worker giao kết quả tính toán cho worker khác | Cần tránh hai tác vụ cùng sở hữu quyền ghi không được đồng bộ. |
| Cache / snapshot | Nhiều yêu cầu dùng bản cấu hình hiện tại | Người đọc phải thấy một bản nhất quán trong suốt phần xử lý dựa trên snapshot đó. |
| Kho dữ liệu | Một transaction tạo phiên bản mới | Cần đảm bảo đúng đắn khi có lỗi hoặc cập nhật đồng thời. |

“Bất biến” ở biên có thể được thực thi theo nhiều cách:

1. **Sao chép dữ liệu khi nhận hoặc khi trả:** mỗi bên có vùng nhớ riêng, không sửa được dữ liệu của bên kia qua cùng tham chiếu.
2. **Đóng băng cấu trúc được chia sẻ:** các thao tác ghi trực tiếp bị ngăn tại runtime, với điều kiện lớp đóng băng bao phủ các giá trị cần bảo vệ.
3. **Chỉ cấp giao diện đọc:** kiểu dữ liệu hoặc ngôn ngữ ngăn nơi nhận lấy quyền ghi; cần chú ý bảo đảm runtime nếu có khả năng vượt kiểu.
4. **Chuyển quyền sở hữu thay vì sao chép:** bên gửi bàn giao dữ liệu và **không tiếp tục truy cập vùng đã chuyển**.
5. **Chia sẻ snapshot bất biến theo phiên bản:** nhiều bên giữ cùng phần không thay đổi, nhưng mỗi lần sửa tạo phiên bản mới.

Mục tiêu là **không có đường sửa ngầm phá vỡ hợp đồng mà những người đọc đang dựa vào**. Không nên đồng nhất mục tiêu này với việc tất cả byte trong bộ nhớ máy tính đều không bao giờ thay đổi.

## 4. Vì sao tham chiếu dùng chung có thể gây lỗi?

### 4.1. Một object, nhiều người giữ tham chiếu

```typescript
type Item = {
  sku: string;
  available: number;
};

const rows: Item[] = [{ sku: "BOOK-1", available: 10 }];
const forReport = rows;
const forCheckout = rows;

forCheckout[0].available -= 3;

console.log(forReport[0].available); // 7
```

Cả `forReport` và `forCheckout` đều trỏ tới cùng một mảng và object bên trong. Báo cáo có thể nhận số lượng 7 dù trước đó nó nghĩ rằng mình đang làm việc với snapshot ban đầu là 10.

Đây là **aliasing**: nhiều tên hoặc nhiều đường truy cập cùng tham chiếu đến dữ liệu. Aliasing bản thân không sai; rủi ro xuất hiện khi **nhiều alias được phép ghi hoặc một alias ghi trong khi alias khác tin rằng dữ liệu ổn định**.

### 4.2. Sao chép nông vẫn giữ alias ở tầng bên trong

```typescript
const original = {
  version: 7,
  rows: [{ sku: "BOOK-1", available: 10 }],
};

const copy = { ...original };

console.log(copy === original);            // false
console.log(copy.rows === original.rows);  // true

copy.rows[0].available = 7;
console.log(original.rows[0].available);   // 7
```

Dấu trải object tạo object lớp ngoài mới, nhưng không sao chép sâu mảng `rows` hay các object con. Vì thế **“đã dùng spread” không chứng minh dữ liệu được cách ly**.

### 4.3. `const`, `readonly` và `Object.freeze` khác nhau

```typescript
const settings = { retryCount: 3 };
settings.retryCount = 4; // hợp lệ: const giữ binding, không đóng băng object

type Config = Readonly<{
  version: number;
  limits: { maxItems: number };
}>;

const config: Config = {
  version: 1,
  limits: { maxItems: 100 },
};

// config.version = 2;    // bị TypeScript chặn
config.limits.maxItems = 200; // vẫn hợp lệ: Readonly nông
```

- **`const`** không cho gán lại biến, nhưng object vẫn có thể thay đổi.
- **`Readonly<T>`** kiểm tra một số phép gán tại *compile time*, thường chỉ ở lớp thuộc tính trực tiếp; nó không tạo bảo đảm runtime.
- **`Object.freeze(obj)`** ngăn thay đổi các thuộc tính trực tiếp ở runtime; object lồng nhau vẫn có thể sửa nếu chưa được bảo vệ riêng.
- **Snapshot bất biến về ngữ nghĩa** là cam kết của cả thiết kế: mọi đường ghi vào dữ liệu cần được loại bỏ hoặc kiểm soát, kể cả alias mà nơi khác vẫn giữ.

Một trường hợp dễ bỏ qua: `Object.freeze` thường không thể đóng băng trực tiếp một `TypedArray` chứa phần tử, vì môi trường JavaScript sẽ ném `TypeError` đối với typed array view có phần tử. Do đó không nên dùng `Object.freeze` như biện pháp mặc định để làm bất biến mọi bộ đệm số.

## 5. Quyền sở hữu rõ ràng: ai được sửa và sửa đến khi nào?

**Quyền sở hữu (ownership)** là hợp đồng chỉ ra thành phần nào được phép quản lý vòng đời và sửa một vùng dữ liệu. Trong JavaScript/TypeScript, nhiều quy tắc ownership phải do kiến trúc và API tự quy ước. Trong những ngôn ngữ như Rust, một số quy tắc aliasing và mượn quyền ghi được kiểm tra bởi compiler.

Có thể bắt đầu bằng ba trạng thái:

| Trạng thái dữ liệu | Ai được đọc? | Ai được ghi? | Ví dụ |
| --- | --- | --- | --- |
| **Snapshot đã công bố** | Nhiều bên được phép | Không bên nào qua cùng snapshot | Cấu hình đã chuẩn hóa cho một request |
| **Vùng làm việc riêng** | Chủ sở hữu, hoặc người được mượn đọc dưới kiểm soát | Một chủ sở hữu tại một thời điểm | `Map` tồn kho đang tính batch |
| **Dữ liệu chuyển giao** | Bên nhận sau khi chuyển | Bên nhận theo hợp đồng mới | `ArrayBuffer` được transfer sang worker |

Khi quyết định thiết kế, hãy trả lời:

1. Vùng dữ liệu này **được tạo ở đâu**?
2. Có **ai khác đang giữ tham chiếu** tới nó không?
3. Có thể **sửa trực tiếp** không? Nếu có, thành phần nào được quyền thực hiện?
4. Sau khi công bố/chuyển giao, bên tạo còn quyền sửa không?
5. Bằng cách nào phát hiện hoặc ngăn hành vi sử dụng sai sau chuyển giao?
6. Khi thất bại giữa chừng, vùng dữ liệu có thể **bị bỏ đi** mà không tác động trạng thái đã công bố không?

Một thiết kế tốt không cần mọi biến là `const`; nó cần quyền ghi không mơ hồ.

### 5.1. Đọc chung có thể an toàn, ghi chung cần cơ chế

Nhiều tác vụ đọc cùng một snapshot thực sự bất biến thường không cần khóa chỉ để bảo vệ dữ liệu đọc. Nếu một bên có thể sửa bên dưới snapshot đó, các bên đọc phải đồng bộ hoặc được cách ly thích hợp.

Không nên suy luận “object trông như bất biến” là đủ an toàn khi dữ liệu chứa mảng, vùng đệm hoặc tham chiếu đến nguồn dữ liệu có thể thay đổi.

### 5.2. Mutation cục bộ không làm giao diện trở thành bất ổn

```typescript
function sumPositive(values: readonly number[]): number {
  let sum = 0; // biến cục bộ có thể thay đổi
  for (const value of values) {
    if (value > 0) sum += value;
  }
  return sum;
}
```

Hàm có biến `sum` được cập nhật trong vòng lặp, nhưng **không sửa dữ liệu đầu vào và không có tác dụng phụ ra ngoài**. Với cùng đầu vào và số học hợp lệ, nó có thể là một phép tính thuần theo nghĩa quan sát được từ người gọi.

Tính thuần của **giao diện hàm** không nhất thiết đòi hỏi từng ô nhớ trung gian phải bất biến.

## 6. Mẫu thiết kế chính: copy-in, mutate privately, publish-out

Quy trình có thể diễn đạt thành năm bước:

1. **Validate:** kiểm tra dạng, ý nghĩa và bất biến của dữ liệu đầu vào tại biên.
2. **Acquire ownership:** tạo vùng làm việc riêng hoặc nhận độc quyền một vùng dữ liệu có hợp đồng bàn giao.
3. **Mutate locally:** sử dụng phép gán, vòng lặp, mảng hoặc Map trong phạm vi sở hữu đó.
4. **Verify:** kiểm tra kết quả sau biến đổi; nếu có lỗi, bỏ toàn bộ vùng làm việc.
5. **Publish:** tạo snapshot hoặc chuyển quyền sở hữu cho thành phần khác; sau đó không ghi lại qua alias cũ.

```mermaid
flowchart TD
    A["Dữ liệu từ biên"] --> B["Parse + validate + normalize"]
    B --> C["Snapshot đầu vào hợp lệ"]
    C --> D["Tạo vùng làm việc do một tác vụ sở hữu"]
    D --> E["Mutation cục bộ / batch"]
    E --> F{"Bất biến dữ liệu còn đúng?"}
    F -->|Không| G["Hủy draft; giữ snapshot đầu vào"]
    F -->|Có| H["Đóng gói snapshot kết quả"]
    H --> I["Giao kết quả cho nơi gọi"]
    I --> J["Ghi có kiểm tra version nếu có lưu trữ"]
```

Nếu ứng dụng chạy theo luồng giao dịch, bước công bố trong bộ nhớ và **ghi được chấp nhận trong database** là hai chuyện khác nhau. Một snapshot mới được tính đúng chưa chứng minh transaction bên ngoài đã commit.

## 7. Ví dụ TypeScript hoàn chỉnh: thay đổi tồn kho có vùng làm việc riêng

Các kiểu và hàm sau biểu diễn một **lõi tính toán không I/O**. Hệ thống thật vẫn cần xác thực JSON đầu vào tại runtime trước khi chuyển dữ liệu thành các kiểu này.

### 7.1. Định nghĩa snapshot, lệnh và kết quả

```typescript
type StockRow = Readonly<{
  sku: string;
  available: number;
}>;

type StockSnapshot = Readonly<{
  version: number;
  rows: readonly StockRow[];
}>;

type StockDelta = Readonly<{
  sku: string;
  change: number; // âm: xuất; dương: nhập
}>;

type UpdateError =
  | "invalid_snapshot"
  | "invalid_command"
  | "unknown_sku"
  | "insufficient_stock"
  | "overflow";

type UpdateResult =
  | Readonly<{
      ok: true;
      next: StockSnapshot;
    }>
  | Readonly<{
      ok: false;
      reason: UpdateError;
      sku?: string;
    }>;
```

Trong ví dụ, tồn kho là **số nguyên an toàn không âm**. Mỗi SKU phải là một chuỗi có ý nghĩa và là duy nhất trong snapshot. Lệnh `change` phải là số nguyên an toàn khác 0.

### 7.2. Hàm tính batch: bên trong có thể thay đổi

```typescript
function applyStockDeltas(
  snapshot: StockSnapshot,
  commands: readonly StockDelta[]
): UpdateResult {
  if (
    !Number.isSafeInteger(snapshot.version) ||
    snapshot.version < 0 ||
    snapshot.version === Number.MAX_SAFE_INTEGER
  ) {
    return { ok: false, reason: "invalid_snapshot" };
  }

  // work chỉ tồn tại trong lần gọi này; không xuất ra ngoài.
  const work = new Map<string, number>();

  for (const row of snapshot.rows) {
    if (
      typeof row.sku !== "string" ||
      row.sku.trim() === "" ||
      row.sku !== row.sku.trim() ||
      !Number.isSafeInteger(row.available) ||
      row.available < 0 ||
      work.has(row.sku)
    ) {
      return {
        ok: false,
        reason: "invalid_snapshot",
        sku: row.sku,
      };
    }
    work.set(row.sku, row.available);
  }

  for (const command of commands) {
    if (
      typeof command.sku !== "string" ||
      command.sku.trim() === "" ||
      command.sku !== command.sku.trim() ||
      !Number.isSafeInteger(command.change) ||
      command.change === 0
    ) {
      return {
        ok: false,
        reason: "invalid_command",
        sku: command.sku,
      };
    }

    const before = work.get(command.sku);
    if (before === undefined) {
      return {
        ok: false,
        reason: "unknown_sku",
        sku: command.sku,
      };
    }

    const after = before + command.change;

    if (!Number.isSafeInteger(after)) {
      return {
        ok: false,
        reason: "overflow",
        sku: command.sku,
      };
    }

    if (after < 0) {
      return {
        ok: false,
        reason: "insufficient_stock",
        sku: command.sku,
      };
    }

    // Mutation được kiểm soát trên work, không động tới snapshot.
    work.set(command.sku, after);
  }

  // Chỉ công bố khi toàn bộ batch hợp lệ.
  const rows: readonly StockRow[] = Object.freeze(
    Array.from(work, ([sku, available]) =>
      Object.freeze({ sku, available })
    )
  );

  const next: StockSnapshot = Object.freeze({
    version: snapshot.version + 1,
    rows,
  });

  return { ok: true, next };
}
```

Vùng `work` là một `Map` có thể thay đổi, nhưng **không được truyền ra ngoài**. Mọi lỗi đều trả về **trước khi tạo snapshot kết quả**. Snapshot đầu vào không bị sửa. Khi hoàn tất, hàm tạo một snapshot mới và dùng `Object.freeze` để bảo vệ object lớp ngoài, mảng và từng hàng. Cách đóng băng này đủ cho cấu trúc ví dụ vì mỗi `StockRow` chỉ chứa chuỗi và số, không có object con phải tiếp tục bảo vệ.

Hàm này cung cấp tính **all-or-nothing của phép tính trong bộ nhớ**: nếu một lệnh thất bại, caller không nhận một trạng thái đã cập nhật một phần. Nó **không** tự bảo đảm tính nguyên tử đối với cơ sở dữ liệu hoặc các hiệu ứng khác.

**Giả định của hàm:** đối số là các object có hình dạng phù hợp do ranh giới đã validate. Các kiểm tra trong hàm chủ yếu bảo vệ bất biến số học và định danh miền nghiệp vụ; không thay thế parser cho dữ liệu `unknown`, giới hạn số dòng đầu vào, hay kiểm tra cấu trúc JSON lồng nhau. Ứng dụng có thể cần đặt giới hạn kích thước batch để tránh tiêu thụ quá nhiều bộ nhớ.

### 7.3. Kiểm thử kết quả và tính cách ly

```typescript
import { strict as assert } from "node:assert";

const original: StockSnapshot = {
  version: 7,
  rows: [
    { sku: "BOOK-1", available: 10 },
    { sku: "PEN-2", available: 4 },
  ],
};

const success = applyStockDeltas(original, [
  { sku: "BOOK-1", change: -3 },
  { sku: "PEN-2", change: 2 },
]);

assert.equal(success.ok, true);
if (success.ok) {
  assert.equal(success.next.version, 8);
  assert.deepEqual(success.next.rows, [
    { sku: "BOOK-1", available: 7 },
    { sku: "PEN-2", available: 6 },
  ]);
}

assert.equal(original.version, 7);
assert.equal(original.rows[0].available, 10);

const rejected = applyStockDeltas(original, [
  { sku: "BOOK-1", change: -3 },
  { sku: "PEN-2", change: -10 }, // quá số tồn
]);

assert.deepEqual(rejected, {
  ok: false,
  reason: "insufficient_stock",
  sku: "PEN-2",
});

assert.equal(original.rows[0].available, 10);
assert.equal(original.rows[1].available, 4);
```

Phép kiểm thử cuối chứng minh thất bại ở lệnh thứ hai **không làm thay đổi** object nguồn dù lệnh thứ nhất đã sửa `work` trong phạm vi hàm.

### 7.4. Quy tắc để triển khai không phá hợp đồng

- Không trả trực tiếp `work` hoặc các đối tượng con do các thành phần khác còn có thể ghi vào.
- Không cho callback được gọi giữa chừng nhận tham chiếu mutable rồi lưu lại để thay đổi sau.
- Không trộn gọi API hay ghi database vào giữa vòng lặp tính toán nếu yêu cầu atomicity.
- Tránh dùng trạng thái toàn cục để tái sử dụng `work` nếu nhiều yêu cầu có thể chạy đồng thời.
- Xác định rõ đầu vào có được bên gọi sửa trong khi xử lý hay không. Trong môi trường có bộ nhớ dùng chung đa luồng, cần cách ly hoặc đồng bộ trước khi nhận dữ liệu vào vùng làm việc.

Cách tách này cũng dễ kiểm thử: hàm có thể được gọi bằng các snapshot và lệnh giả, không cần database hoặc mock gateway.

## 8. Hiệu năng: vì sao không tạo snapshot sau mỗi phần tử?

Giả sử có một triệu dòng hàng và một batch chứa 10.000 thay đổi. Nếu mỗi lần thay đổi lại sao chép toàn bộ mảng một triệu dòng, chi phí sao chép có thể rất lớn. Một cách khác là sao chép cấu trúc làm việc **một lần**, cập nhật 10.000 phần tử rồi công bố kết quả một lần.

Đây là khác biệt giữa:

```text
Mỗi lệnh:
  snapshot → tạo snapshot mới
  snapshot → tạo snapshot mới
  ... lặp 10.000 lần
```

và:

```text
Một batch:
  snapshot → vùng làm việc riêng
           → cập nhật 10.000 thay đổi tại chỗ
           → kiểm tra
           → snapshot mới duy nhất
```

Điều đó **không bảo đảm** phiên bản dùng vùng làm việc luôn nhanh hơn. Hiệu năng tùy cấu trúc, số lượng thay đổi, cách bố trí dữ liệu, chi phí xây `Map`, chi phí sao chép và cache của runtime. Với những tập dữ liệu nhỏ, tạo object mới đơn giản có thể dễ đọc và đủ nhanh.

### 8.1. Các phương án thường gặp

| Phương án | Đặc điểm | Phù hợp khi | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Copy on entry** | Sao chép khi bước xử lý bắt đầu | Cần cách ly dữ liệu nguồn, chi phí một bản sao chấp nhận được | Dễ tốn bộ nhớ đỉnh |
| **Copy on write** | Chỉ sao chép khi thật sự có ghi | Đọc nhiều, sửa ít | Cần quản lý chia sẻ/chủ sở hữu đúng |
| **Structural sharing** | Snapshot mới tái sử dụng các phần bất biến | Cây, map bền vững, trạng thái UI lớn | Nếu phần được chia sẻ còn mutable, cả hai snapshot có thể hỏng |
| **Exclusive mutable workspace** | Một tác vụ nắm quyền ghi vào vùng làm việc | Xử lý hàng loạt hoặc thuật toán lặp nhiều lần | Không làm rò alias mutable |
| **Transfer ownership** | Chuyển quyền sở hữu buffer thay vì sao chép | Worker hoặc tiến trình hỗ trợ transfer | Bên gửi không được dùng lại vùng đã bàn giao |
| **Persistent data structure** | Cập nhật tạo phiên bản mới có chia sẻ cấu trúc | Undo/history, nhiều snapshot đồng thời | Có chi phí cấu trúc và truy cập riêng |

**Structural sharing** không có nghĩa là mảng đã chia sẻ trở nên an toàn nếu một nơi còn sửa nó. Hai snapshot chỉ nên cùng tham chiếu đến các phần **được cam kết không thể thay đổi qua mọi đường ghi liên quan**.

### 8.2. Không biến “ít cấp phát” thành mục tiêu độc lập

Một tối ưu hóa tiết kiệm vài microsecond nhưng làm quyền sở hữu khó xác minh có thể tăng rủi ro lỗi lâu dài. Nên đánh giá song song:

- Thời gian thực thi và throughput theo khối lượng đại diện.
- Dung lượng bộ nhớ đỉnh và tần suất thu gom rác.
- Số lượt sao chép và số lần truy cập bộ nhớ không cần thiết.
- Chi phí kiểm thử, debug và khả năng truy vết ai có quyền ghi.
- Rủi ro lỗi khi rollback một batch, retry hoặc xử lý đồng thời.

Hiệu năng nên được **đo trong môi trường và workload thực tế**, không chỉ suy ra từ tên kỹ thuật.

## 9. Vùng đệm số, SoA, batch và SIMD

Các phép tính trên một tập lớn giá trị số thường phù hợp với **Structure of Arrays (SoA)**: mỗi thuộc tính là một mảng liên tiếp. Ta có thể giữ vùng đệm có quyền sở hữu độc quyền trong một bước xử lý, rồi trả một kết quả độc lập.

### 9.1. Sao chép vào vùng đệm riêng, cập nhật, xuất snapshot

```typescript
type PositionSnapshot = Readonly<{
  x: readonly number[];
  velocityX: readonly number[];
}>;

function advance(
  snapshot: PositionSnapshot,
  deltaTime: number
): readonly number[] {
  if (
    snapshot.x.length !== snapshot.velocityX.length ||
    !Number.isFinite(deltaTime)
  ) {
    throw new Error("Dữ liệu vị trí hoặc deltaTime không hợp lệ");
  }

  // Vùng làm việc mới chỉ do hàm sở hữu.
  const working = Float64Array.from(snapshot.x);

  for (let i = 0; i < working.length; i++) {
    working[i] += snapshot.velocityX[i] * deltaTime;
  }

  // Công bố bản sao dạng array, không lộ typed array mutable.
  return Object.freeze(Array.from(working));
}
```

Hàm minh họa cách sử dụng vùng `Float64Array` liên tiếp để tính toán; kết quả được chuyển về mảng số rồi đóng băng trước khi trả. Hàm giả định vị trí và vận tốc đầu vào đã được validate là **số hữu hạn**; ví dụ chỉ kiểm tra kích thước và thời lượng để tập trung vào ownership. Một phiên bản production cần kiểm tra thêm kết quả có hữu hạn, overflow và giới hạn tổng dung lượng.

Đây không nhất thiết là cách nhanh nhất: việc đổi sang mảng JavaScript ở cuối có chi phí cấp phát. Nếu bên nhận cần tiếp tục xử lý số quy mô lớn, hợp đồng **bàn giao quyền sở hữu buffer** hoặc API chỉ đọc chuyên biệt có thể phù hợp hơn.

### 9.2. Tại sao `Readonly<...>` không đủ bảo vệ `TypedArray`?

Typed array hỗ trợ ghi phần tử và các phương thức thay đổi nội dung. Việc chỉ chú thích kiểu không tạo cơ chế bảo vệ byte thật tại runtime. Không nên đưa một typed array còn có thể sửa ra ngoài rồi coi nó là một snapshot bất biến vì TypeScript hiển thị một kiểu `readonly` ở lớp bọc.

Khi cần chia sẻ kết quả, có thể:

- Sao chép dữ liệu thành cấu trúc thật sự được bảo vệ theo hợp đồng.
- Giữ buffer trong một đối tượng quản lý nội bộ và chỉ cung cấp các phép đọc không lộ tham chiếu ghi.
- Chuyển quyền sở hữu buffer sang nơi nhận, với quy tắc rõ ràng rằng nơi gửi không được tiếp tục sửa hoặc sử dụng vùng đã chuyển.
- Dùng snapshot phiên bản riêng và chỉ cho phép một bước xử lý tạo phiên bản tiếp theo.

### 9.3. SIMD không thay thế ownership

**SIMD (Single Instruction, Multiple Data)** giúp phần cứng xử lý nhiều phần tử cùng một phép toán khi compiler/runtime và bố trí dữ liệu hỗ trợ. Vùng dữ liệu liên tiếp, ít phân nhánh và quyền ghi rõ ràng có thể giúp tổ chức phép tính theo lô.

Tuy nhiên, **SoA không tự động bảo đảm SIMD**; SIMD cũng không tự đảm bảo dữ liệu an toàn khi dùng chung. Một chương trình có thể chạy vector hóa rất nhanh nhưng vẫn sai nếu hai tác vụ cùng ghi vào một vùng mà không đồng bộ.

### 9.4. ECS và quyền sở hữu thành phần

Trong **Entity–Component–System (ECS)**, các system truy cập những tập component nhất định, chẳng hạn `Position` và `Velocity`. Một thiết kế có thể quy định:

- `MovementSystem` có quyền ghi `Position` trong một pha cập nhật.
- `RenderSystem` chỉ đọc snapshot `Position` đã hoàn tất.
- Các system có quyền ghi trùng lên cùng component phải được sắp lịch hoặc đồng bộ phù hợp.
- Entity ID/generation kiểm soát vòng đời slot; chỉ số trong mảng component có thể thay đổi.

Cách tổ chức này cho phép mutate các component theo lô mà vẫn có **ranh giới pha và quyền truy cập rõ**. ECS chỉ là một ví dụ: ứng dụng giao dịch, xử lý ảnh hoặc phân tích dữ liệu cũng có thể sử dụng nguyên tắc ownership tương tự.

## 10. Chuyển quyền sở hữu: mô hình “bàn giao, không giữ lại”

Trong một hệ thống có nhiều worker, có thể có hai cách giao dữ liệu:

1. **Sao chép:** bên gửi và bên nhận có hai bản độc lập.
2. **Chuyển giao:** quyền sở hữu vùng đệm chuyển sang bên nhận, bên gửi từ bỏ khả năng dùng vùng cũ.

Với `ArrayBuffer` có thể chuyển bằng cơ chế transfer của môi trường JavaScript hỗ trợ, một ví dụ browser Worker mang tính minh họa:

```javascript
// Trong main thread:
const buffer = new ArrayBuffer(1024);
const view = new Uint8Array(buffer);
view[0] = 7;

worker.postMessage({ buffer }, [buffer]);

// ArrayBuffer được transfer thường bị detach ở bên gửi.
// Mọi truy cập sau khi chuyển cần tuân theo hợp đồng và
// không được giả định view cũ còn sử dụng được.
```

Sau transfer thành công, buffer nguồn bị **detached**, vì vậy không nên tiếp tục truy cập nó ở bên gửi. Không phải mọi kiểu dữ liệu đều transfer được; cũng không nên tự suy ra rằng copy hoặc transfer bảo đảm thứ tự xử lý thông điệp, độ bền dữ liệu hoặc tính nguyên tử nghiệp vụ.

Quan niệm hữu ích là **bàn giao quyền ghi**. Nếu một bên không còn được dùng vùng nhớ, khả năng bị sửa đồng thời qua alias cũng giảm. Nhưng nếu dùng `SharedArrayBuffer`, các luồng có thể thực sự truy cập cùng vùng nhớ; khi đó cần `Atomics`/đồng bộ và thiết kế truy cập phù hợp, không thể áp dụng quy tắc “chỉ có một chủ sở hữu” bằng lời hứa suông.

## 11. Rust: quyền mượn đọc và mượn ghi được compiler kiểm tra

Rust là ví dụ tiêu biểu cho việc dùng quy tắc ownership ở cấp ngôn ngữ. Một hàm nhận `&[f32]` để đọc, và `&mut [f32]` để ghi:

```rust
fn advance(
    positions: &mut [f32],
    velocities: &[f32],
    delta_time: f32,
) {
    assert_eq!(positions.len(), velocities.len());

    for (position, velocity) in
        positions.iter_mut().zip(velocities.iter())
    {
        *position += *velocity * delta_time;
    }
}

fn main() {
    let mut positions = vec![0.0, 5.0, 10.0];
    let velocities = vec![2.0, 0.5, -1.0];

    advance(&mut positions, &velocities, 0.5);

    assert_eq!(positions, vec![1.0, 5.25, 9.5]);
}
```

Trong phạm vi mượn dữ liệu được kiểm tra bởi borrow checker, Rust giới hạn khả năng có một tham chiếu mutable cùng tồn tại với những tham chiếu khác không phù hợp tới cùng dữ liệu. Điều này giúp ngăn nhiều lỗi aliasing ngay khi biên dịch.

Nhưng Rust **không thay thế** transaction database hay giao thức xử lý đồng thời trong hệ phân tán. Quyền ghi hợp lệ vào một mảng trong tiến trình khác với việc hai máy cùng cập nhật một bản ghi từ hai snapshot cũ.

Trong TypeScript, ta thường phải tổ chức tương đương bằng **API, module, lớp bao và quy ước kiểm thử**; không thể lấy một annotation `Readonly` rồi mặc nhiên có các bảo đảm mạnh như borrow checker.

## 12. Bất biến không đồng nghĩa với không có race condition

Giả sử hai request cùng đọc một bản ghi tồn kho phiên bản 7:

```text
Request A đọc (version=7, stock=10)
Request B đọc (version=7, stock=10)

A tính snapshot bất biến mới: stock=7, version=8
B tính snapshot bất biến mới: stock=6, version=8

Nếu cả hai ghi đè không điều kiện:
  chỉ một kết quả sống sót; một thay đổi bị mất.
```

Cả hai request có thể đã dùng **hàm hoàn toàn không sửa đầu vào**, nhưng vẫn xảy ra lỗi *lost update*.

### 12.1. Kiểm tra phiên bản khi ghi

Ở nơi lưu, có thể dùng optimistic concurrency control: chỉ nhận cập nhật nếu phiên bản hiện tại trùng với phiên bản đã đọc.

```sql
-- Mã SQL minh họa ý tưởng, cú pháp chi tiết tùy cơ sở dữ liệu:
UPDATE inventory
SET available = :new_available,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version;
```

Nếu số hàng được cập nhật bằng 0, phải xem lại liệu bản ghi không tồn tại hay đã có xung đột, rồi áp dụng chính sách đọc lại và tính lại. Bước này khác với việc đóng băng một object.

Với batch liên quan **nhiều SKU**, một lần `UPDATE` từng dòng không tự đảm bảo tất cả cùng thành công; cần giao dịch, quy tắc khóa/điều kiện và xử lý rollback phù hợp để đạt tính nguyên tử của toàn batch. Trong hệ thống có nhiều tiến trình, việc xử lý deadlock hoặc retry cũng cần được thiết kế.

### 12.2. Snapshot ổn định trong bộ nhớ không thay thế snapshot của database

Ngay cả khi object tại ứng dụng bất biến, hai truy vấn database diễn ra ở hai thời điểm vẫn có thể thấy trạng thái khác nhau. Mức cách ly giao dịch (*isolation level*) và khả năng đọc snapshot nhất quán phụ thuộc cơ sở dữ liệu.

Bất biến giúp lý luận về **giá trị đã đọc và được giữ lại**, còn transaction và cơ chế đồng bộ quyết định **giá trị nào được chấp nhận làm trạng thái chung**.

### 12.3. Hiệu ứng bên ngoài vẫn cần quản lý riêng

Một batch tính toán thành công có thể dẫn tới ghi kho dữ liệu và gửi thông báo. Nếu thông báo đã gửi nhưng ghi database thất bại, không thể giả định thao tác gửi sẽ tự được hoàn tác.

Cần cân nhắc **transactional outbox**, khóa idempotency và trạng thái phục hồi nếu ứng dụng tương tác với queue, email hoặc dịch vụ ngoài. Sự tách biệt giữa vùng làm việc mutable và snapshot bất biến làm các quyết định rõ ràng hơn, nhưng không tự cung cấp đảm bảo “đúng một lần” cho các hiệu ứng ngoài tiến trình.

## 13. Ranh giới bất biến trong API và hệ thống có nhiều lớp

Một kiến trúc ví dụ:

```mermaid
flowchart TD
    A["JSON từ API"] --> B["Parse + validate"]
    B --> C["Input DTO đã chuẩn hóa"]
    C --> D["Đọc snapshot nghiệp vụ V7"]
    D --> E["Tạo workspace riêng"]
    E --> F["Áp dụng các lệnh tại chỗ"]
    F --> G{"Thành công?"}
    G -->|Không| H["Trả lỗi; hủy workspace"]
    G -->|Có| I["Tạo snapshot V8 ổn định"]
    I --> J["Ghi có transaction + expectedVersion=7"]
    J --> K{"Commit?"}
    K -->|Xung đột| L["Đọc lại / trả conflict"]
    K -->|Thành công| M["Phát dữ kiện đã được ghi / đọc snapshot mới"]
```

**Lỗi thường gặp** là để controller nhận một object domain và sửa trực tiếp nó, sau đó gửi cùng tham chiếu cho cache, logger và database adapter. Thay vào đó có thể định nghĩa:

- **Input DTO:** đã kiểm tra, có quy tắc chuẩn hóa và không bị người xử lý tự ý thay đổi.
- **Domain snapshot:** thể hiện giá trị tại một phiên bản được xác định.
- **Mutable workspace:** chỉ thuộc phạm vi một lần xử lý, không đưa trực tiếp qua API.
- **Result DTO / event:** được tạo từ snapshot đã chấp nhận, có hợp đồng không sửa sau khi công bố.
- **Persistence adapter:** chịu trách nhiệm kiểm tra phiên bản, giao dịch và xử lý lỗi ghi.

Một lớp dữ liệu được đánh dấu bất biến ở đầu vào **chưa có nghĩa** adapter phía dưới không thể ghi thông tin nội bộ khi thực hiện tác vụ; điều quan trọng là các tác động phải nằm sau ranh giới được chỉ định.

## 14. Những lựa chọn dễ gây sai sót

### 14.1. Đóng băng object ngoài nhưng để lộ mảng con

```typescript
const snapshot = Object.freeze({
  rows: [{ sku: "BOOK-1", available: 10 }],
});

// Object ngoài bị freeze, nhưng mảng/object con vẫn mutable:
snapshot.rows[0].available = 7;
```

Nếu cần một snapshot runtime thực sự ổn định, phải bảo vệ các cấp con liên quan hoặc ngăn alias ghi. Với cấu trúc lớn, “deep freeze” đệ quy cần xử lý vòng tham chiếu, kiểu đặc biệt và chi phí duyệt; không phải giải pháp áp dụng vô điều kiện.

### 14.2. Dùng `Readonly<T>` để bảo vệ dữ liệu nhận từ JSON

```typescript
const parsed = JSON.parse(raw) as Readonly<{
  stock: number;
}>;
```

Phép `as` chỉ thay đổi cách TypeScript nhìn dữ liệu, **không xác thực giá trị ở runtime** và không ngăn đối tượng khác sửa nó. Đầu vào từ ngoài cần parse/validate theo hợp đồng, sau đó có cách ly quyền ghi thích hợp.

### 14.3. Tái sử dụng vùng làm việc mutable qua nhiều request

```typescript
// Thiết kế có rủi ro nếu nhiều yêu cầu dùng chung Map này:
const sharedWork = new Map<string, number>();

function processOneRequest() {
  sharedWork.clear();
  // ... nạp dữ liệu và tính toán ...
}
```

Nếu hai tác vụ dùng chung map, dữ liệu của tác vụ này có thể ghi đè lên dữ liệu tác vụ kia, nhất là khi có bất đồng bộ. Nếu muốn dùng object pool để giảm cấp phát, cần bảo đảm cơ chế **cho mượn độc quyền**, reset trạng thái và không trả lại tài nguyên khi còn alias đang sử dụng.

### 14.4. Công bố buffer rồi tiếp tục thay đổi từ chủ cũ

```typescript
const working = new Uint8Array([1, 2, 3]);
const published = working; // chỉ là alias

working[0] = 99;
console.log(published[0]); // 99
```

Việc gán tham chiếu không chuyển quyền sở hữu về mặt runtime. Nếu công bố dưới dạng snapshot, phải sao chép/đóng gói hoặc có giao thức chuyển giao/giới hạn quyền ghi đáng tin cậy.

### 14.5. Tạo bản sao sâu ở mọi bước nhỏ

```text
Xử lý 10.000 lệnh:
lệnh 1: clone toàn bộ dữ liệu
lệnh 2: clone toàn bộ dữ liệu
...
lệnh 10.000: clone toàn bộ dữ liệu
```

Cách làm này có thể bảo vệ trạng thái đầu vào nhưng gây chi phí lớn khi dữ liệu rất nhiều. Nên xem xét workspace riêng và công bố một lần cho mỗi batch có ranh giới nghiệp vụ rõ ràng.

### 14.6. Cho rằng mutation bên trong chắc chắn làm hàm không thuần

Một hàm có thể dùng biến cục bộ và mảng tạm thay đổi để tính kết quả, miễn nó không sửa dữ liệu đầu vào, không lộ alias mutable, không đọc trạng thái ngoài không được truyền vào và không tạo hiệu ứng có thể quan sát. Tính thuần là đặc tính **của hành vi quan sát được ở giao diện**, không phải quy tắc cấm mọi câu lệnh gán.

## 15. Chính sách nhận, cập nhật và công bố dữ liệu

Một **hợp đồng ownership** ngắn thường có ích hơn nhiều bình luận rời rạc:

| Giai đoạn | Chủ sở hữu | Trạng thái ghi | Điều kiện chuyển giai đoạn |
| --- | --- | --- | --- |
| Nhận dữ liệu | Adapter đầu vào | Dữ liệu thô chưa tin cậy | Parse, kiểm tra cấu trúc và giới hạn |
| Chuẩn hóa | Adapter / validator | Có thể tạo cấu trúc mới cục bộ | Hợp đồng dữ liệu đạt yêu cầu |
| Chuẩn bị xử lý | Use-case / tác vụ | Tạo workspace tách khỏi snapshot nguồn | Có quyền sở hữu vùng làm việc |
| Tính toán | Tác vụ hiện tại | Được phép sửa trong phạm vi đã khai báo | Các bất biến trung gian được duy trì |
| Hoàn tất | Tác vụ hiện tại | Ngừng sửa, đóng gói kết quả | Kiểm tra toàn bộ ràng buộc sau batch |
| Công bố | Nơi gọi / consumer | Snapshot chỉ đọc theo hợp đồng | Không còn alias có quyền ghi |
| Lưu bền vững | Persistence adapter | Ghi trong giao dịch | Commit và kiểm tra phiên bản thành công |

Một số câu hỏi nên đi kèm khi review:

- Khi nhận dữ liệu, hàm có **lưu tham chiếu đầu vào** để sửa về sau không?
- Khi trả dữ liệu, nơi gọi có thể **lấy lại vùng đệm đang dùng làm workspace** không?
- Có một bước **commit/rollback** thực sự cho nghiệp vụ hay chỉ “trả object mới”?
- Khi đổi phiên bản, snapshot cũ còn sử dụng được và còn biểu diễn đúng lịch sử không?
- Nếu có nhiều worker, ai quyết định **thời điểm quyền ghi được chuyển giao**?
- Nếu các thành phần đọc cùng cache, bất kỳ ai có thể sửa snapshot cache bằng alias không?

## 16. Lựa chọn chiến lược theo dạng workload

| Tình huống | Chiến lược ưu tiên cân nhắc | Vì sao |
| --- | --- | --- |
| API nhận JSON, trả kết quả tra cứu | Validate → trả DTO ổn định | Dễ kiểm thử và tránh rò mutation giữa lớp |
| Nhiều người đọc cấu hình, ít cập nhật | Snapshot bất biến theo version; thay tham chiếu đến bản mới | Người đọc giữ giá trị ổn định |
| Đơn hàng cập nhật có tranh chấp | Snapshot/decision thuần + transaction/expectedVersion | Giữ tính rõ ràng và tránh lost update |
| Batch nhập dữ liệu cần all-or-nothing | Workspace riêng → validate toàn batch → commit | Dễ loại bỏ bản tính lỗi |
| Tính toán số học trên hàng triệu phần tử | Buffer riêng, typed arrays, SoA, vòng lặp theo lô | Tăng cơ hội truy cập tuần tự hiệu quả |
| ECS với nhiều system | Quyền đọc/ghi component theo phase hoặc scheduler | Có thể cập nhật nhanh mà vẫn kiểm soát xung đột |
| Giao việc cho worker khác | Copy hoặc transfer ownership | Giảm alias có quyền ghi giữa tác vụ |
| Undo/history với nhiều phiên bản | Persistent structure, structural sharing hoặc snapshot | Tránh sao chép toàn bộ mỗi lần nếu phù hợp |

Không nên chọn chiến lược chỉ bằng kích thước dữ liệu. Cần xem **mẫu truy cập**, số lượng người đọc, tần suất cập nhật, yêu cầu nhất quán và chi phí bộ nhớ, sau đó đo hiệu quả.

## 17. Bài tập thực hành

### Bài tập 1: Tìm alias gây phá snapshot

Cho mã:

```typescript
const original = {
  rows: [{ id: "A", count: 5 }],
};
const newState = { ...original };

newState.rows[0].count = 8;
```

**Câu hỏi:** `original.rows[0].count` có giá trị bao nhiêu sau dòng cuối? Vì sao? Làm thế nào để tránh thay đổi object nguồn?

**Gợi ý:** Giá trị là 8 vì spread chỉ sao chép nông. Có thể tạo hàng mới ở những phần thay đổi, sao chép dữ liệu vào workspace riêng hoặc dùng cấu trúc chia sẻ bất biến có hợp đồng rõ ràng.

### Bài tập 2: Thiết kế một phép batch atomic trong bộ nhớ

Bạn có snapshot tồn kho 10 SKU và ba lệnh xuất hàng. Lệnh thứ nhất hợp lệ, lệnh thứ hai hợp lệ, lệnh thứ ba yêu cầu xuất nhiều hơn số tồn.

**Yêu cầu:** Viết thuật toán dùng `Map` mutable cục bộ nhưng không để rò hai thay đổi đầu tiên vào snapshot cũ.

**Gợi ý:** Sao chép vào `work`, duyệt lệnh và kiểm tra đủ hàng; nếu lỗi trả `Rejected` mà không công bố `work`; nếu tất cả thành công, tạo snapshot mới.

### Bài tập 3: So sánh hai chiến lược với một triệu phần tử

Bài toán có một triệu điểm ảnh và cần áp dụng nhiều phép điều chỉnh màu liên tiếp.

**Yêu cầu:** Đề xuất cách tổ chức buffer, chọn thời điểm sao chép/công bố và các chỉ số cần đo.

**Gợi ý:** Cân nhắc một buffer riêng cho lần xử lý, cập nhật theo lô bằng vòng lặp qua các phần tử và công bố một bản kết quả. Đo thời gian, cấp phát, bộ nhớ đỉnh và độ chính xác đầu ra; không mặc định SIMD luôn tự xảy ra.

### Bài tập 4: Transfer buffer giữa các worker

Một worker A tạo `ArrayBuffer` và gửi cho worker B qua transfer. Worker A vẫn giữ một `Uint8Array` view được tạo trước khi gửi.

**Câu hỏi:** Worker A có thể tiếp tục dùng view đó để sửa các byte thuộc buffer đã chuyển không? Những điều kiện nào khác nếu A và B dùng `SharedArrayBuffer`?

**Gợi ý:** Khi transfer thành công, nguồn `ArrayBuffer` bị detach; view cũ không còn dùng được như vùng ghi hợp lệ. `SharedArrayBuffer` là chia sẻ thật nên cần đồng bộ và quản lý quyền truy cập; nó không có cùng ngữ nghĩa transfer ownership.

### Bài tập 5: Snapshot bất biến và lost update

Hai request cùng đọc số tồn là 10 tại version 4. Request A xuất 2; request B xuất 3. Mỗi request dùng hàm thuần tạo snapshot mới.

**Câu hỏi:** Điều này đã bảo đảm số tồn cuối cùng bằng 5 chưa? Nếu chưa, hãy mô tả cách ghi phù hợp.

**Gợi ý:** Chưa. Dùng kiểm tra version khi ghi và xử lý transaction/xung đột; khi B gặp conflict phải đọc lại trạng thái và đánh giá lại thao tác, không ghi đè kết quả từ snapshot cũ.

### Bài tập 6: Review hợp đồng của một hàm

Cho chữ ký:

```typescript
function transform(data: Uint8Array): Uint8Array;
```

**Yêu cầu:** Đề xuất phần tài liệu cần có để trả lời: hàm có sửa input không, output có chia sẻ buffer với input không, ai sở hữu kết quả, có thể dùng đa luồng không và khi nào vùng nhớ được giải phóng?

**Gợi ý:** Thêm hợp đồng như `transformCopy` (không sửa đầu vào; trả buffer mới), `transformInPlace` (chỉ chấp nhận buffer thuộc quyền sở hữu độc quyền của caller), hoặc một API chuyển giao quyền sở hữu. **Tên hàm và kiểu TypeScript đơn thuần chưa đủ** để buộc các bảo đảm runtime.

## 18. Ghi nhớ

- **Bất biến tại biên** giữ các bản dữ liệu đã chia sẻ ổn định, để người đọc và người kiểm thử dựa trên cùng một phiên bản có ý nghĩa.
- **Khả biến có quyền sở hữu rõ** cho phép thuật toán cập nhật tại chỗ một vùng làm việc riêng mà không tạo tác dụng phụ lên những người đọc khác.
- **Sao chép, chia sẻ cấu trúc, đóng băng và chuyển quyền sở hữu** là các cơ chế khác nhau; mỗi cơ chế có điều kiện áp dụng và chi phí.
- **Một snapshot mới được tính đúng chưa phải là giao dịch đã commit.** Nếu có cập nhật đồng thời hoặc hiệu ứng ngoài, vẫn cần kiểm tra phiên bản, transaction và chính sách xử lý lỗi.
- **Tối ưu dữ liệu và giữ hợp đồng rõ ràng có thể cùng tồn tại.** SoA, ECS, batch và SIMD có thể dùng mutation có kiểm soát bên trong một bước xử lý, trong khi API và các thành phần khác vẫn làm việc với dữ liệu ổn định.

Tư duy quan trọng nhất của **DATA_ORIENTED_PROGRAMMING** là xác định **dữ liệu thuộc về ai, ai được sửa, sửa trong phạm vi nào và lúc nào kết quả đủ điều kiện công bố**. Khi các câu hỏi đó có câu trả lời tường minh, ta có thể dung hòa thiết kế dễ suy luận với yêu cầu hiệu năng mà không phải chọn cực đoan giữa “mọi thứ đều bất biến” và “mọi thành phần đều được sửa dữ liệu”.

