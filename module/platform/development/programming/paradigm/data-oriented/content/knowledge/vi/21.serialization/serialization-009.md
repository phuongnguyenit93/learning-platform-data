# Kiểm chứng tính tương đương sau một vòng mã hóa và giải mã

Trong chương **Tuần tự hóa** của **Data-Oriented Programming (DOP)**, chúng ta cần biến dữ liệu đang nằm trong bộ nhớ thành một biểu diễn có thể truyền hoặc lưu trữ, rồi khôi phục nó. Quá trình này thường được gọi là **mã hóa** (*encode/serialize*) và **giải mã** (*decode/deserialize*).

Nhưng hai hàm chạy mà không báo lỗi **không chứng minh** dữ liệu sau giải mã còn đúng. Một số nguyên có thể bị làm tròn; một trường tùy chọn biến mất; thời điểm mất múi giờ; thứ tự tập hợp đổi; một kiểu giá trị bị chuyển thành chuỗi; một đối tượng mới có cùng nội dung nhưng không còn cùng danh tính tham chiếu. Nếu bài toán chỉ cần dữ liệu có cùng **ý nghĩa**, nhiều khác biệt ấy có thể chấp nhận được. Nếu ứng dụng cần chính xác từng bit hoặc từng byte, chúng lại là lỗi.

Vì vậy, câu hỏi trung tâm là:

**Sau một vòng `decode(encode(value))`, phải chứng minh những điều gì được bảo toàn, bằng cách so sánh nào và dưới những giả định nào?**

Ví dụ, một dịch vụ nhận lô số đo cảm biến. Phần nghiệp vụ cần giữ đúng ID, thời điểm, các số đo và cờ chất lượng; thứ tự của **danh sách số đo** phải ổn định, nhưng thứ tự của **nhãn** có thể không quan trọng. Khi encode sang JSON rồi decode lại, kiểm tra đơn thuần rằng hai object có cùng địa chỉ hoặc chuỗi JSON giống hệt nhau không diễn đạt đúng hợp đồng đó.

**Mục tiêu bài học:** phân biệt tương đương theo byte, cấu trúc và ngữ nghĩa; xác định bất biến của round-trip; xây codec TypeScript có schema/version và validation; kiểm tra số thực, Unicode, thời gian, trường tùy chọn, collection và các định dạng nhị phân; áp dụng golden vectors, property-based/differential/fuzz tests; đánh giá thay đổi phiên bản, bảo mật, chi phí copy và hiệu năng end-to-end. Các nguyên tắc này hỗ trợ DOP — hợp đồng dữ liệu rõ ràng, xử lý tách khỏi mô hình lưu trữ — đồng thời có ý nghĩa với DOD, SoA, ECS, batch và dữ liệu SIMD.

## 1. Round-trip là một phép thử về hợp đồng dữ liệu

Giả sử:

- `D` là miền các giá trị dữ liệu có ý nghĩa trong ứng dụng;
- `W` là miền các biểu diễn trên wire, file hoặc bộ nhớ nhị phân;
- `E: D → W` là phép mã hóa;
- `P: W → D` là phép giải mã (chỉ xác định với input hợp lệ);
- `N: D → D` là phép **chuẩn hóa** theo hợp đồng;
- `≈` là quan hệ **tương đương được ứng dụng chấp nhận**.

Phép thử cốt lõi:

\[
P(E(x)) \approx N(x), \qquad x\in D_{\mathrm{valid}}.
\]

Nếu format và kiểu dữ liệu cho phép khôi phục **chính xác** và không có bước chuẩn hóa, có thể chọn `N(x)=x` và so sánh nghiêm ngặt. Nếu format được thiết kế chỉ lưu một **phép chiếu dữ liệu** hoặc chuẩn hóa nhãn/số thực, đòi `P(E(x))` bằng nguyên object gốc theo mọi khía cạnh sẽ sai mục tiêu.

```text
Giá trị nguồn x (thuộc domain)
      |
      v
  Validate + Normalize N(x)
      |
      v
    Encode E
      |
      v
  Wire / bytes / JSON
      |
      v
    Decode P
      |
      v
  Giá trị phục hồi x'
      |
      v
 Compare x' với N(x) theo hợp đồng
```

Mục đích của test không phải chỉ là nhận được `true`, mà phải chỉ ra **field nào cần bằng nhau, field nào được chuẩn hóa, thông tin nào được phép mất và thông tin nào tuyệt đối không được đổi**.

## 2. Bốn mức độ tương đương cần phân biệt

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| **Đồng nhất byte** (*byte equality*) | Hai biểu diễn có cùng mọi byte, cùng thứ tự không? | `01 02` khác `02 01` dù có thể diễn giải cùng giá trị theo endian khác |
| **Đồng nhất cấu trúc** (*structural equality*) | Cùng field, cùng kiểu, cùng phần tử và thứ tự cần giữ? | Hai object JavaScript độc lập nhưng có cùng thuộc tính |
| **Tương đương ngữ nghĩa** (*semantic equality*) | Hai giá trị dẫn tới cùng hành vi/nghĩa nghiệp vụ? | Tập nhãn `["a","b"]` và `["b","a"]` có thể tương đương |
| **Đồng nhất danh tính/đồ thị tham chiếu** | Các node có cùng alias, chu trình hoặc identity như trước? | Hai field cùng trỏ một object trước encode vẫn chia sẻ sau decode? |

Với JSON thông thường, `JSON.parse(JSON.stringify(x)) === x` hầu như luôn **false** cho object, vì parse tạo đối tượng mới. Đây không phải lỗi nếu hợp đồng chỉ đòi giá trị tương đương.

```ts
const original = { id: "A", quantity: 2 };
const restored = JSON.parse(JSON.stringify(original));

console.log(original === restored); // false: tham chiếu khác.
console.log(original.id === restored.id); // true.
console.log(original.quantity === restored.quantity); // true.
```

Ngược lại, một chương trình dựa vào **aliasing** có thể không chấp nhận việc phục hồi thành hai object độc lập dù nội dung giống nhau. **Đừng dùng deep equality như một câu trả lời mặc định cho mọi định dạng dữ liệu.**

## 3. Hai định luật round-trip khác nhau

Có hai hướng cần thử, với ý nghĩa khác nhau.

### 3.1. Giá trị → biểu diễn → giá trị

\[
\operatorname{decode}(\operatorname{encode}(x))\approx N(x).
\]

Đây là **value round-trip**: thông tin cần thiết cho ứng dụng còn đúng sau khi serialize.

### 3.2. Biểu diễn → giá trị → biểu diễn

\[
\operatorname{encode}(\operatorname{decode}(w)) = C(w)
\]

Trong đó `C` là phép **chuẩn hóa biểu diễn** nếu format có nhiều cách encode cùng một giá trị. Với JSON:

```json
{"a":1,"b":2}
```

và:

```json
{ "b": 2, "a": 1 }
```

có thể tương đương theo giá trị, nhưng **khác byte** vì whitespace và thứ tự thuộc tính. Không nên yêu cầu `encode(decode(w)) === w` cho mọi JSON hợp lệ.

Nếu encoder tạo **biểu diễn canonical ổn định** và decoder hiểu đúng biểu diễn ấy, một bất biến mạnh hơn là:

\[
E(P(E(x))) = E(x).
\]

Tức **mã hóa lại một biểu diễn do chính encoder sinh ra không làm thay đổi byte**. Điều này có thể hữu ích cho cache key, hash nội dung, snapshot và kiểm thử tính xác định. Tuy nhiên, **canonical JSON tự thiết kế chỉ ổn định trong phạm vi hợp đồng và implementation**, không đương nhiên tương đương một chuẩn canonical JSON được công nhận.

## 4. Những thông tin thường mất sau encode/decode

Trước khi thiết kế codec, cần biết định dạng có thể biểu diễn điều gì.

| Dữ liệu nguồn | Hành vi thường gặp với `JSON.stringify/parse` | Quyết định hợp đồng cần có |
|---|---|---|
| `undefined` trong object | Thuộc tính có thể bị bỏ | Phân biệt absent và null hay không? |
| `undefined` trong array | Phần tử có thể thành `null` | Có cho phép hole hoặc phần tử thiếu? |
| `NaN`, `Infinity` | Khi stringify thành JSON, giá trị có thể thành `null` | Từ chối hay mã hóa bằng tag riêng? |
| `-0` | Thường được ghi thành `0` | Cần phân biệt dấu của 0 không? |
| `BigInt` | `JSON.stringify` mặc định ném lỗi | Dùng chuỗi decimal/tag với validation? |
| `Date` | `Date.toJSON` thường tạo chuỗi ISO | Khôi phục Date, giữ epoch hay giữ chuỗi? |
| `Map`, `Set` | Không tự bảo toàn nội dung theo cấu trúc mong muốn | Quy định dạng mảng và thứ tự/tính duy nhất |
| `Uint8Array` | Không tự thành blob nhị phân JSON chuẩn | Dùng base64, mảng số hoặc format binary |
| `class instance` | Prototype/phương thức không được bảo toàn | Dùng DTO và factory/validator |
| Object có chu trình | JSON chuẩn thường ném lỗi | Dùng ID/graph codec hoặc từ chối |
| Cặp field cùng trỏ một object | Alias thường mất sau parse | Cần bảo toàn identity hay chỉ giá trị? |
| Số nguyên vượt miền an toàn JS | Có thể mất chính xác | Giới hạn `safe integer` hoặc lưu string |
| String Unicode | Byte UTF-8 và các dạng chuẩn hóa có thể khác | Chọn encoding, normalization rõ ràng |

**Quy tắc quan trọng:** nếu format không hỗ trợ một trường hợp, có thể **từ chối input**. Không bắt buộc hỗ trợ mọi giá trị của ngôn ngữ lập trình. Một codec nhỏ với miền hợp lệ chặt chẽ thường đúng và dễ kiểm chứng hơn một codec cố giữ mọi thứ mà không có hợp đồng rõ.

## 5. Xác định tập dữ liệu hợp lệ và phép chuẩn hóa

Ví dụ xuyên suốt bài là **lô số đo cảm biến**:

```ts
type Quality = "ok" | "warn";

type Reading = Readonly<{
  sensorId: string;
  value: number;
  quality: Quality;
}>;

type MeasurementBatch = Readonly<{
  batchId: string;
  capturedAtMs: number;
  readings: ReadonlyArray<Reading>;
  labels: ReadonlyArray<string>;
  note?: string;
}>;
```

Hợp đồng miền:

1. `batchId` và mỗi `sensorId` là chuỗi ID không rỗng, giới hạn chiều dài, không tự cắt khoảng trắng; các `sensorId` trong một batch phải duy nhất.
2. `capturedAtMs` là số nguyên an toàn, không âm, đơn vị **mili-giây từ Unix epoch UTC**. Không lưu chuỗi ngày giờ tùy múi giờ.
3. `readings` là **danh sách có thứ tự**: thứ tự bản ghi là một phần dữ liệu.
4. `value` là số JavaScript hữu hạn. `NaN`/`±Infinity` bị từ chối. `-0` được chuẩn hóa thành `+0` vì bài toán này **không phân biệt dấu zero**.
5. `quality` chỉ nhận `"ok"` hoặc `"warn"`.
6. `labels` mang nghĩa **tập hợp nhãn**: bỏ trùng và sắp xếp để có biểu diễn canonical. Thứ tự nhập nhãn không có ý nghĩa nghiệp vụ.
7. `note` có thể **vắng mặt**. Nếu có thì phải là chuỗi hợp lệ; `null`, `undefined` hiện diện và chuỗi rỗng không được coi là cùng một giá trị.
8. Số phần tử, chiều dài trường và số byte trên wire có giới hạn rõ.

Hai batch như:

```ts
const batchA: MeasurementBatch = {
  batchId: "b-01",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "s-1", value: -0, quality: "ok" },
    { sensorId: "s-2", value: 12.5, quality: "warn" }
  ],
  labels: ["beta", "alpha", "alpha"]
};

const batchB: MeasurementBatch = {
  batchId: "b-01",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "s-1", value: 0, quality: "ok" },
    { sensorId: "s-2", value: 12.5, quality: "warn" }
  ],
  labels: ["alpha", "beta"]
};
```

được coi là **tương đương ngữ nghĩa** trong phạm vi hợp đồng trên, nhưng hai object không giống byte hay cấu trúc chưa chuẩn hóa. Nếu ứng dụng khác dùng `-0` để biểu diễn hướng đo hoặc phụ thuộc thứ tự nhãn, hợp đồng này **không phù hợp**; nó phải định nghĩa tương đương khác.

## 6. Kiểu TypeScript không thay thế validation runtime

Một type alias TypeScript giúp trình biên dịch phát hiện một số lỗi khi code được type-check, nhưng input từ JSON, file, mạng hoặc `unknown` **không tự biến thành dữ liệu hợp lệ**. `JSON.parse` không xác nhận rằng `capturedAtMs` là số nguyên an toàn hoặc `quality` có giá trị được cho phép.

Đường dữ liệu nên tách:

```mermaid
flowchart LR
    U["Input unknown / bytes"] --> F["Giới hạn bytes + parse syntax"]
    F --> V["Runtime schema validation"]
    V --> N["Normalize về domain DTO"]
    N --> P["Pure processing"]
    P --> E["Encode theo wire schema/version"]
    E --> W["Byte stream / file"]
```

Ở lần encode, ứng dụng cũng có thể validate một lần tại ranh giới miền hoặc chuẩn hóa giá trị mới sinh; không nên trông chờ việc TypeScript đã khai báo type là bằng chứng input runtime đúng. Hợp đồng này đặc biệt quan trọng khi dữ liệu đến từ service viết bằng ngôn ngữ khác.

## 7. Cài đặt bộ chuẩn hóa TypeScript có kiểm tra giới hạn

Các đoạn mã từ mục này đến mục 10 là **một ví dụ codec TypeScript liền mạch**, có thể đặt trong cùng module TypeScript chạy trên môi trường hỗ trợ `TextEncoder/TextDecoder`. Chúng không yêu cầu thư viện bên thứ ba. Mục tiêu là minh họa bất biến, không thay thế hoàn toàn thư viện schema/serializer đã được kiểm chứng.

### 7.1. Hằng số và helper kiểm tra cấu trúc

```ts
const MAX_WIRE_BYTES = 1_048_576; // 1 MiB
const MAX_READINGS = 10_000;
const MAX_LABELS = 128;
const MAX_ID_LENGTH = 64;
const MAX_NOTE_LENGTH = 2_048;

type PlainRecord = Record<string, unknown>;

function asRecord(value: unknown, path: string): PlainRecord {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new Error(path + ": expected object");
  }
  const proto = Object.getPrototypeOf(value);
  if (proto !== Object.prototype && proto !== null) {
    throw new Error(path + ": expected plain object");
  }
  return value as PlainRecord;
}

function own(record: PlainRecord, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(record, key);
}

function checkKeys(
  record: PlainRecord,
  required: ReadonlyArray<string>,
  optional: ReadonlyArray<string>,
  path: string
): void {
  const allowed = new Set([...required, ...optional]);
  for (const key of required) {
    if (!own(record, key)) {
      throw new Error(path + ": missing " + key);
    }
  }
  for (const key of Object.keys(record)) {
    if (!allowed.has(key)) {
      throw new Error(path + ": unexpected " + key);
    }
  }
}

function idString(value: unknown, path: string): string {
  if (typeof value !== "string" ||
      value.length === 0 ||
      value.length > MAX_ID_LENGTH ||
      value.trim() !== value) {
    throw new Error(path + ": invalid identifier");
  }
  return value;
}

function timestampMs(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) ||
      value < 0) {
    throw new Error("capturedAtMs: invalid epoch milliseconds");
  }
  // -0 cũng là số nguyên an toàn nhưng JSON sẽ ghi thành 0.
  return Object.is(value, -0) ? 0 : value;
}
```

Trong ví dụ, `idString` không tự thay đổi Unicode hoặc cắt khoảng trắng. Đối với ID hệ thống, việc âm thầm chuẩn hóa có thể đổi danh tính; muốn làm vậy phải thiết kế thành quy tắc nghiệp vụ riêng. Giới hạn `value.length` ở đây tính theo **UTF-16 code units của JavaScript**, còn giới hạn cuối cùng của wire tính theo **số byte UTF-8**.

### 7.2. Chuẩn hóa từng reading và toàn batch

```ts
function normalizeReading(input: unknown, index: number): Reading {
  const path = "readings[" + index + "]";
  const record = asRecord(input, path);
  checkKeys(
    record,
    ["sensorId", "value", "quality"],
    [],
    path
  );

  const sensorId = idString(record.sensorId, path + ".sensorId");
  const value = record.value;
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(path + ".value: non-finite number");
  }
  if (record.quality !== "ok" && record.quality !== "warn") {
    throw new Error(path + ".quality: unsupported value");
  }

  return {
    sensorId,
    value: Object.is(value, -0) ? 0 : value,
    quality: record.quality
  };
}

function normalizeBatch(input: unknown): MeasurementBatch {
  const record = asRecord(input, "batch");
  checkKeys(
    record,
    ["batchId", "capturedAtMs", "readings", "labels"],
    ["note"],
    "batch"
  );

  const batchId = idString(record.batchId, "batchId");
  const capturedAtMs = timestampMs(record.capturedAtMs);

  if (!Array.isArray(record.readings) ||
      record.readings.length > MAX_READINGS) {
    throw new Error("readings: invalid array length");
  }
  const readings: Reading[] = record.readings.map(
    (value: unknown, index: number) => normalizeReading(value, index)
  );
  const sensorIds = new Set<string>();
  for (const item of readings) {
    if (sensorIds.has(item.sensorId)) {
      throw new Error("readings: duplicate sensorId");
    }
    sensorIds.add(item.sensorId);
  }

  if (!Array.isArray(record.labels) ||
      record.labels.length > MAX_LABELS) {
    throw new Error("labels: invalid array length");
  }
  const labels = [...new Set(
    record.labels.map((item: unknown, i: number) =>
      idString(item, "labels[" + i + "]")
    )
  )].sort(); // Quy tắc canonical: so sánh mã UTF-16 mặc định.

  const hasNote = own(record, "note");
  if (hasNote && (
      typeof record.note !== "string" ||
      record.note.length === 0 ||
      record.note.length > MAX_NOTE_LENGTH)) {
    throw new Error("note: invalid optional field");
  }

  return {
    batchId,
    capturedAtMs,
    readings,
    labels,
    ...(hasNote ? { note: record.note as string } : {})
  };
}
```

**Vì sao đây là chuẩn hóa chứ không chỉ validation?** Hàm biến `-0` thành `0`, biến nhãn thành một tập được sắp xếp/loại trùng và tạo một object kết quả với field đúng thứ tự đã quy định. Nó **không** thay đổi thứ tự `readings` vì đó là một phần contract.

**Giới hạn có chủ đích:** ví dụ nhận plain objects trong bộ nhớ và JSON object ở ranh giới, không hỗ trợ class instance, Map, Set hay object đồ thị có chu trình. Với dữ liệu không tin cậy có getter/Proxy gây side effect, nên parse từ byte/JSON trước khi validate hoặc thiết lập ranh giới an toàn tương đương. `Object.keys` cũng không phát hiện duplicate key **trong văn bản JSON gốc**, vì parser đã xử lý chúng trước khi tạo object.

## 8. Encode và decode một wire format có version

Wire schema V1 lưu các field domain cộng `schemaVersion: 1`. Thứ tự field được encoder xác định tường minh; decoder kiểm tra version và giới hạn kích thước **trước khi tạo object nghiệp vụ**.

```ts
function encodeBatch(input: MeasurementBatch): Uint8Array {
  const value = normalizeBatch(input);
  const wire = {
    schemaVersion: 1,
    batchId: value.batchId,
    capturedAtMs: value.capturedAtMs,
    readings: value.readings,
    labels: value.labels,
    ...(value.note === undefined ? {} : { note: value.note })
  };

  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_WIRE_BYTES) {
    throw new Error("Encoded batch exceeds wire size limit");
  }
  return bytes;
}

function decodeBatch(bytes: Uint8Array): MeasurementBatch {
  if (!(bytes instanceof Uint8Array) ||
      bytes.byteLength > MAX_WIRE_BYTES) {
    throw new Error("Invalid wire buffer or size");
  }

  // fatal: true giúp phát hiện byte UTF-8 không hợp lệ.
  const text = new TextDecoder("utf-8", { fatal: true })
    .decode(bytes);
  const parsed: unknown = JSON.parse(text);
  const wire = asRecord(parsed, "wire");
  checkKeys(
    wire,
    ["schemaVersion", "batchId", "capturedAtMs", "readings", "labels"],
    ["note"],
    "wire"
  );
  if (wire.schemaVersion !== 1) {
    throw new Error("Unsupported schemaVersion");
  }

  // Không truyền schemaVersion xuống domain DTO.
  return normalizeBatch({
    batchId: wire.batchId,
    capturedAtMs: wire.capturedAtMs,
    readings: wire.readings,
    labels: wire.labels,
    ...(own(wire, "note") ? { note: wire.note } : {})
  });
}
```

Các đặc điểm quan trọng:

- Bản wire có **version rõ ràng**, giúp tránh giải mã một schema khác như thể vẫn là V1.
- Decoder từ chối **UTF-8 lỗi, JSON sai cú pháp, field lạ, thiếu field, sai kiểu, số không hữu hạn, số nguyên timestamp không an toàn, nhãn và reading không hợp lệ**.
- Encoder tạo object mới với các field đã chọn; không đưa reference tới DOM, callback hoặc đối tượng nghiệp vụ tùy ý lên wire.
- Cả encoder và decoder áp dụng **cùng phép chuẩn hóa**, nhưng decoder vẫn kiểm tra được các điều kiện độc lập như version và giới hạn bytes.
- Output `MeasurementBatch` không chứa `schemaVersion`; thông tin về wire nằm ở adapter, không lan vào logic xử lý.

**Chính sách field lạ trong ví dụ là từ chối.** Một protocol cần forward compatibility có thể quy định bỏ qua hoặc giữ field chưa biết; khi ấy phải thay cả decoder, định nghĩa phép tương đương phù hợp và kiểm thử việc round-trip của extension. Không có một chính sách duy nhất đúng cho mọi sản phẩm.

## 9. Kiểm chứng round-trip theo đúng phép chuẩn hóa

Dùng một phép so sánh **phù hợp với domain DTO đã chuẩn hóa**, không dùng `===` cho object.

```ts
import assert from "node:assert/strict";

const original: MeasurementBatch = {
  batchId: "batch-007",
  capturedAtMs: 1_760_000_000_123,
  readings: [
    { sensorId: "thermo-A", value: -0, quality: "ok" },
    { sensorId: "thermo-B", value: 24.75, quality: "warn" }
  ],
  labels: ["production", "calibrated", "production"],
  note: "shift-2"
};

const bytes = encodeBatch(original);
const restored = decodeBatch(bytes);
const expected = normalizeBatch(original);

assert.deepStrictEqual(restored, expected);
assert.equal(Object.is(restored.readings[0].value, -0), false);
assert.deepStrictEqual(restored.labels, ["calibrated", "production"]);
assert.equal(restored.batchId, original.batchId);
assert.equal(restored.capturedAtMs, original.capturedAtMs);

// Encoder có tính quyết định trên dữ liệu chuẩn hóa của chính nó.
const bytesAgain = encodeBatch(restored);
assert.deepStrictEqual(bytesAgain, bytes);

// Không yêu cầu cùng tham chiếu trong bộ nhớ.
assert.notStrictEqual(restored, original);
assert.notStrictEqual(restored.readings, original.readings);
```

**Những bất biến đã kiểm tra:**

1. `decode(encode(x))` bằng `normalizeBatch(x)` về cấu trúc và giá trị.
2. Dấu `-0` được chuẩn hóa có chủ đích; không gọi đây là “mất dữ liệu ngoài hợp đồng”.
3. Nhãn được sắp xếp/loại trùng; thứ tự reading được giữ.
4. `encode(decode(encode(x)))` sinh cùng bytes với `encode(x)` trong **phạm vi encoder canonical này**.
5. Khôi phục nội dung không yêu cầu tái sử dụng object reference.

### Không dùng `JSON.stringify` như một phép deep equality tổng quát

So sánh `JSON.stringify(a) === JSON.stringify(b)` không phải chiến lược chung đáng tin cậy: thứ tự field có thể khác, `undefined` bị bỏ, `NaN` biến thành `null` và object có chu trình gây lỗi. **Chỉ** trong một domain DTO đã chuẩn hóa chặt với thứ tự field và miền giá trị cố định, biểu diễn canonical mới có thể được dùng làm một tiêu chí kiểm tra phụ.

## 10. Kiểm chứng decode từ chối dữ liệu không hợp lệ

Test đường thành công là chưa đủ. Đối với dữ liệu từ bên ngoài, phải chứng minh **decode không biến input sai hợp đồng thành một đối tượng nghiệp vụ dường như hợp lệ**.

Đoạn kiểm thử sau dùng lại `assert` đã import ở mục 9.

```ts
function wireBytes(input: unknown): Uint8Array {
  return new TextEncoder().encode(JSON.stringify(input));
}

const minimalWire = {
  schemaVersion: 1,
  batchId: "batch-A",
  capturedAtMs: 1_760_000_000_123,
  readings: [{ sensorId: "s-1", value: 5, quality: "ok" }],
  labels: ["stable"]
};

const invalidWires: unknown[] = [
  { ...minimalWire, schemaVersion: 2 },
  { ...minimalWire, capturedAtMs: 2 ** 53 },
  { ...minimalWire, readings: [{ sensorId: "s-1",
      value: null, quality: "ok" }] },
  { ...minimalWire, readings: [{ sensorId: "s-1",
      value: 5, quality: "invalid" }] },
  { ...minimalWire, labels: [null] },
  { ...minimalWire, unknownField: true },
  { ...minimalWire, note: null },
  { ...minimalWire, readings: [
      { sensorId: "s-1", value: 1, quality: "ok" },
      { sensorId: "s-1", value: 2, quality: "warn" }
    ] }
];

for (const candidate of invalidWires) {
  assert.throws(() => decodeBatch(wireBytes(candidate)));
}

// Dữ liệu text sai cú pháp.
assert.throws(() => decodeBatch(
  new TextEncoder().encode("{unfinished")
));

// Chuỗi byte UTF-8 không hợp lệ.
assert.throws(() => decodeBatch(
  Uint8Array.from([0xC3, 0x28])
));
```

Trong trường hợp test `value: null`, lý do thật cần chặn là **JSON đã có thể biến số không hữu hạn thành null trong quá trình encode sai**. Decoder không thể biết giá trị gốc từng là NaN hay Infinity, nhưng có thể **từ chối null vì nó vi phạm hợp đồng**.

Ngoài exception, hệ thống sản xuất nên có **kiểu lỗi có cấu trúc** (ví dụ `INVALID_UTF8`, `UNSUPPORTED_VERSION`, `INVALID_FIELD`, `TOO_LARGE`), logging đã làm sạch dữ liệu nhạy cảm và cách xử lý thông điệp lỗi theo chính sách, thay vì gửi nguyên payload không tin cậy vào log.

## 11. Số học: khi nào dữ liệu “bằng nhau” nhưng không chính xác?

Số là một nguồn lỗi round-trip tinh vi.

### 11.1. Số nguyên an toàn

JavaScript dùng `number` dựa trên IEEE-754 binary64. Miền **số nguyên an toàn** bị giới hạn:

\[
|\mathrm{integer}|\le 2^{53}-1.
\]

Nếu một dịch vụ dùng `long` 64-bit và một dịch vụ TypeScript đọc trực tiếp sang `number`, các ID hoặc timestamp lớn có thể mất chính xác.

```ts
const nearLimit = Number.MAX_SAFE_INTEGER; // 9007199254740991
console.log(Number.isSafeInteger(nearLimit)); // true
console.log(Number.isSafeInteger(nearLimit + 1)); // false

// Hai integer khác nhau trên wire có thể bị parse thành
// cùng một number khi vượt miền biểu diễn chính xác.
```

**Chiến lược:** giới hạn timestamp/ID trong miền an toàn, dùng chuỗi decimal cho số nguyên lớn với validation canonical, hoặc dùng định dạng/kiểu hỗ trợ 64-bit chính xác như `bigint` theo adapter riêng. Không được dùng round-trip với cùng một decoder có lỗi rồi coi `deepEqual` pass là bằng chứng tương thích cross-language.

### 11.2. NaN, Infinity và âm zero

```ts
console.log(JSON.stringify({ x: NaN })); // {"x":null}
console.log(JSON.stringify({ x: Infinity })); // {"x":null}
console.log(JSON.stringify({ x: -0 })); // {"x":0}
console.log(Object.is(-0, 0)); // false
console.log(-0 === 0); // true
```

Nếu `-0` có ý nghĩa ở miền dữ liệu (ví dụ biểu diễn dấu của kết quả số), phép chuẩn hóa trong ví dụ phải **được đổi** và codec JSON cần cách lưu khác. Nếu NaN là “giá trị thiếu”, nên dùng **một representation tagged rõ** hoặc một trường trạng thái riêng, không dựa vào JSON tự đổi NaN thành null.

### 11.3. Độ chính xác của float32 và số thập phân

Binary serializer có thể dùng `float32`, làm tròn các giá trị `number` binary64:

```ts
const before = 0.1;
const afterFloat32 = Math.fround(before);
console.log(before === afterFloat32); // false
```

Nếu wire format cố ý dùng float32, bất biến phù hợp có thể là:

\[
\operatorname{decode}(\operatorname{encode}_{f32}(x))
=\operatorname{f32}(x)
\]

thay vì yêu cầu bằng binary64 gốc. Với dữ liệu tài chính cần chính xác decimal, cân nhắc **giá trị nguyên theo đơn vị nhỏ nhất** hoặc kiểu decimal được đặc tả rõ, thay vì tùy ý dùng epsilon để bỏ qua chênh lệch tiền.

**Dung sai số học** cần có ý nghĩa nghiệp vụ. `Math.abs(a-b) <= epsilon` chỉ an toàn khi hai số hữu hạn, và một epsilon tuyệt đối cố định có thể không phù hợp từ giá trị rất nhỏ đến rất lớn. Cần kết hợp sai số tuyệt đối/tương đối khi miền dữ liệu cho phép, hoặc so sánh bit/ULP theo tiêu chuẩn tính toán đã chọn.

## 12. Thời gian và múi giờ: cùng thời điểm, khác biểu diễn

Hai chuỗi thời gian có thể chỉ cùng một instant:

```text
2026-12-13T01:00:00Z
2026-12-13T08:00:00+07:00
```

Nếu domain chỉ quan tâm **thời điểm tuyệt đối**, cả hai có cùng epoch milliseconds. Nhưng nếu cần bảo toàn **múi giờ gốc, tên timezone hay thời gian lịch địa phương**, chỉ lưu epoch milliseconds là **mất thông tin ngoài hợp đồng**.

Trong ví dụ `MeasurementBatch`, `capturedAtMs` là số nguyên mili-giây UTC, nên round-trip không phụ thuộc timezone của máy chạy. Khi xuất thời gian cho UI, adapter mới chuyển sang định dạng hiển thị.

### Chú ý khi dùng Date

```ts
const originalDate = new Date("2026-12-13T01:00:00.000Z");
const text = JSON.stringify({ at: originalDate });
const parsed: unknown = JSON.parse(text);

console.log(text);
// {"at":"2026-12-13T01:00:00.000Z"}
// parsed.at là string ở runtime, không tự khôi phục Date.
```

Nếu protocol muốn giữ `Date`, decoder phải kiểm tra chuỗi ISO theo chuẩn đã chọn và **chủ động chuyển đổi**. Không nên áp dụng một “reviver” đoán mọi chuỗi giống ngày giờ trong toàn bộ object vì có thể vô tình đổi các trường vốn là text bình thường.

Một số hệ thống đo thời gian nanosecond hoặc timestamp lớn hơn miền `number`; phải quy định precision và kiểu trước khi encode.

## 13. Unicode và canonicalization chuỗi

Hai chuỗi nhìn giống nhau có thể có biểu diễn Unicode khác. Ví dụ ký tự “é”:

```ts
const composed = "\u00E9"; // Một code point.
const decomposed = "e\u0301"; // e + combining acute.

console.log(composed === decomposed); // false.
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC")); // true.
```

**Cần quyết định ở cấp field:**

- ID nghiệp vụ có được chuẩn hóa Unicode hay không?
- Nội dung người dùng nhập có cần giữ nguyên từng code point không?
- Chuỗi dùng làm khóa hash/chữ ký có cần một quy tắc canonical không?
- Giới hạn chiều dài là code units, code points hay byte UTF-8?
- Có cho phép ký tự điều khiển, surrogate chưa ghép hoặc chuỗi dài bất thường không?

Không nên “trim + lowercase + normalize” mọi string như một phép chuẩn hóa mặc định. Làm vậy có thể đổi mật khẩu, mã nhận dạng case-sensitive hoặc nội dung văn bản hợp lệ.

Trong codec ví dụ, ID được giữ nguyên nếu hợp lệ, nhãn được sắp xếp theo quy tắc rõ. `TextEncoder` phát UTF-8, `TextDecoder` với `fatal: true` từ chối byte UTF-8 không hợp lệ. Việc bảo toàn nguyên văn Unicode **không đồng nghĩa** tự chuẩn hóa NFC; nếu miền dữ liệu cần NFC, nó phải nằm trong hàm normalize và test tương đương.

## 14. Trường tùy chọn, null, default và thứ tự collection

Ba trạng thái sau không mặc định tương đương:

```json
{"id":"a"}
```

```json
{"id":"a","note":null}
```

```json
{"id":"a","note":""}
```

Trong một số protocol, thiếu field nghĩa “chưa cung cấp”, `null` nghĩa “xóa giá trị”, còn chuỗi rỗng nghĩa “đã cung cấp nhưng không có ký tự”. Nếu decoder thay tất cả bằng `undefined` mà không có chính sách, round-trip sẽ mất ý nghĩa.

**Phải ghi rõ:**

1. Field nào là bắt buộc và phải có trên wire?
2. Field nào vắng mặt được phép?
3. Field vắng mặt có default gì; default có được encode lại thành field tường minh?
4. `null` có khác absent không?
5. Danh sách nào giữ thứ tự; danh sách nào là set hoặc map?
6. Duplicate key/element có được chấp nhận và chuẩn hóa không?

Với `readings`, đổi thứ tự hai phần tử là **không tương đương**. Với `labels`, thứ tự và số lần lặp không có ý nghĩa theo hợp đồng ví dụ, nên chuẩn hóa thành danh sách đã sort và loại trùng.

### Đừng nhầm object key order với domain list order

JSON object thường được dùng như map field; hai object có thứ tự key khác nhau có thể có cùng nghĩa. Nhưng `readings` là array có thứ tự; đổi thứ tự array sẽ đổi dữ liệu. Việc áp dụng `sort()` “để kiểm tra cho dễ” cho mọi array có thể **che mất lỗi reorder thực sự**.

## 15. Định dạng nhị phân: byte order, offset và độ chính xác

Với format binary, round-trip còn liên quan **endianness, width, alignment và offset**. Một ví dụ TypeScript dùng `DataView`: số ID unsigned 16-bit và giá trị float32, cả hai big-endian.

```text
Binary record = 6 byte

Offset 0..1 : sensorCode uint16, big-endian
Offset 2..5 : value float32, big-endian

sensorCode=0x0102, value=1.0
Golden bytes: 01 02 3F 80 00 00
```

```ts
function encodeBinaryReading(
  sensorCode: number,
  value: number
): Uint8Array {
  if (!Number.isInteger(sensorCode) ||
      sensorCode < 0 || sensorCode > 0xffff ||
      !Number.isFinite(value) ||
      !Number.isFinite(Math.fround(value))) {
    throw new Error("Invalid binary reading");
  }
  const bytes = new Uint8Array(6);
  const view = new DataView(bytes.buffer);
  view.setUint16(0, sensorCode, false); // false = big-endian.
  view.setFloat32(2, value, false);
  return bytes;
}

function decodeBinaryReading(bytes: Uint8Array): {
  sensorCode: number;
  value: number;
} {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength !== 6) {
    throw new Error("Expected exactly 6 bytes");
  }
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );
  const sensorCode = view.getUint16(0, false);
  const value = view.getFloat32(2, false);
  if (!Number.isFinite(value)) {
    throw new Error("Invalid floating-point wire value");
  }
  return { sensorCode, value };
}

const golden = encodeBinaryReading(0x0102, 1.0);
console.log(Array.from(golden));
// [1, 2, 63, 128, 0, 0]

const back = decodeBinaryReading(golden);
console.log(back); // { sensorCode: 258, value: 1 }
```

Đối với float32, điều kiện chính xác là `decoded.value` bằng **`Math.fround(value)`**, không nhất thiết bằng `value` binary64. `DataView` nhận `littleEndian=false` để protocol không phụ thuộc CPU. Decoder dùng `byteOffset` và `byteLength` của view, tránh đọc nhầm khi `bytes` là một `subarray` trên buffer lớn.

**Kiểm thử cần có:** số dương/âm, `-0` nếu hợp đồng muốn giữ dấu, giá trị sát ngưỡng float32, NaN/Infinity theo policy, ID biên 0/65535, độ dài sai và **golden bytes do đặc tả xác định độc lập**.

## 16. Chuẩn hóa không đồng nghĩa cho phép mất dữ liệu tùy tiện

Một round-trip có thể hợp lệ dù mất một số chi tiết, **nếu chi tiết ấy được hợp đồng loại bỏ tường minh**. Ví dụ service chỉ gửi số đo đã làm tròn đến ba chữ số thập phân, hoặc chỉ gửi view public không chứa trường bí mật.

Hãy đặt tên phép chiếu:

\[
\pi(x)=\text{phần dữ liệu được phép hiện diện trên wire}.
\]

Khi ấy bất biến đúng là:

\[
\operatorname{decode}(\operatorname{encode}(x))
\approx N(\pi(x)).
\]

Không nên giả vờ rằng round-trip bảo toàn mọi trường của object nguồn nếu encoder cố ý bỏ chúng.

### Ví dụ public projection

```ts
type InternalAccount = Readonly<{
  id: string;
  displayName: string;
  internalRiskScore: number;
  secretToken: string;
}>;

type PublicAccount = Readonly<{
  id: string;
  displayName: string;
}>;

function toPublic(source: InternalAccount): PublicAccount {
  return {
    id: source.id,
    displayName: source.displayName
  };
}
```

Nếu serialize `PublicAccount`, test chỉ nên chứng minh khôi phục đúng `id/displayName` và **không xuất** `internalRiskScore/secretToken`. So sánh với toàn bộ `InternalAccount` là sai hợp đồng.

**Bảo mật liên quan:** không dùng “round-trip tương đương” như lý do để vô tình serialize dữ liệu nhạy cảm. Schema đầu ra cần là **allowlist**. Một phương thức encode mặc định quét tất cả field của object nghiệp vụ có thể rò thông tin khi model nội bộ thêm field mới.

## 17. Tương thích phiên bản: migration và khác biệt có chủ đích

Khi schema tiến hóa, mỗi phiên bản có thể dùng một tập trường khác nhau:

```text
V1: { id, amountMinorUnits }
V2: { id, amountMinorUnits, currency }
V3: { id, amountMinorUnits, currency, category }
```

Các câu hỏi cần quyết định:

- Decoder V2 có đọc V1 được không?
- Nếu V1 không có `currency`, migration đặt default nào, và default ấy có đúng nghiệp vụ không?
- Decoder V1 có từ chối V2 hay bỏ qua field mới?
- Nếu V2 → V1 làm mất `currency`, có được gọi là round-trip tương đương không?
- Unknown fields có được giữ để chuyển tiếp không, hay mất sau decode/re-encode?

Một migration minh họa:

```ts
type WireV1 = Readonly<{
  version: 1;
  id: string;
  amountMinorUnits: number;
}>;
type WireV2 = Readonly<{
  version: 2;
  id: string;
  amountMinorUnits: number;
  currency: "VND" | "USD";
}>;

function upgradeV1(
  old: WireV1,
  defaultCurrency: "VND" | "USD"
): WireV2 {
  return {
    version: 2,
    id: old.id,
    amountMinorUnits: old.amountMinorUnits,
    currency: defaultCurrency
  };
}
```

**Cảnh báo:** default currency ở đây **không nên tự đoán**. Nếu dữ liệu V1 chứa nhiều tiền tệ, không thể suy ra currency đúng từ một số tiền. Khi đó migration phải lấy thêm bối cảnh, đánh dấu trạng thái chưa xác định hoặc từ chối. Ví dụ trên chỉ hợp lệ khi hợp đồng V1 thực sự cho phép xác định default.

### Ma trận tương thích

| Encoder | Decoder | Kỳ vọng |
|---|---|---|
| V1 | V1 | Round-trip đúng theo V1 |
| V2 | V2 | Round-trip đúng theo V2 |
| V1 | V2 | Thành công **nếu** có migration hợp lệ |
| V2 | V1 | Từ chối hoặc chiếu xuống V1 theo policy |
| V2 có extension | V2 decoder cũ | Bỏ/giữ extension theo đặc tả, không đoán |

Đừng viết test “encode V1 → decode V2 → encode V2 → so byte với V1”. Phiên bản/schema khác nhau có thể có biểu diễn khác nhau. Hãy so **giá trị đã migration** và kiểm tra những trường được phép bổ sung hoặc mất.

## 18. Object graph, danh tính và chu trình

Không phải dữ liệu nào cũng là một cây DTO thuần. Xét một đồ thị:

```ts
const shared = { id: "node-1" };
const graph = { left: shared, right: shared };

console.log(graph.left === graph.right); // true.
const restoredGraph = JSON.parse(JSON.stringify(graph));
console.log(restoredGraph.left === restoredGraph.right); // false.
```

Về nội dung, hai nhánh giống nhau; về **identity**, chúng đã tách. Nếu thuật toán phụ thuộc việc hai cạnh chỉ tới cùng node, đây là một lỗi round-trip.

Một graph codec thực sự có thể mã hóa:

```json
{
  "nodes": [
    {"id": "node-1", "value": 100}
  ],
  "edges": [
    {"from": "root-left", "to": "node-1"},
    {"from": "root-right", "to": "node-1"}
  ]
}
```

Decoder phải tạo mỗi node đúng một lần, rồi nối các cạnh bằng ID. Khi kiểm thử, không chỉ so value của node mà còn kiểm tra **cùng ID có dẫn tới cùng instance/đỉnh đồ thị hay không** nếu đó là contract.

Với ECS, **entity handle có generation** thường chỉ có giá trị trong một world/runtime cụ thể. Serialize trực tiếp index/generation rồi load ở world khác có thể tạo handle trỏ sai entity. Cần persistent ID và mapping khôi phục ở ranh giới; việc round-trip giữ nguyên số index **không bảo đảm danh tính logic được bảo toàn**.

## 19. Golden vectors và kiểm thử liên ngôn ngữ

Round-trip bằng **cùng encoder và decoder** có thể che lỗi đối xứng. Ví dụ cả hai cùng đọc/ghi sai endian, cùng bỏ một field, hoặc cùng dùng nhầm scale (mili-giây thay vì micro-giây). Giá trị vẫn quay lại như cũ, nhưng bên thứ ba không hiểu.

**Golden vector** là cặp:

```text
Input domain có nghĩa đã được định nghĩa độc lập
       ↕
Wire bytes chính xác được tính từ đặc tả
```

Đối với `encodeBinaryReading(0x0102,1.0)` ở mục 15, golden bytes là `01 02 3F 80 00 00`. Test tốt phải xác minh **cả encode → bytes** và **bytes → decode** độc lập, không chỉ encode rồi đưa ngay vào decoder cùng module.

### Các nguồn tạo oracle

1. **Đặc tả byte chính thức:** bit width, endian, header, padding và checksum.
2. **Implementation độc lập:** một decoder bằng Java, một decoder bằng TypeScript hoặc ngôn ngữ khác.
3. **Bộ test fixture versioned:** lưu bộ dữ liệu hợp lệ/không hợp lệ và golden bytes tương ứng.
4. **Kiểm thử tương thích giữa phiên bản:** encoder/decoder các release khác nhau.
5. **Oracle miền nghiệp vụ:** bất biến về số lượng, ID, phép tổng hoặc quan hệ giữa các field.

Với dữ liệu nguồn có phiên bản, golden fixtures cần gắn **schema version** và chính sách migration. Nếu thay đổi canonicalization, hãy nêu rõ có đổi wire contract hay chỉ sửa bug nội bộ.

## 20. Property-based testing: thử luật, không chỉ thử vài ví dụ

Một vài test thủ công dễ bỏ sót **mảng rỗng, ID Unicode, giá trị sát giới hạn, note absent, thứ tự labels, negative zero và batch rất lớn**.

Property-based testing sinh nhiều input hợp lệ, rồi kiểm chứng cùng một định luật:

\[
P(E(x)) = N(x)
\]

và nếu encoder canonical:

\[
E(P(E(x))) = E(x).
\]

### 20.1. Bộ sinh có seed cố định, không yêu cầu thư viện ngoài

Đoạn TypeScript này thử vài trăm batch ngẫu nhiên **có thể tái lập**. PRNG đơn giản chỉ phục vụ test, không dùng cho bảo mật.

```ts
import assert from "node:assert/strict";

let seed = 0x12345678;
function nextUint32(): number {
  seed ^= seed << 13;
  seed ^= seed >>> 17;
  seed ^= seed << 5;
  return seed >>> 0;
}

for (let trial = 0; trial < 500; trial++) {
  const n = nextUint32() % 30;
  const readings: Reading[] = [];
  for (let i = 0; i < n; i++) {
    const selector = nextUint32() % 8;
    const value = selector === 0
      ? -0
      : (nextUint32() % 100_000) / 1000;
    readings.push({
      sensorId: "s-" + i,
      value,
      quality: nextUint32() % 2 === 0 ? "ok" : "warn"
    });
  }

  const input: MeasurementBatch = {
    batchId: "batch-" + trial,
    capturedAtMs: nextUint32() * 1000,
    readings,
    labels: trial % 2 === 0
      ? ["beta", "alpha", "alpha"]
      : [],
    ...(trial % 3 === 0 ? { note: "note" + trial } : {})
  };

  const wire = encodeBatch(input);
  const decoded = decodeBatch(wire);

  assert.deepStrictEqual(decoded, normalizeBatch(input));
  assert.deepStrictEqual(encodeBatch(decoded), wire);
}
```

**Giới hạn:** 500 ca sinh ở đây chưa bao phủ toàn miền; phân bố giá trị chủ yếu dương, không thử Unicode hay số quá lớn. Một thư viện property-based thực tế có thể giúp sinh biên tốt hơn, **shrink** input gây lỗi để tạo ví dụ tối thiểu, và ghi seed cho CI. Dù dùng thư viện nào, cần giữ oracle chính xác — không sinh input sai rồi vô tình kỳ vọng round-trip thành công.

### 20.2. Metamorphic testing

Khi khó biết output chính xác cho mọi input, có thể kiểm tra phép biến đổi **được hợp đồng cho là không đổi nghĩa**:

- Hoán vị `labels` → giá trị decode chuẩn hóa không đổi.
- Thêm một label đã có → giá trị canonical không đổi.
- Thay `-0` bằng `+0` trong reading → canonical output không đổi.
- Hoán vị `readings` → output **phải thay đổi**, vì danh sách có thứ tự.
- Đổi `schemaVersion` thành không hỗ trợ → decoder phải từ chối.
- Cắt bớt wire JSON còn chưa đóng → decoder phải từ chối thay vì xuất batch thiếu.

**Metamorphic test không thay cho golden vectors.** Nó chủ yếu xác nhận những quan hệ được đặc tả giữa các input và output, hữu ích để bắt lỗi logic mà ví dụ cố định không nhìn thấy.

## 21. Fuzzing, lỗi định dạng và giới hạn tài nguyên

Round-trip với dữ liệu hợp lệ chỉ kiểm tra **một nửa** trách nhiệm của decoder. Parser nhận dữ liệu bên ngoài phải chịu được input vô nghĩa hoặc độc hại theo chính sách.

Một chiến lược:

1. Sinh các byte ngẫu nhiên trong một ngân sách kích thước cố định.
2. Gọi decoder bên trong vùng thử có timeout/resource budget phù hợp.
3. Kết quả phải **hoặc** là object đã validate đầy đủ, **hoặc** là lỗi được xử lý; không có trạng thái nửa hợp lệ.
4. Nếu decode thành công, encode lại và xác nhận luật canonical.
5. Kiểm tra parser không cấp phát vô hạn hoặc vượt hạn mức từ một length/field giả.

### Những trường hợp nên fuzz có chủ đích

| Loại input | Lỗi muốn phát hiện |
|---|---|
| UTF-8 sai hoặc truncated | Decoder thay ký tự lỗi nhưng ứng dụng tưởng dữ liệu hợp lệ |
| JSON sâu, array rất dài | Quá CPU/RAM hoặc độ sâu xử lý |
| Field sai kiểu, field thừa | Parse lỏng lẻo và dữ liệu đi vào domain sai |
| Duplicate JSON keys | Các parser khác nhau chọn giá trị khác nhau |
| Giá trị `1e999` trong JSON | `JSON.parse` có thể tạo Infinity và phải bị validate |
| Length trong binary âm/quá lớn | Overflow, over-allocation, out-of-bounds |
| Payload bị cắt | Đọc dữ liệu chưa đủ như bản ghi hoàn chỉnh |
| Enum không hỗ trợ | Silently map sang default nguy hiểm |
| Mã phiên bản không hỗ trợ | Decode sai layout |
| Chuỗi bất thường | Lỗi normalization, encoding hoặc giới hạn byte |

Trong ví dụ TypeScript, giới hạn `MAX_WIRE_BYTES` giảm rủi ro input quá lớn và validator chỉ duyệt một schema nông đã biết. Nó **không phải một hệ thống chống DoS hoàn chỉnh**: nếu xử lý nhiều request đồng thời, cần giới hạn concurrency, thời gian, byte tổng, tốc độ nhận dữ liệu và bộ nhớ đang giữ. Binary frame có header length cần kiểm tra giới hạn **trước khi cấp phát payload**.

**Duplicate key JSON:** `JSON.parse` thường trả object theo kết quả parser đã xử lý các key trùng; validator của bài không còn nhìn thấy văn bản gốc để phát hiện chúng. Nếu giao thức đòi từ chối key trùng vì lý do chữ ký hoặc bảo mật, hãy dùng parser/validation ở mức token đáp ứng yêu cầu đó.

## 22. Ownership: dữ liệu khôi phục không nhất thiết là snapshot bất biến

Serialization thường tạo **bản sao giá trị**, nhưng không được suy ra mọi cách decode đều tạo dữ liệu độc lập.

| Cách biểu diễn | Trường hợp cần lưu ý |
|---|---|
| `JSON.parse` | Tạo object/array mới, nhưng vẫn mutable trừ khi ứng dụng quản lý quyền ghi |
| `Uint8Array.subarray` | View cùng backing buffer, **không copy** |
| `DataView` | Có thể dùng backing ArrayBuffer của input |
| `ByteBuffer.slice()` trong Java | View có cursor riêng nhưng chia sẻ bytes |
| Binary decoder trả view zero-copy | Producer không được tái sử dụng vùng nhớ khi consumer còn giữ |
| Pool buffer | Một view cũ có thể trỏ tới byte đã cấp cho request mới |

Ví dụ:

```ts
const backing = Uint8Array.from([10, 20, 30, 40]);
const view = backing.subarray(1, 3);
backing[1] = 99;
console.log(view[0]); // 99: không phải snapshot.

const independent = backing.slice(1, 3);
backing[1] = 77;
console.log(independent[0]); // 99: có bản sao.
```

Nếu một binary decoder trả `DataView` trực tiếp trên frame đến từ socket/pool, test round-trip nên bao gồm **consumer giữ view sau khi producer ghi batch tiếp theo** để bắt lỗi lifetime. Nếu dùng copy, đo chi phí copy; nếu zero-copy, phải có **lease/ownership, version và thời điểm release rõ**.

Trong ECS, serialize component theo index vật lý có thể tạo snapshot **không ổn định** khi archetype/chunk được compact. Để round-trip giữ quan hệ giữa entity và component, nên dùng định danh miền/persistent ID cùng schema, không coi dense index như danh tính bất biến xuyên lần lưu/tải.

## 23. Kiểm thử hiệu năng mà không hy sinh tính đúng

Mục tiêu của serialization không chỉ là thời gian `JSON.stringify`; cần đo **đường tác vụ thực**:

\[
T_{\mathrm{total}}=
T_{\mathrm{validate}}+
T_{\mathrm{normalize}}+
T_{\mathrm{encode}}+
T_{\mathrm{transfer/store}}+
T_{\mathrm{decode}}+
T_{\mathrm{restore}}.
\]

Không nên so một đường encode không validate với một đường codec đầy đủ kiểm tra kích thước rồi kết luận cái đầu “tốt hơn”. Hai đường phải cho cùng tính đúng và phạm vi trách nhiệm, hoặc nêu rõ điều gì bị lược.

| Trục đo | Những biến thể nên thử |
|---|---|
| Kích thước batch | 0, 10, 1.000, 10.000 readings |
| Nội dung | Ít/nhiều nhãn, note vắng/có, ID Unicode |
| Định dạng | JSON, binary, schema-driven format phù hợp |
| Chuẩn hóa | Bỏ trùng/sort nhãn, số thực, timestamp |
| Bộ nhớ | Copy payload, view zero-copy, buffer pool |
| Lỗi | Truncated/invalid input, payload quá lớn |
| Concurrency | Một worker, nhiều batch đồng thời, backpressure |
| Hiệu năng | Throughput, p50/p95/p99, allocation, GC, peak memory |
| Tính đúng | Golden vectors, semantic equivalence, schema/version |

### Một benchmark scaffold nhỏ bằng Node.js

Đây chỉ là khung đo **với cùng input hợp lệ**, không có số liệu đo sẵn:

```ts
import { performance } from "node:perf_hooks";
import assert from "node:assert/strict";

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function timeRoundTrips(
  batch: MeasurementBatch,
  repetitions = 100
) {
  if (!Number.isSafeInteger(repetitions) || repetitions <= 0) {
    throw new Error("repetitions must be a positive integer");
  }
  const expected = normalizeBatch(batch);
  const durations: number[] = [];
  let totalEncodedBytes = 0;

  // Warm-up, không dùng kết quả làm số đo chính.
  for (let i = 0; i < 20; i++) {
    decodeBatch(encodeBatch(batch));
  }

  for (let i = 0; i < repetitions; i++) {
    const begin = performance.now();
    const wire = encodeBatch(batch);
    const restored = decodeBatch(wire);
    durations.push(performance.now() - begin);
    totalEncodedBytes += wire.byteLength;
    assert.deepStrictEqual(restored, expected);
  }
  return {
    medianMs: median(durations),
    totalEncodedBytes
  };
}
```

Khung này đo thời gian encode + decode + kiểm tra trong cùng vòng (kiểm tra nằm sau thời điểm đo, nhưng có thể ảnh hưởng GC/JIT giữa các lần). Để đưa ra kết luận đáng tin, cần chạy nhiều đợt độc lập, cân nhắc warm-up, GC, CPU throttling và sử dụng công cụ benchmark phù hợp. Với so sánh format/implementation, nên **đảo thứ tự thử, kiểm tra output bằng oracle độc lập và báo cả chi phí bộ nhớ**.

**Quy tắc DOD:** không thay object miền dễ hiểu bằng một buffer SoA/binary tối ưu chỉ để tiết kiệm vài lần encode trên đường lạnh. Nếu serialization thật sự là hot path, giữ codec/adapter tại ranh giới, tối ưu layout và batching nơi có số đo, rồi tiếp tục chạy toàn bộ bộ test tương đương.

## 24. Những sai lầm thường gặp

**“`JSON.parse(JSON.stringify(x)) === x` phải đúng.”** Sai với object vì tham chiếu khác; yêu cầu đúng là tương đương theo hợp đồng.

**“Round-trip pass chứng minh wire format chuẩn.”** Chưa đủ. Encoder và decoder có thể cùng mắc một lỗi; phải có golden bytes và test với implementation độc lập.

**“Hai JSON khác whitespace là không tương đương.”** Không đúng nếu hợp đồng xét giá trị chứ không xét byte.

**“Hai array có cùng các phần tử luôn tương đương.”** Sai nếu thứ tự array có ý nghĩa nghiệp vụ.

**“Có thể sort mọi field để test deep equality dễ hơn.”** Không. Điều đó có thể che lỗi thay đổi thứ tự quan trọng.

**“JSON giữ nguyên NaN/Infinity và Date.”** Không mặc định. Phải validate hoặc dùng wire representation riêng.

**“TypeScript type bảo đảm dữ liệu nhận từ JSON hợp lệ.”** Không. Cần parse `unknown` và runtime validation.

**“Mọi `number` nguyên đều chính xác.”** Sai ngoài miền safe integer; cross-language `int64` cần chú ý.

**“Âm zero bằng dương zero trong mọi bài toán.”** Không. `===` và `Object.is` khác nhau; hợp đồng phải chọn.

**“Một default luôn giúp tiến hóa schema.”** Không. Default đoán sai có thể đổi ý nghĩa tiền tệ, đơn vị hoặc trạng thái.

**“Unknown field có thể bỏ mà không cần nêu trong contract.”** Không. Re-encode có thể làm mất extension; chính sách forward compatibility phải tường minh.

**“Encode/decode làm sống lại cùng entity ID trong ECS.”** Không tự động. Runtime handle/offset có vòng đời riêng; cần persistent ID và mapping.

**“Zero-copy nghĩa là dữ liệu sau decode bất biến.”** Không. View cùng backing memory còn có thể thay đổi; cần ownership/lifetime.

**“Test thành công thì khỏi test input lỗi.”** Không. Decoder cần chịu được malformed/truncated data, version sai, giới hạn bytes và dữ liệu nguy hiểm.

**“Epsilon lớn sẽ làm mọi số thực tương đương.”** Đó có thể là cách giấu mất mát dữ liệu; dung sai phải do mục tiêu nghiệp vụ xác định.

**“Serialization nhanh nhất là bỏ validation.”** Không thể coi hai phương án khác hợp đồng an toàn là benchmark công bằng.

## 25. Bài tập và tình huống áp dụng

### Tình huống A — Nhãn không có thứ tự

Một dịch vụ gửi `labels = ["priority","verified"]`, dịch vụ khác khôi phục `["verified","priority"]`. Test deep equality báo lỗi. Có phải decoder sai?

> **Gợi ý:** Nếu labels là set theo hợp đồng, hai giá trị tương đương; chuẩn hóa về một thứ tự và loại trùng ở ranh giới. Nếu labels là danh sách ưu tiên có thứ tự, đảo phần tử là lỗi.

### Tình huống B — NaN thành null

Hệ thống nhận một số đo `NaN`, stringify JSON rồi parse lại thành `null`. Test round-trip không đúng. Cách sửa?

> **Gợi ý:** Chọn policy: từ chối NaN từ đầu như codec mẫu, hoặc biểu diễn thiếu số đo bằng một trạng thái/tag rõ ràng. Đừng coi null tự động là NaN trong mọi field.

### Tình huống C — Dịch vụ Java gửi số nguyên 64-bit

Một ID `long` lớn được gửi JSON và nhận bằng TypeScript `number`. Các ID gần nhau trở nên trùng. Làm sao giữ round-trip đúng?

> **Gợi ý:** Dùng chuỗi decimal với parser/validator và `bigint` khi cần, hoặc schema nhị phân hỗ trợ int64; kiểm thử golden vector tại miền biên, không chỉ tự encode/decode bằng cùng một library.

### Tình huống D — Byte order không tương thích

Encoder và decoder nội bộ cùng dùng little-endian, trong khi protocol bắt buộc big-endian. Tất cả round-trip nội bộ vẫn pass. Cần thêm test gì?

> **Gợi ý:** So sánh với golden bytes tính độc lập, ví dụ `0x0102` phải ghi `01 02` trên wire big-endian, và decode bytes từ một implementation khác.

### Tình huống E — Thay đổi schema V1 → V2

V2 thêm `currency`, nhưng dữ liệu V1 không biết đơn vị tiền. Nhóm định tự gán `"USD"` cho mọi dữ liệu cũ để test pass. Có hợp lý không?

> **Gợi ý:** Chỉ gán default nếu có căn cứ trong contract V1. Nếu không thể xác định, cần bổ sung ngữ cảnh, đánh dấu chưa biết hoặc từ chối migration; round-trip không biện minh việc bịa dữ liệu.

### Tình huống F — Thứ tự bản ghi bị thay đổi

Serializer tự sort `readings` theo `sensorId` để có JSON đẹp hơn, nhưng downstream dựa vào thứ tự thu thập. Test so tập hợp vẫn pass. Sửa test thế nào?

> **Gợi ý:** `readings` là ordered list, phải so thứ tự chính xác. Không chuẩn hóa loại bỏ thứ tự khi contract cần giữ thứ tự.

### Tình huống G — Zero-copy view bị ghi đè

Binary decoder trả một `Uint8Array.subarray` của vùng mạng. Producer dùng lại buffer ngay, còn consumer xử lý bất đồng bộ. Dữ liệu restored đổi bất ngờ. Vì sao?

> **Gợi ý:** `subarray` chia sẻ backing buffer. Copy snapshot hoặc chuyển quyền sở hữu/lease cho consumer đến khi hoàn thành; kiểm thử vòng đời view, không chỉ giá trị ngay sau decode.

### Tình huống H — ECS save/load

File save chứa `entityIndex=12, generation=3`. Sau khi load vào world mới, slot 12 generation 3 thuộc entity khác. Round-trip của hai số vẫn chính xác. Sai ở đâu?

> **Gợi ý:** Hai số được bảo toàn về cấu trúc nhưng **không bảo toàn identity logic**. Serialize persistent ID rồi khôi phục mapping sang handle runtime mới; test các quan hệ component/entity sau load.

### Tình huống I — Chữ ký nội dung và Unicode

Hai chuỗi hiển thị giống nhau nhưng một bên dùng Unicode NFC, một bên dùng dạng tổ hợp. Chữ ký/hash byte khác nhau. Làm thế nào?

> **Gợi ý:** Định nghĩa canonicalization Unicode, encoding UTF-8 và thứ tự field **trước khi ký**; không tự thay đổi dữ liệu bí mật hoặc ID nếu schema không cho phép. Nếu cần chuẩn chính thức, dùng một chuẩn canonical serialization đã được quy định.

### Tình huống J — Parser nhận input độc hại

Một frame có length rất lớn làm service cấp phát hàng GiB dù gói tin chưa nhận đủ. Round-trip với input hợp lệ luôn pass. Test nào thiếu?

> **Gợi ý:** Fuzz/malformed tests, giới hạn length trước allocation, bộ nhớ và concurrency budget, partial-frame behavior, timeout và policy từ chối an toàn.

## 26. Checklist kiểm chứng round-trip theo DOP

1. **Định nghĩa miền hợp lệ** của dữ liệu, loại trừ rõ những giá trị format không hỗ trợ.
2. **Chọn mức tương đương:** byte, cấu trúc, ngữ nghĩa hay danh tính đồ thị.
3. **Viết bất biến:** `decode(encode(x)) ≈ normalize(x)` hoặc projection được cho phép.
4. **Phân biệt test hai hướng:** value → wire → value và wire → value → canonical wire.
5. **Định nghĩa schema/version rõ:** field bắt buộc, optional, default, enum và extension.
6. **Quy định thứ tự:** list, set, map và thứ tự field trong canonical format.
7. **Quy định số:** safe integer, float32/64, NaN/Infinity, `-0`, decimal và dung sai.
8. **Quy định thời gian:** timezone, đơn vị epoch, precision và field thời gian lịch.
9. **Quy định chuỗi:** UTF-8, Unicode normalization, giới hạn ký tự/bytes và ID case-sensitive.
10. **Kiểm tra tại ranh giới:** parse `unknown`, validate runtime và giới hạn tài nguyên.
11. **Không mất dữ liệu âm thầm:** mọi field bị bỏ phải là projection hoặc migration có lý do.
12. **Giữ danh tính đúng loại:** value DTO khác graph references, ECS handle hay persistent ID.
13. **Tạo golden vectors độc lập:** test endian, layout, bytes và format version.
14. **Test round-trip hàng loạt:** nhiều kích thước, giá trị biên và dữ liệu đã chuẩn hóa.
15. **Test metamorphic:** phép biến đổi không đổi nghĩa và phép biến đổi phải làm đổi nghĩa.
16. **Test negative/fuzz:** malformed, truncated, oversize, version sai, duplicate fields.
17. **Test compatibility:** ma trận encoder/decoder các phiên bản được hỗ trợ.
18. **Test lifetime:** buffer view, snapshot, pool reuse và dữ liệu bất đồng bộ.
19. **Test security:** không serialize field bí mật, không chấp nhận dữ liệu không hợp lệ.
20. **Ghi nhận và phân loại lỗi:** có cách xử lý rõ, không nuốt exception thành giá trị giả.
21. **Benchmark cùng hợp đồng:** tính cả normalize, validate, copy, encode, decode, I/O.
22. **Chọn cách đơn giản nhất đáp ứng nhu cầu:** không áp dụng binary/canonicalization phức tạp nếu một DTO rõ và JSON đủ tốt.

## Kết luận

**Kiểm chứng tính tương đương sau một vòng mã hóa và giải mã** không chỉ là gọi `decode(encode(x))` rồi so sánh hai biến. Nó đòi một **hợp đồng về thông tin nào phải giữ**, một quan hệ tương đương phù hợp và một chiến lược kiểm thử độc lập. Byte equality, structural equality, semantic equality và identity không thay thế nhau; lựa chọn sai có thể khiến test báo lỗi giả hoặc — nguy hiểm hơn — bỏ sót mất mát dữ liệu thật.

Trong DOP, hãy tách codec khỏi mô hình nghiệp vụ, validate `unknown` ở ranh giới, chuẩn hóa có chủ đích và diễn đạt bất biến bằng luật kiểm thử. Trong DOD, khi dữ liệu được bố trí theo SoA, ECS chunk hoặc binary batch, phải bảo toàn cả kiểu, thứ tự, precision, offset, lifetime và định danh qua lưu/tải; ưu thế locality hay zero-copy không có ý nghĩa nếu dữ liệu không còn đúng. **Một round-trip đáng tin không chỉ khôi phục giá trị “trông giống” ban đầu: nó chứng minh những thông tin quan trọng được bảo toàn, những mất mát được cho phép đã được công khai và mọi input sai hợp đồng bị xử lý an toàn.**
