# Để các mảng thành phần lệch chỉ mục sau khi thêm hoặc xóa

Trong **DATA_ORIENTED_PROGRAMMING**, việc bố trí dữ liệu thành các mảng theo cột (SoA) giúp nhiều system duyệt dữ liệu liên tục, giảm lần theo tham chiếu và tạo điều kiện cho batching hoặc SIMD. Nhưng chính việc tách các thuộc tính thành nhiều mảng khiến một lỗi rất nguy hiểm xuất hiện: **sau khi thêm, xóa, sắp xếp hoặc di chuyển entity, các phần tử ở cùng chỉ mục không còn thuộc cùng một entity**.

Ví dụ, `posX[5]` là vị trí của entity A trong khi `velX[5]` đã trở thành vận tốc của entity B. Chương trình có thể vẫn chạy, tất cả giá trị vẫn là số hợp lệ, nhưng kết quả mô phỏng sai. Đây không chỉ là bug về mảng; đây là bug **phá vỡ quan hệ giữa định danh và dữ liệu**.

Bài thuộc chương **Lỗi thường gặp** của module **DATA_ORIENTED_PROGRAMMING**: biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi ngoài ý muốn, tách xử lý khỏi mô hình dữ liệu và chỉ tối ưu bộ nhớ/locality, ECS, batch hay SIMD khi có thể bảo đảm tính đúng. Ta sẽ tái hiện lỗi, định nghĩa bất biến, so sánh archetype với sparse set và xây một ví dụ Node.js 20 có `swap-remove`, generation handle và test theo entity ID.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao cùng chỉ mục chưa đủ chứng minh hai component thuộc cùng entity.
- Phát hiện lỗi khi chỉ `push`, `splice`, `pop`, `sort` hoặc swap một số cột.
- Phát biểu bất biến về số hàng, thứ tự, danh tính và ánh xạ entity–row.
- Phân biệt **entity ID**, **dense row tạm thời** và **handle có generation**.
- Chọn đúng giữa xóa giữ thứ tự và xóa bằng `swap-remove`.
- Phân biệt bảng SoA căn chỉnh theo hàng với **sparse set độc lập**, vốn phải join bằng entity ID.
- Hiểu xử lý thêm/xóa component tùy chọn qua membership mask hoặc archetype migration.
- Viết test theo ID và generation, kiểm tra xóa đầu/giữa/cuối, tái sử dụng slot và snapshot.
- Thiết kế các pha structural change không làm gián đoạn batch hoặc vòng SIMD.
- Nhận biết lúc nào cấu trúc đơn giản theo ID lại phù hợp hơn một ECS phức tạp.

## 2. Một lỗi có kết quả số hợp lệ nhưng sai entity

Ban đầu:

| Chỉ số hàng | `entityId[]` | `posX[]` | `velX[]` |
| ---: | --- | ---: | ---: |
| 0 | A | 10 | 1 |
| 1 | B | 20 | 2 |
| 2 | C | 30 | 3 |

Muốn xóa B, lập trình viên chỉ xóa ở `entityId` và `posX`:

```js
const ids = ["A", "B", "C"];
const x = [10, 20, 30];
const vx = [1, 2, 3];

ids.splice(1, 1);
x.splice(1, 1);
// QUÊN: vx.splice(1, 1);

for (let i = 0; i < x.length; i++) x[i] += vx[i];
console.log(ids, x); // ["A","C"], [11,32]
```

Entity C đáng ra có `x = 30 + 3 = 33` nhưng nhận `32` vì sử dụng `vx=2` của B. Không có exception, và không có truy cập ngoài mảng. Nếu chỉ kiểm tra rằng vị trí là số hữu hạn, test vẫn xanh.

**Chẩn đoán đúng:** đây là lỗi lệch chỉ mục/quan hệ entity–component, không phải lỗi tính toán chuyển động hay độ chính xác số thực.

## 3. Bất biến của bảng dữ liệu theo cột

Với **một bảng** chứa đầy đủ Position, Velocity và Health, mỗi hàng `r` có ý nghĩa:

```text
entities[r] = entity đang ở hàng r
posX[r]     = x của entities[r]
posY[r]     = y của entities[r]
velX[r]     = vx của entities[r]
velY[r]     = vy của entities[r]
health[r]   = máu của entities[r]
```

Với `n` entity sống:

```text
length(entities) = length(posX) = length(posY)
                 = length(velX) = length(velY)
                 = length(health) = n

for every r in [0,n):
    rowById[entities[r]] = r
    component values at r belong to entities[r]
```

Hai loại kiểm chứng phải đi cùng nhau:

| Bất biến | Kiểm gì? | Hạn chế |
| --- | --- | --- |
| **Cấu trúc** | Số hàng bằng nhau, ID không trùng, map ID→row và row→ID đúng | Không nhận ra giá trị vận tốc đã bị đổi giữa hai entity nếu map vẫn đúng |
| **Ngữ nghĩa** | Với mỗi ID còn sống, các giá trị component trước/sau structural change đúng theo oracle | Cần một model tham chiếu hoặc snapshot độc lập |

**Hai mảng cùng độ dài vẫn có thể sai** nếu chúng bị xóa ở hai chỉ số khác nhau hoặc sắp xếp theo hai quy tắc. Bất biến quan trọng nhất không phải “các mảng dài bằng nhau”, mà là **các mảng biểu diễn cùng một tập hàng, với cùng thứ tự entity**.

## 4. Những thao tác thường tạo ra lệch hàng

1. Thêm entity và append Position nhưng quên Velocity/Health bắt buộc.
2. Xóa một entity ở một cột mà quên các cột còn lại.
3. Xóa tất cả cột nhưng **khác chỉ số**, nên chiều dài vẫn bằng nhau.
4. Dùng `swap-remove` cho cột ID/Position nhưng `splice` giữ thứ tự ở cột Velocity.
5. Sort riêng một cột; quên áp dụng cùng hoán vị cho mọi cột.
6. Dùng lại slot cũ nhưng không khởi tạo giá trị mặc định cho mọi component.
7. Di chuyển entity sang archetype mới, quên cập nhật location của entity bị swap trong bảng nguồn.
8. Giữ một `row` qua frame/`await` trong khi bảng bị compact.
9. Xóa entity ngay khi đang duyệt rồi vô tình bỏ qua hàng vừa được swap.
10. Join hai sparse set độc lập bằng `i` dù dense order khác nhau.
11. Reallocate typed arrays khi tăng capacity nhưng copy thiếu cột.
12. Cho worker đọc buffer trong lúc worker khác đang thay cấu trúc.

Ví dụ hai cột vẫn cùng độ dài nhưng sai:

```js
const ids = ["A", "B", "C"];
const x = [10, 20, 30];
const vx = [1, 2, 3];

ids.splice(1, 1);
x.splice(1, 1);
vx.splice(2, 1); // Xóa nhầm vận tốc C thay vì B.

console.log(x.length === vx.length); // true
console.log(ids, x, vx);             // [A,C], [10,30], [1,2]
```

Đừng coi `length` là oracle duy nhất. Phải đối chiếu thành phần theo ID.

## 5. Entity ID, dense row và generation handle

| Khái niệm | Ý nghĩa | Ổn định khi compact? |
| --- | --- | --- |
| **Entity ID** | Danh tính logic của entity đang sống | Có thể ổn định, tùy quy tắc tái sử dụng |
| **Dense row index** | Chỉ số vật lý trong một bảng/chunk | **Không**; swap-remove/sort/migration thay đổi row |
| **Generation** | Phân biệt những lần tái sử dụng cùng slot/ID | Phải tăng khi slot cũ mất hiệu lực |
| **Location** | Archetype, chunk, row đang chứa entity | Có thể đổi trong lúc structural change |

Ví dụ:

```text
Trước: row 0=A, row 1=B, row 2=C, row 3=D
Xóa B bằng swap-remove:
Sau:   row 0=A, row 1=D, row 2=C
```

Entity D vẫn sống, nhưng đã chuyển từ row 3 sang row 1. Một system giữ `cachedRowOfD = 3` không được tiếp tục sử dụng nó. Nên giữ ID/handle rồi giải quyết vị trí trong một pha không có structural change, hoặc gắn row cache với `structuralVersion` để phát hiện nó đã lỗi thời.

Nếu ID/slot 7 được dùng lại, handle cũ `(id=7,generation=3)` phải khác handle mới `(id=7,generation=4)`. Nếu chỉ so ID, một lệnh dùng handle cũ có thể sửa nhầm entity mới. Generation là cơ chế kiểm soát vòng đời, **không phải định danh bảo mật**; production còn phải quy định world ID, overflow và serialization.

## 6. Hai cách xóa đúng một hàng

### 6.1. Xóa giữ thứ tự

Phù hợp khi thứ tự hàng là yêu cầu thật. Phải dời đuôi của **mọi cột** và sửa ánh xạ cho mọi entity bị dời:

```text
removeStable(row):
    validate row
    removedId = entities[row]
    removeAt(row) ở mọi cột bắt buộc
    delete rowById[removedId]
    for i from row to count-1:
        rowById[entities[i]] = i
    invalidate generation của removedId
```

Trong trường hợp xấu nhất, dời `O(n)` phần tử vì xóa ở gần đầu bảng. Đừng gọi `splice` trên đúng một mảng rồi mong các hàng khác tự dời theo.

### 6.2. Xóa đổi chỗ phần tử cuối: swap-remove

Nếu không cần giữ thứ tự, thay hàng bị xóa bằng **toàn bộ hàng cuối**:

```text
Trước:
row       0    1    2    3
entity    A    B    C    D
posX     10   20   30   40
velX      1    2    3    4

Sau khi xóa B:
row       0    1    2
entity    A    D    C
posX     10   40   30
velX      1    4    3
```

Phải đặt `rowById[D]=1`, xóa ID B, làm handle cũ của B mất hiệu lực. Với số cột cố định, phần di chuyển một hàng có thể là `O(1)` theo số entity. **Đổi lại, thứ tự hàng thay đổi**, mọi iterator hoặc cached row có thể lỗi thời; không chọn swap-remove nếu nghiệp vụ bắt buộc stable ordering mà không có lớp sắp xếp/định vị khác.

## 7. API structural change phải nắm quyền quản lý cả bảng

Đừng cho nhiều system tự gọi `push`, `splice` hoặc `pop` trên từng mảng. Một thao tác cấu trúc cần:

```mermaid
flowchart TD
    A["Validate input / handle"] --> B["Xác định row và last row"]
    B --> C["Thay đổi tất cả cột trong pha owner độc quyền"]
    C --> D["Cập nhật entity IDs, map location và generation"]
    D --> E["Kiểm tra bất biến / structural version"]
    E --> F["Công bố trạng thái cho reader"]
```

**Một chuỗi lệnh mảng không tự là giao dịch nguyên tử.** Với lỗi đầu vào có thể đoán trước, nên validate trước khi ghi; với lỗi tài nguyên/allocator hoặc callback reentrant, phải stage dữ liệu, giữ capacity hoặc có giao thức rollback. Không cho reader quan sát trạng thái mà Position đã swap nhưng Velocity chưa swap.

Trong ứng dụng ECS đa worker, thường tách **pha tính/đọc** khỏi **pha áp dụng structural changes** bằng command buffer và barrier; không đơn thuần tin rằng các lệnh sửa mảng xảy ra rất nhanh nên không bị xen ngang.

## 8. Thêm entity phải ghi mọi component bắt buộc

Đối với một bảng luôn chứa Position, Velocity và Health:

```text
create(id,x,y,vx,vy,hp):
    validate ID và mọi giá trị
    row = count
    append id vào entities
    append x,y vào Position
    append vx,vy vào Velocity
    append hp vào Health
    rowById[id] = row
    count = count + 1
```

Không được dựa vào vùng typed array mới có giá trị mặc định bằng 0 để suy ra component đã được thêm đúng. **Giá trị 0 hợp lệ** khác với **component không tồn tại**.

Nếu Velocity là tùy chọn, chọn một cách biểu diễn tường minh:

- **Membership mask:** bảng giữ slot cho mọi hàng, nhưng phải kiểm `hasVelocity[row]` trước khi đọc.
- **Archetype:** entity không có Velocity nằm ở bảng khác.
- **Separate component store:** Velocity chỉ lưu những entity có component đó, truy cập bằng ID.

Một mảng `posX` dài 100 nhưng `velX` dài 80 không thể được xử lý theo cùng `row` nếu không có hợp đồng membership/join riêng.

## 9. Sparse set theo component: row index không dùng chung

Hai store độc lập đều có thể đúng dù có thứ tự khác nhau:

```text
Position:
  denseEntity = [A, B, C, D]
  denseX      = [10,20,30,40]

Velocity:
  denseEntity = [D, A, C]
  denseVx     = [ 4, 1, 3]
```

Không được viết vòng `position.x[i] += velocity.x[i]`. Thay bằng **join theo entity ID**:

```js
for (let i = 0; i < position.denseEntity.length; i++) {
  const entityId = position.denseEntity[i];
  const vRow = velocity.rowByEntity.get(entityId);
  if (vRow === undefined) continue; // Entity không có Velocity.
  position.denseX[i] += velocity.denseVx[vRow];
}
```

Mỗi sparse set tự giữ bất biến `denseEntity[i] ↔ componentValue[i]` của **chính nó**. Hai store không có nghĩa vụ giữ thứ tự chung. Với world tái sử dụng ID, logic join còn phải kiểm generation hoặc làm sạch store khi despawn.

| Kiểu tổ chức | Có thể zip Position và Velocity theo cùng row? | Bất biến cần giữ |
| --- | --- | --- |
| Một archetype/table chứa cả hai | **Có**, trong cùng bảng/chunk | Mọi cột cùng hàng và được sửa đồng bộ |
| Hai sparse set riêng | **Không mặc định** | Map ID→row riêng, join ID đúng thế hệ |
| Bảng chung với mask tùy chọn | Có slot chung, nhưng không phải mọi giá trị đều hiện diện | Mask và khởi tạo/reset đúng |
| Hai archetype/chunk khác nhau | **Không** | Giải quyết location theo entity ID |

## 10. Thêm/xóa component bằng archetype migration

Xóa entity và xóa một component **không giống nhau**. Entity E từ archetype `{Position}` khi được thêm Velocity thường di chuyển sang archetype `{Position,Velocity}`:

```mermaid
flowchart LR
    A["Bảng {Position}"] --> B["Copy Position của E"]
    B --> C["Tạo hàng E trong {Position,Velocity}"]
    C --> D["Cập nhật location(E)"]
    D --> E["Xóa hàng E khỏi bảng nguồn"]
    E --> F["Cập nhật location của entity bị swap ở nguồn"]
```

Cần chú ý:

1. Tạo component mới đã validate và copy mọi component giữ lại.
2. Không để E vừa có mặt ở hai bảng trong tập quan sát chính thức của system.
3. Location của E đổi; **entity ID và generation thường không đổi**.
4. Xóa ở bảng nguồn có thể swap một entity khác; phải cập nhật location của entity bị swap.
5. Khi xóa component, phải bỏ đúng membership, không giữ một giá trị cũ rồi đọc như đang hiện diện.
6. Nếu có lỗi ở giữa, cần commit/rollback hoặc staging để tránh world nửa cập nhật.

Với ECS thật, location có thể gồm `(archetypeId,chunkId,row)`; không có một global row dùng được cho mọi component trong mọi archetype.

## 11. Ví dụ Node.js 20: bảng căn chỉnh với generation và test

Đây là ví dụ minh họa có thể chạy trên **Node.js 20+**, dùng ES module và `node:test`. Bảng có các cột private `entities,x,y,vx,vy,hp`. Phương thức `add` luôn thêm đủ hàng; `remove` luôn swap và pop đủ cột; `rowById` cập nhật khi đổi chỗ; generation giúp phát hiện stale handle. Phương thức `snapshot` trả giá trị độc lập thay vì lộ raw array.

Lưu nguyên khối sau vào `aligned-components.test.mjs`:

```js
import test from "node:test";
import assert from "node:assert/strict";

class MotionTable {
  #entities = [];
  #x = [];
  #y = [];
  #vx = [];
  #vy = [];
  #hp = [];
  #rowById = new Map();
  #generationById = new Map();
  #freeIds = [];
  #nextId = 1;

  get size() {
    return this.#entities.length;
  }

  #rowOf(handle) {
    if (!handle || !Number.isSafeInteger(handle.id) ||
        !Number.isSafeInteger(handle.generation) ||
        handle.id < 1 || handle.generation < 1 ||
        this.#generationById.get(handle.id) !== handle.generation ||
        !this.#rowById.has(handle.id)) {
      throw new Error("stale hoặc không hợp lệ: entity handle");
    }
    return this.#rowById.get(handle.id);
  }

  add({ x, y, vx, vy, hp = 100 }) {
    if (![x, y, vx, vy].every(Number.isFinite) ||
        !Number.isSafeInteger(hp) || hp < 0 || hp > 100) {
      throw new TypeError("Component không hợp lệ");
    }
    if (this.#freeIds.length === 0 &&
        !Number.isSafeInteger(this.#nextId)) {
      throw new RangeError("Hết miền entity ID");
    }
    const recycled = this.#freeIds.pop();
    const id = recycled === undefined ? this.#nextId++ : recycled;
    const generation = this.#generationById.get(id) ?? 1;
    const row = this.#entities.length;

    this.#entities.push(id);
    this.#x.push(x);
    this.#y.push(y);
    this.#vx.push(vx);
    this.#vy.push(vy);
    this.#hp.push(hp);
    this.#rowById.set(id, row);
    this.#generationById.set(id, generation);
    return Object.freeze({ id, generation });
  }

  read(handle) {
    const row = this.#rowOf(handle);
    return Object.freeze({
      id: handle.id, generation: handle.generation,
      x: this.#x[row], y: this.#y[row],
      vx: this.#vx[row], vy: this.#vy[row],
      hp: this.#hp[row],
    });
  }

  advance(dt) {
    if (!Number.isFinite(dt)) {
      throw new TypeError("dt không hợp lệ");
    }
    for (let row = 0; row < this.#entities.length; row++) {
      this.#x[row] += this.#vx[row] * dt;
      this.#y[row] += this.#vy[row] * dt;
    }
  }

  remove(handle) {
    const row = this.#rowOf(handle);
    if (handle.generation >= Number.MAX_SAFE_INTEGER) {
      throw new RangeError("Generation đã hết miền an toàn");
    }
    const last = this.#entities.length - 1;

    if (row !== last) {
      const movedId = this.#entities[last];
      this.#entities[row] = movedId;
      this.#x[row] = this.#x[last];
      this.#y[row] = this.#y[last];
      this.#vx[row] = this.#vx[last];
      this.#vy[row] = this.#vy[last];
      this.#hp[row] = this.#hp[last];
      this.#rowById.set(movedId, row);
    }

    this.#entities.pop();
    this.#x.pop();
    this.#y.pop();
    this.#vx.pop();
    this.#vy.pop();
    this.#hp.pop();

    this.#rowById.delete(handle.id);
    this.#generationById.set(handle.id, handle.generation + 1);
    this.#freeIds.push(handle.id);
  }

  snapshot() {
    const rows = this.#entities.map((id, row) =>
      Object.freeze({
        id, generation: this.#generationById.get(id),
        x: this.#x[row], y: this.#y[row],
        vx: this.#vx[row], vy: this.#vy[row],
        hp: this.#hp[row],
      })
    );
    return Object.freeze(rows);
  }

  assertAligned() {
    const n = this.#entities.length;
    if (![this.#x, this.#y, this.#vx, this.#vy, this.#hp]
          .every((column) => column.length === n) ||
        this.#rowById.size !== n) {
      throw new Error("Lệch số hàng / số ID sống");
    }
    const ids = new Set();
    for (let row = 0; row < n; row++) {
      const id = this.#entities[row];
      if (ids.has(id) || this.#rowById.get(id) !== row) {
        throw new Error("Trùng ID hoặc sai ID -> row");
      }
      ids.add(id);
      if (!Number.isSafeInteger(this.#generationById.get(id)) ||
          this.#generationById.get(id) < 1 ||
          ![this.#x[row], this.#y[row], this.#vx[row], this.#vy[row]]
            .every(Number.isFinite) ||
          !Number.isSafeInteger(this.#hp[row]) ||
          this.#hp[row] < 0 || this.#hp[row] > 100) {
        throw new Error("Giá trị/generation không hợp lệ");
      }
    }
    for (const [id, row] of this.#rowById) {
      if (row < 0 || row >= n || this.#entities[row] !== id) {
        throw new Error("Sai ánh xạ row -> ID");
      }
    }
  }
}

test("xóa giữa: mọi component của entity cuối đi cùng nhau", () => {
  const t = new MotionTable();
  const a = t.add({ x: 10, y: 1, vx: 1, vy: 2, hp: 90 });
  const b = t.add({ x: 20, y: 2, vx: 2, vy: 3, hp: 80 });
  const c = t.add({ x: 30, y: 3, vx: 3, vy: 4, hp: 70 });
  const d = t.add({ x: 40, y: 4, vx: 4, vy: 5, hp: 60 });
  const beforeC = t.read(c), beforeD = t.read(d);

  t.remove(b);
  t.assertAligned();
  assert.equal(t.size, 3);
  assert.deepEqual(t.read(c), beforeC);
  assert.deepEqual(t.read(d), beforeD);
  assert.equal(t.read(a).hp, 90);
  assert.throws(() => t.read(b), /stale/);

  t.advance(1);
  assert.equal(t.read(c).x, 33);
  assert.equal(t.read(d).x, 44);
  t.assertAligned();
});

test("xóa cuối, xóa hết, tái dùng ID nhưng không tái dùng handle", () => {
  const t = new MotionTable();
  const a = t.add({ x: 1, y: 2, vx: 0, vy: 0 });
  const b = t.add({ x: 3, y: 4, vx: 0, vy: 0 });
  t.remove(b);
  t.assertAligned();
  const next = t.add({ x: 7, y: 8, vx: 1, vy: 1 });
  assert.equal(next.id, b.id);
  assert.equal(next.generation, b.generation + 1);
  assert.throws(() => t.read(b), /stale/);
  assert.equal(t.read(next).x, 7);
  t.remove(next);
  t.remove(a);
  t.assertAligned();
  assert.equal(t.size, 0);
  assert.deepEqual(t.snapshot(), []);
});

test("snapshot trước structural change không bị viết lại", () => {
  const t = new MotionTable();
  const a = t.add({ x: 2, y: 3, vx: 5, vy: 7 });
  const before = t.snapshot();
  t.advance(2);
  t.remove(a);
  assert.equal(before[0].x, 2);
  assert.equal(before[0].vx, 5);
  assert.throws(() => { before[0].x = 999; }, TypeError);
  assert.equal(t.size, 0);
});

test("nhiều thao tác có seed, so mọi giá trị theo handle", () => {
  let seed = 2026;
  const nextRandom = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed;
  };
  const t = new MotionTable();
  const expected = new Map();
  for (let step = 0; step < 300; step++) {
    if (expected.size === 0 || nextRandom() % 3 !== 0) {
      const x = nextRandom() % 1000, y = nextRandom() % 1000;
      const vx = nextRandom() % 17, vy = nextRandom() % 19;
      const hp = nextRandom() % 101;
      const h = t.add({ x, y, vx, vy, hp });
      expected.set(h.id + ":" + h.generation,
                   { h, x, y, vx, vy, hp });
    } else {
      const keys = [...expected.keys()];
      const key = keys[nextRandom() % keys.length];
      const gone = expected.get(key);
      t.remove(gone.h);
      expected.delete(key);
      assert.throws(() => t.read(gone.h), /stale/);
    }
    t.assertAligned();
    assert.equal(t.size, expected.size);
    for (const row of expected.values()) {
      assert.deepEqual(t.read(row.h), {
        id: row.h.id, generation: row.h.generation,
        x: row.x, y: row.y, vx: row.vx,
        vy: row.vy, hp: row.hp,
      });
    }
  }
});
```

Để tự chạy:

```text
node --test aligned-components.test.mjs
```

Các ví dụ và kết quả kỳ vọng ở đây dành cho người học tự thực hành; nội dung bài **không tuyên bố đã chạy lệnh** hoặc đo hiệu năng trên máy cụ thể.

### Vì sao bảng này tránh được lỗi lệch hàng?

- Các mảng là **private fields**, caller thông thường không thể gọi `splice` lên riêng một cột thông qua API.
- `add` validate trước rồi thêm đủ một hàng vào mọi cột bắt buộc.
- `remove` sao chép **mọi giá trị component** của hàng cuối trước khi pop toàn bộ cột.
- `rowById` sửa vị trí moved entity và xóa ID đã despawn; generation cũ bị vô hiệu.
- `read` trả bản ghi giá trị mới; `snapshot` trả mảng bản ghi đã freeze, không lộ raw arrays.
- Test so **từng field theo handle**, không chỉ kiểm length hay sum.

**Giới hạn:** bảng giả định một owner trong mỗi structural change. Nếu hết bộ nhớ giữa các lần push, một chuỗi lệnh mảng không tự có rollback. Nếu `dt` hữu hạn nhưng quá lớn, phép số thực vẫn có thể cho Infinity; cần hợp đồng miền kết quả trước khi công bố. Với dữ liệu đối kháng/getters, worker shared memory hoặc yêu cầu transaction thật, cần cơ chế bảo vệ bổ sung.

## 12. Test theo ID, không test theo thứ tự dense row

Sau swap-remove, trạng thái `[A,B,C,D]` xóa B có thể thành `[A,D,C]`. Không được viết test bắt buộc `[A,C,D]` nếu **giữ thứ tự** không nằm trong hợp đồng.

Thay vào đó, tạo bản đối chứng:

```text
beforeByHandle = { A -> ..., B -> ..., C -> ..., D -> ... }
remove(B)
expectedAfter = { A -> ..., C -> ..., D -> ... }

actualAfterByHandle == expectedAfter
```

Một oracle đơn giản như `Map<id:generation, immutable-record>` có thể chậm hơn production nhưng dễ kiểm chứng: thêm/xóa theo khóa, không có swap-remove. So kết quả của bảng SoA với map này **sau mỗi thao tác**.

Nếu chỉ so `sum(posX)` hoặc `count`, hai entity tráo vị trí/vận tốc có thể vẫn cho cùng tổng. Nếu `x` là float và đã tính toán, nên so theo đúng chính sách sai số/bitwise; lỗi gắn nhầm ID không bao giờ được bỏ qua với lý do “sai số float”.

### Property kiểm thử hữu ích

Nếu xóa B rồi C hoặc xóa C rồi B (cùng tập entity ban đầu), tập entity sống và giá trị component theo ID phải tương đương, dù thứ tự dense row khác. Property này tìm được lỗi `rowById` chỉ xuất hiện sau nhiều lần compact liên tiếp.

## 13. Xóa trong lúc duyệt có thể bỏ sót hàng được swap

Ngay cả khi `removeAt(row)` tự cập nhật đủ cột, vòng lặp sau vẫn nguy hiểm:

```js
for (let row = 0; row < table.size; row++) {
  if (shouldRemove(table.entityAt(row))) {
    table.removeAt(row); // Last row được chuyển vào row.
  }
}
```

Sau khi xóa, một entity mới được đưa từ cuối vào đúng `row`, nhưng vòng `for` tăng `row` nên **bỏ qua entity vừa được di chuyển**.

Nếu phải xóa trực tiếp trong lúc duyệt:

```text
row = 0
while row < table.size:
    if shouldRemove(entityAt(row)):
        removeAt(row)   # KHÔNG tăng row, kiểm tra entity vừa swap.
    else:
        row = row + 1
```

Thiết kế rõ ràng hơn với nhiều system là **command buffer**: system duyệt một tập ổn định, ghi yêu cầu despawn, rồi world áp dụng tất cả structural changes ở ranh giới phase.

## 14. Không giữ row index qua await, callback hoặc structural version

```js
const rowOfC = world.rowById.get("C");
await slowOperation();
world.posX[rowOfC] += 1; // Có thể ghi sang entity khác.
```

Trong lúc chờ, entity khác có thể bị xóa bằng swap-remove, chunk được compact hoặc E được chuyển archetype. Row cũ không còn đúng.

Cách bảo vệ:

1. Giữ **handle/entity ID + generation**, không giữ row lâu.
2. Resolve location **ngay trước thao tác** trong pha không có structural change.
3. Nếu phải cache row để tăng tốc, gắn với `structuralVersion` và kiểm tra trước khi dùng.
4. Hạn chế `await`/callback có thể gây reentrancy giữa resolve và đọc/ghi.
5. Với nhiều worker, có barrier, ownership hoặc lease bảo đảm bảng không đổi trong pha quét.

Một handle còn sống qua archetype migration không đồng nghĩa location cũ còn dùng được: **generation của entity có thể giữ nguyên, location vẫn đổi**.

## 15. TypedArray: count, capacity và reallocation

Với dữ liệu theo cột thật, chương trình có thể dùng:

```text
entityIds : Uint32Array(capacity)
posX      : Float32Array(capacity)
posY      : Float32Array(capacity)
velX      : Float32Array(capacity)
velY      : Float32Array(capacity)
health    : Uint16Array(capacity)
count     : số hàng sống, count <= capacity
```

Typed array không `push` theo kiểu mảng động. Khi tăng capacity, phải cấp và copy **đủ tất cả cột** có hàng sống, rồi công bố những view mới theo một ranh giới an toàn. Cần tách `count` và `capacity`; vùng còn thừa thường có giá trị 0 nhưng **không phải entity đang tồn tại**.

`subarray` trả **view chia sẻ ArrayBuffer**, không tạo snapshot bất biến. Nếu chunk được trả về pool rồi tái sử dụng, consumer giữ view có thể nhìn thấy dữ liệu entity mới. Hãy dùng snapshot copy, handoff ownership hoặc lease/reference counting theo hợp đồng. Freeze object bao ngoài không làm byte bên trong immutable.

Khi dùng `Float32Array`, số được làm tròn về float32, khác với `number` của JavaScript. Kiểm thử số học có thể cần tolerance, nhưng **không được chấp nhận lệch entity ID như sai số float**.

## 16. Song song hóa và công bố snapshot nhất quán

SoA giúp nhiều worker quét các đoạn khác nhau, nhưng **quyền ghi** phải rõ:

| Trường hợp | Điều kiện an toàn |
| --- | --- |
| Nhiều worker đọc cùng bảng | Không có structural/mutable writer trong pha đọc hoặc có snapshot ổn định |
| Mỗi worker ghi một đoạn posX khác nhau | Phân vùng không chồng, barrier trước khi reader khác dùng |
| Một worker despawn khi worker khác duyệt | Deferred command buffer / độc quyền structural phase |
| Hai worker cùng update một entity | Quy tắc đồng bộ, phân quyền hoặc deterministic merge |
| SharedArrayBuffer | Giao thức Atomics/barrier, không chỉ freeze wrapper |
| Renderer đọc frame trước | Double buffering hoặc snapshot ổn định đến khi render xong |

Một `Atomics.store` cho một phần tử không tự biến **toàn bộ mảng nhiều cột** thành một snapshot nguyên tử. Muốn reader thấy trạng thái nhất quán của nhiều thành phần phải có giao thức publish/lease/snapshot phù hợp.

Giữ dữ liệu mutable **bên trong pha được sở hữu độc quyền** rồi công bố snapshot ở ranh giới là một lựa chọn hợp lý của lập trình hướng dữ liệu; không cần freeze từng phép cộng trong vòng lặp nóng.

## 17. ECS, batching và lỗi căn chỉnh trên nhiều chunk

Một system Movement muốn quét `Position + Velocity` có thể duyệt từng archetype chunk có đủ hai component:

```text
for each matching archetype:
  for each chunk:
    for row in [0, chunk.count):
      posX[row] += velX[row] * dt
```

Điều kiện: các cột nằm **trong cùng chunk** và cùng row của cùng entity. Không được dùng row của chunk A để đọc cột Velocity của chunk B. Sau khi một entity chuyển archetype, location của nó đổi; hệ thống không được giữ cached row qua structural phase.

Nếu dùng các sparse set khác nhau, phải join theo ID trước hoặc tạo **matched batch** riêng chứa những entity có cả hai component. Benchmark matched batch cần tính cả chi phí join/materialization, không chỉ đo vòng tính đã sẵn các cột căn chỉnh.

Số lượng structural changes cũng là yếu tố chọn layout. Nếu mỗi frame thêm/xóa component rất nhiều nhưng chỉ có ít phép quét, một `Map<EntityId, EntityRecord>` đơn giản có thể thắng về độ rõ ràng và tổng chi phí.

## 18. SIMD không sửa được lỗi căn chỉnh

Với `W` lane, một vòng số học có thể nạp `posX[row..row+W-1]` và `velX[row..row+W-1]`, cộng vận tốc rồi lưu vị trí. Nếu hai cột đã lệch, **mỗi lane áp dụng vận tốc của entity khác**.

Trước khi tối ưu:

- Đảm bảo mỗi lane thuộc đúng entity ở mọi cột.
- Kiểm tra các kích thước `N=0,1,W-1,W,W+1,2W+1` để phát hiện lỗi tail.
- Nếu component tùy chọn, mask chỉ cho phép lane thực sự hiện diện.
- Giữ đúng kiểu số, overflow/rounding và aliasing input/output.
- Không thay cấu trúc khi SIMD đang xử lý batch.
- So kết quả **theo entity ID** với baseline scalar sau cùng một chuỗi add/remove.

Một thuật toán vector hóa có thể nhanh hơn nhưng vẫn sai; **tính đúng của mapping là điều kiện trước hiệu năng**.

## 19. Chẩn đoán khi lỗi chỉ xuất hiện sau nhiều frame

| Triệu chứng | Giả thuyết | Cách kiểm |
| --- | --- | --- |
| Entity bỗng chuyển động sai sau một despawn | Swap thiếu Velocity hoặc sai map | Log ID, oldRow, movedId, newRow, snapshot |
| Tất cả cột cùng dài mà giá trị sai | Xóa/sort khác row | So với oracle theo ID |
| Truy cập row ngoài miền | Cached row qua structural change | Structural version và location hiện hành |
| Entity mới có health/velocity cũ | Reuse slot không reset, thiếu generation | Test respawn và default |
| Component tùy chọn có “dữ liệu ma” | Không có membership mask hoặc cleanup | Kiểm tra add/remove component |
| Sai sau resize chunk | Quên copy cột, offset/stride sai | So cùng ID trước/sau reallocation |
| Sai khi chạy đa worker | Structural phase xen read/write | Test tuần tự, thêm barrier và ownership |
| Sai chỉ khi SIMD | Tail/mask hoặc sai alignment | Scalar oracle, N quanh W |
| Memory tăng qua nhiều lần xóa | Retained views, cache/lease, tombstone | Theo dõi vòng đời, live heap |

Log có ích nên ghi entity handle, location cũ/mới, ID của hàng cuối được swap, structuralVersion và tên thao tác. Không cần log toàn bộ thông tin cá nhân/payload để chẩn đoán lỗi row mapping.

**Thứ tự điều tra:** tìm structural change gần lúc dữ liệu bắt đầu sai → kiểm tra ánh xạ và cột → đối chiếu oracle theo ID → sau đó mới xét JIT, SIMD, cache locality hay số học.

## 20. Hiệu năng: xóa giữ thứ tự hay swap-remove?

| Phương án | Chi phí xóa điển hình | Điều thuận lợi | Rủi ro |
| --- | --- | --- | --- |
| Xóa giữ thứ tự | Có thể `O(n)` do dời đuôi | Thứ tự row được giữ | Phải sửa map nhiều hàng, nhiều memory copies |
| Swap-remove | `O(1)` theo số hàng nếu số cột cố định | Phù hợp dense packed storage | Thứ tự đổi; handle/location cache cần cập nhật |
| Tombstone + compact sau | Xóa logic có thể rẻ | Trì hoãn di chuyển dữ liệu | Lỗ hổng/tombstone, quét phải có mask, compaction phức tạp |
| Separate sparse set | Tập component riêng, thêm/xóa linh hoạt | Query theo component nhanh | Join theo ID, mapping riêng từng store |

Benchmark công bằng cần giữ cùng số entity, cùng tập thao tác xóa, cùng kết quả logic sau mỗi bước, đo riêng **structural-change cost** và **kernel cost**, đồng thời xem peak memory và workload với nhiều/lượng ít component tùy chọn. Swap-remove `O(1)` không có nghĩa toàn pipeline luôn nhanh hơn.

Với Java/JVM, array-of-object là mảng tham chiếu, còn mảng nguyên thủy chứa payload liên tiếp. Đổi sang SoA có thể giảm pointer chasing cho phép quét, nhưng cũng tăng chi phí đồng bộ cột và chuyển layout. Đừng kết luận từ độ dài source code hoặc một microbenchmark duy nhất.

## 21. Bảng kiểm code review structural change

- Các cột trong cùng bảng có cùng **số hàng sống** không?
- Mỗi row có cùng entity ID cho mọi component bắt buộc không?
- Mỗi thao tác add/remove/sort/swap cập nhật **đủ tất cả cột** không?
- Map `entityId → row/location` được cập nhật sau dời hàng chưa?
- ID bị hủy có bị invalidate generation, handle cũ có bị từ chối không?
- Nếu chỉ xóa hàng cuối, code có bỏ qua swap và vẫn cleanup đủ không?
- Nếu giữ thứ tự, đã cập nhật location của **tất cả hàng bị dời** chưa?
- Nếu component tùy chọn, đã có mask/archetype/store riêng hợp lệ chưa?
- Nếu hai store độc lập, code có join bằng **ID** thay vì row index không?
- Iterator/cached row/view có bị sử dụng sau structural change hoặc `await` không?
- Reader có thể thấy bảng đang sửa dở không? Có phase/barrier/snapshot không?
- Test có so **từng component theo entity ID**, không chỉ so độ dài hay tổng không?
- Có test xóa đầu/giữa/cuối, recycle, resize, migration và chuỗi ngẫu nhiên không?
- Có kế hoạch rollback khi đổi layout dữ liệu, version và source snapshot không?
- Đã đo locality và chi phí structural changes trên workload thật chưa?

## 22. Các sai lầm thường gặp

1. Chỉ `splice` cột Position, quên Velocity.
2. Xóa hai cột ở **hai chỉ số khác nhau**; độ dài giống nhau nhưng dữ liệu sai.
3. Thêm Position mà quên khởi tạo component bắt buộc.
4. Sort một cột và không áp cùng hoán vị cho các cột còn lại.
5. Dùng một row toàn cục cho các sparse set riêng.
6. Dùng dense row làm entity ID lâu dài.
7. Swap last chỉ ở một phần cột, bỏ quên Health hoặc cột mới thêm.
8. Không cập nhật map của entity bị swap.
9. Xóa entity khỏi map nhưng vẫn công bố bảng nửa cập nhật.
10. Tái sử dụng ID mà không có generation.
11. Không reset giá trị khi tái sử dụng slot.
12. Migration archetype quên sửa location entity bị dời ở bảng nguồn.
13. Giữ row trong callback/async task sau khi compact.
14. Duyệt `for(row++)` và xóa swap trực tiếp, bỏ sót entity vừa chuyển đến.
15. Dùng zero trong typed array để thay cho dấu hiệu “không có component”.
16. Resize thiếu một cột hoặc dùng sai offset/stride.
17. Để pool tái sử dụng ArrayBuffer trong khi consumer còn view.
18. Cho nhiều worker đọc/ghi structural state không có barrier.
19. Test chỉ xác nhận `array.length` bằng nhau.
20. Test chỉ so checksum/tổng, không so theo ID.
21. Test yêu cầu thứ tự sau swap-remove dù thứ tự không nằm trong hợp đồng.
22. Tưởng SIMD có thể “sửa” lỗi ánh xạ entity.
23. Tối ưu cấu trúc trước khi chứng minh phần quét chiếm chi phí đáng kể.
24. Đổi schema hoặc location model mà không giữ đường rollback/đối chứng.

## 23. Bài tập vận dụng

Một mô phỏng có **250.000 entity**: phần lớn có Position, khoảng 80% có Velocity và 10% có Health. Movement, Damage và Render chạy theo frame; entity thường được spawn/despawn, có thể thêm/xóa Velocity và được chia thành nhiều chunk xử lý theo lô.

1. Tái hiện lỗi mục 2 với A/B/C, giải thích vì sao C nhận vận tốc của B mà không có exception.
2. Tạo thêm một lỗi xóa cùng số phần tử nhưng **khác row** ở Position và Velocity. Chứng minh length check không phát hiện.
3. Viết hợp đồng cho bảng chung `{Position,Velocity}`: số hàng, ID, rowById, generation và phạm vi quyền ghi.
4. So sánh xóa giữ thứ tự với swap-remove cho A/B/C/D; cập nhật mọi giá trị và location cụ thể.
5. Giải thích vì sao một sparse set Velocity riêng có thể chứa D/A/C trong khi Position chứa A/B/C/D; viết join đúng bằng ID.
6. Thiết kế cơ chế thêm Velocity cho entity thuộc archetype `{Position}`; vẽ các bước cập nhật hai bảng và world location.
7. Tự chạy `aligned-components.test.mjs`; bỏ cố ý dòng `this.#vy[row] = this.#vy[last]` trong remove và xác định test nào bắt lỗi.
8. Xây model tham chiếu `Map<id:generation, immutableRecord>` và đối chiếu với bảng SoA sau mỗi add/remove/advance.
9. Sinh chuỗi 1.000 thao tác có seed: add, remove, respawn, add/remove optional component. Khi lỗi, ghi seed và các thao tác để tái hiện.
10. Thiết kế test xóa trong vòng duyệt: cho biết vì sao vòng `for(row++)` bỏ sót entity sau swap và sửa bằng vòng while hoặc command buffer.
11. Kiểm tra table/chunk khi tăng capacity; mọi cột phải copy cùng row sống và reader không thấy cấu trúc dở dang.
12. Đề xuất lease hoặc double buffering khi Render giữ snapshot còn Movement cập nhật và allocator tái sử dụng chunk.
13. Lập test `N=0,1,W-1,W,W+1` cho SIMD sau khi compact; oracle so từng ID chứ không chỉ tổng tọa độ.
14. Benchmark xóa đầu/giữa/cuối bằng stable delete và swap-remove với cùng chuỗi thao tác; đo thêm kernel và chi phí sửa map.
15. Lập checklist rollback khi thay AoS bằng SoA/ECS trong hệ thống thật: schema/ID/ownership, golden tests, shadow comparison cùng revision và giới hạn peak memory.

**Tự kiểm tra:** trong **một bảng chung**, `posX[i]` và `velX[i]` chỉ cùng entity nếu các cột giữ **cùng thứ tự entity** sau mọi structural change. Trong **hai sparse set khác nhau**, không được mặc định zip bằng `i`: phải join theo entity ID. Với swap-remove, phải chuyển toàn bộ component, cập nhật map và vô hiệu cached row; nếu ID được tái sử dụng phải so generation. Test đúng là kiểm tra **đúng giá trị của đúng entity**, không chỉ độ dài của các mảng.

**Ghi nhớ:** SoA/ECS chỉ đem lại lợi ích khi quan hệ giữa **entity ID, location và mọi cột component** được bảo toàn. Mọi thao tác thêm, xóa, sort, compact và archetype migration cần đi qua một API có chủ sở hữu, giữ bảng căn chỉnh và công bố dữ liệu nhất quán. Hãy đối chiếu theo entity sau các chuỗi thao tác, dùng generation để chống stale handle, và tách structural changes khỏi vòng quét/batch/SIMD. **Không có cache locality hoặc vectorization nào bù được một mảng thành phần đã lệch chỉ mục.**
