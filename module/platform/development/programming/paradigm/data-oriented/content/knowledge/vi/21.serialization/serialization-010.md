# Tách định dạng lưu trữ lâu dài khỏi chi tiết bố trí nội bộ

Một chương trình mô phỏng có thể lưu vị trí, vận tốc và máu của thực thể trong các mảng liên tiếp để xử lý nhanh. Sau một lần tối ưu, lập trình viên chuyển từ **mảng bản ghi (Array of Structures — AoS)** sang **các cột riêng (Structure of Arrays — SoA)**, rồi sang chunk của **Entity–Component–System (ECS)**. Nếu tệp lưu trạng thái được viết bằng cách chép trực tiếp những byte đang nằm trong RAM, mỗi lần đổi layout hoặc compiler có thể trở thành một lần phá vỡ khả năng đọc dữ liệu đã lưu.

Giải pháp không phải cấm thay đổi cấu trúc trong bộ nhớ. Giải pháp là tạo **ranh giới rõ ràng giữa hợp đồng dữ liệu bền vững và bố trí phục vụ xử lý hiện tại**. Dạng lưu trữ nên mô tả *ý nghĩa của trạng thái*: một thực thể có ID ổn định, vị trí tính theo mét, vận tốc tính theo mét/giây và một lượng máu hợp lệ. Dạng nội bộ có thể thay đổi tùy cache, SIMD, batching, quyền sở hữu, ECS hay công nghệ triển khai.

Bài thuộc chương **Tuần tự hóa**, module **DATA_ORIENTED_PROGRAMMING**. Phương pháp trong module là bắt đầu từ hợp đồng dữ liệu và phép biến đổi, giảm trạng thái biến đổi khó kiểm soát, đồng thời chọn bố trí bộ nhớ/locality/processing phù hợp. Ở đây, mục tiêu là **cho phép tối ưu nội bộ mà không phá hủy dữ liệu lưu dài hạn**, và cho phép phát triển schema lưu trữ mà không buộc toàn bộ thuật toán phải đổi theo.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **wire/storage schema**, **mô hình miền (domain model)** và **runtime memory layout**.
2. Nêu vì sao không nên ghi nguyên object graph, con trỏ, chỉ mục hàng hay cấu trúc chunk ECS vào tệp lưu lâu dài.
3. Thiết kế schema có **ID ổn định, đơn vị, kiểu số, quy tắc thiếu/null, ràng buộc và phiên bản**.
4. Viết bộ chuyển đổi **decode → validate → domain/runtime** và **runtime → projection → encode**.
5. Chuyển đổi giữa **AoS, SoA và ECS** mà không thay đổi ý nghĩa dữ liệu đã được lưu.
6. Giải thích **schema evolution**, khả năng đọc bản cũ, migration, version negotiation và giới hạn của fallback.
7. Nhận diện vấn đề endianness, alignment, precision, timestamp, checksum, atomicity, snapshot và event log.
8. Kiểm tra round-trip, golden fixtures, tương thích phiên bản, thứ tự, ID, số liệu và dữ liệu hỏng.
9. Đo chi phí chuyển representation, số byte được sao chép và mức sử dụng đỉnh trước khi chọn giải pháp tuần tự hóa.

## 2. Ba mô hình dữ liệu không nên nhập làm một

| Tầng | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Định dạng lưu trữ / trao đổi (wire format)** | Sau nhiều năm, phần mềm khác phải hiểu dữ liệu này như thế nào? | `schemaVersion`, `entityId`, `positionMeters`, `healthPoints`. |
| **Mô hình miền (domain model)** | Dữ liệu hợp lệ và quy tắc nghiệp vụ có ý nghĩa gì? | Entity có ID không rỗng; vị trí hữu hạn; health trong miền hợp lệ. |
| **Bố trí nội bộ (runtime layout)** | CPU và hệ thống cần đặt dữ liệu ở đâu để xử lý hiện tại? | `Float64Array`, sparse set, archetype chunk, hash map, mảng object. |

Ba tầng có thể dùng chung một số kiểu trong chương trình nhỏ, nhưng **không nên ràng buộc chúng bằng giả định rằng tên trường, thứ tự hàng hoặc byte trong RAM mãi mãi không thay đổi**.

~~~mermaid
flowchart LR
    A["File / mạng: schema có phiên bản"] --> B["Decode và validate"]
    B --> C["Giá trị miền có hợp đồng"]
    C --> D["Adapter tới layout runtime"]
    D --> E["AoS, SoA hoặc ECS"]
    E --> F["Projection theo ý nghĩa dữ liệu"]
    F --> G["Encode schema ổn định"]
    G --> H["Lưu bền vững / truyền đi"]
~~~

**Ranh giới quan trọng:** chương trình không đọc một hàng bằng cách biết “`positionX` đang nằm ở offset byte 24 trong chunk thứ ba” từ tệp save. Thay vào đó, adapter đọc những trường có nghĩa, kiểm tra và đưa chúng vào layout phù hợp với phiên bản phần mềm hiện tại.

## 3. Một thiết kế dễ vỡ: lưu thẳng bố trí trong RAM

Tưởng tượng phiên bản đầu dùng:

~~~text
row 0 = {id: A, x: 1, y: 2, vx: 0.5, vy: 0}
row 1 = {id: B, x: 8, y: 1, vx: 0,   vy: 1}
~~~

Phiên bản sau dùng SoA:

~~~text
entityIds = [A, B]
x         = [1, 8]
y         = [2, 1]
vx        = [0.5, 0]
vy        = [0, 1]
~~~

Một hệ ECS có thể tiếp tục chuyển A và B sang các archetype khác nhau khi thêm/bớt `Velocity` hoặc `Collider`. **Dữ liệu miền có thể giữ nguyên, nhưng vị trí và tổ chức trong RAM thay đổi hoàn toàn.**

Nếu ghi file theo layout vật lý hiện hành:

- File có thể phụ thuộc thứ tự trường, padding, căn chỉnh và kích thước con trỏ.
- Một giá trị `rowIndex=1` có thể trỏ sang entity khác sau sort, compact hoặc swap-remove.
- Trong ECS, entity handle nội bộ có thể hết hạn khi slot tái sử dụng.
- Một thay đổi về kiểu `float32`/`float64` làm đổi số byte và độ chính xác.
- Một runtime mới không biết cách khôi phục các con trỏ object/allocator cũ.
- Chia sẻ file giữa kiến trúc CPU hay ngôn ngữ khác trở nên khó hoặc không an toàn.

**Không đồng nghĩa mọi binary dump đều sai.** Memory-mapped arrays hoặc raw snapshots có thể được dùng khi định dạng được **đặc tả như một giao thức độc lập**, gồm version, byte order, alignment, encoding, lifetime và kiểm tra. Điều cần tránh là **coi layout tình cờ của chương trình hiện tại là hợp đồng lưu trữ mặc định**.

## 4. Sơ đồ ranh giới đề xuất

~~~mermaid
flowchart TD
    A["Đầu vào không tin cậy: JSON / binary / database"] --> B["Kiểm tra kích thước + schema version"]
    B --> C["Parse, kiểm tra kiểu, đơn vị, ID"]
    C --> D["Domain snapshot / command"]
    D --> E["Tạo runtime layout"]
    E --> F["Vòng lặp nóng: SoA / ECS / SIMD"]
    F --> G["Chụp snapshot nhất quán"]
    G --> H["Tạo durable projection"]
    H --> I["Encode + integrity metadata"]
    I --> J["Atomic publish / durable storage"]
~~~

Tầng `runtime layout` có quyền tối ưu:

- Chuyển `List<Agent>` thành các cột số.
- Sắp xếp hàng theo vùng không gian hoặc khả năng xử lý.
- Dùng `float32` cho phần tính toán có dung sai được công bố.
- Dùng entity handle với generation.
- Chia dữ liệu theo chunk và worker.

Tầng `durable projection` lại phải có tính ổn định về **ý nghĩa**: entity nào, ID nào, trường gì, đơn vị gì, phiên bản nào và quy tắc khôi phục nào.

## 5. Thiết kế schema bền vững theo ý nghĩa

Ví dụ một snapshot mô phỏng phiên bản 1:

~~~json
{
  "schemaVersion": 1,
  "distanceUnit": "m",
  "velocityUnit": "m/s",
  "entities": [
    {
      "id": "actor-2",
      "position": { "x": 1.5, "y": 0 },
      "velocity": { "vx": 0.5, "vy": 0 },
      "health": 100
    },
    {
      "id": "actor-1",
      "position": { "x": 8, "y": 4 },
      "velocity": { "vx": 0, "vy": -1 },
      "health": 75
    }
  ]
}
~~~

Hợp đồng này cố ý **không ghi**:

- Row index, pointer, offset, capacity hay địa chỉ bộ nhớ.
- Tên class Java/TypeScript nội bộ.
- Thứ tự archetype/chunk hay ID slot hiện tại của ECS.
- Cache nội bộ, lookup index và các view phụ có thể dựng lại.
- Flag của trình biên dịch, layout struct hoặc kích thước cache line.

Schema chứa các **giá trị cần thiết để tái tạo trạng thái có nghĩa**, không phải mọi cấu trúc giúp phiên bản hiện tại xử lý nhanh.

### 5.1. Định danh ổn định

`id` là **danh tính logic**, ví dụ `"actor-2"`. Không suy rằng entity ở hàng thứ hai sẽ tiếp tục nằm tại hàng thứ hai sau một lần sắp xếp hoặc chuyển chunk.

Nếu hệ cần persistent ID qua các phiên, phải định nghĩa:

- Phạm vi duy nhất của ID: toàn world, tenant hay toàn hệ thống.
- Quy tắc tái sử dụng hoặc không tái sử dụng.
- Định dạng: string/UUID/unsigned integer có miền an toàn.
- Cách tham chiếu đến entity bị xóa hoặc chưa được tải.
- Quan hệ giữa persistent ID và runtime handle được cấp khi load.

### 5.2. Đơn vị là một phần của hợp đồng

Tọa độ `x=8` không có nghĩa đầy đủ nếu không biết là **mét, centimet, pixel hay một đơn vị thế giới tự định nghĩa**. Vận tốc `vx=3` cũng cần xác định đơn vị thời gian.

Một lần đổi hệ đơn vị nếu không được version/migrate có thể làm **tệp vẫn parse được nhưng trạng thái mô phỏng sai nghiêm trọng**.

### 5.3. Kiểu và miền giá trị

Với ví dụ này:

- `position.x/y` và `velocity.vx/vy` là các số thực hữu hạn.
- `health` là số nguyên 0–65535.
- `id` là chuỗi không rỗng, có quy tắc ký tự/độ dài và không trùng trong một snapshot.
- Mọi entity trong V1 có đủ position và velocity theo hợp đồng.
- `schemaVersion` phải khớp phiên bản mà decoder hỗ trợ.

**Không biến “tệp JSON hợp cú pháp” thành “dữ liệu miền hợp lệ”.** Việc parse mới hoàn thành bước nhận biểu diễn cú pháp; validation tiếp tục kiểm tra ý nghĩa.

## 6. Dữ liệu vắng mặt, `null`, mặc định và dữ liệu không biết

Một cạm bẫy của thiết kế schema dài hạn là trộn nhiều trạng thái khác nhau thành một:

| Trạng thái | Có thể có ý nghĩa | Điều không nên tự làm |
| --- | --- | --- |
| Trường bị thiếu | File cũ chưa có trường, hoặc schema cho phép bỏ qua. | Mặc định xem là số 0. |
| `null` | Giá trị “chưa biết”, “không áp dụng” hoặc “đã xóa”, tùy hợp đồng. | Mặc định đồng nhất với missing. |
| Giá trị bằng `0` | Có thật, số đo 0 hoặc mã trạng thái 0. | Dùng làm sentinel nếu 0 vốn hợp lệ. |
| Chuỗi rỗng | Người dùng xóa tên hoặc có dữ liệu lỗi. | Đoán nó cùng nghĩa với missing. |
| Enum không nhận diện | Writer mới hơn, dữ liệu lỗi hoặc plugin khác. | Tự diễn giải thành lựa chọn mặc định không có căn cứ. |

Ví dụ phiên bản mới thêm `displayName` có thể chọn:

~~~json
{ "displayName": null }
~~~

với nghĩa **“không có tên hiển thị đã được ghi nhận”**. Khi migrate tệp cũ, đặt `null` là một quy tắc có thể giải thích. Tự đặt `"Unknown"` như thể đó là tên thật của entity có thể gây lỗi khi lưu lại hoặc đồng bộ với nguồn có thẩm quyền.

**Default chỉ được dùng khi được xác định trong schema hoặc chính sách migration**, không phải để làm im lặng lỗi validation.

## 7. Từ schema V1 đến SoA: mã TypeScript đầy đủ

Ví dụ dưới đây dùng TypeScript hiện đại. Có thể ghép các đoạn `typescript` trong mục 7–10 vào một file `serialization-demo.ts` theo thứ tự. Đây là bộ chuyển đổi minh họa có **validation ở ranh giới**; không phải parser JSON phòng vệ hoàn chỉnh cho mọi dữ liệu thù địch, vì còn cần giới hạn byte/depth/time ở lớp I/O.

### 7.1. Hợp đồng dữ liệu và layout nội bộ

~~~typescript
type Vec2 = Readonly<{ x: number; y: number }>;
type Velocity2 = Readonly<{ vx: number; vy: number }>;

type WireEntityV1 = Readonly<{
  id: string;
  position: Vec2;
  velocity: Velocity2;
  health: number;
}>;

type WireSnapshotV1 = Readonly<{
  schemaVersion: 1;
  distanceUnit: "m";
  velocityUnit: "m/s";
  entities: readonly WireEntityV1[];
}>;

// Layout runtime: các cột được đánh chỉ mục đồng bộ.
type WorldColumns = Readonly<{
  ids: readonly string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  health: Uint16Array;
}>;

const MAX_ENTITIES = 100_000; // Giới hạn minh họa cho một snapshot.
const ID_PATTERN = /^[A-Za-z0-9_-]{1,64}$/;
~~~

**Vì sao `Float64Array`?** JavaScript `number` dùng binary64, và ví dụ ưu tiên tính tương đương ở mức số cho phép với JSON. Nếu chuyển sang `Float32Array`, một số giá trị sẽ bị làm tròn; khi đó cần hợp đồng sai số riêng.

**Vì sao `health` là `Uint16Array`?** Miền hợp lệ V1 là số nguyên trong 0–65535. Decoder phải kiểm tra miền **trước khi ghi vào typed array**, vì chuyển sang kiểu số nguyên hẹp có thể làm mất thông tin hoặc wrap giá trị.

### 7.2. Các hàm kiểm tra kiểu từ đầu vào không tin cậy

~~~typescript
function asRecord(
  value: unknown,
  path: string
): Record<string, unknown> {
  if (typeof value !== "object" ||
      value === null ||
      Array.isArray(value)) {
    throw new Error(path + " phải là object");
  }
  return value as Record<string, unknown>;
}

function asFinite(
  value: unknown,
  path: string
): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(path + " phải là số hữu hạn");
  }
  // Chuẩn hóa dấu âm của zero theo hợp đồng V1.
  return Object.is(value, -0) ? 0 : value;
}

function asHealth(value: unknown): number {
  if (typeof value !== "number" ||
      !Number.isInteger(value) ||
      value < 0 || value > 65535) {
    throw new Error("health phải là số nguyên 0..65535");
  }
  return value;
}

function asId(value: unknown): string {
  if (typeof value !== "string" || !ID_PATTERN.test(value)) {
    throw new Error("entity ID không đúng định dạng V1");
  }
  return value;
}
~~~

Ví dụ dùng các key cố định và không trộn dữ liệu JSON vào prototype hay object cấu hình bằng `Object.assign`. Dù vậy, một hệ thống thực cần thêm **quota về byte đầu vào, số phần tử, chiều sâu lồng nhau và thời gian parse** trước khi cấp phát lớn.

### 7.3. Decoder: parse, xác thực và chuyển sang cột

~~~typescript
function decodeV1(jsonText: string): WorldColumns {
  // Giới hạn kích thước byte phải được thi hành ở lớp đọc input
  // trước khi nhận toàn bộ file/response vào string này.
  const raw: unknown = JSON.parse(jsonText);
  const root = asRecord(raw, "root");

  if (root.schemaVersion !== 1 ||
      root.distanceUnit !== "m" ||
      root.velocityUnit !== "m/s") {
    throw new Error("Schema/đơn vị không được hỗ trợ");
  }
  if (!Array.isArray(root.entities) ||
      root.entities.length > MAX_ENTITIES) {
    throw new Error("Danh sách entities không hợp lệ/quá lớn");
  }

  const count = root.entities.length;
  const ids: string[] = [];
  const x = new Float64Array(count);
  const y = new Float64Array(count);
  const vx = new Float64Array(count);
  const vy = new Float64Array(count);
  const health = new Uint16Array(count);
  const seen = new Set<string>();

  for (let i = 0; i < count; i++) {
    const row = asRecord(root.entities[i], "entities[" + i + "]");
    const id = asId(row.id);
    if (seen.has(id)) {
      throw new Error("Trùng entity ID: " + id);
    }
    seen.add(id);

    const p = asRecord(row.position, "position");
    const v = asRecord(row.velocity, "velocity");
    ids.push(id);
    x[i] = asFinite(p.x, "position.x");
    y[i] = asFinite(p.y, "position.y");
    vx[i] = asFinite(v.vx, "velocity.vx");
    vy[i] = asFinite(v.vy, "velocity.vy");
    health[i] = asHealth(row.health);
  }

  return { ids, x, y, vx, vy, health };
}
~~~

Ở đây `decodeV1` **chủ động bỏ qua thứ tự object properties của JSON** và đọc theo tên trường. Nó từ chối dữ liệu thiếu hoặc sai kiểu ở các trường bắt buộc. Những trường dư không được sử dụng; chính sách thực tế có thể chọn **từ chối unknown fields** thay vì bỏ qua, nhưng phải quyết định nhất quán theo hợp đồng tương thích.

Quy tắc `MAX_ENTITIES` giúp tránh cấp phát hàng trăm triệu hàng chỉ vì dữ liệu khai báo quá nhiều phần tử. **Nó chưa phải giới hạn byte đầy đủ**: 100.000 entity có thể đi kèm chuỗi cực dài hoặc JSON lồng sâu ở trường thừa; gateway/parser phải có giới hạn thêm.

### 7.4. Bất biến của các cột

~~~typescript
function validateWorld(world: WorldColumns): void {
  const n = world.ids.length;
  if (!Array.isArray(world.ids) || n > MAX_ENTITIES ||
      !(world.x instanceof Float64Array) ||
      !(world.y instanceof Float64Array) ||
      !(world.vx instanceof Float64Array) ||
      !(world.vy instanceof Float64Array) ||
      !(world.health instanceof Uint16Array) ||
      world.x.length !== n || world.y.length !== n ||
      world.vx.length !== n || world.vy.length !== n ||
      world.health.length !== n) {
    throw new Error("Layout các cột không hợp lệ");
  }

  const seen = new Set<string>();
  for (let i = 0; i < n; i++) {
    const id = asId(world.ids[i]);
    if (seen.has(id)) throw new Error("Trùng ID: " + id);
    seen.add(id);
    asFinite(world.x[i], "x");
    asFinite(world.y[i], "y");
    asFinite(world.vx[i], "vx");
    asFinite(world.vy[i], "vy");
    asHealth(world.health[i]);
  }
}
~~~

Một hệ thống ECS thật có thể còn cần quan hệ `entityId → (chunk,row)`, generation handle và các cột tùy chọn. **Những chi tiết đó không phải một phần bắt buộc của wire V1**, nhưng adapter nội bộ phải bảo vệ tính đồng bộ giữa các cột khi sort, swap-remove hoặc chuyển archetype.

## 8. Encoder: tái tạo ý nghĩa, không sao chép địa chỉ

Để lưu snapshot, ta duyệt những cột nội bộ, tạo **durable projection** theo trường có nghĩa và mã hóa. Ví dụ quy định đầu ra sắp theo ID để kết quả ổn định khi runtime đổi thứ tự hàng.

~~~typescript
function normalizedZero(value: number): number {
  return Object.is(value, -0) ? 0 : value;
}

function encodeV1(world: WorldColumns): string {
  validateWorld(world);

  const rows: WireEntityV1[] = world.ids.map((id, i) => ({
    id,
    position: {
      x: normalizedZero(world.x[i]),
      y: normalizedZero(world.y[i])
    },
    velocity: {
      vx: normalizedZero(world.vx[i]),
      vy: normalizedZero(world.vy[i])
    },
    health: world.health[i]
  }));

  // Chọn canonical order bằng so sánh chuỗi code unit,
  // không phụ thuộc vị trí physical row trong runtime.
  rows.sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

  const wire: WireSnapshotV1 = {
    schemaVersion: 1,
    distanceUnit: "m",
    velocityUnit: "m/s",
    entities: rows
  };
  return JSON.stringify(wire);
}
~~~

**Điều giữ ổn định:** ID và các trường có ý nghĩa. Đầu ra không thay đổi chỉ vì runtime sắp xếp thứ tự entity, chuyển chunk hoặc thay bảng ID → row.

**Điều cần ghi rõ:** ví dụ chuẩn hóa `-0` thành `0` vì miền ứng dụng không phân biệt hai dạng này. Nếu signed zero, `NaN`, payload của NaN hoặc từng bit floating-point là dữ liệu có ý nghĩa, JSON và phép chuẩn hóa này **không đáp ứng hợp đồng**; phải chọn định dạng/thuật toán mã hóa thích hợp.

### Vì sao không lưu `capacity`?

Nếu các typed arrays có capacity dự phòng, cấu trúc nội bộ có thể có `liveCount` khác `capacity`. File save chỉ nên lưu các entity **thật sự còn sống** theo snapshot. Dự phòng allocator, hàng trống và chỉ mục tạm có thể được dựng lại sau khi load.

Trong ví dụ, kích thước mảng **đúng bằng số entity**, nên không có capacity dư. Một implementation production có thể phải lọc các hàng live và xác minh không còn component mồ côi khi tạo projection.

## 9. Thử nghiệm round-trip và bất biến ID

Giả sử dùng dữ liệu sau:

~~~typescript
const initialV1 = JSON.stringify({
  schemaVersion: 1,
  distanceUnit: "m",
  velocityUnit: "m/s",
  entities: [
    {
      id: "actor-2",
      position: { x: 1.5, y: 0 },
      velocity: { vx: 0.5, vy: 0 },
      health: 100
    },
    {
      id: "actor-1",
      position: { x: 8, y: 4 },
      velocity: { vx: 0, vy: -1 },
      health: 75
    }
  ]
});

function assert(condition: boolean, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

const world = decodeV1(initialV1);
const canonical = encodeV1(world);
const roundTripped = decodeV1(canonical);

assert(encodeV1(roundTripped) === canonical,
       "Round-trip không ổn định");
assert(JSON.parse(canonical).entities[0].id === "actor-1",
       "Dạng lưu phải sắp theo ID");
~~~

Để kiểm tra **đổi layout không làm đổi file theo ý nghĩa**, có thể hoán vị **đồng bộ tất cả các cột**:

~~~typescript
const reversed: WorldColumns = {
  ids: [...world.ids].reverse(),
  x: world.x.slice().reverse(),
  y: world.y.slice().reverse(),
  vx: world.vx.slice().reverse(),
  vy: world.vy.slice().reverse(),
  health: world.health.slice().reverse()
};

assert(encodeV1(reversed) === canonical,
       "Vị trí physical row không được làm đổi schema");
~~~

Đây là **kiểm tra quan trọng hơn** việc chỉ đọc lại đúng số byte: thay đổi thứ tự lưu trữ nội bộ nhưng dữ liệu bền vững vẫn giữ nguyên ý nghĩa.

### Kiểm tra dữ liệu lỗi

~~~typescript
const badDuplicate = JSON.stringify({
  schemaVersion: 1,
  distanceUnit: "m",
  velocityUnit: "m/s",
  entities: [
    { id: "A", position: { x: 0, y: 0 },
      velocity: { vx: 0, vy: 0 }, health: 10 },
    { id: "A", position: { x: 1, y: 0 },
      velocity: { vx: 0, vy: 0 }, health: 10 }
  ]
});

let duplicateRejected = false;
try {
  decodeV1(badDuplicate);
} catch {
  duplicateRejected = true;
}
assert(duplicateRejected, "Phải từ chối ID trùng");

// Dữ liệu sai đơn vị phải bị từ chối, không đọc nhầm.
const wrongUnits = initialV1.replace(
  '"distanceUnit":"m"', '"distanceUnit":"cm"'
);
let unitsRejected = false;
try {
  decodeV1(wrongUnits);
} catch {
  unitsRejected = true;
}
assert(unitsRejected, "Phải từ chối đơn vị sai");
~~~

Với production, kiểm tra bằng các phép tạo dữ liệu có kiểm soát thích hợp hơn dựa hoàn toàn trên `String.replace`. Ở đây, replacement chỉ minh họa một fixture lỗi đã biết.

## 10. Những giới hạn đúng cần nói rõ về ví dụ

**1. TypeScript `readonly` không làm typed arrays bất biến.** Định nghĩa `Readonly<{x: Float64Array}>` ngăn thay tham chiếu trường `x` ở tầng kiểu, nhưng vẫn cho phép `world.x[0] = ...`. Nếu nhiều worker đọc cùng state, phải xác định quyền ghi, snapshot/version hoặc copy-on-write.

**2. Encoder là projection logic, chưa phải transaction.** Trong lúc encode, nếu worker khác thay hàng 1 và hàng 2 ở những thời điểm khác nhau, file có thể trộn hai phiên bản. Cần snapshot nhất quán hoặc vùng đọc được bảo vệ.

**3. JSON không phải định dạng byte-exact cho mọi số.** JSON không có literal `NaN`, `Infinity` hay `BigInt`. Với JSON.stringify, các số không hữu hạn có thể bị mã hóa thành `null`; ví dụ chủ động từ chối chúng trước khi ghi. Integer lớn hơn giới hạn chính xác của binary64 không được đưa trực tiếp thành Number nếu cần giữ chính xác.

**4. Snapshot này chưa mô hình hóa quan hệ và entity bị xóa.** Nếu world có reference chéo hoặc tombstone, phải đặc tả riêng cách lưu và khôi phục. Không thể coi snapshot đơn giản là giao thức hoàn chỉnh cho mọi ECS.

**5. Không có cam kết zero-copy.** `JSON.parse`, các object tạm và `JSON.stringify` gây cấp phát; SoA typed arrays được tạo mới. Cần đo peak memory và tốc độ convert khi chọn giải pháp thực.

**6. Giới hạn trong decoder chỉ bảo vệ số entity.** Trong hệ nhận dữ liệu ngoài, phải giới hạn bytes trước khi đọc toàn bộ file/network, rồi kiểm soát độ sâu, chuỗi, thời gian và lỗi khi parse.

## 11. Hai định nghĩa “phiên bản” thường bị trộn lẫn

| Phiên bản | Áp dụng cho | Có nên xuất hiện trong file lâu dài? |
| --- | --- | --- |
| **Wire/schema version** | Hình dạng và ý nghĩa của dữ liệu được lưu/truyền. | **Có** nếu cần lựa chọn decoder/migration; hoặc thông qua envelope/schema ID tương đương. |
| **Snapshot/state revision** | Trạng thái ở thời điểm/tick hoặc commit cụ thể. | Có thể, nếu cần consistency, replay hoặc kiểm tra stale snapshot. |
| **Application version** | Phiên bản mã nguồn, gói phần mềm, công cụ build. | Không nên là cách duy nhất nhận diện cấu trúc dữ liệu. |
| **Runtime layout version** | AoS/SoA, cách sắp chunk, ID slot, cache strategy. | Thường **không** là một phần hợp đồng lưu trữ có nghĩa. |
| **Protocol negotiation version** | Những khả năng mà hai dịch vụ hỗ trợ khi giao tiếp. | Thường ở handshake/envelope; không nhất thiết trùng schema version của payload. |

Một file `schemaVersion=1` có thể được đọc bởi các phiên bản ứng dụng khác nhau, sử dụng **một layout hoàn toàn khác**. Ngược lại, đổi schema từ 1 lên 2 có thể cần migration ngay cả khi bộ nhớ runtime vẫn là những cột cũ.

### Version không chỉ là số để bỏ qua

Khi decoder gặp `schemaVersion=5` trong khi nó chỉ hỗ trợ 1 và 2, không nên tự đọc theo version 2 vì “các trường trông giống nhau”. Nó có thể hiểu sai đơn vị, quy tắc null, enum, precision hoặc ý nghĩa ID. Cần **từ chối có thông tin, chuyển sang reader phù hợp, hoặc áp dụng chính sách tương thích được đặc tả**.

## 12. Tiến hóa schema: thay đổi có an toàn hay không?

| Thay đổi | Có thể tương thích? | Điều phải đánh giá |
| --- | --- | --- |
| Thêm trường **không bắt buộc** | Thường có thể, với reader cho phép unknown fields. | Giá trị khi thiếu, semantics, default và migration. |
| Thêm trường bắt buộc | Thường không tự tương thích với file cũ. | Cần migration hoặc default có cơ sở miền. |
| Đổi tên trường | Có thể là breaking change. | Reader cũ/new và ánh xạ một chiều hay hai chiều. |
| Thay `int` bằng số thực | Không chỉ là chuyện parse. | Miền giá trị, độ chính xác, rounding và downstream. |
| Đổi `m` sang `cm` | Thay đổi ý nghĩa dữ liệu. | Cần chuyển đơn vị, kiểm tra giới hạn và làm tròn. |
| Bỏ enum variant | Có thể phá dữ liệu lịch sử. | Reader cần xử lý biến thể cũ hoặc migration có ý nghĩa. |
| Thêm enum variant | Reader cũ có thể không hiểu. | Unknown enum policy, version negotiation. |
| Đổi cách biểu diễn ID | Có thể phá tham chiếu và tính duy nhất. | Mapping, lịch sử ID, định dạng lưu và API. |
| Đổi `null` thành missing | Có thể thay đổi ý nghĩa. | Phải giữ các trạng thái phân biệt khi cần. |
| Tách một bản ghi thành nhiều bảng/cột | Có thể chỉ là thay layout nội bộ. | Không cần đổi wire schema nếu projection vẫn có nghĩa như cũ. |

**Tương thích không chỉ là “parse không lỗi”.** Một reader đọc giá trị 100 nhưng hiểu thành centimet thay vì mét vẫn tạo dữ liệu sai dù tất cả JSON types đều khớp.

## 13. Ví dụ migration: V1 sang V2 có quy tắc minh bạch

Giả sử V2 đổi tên trường theo đơn vị và thêm `displayName` để phục vụ hiển thị. Với file V1 không có tên, ta **không bịa tên mới**; giá trị V2 được đặt `null` với nghĩa “chưa được ghi nhận”.

~~~typescript
type WireEntityV2 = Readonly<{
  id: string;
  positionMeters: readonly [number, number];
  velocityMetersPerSecond: readonly [number, number];
  healthPoints: number;
  displayName: string | null;
}>;

type WireSnapshotV2 = Readonly<{
  schemaVersion: 2;
  entities: readonly WireEntityV2[];
}>;

function migrateV1toV2(v1: WireSnapshotV1): WireSnapshotV2 {
  // Điều kiện tiền đề: v1 đã được decode và validate theo V1.
  return {
    schemaVersion: 2,
    entities: v1.entities.map(e => ({
      id: e.id,
      positionMeters: [e.position.x, e.position.y],
      velocityMetersPerSecond: [e.velocity.vx, e.velocity.vy],
      healthPoints: e.health,
      displayName: null // Không có tên được lưu ở bản V1.
    }))
  };
}
~~~

### Migration khác với adapter layout

- **Migration V1 → V2** đổi **định dạng/ý nghĩa biểu diễn được lưu**: tên trường, nullable field và version.
- **Adapter V2 → World** chuyển **giá trị đã hợp lệ** sang các mảng/struct/chunk cho runtime hiện tại.

Hai bước có thể được tối ưu hoặc hợp nhất về mặt thực thi nếu chứng minh đúng, nhưng nên **giữ trách nhiệm logic tách biệt** và có test riêng.

### Lộ trình đọc nhiều phiên bản

~~~mermaid
flowchart LR
    A["Input envelope"] --> B{"schemaVersion?"}
    B -->|V1| C["Validate V1"]
    B -->|V2| D["Validate V2"]
    B -->|Không hỗ trợ| E["Reject/quarantine"]
    C --> F["Migrate V1 → V2"]
    F --> G["Validated V2 domain"]
    D --> G
    G --> H["Runtime adapter"]
~~~

**Không nên dùng `as WireSnapshotV1` để hợp thức hóa một object bất kỳ.** Type assertion của TypeScript chỉ ảnh hưởng kiểm tra kiểu khi biên dịch; runtime vẫn cần decoder/validator V1. Đoạn `migrateV1toV2` giả định tiền đề đã được thực hiện bởi reader có thẩm quyền.

### Khi không thể migrate tự động

Nếu V2 thêm thông tin `ownerId` bắt buộc mà V1 chưa từng ghi, migration không có đủ dữ liệu để suy ra. Những lựa chọn đúng hơn việc tự đặt một ID giả:

1. Lấy thông tin từ nguồn có thẩm quyền khác.
2. Đặt trạng thái “chưa biết” nếu schema và nghiệp vụ cho phép.
3. Yêu cầu người vận hành hoặc một quá trình enrichment.
4. Từ chối/đánh dấu chưa migrate nếu ràng buộc bắt buộc không thể giữ.

**Không đánh đổi sự đúng đắn của dữ liệu lấy một migration “luôn thành công”.**

## 14. Stable IDs, ECS handles và sự tái sắp xếp

Trong ECS, một handle có thể trông như:

~~~text
runtime handle = (slot=23, generation=7)
physical row = archetype #4, chunk #2, row 11
persistentId = "actor-2"
~~~

Khi entity chuyển archetype, physical row thay đổi. Khi entity bị xóa, slot có thể được tái sử dụng với generation mới. Nếu lưu `(slot=23,generation=7)` như ID bền vững và mở lại file ở một runtime khác, giá trị đó **không chắc còn trỏ tới cùng entity**.

Phân chia trách nhiệm:

| Thông tin | Nên lưu ở đâu? | Lý do |
| --- | --- | --- |
| `persistentId` | File save/DB/wire nếu tham chiếu cần tồn tại qua phiên. | Giữ danh tính logic. |
| `runtimeHandle` | Entity registry lúc chạy. | Phát hiện stale references, tối ưu truy cập. |
| `denseRow` | Component storage hiện tại. | Có thể đổi do sort/compaction. |
| `archetypeId/chunkIndex` | Runtime scheduler/query. | Có thể thay theo engine hoặc chính sách layout. |
| Liên kết entity A → B | File bằng **persistent ID** khi có nghĩa. | Có thể dựng lại handle B sau load. |

### Quy trình load quan hệ có hai lượt

Nếu A tham chiếu tới B:

1. Đọc và kiểm tra tất cả persistent IDs, tạo entity runtime tương ứng.
2. Dựng bảng `persistentId → runtimeHandle`.
3. Áp các component và quan hệ bằng cách resolve ID qua bảng.
4. Xử lý reference không tồn tại theo hợp đồng (từ chối, null, tombstone...).

Không giả định entity B đã được tải trước A chỉ vì nó đứng trước trong tệp; **thứ tự tuần tự hóa không nên là điều kiện tồn tại của quan hệ**.

## 15. Snapshot và event log không phải cùng hợp đồng

Hai cách lưu trạng thái hay gặp:

**Snapshot:** ghi **trạng thái hiện tại** của world/domain tại một thời điểm xác định.

**Event log:** ghi **những sự kiện/chuyển đổi có thứ tự** từ đó có thể xây lại trạng thái nếu đã định nghĩa đủ quy tắc replay.

~~~text
Snapshot tại tick 1000:
  actor-2 at (4,5), health=75

Event log:
  #101 Spawn(actor-2)
  #102 Move(actor-2, ...)
  #103 Damage(actor-2, 25)
  ...
~~~

| Khía cạnh | Snapshot | Event log |
| --- | --- | --- |
| Dữ liệu chính | Giá trị trạng thái đã chốt. | Thao tác/sự kiện đã xảy ra. |
| Thứ tự bản ghi | Có thể chuẩn hóa theo ID nếu không mang nghĩa. | **Thứ tự/sequence thường là một phần hợp đồng.** |
| Load | Thường khôi phục nhanh hơn từ trạng thái. | Replay có thể tốn thời gian; có thể cần snapshot checkpoint. |
| Xóa entity | Không xuất hiện ở snapshot cuối, nếu hợp đồng nói vậy. | Có thể cần event/tombstone xóa. |
| Retry | Ghi lại snapshot có thể là thay thế phiên bản. | Phải có event ID/idempotency để tránh áp dụng hai lần. |
| Schema evolution | Migrate hình dạng snapshot. | Upcast/migrate cả lịch sử event và ý nghĩa replay. |

**Không sắp lại event log theo loại chỉ để thuận tiện cho SoA kernel** nếu một event phụ thuộc event trước. Có thể tách bước tính toán thuần theo batch, nhưng commit/replay vẫn phải giữ thứ tự và bất biến được công bố.

### Đồng bộ snapshot với vị trí log

Nếu dùng snapshot + log, một snapshot nên có thông tin xác định **đã bao gồm đến log offset/sequence nào**. Khi khôi phục, chương trình replay từ **điểm tiếp theo**, không áp dụng lại những event đã nằm trong snapshot.

Một tệp snapshot không kèm ranh giới log rõ ràng có thể dẫn đến mất hoặc lặp cập nhật, dù schema dữ liệu hoàn toàn đúng.

## 16. Hợp đồng số học: integer, float và tiền

Một lựa chọn dữ liệu quá dễ mắc sai là đổi kiểu khi lưu rồi cho rằng bản thân schema vẫn giữ nghĩa.

### 16.1. Số nguyên lớn

JavaScript `number` không biểu diễn chính xác mọi số nguyên 64-bit. Nếu persistent ID hoặc tổng tiền vượt `Number.MAX_SAFE_INTEGER`, lưu dưới dạng JSON number rồi `JSON.parse` có thể **mất chính xác** trước khi tới domain.

Các lựa chọn tùy hợp đồng:

- Dùng chuỗi decimal cho số nguyên lớn, parse bằng `BigInt` rồi kiểm tra phạm vi.
- Dùng protobuf/CBOR/binary schema có kiểu integer 64-bit cùng thư viện xử lý đúng.
- Dùng ID dạng string/UUID nếu cần định danh hơn là số học.

**Không dùng BigInt như thể JSON.stringify tự hỗ trợ nó**: JSON mặc định không tuần tự hóa BigInt nếu không có cơ chế chuyển đổi được định nghĩa riêng.

### 16.2. Floating-point

`Float32Array` có 4 byte/phần tử; `Float64Array` có 8 byte/phần tử. Đổi sang float32 có thể giảm payload nhưng làm tròn số. Một dữ liệu vị trí được ghi trong file dưới dạng decimal có thể đi qua float32 rồi mất độ chính xác so với dữ liệu gốc.

Nếu sai số chấp nhận được, phải công bố:

- Miền giá trị.
- Sai số tuyệt đối/tương đối.
- Quy tắc rounding.
- Cách xử lý giá trị không hữu hạn và underflow/overflow.
- Tương đương số học nào được yêu cầu khi load/save nhiều lần.

**Không có quy tắc “float càng nhỏ càng tốt”.** Chọn kiểu theo nghĩa dữ liệu và workload.

### 16.3. Tiền và định mức chính xác

Với tiền, thường cần biểu diễn **đơn vị nhỏ nhất + mã tiền tệ**, hoặc decimal có precision/scale rõ. Ví dụ:

~~~json
{
  "currency": "VND",
  "amountMinor": "125000"
}
~~~

Ở đây `amountMinor` là **chuỗi số nguyên decimal** theo hợp đồng ví dụ, không phải chuỗi tùy ý. Cần kiểm tra dấu, giới hạn, leading zeros, loại tiền, rounding và các trường hợp điều chỉnh/hoàn tiền. Không đổi thành `float32` để tiết kiệm bộ nhớ nếu điều đó làm sai tổng tiền.

## 17. Timestamp, timezone và thứ tự

Một thời điểm như:

~~~text
2026-12-13T04:00:00Z
~~~

mang thông tin khác `2026-12-13 04:00:00` **không có timezone**. Khi lưu lâu dài, cần định nghĩa:

- Dữ liệu biểu diễn một **instant** hay một **local calendar time**?
- Nếu là instant, format có offset/UTC rõ hoặc epoch với đơn vị chính xác.
- Nếu là lịch địa phương, có zone ID và quy tắc daylight-saving hay không?
- Precision là giây, mili giây, micro hay nano giây?
- Thứ tự sự kiện có dựa trên timestamp hay sequence được cấp bởi nguồn có thẩm quyền?

**Timestamp không tự tạo tổng thứ tự phân tán.** Hai event có thể có timestamp giống nhau, đồng hồ lệch hoặc event đến muộn. Nếu replay cần một thứ tự có thẩm quyền, sử dụng sequence/offset hoặc một khóa sắp xếp có tie-break được định nghĩa.

## 18. Binary format: đặc tả byte thay vì chép struct

JSON dễ đọc và debug nhưng có overhead text, parsing và nhiều object tạm. Khi cần file lớn hoặc truy cập ngẫu nhiên, có thể chọn một schema binary hoặc columnar. **Tách storage khỏi layout vẫn quan trọng như trước.**

Ví dụ một envelope binary có thể được mô tả:

~~~text
Offset / trường        Ý nghĩa
0..3    magic          4 byte nhận diện định dạng
4..5    schemaVersion  uint16, little-endian
6..7    flags          uint16, little-endian
8..11   payloadLength  uint32, little-endian
12..15  checksum       uint32 trên payload, theo thuật toán đã quy định
16..    payload        n byte được decode theo schemaVersion
~~~

**Đây chỉ là cấu trúc minh họa**. Một định dạng production cần đặc tả chính xác magic, checksum algorithm, giới hạn length, byte order, extension fields, compression và cách xác thực. Không tự áp dụng ví dụ như một giao thức mạng có độ an toàn được chứng minh.

### Endianness và alignment

- **Endianness** là thứ tự byte khi biểu diễn số nhiều byte. Định dạng trên tuyên bố little-endian; reader phải chuyển đổi đúng nếu host khác quy ước.
- **Alignment/padding** trong struct nội bộ không phải tự nhiên là một phần wire schema.
- **Width** của một kiểu số phải cố định trong file, không suy từ `sizeof(long)` của compiler/ABI hiện tại.
- **String encoding** cần được quy định, ví dụ UTF-8 với length prefix và cận trên.
- **Optional fields** cần bitmap/tag hoặc cơ chế schema rõ; không đọc một byte ngẫu nhiên làm sentinel.

Với hệ lưu file qua nhiều thế hệ phần mềm, một **binary schema có trường được đặt tên và tag/version** có thể dễ tiến hóa hơn ghi raw bytes từ một array of structs. Nhưng nó vẫn cần kế hoạch migrations và kiểm thử tương thích.

## 19. Checksum, authentication và dữ liệu không tin cậy

Checksum như CRC có thể hỗ trợ phát hiện một số lỗi truyền/ghi ngẫu nhiên. Tuy nhiên **checksum không xác thực nguồn gửi và không chống sửa dữ liệu có chủ đích**. Kẻ tấn công có thể sửa payload rồi tính lại CRC.

Nếu yêu cầu chống giả mạo, cần **MAC/chữ ký số hoặc cơ chế xác thực ở tầng lưu trữ/giao thức**, cùng quản lý khóa và phiên bản thuật toán phù hợp.

Một reader an toàn cần kiểm tra:

1. Kích thước file/frame trước cấp phát.
2. Magic/schema ID/version.
3. Length prefix không overflow và không vượt cận thực tế.
4. Trạng thái nén và tỷ lệ giải nén để tránh **decompression bombs**.
5. Độ sâu, số phần tử, độ dài chuỗi, số key và thời gian decode.
6. Checksum/integrity; và xác thực theo nhu cầu threat model.
7. Kiểu, đơn vị, ID, tham chiếu, giới hạn miền và bất biến sau parse.
8. Hành vi khi hỏng một phần: reject, quarantine hoặc phục hồi theo chính sách đã định.

**Không dùng cast hoặc unchecked deserialization để vượt bước validation.** Tệp được tạo bởi chính phiên bản cũ của phần mềm cũng có thể đã bị hỏng, lỗi ghi hoặc chứa dữ liệu không còn phù hợp với invariant mới.

## 20. Định dạng lưu trữ không được phụ thuộc Java class hay compiler

Một ví dụ thường gặp ở hệ JVM: lưu thẳng object dưới dạng serialization native rồi kỳ vọng có thể đọc bền vững qua các lần refactor class. Những thay đổi tên class, field, cấu trúc kế thừa hoặc phiên bản thư viện có thể tạo rủi ro tương thích và bảo mật.

Một cách bảo vệ ranh giới:

~~~text
Java domain / record / class
          |
          v
Durable DTO có version, field IDs và kiểu dữ liệu xác định
          |
          v
JSON / protobuf / CBOR / Avro / schema tự thiết kế
          |
          v
File, database hoặc network
~~~

Các lựa chọn serialization framework có cơ chế và giới hạn riêng; **không có định dạng nào tự bảo đảm forward/backward compatibility nếu schema, default và migration được thiết kế sai**.

### Tránh rò rỉ chi tiết runtime vào API công khai

Không đưa những giá trị sau thành hợp đồng public chỉ vì chúng đang sẵn có:

- `getClass().getName()` của object Java.
- Tên struct C++ không được versioned.
- Vị trí row trong mảng SoA.
- Con trỏ, reference hoặc hash code từ runtime.
- `EntityHandle(slot,generation)` chỉ hợp lệ trong phiên.

Nếu client cần type discriminator, hãy dùng **tag công khai, ổn định và có phiên bản**, ví dụ `"spawn"`/`"move"`; decoder sau đó ánh xạ tag vào type miền tương ứng.

## 21. Atomic save: schema đúng vẫn có thể lưu file hỏng

Giả sử ứng dụng ghi đè trực tiếp `save.json` rồi tiến trình bị dừng giữa chừng. Tệp có thể chỉ chứa một phần JSON hoặc chỉ chứa phiên bản mới của vài trường. **Tuần tự hóa đúng kiểu không tự tạo ghi nguyên tử.**

Một quy trình phổ biến:

~~~mermaid
flowchart TD
    A["Chụp snapshot nhất quán"] --> B["Encode vào file tạm"]
    B --> C["Flush/sync dữ liệu phù hợp"]
    C --> D["Kiểm tra metadata / checksum"]
    D --> E["Publish bằng rename/replace phù hợp"]
    E --> F["Ghi nhận version/commit"]
~~~

Chi tiết đảm bảo **atomicity và durability** phụ thuộc hệ điều hành, filesystem, cách dùng rename/replace, flush/fsync file và directory, cùng cấu hình lưu trữ. Không được tuyên bố rằng chỉ gọi `rename()` là chắc chắn an toàn trước mọi mất điện trên mọi nền tảng.

### Snapshot nhất quán

Nếu world đang được cập nhật:

~~~text
Writer cập nhật Position của entity A.
Save thread đọc A.
Writer cập nhật Position của entity B.
Save thread đọc B.
~~~

Snapshot có thể chứa A và B từ **hai thời điểm logic khác nhau**. Các cách giải quyết gồm:

- Snapshot sau một điểm commit/tick đã chốt.
- Double buffering với ownership và version rõ.
- Copy-on-write hoặc MVCC/snapshot isolation phù hợp.
- Giao thức khóa/đồng bộ khi cần và có thể chấp nhận.

**Điều kiện:** writer không được mutate bộ dữ liệu được coi là snapshot bất biến trong lúc encoder đang đọc. Nếu không thể đảm bảo, thêm một con số `snapshotVersion` vào JSON cũng **không sửa được dữ liệu đã trộn phiên bản**.

### Recovery

Cần xác định:

- Khi startup, chọn snapshot nào là phiên bản hoàn chỉnh mới nhất?
- Có kiểm tra checksum/schema trước khi publish cho hệ chạy không?
- Nếu tệp mới hỏng, có giữ snapshot cũ đã xác minh không?
- Nếu cùng lưu event log, replay từ sequence nào?
- Nếu migration thất bại giữa chừng, có thể rollback hay chạy lại idempotent không?

Lưu trữ bền vững là **hợp đồng về tính đúng trong tình huống lỗi**, không chỉ là chuyển object thành bytes.

## 22. Database schema, file schema và layout RAM cũng khác nhau

Một dữ liệu miền có thể đi qua:

~~~text
Database:
  actors(id PRIMARY KEY, pos_x_m, pos_y_m, hp, version)

Domain:
  ActorState(id, PositionMeters, HealthPoints)

Runtime:
  ids[], x[], y[], hp[], idToRow

API:
  {schemaVersion, id, position:{x,y}, health}
~~~

Không nhất thiết mỗi tầng có cùng tên trường hay cùng cách nhóm:

- Database chọn index, kiểu cột, transaction và migration.
- Domain định nghĩa bất biến, đơn vị và quyền cập nhật.
- Runtime tối ưu truy cập theo workload.
- API/storage format giữ hợp đồng với reader khác hoặc phiên bản cũ.

**Thay runtime từ AoS sang SoA thường không đòi hỏi migration database.** Ngược lại, thay cách lưu timestamp hoặc đơn vị trong database có thể cần migration dù runtime không thay đổi.

### Một ranh giới mapping minh họa

~~~sql
-- Mô hình minh họa, cú pháp/constraint cụ thể tùy hệ SQL.
CREATE TABLE actors (
    persistent_id VARCHAR(64) PRIMARY KEY,
    x_m DOUBLE PRECISION NOT NULL,
    y_m DOUBLE PRECISION NOT NULL,
    health_points INTEGER NOT NULL,
    state_revision BIGINT NOT NULL
);
~~~

Hợp đồng SQL còn phải ràng buộc health range và kiểm tra giá trị số theo khả năng DBMS đang dùng. Không dùng kiểu `DOUBLE PRECISION` cho số tiền cần chính xác. SQL row/physical page index không phải entity ID của runtime.

## 23. Tuần tự hóa theo lô, theo cột và giới hạn RAM

Với hàng triệu entity, tạo một chuỗi JSON duy nhất từ mọi bản ghi có thể tốn:

- Các object projection tạm.
- Một string lớn sau `JSON.stringify`.
- Buffer UTF-8 khi ghi ra file hoặc mạng.
- Bản snapshot đã được giữ riêng.
- Bộ nhớ của runtime khi tạo/copy và thu hồi các vùng này.

Một pipeline có thể xử lý theo chunk:

~~~mermaid
flowchart LR
    A["Snapshot ổn định"] --> B["Đọc chunk có giới hạn"]
    B --> C["Validate + project"]
    C --> D["Encode chunk"]
    D --> E["Stream writer có backpressure"]
    E --> F["Hoàn tất + publish"]
~~~

**Streaming không tự làm thuật toán có O(1) memory.** Nếu encoder phải sort toàn bộ entity theo ID để xuất định dạng canonical, cần cách sort ngoại bộ, index đã có, hoặc chính sách chọn thứ tự không yêu cầu sort toàn bộ; nếu writer giữ mọi chunk trong queue, bộ nhớ vẫn tăng.

### Một điểm đánh đổi: thứ tự ổn định

Ví dụ TypeScript sắp `rows` theo ID để tạo JSON xác định. Với vài nghìn entity cách này đơn giản. Với hàng trăm triệu entity, sort có thể tốn bộ nhớ và thời gian đáng kể.

Các lựa chọn:

- Duy trì một index ID đã được sắp từ trước.
- Stream theo một thứ tự **được schema cho phép** nếu canonical bytes không bắt buộc.
- Xuất từng partition có thứ tự rồi merge theo ID.
- Chỉ chuẩn hóa khi cần hash/signature hoặc golden fixture.

**Không lẫn lộn** “dữ liệu tương đương về ý nghĩa” với “hai byte stream giống hệt”: một snapshot có thứ tự entity khác vẫn có thể biểu diễn cùng world nếu hợp đồng quy định danh sách là một tập theo ID.

## 24. Binary columnar và zero-copy: cân nhắc kỹ hợp đồng

Một số hệ chọn lưu dữ liệu dạng cột, dùng Arrow-like columnar layout, memory mapping hoặc buffer từ thư viện. Điều đó có thể giảm copy và giúp đọc chọn một vài trường.

Nhưng ngay cả khi file có các cột giống SoA runtime, vẫn phải định nghĩa độc lập:

1. Tên trường/field ID, kiểu và nullability.
2. Byte order, alignment, offset, compression.
3. Cách giữ stable ID khi row order đổi.
4. Version và quy tắc thêm/xóa/đổi cột.
5. Ownership của memory-mapped buffers và thời điểm không còn được đọc.
6. Tính nhất quán của snapshot trong quá trình writer đang tạo file.

**Zero-copy không phải một thuộc tính tự sinh từ định dạng cột.** Nó phụ thuộc cách map, lifetime buffer, memory alignment, tương thích endian và liệu phép xử lý có cần chuyển kiểu/đơn vị hay không.

Nếu một file lưu tọa độ float32 nhưng runtime yêu cầu float64 để đảm bảo sai số, vẫn có thể phải **convert**; cố lấy view byte trực tiếp như float64 sẽ cho dữ liệu vô nghĩa.

## 25. Chi phí chuyển representation: đo toàn đường đi

Một model đơn giản:

\[
T_{\text{load}}
=T_{\text{read}}+T_{\text{parse}}+T_{\text{validate}}
+T_{\text{convert}}+T_{\text{build-index}},
\]

\[
T_{\text{save}}
=T_{\text{snapshot}}+T_{\text{project}}
+T_{\text{encode}}+T_{\text{write}}+T_{\text{commit}}.
\]

Không nên chỉ đo `JSON.stringify` hoặc `decodeV1` rồi kết luận format nhanh hay chậm. Có thể bottleneck nằm ở I/O, nén, cấp phát object, index rebuild hoặc flush đồng bộ.

### Các đại lượng cần theo dõi

| Metric | Điều cần hiểu |
| --- | --- |
| Serialized bytes/record | Payload và overhead của định dạng bền vững. |
| Decode/encode throughput | Khả năng tạo/đọc snapshot trên một CPU hoặc nhiều worker. |
| Peak heap/RSS | Dữ liệu nguồn, projection và output cùng tồn tại bao lâu? |
| Allocation rate, GC pause | Tuần tự hóa tạo bao nhiêu object tạm? |
| Number of copies/bytes copied | AoS ↔ SoA, compression, mạng, disk. |
| Build-index time | Tạo bảng ID → row sau load tốn bao nhiêu? |
| Save latency p95/p99 | Snapshot có làm chậm vòng lặp xử lý nóng? |
| Compression ratio & CPU | Tiết kiệm disk/network có bù chi phí nén không? |
| Migration failures | File cũ không thể đọc do thiếu dữ liệu hay lỗi version? |
| Recovery success rate | File hỏng giữa chừng có được phát hiện và phục hồi? |

### Đo trên nhiều phân bố

Nên thử dữ liệu:

- Ít và nhiều entity; dữ liệu vừa RAM và sát giới hạn.
- Chuỗi ngắn/dài, optional fields nhiều/ít, ID đa dạng.
- Nhiều trường có giá trị lặp — compression có thể cải thiện.
- Nhiều quan hệ chéo — cần resolve ID khi load.
- Nhiều archetype, entity di chuyển giữa chunk và ID order khác nhau.
- Kịch bản save khi system còn chạy, network chậm và output bị backpressure.
- Các bản schema cũ/mới, tệp bị cắt hoặc có length không hợp lệ.

**Không đưa con số tăng tốc không đo được vào kết luận.** DOP có thể chọn JSON dễ debug ở control plane và binary columnar cho data plane; không cần một định dạng duy nhất phục vụ mọi workload.

## 26. Canonical format, hashing và chữ ký

Đôi khi muốn dùng hash để:

- Phát hiện dữ liệu thay đổi.
- Tìm snapshot trùng.
- Đối chiếu kết quả replay.
- Ký số một nội dung đã được chuẩn hóa.

Khi đó phải định nghĩa **canonicalization**:

- Thứ tự các bản ghi có ý nghĩa hay được sắp theo ID?
- Key object có thứ tự chuẩn như thế nào?
- Unicode normalization có được áp dụng không?
- Biểu diễn decimal, dấu âm của zero và số exponent ra sao?
- Có bao gồm các trường optional bị thiếu không?
- Có bao gồm metadata không liên quan đến trạng thái như timestamp lần lưu không?

**`JSON.stringify` thông thường không phải một chuẩn canonical JSON độc lập hoàn toàn giữa mọi ngôn ngữ/serializer.** Ví dụ encoder ở mục 8 cố ý chọn một thứ tự entity và thứ tự field, nhưng chưa xây một **chuẩn canonical byte-level cho nhiều hệ sinh thái**. Khi hash/signature dùng giữa dịch vụ/ngôn ngữ, cần một quy tắc canonical độc lập và fixture kiểm tra tương thích.

Checksum giúp kiểm tra integrity trước các lỗi ngẫu nhiên; **chữ ký/MAC** có thêm yêu cầu về xác thực nguồn. Đừng dùng hash không có khóa như bằng chứng payload do đúng người gửi.

## 27. Tính tương thích cần được kiểm thử hai chiều

Các bài test cần làm rõ **writer phiên bản nào** và **reader phiên bản nào**:

| Writer / Reader | Kỳ vọng |
| --- | --- |
| V1 writer → V1 reader | Giữ dữ liệu V1 và bất biến. |
| V1 writer → V2 reader | Thành công nếu V2 có reader/migration V1. |
| V2 writer → V1 reader | Chỉ thành công khi thiết kế backward-compatibility thực sự hỗ trợ; không mặc định. |
| V2 writer → V2 reader | Giữ mọi trường V2, gồm null và trường mới. |
| File bị hỏng → bất kỳ reader | Từ chối/quarantine đúng chính sách, không phát state nửa vời. |
| Version không nhận diện | Báo không hỗ trợ, không parse bừa theo version gần nhất. |

### Đọc cũ không đồng nghĩa ghi cũ

Một ứng dụng mới có thể **đọc V1 và V2** nhưng chỉ **ghi V2**. Đây là chiến lược hợp lệ nếu mục tiêu là tiến lên và có kế hoạch hỗ trợ phần mềm cũ.

Nếu trong giai đoạn rolling deployment reader cũ vẫn cần đọc file do writer mới tạo, hệ có thể phải **tạm ghi format chung**, dùng feature negotiation, dual-write hoặc cập nhật reader trước khi đổi writer. Dual-write làm tăng chi phí lưu trữ và phải đảm bảo hai đầu ra được commit/khôi phục nhất quán.

## 28. Test theo bất biến, không chỉ test “parse được”

### 28.1. Round-trip theo ý nghĩa

~~~text
original domain snapshot
  -> encode
  -> decode
  -> reconstructed domain snapshot
  -> compare semantic equality
~~~

Đừng dùng so sánh hai object theo reference. So theo **ID, giá trị, unit, null/missing và quan hệ**, kèm dung sai nếu có chuyển đổi float.

### 28.2. Layout independence

Tạo hai world có cùng entity và giá trị nhưng **thứ tự vật lý khác nhau**. Chúng phải tạo snapshot tương đương theo hợp đồng. Nếu có canonical form, có thể so byte sau canonicalization.

### 28.3. Golden fixtures

Lưu những tệp mẫu theo từng version và expected domain results trong hệ kiểm thử. Đừng xóa hết fixture cũ sau mỗi refactor; đó chính là bằng chứng reader mới còn hiểu lịch sử.

### 28.4. Validation và lỗi biên

Kiểm tra:

- Thiếu field, sai type, `null` sai vị trí.
- ID trùng, ID không hợp lệ, tham chiếu không có đích.
- `NaN`, `Infinity`, số ngoài miền, số nguyên quá lớn.
- Đổi đơn vị nhưng không đổi version.
- File bị cắt, length prefix sai, checksum sai.
- Độ sâu lồng nhau, số entity và kích thước chuỗi vượt giới hạn.
- V1 đọc bằng V2, V2 bị reader V1 từ chối khi không tương thích.

### 28.5. Property-based và fuzz testing

Với dữ liệu hợp lệ sinh ngẫu nhiên:

\[
\operatorname{decode}(\operatorname{encode}(S))
\equiv S
\]

với `≡` là **tương đương theo hợp đồng**, không nhất thiết bằng từng bit trong mọi kiểu dữ liệu. Với dữ liệu không hợp lệ, decoder phải báo lỗi có kiểm soát, không chấp nhận một trạng thái sai.

Fuzzer có thể thử input rác, cắt file bất kỳ vị trí, thêm trường dư, thay mã enum, tăng length prefix tới cực lớn và lồng dữ liệu sâu — nhưng phải thực thi trong môi trường có quota để không gây OOM ngoài dự kiến.

## 29. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “SoA runtime thì file cũng phải lưu theo SoA.” | Có thể, nhưng format bền vững cần hợp đồng riêng, không lệ thuộc layout hiện tại. |
| “Ghi raw struct nhanh nên luôn là cách save tốt nhất.” | Có nguy cơ phụ thuộc padding, pointer, compiler, endian và version. |
| “Row index là entity ID.” | Row thay đổi khi sort, compact hoặc chuyển chunk. |
| “Có schemaVersion là đã tương thích.” | Cần reader, migration, semantics và kiểm thử. |
| “Đổi field name chỉ là refactor.” | Nếu field là wire contract, đổi tên có thể phá reader cũ. |
| “JSON.parse thành công nghĩa dữ liệu đúng.” | Phải validate kiểu, đơn vị, phạm vi và bất biến. |
| “`Readonly`/record tự đảm bảo snapshot.” | Tham chiếu và buffer bên trong vẫn có thể bị mutate. |
| “CRC bảo vệ chống giả mạo.” | CRC không phải xác thực mật mã. |
| “Có JSON thì không cần quan tâm endian.” | JSON che một số vấn đề byte order nhưng vẫn có kiểu số, Unicode và semantics. |
| “Binary = zero-copy.” | Chuyển kiểu, giải nén hoặc đổi layout vẫn cần copy. |
| “Sort output theo ID luôn vô hại.” | Với event log, thứ tự có thể là một phần nghiệp vụ. |
| “Lưu file xong là transaction.” | Cần snapshot consistency, atomic publish và recovery. |
| “Migration cứ thêm default là được.” | Default không có nghĩa có thể bịa trạng thái miền không biết. |
| “Đổi float64 sang float32 chỉ giảm byte.” | Có thể thay đổi giá trị và sai số sau nhiều lần save/load. |
| “Tăng tốc kernel làm save/load nhanh theo.” | Convert, validation, copy và I/O có thể là bottleneck. |

## 30. Bài tập vận dụng

### Bài tập 1 — Xóa một entity trong SoA

World có:

~~~text
ids = [A, B, C]
x   = [1, 4, 7]
y   = [2, 5, 8]
~~~

Sau khi xóa B bằng swap-remove, C chuyển vào row 1. Nếu file save V1 chỉ lưu `id` và tọa độ, cần thay đổi schema không?

**Định hướng:** Không. Đó là thay đổi vị trí vật lý; adapter phải ghi các cột theo cùng entity và persistent ID. Lưu đúng trạng thái A/C bất kể row order.

### Bài tập 2 — Timestamp thiếu timezone

File cũ lưu `"2026-12-13 09:00:00"` nhưng không công bố timezone; file mới yêu cầu UTC instant.

**Câu hỏi:** Có thể migrate bằng cách thêm hậu tố `Z` vào mọi giá trị không?

**Định hướng:** Không nếu chưa biết giờ cũ là UTC hay giờ địa phương. Cần nguồn có thẩm quyền, metadata, quy tắc version cũ được chứng minh hoặc đánh dấu không thể migrate an toàn.

### Bài tập 3 — ID số nguyên lớn

Một hệ dùng số nguyên 64-bit cho ID, nhưng JS reader parse nó qua Number. Với ID vượt `2^53-1`, có nguy cơ gì?

**Định hướng:** Mất chính xác và có thể gộp nhầm hai ID khác nhau. Dùng định dạng string decimal/UUID hoặc decoder hỗ trợ integer 64-bit chính xác theo schema.

### Bài tập 4 — Migration tên hiển thị

V1 không lưu `displayName`; V2 yêu cầu `displayName: string | null` với null nghĩa “không biết”.

**Yêu cầu:** Viết quy tắc migration và nêu vì sao không tự đặt `"User " + id`.

**Đáp án:** Gán `displayName: null`. Tự tạo tên và lưu nó như dữ liệu thật làm biến dạng ý nghĩa, trừ khi schema V2 quy định rõ một default hiển thị được tính chứ không lưu.

### Bài tập 5 — Kiểm tra file binary

Một file khai `payloadLength = 4 GiB` trong header nhưng ứng dụng chỉ cho phép snapshot tối đa 64 MiB.

**Câu hỏi:** Reader có nên cấp phát 4 GiB để đọc rồi mới kiểm tra checksum không?

**Đáp án:** Không. Kiểm tra length/cận/quota trước allocation; từ chối hoặc quarantine theo chính sách. Checksum không bảo vệ khỏi khai length giả.

### Bài tập 6 — File save trong lúc writer chạy

Save thread đọc `Position` của entity A ở tick 100, B ở tick 101, rồi ghi `snapshotVersion=101`.

**Câu hỏi:** File có nhất quán không?

**Định hướng:** Không chắc. Số version ở header không làm dữ liệu thành một snapshot nhất quán. Cần điểm commit, snapshot isolation hoặc copy/ownership đảm bảo cùng một phiên bản.

### Bài tập 7 — Snapshot so với event log

Một hệ ghi `Damage(A,10)` rồi `Heal(A,5)`. Có được sort log theo tên loại event trước khi ghi để tăng độ nén?

**Định hướng:** Không tự ý: thứ tự có thể ảnh hưởng kết quả (ví dụ clamp health ở các bước). Nếu tối ưu compression, cần giữ sequence và semantics replay, hoặc chỉ thực hiện phép tối ưu được chứng minh không thay đổi kết quả.

### Bài tập 8 — Đổi đơn vị

V1 lưu `position.x = 1.5` theo mét; V2 lưu centimet dưới dạng integer.

**Yêu cầu:** Nêu quy tắc chuyển đổi và vấn đề có thể phát sinh.

**Định hướng:** `xCm = round(xM × 100)` theo một quy tắc làm tròn được công bố. Xét precision, overflow, giá trị âm và domain bounds; không mặc định đổi kiểu mà vẫn giữ chính xác tuyệt đối.

### Bài tập 9 — Kiểm thử layout independence

Dựa trên `encodeV1`, hãy tạo hai world có cùng entity nhưng thứ tự `ids[]` khác nhau, hoán vị **tất cả** các cột tương ứng. Kiểm tra hai file có cùng canonical JSON.

**Định hướng:** Không đảo mỗi `ids[]` mà quên `x/y/vx/vy/health`. Một lỗi lệch cột có thể không ném exception nhưng sẽ gán tọa độ của A cho B.

### Bài tập 10 — Đếm byte trên toàn pipeline

Với một triệu entity, bản lưu JSON có 120 MiB; runtime SoA có 38 MiB; trong quá trình save tạo thêm 100 MiB object projection và 140 MiB output buffer. Những khoản này được giả định độc lập và cùng tồn tại.

**Câu hỏi:** Chỉ báo “runtime cần 38 MiB” có đủ để dự báo memory peak khi save không?

**Đáp án:** Không. Theo giả định những khoản đang cùng sống, chúng cộng thành `38 + 100 + 140 = 278 MiB`, chưa kể overhead khác; 120 MiB file trên disk **không tự cộng vào RAM** nếu không được nạp cùng lúc. Cần đo các buffer thực và độ chồng lấp pha.

### Bài tập 11 — Chọn wire schema hay raw layout?

Một nhóm đề xuất lưu `Float32Array` gồm hai triệu vị trí bằng raw bytes và yêu cầu mở file trên nhiều kiến trúc.

**Yêu cầu:** Liệt kê ít nhất sáu điều cần đặc tả.

**Định hướng:** Magic, version, byte order, loại số/precision, số phần tử và giới hạn, thứ tự ID, offset/alignment, đơn vị, checksum, null/validity, schema evolution và atomic publish. Có thể dùng binary format, nhưng **phải biến nó thành một schema rõ**.

### Bài tập 12 — Tương thích khi triển khai dần

Trong quá trình rolling deployment, reader V1 còn chạy, còn writer mới đã ghi V2. Reader V1 không hiểu V2.

**Câu hỏi:** Những hướng xử lý nào có thể cân nhắc?

**Định hướng:** Nâng reader trước, tạm ghi format chung, dùng capability negotiation, hoặc dual-write có kế hoạch commit/rollback. Không ép reader V1 parse V2 như V1.

## 31. Checklist trước khi định nghĩa định dạng lâu dài

1. **Ý nghĩa dữ liệu đã rõ chưa?** ID, đơn vị, miền giá trị, optional/null và phiên bản trạng thái có hợp đồng?
2. **File có lộ layout không?** Pointer, runtime handle, row index, chunk offset hay name của class/compiler?
3. **Mỗi phiên bản có decoder/validator riêng chưa?** Reader có từ chối version không hỗ trợ?
4. **Migration có đủ dữ kiện không?** Có field mới không thể suy ra từ file cũ?
5. **Số và chuỗi có chính xác không?** Integer lớn, float, timestamp, Unicode, encoding, units.
6. **Thứ tự có ý nghĩa không?** Snapshot như một tập theo ID hay event log theo sequence?
7. **Quan hệ entity được lưu bằng gì?** Persistent ID có thể resolve qua nhiều phiên?
8. **Tính nhất quán khi save được đảm bảo không?** Snapshot/version/ownership và các writer cùng lúc.
9. **Atomic publish và recovery thế nào?** Tệp tạm, flush/sync, rename, checksum và fallback.
10. **Input có cận an toàn không?** Bytes, count, depth, string size, length prefix, compression ratio.
11. **Có golden fixtures theo version không?** Đã thử reader cũ/mới, round-trip và file hỏng?
12. **Layout independence được test không?** Sort/swap-remove/chunk khác không làm đổi ý nghĩa save?
13. **Đã đo end-to-end chưa?** Decode, validate, convert, encode, copy, compression, memory peak.
14. **Schema công khai có thể sống lâu hơn code không?** Có owner, version policy và vòng đời deprecation?

Một định dạng lưu trữ tốt không cần phản ánh mọi tối ưu của phần mềm hiện tại. Nó cần **giữ đủ ý nghĩa để phần mềm tương lai xây lại một representation hợp lệ**, kể cả khi runtime đã thay đổi hoàn toàn.

## 32. Tổng kết

- **Schema bền vững, mô hình miền và bố trí RAM có trách nhiệm khác nhau.** Đừng lấy chi tiết compiler/heap/ECS làm hợp đồng lưu lâu dài.
- **Lưu ý nghĩa, không lưu vị trí:** persistent ID, đơn vị, trường có tên, ràng buộc, schema version và quy tắc xử lý null quan trọng hơn row index, pointer hay archetype chunk.
- **Decoder phải parse và validate; encoder phải project từ một snapshot nhất quán.** Cả hai là ranh giới rõ ràng giúp đổi AoS/SoA/ECS mà không làm file cũ trở nên vô nghĩa.
- **Schema evolution cần migration thật và khả năng tương thích có kiểm thử.** Version là một công cụ nhận diện, không phải giải pháp tự động.
- **Định dạng text hay binary đều cần hợp đồng.** Binary thêm yêu cầu về endian, width, length, alignment, integrity và compatibility; JSON vẫn có giới hạn về BigInt, NaN, float và canonicalization.
- **Snapshot khác event log:** snapshot giữ trạng thái, log giữ thứ tự sự kiện; việc sort, dedup, replay và retry phải tuân thủ hợp đồng.
- **Đúng dữ liệu chưa đủ nếu ghi file không an toàn.** Cần snapshot consistency, atomic publish, kiểm tra file và recovery phù hợp nền tảng.
- **Tối ưu nội bộ vẫn có giá:** convert, copy, packing, index rebuilding, memory peak và GC có thể chi phối chi phí save/load.
- **Đo và kiểm thử theo ý nghĩa:** round-trip, layout independence, golden fixtures, migration, dữ liệu lỗi và benchmark toàn pipeline.

**Câu hỏi chốt:** Nếu ngày mai bạn đổi từ AoS sang SoA hoặc chuyển toàn bộ mô phỏng sang ECS, liệu một bản save tạo từ ba năm trước vẫn có thể được đọc thành **cùng những thực thể và giá trị có nghĩa**, mà không cần biết chúng từng nằm ở hàng, con trỏ hoặc chunk nào trong RAM hay không?
