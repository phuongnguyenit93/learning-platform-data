# Chạy đối chiếu hai cách cài đặt để phát hiện sai khác

> **Chương:** Chuyển đổi thiết kế  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Kiểm thử đối chiếu (*differential testing*) giữa cách cài đặt hiện có và cách cài đặt mới khi chuyển sang hợp đồng dữ liệu tường minh, hàm biến đổi độc lập, SoA/ECS, batch hoặc SIMD; phát hiện thay đổi ngữ nghĩa trước khi tối ưu hóa hoặc chuyển lưu lượng.

Một hệ thống đang xử lý đơn hàng bằng mảng object và nhiều phép cập nhật trạng thái. Nhóm phát triển quyết định chuyển sang cách cài đặt hướng dữ liệu: kiểm tra hợp đồng đầu vào một lần, đóng gói các cột nóng thành SoA, xử lý theo batch rồi tạo DTO kết quả. Phiên bản mới có thể nhanh hơn, giảm cấp phát và cải thiện locality; nhưng nếu một dòng đơn bị đếm hai lần, một giá trị `NULL` bị mặc định thành 0, hoặc một entity bị gắn nhầm ID sau compaction, **hiệu năng tốt hơn không làm kết quả ấy đúng**.

Một cách hạn chế rủi ro là cho **hai cách cài đặt chạy trên cùng dữ liệu/sự kiện đầu vào**, rồi so sánh đầu ra theo **hợp đồng nghiệp vụ**, không chỉ theo byte hoặc thứ tự tình cờ của object.

```mermaid
flowchart TD
    A["Dữ liệu đầu vào đã xác định phiên bản"] --> B["Validate + chốt snapshot"]
    B --> C["Legacy implementation"]
    B --> D["Candidate data-oriented implementation"]
    C --> E["Output A"]
    D --> F["Output B"]
    E --> G["Normalize/validate semantics"]
    F --> G
    G --> H{"Tương đương theo hợp đồng?"}
    H -->|Đúng| I["Ghi bằng chứng + thử hiệu năng"]
    H -->|Sai| J["Lưu diff tối thiểu + tái hiện + sửa"]
    H -->|Không thể quyết| K["Inconclusive: thiếu dữ liệu/snapshot/định nghĩa"]
```

**Mục tiêu không phải chứng minh hai đoạn code giống nhau, mà là xác định chúng có thể thay thế nhau đối với những hành vi đã cam kết hay không.** Bài học đi từ ví dụ TypeScript có thể ghép thành một module chạy thử đến quy trình shadow run/canary trên hệ thống có trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **differential testing**, **golden test**, **property-based test**, **metamorphic test** và **A/B performance benchmark**.
2. Xác định hợp đồng tương đương trước khi so sánh: tập record, khóa, đơn vị, trạng thái, thứ tự, sai số số học, lỗi và tác dụng phụ.
3. Chạy legacy và candidate trên **cùng input snapshot**, tránh lần chạy thứ nhất sửa dữ liệu dành cho lần chạy thứ hai.
4. Thiết kế **normalizer** không che lỗi thiếu/trùng record, và comparator báo sai khác theo đường dẫn field.
5. Viết ví dụ đối chiếu **array of objects ↔ structure of arrays** với số tiền nguyên chính xác.
6. Kiểm tra các trường hợp rỗng, trùng ID, sai kiểu, unknown enum, large integer, overflow, missing/null và mối quan hệ giữa các rows.
7. Dùng corpus cố định, seed, random generation và shrinking để tái hiện chênh lệch.
8. Áp dụng metamorphic relations như hoán vị thứ tự dòng, chia/gộp batch, không đổi ID và kiểm tra phép biến đổi thuần.
9. Xử lý phép toán floating-point, SIMD và concurrent reductions với tolerance có nghĩa thay vì so bằng tuyệt đối mọi trường hợp.
10. Đối chiếu **stateful event streams** bằng snapshot trạng thái và side-effect records, không chỉ giá trị return.
11. Thiết kế **shadow execution** chỉ cho candidate tính toán, không phát sinh ghi/transaction/email/charge hai lần.
12. Phân biệt mismatch thật với **inconclusive** do snapshot lệch, nondeterminism, eventual consistency hoặc upstream inputs khác.
13. Đặt metrics: mismatch rate, error parity, latency, CPU, allocations, network I/O, memory, sampling và thời gian theo dõi.
14. Dùng kết quả đối chiếu làm điều kiện trước các bước canary/rollout/rollback, không coi “không thấy lỗi” là chứng minh tuyệt đối.
15. Chọn giữa độ tin cậy của oracle độc lập và nguy cơ “hai chương trình cùng có một lỗi”.

## 2. Kiểm thử đối chiếu giải quyết bài toán nào?

Giả sử `f` là cách cài đặt cũ, `g` là ứng viên mới. Cả hai cùng nhận một đầu vào logic `x`.

Đối chiếu hỏi:

\[
\operatorname{Equivalent}(f(x),g(x))\quad ?
\]

Không nhất thiết kiểm tra hai output bytes bằng nhau. Có những khác biệt **chấp nhận được**:

- Thứ tự các nhóm trong output khi API công bố thứ tự không quan trọng.
- Trật tự keys của JSON object.
- Cách bố trí cột/từng object trong RAM.
- Một giá trị float khác vài đơn vị ở chữ số cuối khi hợp đồng cho tolerance.
- Cách phân batch khi output hợp đồng không phụ thuộc batch boundaries.

Và có những khác biệt **không chấp nhận được**:

- Thiếu hoặc trùng business ID.
- Tiền bị làm tròn hoặc sai currency.
- Trạng thái nghiệp vụ đổi nghĩa.
- Xử lý thiếu dữ liệu bằng một default không được cho phép.
- Một event được áp dụng hai lần.
- Vị trí ECS bị gắn nhầm entity sau swap-and-pop.
- Một mutation xảy ra ngoài quyền sở hữu, kể cả khi số tổng cuối vẫn tình cờ giống.

### 2.1. Hai chương trình giống nhau vẫn có thể cùng sai

Nếu `f` và `g` dùng chung một bộ chuẩn hóa sai, chúng có thể đồng ý với nhau trên tất cả test nhưng cùng trả kết quả không đúng business contract. Differential testing **không tự là oracle tuyệt đối**.

Vì vậy, kết hợp:

- **Golden examples:** kết quả nhỏ được tính tay/được duyệt.
- **Independent invariants:** những quy tắc không phụ thuộc vào implementation.
- **Differential comparison:** hai codepaths có kiến trúc khác nhau.
- **Metamorphic relations:** thay input theo phép bảo toàn và kiểm output tương ứng.
- **Integration tests:** storage, transaction, serialization và những boundary thật.

### 2.2. Đổi thiết kế không nhất thiết đổi contract

Data-oriented migration có thể thay:

```text
Before: Array<OrderObject> → mutate/filter/map → totals
After:  Validated data → SoA columns → batch reduction → totals DTO
```

Bên ngoài, một API có thể vẫn phải trả **cùng số tiền, cùng customer ID, cùng ý nghĩa lỗi**, dù thuật toán và memory layout khác hoàn toàn. Đây là một trường hợp lý tưởng để chạy đối chiếu.

## 3. Định nghĩa rõ biên hợp đồng trước khi chạy hai bên

Một bảng contract giúp tránh việc phát hiện mismatch rồi mới điều chỉnh tiêu chí cho qua.

| Khía cạnh | Ví dụ hợp đồng | Cách so |
| --- | --- | --- |
| Identity | Mỗi `lineId` thuộc đúng một dòng đầu vào | Kiểm trùng/thiếu, không merge âm thầm |
| Nhóm | Tổng theo `customerId` | So tập customer keys |
| Tiền | Minor units, một currency đã xác định | So `bigint` chính xác |
| Số dòng | Đếm dòng trạng thái `PAID` | So số nguyên theo customer |
| Trạng thái | `PAID` được tính; `PENDING`/`VOID` không | Cả hai dùng cùng mapping |
| Thứ tự input | Không ảnh hưởng kết quả aggregate | Metamorphic shuffle |
| Thứ tự output | Không có thứ tự nghiệp vụ, nhưng comparator chuẩn hóa | Sort theo customer ID sau kiểm uniqueness |
| Input lỗi | Bị từ chối theo quy tắc chung | Kiểm error class/policy, không chỉ message |
| Side effects | Phép aggregate không có side effect | Không ghi DB, không phát event |
| Concurrency | Hai bên nhìn cùng snapshot | Version/offset/data hash |

Nếu legacy có hành vi bất thường nhưng đã trở thành một phần hợp đồng công khai, nhóm phải quyết định **giữ để tương thích** hay **cố ý thay đổi với migration version mới**. Không gộp một thay đổi chính sách nghiệp vụ vào tối ưu layout rồi coi mọi mismatch là “false positive”.

## 4. Chọn mức tương đương

Không có một kiểu `deepEqual` phù hợp cho mọi phép toán.

### 4.1. Byte-level equivalence

Hai binary buffers phải giống từng byte khi hợp đồng yêu cầu canonical encoding, chữ ký số, checksum hoặc layout chính xác.

Nếu JSON object key order không được công bố, byte-level comparison của JSON có thể đưa ra báo lỗi giả khi key order khác.

### 4.2. Structural equivalence

Cùng cấu trúc object, cùng field/element, có thể chuẩn hóa key order nhưng **không** được làm mất phân biệt `null` và missing nếu hợp đồng cần.

### 4.3. Semantic equivalence

Hai kết quả biểu diễn cùng thông tin nghiệp vụ:

```json
{ "amountMinor": "120000", "currency": "VND" }
```

có thể tương đương với một object nội bộ `{amountMinor:120000n,currency:"VND"}` sau khi qua một decoder/normalizer đã kiểm tra. Nhưng không được coi `120000` đơn vị minor bằng `1200` đơn vị major nếu không có quy tắc chuyển đổi chính xác.

### 4.4. Approximate numeric equivalence

Thích hợp với một số thuật toán floating-point nơi thứ tự phép tính có thể đổi vì parallel reduction/SIMD. Tolerance phải gắn với **đơn vị, dải giá trị, yêu cầu domain và stability**, không tùy tiện chấp nhận chênh lệch lớn.

### 4.5. Observational equivalence

Với stateful system, so những điều quan sát được sau một chuỗi lệnh:

- Response và error code.
- Trạng thái domain sau từng lệnh hoặc tại checkpoint.
- Events/outbox records, theo policy về ID/order.
- Constraints và commit/rollback.
- Dữ liệu đã được công bố cho consumer.

Hai state machines có thể dùng cấu trúc trong RAM khác nhau nhưng vẫn tương đương theo những quan sát đã định nghĩa.

## 5. Phân loại chênh lệch trước khi điều tra

| Loại | Ý nghĩa | Hành động |
| --- | --- | --- |
| **MATCH** | Cùng output theo contract | Ghi nhận, nhưng chưa chứng minh correctness toàn cục |
| **VALUE_MISMATCH** | Cùng ID nhưng giá trị nghiệp vụ sai | Block rollout, lưu minimal diff |
| **MISSING_OR_EXTRA** | Thiếu, thừa hoặc trùng entity/key | Điều tra cardinality/mapping |
| **ERROR_MISMATCH** | Một bên success, bên kia reject | Xác định contract đầu vào/lỗi |
| **SIDE_EFFECT_MISMATCH** | Số lần phát sự kiện/ghi trạng thái khác | Dừng shadow write, xem idempotency |
| **ORDERING_MISMATCH** | Khác thứ tự có ý nghĩa | Kiểm stable ordering và ties |
| **NUMERIC_TOLERANCE** | Khác float trong/ngoài giới hạn | Đánh giá policy sai số |
| **INCONCLUSIVE** | Input snapshots/versions khác hoặc thiếu dữ liệu so | Chạy lại cùng snapshot, không tính là match |
| **EXPECTED_CHANGE** | Đã phê duyệt khác biệt theo version | Kiểm theo contract mới, không lặng lẽ whitelist |

Một hệ shadow run tốt phải giữ riêng `INCONCLUSIVE`. Nếu đếm mọi request không so sánh được thành `MATCH`, mismatch rate trông thấp một cách giả tạo.

## 6. Quy trình ngắn gọn cho một lần chạy đối chiếu

```mermaid
sequenceDiagram
    participant Runner as Differential runner
    participant L as Legacy
    participant N as Candidate
    participant C as Comparator
    Runner->>Runner: Validate input + snapshot/version
    Runner->>L: Run on immutable logical input
    Runner->>N: Run on equivalent isolated input
    L-->>Runner: Result or typed error
    N-->>Runner: Result or typed error
    Runner->>C: Normalize + compare under contract
    C-->>Runner: MATCH / DIFF / INCONCLUSIVE
    Runner->>Runner: Record minimal evidence
```

Yêu cầu cho runner:

1. **Cùng dữ liệu logic và cùng version** cho hai implementations.
2. Không để lần chạy trước sửa input của lần chạy sau.
3. Không để candidate shadow phát side effects thật.
4. Dùng comparator đã được kiểm thử độc lập.
5. Không bỏ mất các trường phân biệt ID, đơn vị, trạng thái và lỗi.
6. Có seed/version/workload fingerprint để replay.
7. Có timeouts, giới hạn CPU/memory và đo overhead.
8. Có mẫu dữ liệu hợp lệ, dữ liệu invalid và các trường hợp hiếm.
9. Lưu mismatch được bảo vệ, có quyền truy cập và không lộ PII.
10. Không chuyển sang production chỉ vì bộ chạy không throw exception.

## 7. Ví dụ xuyên suốt: tổng tiền các dòng PAID theo khách hàng

Giả định một hệ thống xử lý những **dòng giao dịch** có dạng:

```json
{
  "lineId": "L-100",
  "customerId": "C-001",
  "units": 2,
  "unitPriceMinor": "1500",
  "status": "PAID"
}
```

Hợp đồng bài tập:

- `lineId` là khóa định danh **duy nhất trong tập input**.
- `customerId` là khóa nhóm.
- `units` là số nguyên dương trong giới hạn đã công bố.
- `unitPriceMinor` là chuỗi thập phân nguyên không âm, không có dấu/leading zero (trừ `"0"`).
- Mọi dòng dùng **cùng currency và cùng đơn vị minor** của phạm vi xử lý. Nếu hệ thống thực có nhiều currency, phải có trường currency và group/convert theo contract; ví dụ **không được** áp cho tập hỗn hợp currency.
- Chỉ `status="PAID"` được cộng.
- `PENDING` và `VOID` không tạo nhóm nếu không có dòng PAID nào của customer.
- Kết quả mỗi customer có `totalMinor` và `paidLineCount`.
- Thứ tự các dòng nguồn **không** mang nghĩa nghiệp vụ, vì đang tính aggregate thuần.
- Tổng dùng integer exact, không dùng `Number` để cộng tiền lớn.
- Dữ liệu invalid phải bị từ chối **trước khi chạy hai đường**, không bị tự sửa ngầm.

### 7.1. Fixture tính tay

```text
L-100 C-001 2 × 1500 PAID    => 3000
L-101 C-001 1 × 2000 PAID    => 2000
L-102 C-002 3 ×  700 PAID    => 2100
L-103 C-001 5 ×  999 PENDING => bỏ qua
L-104 C-003 9 ×  100 VOID    => bỏ qua

Expected:
C-001 totalMinor=5000, paidLineCount=2
C-002 totalMinor=2100, paidLineCount=1
C-003 không xuất hiện
```

Đây là **golden fixture** giúp bắt trường hợp hai implementations cùng sai vì cùng một validator/mapping chưa đúng.

## 8. TypeScript types: raw input và domain values là hai biên khác nhau

Các đoạn TypeScript từ phần 8 đến phần 14 có thể ghép thành **một module** để chạy thử.

```typescript
type LineStatus = "PAID" | "PENDING" | "VOID";

type RawLine = Readonly<{
  lineId: string;
  customerId: string;
  units: number;
  unitPriceMinor: string;
  status: LineStatus;
}>;

type Line = Readonly<{
  lineId: string;
  customerId: string;
  units: number;
  unitPriceMinor: bigint;
  status: LineStatus;
}>;

type Summary = Readonly<{
  customerId: string;
  totalMinor: bigint;
  paidLineCount: number;
}>;
```

`RawLine` là hợp đồng wire/storage mô tả để học; input thực từ JSON parser vẫn là `unknown`. `Line` là **giá trị miền nội bộ đã kiểm tra**, dùng `bigint` để giữ tiền chính xác.

### 8.1. Tại sao không so raw JSON ngay?

- Dữ liệu raw có thể sai kiểu hoặc field thiếu.
- `JSON.stringify` không trực tiếp serialize `bigint`.
- Key order trong JSON object không phải business invariant.
- Dữ liệu raw có thể chưa chuẩn hóa đơn vị/phiên bản.
- Hai codepaths nhận khác kiểu raw có thể đang chạy **khác contract**, không phải cùng input.

Cả hai implementations nên nhận **một input domain đã validate** hoặc hai copies độc lập có cùng nội dung; nếu kiểm tra sự tương thích của hai decoders, cần làm thành **một bài test riêng**.

## 9. Validator runtime nhận unknown và chặn dữ liệu mơ hồ

```typescript
function reject(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function asRecord(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    reject(path, "phải là object");
  }
  return value as Record<string, unknown>;
}

function checkKeys(
  row: Record<string, unknown>,
  expected: readonly string[],
  path: string
): void {
  const allowed = new Set(expected);

  for (const key of Object.keys(row)) {
    if (!allowed.has(key)) {
      reject(path + "." + key, "trường lạ");
    }
  }

  for (const key of expected) {
    if (!Object.prototype.hasOwnProperty.call(row, key)) {
      reject(path + "." + key, "thiếu trường");
    }
  }
}

const ID_RE = /^(L|C)-[A-Z0-9_-]{1,40}$/;
const MONEY_RE = /^(0|[1-9][0-9]*)$/;

function idAt(
  value: unknown,
  prefix: "L-" | "C-",
  path: string
): string {
  if (
    typeof value !== "string" ||
    !ID_RE.test(value) ||
    !value.startsWith(prefix)
  ) {
    reject(path, "ID không đúng hợp đồng");
  }
  return value;
}

function nonnegativeMinor(
  value: unknown,
  path: string
): bigint {
  if (
    typeof value !== "string" ||
    value.length > 18 ||
    !MONEY_RE.test(value)
  ) {
    reject(path, "yêu cầu integer decimal string chuẩn hóa");
  }
  return BigInt(value);
}

function validateLines(input: unknown): readonly Line[] {
  if (!Array.isArray(input) || input.length > 200_000) {
    reject("$", "yêu cầu array tối đa 200000 dòng");
  }

  const result: Line[] = [];
  const seen = new Set<string>();

  for (let i = 0; i < input.length; i++) {
    const path = "$[" + i + "]";
    const raw = asRecord(input[i], path);

    checkKeys(
      raw,
      ["lineId", "customerId", "units",
       "unitPriceMinor", "status"],
      path
    );

    const lineId = idAt(raw.lineId, "L-", path + ".lineId");
    const customerId = idAt(
      raw.customerId,
      "C-",
      path + ".customerId"
    );

    if (seen.has(lineId)) {
      reject(path + ".lineId", "lineId trùng");
    }
    seen.add(lineId);

    const units = raw.units;
    if (
      typeof units !== "number" ||
      !Number.isSafeInteger(units) ||
      units < 1 ||
      units > 1_000_000
    ) {
      reject(path + ".units", "units ngoài miền hợp lệ");
    }

    const status = raw.status;
    if (
      status !== "PAID" &&
      status !== "PENDING" &&
      status !== "VOID"
    ) {
      reject(path + ".status", "trạng thái không được hỗ trợ");
    }

    result.push(Object.freeze({
      lineId,
      customerId,
      units,
      unitPriceMinor: nonnegativeMinor(
        raw.unitPriceMinor,
        path + ".unitPriceMinor"
      ),
      status,
    }));
  }

  return Object.freeze(result);
}
```

### 9.1. Mức giới hạn có tác dụng gì?

- Không cho số lượng rows không giới hạn trong một phép thử.
- Không cho `NaN`, float, âm hoặc unsafe integer trong `units`.
- Không cho amount bị `Number` làm tròn hoặc có định dạng mơ hồ.
- Không cho unknown statuses tự rơi vào nhánh “bỏ qua”.
- Không cho duplicate IDs bị che bởi `Map` hoặc grouping.

Giới hạn 200.000 lines là **giới hạn ví dụ**, không đại diện mức production. Với một luồng lớn cần streaming/batch validation và quy tắc uniqueness trên phạm vi thực tế thay vì chỉ một array.

### 9.2. Cảnh báo khi input là object tùy ý

`asRecord` giả định input là plain JSON-like data đã được decoder cung cấp. Object có getters/proxies có thể kích hoạt side effects khi truy cập properties. Trong production, decoder ở biên phải kiểm soát payload size/depth và loại object/encoding; `Object.freeze` ở đây **chỉ** freeze row object cấp một, không phải cơ chế cô lập toàn hệ.

### 9.3. Shared validation có thể tạo shared bug

Ví dụ cả legacy và candidate cùng nhận `validateLines(input)`: việc so hai reductions **không tự kiểm thử đúng của validator**. Cần thêm test độc lập cho schema, malformed inputs, status contract và golden cases.

## 10. Cài đặt cũ: aggregate trên mảng object

Ta giữ kiểu xử lý quen thuộc là duyệt từng record và cập nhật một `Map` theo customer.

```typescript
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function legacyAggregate(
  lines: readonly Line[]
): readonly Summary[] {
  const byCustomer = new Map<
    string,
    { totalMinor: bigint; paidLineCount: number }
  >();

  for (const line of lines) {
    if (line.status !== "PAID") continue;

    const current = byCustomer.get(line.customerId)
      ?? { totalMinor: 0n, paidLineCount: 0 };

    current.totalMinor +=
      BigInt(line.units) * line.unitPriceMinor;
    current.paidLineCount++;

    byCustomer.set(line.customerId, current);
  }

  return Array.from(
    byCustomer,
    ([customerId, value]): Summary => ({
      customerId,
      totalMinor: value.totalMinor,
      paidLineCount: value.paidLineCount,
    })
  ).sort((a, b) => compareId(a.customerId, b.customerId));
}
```

Đây là **reference implementation** đối chiếu trong ví dụ, không phải một bản sao của legacy code ở một dự án thật. Khi đổi thiết kế thực tế, nên giữ codepath cũ độc lập đủ lâu để chạy shadow/canary, không “refactor cả hai cho giống nhau” rồi mất khả năng phát hiện khác biệt.

### 10.1. Phép biến đổi thuần ở ranh giới

Hàm không gọi database/network và không sửa `Line`. Nó có mutation cục bộ trong `Map` do chính hàm sở hữu; DOP **không cấm mutation được kiểm soát**. Nó cấm mơ hồ về nơi sở hữu và thời điểm biến đổi dữ liệu.

## 11. Cài đặt mới: đóng gói SoA, sort indices, reduce theo nhóm

Candidate đổi representation thành các cột có mapping theo index. Nó không dựa vào object graph trong vòng lặp xử lý sau khi pack.

### 11.1. Contract của SoA

```typescript
type LineColumns = Readonly<{
  lineIds: readonly string[];
  customerIds: readonly string[];
  units: Uint32Array;
  pricesMinor: readonly bigint[];
  paidMask: Uint8Array;
}>;

function packColumns(lines: readonly Line[]): LineColumns {
  const n = lines.length;
  const lineIds: string[] = new Array(n);
  const customerIds: string[] = new Array(n);
  const units = new Uint32Array(n);
  const pricesMinor: bigint[] = new Array(n);
  const paidMask = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const line = lines[i];

    lineIds[i] = line.lineId;
    customerIds[i] = line.customerId;
    units[i] = line.units;
    pricesMinor[i] = line.unitPriceMinor;
    paidMask[i] = line.status === "PAID" ? 1 : 0;
  }

  return {
    lineIds,
    customerIds,
    units,
    pricesMinor,
    paidMask,
  };
}
```

**Bất biến:** tại mọi vị trí `i`, `lineIds[i]`, `customerIds[i]`, `units[i]`, `pricesMinor[i]` và `paidMask[i]` đều thuộc cùng một `Line`.

Các cột typed arrays vẫn mutable ở runtime dù property type là `Readonly`; trong pha reduction, không có worker nào được sửa chúng. Nếu chạy song song, cần owner/snapshot/barrier rõ ràng. Không dùng `Object.freeze` như một thay thế bảo đảm immutability cho typed arrays.

### 11.2. Candidate aggregate

```typescript
function columnarAggregate(
  c: LineColumns
): readonly Summary[] {
  const n = c.lineIds.length;

  if (
    c.customerIds.length !== n ||
    c.units.length !== n ||
    c.pricesMinor.length !== n ||
    c.paidMask.length !== n
  ) {
    throw new Error("Các cột không đồng độ dài");
  }

  // Chỉ sort indices, giữ mapping theo row trong các cột.
  const selected: number[] = [];

  for (let i = 0; i < n; i++) {
    if (c.paidMask[i] === 1) selected.push(i);
    else if (c.paidMask[i] !== 0) {
      throw new Error("paidMask không hợp lệ");
    }
  }

  selected.sort((a, b) =>
    compareId(c.customerIds[a], c.customerIds[b]) ||
    compareId(c.lineIds[a], c.lineIds[b])
  );

  const result: Summary[] = [];
  let activeCustomer: string | null = null;
  let runningTotal = 0n;
  let runningCount = 0;

  function flush(): void {
    if (activeCustomer === null) return;
    result.push({
      customerId: activeCustomer,
      totalMinor: runningTotal,
      paidLineCount: runningCount,
    });
  }

  for (const i of selected) {
    const customerId = c.customerIds[i];

    if (activeCustomer !== customerId) {
      flush();
      activeCustomer = customerId;
      runningTotal = 0n;
      runningCount = 0;
    }

    runningTotal +=
      BigInt(c.units[i]) * c.pricesMinor[i];
    runningCount++;
  }

  flush();
  return result;
}
```

Tách hai đường thuật toán là có chủ đích:

- Legacy duyệt theo thứ tự input, dùng `Map` cho groups.
- Candidate gom cột theo index, lọc bằng mask, sort paid indices theo customer và reduce tuần tự.

Điều đó tạo cơ hội phát hiện lỗi do **chuyển đổi representation, mask, sort và group boundaries** mà một codepath duy nhất khó phát hiện.

### 11.3. Những giả định candidate đang dựa vào

- `packColumns` chỉ nhận data đã validate.
- `units` thuộc miền an toàn của `Uint32Array` (1 đến 1.000.000).
- Money được giữ bằng `bigint[]`, không ép vào float.
- IDs không bị gắn nhầm khi packing.
- Không có mutation đồng thời trong reduction.
- Aggregate không phụ thuộc input order.
- Comparator có thứ tự total ổn định theo customer ID.
- Snapshot nguồn không đổi giữa hai runs.

Với dữ liệu rất lớn, sort indices có thể tốn \(O(P\log P)\) cho \(P\) paid lines, nhiều hơn hash reduction. **Candidate không tự được gọi là tối ưu hiệu năng** chỉ vì dùng SoA. Differential tests xác nhận correctness trước; benchmark mới quyết định liệu layout/thuật toán có đáng đổi.

## 12. Comparator chuẩn hóa nhưng không che lỗi

Một comparator nguy hiểm:

```typescript
// Anti-pattern: mất thông tin nếu hai dòng có cùng customerId
// hoặc candidate trả nhiều nhóm trùng key.
const merged = new Map(result.map(x => [x.customerId, x]));
```

Nếu candidate trả hai nhóm `C-001`, `Map` giữ nhóm cuối, có thể làm mất dấu lỗi trùng group. Normalizer nên **validate uniqueness trước khi sort**.

### 12.1. Canonicalize mỗi output

```typescript
function canonicalSummaries(
  output: readonly Summary[],
  side: string
): readonly Summary[] {
  const seen = new Set<string>();

  for (const [i, s] of output.entries()) {
    if (
      typeof s.customerId !== "string" ||
      !s.customerId.startsWith("C-") ||
      !ID_RE.test(s.customerId)
    ) {
      throw new Error(
        side + "[" + i + "].customerId không hợp lệ"
      );
    }

    if (seen.has(s.customerId)) {
      throw new Error(
        side + ": customerId trùng " + s.customerId
      );
    }
    seen.add(s.customerId);

    if (
      typeof s.totalMinor !== "bigint" ||
      s.totalMinor < 0n ||
      !Number.isSafeInteger(s.paidLineCount) ||
      s.paidLineCount < 1
    ) {
      throw new Error(
        side + "[" + i + "]: summary không hợp lệ"
      );
    }
  }

  return [...output].sort((a, b) =>
    compareId(a.customerId, b.customerId)
  );
}
```

Canonicalization chỉ sort output vì **thứ tự nhóm không thuộc contract**, không được drop groups, gộp duplicates, làm tròn số tiền hoặc bỏ fields lỗi.

### 12.2. Báo mismatch theo đường dẫn

```typescript
type Mismatch = Readonly<{
  path: string;
  legacy: string;
  candidate: string;
}>;

function diffSummaries(
  a: readonly Summary[],
  b: readonly Summary[],
  maxDiffs = 20
): readonly Mismatch[] {
  const left = canonicalSummaries(a, "legacy");
  const right = canonicalSummaries(b, "candidate");
  const issues: Mismatch[] = [];

  const append = (
    path: string,
    legacy: string,
    candidate: string
  ) => {
    if (issues.length < maxDiffs) {
      issues.push({ path, legacy, candidate });
    }
  };

  if (left.length !== right.length) {
    append(
      "$.length",
      String(left.length),
      String(right.length)
    );
  }

  const max = Math.max(left.length, right.length);

  for (let i = 0; i < max && issues.length < maxDiffs; i++) {
    const x = left[i];
    const y = right[i];

    if (x === undefined || y === undefined) {
      append(
        "$[" + i + "]",
        x?.customerId ?? "<missing>",
        y?.customerId ?? "<missing>"
      );
      continue;
    }

    if (x.customerId !== y.customerId) {
      append(
        "$[" + i + "].customerId",
        x.customerId,
        y.customerId
      );
    }
    if (x.totalMinor !== y.totalMinor) {
      append(
        "$[" + i + "].totalMinor",
        x.totalMinor.toString(),
        y.totalMinor.toString()
      );
    }
    if (x.paidLineCount !== y.paidLineCount) {
      append(
        "$[" + i + "].paidLineCount",
        String(x.paidLineCount),
        String(y.paidLineCount)
      );
    }
  }

  return issues;
}
```

**Giới hạn của phiên bản so theo vị trí:** nếu output A và B có **tập customer khác nhau**, việc sort rồi ghép từng index có thể tạo nhiều thông báo lệch kế tiếp, thay vì “missing key” chính xác. Vì thế nên phân loại cardinality/key-set mismatch trước, hoặc dùng comparator keyed theo ID với kiểm tra uniqueness để có diagnostics gọn hơn. Bài tập phía sau yêu cầu nâng cấp comparator theo hướng này.

### 12.3. Vì sao dùng decimal string khi báo diff?

`BigInt` không hỗ trợ JSON serialization như một JSON number mặc định. Chuyển `bigint.toString()` giữ giá trị nguyên trong log/DTO. Không convert qua `Number` chỉ để in thông báo, vì thông báo mismatch có thể trở thành **sai bằng chứng** khi vượt \(2^{53}-1\).

### 12.4. Giới hạn log và bảo mật

`maxDiffs` tránh lưu hàng triệu mismatch rows. Với dữ liệu thật, không ghi raw payload/PII hoặc secrets; log ID đã bảo vệ, field path, sanitized/hashes và correlation ID theo policy. Nếu có nhiều mismatches, vẫn ghi **tổng số** bằng bộ đếm riêng thay vì coi 20 mẫu đầu là tổng.

## 13. Runner đối chiếu từ cùng dữ liệu đã validate

```typescript
type ComparisonResult = Readonly<{
  match: boolean;
  mismatches: readonly Mismatch[];
  legacy: readonly Summary[];
  candidate: readonly Summary[];
}>;

function runDifferential(
  rawInput: unknown
): ComparisonResult {
  // Cùng snapshot logic, validation thực hiện một lần tại biên.
  const validated = validateLines(rawInput);

  const legacy = legacyAggregate(validated);
  const candidate = columnarAggregate(
    packColumns(validated)
  );

  const mismatches = diffSummaries(
    legacy,
    candidate
  );

  return {
    match: mismatches.length === 0,
    mismatches,
    legacy,
    candidate,
  };
}
```

Một invocation:

```typescript
const fixture: readonly RawLine[] = [
  {
    lineId: "L-100", customerId: "C-001",
    units: 2, unitPriceMinor: "1500", status: "PAID",
  },
  {
    lineId: "L-101", customerId: "C-001",
    units: 1, unitPriceMinor: "2000", status: "PAID",
  },
  {
    lineId: "L-102", customerId: "C-002",
    units: 3, unitPriceMinor: "700", status: "PAID",
  },
  {
    lineId: "L-103", customerId: "C-001",
    units: 5, unitPriceMinor: "999", status: "PENDING",
  },
  {
    lineId: "L-104", customerId: "C-003",
    units: 9, unitPriceMinor: "100", status: "VOID",
  },
];

const compare = runDifferential(fixture);

if (!compare.match) {
  throw new Error(
    "Differential mismatch: " +
    compare.mismatches.map(x => x.path).join(",")
  );
}
```

### 13.1. Runner demo chưa là shadow runner production

Nó **không**:

- Lấy snapshot nhất quán giữa database và remote services.
- Đo cùng một thuật toán stateful với transactions.
- Giới hạn thời gian chạy riêng của candidate.
- Phân biệt error parity của hai implementation khi một bên throw.
- Theo dõi memory/CPU/backpressure của shadow tasks.
- Chống dữ liệu bị sửa qua aliases phức tạp ngoài mảng records đã chuẩn hóa.
- Ghi metrics/report/trace với chính sách bảo mật.

Đó là những lớp nên bổ sung khi chuyển từ **in-process differential unit test** sang **dual-run canary trong hệ có trạng thái**.

## 14. Golden tests: không để hai phía cùng sai

```typescript
import { strict as assert } from "node:assert";

const checked = runDifferential(fixture);

assert.equal(checked.match, true);

assert.deepEqual(
  checked.legacy,
  [
    {
      customerId: "C-001",
      totalMinor: 5000n,
      paidLineCount: 2,
    },
    {
      customerId: "C-002",
      totalMinor: 2100n,
      paidLineCount: 1,
    },
  ]
);

assert.deepEqual(
  checked.candidate,
  checked.legacy
);

const pendingOnly: readonly RawLine[] = [
  {
    lineId: "L-500",
    customerId: "C-777",
    units: 1,
    unitPriceMinor: "500",
    status: "PENDING",
  },
];

assert.deepEqual(
  runDifferential(pendingOnly).candidate,
  []
);

assert.deepEqual(
  runDifferential([]).candidate,
  []
);
```

Cần test invalid inputs:

```typescript
assert.throws(() => runDifferential([
  fixture[0],
  fixture[0],
]), /lineId trùng/);

assert.throws(() => runDifferential([
  { ...fixture[0], units: 1.5 },
]), /units/);

assert.throws(() => runDifferential([
  { ...fixture[0], unitPriceMinor: "001500" },
]), /unitPriceMinor/);

assert.throws(() => runDifferential([
  { ...fixture[0], status: "REFUNDED" },
]), /status/);
```

Những lỗi này được phát hiện ở **shared input validator**. Đó là kết quả đúng cho biên hợp đồng, nhưng không nên ghi chúng thành “candidate mismatch”; cả hai implementations **chưa chạy**.

## 15. Bug có chủ đích: thiếu nhân units

Một refactor SoA dễ mắc lỗi:

```typescript
// BUG: đọc price nhưng quên nhân quantity.
// Đặt ở đây để minh họa, không dùng trong candidate thật.
runningTotal += c.pricesMinor[i];
```

Với fixture `L-100` có units=2, candidate sẽ thiếu 1500 minor units cho customer `C-001`.

So sánh theo field sẽ phát hiện:

```text
path: "$[0].totalMinor"
legacy:   "5000"
candidate:"3500"
```

**Điểm cần học:** Một golden case tất cả `units=1` **không thể phát hiện bug này**. Data corpus phải chứa những giá trị ở các nhánh khác nhau: units>1, amount=0, nhiều dòng một nhóm, status khác PAID và số nguyên lớn.

### 15.1. Bug che giấu bằng tổng toàn tập

Nếu hai line thuộc hai customer bị **hoán đổi mapping customerId**, tổng tiền toàn tập có thể không đổi. Kiểm tra tổng chung không đủ; phải so per-ID/per-group.

### 15.2. Bug che giấu bằng `Map`

Nếu output candidate có hai group `C-001`, chuyển sang `Map` để so có thể làm một group bị overwrite. Comparator phải kiểm tra duplicates **trước** canonicalization.

## 16. Kiểm thử biến dạng dữ liệu: empty, invalid, boundary

Một corpus nên bao gồm ít nhất:

| Case | Vì sao quan trọng |
| --- | --- |
| Empty array | Không tạo nhóm giả 0 |
| Một PAID row | Basic sum/count |
| Một PENDING/VOID row | Không tạo nhóm khi không có PAID |
| Nhiều PAID cùng customer | Accumulation và group merge |
| Hai customers cùng số tiền | Không gộp nhầm ID |
| Đổi thứ tự rows | Independence với input order |
| Nhiều groups | Group boundary và sort |
| `unitPriceMinor="0"` | Zero hợp lệ nhưng vẫn đếm PAID row |
| `units>1` | Bắt lỗi quên multiplication |
| `units=1_000_000` | Upper bound typed array |
| 18 chữ số amount | Kiểm exact bigint, không overflow Number |
| Duplicate `lineId` | Bị từ chối trước reduce |
| Unknown status | Không bị coi mặc định là VOID |
| Missing vs explicit null | Error policy rõ |
| Float/NaN/Infinity trong units | Reject |
| Amount có leading zero/dấu âm | Reject theo contract |
| Dữ liệu lớn nhưng hợp lệ | Resource/batch boundaries |
| N không chia hết chunk size | Tail và off-by-one |
| Repeated customer keys | Hash/sort path khác nhau |
| Unicode hoặc malformed ID | Reject theo contract ví dụ |

Không cần mọi dataset chứa mọi case cùng lúc. Một bộ test tốt có **cases nhỏ để chẩn đoán lỗi**, **data generator có seed** và **workload performance đại diện**.

## 17. Metamorphic tests: so quan hệ khi chưa biết mọi output cụ thể

*Metamorphic testing* kiểm tra một phép biến đổi trên input làm thay đổi output theo một quy tắc đã biết.

Với aggregate đang xét:

### 17.1. Hoán vị dòng không được đổi tổng

Nếu các dòng có business ID độc lập và tổng dùng integer exact, mọi hoán vị của cùng tập dòng hợp lệ phải cho cùng summary.

```typescript
const reversedFixture = [...fixture].reverse();

const normal = runDifferential(fixture);
const reversed = runDifferential(reversedFixture);

assert.deepEqual(
  normal.candidate,
  reversed.candidate
);
assert.deepEqual(
  normal.legacy,
  reversed.legacy
);
```

**Không dùng property này cho event streams có thứ tự nghiệp vụ** hoặc khi phép reduction dùng float và hợp đồng đòi bit-for-bit identical theo thứ tự input.

### 17.2. Thêm dòng PENDING không đổi tổng

```typescript
const withPending: readonly RawLine[] = [
  ...fixture,
  {
    lineId: "L-999",
    customerId: "C-001",
    units: 100,
    unitPriceMinor: "999999",
    status: "PENDING",
  },
];

assert.deepEqual(
  runDifferential(withPending).candidate,
  runDifferential(fixture).candidate
);
```

Điều này chỉ đúng vì contract nói **chỉ PAID được tính**. Một hệ thống tính số *all-lines* hoặc fraud indicators có thể cần policy khác.

### 17.3. Chia batch và gộp partials

Trong ví dụ này, nếu mỗi batch có tập `lineId` không trùng và reducer trên partials gộp theo customer bằng **cộng bigint** và cộng count, kết quả phải bằng aggregate toàn bộ.

Điều kiện:

- Không sort/limit trước khi merge theo cách làm mất dòng.
- Không overflow qua number hoặc typed array quá nhỏ.
- Không bỏ nhóm/duplicate IDs khi join.
- Bảo toàn phạm vi toàn cục của uniqueness.
- Mọi partial cùng currency/semantics.

Đây là một property quan trọng khi chuyển from single-threaded legacy sang batch/parallel SoA.

## 18. Không đánh đồng “đối chiếu” với benchmark hiệu năng

Có hai pha phải phân biệt:

### Pha A — chứng minh ngữ nghĩa

```text
Same input + validation
   → legacy output
   → candidate output
   → canonical compare + independent assertions
   → mismatch count = 0 trên corpus đã chọn
```

### Pha B — đo chi phí thật

```text
Same representative workload
   → measure legacy end-to-end cost
   → measure candidate end-to-end cost
   → compare p50/p95/p99, allocations, GC, CPU, memory
   → check correctness hashes/mismatch rate
```

Đừng tối ưu hóa bằng cách:
- Bỏ validation của candidate nhưng giữ ở legacy.
- Để legacy chạy từ database, candidate chạy trên RAM đã cache.
- So throughput của random lookups với sequential scans.
- Bỏ chi phí pack/project SoA khỏi end-to-end.
- Làm tròn tiền thành `number` để đạt SIMD mà không có business approval.
- Bỏ qua error/invalid rows làm số operations ít đi.

**Một phương án chỉ đáng thay thế khi giữ contract, đạt mục tiêu vận hành và không tạo rủi ro mới ở các boundary khác.**

## 19. Khi hai cài đặt nhận state mutable: cô lập input là bắt buộc

Ví dụ aggregate trước đó dùng `readonly Line[]` và mỗi row được freeze, nên hai reductions không sửa `Line`. Nhưng trong thiết kế thực tế, legacy có thể:

- Sort mảng **in-place**.
- Cập nhật counter hoặc status trong record.
- Thêm metadata cache vào object.
- Xóa phần tử đã xử lý khỏi queue.
- Tái sử dụng buffer và sửa bytes.
- Giữ tham chiếu tới một mutable state bên ngoài.

Nếu chạy legacy trước candidate trên **cùng object graph**, candidate có thể nhìn thấy dữ liệu đã bị thay đổi. Kết quả `MATCH` hoặc `MISMATCH` khi ấy không phải bằng chứng về hai implementations trên cùng đầu vào.

### 19.1. Một ví dụ sai

```typescript
const mutableRows = [
  { id: "A", value: 3 },
  { id: "B", value: 1 },
];

// Một legacy implementation làm thay đổi input:
function legacySortInPlace(
  rows: { id: string; value: number }[]
) {
  rows.sort((a, b) => a.value - b.value);
  return rows.map(x => x.id);
}

const a = legacySortInPlace(mutableRows);
const b = mutableRows.map(x => x.id);

// b thấy mảng đã bị sort, không thấy input ban đầu.
```

### 19.2. Các cách cô lập

1. **Đưa hai hàm về transformations thuần:** tốt nhất khi khả thi.
2. **Đọc cùng immutable snapshot** với lifetime/ownership được bảo đảm.
3. **Clone có chủ đích** theo schema, bao gồm nested objects/arrays/maps/buffers.
4. **Khởi tạo hai state machines từ cùng serialized snapshot** độc lập.
5. Với dữ liệu bất đồng bộ, **chốt version/offset và external facts**.

`structuredClone` có thể hữu ích cho nhiều kiểu dữ liệu JavaScript, nhưng không có nghĩa nó sao chép được mọi loại object, resource, function, transfer semantics hoặc hidden external state. Với typed arrays/shared buffers, phải xem clone/transfer/`SharedArrayBuffer` và aliasing. Một thiết kế dễ xác minh hơn là **decode raw DTO thành hai state riêng** ở boundary đã được kiểm soát.

### 19.3. Copy làm tăng chi phí

Trong production shadow mode, clone cả payload 200 MB cho mỗi request có thể quá đắt. Có thể:

- Lấy snapshot/read-only handle được quản lý ownership.
- So trên một **sampling subset** hoặc batch nhỏ.
- Chia partitions và tính checksum/invariants từng phần.
- Chỉ lấy những fields cần để kiểm hợp đồng.
- Tận dụng immutable record/columnar snapshot đã có ở pipeline.

Tuy nhiên, tối ưu hóa snapshot **không được làm hai bên đọc khác state**.

## 20. Kiểu kết quả lỗi cũng là một phần của hợp đồng

Đoạn `runDifferential` đơn giản ở phần 13 chưa bắt riêng exception. Nếu một implementation throw, runner dừng trước khi đối chiếu hai trạng thái.

Trong môi trường thật, kết quả thường cần một union:

```typescript
type Outcome<T> =
  | Readonly<{ kind: "success"; value: T }>
  | Readonly<{
      kind: "error";
      code: string;
      retryable: boolean;
    }>;

type ComparedOutcome =
  | Readonly<{ kind: "match" }>
  | Readonly<{
      kind: "mismatch";
      category: string;
      evidence: readonly string[];
    }>
  | Readonly<{
      kind: "inconclusive";
      reason: string;
    }>;
```

### 20.1. Cần giữ phân biệt error và mismatch

| Legacy | Candidate | Cách diễn giải |
| --- | --- | --- |
| Success A | Success B, tương đương | Match |
| Success A | Success B, sai giá trị | Value mismatch |
| Success | Validation error | Error mismatch hoặc expected contract change |
| Validation error X | Validation error X | Có thể match về error policy |
| Retryable timeout | Success | Chưa chắc cùng snapshot; cần phân loại |
| Deadline exceeded | Deadline exceeded | Không tự chứng minh tương đương |
| Không có source snapshot | Có output | Inconclusive |
| Candidate crash | Legacy success | Block rollout, phân tích crash |
| Hai bên cùng trả lỗi | Hai lỗi khác code/retryability | Có thể là error mismatch |

Không nên so chuỗi message đầy đủ vì messages có thể chứa stack trace, ID, địa chỉ hoặc nội dung nội bộ khác nhau. Nên so **error code/category** và **retryable flag** theo contract.

### 20.2. Một wrapper dùng được cho pure computations

```typescript
function capture<T>(
  fn: () => T
): Outcome<T> {
  try {
    return { kind: "success", value: fn() };
  } catch (error) {
    if (error instanceof Error) {
      return {
        kind: "error",
        code: error.name,
        retryable: false,
      };
    }
    return {
      kind: "error",
      code: "UNKNOWN_THROWN_VALUE",
      retryable: false,
    };
  }
}
```

Đây chỉ là wrapper minh họa: dùng `Error.name` là coarse classification, chưa phải error contract production. Một hệ thật nên dùng các lớp error có `code` ổn định, không nuốt mọi exception thành lỗi dữ liệu. Đặc biệt, **lỗi lập trình** và **lỗi input** cần được phân loại khác.

### 20.3. Timeout cũng phải tôn trọng cancellation

Một wrapper `Promise.race([task,timeout])` có thể ngừng chờ nhưng không hủy task tính toán/I/O phía sau. Trong shadow mode, các tác vụ timeout còn chạy có thể làm tăng queue, CPU, memory và giữ input snapshots lâu hơn.

Cần contract về `AbortSignal`, giới hạn số in-flight tasks, cleanup và resource ownership. Việc candidate không thể hoàn tất trong ngân sách cũng là bằng chứng vận hành, **không được coi là match**.

## 21. Stateful differential testing: so chuỗi chuyển trạng thái

Với aggregate thuần, so final output là tương đối đủ. Với một state machine, phải xét **trật tự lệnh và trạng thái qua thời gian**.

Ví dụ ví tiền nội bộ:

```text
initial balance = 1000
CREDIT 200
DEBIT 500
DEBIT 800
```

Nếu chính sách không cho số dư âm, kết quả đúng theo chuỗi này:

```text
after CREDIT 200: 1200 (success)
after DEBIT 500:   700 (success)
after DEBIT 800:   700 (rejected: insufficient funds)
```

Một candidate cộng/trừ tất cả lệnh rồi mới kiểm tra cuối có thể sinh số âm hoặc đánh dấu lỗi sai, mặc dù phép tổng `+200-500-800` là số học xác định.

### 21.1. Các điểm đối chiếu

- Response/error **sau từng command**.
- State hash/snapshot sau từng commit hoặc checkpoint.
- Domain events có sequence/ID/causation đúng.
- Invariant balance không âm ở mọi bước.
- Idempotency khi command có key trùng.
- Không có side effects trong shadow candidate.
- Error policy với command không hợp lệ.

**Không được shuffle command stream để tạo locality** nếu operations không commutative.

### 21.2. Một reference state machine tối giản

```typescript
type WalletCommand = Readonly<{
  commandId: string;
  kind: "CREDIT" | "DEBIT";
  amountMinor: bigint;
}>;

type WalletStep = Readonly<{
  commandId: string;
  accepted: boolean;
  balanceMinor: bigint;
}>;

function referenceWallet(
  initialMinor: bigint,
  commands: readonly WalletCommand[]
): readonly WalletStep[] {
  if (initialMinor < 0n) {
    throw new Error("initialMinor không được âm");
  }

  const seen = new Set<string>();
  let balance = initialMinor;
  const trace: WalletStep[] = [];

  for (const c of commands) {
    if (
      c.commandId.length === 0 ||
      typeof c.amountMinor !== "bigint" ||
      c.amountMinor <= 0n
    ) {
      throw new Error("Wallet command invalid");
    }

    if (seen.has(c.commandId)) {
      throw new Error("Duplicate command ID trong ví dụ");
    }
    seen.add(c.commandId);

    const next = c.kind === "CREDIT"
      ? balance + c.amountMinor
      : c.kind === "DEBIT"
        ? balance - c.amountMinor
        : null;

    if (next === null) {
      throw new Error("Unknown command kind");
    }

    const accepted = next >= 0n;
    if (accepted) balance = next;

    trace.push({
      commandId: c.commandId,
      accepted,
      balanceMinor: balance,
    });
  }

  return trace;
}
```

Test:

```typescript
assert.deepEqual(
  referenceWallet(1000n, [
    { commandId: "CMD-1", kind: "CREDIT", amountMinor: 200n },
    { commandId: "CMD-2", kind: "DEBIT", amountMinor: 500n },
    { commandId: "CMD-3", kind: "DEBIT", amountMinor: 800n },
  ]),
  [
    { commandId: "CMD-1", accepted: true, balanceMinor: 1200n },
    { commandId: "CMD-2", accepted: true, balanceMinor: 700n },
    { commandId: "CMD-3", accepted: false, balanceMinor: 700n },
  ]
);
```

Ví dụ dùng `bigint` và giả định cùng đơn vị/currency. Nó **không** triển khai tiền thật, overdraft, concurrency, giao dịch database hay idempotency khi command replay. Nếu hệ thật cho phép replay duplicate commands, contract phải quy định cache kết quả theo commandId hoặc semantics khác, không dùng bản ví dụ này làm quy tắc production.

### 21.3. Đối chiếu theo trace, không chỉ số dư cuối

Hai implementations có thể cùng kết thúc `balance=700` nhưng một bên đã phát `WithdrawalAccepted` sai rồi hoàn tác ngầm; consumer bên ngoài đã thấy event đó. So final state **không đủ**. Cần so accepted/rejected, event list, version và những output đã công bố.

## 22. Shadow execution: chạy candidate nhưng không nhân đôi side effects

*Shadow mode* thường nghĩa là production tiếp tục dùng output legacy, còn candidate chạy trên cùng logical request và chỉ gửi **diagnostic outcome**.

```mermaid
flowchart LR
    R["Validated request + snapshot"] --> L["Legacy path"]
    R --> S["Candidate shadow: compute only"]
    L --> P["Authorized database commit / user response"]
    L --> C["Safe result comparison"]
    S --> C
    C --> M["Metrics + redacted mismatch event"]
```

**Không để candidate shadow**:

- Gửi email/SMS/webhook lần hai.
- Charge hoặc refund lần hai.
- Ghi database row thật ngoài một cơ chế đối chiếu được cô lập.
- Publish sự kiện ra production event bus.
- Cập nhật counters/analytics có tác dụng nghiệp vụ như một request thật.
- Tạo external resource hoặc ID mới khiến hệ thống quan sát thêm một tác động.

### 22.1. Tách phép tính khỏi effect ở interface

```typescript
type PlannedEffect = Readonly<{
  kind: "UPDATE_LEDGER" | "EMIT_EVENT";
  targetId: string;
  amountMinor: string;
}>;

type ComputedDecision = Readonly<{
  approved: boolean;
  nextStateVersion: number;
  effects: readonly PlannedEffect[];
}>;

interface EffectExecutor {
  commit(
    expectedRevision: number,
    decision: ComputedDecision
  ): Promise<void>;
}
```

Hai implementations có thể tạo `ComputedDecision` rồi comparator so chúng. **Chỉ một** đường đã được ủy quyền mới gọi `EffectExecutor.commit`.

Nếu hệ thống có external state, candidate có thể mock/stub effect executor, dùng sandbox hoặc **chỉ lập kế hoạch** tác dụng phụ. Cần kiểm tra rằng ngay cả logger/metric bên candidate cũng không tạo side effects nhạy cảm.

### 22.2. Event IDs và timestamps có thể là nondeterministic

Nếu mỗi đường tự tạo random event ID và `Date.now()` thì outputs khác dù business decision giống. Có thể:

- Chốt một `logicalNow` và deterministic ID seed cho cả hai.
- So event type/key/payload/causation theo contract, đánh dấu các field không phải semantics.
- Chỉ bỏ qua event IDs ngẫu nhiên nếu chúng thực sự **không** thuộc contract/idempotency.
- Không xóa bỏ timestamp/sequence khi có ý nghĩa trong audit.

Không “normalize” bằng cách xóa mọi field khác nhau cho đến khi test xanh.

## 23. Isolation ở database: cùng snapshot hoặc không kết luận

Nếu legacy chạy một truy vấn lúc \(t_1\), candidate chạy truy vấn khác lúc \(t_2\), database có thể đổi ở giữa.

```text
T1 legacy:  đọc order status=PAID, revision=18
T2 writer:  đổi status=VOID, revision=19
T3 candidate: đọc order status=VOID, revision=19
```

Output khác nhau là **đúng theo từng snapshot**, không chứng minh candidate bug.

### 23.1. Các chiến lược cô lập

- Đọc **một dataset đã validate** rồi truyền cho hai engines trong cùng request.
- Sử dụng cùng consistent snapshot/transaction khi database hỗ trợ.
- Lưu replay input bằng serialization có version và hash, theo chính sách bảo mật.
- Đối chiếu projection theo **source revision/offset**.
- Với event logs, replay cả hai từ cùng initial state và cùng ordered event stream.
- Với external services, chốt version/snapshot của exchange rates/policies/model weights.

### 23.2. Nhiều queries không mặc nhiên cùng snapshot

Một câu SQL join và hai câu SQL rời có thể có tính nhất quán khác nhau theo transaction/isolation level. Cụ thể, trong PostgreSQL `READ COMMITTED`, mỗi statement có thể quan sát một snapshot mới; `REPEATABLE READ` có semantics khác. Không áp quy tắc này cho mọi DBMS mà không xác minh.

### 23.3. Một snapshot pin lâu có chi phí

Nếu shadow candidate chậm và giữ transaction/database snapshot mở nhiều phút, nó có thể gây pressure lên version retention, pool connections hoặc cleanup. Không vì muốn đối chiếu mà tạo leak/độ trễ mới. Chọn thời gian thực thi và memory budget phù hợp.

## 24. Eventual consistency và kết quả đến muộn

Trong hệ có read model hoặc search index cập nhật bất đồng bộ:

```text
Source event offset: 1000
Read model A applied through: 1000
Read model B applied through: 990
```

Một phép so A/B ngay lúc này có thể trả chênh lệch hợp lý do **watermark khác**, không phải implementation bug.

### 24.1. Đối chiếu tại cùng version

Metadata cần lưu có thể gồm:

```text
sourceSchemaVersion
sourceRevision / eventOffset
aggregateId
eventSequenceRange
policyVersion
snapshotAsOfUtc
candidateBuildVersion
comparatorVersion
```

Không phải hệ nào cũng có một offset toàn cục. Với nhiều partitions, có thể cần vector watermarks hoặc quy tắc checkpoint theo từng partition; không bịa một scalar offset nếu không mô tả được consistency.

### 24.2. Late events và reordering

Nếu hệ cho phép events đến trễ, cần policy:

- So sau khi cả hai đã tới watermark đủ.
- Chấp nhận khoảng thời gian *settling* cụ thể.
- Ghi `INCONCLUSIVE` khi chưa có dữ liệu để so.
- So final stabilized projection nhưng vẫn kiểm event handling và lỗi order nếu contract yêu cầu.
- Đối chiếu per-aggregate sequence nếu thứ tự quan trọng.

**Không tạo “tolerance thời gian” để che mọi mismatch** nếu application đang bỏ event hoặc nhân đôi amount.

## 25. Metamorphic test nâng cao: chia batch, đổi số worker và order

Với một phép tổng hợp exact theo key, có thể định nghĩa phép merge:

\[
\operatorname{merge}((s_1,c_1),(s_2,c_2))
=(s_1+s_2,c_1+c_2).
\]

Vì `bigint` phép cộng trên miền số nguyên là kết hợp và giao hoán (không bị overflow kiểu số nguyên cố định), ta có thể thử:

1. Một batch tất cả rows.
2. Hai batches không trùng lines.
3. N batches theo kích thước 1, 3, 7, 64, 1024.
4. Batch sizes chạm đuôi `N=kW±1` nếu candidate vectorize.
5. Đảo thứ tự batches và merge partials.
6. Tăng số workers nhưng giữ snapshot/partition không giao nhau.

**Lưu ý:** `paidLineCount` là JS `number`; nếu có thể vượt `Number.MAX_SAFE_INTEGER` thì phải dùng `bigint` hoặc giới hạn miền. Trong demo tối đa 200.000 rows nên count an toàn.

### 25.1. Khi nào property không hợp lệ?

- Floating-point reduction có thứ tự khác, không bit-for-bit identical.
- Event stream có state transitions thứ tự.
- Top-K trước khi merge không giữ đủ candidates.
- Dedup không có global ID set và xuất hiện duplicate qua partitions.
- Tính trung vị bằng cộng các trung vị partials.
- Các phép biến đổi dùng random, time hoặc external lookups không chốt version.

**Metamorphic relation phải được suy ra từ business/algorithm contract**, không phải từ mong muốn test dễ chạy.

### 25.2. SoA/ECS cần test mapping riêng

Một stream operations có thể bao gồm:

```text
spawn E1
spawn E2
spawn E3
despawn E2
update Position(E3)
add Velocity(E1)
serialize world
```

Một ECS implementation có thể swap E3 vào row cũ của E2. Comparator phải so theo **entityId/generation/component type** chứ không so theo dense row index.

Nếu chỉ so tổng Position.x sau cùng, hoán đổi Position của E1 và E3 vẫn có thể giữ tổng không đổi. Phải so per-entity component values.

## 26. ECS differential testing: từ object entities sang archetype chunks

Một migration thường gặp:

```text
Legacy:
  Map<EntityId, {
    position?: Position,
    velocity?: Velocity,
    health?: Health
  }>

Candidate:
  archetype registry
  → chunks
  → dense columns Position/Velocity/Health
  + entityId -> chunk/row/generation index
```

### 26.1. Contract quan sát được

Mỗi entity ID còn sống phải có:

- Đúng generation và trạng thái live/dead.
- Đúng component signature.
- Đúng values của từng component.
- Đúng quan hệ/parent ID khi domain có reference.
- Đúng kết quả queries như “mọi entity có Position+Velocity”.
- Không có stale entity sau despawn.
- Không sửa world một phần khi structural changes chưa qua barrier.

### 26.2. So snapshot theo stable ID

```typescript
type EntitySnapshot = Readonly<{
  id: number;
  generation: number;
  position: Readonly<{ x: number; y: number }> | null;
  velocity: Readonly<{ x: number; y: number }> | null;
}>;

function orderEntitySnapshots(
  entities: readonly EntitySnapshot[]
): readonly EntitySnapshot[] {
  const ids = new Set<string>();

  for (const e of entities) {
    const key = e.id + ":" + e.generation;
    if (ids.has(key)) {
      throw new Error("Entity snapshot duplicated: " + key);
    }
    ids.add(key);
  }

  return [...entities].sort(
    (a, b) => a.id - b.id || a.generation - b.generation
  );
}
```

Đây là canonicalizer minh họa. Một production snapshot phải validate ID range, component fields, NaN/Infinity policy, references và **không để hai generation cùng tồn tại nếu contract cấm**. Không dùng string `id:generation` như khóa kết nối với database nếu encoding có thể collision; với numeric nonnegative integers theo miền xác nhận thì có thể thiết kế một tuple key rõ.

### 26.3. Test cần có structural churn

- Empty world.
- Một entity với mỗi signature.
- Nhiều archetypes, chunks nhỏ và lớn.
- Chunk đầy, chunk thiếu một hàng.
- Despawn ở giữa, cuối và đầu chunk.
- Swap-and-pop rồi update entity bị chuyển row.
- Reuse entity index với generation mới.
- Add/remove component đồng thời các systems theo barrier.
- Snapshot trong lúc readers còn tồn tại.
- Chạy nhiều frames, không chỉ một frame.

Test chỉ dùng world tĩnh tất cả entity cùng archetype sẽ không bắt lỗi structural migration.

## 27. SIMD và floating-point: so thế nào để không báo lỗi giả?

Trong các phép tính số thực, candidate dùng SIMD hoặc parallel reduction có thể đổi thứ tự cộng.

\[
(a+b)+c \ne a+(b+c)
\]

với floating-point hữu hạn trong một số trường hợp do rounding. Vì vậy:

- Với **tiền** và dữ liệu nguyên chính xác: đòi equality tuyệt đối theo integer/decimal contract.
- Với **vị trí vật lý** và một số thuật toán số: có thể đòi tolerance đã định nghĩa.
- Với **serialization bit-exact** hoặc reproducibility: nếu hợp đồng đòi giống bit, không dùng tolerance để bỏ qua khác biệt.
- Với **NaN/Infinity**: cần chính sách riêng, không cho chúng đi qua comparator như các con số bình thường.

### 27.1. Comparator float tránh công thức nguy hiểm

```typescript
function closeFloat(
  a: number,
  b: number,
  absTol: number,
  relTol: number
): boolean {
  if (
    !Number.isFinite(absTol) ||
    !Number.isFinite(relTol) ||
    absTol < 0 ||
    relTol < 0
  ) {
    throw new RangeError("Tolerance không hợp lệ");
  }

  if (Object.is(a, b)) return true;

  if (!Number.isFinite(a) || !Number.isFinite(b)) {
    return false;
  }

  const diff = Math.abs(a - b);
  const scale = Math.max(Math.abs(a), Math.abs(b));

  return diff <= Math.max(absTol, relTol * scale);
}
```

**Giới hạn:** Với hai số cực lớn, `a-b` có thể overflow thành Infinity; comparator sẽ trả false trừ trường hợp exact equality, phù hợp với policy bảo thủ. Nếu `relTol*scale` overflow thành Infinity do tolerance quá lớn, cần thêm giới hạn miền tolerance/dữ liệu trong production. Không lấy hai số tùy ý ngoài miền vật lý rồi cấp tolerance vô hạn để mọi thứ match.

### 27.2. Chọn tolerance dựa trên đơn vị

Ví dụ Position được đo bằng mét:

```typescript
// Chỉ dùng khi domain chấp nhận ngưỡng này.
const positionEqual = closeFloat(
  legacyPositionX,
  candidatePositionX,
  1e-6, // 1 micromet theo đơn vị mét
  1e-8
);
```

Nếu system tính toán thiên văn, màn hình pixels hoặc mô phỏng thời gian thực, tolerance cần khác. **Ngưỡng sai số là một phần hợp đồng mô hình**, không phải lựa chọn để làm benchmark xanh.

### 27.3. Tránh lỗi "relative tolerance" gần zero

Gần 0, tỷ lệ chênh lệch theo giá trị có thể lớn hoặc không xác định. Vì thế comparator dùng **absTol OR relTol** theo công thức. Cần test:

- Cả hai bằng 0.
- `-0` và `+0` theo policy.
- Một giá trị rất nhỏ gần zero.
- Giá trị có dấu trái ngược.
- Giá trị rất lớn.
- NaN, Infinity.
- Sai số vừa trong và vừa ngoài tolerance.

### 27.4. Vấn đề tích lũy qua nhiều frames

Sai khác float rất nhỏ trong một frame có thể tích lũy qua 10.000 frames và gây phân kỳ đáng kể. Cần so cả:

- Error per frame.
- Error của state sau N frames.
- Bounds về năng lượng/khối lượng hoặc invariants vật lý.
- Sự ổn định/độ nhạy với perturbations.
- Hành vi branch divergence khi một giá trị vượt threshold.

Một comparator “mỗi bước <1e-6” không tự chứng minh mô phỏng dài hạn tương đương.

## 28. Sinh dữ liệu thử có seed để dễ tái hiện mismatch

Dữ liệu thủ công hữu ích để giải thích, nhưng khó bao phủ nhiều kết hợp. Một generator xác định có thể tạo nhiều khách hàng, nhiều dòng, status và quantity khác nhau.

### 28.1. PRNG đơn giản cho demo

```typescript
class SeededRandom {
  private state: number;

  constructor(seed: number) {
    if (
      !Number.isSafeInteger(seed) ||
      seed < 0 ||
      seed > 0xffff_ffff
    ) {
      throw new RangeError("seed không hợp lệ");
    }

    this.state = (seed >>> 0) || 0x9e37_79b9;
  }

  next(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state / 0x1_0000_0000;
  }

  int(limitExclusive: number): number {
    if (
      !Number.isSafeInteger(limitExclusive) ||
      limitExclusive <= 0
    ) {
      throw new RangeError("limitExclusive không hợp lệ");
    }

    return Math.floor(this.next() * limitExclusive);
  }
}
```

Đây là PRNG **không dùng cho mục đích bảo mật**; phép chuyển continuous sample thành integer có sai lệch nhỏ theo modulo trong một số miền. Mục đích ở đây là tái lập cùng profile/seed, không phải phát sinh cryptographic tokens.

### 28.2. Generator dòng giao dịch hợp lệ

```typescript
function generatedLines(
  seed: number,
  lineCount: number,
  customerCount: number
): readonly RawLine[] {
  if (
    !Number.isSafeInteger(lineCount) ||
    lineCount < 0 ||
    lineCount > 200_000 ||
    !Number.isSafeInteger(customerCount) ||
    customerCount < 1 ||
    customerCount > 10_000
  ) {
    throw new RangeError("Đầu vào generator không hợp lệ");
  }

  const rng = new SeededRandom(seed);
  const rows: RawLine[] = [];

  for (let i = 0; i < lineCount; i++) {
    const customer = rng.int(customerCount);
    const mode = rng.int(10);

    rows.push({
      lineId: "L-" + String(i).padStart(6, "0"),
      customerId: "C-" + String(customer).padStart(5, "0"),
      units: 1 + rng.int(100),
      unitPriceMinor: String(rng.int(1_000_000)),
      status: mode < 7
        ? "PAID"
        : mode < 9
          ? "PENDING"
          : "VOID",
    });
  }

  return rows;
}
```

Đối chiếu trên nhiều seed:

```typescript
for (const seed of [1, 2, 3, 42, 2026, 9999]) {
  const rows = generatedLines(seed, 5000, 250);
  const comparison = runDifferential(rows);

  assert.equal(
    comparison.match,
    true,
    "Mismatch ở seed=" + seed
  );
}
```

**Hạn chế của generator:** IDs gần đều, trạng thái không tương quan với popularity, không có long-tail money, không tạo real event order hoặc concurrent mutations. Muốn dùng để dự báo production, cần sinh theo **workload profile** với skew, correlations, payload size, hot keys và time; trong bài này generator là công cụ **tìm lỗi correctness** bằng nhiều kết hợp hợp lệ.

### 28.3. Golden seed không thay independent oracle

Ngay cả 100.000 random inputs có thể không tạo tình huống cần thiết như customer có 0 paid lines, amount tối đa 18 chữ số, duplicate ID hoặc một group đặc biệt có sai sort boundary. Giữ các **hand-crafted edge cases**, property tests và seed cases; không trông chờ random sinh đủ mọi tình huống hiếm.

## 29. Thu nhỏ counterexample để tìm nguyên nhân

Khi một test 50.000 rows báo mismatch, debugging sẽ khó nếu chỉ có log 100 MB.

*Shrinking* là tìm một **input nhỏ hơn vẫn tái hiện mismatch**, ví dụ:

```text
Initial:
  50.000 rows, mismatch C-123

After reducing irrelevant rows:
  4 rows across C-123

Minimal:
  L-44, C-123, units=2, price=1500, PAID
```

Khi chỉ còn một dòng `units=2`, lỗi candidate quên nhân quantity trở nên rõ.

### 29.1. Quy trình rút gọn

1. Lưu **seed, generator version, profile** và một bản input có quyền truy cập phù hợp.
2. Xác định **mismatch predicate** ổn định (không phụ thuộc timing/side effects).
3. Loại một nửa rows; nếu mismatch còn, tiếp tục trên nửa cần thiết.
4. Giảm numeric magnitudes/strings/status combinations.
5. Giữ schema validity, uniqueness, references và data dependencies.
6. Kiểm tra lại minimal case với golden oracle.
7. Thêm case đã rút gọn vào regression corpus.

### 29.2. Không shrink phá thứ tự event

Với stateful trace, loại bỏ một command tạo account sẽ làm các command sau invalid, khiến mismatch mới không liên quan. Shrinker phải hiểu **phụ thuộc giữa events và preconditions** hoặc dùng operation-sequence model đã được thiết kế để shrink.

### 29.3. Không lưu input nhạy cảm tràn lan

Nếu mismatch xảy ra trên production traffic, nguyên tắc **data minimization** vẫn áp dụng. Có thể lưu sanitized field paths, synthetic/replayed inputs, hashes hoặc snapshots trong kho bảo vệ có retention/ACL rõ, không tự đăng raw customer data lên issue tracker.

## 30. So output có keys, không so bằng vị trí ngẫu nhiên

Comparator của phần 12 dùng sort và so theo index. Khi tập keys khác nhau, nó báo nhiều mismatch lan truyền.

Một comparator cải tiến có thể:

1. Validate cả hai outputs độc lập.
2. Tạo map key → summary **sau khi đã xác nhận key duy nhất**.
3. Lấy union of keys.
4. Với từng key: so missing/extra trước, rồi so fields.
5. Không merge duplicates, không default missing thành zero.
6. Báo tổng mismatch count và một số samples có giới hạn.

### 30.1. Ví dụ keyed comparator

```typescript
function keyedDiff(
  legacy: readonly Summary[],
  candidate: readonly Summary[]
): readonly Mismatch[] {
  const a = canonicalSummaries(legacy, "legacy");
  const b = canonicalSummaries(candidate, "candidate");

  const am = new Map(a.map(x => [x.customerId, x]));
  const bm = new Map(b.map(x => [x.customerId, x]));

  // Unique đã được canonicalSummaries kiểm tra.
  const keys = new Set([
    ...am.keys(),
    ...bm.keys(),
  ]);

  const issues: Mismatch[] = [];

  for (const key of [...keys].sort(compareId)) {
    const x = am.get(key);
    const y = bm.get(key);

    if (x === undefined || y === undefined) {
      issues.push({
        path: "$[" + key + "]",
        legacy: x ? "present" : "missing",
        candidate: y ? "present" : "missing",
      });
      continue;
    }

    if (x.totalMinor !== y.totalMinor) {
      issues.push({
        path: "$[" + key + "].totalMinor",
        legacy: x.totalMinor.toString(),
        candidate: y.totalMinor.toString(),
      });
    }

    if (x.paidLineCount !== y.paidLineCount) {
      issues.push({
        path: "$[" + key + "].paidLineCount",
        legacy: String(x.paidLineCount),
        candidate: String(y.paidLineCount),
      });
    }
  }

  return issues;
}
```

**Lưu ý:** Phiên bản minh họa này xây toàn bộ danh sách issues, phù hợp unit tests với tập nhỏ. Một production shadow runner có thể cần giới hạn số samples, đếm tổng theo category và stream diff batches. Không log toàn bộ millions keys hoặc raw fields.

### 30.2. Kiểm tra khóa ở đúng miền

Nếu record ID có thể chứa ký tự tùy ý, đưa ID trực tiếp vào path `$[key]` có thể làm log mơ hồ. Một log protocol tốt có structured fields `entityKey` và `field` riêng; dữ liệu nhạy cảm cần được hash/redact theo policy.

### 30.3. Không bỏ nhóm zero một cách tùy tiện

Nếu contract yêu cầu mọi customer có record với `totalMinor=0` kể cả khi không có PAID lines, comparator không được bỏ zero groups. Trong ví dụ, nhóm chỉ được tạo khi có PAID, kể cả line price bằng 0; vì thế `totalMinor=0,paidLineCount>=1` **khác** một customer không xuất hiện.

## 31. Differential testing tại boundary serialization

Ngay cả khi cả hai reducers cùng trả `bigint` chính xác, DTO/wire layer có thể đưa ra kết quả khác.

```typescript
type SummaryDto = Readonly<{
  customerId: string;
  totalMinor: string;
  paidLineCount: number;
}>;

function toDto(s: Summary): SummaryDto {
  return {
    customerId: s.customerId,
    totalMinor: s.totalMinor.toString(),
    paidLineCount: s.paidLineCount,
  };
}
```

Một candidate khác dùng `Number(s.totalMinor)` rồi serialize JSON number có thể **mất precision** khi tiền vượt \(2^{53}-1\), mặc dù reducer trước đó tính đúng.

### 31.1. Đối chiếu theo từng ranh giới

```text
Raw input
  → decode/validate
  → domain compute
  → domain output
  → DTO projection
  → JSON/binary encoding
  → network response
```

Có thể chạy compare tại:

- **Domain output:** tìm lỗi thuật toán/grouping.
- **DTO output:** tìm lỗi missing field/units/version.
- **Encoded bytes:** tìm lỗi canonicalization/endianness nếu contract yêu cầu.
- **Consumer observable behavior:** tìm lỗi interpretation sau decode.

Nhờ vậy, khi mismatch xảy ra biết bước nào đã làm thay đổi thông tin.

### 31.2. SQL và Java/TypeScript phải giữ cùng numeric semantics

Nếu legacy aggregate chạy ở database với `NUMERIC`, candidate chạy trong TypeScript với `bigint` hoặc Java với `BigDecimal/BigInteger`, cần kiểm tra:

- Input string vs number, scale và rounding.
- `SUM` trên NULL/empty groups.
- Overflow của `INTEGER/BIGINT` cố định.
- Currency và exchange rate versions.
- Timestamp precision, timezone và khoảng lọc.
- Collation/Unicode/ID comparison.
- Group cardinality khi JOIN 1:N.

Một **mismatch do SQL JOIN fanout** có thể trông giống lỗi candidate; dùng một **golden oracle độc lập** để xác định phía sai.

## 32. Triển khai theo giai đoạn: offline → shadow → canary → cutover

Một migration an toàn có nhiều lớp bằng chứng.

### 32.1. Giai đoạn 1 — offline corpus

- Fixture tính tay và invalid inputs.
- Property/metamorphic tests.
- Seeded random data, multiple distributions.
- So sánh output theo contract.
- So memory/latency ở môi trường kiểm thử.
- Fix mọi mismatch chưa giải thích được trước bước kế tiếp.

### 32.2. Giai đoạn 2 — shadow read-only

- Legacy vẫn quyết định response/commit.
- Candidate nhận **cùng validated input/snapshot** trong sampled requests.
- Candidate **không** phát side effects nghiệp vụ.
- So outcome, schema version, invariants và errors.
- Thu counters theo category với giới hạn privacy/cardinality.
- Giới hạn CPU/heap/timeout để shadow không làm chậm primary path quá mức.

### 32.3. Giai đoạn 3 — canary

Một tỷ lệ nhỏ requests/tenants/chunks được phục vụ bằng candidate thật nếu:

- Contract và monitoring đã đạt.
- Có fallback an toàn khi cần.
- Data format/write compatibility đã được kiểm tra.
- Schema evolution/rollout có kế hoạch.
- Có rollback/roll-forward decision rõ.
- Canary traffic có profile đủ đại diện, không chỉ nhóm dễ.

### 32.4. Giai đoạn 4 — ramp up và cutover

- Tăng dần lượng traffic candidate theo điều kiện quan sát.
- Theo dõi mismatch rate, error rate, p95/p99, DB/CPU/GC, correctness KPIs.
- Duy trì shadow sampling hoặc rollback window nếu có giá trị.
- Chỉ xóa legacy path khi đủ bằng chứng consumer/data compatibility và monitoring.

### 32.5. Shadow không bảo đảm side effects có cùng semantics

Trong shadow mode, candidate không thật sự commit nên **chưa chứng minh** nó xử lý retries, transaction conflicts, outbox publication hoặc network failures đúng trong production. Cần integration tests/canary có kiểm soát riêng cho những hiệu ứng này.

## 33. Canary cần xét selection bias

Nếu chỉ thử candidate trên requests đơn giản, mismatch rate thấp không có nghĩa nó đúng cho mọi người dùng.

Đặc điểm cần phân tầng:

| Trục | Ví dụ |
| --- | --- |
| Volume | Nhỏ/trung bình/lớn, payload long-tail |
| Tenant/customer skew | Hot vs cold keys, tenant lớn |
| Schema version | Dữ liệu lịch sử và dữ liệu mới |
| Time | Peak/off-peak, timezone boundary |
| Domain state | PAID/PENDING/VOID/REFUNDED nếu supported |
| Access pattern | Sequential/batch/random, active mask |
| ECS state | Archetype dày/ít, structural churn |
| Concurrency | Contended vs disjoint updates |
| Error path | Validation reject, timeout, retry, cancellation |
| Environment | CPU architecture, runtime version, DB setup |

Không nhất thiết copy raw production data để đại diện: dùng **aggregate distributions đã được phê duyệt** và synthetic fixtures. Nhưng khi dùng sample shadow traffic, cần biết sampling có đang loại các requests lỗi/slow hoặc customer groups đặc biệt không.

### 33.1. Một vấn đề: sampling chỉ những request đã thành công

Nếu legacy timeout trước khi tạo kết quả và runner chỉ lấy những request success, bộ shadow không bao giờ nhìn thấy failure paths. Kết luận “không có mismatch” chỉ áp dụng cho tập **đã được chọn**, có thể bỏ qua phần nguy hiểm nhất.

### 33.2. Shadow overhead cũng là một metric

Dù candidate không quyết định response, nó vẫn tiêu tốn CPU/RAM/DB query và có thể tăng latency legacy. Vì thế phải đo:

- Shadow start/completion/timeout rate.
- In-flight shadow tasks và queue depth.
- CPU/heap/external buffer tăng thêm.
- DB/network reads tăng thêm.
- Legacy p95/p99 trước/sau bật shadow.
- Sample coverage theo nhóm workload.

Không tự cho shadow 100% traffic nếu production không đủ tài nguyên.

## 34. Metrics và tiêu chí dừng / chuyển giai đoạn

Một bộ metrics được gắn `candidateBuildVersion`, `comparatorVersion`, `schemaVersion` và profile category có thể gồm:

| Metric | Ý nghĩa |
| --- | --- |
| `compare_attempts` | Số cặp được định đối chiếu |
| `compare_completed` | Có đủ hai outcomes và cùng snapshot |
| `matches` | Số cặp đạt contract |
| `value_mismatches` | Sai giá trị per-ID/per-field |
| `missing_or_extra` | Sai cardinality/keys |
| `error_mismatches` | Khác success/error semantics |
| `inconclusive` | Không so được, tách riêng |
| `candidate_timeouts` | Candidate vượt ngân sách |
| `shadow_queue_depth` | Nguy cơ backlog |
| `sample_coverage` | Tỷ lệ từng loại workload có dữ liệu |
| `latency_p50/p95/p99` | Độ trễ từng codepath/end-to-end |
| `allocations/GC/memory` | Chi phí representation mới |
| `side_effect_count` | Chỉ một đường commit đúng số lần |
| `invariant_violations` | Sai business invariants |
| `candidate_error_rate` | Tính ổn định vận hành |

### 34.1. Mẫu báo cáo minh bạch

```text
Candidate: soa-v4
Comparator: semantic-summary-v2
Source snapshot: checked per request
Attempts:       100000
Completed:       98000
Matches:         97995
ValueMismatch:       3
MissingOrExtra:       2
Inconclusive:       2000
CandidateTimeout:   800 (nằm trong inconclusive nếu policy vậy)
Decision: BLOCKED — còn 5 mismatch cần điều tra
```

Số liệu trên chỉ **minh họa cấu trúc báo cáo**, không phải kết quả thử nghiệm thật. Nếu 800 timeouts thuộc 2.000 inconclusive, không được cộng chúng như những nhóm độc lập để suy denominator.

### 34.2. Tính mismatch rate đúng mẫu số

Một định nghĩa có thể là:

\[
r_{\mathrm{mismatch}}
=
\frac{\text{mismatched comparisons}}
{\text{completed comparable pairs}}.
\]

Nhưng phải báo kèm:

- `attempted` và `completed`.
- Inconclusive/timeout rates.
- Tỷ lệ mẫu theo workload group.
- Khoảng thời gian và version.
- Mức nghiêm trọng từng loại mismatch.

Nếu 80% attempts inconclusive, mismatch rate tính trên 20% còn lại **không đủ** để tuyên bố candidate an toàn cho toàn bộ traffic.

### 34.3. “Không thấy mismatch” chưa phải chứng minh zero risk

Với \(n\) lần thử **độc lập** và không có lỗi, một xấp xỉ thống kê phổ biến cho upper 95% failure probability là khoảng \(3/n\) (*rule of three*), trong những giả định phù hợp. Nhưng production requests thường **không độc lập**, hot keys/tenants và bug rare-path có thể khiến sampling bias nghiêm trọng.

Không dùng xấp xỉ này để hứa mức tin cậy tuyệt đối; tập trung vào **coverage, worst-case/invariant tests và tiêu chí business được duyệt**.

## 35. Phân tích sai khác có hệ thống: đừng sửa comparator để giấu bug

Khi phát hiện mismatch:

1. Xác minh **hai bên dùng cùng snapshot/version/policy**.
2. Kiểm tra input đã được validate theo cùng contract.
3. Phân loại category và field/key bị lệch.
4. Tìm input nhỏ nhất tái hiện.
5. Dùng independent oracle/hand calculation xác định phía sai.
6. Kiểm tra representation packing, ID mapping, numeric semantics, ordering, aliasing.
7. Sửa nguyên nhân trong implementation.
8. Thêm golden/regression case.
9. Chạy lại corpus và representative workload.
10. Chỉ sửa comparator nếu **hợp đồng đối chiếu** thật sự sai hoặc chưa đủ.

### 35.1. Những hướng điều tra phổ biến

| Triệu chứng | Giả thuyết đầu tiên cần kiểm |
| --- | --- |
| Sai amount đúng bội số units | Quên nhân quantity hoặc double count |
| Tổng toàn tập đúng, per-customer sai | Nhầm key mapping/join fanout |
| Chỉ lỗi khi N không chia hết W | SIMD tail/mask bounds |
| Chỉ lỗi sau despawn | ECS swap/row mapping |
| Chỉ lỗi trên dữ liệu lớn | Integer overflow, resource limits |
| Chỉ lỗi ở giờ giao ngày | Timezone/precision/filter boundary |
| Chỉ lỗi khi có `null` | Different null semantics/default |
| Chỉ lỗi dưới concurrency | Shared mutable state, race, snapshot |
| Chỉ lỗi khi chạy batches khác size | Partial aggregation/merge |
| Chỉ lỗi khi request retry | Side-effect idempotency/duplicate event |
| Không tái hiện với same seed | External time/random, test isolation, race |
| Cả hai codepaths cùng sai golden | Shared assumption/validator/domain bug |

### 35.2. Khi nào được coi khác biệt là expected?

Chỉ khi có:

- Business owner phê duyệt thay đổi semantics.
- Contract/API/schema version rõ.
- Consumer compatibility hoặc migration plan.
- Golden examples cho behavior mới.
- Comparator profile tách cũ/mới minh bạch.
- Rollout/cutover evidence.

**Không tạo một allowlist bỏ qua các fields quan trọng** chỉ vì muốn giảm mismatch count.

## 36. Checklist triển khai đối chiếu hai cách cài đặt

| Giai đoạn | Câu hỏi kiểm tra |
| --- | --- |
| **Hợp đồng** | Đầu ra nào phải giống tuyệt đối, đầu ra nào có tolerance? |
| **Identity** | Keys có unique? Comparator có bắt missing/extra/duplicates? |
| **Đơn vị** | Currency, minor units, timestamp precision, enum, nullable? |
| **Cùng input** | Snapshot/version/offset/policy có giống nhau? |
| **Cô lập state** | Legacy/candidate có thể sửa data chung không? |
| **Effects** | Candidate shadow có bị chặn ghi/email/charge/events? |
| **Reference** | Golden oracle có độc lập với hai implementations? |
| **Validation** | Unknown/missing/invalid được xử lý đúng policy? |
| **Normalization** | Có bỏ mất field, group, ID hoặc lỗi không? |
| **Error parity** | Success/reject/retryable/panic được phân loại? |
| **Float/SIMD** | Tolerance theo domain, NaN/Infinity, tails? |
| **ECS/SoA** | Row mapping, generation, component signatures, ownership? |
| **Batch** | Chia/merge/reorder có bảo toàn semantics? |
| **Concurrency** | Mutations/snapshot/barrier/retry/cancellation an toàn? |
| **Corpus** | Edge cases, seeds, skew, tail, invalids và golden data? |
| **Repro** | Run ID, build, seed, generator/comparator version lưu? |
| **Metrics** | Match/mismatch/inconclusive, severity và coverage? |
| **Performance** | Pack/project, CPU, GC, DB I/O, p95/p99 đo công bằng? |
| **Shadow** | Timeouts, in-flight queue, resource budget, privacy? |
| **Rollout** | Exit criteria, canary, fallback, rollback/roll-forward? |

Một workflow hoàn chỉnh phải giữ **bằng chứng về nguyên nhân**, không chỉ một cờ `testPassed=true`.

## 37. Bài tập thực hành

### Bài tập 1: Định nghĩa contract tương đương

Một service chuyển từ mảng object sang SoA để tính doanh thu theo customer.

**Yêu cầu:** Liệt kê các field phải so tuyệt đối, field nào có thể khác thứ tự biểu diễn, và vì sao currency phải cùng đơn vị.

**Gợi ý:** Customer ID, totalMinor, lineCount; thứ tự groups chỉ được bỏ qua nếu API không cam kết.

### Bài tập 2: Golden oracle

Dùng fixture từ phần 7 gồm hai dòng PAID của C-001, một dòng PAID của C-002 và các dòng PENDING/VOID.

**Yêu cầu:** Tính output bằng tay rồi chạy `legacyAggregate` và `columnarAggregate`; giải thích vì sao cần oracle thứ ba.

**Gợi ý:** C-001=5000/2 lines, C-002=2100/1 line; hai implementations có thể cùng sai.

### Bài tập 3: Bắt lỗi quên quantity

Candidate dùng `runningTotal += pricesMinor[i]`.

**Yêu cầu:** Tạo một input tối thiểu phát hiện sai khác; dự đoán đường dẫn diff và giá trị mong đợi.

**Gợi ý:** Một dòng `units=2, price=1500` đã đủ.

### Bài tập 4: Không che duplicate IDs

Candidate trả hai summary cùng `customerId`.

**Yêu cầu:** Vì sao `new Map(output.map(...))` nguy hiểm? Thêm assertion uniqueness trước sort/keyed comparison.

**Gợi ý:** Map giữ entry cuối, làm mất một output row.

### Bài tập 5: Missing khác zero

Một customer chỉ có PENDING lines; candidate xuất thêm group `totalMinor=0,paidLineCount=0`.

**Yêu cầu:** Kết quả có tương đương với legacy không? Dựa vào contract nào để quyết định?

**Gợi ý:** Ví dụ không tạo nhóm cho customer không có PAID; đó là extra group.

### Bài tập 6: Kiểu số lớn

Một line có price 18 chữ số và units=2.

**Yêu cầu:** So bigint với cách chuyển qua `Number`; vì sao comparator cũng phải tránh `Number` khi log diff?

**Gợi ý:** Number không giữ mọi integer lớn chính xác; dùng decimal string cho DTO/log.

### Bài tập 7: Shuffle property

Hoán vị rows của fixture nhưng giữ tất cả IDs và giá trị.

**Yêu cầu:** Test cả legacy/candidate vẫn trả cùng summary. Khi nào phép hoán vị không hợp lệ?

**Gợi ý:** Stateful event streams có thứ tự.

### Bài tập 8: Chia batch

Chia 1000 rows thành 1, 2, 7 và 64 batches, aggregate partial rồi merge.

**Yêu cầu:** Viết merge theo customer, so output với full aggregate; xử lý uniqueness xuyên batch.

**Gợi ý:** Sum/count bằng số nguyên exact, không merge duplicates raw lines không đúng.

### Bài tập 9: Error parity

Legacy trả validation error, candidate thành công do default `null` thành zero.

**Yêu cầu:** Phân loại mismatch và nêu vì sao không được “normalize” hai kết quả thành total=0.

**Gợi ý:** Error policy là một phần business contract.

### Bài tập 10: Mutable input

Legacy sort in-place rồi candidate chạy trên cùng array.

**Yêu cầu:** Đề xuất test isolation và giải thích tại sao cần snapshot trước khi chạy cả hai.

**Gợi ý:** Clone/decode độc lập, hoặc immutable input ownership.

### Bài tập 11: ECS ID mapping

World có E1,E2,E3, candidate despawn E2 rồi swap E3 vào row cũ của E2.

**Yêu cầu:** Comparator phải dùng key gì? Những field nào cần so sau compaction?

**Gợi ý:** Entity ID+generation, component signature và per-entity values; không dùng dense row.

### Bài tập 12: SIMD tail

W=8, N=7,8,9,15,16,17.

**Yêu cầu:** Thiết kế golden scalar reference và kiểm candidate vectorized không bỏ sót/đọc quá buffer.

**Gợi ý:** Test các N gần ranh giới W.

### Bài tập 13: Float tolerance

Một simulation cập nhật Position với float32 ở candidate, float64 ở legacy.

**Yêu cầu:** Chọn abs/rel tolerance có ý nghĩa vật lý và test NaN, Infinity, near-zero, large-magnitude, N frames.

**Gợi ý:** Không dùng một tolerance vô hạn; kiểm accumulated error.

### Bài tập 14: Wallet trace

Chạy CREDIT 200, DEBIT 500, DEBIT 800 từ balance 1000.

**Yêu cầu:** So từng state/accepted flag, không chỉ final balance. Nếu candidate chấp nhận debit cuối rồi hoàn tác, có tương đương không?

**Gợi ý:** Response/events sau từng command có thể đã khác.

### Bài tập 15: Shadow side effects

Một endpoint có thể gửi email và ghi ledger.

**Yêu cầu:** Thiết kế `computeDecision` ở cả hai engines và một `EffectExecutor` duy nhất; vì sao dual-write nối tiếp không tự atomic?

**Gợi ý:** Shadow chỉ compute/compare, không commit.

### Bài tập 16: Snapshot lệch

Legacy đọc record revision 18, candidate đọc revision 19.

**Yêu cầu:** Phân loại kết quả so sánh và thiết kế cách dùng consistent snapshot/replay.

**Gợi ý:** INCONCLUSIVE trước khi nói candidate sai.

### Bài tập 17: Read model eventual consistency

A đã áp event offset 1000, B mới áp 990.

**Yêu cầu:** Khi nào được compare? Với partitioned event logs cần metadata nào?

**Gợi ý:** Cùng source offset hoặc vector watermarks, settling policy.

### Bài tập 18: Shrinking

Seed 42 tạo 50.000 lines và mismatch ở C-007.

**Yêu cầu:** Thiết kế shrinker giữ schema valid, IDs unique và customer/group dependencies; tạo minimal regression fixture.

**Gợi ý:** Loại unrelated customers trước; sau đó giảm lines và magnitude values.

### Bài tập 19: Mismatch rate

Có 10.000 attempted compares, 8.000 completed, 4 mismatches, 2.000 inconclusive.

**Yêu cầu:** Tính mismatch rate trên comparable pairs và giải thích vì sao báo cả incompletion rate.

**Gợi ý:** \(4/8000=0.05\%\); \(2000/10000=20\%\) inconclusive. Chưa đủ kết luận cho mọi traffic.

### Bài tập 20: Canary và rollback

Candidate giữ đúng output trong offline test nhưng p99 latency tăng 35% dưới peak; một số shadow tasks timeout.

**Yêu cầu:** Có nên cutover ngay không? Đề xuất exit criteria và điều tra trước khi ramp traffic.

**Gợi ý:** Correctness chỉ là điều kiện cần; latency, CPU, memory, queue, timeouts và fallback phải đáp ứng SLO.

## 38. Ghi nhớ

**Chạy đối chiếu hai cách cài đặt** là biện pháp kiểm tra việc thay đổi thuật toán và representation **có giữ đúng hợp đồng dữ liệu và những hành vi quan sát được hay không**.

Những nguyên tắc cần giữ:

- **Định nghĩa tương đương trước khi code:** identity, units, nulls, order, error policy, trạng thái và side effects.
- **So cùng input và cùng snapshot:** không để legacy sửa state khiến candidate đọc một thế giới khác.
- **Có oracle độc lập:** differential match không tự chứng minh cả hai đúng; golden cases và invariants bổ sung.
- **Comparator không được che lỗi:** kiểm duplicates/missing/extra trước khi sort/map; không gộp mặc định thành zero hoặc làm tròn tiền.
- **Tách computation khỏi effects:** shadow candidate chỉ tính và so, không gửi lại email, charge hay commit.
- **DOP giúp tạo boundary rõ:** validated DTO → domain values → SoA/ECS/batch → output projection; các phép đổi đều có điểm kiểm chứng.
- **Giữ stable identity:** ECS chunk row có thể đổi khi compact, entity ID/generation không được đổi nghĩa.
- **Chọn tolerance có nghĩa:** exact money/integer cần exact equality; float/SIMD chỉ được chấp nhận sai số trong miền đã công bố.
- **Kiểm thử nhiều tầng:** hand fixtures, seeded corpus, property/metamorphic tests, stateful traces, integration và production shadow/canary.
- **Phân biệt MATCH, MISMATCH và INCONCLUSIVE:** snapshot lệch hoặc thiếu dữ liệu không được tính là một lần kiểm chứng thành công.
- **Đo hiệu năng sau correctness:** SoA/batch/SIMD có thể tăng tốc một kernel nhưng thêm conversion, I/O hoặc contention; benchmark trên workload đại diện.
- **Rollout có điều kiện:** giữ metric coverage, mismatch, errors, latency và một kế hoạch fallback/rollback rõ trước khi bỏ legacy.

Trong **DATA_ORIENTED_PROGRAMMING**, mục tiêu cuối cùng không phải thay object bằng arrays cho bằng được, mà là **tách hợp đồng dữ liệu khỏi cách cài đặt và chứng minh sự thay đổi không làm biến dạng ý nghĩa dữ liệu**. Khi hai codepaths được chạy trên cùng dữ liệu, so bằng quy tắc đúng và mỗi mismatch có thể tái hiện, ta có cơ sở vững chắc hơn để lựa chọn giữa thiết kế dễ hiểu, bố trí bộ nhớ hiệu quả, xử lý theo lô và SIMD mà không đánh đổi tính đúng đắn.


