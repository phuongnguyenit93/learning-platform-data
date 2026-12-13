# Theo dõi dữ liệu giữ sống và đường tham chiếu gây rò rỉ

> **Chương:** Chẩn đoán  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Nhận diện dữ liệu đã hết giá trị nghiệp vụ nhưng vẫn được giữ sống bởi một đường tham chiếu từ gốc thu gom rác; theo dõi đối tượng, buffer, cache, event listener, tác vụ bất đồng bộ và ECS/SoA qua heap graph, retained size, snapshot và phép thử hồi quy.

Một service có thể xử lý request rất nhanh lúc mới chạy, rồi dần tăng bộ nhớ qua nhiều giờ. Một ứng dụng mô phỏng dùng SoA có thể liên tục tạo các `Uint8Array` nhỏ nhưng resident memory tăng hàng trăm megabyte. Một chương trình Java có thể hoàn tất request mà đối tượng dữ liệu của request vẫn nằm trong heap vì `ThreadLocal`, cache tĩnh hoặc hàng đợi chưa được dọn.

**Điểm cần chẩn đoán không đơn thuần là “đã cấp phát bao nhiêu?”, mà là “dữ liệu nào còn được tham chiếu, đường tham chiếu nào giữ nó sống, vì sao đường đó vẫn tồn tại, và dữ liệu ấy còn cần thiết theo hợp đồng vòng đời hay không?”**

Đây là bài toán trực tiếp của **Data-Oriented Programming (DOP)**. Khi tách mô hình dữ liệu khỏi xử lý, dùng immutable snapshots ở biên, bố trí cột SoA/ECS hoặc xử lý theo lô, ta cũng phải thiết kế rõ **ownership**, **lifetime**, **trạng thái tạm** và **các index/cache chỉ là dữ liệu dẫn xuất**. Tối ưu cache locality không có ý nghĩa nếu một tham chiếu bị quên khiến toàn bộ chunk hoặc buffer lớn không được giải phóng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **allocation**, **reachable/live objects**, **garbage**, **retained memory**, **cache**, **rò rỉ logic** và **rò rỉ native memory**.
2. Đọc một **đồ thị tham chiếu heap** từ GC roots đến đối tượng nghi vấn, phân biệt cạnh strong/weak và nhiều đường giữ sống.
3. Giải thích **shallow size**, **retained size** và khái niệm **dominator** mà không cộng nhầm mọi object được trỏ tới.
4. Phân biệt growth thật do live set tăng với GC chưa thu gom, allocator giữ vùng đã cấp, fragmentation, JIT/runtime warm-up và leak.
5. Dùng heap snapshot/diff, allocation profile và memory timeline để tạo bằng chứng về đường giữ sống.
6. Nhận ra leak qua `Map`/`Set`/array toàn cục, event listener, interval/timer, closure, pending Promise, queue, cache và retry tasks.
7. Nhận ra tình huống **view nhỏ giữ backing `ArrayBuffer` rất lớn**; biết khác nhau giữa `subarray` và `slice`.
8. Thiết kế **cache có giới hạn byte/lifetime**, bản sao thuộc quyền sở hữu và cleanup có chủ đích.
9. Chẩn đoán Java `static` registry, `ThreadLocal`, executor queue, classloader/native/direct buffers bằng cách phù hợp.
10. Theo dõi vòng đời ECS entity, archetype/chunk, index, object pools và snapshot một cách không nhầm entity ID với dense row.
11. Viết những bài kiểm thử deterministic cho invariant “sau cleanup không còn entry/handle” thay vì đợi GC theo thời gian không xác định.
12. Đánh giá heap, RSS, external memory, allocation rate, GC logs và workload profile cùng nhau.
13. Thực hiện quy trình chẩn đoán có thể lặp lại, an toàn vận hành và không lộ dữ liệu nhạy cảm trong heap dumps.

## 2. Ba trạng thái dễ nhầm: đã cấp phát, còn reachable, còn cần thiết

Khi code tạo object, engine có thể cấp phát vùng nhớ. Sau đó đối tượng có thể nằm ở một trong các trạng thái sau:

- **Đang cần thiết:** ứng dụng còn sử dụng dữ liệu theo hợp đồng nghiệp vụ hoặc thuật toán.
- **Còn reachable nhưng không còn cần:** code đã kết thúc vòng đời của dữ liệu, nhưng một root → ... → reference vẫn giữ nó.
- **Không còn reachable qua các cạnh giữ sống:** ứng dụng không còn strong-reference path; vùng nhớ thường đủ điều kiện để GC thu hồi, nhưng **thời điểm GC và cách trả RAM cho OS không do code tự bảo đảm**.

Một leak trong managed runtime thường thuộc loại thứ hai: dữ liệu vẫn được GC xem là sống vì có reference hợp lệ về mặt máy, dù về mặt **lifetime của ứng dụng** đáng lẽ nó đã bị hủy.

### 2.1. Rò rỉ logic khác “quên free”

Trong C/C++, một đoạn code có thể mất pointer tới vùng nhớ cần giải phóng. Trong Java và JavaScript, GC giải phóng những object **không còn được giữ sống**. Tuy nhiên GC **không biết** một bản ghi request đã hết hạn theo business logic nếu vẫn có `Map`, listener hoặc task giữ reference tới nó.

```text
Request hoàn tất
       |
       | theo nghiệp vụ: dữ liệu request không cần nữa
       v
Nhưng singleton Map vẫn chứa requestId -> RequestContext
       |
       v
RequestContext vẫn reachable => GC không được phép bỏ
```

### 2.2. Cache có chủ đích có phải leak không?

Một cache giữ dữ liệu để tăng hiệu năng không tự động là leak. Cần hỏi:

- Cache có **giới hạn kích thước** hoặc eviction policy không?
- Có TTL hoặc điều kiện invalidation không?
- Có tăng vô hạn theo số request không?
- Có đo hit rate và lợi ích hay chỉ “lưu cho chắc”?
- Dữ liệu có nhạy cảm và tồn tại lâu hơn policy không?
- Memory budget có tính cả **buffer backing, metadata, index, per-entry overhead** không?

Một cache unbounded giữ mỗi request một lần có thể là **rò rỉ theo hành vi vận hành**, dù mỗi reference đều hợp lệ về mặt ngôn ngữ.

## 3. Đồ thị heap: nút, cạnh và GC roots

Hãy mô hình hóa các đối tượng bằng đồ thị có hướng:

\[
G=(V,E),
\]

trong đó:

- \(V\): object/array/map/closure/buffer hoặc các nút quản lý được profiler biểu diễn.
- \(E\): tham chiếu từ một nút tới nút khác.
- \(R\subseteq V\): các nút gốc/đường bắt đầu được engine xem là reachable (*GC roots*).

Một đối tượng được xem là giữ sống bởi strong references nếu có **đường đi từ một root tới nó theo các cạnh giữ sống**, xét đúng semantics GC của runtime.

```mermaid
flowchart TD
    R["GC Root: module/application lifetime"] --> M["Singleton cache Map"]
    M --> E["Entry: request-451"]
    E --> C["RequestContext"]
    C --> B["16 MiB buffer"]
    R --> L["Event loop / active listener registry"]
    L --> H["Handler closure"]
    H --> C
```

Ở sơ đồ trên, `RequestContext` có **hai đường giữ sống**: cache và listener. Chỉ xóa entry trong cache chưa đủ nếu event handler vẫn còn được đăng ký.

### 3.1. GC roots là gì trong thực hành?

Tùy runtime, một số nguồn giữ sống có thể là:

- Global/module-level objects và singleton state.
- Tham chiếu trên stack của một thread đang chạy.
- Closure/context còn được scheduler hoặc listener giữ.
- Runtime handles, native/JNI handles và các đối tượng engine nội bộ.
- Trong Java: các thread, classloader/class metadata và những static fields reachable thông qua chúng.
- Hàng đợi công việc, active timers hoặc callback registries còn được runtime giữ.

Đây là mô hình khái niệm. **Các loại root cụ thể và cách hiển thị cạnh** phụ thuộc V8/Node/Chrome, HotSpot/JVM và công cụ profiler. Đừng áp tên node/edge của một heap snapshot sang mọi runtime.

### 3.2. Strong và weak reference

Một **strong reference** thông thường có thể giữ đối tượng sống. Cấu trúc như `WeakMap` (JavaScript) hoặc `WeakReference` (Java) được GC diễn giải khác; nó không tạo cùng bảo đảm giữ sống như một strong reference.

Tuy nhiên:

- Không phải mọi cạnh có chữ “weak” đều làm các giá trị liên quan tự biến mất ngay.
- JavaScript `WeakMap` quản lý tính reachable của key theo semantics ephemeron, cần xét quan hệ với value.
- `WeakRef` và `FinalizationRegistry` không cho thời điểm cleanup xác định.
- Các root/cạnh nội bộ của runtime có thể khiến kết luận từ một snapshot trở nên phức tạp.

**Cách sửa chính thường là làm đúng lifetime, ownership và cleanup**, không phải thay mọi `Map` bằng một cấu trúc weak.

## 4. Shallow size, retained size và dominator

Một đối tượng rất nhỏ có thể giữ sống một vùng nhớ rất lớn.

Giả sử:

```text
Root
 └── Cache (shallow ~ vài trăm byte)
      └── Entry
           └── View (shallow nhỏ)
                └── ArrayBuffer (payload 16 MiB)
```

### 4.1. Shallow size

**Shallow size** là bộ nhớ dành cho bản thân một đối tượng theo cách đo của profiler (không tự cộng toàn bộ object do nó tham chiếu). Cách hạch toán cụ thể khác nhau theo runtime và tool.

Một `Uint8Array` view có shallow size nhỏ, dù backing `ArrayBuffer` có payload lớn. Tìm chỉ những object “shallow lớn nhất” có thể bỏ qua view/cache nhỏ là nguyên nhân giữ sống.

### 4.2. Retained size

**Retained size** thường ước lượng lượng bộ nhớ có thể trở thành không còn reachable nếu loại bỏ một đối tượng và những tham chiếu do nó thống trị, trong mô hình heap graph của profiler.

Nó không đơn thuần là tổng shallow sizes của **mọi object mà đối tượng có thể đi tới**. Nếu một object con còn reachable qua đường khác, xóa reference ở nút đang xét chưa chắc giải phóng object con đó.

### 4.3. Dominator

Trong một đồ thị với một super-root khái niệm, nút \(D\) **dominate** nút \(X\) nếu **mọi đường từ root tới \(X\)** đều đi qua \(D\).

```text
          Root
         /    \
      Cache   Listener
         \    /
         Context
            |
        BigBuffer
```

Ở sơ đồ này, `Cache` không dominate `Context` vì còn đường qua `Listener`. `Listener` cũng không dominate `Context`. Nếu muốn giải phóng `Context` và `BigBuffer` phải xử lý **tất cả đường strong-reference giữ sống**, không chỉ cạnh được nhìn thấy đầu tiên.

### 4.4. Tại sao retained size quan trọng?

- Nó giúp tìm **điểm giữ sống cấp cao**: một `Map` nhỏ nhưng giữ hàng nghìn contexts.
- Có thể nhóm tăng trưởng theo cache/session/task thay vì theo `byte[]` hay string lẻ.
- Nó định hướng câu hỏi “nếu hủy reference này, phần nào thực sự được giải phóng?”.
- Nó cho phép điều tra **dominator tree** thay vì liệt kê hàng triệu allocation sites không liên quan.

Nhưng retained size vẫn là **ước lượng theo snapshot/model**; với external/native memory, shared backing stores và weak semantics, con số profiler có thể không trùng chính xác lượng RSS được hệ điều hành trả lại.

## 5. Đừng kết luận leak chỉ vì RSS tăng

Có nhiều nguyên nhân khiến đường biểu diễn memory tăng:

| Hiện tượng | Dấu hiệu | Có nhất thiết là leak? |
| --- | --- | --- |
| Warm-up/cache fill | Tăng ban đầu, rồi plateau | Không |
| Allocation bursts | HeapUsed lên rồi giảm qua GC | Không |
| Heap compaction/GC schedule | Số đo dao động theo chu kỳ | Không |
| Live-data leak | Baseline sau GC liên tiếp tăng theo workload | Nghi vấn mạnh |
| Unbounded cache | Entries và retained graph tăng theo số request | Có thể là leak logic |
| Native/direct buffer retention | RSS/external tăng, JS heap ổn | Có thể |
| Allocator fragmentation | RSS cao dù live allocations giảm | Không nhất thiết |
| Memory-mapped files | RSS phản ánh pages resident | Không tự là leak |
| Queue backlog | Pending jobs tăng vì consumer chậm | Có thể là overload cần backpressure |
| Chủ ý giữ snapshot | Nhiều phiên bản được pin bởi active readers | Có thể hợp lệ trong cửa sổ đã định |

### 5.1. Cần xác định hệ quy chiếu đo

Trong Node.js:

- `heapUsed`: phần V8 heap đang được sử dụng ở thời điểm đo.
- `heapTotal`: kích thước heap V8 đang được cấp/đặt trước.
- `external`: memory của các object bên ngoài V8 heap được V8 quản lý hoặc gắn với V8.
- `arrayBuffers`: memory liên quan đến `ArrayBuffer` và `SharedArrayBuffer`, gồm Node.js Buffers theo cơ chế runtime; thường là **phần con của external** và không nên cộng cả hai như hai khoản độc lập.
- `rss`: resident set size của tiến trình; gồm nhiều vùng hơn V8 heap.

Ví dụ:

```typescript
import { memoryUsage } from "node:process";

function readMemory() {
  const m = memoryUsage();

  return {
    heapUsedMiB: m.heapUsed / (1024 * 1024),
    heapTotalMiB: m.heapTotal / (1024 * 1024),
    externalMiB: m.external / (1024 * 1024),
    arrayBuffersMiB: m.arrayBuffers /
      (1024 * 1024),
    rssMiB: m.rss / (1024 * 1024),
  };
}
```

Các trường và cách hạch toán có thể phụ thuộc Node/V8 phiên bản. **Không lấy mỗi `heapUsed` để khẳng định không rò rỉ** khi workload dùng buffers/direct/native resources.

### 5.2. Khác biệt giữa “không reachable” và “OS trả RAM”

Sau khi reference bị xóa, GC có thể thu hồi object, nhưng allocator/runtime có thể giữ pages cho lần cấp phát sau. RSS có thể không giảm ngay hoặc không giảm về giá trị ban đầu. Điều đó **không tự phủ định** việc cleanup đã hoạt động.

Để kiểm chứng, kết hợp:

- Số entry/handle sống do ứng dụng quản lý.
- Live/retained objects trong heap snapshot.
- Vòng đời GC và baseline qua nhiều chu kỳ.
- External/native memory metrics.
- Throughput của requests/job backlog theo thời gian.

## 6. Bài toán xuyên suốt: giữ payload quá lâu sau request

Một service nhận một ảnh 16 MiB để trích xuất 128 byte metadata. Sau xử lý, chỉ cần giữ **metadata 128 byte** trong cache trong vài phút.

Đường dữ liệu mong muốn:

```text
Incoming bytes (16 MiB)
      |
      v
Decode / inspect / validate
      |
      v
Metadata 128 bytes (owned copy)
      |
      v
Bounded cache + expiry
      |
      v
Evict khi hết vòng đời
```

Đường dễ rò rỉ:

```text
Incoming bytes (16 MiB)
      |
      v
subarray(128, 256)  // view nhỏ
      |
      v
Module-level Map hoặc array không giới hạn
      |
      v
Mỗi cache entry giữ cả backing 16 MiB
```

Đây là ví dụ có thể giải thích bằng **đường tham chiếu**, không chỉ nhìn vào allocation counter.

### 6.1. Hợp đồng vòng đời

| Dữ liệu | Owner | Lifetime hợp lệ |
| --- | --- | --- |
| Payload 16 MiB | Request handler | Từ nhận đến hết xử lý request |
| Metadata 128 byte | Cache module | TTL và giới hạn byte cụ thể |
| Hash/index theo request ID | Cache module | Cùng lifetime cache entry |
| Handler/timer tạm | Operation scope | Tới cleanup/cancel |
| Response DTO | Transport layer | Tới khi response hoàn tất |
| Snapshot quan sát | Diagnostics tooling | Theo chính sách, phải có giới hạn |

Mỗi entry dữ liệu nên có **một owner rõ** và cách kết thúc lifetime; nếu phải chia sẻ tham chiếu thì cần biết ai được phép giữ nó sau request.

## 7. Leak rõ ràng: Map không giới hạn theo request ID

Ví dụ Node.js/TypeScript:

```typescript
const requestPayloads = new Map<string, Uint8Array>();

function onRequest(
  requestId: string,
  payload: Uint8Array
): void {
  // Xử lý payload tại đây...
  requestPayloads.set(requestId, payload);
}
```

Nếu requestId luôn mới và không có `delete`, TTL hay giới hạn, `requestPayloads` giữ các `Uint8Array` dù request đã hoàn thành.

**Đường giữ sống:**

```text
Module environment / singleton root
  → requestPayloads Map
  → entry keyed by requestId
  → Uint8Array view
  → backing ArrayBuffer
```

### 7.1. Sửa đúng không chỉ là “đợi GC”

Không sửa được bằng cách tăng heap limit hoặc gọi `global.gc()`. Vẫn có strong-reference path từ `Map` đến payload, nên GC phải giữ nó.

Hướng sửa:

1. **Không lưu** payload nếu downstream không cần.
2. Nếu cần metadata, **copy chỉ những byte cần thiết**.
3. Giới hạn entries và **giới hạn bytes**.
4. Xác định TTL/invalidation/cancel.
5. Xóa index và references khi record bị evict.
6. Kiểm tra data ownership và các references khác còn giữ backing store hay không.

### 7.2. Số lượng entry là một metric hữu ích nhưng chưa đủ

`requestPayloads.size` tăng cùng request count là tín hiệu rõ. Nhưng ngay cả Map có đúng 100 entries, mỗi entry giữ 16 MiB backing buffer thì tải retained vẫn lớn.

Phải đo **size của backing data thực sự giữ sống**, không chỉ length của view và số key.

## 8. Bẫy view: `subarray` giữ nguyên backing buffer

`subarray` tạo **view chia sẻ buffer**, không sao chép payload:

```typescript
function badExtractMetadata(
  input: Uint8Array
): Uint8Array {
  return input.subarray(128, 256);
}
```

Nếu `input` trỏ vào vùng 16 MiB, view 128 byte vẫn có tham chiếu tới cùng `ArrayBuffer`. Việc giữ view có thể ngăn backing buffer 16 MiB trở thành garbage.

### 8.1. Sửa bằng bản sao sở hữu riêng

```typescript
function extractOwnedMetadata(
  input: Uint8Array
): Uint8Array {
  if (input.length < 256) {
    throw new RangeError("Payload quá ngắn");
  }

  // Tạo Uint8Array sở hữu một backing buffer riêng, kể cả khi
  // input thực tế là Node.js Buffer (có slice semantics khác).
  return Uint8Array.from(input.subarray(128, 256));
}
```

So sánh:

```typescript
const big = new Uint8Array(16 * 1024 * 1024);
big[128] = 42;

const borrowed = big.subarray(128, 256);
const owned = big.slice(128, 256);

big[128] = 99;

console.log(borrowed[0]); // 99: cùng backing store.
console.log(owned[0]);    // 42: independent copy.
```

**Chú ý:** `Uint8Array.prototype.slice` sao chép; `Uint8Array.prototype.subarray` chia sẻ. Với Node.js `Buffer`, cách xử lý view/slice có semantics của Node/Buffer riêng và cần kiểm tra theo API cụ thể; **đừng suy từ tên phương thức giống nhau rằng mọi loại buffer đều copy**. Muốn một bản sao rõ ràng có thể dùng `Uint8Array.from(view)` hoặc `Buffer.from(view)` theo API và phiên bản đã được kiểm tra.

### 8.2. Byte length của view không phản ánh retained backing bytes

`borrowed.byteLength === 128` không có nghĩa cache entry chỉ khiến 128 byte còn sống. Nó có thể giữ backing store 16 MiB.

Do vậy, một cache “giới hạn tổng `view.byteLength`” vẫn có thể lệch nghiêm trọng nếu mỗi view giữ một buffer lớn khác nhau. **Chuẩn hóa thành owned copies trước khi nhận vào cache** giúp kiểm soát memory budget theo data mà cache thực sự sở hữu.

### 8.3. Chia sẻ view không luôn sai

Trong một kernel nóng, tránh copy có thể rất quan trọng. Shared view là lựa chọn hợp lý nếu:

- Owner của backing buffer sống đủ lâu theo thiết kế.
- Không giữ view vượt lifetime owner.
- Có quy tắc alias/mutation rõ.
- Consumer không giữ cả pool lớn ngoài dự kiến.
- Việc sở hữu chung được tính vào budget và cleanup.

**Zero-copy là một tradeoff về lifetime và ownership**, không phải bằng chứng không thể leak.

## 9. Cache có ngân sách byte và ownership tường minh

Một cache tốt không cần dùng weak references để “cầu may GC”. Nó có thể triển khai **strong references với giới hạn cứng và eviction**.

### 9.1. LRU theo ngân sách byte

Ví dụ TypeScript, cache chỉ nhận `Uint8Array` và tự sở hữu bản copy:

```typescript
class ByteBudgetCache {
  private readonly entries = new Map<string, Uint8Array>();
  private bytes = 0;

  constructor(private readonly maxBytes: number) {
    if (
      !Number.isSafeInteger(maxBytes) ||
      maxBytes < 0
    ) {
      throw new RangeError("maxBytes không hợp lệ");
    }
  }

  get size(): number {
    return this.entries.size;
  }

  get usedBytes(): number {
    return this.bytes;
  }

  set(key: string, payload: Uint8Array): boolean {
    if (typeof key !== "string") {
      throw new TypeError("key phải là string");
    }

    // Kiểm tra trước khi copy để tránh cấp phát vô ích.
    if (payload.byteLength > this.maxBytes) {
      return false;
    }
    // Tạo plain Uint8Array owned copy, kể cả với Buffer input.
    const copy = Uint8Array.from(payload);

    const old = this.entries.get(key);
    if (old !== undefined) {
      this.bytes -= old.byteLength;
      this.entries.delete(key);
    }

    while (
      this.bytes + copy.byteLength > this.maxBytes
    ) {
      const oldest = this.entries.keys().next().value
        as string | undefined;

      if (oldest === undefined) break;
      this.delete(oldest);
    }

    this.entries.set(key, copy);
    this.bytes += copy.byteLength;
    return true;
  }

  get(key: string): Uint8Array | undefined {
    const value = this.entries.get(key);
    if (value === undefined) return undefined;

    // Refresh recency.
    this.entries.delete(key);
    this.entries.set(key, value);

    // Consumer không nhận alias mutable của cached bytes.
    return value.slice();
  }

  delete(key: string): boolean {
    const value = this.entries.get(key);
    if (value === undefined) return false;

    this.entries.delete(key);
    this.bytes -= value.byteLength;
    return true;
  }

  clear(): void {
    this.entries.clear();
    this.bytes = 0;
  }
}
```

Ví dụ:

```typescript
const cache = new ByteBudgetCache(1024);

const input = new Uint8Array(16 * 1024 * 1024);
input[128] = 7;

cache.set("req-1", input.subarray(128, 256));
console.log(cache.size);      // 1
console.log(cache.usedBytes); // 128, vì set đã copy.
```

**Bảo đảm chính của ví dụ:**

- Mọi entry trong cache có **owned copy** tách khỏi backing buffer của caller.
- `get` cũng trả copy, tránh alias mutable làm thay đổi nội dung cache.
- `usedBytes <= maxBytes` cho byte payload được cache sở hữu.
- Xóa entry giảm references từ cache đến dữ liệu.
- LRU thực hiện bằng thứ tự chèn của `Map`, theo các lần `get`/`set`.

**Những điều ví dụ chưa bảo đảm:** TTL, memory budget cho keys/Map metadata/objects, giới hạn số entries rỗng, pressure do số concurrent cache objects, sync giữa workers, encryption/PII retention policy hay thời điểm RSS giảm. Một cache production nên có cả **entry count limit**, TTL hoặc giới hạn key space và metrics hit/eviction phù hợp.

### 9.2. Không có TTL vẫn có thể bounded, nhưng stale data còn nguy hiểm

Giới hạn bytes ngăn payload tăng vô hạn trong ví dụ, nhưng entry có thể sống suốt đời nếu traffic thấp và không có TTL. Với dữ liệu nhạy cảm hoặc dữ liệu thay đổi theo thời gian, cần expiration/invalidation theo contract, không chỉ giới hạn kích thước.

### 9.3. Kiểm tra khi thay entry đã có khóa

Nếu cập nhật `key`, code trừ byte count của entry cũ trước khi lưu copy mới. Không được quên bước này, vì metric `usedBytes` và eviction logic sẽ sai dù GC vẫn giữ đúng đối tượng runtime.

## 10. Một đường root khác: event listener giữ closure

Một listener được đăng ký trên một emitter sống lâu có thể giữ closure, và closure có thể giữ dữ liệu request.

```typescript
import { EventEmitter } from "node:events";

function attachExpensiveListener(
  bus: EventEmitter,
  payload: Uint8Array
): () => void {
  const onTick = () => {
    if (payload.length > 0 && payload[0] === 255) {
      // Ví dụ dùng payload trong callback.
      console.log("Marker matched");
    }
  };

  bus.on("tick", onTick);

  // Caller phải gọi disposer đúng lifetime.
  return () => {
    bus.off("tick", onTick);
  };
}
```

Nếu `bus` là singleton, mỗi request gọi `attachExpensiveListener` nhưng không gọi disposer, number of listeners tăng theo requests, có thể giữ các payloads cũ.

```text
Long-lived EventEmitter
  → listener list
  → callback closure
  → captured payload
  → backing buffer
```

### 10.1. Dọn bằng lifecycle rõ

```typescript
const bus = new EventEmitter();

const dispose = attachExpensiveListener(
  bus,
  new Uint8Array(1024)
);

console.log(bus.listenerCount("tick")); // 1

dispose();

console.log(bus.listenerCount("tick")); // 0
```

Đoạn này minh họa **cleanup observable**. Listener count bằng 0 chứng minh emitter không còn giữ callback qua event ấy; nó **không chứng minh** mọi reference khác tới payload đã biến mất.

### 10.2. `once` không luôn giải quyết lifetime

`bus.once("tick",handler)` tự tháo callback sau khi event phát. Nhưng nếu event **không bao giờ phát**, listener có thể vẫn nằm trong registry. Cần cancellation/timeout/teardown, không chỉ đợi một sự kiện giả định chắc chắn đến.

### 10.3. Closure retention phải đo theo engine thật

V8 có thể tối ưu hóa việc capture các biến không được dùng. Đừng tin rằng “mọi local variable trong cùng scope đều bị giữ mãi”. Khi phân tích closure, xem **đúng captured bindings trong heap snapshot** và đường root thật. Ví dụ `onTick` cố ý đọc `payload` để có một reference có ý nghĩa.

## 11. Timer, Promise và tác vụ chờ giữ dữ liệu sống

Một đoạn code bắt đầu polling rồi quên kết thúc có thể giữ payload/context qua callback.

```typescript
function startPolling(
  getStatus: () => Promise<void>,
  intervalMs: number
): () => void {
  if (
    !Number.isFinite(intervalMs) ||
    intervalMs < 1
  ) {
    throw new RangeError("intervalMs");
  }

  const handle = setInterval(() => {
    void getStatus().catch(error => {
      // Ghi mã lỗi tối thiểu, không log raw request payload.
      console.error("Polling failed:", error);
    });
  }, intervalMs);

  return () => clearInterval(handle);
}
```

Caller phải cất và gọi disposer khi operation kết thúc.

### 11.1. Dọn timer không tự hủy tác vụ đang chạy

`clearInterval(handle)` ngăn lịch tick tiếp theo, nhưng một `getStatus()` đã chạy có thể còn pending và giữ captured state. Nếu cần hủy I/O thật, dùng `AbortController`/cancellation API được component đó hỗ trợ, chờ hoặc giới hạn số in-flight tasks và xử lý kết quả đến trễ theo version.

### 11.2. Unresolved Promise không tự đồng nghĩa memory leak

Một Promise đang chờ **không nhất thiết** giữ dữ liệu mãi nếu nó không còn reachable từ root và runtime không giữ các tài nguyên liên quan. Cần tìm **đường giữ sống thực tế**: active network request, callback registry, queue, timer, pending tasks... Không suy nguyên nhân chỉ từ chữ “Promise” trên một histogram.

### 11.3. Một queue backlog cũng là bộ giữ sống

```text
Root
  → executor/worker queue
  → queued task
  → captured request payload
```

Nếu producer tạo 10.000 tasks/s nhưng consumer chỉ xử lý 5.000 tasks/s, pending queue có thể tăng không giới hạn. Đây có thể là **overload/backpressure failure** hơn là một “lỗi quên delete” đơn giản.

Cần queue capacity, reject/drop/retry policy có kiểm soát, metrics backlog và cancellation theo domain; không tăng số worker vô điều kiện nếu bottleneck là database/storage.

## 12. `WeakMap`, `WeakRef` và `FinalizationRegistry`: dùng đúng ngữ nghĩa

`WeakMap` có thể phù hợp để gắn metadata phụ theo **object key** mà không muốn chính metadata registry giữ key sống vô hạn.

```typescript
const metadata = new WeakMap<
  object,
  Readonly<{ lastSeen: number }>
>();

function annotate(
  target: object,
  lastSeen: number
): void {
  metadata.set(target, { lastSeen });
}
```

Nếu target không còn reachable qua những strong references khác, weak-key semantics cho phép thông tin đi theo key không giữ key sống chỉ vì registry này.

### 12.1. Giới hạn

- `WeakMap` chỉ nhận object/non-registered-symbol keys theo semantics JavaScript hiện đại; không thể dùng nó làm cache tra cứu theo arbitrary request ID string.
- Không thể enumerate size/keys của WeakMap như Map thông thường.
- Weak keys không cho một TTL hay eviction callback xác định.
- Một value có references tới những object khác vẫn cần xét graph GC/ephemeron semantics; không dựa vào suy luận “weak nghĩa là mọi thứ tự sạch”.
- `WeakRef.deref()` có thể trả `undefined`, nhưng **khi nào target bị GC** là không xác định.
- `FinalizationRegistry` không được dùng làm nền tảng cho logic correctness, đóng file/socket, release lock hay kiểm soát ngân sách bộ nhớ.

### 12.2. Quy tắc lựa chọn

**Nếu dữ liệu có lifetime nghiệp vụ xác định**, dùng explicit cleanup/`delete`/`close`/`dispose` và budget. Weak references chỉ là công cụ bổ sung cho một số trường hợp, không thay hợp đồng ownership.

## 13. Java: static registry giữ dữ liệu lâu hơn nghiệp vụ

Java có GC, nhưng strong reference từ một registry tĩnh có thể giữ object graph sống lâu.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class RequestRegistry {
    private static final Map<String, byte[]> HISTORY =
        new ConcurrentHashMap<>();

    private RequestRegistry() {}

    public static void store(
        String requestId,
        byte[] payload
    ) {
        HISTORY.put(requestId, payload);
    }

    public static int entryCount() {
        return HISTORY.size();
    }
}
```

Nếu mỗi request ID là duy nhất và không evict, cả `Map` và `byte[]` có thể tăng theo số request.

```text
Reachable class/classloader
  → static HISTORY
  → ConcurrentHashMap entries
  → byte[] payload
```

### 13.1. Giải pháp

- Không cache raw payload nếu chỉ cần summary.
- Thiết kế bounded cache theo byte/entries/time.
- Xóa session/request khi kết thúc lifetime.
- Nếu cache thực sự cần sống lâu, theo dõi hit rate/eviction/occupancy.
- Đối soát dữ liệu request với privacy retention policies.
- Tránh biến mọi static registry thành “chỗ bỏ dữ liệu tạm”.

**Đừng chẩn đoán “static field chính là GC root” theo nghĩa tuyệt đối**. Thông thường root path đi qua các cấu trúc runtime/classloader/class đang sống rồi tới static field; tool có thể hiển thị khác nhau.

## 14. Java `ThreadLocal` và thread pool

`ThreadLocal` giữ dữ liệu theo thread. Trong một thread pool, thread sống qua nhiều request. Nếu request set một context và không remove, context có thể sống cùng worker thread lâu hơn request.

```java
public final class RequestContextScope {
    private static final ThreadLocal<byte[]> SCRATCH =
        new ThreadLocal<>();

    private RequestContextScope() {}

    public static void process(byte[] payload) {
        SCRATCH.set(payload);
        try {
            doWork();
        } finally {
            // Dọn cả khi ném exception.
            SCRATCH.remove();
        }
    }

    private static void doWork() {
        byte[] current = SCRATCH.get();
        if (current == null) {
            throw new IllegalStateException(
                "Thiếu request context"
            );
        }
        // Logic xử lý minh họa.
    }
}
```

### 14.1. Vì sao `finally` quan trọng?

Nếu code chỉ gọi `remove()` sau `doWork()`:

```java
SCRATCH.set(payload);
doWork();
SCRATCH.remove(); // Bị bỏ qua nếu doWork() throw.
```

thì exception có thể để payload sống tới lần task tiếp theo hoặc tới lúc thread chết. Thread pool thường tồn tại lâu, nên đây là leak theo lifetime request.

### 14.2. Không phải mọi ThreadLocal đều cần remove ngay

Có thể có các thread-local buffers **cố ý tái sử dụng** để giảm allocation, nhưng cần giới hạn dung lượng, eviction/trim và không chứa dữ liệu request nhạy cảm quá lifetime. Một thread-local buffer lớn bằng max request từng gặp có thể tạo memory floor cao trên mỗi worker.

### 14.3. ThreadLocal weak keys không làm mọi value tự biến mất

Trong một số triển khai JVM, cơ chế table của ThreadLocal có weak keys nhưng values có thể tiếp tục được giữ cho tới khi entries được dọn; không dựa vào “key weak” để thay `remove` khi thread sống lâu. Hành vi cụ thể phụ thuộc JVM/version.

## 15. Java executor queues, classloader và native memory

Có ba nhóm khác cần phân biệt bằng đường root và vùng memory:

### 15.1. Executor queue

```java
// Mô hình khái niệm:
Runnable task = () -> process(largePayload);
executor.execute(task);
```

Nếu queue không bounded và người sản xuất submit nhanh hơn worker xử lý, các `Runnable` xếp hàng có thể giữ `largePayload` lâu dài.

Hãy đo queue depth, enqueue/dequeue rates, rejection/timeout policy và retained sizes. Dùng executor bounded khi phù hợp; không giả định mọi `ThreadPoolExecutor` mặc định có queue hữu hạn.

### 15.2. Classloader leaks

Một ứng dụng dùng plugin/redeploy classloaders có thể không giải phóng loader cũ khi:

- Thread tạo bởi plugin không kết thúc.
- Static registry ở lớp sống lâu giữ classes/instances của plugin.
- Listener hoặc global service registry còn trỏ đến plugin.
- Thread context classloader trỏ tới loader cũ.

Một classloader giữ sống class metadata và object graphs liên quan có thể làm memory tiếp tục tăng qua nhiều lần reload. Cần tìm **GC root → ... → old classloader**, không chỉ đếm số class trong histogram.

### 15.3. Direct/off-heap buffers

`ByteBuffer.allocateDirect(...)` có payload bên ngoài Java heap được GC quản lý/thu hồi gián tiếp theo lifetime và cơ chế runtime. Một Java heap histogram có thể thấy wrapper nhỏ mà không phản ánh đầy đủ bytes native giữ phía sau.

Nếu RSS/native memory tăng nhưng Java heap live set tương đối ổn, cần xem direct buffer metrics, Native Memory Tracking (khi có bật) và các native allocations khác. **NMT có phạm vi theo dõi của HotSpot**, không phải bộ đo toàn bộ native allocations của mọi thư viện third-party.

Không dùng heap dump alone để phủ nhận rò rỉ direct/offheap/native data.

## 16. DOP, SoA và ECS: dữ liệu giữ sống bằng index và chunk

Một hệ data-oriented thường dùng dense arrays, component chunks, ID maps, sparse sets và caches. Các cấu trúc này giảm overhead object trong hot loop, nhưng có những **đường giữ sống khó thấy nếu chỉ đọc code domain**.

### 16.1. ID index và component ownership

```text
World
  → archetype registry
  → chunk array
  → Position/Velocity component columns
  → optional per-entity reference fields

World
  → entityIdToLocation mapping
  → {archetype, chunk, row, generation}
```

Khi entity bị despawn:

1. Đánh dấu handle/generation không còn hợp lệ.
2. Loại bỏ hoặc tái sử dụng row theo quy tắc storage.
3. Cập nhật mapping khi swap-and-pop.
4. Xóa component fields có chứa references tới object ngoài.
5. Dọn secondary indices/event subscriptions/timers gắn với entity.
6. Không để snapshot/debugger giữ chunk cũ vô hạn.

### 16.2. Typed arrays không có nghĩa không có leak

`Float32Array` chỉ chứa số, nên không giữ object bằng từng element. Nhưng **view giữ backing buffer**, và một registry có thể giữ view/chunk lâu hơn lifetime dự kiến.

Nếu system tạo chunk mới khi entity chuyển archetype nhưng giữ chunk cũ trong danh sách `retiredChunks` không giới hạn, memory vẫn tăng. Nếu component column là array of object references, các ô không được xóa có thể giữ toàn bộ graphs.

### 16.3. Swap-and-pop và stale references

Giả sử:

```text
Chunk rows: [E1, E2, E3, E4]
Remove E2
After:      [E1, E4, E3]
```

Nếu `entityLocation[E4]` vẫn ghi row 3, một system có thể đọc nhầm hoặc tiếp tục giữ reference đến cột/row cũ. Nếu code lưu `rowIndex` vào một cache sống lâu, nó có thể ghim cả chunk hoặc tạo lỗi identity.

DOP tách **entity ID ổn định** khỏi **vị trí lưu có thể đổi**. Khi structural changes xảy ra, mọi mapping liên quan phải được cập nhật qua một barrier/phase có owner rõ.

## 17. Object pools và high-water retention

Object pool hoặc array pool giữ memory lại để tái sử dụng. Điều đó có thể hợp lý khi allocation hot, nhưng cũng có thể trở thành **unbounded retention**.

Ví dụ:

```text
Frame 1: cần 10 chunks
Frame 2: cần 100 chunks
Frame 3..N: chỉ cần 10 chunks
Pool vẫn giữ 100 chunks mãi.
```

Một pool có thể giữ “high-water mark” của workload, gây memory floor cao. Đây có thể là chính sách pool chủ ý hoặc một lỗi thiếu trim, tùy memory budget và nhu cầu tái sử dụng.

### 17.1. Pool phải có hợp đồng

- Max pooled bytes/chunks.
- Idle TTL và trim threshold.
- Phân nhóm buffer theo capacity/size class.
- Zero/clear dữ liệu nhạy cảm trước reuse khi yêu cầu.
- Không trả cùng mutable buffer cho hai consumers cùng lúc.
- Tracking số borrowed và returned.
- Leak detection cho buffers mượn nhưng không trả.
- Policy khi quá budget hoặc workload burst.

### 17.2. Một view nhỏ có thể ghim một slab lớn

Node.js Buffer pools, custom slab allocators hoặc memory arenas có thể cho nhiều slices trỏ chung một slab. Một reference còn sống tới view trong slab có thể khiến toàn bộ backing allocation chưa được giải phóng.

**Kết luận bằng đường ownership thực**, không chỉ bằng `slice.length`, đặc biệt khi memory accounting hiển thị slab/backing ở một node khác.

## 18. Vì sao chỉ nhìn histogram không đủ?

Heap histogram có thể cho thấy:

```text
Class/Type              Count       Shallow bytes
Uint8Array               10000         nhỏ
Map                       1500         nhỏ
ArrayBuffer               10000         rất lớn
String                    50000         ...
```

Nó gợi ý **vật gì đang tồn tại**, nhưng chưa nói **ai đang giữ chúng**.

Nếu 10.000 `ArrayBuffer` đang sống, có thể do:

- Response đang được xử lý hợp lệ.
- Bounded cache trong giai đoạn fill.
- Listener leak.
- Long-lived snapshots.
- Active stream queue chưa thoát.
- Debug tools/heap snapshot giữ references khi profile.
- Unbounded reusable pool.

Cần đi từ **đối tượng tăng trưởng** tới **retaining paths** và **dominator tree**, sau đó đối chiếu lifetime logic.

### 18.1. Một retaining path là bằng chứng, không phải kết luận đủ

Giả sử profiler hiển thị:

```text
root
 → Application
 → reports
 → ReportSession
 → buffer
```

Nếu `ReportSession` vẫn active và hợp đồng yêu cầu giữ buffer, đó có thể là memory sử dụng hợp lệ. Nếu session đã kết thúc từ 3 giờ trước nhưng chưa được xóa khỏi registry, mới có bằng chứng leak logic.

**Đường reference trả lời “vì sao GC còn giữ”; hợp đồng vòng đời trả lời “có nên giữ hay không”.**

## 19. Chẩn đoán có hệ thống: từ triệu chứng tới một owner cụ thể

Một quy trình tốt không bắt đầu bằng “tăng RAM/GC” hoặc “thêm WeakRef”.

```mermaid
flowchart TD
    A["Memory tăng theo thời gian"] --> B["Xác định heap/external/native/RSS"]
    B --> C["Gắn mốc workload: request, batch, entity lifecycle"]
    C --> D["Tạo baseline rồi lặp cùng workload"]
    D --> E["So live set, count, cache/queue metrics"]
    E --> F{"Đối tượng nào tăng liên tục?"}
    F -->|Không| G["Kiểm tra warm-up, fragmentation, backlog, cache plateau"]
    F -->|Có| H["Heap snapshot / object graph / dominator"]
    H --> I["Root → ... → object, kiểm tra mọi đường strong"]
    I --> J["Đối chiếu owner/lifetime"]
    J --> K["Sửa cleanup/budget/ownership"]
    K --> L["Regression test + profile trên workload cũ"]
```

### 19.1. Tiêu chí cho mỗi bước

1. **Triệu chứng:** p95 RSS, OOM, GC overhead hay tăng latency?
2. **Miền memory:** heap, native, external, direct hoặc file mapping?
3. **Mốc workload:** sau 10.000 requests? sau 500 spawn/despawn cycles?
4. **Dữ liệu nghi vấn:** object type nào tăng theo số request, không plateau?
5. **Root path:** registry nào đang giữ graph, còn đường thứ hai không?
6. **Lifetime:** object đáng lẽ được dispose lúc nào?
7. **Sửa:** thay đổi nhỏ nhất nào phá các reference sai?
8. **Chứng minh:** sau cleanup, số entries, roots và live retained memory có ổn định không?
9. **Hồi quy:** workload cũ còn chạy nhanh, đúng, không làm mất dữ liệu hợp lệ không?

Đây là phương pháp biến một “đoán có leak” thành **giả thuyết có thể bác bỏ**.

## 20. Tạo thí nghiệm có kiểm soát trước khi mở heap dump

Một heap dump lớn có thể chứa hàng triệu objects, tốn thời gian phân tích và mang dữ liệu nhạy cảm. Trước tiên, nên có một **thí nghiệm tái lập** nhỏ để thu hẹp giả thuyết.

### 20.1. Chu trình thử một leak nghi vấn

```text
Pha A — baseline:
  khởi động process, warm-up hành vi cần đo
  ghi request count, cache entries, pending jobs, heap/external/RSS

Pha B — tạo dữ liệu:
  lặp N requests / events / ECS operations
  dùng seed và payload sizes có công bố

Pha C — hoàn tất lifetime:
  chờ toàn bộ requests kết thúc
  đóng listeners/timers, release borrowed buffers
  xóa các contexts mà contract yêu cầu

Pha D — quan sát:
  lấy metrics sau pha ổn định và các chu kỳ GC tự nhiên
  chụp heap snapshot nếu được phép và cần thiết
  kiểm tra retained paths của đối tượng nghi vấn

Pha E — lặp:
  chạy lại cùng workload/cùng mức concurrency
  so baseline hậu cleanup theo từng chu kỳ
```

Không cần đo quá chi tiết cho mọi request. Quan sát **theo pha** giúp phân biệt dữ liệu transient đang được dùng với dữ liệu đáng lẽ hết vòng đời.

### 20.2. Điều kiện giữ nguyên để so sánh

- Cùng input seed và kích thước payload.
- Cùng số concurrent requests và tốc độ arrival.
- Cùng runtime/build/config/GC, giới hạn heap và cache policy.
- Cùng mốc “hoàn tất” thật sự, không so một process vừa khởi động với process đang xử lý dở.
- Cùng số bước ECS spawn/despawn hoặc snapshot cycles.
- Không chạy profiler nặng ở chỉ một phương án nếu muốn so performance.

### 20.3. Bằng chứng mạnh hơn một con số

Một dấu hiệu đáng điều tra:

```text
After N requests:
  Map.size = N
  each entry references a 16 MiB payload
  all requests marked completed
  heap snapshot root path:
      Application -> Map -> entry -> payload -> buffer
```

Bằng chứng gồm **tăng trưởng theo workload**, **đường giữ sống cụ thể** và **mâu thuẫn với lifetime contract**. Nó mạnh hơn nhận xét “RSS trông có vẻ tăng”.

## 21. Node.js/Chrome DevTools: điều tra retaining paths

Với ứng dụng Node.js/V8, có thể dùng heap snapshot và công cụ như Chrome DevTools Memory panel hoặc profiler tương thích, tùy môi trường.

### 21.1. Quy trình đọc heap snapshot

1. Tạo baseline ở một mốc runtime tương đối ổn định.
2. Chạy số request hoặc operations đủ để khuếch đại lỗi.
3. Hoàn tất những tác vụ hợp lệ; ghi cache/queue/listener counts.
4. Chụp snapshot ở mốc tương đương.
5. Dùng **comparison/diff** để tìm object types/instances tăng.
6. Chọn một instance nghi vấn, xem **Retainers / Retaining Path**.
7. Xem **Dominator tree/retained sizes** và các root paths khác.
8. Đối chiếu code owner và lifecycle.
9. Sửa cleanup, chạy lại cùng workload rồi so.

Các tên tab/trường có thể khác theo phiên bản DevTools, nên quan trọng là **nguyên tắc phân tích**, không phải vị trí nút UI cố định.

### 21.2. Chụp snapshot có tác động lớn

Trong Node.js có API tạo snapshot ở một số môi trường:

```typescript
import { writeHeapSnapshot } from "node:v8";

// Chỉ chạy trong quy trình chẩn đoán được phê duyệt.
// Đây là ví dụ cú pháp, KHÔNG được bài học tự thực thi.
const outputPath = writeHeapSnapshot();
console.log("Snapshot path:", outputPath);
```

**Cảnh báo vận hành:**

- Heap snapshot có thể tạm dừng xử lý và dùng thêm nhiều memory, có nguy cơ gây OOM trên tiến trình đã sát giới hạn.
- Tệp snapshot có thể chứa strings, tokens, PII và nội dung dữ liệu ứng dụng.
- Không mở inspector debug port công khai trên network không tin cậy.
- Có thể cần dùng staging/replica hoặc một process tái lập lỗi thay vì tác động trực tiếp production.
- Phải có quyền lưu, thời hạn giữ, mã hóa và xóa theo chính sách.

### 21.3. Allocation timeline và heap snapshot trả lời khác nhau

- **Allocation profiling**: code nào tạo nhiều object? Cần để giảm allocation churn/GC.
- **Heap snapshot**: object nào còn sống ở mốc chụp? Ai giữ nó? Cần cho retained paths.
- **Memory timeline**: bộ nhớ biến đổi ra sao theo thời gian và workload?
- **GC telemetry**: heap có thu hồi được không, thời gian pause/old-gen pressure ra sao?

Một hàm cấp phát nhiều có thể không leak vì objects chết nhanh. Một registry cấp phát rất ít nhưng **giữ mọi object đã nhận** lại là nguyên nhân leak lớn.

## 22. Java/HotSpot: heap dump, JFR, MAT và native metrics

Với Java, công cụ có thể bao gồm Java Flight Recorder (JFR), Java Mission Control (JMC), heap dump, Eclipse Memory Analyzer (MAT) và các chức năng dòng lệnh của JDK phù hợp.

### 22.1. Heap dump và retained graph

Ví dụ cú pháp thường thấy trên hệ hỗ trợ `jcmd`:

```text
jcmd <pid> GC.heap_dump <secure-output-file.hprof>
```

Đây là **lệnh minh họa**, không phải chỉ dẫn chạy tùy tiện trên production. Tên option/hành vi/độ trễ có thể thay đổi theo JDK và tình trạng tiến trình. Heap dump có thể gây safepoint/pause, I/O rất lớn, thiếu dung lượng disk và chứa dữ liệu nhạy cảm.

Trong MAT, hãy phân tích:

- Histogram theo class.
- Dominator tree.
- Paths to GC roots.
- Suspect reports (cần xác minh thủ công).
- Retained heap và classloader references.
- Những instances đang bị giữ từ thread, static registries hoặc queues.

### 22.2. JFR và allocation sampling

JFR hỗ trợ quan sát allocation, GC, thread, locks và nhiều sự kiện runtime theo cấu hình. Nó hữu ích khi heap tăng cùng workload nhưng chưa biết **đường code nào tạo ra các object**.

Allocation profiling giúp chỉ ra nơi tạo; heap dump mới thích hợp hơn để hỏi **vì sao instance cụ thể chưa chết**.

### 22.3. Native Memory Tracking

Ví dụ thao tác quan sát khi HotSpot đã bật Native Memory Tracking (NMT) thích hợp:

```text
jcmd <pid> VM.native_memory summary
```

NMT có overhead và phạm vi theo dõi riêng, cần cấu hình trước theo môi trường. Nó không phải phép chứng minh rằng mọi memory cấp bởi native library hoặc mmap đều được tính đủ.

### 22.4. So Java heap với RSS

Nếu heap live set khoảng như cũ nhưng RSS tăng, cần tìm direct buffers, native allocations, thread stacks, code cache, memory mapped pages và allocator behavior. Nếu heap live set tăng, heap dump/retained graphs thường là đường điều tra trực tiếp hơn.

**Không dùng một snapshot heap để chẩn đoán tất cả các vùng memory của process.**

## 23. Cách so hai heap snapshots mà không tự đánh lừa mình

Giả sử hai snapshot A và B:

```text
A: process đã warm-up, workload #1 đã hoàn tất
B: process đã warm-up, workload #2 tương đương đã hoàn tất
```

Ta có thể so:

- Class/type nào tăng số instance?
- Retained sizes do owner nào tăng?
- Những instances từ A còn tồn tại ở B không?
- Root path có tập trung vào một registry hoặc queue không?
- Số sessions/jobs còn active theo metrics có hợp lý không?
- Native/external memory có thay đổi tương ứng không?

### 23.1. Vì sao diff instance count có thể gây hiểu nhầm?

Hai snapshots có thể khác do:

- Thời điểm GC.
- Warm-up/JIT/runtime internals.
- Profile tooling hoặc source maps.
- Một request hợp lệ vẫn đang chạy trong B.
- Cache chủ ý đang fill đến mức ổn định.
- Scheduler/queue đang trải qua burst.

Bởi vậy cần so ở **cùng pha workload và cùng mức hoàn tất**, tốt nhất có nhiều chu kỳ thay vì một cặp snapshots bất kỳ.

### 23.2. Snapshot chính nó cũng ảnh hưởng process

Việc tạo snapshot có thể khiến runtime chạy GC, materialize metadata và tăng tải bộ nhớ. Không coi snapshot là phép quan sát hoàn toàn không can thiệp. Nếu xem objects trong debugger/REPL, những biến hoặc handle debug có thể cũng kéo dài lifetime tạm thời; nên xác nhận trong quy trình đo độc lập.

### 23.3. Một cách đặt ngưỡng nghiệm thu hợp lý

Không đặt yêu cầu “heapUsed phải giảm đúng 0 sau mọi request”. Thay vào đó:

```text
After each completed workload cycle:
- pendingRequests = 0
- activeListenersForCycle = 0
- borrowedBuffersOutstanding = 0
- cacheEntries <= configuredMaxEntries
- cachePayloadBytes <= configuredMaxBytes
- no monotonic growth in same-class retained objects over many cycles
```

Các metric ownership/counters cho kết quả **xác định** hơn việc bắt GC chạy chính xác vào một thời điểm. Quan sát heap bổ sung để phát hiện những reference không được instrument.

## 24. Không chỉ tìm đường ngắn nhất tới GC root

Một profiler có thể cung cấp “shortest path to GC root”, nhưng đường ngắn nhất **không phải đường duy nhất**.

```text
GC Root
  ├─ Cache Map → payload
  ├─ Listener list → closure → payload
  └─ Task queue → runnable → payload
```

Xóa cache entry vẫn để lại hai đường giữ sống. Nếu chỉ dựa vào path đầu tiên, ta có thể sửa nửa lỗi và vẫn thấy memory tăng.

### 24.1. Phân tích theo owner

Hỏi:

1. Đường nào thuộc **owner chính** của dữ liệu?
2. Đường nào chỉ là **derived index/secondary cache**?
3. Đường nào là **subscription hoặc asynchronous task**?
4. Có reference nào từ **pool/snapshot/debugger** không?
5. Khi owner kết thúc, những nơi nào cần cleanup?
6. Cơ chế cleanup có atomic/ordered với các worker đang chạy không?

### 24.2. Chọn node có retained size lớn cần xem dependency

Một node có retained size lớn trong snapshot có thể chỉ là một điểm chung của nhiều objects hợp lệ. Thay vì tùy tiện xóa node đó, cần xem nó giữ **loại dữ liệu nào**, tại sao và có thể điều chỉnh lifetime mà không phá chức năng không.

### 24.3. Edge loại weak/native phải hiểu theo tool

Một heap graph profiler có thể đánh dấu internal/weak edges hoặc ephemeron behavior. Không giả định mọi arrow trong hình đều là strong reference theo semantics của language, hay mọi native-memory reference đều được biểu diễn đầy đủ.

## 25. Allocation churn, GC pressure và retention leak khác nhau

Một service có thể:

- Cấp phát 5 GB object tạm mỗi phút.
- Chỉ giữ 100 MB live objects.
- GC nhiều, CPU bị chiếm, nhưng không leak.

Một service khác có thể:

- Cấp phát mới 50 MB/phút.
- Giữ thêm 10 MB sau mỗi phút trong singleton Map.
- Sau vài giờ OOM dù allocation rate có vẻ thấp.

### 25.1. Những metric khác nhau

| Metric | Nêu điều gì | Không tự chứng minh điều gì |
| --- | --- | --- |
| Allocation bytes/s | Cường độ tạo mới object/buffer | Leak |
| Live heap after collections | Xu hướng object còn reachable | Ownership đúng hay sai |
| RSS | Bộ nhớ resident của process | Lỗi ở JS/Java heap |
| External/direct bytes | Dữ liệu ngoài managed heap | Lifetime/GC root cụ thể |
| GC pause/time | Chi phí thu gom | Không tự xác định ai giữ sống |
| Cache entries/bytes | Dữ liệu giữ bởi cache | Có nên giữ hay không |
| Queue depth | Số work units chờ | Vì sao chờ |
| Handles/listeners | Resources được đăng ký | Nội dung retained graph |
| Heap dominator retained size | Nhóm reachable bị một owner chi phối | Phần RAM OS trả ngay |

### 25.2. Cách quyết định hướng điều tra

- **Allocation rate cao, live stable:** xem allocation hotspots, object reuse có giới hạn và GC tuning khi cần.
- **Live tăng theo request count:** xem retained paths, registries, tasks, caches.
- **External tăng trong khi heap stable:** xem ArrayBuffer/direct/offheap/pools.
- **Queue tăng theo arrival rate:** xem backpressure, consumer throughput và task lifetime.
- **RSS cao nhưng retained set đã giảm:** xem allocator/fragmentation, heap sizing và OS accounting.

Không dùng một mẹo tối ưu allocation để “sửa leak” nếu dữ liệu vẫn được giữ sống bởi reference.

## 26. Instrument lifetime: đếm những gì đáng lẽ phải biến mất

Một cách rất mạnh là thêm metrics vào **điểm mở và đóng lifetime**, thay vì liên tục chụp heap nặng.

### 26.1. Bộ đếm scope có invariant

```typescript
class ActiveScopeCounter {
  private active = 0;

  get count(): number {
    return this.active;
  }

  async run<T>(action: () => Promise<T>): Promise<T> {
    this.active++;

    try {
      return await action();
    } finally {
      this.active--;
    }
  }
}
```

Ví dụ:

```typescript
const scopes = new ActiveScopeCounter();

async function handleRequest(
  payload: Uint8Array
): Promise<number> {
  return scopes.run(async () => {
    return extractOwnedMetadata(payload).length;
  });
}
```

Nếu tất cả requests hoàn tất, `scopes.count===0` là invariant xác định. Nhưng nó chỉ đo phạm vi gọi `run`, **không chứng minh mọi listener/Map/snapshot đã được hủy**. Để chứng minh những references đó, đo ở chính registry/pool hoặc kiểm tra retaining graph.

### 26.2. Số lượng resource đang mượn

Một buffer pool có thể theo dõi:

```text
borrowed = 0 lúc bắt đầu
borrowed += 1 khi acquire
borrowed -= 1 khi release
assert borrowed = 0 sau pha hoàn tất
```

Nếu một caller release hai lần, counter có thể âm — phải kiểm tra protocol thay vì chỉ giảm mù quáng. Có thể dùng unique lease IDs/generation tokens và state machine `ACQUIRED→RELEASED` để chặn double release và use-after-release.

### 26.3. Giảm overhead telemetry

Không tạo một bản ghi log khổng lồ cho từng allocation chỉ để theo dõi leak; logging có thể tự gây memory pressure. Dùng counters, histograms có giới hạn cardinality, sampling và process-wide metrics theo pha.

**Không đặt requestId/PII làm label tùy ý của time-series metrics**, vì cardinality có thể tăng vô hạn và nhạy cảm.

## 27. Test deterministic cho bounded cache và owned views

Một unit test tốt có thể kiểm tra:

- Cache không giữ alias tới caller.
- Dữ liệu cache không thể bị sửa qua kết quả `get`.
- Used-bytes không vượt budget.
- Eviction xóa references logic.
- Clear đưa counters về 0.

### 27.1. Kiểm thử TypeScript

```typescript
import { strict as assert } from "node:assert";

function testByteBudgetCache(): void {
  const input = new Uint8Array(16 * 1024 * 1024);
  input[128] = 7;

  const borrowed = input.subarray(128, 256);
  const cache = new ByteBudgetCache(256);

  assert.equal(cache.set("A", borrowed), true);
  assert.equal(cache.size, 1);
  assert.equal(cache.usedBytes, 128);

  const saved = cache.get("A");
  assert.ok(saved);
  assert.equal(saved.byteLength, 128);

  // Bản sao trả về có backing size đúng 128 byte.
  assert.equal(saved.buffer.byteLength, 128);
  assert.notEqual(saved.buffer, input.buffer);

  input[128] = 99;
  assert.equal(cache.get("A")?.[0], 7);

  // Copy trả về không được thay nội dung cache.
  saved[0] = 42;
  assert.equal(cache.get("A")?.[0], 7);

  assert.equal(
    cache.set("B", new Uint8Array(200)),
    true
  );

  // A (128 B) bị đẩy ra để giữ tổng <= 256.
  assert.equal(cache.size, 1);
  assert.equal(cache.get("A"), undefined);
  assert.equal(cache.usedBytes, 200);

  assert.equal(
    cache.set("TooLarge", new Uint8Array(1024)),
    false
  );
  assert.equal(cache.usedBytes, 200);

  cache.clear();
  assert.equal(cache.size, 0);
  assert.equal(cache.usedBytes, 0);
}

testByteBudgetCache();
```

Test này **không cần GC** và kiểm chứng trực tiếp những bất biến mà cache được thiết kế để bảo vệ.

### 27.2. Không overclaim từ test trên

- `cache.clear()` chỉ chứng minh cache không còn tham chiếu tới entries.
- Biến local `input`, `borrowed`, `saved` trong test vẫn giữ buffers tương ứng trong suốt scope/đến khi runtime xác định chúng không còn cần.
- `saved.buffer.byteLength===128` chứng minh bản sao đang giữ một backing buffer nhỏ trong ví dụ, không chứng minh RSS sẽ lập tức giảm 16 MiB.
- Không có TTL/entry count budget trong class demo; kiểm thử thêm nếu production cần.

### 27.3. Regression test sau sửa

Một integration scenario có thể:

1. Sinh 10.000 requests giả định với payload 16 MiB nhưng **không giữ đồng thời 10.000 buffers**; dùng giới hạn concurrency.
2. Mỗi request trích 128-byte metadata.
3. Sau request, chỉ cache metadata theo max bytes/TTL.
4. Kiểm tra `cache.usedBytes` và `cache.size` không vượt policy.
5. Theo dõi memory baseline qua nhiều chu kỳ.
6. Nếu nghi vấn còn leak, xem retaining paths của buffers sau khi request scope kết thúc.

Tránh tạo test tự làm OOM chỉ để chứng minh memory can grow. Dùng payload sizes và số vòng phù hợp môi trường CI.

## 28. Kiểm thử listener và timer cleanup

### 28.1. Listener count là assertion tốt

```typescript
import { EventEmitter } from "node:events";
import { strict as assert } from "node:assert";

function testListenerCleanup(): void {
  const bus = new EventEmitter();

  const stop = attachExpensiveListener(
    bus,
    new Uint8Array(4 * 1024 * 1024)
  );

  assert.equal(bus.listenerCount("tick"), 1);

  stop();

  assert.equal(bus.listenerCount("tick"), 0);
}

testListenerCleanup();
```

Nó chứng minh handler không còn trong listener list của event này. Cần test thêm những đường giữ sống khác nếu cùng request context được cất ở caches hoặc tasks.

### 28.2. Dọn khi lỗi

```typescript
async function withAttachedListener<T>(
  bus: EventEmitter,
  payload: Uint8Array,
  action: () => Promise<T>
): Promise<T> {
  const dispose = attachExpensiveListener(bus, payload);

  try {
    return await action();
  } finally {
    dispose();
  }
}
```

Dùng `finally` bảo đảm cleanup khi `action()` throw hoặc reject. Nhưng nếu caller **không await Promise kết quả** hoặc process bị giết, cần thêm lifecycle/cancellation ở tầng cao hơn. Một callback có thể gọi `dispose` hai lần; Node `off` thông thường sẽ không tìm thấy listener sau lần đầu, nhưng **một resource pool khác có thể không cho phép double release**, nên phải tuân contract tương ứng.

### 28.3. Hủy request với AbortController

```typescript
async function fetchWithTimeout(
  url: string,
  timeoutMs: number
): Promise<Response> {
  if (
    !Number.isFinite(timeoutMs) ||
    timeoutMs <= 0
  ) {
    throw new RangeError("timeoutMs");
  }

  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(),
    timeoutMs
  );

  try {
    return await fetch(url, {
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}
```

Đây là ví dụ hủy fetch ở bước chờ nhận response theo API Fetch. **Cần quản lý response body và lifetime của consumer riêng**: fetch có thể trả Response trước khi body được đọc hết, và timeout trong ví dụ được clear ngay khi nhận headers. Nếu yêu cầu deadline bao phủ cả body streaming, phải quản lý signal/abort cho toàn hoạt động cho tới khi body hoàn tất hoặc bị hủy.

**Một timeout bằng `Promise.race` mà không thật sự abort I/O** có thể chỉ ngừng chờ kết quả ở caller, trong khi tác vụ nền và captured data vẫn tiếp tục sống.

## 29. Kiểm thử GC bằng WeakRef: hữu ích nhưng không deterministic

Có thể dùng `WeakRef` để quan sát liệu một object **có thể** được GC giải phóng trong điều kiện phù hợp, nhưng không nên làm tiêu chí pass/fail phụ thuộc vào một lần GC.

Ví dụ:

```typescript
let sample: object | null = { value: "metadata" };
const ref = new WeakRef(sample);

sample = null;

// Không hợp lệ để assert ngay rằng ref.deref() === undefined.
// GC không có lịch trình bảo đảm cho phép kiểm thử này.
```

### 29.1. Vì sao một test “đợi GC 100 ms” có thể flaky?

- Engine có thể chưa cần GC.
- Object còn được giữ tạm trong một turn/job.
- Optimizer/runtime có những root/handles nội bộ.
- Weak refs có lifetime rules cụ thể trong job.
- `global.gc` chỉ tồn tại khi runtime cho phép và việc gọi nó không bảo đảm mọi memory native/RSS trả về.

Thay vì:

```typescript
// ĐỪNG coi đây là test correctness:
await sleep(100);
assert.equal(ref.deref(), undefined);
```

hãy kiểm chứng những invariant **xác định** như `Map.size===0`, `listenerCount===0`, `borrowed===0`. Sử dụng WeakRef/heap snapshots trong **diagnostic integration tests có khả năng chấp nhận nondeterminism** khi cần, không làm mọi CI run phụ thuộc vào lịch GC.

## 30. Native/off-heap, direct buffer và RSS

Không phải mọi memory leak biểu hiện trong heap-used.

### 30.1. Phân vùng memory của một tiến trình

```text
Process RSS
├── Managed heap (JS objects / Java objects)
├── External / direct / native buffers
├── Thread stacks
├── JIT code / runtime metadata / class metadata
├── Memory-mapped/file-backed resident pages
└── Other native allocator/runtime regions
```

Đây là một sơ đồ khái niệm; số liệu OS/container accounting và chia sẻ pages giữa tiến trình có các chi tiết riêng.

### 30.2. Đường giữ sống qua wrapper nhỏ

Ví dụ JS:

```text
Module Map
  → Uint8Array (small wrapper)
  → large ArrayBuffer backing store
```

Ví dụ Java:

```text
Thread/registry
  → DirectByteBuffer wrapper
  → native allocation
```

Một snapshot chỉ báo shallow heap size nhỏ của wrapper không chứng minh retained native bytes nhỏ.

### 30.3. Khi không thấy root path trong heap dump

Nếu memory nằm trong native library mà managed heap không trực tiếp quản lý hoặc tool không biểu diễn được các allocations, cần dùng:

- Runtime-specific native memory metrics.
- OS process/container RSS/cgroup accounting.
- Native allocators/profilers được phép triển khai.
- Direct buffer pool metrics khi phù hợp.
- Resource counters và explicit close/release instrumentation.
- Log/trace vùng allocation tương ứng.

Một thao tác `close` của file/stream có thể release descriptor/native resources theo API, nhưng GC không phải phương pháp deterministic để đóng những resource này.

### 30.4. Không nhầm leak với fragmentation

RSS có thể giữ nguyên sau khi các object đã free vì allocator không trả pages ngay, có fragmentation hoặc giữ arenas để reuse. Nếu live allocations và resource counters đã plateau/giảm, cần đánh giá allocator behavior trước khi gọi đó là leak.

## 31. Async, concurrency và snapshot lifetime

Khi xử lý nhiều request hoặc ECS systems đồng thời, một dữ liệu có thể được **giữ hợp lệ bởi một reader** trong khi writer muốn giải phóng nó.

### 31.1. Một snapshot có owner và reader count

```text
Mutable state version N
    |
  snapshot() -> immutable version N
    |
    +-- reader A chưa hoàn tất
    +-- reader B chưa hoàn tất
    |
    v
Writer chuyển sang version N+1
    |
    v
Version N phải sống đến khi A và B release
```

Nếu snapshot version N được xóa ngay khi writer commit N+1, readers có thể đọc dữ liệu invalid/dangling trong mô hình native/shared memory. Nếu **không bao giờ xóa version N**, heap tăng theo số phiên bản.

Cần một lifecycle kiểu lease/reference counting/epoch reclamation hoặc garbage collection **với giới hạn số snapshots** phù hợp.

### 31.2. Cancellation cũng phải release snapshot

Một reader bị timeout hoặc hủy giữa chừng vẫn phải release lease trong `finally` hay cơ chế teardown tương ứng. Không để snapshot pin vĩnh viễn vì một task đã fail nhưng chưa báo completion.

### 31.3. Tránh “fix leak” bằng cách xóa shared state khi còn reader

Một phép fix đúng về retention nhưng sai về concurrency có thể làm use-after-release/corrupted output. Mỗi cleanup phải xét:

- Ai đang giữ reference hợp lệ?
- Có barrier/wait cho readers không?
- Có generation/version để ngăn dùng lại handle cũ không?
- Cần atomic transition giữa live/retired/free không?
- Output đang publish theo snapshot nào?

**Leak diagnosis và concurrency correctness phải được kiểm tra cùng nhau**, đặc biệt với custom offheap pools và ECS.

## 32. Hai index giữ cùng một object: cleanup một nơi chưa đủ

Một service thường có:

```text
byId:      Map<id, Session>
byTenant:  Map<tenant, Set<Session>>
pending:   Set<Session>
```

Nếu khi session kết thúc chỉ gọi `byId.delete(id)`, `byTenant` và `pending` vẫn có thể giữ object sống.

### 32.1. Ownership và derived indices

Có thể chọn một **authoritative owner**:

- `byId` là nguồn authoritative.
- `byTenant` chỉ là derived index và phải được cập nhật đồng bộ.
- `pending` giữ những sessions đang có tác vụ chưa hoàn tất, phải xóa khi complete/cancel.
- Mỗi session biết ID/tenant để hủy nhanh theo key.

### 32.2. Xóa mọi đường trong cùng lifecycle

```typescript
type Session = Readonly<{
  id: string;
  tenantId: string;
  payload: Uint8Array;
}>;

class SessionRegistry {
  private readonly byId = new Map<string, Session>();
  private readonly byTenant =
    new Map<string, Set<Session>>();

  add(s: Session): void {
    if (this.byId.has(s.id)) {
      throw new Error("Duplicate session ID");
    }

    this.byId.set(s.id, s);

    let group = this.byTenant.get(s.tenantId);
    if (group === undefined) {
      group = new Set<Session>();
      this.byTenant.set(s.tenantId, group);
    }
    group.add(s);
  }

  delete(id: string): boolean {
    const s = this.byId.get(id);
    if (s === undefined) return false;

    this.byId.delete(id);

    const group = this.byTenant.get(s.tenantId);
    if (group !== undefined) {
      group.delete(s);

      if (group.size === 0) {
        this.byTenant.delete(s.tenantId);
      }
    }

    return true;
  }

  get size(): number {
    return this.byId.size;
  }

  get tenantGroups(): number {
    return this.byTenant.size;
  }
}
```

Trong JavaScript single-threaded access thông thường, phương thức đồng bộ trên đây không có `await` giữa hai index updates. Nhưng nếu có workers/processes chung state qua một backend, cần transactional/locking semantics phù hợp.

**Giới hạn:** Class này không xử lý pending async tasks, TTL, session update/tenant change hoặc ownership của `payload`; muốn bảo đảm cleanup toàn phần cần các index/tác vụ bổ sung hoặc một lifecycle coordinator.

### 32.3. Test cụ thể

```typescript
import { strict as assert } from "node:assert";

const registry = new SessionRegistry();

registry.add({
  id: "S1",
  tenantId: "T1",
  payload: new Uint8Array(100),
});

registry.add({
  id: "S2",
  tenantId: "T1",
  payload: new Uint8Array(200),
});

assert.equal(registry.size, 2);
assert.equal(registry.tenantGroups, 1);

assert.equal(registry.delete("S1"), true);
assert.equal(registry.delete("S2"), true);
assert.equal(registry.size, 0);
assert.equal(registry.tenantGroups, 0);
```

Đây là bảo đảm bằng **state và reference removal rõ ràng**; memory profiler dùng sau đó để xác nhận không có root path ngoài registry giữ những sessions này.

## 33. Bốn tình huống chẩn đoán theo đường giữ sống

### 33.1. Trường hợp A: RSS tăng theo kích thước ảnh

**Triệu chứng:** mỗi request chỉ lưu metadata 128 byte nhưng `arrayBuffers`/RSS tăng theo payload ảnh.

**Đường nghi vấn:**

```text
Global metadata cache
  → Uint8Array.subarray(128,256)
  → ArrayBuffer 16 MiB
```

**Chẩn đoán:** inspect backing buffer; so input `byteLength` với view `byteLength` và `buffer.byteLength`; xem roots trong snapshot.

**Sửa:** copy metadata vào owned buffer nhỏ, enforce budget và eviction; test `saved.buffer.byteLength===128`.

**Không kết luận quá mức:** RSS có thể vẫn cao vì allocator giữ pages, dù stale references đã mất.

### 33.2. Trường hợp B: Java worker pool chạy lâu mới OOM

**Triệu chứng:** sau hàng triệu requests, Java heap live set tăng; nhiều `byte[]` hoặc contexts thuộc requests cũ.

**Đường nghi vấn:**

```text
Live worker thread
  → ThreadLocal map / worker state
  → last request context
  → payload graph
```

**Chẩn đoán:** MAT paths to roots; kiểm tra thời điểm `ThreadLocal.set/remove`; thử request gây exception.

**Sửa:** `try/finally { remove(); }` theo đúng scope; nếu thread-local buffer cố ý được reuse, giới hạn size và clear nhạy cảm.

### 33.3. Trường hợp C: ECS memory tăng sau spawn/despawn

**Triệu chứng:** số entity active dao động quanh một mức ổn định nhưng số chunks hoặc buffers tăng qua mỗi frame.

**Đường nghi vấn:**

```text
World
  → retiredChunkHistory
  → old chunks / component arrays
```

Hoặc:

```text
Diagnostic event log
  → per-frame snapshot
  → chunk references
```

**Chẩn đoán:** đo `activeEntities`, `allocatedChunks`, `retiredChunks`, `borrowedViews`, snapshot generation; kiểm tra chunk occupancy và root paths.

**Sửa:** bounded snapshot history, release sau reader barrier, update ID mapping, clear reference-bearing component slots.

### 33.4. Trường hợp D: heap khá ổn nhưng container OOM

**Triệu chứng:** `heapUsed` ổn định, RSS/external/native tăng.

**Đường nghi vấn:** direct/offheap buffers, pool slabs, native library allocation, memory mapping hoặc allocator fragmentation.

**Chẩn đoán:** process/container metrics, external/direct/native tracking, borrowed-vs-returned counters. Đừng chỉ xem Java/JS heap histogram.

**Sửa:** explicit release/close theo API, bounded pools, giảm outstanding buffers, bảo đảm cleanup khi cancel/fail và kiểm tra native leak riêng nếu cần.

## 34. Mô hình ngân sách nhớ và thời gian giữ sống

Một công thức đơn giản cho dữ liệu được giữ bởi workload ổn định:

\[
L \approx \lambda \cdot \tau \cdot s,
\]

trong đó:

- \(L\): lượng dữ liệu đang được giữ cùng lúc.
- \(\lambda\): tốc độ tạo records/s.
- \(\tau\): lifetime trung bình tính bằng giây.
- \(s\): bytes trung bình được giữ cho mỗi record.

Giả sử 500 requests/s, mỗi metadata 128 bytes, cache giữ 60 giây:

\[
L \approx 500\times60\times128
  =3{,}840{,}000\text{ bytes}
  \approx3.84\text{ MB (thập phân)}.
\]

Đó là **payload bytes** trong mô hình, chưa tính keys, Map metadata, index, burst, GC và allocations khác. Nếu thay vì copy 128 bytes, mỗi entry giữ **16 MiB backing buffer**:

\[
500\times60\times16\,777\,216
\]

bytes tương đương hơn 500 GB payload được giữ nếu mọi request đều tạo backing riêng và không có eviction — một budget phi thực tế đối với đa số service.

### 34.1. Khi nào công thức này sai?

- Arrival bursts và request concurrency rất lệch.
- Lifetime không độc lập với record size.
- Có nhiều shared backing buffers (không nên cộng trùng).
- Một entry được nhiều index giữ và chỉ release khi tất cả bỏ reference.
- Cache eviction theo budget chứ không thuần TTL.
- Có pooling/high-water memory hoặc data compression.
- Memory footprint lớn ở metadata/index/objects hơn payload.

Công thức dùng để **phát hiện bất hợp lý và xây ngân sách ban đầu**, sau đó cần đo live retained size thực và xác nhận overhead.

### 34.2. Số lượng sống theo Little's Law

Với hệ ổn định, số work units đang sống trung bình có thể xấp xỉ:

\[
N \approx \lambda \tau.
\]

Nếu giữ data qua asynchronous tasks, giảm latency/tăng throughput của consumer hoặc đặt backpressure có thể giảm \(N\). Đây không phải phép bảo đảm khi queue đang tăng không giới hạn; lúc hệ quá tải, lifetime có thể tăng mạnh cùng queue backlog.

## 35. Những ngộ nhận thường gặp

**“Có GC thì không thể rò rỉ.”** Sai. GC phải giữ những object vẫn reachable qua strong references.

**“HeapUsed tăng một lần là leak.”** Không. Có thể là warm-up, cache fill hoặc một pha xử lý hợp lệ.

**“RSS không giảm sau delete nghĩa là delete vô dụng.”** Không. GC/allocator có thể giữ memory để tái sử dụng.

**“Allocation profile cho biết đối tượng nào bị giữ sống.”** Chưa đủ. Allocation trả lời tạo ở đâu; retained path trả lời vì sao còn.

**“Object shallow size nhỏ thì vô hại.”** Không. View/cache nhỏ có thể giữ backing buffer rất lớn.

**“Retained size bằng tổng của mọi object được trỏ tới.”** Không. Phải xét dominators và các đường từ root khác.

**“Xóa một cạnh bất kỳ tới object thì GC thu hồi được.”** Không nếu còn strong-reference path khác.

**“Đường ngắn nhất tới GC root luôn là nguyên nhân duy nhất.”** Không. Listener/queue/cache có thể cùng giữ object.

**“`subarray` sao chép byte vì length nhỏ hơn.”** Không. Nó tạo view chia sẻ backing buffer.

**“Tính cache memory bằng `view.byteLength` luôn chính xác.”** Không nếu view giữ cả slab/backing lớn.

**“`Uint8Array.slice` và Node `Buffer.slice` luôn có cùng copy semantics.”** Không nên suy vậy; kiểm tra API/phiên bản và dùng explicit copy khi cần.

**“Đổi toàn bộ Map sang WeakMap sẽ sửa mọi leak.”** Không. WeakMap cần key loại phù hợp, không thay TTL/budget và không giải quyết các reference paths khác.

**“Có thể dùng FinalizationRegistry để đóng tài nguyên đúng lúc.”** Không. Thời điểm finalization không bảo đảm.

**“Một Promise pending luôn leak.”** Không; phải chứng minh đường giữ sống từ root/runtime.

**“clearInterval đã hủy mọi I/O đang chạy.”** Không. Một async task đã bắt đầu có lifecycle riêng.

**“Java ThreadLocal tự dọn sau mỗi request.”** Không với long-lived worker threads nếu không remove/reset.

**“Một classloader leak luôn do classloader tự nó.”** Phải tìm root như thread, static registry hoặc listener giữ classloader.

**“Java heap dump giải thích mọi native memory.”** Không. Direct buffers và native allocations có thể nằm ngoài heap.

**“Typed arrays/SoA không chứa object nên không thể giữ memory.”** View vẫn giữ backing buffers, chunk registries vẫn giữ allocations.

**“ECS despawn là tất cả memory của entity lập tức mất.”** Không nếu snapshots, secondary indices, listeners hoặc retired chunks còn giữ data.

**“Object pool giữ mọi buffer mãi luôn tốt cho hiệu năng.”** Không nếu high-water giữ quá budget hoặc giữ dữ liệu nhạy cảm.

**“Chạy test với `global.gc` làm kết quả deterministic.”** Không. GC scheduling và RSS không phải hợp đồng ứng dụng.

**“Một snapshot riêng đủ chứng minh leak.”** Không. Cần lifecycle, workload và xu hướng nhiều mốc.

**“Thấy nhiều objects là phải xóa tất cả.”** Không. Một số dữ liệu được giữ hợp lệ theo nghiệp vụ, cache hoặc active readers.

**“Tăng heap limit là đã sửa leak.”** Không. Nó có thể chỉ trì hoãn OOM.

**“Memory leak chỉ là performance issue.”** Không. Nó còn có thể kéo dài lifetime của PII/secrets, tăng chi phí vận hành và gây lỗi correctness nếu dữ liệu stale.

## 36. Checklist điều tra đường tham chiếu

| Nhóm | Câu hỏi |
| --- | --- |
| **Triệu chứng** | OOM, GC pressure, RSS, external hay latency tăng? |
| **Tái lập** | Workload, seed, concurrency, số chu kỳ đã cố định? |
| **Pha đo** | Requests/workers/snapshots đã hoàn tất như nhau chưa? |
| **Vùng nhớ** | Managed heap, backing buffers, native, direct, mapped? |
| **Trend** | Live set/baseline tăng hay chỉ allocation/cache warm-up? |
| **Allocation** | Đối tượng được tạo từ code path nào? |
| **Retention** | Root → ... → object theo cạnh giữ sống ở đâu? |
| **Nhiều đường** | Còn registry/listener/queue/snapshot giữ cùng object? |
| **Shallow/retained** | Node nhỏ nào đang dominate data lớn? |
| **Ownership** | Owner của dữ liệu có rõ không? |
| **Lifetime** | Dữ liệu phải sống đến event/time/phase nào? |
| **Cleanup** | Có finally/dispose/delete/close/cancel/evict? |
| **Cache** | Byte budget, entry limit, TTL, PII retention? |
| **Buffers** | View vs copy, slab, pool, borrowed/returned? |
| **ECS/SoA** | Entity ID/generation, retired chunks, column refs, barrier? |
| **Java** | ThreadLocal, static registries, classloaders, executor queues? |
| **Async** | Timers, pending tasks, abort, late results, backpressure? |
| **Observability** | Counts, queue depth, GC, heap/external/RSS theo pha? |
| **Profiler safety** | Heap dump có PII? Tác động production được phép? |
| **Regression** | Đã assert invariants mà không phụ thuộc lịch GC? |
| **Performance** | Cleanup/bounded design có giữ throughput và SLO? |

## 37. Bài tập thực hành

### Bài tập 1: Đọc đồ thị tham chiếu

Cho:

```text
Root → Map → Context → Buffer
Root → Emitter → Handler → Context
```

**Yêu cầu:** Nếu chỉ `Map.delete(id)`, Buffer có chắc được thu hồi không? Vì sao?

**Gợi ý:** Chưa; còn đường qua emitter → handler.

### Bài tập 2: Shallow và retained size

Một view có shallow size nhỏ nhưng giữ backing ArrayBuffer 16 MiB.

**Yêu cầu:** Phân biệt shallow size của view với retained backing memory. Khi nào view thực sự dominate buffer?

**Gợi ý:** Chỉ nếu mọi đường giữ buffer đi qua view trong heap graph được đo; còn alias khác thì không.

### Bài tập 3: `subarray` và `slice`

Tạo `Uint8Array` 16 MiB, trích metadata 128 byte bằng hai phương thức.

**Yêu cầu:** Thay đổi dữ liệu nguồn rồi kiểm tra view nào thay đổi, đo `buffer.byteLength` của hai kết quả.

**Gợi ý:** `subarray` chia sẻ backing; `Uint8Array.slice` copy.

### Bài tập 4: Cache budget

Cache 256 byte có entry A=128, thêm B=200 theo LRU.

**Yêu cầu:** Entry nào bị evict? Byte counter cuối là bao nhiêu? Viết unit test.

**Gợi ý:** A bị evict; 200 byte payload cache theo code.

### Bài tập 5: Nhiều aliases

Một session nằm trong `byId`, `byTenant` và một `pending` set.

**Yêu cầu:** Thiết kế hàm dispose xóa tất cả đường strong-reference. Nếu pending task vẫn chạy thì cần thêm điều kiện nào?

**Gợi ý:** Cancel/await/release task theo owner và generation/version.

### Bài tập 6: Java `ThreadLocal`

Một thread pool giữ 16 threads, mỗi thread có thể lưu payload lớn nhất từng gặp.

**Yêu cầu:** Nêu leak risk khi quên `remove`, cách kiểm thử request throw và tradeoff của thread-local reusable buffers.

**Gợi ý:** `try/finally`; reuse có thể làm high-water memory floor cao.

### Bài tập 7: Listener leak

Một singleton emitter được thêm một listener mỗi request nhưng sự kiện không bao giờ phát.

**Yêu cầu:** Vì sao `once` chưa đủ? Viết test kiểm tra `listenerCount` sau teardown.

**Gợi ý:** Phải off/remove hoặc cancel theo lifetime.

### Bài tập 8: Timer và async I/O

Một interval gọi API mỗi 1 giây; API thường mất 5 giây.

**Yêu cầu:** Những task nào có thể tích tụ? Vì sao chỉ `clearInterval` chưa đủ?

**Gợi ý:** Cần giới hạn in-flight, abort/cancel và xử lý response đến trễ.

### Bài tập 9: HeapUsed vs RSS

Sau 100.000 requests, `heapUsed` gần như ổn nhưng `rss` và `arrayBuffers` tăng.

**Yêu cầu:** Đề xuất ba hướng điều tra và lý do heap snapshot JS object có thể chưa đủ.

**Gợi ý:** Backing buffers, native allocations, slabs/pools và alias retention.

### Bài tập 10: Object pool

Một pool tăng lên 1.000 chunks trong burst rồi workload chỉ cần 100.

**Yêu cầu:** Đặt max pooled bytes và trim policy; nêu hai rủi ro nếu trim ngay khi có reader active.

**Gợi ý:** Chờ leases/barrier; tránh use-after-release và corrupted snapshots.

### Bài tập 11: ECS snapshot

World có 1.000 entity active nhưng sau 10.000 spawn/despawn cycles memory tăng tuyến tính.

**Yêu cầu:** Thiết kế metrics và retaining-path hypothesis cho `retiredChunks`, snapshot history và component refs.

**Gợi ý:** Đo active entities, allocated/retired chunks, borrowed views, generations.

### Bài tập 12: Dominator với hai đường

Root→A→X và Root→B→X.

**Yêu cầu:** A có dominate X không? Nếu xóa A, X có chắc được GC không?

**Gợi ý:** Không; B còn giữ đường đi tới X.

### Bài tập 13: Allocation vs retention

Service tạo 1 triệu object/s nhưng live set ổn định sau nhiều GC; service khác tạo 10.000 object/s nhưng live set tăng 100 MB/giờ.

**Yêu cầu:** Chọn loại profiler/metric để phân biệt GC churn với leak.

**Gợi ý:** Allocation sampling vs heap snapshot retaining paths + post-GC baselines.

### Bài tập 14: WeakRef test flaky

Một unit test khẳng định `ref.deref()===undefined` sau `setTimeout(...,100)`.

**Yêu cầu:** Giải thích vì sao test không đáng tin và thay bằng các invariant cleanup nào.

**Gợi ý:** GC không phải timer có deadline; đo Map/queue/listener/resource counts.

### Bài tập 15: Memory budget theo workload

500 requests/s, cache TTL 60 s, mỗi entry 128 byte. So với mỗi entry giữ backing 16 MiB.

**Yêu cầu:** Tính payload được giữ theo mô hình và nêu giả định quan trọng.

**Gợi ý:** 3.84 MB cho bản copy nhỏ; backing 16 MiB khiến footprint giả định cực lớn, nếu các buffers là độc lập.

### Bài tập 16: Heap dump privacy

Một nhóm muốn chụp heap dump production để phân tích memory nhưng process chứa tokens và PII.

**Yêu cầu:** Thiết kế quy trình an toàn hơn: staging reproduction, quyền, encryption, retention và redaction.

**Gợi ý:** Heap dump là dữ liệu nhạy cảm; không tự upload lên dịch vụ công khai.

### Bài tập 17: Chẩn đoán classloader leak

Sau mỗi lần reload plugin Java, loaded classes/metadata tăng.

**Yêu cầu:** Nêu ba retaining paths có thể giữ old classloader và cách kiểm tra.

**Gợi ý:** Threads, listener/static registries, context classloader.

### Bài tập 18: Regression test end-to-end

Một fix làm cache từ unbounded thành bounded và copy metadata 128 byte.

**Yêu cầu:** Thiết kế test 10 chu kỳ workload, kiểm correctness metadata, `usedBytes`, listener/queue counts, allocation/GC và live retained trend.

**Gợi ý:** Test deterministic cho ownership, profiler cho retained memory và benchmark cho overhead copy.

### Bài tập 19: Pending queue

Một producer tạo 10.000 jobs/s; worker xử lý 8.000 jobs/s trong 30 giây.

**Yêu cầu:** Tính backlog lý tưởng nếu không reject/retry, rồi nêu tại sao queue capacity/backpressure là một chính sách vòng đời dữ liệu.

**Gợi ý:** Backlog xấp xỉ \((10\,000-8\,000)\times30=60\,000\) jobs, nếu mỗi job có chi phí giữ sống cần tính memory tương ứng.

### Bài tập 20: Tìm nhiều đường root

Một profiler cho thấy đối tượng `OrderSnapshot` còn giữ bởi cache Map và async response task. Tác vụ này hoàn tất nhưng promise callback chain vẫn trong một queue.

**Yêu cầu:** Xác định các bước chẩn đoán root paths, chứng minh task đã hoàn tất/cleanup và phân biệt leak với scheduler delay.

**Gợi ý:** Cần cùng mốc workload, pending queue metric, lifecycle contract và lặp nhiều chu kỳ.

## 38. Ghi nhớ

**Theo dõi dữ liệu giữ sống là theo dõi sự khác nhau giữa “GC còn thấy reference” và “ứng dụng còn cần dữ liệu”.** Một đoạn code có thể hoàn toàn đúng về kiểu dữ liệu và không có lỗi truy cập bộ nhớ, nhưng vẫn rò rỉ hàng gigabyte vì một Map, listener, ThreadLocal, async queue hoặc snapshot history tồn tại lâu hơn phạm vi nghiệp vụ.

Những nguyên tắc quan trọng:

- **Đi từ root tới dữ liệu:** heap graph và retaining paths trả lời tại sao đối tượng còn sống.
- **Không nhầm shallow với retained size:** object wrapper nhỏ có thể giữ backing store lớn; dominator giúp xác định phần có thể giải phóng nếu cắt đúng references.
- **Tìm tất cả đường strong-reference:** cache, listener, task, index và snapshot có thể cùng giữ một graph.
- **Đo đúng vùng memory:** managed heap, external/direct/native, RSS, GC và allocator accounting có ý nghĩa khác nhau.
- **Chứng minh lifetime bằng invariant xác định:** listener count, Map size, queue depth, leases và cache budgets; không phụ thuộc vào lúc nào GC chạy.
- **Sử dụng ownership rõ:** copy ở biên khi cần dữ liệu độc lập, giới hạn TTL/bytes/entries, explicit cleanup và cancellation.
- **Cẩn thận với shared views:** `subarray`/slab views và retained chunk buffers làm footprint khác kích thước view.
- **Đánh giá concurrency:** dọn quá sớm có thể gây use-after-release; dọn quá muộn có thể ghim toàn bộ snapshots.
- **Bảo mật khi profiling:** heap dumps chứa dữ liệu nhạy cảm và bản thân phép đo có thể tạo pause/ảnh hưởng RAM.
- **Kiểm thử bằng workload đủ đại diện:** số requests, payload sizes, ECS churn, hot keys và async backlog có thể quyết định leak lộ ra hay không.

Trong **DATA_ORIENTED_PROGRAMMING**, giảm mutable state và tách xử lý khỏi mô hình dữ liệu không chỉ giúp code dễ kiểm chứng và tăng locality. Chúng còn cho phép **gắn rõ một dữ liệu với owner, lifetime, hợp đồng chuyển giao và điều kiện giải phóng**. Khi những ranh giới này được thiết kế và quan sát được, ta có thể chẩn đoán memory growth bằng bằng chứng: **dữ liệu nào bị giữ, do đường tham chiếu nào, vượt lifetime nào, sửa ở đâu và xác nhận bằng phép thử nào**.


