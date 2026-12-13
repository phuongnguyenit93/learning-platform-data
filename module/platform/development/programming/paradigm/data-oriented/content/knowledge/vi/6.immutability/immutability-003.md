# Bí danh tham chiếu và thay đổi dữ liệu ngoài ý muốn

Trong **Data-Oriented Programming (DOP)**, một hợp đồng dữ liệu rõ ràng không chỉ quy định các trường và kiểu giá trị. Hợp đồng còn phải cho biết **ai sở hữu dữ liệu, ai được thay đổi dữ liệu và dữ liệu có thể đổi trong thời gian một hàm đang xử lý hay không**. Khi nhiều biến hoặc nhiều thành phần cùng trỏ tới một đối tượng có thể thay đổi, một thao tác ở nơi này có thể âm thầm làm kết quả ở nơi khác khác đi. Hiện tượng này là một trong những nguyên nhân chính khiến chương trình khó suy luận, khó kiểm thử và dễ phát sinh lỗi phụ thuộc thứ tự thực thi.

Bài học thuộc chương **Bất biến** của module `DATA_ORIENTED_PROGRAMMING`. Mục tiêu không phải cấm mọi phép gán, mà là nhận diện **bí danh tham chiếu** (*reference aliasing*), giữ phép xử lý tách khỏi trạng thái biến đổi được chia sẻ và chỉ chọn cách sao chép hoặc tổ chức bộ nhớ khi biết rõ đánh đổi về tính đúng đắn và hiệu năng.

Sau bài học, bạn có thể:

1. Phân biệt việc gán cùng tham chiếu với tạo bản sao độc lập.
2. Giải thích vì sao sao chép nông, `readonly` hoặc đóng băng một lớp có thể chưa bảo vệ dữ liệu lồng nhau.
3. Đặt ranh giới sở hữu rõ giữa dữ liệu đầu vào, hàm xử lý, bộ nhớ đệm và đối tượng điều phối.
4. Thiết kế snapshot và hàm tính toán không phụ thuộc vào thay đổi ngoài ý muốn.
5. Nhận diện bí danh ở `ArrayBuffer`, typed array, ECS và luồng xử lý bất đồng bộ.

## 1. Bí danh tham chiếu là gì?

**Bí danh** xảy ra khi hai hoặc nhiều đường truy cập dẫn đến **cùng một vùng dữ liệu có thể thay đổi**. Trong JavaScript/TypeScript, biến chứa object, array hoặc `Map` thường nắm một tham chiếu tới giá trị đó; gán tham chiếu cho biến khác không tự tạo bản sao.

```ts
const order = {
  id: "DH-301",
  lines: [{ sku: "SACH", quantity: 2 }],
};

const alias = order;                     // Không sao chép object.
alias.lines[0].quantity = 8;             // Sửa cùng một dòng hàng.

console.log(order.lines[0].quantity);    // 8, không còn là 2.
console.log(alias === order);            // true.
```

Từ tên `alias`, ta có cảm giác đây là dữ liệu riêng. Nhưng thực tế, cả `alias` lẫn `order` đều dẫn đến một object chung.

```mermaid
flowchart LR
    A[Biến order] --> O[Object đơn hàng]
    B[Biến alias] --> O
    O --> L[Mảng lines]
    L --> E[Object dòng hàng]
    C[Hàm xử lý nhận order] --> O
```

Nếu một hàm dùng `order` để tính tổng, còn thành phần khác sửa `alias.lines[0].quantity`, kết quả có thể phụ thuộc vào thời điểm và thứ tự các thao tác. **Cùng một tham chiếu không đồng nghĩa hai bản sao; hai tên gọi không đồng nghĩa hai quyền sở hữu độc lập.**

### Giá trị nguyên thủy và đối tượng khác nhau thế nào?

```ts
let first = 2;
let second = first;
second = 8;
console.log(first); // 2: number được truyền theo giá trị.

const firstLine = { quantity: 2 };
const secondLine = firstLine;
secondLine.quantity = 8;
console.log(firstLine.quantity); // 8: hai biến tham chiếu cùng object.
```

`string`, `number`, `boolean`, `bigint`, `symbol`, `null` và `undefined` là các giá trị nguyên thủy của JavaScript; chúng không có thuộc tính mutable giống object. Tuy nhiên, **biến** chứa chúng vẫn có thể được gán giá trị khác nếu khai báo bằng `let`. Với object, `const` chỉ ngăn việc gán lại *biến* sang tham chiếu khác, **không** ngăn sửa thuộc tính của object đang tham chiếu.

Một điểm nữa: hai object có nội dung bằng nhau vẫn có thể khác tham chiếu. `({x:1} === {x:1})` là `false`. Nếu nghiệp vụ cần so sánh nội dung, phải định nghĩa phép so sánh theo giá trị thay vì mặc nhiên dùng đồng nhất tham chiếu.

## 2. Thay đổi dữ liệu ngoài ý muốn xuất hiện ở đâu?

Không phải mọi thay đổi đều nguy hiểm. Rủi ro tăng khi **nơi đọc không biết nơi khác có quyền viết**, nhất là khi dữ liệu đi qua nhiều bước xử lý hoặc được giữ lại sau lời gọi.

| Tình huống | Ai dùng chung dữ liệu? | Lỗi có thể xảy ra |
| --- | --- | --- |
| Đưa object từ API vào hàm | Adapter và hàm nghiệp vụ | Hàm tự sửa payload, khiến logging hoặc bước khác thấy dữ liệu đã bị đổi. |
| Cache trả lại tham chiếu mutable | Cache và nhiều request | Request này thay đổi dữ liệu được request khác đọc. |
| Danh sách lồng nhau | Object gốc và bản sao nông | Sửa một phần tử của bản sao làm thay đổi object gốc. |
| Domain nhận đối tượng ORM | Domain và persistence context | Một thao tác tưởng chỉ tính toán lại kích hoạt theo dõi thay đổi hoặc ghi xuống database. |
| Hàm bất đồng bộ giữ tham chiếu | Nhiều bước trước và sau `await` | Đầu vào thay đổi trong lúc hàm tạm dừng. |
| Typed array hoặc ECS | Hai view hoặc hai system | Ghi vào buffer chung làm system khác thấy giá trị mới ngoài kế hoạch. |

Ví dụ một hàm trông giống phép tính nhưng thay đổi dữ liệu đầu vào:

```ts
type Line = { sku: string; quantity: number };

function incorrectNormalize(lines: Line[]): Line[] {
  for (const line of lines) {
    if (line.quantity < 1) line.quantity = 1;
  }
  return lines;
}

const input = [{ sku: "BUT", quantity: 0 }];
const result = incorrectNormalize(input);
console.log(input[0].quantity); // 1: input đã bị thay đổi.
console.log(result === input);   // true: result vẫn là cùng mảng.
```

Nếu bước sau cần biết dữ liệu ban đầu `quantity = 0` để báo lỗi, thông tin đó đã mất. Một cách tách trách nhiệm tốt hơn là **báo lỗi cho dữ liệu không hợp lệ** hoặc trả về bản ghi mới sau khi chuẩn hóa, thay vì sửa đầu vào mà không nói rõ.

## 3. Sao chép nông không xóa hết bí danh

Sao chép nông (*shallow copy*) chỉ tạo một lớp vỏ mới. Những giá trị bên trong là tham chiếu thường vẫn dẫn đến các object cũ.

```ts
const original = {
  id: "DH-302",
  customer: { city: "Hà Nội" },
  lines: [{ sku: "SACH", quantity: 2 }],
};

const shallow = { ...original };
console.log(shallow === original);                // false.
console.log(shallow.customer === original.customer); // true.
console.log(shallow.lines === original.lines);       // true.

shallow.customer.city = "Đà Nẵng";
shallow.lines[0].quantity = 9;
console.log(original.customer.city);          // "Đà Nẵng".
console.log(original.lines[0].quantity);      // 9.
```

Ngay cả khi sao chép thêm lớp mảng, các phần tử object vẫn có thể được chia sẻ:

```ts
const copy = { ...original, lines: [...original.lines] };
console.log(copy.lines === original.lines);      // false.
console.log(copy.lines[0] === original.lines[0]); // true.
```

Vì thế, phải phân biệt ba câu hỏi: **object ngoài có mới không, mảng lồng có mới không và từng phần tử bên trong có mới không?** Để tạo bản sao độc lập cho một cấu trúc cụ thể, hãy sao chép đến đúng những tầng có thể thay đổi:

```ts
const detached = {
  ...original,
  customer: { ...original.customer },
  lines: original.lines.map(line => ({ ...line })),
};

detached.lines[0].quantity = 4;
console.log(original.lines[0].quantity); // 9, không bị đổi thành 4.
```

Ví dụ trên có sơ đồ dữ liệu cố định nên dễ biết cần sao chép những tầng nào. Với cấu trúc lồng sâu hoặc có chu trình, hãy dùng công cụ sao chép phù hợp và kiểm soát rõ kiểu giá trị được hỗ trợ; không nên viết một hàm “deep clone” tùy tiện rồi mặc nhiên coi nó đúng cho mọi object.

## 4. `readonly`, `Object.freeze` và snapshot: ba mức bảo vệ khác nhau

| Kỹ thuật | Nó thực sự làm gì? | Giới hạn |
| --- | --- | --- |
| `const` | Không cho gán lại biến | Các thuộc tính và phần tử của object vẫn có thể thay đổi. |
| `Readonly<T>` / `readonly` của TypeScript | Giới hạn thao tác ghi khi kiểm tra kiểu | Không tự tạo bản sao, không bảo vệ runtime, thường không bất biến sâu. |
| `Object.freeze(object)` | Ngăn sửa các thuộc tính trực tiếp của object thông thường ở runtime | Không tự đóng băng object lồng nhau; không làm `Map`/`Set` hết khả năng thay đổi qua phương thức. |
| Sao chép độc lập theo cấu trúc | Tách những tham chiếu do bên khác sở hữu | Tốn cấp phát và bộ nhớ; chưa tự ngăn người nhận sửa bản sao. |
| Snapshot bất biến đã xác thực | Sao chép phần cần thiết, kiểm tra hợp đồng và khóa quyền ghi theo chính sách | Cần xác định phạm vi snapshot, kiểu dữ liệu đặc biệt và thời điểm chụp. |
| Cấu trúc dữ liệu bất biến có chia sẻ cấu trúc | Chỉ tạo những nút mới trên đường cập nhật, dùng chung phần bất biến | Cần thư viện hoặc thuật toán phù hợp, và phần được chia sẻ phải thực sự không đổi. |

Một ví dụ dễ hiểu về giới hạn của `Object.freeze`:

```ts
const state = Object.freeze({
  user: { name: "Mai" },
  items: ["SACH"],
});

state.user.name = "Linh"; // Hợp lệ: user chưa được đóng băng.
state.items.push("BUT"); // Hợp lệ: mảng items chưa được đóng băng.
```

Đóng băng mọi lớp bằng cách đệ quy có thể hữu ích với các bản ghi dữ liệu thuần (*plain data*), nhưng **không phải giải pháp tổng quát** cho mọi cấu trúc. `Object.freeze(new Map())` không ngăn `map.set(...)`; nhiều object có trạng thái nội bộ như `Date`, các tài nguyên I/O và typed array có quy tắc riêng. Với typed array không rỗng, `Object.freeze` còn có thể ném `TypeError` trong JavaScript. Không nên áp một hàm deep-freeze tùy tiện vào các kiểu này.

### `structuredClone` giúp ở đâu?

Trong môi trường hỗ trợ, `structuredClone(value)` có thể sao chép nhiều loại dữ liệu có cấu trúc như object, array, `Map`, `Set`, `Date`, `ArrayBuffer` và typed array, đồng thời xử lý cả tham chiếu vòng trong những kiểu được hỗ trợ. **Nhưng sao chép không đồng nghĩa bất biến**: cả bản gốc và bản sao vẫn có thể được sửa riêng. Một số kiểu như function không sao chép được theo cơ chế này; ngữ nghĩa prototype hoặc dữ liệu nội bộ của lớp tự định nghĩa cũng không nên được giả định được giữ nguyên. Cần xác định rõ hợp đồng kiểu dữ liệu trước khi sử dụng.

```ts
const originalCart = { lines: [{ sku: "SACH", quantity: 2 }] };
const clonedCart = structuredClone(originalCart);
clonedCart.lines[0].quantity = 7;
console.log(originalCart.lines[0].quantity); // 2.
```

Nếu hệ thống có nhiều object lớn, sao chép toàn bộ ở mọi bước có thể tốn CPU, RAM và tạo áp lực lên bộ thu gom rác. Khi ấy, **quyền sở hữu rõ, snapshot ở ranh giới và chỉ sao chép phần thay đổi** thường cân bằng hơn việc deep-clone mù quáng.

## 5. Thiết kế ranh giới sở hữu trong DOP

Một hàm dễ kiểm thử thường có dạng:

```text
giá trị đầu vào đã kiểm tra + snapshot chính sách
          -> hàm tính toán
          -> kết quả mới hoặc lỗi có cấu trúc
```

Tính ổn định không chỉ đến từ kiểu `Readonly`. Nó còn phụ thuộc vào **hợp đồng sở hữu dữ liệu**:

1. **Ai tạo dữ liệu?** Adapter API, bộ nhớ đệm, database, hay một phép biến đổi trước đó?
2. **Ai được sửa dữ liệu?** Có một chủ sở hữu độc quyền hay nhiều bên ghi cùng lúc?
3. **Khi nào dữ liệu trở thành snapshot?** Trước khi gọi hàm, trước `await`, trước khi đưa vào hàng đợi hay trước khi ghi log?
4. **Kết quả có chia sẻ tham chiếu với đầu vào không?** Nếu có, phần được chia sẻ đã thực sự bất biến chưa?
5. **Bên nhận có được giữ dữ liệu không?** Thời gian sống của kết quả có dài hơn thời gian sống hoặc thời gian ổn định của buffer gốc không?

Các chính sách thường gặp:

| Chính sách | Quy tắc | Ví dụ |
| --- | --- | --- |
| **Chỉ đọc** (*read-only view*) | Bên nhận không chủ động sửa | Hàm tính đọc bản ghi được bên gọi bảo đảm không đổi. |
| **Chủ sở hữu độc quyền** (*exclusive ownership*) | Chỉ một thành phần có quyền ghi | Worker xử lý và tái sử dụng buffer riêng trong batch. |
| **Bất biến sau khi tạo** | Giá trị được công bố không đổi | Snapshot đơn hàng gồm các trường nguyên thủy và mảng đã khóa. |
| **Sao chép khi ghi** (*copy-on-write*) | Tạo vùng mới khi cần thay đổi phần đang được chia sẻ | Cập nhật một đường nhánh của cấu trúc dữ liệu bất biến. |
| **Chuyển quyền sở hữu** (*ownership transfer*) | Bên gửi không còn dùng buffer sau khi chuyển | Gửi `ArrayBuffer` qua `postMessage` với transfer list ở nền tảng hỗ trợ. |

**Chú ý:** “chỉ đọc” không đồng nghĩa “ổn định”. Một `ReadonlyMap` ở phía hàm nhận không ngăn nơi khác sửa `Map` gốc; hàm có thể quan sát dữ liệu từ các thời điểm khác nhau. Khi cần tính xác định, hãy yêu cầu **snapshot ổn định trong toàn bộ lời gọi**, không chỉ một interface có tên `Readonly`.

### Biến cục bộ mutable có bị cấm không?

Không. Ví dụ, một hàm `calculateTotal` có thể sử dụng `let total = 0` để cộng dồn rồi trả kết quả. Biến đó thuộc riêng một lời gọi, không bị bên ngoài truy cập; rủi ro bí danh thấp hơn nhiều so với cập nhật `globalTotal`, mảng dùng chung hoặc thuộc tính của một singleton. Với xử lý theo lô hoặc SIMD, thay đổi **buffer thuộc quyền sở hữu độc quyền** có thể hợp lý hơn tạo bản sao liên tục. Điều phải tường minh là **ranh giới tác dụng phụ**.

## 6. Ví dụ xuyên suốt: tính tổng đơn hàng từ snapshot không bị sửa ngầm

Giả sử dịch vụ nhận đơn hàng từ HTTP và bảng giá từ cache. Yêu cầu nghiệp vụ:

- Mỗi đơn có `orderId` và ít nhất một dòng `{ sku, quantity }`; `quantity` là số nguyên dương an toàn.
- Giá theo đơn vị **đồng Việt Nam (VND)**, là số nguyên không âm an toàn; không chấp nhận trùng `sku` trong bảng giá.
- Kết quả gồm các dòng thành tiền và tổng tiền; trả lỗi nếu thiếu giá hoặc phép nhân/cộng vượt miền số nguyên an toàn.
- **Bảng giá và số lượng được dùng trong một lần tính phải là snapshot ổn định**: request khác không thể sửa dữ liệu giữa chừng.

### 6.1. Các kiểu giá trị và bộ giải mã snapshot

Đoạn TypeScript sau tạo **object mới cho từng dòng**, đóng băng các object mới cùng mảng chứa chúng rồi mới trả cho phần nghiệp vụ. Nó không đóng băng object mà bên ngoài đang sở hữu.

```ts
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

type OrderLine = Readonly<{ sku: string; quantity: number }>;
type OrderSnapshot = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;
type PriceRow = Readonly<{ sku: string; unitPriceVnd: number }>;

type ReceiptLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;
type Receipt = Readonly<{
  orderId: string;
  lines: readonly ReceiptLine[];
  totalVnd: number;
}>;

function fail(error: string): Readonly<{ ok: false; error: string }> {
  return { ok: false, error };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseOrderSnapshot(raw: unknown): Result<OrderSnapshot> {
  if (!isRecord(raw)) return fail("Đơn hàng phải là bản ghi");
  const orderId = raw.orderId;
  if (typeof orderId !== "string" || orderId.trim() === "") {
    return fail("orderId phải là chuỗi không rỗng");
  }
  if (!Array.isArray(raw.lines) || raw.lines.length === 0) {
    return fail("lines phải là mảng không rỗng");
  }

  const lines: OrderLine[] = [];
  for (const item of raw.lines as unknown[]) {
    if (!isRecord(item)) return fail("Dòng hàng không phải bản ghi");
    const { sku, quantity } = item;
    if (typeof sku !== "string" || sku.trim() === "") {
      return fail("sku phải là chuỗi không rỗng");
    }
    if (typeof quantity !== "number" ||
        !Number.isSafeInteger(quantity) || quantity <= 0) {
      return fail("quantity phải là số nguyên dương an toàn");
    }
    lines.push(Object.freeze({ sku, quantity }));
  }

  return {
    ok: true,
    value: Object.freeze({ orderId, lines: Object.freeze(lines) }),
  };
}

function parsePriceSnapshot(raw: unknown): Result<readonly PriceRow[]> {
  if (!Array.isArray(raw)) return fail("Bảng giá phải là mảng");

  const seen = new Set<string>();
  const rows: PriceRow[] = [];
  for (const item of raw as unknown[]) {
    if (!isRecord(item)) return fail("Dòng bảng giá không phải bản ghi");
    const { sku, unitPriceVnd } = item;
    if (typeof sku !== "string" || sku.trim() === "") {
      return fail("Mã sản phẩm không hợp lệ");
    }
    if (typeof unitPriceVnd !== "number" ||
        !Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return fail("Đơn giá VND không hợp lệ");
    }
    if (seen.has(sku)) return fail(`Bảng giá trùng sku: ${sku}`);
    seen.add(sku);
    rows.push(Object.freeze({ sku, unitPriceVnd }));
  }
  return { ok: true, value: Object.freeze(rows) };
}
```

Hai hàm giải mã thực hiện bước xác thực ở ranh giới, đồng thời tách dữ liệu khỏi tham chiếu của bên ngoài. Trong phạm vi hợp đồng này, các bản ghi chỉ chứa chuỗi, số và các mảng/bản ghi mới đã đóng băng; vì vậy snapshot không có object mutable lồng sâu bị bỏ sót. Nếu bổ sung trường `metadata` là object, cần **mở rộng quy tắc sao chép và quyền sở hữu**, không được mặc nhiên giữ cùng giả định.

### 6.2. Hàm nghiệp vụ chỉ đọc snapshot và tạo kết quả mới

```ts
function calculateReceipt(
  order: OrderSnapshot,
  prices: readonly PriceRow[],
): Result<Receipt> {
  // Chỉ mục là trạng thái cục bộ, không bị chia sẻ ra ngoài.
  const priceBySku = new Map<string, number>();
  for (const row of prices) priceBySku.set(row.sku, row.unitPriceVnd);

  const lines: ReceiptLine[] = [];
  let totalVnd = 0;
  for (const line of order.lines) {
    const unitPriceVnd = priceBySku.get(line.sku);
    if (unitPriceVnd === undefined) {
      return fail(`Không có giá cho sku ${line.sku}`);
    }

    const amountVnd = line.quantity * unitPriceVnd;
    const nextTotal = totalVnd + amountVnd;
    if (!Number.isSafeInteger(amountVnd) ||
        !Number.isSafeInteger(nextTotal)) {
      return fail("Giá trị tiền vượt giới hạn số nguyên an toàn");
    }
    lines.push(Object.freeze({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd,
      amountVnd,
    }));
    totalVnd = nextTotal;
  }

  return {
    ok: true,
    value: Object.freeze({
      orderId: order.orderId,
      lines: Object.freeze(lines),
      totalVnd,
    }),
  };
}
```

`priceBySku`, `lines` và `totalVnd` là dữ liệu cục bộ của một lần tính, nên có thể thay đổi trong lúc xây dựng kết quả mà không tạo tác dụng phụ bên ngoài. Hàm không cập nhật `order`, không sửa bảng giá, không gọi cache và không lưu hóa đơn. **Tiền điều kiện:** hai tham số phải do bộ giải mã snapshot (hoặc cơ chế tương đương) tạo ra; riêng chữ ký `readonly` không tự bảo đảm caller không sửa dữ liệu gốc.

### 6.3. Chứng minh thay đổi của nguồn không làm đổi kết quả

```ts
const incomingOrder = {
  orderId: "DH-301",
  lines: [
    { sku: "SACH", quantity: 2 },
    { sku: "BUT", quantity: 1 },
  ],
};
const livePriceFeed = [
  { sku: "SACH", unitPriceVnd: 100000 },
  { sku: "BUT", unitPriceVnd: 5000 },
];

const orderResult = parseOrderSnapshot(incomingOrder);
const priceResult = parsePriceSnapshot(livePriceFeed);
if (!orderResult.ok || !priceResult.ok) {
  throw new Error("Không tạo được snapshot hợp lệ");
}

// Bên ngoài thay đổi dữ liệu sau khi chụp snapshot.
incomingOrder.lines[0].quantity = 99;
livePriceFeed[0].unitPriceVnd = 1;

const receipt = calculateReceipt(orderResult.value, priceResult.value);
if (!receipt.ok || receipt.value.totalVnd !== 205000) {
  throw new Error("Kết quả không đúng theo snapshot");
}
// 2 × 100000 + 1 × 5000 = 205000 VND.
```

Kết quả **205.000 VND** dùng dữ liệu ở thời điểm tạo snapshot, không phụ thuộc các sửa đổi sau đó ở `incomingOrder` và `livePriceFeed`. Nếu trực tiếp đưa mảng live vào hàm, một thay đổi hợp lệ của cache giữa hai bước xử lý có thể làm phép tính sử dụng các giá trị không cùng phiên bản.

Một snapshot giá ổn định trong một request vẫn chưa tự giải quyết bài toán giá thay đổi trong **thời gian đặt hàng**. Hệ thống thật có thể cần `priceVersion`, thời điểm hiệu lực, mã idempotency và transaction lưu hóa đơn; đó là chính sách nghiệp vụ/hạ tầng riêng, không được ngầm suy ra từ `Object.freeze`.

## 7. Tương tác bất đồng bộ: thay đổi có thể xảy ra giữa hai `await`

Ngay cả trong JavaScript không dùng nhiều luồng, code bất đồng bộ có thể nhìn thấy sự thay đổi của object dùng chung giữa các điểm tạm dừng:

```ts
const sharedPolicy = { discountPercent: 10 };

async function inspectPolicy(): Promise<[number, number]> {
  const before = sharedPolicy.discountPercent;
  await Promise.resolve();
  const after = sharedPolicy.discountPercent;
  return [before, after];
}

const pending = inspectPolicy();
sharedPolicy.discountPercent = 20;
// await pending trả về [10, 20] trong chuỗi thao tác minh họa này.
```

Không nhất thiết có *data race* đa luồng để gặp lỗi: chỉ cần một hàm tạm nhường quyền thực thi, bên khác đã có cơ hội sửa dữ liệu mà hàm định dùng nhất quán. Nếu xử lý cần chính sách cố định, hãy **đọc một snapshot trước `await`**, hoặc dùng hệ thống cung cấp phiên bản nhất quán.

```ts
async function priceWithStablePolicy(policy: Readonly<{ discountPercent: number }>) {
  const discountPercent = policy.discountPercent; // Chụp một giá trị nguyên thủy.
  await Promise.resolve();
  return 100000 * (100 - discountPercent) / 100;
}
```

Ở ví dụ trên, chỉ một `number` được chụp nên bản thân nó không chứa tham chiếu mutable. Nếu chính sách gồm danh sách mức giảm, bảng tỷ giá hoặc object lồng nhau, phải chụp **toàn bộ những trường cần đồng nhất**, không chỉ biến ngoài cùng.

Trong môi trường có worker hoặc luồng thực sự cùng sử dụng `SharedArrayBuffer`, còn phải có cơ chế đồng bộ thích hợp như `Atomics` hoặc thiết kế không chia sẻ vùng ghi; một `readonly` ở TypeScript không thay thế được những cơ chế này.

## 8. Bí danh ở typed array, bộ nhớ liên tục và ECS

Data-Oriented Design thường quan tâm đến vị trí dữ liệu trong bộ nhớ, tính cục bộ cache, vòng lặp xử lý theo lô và SIMD. Ở đây, **bí danh vẫn tồn tại nhưng có thể nằm ở cấp byte/buffer**, không chỉ ở object thông thường.

### 8.1. `subarray()` là view; `slice()` tạo bản sao dữ liệu

```ts
const positions = new Float32Array([10, 20, 30, 40]);

const view = positions.subarray(1, 3); // Dùng chung ArrayBuffer.
const copy = positions.slice(1, 3);    // Tạo vùng chứa dữ liệu mới.

view[0] = 99;
console.log(positions[1]); // 99, vì view là bí danh tới buffer.
console.log(copy[0]);      // 20, bản sao không bị đổi.
```

Tương tự, `new Float32Array(existing.buffer)` tạo một view trên buffer sẵn có; còn `new Float32Array(existing)` tạo một bản sao phần tử. Với các view có `byteOffset` hoặc chiều dài khác nhau, cần chú ý vùng nhớ **có thể chồng lấp một phần**; hai view không nhất thiết phải bằng nhau hoàn toàn mới gây ảnh hưởng lẫn nhau.

**Đừng dùng `Object.freeze` như cách bảo vệ chung cho typed array.** Trên JavaScript, đóng băng typed array có phần tử có thể ném lỗi; hơn nữa, đóng băng object giữ tham chiếu tới buffer cũng không làm byte trong buffer bất biến. Muốn snapshot, hãy sao chép phần dữ liệu cần thiết hoặc chuyển giao quyền sở hữu buffer rồi cam kết không ghi từ phía cũ.

### 8.2. ECS và truy cập đọc/ghi có chủ đích

Giả sử hệ thống mô phỏng có hai nhóm xử lý:

- `MovementSystem` đọc `Velocity`, ghi `Position`.
- `RenderSystem` đọc `Position` để dựng khung hình.

Nếu cả hai truy cập cùng các mảng thành phần, đó là quan hệ chia sẻ dữ liệu có ý nghĩa. Không cần cấm mọi thao tác ghi, nhưng phải quy định **thứ tự và giai đoạn**: cập nhật vị trí xong mới vẽ, hoặc render dùng snapshot vị trí của khung hình đã chốt. Nếu chạy song song, các hệ thống cần bộ lập lịch biết tập dữ liệu đọc/ghi, buffer kép (*double buffering*) hoặc cơ chế đồng bộ phù hợp.

```mermaid
flowchart LR
    P[Position tại frame n] --> M[MovementSystem]
    V[Velocity] --> M
    M --> Q[Position tại frame n+1]
    Q --> R[RenderSystem]
    R --> O[Khung hình được dựng]
```

**Nhận xét hiệu năng:** sao chép hàng triệu thành phần ở mỗi khung hình có thể rất tốn kém. Một hệ thống có quyền sở hữu rõ có thể ghi tại chỗ vào buffer độc quyền rồi xuất bản kết quả sau khi cập nhật, hoặc dùng hai buffer luân phiên. Với SIMD, các phép biến đổi trên mảng liên tục thuận lợi hơn khi biết vùng đầu vào và đầu ra có chồng lấp hay không. Không được giả định mọi đoạn code dùng typed array sẽ tự động được vector hóa; cần benchmark trên nền tảng mục tiêu.

## 9. Chọn chiến lược bất biến phù hợp với khối lượng dữ liệu

| Chiến lược | Khi đáng dùng | Đánh đổi và giới hạn |
| --- | --- | --- |
| Tạo bản ghi kết quả mới cho từng phép biến đổi | Dữ liệu nghiệp vụ vừa và nhỏ; ưu tiên khả năng suy luận | Có thể phát sinh thêm cấp phát. |
| Snapshot tại ranh giới I/O hoặc trước `await` | Cần tính nhất quán của một lượt xử lý | Tốn chi phí chụp snapshot; cần xác định thời điểm và phạm vi. |
| Sao chép chọn lọc các nhánh thay đổi | Cấu trúc lồng sâu, chỉ một phần nhỏ thay đổi | Cần kỷ luật để không sửa các phần vẫn chia sẻ. |
| Cấu trúc dữ liệu persistent | Nhiều phiên bản logic cần cùng tồn tại | Có overhead quản lý nút và truy cập; đánh giá với loại thao tác thực tế. |
| Mutation cục bộ trong một batch độc quyền | Xử lý khối dữ liệu lớn, vòng lặp nóng | Phải bảo vệ quyền sở hữu, không rò rỉ tham chiếu đang ghi ra ngoài. |
| Double buffering / snapshot theo frame | Mô phỏng, đồ họa hoặc xử lý theo chu kỳ | Tốn thêm một buffer; cần quy tắc xuất bản và đổi buffer rõ ràng. |
| Chuyển giao `ArrayBuffer` | Tách worker và tránh sao chép khi nền tảng hỗ trợ transfer | Buffer bên gửi có thể bị detach, không được tiếp tục dùng như trước. |

Đừng chọn deep-clone cho mọi lời gọi chỉ vì nó “an toàn”, cũng đừng chọn mutate-in-place chỉ vì nó “nhanh”. Hãy đo **working set, số object được cấp phát, thời gian sao chép, áp lực GC và chi phí cache miss**; sau đó so sánh với độ phức tạp của mô hình sở hữu. Đôi khi một snapshot nhỏ trước khi vào domain vừa dễ hiểu vừa đủ nhanh. Ở các vùng nóng, một buffer độc quyền có thể là lựa chọn đúng hơn.

## 10. Kiểm thử lỗi bí danh và tính ổn định

Để xác minh một hàm thực sự giữ ranh giới dữ liệu, không chỉ thử giá trị đầu ra bình thường. Cần thử **dữ liệu có bị sửa ngoài ý muốn hoặc thay đổi sau khi chụp snapshot không**.

| Ca kiểm thử | Điều muốn chứng minh |
| --- | --- |
| Truyền đơn hàng hợp lệ và chụp bản gốc | Hàm tính không làm đổi dữ liệu đầu vào. |
| Sau khi chụp snapshot, sửa số lượng ở object nguồn | Kết quả theo snapshot không đổi. |
| Sau khi chụp snapshot, sửa bảng giá trong cache | Một lần tính vẫn dùng phiên bản giá đã chốt. |
| Tạo bản sao nông rồi sửa thuộc tính lồng nhau | Kiểm thử phát hiện dữ liệu gốc vẫn bị ảnh hưởng, tránh giả định sai về spread. |
| Dùng `subarray()` rồi ghi qua view | Xác định rõ việc thay đổi buffer gốc. |
| Dùng `slice()` của typed array rồi ghi qua bản sao | Xác định dữ liệu gốc không đổi. |
| Gọi lại hàm với cùng snapshot và chính sách | Kết quả tương đương về giá trị, không phụ thuộc trạng thái ẩn. |
| Dữ liệu không hợp lệ, giá thiếu hoặc tràn số | Trả lỗi trước khi tác dụng phụ xảy ra. |
| Mô phỏng thay đổi giữa hai `await` | Hàm không vô tình đọc chính sách từ nhiều phiên bản. |

Trong JavaScript/TypeScript, có thể dùng `Object.freeze` trên **những bản ghi thuần do test sở hữu** để phát hiện một số thao tác sửa dữ liệu khi chạy ở strict mode. Nhưng cần phân biệt rõ: đây là **kỹ thuật kiểm thử/phòng vệ**, không thay thế thiết kế quyền sở hữu hay kiểm soát buffer đặc biệt.

### Dấu hiệu cần tìm khi rà soát code

- Một hàm nhận `Readonly<T>` nhưng trả lại trực tiếp một object lồng nhau từ đầu vào.
- Adapter đưa thẳng thực thể ORM hoặc `Map` từ cache cho logic nghiệp vụ.
- Có nhiều đường gọi `.push()`, `.sort()`, `.set()`, gán thuộc tính vào cùng object nhưng không nói rõ ai sở hữu.
- Bản sao chỉ dùng `{...obj}` hoặc `[...array]` trong khi phần tử vẫn là object mutable.
- Một hàm đọc cùng cấu hình trước và sau `await` mà không chụp snapshot.
- Nhiều typed-array view cùng dùng chung `ArrayBuffer` nhưng người viết tưởng là các mảng độc lập.
- Một ECS system ghi vào buffer mà system khác đang đọc, không có lịch đọc/ghi hoặc chốt frame.

## 11. Mẫu mô tả hợp đồng sở hữu dữ liệu

Khi thiết kế một API hoặc một bước trong pipeline xử lý, hãy ghi lại:

```text
Giá trị đầu vào và cấu trúc lồng nhau:
Nguồn dữ liệu (HTTP / cache / DB / buffer / system khác):
Trường nào có thể thay đổi và tại thời điểm nào:
Ai sở hữu dữ liệu và ai có quyền ghi:
Có được giữ tham chiếu sau lời gọi hay không:
Có chụp snapshot không? Khi nào, phạm vi nào, có gắn phiên bản không:
Các object và buffer có chia sẻ vùng nhớ không:
Hàm có thể sửa input không? Nếu có, vì sao và giới hạn nào:
Kết quả có tham chiếu ngược đến dữ liệu đầu vào không:
Đặc tính cần bảo đảm trước / sau await hoặc giữa các worker:
Chi phí bộ nhớ, cấp phát, sao chép và GC dự kiến:
Các ca kiểm thử bảo toàn input và chống alias ngoài ý muốn:
```

**Bài tập thực hành.** Một dịch vụ nhận `Cart` gồm `lines`, `shippingAddress` và `discountRules`. Dữ liệu đến từ cache và được hai yêu cầu xử lý đồng thời. Một hàm dùng `{ ...cart }` rồi sửa `copy.lines[0].quantity` và `copy.shippingAddress.city`; một hàm khác `await` trước khi tính chiết khấu từ `discountRules`. Hãy chỉ ra từng bí danh, viết các ca thử chứng minh dữ liệu gốc bị tác động hoặc có thể đổi trong lúc chờ, rồi thiết kế phiên bản mới với **snapshot hợp lệ ở ranh giới và hàm tính riêng**. Đo và thảo luận xem nên sao chép toàn bộ cart hay chỉ những nhánh mutable mà lời gọi sẽ cần. Nếu thay `lines` bằng typed array trong xử lý batch, hãy so sánh `.subarray()` với `.slice()` về quyền sở hữu dữ liệu.

Bất biến không chỉ là một từ khóa hay một lệnh đóng băng. Đó là **cam kết về quyền sở hữu và sự ổn định của dữ liệu qua các ranh giới xử lý**. Khi loại bỏ bí danh có thể ghi ngoài ý muốn, các hàm trở nên dễ suy luận, dễ kiểm thử và có thể thay đổi cách biểu diễn mà không phá hợp đồng nghiệp vụ. Còn trong những vòng lặp lớn, ECS, batch hoặc SIMD, mutation vẫn có thể phù hợp nếu buffer có chủ sở hữu rõ ràng, có thời điểm công bố kết quả và không bị chia sẻ bất ngờ.
