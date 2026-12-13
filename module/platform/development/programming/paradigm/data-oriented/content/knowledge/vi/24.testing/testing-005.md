# Kiểm thử bảo toàn số lượng, định danh và tổng giá trị

> **Chương:** Kiểm thử  
> **Module:** DATA_ORIENTED_PROGRAMMING — tư duy lập trình lấy dữ liệu làm trung tâm, biểu diễn rõ hợp đồng, giảm trạng thái biến đổi không cần thiết và tách xử lý khỏi mô hình dữ liệu. Bài học hướng dẫn dùng các bất biến bảo toàn để kiểm chứng biến đổi dữ liệu, bố trí SoA, xử lý theo lô, ECS, serialization và những tối ưu vòng lặp/SIMD khi chúng được áp dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bảo toàn số lượng**, **bảo toàn định danh** và **bảo toàn tổng giá trị**; giải thích vì sao một kiểm tra đơn lẻ không đủ.
2. Viết phương trình kiểm toán đúng theo semantics của từng phép biến đổi: ánh xạ 1–1, lọc, phân vùng, loại trùng, nhóm, tách và join.
3. Phân biệt **đếm bản ghi vật lý** với **đếm thực thể/sự kiện nghiệp vụ duy nhất**, kể cả khi input có nhiều lần phát lại.
4. Bảo toàn ID ổn định qua chuyển layout, sắp xếp, serialization và tái sử dụng slot ECS.
5. Tính tổng tiền, số lượng và các đại lượng cần chính xác bằng kiểu biểu diễn phù hợp; tránh lỗi tràn, làm tròn và cộng nhiều đơn vị khác nhau.
6. Xây dựng **oracle tham chiếu**, **correctness gate**, assertion và đối soát nhiều tầng trong TypeScript.
7. Thiết kế test dữ liệu nhỏ có kết quả biết trước, test trường hợp biên, test ngẫu nhiên và *metamorphic/property-based tests*.
8. Kiểm thử batch partition, retry, idempotency, transaction boundary và các tình huống xử lý một phần.
9. Đánh giá đúng đắn khi chuyển AoS↔SoA, dùng SIMD, cache, index hoặc parallel processing.
10. Phát hiện tình huống số lượng và tổng vẫn khớp nhưng dữ liệu bị đảo ID, nhân bản hoặc hoán đổi tiền giữa các bản ghi.
11. Xác định giới hạn của những phép đối soát: snapshot không nhất quán, dữ liệu đến trễ, đổi đơn vị hoặc biến đổi nghiệp vụ có chủ đích.
12. Gắn các invariant với telemetry, ngưỡng cảnh báo và quy trình xử lý lỗi để ngăn mất dữ liệu khi triển khai thực tế.

## 2. “Bảo toàn” là một hợp đồng, không phải quy tắc tất cả output phải bằng input

Giả sử một pipeline đọc 1.000 sự kiện rồi ghi kết quả vào storage. Một kiểm tra đơn giản:

```ts
if (output.length !== input.length) {
  throw new Error("Số bản ghi thay đổi");
}
```

có thể hợp lệ cho phép `map` một-một. Nhưng nó **sai yêu cầu** khi pipeline có chức năng lọc dữ liệu không hợp lệ, deduplicate, gộp nhiều dòng thành một nhóm hoặc tách một giao dịch thành nhiều ledger entries.

Cần xác định **phép biến đổi đang hứa hẹn bảo toàn cái gì**, trên tập nào và trong điều kiện nào.

### 2.1. Ba trục bất biến

| Trục | Câu hỏi | Một lỗi có thể phát hiện |
| --- | --- | --- |
| **Số lượng/cardinality** | Mỗi đầu vào đi về đâu? Có bao nhiêu đầu ra hợp lệ, loại bỏ, trùng hoặc lỗi? | Rơi mất bản ghi, xử lý lặp |
| **Định danh/identity** | Đầu ra nào xuất phát từ entity/event nào? ID có bị thay hoặc dùng lại sai không? | Đổi nhầm người dùng, sai khóa, duplicate |
| **Giá trị/value** | Tổng và giá trị theo từng ID, currency, bucket có đúng không? | Mất tiền, nhân đôi doanh thu, đảo amount |

Một pipeline đạt cả ba bất biến mới có cơ sở chứng minh đúng trong phạm vi hợp đồng. Và cả ba vẫn chưa kiểm tra mọi thứ: ordering, permission, timestamp, trạng thái, quan hệ và side effect có thể cần thêm invariant riêng.

### 2.2. Ví dụ hai lỗi vô hình nếu chỉ kiểm tra số lượng và tổng

Đầu vào:

| eventId | amountVnd |
| --- | ---: |
| A | 100 |
| B | 100 |

Đầu ra lỗi:

| eventId | amountVnd |
| --- | ---: |
| A | 100 |
| A | 100 |

Cả hai mảng đều có 2 dòng, tổng đều 200 VND, nhưng **B mất, A bị nhân đôi**.

Một lỗi khác:

| eventId | amountVnd đầu vào | amountVnd đầu ra |
| --- | ---: | ---: |
| A | 30 | 70 |
| B | 70 | 30 |

Số lượng, ID set và tổng đều khớp, nhưng **giá trị gắn với từng ID đã bị hoán đổi**. Vì vậy phải kiểm tra mapping theo ID, không chỉ so count, set hoặc checksum tổng.

## 3. Bảng hợp đồng bảo toàn theo phép biến đổi

Đặt `I` là tập/multiset đầu vào, `O` là đầu ra và `N(X)` là số bản ghi trong tập `X` theo cách đếm đã quy định.

| Phép biến đổi | Bất biến số lượng | Bất biến định danh | Bất biến giá trị |
| --- | --- | --- | --- |
| Map 1–1 | `N(O)=N(I)` | ID tương ứng từng dòng; không mất/trùng | Bằng nhau nếu phép map không đổi value |
| Sắp xếp | `N(O)=N(I)` | Multiset bản ghi/ID bằng nhau | Mỗi ID giữ value cũ |
| Lọc | `N(I)=N(pass)+N(reject)` | Mỗi input được phân loại đúng một lần | Tổng input = tổng pass + tổng reject nếu mọi giá trị đều hợp lệ và cùng đơn vị |
| Validate | `N(raw)=N(valid)+N(invalid)` | Có thể không lấy được ID từ invalid row | Chỉ tổng trên các row có tiền hợp lệ |
| Dedup | `N(rawValid)=N(unique)+N(replay)+N(conflict)` | Một event ID duy nhất ở output; conflict có chính sách | Tổng nghiệp vụ tính theo unique event, không theo số lần delivery |
| Group by key | `Σ group.count=N(accepted)` | Khóa nhóm không thay thế ID từng event | `Σ group.total=Σ accepted.amount` cùng currency/unit |
| Split 1→k | `N(out)=Σ k(input)` | Mỗi dòng con có parent/source ID | Tổng phần con = giá trị nguồn theo quy tắc |
| Join | Phụ thuộc key multiplicity | Khóa join phải hợp lệ/unique theo hợp đồng | Có thể nhân tổng nếu join 1→n |
| Serialize/deserialize | Số record giữ nguyên nếu giao thức 1–1 | ID round-trip đúng | Giá trị round-trip theo chính sách precision |
| AoS↔SoA | Active count giữ nguyên | Mapping ID↔slot đúng | Cột giữ value theo ID và numeric contract |
| ECS spawn/destroy | `N_after=N_before+spawn−destroy` với command thành công | Generation tránh handle cũ truy cập entity mới | Component liên quan đúng entity |
| Partition batch | `Σ N(partitions)=N(accepted)` nếu không overlap | Mỗi source ID thuộc đúng partition | Tổng mọi partition bằng tổng accepted |

**Đừng chọn phương trình theo cú pháp của code**. Chọn nó theo ý nghĩa nghiệp vụ của phép biến đổi.

### 3.1. Multiset khác set

Set chỉ ghi một lần mỗi giá trị; multiset còn giữ **bội số xuất hiện**. Nếu `input=[A,A,B]` và `output=[A,B,B]` thì set ID đều là `{A,B}`, nhưng multiset khác nhau.

Với phép sort, cần so multiset bản ghi; với dedup, phải đặt quy tắc unique/replay trước khi so. Nếu so hai `Set` một cách ngây thơ, lỗi duplicate có thể bị che mất.

### 3.2. “Input count” phải được định nghĩa

Một request có 1.000 JSON rows, trong đó 10 bản ghi lỗi và 50 delivery trùng:

- **Physical input count:** 1.000 lần xuất hiện.
- **Valid physical count:** 990.
- **Unique accepted event count:** Có thể 940 nếu 50 đều là replay hợp lệ và không có conflict.
- **Logical order count:** Có thể khác 940 vì một đơn hàng có nhiều event.

Không được dùng tên biến mơ hồ `count` cho cả bốn đại lượng nếu chúng có semantics khác nhau.

## 4. Ví dụ xuyên bài: xử lý sự kiện đơn hàng VND

Ta giả sử một hệ thống nhận message cho mỗi thay đổi phát sinh:

```ts
type OrderEvent = Readonly<{
  eventId: string;
  orderId: string;
  amountVnd: number;
}>;
```

Hợp đồng của ví dụ:

- `eventId` là khóa idempotency cho **một sự kiện nghiệp vụ**, phải duy nhất giữa các sự kiện thực sự khác nhau.
- `orderId` là định danh của đơn hàng; một `orderId` có thể xuất hiện ở nhiều sự kiện, nên không phải khóa dedup event.
- `amountVnd` là số nguyên VND không âm trong miền `Number.isSafeInteger`.
- Message trùng `eventId` với toàn bộ payload giống nhau là **replay**; không được ghi hai lần.
- Message trùng `eventId` nhưng khác `orderId` hoặc `amountVnd` là **identity conflict** và phải báo lỗi/tạm cách ly.
- Message thiếu/sai trường là **invalid**.
- Một batch có thể chứa dữ liệu không hợp lệ; ví dụ cho phép phân loại từng row, nhưng **chưa commit** kết quả nếu nghiệp vụ yêu cầu tính nguyên tử toàn batch.
- Tổng tiền trên các sự kiện accepted được tính chính xác bằng `bigint`; không tổng hợp số VND có nguy cơ tràn `number`.
- Kết quả accepted giữ nguyên `eventId` và giá trị từ message đầu tiên hợp lệ của event đó.

### 4.1. Một batch minh họa

| Index | eventId | orderId | amountVnd | Kết quả |
| ---: | --- | --- | ---: | --- |
| 0 | E-1 | O-10 | 120 | Accepted |
| 1 | E-2 | O-20 | 50 | Accepted |
| 2 | E-1 | O-10 | 120 | Replay |
| 3 | E-3 | O-30 | −5 | Invalid |
| 4 | E-2 | O-20 | 70 | Conflict |
| 5 | E-4 | O-20 | 30 | Accepted |

Phương trình:

\[
N_{\mathrm{raw}} = N_{\mathrm{accepted}} + N_{\mathrm{replay}}
+ N_{\mathrm{invalid}} + N_{\mathrm{conflict}}
\]

\[
6 = 3 + 1 + 1 + 1
\]

Tổng accepted là `120 + 50 + 30 = 200 VND`. Không cộng replay lần hai; không cộng row invalid; không tự chọn value mới ở dòng conflict.

### 4.2. Đâu là “nguồn sự thật” của count và tổng?

Trong quá trình phân loại, input raw là nguồn để kiểm tra mọi index đã được xử lý đúng một lần. Sau khi classification thành công, accepted list là nguồn của tổng nghiệp vụ trong batch. Sau khi commit storage, **tập event đã commit** là nguồn để đối soát end-to-end, với lưu ý retry và transaction status.

## 5. Identity phải ổn định qua từng bước

### 5.1. Identity khác vị trí

```ts
const input = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 50 },
  { eventId: "E-2", orderId: "O-2", amountVnd: 10 }
];

const sorted = [...input].sort(
  (a, b) => a.amountVnd - b.amountVnd
);
```

Sau sort, `sorted[0]` không còn là `input[0]`. Vì thế, dùng array index làm identity sẽ làm sai association. Dùng `eventId` hoặc một stable key theo hợp đồng.

### 5.2. Hai tầng ID khác nhau

- **eventId:** danh tính một event; dùng để deduplicate lần delivery.
- **orderId:** danh tính đơn hàng; nhiều event có thể thuộc cùng order.
- **sourceIndex:** vị trí một lần xuất hiện trong batch; chỉ dùng để audit lần xử lý này.
- **storage ID/primary key:** có thể là ID riêng của bản ghi lưu.
- **ECS entity handle:** thường là index + generation, không phải stable business ID.

Không tự thay một loại bằng loại khác vì chúng cùng được gọi là “ID”.

### 5.3. Chuẩn hóa ID là thay đổi hợp đồng

`"E-01"`, `"e-01"` và `" E-01 "` có được xem là cùng identity không? Chỉ nghiệp vụ và quy tắc ID trả lời được.

Trong ví dụ, ID không được có khoảng trắng ở hai đầu và được phân biệt chữ hoa/thường. Decoder **không tự trim** để tránh gộp hai định danh chưa được phép gộp.

Nếu domain yêu cầu Unicode normalization hoặc case folding, cần định nghĩa chính sách và kiểm thử collision trước khi rollout.

## 6. Tiền và tổng giá trị: số nguyên, BigInt và đơn vị

Một tổng được xem là “bảo toàn” chỉ khi các số có **cùng đơn vị, cùng miền và cùng cách làm tròn**.

### 6.1. Vì sao Number là chưa đủ cho mọi tổng?

```ts
const max = Number.MAX_SAFE_INTEGER;

console.log(max + 1 === max + 2); // true
```

`Number` trong JavaScript không biểu diễn chính xác mọi số nguyên lớn. Ngay cả khi mỗi event có `amountVnd` hợp lệ riêng lẻ, tổng của hàng triệu event có thể vượt miền số nguyên an toàn.

### 6.2. BigInt cho tổng nguyên chính xác

```ts
function sumVnd(
  rows: readonly OrderEvent[]
): bigint {
  let total = 0n;

  for (const row of rows) {
    if (
      !Number.isSafeInteger(row.amountVnd) ||
      row.amountVnd < 0
    ) {
      throw new RangeError("amountVnd không hợp lệ");
    }

    total += BigInt(row.amountVnd);
  }

  return total;
}
```

Hàm trên chuyển từng **số nguyên đã được xác thực** sang `bigint` trước khi cộng. Nếu giá trị nguồn đã bị làm tròn trước khi tới decoder, chuyển nó sang BigInt không phục hồi được độ chính xác đã mất.

### 6.3. BigInt và JSON

`JSON.stringify({ total: 100n })` ném lỗi theo semantics chuẩn nếu không có conversion phù hợp. Nếu truyền tổng qua JSON, có thể mã hóa decimal string:

```ts
const report = {
  totalVnd: 12345678901234567890n.toString()
};

const json = JSON.stringify(report);
// totalVnd đi qua wire dưới dạng chuỗi thập phân.
```

Decoder cần validate chuỗi decimal, giới hạn độ dài và đổi sang `BigInt`. Không tự cast sang `number` nếu cần chính xác.

### 6.4. Không cộng lẫn currency, đơn vị và dấu

`100 USD + 100 VND` không có một “tổng tiền” duy nhất nếu không có currency conversion policy. Tương tự, `amountVnd` và `amountCents` không cùng scale. Nếu đơn hàng có refund/surcharge, tổng tiền có thể có số âm và contract phải chỉ rõ dấu, cột debit/credit, điều kiện net/gross.

Ở những phần xử lý đa tiền tệ, nên dùng `Map<Currency, bigint>` thay vì một `bigint` chung và kiểm tra phép đổi tỷ giá/rounding theo nghiệp vụ.

### 6.5. Khi nào dùng tolerance?

Đối với số nguyên tiền, ID và count, yêu cầu thường là **bằng nhau chính xác**. Không nới tolerance để làm test pass.

Đối với simulation Float32, SIMD hoặc số thực đo lường, có thể cho phép:

\[
|a-b| \le \varepsilon_{\mathrm{abs}}
+ \varepsilon_{\mathrm{rel}} \max(|a|, |b|)
\]

Ngưỡng phải dựa trên miền, số bước và yêu cầu, không tùy tiện. Tolerances không được che việc bỏ sót một thực thể hay thay sai identity.

## 7. Decode và phân loại từng lần xuất hiện

Để kiểm thử đúng count, mỗi phần tử input phải được đặt vào **đúng một** nhóm kết quả.

### 7.1. Type kết quả phân loại

```ts
type Indexed<T> = Readonly<{
  sourceIndex: number;
  value: T;
}>;

type Issue = Readonly<{
  sourceIndex: number;
  code: "INVALID" | "REPLAY" | "CONFLICT";
  detail: string;
}>;

type Classification = Readonly<{
  inputCount: number;
  accepted: readonly Indexed<OrderEvent>[];
  invalid: readonly Issue[];
  replayed: readonly Issue[];
  conflicts: readonly Issue[];
}>;
```

`sourceIndex` là vị trí xuất hiện để audit batch; nó **không** phải business identity. `Issue` không nhất thiết có `eventId` vì input invalid có thể không có ID.

### 7.2. Decoder từ unknown

```ts
type ParseResult =
  | { ok: true; value: OrderEvent }
  | { ok: false; reason: string };

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 64 &&
    value.trim() === value;
}

function decodeEvent(input: unknown): ParseResult {
  if (!isRecord(input)) {
    return { ok: false, reason: "NOT_OBJECT" };
  }

  for (const key of [
    "eventId", "orderId", "amountVnd"
  ] as const) {
    if (!Object.prototype.hasOwnProperty.call(input, key)) {
      return {
        ok: false,
        reason: "MISSING_" + key
      };
    }
  }

  if (!validId(input.eventId)) {
    return { ok: false, reason: "INVALID_eventId" };
  }

  if (!validId(input.orderId)) {
    return { ok: false, reason: "INVALID_orderId" };
  }

  if (
    typeof input.amountVnd !== "number" ||
    !Number.isSafeInteger(input.amountVnd) ||
    input.amountVnd < 0
  ) {
    return { ok: false, reason: "INVALID_amountVnd" };
  }

  return {
    ok: true,
    value: {
      eventId: input.eventId,
      orderId: input.orderId,
      amountVnd: input.amountVnd
    }
  };
}
```

Decoder được thiết kế cho object từ JSON parser hoặc nguồn dữ liệu record thông thường, không nhằm thực thi an toàn các object JavaScript có getter tùy ý gây side effect. Trong production, cần giới hạn payload bytes/nesting, kiểm soát loại object và thuộc tính nguy hiểm, đồng thời xử lý ngoại lệ parser. TypeScript type assertion không thay runtime validation.

### 7.3. Dedup theo sự kiện, không theo đơn hàng

```ts
function sameEvent(
  left: OrderEvent,
  right: OrderEvent
): boolean {
  return left.eventId === right.eventId &&
    left.orderId === right.orderId &&
    left.amountVnd === right.amountVnd;
}

function classifyBatch(
  input: readonly unknown[]
): Classification {
  const accepted: Indexed<OrderEvent>[] = [];
  const invalid: Issue[] = [];
  const replayed: Issue[] = [];
  const conflicts: Issue[] = [];
  const seen = new Map<string, OrderEvent>();

  for (let index = 0; index < input.length; index++) {
    const parsed = decodeEvent(input[index]);

    if (!parsed.ok) {
      invalid.push({
        sourceIndex: index,
        code: "INVALID",
        detail: parsed.reason
      });
      continue;
    }

    const event = parsed.value;
    const previous = seen.get(event.eventId);

    if (previous === undefined) {
      seen.set(event.eventId, event);
      accepted.push({ sourceIndex: index, value: event });
      continue;
    }

    if (sameEvent(previous, event)) {
      replayed.push({
        sourceIndex: index,
        code: "REPLAY",
        detail: "Same eventId and payload"
      });
    } else {
      conflicts.push({
        sourceIndex: index,
        code: "CONFLICT",
        detail: "Same eventId with different payload"
      });
    }
  }

  return {
    inputCount: input.length,
    accepted,
    invalid,
    replayed,
    conflicts
  };
}
```

Chính sách ở đây chọn **first valid occurrence** làm accepted trong một batch; replay sau đó không tạo record mới. Nếu conflict xuất hiện, sản phẩm có thể yêu cầu quarantine hoặc từ chối toàn batch, không được mặc định tiếp tục commit accepted.

### 7.4. Ví dụ chạy

```ts
const inputRows: unknown[] = [
  { eventId: "E-1", orderId: "O-10", amountVnd: 120 },
  { eventId: "E-2", orderId: "O-20", amountVnd: 50 },
  { eventId: "E-1", orderId: "O-10", amountVnd: 120 },
  { eventId: "E-3", orderId: "O-30", amountVnd: -5 },
  { eventId: "E-2", orderId: "O-20", amountVnd: 70 },
  { eventId: "E-4", orderId: "O-20", amountVnd: 30 }
];

const classified = classifyBatch(inputRows);

console.log({
  input: classified.inputCount,
  accepted: classified.accepted.length,
  replayed: classified.replayed.length,
  invalid: classified.invalid.length,
  conflicts: classified.conflicts.length
});
// { input: 6, accepted: 3, replayed: 1,
//   invalid: 1, conflicts: 1 }
```

## 8. Assertion bảo toàn số lượng ở tầng classification

Một assertion mạnh hơn so các độ dài là kiểm tra **từng vị trí input xuất hiện đúng một lần** trong các nhóm.

```ts
function assertPartitionComplete(
  result: Classification
): void {
  const indices = [
    ...result.accepted.map((item) => item.sourceIndex),
    ...result.invalid.map((item) => item.sourceIndex),
    ...result.replayed.map((item) => item.sourceIndex),
    ...result.conflicts.map((item) => item.sourceIndex)
  ];

  if (indices.length !== result.inputCount) {
    throw new Error("Count conservation failed");
  }

  const visited = new Set<number>();

  for (const index of indices) {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= result.inputCount ||
      visited.has(index)
    ) {
      throw new Error("Missing, duplicate or invalid index");
    }
    visited.add(index);
  }

  if (visited.size !== result.inputCount) {
    throw new Error("Input index not accounted for");
  }
}
```

Điều kiện `indices.length === inputCount` cùng việc kiểm tra mọi index hợp lệ và duy nhất chứng minh mỗi vị trí từ `0` đến `inputCount−1` được phân loại đúng một lần.

### 8.1. Vì sao phải kiểm tra cả index?

Giả sử một implementation vô tình phân loại index 4 hai lần và bỏ qua index 5. Tổng độ dài các nhóm vẫn có thể là 6. Kiểm tra `Set` của sourceIndex bắt được lỗi.

### 8.2. Hợp đồng không cho phép overlap

Phương trình số lượng chỉ đúng nếu `accepted`, `invalid`, `replayed` và `conflicts` là các nhóm **loại trừ nhau và phủ hết input**.

Nếu một message vừa có lỗi schema vừa trùng ID, ví dụ này phân loại nó vào invalid trước. Hệ thống khác có thể ghi nhiều chẩn đoán cho cùng row, nhưng khi đó **diagnostic count** không phải partition count và không được cộng như nhóm loại trừ.

### 8.3. Kiểm tra eventId accepted là duy nhất

```ts
function assertUniqueAcceptedIds(
  accepted: readonly Indexed<OrderEvent>[]
): void {
  const ids = new Set<string>();

  for (const entry of accepted) {
    const id = entry.value.eventId;

    if (ids.has(id)) {
      throw new Error("Duplicate accepted eventId: " + id);
    }
    ids.add(id);
  }
}
```

`orderId` có thể lặp vì một đơn hàng có nhiều event. Đặt unique constraint sai trường là lỗi nghiệp vụ, không chỉ lỗi test.

## 9. Kiểm thử phép biến đổi 1–1: count, ID và giá trị theo ID

Khi một phép biến đổi chỉ thay **layout** hoặc tạo một record khác nhưng không thay dữ liệu nghiệp vụ, cần so từng event.

### 9.1. Hàm assertion độc lập với thứ tự

```ts
function assertSameEvents(
  input: readonly OrderEvent[],
  output: readonly OrderEvent[]
): void {
  if (input.length !== output.length) {
    throw new Error("Record count changed");
  }

  const byId = new Map<string, OrderEvent>();

  for (const record of input) {
    if (byId.has(record.eventId)) {
      throw new Error("Input has duplicate eventId");
    }
    byId.set(record.eventId, record);
  }

  const seenOutput = new Set<string>();

  for (const record of output) {
    if (seenOutput.has(record.eventId)) {
      throw new Error("Output duplicated eventId");
    }
    seenOutput.add(record.eventId);

    const before = byId.get(record.eventId);

    if (before === undefined) {
      throw new Error("Output contains unknown ID");
    }

    if (
      before.orderId !== record.orderId ||
      before.amountVnd !== record.amountVnd
    ) {
      throw new Error(
        "Value changed for eventId " + record.eventId
      );
    }
  }

  if (seenOutput.size !== byId.size) {
    throw new Error("Missing output event");
  }
}
```

Hàm này kiểm tra:

- Cardinality.
- Không có duplicate ID ở input hoặc output.
- Không có ID mới ngoài hợp đồng.
- Mỗi ID còn gắn cùng `orderId` và `amountVnd`.
- Không yêu cầu thứ tự mảng giữ nguyên.

Nếu phép biến đổi cho phép thay đổi một trường, hãy thay assertion bằng invariant thích hợp; không bỏ luôn kiểm tra identity.

### 9.2. Kiểm tra tổng là một lớp bổ sung

```ts
const acceptedEvents = classified.accepted.map(
  (entry) => entry.value
);

assertPartitionComplete(classified);
assertUniqueAcceptedIds(classified.accepted);

const totalVnd = sumVnd(acceptedEvents);

if (totalVnd !== 200n) {
  throw new Error("Total VND mismatch");
}
```

Trong ví dụ còn một conflict. Code trên chỉ **đối soát kết quả phân loại trong bộ nhớ**, chưa phải quyết định cho phép commit partial result. Một production pipeline có thể chặn commit khi `conflicts.length > 0` hoặc khi có invalid tùy contract.

### 9.3. Count + tổng không chứng minh identity

Có thể hai bản ghi bị hoán đổi amount mà tổng không đổi. Vì vậy `assertSameEvents` kiểm tra **giá trị theo ID**; tổng chỉ bổ sung một góc nhìn aggregate hữu ích cho dashboard và reconciliation.


## 10. Group by: số nhóm giảm nhưng tổng phải đối soát

Một pipeline tính tổng VND theo `orderId`. Vì nhiều event có thể thuộc một order, số nhóm có thể nhỏ hơn số event.

### 10.1. Hai phương trình kiểm toán

Với những event accepted đã validate và deduplicate:

\[
\sum_{g \in G} g.\mathrm{count}=N_{\mathrm{accepted}}
\]

\[
\sum_{g \in G}g.\mathrm{totalVnd}
=\sum_{e \in E_{\mathrm{accepted}}}e.\mathrm{amountVnd}
\]

Nếu mỗi event thuộc đúng một group, mỗi `eventId` phải xuất hiện đúng một lần trong tập provenance các group.

### 10.2. Code group và lưu provenance

```ts
type OrderGroup = Readonly<{
  orderId: string;
  count: number;
  totalVnd: bigint;
  eventIds: readonly string[];
}>;

function groupByOrder(
  rows: readonly OrderEvent[]
): OrderGroup[] {
  const groups = new Map<string, {
    count: number;
    totalVnd: bigint;
    eventIds: string[];
  }>();

  for (const row of rows) {
    const current = groups.get(row.orderId);

    if (current === undefined) {
      groups.set(row.orderId, {
        count: 1,
        totalVnd: BigInt(row.amountVnd),
        eventIds: [row.eventId]
      });
    } else {
      current.count += 1;
      current.totalVnd += BigInt(row.amountVnd);
      current.eventIds.push(row.eventId);
    }
  }

  return [...groups.entries()].map(([orderId, g]) => ({
    orderId,
    count: g.count,
    totalVnd: g.totalVnd,
    eventIds: [...g.eventIds]
  }));
}
```

Hàm giả định input hợp lệ và mỗi event ID duy nhất. Nó không tự thực hiện dedup: nếu đầu vào chứa replay thì group vẫn cộng replay. Bảo đảm precondition bằng decoder/pipeline hoặc kiểm tra tại boundary.

### 10.3. Audit từng nhóm và toàn batch

```ts
function assertGroupsMatch(
  source: readonly OrderEvent[],
  groups: readonly OrderGroup[]
): void {
  const byId = new Map<string, OrderEvent>();

  for (const item of source) {
    if (byId.has(item.eventId)) {
      throw new Error("Source contains duplicate eventId");
    }
    byId.set(item.eventId, item);
  }

  const groupKeys = new Set<string>();
  const visited = new Set<string>();
  let totalCount = 0;
  let totalVnd = 0n;

  for (const group of groups) {
    if (groupKeys.has(group.orderId)) {
      throw new Error("Duplicate order group");
    }
    groupKeys.add(group.orderId);

    if (group.count !== group.eventIds.length) {
      throw new Error("Group count mismatch");
    }

    let expectedGroupTotal = 0n;

    for (const id of group.eventIds) {
      if (visited.has(id)) {
        throw new Error("Event belongs to multiple groups");
      }
      visited.add(id);

      const event = byId.get(id);

      if (event === undefined ||
          event.orderId !== group.orderId) {
        throw new Error("Invalid group provenance");
      }
      expectedGroupTotal += BigInt(event.amountVnd);
    }

    if (expectedGroupTotal !== group.totalVnd) {
      throw new Error("Wrong total for group");
    }

    totalCount += group.count;
    totalVnd += group.totalVnd;
  }

  if (
    totalCount !== source.length ||
    visited.size !== byId.size ||
    totalVnd !== sumVnd(source)
  ) {
    throw new Error("Group conservation failed");
  }
}
```

Đây là oracle hữu ích trên fixture nhỏ. Với hệ thống rất lớn, giữ toàn bộ `eventIds` trong mỗi group có thể tạo memory pressure; production có thể sử dụng unique constraint, durable event log, chỉ số theo group và kiểm toán mẫu để giảm tài nguyên. Checksum hoặc hash chỉ hỗ trợ phát hiện khác biệt, không thay bằng chứng per-ID.

## 11. Filter và invalid data: chỉ cộng các giá trị có nghĩa

### 11.1. Một input invalid có thể không có amount để cộng

Nếu row có `amountVnd="unknown"`, biểu thức “tổng amount của raw input” không xác định theo domain contract. Không nên buộc:

\[
\sum raw.amount = \sum valid.amount + \sum invalid.amount
\]

khi phía invalid không có amount hợp lệ.

Thay vào đó:

- Đối soát **mọi lần xuất hiện** bằng sourceIndex partition.
- Đối soát **giá trị tiền** trên các row đã validate.
- Giữ error receipt để xác định dữ liệu đã bị từ chối.
- Nếu cần tổng trước khi validate, lấy từ nguồn upstream có hợp đồng riêng, không ép chuỗi lỗi thành số 0.

### 11.2. Filter không được làm biến mất lỗi

```ts
const quietlyFiltered = inputRows.filter(
  (raw) => decodeEvent(raw).ok
);
```

Đoạn này có thể hữu ích cho thao tác đơn giản, nhưng không cung cấp lý do/tọa độ của row bị bỏ. Trong pipeline cần audit, dùng classification result có `invalid` và `sourceIndex`, log metadata đã làm sạch, hoặc lưu vào quarantine với chính sách retention.

### 11.3. Mỗi row lỗi chỉ thuộc một nhóm partition

Một row có thể đồng thời sai schema và có ID trùng. Trong ví dụ, decoder chạy trước nên nó thuộc `invalid`, không thuộc `replayed`. Nếu hệ thống lưu nhiều chẩn đoán cho cùng row, **diagnostic count** có thể lớn hơn số row lỗi; không cộng diagnostic count như một partition.

### 11.4. Atomic và partial batch khác nhau

- **Atomic:** nếu một row lỗi, toàn batch chưa được commit; classification chỉ hỗ trợ xác định nguyên nhân.
- **Partial:** commit riêng các row accepted, giữ receipt cho invalid/conflict và kết quả retry. Khi đó `accepted.length` và `committed.length` có thể khác nhau.

Không lấy `accepted` trong memory làm bằng chứng đã ghi thành công vào storage.

## 12. Tách một giá trị thành nhiều dòng: tổng giữ nguyên, count thay đổi

Nếu một khoản 100 đơn vị tiền nhỏ nhất được chia cho ba người, output cần có ba dòng, không phải một.

### 12.1. Phân bổ remainder không làm mất tiền

Với nguồn `A` là số nguyên không âm và `k` recipient:

\[
A=\sum_{i=1}^{k} allocation_i
\]

Đặt `q=floor(A/k)` và `r=A mod k`. Phân bổ `q+1` cho `r` recipient đầu theo thứ tự đã công bố, còn lại `q`. Kết quả không phụ thuộc vào sai số floating-point.

### 12.2. TypeScript với BigInt

```ts
type Allocation = Readonly<{
  parentEventId: string;
  recipientId: string;
  amountMinor: bigint;
}>;

function allocateEvenly(
  parentEventId: string,
  amountMinor: bigint,
  recipientIds: readonly string[]
): Allocation[] {
  if (
    !validId(parentEventId) ||
    amountMinor < 0n ||
    recipientIds.length === 0 ||
    !recipientIds.every(validId) ||
    new Set(recipientIds).size !== recipientIds.length
  ) {
    throw new RangeError("Invalid allocation input");
  }

  const k = BigInt(recipientIds.length);
  const base = amountMinor / k;
  const remainder = amountMinor % k;

  return recipientIds.map((recipientId, index) => ({
    parentEventId,
    recipientId,
    amountMinor: base +
      (BigInt(index) < remainder ? 1n : 0n)
  }));
}
```

```ts
const allocations = allocateEvenly(
  "E-100",
  100n,
  ["R-A", "R-B", "R-C"]
);

const amounts = allocations.map((a) => a.amountMinor);
// [34n, 33n, 33n]

const total = allocations.reduce(
  (sum, row) => sum + row.amountMinor,
  0n
);

if (total !== 100n) {
  throw new Error("Allocation lost money");
}
```

Đồng thời kiểm tra:

- Mỗi recipient ID duy nhất nếu hợp đồng yêu cầu.
- Mỗi output giữ `parentEventId` để truy về nguồn.
- Output count bằng số recipient đã validate.
- Mỗi khoản không âm.
- Tổng đúng tuyệt đối.
- Phần dư được cấp deterministic, không đổi qua retry.

### 12.3. Ledger hai vế có bất biến khác

Một chuyển tiền có thể tạo debit âm và credit dương. Với double-entry bookkeeping, một invariant thường là:

\[
\sum_{\mathrm{entries}} signedAmount=0
\]

Không nhầm **net signed total** bằng 0 với **gross transferred amount** khác 0. Một test đúng phải nêu rõ tổng nào cần bảo toàn.

## 13. Join: fan-out có thể nhân count và tổng

Giả sử một order có giá trị 100 VND và hai tag.

**Orders**

| orderId | amountVnd |
| --- | ---: |
| O-1 | 100 |

**Tags**

| orderId | tag |
| --- | --- |
| O-1 | priority |
| O-1 | campaign |

Một inner join tạo hai dòng cùng có `amountVnd=100`. `SUM(amountVnd)` sau join có thể thành 200 dù order chỉ 100.

### 13.1. Công thức cardinality

Nếu `m(k)` là số dòng bên phải khớp khóa `k`:

\[
N_{\mathrm{innerJoin}}=\sum_{\mathrm{leftRow}\ l} m(l.key)
\]

Vì vậy output count không nhất thiết bằng left count. Nếu join phải 1–1, cần test uniqueness của key bên phải và foreign-key constraints.

### 13.2. SQL tránh nhân số tiền khi chỉ cần kiểm tra có tag

```sql
SELECT COALESCE(SUM(o.amount_vnd), 0) AS total_vnd
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag = 'campaign'
);
```

Semijoin/`EXISTS` giữ mỗi order một lần khi chỉ cần điều kiện tồn tại tag. Không dùng `SUM(DISTINCT amount_vnd)` để sửa lỗi: hai order khác nhau cùng amount có thể bị cộng thành một.

### 13.3. Kiểm thử quan hệ trước khi tổng hợp

- Kiểm tra orphan records và khóa ngoại sai.
- Kiểm tra multiplicity theo domain (1–1, 1–n, n–m).
- Đảm bảo mỗi output có provenance liên kết tới source.
- Nếu muốn tổng theo order, aggregate trước join hoặc xác định distinct order IDs đúng cách.
- Không gán một mức tolerance tiền để che lỗi nhân hàng.

## 14. SoA: mỗi cột phải theo đúng ID và active count

AoS lưu một object/event; SoA lưu từng field trong những mảng riêng. Chuyển layout không được làm sai mapping ID→value.

### 14.1. Type của cột

```ts
type EventColumns = Readonly<{
  eventIds: readonly string[];
  orderIds: readonly string[];
  amountsVnd: Float64Array;
  count: number;
}>;

function toColumns(
  rows: readonly OrderEvent[]
): EventColumns {
  const eventIds: string[] = [];
  const orderIds: string[] = [];
  const amountsVnd = new Float64Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];

    if (
      !Number.isSafeInteger(row.amountVnd) ||
      row.amountVnd < 0
    ) {
      throw new RangeError("Invalid amount");
    }

    eventIds.push(row.eventId);
    orderIds.push(row.orderId);
    amountsVnd[i] = row.amountVnd;
  }

  return {
    eventIds,
    orderIds,
    amountsVnd,
    count: rows.length
  };
}
```

Mọi số nguyên trong miền `Number.isSafeInteger` biểu diễn chính xác bằng Float64. Nếu đổi sang `Float32Array`, một số nguyên lớn có thể bị làm tròn; với tiền tệ, cần kiểm tra numeric contract.

### 14.2. Decoder về AoS

```ts
function fromColumns(
  data: EventColumns
): OrderEvent[] {
  if (
    !Number.isSafeInteger(data.count) ||
    data.count < 0 ||
    data.count > data.eventIds.length ||
    data.count > data.orderIds.length ||
    data.count > data.amountsVnd.length
  ) {
    throw new RangeError("Invalid active count");
  }

  const rows: OrderEvent[] = [];

  for (let i = 0; i < data.count; i++) {
    rows.push({
      eventId: data.eventIds[i],
      orderId: data.orderIds[i],
      amountVnd: data.amountsVnd[i]
    });
  }

  return rows;
}
```

### 14.3. Round-trip kiểm cả mapping

```ts
const examples: OrderEvent[] = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
  { eventId: "E-2", orderId: "O-2", amountVnd: 40 }
];

assertSameEvents(
  examples,
  fromColumns(toColumns(examples))
);
```

Nếu sort riêng `amountsVnd` mà không áp dụng cùng permutation lên `eventIds` và `orderIds`, tổng và count không đổi nhưng amount sẽ gắn nhầm event. `assertSameEvents` phát hiện lỗi.

### 14.4. Capacity khác số phần tử hoạt động

Store có capacity 10.000 nhưng active count 6.000 phải chỉ serialize/aggregate 6.000 row. Duyệt toàn capacity có thể đọc padding hoặc slot đã delete. Đảm bảo:

- `0 <= count <= capacity` ở mọi cột.
- Cột có vị trí/row mapping nhất quán.
- Delete/swap-remove cập nhật ID và tất cả component columns.
- Không dùng raw index làm identity ổn định.
- Không giữ stale view khi buffer grow/reuse.

## 15. ECS: số entity thay đổi theo spawn/destroy đã commit

Trong ECS có nhiều loại count:

- Tổng entity còn sống.
- Entity có `Position`.
- Entity có cả `Position` và `Velocity`.
- Tổng component instances.
- Số row trong archetype.
- Số slot của free list.
- Số entity đã từng được spawn.

Không so những đại lượng này như cùng một thứ.

### 15.1. Bất biến spawn/destroy

\[
N_{\mathrm{after}}
= N_{\mathrm{before}}
+ N_{\mathrm{spawnCommitted}}
- N_{\mathrm{destroyCommitted}}
\]

Nếu destroy trùng hoặc spawn bị reject, chỉ tính command **thành công**. Command trong queue chưa commit không được cộng trước vào live entity count.

### 15.2. Handle index + generation

```text
T1: entity A = (index=12, generation=4)
T2: destroy A, cleanup component
T3: slot 12 vào free list
T4: entity B = (index=12, generation=5)

Handle A cũ không hợp lệ với B.
```

Test:

1. Spawn A và ghi component.
2. Destroy A, kiểm tra count giảm đúng.
3. Spawn B có thể reuse slot A.
4. Generation B phải khác A.
5. Handle A không được đọc component B.
6. B không thừa kế value/component của A.
7. Count từng component phù hợp entity membership.

### 15.3. Chuyển archetype không spawn entity mới

Nếu thêm component khiến entity chuyển từ archetype A sang B:

\[
N_A'=N_A-1,\quad N_B'=N_B+1
\]

Tổng entity không đổi. Mỗi ID và mọi component được giữ phải đi cùng entity. Đây là test identity quan trọng với storage dùng swap-remove.

### 15.4. Deferred commands

Khi ECS áp structural commands ở cuối frame:

- Test count trước và sau commit riêng.
- Kiểm tra thứ tự áp dụng command.
- Định nghĩa xử lý spawn rồi destroy trong cùng frame.
- Không áp dụng hai lần command khi retry/replay.
- Chặn stale handle sau recycle.

## 16. Serialization: round-trip theo domain contract

Một phép encode/decode phải được kiểm tra không chỉ trên số record mà cả ID, value, version và miền số.

```ts
function encodeEventsJson(
  rows: readonly OrderEvent[]
): string {
  return JSON.stringify({
    schemaVersion: 1,
    rows
  });
}

function decodeEventsJson(
  encoded: string
): OrderEvent[] {
  const parsed: unknown = JSON.parse(encoded);

  if (
    !isRecord(parsed) ||
    parsed.schemaVersion !== 1 ||
    !Array.isArray(parsed.rows)
  ) {
    throw new Error("Invalid or unsupported envelope");
  }

  return parsed.rows.map((raw, index) => {
    const result = decodeEvent(raw);

    if (!result.ok) {
      throw new Error(
        "Invalid row " + index + ": " + result.reason
      );
    }

    return result.value;
  });
}
```

```ts
const original: OrderEvent[] = [
  { eventId: "E-1", orderId: "O-1", amountVnd: 10 },
  { eventId: "E-2", orderId: "O-1", amountVnd: 20 }
];

assertSameEvents(
  original,
  decodeEventsJson(encodeEventsJson(original))
);
```

### 16.1. Trường hợp lỗi cần có

- Unknown schema version.
- Missing/null/invalid ID.
- Amount không phải số nguyên an toàn.
- Duplicate event ID.
- Unicode normalization làm đổi ID.
- Giao thức binary thiếu bytes hoặc sai length prefix.
- Decoder bỏ qua trailing record/bytes trái hợp đồng.
- Sort/reordering khi protocol yêu cầu giữ thứ tự.
- Numeric narrowing Float64→Float32 gây sai tiền.

### 16.2. BigInt cần wire representation riêng

Nếu chuyển amount thành `bigint` trong domain, `JSON.stringify` không mặc định serialize BigInt. Định nghĩa decimal string và decoder có giới hạn độ dài, miền và định dạng, thay vì mất precision khi cast sang `number`.

### 16.3. Schema evolution có thể đổi nghĩa giá trị

Đổi `amountVnd` sang một field khác theo scale/currency mới không được so số thô một cách mù quáng. Chuẩn hóa về cùng **đơn vị nghiệp vụ** rồi đối soát; nếu conversion làm tròn, cần quy tắc rounding và residual riêng.


## 17. Batch và partition: kiểm tra không mất/trùng khi chia nhỏ

Một batch lớn có thể được chia thành các chunk để xử lý tuần tự hoặc song song. Phép chia hợp lệ cần phủ hết **vị trí** đầu vào mà không lặp vị trí.

### 17.1. Hàm partition theo kích thước

```ts
function partitionBySize<T>(
  input: readonly T[],
  size: number
): T[][] {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError("Invalid batch size");
  }

  const batches: T[][] = [];

  for (let i = 0; i < input.length; i += size) {
    batches.push(input.slice(i, i + size));
  }

  return batches;
}
```

Nếu input đã có eventId duy nhất, có thể kiểm tra:

```ts
function assertPartitionedEvents(
  input: readonly OrderEvent[],
  batches: readonly (readonly OrderEvent[])[]
): void {
  const flattened = batches.flat();
  assertSameEvents(input, flattened);

  const total = batches.reduce(
    (sum, batch) => sum + sumVnd(batch),
    0n
  );

  if (total !== sumVnd(input)) {
    throw new Error("Partition amount mismatch");
  }
}
```

Với raw input có duplicate delivery, không dùng `assertSameEvents` vì nó yêu cầu unique eventId. Hãy so occurrence IDs/source indices hoặc multiset các lần xuất hiện trước khi dedup.

### 17.2. Batch size không được làm đổi business total

Chạy cùng logical events với size 1, 3, 8, 16, 1.000 rồi ghép kết quả:

- Accepted ID set/multiset phải giống nhau.
- Mỗi ID có cùng value.
- Tổng chính xác bằng nhau.
- Mọi phần tử cuối (*tail*) vẫn được xử lý.
- Nếu có lỗi, receipt phản ánh đúng row và trạng thái.

Nếu dedup theo batch độc lập, hai batch chứa cùng `eventId` có thể cùng accept. **Local dedup không thay global idempotency.**

### 17.3. Input count không đồng nghĩa commit count

Một hệ thống có thể nhận 1.000 deliveries nhưng chỉ commit 940 unique events, 50 replay và 10 invalid. Công thức audit phải có các nhóm được định nghĩa, không chỉ so `received.length===stored.length`.

## 18. Retry, transaction và lưu sự kiện không trùng

Đường đi của một event:

```text
RECEIVED → VALIDATED → CLASSIFIED
        → PERSIST_ATTEMPTED → COMMITTED → ACKED
```

Không được tính `validated` như `committed`. Một worker có thể commit thành công rồi crash trước ACK; broker phát lại là bình thường nếu theo at-least-once delivery.

### 18.1. Global idempotency key

Một bảng PostgreSQL minh họa:

```sql
CREATE TABLE processed_order_events (
    event_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL
        CHECK (amount_vnd >= 0)
);
```

```sql
INSERT INTO processed_order_events (
    event_id, order_id, amount_vnd
)
VALUES ($1, $2, $3)
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;
```

- Trả một row: insert mới thành công trong transaction, cần commit trước ACK.
- Trả rỗng: đọc bản ghi đã có và so payload; giống nhau là replay, khác nhau là conflict.
- Cần unique constraint để chặn race giữa hai worker.
- Những side effects khác (event publish, external API) cần idempotency/outbox riêng.

### 18.2. Check-then-insert có race

```text
Worker A: SELECT E-1 chưa có
Worker B: SELECT E-1 chưa có
Worker A: INSERT E-1
Worker B: INSERT E-1
```

Một `Set` trong process hoặc bước SELECT rồi INSERT tách rời không tự đảm bảo unique dưới concurrency. Database constraint và transaction semantics phải là nguồn bảo vệ cuối cùng hoặc cần cơ chế phân tán tương đương.

### 18.3. At-least-once delivery khác exactly-once effect

Phân biệt metrics:

- `receivedAttempts`: số lần giao message.
- `validAttempts`: số lần parse hợp lệ.
- `uniqueCommittedEvents`: số event nghiệp vụ đã commit.
- `replayAttempts`: số delivery trùng payload.
- `identityConflicts`: cùng ID khác payload.
- `rejectedAttempts`: schema/contract lỗi.
- `retryPending`: chưa có kết quả cuối.

Không buộc received attempts bằng committed unique events nếu có retry hoặc invalid.

### 18.4. Atomic batch và partial batch

**Atomic:** một lỗi có thể khiến toàn transaction rollback. **Partial:** mỗi row có receipt `COMMITTED`, `REPLAY`, `INVALID`, `CONFLICT` hoặc `FAILED_RETRYABLE`. Đối soát phải dựa trên tập receipt đã quyết toán, không dựa vào một mảng accepted đang nằm trong RAM.

## 19. Snapshot, offset và cửa sổ thời gian

Có thể hai hệ thống không khớp count/tổng vì đang đọc **hai mốc dữ liệu khác nhau**.

### 19.1. Consistent checkpoint

Nếu source đã nhận tới offset 1.100 và sink mới commit tới 1.097, không thể so tổng “hiện tại” rồi kết luận mất ba event.

Cần ghi:

- Batch ID, transaction ID hoặc offset range.
- Event-time window và timezone.
- Watermark/commit frontier.
- Data revision hoặc snapshot.
- Số correction/refund/delete đã áp dụng.

### 19.2. Event time khác processing time

Sự kiện xảy ra 11:59 nhưng đến 12:03 có thể bổ sung dữ liệu cho bucket 11 giờ. Hợp đồng aggregation cần chỉ rõ:

- Window bounds.
- Late arrival allowance.
- Khi nào một bucket được coi là final.
- Có cho phép reopen/retract/compensate không.
- Tổng trước và sau cutoff có thể thay đổi hợp lệ hay không.

### 19.3. Refund và correction

Nếu domain có bản ghi hoàn tiền, tổng có thể giảm. Khi đó:

\[
T_{\mathrm{after}} =
T_{\mathrm{before}}+
\sum_{\mathrm{committed\ signed\ movements}}
\]

Không mặc định aggregate luôn tăng. Kết quả bảo toàn phải so với **domain transition** đã công bố.

### 19.4. Đọc count và total phải cùng snapshot

Nếu một bên đo count rồi một lúc sau mới đo total trong lúc dữ liệu tiếp tục ghi, hai số có thể không tạo thành một state nhất quán. Dùng snapshot isolation, revision hoặc barrier phù hợp để đối chiếu có ý nghĩa.

## 20. Unit tests TypeScript với Node.js

Các ví dụ sau dùng `node:test` và `node:assert/strict`, giả định các type/hàm đã được khai báo hoặc import ở cùng test module. Cần cấu hình chạy TypeScript phù hợp môi trường.

### 20.1. Classification giữ đủ sáu lần xuất hiện

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("classification accounts for every source index", () => {
  const result = classifyBatch([
    { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
    { eventId: "E-2", orderId: "O-2", amountVnd: 50 },
    { eventId: "E-1", orderId: "O-1", amountVnd: 120 },
    { eventId: "E-3", orderId: "O-3", amountVnd: -5 },
    { eventId: "E-2", orderId: "O-2", amountVnd: 70 },
    { eventId: "E-4", orderId: "O-2", amountVnd: 30 }
  ]);

  assert.equal(result.inputCount, 6);
  assert.equal(result.accepted.length, 3);
  assert.equal(result.invalid.length, 1);
  assert.equal(result.replayed.length, 1);
  assert.equal(result.conflicts.length, 1);

  assert.doesNotThrow(() => assertPartitionComplete(result));
  assert.doesNotThrow(
    () => assertUniqueAcceptedIds(result.accepted)
  );

  const values = result.accepted.map((x) => x.value);
  assert.equal(sumVnd(values), 200n);
});
```

### 20.2. Một đơn hàng có nhiều event

```ts
test("orderId is not a deduplication key", () => {
  const result = classifyBatch([
    { eventId: "E-1", orderId: "O-1", amountVnd: 10 },
    { eventId: "E-2", orderId: "O-1", amountVnd: 20 }
  ]);

  assert.equal(result.accepted.length, 2);
  assert.equal(result.replayed.length, 0);
  assert.equal(
    sumVnd(result.accepted.map((x) => x.value)),
    30n
  );
});
```

### 20.3. Count/tổng vẫn đúng nhưng ID bị nhân đôi

```ts
test("matching count and sum may hide identity loss", () => {
  const before: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 100 },
    { eventId: "B", orderId: "O-2", amountVnd: 100 }
  ];

  const broken: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 100 },
    { eventId: "A", orderId: "O-1", amountVnd: 100 }
  ];

  assert.equal(broken.length, before.length);
  assert.equal(sumVnd(broken), sumVnd(before));
  assert.throws(() => assertSameEvents(before, broken));
});
```

### 20.4. Hoán đổi giá trị theo ID

```ts
test("amount must stay associated with eventId", () => {
  const before: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 30 },
    { eventId: "B", orderId: "O-2", amountVnd: 70 }
  ];
  const broken: OrderEvent[] = [
    { eventId: "A", orderId: "O-1", amountVnd: 70 },
    { eventId: "B", orderId: "O-2", amountVnd: 30 }
  ];

  assert.equal(sumVnd(broken), sumVnd(before));
  assert.throws(() => assertSameEvents(before, broken));
});
```

### 20.5. Mảng rỗng và tổng lớn

```ts
test("empty batch and bigint exact total", () => {
  const empty = classifyBatch([]);
  assertPartitionComplete(empty);
  assert.equal(empty.inputCount, 0);
  assert.equal(sumVnd([]), 0n);

  const maximum = Number.MAX_SAFE_INTEGER;
  const rows: OrderEvent[] = [
    { eventId: "E-1", orderId: "O-1", amountVnd: maximum },
    { eventId: "E-2", orderId: "O-2", amountVnd: maximum }
  ];

  assert.equal(sumVnd(rows), 2n * BigInt(maximum));
});
```

### 20.6. Group và split

```ts
test("group and split preserve domain totals", () => {
  const events: OrderEvent[] = [
    { eventId: "E-1", orderId: "O-1", amountVnd: 30 },
    { eventId: "E-2", orderId: "O-1", amountVnd: 70 },
    { eventId: "E-3", orderId: "O-2", amountVnd: 40 }
  ];

  const groups = groupByOrder(events);
  assertGroupsMatch(events, groups);
  assert.equal(groups.length, 2);

  const parts = allocateEvenly(
    "E-4", 100n, ["R-A", "R-B", "R-C"]
  );

  assert.deepEqual(
    parts.map((x) => x.amountMinor),
    [34n, 33n, 33n]
  );
});
```

## 21. Property-based và metamorphic testing

Unit test chỉ có vài record không bao phủ hết trạng thái. Một hướng mạnh hơn là sinh nhiều input hợp lệ/bất hợp lệ và kiểm thử các thuộc tính.

### 21.1. Các thuộc tính hữu ích

1. **Permutation:** phép sort/map không đổi tập ID và value theo ID.
2. **Partition:** chia/ghép batch không thay đổi multiset source.
3. **Grouping:** tổng group count/sum bằng input accepted count/sum.
4. **Round-trip:** `decode(encode(rows))` giữ identity/value theo contract.
5. **Replay:** thêm một occurrence cùng eventId và payload không đổi unique business total.
6. **Conflict:** cùng ID, khác payload phải báo conflict.
7. **Split:** tổng các phần theo parent bằng amount nguồn.
8. **ECS lifetime:** handle cũ không thể truy cập entity mới.
9. **Tail:** các kích thước không chia hết batch/SIMD width không mất hàng.
10. **Currency:** mọi subtotal đối soát theo cùng currency/scale.

### 21.2. Chỉ test permutation khi semantics cho phép

`classifyBatch` chọn first valid occurrence của một eventId. Nếu có **conflict**, đảo thứ tự hai payload có thể làm bản accepted đầu tiên thay đổi. Vì vậy chỉ khẳng định output accepted không đổi khi input **không có conflict**, hoặc khi conflict resolution là một phép xác định độc lập thứ tự.

Đừng ép một property sai để tăng coverage.

### 21.3. Bộ tạo hoán vị có seed

```ts
function seededRandom(seed: number): () => number {
  let state = seed >>> 0;

  return () => {
    state = (
      Math.imul(1664525, state) + 1013904223
    ) >>> 0;

    return state / 4294967296;
  };
}

function shuffled<T>(
  source: readonly T[],
  random: () => number
): T[] {
  const result = [...source];

  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));

    const temp = result[i];
    result[i] = result[j];
    result[j] = temp;
  }

  return result;
}
```

RNG này dùng để tái hiện fixture test, **không dùng cho bảo mật**.

### 21.4. Test bất biến khi hoán vị

```ts
test("permutation preserves IDs and amounts", () => {
  const rows: OrderEvent[] = Array.from(
    { length: 100 },
    (_, i) => ({
      eventId: "E-" + i,
      orderId: "O-" + (i % 10),
      amountVnd: i * 100
    })
  );

  for (let seed = 0; seed < 40; seed++) {
    const changed = shuffled(
      rows, seededRandom(seed)
    );

    assertSameEvents(rows, changed);
    assert.equal(sumVnd(rows), sumVnd(changed));
  }
});
```

Khi fail, lưu seed, phiên bản code và input gây lỗi để tái hiện.

### 21.5. Test nhiều chunk size và tail

```ts
test("chunk size does not change unique accepted rows", () => {
  const rows: OrderEvent[] = Array.from(
    { length: 103 },
    (_, i) => ({
      eventId: "E-" + i,
      orderId: "O-" + (i % 7),
      amountVnd: i + 1
    })
  );

  for (const size of [1, 2, 3, 4, 8, 16, 32, 200]) {
    assertPartitionedEvents(
      rows,
      partitionBySize(rows, size)
    );
  }
});
```

Số 103 cố ý không chia hết nhiều kích thước; test phải bao phủ tail. Nhưng nó chưa kiểm tra I/O retries hoặc concurrency, nên không thay integration tests.

## 22. Negative testing và mutation testing

Một test suite tốt phải thất bại khi ta cố ý tạo lỗi mục tiêu.

| Lỗi chủ động | Count | Tổng | Identity/per-ID | Bắt bằng |
| --- | --- | --- | --- | --- |
| Bỏ 1 event | Thường sai | Thường sai | Sai | Partition/ID |
| Nhân 1 event, bỏ event cùng amount | Đúng | Đúng | Sai | Multiset/ID |
| Đảo amount giữa hai ID | Đúng | Đúng | Sai | Per-ID value |
| Đổi orderId nhưng giữ eventId | Đúng | Đúng | Sai | Per-ID mapping |
| Một event vào hai group | Sai group count | Có thể sai | Sai | Provenance |
| Join fan-out thành nhiều row | Tăng | Tăng | Nhân row | Cardinality |
| Bỏ hai phần tử tail | Giảm | Thường giảm | Sai | Length edge tests |
| ECS reuse slot không tăng generation | Có thể đúng | Có thể đúng | Sai handle | Lifetime test |
| Retry commit cùng event hai lần | Tăng stored rows | Tăng | Duplicate | Unique constraint |
| Chia 100 thành 33+33+33 | Ba row đúng | Thiếu 1 | Parent sum sai | Split invariant |
| Đổi scale VND↔minor unit | Có thể đúng | Sai nghĩa | Unit sai | Domain contract |
| Đọc hai snapshot khác offset | Có thể lệch | Có thể lệch | Chưa kết luận | Watermark |

### 22.1. Không dùng checksum tổng làm bằng chứng duy nhất

Checksum đơn giản có thể không đổi khi hai amount hoán đổi. Hash mạnh giúp phát hiện biến đổi nhưng vẫn cần hiểu canonical representation, collision risk và trust boundary. Với fixture nhỏ, so từng ID/value; với production lớn, kết hợp aggregate, provenance, unique constraints và kiểm toán có chọn mẫu.

### 22.2. Test precondition bị phá

`assertSameEvents` giả định input có event ID duy nhất. Hãy có test duplicate input để đảm bảo hàm từ chối. Nếu cần so raw multiset, viết assertion riêng; không để Map âm thầm xóa duplicate.

## 23. Sai số Float32/SIMD và bất biến số học

Vòng lặp scalar, unrolling và SIMD có thể thay đổi thứ tự phép cộng số thực. Với tọa độ mô phỏng hoặc đại lượng vật lý, có thể dùng tolerance được công bố.

```ts
function assertClose(
  expected: number,
  actual: number,
  absTolerance: number,
  relTolerance: number
): void {
  if (
    !Number.isFinite(expected) ||
    !Number.isFinite(actual) ||
    !Number.isFinite(absTolerance) ||
    !Number.isFinite(relTolerance) ||
    absTolerance < 0 ||
    relTolerance < 0
  ) {
    throw new Error("Invalid numeric comparison");
  }

  const diff = Math.abs(expected - actual);
  const allowed = absTolerance +
    relTolerance * Math.max(
      Math.abs(expected),
      Math.abs(actual)
    );

  if (diff > allowed) {
    throw new Error("Numeric error exceeds tolerance");
  }
}
```

Đối chiếu SIMD cần:

- Count và ID mapping **chính xác**.
- Mỗi tọa độ/velocity theo ID nằm trong tolerance.
- Đúng đơn vị, hệ tọa độ và cùng frame/snapshot.
- Mọi tail element được xử lý, không đọc ngoài miền.
- Kiểm tra NaN/Infinity và chính sách signed zero khi có yêu cầu.
- Nếu replay deterministic bit-for-bit được yêu cầu, phép thay thứ tự cộng có thể không được phép.

**Không dùng tolerance cho ID, count hay VND integer** để che một sự kiện mất hoặc một đồng chênh lệch.

## 24. Bảng thiết kế test theo lớp và mức tải

| Lớp | Mục đích | Loại dữ liệu |
| --- | --- | --- |
| Unit reference | Phương trình và logic cơ bản | 0–20 rows có output biết trước |
| Decoder contract | Missing/null/invalid/range/version | JSON unknown và malformed |
| Property/metamorphic | Bất biến trên nhiều cấu hình | Seeded random, permutation |
| Integration DB | Idempotency, unique, transaction | Repeated IDs/concurrent workers |
| End-to-end | Input→commit→response/replay | Queue retry, crash, partition |
| SoA/ECS test | Identity sau swap/remove/reuse | Spawn/destroy, capacity/tail |
| Performance regression | Tính đúng dưới workload lớn | Batch sizes, working set, SIMD |
| Operational reconciliation | Phát hiện sai lệch thực tế | Offset/window/revision thống nhất |

### 24.1. Bộ trường hợp biên

- 0, 1, 2 phần tử; số phần tử ngay trước/sau chunk width.
- ID ngắn/dài, phân biệt chữ hoa/thường, Unicode.
- Trùng eventId cùng payload hoặc khác payload.
- Nhiều eventId cùng orderId.
- Amount 0, âm, không nguyên, NaN, Infinity, `MAX_SAFE_INTEGER`.
- Tổng vượt miền an toàn dù từng amount hợp lệ.
- Nhiều nhóm có count khác nhau; join 1–n và orphan.
- Retry, timeout, crash sau commit trước ACK.
- Event đến trễ hoặc correction/refund.
- SoA capacity lớn hơn activeCount; ECS reuse slot.
- Dữ liệu input rỗng và input cực lớn theo quota.

### 24.2. Oracle phải độc lập với optimized implementation

Nếu reference và optimized đều gọi cùng một helper bị lỗi, cả hai có thể trả kết quả giống nhau nhưng sai. Dùng thêm fixture nhỏ với kết quả tính tay, hoặc invariant độc lập như `COUNT(DISTINCT id)`/per-ID reconciliation.

### 24.3. Đo hiệu năng sau khi test tính đúng

Một tối ưu làm mất hai phần tử tail thường chạy nhanh hơn. Không benchmark một biến thể trước khi nó vượt correctness gate. Khi đã đúng, đo p50/p95, GC, allocation, peak memory và end-to-end; không bỏ validation chỉ để có con số đẹp.


## 25. Đối soát và quan sát trong production

Một metric `processed=1.000` không có nghĩa đã commit 1.000 business events. Dữ liệu đi qua nhiều giai đoạn cần metrics với tên và đơn vị rõ.

| Metric | Ý nghĩa | Không được nhầm với |
| --- | --- | --- |
| `inputOccurrences` | Số lần nhận message/row | Số event unique |
| `invalidOccurrences` | Lần xuất hiện lỗi schema | Identity conflict |
| `replayOccurrences` | Delivery trùng đã xác nhận | New business effect |
| `identityConflicts` | Cùng ID nhưng payload khác | Replay hợp lệ |
| `acceptedCandidates` | Rows chuẩn bị ghi trong memory | Rows đã commit |
| `committedUniqueEvents` | Event đã ghi hợp lệ duy nhất | Tổng delivery |
| `retryPending` | Message chưa được quyết toán | Event đã mất |
| `reconciliationMismatches` | Sai lệch theo cùng checkpoint | Mọi khác biệt do lag |

Không dùng eventId/userId có cardinality vô hạn làm labels metric. Để truy vết lỗi, ghi metadata đã được làm sạch và correlation ID vào audit/log theo chính sách.

### 25.1. Query tổng trên storage

Ví dụ PostgreSQL:

```sql
SELECT
    COUNT(*) AS unique_events,
    COALESCE(SUM(amount_vnd), 0) AS total_vnd
FROM processed_order_events;
```

Điều kiện: `event_id` là primary key, amount theo cùng đơn vị VND, số liệu được đọc ở một snapshot phù hợp. `SUM(bigint)` trong PostgreSQL sử dụng kiểu `numeric`; khi chuyển về JS, không cast sang `number` nếu có nguy cơ mất precision.

### 25.2. Đối soát per-ID ở cùng checkpoint

Giả sử đã có bảng `expected_unique_events` từ nguồn chuẩn hóa, mỗi ID duy nhất và đã chốt ở **cùng checkpoint** với dữ liệu đã ghi:

```sql
-- Minh họa đối chiếu đầy đủ ở một mốc nhất quán.
SELECT
    COALESCE(e.event_id, p.event_id) AS event_id,
    e.order_id AS expected_order,
    p.order_id AS actual_order,
    e.amount_vnd AS expected_amount,
    p.amount_vnd AS actual_amount
FROM expected_unique_events AS e
FULL OUTER JOIN processed_order_events AS p
    USING (event_id)
WHERE e.event_id IS NULL
   OR p.event_id IS NULL
   OR e.order_id IS DISTINCT FROM p.order_id
   OR e.amount_vnd IS DISTINCT FROM p.amount_vnd;
```

Query tìm ID thiếu/thừa hoặc value sai dù count/tổng chung khớp. Với dữ liệu lớn, chạy theo partition/window, checkpoint, hoặc kết hợp source log và kiểm toán mẫu để tránh đối soát full dataset tốn I/O.

### 25.3. Điều kiện cảnh báo

Chỉ kết luận “mất dữ liệu” khi:

1. Hai bên thuộc cùng snapshot/offset/window.
2. Deadline xử lý đã qua.
3. Retry/DLQ được đối chiếu.
4. Cùng currency, đơn vị và schema semantics.
5. Đã kiểm tra các correction/delete hợp lệ.
6. Chênh lệch per-ID hoặc aggregate vẫn còn.

Một mismatch có thể là lag hợp lệ, nhưng một mismatch kéo dài quá chính sách phải được xử lý. Không tự thêm một “dòng cân đối” chỉ để ép tổng khớp mà bỏ qua ID sai.

## 26. Case study end-to-end: sáu lần nhận đến khi commit

Quay lại input ở mục 4:

```text
6 input occurrences
  ├─ 3 accepted candidates: E-1, E-2, E-4
  ├─ 1 replay: E-1
  ├─ 1 invalid amount: index 3
  └─ 1 conflict: E-2 với amount khác
```

### 26.1. Tại classification

\[
6 = 3+1+1+1
\]

Các sourceIndex 0–5 phải được phân loại đúng một lần. Tổng accepted candidates là 200 VND, nhưng chưa có bằng chứng storage đã commit.

### 26.2. Hai chính sách commit hợp lệ nhưng khác kết quả

- **Policy atomic:** conflict khiến cả batch không commit. Committed count = 0 cho transaction đó, dù 3 event accepted trong memory.
- **Policy partial:** nếu contract cho phép, ba event accepted đi vào persist; invalid/conflict có receipts và quarantine. Sau commit thành công, unique committed count = 3, total VND = 200.

Không được suy ra từ `accepted.length` rằng database đã ghi 3 rows. Cần receipts và transaction status.

### 26.3. Retry

Nếu worker crash sau commit trước ACK, message có thể được phát lại. Unique key/transaction ngăn tạo thêm effect. `receivedAttempts` tăng nhưng `committedUniqueEvents` và tổng tiền không đổi.

### 26.4. Aggregation theo order

| orderId | eventCount | totalVnd |
| --- | ---: | ---: |
| O-10 | 1 | 120 |
| O-20 | 2 | 80 |

Số nhóm bằng 2, số events là 3:

\[
1+2=3,\qquad120+80=200
\]

Hai event E-2 và E-4 cùng order O-20 nhưng không phải một event trùng.

### 26.5. Conversion và serialization

Khi chuyển ba accepted events sang SoA rồi encode/decode:

- Active count phải là 3.
- ID set/multiset đúng `{E-1,E-2,E-4}`.
- `orderId` theo từng ID không đổi.
- Amount theo từng ID không đổi.
- Sum vẫn là 200 VND.

Nếu sort riêng cột amount, sum vẫn 200 nhưng `assertSameEvents` phát hiện sai mapping.

### 26.6. Reconciliation cuối cùng

Sau khi source/sink đạt cùng checkpoint, có thể yêu cầu:

- Tập event IDs đã commit đúng với receipts.
- Không có E-3 trong committed set vì invalid.
- E-1 replay không tạo effect thứ hai.
- E-2 payload conflict không ghi đè event E-2 đã nhận.
- Từng event giữ đúng amount/orderId.
- Subtotals theo order khớp tổng storage.

**Đây là kiểm chứng theo nhiều lớp, không phải một phép so tổng.**

## 27. Những anti-pattern phổ biến

| Anti-pattern | Lỗi tư duy | Cách sửa |
| --- | --- | --- |
| Luôn buộc `output.length===input.length` | Filter/group/split/join đổi cardinality | Phương trình theo semantics |
| Chỉ so tổng tiền | Có thể bỏ/trùng ID cùng amount | Count + per-ID value |
| Chỉ so `Set` ID | Bỏ qua multiplicity | Multiset hoặc unique precondition |
| Dedup theo `orderId` | Một order có nhiều events | Dùng `eventId` |
| Dùng array index làm ID | Sort/swap-remove đổi index | Stable ID/handle + generation |
| Cộng amount của raw invalid | Amount chưa có nghĩa | Validate trước khi cộng |
| Tổng lớn với `number` | Mất integer precision | BigInt/decimal |
| Cho phép tolerance với tiền | Che một đồng chênh lệch | Exact equality |
| Sort riêng cột SoA | ID và value bị đảo | Cùng permutation |
| Dedup bằng Set mỗi worker | Không chống retry xuyên worker | Durable unique constraint |
| Coi accepted là committed | Transaction có thể rollback | Commit receipts |
| So hai offset khác nhau | Báo mismatch do lag | Cùng checkpoint |
| Join rồi `SUM(DISTINCT amount)` | Có thể gộp hai khoản hợp lệ | Kiểm join cardinality |
| Chỉ test happy path | Bỏ qua empty, retry, overflow | Edge/negative/property tests |
| Bỏ tail để SIMD nhanh | Mất entity nhưng benchmark tốt | Correctness gate |
| ECS reuse slot không đổi generation | Stale handle truy cập sai entity | Lifecycle invariants |
| Thêm dòng bù cho tổng khớp | Che mất root cause | Per-ID repair/audit |

## 28. Bài tập thực hành

### Bài 1 — Phương trình số lượng

Một batch có 200 lần xuất hiện: 170 accepted unique, 12 replay, 8 invalid và 10 conflict. Viết phương trình bảo toàn. Nếu tổng accepted là 50.000 VND, có cộng replay không?

### Bài 2 — Count/tổng đúng nhưng ID sai

Input `A:100,B:100`; output `A:100,A:100`. Những kiểm tra nào pass? Kiểm tra nào bắt lỗi?

### Bài 3 — Hoán đổi giá trị

Input `A:30,B:70`; output `A:70,B:30`. Vì sao set ID và tổng không đủ?

### Bài 4 — Input invalid

Một raw row có `amountVnd="oops"`. Vì sao không thể bắt buộc tổng tiền raw bằng tổng valid + invalid? Giữ loại receipt nào?

### Bài 5 — OrderId và eventId

Một order có 7 events độc lập. Một event được gửi lại hai lần **ngoài delivery ban đầu**. Physical deliveries, unique events, unique orders là bao nhiêu? Dedup khóa nào?

### Bài 6 — Chia 100 cho ba người

Tạo ba số nguyên không âm có tổng bằng 100, giữ parentEventId. Vì sao 33+33+33 sai?

### Bài 7 — Group theo order

Có 5 events trong 2 orders, group totals 1.500 và 2.500 VND. Nêu invariant về count, IDs và total. Chỉ biết tổng 4.000 có đủ không?

### Bài 8 — Join nhân giá trị

Một order 100 VND có 3 tag. Inner join tạo mấy dòng và `SUM(amount)` naive bằng bao nhiêu? Viết cách tránh nhân tổng khi chỉ lọc order có tag.

### Bài 9 — Sort một cột SoA

ID cột `[A,B]`, amount cột `[30,70]`; hệ thống chỉ sort amount thành `[70,30]`. Test nào phát hiện lỗi, dù count/tổng đúng?

### Bài 10 — Commit trước ACK

Worker commit E-7 rồi crash trước ACK, broker retry. Làm sao ngăn tăng business total lần hai khi hai worker có thể xử lý cùng ID?

### Bài 11 — Chênh lệch offset

Source đến offset 1.100, sink commit đến 1.097. Có kết luận mất ba event không? Cần thêm mốc và trạng thái nào?

### Bài 12 — ECS generation

Entity A dùng slot 12/generation 4, bị destroy, B reuse slot 12. Nêu test active count, stale handle, generation và component cleanup.

### Bài 13 — Batch tail

Với 103 events và chunk sizes 1, 4, 8, 16, 32, 128, thiết kế test chứng minh không mất tail. Local dedup có đủ nếu duplicate nằm ở hai batch không?

### Bài 14 — BigInt và JSON

Hai event mỗi cái có amountVnd = `Number.MAX_SAFE_INTEGER`. Tính tổng chính xác, giải thích vì sao không nên lưu tổng lớn bằng JSON number.

### Bài 15 — SIMD

SIMD kernel tạo tọa độ gần đúng trong tolerance nhưng bỏ entity cuối. Vì sao test float tolerance chưa đủ? Cần thêm những assertion nào?

### Bài 16 — Atomic vs partial

Batch 10 event có một identity conflict, 9 event còn lại hợp lệ. So committed count/receipts của policy atomic và partial. Vì sao `N(raw)=N(committed)` không phải invariant chung?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** `200=170+12+8+10`. Replay không tạo business effect mới; tổng accepted unique vẫn 50.000 VND.

**Bài 2.** Count=2, tổng=200 đều pass. Multiset/uniqueness của ID fail vì B mất và A trùng. So frequency map hoặc `assertSameEvents`.

**Bài 3.** ID set và tổng không đổi, nhưng amount theo từng ID sai. So `Map<eventId, {orderId,amount}>`.

**Bài 4.** Giá trị invalid không có nghĩa số học theo domain. Phải giữ sourceIndex, error code, receipt và nguồn audit thích hợp.

**Bài 5.** 9 deliveries, 7 unique events, 1 unique order. Dedup theo eventId, không theo orderId.

**Bài 6.** `34+33+33=100`. Ba phần 33 thiếu 1; phải phân remainder deterministic.

**Bài 7.** Hai groups, tổng `group.count=5`; mỗi event ID thuộc đúng một group và tổng `1.500+2.500=4.000`. Tổng toàn cục không chứng minh identity/provenance.

**Bài 8.** Ba dòng, naive SUM thành 300. Dùng `EXISTS`/semijoin hoặc aggregate đúng theo order trước khi join.

**Bài 9.** So per-ID amount phát hiện A nhận 70 thay 30; áp cùng permutation cho mọi cột hoặc sort cặp/index.

**Bài 10.** Dùng eventId unique constraint/durable idempotency và transaction, xác minh replay payload; ACK sau commit. Check-then-insert trong memory không đủ.

**Bài 11.** Chưa chắc mất; sink có thể lag. So cùng checkpoint/offset, retry state, deadline và window.

**Bài 12.** B có generation mới, handle A invalid, component của A được dọn, count giảm rồi tăng theo command thành công; B không thừa kế state A.

**Bài 13.** Kiểm count, mapping per-ID và sum sau partition/ghép ở mọi chunk size. Local dedup không bắt duplicate crossing batches; cần global idempotency store.

**Bài 14.** Tổng chính xác bằng 18.014.398.509.481.982, biểu diễn bằng `2n*BigInt(Number.MAX_SAFE_INTEGER)`; JSON dùng decimal string có schema và decoder validate.

**Bài 15.** Kiểm active count, ID set/mapping, tail coverage, finite values và tọa độ theo ID; tolerance không thay count/identity exact checks.

**Bài 16.** Atomic có thể commit 0 row; partial có thể commit 9 nếu policy cho phép. Receipt và phương trình phân loại/commit phải tách riêng.

</details>

## 29. Checklist trước khi kết luận dữ liệu được bảo toàn

### Hợp đồng

- [ ] Biết phép biến đổi là map, filter, dedup, group, split, join hay move.
- [ ] Phân biệt physical occurrences, logical events và committed rows.
- [ ] Có phương trình count với các nhóm loại trừ nhau.
- [ ] Có stable ID, uniqueness và policy normalization rõ.
- [ ] Có đơn vị, currency, scale, dấu và rounding rule.
- [ ] Có chính sách atomic/partial, retry và idempotency.
- [ ] Các snapshot/offset so sánh cùng phạm vi.

### Test

- [ ] Có fixture nhỏ với kết quả tính tay.
- [ ] Test empty, singleton, duplicate, conflict, invalid, overflow.
- [ ] Test count + multiset/unique ID + value theo ID.
- [ ] Test group provenance, split remainder, join multiplicity.
- [ ] Test batch partition/tail và serialization round-trip.
- [ ] Test SoA permutation và ECS handle generation.
- [ ] Test mutation/negative cases khiến assertion phải fail.
- [ ] Test property/metamorphic với seed tái lập.
- [ ] Test tolerance chỉ cho số thực phù hợp, không cho tiền/ID.

### Tích hợp và vận hành

- [ ] Có global idempotency xuyên batch/worker.
- [ ] Không coi accepted trong memory là committed.
- [ ] Test crash sau commit/trước ACK và concurrent retries.
- [ ] Có receipts, DLQ, reconciliation checkpoint.
- [ ] Metrics tách attempts, committed, replay, invalid và conflict.
- [ ] Đối soát per-ID trên cùng snapshot khi cần.
- [ ] Có cảnh báo mismatch quá deadline và runbook repair.
- [ ] Chỉ benchmark tối ưu sau correctness gate.

## 30. Thuật ngữ và kết luận

- **Conservation invariant:** điều kiện phải giữ giữa input, output và nhóm kết quả.
- **Cardinality:** số phần tử hoặc quan hệ theo nghĩa đã định.
- **Physical occurrence:** một lần row/message xuất hiện.
- **Logical event:** một sự kiện nghiệp vụ có ID.
- **Stable identity:** danh tính không phụ thuộc vị trí mảng/slot.
- **Multiset:** tập đếm cả số lần xuất hiện.
- **Idempotency key:** khóa nhận ra replay của cùng một business effect.
- **Identity conflict:** cùng ID nhưng payload nghiệp vụ khác.
- **Provenance/lineage:** khả năng truy output về input nguồn.
- **Oracle:** dữ liệu/triển khai tham chiếu để kiểm chứng.
- **Correctness gate:** điều kiện đúng đắn trước so hiệu năng.
- **Reconciliation:** đối chiếu trạng thái giữa các tầng/hệ thống.
- **Per-ID equality:** so giá trị gắn với cùng một identity.
- **Aggregation:** gộp nhiều dòng thành thống kê theo nhóm.
- **Fan-out join:** một record tạo nhiều row khi join.
- **Remainder:** phần dư phải phân bổ theo chính sách để giữ tổng.
- **Atomic/partial batch:** commit toàn bộ hoặc kết quả từng item.
- **At-least-once delivery:** một message có thể được giao nhiều lần.
- **Exactly-once business effect:** một event chỉ có hiệu lực nghiệp vụ một lần.
- **Watermark/checkpoint:** mốc tiến độ để so hai bên nhất quán.
- **Metamorphic testing:** kiểm tra quan hệ trên nhiều input biến đổi có kiểm soát.
- **Property-based testing:** sinh nhiều dữ liệu để thử invariant tổng quát.
- **SoA:** Structure of Arrays, bố trí dữ liệu theo cột.
- **ECS:** Entity–Component–System, hệ thống entity/component với lifetime rõ.
- **SIMD:** xử lý vector nhiều phần tử với semantics số học xác định.
- **Tolerance:** ngưỡng sai số cho dữ liệu số thực, không thay count/identity exact checks.

**Kết luận:** Bảo toàn dữ liệu không chỉ là so `input.length` và một tổng tiền. Phải xác định cardinality theo từng phép biến đổi, kiểm tra danh tính ổn định và **giá trị gắn đúng ID**, giữ phần dư chính xác khi split và giới hạn sai số theo đúng numeric contract. Khi dữ liệu đi qua batch, queue, database, SoA, ECS hoặc SIMD, thêm invariant về partition, commit, retry, provenance và snapshot. Một tối ưu chỉ được giữ khi correctness gate chứng minh nó không làm rơi, nhân đôi hoặc gán sai dữ liệu, đồng thời phép đo hiệu năng cho thấy lợi ích thật trên workload mục tiêu.
