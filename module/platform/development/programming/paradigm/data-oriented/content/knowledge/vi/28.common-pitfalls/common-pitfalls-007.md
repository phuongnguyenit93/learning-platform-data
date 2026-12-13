# Giữ tham chiếu vị trí sau khi dữ liệu đã bị di chuyển

> **Chương:** Lỗi thường gặp  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Vì sao việc lưu lại chỉ số hàng, con trỏ, iterator, view hoặc vị trí trong chunk rồi tiếp tục sử dụng sau thao tác di chuyển dữ liệu có thể đọc/ghi nhầm thực thể; cách giữ danh tính ổn định, cập nhật ánh xạ vị trí và kiểm tra bất biến qua vòng đời dữ liệu.

Một hệ thống lưu vị trí các đối tượng trong mảng dày đặc. Để xóa một phần tử nhanh, nó chép phần tử cuối vào lỗ trống (*swap-and-pop*). Mọi thứ có vẻ đúng: số lượng giảm một, dữ liệu vẫn liên tục, vòng lặp quét có tính cục bộ tốt. Tuy nhiên, một subsystem khác vẫn giữ biến `row=7` từ trước lúc xóa và coi đó là vị trí cố định của một entity. Sau khi mảng được compact, `row=7` có thể trỏ đến **entity khác**. Chương trình có thể không crash, không báo exception và vẫn ghi giá trị hoàn toàn hợp lệ — chỉ là ghi cho **sai đối tượng**.

Lỗi còn xuất hiện khi tăng dung lượng vector, chuyển entity giữa ECS archetypes, sort bảng, thay `ArrayBuffer`, trả một view tới buffer trong pool hoặc chạy mutation đồng thời với truy vấn. Chúng có một mẫu chung:

> **Vị trí lưu trữ là một thuộc tính tạm thời của biểu diễn dữ liệu; danh tính nghiệp vụ là một hợp đồng khác. Không được biến một vị trí từng đúng thành tham chiếu lâu dài nếu thao tác di chuyển có thể làm nó mất hiệu lực.**

Tư duy **DATA_ORIENTED_PROGRAMMING** khuyến khích biểu diễn hợp đồng rõ ràng, giảm trạng thái chia sẻ và tách xử lý khỏi layout. Những nguyên tắc đó không chỉ giúp tối ưu cache, batch, ECS và SIMD; chúng còn giúp **đặt rõ thời điểm một tham chiếu tới vị trí còn hợp lệ, ai được phép thay đổi layout và cách tìm lại vị trí mới theo ID ổn định**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **identity**, **storage location**, **logical index**, **physical address**, **handle**, **view**, **iterator** và **snapshot**.
2. Giải thích lỗi *stale location* sau swap-and-pop, sort, insert/delete, reallocation, archetype migration và chuyển ownership của buffer.
3. Tìm được tình huống lỗi đọc/ghi **sai entity nhưng không crash**.
4. Thiết kế API lấy entity qua **stable ID + generation**, tra vị trí hiện tại ở mỗi lần truy cập hợp lệ.
5. Cập nhật `entityId → (archetype,chunk,row)` khi một entity được chuyển hoặc khi một entity khác thế chỗ.
6. Phân biệt **stale handle** (entity đã chết/tái sử dụng slot) và **stale location** (entity vẫn sống nhưng đã đổi vị trí).
7. Viết ví dụ ECS đơn giản có hai archetypes và di chuyển đúng những cột Position/Velocity.
8. Xây dựng kiểm tra bất biến hai chiều giữa registry và storage.
9. Dùng **structural version/epoch**, query barrier, snapshot và command buffer để ngăn truy cập qua những lần đổi layout.
10. Nhận diện quy tắc vô hiệu hóa iterator/reference của C++ containers và hạn chế bảo đảm của Rust borrowing.
11. Phân biệt `subarray`, `slice`, `ArrayBuffer` transfer/resize và việc một view giữ backing store.
12. Phân tích rủi ro từ SoA column desynchronization, SIMD tail, object pooling, double buffering và concurrent updates.
13. Viết property-based/differential tests và công cụ chẩn đoán theo ID, generation, epoch và row.
14. Chọn giữa direct indices, stable handles, indirection, tombstones và dense storage theo nhu cầu locality và độ ổn định.

## 2. Danh tính không phải vị trí

Xét:

```text
Logical entity IDs:       E17       E28       E39       E44
Dense physical rows:        0         1         2         3
Position.x:               2.0       5.0       9.0       4.0
```

**Entity ID** xác định thực thể theo hợp đồng. **Dense row** chỉ là vị trí hiện thời chứa dữ liệu.

Nếu một hệ thống xóa E28 bằng cách chuyển row cuối vào lỗ trống:

```text
Before:
row       0       1       2       3
entity   E17     E28     E39     E44

After remove E28 (swap-and-pop):
row       0       1       2
entity   E17     E44     E39
```

Dữ liệu của E44 đi từ row 3 sang row 1. Một cached reference kiểu `{row:3}` cho E44 đã lỗi thời. Ngược lại, một cached reference kiểu `{row:1}` của E28 bây giờ **trỏ tới E44**.

### 2.1. Cùng một row, danh tính đã đổi

Có hai loại nguy hiểm:

- **Out-of-bounds:** row cũ bị loại khỏi mảng nên truy cập ngoài phạm vi.
- **Wrong-but-valid:** row cũ còn tồn tại và chứa entity khác; chương trình chạy bình thường nhưng đọc/ghi sai.

Loại thứ hai nguy hiểm hơn ở nhiều hệ thống: các phép tính vẫn trả con số hợp lý, dữ liệu bị lẫn giữa entities, log có thể chỉ hiện một giá trị “hợp lệ”.

### 2.2. Cùng một entity, vị trí đã đổi

Entity E44 vẫn sống và vẫn là E44. Chỉ `location(E44)` thay đổi:

\[
\operatorname{location}_{before}(E44)=3,\qquad
\operatorname{location}_{after}(E44)=1.
\]

Vì vậy nên có hai khái niệm:

\[
\operatorname{id}(E44)=\text{stable},
\qquad
\operatorname{location}(E44,t)=\text{có thể đổi theo } t.
\]

Tính ổn định của ID là **hợp đồng ứng dụng phải thiết kế**; không có nghĩa mọi ID bất kỳ luôn ổn định nếu hệ thống tái sử dụng chúng thiếu generation.

## 3. Những gì được gọi là “tham chiếu vị trí”

| Dạng tham chiếu | Ví dụ | Có thể mất hiệu lực khi |
| --- | --- | --- |
| **Dense array index** | `row=12` | Insert/delete/sort/compact |
| **Archetype location** | `{archetype:3,chunk:2,row:8}` | Add/remove component, defrag/move |
| **Iterator** | `vector.begin()+i` | Container modification theo quy tắc |
| **Pointer/reference** | `&vector[i]` | Reallocation, erase, move/lifetime end |
| **Slice/view** | `array.subarray(a,b)` | Buffer detach/resize; alias lifetime/ownership đổi |
| **Object field alias** | `const p=entities[i].position` | Entity/object được thay thế, snapshot không còn authoritative |
| **Row number DB** | `OFFSET 200` | Dữ liệu chèn/xóa, sort/plan thay |
| **Column offset** | `x[i],vx[i]` | Các cột bị compact không đồng bộ |
| **Buffer pool lease** | `{buffer,offset,length}` | Release/reuse, slab/arena reset |
| **GPU buffer offset** | `base+byteOffset` | Resource recreation/compaction, sync barrier |

Không phải mọi ngôn ngữ cho phép giữ một raw pointer, và không phải mọi thao tác đều làm invalid mọi tham chiếu. Cần đọc **contract của container/runtime cụ thể**. Nhưng nguyên tắc chung là: **tham chiếu tới một vị trí cần có giới hạn thời gian hoặc cơ chế xác nhận hiệu lực**.

## 4. Sơ đồ vòng đời của một tham chiếu

```mermaid
flowchart TD
    A["Stable handle: entity ID + generation"] --> B["Resolve hiện tại"]
    B --> C["Location: archetype/chunk/row"]
    C --> D["Read/Write trong scope hợp lệ"]
    D --> E{"Có structural mutation?"}
    E -->|Không| F["Có thể tiếp tục trong scope"]
    E -->|Có| G["Invalidate location/cache/iterator"]
    G --> H["Cập nhật ánh xạ mọi entity đã chuyển"]
    H --> I["Resolve lại handle"]
    I --> D
```

Đây là mô hình khái niệm. Một runtime có thể sử dụng version, read lock, epoch, transaction, pinned memory hoặc borrowed references để bảo vệ scope. **Mấu chốt là cách hợp đồng xác định hiệu lực**, không phải một lời hứa không chính thức rằng “mảng chắc chưa đổi”.

## 5. JavaScript array: `splice` làm mọi index phía sau đổi nghĩa

Ví dụ nhỏ:

```typescript
type Person = Readonly<{
  id: string;
  score: number;
}>;

const people: Person[] = [
  { id: "A", score: 10 },
  { id: "B", score: 20 },
  { id: "C", score: 30 },
  { id: "D", score: 40 },
];

const cachedIndexOfC = 2;

people.splice(1, 1); // B bị xóa.

console.log(people.map(p => p.id));
// ["A", "C", "D"]

console.log(people[cachedIndexOfC].id);
// "D", KHÔNG phải "C".
```

`cachedIndexOfC` vẫn là số 2 hợp lệ, nhưng nó không còn trỏ tới C.

### 5.1. Một object reference cũng cần định nghĩa ý nghĩa

```typescript
const cObject = people.find(p => p.id === "C");
```

Nếu `people` chỉ reorder những **chính object references**, `cObject` vẫn trỏ tới object C miễn nó còn sống. Nhưng:

- Nếu ứng dụng thay object C bằng một object mới, `cObject` trở thành **snapshot/old object**, không tự cập nhật.
- Nếu C bị delete khỏi authoritative registry, một biến giữ `cObject` có thể **giữ sống dữ liệu đã hết hiệu lực nghiệp vụ**.
- Nếu object C có mutable fields và một subsystem khác cập nhật không qua contract, aliasing có thể gây lỗi.
- Nếu application dùng typed arrays hoặc native pointers, không thể suy semantics của JS object reference cho dense row addresses.

**Ổn định của tham chiếu đến object trong JS không đồng nghĩa trạng thái object ấy vẫn authoritative.**

### 5.2. Sửa bằng ID và resolve

```typescript
const cachedIdOfC = "C";

people.splice(0, 1); // Xóa A.

const currentC = people.find(p => p.id === cachedIdOfC);

if (currentC === undefined) {
  throw new Error("C không còn tồn tại");
}

console.log(currentC.score); // Đúng record C.
```

`find` có chi phí O(N). Với dữ liệu lớn, giữ `Map<id,index>` hoặc registry O(1) trung bình rồi **cập nhật mapping khi di chuyển**. Không được cache index cũ dài hạn chỉ vì sợ `find` chậm.

## 6. Swap-and-pop: sửa lỗ trống nhanh nhưng phải sửa index

Một cách xóa dày đặc:

```typescript
const ids = ["E17", "E28", "E39", "E44"];
const xs = [2, 5, 9, 4];

function removeRow(
  row: number
): void {
  const last = ids.length - 1;

  if (
    !Number.isSafeInteger(row) ||
    row < 0 ||
    row > last
  ) {
    throw new RangeError("row không hợp lệ");
  }

  if (row !== last) {
    ids[row] = ids[last];
    xs[row] = xs[last];
  }

  ids.pop();
  xs.pop();
}

removeRow(1);

console.log(ids); // ["E17", "E44", "E39"]
console.log(xs);  // [2, 4, 9]
```

Đây mới chỉ là di chuyển **hai mảng**. Nếu có `idToRow`, cần cập nhật:

```typescript
const idToRow = new Map<string, number>([
  ["E17", 0],
  ["E28", 1],
  ["E39", 2],
  ["E44", 3],
]);

// Khi xóa E28 từ row 1:
idToRow.delete("E28");
idToRow.set("E44", 1);
```

Lưu ý: hai snippets minh họa cùng một thao tác và phải được phối hợp thành **một operation có ownership** trong code thật; nếu đặt các dòng cập nhật ở hai nơi mà một nơi quên gọi, invariant sẽ bị phá.

### 6.1. Tính phức tạp

Swap-and-pop có thể xóa một row trong O(1) theo số columns nếu mỗi component column hỗ trợ truy cập row cuối O(1). Nó **không giữ thứ tự**, khác `splice` có thể phải dịch O(N) phần tử.

O(1) cho việc di chuyển vật lý không có nghĩa toàn bộ lifecycle O(1) nếu phải:

- Hủy resources có owner.
- Cập nhật secondary indices.
- Phát sự kiện cấu trúc.
- Đồng bộ nhiều worker.
- Serialize snapshot hoặc rebuild query caches.
- Duy trì thứ tự đã cam kết.

### 6.2. Một phần tử bị xóa, hai entity ảnh hưởng

Cần quan tâm cả:
1. Entity bị xóa: registry/generation phải thay trạng thái.
2. Entity bị kéo từ cuối vào lỗ: registry phải cập nhật **vị trí mới**.

Bài kiểm thử chỉ xác nhận “entity bị xóa không còn” sẽ **bỏ sót entity sống bị di chuyển sai mapping**.

## 7. Một ECS archetype migration gây nhiều thay đổi vị trí

Trong ECS, entity có thể nằm ở archetype theo tập component của nó.

```text
Archetype A: Position
  row0 E1, row1 E2, row2 E3

Archetype B: Position + Velocity
  row0 E4
```

Khi thêm Velocity cho E2:

1. Đọc Position của E2 tại A/row1.
2. Tạo một row mới cho E2 trong B với Position **được bảo toàn**, Velocity được cung cấp.
3. Đổi mapping E2 từ A/row1 sang B/row1.
4. Xóa A/row1, có thể kéo E3 từ A/row2 về A/row1.
5. Đổi mapping E3 sang A/row1.
6. Invalidate location snapshots và iterators của những vùng bị thay đổi.

```text
Before:
A: [E1, E2, E3]       B: [E4]
E2 => (A, row1)
E3 => (A, row2)

After add Velocity(E2):
A: [E1, E3]           B: [E4, E2]
E2 => (B, row1)
E3 => (A, row1)
```

**Một structural change của E2 làm thay đổi vị trí của E3 dù E3 không bị gọi API add/remove component.** Đây là nguồn gây lỗi khó thấy khi một hệ thống cache row theo ID.

### 7.1. Thành phần chung phải được di chuyển đúng

Nếu chuyển từ `Position` sang `Position+Velocity`:

- `Position` cần giữ đúng x/y.
- `Velocity` nhận giá trị mới.
- Entity ID/generation không đổi.
- Resource/owner của những component được di chuyển phải tuân lifecycle.
- Các secondary indices và query membership phải phản ánh signature mới.

Nếu chuyển ngược (remove Velocity), `Position` còn, `Velocity` bị loại và cleanup theo contract. Không được “giữ lại” `Velocity` dưới một cached pointer chỉ vì row cũ vẫn còn allocated.

## 8. Thiết kế registry: stable identity, ephemeral location

Một thiết kế ECS tối giản gồm:

```text
Entity handle:
  { slot, generation }

World registry:
  generation[slot]
  live[slot]
  location[slot] = { archetype, row } | null

Archetype "STATIC":
  ids[]  x[]  y[]

Archetype "MOVING":
  ids[]  x[]  y[]  vx[]  vy[]
```

Đường truy cập an toàn:

```text
handle {slot,generation}
  |
  | check generation + liveness
  v
location[slot] (lấy ở thời điểm hiện tại)
  |
  | check archetype + row
  v
component data
```

Không trả `location[slot]` mutable trực tiếp ra ngoài. Một bản copy vị trí chỉ là **snapshot**; nếu dùng được về sau, phải có epoch, lifetime hoặc xác nhận lại.

### 8.1. Vì sao cần generation?

Nếu dùng slot 42 cho E42, destroy rồi tạo entity mới ở cùng slot 42, một handle cũ `slot=42` có thể trỏ nhầm entity mới — **ABA problem** theo nghĩa slot nhìn như trở về cùng giá trị.

Handle `{slot:42,generation:7}` phải bị từ chối khi slot mới đang có `generation=8`.

### 8.2. Vì sao generation không thay location?

Generation xác định **danh tính của lifetime entity**, không bảo đảm entity không đổi row. Sau khi E42 chuyển archetype, generation có thể vẫn là 7, nhưng `location` khác.

Do đó:

- Handle còn đúng không có nghĩa cached row còn đúng.
- Cached row còn trong range không có nghĩa entity ở đó còn đúng.
- Structural version giống nhau chỉ cho thấy không có mutation từ mốc được bảo vệ; cần quy tắc đồng bộ để tin version.

## 9. TypeScript: định nghĩa hai archetype stores

Phần 9–16 trình bày một **mô hình World chạy được khi ghép thành một module TypeScript**. Nó cố ý dùng **world single-threaded** để tập trung vào correctness của di chuyển; phần đồng thời và exception safety được giải thích riêng.

```typescript
type Entity = Readonly<{
  slot: number;
  generation: number;
}>;

type Archetype = "STATIC" | "MOVING";

type Location = Readonly<{
  archetype: Archetype;
  row: number;
}>;

type LocationSnapshot = Readonly<{
  archetype: Archetype;
  row: number;
  version: number;
}>;

type Position = Readonly<{ x: number; y: number }>;
type Velocity = Readonly<{ vx: number; vy: number }>;

type StaticColumns = {
  ids: number[];
  x: number[];
  y: number[];
};

type MovingColumns = {
  ids: number[];
  x: number[];
  y: number[];
  vx: number[];
  vy: number[];
};
```

### 9.1. Những bất biến cốt lõi

Với một entity sống có slot `s`:

\[
\operatorname{locations}[s]=(\text{archetype},r)
\]

và:

\[
\operatorname{store}[\text{archetype}].ids[r]=s.
\]

Mọi column của cùng store phải có **cùng độ dài**. Mọi slot sống xuất hiện **đúng một lần** trong toàn bộ store rows. Mỗi slot chết có location `null`.

**Đây là hai chiều của mapping.** Chỉ kiểm tra `location→row` mà không kiểm tra `row→location` có thể bỏ qua duplicate slots hoặc orphan rows.

### 9.2. Vì sao arrays ở đây không phải typed arrays?

Dùng `number[]` giúp ví dụ thể hiện `push/pop` đơn giản và không bị lẫn với cơ chế capacity của typed arrays. Một ECS production có thể dùng typed arrays/chunks, nơi allocate/copy/recycle diễn ra tường minh hơn. **Thuật toán mapping vẫn cần giữ nguyên** nếu đổi storage layout.

## 10. World: tạo entity và kiểm tra handle

```typescript
class World {
  private readonly staticStore: StaticColumns = {
    ids: [], x: [], y: [],
  };

  private readonly movingStore: MovingColumns = {
    ids: [], x: [], y: [], vx: [], vy: [],
  };

  private readonly generations: number[] = [];
  private readonly alive: boolean[] = [];
  private readonly locations: (Location | null)[] = [];
  private readonly freeSlots: number[] = [];

  private structureVersion = 0;

  create(position: Position): Entity {
    this.checkPosition(position);

    let slot = this.freeSlots.pop();

    if (slot === undefined) {
      slot = this.generations.length;
      this.generations.push(1);
      this.alive.push(false);
      this.locations.push(null);
    }

    const row = this.staticStore.ids.length;

    this.staticStore.ids.push(slot);
    this.staticStore.x.push(position.x);
    this.staticStore.y.push(position.y);

    this.alive[slot] = true;
    this.locations[slot] = {
      archetype: "STATIC",
      row,
    };

    this.structureVersion++;
    return {
      slot,
      generation: this.generations[slot],
    };
  }

  private checkPosition(p: Position): void {
    if (
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.y)
    ) {
      throw new Error("Position phải hữu hạn");
    }
  }

  private checkVelocity(v: Velocity): void {
    if (
      !Number.isFinite(v.vx) ||
      !Number.isFinite(v.vy)
    ) {
      throw new Error("Velocity phải hữu hạn");
    }
  }

  private requireLocation(e: Entity): Location {
    if (
      !Number.isSafeInteger(e.slot) ||
      !Number.isSafeInteger(e.generation) ||
      e.slot < 0 ||
      this.generations[e.slot] !== e.generation ||
      this.alive[e.slot] !== true
    ) {
      throw new Error("Stale hoặc invalid Entity handle");
    }

    const location = this.locations[e.slot];

    if (location === null || location === undefined) {
      throw new Error("Registry invariant bị phá");
    }

    return location;
  }

  isAlive(e: Entity): boolean {
    return (
      Number.isSafeInteger(e.slot) &&
      Number.isSafeInteger(e.generation) &&
      e.slot >= 0 &&
      this.alive[e.slot] === true &&
      this.generations[e.slot] === e.generation
    );
  }

  debugLocation(e: Entity): LocationSnapshot {
    const l = this.requireLocation(e);

    // Chỉ là bản chụp vị trí, KHÔNG là stable locator.
    return {
      archetype: l.archetype,
      row: l.row,
      version: this.structureVersion,
    };
  }
```

**Đoạn code trên là phần đầu của class `World`.** Các phần tiếp theo tiếp tục ngay trong cùng class, cuối cùng mới đóng dấu `}`. Khi sao chép để chạy, nối các đoạn code **theo thứ tự** trong một file TypeScript; không chèn phần văn bản giải thích vào class.

### 10.1. Giả định về lỗi cấp phát

Mô hình demo dùng nhiều `push` trên arrays. Nếu một allocation ném lỗi giữa chừng (ví dụ hết bộ nhớ), các cột có thể dài khác nhau. Đoạn code **chưa cung cấp atomic rollback hoặc strong exception guarantee**. Một engine production cần reserve capacities/transactional moves, rollback hoặc crash/abort policy thích hợp và kiểm thử fault injection.

### 10.2. Generation có miền giới hạn

Ở đây generation là JavaScript safe integer. Khi destroy cần chặn generation overflow. Một hệ thật phải chọn cách mã hóa generation/version đủ rộng hoặc quarantine slot không thể tái sử dụng. Không được để generation wrap rồi làm handle cũ hợp lệ trở lại.

## 11. World: xóa row theo swap-and-pop và cập nhật entity bị chuyển

```typescript
  private eraseStaticRow(row: number): void {
    const c = this.staticStore;
    const last = c.ids.length - 1;

    if (row < 0 || row > last) {
      throw new RangeError("STATIC row invalid");
    }

    if (row !== last) {
      const movedSlot = c.ids[last];

      c.ids[row] = movedSlot;
      c.x[row] = c.x[last];
      c.y[row] = c.y[last];

      // Entity bị kéo từ cuối sang row vừa trống.
      this.locations[movedSlot] = {
        archetype: "STATIC",
        row,
      };
    }

    c.ids.pop();
    c.x.pop();
    c.y.pop();
  }

  private eraseMovingRow(row: number): void {
    const c = this.movingStore;
    const last = c.ids.length - 1;

    if (row < 0 || row > last) {
      throw new RangeError("MOVING row invalid");
    }

    if (row !== last) {
      const movedSlot = c.ids[last];

      c.ids[row] = movedSlot;
      c.x[row] = c.x[last];
      c.y[row] = c.y[last];
      c.vx[row] = c.vx[last];
      c.vy[row] = c.vy[last];

      this.locations[movedSlot] = {
        archetype: "MOVING",
        row,
      };
    }

    c.ids.pop();
    c.x.pop();
    c.y.pop();
    c.vx.pop();
    c.vy.pop();
  }
```

### 11.1. Luôn di chuyển *tất cả* cột thuộc cùng row

Giả sử E4 có:

```text
id=E4
Position=(8, 10)
Velocity=(0.5, -0.25)
```

Nếu compaction chuyển `ids` và `Position` nhưng quên `Velocity`, row mới có thể trở thành:

```text
id=E4
Position=(8, 10)
Velocity=(giá trị của entity khác)
```

Đây là một dạng lỗi **identity/data alignment**, không cần tồn tại cached row bên ngoài. Điều kiện SoA là mọi column tại row i cùng thuộc một logical entity.

### 11.2. Cập nhật mapping của entity khác

Lỗi kinh điển:

```typescript
// SAI: chỉ copy dữ liệu, quên sửa registry.
c.ids[row] = c.ids[last];
c.x[row] = c.x[last];
c.y[row] = c.y[last];
// Missing:
// locations[movedSlot] = {archetype:"STATIC",row};
```

Sau thao tác, entity bị kéo vào lỗ trống vẫn có mapping trỏ về row cuối đã bị `pop`. Truy vấn sau đó có thể out-of-range hoặc đọc sai data.

### 11.3. Không có mutation đồng thời giữa các lệnh xóa

Các phương thức ví dụ giả định **không có reader hoặc worker khác** đọc store khi đang copy từng column. Nếu có, một reader có thể nhìn thấy ID từ entity mới nhưng Position từ entity cũ giữa hai phép gán. Cần barrier/lock/snapshot hoặc mô hình owner độc quyền, không chỉ trông chờ mỗi assignment là atomic.

## 12. World: di chuyển entity khi thêm hoặc bỏ Velocity

```typescript
  addVelocity(e: Entity, velocity: Velocity): void {
    this.checkVelocity(velocity);
    const old = this.requireLocation(e);

    if (old.archetype === "MOVING") {
      throw new Error("Entity đã có Velocity");
    }

    const position = {
      x: this.staticStore.x[old.row],
      y: this.staticStore.y[old.row],
    };

    const newRow = this.movingStore.ids.length;

    // Tạo row mới với toàn bộ component được giữ và thêm mới.
    this.movingStore.ids.push(e.slot);
    this.movingStore.x.push(position.x);
    this.movingStore.y.push(position.y);
    this.movingStore.vx.push(velocity.vx);
    this.movingStore.vy.push(velocity.vy);

    // E được resolve về archetype mới.
    this.locations[e.slot] = {
      archetype: "MOVING",
      row: newRow,
    };

    // Khi xóa E khỏi archetype cũ, entity cuối khác có
    // thể được kéo vào row cũ; eraseStaticRow sửa mapping.
    this.eraseStaticRow(old.row);
    this.structureVersion++;
  }

  removeVelocity(e: Entity): void {
    const old = this.requireLocation(e);

    if (old.archetype !== "MOVING") {
      throw new Error("Entity không có Velocity");
    }

    const position = {
      x: this.movingStore.x[old.row],
      y: this.movingStore.y[old.row],
    };

    const newRow = this.staticStore.ids.length;

    this.staticStore.ids.push(e.slot);
    this.staticStore.x.push(position.x);
    this.staticStore.y.push(position.y);

    this.locations[e.slot] = {
      archetype: "STATIC",
      row: newRow,
    };

    this.eraseMovingRow(old.row);
    this.structureVersion++;
  }
```

### 12.1. Một thao tác không được phát trạng thái nửa vời

Trong `addVelocity`:

- E xuất hiện tạm thời trong cả hai stores trong nội bộ phương thức (trước `eraseStaticRow`).
- Registry được chuyển sang store mới trước khi xóa row cũ.
- Bất biến “mỗi entity ở đúng một row” chỉ được đảm bảo **sau toàn bộ thao tác thành công**.

Điều này an toàn cho demo **single-threaded, không re-entrant và cấp phát thành công**. Với concurrent systems hoặc callbacks có thể chạy giữa chừng, phải thiết kế **commit point/atomic structural phase** và bảo vệ readers khỏi trạng thái chuyển tiếp.

### 12.2. Không chỉ là copy dữ liệu byte

Nếu component chứa owner của file handle, native resource, `std::unique_ptr` hoặc object có destructor, thao tác “di chuyển” cần xử lý ownership đúng; `memcpy` mọi field không thay thế được move constructor/destructor trong C++.

Tương tự, nếu component có subscription/timer/secondary index, cần cập nhật lifetime/callback references ngoài row stores. Đoạn demo chỉ chứa numeric Position/Velocity nên chưa minh họa cleanup resources.

### 12.3. Vì sao giữ nguyên generation?

`addVelocity` và `removeVelocity` không destroy entity. Entity vẫn là cùng thực thể trong lifetime hiện tại; generation không thay đổi. Chỉ **location và structural version** thay.

Nếu mỗi lần đổi archetype đều tăng entity generation, các hệ thống khác sẽ thấy handle ổn định bị invalid dù entity chưa chết — đó là lựa chọn contract khác cần biện minh, không phải hành vi tất yếu của ECS.

## 13. World: truy cập theo handle hiện tại và destroy entity

```typescript
  getPosition(e: Entity): Position {
    const l = this.requireLocation(e);

    if (l.archetype === "STATIC") {
      return {
        x: this.staticStore.x[l.row],
        y: this.staticStore.y[l.row],
      };
    }

    return {
      x: this.movingStore.x[l.row],
      y: this.movingStore.y[l.row],
    };
  }

  setPosition(e: Entity, p: Position): void {
    this.checkPosition(p);
    const l = this.requireLocation(e);

    if (l.archetype === "STATIC") {
      this.staticStore.x[l.row] = p.x;
      this.staticStore.y[l.row] = p.y;
    } else {
      this.movingStore.x[l.row] = p.x;
      this.movingStore.y[l.row] = p.y;
    }
  }

  getVelocity(e: Entity): Velocity | null {
    const l = this.requireLocation(e);

    if (l.archetype !== "MOVING") return null;

    return {
      vx: this.movingStore.vx[l.row],
      vy: this.movingStore.vy[l.row],
    };
  }

  updateMoving(dt: number): void {
    if (!Number.isFinite(dt)) {
      throw new Error("dt không hữu hạn");
    }

    const c = this.movingStore;

    // Chỉ cập nhật component values. KHÔNG đổi layout.
    for (let i = 0; i < c.ids.length; i++) {
      c.x[i] += c.vx[i] * dt;
      c.y[i] += c.vy[i] * dt;
    }
  }

  destroy(e: Entity): void {
    const l = this.requireLocation(e);

    if (
      this.generations[e.slot] >= Number.MAX_SAFE_INTEGER
    ) {
      throw new Error("Generation đã đạt giới hạn");
    }

    if (l.archetype === "STATIC") {
      this.eraseStaticRow(l.row);
    } else {
      this.eraseMovingRow(l.row);
    }

    this.locations[e.slot] = null;
    this.alive[e.slot] = false;

    // Invalidate mọi handle cũ tới lifetime này.
    this.generations[e.slot]++;
    this.freeSlots.push(e.slot);
    this.structureVersion++;
  }

  // Đọc trực tiếp row CHỈ để minh họa lỗi cache location,
  // không phải API public cho code nghiệp vụ.
  debugIdAt(
    archetype: Archetype,
    row: number
  ): number | undefined {
    return archetype === "STATIC"
      ? this.staticStore.ids[row]
      : this.movingStore.ids[row];
  }
```

### 13.1. Phân biệt data update và structural update

`setPosition` thay **giá trị** nhưng không di chuyển row, nên không tăng `structureVersion` trong ví dụ. `updateMoving` cũng chỉ cập nhật giá trị; một cached snapshot của **data** có thể cũ, nhưng vị trí storage không đổi.

`create`, `destroy`, `addVelocity` và `removeVelocity` thay membership/layout; chúng tăng structural version.

**Epoch của layout không phải version của tất cả dữ liệu.** Nếu cần đọc một snapshot giá trị nhất quán qua writers, còn cần state/data version, lock, copy hoặc transaction khác.

### 13.2. Không expose arrays nội bộ

Getter trả value objects mới, không trả `number[]` hoặc typed array view. Việc giữ `Position` trả về sau migration là một **snapshot của giá trị**, không phải một writable reference tới live Position. Khi cần cập nhật, gọi `setPosition(handle, newValue)` để resolve vị trí hiện tại.

### 13.3. Không tái sử dụng handle cũ

Khi `destroy` tăng generation, caller giữ `e` cũ không được truy cập vào slot ấy nữa. Nếu `create` dùng lại slot, nó trả handle mới với generation mới.

## 14. World: kiểm tra bất biến toàn cục

Một engine tối ưu cần một chế độ kiểm tra nặng dành cho tests/debug builds, giúp phát hiện sớm lỗi mapping.

```typescript
  assertInvariants(): void {
    const s = this.staticStore;
    const m = this.movingStore;

    if (
      s.ids.length !== s.x.length ||
      s.ids.length !== s.y.length ||
      m.ids.length !== m.x.length ||
      m.ids.length !== m.y.length ||
      m.ids.length !== m.vx.length ||
      m.ids.length !== m.vy.length
    ) {
      throw new Error("SoA columns không đồng độ dài");
    }

    const rows = new Set<number>();

    const checkStore = (
      archetype: Archetype,
      ids: readonly number[]
    ) => {
      for (let row = 0; row < ids.length; row++) {
        const slot = ids[row];
        const location = this.locations[slot];

        if (
          rows.has(slot) ||
          this.alive[slot] !== true ||
          location === null ||
          location === undefined ||
          location.archetype !== archetype ||
          location.row !== row
        ) {
          throw new Error(
            "Broken row→location ở " +
            archetype + ":" + row
          );
        }

        rows.add(slot);
      }
    };

    checkStore("STATIC", s.ids);
    checkStore("MOVING", m.ids);

    let liveCount = 0;

    for (let slot = 0; slot < this.alive.length; slot++) {
      if (this.alive[slot]) {
        liveCount++;

        if (
          !rows.has(slot) ||
          this.locations[slot] === null
        ) {
          throw new Error(
            "Live slot không có row: " + slot
          );
        }
      } else if (this.locations[slot] !== null) {
        throw new Error(
          "Dead slot vẫn có location: " + slot
        );
      }
    }

    if (rows.size !== liveCount) {
      throw new Error("Live count khác số rows");
    }

    const freeSet = new Set(this.freeSlots);

    if (freeSet.size !== this.freeSlots.length) {
      throw new Error("Duplicate free slot");
    }

    for (const slot of this.freeSlots) {
      if (
        !Number.isSafeInteger(slot) ||
        slot < 0 ||
        slot >= this.alive.length ||
        this.alive[slot] !== false ||
        this.locations[slot] !== null
      ) {
        throw new Error("Free list sai");
      }
    }
  }
} // Kết thúc class World.
```

### 14.1. Check hai chiều không được bỏ

Nếu registry của E4 trỏ row 3 nhưng row cuối đã bị pop, kiểm `location→row` sẽ bắt. Nếu một row chứa E4 nhưng registry lại trỏ nơi khác hoặc có hai rows cùng ID, kiểm `row→location` và `rows` sẽ bắt.

### 14.2. Độ phức tạp của invariant checker

Hàm kiểm toàn bộ stores có chi phí \(O(N)\) theo số entity/rows và dùng một `Set` hỗ trợ phát hiện duplicates. Không gọi ở từng iteration của hot kernel production nếu ảnh hưởng SLA; dùng sau structural phases trong tests, debug builds, fuzzing và sample assertions phù hợp.

### 14.3. Những bất biến nâng cao chưa kiểm

Ví dụ chưa xác minh:

- Giá trị mọi cột luôn finite sau khi `updateMoving` với số float cực lớn.
- `freeSlots` chứa **mọi** dead slot đúng một lần.
- Generation luôn safe integer dương trong mọi trạng thái corruption.
- Resource ownership/secondary indices.
- Exception safety khi allocation fail.
- Concurrency/data races.

Một hệ production có thể bổ sung các mục ấy theo contract. Bài tập yêu cầu mở rộng checker để kiểm một số điểm trên.

## 15. Golden tests: chứng minh di chuyển không làm mất danh tính

```typescript
import { strict as assert } from "node:assert";

const world = new World();

const e1 = world.create({ x: 10, y: 20 });
const e2 = world.create({ x: 30, y: 40 });
const e3 = world.create({ x: 50, y: 60 });

world.assertInvariants();

const oldE2Location = world.debugLocation(e2);
const oldE3Location = world.debugLocation(e3);

assert.equal(oldE2Location.row, 1);
assert.equal(oldE3Location.row, 2);

// E2 rời STATIC. E3 bị kéo từ row2 sang row1.
world.addVelocity(e2, { vx: 2, vy: -1 });
world.assertInvariants();

assert.deepEqual(
  world.getPosition(e2),
  { x: 30, y: 40 }
);

assert.deepEqual(
  world.getVelocity(e2),
  { vx: 2, vy: -1 }
);

assert.deepEqual(
  world.getPosition(e3),
  { x: 50, y: 60 }
);

assert.equal(world.debugLocation(e3).row, 1);
assert.equal(
  world.debugIdAt("STATIC", oldE2Location.row),
  e3.slot
);

// Dùng row cũ của E2 bây giờ trả về ID của E3.
assert.notEqual(
  world.debugIdAt("STATIC", oldE2Location.row),
  e2.slot
);

world.updateMoving(2);
assert.deepEqual(
  world.getPosition(e2),
  { x: 34, y: 38 }
);

// E2 quay lại STATIC, vẫn là cùng entity handle.
world.removeVelocity(e2);
world.assertInvariants();

assert.equal(world.getVelocity(e2), null);
assert.deepEqual(
  world.getPosition(e2),
  { x: 34, y: 38 }
);

world.destroy(e1);
world.assertInvariants();

assert.equal(world.isAlive(e1), false);

assert.throws(
  () => world.getPosition(e1),
  /Stale hoặc invalid/
);

const reused = world.create({ x: 99, y: 100 });
world.assertInvariants();

if (reused.slot === e1.slot) {
  assert.notEqual(reused.generation, e1.generation);
}

assert.equal(world.isAlive(e1), false);
assert.deepEqual(
  world.getPosition(reused),
  { x: 99, y: 100 }
);
```

Test cố ý dùng cả tình huống:
- Entity đổi archetype nhưng **giữ Position và handle**.
- Entity khác bị compact dù không trực tiếp add/remove component.
- Bản chụp row cũ trỏ tới entity khác.
- Destroy làm handle cũ bị từ chối.
- Slot có thể được tái sử dụng nhưng generation không quay về giá trị cũ.

### 15.1. Những tests quan trọng phải bổ sung

- Destroy row cuối: không có moved slot.
- Destroy row đầu/middle: có moved slot.
- Xóa/archetype transfer khi mỗi store chỉ có 1 row.
- Add Velocity hai lần: phải reject theo API contract.
- Remove Velocity khi chưa có: phải reject.
- Copy values chính xác sau nhiều lần qua lại giữa stores.
- Chèn, xóa rồi chèn lại slot lặp nhiều lần.
- Các lỗi validation không được làm state thay đổi.
- Snapshot debugLocation có version cũ.
- Fuzz event sequences và so với reference model.

## 16. Tái hiện lỗi “wrong-but-valid” thay vì chỉ kiểm out-of-bounds

Ví dụ có bốn entities trong STATIC:

```typescript
const w = new World();

const a = w.create({ x: 1, y: 1 });
const b = w.create({ x: 2, y: 2 });
const c = w.create({ x: 3, y: 3 });
const d = w.create({ x: 4, y: 4 });

const cachedRowForB = w.debugLocation(b).row;
assert.equal(cachedRowForB, 1);

w.destroy(b);

// Row1 vẫn hợp lệ nhưng giờ chứa D.
assert.equal(w.debugIdAt("STATIC", cachedRowForB), d.slot);
assert.equal(w.isAlive(b), false);

// Handle D vẫn tìm được vị trí mới và đúng giá trị.
assert.deepEqual(w.getPosition(d), { x: 4, y: 4 });
w.assertInvariants();
```

Nếu một subsystem ghi Position qua cachedRowForB mà không kiểm ID/generation, nó sẽ sửa nhầm D. Tất cả indices có thể vẫn thuộc phạm vi mảng và không có exception.

**Đừng chỉ dùng AddressSanitizer, bounds checks hoặc “không crash” làm tiêu chí correctness cho lỗi này.** Cần oracle theo entity ID và invariants mapping.

## 17. Structural version / epoch: biết khi nào snapshot vị trí đã cũ

Một location snapshot có thể gồm:

```typescript
type GuardedLocation = Readonly<{
  archetype: Archetype;
  row: number;
  version: number;
}>;
```

Nếu `World` tăng `structureVersion` khi layout đổi, một consumer có thể kiểm:

```typescript
// Ý tưởng khái niệm:
// if (cached.version !== world.currentStructureVersion) {
//   cached = world.debugLocation(entity);
// }
```

Lưu ý ví dụ `World` hiện chỉ cung cấp `debugLocation`; phiên bản production có thể thêm `getStructureVersion()` hoặc API `resolveGuarded(handle,cached)` không expose arrays raw. Quan trọng là **không cho caller tự đọc/ghi row** chỉ vì version có vẻ bằng nhau.

### 17.1. Epoch giải quyết và không giải quyết điều gì?

Giải quyết:

- Phát hiện cache vị trí đã cũ sau một structural change được ghi nhận.
- Vô hiệu hóa iterators/snapshots trong phạm vi epoch.
- Bắt lỗi structural mutation xảy ra giữa hai pha quét.

Không tự giải quyết:

- Dữ liệu bị update tại **cùng row** nhưng version không đổi.
- Entity bị destroy rồi slot tái sử dụng nếu handle thiếu generation.
- Race nếu reader so version rồi writer đổi layout ngay sau đó.
- Version overflow/wrap.
- Một subsystem quên tăng version khi compact.
- Thời điểm resource cũ đủ an toàn để free khi reader còn giữ borrowed view.

### 17.2. Per-world và per-chunk epochs

Một `structureVersion` cho cả world đơn giản nhưng có thể khiến **mọi** cached location invalid khi chỉ một chunk khác thay đổi. Cách tinh hơn dùng per-archetype/per-chunk epoch hoặc stable chunk handles, nhưng:

- Phải xác định chính xác thao tác nào invalid reference nào.
- Per-chunk ID cũng có thể tái sử dụng và cần generation.
- Relocation giữa chunks cần cập nhật registry đúng cả hai phía.
- Tăng complexity của cache và concurrency.

Chỉ tối ưu granularity khi có bằng chứng epoch toàn cục gây chi phí đáng kể.

## 18. Query iterator và structural mutation

Một ECS system quét tất cả MOVING entities:

```typescript
// Ý tưởng nguy hiểm nếu for-loop trực tiếp đọc mảng nội bộ:
for (let row = 0; row < moving.ids.length; row++) {
  const entityId = moving.ids[row];

  if (shouldRemoveVelocity(entityId)) {
    moveToStatic(entityId); // swap-and-pop moving row
  }
}
```

Khi xóa row `i`, entity cuối có thể bị chuyển vào `i`. Sau `row++`, vòng lặp bỏ qua entity vừa được chuyển; nếu iterator giữ pointer tới chunk cũ, có thể còn nguy hiểm hơn.

### 18.1. Ba chiến lược phổ biến

1. **Deferred command buffer:** system ghi `RemoveVelocity(e)`, cuối phase mới thực hiện trong structural barrier.
2. **Xử lý tại chỗ với kiểm soát chỉ số:** sau swap-and-pop, **không tăng i** nếu row i cần được xử lý lại; phải tránh xử lý trùng và xác định semantics.
3. **Snapshot entity handles:** copy IDs/generations trước khi chạy; khi áp command, validate mỗi handle; snapshot không có nghĩa state không đổi.

### 18.2. Command buffer không tự cho đúng nếu thứ tự không rõ

Nếu có:

```text
AddVelocity(E1)
RemoveVelocity(E1)
Destroy(E1)
```

cần policy:

- Áp command theo thứ tự được ghi?
- Có dedup hoặc last-write-wins không?
- Lệnh sau destroy bị từ chối, bỏ qua hay ghi lỗi?
- Có hệ thống khác đọc state giữa các lệnh không?
- Query membership cập nhật tại barrier nào?
- Nếu một command fail, batch rollback hay tiếp tục?

Đây là **hợp đồng trạng thái**, không phải chi tiết hiệu năng.

## 19. Command buffer: hoãn đổi layout tới ranh giới pha

Trong hệ ECS, một cách làm thường dùng là cho systems **đọc/ghi component values trong một phase có layout ổn định**, đồng thời ghi lại các yêu cầu thay đổi structure vào command buffer. Sau khi toàn bộ readers/writers đã hoàn tất, coordinator áp các commands.

```mermaid
flowchart LR
    A["Frame N: immutable membership/query scope"] --> B["Systems đọc/ghi component values"]
    B --> C["Command buffer: spawn/add/remove/destroy"]
    C --> D["Structural barrier"]
    D --> E["Apply commands + update mappings/epochs"]
    E --> F["Assert invariants / publish snapshot"]
    F --> G["Frame N+1: re-resolve handles"]
```

### 19.1. Contract của command

```typescript
type StructuralCommand =
  | Readonly<{
      kind: "ADD_VELOCITY";
      entity: Entity;
      velocity: Velocity;
    }>
  | Readonly<{
      kind: "REMOVE_VELOCITY";
      entity: Entity;
    }>
  | Readonly<{
      kind: "DESTROY";
      entity: Entity;
    }>;

function applyStructuralCommands(
  world: World,
  commands: readonly StructuralCommand[]
): void {
  // Hợp đồng ví dụ: áp TUẦN TỰ theo thứ tự đã ghi.
  // Không có atomic rollback nếu command giữa chừng fail.
  for (const command of commands) {
    switch (command.kind) {
      case "ADD_VELOCITY":
        world.addVelocity(
          command.entity,
          command.velocity
        );
        break;

      case "REMOVE_VELOCITY":
        world.removeVelocity(command.entity);
        break;

      case "DESTROY":
        world.destroy(command.entity);
        break;
    }
  }

  world.assertInvariants();
}
```

Code giả định command buffer đã được tập hợp sau barrier và không còn system nào sử dụng row pointers cũ. **Chưa có rollback giao dịch**: nếu command thứ ba throw, hai command trước đã thay world. Production phải có policy fail-fast, prevalidation, transactional staging, compensating actions hoặc model deterministic cho các command conflicts.

### 19.2. Đối chiếu handle trước và sau barrier

Một system đang cập nhật E1 có thể ghi command `Destroy(E1)`. Sau barrier, handle E1 bị invalid. Một system khác giữ handle này nhưng chưa hủy sẽ nhận lỗi rõ khi gọi `getPosition`. Nếu nó giữ dense row thay vì handle, nó có thể sửa entity khác mà không có cơ chế nhận biết.

### 19.3. Barrier không đồng nghĩa mọi truy vấn có snapshot bất biến

Barriers bảo vệ **structural changes**. Nếu nhiều systems vẫn đồng thời sửa Position.x, cần thiết kế ownership và data synchronization riêng. Có thể chọn:

- Chunks khác nhau có owner độc quyền.
- Read-only snapshots và output buffers tách biệt.
- System dependency graph: writer xong rồi reader mới chạy.
- Atomic operations khi thật sự cần và phù hợp kiểu dữ liệu.
- Double buffering theo frame.

## 20. Sự khác nhau giữa cached value, cached index và borrowed reference

Có ba cách lưu “thứ vừa đọc”:

```typescript
const location = world.debugLocation(e2);
const value = world.getPosition(e2);
const handle = e2;
```

- `location`: **snapshot vị trí**. Sau structural change có thể không còn trỏ tới E2.
- `value`: **snapshot giá trị**. Nó vẫn chứa `x/y` như lúc đọc nhưng không tự cập nhật khi Position thay đổi.
- `handle`: **danh tính có generation**. Khi E2 còn sống, có thể resolve vị trí mới; khi E2 bị destroy, bị từ chối.

### 20.1. Tùy mục tiêu mà chọn cái gì

| Nhu cầu | Lựa chọn phù hợp | Giới hạn |
| --- | --- | --- |
| Tính toán trong cùng inner loop, layout được pin | Row/index hiện tại | Chỉ trong scope bất biến |
| Tham chiếu entity qua nhiều frames | Stable handle có generation | Phải resolve, handle có thể chết |
| Gửi báo cáo ra API | Immutable value DTO với business ID | Không tự đại diện live state |
| Snapshot/debug replay | Versioned immutable snapshot | Cần chính sách lifetime/retention |
| Caching kết quả query | IDs + source revision/epoch | Invalidate khi layout/data đổi |
| Phân tích kernel SoA | Borrowed column views trong một phase | Không giữ sau barrier/buffer replace |

### 20.2. Đừng nhầm immutable object với snapshot nhất quán

`Object.freeze({x,y})` giúp không sửa object được freeze theo cách thông thường, nhưng không chứng minh cặp `x/y` được đọc **cùng một trạng thái logic** nếu writer đồng thời cập nhật hai cột. Cần snapshot/lock/phase/synchronization để hai giá trị nhất quán ngay từ lúc lấy.

### 20.3. API tốt nên làm sai khó hơn

Thay vì public:

```typescript
// DỄ LẠM DỤNG:
function getRow(entity: Entity): number;
function getRawColumns(): {x: Float64Array; y: Float64Array};
```

có thể cung cấp:

```typescript
// CÓ RANH GIỚI:
function getPosition(entity: Entity): Position;
function setPosition(entity: Entity, value: Position): void;

// Hoặc trong kernel:
// withPinnedChunk(chunkHandle, view => { /* no structural mutation */ });
```

`withPinnedChunk` ở đây là **API gợi ý**, chưa có implementation. Để an toàn cần thật sự khóa/pin/giữ snapshot và không cho callback giữ raw view sau khi scope kết thúc.

## 21. C++: `std::vector` reallocation làm pointer/reference cũ không hợp lệ

Trong C++, `std::vector<T>` lưu elements liên tiếp. Khi vector cần dung lượng lớn hơn capacity, nó có thể **cấp vùng nhớ mới và di chuyển/copy elements**.

```cpp
#include <vector>
#include <cstddef>

void example() {
    std::vector<int> values{10, 20, 30};

    int* oldPtr = &values[1]; // trỏ vào storage hiện tại

    // Yêu cầu capacity MỚI lớn hơn capacity hiện tại:
    // nếu thành công, vector sẽ cấp phát vùng mới,
    // các pointer/reference/iterator cũ tới elements invalid.
    values.reserve(values.capacity() + 1);

    // TUYỆT ĐỐI KHÔNG:
    // int x = *oldPtr;  // Undefined behavior.

    // Nếu cần, resolve lại theo index sau thao tác.
    int current = values[1];
    (void)current;
}
```

### 21.1. `reserve` không “cố định con trỏ mãi”

`reserve(n)` có thể giảm số lần reallocation khi dự báo n, nhưng:

- Nếu sau đó vượt capacity, reallocation vẫn có thể xảy ra.
- `erase/insert` có thể invalid iterators/references liên quan ngay cả khi không reallocate.
- `shrink_to_fit` có thể thay storage theo quy tắc container.
- Khi vector bị destroy hoặc phần tử bị erase, reference tới element đã kết thúc lifetime luôn không hợp lệ.

Dùng capacity planning cho hiệu năng và giảm reallocation, **không dùng nó như hợp đồng tham chiếu lâu dài** nếu layout vẫn có thể đổi.

### 21.2. `erase` làm dịch chuyển phần tử

`std::vector::erase` làm các elements sau vị trí xóa di chuyển. Theo quy tắc của vector, iterators/references tại hoặc sau vị trí xóa bị invalid, kể cả `end()` cũ. Một con trỏ từng trỏ đến phần tử i có thể còn nằm trong vùng allocated nhưng không còn là phần tử logic cũ.

### 21.3. Index cũng không tự ổn định

Chuyển từ pointer sang `size_t index` giải quyết chuyện địa chỉ thay đổi do reallocation nếu element vẫn giữ cùng logical index. Nhưng sau `erase(1)`, index 2 có thể trỏ tới phần tử vốn ở index 3. Cần stable identity mapping và update logic, không chỉ thay loại biến.

## 22. C++ container khác: mỗi loại có hợp đồng invalidation riêng

| Container | Điều cần nhớ |
| --- | --- |
| `std::vector` | Liên tiếp; reallocation invalidates tất cả refs/iterators tới elements; erase ảnh hưởng tại/sau vị trí |
| `std::deque` | Nhiều thao tác insert/erase có quy tắc invalidation phức tạp, không coi mọi iterator/reference ổn định |
| `std::list` | Nodes không đổi vị trí do insert ở nơi khác; iterator/reference tới node bị erase vẫn invalid |
| `std::unordered_map` | Rehash invalidates iterators, nhưng thông thường không invalidates references/pointers tới elements; erase invalidates element bị xóa |
| `std::map` | Node-based, insert thường giữ iterators/references của nodes khác; erase invalidates node bị xóa |
| Custom arena/pool | Hoàn toàn phụ thuộc lifetime, compaction và resource/lease protocol |

Bảng chỉ nêu những tính chất tổng quát của các container tiêu chuẩn. **Đọc đúng quy tắc invalidation của operation cụ thể**, đặc biệt với `deque`, `swap`, `move assignment`, allocator và node extraction.

### 22.1. Indirection giảm một kiểu invalidation nhưng tạo kiểu khác

Một chiến lược:

```cpp
#include <memory>
#include <vector>

struct EntityData {
    int hp;
};

std::vector<std::unique_ptr<EntityData>> entities;
```

Khi vector di chuyển các `unique_ptr` do reallocation, heap-allocated `EntityData` thường **không bị di chuyển** chỉ vì unique_ptr đổi vị trí. Tuy nhiên:

- Nếu unique_ptr bị xóa/reset, con trỏ trần tới EntityData invalid.
- Nếu entity data được compact/recreated ở nơi khác, pointer vẫn có thể stale.
- Thêm indirection làm truy cập có thể kém cache locality hơn packed components.
- Lưu một pointer trực tiếp không bảo vệ khỏi **logical lifetime** kết thúc.

Trong DOP, giải pháp thường là stable handle → location, nhằm vừa giữ dense storage vừa quản lý invalidation rõ.

## 23. Rust: borrow checker ngăn một số lỗi pointer, không sửa index lỗi thời

Rust safe references và borrowing rules giúp chặn nhiều trường hợp mutate container trong lúc reference còn được mượn theo cách không an toàn. Nhưng **một số nguyên index** vẫn là dữ liệu hợp lệ về kiểu ngay cả khi logic của nó không còn đúng.

```rust
fn main() {
    let mut ids = vec!["E1", "E2", "E3", "E4"];

    let cached_index_of_e2 = 1usize;

    // swap_remove thay row1 bằng phần tử cuối, giảm len.
    let removed = ids.swap_remove(1);

    assert_eq!(removed, "E2");
    assert_eq!(ids, vec!["E1", "E4", "E3"]);

    // Không crash: index 1 vẫn trong phạm vi,
    // nhưng đó là E4, không phải E2.
    assert_eq!(ids[cached_index_of_e2], "E4");
}
```

### 23.1. Borrowing khác logical identity

Rust có thể chặn code tương tự:

```rust
// Đoạn này được trình bày như anti-pattern không compile
// nếu reference còn được dùng sau mutation:
// let current = &ids[1];
// ids.swap_remove(1);
// println!("{}", current);
```

Borrow checker ngăn một tập lỗi về alias/mutation của references. Nhưng nó **không tự biết** rằng `cached_index_of_e2=1` có nghĩa “luôn là E2”. Sau `swap_remove`, integer 1 vẫn là integer hợp lệ.

### 23.2. Safe Rust vẫn cần generational handles

Một slot map hoặc ECS lưu handles có generation/version vẫn hữu ích để ngăn một ID cũ trỏ vào slot được tái sử dụng. Rust crates cung cấp nhiều cấu trúc tương tự, nhưng implementation/version cụ thể có semantics riêng. Không phải mọi `usize` index trong `Vec` tự biến thành generational key.

### 23.3. Raw pointers và unsafe

Trong `unsafe` Rust, nếu giữ raw pointer vào buffer rồi làm `Vec` reallocate, dereference pointer cũ có thể gây undefined behavior. Những điều kiện memory safety phải được chứng minh theo lifetime/aliasing của Rust; cách tránh thường là **không giữ raw pointer qua một mutation có thể invalid nó**.

## 24. `ArrayBuffer`, typed-array views và việc buffer bị chuyển/đổi

Trong JavaScript, một `Uint8Array` có thể chỉ là view lên một `ArrayBuffer`. Các khả năng cần phân biệt:

- `subarray`: tạo view chia sẻ backing store.
- `slice` của `Uint8Array`: sao chép giá trị sang typed array mới.
- `ArrayBuffer` transfer: chuyển ownership backing storage sang đối tượng mới, buffer nguồn bị **detached** theo semantics.
- Resizable `ArrayBuffer`: một số view/offset có thể đổi độ dài hiệu lực sau resize, tùy cách view được tạo và hỗ trợ runtime.
- `SharedArrayBuffer`: memory có thể được chia sẻ giữa agents/threads, đòi synchronization; không có cùng semantics detach/transfer như ordinary ArrayBuffer.

### 24.1. Ví dụ chuyển buffer làm view nguồn không dùng được

```typescript
const buffer = new ArrayBuffer(16);
const view = new Uint8Array(buffer);

view[0] = 42;

const moved = structuredClone(
  { bytes: buffer },
  { transfer: [buffer] }
);

// Ordinary ArrayBuffer nguồn đã bị detached.
console.log(buffer.byteLength); // 0

const received = new Uint8Array(moved.bytes);
console.log(received[0]); // 42

// Không tiếp tục đọc/ghi qua "view" cũ như một buffer hợp lệ.
// Hành vi truy cập detached view phụ thuộc operation/API.
```

`structuredClone` với transfer được hỗ trợ trong các runtime hiện đại, nhưng availability/typing phải kiểm tra ở môi trường đích. Ví dụ cố ý không khai thác view nguồn sau detach.

### 24.2. Row index và backing buffer là hai chiều khác

Ngay cả khi `row=5` chưa đổi, nếu hệ thống thay toàn bộ typed array buffer, một view cũ giữ **storage cũ** có thể không đại diện authoritative state. Ngược lại, buffer chưa đổi nhưng compact rows thì index vẫn có thể sai entity.

Cần phân biệt:

\[
(\text{storage identity},\ \text{row},\ \text{epoch})
\]

thay vì chỉ lưu `row`.

### 24.3. Zero-copy cần owner

Một borrowed `subarray` có thể phù hợp trong hot loop khi buffer được pin, không resize/transfer/recycle trong scope. Nếu trả view ra ngoài rồi pool tái sử dụng backing store, consumer có thể thấy dữ liệu bị thay đổi “bí ẩn” dù vẫn truy cập cùng view object.

**Zero-copy là hợp đồng quyền sở hữu và thời gian sống, không chỉ là tiết kiệm một lệnh copy.**

## 25. Di chuyển giá trị chứa tài nguyên: không được copy bytes tùy tiện

Khi chuyển components hoặc elements, nhiều kiểu không phải plain-old numeric data.

Ví dụ một C++ component:

```cpp
#include <memory>
#include <cstddef>

struct ResourceComponent {
    std::unique_ptr<int[]> data;
    std::size_t length;
};
```

Nếu copy bits của `std::unique_ptr` bằng `std::memcpy` để “di chuyển component”, có thể tạo ra hai objects cùng nghĩ rằng chúng sở hữu cùng allocation, dẫn đến double-free hoặc phá quy tắc lifetime. Đây là **undefined behavior/vi phạm object model** đối với kiểu non-trivial, không phải một optimization được phép.

### 25.1. Dùng move semantics đúng hợp đồng

```cpp
#include <utility>
#include <vector>

void moveElement(
    std::vector<ResourceComponent>& src,
    std::vector<ResourceComponent>& dst,
    std::size_t index
) {
    // Đây chỉ là mô hình: cần bounds, allocation/exception
    // guarantees và cập nhật entity-location mapping ngoài hàm.
    dst.push_back(std::move(src.at(index)));

    // src[index] trở thành moved-from object hợp lệ,
    // nội dung cụ thể phải tuân type contract.
    // Việc xóa row src sau đó cần xử lý đồng bộ cả cột ID.
}
```

**Chưa được gọi là thuật toán ECS hoàn chỉnh.** Trong thực tế phải:
- Đảm bảo target row được tạo thành công trước khi commit mapping hoặc rollback khi fail.
- Xử lý destructor/cleanup của components bị loại.
- Đảm bảo move operations có exception safety tương ứng.
- Update mapping của entity được chuyển và entity bị compact.
- Không giữ raw references qua các lần di chuyển phá lifetime.

### 25.2. Trường hợp plain numeric columns

`Float32Array`/`Int32Array` có thể dùng copy theo chỉ số hoặc typed array operations cho raw numeric payload theo contract. Nhưng ngay cả khi **bytes copy đúng**, nếu `entityId→row` sai thì data vẫn gắn nhầm thực thể.

### 25.3. Tham chiếu nội bộ tới object khác

Một component có thể giữ pointer/handle tới entity khác. Di chuyển chính component không nhất thiết làm target entity đổi ID; nhưng pointer trần tới vị trí component target có thể stale. Nên dùng stable entity handle/lookup theo generation, không nhúng raw row address của entity khác vào dữ liệu lâu dài.

## 26. SoA: “đồng bộ cột” là bất biến không thể bỏ

Structure of Arrays lưu:

```text
row:       0        1        2
id:       E1       E2       E3
x:        10       20       30
y:         1        2        3
vx:      0.1      0.2      0.3
vy:      1.1      1.2      1.3
```

Nếu sort mỗi cột độc lập theo giá trị, association giữa fields biến mất:

```typescript
// ANTI-PATTERN: sắp xếp một cột riêng lẻ.
x.sort((a, b) => a - b);
vx.sort((a, b) => a - b);
// Từ đây vx[i] không chắc thuộc cùng entity với x[i].
```

### 26.1. Cách đúng: sort row permutations

Một hướng:

```typescript
type Columns = Readonly<{
  ids: readonly string[];
  x: readonly number[];
  vx: readonly number[];
}>;

function sortedRowsByX(c: Columns): Columns {
  const n = c.ids.length;

  if (c.x.length !== n || c.vx.length !== n) {
    throw new Error("Columns không đồng độ dài");
  }

  const indices = Array.from(
    { length: n },
    (_, i) => i
  );

  indices.sort((a, b) =>
    c.x[a] - c.x[b] ||
    (c.ids[a] < c.ids[b] ? -1 : c.ids[a] > c.ids[b] ? 1 : 0)
  );

  return {
    ids: indices.map(i => c.ids[i]),
    x: indices.map(i => c.x[i]),
    vx: indices.map(i => c.vx[i]),
  };
}
```

Đây là phiên bản tạo **copy mới**, không mutate input, và giữ đồng bộ các cột. Với production cần xác định NaN/nonfinite values, sorted order, memory overhead và cập nhật `idToRow` khi dùng output làm authoritative storage. Hàm không tự cập nhật một registry ở bên ngoài.

### 26.2. Sort chi phí và pointer stability

Sort/compact có thể cải thiện locality cho một query nhưng vô hiệu hóa cached row indices. Nếu có nhiều subsystem giữ references, phải:

- Sort ở phase an toàn.
- Tạo permutation mapping oldRow→newRow.
- Rebuild/update ID→row index.
- Invalidate cached locations.
- Không để readers dùng old layout trong lúc sort.

### 26.3. Không nhầm “các cột cùng length” với “các cột cùng entity”

Hai columns có độ dài bằng nhau vẫn có thể bị hoán đổi nhầm một vài rows. Vì vậy checker cần so **ID alignment và expected values theo stable ID**, không chỉ lengths.

## 27. SIMD và batch kernels: pointer hợp lệ trong pha nào?

Một kernel SIMD thường giả định:

- Các cột có địa chỉ cơ sở và stride ổn định trong thời gian xử lý.
- Số phần tử/quy mô chunk không đổi trong vòng loop.
- Các lanes chỉ đọc/ghi vùng được phép.
- Tail handling không vượt buffer.
- Không worker nào thay layout/cấp lại buffer giữa kernel.

Nếu một system thêm Velocity và làm movingStore reallocate trong lúc kernel đang giữ pointer tới x/vx:

```text
Worker A: loads base pointer + row range
Worker B: add component → reallocates/moves columns
Worker A: continues reading old pointer
```

Trong native code, đọc pointer cũ có thể dẫn tới undefined behavior. Trong managed runtime, view cũ có thể trỏ tới storage cũ (nếu vẫn reachable) và tính trên dữ liệu không còn authoritative; hoặc bị detach/resize và không còn hợp lệ.

### 27.1. Không giữ raw view qua structural barrier

Hợp đồng tốt:

```text
Acquire chunk lease/snapshot
  → run kernel on stable columns
  → release lease
  → structural barrier
  → mutate/migrate/compact
  → publish new structure epoch
```

Nếu một kernel cần giữ data qua nhiều frames, nó có thể sở hữu **một snapshot độc lập** hoặc stable buffer pool lease có owner, chứ không giữ pointer borrow vô thời hạn.

### 27.2. Kích thước tail cần được test

Với vector width \(W\), thử:

\[
N\in\{0,1,W-1,W,W+1,2W-1,2W,2W+1\}.
\]

Nếu chunk bị compact khiến `N` giảm trong vòng loop, tail mask cũ có thể truy cập row đã xóa hoặc row của entity khác. Sự đúng đắn không chỉ là bounds mà còn **row ownership** và epoch.

### 27.3. Tính toán nhanh hơn không có nghĩa layout đúng

Một kernel dùng AVX/SIMD có thể trả output nhanh hơn nhiều nhưng vẫn sai nếu input columns mất alignment theo ID sau một migration. Nên giữ scalar/reference implementation để so per-entity values ở test, và chỉ benchmark khi invariants PASS.

## 28. Sparse set và dense/sparse mapping cũng có vấn đề stale index

Một sparse set điển hình có:

```text
denseEntities[]  = [E1, E5, E8]
denseValues[]    = [V1, V5, V8]
sparse[E1]       = 0
sparse[E5]       = 1
sparse[E8]       = 2
```

Khi xóa E5 bằng swap-and-pop:

```text
denseEntities[]  = [E1, E8]
denseValues[]    = [V1, V8]
sparse[E8]       = 1
sparse[E5]       = absent
```

Nếu quên sửa `sparse[E8]`, lookup E8 còn thấy row 2 đã out-of-range.

### 28.1. Kiểm tra cả chiều sparse→dense và dense→sparse

Bất biến:

\[
denseEntities[sparse[e]]=e
\]

cho mọi entity e đang có component, và:

\[
sparse[denseEntities[r]]=r
\]

cho mọi dense row r.

Không được coi giá trị mặc định 0 trong sparse array là “không tồn tại”, vì row 0 có thể hợp lệ. Cần occupancy bit, sentinel ngoài miền, generation hoặc một mapping representation rõ.

### 28.2. Tái sử dụng ID/generation

Nếu sparse[E5] đã xóa nhưng một handle E5 cũ còn tồn tại và slot entity index được dùng lại, cần generation check ở entity registry. Sparse set chỉ giải quyết **component presence/index**, không tự đảm bảo entity identity qua reuse.

### 28.3. Hai level indirection không tự xấu

`EntityHandle→EntityRegistry→ComponentDenseRow` thêm một bước truy cập so với cached pointer, nhưng đổi lại:

- Stable logical references qua compaction.
- Dense scan cho hot component systems.
- Detection của stale entity handles.
- Debug instrumentation và invariants.

Hãy đo workload thật thay vì bỏ toàn bộ indirection chỉ vì muốn tối ưu một lookup.

## 29. Vị trí trong database và pagination không phải business ID

Một lỗi tương tự xuất hiện ở tầng SQL: một client lưu “dòng thứ 100” như thể đó là khách hàng cố định.

```sql
-- Không có ORDER BY: thứ tự không được cam kết.
SELECT customer_id, amount_minor
FROM transactions
LIMIT 1 OFFSET 100;
```

Ngay cả khi có `ORDER BY created_at` nhưng timestamps trùng, thứ tự ties chưa xác định nếu thiếu tie-breaker. Nếu có insert/delete trong lúc phân trang, `OFFSET 100` có thể trỏ tới record khác.

### 29.1. Dùng stable keys và thứ tự đầy đủ

```sql
SELECT transaction_id, created_at, amount_minor
FROM transactions
WHERE tenant_id = $1
ORDER BY created_at DESC, transaction_id DESC
LIMIT 100;
```

Muốn trang sau theo keyset, có thể dùng cursor gồm `created_at` và `transaction_id` theo cùng hướng sort và scope; nhưng keyset **không tự tạo snapshot bất biến** khi rows có thể cập nhật sort keys.

### 29.2. DB physical row location cũng không là identity bền vững

Trong PostgreSQL, `ctid` là vị trí vật lý của một row version trong table. Nó có thể đổi qua update/vacuum full và các thao tác tổ chức storage; không dùng làm business key lâu dài. Hệ quản trị khác có các row identifiers/physical locators với contract riêng.

Nên dùng primary key và revision/version; không lưu file offset hoặc row number như identity xuyên migrations.

### 29.3. Stable business ID cũng cần chống đổi nghĩa

Nếu source tái sử dụng cùng ID cho một thực thể khác hoặc ứng dụng cache version cũ, chỉ có ID có thể chưa đủ. Một contract có thể cần `{id,revision}`, source watermark, record generation hoặc explicit tombstone semantics.

## 30. Object pools, arenas và “trả buffer về pool”

Một pool tái sử dụng slots/buffers vì hiệu năng. Ví dụ:

```text
Borrow buffer slot 4 → Request A
Release slot 4
Borrow buffer slot 4 → Request B
```

Một raw reference từ Request A tới slot 4 có thể vẫn trỏ tới **vùng địa chỉ hợp lệ**, nhưng giờ thuộc Request B.

Đây là một dạng **use-after-release về mặt ownership**, dù không phải lúc nào cũng bị phát hiện bằng memory-safety tools trong managed runtime.

### 30.1. Lease tokens với generation

Có thể định nghĩa:

```typescript
type BufferLease = Readonly<{
  poolId: string;
  slot: number;
  generation: number;
}>;
```

Pool xác thực generation và trạng thái `BORROWED` trước mọi thao tác. Khi release, generation tăng trước khi slot được tái sử dụng; lease cũ bị từ chối.

### 30.2. Không dùng token như quyền truy cập thô

Nếu API đồng thời trả mutable `Uint8Array` view trực tiếp và người gọi giữ view sau release, kiểm tra token ở API chính **không ngăn** họ sửa view ấy. Cần một trong các cơ chế:

- Không expose mutable view ra ngoài phạm vi borrow.
- Clone khi cần snapshot tồn tại lâu.
- Detach/transfer khi runtime và thiết kế cho phép.
- Chặn reuse cho đến khi tất cả readers release.
- Dùng ownership/borrow checker ở ngôn ngữ phù hợp.

### 30.3. Zero-copy không có nghĩa không cần lifecycle

Một tối ưu tránh copy có thể đổi chi phí CPU thành chi phí quản lý lifetime và độ phức tạp concurrency. Phải đo cả memory retention, lease contention, GC/native allocations và nguy cơ use-after-release.

## 31. Concurrency: đọc version rồi đọc row vẫn có thể race

Một ý tưởng có vẻ an toàn:

```text
Reader:
  v1 = world.version
  row = world.locations[entity]
  read component[row]
  v2 = world.version
  if v1 == v2 then accept
```

**Không tự an toàn.** Vì writer có thể di chuyển/free storage ngay khi reader đang đọc. Với ngôn ngữ có data race undefined behavior như C++/Rust ở vùng non-atomic, kiểm version sau khi đọc **không hợp thức hóa** data race. Với shared memory trong JS, các reads không được đồng bộ có thể thấy partial changes.

### 31.1. Cần memory model/synchronization đúng

Các chiến lược:

- **Read/write lock:** writer có exclusive lock khi đổi layout, reader giữ shared lock trong scope.
- **Phase barrier:** workers kết thúc hệ thống đọc trước khi coordinator migrate.
- **Immutable snapshots/copy-on-write:** readers dùng version cũ còn sống; writer publish version mới.
- **RCU/epoch reclamation:** writer giữ storage cũ cho tới khi readers đang dùng xong; cần implementation memory ordering chính xác.
- **Stable pin/lease:** không cho realloc/free chunk đang được borrowed.
- **Actor ownership:** một owner thread quản lý structure, các workers gửi commands và nhận value snapshots.

### 31.2. ABA trên slot và row

Nếu một row bị xóa, lại được cấp cho entity khác, rồi version được wrap trở về cùng giá trị, một cached locator có thể tưởng không đổi. Generation/version đủ rộng và cơ chế quarantine slot giảm rủi ro; nhưng **không dùng counter hữu hạn có khả năng wrap mà không có policy** nếu tính đúng đắn phụ thuộc vào nó.

### 31.3. Không “fix” bằng atomic trên một cột

Atomic load/store của `x[row]` không giải quyết mapping giữa `entityId` và `row` hoặc việc cả Position.x/y phải thuộc **cùng entity**. Atomicity của một field khác tính nhất quán cấu trúc của toàn entity row.

### 31.4. Tiến trình di chuyển cần commit point

Một operation chuyên nghiệp thường gồm:

1. Xác nhận owner và entity handle.
2. Chuẩn bị destination capacity/resources.
3. Copy/move các components theo lifecycle.
4. Commit authoritative mapping và query membership.
5. Đồng bộ/gỡ source row; update displaced entity mapping.
6. Publish version/barrier sau khi invariant hoàn chỉnh.
7. Chỉ reclaim storage cũ khi không còn reader hợp lệ.

Trình tự thực có thể khác theo engine, nhưng **mọi reader chỉ được thấy một trạng thái đã commit hợp lệ**, không phải rows đang nửa di chuyển.

## 32. Những lựa chọn thiết kế và chi phí

| Phương án | Ưu điểm | Bất lợi/rủi ro |
| --- | --- | --- |
| Cached raw pointer/index dài hạn | Lookup nhanh | Stale sau move/delete, khó kiểm soát lifetime |
| Resolve stable ID mỗi lần | Rõ correctness, dễ giám sát | Thêm indirection/lookup |
| Generational handles | Chống slot reuse alias | Phải quản lý generation/overflow |
| Structural epoch | Phát hiện cached locator cũ | Invalidations thô, chưa tự đồng bộ concurrency |
| Dense swap-and-pop | O(1) xóa row, locality tốt | Không giữ thứ tự, phải remap entity cuối |
| Tombstone/mark deleted | Giảm row movement tức thời | Lỗ trống, fragmentation, cần compaction sau |
| Node-based stable addresses | Reference ổn hơn qua insert | Kém locality, allocation/indirection |
| Immutable versioned snapshot | Readers ổn định | Copy/retention/GC, nhiều versions |
| Deferred commands/barriers | Quy tắc mutation rõ | Latency áp commands và batch semantics |
| Pinned chunks/leases | Kernel an toàn trong scope | Có thể chặn compaction hoặc giữ memory lâu |
| External stable IDs + query | Đơn giản ở biên API/DB | Cần index/snapshot/revision hợp lệ |

### 32.1. Không có một lựa chọn tối ưu mọi trường hợp

Nếu một algorithm chạy hàng nghìn phép tính trên chunk ổn định trong 1 frame, direct indices trong scope có thể là tối ưu hợp lý. Nếu một UI/reference tồn tại qua nhiều frame và structural changes, handle ổn định thường an toàn hơn.

**Thiết kế tốt phân biệt “bên trong pha tính toán” và “bên ngoài ranh giới lifetime”.** Có thể dùng indices cực nhanh bên trong hot loop và chỉ expose handles ở ngoài.

### 32.2. Khi nào không nên compact ngay?

Có thể chọn tombstones + periodic compaction nếu:

- Readers cần giữ vị trí tương đối trong một thời gian.
- Structural churn rất cao làm di chuyển quá đắt.
- Compaction có thể chạy ở barrier khác.
- Memory fragmentation còn trong budget.
- Hợp đồng ID/handle vẫn đúng.

Tombstones không có nghĩa “không bao giờ phải invalidate”. Khi periodic compaction cuối cùng xảy ra, mọi cached row vẫn phải được xử lý.

## 33. Property-based và model-based testing cho lỗi stale location

Golden tests tìm một ví dụ; model-based tests kiểm tra **nhiều chuỗi thao tác**.

### 33.1. Reference model độc lập với layout

Dùng một `Map` theo stable ID/generation:

```typescript
type ModelRecord = {
  position: Position;
  velocity: Velocity | null;
};

const reference = new Map<
  string,
  ModelRecord
>();

function modelKey(e: Entity): string {
  return String(e.slot) + ":" + String(e.generation);
}
```

Reference model không lưu dense row, vì thế ít có nguy cơ lặp cùng bug swap-and-pop. Mỗi command được áp vào cả `World` và model; sau mỗi bước:

- So số entity sống và ID/generation.
- So Position/Velocity theo stable handle.
- Assert mọi row và registry tương ứng.
- Assert không có duplicate slots/secondary refs.
- Confirm stale handles reject.
- Test serialization/output values.

### 33.2. Các thao tác cần random hóa

- `create(Position)`.
- `addVelocity(entity,v)` cho entity STATIC.
- `removeVelocity(entity)` cho entity MOVING.
- `setPosition(entity,p)`.
- `updateMoving(dt)`.
- `destroy(entity)`.
- Cố truy cập stale handle.
- Reuse slot sau nhiều destroys.
- Snapshots of debugLocation trước một vài structural mutations.
- Query theo component signature trước/sau barrier.

Generator phải **chọn commands có preconditions đúng** cho positive tests. Negative tests cố ý dùng invalid commands và so loại lỗi, nhưng không được trộn lỗi test setup với bug engine.

### 33.3. Một trình tự ngắn dễ bắt lỗi

```text
1. create A,B,C,D trong STATIC
2. record location(C)
3. addVelocity(B)
4. assert Position(C) đúng sau khi C bị kéo row
5. addVelocity(A)
6. removeVelocity(B)
7. destroy(C)
8. create E (có thể reuse slot)
9. assert old handle(C) invalid
10. assert all registry↔storage invariants
```

### 33.4. Shrinking khi có lỗi

Nếu seed 42 tạo 10.000 commands và mismatch, thu nhỏ chuỗi bằng cách bỏ commands không liên quan nhưng vẫn giữ preconditions. Mục tiêu tìm một case tối thiểu như:

```text
create E1
create E2
create E3
remove E2
read E3
```

Sau đó giữ case làm regression test trước khi tối ưu tiếp.

## 34. Differential testing: so theo ID, không so thứ tự rows

Khi thay legacy object-map bằng ECS/SoA, không nên so:

```typescript
// SAI nếu layout khác nhưng cùng entity data:
// JSON.stringify(legacyRows) === JSON.stringify(ecsRows)
```

Legacy có thể lưu entities theo insertion order, ECS swap-and-pop có thứ tự khác. Nếu thứ tự storage **không thuộc hợp đồng**, so theo stable ID:

1. Lấy snapshot của mỗi implementation ở cùng logical version.
2. Validate mỗi ID xuất hiện đúng một lần.
3. Map ID/generation → component signature/values.
4. So tập IDs (missing, extra, duplicates).
5. So từng component value theo contract.
6. Dùng tolerance số thực nếu domain cho phép; không làm tròn tiền tùy tiện.
7. So error/side-effects và state transitions nếu không chỉ là phép đọc.

### 34.1. Oracle bắt lỗi ánh xạ

Nếu E3 bị compact vào row1 nhưng `entityLocation[E3]` vẫn là row2, một phép tính tổng Position.x có thể vẫn đúng. Chỉ comparator theo per-entity ID mới thấy Position của E3 bị mất/trỏ nhầm.

### 34.2. Shadow run với cùng snapshot

Nếu legacy đọc world trước structural change và candidate đọc world sau change, mismatch có thể do **khác snapshot**. Cần chốt phase/version hoặc replay cùng command log. Không tính những phép so với snapshot khác là `MATCH` hay mismatch có nguyên nhân rõ.

### 34.3. Không để shadow tự mutate world thật

Một candidate ECS shadow có thể chạy trên clone/sandbox/snapshot, không được nhân đôi events hoặc thay authoritative storage. Dùng command decisions thuần và chỉ một owner commit, giống nguyên tắc tách processing khỏi side effects trong DOP.

## 35. Chẩn đoán lỗi: dấu hiệu, log và metric có ý nghĩa

| Triệu chứng | Cơ chế có thể xảy ra | Kiểm tra đầu tiên |
| --- | --- | --- |
| Sai data sau xóa entity ở giữa | Swap-and-pop không remap entity cuối | Assert `id→row→id` |
| Sai data chỉ sau add/remove component | Archetype move và query cache stale | Snapshot signature, old/new locations |
| Crash sau vector growth | C++ pointer invalid sau reallocation | Capacity, sanitizer, lifetime |
| Không crash nhưng sửa entity khác | Cached row vẫn nằm trong range | Stable ID tại row hiện tại |
| Chỉ lỗi sau sort/compaction | SoA columns không reorder cùng permutation | Per-ID values, all-column alignment |
| Lỗi sau buffer pool reuse | Borrowed view tồn tại quá lease | Slot/generation, borrowed count |
| Lỗi sau event loop/worker resume | Structural epoch đổi giữa hai pha | Version/ownership/barrier |
| Chỉ lỗi N gần vector width | SIMD tail/mask dựa trên length cũ | Boundary sizes, chunk epoch |
| Lỗi sau reload snapshot | State/data version hoặc mapping khác | Source revision và handle generation |
| Lỗi sau destroy/recreate cùng slot | ABA/stale entity handle | Generation, free-list protocol |
| Memory tăng sau compaction | Retired chunks/views vẫn reachable | Ownership, snapshot leases/GC roots |
| Lỗi DB pagination | OFFSET/row order không ổn | Stable keyset và snapshot version |

### 35.1. Log theo danh tính và vòng đời, không chỉ địa chỉ

Ví dụ event chẩn đoán:

```json
{
  "op": "MOVE_ENTITY",
  "entitySlot": 42,
  "entityGeneration": 7,
  "from": { "archetype": "STATIC", "row": 3 },
  "to":   { "archetype": "MOVING", "row": 12 },
  "displacedSlot": 99,
  "displacedFromRow": 8,
  "displacedToRow": 3,
  "structureVersion": 314
}
```

Số liệu chỉ minh họa. Một event thật phải được phát **sau commit**, không dùng như source of truth để sửa mapping. Không log sensitive components hoặc dùng raw PII IDs trong telemetry không được phép.

### 35.2. Các metrics hữu ích

- `structural_moves_total` theo operation type.
- `swap_pop_displacements_total`.
- `stale_handle_rejections_total`.
- `stale_location_attempts_total` nếu có guarded locator.
- `archetype_chunk_occupancy`.
- `invalid_mapping_invariant_failures_total`.
- `query_iterator_invalidations_total`.
- `outstanding_chunk_leases` và `retired_chunk_bytes`.
- `world_structure_version` trong debug traces (không dùng làm high-cardinality metric label).

### 35.3. Làm test fail gần nguồn lỗi

Nếu `eraseStaticRow` quên cập nhật mapping, phát hiện **ngay sau structural mutation** bằng invariant checker tốt hơn đợi đến lúc một render/UI truy cập sai 100 frames sau. Trong debug builds, có thể tăng `epoch`, dùng assertion hoặc poisoned slots/sentinel values để phát hiện stale accesses sớm; không để các cơ chế chẩn đoán ấy vô tình thành hành vi runtime production không kiểm soát.

## 36. Checklist kiểm tra trước khi giữ một tham chiếu vị trí

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| **Identity** | Đây là stable entity ID hay chỉ dense row? |
| **Lifetime** | Entity/buffer còn sống và thuộc cùng generation? |
| **Structural change** | Có delete/insert/sort/compact/realloc/archetype move? |
| **Owner** | Ai được phép thay layout trong scope này? |
| **Epoch** | Version có còn hợp lệ không, có đồng bộ đọc/ghi không? |
| **Lookup** | Có registry ID→location cập nhật sau mọi move? |
| **Displaced row** | Entity ở cuối bị kéo vào lỗ có được remap? |
| **SoA** | Tất cả component columns di chuyển cùng logical row? |
| **Resources** | Component sở hữu native/file/heap resource cần move/cleanup? |
| **Iterator** | Container quy định invalidation ra sao cho operation này? |
| **Vector/typed array** | Có thể reallocate/resize/transfer/detach backing storage? |
| **Queries** | Iteration có thể bị structural mutation giữa chừng? |
| **Concurrency** | Có lock/barrier/lease/snapshot cho reader và writer? |
| **Free list** | Slot reuse có generation đủ an toàn không? |
| **Secondary indices** | Các caches/indices khác còn giữ row cũ? |
| **Serialization** | Gửi stable ID/value chứ không gửi transient row? |
| **Test** | Có golden case “wrong-but-valid”, không chỉ out-of-bounds? |
| **Fuzz** | Có thử nhiều chuỗi spawn/add/remove/destroy/reuse? |
| **Observability** | Log move với ID/generation/old/new position? |
| **Performance** | Đo indirection và locality sau khi correctness PASS? |

### 36.1. Quy tắc ngắn gọn

**Nếu cần giữ lâu, giữ *danh tính*; nếu cần xử lý nhanh, mượn *vị trí* trong một pha mà layout được bảo vệ.**

Vị trí chỉ nên được lưu xuyên phase khi có một mechanism rõ ràng để xác nhận không stale hoặc tự resolve lại sau mutation.

## 37. Bài tập thực hành

### Bài tập 1: `splice` và index sai

Mảng `[A,B,C,D]`, cache index của C=2, sau đó xóa B bằng `splice(1,1)`.

**Yêu cầu:** Index 2 giờ trỏ tới ai? Viết test chứng minh không crash nhưng sai identity.

**Gợi ý:** D; C chuyển tới index1.

### Bài tập 2: Swap-and-pop ở đầu

Mảng `[E1,E2,E3,E4]`, xóa E1 bằng swap-and-pop.

**Yêu cầu:** Vẽ mảng mới, chỉ ra entity cần cập nhật mapping.

**Gợi ý:** E4 được kéo về row0, location E4 phải đổi từ row3 sang row0.

### Bài tập 3: Bị xóa và bị kéo

Xóa E2 ở row1 trong mảng `[E1,E2,E3,E4]`.

**Yêu cầu:** Phân biệt xử lý registry của E2 với E4; vì sao test chỉ `!isAlive(E2)` chưa đủ?

**Gợi ý:** E4 vẫn sống nhưng location thay.

### Bài tập 4: Archetype migration

A chứa `[E1,E2,E3]`, B chứa `[E4]`. Thêm Velocity cho E2.

**Yêu cầu:** Vẽ hai mảng sau migration, liệt kê các location cần cập nhật và các component phải bảo toàn.

**Gợi ý:** E2 chuyển B/row1; E3 được kéo A/row1; Position E2 giữ nguyên.

### Bài tập 5: Chạy World mẫu

Ghép các đoạn class `World` ở phần 10–14 thành một file TypeScript.

**Yêu cầu:** Chạy golden tests của phần 15, bổ sung test destroy row cuối và add/remove Velocity liên tiếp.

**Gợi ý:** Gọi `assertInvariants` sau mọi structural operation.

### Bài tập 6: Generation và slot reuse

Tạo E1, destroy, tạo E2 có thể reuse cùng slot.

**Yêu cầu:** Vì sao handle chỉ chứa slot là không an toàn? Thêm assertion generation khác và old handle luôn reject.

**Gợi ý:** ABA do tái sử dụng slot.

### Bài tập 7: Handle còn sống nhưng location stale

Giữ `debugLocation(E2)`, gọi `addVelocity(E2)`, kiểm lại `getPosition(E2)`.

**Yêu cầu:** Vì sao generation không đổi mà location thay? Cần kiểm version ở đâu?

**Gợi ý:** Structure version và resolve lại.

### Bài tập 8: Lỗi quên cập nhật displaced entity

Cố ý bỏ `locations[movedSlot] = ...` trong `eraseStaticRow`.

**Yêu cầu:** Tìm một chuỗi operations tối thiểu làm `assertInvariants` fail. Vì sao lỗi có thể bị bỏ qua khi chỉ xóa row cuối?

**Gợi ý:** Cần xóa/migrate một row không phải cuối.

### Bài tập 9: Cột SoA lệch nhau

Có ids/x/y/vx/vy cùng length. Khi compact, code chỉ copy ids/x/y.

**Yêu cầu:** Tạo fixture mà mọi values khác nhau theo entity và chỉ ra sai lệch; vì sao kiểm length không bắt?

**Gợi ý:** Per-ID expected component values.

### Bài tập 10: Sort permutation

Cho ids=[C,A,B], x=[3,1,2], vx=[30,10,20].

**Yêu cầu:** Sort theo x rồi tạo đồng bộ ids/x/vx; cập nhật ID→row cho output authoritative.

**Gợi ý:** Dùng permutation indices; không sort riêng từng cột.

### Bài tập 11: C++ `vector` reserve

Giữ `int* p=&v[1]` rồi gọi `v.reserve(v.capacity()+1)`.

**Yêu cầu:** Vì sao không được dereference p? So sánh với việc chỉ giữ index khi vector reallocate nhưng không reorder.

**Gợi ý:** Storage address invalid vs logical row identity.

### Bài tập 12: Rust `swap_remove`

Dùng `Vec` chứa A,B,C,D, cache index của B rồi `swap_remove(1)`.

**Yêu cầu:** Vì sao safe Rust vẫn có thể trả item logic sai dù không có memory unsafety?

**Gợi ý:** Borrow checker không kiểm ý nghĩa nghiệp vụ của integer index.

### Bài tập 13: Typed array transfer

Tạo `ArrayBuffer`, view và chuyển buffer bằng `structuredClone(...,{transfer:[buffer]})`.

**Yêu cầu:** Kiểm tra buffer nguồn detached và trình bày lý do consumer phải nhận view mới.

**Gợi ý:** Storage ownership thay, view cũ không còn hợp lệ cho tác vụ.

### Bài tập 14: Buffer pool lease

Một buffer pool trả `{slot,generation}` nhưng đồng thời expose mutable view.

**Yêu cầu:** Vì sao generation check không thể chặn consumer giữ view rồi sửa sau release? Đề xuất API an toàn hơn.

**Gợi ý:** Scoped borrow, clone hoặc bảo vệ reuse.

### Bài tập 15: Command buffer và conflicts

Trong cùng frame có `AddVelocity(E)`, `Destroy(E)` và `RemoveVelocity(E)`.

**Yêu cầu:** Định nghĩa policy áp commands theo thứ tự, error handling và barrier. Vì sao chỉ “đưa vào queue” chưa đủ?

**Gợi ý:** Last command có thể dùng stale handle; không có rollback trong ví dụ.

### Bài tập 16: Iterator skip

Duyệt MOVING với `for(row++)`, ở row1 remove entity bằng swap-and-pop.

**Yêu cầu:** Entity nào có thể bị bỏ qua? Viết một cách duyệt hợp lệ không lặp/vượt row theo policy hoặc deferred commands.

**Gợi ý:** Row vừa nhận displaced entity cần được xét lại.

### Bài tập 17: Query read/write concurrent

Reader đọc `version`, resolve row, writer đổi layout, reader đọc data rồi so version lần nữa.

**Yêu cầu:** Vì sao version double-check đơn độc không cho memory safety? Thiết kế lock/epoch/snapshot phù hợp.

**Gợi ý:** Non-atomic data race và reclaim trước khi reader xong.

### Bài tập 18: Database pagination

Một client cache `OFFSET 100` và coi đây là customer cụ thể.

**Yêu cầu:** Giải thích hậu quả khi insert rows hoặc plan/order thay; thiết kế stable key, tie-breaker và snapshot/revision.

**Gợi ý:** Logical identity không phải offset/physical row location.

### Bài tập 19: Fuzz world

Viết generator 10.000 commands hợp lệ với seed cố định; đối chiếu `World` với reference Map theo entity handle.

**Yêu cầu:** Test invariants sau mỗi structural change và shrink seed gây mismatch.

**Gợi ý:** Include create/add/remove/destroy/reuse; so per-ID values, không so row order.

### Bài tập 20: Thiết kế migration production

Một simulation đang dùng object references cho entity và muốn chuyển sang chunk-based ECS có SIMD.

**Yêu cầu:** Lập kế hoạch chuyển đổi có stable handles, generation, deferred structural changes, snapshot/rollback, differential tests và benchmarks có dữ liệu churn.

**Gợi ý:** Chỉ cutover khi per-entity semantics đúng và có số đo hiệu năng end-to-end; không dùng kernel throughput làm bằng chứng duy nhất.

## 38. Ghi nhớ

**Giữ một tham chiếu vị trí sau khi dữ liệu bị di chuyển** là lỗi rất dễ xuất hiện trong những hệ thống tối ưu layout. Nó thường không chỉ làm chương trình crash; nguy hiểm hơn, nó có thể **đọc hoặc ghi nhầm một entity khác ở một vị trí vẫn hợp lệ**.

Những nguyên tắc cần nhớ:

1. **ID không phải row:** stable entity handle và ephemeral storage location là hai hợp đồng riêng.
2. **Mỗi structural change phải cập nhật hai phía:** entity được chuyển và entity bị kéo vào lỗ trống; cập nhật mọi column/index liên quan.
3. **Generation chống slot reuse, epoch chống stale location:** hai loại version phục vụ hai mục tiêu khác nhau và không thay thế synchronization.
4. **Không giữ pointer/iterator/view ngoài lifetime của nó:** container reallocation, erase, buffer detach/reuse và archetype migration có quy tắc invalidation khác nhau.
5. **SoA phải giữ đồng bộ cột theo ID:** cùng length không chứng minh các values còn thuộc đúng entity.
6. **Query cần barrier/snapshot:** không vừa duyệt cached rows vừa đổi structure mà không có policy rõ.
7. **Resources và concurrency cần ownership:** di chuyển plain numeric columns khác di chuyển owning objects/native buffers; reader/writer cần an toàn qua commit/reclaim.
8. **Kiểm thử theo danh tính:** golden, property-based và differential tests phải so per-ID/per-generation, không chỉ tổng hoặc việc không crash.
9. **Tối ưu sau correctness:** direct row indices có thể rất nhanh trong một hot kernel đã pin layout, nhưng stable handles tốt hơn cho tham chiếu sống qua phases.
10. **DOP tách hợp đồng khỏi biểu diễn:** thay object graph bằng dense ECS chunks, batch hay SIMD không được làm thay đổi nghĩa của entity và dữ liệu.

Trong **DATA_ORIENTED_PROGRAMMING**, một thiết kế tốt không cần từ bỏ cache locality hay dense arrays để giữ tham chiếu an toàn. Nó đặt **identity ở biên ổn định**, dùng **vị trí trong phạm vi xử lý đã bảo vệ**, cập nhật mapping sau mỗi lần di chuyển và kiểm chứng bất biến bằng tests. Nhờ vậy, cấu trúc lưu trữ có thể thay đổi để tối ưu hiệu năng mà **danh tính và giá trị nghiệp vụ vẫn được bảo toàn**.


