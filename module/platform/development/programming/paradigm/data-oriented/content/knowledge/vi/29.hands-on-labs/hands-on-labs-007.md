# Xây dựng kho dữ liệu dày đặc có định danh ổn định

> **Chương:** Bài thực hành  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Bài lab:** Thiết kế, triển khai và kiểm chứng một kho dữ liệu theo cột (SoA) với các hàng lưu trữ dày đặc, thao tác thêm/xóa nhanh và *entity handle* có thế hệ (*generation*) để danh tính không phụ thuộc vào vị trí vật lý.

Một kho dữ liệu dày đặc thường là lựa chọn tốt cho các vòng lặp chạy nhiều lần: dữ liệu liên tục, ít lỗ trống, có thể đọc những cột cần thiết và xử lý theo lô. Nhưng một vấn đề xuất hiện ngay khi ta xóa phần tử ở giữa: để giữ mảng dày đặc, ta chuyển phần tử cuối đến lỗ trống. **Chỉ số hàng đã được lưu ở nơi khác sẽ không còn biểu diễn cùng thực thể.**

Nếu chỉ sử dụng `row=5` làm định danh, một phép xóa có thể khiến row 5 chứa đối tượng khác mà vẫn là chỉ số hợp lệ. Đây là lỗi *wrong-but-valid*: chương trình không crash nhưng sửa nhầm entity. Nếu tái sử dụng slot ID mà không có generation, một tham chiếu tới entity đã chết lại có thể trở thành hợp lệ cho entity vừa được tạo.

Bài lab xây một kho dữ liệu giải quyết đồng thời hai yêu cầu:

1. **Lưu dày đặc** để giữ tính cục bộ cho các phép quét Position/Velocity/Active.
2. **Định danh ổn định trong suốt vòng đời entity** để thêm, xóa, compact hoặc tăng capacity không làm đổi nghĩa handle của entity còn sống.

Tư duy này nằm ở trung tâm **DATA_ORIENTED_PROGRAMMING**: hợp đồng dữ liệu và danh tính được biểu diễn rõ, phép xử lý được tách khỏi layout, trạng thái khả biến chỉ thay đổi trong phạm vi được sở hữu; sau khi đúng về ngữ nghĩa mới cân nhắc cache locality, batch, ECS hoặc SIMD.

## 1. Đầu ra thực hành và tiêu chí hoàn thành

Kết thúc bài, bạn sẽ có một lớp TypeScript tên `DenseParticleStore` với các khả năng:

- `insert(value)` tạo một entity và trả handle `{slot,generation}`.
- `get(handle)` tra đúng entity sau mọi lần dồn hàng hoặc tăng capacity.
- `set(handle,value)` cập nhật các giá trị số nhưng không đổi danh tính hay layout.
- `remove(handle)` xóa entity theo kiểu *swap-and-pop*.
- `isAlive(handle)` phân biệt handle hợp lệ với handle cũ đã hết vòng đời.
- `snapshotLocation(handle)` trả thông tin vị trí có **epoch**, chỉ dùng trong phạm vi đã được xác nhận.
- `readFromLocation(snapshot)` từ chối cached row đã lỗi thời.
- `forEach(visitor)` quét hàng dày đặc, chặn thay đổi cấu trúc trong vòng lặp.
- `snapshot()` tạo bản sao giá trị theo stable identity phục vụ kiểm thử/serialization.
- `assertInvariants()` kiểm tính nhất quán hai chiều giữa kho dày đặc và bảng slot.

Bài còn cung cấp *golden tests*, kiểm thử generational handles, kiểm thử chuỗi thao tác có seed, reference model, benchmark có điều kiện và các bài mở rộng dành cho ECS.

### 1.1. Tiêu chí nghiệm thu

Một bài làm được xem là đạt phần cốt lõi nếu:

1. Không một handle còn sống nào đọc nhầm giá trị của entity khác.
2. Xóa một row giữa mảng có cập nhật vị trí của entity bị kéo từ cuối lên.
3. Handle của entity đã xóa bị từ chối, **kể cả sau khi slot được tái sử dụng**.
4. Các cột SoA luôn cùng độ dài vật lý (*capacity*) và các hàng đang dùng luôn nằm trong `[0,size)`.
5. Khi capacity tăng, dữ liệu và ánh xạ theo slot không đổi nghĩa.
6. Một cached location từ trước thay đổi cấu trúc bị phát hiện là cũ.
7. Chèn/xóa khi đang duyệt bằng `forEach` bị từ chối thay vì âm thầm làm mất hàng.
8. Test so kết quả theo `slot:generation`, **không so theo thứ tự row**.
9. Chạy benchmark chỉ sau khi các invariant tests đạt.
10. Báo rõ các hạn chế: chưa có thread-safe ownership, rollback khi hết bộ nhớ hoặc resource-bearing components.

## 2. Bối cảnh: lưu liên tục nhưng không coi hàng là ID

Giả sử kho chứa bốn particles:

```text
Dense row            0         1         2         3
slot                 0         1         2         3
generation           1         1         1         1
x                   10        20        30        40
vx                 0.1       0.2       0.3       0.4
active                1         1         0         1
```

Khi xóa particle tại row 1, ta đưa row cuối vào chỗ đó:

```text
Before: [slot 0, slot 1, slot 2, slot 3]
Remove slot 1 / row 1
After:  [slot 0, slot 3, slot 2]
                     ^
                     slot 3 chuyển từ row 3 → row 1
```

Kho cần cập nhật:

```text
rowOfSlot[1] = -1      // slot 1 không còn sống
rowOfSlot[3] = 1       // slot 3 vẫn sống, đổi vị trí
alive[1] = false
generation[1] = 2     // handle {slot:1,generation:1} lỗi thời
freeSlots.push(1)     // slot 1 có thể dùng lại
size = 3
```

Sau đó `insert` có thể tái sử dụng slot 1, nhưng phải trả handle `{slot:1,generation:2}`. Handle `{slot:1,generation:1}` vẫn vô hiệu.

### 2.1. Hai phép ánh xạ quan trọng

Trong kho:

\[
\operatorname{rowOfSlot}[\operatorname{slotByRow}[r]]=r
\]

với mọi hàng \(r\) đang hoạt động, và:

\[
\operatorname{slotByRow}[\operatorname{rowOfSlot}[s]]=s
\]

với mọi slot \(s\) còn sống.

Ta sẽ kiểm chứng **cả hai chiều**. Chỉ kiểm rằng mọi row có dữ liệu không phát hiện được một registry trỏ sang row sai; chỉ kiểm rằng mọi handle tìm được row không phát hiện được duplicate slot ở hai hàng.

### 2.2. Danh tính, slot, generation, row, epoch

| Giá trị | Vai trò | Có thể thay khi nào? |
| --- | --- | --- |
| **Slot** | Mã vị trí trong bảng registry | Slot cũ được tái sử dụng sau khi entity chết |
| **Generation** | Phân biệt các vòng đời dùng cùng slot | Tăng khi xóa entity |
| **Handle** | Cặp `slot + generation` | Giữ nguyên trong vòng đời entity |
| **Dense row** | Vị trí hiện tại trong SoA | Đổi khi xóa/compact/sort |
| **Capacity** | Số hàng có vùng nhớ đã cấp | Tăng khi buffer phải lớn hơn |
| **Size** | Số entity sống | Tăng/giảm theo insert/remove |
| **Structural epoch** | Phiên bản layout/membership | Tăng sau insert/remove |
| **Data value** | Position, Velocity, Active | Đổi khi set mà không cần đổi row |

**Generation không thay thế row; row không thay thế handle; epoch không thay thế synchronization.**

## 3. Phạm vi của mô hình và môi trường

Ta cài một kho chứa những particle có:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;
```

Mỗi entity có đầy đủ các cột Position/Velocity/Active; chưa có tùy chọn thiếu component hoặc chuyển archetype. Đây là **bài nền tảng về dense storage và stable identity**, không phải toàn bộ ECS.

Mã sử dụng:

- TypeScript, tương thích môi trường Node.js hiện đại có typed arrays.
- `Float64Array` cho bốn cột số thực.
- `Uint8Array` cho active mask 0/1.
- `Uint32Array` lưu slot theo dense row.
- `number[]` cho bảng slot→row, generation, liveness và free list.
- Kho duy nhất **single-threaded**, chưa dùng SharedArrayBuffer.
- Mỗi method kết thúc thành công sẽ khôi phục toàn bộ invariants.

**Không chạy các lệnh sau trong bài được biên soạn này.** Chúng là hướng dẫn để người học tự tạo dự án thí nghiệm:

```bash
mkdir dense-store-lab
cd dense-store-lab
npm init -y
npm install --save-dev typescript tsx @types/node
```

Có thể lưu phần lớp chính thành `dense-store.ts` và các test thành `dense-store.test.ts`. Với môi trường Node/TypeScript khác, chọn `tsconfig`/module resolution tương ứng; bài dùng cú pháp TypeScript thông thường, không dựa vào một framework UI.

### 3.1. Phương án biên dịch kiểm tra kiểu

```bash
npx tsc --strict --noEmit --target ES2022 \
  --module NodeNext --moduleResolution NodeNext \
  dense-store.ts dense-store.test.ts
```

Ký hiệu nối dòng bằng `\` phía trên là kiểu shell POSIX; trên PowerShell hãy chạy thành **một dòng** hoặc dùng cú pháp nối dòng của PowerShell, không sao chép trực tiếp `\` sang Windows terminal.

Ví dụ một dòng:

```text
npx tsc --strict --noEmit --target ES2022 --module NodeNext --moduleResolution NodeNext dense-store.ts dense-store.test.ts
```

**Lưu ý:** Các ví dụ được thiết kế để ghép thành mã chạy được, nhưng bài không tuyên bố đã thực thi compiler/test tại thời điểm soạn. Người học cần thực sự chạy và điều chỉnh cấu hình theo runtime tại máy của mình.

## 4. Thiết kế dữ liệu logic và dữ liệu vật lý

Có hai lớp hợp đồng.

**Hợp đồng logic:** một particle được định danh bởi handle và có đúng năm trường `x,y,vx,vy,active`. Từng trường số phải là finite number; `active` là boolean.

**Hợp đồng vật lý:** kho có một số hàng dày đặc từ 0 tới `size-1`; dữ liệu các cột tại cùng row thuộc cùng một slot.

```mermaid
flowchart LR
    H["Handle {slot,generation}"] --> V["Validate lifetime"]
    V --> M["rowOfSlot[slot]"]
    M --> R["dense row"]
    R --> S["slotByRow[row]"]
    R --> X["xs[row], ys[row]"]
    R --> W["vxs[row], vys[row], activeBits[row]"]
    S --> Q{"S == handle.slot?"}
    Q -->|Đúng| Z["Value snapshot"]
    Q -->|Sai| E["Invariant violation"]
```

### 4.1. Vì sao phải lưu cả `slotByRow`?

Nếu chỉ lưu `rowOfSlot`, khi xóa một row và kéo hàng cuối vào lỗ trống ta không biết slot nào đang nằm ở hàng cuối để cập nhật mapping. `slotByRow[last]` cung cấp ID của entity bị chuyển.

### 4.2. Vì sao không cấp phát một triệu object từ đầu?

Dense SoA cho phép chỉ giữ những cột cần dùng trong kernel. Ví dụ chỉ cập nhật Position từ Velocity thì không cần đưa các object wrapper, strings hoặc metadata lạnh vào vòng lặp. Ta vẫn giữ registry riêng để giải quyết định danh mà không nhét con trỏ lồng nhau vào mỗi hàng.

### 4.3. Memory budget gần đúng

Với mỗi entity đang dùng, payload các cột là:

\[
4\times8 + 1 + 4 = 37\text{ bytes}
\]

gồm bốn số float64 (32 byte), một byte active mask và bốn byte slot ID. Đây **chưa tính** bảng registry, free-list, padding/allocator overhead, backing arrays đã reserve mà chưa dùng, runtime bookkeeping, snapshot hoặc GC.

Với capacity \(C\), riêng payload SoA lý tưởng khoảng \(37C\) byte, không phải \(37\times size\) nếu đã reserve nhiều hơn số thực dùng.

## 5. Lộ trình thao tác

Ta sẽ thực hiện lab theo chuỗi:

1. Định nghĩa `EntityHandle`, `Particle` và `LocationSnapshot`.
2. Tạo các cột và registry.
3. Tăng capacity bằng cách copy đồng bộ toàn bộ cột.
4. Validate handle/generation.
5. Insert vào cuối dense region.
6. Get/set qua handle, không expose writable columns.
7. Remove bằng swap-and-pop, cập nhật slot bị kéo vào lỗ.
8. Tăng epoch và phát hiện cached location sai.
9. Duyệt theo hàng với structural guard.
10. Snapshot theo stable handle.
11. Assert invariants hai chiều.
12. Viết test cho xóa giữa và tái sử dụng slot.
13. Chạy seeded operations đối chiếu reference model.
14. Đo benchmark và phân tích tradeoff.

Các mục 6–17 cung cấp **những đoạn code liên tiếp nằm trong cùng một lớp**. Khi sao chép để biên dịch, hãy ghép chúng theo đúng thứ tự; các phần thuyết minh Markdown không phải nội dung chèn vào giữa class. Những đoạn test từ mục 19 trở đi đặt bên ngoài class.

## 6. Khai báo types, sentinel và giới hạn

```typescript
export type EntityHandle = Readonly<{
  slot: number;
  generation: number;
}>;

export type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;

export type LocationSnapshot = Readonly<{
  slot: number;
  generation: number;
  row: number;
  epoch: number;
}>;

export type EntityRecord = Readonly<{
  handle: EntityHandle;
  value: Particle;
}>;

export type StoreSnapshot = Readonly<{
  epoch: number;
  records: readonly EntityRecord[];
}>;

const MAX_PARTICLES = 1_000_000;
const NO_ROW = -1;
```

### 6.1. Chọn slot làm số nguyên không âm

Slot ở đây là index của bảng registry, giới hạn bởi `MAX_PARTICLES`. Vì `MAX_PARTICLES` nhỏ hơn \(2^{32}\), `Uint32Array` đủ chứa slot IDs. Generation là `number` safe integer, được tăng khi destroy; trước khi tăng phải chặn overflow để không tạo lại handle đời cũ.

**Không dùng generation modulo 256 hoặc modulo 65536** nếu một slot có thể được tái sử dụng nhiều lần: sau đủ số vòng, handle cũ có thể vô tình trùng generation mới (*ABA*).

### 6.2. Handle không phải token bảo mật

Một đối tượng `{slot,generation}` không chứa quyền truy cập và không đủ để xác thực người dùng. Nếu expose handle qua API đa tenant, cần kiểm tra ownership/authorization riêng. Generation giúp chống stale references, **không phải credential chống giả mạo**.

### 6.3. Vì sao dùng sentinel `-1`?

Row 0 hợp lệ. Không dùng giá trị mặc định 0 của một mảng số làm “không tồn tại”, vì như vậy lẫn giữa slot chết và entity nằm ở row đầu. `rowOfSlot[slot] === -1` có nghĩa slot không sở hữu một row nào.

## 7. Tạo lớp và các vùng chứa

```typescript
export class DenseParticleStore {
  // Dense columns: chỉ các hàng [0, size) đang dùng.
  private slotByRow: Uint32Array;
  private xs: Float64Array;
  private ys: Float64Array;
  private vxs: Float64Array;
  private vys: Float64Array;
  private activeBits: Uint8Array;

  // Sparse slot registry.
  private readonly rowOfSlot: number[] = [];
  private readonly generationOfSlot: number[] = [];
  private readonly occupied: boolean[] = [];
  private readonly freeSlots: number[] = [];

  private _size = 0;
  private _epoch = 0;
  private activeIterators = 0;

  constructor(initialCapacity = 4) {
    if (
      !Number.isSafeInteger(initialCapacity) ||
      initialCapacity < 0 ||
      initialCapacity > MAX_PARTICLES
    ) {
      throw new RangeError("initialCapacity không hợp lệ");
    }

    this.slotByRow = new Uint32Array(initialCapacity);
    this.xs = new Float64Array(initialCapacity);
    this.ys = new Float64Array(initialCapacity);
    this.vxs = new Float64Array(initialCapacity);
    this.vys = new Float64Array(initialCapacity);
    this.activeBits = new Uint8Array(initialCapacity);
  }

  get size(): number {
    return this._size;
  }

  get capacity(): number {
    return this.slotByRow.length;
  }

  get structureEpoch(): number {
    return this._epoch;
  }

  private validateParticle(value: Particle): void {
    if (
      value === null ||
      typeof value !== "object" ||
      typeof value.active !== "boolean" ||
      !Number.isFinite(value.x) ||
      !Number.isFinite(value.y) ||
      !Number.isFinite(value.vx) ||
      !Number.isFinite(value.vy)
    ) {
      throw new TypeError("Particle không hợp lệ");
    }
  }

  private assertStructureWritable(): void {
    if (this.activeIterators !== 0) {
      throw new Error(
        "Không được đổi layout khi đang forEach"
      );
    }

    if (this._epoch >= Number.MAX_SAFE_INTEGER) {
      throw new Error("Structural epoch đã đầy");
    }
  }
```

Đoạn đầu này mở `class DenseParticleStore`; các phương thức kế tiếp nằm **trong chính class** cho tới khi mục 17 đóng `}`.

### 7.1. Không expose backing arrays

Các mảng là `private` trong TypeScript. Đây chủ yếu là rào cản ở thời điểm kiểm tra kiểu; nếu môi trường cho phép code phản chiếu/cast vào nội bộ hoặc sử dụng `private` của TypeScript, không coi đây là sandbox bảo mật. Một API sản xuất có thể dùng ECMAScript `#private` hoặc module closure nếu cần runtime encapsulation mạnh hơn.

Trọng tâm thiết kế là **không trả raw mutable view ra API công khai**: các lời gọi thông thường chỉ nhận/trả giá trị và handle.

### 7.2. Single-threaded contract

`activeIterators` là guard chống *structural reentrancy* trong cùng luồng JS. Nó **không phải lock đa luồng** và không làm lớp an toàn khi chia sẻ memory giữa workers. Bài sau sẽ xem cách phân phase/snapshot cho concurrency.

## 8. Tăng capacity mà không thay danh tính

```typescript
  private ensureCapacity(required: number): void {
    if (required <= this.capacity) return;

    if (
      !Number.isSafeInteger(required) ||
      required < 0 ||
      required > MAX_PARTICLES
    ) {
      throw new RangeError("Capacity quá giới hạn");
    }

    const next = Math.min(
      MAX_PARTICLES,
      Math.max(required, Math.max(1, this.capacity * 2))
    );

    const newSlotByRow = new Uint32Array(next);
    const newXs = new Float64Array(next);
    const newYs = new Float64Array(next);
    const newVxs = new Float64Array(next);
    const newVys = new Float64Array(next);
    const newActiveBits = new Uint8Array(next);

    // Copy CHỈ phần đang sử dụng; bỏ dung lượng dư.
    newSlotByRow.set(this.slotByRow.subarray(0, this._size));
    newXs.set(this.xs.subarray(0, this._size));
    newYs.set(this.ys.subarray(0, this._size));
    newVxs.set(this.vxs.subarray(0, this._size));
    newVys.set(this.vys.subarray(0, this._size));
    newActiveBits.set(
      this.activeBits.subarray(0, this._size)
    );

    // Công bố các backing arrays mới khi chúng đều sẵn sàng.
    this.slotByRow = newSlotByRow;
    this.xs = newXs;
    this.ys = newYs;
    this.vxs = newVxs;
    this.vys = newVys;
    this.activeBits = newActiveBits;
  }
```

### 8.1. Vì sao không dùng `Float64Array.push`?

Typed array có kích thước cố định đối với backing buffer thông thường. Không có `push` như `number[]`. Mô hình minh họa cấp một buffer lớn hơn rồi copy dữ liệu. Một engine tối ưu có thể dùng chunked storage, allocator hoặc resizable buffers với những hợp đồng khác; **danh tính entity vẫn không được đồng nhất với địa chỉ backing**.

### 8.2. Capacity tăng, row vẫn đúng; view cũ có thể sai

Nếu copy toàn bộ dữ liệu theo cùng row, `rowOfSlot` vẫn chỉ tới row tương đương trong storage mới. Nhưng một consumer đã được trả `Float64Array` cũ sẽ **không tự đổi** thành view mới. Vì vậy class không trả raw column buffers ra bên ngoài.

`ensureCapacity` chỉ được gọi nội bộ từ `insert` trong lab; `insert` tăng epoch sau khi hoàn tất. Nếu sau này thêm `reserve()` công khai có thể thay backing arrays dù `size` không đổi, **reserve cũng phải tăng epoch** để invalid location/view leases phù hợp.

### 8.3. Exception safety có giới hạn

Đoạn code cấp sáu arrays trước khi công bố chúng, nên khi allocation thất bại trước các assignments, storage cũ thường chưa bị thay. Nhưng ví dụ **không hứa strong exception guarantee toàn chương trình**, đặc biệt với allocation failures trong registry arrays và các mutation sau đó. Một engine production phải có chiến lược reserve/rollback/error containment rõ.

### 8.4. Tốc độ tăng đôi và tradeoff

Capacity tăng gấp đôi làm chi phí sao chép được phân bổ theo nhiều lần insert trong mô hình amortized O(1), trong khi đỉnh memory và dung lượng chưa dùng có thể tăng đáng kể. Nếu mỗi một lần tăng cần copy nhiều cột lớn, growth spikes cũng có thể ảnh hưởng latency.

Một production benchmark cần đo *peak bytes*, allocation rate và stall khi grow, không chỉ thời gian insert steady-state.

## 9. Kiểm tra handle và tra dense row hiện tại

```typescript
  private resolve(handle: EntityHandle): number {
    if (
      handle === null ||
      typeof handle !== "object" ||
      !Number.isSafeInteger(handle.slot) ||
      !Number.isSafeInteger(handle.generation) ||
      handle.slot < 0 ||
      handle.generation < 1 ||
      this.occupied[handle.slot] !== true ||
      this.generationOfSlot[handle.slot] !==
        handle.generation
    ) {
      throw new Error("Invalid hoặc stale EntityHandle");
    }

    const row = this.rowOfSlot[handle.slot];

    if (
      !Number.isSafeInteger(row) ||
      row < 0 ||
      row >= this._size ||
      this.slotByRow[row] !== handle.slot
    ) {
      throw new Error("Registry↔dense invariant bị phá");
    }

    return row;
  }

  isAlive(handle: EntityHandle): boolean {
    if (
      handle === null ||
      typeof handle !== "object" ||
      !Number.isSafeInteger(handle.slot) ||
      !Number.isSafeInteger(handle.generation) ||
      handle.slot < 0 ||
      handle.generation < 1
    ) {
      return false;
    }

    return (
      this.occupied[handle.slot] === true &&
      this.generationOfSlot[handle.slot] ===
        handle.generation
    );
  }
```

### 9.1. Vì sao `resolve` kiểm cả `slotByRow[row]`?

Có thể vì một bug trong `remove` mà `rowOfSlot[E4]` vẫn là 3 khi E4 đã được chuyển đến row 1. Nếu chỉ kiểm slot còn alive và row trong range, hàm có thể trả giá trị sai. Kiểm ngược `slotByRow[row]===slot` giúp chặn một nhóm lỗi mapping sớm.

### 9.2. `isAlive` là truy vấn về lifetime, không phải dữ liệu

`isAlive` chỉ kiểm alive/generation; ở trạng thái đúng của class, đó là đủ để phân biệt entity sống. Khi dữ liệu nội bộ bị hỏng, `resolve` kiểm thêm mapping và ném invariant error; vì thế dùng `get` trong các test để đảm bảo dữ liệu truy xuất được, không chỉ `isAlive===true`.

### 9.3. Mỗi handle chỉ nói “entity nào”, không nói “row nào”

Một handle được giữ qua nhiều lần insert/remove vẫn có thể dùng `resolve` để tìm row mới của entity sống. **Không cache kết quả `resolve` xuyên structural changes** trừ khi có bảo vệ phiên bản hoặc ownership.

## 10. Chèn vào cuối vùng dày đặc

```typescript
  insert(value: Particle): EntityHandle {
    this.assertStructureWritable();
    this.validateParticle(value);

    if (this._size >= MAX_PARTICLES) {
      throw new RangeError("Kho đã đạt giới hạn");
    }

    // Làm đủ capacity TRƯỚC khi thay free list.
    this.ensureCapacity(this._size + 1);

    let slot = this.freeSlots.pop();

    if (slot === undefined) {
      slot = this.generationOfSlot.length;

      if (slot >= MAX_PARTICLES) {
        throw new RangeError("Không còn slot mới");
      }

      this.generationOfSlot.push(1);
      this.rowOfSlot.push(NO_ROW);
      this.occupied.push(false);
    }

    const row = this._size;

    this.slotByRow[row] = slot;
    this.xs[row] = value.x;
    this.ys[row] = value.y;
    this.vxs[row] = value.vx;
    this.vys[row] = value.vy;
    this.activeBits[row] = value.active ? 1 : 0;

    this.rowOfSlot[slot] = row;
    this.occupied[slot] = true;
    this._size++;
    this._epoch++;

    return Object.freeze({
      slot,
      generation: this.generationOfSlot[slot],
    });
  }
```

### 10.1. Dữ liệu mới luôn ở cuối

Vì `row=this._size`, insert liên tục giữ hàng active liên tiếp `[0,size)`. Không phải scan qua hàng trống để tìm nơi chèn.

### 10.2. Slot có thể cũ, nhưng handle phải mới

Khi `freeSlots` có slot bị xóa trước đó, `insert` tái sử dụng **slot** nhưng giữ generation đã được tăng ở `remove`. Nếu không tăng generation ở destroy, handle cũ có thể trỏ nhầm entity mới.

### 10.3. Vì sao kiểm input trước khi sửa kho?

Hàm gọi `validateParticle` trước khi thay any mapping/free list. Với dữ liệu không hợp lệ, `insert` phải ném lỗi mà không tạo nửa entity. Những lỗi OOM giữa các thao tác JavaScript arrays là trường hợp khác cần thiết kế exception safety cao hơn trong sản phẩm.

### 10.4. Chốt điểm sau bước này

Tại đây, nên tự trả lời:

- Row được chèn mới là gì?
- Làm sao truy ra slot từ row đó?
- Nếu không còn slot rảnh, registry phải mở rộng thế nào?
- Nếu có slot rảnh, generation lấy từ đâu?
- Sau khi insert, `_epoch` thay đổi như thế nào?

## 11. Đọc và ghi giá trị bằng handle

```typescript
  private valueAtRow(row: number): Particle {
    return {
      x: this.xs[row],
      y: this.ys[row],
      vx: this.vxs[row],
      vy: this.vys[row],
      active: this.activeBits[row] === 1,
    };
  }

  get(handle: EntityHandle): Particle {
    const row = this.resolve(handle);
    return this.valueAtRow(row);
  }

  set(handle: EntityHandle, value: Particle): void {
    this.validateParticle(value);
    const row = this.resolve(handle);

    this.xs[row] = value.x;
    this.ys[row] = value.y;
    this.vxs[row] = value.vx;
    this.vys[row] = value.vy;
    this.activeBits[row] = value.active ? 1 : 0;
  }
```

### 11.1. Value copy là lựa chọn có chủ ý

`get` trả một object mới gồm số/boolean, **không trả con trỏ tới row**. Caller có thể giữ bản sao này qua structural changes mà không đọc sai entity, nhưng nó là snapshot cũ, không phải live state. Muốn ghi bản mới phải gọi `set(handle,newValue)` và giải quyết vị trí hiện tại.

### 11.2. Không tăng structural epoch khi chỉ thay dữ liệu

`set` không đổi số row, membership hay backing arrays. Do vậy ví dụ không tăng `_epoch`. Nếu yêu cầu kiểm optimistic concurrency cho **giá trị**, cần thêm `dataVersion` hoặc revision theo entity. Structural epoch **không chứng minh data snapshot không đổi**.

### 11.3. Không hiểu `Readonly` là bất biến sâu

`Readonly<Particle>` hạn chế thao tác ở cấp type. Các backing typed arrays vẫn mutable và `set` cố ý thay đổi chúng. Thiết kế DOP tập trung vào **mutation có owner và ranh giới rõ**, không nhất thiết ép mọi giá trị hot-loop thành immutable object.

## 12. Xóa bằng swap-and-pop: trọng tâm của lab

```typescript
  remove(handle: EntityHandle): void {
    this.assertStructureWritable();
    const row = this.resolve(handle);

    const slot = handle.slot;

    if (
      this.generationOfSlot[slot] >=
      Number.MAX_SAFE_INTEGER
    ) {
      throw new Error("Generation vượt giới hạn");
    }

    const lastRow = this._size - 1;

    if (row !== lastRow) {
      // Tìm entity sẽ bị kéo từ hàng cuối vào lỗ trống.
      const movedSlot = this.slotByRow[lastRow];

      // Giữ TẤT CẢ cột của cùng một entity đi cùng nhau.
      this.slotByRow[row] = movedSlot;
      this.xs[row] = this.xs[lastRow];
      this.ys[row] = this.ys[lastRow];
      this.vxs[row] = this.vxs[lastRow];
      this.vys[row] = this.vys[lastRow];
      this.activeBits[row] = this.activeBits[lastRow];

      // Cực kỳ quan trọng: sửa mapping của entity bị kéo.
      this.rowOfSlot[movedSlot] = row;
    }

    // Xóa dữ liệu cũ ở hàng cuối đang rời vùng active.
    this.slotByRow[lastRow] = 0;
    this.xs[lastRow] = 0;
    this.ys[lastRow] = 0;
    this.vxs[lastRow] = 0;
    this.vys[lastRow] = 0;
    this.activeBits[lastRow] = 0;

    this.rowOfSlot[slot] = NO_ROW;
    this.occupied[slot] = false;
    this.generationOfSlot[slot]++;
    this.freeSlots.push(slot);

    this._size--;
    this._epoch++;
  }
```

### 12.1. Nhìn từng bước với bốn entity

```text
Trước:
row       0     1     2     3
slot      0     1     2     3
x        10    20    30    40
rowMap    0     1     2     3

remove({slot:1,generation:1})

Sau:
row       0     1     2
slot      0     3     2
x        10    40    30

rowOfSlot[1] = -1
rowOfSlot[3] =  1
generationOfSlot[1] = 2
occupied[1] = false
freeSlots = [1]
```

Nếu quên cập nhật `rowOfSlot[3] = 1`, entity 3 sống nhưng registry của nó trỏ tới row 3 đã nằm ngoài `size`.

Nếu quên chép `vxs/vys/activeBits`, entity 3 sẽ mang nhầm một phần dữ liệu của entity 1 — có thể vẫn là các số hữu hạn nên rất khó phát hiện bằng bounds check.

### 12.2. Xóa row cuối

Khi `row===lastRow`, không cần di chuyển entity nào. Chỉ cần dọn hàng cuối, cập nhật slot bị xóa và giảm size. Không cố cập nhật một `movedSlot` giả tạo.

### 12.3. Không giữ thứ tự chèn

Swap-and-pop không bảo toàn thứ tự rows. Nếu API yêu cầu thứ tự, cần sort khi tạo output theo stable key, dùng ordered structure hoặc chọn thuật toán erase khác. **Không sửa swap-and-pop thành `splice` mà không xem lại chi phí và invariants.**

### 12.4. Vì sao dọn hàng cuối?

Các cột ở lab là số/boolean nên dọn hàng cuối không cần thiết để GC giải phóng object references (vì không có references), nhưng:

- Làm debug dễ hiểu.
- Tránh để dữ liệu cũ trong vùng inactive mà code lỗi có thể vô tình đọc.
- Tạo tiền đề cho quy tắc scrub dữ liệu khi có yêu cầu bảo mật.

Trong kho thật có cột object references, việc không clear hàng inactive có thể **giữ sống object graphs** lâu hơn vòng đời entity.

### 12.5. Không phải một transaction đầy đủ

Method được thiết kế cho một single-threaded store và dữ liệu primitive. Trong concurrent engine, readers không được thấy trạng thái giữa lúc các cột đang copy và lúc mapping thay đổi. Với resource-bearing components, move/destruction có thể throw; cần transaction/barrier và cleanup riêng.

## 13. Cached location và structural epoch

Ta cố ý cung cấp một API **debug/guarded** để minh họa sự khác nhau giữa handle và cached row.

```typescript
  snapshotLocation(
    handle: EntityHandle
  ): LocationSnapshot {
    const row = this.resolve(handle);

    return Object.freeze({
      slot: handle.slot,
      generation: handle.generation,
      row,
      epoch: this._epoch,
    });
  }

  readFromLocation(
    snapshot: LocationSnapshot
  ): Particle {
    if (snapshot.epoch !== this._epoch) {
      throw new Error("Cached location đã hết hiệu lực");
    }

    const handle: EntityHandle = {
      slot: snapshot.slot,
      generation: snapshot.generation,
    };

    const currentRow = this.resolve(handle);

    if (currentRow !== snapshot.row) {
      throw new Error("Cached row không còn đúng entity");
    }

    return this.valueAtRow(currentRow);
  }
```

### 13.1. Tăng epoch khi nào?

Trong lab:

- `insert`: tăng.
- `remove`: tăng.
- `set`: **không** tăng.
- `ensureCapacity`: chỉ được gọi từ `insert`, được bao bởi epoch của insert.

Khi sau này thêm `compact`, `sort` hoặc `reserve` public, phải xác định chúng có làm invalid cached locations/views không. Nếu có, tăng epoch hoặc dùng cơ chế invalidation chi tiết hơn.

### 13.2. Epoch toàn cục là lựa chọn bảo thủ

Một insert ở cuối không làm thay row của entity cũ, nhưng epoch vẫn tăng. Nó khiến mọi cached snapshot bị từ chối, kể cả khi row của một entity không đổi. Chính sách này đơn giản và an toàn cho lab, đổi lại có thể tạo nhiều lần resolve lại.

Trong engine lớn có thể dùng per-chunk/per-archetype epochs, nhưng **chỉ** khi contract rõ ràng hơn vẫn không bỏ sót invalidation.

### 13.3. Không áp double-check version thành synchronization

Một reader đồng thời xem `epoch` rồi đọc row vẫn có thể gặp writer đổi layout giữa hai bước. Trong native code, đọc cấu trúc đang bị ghi không đồng bộ có thể là data race/undefined behavior. Để xử lý concurrency cần read/write lock, phase barrier, immutable snapshot, pinned chunk hoặc cơ chế epoch reclamation đúng memory model.

**API này được thiết kế cho single-threaded use, không phải lock-free multi-threading.**

## 14. Duyệt kho dày đặc mà không đổi layout giữa vòng lặp

```typescript
  forEach(
    visitor: (
      handle: EntityHandle,
      value: Particle
    ) => void
  ): void {
    this.activeIterators++;

    try {
      for (let row = 0; row < this._size; row++) {
        const slot = this.slotByRow[row];

        visitor(
          Object.freeze({
            slot,
            generation: this.generationOfSlot[slot],
          }),
          this.valueAtRow(row)
        );
      }
    } finally {
      this.activeIterators--;
    }
  }
```

### 14.1. Vì sao chặn insert/remove trong callback?

Nếu một callback xóa chính entity đang được duyệt, swap-and-pop đưa entity cuối vào row hiện tại. Sau `row++`, entity bị kéo vào có thể bị **bỏ qua**. Nếu callback thêm phần tử, vòng lặp có thể bất ngờ xử lý những entity chưa có ở đầu phase.

Trong lab, `insert` và `remove` gọi `assertStructureWritable` và sẽ throw nếu đang `forEach`. Nhờ đó hành vi dễ đoán hơn.

### 14.2. Thay giá trị nhưng không đổi cấu trúc

`set` không đổi layout, vì thế được phép gọi trong callback theo design. Tuy nhiên, callback nhận **bản sao giá trị tại thời điểm gọi**; nếu nhiều phần mã cập nhật cùng một entity, bạn vẫn phải định nghĩa thứ tự đọc/ghi và race policy.

### 14.3. Vì sao dùng `try/finally`?

Nếu visitor throw, counter `activeIterators` vẫn được giảm để class không bị khóa mutation vĩnh viễn.

### 14.4. Callback không hỗ trợ await

`visitor` có kiểu trả `void`; trong TypeScript một hàm `async` có thể bị truyền vào vị trí callback trả void ở một số ngữ cảnh, nhưng `forEach` **không await kết quả**. Khi callback async thực thi sau `await`, vùng duyệt đã kết thúc và structural changes có thể xảy ra. Contract của API phải **cấm dùng async visitor** hoặc thiết kế API bất đồng bộ riêng có snapshot/lease và lifetime rõ.

Đây là một ví dụ về sự khác biệt giữa ràng buộc type và ràng buộc runtime; không coi kiểu `void` đơn thuần là cơ chế chặn Promise đáng tin cậy.

## 15. Tạo snapshot theo danh tính

```typescript
  snapshot(): StoreSnapshot {
    const records: EntityRecord[] = [];

    this.forEach((handle, value) => {
      records.push({
        handle: { ...handle },
        value: { ...value },
      });
    });

    // Thứ tự hiển thị được chuẩn hóa theo SLOT; kho dense
    // nội bộ vẫn được phép reorder bởi swap-and-pop.
    records.sort(
      (a, b) =>
        a.handle.slot - b.handle.slot ||
        a.handle.generation - b.handle.generation
    );

    return {
      epoch: this._epoch,
      records,
    };
  }
```

### 15.1. Snapshot mang ý nghĩa gì?

`snapshot()` là bản sao các giá trị number/boolean và handles ở một **mốc duyệt single-threaded**, dùng để so per-entity. Nó không phải một live view; `get(handle)` về sau có thể cho giá trị khác vì `set` đã chạy.

Vì `_epoch` chỉ theo structural changes, hai snapshots có cùng epoch vẫn có thể **khác data values**. Nếu cần optimistic version của dữ liệu, thêm data revision hoặc snapshot hash phù hợp.

### 15.2. Không serialize chỉ số hàng

Khi xuất ra DTO, database hoặc file, hãy lưu logical entity handle/ID theo contract cùng component data, không lưu `row=7` và hy vọng row ấy vẫn đúng sau lần reload hoặc compaction.

### 15.3. Sắp xếp khi xuất ra ngoài

`records.sort` tạo presentation order; nó **không** thay đổi vị trí của entity trong SoA. Điều này cho phép kernel tiếp tục dùng dense order tối ưu nhưng API/differential tests có một thứ tự hiển thị xác định.

## 16. Kiểm tra bất biến hai chiều

Đây là bước quan trọng nhất sau `remove`. Một chương trình có thể chạy qua nhiều thao tác mà không crash, nhưng nếu mapping sai thì mọi phép tính sau đều có thể bị nhiễm.

```typescript
  assertInvariants(): void {
    const cap = this.capacity;

    if (
      !Number.isSafeInteger(this._size) ||
      this._size < 0 ||
      this._size > cap ||
      cap > MAX_PARTICLES ||
      this.xs.length !== cap ||
      this.ys.length !== cap ||
      this.vxs.length !== cap ||
      this.vys.length !== cap ||
      this.activeBits.length !== cap
    ) {
      throw new Error("Capacity hoặc số hàng không hợp lệ");
    }

    const slotCount = this.generationOfSlot.length;

    if (
      this.rowOfSlot.length !== slotCount ||
      this.occupied.length !== slotCount ||
      slotCount > MAX_PARTICLES
    ) {
      throw new Error("Slot registry không đồng độ dài");
    }

    const seen = new Set<number>();

    // Kiểm dense → sparse.
    for (let row = 0; row < this._size; row++) {
      const slot = this.slotByRow[row];

      if (
        !Number.isSafeInteger(slot) ||
        slot >= slotCount ||
        seen.has(slot) ||
        this.occupied[slot] !== true ||
        this.rowOfSlot[slot] !== row
      ) {
        throw new Error(
          "Broken dense→sparse tại row " + row
        );
      }

      const validNumeric =
        Number.isFinite(this.xs[row]) &&
        Number.isFinite(this.ys[row]) &&
        Number.isFinite(this.vxs[row]) &&
        Number.isFinite(this.vys[row]);

      if (
        !validNumeric ||
        (this.activeBits[row] !== 0 &&
         this.activeBits[row] !== 1)
      ) {
        throw new Error(
          "Giá trị cột sai tại row " + row
        );
      }

      seen.add(slot);
    }

    const freeSet = new Set(this.freeSlots);

    if (freeSet.size !== this.freeSlots.length) {
      throw new Error("Duplicate free slot");
    }

    // Kiểm sparse → dense và generation.
    for (let slot = 0; slot < slotCount; slot++) {
      const generation = this.generationOfSlot[slot];
      const row = this.rowOfSlot[slot];

      if (
        !Number.isSafeInteger(generation) ||
        generation < 1
      ) {
        throw new Error(
          "Generation không hợp lệ tại slot " + slot
        );
      }

      if (this.occupied[slot]) {
        if (
          !Number.isSafeInteger(row) ||
          row < 0 ||
          row >= this._size ||
          this.slotByRow[row] !== slot ||
          !seen.has(slot) ||
          freeSet.has(slot)
        ) {
          throw new Error(
            "Broken sparse→dense tại slot " + slot
          );
        }
      } else if (
        row !== NO_ROW ||
        !freeSet.has(slot)
      ) {
        throw new Error(
          "Slot chết không có trong free list"
        );
      }
    }

    for (const slot of this.freeSlots) {
      if (
        !Number.isSafeInteger(slot) ||
        slot < 0 ||
        slot >= slotCount ||
        this.occupied[slot] !== false
      ) {
        throw new Error("Free list không hợp lệ");
      }
    }

    if (seen.size !== this._size) {
      throw new Error("Số live slots khác size");
    }
  }
```

### 16.1. Độ phức tạp

Checker duyệt O(N) hàng active và O(S) slots đã từng cấp, với một `Set` giúp phát hiện duplicates. Nó phù hợp cho test/debug/fuzz sau structural changes; **không tự đưa vào mỗi kernel inner-loop production** mà không đo chi phí.

### 16.2. Vì sao cần kiểm cả free list?

Một slot bị destroy phải xuất hiện trong free list đúng một lần; nếu có duplicate free slot, hai lần insert có thể tái sử dụng cùng slot cho hai entity sống. Nếu một slot chết không có trong free list, registry rò slot và cuối cùng có thể cạn namespace dù dense region nhỏ.

### 16.3. Giới hạn của checker

Nó chưa kiểm:

- Kiểu dữ liệu references/ownership vì kho chỉ chứa primitive values.
- Memory peak hay allocations do typed array growth.
- Concurrency race hoặc snapshot consistency giữa workers.
- Failpoint khi out-of-memory xảy ra giữa các JavaScript array operations.
- Trạng thái dữ liệu nghiệp vụ ngoài Position/Velocity/Active.
- Khả năng code ngoài dùng reflection/casts để sửa internals.
- Bảo mật khi người ngoài tự tạo handle với slot/generation đoán được.

Đây là phần mở rộng hợp lý cho một engine sản xuất, không phải lí do bỏ invariant checker.

## 17. Đóng lớp và cách ghép mã

Sau `assertInvariants`, đóng class:

```typescript
} // Kết thúc class DenseParticleStore.
```

Một file `dense-store.ts` hoàn chỉnh được ghép theo thứ tự:

```text
1. Các types và constants tại mục 6.
2. Dòng "export class DenseParticleStore {" ở mục 7.
3. Constructor, accessors, validate, guard (mục 7).
4. ensureCapacity (mục 8).
5. resolve/isAlive (mục 9).
6. insert (mục 10).
7. valueAtRow/get/set (mục 11).
8. remove (mục 12).
9. snapshotLocation/readFromLocation (mục 13).
10. forEach (mục 14).
11. snapshot (mục 15).
12. assertInvariants (mục 16).
13. Dấu } kết thúc class (mục 17).
```

**Không chép từng đoạn dưới dạng nhiều class cùng tên.** Các ví dụ ở mục 5 chỉ là minh họa lỗi mảng thường, không thuộc file class chính.

### 17.1. Tự kiểm tra trước khi viết tests

Nếu class biên dịch được, thử đường cơ bản:

```typescript
const store = new DenseParticleStore(2);

const e = store.insert({
  x: 10, y: 20,
  vx: 1, vy: -1,
  active: true,
});

store.assertInvariants();

console.log(store.get(e));
// {x:10,y:20,vx:1,vy:-1,active:true}

store.set(e, {
  x: 11, y: 19,
  vx: 1, vy: -1,
  active: true,
});

console.log(store.get(e).x); // 11

store.remove(e);
store.assertInvariants();

console.log(store.isAlive(e)); // false
```

### 17.2. Tiêu chí ở checkpoint

Đạt checkpoint này khi:

- Mã TypeScript không có lỗi kiểu theo cấu hình đã chọn.
- `insert/get/set/remove` có output theo contract.
- `assertInvariants` không ném lỗi ở thao tác hợp lệ.
- `get` sau `remove` ném lỗi handle cũ.
- `size` giảm, capacity có thể giữ nguyên — không kỳ vọng RSS giảm lập tức sau xóa.

**Không chuyển sang tối ưu hóa SIMD hoặc chunk storage trước khi checkpoint tính đúng đắn của store đạt.**

## 18. Chuẩn bị bộ kiểm thử và hàm tạo dữ liệu

Trong file test, import `DenseParticleStore` và các types. Với `tsx` trong dự án TypeScript thông thường, có thể dùng cách viết sau, điều chỉnh phần mở rộng file theo `tsconfig`/module system bạn đã chọn.

```typescript
import { strict as assert } from "node:assert";
import {
  DenseParticleStore,
  type EntityHandle,
  type Particle,
} from "./dense-store";

function particle(
  x: number,
  active = true
): Particle {
  return {
    x,
    y: x + 0.5,
    vx: x / 10,
    vy: -x / 10,
    active,
  };
}

function handleKey(h: EntityHandle): string {
  return h.slot + ":" + h.generation;
}
```

### 18.1. Chạy một file test

Ví dụ câu lệnh để **người học tự chạy**:

```text
npx tsx dense-store.test.ts
```

Các assertions ném lỗi nếu hành vi không đáp ứng hợp đồng. Khi triển khai thành CI, có thể dùng Node test runner, Vitest hoặc framework phù hợp; không cần dùng riêng một thư viện test để hiểu thuật toán.

### 18.2. Không đặt phép đo hiệu năng vào unit test correctness

Unit tests có thể chạy trong môi trường CI chậm hoặc nhiều tải. Nếu assert thời gian cố định như “insert dưới 1 microsecond” sẽ dễ *flaky*. Kiểm thử correctness kiểm bất biến, còn benchmark thống kê được chạy riêng và ghi runtime/hardware/workload.

## 19. Golden test: thêm, đọc, cập nhật và xóa

```typescript
function testBasicOperations(): void {
  const store = new DenseParticleStore(2);

  assert.equal(store.size, 0);
  assert.equal(store.capacity, 2);

  const a = store.insert(particle(10));
  const b = store.insert(particle(20, false));

  assert.equal(store.size, 2);
  store.assertInvariants();

  assert.deepEqual(store.get(a), particle(10));
  assert.deepEqual(store.get(b), particle(20, false));

  store.set(a, particle(11));
  assert.deepEqual(store.get(a), particle(11));

  // set không làm layout thay đổi.
  const before = store.structureEpoch;
  store.set(b, particle(21, true));
  assert.equal(store.structureEpoch, before);

  store.remove(b);
  store.assertInvariants();

  assert.equal(store.size, 1);
  assert.equal(store.isAlive(b), false);

  assert.throws(
    () => store.get(b),
    /Invalid hoặc stale EntityHandle/
  );

  assert.deepEqual(store.get(a), particle(11));

  store.remove(a);
  store.assertInvariants();

  assert.equal(store.size, 0);
  assert.deepEqual(store.snapshot().records, []);
}

testBasicOperations();
```

### 19.1. Vì sao kiểm thứ tự thực hiện?

Test không chỉ hỏi “delete có giảm size không?”, mà còn hỏi “entity sống khác có giữ giá trị không?”. Nếu dữ liệu bị lẫn sau compaction, thứ tự các thao tác sẽ giúp xác định lúc invariant bị phá.

### 19.2. Thử lỗi input và trạng thái không thay đổi

```typescript
function testInvalidInsert(): void {
  const store = new DenseParticleStore(1);

  const before = store.snapshot();

  assert.throws(
    () => store.insert({
      ...particle(5),
      x: Number.NaN,
    }),
    /Particle không hợp lệ/
  );

  assert.throws(
    () => store.insert({
      ...particle(6),
      vx: Number.POSITIVE_INFINITY,
    }),
    /Particle không hợp lệ/
  );

  assert.deepEqual(store.snapshot(), before);
  store.assertInvariants();
}

testInvalidInsert();
```

`validateParticle` kiểm giá trị trước khi sửa kho; vì vậy lỗi validation không được tạo slot hoặc row.

### 19.3. Empty store không phải ngoại lệ lạ

`snapshot` trên kho rỗng phải trả danh sách rỗng; `remove` với handle không hợp lệ phải throw; không được đọc `slotByRow[-1]` hoặc xem giá trị 0 của typed array như một entity sống.

## 20. Test quan trọng nhất: hàng còn hợp lệ nhưng đã thuộc entity khác

Để phát hiện lỗi *wrong-but-valid*, ta cần xóa một row **không phải cuối** và xác nhận identity ở row ấy đổi.

```typescript
function testWrongButValidRow(): void {
  const store = new DenseParticleStore(4);

  const a = store.insert(particle(10));
  const b = store.insert(particle(20));
  const c = store.insert(particle(30));
  const d = store.insert(particle(40));

  const oldB = store.snapshotLocation(b);
  const oldD = store.snapshotLocation(d);

  assert.equal(oldB.row, 1);
  assert.equal(oldD.row, 3);

  store.remove(b);

  // B đã chết; D vẫn sống nhưng chuyển row 3 → row 1.
  assert.equal(store.isAlive(b), false);
  assert.equal(store.isAlive(d), true);

  assert.equal(store.snapshotLocation(d).row, 1);
  assert.deepEqual(store.get(d), particle(40));

  // Cached row 1 vẫn là một số nằm trong [0, size),
  // nhưng không còn là location hợp lệ của B.
  assert.ok(oldB.row < store.size);
  assert.throws(
    () => store.readFromLocation(oldB),
    /Cached location đã hết hiệu lực/
  );

  assert.throws(
    () => store.readFromLocation(oldD),
    /Cached location đã hết hiệu lực/
  );

  assert.deepEqual(store.get(a), particle(10));
  assert.deepEqual(store.get(c), particle(30));
  store.assertInvariants();
}

testWrongButValidRow();
```

### 20.1. Ý nghĩa của test

Một bounds check như `row >= 0 && row < size` **không thể bắt** sự nhầm identity ở đây vì `oldB.row=1` vẫn trong range. Cần đối chiếu với **stable handle** hoặc versioned location để phân biệt entity nào đang sống ở row.

### 20.2. Trường hợp quên sửa mapping của D

Nếu trong `remove` ta bỏ:

```typescript
// Sai: thiếu bước này sau khi copy last row.
this.rowOfSlot[movedSlot] = row;
```

thì `get(d)` sẽ cố resolve row 3 trong kho size 3 và throw invariant error. Test trực tiếp trên D phát hiện lỗi sớm hơn việc chờ một system khác ngẫu nhiên truy cập D.

### 20.3. Thử thêm xóa row cuối

```typescript
function testRemoveLastRow(): void {
  const store = new DenseParticleStore();

  const e1 = store.insert(particle(1));
  const e2 = store.insert(particle(2));

  store.remove(e2);
  store.assertInvariants();

  assert.equal(store.size, 1);
  assert.deepEqual(store.get(e1), particle(1));
  assert.equal(store.isAlive(e2), false);
}

testRemoveLastRow();
```

Trường hợp này không có displaced entity. Nó cần được kiểm riêng, nhưng **không thay thế** test xóa ở giữa.

## 21. Tái sử dụng slot và vấn đề ABA

Một handle chỉ chứa `slot` sẽ sai khi một entity bị xóa rồi slot của nó được dùng cho entity khác.

```typescript
function testGenerationReuse(): void {
  const store = new DenseParticleStore(1);

  const old = store.insert(particle(100));
  const oldSlot = old.slot;
  const oldGeneration = old.generation;

  store.remove(old);

  assert.equal(store.isAlive(old), false);

  const current = store.insert(particle(999));
  store.assertInvariants();

  assert.equal(current.slot, oldSlot);
  assert.equal(current.generation, oldGeneration + 1);

  // Slot giống nhau không làm handle đời cũ hợp lệ.
  assert.equal(store.isAlive(old), false);

  assert.throws(
    () => store.get(old),
    /Invalid hoặc stale/
  );

  assert.deepEqual(store.get(current), particle(999));
}

testGenerationReuse();
```

### 21.1. Generation tăng ở destroy, không ở compaction

Nếu entity A chỉ bị dồn từ row 5 sang row 1, handle của A phải giữ nguyên. Generation chỉ đổi khi **lifetime entity trong slot kết thúc**, không phải mỗi lần đổi vị trí.

### 21.2. Không bao giờ lặng lẽ wrap generation

Một thiết kế dùng `Uint8Array` generation và tăng modulo 256 sẽ gặp lại generation cũ sau đủ số vòng. Hệ thực có thể dùng generation rộng hơn, quarantine slot hoặc cấp mới khi sắp overflow. Lab dùng safe integer và từ chối destroy nếu generation đã ở giới hạn lớn nhất có thể tăng.

### 21.3. Tái tạo entity sau khi xóa hàng cuối

Bổ sung scenario xóa một entity là duy nhất, sau đó insert lại: `size` đi 1→0→1 và slot có thể được tái sử dụng, nhưng handle cũ vẫn bị từ chối. Không lấy `size===1` làm bằng chứng entity cũ còn sống.

## 22. Kiểm thử tăng capacity và cached location qua growth

Vì typed arrays có backing buffer được cấp lại khi tăng capacity, phải kiểm dữ liệu **không đổi** và chỉ những references được phép mới tồn tại qua tăng trưởng.

```typescript
function testCapacityGrowth(): void {
  const store = new DenseParticleStore(1);

  const a = store.insert(particle(1));
  const oldA = store.snapshotLocation(a);

  const capBefore = store.capacity;

  const b = store.insert(particle(2));
  const c = store.insert(particle(3));
  const d = store.insert(particle(4));

  assert.ok(store.capacity > capBefore);
  assert.ok(store.capacity >= store.size);

  store.assertInvariants();

  assert.deepEqual(store.get(a), particle(1));
  assert.deepEqual(store.get(b), particle(2));
  assert.deepEqual(store.get(c), particle(3));
  assert.deepEqual(store.get(d), particle(4));

  // Chỉ số row của A vẫn có thể là 0, nhưng epoch khác:
  // chính sách lab invalidates mọi cached location.
  assert.equal(store.snapshotLocation(a).row, oldA.row);

  assert.throws(
    () => store.readFromLocation(oldA),
    /Cached location đã hết hiệu lực/
  );
}

testCapacityGrowth();
```

### 22.1. “Row không đổi” không đảm bảo backing buffer không đổi

Trong `ensureCapacity`, cột `xs` được cấp vùng nhớ mới. Một raw view/pointer từ trước (nếu đã expose) có thể vẫn trỏ vào vùng cũ và không còn authoritative. Class cố ý chỉ trả **value copy** và guarded location để tránh vấn đề.

### 22.2. Có thật cần invalid tất cả cached locations khi insert cuối?

Ở mức row mapping, A vẫn ở row 0. Nhưng lab dùng **một epoch toàn cục**, nên insert cũng invalid cached locations. Chính sách bảo thủ làm code dễ kiểm thử. Tối ưu epoch chi tiết hơn chỉ nên làm sau khi đo chi phí resolve và xác định chặt chẽ những thao tác nào có thể di chuyển/replace storage.

### 22.3. Thử capacity bằng 0

`new DenseParticleStore(0)` phải tạo kho rỗng hợp lệ. `insert` đầu tiên gọi `ensureCapacity(1)`, cấp ít nhất một hàng. Đây là một boundary case dễ bỏ quên nếu code chỉ dùng `capacity * 2` mà không có `Math.max(1, ...)`.

## 23. Duyệt và chặn structural modification

```typescript
function testIterationGuard(): void {
  const store = new DenseParticleStore(2);

  const a = store.insert(particle(1));
  const b = store.insert(particle(2));

  const visited: number[] = [];

  store.forEach((handle, value) => {
    visited.push(value.x);

    assert.equal(store.isAlive(handle), true);

    if (value.x === 1) {
      assert.throws(
        () => store.remove(a),
        /Không được đổi layout khi đang forEach/
      );
    }
  });

  assert.deepEqual(visited, [1, 2]);

  store.assertInvariants();
  assert.equal(store.size, 2);

  // Sau finally, guard phải được thả.
  store.remove(b);
  store.assertInvariants();
}

testIterationGuard();
```

### 23.1. Nếu visitor throw?

Thêm test:

```typescript
function testIteratorFinally(): void {
  const store = new DenseParticleStore();
  const h = store.insert(particle(3));

  assert.throws(
    () => store.forEach(() => {
      throw new Error("Visitor failed");
    }),
    /Visitor failed/
  );

  // Vẫn được phép remove vì activeIterators đã giảm
  // trong finally.
  store.remove(h);
  store.assertInvariants();
}

testIteratorFinally();
```

### 23.2. Deferred commands: bài mở rộng

Một system cần thay structure khi quét nên **thu commands trước, apply sau**:

```typescript
function removeInactive(
  store: DenseParticleStore
): void {
  const commands: EntityHandle[] = [];

  store.forEach((handle, value) => {
    if (!value.active) commands.push(handle);
  });

  // Phase structural: không còn visitor nào giữ row.
  for (const handle of commands) {
    if (store.isAlive(handle)) store.remove(handle);
  }

  store.assertInvariants();
}
```

Giữ handles thay vì row numbers trong commands. Khi một lần `remove` kéo row cuối vào vị trí khác, handle của entity chưa xóa vẫn resolve được. Nếu có nhiều command xóa trùng handle, guard `isAlive` ở đây giúp skip, nhưng production phải định nghĩa rõ semantics: *duplicate command* có được bỏ qua hay là lỗi cần ghi nhận.

### 23.3. Không dùng async callback cho borrowed rows

Một callback `async` có thể tiếp tục chạy **sau khi** `forEach` đã kết thúc vì method không await. Vậy một lệnh `await` có thể làm vị trí đọc được trước đó bị invalid. Lab yêu cầu visitor đồng bộ. Muốn cho phép async, cần snapshot hoặc lease pin bảo vệ lifetime đến khi tất cả Promises hoàn tất.

## 24. Chạy chuỗi thao tác ngẫu nhiên với seed

Một vài golden cases chưa đủ. Một lỗi compaction có thể chỉ xuất hiện sau 300 lần insert/remove/update xen kẽ. Ta sẽ so kho với **reference model dựa trên Map**, không dùng dense rows.

### 24.1. PRNG xác định cho test

```typescript
class XorShift32 {
  private state: number;

  constructor(seed: number) {
    if (
      !Number.isSafeInteger(seed) ||
      seed < 0 ||
      seed > 0xffff_ffff
    ) {
      throw new RangeError("seed phải là uint32");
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

  int(n: number): number {
    if (!Number.isSafeInteger(n) || n < 1) {
      throw new RangeError("n không hợp lệ");
    }
    return Math.floor(this.next() * n);
  }
}

function randomParticle(rng: XorShift32): Particle {
  const x = rng.int(2001) - 1000;
  const y = rng.int(2001) - 1000;

  return {
    x,
    y,
    vx: rng.int(201) / 100 - 1,
    vy: rng.int(201) / 100 - 1,
    active: rng.int(2) === 0,
  };
}
```

Đây là một PRNG dùng để tái hiện test, **không dùng cho token bảo mật**. Cách map một giá trị 32-bit sang chỉ số bằng `Math.floor(next()*n)` có sai lệch phân bố rất nhỏ với một số n; không thích hợp cho những test thống kê đòi uniform hoàn hảo. Mục tiêu ở đây là tập input có seed tái lập và đa dạng.

### 24.2. Reference model độc lập với layout

```typescript
type ModelEntry = Readonly<{
  handle: EntityHandle;
  value: Particle;
}>;

function compareWithModel(
  store: DenseParticleStore,
  model: ReadonlyMap<string, ModelEntry>
): void {
  store.assertInvariants();

  const actual = store.snapshot().records
    .map(r => ({
      key: handleKey(r.handle),
      value: r.value,
    }))
    .sort((a, b) => a.key.localeCompare(b.key));

  const expected = Array.from(
    model.values(),
    entry => ({
      key: handleKey(entry.handle),
      value: entry.value,
    })
  ).sort((a, b) => a.key.localeCompare(b.key));

  assert.deepEqual(actual, expected);
  assert.equal(store.size, model.size);
}
```

Reference model lưu theo `slot:generation`, không lưu dense row. Nó độc lập với thuật toán swap-and-pop và giúp phát hiện mapping corruption.

**Không dùng `JSON.stringify(store.internalArrays)` để so**: thứ tự dense rows được phép khác thứ tự tạo entity. Phải so **giá trị theo stable identity**.

### 24.3. Sinh chuỗi commands hợp lệ

```typescript
function fuzzStore(
  seed: number,
  steps = 3000
): void {
  const rng = new XorShift32(seed);
  const store = new DenseParticleStore(0);
  const model = new Map<string, ModelEntry>();
  const staleHandles: EntityHandle[] = [];

  for (let step = 0; step < steps; step++) {
    const chooseInsert =
      model.size === 0 ||
      (model.size < 200 && rng.int(100) < 40);

    if (chooseInsert) {
      const value = randomParticle(rng);
      const handle = store.insert(value);

      assert.equal(model.has(handleKey(handle)), false);
      model.set(handleKey(handle), {
        handle,
        value,
      });
    } else {
      const keys = Array.from(model.keys());
      const key = keys[rng.int(keys.length)];
      const entry = model.get(key);

      if (entry === undefined) {
        throw new Error("Model bất nhất");
      }

      const mode = rng.int(3);

      if (mode === 0) {
        const value = randomParticle(rng);
        store.set(entry.handle, value);

        model.set(key, {
          handle: entry.handle,
          value,
        });
      } else if (mode === 1) {
        assert.deepEqual(
          store.get(entry.handle),
          entry.value
        );
      } else {
        store.remove(entry.handle);
        model.delete(key);
        staleHandles.push(entry.handle);

        assert.equal(store.isAlive(entry.handle), false);
        assert.throws(
          () => store.get(entry.handle),
          /Invalid hoặc stale/
        );
      }
    }

    compareWithModel(store, model);

    // Kiểm một số handle đã chết sau các lần reuse.
    if (staleHandles.length > 0) {
      const old = staleHandles[
        rng.int(staleHandles.length)
      ];
      assert.equal(store.isAlive(old), false);
    }
  }
}

for (const seed of [1, 2, 3, 42, 2026, 98765]) {
  fuzzStore(seed, 3000);
}
```

Bộ test này chạy trên kho single-threaded, giữ tối đa khoảng 200 entities sống trong mô hình và kiểm invariants **sau mỗi bước**. Nó không thử concurrency, allocation failures hoặc toàn bộ miền số thực. Không có bảo đảm rằng sáu seed bắt mọi lỗi, nhưng nó mở rộng coverage hơn những fixture thủ công.

### 24.4. Seed thôi chưa đủ để tái lập lâu dài

Cần giữ generator algorithm/version, TypeScript/runtime version khi phù hợp, test parameters và sequence rút gọn sau khi phát hiện lỗi. Nếu đổi PRNG hoặc cách chọn commands, seed 42 có thể sinh chuỗi khác.

## 25. Thu nhỏ lỗi và đặt checkpoints theo pha

Nếu một fuzz test báo fail ở bước 1742, hãy ghi lại:

```text
seed: 42
step: 1742
operation: REMOVE slot=17 generation=4
sizeBefore: 82
sizeAfter: 81
structureEpochBefore: 1742
structureEpochAfter: 1743
firstInvariantError: rowOfSlot[31] != expectedRow
```

Những con số chỉ **minh họa cấu trúc báo cáo**, không phải kết quả test đã chạy.

### 25.1. Shrinking chuỗi thao tác

- Bỏ những lệnh không liên quan nhưng vẫn giữ preconditions.
- Giảm số entities và số lần reuse slot.
- Giảm giá trị Position/Velocity nhưng giữ bug xuất hiện.
- Bảo toàn tính duy nhất của handle/lifetime; không biến test thành chuỗi thao tác invalid không liên quan.
- Giữ case tối thiểu trong regression suite.

Ví dụ lỗi có thể được rút về:

```text
insert A
insert B
insert C
remove B
get C
```

Chỉ một chuỗi năm lệnh đã có thể bắt lỗi quên cập nhật vị trí C.

### 25.2. Checkpoint sau từng cấu trúc

Trong debug/test builds, nên gọi `assertInvariants` sau `insert/remove`. Nếu chờ đến cuối một simulation 100.000 frames mới kiểm, một bug mapping sớm có thể bị vô số phép ghi tiếp theo che hoặc làm lỗi lan rộng.

### 25.3. Cần test cả failure path

Ví dụ `set` với value NaN phải throw mà không thay dữ liệu. `remove` với stale handle phải throw mà không phá free list. `insert` khi `forEach` đang chạy phải throw trước khi thay capacity/free slot.

### 25.4. Không lấy “không crash” làm oracle

Một lỗi mapping có thể đọc nhầm particle với mọi trường numeric vẫn finite. Chỉ so với reference model theo stable handle mới chứng minh tính đúng đắn của identity.

## 26. Quét SoA theo hàng và xử lý theo lô

Đến đây kho đã đúng về định danh; ta mới xét cách xử lý có lợi từ dense storage.

### 26.1. Kernel chỉ đọc các cột cần thiết

Thêm **một phương thức tùy chọn** vào bên trong class `DenseParticleStore`, trước dấu đóng `}` ở mục 17:

```typescript
  sumActiveSpeedSquared(): number {
    let sum = 0;

    for (let row = 0; row < this._size; row++) {
      if (this.activeBits[row] !== 0) {
        const vx = this.vxs[row];
        const vy = this.vys[row];
        sum += vx * vx + vy * vy;
      }
    }

    return sum;
  }
```

Kernel này:

- Chỉ đọc `activeBits`, `vxs`, `vys`.
- Không tạo object snapshot cho từng entity.
- Không tra `rowOfSlot` hoặc generation trong mỗi lượt scan.
- Không đổi layout.
- Có thể hưởng lợi từ các cột liên tiếp và cache locality tùy runtime/CPU/JIT.

**Không suy ra tự động SIMD vectorization** chỉ vì dùng typed arrays. Compiler/JIT/hardware và biểu thức quyết định có vectorize hay không.

### 26.2. Kernel theo lô

Một hệ có thể xử lý các hàng theo blocks:

```text
size = 1005
batchSize = 256

batch 0: rows   0..255
batch 1: rows 256..511
batch 2: rows 512..767
batch 3: rows 768..1004   (tail 237 rows)
```

Bất biến: mọi row trong `[0,size)` được xử lý đúng một lần, không đọc rows chưa dùng ở `[size,capacity)`.

### 26.3. Index là tối ưu bên trong scope, handle là contract bên ngoài

Trong hot loop, đọc `vxs[row]` là hợp lý vì layout được pin bởi phase. Nhưng một hệ thống UI, job queue hoặc component khác **không nên lưu row ấy để dùng vào frame sau**; chúng phải giữ handle và resolve lại.

Đây là điểm cân bằng giữa hiệu năng và an toàn của một thiết kế data-oriented.

### 26.4. Sai số số thực

Tổng `vx²+vy²` dùng `number`, có rounding theo IEEE 754. Với nhiều rows hoặc reduction song song theo chunks, thứ tự cộng có thể đổi nên kết quả không bit-for-bit giống phiên bản reference. Test nên so exact khi thứ tự phép tính giống và giá trị dễ biểu diễn; khi đổi reduction order, chọn tolerance theo domain, không áp tolerance cho stable ID hay số tiền nguyên.

## 27. So sánh với một representation object-based

Để hiểu tradeoff, xây một baseline mảng object cùng những giá trị logic.

```typescript
function activeSpeedSquaredOfObjects(
  values: readonly Particle[]
): number {
  let sum = 0;

  for (const p of values) {
    if (p.active) {
      sum += p.vx * p.vx + p.vy * p.vy;
    }
  }

  return sum;
}

const exampleValues: Particle[] = [
  particle(1, true),
  particle(2, false),
  particle(3, true),
];

const exampleStore = new DenseParticleStore();

for (const value of exampleValues) {
  exampleStore.insert(value);
}

const objectResult =
  activeSpeedSquaredOfObjects(exampleValues);

const columnarResult =
  exampleStore.sumActiveSpeedSquared();

assert.equal(columnarResult, objectResult);
```

Phần này yêu cầu bạn đã thêm `sumActiveSpeedSquared` vào class theo mục 26. Không được giữ `sumActiveSpeedSquared` là một function bên ngoài rồi truy cập các thuộc tính `private` bằng cast để “lách” contract trong bài làm chuẩn.

### 27.1. Hai phép đo khác nhau

**Kernel-only:** input SoA và object array đã được chuẩn bị; chỉ đo lần quét.

**End-to-end:** có chi phí tạo dữ liệu, validate, pack vào SoA, chạy \(F\) lượt, xuất kết quả/serialize.

Nếu workload chỉ quét một lần, chi phí pack có thể xóa lợi ích kernel. Nếu dữ liệu được giữ và quét nhiều frame, chi phí pack được phân bổ theo thời gian.

### 27.2. Đừng trộn random access với full scan

Nếu production chủ yếu truy cập entity theo handle phân bố hot/cold, phải benchmark `get(handle)` trên access stream đại diện, không chỉ benchmark full scan. Cùng N entities nhưng locality và indirection khác nhau có thể cho kết luận khác.

### 27.3. Memory footprint

Báo:

- Live particle count.
- Capacity và unused rows.
- Bytes các SoA backing arrays.
- Registry arrays và free list.
- Số object wrapper ở baseline.
- GC allocation rate và pauses.
- Peak RSS/heap/external theo runtime.

Không chỉ lấy mỗi `capacity * 37` và gọi đó là toàn bộ process memory.

## 28. Một harness benchmark tối giản

Không có con số tốc độ nào được khẳng định trong bài vì cần chạy trên máy và runtime thực. Người học có thể dùng `performance.now()` trong Node.js để thu số liệu thô.

```typescript
import { performance } from "node:perf_hooks";

function bench(
  label: string,
  task: () => number,
  warmups = 5,
  trials = 15
): void {
  if (warmups < 0 || trials < 3) {
    throw new Error("Số lượt đo không hợp lệ");
  }

  for (let i = 0; i < warmups; i++) task();

  const measured: number[] = [];
  let result = 0;

  for (let i = 0; i < trials; i++) {
    const begin = performance.now();
    result = task();
    const end = performance.now();

    measured.push(end - begin);
  }

  measured.sort((a, b) => a - b);

  console.log({
    label,
    medianMs:
      measured[Math.floor(measured.length / 2)],
    minMs: measured[0],
    maxMs: measured[measured.length - 1],
    result,
  });
}
```

Ví dụ chuẩn bị input có cùng `Particle` values:

```typescript
const values: Particle[] = [];

for (let i = 0; i < 100_000; i++) {
  values.push(particle(i % 1000, i % 5 !== 0));
}

const dense = new DenseParticleStore();

for (const value of values) dense.insert(value);

dense.assertInvariants();

assert.equal(
  dense.sumActiveSpeedSquared(),
  activeSpeedSquaredOfObjects(values)
);

bench("object array full scan", () =>
  activeSpeedSquaredOfObjects(values)
);

bench("SoA full scan", () =>
  dense.sumActiveSpeedSquared()
);
```

### 28.1. Hạn chế của harness

Đây là **ví dụ thực nghiệm tối giản**, không đủ để tuyên bố một layout luôn nhanh hơn. Cần:

- Chạy nhiều process/forks độc lập và kiểm tra độ biến thiên.
- Đảo thứ tự A/B để giảm cache/order bias.
- Không đo generator/packing trong kernel-only timer.
- Ghi CPU, Node/V8, OS, GC, warm-up, thermal/frequency state.
- Dùng cùng input/mức công việc và kiểm output trước.
- Có kiểm soát compiler optimization/dead-code elimination ở mức runtime áp dụng.
- Nếu kernel quá ngắn, lặp nhiều lần trong một trial và quy đổi theo số operations.
- Benchmark cả khi dữ liệu vừa cache-fit, vừa vượt cache và khi có concurrent workloads.

### 28.2. So sánh giá trị tuyệt đối và tương đối

Giả sử một benchmark **được giả định** cho object scan 6 ms, SoA scan 4 ms sau warm-up. Điều đó chỉ nói về kernel dưới điều kiện đã đo. Nếu packing mất 25 ms và chỉ có 5 scans, total time:

\[
T_{\text{objects}}=5\times6=30\text{ ms},
\]

\[
T_{\text{SoA}}=25+5\times4=45\text{ ms}.
\]

SoA chậm hơn end-to-end trong mô hình này. Nếu \(F>12.5\) scans, SoA mới có khả năng hoàn vốn, **với đúng các con số giả định đó**. Trong hệ thật còn parsing, serialization, cache misses, memory pressure và lỗi dữ liệu.

### 28.3. Benchmark theo workload có churn

Một engine ECS có thể liên tục spawn/despawn; capacity growth, free-list, compaction và update mapping cũng tốn tài nguyên. Nếu chỉ benchmark 10 triệu full scans mà không benchmark structural mutations, ta mới đo một phần chi phí của kho.

## 29. Tương quan giữa số entity và số lần truy cập

Một dataset có N=100.000 entities không nói gì về cách người dùng truy cập. Có thể 80% reads hướng vào 1% entities nóng, hoặc mọi entity được đọc gần như đều.

Một benchmark `get(handle)` nên có:

- **Uniform random:** các live handles được chọn gần đồng đều.
- **Hot/cold:** tỷ lệ requests cho một tập handles nhỏ nhiều hơn.
- **Sequential:** quét theo dense rows hoặc stable IDs có mapping rõ.
- **Mixed:** xen kẽ scan, point lookups và structural changes.
- **Temporal locality:** lặp lại handles mới đọc gần đây.
- **Read/write ratio:** số lượt `set`, `get` và `remove` thực tế.
- **Working set:** kích thước nhiều cấp, phù hợp cache/memory budgets.

Không để profile dữ liệu thử quyết định trước “SoA nhất định thắng”. Workload đo phải giúp ta biết **khi nào lợi ích locality bù được chi phí indirection và compaction**.

## 30. Mở rộng kho dày đặc thành ECS archetype storage

Lớp `DenseParticleStore` hiện có đúng một archetype với tất cả columns. Một ECS có thể có nhiều archetypes:

```text
Position only:
  entitySlots[] | x[] | y[]

Position + Velocity:
  entitySlots[] | x[] | y[] | vx[] | vy[]

Position + Velocity + Health:
  entitySlots[] | x[] | y[] | vx[] | vy[] | hp[]
```

### 30.1. Stable handle và location nhiều thành phần

Registry cần:

```typescript
type ArchetypeLocation = Readonly<{
  archetypeId: number;
  chunkIndex: number;
  row: number;
}>;

type EntityRegistryEntry = Readonly<{
  generation: number;
  alive: boolean;
  location: ArchetypeLocation | null;
}>;
```

Handle vẫn là `{slot,generation}`. Khi thêm Velocity cho entity, nó **đổi archetype/chunk/row** nhưng không đổi generation.

### 30.2. Di chuyển một entity ảnh hưởng entity khác

```text
Before:
A (Position): [E1, E2, E3]
B (Position + Velocity): [E4]

Add Velocity(E2)

After:
A: [E1, E3]
B: [E4, E2]
```

Cần cập nhật:
- `location(E2)` sang B/row1.
- `location(E3)` sang A/row1 do swap-and-pop ở nguồn.
- Component Position của E2 được copy đúng.
- Component Velocity mới của E2 được khởi tạo đúng.
- Các query/signature indices được cập nhật ở barrier.

Chỉ gọi `remove` của kho nguồn và `insert` của kho đích như hai thao tác tạo/hủy **entity handle riêng** sẽ làm mất stable identity; cần coordinator world registry quản lý danh tính duy nhất và cho stores quản lý component rows.

### 30.3. Chọn boundary và exception safety

Nếu cấp phát destination fail sau khi source đã xóa, ta mất entity. Nếu destination được tạo nhưng registry chưa commit, entity có thể xuất hiện hai nơi tạm thời. Một ECS production cần quy trình prepare→copy/move→commit→cleanup với memory ownership và concurrency barrier rõ. Ví dụ ở lab chưa giải quyết atomic archetype migration.

## 31. Serialization và khôi phục định danh

Khi lưu một kho theo cột, có thể serialize:

```json
{
  "schemaVersion": 1,
  "entities": [
    {
      "slot": 0,
      "generation": 1,
      "x": 10,
      "y": 20,
      "vx": 1,
      "vy": -1,
      "active": true
    }
  ]
}
```

Đây là **định dạng minh họa**, không phải protocol được chuẩn hóa.

### 31.1. Không lấy raw row làm persistent identity

Không serialize `{row:3}` để rồi tái sử dụng sau khi load/sort/compact. Persist **business ID hoặc entity ID theo hợp đồng**, component values và version. Khi khôi phục, rebuild mapping theo layout mới.

### 31.2. Slot và generation có được giữ qua reload?

Có hai chiến lược:

- **World-local handles:** handles chỉ hợp lệ trong một process/world lifetime. Khi reload tạo world mới, mọi handle cũ đều invalid; data cần stable external IDs để map lại.
- **Persisted handles:** giữ slot/generation qua snapshot và rebuild cả free list/registry sao cho references từ bên ngoài không đổi nghĩa. Cần thiết kế schema, ID namespace, overflow policy, transaction/version và recovery thật chặt.

Không tự coi `{slot,generation}` trong demo là ID bền vững xuyên server restarts. Trong hệ phân tán, có thể cần `worldId/tenantId/entityId` hoặc UUID/business key và mapping tới local handle.

### 31.3. Tính đúng đắn của snapshot

Snapshot chứa các value copies theo một mốc single-threaded. Nếu data được cập nhật đồng thời hoặc có writer bên ngoài, cần lock/copy-on-write/versioned publication để không serialise một nửa trạng thái mới, nửa trạng thái cũ.

### 31.4. Không lưu free slot như entity sống

`snapshot().records` chỉ chứa entities đang alive. Nếu cần full persistence của generation/free slots, dùng định dạng registry riêng. Khi consumer chỉ cần business data, exported snapshot có thể không cần internal free-list, nhưng việc tái tạo local generations phải theo hợp đồng mới.

## 32. Chia sẻ giữa nhiều threads: cần thiết kế mới, không chỉ thêm Atomic

Lớp mẫu là single-threaded. Nếu hai workers cùng sửa `rowOfSlot` hoặc các typed arrays, chỉ dùng `Atomics` ở vài fields không đủ làm toàn bộ operation swap-and-pop atomic.

### 32.1. Một race kinh điển

```text
Worker A:
  handle H -> row 7
  chuẩn bị đọc x[7], vx[7]

Worker B:
  remove một entity khác
  kéo entity cuối vào row 7
  cập nhật rowOfSlot và size

Worker A:
  tiếp tục đọc row 7 với giả định cũ
```

Nếu dữ liệu được chia sẻ mà không có synchronization, Worker A có thể đọc nhầm entity; trong C++/Rust native code còn có nguy cơ data race/undefined behavior.

### 32.2. Các thiết kế thường dùng

- **Một structural owner:** một thread/actor nắm quyền đổi layout; workers gửi commands.
- **Phase barriers:** worker kernels hoàn tất trước khi coordinator chèn/xóa/compact.
- **Snapshot immutable:** readers xử lý một version ổn định; writer tạo version mới.
- **Chunk pinning/leases:** không reallocate/free chunk khi readers đang giữ view.
- **Partitioned ownership:** mỗi worker chỉ sửa vùng không chồng lấp, merge ở barrier.
- **Read/write locks:** bảo vệ toàn bộ resolve→read hoặc mutation scope cần thiết.

Không chỉ đọc `structureEpoch` trước/sau rồi tự coi đó là một lock-free proof: writer có thể đổi layout giữa hai lần kiểm; nếu bộ nhớ bị thu hồi hoặc bị ghi đồng thời, việc đọc đã là không an toàn trước khi so lại version.

### 32.3. False sharing và hiệu năng

Hai workers ghi các giá trị khác nhau nhưng cùng cache line có thể tranh chấp cache coherence dù không có data race theo logic. Partition rows theo chunk, tránh shared counters trong hot loop và giảm false sharing nếu benchmark chứng minh cần thiết.

### 32.4. Cẩn thận với async callback

Ngay cả trong Node.js một luồng, `await` có thể làm một nhiệm vụ khác thay đổi state trước khi continuation chạy. Một cached location không được “sống” xuyên `await` trừ khi đã được pin/snapshot hoặc được validate và resolve lại sau khi resume.

## 33. Chính sách khi có lỗi cấp phát hoặc giới hạn thế hệ

Bản lab không cố cung cấp một transactional allocator hoàn chỉnh. Tuy nhiên, một thiết kế production phải có policy rõ cho tình huống thất bại.

### 33.1. Allocation failure

Khi tăng typed array capacity có thể gây OOM. JavaScript runtime có thể throw hoặc process bị kết thúc tùy môi trường và tình trạng bộ nhớ. Không thể bảo đảm code xử lý được mọi OOM bằng `try/catch`.

Các biện pháp:

- Đặt max entity count và per-request budgets.
- Validate input trước khi allocate.
- Ước lượng capacity và memory peaks.
- Thiết kế reserve/staging để giảm trạng thái nửa chừng.
- Có test fault-injection trong môi trường hỗ trợ.
- Không tiếp tục chạy engine khi invariant đã hỏng.

### 33.2. Strong exception guarantee

Khi `insert` đã sửa free list/registry nhưng một lần cấp phát tiếp theo fail, state có thể nửa chừng. Trong lab ta gọi `ensureCapacity` trước khi `pop` free slot, giúp giảm rủi ro. Tuy vậy các thao tác `push` vào `number[]` vẫn có thể fail, nên ví dụ **chưa chứng minh full strong exception guarantee**.

Một kho production có thể reserve cả slot metadata và dense capacity trước khi commit hoặc dùng transactional structures. Không ghi trong tài liệu thiết kế rằng method “atomic” nếu chưa chứng minh rollback cho mọi điểm lỗi.

### 33.3. Generation overflow

Khi một generation đạt giới hạn safe integer, `remove` hiện từ chối xóa vì không thể tăng generation hợp lệ. Đây là một **fail-closed** policy cứng, không phải chính sách vận hành lý tưởng: production có thể quarantine slot, đánh dấu không thể reuse, cấp ID rộng hơn hoặc chuyển sang storage hỗ trợ BigInt generations.

Điều quan trọng là **không wrap generation rồi làm một handle cũ sống lại**.

### 33.4. Epoch overflow

Tương tự, structural epoch phải có policy. Trong lab `assertStructureWritable` chặn khi epoch không thể tăng an toàn. Một hệ thực có thể dùng unsigned 64-bit/BigInt hoặc bắt buộc hủy cached locators trước khi reset epoch theo giao thức, không tự quay về 0 mà không xét ABA.

## 34. Theo dõi hiệu năng và bộ nhớ mà không che lỗi

Các metrics hữu ích cho lab:

| Metric | Ý nghĩa | Cần hiểu thêm |
| --- | --- | --- |
| `size` | Số entity sống | Không phải capacity |
| `capacity` | Số row allocated | Có thể lớn hơn size nhiều |
| `slotCount` | Số slots đã từng cấp | Có thể lớn hơn số entity hiện tại |
| `freeSlots.length` | Slots chết có thể reuse | Chỉ là nội bộ/debug |
| `structureEpoch` | Số lần structural operations hợp lệ từ đầu | Không là dataVersion |
| `swapMoves` | Lượt phải kéo row cuối vào lỗ | Không bằng số remove |
| `growthEvents` | Số lần cấp lại các cột | Tác động latency/peak RAM |
| `activeShare` | Tỷ lệ active particles | Ảnh hưởng kernel branch mix |
| `kernelTime` | Latency xử lý cột hot | Chưa tính pack/project |
| `memoryPeak` | Sức ép bộ nhớ dưới workload | Runtime/allocator-dependent |
| `invariantErrors` | Phát hiện mapping sai | Phải fail-fast trong tests |
| `staleHandleRejects` | Số lần gọi với handle đã chết | Cần phân biệt misuse vs expected behavior |

Một số counters như `swapMoves` và `growthEvents` chưa nằm trong implementation lõi; đây là **gợi ý mở rộng instrument**. Không báo con số như thể đã đo nếu code chưa đếm.

### 34.1. Tách identity và storage telemetry

Khi log một thao tác di chuyển, thông tin tối thiểu:

```json
{
  "operation": "REMOVE",
  "removedSlot": 12,
  "removedGeneration": 4,
  "removedRow": 7,
  "movedSlot": 42,
  "movedFromRow": 99,
  "movedToRow": 7,
  "newSize": 99,
  "newStructureEpoch": 631
}
```

Số liệu ở trên là **ví dụ log schema**, không phải log thật. Không ghi dữ liệu người dùng nhạy cảm hoặc biến ID có cardinality vô hạn thành label của hệ metrics.

### 34.2. Tránh giữ toàn bộ snapshots trong debug history

Một tiện ích chẩn đoán làm `snapshots.push(store.snapshot())` sau mỗi frame có thể tự làm memory tăng mạnh, dù kho dense không leak. Giới hạn history theo byte/count/TTL và không giữ raw references tới các buffer cũ nếu không cần.

## 35. Những lỗi thường gặp khi xây kho dày đặc

**“Index chính là ID.”** Sai khi row có thể đổi do compact/sort/remove.

**“Nếu index còn trong range thì entity vẫn là entity cũ.”** Không; row có thể chứa displaced entity.

**“Chỉ cần xóa ID khỏi registry.”** Không; cần remap entity bị kéo từ row cuối và đồng bộ tất cả columns.

**“Generation tăng sau mọi lần di chuyển.”** Không. Generation gắn với lifetime của entity trong slot, không phải location.

**“Generation kiểm đúng là đủ để đọc cached row.”** Không; entity còn sống vẫn có thể đã đổi row.

**“Slot reuse không ảnh hưởng handle cũ.”** Sai nếu handle thiếu generation hoặc generation wrap.

**“Gán `rowOfSlot[slot]=0` để báo slot rỗng.”** Không; row 0 hợp lệ.

**“Capacity tăng thì cached view còn đại diện storage mới.”** Không; khi backing arrays được thay, view cũ vẫn là view cũ.

**“`Readonly` bảo đảm typed arrays không thay đổi.”** Không. TypeScript type-level readonly không là memory ownership hoặc concurrency synchronization.

**“Các cột có length bằng nhau thì chắc đúng identity.”** Không; các cột có thể đã bị hoán đổi không đồng bộ.

**“Chỉ cần sum toàn bộ Position để so correctness.”** Không; hai entities đổi nhầm dữ liệu có thể vẫn giữ tổng.

**“Một unit test xóa row cuối là đủ.”** Không; chỉ xóa row không cuối mới thử displaced mapping.

**“`forEach` có callback async nên callback vẫn được bảo vệ.”** Không; hàm không await Promise và scope guard đã kết thúc.

**“Đổi `Map` sang typed arrays luôn nhanh hơn.”** Không; lookup indirection, pack/project, working set và churn có thể làm tradeoff khác.

**“Không giữ raw row trong API là mất hết hiệu năng.”** Không; có thể dùng direct row bên trong chunk processing phase, expose handles ra ngoài.

**“Có epoch thì multi-thread đọc an toàn.”** Không; epoch check không thay lock/barrier/memory ordering.

**“Một slot free list bị trùng chỉ làm tốn ít RAM.”** Không; có thể cấp cùng slot cho hai entity sống và làm hỏng identity.

**“GC sẽ giải phóng raw component object nếu row bị xóa.”** Không nếu component reference vẫn nằm trong array/caches/pools.

**“Không cần kiểm hỏng registry vì JS đã có bounds checks.”** Sai; wrong-but-valid lỗi logic không có bounds exception.

**“OOM có thể luôn rollback bằng try/catch.”** Không; process có thể bị kết thúc và các allocations/commits cần exception safety có chủ đích.

**“Handle có slot/generation là business ID bền qua mọi server.”** Không trừ khi đã thiết kế namespace/persistence/version và recovery.

**“Benchmark microkernel đủ để quyết định migration.”** Không; cần kiểm correctness, memory/GC và end-to-end workload trước.

## 36. Checklist nghiệm thu và cách tự đánh giá

Trước khi đánh dấu hoàn thành bài lab, hãy tự chạy toàn bộ tests và kiểm tra rằng việc sửa một lỗi không gây regression ở đường khác.

### 36.1. Ma trận yêu cầu

| Hạng mục | Điều cần chứng minh | Cách kiểm tra |
| --- | --- | --- |
| **Insert** | Entity mới nằm ở row cuối, handle hợp lệ | Golden + invariant |
| **Get/Set** | Luôn tác động đúng entity qua handle | Test per-ID values |
| **Remove middle** | Entity cuối được kéo lên, mapping đổi theo | Wrong-but-valid test |
| **Remove last** | Không có displaced entity | Boundary test |
| **Dense size** | Hàng active luôn `[0,size)` | Invariant check |
| **Capacity grow** | Values/identity không đổi | Growth test |
| **Free list** | Mỗi slot chết được quản lý đúng một lần | Invariant + fuzz |
| **Generation** | Handle cũ bị reject sau slot reuse | ABA test |
| **Structural epoch** | Cached location cũ bị từ chối | Snapshot-location test |
| **Iteration** | Không đổi layout giữa `forEach` | Guard/finally tests |
| **SoA alignment** | Mọi cột cùng row thuộc cùng entity | Per-handle comparison |
| **Snapshot** | Không trả raw mutable column views | API/type review |
| **Reference model** | Nhiều chuỗi commands giữ invariant | Seeded fuzz |
| **Numeric contract** | NaN/Infinity và input invalid bị từ chối | Negative tests |
| **Benchmark** | Cùng workload và output đúng | Differential check + measurements |
| **Memory** | Capacity, registry, allocations có giới hạn | Memory accounting |
| **Concurrency** | Không dùng class single-threaded như shared mutable store | Architecture review |
| **Persistence** | Không dùng dense row làm persistent ID | Serialization test |
| **Failure policy** | Không khẳng định atomic OOM recovery sai | Design review |

### 36.2. Các mốc nghiệm thu theo thứ tự

**Mốc A – Cấu trúc:** tạo được dữ liệu và đọc lại đúng field. Chạy test basic operations.

**Mốc B – Danh tính:** xóa row giữa, xác minh entity bị kéo vẫn đúng Position/Velocity/Active và old handle bị từ chối. Chạy wrong-but-valid và generation tests.

**Mốc C – Khả năng mở rộng:** tăng capacity, nhiều lần insert/remove/reuse, verify snapshots và free list. Chạy seed fuzz trên nhiều chuỗi.

**Mốc D – Hợp đồng API:** các hệ thống bên ngoài chỉ giữ handle hoặc value snapshot, không giữ raw row. Duyệt với structural guard, thực hiện deferred commands.

**Mốc E – Đo lường:** thêm hot column scan, kiểm output tương đương, đo kernel và end-to-end với workloads đã công bố. Ghi rõ giới hạn benchmark.

### 36.3. Câu hỏi code review cuối cùng

1. Nếu xóa một entity ở row 1, **ai cập nhật entity ở row cuối**?
2. Nếu slot 17 được dùng 100 lần, **handle đời đầu còn truy cập được không**?
3. Nếu capacity tăng từ 4 lên 8, **mọi cột và mapping có còn đồng bộ không**?
4. Nếu callback tạo/xóa entity khi `forEach` đang chạy, **có thể bỏ qua một entity nào không**?
5. Nếu serialize qua restart, **slot local có bị nhầm là business identity không**?
6. Nếu một worker đang đọc chunk, **ai bảo vệ bộ nhớ khỏi di chuyển/reclaim**?
7. Nếu output sai nhưng không crash, **test nào so giá trị theo stable ID sẽ bắt lỗi**?
8. Nếu benchmark SoA nhanh hơn, **đã tính chi phí pack, growth, free list và memory footprint chưa**?

**Nếu chưa trả lời được một trong các câu hỏi trên, chưa nên dùng phiên bản mới làm nguồn dữ liệu authoritative của một hệ production.**

## 37. Bài tập thực hành mở rộng

Các bài dưới đây có thể dùng làm bài nộp cuối chương. Mỗi bài có **yêu cầu**, **bằng chứng hoàn thành** và **gợi ý**. Nên làm theo thứ tự, vì các bài sau dựa trên invariants của các bài trước.

### Bài tập 1: Vẽ ba loại định danh

Một kho có slot 2, generation 7, row 5. Sau khi xóa entity khác, row của slot 2 trở thành 1.

**Yêu cầu:** Vẽ hai sơ đồ before/after; chỉ ra phần nào giữ nguyên, phần nào thay đổi.

**Bằng chứng:** Handle `{slot:2,generation:7}` vẫn hợp lệ và resolve ra row 1; snapshot location cũ bị từ chối.

**Gợi ý:** Phân biệt identity với storage location, và epoch thay đổi ngay cả khi entity vẫn sống.

### Bài tập 2: Viết kho chỉ có một cột

Trước khi triển khai đủ năm cột, viết một prototype có `ids:Uint32Array` và `xs:Float64Array`, cùng registry/free list.

**Yêu cầu:** Có `insert/get/remove` theo handle, không expose raw columns.

**Bằng chứng:** Test thêm A,B,C; xóa B; C giữ nguyên x.

**Gợi ý:** Implement swap-and-pop và `rowOfSlot[movedSlot]=deletedRow` ngay từ phiên bản nhỏ.

### Bài tập 3: Mở rộng SoA lên nhiều cột

Chuyển prototype sang `x,y,vx,vy,active`.

**Yêu cầu:** Đảm bảo remove/capacity growth chép tất cả cột của một entity cùng nhau.

**Bằng chứng:** Fixture với mỗi entity có bộ giá trị khác nhau để phát hiện bất kỳ cột nào bị trộn.

**Gợi ý:** Không dùng các bộ giá trị đều bằng 0 vì chúng che lỗi căn hàng.

### Bài tập 4: Tăng capacity từ zero

Khởi tạo `new DenseParticleStore(0)`.

**Yêu cầu:** Insert ba entity và kiểm capacity không nhỏ hơn size; kiểm cả các giá trị sau tăng.

**Bằng chứng:** `assertInvariants()` thành công và mọi `get(handle)` trả đúng.

**Gợi ý:** Tránh công thức `next=capacity*2` khi capacity ban đầu bằng 0.

### Bài tập 5: Xóa hàng cuối

Tạo hai entities; xóa entity ở row cuối.

**Yêu cầu:** Không thực hiện nhầm bước remap displaced entity hoặc đọc hàng `lastRow=-1`.

**Bằng chứng:** Entity đầu còn sống; kho có size 1; handle của entity cuối bị từ chối.

**Gợi ý:** `if (row !== lastRow) { ... }`.

### Bài tập 6: Xóa ở giữa

Tạo bốn particles với các giá trị khác nhau, xóa entity ở row 1.

**Yêu cầu:** Chứng minh entity cuối được kéo lên row 1 và có đủ Position/Velocity/Active chính xác.

**Bằng chứng:** Golden test `testWrongButValidRow` đạt và `assertInvariants` không throw.

**Gợi ý:** Kiểm cả slot tại row và giá trị theo handle sau khi xóa.

### Bài tập 7: Đảm bảo handle cũ không hồi sinh

Insert E, xóa E, insert F vào slot vừa trống.

**Yêu cầu:** E và F có cùng slot nhưng generation khác; mọi `get(E)` bị từ chối.

**Bằng chứng:** Test với ít nhất 1.000 vòng reuse cùng slot, không có ABA trong miền test.

**Gợi ý:** Tăng generation khi remove, không wrap.

### Bài tập 8: Phát hiện free-list corruption

Cố ý cho cùng slot xuất hiện hai lần trong `freeSlots` bằng một bug trong phiên bản test.

**Yêu cầu:** Viết invariant bắt duplicate free slot trước khi hai lần insert tái sử dụng cùng slot.

**Bằng chứng:** Bộ test fail ngay ở checker, không phải chờ state sai sau nhiều lệnh.

**Gợi ý:** Dùng `Set` so với length của free list.

### Bài tập 9: Dựng cached location có epoch

Giữ `snapshotLocation(E)`, sau đó chèn entity mới dù row của E không thay đổi.

**Yêu cầu:** Vì sao `readFromLocation` từ chối? Nếu muốn chỉ invalid khi row thật sự đổi, cần thiết kế epoch chi tiết ra sao?

**Bằng chứng:** Test epoch cũ và current epoch, mô tả tradeoff invalidation thô.

**Gợi ý:** Global epoch đơn giản nhưng bảo thủ; per-chunk epoch cần contract.

### Bài tập 10: Không đổi layout giữa iterator

Trong `forEach`, callback cố xóa một entity.

**Yêu cầu:** Kho phải từ chối operation và sau exception vẫn cho phép thao tác hợp lệ ở bên ngoài vòng lặp.

**Bằng chứng:** Test iteration guard và test `finally`.

**Gợi ý:** Counter scope và `try/finally`.

### Bài tập 11: Deferred commands

Tạo một danh sách particles có cả active và inactive.

**Yêu cầu:** Viết `removeInactive` bằng cách thu handles trong scan rồi xóa sau scan.

**Bằng chứng:** Mỗi inactive bị xóa chính xác một lần; các active còn giá trị đúng; invariant PASS.

**Gợi ý:** Không lưu `rowIndex` vào command buffer.

### Bài tập 12: Snapshot theo stable ID

Một kho sau nhiều lần remove/insert có dense order khác thứ tự tạo.

**Yêu cầu:** Xuất snapshot sorted theo `slot,generation` và so với Map reference.

**Bằng chứng:** Không có duplicated ID, missing ID hoặc value mismatch.

**Gợi ý:** Canonicalization không được silently merge duplicates.

### Bài tập 13: Property-based test với seed

Dùng `fuzzStore` với ít nhất năm seed và nhiều loại operation.

**Yêu cầu:** So với model sau mỗi bước; có positive và invalid-command tests riêng.

**Bằng chứng:** Lưu seed/version khi fail; đưa minimal failing case vào regression suite.

**Gợi ý:** Shrink chuỗi nhưng giữ preconditions của handles.

### Bài tập 14: Test dữ liệu sai kiểu

Thử NaN, Infinity, negative/invalid slot, generation không an toàn, `active` không phải boolean và size vượt limit.

**Yêu cầu:** Mọi lỗi input phải từ chối rõ ràng và không tạo nửa entity.

**Bằng chứng:** So `snapshot` trước/sau mỗi thao tác invalid; assert invariant.

**Gợi ý:** Validate trước mutation và phân biệt validation error với allocation failure.

### Bài tập 15: Kernel quét cột nóng

Thêm `sumActiveSpeedSquared()` vào class.

**Yêu cầu:** So với phép tính trên array of objects dùng cùng inputs và thứ tự.

**Bằng chứng:** Correctness PASS với active=true/false, N=0/1/N lớn; nếu dùng parallel reduction, có tolerance được duyệt.

**Gợi ý:** Chỉ đọc `vxs,vys,activeBits` trong hot loop.

### Bài tập 16: Benchmark capacity growth

Tạo 10, 1.000, 100.000 entities với initial capacities khác nhau.

**Yêu cầu:** Đo insert latency distribution, số growth events, capacity/size và peak memory.

**Bằng chứng:** Bảng đo thực trên máy của bạn, ghi CPU/Node/OS và workload; không điền số giả làm kết quả.

**Gợi ý:** Ước lượng memory payload từ capacity nhưng đo thực để biết overhead.

### Bài tập 17: SoA và AoO theo workload khác

Dùng một full scan và một hot-key random lookup workload.

**Yêu cầu:** So kernel-only với end-to-end, nêu khi nào direct row và khi nào stable handle phù hợp.

**Bằng chứng:** Hai nhóm benchmark riêng, cùng số operations và correctness oracle, có memory/GC metrics.

**Gợi ý:** Không cho SoA scan tuần tự trong khi AoO truy cập random rồi gọi đó là so sánh công bằng.

### Bài tập 18: Mô phỏng ECS archetype migration

Chia kho thành `STATIC(Position)` và `MOVING(Position,Velocity)`.

**Yêu cầu:** Thêm Velocity cho E2 trong STATIC, chuyển E2 sang MOVING và cập nhật entity bị kéo ở STATIC.

**Bằng chứng:** Handle E2 giữ nguyên, generation giữ nguyên, Position E2 không đổi, registry hai stores đồng bộ.

**Gợi ý:** World registry sở hữu handle; archetype store chỉ sở hữu component rows.

### Bài tập 19: Đồng thời và lifetime

Một worker quét Position/Velocity, worker khác muốn remove một entity.

**Yêu cầu:** Phác thảo giao thức structural barrier hoặc pinned chunk lease; nêu vì sao chỉ kiểm epoch trước/sau không đủ.

**Bằng chứng:** Một sequence diagram cho read/structural/commit, chỉ rõ ai có quyền free/reallocate backing buffer.

**Gợi ý:** Data race/lifetime safety khác với equality check của một số counter.

### Bài tập 20: Bản thiết kế cho production

Thiết kế kho dữ liệu dày đặc có định danh ổn định cho một ứng dụng mô phỏng 1 triệu entities, nhiều component signatures, hot/cold access patterns và khả năng snapshot.

**Yêu cầu:** Viết design note trình bày:
- ID namespace, slot/generation width và overflow policy.
- Registry, archetype/chunk storage, mapping và free list.
- Thời điểm structural changes/barriers.
- Cách giữ component columns đồng bộ.
- Ownership của mutable values và borrowed buffers.
- Fault handling, growth strategy và memory budget.
- Serialization/recovery contract.
- Golden, model-based và differential tests.
- Benchmark end-to-end theo nhiều profile và rollback criteria.

**Bằng chứng:** Sơ đồ dữ liệu, ít nhất 10 invariants, một corpus regression và bảng metrics đã định nghĩa. Không cần tự tạo benchmark numbers chưa đo.

**Gợi ý:** Ưu tiên chứng minh identity và lifecycle trước; locality, batch/SIMD và concurrency được tối ưu trên một hợp đồng đã đúng.

## 38. Ghi nhớ và bài nộp

**Một kho dữ liệu dày đặc có định danh ổn định có hai tầng khác nhau:** bên trong là các cột/rows liên tiếp để xử lý hiệu quả, bên ngoài là stable handle cho phép tham chiếu entity qua nhiều lần thay đổi vị trí.

Điểm quan trọng nhất không phải thao tác `pop`, mà là **giữ đúng ánh xạ giữa hai tầng đó trong mọi thay đổi cấu trúc**.

- **Slot + generation là danh tính của một vòng đời entity.** Row chỉ là vị trí hiện tại; một slot có thể được dùng lại, nhưng handle cũ không được hồi sinh.
- **Swap-and-pop là tối ưu storage, không phải tối ưu không cần điều kiện.** Xóa giữa mảng phải remap entity cuối và di chuyển tất cả component columns đồng bộ.
- **Các cột SoA cần một invariant chung.** Một row phải mang tất cả giá trị của cùng một entity; cùng length chưa đủ chứng minh identity đúng.
- **Capacity và size khác nhau.** Backing arrays có thể được thay khi grow; raw views cũ không tự thành views mới.
- **Structural epoch phát hiện cached location cũ.** Nó không thay generation, data revision, lock hay barrier.
- **Dùng direct row trong hot phase có layout ổn định, dùng stable handle ở biên.** Đây là cách dung hòa locality với correctness.
- **Mutation có owner rõ.** Guard, deferred commands và snapshots giúp ngăn structural changes chen vào giữa vòng quét.
- **Tests phải so theo stable identity.** Golden, ABA, wrong-but-valid và seeded model-based tests bắt được lỗi mà bounds checks/aggregate sums bỏ qua.
- **Benchmark sau khi correctness PASS.** SoA có thể giúp quét cột nhanh hơn nhưng có overhead growth, registry, pack/project và memory retention.
- **Mở rộng thành ECS cần world-level registry và structural migration.** Một entity đổi archetype không phải entity mới; entity bị compact ở nguồn cũng cần remap.
- **Persistence và concurrency là hợp đồng riêng.** Local handle không tự là business ID xuyên restart, và epoch check không thay synchronization.

### Bài nộp tối thiểu

Người học nên nộp **mã `DenseParticleStore`**, test script chứng minh các checkpoint, mô tả invariant và một báo cáo ngắn ghi:

```text
PROJECT: Dense Particle Store with Stable Handles
LANGUAGE: TypeScript

Correctness
  - Insert/get/set/remove: PASS/FAIL
  - Remove-middle remapping: PASS/FAIL
  - Generation / ABA: PASS/FAIL
  - Capacity growth: PASS/FAIL
  - Epoch invalidation: PASS/FAIL
  - Iteration guard: PASS/FAIL
  - Seeded fuzz vs reference Map: PASS/FAIL

Reproducibility
  - Test seeds:
  - Runtime/TypeScript version:
  - Failing minimal counterexample, nếu có:

Performance (chỉ khi đã chạy đo thực)
  - Workload profile:
  - Object baseline:
  - SoA kernel:
  - End-to-end:
  - Memory/GC observations:
  - Limitations:

Architecture
  - Ownership/lifetime boundaries:
  - Future ECS/chunk/parallelization constraints:
```

**Thông điệp cuối:** Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu dày đặc đem lại cơ hội tối ưu locality, xử lý theo lô và SIMD, nhưng **hợp đồng danh tính phải tồn tại độc lập với cách bố trí bộ nhớ**. Khi thiết kế được stable handles, cập nhật mapping đúng và kiểm chứng qua test, bạn có thể thay đổi layout để tăng hiệu năng mà không đánh đổi ý nghĩa của dữ liệu và tính đúng đắn của hệ thống.



