# Chuyển đổi dữ liệu qua các bước di trú có thể kiểm tra

> **Chương:** Tiến hóa lược đồ  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Thiết kế những bước di trú dữ liệu có phiên bản, đầu vào/đầu ra và bất biến rõ ràng; kiểm tra từng bước, triển khai an toàn trên dữ liệu đang sống, phát hiện sai lệch và phục hồi khi một đợt chuyển đổi chưa hoàn tất.

Một ứng dụng đang lưu đơn hàng theo schema V1. Bản phát hành mới cần schema V3: tên trường rõ hơn, số tiền có đơn vị được công bố và thời điểm được chuẩn hóa để tính toán. Dễ viết một đoạn script đọc bản ghi cũ, sửa vài field rồi ghi đè toàn bộ. Nhưng nếu một phần dữ liệu lịch sử không hợp lệ, nếu ứng dụng cũ vẫn đang ghi schema cũ, hoặc nếu script dừng sau 37% dữ liệu thì sao? Làm thế nào biết tổng tiền và trạng thái thanh toán không bị đổi nghĩa? Một lần chạy lại có an toàn không? Có thể xác nhận kết quả **trước khi xóa dữ liệu nguồn** không?

Điểm mấu chốt của bài này là coi **di trú dữ liệu (data migration)** như một chuỗi **phép chuyển đổi có hợp đồng** chứ không chỉ là một script chạy một lần:

```text
Dữ liệu cũ
  |
  v
[validate V1]
  |
  v
[MIGRATE 1 → 2] -- kiểm tra schema V2 và bất biến
  |
  v
[MIGRATE 2 → 3] -- kiểm tra schema V3 và bất biến
  |
  v
[đối soát giá trị nghiệp vụ]
  |
  v
Dữ liệu V3 được công bố theo kế hoạch triển khai
```

Mỗi phép chuyển đổi nên trả lời: **đọc từ schema nào, tạo schema nào, giữ bất biến gì, gặp dữ liệu thiếu thì làm sao, chạy lại có an toàn không và lấy bằng chứng thành công ở đâu**.

Cách tiếp cận này liên hệ trực tiếp với **Data-Oriented Programming (DOP)**: hợp đồng biểu diễn tường minh, transformations có thể kiểm thử, ít trạng thái mutable không kiểm soát và ranh giới rõ giữa dữ liệu miền nghiệp vụ, lược đồ lưu trữ/trao đổi và layout tối ưu như SoA, ECS hay batch.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **schema change**, **data migration**, **application rollout**, **backfill** và **format conversion**.
2. Đặc tả một bước di trú bằng phiên bản đầu vào/đầu ra, tiền điều kiện, bất biến, hậu điều kiện và chính sách lỗi.
3. Thiết kế chuỗi chuyển đổi **V1 → V2 → V3** thay vì một tập sửa đổi khó theo dõi.
4. Viết validator và migration function TypeScript trên dữ liệu `unknown`, với các phép chuyển đổi kiểm soát độ chính xác và ý nghĩa.
5. Phân biệt **tính xác định**, **idempotency**, **retry safety**, **atomicity** và **reversibility**.
6. Thiết kế backfill theo batch/chunk có checkpoint, định danh ổn định, thống kê và xử lý lỗi.
7. Xử lý trường hợp **ứng dụng vẫn ghi dữ liệu trong lúc backfill**, không để bản backfill cũ ghi đè dữ liệu mới.
8. Giải thích chiến lược **expand → migrate → contract**, khả năng chạy cùng lúc của nhiều phiên bản ứng dụng và điểm cắt chuyển.
9. Xây kế hoạch xác minh gồm schema validation, đối soát, kiểm tra toàn vẹn tham chiếu, canary và kiểm thử tương thích.
10. Lựa chọn rollback, roll-forward, restore hay compensation theo tính chất dữ liệu và phạm vi phát hành.
11. Đánh giá di trú SQL, JSON/event log, SoA/ECS và định dạng nhị phân mà không đánh đồng layout nội bộ với schema bền vững.
12. Đo hiệu năng backfill nhưng không đánh đổi correctness, khả năng vận hành và bảo mật dữ liệu.

## 2. “Tiến hóa lược đồ” gồm nhiều việc khác nhau

**Schema** ở đây là hợp đồng cho một tập dữ liệu: trường nào tồn tại, kiểu và đơn vị ra sao, giá trị nào hợp lệ, mối quan hệ nào phải bảo toàn và cách đọc theo phiên bản nào.

Một thay đổi có thể tác động nhiều nơi:

| Việc thay đổi | Ví dụ | Có cần di trú dữ liệu cũ? |
| --- | --- | --- |
| **Code-only refactor** | Đổi từ `Map` sang SoA để quét nhanh | Có thể không, nếu wire/storage schema giữ nguyên |
| **Schema extension** | Thêm trường nullable `salesChannel` | Có thể chỉ cần rollout; cần backfill nếu hợp đồng mới đòi |
| **Rename field** | `id` → `orderId` | Cần mapping hoặc compatibility layer |
| **Semantic change** | `price` từ đơn vị chính sang minor units | Cần phép đổi có kiểm chứng, có thể mất thông tin |
| **Type/encoding change** | ISO timestamp → epoch milliseconds | Cần xác định precision, timezone và miền giá trị |
| **Storage migration** | Tách bảng, tạo index mới | Cần thay DDL và có thể backfill/đối soát |
| **Format upgrade** | JSON V1 → binary V2 | Cần decoder/encoder và chiến lược lưu lịch sử |
| **Event schema evolution** | `OrderPaid` thêm nguồn thanh toán | Cần chính sách đọc/replay event cũ |

Không phải mọi sửa đổi cột đều là di trú dữ liệu, cũng không phải mọi di trú đều cần làm thay đổi schema public. Chuyển dữ liệu giữa layout AoS và SoA trong RAM có thể chỉ là **chuyển representation nội bộ**. Ngược lại, đổi đơn vị tiền trong một field giữ nguyên tên là **thay đổi ngữ nghĩa nghiêm trọng**.

### 2.1. Ba đối tượng phải được phiên bản hóa theo nhu cầu

1. **Dữ liệu đã lưu:** một row/file/event thực sự dùng schema nào.
2. **Bộ đọc và ghi:** application version hiểu/ghi được schema nào.
3. **Quy tắc nghiệp vụ:** một thay đổi nghĩa, thang đơn vị hay thuật toán lịch sử cần áp dụng theo policy nào.

Dùng mỗi nhãn “v3” cho cả ba có thể gây mơ hồ. Một ứng dụng mới có thể **đọc cả V1 và V3**, nhưng **chỉ ghi V3**; điều đó khác với việc mọi dữ liệu trong kho đã thành V3.

## 3. Định nghĩa một bước di trú có thể kiểm tra

Ta có thể xem bước \(M_{a\to b}\) là:

\[
M_{a\to b}: D_a^{valid}\longrightarrow D_b^{valid}.
\]

Trong đó:

- \(D_a^{valid}\): dữ liệu **đúng hợp đồng** schema nguồn.
- \(D_b^{valid}\): dữ liệu **đúng hợp đồng** schema đích.
- \(M_{a\to b}\): phép chuyển đổi có logic và điều kiện lỗi được ghi rõ.

Một bước tốt có:

1. **Source schema:** phiên bản, loại record, byte encoding nếu cần.
2. **Preconditions:** số/chuỗi/enum nào được chấp nhận; có cần lookup ngoài không?
3. **Transformation:** mapping từng field; chọn nguồn authoritative.
4. **Preserved invariants:** ID, đơn vị, tổng tiền, quan hệ tham chiếu, thứ tự sự kiện.
5. **Postconditions:** bản ghi kết quả hợp lệ với schema đích và không vi phạm miền nghiệp vụ.
6. **Error policy:** reject, quarantine, repair có xét duyệt hay retry?
7. **Operational metadata:** migration ID, run ID, source revision, batch ID, thống kê.
8. **Rollback/forward plan:** còn giữ nguồn không, có thể đảo ngược không, cần restore đâu?

### 3.1. Di trú là phép biến đổi, không phải kiểu ép

```typescript
// Không phải migration:
const updated = oldValue as NewSchema;

// Chỉ thay quan điểm của TypeScript, không thay dữ liệu runtime.
```

Tương tự, đổi tên field bằng SQL mà không kiểm tra ý nghĩa, nullability, consumer cũ và bản ghi lỗi cũng chưa đủ để khẳng định di trú thành công.

### 3.2. Kiểm tra từng bước hay chỉ ở cuối?

Nếu chỉ validate V3, một lỗi ở bước V1→V2 có thể bị che khuất bởi bước V2→V3. Kiểm tra sau mỗi bước cho biết **bước nào đã làm sai dữ liệu**:

```mermaid
flowchart TD
    A["Input V1"] --> B["Validate V1"]
    B -->|Sai| X["Quarantine + báo đường dẫn lỗi"]
    B -->|Đúng| C["Migrate V1 → V2"]
    C --> D["Validate V2 + invariant V1/V2"]
    D -->|Sai| Y["Dừng trước commit"]
    D -->|Đúng| E["Migrate V2 → V3"]
    E --> F["Validate V3 + invariant V1/V3"]
    F -->|Sai| Z["Dừng trước commit"]
    F -->|Đúng| G["Commit version V3"]
```

Với migration chạy trên hàng triệu bản ghi, validate nghiêm ngặt ngay **trước ghi** và có kiểm tra đối soát sau ghi. Không nên đổi `schemaVersion` trước khi nội dung thật sự đạt chuẩn mới.

## 4. Chọn những bất biến được bảo toàn

**Bất biến (invariant)** là điều phải đúng trước và sau một phép chuyển đổi; nó không nhất thiết là toàn bộ bytes hoặc tên field giống nhau.

Ví dụ một đơn hàng:

| Bất biến | Cách kiểm tra |
| --- | --- |
| Identity | `orderId` không đổi khi rename từ `id` |
| Tiền | Decimal minor units giữ **cùng giá trị nguyên** |
| Currency | V1 có hợp đồng chỉ VND → V2 ghi rõ `"VND"` |
| Thời điểm | ISO UTC milliseconds và epoch milliseconds biểu diễn cùng instant |
| Payment state | `"new"` → `"PENDING"`, `"paid"` → `"PAID"` |
| Cardinality | Một bản ghi nguồn tạo đúng một bản ghi đích |
| Reference integrity | Khóa ngoài vẫn trỏ đến entity hợp lệ |
| Revision | Không ghi đè thay đổi mới hơn bằng bản snapshot cũ |

Không nên chỉ so số record hoặc độ dài JSON. Hai triệu rows đều có thể tồn tại, nhưng số tiền đã bị nhân nhầm 100 lần.

### 4.1. Bất biến phải phản ánh lịch sử thực

Nếu V1 **chưa từng lưu currency** và không có bằng chứng rằng mọi amount đều là VND, không được tự thêm `currency:"VND"` cho toàn bộ dữ liệu. Đó là **bịa nghĩa dữ liệu**.

Bài thực hành dưới đây giả định rõ: *hợp đồng lịch sử V1 lưu duy nhất tiền VND theo minor units đã quy định*. Chỉ nhờ giả định đó, bước V1→V2 mới có quyền làm tường minh currency VND.

Nếu dữ liệu lịch sử thực tế pha nhiều tiền tệ mà thiếu thông tin, cần lookup theo nguồn đáng tin, manual repair hoặc đánh dấu unknown, không được suy luận tùy tiện.

## 5. Ví dụ xuyên suốt: ba phiên bản Order

Chúng ta thiết kế một ví dụ tương đối nhỏ để tập trung vào tính kiểm tra được.

### 5.1. Schema V1 — dữ liệu lịch sử

```json
{
  "schemaVersion": 1,
  "id": "ORD-ABC123",
  "amountVndMinor": "120000",
  "createdAt": "2026-02-14T10:30:00.000Z",
  "status": "new"
}
```

**Hợp đồng V1**:

- `id` là business ID theo định dạng `ORD-...`.
- `amountVndMinor` là **chuỗi thập phân nguyên không âm, đã chuẩn hóa**; VND là đơn vị duy nhất.
- `createdAt` là UTC ISO 8601 chính xác đến milliseconds và biểu diễn chuẩn hóa.
- `status` chỉ có `"new"` và `"paid"`.

### 5.2. Schema V2 — tên/nhóm trường rõ hơn

```json
{
  "schemaVersion": 2,
  "orderId": "ORD-ABC123",
  "total": {
    "currency": "VND",
    "minorUnits": "120000"
  },
  "createdAt": "2026-02-14T10:30:00.000Z",
  "paymentStatus": "PENDING"
}
```

Bước V1→V2 thay đổi cấu trúc tên field và tường minh đơn vị đã có ở hợp đồng V1. **Không đổi amount và instant**.

### 5.3. Schema V3 — thời điểm thuận tiện cho xử lý

```json
{
  "schemaVersion": 3,
  "orderId": "ORD-ABC123",
  "total": {
    "currency": "VND",
    "minorUnits": "120000"
  },
  "createdAtEpochMs": 1771065000000,
  "paymentStatus": "PENDING"
}
```

Bước V2→V3 đổi biểu diễn thời gian từ chuỗi ISO UTC chuẩn hóa sang số nguyên epoch milliseconds, nhưng **không đổi instant**.

**Lưu ý:** Timestamp trong ví dụ phải được tính từ ISO thật, không được nhập tùy ý nếu cần bảo đảm cùng instant; code di trú phía dưới tự thực hiện phép tính. Một số JSON trình bày ở đây là minh họa cấu trúc, còn kiểm thử xác nhận chính xác bằng parser và `Date` trên runtime.

### 5.4. Vì sao chọn hai bước thay vì một bước gộp?

- V1→V2 chỉ xử lý mapping field và semantics currency/status.
- V2→V3 chỉ xử lý format thời gian.
- Validator V2 bắt lỗi ngay sau phép chuyển đầu.
- Một consumer V2 có thể dùng được ở giai đoạn chuyển tiếp nếu cần.
- Khi có dữ liệu lỗi, biết bước nào phải sửa, tránh thay quá nhiều thứ trong một commit.

Không nhất thiết mọi thay đổi một field phải thành một version. Đơn vị chia bước nên đủ **nhỏ để kiểm chứng**, đồng thời giữ tính nhất quán của schema đích.

## 6. Kiểu dữ liệu TypeScript cho các phiên bản

Các ví dụ từ phần 6 đến phần 12 được thiết kế để ghép vào cùng một TypeScript module.

```typescript
type PaymentV1 = "new" | "paid";
type PaymentV2 = "PENDING" | "PAID";

type OrderV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  amountVndMinor: string;
  createdAt: string;
  status: PaymentV1;
}>;

type MoneyV2 = Readonly<{
  currency: "VND";
  minorUnits: string;
}>;

type OrderV2 = Readonly<{
  schemaVersion: 2;
  orderId: string;
  total: MoneyV2;
  createdAt: string;
  paymentStatus: PaymentV2;
}>;

type OrderV3 = Readonly<{
  schemaVersion: 3;
  orderId: string;
  total: MoneyV2;
  createdAtEpochMs: number;
  paymentStatus: PaymentV2;
}>;

type VersionedOrder = OrderV1 | OrderV2 | OrderV3;
```

`schemaVersion` là **discriminant** của union. TypeScript giúp compiler hạn chế việc dùng field V1 ở code chỉ nhận V3, nhưng chỉ có tác dụng **compile time**. Input JSON từ file/database/network vẫn là `unknown` cho đến khi được validate runtime.

### 6.1. Tách schema source khỏi type domain

Trong một ứng dụng thật, `OrderV3` là **hợp đồng dữ liệu đã lưu/trao đổi**. Domain model nội bộ có thể dùng `bigint`, `Date`/epoch, hash index hoặc SoA. Không nên ép ứng dụng dùng chuỗi `minorUnits` làm representation cho mọi phép tính chỉ vì storage schema dùng chuỗi.

Migration function được phép tạo wire/storage value chuẩn hóa, còn application load path có thể map tiếp sang một domain object do service sở hữu.

## 7. Ranh giới tin cậy: validator nhận `unknown`

`JSON.parse` chỉ kiểm tra cú pháp. Một bản ghi có `schemaVersion:3` vẫn có thể thiếu `total`, chứa amount sai hay timestamp ngoài miền.

Ta dùng validator chạy được và có lỗi theo đường dẫn field.

### 7.1. Primitive guards

```typescript
function invalid(path: string, reason: string): never {
  throw new Error(path + ": " + reason);
}

function objectAt(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    invalid(path, "phải là object");
  }

  return value as Record<string, unknown>;
}

function exactKeys(
  value: Record<string, unknown>,
  required: readonly string[],
  path: string
): void {
  const expected = new Set(required);
  for (const key of Object.keys(value)) {
    if (!expected.has(key)) {
      invalid(path + "." + key, "trường không được hỗ trợ");
    }
  }
  for (const key of required) {
    if (!Object.prototype.hasOwnProperty.call(value, key)) {
      invalid(path + "." + key, "thiếu trường bắt buộc");
    }
  }
}

function stringAt(value: unknown, path: string): string {
  if (typeof value !== "string") {
    invalid(path, "phải là chuỗi");
  }
  return value;
}

const ORDER_ID_RE = /^ORD-[A-Z0-9]{6,20}$/;
const MINOR_RE = /^(0|[1-9][0-9]*)$/;
const UTC_MILLI_RE =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/;

function orderIdAt(value: unknown, path: string): string {
  const s = stringAt(value, path);
  if (!ORDER_ID_RE.test(s)) {
    invalid(path, "order ID không đúng hợp đồng");
  }
  return s;
}

function minorAt(value: unknown, path: string): string {
  const s = stringAt(value, path);
  if (s.length > 18 || !MINOR_RE.test(s)) {
    invalid(path, "minor units phải là số nguyên không âm chuẩn hóa");
  }
  // Max là 999999999999999999 minor units.
  return s;
}

function epochFromIso(value: unknown, path: string): number {
  const text = stringAt(value, path);

  if (!UTC_MILLI_RE.test(text)) {
    invalid(path, "yêu cầu ISO UTC dạng YYYY-MM-DDTHH:mm:ss.sssZ");
  }

  const epoch = Date.parse(text);
  if (
    !Number.isFinite(epoch) ||
    new Date(epoch).toISOString() !== text
  ) {
    invalid(path, "thời điểm không hợp lệ/không chuẩn hóa");
  }

  return epoch;
}

function isoFromEpoch(value: unknown, path: string): string {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value)
  ) {
    invalid(path, "epoch milliseconds phải là số nguyên an toàn");
  }

  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) {
    invalid(path, "epoch milliseconds nằm ngoài miền Date");
  }

  const iso = date.toISOString();
  if (!UTC_MILLI_RE.test(iso)) {
    invalid(path, "không biểu diễn được bằng ISO 4 chữ số năm");
  }

  return iso;
}
```

Một công cụ production có thể thu thập nhiều lỗi thay vì fail-fast, nhưng nên có **giới hạn số lỗi được lưu/log** và không đưa toàn bộ dữ liệu nhạy cảm vào thông báo lỗi.

### 7.2. Phạm vi của các guard

`exactKeys` chọn **strict schema**: unknown field bị từ chối để phát hiện schema sai. Một hệ có forward compatibility khác có thể chấp nhận unknown fields theo policy. Không được lặng lẽ đổi strict sang tolerant mà không kiểm thử compatibility.

`objectAt` phù hợp khi đầu vào tới từ `JSON.parse` hoặc cấu trúc object đơn giản. Nếu nhận object runtime không đáng tin với custom getters/proxy, việc truy cập property còn có thể kích hoạt side effects; biên hệ thống nên chỉ nhận dữ liệu đã qua bộ decode phù hợp và giới hạn payload trước parse.

### 7.3. Độ dài và số nguyên lớn

Các amount lưu dưới dạng **chuỗi thập phân chuẩn hóa** để JSON không làm tròn số lớn. Validator giới hạn tối đa 18 chữ số trước khi bất kỳ phép chuyển bigint nào xảy ra, không cho phép dấu cộng, dấu trừ hoặc số 0 đầu.

Giới hạn miền lượng tiền không thể suy từ `number` TypeScript. Nếu nghiệp vụ chấp nhận số âm cho refund, cần một **schema riêng hoặc quy tắc rõ**, không lén bỏ dấu âm vào schema order amount.

## 8. Validate V1, V2 và V3 độc lập

Một ưu điểm lớn của migration theo bước là mỗi phiên bản có thể được kiểm tra **trước hoặc sau** một phép đổi.

```typescript
function readV1(input: unknown): OrderV1 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "id", "amountVndMinor",
     "createdAt", "status"],
    "$"
  );

  if (o.schemaVersion !== 1) {
    invalid("$.schemaVersion", "cần V1");
  }
  const id = orderIdAt(o.id, "$.id");
  const amountVndMinor = minorAt(
    o.amountVndMinor,
    "$.amountVndMinor"
  );
  const createdAt = stringAt(o.createdAt, "$.createdAt");
  epochFromIso(createdAt, "$.createdAt");

  if (o.status !== "new" && o.status !== "paid") {
    invalid("$.status", "status V1 không hợp lệ");
  }

  return Object.freeze({
    schemaVersion: 1,
    id,
    amountVndMinor,
    createdAt,
    status: o.status,
  });
}

function readMoneyV2(value: unknown, path: string): MoneyV2 {
  const o = objectAt(value, path);
  exactKeys(o, ["currency", "minorUnits"], path);

  if (o.currency !== "VND") {
    invalid(path + ".currency", "ví dụ chỉ hỗ trợ VND");
  }

  return Object.freeze({
    currency: "VND",
    minorUnits: minorAt(o.minorUnits, path + ".minorUnits"),
  });
}

function paymentAt(value: unknown, path: string): PaymentV2 {
  if (value !== "PENDING" && value !== "PAID") {
    invalid(path, "paymentStatus không hợp lệ");
  }
  return value;
}

function readV2(input: unknown): OrderV2 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "orderId", "total",
     "createdAt", "paymentStatus"],
    "$"
  );
  if (o.schemaVersion !== 2) {
    invalid("$.schemaVersion", "cần V2");
  }

  const createdAt = stringAt(o.createdAt, "$.createdAt");
  epochFromIso(createdAt, "$.createdAt");

  return Object.freeze({
    schemaVersion: 2,
    orderId: orderIdAt(o.orderId, "$.orderId"),
    total: readMoneyV2(o.total, "$.total"),
    createdAt,
    paymentStatus: paymentAt(
      o.paymentStatus, "$.paymentStatus"
    ),
  });
}

function readV3(input: unknown): OrderV3 {
  const o = objectAt(input, "$");
  exactKeys(
    o,
    ["schemaVersion", "orderId", "total",
     "createdAtEpochMs", "paymentStatus"],
    "$"
  );
  if (o.schemaVersion !== 3) {
    invalid("$.schemaVersion", "cần V3");
  }

  const epochText = isoFromEpoch(
    o.createdAtEpochMs,
    "$.createdAtEpochMs"
  );

  return Object.freeze({
    schemaVersion: 3,
    orderId: orderIdAt(o.orderId, "$.orderId"),
    total: readMoneyV2(o.total, "$.total"),
    createdAtEpochMs: epochFromIso(
      epochText,
      "$.createdAtEpochMs"
    ),
    paymentStatus: paymentAt(
      o.paymentStatus, "$.paymentStatus"
    ),
  });
}
```

### 8.1. Tại sao validate từng schema thay vì một “super-object”?

Nếu dùng một type có mọi field optional:

```typescript
type Everything = {
  schemaVersion?: number;
  id?: string;
  orderId?: string;
  amountVndMinor?: string;
  total?: unknown;
  createdAt?: string;
  createdAtEpochMs?: number;
};
```

ta dễ tạo trạng thái **không thuộc bất kỳ phiên bản hợp lệ nào**, ví dụ `schemaVersion=3` nhưng chỉ có `createdAt` của V1.

Một tagged union với validator theo version giúp phân biệt dữ liệu cũ **có chủ đích** với dữ liệu **hỏng/hỗn hợp**.

### 8.2. Không dùng schemaVersion để bỏ qua validation

`schemaVersion:3` không chứng minh các trường còn lại đúng V3. Consumer vẫn phải validate V3 (hoặc có mức tin cậy/verification tương ứng trong hệ thống lưu trữ đã được kiểm soát). Đặc biệt, dữ liệu nhận từ network hoặc đọc từ kho lịch sử có thể chứa những record được ghi dở hoặc sinh bởi code cũ lỗi.

## 9. Bước thứ nhất: V1 → V2, mapping không mất thông tin

```typescript
function migrate1To2(source: OrderV1): OrderV2 {
  // Tiền điều kiện: source đã được readV1/validate.
  return Object.freeze({
    schemaVersion: 2,
    orderId: source.id,
    total: Object.freeze({
      currency: "VND" as const,
      minorUnits: source.amountVndMinor,
    }),
    createdAt: source.createdAt,
    paymentStatus:
      source.status === "new" ? "PENDING" : "PAID",
  });
}
```

Ta không tính lại tiền bằng `Number`, không đổi timestamp và không tạo giá trị currency từ suy đoán. `"VND"` được lấy từ **hợp đồng V1 đã xác nhận**.

### 9.1. Kiểm tra bất biến ngay sau bước 1

```typescript
function assert1To2(before: OrderV1, after: OrderV2): void {
  if (
    before.id !== after.orderId ||
    before.amountVndMinor !== after.total.minorUnits ||
    after.total.currency !== "VND" ||
    before.createdAt !== after.createdAt ||
    (before.status === "new" ? "PENDING" : "PAID") !==
      after.paymentStatus
  ) {
    throw new Error("M1→2 phá bất biến nghiệp vụ");
  }
}

function migrateAndCheck1To2(source: OrderV1): OrderV2 {
  const output = readV2(migrate1To2(source));
  assert1To2(source, output);
  return output;
}
```

Điểm quan trọng: **validation V2** kiểm tra output có hình dạng đúng; **invariant assertion** kiểm tra output **giữ đúng ý nghĩa từ nguồn**. Một bản ghi V2 có amount hợp lệ vẫn có thể sai nếu migration đã nhân số tiền lên 100 lần.

## 10. Bước thứ hai: V2 → V3, đổi biểu diễn thời gian

```typescript
function migrate2To3(source: OrderV2): OrderV3 {
  const epochMs = epochFromIso(
    source.createdAt,
    "$.createdAt"
  );

  return Object.freeze({
    schemaVersion: 3,
    orderId: source.orderId,
    total: Object.freeze({
      currency: source.total.currency,
      minorUnits: source.total.minorUnits,
    }),
    createdAtEpochMs: epochMs,
    paymentStatus: source.paymentStatus,
  });
}

function assert2To3(before: OrderV2, after: OrderV3): void {
  if (
    before.orderId !== after.orderId ||
    before.total.currency !== after.total.currency ||
    before.total.minorUnits !== after.total.minorUnits ||
    before.paymentStatus !== after.paymentStatus ||
    before.createdAt !==
      isoFromEpoch(after.createdAtEpochMs, "$.createdAtEpochMs")
  ) {
    throw new Error("M2→3 phá bất biến nghiệp vụ");
  }
}

function migrateAndCheck2To3(source: OrderV2): OrderV3 {
  const output = readV3(migrate2To3(source));
  assert2To3(source, output);
  return output;
}
```

Không được lấy một thời điểm local chưa có timezone và tự giả định UTC. Ví dụ hợp lệ vì **V2 đã định nghĩa createdAt là UTC ISO milliseconds chuẩn hóa**.

### 10.1. Nếu V2 có microseconds thì sao?

JavaScript `Date` làm việc ở millisecond precision. Nếu V2 chứa timestamp với 6 chữ số phần thập phân, chuyển thẳng sang `number epochMs` sẽ **mất precision**.

Lúc ấy cần lựa chọn:

- Dùng epoch microseconds dạng `bigint` trong RAM, serialize integer string hoặc binary integer.
- Tách seconds + nanoseconds với schema rõ.
- Chấp nhận làm tròn theo một business contract được duyệt.
- Từ chối migration tự động nếu phép mất precision không được cho phép.

**Không có phép di trú “đúng” khi source chứa thông tin mà target không thể giữ và domain chưa cho phép mất thông tin.**

## 11. Pipeline nâng cấp từ V1, V2 hoặc V3 về V3

Đích là một hàm nhận dữ liệu chưa tin cậy, nhận diện version, chạy các bước cần thiết, rồi trả một V3 đã kiểm tra.

```typescript
type UpgradeResult = Readonly<{
  value: OrderV3;
  appliedSteps: readonly string[];
}>;

function upgradeOrder(input: unknown): UpgradeResult {
  const header = objectAt(input, "$");
  const version = header.schemaVersion;

  if (version === 1) {
    const v1 = readV1(input);
    const v2 = migrateAndCheck1To2(v1);
    const v3 = migrateAndCheck2To3(v2);

    if (
      v1.id !== v3.orderId ||
      v1.amountVndMinor !== v3.total.minorUnits ||
      v1.createdAt !==
        isoFromEpoch(v3.createdAtEpochMs, "$.createdAtEpochMs")
    ) {
      throw new Error("V1→V3 phá bất biến xuyên bước");
    }

    return {
      value: v3,
      appliedSteps: ["1->2", "2->3"],
    };
  }

  if (version === 2) {
    const v2 = readV2(input);
    return {
      value: migrateAndCheck2To3(v2),
      appliedSteps: ["2->3"],
    };
  }

  if (version === 3) {
    return {
      value: readV3(input),
      appliedSteps: [],
    };
  }

  invalid("$.schemaVersion", "phiên bản không được hỗ trợ");
}
```

### 11.1. Những bảo đảm mà ví dụ thật sự có

- Các bước được thực hiện theo thứ tự, từ version nguồn đến V3.
- Dữ liệu sai schema được từ chối trước khi ra output.
- Mỗi bước kiểm tra đúng schema đích và bất biến giá trị tương ứng.
- V3 được đọc qua validator; không tự thay đổi những bản ghi đã ở V3.
- Hàm **không ghi database, không gửi message và không sửa input** theo đường thông thường với object JSON/POJO.

### 11.2. Những bảo đảm mà ví dụ **chưa có**

- Không tự bảo đảm người gọi được authorization trên order ID.
- Không validate kích thước/độ sâu byte payload trước parse.
- Không tự đưa dữ liệu vào một transaction storage.
- Không xử lý unknown historical versions ngoài V1/V2/V3.
- Không cấp checkpoint/backfill để restart trên hàng triệu bản ghi.
- Không có chính sách với business records bị thay đổi đồng thời.
- Không chứng minh các object runtime tùy ý có getter/proxy side effects.
- Không tính chính xác mọi semantics thời gian ngoài miền ISO UTC milliseconds.

Đó là các trách nhiệm của **biên hệ thống và pipeline vận hành**, không nên giấu trong một hàm `upgradeOrder` đơn lẻ.

## 12. Kiểm thử đơn vị và kiểm tra thành phần của pipeline

```typescript
import { strict as assert } from "node:assert";

const oldRecord: unknown = {
  schemaVersion: 1,
  id: "ORD-ABC123",
  amountVndMinor: "120000",
  createdAt: "2026-02-14T10:30:00.000Z",
  status: "new",
};

const result = upgradeOrder(oldRecord);

assert.deepEqual(result.appliedSteps, ["1->2", "2->3"]);
assert.equal(result.value.schemaVersion, 3);
assert.equal(result.value.orderId, "ORD-ABC123");
assert.equal(result.value.total.currency, "VND");
assert.equal(result.value.total.minorUnits, "120000");
assert.equal(result.value.paymentStatus, "PENDING");
assert.equal(
  new Date(result.value.createdAtEpochMs).toISOString(),
  "2026-02-14T10:30:00.000Z"
);

// Đọc V3 đã hợp lệ không được chạy lại migration.
const again = upgradeOrder(result.value);
assert.deepEqual(again.appliedSteps, []);
assert.deepEqual(again.value, result.value);

// V2 cũng đi được đường nâng cấp riêng.
const v2 = migrateAndCheck1To2(readV1(oldRecord));
const fromV2 = upgradeOrder(v2);
assert.deepEqual(fromV2.appliedSteps, ["2->3"]);
assert.deepEqual(fromV2.value, result.value);

// Invalid input phải bị từ chối; không tự sửa ngầm.
assert.throws(() => upgradeOrder({
  ...oldRecord,
  amountVndMinor: "00120000",
}), /amountVndMinor/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  status: "reversed",
}), /status/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  createdAt: "2026-02-30T10:30:00.000Z",
}), /createdAt/);

assert.throws(() => upgradeOrder({
  ...oldRecord,
  schemaVersion: 99,
}), /schemaVersion/);
```

Một kiểm thử tốt không chỉ xem `schemaVersion===3`. Nó phải so giá trị nghiệp vụ, kể cả thời điểm và số tiền, đồng thời kiểm tra dữ liệu sai được từ chối đúng cách.

### 12.1. Đừng “làm tròn” mọi lỗi thành một record mặc định

Ví dụ:

```typescript
// Sai khi dữ liệu tiền không xác định:
const amount = BigInt(rawAmount || "0");
```

Nếu `rawAmount` thiếu hoặc không đọc được, gán `0` khiến một bản ghi hỏng thành hợp lệ giả. Hãy **quarantine** bản ghi, log ID và đường dẫn lỗi theo chính sách, hoặc dùng quy trình repair có bằng chứng và xét duyệt.

## 13. Tính xác định, idempotency, retry safety và reversibility

Bốn khái niệm này liên quan nhưng khác nhau.

| Tính chất | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Deterministic** | Cùng input và quy tắc cho cùng output | V1 amount `"120000"` luôn thành V2 cùng amount |
| **Idempotent** | Lặp tác động không đổi kết quả sau lần đầu | Đọc V3 rồi nâng cấp vẫn là V3 |
| **Retry-safe** | Chạy lại sau lỗi không phá dữ liệu, không nhân đôi tác động phụ | Storage update có version guard/transaction |
| **Reversible** | Có đủ thông tin/logic để quay lại giá trị nguồn | Rename field không mất dữ liệu có thể đảo trong miền tương thích |

### 13.1. Hàm pure không làm cả backfill idempotent

`migrate1To2` là phép đổi dữ liệu, nhưng pipeline có thể:

```text
read V1
write V2
send email
update analytics counter
```

Chạy lại pipeline có thể gửi email hai lần hoặc tăng counter hai lần, dù giá trị V2 giống nhau.

Cần phân biệt **idempotency của phép biến đổi trên giá trị** với **idempotency của các side effects và transaction**.

### 13.2. Không phải mọi phép di trú đảo ngược được

Nếu đổi:

```text
2026-02-14T10:30:00.123456Z
             ↓ truncate to ms
2026-02-14T10:30:00.123Z
```

thì phần microseconds đã bị bỏ. Không thể khôi phục chính xác từ V3. Tương tự:

- Xóa field không lưu ở đâu.
- Gộp nhiều trạng thái cũ thành một trạng thái mới.
- Làm tròn currency.
- Chuẩn hóa ID mà xóa phân biệt chữ hoa/thường.
- Gom event theo nhóm và bỏ thứ tự lịch sử.

Một migration mất thông tin cần **approval, backup, kế hoạch phục hồi/đối soát**; không hứa reverse function khi dữ liệu không đủ.

## 14. Tiền điều kiện lịch sử và dữ liệu bẩn

Mô hình bài học giả định mọi V1 đúng định dạng. Dữ liệu production lâu năm có thể không đồng nhất:

```text
Row A: status = "new"
Row B: status = "paid"
Row C: status = "Paid"   (lỗi lịch sử)
Row D: createdAt = "2026-02-30..."
Row E: amountVndMinor = "120000.00"
Row F: currency không được lưu nhưng nghiệp vụ từng cho phép USD
```

Mỗi trường hợp đòi **chính sách rõ**:

| Loại sai | Có thể tự sửa? | Yêu cầu |
| --- | --- | --- |
| Chữ hoa/thường không nhất quán | Chỉ khi hợp đồng lịch sử chứng minh cùng nghĩa | Mapping explicit và test |
| Ngày không tồn tại | Không bằng “Date.parse tự chỉnh” | Quarantine/lookup nguồn lịch sử |
| Decimal scale không rõ | Không | Xác nhận đơn vị và rounding |
| Thiếu foreign key | Không tự tạo thực thể giả | Referential integrity repair |
| Dữ liệu trùng ID | Không tự lấy dòng cuối | Quy tắc dedup có bằng chứng |
| Unknown enum | Không gán ngẫu nhiên default | Manual review hoặc schema mới |
| Định dạng số có dấu phẩy | Chỉ theo locale lịch sử đã biết | Parser/version cụ thể |

### 14.1. Quarantine là một kết quả có ích

Một migration batch có thể báo:

```text
totalRead=100000
validTransformed=99971
quarantined=29
failedToWrite=0
committed=99971
```

Điều đó **chưa phải completed migration của toàn tập**, nhưng là kết quả trung thực. Cần xác định các bản ghi quarantine có được phép tồn tại sau cutover hay bắt buộc phải sửa, và ai chịu trách nhiệm xử lý.

Không nên silently drop 29 records để số committed trùng con số “kỳ vọng” đã bị giảm theo cách không công bố.

## 15. Quan hệ giữa schema version và trạng thái của kho

Khi vận hành chuyển đổi, phải nhìn ít nhất ba số:

- **Schema version của từng record** (nếu dữ liệu cho phép nhiều bản cùng tồn tại).
- **Storage schema version** (bảng/cột/index nào đã tồn tại).
- **Application read/write capability** (bản ứng dụng đang chạy đọc/ghi được các version nào).

Một timeline có thể là:

```text
Ngày 1:
  DB có cột V1, ứng dụng A đọc/ghi V1.

Ngày 2:
  DB thêm cột/bảng V2, ứng dụng B đọc được V1+V2.

Ngày 3:
  Writer mới ghi V2, backfill rows cũ dần về V2.

Ngày 4:
  Verify toàn bộ dữ liệu đủ điều kiện.

Ngày 5:
  Chuyển readers sang V2.

Ngày 6:
  Sau rollback window, bỏ đường V1.
```

Một row V2 đúng không có nghĩa **toàn bộ ứng dụng cũ đã an toàn khi cột V1 bị drop**. Tương thích phải xét các consumer khác nhau: batch jobs, dịch vụ downstream, jobs theo lịch, analytics, event replayers, exports và các bản ứng dụng còn tồn tại.

## 16. Chiến lược expand → migrate → contract

Đây là một mẫu triển khai hữu ích khi hệ thống vẫn hoạt động trong lúc thay schema.

### 16.1. Expand: mở rộng, chưa phá consumer cũ

- Tạo cột/bảng/schema mới **mà không xóa cấu trúc cũ**.
- Triển khai bộ đọc hiểu cả hai dạng hoặc projection tương ứng.
- Cài thêm validation và metrics, thử canary.
- Không tự đổi nghĩa của cột đang được consumer cũ sử dụng.
- Tính đến các ràng buộc index, nullability và database locking khi triển khai DDL.

### 16.2. Migrate: chuyển dữ liệu theo batch, đối soát

- Chuyển source records có phiên bản/revision được xác nhận.
- Dùng batch có giới hạn, checkpoint và rate limiting.
- Duy trì writer behavior nhất quán với giai đoạn chuyển tiếp.
- Verify kết quả theo invariant, không chỉ đếm dòng.
- Có quy tắc quarantine và retry cho lỗi.

### 16.3. Contract: bỏ đường cũ sau khi chứng minh an toàn

- Xác minh consumer đều chạy phiên bản được hỗ trợ.
- Ngừng ghi schema cũ theo kế hoạch có thể quan sát.
- Đối soát mọi bản ghi đủ điều kiện đã chuyển.
- Đợi hết rollback window hoặc lưu backup/undo theo chính sách.
- Sau đó mới xóa cột cũ, compatibility code hoặc format decoder lịch sử nếu không còn cần.

```mermaid
flowchart LR
    A["V1 storage + V1 apps"] --> B["Expand: V2 columns/readers"]
    B --> C["Migrate/backfill batches"]
    C --> D["Verify + cutover reads/writes"]
    D --> E["Contract sau rollback window"]
    E --> F["V2-only state"]
```

**Không có một thứ tự rollout hợp lệ cho mọi cơ sở dữ liệu.** Một số hệ cho phép schema-on-read; một số có DDL khóa bảng; một số dùng event streams không cập nhật dữ liệu lịch sử tại chỗ. Mẫu expand/migrate/contract phải được chỉnh theo semantics thực tế.

## 17. Ba cách triển khai migration khi dịch vụ vẫn ghi dữ liệu

### 17.1. Dừng ghi trong một maintenance window

- Chặn writes ở nguồn dữ liệu liên quan.
- Chụp backup/consistent snapshot.
- Chạy migration và verify.
- Cutover ứng dụng, mở lại writes.

**Ưu điểm:** dễ lý luận về consistency. **Đánh đổi:** downtime, backlog, giới hạn thời gian. Phù hợp với tập dữ liệu đủ nhỏ hoặc hệ cho phép bảo trì.

### 17.2. Chuyển snapshot rồi phát lại delta

- Lấy **snapshot với mốc phiên bản** hoặc log offset nhất quán.
- Backfill các records ở snapshot.
- Theo dõi thay đổi sau mốc (CDC/event log).
- Phát lại delta theo thứ tự phù hợp.
- Tại cutover, bảo đảm không bỏ sót/nhân đôi thay đổi.

Nếu snapshot và log offset **không cùng một ranh giới nhất quán**, có thể mất một update hoặc áp dụng lại hai lần. Cần cơ chế của database/log phù hợp; không thể chỉ lấy timestamp từ đồng hồ ứng dụng rồi xem là mốc chắc chắn.

### 17.3. Dual write có kiểm soát

Ứng dụng ghi cả V1 và V2 trong một giai đoạn:

```text
Domain command
   |
   +--> V1 storage
   |
   +--> V2 storage
```

**Rủi ro:** một nhánh thành công, nhánh kia thất bại; retry tạo bản ghi trùng; các consumer thấy hai version lệch nhau.

Nếu cả hai nằm trong **cùng transaction storage** với các guarantee phù hợp, có thể phối hợp mạnh hơn. Nếu ở hai dịch vụ hoặc hai database độc lập, cần transactional outbox, CDC, idempotent consumers, reconciliation hoặc cơ chế distributed coordination được thiết kế rõ.

**Không tuyên bố “dual write là atomic” nếu chỉ gọi hai API nối tiếp.**

## 18. Backfill theo batch: từng hàng phải có source version

Một di trú trên kho dữ liệu đang được ghi đồng thời nên ghi lại tối thiểu:

```text
recordId
sourceSchemaVersion
sourceRevision (hoặc sequence/LSN phù hợp)
destinationSchemaVersion
migrationStep
conversionResult
commitStatus
```

Giả sử record `ORD-ABC123` được đọc ở revision 17. Trong lúc script đang tính V3, ứng dụng cập nhật bản ghi lên revision 18.

```text
T0: Backfill đọc Order rev=17
T1: Ứng dụng ghi Order rev=18
T2: Backfill cố ghi kết quả chuyển từ rev=17
```

Nếu T2 ghi đè không điều kiện, nó có thể xóa thay đổi mới nhất. **Kết quả migration hợp lệ cho revision 17 không mặc nhiên hợp lệ để ghi lên revision 18.**

### 18.1. Conditional write / optimistic concurrency

Một kỹ thuật là update có điều kiện trên source revision. Pseudocode SQL minh họa cho **một bảng chứa cả dữ liệu nguồn và cột đích**:

```sql
-- Bảng/cột là tên minh họa, không phải migration DDL hoàn chỉnh.
UPDATE orders
SET
    schema_v3_json = :validated_v3_json,
    migrated_from_revision = :source_revision
WHERE
    order_id = :order_id
    AND revision = :source_revision
    AND (
        migrated_from_revision IS NULL
        OR migrated_from_revision < :source_revision
    );
```

Sau lệnh này:

- **1 row updated:** conversion được ghi khi row vẫn ở revision đã đọc.
- **0 rows updated:** có thể revision đã đổi, dữ liệu đã được chuyển hoặc điều kiện khác không đạt; phải **đọc lại** và phân loại kết quả, không đoán thành công.
- Nếu tác vụ đã commit nhưng mất kết nối trước khi biết kết quả, retry phải kiểm tra **state đích** trước khi ghi lại.

Trong ví dụ này `revision` của source được giả định tăng khi có mọi thay đổi ảnh hưởng đến payload. Nếu writer mới sửa trực tiếp cột V3 mà không duy trì version protocol, conditional update nói trên **không tự bảo vệ được** dữ liệu. Phải có một cơ chế version authoritative cho toàn bộ đường ghi.

### 18.2. Một transaction không che được toàn bộ migration

Một transaction per row/batch có thể làm các thay đổi trong phạm vi database nhất quán. Nó không làm tất cả hàng triệu row thành một transaction toàn cục, trừ khi bạn thực sự thiết kế và chấp nhận chi phí của transaction đó.

Không giữ transaction dài qua hàng giờ chỉ vì muốn có một nhãn “atomic”: nó có thể tăng lock contention, ảnh hưởng vacuum/version retention hoặc làm cạn tài nguyên tùy database.

## 19. Phân biệt resume checkpoint với trạng thái đã commit

Checkpoint thường chỉ nói: “tại lần quét này, các record đến khóa K đã được **xử lý hoặc ghi lại kết quả xử lý có thể phục hồi**”.

Nó không mặc định bảo đảm:

- Mọi record có ID nhỏ hơn K đã ở schema mới.
- Những bản ghi lỗi đã được sửa.
- Những update xảy ra sau khi quét đã được chuyển.
- Những side effects ngoài database đã commit.
- Dữ liệu nguồn không còn bản ghi mới với key nhỏ hơn K.

### 19.1. Vì sao offset pagination dễ lỗi?

```text
SELECT ... ORDER BY id LIMIT 1000 OFFSET 200000
```

Nếu rows bị thêm/xóa hoặc tập kết quả thay đổi, offset có thể trỏ tới những hàng khác giữa hai batch. Ngay cả khi dữ liệu không thay đổi, offset lớn cũng có thể tốn chi phí truy xuất tùy hệ thống.

Một lựa chọn thường dễ kiểm soát hơn là **keyset pagination** theo khóa ổn định:

```sql
SELECT id, revision, schema_version, payload
FROM orders
WHERE id > :last_seen_id
  AND id <= :high_water_id
ORDER BY id
LIMIT :batch_size;
```

Nhưng nó cũng cần assumptions:

- Khóa có thứ tự toàn phần và không đổi trong lúc scan.
- Phạm vi `high_water_id` được chốt theo snapshot/plan.
- Những row mới có ID nhỏ hơn lastSeen sẽ **không tự được quét**; phải có write-path guard, CDC hoặc vòng catch-up.
- Quét qua dữ liệu bị xóa hoặc moved vẫn cần reconciliation.

### 19.2. Thứ tự đúng: commit data → lưu checkpoint

```text
Bắt đầu batch #42
  read rows
  migrate + validate
  commit migrated records
  commit quarantine records nếu có
  persist checkpoint (lastSeenId)
Kết thúc batch #42
```

Nếu script crash **sau khi data commit nhưng trước checkpoint**, nó sẽ đọc lại batch. Do đó write cần **retry-safe/idempotent**.

Nếu checkpoint được ghi **trước khi data commit**, crash có thể làm một số records **không được xử lý lại**. Đó là thứ tự nguy hiểm.

Trong hệ thống hỗ trợ transaction bao trùm cả data và checkpoint, có thể commit chúng cùng transaction; nếu không, dùng **safe replay** và kiểm tra idempotency.

## 20. Một batch migration runner có hợp đồng rõ

Mã TypeScript dưới đây là **skeleton triển khai cho một storage adapter**, không tự kết nối database. Nó dùng lại `upgradeOrder` ở phần trước.

### 20.1. Định nghĩa những trách nhiệm của storage

```typescript
type SourceRow = Readonly<{
  id: string;
  revision: number;
  payload: unknown;
}>;

type CommitResult =
  | "saved"
  | "already-current"
  | "source-changed";

type QuarantineRecord = Readonly<{
  runId: string;
  id: string;
  sourceRevision: number;
  reason: string;
}>;

interface MigrationStore {
  scanAfter(
    afterId: string | null,
    highWaterId: string,
    limit: number
  ): Promise<readonly SourceRow[]>;

  // Phải là conditional write trong storage, không tự ghi đè
  // revision mới. "already-current" chỉ đúng nếu giá trị V3
  // đã được xác minh tương đương với expected output.
  commitIfUnchanged(
    id: string,
    sourceRevision: number,
    next: OrderV3
  ): Promise<CommitResult>;

  // Upsert theo khóa (runId, id, sourceRevision) để retry an toàn.
  quarantine(error: QuarantineRecord): Promise<void>;

  // Checkpoint được lưu bền vững sau khi các kết quả batch đã commit.
  saveCheckpoint(
    runId: string,
    lastSeenId: string
  ): Promise<void>;
}
```

Các interface trên là **hợp đồng**. Một adapter thật phải hiện thực điều kiện transaction, canonical comparison, checkpoint durability và xử lý lỗi của backend cụ thể. Chỉ có type interface không bảo đảm được những điều đó.

### 20.2. Vòng xử lý batch có giới hạn

```typescript
type BackfillStats = {
  scanned: number;
  saved: number;
  alreadyCurrent: number;
  quarantined: number;
};

async function backfillToV3(
  store: MigrationStore,
  runId: string,
  highWaterId: string,
  startingAfterId: string | null,
  batchSize = 500
): Promise<BackfillStats> {
  if (
    !Number.isSafeInteger(batchSize) ||
    batchSize < 1 ||
    batchSize > 5000
  ) {
    throw new RangeError("batchSize không hợp lệ");
  }

  const stats: BackfillStats = {
    scanned: 0,
    saved: 0,
    alreadyCurrent: 0,
    quarantined: 0,
  };
  let cursor = startingAfterId;

  while (true) {
    const rows = await store.scanAfter(
      cursor,
      highWaterId,
      batchSize
    );

    if (rows.length === 0) return stats;
    if (rows.length > batchSize) {
      throw new Error("Storage trả quá batchSize");
    }

    for (const row of rows) {
      // Kiểm soát trật tự cursor và ID ở application boundary.
      if (
        (cursor !== null && row.id <= cursor) ||
        row.id > highWaterId
      ) {
        throw new Error("Storage vi phạm keyset range");
      }

      let result: UpgradeResult;

      try {
        result = upgradeOrder(row.payload);
      } catch (cause) {
        const reason = cause instanceof Error
          ? cause.message
          : "Lỗi chuyển đổi không xác định";

        await store.quarantine({
          runId,
          id: row.id,
          sourceRevision: row.revision,
          reason,
        });
        stats.quarantined++;
        stats.scanned++;
        cursor = row.id;
        continue;
      }

      if (result.value.orderId !== row.id) {
        throw new Error(
          "Payload orderId không trùng khóa storage"
        );
      }

      const commit = await store.commitIfUnchanged(
        row.id,
        row.revision,
        result.value
      );

      if (commit === "source-changed") {
        // Không skip một row đã bị thay đổi.
        // Dừng trước checkpoint batch; chạy lại từ checkpoint cũ.
        throw new Error("Concurrent update: " + row.id);
      }
      if (commit === "saved") stats.saved++;
      else stats.alreadyCurrent++;

      stats.scanned++;
      cursor = row.id;
    }

    // Nếu checkpoint fail, batch có thể replay.
    // commitIfUnchanged và quarantine phải được thiết kế retry-safe.
    await store.saveCheckpoint(runId, cursor!);
  }
}
```

### 20.3. Cần kiểm tra gì trong implementation thực?

Đoạn skeleton đặt giả định:

- `scanAfter` trả rows **tăng nghiêm ngặt theo ID** (phải được adapter kiểm tra). Nếu cùng batch có ID trùng nhưng cursor đã thay đổi, điều kiện ở vòng lặp phát hiện nhiều trường hợp.
- `highWaterId` được lấy từ một run plan nhất quán và không tự suy ra từ key cuối mỗi batch.
- `commitIfUnchanged` bảo đảm race-free conditional write và đúng semantics khi V3 đã tồn tại.
- `quarantine` ghi bền và idempotent, không chỉ log trên console.
- Nếu process fail giữa batch, checkpoint không tiến, batch có thể lặp và không nhân đôi tác động.
- `runId`, checkpoint và dữ liệu source có lifetime rõ.
- `row.revision` là revision đáng tin cậy và có ordering thích hợp.
- Mỗi row thuộc về một source snapshot hoặc có cơ chế catch-up những thay đổi sau lần đọc.

**Điểm cần bổ sung trong production:** phân loại lỗi chuyển đổi thành lỗi dữ liệu (quarantine) và lỗi hệ thống/tạm thời (retry/fail-fast). Skeleton minh họa bắt mọi exception từ `upgradeOrder` để quarantine; ở hệ thống thực, một lỗi lập trình hoặc lỗi runtime không nên tự bị gắn nhãn “bad data” rồi bỏ qua hàng triệu lần. Có thể định nghĩa một kiểu `MigrationValidationError` riêng để phân biệt.

### 20.4. Cẩn thận với lỗi cursor và checkpoint

Nếu có một row đã bị cập nhật sau khi quét và `commitIfUnchanged` trả `source-changed`, code ném lỗi, không lưu checkpoint mới. Khi retry từ checkpoint cũ, row đó được đọc lại với revision mới.

Nhưng nếu backend tự ý **lọc bỏ những row có status đặc biệt** khỏi `scanAfter` hoặc có các cập nhật chèn key phía sau cursor, keyset scan sẽ không tự phát hiện. Cần reconciliation/CDC hoặc write-path migration để đảm bảo mọi dữ liệu đủ điều kiện được xử lý.

## 21. Dry run: chạy cùng validator nhưng không commit

Một dry run tốt không chỉ đếm số rows. Nó nên:

1. Đọc cùng source scope và snapshot/consistency level với planned run.
2. Parse/validate schema nguồn.
3. Chạy đầy đủ migration functions.
4. Validate schema từng bước và assert bất biến.
5. Thống kê lý do lỗi theo trường và phiên bản.
6. Ước lượng size output, số batch, tốc độ và chi phí tài nguyên.
7. Không viết vào cột/bảng chính hoặc phát side effects nghiệp vụ.
8. Xuất báo cáo số lượng + mẫu ID đã được **redact**.

```text
Migration: order_v1_v3_2026_12
Mode: DRY_RUN
Source snapshot: ...
Total scanned:      1,245,801
Valid for V3:       1,245,770
Quarantined:               31
Unsupported versions:       0
Mismatched IDs:             0
Amount differences:         0
Timestamp losses:           0
Projected bytes:       ...
Status: NOT_READY (31 unresolved records)
```

Đây chỉ là cấu trúc báo cáo **minh họa**, không phải số đo thực tế. Những dòng lỗi phải được sửa/xác nhận policy trước khi tuyên bố migration complete nếu tiêu chí yêu cầu 100%.

### 21.1. Dry run không thay thế kiểm tra sau commit

Ngay cả khi dry run hợp lệ, giữa lúc thử và lúc chạy thật dữ liệu có thể đổi. JIT/cache, storage limits, network errors và concurrent updates có thể làm write phase thất bại. Vì vậy cần **post-commit verification** riêng.

## 22. Tách thao tác chuẩn bị, chuyển dữ liệu và công bố

Một pipeline kiểm tra được nên có ranh giới:

```mermaid
flowchart TD
    A["Inventory + backup + dry run"] --> B["Prepare schema/reader"]
    B --> C["Freeze scope/high-water mark"]
    C --> D["Read batch + validate source"]
    D --> E["Migrate từng bước + assert invariants"]
    E --> F["Conditional commit + checkpoint"]
    F --> G["Catch up concurrent writes / CDC"]
    G --> H["Verify data + app compatibility"]
    H --> I{"Exit criteria đạt?"}
    I -->|Không| J["Fix/retry/quarantine; tiếp tục V1"]
    J --> H
    I -->|Có| K["Cutover reader/writer theo kế hoạch"]
    K --> L["Quan sát + rollback window"]
    L --> M["Contract old schema"]
```

**Commit dữ liệu đích** và **công bố schema đích làm nguồn sự thật** là hai quyết định khác nhau. Có thể chuyển 100% rows sang V3 nhưng vẫn chưa được xóa V1 nếu những consumer cũ còn chạy.

### 22.1. Phân biệt valid data với released feature

Sự kiện `MIGRATION_VALIDATED` có thể được ghi khi data invariants đạt. Một feature flag `READ_FROM_V3` chỉ bật khi ứng dụng mới đã được triển khai và kế hoạch rollback sẵn sàng.

Tách hai trạng thái này giúp không biến một script đã chạy xong thành một thay đổi public API ngoài dự kiến.

## 23. Di trú ở database: DDL và dữ liệu phải được lên kế hoạch riêng

Một migration thường có hai loại việc:

- **DDL/schema:** tạo bảng/cột/index/constraint, thay kiểu hoặc xóa cột.
- **DML/data:** điền dữ liệu, chuyển đổi giá trị, sửa relationship, đối soát.

Ví dụ tạo cột mới:

```sql
-- Giả định hệ quản trị hỗ trợ cú pháp tương ứng.
ALTER TABLE orders
ADD COLUMN total_minor_v2 TEXT NULL;

-- Backfill là bước riêng, có validation và batch limits.
-- Chỉ khi verify đạt mới cân nhắc NOT NULL.
```

Không nên ngay lập tức:

```sql
ALTER TABLE orders
DROP COLUMN amount_v1;
```

nếu ứng dụng cũ hoặc rollback path vẫn cần dữ liệu ấy.

### 23.1. Bổ sung constraint theo giai đoạn

Các constraint như:

- `NOT NULL`.
- `UNIQUE(order_id)`.
- Foreign key.
- Check domain/currency/amount.
- Index cần cho query mới.

có thể khiến backfill hoặc write-path mới thất bại nếu dữ liệu lịch sử vi phạm. Một số database có chế độ tạo index/validate constraint trực tuyến hoặc ít khóa hơn; khả năng và ngữ nghĩa cụ thể **phụ thuộc database/version**. Không áp một lệnh DDL production chung cho mọi hệ mà không kiểm tra locking, I/O và rollback.

### 23.2. Thay đổi kiểu cột có thể rất đắt

`ALTER COLUMN TYPE` có thể buộc rewrite nhiều dữ liệu, giữ lock hoặc tăng log/WAL, tùy hệ thống và phép đổi. Đôi khi phương án cột mới + backfill + chuyển reader sẽ an toàn hơn thay cột tại chỗ.

### 23.3. Schema “đã sửa” vẫn có thể chứa old data

Thêm cột `total_minor_v2` không đồng nghĩa cột đã có giá trị cho tất cả rows. DDL success và backfill success là **hai kiểm chứng độc lập**.

## 24. Di trú event logs khác với cập nhật bảng trạng thái

Một event log thường giữ **sự kiện lịch sử bất biến**. Có ít nhất hai cách đọc phiên bản cũ:

### 24.1. Upcast khi đọc

```text
Persistent event V1
     |
  decode V1
     |
  upcast V1 → V2 → V3
     |
  event handler V3
```

Ưu điểm: không sửa byte log lịch sử; có thể triển khai consumer mới nhanh. Nhược điểm: vẫn cần giữ decoder/upcaster cũ, replay có thêm CPU và phải quản lý phiên bản.

### 24.2. Rewrite dữ liệu lịch sử

Chuyển toàn bộ log V1 sang format lưu trữ V3 có thể giảm gánh nặng reader cũ, nhưng rất nhạy cảm với:

- Event identity.
- Total order và per-aggregate order.
- Content hash/signature/integrity.
- Log offsets/cursors và consumers.
- Audit requirements.
- Replay determinism.
- Backup và khả năng kiểm chứng nguồn đã được lưu lâu dài.

Không nên thay `eventId` hay `sequence` bằng ID mới chỉ vì tạo một object V3 khác.

### 24.3. Không “nâng cấp sự thật lịch sử” bằng dữ liệu hiện tại

Một event `OrderPaid` V1 có thể không lưu phương thức thanh toán. V3 cần `paymentMethod`. Upcaster không được lấy **paymentMethod hiện tại** của khách hàng để gắn cho event lịch sử, trừ khi có bằng chứng sự kiện ấy thật sự dùng phương thức đó.

Nếu không biết, schema mới phải cho phép unknown/missing trong event lịch sử hoặc có quy trình enrichment lịch sử đáng tin.

### 24.4. Replay và side effects

Replay event vào một projection không được tự động gửi lại email, thanh toán hoặc webhook. Cần tách **pure state projection** khỏi **side-effect handling** và định nghĩa replay mode. Một event có thể được xử lý lại nhiều lần mà projection đúng nhờ idempotent revision checks, nhưng email không tự idempotent.

## 25. Trường hợp migration không thể suy giá trị đích

Khi thiết kế bước chuyển, có thể phân loại các field đích:

| Loại field đích | Ví dụ | Chiến lược |
| --- | --- | --- |
| **Rename trực tiếp** | `id → orderId` | Copy, validate ID |
| **Normalize lossless** | `createdAt ISO ms → epochMs` | Parse và so ngược instant |
| **Derive chắc chắn** | Tổng từ các dòng đã có đầy đủ | Tính và cross-check |
| **Default có căn cứ** | Currency VND do contract lịch sử V1 | Ghi rõ assumption/version |
| **Lookup ngoại sinh** | Region từ bảng snapshot versioned | Gắn version nguồn và lỗi lookup |
| **Unknown không suy được** | Payment method chưa lưu | Giữ unknown hoặc quarantine |
| **Lossy conversion** | Decimal microsecond → millisecond | Chỉ làm khi business policy cho phép |
| **Sensitive new field** | Định danh mới từ PII | Cần authorization/privacy policy |

Bảng này giúp tránh **đặt default để script không báo lỗi** rồi coi việc chuyển đổi thành công.

### 25.1. Enrichment từ service ngoài làm migration không còn thuần

```text
V1 record
    |
lookup customer country ở API hiện tại
    |
thêm country vào V2 record
```

Nếu API trả dữ liệu khác vào ngày mai, cùng một bản ghi V1 có thể tạo V2 khác. Khi đó phải:

- Ghi rõ **source snapshot/version** dùng để enrichment.
- Cache/resume idempotently theo nguồn đã chốt.
- Xử lý timeout/rate limits và kết quả không tồn tại.
- Lưu evidence đủ để đối soát.
- Phân quyền và kiểm tra dữ liệu cá nhân.

Nếu không có cùng snapshot, migration không còn deterministic theo input V1 đơn thuần.

## 26. Đối soát nhiều tầng: không chỉ đếm số hàng

Đối soát (*reconciliation*) nên xem cả cấu trúc, giá trị và hành vi.

### 26.1. Tầng 1 — Coverage và trạng thái

- Bao nhiêu source records thuộc phạm vi?
- Bao nhiêu đã chuyển, bao nhiêu retry, bao nhiêu quarantine?
- Có trùng ID hoặc bỏ sót khóa không?
- Source snapshot/high-water mark còn có hiệu lực?
- Có bao nhiêu records đang ở V1/V2/V3?
- Có writer nào vẫn tạo V1 sau cutover không?

### 26.2. Tầng 2 — Giá trị và bất biến

- Mỗi ID có tồn tại ở đích không?
- Amount có đúng **giá trị nguyên cùng đơn vị** không?
- Mapping enum có toàn phần không?
- Timestamp có biểu diễn cùng instant không?
- Tổng theo nhóm/currency/status có khớp không?
- References, uniqueness và relationships có được giữ không?

**Aggregation alone không đủ:** hai record có thể đổi tiền cho nhau mà tổng chung không đổi. Cần sampling hoặc kiểm tra per-ID/independent comparison tùy mức đảm bảo.

### 26.3. Tầng 3 — Chức năng và vận hành

- Application mới đọc bản ghi V3 thành công?
- Query/index mới trả kết quả đúng?
- Retry/rollback/canary hoạt động?
- P95/P99 latency, DB load, GC, memory và replication lag ở mức chấp nhận?
- Log và metrics nhận được cho cả lỗi không hợp lệ và lỗi tạm thời?
- Những job/report lịch sử có đọc được dữ liệu đã migrate?

### 26.4. Đối soát bằng thuật toán độc lập khi cần độ tin cậy cao

Nếu cả migration và verifier đều gọi cùng một hàm có bug, chúng có thể cùng cho kết quả sai. Với dữ liệu quan trọng, dùng:

- Một implementation kiểm tra độc lập hoặc SQL assertion.
- Golden cases đã duyệt.
- Sum/balance theo đơn vị và nguồn authoritative.
- Đối chiếu record từ snapshot nguồn với output thực tế.
- Thử phép đảo với các bước thật sự lossless.

Đặc biệt, **schema validation** chỉ biết output hợp lệ, không tự biết giá trị đã được map đúng từ source.

## 27. Kiểm thử property-based và metamorphic

Ngoài ví dụ cụ thể, có thể kiểm tra các tính chất trên nhiều bộ dữ liệu sinh tự động.

### 27.1. Các tính chất quan trọng

1. Với mọi V1 hợp lệ, kết quả `upgradeOrder(v1)` phải là V3 hợp lệ.
2. `orderId` phải bằng `id` cũ.
3. `minorUnits` bằng nguyên chuỗi amount chuẩn hóa của V1.
4. Status mapping luôn theo quy tắc hai giá trị.
5. Thời điểm V3 trả về ISO phải bằng timestamp V1.
6. V1→V2→V3 phải bằng kết quả nâng cấp chung.
7. Nâng cấp một V3 hợp lệ không được áp lại migration.
8. Không làm thay đổi object input khi transformation được công bố là thuần.
9. Unsupported versions phải bị từ chối.
10. Invalid input phải sinh lỗi kiểm soát, không tạo record mới “đúng giả”.

### 27.2. Một bộ test sinh giá trị đơn giản

```typescript
function makeOldOrder(
  index: number,
  paid: boolean
): OrderV1 {
  const suffix = String(index).padStart(6, "0");
  return {
    schemaVersion: 1,
    id: "ORD-" + suffix,
    amountVndMinor: String(index * 17),
    createdAt: "2026-02-14T10:30:00.000Z",
    status: paid ? "paid" : "new",
  };
}

for (let i = 0; i < 10_000; i++) {
  const original = readV1(makeOldOrder(i, i % 3 === 0));
  const upgraded = upgradeOrder(original).value;

  if (upgraded.orderId !== original.id) {
    throw new Error("Identity không được giữ");
  }
  if (upgraded.total.minorUnits !== original.amountVndMinor) {
    throw new Error("Tiền không được giữ");
  }
  if (
    isoFromEpoch(
      upgraded.createdAtEpochMs,
      "$.createdAtEpochMs"
    ) !== original.createdAt
  ) {
    throw new Error("Instant không được giữ");
  }
  if (
    upgraded.paymentStatus !==
    (original.status === "new" ? "PENDING" : "PAID")
  ) {
    throw new Error("Status mapping sai");
  }
}
```

Đây là **deterministic test loop**, chưa phải framework property-based đầy đủ. Có thể bổ sung bộ sinh ngẫu nhiên có seed và shrinking để tìm counterexample ngắn, hoặc dùng thư viện kiểm thử phù hợp.

### 27.3. Metamorphic testing

Một tính chất metamorphic: thay đổi **thứ tự batch** không được làm thay đổi **giá trị V3 theo từng ID**, nếu mỗi record độc lập và không có lookup ngoài phụ thuộc thứ tự.

Nhưng điều đó **không đúng mặc định** cho event sourcing có sequence/order, hoặc một migration cập nhật aggregate/shared resources. Chỉ áp dụng property khi contract cho phép.

## 28. Đo tính xác định bằng fixtures liên ngôn ngữ

Khi dữ liệu được viết bởi Java và đọc bởi TypeScript, hoặc ngược lại, nên có những **golden vectors**:

```text
V1 JSON đã kiểm duyệt
    |
 Java V1→V3
    |
 V3 expected semantic fields
    |
 TypeScript V1→V3
    |
 So sánh cùng giá trị/đơn vị/time
```

Cần lưu ý:

- Java `BigInteger`/`BigDecimal` và JS `bigint`/`Number` có quy tắc biểu diễn khác.
- Java `Instant` có thể giữ nanosecond; JS `Date` chỉ lưu millisecond.
- Unknown enum/field được xử lý theo schema chứ không theo switch default tùy tiện.
- JSON object key order không nhất thiết có ý nghĩa; muốn byte-level equality phải quy định canonicalization.
- Unicode normalization, locale và timezone phải được đặc tả.

Một migration đọc đúng V1 trong một runtime không bảo đảm tự động đọc đúng mọi biến thể JSON/binary do ngôn ngữ khác viết.

## 29. Tối ưu backfill: batch, locality, SoA và ECS

Phần lớn công việc migration là **I/O, validation và chuyển cấu trúc**, nhưng với dữ liệu lớn, cách tổ chức bộ nhớ vẫn có thể quan trọng.

### 29.1. Batch nhỏ, bounded memory

```text
Read 500 records
     |
Validate + migrate in owned workspace
     |
Write conditional batch
     |
Checkpoint
     |
Next 500
```

Đọc toàn bộ 50 triệu records vào một `Array<object>` có thể làm cạn RAM/GC. Batch có giới hạn giúp:

- Giữ peak memory dự đoán được.
- Tận dụng database/network I/O theo lô.
- Retry một phần việc nhỏ.
- Phân biệt source/destination errors.
- Điều chỉnh tốc độ theo sức chịu tải.

### 29.2. Khi nào chuyển batch sang SoA?

Giả sử migration phải tính lại một công thức trên hàng triệu số và kiểm tra nhiều lần. Có thể chuyển các cột nóng sang:

```text
ids[]
amountMinor[]
quantity[]
timestamps[]
validityBitmap[]
```

Sau đó chạy transformations theo chunk, tận dụng spatial locality, SIMD nếu compiler/runtime hỗ trợ và owner độc quyền khi nhiều worker.

Tuy nhiên:

- Dữ liệu source phải được **validate trước khi đặt vào SoA**.
- Tiền 64-bit/128-bit và decimal không được bị làm tròn khi ép vào `Float64Array`.
- ID mapping phải giữ đúng qua sorting/compaction.
- Cột có cùng row phải thuộc cùng record.
- Projection ra wire/storage schema vẫn cần validation.
- Không có lý do tạo SoA chỉ để đổi hai field của vài trăm rows.

### 29.3. ECS entity migration khác schema migration nhưng cùng bất biến

Trong ECS, thêm/bỏ component có thể chuyển entity giữa archetype/chunk; schema của component và storage layout có thể đổi trong bản phát hành mới.

Khi nâng component từ V1 sang V2 trong một world snapshot, cần:

- Giữ entity ID/handle và generation.
- Đổi component payload theo version rõ.
- Validate các cột cùng hàng.
- Chỉ công bố sau khi structural barrier hoàn tất.
- Không serialize một world đang được worker khác compact.
- Có kế hoạch đọc các snapshot cũ hoặc converter đã được kiểm chứng.

Không được đồng nhất dense row với identity bền vững; một “migration thành công” về số entity vẫn có thể làm sai mapping Position/Velocity.

## 30. Chạy song song: phân vùng nào mới độc lập?

Có thể chia tập records thành nhiều partitions, nhưng “mỗi worker đọc một dải ID” chỉ an toàn khi:

1. Mỗi record có thể convert **độc lập**.
2. Workers không ghi chồng cùng destination key.
3. Referential constraints có kế hoạch validate/commit.
4. Timestamps, counters, sequence hay numbering không phụ thuộc thứ tự xử lý.
5. Checkpoint/quarantine được phân vùng hoặc điều phối đúng.
6. Cutover không xảy ra trước khi mọi partition đạt điều kiện.
7. Source writes được phối hợp qua revision/CDC/barrier.

### 30.1. Tham chiếu chéo cần ít nhất một pha đối soát

Nếu migrate `customers` và `orders` song song, order có thể trỏ tới customer chưa được tạo trong destination. Có thể:

- Migrate entity tables trước rồi liên kết.
- Dùng staging tables, cuối pha validate foreign keys.
- Tổ chức dependency DAG giữa các migrations.
- Chỉ công bố khi đủ các quan hệ đã có.

Một **DAG của các bước migration** hợp lệ thường tốt hơn việc coi mọi bảng độc lập.

### 30.2. Song song không loại bỏ race logic

Hai worker cùng cập nhật một aggregate total hoặc cùng tạo record cùng business ID có thể gây tranh chấp. Dùng partition theo khóa, conditional write hoặc coordinator, không dựa vào may mắn về lịch CPU.

## 31. Checksum, row hash và giới hạn của đối soát bằng hash

Hash có ích để phát hiện khác biệt nhanh giữa source và destination sau khi **chuẩn hóa về cùng semantics**.

Ví dụ:

```text
Canonical(orderId, currency, amountMinor, instant, status)
         |
       Hash
         |
  compare source-normalized vs V3
```

Nhưng phải nhớ:

- Hai JSON bytes khác nhau có thể cùng nghĩa; cần chuẩn hóa trước.
- Những phép đổi mất precision sẽ không có cùng hash nếu không định nghĩa quy tắc làm tròn.
- Hash collision không thể chứng minh bằng 0 trong mọi scheme; kiểm tra giá trị có thể cần thiết cho dữ liệu quan trọng.
- Hash của toàn bảng có thể trùng trong một số lỗi hoán đổi nếu aggregation không giữ identity.
- Hash dùng để **phát hiện hỏng** khác chữ ký số/HMAC dùng xác thực nguồn.
- Canonicalization phải giống nhau ở producer/consumer.

### 31.1. Chọn khóa đối soát

Đối soát theo business ID và source revision:

```text
(orderId, sourceRevision) → normalized invariant fields
```

khác với đối soát theo vị trí dòng. Một update đồng thời hợp lệ có thể làm dest mới hơn source snapshot; khi đó phải so theo revision, không kết luận sai vì dữ liệu đã thay đổi.

## 32. Rollback, roll-forward, backup và dữ liệu phát sinh sau cutover

Một kế hoạch rollback phải trả lời: **lùi cái gì về thời điểm nào?**

### 32.1. Code rollback không đồng nghĩa data rollback

Nếu ứng dụng V3 đã ghi trường mà V1 không hiểu, triển khai lại code V1 có thể:

- Không parse được records mới.
- Làm mất field khi ghi đè.
- Diễn giải sai đơn vị/thời gian.
- Tạo event mà consumer V1 không biết.

Vì vậy rollback code chỉ an toàn nếu **compatibility contract** cho phép.

### 32.2. Reverse migration chỉ khi lossless

V3→V2 có thể diễn ra với `epochMs→ISO` nếu toàn bộ thời điểm thuộc miền chuẩn, còn V2→V1 có thể chuyển status/amount theo mapping một-một của ví dụ. Nhưng nếu ở V3 producer mới cho phép USD hoặc trạng thái `REFUNDED`, V1 không thể biểu diễn chúng.

Một reverse function trên **miền V1 đã chuyển sang V3** không đồng nghĩa mọi V3 mới đều chuyển ngược được.

### 32.3. Restore backup có thể mất writes mới

Giả sử backup chụp ở 10:00, migration cutover 10:30, ứng dụng tiếp tục tạo đơn đến 11:00. Restore backup lúc 10:00 sẽ **làm mất đơn mới** nếu không có kế hoạch replay/khôi phục giao dịch.

Cần xác định RPO/RTO, restore point, write freeze, log replay và acceptance criteria. “Có backup” chỉ là một phần của kế hoạch phục hồi.

### 32.4. Roll-forward đôi khi an toàn hơn

Nếu một số bản ghi V3 đã được writer mới ghi với semantics không thể hạ cấp, sửa migration và tiếp tục xử lý theo V3 có thể ít rủi ro hơn cố đưa toàn hệ về V1. Cần giữ read compatibility hoặc cơ chế support theo kế hoạch phát hành.

## 33. Quan sát được và tiêu chí hoàn tất

Một job migration production cần metrics theo **runId, source version, destination version, batch, partition** — nhưng không lộ dữ liệu nhạy cảm không cần thiết.

### 33.1. Những chỉ số nên có

| Chỉ số | Ý nghĩa |
| --- | --- |
| `records_scanned` | Số source records được quét |
| `records_validated` | Số input đạt schema source |
| `records_migrated` | Số conditional writes thành công |
| `records_already_current` | Số records V3 đã tồn tại/tương đương |
| `records_quarantined` | Số records cần sửa/điều tra |
| `records_conflicted` | Số revision conflicts do concurrent writes |
| `batch_latency_ms` | Thời gian đọc/validate/write một batch |
| `checkpoint_age` | Job có bị kẹt không? |
| `migration_lag` | Độ trễ so với source updates |
| `read_error_rate` | New reader có xử lý dữ liệu đích không? |
| `invariant_mismatch_count` | Bất biến bị vi phạm |
| `storage_pressure` | DB CPU, I/O, WAL/replication, memory |

**Đừng dùng record count làm tiêu chí duy nhất.** Một bản ghi sai tiền có thể nghiêm trọng hơn hàng nghìn dòng chưa copy nhưng chưa được công bố.

### 33.2. Ví dụ exit criteria

Trước khi chuyển toàn bộ readers sang V3, hệ thống có thể yêu cầu:

1. 100% records thuộc scope đã **migrated hoặc có exception được phê duyệt**.
2. Không còn ID trùng/thiếu và không có mismatch về tiền, trạng thái, timestamp.
3. New write path không tạo V1 sau mốc chuyển theo policy.
4. CDC backlog/catch-up về mức được chấp nhận.
5. Các consumer quan trọng đã được kiểm thử với V3.
6. Performance/SLO nằm trong giới hạn.
7. Backup/restore/rollback hoặc roll-forward plan đã kiểm tra.
8. Quarantine/retry queue có chủ sở hữu và quy trình đóng.
9. Có trace/audit đủ để xác nhận migration đã chạy.
10. Contract phase không bắt đầu khi còn consumer phụ thuộc V1.

Mỗi hệ có thể đặt ngưỡng khác nhau; quan trọng là ngưỡng **được xác định trước**, không thay đổi tùy ý sau khi gặp lỗi.

## 34. Bảo mật, quyền truy cập và dữ liệu nhạy cảm

Migration thường yêu cầu đọc một lượng lớn dữ liệu và có quyền ghi schema mới, nên có thể tạo rủi ro lớn hơn một request thông thường.

### 34.1. Quyền tối thiểu và tách nhiệm vụ

- Tài khoản migration chỉ có quyền đọc/ghi những bảng/field cần thiết.
- Không dùng credential của production admin rộng hơn nhu cầu.
- Giữ secrets trong secret manager phù hợp, không ghi vào script/log.
- Có kiểm soát người duyệt các thay đổi destructive.
- Giới hạn tác động khi job bị lỗi hoặc bị lạm dụng.

### 34.2. Redaction trong báo cáo lỗi

`QuarantineRecord.reason` không nên chứa nguyên object có PII/secret. Lưu record ID, source revision, error code và đường dẫn trường; payload chi tiết cần nằm ở kho bảo vệ riêng với chính sách retention.

### 34.3. Không lấy production PII làm fixture công khai

Golden vectors có thể dùng dữ liệu tổng hợp đã tạo có chủ đích. Nếu cần dữ liệu thật để chẩn đoán, phải tuân thủ chính sách nội bộ, anonymization/redaction và quyền truy cập.

### 34.4. Lưu vết sự thay đổi dữ liệu

Một migration ảnh hưởng dữ liệu quan trọng nên có:

```text
runId, migrationId, code/build version, operator/approver,
source snapshot/offset, step versions,
start/end time, counts, error summary,
verification evidence, cutover decision
```

Đây là metadata để audit, không phải lý do lưu toàn bộ dữ liệu nhạy cảm trong log.

## 35. Những ngộ nhận thường gặp

**“Đã đổi tên cột thì dữ liệu đã được migrate.”** Không. Có thể còn rows thiếu/không đúng giá trị, ứng dụng cũ còn dùng tên cũ.

**“Đổi `schemaVersion` thành 3 là đủ.”** Không. Tất cả field phải đúng V3, và bất biến từ version nguồn phải được giữ.

**“TypeScript cast sang V3 là phép chuyển đổi.”** Không. Type assertion không sửa hay validate runtime value.

**“JSON hợp lệ thì hợp đồng miền hợp lệ.”** Không. Cần kiểm tra kiểu, đơn vị, IDs, timestamps, references và giới hạn.

**“Một hàm pure deterministic nghĩa là toàn job idempotent.”** Không. Writes, checkpoint, messages và retries có semantics riêng.

**“Migration chạy lại chắc chắn an toàn vì SQL update chỉ ghi cùng field.”** Không. Có thể ghi đè concurrent writes hoặc tạo side effects lần nữa.

**“Sau checkpoint K, mọi dữ liệu nhỏ hơn K chắc chắn đã ở V3.”** Không nếu có quarantine, concurrent inserts hoặc writes không theo protocol.

**“Dùng OFFSET là cách resume ổn định khi bảng đang thay đổi.”** Không. Offset có thể bỏ sót/trùng khi tập rows đổi.

**“Dual write là atomic vì code gọi hai hàm nối tiếp.”** Không. Hai stores cần transaction/coordination hoặc reconciliation.

**“Có CDC thì không cần consistent snapshot.”** Không. Phải ghép đúng snapshot boundary và log offset để tránh mất/nhân đôi.

**“Kiểm tra tổng tiền cả bảng là đủ.”** Không. Hoán đổi tiền giữa hai ID có thể giữ nguyên aggregate.

**“Đã validate V3 thì chắc chắn migration bảo toàn thông tin.”** Không. Output hợp lệ vẫn có thể sai so với source; cần assert invariants.

**“Có thể mặc định field lịch sử thiếu bằng 0/false.”** Chỉ khi có business contract chứng minh điều đó đúng. Nếu không, phải đánh dấu unknown hoặc sửa có kiểm chứng.

**“Event log cũ nên luôn được rewrite sang schema mới.”** Không. Upcast-on-read có thể phù hợp hơn, tùy audit, replay và compatibility.

**“Rollback deploy là rollback data.”** Không. Data mới có thể không hạ cấp được, và restore backup cũ có thể mất writes mới.

**“Backfill song song càng nhiều worker càng tốt.”** Không. Database I/O, transaction contention, replication lag và memory có thể là nút thắt.

**“Chuyển qua SoA giúp mọi migration nhanh hơn.”** Không. Nếu chủ yếu parse, validate và I/O, chi phí packing có thể vượt lợi ích.

**“Di trú thành công chỉ cần chạy xong không throw.”** Không. Cần coverage, invariants, verification, cutover và owner của exceptions.

## 36. Checklist triển khai di trú có thể kiểm tra

| Giai đoạn | Điều cần xác nhận |
| --- | --- |
| **Xác định phạm vi** | Source version, data set, key range, bao nhiêu consumer? |
| **Hợp đồng** | Schema, units, nullability, enums, temporal precision? |
| **Tiền điều kiện** | Dữ liệu lịch sử có đáp ứng giả định của từng bước không? |
| **Bất biến** | ID, money, state, instant, order, references được giữ thế nào? |
| **Thiết kế bước** | Các hàm Vn→Vn+1 độc lập, validate từng output? |
| **Dữ liệu không suy được** | Unknown/default/enrichment/quarantine có chính sách? |
| **Kiểm thử** | Golden, property-based, cross-version, round-trip khi lossless? |
| **Preflight** | Inventory, backup/snapshot, dry run, quyền chạy? |
| **Expand** | New schema/readers sẵn, old consumers chưa bị phá? |
| **Concurrency** | Revision guard/CDC/write path/transaction đúng? |
| **Batch** | Stable keyset, limits, nguồn sự thật và high-water mark? |
| **Retry** | Commit idempotent, checkpoint sau data, quarantine bền? |
| **Verification** | Coverage, per-ID values, aggregates và app behavior? |
| **Cutover** | Metrics, canary, rollback window và exit criteria đạt? |
| **Contract** | Consumer cũ đã hết, backup/restore policy rõ? |
| **Audit** | Run ID, code version, source version, evidence và exceptions? |
| **Performance** | Memory, DB load, log growth, lag, p95/p99 trong giới hạn? |
| **Bảo mật** | Least privilege, PII redaction, retention và approvals? |

Một migration **có thể kiểm tra** là migration mà kết quả có thể được **bác bỏ hoặc xác nhận bằng tiêu chí rõ**, chứ không phải script được viết nhiều comment hoặc chạy rất nhanh.

## 37. Bài tập thực hành

### Bài tập 1: Viết hợp đồng ba phiên bản

Cho V1 có `id`, `amountVndMinor`, `createdAt`, `status`. V2 nhóm currency/amount và đổi status enum. V3 đổi timestamp sang epoch milliseconds.

**Yêu cầu:** Viết schema cho từng phiên bản, nêu các tiền điều kiện cần chứng minh từ dữ liệu lịch sử và liệt kê bất biến V1→V3.

**Gợi ý:** Currency VND chỉ được điền khi hợp đồng V1 thực sự chỉ VND; amount và instant không đổi.

### Bài tập 2: Phát hiện phép chuyển đổi sai

Một developer viết:

```typescript
const total = Number(old.amountVndMinor) / 100;
```

rồi lưu `total` thành JSON number.

**Yêu cầu:** Nêu hai rủi ro liên quan đơn vị và độ chính xác; đề xuất cách di trú không mất bit.

**Gợi ý:** Dùng decimal/integer string hoặc bigint theo contract. Không tự thay minor units bằng major units mà không có policy.

### Bài tập 3: Kiểm tra timestamp

V2 chứa `"2026-02-14T10:30:00.000Z"`.

**Yêu cầu:** Chứng minh phép chuyển sang epoch milliseconds không đổi instant bằng kiểm tra ngược. Nếu input chứa microseconds thì sao?

**Gợi ý:** `new Date(epoch).toISOString()` phải khớp. V3 epoch milliseconds không giữ được microseconds đầy đủ.

### Bài tập 4: Dữ liệu lịch sử bẩn

Có 10.000 rows, trong đó 12 status `"Paid"`, 4 timestamp sai và 2 amount có định dạng `"120.000"`.

**Yêu cầu:** Thiết kế chính sách sửa/quarantine; những trường hợp nào có thể tự sửa với bằng chứng? Vì sao không đặt mặc định 0?

**Gợi ý:** Yêu cầu đặc tả lịch sử cho từng kiểu lỗi. Không suy từ tên field rằng dấu chấm là phân cách hàng nghìn.

### Bài tập 5: Validation V3 chưa đủ

Một V3 record có total hợp lệ `"500000"` nhưng V1 nguồn chỉ có `"50000"`.

**Yêu cầu:** Viết một assertion bảo toàn amount và giải thích tại sao `readV3` không tự phát hiện bug này.

**Gợi ý:** Output có thể đúng schema nhưng sai giá trị. So per-ID và source revision.

### Bài tập 6: Idempotency ở hai tầng

`migrate1To2` được gọi hai lần cho cùng V1, mỗi lần cho cùng V2. Job cũng gửi event `OrderMigrated` sau khi write.

**Yêu cầu:** Vì sao job vẫn có thể phát event trùng? Thiết kế idempotency key hoặc transactional outbox.

**Gợi ý:** Một phép biến đổi thuần không kiểm soát network side effects.

### Bài tập 7: Ghi đồng thời

Backfill đọc revision 17 rồi writer cập nhật revision 18 trước khi job commit.

**Yêu cầu:** Viết điều kiện SQL ngăn ghi đè revision 18, và nêu cách xử lý khi câu lệnh ảnh hưởng 0 row.

**Gợi ý:** Conditional update theo source revision; đọc lại và requeue thay vì đánh dấu done.

### Bài tập 8: Checkpoint sau commit

Một batch chứa 500 rows, 400 đã ghi rồi process crash trước khi checkpoint được lưu.

**Yêu cầu:** Trình bày cách resume không nhân đôi dữ liệu. Vì sao checkpoint trước data commit nguy hiểm hơn?

**Gợi ý:** Replay batch, commit idempotent và kiểm tra record đã ở V3.

### Bài tập 9: High-water mark và inserts mới

Keyset scan đã đi qua ID `ORD-500000`. Một writer mới insert record có ID `ORD-400000`.

**Yêu cầu:** Vì sao scan tiếp theo không thấy record này? Đề xuất snapshot+CDC hoặc write-path guarantee.

**Gợi ý:** Keyset cursor chỉ tăng; không bao phủ writes có khóa nằm sau về thời gian nhưng trước theo thứ tự ID.

### Bài tập 10: Dual write thất bại giữa chừng

Ứng dụng ghi V1 thành công rồi ghi V2 thất bại.

**Yêu cầu:** Phân tích quan sát của readers cũ/mới và đề xuất giải pháp khi hai stores không chia sẻ transaction.

**Gợi ý:** Outbox/CDC, idempotent writes, reconciliation; không hứa atomicity từ hai lời gọi nối tiếp.

### Bài tập 11: Đối soát per-ID

Có ba đơn hàng A=100, B=200, C=300. Output ghi A=200, B=100, C=300.

**Yêu cầu:** Vì sao tổng 600 không chứng minh migration đúng? Thiết kế kiểm tra khóa–giá trị phù hợp.

**Gợi ý:** Tổng không đổi, nhưng identity mapping sai.

### Bài tập 12: Thêm field không thể suy lịch sử

V3 yêu cầu `paymentMethod`, V1 không lưu giá trị này.

**Yêu cầu:** Nêu các lựa chọn đúng về schema/policy và vì sao không được lấy payment method hiện tại của customer làm giá trị lịch sử.

**Gợi ý:** Unknown/nullable, historical lookup có provenance, hoặc quarantine/manual review.

### Bài tập 13: Event log upcast

Event V1 có `eventId` và `occurredAt`, V3 có thêm một field optional.

**Yêu cầu:** So sánh upcast-on-read với rewrite log; nêu invariant về event identity, order và replay side effects.

**Gợi ý:** Không gửi lại email/webhook khi replay projection.

### Bài tập 14: Chiến lược rollback

Một writer V3 đã tạo records mới dùng currency USD, trong khi V1 chỉ hiểu VND.

**Yêu cầu:** Reverse V3→V1 có toàn phần không? Đề xuất roll-forward hoặc compatibility policy để tránh mất dữ liệu.

**Gợi ý:** V1 không thể biểu diễn USD mà không thay hợp đồng; backup cũ có thể mất writes mới.

### Bài tập 15: Chọn số worker

Một backfill 100 triệu rows đạt 10.000 rows/s với 4 workers, nhưng thêm workers làm database CPU, replication lag và p99 tăng mạnh.

**Yêu cầu:** Tại sao không tiếp tục tăng workers? Đề xuất metrics và phương án điều tiết batch/rate.

**Gợi ý:** Bottleneck thường chuyển sang I/O/storage, không còn CPU transformation.

### Bài tập 16: Property-based test

**Yêu cầu:** Sinh 10.000 V1 hợp lệ, bảo đảm V1→V2→V3 giữ ID, tiền, instant, status mapping; bổ sung trường hợp input invalid.

**Gợi ý:** Dùng source seed có thể tái lập và báo minimal counterexample khi test lỗi.

### Bài tập 17: ECS snapshot migration

Một thế giới ECS có nhiều chunk, entity ID ổn định nhưng dense rows thay đổi khi compact.

**Yêu cầu:** Đề xuất cách migrate component schema V1→V2 mà không nhầm Position/Velocity và không serialize state nửa chừng.

**Gợi ý:** Duy trì mapping ID–chunk–row, ownership riêng, structural barrier và validate cột.

### Bài tập 18: Đặt exit criteria

Tập nguồn có 1 triệu rows, 999.999 rows thành V3, một row quarantine vì amount không rõ. Mọi tổng đều khớp nếu bỏ row lỗi.

**Yêu cầu:** Có thể tuyên bố migration hoàn thành không? Viết tiêu chí ngoại lệ, owner xử lý và policy cutover.

**Gợi ý:** Chỉ khi business owner phê duyệt ngoại lệ hoặc row được sửa theo hợp đồng; số tổng khớp sau khi bỏ dữ liệu không chứng minh dữ liệu đầy đủ.

## 38. Ghi nhớ

**Di trú dữ liệu có thể kiểm tra** là một chuỗi các phép chuyển đổi **có version, tiền điều kiện, bất biến, hậu điều kiện và bằng chứng xác minh**. Giá trị lớn nhất không phải số dòng code của script, mà là khả năng trả lời chính xác: *dữ liệu nào đã chuyển, dữ liệu nào chưa, giá trị có được giữ đúng nghĩa không, khi lỗi xảy ra có thể chạy lại hay phục hồi thế nào?*

Những nguyên tắc quan trọng:

- **Tách các phiên bản:** định nghĩa schema nguồn/đích độc lập, validate từng bước Vn→Vn+1.
- **Bảo toàn semantics:** identity, tiền, đơn vị, thời điểm, trạng thái và quan hệ phải có assertions rõ.
- **Không bịa dữ liệu thiếu:** default chỉ khi đã được domain/historical contract chứng minh; nếu không, quarantine/lookup có provenance.
- **Pure transform không đủ:** retry, checkpoint, write conflicts, side effects và transaction cần giao thức riêng.
- **Triển khai theo pha:** expand readers/storage, migrate/backfill/catch-up, verify/cutover, rồi mới contract schema cũ.
- **Không ghi đè dữ liệu mới:** source revision/CAS/CDC hoặc cơ chế đồng bộ phù hợp để bảo vệ concurrent writes.
- **Đối soát độc lập:** validation output, per-ID checks, aggregations, business invariants và production behavior đều cần kiểm tra.
- **Rollback có điều kiện:** reverse chỉ lossless trong miền được hỗ trợ; backup restore không được âm thầm làm mất writes sau cutover.
- **DOP hỗ trợ rõ ràng:** schema contract không đồng nhất với object layout. Có thể dùng SoA, ECS chunks, xử lý batch, SIMD và immutable snapshots trong pha tính nhưng vẫn phải giữ đúng dữ liệu được trao đổi/lưu trữ.

Đối với **DATA_ORIENTED_PROGRAMMING**, tư duy này mở rộng nguyên tắc “dữ liệu là hợp đồng” sang **thời gian và các phiên bản phần mềm**: mỗi phép biến đổi được diễn đạt tường minh, có quyền sở hữu trạng thái rõ ràng, có thể kiểm chứng bằng test và vận hành, và chỉ được công bố khi trạng thái mới thỏa đầy đủ những điều mà hệ thống đã cam kết bảo toàn.


