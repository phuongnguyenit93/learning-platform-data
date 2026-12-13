# Tái sử dụng bộ đệm theo phạm vi sở hữu rõ

## Mục tiêu bài học

Một ứng dụng xử lý dữ liệu theo lô có thể tạo hàng nghìn mảng tạm trong mỗi giây: mảng đọc đầu vào, mảng chuẩn hóa, buffer tính toán, vùng chứa kết quả trung gian và buffer gửi sang bước kế tiếp. Những mảng ấy có thể chỉ sống vài mili-giây nhưng vẫn tạo ra công việc **cấp phát, khởi tạo, thu gom rác hoặc quản lý vùng nhớ**. Tái sử dụng bộ đệm (*buffer reuse*) có thể giảm một phần chi phí đó.

Tuy nhiên, nếu một vùng nhớ được tái sử dụng trong lúc tác vụ trước vẫn đang đọc nó, kết quả sẽ hỏng. Nếu đưa buffer trở lại pool nhưng còn giữ `subarray()` hoặc tham chiếu trực tiếp, tác vụ sau có thể vô tình đọc dữ liệu của tác vụ khác. Nếu pool giữ quá nhiều buffer, hệ thống không tiết kiệm bộ nhớ mà chỉ chuyển từ **cấp phát ngắn hạn** sang **bộ nhớ giữ lại dài hạn**.

Trong chương **Quản lý bộ nhớ** của **Data Oriented Programming**, kỹ thuật này được đặt trên một nguyên tắc: **vùng làm việc có thể biến đổi được, nhưng quyền sở hữu và thời điểm công bố phải rõ ràng**. Dữ liệu miền vẫn có hợp đồng kiểm chứng được; những phép xử lý dùng buffer riêng; trạng thái được thay đổi có kiểm soát trong một phạm vi và kết quả công bố ra ngoài phải có vòng đời độc lập.

Sau bài học, bạn có thể:

1. Phân biệt **cấp phát một lần rồi dùng lại**, **buffer pooling**, **copy-on-write** và **double buffering**.
2. Mô tả vòng đời `free → leased → processing → returned` và các bất biến về **owner**, **capacity**, **logical length**.
3. Nhận diện lỗi **use-after-return**, **double-release**, aliasing, dữ liệu cũ còn lại và rò rỉ quyền sử dụng.
4. Xây một **pool `Float64Array` có giới hạn** trong TypeScript, cấp một *lease* thay vì trả mảng mutable trực tiếp.
5. Thực hiện xử lý theo lô, hoàn trả buffer cả khi tác vụ lỗi và giữ snapshot ổn định qua ranh giới bất đồng bộ.
6. Áp dụng ý tưởng tương tự trong Java với `long[]` và `try-with-resources`.
7. Thiết kế giới hạn bộ nhớ, backpressure, phép đo, kiểm thử tính đúng và liên hệ với SoA, ECS, batch, SIMD.

> **Phạm vi:** ví dụ chủ yếu dùng TypeScript/JavaScript và Java. Một pool trong bộ nhớ của một tiến trình **không** là cơ chế chia sẻ an toàn giữa các worker/process. Mã minh họa xây hợp đồng rõ và cung cấp phép kiểm tra cơ bản; nếu dùng trong hệ thống production còn cần chính sách lỗi, quan sát, đồng bộ và giới hạn tài nguyên theo hạ tầng thực.

## 1. Vấn đề không phải “cấm cấp phát”, mà là hiểu vòng đời dữ liệu

Xét một pipeline xử lý dữ liệu đo lường:

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Kiểm tra và chuẩn hóa"]
    B --> C["Tạo vùng số để tính"]
    C --> D["Tính theo batch"]
    D --> E["Kết quả tổng hợp"]
    E --> F["Lưu trữ / API / báo cáo"]
~~~

Nếu ở bước C, mỗi batch tạo một `Float64Array` mới rồi bỏ sau bước D, runtime phải cấp phát nhiều vùng số. JavaScript engine hoặc JVM thường đã tối ưu việc cấp phát ngắn hạn ở nhiều trường hợp; **không nên giả định cứ cấp phát là chậm**. Nhưng với lô lớn, tần suất cao hoặc có áp lực GC, tái sử dụng có thể đáng thử.

Trước khi xây pool, cần phân biệt bốn chiến lược:

| Chiến lược | Ý tưởng | Khi phù hợp | Điều cần cẩn trọng |
| --- | --- | --- | --- |
| **Cấp phát mới theo lần dùng** | Tạo buffer, dùng xong để GC/quản lý bộ nhớ thu hồi | Ít tác vụ, đơn giản, không phải đường nóng | Tần suất cấp phát và đỉnh bộ nhớ |
| **Một owner giữ buffer lâu dài** | Tạo một buffer cho một system, xóa dữ liệu logic sau mỗi lượt | Chỉ một tác vụ dùng lại cùng vùng làm việc tuần tự | Không đưa buffer cho reader còn đang sử dụng |
| **Pool có giới hạn** | Nhiều tác vụ mượn/trả một số buffer giống nhau | Số công việc đồng thời có giới hạn, kích cỡ tương đối ổn định | Exhaustion, aliasing, dữ liệu tồn dư, leak lease |
| **Double buffering / snapshot** | Một vùng đọc, một vùng ghi; công bố hoặc hoán đổi sau pha xử lý | Render/simulation, pipeline có ranh giới phiên bản | Không ghi vào vùng đang được reader giữ |

**Buffer reuse không phải bất biến.** Nó là cách quản lý một vùng **mutable** trong phạm vi có chủ sở hữu, trong khi dữ liệu đầu ra có thể vẫn bất biến theo hợp đồng.

### Ví dụ cấp phát mới liên tục

~~~ts
function sumBatchFresh(values: readonly number[]): number {
  const scratch = Float64Array.from(values);
  let total = 0;

  for (let i = 0; i < scratch.length; i++) {
    total += scratch[i]!;
  }

  return total;
}
~~~

Đây là một ví dụ dễ hiểu, nhưng tạo `scratch` chỉ để cộng một lần là không cần thiết nếu dữ liệu đã là số hợp lệ. Có thể cộng trực tiếp trên `values`. **Tối ưu đầu tiên là loại bỏ buffer không cần thiết**, không phải lập tức tạo pool cho nó.

Pool có ý nghĩa hơn khi phép xử lý thật sự cần vùng làm việc riêng: giải mã dữ liệu, sắp xếp tại chỗ, transform nhiều pha, FFT, xử lý ảnh, tạo batch số cho các phép quét lặp lại hoặc chuẩn bị vùng kết quả có kích thước cố định.

## 2. Một vùng nhớ có thể có nhiều tham chiếu nhưng chỉ nên có owner được xác định

Trong JavaScript, một `Float64Array` sở hữu một view lên `ArrayBuffer`. Nhiều view có thể cùng trỏ vào một vùng byte:

~~~ts
const source = new Float64Array([10, 20, 30, 40]);

const borrowedView = source.subarray(1, 3);
const independentCopy = source.slice(1, 3);

borrowedView[0] = 999;

console.log(source[1]);          // 999: cùng vùng nhớ
console.log(independentCopy[0]); // 20: bản sao không đổi
~~~

`subarray()` trả một **view dùng chung** buffer; `slice()` tạo một **bản sao phần tử**. Khi trả buffer về pool, một `subarray()` còn sống có thể đọc/ghi dữ liệu được người mượn kế tiếp sử dụng. Việc đặt biến là `readonly` trong TypeScript không thay đổi hành vi runtime này.

**Quyền sở hữu (ownership)** cần trả lời:

- Ai được phép ghi vào buffer ở thời điểm hiện tại?
- Ai được phép đọc trong lúc có người ghi?
- Khi nào buffer được phép trở lại tập `free`?
- Đâu là “kết quả” phải sống lâu hơn một lượt mượn?
- Nếu tác vụ bị hủy, ném lỗi, timeout hoặc trả kết quả sớm, ai chịu trách nhiệm trả buffer?
- Nếu tác vụ sau nhận cùng vùng nhớ, làm sao tránh thấy dữ liệu cũ?

Một mô hình đơn giản là **quyền sở hữu độc quyền trong phạm vi lease**: pool giữ buffer khi rảnh; khi cho mượn, chỉ lease hiện tại được dùng; khi trả, lease hết hiệu lực và không còn quyền truy cập vùng đó.

## 3. Vòng đời của lease và những bất biến bắt buộc

~~~mermaid
stateDiagram-v2
    [*] --> Free
    Free --> Leased: acquire
    Leased --> Processing: ghi / đọc trong phạm vi
    Processing --> Leased: hoàn thành một bước nội bộ
    Leased --> Free: release sau khi xong
    Processing --> Free: release trong finally
    Free --> [*]: hủy pool / giải phóng nguồn
~~~

Sơ đồ diễn tả vòng đời **logic**, không phải một state machine thread-safe tự có. `release` có thể xảy ra từ mọi đường thoát hợp lệ sau khi tác vụ hết cần vùng nhớ; không có nghĩa cứ bắt đầu xử lý là phải xóa hết mọi byte ngay.

| Bất biến | Ý nghĩa |
| --- | --- |
| **Một buffer, tối đa một lease đang hoạt động** | Không cấp lại cùng vùng nhớ khi người mượn trước chưa trả |
| **Một lease chỉ được release một lần** | Phát hiện double-return để không đưa cùng buffer vào free list hai lần |
| **Dùng lease sau release bị từ chối** | Chống use-after-return ở ranh giới API |
| **Logical length không lớn hơn capacity** | Không xử lý dữ liệu cũ nằm ngoài phạm vi có hiệu lực |
| **Kết quả công bố phải có vòng đời riêng** | Reader không giữ alias tới buffer sẽ bị tái sử dụng |
| **Pool có giới hạn số buffer/byte** | Không biến pool thành nguồn giữ bộ nhớ vô hạn |
| **Không thiếu release khi gặp lỗi** | Có `finally`, `close` hoặc cơ chế scope tương đương |
| **Quyền ghi theo worker/tác vụ được xác định** | Không để hai writer không phối hợp trên cùng vùng nhớ |

### Ba kích thước dễ bị nhầm

- **Capacity:** vùng đã cấp phát có thể chứa tối đa bao nhiêu phần tử.
- **Logical length / used length:** số phần tử chứa dữ liệu hợp lệ ở lượt mượn hiện tại.
- **Pool budget:** lượng buffer tối đa mà pool có thể tạo hoặc giữ; khác với số phần tử hợp lệ của một lease.

Giả sử buffer chứa 4.096 phần tử `Float64` (8 byte/phần tử), capacity payload là:

\[
4{,}096\times8 = 32{,}768\ \text{byte} = 32\ \text{KiB}.
\]

Một batch chỉ ghi 100 phần tử thì **logical length = 100**, không phải 4.096. Nếu thuật toán cộng toàn bộ capacity mà không làm sạch dữ liệu cũ, kết quả có thể bị nhiễm số của batch trước.

**Không nên dùng số 0 làm dấu kết thúc** vì `0` có thể là dữ liệu hợp lệ. Dùng một biến `length` hoặc cờ/bitmap hợp lệ, tùy hợp đồng.

## 4. Tái sử dụng không đồng nghĩa với dùng chung không kiểm soát

Xét lỗi kinh điển:

~~~ts
const buffer = new Float64Array(3);

// Tác vụ A
buffer.set([10, 20, 30]);
const resultA = buffer; // Lỗi: trả raw buffer như snapshot

// Tác vụ B dùng lại buffer
buffer.set([1, 2, 3]);

console.log(Array.from(resultA)); // [1, 2, 3], không còn kết quả A
~~~

`resultA` và `buffer` là **cùng mảng**, không phải hai phiên bản dữ liệu. Nếu một UI hoặc một worker đọc `resultA` sau khi B bắt đầu ghi, nó nhận dữ liệu của B.

Một số lỗi liên quan:

1. **Use-after-return:** code giữ view sau khi buffer đã trở lại pool.
2. **Double-release:** cùng buffer xuất hiện hai lần trong danh sách rảnh; hai tác vụ có thể mượn cùng vùng.
3. **Premature release:** hàm gọi một thao tác bất đồng bộ còn dùng buffer nhưng đã trả ngay.
4. **Forgotten release:** exception hoặc cancellation khiến buffer không bao giờ được trả, pool dần cạn.
5. **Stale length:** lượt dùng mới quên reset kích thước logic; dữ liệu cũ bị tính vào kết quả.
6. **Data remanence:** thông tin của người dùng trước còn trong buffer và bị bên sau đọc nhầm.
7. **Unbounded retention:** pool giữ cả những vùng lớn hiếm dùng, làm tăng resident memory và áp lực GC.

Nguyên tắc xử lý: **đừng đưa raw buffer mutable ra ngoài phạm vi nếu vẫn có kế hoạch tái sử dụng nó**. Nếu cần chuyển quyền sở hữu qua ranh giới, phải có giao thức chuyển/nhận/trả minh bạch; nếu cần snapshot độc lập, tạo bản sao hoặc kết quả giá trị.

## 5. Ví dụ TypeScript: pool Float64Array có giới hạn

Chúng ta xây một pool đơn giản với các điều kiện:

- Mỗi buffer có **capacity cố định**.
- Pool tạo tối đa `maxBuffers` vùng; có thể từ chối khi hết buffer rảnh.
- Một lease chỉ cung cấp `append`, `at`, `sum`, `snapshot` và `release`; **không công bố raw buffer**.
- `snapshot()` trả bản sao phần tử đang hợp lệ.
- `release()` vô hiệu hóa lease, có thể xóa toàn bộ buffer theo chính sách trước khi cho mượn lại.
- Một thao tác `release()` thứ hai hoặc truy cập qua lease đã trả sẽ ném lỗi.
- Code minh họa giả định pool chỉ được truy cập trong **một JavaScript agent/event loop**. Dùng giữa worker cần kiến trúc chia sẻ và đồng bộ riêng.

### Định nghĩa hợp đồng

~~~ts
type NumberLease = Readonly<{
  readonly length: number;
  readonly capacity: number;
  append(value: number): void;
  at(index: number): number;
  sum(): number;
  snapshot(): Float64Array;
  release(): void;
}>;

type PoolStats = Readonly<{
  created: number;
  active: number;
  idle: number;
}>;

class Float64BufferPool {
  private readonly idle: Float64Array[] = [];
  private created = 0;
  private active = 0;

  constructor(
    private readonly capacity: number,
    private readonly maxBuffers: number,
    private readonly clearOnRelease: boolean
  ) {
    const maxPayload = capacity * 8 * maxBuffers;

    if (
      !Number.isSafeInteger(capacity) || capacity <= 0 ||
      !Number.isSafeInteger(maxBuffers) || maxBuffers <= 0 ||
      !Number.isSafeInteger(maxPayload)
    ) {
      throw new Error("Cấu hình pool không hợp lệ");
    }
  }

  acquire(): NumberLease | undefined {
    let selected = this.idle.pop();

    if (selected === undefined) {
      if (this.created >= this.maxBuffers) {
        return undefined; // Hết quota; không cấp phát vô hạn.
      }
      selected = new Float64Array(this.capacity);
      this.created++;
    }

    const data = selected;
    const owner = this;
    let live = true;
    let used = 0; // Logical length luôn reset khi mượn.

    const requireLive = (): void => {
      if (!live) throw new Error("Lease đã được trả");
    };

    this.active++;

    return Object.freeze({
      get length(): number {
        requireLive();
        return used;
      },

      get capacity(): number {
        requireLive();
        return data.length;
      },

      append(value: number): void {
        requireLive();
        if (!Number.isFinite(value)) {
          throw new Error("Giá trị phải hữu hạn");
        }
        if (used >= data.length) {
          throw new Error("Buffer đã đầy");
        }
        data[used] = value;
        used++;
      },

      at(index: number): number {
        requireLive();
        if (!Number.isSafeInteger(index) ||
            index < 0 || index >= used) {
          throw new RangeError("Index ngoài phạm vi dữ liệu hợp lệ");
        }
        return data[index]!;
      },

      sum(): number {
        requireLive();
        let result = 0;
        for (let i = 0; i < used; i++) {
          result += data[i]!;
        }
        if (!Number.isFinite(result)) {
          throw new Error("Tổng vượt phạm vi số hữu hạn");
        }
        return result;
      },

      snapshot(): Float64Array {
        requireLive();
        return data.slice(0, used); // Sao chép, không trả view.
      },

      release(): void {
        requireLive();
        live = false;
        if (owner.clearOnRelease) {
          data.fill(0);
        }
        owner.idle.push(data);
        owner.active--;
      },
    });
  }

  stats(): PoolStats {
    return {
      created: this.created,
      active: this.active,
      idle: this.idle.length,
    };
  }
}
~~~

**Vì sao dùng closure cho lease?** `data`, `live` và `used` tồn tại trong phạm vi tạo lease, không được trả trực tiếp. `Object.freeze` chỉ khóa **vỏ object chứa method/getter**; sự an toàn ở đây đến từ **việc không công bố tham chiếu mutable** và kiểm tra `live` khi truy cập. Nó không biến `Float64Array` bên trong thành vùng nhớ bất biến.

`acquire()` có thể trả `undefined` khi tất cả buffer đã được mượn và đạt `maxBuffers`. Đây là **tín hiệu cần backpressure**: caller phải chờ, từ chối hoặc giảm số công việc in-flight theo hợp đồng, không tự tạo thêm một pool vô hạn khác để che lỗi.

### Sử dụng và kiểm tra tái sử dụng

~~~ts
const pool = new Float64BufferPool(
  4,    // Mỗi buffer có 4 phần tử.
  2,    // Tối đa 2 buffer được tạo.
  true  // Xóa phần tử trước khi trả vào free list.
);

const first = pool.acquire();
if (!first) throw new Error("Không lấy được buffer");

first.append(10);
first.append(20);
first.append(30);

console.log(first.length); // 3
console.log(first.capacity); // 4
console.log(first.sum()); // 60

const saved = first.snapshot();
first.release();

console.log(Array.from(saved)); // [10, 20, 30] – snapshot độc lập.

const second = pool.acquire();
if (!second) throw new Error("Không lấy được buffer");

console.log(second.length); // 0: logical length được reset.
second.append(5);
console.log(second.sum());   // 5, không có 20/30 từ batch cũ.

second.release();
console.log(pool.stats());
// { created: 1, active: 0, idle: 1 }
~~~

Kết quả `created: 1` cho biết pool đã sử dụng lại một buffer; không chứng minh được rằng **tổng ứng dụng** chỉ cấp phát đúng một object. Mỗi lease vẫn tạo một object wrapper/closure; `snapshot()` cũng tạo mảng mới. Pool được thiết kế để **tái sử dụng vùng phần tử số có chi phí lớn**, không hứa loại bỏ mọi allocation.

### Lưu ý về số thực

`sum()` trên các `Float64Array` có thể bị sai số làm tròn, dù các phần tử đều hữu hạn. Nếu dữ liệu là tiền cần chính xác theo đơn vị nhỏ nhất, hãy dùng kiểu số/hợp đồng tương ứng (số nguyên có kiểm tra tràn, `BigInt` hoặc decimal phù hợp) thay vì dùng mặc định phép cộng `number`. Nếu cần tái lập bitwise giữa nhiều thứ tự gộp, cũng phải kiểm soát thuật toán giảm tổng.

## 6. Phạm vi sở hữu trong luồng bất đồng bộ

Trong một hàm chỉ tính toán đồng bộ, `try/finally` thường đủ để trả buffer khi hoàn thành hoặc khi có lỗi:

~~~ts
function computeBatch(
  pool: Float64BufferPool,
  input: readonly number[]
): Readonly<{ count: number; sum: number }> {
  const lease = pool.acquire();
  if (!lease) {
    throw new Error("POOL_EXHAUSTED");
  }

  try {
    for (const value of input) {
      lease.append(value);
    }

    return {
      count: lease.length,
      sum: lease.sum(),
    };
  } finally {
    lease.release();
  }
}

console.log(computeBatch(pool, [7, 8, 9]));
// { count: 3, sum: 24 }
~~~

`computeBatch` trả **hai giá trị số** chứ không trả buffer, vì vậy kết quả vẫn đúng sau khi lease được hoàn trả. Nếu `input.length > capacity`, `append` ném lỗi; `finally` vẫn gọi `release`. Với batch lớn, caller phải **chia thành các chunk** hoặc chọn pool có capacity phù hợp.

### Async: không release trước khi tác vụ dùng xong

Một helper bảo đảm phạm vi mượn bao gồm cả thao tác `await`:

~~~ts
async function withLease<T>(
  pool: Float64BufferPool,
  work: (lease: NumberLease) => Promise<T>
): Promise<T> {
  const lease = pool.acquire();
  if (!lease) throw new Error("POOL_EXHAUSTED");

  try {
    return await work(lease);
  } finally {
    lease.release();
  }
}
~~~

Dùng như sau:

~~~ts
const total = await withLease(pool, async (lease) => {
  lease.append(2);
  lease.append(3);

  // Có thể await nếu công việc vẫn cần lease sau await.
  await Promise.resolve();

  return lease.sum();
});

console.log(total); // 5
~~~

**Điều kiện:** callback phải **await mọi công việc còn giữ quyền dùng lease**. Nếu tạo một công việc chạy nền rồi trả khỏi callback, `finally` sẽ release trong khi công việc đó còn chạy; các method trên lease sẽ báo lỗi khi được gọi muộn. Một raw view bị giữ ở ngoài thì còn nguy hiểm hơn vì nó có thể đọc/ghi buffer đã tái sử dụng mà không qua kiểm tra `live`.

### Giữ lease ít thời gian nhất có thể

Khi worker chỉ cần buffer để **tính một summary số**, nên trả lease **trước khi chờ I/O**:

~~~ts
type Summary = Readonly<{
  count: number;
  sum: number;
}>;

async function calculateAndSend(
  pool: Float64BufferPool,
  values: readonly number[],
  send: (summary: Summary) => Promise<void>
): Promise<void> {
  const result = computeBatch(pool, values);
  // Đã trả buffer; không chiếm slot trong thời gian network chậm.
  await send(result);
}
~~~

Nếu sink cần **toàn bộ dãy giá trị** thay vì summary, có hai lựa chọn chính:

- Giữ lease cho tới khi sink đã **đọc xong dữ liệu**, có hợp đồng ownership rõ và trả trong `finally`.
- Sao chép bằng `snapshot()`, release buffer của pool sớm và để sink sở hữu bản sao. Đổi lại có thêm allocation/copy.

**Không** làm việc này:

~~~ts
// Phản ví dụ về vòng đời:
async function badPipeline(
  raw: Float64Array,
  send: (data: Float64Array) => Promise<void>
): Promise<void> {
  const pending = send(raw); // Chưa biết sink đọc xong hay chưa.
  // Trả raw về pool ở đây sẽ là quá sớm nếu sink còn đọc nó.
  await pending;
}
~~~

Ghi chú: đoạn `badPipeline` là ví dụ nguy hiểm về *thời điểm release*, không phải một hàm tự trả pool. Vấn đề phát sinh nếu caller giả định rằng **gọi `send` đồng nghĩa sink đã tiêu thụ xong buffer**.

## 7. Bộ nhớ có giới hạn: tính budget trước khi tối ưu

Một pool có `capacity = 4.096` số `Float64` và `maxBuffers = 32` có mức payload số tối đa:

\[
4{,}096 \times 8 \times 32
= 1{,}048{,}576\ \text{byte}
= 1\ \text{MiB}.
\]

Đây chỉ là **payload của các buffer nguyên thủy**, không gồm header, wrapper lease, danh sách rảnh, dữ liệu nguồn, snapshot, object hay overhead runtime.

Nếu mỗi batch được xử lý đồng thời cần một buffer, cấu hình trên chỉ đủ tối đa **32 lease hoạt động**. Khi lô thứ 33 tới trước khi có buffer trả về, `acquire()` sẽ trả `undefined`.

Một mô hình giới hạn đơn giản:

\[
M_{\text{pool}} \lesssim
\text{capacity}\times\text{bytesPerItem}\times\text{maxBuffers}
+ \text{overhead},
\]

và:

\[
\text{maxConcurrentLeases} \leq \text{maxBuffers}.
\]

Trong thực tế phải tính cả **hàng đợi chờ**, **buffer đầu vào/đầu ra**, retry, bộ nhớ cache, và trường hợp một tác vụ giữ nhiều buffer cùng lúc.

### Pool hết buffer nên làm gì?

| Chính sách | Ý nghĩa | Khi nên cân nhắc |
| --- | --- | --- |
| **Từ chối rõ ràng** | Trả lỗi `POOL_EXHAUSTED`/`503` hoặc trạng thái retryable tùy API | Không thể giữ thêm công việc |
| **Chờ có giới hạn** | Đặt yêu cầu vào hàng chờ với timeout/cancellation | Có năng lực chờ và giới hạn queue |
| **Giảm concurrency** | Không bắt đầu thêm batch khi đủ slot đang hoạt động | Pipeline có worker scheduler |
| **Tạm dừng đọc nguồn** | Backpressure tới broker/stream/producer | Nguồn hỗ trợ pause/demand |
| **Rút ngắn thời gian giữ lease** | Chỉ giữ trong đoạn tính số, release trước network | Có thể trả scalar/snapshot độc lập |
| **Tăng budget sau đo** | Tăng maxBuffers/capacity nếu RAM và throughput cho phép | Có số đo về điểm nghẽn và headroom |

**Không giải quyết exhaustion bằng cách tạo thêm pool mới không giới hạn.** Cách đó chỉ làm tổng RAM vượt mức kiểm soát.

### Hàng đợi chờ cũng phải bị giới hạn

Nếu có 32 buffer nhưng 100.000 request chờ trên Promise ở trong RAM, pipeline vẫn có thể cạn bộ nhớ. Nên đặt đồng thời:

- Giới hạn **buffer đang hoạt động**.
- Giới hạn **job/message đang chờ**.
- Giới hạn **tổng byte payload**.
- Timeout hoặc cancellation cho yêu cầu chờ.
- Chính sách khi client bỏ cuộc, retry hoặc hệ thống shutdown.

Cần phân biệt *buffer pool capacity* với *queue depth*. Một pool rỗng có thể do mọi buffer đang được dùng lâu, trong khi queue chưa đầy; một queue đầy có thể do sink chậm hoặc một lỗi retry, không nhất thiết do thiếu buffer.

## 8. Kích thước cố định, nhiều lớp kích cỡ và phân mảnh

Một pool chỉ chứa buffer cùng capacity rất dễ suy luận. Nhưng dữ liệu thực có thể có batch 50 phần tử, 4.000 phần tử hoặc một triệu phần tử.

Ba phương án:

1. **Một capacity cố định:** mọi lease cùng kích thước, đơn giản; lãng phí nếu lô nhỏ; phải chia lô lớn.
2. **Nhiều size class:** pool riêng cho các kích thước như 256, 1.024, 4.096 phần tử; quản lý hạn mức riêng hoặc chung.
3. **Cấp phát riêng cho lô bất thường:** chỉ pool các kích thước thường gặp, buffer ngoại lệ được GC/quản lý bộ nhớ thu hồi.

Ví dụ các size class có thể làm tròn kích thước lên một bậc nhất định:

~~~text
Yêu cầu 120 giá trị  -> lớp 256 giá trị
Yêu cầu 900 giá trị  -> lớp 1024 giá trị
Yêu cầu 2500 giá trị -> lớp 4096 giá trị
Yêu cầu 2 triệu      -> xử lý riêng hoặc chia thành chunk
~~~

Mỗi lựa chọn đổi **ít lượt cấp phát** lấy **dung lượng giữ lại** và **phân mảnh nội bộ** (dung lượng được cấp nhưng không dùng). Không nên giữ vĩnh viễn một buffer 100 MiB chỉ vì từng có một batch rất lớn.

Một pool production có thể cần:

- **Giới hạn byte tổng** cho mọi size class, không chỉ mỗi lớp.
- Chính sách **evict** các buffer rảnh lâu hoặc lớn bất thường.
- Khả năng trả lại RAM cho runtime khi ít tải.
- Thống kê `allocated/retained/borrowed/highWatermark` theo byte.
- Điều kiện khi allocation thất bại hoặc runtime không cho cấp vùng quá lớn.

Tăng kích thước pool theo đỉnh tải một lần rồi giữ nguyên mãi có thể làm giảm hoạt động GC nhưng tăng **resident memory**, ảnh hưởng những dịch vụ cùng chạy trên máy.

## 9. Reset trạng thái và bảo vệ dữ liệu giữa các lượt dùng

Không có nguyên tắc “lúc nào cũng phải fill(0)” hay “không bao giờ cần xóa”. Phải xem **hợp đồng dữ liệu và mức độ nhạy cảm**.

### Dữ liệu cũ vẫn có thể tồn tại

~~~text
Lượt A: capacity = 8, used = 6
  [10, 20, 30, 40, 50, 60, ?, ?]

Lượt B: capacity = 8, used = 2
  [ 1,  2, 30, 40, 50, 60, ?, ?]
          ↑ vùng ngoài used không hợp lệ cho lượt B
~~~

Nếu vòng lặp B chỉ đọc `[0, used)`, giá trị ở vị trí 2–5 **không phải dữ liệu của B**. Nếu B dùng `buffer.length` thay vì logical length, kết quả sai.

### Ba chính sách xóa thường thấy

| Chính sách | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| **Reset logical length** | Rất rẻ, không ghi lại mọi phần tử | Byte cũ vẫn tồn tại; mọi reader phải tuân thủ length |
| **Clear phần đã dùng** | Giảm byte cũ còn lại ở vùng được ghi lượt trước | Phải theo dõi vùng đã dùng; không luôn xóa toàn bộ capacity |
| **Clear toàn bộ capacity** | Đơn giản hóa việc không để lại phần tử cũ trong buffer | Tốn băng thông ghi và CPU; vẫn không phải xóa an toàn tuyệt đối |

Với dữ liệu từ nhiều tenant hoặc thông tin nhạy cảm, nên có chính sách cô lập rõ. `fill(0)` trên buffer hiện tại **không phải cam kết xóa bí mật ở mọi bản sao của runtime/GC/OS**; nó chỉ ghi đè các phần tử của buffer mà chương trình đang giữ. Cũng cần phòng rò rỉ qua log, cache, snapshot và serialization.

Pool TypeScript ở mục 5 có `clearOnRelease` để minh họa quyết định này. Nếu tắt clear, thiết kế vẫn chỉ đúng vì lease mới bắt đầu với `used = 0` và không công bố raw buffer. Nếu hệ thống bắt buộc ngăn mọi khả năng đọc byte cũ qua API thấp hơn, không được chỉ dựa vào logical length mà phải xem lại kiến trúc cô lập.

## 10. Đồng thời: một buffer không thể đồng thời “rảnh” và “đang được đọc”

Pool hoạt động đúng trong một event loop không tự trở thành pool thread-safe khi được truy cập từ nhiều worker. Cần tách hai vấn đề:

1. **An toàn cấu trúc pool:** danh sách `free`, bộ đếm active và thao tác cấp/trả có được đồng bộ không?
2. **An toàn dữ liệu trong lease:** ai được ghi/đọc các byte của buffer đang mượn?

Ngay cả khi danh sách `free` được bảo vệ bằng mutex/atomic, **hai tác vụ vẫn có thể gây race** nếu caller chia sẻ raw view của một lease rồi một tác vụ release quá sớm.

### Chiến lược an toàn thường đơn giản hơn

- Mỗi worker giữ **pool riêng** cho scratch buffer, tránh tranh chấp global free list.
- Coordinator chia **chunk không chồng lấn**, mỗi worker sở hữu buffer kết quả cục bộ.
- Worker trả **kết quả nhỏ** hoặc chuyển quyền sở hữu buffer rõ ràng khi hoàn tất.
- Một reducer ghép các kết quả sau barrier/await, không cho mọi worker ghi vào cùng tổng dùng chung.
- Với pipeline dài, có **double buffering** để reader dùng phiên bản ổn định trong khi writer chuẩn bị phiên bản kế tiếp.

### Transfer không giống copy

Trong JavaScript hỗ trợ chuyển `ArrayBuffer` giữa worker:

- **Copy:** bên gửi và bên nhận có dữ liệu độc lập sau thao tác sao chép.
- **Transfer ownership:** vùng dữ liệu có thể chuyển sang bên nhận và buffer phía gửi bị **detached**; bên gửi không được tiếp tục coi nó là buffer đang dùng.
- **SharedArrayBuffer:** nhiều worker có thể truy cập cùng vùng; cần thiết kế quyền truy cập và đồng bộ theo quy tắc của môi trường.

Nếu đã **transfer** buffer thuộc pool sang worker, pool phía gửi không thể tùy tiện đặt buffer bị detached vào free list như một vùng còn nguyên dung lượng. Cần giao thức worker trả lại quyền sở hữu với một buffer hợp lệ hoặc cách cấp phát khác.

**Cache coherence không thay thế synchronization.** Trên nhiều lõi, hai writer không phối hợp vào cùng dữ liệu vẫn có thể gây race hoặc kết quả không xác định. Ngược lại, hai worker ghi vào những vùng độc lập có thể xử lý song song khi các điều kiện chia sẻ/synchronization được đáp ứng.

## 11. Kết hợp với Data Oriented Programming: mutable bên trong, snapshot bên ngoài

DOP không yêu cầu mọi phép tính phải dùng object bất biến và cấp phát bản sao sau từng phép cộng. Nó khuyến khích **ranh giới thay đổi có thể kiểm soát**.

Một phân chia hợp lý:

~~~mermaid
flowchart LR
    A["Input snapshot bất biến theo hợp đồng"] --> B["Worker mượn scratch buffer"]
    B --> C["Biến đổi cục bộ / batch"]
    C --> D["Tạo summary hoặc snapshot độc lập"]
    D --> E["Công bố đầu ra"]
    C --> F["Release scratch buffer"]
    F --> G["Pool: free"]
~~~

Các quy tắc:

- **Input:** có schema rõ, được kiểm tra khi đi qua ranh giới tin cậy; không bị sửa lén qua alias.
- **Scratch:** là vùng làm việc mutable, có thể dùng lại, có owner duy nhất và logical length rõ.
- **Output:** tồn tại lâu hơn phạm vi scratch, nên được biểu diễn bằng giá trị, bản sao độc lập hoặc một buffer mà **quyền sở hữu đã được chuyển thật**.
- **Thời điểm công bố:** chỉ sau khi biến đổi hoàn tất và các bất biến được xác minh.
- **Reader:** không được giữ tham chiếu tới vùng sẽ được pool tái sử dụng, trừ khi hợp đồng yêu cầu một lease riêng cho reader và giữ vùng đó không thể cho mượn lại.

Điều này dung hòa **thiết kế dễ hiểu** với **hiệu năng**: phần xử lý nội bộ có thể sửa dữ liệu tại chỗ, còn API bên ngoài vẫn nhìn thấy kết quả đúng theo phiên bản.

### Copy-on-write và double buffering

Nếu một renderer cần dùng frame N trong khi simulation đang tính frame N+1:

~~~text
Frame N:     buffer A → renderer chỉ đọc
Frame N+1:   buffer B → simulation sở hữu quyền ghi

Sau khi B hoàn tất:
  - Công bố B là frame mới.
  - Không trả A về pool trước khi renderer ngừng đọc A.
  - Chỉ bắt đầu ghi lại A sau khi có bằng chứng reader đã hoàn tất.
~~~

**Double buffering không phải “gọi `swap` là tự an toàn”.** Nó cần ranh giới hoàn thành, chuyển quyền sở hữu và đồng bộ phù hợp. Với nhiều reader, một kiểu lease/reference tracking có thể cần thiết; reference count cũng phải được cập nhật an toàn nếu nhiều luồng tham gia.

## 12. Liên hệ SoA, AoS, ECS, batch và SIMD

Trong nhiều pipeline dữ liệu, buffer phù hợp nhất là **mảng nguyên thủy/typed array**:

- `Float64Array` cho giá trị số thực cần độ chính xác 64 bit.
- `Float32Array` khi sai số chấp nhận được và tiết kiệm bộ nhớ quan trọng.
- `Int32Array`, `Uint32Array` cho số nguyên/ID nằm trong miền cho phép.
- `byte[]`, `int[]`, `long[]` trong Java cho các kiểu nguyên thủy.
- Buffer byte phục vụ encode/decode hay I/O nhị phân khi hợp đồng cho phép.

### AoS và SoA liên quan ra sao?

**Array of Structures (AoS)** nhóm các trường theo bản ghi, thuận tiện khi xử lý trọn một entity. **Structure of Arrays (SoA)** nhóm từng trường thành các cột; hệ thống quét một vài cột có thể hưởng lợi về tính cục bộ.

Ví dụ với một hệ thống mô phỏng:

~~~text
Dữ liệu hot dạng SoA:
  positionX: Float32Array
  positionY: Float32Array
  velocityX: Float32Array
  velocityY: Float32Array

Metadata cold:
  id -> label, debugNote, sprite

MovementSystem:
  đọc velocity, đọc/ghi position theo chunk

Renderer:
  đọc snapshot position đã được công bố
~~~

Mỗi cột có thể dùng buffer được một owner quản lý. Nhưng **mượn lại cùng dung lượng** không đủ bảo đảm cột đang đúng với entity; mọi cột phải thẳng hàng theo `slot`, `id` và phiên bản. Khi thêm/xóa entity, phải xử lý mapping hoặc generation để tránh ghép dữ liệu sai thực thể.

### ECS và quyền ghi theo pha

Trong **Entity–Component–System (ECS)**, scheduler có thể dùng tập `reads`/`writes` để bảo đảm một system chỉ ghi các component được cấp quyền. Pool scratch của một system nên thuộc về system đó hoặc job được giao rõ ràng; không để một component buffer đang được system khác đọc bị trả về pool giữa frame.

**Batch processing** giúp gom nhiều phép tính cùng kiểu lên một vùng liên tiếp. **SIMD** có thể hoạt động hiệu quả với mảng số đồng nhất nếu runtime/CPU hỗ trợ và thuật toán phù hợp. Nhưng mượn/trả buffer hoặc dùng `TypedArray` **không tự bảo đảm vector hóa**; layout, độ căn chỉnh, nhánh và sự phụ thuộc dữ liệu còn quan trọng.

Một pool quá lớn còn có thể làm **cache locality tệ hơn** nếu các buffer rảnh giữ những vùng bộ nhớ không cần thiết, hoặc các tác vụ luân phiên quét các vùng rất lớn. Do đó hãy đo cả kích thước working set, không chỉ số allocation.

## 13. Ví dụ Java 17: long[] dùng lại với AutoCloseable

Trong Java, một pool có thể giữ các `long[]` để tránh tạo mảng mới liên tục. `try-with-resources` giúp **kết thúc phạm vi mượn ngay cả khi có exception**, với điều kiện `close()` được triển khai đúng.

Ví dụ sau là **một file Java độc lập** tên `LongArrayPool.java`, có thể biên dịch trên Java 17. Nó dùng `synchronized` để bảo vệ **danh sách rảnh và bộ đếm**; một lease vẫn phải được dùng theo hợp đồng một owner và không được chia sẻ tự do giữa các thread.

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;

public final class LongArrayPool {
    private final ArrayDeque<long[]> idle = new ArrayDeque<>();
    private final int capacity;
    private final int maxBuffers;
    private final boolean clearOnRelease;

    private int created = 0;
    private int active = 0;

    public LongArrayPool(
        int capacity,
        int maxBuffers,
        boolean clearOnRelease
    ) {
        if (capacity <= 0 || maxBuffers <= 0 ||
            (long) capacity > Long.MAX_VALUE / Long.BYTES / maxBuffers) {
            throw new IllegalArgumentException("Cấu hình sai");
        }
        this.capacity = capacity;
        this.maxBuffers = maxBuffers;
        this.clearOnRelease = clearOnRelease;
    }

    public synchronized Lease tryAcquire() {
        long[] buffer = idle.pollFirst();

        if (buffer == null) {
            if (created >= maxBuffers) {
                return null; // Hết quota, caller quyết định backpressure.
            }
            buffer = new long[capacity];
            created++;
        }

        active++;
        return new Lease(this, buffer);
    }

    private synchronized void recycle(long[] buffer) {
        if (clearOnRelease) {
            Arrays.fill(buffer, 0L);
        }
        idle.addFirst(buffer);
        active--;
    }

    public synchronized int activeCount() {
        return active;
    }

    public synchronized int createdCount() {
        return created;
    }

    public static final class Lease implements AutoCloseable {
        private final LongArrayPool owner;
        private final long[] values;

        private int length = 0;
        private boolean open = true;

        private Lease(LongArrayPool owner, long[] values) {
            this.owner = owner;
            this.values = values;
        }

        private void requireOpen() {
            if (!open) {
                throw new IllegalStateException("Lease đã đóng");
            }
        }

        public int length() {
            requireOpen();
            return length;
        }

        public void append(long value) {
            requireOpen();
            if (length >= values.length) {
                throw new IllegalStateException("Buffer đã đầy");
            }
            values[length++] = value;
        }

        public long sumExact() {
            requireOpen();
            long sum = 0L;
            for (int i = 0; i < length; i++) {
                sum = Math.addExact(sum, values[i]);
            }
            return sum;
        }

        public long[] snapshot() {
            requireOpen();
            return Arrays.copyOf(values, length);
        }

        @Override
        public void close() {
            requireOpen(); // Double-close là lỗi hợp đồng ở ví dụ.
            open = false;
            owner.recycle(values);
        }
    }

    public static void main(String[] args) {
        LongArrayPool pool = new LongArrayPool(4, 2, true);
        long[] saved;

        try (Lease lease = pool.tryAcquire()) {
            if (lease == null) {
                throw new IllegalStateException("POOL_EXHAUSTED");
            }

            lease.append(10);
            lease.append(20);
            lease.append(30);

            System.out.println(lease.sumExact()); // 60
            saved = lease.snapshot(); // Bản sao độc lập.
        } // close() tự được gọi kể cả khi khối try ném lỗi.

        System.out.println(Arrays.toString(saved));
        // [10, 20, 30]

        try (Lease reused = pool.tryAcquire()) {
            if (reused == null) {
                throw new IllegalStateException("POOL_EXHAUSTED");
            }
            System.out.println(reused.length()); // 0
            reused.append(5);
            System.out.println(reused.sumExact()); // 5
        }

        System.out.println(pool.createdCount()); // 1
        System.out.println(pool.activeCount());  // 0
    }
}
~~~

**Những gì mã bảo đảm trong phạm vi mô hình:**

- Pool có tối đa `maxBuffers` mảng, một lease đang hoạt động không nằm trong free list.
- Mọi thao tác trên lease kiểm tra `open`; `close()` hai lần ném lỗi thay vì vô tình trả cùng mảng hai lần.
- `snapshot()` tạo bản sao `long[]`, không chia sẻ phần tử với mảng được tái sử dụng.
- `Math.addExact` phát hiện tràn `long` trong phép tổng, thay vì âm thầm vòng số.
- `synchronized` bảo vệ danh sách rảnh và bộ đếm khi nhiều thread cùng **mượn/trả**.

**Giới hạn không được bỏ qua:** `Lease` và mảng bên trong **không thiết kế để nhiều thread cùng dùng một lease**. `open` và `length` không được đồng bộ hóa; caller phải giữ lease trong một owner/thread hoặc tự thiết kế giao thức chuyển quyền. `clearOnRelease` được thực hiện trong khóa của pool, có thể làm contention cao nếu mảng rất lớn; bản production có thể cần chính sách xóa và vùng khóa khác nhưng không được đưa buffer ra free list trước khi xóa xong nếu hợp đồng yêu cầu zeroing.

### Java: đừng dùng final để suy ra bất biến phần tử

~~~java
final long[] values = new long[] {10L, 20L};
values[0] = 999L; // Hợp lệ: final không khóa phần tử.
~~~

Java `record` giữ một tham chiếu mảng `final` cũng không tự sao chép hay đóng băng nội dung mảng. Khi công bố snapshot, nên dùng `clone()`/`Arrays.copyOf` hoặc API đọc hạn chế quyền, tùy vòng đời và mức tin cậy của caller.

## 14. Buffer pool và garbage collector: hiểu đúng cái được tối ưu

Với một runtime có GC, pool làm thay đổi vòng đời đối tượng:

~~~text
Không pool:
  allocate -> process -> unreachable -> GC có thể thu hồi

Có pool:
  allocate lần đầu -> process -> giữ lại trong free list
                      ↑                    |
                      └── tái sử dụng ─────┘
~~~

Pool có thể giảm số lần **cấp phát buffer lớn** nhưng giữ các buffer đó **reachable** lâu hơn. GC không thu hồi những vùng còn được pool giữ dù chúng đang rảnh. Do đó:

- **Allocation rate** có thể giảm.
- **Live heap** hoặc RSS có thể tăng.
- GC có thể phải quản lý nhiều vùng còn sống hơn.
- Nếu lô kích thước khác nhau liên tục, pool có thể giữ nhiều buffer không còn dùng.
- Nếu đa số buffer được dùng một lần rồi bỏ, pool có thể thêm overhead quản lý mà không hoàn vốn.

Các JVM và JavaScript engine hiện đại có đường cấp phát nhanh cho nhiều loại object; đừng khẳng định “một lần cấp phát luôn đồng nghĩa với một đợt GC”. Một cách so sánh công bằng phải đo **tổng thời gian, p95/p99 latency, allocation/GC và bộ nhớ sống**.

### Không dùng finalizer làm bảo đảm release

Một finalizer hoặc GC callback không có thời điểm chạy được bảo đảm kịp lúc cho yêu cầu backpressure. Nếu trông chờ GC tự trả lease, pool có thể cạn trước khi GC chạy. Một vài cơ chế cleanup hậu kỳ có thể dùng để **cảnh báo leak**, nhưng không thay thế phạm vi `try/finally`, `try-with-resources` hoặc giao thức sở hữu đã thiết kế.

## 15. Quan sát pool: metric nào cho biết tái sử dụng có tác dụng?

Một pool có thể “có vẻ tiết kiệm cấp phát” nhưng lại làm tail latency tăng vì thiếu buffer hoặc vì người dùng giữ lease quá lâu. Nên quan sát nhiều tín hiệu cùng lúc.

| Metric | Ý nghĩa |
| --- | --- |
| **Created buffers** | Tổng buffer đã tạo, có chạm giới hạn không? |
| **Active leases** | Có bao nhiêu buffer đang được mượn? |
| **Idle buffers** | Có bao nhiêu buffer rảnh vẫn được pool giữ? |
| **Peak active / high-water mark** | Đỉnh số buffer cần đồng thời |
| **Acquire wait/reject count** | Có exhaustion và backpressure không? |
| **Lease duration p50/p95/p99** | Tác vụ giữ buffer bao lâu, có giữ qua I/O không? |
| **Buffer bytes retained** | Bao nhiêu payload đang giữ; phân theo size class |
| **Allocation rate / GC activity** | Tái sử dụng có giảm allocation/GC không? |
| **Throughput và end-to-end latency** | Pool có làm pipeline nhanh hơn không? |
| **Error/double-return/use-after-return** | Các lỗi hợp đồng đang bị phát hiện |
| **Clear/zeroing cost** | Xóa buffer có chiếm phần lớn CPU/memory bandwidth không? |
| **Data correctness** | Kết quả có đúng sau các lượt mượn xen kẽ không? |

**Không lấy tỉ lệ cache hit của pool làm chỉ số thành công duy nhất.** Giữ lại buffer để tái sử dụng nhiều có thể đạt “reuse rate” cao nhưng làm tăng RSS hoặc kéo dài thời gian chờ của request.

### Mô hình chi phí để đặt giả thuyết

Gọi:

- `N`: số batch trong khoảng đo.
- `A`: chi phí trung bình để cấp phát/khởi tạo buffer mới.
- `R`: chi phí lấy/trả, reset trạng thái và có thể zeroing một lần mượn.
- `W`: chi phí chờ do pool hết slot.
- `P`: chi phí tính toán thực tế (giữ tương đương giữa hai phương án).

Một mô hình rất thô:

\[
T_{\text{fresh}} \approx N(A + P)
\]

\[
T_{\text{pooled}} \approx A_{\text{warmup}} + N(R + P + W).
\]

Phương án pool có cơ hội thắng khi phần chi phí cấp phát giảm được lớn hơn overhead lấy/trả, zeroing, chờ và chi phí giữ bộ nhớ. **Đây không phải công thức dự báo số mili-giây chính xác**, vì cache, GC, runtime và đồng thời làm các chi phí thay đổi theo tải.

## 16. Benchmark đúng: so cùng công việc và toàn vòng đời

Một thí nghiệm tối thiểu cần ít nhất ba baseline:

1. **Không dùng scratch:** nếu thuật toán có thể xử lý trực tiếp, đây có thể là phương án tốt nhất.
2. **Cấp phát scratch mới mỗi batch:** đúng ngữ nghĩa, dễ kiểm tra.
3. **Pool scratch có giới hạn:** cùng thuật toán, cùng capacity/shape, có reset đúng và giới hạn concurrency.

Sau đó đo **hai phạm vi**:

- **Microbenchmark tính toán:** chỉ thời gian của phép toán trên buffer đã chuẩn bị, dùng để hiểu đường nóng.
- **End-to-end:** từ nhận input → chuẩn hóa → acquire/allocate → tính → công bố output → release → sink hoặc trả response.

### Ma trận thử nghiệm

| Chiều đo | Các trường hợp |
| --- | --- |
| Kích cỡ buffer | 128, 4.096, 65.536, 1.048.576 phần tử nếu phù hợp |
| Tần suất | 1 batch/s, 100 batch/s, tải burst |
| Concurrency | 1, 2, 8, 32 tác vụ đang xử lý |
| Pool budget | Nhỏ hơn, bằng, lớn hơn mức đồng thời đo được |
| Zeroing | Reset length, clear used region, clear toàn capacity |
| Tỷ lệ sử dụng capacity | 5%, 50%, 100% |
| Vòng đời | Tính đồng bộ; giữ buffer qua I/O; release trước I/O |
| Workload | Một lượt quét; nhiều lượt quét; thao tác vector theo cột |
| Trạng thái lỗi | Ném exception, timeout, cancel, retry |
| Metrics | CPU, GC/allocation, RSS, throughput, p95/p99 latency, exhaustion |

Cần giữ đầu vào, phép tính, kết quả và chính sách xử lý lỗi tương đương. Nếu phương án không pool trả snapshot độc lập còn phương án pool trả một alias mutable, hai phương án **không có cùng ngữ nghĩa**, nên không được so sánh như những lựa chọn tương đương.

### Cách đọc kết quả

- Pool nhanh hơn khi buffer lớn và tái sử dụng nhiều lần có thể là bằng chứng đáng thử tiếp.
- Nếu pool nhanh hơn vòng xử lý nhưng tăng p99 latency do thiếu slot, cần điều chỉnh concurrency/lease lifetime hoặc bỏ pool.
- Nếu pool giữ quá nhiều memory sau burst, có thể cần eviction hoặc một cấp kích cỡ khác.
- Nếu zeroing chiếm phần lớn thời gian, cần xem lại hợp đồng cô lập và cấu trúc output; **không tắt xóa dữ liệu nhạy cảm chỉ để đạt benchmark tốt**.
- Nếu phương án “không cần scratch” đúng và nhanh nhất, hãy bỏ buffer thay vì cố tối ưu pool.

**Không có phép đo nào trong bài là kết quả đã chạy trên phần cứng thật.** Số byte và thời gian trong các bảng chỉ là công thức hoặc cấu hình thử nghiệm.

## 17. Kiểm thử các bất biến trước khi benchmark

Những tình huống dưới đây là tối thiểu cho một pool sở hữu buffer:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Mượn một buffer rồi release | `active` giảm; vùng trở lại idle |
| Mượn lại vùng đã release | `length = 0`; không đọc giá trị cũ ngoài used |
| Pool tạo đủ `maxBuffers` rồi tiếp tục mượn | Trả `undefined`/`null` hoặc chờ/từ chối theo hợp đồng |
| Release hai lần | Ném lỗi hoặc xử lý idempotent **theo chính sách đã nêu**, không thêm free list hai lần |
| Gọi `sum()` sau release | Ném lỗi; không đọc buffer tái sử dụng |
| `append` vượt capacity | Từ chối, không ghi ngoài phạm vi |
| `append` nhận `NaN` hoặc `Infinity` | Từ chối theo hợp đồng dữ liệu ví dụ |
| Có exception giữa batch | `finally`/`close` trả buffer |
| Snapshot tạo trước release | Không bị thay đổi khi buffer được tái sử dụng |
| Hai lease cùng hoạt động | Không cùng sử dụng một vùng vật lý |
| Một callback async còn giữ lease | Không release trước khi callback thật sự hoàn tất |
| Buffer có metadata nhạy cảm | Không rò rỉ cho tenant tiếp theo theo chính sách đã định |
| Nhiều thread/worker | Pool và dữ liệu tuân thủ quy tắc ownership/synchronization |
| Data pipeline cần thứ tự | Không gộp dữ liệu của hai phiên bản, batch hoặc entity khác nhau |

### Thử lỗi dùng lease sau release

~~~ts
const testPool = new Float64BufferPool(2, 1, true);
const item = testPool.acquire();
if (!item) throw new Error("Không lấy được buffer");

item.append(1);
const beforeRelease = item.snapshot();
item.release();

let rejected = false;
try {
  item.append(2); // Không hợp lệ: lease đã hết hiệu lực.
} catch {
  rejected = true;
}

if (!rejected) {
  throw new Error("Pool đã cho phép use-after-return");
}

const reused = testPool.acquire();
if (!reused) throw new Error("Pool không tái sử dụng được buffer");

reused.append(5);
console.log(reused.sum());              // 5
console.log(Array.from(beforeRelease)); // [1]: snapshot vẫn độc lập.
reused.release();
~~~

Bài test không cần biết địa chỉ vật lý của buffer. Tính đúng được kiểm tra ở **hợp đồng công khai**: lease cũ không còn tác dụng, lease mới có trạng thái logic mới và snapshot cũ không bị ảnh hưởng.

### Phép kiểm tra không thể làm chỉ bằng unit test

Một số lỗi chỉ lộ ra dưới tải hoặc khi tích hợp hệ thống:

- Pool exhaustion sau nhiều giờ vì một nhánh không release.
- Giữ buffer qua request I/O chậm làm p99 tăng.
- Khác biệt hiệu năng khi size class có độ phân bố lệch.
- Buffer được truyền qua Worker rồi phía gửi vẫn cố sử dụng.
- Code native, Java NIO hoặc thư viện bên ngoài giữ reference lâu hơn caller tưởng.
- Thay đổi phiên bản engine/JVM làm giả định về GC/allocation không còn đúng.

Với những trường hợp này, cần **integration test, fault injection, profiling và kiểm tra thực tế**; không nên dùng con số đẹp từ microbenchmark để bỏ qua lỗi vòng đời.

## 18. Những sai lầm thường gặp

1. **Dùng pool để sửa mọi vấn đề hiệu năng.** Chưa chứng minh allocation là nút thắt; có thể có thuật toán không cần buffer tạm.
2. **Trả raw buffer từ pool.** Reader có thể giữ alias sau release và nhìn thấy batch khác.
3. **Coi `Object.freeze` hoặc `readonly` là khóa cả buffer.** Chúng không đóng băng phần tử của `TypedArray` qua mọi tham chiếu.
4. **Quên reset logical length.** Batch sau vô tình đọc dữ liệu ngoài phần hợp lệ.
5. **Release trước khi `await` thật sự dùng xong.** Công việc bất đồng bộ vẫn giữ vùng sẽ bị tái sử dụng.
6. **Release hai lần.** Một vùng có thể bị cho hai consumer mượn cùng lúc nếu free list không kiểm soát.
7. **Pool không có hạn mức byte.** Giữ lại nhiều buffer lớn làm RSS tăng sau burst.
8. **Xóa dữ liệu không theo hợp đồng.** Zeroing có chi phí nhưng không nên bị bỏ qua nếu rủi ro lộ dữ liệu giữa các tenant.
9. **Cho nhiều worker cùng sửa một buffer.** Không phải cứ “có lock quanh free list” là data buffer thread-safe.
10. **Trộn scratch với dữ liệu lâu dài.** Một snapshot được công bố phải độc lập hoặc được trao quyền sở hữu thật.
11. **Bỏ qua chi phí ranh giới.** Sao chép, chuyển buffer và cập nhật ID/slot có thể đắt hơn tiết kiệm allocation.
12. **Chỉ đo throughput, quên tail latency.** Pool nhỏ có thể biến cấp phát thành thời gian chờ.
13. **Giữ pool lớn hơn nhu cầu.** Reuse rate cao nhưng bộ nhớ sống cao cũng có thể là dấu hiệu thiết kế chưa tối ưu.
14. **Không xử lý cancellation/shutdown.** Lease bị bỏ quên hoặc buffer không được trả về đúng owner.
15. **Đồng nhất memory safety với data correctness.** Không có race chưa đủ: vẫn cần phiên bản, đơn vị đo, thứ tự và ánh xạ dữ liệu đúng.

## 19. Bài tập vận dụng

**Bài 1 — Tính dung lượng.** Một pool dùng buffer 4.096 phần tử `Float64`, tạo tối đa 32 buffer. Tính payload tối đa bằng byte và MiB. *Đáp án đối chiếu:* 1.048.576 byte = 1 MiB, chưa tính overhead. Nếu mỗi batch chỉ dùng trung bình 100 phần tử thì phần capacity dư có ý nghĩa gì?

**Bài 2 — Vòng đời.** Vẽ sơ đồ `free → leased → processing → returned`. Ghi rõ người chịu trách nhiệm sở hữu vùng nhớ ở mỗi bước, điều kiện để buffer trở lại pool và hai lỗi xảy ra nếu có double-release hoặc release quá sớm.

**Bài 3 — Alias.** Tạo một `Float64Array` rồi lấy `subarray(0, 2)` và `slice(0, 2)`. Sửa phần tử mảng gốc và giải thích kết quả hai view. Vì sao chỉ `slice` cho snapshot độc lập khỏi buffer sau khi trả pool?

**Bài 4 — Logical length.** Một buffer có capacity 8, batch A dùng 6 giá trị, batch B chỉ có 2. Viết hàm tính tổng chính xác cho batch B khi pool không xóa dữ liệu cũ. Chứng minh vì sao quét theo `buffer.length` là sai.

**Bài 5 — Kiểm thử TypeScript.** Với `Float64BufferPool(4, 2, true)`, mượn hai lease; lần mượn thứ ba phải cho kết quả gì? Sau khi trả một lease, lần mượn kế tiếp có logical length nào? Viết test cho double-release, overflow capacity và snapshot độc lập.

**Bài 6 — Async ownership.** Một API `send(data)` trả `Promise<void>` nhưng có thể đọc `data` trong suốt thời gian Promise chưa hoàn thành. Thiết kế hai cách dùng buffer đúng: giữ lease đến sau `await`, hoặc sao chép dữ liệu rồi release sớm. So sánh memory, latency và số lần copy.

**Bài 7 — Java try-with-resources.** Dùng `LongArrayPool` để tính tổng `[10, 20, 30]`. Cho một exception xảy ra sau khi thêm phần tử thứ hai. Kiểm tra `activeCount()` sau khối try; giải thích vì sao `close()` phải chạy và vì sao không được giữ `long[]` raw bên ngoài.

**Bài 8 — Size classes.** Một hệ thống có 80% lô 128 giá trị, 15% lô 1.024 giá trị, 5% lô 65.536 giá trị. Đề xuất cấu hình pool hoặc cách cấp phát riêng; tính mức payload giữ lại ở một cấu hình mẫu và mô tả chính sách evict buffer lớn hiếm dùng.

**Bài 9 — ECS/simulation.** MovementSystem cập nhật `positionX[]`, `positionY[]`; RenderSystem cần snapshot frame trước. Thiết kế double buffering, quyền đọc/ghi và thời điểm hoán đổi. Khi một renderer bị chậm, buffer cũ được trả về pool trong điều kiện nào?

**Bài 10 — Benchmark.** So sánh không scratch, scratch cấp mới, scratch pooled trên 1.000–1.000.000 phần tử và 1–32 tác vụ đồng thời. Đo allocation, GC, active/idle buffers, p95/p99 latency, RSS và kết quả tính. Kết quả nào khiến bạn quyết định bỏ pool?

**Bài 11 — Lỗi dữ liệu giữa hai tenant.** Tenant A dùng buffer có dữ liệu nhạy cảm, tenant B mượn buffer sau đó. Hãy mô tả các điều kiện cần để không rò rỉ: reset logical length, API không rò raw view, chính sách clear, quyền ghi và kiểm tra đầu ra. Vì sao `fill(0)` không đủ để khẳng định secure erase trên mọi lớp runtime?

## Ghi nhớ

**Tái sử dụng bộ đệm hiệu quả không bắt đầu từ pool, mà bắt đầu từ việc xác định ai sở hữu dữ liệu và nó phải sống đến khi nào.** Một vùng làm việc mutable có thể được mượn, sửa tại chỗ rồi hoàn trả; nhưng đầu ra công bố phải là một giá trị độc lập hoặc phải được chuyển quyền sở hữu thật sự. `capacity` khác `logical length`; một vùng đã `release` không được tiếp tục truy cập qua lease cũ.

Dùng pool **hữu hạn**, xử lý exhaustion bằng backpressure, tránh giữ buffer qua I/O nếu không cần và bảo vệ mọi đường thoát bằng `finally`/`try-with-resources`. Trong ECS, batch, SoA hay SIMD, buffer reuse có thể giúp giảm cấp phát và giữ dữ liệu cục bộ; song nó không thay thế việc kiểm chứng phiên bản, căn chỉnh cột, đồng bộ và số học. **Hãy đo cả cấp phát, bộ nhớ giữ lại, GC, latency và tính đúng**, rồi chọn giải pháp đơn giản nhất có lợi ích thực sự.
