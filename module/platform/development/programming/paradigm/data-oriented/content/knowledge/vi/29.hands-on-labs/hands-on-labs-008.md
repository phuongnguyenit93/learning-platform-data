# Thiết kế ECS nhỏ để cập nhật vị trí và vận tốc

> **Chương:** Bài thực hành  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Bài lab:** Xây dựng một ECS (*Entity–Component–System*) tối giản bằng TypeScript, cho phép tạo và hủy thực thể, gắn `Position`/`Velocity`, cập nhật vị trí theo thời gian và kiểm tra các bất biến về định danh, vòng đời, dữ liệu và hiệu năng.

## 1. Mục tiêu và sản phẩm sau buổi thực hành

Sau bài này, bạn sẽ tự tay xây dựng một chương trình có các khả năng sau:

1. Tạo entity bằng một handle gồm **index và generation**, không nhầm identity với vị trí lưu component.
2. Tạo hai component độc lập: `Position(x,y)` và `Velocity(vx,vy)`.
3. Lưu dữ liệu theo cột cho mỗi loại component, thay vì buộc mỗi entity có một object chứa tất cả trường.
4. Dùng sparse-to-dense mapping để truy cập component theo entity ID.
5. Thêm, thay thế, đọc và xóa từng component.
6. Xử lý structural changes bằng **swap-remove** và sửa mapping.
7. Viết Movement System chỉ xử lý giao của hai tập `Position ∩ Velocity`.
8. Cập nhật vị trí theo công thức `p(t+dt)=p(t)+v*dt`, không thay `Velocity`.
9. Giữ kết quả cập nhật nguyên tử ở phạm vi một lời gọi `step` nếu phát hiện non-finite output.
10. Xác định rõ `dt` và đơn vị dữ liệu, kiểm tra input ở boundary.
11. Ngăn stale handles truy cập một entity mới sau khi slot được tái sử dụng.
12. Chứng minh component store không chứa entity đã bị destroy.
13. Viết unit tests, property tests và fixture kiểm tra empty set, tail, overflow và swap-remove.
14. Tách **entity identity**, **component data** và **system behavior** để code dễ kiểm thử.
15. Quan sát sự khác biệt giữa SoA dạng các mảng `number[]` và SoA sử dụng typed arrays.
16. Đo benchmark trên workload đại diện trước khi chuyển sang SIMD, parallel jobs hay ECS archetypes.

**Sản phẩm:** Một file nguồn `src/ecs.ts`, một file demo `src/demo.ts` và một file kiểm thử `tests/ecs.test.ts`. Tất cả mã trong bài được cung cấp để người học dựng vào ba file đó; bài học không đòi bạn có engine/game framework riêng.

### 1.1. Phạm vi cố ý giới hạn

Ta xây ECS học tập nhỏ, chạy **tuần tự trong một JavaScript thread**, tập trung vào dữ liệu và tính đúng đắn. Chưa làm:

- Render 2D hoặc giao diện đồ họa.
- Collision, physics engine hoặc fixed-point simulation.
- Hệ thống scheduler chạy nhiều systems song song.
- Network sync, persistence, undo/redo hoặc distributed ECS.
- Tự động SIMD hóa hoặc chuyển toàn bộ dữ liệu sang `SharedArrayBuffer`.
- Archetype storage hoàn chỉnh có hàng chục loại component.

Những phần mở rộng đó được thảo luận sau khi phiên bản nhỏ chạy đúng.

### 1.2. Tiêu chí hoàn thành

| Tiêu chí | Điều kiện PASS |
| --- | --- |
| Tạo entity | Hai entity khác nhau có handle hợp lệ, có thể phân biệt |
| Vòng đời | Destroy làm handle cũ không hợp lệ kể cả sau slot reuse |
| Position/Velocity | Có thể có độc lập; chỉ entity sở hữu cả hai mới di chuyển |
| Công thức | `x' = x + vx*dt`; `y' = y + vy*dt` |
| Component index | Swap-remove không làm entity khác đọc nhầm component |
| Validation | Không chấp nhận NaN, Infinity, dt âm hoặc handle stale |
| Transaction trong `step` | Nếu một kết quả không hữu hạn, không entity nào được cập nhật |
| Query | Đếm đúng giao của hai tập component |
| Kiểm thử | Unit/property tests chạy không lỗi |
| Tái lập | Kết quả demo có thể kiểm tra bằng tính tay |
| Bảo trì | Entity, component store và movement tách nhiệm vụ |
| Hiệu năng | Có baseline và benchmark plan, không tự tuyên bố speedup |

## 2. Bài toán: cập nhật vị trí cho các thực thể đang chuyển động

Một simulation có các entity: người chơi, camera, cây, đạn và vật thể tĩnh. Không phải entity nào cũng cần vận tốc.

Giả sử:

| Entity | Position | Velocity | Có di chuyển trong Movement System? |
| --- | --- | --- | --- |
| E-A | (0, 0) | (2, −1) | Có |
| E-B | (10, 10) | Không có | Không |
| E-C | Không có | (1, 1) | Không |
| E-D | (−5, 2) | (0, 3) | Có |

Trong một lần gọi `step(0.5)`:

\[
x_{\mathrm{new}}=x_{\mathrm{old}}+v_x\,dt
\]

\[
y_{\mathrm{new}}=y_{\mathrm{old}}+v_y\,dt
\]

Ta nhận:

| Entity | Vị trí trước | Vị trí sau |
| --- | --- | --- |
| E-A | (0, 0) | (1, −0.5) |
| E-B | (10, 10) | (10, 10) |
| E-C | — | — |
| E-D | (−5, 2) | (−5, 3.5) |

System chỉ cập nhật **giao của hai tập component**:

\[
Q_{\mathrm{moving}}=
\{e\mid \operatorname{hasPosition}(e)\land
\operatorname{hasVelocity}(e)\}
\]

Số entities di chuyển bằng \(|Q_{\mathrm{moving}}|\), **không nhất thiết** bằng số entities còn sống hay tổng số Position components.

### 2.1. Quy ước đơn vị

Ta quy định:

- `x` và `y` dùng **mét**.
- `vx` và `vy` dùng **mét/giây**.
- `dt` dùng **giây**.
- `dt >= 0` và mọi giá trị truyền vào phải hữu hạn.
- `dt=0` hợp lệ: hệ thống không thay vị trí nhưng vẫn xác định được tập moving entities.
- Không tính acceleration, lực, collision hoặc wrapping.

Nếu đổi `dt` sang milliseconds mà không chuyển đổi đơn vị, kết quả sẽ sai gấp 1.000 lần. Đó là lỗi hợp đồng dữ liệu, không phải lỗi cấu trúc ECS.

### 2.2. Bất biến cần giữ sau mỗi operation

- Mọi component thuộc một entity còn sống.
- Một entity có **tối đa một** Position và một Velocity.
- Dense slot trong component store là index nội bộ, **không phải entity identity**.
- Entity handle cũ bị destroy không thể đọc component của entity tái dùng slot.
- `step(dt)` không tạo hoặc xóa entity/component.
- Số Position và Velocity components không đổi sau `step`.
- `step` chỉ đổi Position của entity có cả hai components.
- Velocity giữ nguyên qua `step`.
- Sau mọi swap-remove, sparse map và dense arrays phải nhất quán.
- Query/snapshot trả value độc lập, không cho caller sửa storage bằng một reference ngoài API.
- Nếu phép tính không cho finite output, lời gọi `step` từ chối trước khi commit bất kỳ Position nào.

## 3. Vì sao ECS phù hợp với bài toán này?

Một cách viết object-oriented quen thuộc:

```ts
class MovingObject {
  constructor(
    public x: number,
    public y: number,
    public vx: number,
    public vy: number
  ) {}

  update(dt: number): void {
    this.x += this.vx * dt;
    this.y += this.vy * dt;
  }
}

const objects: MovingObject[] = [];
for (const object of objects) {
  object.update(0.016);
}
```

Thiết kế này có thể hoàn toàn đủ cho project nhỏ. Tuy nhiên, khi entity có nhiều tổ hợp năng lực khác nhau và hàng trăm nghìn phần tử, nó có thể gặp một số vấn đề:

- Entity không di chuyển vẫn có thể phải chứa các field `vx/vy` không cần thiết, tùy mô hình class.
- Dữ liệu và logic cập nhật gắn chặt vào từng object.
- Một system cần Position của tất cả entities phải đi qua nhiều object/indirection.
- Thêm behavior mới dễ dẫn đến nhiều inheritance branches hoặc mutation rải rác.
- Khó kiểm soát đồng thời những systems đang ghi cùng một vùng dữ liệu.

ECS thay góc nhìn:

```text
Entity ID/handle    Components (data)           Systems (processing)
---------------     -----------------------      ------------------------
E-A ─────────────>  Position {x,y}               MovementSystem(dt)
    └─────────────>  Velocity {vx,vy}             → đọc Velocity
E-B ─────────────>  Position {x,y}               → cập nhật Position
E-C ─────────────>  Velocity {vx,vy}
E-D ─────────────>  Position {x,y}
    └─────────────>  Velocity {vx,vy}
```

**Entity là danh tính; component là dữ liệu; system là thuật toán chọn và xử lý dữ liệu.**

ECS không tự động nhanh hơn. Lợi ích thực tế phụ thuộc layout, cách query, locality, batch size, migration cost và workload. Lab này ưu tiên kiến trúc đúng, rồi mới đo.

## 4. Phân biệt Entity, Component và System

### 4.1. Entity: định danh, không mang trực tiếp Position

Ta chọn handle:

```ts
export type Entity = Readonly<{
  index: number;
  generation: number;
}>;
```

`index` định vị slot trong entity allocator; `generation` phân biệt nhiều đời entity có thể dùng lại cùng slot.

Ví dụ:

```text
T0: spawn A → { index: 2, generation: 1 }
T1: destroy A
T2: spawn B → { index: 2, generation: 2 }
```

Nếu chỉ lưu `index=2`, reference A cũ có thể truy cập B. Generation làm handle A không hợp lệ dù index bằng nhau.

**Lưu ý:** `index` của entity allocator khác `denseSlot` của Position/Velocity store; chúng có thể thay đổi độc lập.

### 4.2. Component: dữ liệu nhỏ, không tự ra lệnh cho World

```ts
export type Vec2 = Readonly<{
  x: number;
  y: number;
}>;

// Position và Velocity đều có hình dạng Vec2,
// nhưng ý nghĩa, đơn vị và quyền ghi khác nhau.
```

Trong hệ thống lớn có thể tạo branded types riêng để compiler không nhầm position với velocity. Ở lab nhỏ, tên method `setPosition`/`setVelocity` và hợp đồng đơn vị giúp phân biệt.

### 4.3. System: một pass tính toán

Movement System:

- Đọc Velocity.
- Đọc Position hiện tại.
- Tính Position mới theo dt.
- Ghi Position mới.
- Không spawn/destroy, không xóa component.
- Không sửa Velocity.
- Không cần biết render/serialization.

System này có thể được chạy ở mỗi frame hoặc mỗi simulation tick theo chính sách thời gian của ứng dụng.

### 4.4. Tách ranh giới sở hữu

```mermaid
flowchart TD
    A["Application / Demo"] --> B["World API"]
    B --> C["EntityManager: lifecycle + generation"]
    B --> D["SparseXY: Position"]
    B --> E["SparseXY: Velocity"]
    B --> F["Movement pass"]
    F --> D
    F --> E
    G["Tests / snapshots"] --> B
```

Ở mã mẫu, `World` đóng vai trò facade sở hữu entity allocator và component stores. Caller không được sửa trực tiếp mảng dense/sparse.

## 5. Chuẩn bị môi trường

Bài sử dụng TypeScript, runtime Node.js có hỗ trợ ES modules và một công cụ chạy TypeScript như `tsx`. Dùng phiên bản Node.js/TypeScript hiện hành đáp ứng project, thay vì phụ thuộc chính xác một phiên bản cũ.

Tạo project riêng trong máy học tập:

```text
ecs-movement-lab/
  package.json
  tsconfig.json
  src/
    ecs.ts
    demo.ts
  tests/
    ecs.test.ts
```

Trong terminal của **project ví dụ mà bạn tự tạo**, có thể chạy:

```bash
npm init -y
npm install --save-dev typescript tsx @types/node
```

Đặt `type: "module"` trong `package.json` và thêm scripts tương ứng:

```json
{
  "type": "module",
  "scripts": {
    "demo": "tsx src/demo.ts",
    "test": "node --import tsx --test tests/ecs.test.ts",
    "typecheck": "tsc --noEmit"
  }
}
```

Đây là **phần cấu hình cần bổ sung vào package.json hiện có**, không phải nội dung thay thế toàn bộ những field mà `npm init` đã tạo.

`tsconfig.json` tham khảo:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "types": ["node"],
    "skipLibCheck": true
  },
  "include": ["src/**/*.ts", "tests/**/*.ts"]
}
```

Trong ví dụ, import dùng đuôi `.ts`; trình chạy `tsx` hỗ trợ cú pháp này, còn `allowImportingTsExtensions` kết hợp `noEmit` cho phép TypeScript typecheck.

**Không cần cài ECS framework.** Ta tự viết những phần tối thiểu để quan sát data layout và invariants.

### 5.1. Cách sử dụng các khối code

Các phần 6–9 là **các đoạn nối tiếp của cùng file `src/ecs.ts`** theo thứ tự:

1. Khai báo Entity/Vec2 và utility validation.
2. `EntityManager`.
3. `SparseXY`.
4. `World`.

Sau đó, tạo `src/demo.ts` và `tests/ecs.test.ts` theo các phần tương ứng. Không copy hai lần cùng một class vào file.

### 5.2. Ghi baseline trước khi tối ưu

Chỉ cần `World` chạy tuần tự đúng, in ra kết quả tính tay và pass tests là đã hoàn thành phần chính. Không bắt đầu bằng SIMD hoặc phân luồng; các kỹ thuật đó tăng rủi ro trước khi có oracle đúng.

## 6. Bước 1 — Khai báo kiểu dữ liệu và kiểm tra runtime

**Tệp:** `src/ecs.ts` — phần mở đầu

```ts
export type Entity = Readonly<{
  index: number;
  generation: number;
}>;

export type Vec2 = Readonly<{
  x: number;
  y: number;
}>;

function assertFiniteVec2(x: number, y: number): void {
  if (!Number.isFinite(x) || !Number.isFinite(y)) {
    throw new RangeError("NON_FINITE_COMPONENT");
  }
}

function assertValidDt(dt: number): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }
}
```

### 6.1. Vì sao kiểm tra ở runtime?

TypeScript `number` bao gồm cả `NaN`, `Infinity` và số thực âm. Một network payload cũng có thể làm sai type khi caller cast `unknown as Vec2`.

Nếu không validate, Velocity có `NaN` có thể làm hỏng mọi cập nhật sau đó và khiến bug lan xa nguồn lỗi.

### 6.2. Vì sao chưa dùng Float32Array?

Một `number` JavaScript thường biểu diễn dưới dạng IEEE-754 binary64; `Float32Array` làm tròn về 32-bit. Lab ưu tiên bảo toàn giá trị trong miền hữu hạn trước. Sau khi có tests, ta có thể thử typed arrays để đo memory/locality.

### 6.3. Điều kiện đầu ra không hữu hạn

Ngay cả khi `x`, `vx` và `dt` đều hữu hạn, `vx*dt` có thể overflow thành `Infinity`. Do đó cần thêm kiểm tra **kết quả phép tính**, không chỉ input.

## 7. Bước 2 — EntityManager và generational handles

`EntityManager` cấp phát entities, xác minh handle và tái sử dụng các slot đã hủy.

**Tệp:** `src/ecs.ts` — viết tiếp sau bước 1

```ts
class EntityManager {
  private readonly generations: number[] = [];
  private readonly alive: boolean[] = [];
  private readonly free: number[] = [];

  private liveCount = 0;

  get size(): number {
    return this.liveCount;
  }

  get capacity(): number {
    return this.generations.length;
  }

  create(): Entity {
    const recycled = this.free.pop();

    if (recycled !== undefined) {
      this.alive[recycled] = true;
      this.liveCount++;

      return Object.freeze({
        index: recycled,
        generation: this.generations[recycled]
      });
    }

    const index = this.generations.length;

    if (!Number.isSafeInteger(index)) {
      throw new RangeError("ENTITY_CAPACITY_EXHAUSTED");
    }

    this.generations.push(1);
    this.alive.push(true);
    this.liveCount++;

    return Object.freeze({
      index,
      generation: 1
    });
  }

  isAlive(entity: Entity): boolean {
    return entity !== null &&
      typeof entity === "object" &&
      Number.isSafeInteger(entity.index) &&
      entity.index >= 0 &&
      Number.isSafeInteger(entity.generation) &&
      entity.generation >= 1 &&
      this.alive[entity.index] === true &&
      this.generations[entity.index] ===
        entity.generation;
  }

  requireAlive(entity: Entity): void {
    if (!this.isAlive(entity)) {
      throw new Error("STALE_ENTITY");
    }
  }

  handleForIndex(index: number): Entity | undefined {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      this.alive[index] !== true
    ) {
      return undefined;
    }

    return Object.freeze({
      index,
      generation: this.generations[index]
    });
  }

  destroy(entity: Entity): void {
    this.requireAlive(entity);

    const index = entity.index;
    this.alive[index] = false;
    this.liveCount--;

    // Không để generation quay vòng về một
    // giá trị cũ, gây hồi sinh stale handle.
    if (
      this.generations[index] <
      Number.MAX_SAFE_INTEGER
    ) {
      this.generations[index]++;
      this.free.push(index);
    }

    // Khi hết miền generation, slot này bị
    // "retire" vĩnh viễn, không tái sử dụng.
  }

  assertConsistency(): void {
    if (this.alive.length !== this.generations.length) {
      throw new Error("Invalid entity storage lengths");
    }

    let observedAlive = 0;

    for (let i = 0; i < this.alive.length; i++) {
      if (this.alive[i]) observedAlive++;

      if (
        !Number.isSafeInteger(this.generations[i]) ||
        this.generations[i] < 1
      ) {
        throw new Error("Invalid generation");
      }
    }

    if (observedAlive !== this.liveCount) {
      throw new Error("Wrong live entity count");
    }

    const seenFree = new Set<number>();

    for (const index of this.free) {
      if (
        !Number.isSafeInteger(index) ||
        index < 0 ||
        index >= this.alive.length ||
        this.alive[index] ||
        seenFree.has(index)
      ) {
        throw new Error("Corrupt free list");
      }
      seenFree.add(index);
    }
  }
}
```

### 7.1. Đọc từng bất biến

- `generations[index]` giữ generation hiện tại hoặc generation cuối trước khi slot retired.
- `alive[index]` cho biết slot có thuộc một entity đang sống không.
- `free` lưu index của những slot đã destroy và có thể reuse.
- `liveCount` đếm entities đang sống, không phải tổng slot đã cấp.
- Entity mới dùng slot recycled với **generation mới**, nên handle cũ không hợp lệ.
- Nếu generation đã đạt `Number.MAX_SAFE_INTEGER`, ta không tăng nữa và không đưa slot vào free list để tránh wraparound.

Đây là chính sách học tập để tránh hồi sinh handle; trong engine thật có thể dùng index/generation bit-width cố định, chiến lược retire, epoch hoặc allocator khác.

### 7.2. Ví dụ stale handle

```text
create()         => { index: 0, generation: 1 }  // A
destroy(A)       => slot 0 free, generation=2
create()         => { index: 0, generation: 2 }  // B
isAlive(A)       => false
isAlive(B)       => true
```

Ngay cả khi `A.index === B.index`, identity theo cặp `(index,generation)` khác nhau.

### 7.3. Tại sao không để caller tự tạo index?

Nếu API chỉ có `world.setPosition(5, x, y)` mà không kiểm generation, caller có thể vô tình sửa entity mới khi slot 5 được tái sử dụng. Để boundary public nhận `Entity` và kiểm tra `requireAlive`.

### 7.4. Có cần EntityManager phải enumerate entities?

Trong lab, `handleForIndex` phục vụ tạo snapshot và xác thực component store. Nó chỉ tạo handle cho index đang sống, không cấp phát entity mới.

## 8. Bước 3 — Component store với sparse-to-dense mapping

Mỗi component store sẽ giữ:

- `denseEntities[d]`: entity index của dense row d.
- `xs[d]` và `ys[d]`: dữ liệu cột tại d.
- `sparse[entityIndex]`: `denseSlot + 1`.
- Giá trị 0 trong sparse nghĩa là entity chưa có component này.

Dùng offset +1 để tránh nhầm slot 0 (hợp lệ) với “không có”.

### 8.1. Minh họa

```text
Entity indices:     0      1      2      3      4

denseEntities:     [4,     0,     3]
xs:                [10,   -2,     6]
ys:                [20,    1,     9]

sparse:            [2,     0,     0,     3,     1]
                    ^                       ^
          entity 0 ở dense 1      entity 4 ở dense 0

get(entityIndex=3):
  sparse[3]=3 -> dense slot=2
  denseEntities[2]=3 -> đúng
  x=6, y=9
```

Một entity không có Position vẫn có thể có Velocity trong store khác.

### 8.2. Một store cho dữ liệu hai chiều

**Tệp:** `src/ecs.ts` — viết tiếp sau `EntityManager`

```ts
class SparseXY {
  private readonly denseEntities: number[] = [];
  private readonly xs: number[] = [];
  private readonly ys: number[] = [];
  private readonly sparse: number[] = [];

  constructor(private readonly label: string) {}

  get size(): number {
    return this.denseEntities.length;
  }

  has(index: number): boolean {
    const slotPlusOne = this.sparse[index] ?? 0;

    return slotPlusOne > 0 &&
      this.denseEntities[slotPlusOne - 1] === index;
  }

  get(index: number): Vec2 | undefined {
    if (!this.has(index)) return undefined;

    const slot = this.sparse[index] - 1;

    // Trả object mới; không lộ arrays nội bộ.
    return Object.freeze({
      x: this.xs[slot],
      y: this.ys[slot]
    });
  }

  upsert(index: number, x: number, y: number): void {
    assertFiniteVec2(x, y);

    if (this.has(index)) {
      const slot = this.sparse[index] - 1;
      this.xs[slot] = x;
      this.ys[slot] = y;
      return;
    }

    const slot = this.denseEntities.length;

    this.denseEntities.push(index);
    this.xs.push(x);
    this.ys.push(y);
    this.sparse[index] = slot + 1;
  }

  replace(index: number, x: number, y: number): void {
    assertFiniteVec2(x, y);

    if (!this.has(index)) {
      throw new Error("MISSING_" + this.label);
    }

    const slot = this.sparse[index] - 1;
    this.xs[slot] = x;
    this.ys[slot] = y;
  }

  remove(index: number): boolean {
    if (!this.has(index)) return false;

    const slot = this.sparse[index] - 1;
    const last = this.denseEntities.length - 1;

    if (slot !== last) {
      // Đưa dense row cuối lên vị trí đã xóa.
      const movedEntity = this.denseEntities[last];

      this.denseEntities[slot] = movedEntity;
      this.xs[slot] = this.xs[last];
      this.ys[slot] = this.ys[last];

      // Mapping của entity bị chuyển phải sửa.
      this.sparse[movedEntity] = slot + 1;
    }

    this.denseEntities.pop();
    this.xs.pop();
    this.ys.pop();
    this.sparse[index] = 0;

    return true;
  }

  entityAtDense(slot: number): number {
    if (
      !Number.isSafeInteger(slot) ||
      slot < 0 ||
      slot >= this.size
    ) {
      throw new RangeError("INVALID_DENSE_SLOT");
    }

    return this.denseEntities[slot];
  }

  assertConsistency(
    isLiveIndex: (index: number) => boolean
  ): void {
    if (
      this.denseEntities.length !== this.xs.length ||
      this.denseEntities.length !== this.ys.length
    ) {
      throw new Error(this.label + ": column length mismatch");
    }

    const seen = new Set<number>();

    for (let d = 0; d < this.size; d++) {
      const index = this.denseEntities[d];

      if (
        !Number.isSafeInteger(index) ||
        index < 0 ||
        seen.has(index) ||
        !isLiveIndex(index) ||
        this.sparse[index] !== d + 1 ||
        !Number.isFinite(this.xs[d]) ||
        !Number.isFinite(this.ys[d])
      ) {
        throw new Error(this.label + ": corrupt dense mapping");
      }

      seen.add(index);
    }

    for (let index = 0; index < this.sparse.length; index++) {
      const slotPlusOne = this.sparse[index] ?? 0;

      if (slotPlusOne === 0) continue;

      if (
        !Number.isSafeInteger(slotPlusOne) ||
        slotPlusOne <= 0 ||
        slotPlusOne > this.size ||
        this.denseEntities[slotPlusOne - 1] !== index
      ) {
        throw new Error(this.label + ": corrupt sparse mapping");
      }
    }
  }
}
```

### 8.3. Tại sao dùng nhiều mảng thay vì Array of Objects?

`denseEntities`, `xs`, `ys` là ba cột tách biệt. Khi một system chỉ cần Position X của rất nhiều entities, nó có thể scan cột X mà không cần đọc những fields khác.

Trong demo, `number[]` của JavaScript **không bảo đảm** storage luôn là một buffer numeric compact giống `Float64Array`. Cấu trúc này là SoA ở mức logic để học cách ánh xạ/ownership. Sau khi đúng, có thể chuyển sang typed arrays để nghiên cứu locality.

### 8.4. Thêm mới và thay thế

- Nếu entity chưa có component, `upsert` tạo dense row mới.
- Nếu đã có, `upsert` chỉ đổi x/y tại đúng slot.
- `replace` chỉ được dùng khi component đã tồn tại, tránh vô tình thêm component trong Movement System.

Việc không tạo component mới trong `step` giúp bảo toàn component count.

### 8.5. Swap-remove diễn ra thế nào?

Trước:

```text
dense slot:      0        1        2
entity:          5        9        12
x:             100      200       300
sparse[5] = 1, sparse[9] = 2, sparse[12] = 3
```

Xóa entity 9:

```text
Chuyển row cuối (entity 12) vào slot 1:

dense slot:      0        1
entity:          5       12
x:             100      300
sparse[5] = 1, sparse[9] = 0, sparse[12] = 2
```

Nếu quên sửa `sparse[12]`, một lần đọc entity 12 sẽ định vị nhầm hoặc nhận lỗi. Kiểm thử không thể chỉ so tổng các x: lỗi có thể làm nhầm mapping ngay khi tổng còn giữ nguyên.

### 8.6. Chi phí thao tác (trung bình theo cấu trúc)

| Operation | Chi phí kỳ vọng | Ghi chú |
| --- | --- | --- |
| `has(index)` | O(1) | Sparse lookup |
| `get(index)` | O(1) | Trả value copy |
| `upsert(index)` | O(1) amortized | Mảng có thể grow |
| `remove(index)` | O(1) | Swap-remove, không giữ thứ tự |
| Iterate dense rows | O(component count) | Không cần scan mọi entity |
| Validate toàn store | O(capacity + component count) | Dành cho tests/debug |

Không dùng dense order làm thứ tự API ổn định: swap-remove có thể đảo vị trí bất kỳ của entity cuối.


## 9. Bước 4 — World API ghép các phần lại

`World` là boundary công khai của lab. Nó đảm nhận ba trách nhiệm:

1. Xác minh entity đang sống trước khi truy cập component.
2. Cho phép caller thêm/xóa/đọc Position và Velocity theo handle.
3. Thực thi Movement System, query và kiểm tra invariants.

`EntityManager` và `SparseXY` vẫn không cần được export.

### 9.1. Các kiểu dữ liệu cho query/snapshot

**Tệp:** `src/ecs.ts` — viết tiếp

```ts
export type MovingEntity = Readonly<{
  entity: Entity;
  position: Vec2;
  velocity: Vec2;
}>;

export type EntitySnapshot = Readonly<{
  entity: Entity;
  position: Vec2 | undefined;
  velocity: Vec2 | undefined;
}>;
```

`MovingEntity` là bản ghi phục vụ người gọi, không phải một con trỏ trực tiếp vào component store. Mọi `Vec2` trả về là object copy.

### 9.2. Định nghĩa World

**Tệp:** `src/ecs.ts` — viết tiếp ngay sau khai báo ở mục 9.1

```ts
export class World {
  private readonly entities = new EntityManager();
  private readonly positions = new SparseXY("POSITION");
  private readonly velocities = new SparseXY("VELOCITY");

  get entityCount(): number {
    return this.entities.size;
  }

  get positionCount(): number {
    return this.positions.size;
  }

  get velocityCount(): number {
    return this.velocities.size;
  }

  createEntity(): Entity {
    return this.entities.create();
  }

  isAlive(entity: Entity): boolean {
    return this.entities.isAlive(entity);
  }

  destroyEntity(entity: Entity): void {
    this.entities.requireAlive(entity);

    // Cleanup toàn bộ component trước khi trả slot.
    this.positions.remove(entity.index);
    this.velocities.remove(entity.index);
    this.entities.destroy(entity);
  }

  setPosition(
    entity: Entity,
    x: number,
    y: number
  ): void {
    this.entities.requireAlive(entity);
    this.positions.upsert(entity.index, x, y);
  }

  setVelocity(
    entity: Entity,
    vx: number,
    vy: number
  ): void {
    this.entities.requireAlive(entity);
    this.velocities.upsert(entity.index, vx, vy);
  }

  getPosition(entity: Entity): Vec2 | undefined {
    this.entities.requireAlive(entity);
    return this.positions.get(entity.index);
  }

  getVelocity(entity: Entity): Vec2 | undefined {
    this.entities.requireAlive(entity);
    return this.velocities.get(entity.index);
  }

  removePosition(entity: Entity): boolean {
    this.entities.requireAlive(entity);
    return this.positions.remove(entity.index);
  }

  removeVelocity(entity: Entity): boolean {
    this.entities.requireAlive(entity);
    return this.velocities.remove(entity.index);
  }

  queryMoving(): MovingEntity[] {
    const driver =
      this.positions.size <= this.velocities.size
        ? this.positions
        : this.velocities;

    const result: MovingEntity[] = [];

    for (let d = 0; d < driver.size; d++) {
      const index = driver.entityAtDense(d);
      const position = this.positions.get(index);
      const velocity = this.velocities.get(index);

      if (position === undefined ||
          velocity === undefined) {
        continue;
      }

      const entity = this.entities.handleForIndex(index);

      if (entity === undefined) {
        throw new Error("ORPHAN_COMPONENT");
      }

      result.push(Object.freeze({
        entity,
        position,
        velocity
      }));
    }

    return result;
  }

  step(dt: number): number {
    assertValidDt(dt);

    const driver =
      this.positions.size <= this.velocities.size
        ? this.positions
        : this.velocities;

    // Pha 1: chỉ tính. Chưa thay đổi Position.
    const pending: Array<{
      index: number;
      x: number;
      y: number;
    }> = [];

    for (let d = 0; d < driver.size; d++) {
      const index = driver.entityAtDense(d);
      const position = this.positions.get(index);
      const velocity = this.velocities.get(index);

      if (position === undefined ||
          velocity === undefined) {
        continue;
      }

      const x = position.x + velocity.x * dt;
      const y = position.y + velocity.y * dt;

      if (!Number.isFinite(x) || !Number.isFinite(y)) {
        throw new RangeError("NON_FINITE_POSITION");
      }

      pending.push({ index, x, y });
    }

    // Pha 2: commit sau khi TẤT CẢ phép tính hợp lệ.
    for (const update of pending) {
      this.positions.replace(
        update.index,
        update.x,
        update.y
      );
    }

    return pending.length;
  }

  snapshot(): EntitySnapshot[] {
    const result: EntitySnapshot[] = [];

    // Index tăng dần để snapshot có thứ tự
    // ổn định theo allocator, không theo dense slot.
    for (let i = 0; i < this.entities.capacity; i++) {
      const entity = this.entities.handleForIndex(i);

      if (entity === undefined) continue;

      result.push(Object.freeze({
        entity,
        position: this.positions.get(i),
        velocity: this.velocities.get(i)
      }));
    }

    return result;
  }

  assertConsistency(): void {
    this.entities.assertConsistency();

    const isLiveIndex = (index: number) =>
      this.entities.handleForIndex(index) !== undefined;

    this.positions.assertConsistency(isLiveIndex);
    this.velocities.assertConsistency(isLiveIndex);
  }
}
```

### 9.3. Tại sao chọn store nhỏ hơn để query?

Một entity thuộc tập giao khi có **cả Position lẫn Velocity**. Giả sử:

- Position có 100.000 entities.
- Velocity có 500 entities.
- Chỉ 300 entities có cả hai.

Duyệt 500 Velocity rows rồi kiểm tra Position có thể tiết kiệm hơn duyệt 100.000 Position rows.

Với `P` là số Position, `V` là số Velocity:

\[
T_{\mathrm{query}}\in O(\min(P,V))
\]

khi `has/get` của store có chi phí O(1) trung bình và metadata đã nhất quán. Đó là lý do `World` chọn driver có kích thước nhỏ hơn.

Tối ưu này không thay **tập kết quả**, nhưng có thể làm thay thứ tự iteration. Trong lab, `queryMoving()` **không hứa thứ tự cụ thể**. Nếu một API yêu cầu ổn định, hãy sắp xếp theo entity index/generation hoặc nguồn thứ tự được công bố tại boundary, với chi phí bổ sung.

### 9.4. Vì sao Movement System có hai pha?

Code nhanh hơn có thể viết trực tiếp:

```ts
// Minh họa rủi ro, KHÔNG phải code trong World:
for (const moving of world.queryMoving()) {
  const x = moving.position.x +
    moving.velocity.x * dt;

  world.setPosition(
    moving.entity, x, moving.position.y
  );
}
```

Nếu entity thứ 100 có kết quả Infinity, 99 entities trước đã bị sửa. Với hợp đồng `step` **all-or-nothing** của lab, đó là lỗi.

Phiên bản trong `World.step`:

1. Tính và validate tất cả output.
2. Nếu gặp non-finite, ném lỗi trước khi commit.
3. Nếu mọi output hợp lệ, ghi từng Position.
4. Trả số entities được cập nhật.

Việc stage toàn bộ tạo một mảng `pending` O(số moving entities) và allocations. Đây là **đánh đổi correctness với memory**. Với game engine thật, có thể dùng scratch buffers tái sử dụng có ownership rõ, double buffering, hoặc công bố semantics khác nếu không cần atomic step.

### 9.5. Điều kiện để hai pha commit là an toàn

Trong demo:

- `World.step` chạy synchronous.
- `pending` và stores là private.
- Không có callback ngoài có thể mutate World giữa hai pha.
- `replace` không grow array khi component đã tồn tại.
- Input finite và output đã được validate.
- Không có đồng thời một worker khác ghi storage.

Nếu đưa world sang multi-threading hoặc cho systems gọi callback giữa các pha, cần lock/epoch/transaction hoặc command-buffer/barrier; không thể chỉ dựa vào “hai vòng for” để bảo đảm atomicity.

### 9.6. Vì sao snapshot không expose sparse/dense?

`World.snapshot()` là định dạng đọc cho demo/debugging. Nó trả `{entity, position, velocity}` theo entity index, giữ undefined cho component thiếu. Caller không nhận `denseSlot` và không thể sửa `xs/ys` qua snapshot.

Trong API production, có thể dùng iterator không copy hoặc read-only views có lifetime; nhưng phải ghi hợp đồng aliasing và invalidate khi structural changes. Lab cố tình chọn snapshot an toàn, dễ test.

## 10. Bước 5 — Chạy demo có kết quả tính tay

**Tệp:** `src/demo.ts`

```ts
import { World } from "./ecs.ts";

const world = new World();

// A: có cả Position và Velocity.
const a = world.createEntity();
world.setPosition(a, 0, 0);
world.setVelocity(a, 2, -1);

// B: có Position nhưng đang đứng yên.
const b = world.createEntity();
world.setPosition(b, 10, 10);

// C: chỉ có Velocity, chưa có Position.
const c = world.createEntity();
world.setVelocity(c, 1, 1);

// D: có cả hai components.
const d = world.createEntity();
world.setPosition(d, -5, 2);
world.setVelocity(d, 0, 3);

console.log("Before:", world.snapshot());
console.log("Moving:", world.queryMoving().length);
console.log("Updated:", world.step(0.5));

console.log("A:", world.getPosition(a));
console.log("B:", world.getPosition(b));
console.log("C:", world.getPosition(c));
console.log("D:", world.getPosition(d));

world.assertConsistency();

// B được gắn Velocity; từ frame sau mới di chuyển.
world.setVelocity(b, -2, 0);
console.log("Updated next:", world.step(1));

console.log("A after 1 more second:", world.getPosition(a));
console.log("B after 1 more second:", world.getPosition(b));
console.log("D after 1 more second:", world.getPosition(d));

// A vẫn có Position nhưng sẽ ngừng di chuyển.
world.removeVelocity(a);
console.log("Updated after stopping A:", world.step(1));

console.log("A stopped:", world.getPosition(a));
console.log("B moving:", world.getPosition(b));
console.log("D moving:", world.getPosition(d));

world.destroyEntity(d);
const e = world.createEntity();

console.log("D alive?", world.isAlive(d));
console.log("E:", e);
console.log("E position before attach:", world.getPosition(e));

world.assertConsistency();
console.log("After lifecycle changes:", world.snapshot());
```

Chạy tại project lab:

```bash
npm run demo
```

### 10.1. Kết quả cốt lõi phải quan sát

Ngay sau `step(0.5)`:

```text
Moving: 2
Updated: 2

A: { x: 1, y: -0.5 }
B: { x: 10, y: 10 }
C: undefined
D: { x: -5, y: 3.5 }
```

Sau `world.setVelocity(b,-2,0)` rồi `step(1)`:

```text
Updated next: 3

A after 1 more second: { x: 3, y: -1.5 }
B after 1 more second: { x: 8, y: 10 }
D after 1 more second: { x: -5, y: 6.5 }
```

Sau `removeVelocity(a)` và `step(1)`:

```text
Updated after stopping A: 2

A stopped: { x: 3, y: -1.5 }
B moving: { x: 6, y: 10 }
D moving: { x: -5, y: 9.5 }
```

`World.destroyEntity(d)` phải làm `isAlive(d) === false`. Với chính trình tự demo này, `createEntity()` ngay sau đó sẽ reuse slot của D và nhận generation mới. E **không** thừa kế Position/Velocity của D.

### 10.2. Tự tính tay trước khi chạy

Với A:

\[
x'=0+2\cdot 0.5=1
\]

\[
y'=0+(-1)\cdot0.5=-0.5
\]

Với D:

\[
x'=-5+0\cdot0.5=-5
\]

\[
y'=2+3\cdot0.5=3.5
\]

B không có Velocity. C không có Position. Do đó cả hai không phải moving entities trong frame đầu.

### 10.3. Tìm hiểu query bằng cách thay cấu hình

Hãy thử:

- Gỡ Velocity khỏi D, query còn mấy entity?
- Thêm Position cho C, query tăng bao nhiêu?
- Xóa Position của A nhưng giữ Velocity, A còn được di chuyển không?
- Sau khi destroy B, có còn Position/Velocity của B trong store không?
- Gọi `world.step(0)` có thay dữ liệu nào không?

Dự đoán kết quả bằng giao của hai tập trước khi chạy.

## 11. Bước 6 — Xây bộ kiểm thử tự động

**Tệp:** `tests/ecs.test.ts`

Phần này dùng `node:test` và `node:assert/strict`. Để hoàn chỉnh file, đặt khối import và các tests bên dưới theo thứ tự. Mỗi test tạo `World` riêng, tránh trạng thái dùng chung.

### 11.1. Test công thức chuyển động

```ts
import test from "node:test";
import assert from "node:assert/strict";
import { World } from "../src/ecs.ts";

test("moves entity with Position and Velocity", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 1, 2);
  world.setVelocity(e, 4, -2);

  const updated = world.step(0.5);

  assert.equal(updated, 1);
  assert.deepEqual(world.getPosition(e), {
    x: 3,
    y: 1
  });
  assert.deepEqual(world.getVelocity(e), {
    x: 4,
    y: -2
  });

  assert.equal(world.entityCount, 1);
  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  world.assertConsistency();
});
```

Tính tay: \((1,2)+(4,-2)\times0.5=(3,1)\).

### 11.2. Test entity thiếu component

```ts
test("does not move incomplete entities", () => {
  const world = new World();

  const onlyPosition = world.createEntity();
  world.setPosition(onlyPosition, 10, 20);

  const onlyVelocity = world.createEntity();
  world.setVelocity(onlyVelocity, 3, 4);

  const empty = world.createEntity();

  assert.equal(world.queryMoving().length, 0);
  assert.equal(world.step(1), 0);
  assert.deepEqual(world.getPosition(onlyPosition), {
    x: 10,
    y: 20
  });
  assert.equal(world.getPosition(onlyVelocity), undefined);
  assert.equal(world.getPosition(empty), undefined);

  assert.equal(world.entityCount, 3);
  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  world.assertConsistency();
});
```

Đây là test quan trọng: số entities còn sống hoặc có Position không được dùng thay số moving entities.

### 11.3. Test đường query chọn store nhỏ hơn

```ts
test("query works when Velocity set is smaller", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 1, 0);
  world.setPosition(b, 2, 0);
  world.setPosition(c, 3, 0);
  world.setVelocity(c, 10, 0);

  assert.equal(world.positionCount, 3);
  assert.equal(world.velocityCount, 1);
  assert.equal(world.queryMoving().length, 1);
  assert.equal(world.step(2), 1);

  assert.deepEqual(world.getPosition(a), { x: 1, y: 0 });
  assert.deepEqual(world.getPosition(b), { x: 2, y: 0 });
  assert.deepEqual(world.getPosition(c), { x: 23, y: 0 });
});
```

### 11.4. Test chiều ngược lại: Position nhỏ hơn

```ts
test("query works when Position set is smaller", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setVelocity(a, 1, 0);
  world.setVelocity(b, 2, 0);
  world.setVelocity(c, 3, 0);
  world.setPosition(b, 10, 10);

  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 3);
  assert.equal(world.step(3), 1);

  assert.deepEqual(world.getPosition(b), {
    x: 16,
    y: 10
  });
});
```

Hai test ở mục 11.3–11.4 buộc implementation phải xử lý giao các stores đúng dù chọn driver nào.

### 11.5. Test thay thế component không tăng count

```ts
test("upsert replaces instead of duplicating", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 1, 2);
  world.setPosition(e, 5, 6);

  world.setVelocity(e, 1, 1);
  world.setVelocity(e, -2, 3);

  assert.equal(world.positionCount, 1);
  assert.equal(world.velocityCount, 1);
  assert.deepEqual(world.getPosition(e), { x: 5, y: 6 });
  assert.deepEqual(world.getVelocity(e), { x: -2, y: 3 });

  assert.equal(world.step(1), 1);
  assert.deepEqual(world.getPosition(e), { x: 3, y: 9 });
  world.assertConsistency();
});
```

### 11.6. Test `dt=0` và input invalid

```ts
test("rejects invalid dt and preserves state", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 2, 4);
  world.setVelocity(e, 3, 5);

  assert.equal(world.step(0), 1);
  assert.deepEqual(world.getPosition(e), { x: 2, y: 4 });

  for (const dt of [-1, NaN, Infinity, -Infinity]) {
    assert.throws(
      () => world.step(dt),
      { name: "RangeError", message: "INVALID_DT" }
    );
  }

  assert.deepEqual(world.getPosition(e), { x: 2, y: 4 });
});
```

### 11.7. Test không cho non-finite components

```ts
test("rejects non-finite component values", () => {
  const world = new World();
  const e = world.createEntity();

  assert.throws(
    () => world.setPosition(e, NaN, 0),
    { name: "RangeError", message: "NON_FINITE_COMPONENT" }
  );

  assert.throws(
    () => world.setVelocity(e, Infinity, 0),
    { name: "RangeError", message: "NON_FINITE_COMPONENT" }
  );

  assert.equal(world.positionCount, 0);
  assert.equal(world.velocityCount, 0);
});
```

### 11.8. Test không commit nửa chừng khi một entity overflow

```ts
test("step is all-or-nothing on non-finite output", () => {
  const world = new World();

  const first = world.createEntity();
  const second = world.createEntity();

  world.setPosition(first, 1, 1);
  world.setVelocity(first, 1, 1);

  world.setPosition(second, 0, 0);
  world.setVelocity(second, Number.MAX_VALUE, 0);

  // 2 * Number.MAX_VALUE -> Infinity.
  assert.throws(
    () => world.step(2),
    { name: "RangeError", message: "NON_FINITE_POSITION" }
  );

  // First được tính trước nhưng CHƯA commit.
  assert.deepEqual(world.getPosition(first), {
    x: 1,
    y: 1
  });
  assert.deepEqual(world.getPosition(second), {
    x: 0,
    y: 0
  });
  world.assertConsistency();
});
```

Nếu `World.step` ghi Position ngay trong vòng duyệt, test này sẽ bắt lỗi vì entity đầu tiên đã di chuyển dù entity thứ hai overflow.

### 11.9. Test snapshot là value tách biệt

```ts
test("read snapshots are not mutable store aliases", () => {
  const world = new World();
  const e = world.createEntity();

  world.setPosition(e, 10, 20);
  world.setVelocity(e, 2, 0);

  const oldPosition = world.getPosition(e);
  const oldSnapshot = world.snapshot();

  assert.deepEqual(oldPosition, { x: 10, y: 20 });

  world.step(1);

  assert.deepEqual(oldPosition, { x: 10, y: 20 });
  assert.deepEqual(oldSnapshot[0].position, {
    x: 10,
    y: 20
  });
  assert.deepEqual(world.getPosition(e), {
    x: 12,
    y: 20
  });
});
```

### 11.10. Test entity generation và cleanup

```ts
test("stale entity handle cannot access reused slot", () => {
  const world = new World();
  const a = world.createEntity();

  world.setPosition(a, 10, 20);
  world.setVelocity(a, 1, 1);

  world.destroyEntity(a);
  assert.equal(world.isAlive(a), false);
  assert.equal(world.entityCount, 0);
  assert.equal(world.positionCount, 0);
  assert.equal(world.velocityCount, 0);

  const b = world.createEntity();

  assert.equal(b.index, a.index);
  assert.notEqual(b.generation, a.generation);
  assert.equal(world.isAlive(b), true);
  assert.equal(world.getPosition(b), undefined);
  assert.equal(world.getVelocity(b), undefined);

  assert.throws(
    () => world.getPosition(a),
    { message: "STALE_ENTITY" }
  );
  assert.throws(
    () => world.setVelocity(a, 9, 9),
    { message: "STALE_ENTITY" }
  );

  world.assertConsistency();
});
```

### 11.11. Test swap-remove không làm lệch mapping

```ts
test("swap-remove preserves components by entity ID", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 100, 1);
  world.setPosition(b, 200, 2);
  world.setPosition(c, 300, 3);

  world.setVelocity(a, 1, 0);
  world.setVelocity(b, 10, 0);
  world.setVelocity(c, -2, 0);

  // B ở dense slot giữa; xóa B sẽ move row của C.
  assert.equal(world.removePosition(b), true);
  assert.equal(world.removePosition(b), false);

  assert.deepEqual(world.getPosition(a), { x: 100, y: 1 });
  assert.equal(world.getPosition(b), undefined);
  assert.deepEqual(world.getPosition(c), { x: 300, y: 3 });

  assert.equal(world.positionCount, 2);
  assert.equal(world.step(1), 2);

  assert.deepEqual(world.getPosition(a), { x: 101, y: 1 });
  assert.deepEqual(world.getPosition(c), { x: 298, y: 3 });
  world.assertConsistency();
});
```

### 11.12. Test destroy entity không làm hỏng entity khác

```ts
test("destroying one entity preserves surviving rows", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  for (const [entity, x] of [
    [a, 10], [b, 20], [c, 30]
  ] as const) {
    world.setPosition(entity, x, 0);
    world.setVelocity(entity, 2, 0);
  }

  world.destroyEntity(b);

  assert.equal(world.entityCount, 2);
  assert.equal(world.positionCount, 2);
  assert.equal(world.velocityCount, 2);
  assert.equal(world.step(1), 2);

  assert.deepEqual(world.getPosition(a), { x: 12, y: 0 });
  assert.deepEqual(world.getPosition(c), { x: 32, y: 0 });
  assert.equal(world.isAlive(b), false);
  world.assertConsistency();
});
```

### 11.13. Test count của query và snapshot

```ts
test("query and snapshots use live entities only", () => {
  const world = new World();

  const a = world.createEntity();
  const b = world.createEntity();
  const c = world.createEntity();

  world.setPosition(a, 1, 0);
  world.setVelocity(a, 1, 0);
  world.setPosition(b, 2, 0);
  world.setVelocity(c, 2, 0);

  assert.equal(world.entityCount, 3);
  assert.equal(world.positionCount, 2);
  assert.equal(world.velocityCount, 2);
  assert.equal(world.queryMoving().length, 1);
  assert.equal(world.snapshot().length, 3);

  world.destroyEntity(a);

  assert.equal(world.entityCount, 2);
  assert.equal(world.queryMoving().length, 0);
  assert.equal(world.snapshot().length, 2);
  world.assertConsistency();
});
```

### 11.14. Chạy các kiểm thử hiện tại

```bash
npm test
npm run typecheck
```

Điều kiện thành công là mọi assertions pass. Nếu một test fail, đọc output và đối chiếu invariant đang bị phá. Đừng sửa expected value để test xanh khi công thức/hợp đồng trong bài vẫn giữ nguyên.


## 12. Bước 7 — Property-based và mô hình tham chiếu

Unit tests có kết quả tính tay là nền tảng. Để tìm lỗi mapping xuất hiện sau nhiều thao tác create/add/remove/destroy, ta dùng một mô hình tham chiếu **đơn giản hơn ECS**: `Map` theo khóa `index:generation`.

### 12.1. Mô hình không sử dụng sparse-set

**Tệp:** `tests/ecs.test.ts` — viết tiếp sau các test ở mục 11

```ts
type RefVec = Readonly<{ x: number; y: number }>;

type RefRow = {
  index: number;
  generation: number;
  position: RefVec | undefined;
  velocity: RefVec | undefined;
};

function refKey(
  entity: Readonly<{
    index: number;
    generation: number;
  }>
): string {
  return entity.index + ":" + entity.generation;
}

function referenceAdvance(
  rows: Map<string, RefRow>,
  dt: number
): number {
  let updated = 0;

  for (const row of rows.values()) {
    if (
      row.position === undefined ||
      row.velocity === undefined
    ) {
      continue;
    }

    const x = row.position.x + row.velocity.x * dt;
    const y = row.position.y + row.velocity.y * dt;

    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Reference overflow");
    }

    row.position = { x, y };
    updated++;
  }

  return updated;
}

function assertWorldMatchesReference(
  world: World,
  reference: Map<string, RefRow>
): void {
  const actual = world.snapshot();
  const observed = new Set<string>();

  assert.equal(world.entityCount, reference.size);
  assert.equal(actual.length, reference.size);

  for (const value of actual) {
    const key = refKey(value.entity);

    assert.equal(observed.has(key), false);
    observed.add(key);

    const expected = reference.get(key);

    if (expected === undefined) {
      throw new Error("Unexpected entity " + key);
    }

    assert.deepEqual(value.position, expected.position);
    assert.deepEqual(value.velocity, expected.velocity);
  }

  assert.equal(observed.size, reference.size);
  world.assertConsistency();
}
```

Nếu `SparseXY` làm lệch entity→dense mapping, model dùng Map có thể bắt lỗi ngay cả khi tổng số components không thay đổi.

### 12.2. Bộ sinh dữ liệu có seed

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

function randomInt(
  random: () => number,
  min: number,
  max: number
): number {
  return min + Math.floor(
    random() * (max - min + 1)
  );
}
```

Generator này dùng để **tái hiện fixtures**, không dùng cho cryptography. Ghi seed và chuỗi thao tác khi tìm thấy lỗi.

### 12.3. Sinh chuỗi thao tác rồi đối chiếu

```ts
test("randomized operations preserve ECS invariants", () => {
  for (let seed = 0; seed < 30; seed++) {
    const random = seededRandom(seed);
    const world = new World();
    const reference = new Map<string, RefRow>();

    const live: Array<{
      index: number;
      generation: number;
    }> = [];

    for (let i = 0; i < 150; i++) {
      const action = randomInt(random, 0, 6);

      if (live.length === 0 || action === 0) {
        const entity = world.createEntity();

        live.push(entity);
        reference.set(refKey(entity), {
          index: entity.index,
          generation: entity.generation,
          position: undefined,
          velocity: undefined
        });

        assertWorldMatchesReference(world, reference);
        continue;
      }

      const chosen = live[
        randomInt(random, 0, live.length - 1)
      ];

      const row = reference.get(refKey(chosen));

      if (row === undefined) {
        throw new Error("Broken reference generator");
      }

      if (action === 1) {
        const x = randomInt(random, -50, 50);
        const y = randomInt(random, -50, 50);

        world.setPosition(chosen, x, y);
        row.position = { x, y };
      } else if (action === 2) {
        const vx = randomInt(random, -5, 5);
        const vy = randomInt(random, -5, 5);

        world.setVelocity(chosen, vx, vy);
        row.velocity = { x: vx, y: vy };
      } else if (action === 3) {
        world.removePosition(chosen);
        row.position = undefined;
      } else if (action === 4) {
        world.removeVelocity(chosen);
        row.velocity = undefined;
      } else if (action === 5) {
        const expected = referenceAdvance(
          reference, 0.5
        );
        const actual = world.step(0.5);

        assert.equal(actual, expected);
      } else {
        world.destroyEntity(chosen);
        reference.delete(refKey(chosen));

        const at = live.findIndex(
          (e) => refKey(e) === refKey(chosen)
        );

        if (at < 0) {
          throw new Error("Broken live set");
        }

        live.splice(at, 1);
        assert.equal(world.isAlive(chosen), false);
      }

      assertWorldMatchesReference(world, reference);
    }
  }
});
```

Test sinh 30 × 150 operations với create/destroy, gắn/xóa component và step. Nó vẫn không bao phủ mọi trạng thái hay concurrency; hãy bổ sung riêng các cases overflow, stale handle, structural changes khi system chạy và numeric precision.

### 12.4. Các thuộc tính cần chú ý

- **Conservation:** `snapshot().length === entityCount`.
- **Uniqueness:** không có hai snapshot rows cùng `index:generation`.
- **Component ownership:** component chỉ nằm trên entity còn sống.
- **Position update:** nếu có Position và Velocity thì mỗi step thay Position theo đúng công thức.
- **No implicit component:** nếu thiếu một component, `step` không tự tạo nó.
- **No cross-entity alias:** xóa/swap một row không đổi component entity khác.
- **Stale invalidation:** handle cũ luôn bị từ chối.
- **Snapshot isolation:** giá trị đã đọc không thay đổi khi World mutation tiếp theo xảy ra.
- **Atomic failure:** phép tính non-finite không commit Position nào.

### 12.5. Đọc kết quả test

Khi test fail ở seed N, tái chạy chỉ seed đó và log lịch operations trong môi trường phát triển; không thay implementation và oracle cùng lúc để làm test xanh. Nếu hai mô hình dùng chung phép tính sai hoặc cùng hiểu sai hợp đồng, bổ sung fixture độc lập tính tay từ mục 2.

## 13. Bước 8 — Đánh giá độ phức tạp

Đặt:

- `E`: số entity còn sống.
- `P`: số entity có Position.
- `V`: số entity có Velocity.
- `M`: số entity có cả Position và Velocity, `M ≤ min(P,V)`.

| Operation | Thời gian kỳ vọng | Ghi chú |
| --- | --- | --- |
| Create entity | O(1) amortized | Grow allocator hoặc reuse free list |
| Destroy entity | O(1) amortized | Xóa tối đa hai component stores |
| Add/set component | O(1) amortized | Append hoặc replace dense row |
| Get component | O(1) | Sparse index và snapshot copy |
| Remove component | O(1) | Swap-remove; không giữ dense order |
| Query moving | O(min(P,V)) | Duyệt store nhỏ hơn, tra store còn lại |
| Step | O(min(P,V)) | O(M) pending updates |
| Snapshot | O(capacity + E) | Duyệt slot lịch sử |
| Assert consistency | O(capacity + P + V) | Dùng cho tests/debug |

### 13.1. Vì sao `step` vẫn cấp phát?

Ta giữ một mảng `pending` để có semantics **all-or-nothing** khi phép tính overflow. Đây là chi phí O(M) về bộ nhớ tạm; `get` còn tạo object `Vec2`.

Một version trong engine có thể tính vào scratch typed arrays được tái sử dụng hoặc double buffer, nhưng cần ownership và lifecycle tests. Không âm thầm bỏ validation/staging để lấy speedup nếu hợp đồng vẫn yêu cầu nguyên tử.

### 13.2. Sparse array có thể mở rộng theo entity index cao

`SparseXY.sparse` được gán tại `entity.index`; độ dài có thể theo index lớn nhất đã từng gắn component, không chỉ số active components. Với số lượng entity churn lớn, đây là một tradeoff memory.

Production có thể dùng paged sparse arrays, sparse maps hoặc allocator/compaction khác. Không chọn trước khi có profile và memory budget.

### 13.3. Query dựa trên giao tập hợp

Nếu `P=100.000` và `V=200`, việc duyệt Velocity 200 rows thay vì Position 100.000 rows có thể giảm số lần lookup. Nhưng locality, JS array representation và đối tượng tạm vẫn ảnh hưởng. Hãy đo với số liệu thay vì khẳng định độ phức tạp quyết định mọi thứ.

## 14. Bước 9 — Benchmark có so sánh tương đương

ECS không tự động nhanh hơn một mảng object. Bench phải so **cùng công việc** với cùng input và cùng numeric/error semantics.

### 14.1. AoS reference cho workload tất cả đều chuyển động

```ts
type MovingObject = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function stepAoS(
  objects: MovingObject[],
  dt: number
): number {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  const pending: Array<{ x: number; y: number }> = [];

  for (const obj of objects) {
    const x = obj.x + obj.vx * dt;
    const y = obj.y + obj.vy * dt;

    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new RangeError("NON_FINITE_POSITION");
    }

    pending.push({ x, y });
  }

  for (let i = 0; i < objects.length; i++) {
    objects[i].x = pending[i].x;
    objects[i].y = pending[i].y;
  }

  return objects.length;
}
```

Baseline cũng stage toàn bộ output trước commit. Tuy nhiên, nó không có optional components, generational handles hoặc query overhead. Vì vậy đây chỉ là benchmark một subset **mọi entity đều moving**, không chứng minh toàn bộ ECS nhanh hay chậm.

### 14.2. Những phạm vi đo cần phân biệt

| Phạm vi | Tính vào elapsed time | Phù hợp câu hỏi |
| --- | --- | --- |
| Kernel-only | Tính Position sau khi đã có dữ liệu | Layout/vòng lặp nhanh hơn? |
| World-step | Query + tính + staging + commit | Movement System có cost bao nhiêu? |
| Boundary-inclusive | Spawn, attach, pack/unpack, snapshot | Representation nào hợp workload? |
| End-to-end | Parse → simulate → serialize/render/commit | User-facing latency có cải thiện? |

Nếu một API nhận JSON và chỉ step một lần rồi trả JSON, chi phí tạo World có thể chiếm phần lớn. Với game loop chạy hàng nghìn frames trên cùng ECS, chi phí setup được amortize.

### 14.3. Một script benchmark tùy chọn

Nếu muốn thực nghiệm, tạo `src/benchmark.ts` riêng trong project lab. Các đoạn tiếp theo của mục 14 tạo thành **một file** khi đặt theo thứ tự.

```ts
import { performance } from "node:perf_hooks";
import { World, type Entity } from "./ecs.ts";

type ObjectRow = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

function fixture(n: number): ObjectRow[] {
  return Array.from({ length: n }, (_, i) => ({
    x: i * 0.01,
    y: i * 0.02,
    vx: (i % 7) * 0.1,
    vy: -(i % 5) * 0.1
  }));
}

function createWorld(rows: readonly ObjectRow[]) {
  const world = new World();
  const handles: Entity[] = [];

  for (const row of rows) {
    const e = world.createEntity();
    world.setPosition(e, row.x, row.y);
    world.setVelocity(e, row.vx, row.vy);
    handles.push(e);
  }

  return { world, handles };
}
```

Thêm bản `stepAoS` vào file `benchmark.ts` một lần; có thể copy đúng hàm ở mục 14.1 hoặc chuyển sang module được import.

```ts
function measure(
  name: string,
  n: number,
  frames: number,
  dt: number,
  mode: "aos" | "ecs"
) {
  const input = fixture(n);
  const aos = input.map((item) => ({ ...item }));
  const { world, handles } = createWorld(input);

  const started = performance.now();
  let updatedTotal = 0;

  for (let i = 0; i < frames; i++) {
    updatedTotal += mode === "aos"
      ? stepAoS(aos, dt)
      : world.step(dt);
  }

  const elapsedMs = performance.now() - started;

  // Hoàn tất bên chưa chạy, ngoài vùng đo.
  if (mode === "aos") {
    for (let i = 0; i < frames; i++) world.step(dt);
  } else {
    for (let i = 0; i < frames; i++) stepAoS(aos, dt);
  }

  // Correctness comparison theo identity/order fixture.
  for (let i = 0; i < n; i++) {
    const result = world.getPosition(handles[i]);

    if (
      result === undefined ||
      result.x !== aos[i].x ||
      result.y !== aos[i].y
    ) {
      throw new Error("MISMATCH at " + i);
    }
  }

  return { name, n, frames, elapsedMs, updatedTotal };
}

for (const n of [0, 16, 128, 10_000, 100_000]) {
  console.log(measure("AoS", n, 100, 1/60, "aos"));
  console.log(measure("ECS", n, 100, 1/60, "ecs"));
}
```

Chạy file tùy chọn:

```bash
npx tsx src/benchmark.ts
```

### 14.4. Diễn giải benchmark đúng

Script hiện tại chỉ đo một lượt mỗi trường hợp, bao gồm warm-up/JIT/GC noise và có cả hai representations trong heap. Nó có ích để học cách xác minh output khi benchmark, **chưa đủ** để quyết định kiến trúc trong production.

Để dùng nghiêm túc:

1. Có baseline correctness gate.
2. Chạy nhiều samples và luân phiên thứ tự.
3. Warm-up theo loại workload, đo cold-start riêng.
4. Ghi CPU, Node/runtime, OS, build flags và data size.
5. Báo throughput, p50/p95/p99 và peak memory khi đủ số mẫu.
6. Thử tỷ lệ entity có component khác nhau.
7. Thử churn: spawn/destroy/attach/remove.
8. Đo boundary-inclusive và end-to-end, không chỉ `step`.
9. Không diễn giải tốc độ của một file học tập là tốc độ mọi ECS framework.

### 14.5. Công thức speedup

\[
S=\frac{T_{\mathrm{baseline}}}{T_{\mathrm{candidate}}}
\]

Nếu baseline mất 10 ms còn candidate mất 8 ms trên cùng điều kiện, speedup là 1,25×. Không mặc định candidate sẽ nhanh. Nếu cải thiện nhỏ hơn noise, giữ thiết kế đơn giản hơn có thể là lựa chọn hợp lý.

## 15. Bước 10 — Thử typed arrays và quản lý capacity

`SparseXY` đang dùng ba mảng JavaScript `number[]`. Đây là **SoA ở mức logic**, chưa bảo đảm các cột numeric được lưu thành buffer liên tục cố định như `Float64Array`.

### 15.1. Vì sao typed arrays cần thêm công việc?

`Float64Array` không hỗ trợ `push` hay `pop`. Để thêm row, cần:

- `activeCount` (số row thực sự có component).
- `capacity` (số slot đã cấp).
- Grow/copy buffer khi đầy.
- Swap-remove trong active range.
- Update sparse mapping của entity bị chuyển.
- Không để callers giữ stale view sau buffer grow.
- Không tính/snapshot phần `[activeCount,capacity)`.

### 15.2. Ví dụ quản lý cặp cột numeric

```ts
class NumericColumns {
  private xs = new Float64Array(4);
  private ys = new Float64Array(4);
  private count = 0;

  get size(): number {
    return this.count;
  }

  private ensureCapacity(required: number): void {
    if (required <= this.xs.length) return;

    const capacity = Math.max(
      required, this.xs.length * 2
    );

    const nextX = new Float64Array(capacity);
    const nextY = new Float64Array(capacity);

    nextX.set(this.xs.subarray(0, this.count));
    nextY.set(this.ys.subarray(0, this.count));

    this.xs = nextX;
    this.ys = nextY;
  }

  append(x: number, y: number): number {
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new RangeError("NON_FINITE_COMPONENT");
    }

    this.ensureCapacity(this.count + 1);
    const index = this.count;

    this.xs[index] = x;
    this.ys[index] = y;
    this.count++;

    return index;
  }

  get(index: number): Vec2 {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.count
    ) {
      throw new RangeError("INVALID_SLOT");
    }

    return {
      x: this.xs[index],
      y: this.ys[index]
    };
  }
}
```

Đây là ví dụ **phụ trợ**, không phải drop-in replacement cho `SparseXY`: nó chưa quản lý entity→slot hoặc remove. Hãy viết phần còn thiếu như một bài mở rộng rồi chạy lại toàn bộ correctness tests.

### 15.3. Memory math

Nếu có 100.000 active Position rows và dùng hai `Float64Array` với capacity đúng 100.000:

\[
\text{Numeric payload}=
100000\times2\times8
=1\,600\,000\ \text{bytes}
\]

Đó chưa phải peak memory của ECS: còn sparse index, dense entity IDs, handles, free list, buffer overallocation, object snapshots và GC/runtime metadata.

### 15.4. Đổi sang Float32 có rủi ro gì?

`Float32Array` chỉ giữ 32-bit floating-point, có thể làm tròn Position/Velocity. Nếu simulation chấp nhận sai số có căn cứ, có thể thử và đo. Nếu hệ thống đòi replay bit-for-bit hoặc cần integer exact, đổi precision có thể vi phạm hợp đồng.

Không đổi numeric semantics **đồng thời** với đổi thuật toán và lịch chạy rồi chỉ test tổng cuối cùng.

## 16. Những điều DOP giúp nhận ra từ lab này

1. **Data-first:** thành phần Position/Velocity có schema, đơn vị và miền giá trị rõ.
2. **Identity-first:** entity handle tách khỏi dense row; có generation chống stale handle.
3. **Ownership:** `World` chịu trách nhiệm mutation và cleanup; caller không có mutable view.
4. **Systems:** Movement System chỉ biết đọc Velocity, cập nhật Position của giao hai tập.
5. **Locality:** sparse/dense layout cho phép scan chỉ các components cần thiết.
6. **Batch:** `step(dt)` xử lý một nhóm dữ liệu thay vì gửi method tới từng object.
7. **Correctness:** bất biến về count, mapping, snapshot và atomic failure được đưa vào tests.
8. **Trade-off:** stage updates tốn memory nhưng giúp bảo toàn semantics.
9. **Measurement:** typed arrays, SIMD và concurrency là những bước cần benchmark, không phải mặc định.
10. **Maintainability:** store/query/system có boundary tách biệt; chưa cần framework lớn.

**Đọc được layout và nêu rõ hợp đồng là thành công quan trọng hơn một con số tốc độ chưa được đo.**


## 17. Bước 11 — Tự bổ sung các tính năng nhỏ

Để thật sự nắm luồng Entity → Component → System, hãy thử thay mã mẫu thay vì chỉ chạy demo.

### 17.1. Nhiệm vụ A: chức năng `hasPosition` và `hasVelocity`

Thêm hai methods công khai:

```ts
hasPosition(entity: Entity): boolean;
hasVelocity(entity: Entity): boolean;
```

Yêu cầu:

- Handle stale phải bị từ chối theo chính sách `requireAlive` như các methods đọc khác.
- Entity còn sống nhưng thiếu component trả `false`.
- Entity có component trả `true`.
- Gọi `setPosition` hai lần không làm tăng số components.
- Sau `removePosition`, method trả false.
- Sau `destroyEntity`, các methods phải ném `STALE_ENTITY`.

Gợi ý cài đặt phía trong `World`:

```ts
// Đặt hai methods này bên trong class World.
hasPosition(entity: Entity): boolean {
  this.entities.requireAlive(entity);
  return this.positions.has(entity.index);
}

hasVelocity(entity: Entity): boolean {
  this.entities.requireAlive(entity);
  return this.velocities.has(entity.index);
}
```

**Test tự viết:** tạo một entity rỗng, thêm Position, gỡ Position, kiểm cả `positionCount`. Đừng sửa `SparseXY` thành public chỉ để test.

### 17.2. Nhiệm vụ B: query chỉ entity có Position

Thêm `queryPositions()` trả các cặp `{entity,position}`. Yêu cầu duyệt dense Position rows, không scan tất cả entity slot nếu không cần. Kết quả có thể ở dense order (không hứa sort); caller muốn thứ tự ổn định có thể sort snapshots theo entity index.

Bất biến:

\[
\left|\operatorname{queryPositions}()\right|
=\mathrm{positionCount}
\]

Mỗi entity ID chỉ xuất hiện một lần và còn sống.

### 17.3. Nhiệm vụ C: thao tác teleport

Thêm method `teleport(entity,x,y)` chỉ cập nhật Position đã có, **không** tự tạo Position. Nếu thiếu Position, ném `MISSING_POSITION`. Nếu x/y không hữu hạn, ném `NON_FINITE_COMPONENT` trước mutation.

Tại sao tách `setPosition` (upsert) và `teleport` (replace)? Vì một số API cần phân biệt thêm component mới với chỉnh sửa component đang có; khác semantics thì phải có method/contract rõ.

### 17.4. Nhiệm vụ D: tốc độ tối đa

Đặt một miền vận tốc hợp lệ, ví dụ \(|vx|≤1000\) và \(|vy|≤1000\) mét/giây, hoặc giới hạn độ lớn vector:

\[
\sqrt{v_x^2+v_y^2}\le v_{\max}
\]

Nếu dùng `Math.hypot`, kiểm tra x/y hữu hạn và vmax hợp lệ. Đặt policy rõ: **reject** hay **clamp**? Hai chính sách không tương đương.

### 17.5. Nhiệm vụ E: snapshot theo entity

Thêm `snapshotEntity(entity)` chỉ trả một record chứa handle + Position/Velocity đang có. Tránh serialize dense slot hoặc expose sparse arrays. Bài thử tốt: lấy snapshot, `step`, chứng minh snapshot cũ giữ nguyên.

## 18. Bước 12 — Giữ thời gian mô phỏng nhất quán

Nếu gọi `step(dt)` bằng thời gian biến thiên từ mỗi frame, simulation có thể thay hành vi khi frame rate đổi. ECS không giải quyết tự động vấn đề time stepping.

### 18.1. Fixed timestep

Một phương án thường gặp là cập nhật simulation theo một `FIXED_DT`:

```ts
const FIXED_DT = 1 / 60; // Giây / simulation tick.

for (let tick = 0; tick < 60; tick++) {
  world.step(FIXED_DT);
}

// Một giây mô phỏng sau 60 ticks.
```

Với velocity không đổi, sau 60 ticks lý tưởng Position tăng khoảng velocity × 1 giây. Với floating point, phép cộng lặp có thể tạo sai số nhỏ; không tự yêu cầu so bằng một giá trị toán học chính xác bit-for-bit nếu contract chưa nói vậy.

### 18.2. Accumulator cho frame elapsed khác nhau

Một vòng render có thể thu thập elapsed time và chạy nhiều fixed ticks khi cần:

```ts
class FixedStepRunner {
  private accumulator = 0;

  constructor(
    private readonly world: World,
    private readonly stepSeconds = 1 / 60,
    private readonly maxTicksPerFrame = 5
  ) {
    if (
      !Number.isFinite(stepSeconds) ||
      stepSeconds <= 0 ||
      !Number.isSafeInteger(maxTicksPerFrame) ||
      maxTicksPerFrame <= 0
    ) {
      throw new RangeError("Invalid runner settings");
    }
  }

  advanceFrame(elapsedSeconds: number): number {
    if (
      !Number.isFinite(elapsedSeconds) ||
      elapsedSeconds < 0
    ) {
      throw new RangeError("INVALID_ELAPSED");
    }

    this.accumulator += elapsedSeconds;

    let ticks = 0;

    while (
      this.accumulator >= this.stepSeconds &&
      ticks < this.maxTicksPerFrame
    ) {
      this.world.step(this.stepSeconds);
      this.accumulator -= this.stepSeconds;
      ticks++;
    }

    return ticks;
  }

  get pendingSeconds(): number {
    return this.accumulator;
  }
}
```

Đây là **đoạn mở rộng**, không nằm trong `src/ecs.ts` bắt buộc. Nó minh họa scheduler chứ không thêm physics.

### 18.3. Tại sao phải giới hạn tick mỗi frame?

Nếu simulation quá chậm, accumulator có thể yêu cầu hàng trăm ticks để “đuổi kịp”, khiến frame lại chậm thêm — một vòng lặp tụt hậu (*spiral of death*).

Giới hạn ticks/frame giúp tránh freeze lâu, nhưng có thể để backlog tăng. Cần chọn **chính sách thời gian**:

- Giữ backlog, simulation chậm hơn real time khi quá tải.
- Giới hạn/clamp elapsed, chấp nhận mất simulation time.
- Tạm dừng gameplay hoặc giảm load/simulation fidelity có chủ đích.
- Không tự tăng `dt` vô hạn để “đuổi kịp” nếu physics không cho phép.

Chính sách này là một phần hợp đồng sản phẩm, không phải chi tiết tối ưu ECS.

### 18.4. Một trường hợp lỗi cần nghĩ kỹ

Giả sử `world.step` throw do non-finite output. Trong `FixedStepRunner`, accumulator chưa trừ dt vì phép trừ nằm sau khi step thành công. Đây là hành vi hợp lý khi muốn retry hoặc dừng simulation để điều tra, nhưng application cần **bắt lỗi ở boundary** và quyết định recovery. Không bỏ lỗi rồi chạy tick tiếp với state không đáng tin.

## 19. Bước 13 — Tách phép tính khỏi việc lưu dữ liệu

World hiện trộn việc duyệt query và tính công thức trong một method, nhưng ranh giới có thể làm rõ hơn.

### 19.1. Một pure transform

```ts
function nextPosition(
  position: Vec2,
  velocity: Vec2,
  dt: number
): Vec2 {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  const x = position.x + velocity.x * dt;
  const y = position.y + velocity.y * dt;

  if (!Number.isFinite(x) || !Number.isFinite(y)) {
    throw new RangeError("NON_FINITE_POSITION");
  }

  return { x, y };
}
```

Đây là **ví dụ refactor tùy chọn**: bạn có thể thay phần tính `x`/`y` trong `World.step` bằng lời gọi `nextPosition(position,velocity,dt)` rồi stage kết quả. Khi làm vậy, vẫn giữ hai pha tính/commit để bảo toàn atomic-step contract.

### 19.2. Test độc lập phép toán

```ts
test("movement formula is independent of storage", () => {
  const position = { x: 2, y: -3 };
  const velocity = { x: 4, y: 6 };

  const result = nextPosition(position, velocity, 0.5);

  assert.deepEqual(result, { x: 4, y: 0 });
  assert.deepEqual(position, { x: 2, y: -3 });
  assert.deepEqual(velocity, { x: 4, y: 6 });
});
```

Nếu copy test này vào `tests/ecs.test.ts`, hãy export/import helper hoặc khai báo helper trong test; không viết `test` mà quên định nghĩa `nextPosition`.

### 19.3. Lợi ích và chi phí

**Lợi ích:** dễ kiểm thử, rõ semantics, dễ dùng cùng nhiều stores.

**Chi phí:** có thể tạo object mới và thêm function call. Runtime có thể inline, nhưng không hứa luôn. Nếu profiler chỉ ra hot path và tests đã đủ mạnh, mới cân nhắc inline/mutable staging.

Một pure function giúp hiểu code nhưng không tự thay thế ownership hoặc concurrency protocol.

## 20. Bước 14 — Không thay structural components ngay giữa iteration

Trong lab, `World.step` không gọi callbacks và không làm structural mutations. Nhưng khi thêm systems khác, câu hỏi sẽ xuất hiện: nếu system đang duyệt Position store mà có một entity bị destroy?

### 20.1. Vì sao swap-remove nguy hiểm trong vòng duyệt?

```text
Dense rows trước:
[ A, B, C, D ]

System đang ở d=1 (B).
Một callback destroy(B):
[ A, D, C ]

Vòng for tăng d=2:
  xử lý C; D vừa chuyển về d=1 có thể bị bỏ qua.
```

Nếu code không quản lý iteration/mutation, entity D có thể không được xử lý hoặc một entity bị xử lý hai lần.

### 20.2. Command buffer

Một cách phổ biến:

```text
Systems phase:
  - đọc component snapshots/views hợp lệ
  - cập nhật value fields được phép
  - ghi yêu cầu destroy/spawn/add/remove vào command buffer

Barrier:
  - hoàn tất system pass
  - áp structural commands có thứ tự được định nghĩa
  - cập nhật sparse/dense mappings, generation
  - mở phase tiếp theo
```

Command buffer không cần triển khai ngay trong lab nhưng phải hiểu nó giải quyết điều gì: **tách thời điểm duyệt khỏi thời điểm thay đổi cấu trúc đang được duyệt**.

### 20.3. Policy khi có commands mâu thuẫn

Ví dụ trong cùng frame:

- Add Velocity rồi Remove Velocity cho cùng entity.
- Destroy rồi Set Position cho cùng handle.
- Spawn rồi Destroy trước commit.
- Hai systems cùng thay Position.

Engine phải định nghĩa thứ tự, conflict policy hoặc ownership. Không dựa vào “tình cờ scheduler gọi hàm nào trước” nếu kết quả là một phần hợp đồng.

### 20.4. Stale view sau swap-remove

Một pointer/view tới dense slot 2 trước khi remove có thể sau đó trỏ đến entity khác. Nếu muốn cung cấp public view, hãy dùng handle + generation và lookup lại khi cần, hoặc quy định view chỉ hợp lệ trong system phase hiện tại. API lab trả snapshot value để tránh vấn đề này cho caller.

## 21. Bước 15 — Khi mở rộng sang nhiều systems

Movement chỉ là một system. Bạn có thể thêm:

- **Acceleration System:** đọc Acceleration, cập nhật Velocity.
- **Bounds System:** đọc Position, xử lý boundary.
- **Render Prep System:** đọc Position và Sprite, tạo draw commands.
- **Lifetime System:** giảm TTL và yêu cầu destroy entity hết hạn.
- **Collision System:** dùng Position/Collider, tạo events hoặc change requests.

### 21.1. Thứ tự systems là một phần kết quả

Giả sử Acceleration \(\vec a\), Velocity \(\vec v\) và Position \(\vec p\). Hai policies:

**Explicit Euler:**

\[
\vec p' = \vec p + \vec v\,dt
\]

\[
\vec v' = \vec v + \vec a\,dt
\]

**Semi-implicit Euler:**

\[
\vec v' = \vec v + \vec a\,dt
\]

\[
\vec p' = \vec p + \vec v'\,dt
\]

Chúng không cho cùng kết quả nói chung. Nếu thêm Acceleration System, chọn một policy và cập nhật tests. ECS không tự quyết định thứ tự đó.

### 21.2. Read/write sets cho scheduler

| System | Đọc | Ghi | Gợi ý |
| --- | --- | --- | --- |
| Acceleration | Acceleration, Velocity | Velocity | Chạy trước/sau Movement tùy policy |
| Movement | Position, Velocity | Position | Không trùng writer khác trong cùng phase |
| Bounds | Position | Position hoặc command buffer | Có xung đột ghi với Movement |
| Render Prep | Position, Sprite | Draw buffer riêng | Thường chạy sau update |
| Lifetime | TTL | TTL, destroy commands | Structural changes ở barrier |

Nếu hai systems đều ghi Position, song song hóa không an toàn nếu không phân vùng ownership hoặc có synchronization. Nếu chỉ đọc Position từ nhiều systems, data có thể được chia sẻ read-only tương đối dễ hơn.

### 21.3. Không đồng nhất Promise với CPU parallelism

Một `Promise.all` trên nhiều lời gọi CPU-bound JS trong cùng thread không tự tận dụng nhiều cores. Muốn chạy systems thật sự song song cần worker threads/processes, có chuyển giao dữ liệu hoặc `SharedArrayBuffer` và memory ownership rõ.

Đừng chuyển World chứa JS arrays/Map thành “shared” chỉ vì truyền reference giữa async functions. Và cũng đừng chia một triệu entity thành một triệu worker jobs nếu dispatch overhead lớn hơn phép tính.

### 21.4. False sharing có thể xuất hiện khi nhiều workers ghi SoA

Nếu hai workers ghi các phần tử khác nhau nhưng cùng cache line, coherence traffic có thể giảm throughput, dù không có data race ở từng element. Chia vùng ghi theo contiguous chunks lớn, căn chỉnh boundary khi nền tảng cho phép và dùng local reductions cho counters. Chỉ pad hot writable data nếu có benchmark, vì padding bulk Position arrays làm tăng working set.

## 22. Những lỗi thường gặp khi học ECS

| Triệu chứng | Nguyên nhân thường gặp | Cách phát hiện/sửa |
| --- | --- | --- |
| Một entity nhảy tới Position của entity khác | Sparse mapping không update sau swap-remove | Per-ID assertions, `assertConsistency` |
| Entity đã hủy xuất hiện lại qua handle cũ | Chỉ dùng slot index, thiếu generation | Stale-handle test |
| Entity static vẫn bị step | Query duyệt tất cả Position | Kiểm tập giao Position∩Velocity |
| Velocity bị thay khi step | System ghi sai store | So Velocity snapshot trước/sau |
| `positionCount` tăng mỗi tick | `step` dùng upsert sai/nhầm entity | Bất biến count và query |
| One entity missing after remove | Dense iteration/structural mutation | Command buffer/barrier |
| `NaN` lan qua simulation | Không validate đầu vào/kết quả | Finite checks ở boundary |
| Một phần entities cập nhật trước khi overflow | In-place write không staging | All-or-nothing test |
| Snapshot cũ đổi theo World | Trả mutable reference | Copy/freeze hoặc ownership |
| Demo nhanh nhưng real request chậm | Quên pack/unpack/serialization | End-to-end benchmark |
| Typed array cập nhật sai sau grow | Stale view hoặc count/capacity nhầm | Grow/tail tests |
| FPS cao nhưng simulation không ổn định | dt không cùng đơn vị hoặc biến thiên | Fixed-step policy |
| Query chạy chậm trên sparse components | Duyệt store lớn thay vì nhỏ | Query cardinality/profiling |
| Heap tăng sau nhiều destroy | Store giữ references/không cleanup | Lifecycle tests/soak |
| Parallel step sai ngẫu nhiên | Data race, overlapping ownership | Partition/barrier/atomics |
| Hai systems cùng ghi Position | Scheduler thiếu write conflict policy | Read/write sets |
| Không thể so JSON snapshots | Thứ tự dense không ổn định | Sort theo stable handle ở boundary |
| Lựa chọn ECS làm code khó bảo trì | Dùng cho workload không phù hợp | Đo và so TCO với plain data |

### 22.1. Checklist debug theo tầng

1. Kiểm tra input Position, Velocity, dt có hữu hạn và đúng đơn vị.
2. Xác định entity handle còn sống, generation đúng.
3. Kiểm tra `has` của Position và Velocity riêng.
4. In `snapshot` trước frame, ghi expected bằng tính tay.
5. Chạy đúng một `step` rồi so per-ID.
6. Kiểm component counts không đổi.
7. Chạy `assertConsistency` sau structural changes.
8. Nếu lỗi chỉ xuất hiện khi remove, kiểm swap-remove và sparse mapping.
9. Nếu lỗi chỉ khi nhiều frames, kiểm floating drift và lifecycle.
10. Nếu lỗi khi nhiều workers, kiểm ownership/barrier, không chỉ CPU speed.
11. Nếu performance xấu, profile boundary và allocations trước khi đổi layout.
12. Ghi seed/repro steps để team khác tái hiện.

## 23. Bản đồ lựa chọn representation

ECS phù hợp khi có nhiều entities với tập components động và systems xử lý theo pattern. Tuy nhiên, một mảng object đơn giản vẫn có thể hợp lý.

| Bài toán | Representation nên cân nhắc | Vì sao |
| --- | --- | --- |
| Game mô phỏng rất nhiều Position/Velocity | ECS + SoA/dense stores | Scan component và cập nhật theo batch |
| Prototype với 20 sprites | Objects hoặc mảng đơn giản | Ít overhead và dễ debug |
| REST API một request xử lý vài DTO | Plain data + pure functions | ECS setup/pack có thể không đáng |
| Lookup entity theo stable ID thường xuyên | Map + component stores | Direct lookup |
| Nhiều entities thiếu Velocity | Sparse component query | Tránh duyệt mọi entity |
| Simulation cần snapshots thường xuyên | ECS + snapshot adapter | Không expose internal dense indices |
| Multi-thread simulation | ECS + ownership partition/barriers | Tránh ghi giao nhau |
| Data analytics theo cột trên dataset lớn | Columnar/SoA | Workload scan fields đặc thù |

### 23.1. DOP không đồng nghĩa ECS bắt buộc

Tư duy dữ liệu là phân biệt contract, schema, lifecycle, ownership và access pattern, rồi chọn representation. ECS là một công cụ phù hợp với entity-component workloads, không thay transaction model của database hoặc mọi business domain model.

### 23.2. Tư duy “đúng trước, đo sau”

Bài lab dùng một store có nhiều mảng và một query system để minh họa tổ chức dữ liệu. Nếu profiler chỉ ra `get` cấp nhiều snapshots và `pending` gây GC, ta có thể tối ưu nhưng phải giữ kiểm thử identity/count/finite/atomicity. Nếu việc tối ưu làm mất hậu kiểm hoặc vượt memory budget, nó chưa đủ điều kiện.


## 24. Bài tập thực hành tổng hợp

Các bài sau dùng `World` hoàn chỉnh từ mục 6–9. Hãy **dự đoán kết quả bằng tay, viết test, rồi mới chạy**.

### Bài 1 — Tập giao component

Tạo ba entities:

- A có Position (1,2), Velocity (3,4).
- B chỉ có Position (10,20).
- C chỉ có Velocity (5,6).

Sau `step(2)`, có bao nhiêu entities được cập nhật? Tọa độ mới của A, B, C là gì? Counts của các stores có thay đổi không?

### Bài 2 — Gắn Velocity sau khi spawn

B ban đầu có Position (5,5) nhưng không có Velocity. Gọi `step(1)`, sau đó `setVelocity(B,−2,1)` rồi `step(1)`. B có vị trí cuối nào? Phải có bao nhiêu lần update?

### Bài 3 — Thay Velocity mà không tạo row mới

Entity E có Position (0,0), Velocity (1,1). Sau một tick `dt=1`, gọi `setVelocity(E,3,−1)`, chạy thêm tick `dt=2`. Tính Position cuối và các component counts.

### Bài 4 — Xóa Position nhưng giữ Velocity

Entity E có cả components. Xóa Position và chạy `step(1)`. `queryMoving` có chứa E không? `velocityCount` có giảm không? Gọi `getPosition(E)` phải trả gì?

### Bài 5 — Destroy và recycle

Tạo A, gắn Position/Velocity, destroy A rồi tạo B. B có thể có cùng index A không? B có được thừa hưởng components A không? Gọi `getPosition(A)` thế nào?

### Bài 6 — Swap-remove

Position store có ba entity theo dense order A, B, C; x tương ứng 10, 20, 30. Xóa B, sau đó đọc Position(C). Nếu quên update sparse của C, lỗi nào xảy ra? Vì sao count/tổng giá trị không luôn bắt được?

### Bài 7 — `dt=0`

Entity E có Position (3,4), Velocity (−5,6). Gọi `step(0)`. Kết quả `updatedCount` và Position là gì? Có nên coi `dt=0` là invalid không trong contract bài?

### Bài 8 — Time unit

Velocity bằng 2 mét/giây, Position x=0. Caller truyền `dt=16` vì tưởng milliseconds, thay vì 0.016 giây. Sau step, sai lệch vị trí là bao nhiêu so với đúng?

### Bài 9 — Overflow và atomicity

World có hai moving entities; entity đầu có kết quả hợp lệ, entity thứ hai có Velocity `Number.MAX_VALUE` và dt=2. Tại sao phải stage trước commit? Trạng thái sau throw phải thế nào?

### Bài 10 — Snapshot alias

Caller đọc Position của E rồi World step. Nếu snapshot ban đầu cũng thay đổi, bug thuộc loại nào? Vì sao `Readonly<Vec2>` không tự bảo đảm không alias runtime?

### Bài 11 — Số lượng query

Có 10.000 entities, 8.000 có Position, 50 có Velocity và chỉ 20 thuộc cả hai tập. `queryMoving()` nên trả bao nhiêu? Có thể duyệt bao nhiêu dense rows nếu chọn driver nhỏ hơn?

### Bài 12 — Test reorder

Có hai entities A, B, Position A=(1,10), Position B=(2,20). Sau một phép sort sai, hai X bị đổi nhưng Y không đổi. Những phép so nào phát hiện lỗi ngay cả khi tổng X vẫn 3?

### Bài 13 — Numeric precision

Bạn thay Float64 bằng Float32 cho Position. Dự đoán rủi ro với giá trị `x=16_777_217`. Tại sao test `x=1` và `x=2` không đủ? Cần chọn equality hay tolerance?

### Bài 14 — Benchmark fairness

Một người so kernel SoA đã được pack với AoS có thêm JSON parse, validate và serialize. Kết luận “SoA nhanh hơn 5×” có căn cứ không? Đề xuất hai phép đo khác nhau.

### Bài 15 — Structural change giữa iteration

Dense entities `[A,B,C,D]`. Khi đang xử lý B, system destroy B bằng swap-remove. Entity nào có nguy cơ bị bỏ qua nếu for tăng dense slot? Nêu một cơ chế tránh.

### Bài 16 — Hai systems cùng ghi Position

Movement và Bounds muốn ghi Position cùng frame. Có thể chạy song song vô điều kiện không? Nếu không, hãy chỉ ra hai lựa chọn thiết kế.

### Bài 17 — Fixed timestep

Gọi `step(1/60)` đúng 60 lần cho entity có Velocity (6,0), Position ban đầu (0,0). Tọa độ kỳ vọng về toán học là gì? Tại sao test số thực có thể cần tolerance?

### Bài 18 — Bài mở rộng Acceleration

Entity có Position (0,0), Velocity (1,0), Acceleration (2,0). Với `dt=1`, tính kết quả sau một tick theo **explicit Euler** và **semi-implicit Euler**. Tại sao không được thay thứ tự systems mà không sửa contract?

### Bài 19 — Query khi destroy

Một world có 100 entities, 60 Position, 40 Velocity và 30 đang moving. Destroy một entity có cả hai components. Counts thay đổi ra sao? Cần kiểm tra điều gì nếu swap-remove chuyển row của entity khác?

### Bài 20 — Thiết kế test tự động

Viết ít nhất tám test cases có thể chạy bằng `node:test` cho lifecycle, mapping, step, validation và serialization/snapshot. Nêu oracle độc lập cho ít nhất hai test.

### Bài 21 — Parallelism

Bạn chia 1 triệu entities thành 1 triệu worker jobs, mỗi job làm một phép cộng vị trí. Nêu ít nhất ba chi phí có thể khiến chương trình chậm hơn loop tuần tự. Đề xuất phân vùng thích hợp hơn.

### Bài 22 — ECS hay plain objects?

Một hệ thống dashboard có mỗi request 20 objects và thời gian phần lớn ở database. Có nên dựng ECS/SoA theo lab cho mọi request để tăng tốc không? Dữ liệu gì cần đo trước?

### Bài 23 — Version hóa snapshot

Bạn muốn ghi `World.snapshot()` vào JSON để lưu lâu dài. Những thông tin/điều kiện nào cần thêm để snapshot có thể được đọc sau khi schema thay đổi? Có nên serialize dense index như identity không?

### Bài 24 — Hoàn thiện lab

Tự mở rộng World thêm `hasPosition`, `hasVelocity`, `queryPositions` và `teleport`. Viết contract của từng method, test cases và bảng kết quả trước/sau structural changes. Chỉ giữ mở rộng nếu toàn bộ tests hiện có còn pass.

<details>
<summary>Gợi ý đáp án và tiêu chí tự đối chiếu</summary>

**Bài 1.** Chỉ A di chuyển: \((1+3\cdot2,\ 2+4\cdot2)=(7,10)\). B giữ (10,20), C không có Position nên getPosition trả undefined. Position count=2, Velocity count=2, entityCount=3 không đổi.

**Bài 2.** Tick đầu B không đổi (5,5). Sau attach Velocity và tick sau B thành (3,6); chỉ tick thứ hai cập nhật B.

**Bài 3.** Sau tick đầu: (1,1). Sau đổi Velocity thành (3,−1) và dt=2: (7,−1). Position/Velocity counts mỗi loại vẫn 1.

**Bài 4.** Không; E thiếu Position nên không thuộc query. Velocity vẫn tồn tại và velocityCount không giảm. getPosition(E) trả undefined.

**Bài 5.** Với allocator của lab, slot A vừa destroy được đưa vào free list và sẽ được reuse khi tạo B, nên index bằng nhau, generation tăng. B không kế thừa components vì destroy cleanup. Handle A stale, getPosition(A) ném `STALE_ENTITY`.

**Bài 6.** Row của C chuyển vào dense slot B vừa xóa. Nếu không sửa `sparse[C]`, C có thể lookup index cũ hoặc thất bại. Count giảm đúng nhưng mapping sai; cần so Position theo entity ID.

**Bài 7.** `step(0)` trả 1 (E thuộc query), Position vẫn (3,4). Contract của lab cho phép dt=0; engine khác có thể tối ưu bằng return sớm nhưng phải nêu cách tính updatedCount.

**Bài 8.** Sai: x'=32 m thay vì 0.032 m; lệch 31.968 m. Đổi milliseconds sang giây trước khi gọi `step`.

**Bài 9.** `Number.MAX_VALUE*2` không hữu hạn. Nếu ghi ngay, entity đầu bị đổi trước khi phát hiện lỗi. Hai-phase staging cho phép throw mà cả hai Position vẫn giữ nguyên.

**Bài 10.** Aliasing hoặc trả live mutable view trái snapshot contract. `Readonly` chủ yếu là compile-time type; cần copy/immutable value và boundary rõ.

**Bài 11.** Trả 20 moving entities; khi chọn Velocity store nhỏ hơn, duyệt 50 rows rồi kiểm Position, thay vì 8.000.

**Bài 12.** So mapping `Entity→Position(x,y)` của A/B trước sau; không chỉ so count hoặc tổng X. Đặt cùng permutation cho mọi columns khi reorder.

**Bài 13.** Float32 không biểu diễn chính xác mọi integer lớn hơn \(2^{24}\), có thể làm tròn 16.777.217 thành 16.777.216. Nếu contract đòi exact, không đổi; nếu approximation cho phép, dùng tolerance có căn cứ và test lớn/biên.

**Bài 14.** Không. So kernel-only cùng input prepared, và so end-to-end cùng parse/validate/pack/unpack/serialize. Báo rõ phạm vi từng số đo.

**Bài 15.** D từ slot cuối được chuyển vào slot của B, có thể bị bỏ qua khi loop sang slot tiếp theo. Dùng deferred structural command buffer và apply tại barrier, hoặc iteration strategy đã chứng minh đúng với swap-remove.

**Bài 16.** Không. Chạy sequential với thứ tự đã định, hoặc phân chia data ownership/phase sao cho không có overlapping writes; nếu muốn đồng thời cần synchronization và merge semantics rõ.

**Bài 17.** Lý tưởng x=6, y=0 mét sau 1 giây; cộng lặp floating-point có thể sai vài bit vì 1/60 không biểu diễn nhị phân chính xác. Dùng tolerance theo domain hoặc deterministic numeric policy.

**Bài 18.** Explicit Euler: p'=(1,0), v'=(3,0). Semi-implicit Euler: v'=(3,0), p'=(3,0). Thứ tự cập nhật tạo kết quả khác, nên phải chốt tích phân/hợp đồng.

**Bài 19.** entityCount 99, Position 59, Velocity 39, moving 29. Kiểm mọi entity còn sống đọc đúng components sau swap-remove, stale handle bị từ chối và `assertConsistency` pass.

**Bài 20.** Có thể gồm: empty world, position-only, velocity-only, both, dt=0, dt âm, non-finite component, overflow rollback, swap-remove, destroy/reuse, snapshot copy, property test nhiều seeds. Oracle độc lập là phép tính tay của tọa độ và Map reference model.

**Bài 21.** Worker/job scheduling, queue overhead, memory allocations, context switches, cache-coherence/false sharing, transfer/copy. Thử chunk lớn theo dải liên tiếp với bounded pool, đo trước/sau.

**Bài 22.** Chưa có bằng chứng ECS có lợi; DB là bottleneck và workload nhỏ. Profile full request, đo parse/validation, CPU, GC, latency và cost setup/pack trước khi quyết định.

**Bài 23.** Thêm `schemaVersion`, field names, numeric units/precision, entity identity/lifecycle policy và decoder cho các versions được hỗ trợ; nếu cần khôi phục World, phải định nghĩa handle generation/allocator state hoặc tái map handles. Dense slot là implementation detail, không phải persistent identity.

**Bài 24.** `hasPosition/hasVelocity` xác thực handle rồi trả `has`; `queryPositions` duyệt Position dense store, trả snapshot; `teleport` yêu cầu Position có sẵn và chỉ replace khi input hữu hạn. Tests: empty, attach, replace, remove, destroy/reuse, reorder, overflow/invalid và query count.

</details>

## 25. Rubric đánh giá bài lab

Dùng rubric để tự chấm hoặc review bài làm của thành viên khác. Tổng tối đa 100 điểm, nhưng **các lỗi mất dữ liệu/identity/unsafe mutation là điều kiện phải sửa**, không thể bù bằng benchmark nhanh.

| Tiêu chí | Điểm | Để đạt tối đa |
| --- | ---: | --- |
| EntityManager/generation | 15 | Spawn/destroy/reuse đúng; stale handle không sống lại |
| SparseXY và swap-remove | 20 | Add/get/remove/sparse mapping và kiểm tra consistency đúng |
| World API/ownership | 15 | Public boundary validate; không lộ mutable data |
| Movement correctness | 15 | Chỉ xử lý tập giao; dt, finite, atomic-step policy đúng |
| Unit và property tests | 15 | Có fixtures tính tay, edge cases, random/reproducible |
| Demo và tài liệu | 5 | Chạy được, in kết quả đúng, giải thích dữ liệu |
| Hiệu năng có căn cứ | 5 | Benchmark công bằng, không tuyên bố speedup bịa |
| Bảo trì và mở rộng | 10 | Rõ contracts, phase/snapshot/lifecycle, không lạm dụng abstraction |
| **Tổng** | **100** | Correctness là gate bắt buộc |

### 25.1. Điều kiện không chấp nhận

- Handle stale có thể truy cập entity mới.
- Query có thể đọc component của entity đã destroy.
- Swap-remove làm sai value gắn với entity ID.
- Movement cập nhật entity thiếu một trong hai components.
- Một step overflow vẫn commit một phần dù contract quy định atomic.
- Result có NaN/Infinity ngoài contract.
- Tests bị làm yếu để phù hợp lỗi implementation.
- Benchmark bỏ validation hoặc xử lý ít phần tử hơn baseline.

### 25.2. Mốc hoàn thành khuyến nghị

**Cấp 1 — Chạy đúng:** demo và 14 test cases ở mục 11 pass.

**Cấp 2 — Có bằng chứng:** property test mục 12 pass, thêm ít nhất ba tests tự chọn từ mục 24.

**Cấp 3 — Biết cân nhắc:** có benchmark report theo nhiều N và một đoạn quyết định liệu typed arrays/SoA nâng cao có đáng triển khai.

**Cấp 4 — Mở rộng có kiểm soát:** một feature mới (teleport, Acceleration, command buffer hoặc typed SparseXY) với hợp đồng và test rõ, không làm hỏng API cũ.

## 26. Checklist bàn giao

### 26.1. Chạy và kiểm tra

- [ ] Project có `src/ecs.ts` đầy đủ theo mục 6–9.
- [ ] `src/demo.ts` cho kết quả đúng fixture bằng tay.
- [ ] `tests/ecs.test.ts` có đầy đủ imports và các tests.
- [ ] `npm run typecheck` pass.
- [ ] `npm test` pass.
- [ ] Test property với seed cố định có thể tái chạy.
- [ ] Không cần ECS framework hoặc external state để chạy core lab.

### 26.2. Entity và components

- [ ] Entity handle gồm index và generation.
- [ ] Destroy cập nhật alive state và cleanup cả hai stores.
- [ ] Slot reuse không làm stale handle hợp lệ trở lại.
- [ ] Mỗi entity có tối đa một Position/Velocity.
- [ ] Sparse index 0 nghĩa là absent; dense slot 0 không bị nhầm.
- [ ] Swap-remove sửa mapping của entity bị chuyển.
- [ ] Dense arrays cùng kích thước.
- [ ] Không còn component của entity đã destroy.
- [ ] Snapshot không expose mutable internal storage.

### 26.3. Movement System

- [ ] Chỉ entity có cả hai components được xử lý.
- [ ] `dt` hữu hạn, không âm và đúng đơn vị.
- [ ] Công thức Position chính xác theo numeric contract.
- [ ] Velocity không bị thay trong step.
- [ ] `step` không thay component counts.
- [ ] Khi non-finite output, chưa Position nào được commit.
- [ ] Query order không bị nhầm với stable identity.
- [ ] Empty world và dt=0 được xử lý có chủ đích.

### 26.4. Data-Oriented Design

- [ ] Data store và system behavior tách nhiệm vụ.
- [ ] Hot paths chỉ đọc những component cần thiết.
- [ ] Có đo access pattern trước khi chọn typed arrays/SIMD.
- [ ] Có owner/lifetime nếu dùng buffer/view.
- [ ] Không mutate cấu trúc dense stores giữa iteration không an toàn.
- [ ] Có batch/parallel ownership policy nếu mở rộng.
- [ ] Dùng correctness gate trước khi so performance.
- [ ] Đánh giá memory/latency/maintenance, không chỉ throughput.

## 27. Thuật ngữ

- **Entity:** danh tính của một thực thể, không đồng nghĩa dữ liệu component.
- **Component:** dữ liệu mô tả một đặc tính, như Position hoặc Velocity.
- **System:** logic xử lý một tập entities đáp ứng component query.
- **ECS:** Entity–Component–System, cách tổ chức identity/data/processing.
- **Entity handle:** token để tham chiếu entity qua API.
- **Generation:** số thế hệ để phân biệt entity sau khi slot tái sử dụng.
- **Stale handle:** reference cũ không còn trỏ đến entity hợp lệ.
- **Sparse index:** ánh xạ entity index sang vị trí trong dense storage.
- **Dense storage:** vùng các rows đang có component, không chứa lỗ trống.
- **Swap-remove:** xóa một row bằng cách chuyển row cuối vào vị trí bị xóa.
- **SoA:** Structure of Arrays, lưu fields thành các cột riêng.
- **AoS:** Array of Structures, lưu nhiều objects/records gồm các fields.
- **Active count:** số rows thực sự còn hiệu lực.
- **Capacity:** số slots/buffer elements đã cấp.
- **Position:** tọa độ trong hệ đơn vị không gian đã định.
- **Velocity:** tốc độ thay đổi Position trên một đơn vị thời gian.
- **Delta time (dt):** khoảng thời gian mô phỏng của một system tick.
- **Query:** chọn entities theo việc có/không có components.
- **Ownership:** quyền và trách nhiệm đọc/ghi/giải phóng dữ liệu.
- **Atomic step:** một bước không công bố cập nhật một phần khi gặp lỗi theo hợp đồng.
- **Snapshot:** value copy mô tả trạng thái tại một thời điểm.
- **Command buffer:** nơi ghi structural operations để áp ở phase an toàn.
- **Fixed timestep:** cập nhật simulation bằng khoảng thời gian hằng.
- **Explicit Euler:** dùng vận tốc cũ để cập nhật vị trí.
- **Semi-implicit Euler:** cập nhật vận tốc trước rồi dùng vận tốc mới.
- **Correctness gate:** điều kiện bất biến và tests phải đạt trước tối ưu.
- **Property-based testing:** sinh nhiều inputs/operations để thử invariants.
- **Differential testing:** so implementation với mô hình tham chiếu.
- **SIMD:** xử lý nhiều dữ liệu trong một instruction vector.
- **False sharing:** các cores ghi dữ liệu logic độc lập nhưng cùng cache line.
- **Benchmark:** phép đo có kiểm soát về độ trễ, throughput và tài nguyên.

## 28. Tổng kết

Trong bài thực hành này, bạn đã xây một ECS tối giản nhưng có đủ những nguyên tắc quan trọng: **entity là định danh; Position/Velocity là dữ liệu; Movement System là phép biến đổi chọn đúng các entities có cả hai components**. Generational handles ngăn stale reference, sparse-to-dense mappings giúp truy cập components theo entity index, còn swap-remove duy trì dense storage khi thêm/xóa. Phép `step(dt)` tách tính toán khỏi commit để bảo toàn hợp đồng khi kết quả không hữu hạn.

Đây cũng là tinh thần của **Data-Oriented Programming**: đặt data contract, hình dạng dữ liệu, ownership và access pattern ở trung tâm; giảm trạng thái biến đổi không kiểm soát; rồi mới cân nhắc typed arrays, cache locality, ECS chunks, batch, parallelism hoặc SIMD bằng số đo. Một ECS “chạy nhanh” nhưng đọc sai component sau swap-remove, làm sống lại stale handle hoặc bỏ sót entity không đạt mục tiêu. **Một lab thành công phải đúng, có thể kiểm chứng và dễ bảo trì trước khi được coi là tối ưu.**
